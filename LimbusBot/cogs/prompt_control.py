"""cogs/prompt_control.py

ĐIỀU KHIỂN NHÂN VẬT BẰNG PROMPT — `/lenh <câu>` hoặc `!lenh <câu>`.

Ví dụ:  /lenh chạy tới con gần nhất rồi dùng Thuỷ Cầu
        !lenh tụ lực rồi đánh @Nam
        !lenh đi tới bia tập rồi đánh thường 3 lần   (tối đa 4 bước/câu)

===================================================================
CÁCH HOẠT ĐỘNG — AI CHỈ ĐỀ XUẤT, LUẬT GAME VẪN DO LỆNH GỐC KIỂM TRA:
===================================================================
    1. Cog dựng SNAPSHOT (vị trí, tầm với, danh sách mục tiêu) theo 3 chế độ:
         - "babel": đang đứng trong 1 BabelRun ở kênh này (Tháp Zenith)
         - "dummy": đang ở Thread Sân Tập (Ma Nộm / ô 🎯 Bia Tập)
         - "pvp"  : còn lại (Đấu Ma Pháp) — mục tiêu = người được @mention + người
                    cùng bản đồ Vị Trí (nếu kênh có map)
    2. core/prompt_control_ai.interpret_prompt() dịch câu thành tối đa 4 BƯỚC đã validate.
    3. Cog THỰC THI từng bước bằng cách GỌI LẠI callback của đúng lệnh thật
       (`kynang`, `atk`, `thu`, `ne`, `tap`, `move`) — Mana, tầm đánh, Choáng/Đóng Băng,
       Mê Hoặc, gai, Thể Lực... đều do lệnh gốc tự chặn như khi gõ tay. Cog KHÔNG có
       đường tắt nào vòng qua luật game.
    4. Một bước bị lệnh gốc từ chối (❌/⚠️, Choáng, Đóng Băng) -> DỪNG, bỏ các bước còn lại
       (tránh chuỗi hành động lệch ý người chơi).

Ngoài chiến đấu/di chuyển, còn 3 nhóm bước (xem core/prompt_control_ai.py):
    command      — gọi hộ lệnh trong core/prompt_command_registry.py (ăn uống, nấu, Tháp Zenith
                   [babel_enter/status/leave/restore], đầu hàng [thua], mở Hồn Thư, chữa bệnh...). Chạy check của lệnh thật; nhóm "confirm" hỏi [Xác nhận].
    gear_equip / gear_unequip — mặc/cởi Vũ Khí, Giáp, Phụ Kiện, Khiên (gọi core/equipment.py như nút bấm).
    sword_train  — 🗡️ Luyện Kiếm (Con Đường Kiếm Sĩ): người chơi TẢ buổi tập bằng câu chữ, AI ánh xạ
                   thành trụ cột luyện + chọn thầy + viết vài câu tường thuật; ĐIỂM/TỐC ĐỘ do
                   core/sword_path.py tính (cùng cooldown với nút Kiếm Đạo trong Hồn Thư).

Cài đặt: đặt file này ở cogs/prompt_control.py và load extension `cogs.prompt_control` như
các cog khác. Cần đi kèm core/prompt_command_registry.py + core/prompt_control_ai.py bản mới. Tuỳ chọn: config.PROMPT_CONTROL_AI_MODEL.
"""
from __future__ import annotations

import asyncio
import copy
import difflib
import inspect
import json
import logging
import math
import re
import typing
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands

from config import COLOR_EQUIP

from cogs import personal_skills as ps
from cogs.soul_book_equipment import SLOT_LABELS, _equip_error_text
from core import babel_tower
from core import clinic as clinic_core
from core import duel_dummy as dummy
from core import equipment as eq
from core import field_position as fp
from core import guild_hall as gh
from core import npc_engine as npce
from core import prompt_command_registry as reg
from core import prompt_control_ai as pc_ai
from core import shadow_duel as shd
from core import sword_path as swp
try:                                   # ⭐ Gợi ý Cấp 3 (cùng nguồn với UI Kiếm Đạo)
    from core import sword_plan
except ImportError:
    try:
        import sword_plan
    except ImportError:
        sword_plan = None
from core import weapon_skills as wskill
from core import inventory as inv
from core.economy import get_hardcore_hp, hardcore_hp_cap
from core.storage import save_state
from data import recipes as rdata
from data.channel_maps import CHANNEL_MAPS, DUMMY_MAP_KEY, DUMMY_ZONE_LABEL
from data import shops as shopdata
from data import sword_path as sp
from data import sword_path_stage2 as sp2
from data import sword_path_stage3 as sp3
from data import sword_path_stage4 as sp4
from data import sword_path_stage5 as sp5
from data import sword_path_stage6 as sp6
from data import sword_path_stage7 as sp7
from data import sword_train_story as story
from data.clinics import CLINIC_KEYS
from data.guild_supplies import GUILD_SUPPLIES, SUPPLY_DEPOT_SHOP_KEY
from data.monster_materials import material_display_name
from data.personal_skills import PERSONAL_SKILLS

log = logging.getLogger(__name__)

STEP_PAUSE_SECONDS = 0.7      # nghỉ giữa 2 bước để tin nhắn của các lệnh gốc hiện đúng thứ tự.
MAX_MOVE_TO_HOPS = 3          # !move chỉ đi 1 trục/lần -> đi chéo cần tối đa ~2-3 lần gọi.
MAX_PVP_MAP_TARGETS = 10
MAX_BABEL_ALLIES = 4          # đồng đội đưa vào snapshot Tháp (tổng mục tiêu vẫn <= MAX_TARGETS_IN_PROMPT).
_MENTION_RE = re.compile(r"<@!?(\d+)>")
_NO_MENTIONS = discord.AllowedMentions.none()

# --- CHẾ ĐỘ TỰ ĐỘNG (không cần gõ /lenh): người chơi bật bằng `!lenh_auto on`, sau đó chat
# thường trong kênh, câu nào giống mệnh lệnh chiến đấu/di chuyển sẽ tự được dịch + chạy.
AUTO_DEFAULT_ON = False       # True = ai cũng bật sẵn (dễ bấm nhầm khi chat với nhau).
_AUTO_FILE = Path(__file__).resolve().parent.parent / "data" / "prompt_control_auto.json"
# Bộ lọc rẻ (không tốn API): chỉ gọi AI khi câu có từ giống hành động hoặc nhắc tên skill.
_ACTION_WORDS = frozenset(
    "di chay tien lui buoc len xuong trai phai bac nam dong tay toi gan danh tan cong "
    "dam chem dung thi trien tung ne thu do chan tu luc ngam nham".split()
)
# Nhóm "tiện ích" (không phải chiến đấu): mặc/cởi đồ, ăn uống, nấu, chữa bệnh.
_EQUIP_WORDS = frozenset("mac deo coi thao giap khien trang".split())       # cổng chat tự động
_EQUIP_CONTEXT_WORDS = _EQUIP_WORDS | frozenset("cam vu khi tay phu kien go".split())   # nhồi kho đồ vào prompt
_EAT_WORDS = frozenset("uong nau dut".split())      # + "an" (xem _utility_like: chỉ khi câu ngắn).
_MED_WORDS = frozenset("chua tri cuu phau thuat cam nan bang".split())   # chỉ tính khi là Bác Sĩ/Y Tá.
# Luyện kiếm: chỉ nhồi khối SWORD vào prompt khi câu có động từ luyện + danh từ kiếm (rẻ, không tốn API).
# KHÔNG thêm vào cổng chat tự động (_utility_like): "hôm qua tôi luyện kiếm" không được tự tính là 1 buổi.
_SWORD_VERBS = frozenset("luyen tap huan hoc vung ren day nho".split())
_SWORD_NOUNS = frozenset("kiem katana longsword greatsword rapier dagger dao".split())
MAX_RECIPES_IN_PROMPT = 15
MAX_BAG_LINES = 12

# Mã thủ thuật (khớp trang guide "Phòng Khám — Chữa Thương Tổn"). Đổi ở guide thì sửa cả ở đây.
_PROC_BOTH = {
    "cam_mau": "Chảy Máu", "khang_sinh": "Nhiễm Trùng", "nan_xuong": "Gãy Xương",
    "nghi_ngoi_theo_doi": "Chấn Động Não", "giai_doc": "Ngộ Độc",
    "u_am_hoi_nhiet": "Hạ Thân Nhiệt", "dieu_tri_bong": "Bỏng",
}
_PROC_DOCTOR_ONLY = {
    "co_dinh_chan_thuong": "Đa Chấn Thương", "dieu_tri_benh": "Bệnh (Sốt/Viêm Phổi)",
    "hut_ma_luc": "Bệnh Ma Thạch", "giai_ma_thach_cap_cuu": "Hoá Đá Ma Thạch",
    "hoi_suc_ho_hap": "Ngạt Nước", "chong_soc_dien": "Điện Giật",
    "truyen_dich_mau": "Sốc Mất Máu", "khang_sinh_tinh_mach": "Nhiễm Trùng Huyết",
    "hoi_suc_tich_cuc": "Suy Đa Tạng",
}
_STAFF_LABELS = {"admin": "Admin (làm mọi ca)", "doctor": "Bác Sĩ",
                 "nurse": "Y Tá (chỉ ca KHÔNG cần phẫu thuật)"}
_CONFIRM_TIMEOUT_SECONDS = 30


_PAREN_RE = re.compile(r"\([^)]*\)")


def _name_variants(name: str) -> set[str]:
    """Tên món kèm đuôi giá/tiếng Anh, VD '🍺 Bia Lớn (50k)', 'Bình Hồi Phục (Health Potion)':
    lấy cả bản đầy đủ lẫn bản đã bỏ phần trong ngoặc, đã bỏ dấu/emoji."""
    base = pc_ai._norm(_PAREN_RE.sub(" ", name))
    return {v for v in (pc_ai._norm(name), base) if v}


def _match_key(raw: str, pairs: list[tuple[str, str]]) -> str:
    """Đưa TÊN món/quán (hoặc key viết lệch) về key thật. Thứ tự: khớp đúng key/tên -> khớp
    chứa nhau nhưng CHỈ khi duy nhất 1 ứng viên (tránh đoán bừa). Không khớp -> trả nguyên."""
    n = pc_ai._norm(raw)
    if not n:
        return raw
    for key, name in pairs:
        nk = pc_ai._norm(key)
        if n in (nk, nk.replace(" ", "_")) or n in _name_variants(name):
            return key
    loose = [key for key, name in pairs
             if any(n in v or v in n for v in _name_variants(name) if len(v) >= 4) and len(n) >= 4]
    if len(loose) == 1:
        return loose[0]
    words = set(n.split())
    if len(words) >= 2:   # 'đồng hồ thỏ trắng' ⊂ 'dong ho qua quyt tho trang'
        subset = [key for key, name in pairs
                  if any(words <= set(v.split()) for v in _name_variants(name))]
        if len(subset) == 1:
            return subset[0]
    # Key bị AI chép lệch 1-2 ký tự (vd quan_ruong_ven_duong -> quan_ruou_ven_duong).
    cands: dict[str, str] = {}
    for key, name in pairs:
        cands[pc_ai._norm(key)] = key
        for v in _name_variants(name):
            cands.setdefault(v, key)
    close = difflib.get_close_matches(n, list(cands), n=2, cutoff=0.85)
    if close and (len(close) == 1 or cands[close[0]] == cands[close[1]]):
        return cands[close[0]]
    return raw


def _shop_pairs() -> list[tuple[str, str]]:
    return [(k, shopdata.shop_display_name(k)) for k in shopdata.SHOP_KEYS]


def _item_pairs(shop_key: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    try:
        for _cat, rows in shopdata.items_by_category(shop_key):
            out += [(k, it["name"]) for k, it in rows]
    except Exception:
        pass
    return out


def _supply_pairs() -> list[tuple[str, str]]:
    return [(k, v["name"]) for k, v in GUILD_SUPPLIES.items()]


class _StepContext:
    """Bọc commands.Context để BIẾT lệnh gốc có từ chối hay không mà KHÔNG sửa lệnh gốc:
    lệnh gốc báo lỗi bằng `ctx.send('❌ ...')`/`'⚠️ ...'` hoặc embed 'Đang Bị Choáng/Đóng Băng'.
    Mọi thuộc tính khác (author, channel, guild...) chuyển thẳng xuống Context thật."""
    _FAIL_TEXT = ("❌", "⚠️")
    _FAIL_EMBED = ("💫 Đang Bị", "❄️ Đang Bị")

    def __init__(self, ctx: commands.Context, message: discord.Message | None = None):
        self._ctx = ctx
        self.failed = False
        if message is not None:   # vd babel_enter (prefix) chỉ đọc đồng đội từ ctx.message.mentions.
            self.message = message

    def __getattr__(self, name):
        return getattr(self._ctx, name)

    async def send(self, content=None, **kwargs):
        if isinstance(content, str) and content.lstrip().startswith(self._FAIL_TEXT):
            self.failed = True
        embed = kwargs.get("embed")
        if embed is not None and str(embed.title or "").startswith(self._FAIL_EMBED):
            self.failed = True
        return await self._ctx.send(content, **kwargs)


class _ConfirmView(discord.ui.View):
    """[Xác nhận]/[Huỷ] — CHỈ người ra lệnh bấm được."""

    def __init__(self, author_id: int):
        super().__init__(timeout=_CONFIRM_TIMEOUT_SECONDS)
        self.author_id = author_id
        self.value: bool | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Đây không phải lệnh của bạn.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Xác nhận", style=discord.ButtonStyle.success)
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = True
        await interaction.response.edit_message(view=None)
        self.stop()

    @discord.ui.button(label="Huỷ", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = False
        await interaction.response.edit_message(view=None)
        self.stop()


class PromptControlCog(commands.Cog):
    """Cầu nối prompt -> lệnh thật. Không giữ state game nào riêng."""

    def __init__(self, bot):
        self.bot = bot
        self._busy: set[int] = set()   # user đang có chuỗi lệnh chạy dở — chặn chồng chéo.
        self._auto_prefs: dict[str, bool] = self._load_auto_prefs()
        self._audited = False

    @commands.Cog.listener("on_ready")
    async def _audit_registry(self):
        """Báo (log) các lệnh có trong registry mà bot không có — chúng tự bị ẩn khỏi prompt.
        Kèm CHẨN ĐOÁN để biết vì sao: cog chứa lệnh chưa nạp, hay lệnh thật tên khác/là lệnh con."""
        if self._audited:
            return
        self._audited = True
        missing = reg.audit(lambda n: self.bot.get_command(n) is not None, set())["missing_in_bot"]
        if not missing:
            return
        log.warning("[prompt_control] registry có lệnh bot không có (sẽ bị ẩn): %s", ", ".join(missing))

        # Lệnh có thật nhưng tên khác (hoặc là lệnh CON của 1 nhóm: 'guide dungeon' thay vì
        #    'guide_dungeon') -> gợi ý tên gần nhất để sửa registry cho khớp.
        import difflib
        real = {c.qualified_name: c for c in self.bot.walk_commands()}
        flat = {q.replace(" ", "_").casefold(): q for q in real}
        for name in missing:
            if name in flat:
                log.warning("[prompt_control] %r thật ra là lệnh con %r — sửa registry/`_call` theo tên đó.", name, flat[name])
                continue
            near = difflib.get_close_matches(name, list(real), n=3, cutoff=0.5)
            if near:
                log.warning("[prompt_control] %r không có; lệnh gần giống trong bot: %s", name, ", ".join(near))

    # ------------------------------------------------------------------
    # Chế độ tự động: chat thường -> tự dịch thành lệnh (không cần /lenh)
    # ------------------------------------------------------------------
    @staticmethod
    def _load_auto_prefs() -> dict[str, bool]:
        try:
            data = json.loads(_AUTO_FILE.read_text(encoding="utf-8"))
            return {str(k): bool(v) for k, v in data.items()} if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_auto_prefs(self) -> None:
        try:
            _AUTO_FILE.parent.mkdir(parents=True, exist_ok=True)
            _AUTO_FILE.write_text(json.dumps(self._auto_prefs), encoding="utf-8")
        except OSError:
            log.exception("[prompt_control] không lưu được %s", _AUTO_FILE)

    def _auto_enabled(self, user_id: int) -> bool:
        return self._auto_prefs.get(str(user_id), AUTO_DEFAULT_ON)

    @staticmethod
    def _combat_like(text: str, skill_names: list[str]) -> bool:
        norm = pc_ai._norm(text)
        if _ACTION_WORDS & set(norm.split()):
            return True
        padded = f" {norm} "
        return any(a and f" {a} " in padded for a in pc_ai.skill_alias_map(skill_names))

    def _utility_like(self, ctx_or_member, text: str) -> bool:
        """Câu giống lệnh NGOÀI chiến đấu: mặc/cởi đồ, ăn uống, nấu, lệnh trong registry, và
        (chỉ khi là Bác Sĩ/Y Tá) chữa bệnh. Rẻ, không tốn API."""
        norm = pc_ai._norm(text)
        toks = norm.split()
        tokset = set(toks)
        if reg.auto_hit(norm) or (_EQUIP_WORDS & tokset) or (_EAT_WORDS & tokset):
            return True
        if "an" in tokset and len(toks) <= 8:
            return True
        if _MED_WORDS & tokset:
            return bool(self._clinic_staff(ctx_or_member))
        return False

    def npc_channel_fast_command(self, user_id: int, content: str) -> str | None:
        """Dùng chung cho prompt_control + guild_npcs: trong kênh NPC, câu này có phải lệnh XEM
        chạy thẳng không? (tôn trọng công tắc `!lenh_auto` của người chơi)."""
        if not self._auto_enabled(user_id):
            return None
        return reg.fast_read_command(content, lambda n: self.bot.get_command(n) is not None)

    def takes_npc_channel_message(self, message: discord.Message) -> bool:
        """Trong thread Sân Tập (Ma Nộm / Bia Tập) có NPC gắn sẵn: tin này có phải LỆNH CHIẾN ĐẤU
        để cog này tự chạy (NPC im) không? Chặt hơn `_combat_like` để chat nhập vai với NPC không
        bị nuốt: chỉ tính khi câu nhắc tên skill đang dùng được, hoặc MỞ ĐẦU bằng động từ hành động.
        Tôn trọng công tắc `!lenh_auto` (tắt -> luôn False, NPC trả lời như cũ). Dùng chung với
        cogs/guild_npcs.py."""
        if message.guild is None or not self._auto_enabled(message.author.id):
            return False
        if (gh.map_key_for_thread(self.bot, message.guild.id, message.channel.id) != DUMMY_MAP_KEY
                and not shd.has_shadow(self.bot, message.author.id)):   # đang đấu Bóng cũng nhận lệnh chiến đấu
            return False
        norm = pc_ai._norm(message.content.strip())
        toks = norm.split()
        if not toks:
            return False
        if toks[0] in _ACTION_WORDS:
            return True
        padded = f" {norm} "
        return any(a and f" {a} " in padded for a in pc_ai.skill_alias_map(self._skill_names(message.author)))

    @commands.command(
        name="lenh_auto",
        help="Bật/tắt chế độ tự điều khiển bằng chat thường (không cần /lenh). "
             "Dùng: !lenh_auto on | off (bỏ trống = xem trạng thái).",
    )
    async def lenh_auto(self, ctx: commands.Context, mode: str = ""):
        uid = str(ctx.author.id)
        mode = mode.strip().casefold()
        if mode in ("on", "bat", "bật"):
            self._auto_prefs[uid] = True
        elif mode in ("off", "tat", "tắt"):
            self._auto_prefs[uid] = False
        elif mode:
            return await ctx.send("❌ Dùng: `!lenh_auto on` hoặc `!lenh_auto off`.")
        else:
            state = "BẬT" if self._auto_enabled(ctx.author.id) else "TẮT"
            return await ctx.send(f"🤖 Chế độ tự điều khiển bằng chat: **{state}**.")
        self._save_auto_prefs()
        if self._auto_prefs[uid]:
            await ctx.send(
                "✅ Đã BẬT. Giờ bạn chat thường, VD `đi lên 3 bước rồi đánh con gần nhất`, "
                "nhân vật sẽ tự làm. Tắt bằng `!lenh_auto off`."
            )
        else:
            await ctx.send("✅ Đã TẮT chế độ tự điều khiển.")

    @commands.Cog.listener("on_message")
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        content = message.content.strip()
        if not content or len(content) > pc_ai.MAX_PROMPT_CHARS:
            return
        prefix = self.bot.command_prefix
        if (isinstance(prefix, str) and content.startswith(prefix)) or content.startswith("/"):
            return
        uid = message.author.id
        if not self._auto_enabled(uid) or uid in self._busy:
            return
        # Kênh đang gắn NPC: guild_npcs trả lời mọi tin thường ở đó -> không tranh, TRỪ lối đi hẹp:
        # câu chính xác là 1 lệnh XEM (VD "vị trí", "xem nhiễm ma lực") thì chạy thẳng, không qua AI.
        if npce.npc_key_for_channel(self.bot, message.guild.id, message.channel.id) is not None:
            fast = self.npc_channel_fast_command(uid, content)
            if fast is not None:
                self._busy.add(uid)
                try:
                    ctx = await self.bot.get_context(message)
                    await self._run_command(ctx, {"name": fast, "args": []}, [])
                except Exception:
                    log.exception("[prompt_control] lệnh nhanh trong kênh NPC lỗi: %s", fast)
                finally:
                    self._busy.discard(uid)
                return
            # Thread Sân Tập: lệnh chiến đấu chạy thẳng (guild_npcs đã nhường qua takes_npc_channel_message).
            if not self.takes_npc_channel_message(message):
                return
        if pc_ai.cooldown_remaining(uid) > 0:
            return
        combat = self._combat_like(content, self._skill_names(message.author))
        ctx = await self.bot.get_context(message)
        utility = self._utility_like(ctx, content)
        if not (combat or utility):
            # Debug: câu bị bỏ qua vì không khớp từ khoá nào -> xem log để bổ sung kw vào registry.
            _norm_text = pc_ai._norm(content)
            if _norm_text.split()[:1] and _norm_text.split()[0] in ("xem", "check", "kiem", "coi"):
                logging.getLogger(__name__).info("[lenh_auto] bỏ qua (không khớp từ khoá): %r", _norm_text)
            return

        mode, _run = self._detect_mode(ctx)
        # Đấu Ma Pháp (pvp) chiến đấu chỉ tự chạy khi kênh có bản đồ Vị Trí; lệnh tiện ích
        # (ăn uống, mặc đồ, chữa bệnh...) thì kênh nào cũng được.
        if mode == "pvp" and not utility and ps.resolve_channel_map(message.channel, bot=self.bot) is None:
            return

        self._busy.add(uid)
        try:
            await self._handle(ctx, content, auto=True)
        finally:
            self._busy.discard(uid)

    # ------------------------------------------------------------------
    # Lệnh chính
    # ------------------------------------------------------------------
    @commands.hybrid_command(
        name="lenh",
        description="Ra lệnh cho nhân vật bằng câu chữ tự nhiên (AI dịch ra kỹ năng/di chuyển).",
    )
    @app_commands.describe(cau_lenh="VD: 'chạy tới con gần nhất rồi dùng Thuỷ Cầu'")
    async def lenh(self, ctx: commands.Context, *, cau_lenh: str):
        actor = ctx.author
        if ctx.guild is None:
            return await ctx.send("❌ Chỉ dùng được trong server.")
        wait = pc_ai.cooldown_remaining(actor.id)
        if wait > 0:
            return await ctx.send(f"⏳ Đợi thêm `{wait:.1f}s` rồi ra lệnh tiếp.")
        if actor.id in self._busy:
            return await ctx.send("⏳ Lệnh trước vẫn đang thực thi — đợi xong đã.")

        self._busy.add(actor.id)
        try:
            await ctx.defer()
            await self._handle(ctx, cau_lenh)
        finally:
            self._busy.discard(actor.id)

    async def _handle(self, ctx: commands.Context, raw_prompt: str, *, auto: bool = False) -> None:
        actor = ctx.author
        mode, run = self._detect_mode(ctx)
        prompt_text, mentioned = self._resolve_mentions(ctx, raw_prompt)
        snapshot = self._build_snapshot(ctx, mode, run, mentioned)
        skill_names = self._skill_names(actor)
        snapshot["skill_notes"], snapshot["skill_blocked"] = self._skill_notes(actor, mode, skill_names)
        available = {n: c for n, c in reg.BY_NAME.items() if self.bot.get_command(n) is not None}
        # Đấu Ma Pháp (mô hình N-người): `thua` chỉ có nghĩa khi đang dính combat (lệnh gốc còn
        # kiểm thêm Sinh Mệnh Tuần < 5%) -> chưa dính combat thì đừng đưa vào prompt.
        if mode != "shadow" and actor.id not in ps._active_set(self.bot):
            available.pop("thua", None)
        cmds = reg.select(prompt_text, available)
        self._extend_snapshot(ctx, snapshot, prompt_text, mentioned, cmds, available)
        await self._patient_injury_refs(snapshot, mentioned)

        pc_ai.mark_used(actor.id)
        loop = asyncio.get_running_loop()
        plan = await loop.run_in_executor(None, pc_ai.interpret_prompt, prompt_text, snapshot,
                                          skill_names, cmds)

        if plan is None:
            if auto:   # chat thường: đừng dội tin nhắn, chỉ thả reaction báo AI đang lỗi.
                try:
                    await ctx.message.add_reaction("⚠️")
                except discord.HTTPException:
                    pass
                return
            return await ctx.send(
                "⚠️ Trợ lý AI đang không khả dụng (hết quota/lỗi mạng) — dùng lệnh thường: "
                "`!kynang`, `!atk`, `!thu`, `!ne`, `!tap`, `!move`."
            )

        reply = discord.utils.escape_mentions(plan.get("reply") or "")
        steps = plan["steps"]
        if not steps:
            if auto:   # không phải mệnh lệnh -> im lặng, coi như tin nhắn chat bình thường.
                if plan.get("dropped") and pc_ai.skill_alias_map(skill_names) and \
                        self._combat_like(prompt_text, skill_names):
                    await ctx.send("⚠️ Không thực hiện được: " + "; ".join(plan["dropped"][:3]),
                                   allowed_mentions=_NO_MENTIONS)
                return
            return await ctx.send(reply or "🤔 Mình chưa hiểu bạn muốn nhân vật làm gì.",
                                  allowed_mentions=_NO_MENTIONS)

        names = {str(t["ref"]): t["name"] for t in snapshot["targets"]}
        lines = [f"🧠 {reply}"] if reply else []
        lines += [f"`{i}.` {self._describe_step(s, names)}" for i, s in enumerate(steps, 1)]
        await ctx.send("\n".join(lines), allowed_mentions=_NO_MENTIONS)

        for i, step in enumerate(steps):
            if i:
                await asyncio.sleep(STEP_PAUSE_SECONDS)
            try:
                ok = await self._run_step(ctx, step, mode, run, mentioned)
            except Exception:
                log.exception("[prompt_control] lỗi khi thực thi bước %r", step)
                await ctx.send("⚠️ Có lỗi khi thực thi bước này — dừng chuỗi lệnh.")
                return
            if ok and step["type"] == "command" and step["name"] == "bong":
                mode, run = self._detect_mode(ctx)   # Bóng vừa xuất hiện -> các bước đánh phía sau chạy theo trận Bóng.
            if ok and step["type"] == "command" and step["name"] in reg.TERMINAL_COMMANDS:
                if len(steps) - i - 1:
                    await ctx.send("⏸️ Bối cảnh đã đổi (Post Tháp mới / sang Post mới) — "
                                   "dừng chuỗi ở đây, các bước sau hãy ra lệnh lại.")
                return
            if not ok:
                left = len(steps) - i - 1
                if left:
                    await ctx.send(f"⏹️ Bước này không thực hiện được — bỏ {left} bước còn lại.")
                return
            if mode == "shadow" and not shd.has_shadow(self.bot, actor.id):   # trận Bóng đã kết thúc giữa chừng
                if len(steps) - i - 1:
                    await ctx.send("🏁 Trận với Bóng đã kết thúc — bỏ các bước còn lại.")
                return

        # Tháp Zenith: tầng chỉ được GHI NHẬN dọn sạch (tiến độ, drop, nút "Vào Tầng Tiếp Theo")
        # khi `babel_status` chạy — nên hạ xong quái bằng /lenh thì tự gọi hộ, khỏi gõ tay.
        if mode == "babel" and run is not None:
            try:
                if run.is_cleared():
                    await self._run_command(ctx, {"type": "command", "name": "babel_status", "args": []}, mentioned)
            except Exception:
                log.exception("[prompt_control] không tự gọi được babel_status sau khi dọn tầng")

    # ------------------------------------------------------------------
    # Nhận diện chế độ + dựng snapshot
    # ------------------------------------------------------------------
    def _detect_mode(self, ctx: commands.Context):
        run = ps._active_babel_run(self.bot, ctx.channel.id)
        if run is not None and ctx.author.id in run.players:
            return "babel", run
        if shd.has_shadow(self.bot, ctx.author.id):   # đang có trận với Bóng (cogs/shadow_duel.py)
            return "shadow", None
        if gh.map_key_for_thread(self.bot, ctx.guild.id, ctx.channel.id) == DUMMY_MAP_KEY:
            return "dummy", None
        return "pvp", None

    def _resolve_mentions(self, ctx: commands.Context, text: str):
        """`<@id>` -> `@TênHiển Thị` để AI đọc được; trả kèm danh sách Member đã nhắc."""
        found: dict[int, discord.Member] = {}

        def repl(m: re.Match) -> str:
            member = ctx.guild.get_member(int(m.group(1)))
            if member is None:
                return "@?"
            found[member.id] = member
            return f"@{member.display_name}"

        return _MENTION_RE.sub(repl, text), list(found.values())

    def _skill_names(self, actor: discord.Member) -> list[str]:
        if ps._is_owner_or_admin(actor):
            keys = list(PERSONAL_SKILLS)
        else:
            keys = sorted(ps._owned_skills(self.bot, actor.id))
        names = [PERSONAL_SKILLS[k]["name"] for k in keys if k in PERSONAL_SKILLS]
        try:  # Skill Vũ Khí theo vũ khí ĐANG trang bị (đã mở khoá).
            info = wskill.available_skills_for_equipped(self.bot, actor.id)
            if info.get("ok"):
                names += [sk["name"] for sk in info.get("unlocked", [])]
        except Exception:
            log.exception("[prompt_control] không đọc được Skill Vũ Khí")
        return names

    def _skill_notes(self, actor: discord.Member, mode: str, names: list[str]) -> tuple[dict[str, str], list[str]]:
        """({tên_skill: nhãn_loại}, [tên_skill_không_dùng_được_ở_bối_cảnh_này]).

        Nhãn giúp AI chọn đúng skill (đơn/AOE/tự thân/đồng đội/cả đội/Quyến Rũ) và biết khi nào
        cần nhắm đồng đội. Luật lấy đúng như `!kynang`: trong Tháp, skill Chiến Đấu chưa có
        `dmg_base` (và không phải Quyến Rũ) bị chặn hẳn -> đưa vào danh sách 'không dùng được'
        để AI khỏi chọn nhầm và bước bị vứt sớm. Skill Vũ Khí không có dữ liệu -> không nhãn."""
        by_name = {str(v.get("name")): (k, v) for k, v in PERSONAL_SKILLS.items()}
        notes: dict[str, str] = {}
        blocked: list[str] = []
        labels = {"single": "đơn mục tiêu", "aoe": "AOE", "self": "tự thân",
                  "ally": "đồng đội", "team": "cả đội"}
        for name in names:
            hit = by_name.get(name)
            if hit is None:
                continue
            key, data = hit
            try:
                if ps._is_charm_skill(key):
                    notes[name] = "Quyến Rũ"
                    continue
                tmode = data.get("target_mode", "single")
                notes[name] = labels.get(tmode, str(tmode))
                combat = ps.is_combat_skill(data) or (
                    data.get("dmg_base") is not None and tmode in ("single", "aoe"))
                if mode == "babel" and combat and data.get("dmg_base") is None:
                    blocked.append(name)
            except Exception:
                log.exception("[prompt_control] không dựng được nhãn skill %r", name)
        return notes, blocked

    def _actor_state(self, ctx: commands.Context, mode: str, run) -> dict | None:
        """Vị trí HIỆN TẠI — chỉ ĐỌC, không tự spawn (khác get_field_state)."""
        uid = ctx.author.id
        if mode == "babel":
            return run.players_field.get(uid)
        if mode == "dummy":
            state = gh.get_position(self.bot, uid)
            return state if state.get("map_key") == DUMMY_MAP_KEY else None
        if mode == "shadow":   # trận Bóng không dùng bản đồ Vị Trí
            return None
        chan_map = ps.resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is None:
            return None
        state = ps._field_positions(self.bot).get(uid)
        return state if state and state.get("channel_key") == chan_map.map_key else None

    @staticmethod
    def _dummy_anchor(x: int, y: int):
        """(khoảng_cách, ax, ay) tới ô gần nhất của vùng 🎯 Bia Tập; None nếu map không có."""
        chan_map = CHANNEL_MAPS.get(DUMMY_MAP_KEY)
        if chan_map is None:
            return None
        best = None
        for z in chan_map.zones_with_label(DUMMY_ZONE_LABEL):
            ax = min(max(x, z.x_range[0]), z.x_range[1])
            ay = min(max(y, z.y_range[0]), z.y_range[1])
            d = math.hypot(ax - x, ay - y)
            if best is None or d < best[0]:
                best = (d, ax, ay)
        return best

    def _build_snapshot(self, ctx: commands.Context, mode: str, run, mentioned: list) -> dict:
        actor = ctx.author
        state = self._actor_state(ctx, mode, run)
        snap: dict = {
            "mode": mode,
            "position": {"x": state["x"], "y": state["y"]} if state else None,
            "reach": None, "targets": [], "current_target": None, "notes": [],
        }

        if mode == "babel":
            snap["reach"] = ps.field_range_for_basic_attack(self.bot, actor.id)
            snap["current_target"] = run.players[actor.id].get("target_mob_id")
            snap["notes"].append(f"Đang ở Tháp Zenith tầng {run.floor}.")
            range_skill = ps.basic_attack_range_skill_data(self.bot, actor.id)
            rows = []
            for mid, mob in run.mobs.items():
                if not babel_tower.is_mob_alive(mob):
                    continue
                dist = fp.distance_3d(state, mob) if state else None
                rows.append((dist if dist is not None else 1e9, {
                    "ref": mid, "name": mob["name"],
                    "hp_pct": round(mob["hp"] / max(1, mob["max_hp"]) * 100),
                    "distance": round(dist, 1) if dist is not None else None,
                    "in_reach": bool(state) and babel_tower.player_can_hit_mob(range_skill, mob, state),
                }))
            rows.sort(key=lambda r: r[0])
            # Đồng đội cùng lượt leo: chỉ là mục tiêu cho skill hồi/khiên/buff (`ally`: True).
            allies = []
            for uid in run.players:
                if uid == actor.id:
                    continue
                member = ctx.guild.get_member(uid)
                if member is None or member.bot:
                    continue
                st = run.players_field.get(uid)
                try:
                    hp_pct = round(get_hardcore_hp(self.bot, uid) / max(1, hardcore_hp_cap(self.bot, uid)) * 100)
                except Exception:
                    hp_pct = None
                dist = fp.distance_3d(state, st) if state and st else None
                allies.append({
                    "ref": f"player:{uid}", "name": member.display_name, "hp_pct": hp_pct,
                    "distance": round(dist, 1) if dist is not None else None,
                    "in_reach": None, "ally": True,
                })
            allies = allies[:MAX_BABEL_ALLIES]
            room = max(0, pc_ai.MAX_TARGETS_IN_PROMPT - len(allies))
            snap["targets"] = [t for _, t in rows[:room]] + allies

        elif mode == "dummy":
            status = dummy.get_dummy_status(self.bot, actor.id)
            dist, on_tile = None, False
            if state:
                anchor = self._dummy_anchor(state["x"], state["y"])
                if anchor is not None:
                    dist, on_tile = round(anchor[0], 1), anchor[0] == 0
            snap["targets"] = [{
                "ref": "dummy", "name": "Ma Nộm Luyện Tập",
                "hp_pct": round(status["hp"] / max(1, status["max_hp"]) * 100),
                "distance": dist, "in_reach": on_tile,
            }]
            snap["notes"].append(
                "Đánh Ma Nộm CHỈ được khi đứng đúng ô 🎯 Bia Tập — "
                + ("đang đứng đúng ô." if on_tile else "hiện CHƯA đứng đúng ô, cần move_to dummy trước.")
            )

        elif mode == "shadow":
            sid = shd.shadow_id(actor.id)
            reach = ps.field_range_for_basic_attack(self.bot, actor.id)
            snap["reach"] = reach
            cog = self.bot.get_cog("ShadowDuelCog")
            dist = None
            if cog is not None:
                try:
                    dist = round(float(cog._get_dist(actor.id)), 1)
                except Exception:
                    log.exception("[prompt_control] không đọc được khoảng cách tới Bóng")
            snap["targets"] = [{
                "ref": "shadow", "name": "Bóng",
                "hp_pct": round(get_hardcore_hp(self.bot, sid) / max(1, hardcore_hp_cap(self.bot, sid)) * 100),
                "distance": dist,
                "in_reach": None if dist is None else dist <= reach,
            }]
            snap["notes"].append(
                "Đang đấu tay đôi với Bóng (bản sao của bạn) — không có bản đồ, chỉ có khoảng cách. "
                "Sau MỖI hành động của bạn, Bóng đáp trả 1 lượt. Đánh Thường/Skill Vũ Khí phải trong tầm; "
                "ngoài tầm thì áp sát (move_to shadow)."
            )
            smode = shd.shadow_mode(self.bot, actor.id)
            if smode == "saint":
                snap["notes"].append("Đây là trận THỬ THÁNH: Bóng mang sức mạnh Thánh Cấp, thắng là được phong Thánh, "
                                     "thua KO phải chờ rất lâu, bỏ cuộc thì chờ ngắn hơn.")
            elif smode == "practice":
                snap["notes"].append("Đây là trận luyện tập với Bóng: thắng thua đều không ảnh hưởng gì.")

        else:  # pvp
            chan_map = ps.resolve_channel_map(ctx.channel, bot=self.bot)
            reach = wskill.user_attack_reach(self.bot, actor)
            snap["reach"] = reach
            positions = ps._field_positions(self.bot) if chan_map else {}
            same_map = (lambda st: st and st.get("channel_key") == chan_map.map_key) if chan_map else (lambda st: False)
            targets: dict[int, dict] = {}

            def add(member: discord.Member) -> None:
                if member.id == actor.id or member.bot or member.id in targets:
                    return
                st = positions.get(member.id)
                dist = round(fp.distance_3d(state, st), 1) if state and same_map(st) else None
                targets[member.id] = {
                    "ref": f"player:{member.id}", "name": member.display_name, "hp_pct": None,
                    "distance": dist,
                    # Kênh không có bản đồ Vị Trí -> luật game coi LUÔN trong tầm.
                    "in_reach": True if chan_map is None else (dist is not None and dist <= reach),
                }

            for member in mentioned:
                add(member)
            if chan_map is not None and state:
                nearby = sorted(
                    ((fp.distance_3d(state, st), uid) for uid, st in positions.items()
                     if uid != actor.id and same_map(st)),
                    key=lambda r: r[0],
                )
                for _, uid in nearby[:MAX_PVP_MAP_TARGETS]:
                    member = ctx.guild.get_member(uid)
                    if member is not None:
                        add(member)
            snap["targets"] = list(targets.values())[:pc_ai.MAX_TARGETS_IN_PROMPT]
            snap["notes"].append(
                "Kênh này có bản đồ Vị Trí." if chan_map else
                "Kênh này KHÔNG có bản đồ Vị Trí — không cần di chuyển, mọi mục tiêu luôn trong tầm."
            )
        return snap

    # ------------------------------------------------------------------
    # Mô tả bước (hiển thị cho người chơi trước khi chạy)
    # ------------------------------------------------------------------
    @staticmethod
    def _describe_step(step: dict, names: dict[str, str]) -> str:
        def nm(ref):
            return f"**{names.get(str(ref), ref)}**" if ref else "bản thân/mục tiêu đang ngắm"
        t = step["type"]
        if t == "cast":
            return f"✨ Thi triển **{step['skill']}** → {nm(step.get('target'))}"
        if t == "attack":
            return f"⚔️ Đánh thường → {nm(step.get('target'))}"
        if t == "block":
            return "🛡️ Thế Thủ"
        if t == "evade":
            return "💨 Né Tránh"
        if t == "focus":
            return "🎯 Tụ Lực"
        if t == "target":
            return f"🎯 Ngắm {nm(step['target'])}"
        if t == "move":
            return f"🏃 Đi **{step['direction']}** {step['steps']} bước"
        if t == "move_to":
            return f"🏃 Đi tới gần {nm(step['target'])}"
        if t == "shadow_move":
            n = f" {step['steps']:g} bước" if step.get("steps") else ""
            return ("🏃 Áp sát Bóng" if step["direction"] == "tien" else "🏃 Lùi xa Bóng") + n
        if t == "gear_equip":
            slot = f" → {SLOT_LABELS.get(step.get('slot'), step.get('slot'))}" if step.get("slot") else ""
            return f"🎽 Trang bị **{step['name']}**{slot}"
        if t == "gear_unequip":
            what = "tất cả trang bị" if step["slot"] == "all" else SLOT_LABELS.get(step["slot"], step["slot"])
            return f"👕 Cởi **{what}**"
        if t == "sword_train":
            from cogs import sword_path as sw_cog
            who = {"repeat": " (tự luyện, lặp lại lần trước)", "plan": " (tự luyện theo giáo án chuẩn)", "phakhuon": " (tự luyện theo công thức Phá Khuôn)"}.get(step.get("effort"), "")
            if step.get("teacher") == "_self_":
                who = " (tự luyện)" if not who else who
            elif step.get("teacher") in sp.TEACHERS:
                who = f" (theo **{sp.TEACHERS[step['teacher']]['name']}**)"
            return f"🗡️ Luyện **{sw_cog._short_name(step['class'])}**{who}"
        if t == "command":
            meta = reg.BY_NAME.get(step["name"])
            tag = " *(cần xác nhận)*" if meta and meta.kind == "confirm" else ""
            return f"📜 `!{step['name']} {' '.join(step['args'])}`".rstrip() + tag
        return str(step)

    # ------------------------------------------------------------------
    # Thực thi — luôn qua callback của lệnh thật
    # ------------------------------------------------------------------
    async def _call(self, name: str, sctx: _StepContext, *args, **kwargs) -> None:
        """Gọi thẳng callback của lệnh gốc. Tham số kiểu `*, x` (keyword-only, discord.py dùng để
        nuốt phần còn lại của câu lệnh) PHẢI truyền bằng tên qua **kwargs."""
        cmd = self.bot.get_command(name)
        if cmd is None:
            raise RuntimeError(f"không tìm thấy lệnh gốc {name!r}")
        await cmd.callback(cmd.cog, sctx, *args, **kwargs)

    @staticmethod
    def _member_for_ref(ctx: commands.Context, ref: str | None) -> discord.Member | None:
        if not ref or not str(ref).startswith("player:"):
            return None
        try:
            return ctx.guild.get_member(int(str(ref).split(":", 1)[1]))
        except ValueError:
            return None

    async def _babel_aim(self, ctx: commands.Context, run, ref: str | None) -> bool:
        """Đổi mục tiêu ngắm sang `ref` (nếu có). False + báo lỗi nếu không ngắm được."""
        if not ref:
            return True
        if not babel_tower.set_player_target(run, ctx.author.id, ref):
            await ctx.send("❌ Không chọn được mục tiêu đó (quái đã gục hoặc không còn).")
            return False
        try:
            save_state(self.bot)
        except Exception:
            log.exception("[prompt_control] save_state sau khi đổi mục tiêu")
        return True

    async def _run_step(self, ctx: commands.Context, step: dict, mode: str, run, mentioned=()) -> bool:
        """True = bước chạy được, tiếp tục bước sau. False = dừng chuỗi."""
        sctx = _StepContext(ctx)
        t = step["type"]

        if mode == "shadow" and t in ("cast", "attack", "block", "evade", "focus", "move_to", "shadow_move"):
            return await self._shadow_step(ctx, step)

        if t in ("cast", "attack"):
            member = None
            ref = step.get("target")
            if mode == "babel" and ref and str(ref).startswith("player:"):
                # Đồng đội: CHỈ cast (skill hồi/khiên/buff) — không đổi mục tiêu ngắm quái.
                if t != "cast":
                    await ctx.send("❌ Không đánh đồng đội được.")
                    return False
                member = self._member_for_ref(ctx, ref)
                if member is None or member.id not in run.players:
                    await ctx.send("❌ Đồng đội đó không còn trong lượt leo này.")
                    return False
            elif mode == "babel":
                if not await self._babel_aim(ctx, run, ref):
                    return False
            elif mode == "pvp" and step.get("target"):
                member = self._member_for_ref(ctx, step["target"])
                if member is None:
                    await ctx.send("❌ Không tìm thấy mục tiêu đó trong server.")
                    return False
            if t == "cast":
                await self._call("kynang", sctx, step["skill"], member)
            else:
                await self._call("atk", sctx, member)
            return not sctx.failed

        if t in ("block", "evade", "focus"):
            await self._call({"block": "thu", "evade": "ne", "focus": "tap"}[t], sctx)
            return not sctx.failed

        if t == "target":
            if not await self._babel_aim(ctx, run, step["target"]):
                return False
            name = run.mobs[step["target"]]["name"]
            await ctx.send(f"🎯 Đã ngắm **{name}**.", allowed_mentions=_NO_MENTIONS)
            return True

        if t == "move":
            await self._call("move", sctx, step["direction"], step["steps"])
            return not sctx.failed

        if t == "move_to":
            return await self._move_to(ctx, step["target"], mode, run)

        if t == "gear_equip":
            return await self._gear_equip(ctx, step)
        if t == "gear_unequip":
            return await self._gear_unequip(ctx, step)
        if t == "sword_train":
            return await self._sword_train(ctx, step, mode)
        if t == "command":
            return await self._run_command(ctx, step, list(mentioned))
        return False

    async def _shadow_step(self, ctx: commands.Context, step: dict) -> bool:
        """Bước chiến đấu trong trận Bóng -> gọi đúng lệnh con `!bong ...` (cùng engine với gõ tay:
        Bóng tự đáp trả, kiểm tầm, kết thúc trận... đều do cog shadow_duel lo)."""
        sctx = _StepContext(ctx)
        t = step["type"]
        if t == "attack":
            await self._call("bong atk", sctx)
        elif t in ("block", "evade", "focus"):
            await self._call({"block": "bong thu", "evade": "bong ne", "focus": "bong tap"}[t], sctx)
        elif t == "cast":
            await self._call("bong skill", sctx, ten_ky_nang=step["skill"])
        elif t in ("move_to", "shadow_move"):
            tien = t == "move_to" or step.get("direction") == "tien"
            await self._call("bong tien" if tien else "bong lui", sctx, step.get("steps"))
        else:
            return False
        return not sctx.failed

    async def _shadow_surrender(self, ctx: commands.Context) -> bool:
        """`thua` khi đang đấu Bóng = `!bong thua` (không cần Sinh Mệnh Tuần thấp như Đấu Ma Pháp)."""
        if self.bot.get_command("bong thua") is None:
            await ctx.send("❌ Lệnh `!bong thua` không khả dụng.")
            return False
        mode = shd.shadow_mode(self.bot, ctx.author.id)
        if mode == "saint":
            tail = "🏳️ Bỏ cuộc Bóng Thánh: Thử Thánh vào thời gian chờ ngắn (nhẹ hơn thua KO); HP/Mana thật được hoàn lại."
        elif mode == "practice":
            tail = "🎯 Trận luyện tập — bỏ cuộc không mất gì; HP/Mana thật được hoàn lại."
        else:
            tail = "🏳️ Tính là thua Bóng (Tranh Danh sẽ vào thời gian chờ); HP/Mana thật được hoàn lại."
        if not await self._confirm(ctx, "⚠️ Xác nhận **bỏ cuộc** trận với Bóng?\n" + tail):
            await ctx.send("⏹️ Đã huỷ.")
            return False
        sctx = _StepContext(ctx)
        await self._call("bong thua", sctx)
        return not sctx.failed

    def _destination(self, ctx: commands.Context, mode: str, run, ref: str, cur: dict):
        """(x, y, đã_tới_nơi) của đích, đọc MỚI mỗi lần gọi; None nếu không xác định được."""
        melee = ps.FIELD_ATTACK_RANGE
        if mode == "babel":
            if str(ref).startswith("player:"):   # đi tới đồng đội (vd để hồi máu tầm gần)
                member = self._member_for_ref(ctx, ref)
                st = run.players_field.get(member.id) if member else None
                return None if st is None else (st["x"], st["y"], fp.distance_3d(cur, st) <= melee)
            mob = run.mobs.get(ref)
            if mob is None or not babel_tower.is_mob_alive(mob):
                return None
            return mob["x"], mob["y"], fp.distance_3d(cur, mob) <= melee
        if mode == "dummy":
            anchor = self._dummy_anchor(cur["x"], cur["y"])
            return None if anchor is None else (anchor[1], anchor[2], anchor[0] == 0)
        chan_map = ps.resolve_channel_map(ctx.channel, bot=self.bot)
        member = self._member_for_ref(ctx, ref)
        st = ps._field_positions(self.bot).get(member.id) if (member and chan_map) else None
        if not st or st.get("channel_key") != chan_map.map_key:
            return None
        return st["x"], st["y"], fp.distance_3d(cur, st) <= melee

    async def _move_to(self, ctx: commands.Context, ref: str, mode: str, run) -> bool:
        """Đi tới sát mục tiêu bằng vài lần `!move` thật (mỗi lần 1 trục). Dừng nếu bị chặn."""
        stop_gap = 0 if mode == "dummy" else ps.FIELD_ATTACK_RANGE
        for hop in range(MAX_MOVE_TO_HOPS):
            cur = self._actor_state(ctx, mode, run)
            dest = self._destination(ctx, mode, run, ref, cur) if cur else None
            if dest is None:
                await ctx.send("❌ Không xác định được vị trí của bạn hoặc mục tiêu ở đây.")
                return False
            dx, dy, arrived = dest
            if arrived:
                if hop == 0:
                    await ctx.send("📍 Bạn đã đứng sát mục tiêu rồi.")
                return True
            move = pc_ai.direction_toward((cur["x"], cur["y"]), (dx, dy), stop_gap)
            if move is None:
                return True
            before = (cur["x"], cur["y"])
            sctx = _StepContext(ctx)
            await self._call("move", sctx, move[0], move[1])
            if sctx.failed:
                return False
            after_state = self._actor_state(ctx, mode, run)
            if after_state and (after_state["x"], after_state["y"]) == before:
                await ctx.send("🚧 Bị chặn, không đi thêm được.")
                return False
            await asyncio.sleep(STEP_PAUSE_SECONDS)
        return True

    # ------------------------------------------------------------------
    # Ngữ cảnh mở rộng: trang bị, công thức nấu, phòng khám
    # ------------------------------------------------------------------
    def _clinic_staff(self, ctx_or_member) -> dict[str, str]:
        """{clinic_key: 'admin'|'doctor'|'nurse'} — phòng khám mà người ra lệnh làm việc.
        Dùng lại đúng ClinicCog._staff_level (cùng luật role/Admin với `!treat`). Nhận Context
        (ưu tiên) hoặc Member (chưa có Context thì không xác định được -> {})."""
        cog = self.bot.get_cog("ClinicCog")
        ctx = ctx_or_member if isinstance(ctx_or_member, commands.Context) else None
        if cog is None or ctx is None or ctx.guild is None:
            return {}
        out: dict[str, str] = {}
        for key in CLINIC_KEYS:
            try:
                level = cog._staff_level(ctx, key)
            except Exception:
                level = None
            if level:
                out[key] = level
        return out

    @staticmethod
    def _gear_name(raw_key: str | None) -> str | None:
        if not raw_key:
            return None
        try:
            _kind, item = eq._lookup_any(raw_key)
        except Exception:
            item = None
        return item["name"] if item else str(raw_key)

    @staticmethod
    def _sword_like(text: str) -> bool:
        norm = pc_ai._norm(text)
        toks = set(norm.split())
        if _SWORD_VERBS & toks and _SWORD_NOUNS & toks:
            return True
        # "tự luyện giúp tôi" / "luyện lại như lần trước": không có danh từ kiếm nhưng vẫn là luyện kiếm.
        return "tu luyen" in norm or ("luyen" in toks and ("lan truoc" in norm or "lap lai" in norm))

    # Trụ cột theo Cấp (người chơi VỐN thấy ở trang Kiếm Đạo; KHÔNG chứa SCHOOL_IDEAL*).
    _STAGE_PILLARS = {1: sp.PILLARS, 2: sp2.PILLARS_S2, 3: sp3.PILLARS_S3,
                      4: sp4.PILLARS_S4, 5: sp5.PILLARS_S5}   # Cấp 6: trụ cột THEO LƯU PHÁI -> _pillars_for_snapshot()
    _MAX_TRAIN_STAGE = 7
    # Cấp 7 (Thần) KHÔNG có trụ cột riêng: thần vẫn tự luyện như Thánh (data/sword_path_stage7.py) -> mọi chỗ cần
    # trụ cột / log / giáo án chuẩn đều quy Cấp 7 về Cấp 6.
    _PILLAR_STAGE_CAP = 6

    @classmethod
    def _pillar_stage(cls, stage: int) -> int:
        return min(int(stage or 1), cls._PILLAR_STAGE_CAP)

    @classmethod
    def _pillars_for_snapshot(cls, classes: dict[str, dict]) -> dict[int, dict]:
        """Trụ cột theo Cấp cho prompt. Cấp 1-5: 1 bộ chung. Cấp 6 (Thánh Cấp) KHÁC nhau theo lưu phái -> gộp trụ cột của
        các lưu phái đang ở Cấp 6 (key không trùng giữa 3 lưu phái), gắn [tên lưu phái] để AI không dùng nhầm; validate
        thật vẫn do swp.clean_effort(effort, 6, school_key) làm. Không đưa SCHOOL_IDEAL (hướng đi đúng ẨN)."""
        out: dict[int, dict] = {}
        for st in sorted({c["stage"] for c in classes.values() if c["stage"] in cls._STAGE_PILLARS}):
            out[st] = {k: {"name": p["name"], "hint": p["hint"]} for k, p in cls._STAGE_PILLARS[st].items()}
        schools6 = {c["school_key"] for c in classes.values() if c["stage"] >= 6 and c.get("school_key")}   # Cấp 7 dùng trụ cột Cấp 6
        if schools6:
            merged: dict[str, dict] = {}
            for sk in sorted(schools6):
                sname = (sp.SWORD_SCHOOLS.get(sk) or {}).get("name", sk)
                for k, p in (sp6.PILLARS_S6.get(sk) or {}).items():
                    merged[k] = {"name": f"{p['name']} [{sname}]", "hint": p["hint"]}
            if merged:
                out[6] = merged
        return out

    @staticmethod
    def _class_rec(rec: dict | None, ck: str) -> dict:
        return ((rec or {}).get("classes") or {}).get(ck) or {}

    @classmethod
    def _last_effort(cls, rec: dict | None, ck: str) -> dict | None:
        """Công thức buổi TỰ LUYỆN gần nhất của chính người chơi (cs["last_self_effort"], core ghi).
        Lọc lại theo Cấp + lưu phái hiện tại: sang Cấp mới thì trụ cột đổi -> công thức cũ tự mất hiệu lực.
        Không dùng cs["last_effort"] vì nó cũng chứa giáo án của thầy (có pha hướng chuẩn)."""
        cs = ((rec or {}).get("classes") or {}).get(ck) or {}
        return swp.clean_effort(cs.get("last_self_effort"), cls._pillar_stage(cs.get("stage") or 1), cs.get("school"))

    def _sword_blocked(self, ctx: commands.Context, mode: str) -> str | None:
        """Lý do KHÔNG luyện kiếm được lúc này (None = được)."""
        if mode == "babel":
            return "Đang ở trong Tháp Zenith — không luyện kiếm giữa trận được."
        if mode == "shadow":
            return "Đang đấu với Bóng — không luyện kiếm giữa trận được."
        if ctx.author.id in ps._active_set(self.bot):
            return "Đang dính combat — không luyện kiếm giữa trận được."
        return None

    def _sword_snapshot(self, actor: discord.Member) -> dict:
        """Khối luyện kiếm cho prompt: chỉ thông tin người chơi VỐN thấy ở trang Kiếm Đạo."""
        from cogs import sword_path as sw_cog   # import trễ, giống cách soul_book làm.
        bot = self.bot
        rec = swp.get_record(bot, actor.id, create=False)
        if rec is None:
            # Lần đầu chạm vào Kiếm Đạo: roll Thiên Phú + Kiểu Học (cố định) rồi lưu NGAY — y như
            # khi mở trang Kiếm Đạo — để AI biết kiểu học mà viết cảnh, và không thể "reroll" bằng restart.
            rec = swp.get_record(bot, actor.id)
            save_state(bot)
        classes: dict[str, dict] = {}
        for ck in sw_cog._CLASS_ORDER:
            summary = swp.progress_summary(bot, actor.id, ck)
            src = summary["source"] if summary else None
            src_name = None
            if src and src.get("kind") == "self":
                src_name = "Tự luyện"
            elif src and src.get("kind") == "npc" and src.get("teacher") in sp.TEACHERS:
                src_name = sp.TEACHERS[src["teacher"]]["name"]
            elif src and src.get("kind") == "player":
                src_name = "Giáo án của người đi trước"
            stage = int(summary["stage"]) if summary else 1
            cs = self._class_rec(rec, ck)
            school = cs.get("school") if stage >= 3 else None
            stage_meta = sp.get_stage(stage) or {}
            info = {"name": sw_cog._short_name(ck), "open": stage <= self._MAX_TRAIN_STAGE,
                    "stage": stage, "stage_name": stage_meta.get("name"),
                    "school": (sp.SWORD_SCHOOLS.get(school) or {}).get("name") if school else None,
                    "school_key": school,
                    "sessions": summary["sessions"] if summary else 0,
                    "source_kind": src.get("kind") if src else None, "source": src_name,
                    "has_last_effort": self._last_effort(rec, ck) is not None}
            if stage >= 7:
                # Danh hiệu thần (Kiếm Thần / Thủy Thần / Bắc Thần [+ Đệ n]) — dữ liệu người chơi VỐN thấy ở Hồn Thư.
                god_title = sp7.SCHOOL_TITLES_S7.get(school or "")
                ordinal = sp7.ordinal_name(cs.get("god_ordinal")) if school in sp7.ORDINAL_SCHOOLS else None
                info["god_title"] = " ".join(x for x in (god_title, ordinal) if x) or sp7.GOD_TITLE
            analysis = swp.analyze(bot, actor.id, ck) if summary and stage == 1 else None
            if analysis:
                info["verdict"] = analysis["verdict"]
            classes[ck] = info
        teachers = {
            k: {"name": t["name"], "classes": sw_cog._specialty_text(t), "mode": sp.TEACHING_MODES.get(t["mode"], "")}
            for k, t in sp.TEACHERS.items() if t["max_stage"] >= 1
        }
        snap = {
            "default_class": sw_cog._default_class(bot, actor.id),
            "classes": classes, "teachers": teachers,
            # Trụ cột khác nhau theo Cấp -> chỉ đưa các Cấp thực sự có trong danh sách trường phái.
            "pillars_by_stage": self._pillars_for_snapshot(classes),
        }
        if rec:
            snap["learner"] = {"style": sp.LEARNER_STYLES[rec["learner_style"]]["name"],
                               "talent": sp.TALENTS[rec["talent"]]["name"]}
        return snap

    def _extend_snapshot(self, ctx: commands.Context, snap: dict, prompt_text: str,
                         mentioned: list, cmds: dict, available: dict) -> None:
        """Thêm vào snapshot phần NGOÀI chiến đấu — chỉ khi câu người chơi có vẻ cần (tiết kiệm
        token). Có thể bổ sung thêm lệnh vào `cmds` (VD lệnh y tế cho Bác Sĩ/Y Tá)."""
        actor = ctx.author
        toks = set(pc_ai._norm(prompt_text).split())
        ref: list[str] = snap.setdefault("reference", [])

        # --- Trang bị ---
        if toks & _EQUIP_CONTEXT_WORDS:
            gear: list[dict] = []
            for kind in ("weapon", "armor", "accessory", "shield"):
                try:
                    owned = eq.get_owned_gear_by_kind(self.bot, actor.id, kind)
                except Exception:
                    log.exception("[prompt_control] không đọc được kho trang bị (%s)", kind)
                    continue
                for raw_key, entry in owned.items():
                    gear.append({"key": raw_key, "name": entry["data"]["name"],
                                 "kind": kind, "count": entry.get("count", 1)})
            equipped = eq.get_equipped(self.bot, actor.id)
            snap["equipped"] = {slot: self._gear_name(equipped.get(slot)) for slot in eq.EQUIPMENT_SLOTS}
            snap["gear"] = pc_ai.select_gear_candidates(prompt_text, gear)

        # --- Luyện kiếm (Con Đường Kiếm Sĩ) ---
        if self._sword_like(prompt_text):
            blocked = self._sword_blocked(ctx, snap.get("mode", "pvp"))
            if blocked:
                snap.setdefault("notes", []).append(f"{blocked} Nếu người chơi đòi luyện kiếm -> steps = [] và nói rõ điều này trong `reply`.")
            else:
                try:
                    snap["sword"] = self._sword_snapshot(actor)
                except Exception:
                    log.exception("[prompt_control] không dựng được snapshot luyện kiếm")

        # --- Nấu ăn / ăn uống ---
        if {"che_bien", "dung", "dut", "cong_thuc", "tui_do_an", "hunger_thirst"} & set(cmds):
            shop = rdata.COOKING_SHOP_KEY
            ref.append(f"Món TỰ NẤU: nấu = che_bien <key món> [số lần]; ăn/uống = dung {shop} <key món>; "
                       f"đút = dut {shop} <key món> <@người>.")
            for key, recipe in list(rdata.RECIPES.items())[:MAX_RECIPES_IN_PROMPT]:
                need = ", ".join(f"{material_display_name(mk)} x{n}" for mk, n in recipe["ingredients"].items())
                ref.append(f"món {key} | {recipe['name']} | cần {need}")
            ref.append("Món mua ở quán khác: cần đúng key quán + key món (xem Túi Đồ ăn/uống bên dưới).")
            self._reference_bags(actor, ref)

        # --- Kho Vật Tư (mua bằng Goll) ---
        if {"guildhall_mua", "guildhall_kho", "dung"} & set(cmds):
            ref.append("Kho Vật Tư (mua: guildhall_mua <key> [số lượng], đứng đúng Kho Lưu Trữ; món dạng `item` "
                       f"cất Túi Đồ rồi dùng bằng dung {SUPPLY_DEPOT_SHOP_KEY} <key>; món ăn/uống ở kho tự cộng Đói/Khát ngay lúc mua, "
                       "KHÔNG dùng `dung` cho chúng; Đồng Hồ Khôi Phục Tầng chỉ dùng 1 cái/lần):")
            for key, sup in GUILD_SUPPLIES.items():
                kind = "item" if sup["effect"]["type"] == "item" else "ăn/uống"
                ref.append(f"vật tư {key} | {sup['name']} | {sup['price']} Goll | {kind}")

        # --- Tháp Zenith ---
        if {"babel_enter", "babel_status", "babel_leave", "babel_restore"} & set(cmds):
            try:
                highest = babel_tower.get_highest_floor_cleared(self.bot, actor.id)
                nxt = babel_tower.next_floor_to_enter(self.bot, actor.id)
                active = babel_tower.get_active_restore_floor(self.bot, actor.id)
                line = f"Tháp Zenith: bạn đã dọn tới Tầng {highest}; `babel_enter` bỏ trống tầng sẽ vào Tầng {nxt}."
                if active is not None:
                    line += f" Đang Khôi Phục Tầng {active}."
                ref.append(line)
            except Exception:
                log.exception("[prompt_control] không đọc được tiến độ Tháp")
            ref.append("Vào Tháp phải đứng đúng kênh Chân Tháp ở Sảnh Chính; mở xong bot tạo Post riêng cho tổ đội.")

        # --- Đấu Ma Pháp ---
        if "thua" in cmds:
            if snap.get("mode") == "shadow":
                ref.append("Đang đấu với Bóng: `thua` = bỏ cuộc trận Bóng (không cần máu thấp, HP/Mana thật được hoàn).")
            else:
                ref.append("Bạn đang dính combat và máu thấp: `thua` chỉ chạy khi Sinh Mệnh Tuần dưới 5% trần.")

        # --- Bác Sĩ / Y Tá ---
        staff = self._clinic_staff(ctx)
        if staff and (toks & _MED_WORDS or {"treat", "treat_injury"} & set(cmds)):
            snap["clinics"] = dict(list(staff.items())[:10])
            snap["default_clinic"] = next(iter(staff)) if len(staff) == 1 else None
            for name in ("treat", "treat_injury", "injuries", "med_status", "clinics"):
                if name in available:
                    cmds.setdefault(name, available[name])
            can_surgery = any(v in ("admin", "doctor") for v in staff.values())
            procs = dict(_PROC_BOTH)
            if can_surgery:
                procs.update(_PROC_DOCTOR_ONLY)
                # Hoá Đá Ma Thạch là bệnh NAN Y: thủ thuật này bị core bỏ qua -> đừng cho AI chọn.
                procs.pop("giai_ma_thach_cap_cuu", None)
                ref.append("Bệnh Ma Thạch: `hut_ma_luc` là LIỆU TRÌNH nhiều buổi (cách nhau ≥30 phút), CHỈ có tác dụng "
                           "ở mức Nhẹ. Từ mức Vừa trở đi và Hoá Đá Ma Thạch là BỆNH NAN Y — phòng khám bó tay, "
                           "KHÔNG dùng thủ thuật nào, hãy báo người chơi.")
            ref.append("Mã thủ thuật treat_injury (mã = thương tổn): "
                       + "; ".join(f"{k} = {v}" for k, v in procs.items()))
            ref.append("Không tự chữa cho chính mình. `treat` tự suy mức ca theo % Sinh Mệnh Tuần; "
                       "người chơi không chọn mức.")
            for member in mentioned[:4]:
                try:
                    tier = clinic_core.get_severity_tier(
                        get_hardcore_hp(self.bot, member.id), hardcore_hp_cap(self.bot, member.id))
                except Exception:
                    continue
                surgery = " (CẦN PHẪU THUẬT)" if tier.get("requires_surgery") else ""
                ref.append(f"Bệnh nhân @{member.display_name}: mức {tier.get('label', '?')}{surgery}")

    async def _patient_injury_refs(self, snap: dict, mentioned: list) -> None:
        """Bác Sĩ/Y Tá: đưa hồ sơ thương tổn THẬT của bệnh nhân (đang bị gì, mã thủ thuật đúng)
        vào prompt, để câu kiểu 'chữa cho @Kim' AI chọn được đúng thủ thuật mà không phải đoán.
        Chỉ chạy khi snapshot đã có `clinics` (người ra lệnh là nhân viên phòng khám)."""
        if not snap.get("clinics") or not mentioned:
            return
        cog = self.bot.get_cog("InjuryClinicCog")
        if cog is None:
            return
        try:
            from core import injury_status as inj
            from data.injury_status import (
                get_treatment, injury_display_name, treatment_key_for_injury, SEVERITY_DISPLAY,
            )
        except Exception:
            log.exception("[prompt_control] không nạp được injury_status")
            return
        ref: list[str] = snap.setdefault("reference", [])
        for member in mentioned[:4]:
            name = member.display_name
            try:
                injuries, hp = await cog._settle(member)   # cùng đường với !injuries (chốt tick, xử lý chết)
            except Exception:
                log.exception("[prompt_control] không đọc được thương tổn của %s", name)
                continue
            if hp <= 0:
                ref.append(f"Bệnh nhân @{name}: ĐÃ CHẾT — không chữa được.")
                continue
            if not injuries:
                ref.append(f"Bệnh nhân @{name}: KHÔNG có thương tổn DOT (thiếu máu thì dùng treat).")
                continue
            parts = []
            for key, entry in injuries.items():
                sev = entry.get("severity", "mild")
                label = f"{injury_display_name(key)} ({SEVERITY_DISPLAY.get(sev, sev)})"
                if inj.is_incurable(key, sev):
                    parts.append(f"{label} → BỆNH NAN Y, phòng khám bó tay")
                    continue
                tkey = treatment_key_for_injury(key)
                treatment = get_treatment(tkey or "")
                if not tkey:
                    parts.append(f"{label} → không có thủ thuật")
                    continue
                only_doc = " [CHỈ Bác Sĩ]" if treatment and treatment.get("requires_doctor") else ""
                prog = (treatment or {}).get("progressive")
                prog_txt = (f", liệu trình {round(entry.get('cure_progress', 0))}/{prog['target']}"
                            if prog else "")
                parts.append(f"{label} → treat_injury thủ thuật `{tkey}`{only_doc}{prog_txt}")
            ref.append(f"Bệnh nhân @{name} đang bị: " + "; ".join(parts))

    def _reference_bags(self, actor: discord.Member, ref: list[str]) -> None:
        """Đưa Túi Đồ ăn/uống THẬT + vật tư Kho vào prompt để AI chọn đúng `shop_key`/`món` (ăn cái
        người chơi ĐANG CÓ, không bịa). Giới hạn số dòng để tiết kiệm token."""
        try:
            rows = []
            for key, count in inv.get_inventory(self.bot, actor.id).items():
                if count <= 0 or not key.startswith(inv.FOOD_KEY_PREFIX):
                    continue
                shop_key, _, item_key = key[len(inv.FOOD_KEY_PREFIX):].partition(":")
                item = shopdata.get_item(shop_key, item_key)
                if item is not None:
                    rows.append(f"túi: dung {shop_key} {item_key} | {item['name']} x{count}")
                elif shop_key == rdata.COOKING_SHOP_KEY and item_key in rdata.RECIPES:
                    rows.append(f"túi: dung {shop_key} {item_key} | {rdata.RECIPES[item_key]['name']} x{count}")
            ref.extend(rows[:MAX_BAG_LINES] or ["Túi Đồ ăn/uống của bạn đang TRỐNG."])
            supplies = []
            for key, sup in GUILD_SUPPLIES.items():
                if sup.get("effect", {}).get("type") != "item":
                    continue
                have = inv.get_item_count(self.bot, actor.id, inv.potion_item_key(key))
                if have > 0:
                    supplies.append(f"vật tư: dung {SUPPLY_DEPOT_SHOP_KEY} {key} | {sup['name']} x{have}")
            ref.extend(supplies[:MAX_BAG_LINES])
        except Exception:
            log.exception("[prompt_control] không đọc được Túi Đồ ăn/uống")

    # ------------------------------------------------------------------
    # Mặc / cởi trang bị (không có lệnh gõ tay -> gọi thẳng core/equipment.py như nút bấm)
    # ------------------------------------------------------------------
    async def _sword_train(self, ctx: commands.Context, step: dict, mode: str) -> bool:
        """Thực thi 1 buổi luyện kiếm. AI chỉ đưa ra trụ cột/thầy/lời tường thuật; ĐIỂM, tốc độ,
        cooldown, luật Cấp học đều do core/sword_path.py quyết (cùng đường với nút Kiếm Đạo)."""
        from cogs import sword_path as sw_cog
        bot, uid, ck = self.bot, ctx.author.id, step["class"]

        blocked = self._sword_blocked(ctx, mode)   # kiểm LẠI lúc chạy (chuỗi lệnh có thể đổi bối cảnh).
        if blocked:
            await ctx.send(f"❌ {blocked}")
            return False

        swp.get_record(bot, uid)                   # lần đầu: roll Thiên Phú + Kiểu Học (cố định).
        teacher = step.get("teacher")
        changed = False
        if teacher:
            res = swp.go_self_study(bot, uid, ck) if teacher == "_self_" else swp.choose_teacher(bot, uid, ck, teacher)
            if res["ok"]:
                changed = True
            elif res.get("reason") == "same_source":
                pass        # đã đúng nguồn học rồi -> không phải lỗi, chạy tiếp buổi luyện.
            else:
                await ctx.send(f"❌ {sw_cog._REASON_TEXT.get(res['reason'], res['reason'])}")
                return False

        rec0 = swp.get_record(bot, uid, create=False)
        cs0 = self._class_rec(rec0, ck)
        stage_before = int(cs0.get("stage") or 1)
        pstage_before = self._pillar_stage(stage_before)       # Cấp 7 (Thần) ghi log vào log6 như Thánh.
        log_before = dict(cs0.get("log" if pstage_before == 1 else f"log{pstage_before}") or {})
        effort = step.get("effort")
        if effort == "repeat":
            # Tự luyện = lặp lại công thức lần trước của CHÍNH người chơi. Không có thì không đoán hộ.
            effort = self._last_effort(rec0, ck)
            if effort is None:
                if changed:
                    save_state(bot)
                await ctx.send("❓ Bạn chưa có buổi tự luyện nào để lặp lại — hãy nói rõ muốn luyện phần nào.")
                return False
        elif effort in ("plan", "phakhuon"):
            # 1 buổi "đúng hướng" (MỌI Cấp): Cấp 3 = trụ cột ⭐ Gợi ý của trang Kiếm Đạo (sword_plan.next_focus); Cấp khác
            # (hoặc thiếu sword_plan) = công sức rải đúng hướng chuẩn của trường phái (sword_autotrain.standard_effort).
            # "phakhuon" = công thức lệch chuẩn nhẹ cho Cấp 4 (sword_autotrain.pha_khuon_effort).
            from cogs import sword_autotrain as sat
            st0 = self._pillar_stage(cs0.get("stage") or 1)
            cs_plan = dict(cs0, stage=st0)       # Cấp 7 -> giáo án chuẩn của Cấp 6 (cùng lưu phái)
            if effort == "phakhuon":
                new_effort = await asyncio.to_thread(sat.pha_khuon_effort, cs_plan, (rec0 or {}).get("talent"), ck)
            else:
                new_effort = None
                if sword_plan is not None:        # ⭐ Gợi ý tối ưu mọi Cấp (Cấp 3: 1 trụ cột; Cấp khác: cả vectơ).
                    raw_eff = await asyncio.to_thread(sword_plan.next_effort, cs_plan, (rec0 or {}).get("talent") or sp.DEFAULT_TALENT, ck)
                    new_effort = swp.clean_effort(raw_eff, st0, cs0.get("school")) if raw_eff else None
                if new_effort is None:
                    new_effort = sat.standard_effort(cs_plan, ck)
            if new_effort is None:
                if changed:
                    save_state(bot)
                await ctx.send("❓ Không có giáo án chuẩn cho trường phái/cấp này — hãy nói rõ muốn luyện phần nào.")
                return False
            effort = new_effort
        mastery_before = sw_cog.snapshot_mastery(bot, uid, ck)
        res = swp.try_train(bot, uid, ck, effort=effort)
        if not res["ok"]:
            if changed:
                save_state(bot)                    # đổi nguồn học đã áp dụng -> lưu dù buổi luyện không chạy.
            if res["reason"] == "cooldown":
                await ctx.send(f"⏳ Nghỉ tay một chút — còn **{res['wait']:.0f}s** nữa mới luyện tiếp.")
            else:
                await ctx.send(f"❌ {sw_cog._REASON_TEXT.get(res['reason'], res['reason'])}")
            return False

        settle = sw_cog.settle_training(bot, uid, ck, res, mastery_before)   # trừ Đói/Khát TRƯỚC khi lưu.
        name = sw_cog._short_name(ck)
        scene = discord.utils.escape_mentions(step.get("scene") or "").strip()
        try:
            frames = sw_cog.story_frames(bot, uid, ck, res, log_before, scene=scene or None, settle=settle)
        except Exception:
            log.exception("[prompt_control] không dựng được diễn biến luyện kiếm")
            frames = None

        saved = False
        try:
            if frames:
                try:
                    def _emb(f):
                        return discord.Embed(title=f["title"], description=f["description"], color=COLOR_EQUIP)
                    msg = await ctx.send(embed=_emb(frames[0]), allowed_mentions=_NO_MENTIONS)
                    save_state(bot)                # gửi khung đầu TRƯỚC, lưu ngay SAU (khỏi chờ hết các khung).
                    saved = True
                    for f in frames[1:]:
                        await asyncio.sleep(story.FRAME_DELAY_SECONDS)
                        await msg.edit(embed=_emb(f))
                    if settle.get("image"):
                        await ctx.send(embed=settle["image"], delete_after=sp.TRAIN_IMAGE_SECONDS)
                    return True
                except discord.HTTPException:
                    log.warning("[prompt_control] phát diễn biến luyện kiếm lỗi", exc_info=True)
                    if saved:
                        return True                # đã hiện một phần -> không gửi trùng bản tóm tắt.

            # Dự phòng: bản tóm tắt chữ như cũ.
            lines = []
            if scene:
                lines.append(f"🗡️ *{scene}*")
            # Cấp 7 (Thần) không có thanh XP (required = None) -> không hiện tiến độ.
            progress = "" if (res["graduated"] or res.get("required") is None) else f" ({res['progress']:.0f}/{res['required']:.0f})"
            lines.append(f"⚔️ **{name}** — luyện xong một buổi: **+{res['gained']:.1f}** điểm nhập môn{progress}.")
            analysis = res.get("analysis") or {}
            if analysis.get("verdict"):
                lines.append(analysis["verdict"])          # verdict đã có emoji riêng.
            if analysis.get("hint"):
                lines.append(f"💭 {analysis['hint']}")
            m = res.get("mastery")
            if m and m.get("leveled_up"):
                lines.append(f"🎉 Thông Thạo {name} lên **Lv.{m['level']}**!")
            if res["graduated"]:
                lines.append(f"🎓 Bạn đã tốt nghiệp **{sp.get_stage(stage_before)['name']}**!")
            if settle.get("costs_line"):
                lines.append(settle["costs_line"])
            await ctx.send("\n".join(lines)[:1900], allowed_mentions=_NO_MENTIONS)
        finally:
            if not saved:
                save_state(bot)                    # gửi tin TRƯỚC, lưu SAU (tránh trễ interaction).
        return True

    async def _gear_equip(self, ctx: commands.Context, step: dict) -> bool:
        uid = ctx.author.id
        raw_key, kind, slot = step["item"], step.get("kind"), step.get("slot")
        equipped = eq.get_equipped(self.bot, uid)
        kwargs: dict = {}

        if kind == "accessory":
            if slot not in ("accessory_1", "accessory_2"):
                slot = next((s for s in ("accessory_1", "accessory_2") if not equipped.get(s)), None)
                if slot is None:
                    await ctx.send("❓ Cả 2 ô Phụ Kiện đều đang đầy — nói rõ muốn thay ô I hay ô II.")
                    return False
            kwargs["accessory_slot"] = slot
        elif kind == "weapon":
            if slot not in ("weapon", "weapon_2"):
                if equipped.get("weapon"):
                    await ctx.send(
                        f"❓ Tay Chính đang cầm **{self._gear_name(equipped['weapon'])}** — bạn muốn "
                        "**thay Tay Chính** hay **cầm thêm ở Tay Phụ** (song vũ khí)?",
                        allowed_mentions=_NO_MENTIONS)
                    return False
                slot = None
            if slot:
                kwargs["weapon_slot"] = slot
        else:
            slot = None   # giáp/khiên: chỉ có 1 ô.

        result = eq.equip(self.bot, uid, raw_key, **kwargs)
        if not result.get("ok"):
            await ctx.send(_equip_error_text(result), allowed_mentions=_NO_MENTIONS)
            return False
        try:
            save_state(self.bot)
        except Exception:
            log.exception("[prompt_control] save_state sau khi trang bị")

        text = f"✅ Đã trang bị **{step['name']}**" + (f" vào {SLOT_LABELS.get(slot, slot)}." if slot else ".")
        if result.get("auto_unequipped_shield"):
            text += "\n⚠️ Đã tự gỡ Khiên."
        if result.get("auto_unequipped_offhand"):
            text += "\n⚠️ Đã tự gỡ vũ khí Tay Phụ."
        await ctx.send(text, allowed_mentions=_NO_MENTIONS)
        return True

    async def _gear_unequip(self, ctx: commands.Context, step: dict) -> bool:
        uid = ctx.author.id
        equipped = eq.get_equipped(self.bot, uid)
        slots = list(eq.EQUIPMENT_SLOTS) if step["slot"] == "all" else [step["slot"]]
        removed = []
        for s in slots:
            if equipped.get(s):
                eq.unequip(self.bot, uid, s)
                removed.append(f"{SLOT_LABELS.get(s, s)}: {self._gear_name(equipped[s])}")
        if not removed:
            await ctx.send("ℹ️ Không có gì để cởi.")
            return True
        try:
            save_state(self.bot)
        except Exception:
            log.exception("[prompt_control] save_state sau khi cởi đồ")
        await ctx.send("✅ Đã cởi:\n" + "\n".join(f"• {r}" for r in removed), allowed_mentions=_NO_MENTIONS)
        return True

    # ------------------------------------------------------------------
    # Bước "command": gọi hộ lệnh trong registry (ăn uống, nấu, Tháp, Hồn Thư, chữa bệnh...)
    # ------------------------------------------------------------------
    @staticmethod
    def _resolve_command_args(name: str, args: list[str], mentioned: list) -> list[str]:
        by_name = {m.display_name.casefold(): m for m in mentioned}
        out = []
        for a in args:
            key = a.lstrip("@").strip().casefold()
            out.append(by_name[key].mention if a.startswith("@") and key in by_name else a)

        # babel_enter(floor: int = 0, *, teammates): chỉ có @đồng_đội mà không có tầng -> chèn tầng 0
        # (= tầng tiếp theo); AI viết "tầng 50" -> lấy số 50.
        if name == "babel_enter" and out:
            if _MENTION_RE.search(out[0]):
                out.insert(0, "0")
            else:
                digits = re.search(r"\d+", out[0])
                out[0] = digits.group(0) if digits else "0"

        # Quán / Kho Vật Tư: AI có thể đưa TÊN thay vì key -> đổi về key thật.
        if name in ("dung", "dut") and out:
            cooking_shop = rdata.COOKING_SHOP_KEY
            norm0 = pc_ai._norm(out[0]).replace(" ", "_")
            if norm0 in (cooking_shop, "kho_vat_tu", SUPPLY_DEPOT_SHOP_KEY):
                out[0] = cooking_shop if norm0 == cooking_shop else SUPPLY_DEPOT_SHOP_KEY
            else:
                out[0] = _match_key(out[0], _shop_pairs())
            if out[0] == SUPPLY_DEPOT_SHOP_KEY and len(out) > 1:
                out[1] = _match_key(out[1], _supply_pairs())
            elif out[0] not in (cooking_shop,) and len(out) > 1:
                out[1] = _match_key(out[1], _item_pairs(out[0]))
        elif name == "guildhall_mua" and out:
            out[0] = _match_key(out[0], _supply_pairs())
        elif name == "give" and len(out) >= 2:
            out[0] = _match_key(out[0], _shop_pairs())
            out[1] = _match_key(out[1], _item_pairs(out[0]))
        elif name in ("menu",) and out:
            out[0] = _match_key(out[0], _shop_pairs())

        # Món tự nấu: cho phép AI đưa TÊN món / tên quán thay vì key.
        shop = rdata.COOKING_SHOP_KEY
        idx = None
        if name == "che_bien":
            idx = 0
        elif name in ("dung", "dut") and out:
            if pc_ai._norm(out[0]).replace(" ", "_") == shop:
                out[0] = shop
            if out[0] == shop:
                idx = 1
        if idx is not None and len(out) > idx and out[idx] not in rdata.RECIPES:
            lookup = {}
            for key, recipe in rdata.RECIPES.items():
                lookup[pc_ai._norm(key)] = key
                lookup[pc_ai._norm(recipe["name"])] = key
            out[idx] = lookup.get(pc_ai._norm(out[idx]), out[idx])
        return out

    # AI hay viết "@self"/"@me"/"tôi" để chỉ CHÍNH người đang ra lệnh, nhưng đó không phải tên
    # thành viên thật nên discord.Member không đổi được ("Member '@self' not found").
    _SELF_ALIASES = frozenset({
        "self", "me", "myself", "toi", "minh", "ban than", "ban than minh", "nguoi choi",
        "nguoi dung", "user", "author", "chinh toi", "chinh minh",
    })

    @classmethod
    def _fix_self_args(cls, cmd, args: list[str], author) -> list[str]:
        """Đối số chỉ chính người ra lệnh -> bỏ đi nếu tham số đó tuỳ chọn (lệnh tự mặc định
        về chính mình, vd `!injuries`), còn bắt buộc thì thay bằng @mention của người đó."""
        params = list(getattr(cmd, "clean_params", {}).values())
        out: list[str] = []
        for i, a in enumerate(args):
            norm = pc_ai._norm(a.lstrip("@<>").strip())
            is_self = (norm in cls._SELF_ALIASES
                       and not _MENTION_RE.search(a))
            if not is_self:
                out.append(a)
                continue
            optional = i < len(params) and params[i].default is not params[i].empty
            if optional and i == len(args) - 1:
                continue                      # tham số cuối tuỳ chọn -> để lệnh tự dùng mặc định.
            out.append(author.mention)
        return out

    async def _convert(self, ctx: commands.Context, ann, value: str):
        if isinstance(ann, str):   # `from __future__ import annotations` không giải được
            low = ann.lower()
            ann = discord.Member if "member" in low else int if low.startswith("int") else str
        types = [t for t in (typing.get_args(ann) or (ann,)) if t is not type(None)]
        target = types[0] if types else str
        if target is discord.Member:
            return await commands.MemberConverter().convert(ctx, value)
        if target is discord.User:
            return await commands.UserConverter().convert(ctx, value)
        if target is int:
            return int(value)
        if target is float:
            return float(value)
        if target is bool:
            return value.strip().casefold() in ("1", "true", "yes", "on", "co", "có", "bat", "bật")
        return value

    async def _bind_args(self, ctx: commands.Context, cmd: commands.Command, args: list[str]):
        """Ghép danh sách chuỗi vào chữ ký callback của lệnh thật (Member <- @mention, int...)."""
        try:
            sig = inspect.signature(cmd.callback, eval_str=True)
        except Exception:
            sig = inspect.signature(cmd.callback)
        params = list(sig.parameters.values())[(2 if cmd.cog else 1):]
        rest, pos, kw = list(args), [], {}
        for p in params:
            if p.kind is p.VAR_POSITIONAL:
                pos += [await self._convert(ctx, p.annotation, a) for a in rest]
                rest = []
            elif p.kind is p.KEYWORD_ONLY:
                if rest:
                    kw[p.name] = await self._convert(ctx, p.annotation, " ".join(rest))
                    rest = []
                elif p.default is p.empty:
                    raise ValueError(f"thiếu đối số `{p.name}`")
            elif rest:
                pos.append(await self._convert(ctx, p.annotation, rest.pop(0)))
            elif p.default is p.empty:
                raise ValueError(f"thiếu đối số `{p.name}`")
            else:
                pos.append(p.default)
        return pos, kw

    async def _confirm(self, ctx: commands.Context, text: str) -> bool:
        view = _ConfirmView(ctx.author.id)
        msg = await ctx.send(text, view=view, allowed_mentions=_NO_MENTIONS)
        await view.wait()
        if view.value is None:   # hết giờ -> gỡ nút
            try:
                await msg.edit(view=None)
            except discord.HTTPException:
                pass
        return view.value is True

    async def _confirm_text(self, ctx: commands.Context, meta: reg.Cmd, args: list[str]) -> str:
        text = f"⚠️ Xác nhận chạy `!{meta.name} {' '.join(args)}`?\n*{meta.desc}*"
        if meta.name == "treat" and len(args) >= 2:
            try:
                patient = await commands.MemberConverter().convert(ctx, args[-1])
                tier = clinic_core.get_severity_tier(
                    get_hardcore_hp(self.bot, patient.id), hardcore_hp_cap(self.bot, patient.id))
                text += f"\n🩺 **{patient.display_name}**: mức **{tier.get('label', '?')}**"
                if tier.get("requires_surgery"):
                    text += (f" — 🔪 {tier.get('procedure_name', 'phẫu thuật')}, tỉ lệ thành công "
                             f"**{round(tier.get('success_chance', 0) * 100)}%**")
                    if tier.get("fail_to_zero"):
                        text += " (⚠️ thất bại có thể khiến bệnh nhân rớt về 0 Sinh Mệnh Tuần)"
            except Exception:
                pass
        elif meta.name == "thua":
            text += "\n🏳️ Bạn sẽ rút khỏi Đấu Ma Pháp ngay lập tức."
        elif meta.name == "babel_leave":
            text += "\n🚪 Bạn rời tổ đội; tiến độ tầng chưa dọn xong sẽ không được giữ."
        return text

    async def _run_command(self, ctx: commands.Context, step: dict, mentioned: list) -> bool:
        name = step["name"]
        meta = reg.BY_NAME.get(name)
        cmd = self.bot.get_command(name)
        if meta is None or cmd is None or name in reg.AI_BLOCKED:
            await ctx.send("❌ Lệnh này không gọi hộ được.")
            return False

        if name == "thua" and shd.has_shadow(self.bot, ctx.author.id):
            return await self._shadow_surrender(ctx)

        args = self._resolve_command_args(name, step["args"], mentioned)
        args = self._fix_self_args(cmd, args, ctx.author)

        # Callback gọi trực tiếp KHÔNG tự chạy check của lệnh (role, khoá khi hết Sinh Mệnh Tuần...)
        # -> chạy tay TRƯỚC khi hỏi xác nhận, để không hỏi xác nhận một việc vốn bị cấm.
        try:
            allowed = await cmd.can_run(ctx)
        except commands.CommandError as e:
            await ctx.send(f"❌ Không dùng được `!{name}`: {str(e)[:200] or 'không đủ điều kiện'}",
                           allowed_mentions=_NO_MENTIONS)
            return False
        if not allowed:
            await ctx.send(f"❌ Bạn không dùng được `!{name}` ở đây/lúc này.")
            return False

        if meta.kind == "confirm" and not await self._confirm(ctx, await self._confirm_text(ctx, meta, args)):
            await ctx.send("⏹️ Đã huỷ.")
            return False

        try:
            pos, kw = await self._bind_args(ctx, cmd, args)
        except (commands.CommandError, ValueError) as e:
            await ctx.send(f"❌ Không hiểu đối số cho `!{name}`: {str(e)[:200]}", allowed_mentions=_NO_MENTIONS)
            return False

        override = None
        if name == "babel_enter" and getattr(ctx, "interaction", None) is None and ctx.guild is not None:
            mates = [ctx.guild.get_member(int(u)) for a in args for u in _MENTION_RE.findall(a)]
            mates = [m for m in mates if m is not None]
            if mates:
                override = copy.copy(ctx.message)
                override.mentions = mates
        sctx = _StepContext(ctx, override)
        owner = (cmd.cog,) if cmd.cog else ()
        await cmd.callback(*owner, sctx, *pos, **kw)
        return not sctx.failed


async def setup(bot):
    await bot.add_cog(PromptControlCog(bot))
