# ⚠️ ĐÃ CHUYỂN 14 lệnh hybrid -> commands.command (prefix `!` thuần) — bot đã chạm
# trần 100 Slash Command của Discord, không còn chỗ cho lệnh mới (VD hệ Đấu Ma
# Pháp gộp ở cogs/personal_skills.py). 14 lệnh bị đổi: corrosion_squad, fight,
# attack, focus, clash, block, evade, skill, check, nham, ego, awaken, surrender,
# result — TOÀN BỘ giờ chỉ dùng được qua `!`, KHÔNG còn `/`. Các decorator
# @app_commands.describe/@app_commands.choices phía dưới vẫn còn nguyên (an toàn,
# chạy trước commands.command() nên không lỗi) nhưng từ giờ KHÔNG còn tác dụng gì
# (chỉ dùng cho slash) — có thể xoá dần nếu muốn dọn code, không bắt buộc.
import discord
import asyncio
import io
from discord.ext import commands
from discord import app_commands
import random
import re
import logging
import time
import typing

from core.battle import Battle
from core import multi_id  # 👥 Dungeon nhiều ID
from core import slot_phase as _slot_phase  # 🎯 nhắm theo Ô + Speed từng Ô
from core import slot_planner as _slot_planner  # 🎯 Win Rate: xếp thế trận (Clash chính + CHẶN HỘ đòn thừa)
from core.coinflip import sanity_level_multiplier  # 🎯 dùng cho /nham (xem trước Clash)
from core.coinflip import roll_team_split_scene  # 🎬 tỉ lệ "vào cảnh" Clash — dùng CHUNG
                                                    # với core/dungeon_battle.py, xem
                                                    # docstring _maybe_build_clash_round_embeds()
from core.clash_bridge import coin_row as _coin_row  # ⚔️ Clash v2 UI
from core.damage_types import DAMAGE_EMOJI as _DAMAGE_EMOJI  # emoji Slash/Pierce/Blunt cho từng xu
from core.coinflip import clash_status_label  # 🏷️ Nhãn mức độ chênh lệch Clash (Cân
                                                # Bằng/Bất Lợi/Áp Đảo...) — CHUYỂN sang
                                                # core/coinflip.py để core/battle.py và
                                                # core/dungeon_battle.py dùng lại được
                                                # (2 module đó KHÔNG được import ngược
                                                # cogs/combat.py). File này KHÔNG còn tự
                                                # định nghĩa bảng ngưỡng riêng nữa — xem
                                                # docstring clash_status_label() ở đó.
from core.corrosion_tiers import block_dice_cap_for_entity, hp_multiplier_for_entity, part_count_for_entity
import core.corrosion_body_parts as corrosion_body_parts
from ui.views import ChallengeView
from config import COLOR_CHALLENGE, COLOR_RESULT
from data.identities import IDENTITY_DB
import data.assets as assets
from data.gacha_banners import get_rateup_identity_keys, LIMBUS_OFFRATE_POOL_NO_BOSS
from core.models import (
    get_max_hp, is_state_ego, get_ego_skill,
    get_corrosion_sprites, get_corrosion_name, get_corrosion_skill_text, get_corrosion_full_skill_text,
    has_hardblood, get_hardblood_stage,
    has_poise, get_poise_max_stack,
    has_bloodied_hand, get_bloodied_hand_stage,
    get_masked_extra_skills,
    RYOSHU_BLADE_KEY,
)
from core.ui_helpers import (
    hp_bar, hp_state_color, worst_ratio_color, narrate_hp_state, narrate_panic, sanity_tag,
    add_field_chunked, format_status_effects,
    # 🕸️ RYŌSHŪ (Blade of the House of Spiders) — 3 cơ chế 羅生 trước đây tính đúng vào
    # dmg (core/models.py) nhưng KHÔNG hiện ở đâu trong /result. entanglement_badge()/
    # string_severance_badge() tự trả "" trong PvP (stack luôn = 0, xem ghi chú ở
    # core/battle.py) nên gọi an toàn ở CẢ 2 nhánh PvP lẫn Dungeon bên dưới mà không cần
    # tự if/else theo chế độ trận.
    entanglement_badge, string_severance_badge, entangled_life_badge,
    # 🗡️ DSB (Dihui Star's Blade) — tiến độ tới ngưỡng "Thức Tỉnh" (50), TRƯỚC bản sửa
    # này KHÔNG hiện ở đâu trong /result cả (chỉ lộ diện qua 1 dòng log lúc auto-trigger
    # bắn ra) — xem core/ui_helpers.py::dsb_badge().
    dsb_badge,
)
from data.black_silence_flashback import (
    ANGELICA_DEATH_FLASHBACK, BEAT_DELAY_SECONDS, MEMORY_DELAY_SECONDS, FLASHBACK_IMAGE_COLOR,
)
from data.black_silence_bygone_phases import (
    PHASE_ORDER, PHASES, get_unlocked_skills, FLASHBACK_DISTORTED_EGO, get_flashback_skill_list,
)
from core.economy import (
    grant_weekly_floor_clear_reward, roll_boss_ticket_reward, weekly_floor_clear_progress, add_currency,
    apply_hardcore_death_penalty, HARDCORE_LOSS_PER_DEATH, HARDCORE_MAX_HP, get_hardcore_hp,
)
from config import EMOJI_LUNACY, EMOJI_TICKET
from core import hunger
from core import user_level
# --- Auto-tracking Chứng Chỉ Fixer & Quest Office NGAY KHI quái/người chết thật trong
# Dungeon (thay cho `/fixer_trial_report` + `/fixer_quest_report` tự khai đã bị xoá —
# xem cogs/apocalypse.py và core/dungeon_battle.py::resolve_turn() "newly_dead_enemies_is_boss") ---
import config as bot_config
from core import guild_config as gcfg
from core.fixer import (
    record_kill as fixer_record_kill, record_floor as fixer_record_floor,
    record_death as fixer_record_death, check_trial_result as fixer_check_trial_result,
    is_color_fixer, record_weekly_kill as fixer_record_weekly_kill,
)
from core.world_event import record_quest_kill as world_event_record_quest_kill
from core.storage import save_state
from core.hardcore_roles import sync_dead_role_for_member, announce_hardcore_death
from core.corrosion_cult import (
    ROLE_TIN_DO, ROLE_BACH_TU_TE, CorrosionState, mark_corrupted_death, record_infection_kill,
    roll_infection, apply_infection_gain, check_mass_escape, max_corrosion,
    is_ai_mode, ensure_daily_targets, admin_set_corrosion, set_control_mode, CONTROL_MODE_AI,
    register_fixer_kill,
)
from core import lcorp  # 🏢 L Corp — bắt giữ Dị Thường khi Fixer hạ gục THẬT (xem hook bên dưới)
from core import rodion  # 🕷️ Rodion — gọi đúng tên Defense "Fuck Off!"/"Precognition"
from core import mortenax  # 🩸🔥 Mortenax Blade — khoá /block VÀ /evade (Nhục Thân Bất Hoại)
from cogs.apocalypse import BOSS_ESCAPE_WEIGHT, on_became_corrupted, on_left_corrosion
from core.apoc_mobs import mobs_from_dungeon_enemies
from cogs.dungeon import GUN_TYPES, DISTANCE_TYPES, gun_hit_chance, _resolve_key

SLASH_TIP = "💡 Dùng lệnh dạng **Slash** (`/attack`, `/focus`, `/block`, `/evade`, `/skill`, `/ego`, `/awaken`) thay vì `!` để ẩn thông tin hành động!"

EMBED_FIELD_MAX = 1024


def _split_text(text: str, limit: int = EMBED_FIELD_MAX) -> list[str]:
    """Cắt `text` thành các mảnh <= limit ký tự, ưu tiên cắt theo dòng (không bẻ giữa dòng nếu tránh được)."""
    chunks, cur = [], ""
    for line in str(text).split("\n"):
        while len(line) > limit:
            if cur:
                chunks.append(cur); cur = ""
            chunks.append(line[:limit]); line = line[limit:]
        if cur and len(cur) + 1 + len(line) > limit:
            chunks.append(cur); cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        chunks.append(cur)
    return chunks or ["—"]


def _prescript_targets(game) -> dict:
    """📜 Prescript's Target của người chơi Rien/Don trong Dungeon: {eid Quái: [(tag, tên người chơi), ...]}.
    Rien và Don MỖI NGƯỜI có Target riêng (sắc lệnh tự giao, bốc ngẫu nhiên độc lập) -> có thể trùng 1 Quái hoặc 2 Quái khác nhau."""
    out: dict = {}
    try:
        enemies = getattr(game, "enemies", None) or {}
        for p in getattr(game, "players", {}).values():
            if p.get("hp", 0) <= 0:
                continue
            tag = tgt = None
            if getattr(game, "_is_player_don", lambda _p: False)(p):
                from core import don_state as _dsx
                tag, tgt = "🌸 Don", _dsx.state(p).get("target")
            elif getattr(game, "_is_player_rien", lambda _p: False)(p):
                from core import rien_state as _rsx
                tag, tgt = "📜 Rien", _rsx.state(p).get("target")
            if tag and tgt is not None and tgt in enemies and enemies[tgt].get("hp", 0) > 0:
                out.setdefault(tgt, []).append((tag, p.get("name", "?")))
    except Exception:
        logging.exception("_prescript_targets lỗi")
    return out


def _prescript_head_lines(game) -> list[str]:
    """Dòng Prescript's Target ĐẦU embed. Cùng 1 Quái -> GỘP 1 dòng chung (Rien & Don); 2 Quái khác nhau -> 2 dòng tách."""
    lines = []
    for eid, who in _prescript_targets(game).items():
        name = game.enemies[eid].get("name", "???")
        lines.append(f"📜 **Prescript's Target:** {name} (Q{eid}) — " + " & ".join(f"{t} {n}" for t, n in who))
    return lines


def build_book_pages(sections, *, title: str, color: int = 0x5865F2, description: str | None = None,
                     footer: str = "", per_page: int = 4, char_budget: int = 5000) -> list:
    """📖 Gom nhiều mục (tên_field, text) thành các TRANG embed như cuốn sách. Mục nào dài hơn 1024 ký tự thì tự tách
    thành nhiều field "(tiếp 2/3)"; mỗi trang tối đa `per_page` field và ~`char_budget` ký tự (trần embed Discord = 6000)."""
    fields = []
    for name, text in sections:
        chunks = _split_text(text)
        for n, c in enumerate(chunks):
            fields.append((name if n == 0 else f"{name} (tiếp {n + 1}/{len(chunks)})", c))
    pages, cur, size = [], [], 0
    for f in fields:
        fs = len(f[0]) + len(f[1])
        if cur and (len(cur) >= per_page or size + fs > char_budget):
            pages.append(cur); cur, size = [], 0
        cur.append(f); size += fs
    if cur:
        pages.append(cur)
    pages = pages or [[]]
    total, embeds = len(pages), []
    for n, pg in enumerate(pages, 1):
        e = discord.Embed(title=title[:256], color=color, description=(description if n == 1 else None))
        for name, text in pg:
            e.add_field(name=name[:256], value=text[:EMBED_FIELD_MAX], inline=False)
        tag = f"📖 Trang {n}/{total}" if total > 1 else ""
        e.set_footer(text=" · ".join(x for x in (tag, footer) if x)[:2048])
        embeds.append(e)
    return embeds


class BookView(discord.ui.View):
    """Lật trang embed ◀ ▶ (chỉ người gọi lệnh lật được). `forecast=(cog, game, uid, focus)` thêm nút 📊 Tỉ lệ thắng."""
    def __init__(self, pages, owner_id, forecast=None, timeout=900):
        super().__init__(timeout=timeout)
        self.pages, self.owner_id, self.i, self.message = pages, owner_id, 0, None
        if len(pages) <= 1:
            for b in (self.first, self.prev, self.counter, self.next, self.last):
                self.remove_item(b)
        if forecast:
            btn = discord.ui.Button(label="Tỉ lệ thắng & Sát thương", emoji="📊", style=discord.ButtonStyle.primary)
            cog, game, uid, focus = forecast

            async def _cb(interaction: discord.Interaction):
                await _send_forecast(interaction, cog, game, uid, focus)
            btn.callback = _cb
            self.add_item(btn)
            for _lab, _emo, _m, _sty in (("Win Rate", "🎯", "win", discord.ButtonStyle.success),
                                         ("Damage", "💥", "dmg", discord.ButtonStyle.danger)):
                _b = discord.ui.Button(label=_lab, emoji=_emo, style=_sty)

                async def _cb2(interaction: discord.Interaction, _mode=_m):
                    await _open_autoplan(interaction, cog, game, uid, _mode)
                _b.callback = _cb2
                self.add_item(_b)
        self._sync()

    def _sync(self):
        n = len(self.pages)
        if n > 1:
            self.first.disabled = self.prev.disabled = self.i <= 0
            self.last.disabled = self.next.disabled = self.i >= n - 1
            self.counter.label = f"{self.i + 1}/{n}"

    async def _go(self, interaction: discord.Interaction, i: int):
        if interaction.user.id != multi_id.owner_of_uid(self.owner_id):
            return await interaction.response.send_message("❌ Chỉ người gọi lệnh mới lật trang được!", ephemeral=True)
        self.i = max(0, min(len(self.pages) - 1, i))
        self._sync()
        await interaction.response.edit_message(embed=self.pages[self.i], view=self)

    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary)
    async def first(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, 0)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def prev(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, self.i - 1)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.secondary, disabled=True)
    async def counter(self, interaction: discord.Interaction, button: discord.ui.Button):
        pass

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, self.i + 1)

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary)
    async def last(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, len(self.pages) - 1)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass


def _win_label(p: float) -> str:
    """Nhãn theo ngưỡng của engine: Hopeless <10% · Struggling 10-40% · Neutral 40-60% · Favored 60-90% · Dominating >90%."""
    return ("Hopeless" if p < 0.10 else "Struggling" if p < 0.40 else "Neutral" if p < 0.60
            else "Favored" if p < 0.90 else "Dominating")


def _win_txt(fc: dict) -> str:
    """Win Rate 1 dòng. Có mô phỏng cả Clash (p_clash_win) -> dùng nó; đường một chiều -> KHÔNG in % (không có Clash)."""
    if fc.get("one_sided"):
        return "➡️ **Một chiều** (không Clash)"
    if fc.get("p_clash_win") is not None:
        pc = float(fc["p_clash_win"])
        return f"🎯 **{pc:.0%}** thắng Clash ({_win_label(pc)}) · xu đầu {fc['p_win']:.0%}"
    return f"🎯 **{fc['p_win']:.0%}** xu đầu ({fc['label']})"


def _win_detail(fc: dict) -> str:
    """Win Rate nhiều dòng cho /nham và bảng 📊."""
    if fc.get("one_sided"):
        return "➡️ **Đánh một chiều** — hai Ô không Clash nhau nên KHÔNG có Win Rate (xem Sát thương)."
    if fc.get("p_clash_win") is not None:
        pc = float(fc["p_clash_win"])
        return (f"🎯 **Win Rate (cả Clash): {pc:.0%}** · hoà {fc['p_clash_draw']:.0%} · thua {fc['p_clash_lose']:.0%} — *{_win_label(pc)}*\n"
                f"🪙 Xu còn lại kỳ vọng: bạn ~{fc['exp_left_a']:.1f} · Quái ~{fc['exp_left_b']:.1f} · (chỉ vòng đầu: {fc['p_win']:.0%} — {fc['label']})")
    return f"🎯 **Win Rate: {fc['p_win']:.0%}** (chỉ vòng đầu) · hoà {fc['p_tie']:.0%} · thua {fc['p_lose']:.0%} — *{fc['label']}*"


async def _send_book(ctx, pages, owner_id, *, forecast=None, ephemeral=False, file=None):
    """Gửi 1 trang (không nút nếu không cần) hoặc cả cuốn có nút lật trang. `file` = ảnh đính kèm (trang 1 trỏ attachment://)."""
    kw = {"file": file} if file is not None else {}
    if len(pages) <= 1 and not forecast:
        return await ctx.send(embed=pages[0], ephemeral=ephemeral, **kw)
    view = BookView(pages, owner_id, forecast=forecast)
    view.message = await ctx.send(embed=pages[0], view=view, ephemeral=ephemeral, **kw)
    return view.message


async def _send_forecast(interaction: discord.Interaction, cog, game, uid, focus):
    if interaction.user.id != multi_id.owner_of_uid(uid):
        return await interaction.response.send_message("❌ Nút này không dành cho bạn!", ephemeral=True)
    if uid not in getattr(game, "players", {}):
        return await interaction.response.send_message("❌ Trận đấu đã kết thúc hoặc bạn không còn trong trận!", ephemeral=True)
    try:
        pages = cog._forecast_pages(game, uid, focus)
    except Exception as exc:
        return await interaction.response.send_message(f"❌ Không tính được lúc này: `{exc}`", ephemeral=True)
    if len(pages) <= 1:
        return await interaction.response.send_message(embed=pages[0], ephemeral=True)
    view = BookView(pages, uid)
    await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)


class ForecastView(discord.ui.View):
    """Nút 📊 "Tỉ lệ thắng & Sát thương" (dùng dưới tin /aim). Chỉ người gọi bấm được; kết quả nhiều trang thì lật như sách."""
    def __init__(self, cog, game, uid, focus_enemy=None):
        super().__init__(timeout=900)
        self.cog, self.game, self.uid, self.focus_enemy = cog, game, uid, focus_enemy
        self.message = None

    @discord.ui.button(label="Tỉ lệ thắng & Sát thương", emoji="📊", style=discord.ButtonStyle.primary)
    async def show(self, interaction: discord.Interaction, button: discord.ui.Button):
        await _send_forecast(interaction, self.cog, self.game, self.uid, self.focus_enemy)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass


try:   # 🖼️ ảnh nối dây (Pillow tuỳ chọn — thiếu thì chỉ hiện chữ)
    from core import aim_diagram as _aimd
except Exception:  # pragma: no cover
    _aimd = None

_MISSING = object()

# 🌟🛡️💨 Hành động đặc biệt trong bảng nháp (ngoài skill): E.G.O / Block (Guard) / Evade. Giá trị "skill" trong plan = khoá này.
SPECIAL = {"@ego": ("ego", "E.G.O", "🌟"), "@block": ("block", "Block", "🛡️"), "@evade": ("evade", "Evade", "💨")}
DEFENSE_FACTOR = 0.6   # Win mode: Block/Evade chỉ được tự chọn khi skill tấn công thua xa (tránh spam thủ)


class AutoPlanView(discord.ui.View):
    """🤖 Tự xếp skill (kiểu nút Win Rate / Damage của game). Chỉ là BẢN NHÁP: bấm 🎯 Win Rate (ưu tiên xác suất thắng Clash)
    hoặc 💥 Damage (all-in sát thương) để bot đề xuất skill + Ô Quái cho từng Ô còn trống; bạn chỉnh tay từng Ô bằng 3 menu
    (chọn Ô -> đổi skill -> đổi dây nối tới Ô Quái), rồi ✅ Xác nhận mới thật sự gán. Chưa xác nhận thì KHÔNG đổi gì trong trận."""

    def __init__(self, cog, game, uid):
        super().__init__(timeout=600)
        self.cog, self.game, self.uid = cog, game, uid
        self.mode, self.plan, self.sel, self.notice = None, {}, None, ""
        self.slots = list(range(game.slots_used.get(uid, 0), game.slots_total(uid)))
        self.ov = game.slot_overview(uid)
        self.skills = self._collect_skills()

    # ---------- dữ liệu ----------
    def _collect_skills(self):
        out, seen, p = [], set(), self.game.players[self.uid]
        for i in range(1, 13):
            try:
                sk = self.game._find_skill(p, str(i))
            except Exception:
                break
            if sk is None:
                break
            if sk.name not in seen:
                seen.add(sk.name)
                out.append(sk)
        return out

    def _on_cooldown(self, name):
        v = (self.game.players[self.uid].get("skill_cooldowns") or {}).get(name, 0)
        return isinstance(v, (int, float)) and v > 0

    def _locked_reason(self, sk):
        """Lý do skill CHƯA dùng được lúc này (None = dùng được) — phản chiếu các gate chỉ-đọc của roll_skill, KHÔNG đổi state."""
        g, p, name = self.game, self.game.players[self.uid], sk.name
        if name in SPECIAL:
            return self._special_locked(name)
        if self._on_cooldown(name):
            return "đang hồi chiêu"
        try:
            import core.dungeon_battle as db
            from core import rien_state as rs, rodion as rd
            if g._is_player_rien(p) and not rs.player_skill_gate(p, name):
                return f"cần đủ {rs.HERMES_MAX} Hermes (hiện {rs.state(p)['hermes']})"
            ek = p.get("equip_key")
            if ek == db.RYOSHU_BLADE_KEY:
                if name in (db.RYOSHU_S1_2_TIANSHA_NAME, db.RYOSHU_S3_3_NAME):
                    return "chỉ tự kích hoạt"
                if name == db.RYOSHU_S3_2_NAME and not p.get("ryoshu_rend_unlocked"):
                    return "chưa mở khoá"
                if name in db.RYOSHU_ECHOSHEAR_NAMES and p.get("string_severance", 0) <= 0:
                    return "cần String Severance"
            if ek == rd.RODION_KEY:
                if name == rd.SKILL_DISPOSAL and not p.get("rodion_disposal_ready"):
                    return "chưa mở khoá"
                if name == rd.SKILL_CERVO and not rd.must_use_cervo(p):
                    return "chưa mở khoá"
            ct = getattr(sk, "coin_types", None) or ["normal"] * sk.dice
            if db.any_is_follow_up(ct) and not db.has_follow_up(db.ensure_status(p)):
                return "cần [Follow-Up]"
        except Exception:
            pass   # không kiểm được -> coi như dùng được; lúc xác nhận roll_skill vẫn chặn và bot tự thử skill khác
        return None

    def _special_locked(self, key):
        """Lý do E.G.O / Block / Evade CHƯA dùng được (None = dùng được) — chỉ đọc, mirror các gate của /ego /block /evade."""
        g, p = self.game, self.game.players[self.uid]
        kind = SPECIAL[key][0]
        try:
            if g.is_tank_locked(self.uid) and kind != "block":
                return "đang Phòng Thủ Tuyệt Đối"
            if kind in ("block", "evade"):
                fn = mortenax.cannot_block if kind == "block" else mortenax.cannot_evade
                if fn(p, "equip_key"):
                    return "Nhục Thân Bất Hoại"
                return None
            ek = p.get("equip_key") or p.get("identity_key")
            if ek == "the thumb nursefather - rodion":
                return "không có E.G.O"
            if is_state_ego(g.get_ego_type(self.uid)):
                return "E.G.O dạng Trạng Thái — dùng /awaken"
            if p.get("ego_cooldown", 0) > 0:
                return f"hồi chiêu {p.get('ego_cooldown', 0)} lượt"
            if p.get("corroded") and not g._is_player_qoh(p):
                return "đã Ăn Mòn vĩnh viễn"
        except Exception:
            pass
        return None

    def _specials(self):
        """Ba mục đặc biệt dưới dạng đối tượng giống skill (chỉ cần .name) để chung menu/vòng lặp."""
        import types
        return [types.SimpleNamespace(name=k, dice=0, dmg_min=0, dmg_max=0, cooldown=0, special=True) for k in SPECIAL]

    SCORE_RUNS = 80   # số lần mô phỏng Clash khi CHẤM ĐIỂM nhiều ứng viên (hiển thị vẫn dùng mặc định, chính xác hơn)

    def _eval(self, k, skill_name, eid, eslot, runs=None):
        """Dự báo (chỉ tính, không đổi state): tạm đặt dây nối Ô k -> Quái eid/Ô eslot rồi trả khôi phục. Có cache theo (Ô, skill, đích, runs)."""
        cache = self.__dict__.setdefault("_ecache", {})
        ckey = (k, skill_name, eid, eslot, runs)
        if ckey in cache:
            return cache[ckey]
        p = self.game.players[self.uid]
        aims = p.setdefault("slot_aims", {})
        old = aims.get(k, _MISSING)
        aims[k] = (eid, eslot)
        try:
            if skill_name in SPECIAL:   # E.G.O / Block / Evade
                res = self.game.preview_clash_forecast(self.uid, SPECIAL[skill_name][0], None, eid, my_slot=k, mc_runs=runs)
            else:
                res = self.game.preview_clash_forecast(self.uid, "skill" if skill_name else "attack", skill_name, eid, my_slot=k, mc_runs=runs)
        except Exception:
            res = {"ok": False}
        finally:
            if old is _MISSING:
                aims.pop(k, None)
            else:
                aims[k] = old
        cache[ckey] = res
        return res

    @staticmethod
    def _score(fc, mode, def_factor=None):
        if not fc.get("ok"):
            return (-1.0, -1.0)
        lo, hi = fc.get("damage_a", (0, 0))
        avg = (lo + hi) / 2
        win = 0.5 if (fc.get("no_clash") or fc.get("one_sided")) else float(fc.get("p_clash_win", fc.get("p_win", 0.0)))
        if fc.get("my_kind") in ("block", "evade") and mode == "win":
            win *= DEFENSE_FACTOR if def_factor is None else def_factor   # thủ thắng Clash chỉ là không mất máu -> ưu tiên thấp hơn đòn đánh
        return (win, avg) if mode == "win" else (avg, win)

    def _default_target(self, k, link=False):
        g = self.game
        aim = ((g.players[self.uid].get("slot_aims") or {}).get(k))
        if aim and k not in getattr(self, "_stale", ()) and g.enemies.get(aim[0], {}).get("hp", 0) > 0:
            return aim
        if link:   # 🔗 giống !aim auto: Ô trống nhắm trả Ô Quái đang nhắm nó
            try:
                att = g._find_attackers(self.uid, k)
            except Exception:
                att = None
            if att:
                return (att[0][1], att[0][2])
        mine = self.ov.get("mine", [])
        pair = mine[k].get("pair") if k < len(mine) else None
        if pair and pair.get("kind") in ("clash", "intercept") and g.enemies.get(pair["eid"], {}).get("hp", 0) > 0:
            return (pair["eid"], pair["slot"])
        alive = sorted((e["hp"], eid) for eid, e in g.enemies.items() if e.get("hp", 0) > 0)
        # Ưu tiên Quái KHÔNG Né (Quái Né thì không Clash được, chỉ đánh một chiều)
        def _evades(eid):
            sa = [a for a in (g.enemies[eid].get("slot_actions") or []) if a]
            return bool(sa) and all(a.get("type") == "evade" for a in sa)
        alive = [t for t in alive if not _evades(t[1])] or alive
        return (alive[0][1], None) if alive else None

    # ---------- xếp nháp ----------
    # 🎲 ĐA DẠNG SKILL (như đi Mirror Dungeon: mỗi Ô một skill khác nhau, hoặc cách 1-2 Ô mới trùng nhau)
    MAX_SAME_SKILL = 2      # tối đa bấy nhiêu Ô dùng chung 1 skill (tự nới ra nếu số skill dùng được quá ít)
    REPEAT_PENALTY = 0.30   # mỗi lần skill đã được xếp cho Ô trước -> điểm x (1 - 0.30 x số lần)
    HERMES_BONUS = 1.15     # Rien: skill chưa tính vào Procuration [Hermes] trong chu kỳ -> điểm x1.15 (để tích đủ 9)

    def _diversity_cap(self, n_slots):
        usable = [sk for sk in self.skills if not self._locked_reason(sk)]
        if not usable:
            return self.MAX_SAME_SKILL
        return max(self.MAX_SAME_SKILL, -(-n_slots // len(usable)))   # ceil: ít skill thì buộc phải lặp

    HERMES_PRIORITY = True   # Rien chưa đủ 9 Hermes: ƯU TIÊN CỨNG skill chưa tính (xếp đủ số skill mới còn thiếu, rồi mới xét Win%)

    def _hermes_unseen(self):
        """Rien người chơi chưa đủ Hermes -> (tên skill ĐÃ tính vào chu kỳ, số Hermes còn thiếu). Khác -> None."""
        try:
            from core import rien_state as rs
            g, p = self.game, self.game.players[self.uid]
            if g._is_player_rien(p):
                s = rs.state(p)
                if s.get("hermes", 0) < rs.HERMES_MAX:
                    return set(s.get("hermes_seen") or []), rs.HERMES_MAX - s.get("hermes", 0)
        except Exception:
            pass
        return None

    def _incoming_on(self, k):
        """Có Ô Quái nào đang nhắm Ô k của bạn bằng đòn tấn công không (dữ liệu slot_overview, không lộ số)."""
        for q in self.ov.get("enemies", []):
            for x in q.get("slots", []):
                if x.get("target_is_me") and x.get("target_slot") == k and x.get("type") not in (None, "evade", "block"):
                    return True
        return False

    def _ego_is_risky(self):
        """E.G.O Corrosion bốc cả ĐỒNG ĐỘI làm mục tiêu -> tự xếp bỏ qua khi còn đồng đội sống (bạn vẫn tự chọn tay được)."""
        g, p = self.game, self.game.players[self.uid]
        try:
            return p.get("sanity", 0) < 0 and any(i != self.uid and q.get("hp", 0) > 0 for i, q in g.players.items())
        except Exception:
            return False

    # ---------- 🎯 Win Rate: xếp THẾ TRẬN (không chỉ chọn skill đẹp nhất cho từng Ô) ----------
    def _best_win(self, k, eid, eslot):
        """Xác suất thắng Clash TỐT NHẤT của Ô k vs Ô Quái đó, thử mọi skill dùng được (kể cả Block). 0 nếu không Clash được."""
        names = [sk.name for sk in self.skills if not self._locked_reason(sk)]
        if "@block" in SPECIAL and not self._special_locked("@block"):
            names.append("@block")
        best = 0.0
        for n in names:
            fc = self._eval(k, n, eid, eslot, self.SCORE_RUNS)
            if not fc.get("ok") or fc.get("one_sided") or fc.get("no_clash"):
                continue
            best = max(best, float(fc.get("p_clash_win", fc.get("p_win", 0.0))))
        return best

    def _aim_kind(self, k, eid, eslot):
        """So TỐC Ô k của bạn với Ô Quái đang nhắm: clash | intercept (chặn hộ) | too_slow (chậm hơn/bằng nên KHÔNG chặn được -> đánh một chiều) | free | auto."""
        g = self.game
        e = g.enemies.get(eid)
        sa = (e or {}).get("slot_actions") or []
        if eslot is None or eslot >= len(sa) or not sa[eslot]:
            return "auto"
        act = sa[eslot]
        try:
            return _slot_planner.classify(k, g._player_slot_speed(g.players[self.uid], k), g._is_off_action(act),
                                          act.get("target_id") == self.uid, act.get("target_slot"),
                                          g._enemy_slot_speed(e, eslot), act.get("target_id") is not None)
        except Exception:
            return "auto"

    def _plan_targets(self):
        """{Ô: (eid, ô_quái, vai_trò)} — Ô bị nhắm Clash trả đòn nhanh nhất; Ô nhanh hơn HẲN chặn hộ các đòn thừa (core/slot_planner.py).
        Dây `!aim` cũ mà Ô chậm hơn/bằng Ô Quái (không chặn được) bị coi là hỏng: Ô đó được xếp lại (chặn đòn chậm hơn mình, hoặc đánh một chiều)."""
        g, uid = self.game, self.uid
        p = g.players[uid]
        aims = p.get("slot_aims") or {}
        self._uncovered, self._stale = [], set()
        try:
            live = {k for k in self.slots if aims.get(k) and g.enemies.get(aims[k][0], {}).get("hp", 0) > 0}
            self._stale = {k for k in live if self._aim_kind(k, *aims[k]) == "too_slow"}
            fixed = live - self._stale
            claimed = {(aims[k][0], aims[k][1]) for k in fixed if aims[k][1] is not None}
            attackers = {k: g._find_attackers(uid, k) for k in self.slots}
            speeds = {k: g._player_slot_speed(p, k) for k in self.slots}
            return _slot_planner.plan_win_targets(self.slots, speeds, attackers, claimed, fixed, self._best_win, report=self._uncovered)
        except Exception:
            logging.exception("AutoPlanView: lập kế hoạch Win Rate lỗi")
            return {}

    def _speed_notice(self):
        """Dòng cảnh báo sau khi xếp: dây bị đổi vì chậm hơn, đòn không ai chặn nổi."""
        g, lines = self.game, []
        for k in sorted(getattr(self, "_stale", ())):
            lines.append(f"↪️ Ô {k + 1}: dây nhắm cũ chậm hơn/bằng Ô Quái (không chặn được) → đã đổi sang đòn chậm hơn mình, hoặc đánh một chiều.")
        for spd, eid, j, why in getattr(self, "_uncovered", ()):
            tail = "không Ô nào nhanh hơn" if why == "no_faster" else "Ô nhanh hơn thắng Clash quá thấp"
            lines.append(f"⚠️ Đòn Q{eid}.Ô{j + 1} (⚡{spd}) vẫn đánh thẳng vào bạn: {tail} để chặn hộ.")
        return "\n".join(lines)

    def _sword_needs_defense(self):
        """Rodion Sword: Defense là cách DUY NHẤT tích Deep Tears (+5, 2 lần/lượt) và Tear-sharpened (+1 cuối lượt) -> đáng để dùng."""
        try:
            g, p = self.game, self.game.players[self.uid]
            if not g._is_player_sword(p):
                return False
            from core import sword_rodion_state as _ss
            s = _ss.state(p)
            return s.get("tear", 0) < 3 or s.get("tears", 0) < 20
        except Exception:
            return False

    SWORD_DEFENSE_FACTOR = 0.95   # Rodion: Defense đầu tiên của lượt gần như ngang skill tấn công (thay vì x0.6)

    def build(self, mode, link=False):
        self.mode, self.plan, used_cd = mode, {}, set()
        self._ecache = {}
        link = link or mode == "win"   # Win Rate chỉ có nghĩa khi có Clash -> ưu tiên Ô Quái đang nhắm mình
        self._stale, self._uncovered = set(), []
        forced = self._plan_targets() if mode == "win" else {}   # Ô cần Clash/chặn hộ (vai trò "clash" | "cover")
        sword_def = mode == "win" and self._sword_needs_defense()
        block_done = False
        block_sk = next((x for x in self._specials() if x.name == "@block"), None)
        used_n = {}                    # tên skill -> số Ô đã xếp skill đó trong bản nháp này
        cap = self._diversity_cap(len(self.slots))
        _h = self._hermes_unseen()
        h_seen, h_need = (_h if _h else (None, 0))
        h_new = 0                      # số skill MỚI (chưa tính Hermes) đã xếp trong bản nháp này
        for k in self.slots:
            tgt = (forced[k][0], forced[k][1]) if k in forced else self._default_target(k, link)
            if tgt is None:
                continue
            cands = [sk for sk in self.skills if not self._locked_reason(sk) and sk.name not in used_cd]
            # 🌟💨 E.G.O / Evade KHÔNG tự xếp — người chơi tự chọn tay ở menu ②. 🛡️ Block chỉ được cân nhắc ở Ô đang phải đỡ/chặn đòn (Win Rate).
            pool = [sk for sk in cands if used_n.get(sk.name, 0) < cap] or cands   # hết skill dưới trần thì đành lặp
            if k in forced and block_sk is not None and not self._special_locked("@block"):
                pool = pool + [block_sk]
            if h_seen is not None and self.HERMES_PRIORITY and h_new < h_need:
                fresh = [sk for sk in pool if sk.name not in h_seen and used_n.get(sk.name, 0) == 0 and sk.name not in SPECIAL]
                if fresh:
                    pool = fresh               # còn thiếu Hermes -> chỉ chọn trong các skill mới, Win% chỉ để chọn con tốt nhất
            best = None
            for sk in pool:
                n = used_n.get(sk.name, 0)
                sc = self._score(self._eval(k, sk.name, *tgt, self.SCORE_RUNS), mode,
                                 self.SWORD_DEFENSE_FACTOR if (sword_def and not block_done and sk.name == "@block") else None)
                if sc[0] < 0:
                    continue
                f = max(0.05, 1.0 - self.REPEAT_PENALTY * n)
                if h_seen is not None and sk.name not in h_seen and n == 0 and sk.name not in SPECIAL:
                    f *= self.HERMES_BONUS
                key = (sc[0] * f, -n, sc[1])
                if best is None or key > best[0]:
                    best = (key, sk)
            if best is None and block_sk is not None and not self._special_locked("@block"):
                best = (None, block_sk)   # mọi skill đang hồi chiêu / bị khoá -> đỡ, không để Ô trống
            if best:
                if h_seen is not None and best[1].name not in h_seen and best[1].name not in SPECIAL and used_n.get(best[1].name, 0) == 0:
                    h_new += 1
                used_n[best[1].name] = used_n.get(best[1].name, 0) + 1
                if best[1].name == "@block":
                    block_done = True
                if (getattr(best[1], "cooldown", 0) or 0) > 0 or best[1].name == "@ego":   # E.G.O có hồi chiêu -> tối đa 1 lần/lượt
                    used_cd.add(best[1].name)
            self.plan[k] = {"skill": best[1].name if best else None, "eid": tgt[0], "eslot": tgt[1],
                            "kind": SPECIAL[best[1].name][0] if best and best[1].name in SPECIAL else "skill"}
        self.sel = self.slots[0] if self.slots else None
        self.notice = self._speed_notice() if mode == "win" else ""

    # ---------- hiển thị ----------
    def embed(self):
        g, p = self.game, self.game.players[self.uid]
        title = {"win": "🎯 Nháp — ưu tiên WIN RATE", "dmg": "💥 Nháp — DỒN SÁT THƯƠNG (all-in)"}.get(self.mode, "🤖 Tự xếp skill")
        lines = []
        for k in self.slots:
            ent = self.plan.get(k)
            if not ent:
                lines.append(f"▫️ **Ô {k + 1}** — không có mục tiêu")
                continue
            e = g.enemies.get(ent["eid"], {})
            to = f"Q{ent['eid']}" + (f".Ô{ent['eslot'] + 1}" if ent["eslot"] is not None else " (tự ghép)")
            if ent["eslot"] is not None:
                try:
                    to += f" ⚡{g._enemy_slot_speed(e, ent['eslot'])}"
                except Exception:
                    pass
                to += {"clash": " · ⚔️ Clash", "intercept": " · 🛡️ Chặn hộ", "too_slow": " · ➡️ chậm hơn ⇒ một chiều",
                       "free": " · ➡️ một chiều"}.get(self._aim_kind(k, ent["eid"], ent["eslot"]), "")
            head = f"{'▶️' if k == self.sel else '▫️'} **Ô {k + 1}** ⚡{g._player_slot_speed(p, k)} → {to} {e.get('name', '')}"
            if not ent["skill"]:
                lines.append(f"{head}\n　⚠️ chưa có skill dùng được — tự gõ `!skill`/`!attack`")
                continue
            fc = self._eval(k, ent["skill"], ent["eid"], ent["eslot"])
            sp = SPECIAL.get(ent["skill"])
            icon, label = (sp[2], sp[1]) if sp else ("🌀", ent["skill"])
            if sp and fc.get("ok") and fc.get("defense_name"):
                label = f"{sp[1]} · {fc['defense_name']}"
            elif sp and fc.get("ok") and sp[0] == "ego":
                label = f"{sp[1]} · {fc.get('my_name', '')}" + (" ☣️ Corrosion" if fc.get("corrosion") else "")
            if not fc.get("ok"):
                stat = "❌ không dự báo được" + (f" ({fc['reason']})" if fc.get("reason") else "")
            elif fc.get("no_clash"):
                stat = "💨 Quái Né — không Clash" + ("" if not sp or sp[0] != "ego" else " (E.G.O vẫn đánh một chiều)")
            elif sp and sp[0] in ("block", "evade"):
                cnt = " · ⚔️ Counter" if fc.get("counter") else " · 💥 không gây ST"
                stat = f"{_win_txt(fc)}{cnt}"
            elif sp and sp[0] == "ego":
                lo, hi = fc["damage_a"]
                hits = fc.get("ego_hits", 1)
                tail = (f" (~{fc['ego_per_target']}×{hits:g} mục tiêu" + (", ngẫu nhiên cả đồng đội" if fc.get("random_targets") else "") + ")") if fc.get("ego_per_target") is not None else ""
                stat = f"{_win_txt(fc)} · 💥 `{lo}-{hi}`{tail}"
            else:
                lo, hi = fc["damage_a"]
                stat = f"{_win_txt(fc)} · 💥 `{lo}-{hi}`"
            lines.append(f"{head}\n　{icon} **{label}** · {stat}")
        desc = "\n".join(lines) or "Không còn Ô trống."
        if self.notice:
            desc += f"\n\n{self.notice}"
        emb = discord.Embed(title=title, description=desc[:4000], color=0x57F287 if self.mode == "win" else 0xED4245)
        emb.set_footer(text="Bản nháp — chưa gán gì. Chọn Ô ▸ đổi skill (kể cả 🌟E.G.O / 🛡️Block / 💨Evade) / đổi dây nối, rồi ✅ Xác nhận. Win% = mô phỏng CẢ Clash (engine thật); ➡️ = một chiều, không có Win%. Tự xếp chỉ chọn skill (tối đa 2 Ô/skill); E.G.O / Block / Evade bạn tự chọn tay.")
        return emb

    def _render(self):
        self.clear_items()
        b = discord.ui.Button(label="Win Rate", emoji="🎯", style=discord.ButtonStyle.success, row=0)
        b.callback = lambda i: self._regen(i, "win")
        self.add_item(b)
        b = discord.ui.Button(label="Damage", emoji="💥", style=discord.ButtonStyle.danger, row=0)
        b.callback = lambda i: self._regen(i, "dmg")
        self.add_item(b)
        b = discord.ui.Button(label="Tự nối", emoji="🔗", style=discord.ButtonStyle.secondary, row=0)
        b.callback = self._link
        self.add_item(b)
        b = discord.ui.Button(label="Xác nhận", emoji="✅", style=discord.ButtonStyle.primary, row=0, disabled=not self.plan)
        b.callback = self._confirm
        self.add_item(b)
        b = discord.ui.Button(label="Huỷ", emoji="✖️", style=discord.ButtonStyle.secondary, row=0)
        b.callback = self._cancel
        self.add_item(b)
        if not self.plan or self.sel is None:
            return
        s = discord.ui.Select(placeholder="① Chọn Ô để chỉnh", row=1, options=[
            discord.SelectOption(label=f"Ô {k + 1}", value=str(k), default=(k == self.sel)) for k in self.slots if k in self.plan][:25])
        s.callback = self._pick_slot
        self.add_item(s)
        ent = self.plan.get(self.sel)
        if not ent:
            return
        opts = []
        for sk in self.skills[:22] + self._specials():   # chừa 3 chỗ cho E.G.O / Block / Evade (menu tối đa 25)
            why = self._locked_reason(sk)
            if sk.name in SPECIAL:
                _k, _lab, _emo = SPECIAL[sk.name]
                opts.append(discord.SelectOption(
                    label=(("🔒 " if why else f"{_emo} ") + _lab)[:100], value=sk.name,
                    description=(f"🔒 {why}" if why else {"ego": "Tuyệt Kỹ E.G.O (tốn SP, có hồi chiêu)", "block": "Phòng thủ Guard/Counter", "evade": "Né — Clash bằng Evade"}[_k])[:100],
                    default=(sk.name == ent["skill"])))
                continue
            opts.append(discord.SelectOption(
                label=(("🔒 " if why else "") + sk.name)[:100], value=sk.name[:100],
                description=(f"🔒 {why}" if why else f"{sk.dice} xu · {sk.dmg_min}-{sk.dmg_max}")[:100],
                default=(sk.name == ent["skill"])))
        if opts:
            s = discord.ui.Select(placeholder="② Đổi skill của Ô này", row=2, options=opts)
            s.callback = self._pick_skill
            self.add_item(s)
        topts = []
        for eid, e in sorted(self.game.enemies.items()):
            if e.get("hp", 0) <= 0:
                continue
            n = len(e.get("slot_actions") or [])
            for j in [None] + list(range(n)):
                val = f"{eid}:{'a' if j is None else j}"
                lab = f"Q{eid} {e.get('name', '')}" + (" — tự ghép" if j is None else f" · Ô{j + 1}")
                topts.append(discord.SelectOption(label=lab[:100], value=val, default=(eid == ent["eid"] and j == ent["eslot"])))
        if topts:
            s = discord.ui.Select(placeholder="③ Đổi dây nối tới Quái / Ô Quái", row=3, options=topts[:25])
            s.callback = self._pick_target
            self.add_item(s)

    def payload(self):
        """(embed, [File]) — kèm ẢNH nối dây theo bản nháp hiện tại nếu có Pillow."""
        emb, files = self.embed(), []
        for k, ent in self.plan.items():   # E.G.O nhiều mục tiêu (Atk Weight): sơ đồ vẽ thêm dây vàng tới mục tiêu phụ
            ent.pop("extra", None)
            if ent.get("kind") == "ego":
                try:
                    ent["extra"] = list((self._eval(k, ent["skill"], ent["eid"], ent["eslot"]).get("ego_targets") or [])[1:])
                except Exception:
                    pass
        try:
            png = _aimd.render_png(self.ov, self.plan or None, "Ban nhap - noi day") if _aimd else None
        except Exception:
            logging.exception("AutoPlanView: vẽ ảnh nối dây lỗi")
            png = None
        if png:
            files = [discord.File(io.BytesIO(png), filename="plan.png")]
            emb.set_image(url="attachment://plan.png")
        return emb, files

    async def _show(self, interaction):
        self._render()
        emb, files = self.payload()
        await interaction.response.edit_message(embed=emb, view=self, attachments=files)

    async def _link(self, interaction):
        self.build(self.mode or "win", link=True)
        self.notice = "🔗 Đã tự nối dây: Ô trống nhắm trả Ô Quái đang nhắm mình (Ô bạn đã `!aim` thì giữ nguyên)."
        await self._show(interaction)

    async def interaction_check(self, interaction):
        if interaction.user.id != multi_id.owner_of_uid(self.uid):
            await interaction.response.send_message("❌ Bảng này không dành cho bạn!", ephemeral=True)
            return False
        return True

    # ---------- callbacks ----------
    async def _regen(self, interaction, mode):
        self.build(mode)
        await self._show(interaction)

    async def _pick_slot(self, interaction):
        self.sel = int(interaction.data["values"][0])
        await self._show(interaction)

    async def _pick_skill(self, interaction):
        name = interaction.data["values"][0]
        if name in SPECIAL:
            why = self._special_locked(name)
            if why:
                self.notice = f"🔒 **{SPECIAL[name][1]}** chưa dùng được: {why}."
            else:
                self.notice = "⚠️ E.G.O Corrosion có thể đánh trúng ĐỒNG ĐỘI!" if (name == "@ego" and self._ego_is_risky()) else ""
                self.plan[self.sel]["skill"] = name
                self.plan[self.sel]["kind"] = SPECIAL[name][0]
            return await self._show(interaction)
        sk = next((x for x in self.skills if x.name[:100] == name), None)
        why = self._locked_reason(sk) if sk else None
        if why:
            self.notice = f"🔒 **{sk.name}** chưa dùng được: {why}."
        else:
            self.notice = ""
            self.plan[self.sel]["skill"] = sk.name if sk else name
            self.plan[self.sel]["kind"] = "skill"
        await self._show(interaction)

    async def _pick_target(self, interaction):
        eid, j = interaction.data["values"][0].split(":")
        self.plan[self.sel]["eid"], self.plan[self.sel]["eslot"] = int(eid), (None if j == "a" else int(j))
        await self._show(interaction)

    def _confirm_special(self, kind, ent):
        """Gán thật E.G.O / Block / Evade. Trả {"ok": bool, "why": str}. Không tiêu Ô ở đây (nơi gọi gọi use_slot khi ok)."""
        g, uid = self.game, self.uid
        why = self._special_locked({"ego": "@ego", "block": "@block", "evade": "@evade"}[kind])
        if why:
            return {"ok": False, "why": why}
        if kind == "block":
            if g.roll_block(uid) == -1:
                return {"ok": False, "why": "không Block được"}
            g.players[uid]["def_target"] = ent["eid"]
        elif kind == "evade":
            g.set_evade(uid)
            if (g.players[uid].get("action") or {}).get("type") != "evade":
                return {"ok": False, "why": "không Evade được"}
            g.players[uid]["def_target"] = ent["eid"]
        else:
            g.set_slot_aim(uid, ent["eid"], ent["eslot"], my_slot=self._cur_slot(ent))
            res = g.roll_ego(uid, ent["eid"])
            if not res.get("ok"):
                return {"ok": False, "why": {"cooldown": "đang hồi chiêu", "corroded": "đã Ăn Mòn vĩnh viễn", "no_target": "không còn mục tiêu"}.get(res.get("reason"), "không dùng được")}
        return {"ok": True}

    def _cur_slot(self, ent):
        for k, v in self.plan.items():
            if v is ent:
                return k
        return None

    async def _cancel(self, interaction):
        self.stop()
        await interaction.response.edit_message(content="✖️ Đã huỷ bản nháp — chưa gán gì.", embed=None, view=None)

    def apply(self) -> list:
        """Gán bản nháp của uid này vào trận. Trả các dòng kết quả (không đụng Discord)."""
        g, uid = self.game, self.uid
        p = g.players[uid]
        p["last_active"] = time.time()
        reasons = {"not_found": "không tìm thấy skill", "panic": "đang Hoảng Loạn", "cooldown": "đang hồi chiêu",
                   "not_enough_dice": "không đủ Dice", "needs_follow_up": "cần [Follow-Up]", "invalid_target": "mục tiêu đã chết",
                   "ryoshu_locked": "skill bị khoá", "rien_needs_hermes": "cần đủ 9 Hermes", "rodion_locked": "skill bị khoá",
                   "garion_locked": "bị LOCK (Garion khóa cứng Skill/E.G.O)",
                   "ryoshu_needs_severance": "cần String Severance"}
        out = []
        for k in self.slots:
            if g.slots_remaining(uid) <= 0 or k != g.slots_used.get(uid, 0):
                break
            ent = self.plan.get(k)
            if not ent or not ent["skill"]:
                out.append(f"⏭️ Ô {k + 1}: chưa có skill — dừng, bạn tự gõ `!skill`/`!attack`.")
                break
            sp = SPECIAL.get(ent["skill"])
            if sp:   # 🌟🛡️💨 E.G.O / Block / Evade: gọi đúng hàm của /ego /block /evade
                res = self._confirm_special(sp[0], ent)
                if not res.get("ok"):
                    out.append(f"❌ Ô {k + 1}: **{sp[1]}** — {res.get('why', 'không dùng được')}. Dừng ở đây — bạn tự xếp tiếp.")
                    break
                g.use_slot(uid)
                out.append(f"✅ Ô {k + 1}: {sp[2]} **{sp[1]}** → Q{ent['eid']}" + (f".Ô{ent['eslot'] + 1}" if ent["eslot"] is not None else ""))
                continue
            g.set_slot_aim(uid, ent["eid"], ent["eslot"], my_slot=k)
            res = g.roll_skill(uid, ent["skill"], ent["eid"])
            note = ""
            if not res.get("ok"):   # skill bị từ chối -> tự thử skill khác theo thứ tự tốt nhất, không thì dừng
                why = reasons.get(res.get("reason"), res.get("reason"))
                alts = []
                for sk in self.skills:
                    if sk.name == ent["skill"] or self._locked_reason(sk):
                        continue
                    alts.append((self._score(self._eval(k, sk.name, ent["eid"], ent["eslot"]), self.mode or "win"), sk.name))
                for sc, nm in sorted(alts, reverse=True):
                    if sc[0] < 0:
                        continue
                    res = g.roll_skill(uid, nm, ent["eid"])
                    if res.get("ok"):
                        note = f" (⚠️ **{ent['skill']}** bị từ chối: {why} → đổi sang skill khác)"
                        ent["skill"] = nm
                        break
                if not res.get("ok"):
                    out.append(f"❌ Ô {k + 1}: **{ent['skill']}** — {why}. Không có skill nào thay được, dừng ở đây — bạn tự xếp tiếp.")
                    break
            g.use_slot(uid)
            out.append(f"✅ Ô {k + 1}: **{res.get('display_skill_name', ent['skill'])}** → Q{ent['eid']}" + (f".Ô{ent['eslot'] + 1}" if ent["eslot"] is not None else "") + note)
        return out

    async def _confirm(self, interaction):
        g, uid = self.game, self.uid
        p = g.players.get(uid)
        if p is None:
            return await interaction.response.edit_message(content="❌ Bạn không còn trong trận.", embed=None, view=None)
        if p.get("is_afk") or g.is_tank_locked(uid):
            self.notice = "❌ Bạn đang AFK hoặc bị khoá Phòng Thủ — không gán skill được."
            return await self._show(interaction)
        out = self.apply()
        self.stop()
        await interaction.response.edit_message(content="🤖 **Kết quả gán:**\n" + "\n".join(out), embed=None, view=None)
        ctx = (getattr(self.cog, "_slot_ctx", {}) or {}).get(uid)
        if ctx is not None:
            try:
                mode, key, game = self.cog.find_battle(ctx.channel.id, uid)
                if game is g:
                    await self.cog._check_and_auto_result(ctx, ctx.author, mode, key, g)
            except Exception:
                logging.exception("AutoPlanView: auto result lỗi")


class TeamPlanView(discord.ui.View):
    """👥 Dungeon nhiều ID: MỘT bảng nháp Win Rate / Damage cho Ô của CẢ đội.
    Mỗi ID dùng lại AutoPlanView (skill, khoá, dự báo); bảng này chia Ô Quái chung: ai Clash, ai chặn hộ."""

    def __init__(self, cog, game):
        super().__init__(timeout=600)
        self.cog, self.game = cog, game
        self.stamp = (game.turn, game.floor)
        self.mode, self.notice = "win", ""
        self.units, self.order, self.rows = {}, {}, []
        for n, (uid, p) in enumerate(game.players.items(), 1):
            self.order[uid] = n
            if not multi_id.needs_input(game, uid):
                continue
            view = AutoPlanView(cog, game, uid)
            view._show = self._show   # menu đổi skill / đổi dây của từng ID vẽ lại bảng chung
            self.units[uid] = view
            self.rows += [(uid, k) for k in view.slots]
        self.sel = self.rows[0] if self.rows else None

    # ---------- xếp ----------
    def build(self, mode):
        self.mode, self.notice = mode, ""
        forced = {uid: {} for uid in self.units}
        if mode == "win":
            g, speeds, attackers, fixed, claimed, stale, report = self.game, {}, {}, set(), set(), [], []
            for i, (uid, k) in enumerate(self.rows):
                p = g.players[uid]
                speeds[i] = g._player_slot_speed(p, k)
                attackers[i] = g._find_attackers(uid, k)
                aim = (p.get("slot_aims") or {}).get(k)
                if aim and g.enemies.get(aim[0], {}).get("hp", 0) > 0:
                    if self.units[uid]._aim_kind(k, *aim) == "too_slow":
                        stale.append((uid, k))
                    else:
                        fixed.add(i)
                        if aim[1] is not None:
                            claimed.add((aim[0], aim[1]))

            def best_win(i, eid, eslot):
                uid, k = self.rows[i]
                return self.units[uid]._best_win(k, eid, eslot)

            plan = _slot_planner.plan_win_targets(range(len(self.rows)), speeds, attackers, claimed, fixed, best_win, report=report)
            for i, target in plan.items():
                uid, k = self.rows[i]
                forced[uid][k] = target
            warn = [f"⚠️ Đòn Q{eid}.Ô{j + 1} (⚡{spd}) không Ô nào đỡ hộ được." for spd, eid, j, _ in report]
            warn += [f"↪️ {self._name(uid)} Ô {k + 1}: dây nhắm cũ quá chậm, đã đổi mục tiêu." for uid, k in stale]
            self.notice = "\n".join(warn[:6])
        for uid, view in self.units.items():
            view._plan_targets = lambda v=view, f=forced[uid]: (setattr(v, "_uncovered", []), setattr(v, "_stale", set()), f)[2]
            view.build(mode)

    def _name(self, uid):
        return self.game.players[uid]["name"]

    # ---------- hiển thị ----------
    def embed(self):
        g, lines, shown = self.game, [], None
        for uid, k in self.rows:
            view = self.units[uid]
            ent = view.plan.get(k)
            if uid != shown:
                shown = uid
                lines.append(f"**{self._name(uid)}**")
            mark = "▶️" if (uid, k) == self.sel else "▫️"
            head = f"{mark} Ô {k + 1} ⚡{g._player_slot_speed(g.players[uid], k)}"
            if not ent or not ent["skill"]:
                lines.append(f"{head} — chưa có skill/mục tiêu")
                continue
            tgt = f"Q{ent['eid']}" + (f".Ô{ent['eslot'] + 1}" if ent["eslot"] is not None else "")
            fc = view._eval(k, ent["skill"], ent["eid"], ent["eslot"])
            sp = SPECIAL.get(ent["skill"])
            kind = view._aim_kind(k, ent["eid"], ent["eslot"]) if ent["eslot"] is not None else "auto"
            icon = {"clash": "⚔️", "intercept": "🛡️"}.get(kind, "➡️")
            stat = ""
            if fc.get("ok") and not fc.get("no_clash"):
                if kind in ("clash", "intercept") and not fc.get("one_sided"):
                    stat = f" · 🎯{float(fc.get('p_clash_win', fc.get('p_win', 0))):.0%}"
                lo, hi = fc.get("damage_a", (0, 0))
                if not sp or sp[0] == "ego":
                    stat += f" · 💥{lo}-{hi}"
            lines.append(f"{head} {icon} {tgt} · {sp[1] if sp else ent['skill']}{stat}")
        desc = "\n".join(lines) or "Không còn Ô trống."
        done = [self._name(u) for u, p in g.players.items() if p["hp"] > 0 and u not in self.units]
        if done:
            desc += f"\n\n✅ Đã gán xong: {', '.join(done)}"
        if self.notice:
            desc += f"\n\n{self.notice}"
        title = "🎯 Nháp cả đội — WIN RATE" if self.mode == "win" else "💥 Nháp cả đội — DAMAGE"
        emb = discord.Embed(title=f"{title} · {len(self.units)} ID · {len(self.rows)} Ô", description=desc[:4000],
                            color=0x57F287 if self.mode == "win" else 0xED4245)
        emb.set_footer(text="Chưa gán gì. Chọn Ô ▸ đổi skill / đổi mục tiêu ▸ Xác nhận cả đội. ⚔️ Clash · 🛡️ Chặn hộ · ➡️ một chiều.")
        return emb

    def _overview(self):
        """Ghép slot_overview của mọi ID thành 1 sơ đồ: Ô bạn đánh số chung 0..n-1."""
        g, index = self.game, {row: i for i, row in enumerate(self.rows)}
        mine, enemies = [], []
        for uid, view in self.units.items():
            enemies = enemies or view.ov.get("enemies", [])
        for i, (uid, k) in enumerate(self.rows):
            mine.append({"slot": i, "speed": g._player_slot_speed(g.players[uid], k),
                         "label": f"#{self.order[uid]} {self._name(uid).split('·', 1)[-1][:17]} S{k + 1}"})
        out = []
        for q in enemies:
            acts = g.enemies.get(q["id"], {}).get("slot_actions") or []
            slots = []
            for x in q["slots"]:
                a = (acts[x["slot"]] if x["slot"] < len(acts) else None) or {}
                tid, ts = a.get("target_id"), a.get("target_slot")
                i = index.get((tid, ts))
                slots.append({**x, "target_is_me": i is not None, "target_slot": i if i is not None else ts,
                              "target_name": f"#{self.order[tid]}" if tid in self.order else None,
                              "label": (f"#{self.order[tid]} S{(ts or 0) + 1}" if tid in self.order else None)})
            out.append({**q, "slots": slots})
        return {"mine": mine, "enemies": out}

    def payload(self):
        emb, files = self.embed(), []
        plan = {}
        for i, (uid, k) in enumerate(self.rows):
            ent = self.units[uid].plan.get(k)
            if ent:
                plan[i] = {key: v for key, v in ent.items() if key != "extra"}
        try:
            png = _aimd.render_png(self._overview(), plan, "Ban nhap ca doi") if _aimd else None
        except Exception:
            logging.exception("TeamPlanView: vẽ sơ đồ lỗi")
            png = None
        if png:
            files = [discord.File(io.BytesIO(png), filename="team_plan.png")]
            emb.set_image(url="attachment://team_plan.png")
        return emb, files

    def _render(self):
        self.clear_items()
        for label, emoji, style, cb in (
                ("Win Rate", "🎯", discord.ButtonStyle.success, lambda i: self._regen(i, "win")),
                ("Damage", "💥", discord.ButtonStyle.danger, lambda i: self._regen(i, "dmg")),
                ("Xác nhận cả đội", "✅", discord.ButtonStyle.primary, self._confirm),
                ("Huỷ", "✖️", discord.ButtonStyle.secondary, self._cancel)):
            button = discord.ui.Button(label=label, emoji=emoji, style=style, row=0)
            button.callback = cb
            self.add_item(button)
        if self.sel is None:
            return
        pick = discord.ui.Select(placeholder="① Chọn Ô để chỉnh", row=1, options=[
            discord.SelectOption(label=f"{self._name(uid)} · Ô {k + 1}"[:100], value=str(i), default=(uid, k) == self.sel)
            for i, (uid, k) in enumerate(self.rows)][:25])
        pick.callback = self._pick_row
        self.add_item(pick)
        uid, k = self.sel
        view = self.units[uid]
        view.sel = k
        view._render()
        for item in [x for x in view.children if isinstance(x, discord.ui.Select) and x.row in (2, 3)]:
            view.remove_item(item)
            self.add_item(item)

    async def _show(self, interaction):
        if not interaction.response.is_done():
            await interaction.response.defer()
        self._render()
        emb, files = self.payload()
        await interaction.edit_original_response(embed=emb, view=self, attachments=files)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.game.multi_owner:
            await interaction.response.send_message("❌ Bảng này không dành cho bạn!", ephemeral=True)
            return False
        if (self.game.turn, self.game.floor) != self.stamp:
            await interaction.response.send_message("⌛ Bảng nháp của turn cũ. Gõ `!slots` để mở bảng mới.", ephemeral=True)
            return False
        return True

    async def _regen(self, interaction, mode):
        await interaction.response.defer()
        self.build(mode)
        await self._show(interaction)

    async def _pick_row(self, interaction):
        self.sel = self.rows[int(interaction.data["values"][0])]
        await self._show(interaction)

    async def _cancel(self, interaction):
        self.stop()
        await interaction.response.edit_message(content="✖️ Đã huỷ bản nháp — chưa gán gì.", embed=None, view=None, attachments=[])

    async def _confirm(self, interaction):
        g = self.game
        await interaction.response.defer()
        self.stop()
        out = []
        for uid, view in self.units.items():
            p = g.players[uid]
            if p.get("is_afk") or g.is_tank_locked(uid) or not multi_id.needs_input(g, uid):
                out.append(f"⏭️ {self._name(uid)}: không gán được lúc này.")
                continue
            out.append(f"**{self._name(uid)}**")
            out += view.apply()
        await interaction.edit_original_response(content=("🤖 **Kết quả gán:**\n" + "\n".join(out))[:2000],
                                                 embed=None, view=None, attachments=[])
        contexts = getattr(self.cog, "_slot_ctx", {}) or {}
        # chỉ lấy ctx của bài Điều khiển HIỆN TẠI (ctx lưu từ Tầng trước trỏ vào bài cũ)
        ctx = next((c for u, c in contexts.items()
                    if u in g.players and self.cog.bot.active_dungeons.get(c.channel.id) is g), None)
        if ctx is not None:
            try:
                mode, key, game = self.cog.find_battle(ctx.channel.id, ctx.author.id)
                if game is g:
                    await self.cog._check_and_auto_result(ctx, ctx.author, mode, key, g)
            except Exception:
                logging.exception("TeamPlanView: auto result lỗi")


async def _open_team_plan(interaction, cog, game, mode):
    if interaction.user.id != game.multi_owner:
        return await interaction.response.send_message("❌ Nút này không dành cho bạn!", ephemeral=True)
    if getattr(game, "shop", None) or getattr(game, "interlude", False):
        return await interaction.response.send_message("🛒 Đội đang ở giữa 2 Tầng.", ephemeral=True)
    await interaction.response.defer(ephemeral=True, thinking=True)   # mô phỏng cả đội có thể quá 3 giây
    try:
        view = TeamPlanView(cog, game)
        if not view.rows:
            return await interaction.followup.send("✅ Cả đội đã gán hết Ô.", ephemeral=True)
        view.build(mode)
        view._render()
        emb, files = view.payload()
    except Exception as exc:
        logging.exception("TeamPlanView lỗi")
        return await interaction.followup.send(f"❌ Không xếp được lúc này: `{exc}`", ephemeral=True)
    await interaction.followup.send(embed=emb, view=view, files=files, ephemeral=True)


async def _open_autoplan(interaction: discord.Interaction, cog, game, uid, mode):
    if multi_id.is_multi(game):
        return await _open_team_plan(interaction, cog, game, mode)
    if interaction.user.id != multi_id.owner_of_uid(uid):
        return await interaction.response.send_message("❌ Nút này không dành cho bạn!", ephemeral=True)
    if uid not in getattr(game, "players", {}):
        return await interaction.response.send_message("❌ Trận đấu đã kết thúc hoặc bạn không còn trong trận!", ephemeral=True)
    if getattr(game, "shop", None) or getattr(game, "interlude", False):
        return await interaction.response.send_message("🛒 Đội đang ở giữa 2 Tầng.", ephemeral=True)
    if game.slots_remaining(uid) <= 0:
        return await interaction.response.send_message("✅ Bạn đã gán hết Ô của turn này rồi.", ephemeral=True)
    try:
        view = AutoPlanView(cog, game, uid)
        view.build(mode)
        view._render()
    except Exception as exc:
        return await interaction.response.send_message(f"❌ Không xếp được lúc này: `{exc}`", ephemeral=True)
    emb, files = view.payload()
    await interaction.response.send_message(embed=emb, view=view, files=files, ephemeral=True)


class RejoinView(discord.ui.View):
    def __init__(self, bot, battle_key, user_id, mode):
        # Đã xóa timeout để nút tồn tại vĩnh viễn
        super().__init__(timeout=None)
        self.bot = bot
        self.battle_key = battle_key
        self.user_id = user_id
        self.mode = mode

    @discord.ui.button(label="Quay lại trận đấu", style=discord.ButtonStyle.success)
    async def rejoin(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("❌ Nút này không dành cho bạn!", ephemeral=True)

        if self.mode == "pvp":
            game = self.bot.active_battles.get(self.battle_key)
        else:
            game = getattr(self.bot, "active_dungeons", {}).get(self.battle_key)

        if not game or self.user_id not in game.players:
            return await interaction.response.send_message("❌ Trận đấu đã kết thúc hoặc bạn không còn trong trận!", ephemeral=True)

        player = game.players[self.user_id]
        player["is_afk"] = False
        player["last_active"] = time.time()
        
        self.clear_items()
        await interaction.response.edit_message(content=f"✅ **{player['name']}** đã trở lại trận đấu!", view=self)
        self.stop()

class SlotTarget(int):
    """Số Quái kèm Ô muốn nhắm (gõ `2.3` = Quái 2, Ô 3). Là int nên mọi chỗ dùng số Quái cũ vẫn chạy; `.slot` = Ô 0-based."""
    slot: int | None = None

    def __new__(cls, eid: int, slot: int | None = None):
        o = int.__new__(cls, eid)
        o.slot = slot
        return o


class TargetOrOpponent(commands.Converter):
    async def convert(self, ctx: commands.Context, argument: str):
        # Chặn ping @everyone và @here
        if argument.lower() in ["@everyone", "@here", "everyone", "here"]:
            raise commands.BadArgument("❌ Cấm lôi @everyone hay @here vào trận nhé!")
            
        if re.fullmatch(r"\d+[.:/]\d+", argument.strip()):
            _eid, _slot = _slot_phase.parse_enemy_slot(argument)
            return SlotTarget(_eid, _slot)
        # Cho phép đối số thời hạn tù RP ở cuối lệnh (vd: !skill 1 @Baral 30s, !attack @Baral 15m)
        if re.fullmatch(r"\d+(s|sec|giay|m|p|min|phut|h|g|hr|gio|d|day|ngay)", argument.strip().lower()):
            return None
        try:
            return int(argument)
        except ValueError:
            pass
        try:
            return await commands.MemberConverter().convert(ctx, argument)
        except commands.BadArgument:
            raise commands.BadArgument(
                f"`{argument}` không hợp lệ — phải là số thứ tự Quái (VD: 2) hoặc @mention 1 thành viên."
            )

def _split_target_opponent(*values, default_target: int | None = None):
    target = default_target
    opponent = None
    for val in values:
        if isinstance(val, discord.Member):
            opponent = val
        elif isinstance(val, int):
            target = val
    return target, opponent


def _resolve_pending_target(game, uid: int, target: int | None) -> int:
    """Nếu người chơi KHÔNG tự gõ số Quái kèm lệnh (`target` là None — bỏ trống tham
    số, KHÔNG phải gõ tường minh số 1) — ưu tiên lấy mục tiêu họ vừa BẤM chọn qua
    BossPartTargetView (nút bấm CHỈ hiện khi có Boss mang Phần Thân, xem
    cogs/dungeon.py::BossPartTargetView / core/boss_parts.py), miễn là mục tiêu đó VẪN
    CÒN SỐNG. Chưa từng bấm gì, hoặc mục tiêu đã bấm từ trước giờ đã chết -> rơi về mặc
    định Quái 1 (hành vi CŨ, không đổi gì với người không dùng nút bấm). Gõ số Quái
    tường minh trong lệnh LUÔN được ưu tiên tuyệt đối so với nút đã bấm trước đó — nút
    bấm chỉ đóng vai trò 'điền hộ' khi bỏ trống, không ép ai phải dùng nó."""
    if target is not None:
        _sl = getattr(target, "slot", None)
        if _sl is not None and hasattr(game, "set_slot_aim"):
            game.set_slot_aim(uid, int(target), _sl)  # Ô kế tiếp của bạn nhắm Ô _sl của Quái
        return target
    if hasattr(game, "next_slot_aim"):  # đã !aim trước cho Ô kế tiếp -> điền hộ số Quái
        _aim = game.next_slot_aim(uid)
        if _aim:
            return _aim[0]
    pending = game.players.get(uid, {}).get("pending_target")
    if pending is not None:
        entry = game.enemies.get(pending)
        if entry and entry.get("hp", 0) > 0:
            return pending
    return 1


def _resolve_pending_target_part(game, uid: int, target_part: int | None) -> int | None:
    """MIRROR _resolve_pending_target() ở trên, nhưng dành cho Phần Thân của ĐỐI THỦ
    trong World Corrosion Battle (core/battle.py, mode=="pvp") — TÁI DÙNG chính tham số
    `target` (int) mà lệnh /attack, /skill, /clash, /focus, /ego vốn dùng để chọn số
    Quái ở Dungeon: ở PvP, con số đó KHÔNG có ý nghĩa gì (chỉ có đúng 1 đối thủ, không
    cần chọn số Quái) nên được tái dùng luôn làm số thứ tự Phần Thân muốn nhắm — không
    cần thêm tham số lệnh mới, giữ đúng cảm giác 'gõ số' quen thuộc từ Dungeon.

    KHÁC _resolve_pending_target(): KHÔNG có mặc định "1" — bỏ trống HOÀN TOÀN (không gõ
    số, chưa từng bấm WorldPartTargetView, hoặc Phần Thân đã bấm/gõ giờ đã bị hạ) ->
    trả về None, tức nhắm THẲNG THÂN CHÍNH đối thủ (đúng quy tắc 7,
    core/corrosion_body_parts.py) — KHÁC Dungeon (luôn có ít nhất 1 Quái để mặc định)."""
    if target_part is not None:
        return target_part
    return game.players.get(uid, {}).get("pending_target_part")


class WorldPartTargetView(discord.ui.View):
    """MIRROR cogs/dungeon.py::BossPartTargetView, nhưng cho Phần Thân của THỰC THỂ ĂN
    MÒN trong World Corrosion Battle (core/battle.py, xem core/corrosion_body_parts.py)
    thay vì Boss AI trong Dungeon. Chỉ hiện khi ĐÚNG 1 trong 2 người có Phần Thân còn
    sống (build_world_part_target_view() bên dưới tự kiểm tra, trả None nếu không cần).

    Bấm 1 nút CHỈ LƯU LẠI lựa chọn (game.players[uid]["pending_target_part"]) — KHÔNG tự
    ra đòn thay người chơi, y hệt BossPartTargetView. Người chơi vẫn gõ lệnh
    `/attack`, `/skill`, `/focus`, `/clash`, `/ego` như thường; gõ KÈM số ở tham số
    target/số Quái vẫn ưu tiên tuyệt đối (xem _resolve_pending_target_part()) — bỏ
    trống thì bot tự lấy đúng Phần Thân vừa bấm ở đây. KHÔNG bấm gì/mục tiêu vừa bấm đã
    bị hạ -> tự nhắm thẳng thân chính đối thủ (quy tắc 7, core/corrosion_body_parts.py).

    KHÔNG giới hạn riêng người bấm (giống BossPartTargetView) — cả 2 người chơi cùng
    thấy 1 View chung, ai bấm cũng chỉ đổi pending_target_part CỦA CHÍNH họ (tức mục
    tiêu mà CHÍNH họ, uid bấm nút, muốn nhắm vào Phần Thân của ĐỐI PHƯƠNG)."""

    MAX_BUTTONS = 25

    def __init__(self, game, timeout: int = 900):
        super().__init__(timeout=timeout)
        self.game = game
        self._build_buttons()

    def _build_buttons(self):
        self.clear_items()
        count = 0
        # Gộp nút của CẢ 2 bên (nếu cả 2 đều đang Ăn Mòn và đều có Phần Thân) — mỗi nút
        # tự biết thuộc về "Phần Thân của uid nào" để chỉ áp dụng pending_target_part
        # cho ĐÚNG người bấm khi họ đang đánh ĐÚNG người sở hữu Phần Thân đó.
        for owner_uid, owner in self.game.players.items():
            parts = owner.get("body_parts") or {}
            for pid, part in parts.items():
                if part.get("hp", 0) <= 0:
                    continue
                if count >= self.MAX_BUTTONS:
                    break
                label = f"{pid} · {owner['name']} — {part['name']}"
                if len(label) > 80:
                    label = label[:77] + "..."
                button = discord.ui.Button(label=label, style=discord.ButtonStyle.primary, row=min(count // 5, 4))
                button.callback = self._make_callback(owner_uid, pid)
                self.add_item(button)
                count += 1

    def _make_callback(self, owner_uid: int, part_id: int):
        async def callback(interaction: discord.Interaction):
            uid = interaction.user.id
            attacker = self.game.players.get(uid)
            if attacker is None:
                return await interaction.response.send_message(
                    "❌ Bạn không ở trong trận này!", ephemeral=True
                )
            owner = self.game.players.get(owner_uid)
            if owner is None or not corrosion_body_parts.part_alive(owner, part_id):
                return await interaction.response.send_message(
                    "❌ Phần Thân này đã bị hạ hoặc không còn tồn tại!", ephemeral=True
                )
            attacker["pending_target_part"] = part_id
            part_name = owner["body_parts"][part_id]["name"]
            await interaction.response.send_message(
                f"🎯 Đã chọn **{part_name}** của **{owner['name']}** (Phần Thân {part_id}) làm mục tiêu — "
                f"gõ `/attack`, `/skill`, `/focus`, `/clash` hoặc `/ego` mà **KHÔNG kèm số** để tự "
                f"nhắm vào đây (gõ kèm số vẫn ưu tiên hơn lựa chọn này).",
                ephemeral=True,
            )
        return callback

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


def build_world_part_target_view(game) -> "WorldPartTargetView | None":
    """Trả về 1 WorldPartTargetView MỚI nếu ÍT NHẤT 1 người trong `game.players` (World
    Corrosion Battle) đang có Phần Thân còn sống, None nếu không — nơi gọi chỉ cần gắn
    thẳng vào `view=` của embed trạng thái/kết quả, không cần tự kiểm tra điều kiện."""
    if getattr(game, "world_corrosion_mode", False) is False:
        return None
    if any(corrosion_body_parts.has_parts(p) for p in game.players.values()):
        return WorldPartTargetView(game)
    return None


def _target_part_label(game, author_id: int, target_part: int | None) -> str:
    """Chuỗi ghi chú ngắn ' (nhắm 🦾 <tên Phần Thân>)' để chèn vào phản hồi ephemeral của
    /attack, /skill, /focus, /clash, /ego khi `target_part` (đã qua
    _resolve_pending_target_part()) trỏ ĐÚNG 1 Phần Thân còn sống trên đối thủ của
    `author_id` trong 1 World Corrosion Battle (core/battle.py, mode=="pvp") — rỗng nếu
    không nhắm gì cụ thể (mặc định thân chính, quy tắc 7 core/corrosion_body_parts.py)."""
    opponent_id = None
    try:
        opponent_id = game.opponent_id(author_id)
    except (KeyError, AttributeError):
        return ""
    opponent = game.players.get(opponent_id)
    if opponent is None:
        return ""
    resolved = corrosion_body_parts.resolve_target_part(opponent, target_part)
    if resolved is None:
        return ""
    part_name = opponent["body_parts"][resolved]["name"]
    return f" (nhắm 🦾 **{part_name}** của {opponent['name']})"


def _build_bygone_phase_embed(entity: dict, is_player: bool = True) -> discord.Embed:
    """Embed trạng thái Phase mới của The Black Silence khi VỪA bước qua 1 Phase
    "Image of the Bygone(s)" (Pulsation/Aspiration/Fervent Beats/Learn) — xem
    data/black_silence_bygone_phases.py. Tách riêng khỏi _build_phase_transition_embed()
    (dùng cho Rien) vì entity["identity"] (Identity của chính "the black silence") KHÔNG
    hề mang stat/skill của các Phase này — toàn bộ nội dung Phase (tên, ảnh, danh sách
    Skill Chí Tử đã mở khoá, ghi chú cơ chế) đều lấy từ PHASES[bygone_phase] +
    get_unlocked_skills(), KHÔNG lấy từ char.skills/char.atk/... như Rien."""
    bygone_phase = entity["bygone_phase"]
    phase_data = PHASES[bygone_phase]

    skills_display = "\n".join(
        f"**{s['name']}**: {s['dice']} Dice, {s['dmg_min']}-{s['dmg_max']} DMG, {s['cooldown']} CD"
        + (" ☠️ *Chí Tử*" if s.get("execute") else " 🎓 *Learn (đọ Clash)*" if s.get("copy_clash") else "")
        for s in get_unlocked_skills(bygone_phase)
    ) or "_Chưa có Skill nào._"

    label_prefix = "👤 [Người Chơi]" if is_player else "👹 [Quái]"
    embed = discord.Embed(
        title=f"🌌 {label_prefix} {entity['name']} — {phase_data['display_name']}",
        description=phase_data["note"],
        color=0x1B1B1B,
    )
    embed.add_field(name="Máu (HP)", value=f"{entity['hp']}/{entity['max_hp']}", inline=True)
    add_field_chunked(embed, "Skill Đã Mở Khoá", skills_display)
    embed.set_image(url=phase_data["image_url"])
    return embed


def _build_flashback_distorted_embed(entity: dict, is_player: bool = True) -> discord.Embed:
    """Embed trạng thái Distortion Hồi Ức (FLASHBACK_DISTORTED_EGO) — bước "Phase 0"
    của The Black Silence, kích hoạt NGAY SAU khi chuỗi Hồi Ức (7 phần, xem
    data/black_silence_flashback.py) phát xong. TRƯỚC bản sửa này, bước chuyển này
    hoàn toàn IM LẶNG về mặt embed: chỉ có đúng 1 dòng log ngắn nằm lẫn trong embed
    "Kết Quả" của LƯỢT TRƯỚC (lúc Angelica vừa chết) — tức hiện ra TRƯỚC khi chuỗi
    Hồi Ức kịp phát xong, nên gần như chắc chắn bị đọc lướt qua/quên mất. Người chơi
    hạ hết chuỗi Hồi Ức xong không hề biết mình vừa đối mặt 1 dạng HOÀN TOÀN MỚI: 399
    HP, 6 Skill, đánh ngẫu nhiên bất kỳ ai (kể cả đồng đội) — không có embed nào tách
    biệt xác nhận điều đó, khác hẳn với 4 Phase "Image of the Bygone(s)" sau này (đều
    có _build_bygone_phase_embed() riêng). Hàm này lấp đúng khoảng trống đó.

    KHÔNG dùng chung với _build_bygone_phase_embed() vì FLASHBACK_DISTORTED_EGO không
    nằm trong PHASES (bygone_phase == "flashback_distorted" không thuộc PHASE_ORDER) —
    cấu trúc dict cũng khác (name/max_hp/image_url/note/allowed_skill_names thay vì
    display_name/new_skills)."""
    skills_display = "\n".join(
        f"**{s['name']}**: {s['dice']} Dice, {s['dmg_min']}-{s['dmg_max']} DMG, {s['cooldown']} CD"
        for s in get_flashback_skill_list()
    ) or "_Chưa có Skill nào._"

    label_prefix = "👤 [Người Chơi]" if is_player else "👹 [Quái]"
    embed = discord.Embed(
        title=f"☠️ {label_prefix} {entity['name']} — {FLASHBACK_DISTORTED_EGO['name']}",
        description=FLASHBACK_DISTORTED_EGO["note"],
        color=0x1B1B1B,
    )
    embed.add_field(name="Máu (HP)", value=f"{entity['hp']}/{entity['max_hp']}", inline=True)
    add_field_chunked(embed, "Skill Khả Dụng", skills_display)
    embed.set_image(url=FLASHBACK_DISTORTED_EGO["image_url"])
    return embed


def _build_phase_transition_embed(entity: dict, is_player: bool = True) -> discord.Embed:
    """Embed trạng thái Phase mới của 1 entity (Player hoặc Quái) VỪA chuyển Phase
    trong lượt Dungeon vừa rồi — bố cục giống hệt nhánh Phase 2 của lệnh `/id`
    (cogs/identity.py), để người chơi thấy ngay Stat/Skill mới thay vì phải tự gõ
    `/id` mới biết. Chỉ được gọi cho entity có mặt trong outcome["phase_transitions"]
    (xem core/dungeon_battle.py::resolve_turn) — hiện áp dụng cho Rien (Phase 2/2-2)
    VÀ The Black Silence (4 Phase "Image of the Bygone(s)", xem _build_bygone_phase_embed
    ở trên — bygone_phase là cờ RIÊNG, không dùng chung "phase"/"sub_phase" của Rien nên 2
    nhánh không bao giờ trùng nhau trên cùng 1 entity).

    `entity['name']` của Quái luôn có sẵn tiền tố "AI ... (số)" (xem
    core/dungeon_battle.py::_spawn_enemies), nhưng để tránh người chơi đọc lướt nhầm
    thành chính họ (VD đang equip cùng Identity với 1 quái ngẫu nhiên trong Dungeon),
    embed vẫn gắn thêm nhãn 👤/👹 tường minh ngay đầu title theo `is_player`."""
    if entity.get("bygone_phase") in PHASE_ORDER:
        return _build_bygone_phase_embed(entity, is_player)

    char = entity["identity"]
    sub_phase = entity.get("sub_phase", 1)

    phase_label = "Phase 2-2 (Indulgence in Prescripts)" if sub_phase == 2 else "Phase 2"
    skills_display = char.phase2_skills_text or char.skills
    phase_image = (
        char.phase2_image_urls.get("idle_sub2") if sub_phase == 2
        else char.phase2_image_urls.get("idle")
    ) or char.image_url

    label_prefix = "👤 [Người Chơi]" if is_player else "👹 [Quái]"
    embed = discord.Embed(
        title=f"🌑 {label_prefix} {entity['name']} — {phase_label}",
        description="Đã tháo mặt nạ, sức mạnh thật sự của The Index Nursefather trỗi dậy.",
        color=0x992D22,
    )
    embed.add_field(name="Máu (HP)", value=f"{entity['hp']}/{entity['max_hp']}", inline=True)
    embed.add_field(name="Tấn Công", value=char.atk, inline=True)
    embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
    embed.add_field(name="Tốc Độ", value=char.speed, inline=False)
    embed.add_field(name="Kháng Tính", value=char.resists, inline=False)
    add_field_chunked(embed, "Kỹ Năng", skills_display)
    if entity.get("equip_key") == "the index nursefather - rien" and sub_phase != 2:   # 🎭 Rien gỡ mặt nạ: ảnh riêng ngay trong embed chuyển phase
        try:
            from data.rien_kit import RIEN_UNMASK_URL
            phase_image = RIEN_UNMASK_URL or phase_image
        except Exception:
            pass
        embed.description = "🎭 **Rien gỡ Rien's Mask** — vết thương rực sáng thành **Sizzling Wound**. Sức mạnh thật sự của The Index Nursefather trỗi dậy."
    embed.set_image(url=phase_image)
    return embed


ANGELICA_WEAPON_PULL_COLOR = 0x1B1B1B


def _append_ryoshu_poise_overflow_logs(players: dict, logs: list) -> None:
    """🕸️ RYŌSHŪ — Poise Overflow (Skill Ăn Mòn "Great Trichiliocosm (Ăn Mòn)"): hồi HP
    + tăng dmg đã tính XONG ngay lúc submit /skill (core/models.py::
    apply_corrosion_poise_overflow(), gọi từ battle.py/dungeon_battle.py::roll_skill()),
    nhưng KHÔNG BAO GIỜ được thông báo cho người chơi — kết quả trả về
    ({"consumed", "heal"}) chỉ được gắn vào player["action"]["ryoshu_poise_overflow"]
    rồi bỏ xó, người vừa Ăn Mòn được hồi máu mà không biết vì sao.

    Gọi hàm này NGAY SAU `outcome = game.resolve_turn()` (TRƯỚC khi build desc_parts từ
    `logs`) — đọc thẳng `player["action"]` của TỪNG người (resolve_turn() KHÔNG tự xoá
    field này, chỉ bị action MỚI ghi đè ở lượt kế tiếp) thay vì phải sửa từng nhánh
    Clash-thắng/Clash-thua/Đánh-Đơn-Phương/Self-hit riêng lẻ bên trong core/battle.py
    hay core/dungeon_battle.py (rất nhiều nhánh, rủi ro sót 1-2 chỗ) — cách này CHỈ 1
    điểm chèn DUY NHẤT, dùng chung được cho CẢ PvP (`game.players`, key "identity_key")
    lẫn Dungeon (cũng `game.players`, key "equip_key" — hàm này không cần biết id nào,
    chỉ đọc thẳng "action" đã gắn sẵn `ryoshu_poise_overflow`).

    No-op hoàn toàn (không thêm dòng nào) cho người không phải Ryōshū HoS đang Ăn Mòn
    lượt này — `ryoshu_poise_overflow` là None với mọi Skill/id khác."""
    for p in players.values():
        overflow = (p.get("action") or {}).get("ryoshu_poise_overflow")
        if not overflow:
            continue
        logs.append(
            f"🕸️ **{p['name']}** — Poise Overflow: tiêu **{overflow['consumed']}** Poise dư, "
            f"hồi lại **{overflow['heal']} HP**."
        )


def _build_angelica_weapon_pull_embeds(pulls: list) -> list[discord.Embed]:
    """2 embed cho MỖI lần rút vũ khí (outcome["angelica_weapon_pulls"], hiện CHỈ sinh
    ra từ core/dungeon_battle.py::_apply_angelica_tank_lockdown() khi Angelica có The
    Black Silence còn sống trong CÙNG team — PvP 1vs1 không có cơ chế này, xem
    core/battle.py::_check_angelica_tank_lockdown()): embed (1) "Trao Vũ Khí" hiện ảnh
    vũ khí vừa rút làm ẢNH CHÍNH (set_image, không còn bị ép nhỏ thành thumbnail), rồi
    embed (2) "Thi Triển Skill" hiện ảnh Skill được triệu hồi, cũng làm ảnh chính, kèm
    dòng mô tả sát thương gây ra. Cả 2 embed của CÙNG 1 lần rút được trả về liền nhau
    trong list này -> _send_result_embeds() giờ gửi TUẦN TỰ từng embed một (xem
    ROUND_EMBED_PAUSE_SECONDS), nên 2 embed này hiện thành 2 tin nhắn LIÊN TIẾP cách
    nhau đúng 1 nhịp thay vì gộp chung 1 tin nhắn hiện cùng lúc như bản trước — vẫn
    giữ đúng thứ tự "Trao Vũ Khí" trước, "Thi Triển Skill" sau.
    Người THI TRIỂN thật sự là The Black Silence (actor_name), Angelica (source_name)
    chỉ là người trao vũ khí. Trả về [] nếu không có lần rút nào."""
    embeds = []
    for pull in pulls:
        actor_name = pull.get("actor_name") or "The Black Silence"
        source_name = pull.get("source_name") or "Angelica"

        weapon_embed = discord.Embed(
            title="🖤 Trao Vũ Khí!",
            description=(
                f"Từ găng tay đen tuyền, **{source_name}** lục ra **{pull['weapon']}** và trao lại cho "
                f"**{actor_name}**!"
            ),
            color=ANGELICA_WEAPON_PULL_COLOR,
        )
        if pull.get("weapon_image"):
            weapon_embed.set_image(url=pull["weapon_image"])
        embeds.append(weapon_embed)

        skill_embed = discord.Embed(
            title="⚔️ Thi Triển Skill!",
            description=(
                f"**{actor_name}** lập tức thi triển Skill **{pull['skill_name']}** (0 CD), "
                f"gây **{pull['damage']}** sát thương!"
            ),
            color=ANGELICA_WEAPON_PULL_COLOR,
        )
        if pull.get("skill_image"):
            skill_embed.set_image(url=pull["skill_image"])
        embeds.append(skill_embed)
    return embeds


EXECUTE_CHAIN_COLOR = 0x1B1B1B


def _build_execute_chain_embeds(events: list) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI lần thi triển 1 Skill Chí Tử (đòn GỐC vừa /skill LẪN từng
    đòn bị kéo theo Chuỗi Đột Tử — xem core/dungeon_battle.py::resolve_turn ->
    outcome["execute_chain_events"]), mỗi embed dùng ẢNH THẺ BÀI RIÊNG của chính Skill
    đó (data/black_silence_bygone_phases.py -> "image_url") làm ảnh chính (set_image),
    giống hệt bố cục _build_angelica_weapon_pull_embeds() ở trên — thay vì gộp chung
    thành 1 dòng log duy nhất không kèm ảnh như trước. Trả về [] nếu không có event nào
    (Skill thường, không phải Chí Tử)."""
    embeds = []
    for evt in events:
        actor = evt.get("actor_name", "???")
        skill_name = evt.get("skill_name") or "???"
        target = evt.get("target_name", "???")
        prefix = "☠️ Kéo Theo Chuỗi Đột Tử!" if evt.get("is_chain_hit") else "☠️ Chí Tử!"

        if evt.get("instant_kill"):
            desc = f"**{actor}** dùng **{skill_name}** kích hoạt Chí Tử lên **{target}** — **ĐỘT TỬ NGAY LẬP TỨC**!"
        elif evt.get("target_is_boss"):
            desc = (
                f"**{actor}** dùng **{skill_name}** kích hoạt Chí Tử lên **{target}**, "
                f"Boss chỉ nhận sát thương cố định **{evt.get('dmg', 0)}** (50% Max HP)."
                if not evt.get("is_chain_hit") else
                f"**{actor}** dùng **{skill_name}** — TRƯỢT Chí Tử trên Boss, gây thêm "
                f"**{evt.get('dmg', 0)}** sát thương thường lên **{target}**."
            )
        else:
            desc = f"**{actor}** dùng **{skill_name}** lên **{target}**, gây **{evt.get('dmg', 0)}** sát thương."

        embed = discord.Embed(title=f"{prefix} {skill_name}", description=desc, color=EXECUTE_CHAIN_COLOR)
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    return embeds


RYOSHU_DIHUI_COLOR = 0x2E2E4E


def _build_ryoshu_dihui_embeds(events: list) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI lần "Rend Space - String Connection" tự động kích hoạt
    (xem core/battle.py / core/dungeon_battle.py::_maybe_ryoshu_dihui_auto_trigger() ->
    outcome["ryoshu_dihui_events"]), dùng ĐÚNG ảnh thẻ bài của Skill đó
    (data/egos.py::skill_images["Rend Space - String Connection"]) làm ảnh chính
    (set_image) — cùng bố cục với _build_execute_chain_embeds() ở trên.

    ⚠️ TRƯỚC bản vá này, đòn auto-trigger của Ryōshū CHỈ được ghi thành 1 dòng text
    trong log lượt đấu — không có event/embed riêng, nên KHÔNG BAO GIỜ hiện đúng ảnh
    thẻ bài dù data/egos.py đã khai báo sẵn (ảnh cuối cùng hiện lên, nếu có, là ảnh
    "trúng số" từ 1 hành động thường khác của lượt đó). Trả về [] nếu không có event
    nào (không ai đủ điều kiện kích hoạt Dihui Star's Blade lượt này)."""
    embeds = []
    for evt in events:
        actor = evt.get("actor_name", "???")
        target = evt.get("target_name", "???")
        skill_name = evt.get("skill_name") or "Rend Space - String Connection"
        desc = (
            f"**{actor}** tự động tung **{skill_name}** (miễn phí, Unclashable) vào "
            f"**{target}**, gây **{evt.get('dmg', 0)}** sát thương!"
        )
        if evt.get("just_awakened"):
            desc += " Vừa **Thức Tỉnh** — nhận **Shin (心)** vĩnh viễn."

        embed = discord.Embed(title=f"🕸️ {skill_name}", description=desc, color=RYOSHU_DIHUI_COLOR)
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    return embeds


ARAYA_COLOR = 0xC9B8D8


def _build_araya_embeds(events: list) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI lần Araya (Bù Nhìn — id ảo đi kèm Ryōshū, xem
    core/araya.py) "vỡ" trong trận (xem core/battle.py / core/dungeon_battle.py::
    resolve_turn() -> outcome["araya_events"], sinh bởi maybe_shatter_araya()), dùng
    ảnh của Araya (core/araya.py::ARAYA_IMAGE_URL) làm ảnh chính — cùng bố cục với
    _build_ryoshu_dihui_embeds() ở trên. Trả về [] nếu không có event nào (không ai
    đang mang Ryōshū, hoặc Araya của họ chưa tới lúc vỡ lượt này)."""
    embeds = []
    for evt in events:
        actor = evt.get("actor_name", "???")
        gained = evt.get("gained", 0)
        dsb_now = evt.get("dsb_now", 0)
        desc = (
            f"**Araya** hộ giá bên cạnh **{actor}** vừa vỡ tan (máu giấy) — nhưng buff hỗ trợ "
            f"cô để lại vẫn còn nguyên vĩnh viễn. Lúc vỡ, cô dồn thêm **+{gained} DSB** cho "
            f"**{actor}** (hiện tại: **{dsb_now}**)."
        )
        embed = discord.Embed(title="🕊️ Araya (Bù Nhìn) — Vỡ Tan", description=desc, color=ARAYA_COLOR)
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    return embeds


MORTENAX_KARMA_COLOR = 0x8B0000  # đỏ đậm — khớp tông máu/lửa của Mortenax Blade


def _build_mortenax_karma_embeds(events: list) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI lần Karma (Bị Động của Skill 4 "A Rain of Blades Seals
    Fate") của Mortenax Blade tự động bồi thêm trong lượt (xem core/mortenax.py::
    maybe_trigger_karma_free_skill() -> outcome["mortenax_karma_events"], sinh bởi
    core/battle.py / core/dungeon_battle.py::resolve_turn()) — cùng bố cục với
    _build_araya_embeds() ở trên.

    ⚠️ LÝ DO CẦN EMBED RIÊNG (KHÔNG chỉ dựa vào outcome["image_url"] của ảnh chính):
    outcome["image_url"] hoạt động theo kiểu "ai claim trước thắng" (xem ghi chú BUGFIX
    ở core/dungeon_battle.py) — đòn bồi Karma nằm ở CUỐI resolve_turn() (sau damage
    thường), nên gần như LUÔN bị 1 hành động khác trong CÙNG lượt (VD đòn tấn công
    chính của chính người đó) claim ảnh trước, khiến ảnh Skill 4 "A Rain of Blades
    Seals Fate" không bao giờ có cơ hội hiện ra dù data ảnh đã có sẵn đầy đủ. Embed
    riêng này đọc THẲNG evt["image_url"] (KHÔNG qua outcome["image_url"]) nên LUÔN hiện
    đúng ảnh Skill 4 mỗi khi Karma kích hoạt, bất kể ảnh chính của lượt đã bị claim bởi
    gì trước đó.

    Trả về [] nếu không có event nào (không ai đủ 7 tầng Karma, hoặc đủ Karma nhưng
    chưa Blazing Flames — xem is_transformed() check ở core/mortenax.py)."""
    embeds = []
    for evt in events:
        actor = evt.get("actor_name", "???")
        target = evt.get("target_name", "???")
        dmg = evt.get("damage", 0)
        karma_before = evt.get("karma_before", 0)
        karma_after = evt.get("karma_after", 0)
        desc = (
            f"🩸 **{actor}** — Karma đủ **{karma_before}** tầng (Bị Động, MIỄN PHÍ, không tốn "
            f"Huyết Hỏa), tự động bồi thêm 1 phát **A Rain of Blades Seals Fate**, gây "
            f"**{dmg}** sát thương cho **{target}**! (Karma còn lại: **{karma_after}**)"
        )
        embed = discord.Embed(
            title="🩸🔥 Mortenax Blade — Karma Bồi Đòn", description=desc, color=MORTENAX_KARMA_COLOR
        )
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    return embeds


RYOSHU_SAIKAI_COLOR = 0x4B0082  # ☯️ tím chàm — khớp cảm giác "nội tại/vận mệnh" của Saikai


def _build_ryoshu_saikai_embeds(events: list) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI lần "Slay the Heavens - Tiansha" tự động kích hoạt qua
    `/evade` (Saikai [再会], xem core/battle.py / core/dungeon_battle.py::
    _maybe_ryoshu_saikai_evade_trigger() -> outcome["ryoshu_saikai_events"]), dùng ẢNH
    RIÊNG cho đòn Saikai (đã gán sẵn vào event["image_url"] ở tầng engine) làm ảnh
    chính — cùng bố cục với _build_ryoshu_dihui_embeds()/_build_araya_embeds() ở trên.

    ⚠️ TRƯỚC bản vá này, event đã được engine tạo sẵn đầy đủ (kèm image_url) nhưng
    KHÔNG có hàm nào ở cogs/combat.py đọc "ryoshu_saikai_events" cả — nên đòn Saikai chỉ
    hiện đúng 1 dòng text trong log lượt đấu, không bao giờ hiện ảnh riêng dù dữ liệu đã
    có sẵn. Trả về [] nếu không có event nào (không ai dùng `/evade` trong lúc đang Ăn
    Mòn có Saikai lượt này)."""
    embeds = []
    for evt in events:
        actor = evt.get("actor_name", "???")
        target = evt.get("target_name", "???")
        skill_name = evt.get("skill_name", "Slay the Heavens - Tiansha")
        dmg = evt.get("dmg", 0)

        if evt.get("is_tiansha_strike"):
            cap_note = (
                " *(đã hết suất giết/lượt — mục tiêu chỉ còn lại 1 HP, không gục hẳn)*"
                if evt.get("kill_capped") else ""
            )
            desc = (
                f"**{actor}** vừa dùng `/evade` tự động kích hoạt nội tại, tung "
                f"**{skill_name}** — nhưng LỆCH mục tiêu, CỐ Ý chém thẳng vào đồng đội "
                f"HoS **{target}**, gây **{dmg}** sát thương (Unopposed Attack cố ý, "
                f"không phải mất kiểm soát){cap_note}!"
            )
        else:
            desc = (
                f"**{actor}** vừa dùng `/evade` tự động kích hoạt nội tại, tung "
                f"**{skill_name}** (miễn phí, Unclashable) vào **{target}**, gây "
                f"**{dmg}** sát thương!"
            )

        embed = discord.Embed(title=f"☯️ {skill_name}", description=desc, color=RYOSHU_SAIKAI_COLOR)
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    return embeds


CLASH_ROUND_COLOR = 0x5865F2     # xanh Discord Blurple — embed TỔNG KẾT Clash cuối cùng
                                  # (thắng/thua/hoà), trung tính, không trùng màu 2 embed
                                  # per-side bên dưới.
CLASH_SELF_COLOR = 0x57F287      # xanh lá — Coin của actor_a (bên tấn công/bấm Clash),
                                  # hiện TRƯỚC trong mỗi vòng.
CLASH_OPPONENT_COLOR = 0xED4245  # đỏ — Coin của actor_b (đối thủ), hiện NGAY SAU actor_a
                                  # trong cùng 1 vòng — cũng là embed mang dòng "Kết Quả
                                  # Vòng" (ăn Coin ai/hoà) vì đây là embed CHỐT vòng đó.

# 🏷️ NHÃN TRẠNG THÁI + "%" CHÊNH LỆCH — ĐÃ CHUYỂN sang core/coinflip.py::
# clash_status_label() (nguồn duy nhất, xem docstring ở đó để biết đầy đủ lý do +
# cách dùng đối xứng 2 chiều) — import ở đầu file, KHÔNG còn định nghĩa lại
# CLASH_STATUS_THRESHOLDS/clash_status_label() ở đây nữa. `_clash_status_label()`
# bên dưới vẫn giữ nguyên làm bản THU HẸP (winner-only) cho kết quả Clash thật.


def action_labels_display(action_type: str) -> str:
    """Nhãn hiển thị Việt hoá ngắn gọn cho `action_type` — dùng ở tiêu đề embed `/nham`
    (KHÁC action_labels trong /check vốn có thêm icon/mô tả dài hơn vì ngữ cảnh khác)."""
    return {
        "attack": "Đánh Thường", "focus": "Đòn Tụ Lực", "block": "Phòng Thủ",
        "clash": "Đụng Độ (Clash)", "skill": "Skill",
    }.get(action_type, action_type)


def _clash_status_label(power_winner: int, power_loser: int) -> tuple[str, int]:
    """Bản THU HẸP của clash_status_label() — dùng ở kết quả Clash THẬT (luôn gọi với
    power_winner > power_loser, nên ratio luôn >= 1 và chỉ rơi vào 3 mốc "nhỉnh hơn" đầu
    bảng, KHÔNG BAO GIỜ ra "Bất Lợi"/"Rất Bất Lợi" — 2 mốc đó chỉ có ý nghĩa cho phía
    đang xem trước ở `/nham`). Giữ hàm riêng (thay vì sửa thẳng mọi điểm gọi cũ sang tên
    mới) để không phải rà lại từng chỗ trong _build_clash_round_embeds()."""
    if power_winner <= power_loser:
        # An toàn dự phòng — hàm này chỉ nên được gọi với power_winner > power_loser
        # (đã xác định thắng/thua trước đó), nhưng vẫn không để crash nếu lỡ gọi sai.
        return "⚖️ Cân Bằng", 0
    return clash_status_label(power_winner, power_loser)


def _clash_actor_snapshot_line(
    hp: int, max_hp: int, sanity: int, status: dict | None, id_key: str | None,
    dmg_roll: int | None = None, dmg_roll_label: str = "🎲 Sát Thương đã roll",
) -> str:
    """1 khối text ngắn gọn — Thanh Máu (hp_bar), Tinh Thần (sanity_tag) + số, badge
    hiệu ứng trạng thái đang mang (format_status_effects), và (MỚI) số sát thương/phòng
    thủ THẬT đã roll (`dmg_roll` — KHÁC HẲN "Power" Xu quyết định thắng/thua Clash, đây
    CHÍNH LÀ con số từng nằm trong khoảng ATK/DEF mà `/nham` ước lượng TRƯỚC lượt này) —
    CỦA ĐÚNG 1 bên NGAY LÚC bước vào Clash (dùng snapshot "actor_a_hp"/"actor_a_status"/
    "actor_a_dmg_roll"... đã lưu ở battle.py/dungeon_battle.py lúc append clash_scenes,
    KHÔNG phải HP/Sanity/status/dmg SAU khi trận đã chốt xong — xem chú thích snapshot ở
    2 module đó để biết lý do cần copy dict thay vì giữ reference). Tái dùng ĐÚNG 3 hàm
    hiển thị đã có sẵn (core/ui_helpers.py) để khớp 100% cách /result, /id... đang hiện —
    không tự chế lại định dạng riêng.

    `dmg_roll=None` (mặc định, VD "clash_scenes" cũ chưa kịp lưu field này) -> KHÔNG
    thêm dòng số roll, chỉ hiện HP/Sanity/Status như bản trước.

    Trả về 1 chuỗi nhiều dòng, dùng thẳng làm value cho 1 field embed."""
    lines = [f"❤️ {hp_bar(hp, max_hp)} (`{hp}/{max_hp}`)", f"🧠 Sanity **{sanity}** — {sanity_tag(sanity)}"]
    if dmg_roll is not None:
        lines.append(f"{dmg_roll_label}: **{dmg_roll}**")
    badges = format_status_effects(status, id_key)
    if badges:
        lines.append(f"🩹 {badges}")
    return "\n".join(lines)


def _build_clash_round_embeds(scenes: list) -> list[discord.Embed]:
    """Dựng embed cho model Clash MỚI — SO TỪNG CẶP XU 1-VS-1 (core/coinflip.py::
    resolve_clash(), xem docstring hàm đó để biết luật đầy đủ) — thay hẳn model
    "chiến tranh hao mòn" cũ (lật lặp 1 Coin/vòng tới khi 1 bên hết Coin, KHÔNG ghép
    cặp theo đúng số Coin từng bên có).

    ⚠️ MỖI LẦN LẬT XU LÀ 1 EMBED RIÊNG (đã tách HẲN phần "Roll" ra khỏi phần "Kết
    Quả" — trước đây embed_b gộp chung Roll của B VÀ luôn cả câu kết quả cặp, gây
    cảm giác trùng lặp/roll với kết quả dính chung 1 chỗ). Từ bản này, ĐÚNG 1 CẶP xu
    -> 3 EMBED riêng biệt theo thứ tự:
        1️⃣ Roll của actor_a (chỉ số Power vừa lật ra + snapshot A, CHƯA có kết quả).
        2️⃣ Roll của actor_b (chỉ số Power vừa lật ra + snapshot B, CHƯA có kết quả).
        3️⃣ Kết Quả Cặp — SO 2 Power vừa lật ở 2 embed trên, ai ăn/ai vỡ/hoà.
    Nếu 1 cặp hoà rồi tung lại nhiều lần, mỗi LẦN TUNG LẠI cũng tự sinh đủ 3 embed
    riêng (roll A, roll B, kết quả — kết quả lần đó là "hoà, tung lại") giống hệt 1
    lượt lật thật, KHÔNG gộp các lần hoà lại với nhau.

    `scene["rounds"]` là 1 list PHẲNG gồm 2 dạng entry (xem resolve_clash()):
        - "pair": 1 CẶP xu (xu thứ i của A đấu xu thứ i của B) — có thể lặp lại NHIỀU
          entry liên tiếp CÙNG `pair_index` nếu hoà (tung lại), trước khi tới entry
          quyết định. MỖI entry -> 3 embed (Roll A, Roll B, Kết Quả Cặp) như trên.
        - "unopposed": 1 xu DƯ của bên có nhiều Coin hơn (đối phương đã hết xu để
          ghép cặp) — CHỈ 1 embed (roll + kết quả gộp chung, vì không có gì để "so"
          — Power luôn được cộng thẳng, không cần đợi bên kia lật).
    Cứ thế lặp lần lượt ĐÚNG THỨ TỰ trong "rounds" (mọi cặp trước, xu dư sau — đúng thứ
    tự resolve_clash() đã tạo ra) rồi mới tới 1 embed TỔNG KẾT Clash cuối cùng (thắng/
    thua/hoà theo TỔNG Power 2 bên, không phải chỉ đếm số cặp thắng).

    `pairs_won_a/b` và `power_a/b` được tính lại NGAY TẠI ĐÂY bằng cách replay đúng
    từng entry của `scene["rounds"]` (resolve_clash() chỉ trả tổng cuối trong
    remaining_a/remaining_b/total_power — không lưu số dư/tổng PER-ENTRY) — logic
    cộng dồn lặp lại Y HỆT resolve_clash(), không tự bịa số.

    Nguồn dữ liệu: CẢ 2 engine đều populate "clash_scenes" — core/dungeon_battle.py::
    resolve_turn() (khối `is_clashing`, player vs enemy) LẪN core/battle.py::
    _resolve_normal_turn() (Clash-vs-Clash + Block-vs-Skill) đều gọi resolve_clash()
    và lưu lại đầy đủ "rounds". core/battle.py::_resolve_bonus_turn()/
    _resolve_squad_turn() KHÔNG có Clash nên outcome của 2 nhánh đó không có
    "clash_scenes" — outcome.get(..., []) ở nơi gọi tự rơi về [] an toàn, không phải lỗi."""
    embeds = []
    for scene in scenes:
        rounds = scene.get("rounds") or []
        if scene.get("ego_cast"):   # E.G.O QoH đánh một chiều: idle -> thoại -> ảnh E.G.O
            embeds.extend(_build_ego_cast_embeds(scene))
            continue
        if scene.get("engine") == "v2":
            # ⚔️ Engine v2 (core/clash_engine.py): 1 EMBED / VÒNG — xem _build_clash_round_embeds_v2().
            embeds.extend(_build_clash_round_embeds_v2(scene))
            continue
        if not rounds:
            continue
        name_a = scene.get("actor_a_name", "A")
        name_b = scene.get("actor_b_name", "B")
        image_a = scene.get("actor_a_image")
        image_b = scene.get("actor_b_image")
        # 📊 Snapshot HP/Sanity/Status/Số-đã-roll lúc vào Clash (xem battle.py/
        # dungeon_battle.py::clash_scenes.append() — .get() an toàn cho "clash_scenes"
        # cũ đã lưu TRƯỚC bản cập nhật này, chưa kịp có các field snapshot -> tự rơi về
        # None/"" (không hiện field), KHÔNG raise lỗi).
        snapshot_a = _clash_actor_snapshot_line(
            scene.get("actor_a_hp", 0), scene.get("actor_a_max_hp", 0),
            scene.get("actor_a_sanity", 0), scene.get("actor_a_status"), scene.get("actor_a_id_key"),
            dmg_roll=scene.get("actor_a_dmg_roll"),
            dmg_roll_label=scene.get("actor_a_dmg_roll_label", "🎲 Sát Thương đã roll"),
        ) if "actor_a_hp" in scene else None
        snapshot_b = _clash_actor_snapshot_line(
            scene.get("actor_b_hp", 0), scene.get("actor_b_max_hp", 0),
            scene.get("actor_b_sanity", 0), scene.get("actor_b_status"), scene.get("actor_b_id_key"),
            dmg_roll=scene.get("actor_b_dmg_roll"),
            dmg_roll_label=scene.get("actor_b_dmg_roll_label", "🎲 Sát Thương đã roll"),
        ) if "actor_b_hp" in scene else None
        dice_a_total = scene.get("dice_a", 0)
        dice_b_total = scene.get("dice_b", 0)
        pairs_count = min(dice_a_total, dice_b_total)
        extra_a = max(0, dice_a_total - dice_b_total)
        extra_b = max(0, dice_b_total - dice_a_total)

        pairs_won_a = 0
        pairs_won_b = 0
        power_a = 0
        power_b = 0

        for r in rounds:
            # 🪙 XU DƯ — không có xu đối thủ để ghép cặp, chỉ 1 embed (roll + kết quả
            # gộp chung, vì không có gì để "so" — Power luôn được cộng thẳng).
            if r["kind"] == "unopposed":
                side_is_a = r["side"] == "a"
                coin = r["coin"]
                roll_line = f"🎲 Roll `{coin['power']}` / trong khoảng `0-{coin['level']}`"
                bonus_line = f" (+{coin['power_bonus']} bonus)" if coin.get("power_bonus") else ""
                actor_name = name_a if side_is_a else name_b
                actor_image = image_a if side_is_a else image_b
                actor_snapshot = snapshot_a if side_is_a else snapshot_b
                if side_is_a:
                    power_a += coin["power"]
                else:
                    power_b += coin["power"]

                embed = discord.Embed(
                    title=f"🎲 {actor_name} — Xu Dư #{r['index']} (Không Bị Cản)",
                    description=f"`Power {coin['power']}`{bonus_line}\n{roll_line}",
                    color=CLASH_SELF_COLOR if side_is_a else CLASH_OPPONENT_COLOR,
                )
                if actor_image:
                    embed.set_image(url=actor_image)
                opponent_image = image_b if side_is_a else image_a
                if opponent_image:
                    embed.set_thumbnail(url=opponent_image)
                embed.add_field(
                    name="⚔️ Kết Quả",
                    value=f"Đối phương đã hết xu để ghép cặp — Power này **luôn được cộng thẳng** vào tổng của **{actor_name}**!",
                    inline=False,
                )
                if actor_snapshot:
                    embed.add_field(name=f"📊 {actor_name}", value=actor_snapshot, inline=False)
                embed.set_footer(text=f"🪙 {actor_name}: xu dư, không có gì để đấu")
                embeds.append(embed)
                continue

            # 🎲 CẶP XU — coin_a vs coin_b của ĐÚNG 1 pair_index (có thể là 1 trong
            # nhiều lần hoà-tung-lại liên tiếp CÙNG pair_index đó) -> 3 EMBED riêng:
            # Roll A, Roll B, rồi Kết Quả Cặp (so 2 Power vừa lộ ra).
            coin_a, coin_b = r["coin_a"], r["coin_b"]
            pi = r["pair_index"]
            roll_line_a = f"🎲 Roll `{coin_a['power']}` / trong khoảng `0-{coin_a['level']}`"
            roll_line_b = f"🎲 Roll `{coin_b['power']}` / trong khoảng `0-{coin_b['level']}`"
            bonus_line_a = f" (+{coin_a['power_bonus']} bonus)" if coin_a.get("power_bonus") else ""
            bonus_line_b = f" (+{coin_b['power_bonus']} bonus)" if coin_b.get("power_bonus") else ""

            # 1️⃣ Embed Roll actor_a — CHỈ số Power vừa lật, CHƯA biết kết quả.
            embed_a = discord.Embed(
                title=f"🎲 {name_a} — Cặp {pi}/{pairs_count} (Lật Xu)",
                description=f"`Power {coin_a['power']}`{bonus_line_a}\n{roll_line_a}",
                color=CLASH_SELF_COLOR,
            )
            if image_a:
                embed_a.set_image(url=image_a)
            if image_b:
                embed_a.set_thumbnail(url=image_b)
            if snapshot_a:
                embed_a.add_field(name=f"📊 {name_a}", value=snapshot_a, inline=False)
            embed_a.set_footer(text=f"🪙 {name_a} đã thắng {pairs_won_a}/{pairs_count} cặp cho tới lúc này")
            embeds.append(embed_a)

            # 2️⃣ Embed Roll actor_b — CHỈ số Power vừa lật, CHƯA biết kết quả (y hệt
            # embed_a, KHÔNG kèm verdict — verdict giờ dời hẳn sang embed 3️⃣ riêng).
            embed_b = discord.Embed(
                title=f"🎲 {name_b} — Cặp {pi}/{pairs_count} (Lật Xu)",
                description=f"`Power {coin_b['power']}`{bonus_line_b}\n{roll_line_b}",
                color=CLASH_OPPONENT_COLOR,
            )
            if image_b:
                embed_b.set_image(url=image_b)
            if image_a:
                embed_b.set_thumbnail(url=image_a)
            if snapshot_b:
                embed_b.add_field(name=f"📊 {name_b}", value=snapshot_b, inline=False)
            embed_b.set_footer(text=f"🪙 {name_b} đã thắng {pairs_won_b}/{pairs_count} cặp cho tới lúc này")
            embeds.append(embed_b)

            # 3️⃣ Embed KẾT QUẢ CẶP — tới lúc này cả 2 xu đã lộ hết (2 embed trên), đủ
            # dữ kiện để so trực tiếp Power X vs Power Y và chốt ai ăn/ai vỡ/hoà.
            power_line = f"`{name_a}` Power **{coin_a['power']}** vs `{name_b}` Power **{coin_b['power']}**"
            if r["result"] == "a":
                power_a += coin_a["power"]
                pairs_won_a += 1
                status_label, status_pct = _clash_status_label(coin_a["power"], coin_b["power"])
                verdict = (
                    f"{power_line}\n{status_label} (+{status_pct}%)\n"
                    f"💥 **{name_a}** thắng Clash — Coin **{name_b}** bị phá vỡ!"
                )
            elif r["result"] == "b":
                power_b += coin_b["power"]
                pairs_won_b += 1
                status_label, status_pct = _clash_status_label(coin_b["power"], coin_a["power"])
                verdict = (
                    f"{power_line}\n{status_label} (+{status_pct}%)\n"
                    f"💥 **{name_b}** thắng Clash — Coin **{name_a}** bị phá vỡ!"
                )
            elif r["result"] == "tie_forced":
                # Lưới an toàn (core/coinflip.py::TIE_REROLL_SAFETY_CAP) — hoà quá nhiều
                # lần liên tiếp CÙNG cặp, ép huỷ cả 2 xu của cặp đó. CỰC HIẾM xảy ra
                # trong thực tế (chỉ khi RNG hoà >20 lần liên tiếp).
                verdict = f"{power_line}\n⚖️ Hoà quá nhiều lần liên tiếp — ép huỷ CẢ 2 Coin ở cặp {pi}!"
            else:
                # 🔁 HOÀ THẬT — Power bằng nhau -> TUNG LẠI ĐÚNG cặp này, KHÔNG ai mất
                # xu cả — entry kế tiếp trong "rounds" vẫn CÙNG pair_index cho tới khi
                # có 1 bên thắng rõ ràng (và cũng tự sinh đủ 3 embed riêng cho lần
                # tung lại đó, KHÔNG gộp chung với lần hoà trước).
                verdict = f"{power_line}\n🔁 Hoà Power — Clash tung lại, không ai mất Coin (cặp {pi})!"

            embed_result = discord.Embed(
                title=f"⚔️ Kết Quả Cặp {pi}/{pairs_count}",
                description=verdict,
                color=CLASH_ROUND_COLOR,
            )
            # 🖼️ Ảnh chính — tư thế Clash (identity.clash_image_url, đã nằm sẵn trong
            # image_a/image_b — xem battle.py/dungeon_battle.py::clash_scenes.append())
            # của ĐÚNG bên vừa THẮNG cặp này — hoà (tie thật/tie_forced) thì KHÔNG có
            # ai thắng, cố ý KHÔNG gắn ảnh nào để tránh ngầm ý 1 bên "thắng" giả.
            if r["result"] == "a" and image_a:
                embed_result.set_image(url=image_a)
            elif r["result"] == "b" and image_b:
                embed_result.set_image(url=image_b)
            # 📊 Kèm luôn HP/Sanity/Status CỦA CẢ 2 BÊN ngay tại embed "chốt cặp" này —
            # tới lúc này người xem đã biết ai thắng/ai vỡ Coin, xem ngay trạng thái 2
            # bên (thanh máu + tinh thần + buff/debuff) tại đây tiện nhất.
            if snapshot_a:
                embed_result.add_field(name=f"❤️ {name_a}", value=snapshot_a, inline=True)
            if snapshot_b:
                embed_result.add_field(name=f"❤️ {name_b}", value=snapshot_b, inline=True)
            embed_result.set_footer(
                text=f"🪙 Đã thắng — {name_a}: {pairs_won_a}/{pairs_count} cặp · {name_b}: {pairs_won_b}/{pairs_count} cặp"
            )
            embeds.append(embed_result)

        # 4️⃣ Embed TỔNG KẾT — chỉ 1 cái, sau khi đã đi hết TOÀN BỘ "rounds" (mọi cặp
        # + mọi xu dư). Thắng/thua giờ theo TỔNG Power 2 bên (cặp đã thắng + xu dư),
        # KHÔNG còn đơn thuần "ai hết Coin trước" — khớp đúng field "winner" mà
        # resolve_clash() đã tính sẵn theo total_power_a/total_power_b.
        winner = scene.get("winner")
        extra_note_a = f" + {extra_a} xu dư" if extra_a else ""
        extra_note_b = f" + {extra_b} xu dư" if extra_b else ""
        if winner == "a":
            status_label, status_pct = _clash_status_label(power_a, power_b)
            verdict_line = (
                f"🏆 **{name_a}** THẮNG CLASH! Tổng Power **{power_a}** > **{power_b}** "
                f"(thắng {pairs_won_a}/{pairs_count} cặp{extra_note_a})\n"
                f"{status_label} (+{status_pct}%)"
            )
        elif winner == "b":
            status_label, status_pct = _clash_status_label(power_b, power_a)
            verdict_line = (
                f"🏆 **{name_b}** THẮNG CLASH! Tổng Power **{power_b}** > **{power_a}** "
                f"(thắng {pairs_won_b}/{pairs_count} cặp{extra_note_b})\n"
                f"{status_label} (+{status_pct}%)"
            )
        else:
            verdict_line = f"⚖️ **HOÀ CLASH!** Tổng Power ngang nhau (**{power_a} = {power_b}**)."

        final_embed = discord.Embed(
            title=f"⚔️ Kết Quả Chung Cuộc: {name_a} vs {name_b}",
            description=verdict_line,
            color=CLASH_ROUND_COLOR,
        )
        # 🎲 Nhắc lại số sát thương/phòng thủ THẬT đã roll của CẢ 2 bên (actor_a_dmg_roll/
        # actor_b_dmg_roll — con số từng nằm trong khoảng ATK/DEF mà `/nham` ước lượng
        # TRƯỚC lượt này) NGAY TẠI embed Tổng Kết — đây mới là số THẬT SỰ quyết định
        # lượng HP bị trừ sau khi đã biết ai thắng Clash (Power ở trên chỉ quyết ai
        # thắng/thua/hoà, KHÔNG phải lượng sát thương). .get() an toàn cho "clash_scenes"
        # cũ chưa kịp có 2 field này.
        dmg_roll_a = scene.get("actor_a_dmg_roll")
        dmg_roll_b = scene.get("actor_b_dmg_roll")
        if dmg_roll_a is not None or dmg_roll_b is not None:
            label_a = scene.get("actor_a_dmg_roll_label", "🎲 Sát Thương đã roll")
            label_b = scene.get("actor_b_dmg_roll_label", "🎲 Sát Thương đã roll")
            roll_lines = []
            if dmg_roll_a is not None:
                roll_lines.append(f"{label_a} — **{name_a}**: `{dmg_roll_a}`")
            if dmg_roll_b is not None:
                roll_lines.append(f"{label_b} — **{name_b}**: `{dmg_roll_b}`")
            final_embed.add_field(
                name="🎲 Số Đã Roll (quyết định lượng sát thương, KHÔNG phải ai thắng Clash)",
                value="\n".join(roll_lines),
                inline=False,
            )
        # Ảnh chính = actor_a, thumbnail = actor_b — giữ đúng bố cục "ai đấu ai".
        if image_a:
            final_embed.set_image(url=image_a)
        if image_b:
            final_embed.set_thumbnail(url=image_b)
        final_embed.set_footer(
            text=f"🎲 Tổng xu ban đầu — {name_a}: {dice_a_total} · {name_b}: {dice_b_total}"
        )
        embeds.append(final_embed)
    return embeds


CLASH_V2_MAX_SHOWN_ROUNDS = 6   # Clash dài hơn -> chỉ phát 3 vòng đầu + 2 vòng cuối, gộp phần giữa.


def _hurt_image(id_key, fallback, override=None):
    """Ảnh 'nhận sát thương' của Identity (identity.hurt_image_url, data/identities.py::HURT_IMAGE_URLS).
    `override` (scene["hurt_image_a/b"]) = ảnh hurt theo FORM do engine tính (Don: thường / Effloresced) -> ưu tiên cao nhất.
    Trống / không phải Identity trong IDENTITY_DB (quái tự dựng) -> rơi về `fallback`."""
    if override:
        return override
    ident = IDENTITY_DB.get(id_key) if id_key else None
    return (getattr(ident, "hurt_image_url", None) or fallback) if ident else fallback


def _skill_pose_image(id_key, skill_name, fallback, shin: bool = False):
    """Ảnh thẻ Skill của bên đang tung lại xu (kết quả chung cuộc); không có -> `fallback`.
    Rien: clip hoạt ảnh skill (data/assets.py) THAY ảnh thẻ nếu đã điền URL; `shin` chọn bộ Sizzling Wound / Mask."""
    if not id_key or not skill_name:
        return fallback
    try:
        from data import rien_kit as _rk
        if id_key == _rk.RIEN_KEY:
            _clip = _rk.skill_anim_url(skill_name, shin)
            if _clip:
                return _clip
    except Exception:
        pass
    try:   # 🌸 Don: ảnh/clip thẻ skill riêng (data/don_kit.py::SKILL_IMG)
        from data import don_kit as _dk
        if id_key == _dk.DON_KEY:
            _u = _dk.skill_image(skill_name)
            if _u:
                return _u
    except Exception:
        pass
    try:
        from core.models import get_skill_image  # import trễ như core/mortenax.py
        return get_skill_image(id_key, skill_name) or fallback
    except Exception:
        return fallback


def _clash_v2_attack_chunks(attack: dict | None, limit: int = 1000) -> list[str]:
    """Các dòng sát thương TỪNG LẦN TUNG của pha đánh một chiều, theo kiểu video Furioso-Replica:
      ⬢N = lần tung thứ N (xu dùng lại như Furioso đếm 1..9) · → mục tiêu bị trúng · TOTAL CHẠY CỘNG DỒN qua MỌI mục tiêu.
    Atk Weight: cuối cùng có dòng tách sát thương từng mục tiêu + TỔNG toàn bộ (khớp TOTAL của lần tung cuối).
    Volley: mỗi lần tung chỉ có sát thương của mục tiêu nó rơi vào (c["dmg_shown"]). AoE tiêu chuẩn: các dòng là mục tiêu chính.
    Trả LIST chuỗi <= `limit` ký tự (1 field Discord <= 1024) -> nơi gọi thêm mỗi chuỗi thành 1 field."""
    if not attack:
        return ["—"]
    rows, running = [], 0
    for i, c in enumerate(attack["coins"], 1):
        unb = c["coin_type"] == "unbreakable"
        face = ("🔴" if c["heads"] else "🟤") if unb else ("🟡" if c["heads"] else "⚫")
        tag = " 🔒" if c.get("fixed_power") else ""
        if c.get("damage_type"):  # 🗡️ Vũ khí bốc ngẫu nhiên của TỪNG xu (WEAPON_ROULETTE, VD Rien)
            tag += f" {_DAMAGE_EMOJI.get(c['damage_type'], '')}"
        if c.get("crit"):  # 💥 Crit theo từng xu (Poise)
            tag += " 💥**CRIT**"
        dmg = c.get("dmg_shown", c["damage"])
        running += dmg
        who = f" → **{c['target_name']}**" if c.get("target_name") else ""
        rows.append(f"⬢**{i}** {face} Xu {c['coin_index'] + 1}: `{c['final_power']}` → **{dmg}**{who}{tag} · TOTAL **{running}**")
    _wt = attack.get("weight")
    if _wt:   # ⚖️ Atk Weight: TỔNG + sát thương từng mục tiêu
        n = len(attack["coins"])
        rows.append(f"**TỔNG: {_wt['total']}** ({n} lần tung)")
        rows.append("🎯 " + " · ".join(f"{_n} **{_d}**" + (f" ({_k} xu)" if _k != n else "") for _n, _d, _k in _wt["rows"]))
    else:
        rows.append(f"**TỔNG: {attack['total_damage']}** ({len(attack['coins'])} lần tung)")
    chunks, cur = [], ""
    for line in rows:
        line = line[:limit]
        if cur and len(cur) + 1 + len(line) > limit:
            chunks.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        chunks.append(cur)
    return chunks


def _clash_v2_attack_lines(attack: dict | None) -> str:
    """Bản 1 chuỗi (tương thích cũ). Dùng _clash_v2_attack_chunks() để không bị cắt 1024 ký tự."""
    return "\n".join(_clash_v2_attack_chunks(attack))[:1020]


def _profile_line(profile: dict | None) -> str:
    """Dòng nhỏ 'Base X · Coin +Y' (đã gồm bonus từ hiệu ứng [On Use])."""
    if not profile:
        return ""
    return f"\n*Base {profile.get('base', 0)} · Coin +{profile.get('coin', 0)}*"


def _clash_v2_effect_lines(lines: list[str], limit: int = 12) -> str:
    """Các dòng hiệu ứng skill ([On Use]/[On Hit]/...) — rút gọn nếu quá dài (field Discord <= 1024 ký tự)."""
    shown = lines[:limit]
    text = "\n".join(f"• {x}" for x in shown)
    if len(lines) > limit:
        text += f"\n… (+{len(lines) - limit} hiệu ứng)"
    return text[:1000]


_HIT_EMBED_MAX = 12   # trần số embed "On Hit/vũ khí" mỗi pha đánh (tránh spam/rate-limit)


def _is_on_use_line(x: str) -> bool:
    """Dòng thuộc embed On Use: [On Use] (Power/Poise/Mang...), danh sách vũ khí vừa bốc, kế hoạch Unfocused Volley."""
    t = str(x).lstrip("• ").strip()
    return t.startswith("[On Use]") or t.startswith("🗡️ Vũ khí:") or t.startswith("🎯 Unfocused Volley")


def _build_on_use_embeds(scene: dict) -> list[discord.Embed]:
    """📜 Embed On Use RIÊNG — đứng ĐẦU (trước các vòng Clash), rồi mới tới Clash và từng lần tung."""
    out: list[discord.Embed] = []
    fx = scene.get("effects") or {}
    for side in ("a", "b"):
        lines = [x for x in (fx.get(side) or []) if _is_on_use_line(x)]
        if not lines:
            continue
        who = scene.get(f"actor_{side}_name", "?")
        skill = (scene.get(f"profile_{side}") or {}).get("name") or scene.get("action_name", "Skill")
        e = discord.Embed(title=f"📜 {skill} — On Use", description="\n".join(f"• {x}" for x in lines)[:3900], color=CLASH_ROUND_COLOR)
        e.set_footer(text=who)
        try:   # 🎞️ Clip hoạt ảnh skill của Rien: bộ Sizzling Wound nếu đã Shin, ngược lại bộ Wound-casing Mask
            from data import rien_kit as _rk
            if scene.get(f"actor_{side}_id_key") == _rk.RIEN_KEY:
                _img = _rk.skill_anim_url(skill, bool(scene.get(f"rien_shin_{side}")))
                if _img:
                    e.set_image(url=_img)
        except Exception:
            pass
        out.append(e)
    return out


def _remaining_effect_lines(scene: dict, side: str) -> list[str]:
    """Dòng hiệu ứng CÒN LẠI cho field "Hiệu ứng skill" ở embed chung: bỏ On Use (đã có embed riêng) và các dòng đã hiện ở
    embed từng xu / Clash (chỉ khi embed đó thật sự được dựng)."""
    lines = list((scene.get("effects") or {}).get(side) or [])
    atk = (scene.get("attacks") or {}).get(side) or {}
    coins = atk.get("coins") or []
    shown = set(atk.get("clash_fx") or [])
    has_coin = any(c.get("hit_fx") or c.get("weapon_key") for c in coins)
    for c in coins:
        shown.update(c.get("hit_fx") or [])
    out = []
    for x in lines:
        if _is_on_use_line(x):
            continue
        t = str(x)
        if has_coin and (t in shown or t.startswith("🗡️ …") or t.startswith("↳ …")):
            continue
        out.append(x)
    return out


def _build_coin_hit_embeds(scene: dict) -> list[discord.Embed]:
    """🗡️ Embed nhỏ SAU Kết Quả Chung Cuộc: đúng thứ tự [Clash Win/Lose] -> từng lần tung (xu) có [On Hit]/[Heads Hit] hoặc
    vũ khí (Rien). Mỗi embed = 1 lần tung: ảnh/clip của vũ khí theo cấp skill (rien_kit.weapon_url), Power -> sát thương -> mục tiêu,
    TOTAL chạy cộng dồn (cộng cả xu không có embed) + các dòng hiệu ứng của chính xu đó. Dùng cho Clash LẪN đánh một chiều
    (scene["hit_only"]), cả Rien người chơi và Rien boss (bên 'a' hoặc 'b' của scene)."""
    try:
        from data import rien_kit as _rk
        _names, _wurl = _rk.WEAPON_NAMES, _rk.weapon_url
    except Exception:
        _names, _wurl = {}, (lambda *a, **k: "")
    attacks = scene.get("attacks") or {}
    out: list[discord.Embed] = []
    for side in ("a", "b"):
        atk = attacks.get(side)
        if not atk:
            continue
        who = scene.get(f"actor_{side}_name", "?")
        skill = (scene.get(f"profile_{side}") or {}).get("name") or scene.get("action_name", "Skill")
        coins = atk.get("coins") or []
        cfx = atk.get("clash_fx") or []
        every = bool(scene.get("all_coins"))   # 👥 nhiều ID: xu nào cũng có khung riêng
        if scene.get("hit_only") and (every or any(c.get("hit_fx") or c.get("weapon_key") for c in coins)):
            out.append(discord.Embed(title=f"🎯 {skill} — ĐÁNH MỘT CHIỀU",
                                     description=f"**{who}** tung **{len(coins)}** xu lên **{scene.get('actor_b_name', '?')}** (không Clash).",
                                     color=CLASH_ROUND_COLOR))
            out.extend(_build_on_use_embeds(scene))
        if cfx and not scene.get("hit_only"):
            out.append(discord.Embed(title=f"📜 {skill} — Clash", description="\n".join(f"• {x}" for x in cfx)[:3900],
                                     color=CLASH_ROUND_COLOR))
        running, shown = 0, 0
        for i, c in enumerate(coins, 1):
            dmg = c.get("dmg_shown", c.get("damage", 0))
            running += dmg
            fx, wk = c.get("hit_fx") or [], c.get("weapon_key")
            if not fx and not wk and not every:
                continue
            if shown >= _HIT_EMBED_MAX:
                continue
            shown += 1
            unb = c.get("coin_type") == "unbreakable"
            face = ("🔴" if c.get("heads") else "🟤") if unb else ("🟡" if c.get("heads") else "⚫")
            wn = _names.get(wk, "") if wk else ""
            head = f"⬢{i} {face} Xu {c.get('coin_index', 0) + 1}" + (f" — 🗡️ {wn}" if wn else "")
            tgt = f" → **{c['target_name']}**" if c.get("target_name") else ""
            dt = f" {_DAMAGE_EMOJI.get(c['damage_type'], '')}" if c.get("damage_type") else ""
            crit = " 💥**CRIT**" if c.get("crit") else ""
            body = f"Power `{c.get('final_power', '?')}` → **{dmg}**{tgt}{dt}{crit} · TOTAL **{running}**"
            if fx:
                body += "\n" + "\n".join(f"• {x}" for x in fx)
            e = discord.Embed(title=head, description=body[:3900], color=CLASH_ROUND_COLOR)
            _img = _wurl(wk, skill) if wk else ""
            if not _img and not wk:   # 🌸 Don không có vũ khí: ảnh embed On Hit = ảnh/clip thẻ skill đang dùng (don_kit.SKILL_IMG)
                try:
                    from data import don_kit as _dk
                    _img = _dk.skill_image(skill)
                except Exception:
                    _img = ""
            if not _img and every:   # 👥 không có clip riêng -> ảnh của chính đòn đánh đó
                _img = (scene.get("pose_images") or {}).get(who) or scene.get(f"actor_{side}_image") or ""
            if _img:
                e.set_image(url=_img)
            e.set_footer(text=f"{who} · {skill}")
            out.append(e)
        if shown >= _HIT_EMBED_MAX and sum(1 for c in coins if every or c.get("hit_fx") or c.get("weapon_key")) > _HIT_EMBED_MAX:
            out.append(discord.Embed(description=f"… (+{sum(1 for c in coins if every or c.get('hit_fx') or c.get('weapon_key')) - _HIT_EMBED_MAX} lần tung nữa) · TỔNG **{running}**",
                                     color=CLASH_ROUND_COLOR))
    return out


class _QuoteEmbed(discord.Embed):
    """Embed thoại E.G.O: _send_result_embeds() thấy lớp này thì gửi 1 tin rồi SỬA dần, mỗi `quote_delay` giây hiện thêm 1 câu
    (kèm file lồng tiếng `audio` nếu có). Là Embed bình thường nên mọi chỗ khác cứ coi như 1 embed."""
    __slots__ = ("quote_lines", "quote_delay", "audio", "accumulate", "heading")


def _ego_quote_embed(eq: dict, name: str = "") -> "_QuoteEmbed":
    e = _QuoteEmbed(title=f"💬 {name}" if name else "💬", description="", color=CLASH_SELF_COLOR)
    e.quote_lines = list(eq.get("lines") or [])
    e.quote_delay = float(eq.get("delay", 3.0))
    e.audio = (eq.get("audio") or "").strip()
    e.accumulate = bool(eq.get("accumulate", False))
    e.heading = eq.get("heading", "##")
    return e


def _ego_intro_embeds(scene: dict) -> list[discord.Embed]:
    """Mở màn E.G.O QoH: embed IDLE (tụ lực) -> embed thoại (từng câu, delay ~3s). Sau đó nơi gọi nối embed tung xu / ảnh E.G.O."""
    out: list[discord.Embed] = []
    _idle = scene.get("idle_embed_a")
    if _idle and _idle.get("image_url"):
        _ie = discord.Embed(title=_idle.get("title") or "…", description=_idle.get("description") or "", color=CLASH_SELF_COLOR)
        _ie.set_image(url=_idle["image_url"])
        out.append(_ie)
        _eq = scene.get("ego_quote")
        if _eq and _eq.get("lines"):
            out.append(_ego_quote_embed(_eq))
    return out


def _build_ego_cast_embeds(scene: dict) -> list[discord.Embed]:
    """E.G.O QoH đánh MỘT CHIỀU (không có vòng Clash): idle -> thoại -> ảnh E.G.O đánh ra + dòng kết quả."""
    embeds = _ego_intro_embeds(scene)
    final = discord.Embed(title=scene.get("action_name") or "E.G.O", description="\n".join(scene.get("ego_lines") or []), color=CLASH_SELF_COLOR)
    if scene.get("final_image_a"):
        final.set_image(url=scene["final_image_a"])
    embeds.append(final)
    return embeds


def _build_clash_round_embeds_v2(scene: dict) -> list[discord.Embed]:
    """Embed Clash theo engine v2 — ĐÚNG 1 EMBED MỖI VÒNG (thay 3 embed/cặp xu cũ):
        - Hàng xu 2 bên: 🟡 ngửa, ⚫ sấp, 🔴/🟤 Unbreakable ngửa/sấp, ❌ vừa vỡ, 💢 Unbreakable
          vừa nứt, ▫️ xu đã mất.
        - Final Power 2 bên + bên ăn vòng + số xu còn lại. Ảnh = tư thế Clash của bên ăn vòng.
    Sau các vòng: 1 embed kết quả (ai thắng, bao nhiêu vòng, +3%/vòng) kèm sát thương TỪNG
    XU của pha đánh một chiều (bên thắng tung lại xu; bên thua chỉ còn xu Unbreakable nứt).
    Clash dài (> CLASH_V2_MAX_SHOWN_ROUNDS vòng) được rút gọn để khỏi spam/rate-limit."""
    rounds = scene.get("rounds") or []
    if scene.get("hit_only"):   # đánh một chiều: không có vòng Clash, chỉ embed từng xu (vũ khí/On Hit)
        return _build_coin_hit_embeds(scene)
    if not rounds:
        return []
    name_a, name_b = scene.get("actor_a_name", "A"), scene.get("actor_b_name", "B")
    image_a, image_b = scene.get("actor_a_image"), scene.get("actor_b_image")
    slots = scene.get("slots") or {}
    types_a = [s["coin_type"] for s in slots.get("a", [])]
    types_b = [s["coin_type"] for s in slots.get("b", [])]
    total_a, total_b = len(types_a), len(types_b)
    action_name = scene.get("action_name", "Clash")

    if len(rounds) > CLASH_V2_MAX_SHOWN_ROUNDS:
        shown = list(rounds[:3]) + [None] + list(rounds[-2:])
    else:
        shown = list(rounds)

    def cracked_idx(r, side):
        ck = r.get("cracked")
        if not ck:
            return None, False
        for item in (ck if isinstance(ck, list) else [ck]):
            if item["side"] == side:
                return item["coin_index"], item["kept"]
        return None, False

    embeds: list[discord.Embed] = []
    for r in shown:
        if r is None:
            skipped = len(rounds) - 5
            embeds.append(discord.Embed(
                title="⏩ Clash kéo dài…",
                description=f"Gộp **{skipped}** vòng ở giữa (mỗi vòng bên thấp hơn vỡ 1 xu hoặc hoà tung lại).",
                color=CLASH_ROUND_COLOR,
            ))
            continue
        ia, ka = cracked_idx(r, "a")
        ib, kb = cracked_idx(r, "b")
        row_a = _coin_row(r["a"]["flips"], types_a, r["a"]["coin_indexes"], total_a, broken_index=ia, kept=ka)
        row_b = _coin_row(r["b"]["flips"], types_b, r["b"]["coin_indexes"], total_b, broken_index=ib, kept=kb)
        pa, pb = r["a"]["power"], r["b"]["power"]
        if r["result"] == "a":
            verdict = f"💥 **{name_a}** ăn vòng — xu của **{name_b}** {'nứt (Unbreakable)' if kb else 'vỡ'}!"
            color, win_img, lose_img = CLASH_SELF_COLOR, image_a, _hurt_image(scene.get("actor_b_id_key"), image_b, scene.get("hurt_image_b"))
        elif r["result"] == "b":
            verdict = f"💥 **{name_b}** ăn vòng — xu của **{name_a}** {'nứt (Unbreakable)' if ka else 'vỡ'}!"
            color, win_img, lose_img = CLASH_OPPONENT_COLOR, image_b, _hurt_image(scene.get("actor_a_id_key"), image_a, scene.get("hurt_image_a"))
        else:
            verdict = "🔁 Hoà Power — không ai mất xu, tung lại!"
            color, win_img, lose_img = CLASH_ROUND_COLOR, None, None
        e = discord.Embed(title=f"⚔️ {action_name} — Vòng {r['round']}", description=verdict, color=color)
        e.add_field(name=f"{name_a}", value=f"{row_a}\nPower **{pa}** ({r['a']['heads']} ngửa){_profile_line(scene.get('profile_a'))}", inline=True)
        e.add_field(name=f"{name_b}", value=f"{row_b}\nPower **{pb}** ({r['b']['heads']} ngửa){_profile_line(scene.get('profile_b'))}", inline=True)
        if win_img:
            e.set_image(url=win_img)
        if lose_img:
            e.set_thumbnail(url=lose_img)
        e.set_footer(text=f"🪙 Còn xu — {name_a}: {r['alive_after']['a']}/{total_a} · {name_b}: {r['alive_after']['b']}/{total_b}")
        embeds.append(e)

    # ---- Kết quả ----
    winner = scene.get("winner")
    clash_count = scene.get("clash_count", len(rounds))
    bonus_pct = round(clash_count * 3)
    if scene.get("cancelled"):
        desc = f"⛔ **CLASH BỊ HUỶ** sau {clash_count} vòng — cả hai skill đều không được dùng."
    elif winner == "a":
        desc = f"🏆 **{name_a}** THẮNG CLASH sau **{clash_count}** vòng! (+{bonus_pct}% sát thương từ số vòng Clash)"
    elif winner == "b":
        desc = f"🏆 **{name_b}** THẮNG CLASH sau **{clash_count}** vòng! (+{bonus_pct}% sát thương từ số vòng Clash)"
    else:
        desc = "⚖️ **HOÀ CLASH!** Hai bên cùng hết xu — triệt tiêu lẫn nhau."
    final = discord.Embed(title=f"⚔️ Kết Quả Chung Cuộc: {name_a} vs {name_b}", description=desc, color=CLASH_ROUND_COLOR)
    attacks = scene.get("attacks") or {}
    for side, nm in (("a", name_a), ("b", name_b)):
        if attacks.get(side):
            who = "tung lại xu" if side == winner else "xu Unbreakable nứt đánh trả"
            for _ci, _chunk in enumerate(_clash_v2_attack_chunks(attacks[side])):
                final.add_field(name=(f"🎲 {nm} — {who}" if _ci == 0 else "\u200b"), value=_chunk, inline=False)
    if scene.get("spread_total"):   # 🕷️ TOTAL gộp: mục tiêu chính (Clash) + các mục tiêu đánh lan
        _main = sum((attacks.get(sd) or {}).get("total_damage", 0) for sd in ("a", "b") if sd == winner)
        final.add_field(name="🎯 TOTAL (cả mục tiêu đánh lan)", value=f"Mục tiêu chính **{_main}** + đánh lan **{scene['spread_total']}** = **{_main + scene['spread_total']}**", inline=False)
    for _sn, _sp in (scene.get("stagger") or []):   # 💫 banner STAGGER (như video): mục tiêu vừa xuyên mốc Stagger
        final.add_field(name="💫 STAGGER!", value=f"**{_sn}** tụt dưới **{_sp}%** HP — bị Choáng!", inline=False)
    for side, nm in (("a", name_a), ("b", name_b)):
        _rest = _remaining_effect_lines(scene, side)   # On Use + dòng theo xu đã có embed riêng nên không lặp ở đây
        if _rest:
            final.add_field(name=f"📜 Hiệu ứng skill — {nm}", value=_clash_v2_effect_lines(_rest), inline=False)
    if action_name == "Block" and winner == "b":
        final.add_field(name="🛡️", value=f"**{name_b}** đỡ thành công — còn {scene.get('remaining_b', 0)} xu.", inline=False)
    if "actor_a_hp" in scene:
        final.add_field(name=f"❤️ {name_a}", value=_clash_actor_snapshot_line(
            scene.get("actor_a_hp", 0), scene.get("actor_a_max_hp", 0), scene.get("actor_a_sanity", 0),
            scene.get("actor_a_status"), scene.get("actor_a_id_key")), inline=True)
    if "actor_b_hp" in scene:
        final.add_field(name=f"❤️ {name_b}", value=_clash_actor_snapshot_line(
            scene.get("actor_b_hp", 0), scene.get("actor_b_max_hp", 0), scene.get("actor_b_sanity", 0),
            scene.get("actor_b_status"), scene.get("actor_b_id_key")), inline=True)
    win_img = image_a if winner == "a" else image_b if winner == "b" else None
    if winner in ("a", "b"):
        loser = "b" if winner == "a" else "a"
        # Bên thắng có đánh (tung lại xu / Counter) -> ảnh Skill; phòng thủ thắng không phản đòn -> giữ
        # ảnh Evade/Deflect (image_a/b đã là evade_image_url / block_image_url của bên phòng thủ).
        if attacks.get(winner):
            win_img = _skill_pose_image(scene.get(f"actor_{winner}_id_key"),
                                        (scene.get(f"profile_{winner}") or {}).get("name"), win_img,
                                        bool(scene.get(f"rien_shin_{winner}")))
            if scene.get(f"final_image_{winner}"):   # ảnh riêng cho embed tung lại xu (VD E.G.O QoH: idle ở các vòng -> ảnh E.G.O ở đây)
                win_img = scene[f"final_image_{winner}"]
        if attacks.get(winner):  # bên thua thật sự nhận sát thương -> ảnh nhận sát thương ở ô nhỏ
            _hurt = _hurt_image(scene.get(f"actor_{loser}_id_key"), image_b if loser == "b" else image_a, scene.get(f"hurt_image_{loser}"))
            if _hurt:
                final.set_thumbnail(url=_hurt)
    if win_img:
        final.set_image(url=win_img)
    final.set_footer(text=f"🪙 Xu ban đầu — {name_a}: {total_a} · {name_b}: {total_b}")
    if winner == "a":   # E.G.O QoH: sau các vòng Clash, TRƯỚC embed tung lại xu: IDLE -> thoại từng câu (delay ~3s)
        embeds.extend(_ego_intro_embeds(scene))
    embeds.append(final)
    embeds.extend(_build_coin_hit_embeds(scene))   # 🗡️ embed On Hit / vũ khí theo từng xu
    embeds[0:0] = _build_on_use_embeds(scene)       # 📜 On Use: embed riêng, đứng ĐẦU (trước các vòng Clash)
    return embeds


# ⚔️🎬 TỈ LỆ "VÀO CẢNH" CLASH round-by-round khi Dungeon có TỪ 2 NGƯỜI trở lên trong
# team — đúng tinh thần game gốc Limbus Company: đánh Team thường resolve nhanh gọn
# theo lượt, chỉ THỈNH THOẢNG mới "cắt cảnh" vào 1 pha Clash chi tiết kiểu 1vs1 (lật
# từng Coin) để không spam embed liên tục khi đông người. Đi Solo (1 mình) thì LUÔN
# vào cảnh chi tiết — không có ai để "spam" cả, và người chơi solo cần theo dõi sát
# round-by-round hơn (không có đồng đội bù thông tin qua field Tổ Đội/Kẻ Địch).
#
# ⚡ GỘP VỚI core/dungeon_battle.py — trước đây module này tự roll riêng bằng hằng số
# TEAM_CLASH_SCENE_CHANCE cục bộ (0.25), TRÙNG giá trị nhưng TÁCH RIÊNG khỏi
# core/coinflip.py::TEAM_CLASH_SPLIT_SCENE_CHANCE (cũng 0.25) mà dungeon_battle.py
# đang dùng cho 1 mục đích khác (tách cảnh theo Ô hành động — is_solo = đủ 12 ô mở
# khoá). Từ bản sửa này, _maybe_build_clash_round_embeds() gọi THẲNG
# roll_team_split_scene() — CHỈ CÒN 1 NGUỒN 25% DUY NHẤT cho toàn bộ tỉ lệ "vào cảnh"
# Clash của cả PvE/Dungeon, tránh 2 hằng số độc lập dễ lệch nhau khi sau này có ai
# chỉnh 1 trong 2 chỗ mà quên chỗ còn lại. Hằng số cũ TEAM_CLASH_SCENE_CHANCE ĐÃ XOÁ —
# nếu có chỗ nào khác lỡ còn import tên cũ, sẽ báo lỗi NameError rõ ràng ngay lúc
# import thay vì âm thầm chạy sai.


def _scene_always_shows_coins(scene: dict) -> bool:
    """Scene engine v2 mà người chơi LUÔN muốn thấy từng xu dù đi team: đòn một chiều có hiệu ứng từng xu (hit_only),
    skill của Rien/Don, hoặc skill đánh tuần tự kiểu Furioso (data/atk_weight.py::ATK_MODE)."""
    if scene.get("engine") != "v2":
        return False
    if scene.get("hit_only"):
        return True
    try:
        from data import rien_kit as _rk, don_kit as _dk
        from data.atk_weight import ATK_MODE, MODE_SEQUENTIAL
        names = {(scene.get("profile_a") or {}).get("name"), (scene.get("profile_b") or {}).get("name"), scene.get("action_name")}
        names.discard(None)
        return bool(names & (set(_rk.all_names()) | set(_dk.ALL))) or any(ATK_MODE.get(n) == MODE_SEQUENTIAL for n in names)
    except Exception:
        return False


def _maybe_build_clash_round_embeds(outcome: dict, game) -> list[discord.Embed]:
    """Wrapper quanh _build_clash_round_embeds() — áp tỉ lệ "vào cảnh" theo SỐ NGƯỜI
    thật đang có trong `game.players` (KHÔNG phải số quái), dùng CHUNG
    core.coinflip.roll_team_split_scene() với core/dungeon_battle.py (xem ghi chú
    TEAM_CLASH_SPLIT_SCENE_CHANCE ở trên):
        - Solo (đi 1 mình, len(game.players) == 1) -> LUÔN dựng đủ embed round-by-round
          (giống PvP, luôn coi là "solo" vì PvP chỉ có 1vs1).
        - Team (2+ người) -> roll 1 lần DUY NHẤT cho CẢ LƯỢT (không roll riêng từng
          Clash trong cùng 1 lượt — tránh cảnh lượt có 3 Clash mà cái vào cảnh cái
          không, rối mắt); trượt thì trả về [] — diễn biến Clash lượt đó vẫn có trong
          "logs" (đã gộp vào embed "Kết Quả Lượt" chính qua desc_parts), chỉ KHÔNG có
          phần cắt cảnh chi tiết từng Coin.

    Không có Clash nào trong lượt (outcome["clash_scenes"] rỗng) -> luôn trả về []
    ngay từ đầu, không cần roll gì cả."""
    scenes = outcome.get("clash_scenes", [])
    if not scenes:
        return []
    is_solo = len(game.players) <= 1
    if roll_team_split_scene(is_solo):
        return _build_clash_round_embeds(scenes)
    # Team trượt "vào cảnh": skill NHIỀU XU (Furioso-Replica/Rien/Don/Atk Weight...) vẫn LUÔN hiện embed TỪNG XU
    # (không hiện các vòng Clash để khỏi spam) — kể cả đòn của đồng đội.
    out: list[discord.Embed] = []
    for sc in scenes:
        if sc.get("ego_cast"):   # E.G.O QoH luôn chiếu đủ cutscene (idle -> thoại -> ảnh E.G.O), dù đi team
            out.extend(_build_ego_cast_embeds(sc))
        elif sc.get("ego_quote"):
            out.extend(_build_clash_round_embeds_v2(sc))
        elif _scene_always_shows_coins(sc):
            out.extend(_build_clash_round_embeds_v2(sc) if sc.get("hit_only") else _build_coin_hit_embeds(sc))
    return out


ACTION_LOG_COLOR = 0x2C2F33  # xám trung tính — cùng tông "Kết Quả Lượt" cũ, không giành
                              # màu với các embed sự kiện đặc biệt khác (Araya/Dihui/Saikai...)


def _build_action_log_embeds(groups: list) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI actor (player/quái) VỪA hành động trong lượt — xem
    core/dungeon_battle.py::resolve_turn() -> outcome["action_log_groups"] (đánh dấu
    ranh giới qua `action_boundaries`, KHÔNG đổi cấu trúc "logs" gốc). Đây là bản
    "tách embed kiểu 1v1" theo đề xuất của team (thay vì gộp CẢ LƯỢT vào 1 embed to,
    mỗi actor giờ có 1 embed riêng dễ theo dõi hơn khi đánh nhiều Quái/nhiều đồng đội
    cùng lúc — xem lịch sử thảo luận kênh dev).

    ⚠️ CHỈ áp dụng cho Dungeon (core/dungeon_battle.py) — PvP (core/battle.py) LUÔN
    đúng 1 đối 1 nên KHÔNG cần tách, resolve_turn() của battle.py KHÔNG trả về
    "action_log_groups" (outcome.get(..., []) ở nơi gọi tự rơi về [] an toàn, không
    cần sửa gì thêm cho nhánh PvP).

    Trả về [] nếu không có group nào (VD toàn bộ đội hình chỉ AFK/Freeze cả lượt,
    hoặc mọi group đều rỗng đã bị resolve_turn() tự lọc bỏ)."""
    embeds = []
    for grp in groups:
        actor_name = grp.get("actor_name", "???")
        lines = grp.get("lines") or []
        if not lines:
            continue
        embed = discord.Embed(
            title=f"⚔️ {actor_name}",
            description="\n".join(lines),
            # 🎨 BƯỚC 6 — màu riêng theo kết quả (thắng/thua/hoà Clash, Stagger...) do
            # core/dungeon_battle.py::resolve_turn() tự tính sẵn (đọc lại text log, xem
            # docstring _group_visuals() ở đó) — fallback ACTION_LOG_COLOR nếu group
            # KHÔNG mang "color" (VD group đến từ core/battle.py/PvP tương lai, hoặc
            # dữ liệu cũ trước bản cập nhật này).
            color=grp.get("color", ACTION_LOG_COLOR),
        )
        # 🖼️ Ảnh chính — tư thế tấn công/Clash của ĐÚNG Identity/Quái vừa hành động
        # (identity.clash_image_url nếu lượt này có Clash, ngược lại attack_image_url —
        # xem _group_visuals()). Không có (identity lạ/tra không ra) -> bỏ qua, KHÔNG
        # dùng ảnh placeholder giả để tránh hiện sai Identity.
        if grp.get("image_url"):
            embed.set_image(url=grp["image_url"])
        # 🖼️ Thumbnail — chân dung nhỏ góc phải, giúp phân biệt nhanh actor nào đang
        # "nói" trong embed này khi cuộn qua nhiều embed liên tiếp cùng lượt.
        if grp.get("thumbnail_url"):
            embed.set_thumbnail(url=grp["thumbnail_url"])
        # 📋 Footer — số Lượt + tên actor (kèm nhãn ⚔️ Clash nếu có), giúp phân biệt
        # embed này thuộc lượt nào khi xem lại lịch sử kênh.
        if grp.get("footer_text"):
            embed.set_footer(text=grp["footer_text"])
        embeds.append(embed)
    return embeds


SHIN_TRIGGER_COLOR = 0x5DADE2   # 👁️ xanh dương lạnh — khớp cảm giác "luôn thấy trước, luôn max"
MANG_TRIGGER_COLOR = 0xC0392B   # 👹 đỏ — khớp COLOR_RESULT, cảm giác "chí mạng"
POISE_TRIGGER_COLOR = 0xF39C12  # 🏹 cam vàng — khớp màu dây cung/mũi tên, cảm giác "căng rồi buông"


def _build_coin_trigger_embeds(shin_events: list, mang_events: list, poise_events: list | None = None) -> list[discord.Embed]:
    """1 embed RIÊNG cho MỖI lần Shin (心) roll ra giá trị TỐI ĐA, Mang (望) tiêu 1
    stack để x2 dmg, HOẶC Poise (🏹, xem core/models.py::roll_poise_crit()) "Nổ" trong
    lượt vừa resolve (outcome["shin_triggers"]/outcome["mang_triggers"]/
    outcome["poise_triggers"], xem core/battle.py + core/dungeon_battle.py::
    _record_coin_trigger()) — bố cục giống hệt _build_angelica_weapon_pull_embeds()/
    _build_execute_chain_embeds() (title ngắn + ảnh chính to), thay vì để những hiệu
    ứng này chìm vào 1 dòng log chung hoặc chỉ hiện số stack thụ động ở field trạng
    thái. Poise KHÔNG hard-code riêng cho Shi Faust — hàm này chỉ đọc `poise_events`
    do engine gửi lên, id nào cũng render được miễn có event.

    Ảnh mỗi embed LUÔN là ảnh EGO/idle chính của CHÍNH chủ stack (`event["image_url"]`,
    đã gán sẵn = `identity.image_url` ở tầng engine) — đúng yêu cầu "embed lấy url ego".

    Thứ tự: Shin -> Mang -> Poise nếu cùng lượt có nhiều loại (thứ tự roll_attack()/
    roll_skill() cũng luôn tính Shin trước, rồi Poise, rồi Mang sau cùng — nhưng thứ tự
    HIỂN THỊ embed cố tình giữ Poise ở cuối để không xáo trộn layout cũ khi thêm loại
    mới). Trả về [] nếu lượt này không có trigger nào."""
    embeds = []
    for evt in shin_events:
        embed = discord.Embed(
            title=evt.get("title") or "👁️ Shin (心) Kích Hoạt!",
            description=evt.get("description") or (
                f"**{evt['name']}** {evt['action_label']} trong lúc Shin còn hiệu lực — "
                f"buộc roll ra giá trị **TỐI ĐA**, gây **{evt['dmg']}** sát thương!"
            ),
            color=SHIN_TRIGGER_COLOR,
        )
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    for evt in mang_events:
        embed = discord.Embed(
            title="👹 Mang (望) — CHÍ MẠNG!",
            description=(
                f"**{evt['name']}** {evt['action_label']}, tiêu 1 stack Mang — sát thương "
                f"nhân đôi thành **{evt['dmg']}**!"
            ),
            color=MANG_TRIGGER_COLOR,
        )
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    for evt in (poise_events or []):
        embed = discord.Embed(
            title="🏹 Poise — NỔ!",
            description=(
                f"**{evt['name']}** {evt['action_label']} — Stack Poise tích lũy vừa **Nổ**, "
                f"gây **{evt['dmg']}** sát thương! Poise tích lại từ đầu."
            ),
            color=POISE_TRIGGER_COLOR,
        )
        if evt.get("image_url"):
            embed.set_image(url=evt["image_url"])
        embeds.append(embed)
    return embeds


def _is_admin_or_owner():
    """Check dùng cho lệnh Admin/Owner-only (VD /skill_flashback) — CHO PHÉP cả 2:
    (a) Administrator của server hiện tại, HOẶC (b) Owner của chính con bot (xem
    config.py -> CREATOR_ID / commands.Bot tự nhận diện qua application info), khác với
    các lệnh [ADMIN] khác trong file này (chỉ dùng @commands.has_permissions(administrator=True))
    vì lệnh này còn cần dùng được ở DM/test ngoài server nơi Owner không có "administrator"
    permission (không có khái niệm server permission trong DM)."""
    async def predicate(ctx: commands.Context) -> bool:
        if await ctx.bot.is_owner(ctx.author):
            return True
        if isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator:
            return True
        raise commands.CheckFailure("❌ Lệnh này chỉ dành cho Admin server hoặc Owner bot!")
    return commands.check(predicate)


class CombatCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        if not hasattr(bot, "skip_flashback_channels"):
            bot.skip_flashback_channels = set()  # {channel_id} — Admin dùng /skip_flashback
            # để đánh dấu 1 kênh sẽ BỎ QUA đúng 1 lần cutscene Hồi Ức Angelica/The Black
            # Silence kế tiếp — xem /skip_flashback + _play_angelica_death_flashback().
            # ⚠️ Cutscene này KHÔNG cần team có cả Roland/The Black Silence lẫn Angelica
            # mới trigger — nó phát mỗi khi identity "angelica" TỬ VONG, áp dụng chung
            # cho CẢ PvP (kể cả World Corrosion Battle, vật thể Ăn Mòn <-> người thường)
            # LẪN Dungeon, xem docstring _send_result_embeds()/_play_angelica_death_flashback().

    @property
    def player_equips(self) -> dict: return self.bot.player_equips

    # ---------- 👥 Dungeon nhiều ID: lệnh của người chơi áp lên ID đang thao tác ----------
    UNIT_COMMANDS = frozenset({"attack", "focus", "clash", "block", "evade", "skill", "ego", "awaken", "prescript",
                               "endturn", "slots", "aim", "cover", "check", "nham", "result"})

    async def cog_before_invoke(self, ctx: commands.Context):
        run = getattr(self.bot, "active_dungeons", {}).get(ctx.channel.id)
        if run is None or getattr(run, "multi_owner", None) != ctx.author.id:
            return
        if ctx.command is None or ctx.command.name not in self.UNIT_COMMANDS:
            return
        uid = multi_id.current_unit(run)
        ctx.multi_unit = uid
        ctx.author = multi_id.ActorProxy(ctx.author, uid, run.players[uid]["name"])

    async def cog_after_invoke(self, ctx: commands.Context):
        uid = getattr(ctx, "multi_unit", None)
        run = getattr(self.bot, "active_dungeons", {}).get(ctx.channel.id)
        if uid is None or run is None or uid not in run.players or ctx.command_failed:
            return
        if ctx.command.name in ("slots", "check", "result", "prescript"):
            return
        nxt = multi_id.current_unit(run)
        if nxt != uid and multi_id.needs_input(run, nxt):
            await ctx.send(f"➡️ Tiếp theo: **{run.players[nxt]['name']}** ({run.slots_remaining(nxt)} Ô).")

    def find_battle(self, channel_id: int, user_id: int):
        for key, battle in self.bot.active_battles.items():
            if key[0] == channel_id and user_id in key[1]: return "pvp", key, battle
        if hasattr(self.bot, 'active_dungeons'):
            dungeon = self.bot.active_dungeons.get(channel_id)
            if dungeon and user_id in dungeon.players: return "pve", channel_id, dungeon
        return None, None, None

    async def _room_lobby_locked(self, ctx: commands.Context, mode: str, key) -> bool:
        """Chặn lệnh combat PvE (attack/focus/clash/block/evade/skill/ego) nếu đang có
        1 sảnh chờ Room (core/dungeon_rooms_ui.py::send_floor_room_lobby()) MỞ SẴN ở
        kênh này mà đội CHƯA bấm trúng 1 Room loại Combat (state["combat_revealed"]
        vẫn False) — trước bản fix này, KHÔNG có chỗ nào trong toàn bộ combat.py kiểm
        tra cờ `combat_revealed`, nên quái Tầng mới (đã tự auto-spawn sẵn trong
        game.enemies ngay lúc dungeon_battle.py::resolve_turn() dọn xong Tầng cũ, xem
        docstring dungeon_rooms_ui.py mục "PHẠM VI TÍCH HỢP") vẫn ăn đòn bình thường
        dù người chơi chưa hề bấm Room nào — sảnh chờ chỉ là hình thức, không thực sự
        khoá được gì. Trả về True (ĐÃ chặn, đã tự gửi thông báo) nếu cần dừng lệnh lại,
        False nếu được phép đi tiếp bình thường.

        CHỈ áp dụng cho `mode == "pve"` — PvP (`bot.active_battles`) không liên quan gì
        tới hệ Room Tầng Dungeon, `key` lúc đó là tuple (channel_id, {2 user_id}) chứ
        không phải channel_id nên tra `dungeon_room_state` theo key đó chắc chắn miss,
        an toàn để bỏ qua check sớm cho nhánh PvP thay vì tốn 1 lần tra dict thừa."""
        if mode != "pve":
            return False
        run = getattr(self.bot, "active_dungeons", {}).get(key)
        if run is not None and (getattr(run, "shop", None) or getattr(run, "interlude", False)):
            await ctx.send("🛒 Đội đang ở giữa 2 Tầng (chọn Gift/Pack/Shop) — xong rồi mới ra đòn được. "
                           "Nút Shop bị mất thì gõ `!dshop`.", ephemeral=True)
            return True
        state = getattr(self.bot, "dungeon_room_state", {}).get(key)
        if state is not None and not state.get("combat_revealed", False):
            await ctx.send(
                "🚪 Đội vẫn đang ở **sảnh chờ Tầng** — hãy bấm chọn 1 Room (⚔️/❔/🕯️) "
                "trước khi có thể ra đòn!",
                ephemeral=True,
            )
            return True
        return False

    def find_battle_for_admin_target(self, channel_id: int, member: discord.Member = None):
        """Bản dành RIÊNG cho lệnh Admin roleplay (`/battle_shoot`) — KHÔNG bắt buộc
        chính Admin gọi lệnh phải đang là người chơi trong trận (khác find_battle() ở
        trên, dùng cho lệnh của người chơi thường tự thao tác trận của chính họ).

        - Có chỉ định `member` (đang nhắm 1 người) -> quét TOÀN BỘ trận PvP/Dungeon
          đang diễn ra trên CẢ SERVER (mọi kênh, không chỉ riêng `channel_id`), tìm
          ĐÚNG trận mà `member.id` đang là 1 người chơi trong đó — Admin đứng ngoài
          bắn roleplay 1 người đang đấu ở kênh khác (hoặc Admin không hề tham chiến)
          vẫn tìm thấy trận đúng, không bị chặn oan bởi "không có trận nào đang diễn
          ra" chỉ vì bản thân Admin không phải người chơi trong đó.
        - KHÔNG chỉ định `member` (đang nhắm Quái qua `enemy`) -> chỉ tìm Dungeon ĐÚNG
          `channel_id` hiện tại — Quái gắn liền với 1 phiên Dungeon cụ thể tại 1 kênh,
          không có khái niệm "Quái toàn server" để quét chéo kênh như người chơi."""
        if member is not None:
            for key, battle in self.bot.active_battles.items():
                if member.id in key[1]:
                    return "pvp", key, battle
            if hasattr(self.bot, 'active_dungeons'):
                for ch_id, dungeon in self.bot.active_dungeons.items():
                    if member.id in dungeon.players:
                        return "pve", ch_id, dungeon
            return None, None, None

        if hasattr(self.bot, 'active_dungeons'):
            dungeon = self.bot.active_dungeons.get(channel_id)
            if dungeon:
                return "pve", channel_id, dungeon
        return None, None, None

    # ---------------------------------------------------------------
    # ☣️ WORLD CORROSION BATTLE — tiện ích role AN TOÀN (bản rút gọn của
    # cogs/apocalypse.py::ApocalypseCog._try_add_role/_try_remove_role, tách riêng ở
    # đây để CombatCog không phải phụ thuộc ngược vào 1 instance Cog khác) + kiểm tra
    # tư cách Fixer + hàm xử lý kết quả trận đấu Ăn Mòn thật. Xem docstring
    # _resolve_world_corrosion_battle() bên dưới để biết toàn bộ luồng.
    # ---------------------------------------------------------------
    async def _try_add_role(self, member: discord.Member, role_id: int) -> bool:
        if not role_id:
            return False
        role = member.guild.get_role(role_id)
        if role is None or role in member.roles:
            return False
        try:
            await member.add_roles(role, reason="Tự động — World Corrosion Battle")
            return True
        except (discord.Forbidden, discord.HTTPException):
            return False

    async def _try_remove_role(self, member: discord.Member, role_id: int) -> bool:
        if not role_id:
            return False
        role = member.guild.get_role(role_id)
        if role is None or role not in member.roles:
            return False
        try:
            await member.remove_roles(role, reason="Tự động — World Corrosion Battle")
            return True
        except (discord.Forbidden, discord.HTTPException):
            return False

    def _is_fixer_qualified(self, member: discord.Member) -> bool:
        """True nếu member ĐỦ TƯ CÁCH Fixer để 1 lượt thắng của họ được tính là 'hạ gục
        THẬT' 1 người đang Ăn Mòn (mở khoá đếm ngược respawn/`/pray` — xem
        _resolve_world_corrosion_battle()). Người thắng KHÔNG đủ tư cách này vẫn thắng
        trận bình thường, chỉ là KHÔNG có tác dụng gì lên trạng thái Ăn Mòn của đối
        thủ. Kiểm tra qua NHIỀU nguồn (không chỉ role Discord) vì:
            - config.FIXER_ROLE_ID / config.FIXER_OFFICE_ROLE_ID có thể ĐANG ĐỂ TRỐNG
              (0) hoặc Admin chưa xếp đúng thứ bậc role -> auto-gán role có thể đã âm
              thầm thất bại dù người chơi THẬT SỰ đã đạt Chứng Chỉ Fixer.
            - bot.fixer_certificates / is_color_fixer() là dữ liệu GỐC, đáng tin hơn
              role Discord (chỉ là hình thức hiển thị đi kèm)."""
        role_ids = {r.id for r in member.roles}
        fixer_role_id = gcfg.get_role_id(self.bot, member.guild.id, "fixer")
        fixer_office_role_id = gcfg.get_role_id(self.bot, member.guild.id, "fixer_office")
        if fixer_role_id and fixer_role_id in role_ids:
            return True
        if fixer_office_role_id and fixer_office_role_id in role_ids:
            return True
        if member.id in getattr(self.bot, "fixer_certificates", {}):
            return True
        if is_color_fixer(self.bot, member.id):
            return True
        return False

    async def _resolve_world_corrosion_battle(self, ctx: commands.Context, game, winner_id: int) -> list[str]:
        """Xử lý kết quả THẬT của 1 World Corrosion Battle (game.world_corrosion_mode=True,
        gán lúc khởi tạo qua _try_start_world_pvp() khi 1 trong 2 bên đang Ăn Mòn) VỪA
        kết thúc ở `/result` — winner_id đã được xác định. Trả về list dòng text để hiện
        trong embed kết quả (rỗng nếu không có gì đáng báo, VD cả 2 bên đều bình thường).

        2 nhánh xử lý ĐỘC LẬP (cả 2 có thể cùng xảy ra nếu hiếm gặp 2 người đang Ăn Mòn
        đánh nhau):

        1. Bên THUA đang Ăn Mòn (CorrosionState.is_corrupted=True) — CHỈ Fixer đủ tư
           cách (_is_fixer_qualified()) mới có tác dụng gì lên trạng thái Ăn Mòn của họ.
           Người thắng KHÔNG phải Fixer -> chỉ là 1 trận PvP thường, không đụng gì.
           Fixer đủ tư cách hạ gục -> xem register_fixer_kill(): lần ĐẦU TIÊN của đợt Ăn
           Mòn này LUÔN được tha chắc chắn (KHÔNG roll %, chưa tính chết thật, không trừ
           Sinh Mệnh Tuần) — 1 "cơ hội thanh tẩy". Lần THỨ HAI trở đi (qua BẤT KỲ lệnh
           attack/focus/skill nào, kể cả ở 1 trận World Corrosion Battle KHÁC hẳn diễn
           ra sau đó) mới tính CHẾT THẬT: mark_corrupted_death() (đếm 7 ngày/mở khoá
           `/pray target:`) VÀ trừ HARDCORE_LOSS_PER_DEATH Sinh Mệnh Tuần, y hệt 1 lần
           tử trận trong Dungeon.
        2. Bên THẮNG ĐANG Ăn Mòn (Tín Đồ HOẶC Bạch Tư Tế đều tính, KHÁC nhánh KPI dưới
           đây), vừa hạ gục 1 người CHƯA Ăn Mòn (kể cả Fixer, không phải nhánh 1 ở trên)
           -> roll INFECTION_CHANCE (15%, roll_infection/apply_infection_gain):
               - Trúng -> nạn nhân biến thành thực thể Ăn Mòn, GIỮ NGUYÊN Sinh Mệnh
                 Tuần (không trừ gì) — người thua CHƯA từng có CorrosionState vẫn được
                 tạo mới tạm role Tín Đồ, đúng docstring apply_infection_gain().
               - Trượt -> KHÔNG bị lây, nhưng vẫn trừ HARDCORE_LOSS_PER_DEATH Sinh Mệnh
                 Tuần, y hệt 1 lần tử trận trong Dungeon.
           KPI lây nhiễm (+1 hoặc TARGET_BONUS_KPI, record_infection_kill) CHỦ Ý vẫn
           CHỈ tính khi bên thắng là Tín Đồ (Bạch Tư Tế không có KPI để tích, xem
           docstring record_infection_kill) — TÁCH RIÊNG khỏi roll lây/trừ máu ở trên.

        🆕 SQUAD MODE (game.is_squad_mode=True, xem core/battle.py): `game.opponent_id()`
        chỉ trả về ĐÚNG 1 Fixer đại diện (dùng cho log/UI, KHÔNG đủ để xử lý hình phạt cho
        CẢ ĐỘI). Khi thực thể Ăn Mòn THẮNG (winner_id == game.corrupted_id), điều kiện
        thắng của nó (xem Battle.resolve_turn()) là TOÀN BỘ Fixer trong game.fixer_ids đã
        gục — nên ở đây loser_ids duyệt qua HẾT game.fixer_ids, KHÔNG CHỈ 1 người, để mỗi
        Fixer chết đều được tính hình phạt Sinh Mệnh Tuần/lây nhiễm riêng của họ. Khi Fixer
        THẮNG (hạ gục thực thể Ăn Mòn), vẫn chỉ có ĐÚNG 1 loser (corrupted_id) như cũ — 1vs1
        (game.is_squad_mode=False) không đổi hành vi gì, loser_ids luôn là list 1 phần tử."""
        winner_member = ctx.guild.get_member(winner_id) if ctx.guild else None
        lines: list[str] = []

        if winner_member is None:
            return lines  # người thắng đã rời server giữa lúc đấu -> bỏ qua xử lý Ăn Mòn

        if getattr(game, "is_squad_mode", False) and winner_id == game.corrupted_id:
            loser_ids = list(game.fixer_ids)
        else:
            loser_ids = [game.opponent_id(winner_id)]

        winner_state = self.bot.corrosion_states.get(winner_id)

        # KPI ensure_daily_targets() chỉ phụ thuộc winner_state (không phụ thuộc nạn
        # nhân cụ thể nào) -> roll/đảm bảo mục tiêu hôm nay ĐÚNG 1 LẦN trước vòng lặp,
        # tránh gọi lặp lại vô ích cho từng Fixer thua trong Squad mode (hàm này tự có
        # guard "chưa có cho hôm nay" nên gọi nhiều lần không sai, chỉ dư thừa).
        if (
            ctx.guild is not None
            and winner_state is not None and winner_state.is_corrupted
            and winner_state.role == ROLE_TIN_DO
        ):
            candidate_ids = [
                m.id for m in ctx.guild.members
                if not m.bot and m.id != winner_id
                and not (
                    self.bot.corrosion_states.get(m.id) is not None
                    and self.bot.corrosion_states[m.id].is_corrupted
                )
            ]
            ensure_daily_targets(winner_state, candidate_ids)

        for loser_id in loser_ids:
            loser_member = ctx.guild.get_member(loser_id) if ctx.guild else None
            if loser_member is None:
                continue  # riêng người này đã rời server giữa lúc đấu -> bỏ qua riêng họ

            loser_state = self.bot.corrosion_states.get(loser_id)
            loser_was_corrupted = loser_state is not None and loser_state.is_corrupted

            # --- Nhánh 1: bên thua ĐANG Ăn Mòn, cần Fixer mới tính hạ gục thật ---
            if loser_was_corrupted:
                if self._is_fixer_qualified(winner_member):
                    # 🕊️ Lần hạ gục ĐẦU TIÊN của đợt Ăn Mòn này LUÔN được tha chắc chắn
                    # (không roll %) — xem docstring register_fixer_kill(). Chỉ lần THỨ HAI
                    # trở đi (qua bất kỳ lệnh nào, kể cả 1 trận khác hẳn diễn ra sau đó) mới
                    # tính chết thật + trừ Sinh Mệnh Tuần giống hệt tử trận Dungeon.
                    is_true_death = register_fixer_kill(loser_state)
                    if is_true_death:
                        hp_before_death = get_hardcore_hp(self.bot, loser_id)
                        remaining = apply_hardcore_death_penalty(self.bot, loser_id)
                        if remaining <= 0:
                            await sync_dead_role_for_member(self.bot, loser_member)
                        await announce_hardcore_death(
                            self.bot, loser_member,
                            f"Bị Fixer **{winner_member.display_name}** hạ gục THẬT trong lúc Ăn Mòn "
                            f"(World Corrosion Battle).",
                            hp_before_death, remaining,
                        )

                        # 🏢 L Corp — hạ gục THẬT trong lúc Ăn Mòn ("id tràn") ĐỒNG THỜI là 1 lần
                        # BẮT GIỮ Dị Thường: đăng ký vào sổ L Corp, Cấp/Nhãn Quản Thúc được đánh
                        # giá NGAY tại đây (dùng chung thang Zayin-Aleph/Safe-Apollyon với World
                        # Corrosion Battle — xem core/lcorp.py::evaluate_abnormality_grade()).
                        # KHÔNG thay thế mark_corrupted_death()/đếm 7 ngày ở trên — 2 cơ chế
                        # chạy SONG SONG (người chơi vẫn chờ hồi sinh bình thường, "bản sao" Dị
                        # Thường của Id họ lúc sa ngã thì bị L Corp giữ lại quản thúc).
                        loser_id_key = self.bot.player_equips.get(loser_id)
                        loser_identity = IDENTITY_DB.get(loser_id_key) if loser_id_key else None
                        abnormality_display_name = (
                            f"{loser_identity.name if loser_identity is not None else 'Dị Thường Vô Danh'} "
                            f"(Ăn Mòn) — của {loser_member.display_name}"
                        )
                        abnormality = lcorp.capture_abnormality(
                            self.bot, fixer_id=winner_id, victim_id=loser_id,
                            id_key=loser_id_key, display_name=abnormality_display_name,
                        )
                        lines.append(
                            f"🏢 **L Corp** đã thu hồi thi thể — Dị Thường `#{abnormality.abnormality_id}` "
                            f"**{abnormality_display_name}** được đưa vào quản thúc, xếp Cấp "
                            f"**{lcorp.tier_display(abnormality.tier)}** (Nhãn **{lcorp.containment_display(abnormality.containment)}**). "
                            f"Dùng `/lcorp_assign` để nhận việc quản thúc."
                        )
                        # 🧵 Tạo Thread Phòng Quản Thúc NGAY tại đây (không đợi ai gõ
                        # /lcorp_info hoặc chờ tới lúc Breach mới lazy-tạo như trước) —
                        # cogs/lcorp.py::ensure_containment_thread() tự đăng luôn embed hồ
                        # sơ đầu tiên (Ổn Định 100%, EnkE chờ thu = 0) VÀO thread đó. Nếu
                        # LCorpCog vì lý do gì đó chưa nạp xong (thứ tự load cog), bỏ qua êm
                        # — breach_escalation_loop của chính Cog đó sẽ tự "dọn" tạo bù Thread
                        # còn thiếu ở lượt quét kế tiếp (self-healing, xem cogs/lcorp.py).
                        lcorp_cog = self.bot.get_cog("LCorpCog")
                        if lcorp_cog is not None:
                            thread = await lcorp_cog.ensure_containment_thread(abnormality)
                            if thread is not None:
                                lines.append(f"🧵 Phòng Quản Thúc riêng: {thread.mention}")

                        lines.append(
                            f"💀 **{loser_member.display_name}** đã bị Fixer **{winner_member.display_name}** hạ "
                            f"gục THẬT SỰ (đã từng được tha 1 lần trước đó) trong lúc Ăn Mòn — cần **7 ngày** mới "
                            f"hồi sinh (hoặc được `/pray target:` thanh tẩy sớm hơn). Mất **{HARDCORE_LOSS_PER_DEATH}** "
                            f"Sinh Mệnh Tuần, còn lại **{remaining}/{HARDCORE_MAX_HP}**."
                        )
                        if remaining <= 0:
                            lines.append(
                                f"☠️ **{loser_member.display_name}** đã cạn Sinh Mệnh Tuần tuần này — gần như "
                                f"toàn bộ lệnh của bot sẽ bị khoá tới khi sang tuần sau."
                            )
                    else:
                        lines.append(
                            f"🕊️ **{loser_member.display_name}** vừa bị Fixer **{winner_member.display_name}** "
                            f"đánh gục trong lúc Ăn Mòn, nhưng được THA — còn **1 cơ hội thanh tẩy**. Lần hạ gục "
                            f"KẾ TIẾP (bất kỳ trận nào, bất kỳ lệnh `attack`/`focus`/`skill` nào) mới tính chết "
                            f"thật và trừ Sinh Mệnh Tuần."
                        )
                else:
                    lines.append(
                        f"☣️ **{loser_member.display_name}** vẫn ĐANG Ăn Mòn — **{winner_member.display_name}** "
                        f"thắng trận nhưng KHÔNG đủ tư cách Fixer nên chưa tính là 'hạ gục' thật sự."
                    )

            # --- Nhánh 2: bên thắng ĐANG Ăn Mòn (Tín Đồ HOẶC Bạch Tư Tế) hạ gục 1 người
            # CHƯA Ăn Mòn (thường dân hay cả Fixer đều tính) -> roll 15% (INFECTION_CHANCE,
            # dùng chung roll_infection()) xem có LÂY Ăn Mòn thật cho nạn nhân không:
            #   - Trúng (15%) -> biến thành thực thể Ăn Mòn, giữ NGUYÊN Sinh Mệnh Tuần
            #     (không bị trừ gì, y hệt cách Dungeon KHÔNG trừ nếu chỉ đang chuyển trạng
            #     thái chứ chưa "tử trận" thật).
            #   - Trượt (85%) -> KHÔNG bị lây, nhưng vẫn bị trừ Sinh Mệnh Tuần
            #     (HARDCORE_LOSS_PER_DEATH) y hệt 1 lần tử trận trong Dungeon.
            # KPI lây nhiễm (record_infection_kill, ensure_daily_targets() đã roll sẵn
            # TRƯỚC vòng lặp) CHỦ Ý vẫn CHỈ áp dụng cho Tín Đồ (xem docstring
            # record_infection_kill ở core/corrosion_cult.py — Bạch Tư Tế không có KPI để
            # tích, gọi hàm đó cho họ chỉ trả về no-op) — TÁCH RIÊNG khỏi roll lây/trừ máu
            # bên dưới, vốn áp dụng cho CẢ 2 role. Squad mode: nhánh này chạy LẶP LẠI cho
            # TỪNG Fixer trong loser_ids (mỗi Fixer thua tự roll lây/trừ máu RIÊNG, không
            # dùng chung 1 kết quả) — đúng tinh thần "cả đội cùng thua, mỗi người chịu hậu
            # quả của chính mình" thay vì chỉ 1 người đại diện như bản cũ.
            if (
                winner_state is not None and winner_state.is_corrupted
                and not loser_was_corrupted
            ):
                if winner_state.role == ROLE_TIN_DO:
                    # 🎯 Mục tiêu chỉ định hôm nay đã được ensure_daily_targets() roll sẵn
                    # (nếu cần) trước vòng lặp — ở đây chỉ ghi nhận kill cho ĐÚNG loser_id
                    # của lượt lặp này. Hạ ĐÚNG mục tiêu -> record_infection_kill() tự cộng
                    # bonus KPI (TARGET_BONUS_KPI) thay vì +1 thường.
                    kpi_result = record_infection_kill(winner_state, victim_id=loser_id)
                    if kpi_result["target"]:
                        bonus_note = " 🎯 **ĐÚNG MỤC TIÊU CHỈ ĐỊNH — cộng gấp!**" if kpi_result.get("was_assigned_target") else ""
                        lines.append(
                            f"☣️ KPI lây nhiễm hôm nay của **{winner_member.display_name}** (nạn nhân "
                            f"**{loser_member.display_name}**): **{kpi_result['progress']}/{kpi_result['target']}**.{bonus_note}"
                        )
                        if kpi_result["newly_unlocked"]:
                            lines.append(f"🔓 **{winner_member.display_name}** vừa đủ KPI — mở khoá lệnh bot **7 ngày**!")

                if roll_infection(True):
                    if loser_state is None:
                        loser_state = CorrosionState(ROLE_TIN_DO)
                        self.bot.corrosion_states[loser_id] = loser_state
                    new_amount = apply_infection_gain(loser_state)
                    lines.append(
                        f"🦠 **{loser_member.display_name}** vừa bị LÂY Ăn Mòn từ đòn hạ gục này! "
                        f"({new_amount}/{max_corrosion(loser_state.role)})"
                    )
                    if loser_state.is_corrupted:
                        # ☣️ Vừa Ăn Mòn -> gỡ role Fixer/Grade/Color Fixer (nếu có, dữ liệu
                        # gốc không mất) + gán role Cấp/Nhãn Quản Thúc — xem
                        # cogs/apocalypse.py::on_became_corrupted().
                        await on_became_corrupted(self.bot, loser_member)
                        lines.append(f"☣️ **{loser_member.display_name}** đã rơi vào **Chế Độ Ăn Mòn**!")

                        escaped_ids = check_mass_escape(self.bot.corrosion_states)
                        for uid in escaped_ids:
                            esc_member = ctx.guild.get_member(uid)
                            if esc_member:
                                await on_left_corrosion(self.bot, esc_member)
                        if escaped_ids:
                            lines.append(
                                f"🌀 Cả server vừa 100% Ăn Mòn — **{len(escaped_ids)}** người vừa THOÁT hàng loạt!"
                            )
                else:
                    hp_before_death = get_hardcore_hp(self.bot, loser_id)
                    remaining = apply_hardcore_death_penalty(self.bot, loser_id)
                    if remaining <= 0:
                        await sync_dead_role_for_member(self.bot, loser_member)
                    await announce_hardcore_death(
                        self.bot, loser_member,
                        f"Bị thực thể Ăn Mòn **{winner_member.display_name}** hạ gục (không lây nhiễm) "
                        f"trong World Corrosion Battle.",
                        hp_before_death, remaining,
                    )
                    lines.append(
                        f"💢 **{loser_member.display_name}** bị 1 thực thể Ăn Mòn (**{winner_member.display_name}**) "
                        f"hạ gục nhưng KHÔNG bị lây lần này — vẫn mất **{HARDCORE_LOSS_PER_DEATH}** Sinh Mệnh Tuần, "
                        f"y hệt tử trận trong Dungeon. Còn lại **{remaining}/{HARDCORE_MAX_HP}**."
                    )
                    if remaining <= 0:
                        lines.append(
                            f"☠️ **{loser_member.display_name}** đã cạn Sinh Mệnh Tuần tuần này — gần như "
                            f"toàn bộ lệnh của bot sẽ bị khoá tới khi sang tuần sau."
                        )

        return lines

    def _blocked_message(self, battle) -> str: return "⏳ Chờ lượt!"
    def _action_taken_message(self, player: dict) -> str: return "⏳ Bạn đã chọn hành động rồi!"

    def _slot_gate_message(self, game, uid) -> str:
        """🎰 CHECKPOINT 5c — thông báo khi bị chặn ra lệnh: phân biệt "đã hành động rồi,
        đợi vòng sau" (còn Ô, chỉ chưa dọn xong vòng — hiếm khi xảy ra vì clear_slot_round_action()
        đã tự dọn ngay sau mỗi vòng, nhưng giữ 1 câu dự phòng rõ ràng) với "đã dùng HẾT Ô
        Hành Động của TURN này" (slots_remaining=0), để người chơi hiểu đúng lý do thay vì
        tưởng bot kẹt. Chỉ hiện chi tiết Ô khi game.slots_enabled VÀ slots_total > 1 (nếu
        chỉ có 1 Ô/turn như PvP thường ở Turn 1, hoặc Squad Mode, giữ nguyên câu cũ cho gọn)."""
        if getattr(game, "slots_enabled", False) and game.slots_total(uid) > 1:
            return (
                f"⏳ Bạn đã dùng hết **{game.slots_total(uid)}** Ô Hành Động của turn này — "
                "chờ turn kế tiếp (Ô sẽ tự tăng dần theo cấp số cộng)."
            )
        return self._action_taken_message(None)

    def _alternating_wait_message(self, game, uid) -> str:
        """🎯 Thông báo khi bị chặn vì luật Xen Kẽ Ô (chỉ PvP 1vs1 thường + World
        Corrosion Battle SOLO — xem Battle.must_wait_for_opponent_action())."""
        opp_id = getattr(game, "opponent_id", lambda _uid: None)(uid)
        opp_name = game.players.get(opp_id, {}).get("name", "đối thủ") if opp_id is not None else "đối thủ"
        return (
            f"⏳ Bạn đã dùng Ô này rồi — đợi **{opp_name}** hành động (dùng đúng Ô "
            "tương ứng của họ) trước khi dùng Ô tiếp theo!"
        )

    async def _send_slot_status(self, ctx: commands.Context, game, uid) -> None:
        """🎰 UX bổ sung (mục 2 trong danh sách việc còn thiếu sau Checkpoint 9) — báo
        NGAY sau khi 1 hành động vừa được ghi nhận thành công (use_slot() đã trừ Ô)
        rằng còn lại bao nhiêu Ô trong turn hiện tại, để người chơi biết nên đánh tiếp
        hay đợi /result. Trước bản vá này, người chơi CHỈ được báo lúc bị CHẶN (hết Ô
        hoàn toàn) qua _slot_gate_message() — không có phản hồi gì lúc còn dư Ô, dễ
        khiến họ tưởng mỗi turn chỉ đánh được 1 lần như hệ cũ.

        Chỉ hiện khi game.slots_enabled VÀ slots_total(uid) > 1 — Turn 1 PvP thường/
        Squad Mode luôn đúng 1 Ô/người nên báo "còn 0/1" mỗi lần chỉ gây spam vô ích,
        giữ im lặng cho gọn giống hành vi cũ.

        Gửi ephemeral (chỉ người thao tác thấy, giống _slot_gate_message()) — CỐ Ý
        KHÔNG công khai ra kênh, vì số Ô còn lại của 1 người trong Squad/Dungeon là
        thông tin riêng (người khác trong team có thể có số Ô khác do random), không
        nên lộ thêm ra ngoài so với _announce_slash_action() (chỉ công khai LOẠI hành
        động, không phải số liệu Ô)."""
        if not (getattr(game, "slots_enabled", False) and game.slots_total(uid) > 1):
            return
        total = game.slots_total(uid)
        remaining = game.slots_remaining(uid)
        used = total - remaining
        if remaining > 0:
            text = (
                f"🎰 Ô Hành Động: đã dùng **{used}/{total}** — còn **{remaining}** Ô, "
                "có thể tiếp tục ra lệnh ngay nếu muốn."
            )
            # ⚔️ CẢNH BÁO ONE-SIDED — đối phương (PvP) hoặc Quái (Dungeon, chỉ đánh 1
            # lần/turn) đã hết khả năng "đấu lại" trong turn này -> hành động KẾ TIẾP
            # của bạn (nếu gõ tiếp) sẽ tự resolve NGAY thành Đánh Đơn Phương, không cần
            # đợi phản ứng. Báo TRƯỚC khi họ gõ tiếp, thay vì để họ bất ngờ sau khi đòn
            # đã ra. An toàn no-op (getattr mặc định False) nếu `game` là loại chưa có
            # next_action_is_one_sided() (không nên xảy ra với Battle/DungeonRun hiện
            # tại, cả 2 đều đã có).
            if getattr(game, "next_action_is_one_sided", lambda _uid: False)(uid):
                text += (
                    "\n⚔️ Đối phương/Quái đã hết Ô — hành động **kế tiếp** của bạn sẽ tự "
                    "tính là **Đánh Đơn Phương** (resolve ngay, không cần đợi phản ứng)."
                )
        else:
            text = f"🎰 Ô Hành Động: đã dùng **HẾT {total}/{total}** — chờ turn kế tiếp."
        try:
            await ctx.send(text, ephemeral=True)
        except discord.HTTPException:
            pass

    def _slot_bonus_announcement_lines(self, game) -> list:
        """🎰 Dòng thông báo CÔNG KHAI (vào log kết quả, mọi người trong trận đều thấy)
        báo AI vừa được ngẫu nhiên thưởng thêm 1 Ô Hành Động cho turn MỚI sắp tới — gọi
        NGAY SAU khi resolve_turn() vừa chạy với is_final_slot_round=True (đúng thời
        điểm advance_slots_for_new_turn() đã tự chạy bên trong, xem core/battle.py /
        core/dungeon_battle.py). Đọc game.last_slot_bonus_uids (set bởi hàm đó) — rỗng
        ở Turn 1, khi đã chạm trần MAX_ACTION_SLOTS, hoặc slots_enabled=False, những lúc
        đó hàm này trả về list rỗng, KHÔNG thêm gì vào log.

        CỐ Ý công khai (khác _send_slot_status(), báo riêng số Ô CÒN LẠI — thông tin đó
        vẫn giữ ephemeral) vì "ai vừa trúng Ô mới" chỉ là 1 sự kiện, không lộ ra con số
        chính xác người đó đang có bao nhiêu Ô — tự nhiên như 1 dòng log trận đấu khác."""
        uids = getattr(game, "last_slot_bonus_uids", None) or []
        lines = []
        for uid in uids:
            p = game.players.get(uid)
            name = p["name"] if p else str(uid)
            lines.append(f"🎰 **{name}** vừa được ngẫu nhiên thưởng thêm **1 Ô Hành Động** cho turn tới!")
        return lines

    async def _announce_slash_action(self, ctx: commands.Context, action_label: str):
        if ctx.interaction: await ctx.channel.send(f"🎯 **{ctx.author.display_name}** đã chọn **{action_label}**!")

    # Thời gian chờ (giây) giữa các embed "biến hình" (Đeo Mặt Nạ, Ăn Mòn, Manifest E.G.O,
    # Chuyển Phase...) — trước đây các embed này gửi dồn dập gần như CÙNG LÚC nên mất hết
    # cảm giác "dồn nén" trước khi lộ diện (yêu cầu gọi vui là "aura farming"). Chỉnh số
    # này nếu muốn nhanh/chậm hơn — áp dụng qua _dramatic_pause() bên dưới.
    # Dùng cho embed Chuyển Phase ở /result (xem _send_result_embeds()) — các embed
    # "biến hình EGO" (Đeo Mặt Nạ, Ăn Mòn, Manifest/Awaken) truyền seconds=3.0 riêng ở
    # từng chỗ gọi bên dưới nên KHÔNG phụ thuộc hằng số này, nhưng hiện tại cả 2 đều
    # đang cùng là 3.0s.
    DRAMATIC_PAUSE_SECONDS = 3.0

    # Nhịp chờ (giây) GIỮA TỪNG EMBED PHỤ khi gửi tuần tự (Lật Coin từng vòng của Clash,
    # Weapon Pull, Shin/Mang trigger...) trong _send_result_embeds() bên dưới — NHỎ HƠN
    # DRAMATIC_PAUSE_SECONDS (dành cho các embed "biến hình" hiếm khi xảy ra, chỉ vài
    # cái/trận) vì chuỗi embed phụ này có thể khá dài (VD Clash nhiều Coin ra hàng chục
    # embed round), cần đủ chậm để đọc/hồi hộp nhưng không lê thê tới mức khó chịu.
    # Chỉnh số này nếu muốn nhanh/chậm hơn.
    ROUND_EMBED_PAUSE_SECONDS = 1.4

    async def _dramatic_pause(self, ctx: commands.Context, seconds: float | None = None):
        """Hiện chỉ báo 'đang gõ...' trong channel rồi chờ 1 nhịp trước khi gửi embed kế
        tiếp — dùng giữa các bước của 1 chuỗi embed biến đổi (mask, ăn mòn, manifest,
        chuyển phase...) để tạo cảm giác hồi hộp thay vì hiện hết trong tích tắc."""
        try:
            async with ctx.channel.typing():
                await asyncio.sleep(seconds if seconds is not None else self.DRAMATIC_PAUSE_SECONDS)
        except discord.HTTPException:
            # Không có quyền gửi "đang gõ..." (hiếm khi xảy ra) -> vẫn giữ đúng độ trễ.
            await asyncio.sleep(seconds if seconds is not None else self.DRAMATIC_PAUSE_SECONDS)

    async def _send_result_embeds(self, ctx: commands.Context, embed: discord.Embed, *extra_lists: list, outcome: dict | None = None, game=None, view: discord.ui.View | None = None):
        """Gửi embed 'Kết Quả' chính TRƯỚC, rồi mới gửi các embed phụ đi kèm (Chuyển Phase,
        Kéo Tỉnh...) sau 1 nhịp _dramatic_pause() — thay vì gộp chung TẤT CẢ vào 1 lần gửi
        như trước (khiến embed Chuyển Phase hiện dồn dập cùng lúc, mất chất bất ngờ).

        Nếu truyền kèm `outcome` (dict trả về từ game.resolve_turn()) và
        outcome["angelica_death_flashback"] == True -> phát LUÔN chuỗi Hồi Ức của The
        Black Silence (xem _play_angelica_death_flashback()) NGAY SAU khi đã gửi hết
        embed kết quả + các embed phụ ở trên, áp dụng chung cho cả PvP lẫn Dungeon.
        `game` (Battle/DungeonRun) được truyền kèm để _play_angelica_death_flashback()
        có thể gửi embed trạng thái Distortion NGAY SAU khi chuỗi Hồi Ức phát xong.

        `view` (tuỳ chọn, xem cogs/dungeon.py::build_boss_target_view()) — nếu có, gắn
        THẲNG vào embed 'Kết Quả' chính (nút chọn mục tiêu Phần Thân Boss cần nằm ngay
        dưới đúng embed hiện trạng thái quái mới nhất, không phải embed phụ nào khác)."""
        if game is not None and getattr(game, "multi_owner", None):
            multi_cog = self.bot.get_cog("DungeonMultiCog")
            if multi_cog is not None:   # 👥 trình chiếu theo bài Forum + highlight
                await multi_cog.handle_result(self, ctx, embed, extra_lists, outcome, game, view)
                if outcome and outcome.get("angelica_death_flashback"):
                    await self._play_angelica_death_flashback(ctx, game)
                return

        # 🕯️ Event THE WELL: BENEATH L CORP (đi tổ đội nhiều người KHÔNG có multi_owner):
        # Tách rõ 4 post:
        #   - 🎛️ Điều khiển: chỉ hiện tóm tắt ngắn + link kết quả
        #   - Post cốt truyện / Cổng (active_thread_id): hiện Kết Quả Lượt + mọi embed Clash/chiêu của CẢ HAI (mình & Boss)
        #   - ✨ Highlight: chỉ hiện embed Clash/chiêu của PHE MÌNH (người chơi / đồng minh)
        #   - 🔒 Boss Room: hiện embed Clash/đánh/Shin/Effloresced E.G.O của BOSS + sát thương từng người nhận + cây máu
        if game is not None and getattr(game, "event_tag", None) == "day_gieng":
            dg_cog = self.bot.get_cog("DayGiengCog")
            dg_run = getattr(dg_cog, "runs", {}).get(ctx.guild.id) if (dg_cog and ctx.guild) else None
            story_ch = ctx.guild.get_channel_or_thread(dg_run.active_thread_id) if (dg_run and dg_run.active_thread_id and ctx.guild) else None
            hl_ch = ctx.guild.get_channel_or_thread(dg_run.highlight_thread_id) if (dg_run and dg_run.highlight_thread_id and ctx.guild) else None
            br_ch = ctx.guild.get_channel_or_thread(dg_run.boss_room_thread_id) if (dg_run and dg_run.boss_room_thread_id and ctx.guild) else None
            result_dest = story_ch or ctx.channel

            enemy_names = [
                str(e.get("name", "")).strip().lower()
                for e in (getattr(game, "enemies", {}) or {}).values()
                if e.get("name")
            ]
            player_names = [
                str(p.get("name", "")).strip().lower()
                for p in (getattr(game, "players", {}) or {}).values()
                if p.get("name")
            ]

            def _is_boss_embed(em: discord.Embed) -> bool:
                title = (em.title or "").lower()
                author = (getattr(em.author, "name", "") or "").lower()
                desc = (em.description or "").lower()
                head = f"{title} {author}"

                # 1) Ưu tiên nhận diện người thắng vòng Clash / người thực hiện ở tiêu đề hoặc author
                if any(pn and f"{pn} ăn vòng" in desc for pn in player_names):
                    return False
                if any(en and f"{en} ăn vòng" in desc for en in enemy_names):
                    return True
                if "prescript" in title or "unlock" in title:
                    return False

                # 2) Kiểm tra tên trong title / author (chính xác hơn là quét cả description)
                if any(pn and pn in head for pn in player_names) and not any(en and en in head for en in enemy_names):
                    return False
                if any(en and en in head for en in enemy_names):
                    return True

                # 3) Fallback: xem tên nào xuất hiện ĐẦU TIÊN trong description
                first_p = min((desc.find(pn) for pn in player_names if pn and desc.find(pn) != -1), default=999999)
                first_e = min((desc.find(en) for en in enemy_names if en and desc.find(en) != -1), default=999999)
                if first_e < first_p:
                    return True
                return False

            # Phân luồng 4 post rõ ràng cho event day_gieng:
            # - Cổng / post cốt truyện (active_thread_id): Kết Quả Lượt chính
            # - 🔒 Boss Room: toàn bộ embed Clash / đánh / Shin / Mang / Effloresced E.G.O của BOSS + sát thương text + Poll giữa trận
            # - ✨ Highlight: CHỈ embed Clash / chiêu của PHE MÌNH (người chơi / đồng minh)
            # - 🎛️ Điều khiển: link gọn dẫn tới kết quả
            main_msg = await (result_dest.send(embed=embed, view=view) if view is not None else result_dest.send(embed=embed))
            extra_ev: list[discord.Embed] = [e for group in extra_lists for e in group]
            sent_player_hl = False
            sent_boss_hl = False
            if extra_ev:
                await self._dramatic_pause(ctx)
                last_index = len(extra_ev) - 1
                for i, e in enumerate(extra_ev):
                    is_boss = _is_boss_embed(e)
                    if isinstance(e, _QuoteEmbed):
                        dest = br_ch if (is_boss and br_ch is not None) else (hl_ch if (not is_boss and hl_ch is not None) else result_dest)
                        await self._play_ego_quote(dest, e)
                        if dest is br_ch:
                            sent_boss_hl = True
                        elif dest is hl_ch:
                            sent_player_hl = True
                    else:
                        if is_boss:
                            dest = br_ch if br_ch is not None else result_dest
                            await dest.send(embed=e)
                            if dest is br_ch:
                                sent_boss_hl = True
                        else:
                            dest = hl_ch if hl_ch is not None else result_dest
                            await dest.send(embed=e)
                            if dest is hl_ch:
                                sent_player_hl = True
                    if i != last_index:
                        await self._dramatic_pause(ctx, seconds=self.ROUND_EMBED_PAUSE_SECONDS)

            if result_dest.id != ctx.channel.id:
                parts = [f"📜 [Xem kết quả lượt]({getattr(main_msg, 'jump_url', '')})"]
                if sent_player_hl and hl_ch is not None:
                    parts.append(f"✨ Highlight: {hl_ch.mention}")
                if sent_boss_hl and br_ch is not None:
                    parts.append(f"🔒 Boss Room: {br_ch.mention}")
                short = discord.Embed(
                    title=f"✅ {embed.title or 'Kết Quả Lượt'}",
                    description=" · ".join(parts),
                    color=0xF1C40F,
                )
                await ctx.send(embed=short)

            try:
                from core import day_gieng_bossroom as BR
                await BR.post_boss_room_turn_update(self.bot, game, None, outcome or {}, control_channel=ctx.channel)
                if not getattr(game, "_dg_trial_done", False) and not (outcome or {}).get("cleared") and not (outcome or {}).get("wiped"):
                    await BR.maybe_trigger_midfight_poll(self.bot, ctx.channel, game, outcome or {})
            except Exception:
                logging.exception("Không cập nhật được Boss Room / Poll giữa trận cho event day_gieng")

            if outcome and outcome.get("angelica_death_flashback"):
                await self._play_angelica_death_flashback(ctx, game)
            return

        if view is not None:
            await ctx.send(embed=embed, view=view)
        else:
            await ctx.send(embed=embed)
        extra: list[discord.Embed] = [e for group in extra_lists for e in group]
        if extra:
            await self._dramatic_pause(ctx)
            # Gửi TỪNG embed MỘT (không gộp tối đa 10 cái/lần như trước) — mỗi embed
            # (VD từng Vòng Lật Coin của Clash) hiện ra riêng lẻ, cách nhau đúng 1 nhịp
            # ROUND_EMBED_PAUSE_SECONDS, để giữ cảm giác hồi hộp thay vì cả chuỗi hiện
            # ra cùng lúc "một cái vèo".
            last_index = len(extra) - 1
            for i, e in enumerate(extra):
                if isinstance(e, _QuoteEmbed):
                    await self._play_ego_quote(ctx, e)   # 💬 thoại E.G.O: hiện từng câu bằng cách sửa dần 1 tin
                else:
                    await ctx.send(embed=e)
                if i != last_index:
                    await self._dramatic_pause(ctx, seconds=self.ROUND_EMBED_PAUSE_SECONDS)

        if outcome and outcome.get("angelica_death_flashback"):
            await self._play_angelica_death_flashback(ctx, game)

    async def _send_ego_audio(self, ctx: commands.Context, src: str) -> None:
        """Gửi file lồng tiếng E.G.O (URL http(s) hoặc đường dẫn file local). Lỗi/không tải được -> bỏ qua êm, không làm hỏng cutscene."""
        try:
            if src.lower().startswith(("http://", "https://")):
                import aiohttp
                from urllib.parse import urlparse
                async with aiohttp.ClientSession() as sess:
                    async with sess.get(src, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                        if resp.status != 200:
                            logging.warning("E.G.O audio %s -> HTTP %s", src, resp.status)
                            return
                        data = await resp.content.read(8 * 1024 * 1024 + 1)
                if len(data) > 8 * 1024 * 1024:
                    logging.warning("E.G.O audio quá 8MB, bỏ qua: %s", src)
                    return
                ext = urlparse(src).path.rsplit(".", 1)[-1].lower()
                await ctx.send(file=discord.File(io.BytesIO(data), filename=f"qoh_ego.{ext if ext in ('mp3', 'ogg', 'wav', 'm4a') else 'mp3'}"))
            else:
                await ctx.send(file=discord.File(src))
        except Exception:
            logging.exception("Gửi âm thanh E.G.O lỗi (%s) — bỏ qua", src)

    async def _play_ego_quote(self, ctx: commands.Context, qe: "_QuoteEmbed") -> None:
        """💬 Thoại E.G.O: chữ to kiểu Discord `## câu thoại` (qe.heading: "#" siêu to / "##" to vừa / "###" nhỏ hơn / "" thường) (tin nhắn thường, không phải embed), mỗi qe.quote_delay giây sang câu kế
        bằng cách sửa chính tin đó (qe.accumulate=True thì giữ các câu trước, False thì thay câu như phụ đề). Âm thanh (nếu có) chỉ là phần
        thêm: không có/lỗi vẫn hiện đủ chữ. Câu cuối giữ thêm 1 nhịp rồi mới tới embed tung xu."""
        lines = [l for l in (qe.quote_lines or []) if l]
        if not lines:
            return
        if qe.audio:
            await self._send_ego_audio(ctx, qe.audio)
        def fmt(n: int) -> str:
            shown = lines[:n] if qe.accumulate else [lines[n - 1]]
            return "\n".join(f"{qe.heading} {l}".strip() for l in shown)[:2000]
        msg = await ctx.send(fmt(1))
        for n in range(2, len(lines) + 1):
            await asyncio.sleep(qe.quote_delay)
            try:
                await msg.edit(content=fmt(n))
            except discord.HTTPException:
                msg = await ctx.send(fmt(n))
        await asyncio.sleep(qe.quote_delay)

    async def _play_angelica_death_flashback(self, ctx: commands.Context, game=None):
        """Phát chuỗi 'Hồi Ức' của The Black Silence khi Angelica TỬ VONG (xem
        data/black_silence_flashback.py::ANGELICA_DEATH_FLASHBACK) — mỗi Hồi Ức gồm
        nhiều "beat" (tin nhắn thường HOẶC embed chỉ có ảnh), mỗi beat cách nhau tối đa
        BEAT_DELAY_SECONDS (3s, có hiệu ứng "đang gõ..." qua _dramatic_pause()), mỗi Hồi
        Ức cách nhau MEMORY_DELAY_SECONDS (5s) — đúng nhịp 1 đoạn hồi tưởng chậm rãi.

        CHỈ gọi hàm này ĐÚNG 1 LẦN mỗi khi outcome["angelica_death_flashback"] == True
        (core/battle.py::_check_angelica_death_flashback() / core/dungeon_battle.py đã
        tự đảm bảo cờ này chỉ bật đúng 1 lần/trận qua "angelica_death_flashback_played").

        NGAY SAU KHI chuỗi 7 Hồi Ức phát xong: gửi thêm embed trạng thái Distortion
        (FLASHBACK_DISTORTED_EGO, xem _build_flashback_distorted_embed()) cho BẤT KỲ
        entity nào trong `game` vừa được ép vào bygone_phase == "flashback_distorted"
        — TRƯỚC bản sửa này, bước chuyển này hoàn toàn im lặng (không embed nào cả),
        khiến người chơi hạ xong chuỗi Hồi Ức mà không biết mình vừa đối mặt 1 dạng
        HOÀN TOÀN MỚI (399 HP/6 Skill/đánh ngẫu nhiên).

        ⚠️ SỬA BUG (race condition): chuỗi 7 Hồi Ức mất ~6-7 PHÚT thực tế để phát hết
        (40+ beat × 10s). Trong lúc coroutine này đang asyncio.sleep(), KHÔNG có lock
        nào chặn đồng đội tiếp tục /attack, /skill... rồi tự trigger /result ở NHỮNG
        LƯỢT SAU — mỗi lượt đó gọi game.resolve_turn() ĐỘC LẬP, có thể khiến The Black
        Silence ăn đủ đòn để bygone_phase tự chuyển tiếp (flashback_distorted ->
        pulsation -> ...) TRƯỚC KHI đoạn code bên dưới kịp chạy tới. Nếu đọc lại
        game.players/game.enemies SAU khi ngủ xong, "bygone_phase" có thể đã KHÔNG còn
        bằng "flashback_distorted" nữa -> distorted_embeds rỗng -> im lặng vĩnh viễn.
        Do đó PHẢI chụp snapshot entity nào đang ở "flashback_distorted" NGAY BÂY GIỜ
        (trước vòng lặp sleep), không đọc lại game ở cuối hàm."""
        distorted_targets = []
        if game is not None:
            distorted_targets = [
                (p, True) for p in getattr(game, "players", {}).values()
                if p.get("bygone_phase") == "flashback_distorted"
            ] + [
                (e, False) for e in getattr(game, "enemies", {}).values()
                if e.get("bygone_phase") == "flashback_distorted"
            ]

        # 🛠️ [ADMIN] Bỏ qua cutscene — /skip_flashback đánh dấu kênh này SKIP đúng 1 lần
        # (tự xoá cờ ngay khi dùng, không skip vĩnh viễn). Chỉ bỏ qua phần NARRATIVE (7
        # Hồi Ức + delay), KHÔNG bỏ qua embed trạng thái Distortion bên dưới — đó là hệ
        # quả CƠ CHẾ thật (bygone_phase đã đổi), không phải chỉ là cutscene trang trí.
        if ctx.channel.id in self.bot.skip_flashback_channels:
            self.bot.skip_flashback_channels.discard(ctx.channel.id)
            await ctx.send(
                "🛠️ **[ADMIN OVERRIDE]** Đã bỏ qua cutscene Hồi Ức Angelica/The Black "
                "Silence (dùng `/skip_flashback`)."
            )
        else:
            for i, memory in enumerate(ANGELICA_DEATH_FLASHBACK):
                if i > 0:
                    await self._dramatic_pause(ctx, MEMORY_DELAY_SECONDS)
                for beat in memory["beats"]:
                    if beat["type"] == "image":
                        img_embed = discord.Embed(color=FLASHBACK_IMAGE_COLOR)
                        img_embed.set_image(url=beat["url"])
                        await ctx.send(embed=img_embed)
                    else:
                        await ctx.send(beat["content"])
                    await self._dramatic_pause(ctx, BEAT_DELAY_SECONDS)

        if game is None:
            return

        # Dùng snapshot đã chụp Ở TRÊN (trước vòng lặp sleep) — KHÔNG đọc lại
        # game.players/game.enemies bây giờ, vì entity có thể đã tự chuyển Phase tiếp
        # trong lúc chuỗi Hồi Ức đang phát (xem ghi chú SỬA BUG ở trên).
        distorted_embeds = [
            _build_flashback_distorted_embed(entity, is_player=is_player)
            for entity, is_player in distorted_targets
        ]
        if distorted_embeds:
            await self._dramatic_pause(ctx, MEMORY_DELAY_SECONDS)
            for i in range(0, len(distorted_embeds), 10):
                await ctx.send(embeds=distorted_embeds[i:i + 10])

    async def _check_and_auto_result(self, ctx: commands.Context, author: discord.Member, mode: str, key, game):
        """Kiểm tra độ sẵn sàng. Nếu PvP AFK hoặc PvE đã đủ lệnh, tự invoke result."""
        # Chạy AFK AI trước để lấp hành động cho những người đã treo máy (nếu có)
        afk_logs = game.apply_afk_ai()
        for log in afk_logs:
            if log["type"] == "afk_warning":
                view = RejoinView(self.bot, key, log["uid"], mode)
                await ctx.channel.send(f"⚠️ **{log['name']}** đã AFK quá 5 phút! AI sẽ tạm thời điều khiển. Bạn có thể bấm nút dưới đây bất cứ lúc nào để quay lại trận đấu!", view=view)

        is_ready = False
        if mode == "pvp":
            is_ready = game.both_ready()
        elif mode == "pve":
            is_ready = game.all_players_ready()

        # Tự động thực thi lệnh /result giống hệt như cách người chơi tự gõ
        if is_ready:
            if mode == "pve" and hasattr(game, "begin_batch"):
                await self._run_pve_batch(ctx, key)  # 🎰 hai pha: chuỗi Clash của tất cả Ô
            else:
                await ctx.invoke(self.result)

    async def _run_pve_batch(self, ctx: commands.Context, key):
        """🎰 HAI PHA (Dungeon): mọi người gán HẾT Ô của turn rồi chuỗi vòng Ô mới chạy — vòng 1 (Ô 1 của mọi người vs
        Ô Quái được nhắm), vòng 2, ... mỗi vòng ra embed Clash/một chiều như trước. Dừng sớm nếu hết turn/tầng/trận."""
        _, _, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or getattr(game, "_batch_rounds", None):
            return
        n = game.begin_batch()
        turn0, floor0 = game.turn, game.floor
        try:
            if n > 1:
                await ctx.send(f"🎰 Đã gán hết Ô — bắt đầu chuỗi **{n} vòng Ô** (Ô 1 của mọi người đối đầu trước, rồi Ô 2...).")
            if n > 1 and getattr(game, "last_speed_order", None):
                await ctx.send(("⚡ **Thứ tự ra đòn:** " + " → ".join(
                    f"⚡{sp} {name} (Ô {k + 1})" for sp, name, k in game.last_speed_order))[:1900]
                    + "\nTrong log bên dưới, Ô được đánh số lại theo thứ tự này.")
            for k in range(n):
                _, _, g2 = self.find_battle(ctx.channel.id, ctx.author.id)
                if g2 is not game or game.turn != turn0 or game.floor != floor0:
                    break
                game.batch_load_round(k)
                if k > 0:
                    await asyncio.sleep(1.2)
                await ctx.invoke(self.result)
        finally:
            game.end_batch()

    async def _try_start_world_pvp(self, ctx: commands.Context, opponent: discord.Member):
        author = ctx.author

        if opponent.id == author.id or opponent.bot:
            await ctx.send("❌ Mục tiêu không hợp lệ!", ephemeral=True)
            return None, None, None

        rateup_keys = get_rateup_identity_keys()

        author_key = self.player_equips.get(author.id)
        if not author_key:
            await ctx.send(
                "❌ Bạn cần `/equip` một id trước khi có thể tự kéo người khác vào PvP theo cách này!",
                ephemeral=True
            )
            return None, None, None

        opp_unlocked = getattr(self.bot, "player_collection", {}).get(opponent.id, set())
        opp_rateup_owned = opp_unlocked & rateup_keys

        if opp_rateup_owned:
            opp_key = sorted(opp_rateup_owned)[0]
            forced_note = f"buộc chiến đấu bằng id Rate-Up **{IDENTITY_DB[opp_key].name}** đang sở hữu"
        else:
            opp_key = random.choice(LIMBUS_OFFRATE_POOL_NO_BOSS)
            forced_note = f"auto equip ngẫu nhiên id **{IDENTITY_DB[opp_key].name}** (chưa sở hữu Rate-Up nào)"

        mode_opp, _, _ = self.find_battle(ctx.channel.id, opponent.id)
        if mode_opp is not None:
            await ctx.send(f"❌ **{opponent.display_name}** đang bận chiến đấu rồi!", ephemeral=True)
            return None, None, None

        # ☣️ WORLD CORROSION BATTLE — bật world_corrosion_mode nếu 1 TRONG 2 bên đang ở
        # Chế Độ Ăn Mòn (bot.corrosion_states, xem core/corrosion_cult.py) lúc bắt đầu
        # trận. Cho phép Fixer chủ động /attack một người Ăn Mòn NGOÀI Dungeon, hoặc
        # ngược lại 1 người Ăn Mòn tự kéo người khác vào đánh — cả 2 hướng đều hợp lệ,
        # _resolve_world_corrosion_battle() ở /result tự phân biệt ai đang Ăn Mòn.
        author_corr = getattr(self.bot, "corrosion_states", {}).get(author.id)
        opp_corr = getattr(self.bot, "corrosion_states", {}).get(opponent.id)
        author_corrupted = author_corr is not None and author_corr.is_corrupted
        opp_corrupted = opp_corr is not None and opp_corr.is_corrupted
        world_corrosion_mode = bool(author_corrupted or opp_corrupted)

        # ☣️ Số Dice Block tối đa cho MỖI bên — tính ĐỘC LẬP theo ĐÚNG Grade/Cấp CỦA
        # CHÍNH bên đó (core/corrosion_tiers.py::block_dice_cap_for_entity(),
        # 1-5-10-15-20-25 theo Cấp Zayin/Teth/He/Waw/Aleph), KHÔNG còn phụ thuộc gì tới
        # Grade/Cấp của đối phương NHƯ CŨ, VÀ KHÔNG còn phụ thuộc gì tới việc bên đó có
        # đang Ăn Mòn hay không nữa — chưa từng đạt Grade nào -> DICE_CAP_NO_GRADE (1,
        # không bonus). Tính cho CẢ 2 bên vô điều kiện (kể cả 2 Fixer bình thường đấu
        # nhau, KHÔNG ai Ăn Mòn) vì is_world_pvp=True LUÔN được truyền bên dưới.
        author_dice_cap = block_dice_cap_for_entity(self.bot, author.id)
        opp_dice_cap = block_dice_cap_for_entity(self.bot, opponent.id)

        # ❤️‍🔥 Hệ số nhân MAX HP cho MỖI bên — tính ĐỘC LẬP theo ĐÚNG Cấp Ăn Mòn CỦA
        # CHÍNH bên đó (core/corrosion_tiers.py::hp_multiplier_for_entity(), 1.5x-2.0x-
        # 2.5x-3.0x-3.5x theo Cấp Zayin/Teth/He/Waw/Aleph) — CHỈ > 1.0 nếu bên đó thật
        # sự đang is_corrupted=True; Fixer chưa Ăn Mòn (dù author_corrupted/opp_corrupted
        # ở trên là False) luôn nhận 1.0, không cần check thêm ở đây vì bản thân
        # hp_multiplier_for_entity() đã tự gate is_corrupted rồi.
        author_hp_mult = hp_multiplier_for_entity(self.bot, author.id)
        opp_hp_mult = hp_multiplier_for_entity(self.bot, opponent.id)

        # 🦾 Số Phần Thân cho MỖI bên — tính ĐỘC LẬP theo ĐÚNG Cấp Ăn Mòn CỦA CHÍNH bên
        # đó (core/corrosion_tiers.py::part_count_for_entity(), 2-3-4-5-6 theo Cấp
        # Zayin/Teth/He/Waw/Aleph) — CHỈ > 0 nếu bên đó thật sự đang is_corrupted=True,
        # xem core/corrosion_body_parts.py để biết đầy đủ quy tắc Phần Thân.
        author_part_count = part_count_for_entity(self.bot, author.id)
        opp_part_count = part_count_for_entity(self.bot, opponent.id)

        battle = Battle(
            author.id, author.display_name, author_key, opponent.id, opponent.display_name, opp_key,
            world_corrosion_mode=world_corrosion_mode,
            # 🆚 CẬP NHẬT: is_world_pvp=True LUÔN LUÔN (không chỉ khi có Ăn Mòn tham
            # chiến) — mọi trận khởi tạo qua đường "tấn công trực tiếp ngoài Dungeon"
            # này (Fixer vs Fixer, Ăn Mòn vs Ăn Mòn, hoặc Fixer vs Ăn Mòn) đều dùng
            # CHUNG cơ chế Block cộng dồn theo Cấp/Grade (xem battle.py::roll_block()).
            # world_corrosion_mode RIÊNG vẫn giữ nguyên NGHĨA CŨ (chỉ True khi thật sự
            # có Ăn Mòn tham chiến) — tiếp tục gate cho phần RIÊNG của Ăn Mòn (bỏ bonus
            # Tốc Độ, lây nhiễm, hạ gục thật... xem _resolve_world_corrosion_battle()),
            # KHÔNG áp dụng những phần đó cho trận Fixer-vs-Fixer thường.
            is_world_pvp=True,
            block_dice_caps={author.id: author_dice_cap, opponent.id: opp_dice_cap},
            hp_multipliers={author.id: author_hp_mult, opponent.id: opp_hp_mult},
            body_part_counts={author.id: author_part_count, opponent.id: opp_part_count},
            # ☣️ BỎ SANITY (core/battle.py::_sanity_disabled()) — CHỈ áp dụng cho đúng
            # bên đang THẬT SỰ is_corrupted=True (author_corrupted/opp_corrupted đã tính
            # sẵn ở trên cho world_corrosion_mode) — TÁCH BIỆT hoàn toàn với
            # player["corroded"] trong-trận (xem docstring "world_corrosion_mode KHÁC
            # HẲN player['corroded']" ở battle.py). Fixer thường (kể cả bị corroded tạm
            # thời giữa trận qua Sanity crash) không bị ảnh hưởng gì.
            sanity_disabled={author.id: author_corrupted, opponent.id: opp_corrupted},
            # ⭐ Level RIÊNG THEO USER (core/user_level.py) — nguồn dữ liệu thật cho hook
            # offense_level_power_bonus() ở core/coinflip.py (chênh lệch Offense Level
            # >= 3 -> +1 Power/Coin). Battle không giữ tham chiếu `self.bot` nên phải tra
            # trước ở đây rồi truyền vào, xem docstring core/user_level.py.
            offense_levels={
                author.id: user_level.get_level(self.bot, author.id),
                opponent.id: user_level.get_level(self.bot, opponent.id),
            },
        )
        battle_key = (ctx.channel.id, frozenset({author.id, opponent.id}))
        self.bot.active_battles[battle_key] = battle

        # 🤖 CHẾ ĐỘ AI — bên Ăn Mòn nào đang chọn AI (core/corrosion_cult.py::
        # is_ai_mode(), qua `/corrosion_mode`) bị ép player["is_afk"]=True NGAY LÚC BẮT
        # ĐẦU TRẬN thay vì chờ 300s phát hiện AFK thật — TÁI DÙNG NGUYÊN VẸN engine "AFK
        # AI" có sẵn của core/battle.py::apply_afk_ai() (được gọi mỗi lượt qua
        # _check_and_auto_result() ngay dưới các lệnh /attack, /block...): is_afk=True
        # vừa tự động chặn họ dùng lệnh thủ công (check is_afk đã có sẵn ở đầu mỗi lệnh
        # combat), vừa khiến apply_afk_ai() TỰ ĐỘNG roll hành động (Attack/Block/Evade/
        # Clash) thay họ ngay từ lượt đầu tiên — đúng nghĩa "mất kiểm soát hoàn toàn".
        # KHÔNG set gì nếu control_mode đang là Roleplay (mặc định) — is_afk giữ
        # nguyên False, hành vi y hệt như trước bản cập nhật này.
        ai_controlled_names = []
        if author_corrupted and is_ai_mode(author_corr):
            battle.players[author.id]["is_afk"] = True
            ai_controlled_names.append(author.display_name)
        if opp_corrupted and is_ai_mode(opp_corr):
            battle.players[opponent.id]["is_afk"] = True
            ai_controlled_names.append(opponent.display_name)
        if ai_controlled_names:
            # Roll NGAY hành động lượt đầu cho (các) bên AI — phòng trường hợp CHÍNH bên
            # AI là người gõ lệnh khởi tạo trận này (`/attack @đối_thủ`): lệnh đó sẽ tự
            # bị chặn ngay sau đây vì is_afk=True vừa set (đúng nghĩa "không tự gõ lệnh
            # được nữa"), nhưng nhờ roll trước ở đây, trận vẫn "sẵn sàng" ngay khi phía
            # đối thủ tự hành động, không cần chờ thêm 1 vòng _check_and_auto_result.
            battle.apply_afk_ai()

        # 🆚 Dòng thông báo Dice Block LUÔN hiện (is_world_pvp=True vô điều kiện ở trên),
        # phần "THỰC THỂ ĂN MÒN ĐANG THAM CHIẾN" (bỏ bonus Tốc Độ, hạ gục cần 7 ngày...)
        # CHỈ thêm vào khi world_corrosion_mode thật sự True (có Ăn Mòn tham chiến) —
        # Fixer-vs-Fixer thường chỉ thấy đúng phần Dice Block, không có phần Ăn Mòn.
        dice_note = (
            f"\n🎲 Mỗi bên tự Block roll cố định số dice theo ĐÚNG Cấp/Grade của CHÍNH mình: "
            f"**{author.display_name}** **{author_dice_cap}** xúc xắc · **{opponent.display_name}** "
            f"**{opp_dice_cap}** xúc xắc."
        )
        corrosion_note = dice_note + (
            f"\n☣️ **THỰC THỂ ĂN MÒN ĐANG THAM CHIẾN** — bỏ bonus lượt theo Tốc Độ. Nếu Fixer hạ gục "
            f"được bên Ăn Mòn, họ sẽ cần **7 ngày** mới hồi sinh!"
            if world_corrosion_mode else ""
        )
        # 🦾 Phần Thân — chỉ thêm dòng ghi chú nếu ÍT NHẤT 1 bên thật sự có Phần Thân
        # (part_count > 0, xem core/corrosion_body_parts.py).
        part_owners = []
        if author_part_count > 0:
            part_owners.append(f"**{author.display_name}** ({author_part_count} phần)")
        if opp_part_count > 0:
            part_owners.append(f"**{opponent.display_name}** ({opp_part_count} phần)")
        if part_owners:
            corrosion_note += (
                f"\n🦾 **PHẦN THÂN** — {' · '.join(part_owners)} đang mang Phần Thân riêng (Cánh Tay/Chân/"
                f"Thân/Đầu) tách biệt khỏi HP chính. Bấm nút bên dưới (hoặc gõ kèm số) để nhắm thẳng vào "
                f"1 Phần Thân cụ thể — không chọn gì thì mặc định đánh thẳng thân chính."
            )
        if ai_controlled_names:
            corrosion_note += (
                f"\n🤖 **{', '.join(ai_controlled_names)}** đang ở Chế Độ **AI** — Distortion tự hành "
                f"động hoàn toàn, không cần (và không thể) tự gõ lệnh."
            )
        part_view = build_world_part_target_view(battle)
        await ctx.channel.send(
            f"⚔️ **{author.display_name}** đã tự động lôi **{opponent.display_name}** vào PvP "
            f"ngay tại chỗ ({forced_note})!\n"
            f"**Turn 1** — Cả hai dùng `attack`, `block` hoặc `evade` rồi dùng `result` để xem kết quả."
            f"{corrosion_note}",
            view=part_view,
        )
        return "pvp", battle_key, battle

    @commands.command(
        name="corrosion_squad",
        description="Hội Đồng Fixer — rủ thêm đồng đội cùng đấu 1 thực thể Ăn Mòn ngoài Dungeon.",
    )
    async def corrosion_squad(self, ctx: commands.Context, corrupted: discord.Member, teammates: str = None):
        """/corrosion_squad @thực_thể_Ăn_Mòn teammates:@Fixer1 @Fixer2... — mirror cách
        tag KHÔNG GIỚI HẠN đồng đội của `/dungeon` (xem `/guide_dungeon`), nhưng cho
        World Corrosion Battle: nhiều Fixer (author + toàn bộ mention trong `teammates`)
        cùng lúc đấu với ĐÚNG 1 thực thể Ăn Mòn — dùng `core/battle.py::Battle`
        `extra_fixers`/`corrupted_id` (Squad Mode), KHÔNG đụng gì tới `/fight` hay
        `_try_start_world_pvp()` (World PvP 1vs1 cũ giữ nguyên 100%).

        `teammates` chỉ cần chứa các @mention (thứ tự/khoảng trắng không quan trọng) —
        đọc thật qua `ctx.message.mentions`, KHÔNG tự parse chuỗi `teammates` (đúng cách
        Discord đã tách sẵn mention cho mình, tương thích cả gõ `!` lẫn Slash)."""
        author = ctx.author

        if corrupted.id == author.id or corrupted.bot:
            return await ctx.send("❌ Mục tiêu không hợp lệ!", ephemeral=True)

        corr_state = getattr(self.bot, "corrosion_states", {}).get(corrupted.id)
        if corr_state is None or not corr_state.is_corrupted:
            return await ctx.send(
                f"❌ **{corrupted.display_name}** hiện KHÔNG phải thực thể Ăn Mòn — "
                f"`/corrosion_squad` chỉ dùng để Hội Đồng đánh người ĐANG Ăn Mòn thật!",
                ephemeral=True,
            )

        # Gom Fixer: chính author + toàn bộ mention thật trong tin nhắn (KHÔNG parse
        # chuỗi `teammates`) — loại trùng, loại luôn bot, loại luôn corrupted nếu lỡ bị
        # tag nhầm vào teammates.
        seen: set = set()
        fixer_members: list = []
        for m in [author] + list(ctx.message.mentions):
            if m.id in seen or m.id == corrupted.id or m.bot:
                continue
            seen.add(m.id)
            fixer_members.append(m)

        if len(fixer_members) < 2:
            return await ctx.send(
                "❌ Cần ÍT NHẤT 2 Fixer (tính cả bạn) — tag thêm đồng đội vào `teammates`, "
                "VD: `/corrosion_squad corrupted:@X teammates:@A @B`!",
                ephemeral=True,
            )

        for m in fixer_members + [corrupted]:
            mode_m, _, _ = self.find_battle(ctx.channel.id, m.id)
            if mode_m is not None:
                return await ctx.send(f"❌ **{m.display_name}** đang bận chiến đấu rồi!", ephemeral=True)

        for m in fixer_members:
            if not self.player_equips.get(m.id):
                return await ctx.send(f"❌ **{m.display_name}** cần `/equip` một id trước khi vào Hội Đồng!", ephemeral=True)
        corrupted_key = self.player_equips.get(corrupted.id)
        if not corrupted_key:
            return await ctx.send(f"❌ **{corrupted.display_name}** chưa `/equip` id nào!", ephemeral=True)

        # corrupted PHẢI là 1 trong 2 tham số p1/p2 của Battle() (extra_fixers chỉ nhận
        # Fixer phụ) -> đặt corrupted = p1, Fixer đầu tiên = p2, phần Fixer còn lại đi
        # vào extra_fixers.
        p2, *extra_members = fixer_members
        extra_fixers = [
            {"id": m.id, "name": m.display_name, "key": self.player_equips[m.id]}
            for m in extra_members
        ]

        all_ids = [corrupted.id] + [m.id for m in fixer_members]
        block_dice_caps = {uid: block_dice_cap_for_entity(self.bot, uid) for uid in all_ids}
        hp_multipliers = {uid: hp_multiplier_for_entity(self.bot, uid) for uid in all_ids}
        # 🦾 Phần Thân — CHỈ corrupted (thực thể Ăn Mòn thật) có, y hệt World PvP 1vs1 —
        # Fixer trong Squad KHÔNG có Phần Thân riêng dù họ có thể cũng đang Ăn Mòn tạm
        # thời/thật ở nơi khác (part_count_for_entity() sẽ tự trả 0 nếu họ không phải
        # `corrupted` của TRẬN NÀY — giữ đúng quy tắc 1, core/corrosion_body_parts.py).
        body_part_counts = {corrupted.id: part_count_for_entity(self.bot, corrupted.id)}
        sanity_disabled = {corrupted.id: True}

        battle = Battle(
            corrupted.id, corrupted.display_name, corrupted_key,
            p2.id, p2.display_name, self.player_equips[p2.id],
            world_corrosion_mode=True,
            is_world_pvp=True,
            block_dice_caps=block_dice_caps,
            hp_multipliers=hp_multipliers,
            body_part_counts=body_part_counts,
            sanity_disabled=sanity_disabled,
            extra_fixers=extra_fixers,
            corrupted_id=corrupted.id,
            # ⭐ Level RIÊNG THEO USER — xem chú thích ở _try_start_world_pvp() phía trên,
            # áp dụng cho TOÀN BỘ thành viên (kể cả extra_fixers) vì offense_levels đọc
            # theo id, không phân biệt p1/p2/extra.
            offense_levels={uid: user_level.get_level(self.bot, uid) for uid in all_ids},
        )
        battle_key = (ctx.channel.id, frozenset(all_ids))
        self.bot.active_battles[battle_key] = battle

        # 🤖 CHẾ ĐỘ AI — mirror y hệt _try_start_world_pvp(): corrupted đang bật AI
        # (`/corrosion_mode`) -> is_afk=True ngay từ đầu + roll trước hành động lượt 1.
        if is_ai_mode(corr_state):
            battle.players[corrupted.id]["is_afk"] = True
            battle.apply_afk_ai()

        fixer_names = " · ".join(f"**{m.display_name}**" for m in fixer_members)
        dice_lines = "\n".join(
            f"**{battle.players[uid]['name']}**: **{block_dice_caps[uid]}** xúc xắc" for uid in all_ids
        )
        part_count = body_part_counts[corrupted.id]
        part_note = (
            f"\n🦾 **{corrupted.display_name}** đang mang **{part_count} Phần Thân** riêng "
            f"tách biệt khỏi HP chính — đánh trúng Phần Thân nào không tự chọn sẽ TỰ ĐỘNG rơi "
            f"vào Fixer HP thấp nhất khi Phần Thân đó phản đòn."
            if part_count > 0 else ""
        )
        ai_note = (
            f"\n🤖 **{corrupted.display_name}** đang ở Chế Độ **AI** — Distortion tự hành động hoàn toàn."
            if is_ai_mode(corr_state) else ""
        )
        await ctx.channel.send(
            f"☣️ **HỘI ĐỒNG FIXER!** {fixer_names} cùng lao vào đấu với thực thể Ăn Mòn "
            f"**{corrupted.display_name}**!\n"
            f"🎲 Mỗi bên tự Block roll cố định số dice theo ĐÚNG Cấp/Grade của CHÍNH mình:\n{dice_lines}\n"
            f"☣️ Bỏ bonus lượt theo Tốc Độ, KHÔNG có Clash trong Hội Đồng — mọi đòn tấn công đều là "
            f"Đánh Đơn Phương thẳng vào **{corrupted.display_name}**. Hạ gục được sẽ cần **7 ngày** mới "
            f"hồi sinh!{part_note}{ai_note}\n"
            f"**Turn 1** — Từng người dùng `attack`, `skill`, `block` hoặc `evade`, rồi ai cũng có thể "
            f"gõ `result` khi cả đội đã xong lượt."
        )
        return "pvp", battle_key, battle

    @commands.command(name="fight", description="Thách đấu PvP")
    async def fight(self, ctx: commands.Context, opponent: discord.Member):
        author = ctx.author
        if opponent.id == author.id or opponent.bot: return await ctx.send("❌ Mục tiêu không hợp lệ!", ephemeral=True)
        if not self.player_equips.get(author.id) or not self.player_equips.get(opponent.id): return await ctx.send("❌ Cả 2 phải dùng /equip trước!", ephemeral=True)

        mode_a, _, _ = self.find_battle(ctx.channel.id, author.id)
        if mode_a is not None: return await ctx.send("❌ Đang bận chiến đấu rồi!", ephemeral=True)

        embed = discord.Embed(title="⚔️ Lời Thách Đấu", description=f"**{author.display_name}** thách đấu **{opponent.display_name}**!\n\n{opponent.mention}, Nhận kèo?\n\n{SLASH_TIP}", color=COLOR_CHALLENGE)
        view = ChallengeView(self, author, opponent, ctx.channel.id)
        message = await ctx.send(embed=embed, view=view)
        view.message = message

    @commands.command(name="attack", description="Tấn công đối thủ/Quái")
    @app_commands.describe(
        target="Số thứ tự Quái trong Dungeon (bỏ qua nếu PvP) HOẶC @mention người chơi (World PvP)",
        opponent="Ô phụ — chỉ cần điền nếu bạn muốn nhập CẢ số Quái LẪN @mention cùng lúc, thường bỏ trống"
    )
    async def attack(self, ctx: commands.Context, target: TargetOrOpponent = None, opponent: TargetOrOpponent = None):
        target, opponent = _split_target_opponent(target, opponent)
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            from core import rp_showcase
            return await rp_showcase.run_rp_action(
                ctx, action="attack", id_key=self.player_equips.get(author.id), target_member=opponent
            )

        if await self._room_lobby_locked(ctx, mode, key): return
        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 5c — PvP giờ chặn theo Ô CÒN LẠI trong turn (slots_remaining()),
        # KHÔNG còn chặn cứng theo "đã có action" — Battle.slots_remaining() tự trả về
        # đúng 1 cho Squad Mode/khi cơ chế Ô chưa bật (hành vi y hệt cũ). PvE (Dungeon)
        # CHƯA áp dụng Ô ở checkpoint này, giữ nguyên gate cũ.
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)
        if game.is_tank_locked(author.id): return await ctx.send("🛡️ Bạn đang trong trạng thái **PHÒNG THỦ TUYỆT ĐỐI** — chỉ có thể dùng `/block`!", ephemeral=True)

        if mode == "pvp":
            target_part = _resolve_pending_target_part(game, author.id, target)
            dmg = game.roll_attack(author.id, target_part)
            game.use_slot(author.id)  # 🎰 tiêu 1 Ô Hành Động của turn hiện tại.
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            await ctx.send(f"⚔️ Chọn ATTACK: **{dmg}** dmg.{_target_part_label(game, author.id, target_part)}", ephemeral=True)
            await self._announce_slash_action(ctx, "ATTACK")
        elif mode == "pve":
            target = _resolve_pending_target(game, author.id, target)
            dmg = game.roll_attack(author.id, target)
            if dmg == "invalid_target": return await ctx.send(f"❌ Quái {target} chết hoặc sai!", ephemeral=True)
            game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô Hành Động của turn hiện tại.
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            await ctx.send(f"⚔️ Nhắm đánh Quái {target}: **{dmg}** dmg.", ephemeral=True)
            await self._announce_slash_action(ctx, f"ATTACK ({target})")

        await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="focus", description="Đòn Tụ Lực: sát thương cố định = ATK tối đa, có hồi chiêu riêng")
    @app_commands.describe(
        target="Số thứ tự Quái trong Dungeon (bỏ qua nếu PvP) HOẶC @mention người chơi (World PvP)",
        opponent="Ô phụ — chỉ cần điền nếu bạn muốn nhập CẢ số Quái LẪN @mention cùng lúc, thường bỏ trống"
    )
    async def focus(self, ctx: commands.Context, target: TargetOrOpponent = None, opponent: TargetOrOpponent = None):
        target, opponent = _split_target_opponent(target, opponent)
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            from core import rp_showcase
            return await rp_showcase.run_rp_action(
                ctx, action="focus", id_key=self.player_equips.get(author.id), target_member=opponent
            )

        if await self._room_lobby_locked(ctx, mode, key): return
        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)
        if game.is_tank_locked(author.id): return await ctx.send("🛡️ Bạn đang trong trạng thái **PHÒNG THỦ TUYỆT ĐỐI** — chỉ có thể dùng `/block`!", ephemeral=True)

        if mode == "pvp":
            target_part = _resolve_pending_target_part(game, author.id, target)
            result = game.roll_focus_strike(author.id, target_part)
            if not result.get("ok"):
                return await ctx.send(f"⏳ Đòn Tụ Lực (`/focus`) đang hồi chiêu ({result.get('cooldown_remaining')} lượt nữa)!", ephemeral=True)
            game.use_slot(author.id)  # 🎰 tiêu 1 Ô Hành Động — CHỈ sau khi chắc chắn không bị chặn cooldown.
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            await ctx.send(f"🎯 Chọn TỤ LỰC: **{result['damage']}** dmg.{_target_part_label(game, author.id, target_part)}", ephemeral=True)
            await self._announce_slash_action(ctx, "TỤ LỰC (FOCUS)")
        elif mode == "pve":
            target = _resolve_pending_target(game, author.id, target)
            result = game.roll_focus_strike(author.id, target)
            if result.get("invalid_target"): return await ctx.send(f"❌ Quái {target} chết hoặc sai!", ephemeral=True)
            if not result.get("ok"):
                return await ctx.send(f"⏳ Đòn Tụ Lực (`/focus`) đang hồi chiêu ({result.get('cooldown_remaining')} lượt nữa)!", ephemeral=True)
            game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô — CHỈ sau khi chắc chắn không bị chặn cooldown.
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            await ctx.send(f"🎯 Nhắm TỤ LỰC Quái {target}: **{result['damage']}** dmg.", ephemeral=True)
            await self._announce_slash_action(ctx, f"TỤ LỰC ({target})")

        await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="clash", description="Chủ động lao vào Đụng độ (Clash)")
    async def clash(self, ctx: commands.Context, target: int = None):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None: return await ctx.send("❌ Không ở trong trận!", ephemeral=True)
        if await self._room_lobby_locked(ctx, mode, key): return

        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)
        if game.is_tank_locked(author.id): return await ctx.send("🛡️ Bạn đang trong trạng thái **PHÒNG THỦ TUYỆT ĐỐI** — chỉ có thể dùng `/block`!", ephemeral=True)

        if game.players[author.id].get("clash_cooldown", 0) > 0:
            return await ctx.send("⏳ Kỹ năng Đụng Độ (`/clash`) đang trong thời gian hồi (1 Lượt)!", ephemeral=True)

        if mode == "pvp":
            target_part = _resolve_pending_target_part(game, author.id, target)
            dmg = game.roll_attack(author.id, target_part)
            game.use_slot(author.id)  # 🎰 tiêu 1 Ô Hành Động của turn hiện tại.
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            # Nếu đang Ăn Mòn và vừa Proc EGO (roll_attack đã tự đổi action["type"] thành
            # "ego"), KHÔNG được ghi đè lại thành "clash" — để nguyên hiệu ứng/sát thương
            # EGO đã proc. Cooldown /clash vẫn tính bình thường vì người chơi vẫn đã dùng
            # lệnh này.
            if game.players[author.id]["action"]["type"] != "ego":
                game.players[author.id]["action"]["type"] = "clash"
            # 🎰 CHECKPOINT 5c — KHÔNG set clash_cooldown NGAY ở đây nữa: vòng Ô này CÓ
            # THỂ bị ép thành One-Sided (đối phương đã hết Ô), lúc đó theo đúng yêu cầu
            # đã chốt, Clash bị ép One-Sided KHÔNG tính là "đã chủ động Clash" (xử lý y
            # hệt 1 đòn /attack thường về cooldown). Gắn cờ CHỜ, quyết định thật ở
            # Battle.apply_pending_clash_cooldowns() (gọi trong /result NGAY TRƯỚC
            # resolve_turn(), lúc đó mới biết chắc đối phương có nộp action vòng này
            # hay không). Không áp dụng cho nhánh "ego" ở trên vì lúc đó action["type"]
            # đã là "ego", không phải "clash" nữa — nhưng vẫn set cờ vô hại (Battle chỉ
            # đọc cờ này khi action còn tồn tại, "ego" cũng có thể mang cờ thừa nhưng
            # apply_pending_clash_cooldowns() chỉ set "clash_cooldown", không đụng gì
            # khác tới EGO, nên an toàn).
            game.players[author.id]["action"]["pending_clash_cooldown"] = True
            await ctx.send(f"⚔️ CLASH: **{dmg}** dmg.{_target_part_label(game, author.id, target_part)}", ephemeral=True)
            await self._announce_slash_action(ctx, "CLASH")
        elif mode == "pve":
            target = _resolve_pending_target(game, author.id, target)
            dmg = game.roll_attack(author.id, target)
            if dmg == "invalid_target": return await ctx.send(f"❌ Quái {target} chết hoặc sai!", ephemeral=True)
            game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô Hành Động của turn hiện tại.
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            # ⚠️ Theo quyết định thiết kế đã chốt: /clash trong Dungeon nhắm 1 Quái cụ
            # thể (không phải "đối thủ chung" như PvP, và Quái không có action riêng để
            # so sánh One-Sided) — GIỮ NGUYÊN set clash_cooldown=2 ngay lúc gõ lệnh như
            # trước Checkpoint 9, KHÔNG áp dụng pending_clash_cooldown/one-sided ở đây.
            if game.players[author.id]["action"]["type"] != "ego":
                game.players[author.id]["action"]["type"] = "clash"
            game.players[author.id]["clash_cooldown"] = 2
            await ctx.send(f"⚔️ Nhắm CLASH Quái {target}: **{dmg}** dmg.", ephemeral=True)
            await self._announce_slash_action(ctx, f"CLASH ({target})")

        await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="block", description="Phòng thủ/Chặn kỹ năng")
    @app_commands.describe(target="Số thứ tự Quái muốn đỡ (bỏ trống = đỡ mọi Quái). Rodion: Fuck Off! nhắm quái đó")
    async def block(self, ctx: commands.Context, target: TargetOrOpponent = None):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            from core import rp_showcase
            _tgt_member = target if isinstance(target, (discord.Member, discord.User)) else None
            return await rp_showcase.run_rp_action(
                ctx, action="block", id_key=self.player_equips.get(author.id), target_member=_tgt_member
            )
        if await self._room_lobby_locked(ctx, mode, key): return

        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 7 — /block giờ chặn theo Ô CÒN LẠI (mirror /attack/skill/clash/
        # focus ở Checkpoint 5c) thay vì gate cứng "đã có action" — trước bản vá này
        # /block bị BỎ SÓT, khiến 1 người có nhiều Ô vẫn chỉ Block được 1 lần/turn dù
        # còn dư Ô, và ngược lại có thể lách gate cũ để Block "miễn phí" không tốn Ô.
        # slots_remaining() tự trả về đúng 1 cho PvE/Squad khi cơ chế Ô chưa bật, nên
        # nhánh PvE (else) không đổi hành vi gì.
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)

        # 🩸🔥 Mortenax Blade — "Nhục Thân Bất Hoại": KHÔNG được dùng /block. key_field
        # khác nhau giữa 2 engine (battle.py PvP dùng "identity_key", dungeon_battle.py
        # Dungeon/PvE dùng "equip_key") — suy ra thẳng từ `mode` ("pvp"/"pve") đã có sẵn
        # từ find_battle()/_try_start_world_pvp() ở trên, KHÔNG cần sửa gì ở 2 engine.
        key_field = "identity_key" if mode == "pvp" else "equip_key"
        if mortenax.cannot_block(game.players[author.id], key_field):
            return await ctx.send(
                "🩸 **Nhục Thân Bất Hoại** — Mortenax Blade không thể dùng `/block`! Chỉ có thể "
                "`/attack`, `/skill`, `/clash` hoặc `/ego`.",
                ephemeral=True,
            )

        # 🎯 MỌI id: `!block <số quái>` chỉ đỡ đòn của ĐÚNG quái đó (như /attack /clash nhắm quái).
        # Bỏ trống số = đỡ mọi quái như cũ. Chỉ áp dụng Dungeon (PvP chỉ có 1 đối thủ).
        _rod_t = None
        if mode == "pve" and target is not None:
            _rod_t = target
            if _rod_t not in game.enemies or game.enemies[_rod_t]["hp"] <= 0:
                return await ctx.send(f"❌ Quái {_rod_t} chết hoặc sai!", ephemeral=True)
        block_val = game.roll_block(author.id)
        if _rod_t is not None:
            game.players[author.id]["def_target"] = _rod_t
        game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô Hành Động của turn hiện tại (PvP lẫn PvE).
        await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
        if game.players[author.id].get(key_field) == rodion.RODION_KEY:
            _lbl = f" → Quái {_rod_t}" if _rod_t is not None else ""
            await ctx.send(f"🔫 **FUCK OFF!**{_lbl} (Defense 1): **{block_val}** — 2 Coin, chỉ Clash đòn của quái đã nhắm; tốn Eye khi nó đánh bạn.", ephemeral=True)
            await self._announce_slash_action(ctx, f"FUCK OFF!{_lbl}")
        else:
            _lbl = f" → Quái {_rod_t}" if _rod_t is not None else ""
            await ctx.send(f"🛡️ BLOCK{_lbl}: **{block_val}**.", ephemeral=True)
            await self._announce_slash_action(ctx, f"BLOCK{_lbl}")

        await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="evade", description="Cơ hội né đòn (Dựa vào Sanity)")
    @app_commands.describe(
        target="Số thứ tự Quái muốn né (bỏ trống = né mọi Quái) HOẶC @mention (World PvP). Rodion: Precognition nhắm quái đó",
        opponent="[World PvP] @mention người chơi khác NGOÀI trận — chỉ cần bạn đã /equip 1 id"
    )
    async def evade(self, ctx: commands.Context, target: TargetOrOpponent = None, opponent: TargetOrOpponent = None):
        target, opponent = _split_target_opponent(target, opponent)
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            if opponent is not None:
                mode, key, game = await self._try_start_world_pvp(ctx, opponent)
                if game is None: return
            else:
                return await ctx.send("❌ Không ở trong trận!", ephemeral=True)

        if await self._room_lobby_locked(ctx, mode, key): return
        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 7 — /evade giờ chặn theo Ô CÒN LẠI, mirror /block ngay trên và
        # /attack/skill/clash/focus ở Checkpoint 5c — cùng lý do bị BỎ SÓT ở /block.
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)
        if game.is_tank_locked(author.id): return await ctx.send("🛡️ Bạn đang trong trạng thái **PHÒNG THỦ TUYỆT ĐỐI** — chỉ có thể dùng `/block`!", ephemeral=True)

        # 🩸🔥 Mortenax Blade — "Nhục Thân Bất Hoại": KHÔNG được dùng /evade, mirror
        # ĐÚNG check /block ở trên (cùng lý do thiết kế, xem mortenax.cannot_evade()).
        key_field = "identity_key" if mode == "pvp" else "equip_key"
        if mortenax.cannot_evade(game.players[author.id], key_field):
            return await ctx.send(
                "🩸 **Nhục Thân Bất Hoại** — Mortenax Blade không thể dùng `/evade`! Chỉ có thể "
                "`/attack`, `/skill`, `/clash` hoặc `/ego`.",
                ephemeral=True,
            )

        # 🎯 MỌI id: `!evade <số quái>` chỉ né đòn của ĐÚNG quái đó; bỏ trống = né mọi quái như cũ.
        _rod_t = None
        if mode == "pve" and target is not None:
            _rod_t = target
            if _rod_t not in game.enemies or game.enemies[_rod_t]["hp"] <= 0:
                return await ctx.send(f"❌ Quái {_rod_t} chết hoặc sai!", ephemeral=True)
        game.set_evade(author.id)
        if _rod_t is not None:
            game.players[author.id]["def_target"] = _rod_t
        game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô Hành Động của turn hiện tại (PvP lẫn PvE).
        await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
        if game.players[author.id].get(key_field) == rodion.RODION_KEY:
            _lbl = f" → Quái {_rod_t}" if _rod_t is not None else ""
            await ctx.send(f"💨 **PRECOGNITION**{_lbl} (Defense 2) — chỉ né đòn của quái đã nhắm; tốn Eye/nhận Poise khi nó đánh bạn.", ephemeral=True)
            await self._announce_slash_action(ctx, f"PRECOGNITION{_lbl}")
        else:
            _lbl = f" → Quái {_rod_t}" if _rod_t is not None else ""
            await ctx.send(f"💨 EVADE{_lbl} (Né đòn).", ephemeral=True)
            await self._announce_slash_action(ctx, f"EVADE{_lbl}")

        await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="skill", description="Dùng Skill")
    @app_commands.describe(
        target="Số thứ tự Quái trong Dungeon (bỏ qua nếu PvP) HOẶC @mention người chơi (World PvP)",
        opponent="Ô phụ — chỉ cần điền nếu bạn muốn nhập CẢ số Quái LẪN @mention cùng lúc, thường bỏ trống"
    )
    async def skill(self, ctx: commands.Context, skill_name: str, target: TargetOrOpponent = None, opponent: TargetOrOpponent = None):
        target, opponent = _split_target_opponent(target, opponent)
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            from core import rp_showcase
            return await rp_showcase.run_rp_action(
                ctx, action="skill", id_key=self.player_equips.get(author.id), target_member=opponent, skill_query=skill_name
            )

        if await self._room_lobby_locked(ctx, mode, key): return
        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)
        if game.is_tank_locked(author.id): return await ctx.send("🛡️ Bạn đang trong trạng thái **PHÒNG THỦ TUYỆT ĐỐI** — chỉ có thể dùng `/block`!", ephemeral=True)

        if mode == "pvp":
            target_part = _resolve_pending_target_part(game, author.id, target)
            result = game.roll_skill(author.id, skill_name, target_part)
        else:
            target_part = None
            target = _resolve_pending_target(game, author.id, target)
            result = game.roll_skill(author.id, skill_name, target)

        if not result.get("ok"):
            reason = result.get("reason")
            if reason == "not_found":
                return await ctx.send("❌ Không tìm thấy Skill này! Hãy gõ đúng số thứ tự (1, 2, 3...) hoặc đúng tên Skill.", ephemeral=True)
            if reason == "panic":
                return await ctx.send("❌ Bạn đang **Hoảng Loạn** (Sanity ≤ -20) nên không thể dùng Skill!", ephemeral=True)
            if reason == "garion_locked":
                return await ctx.send("🔒 Bạn đang bị **LOCK** (Garion khóa cứng toàn bộ Skill/E.G.O trong lượt này)!", ephemeral=True)
            if reason == "ryoshu_locked":
                # 🕸️ RYŌSHŪ — "Rend Space - String Connection" (S3-3) LUÔN auto-only;
                # "Rend Space" (S3-2) chỉ mở khoá tay được ĐÚNG 1 lượt ngay sau khi Dihui
                # Star's Blade vừa tự kích hoạt (xem core/battle.py + core/dungeon_battle.py
                # ::_maybe_ryoshu_dihui_auto_trigger()). 2 message riêng để người chơi hiểu
                # đúng lý do thay vì tưởng bot lỗi.
                skill_obj = result.get("skill")
                skill_name_locked = skill_obj.name if skill_obj is not None else "Skill này"
                if skill_name_locked == "Rend Space - String Connection":
                    return await ctx.send(
                        "❌ **Rend Space - String Connection** chỉ tự động kích hoạt qua "
                        "**Dihui Star's Blade** (đủ DSB, xem `/guide_dungeon`), không dùng tay được!",
                        ephemeral=True,
                    )
                return await ctx.send(
                    "❌ **Rend Space** chỉ mở khoá được ĐÚNG 1 lượt ngay sau khi **Dihui Star's Blade** "
                    "vừa tự kích hoạt cuối lượt trước — chưa tới lúc đó thì chưa dùng tay được!",
                    ephemeral=True,
                )
            if reason == "rien_needs_hermes":
                # 🕷️ RIEN (người chơi) — Furioso cần đủ 9 Procuration [Hermes] (xem core/rien_state.py::player_skill_gate).
                return await ctx.send(
                    f"❌ Furioso chỉ dùng được khi đủ **9 Procuration [Hermes]** (hiện **{result.get('hermes', 0)}/9**). "
                    "Mỗi skill tấn công khác nhau bạn dùng sẽ +1 Hermes!",
                    ephemeral=True,
                )
            if reason == "rodion_locked":
                # 🕷️ RODION — Disposal / Sezionatura di Cervo bị khoá theo điều kiện (xem core/rodion.py).
                skill_obj = result.get("skill")
                skill_name_locked = skill_obj.name if skill_obj is not None else "Skill này"
                if skill_name_locked == "Disposal":
                    return await ctx.send(
                        "❌ **Disposal** chỉ lên Dashboard sau khi **Eye of Precognition** chuyển sang "
                        "**Overheat**, hoặc sau khi hạ một mục tiêu **Game Target**!",
                        ephemeral=True,
                    )
                return await ctx.send(
                    "❌ **Sezionatura di Cervo** chỉ dùng được khi đã **hết Acceleration Round** "
                    "(lúc đó \"I'll Gladly Blast a Hole Through Ya\" tự chuyển thành Cervo)!",
                    ephemeral=True,
                )
            if reason == "ryoshu_needs_severance":
                # 🕸️ RYŌSHŪ — "Tripleslash - Echoshear"/"Rend Space - Echoshear" cần
                # String Severance >= 1 (chỉ tích được khi có đồng đội tử trận trong
                # Dungeon) — xem core/battle.py/core/dungeon_battle.py::roll_skill().
                skill_obj = result.get("skill")
                skill_name_locked = skill_obj.name if skill_obj is not None else "Skill này"
                return await ctx.send(
                    f"❌ **{skill_name_locked}** chỉ dùng được khi đang mang ÍT NHẤT 1 stack "
                    "**String Severance (絕緣)** — chỉ tích được trong Dungeon khi có đồng đội "
                    "tử trận. Ở PvP (không có đồng đội) Skill này luôn bị khoá.",
                    ephemeral=True,
                )
            if reason == "invalid_target":
                return await ctx.send(f"❌ Quái {target} đã chết hoặc không tồn tại!", ephemeral=True)
            if reason == "cooldown":
                cd = result.get("cooldown_remaining", "?")
                return await ctx.send(f"⏳ Skill này đang hồi chiêu ({cd} lượt nữa)!", ephemeral=True)
            if reason == "not_enough_dice":
                need, have = result.get("dice_required", "?"), result.get("dice_current", "?")
                return await ctx.send(
                    f"🎲 Không đủ Dice! Skill này cần **{need}** 🎲 nhưng bạn chỉ còn **{have}**/6 — "
                    f"dùng `/attack`, `/block`, `/evade` hoặc `/focus` để hồi thêm Dice (1-2 mỗi lần).",
                    ephemeral=True,
                )
            if reason == "needs_follow_up":
                # ➡️ GATE thật của Follow-Up Coin (xem core/battle.py + core/dungeon_battle.py
                # ::roll_skill()) — Skill mang Follow-Up Coin (data/coin_kit.py) chỉ dùng được
                # khi ĐANG có cờ Follow-Up (has_follow_up()), tức phải dùng ĐÚNG 1 Skill khác
                # cấp Follow-Up cho id đó ở lượt trước (VD Heishou Pack Adept: "Traceless to
                # Sight and Sound Alike." cấp Follow-Up cho "It Shall be Done." tiêu thụ).
                skill_obj = result.get("skill")
                skill_label = f"**{skill_obj.name}**" if skill_obj is not None else "Skill này"
                return await ctx.send(
                    f"➡️ {skill_label} chỉ dùng được khi đang có hiệu ứng **[Follow-Up]** — "
                    f"hãy dùng đúng Skill cấp Follow-Up cho Id này trước, rồi thử lại ngay lượt sau!",
                    ephemeral=True,
                )
            return await ctx.send("❌ Lỗi không xác định khi dùng Skill!", ephemeral=True)

        game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô — chỉ khi Skill THẬT SỰ thi triển (ok=True), PvP lẫn PvE.
        await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.

        ardor = result.get("ardor")
        part_note = _target_part_label(game, author.id, target_part)
        if ardor:
            extra_lines = [f"✨ **[ĂN MÒN] {result['skill'].name}**: **{result['damage']}** dmg (gồm +{ardor['dmg_bonus']} từ Uy lực/Wrath).{part_note}"]
            if ardor["burn_applied_to_target"] > 0:
                extra_lines.append(f"🔥 Gây thêm **{ardor['burn_applied_to_target']}** Bỏng lên mục tiêu.")
            extra_lines.append(f"🔥 Bản thân nhận **{ardor['self_burn_gain']}** Bỏng (Wrath Reson. lượt này: {ardor['wrath_reson']}).")
            if ardor["wrath_up_triggered"]:
                extra_lines.append("⚠️ Bỏng bản thân đã vượt ngưỡng — nhận **Wrath DMG Up** cho lượt Skill kế tiếp!")
            await ctx.send("\n".join(extra_lines), ephemeral=True)
        else:
            display_name = result.get("display_skill_name", result["skill"].name)
            hb_variant = result.get("hardblood_variant")
            bh_stage = result.get("bloodied_hand_stage", 1)
            bh_bonus = result.get("bloodied_hand_dmg_bonus", 0)
            poise_crit = result.get("poise_crit", False)
            poise_note = " (🏹 **Poise Nổ!**)" if poise_crit else ""
            if hb_variant:
                await ctx.send(
                    f"🩸 **[HARDBLOOD {hb_variant['stage']}]** **{display_name}**: **{result['damage']}** dmg "
                    f"(gồm +{hb_variant['dmg_bonus']} nhờ Hardblood){poise_note}!{part_note}",
                    ephemeral=True
                )
            elif bh_stage > 1:
                await ctx.send(
                    f"🩸 **[BLOODIED HAND {bh_stage}]** **{display_name}**: **{result['damage']}** dmg "
                    f"(gồm +{bh_bonus} nhờ Ngưỡng Máu){poise_note}!{part_note}",
                    ephemeral=True
                )
            else:
                await ctx.send(f"✨ Dùng **{display_name}**: **{result['damage']}** dmg{poise_note}.{part_note}", ephemeral=True)
        await self._announce_slash_action(ctx, f"SKILL: {result.get('display_skill_name', result['skill'].name)}")

        await self._check_and_auto_result(ctx, author, mode, key, game)

    # =================================================================
    # 🔍 /check — trinh sát 1 mục tiêu:
    #   - Dungeon/Đợt Tràn (mode=="pve"): LOẠI hành động lượt này (Quái là AI, đã roll
    #     sẵn — biết trước) + khoảng ATK/DEF chung của Identity. TUYỆT ĐỐI KHÔNG lộ
    #     dmg/block THẬT đã roll (xem docstring DungeonRun.enemy_intel() ở
    #     core/dungeon_battle.py). Hiện CÔNG KHAI ra kênh (ephemeral=False) — cả team
    #     cùng xem chung 1 lần trinh sát, không cần mỗi người tự gõi lại.
    #   - PvP/World Corrosion Battle (mode=="pvp"): đối thủ là NGƯỜI THẬT tự chọn hành
    #     động độc lập cùng lượt — KHÔNG được lộ hành động họ vừa/sắp chọn (phá vỡ
    #     tính công bằng đoán bài), nên CHỈ hiện khoảng ATK/DEF CHUNG tĩnh + HP/Sanity/
    #     Clash cooldown (core/battle.py::Battle.opponent_intel()), KHÔNG có mục "Hành
    #     động lượt này". Luôn ẨN (ephemeral=True) — chỉ người gõi lệnh thấy, vì đây là
    #     thông tin trinh sát riêng của họ, không phải thông báo chung cả 2 bên PvP.
    # =================================================================
    # =================================================================
    # 🎯 !slots / !aim — nhắm & xem THEO Ô (Dungeon). Thấy cả Ô của bạn lẫn Ô của Quái: Speed từng Ô, Ô nào
    # nhắm ai, cặp nào sẽ Clash. Chỉ Clash khi hai Ô NHẮM NGƯỢC NHAU và Speed không chênh quá cao.
    # =================================================================
    def _slot_pages(self, game, uid, focus_enemy=None, title="🎰 Sơ Đồ Nhắm"):
        """Sơ đồ nhắm nhiều Quái: MỖI Ô của bạn nhắm Quái/Ô nào (Clash hay một chiều, ai đang nhắm lại Ô đó) + MỖI Quái
        từng Ô nhắm ai. Tự tách trang như sách khi quá 1024 ký tự/field hoặc nhiều Quái."""
        ov = game.slot_overview(uid)
        my_name = game.players[uid].get("name", "Bạn")
        head, mine, enemies = _slot_phase.format_aim_map(ov, my_name, focus_enemy)
        _ph = _prescript_head_lines(game)
        if _ph:
            head = "\n".join(_ph) + "\n\n" + head
        sections = list(mine) + [(name, text) for _eid, name, text in enemies]
        _gap = _slot_phase.SPEED_ONE_SIDED_GAP
        _gap_txt = "" if _gap >= 99 else f" và chênh tốc < {_gap}"
        return build_book_pages(
            sections, title=title, color=0x5865F2, description=head, per_page=4,
            footer=f"⚡ = Speed Ô (tung mỗi turn). Clash khi 2 Ô nhắm NGƯỢC nhau{_gap_txt}; Ô nhanh hơn chặn hộ được Ô khác · !aim 1 2.3 · !aim 1 cover 3 · !aim auto · !skill <tên> 2.3")

    def _forecast_pages(self, game, uid, focus_enemy=None):
        """📊 Tỉ lệ thắng & Sát thương: MỖI Ô của bạn đang ghép Clash/Chặn hộ với Ô Quái -> xác suất thắng vòng đầu + Power + sát thương.
        Dùng skill bạn đã xếp ở Ô đó (slot_queue); chưa xếp thì tính theo Đánh Thường."""
        ov = game.slot_overview(uid)
        p = game.players[uid]
        queue = p.get("slot_queue") or []
        sections = []
        for s in ov.get("mine", []):
            pair = s.get("pair")
            if not pair or pair.get("kind") not in ("clash", "intercept"):
                continue
            eid, k = pair["eid"], s["slot"]
            if focus_enemy is not None and eid != focus_enemy:
                continue
            qa = queue[k] if k < len(queue) else None
            if qa and qa.get("skill_name"):
                action, skill = "skill", qa["skill_name"]
            elif qa and qa.get("type") in ("block", "evade", "ego"):   # 🌟🛡️💨 E.G.O / Block / Evade đã xếp
                action, skill = qa["type"], None
            else:
                action, skill = "attack", None
            fc = game.preview_clash_forecast(uid, action, skill, eid, my_slot=k)
            head = f"🧍 Ô {k + 1} ⚡{s['speed']} ↔ Q{eid}.Ô{pair['slot'] + 1} ⚡{pair['speed']}"
            if not fc.get("ok"):
                sections.append((head, "❌ Không dự báo được (chưa xếp skill hợp lệ?)"))
                continue
            if fc.get("no_clash"):
                sections.append((head, f"💨 **{fc['enemy_name']}** đang Né — không Clash được."))
                continue
            lo, hi = fc["power_a"]
            olo, ohi = fc["power_b"]
            dlo, dhi = fc["damage_a"]
            kind = fc.get("my_kind")
            if kind in ("block", "evade"):
                icon = "🛡️" if kind == "block" else "💨"
                dmg_line = (f"⚔️ **Counter** thắng Clash thì đánh trả: `{dlo}-{dhi}`" if fc.get("counter")
                            else f"{icon} Thắng Clash = không nhận sát thương (không đánh trả)")
            elif kind == "ego":
                per, hits = fc.get("ego_per_target"), fc.get("ego_hits", 1)
                extra = (f" (~`{per}` × {hits:g} mục tiêu" + (", ngẫu nhiên cả đồng đội ☣️" if fc.get("random_targets") else "") + ")") if per is not None else ""
                dmg_line = f"💥 **Damage** E.G.O nếu thắng: `{dlo}-{dhi}`{extra}"
            else:
                dmg_line = f"💥 **Damage** nếu thắng: `{dlo}-{dhi}` (chưa tính kháng/buff)"
            sections.append((head, (
                f"🏷️ **{fc['my_name']}** ({fc['my_coins']} xu) vs 👹 **{fc['enemy_skill']}** ({fc['opp_coins']} xu)\n"
                f"{_win_detail(fc)}\n"
                f"⚔️ Power bạn `{lo}-{hi}` · 👹 Power Quái `{olo}-{ohi}`\n"
                f"{dmg_line}")))
        if not sections:
            sections = [("📊 Chưa có cặp Clash nào", "Hãy nhắm trước: `!aim 1 2.3` rồi bấm lại.")]
        return build_book_pages(
            sections, title="📊 Tỉ lệ thắng & Sát thương", color=0xFEE75C, per_page=4,
            footer="🎲 Win Rate = mô phỏng cả Clash bằng engine thật (nhiều vòng, vỡ xu). Chưa tính Sinking/SP đổi giữa các vòng.")

    @commands.command(name="prescript", aliases=["khac", "pt"], help="Rien/Don: xem Prescript's Target hiện tại (do sắc lệnh tự giao, không chọn tay)")
    async def prescript_cmd(self, ctx: commands.Context, enemy: typing.Optional[int] = None):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or mode != "pve" or not hasattr(game, "set_rien_target"):
            return await ctx.send("❌ Chỉ dùng được khi đang trong Dungeon!", ephemeral=True)
        p = game.players.get(ctx.author.id)
        if game._is_player_don(p):   # 🌸 Don: xem Prescript's Target + [Device] + Mark của lượt này (Target do sắc lệnh tự giao)
            game.rien_player_sync()   # idempotent (stamp tầng+lượt); cũng giữ Target hợp lệ khi quái chết
            from core import don_state as _dsx
            from data import don_kit as _dk, rien_kit as _rk2
            _s = _dsx.state(p)
            _tgt = _s.get("target")
            _tname = game.enemies[_tgt]["name"] if (_tgt is not None and _tgt in game.enemies) else None
            line = (f"📜 **Prescript's Target:** {_tname} (Q{_tgt})" if _tname
                    else "📜 Chưa có Prescript's Target (không còn quái sống, hoặc lượt này bị khoá Prescript).")
            directive = _dsx.device_directive(p, _tname, f"Q{_tgt}" if _tgt is not None else None)   # 📟 Chỉ thị [Device] + tiến độ
            _marks = _s.get("marked_names") or []
            mark_line = ("\n🔷 **Mark of the Prescript:** " + ", ".join(_marks)) if _marks else ""
            note = "\n(Target do sắc lệnh tự giao, không đổi tay được.)" if enemy is not None else ""
            _emb = discord.Embed(title="📜 Prescript", description=line + "\n\n" + directive + mark_line + note,
                                 color=discord.Color.from_rgb(80, 170, 255))
            _url = _dk.IMG.get("prescript") or getattr(_rk2, "RIEN_PRESCRIPT_URL", "") or ""
            if _url:
                _emb.set_image(url=_url)
            return await ctx.send(embed=_emb)
        if not game._is_player_rien(p):
            return await ctx.send("❌ Chỉ Rien hoặc Don mới xem Prescript được.", ephemeral=True)
        game.rien_player_sync()
        from core import rien_state as _rsx
        line = _rsx.target_line(p, game.enemies, tag_q=True) or "📜 Chưa có Prescript's Target (không còn quái sống)."
        note = "\n(Target do sắc lệnh tự giao, không đổi tay được.)" if enemy is not None else ""
        from data import rien_kit as _rk
        _tgt = _rsx.state(p).get("target")
        _tname = game.enemies[_tgt]["name"] if (_tgt is not None and _tgt in game.enemies) else None
        directive = _rsx.device_directive(p, _tname, f"Q{_tgt}" if _tgt is not None else None)   # 📟 Chỉ thị [Device] + tiến độ
        _emb = discord.Embed(title="📜 Prescript", description=line + "\n\n" + directive + note, color=discord.Color.from_rgb(80, 170, 255))
        _url = getattr(_rk, "RIEN_PRESCRIPT_URL", "") or ""
        if _url:
            _emb.set_image(url=_url)
        await ctx.send(embed=_emb)

    @commands.command(name="endturn", aliases=["done"], help="Bỏ các Ô chưa dùng của turn này (coi như đã gán xong)")
    async def endturn_cmd(self, ctx: commands.Context):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or mode != "pve" or not hasattr(game, "end_slots"):
            return await ctx.send("❌ Chỉ dùng được khi đang trong Dungeon!", ephemeral=True)
        left = game.slots_remaining(ctx.author.id)
        if left <= 0:
            return await ctx.send("✅ Bạn đã gán hết Ô rồi.", ephemeral=True)
        game.end_slots(ctx.author.id)
        await ctx.send(f"⏭️ Bỏ **{left}** Ô chưa dùng. Chờ đồng đội gán xong là chuỗi Clash chạy.")
        await self._check_and_auto_result(ctx, ctx.author, mode, key, game)

    @commands.command(name="slots", aliases=["o", "slot"], help="Xem Ô + Speed của bạn VÀ của Quái, Ô nào nhắm Ô nào")
    async def slots_cmd(self, ctx: commands.Context, enemy: TargetOrOpponent = None):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or mode != "pve" or not hasattr(game, "slot_overview"):
            if game is None:
                from core import rp_showcase
                _tgt_member = enemy if isinstance(enemy, (discord.Member, discord.User)) else None
                return await rp_showcase.run_rp_action(
                    ctx, action="slots", id_key=self.player_equips.get(ctx.author.id), target_member=_tgt_member
                )
            return await ctx.send("❌ Chỉ dùng được khi đang trong Dungeon!", ephemeral=True)
        self.__dict__.setdefault("_slot_ctx", {})[ctx.author.id] = ctx   # để nút 🎯/💥 tự chạy chuỗi Clash khi gán hết Ô
        if multi_id.is_multi(game):   # 👥 xem Ô của CẢ đội
            _pages = self._party_slot_pages(game, enemy)
            if not _pages:
                return await ctx.send("❌ Không còn ID nào sống.")
            return await _send_book(ctx, _pages, ctx.author.id, forecast=(self, game, ctx.author.id, enemy))
        _pages, _file = self._slot_pages(game, ctx.author.id, enemy), None
        try:   # 🖼️ ảnh nối dây ở trang đầu
            _png = _aimd.render_png(game.slot_overview(ctx.author.id), None, "Slot map") if _aimd else None
            if _png:
                _file = discord.File(io.BytesIO(_png), filename="aim.png")
                _pages[0].set_image(url="attachment://aim.png")
        except Exception:
            logging.exception("!slots: vẽ ảnh nối dây lỗi")
            _file = None
        await _send_book(ctx, _pages, ctx.author.id, forecast=(self, game, ctx.author.id, enemy), file=_file)

    # =================================================================
    # 👥 !pslots — XEM CHUNG Ô của CẢ PARTY + Quái. CHỈ XEM: không set _slot_ctx, không có nút Win Rate/Damage,
    # không gọi _check_and_auto_result -> không bao giờ tự chạy chuỗi Clash/turn.
    # =================================================================
    def _party_slot_pages(self, game, focus_enemy=None):
        alive = [(pid, p) for pid, p in game.players.items() if p.get("hp", 0) > 0]
        if not alive:
            return None
        icon = {"clash": "⚔️ Clash", "intercept": "🛡️ Chặn hộ", "enemy_intercept": "⛔ Bị chặn", "free": "↔️ Một chiều"}
        sp = lambda v: f"⚡{v}" if v is not None else "⚡?"
        claims = {}   # (eid, ô Quái) -> ["Tên Ô3", ...]  — ai trong party đang nhắm/ghép Ô Quái đó
        presc_by_enemy = {}   # eid Quái -> [tên người chơi Rien/Don lấy Quái đó làm Prescript's Target]
        sections, ready = [], 0
        first_ov = None
        for pid, p in alive:
            ov = game.slot_overview(pid)
            first_ov = first_ov or ov
            name = p.get("name", f"#{pid}")
            left = game.slots_remaining(pid)
            total = game.slots_total(pid)
            ready += 1 if left <= 0 else 0
            rows = []
            for s in ov.get("mine", []):
                k = s["slot"]
                flag = s.get("plan") or ("đã gán" if s.get("used") else "trống")
                pr = s.get("pair") or {}
                line = f"**Ô {k + 1}** {sp(s.get('speed'))} · {flag}"
                if pr.get("kind") in icon:
                    line += f" ➜ Q{pr['eid']}.Ô{pr['slot'] + 1} {icon[pr['kind']]}"
                    claims.setdefault((pr["eid"], pr["slot"]), []).append(f"{name} Ô{k + 1}")
                elif s.get("aim_enemy") is not None:
                    aj = s.get("aim_slot")
                    line += f" ➜ Q{s['aim_enemy']}" + (f".Ô{aj + 1}" if aj is not None else "") + " (nhắm)"
                    claims.setdefault((s["aim_enemy"], aj), []).append(f"{name} Ô{k + 1}")
                rows.append(line)
            presc = ""
            try:   # 📜 Rien / 🌸 Don: mỗi người có Prescript's Target RIÊNG (sắc lệnh tự giao, hai bên khác nhau)
                _tag, _tg = None, None
                if getattr(game, "_is_player_don", lambda _p: False)(p):
                    from core import don_state as _dsx
                    _tag, _tg = "🌸 Don", _dsx.state(p).get("target")
                elif getattr(game, "_is_player_rien", lambda _p: False)(p):
                    from core import rien_state as _rsx
                    _tag, _tg = "📜 Rien", _rsx.state(p).get("target")
                if _tag:
                    _tn = game.enemies[_tg]["name"] if (_tg is not None and _tg in game.enemies) else None
                    presc = f"{_tag} · Prescript's Target: " + (f"**{_tn}** (Q{_tg})" if _tn else "chưa có")
                    if _tn:
                        presc_by_enemy.setdefault(_tg, []).append(f"{name} ({_tag.split(' ')[1]})")
            except Exception:
                presc = ""
            if presc:
                rows.insert(0, presc)
            state = "✅ xong" if left <= 0 else f"⏳ còn {left} Ô"
            sections.append((f"🧍 {name} · {total} Ô · {state}", "\n".join(rows) or "—"))
        for q in (first_ov or {}).get("enemies", []):
            if focus_enemy is not None and q["id"] != focus_enemy:
                continue
            rows = []
            if presc_by_enemy.get(q["id"]):
                rows.append("💠 Prescript's Target của: " + ", ".join(presc_by_enemy[q["id"]]))
            for x in q["slots"]:
                tn, ts = x.get("target_name"), x.get("target_slot")
                tgt = "chưa nhắm" if not tn else tn + (f" Ô{ts + 1}" if ts is not None else "")
                by = claims.get((q["id"], x["slot"])) or []
                rows.append(f"**Ô {x['slot'] + 1}** {sp(x.get('speed'))} · {x.get('type') or '?'} ➜ {tgt}"
                            + (" · bị nhắm bởi: " + ", ".join(by) if by else ""))
            sections.append((f"👹 Q{q['id']} {q.get('name', '???')}", "\n".join(rows) or "—"))
        return build_book_pages(
            sections, title="👥 Sơ Đồ Ô Cả Party", color=0x57F287, per_page=4,
            description="\n".join(_prescript_head_lines(game) + [f"✅ **{ready}/{len(alive)}** người đã gán xong Ô · chế độ XEM — không chạy turn."]),
            footer="!pslots [Quái] · nhắm: !aim · bỏ Ô thừa: !endturn")

    @commands.command(name="pslots", aliases=["partyslots", "psl"],
                      help="👥 Xem CHUNG Ô của cả party + Quái (chỉ xem, không chạy turn)")
    async def pslots_cmd(self, ctx: commands.Context, enemy: typing.Optional[int] = None):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or mode != "pve" or not hasattr(game, "slot_overview"):
            return await ctx.send("❌ Chỉ dùng được khi đang trong Dungeon!", ephemeral=True)
        pages = self._party_slot_pages(game, enemy)
        if not pages:
            return await ctx.send("❌ Không còn ai sống trong trận.", ephemeral=True)
        await _send_book(ctx, pages, ctx.author.id)

    @commands.command(name="aim", aliases=["nham_o"], help=(
        "Nhắm ĐA CHIỀU: !aim 2 3.1 (Ô 2 -> Quái 3 Ô 1) · !aim 1 cover 3 (Ô 1 CHẶN HỘ Ô 3 của bạn) · "
        "!aim 3.1 2 (ngược) · !aim auto · !aim clear · nhiều mệnh đề cách nhau bằng |"))
    async def aim_cmd(self, ctx: commands.Context, *, spec: str = ""):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or mode != "pve" or not hasattr(game, "apply_aim_clauses"):
            return await ctx.send("❌ Chỉ dùng được khi đang trong Dungeon!", ephemeral=True)
        uid = ctx.author.id
        if not spec.strip():
            return await ctx.send(
                "❌ Cú pháp `!aim`:\n"
                "• `!aim 2 3.1` — Ô 2 của bạn nhắm Quái 3, Ô 1 · `!aim 1,2 3.1` — nhiều Ô cùng nhắm\n"
                "• `!aim 1 cover 3` — Ô 1 nhắm Ô Quái đang đánh **Ô 3 của bạn** (CHẶN HỘ nếu Ô 1 nhanh hơn)\n"
                "• `!aim 3.1 2` — ngược: Ô 2 nhắm Quái 3, Ô 1 · `!aim auto` — mỗi Ô trống nhắm trả Ô đang nhắm nó\n"
                "• `!aim clear [Ô]` — bỏ nhắm · ghép nhiều mệnh đề bằng `|`", ephemeral=True)
        clauses, errors = _slot_phase.parse_aim_spec(spec, game.slots_total(uid))
        ok, err = game.apply_aim_clauses(uid, clauses) if clauses else ([], [])
        lines = ok + [f"❌ {e}" for e in errors + err]
        if not lines:
            lines = ["❌ Không hiểu lệnh nhắm."]
        last_eid = next((c["eid"] for c in reversed(clauses) if c["op"] == "aim"), None)
        if last_eid is None:   # cover/auto: lấy Quái của Ô nhắm cuối cùng vừa đặt
            _aims = (game.players[uid].get("slot_aims") or {})
            last_eid = next((v[0] for _k, v in sorted(_aims.items(), reverse=True)), None)
        text = "\n".join(lines)[:1900]
        if ok and last_eid is not None:
            view = ForecastView(self, game, uid, last_eid)
            view.message = await ctx.send(text, view=view)
        else:
            await ctx.send(text)

    @commands.command(name="cover", aliases=["chan", "che"], help="Chặn hộ: !cover <Ô của bạn> <Ô được che> (= !aim <Ô> cover <Ô được che>)")
    async def cover_cmd(self, ctx: commands.Context, my_slot: int, covered_slot: int):
        await self.aim_cmd(ctx, spec=f"{my_slot} cover {covered_slot}")

    @commands.hybrid_command(  # slash + prefix (cần còn slot trong trần 100 slash)
        name="check",
        description="Trinh sát 1 Quái (Dungeon) hoặc đối thủ (PvP) — khoảng ATK/DEF (KHÔNG lộ số thật)",
    )
    @app_commands.describe(
        action="Hành động bạn đang cân nhắc (chỉ để tham khảo, KHÔNG ảnh hưởng số liệu mục tiêu)",
        target="Số thứ tự Quái trong Dungeon; 0 hoặc bỏ trống = TẤT CẢ Quái (nhiều trang). Bỏ qua nếu đang ở PvP",
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="attack", value="attack"),
        app_commands.Choice(name="focus", value="focus"),
        app_commands.Choice(name="block", value="block"),
        app_commands.Choice(name="clash", value="clash"),
        app_commands.Choice(name="skill", value="skill"),
    ])
    async def check(self, ctx: commands.Context, action: str, target: int = 0):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            return await ctx.send(
                "❌ Bạn không ở trong trận nào (Dungeon/Đợt Tràn/PvP/World Corrosion Battle)!",
                ephemeral=True,
            )

        if mode == "pvp":
            intel = game.opponent_intel(author.id)
            if not intel.get("ok"):
                return await ctx.send("❌ Không tìm thấy đối thủ trong trận này!", ephemeral=True)

            embed = discord.Embed(
                title=f"🔍 Trinh Sát — {intel['name']}",
                description=(
                    f"🎲 Số Xu (Dice): **{intel['dice']}**\n"
                    f"⚔️ Khoảng ATK (chung): `{intel['atk_min']}-{intel['atk_max']}` (Level `{intel['atk_level']}`)\n"
                    f"🛡️ Khoảng DEF (chung): `{intel['def_min']}-{intel['def_max']}` (Level `{intel['def_level']}`)\n"
                    f"🧠 Tinh Thần: **{intel['sanity']}**"
                ),
                color=0x5865F2,
            )
            embed.add_field(name="❤️ HP", value=f"{intel['hp']}/{intel['max_hp']}", inline=True)
            if intel.get("clash_cooldown", 0) > 0:
                embed.add_field(name="⏳ Clash Cooldown", value=f"{intel['clash_cooldown']} lượt", inline=True)
            embed.set_footer(text="🔍 PvP: KHÔNG hiện hành động lượt này của đối thủ (thông tin bí mật) — chỉ khoảng ATK/DEF chung tĩnh theo Identity.")
            return await ctx.send(embed=embed, ephemeral=True)

        if mode != "pve":
            return await ctx.send("❌ Không xác định được loại trận hiện tại!", ephemeral=True)

        # 🔍 Trinh sát NHIỀU Quái trong 1 lần: target=0 -> mọi Quái còn sống; mỗi Quái 1 mục, quá 1024 ký tự thì tách
        # field "(tiếp)", quá nhiều Quái thì chia TRANG như sách (nút ◀ ▶).
        try:
            _ov = game.slot_overview(author.id)
            _, _mine_sec, _en_sec = _slot_phase.format_aim_map(_ov, game.players[author.id].get("name", "Bạn"))
            rows_by_eid = {eid: text for eid, _name, text in _en_sec}
        except Exception:
            rows_by_eid = {}
        ids = [target] if target and target > 0 else sorted(game.enemies)
        sections = []
        for eid in ids:
            intel = game.enemy_intel(eid)
            if not intel.get("ok"):
                if target and target > 0:
                    return await ctx.send(f"❌ Quái {target} không tồn tại hoặc đã chết!", ephemeral=True)
                continue
            sections.append((f"👹 Q{eid} {intel['name']}", self._check_enemy_text(intel, rows_by_eid.get(eid))))
        if not sections:
            return await ctx.send("❌ Không còn Quái nào còn sống để trinh sát!", ephemeral=True)
        title = f"🔍 Trinh Sát — {len(sections)} Quái" if len(sections) > 1 else "🔍 Trinh Sát"
        pages = build_book_pages(
            sections, title=title, color=0x5865F2, per_page=3,
            footer="🎯 = ước lượng co hẹp quanh số ĐÃ ROLL (đổi mỗi lượt, KHÔNG lộ số chính xác) · ⚔️/🛡️ = khoảng chung tĩnh theo Identity")
        # 📢 Dungeon/Đợt Tràn — CÔNG KHAI ra kênh: cả team cùng xem chung 1 lần trinh sát.
        await _send_book(ctx, pages, author.id)

    @staticmethod
    def _check_enemy_text(intel: dict, rows_text: str | None) -> str:
        """Nội dung trinh sát 1 Quái (HP, hành động, ATK/DEF, chiêu riêng, Cooldown, Ô nhắm) — 1 mục trong /check."""
        action_labels = {
            "attack": "⚔️ Đánh Thường", "clash": "⚔️ Đụng Độ (Clash)", "block": "🛡️ Phòng Thủ (Block)",
            "evade": "💨 Né Tránh (Evade)", "skill": f"🌀 Chiêu Thức Riêng — {intel.get('skill_name', '???')}",
        }
        at = intel["action_type"]
        atk_label = "🎯 ATK lượt này" if at in ("attack", "clash") else "⚔️ ATK (chung)"
        def_label = "🎯 DEF lượt này" if at == "block" else "🛡️ DEF (chung)"
        lines = [
            f"**{action_labels.get(at, f'❓ {at}')}** · 🎲 {intel['dice']} xu · ❤️ {intel['hp']}/{intel['max_hp']} · 🧠 {intel['sanity']}",
            f"{atk_label}: `{intel['atk_min']}-{intel['atk_max']}` · {def_label}: `{intel['def_min']}-{intel['def_max']}`",
        ]
        if intel.get("skill_dice"):
            lines.append(f"🎯 Chiêu riêng: {intel['skill_dice']} xu · DMG `{intel['skill_dmg_min']}-{intel['skill_dmg_max']}`")
        if intel.get("clash_cooldown", 0) > 0:
            lines.append(f"⏳ Clash Cooldown: {intel['clash_cooldown']} lượt")
        if rows_text:
            lines.append("**Ô → nhắm ai:**")
            lines.append(rows_text)
        return "\n".join(lines)

    # =================================================================
    # 🎯 /nham — xem trước khoảng Power Clash (core/coinflip.py) dự kiến của MÌNH,
    # TRƯỚC KHI đánh thật (KHÔNG roll, KHÔNG tiêu lượt):
    #   - Dungeon/Đợt Tràn (mode=="pve"): so với 1 Quái — Quái là AI đã roll sẵn hành
    #     động lượt này (biết trước), nên khoảng ATK/DEF hiển thị có thể co hẹp "Ước
    #     Lượng Lượt Này" quanh số thật (enemy_intel()). CÔNG KHAI ra kênh.
    #   - PvP/World Corrosion Battle (mode=="pvp"): so với đối thủ thật —
    #     Battle.opponent_intel() KHÔNG hé lộ hành động lượt này của họ (bí mật, xem
    #     docstring hàm đó), nên khoảng ATK/DEF của đối thủ LUÔN là khoảng CHUNG tĩnh
    #     theo Identity. Luôn ẨN (ephemeral=True) — chỉ người gõi lệnh thấy.
    # =================================================================
    @commands.hybrid_command(  # slash + prefix (cần còn slot trong trần 100 slash)
        name="nham",
        description="Xem trước khoảng Power Clash dự kiến của BẠN so với Quái (Dungeon) hoặc đối thủ (PvP)",
    )
    @app_commands.describe(
        action="Hành động bạn định dùng",
        target="Số thứ tự Quái trong Dungeon (bỏ qua nếu đang ở PvP/World Corrosion Battle)",
        skill_name="Chỉ cần điền nếu action = skill (tên hoặc số thứ tự Skill)",
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="attack", value="attack"),
        app_commands.Choice(name="focus", value="focus"),
        app_commands.Choice(name="block", value="block"),
        app_commands.Choice(name="clash", value="clash"),
        app_commands.Choice(name="skill", value="skill"),
    ])
    async def nham(self, ctx: commands.Context, action: str, target: int = 1, skill_name: str = None):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            return await ctx.send(
                "❌ Bạn không ở trong trận nào (Dungeon/Đợt Tràn/PvP/World Corrosion Battle)!",
                ephemeral=True,
            )

        if action == "skill" and not skill_name:
            return await ctx.send("❌ Cần điền `skill_name` khi chọn `action: skill`!", ephemeral=True)

        preview = game.preview_player_power(author.id, action, skill_name)
        if not preview.get("ok"):
            reason_msgs = {
                "not_in_battle": "❌ Bạn không có trong trận này!",
                "missing_skill_query": "❌ Cần điền `skill_name`!",
                "skill_not_found": "❌ Không tìm thấy Skill này — gõ đúng số thứ tự hoặc tên!",
                "invalid_action_type": "❌ Hành động không hợp lệ!",
            }
            return await ctx.send(reason_msgs.get(preview.get("reason"), "❌ Có lỗi xảy ra!"), ephemeral=True)

        # 🎲 KHOẢNG ROLL CỦA MÌNH (sát thương/phòng thủ THẬT — KHÁC HẲN Power Clash) —
        # dùng chung cho CẢ 2 nhánh pve/pvp bên dưới, không phụ thuộc mode.
        is_block_preview = action == "block"
        my_dmg_label = "Khoảng DEF của bạn" if is_block_preview else "Khoảng ATK của bạn"
        my_dmg_min = preview["def_min"] if is_block_preview else preview["atk_min"]
        my_dmg_max = preview["def_max"] if is_block_preview else preview["atk_max"]
        my_roll_line = f"🎲 {my_dmg_label}: `{my_dmg_min}-{my_dmg_max}` (mỗi Xu trúng)"
        action_display = f"Skill: {preview.get('skill_name')}" if action == "skill" else action_labels_display(action)
        my_range_line = (
            f"⚔️ Power dự kiến của bạn: `{preview['power_min']}-{preview['power_max']}` "
            f"(kỳ vọng ~**{preview['power_expected']}**, Level `0-{preview['level']}`/Coin "
            f"(x{preview['sanity_multiplier']} Sanity), {preview['dice']} Xu)\n{my_roll_line}"
        )
        if preview.get("sin_bonus_preview"):
            my_range_line += f"\n🩸 Sin Resonance: dự kiến +{preview['sin_bonus_preview']} Power/Coin nếu đủ chuỗi 3 Skill cùng hệ."

        if mode == "pvp":
            intel = game.opponent_intel(author.id)
            if not intel.get("ok"):
                return await ctx.send("❌ Không tìm thấy đối thủ trong trận này!", ephemeral=True)

            # Power dự kiến của đối thủ — CÙNG công thức Coin THẬT (roll [0, Level] co
            # giãn theo Sanity) như phía mình, nhưng LUÔN suy theo ATK Level (opponent_
            # intel() không/không được hé lộ họ đang định Attack hay Block lượt này —
            # xem docstring hàm đó), khớp đúng cách nhánh Dungeon bên dưới cũng chỉ suy
            # theo atk_level của Quái.
            # ⚔️ Engine v2: xác suất THẮNG VÒNG TUNG XU ĐẦU (tính chính xác, không mô phỏng) —
            # Hopeless <10% · Struggling 10-40% · Neutral 40-60% · Favored 60-90% · Dominating >90%.
            fc = game.preview_clash_forecast(author.id, action, skill_name)
            if not fc.get("ok"):
                return await ctx.send("❌ Không dự báo được Clash lúc này!", ephemeral=True)
            my_lo, my_hi = fc["power_a"]
            op_lo, op_hi = fc["power_b"]
            dmg_lo, dmg_hi = fc["damage_a"]
            opp_roll_line = (
                f"🆚 ⚔️ Khoảng ATK của đối thủ: `{intel['atk_min']}-{intel['atk_max']}` · "
                f"🛡️ Khoảng DEF: `{intel['def_min']}-{intel['def_max']}` (khoảng chung, KHÔNG lộ hành động lượt này)"
            )
            sin_line = f"\n🩸 Sin Resonance: +{fc['sin_bonus']} Power nếu đủ chuỗi." if fc.get("sin_bonus") else ""
            embed = discord.Embed(
                title=f"🎯 Xem Trước Clash — {action_display} vs {intel['name']}",
                description=(
                    f"⚔️ Power của bạn: `{my_lo}-{my_hi}` ({fc['my_coins']} xu)\n"
                    f"🆚 Power đối thủ (nếu đánh thường): `{op_lo}-{op_hi}` ({fc['opp_coins']} xu)\n"
                    f"💥 Sát thương một chiều nếu thắng: `{dmg_lo}-{dmg_hi}` (chưa tính kháng/buff)\n{opp_roll_line}{sin_line}\n\n"
                    f"**{fc['label']}** — thắng vòng đầu **{fc['p_win']:.0%}** · hoà {fc['p_tie']:.0%} · thua {fc['p_lose']:.0%}"
                ),
                color=0xFEE75C,
            )
            if fc.get("my_effect_lines"):  # toàn bộ hiệu ứng skill của bạn theo mốc, để chọn skill
                embed.add_field(name="📋 Hiệu ứng skill của bạn", value=_clash_v2_effect_lines(fc["my_effect_lines"]), inline=False)
            if fc.get("effect_logs"):  # [On Use] đã cộng vào Power ở trên (chế độ chỉ tính, chưa áp status thật)
                embed.add_field(name="📜 Hiệu ứng skill (đã tính vào Power)",
                                value=_clash_v2_effect_lines(fc["effect_logs"]), inline=False)
            embed.set_footer(text="🎲 Xác suất = thắng VÒNG TUNG XU ĐẦU (xu ngửa/sấp theo Sanity). Clash còn nhiều vòng nên đây chưa phải kết quả cuối. PvP: KHÔNG lộ hành động của đối thủ.")
            return await ctx.send(embed=embed, ephemeral=True)

        if mode != "pve":
            return await ctx.send("❌ Không xác định được loại trận hiện tại!", ephemeral=True)

        intel = game.enemy_intel(target)
        if not intel.get("ok"):
            return await ctx.send(f"❌ Quái {target} không tồn tại hoặc đã chết!", ephemeral=True)

        # ⚔️ Engine v2: xác suất thắng VÒNG ĐẦU với đúng SKILL Quái đã chọn lượt này (Base/Coin Power thẻ thật).
        _fc = game.preview_clash_forecast(author.id, action, skill_name, target) \
            if hasattr(game, "preview_clash_forecast") else {"ok": False}
        if _fc.get("ok") and _fc.get("no_clash"):
            return await ctx.send(f"💨 **{_fc['enemy_name']}** đang định **Né** — không thể Clash lượt này.")
        if _fc.get("ok"):
            my_lo, my_hi = _fc["power_a"]
            op_lo, op_hi = _fc["power_b"]
            dmg_lo, dmg_hi = _fc["damage_a"]
            sin_line = f"\n🩸 Sin Resonance: +{_fc['sin_bonus']} Power nếu đủ chuỗi." if _fc.get("sin_bonus") else ""
            embed = discord.Embed(
                title=f"🎯 Xem Trước Clash — {action_display} vs {_fc['enemy_name']}",
                description=(
                    f"⚔️ Power của bạn: `{my_lo}-{my_hi}` ({_fc['my_coins']} xu)\n"
                    f"👹 Quái dùng **{_fc['enemy_skill']}**: Power `{op_lo}-{op_hi}` ({_fc['opp_coins']} xu)\n"
                    f"💥 Sát thương một chiều nếu thắng: `{dmg_lo}-{dmg_hi}` (chưa tính kháng/buff){sin_line}\n\n"
                    f"{_win_detail(_fc)}"
                ),
                color=0xFEE75C,
            )
            _sp = _fc.get("slot_pair")
            if _sp:
                _ic = {"clash": "⚔️", "no_mutual": "↔️", "speed": "💨"}.get(_sp["verdict"], "")
                embed.add_field(
                    name="🎰 Cặp Ô",
                    value=(f"{_ic} Ô **{_sp['my_slot'] + 1}** của bạn (⚡{_sp['my_speed']}) ↔ Ô **{_sp['enemy_slot'] + 1}** của Quái "
                           f"(⚡{_sp['enemy_speed']})\n{_sp['why']}"),
                    inline=False)
            if _fc.get("my_effect_lines"):
                embed.add_field(name="📋 Hiệu ứng skill của bạn", value=_clash_v2_effect_lines(_fc["my_effect_lines"]), inline=False)
            if _fc.get("enemy_effect_lines"):
                embed.add_field(name=f"👹 Hiệu ứng {_fc['enemy_skill']} (Quái)", value=_clash_v2_effect_lines(_fc["enemy_effect_lines"]), inline=False)
            if _fc.get("effect_logs"):
                embed.add_field(name="📜 Hiệu ứng skill (đã tính vào Power)",
                                value=_clash_v2_effect_lines(_fc["effect_logs"]), inline=False)
            embed.set_footer(text="🎲 Win Rate = mô phỏng cả Clash bằng engine thật (xu ngửa/sấp theo Sanity). Chưa tính Sinking/SP đổi giữa vòng. Không lộ kết quả tung xu của Quái.")
            return await ctx.send(embed=embed)

        # Power dự kiến của Quái — ước lượng ĐÚNG công thức Coin THẬT (roll [0, Level]
        # co giãn theo Sanity, xem core/coinflip.py::roll_coin()/sanity_level_multiplier())
        # như phía người chơi, KHÔNG lộ Power THẬT đã roll sẵn (enemy_intel() không trả
        # action["value"]) — Quái không dùng Skill (xem /guide_dungeon) nên KHÔNG có
        # nguồn Sin Resonance, power_bonus quái luôn là 0 trong thực tế.
        enemy_sanity_mult = sanity_level_multiplier(intel["sanity"])
        enemy_level = max(0, round(intel["atk_level"] * enemy_sanity_mult))
        enemy_power_max = intel["dice"] * enemy_level
        enemy_power_expected = round(intel["dice"] * enemy_level / 2, 1)

        status_label, status_pct = clash_status_label(preview["power_expected"], enemy_power_expected)

        # 🎲 KHOẢNG ROLL CỦA QUÁI — đọc lại enemy_intel() (ĐÃ tự co hẹp quanh số THẬT
        # enemy vừa roll sẵn cho ĐÚNG loại hành động lượt này, xem docstring
        # DungeonRun.enemy_intel()) — khoảng KHÔNG khớp hành động thật (VD DEF lúc quái
        # đang Đánh Thường) vẫn là khoảng CHUNG tĩnh của Identity, không đổi mỗi lượt.
        enemy_atk_is_live = intel["action_type"] in ("attack", "clash")
        enemy_def_is_live = intel["action_type"] == "block"
        enemy_atk_tag = "🎯" if enemy_atk_is_live else "⚔️"
        enemy_def_tag = "🎯" if enemy_def_is_live else "🛡️"
        enemy_roll_line = (
            f"👹 {enemy_atk_tag} Khoảng ATK của Quái: `{intel['atk_min']}-{intel['atk_max']}` · "
            f"{enemy_def_tag} Khoảng DEF: `{intel['def_min']}-{intel['def_max']}`"
        )

        embed = discord.Embed(
            title=f"🎯 Xem Trước Clash — {action_display} vs {intel['name']}",
            description=(
                f"{my_range_line}\n\n"
                f"👹 Power dự kiến của Quái: `0-{enemy_power_max}` (kỳ vọng ~**{enemy_power_expected}**, "
                f"Level `0-{enemy_level}`/Coin, {intel['dice']} Xu)\n{enemy_roll_line}\n\n"
                f"{status_label} ({'+' if status_pct >= 0 else ''}{status_pct}%)"
            ),
            color=0xFEE75C,
        )
        embed.set_footer(text="🎲 Power CHỈ LÀ ƯỚC LƯỢNG theo Level/Sanity/Xu (không tốn lượt) — mỗi Coin roll ngẫu nhiên trong [0, Level]. 🎯 = khoảng ATK/DEF co hẹp quanh số Quái ĐÃ roll sẵn cho lượt này (đổi mỗi lượt, không lộ số chính xác); ⚔️/🛡️ = khoảng chung tĩnh, không liên quan lượt này.")
        # 📢 Dungeon/Đợt Tràn — CÔNG KHAI ra kênh (ephemeral=False): cả team cùng xem
        # chung 1 lần xem trước Clash.
        await ctx.send(embed=embed)

    @commands.command(name="slashcount", help="[OWNER] Đếm slash command đang đăng ký (trần Discord = 100)")
    @commands.is_owner()
    async def slashcount(self, ctx: commands.Context):
        cmds = self.bot.tree.get_commands()
        by_cog: dict[str, list[str]] = {}
        for c in cmds:
            cog = getattr(getattr(c, "binding", None), "qualified_name", None) or "(không thuộc cog)"
            by_cog.setdefault(cog, []).append(c.name)
        lines = [f"Tổng slash (cấp cao nhất): {len(cmds)}/100 — còn {100 - len(cmds)} slot", ""]
        for cog, names in sorted(by_cog.items(), key=lambda kv: -len(kv[1])):
            lines.append(f"{cog} ({len(names)}): " + ", ".join(sorted(names)))
        import io
        await ctx.send(f"📊 Slash: **{len(cmds)}/100** (còn {100 - len(cmds)} slot)",
                       file=discord.File(io.BytesIO("\n".join(lines).encode("utf-8")), filename="slash_commands.txt"))

    @commands.command(name="ego", description="Tuyệt Kỹ E.G.O (Burst) — Tốn Sanity, nguy cơ Ăn mòn")
    @app_commands.describe(
        target="Số thứ tự Quái trong Dungeon (bỏ qua nếu PvP) HOẶC @mention người chơi (World PvP)",
        opponent="Ô phụ — chỉ cần điền nếu bạn muốn nhập CẢ số Quái LẪN @mention cùng lúc, thường bỏ trống"
    )
    async def ego(self, ctx: commands.Context, target: TargetOrOpponent = None, opponent: TargetOrOpponent = None):
        target, opponent = _split_target_opponent(target, opponent)
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            from core import rp_showcase
            return await rp_showcase.run_rp_action(
                ctx, action="ego", id_key=self.player_equips.get(author.id), target_member=opponent
            )

        if await self._room_lobby_locked(ctx, mode, key): return
        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 7 — /ego giờ chặn theo Ô CÒN LẠI, mirror /focus (Checkpoint 5c):
        # gate SỚM bằng slots_remaining() (không cấm hẳn nếu còn Ô), nhưng use_slot()
        # thật CHỈ gọi sau khi chắc chắn result.get("ok") (không bị chặn bởi cooldown/
        # đã Ăn Mòn vĩnh viễn) — tránh trừ oan 1 Ô khi lệnh thất bại.
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)
        if game.is_tank_locked(author.id): return await ctx.send("🛡️ Bạn đang trong trạng thái **PHÒNG THỦ TUYỆT ĐỐI** — chỉ có thể dùng `/block`!", ephemeral=True)

        # 🕷️ RODION — id này không có E.G.O trong dữ liệu nguồn (EGO_DB["..."]["ego_disabled"]).
        _rod_p = game.players[author.id]
        if (_rod_p.get("equip_key") or _rod_p.get("identity_key")) == "the thumb nursefather - rodion":
            return await ctx.send("❌ **Rodion** không có E.G.O — hãy dùng `/skill`!", ephemeral=True)

        ego_type = game.get_ego_type(author.id)
        if is_state_ego(ego_type):
            return await ctx.send(
                f"❌ Nhân vật này sở hữu E.G.O dạng **Trạng Thái** (`{ego_type}`)! Hãy dùng lệnh `/awaken` thay vì `/ego`.",
                ephemeral=True
            )

        if mode == "pvp":
            target_part = _resolve_pending_target_part(game, author.id, target)
            result = game.roll_ego(author.id, target_part)
        else:
            target_part = None
            target = _resolve_pending_target(game, author.id, target)
            result = game.roll_ego(author.id, target)

        if not result.get("ok"):
            if result.get("reason") == "corroded":
                return await ctx.send(
                    "☣️ Bạn đã **ĂN MÒN VĨNH VIỄN**! Không thể dùng lại `/ego` nữa — "
                    "giờ đây hãy dùng lệnh `/skill` để tung Skill Ăn Mòn riêng của bạn.",
                    ephemeral=True
                )
            if result.get("reason") == "cooldown":
                return await ctx.send(f"⏳ E.G.O Tuyệt Kỹ đang hồi chiêu! Còn **{result.get('cooldown_remaining', 0)}** lượt nữa.", ephemeral=True)
            return await ctx.send("❌ Không thể dùng E.G.O lúc này!", ephemeral=True)

        game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô — CHỈ sau khi chắc chắn EGO THẬT SỰ thi triển (ok=True), PvP lẫn PvE.
        await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.

        ego_type = result.get("ego_type", "sử dụng")
        char_name = result.get("char_name", "Nhân vật")
        ego_name = result.get("ego_name", "EGO")
        ego_dice = result.get("ego_dice", 1)
        ego_min = result.get("ego_min", 0)
        ego_max = result.get("ego_max", 0)
        ego_desc = result.get("ego_desc", "")
        
        desc_text = f"*{ego_desc}*\n" if ego_desc else ""
        
        if ego_type.lower() in ["manifest", "distort", "effloresce"]:
            action_word = ego_type.capitalize()
            msg_desc = f"🌟 **{char_name}** đã **{action_word}** **EGO** của họ!"
            func_desc = f"**{char_name}** Tiến vào trạng thái  **{ego_name}**.\n{desc_text}• 🎲 **Xúc xắc:** {ego_dice} Dice\n• ⚔️ **Sát thương:** {ego_min}-{ego_max} DMG"
        else:
            action_word = "Kích hoạt"
            msg_desc = f"🌟 **{char_name}** đã **{action_word}** **EGO**!"
            func_desc = f"**Chức năng:** Giải phóng kỹ năng **{ego_name}**.\n{desc_text}• 🎲 **Xúc xắc:** {ego_dice} Dice\n• ⚔️ **Sát thương:** {ego_min}-{ego_max} DMG"

        guide_text = "*(Hãy dùng lệnh `/result` để tung đòn sát thương và đi tiếp!)*"
        part_note = _target_part_label(game, author.id, target_part)
        if part_note:
            guide_text += f"\n{part_note}"

        if result.get("is_corrosion"):
            embed = discord.Embed(
                title="⚠️ ĂN MÒN EGO!",
                description=f"**{char_name}** đã mất kiểm soát vì Tinh thần (Sanity) xuống mức âm!\n\n**Chức năng:** Hủy diệt điên loạn - đòn đánh tăng 1.5x Sát thương và có nguy cơ nhắm vào ĐỒNG ĐỘI!\n\n*(Dùng lệnh `/result` để xem hậu quả!)*",
                color=0x992D22
            )
            await self._announce_slash_action(ctx, "ĂN MÒN EGO")
        else:
            embed = discord.Embed(
                description=f"{msg_desc}\n\n{func_desc}\n\n{guide_text}",
                color=0xF1C40F
            )
            await self._announce_slash_action(ctx, f"{action_word} EGO: {ego_name}")

        image_url = result.get("image_url")
        equip_key_for_ego = game.players[author.id]["identity_key"] if mode == "pvp" else game.players[author.id]["equip_key"]

        # Shi Faust: 2 link EGO của id này KHÔNG phải "Ăn Mòn vs Bình thường" như các id
        # khác (Ardor Blossom...) — chỉ là 2 ảnh minh hoạ, dùng được cho MỌI lần /ego, bất
        # kể lúc đó có Ăn Mòn hay không -> BỎ QUA hoàn toàn is_corrosion, luôn hiện cố định
        # image_url ở embed chính + image_url_normal ở embed phụ ngay sau, mọi lần như nhau.
        if equip_key_for_ego == "shi faust":
            ego_info = get_ego_skill(equip_key_for_ego)
            image_url = ego_info.get("image_url") or image_url

        if image_url:
            embed.set_image(url=image_url)

        await ctx.send(embed=embed, ephemeral=True)

        if equip_key_for_ego == "shi faust":
            ego_info = get_ego_skill(equip_key_for_ego)
            other_image = ego_info.get("image_url_normal")
            if other_image:
                second_embed = discord.Embed(
                    description=f"🏹 **{char_name}** tung đòn **{ego_name}**!",
                    color=0xF1C40F
                )
                second_embed.set_image(url=other_image)
                await ctx.send(embed=second_embed, ephemeral=True)

            poise_bonus = result.get("poise_bonus", 0)
            if poise_bonus:
                await ctx.send(
                    f"🏹 **Xả hết Poise!** Toàn bộ Poise tích lũy dồn vào đòn đánh: **+{poise_bonus}** dmg cho **{ego_name}**!",
                    ephemeral=True
                )

        if result.get("is_corrosion"):
            equip_key = game.players[author.id]["identity_key"] if mode == "pvp" else game.players[author.id]["equip_key"]
            corrosion_sprites = get_corrosion_sprites(equip_key)
            if corrosion_sprites:
                base_char = IDENTITY_DB[equip_key]
                corr_name = get_corrosion_name(equip_key)
                corr_skill_text = get_corrosion_full_skill_text(equip_key, base_char.skills)
                live_player = game.players[author.id]

                transform_embed = discord.Embed(
                    title=f"🧬 {base_char.name} đã biến đổi thành {corr_name}!",
                    description="Tinh thần sụp đổ hoàn toàn, sức mạnh hắc ám nuốt trọn cơ thể...",
                    color=0x992D22
                )
                transform_embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
                transform_embed.add_field(name="Tấn Công", value=base_char.atk, inline=True)
                transform_embed.add_field(name="Phòng Thủ", value=base_char.df, inline=True)
                transform_embed.add_field(name="Tốc Độ", value=base_char.speed, inline=False)
                transform_embed.add_field(name="Kháng Tính", value=base_char.resists, inline=False)
                add_field_chunked(transform_embed, "Kỹ Năng", corr_skill_text)
                transform_embed.set_image(url=corrosion_sprites.get("idle_anim"))

                await self._dramatic_pause(ctx, seconds=3.0)
                await ctx.send(embed=transform_embed, ephemeral=True)

                # 👻 Easter egg "Ghost" (Araya) — CHỈ khi chính Ryōshū [HoS] vừa Ăn Mòn
                # (equip_key == RYOSHU_BLADE_KEY), cũng cho ghost "ghé thăm" ngay SAU
                # đúng khoảnh khắc biến đổi (không chỉ lúc quái xuất hiện ở Dungeon/Đợt
                # Ô Nhiễm/World Event, xem dungeon.py::insert_ghost_easter_egg() — cùng
                # chung logic "ghost = riêng của Ryōshū", KHÔNG áp dụng cho id khác Ăn
                # Mòn). LUÔN chèn (không random vị trí như bản Dungeon, vì ở đây chỉ có
                # đúng 1 embed biến đổi để "nấp sau lưng") — no-op an toàn nếu CẢ 3 URL
                # trong GHOST_IMAGE_URLS đều đang để trống (chưa điền ảnh thật), xem
                # data/assets.py::get_random_ghost_url().
                if equip_key == RYOSHU_BLADE_KEY:
                    ghost_url = assets.get_random_ghost_url()
                    if ghost_url:
                        ghost_embed = discord.Embed()
                        ghost_embed.set_image(url=ghost_url)
                        await ctx.send(embed=ghost_embed, ephemeral=True)

        if result.get("angelica_branch") == "mask":
            ego_info = get_ego_skill("angelica")
            live_player = game.players[author.id]
            base_char = IDENTITY_DB["angelica"]
            transition_imgs = ego_info.get("mask_transition_images") or []

            if len(transition_imgs) > 0:
                step1 = discord.Embed(
                    title="🎭 Một chiếc Mặt Nạ...",
                    description=f"**{char_name}** chậm rãi nâng chiếc Mặt Nạ lên gương mặt mình...",
                    color=0x8E44AD
                )
                step1.set_image(url=transition_imgs[0])
                await ctx.send(embed=step1, ephemeral=True)
                await self._dramatic_pause(ctx, seconds=3.0)

            if len(transition_imgs) > 1:
                step2 = discord.Embed(
                    title="🌌 Biến Đổi!",
                    description="Một sức mạnh xa lạ tràn vào cơ thể cô...",
                    color=0x8E44AD
                )
                step2.set_image(url=transition_imgs[1])
                await ctx.send(embed=step2, ephemeral=True)
                await self._dramatic_pause(ctx, seconds=3.0)

            m_skill = ego_info.get("manifest_skill")
            skills_display = base_char.skills
            if m_skill:
                skills_display += (
                    f"\n🔓 **{m_skill['name']}** *(chỉ dùng được khi ĐANG đeo Mặt Nạ, qua `/skill`)* — "
                    f"{m_skill['dice']} Dice, {m_skill['dmg_min']}-{m_skill['dmg_max']} DMG, {m_skill['cooldown']} CD"
                )

            # 3 Skill "Combo: X" chỉ mở khoá lúc ĐANG Đeo Mặt Nạ — GIỐNG HỆT bộ Combo của
            # Roland/The Black Silence (xem data/egos.py -> "masked_extra_skills").
            # ⚠️ Để RIÊNG 1 field embed thay vì nối chung vào skills_display: field "Kỹ
            # Năng" (7 skill gốc + Durandal) đã ~670 ký tự, nối thêm 3 dòng Combo sẽ VƯỢT
            # giới hạn cứng 1024 ký tự/field của Discord -> discord.py raise lỗi validate
            # NGAY TRƯỚC khi gửi, khiến toàn bộ embed "biến mất" không rõ lý do (đã gặp
            # đúng bug này lúc test — sửa bằng cách tách field riêng bên dưới).
            combo_skills = get_masked_extra_skills("angelica")
            combo_display = "\n".join(
                f"**{sk.name}** — {sk.dice} Dice, {sk.dmg_min}-{sk.dmg_max} DMG, {sk.cooldown} CD"
                for sk in combo_skills
            )

            stat_embed = discord.Embed(
                title=f"🎭 {base_char.name} — Đang Đeo Mặt Nạ",
                description=ego_info.get("manifest_passive", "Đang Đeo Mặt Nạ."),
                color=0x8E44AD
            )
            stat_embed.add_field(name="Máu (HP)", value=f"{live_player['hp']}/{live_player['max_hp']}", inline=True)
            stat_embed.add_field(name="Tấn Công", value=base_char.atk, inline=True)
            stat_embed.add_field(name="Phòng Thủ", value=base_char.df, inline=True)
            stat_embed.add_field(name="Tốc Độ", value=base_char.speed, inline=False)
            stat_embed.add_field(name="Kháng Tính", value=base_char.resists, inline=False)
            add_field_chunked(stat_embed, "Kỹ Năng", skills_display)
            if combo_display:
                add_field_chunked(
                    stat_embed,
                    "🎭 Combo Page (BETA)",
                    combo_display + "\n*(dùng qua `/skill`, chỉ khi ĐANG đeo Mặt Nạ)*",
                )
            stat_embed.set_image(url=ego_info.get("image_url_normal", base_char.image_url))
            await ctx.send(embed=stat_embed, ephemeral=True)

        await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="awaken", description="Manifest E.G.O (Trạng Thái) — Tốn HP, tự động Counter nhiều lượt")
    async def awaken(self, ctx: commands.Context):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None: return await ctx.send("❌ Không ở trong trận!", ephemeral=True)
        
        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()
        
        # 🎰 CHECKPOINT 7 — /awaken giờ chặn theo Ô CÒN LẠI, mirror /ego ngay trên —
        # use_slot() thật đặt ở dưới, gọi khi KHÔNG "not_enough_hp" (xem comment tại
        # đó để biết vì sao không dùng awaken_succeeded), tránh trừ oan 1 Ô khi HP
        # không đủ để kích hoạt (action không hề được set trong trường hợp đó).
        # 🎰 CHECKPOINT 9 — gate hợp nhất PvP/PvE: slots_remaining() tự trả về đúng 1
        # cho mọi trường hợp cơ chế Ô chưa bật (an toàn dự phòng), nên không cần tách
        # nhánh mode == "pvp" riêng nữa.
        if game.slots_remaining(author.id) <= 0:
            return await ctx.send(self._slot_gate_message(game, author.id), ephemeral=True)
        # 🎯 XEN KẼ Ô — chỉ chặn ở PvP 1vs1 thường / World Corrosion Battle SOLO (xem
        # Battle.must_wait_for_opponent_action()); an toàn no-op (False) cho Dungeon/
        # Đợt Ô Nhiễm (DungeonRun không có hàm này) và World Corrosion nhiều Fixer.
        if getattr(game, "must_wait_for_opponent_action", lambda _uid: False)(author.id):
            return await ctx.send(self._alternating_wait_message(game, author.id), ephemeral=True)

        ego_type = game.get_ego_type(author.id)
        if not is_state_ego(ego_type):
            return await ctx.send(
                f"❌ Nhân vật này không sở hữu E.G.O dạng **Trạng Thái**! Hãy dùng lệnh `/ego` thay vì `/awaken`.",
                ephemeral=True
            )

        result = game.set_ego_awaken(author.id)
        char_name = game.players[author.id]["identity"].name
        awaken_succeeded = not result["already_active"] and not result["not_enough_hp"]

        if result["already_active"]:
            embed = discord.Embed(
                description=f"🌌 **{char_name}** vẫn đang trong trạng thái Manifest E.G.O! (còn **{result['turns_remaining']}** lượt)",
                color=0xF1C40F
            )
        elif result["not_enough_hp"]:
            embed = discord.Embed(
                description=f"❌ Không đủ HP để kích hoạt Manifest E.G.O! (Cần nhiều hơn **{result['hp_cost']}** HP)",
                color=0x992D22
            )
        else:
            ego_info = get_ego_skill(game.players[author.id]["identity_key"] if mode == "pvp" else game.players[author.id]["equip_key"])
            passive_text = ego_info.get("manifest_passive", "Tự động **COUNTER** mọi đòn tấn công nhắm vào bạn.")
            m_skill = ego_info.get("manifest_skill")
            skill_text = (
                f"\n• 🔓 **Skill ẩn mở khóa:** `{m_skill['name']}` ({m_skill['dice']} Dice, {m_skill['dmg_min']}-{m_skill['dmg_max']} DMG, {m_skill['cooldown']} CD) — dùng qua lệnh `/skill`!"
                if m_skill else ""
            )
            embed = discord.Embed(
                description=(
                    f"🌌 **{char_name}** đã **MANIFEST E.G.O: {ego_info.get('name', '')}**!\n\n"
                    f"• Tốn **{result['hp_cost']}** HP\n"
                    f"• Hiệu ứng trong **{result['turns_remaining']}** lượt tới: {passive_text}"
                    f"{skill_text}\n\n"
                    f"*(Dùng lệnh `/result` để đi tiếp!)*"
                ),
                color=0xF1C40F
            )
            manifest_image_url = ego_info.get("image_url")
            if manifest_image_url:
                embed.set_image(url=manifest_image_url)

        if awaken_succeeded:
            await self._dramatic_pause(ctx, seconds=3.0)
        await ctx.send(embed=embed, ephemeral=True)
        if not result.get("not_enough_hp"):
            # 🎰 CHECKPOINT 7 — set_ego_awaken() (core/battle.py) gán player["action"]
            # (chiếm lượt hành động của turn) ở CẢ 2 nhánh "activated" LẪN
            # "already_active" (idle placeholder "ego_awaken") — CHỈ "not_enough_hp"
            # return SỚM và KHÔNG set action gì cả. Vì vậy điều kiện tiêu Ô ở đây phải
            # khớp ĐÚNG "not_enough_hp" (đã lọc ở `if` bên ngoài), KHÔNG PHẢI
            # `awaken_succeeded` (biến đó loại bỏ luôn cả already_active) — nếu dùng
            # awaken_succeeded sẽ có vòng "already_active" set action nhưng không trừ
            # Ô, khiến 1 người lách được nhiều lượt hơn số Ô thật sự có.
            game.use_slot(author.id)  # 🎰 CHECKPOINT 9 — tiêu 1 Ô Hành Động của turn hiện tại (PvP lẫn PvE).
            await self._send_slot_status(ctx, game, author.id)  # 🎰 UX — báo còn bao nhiêu Ô sau khi hành động thành công.
            await self._announce_slash_action(ctx, "MANIFEST E.G.O (Awaken)")

            await self._check_and_auto_result(ctx, author, mode, key, game)

    @commands.command(name="surrender", description="Đầu hàng, thoát trận và tự động xử thua")
    async def surrender(self, ctx: commands.Context):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None:
            return await ctx.send("❌ Không ở trong trận!", ephemeral=True)

        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()

        if mode == "pvp":
            opp_id = game.opponent_id(author.id)
            winner_name = game.players[opp_id]["name"]
            del self.bot.active_battles[key]
            await ctx.send(
                f"🏳️ **{author.display_name}** đã đầu hàng! **{winner_name}** thắng cuộc."
            )
            return

        if multi_id.is_multi(game):   # đầu hàng = bỏ cả đội
            del self.bot.active_dungeons[key]
            multi_cog = self.bot.get_cog("DungeonMultiCog")
            await ctx.send("🏳️ Đã đầu hàng, cả đội rời hầm ngục. Đang xoá các bài của trận...")
            if multi_cog is not None:
                await multi_cog.delete_posts(game)
            return

        game.players.pop(author.id, None)
        if not game.players:
            del self.bot.active_dungeons[key]
            await ctx.send(
                f"🏳️ **{author.display_name}** đã đầu hàng và rời hầm ngục — không còn ai trong "
                f"tổ đội, hầm ngục đã kết thúc."
            )
        else:
            await ctx.send(
                f"🏳️ **{author.display_name}** đã đầu hàng và rời khỏi tổ đội! Những người còn "
                f"lại tiếp tục chiến đấu."
            )

    @commands.command(name="result", description="Xem kết quả lượt")
    async def result(self, ctx: commands.Context):
        author = ctx.author
        mode, key, game = self.find_battle(ctx.channel.id, author.id)
        if game is None: return await ctx.send("❌ Không ở trong trận!", ephemeral=True)

        if game.players[author.id].get("is_afk"): return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        game.players[author.id]["last_active"] = time.time()

        afk_logs = game.apply_afk_ai()
        for log in afk_logs:
            if log["type"] == "afk_warning":
                view = RejoinView(self.bot, key, log["uid"], mode)
                await ctx.channel.send(f"⚠️ **{log['name']}** đã AFK quá 5 phút! AI sẽ tạm thời điều khiển. Bạn có thể bấm nút dưới đây bất cứ lúc nào để quay lại trận đấu!", view=view)

        if mode == "pvp":
            if not game.both_ready(): return await ctx.send("⏳ Chờ đối thủ!", ephemeral=True)

            # 🎰 CHECKPOINT 5c — Ô Hành Động: quyết định cooldown Clash THẬT (đã bị
            # hoãn lúc gõ `/clash`, xem cờ pending_clash_cooldown ở combat.py::clash())
            # NGAY TRƯỚC KHI resolve_turn() xoá/đổi action — đây là thời điểm DUY NHẤT
            # còn biết chắc vòng này có phải One-Sided hay không. Đồng thời tính đúng
            # is_first/is_final cho VÒNG Ô sắp resolve (KHÔNG phải cho cả turn thật —
            # 1 turn thật có thể gồm nhiều vòng Ô nếu ai đó có >1 Ô).
            game.apply_pending_clash_cooldowns()
            is_first_round = game.is_first_slot_round_pending()
            is_final_round = game.is_final_slot_round_pending()
            outcome = game.resolve_turn(is_final_slot_round=is_final_round, is_first_slot_round=is_first_round)
            try:   # 💾 lưu ngay sau mỗi vòng resolve để bot restart không mất lượt đang chơi
                save_state(self.bot)
            except Exception:
                logging.exception("save_state sau resolve_turn lỗi")
            # 🐛 FIX — vòng Ô CUỐI của turn: resolve_turn() đã gọi advance_slots_for_new_turn() (reset
            # slot_rounds_resolved=0 cho turn MỚI). Gọi mark_slot_round_resolved() ở đây sẽ +1 lại ->
            # turn mới bắt đầu với bộ đếm=1 -> is_first_slot_round=False -> Quái KHÔNG đánh, DoT/đầu turn
            # không chạy suốt cả turn. Chỉ đếm vòng khi turn CHƯA kết thúc.
            if not is_final_round:
                game.mark_slot_round_resolved()
            if not is_final_round:
                # Turn thật CHƯA kết thúc (vẫn còn Ô ở ÍT NHẤT 1 bên) — dọn action của
                # CẢ 2 để both_ready() nhận được input MỚI cho vòng kế tiếp, nhưng
                # KHÔNG đụng cooldown/DoT/turn (reset_actions()/turn+=1 chỉ chạy ở
                # is_final_slot_round=True bên trong resolve_turn(), xem Checkpoint 3).
                for _uid in list(game.players.keys()):
                    game.clear_slot_round_action(_uid)
            logs = outcome["logs"]
            _append_ryoshu_poise_overflow_logs(game.players, logs)
            if is_final_round:
                logs = logs + self._slot_bonus_announcement_lines(game)

            # 🍗💧 Đói/Khát — cộng hao mòn cho ĐÚNG những uid vừa thực sự ra đòn lượt
            # này (outcome["acted_player_ids"], xem core/battle.py::resolve_turn()).
            # World Corrosion Battle (đánh "id tràn" — game.world_corrosion_mode=True)
            # tính NGANG Dungeon (mức "world_corrosion"); PvP thường (`/fight` không có
            # Ăn Mòn tham chiến) tính mức thấp nhất "pvp" — xem core/hunger.py.
            _hunger_category = "world_corrosion" if getattr(game, "world_corrosion_mode", False) else "pvp"
            for _acted_uid in outcome.get("acted_player_ids", ()):
                hunger.apply_combat_drain(self.bot, _acted_uid, _hunger_category)
                # ⭐ Level RIÊNG THEO USER (core/user_level.py) — cộng XP ĐÚNG CÙNG 1 CHỖ
                # với hunger.apply_combat_drain() ở trên, dùng CHUNG category (mirror
                # đúng 4 mức pvp/dungeon/world_corrosion/apoc), xem docstring module đó.
                user_level.add_combat_xp(self.bot, _acted_uid, _hunger_category)

            # Uid nào VỪA chuyển Phase trong lượt này (VD Rien tháo mặt nạ sang Phase 2)
            # -> chuẩn bị sẵn embed trạng thái mới, gửi kèm ngay sau embed "Kết Quả" bên
            # dưới — y hệt cơ chế đã áp dụng cho Dungeon.
            phase_status_embeds = [
                _build_phase_transition_embed(game.players[uid])
                for uid in outcome.get("phase_transitions", [])
            ]

            # Angelica: rút vũ khí từ găng tay đen tuyền (xem
            # core/battle.py::_apply_angelica_weapon_pull()) — 1 embed riêng mỗi lần rút.
            weapon_pull_embeds = _build_angelica_weapon_pull_embeds(outcome.get("angelica_weapon_pulls", []))

            # 👁️👹 Shin/Mang — 1 embed riêng mỗi lần kích hoạt (xem _build_coin_trigger_embeds()).
            coin_trigger_embeds = _build_coin_trigger_embeds(
                outcome.get("shin_triggers", []), outcome.get("mang_triggers", []),
                outcome.get("poise_triggers", []),
            )

            # 🕸️ Ryōshū — Rend Space - String Connection tự động kích hoạt (xem
            # core/battle.py::_maybe_ryoshu_dihui_auto_trigger() -> outcome["ryoshu_dihui_events"]).
            ryoshu_dihui_embeds = _build_ryoshu_dihui_embeds(outcome.get("ryoshu_dihui_events", []))

            # 🕊️ Araya (Bù Nhìn) — vỡ tan (xem core/araya.py -> outcome["araya_events"]).
            araya_embeds = _build_araya_embeds(outcome.get("araya_events", []))
            mortenax_karma_embeds = _build_mortenax_karma_embeds(outcome.get("mortenax_karma_events", []))

            # ☯️ Ryōshū — Saikai [再会]: "Slay the Heavens - Tiansha" tự động kích hoạt
            # qua /evade (xem core/battle.py::_maybe_ryoshu_saikai_evade_trigger() ->
            # outcome["ryoshu_saikai_events"]).
            ryoshu_saikai_embeds = _build_ryoshu_saikai_embeds(outcome.get("ryoshu_saikai_events", []))

            # ⚔️🎲 Embed "quy trình so Coin" round-by-round (Clash-vs-Clash LẪN
            # Block-vs-Skill) — mirror ĐÚNG cách wiring ở nhánh Dungeon bên dưới, xem
            # core/battle.py::_resolve_normal_turn() -> outcome["clash_scenes"].
            clash_round_embeds = _build_clash_round_embeds(outcome.get("clash_scenes", []))

            narration_lines = []
            for p in game.players.values():
                line = narrate_hp_state(p["name"], p["hp"], p["max_hp"])
                if line:
                    narration_lines.append(f"💀 {line}")
                panic_line = narrate_panic(p["name"], p.get("sanity", 0))
                if panic_line:
                    narration_lines.append(f"🌀 {panic_line}")

            desc_parts = logs if logs else ["Không có gì xảy ra."]
            if narration_lines:
                desc_parts = desc_parts + [""] + narration_lines

            embed_color = worst_ratio_color(*[(p["hp"], p["max_hp"]) for p in game.players.values()])
            embed = discord.Embed(title=f"{game.turn_label()} — Kết Quả", description="\n".join(desc_parts), color=embed_color)

            for uid, p in game.players.items():
                bar = hp_bar(p["hp"], p["max_hp"])
                stat_line = f"{bar}\n🧠 {p['sanity']} ({sanity_tag(p['sanity'])})"
                stat_line += f"\n🎲 Dice {p.get('skill_dice', 0)}/6"
                if has_hardblood(p["identity_key"]):
                    stat_line += f"\n🩸 Hardblood {p.get('hardblood', 0)} (Bậc {get_hardblood_stage(p.get('hardblood', 0))})"
                if has_poise(p["identity_key"]) and (p.get("poise", 0) > 0 or p.get("ranged_form")):
                    stat_line += f"\n🏹 Poise {p.get('poise', 0)}/{get_poise_max_stack(p['identity_key'])}" + (" (Tầm Xa)" if p.get("ranged_form") else "")
                if has_bloodied_hand(p["identity_key"]):
                    bh_stage = get_bloodied_hand_stage(p["identity_key"], p["hp"], p["max_hp"])
                    if bh_stage > 1:
                        stat_line += f"\n🩸 Bloodied Hand {bh_stage}"
                # 🕸️ RYŌSHŪ — Entanglement/String Severance LUÔN "" trong PvP (không có
                # "đồng đội chết" để kích hoạt, xem core/battle.py), Entangled Life thì
                # hoạt động bình thường (gắn liền /ego, không liên quan đồng đội) — 3 hàm
                # này tự trả "" khi không áp dụng, an toàn nối thẳng không cần if riêng.
                # 🗡️ DSB — tách riêng khỏi vòng lặp entanglement_badge/... bên dưới vì
                # dsb_badge() nhận đúng 2 tham số (player, key) giống hệt 3 hàm kia
                # nhưng CHỦ Ý không gộp chung tuple để giữ rõ ràng "đây là badge MỚI,
                # RIÊNG của Ryōshū" khi đọc code — không ảnh hưởng hành vi runtime.
                _dsb = dsb_badge(p, p["identity_key"])
                if _dsb:
                    stat_line += f"\n{_dsb}"
                for _badge_fn in (entanglement_badge, string_severance_badge, entangled_life_badge):
                    _badge = _badge_fn(p, p["identity_key"])
                    if _badge:
                        stat_line += f"\n{_badge}"
                # ☣️ Hiển thị ĐỦ 13 hiệu ứng trạng thái (Sink/Rupture/Fragile/Power...),
                # trước đây field này KHÔNG hiện gì cho status effects — xem
                # core/ui_helpers.py::format_status_effects().
                status_display = format_status_effects(p.get("status"), p["identity_key"])
                if status_display:
                    stat_line += f"\n{status_display}"
                embed.add_field(name=f"❤️ {p['name']}", value=stat_line, inline=True)

            # 🦾 Phần Thân (World Corrosion Battle) — 1 field RIÊNG mỗi bên đang mang
            # Phần Thân, đặt SAU 2 field HP chính để không xáo trộn layout cũ khi không
            # ai có Phần Thân (xem core/corrosion_body_parts.py).
            for uid, p in game.players.items():
                part_lines = corrosion_body_parts.parts_status_lines(p)
                if part_lines:
                    embed.add_field(name=f"🦾 Phần Thân — {p['name']}", value="\n".join(part_lines), inline=False)

            if outcome.get("image_url"): 
                embed.set_image(url=outcome["image_url"])

            angelica_solo_win = False
            if outcome["winner_id"] is not None:
                winner_id = outcome["winner_id"]
                winner = game.players[winner_id]
                embed.add_field(name="🏆 Kết quả trận đấu", value=f"**{winner['name']}** chiến thắng!", inline=False)
                # PvP luôn là 1vs1 (không có khái niệm "team"), nên Angelica thắng ở đây
                # LUÔN rơi vào trường hợp "không cùng team với The Black Silence" — gửi
                # kèm embed mừng riêng, y hệt nhánh vượt Tầng Dungeon không có Black Silence.
                if winner["identity_key"] == "angelica":
                    angelica_solo_win = True

                # ☣️ WORLD CORROSION BATTLE — trận có ít nhất 1 bên đang Ăn Mòn lúc bắt đầu
                # (xem core/battle.py::Battle.world_corrosion_mode, gán ở _try_start_world_pvp()).
                # Xử lý kết quả THẬT cho cơ chế Fixer săn Ăn Mòn / lây nhiễm KPI — xem
                # _resolve_world_corrosion_battle() và core/corrosion_cult.py.
                if getattr(game, "world_corrosion_mode", False):
                    corrosion_lines = await self._resolve_world_corrosion_battle(ctx, game, winner_id)
                    if corrosion_lines:
                        embed.add_field(name="☣️ Ăn Mòn", value="\n".join(corrosion_lines), inline=False)

                del self.bot.active_battles[key]
            await self._send_result_embeds(ctx, embed, clash_round_embeds, phase_status_embeds, weapon_pull_embeds, coin_trigger_embeds, ryoshu_dihui_embeds, araya_embeds, mortenax_karma_embeds, ryoshu_saikai_embeds, outcome=outcome, game=game, view=build_world_part_target_view(game))

            if angelica_solo_win:
                solo_embed = discord.Embed(
                    title="🎭 Angelica Chiến Thắng!",
                    description=f"**Angelica** đánh bại **{[p['name'] for uid, p in game.players.items() if uid != outcome['winner_id']][0]}**!",
                    color=0x8E44AD,
                )
                solo_embed.set_image(url=assets.ANGELICA_SOLO_VICTORY)
                await ctx.send(embed=solo_embed)

        elif mode == "pve":
            if not game.all_players_ready(): 
                if len(game.players) == 1:
                    return await ctx.send("⏳ Bạn chưa chọn hành động! (Dùng lệnh `/attack`, `/skill`, v.v. trước khi xem kết quả)", ephemeral=True)
                else:
                    return await ctx.send("⏳ Đợi đồng đội chọn hành động!", ephemeral=True)

            if hasattr(game, "begin_batch") and not getattr(game, "_batch_rounds", None):
                return await self._run_pve_batch(ctx, key)  # 🎰 hai pha: chạy cả chuỗi vòng Ô của turn

            # 🎰 CHECKPOINT 9 — mirror ĐÚNG khối PvP ở trên: tính is_first/is_final cho
            # VÒNG Ô sắp resolve (KHÔNG phải cho cả turn thật — 1 turn có thể gồm nhiều
            # vòng Ô nếu ai đó có >1 Ô). Dungeon KHÔNG có pending_clash_cooldown — theo
            # quyết định thiết kế đã chốt, /clash trong Dungeon giữ nguyên set
            # clash_cooldown=2 ngay lúc gõ lệnh (xem combat.py::clash() nhánh "pve"),
            # nên KHÔNG cần gọi gì tương đương apply_pending_clash_cooldowns() ở đây.
            is_first_round = game.is_first_slot_round_pending()
            is_final_round = game.is_final_slot_round_pending()
            outcome = game.resolve_turn(is_final_slot_round=is_final_round, is_first_slot_round=is_first_round)
            try:   # 💾 lưu ngay sau mỗi vòng resolve để bot restart không mất lượt đang chơi
                save_state(self.bot)
            except Exception:
                logging.exception("save_state sau resolve_turn lỗi")
            # 🐛 FIX (BUG THẬT — "Kết Quả Lượt" chốt sớm khi Tầng vừa được dọn sạch
            # giữa 1 vòng Ô CHƯA phải vòng cuối): `is_final_round` ở trên được tính
            # TRƯỚC khi gọi resolve_turn(), nên KHÔNG thể biết được Tầng có bị dọn
            # sạch ngay TRONG vòng Ô này hay không (VD 1 đồng đội có nhiều Ô hạ nốt
            # Quái cuối trong khi người khác — VD vừa /block — vẫn còn Ô CHƯA DÙNG của
            # turn này). core/dungeon_battle.py::resolve_turn() tự phát hiện case này
            # và trả về ĐÚNG giá trị is_final_slot_round THẬT đã dùng qua
            # outcome["is_final_slot_round"] (có thể bị ép True dù biến `is_final_round`
            # ở trên vẫn đang False) — PHẢI đọc lại giá trị này để nhãn "Kết Quả Lượt"
            # (dùng biến `is_final_round` bên dưới) và quyết định
            # clear_slot_round_action() khớp ĐÚNG với những gì resolve_turn() vừa thực
            # sự làm, tránh vừa mất Ô của đồng đội còn dư VỪA hiện sai số Lượt.
            is_final_round = outcome.get("is_final_slot_round", is_final_round)
            # 🐛 FIX — vòng Ô CUỐI của turn: resolve_turn() đã gọi advance_slots_for_new_turn() (reset
            # slot_rounds_resolved=0 cho turn MỚI). Gọi mark_slot_round_resolved() ở đây sẽ +1 lại ->
            # turn mới bắt đầu với bộ đếm=1 -> is_first_slot_round=False -> Quái KHÔNG đánh, DoT/đầu turn
            # không chạy suốt cả turn. Chỉ đếm vòng khi turn CHƯA kết thúc.
            if not is_final_round:
                game.mark_slot_round_resolved()
            if not is_final_round:
                # Turn thật CHƯA kết thúc (vẫn còn Ô ở ÍT NHẤT 1 Fixer) — dọn action
                # của MỌI người để all_players_ready() nhận input MỚI cho vòng kế tiếp,
                # KHÔNG đụng cooldown/DoT/turn (những thứ đó chỉ chạy ở
                # is_final_slot_round=True bên trong resolve_turn(), xem Checkpoint 3).
                for _uid in list(game.players.keys()):
                    game.clear_slot_round_action(_uid)
            logs = outcome["logs"]
            _append_ryoshu_poise_overflow_logs(game.players, logs)
            if is_final_round:
                logs = logs + self._slot_bonus_announcement_lines(game)

            # 🍗💧 Đói/Khát — cộng hao mòn cho ĐÚNG những pid vừa thực sự ra đòn lượt
            # này (outcome["acted_player_ids"], xem core/dungeon_battle.py::
            # resolve_turn()). Đợt Tràn Ô Nhiễm/Boss (game.is_apoc_encounter=True) tính
            # GẤP ĐÔI Dungeon thường (mức "apoc" vs "dungeon") — xem core/hunger.py.
            _hunger_category = "apoc" if getattr(game, "is_apoc_encounter", False) else "dungeon"
            for _acted_uid in {multi_id.owner_of_uid(u) for u in outcome.get("acted_player_ids", ())}:
                hunger.apply_combat_drain(self.bot, _acted_uid, _hunger_category)
                # ⭐ Level RIÊNG THEO USER — mirror ĐÚNG nhánh PvP phía trên.
                user_level.add_combat_xp(self.bot, _acted_uid, _hunger_category)

            # Entity nào VỪA chuyển Phase trong lượt này (VD Rien tháo mặt nạ sang
            # Phase 2) -> chuẩn bị sẵn embed trạng thái mới, gửi kèm ngay sau embed
            # "Kết Quả Lượt" bên dưới thay vì chỉ đổi ảnh trong embed kết quả rồi thôi.
            phase_status_embeds = [
                _build_phase_transition_embed(
                    game.players[t["id"]] if t["is_player"] else game.enemies[t["id"]],
                    is_player=t["is_player"],
                )
                for t in outcome.get("phase_transitions", [])
            ]

            # Angelica: rút vũ khí từ găng tay đen tuyền (xem
            # core/dungeon_battle.py::_apply_angelica_tank_lockdown()) — 1 embed riêng
            # mỗi lần rút.
            weapon_pull_embeds = _build_angelica_weapon_pull_embeds(outcome.get("angelica_weapon_pulls", []))

            # Chí Tử / Chuỗi Đột Tử (The Black Silence, "Image of the Bygone(s)") — 1
            # embed riêng / Skill đã thi triển (đòn gốc + từng đòn kéo theo), kèm ảnh thẻ
            # bài riêng của CHÍNH Skill đó — xem core/dungeon_battle.py::resolve_turn.
            execute_chain_embeds = _build_execute_chain_embeds(outcome.get("execute_chain_events", []))

            # 👁️👹 Shin/Mang — 1 embed riêng mỗi lần kích hoạt (người chơi LẪN quái, xem
            # core/dungeon_battle.py::_record_coin_trigger()).
            coin_trigger_embeds = _build_coin_trigger_embeds(
                outcome.get("shin_triggers", []), outcome.get("mang_triggers", []),
                outcome.get("poise_triggers", []),
            )

            # 🕸️ Ryōshū — Rend Space - String Connection tự động kích hoạt (xem
            # core/dungeon_battle.py::_maybe_ryoshu_dihui_auto_trigger() -> outcome["ryoshu_dihui_events"]).
            ryoshu_dihui_embeds = _build_ryoshu_dihui_embeds(outcome.get("ryoshu_dihui_events", []))

            # 🕊️ Araya (Bù Nhìn) — vỡ tan (xem core/araya.py -> outcome["araya_events"]).
            araya_embeds = _build_araya_embeds(outcome.get("araya_events", []))
            mortenax_karma_embeds = _build_mortenax_karma_embeds(outcome.get("mortenax_karma_events", []))

            # ☯️ Ryōshū — Saikai [再会]: "Slay the Heavens - Tiansha" tự động kích hoạt
            # qua /evade (xem core/dungeon_battle.py::_maybe_ryoshu_saikai_evade_trigger()
            # -> outcome["ryoshu_saikai_events"]).
            ryoshu_saikai_embeds = _build_ryoshu_saikai_embeds(outcome.get("ryoshu_saikai_events", []))

            # Kéo Tỉnh (BETA, Angelica <-> The Black Silence) — xem
            # core/dungeon_battle.py::resolve_turn(). Lần 1 = cảnh cáo, Lần 2 = tát tỉnh.
            kill_pull_embeds = []
            for evt in outcome.get("angelica_kill_pull_events", []):
                if evt["stage"] == 2:
                    kp_embed = discord.Embed(
                        title="👋 Tát Tỉnh!",
                        description=(
                            f"**{evt['angelica_name']}** đã tát mạnh vào mặt **{evt['bs_name']}** — "
                            f"\"Tỉnh chưa?!\"\nCơn Ăn Mòn tan biến, Tinh Thần trở lại **0**."
                        ),
                        color=0x2ECC71,
                    )
                    kp_embed.set_image(url=assets.ANGELICA_KILL_PULL_SLAP)
                else:
                    kp_embed = discord.Embed(
                        title="⚠️ Cảnh Cáo!",
                        description=(
                            f"**{evt['angelica_name']}** hoảng hốt nhìn **{evt['bs_name']}** mất kiểm soát — "
                            "\"Roland, đừng để Distort mất luôn ý chí của anh đấy!\""
                        ),
                        color=0xE67E22,
                    )
                    kp_embed.set_image(url=assets.ANGELICA_KILL_PULL_WARNING)
                kill_pull_embeds.append(kp_embed)

            narration_lines = []
            newly_dead_players = outcome.get("newly_dead_players", set())
            # 👥 Nhiều ID: thưởng/tiến độ tính 1 lần cho mỗi NGƯỜI; chỉ trừ Sinh Mệnh Tuần khi CẢ đội gục.
            members = multi_id.reward_members(game)
            penalty_players = newly_dead_players
            if multi_id.is_multi(game):
                penalty_players = [game.multi_owner] if outcome.get("wiped") else []
            newly_dead_enemies = outcome.get("newly_dead_enemies", set())

            # ☣️ LÂY ĂN MÒN TỪ QUÁI ĐỢT TRÀN — CHỈ áp dụng khi game.is_apoc_encounter=True
            # (quái/Boss "thực thể Ăn Mòn" thoát ra từ Đợt Tràn Ô Nhiễm, xem
            # cogs/apocalypse.py::apoc_engage()) — Dungeon THƯỜNG (`/dungeon`, quái random
            # không liên quan Ăn Mòn) KHÔNG roll lây khi người chơi tử trận ở đó. Dùng lại
            # NGUYÊN roll_infection()/apply_infection_gain() (15% INFECTION_CHANCE,
            # INFECTION_GAIN) y hệt nhánh World Corrosion Battle PvP (xem
            # _resolve_world_corrosion_battle() ở trên) để đồng bộ tỉ lệ/cơ chế lây, không
            # viết logic riêng. Chỉ roll cho người CHƯA Ăn Mòn (đã Ăn Mòn từ trước thì
            # không có gì để "lây" thêm — coi là tử trận thường, vẫn trừ Sinh Mệnh Tuần
            # bình thường ở khối HARDCORE bên dưới). Lây TRÚNG -> THA Sinh Mệnh Tuần lần
            # chết đó (đúng tinh thần PvP: lây HOẶC mất máu Hardcore, KHÔNG cả 2 cùng lúc)
            # — is_pid_infected đánh dấu để khối HARDCORE bên dưới tự bỏ qua pid đó.
            is_pid_infected: set[int] = set()
            if getattr(game, "is_apoc_encounter", False):
                for pid in penalty_players:
                    loser_state = self.bot.corrosion_states.get(pid)
                    if loser_state is not None and loser_state.is_corrupted:
                        continue  # Đã Ăn Mòn từ trước -> không có gì để lây thêm.
                    if roll_infection(True):
                        if loser_state is None:
                            loser_state = CorrosionState(ROLE_TIN_DO)
                            self.bot.corrosion_states[pid] = loser_state
                        new_amount = apply_infection_gain(loser_state)
                        is_pid_infected.add(pid)
                        dead_name = members[pid]["name"]
                        narration_lines.append(
                            f"🦠 **{dead_name}** vừa bị LÂY Ăn Mòn khi tử trận dưới tay Đợt Tràn Ô "
                            f"Nhiễm! ({new_amount}/{max_corrosion(loser_state.role)}) — được THA "
                            f"Sinh Mệnh Tuần lần tử trận này."
                        )
                        if loser_state.is_corrupted:
                            dead_member = ctx.guild.get_member(pid) if ctx.guild else None
                            if dead_member is not None:
                                await on_became_corrupted(self.bot, dead_member)
                            narration_lines.append(f"☣️ **{dead_name}** đã rơi vào **Chế Độ Ăn Mòn**!")

            # --- HARDCORE MODE: trừ Sinh Mệnh Tuần cho từng người VỪA tử trận ĐÚNG
            # lượt này (newly_dead_players đã tự đảm bảo chỉ trừ 1 LẦN / lần chết,
            # không lặp lại ở các lượt sau đó khi Id vẫn nằm ở 0 HP chờ hết trận).
            # ⚠️ Bỏ qua pid vừa được THA vì lây Ăn Mòn ở khối ngay trên (is_pid_infected). ---
            for pid in penalty_players:
                if pid in is_pid_infected:
                    continue
                hp_before_death = get_hardcore_hp(self.bot, pid)
                remaining = apply_hardcore_death_penalty(self.bot, pid)
                # -25 Sinh Mệnh Tuần xảy ra ở MỌI lần chết (vô điều kiện) — nhưng CHỈ
                # đồng bộ role Đã Chết khi thật sự VỀ ĐÚNG 0 (remaining <= 0), tránh gọi
                # Discord API kiểm tra role thừa ở những lần chết còn dư HP (VD 75 -> 50).
                dead_member = ctx.guild.get_member(pid) if ctx.guild else None
                if remaining <= 0 and dead_member is not None:
                    await sync_dead_role_for_member(self.bot, dead_member)
                if dead_member is not None:
                    encounter_reason = (
                        "Đợt Tràn Ô Nhiễm" if getattr(game, "is_apoc_encounter", False) else "Hầm Ngục (Dungeon)"
                    )
                    await announce_hardcore_death(
                        self.bot, dead_member, f"Tử trận trong {encounter_reason}.",
                        hp_before_death, remaining,
                    )
                dead_name = members[pid]["name"]
                if remaining <= 0:
                    narration_lines.append(
                        f"☠️ **{dead_name}** đã CẠN **Sinh Mệnh Tuần** (Hardcore HP)! Người chơi này bị "
                        f"khoá gần như toàn bộ lệnh của bot cho tới khi sang tuần sau. Dùng `/hardcore_hp` "
                        f"để xem chi tiết."
                    )
                else:
                    narration_lines.append(
                        f"💢 **{dead_name}** mất {HARDCORE_LOSS_PER_DEATH} **Sinh Mệnh Tuần** vì tử trận "
                        f"(còn lại {remaining}/{HARDCORE_MAX_HP})."
                    )

            # --- FIXER SELECTION: chết giữa thử thách -> THẤT BẠI NGAY (tự động, KHÔNG
            # cần Admin `/fixer_trial_mark_death` cho chết trong Dungeon nữa — lệnh đó giờ
            # chỉ còn cần cho trường hợp hiếm như chết trong PvP nếu sau này có luật riêng). ---
            for pid in penalty_players:
                trial = self.bot.fixer_trials.get(pid)
                if trial is not None and trial.alive:
                    fixer_record_death(trial)
                    narration_lines.append(
                        f"💀 **{members[pid]['name']}** vừa tử trận giữa thử thách Fixer Selection — "
                        f"THẤT BẠI! Dùng `/fixer_trial_start` để làm lại từ đầu."
                    )

            # --- FIXER SELECTION + QUEST OFFICE: ghi nhận quái/Boss VỪA chết ĐÚNG lượt
            # này (newly_dead_enemies) thẳng vào tiến độ, KHÔNG cần tự báo cáo nữa. Cả tổ
            # đội cùng dungeon được tính (kill là công sức chung, giống cách dồn sát thương
            # chung vào 1 Quái) — mỗi thành viên đang có thử thách/Quest active đều được
            # cộng đúng số quái/Boss vừa hạ trong lượt này. ---
            kills_this_turn = len(newly_dead_enemies)
            is_boss_kill = outcome.get("newly_dead_enemies_is_boss", False)
            cleared_floor_this_turn = outcome.get("cleared_floor")

            # ☣️ ĐỢT TRÀN Ô NHIỄM (`/apoc_engage`, xem cogs/apocalypse.py) — quái/Boss
            # VỪA chết ĐÚNG lượt này trừ THẲNG escaped_count theo trọng số riêng (Boss
            # nặng hơn quái thường, dùng CHUNG BOSS_ESCAPE_WEIGHT với cogs/apocalypse.py)
            # NGAY LẬP TỨC — đây CHÍNH LÀ con đã được tính vào escaped_count lúc spawn,
            # KHÁC với đoạn Quest Office bên dưới (chỉ trừ 1 CỤC lớn khi hoàn thành cả
            # Quest). Dùng "is_boss_kill" vừa tính ở trên (đã tự chuyển sang đọc
            # apoc_is_boss_wave thay vì floor%5==0 cho phiên apoc, xem
            # core/dungeon_battle.py::resolve_turn()).
            if kills_this_turn and getattr(game, "is_apoc_encounter", False) and ctx.guild is not None:
                # Tính TRỰC TIẾP theo "apoc_escape_weight" LƯU SẴN TRÊN TỪNG con (xem
                # core/apoc_mobs.py::build_dungeon_enemies()) thay vì suy ra từ 1 cờ
                # is_boss_kill DUY NHẤT cho cả lượt — an toàn ngay cả trong trường hợp
                # hiếm 1 kênh lỡ nhận CHUNG bể chờ pha trộn cả quái thường LẪN Boss (2 đợt
                # Spawn khác loại cùng rơi trúng kênh đó trước khi ai `/apoc_engage`).
                apoc_reduced = sum(
                    game.enemies[eid].get("apoc_escape_weight", 1) for eid in newly_dead_enemies
                )
                if not hasattr(self.bot, "world_event_state"):
                    self.bot.world_event_state = {}
                if ctx.guild.id not in self.bot.world_event_state:
                    from core.world_event import WorldEventState
                    self.bot.world_event_state[ctx.guild.id] = WorldEventState()
                apoc_state = self.bot.world_event_state[ctx.guild.id]
                apoc_remaining = world_event_record_quest_kill(apoc_state, apoc_reduced)
                narration_lines.append(
                    f"📉 Đợt Tràn Ô Nhiễm: trừ **{apoc_reduced}** — còn "
                    f"**{apoc_remaining}/{apoc_state.threshold}**."
                )

                # 🏢 L Corp — quái/Boss "Thoát Ra" từ Đợt Tràn VỪA chết THẬT ở lượt này
                # CŨNG được thu hồi làm Dị Thường quản thúc, y hệt "id tràn" thật của
                # người chơi (xem core/lcorp.py::capture_apoc_abnormality()) — CHỈ khác
                # KHÔNG có source_user_id thật nên không bật Captive Lockup. Bỏ qua Phần
                # Thân (is_boss_part) VÀ quái Dungeon thường lỡ lẫn vào cùng lượt (không
                # có key "apoc_is_boss") — chỉ thân CHÍNH của quái/Boss Đợt Tràn mới
                # thành 1 hồ sơ riêng, tránh 1 Boss có Phần Thân bị đếm thành nhiều hồ sơ.
                lcorp_cog = self.bot.get_cog("LCorpCog")
                for eid in newly_dead_enemies:
                    entry = game.enemies.get(eid)
                    if entry is None or entry.get("is_boss_part") or "apoc_is_boss" not in entry:
                        continue
                    entry_id_key = entry.get("equip_key")
                    entry_identity = entry.get("identity")
                    base_name = entry_identity.name if entry_identity is not None else (entry_id_key or "Vô Danh")
                    mob_display_name = f"{base_name} (Thoát Ra Từ Đợt Tràn Ô Nhiễm) — Vô Chủ"
                    mob_abnormality = lcorp.capture_apoc_abnormality(
                        self.bot, fixer_id=ctx.author.id, id_key=entry_id_key,
                        display_name=mob_display_name, is_boss=entry["apoc_is_boss"],
                    )
                    if mob_abnormality is None:
                        # 🗄️ Sức chứa 1/1 theo id_key — Identity này ĐÃ có 1 hồ sơ Đợt
                        # Tràn khác đang chiếm slot trong sổ L Corp (xem
                        # core/lcorp.py::apoc_identity_slot_taken()) -> KHÔNG tạo hồ sơ
                        # trùng, coi như con này chết bình thường (escaped_count đã trừ
                        # ở apoc_reduced phía trên rồi, không cần làm gì thêm ở đây).
                        continue
                    narration_lines.append(
                        f"🏢 **L Corp** thu hồi xác — Dị Thường `#{mob_abnormality.abnormality_id}` "
                        f"**{mob_display_name}** được đưa vào quản thúc, xếp Cấp "
                        f"**{lcorp.tier_display(mob_abnormality.tier)}** (Nhãn "
                        f"**{lcorp.containment_display(mob_abnormality.containment)}**)."
                    )
                    if lcorp_cog is not None:
                        mob_thread = await lcorp_cog.ensure_containment_thread(mob_abnormality)
                        if mob_thread is not None:
                            narration_lines.append(f"🧵 Phòng Quản Thúc riêng: {mob_thread.mention}")

            if kills_this_turn or cleared_floor_this_turn is not None:
                for pid in members:
                    # 📊 Thống kê kill THEO TUẦN (bot.fixer_weekly_kills, dùng cho
                    # `/fixer_weekly_stats`) — CHỦ Ý ghi nhận cho MỌI thành viên trong
                    # Dungeon, KHÔNG phụ thuộc có trial active hay không (khác nhánh
                    # fixer_record_kill() bên dưới), vì phần lớn thời gian người chơi
                    # không có thử thách active nhưng vẫn đang cày quái/Boss bình thường.
                    if kills_this_turn:
                        fixer_record_weekly_kill(self.bot, pid, is_boss_kill, kills_this_turn)

                    trial = self.bot.fixer_trials.get(pid)
                    if trial is not None and trial.alive:
                        for _ in range(kills_this_turn):
                            fixer_record_kill(trial, is_boss=is_boss_kill)
                        if cleared_floor_this_turn is not None:
                            fixer_record_floor(trial, cleared_floor_this_turn)
                        if not trial.passed and fixer_check_trial_result(trial):
                            narration_lines.append(
                                f"🎖️ **{members[pid]['name']}** đã ĐỦ điều kiện Chứng Chỉ Fixer "
                                f"(Grade {trial.grade})! Dùng `/fixer_trial_claim` để nhận."
                            )

                    if kills_this_turn and ctx.guild is not None:
                        # (ĐÃ SỬA) Bỏ hẳn điều kiện "người hạ quái phải có role Office" — Quest giờ
                        # do Office GIAO cho Fixer khác qua `/fixer_quest_assign` (xem
                        # cogs/apocalypse.py), nên người đang cày Quest ở đây thường KHÔNG có role
                        # Office. Chỉ cần họ đang có 1 Quest active trong bot.fixer_quests là tự cộng
                        # tiến độ, bất kể có role Office hay không.
                        quest = self.bot.fixer_quests.get(pid)
                        if quest is not None:
                            if is_boss_kill:
                                quest["boss_kills"] = min(quest["boss_target"], quest["boss_kills"] + kills_this_turn)
                            else:
                                quest["kills"] = min(quest["kill_target"], quest["kills"] + kills_this_turn)
                            if quest["kills"] >= quest["kill_target"] and quest["boss_kills"] >= quest["boss_target"]:
                                if not hasattr(self.bot, "world_event_state"):
                                    self.bot.world_event_state = {}
                                if ctx.guild.id not in self.bot.world_event_state:
                                    from core.world_event import WorldEventState
                                    self.bot.world_event_state[ctx.guild.id] = WorldEventState()
                                world_state = self.bot.world_event_state[ctx.guild.id]
                                reduced = quest["kill_target"] + quest["boss_target"] * BOSS_ESCAPE_WEIGHT
                                world_event_record_quest_kill(world_state, reduced)
                                del self.bot.fixer_quests[pid]
                                narration_lines.append(
                                    f"📜 **{members[pid]['name']}** vừa HOÀN THÀNH Quest (do Office giao, tự "
                                    f"động) — trừ {reduced} khỏi Đợt Tràn Ô Nhiễm!"
                                )

            for pid, p in game.players.items():
                # Chỉ hiện dòng "chết" nếu người chơi VỪA gục ngã đúng lượt này — người
                # chơi đã chết từ trước thì bỏ qua, tránh lặp lại tường thuật chết mỗi lượt.
                if p["hp"] <= 0:
                    if pid in newly_dead_players:
                        narration_lines.append(f"💀 {narrate_hp_state(p['name'], p['hp'], p['max_hp'])}")
                    continue
                line = narrate_hp_state(p["name"], p["hp"], p["max_hp"])
                if line: narration_lines.append(f"💀 {line}")
                panic_line = narrate_panic(p["name"], p.get("sanity", 0))
                if panic_line: narration_lines.append(f"🌀 {panic_line}")
            for eid, e in game.enemies.items():
                # Tương tự: quái đã TỬ TRẬN từ lượt trước không được narrate lại — chỉ
                # quái VỪA rớt xuống 0 HP đúng lượt này mới hiện dòng tường thuật chết.
                if e["hp"] <= 0:
                    if eid in newly_dead_enemies:
                        narration_lines.append(f"⚠️ {narrate_hp_state(e['name'], e['hp'], e['max_hp'])}")
                    continue
                line = narrate_hp_state(e["name"], e["hp"], e["max_hp"])
                if line: narration_lines.append(f"⚠️ {line}")

            # 📋 TÁCH EMBED 1v1 — embed tổng giờ CHỈ còn "preamble" (DOT/Freeze/AOE splash
            # đầu lượt, không thuộc actor cụ thể) + tường thuật HP/Sanity, KHÔNG còn gộp
            # nguyên "logs" đầy đủ như trước — phần log của TỪNG actor giờ tách riêng qua
            # action_log_embeds (xem _build_action_log_embeds() + outcome["action_log_groups"]).
            # Fallback về `logs` (hành vi CŨ) nếu thiếu "preamble_logs" (VD outcome tới từ
            # 1 nguồn resolve_turn() cũ chưa có key này) — an toàn, không crash.
            preamble_logs = outcome.get("preamble_logs", logs)
            desc_parts = preamble_logs if preamble_logs else ["Không có gì xảy ra."]
            if narration_lines:
                desc_parts = desc_parts + [""] + narration_lines

            _ph = _prescript_head_lines(game)   # 📜 Target Rien/Don ĐẦU embed (chung 1 Quái -> 1 dòng; khác -> 2 dòng)
            if _ph:
                desc_parts = _ph + [""] + list(desc_parts)

            all_ratios = [(p["hp"], p["max_hp"]) for p in game.players.values() if p["hp"] > 0]
            all_ratios += [(e["hp"], e["max_hp"]) for e in game.enemies.values() if e["hp"] > 0]
            embed_color = worst_ratio_color(*all_ratios) if all_ratios else 0x2C2F33

            # ⚠️ FIX — trước đây LUÔN "game.turn - 1", chỉ đúng khi vòng Ô này là vòng
            # CUỐI của turn (is_final_round=True, resolve_turn() vừa self.turn += 1 nên
            # -1 mới trỏ đúng về turn vừa hoàn tất). Ở vòng Ô CHƯA phải cuối
            # (is_final_round=False), game.turn CHƯA tăng — dùng "-1" sẽ trỏ NHẦM về
            # turn TRƯỚC ĐÓ, khiến embed trông như turn đã kết thúc/lặp lại dù người
            # chơi vẫn còn Ô để ra lệnh tiếp (đây là nguồn gốc thật của hiện tượng "one-
            # sided rồi end turn ngay" — turn KHÔNG hề kết thúc sớm, chỉ là NHÃN hiển thị
            # sai số turn).
            _turn_label = game.turn - 1 if is_final_round else game.turn
            embed = discord.Embed(title=f"Kết Quả Lượt {_turn_label}", description="\n".join(desc_parts), color=embed_color)

            # ⚔️ 1 embed riêng cho MỖI actor (player/quái) VỪA hành động lượt này — xem
            # _build_action_log_embeds() + outcome["action_log_groups"].
            action_log_embeds = _build_action_log_embeds(outcome.get("action_log_groups", []))
            # ⚔️🎲 Embed "quy trình so Coin" round-by-round — gửi TRƯỚC action_log_embeds
            # (xem thứ tự tham số ở các lệnh gọi _send_result_embeds() bên dưới) để
            # người chơi thấy đúng diễn biến Ngửa/Sấp từng vòng trước khi tới kết quả cuối.
            # 🎬 Dungeon (2+ người) chỉ "vào cảnh" chi tiết 25% số lượt có Clash — xem
            # docstring _maybe_build_clash_round_embeds(). Đi Solo vẫn LUÔN vào cảnh.
            clash_round_embeds = _maybe_build_clash_round_embeds(outcome, game)

            try:   # 💠 bông hoa Prescript: quái bị Rien NGƯỜI CHƠI nhắm / người chơi bị Rien QUÁI nhắm
                from core import rien_state as _rsf
                _rk = "the index nursefather - rien"
                _flower_enemies = _rsf.flowered_ids(game.players.values(), _rk) | set(_prescript_targets(game))   # Rien + Don
                _flower_players = _rsf.flowered_ids(game.enemies.values(), _rk)
            except Exception:
                logging.exception("Rien flowered_ids lỗi")
                _flower_enemies, _flower_players = set(), set()
            team_status = []
            for uid, p in game.players.items():
                if p["hp"] > 0:
                    hb_text = ""
                    if has_hardblood(p["equip_key"]):
                        hb_text = f" 🩸 Hardblood {p.get('hardblood', 0)} (Bậc {get_hardblood_stage(p.get('hardblood', 0))})"
                    if has_poise(p["equip_key"]) and (p.get("poise", 0) > 0 or p.get("ranged_form")):
                        hb_text += f" 🏹 Poise {p.get('poise', 0)}/{get_poise_max_stack(p['equip_key'])}" + (" (Tầm Xa)" if p.get("ranged_form") else "")
                    if has_bloodied_hand(p["equip_key"]):
                        bh_stage = get_bloodied_hand_stage(p["equip_key"], p["hp"], p["max_hp"])
                        if bh_stage > 1:
                            hb_text += f" 🩸 Bloodied Hand {bh_stage}"
                    # 🕸️ RYŌSHŪ — Entanglement/String Severance THẬT SỰ có ý nghĩa ở đây
                    # (Dungeon có "đồng đội" để mất, khác PvP) — trước bản sửa này chỉ
                    # báo 1 dòng log LÚC THAY ĐỔI (core/dungeon_battle.py, "cảm nhận sợi
                    # tơ vừa đứt"), không hiện liên tục trong field Tổ Đội như Poise.
                    # 🗡️ DSB — cùng lý do tách riêng như nhánh PvP phía trên.
                    _dsb = dsb_badge(p, p["equip_key"])
                    if _dsb:
                        hb_text += f" {_dsb}"
                    if p["equip_key"] == "the index nursefather - rien":   # 🕷️ Rien người chơi: Target (quái) + Grace/Device/Karmic
                        try:
                            from core import rien_state as _rsp
                            hb_text += "\n" + _rsp.passive_badge(p, game.enemies, tag_q=True)
                        except Exception:
                            logging.exception("Rien (người chơi) passive_badge lỗi")
                            hb_text += "\n⚠️ (lỗi hiển thị nội tại Rien — xem log bot)"
                    for _badge_fn in (entanglement_badge, string_severance_badge, entangled_life_badge):
                        _badge = _badge_fn(p, p["equip_key"])
                        if _badge:
                            hb_text += f" {_badge}"
                    bar = hp_bar(p["hp"], p["max_hp"])
                    _flw = "💠 " if uid in _flower_players else ""
                    team_status.append(f"{_flw}**{p['name']}**\n{bar} 🎲 {p['dice']} | 🧠 {p['sanity']} ({sanity_tag(p['sanity'])}){hb_text} {format_status_effects(p['status'], p['equip_key'])}")
                else: team_status.append(f"**{p['name']}**: 💀 TỬ TRẬN")
            add_field_chunked(embed, "🗡️ Tổ Đội", "\n".join(team_status))

            enemy_status = []
            for eid, e in game.enemies.items():
                if e["hp"] > 0:
                    intent = ""
                    if e["action"]:
                        if e["action"]["type"] in ("attack", "clash", "ego"): intent = f" 🎯 Nhắm: **{game.players[e['action']['target_id']]['name']}**"
                        elif e["action"]["type"] == "block": intent = " 🛡️ Thủ thế"
                        elif e["action"]["type"] == "evade": intent = " 💨 Đợi né"
                    bar = hp_bar(e["hp"], e["max_hp"])
                    # ☣️ Quái trước đây KHÔNG hiện status effects gì cả (kể cả khi bị
                    # người chơi áp Sink/Rupture/Bleed...) — thêm cùng cơ chế với Tổ Đội.
                    # id_key của quái: tra "identity_key" trước, fallback "equip_key" —
                    # ĐÚNG pattern đã dùng sẵn ở core/dungeon_battle.py (VD dòng 514,
                    # 2157...) cho mọi entity trong self.enemies.
                    e_status_display = format_status_effects(
                        e.get("status"), e.get("identity_key") or e.get("equip_key")
                    )
                    e_status_suffix = f" {e_status_display}" if e_status_display else ""
                    _is_rien = e.get("equip_key") == "the index nursefather - rien" and not e.get("is_boss_part")
                    _tline = ""
                    if _is_rien:   # 📜 Prescript's Target: dòng RIÊNG ngay dưới tên Rien (không chìm trong badge dài)
                        try:
                            from core import rien_state as _rs0
                            _tline = _rs0.target_line(e, game.players)
                        except Exception:
                            logging.exception("Rien target_line lỗi (Quái %s)", eid)
                    _mark = "💠" if eid in _flower_enemies else "🔸"   # 💠 = đang bị Prescript của Rien người chơi nhắm
                    enemy_status.append(f"{_mark} Quái {eid}: **{e['name']}**" + (f"\n{_tline}" if _tline else "") + f"\n{bar} | 🧠 {e['sanity']}{intent}{e_status_suffix}")
                    if _is_rien:   # 🕷️ UI nội tại Rien (Grace/Unlock/Karmic/Procuration)
                        try:
                            from core import rien_state as _rs
                            enemy_status[-1] += "\n" + _rs.passive_badge(e, game.players, include_target=False)
                        except Exception:
                            logging.exception("Rien passive_badge lỗi (Quái %s) — badge bị ẩn", eid)
                            enemy_status[-1] += "\n⚠️ (lỗi hiển thị nội tại Rien — xem log bot)"
                        try:   # 🃏 Thẻ skill Rien sắp dùng (phase-aware: số Phase 1/2, bậc Unlock, xu Unbreakable)
                            from data import rien_kit as _rk
                            from core import rien_state as _rs2
                            _nm = (e.get("action") or {}).get("skill_name")
                            if _nm in _rk.all_names():
                                _cl = _rk.skill_card_lines(_nm, _rk.phase_of(e), _rs2.unlock_stage(e))
                                enemy_status[-1] += "\n" + "\n".join("> " + _l for _l in _cl[:6])
                        except Exception:
                            logging.exception("Rien skill_card_lines lỗi (Quái %s)", eid)
                else: enemy_status.append(f"🔸 Quái {eid}: **{e['name']}** | 💀 TỬ TRẬN")
            
            add_field_chunked(embed, "👹 Kẻ Địch (Lượt Tiếp Theo)", "\n".join(enemy_status))
            
            if outcome.get("image_url"):
                embed.set_image(url=outcome["image_url"])

            try:   # 👁️ Rien còn sống và đã có Shin (心) - Rien (Phase 2): ảnh Shin luôn hiện cùng embed trạng thái
                from data.rien_kit import RIEN_KEY as _RK, RIEN_SHIN_URL as _RSU
                if _RSU and any(e.get("equip_key") == _RK and not e.get("is_boss_part") and e.get("hp", 0) > 0
                                and e.get("phase", 1) == 2 for e in game.enemies.values()):
                    if outcome.get("image_url"):
                        embed.set_thumbnail(url=_RSU)   # ảnh chính đã bị ảnh kết quả chiếm -> Shin ở góc
                    else:
                        embed.set_image(url=_RSU)
            except Exception:
                pass

            if outcome.get("apoc_cleared"):
                # ☣️ Đợt Tràn Ô Nhiễm dọn sạch — KHÔNG có "Tầng kế tiếp", KHÔNG thưởng
                # Vượt Tầng/Vé Boss (vốn chỉ dành cho Dungeon thật, xem
                # core/dungeon_battle.py::resolve_turn()) — kết thúc trận tại đây, escaped_count
                # đã được trừ dần theo từng con chết ở đoạn "ĐỢT TRÀN Ô NHIỄM" phía trên.
                embed.add_field(name="✅ ĐÃ DỌN SẠCH ĐỢT TRÀN!", value="Toàn bộ quái/Boss thoát ra tại kênh này đã bị hạ.", inline=False)
                del self.bot.active_dungeons[key]
                await self._send_result_embeds(ctx, embed, clash_round_embeds, action_log_embeds, phase_status_embeds, kill_pull_embeds, weapon_pull_embeds, execute_chain_embeds, coin_trigger_embeds, ryoshu_dihui_embeds, araya_embeds, mortenax_karma_embeds, ryoshu_saikai_embeds, outcome=outcome, game=game)
            elif outcome.get("cleared") and getattr(game, "event_tag", None) == "day_gieng":
                # 🕯️ Event THE WELL: BENEATH L CORP — KHÔNG thưởng Cost/Lunacy/Vé, KHÔNG nhạc chuyển tầng, KHÔNG mở Shop/Gift.
                # Đóng các post chiến đấu (Boss Room, Điều khiển, Highlight) và để cốt truyện TỰ DẪN tiếp!
                embed.add_field(name="✅ ĐÃ HẠ GỤC MỤC TIÊU!", value="Đang đóng phòng chiến đấu và tiếp tục cốt truyện...", inline=False)
                self.bot.active_dungeons.pop(key, None)
                await self._send_result_embeds(ctx, embed, clash_round_embeds, action_log_embeds, phase_status_embeds, kill_pull_embeds, weapon_pull_embeds, execute_chain_embeds, coin_trigger_embeds, ryoshu_dihui_embeds, araya_embeds, mortenax_karma_embeds, ryoshu_saikai_embeds, outcome=outcome, game=game)
                dg_cog = self.bot.get_cog("DayGiengCog")
                if dg_cog is not None and ctx.guild is not None:
                    await dg_cog.handle_event_battle_cleared(ctx.guild, ctx.channel, game, outcome)
            elif outcome["cleared"]:
                embed.add_field(name="✅ ĐÃ DỌN DẸP!", value=f"Tiến vào Tầng {game.floor}...", inline=False)
                await self._send_result_embeds(ctx, embed, clash_round_embeds, action_log_embeds, phase_status_embeds, kill_pull_embeds, weapon_pull_embeds, execute_chain_embeds, coin_trigger_embeds, ryoshu_dihui_embeds, araya_embeds, mortenax_karma_embeds, ryoshu_saikai_embeds, outcome=outcome, game=game)

                reward_lines = []
                for pid, p in multi_id.reward_members(game).items():
                    if p["hp"] <= 0:
                        continue
                    gained = grant_weekly_floor_clear_reward(self.bot, pid)
                    used, cap = weekly_floor_clear_progress(self.bot, pid)
                    if gained > 0:
                        reward_lines.append(f"**{p['name']}**: +{gained} {EMOJI_LUNACY} (Vượt Tầng — {used}/{cap} lượt thưởng tuần này)")
                    else:
                        reward_lines.append(f"**{p['name']}**: đã đạt trần thưởng Vượt Tầng tuần này ({cap}/{cap})")

                if outcome.get("boss_floor_cleared"):
                    # 👑 Rien là Boss Id đặc biệt (hiếm hơn các Boss Id khác): thưởng riêng nhiều hơn — xem core/dungeon_battle.py::RIEN_BOSS_*.
                    from core.dungeon_battle import RIEN_BOSS_KEY, RIEN_BOSS_LUNACY, RIEN_BOSS_TICKETS
                    _is_rien_boss = (outcome.get("boss_key") == RIEN_BOSS_KEY)
                    ticket_amount = RIEN_BOSS_TICKETS if _is_rien_boss else roll_boss_ticket_reward()
                    reward_lines.append(f"💀 **HẠ BOSS THÀNH CÔNG!** Phân phát {EMOJI_TICKET} Vé Quay:")
                    if _is_rien_boss:
                        reward_lines.append(f"🕷️ **Boss Id đặc biệt — Rien!** Mỗi người còn sống nhận thêm **+{RIEN_BOSS_LUNACY}** {EMOJI_LUNACY}.")
                        for _rpid, _rp in multi_id.reward_members(game).items():
                            if _rp["hp"] > 0:
                                add_currency(self.bot, _rpid, "idea", RIEN_BOSS_LUNACY)
                    for pid, p in multi_id.reward_members(game).items():
                        if p["hp"] <= 0:
                            continue
                            
                        # --- CODE THÊM MỚI: Reset Vé Boss theo Tuần ---
                        # Tận dụng chung dict của Lunacy để tự động reset theo tuần
                        state = self.bot.player_weekly_dungeon.get(pid, {})
                        boss_clears = state.get("boss_ticket_clears", 0)
                        
                        if boss_clears < 3:
                            state["boss_ticket_clears"] = boss_clears + 1
                            self.bot.player_weekly_dungeon[pid] = state
                            add_currency(self.bot, pid, "ticket", ticket_amount)
                            reward_lines.append(f"**{p['name']}**: +{ticket_amount} {EMOJI_TICKET} (Thưởng hạ Boss — {boss_clears + 1}/3 lần tuần này)")
                        else:
                            reward_lines.append(f"**{p['name']}**: đã đạt trần Vé Quay hạ Boss tuần này (3/3)")

                if reward_lines:
                    reward_embed = discord.Embed(
                        title="🎁 Phần Thưởng Dungeon",
                        description="\n".join(reward_lines),
                        color=0xF1C40F,
                    )
                    await ctx.send(embed=reward_embed)

                # Duo Angelica + The Black Silence (BETA) — mừng riêng khi cả 2 CÙNG team
                # vượt qua 1 Tầng bất kỳ (không yêu cầu phải còn sống, chỉ cần cùng trang
                # bị trong tổ đội lúc dọn sạch Tầng).
                team_equip_keys = {p["equip_key"] for p in game.players.values()}
                if "angelica" in team_equip_keys and "the black silence" in team_equip_keys:
                    duo_embed = discord.Embed(
                        title="🎭 Đôi Bạn Cùng Tiến!",
                        description=f"**Angelica** và **The Black Silence** cùng nhau vượt qua **Tầng {outcome.get('cleared_floor')}**!",
                        color=0x8E44AD,
                    )
                    duo_embed.set_image(url=assets.ANGELICA_BLACKSILENCE_FLOOR_CLEAR)
                    await ctx.send(embed=duo_embed)
                elif "angelica" in team_equip_keys:
                    # Angelica vượt Tầng nhưng KHÔNG có The Black Silence cùng team — bao
                    # gồm cả đi solo (team chỉ có 1 mình Angelica) lẫn đi cùng đồng đội
                    # khác không phải Black Silence.
                    solo_embed = discord.Embed(
                        title="🎭 Angelica Vượt Tầng!",
                        description=f"**Angelica** vượt qua **Tầng {outcome.get('cleared_floor')}**!",
                        color=0x8E44AD,
                    )
                    solo_embed.set_image(url=assets.ANGELICA_SOLO_VICTORY)
                    await ctx.send(embed=solo_embed)

                from cogs.dungeon import send_loading_screen
                from core.dungeon_rooms_ui import send_floor_room_lobby

                await send_loading_screen(ctx, game.floor, title="⏳ Đang Chuyển Tầng...")

                # Sảnh chờ Room 1-5 + Main Chamber (core/dungeon_rooms_ui.py) — thay cho
                # việc gửi thẳng embed Tầng + quái ngay lập tức như trước. `key` ở đây
                # CHÍNH LÀ channel_id cho mode "pve" (xem DungeonCog.find_battle()) —
                # dùng đúng key này để khớp với sảnh Room đã mở lúc /dungeon khởi động.
                # 🎁 Chọn 1/3 Gift (theo Pack Tầng vừa xong) -> chọn Pack Tầng mới -> mở sảnh Room.
                from core import dungeon_gift_ui, dungeon_shop, dungeon_shop_ui

                game.interlude = True   # khoá lệnh đánh cho tới khi mở sảnh Room

                async def _enter_floor():
                    game.interlude = False
                    await send_floor_room_lobby(ctx, self.bot, key, game)

                async def _open_floor():
                    if not dungeon_shop.is_shop_floor(game):
                        return await _enter_floor()
                    await dungeon_shop_ui.send_shop(ctx, self.bot, key, game, _enter_floor)
                    save_state(self.bot)

                async def _choose_pack():
                    try:
                        save_state(self.bot)
                    except Exception:
                        logging.exception("save_state sau khi chọn Gift lỗi")
                    await dungeon_gift_ui.send_pack_choice(ctx, game, _open_floor)

                await dungeon_gift_ui.send_gift_reward(ctx, game, _choose_pack)
                    
            elif outcome["wiped"]:
                embed.add_field(name="❌ TOÀN DIỆT!", value="Tổ đội đã gục ngã.", inline=False)

                # ☣️ ĐỢT TRÀN Ô NHIỄM (is_apoc_encounter=True) — quái/Boss CÒN SỐNG lúc cả
                # đội gục KHÔNG được biến mất theo trận, phải quay lại bể chờ
                # (bot.apoc_active_mobs) y hệt cách `/apoc_flee` đã làm (xem
                # cogs/apocalypse.py::apoc_flee()), để Fixer khác có cơ hội `/apoc_engage`
                # dọn nốt thay vì mất trắng không ai lấy được tiến độ Fixer Trial/Quest.
                # escaped_count KHÔNG cần đụng tới ở đây — đã được cộng ĐỦ ngay lúc spawn
                # (roll_spawn_batch()), chỉ trừ khi con nào đó CHẾT THẬT (đoạn "ĐỢT TRÀN Ô
                # NHIỄM" phía trên trong hàm này), TOÀN DIỆT không phải là 1 lần trừ.
                if getattr(game, "is_apoc_encounter", False) and ctx.guild is not None:
                    survivors = mobs_from_dungeon_enemies(game.enemies)
                    if survivors:
                        if not hasattr(self.bot, "apoc_active_mobs"):
                            self.bot.apoc_active_mobs = {}
                        if not hasattr(self.bot, "apoc_mob_wait_start"):
                            self.bot.apoc_mob_wait_start = {}
                        existing = self.bot.apoc_active_mobs.setdefault(ctx.channel.id, [])
                        existing.extend(survivors)
                        # Xoá mốc giờ chờ cũ (nếu có) để tick_apoc_waiting_pools() tính lại
                        # từ đầu cho lượt bể chờ MỚI này (giống apoc_flee()).
                        self.bot.apoc_mob_wait_start.pop(ctx.channel.id, None)
                        embed.add_field(
                            name="☣️ Quái/Boss Còn Sống",
                            value=(
                                f"**{len(survivors)}** quái/Boss còn sống quay lại đứng chờ tại "
                                f"kênh này — dùng `/apoc_engage` để tiếp tục, hoặc chúng sẽ tự "
                                f"chọn 1 nạn nhân ngẫu nhiên sau ít lâu nếu không ai đụng tới."
                            ),
                            inline=False,
                        )

                del self.bot.active_dungeons[key]
                await self._send_result_embeds(ctx, embed, clash_round_embeds, action_log_embeds, phase_status_embeds, kill_pull_embeds, weapon_pull_embeds, execute_chain_embeds, coin_trigger_embeds, ryoshu_dihui_embeds, araya_embeds, mortenax_karma_embeds, ryoshu_saikai_embeds, outcome=outcome, game=game)
            else:
                # 🎯 Trận CHƯA kết thúc (chưa cleared/wiped/apoc_cleared) -> quái/Boss của
                # embed "Kẻ Địch" bên trên vẫn còn nguyên cho lượt kế tiếp, gắn kèm
                # BossPartTargetView NẾU đang có Boss mang Phần Thân còn sống (None nếu
                # không, xem cogs/dungeon.py::build_boss_target_view()) để người chơi bấm
                # chọn trước mục tiêu thay vì phải tự nhớ số Quái của từng Phần Thân.
                from cogs.dungeon import build_boss_target_view
                target_view = build_boss_target_view(game)
                await self._send_result_embeds(ctx, embed, clash_round_embeds, action_log_embeds, phase_status_embeds, kill_pull_embeds, weapon_pull_embeds, execute_chain_embeds, coin_trigger_embeds, ryoshu_dihui_embeds, araya_embeds, mortenax_karma_embeds, ryoshu_saikai_embeds, outcome=outcome, game=game, view=target_view)

    @commands.command(name="kill", help="[ADMIN] Tiêu diệt mục tiêu (Quái hoặc Đối thủ)")
    @app_commands.describe(target="ID của quái (1, 2, 3...) (bỏ qua nếu kill_all=True)", kill_all="Tiêu diệt toàn bộ kẻ địch trên sân")
    @commands.has_permissions(administrator=True)
    async def kill(self, ctx: commands.Context, target: int = 1, kill_all: bool = False):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None:
            return await ctx.send("❌ Không có trận đấu nào đang diễn ra!", ephemeral=True)
            
        if mode == "pvp":
            opp_id = game.opponent_id(ctx.author.id)
            game.players[opp_id]["hp"] = 0
            await ctx.send(f"💀 [ADMIN] Đã búng tay bay màu **{game.players[opp_id]['name']}**! (Dùng `/result` để kết thúc)")
            await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
            return
            
        if mode == "pve":
            if kill_all:
                count = 0
                for eid, e in game.enemies.items():
                    if e["hp"] > 0:
                        # Ghi nhận TRƯỚC khi zero HP — xem docstring admin_forced_kills
                        # trong core/dungeon_battle.py::DungeonRun.__init__ để hiểu vì sao
                        # cần bước này (nếu không, Fixer Selection/Fixer Office Quest sẽ
                        # KHÔNG được cộng tiến độ dù quái đã thực sự bị Admin hạ).
                        game.admin_forced_kills.add(eid)
                        e["hp"] = 0
                        count += 1
                
                for p in game.players.values():
                    if p["hp"] > 0 and p["action"] is None:
                        p["action"] = {"type": "admin_skip", "value": 0}
                        
                await ctx.send(f"💀 [ADMIN] Đã kích hoạt Hủy Diệt Toàn Phân! Tiêu diệt toàn bộ **{count}** kẻ địch trên sân. (Dùng `/result` để dọn ải)")
                await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
            else:
                if target in game.enemies and game.enemies[target]["hp"] > 0:
                    enemy_name = game.enemies[target]['name']
                    # Ghi nhận TRƯỚC khi zero HP — xem docstring admin_forced_kills
                    # trong core/dungeon_battle.py::DungeonRun.__init__ để hiểu vì sao
                    # cần bước này (nếu không, Fixer Selection/Fixer Office Quest sẽ
                    # KHÔNG được cộng tiến độ dù quái đã thực sự bị Admin hạ).
                    game.admin_forced_kills.add(target)
                    game.enemies[target]["hp"] = 0
                    
                    if all(e["hp"] <= 0 for e in game.enemies.values()):
                        for p in game.players.values():
                            if p["hp"] > 0 and p["action"] is None:
                                p["action"] = {"type": "admin_skip", "value": 0}
                                
                    await ctx.send(f"💀 [ADMIN] Đã tiêu diệt **{enemy_name}**! (Dùng `/result` để cập nhật)")
                    await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
                else:
                    await ctx.send(f"❌ Không tìm thấy quái vật số {target} hoặc nó đã chết!", ephemeral=True)

    @commands.command(
        name="sethp",
        help="[ADMIN] Đặt HP mục tiêu (Quái/Đồng đội/Đối thủ/Bản thân) về 1 số cụ thể, mặc định 1"
    )
    @app_commands.describe(
        hp="Số HP muốn đặt (mặc định 1, tối thiểu 0)",
        member="Người chơi mục tiêu — đối thủ PvP, đồng đội Dungeon, hoặc chính bạn. Bỏ trống nếu nhắm Quái.",
        enemy="Số thứ tự Quái trong Dungeon (chỉ dùng khi KHÔNG chỉ định `member`).",
    )
    @commands.has_permissions(administrator=True)
    async def sethp(self, ctx: commands.Context, hp: int = 1, member: discord.Member = None, enemy: int = None):
        hp = max(0, hp)

        # --- Nhắm 1 người chơi cụ thể (PvP: đối thủ hoặc chính mình; Dungeon: bất kỳ
        # thành viên tổ đội nào, kể cả chính mình) — BUGFIX: dùng
        # find_battle_for_admin_target() (quét theo MỤC TIÊU trên CẢ SERVER) THAY VÌ
        # find_battle() (quét theo NGƯỜI GỌI LỆNH) — mirror ĐÚNG bugfix đã áp dụng ở
        # battle_shoot() (xem docstring find_battle_for_admin_target() phía trên).
        # TRƯỚC bản vá này, sethp báo nhầm "Không có trận đấu nào đang diễn ra!" bất cứ
        # khi nào chính Admin gọi lệnh KHÔNG PHẢI người chơi trong trận (VD Admin đứng
        # ngoài chỉ để chỉnh HP roleplay), dù `member` mục tiêu vẫn đang thi đấu thật.
        if member is not None:
            mode, key, game = self.find_battle_for_admin_target(ctx.channel.id, member)
            if game is None:
                return await ctx.send(f"❌ {member.mention} hiện không ở trong trận đấu nào!", ephemeral=True)
            game.players[member.id]["hp"] = hp
            name = game.players[member.id].get("name", member.display_name)
            await ctx.send(f"🩸 [ADMIN] Đã đặt HP của **{name}** về **{hp}**! (Dùng `/result` để cập nhật)")
            await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
            return

        # --- Không chỉ định member -> nhắm Quái. Quái gắn liền với 1 phiên Dungeon cụ
        # thể TẠI ĐÚNG kênh hiện tại (không có khái niệm "Quái toàn server" để quét
        # chéo kênh như người chơi) — vẫn dùng find_battle_for_admin_target() (nhánh
        # member=None của nó) để KHÔNG bắt buộc chính Admin phải tham chiến, cùng lý do
        # bugfix ở trên. ---
        if enemy is not None:
            mode, key, game = self.find_battle_for_admin_target(ctx.channel.id, member=None)
            if game is None:
                return await ctx.send("❌ Không có Dungeon nào đang diễn ra ở kênh này!", ephemeral=True)
            if enemy not in game.enemies:
                return await ctx.send(f"❌ Không tìm thấy quái vật số {enemy}!", ephemeral=True)
            game.enemies[enemy]["hp"] = hp
            await ctx.send(f"🩸 [ADMIN] Đã đặt HP của **{game.enemies[enemy]['name']}** về **{hp}**! (Dùng `/result` để cập nhật)")
            await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
            return

        # --- Không chỉ định gì cả -> giữ NGUYÊN hành vi CŨ: nhắm đối thủ trong CHÍNH
        # trận PvP mà Admin đang tham chiến (nhánh này BẮT BUỘC Admin phải là người
        # chơi thật trong trận, vì cần suy ra "đối thủ" qua
        # game.opponent_id(ctx.author.id) — không có mục tiêu cụ thể nào để quét theo
        # như 2 nhánh trên, nên vẫn dùng find_battle() theo người gọi lệnh). ---
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None:
            return await ctx.send(
                "❌ Bạn hiện không ở trong trận đấu nào ở kênh này — chỉ định `member` "
                "(đối thủ/đồng đội) hoặc `enemy` (số Quái) để nhắm 1 trận khác không cần "
                "chính bạn tham chiến!",
                ephemeral=True,
            )
        if mode == "pvp":
            opp_id = game.opponent_id(ctx.author.id)
            game.players[opp_id]["hp"] = hp
            await ctx.send(f"🩸 [ADMIN] Đã đặt HP của **{game.players[opp_id]['name']}** về **{hp}**! (Dùng `/result` để cập nhật)")
            await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
            return

        await ctx.send("❌ Trong Dungeon, cần chỉ định `member` (đồng đội) hoặc `enemy` (số Quái)!", ephemeral=True)

    @commands.command(
        name="battle_shoot",
        help="[ADMIN] Bắn roleplay, trừ thẳng HP trận đấu của mục tiêu (khác Sinh Mệnh Tuần).",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        shooter_name="Tên người/thực thể cầm súng bắn (chỉ để hiển thị, KHÔNG cần là thành viên Discord thật)",
        gun_type="Loại súng sử dụng",
        distance="Khoảng cách nổ súng — mỗi súng có tỉ lệ trúng khác nhau tuỳ khoảng cách",
        damage="Sát thương NẾU trúng (số HP bị trừ trong TRẬN đấu hiện tại)",
        member="Mục tiêu là người chơi — chính bạn, đồng đội Dungeon, hoặc đối thủ PvP. Bỏ trống nếu nhắm Quái/Boss.",
        enemy="Số thứ tự Quái/Boss trong Dungeon (xem `/result`). Chỉ dùng khi KHÔNG chỉ định `member`.",
    )
    @app_commands.choices(
        gun_type=[app_commands.Choice(name=display, value=key) for key, display in GUN_TYPES.items()],
        distance=[app_commands.Choice(name=display, value=key) for key, display in DISTANCE_TYPES.items()],
    )
    async def battle_shoot(
        self, ctx: commands.Context, shooter_name: str, gun_type: str, distance: str,
        damage: int, member: discord.Member = None, enemy: int = None,
    ):
        await ctx.defer()
        if damage <= 0:
            return await ctx.send("❌ `damage` phải lớn hơn 0!", ephemeral=True)

        # --- Xác định mục tiêu TRƯỚC khi tìm trận: `member` (chính mình/đồng đội
        # Dungeon/đối thủ PvP, có thể đang ở BẤT KỲ kênh nào trên server) HOẶC `enemy`
        # (số thứ tự Quái/Boss, CHỈ hợp lệ trong Dungeon ĐÚNG kênh hiện tại). Lệnh này
        # là lệnh Admin roleplay — KHÔNG bắt buộc chính Admin gọi lệnh phải đang tham
        # chiến, nên dùng find_battle_for_admin_target() (quét toàn server theo
        # `member`) thay vì find_battle() (chỉ tìm trận của CHÍNH người gọi lệnh, dành
        # cho lệnh người chơi thường) — đây chính là lý do lệnh này từng báo nhầm "Không
        # có trận đấu nào đang diễn ra!" dù mục tiêu vẫn đang trong trận ở kênh khác. ---
        if member is None and enemy is None:
            return await ctx.send(
                "❌ Cần chỉ định `member` (chính bạn/đồng đội/đối thủ) hoặc `enemy` (số Quái, chỉ trong Dungeon — "
                "dùng `/result` để xem số thứ tự + tên + HP hiện tại của từng Quái trước khi bắn)!",
                ephemeral=True,
            )

        mode, key, game = self.find_battle_for_admin_target(ctx.channel.id, member)
        if game is None:
            if member is not None:
                return await ctx.send(
                    f"❌ **{member.display_name}** hiện không nằm trong bất kỳ trận PvP/Dungeon nào đang diễn ra trên server!",
                    ephemeral=True,
                )
            return await ctx.send("❌ Không có trận Dungeon nào đang diễn ra ở kênh này!", ephemeral=True)

        is_enemy_target = False
        if member is not None:
            target_entity = game.players[member.id]
            target_name = target_entity.get("name", member.display_name)
        else:
            if enemy not in game.enemies:
                return await ctx.send(f"❌ Không tìm thấy quái vật số {enemy}! Dùng `/result` để xem danh sách Quái hiện tại.", ephemeral=True)
            target_entity = game.enemies[enemy]
            target_name = target_entity["name"]
            is_enemy_target = True

        if target_entity["hp"] <= 0:
            return await ctx.send(f"❌ **{target_name}** đã tử trận từ trước, không cần bắn thêm!", ephemeral=True)

        gun_key = _resolve_key(gun_type, GUN_TYPES)
        if gun_key is None:
            valid_list = "\n".join(f"　• `{key}` — {display}" for key, display in GUN_TYPES.items())
            return await ctx.send(f"❌ Loại súng không hợp lệ! Chọn 1 trong danh sách sau:\n{valid_list}", ephemeral=True)
        gun_display = GUN_TYPES[gun_key]

        distance_key = _resolve_key(distance, DISTANCE_TYPES)
        if distance_key is None:
            valid_list = "\n".join(f"　• `{key}` — {display}" for key, display in DISTANCE_TYPES.items())
            return await ctx.send(f"❌ Khoảng cách không hợp lệ! Chọn 1 trong danh sách sau:\n{valid_list}", ephemeral=True)
        distance_display = DISTANCE_TYPES[distance_key]

        hit_chance = gun_hit_chance(gun_key, distance_key)
        is_hit = random.random() < hit_chance
        percent = round(hit_chance * 100)

        if not is_hit:
            embed = discord.Embed(
                title="💨 Trượt Phát Bắn",
                description=(
                    f"**{shooter_name}** nhắm bắn **{target_name}** bằng **{gun_display}** "
                    f"ở cự ly **{distance_display}** nhưng **TRƯỢT** (tỉ lệ trúng chỉ **{percent}%** ở cự ly này)."
                ),
                color=0x95A5A6,
            )
            embed.add_field(
                name="💢 HP",
                value=f"{hp_bar(target_entity['hp'], target_entity['max_hp'])} (không đổi)",
                inline=False,
            )
            return await ctx.send(embed=embed)

        before = target_entity["hp"]
        after = max(0, before - damage)
        target_entity["hp"] = after

        if is_enemy_target and after <= 0:
            # Ghi nhận TRƯỚC/NGAY khi zero HP — xem docstring admin_forced_kills trong
            # core/dungeon_battle.py::DungeonRun.__init__ để hiểu vì sao cần bước này
            # (nếu không, Fixer Selection/Fixer Office Quest sẽ KHÔNG được cộng tiến độ
            # dù Quái/Boss đã thực sự bị bắn hạ qua lệnh này).
            game.admin_forced_kills.add(enemy)

        if after <= 0:
            title = "☠️ TỬ TRẬN"
            description = (
                f"**{shooter_name}** đã bắn hạ **{target_name}** bằng **{gun_display}** (cự ly {distance_display})."
            )
            color = 0x992D22
        else:
            title = "🔫 Trúng Đạn"
            description = (
                f"**{target_name}** trúng **{damage}** sát thương từ **{shooter_name}** "
                f"({gun_display}, cự ly {distance_display})."
            )
            color = 0xE67E22

        embed = discord.Embed(title=title, description=description, color=color)
        embed.add_field(
            name="🎯 Tỉ Lệ Trúng",
            value=f"`{percent}%` ở cự ly **{distance_display}** — đã TRÚNG.",
            inline=False,
        )
        embed.add_field(
            name="💢 HP",
            value=f"{hp_bar(before, target_entity['max_hp'])} → {hp_bar(after, target_entity['max_hp'])}",
            inline=False,
        )
        embed.set_footer(text="💡 Dùng /result để xem lại toàn bộ trạng thái Quái/đồng đội hiện tại.")
        await ctx.send(embed=embed)

        # Nếu vừa hạ hết toàn bộ Quái trên sân (Dungeon) -> tự động lấp hành động còn
        # treo cho người chơi, giống hệt /kill kill_all, rồi mới check auto-result.
        if mode == "pve" and all(e["hp"] <= 0 for e in game.enemies.values()):
            for p in game.players.values():
                if p["hp"] > 0 and p["action"] is None:
                    p["action"] = {"type": "admin_skip", "value": 0}

        # ⚠️ Trận tìm được (qua find_battle_for_admin_target) có thể KHÔNG nằm ở kênh
        # Admin vừa gõ lệnh (VD Admin bắn roleplay 1 người đang PvP/Dungeon ở kênh
        # khác). _check_and_auto_result() gửi cảnh báo AFK / tự invoke `/result` THẲNG
        # vào ctx.channel — nếu cứ gọi bình thường ở đây, thông báo sẽ lạc sang kênh
        # Admin gõ lệnh thay vì kênh thật của trận, gây rối cho những người đang đấu.
        # -> chỉ auto-invoke khi trận ĐÚNG kênh hiện tại; khác kênh thì báo Admin tự
        # `/result` bên kênh đó, không cố gắng gửi hộ sang nhầm chỗ.
        battle_channel_id = key[0] if mode == "pvp" else key
        if battle_channel_id == ctx.channel.id:
            await self._check_and_auto_result(ctx, ctx.author, mode, key, game)
        else:
            await ctx.send(
                f"ℹ️ Trận đấu thật đang diễn ra ở <#{battle_channel_id}> — dùng `/result` bên đó để xem cập nhật đầy đủ.",
                ephemeral=True,
            )

    @commands.command(name="summon", help="[ADMIN] Triệu hồi quái vật/boss (Trong hoặc ngoài hầm ngục)")
    @app_commands.describe(monster_key="Tên ID (VD: sancho, heishou pack adept...)", is_boss="Biến thành Boss (x8 Máu, 2 Xúc xắc)")
    @commands.has_permissions(administrator=True)
    async def summon(self, ctx: commands.Context, monster_key: str, is_boss: bool = False):
        monster_key = monster_key.lower()
        if monster_key not in IDENTITY_DB:
            keys = ", ".join(list(IDENTITY_DB.keys()))
            return await ctx.send(f"❌ Không tìm thấy Identity: `{monster_key}`. Các ID hiện có: {keys}", ephemeral=True)
            
        identity = IDENTITY_DB[monster_key]
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        
        if mode == "pvp":
            return await ctx.send("❌ Không thể summon quái trong trận PvP!", ephemeral=True)
            
        is_new_dungeon = False
        if game is None:
            equip_key = self.player_equips.get(ctx.author.id)
            if not equip_key:
                return await ctx.send("❌ Bạn phải `/equip` một nhân vật trước khi tự tạo hầm ngục summon!", ephemeral=True)
            
            from core.dungeon_battle import DungeonRun
            party_info = [{"id": ctx.author.id, "name": ctx.author.display_name, "equip_key": equip_key}]
            # ⭐ Level RIÊNG THEO USER — mirror ĐÚNG wiring của cogs/dungeon.py/apocalypse.py.
            game = DungeonRun(party_info, offense_levels={ctx.author.id: user_level.get_level(self.bot, ctx.author.id)})
            game.enemies.clear() 
            self.bot.active_dungeons[ctx.channel.id] = game
            is_new_dungeon = True
            
        new_id = 1 if not game.enemies else max(game.enemies.keys()) + 1
        base_hp = get_max_hp(identity)
        # ⚠️ ĐỒNG BỘ với core/dungeon_battle.py::_spawn_enemies() / core/apoc_mobs.py —
        # lệnh Admin summon quái tay này TRƯỚC ĐÓ vẫn còn dùng số CŨ (x5-6/x20, TRƯỚC cả
        # lần giảm đầu tiên xuống x3-4/x18) do bị bỏ sót lúc đồng bộ 2 lần nerf trước —
        # nay khớp lại đúng số MỚI NHẤT (x2.5-3/x8).
        hp_multiplier = 8 if is_boss else random.uniform(2.5, 3)
        final_hp = int(base_hp * hp_multiplier)
        
        game.enemies[new_id] = {
            "name": f"{'💀 BOSS ' if is_boss else 'AI '}{identity.name} ({new_id})",
            "identity": identity,
            "hp": final_hp,
            "max_hp": final_hp,
            "sanity": 0,
            "dice": 2 if is_boss else 1, 
            "status": {"burn": 0, "bleed": 0, "tremor": 0}, 
            "action": None,
            "target_id": None,
            "block_debuff_stacks": 0,
        }
        
        game.generate_ai_actions()
        
        from cogs.dungeon import create_enemy_embeds, get_floor_image
        
        embed_msg = discord.Embed(
            title="✨ [ADMIN] Triệu hồi thành công!",
            description=f"Đã triệu hồi **{game.enemies[new_id]['name']}** vào sân!",
            color=0x9B59B6
        )
        
        if is_new_dungeon:
            embed_msg.description += "\n\nĐã tự động tạo một Hầm ngục mới cho bạn! Hãy dùng lệnh đánh để bắt đầu."
            embed_msg.set_image(url=get_floor_image(game.floor))
            
        await ctx.send(embed=embed_msg)
        
        embeds = create_enemy_embeds(game)
        if embeds:
            await ctx.send(embed=embeds[-1])

    @commands.command(
        name="skip_flashback",
        help="[ADMIN/OWNER] Bỏ qua cutscene Hồi Ức Angelica/Black Silence ở lần trigger kế tiếp."
    )
    @_is_admin_or_owner()
    async def skip_flashback(self, ctx: commands.Context):
        if ctx.channel.id in self.bot.skip_flashback_channels:
            return await ctx.send(
                "ℹ️ Kênh này đã được đánh dấu bỏ qua cutscene rồi — chỉ cần chờ lần "
                "trigger kế tiếp.", ephemeral=True,
            )
        self.bot.skip_flashback_channels.add(ctx.channel.id)
        await ctx.send(
            "🛠️ **[ADMIN OVERRIDE]** Lần cutscene Hồi Ức Angelica/The Black Silence KẾ "
            "TIẾP trong kênh này sẽ bị **bỏ qua** (chỉ 1 lần — cờ tự xoá ngay khi dùng). "
            "Embed trạng thái Distortion (nếu có) vẫn hiện bình thường."
        )

    @commands.command(
        name="skill_flashback",
        help="[ADMIN/OWNER] Ép The Black Silence tiến thẳng vào Phase Hồi Ức, bỏ qua chờ Angelica chết + cutscene."
    )
    @app_commands.describe(member="Người đang equip 'the black silence' cần ép Phase — bỏ trống = chính bạn.")
    @_is_admin_or_owner()
    async def skill_flashback(self, ctx: commands.Context, member: discord.Member = None):
        mode, key, game = self.find_battle(ctx.channel.id, ctx.author.id)
        if game is None or mode != "pve":
            return await ctx.send("❌ Lệnh này chỉ dùng được TRONG một Hầm Ngục (Dungeon) đang diễn ra!", ephemeral=True)

        target_member = member or ctx.author
        result = game.force_bygone_flashback_phase(target_member.id)

        if not result["ok"]:
            reason_text = {
                "not_in_run": "Người này không có trong tổ đội Dungeon hiện tại!",
                "wrong_identity": "Người này không trang bị **the black silence**!",
                "dead": "Người này đã tử trận, không thể ép Phase!",
                "already_bygone": "Người này đã ở trong 1 Phase 'Image of the Bygone(s)' rồi, không cần ép lại!",
            }.get(result["reason"], "Không thể ép Phase vì lý do không xác định!")
            return await ctx.send(f"❌ {reason_text}", ephemeral=True)

        await ctx.send(
            f"🛠️ **[ADMIN OVERRIDE]** Đã ép **{result['player']['name']}** tiến thẳng vào Phase Hồi Ức "
            f"— bỏ qua chờ Angelica tử vong + toàn bộ cutscene!"
        )
        await ctx.send(embed=_build_flashback_distorted_embed(result["player"], is_player=True))


async def setup(bot):
    await bot.add_cog(CombatCog(bot))