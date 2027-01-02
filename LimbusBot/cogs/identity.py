import logging
import discord
from discord.ext import commands
from discord import app_commands

from data.identities import IDENTITY_DB
from config import COLOR_EQUIP, CREATOR_ID
import data.assets as assets
from core import multi_id
from core.ui_helpers import (hp_bar, sanity_tag, format_status_effects, dsb_badge, entanglement_badge,
                             string_severance_badge, entangled_life_badge)
from core.models import has_poise, get_poise_max_stack
from core.models import (
    get_corrosion_sprites, get_corrosion_name, get_corrosion_skill_text, get_corrosion_full_skill_text,
    has_bloodied_hand, get_bloodied_hand_stage, get_bloodied_hand_stage_name,
    get_bloodied_hand_idle_image, get_bloodied_hand_skills_text,
    has_hardblood, get_hardblood_stage, get_hardblood_skills_text,
    get_ego_skill, get_manifest_skill, get_masked_extra_skills,
    has_ryoshu_kit, get_ryoshu_passive_text,
)
from core.status_effects import ensure_status, is_shin_active
from core.storage import save_state
from core.ui_helpers import add_field_chunked, annotate_skills_with_coin_badges, annotate_resists_with_damage_badges
from core.damage_types import damage_badge
from data import don_kit
from core import don_state
from core import qoh_state
from core import sword_rodion_state as sword_state
from data import qoh_don_kit
from data import sword_rodion_kit
from core.mortenax import MORTENAX_KEY
from core import mortenax
from core.rodion import RODION_KEY as _RODION_KEY, is_shin_roll_active as _rodion_shin_on, id_field_text as _rodion_id_text

# Id Boss/giới hạn — CHỈ được /equip nếu người chơi thoả 1 trong 3 điều kiện (xem
# _has_restricted_access()):
#   1) Owner/Admin, HOẶC
#   2) Đã tự Roll ra CHÍNH id đó từ Gacha (ghi trong bot.player_collection, xem cogs/gacha.py), HOẶC
#   3) Được Owner/Admin CẤP QUYỀN Beta Test riêng qua `/grant_beta` (bot.player_beta_access) —
#      thu hồi lại bất cứ lúc nào bằng `/revoke_beta` khi đợt beta kết thúc.
# Không liên quan gì tới trang bị thường -> không giới hạn bất kỳ id nào khác.
# [ĐÃ HẾT HẠN — banner Angelica đã gỡ, xem data/gacha_banners.py] "angelica" từng có banner Gacha riêng (banner "limbus_rateup" — "Target Extraction:
# Angelica", đã THAY THẾ banner "The Black Silence" cũ, xem data/gacha_banners.py) -> ai
# roll trúng sẽ được tự động thêm vào player_collection và equip được bình thường qua điều
# kiện (2) ở trên. Vẫn giữ trong RESTRICTED_IDENTITY_KEYS vì logic mở khoá (Owner/Admin,
# đã roll trúng, hoặc được /grant_beta) áp dụng chung cho mọi id giới hạn, không riêng gì
# lúc còn beta.
# "ryoshu blade" (Blade of the House of Spiders — ⚠️ id gacha THẬT của Sinner Ryōshū,
# Season 7 Limbus Company, verified limbuscompany.wiki.gg + prydwen.gg — KHÔNG PHẢI
# Library of Ruina như ghi chú cũ từng nhầm; xem data/identities.py + data/sinners.py)
# MỚI được nâng thành Id Boss giới hạn (do độ mạnh thật ngoài game — quyết định cân
# bằng riêng của bot) — trước đây là id thường (ai `/equip` cũng được).
# Chưa có banner Gacha riêng nào chạy Rate-Up cho id này (xem data/gacha_banners.py: đã bị
# loại khỏi pool "Lệch"/Standard) -> hiện CHỈ Owner/Admin equip được, cho tới khi có banner
# riêng hoặc được `/grant_beta` thủ công — giống hệt cách "the black silence" đang hoạt động.
# "mortenax blade" — OC re-skin theo Honkai: Star Rail (Path Nihility, hệ Fire), nhân
# vật boss-tier riêng của bot (Nhục Thân Bất Hoại, Huyết Hỏa, Karma, Infinite Fury,
# biến hình "Blazing Flames" — xem core/mortenax.py) -> MỚI được xếp Id Boss giới hạn,
# giống hệt "the black silence"/"ryoshu blade": CHƯA có banner Gacha riêng nào (chưa có
# mặt trong bất kỳ `rate_up`/`off_rate` nào ở data/gacha_banners.py) -> hiện CHỈ
# Owner/Admin equip được, cho tới khi có banner riêng hoặc được `/grant_beta` thủ công.
# "the index nursefather - rien" (Rien) và "the index proxy - don quixote" (Don) — MỚI khoá thành id giới hạn, mỗi id có
# banner Rate-Up riêng (data/gacha_banners.py: limbus_rateup_rien / limbus_rateup_don) -> ai roll trúng thì equip được,
# Owner/Admin luôn equip được, mem khác cần /grant_beta.
OWNER_ONLY_IDENTITY_KEYS: set[str] = set()   # garion/vergilius vẫn nằm trong RESTRICTED_IDENTITY_KEYS (cấp qua /id_give hoặc /grant_beta mới /equip được)
RESTRICTED_IDENTITY_KEYS = {"the black silence", "angelica", "ryoshu blade", "mortenax blade", "the thumb nursefather - rodion",
                            "the index nursefather - rien", "the index proxy - don quixote",
                            "in the name of love and hate - don quixote",   # 💗 QoH: id giới hạn (banner riêng)
                            "heishou pack mao branch adept - faust",        # 🐇 Mao Branch Adept Faust: id giới hạn
                            "vergilius",                                    # như Garion
                            "garion",                                       # storyteller: khoá giới hạn, cấp qua /id_give / /grant_beta
                            "arbiter - garion",                             # bản chính của Garion: khoá giới hạn, cấp qua /id_give / /grant_beta
                            "color fixer - kali",                           # Kali: giới hạn như Garion, cấp qua /id_give / /grant_beta
                            sword_rodion_kit.SWORD_KEY}   # 🗡️ Rodion Sword: id giới hạn (banner limbus_rateup_sword)

# Id duy nhất hiện có 2 Dạng Cận Chiến/Tầm Xa (xem data/identities.py — ranged_atk/
# ranged_skills/ranged_image_urls) — /id chỉ gắn nút chuyển Dạng khi equip_key này.
SHI_FAUST_KEY = "shi faust"
# Ryōshū (Blade of the House of Spiders) — dùng để xét trạng thái Thức Tỉnh/Ăn Mòn
# riêng ở build_id_embed() bên dưới. Literal string (không import) — khớp đúng quy
# ước RYOSHU_BLADE_KEY đã tự định nghĩa lặp lại ở core/battle.py, core/dungeon_battle.py.
RYOSHU_BLADE_KEY = "ryoshu blade"


def speed_text(id_key: str | None, char) -> str:
    """Tốc Độ hiển thị: id có khoảng Speed thật trong core/slot_phase.py (SPEED_RANGE_BY_KEY) thì ghi đúng khoảng
    đó (mỗi Ô tung riêng mỗi lượt); id chưa có thì giữ chuỗi cũ của Identity."""
    from core.slot_phase import SPEED_RANGE_BY_KEY
    rng = SPEED_RANGE_BY_KEY.get(id_key or "")
    if not rng:
        return char.speed
    lo, hi = rng
    return f"⚡ {lo}~{hi} mỗi Ô (mỗi Ô tung riêng mỗi lượt)" if lo != hi else f"⚡ {lo} mỗi Ô"


def add_rien_phase_fields(embed, id_key: str | None, char) -> None:
    """Rien: thêm Kỹ Năng Phase 2-1 (có Furioso [Crescendo]) và Phase 2-2 (<= 25% HP, Furioso [Lacrimosa-Crescendo])."""
    from data import rien_kit, vergilius_kit, kali_kit
    if id_key == kali_kit.KEY:
        from core import npc_profile as _npcp
        ego_txt = annotate_skills_with_coin_badges(
            kali_kit.skills_text(ego=True), getattr(char, "phase2_skill_list", None))
        if _npcp.is_hidden(id_key) or _npcp.hide_ego(id_key):
            ego_txt = _npcp.mask_skills_text(id_key, ego_txt)
        add_field_chunked(embed, "🩸 Kỹ Năng — E.G.O Manifested: The Red Mist", ego_txt)
        return
    if id_key == vergilius_kit.KEY:
        from core import npc_profile as _npcp
        ego_txt = annotate_skills_with_coin_badges(
            vergilius_kit.skills_text(ego=True), getattr(char, "phase2_skill_list", None))
        if _npcp.is_hidden(id_key) or _npcp.hide_ego(id_key):
            ego_txt = _npcp.mask_skills_text(id_key, ego_txt)
        add_field_chunked(embed, "🩸 Kỹ Năng — Effloresced E.G.O::Lavacrum Sanguinis", ego_txt)
        return
    if id_key != rien_kit.RIEN_KEY:
        return
    add_field_chunked(embed, "🕷️ Kỹ Năng — Phase 2-1 (từ 55% HP)", annotate_skills_with_coin_badges(
        rien_kit.identity_skills_text(2), getattr(char, "phase2_skill_list", None)))
    add_field_chunked(embed, "🕷️ Kỹ Năng — Phase 2-2 (dưới 25% HP)", annotate_skills_with_coin_badges(
        rien_kit.identity_skills_text(3), getattr(char, "phase2_sub2_skill_list", None)))

# Helper chia nhỏ field vượt giới hạn cứng 1024 ký tự/field của Discord đã được
# CHUYỂN sang core/ui_helpers.py::add_field_chunked() (dùng chung với cogs/combat.py,
# tránh trùng lặp code) — xem import ở đầu file.



class ShiFaustFormView(discord.ui.View):
    """Nút chuyển Dạng Cận Chiến ⇄ Tầm Xa gắn vào embed /id, CHỈ hiện khi đang trang bị
    Shi Faust. Bấm nút -> đổi luôn Dạng đang áp dụng THẬT trong trận (nếu đang đấu/đi
    Dungeon) VÀ lưu lại làm mặc định cho lần vào trận kế tiếp, đồng thời tự sửa lại UI
    của chính tin nhắn /id để người chơi thấy rõ ngay Dạng vừa chuyển sang."""

    def __init__(self, cog: "IdentityCog", author: discord.abc.User):
        super().__init__(timeout=180)
        self.cog = cog
        self.author = author
        self.message: discord.Message | None = None
        self._sync_button_label()

    def _sync_button_label(self):
        ranged = self.cog.get_shi_faust_ranged_form(self.author.id)
        # Label luôn hiện Dạng SẮP chuyển TỚI (không phải Dạng hiện tại) để rõ ràng
        # người bấm sẽ nhận được gì.
        self.toggle_button.label = "⚔️ Chuyển Cận Chiến" if ranged else "🏹 Chuyển Tầm Xa"
        self.toggle_button.style = discord.ButtonStyle.secondary if ranged else discord.ButtonStyle.primary

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("❌ Đây không phải Id của bạn!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="🏹 Chuyển Tầm Xa", style=discord.ButtonStyle.primary)
    async def toggle_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        new_value = not self.cog.get_shi_faust_ranged_form(self.author.id)
        self.cog.set_shi_faust_ranged_form(self.author.id, new_value)
        self._sync_button_label()
        embed, _ = await self.cog.build_id_embed(self.author, interaction.channel_id)
        await interaction.response.edit_message(embed=embed, view=self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


def unit_stats_embed(run, uid) -> discord.Embed:
    """👥 Thông số HIỆN TẠI trong trận của 1 ID."""
    from core import npc_profile as _npcp
    p, key = run.players[uid], run.players[uid]["equip_key"]
    total = run.slots_total(uid)
    _hp_line = "❤️ `???/???`" if _npcp.is_hidden(p) else f"{hp_bar(p['hp'], p['max_hp'])} ({p['hp']}/{p['max_hp']})"
    lines = [_hp_line,
             f"🎲 {'???' if _npcp.is_hidden(p) else p.get('dice', '?')} · 🧠 SP {p.get('sanity', 0)} ({sanity_tag(p.get('sanity', 0))})"
             f" · 🎰 Ô đã gán {total - run.slots_remaining(uid)}/{total}"]
    if has_hardblood(key):
        lines.append(f"🩸 Hardblood {p.get('hardblood', 0)}")
    if has_poise(key):
        lines.append(f"🏹 Poise {p.get('poise', 0)}/{get_poise_max_stack(key)}")
    for fn in (dsb_badge, entanglement_badge, string_severance_badge, entangled_life_badge):
        badge = fn(p, key)
        if badge:
            lines.append(badge.strip())
    status = format_status_effects(p.get("status"), key)
    if status:
        lines.append(status.strip())
    try:
        if key == "the index nursefather - rien":   # Hermes, Grace, Unlock, Karmic
            from core import rien_state
            lines.append(rien_state.passive_badge(p, run.enemies, tag_q=True))
        elif key == qoh_don_kit.QOH_KEY:
            lines.append(qoh_state.badge(p))
        elif key == sword_rodion_kit.SWORD_KEY:
            lines.append(sword_state.badge(p))
    except Exception:
        logging.exception("!id: dựng nội tại lỗi (%s)", key)
    number = list(run.players).index(uid) + 1
    return discord.Embed(title=f"📊 {number} — {p['name'].split('·', 1)[-1]} · Turn {run.turn}",
                         description="\n".join(x for x in lines if x)[:4000], color=0x8E44AD)


class UnitIdView(discord.ui.View):
    """👥 Bảng xem ID: mỗi ID 1 nút, đổi ngay trong cùng tin nhắn; nút cuối chuyển Thông số <-> Thẻ ID."""

    def __init__(self, cog, key: int, run, member, uid):
        super().__init__(timeout=900)
        self.cog, self.key, self.run, self.member, self.uid = cog, key, run, member, uid
        self.card = False
        self._build()

    def _build(self):
        self.clear_items()
        for i, (uid, p) in enumerate(list(self.run.players.items())[:20]):
            button = discord.ui.Button(
                label=f"{i + 1}·{p['name'].split('·', 1)[-1]}"[:28], row=i // 4, emoji="💀" if p["hp"] <= 0 else None,
                style=discord.ButtonStyle.primary if uid == self.uid else discord.ButtonStyle.secondary)
            button.callback = self._picker(uid)
            self.add_item(button)
        toggle = discord.ui.Button(label="📊 Thông số" if self.card else "🪪 Thẻ ID (skill, kháng)",
                                   style=discord.ButtonStyle.success, row=4)
        toggle.callback = self._toggle
        self.add_item(toggle)

    async def embed(self) -> discord.Embed:
        p = self.run.players[self.uid]
        if self.card:
            proxy = multi_id.ActorProxy(self.member, self.uid, self.member.display_name)
            card, _ = await self.cog.build_id_embed(proxy, self.key, p["equip_key"])
            return card
        stats = unit_stats_embed(self.run, self.uid)
        image = getattr(p.get("identity"), "image_url", None)
        if image:
            stats.set_thumbnail(url=image)
        return stats

    async def interaction_check(self, interaction) -> bool:
        if interaction.user.id == self.run.multi_owner:
            return True
        await interaction.response.send_message("❌ Đây không phải đội của bạn.", ephemeral=True)
        return False

    async def _redraw(self, interaction):
        self._build()
        await interaction.response.edit_message(embed=await self.embed(), view=self)

    def _picker(self, uid):
        async def pick(interaction):
            self.uid = uid
            await self._redraw(interaction)
        return pick

    async def _toggle(self, interaction):
        self.card = not self.card
        await self._redraw(interaction)


class IdentityCog(commands.Cog):
    """Cog chỉ chứa lệnh Discord liên quan tới trang bị Id."""

    def __init__(self, bot):
        self.bot = bot

    @property
    def player_equips(self) -> dict:
        # Dùng chung state với CombatCog thông qua bot (bot.player_equips)
        return self.bot.player_equips

    @property
    def player_ranged_form(self) -> dict:
        """Dạng Cận Chiến (False, MẶC ĐỊNH)/Tầm Xa (True) MÀ NGƯỜI CHƠI ĐÃ CHỌN GẦN NHẤT —
        dùng làm giá trị khởi tạo mỗi khi vào 1 trận PvP/Dungeon MỚI (xem cogs/combat.py,
        cogs/dungeon.py, cogs/views.py). Persist qua core/storage.py giống các dict khác."""
        if not hasattr(self.bot, "player_ranged_form"):
            self.bot.player_ranged_form = {}
        return self.bot.player_ranged_form

    @property
    def beta_access(self) -> dict:
        """id_name (phải nằm trong RESTRICTED_IDENTITY_KEYS) -> set(user_id) được Owner/
        Admin CẤP QUYỀN riêng qua `/grant_beta` để beta test — TÁCH BIỆT hoàn toàn với
        bot.player_collection (mở khoá thật qua Roll Gacha). Owner/Admin thu hồi lại bất
        cứ lúc nào bằng `/revoke_beta` (VD sau khi đợt beta kết thúc). Persist qua
        core/storage.py giống các dict khác."""
        if not hasattr(self.bot, "player_beta_access"):
            self.bot.player_beta_access = {}
        return self.bot.player_beta_access

    def _find_live_shi_faust_state(self, user_id: int):
        """Tìm entity Shi Faust ĐANG SỐNG trong 1 trận PvP hoặc Dungeon bất kỳ (không cần
        biết trước channel) — trả về dict player thật của trận đó, hoặc None nếu người
        chơi hiện không ở trong trận nào. Dùng để (1) đọc đúng Dạng ĐANG áp dụng thật sự
        trong trận thay vì chỉ đọc mặc định đã lưu, (2) khi bấm nút chuyển Dạng thì đổi
        NGAY state trận đấu, không phải đợi bắt đầu trận mới."""
        for battle in getattr(self.bot, "active_battles", {}).values():
            p = battle.players.get(user_id)
            if p is not None:
                return p
        for run in getattr(self.bot, "active_dungeons", {}).values():
            p = run.players.get(user_id)
            if p is not None:
                return p
        return None

    def get_shi_faust_ranged_form(self, user_id: int) -> bool:
        """True = đang Dạng Tầm Xa. Ưu tiên đọc từ trận ĐANG DIỄN RA (nếu có) để luôn khớp
        đúng thực tế; không có trận nào thì fallback về mặc định đã lưu (mặc định gốc:
        Cận Chiến, KHỚP yêu cầu 'nếu không mặc định là cận chiến')."""
        live = self._find_live_shi_faust_state(user_id)
        if live is not None:
            return bool(live.get("ranged_form", False))
        return bool(self.player_ranged_form.get(user_id, False))

    def set_shi_faust_ranged_form(self, user_id: int, value: bool) -> None:
        """Lưu Dạng MỚI làm mặc định cho lần vào trận kế tiếp, ĐỒNG THỜI đổi luôn state
        của trận đang diễn ra (nếu có) để combat.py/dungeon.py phản ánh ngay lập tức."""
        self.player_ranged_form[user_id] = value
        live = self._find_live_shi_faust_state(user_id)
        if live is not None:
            live["ranged_form"] = value

    def _is_owner_or_admin(self, user: discord.abc.User) -> bool:
        """True nếu `user` là Owner (config.CREATOR_ID) hoặc Admin server
        (guild_permissions.administrator, chỉ có ý nghĩa trong guild) — dùng để gate
        `/grant_beta`, `/revoke_beta` và làm điều kiện "luôn được phép" trong
        _has_restricted_access() bên dưới."""
        if user.id == CREATOR_ID:
            return True
        guild_perms = getattr(user, "guild_permissions", None)
        return guild_perms is not None and guild_perms.administrator

    def _has_restricted_access(self, id_name: str, user: discord.abc.User) -> bool:
        """True nếu `user` được phép /equip 1 id Boss giới hạn (id_name phải đã nằm
        trong RESTRICTED_IDENTITY_KEYS trước khi gọi hàm này):
        - Owner/Admin (xem _is_owner_or_admin()), HOẶC
        - Đã tự Roll ra CHÍNH id đó từ Gacha (bot.player_collection[user.id]), HOẶC
        - Được Owner/Admin CẤP QUYỀN Beta Test riêng qua `/grant_beta` (bot.player_beta_access,
          xem property beta_access) — quyền này có thể bị `/revoke_beta` thu hồi bất cứ lúc nào."""
        if self._is_owner_or_admin(user):
            return True

        if id_name in OWNER_ONLY_IDENTITY_KEYS:
            return False

        unlocked = getattr(self.bot, "player_collection", {}).get(user.id, set())
        if id_name in unlocked:
            return True

        return user.id in self.beta_access.get(id_name, set())

    def _can_equip_restricted(self, ctx: commands.Context, id_name: str) -> bool:
        """Alias giữ tương thích ngược cho lệnh /equip — xem _has_restricted_access()."""
        return self._has_restricted_access(id_name, ctx.author)

    # ---------------------------------------------------------------
    # equip  ->  /equip  và  !equip
    # ---------------------------------------------------------------
    @commands.hybrid_command(name="equip", description="Trang bị id")
    @app_commands.describe(id_name="Tên id bạn muốn trang bị")
    async def equip(self, ctx: commands.Context, *, id_name: str):
        id_name = id_name.lower()
        if id_name not in IDENTITY_DB:
            await ctx.send("❌ Không tìm thấy nhân vật!", ephemeral=True)
            return

        if id_name in RESTRICTED_IDENTITY_KEYS and not self._can_equip_restricted(ctx, id_name):
            char = IDENTITY_DB[id_name]
            await ctx.send(
                f"❌ **{char.name}** là Danh Tính Boss giới hạn — chỉ người đã tự Roll ra "
                f"CHÍNH id này từ Gacha (hoặc Owner/Admin) mới được trang bị!",
                ephemeral=True
            )
            return

        char = IDENTITY_DB[id_name]
        self.player_equips[ctx.author.id] = id_name
        save_state(self.bot)   # lưu ngay, để restart không mất ID vừa chọn

        from core import npc_profile as _npcp
        _eq_hidden = _npcp.is_hidden(id_name)
        embed = discord.Embed(
            title=f"{ctx.author.display_name} đã trang bị {char.name}!",
            description="Sẵn sàng chiến đấu!",
            color=COLOR_EQUIP
        )

        # Hàng 1: HP / Tấn Công / Phòng Thủ (3 field inline)
        embed.add_field(name="Máu (HP)", value="???" if _eq_hidden else char.hp, inline=True)
        embed.add_field(name="Tấn Công", value="???" if _eq_hidden else f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
        embed.add_field(name="Phòng Thủ", value="???" if _eq_hidden else char.df, inline=True)

        # Các hàng riêng: Tốc Độ / Kháng Tính / Kỹ Năng
        embed.add_field(name="Tốc Độ", value="???" if _eq_hidden else speed_text(id_name, char), inline=False)
        embed.add_field(name="Kháng Tính", value="???" if _eq_hidden else annotate_resists_with_damage_badges(char.resists), inline=False)
        _eq_skills = annotate_skills_with_coin_badges(char.skills, char.skill_list)
        add_field_chunked(embed, "Kỹ Năng", _npcp.mask_skills_text(id_name, _eq_skills) if _eq_hidden else _eq_skills)
        add_rien_phase_fields(embed, id_name, char)

        embed.set_image(url=char.image_url)
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # grant_beta  ->  /grant_beta và !grant_beta  — [Owner/Admin] cấp quyền Beta Test
    # 1 id giới hạn (RESTRICTED_IDENTITY_KEYS) cho 1 người chơi, KHÔNG cần họ Roll Gacha.
    # ---------------------------------------------------------------
    @commands.command(
        name="grant_beta",
        help="[Owner/Admin] Cấp quyền Beta Test 1 id giới hạn cho người chơi"
    )
    @app_commands.describe(id_name="Tên id giới hạn cần cấp quyền", user="Người chơi được cấp quyền Beta Test")
    async def grant_beta(self, ctx: commands.Context, id_name: str, user: discord.Member):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!", ephemeral=True)
            return

        id_name = id_name.lower()
        if id_name not in IDENTITY_DB:
            await ctx.send("❌ Không tìm thấy nhân vật!", ephemeral=True)
            return

        if id_name not in RESTRICTED_IDENTITY_KEYS:
            await ctx.send(
                f"⚠️ **{IDENTITY_DB[id_name].name}** không phải id giới hạn — ai cũng `/equip` "
                f"được sẵn, không cần cấp quyền Beta Test riêng.",
                ephemeral=True
            )
            return

        char = IDENTITY_DB[id_name]
        granted = self.beta_access.setdefault(id_name, set())

        if user.id in granted:
            await ctx.send(f"⚠️ {user.mention} đã có quyền Beta Test **{char.name}** từ trước rồi.", ephemeral=True)
            return

        granted.add(user.id)
        await ctx.send(
            f"✅ Đã cấp quyền Beta Test **{char.name}** cho {user.mention} — họ có thể `/equip {id_name}` ngay bây giờ.\n"
            f"💡 Dùng `/revoke_beta {id_name} {user.mention}` để thu hồi lại khi test xong."
        )

    # ---------------------------------------------------------------
    # revoke_beta  ->  /revoke_beta và !revoke_beta  — [Owner/Admin] thu hồi quyền Beta
    # Test 1 id giới hạn đã cấp cho 1 người chơi qua /grant_beta.
    # ---------------------------------------------------------------
    @commands.command(
        name="revoke_beta",
        help="[Owner/Admin] Thu hồi quyền Beta Test 1 id giới hạn của người chơi"
    )
    @app_commands.describe(id_name="Tên id giới hạn cần thu hồi quyền", user="Người chơi bị thu hồi quyền Beta Test")
    async def revoke_beta(self, ctx: commands.Context, id_name: str, user: discord.Member):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!", ephemeral=True)
            return

        id_name = id_name.lower()
        if id_name not in IDENTITY_DB:
            await ctx.send("❌ Không tìm thấy nhân vật!", ephemeral=True)
            return

        char = IDENTITY_DB[id_name]
        granted = self.beta_access.get(id_name)

        if not granted or user.id not in granted:
            await ctx.send(f"⚠️ {user.mention} hiện không có quyền Beta Test **{char.name}** (qua `/grant_beta`).", ephemeral=True)
            return

        granted.discard(user.id)

        # Nếu người chơi đang trang bị ĐÚNG id vừa bị thu hồi và không còn cách nào khác để
        # được phép dùng nó nữa (không phải Owner/Admin, không sở hữu qua Gacha) -> tự động
        # gỡ trang bị để tránh kẹt trạng thái "đang dùng id mình không còn quyền dùng".
        unequipped_note = ""
        if self.player_equips.get(user.id) == id_name and not self._has_restricted_access(id_name, user):
            del self.player_equips[user.id]
            unequipped_note = " Đã tự động gỡ trang bị vì họ không còn quyền sử dụng."

        await ctx.send(f"🚫 Đã thu hồi quyền Beta Test **{char.name}** của {user.mention}.{unequipped_note}")

    # ---------------------------------------------------------------
    # add_id  ->  !add_id @user <tên id>  — [Owner/Admin] thêm id VĨNH VIỄN vào bộ sưu tập
    # của người chơi (bot.player_collection), y hệt như họ tự Roll ra từ Gacha.
    # Khác /grant_beta: không phải quyền tạm — chỉ gỡ bằng !remove_id.
    # ---------------------------------------------------------------
    def _resolve_identity_key(self, text: str) -> str | None:
        """Nhận key (lowercase) hoặc tên hiển thị của id; trả về key trong IDENTITY_DB hoặc None."""
        t = text.strip().lower()
        if t in IDENTITY_DB:
            return t
        for key, char in IDENTITY_DB.items():
            if str(getattr(char, "name", "")).lower() == t:
                return key
        return None

    def _collection_of(self, user_id: int) -> set:
        if not hasattr(self.bot, "player_collection"):
            self.bot.player_collection = {}
        return self.bot.player_collection.setdefault(user_id, set())

    @commands.command(
        name="add_id",
        help="[Owner/Admin] Thêm id VĨNH VIỄN cho người chơi: !add_id @user <tên id>"
    )
    async def add_id(self, ctx: commands.Context, user: discord.Member, *, id_name: str):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")
            return

        key = self._resolve_identity_key(id_name)
        if key is None:
            await ctx.send("❌ Không tìm thấy nhân vật!")
            return

        char = IDENTITY_DB[key]
        collection = self._collection_of(user.id)
        if key in collection:
            await ctx.send(f"⚠️ {user.mention} đã sở hữu **{char.name}** từ trước rồi.")
            return

        collection.add(key)
        save_state(self.bot)
        await ctx.send(
            f"✅ Đã thêm vĩnh viễn **{char.name}** cho {user.mention} — họ có thể `/equip {key}` ngay.\n"
            f"💡 Gỡ lại bằng `!remove_id {user.mention} {key}`."
        )

    @commands.command(
        name="remove_id",
        help="[Owner/Admin] Gỡ id đã thêm khỏi bộ sưu tập: !remove_id @user <tên id>"
    )
    async def remove_id(self, ctx: commands.Context, user: discord.Member, *, id_name: str):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")
            return

        key = self._resolve_identity_key(id_name)
        if key is None:
            await ctx.send("❌ Không tìm thấy nhân vật!")
            return

        char = IDENTITY_DB[key]
        collection = self._collection_of(user.id)
        if key not in collection:
            await ctx.send(f"⚠️ {user.mention} không sở hữu **{char.name}** trong bộ sưu tập.")
            return

        collection.discard(key)
        note = ""
        if (key in RESTRICTED_IDENTITY_KEYS and self.player_equips.get(user.id) == key
                and not self._has_restricted_access(key, user)):
            del self.player_equips[user.id]
            note = " Đã tự động gỡ trang bị vì họ không còn quyền dùng."
        save_state(self.bot)
        await ctx.send(f"🚫 Đã gỡ **{char.name}** khỏi bộ sưu tập của {user.mention}.{note}")

    # ---------------------------------------------------------------
    # id  ->  /id  và  !id  — kiểm tra trạng thái EGO (Ăn Mòn) của Id đang trang bị
    # ---------------------------------------------------------------
    @commands.hybrid_command(name="id", description="Kiểm tra trạng thái E.G.O (Ăn Mòn) của Id đang trang bị")
    async def id_status(self, ctx: commands.Context, number: int | None = None):
        author = ctx.author
        # 👥 Dungeon nhiều ID: !id = ID đang thao tác, !id 3 = ID số 3
        for key, run in getattr(self.bot, "active_dungeons", {}).items():
            if (getattr(run, "multi_owner", None) == author.id
                    and ctx.channel.id in (key, getattr(run, "multi_highlight_id", None))):
                uids = list(run.players)
                if number is not None and not 1 <= number <= len(uids):
                    return await ctx.send(f"❌ Chọn số từ 1 đến {len(uids)}.")
                uid = uids[number - 1] if number else multi_id.current_unit(run)
                return await self.send_unit_id(ctx.send, author, key, run, uid)
        if self.player_equips.get(author.id) is None:
            await ctx.send("❌ Bạn chưa trang bị Id nào! Dùng `/equip` trước.", ephemeral=True)
            return

        embed, view = await self.build_id_embed(author, ctx.channel.id)
        msg = await ctx.send(embed=embed, view=view)
        if view is not None:
            view.message = msg

    async def send_unit_id(self, send, member, key: int, run, uid):
        """👥 Mở bảng xem ID của đội nhiều ID."""
        view = UnitIdView(self, key, run, member, uid)
        await send(embed=await view.embed(), view=view)

    async def build_id_embed(self, author: discord.abc.User, channel_id: int, equip_key: str | None = None):
        """Dựng (embed, view) cho /id — TÁCH RIÊNG khỏi id_status() để nút bấm chuyển Dạng
        của ShiFaustFormView cũng gọi lại được ĐÚNG hàm này khi tự sửa tin nhắn, thay vì
        lặp lại toàn bộ logic 2 nơi. Trả về view=None cho mọi Id KHÔNG phải Shi Faust."""
        equip_key = equip_key or self.player_equips.get(author.id)
        char = IDENTITY_DB[equip_key]

        # Tra trạng thái "corroded" + HP hiện tại từ trận đấu đang diễn ra (nếu có) qua CombatCog
        corroded = False
        live_player = None
        combat_cog = self.bot.get_cog("CombatCog")
        if combat_cog is not None:
            _, _, game = combat_cog.find_battle(channel_id, author.id)
            if game is not None and author.id in game.players:
                live_player = game.players[author.id]
                corroded = live_player.get("corroded", False)

        corrosion_sprites = get_corrosion_sprites(equip_key)

        # --- BLOODIED HAND (Ngưỡng Máu của Priest) — chỉ xét khi CHƯA Ăn Mòn và đang trong trận ---
        bloodied_hand_stage = 1
        if not corroded and live_player is not None and has_bloodied_hand(equip_key):
            bloodied_hand_stage = get_bloodied_hand_stage(equip_key, live_player["hp"], live_player["max_hp"])

        # --- HARDBLOOD (Nội Tại tích lũy của Sancho) — chỉ xét khi CHƯA Ăn Mòn và đang trong trận ---
        hardblood_stack = 0
        hardblood_stage = 1
        if not corroded and live_player is not None and has_hardblood(equip_key):
            hardblood_stack = live_player.get("hardblood", 0)
            hardblood_stage = get_hardblood_stage(hardblood_stack)

        # --- MANIFEST E.G.O (Butler / Heishou Pack Adept / Contempt AWE) — chỉ xét khi CHƯA
        # Ăn Mòn và đang trong trận, kích hoạt qua lệnh /awaken (KHÁC với /ego Tuyệt Kỹ). ---
        manifest_awakened = False
        manifest_turns_remaining = 0
        if not corroded and live_player is not None and live_player.get("ego_awakened"):
            manifest_awakened = True
            manifest_turns_remaining = live_player.get("ego_turns_remaining", 0)

        # --- ĐEO MẶT NẠ (Angelica, BETA) — cờ RIÊNG player["masked"], KHÔNG dùng
        # chung "ego_awakened" (xem core/battle.py::_roll_ego_angelica). Trạng thái
        # tồn tại VĨNH VIỄN (không có "turns_remaining" để đếm ngược). ---
        angelica_masked = bool(not corroded and live_player is not None and live_player.get("masked"))

        # --- PHASE 2 CỦA RIEN (The Index Nursefather - Rien) — chỉ xét khi CHƯA Ăn Mòn,
        # đang trong trận, và Identity CHÍNH LÀ Rien. Trước bản fix này, /id KHÔNG hề kiểm
        # tra live_player["phase"] -> dù Rien đã chuyển Phase 2 (HP về 0, hồi Full HP, đổi
        # sang Skill/ảnh Phase 2 trong battle.py/dungeon_battle.py), lệnh /id vẫn rơi vào
        # nhánh mặc định bên dưới và hiện NHẦM Skill + ảnh Phase 1. ---
        rien_phase = 1
        rien_sub_phase = 1
        if not corroded and live_player is not None and equip_key == "the index nursefather - rien":
            rien_phase = live_player.get("phase", 1)
            rien_sub_phase = live_player.get("sub_phase", 1)

        # --- MORTENAX BLADE "Blazing Flames" (EGO "Fornax Ex Corpore") — chỉ xét khi
        # CHƯA Ăn Mòn, đang trong trận, và Identity CHÍNH LÀ Mortenax Blade. `/id` dùng
        # CHUNG 1 hàm cho CẢ PvP (Battle.players key "identity_key") LẪN Dungeon
        # (DungeonRun.players key "equip_key") — 2 engine đặt tên field định danh KHÁC
        # nhau trong `live_player`, nên KHÔNG gọi mortenax.is_transformed(live_player,
        # key_field=...) ở đây (sẽ phải đoán đúng field theo đúng engine đang chạy,
        # dễ sai) — `equip_key` (biến local, tra từ self.player_equips, KHÔNG đọc từ
        # live_player) đã tự xác định đúng Identity rồi, nên chỉ cần đọc thẳng cờ
        # "mortenax_transformed" (tên field NÀY giống hệt nhau ở cả 2 engine, xem
        # core/mortenax.py::apply_transform()), không cần tra lại qua is_mortenax(). ---
        mortenax_transformed = bool(
            not corroded and live_player is not None and equip_key == MORTENAX_KEY
            and live_player.get("mortenax_transformed", False)
        )
        # 🩸🔥 UI/UX — dòng field "Nội Tại" (Huyết Hỏa/Karma/%giảm thương/Blazing
        # Flames, xem core/mortenax.py::status_lines()) hiện được ở CẢ 2 branch bên
        # dưới (mortenax_transformed VÀ nhánh mặc định) — tính SẴN ở đây 1 lần, dùng
        # chung cho cả 2 chỗ. `key_field` không đọc được trực tiếp từ live_player (2
        # engine đặt tên khác nhau, xem ghi chú ngay phía trên) -> tự dò field nào
        # THẬT SỰ tồn tại trên live_player dict (mirror cách "corroded"/"hp" ở trên đã
        # ngầm định dùng chung tên cho cả 2 engine, riêng field định danh Identity thì
        # không). None nếu KHÔNG đang trong trận hoặc không phải Mortenax Blade.
        mortenax_status_text = None
        if live_player is not None and equip_key == MORTENAX_KEY:
            mortenax_key_field = "equip_key" if "equip_key" in live_player else "identity_key"
            mortenax_status_text = mortenax.status_lines(live_player, key_field=mortenax_key_field)

        # --- RYŌSHŪ (HoS) — trạng thái Thức Tỉnh/Ăn Mòn SAU khi dùng /ego (KHÁC hẳn
        # `corroded` ở trên — Ryōshū cố ý bị loại trừ khỏi cờ khoá vĩnh viễn đó, xem
        # core/battle.py/core/dungeon_battle.py::roll_ego()). Ăn Mòn LUÔN ưu tiên đè
        # lên Thức Tỉnh nếu người chơi có cả 2 cờ; cả 2 chỉ xét khi đang trong trận. ---
        ryoshu_corroded_visual = bool(
            not corroded and live_player is not None and equip_key == RYOSHU_BLADE_KEY
            and live_player.get("ryoshu_corroded_visual")
        )
        ryoshu_awakened_visual = bool(
            not corroded and not ryoshu_corroded_visual and live_player is not None
            and equip_key == RYOSHU_BLADE_KEY and live_player.get("ryoshu_awakened")
        )
        # 👁️ Shin (心) — trạng thái VĨNH VIỄN sau khi Dihui Star's Blade tự trigger
        # (core/status_effects.py::is_shin_active()), ĐỘC LẬP với ryoshu_awakened/
        # ryoshu_corroded_visual ở trên (2 cờ đó chỉ đổi khi dùng /ego, Shin trigger
        # tự động qua tích DSB) — CHỈ đổi ảnh /id khi CHƯA Ăn Mòn VÀ CHƯA Thức Tỉnh (2
        # trạng thái đó đã có ảnh idle riêng của chính nó, xem 2 elif bên dưới), tránh
        # đè lên ảnh Ăn Mòn/Thức Tỉnh đã quan trọng hơn về mặt thông tin trạng thái.
        shin_active = bool(
            not corroded and not ryoshu_corroded_visual and not ryoshu_awakened_visual
            and live_player is not None and equip_key == RYOSHU_BLADE_KEY
            and is_shin_active(ensure_status(live_player))
        ) or bool(
            live_player is not None and equip_key == _RODION_KEY and _rodion_shin_on(live_player)
        )  # 💢 Rodion — Shin - Disgrace (cờ riêng trong core/rodion.py)

        if corroded and corrosion_sprites:
            view = None
            corr_name = get_corrosion_name(equip_key)
            corr_skill_text = get_corrosion_full_skill_text(equip_key, char.skills)
            live_player = game.players[author.id]

            embed = discord.Embed(
                title=f"⚠️ {char.name} — Trạng Thái ĂN MÒN: {corr_name}",
                description="Cơ thể đã bị Ăn Mòn hoàn toàn, sức mạnh hắc ám vẫn đang gặm nhấm tâm trí...",
                color=0x992D22
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", annotate_skills_with_coin_badges(corr_skill_text, char.skill_list))
            embed.set_image(url=corrosion_sprites.get("idle_sprite"))
        elif bloodied_hand_stage > 1:
            view = None
            stage_name = get_bloodied_hand_stage_name(equip_key, bloodied_hand_stage)
            stage_idle_image = get_bloodied_hand_idle_image(equip_key, bloodied_hand_stage, char.image_url)
            stage_skills_text = get_bloodied_hand_skills_text(equip_key, bloodied_hand_stage, char.skills)
            hp_percent = round((live_player["hp"] / live_player["max_hp"]) * 100) if live_player["max_hp"] else 0

            embed = discord.Embed(
                title=f"🩸 {char.name} — {stage_name}",
                description=f"Ngưỡng máu đã kích hoạt biến đổi! (còn **{hp_percent}%** HP)",
                color=0x992D22
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", annotate_skills_with_coin_badges(stage_skills_text, char.skill_list))
            embed.set_image(url=stage_idle_image)
        elif angelica_masked:
            view = None
            ego_info = get_ego_skill(equip_key)
            passive_text = ego_info.get("manifest_passive", "Đang Đeo Mặt Nạ.")
            m_skill = ego_info.get("manifest_skill")

            # Skill mở khoá lúc Đeo Mặt Nạ (Durandal + Combo/Crystal Atelier/Furioso) được
            # tách RIÊNG khỏi field "Kỹ Năng" gốc (char.skills) thay vì nối chung 1 chuỗi —
            # Discord GIỚI HẠN CỨNG 1024 ký tự / field (embeds.fields[i].value), nối chung dễ
            # tràn (VD lỗi HTTPException 50035 khi Angelica có tới 5 skill mở khoá cùng lúc).
            unlocked_display = ""
            if m_skill:
                unlocked_display += (
                    f"🔓 **{m_skill['name']}** — {m_skill['dice']} Dice, "
                    f"{m_skill['dmg_min']}-{m_skill['dmg_max']} DMG, {m_skill['cooldown']} CD\n"
                )
            # BỘ SKILL PHỤ khác (Combo: Zelkova Workshop / Combo: Allas Workshop / Combo:
            # Atelier Logic / Crystal Atelier / Furioso — xem data/egos.py::"masked_extra_skills")
            # trước đây KHÔNG được liệt kê ở đây, chỉ có Durandal — đã bổ sung để toàn bộ Skill
            # mở khoá lúc Đeo Mặt Nạ đều hiện đủ trong `/id`, không riêng gì Durandal.
            for extra_skill in get_masked_extra_skills(equip_key):
                unlocked_display += (
                    f"🔓 **{extra_skill.name}** — {extra_skill.dice} Dice, "
                    f"{extra_skill.dmg_min}-{extra_skill.dmg_max} DMG, {extra_skill.cooldown} CD\n"
                )
            unlocked_display = unlocked_display.strip()

            embed = discord.Embed(
                title=f"🎭 {char.name} — Đang Đeo Mặt Nạ",
                description=(
                    "Trạng thái này tồn tại **VĨNH VIỄN** tới khi tự dùng `/ego` để Gỡ Mặt Nạ.\n"
                    f"💠 **Nội tại:** {passive_text}"
                ),
                color=0x8E44AD
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", annotate_skills_with_coin_badges(char.skills, char.skill_list))
            if unlocked_display:
                add_field_chunked(
                    embed,
                    "🔓 Skill Mở Khoá — Đang Đeo Mặt Nạ (chỉ dùng được qua `/skill`)",
                    unlocked_display,
                )
            embed.set_image(url=ego_info.get("image_url_normal", char.image_url))
        elif manifest_awakened:
            view = None
            ego_info = get_ego_skill(equip_key)
            passive_text = ego_info.get("manifest_passive", "Tự động **COUNTER** mọi đòn tấn công nhắm vào bạn.")
            m_skill = ego_info.get("manifest_skill")

            skills_display = annotate_skills_with_coin_badges(char.skills, char.skill_list)
            if m_skill:
                from core import npc_profile as _npcp
                if _npcp.hide_ego(equip_key):
                    skills_display += f"\n🔓 **{m_skill['name']}** *(chỉ dùng được khi đang Manifest, qua `/skill`)* — ??? Dice, ??? DMG, ??? CD"
                else:
                    skills_display += (
                        f"\n🔓 **{m_skill['name']}** *(chỉ dùng được khi đang Manifest, qua `/skill`)* — "
                        f"{m_skill['dice']} Dice, {m_skill['dmg_min']}-{m_skill['dmg_max']} DMG, {m_skill['cooldown']} CD"
                    )

            from core import npc_profile as _npcp
            _m_hidden = _npcp.is_hidden(equip_key)
            embed = discord.Embed(
                title=f"🌀 {char.name} — Đang Manifest E.G.O: {ego_info.get('name', '')}",
                description=(
                    f"Còn **{manifest_turns_remaining}** lượt trước khi Manifest kết thúc.\n"
                    f"💠 **Nội tại:** {passive_text}"
                ),
                color=0x8E44AD
            )
            embed.add_field(name="Máu (HP)", value="???/???" if _m_hidden else f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value="???" if _m_hidden else f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value="???" if _m_hidden else char.df, inline=True)
            embed.add_field(name="Tốc Độ", value="???" if _m_hidden else speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value="???" if _m_hidden else annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", _npcp.mask_skills_text(equip_key, skills_display) if _m_hidden else skills_display)
            _m_img = char.block_image_url
            if live_player:
                try:
                    from core import mao_faust_state as _mfs
                    if _mfs.is_mao(live_player):
                        embed.add_field(name="🌪️ Trạng Thái — Mao Faust", value=_mfs.badge(live_player), inline=False)
                        _mao_aura = _mfs.aura_image_url(live_player)
                        if _mao_aura:
                            _m_img = _mao_aura
                except Exception:
                    pass
            embed.set_image(url=_m_img)
        elif (equip_key == don_kit.DON_KEY and live_player is not None and not corroded
              and (don_state.form(live_player) == "effloresced" or don_state.state(live_player)["shin"])):
            # 🌸 Don Index: Effloresced E.G.O::Procuration và/hoặc Shin (心) - Procuration. Ảnh: Shin ghi đè idle (cả idle thường lẫn Effloresced).
            _don_eff = don_state.form(live_player) == "effloresced"
            _don_shin = bool(don_state.state(live_player)["shin"])
            skills_display = (
                annotate_skills_with_coin_badges(char.phase2_skills_text, char.phase2_skill_list)
                if (_don_eff and char.phase2_skills_text)
                else annotate_skills_with_coin_badges(char.skills, char.skill_list)
            )
            _don_title = "🌸 Effloresced E.G.O::Procuration" if _don_eff else "Index Proxy"
            if _don_shin:
                _don_title += " + 👁️ Shin (心)"
            embed = discord.Embed(
                title=f"{_don_title} — {char.name}",
                description="Còng đã được tháo — Prescript phải được thực thi." if _don_eff else "Đang mang Shin (心) - Procuration.",
                color=0x992D22
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", skills_display)
            if _don_eff:
                embed.add_field(name="🙏 Faith Beyond Question", value="Speed +1 · Offense/Defense Level +2 · +1 Poise Potency (Base Skill) · SP không tụt dưới -15 do Base Skill", inline=False)
            if _don_shin:
                embed.add_field(name="👁️ Shin (心) - Procuration", value="Speed +2 · Offense/Defense Level +1 · +1 Poise Potency & Count (Base Skill) · Base Skill +(% HP đã mất / 2)% sát thương (tối đa 40%)", inline=False)
            _don_img = don_state.image_for(live_player, "idle") or char.image_url
            if _don_img:
                embed.set_image(url=_don_img)
            view = None
        elif equip_key == qoh_don_kit.QOH_KEY and live_player is not None and not corroded:
            # 💗 QoH: bộ skill + ảnh theo dạng Plus (SP>=0) / Minus (SP<0)
            _q_minus = qoh_state.view_form(live_player) == "minus"   # theo SP tức thời (cơ chế vẫn chốt Turn Start)
            skills_display = (
                annotate_skills_with_coin_badges(char.phase2_skills_text, char.phase2_skill_list)
                if (_q_minus and char.phase2_skills_text)
                else annotate_skills_with_coin_badges(char.skills, char.skill_list)
            )
            embed = discord.Embed(
                title=("🌑 Regressive Transformation - Reversed" if _q_minus else "✨ Here Comes Magical Girl!") + f" — {char.name}",
                description=qoh_state.badge(live_player),
                color=0xE91E8C
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", skills_display)
            _q_img = qoh_state.image_for(live_player, "idle") or char.image_url
            if _q_img:
                embed.set_image(url=_q_img)
            view = None
        elif equip_key == sword_rodion_kit.SWORD_KEY and live_player is not None and not corroded:
            # 🗡️ Rodion Sword: bộ skill + ảnh theo dạng Blessing (SP>=0) / Despair (SP<0), theo SP tức thời (cơ chế chốt ở Turn Start)
            _s_despair = sword_state.view_form(live_player) == "despair"
            skills_display = (
                annotate_skills_with_coin_badges(char.phase2_skills_text, char.phase2_skill_list)
                if (_s_despair and char.phase2_skills_text)
                else annotate_skills_with_coin_badges(char.skills, char.skill_list)
            )
            embed = discord.Embed(
                title=("🌑 Knight of Despair" if _s_despair else "🛡️ Magical Girl of Justice") + f" — {char.name}",
                description=sword_state.badge(live_player),
                color=0x5865F2 if not _s_despair else 0x2C2F33
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", skills_display)
            _s_img = sword_state.image_for(live_player, "idle") or char.image_url
            if _s_img:
                embed.set_image(url=_s_img)
            view = None
        elif rien_phase == 2:
            phase_label = "Phase 2-2 (Indulgence in Prescripts)" if rien_sub_phase == 2 else "Phase 2"
            if char.phase2_skills_text:
                skills_display = annotate_skills_with_coin_badges(char.phase2_skills_text, char.phase2_skill_list)
            else:
                skills_display = annotate_skills_with_coin_badges(char.skills, char.skill_list)
            phase_image = (
                char.phase2_image_urls.get("idle_sub2") if rien_sub_phase == 2
                else char.phase2_image_urls.get("idle")
            ) or char.image_url
            try:   # 👁️ Rien đã đổi phase = đang có Shin (心) - Rien -> ảnh Shin (để trống URL thì giữ ảnh phase)
                from data.rien_kit import RIEN_SHIN_URL
                phase_image = RIEN_SHIN_URL or phase_image
            except Exception:
                pass

            embed = discord.Embed(
                title=f"🌑 {char.name} — {phase_label}",
                description="Đã tháo mặt nạ, sức mạnh thật sự của The Index Nursefather trỗi dậy.",
                color=0x992D22
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", skills_display)
            embed.set_image(url=phase_image)
            view = None
        elif mortenax_transformed:
            # ⚠️ KHÔNG dùng "idle_sub2" (Mortenax không có sub-phase như Rien Phase
            # 2-2) — chỉ đúng 1 mức biến hình duy nhất "Blazing Flames".
            skills_display = (
                annotate_skills_with_coin_badges(char.phase2_skills_text, char.phase2_skill_list)
                if char.phase2_skills_text
                else annotate_skills_with_coin_badges(char.skills, char.skill_list)
            )
            phase_image = char.phase2_image_urls.get("idle") or char.image_url

            embed = discord.Embed(
                title=f"🔥 {char.name} — Blazing Flames",
                description=(
                    "Đã kích hoạt E.G.O **Fornax Ex Corpore** — Nhục Thân Bất Hoại nhường chỗ "
                    "cho lửa Vô Tận thiêu đốt chính bản thân để đổi lấy sức mạnh."
                ),
                color=0x992D22
            )
            embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", skills_display)
            if mortenax_status_text:
                add_field_chunked(embed, "🩸🔥 Nội Tại — Mortenax Blade", mortenax_status_text)
            if equip_key in ("vergilius", "color fixer - kali"):   # thêm danh sách Skill E.G.O
                add_rien_phase_fields(embed, equip_key, char)
            embed.set_image(url=phase_image)
            view = None
        elif equip_key == SHI_FAUST_KEY:
            # --- DẠNG CẬN CHIẾN/TẦM XA CỦA SHI FAUST — CHỈ id này có nút chuyển Dạng.
            # Đọc Dạng đang áp dụng thật (ưu tiên trận đang diễn ra, xem
            # get_shi_faust_ranged_form()) rồi hiện đúng ATK/Skill/Ảnh khớp Dạng đó, đính
            # kèm ShiFaustFormView để người chơi bấm chuyển đổi ngay tại chính embed này.
            ranged_form = self.get_shi_faust_ranged_form(author.id)
            hp_display = f"{live_player['hp']}/{live_player['max_hp']}" if live_player is not None else char.hp
            atk_display = char.ranged_atk if ranged_form else char.atk
            skills_display = (
                annotate_skills_with_coin_badges(char.ranged_skills_text, char.ranged_skill_list)
                if ranged_form
                else annotate_skills_with_coin_badges(char.skills, char.skill_list)
            )
            idle_image = char.ranged_image_url if ranged_form else char.image_url
            form_label = "🏹 Dạng Tầm Xa (Ready to Loose)" if ranged_form else "⚔️ Dạng Cận Chiến"

            embed = discord.Embed(
                title=f"🪪 {author.display_name} đang trang bị {char.name} — {form_label}",
                description=(
                    "Trạng thái hiện tại: **Bình thường** (chưa Ăn Mòn).\n"
                    "Bấm nút bên dưới để chuyển đổi Dạng Cận Chiến ⇄ Tầm Xa."
                ),
                color=COLOR_EQUIP
            )
            embed.add_field(name="Máu (HP)", value=hp_display, inline=True)
            atk_dmg_type = char.ranged_atk_damage_type if ranged_form else char.atk_damage_type
            embed.add_field(name="Tấn Công", value=f"{atk_display} {damage_badge(atk_dmg_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", skills_display)
            embed.set_image(url=idle_image)
            embed.set_footer(text="🏹 Tầm Xa: ATK 30-40, Skill 3 đổi thành Bow's Glimmer  ·  ⚔️ Cận Chiến: chỉ số gốc")
            view = ShiFaustFormView(self, author)
        elif ryoshu_corroded_visual:
            view = None
            hp_display = f"{live_player['hp']}/{live_player['max_hp']}" if live_player is not None else char.hp
            embed = discord.Embed(
                title=f"☣️ {char.name} — Ăn Mòn (Great Trichiliocosm)",
                description=(
                    "Đã dùng `/ego` lúc Tinh Thần **Âm** — trạng thái này tồn tại **VĨNH VIỄN**, "
                    "không thể quay lại hình dạng ban đầu (dù Tinh Thần sau đó hồi dương)."
                ),
                color=0x992D22
            )
            embed.add_field(name="Máu (HP)", value=hp_display, inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", annotate_skills_with_coin_badges(char.skills, char.skill_list))
            if has_ryoshu_kit(equip_key):
                add_field_chunked(
                    embed,
                    "🕸️ Nội Tại — Ryōshū (Blade of the House of Spiders)",
                    get_ryoshu_passive_text(equip_key),
                )
            embed.set_image(url=assets.ID_RYOSHU_BLADE_CORROSION_IDLE)
        elif ryoshu_awakened_visual:
            view = None
            hp_display = f"{live_player['hp']}/{live_player['max_hp']}" if live_player is not None else char.hp
            embed = discord.Embed(
                title=f"🌀 {char.name} — Thức Tỉnh (Great Trichiliocosm)",
                description="Đã dùng `/ego` thành công lúc Tinh Thần **Dương** — giữ hình dạng này tới hết trận.",
                color=0x8E44AD
            )
            embed.add_field(name="Máu (HP)", value=hp_display, inline=True)
            embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
            embed.add_field(name="Tốc Độ", value=speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", annotate_skills_with_coin_badges(char.skills, char.skill_list))
            if has_ryoshu_kit(equip_key):
                add_field_chunked(
                    embed,
                    "🕸️ Nội Tại — Ryōshū (Blade of the House of Spiders)",
                    get_ryoshu_passive_text(equip_key),
                )
            embed.set_image(url=assets.ID_RYOSHU_BLADE_AWAKENED_IDLE)
        else:
            # HP hiển thị: nếu đang trong trận thì lấy HP thực tế (live), không thì dùng stat gốc.
            hp_display = f"{live_player['hp']}/{live_player['max_hp']}" if live_player is not None else char.hp

            # Nếu đang ở Bậc Hardblood 2/3, thay Skill hiển thị bằng bản biến thể đã nâng cấp.
            skills_display = char.skills
            if hardblood_stack > 0:
                skills_display = get_hardblood_skills_text(equip_key, hardblood_stack, char.skills)
            skills_display = annotate_skills_with_coin_badges(skills_display, char.skill_list)

            title_suffix = f" — 🩸 Hardblood Bậc {hardblood_stage}" if hardblood_stage > 1 else ""
            if shin_active:
                title_suffix += " · 👁️ Shin (心)"
            from core import npc_profile as _npcp
            _id_hidden = _npcp.is_hidden(equip_key)
            embed = discord.Embed(
                title=f"🪪 {author.display_name} đang trang bị {char.name}{title_suffix}",
                description="Trạng thái hiện tại: **Bình thường** (chưa Ăn Mòn).",
                color=COLOR_EQUIP
            )
            embed.add_field(name="Máu (HP)", value=("???/???" if live_player is not None else "???") if _id_hidden else hp_display, inline=True)
            embed.add_field(name="Tấn Công", value="???" if _id_hidden else f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
            embed.add_field(name="Phòng Thủ", value="???" if _id_hidden else char.df, inline=True)
            embed.add_field(name="Tốc Độ", value="???" if _id_hidden else speed_text(equip_key, char), inline=False)
            embed.add_field(name="Kháng Tính", value="???" if _id_hidden else annotate_resists_with_damage_badges(char.resists), inline=False)
            add_field_chunked(embed, "Kỹ Năng", _npcp.mask_skills_text(equip_key, skills_display) if _id_hidden else skills_display)
            if has_hardblood(equip_key) and live_player is not None:
                embed.add_field(
                    name="🩸 Hardblood (Nội Tại)",
                    value=f"Stack **{hardblood_stack}**/30 — Bậc **{hardblood_stage}**",
                    inline=False
                )
            # 🕸️ RYŌSHŪ — trước đây id này KHÔNG có bất kỳ đoạn text nào giải thích
            # trọn bộ cơ chế nội tại (Poise/Afterimage Reverberation/Entanglement/
            # String Severance/Entangled Life/Bladetrail/Phantom Trace/Shin) ở /id,
            # KHÁC hẳn Hardblood/Bloodied Hand luôn có field riêng — người chơi chỉ
            # thấy được các passive này qua badge trong combat log SAU KHI đã có
            # stack, không có nơi nào giới thiệu trước. add_field_chunked() tự chia
            # nhỏ nếu text vượt 1024 ký tự (Discord field limit).
            if has_ryoshu_kit(equip_key):
                add_field_chunked(
                    embed,
                    "🕸️ Nội Tại — Ryōshū (Blade of the House of Spiders)",
                    get_ryoshu_passive_text(equip_key),
                )
            # 🩸🔥 MORTENAX BLADE — trước đây id này KHÔNG có bất kỳ field nào ở /id
            # hiển thị 4 tầng số liệu ẩn (Huyết Hỏa, Karma, %giảm thương, trạng thái
            # Blazing Flames) dù kit khá phức tạp — người chơi hoàn toàn "mù" trước
            # các cơ chế nội tại của chính id mình (KHÁC hẳn Hardblood/Ryōshū ở trên
            # luôn có field riêng). Chỉ hiện khi ĐANG trong 1 trận (mortenax_status_text
            # là None nếu live_player rỗng — không có số liệu nào để xem lúc ngoài trận).
            if mortenax_status_text:
                add_field_chunked(embed, "🩸🔥 Nội Tại — Mortenax Blade", mortenax_status_text)
            if equip_key in ("vergilius", "color fixer - kali"):   # thêm danh sách Skill E.G.O
                add_rien_phase_fields(embed, equip_key, char)
            # 🕷️ RODION — field Nội Tại (Eye/Overheat/Fuck Off!/Precognition) + trạng thái thật nếu đang trong trận.
            if equip_key == _RODION_KEY:
                add_field_chunked(embed, "🕷️ Nội Tại — Rodion", _rodion_id_text(live_player))
            _id_img = (char.shin_status_image_url or char.image_url) if shin_active else char.image_url
            if not shin_active and live_player:
                try:
                    from core import mao_faust_state as _mfs
                    if _mfs.is_mao(live_player):
                        add_field_chunked(embed, "🌪️ Trạng Thái — Mao Faust", _mfs.badge(live_player))
                    _mao_aura = _mfs.aura_image_url(live_player)
                    if _mao_aura:
                        _id_img = _mao_aura
                except Exception:
                    pass
            embed.set_image(url=_id_img)
            view = None

        return embed, view


async def setup(bot):
    await bot.add_cog(IdentityCog(bot))