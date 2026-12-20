"""cogs/shadow_duel.py — Tranh Danh / Thử Thánh với BÓNG (bản sao của chính bạn). PREFIX THUẦN, KHÔNG tốn slot Slash.

Thay cho bản gộp `/duel_challenge` cũ (cogs/personal_skill_duel.py — file đó đã bị cogs/personal_skills.py
thay thế và KHÔNG còn được nạp). Cog này chạy ĐỘC LẬP, gọi thẳng:
    core/shadow_duel.py          (spawn / AI lượt của Bóng / kết thúc + hoàn HP, Mana thật)
    core/personal_skill_duel.py  (do_attack / do_block / do_evade / do_focus / cast_skill — cùng engine với !atk)

LỆNH
    !bong                    Gọi Bóng (nếu chưa có trận) hoặc xem tình hình trận đang đánh.
    !bong atk                Đánh Thường.            (tương đương !atk)
    !bong thu                Thế Thủ.                (tương đương !thu)
    !bong ne                 Né Tránh.               (tương đương !ne)
    !bong tap                Tụ Lực.                 (tương đương !tap)
    !bong skill <tên>        Dùng Kỹ Năng Cá Nhân hệ Thuỷ (tốn Mana thật) HOẶC Skill Vũ Khí (tốn Thể Lực).
    !bong tien|lui [bước]    Áp sát / lùi xa Bóng (tốn 1 lượt).
    !bong thua               Bỏ cuộc (tính là thua Bóng, HP/Mana thật được hoàn lại).

Sau MỖI hành động của bạn, Bóng tự đáp trả 1 lượt (core/shadow_duel.py::shadow_turn).

GHI CHÚ
    - Trận với Bóng KHÔNG dùng bản đồ Vị Trí nhưng CÓ khoảng cách trừu tượng (SHADOW_*): Đánh Thường / Skill Vũ Khí
      phải trong tầm (cận chiến / tầm xa), `!bong tien|lui` để chỉnh; ☀️ Quang Tốc Trảm + Ultimate bất chấp khoảng cách.
    - Người chơi thua Bóng KHÔNG chết thật: không gọi _handle_ko_if_needed (không role Đã Chết, không
      thông báo Nơi Tưởng Niệm); finish_shadow_duel() trả lại HP + Mana thật trước trận.
    - Đặt "cogs.shadow_duel" SAU "cogs.personal_skills" trong danh sách nạp ở main.py (file này import từ đó).
"""
from __future__ import annotations

import discord
from discord.ext import commands

from config import COLOR_CHALLENGE, COLOR_RESULT
from core import economy
from core import personal_skill_duel as duel
from core import shadow_duel as shd
from core import user_level
from core.storage import save_state
from core import weapon_skills as wskill
from data import sword_path_stage4 as s4
from data.personal_skills import PERSONAL_SKILLS, get_skill_by_name
from cogs.personal_skills import (
    COLOR_KYNANG,
    FIELD_ATTACK_RANGE,
    FIELD_RANGED_RANGE,
    _weapon_skill_failure_text,
    field_range_for_basic_attack,
    field_range_for_skill,
    quang_toc_active,
    skill_ignores_range,
    _apply_dot_ticks,
    _combat_result_embed,
    _combat_result_embed_aoe,
    _frozen_check_embed,
    _has_skill,
    _self_effect_embed,
    _send_moon_activation_embeds,
    _stunned_check_embed,
)

# 📏 KHOẢNG CÁCH TRẬN BÓNG — trận Bóng không dùng bản đồ Vị Trí nên giữ 1 số "khoảng cách" trừu tượng
# (đơn vị = bước, cùng hằng số tầm với !atk / /kynang). Bóng KHÔNG đứng yên: mỗi lượt nó tự áp sát.
SHADOW_START_DISTANCE = (FIELD_ATTACK_RANGE + FIELD_RANGED_RANGE) / 2   # mở màn: ngoài cận chiến, trong tầm xa
SHADOW_MOVE_STEPS = 3.0                                                 # bước/lượt (người chơi và Bóng)
SHADOW_REACH = FIELD_ATTACK_RANGE                                       # Bóng chỉ đánh được khi kề sát
SHADOW_MAX_DISTANCE = FIELD_RANGED_RANGE + SHADOW_MOVE_STEPS            # lùi tối đa

_REASON_TEXT = {
    "no_soul_book": "❌ Bạn chưa lập Hồn Thư — chưa thể Tranh Danh với Bóng.",
    "already_active": "⚠️ Bạn đang có một trận với Bóng rồi — dùng `!bong` để xem tình hình.",
    "already_king": "👑 Bạn đã là Kiếm Vương — không cần Tranh Danh nữa.",
    "not_candidate": "❌ Bạn chưa đủ tư cách Tranh Danh (chưa phải ứng viên Cấp 4).",
    "no_class": "❌ Bạn chưa có lớp kiếm nào — Bóng chưa có gì để sao chép.",
    "cooldown": "⏳ Bạn đang trong thời gian chờ Tranh Danh.",
    "real_opponent_exists": "❌ Server đang có người thật đồng cấp — hãy Tranh Danh với họ trước, Bóng chỉ xuất hiện khi không có ai.",
}


class _ShadowActor:
    """Proxy nhẹ (giống _GolemDisplayActor) để tái dùng _combat_result_embed() — Bóng không phải discord.Member."""

    def __init__(self, owner: discord.abc.User):
        self.id = shd.shadow_id(owner.id)
        self.mention = f"👤 **Bóng của {owner.display_name}**"
        self.display_name = f"Bóng của {owner.display_name}"


def _hp_line(bot, uid: int) -> str:
    return f"`{economy.get_hardcore_hp(bot, uid)}`/`{economy.hardcore_hp_cap(bot, uid)}`"


class ShadowDuelCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._dist: dict[int, float] = {}   # user_id -> khoảng cách tới Bóng (mất khi restart bot -> về mặc định)

    def _get_dist(self, uid: int) -> float:
        return self._dist.setdefault(uid, SHADOW_START_DISTANCE)

    def _move_budget(self, uid: int) -> float:
        mult = s4.QTT_MOVE_SPEED_MULT if quang_toc_active(self.bot, uid) else 1.0   # ☀️ QTT nhân bước chân
        return SHADOW_MOVE_STEPS * mult

    def _shadow_move_budget(self, sid: int) -> float:
        """Bước/lượt của BÓNG. Bóng là bản sao nên cũng có QTT: nhân QTT_MOVE_SPEED_MULT giống người chơi
        (quang_toc_active lỗi/không dùng được -> False -> 1.0, giữ nguyên tốc độ cũ)."""
        mult = s4.QTT_MOVE_SPEED_MULT if quang_toc_active(self.bot, sid) else 1.0
        return SHADOW_MOVE_STEPS * mult

    def _shadow_weapon_ok(self, actor_id: int, sid: int):
        """Callback cho shd.shadow_turn: Skill Vũ Khí này Bóng dùng được ở khoảng cách hiện tại không? Cùng luật tầm với
        người chơi (_deny_if_out_of_range): Ultimate / ☀️ QTT bất chấp khoảng cách, còn lại phải trong field_range_for_skill."""
        dist = self._get_dist(actor_id)
        qtt = quang_toc_active(self.bot, sid)

        def ok(skill_data: dict) -> bool:
            if qtt or skill_ignores_range(skill_data):
                return True
            return dist <= field_range_for_skill(wskill.skill_data_for_babel(skill_data))
        return ok

    async def _deny_if_out_of_range(self, ctx, actor, max_range: float, ignore: bool, name: str) -> bool:
        """True (và đã báo lỗi) nếu Bóng ngoài tầm. ignore = Ultimate / ☀️ Quang Tốc Trảm bất chấp khoảng cách."""
        dist = self._get_dist(actor.id)
        if ignore or quang_toc_active(self.bot, actor.id) or dist <= max_range:
            return False
        await ctx.send(f"❌ Còn cách **{dist:g} bước** — chưa đủ gần để dùng **{name}** (cần ≤{max_range:g} bước). "
                       "Dùng `!bong tien` để áp sát.")
        return True

    async def _precheck(self, ctx, actor, action: str, payload=None) -> bool:
        """Kiểm các điều kiện KHÔNG tốn tài nguyên (tầm đánh) TRƯỚC khi tiêu Đóng Băng / tick DoT.
        True = được phép tiếp tục. False = đã báo lỗi, KHÔNG mất lượt, KHÔNG tick DoT, KHÔNG tiêu Đóng Băng."""
        bot = self.bot
        if action == "attack":
            return not await self._deny_if_out_of_range(
                ctx, actor, field_range_for_basic_attack(bot, actor.id), False, "Đánh Thường")
        if action == "wskill":
            _key, skill_data = payload
            skill_range = field_range_for_skill(wskill.skill_data_for_babel(skill_data))
            return not await self._deny_if_out_of_range(
                ctx, actor, skill_range, skill_ignores_range(skill_data), skill_data["name"])
        return True

    # ------------------------------------------------------------------ lệnh gốc: gọi Bóng / xem tình hình
    @commands.group(name="bong", invoke_without_command=True,
                    help="Tranh Danh với Bóng (bản sao của chính bạn). !bong = gọi/xem; !bong atk|thu|ne|tap|skill <tên>|thua")
    async def bong(self, ctx: commands.Context):
        actor = ctx.author
        if shd.has_shadow(self.bot, actor.id):
            return await ctx.send(embed=self._status_embed(actor))

        if economy.get_hardcore_hp(self.bot, actor.id) <= 0:
            return await ctx.send("❌ Bạn đang không còn Sinh Mệnh Tuần — không thể bước vào trận.")
        class_key = shd.pick_class_key(self.bot, actor.id)
        if class_key is None:
            return await ctx.send(_REASON_TEXT["no_class"])

        guild = ctx.guild
        res = shd.spawn_shadow(
            self.bot, actor.id, class_key,
            avatar_url=actor.display_avatar.url,
            opponent_filter=(lambda o: guild is not None and guild.get_member(o["user_id"]) is not None),
        )
        if not res["ok"]:
            msg = _REASON_TEXT.get(res.get("reason"), f"❌ Không gọi được Bóng ({res.get('reason')}).")
            if res.get("reason") == "cooldown" and res.get("cooldown"):
                msg += f" (còn `{res['cooldown']}`)"
            return await ctx.send(msg)

        save_state(self.bot)
        self._dist[actor.id] = SHADOW_START_DISTANCE
        mode = res.get("mode")
        if mode == "title":
            mode_line = "⚔️ **Tranh Danh** — thắng Bóng là được phong Vương."
        elif mode == "saint":
            mode_line = ("🌟 **Thử Thánh** — Bóng đã mang sức mạnh Thánh Cấp. Thắng là được phong Thánh; "
                         "thua KO phải chờ rất lâu mới được thử lại, bỏ cuộc thì chờ ngắn hơn.")
        else:
            mode_line = "🎯 **Luyện Tập** — không ảnh hưởng Tranh Danh, thắng thua đều không mất gì."
        embed = discord.Embed(
            title="🌑 Bóng Xuất Hiện",
            description=(f"{actor.mention} đối mặt với **Bóng** — bản sao y hệt của chính mình.\n"
                         f"{mode_line}\n"
                         "Dùng `!bong atk` / `thu` / `ne` / `tap` / `skill <tên>`. Bóng đáp trả sau mỗi hành động của bạn.\n"
                         "_Thua Bóng không mất mạng thật — HP và Mana thật được hoàn lại khi hết trận._"),
            color=COLOR_CHALLENGE,
        )
        embed.set_image(url=res["image_url"])
        embed.add_field(name="❤️ Bạn", value=_hp_line(self.bot, actor.id), inline=True)
        embed.add_field(name="🌑 Bóng", value=_hp_line(self.bot, res["shadow_id"]), inline=True)
        await ctx.send(embed=embed)

    def _status_embed(self, actor: discord.abc.User) -> discord.Embed:
        sid = shd.shadow_id(actor.id)
        embed = discord.Embed(title="🌑 Trận Với Bóng", color=COLOR_CHALLENGE)
        embed.add_field(name="❤️ Bạn", value=_hp_line(self.bot, actor.id), inline=True)
        embed.add_field(name="🌑 Bóng", value=_hp_line(self.bot, sid), inline=True)
        mana, mana_cap = user_level.get_mana(self.bot, actor.id)
        embed.add_field(name="🔮 Mana", value=f"`{mana}`/`{mana_cap}`", inline=True)
        embed.add_field(name="📏 Khoảng cách", value=f"`{self._get_dist(actor.id):g}` bước", inline=True)
        return embed

    # ------------------------------------------------------------------ 5 hành động của người chơi
    @bong.command(name="atk", help="Đánh Thường Bóng.")
    async def bong_atk(self, ctx: commands.Context):
        await self._player_action(ctx, "attack")

    @bong.command(name="thu", help="Thế Thủ.")
    async def bong_thu(self, ctx: commands.Context):
        await self._player_action(ctx, "block")

    @bong.command(name="ne", help="Né Tránh.")
    async def bong_ne(self, ctx: commands.Context):
        await self._player_action(ctx, "evade")

    @bong.command(name="tap", help="Tụ Lực.")
    async def bong_tap(self, ctx: commands.Context):
        await self._player_action(ctx, "focus")

    @bong.command(name="skill", help="Dùng Kỹ Năng Cá Nhân hệ Thuỷ hoặc Skill Vũ Khí lên Bóng. Cú pháp: !bong skill <tên kỹ năng>")
    async def bong_skill(self, ctx: commands.Context, *, ten_ky_nang: str):
        found = get_skill_by_name(ten_ky_nang)
        if found is not None:
            skill_key, skill_data = found
            if not _has_skill(self.bot, ctx.author, skill_key):
                return await ctx.send(f"❌ Bạn chưa sở hữu **{skill_data['name']}**.")
            return await self._player_action(ctx, "skill", skill_key=skill_key)

        # ⚔️ Không khớp Skill Cá Nhân -> thử Skill Vũ Khí (y hệt nhánh fallback của /kynang)
        wfound = wskill.resolve_weapon_skill(ten_ky_nang)
        if wfound is None:
            return await ctx.send(f"❌ Không tìm thấy Kỹ Năng nào tên **{ten_ky_nang}** (xem `!kynang_list`).")
        await self._player_action(ctx, "wskill", skill_key=wfound[0], payload=wfound)

    @bong.command(name="tien", help="Áp sát Bóng (tốn 1 lượt). !bong tien [số bước]")
    async def bong_tien(self, ctx: commands.Context, so_buoc: float | None = None):
        await self._player_action(ctx, "move", payload=-abs(so_buoc) if so_buoc else -1e9)

    @bong.command(name="lui", help="Lùi xa Bóng (tốn 1 lượt). !bong lui [số bước]")
    async def bong_lui(self, ctx: commands.Context, so_buoc: float | None = None):
        await self._player_action(ctx, "move", payload=abs(so_buoc) if so_buoc else 1e9)

    @bong.command(name="thua", help="Bỏ cuộc trận với Bóng (tính là thua, HP/Mana thật được hoàn lại).")
    async def bong_thua(self, ctx: commands.Context):
        actor = ctx.author
        if not shd.has_shadow(self.bot, actor.id):
            return await ctx.send("❌ Bạn đang không có trận nào với Bóng.")
        shd.mark_surrender(self.bot, actor.id)   # Bóng Thánh: bỏ cuộc = cooldown nhẹ (các chế độ khác không đổi)
        # Đưa HP người chơi về 0 để finish_shadow_duel() ghi nhận THUA (cooldown Tranh Danh), rồi nó tự hoàn HP thật.
        hp = economy.get_hardcore_hp(self.bot, actor.id)
        if hp > 0:
            economy.admin_remove_hardcore_hp(self.bot, actor.id, hp)
        await self._finish(ctx, actor, "🏳️ Bạn bỏ cuộc — Bóng thắng.")

    # ------------------------------------------------------------------ lõi: 1 lượt người chơi + 1 lượt Bóng
    async def _player_action(self, ctx: commands.Context, action: str, skill_key: str | None = None, payload=None):
        actor = ctx.author
        bot = self.bot
        if not shd.has_shadow(bot, actor.id):
            return await ctx.send("❌ Bạn chưa gọi Bóng — dùng `!bong` trước.")
        sid = shd.shadow_id(actor.id)
        shadow_actor = _ShadowActor(actor)

        # --- lượt người chơi ---
        if not await self._precheck(ctx, actor, action, payload):
            return   # ngoài tầm: không mất lượt, không tick DoT, không tiêu Đóng Băng
        stunned = duel.consume_stun(bot, actor.id)
        frozen = (not stunned) and action in ("attack", "skill", "wskill") and duel.consume_frozen(bot, actor.id)
        if stunned:
            await ctx.send(embed=_stunned_check_embed(actor))
        elif frozen:
            await ctx.send(embed=_frozen_check_embed(actor))
        else:
            # skill / wskill có thể bị từ chối (thiếu Mana/Thể Lực/Thông Thạo, sai lưu phái...) -> tick DoT SAU khi hành động
            # được nhận, để spam lệnh bị từ chối không rút máu. Các hành động còn lại không thể bị từ chối: giữ tick-trước.
            defer_dot = action in ("skill", "wskill")
            if not defer_dot:
                await _apply_dot_ticks(ctx, bot, actor.id)
            if economy.get_hardcore_hp(bot, actor.id) > 0:
                if not await self._do_player_action(ctx, actor, shadow_actor, sid, action, skill_key, payload):
                    return   # hành động bị từ chối -> KHÔNG mất lượt, KHÔNG tick DoT, Bóng không đánh trả
            if defer_dot and economy.get_hardcore_hp(bot, sid) > 0:   # Bóng đã gục thì hết trận, khỏi tick
                await _apply_dot_ticks(ctx, bot, actor.id)

        if economy.get_hardcore_hp(bot, sid) <= 0:
            return await self._finish(ctx, actor, "⚔️ Bạn đã hạ gục Bóng!")
        if economy.get_hardcore_hp(bot, actor.id) <= 0:
            return await self._finish(ctx, actor, "💀 Bạn gục trước Bóng.")

        # --- lượt Bóng --- AI nằm ở shd.shadow_turn: ngoài tầm thì ưu tiên dùng skill (skill cá nhân không bị giới hạn tầm,
        # y như người chơi), không có thì áp sát; kề sát mà còn skill thì có thể lùi ra để "kite".
        dist = self._get_dist(actor.id)
        sbudget = self._shadow_move_budget(sid)
        player_reach = field_range_for_basic_attack(bot, actor.id)
        can_retreat = (dist < SHADOW_MAX_DISTANCE
                       and dist + sbudget > player_reach                  # lùi xong mới thật sự thoát tầm Đánh Thường
                       and not quang_toc_active(bot, actor.id))           # ☀️ QTT bất chấp khoảng cách -> kite vô ích
        out = shd.shadow_turn(bot, actor.id, in_reach=dist <= SHADOW_REACH, can_retreat=can_retreat,
                              weapon_ok=self._shadow_weapon_ok(actor.id, sid))
        await self._render_shadow_turn(ctx, actor, shadow_actor, out)

        if economy.get_hardcore_hp(bot, sid) <= 0:
            return await self._finish(ctx, actor, "⚔️ Bóng gục vì hiệu ứng kéo dài — bạn thắng!")
        if economy.get_hardcore_hp(bot, actor.id) <= 0:
            return await self._finish(ctx, actor, "💀 Bạn gục trước Bóng.")

    async def _do_player_action(self, ctx, actor, shadow_actor, sid: int, action: str, skill_key, payload=None) -> bool:
        bot = self.bot
        if action == "attack":
            result = duel.do_attack(bot, actor.id, sid)
            await ctx.send(embed=_combat_result_embed(bot, actor, shadow_actor, "⚔️ Đánh Thường", result))
        elif action == "block":
            duel.do_block(bot, actor.id)
            await ctx.send(f"🛡️ {actor.mention} vào thế thủ — đòn tới sẽ giảm 50% sát thương.")
        elif action == "evade":
            duel.do_evade(bot, actor.id)
            await ctx.send(f"💨 {actor.mention} chuẩn bị né tránh — 50% cơ hội né sạch đòn tới.")
        elif action == "focus":
            duel.do_focus(bot, actor.id)
            await ctx.send(f"🎯 {actor.mention} đang tụ lực — đòn tấn công kế tiếp +50% sát thương.")
        elif action == "skill":
            return await self._do_player_skill(ctx, actor, shadow_actor, sid, skill_key)
        elif action == "wskill":
            return await self._do_player_weapon_skill(ctx, actor, shadow_actor, sid, payload)
        elif action == "move":
            budget = self._move_budget(actor.id)
            dist = self._get_dist(actor.id)
            step = min(abs(payload), budget)
            new_dist = max(0.0, dist - step) if payload < 0 else min(SHADOW_MAX_DISTANCE, dist + step)
            self._dist[actor.id] = new_dist
            verb = "áp sát" if payload < 0 else "lùi xa"
            await ctx.send(f"🏃 {actor.mention} {verb} Bóng — khoảng cách `{dist:g}` → `{new_dist:g}` bước.")
        return True

    async def _do_player_weapon_skill(self, ctx, actor, shadow_actor, sid: int, weapon_found: tuple) -> bool:
        """Skill Vũ Khí (data/weapon_skills.py) lên Bóng — tầm đã kiểm ở _precheck(); Thể Lực thật bị trừ."""
        bot = self.bot
        skill_key, skill_data = weapon_found
        result = wskill.use_weapon_skill(bot, actor.id, sid, skill_key, in_duel=True)
        if not result["ok"]:
            await ctx.send(_weapon_skill_failure_text(result, skill_data["name"]))
            return False

        await _send_moon_activation_embeds(ctx, actor, skill_data, emoji="⚔️")
        header = discord.Embed(title=f"⚔️ {actor.display_name} thi triển {result['skill_name']}",
                               description=f"*Vũ khí: {result['weapon_name']}*", color=COLOR_KYNANG)
        header.add_field(name="⚡ Thể Lực",
                         value=f"-{result['stamina_cost']} (còn `{result['stamina_left']}/{result['stamina_cap']}`)", inline=True)
        header.add_field(name="🗡️ Thông Thạo Lớp", value=f"Cấp `{result['mastery_level']}`", inline=True)
        await ctx.send(embed=header)
        await ctx.send(embed=_combat_result_embed(bot, actor, shadow_actor, "⚔️ Trúng Đích", result))
        return True

    async def _do_player_skill(self, ctx, actor, shadow_actor, sid: int, skill_key: str) -> bool:
        bot = self.bot
        skill_data = PERSONAL_SKILLS[skill_key]
        # ally_id=actor.id: skill target_mode "ally" tự buff CHÍNH MÌNH, không vô tình buff Bóng.
        result = duel.cast_skill(bot, actor.id, sid, skill_key, in_duel=True, ally_id=actor.id)
        if not result["ok"]:
            reason = result["reason"]
            if reason == "not_enough_mana":
                await ctx.send(f"❌ Không đủ Mana cho **{result.get('skill_name') or skill_data['name']}** "
                               f"(cần `{result['cost']}`, hiện có `{result['mana_now']}`).")
            elif reason == "not_water_element":
                await ctx.send(f"❌ **{skill_data['name']}** không phải kỹ năng hệ Thuỷ — chỉ hệ Thuỷ dùng được trong Đấu Ma Pháp.")
            else:
                await ctx.send(f"❌ Không thể thi triển **{skill_data['name']}** ({reason}).")
            return False

        await _send_moon_activation_embeds(ctx, actor, skill_data, emoji="🌊")
        header = discord.Embed(title=f"🌊 {actor.display_name} thi triển {skill_data['name']}",
                               description=f"*{skill_data.get('activation', '')}*", color=COLOR_CHALLENGE)
        header.add_field(name="🎚️ Cấp", value=result["tier_display"], inline=True)
        header.add_field(name="🔮 Mana", value=f"-{result['mana_cost']} (còn `{result['mana_left']}`)", inline=True)
        await ctx.send(embed=header)

        await self._send_skill_result(ctx, actor, actor, sid, result, "🌊 Trúng Đích", target_display=shadow_actor)
        return True

    async def _send_skill_result(self, ctx, caster, caster_display, target_id: int, result: dict, title: str,
                                 target_display=None):
        """Render kết quả cast_skill() theo target_mode (dùng cho cả người chơi lẫn Bóng).
        target_display: đối tượng bị đánh (proxy/Member) — dùng cho nhánh single/aoe."""
        mode = result.get("target_mode")
        if mode is None:   # lưới an toàn cũ (không có dmg_base)
            sub = result.get("water_subtype")
            if sub == "heal":
                return await ctx.send(f"💙 {caster_display.mention} hồi **{result['heal_amount']}** Sinh Mệnh Tuần.")
            if sub == "support":
                return await ctx.send(f"🛡️ {caster_display.mention} tự gài **Né Tránh** cho đòn tới kế tiếp.")
            mode = "single"
        if mode in ("self", "ally"):
            return await ctx.send(embed=_self_effect_embed(caster_display, result))
        if mode == "team":
            amount = next(iter((result.get("shield_granted") or {}).values()), 0)
            return await ctx.send(f"🛡️ {caster_display.mention} nhận **Khiên** hấp thụ tới `{amount}` sát thương.")
        if mode == "aoe":
            return await ctx.send(embed=_combat_result_embed_aoe(caster_display, {target_id: target_display}, result))
        await ctx.send(embed=_combat_result_embed(self.bot, caster_display, target_display, title, result))

    # ------------------------------------------------------------------ lượt của Bóng
    async def _shadow_move(self, ctx, actor, shadow_actor, approach: bool):
        """Bóng áp sát / lùi ra theo _shadow_move_budget (đã nhân QTT nếu Bóng dùng được)."""
        sid = shd.shadow_id(actor.id)
        dist = self._get_dist(actor.id)
        step = self._shadow_move_budget(sid)
        if approach:
            new_dist, text = max(SHADOW_REACH, dist - step), "lao tới áp sát"
        else:
            new_dist, text = min(SHADOW_MAX_DISTANCE, dist + step), "lùi ra giữ khoảng cách"
        self._dist[actor.id] = new_dist
        await ctx.send(f"👤 {shadow_actor.mention} {text} — còn cách `{new_dist:g}` bước.")

    async def _render_shadow_turn(self, ctx, actor, shadow_actor, out: dict):
        bot = self.bot
        dots = out.get("dots") or []
        if dots:
            lines = [f"🌊 **{t['source']}** rút thêm `{t['amount']}` Sinh Mệnh Tuần của Bóng (còn `{t['hp_after']}`)." for t in dots]
            await ctx.send(embed=discord.Embed(title="🩸 DoT lên Bóng", description="\n".join(lines), color=0x5DADE2))

        act = out.get("action")
        if act == "down":
            return
        if act == "stunned":
            return await ctx.send(f"💫 {shadow_actor.mention} đang bị **Choáng** — mất lượt!")
        if act == "frozen":
            return await ctx.send(f"❄️ {shadow_actor.mention} đang bị **Đóng Băng** — mất lượt tấn công!")
        if act == "attack":
            return await ctx.send(embed=_combat_result_embed(bot, shadow_actor, actor, "⚔️ Bóng Đánh Thường", out))
        if act == "block":
            return await ctx.send(f"🛡️ {shadow_actor.mention} vào thế thủ.")
        if act == "evade":
            return await ctx.send(f"💨 {shadow_actor.mention} chuẩn bị né tránh.")
        if act == "focus":
            return await ctx.send(f"🎯 {shadow_actor.mention} đang tụ lực.")
        if act == "wskill":
            await ctx.send(f"⚔️ {shadow_actor.mention} thi triển **{out.get('skill_name', '???')}**!")
            return await ctx.send(embed=_combat_result_embed(bot, shadow_actor, actor, "⚔️ Bóng Trúng Đích", out))
        if act in ("approach", "retreat"):
            return await self._shadow_move(ctx, actor, shadow_actor, approach=(act == "approach"))
        if act == "skill":
            await ctx.send(f"🌊 {shadow_actor.mention} thi triển **{out.get('skill_name', '???')}**!")
            await self._send_skill_result(ctx, shadow_actor, shadow_actor, actor.id, out,
                                          "🌊 Bóng Trúng Đích", target_display=actor)

    # ------------------------------------------------------------------ kết thúc trận
    async def _finish(self, ctx: commands.Context, actor: discord.Member, headline: str):
        bot = self.bot
        try:
            res = shd.finish_shadow_duel(bot, actor.id)   # ghi kết quả + hoàn HP/Mana thật + xoá Bóng
        finally:
            self._dist.pop(actor.id, None)
            duel.clear_duel_transient_state(bot, actor.id)   # dọn Thủ/Né/Tụ Lực/DoT... còn sót của người chơi
            save_state(bot)

        lines = [headline]
        if res.get("practice"):
            lines.append("🎯 Trận luyện tập với Bóng — không ảnh hưởng Tranh Danh.")
        elif res.get("saint_trial"):
            if res.get("player_won"):
                if res.get("saint_promoted"):
                    lines.append("🌟 **Bạn đã đánh bại Bóng Thánh và được phong Kiếm Thánh!**")
                elif res.get("reason") == "saint_exists":
                    lines.append("⚠️ Bạn thắng Bóng, nhưng trong lúc đấu đã có Thánh khác cùng lưu phái xuất hiện — "
                                 "bạn phải Thử Thánh với người thật.")
                elif res.get("recorded"):
                    lines.append("📜 Chiến thắng đã được ghi nhận cho Thử Thánh.")
                else:
                    lines.append("⚠️ Chiến thắng chưa được ghi nhận cho Thử Thánh.")
            elif res.get("surrendered"):
                lines.append("🏳️ Bạn bỏ cuộc trước Bóng Thánh — chờ một thời gian ngắn rồi được Thử Thánh lại.")
            elif res.get("recorded"):
                lines.append("⏳ Bạn thua Bóng Thánh — bắt đầu thời gian chờ Thử Thánh.")
        elif res.get("player_won"):
            if res.get("promoted") or res.get("king_promoted"):
                lines.append("👑 **Bạn đã đánh bại Bóng và được phong Kiếm Vương!**")
            elif res.get("recorded"):
                lines.append("📜 Chiến thắng đã được ghi nhận cho Tranh Danh.")
        elif res.get("player_won") is False and res.get("recorded"):
            lines.append("⏳ Bạn thua Bóng — bắt đầu thời gian chờ Tranh Danh.")
        lines.append("_HP và Mana thật của bạn đã được hoàn về mức trước trận._")
        embed = discord.Embed(title="🌑 Trận Với Bóng Kết Thúc", description="\n".join(lines), color=COLOR_RESULT)
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(ShadowDuelCog(bot))
