"""cogs/personal_skill_duel.py

Lệnh cho "Đấu Ma Pháp" (Personal Skill Duel) — wiring Discord cho core/personal_skill_duel.py
(logic thuần đã có sẵn: attack/block/evade/focus/kynang, không Clash, đánh thẳng vào
Sinh Mệnh Tuần THẬT theo %, Ướt Sũng/Đóng Băng, Thông Thạo Skill). Cog này CHỈ lo:
    1. `/duel_challenge` — thách đấu 1 người khác (buttons Chấp Nhận/Từ Chối); BỎ TRỐNG target = đấu Bóng.
    2. `/duel_attack` `/duel_skill` `/duel_block` `/duel_evade` `/duel_focus` — 5 hành
       động, gọi thẳng 5 hàm public tương ứng của core/personal_skill_duel.py.
    3. `/duel_status` — xem nhanh HP/Mana/Ướt Sũng/Đóng Băng/Thế Thủ của cả 2 bên.
    4. `/duel_surrender` — đầu hàng giữa chừng.

TÁCH HẲN khỏi cogs/combat.py (PvP Identity `/fight`) — KHÔNG dùng chung bất kỳ tên
lệnh nào, không đụng `bot.active_dungeons`/battle state của hệ đó. Trạng thái "ai đang
đấu với ai" ở đây là RIÊNG: `bot.active_personal_duels` (dict[user_id, user_id đối thủ]
— ghi CẢ 2 CHIỀU, để tra cứu O(1) từ bất kỳ bên nào).

⚠️ QUYỀN SỞ HỮU SKILL: lặp lại ĐÚNG logic `_is_owner_or_admin()`/`_has_skill()` của
cogs/personal_skills.py (không import chéo Cog khác, xem quy ước cogs/id_give.py) —
Owner/Admin bỏ qua kiểm tra sở hữu, người thường phải có skill trong
`bot.player_personal_skills` mới `/duel_skill` được.

⚠️ Sát thương ở đây trừ THẲNG vào Sinh Mệnh Tuần (Hardcore HP) THẬT — về 0 sẽ khiến
toàn bộ hệ khoá lệnh chung của bot kích hoạt (core/economy.py::is_hardcore_hp_locked),
y hệt tử trận Dungeon. Cog này tự phát hiện lúc đối thủ vừa cạn (`_maybe_end_by_ko`) để
kết thúc trận NGAY, đồng bộ role Đã Chết (core/hardcore_roles.py) và dọn state tạm thời
(core/personal_skill_duel.py::clear_duel_transient_state) cho CẢ 2 bên.

===================================================================
🗺️ VỊ TRÍ CHIẾN TRƯỜNG (MỚI) — TÍCH HỢP `core/field_position.py` + `data/channel_maps.py`:
===================================================================
NẾU `/duel_challenge` được CHẤP NHẬN ở 1 kênh Discord thật đã map vào
`config.FIELD_CHANNEL_IDS` (Admin tự cấu hình theo từng channel_key, xem config.py) ->
Cog TỰ ĐỘNG spawn vị trí 3D cho CẢ 2 bên (spawn_a/spawn_b của map đó), kích hoạt:
    - `!move <bắc/nam/đông/tây> <số_bước>` — lệnh MỚI DUY NHẤT, PREFIX THUẦN
      (commands.command, KHÔNG hybrid_command) — KHÔNG tốn thêm slot Slash Command
      (Cog này đã có 8 slash command sẵn, xem cảnh báo ở đầu conversation gốc).
      Dùng THOẢI MÁI, không giới hạn theo lượt/Ô Hành Động nào (Đấu Ma Pháp không có
      khái niệm lượt cố định — ai gõ lệnh trước hành động trước) — NHƯNG mỗi lần gọi
      `!move` vẫn tự tick buff di chuyển giảm 1 (coi 1 lần gọi `!move` = 1 "lượt di
      chuyển" cho MỤC ĐÍCH đếm ngược thời lượng buff, xem core/field_position.py::
      tick_move_buffs() — quyết định thiết kế riêng của Cog này, module field_position
      không tự biết gì về khái niệm lượt).
    - `/duel_attack` và `/duel_skill` (CHỈ subtype gây sát thương thật — flood/
      physical/freeze/generic, KHÔNG áp cho heal/support vì 2 subtype đó không đụng
      target) tự kiểm tra khoảng cách TRƯỚC khi cho đánh — chưa đủ gần
      (ATTACK_RANGE_STEPS, mặc định 2 bước) thì báo "còn cách X bước", KHÔNG trừ
      Mana/không resolve đòn gì cả.
    - `/duel_skill` dùng 1 trong 4 Kỹ Năng di chuyển đã khai ở
      core/field_position.py::MOVEMENT_SKILLS (water_walking, water_current_arrow,
      underwater_breathing, dash) -> NGOÀI hiệu ứng combat bình thường của nó (Mana/
      Thông Thạo/support tự gài Evade — KHÔNG sửa core/personal_skill_duel.py) CÒN
      TỰ ĐỘNG cấp thêm buff di chuyển (băng/lặn qua Nước Sâu, tăng tốc) cho người cast.

Kênh KHÔNG map vào `config.FIELD_CHANNEL_IDS` -> TOÀN BỘ phần trên là NO-OP hoàn
toàn, trận chạy Y HỆT trước khi có tính năng này (không /move, không check khoảng
cách) — an toàn ngược 100% cho mọi kênh chưa cấu hình hoặc DM.

State vị trí RIÊNG, KHÔNG đụng `core/personal_skill_duel.py` (module đó cố tình
không biết gì về không gian):
    - `bot.duel_field_map`   : dict[user_id, channel_key] — kênh/bản đồ trận CỦA
      người đó đang gắn (cố định từ lúc /duel_challenge được CHẤP NHẬN, không đổi
      theo kênh gọi lệnh sau đó).
    - `bot.duel_field_state` : dict[user_id, field_state] — field_state là dict
      x/y/z/move_buffs do core/field_position.py::new_field_state() tạo.
Cả 2 dict đều bị dọn sạch (pop cho CẢ 2 bên) ngay khi `_end_duel()` chạy — TRÁNH vị
trí của trận VỪA XONG rò rỉ sang trận KẾ TIẾP với đối thủ khác.
"""
import types
from typing import Optional

import discord
from discord.ext import commands
from discord import app_commands

import config
from config import COLOR_CHALLENGE, COLOR_RESULT, COLOR_EQUIP, CREATOR_ID
from core import personal_skill_duel as duel
from core import economy
from core import shadow_duel as shd
from core import user_level
from core import field_position as fp
from core.hardcore_roles import sync_dead_role_for_member
from core.storage import save_state
from data.personal_skills import PERSONAL_SKILLS, get_skill_by_name
from data.channel_maps import get_channel_map
from data.sword_train_story import (PROMOTION_FRAMES, build_king_promotion_story, build_title_match_loss_story,
                                    build_saint_promotion_story, build_saint_trial_loss_story)
from data import sword_path_stage4 as sword_s4

CHALLENGE_TIMEOUT_SECONDS = 120

# 📏 Tầm đánh mặc định khi trận có Vị Trí Chiến Trường — xác nhận với người dùng,
# giống hệt ATTACK_RANGE của cogs/field_duel.py cũ (PvP Identity, KHÔNG liên quan
# module này — 2 hệ độc lập, chỉ tình cờ dùng chung con số).
ATTACK_RANGE_STEPS = 2

# Nhãn hiển thị ngắn cho từng "type" buff di chuyển (core/field_position.py::
# MOVEMENT_SKILLS) — dùng lúc báo tin kích hoạt buff ở /duel_skill.
_MOVE_EFFECT_LABELS: dict[str, str] = {
    fp.MOVE_CROSS_DEEP_WATER: "băng qua Nước Sâu như Đất Liền",
    fp.MOVE_DIVE_DEEP_WATER: "lặn qua Nước Sâu (chậm như Nước Nông)",
    fp.MOVE_SPEED_MULT: "tăng tốc di chuyển",
}

_DIRECTION_DELTAS: dict[str, tuple[int, int]] = {
    "bac": (0, 1), "bắc": (0, 1),
    "nam": (0, -1),
    "dong": (1, 0), "đông": (1, 0),
    "tay": (-1, 0), "tây": (-1, 0),
}


def _hp_bar(current: int, cap: int, length: int = 10) -> str:
    if cap <= 0:
        return "⬛" * length + " `0/0`"
    ratio = max(0.0, min(1.0, current / cap))
    filled = round(ratio * length)
    block = "🟥" if current <= 0 else ("🟨" if ratio <= 0.3 else "🟩")
    bar = block * filled + "⬛" * (length - filled)
    return f"{bar} `{current}/{cap}`"


# =================================================================
# 🗺️ Vị Trí Chiến Trường — state riêng + helper, xem docstring đầu file.
# =================================================================
def _field_maps(bot) -> dict:
    if not hasattr(bot, "duel_field_map"):
        bot.duel_field_map = {}
    return bot.duel_field_map


def _field_states(bot) -> dict:
    if not hasattr(bot, "duel_field_state"):
        bot.duel_field_state = {}
    return bot.duel_field_state


def _channel_key_for_id(channel_id: int, bot=None, guild_id: int | None = None) -> str | None:
    """channel_key ứng với `channel_id` — nếu truyền `bot` + `guild_id` (mới thêm, xem
    core/guild_config.py), tra ĐÚNG pool kênh RIÊNG của server đó TRƯỚC (đăng ký qua
    `/duel_add_channel`, KHÔNG cần sửa `.env`), fallback `config.FIELD_CHANNEL_IDS`
    (`.env` toàn cục) nếu chưa đăng ký gì — dùng chung
    `guild_config.resolve_map_key_for_channel()`, ĐÚNG fallback order với
    cogs/personal_skills.py::resolve_channel_map(). Không truyền `bot`/`guild_id`
    (mặc định None) -> hành vi CŨ, chỉ dò `.env`."""
    if bot is not None and guild_id is not None:
        from core import guild_config as gcfg
        return gcfg.resolve_map_key_for_channel(bot, guild_id, channel_id)
    for key, cid in config.FIELD_CHANNEL_IDS.items():
        if cid and cid == channel_id:
            return key
    return None


def spawn_field_positions(bot, channel_id: int, a_id: int, b_id: int, guild_id: int | None = None) -> bool:
    """Gọi ĐÚNG 1 LẦN ngay khi 1 trận Đấu Ma Pháp được CHẤP NHẬN (DuelChallengeView.accept)
    — spawn vị trí 3D cho CẢ 2 bên NẾU `channel_id` khớp 1 channel_key đã cấu hình VÀ
    channel_key đó có bản đồ thật trong data/channel_maps.py. No-op (trả False, KHÔNG
    tạo state gì) nếu không khớp — trận chạy như bình thường, không có Vị Trí Chiến
    Trường.

    `guild_id` — TÙY CHỌN (mới thêm): truyền vào để ưu tiên tra pool kênh RIÊNG của
    server đó trước `.env` toàn cục, xem docstring `_channel_key_for_id()`."""
    channel_key = _channel_key_for_id(channel_id, bot=bot, guild_id=guild_id)
    if channel_key is None:
        return False
    chan_map = get_channel_map(channel_key)
    if chan_map is None:
        return False

    maps = _field_maps(bot)
    states = _field_states(bot)
    maps[a_id] = channel_key
    maps[b_id] = channel_key
    states[a_id] = fp.new_field_state(chan_map.spawn_a)
    states[b_id] = fp.new_field_state(chan_map.spawn_b)
    return True


def get_field_context(bot, user_id: int):
    """(chan_map, field_state) của trận `user_id` đang đấu — (None, None) nếu trận đó
    KHÔNG có Vị Trí Chiến Trường (kênh chưa cấu hình lúc chấp nhận thách đấu, hoặc
    `user_id` hiện không trong trận nào)."""
    channel_key = _field_maps(bot).get(user_id)
    if channel_key is None:
        return None, None
    chan_map = get_channel_map(channel_key)
    state = _field_states(bot).get(user_id)
    if chan_map is None or state is None:
        return None, None
    return chan_map, state


def clear_field_state(bot, a_id: int, b_id: int) -> None:
    """Dọn sạch vị trí của CẢ 2 bên — gọi cùng lúc unregister_duel()/
    clear_duel_transient_state() mỗi khi 1 trận kết thúc."""
    _field_maps(bot).pop(a_id, None)
    _field_maps(bot).pop(b_id, None)
    _field_states(bot).pop(a_id, None)
    _field_states(bot).pop(b_id, None)


class DuelChallengeView(discord.ui.View):
    """2 nút Chấp Nhận/Từ Chối — CHỈ `target` bấm được (interaction_check)."""

    def __init__(self, bot, challenger: discord.Member, target: discord.Member):
        super().__init__(timeout=CHALLENGE_TIMEOUT_SECONDS)
        self.bot = bot
        self.challenger = challenger
        self.target = target
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.target.id:
            await interaction.response.send_message(
                "❌ Lời thách đấu này không gửi cho bạn!", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="⚔️ Chấp Nhận", style=discord.ButtonStyle.danger)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        register_duel(self.bot, self.challenger.id, self.target.id)
        has_field = spawn_field_positions(
            self.bot, interaction.channel.id, self.challenger.id, self.target.id,
            guild_id=getattr(interaction.guild, "id", None),
        )
        for child in self.children:
            child.disabled = True

        desc = (
            f"{self.challenger.mention} 🆚 {self.target.mention}\n\n"
            "Dùng `/duel_attack` (tay không), `/duel_skill <tên>` (tốn Mana), "
            "`/duel_block`, `/duel_evade`, `/duel_focus` — không cần chờ lượt, "
            "cứ gõ lệnh là hành động ngay. `/duel_status` để xem tình hình, "
            "`/duel_surrender` để đầu hàng."
        )
        if has_field:
            desc += (
                "\n\n🗺️ Kênh này có **Vị Trí Chiến Trường** — dùng `!move <bắc/nam/"
                "đông/tây> <số_bước>` để di chuyển, cần vào tầm "
                f"**≤{ATTACK_RANGE_STEPS} bước** mới tấn công được."
            )
        embed = discord.Embed(title="⚔️ Đấu Ma Pháp Bắt Đầu!", description=desc, color=COLOR_CHALLENGE)
        await interaction.response.edit_message(embed=embed, view=self)
        self.stop()

    @discord.ui.button(label="🚫 Từ Chối", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        for child in self.children:
            child.disabled = True
        embed = discord.Embed(
            title="🚫 Đã Từ Chối",
            description=f"{self.target.mention} không nhận lời thách đấu của {self.challenger.mention}.",
            color=COLOR_RESULT,
        )
        await interaction.response.edit_message(embed=embed, view=self)
        self.stop()

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


# ---------------------------------------------------------------
# 🗂️ State "ai đang đấu với ai" — RIÊNG cho Đấu Ma Pháp, không đụng gì tới
# bot.active_dungeons/PvP Identity thường.
# ---------------------------------------------------------------
def _duels(bot) -> dict:
    if not hasattr(bot, "active_personal_duels"):
        bot.active_personal_duels = {}
    return bot.active_personal_duels


def register_duel(bot, a_id: int, b_id: int) -> None:
    d = _duels(bot)
    d[a_id] = b_id
    d[b_id] = a_id


def get_opponent_id(bot, user_id: int) -> int | None:
    return _duels(bot).get(user_id)


def unregister_duel(bot, a_id: int, b_id: int) -> None:
    _duels(bot).pop(a_id, None)
    _duels(bot).pop(b_id, None)


class PersonalSkillDuelCog(commands.Cog):
    """Cog chứa toàn bộ lệnh /duel_* cho Đấu Ma Pháp + `!move` (Vị Trí Chiến Trường)."""

    def __init__(self, bot):
        self.bot = bot

    # ---------------------------------------------------------------
    def _is_owner_or_admin(self, user: discord.abc.User) -> bool:
        if user.id == CREATOR_ID:
            return True
        guild_perms = getattr(user, "guild_permissions", None)
        return guild_perms is not None and guild_perms.administrator

    def _has_skill(self, user_id: int, skill_key: str) -> bool:
        owned = getattr(self.bot, "player_personal_skills", {}).get(user_id, set())
        return skill_key in owned

    async def _resolve_member(self, ctx: commands.Context, user_id: int) -> discord.Member | None:
        if user_id < 0:   # Bóng (core/shadow_duel.py): đối tượng giả có mention/display_name
            owner = ctx.guild.get_member(-user_id) if ctx.guild else None
            name = f"Bóng của {owner.display_name}" if owner else "Bóng"
            return types.SimpleNamespace(id=user_id, mention=f"**{name}**", display_name=name)
        member = ctx.guild.get_member(user_id) if ctx.guild else None
        if member is not None:
            return member
        try:
            return await ctx.guild.fetch_member(user_id)
        except (discord.HTTPException, AttributeError):
            return None

    # =================================================================
    # ⚔️ /duel_challenge — thách đấu
    # =================================================================
    @commands.hybrid_command(
        name="duel_challenge",
        description="Thách đấu 1 người khác trong Đấu Ma Pháp. Bỏ trống người = đấu Bóng (bản sao của bạn) để Tranh Danh.",
    )
    @app_commands.describe(target="Người bạn muốn thách đấu (bỏ trống = đấu Bóng của chính bạn)")
    async def duel_challenge(self, ctx: commands.Context, target: Optional[discord.Member] = None):
        author = ctx.author
        if target is None:
            # Không chọn ai -> đấu Bóng (core/shadow_duel.py). Gộp vào /duel_challenge để KHÔNG tốn thêm slot Slash.
            await self._start_shadow_duel(ctx)
            return
        if target.id == author.id:
            await ctx.send("❌ Không thể tự thách đấu chính mình!", ephemeral=True)
            return
        if target.bot:
            await ctx.send("❌ Không thể thách đấu bot!", ephemeral=True)
            return
        if get_opponent_id(self.bot, author.id) is not None:
            await ctx.send("❌ Bạn đang trong 1 trận Đấu Ma Pháp khác — `/duel_surrender` trước đã.", ephemeral=True)
            return
        if get_opponent_id(self.bot, target.id) is not None:
            await ctx.send(f"❌ {target.mention} đang bận đấu với người khác rồi.", ephemeral=True)
            return
        if economy.is_hardcore_hp_locked(self.bot, author.id):
            await ctx.send("❌ Bạn đang cạn Sinh Mệnh Tuần — không thể thách đấu lúc này.", ephemeral=True)
            return
        if economy.is_hardcore_hp_locked(self.bot, target.id):
            await ctx.send(f"❌ {target.mention} đang cạn Sinh Mệnh Tuần — không thể đấu lúc này.", ephemeral=True)
            return

        embed = discord.Embed(
            title="⚔️ Lời Thách Đấu Ma Pháp",
            description=(
                f"{author.mention} thách đấu {target.mention}!\n\n"
                "*(Không `/equip` Id — đánh nhau bằng chính Kỹ Năng Cá Nhân. Sát thương trừ "
                "THẲNG vào Sinh Mệnh Tuần thật theo %, cạn hẳn coi như thua trận.)*"
            ),
            color=COLOR_CHALLENGE,
        )
        embed.set_footer(text=f"Hết hạn sau {CHALLENGE_TIMEOUT_SECONDS}s nếu không phản hồi.")
        view = DuelChallengeView(self.bot, author, target)
        msg = await ctx.send(content=target.mention, embed=embed, view=view)
        view.message = msg

    @duel_challenge.error
    async def _on_challenge_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        raise error

    # =================================================================
    # 🏳️ /duel_surrender — đầu hàng
    # =================================================================
    @commands.hybrid_command(name="duel_surrender", description="Đầu hàng trận Đấu Ma Pháp hiện tại.")
    async def duel_surrender(self, ctx: commands.Context):
        opponent_id = get_opponent_id(self.bot, ctx.author.id)
        if opponent_id is None:
            await ctx.send("❌ Bạn không trong trận Đấu Ma Pháp nào.", ephemeral=True)
            return
        if opponent_id < 0:
            await self._end_shadow_duel(ctx, ctx.author.id)   # rút lui khỏi Bóng: không ghi thắng/thua
            return
        opponent = await self._resolve_member(ctx, opponent_id)
        await self._end_duel(ctx, winner_id=opponent_id, loser_id=ctx.author.id,
                              reason="Đầu hàng", winner_member=opponent, loser_member=ctx.author)

    # =================================================================
    # 📊 /duel_status
    # =================================================================
    @commands.hybrid_command(name="duel_status", description="Xem tình hình trận Đấu Ma Pháp hiện tại của bạn.")
    async def duel_status(self, ctx: commands.Context):
        opponent_id = get_opponent_id(self.bot, ctx.author.id)
        if opponent_id is None:
            await ctx.send("❌ Bạn không trong trận Đấu Ma Pháp nào.", ephemeral=True)
            return
        opponent = await self._resolve_member(ctx, opponent_id)
        opp_name = opponent.display_name if opponent else f"`{opponent_id}`"

        embed = discord.Embed(title="📊 Tình Hình Đấu Ma Pháp", color=COLOR_EQUIP)
        for label, uid, name in (
            ("🧍 Bạn", ctx.author.id, ctx.author.display_name),
            ("🎯 Đối Thủ", opponent_id, opp_name),
        ):
            cap = economy.hardcore_hp_cap(self.bot, uid)
            hp = economy.get_hardcore_hp(self.bot, uid)
            mana_now, mana_cap = user_level.get_mana(self.bot, uid)
            soaked = duel.get_soaked_stacks(self.bot, uid)
            frozen = duel.is_frozen(self.bot, uid)
            defense = duel.peek_defense(self.bot, uid)
            def_text = {"block": "🛡️ Thủ Thế", "evade": "💨 Né Tránh"}.get(
                defense["kind"] if defense else None, "—"
            )
            lines = [
                f"❤️ HP: {_hp_bar(hp, cap)}",
                f"🔮 Mana: `{mana_now}/{mana_cap}`",
                f"💧 Ướt Sũng: `{soaked}/{duel.SOAKED_MAX_STACKS}`" + (" ❄️ ĐANG ĐÓNG BĂNG" if frozen else ""),
                f"🎭 Đang gài: {def_text}",
            ]
            uid_chan_map, field_state = get_field_context(self.bot, uid)
            if field_state is not None:
                lines.append(f"🗺️ Vị trí: {fp.describe_position(field_state, uid_chan_map)}")
            embed.add_field(name=label, value="\n".join(lines), inline=True)

        _, my_state = get_field_context(self.bot, ctx.author.id)
        _, opp_state = get_field_context(self.bot, opponent_id)
        if my_state is not None and opp_state is not None:
            embed.add_field(
                name="📏 Khoảng Cách",
                value=f"{fp.describe_distance(my_state, opp_state)} (cần ≤{ATTACK_RANGE_STEPS} bước để tấn công)",
                inline=False,
            )
        await ctx.send(embed=embed)

    # =================================================================
    # ⚔️ /duel_attack — đánh thường, không tốn Mana
    # =================================================================
    @commands.hybrid_command(name="duel_attack", description="[Đấu Ma Pháp] Đánh thường tay không (không tốn Mana).")
    async def duel_attack(self, ctx: commands.Context):
        opponent_id = await self._precheck(ctx)
        if opponent_id is None:
            return
        if await self._check_frozen(ctx):
            await self._shadow_reply(ctx, opponent_id)
            return
        if await self._check_range(ctx, opponent_id):
            return

        result = duel.do_attack(self.bot, ctx.author.id, opponent_id)
        save_state(self.bot)
        await self._send_incoming_result(ctx, opponent_id, "👊 Đánh Thường", result)
        if not await self._maybe_end_by_ko(ctx, opponent_id):
            await self._shadow_reply(ctx, opponent_id)

    # =================================================================
    # 🌊 /duel_skill — dùng Kỹ Năng Cá Nhân hệ Thuỷ
    # =================================================================
    @commands.hybrid_command(name="duel_skill", description="[Đấu Ma Pháp] Dùng 1 Kỹ Năng Cá Nhân hệ Thuỷ (tốn Mana).")
    @app_commands.describe(ten_skill="Tên CHÍNH XÁC của Kỹ Năng (xem /kynang_list)")
    async def duel_skill(self, ctx: commands.Context, *, ten_skill: str):
        opponent_id = await self._precheck(ctx)
        if opponent_id is None:
            return

        found = get_skill_by_name(ten_skill)
        if found is None:
            await ctx.send(f"❌ Không tìm thấy Kỹ Năng nào tên `{ten_skill}` (xem `/kynang_list`).", ephemeral=True)
            return
        skill_key, skill_data = found

        if not self._is_owner_or_admin(ctx.author) and not self._has_skill(ctx.author.id, skill_key):
            await ctx.send(f"❌ Bạn chưa sở hữu Kỹ Năng **{skill_data['name']}**.", ephemeral=True)
            return

        if await self._check_frozen(ctx):
            await self._shadow_reply(ctx, opponent_id)
            return

        # 📏 Chỉ cần vào tầm nếu Skill THẬT SỰ nhắm vào đối thủ (flood/physical/freeze/
        # generic) — heal/support tự áp lên chính mình, không cần khoảng cách gì cả.
        # classify_water_subtype() là hàm THUẦN, gọi trước ở đây KHÔNG ảnh hưởng gì tới
        # kết quả cast_skill() thật sẽ gọi lại đúng hàm này bên trong nó.
        subtype_preview = duel.classify_water_subtype(skill_data)
        if subtype_preview not in ("heal", "support") and await self._check_range(ctx, opponent_id):
            return

        # ⚠️ in_duel=True — hợp lệ ở đây vì dòng này nằm NGAY SAU self._precheck(ctx)
        # phía trên (đã return sớm nếu opponent_id is None), tức chắc chắn đang trong
        # 1 trận Đấu Ma Pháp thật. Từ bản cast_skill() mới, tham số này BẮT BUỘC — xem
        # core/personal_skill_duel.py::cast_skill() để biết lý do (lớp chặn thứ 2,
        # độc lập với _precheck() ở Cog).
        result = duel.cast_skill(self.bot, ctx.author.id, opponent_id, skill_key, in_duel=True)
        if not result["ok"]:
            reason = result["reason"]
            if reason == "not_in_duel":
                # Về lý thuyết KHÔNG nên xảy ra (đã _precheck() ở trên rồi) — giữ
                # nhánh này chỉ để phòng hờ + thông báo rõ ràng thay vì rơi vào else
                # chung chung, nếu sau này có đường gọi cast_skill() khác quên precheck.
                await ctx.send("❌ Bạn không trong trận Đấu Ma Pháp nào — dùng `/duel_challenge` trước.", ephemeral=True)
            elif reason == "not_water_element":
                await ctx.send(f"❌ **{result['skill_name']}** không thuộc hệ Thuỷ — Đấu Ma Pháp hiện chỉ hỗ trợ hệ này.", ephemeral=True)
            elif reason == "not_enough_mana":
                await ctx.send(
                    f"❌ Không đủ Mana cho **{result['skill_name']}** — cần `{result['cost']}`, hiện có `{result['mana_now']}`.",
                    ephemeral=True,
                )
            else:
                await ctx.send("❌ Không thể dùng Kỹ Năng này lúc này.", ephemeral=True)
            return

        save_state(self.bot)
        await self._send_skill_result(ctx, opponent_id, result)

        # 🗺️ Kỹ Năng di chuyển (water_walking/water_current_arrow/underwater_breathing/
        # dash) -> CỘNG THÊM buff di chuyển cho người cast, KHÔNG thay đổi gì kết quả
        # combat vừa xử lý ở trên (result đã "ok" rồi, đây chỉ là hiệu ứng phụ).
        if fp.is_movement_skill(skill_key):
            _, my_state = get_field_context(self.bot, ctx.author.id)
            if my_state is not None:
                effect = fp.apply_move_buff(my_state, skill_key)
                if effect is not None:
                    label = _MOVE_EFFECT_LABELS.get(effect["type"], "buff di chuyển")
                    if effect["type"] == fp.MOVE_SPEED_MULT:
                        label += f" x{effect.get('value', 1)}"
                    await ctx.send(
                        f"🗺️ Kích hoạt **{label}** — kéo dài **{effect['duration_turns']}** lần `!move` kế tiếp."
                    )

        subtype = result["water_subtype"]
        ended = False
        if subtype not in ("heal", "support"):
            ended = await self._maybe_end_by_ko(ctx, opponent_id)
        if not ended:
            await self._shadow_reply(ctx, opponent_id)

    # =================================================================
    # 🛡️ /duel_block · 💨 /duel_evade · 🎯 /duel_focus
    # =================================================================
    @commands.hybrid_command(name="duel_block", description="[Đấu Ma Pháp] Gài Thủ Thế — giảm 50% sát thương đòn tới.")
    async def duel_block(self, ctx: commands.Context):
        opp = await self._precheck(ctx)
        if opp is None:
            return
        duel.do_block(self.bot, ctx.author.id)
        await ctx.send(f"🛡️ {ctx.author.mention} vào Thủ Thế — giảm 50% sát thương đòn tới (không chặn được Thuỷ Cấp Trung/Vật Lý).")
        await self._shadow_reply(ctx, opp)

    @commands.hybrid_command(name="duel_evade", description="[Đấu Ma Pháp] Gài Né Tránh — 50% cơ hội né sạch đòn tới.")
    async def duel_evade(self, ctx: commands.Context):
        opp = await self._precheck(ctx)
        if opp is None:
            return
        duel.do_evade(self.bot, ctx.author.id)
        await ctx.send(f"💨 {ctx.author.mention} sẵn sàng Né Tránh — 50% cơ hội né sạch đòn tới.")
        await self._shadow_reply(ctx, opp)

    @commands.hybrid_command(name="duel_focus", description="[Đấu Ma Pháp] Tụ Lực — +50% sát thương cho đòn tấn công kế tiếp.")
    async def duel_focus(self, ctx: commands.Context):
        opp = await self._precheck(ctx)
        if opp is None:
            return
        duel.do_focus(self.bot, ctx.author.id)
        await ctx.send(f"🎯 {ctx.author.mention} đang Tụ Lực — đòn tấn công kế tiếp +50% sát thương.")
        await self._shadow_reply(ctx, opp)

    # =================================================================
    # 🗺️ !move — di chuyển trong Vị Trí Chiến Trường (PREFIX THUẦN, KHÔNG hybrid —
    # KHÔNG tốn slot Slash Command, xem docstring đầu file).
    # =================================================================
    # 🛠️ ĐÃ SỬA: trước đây khai `@commands.command(name="move")` ở ĐÂY và cả ở
    # cogs/personal_skills.py::move_cmd -> discord.py ném CommandRegistrationError, cog Đấu Ma
    # Pháp KHÔNG nạp được (mất luôn duel_challenge/duel_status/duel_surrender...). Giờ chỉ còn
    # MỘT lệnh `!move` (personal_skills.move_cmd); khi người gõ đang trong trận Đấu có Vị Trí
    # Chiến Trường, lệnh đó gọi hàm này. Đây KHÔNG còn là lệnh nữa, chỉ là hàm nội bộ.
    def in_duel_field(self, user_id: int) -> bool:
        """True nếu `user_id` đang trong trận Đấu Ma Pháp CÓ Vị Trí Chiến Trường."""
        if get_opponent_id(self.bot, user_id) is None:
            return False
        chan_map, _state = get_field_context(self.bot, user_id)
        return chan_map is not None

    async def duel_move(self, ctx: commands.Context, huong: str, so_buoc: int):
        opponent_id = get_opponent_id(self.bot, ctx.author.id)
        if opponent_id is None:
            await ctx.send("❌ Bạn không trong trận Đấu Ma Pháp nào.")
            return

        chan_map, state = get_field_context(self.bot, ctx.author.id)
        if chan_map is None:
            await ctx.send("❌ Trận này không diễn ra ở kênh có Vị Trí Chiến Trường — không có gì để `!move` cả.")
            return

        huong_key = huong.lower()
        if huong_key not in _DIRECTION_DELTAS or so_buoc <= 0:
            await ctx.send("❌ Cú pháp: `!move <bắc/nam/đông/tây> <số_bước>` (VD `!move đông 3`).")
            return

        dx, dy = _DIRECTION_DELTAS[huong_key]
        target_x = state["x"] + dx * so_buoc
        target_y = state["y"] + dy * so_buoc

        # Mỗi lần gọi !move = 1 "lượt di chuyển" cho MỤC ĐÍCH đếm ngược buff — xem
        # docstring đầu file (quyết định thiết kế riêng của Cog, không có khái niệm
        # lượt cố định nào khác ở Đấu Ma Pháp).
        expired = fp.tick_move_buffs(state)
        result = fp.resolve_move(chan_map, state, target_x, target_y)

        lines = [
            f"🧍 Vị trí mới: {fp.describe_position(state, chan_map)}",
            f"👣 Đi được **{result['steps_taken']}** bước.",
        ]
        if result["blocked_by_deep_water"]:
            lines.append("🌊 Bị **Nước Sâu** chặn lại — cần Kỹ Năng di chuyển (VD Thủy Diện Bộ Hành) mới băng qua được.")
        if expired:
            names = [PERSONAL_SKILLS[k]["name"] for k in expired if k in PERSONAL_SKILLS]
            if names:
                lines.append(f"⌛ Buff di chuyển vừa hết hạn: {', '.join(names)}.")

        opp_state = _field_states(self.bot).get(opponent_id)
        if opp_state is not None:
            dist_text = fp.describe_distance(state, opp_state)
            in_range = fp.distance_3d(state, opp_state) <= ATTACK_RANGE_STEPS
            lines.append(f"📏 Khoảng cách tới đối thủ: **{dist_text}**" + (" — trong tầm đánh!" if in_range else ""))

        await ctx.send("\n".join(lines))

    # =================================================================
    # Helpers dùng chung
    # =================================================================
    async def _precheck(self, ctx: commands.Context) -> int | None:
        """None + đã tự gửi lỗi nếu KHÔNG trong trận nào — ngược lại trả về id đối thủ."""
        opponent_id = get_opponent_id(self.bot, ctx.author.id)
        if opponent_id is None:
            await ctx.send("❌ Bạn không trong trận Đấu Ma Pháp nào — dùng `/duel_challenge` trước.", ephemeral=True)
            return None
        return opponent_id

    async def _check_frozen(self, ctx: commands.Context) -> bool:
        """True + đã tự gửi thông báo nếu VỪA tiêu thụ Đóng Băng (mất lượt này)."""
        if duel.consume_frozen(self.bot, ctx.author.id):
            await ctx.send(f"❄️ {ctx.author.mention} đang bị **Đóng Băng** — mất lượt này!")
            return True
        return False

    async def _check_range(self, ctx: commands.Context, opponent_id: int) -> bool:
        """True + đã tự gửi thông báo nếu trận CÓ Vị Trí Chiến Trường VÀ đang QUÁ XA
        (chặn đòn) — False nếu đủ gần HOẶC trận này không gắn Vị Trí Chiến Trường
        (không cần check gì cả, hành vi y hệt trước khi có tính năng này)."""
        _, my_state = get_field_context(self.bot, ctx.author.id)
        _, opp_state = get_field_context(self.bot, opponent_id)
        if my_state is None or opp_state is None:
            return False
        if fp.distance_3d(my_state, opp_state) > ATTACK_RANGE_STEPS:
            await ctx.send(
                f"📏 Còn cách **{fp.describe_distance(my_state, opp_state)}** — cần ≤{ATTACK_RANGE_STEPS} bước "
                "mới tấn công được. Dùng `!move` để tiến lại gần.",
                ephemeral=True,
            )
            return True
        return False

    async def _send_incoming_result(self, ctx: commands.Context, target_id: int, action_label: str, result: dict,
                                    attacker_name: str | None = None, image_url: str | None = None) -> None:
        target = await self._resolve_member(ctx, target_id)
        target_mention = target.mention if target else f"`{target_id}`"

        if result["evaded"]:
            outcome = f"💨 {target_mention} đã **NÉ SẠCH**!"
        elif result["block_pierced"]:
            outcome = f"🌊 Xuyên qua Thủ Thế của {target_mention} — gây **{result['damage']}** sát thương!"
        elif result["blocked"]:
            outcome = f"🛡️ {target_mention} Thủ Thế, giảm còn **{result['damage']}** sát thương."
        else:
            outcome = f"💥 Gây **{result['damage']}** sát thương lên {target_mention}."

        extra = []
        if result.get("focus_used"):
            extra.append("🎯 (đã tiêu thụ Tụ Lực, +50% dmg)")
        embed = discord.Embed(
            title=f"{action_label} — {attacker_name or ctx.author.display_name}",
            description=outcome + ("\n" + " ".join(extra) if extra else ""),
            color=COLOR_RESULT,
        )
        if image_url:
            embed.set_thumbnail(url=image_url)
        embed.add_field(
            name=f"❤️ HP {target.display_name if target else target_id}",
            value=_hp_bar(result["hp_after"], result["target_cap"]),
            inline=False,
        )
        await ctx.send(embed=embed)

    async def _send_skill_result(self, ctx: commands.Context, target_id: int, result: dict,
                                 caster_name: str | None = None) -> None:
        caster_name = caster_name or ctx.author.display_name
        prof = result["proficiency"]
        prof_line = f"📈 Thông Thạo **{result['skill_name']}**: Level `{prof['level']}`"
        if prof["leveled_up"]:
            prof_line += f" (🆙 +{prof['levels_gained']})"

        subtype = result["water_subtype"]
        if subtype == "heal":
            embed = discord.Embed(
                title=f"💙 {result['skill_name']} — {caster_name}",
                description=f"Hồi lại **{result['heal_amount']}** Sinh Mệnh Tuần cho chính mình.",
                color=COLOR_RESULT,
            )
            embed.add_field(name="❤️ HP", value=_hp_bar(result["hp_after"], result["target_cap"]), inline=False)
        elif subtype == "support":
            embed = discord.Embed(
                title=f"🛡️ {result['skill_name']} — {caster_name}",
                description="Tự gài **Né Tránh** cho chính mình (50% cơ hội né sạch đòn tới).",
                color=COLOR_RESULT,
            )
        else:
            target = await self._resolve_member(ctx, target_id)
            target_mention = target.mention if target else f"`{target_id}`"
            subtype_label = {"flood": "🌊 Thuỷ Ngập", "physical": "💥 Vật Lý", "freeze": "❄️ Băng Giá", "generic": "🌊 Thuỷ"}[subtype]

            if result["evaded"]:
                outcome = f"💨 {target_mention} đã **NÉ SẠCH**!"
            elif result["block_pierced"]:
                outcome = f"🌊 Xuyên qua Thủ Thế của {target_mention} — gây **{result['damage']}** sát thương!"
            elif result["blocked"]:
                outcome = f"🛡️ {target_mention} Thủ Thế, giảm còn **{result['damage']}** sát thương."
            else:
                outcome = f"💥 Gây **{result['damage']}** sát thương lên {target_mention}."
            if result.get("target_frozen"):
                outcome += f"\n❄️ {target_mention} bị **ĐÓNG BĂNG** — mất lượt tấn công kế tiếp!"

            embed = discord.Embed(
                title=f"{subtype_label} {result['skill_name']} — {caster_name}",
                description=outcome,
                color=COLOR_RESULT,
            )
            embed.add_field(
                name=f"❤️ HP {target.display_name if target else target_id}",
                value=_hp_bar(result["hp_after"], result["target_cap"]),
                inline=False,
            )

        embed.set_footer(text=f"{prof_line} · Mana còn lại: {result['mana_left']} (-{result['mana_cost']})")
        await ctx.send(embed=embed)

    async def _maybe_end_by_ko(self, ctx: commands.Context, target_id: int) -> bool:
        """True nếu trận đã kết thúc vì KO."""
        if not economy.is_hardcore_hp_locked(self.bot, target_id):
            return False
        if target_id < 0:
            await self._end_shadow_duel(ctx, ctx.author.id)
            return True
        target = await self._resolve_member(ctx, target_id)
        await self._end_duel(
            ctx, winner_id=ctx.author.id, loser_id=target_id,
            reason="Cạn Sinh Mệnh Tuần trong Đấu Ma Pháp",
            winner_member=ctx.author, loser_member=target, ko=True,
        )
        return True

    def _lost_saint_trial(self, loser_id: int) -> bool:
        """True nếu người thua là ứng viên Thánh đang trong cooldown Thử Thánh (vừa bị ghi thua)."""
        try:
            from core import sword_path as swp
            rec = swp.get_record(self.bot, loser_id, create=False)
            return bool(rec) and any(swp.saint_trial_status(self.bot, loser_id, k).get("cooldown", 0) > 0
                                     for k in (rec.get("classes") or {}))
        except Exception:
            return False

    def _lost_title_match(self, loser_id: int) -> bool:
        """True nếu người thua đang trong cooldown Tranh Danh (tức là ứng viên vừa bị ghi thua, không phải Vương)."""
        try:
            from core import sword_path as swp
            rec = swp.get_record(self.bot, loser_id, create=False)
            return bool(rec) and any(swp.title_match_cooldown_remaining(swp._cs(rec, k)) > 0
                                     for k in (rec.get("classes") or {}))
        except Exception:
            return False

    async def _end_duel(self, ctx: commands.Context, winner_id: int, loser_id: int, reason: str,
                         winner_member: discord.Member | None, loser_member: discord.Member | None,
                         ko: bool = False) -> None:
        unregister_duel(self.bot, winner_id, loser_id)
        # ⚔️ Đường đặc cách Siêu Cấp (kiểu Eris): ghi nhận thắng người đã thành thục Quang Tốc Trảm.
        # Gọi TRƯỚC khi dọn state; mọi lỗi ở hệ kiếm đạo không được làm hỏng việc kết thúc trận.
        outcome = {"recorded": False, "promoted": False}
        try:
            outcome = duel.record_duel_outcome(self.bot, winner_id, loser_id, ko=ko)
            if outcome["recorded"] or outcome["promoted"] or outcome.get("title_match_recorded") or outcome.get("king_promoted") \
                    or outcome.get("saint_trial_recorded") or outcome.get("saint_promoted"):
                save_state(self.bot)
        except Exception:
            pass
        duel.clear_duel_transient_state(self.bot, winner_id)
        duel.clear_duel_transient_state(self.bot, loser_id)
        clear_field_state(self.bot, winner_id, loser_id)

        if loser_member is not None:
            try:
                await sync_dead_role_for_member(self.bot, loser_member)
            except discord.HTTPException:
                pass

        winner_mention = winner_member.mention if winner_member else f"`{winner_id}`"
        loser_mention = loser_member.mention if loser_member else f"`{loser_id}`"
        embed = discord.Embed(
            title="🏆 Đấu Ma Pháp Kết Thúc",
            description=f"{winner_mention} thắng! ({loser_mention} — {reason})",
            color=COLOR_CHALLENGE,
        )
        await ctx.send(embed=embed)
        if outcome.get("newly_pending"):
            await ctx.send(embed=discord.Embed(
                title="⏳ Chờ Duyệt Đặc Cách Siêu Cấp",
                description=(f"{winner_mention} đã hạ đủ những kẻ thành thục Quang Tốc Trảm. "
                             "Chỉ còn chờ một kiếm sĩ ở cấp kiếm thuật cao nhất xem xét và phong."),
                color=COLOR_RESULT))
        if outcome.get("promoted"):
            from core import sword_path as swp
            rec = swp.get_record(self.bot, winner_id, create=False)
            cs = rec["classes"].get(outcome.get("class_key")) if rec else None
            frame = dict(PROMOTION_FRAMES["duel_champion"])
            frame["description"] = frame["description"].format(
                title=sword_s4.school_title((cs or {}).get("school")))
            await ctx.send(embed=discord.Embed(
                title=frame["title"], description=f"{winner_mention}\n\n{frame['description']}",
                color=COLOR_RESULT))
        # 👑 Tranh Danh Kiếm Vương giữa 2 người thật: phong Vương cho người thắng / khung thua cho người thua (cooldown).
        if outcome.get("king_promoted"):
            from core import sword_path as swp
            rec = swp.get_record(self.bot, winner_id, create=False)
            cs = rec["classes"].get(outcome.get("king_class_key")) if rec else None
            for i, f in enumerate(build_king_promotion_story(school_key=(cs or {}).get("school"))):
                desc = f["description"] if i else f"{winner_mention}\n\n{f['description']}"
                await ctx.send(embed=discord.Embed(title=f["title"], description=desc, color=COLOR_RESULT))
        elif outcome.get("title_match_recorded") and self._lost_title_match(loser_id):
            for i, f in enumerate(build_title_match_loss_story()):
                desc = f["description"] if i else f"{loser_mention}\n\n{f['description']}"
                await ctx.send(embed=discord.Embed(title=f["title"], description=desc, color=COLOR_RESULT))
        # 🌟 Thử Thánh (Cấp 5 -> 6): phong Kiếm Thánh cho người thắng / khung thua + cooldown cho ứng viên thua.
        if outcome.get("saint_promoted"):
            from core import sword_path as swp
            rec = swp.get_record(self.bot, winner_id, create=False)
            cs = rec["classes"].get(outcome.get("saint_class_key")) if rec else None
            for i, f in enumerate(build_saint_promotion_story(school_key=(cs or {}).get("school"))):
                desc = f["description"] if i else f"{winner_mention}\n\n{f['description']}"
                await ctx.send(embed=discord.Embed(title=f["title"], description=desc, color=COLOR_RESULT))
        elif outcome.get("saint_trial_recorded") and self._lost_saint_trial(loser_id):
            for i, f in enumerate(build_saint_trial_loss_story()):
                desc = f["description"] if i else f"{loser_mention}\n\n{f['description']}"
                await ctx.send(embed=discord.Embed(title=f["title"], description=desc, color=COLOR_RESULT))


    # =================================================================
    # 🌑 Tranh Danh với Bóng (core/shadow_duel.py) — gọi bằng `/duel_challenge` BỎ TRỐNG target
    # (không phải lệnh riêng -> không tốn slot Slash Command).
    # =================================================================
    async def _start_shadow_duel(self, ctx: commands.Context):
        author = ctx.author
        if get_opponent_id(self.bot, author.id) is not None:
            await ctx.send("❌ Bạn đang trong 1 trận Đấu Ma Pháp khác — `/duel_surrender` trước đã.", ephemeral=True)
            return
        if economy.is_hardcore_hp_locked(self.bot, author.id):
            await ctx.send("❌ Bạn đang cạn Sinh Mệnh Tuần — không thể đấu lúc này.", ephemeral=True)
            return
        class_key = shd.pick_class_key(self.bot, author.id)
        if class_key is None:
            await ctx.send("❌ Bạn chưa đủ tư cách Tranh Danh (hoặc đã là Kiếm Vương).", ephemeral=True)
            return
        guild = ctx.guild
        flt = (lambda o: guild.get_member(o["user_id"]) is not None) if guild else None
        res = shd.spawn_shadow(self.bot, author.id, class_key,
                               avatar_url=author.display_avatar.url, opponent_filter=flt)
        if not res["ok"]:
            reason = res["reason"]
            if reason == "real_opponent_exists":
                who = ", ".join(f"<@{o['user_id']}>" for o in res["opponents"][:5])
                msg = f"❌ Server đã có đối thủ đồng cấp ({who}) — hãy Tranh Danh với người thật (`/duel_challenge @người`)."
            elif reason == "cooldown":
                msg = f"❌ Bạn còn trong thời gian chờ sau trận thua Tranh Danh (~{int(res['cooldown'] // 3600)} giờ)."
            else:
                msg = {"no_soul_book": "❌ Chỉ người đã mở Hồn Thư mới có Bóng.",
                       "already_active": "❌ Bóng của bạn đang tồn tại.",
                       "already_king": "❌ Bạn đã là Kiếm Vương.",
                       "not_candidate": "❌ Bạn chưa đủ tư cách Tranh Danh."}.get(reason, "❌ Không thể gọi Bóng lúc này.")
            await ctx.send(msg, ephemeral=True)
            return
        register_duel(self.bot, author.id, res["shadow_id"])   # KHÔNG spawn Vị Trí Chiến Trường cho trận Bóng
        save_state(self.bot)   # lưu meta Bóng (HP/Mana thật trước trận) -> purge_orphan_shadows hoàn lại nếu bot sập
        embed = discord.Embed(
            title="🌑 Đối Mặt Chính Mình",
            description=(f"{author.mention} đứng trước **Bóng** — kẻ dùng đúng kiếm, đúng kỹ năng của bạn.\n\n"
                         "Dùng `/duel_attack`, `/duel_skill`, `/duel_block`, `/duel_evade`, `/duel_focus`; Bóng đáp trả sau mỗi hành động. "
                         "`/duel_surrender` để rút lui (không tính thua). HP/Mana thật được hoàn lại sau trận."),
            color=COLOR_CHALLENGE,
        )
        embed.set_image(url=res["image_url"])
        await ctx.send(embed=embed)

    async def _shadow_reply(self, ctx: commands.Context, opponent_id: int) -> None:
        """Bóng đáp trả sau hành động của người chơi (no-op nếu đối thủ không phải Bóng)."""
        if opponent_id is None or opponent_id >= 0:
            return
        pid = ctx.author.id
        out = shd.shadow_turn(self.bot, pid)
        save_state(self.bot)
        name = (await self._resolve_member(ctx, opponent_id)).display_name
        img = shd.shadow_image(self.bot, pid)
        act = out.get("action")
        if act == "attack":
            await self._send_incoming_result(ctx, pid, "👊 Đánh Thường", out, attacker_name=name, image_url=img)
        elif act == "skill":
            # Bóng dùng Kỹ Năng Cá Nhân của chính bạn; heal/support tự áp lên Bóng nên target hiển thị là Bóng.
            tgt = opponent_id if out.get("water_subtype") in ("heal", "support") else pid
            await self._send_skill_result(ctx, tgt, out, caster_name=name)
        else:
            text = {"block": "🛡️ vào Thủ Thế.", "evade": "💨 sẵn sàng Né Tránh.", "focus": "🎯 đang Tụ Lực.",
                    "stunned": "😵 đang Choáng — mất lượt!", "frozen": "❄️ đang Đóng Băng — mất lượt!",
                    "down": "💀 đã gục."}.get(act)
            if text:
                e = discord.Embed(description=f"**{name}** {text}", color=COLOR_RESULT)
                if img:
                    e.set_thumbnail(url=img)
                await ctx.send(embed=e)
        if economy.is_hardcore_hp_locked(self.bot, opponent_id) or economy.is_hardcore_hp_locked(self.bot, pid):
            await self._end_shadow_duel(ctx, pid)

    async def _end_shadow_duel(self, ctx: commands.Context, pid: int) -> None:
        sid = shd.shadow_id(pid)
        unregister_duel(self.bot, pid, sid)
        clear_field_state(self.bot, pid, sid)
        res = {"recorded": False, "player_won": None, "king_promoted": False}
        try:
            res = shd.finish_shadow_duel(self.bot, pid)
        except Exception:
            shd.despawn_shadow(self.bot, pid)   # không để Bóng sót lại
        save_state(self.bot)
        try:
            await sync_dead_role_for_member(self.bot, ctx.author)
        except discord.HTTPException:
            pass
        if res.get("player_won") is True:
            desc = f"🏆 {ctx.author.mention} đã hạ **Bóng** của chính mình!"
        elif res.get("player_won") is False:
            desc = f"🌑 {ctx.author.mention} gục trước **Bóng**. HP/Mana đã được hoàn lại."
        else:
            desc = f"🌫️ {ctx.author.mention} rút lui — Bóng tan biến."
        await ctx.send(embed=discord.Embed(title="🌑 Trận Bóng Kết Thúc", description=desc, color=COLOR_CHALLENGE))
        frames = []
        if res.get("player_won") and res.get("king_promoted"):
            from core import sword_path as swp
            rec = swp.get_record(self.bot, pid, create=False)
            cs = rec["classes"].get(res.get("king_class_key")) if rec else None
            frames = build_king_promotion_story(school_key=(cs or {}).get("school"))
        elif res.get("player_won") is False and res.get("recorded"):
            frames = build_title_match_loss_story()
        for f in frames:
            await ctx.send(embed=discord.Embed(title=f["title"], description=f["description"], color=COLOR_RESULT))

    @duel_skill.error
    async def _on_skill_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send("❌ Cú pháp: `!duel_skill <tên_skill>`.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(PersonalSkillDuelCog(bot))