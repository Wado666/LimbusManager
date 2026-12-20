"""core/guild_config.py

Hệ "Cấu Hình Riêng Theo Server" (Per-Guild Config) — TRƯỚC bản này, TOÀN BỘ role ID
(Fixer Grade, Corrosion Tier/Class, L Corp Rank, Map Passport, Knight, Shop Owner,
Clinic Doctor/Nurse...) và 1 số channel ID (L Corp Breach Alert, Containment Parent,
Hardcore Death Announce) đều nằm CỨNG trong `.env` (config.py) — nghĩa là bot chỉ thật
sự "biết" đúng 1 server duy nhất; đem bot qua server khác thì TOÀN BỘ role/channel đó
đều = 0 (chưa cấu hình) cho tới khi Admin server đó tự tạo tay + sửa `.env` + restart
bot (không khả thi cho server không tự host bot).

Module này KHÔNG xoá `.env`/config.py — mọi giá trị cũ ở đó vẫn là "fallback toàn cục",
GIỮ NGUYÊN hành vi 100% cho server hiện tại của bạn (server đã cấu hình `.env` sẵn) —
chỉ THÊM 1 tầng ĐÈ LÊN TRÊN theo guild: nếu guild HIỆN TẠI đã có ID riêng (do
`/server_setup_roles` tự tạo, hoặc Admin tự gán qua `/server_role_set`) thì DÙNG ID
RIÊNG đó; nếu guild chưa có gì thì rơi về đúng giá trị `.env` như trước giờ.

===================================================================
STATE — 3 dict lưu trên `bot`, persist qua core/storage.py:
===================================================================
    bot.guild_role_overrides   : dict[guild_id, dict[category, dict[subkey_str, role_id]]]
    bot.guild_channel_overrides: dict[guild_id, dict[channel_slot, channel_id]]
    bot.duel_map_channels      : dict[guild_id, dict[map_key, list[channel_id]]]
        — POOL nhiều kênh/map_key cho Đấu Ma Pháp (`/duel_add_channel`), KHÁC hẳn 2 dict
        trên (không có khái niệm "1 role/channel duy nhất") — mirror ĐÚNG
        bot.apoc_spawn_channels (cogs/apocalypse.py).

Category "single" (1 role/channel cho cả guild, subkey cố định "_"):
    tin_do, bach_tu_te, fixer_office, color_fixer, fixer, corrupted, dead, tan_the,
    lcorp_breach_alert (role) — fallback tương ứng config.TIN_DO_ROLE_ID...

Category "multi" (nhiều role, 1 role/subkey):
    fixer_grade (1-9), knight (1-5), corrosion_tier (zayin/teth/he/waw/aleph),
    corrosion_class (safe/euclid/keter/thaumiel/apollyon),
    lcorp_rank (trainee/agent/senior_agent/manager/director/owner),
    map_passport (10 key, xem MAP_PASSPORT_KEYS), shop_owner (theo data/shops.py),
    clinic_doctor / clinic_nurse (theo data/clinics.py).

Channel slot "single": lcorp_breach_alert, lcorp_containment_parent, hardcore_death_announce.
"""
from __future__ import annotations

import discord

import config

# ---------------------------------------------------------------
# Danh sách subkey cho từng category multi — TÁCH RIÊNG khỏi config.py để module này
# không phụ thuộc .env đã điền gì, chỉ cần biết "có bao nhiêu subkey".
# ---------------------------------------------------------------
FIXER_GRADE_KEYS = [str(g) for g in range(1, 10)]
KNIGHT_KEYS = [str(i) for i in range(1, 6)]
CORROSION_TIER_KEYS = ["zayin", "teth", "he", "waw", "aleph"]
CORROSION_CLASS_KEYS = ["safe", "euclid", "keter", "thaumiel", "apollyon"]
LCORP_RANK_KEYS = ["trainee", "agent", "senior_agent", "manager", "director", "owner"]
MAP_PASSPORT_KEYS = list(getattr(config, "MAP_PASSPORT_ROLE_KEYS", []))


def _shop_keys() -> list[str]:
    try:
        from data.shops import SHOP_KEYS
        return list(SHOP_KEYS)
    except Exception:
        return []


def _clinic_keys() -> list[str]:
    try:
        from data.clinics import CLINIC_KEYS
        return list(CLINIC_KEYS)
    except Exception:
        return []


# ---------------------------------------------------------------
# Fallback .env — category/slot -> tên attribute trong config.py.
# ---------------------------------------------------------------
SINGLE_ROLE_FALLBACK: dict[str, str] = {
    "tin_do": "TIN_DO_ROLE_ID",
    "bach_tu_te": "BACH_TU_TE_ROLE_ID",
    "fixer_office": "FIXER_OFFICE_ROLE_ID",
    "color_fixer": "COLOR_FIXER_ROLE_ID",
    "fixer": "FIXER_ROLE_ID",
    "corrupted": "CORRUPTED_ROLE_ID",
    "dead": "DEAD_ROLE_ID",
    "tan_the": "TAN_THE_ROLE_ID",
    "lcorp_breach_alert": "LCORP_BREACH_ALERT_ROLE_ID",
}

MULTI_ROLE_FALLBACK: dict[str, tuple[str, type]] = {
    # category -> (tên dict trong config.py, kiểu ép subkey khi tra dict đó)
    "fixer_grade": ("FIXER_GRADE_ROLE_IDS", int),
    "knight": ("KNIGHT_ROLE_IDS", int),
    "corrosion_tier": ("CORROSION_TIER_ROLE_IDS", str),
    "corrosion_class": ("CORROSION_CONTAINMENT_ROLE_IDS", str),
    "lcorp_rank": ("LCORP_RANK_ROLE_IDS", str),
    "map_passport": ("MAP_PASSPORT_ROLE_IDS", str),
    "shop_owner": ("SHOP_OWNER_ROLE_IDS", str),
    "clinic_doctor": ("CLINIC_DOCTOR_ROLE_IDS", str),
    "clinic_nurse": ("CLINIC_NURSE_ROLE_IDS", str),
}

SINGLE_CHANNEL_FALLBACK: dict[str, str] = {
    "lcorp_breach_alert": "LCORP_BREACH_ALERT_CHANNEL_ID",
    "lcorp_containment_parent": "LCORP_CONTAINMENT_PARENT_CHANNEL_ID",
    "hardcore_death_announce": "HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID",
}


# =================================================================
# STATE THÔ — tự khởi tạo an toàn nếu core/storage.py chưa kịp gán (VD test lẻ module).
# =================================================================
def _role_overrides(bot) -> dict:
    if not hasattr(bot, "guild_role_overrides"):
        bot.guild_role_overrides = {}
    return bot.guild_role_overrides


def _channel_overrides(bot) -> dict:
    if not hasattr(bot, "guild_channel_overrides"):
        bot.guild_channel_overrides = {}
    return bot.guild_channel_overrides


def _duel_channels(bot) -> dict:
    if not hasattr(bot, "duel_map_channels"):
        bot.duel_map_channels = {}
    return bot.duel_map_channels


# =================================================================
# ROLE — đọc/ghi override + resolver có fallback .env
# =================================================================
def get_role_override(bot, guild_id: int, category: str, subkey: str = "_") -> int:
    return _role_overrides(bot).get(guild_id, {}).get(category, {}).get(str(subkey), 0)


def set_role_override(bot, guild_id: int, category: str, role_id: int, subkey: str = "_") -> None:
    overrides = _role_overrides(bot)
    overrides.setdefault(guild_id, {}).setdefault(category, {})[str(subkey)] = role_id


def clear_role_override(bot, guild_id: int, category: str, subkey: str = "_") -> bool:
    """Xoá 1 override — trả True nếu có gì để xoá (guild sẽ rơi về .env fallback ngay
    lần đọc kế tiếp), False nếu chưa từng có override."""
    cat = _role_overrides(bot).get(guild_id, {}).get(category)
    if not cat or str(subkey) not in cat:
        return False
    del cat[str(subkey)]
    return True


# ---------------------------------------------------------------
# 🔌 CÔNG TẮC THEO SERVER — dùng dict guild_role_overrides (đã được core/storage.py lưu
# sẵn) với giá trị đánh dấu ROLE_DISABLED = -1, KHÔNG cần sửa storage.py.
#   - Category thật (VD "dead"): -1 = server này TẮT category đó (get_role_id trả 0, kể cả
#     khi .env toàn cục có sẵn; create_missing_roles() cũng bỏ qua vì coi như "đã có override").
#   - Category giả "_flags" (không nằm trong ROLE_CATALOG): cờ bật/tắt tính năng, VD
#     "dead_lock" = -1 nghĩa là server này KHÔNG khoá lệnh người chơi cạn Sinh Mệnh Tuần.
# ---------------------------------------------------------------
ROLE_DISABLED = -1
FLAG_CATEGORY = "_flags"
FLAG_DEAD_LOCK = "dead_lock"


def is_role_disabled(bot, guild_id: int, category: str, subkey: str = "_") -> bool:
    return get_role_override(bot, guild_id, category, subkey) == ROLE_DISABLED


def disable_role_category(bot, guild_id: int, category: str, subkey: str = "_") -> None:
    set_role_override(bot, guild_id, category, ROLE_DISABLED, subkey)


def enable_role_category(bot, guild_id: int, category: str, subkey: str = "_") -> bool:
    """Bỏ đánh dấu tắt (guild rơi về .env fallback / chờ /server_setup_roles tạo). True nếu
    trước đó đang tắt."""
    if not is_role_disabled(bot, guild_id, category, subkey):
        return False
    return clear_role_override(bot, guild_id, category, subkey)


def is_death_lock_disabled(bot, guild_id: int) -> bool:
    """True nếu server này đã tắt việc KHOÁ LỆNH người cạn Sinh Mệnh Tuần (`!dead_lock off`)."""
    return is_role_disabled(bot, guild_id, FLAG_CATEGORY, FLAG_DEAD_LOCK)


def set_death_lock_enabled(bot, guild_id: int, enabled: bool) -> None:
    if enabled:
        enable_role_category(bot, guild_id, FLAG_CATEGORY, FLAG_DEAD_LOCK)
    else:
        disable_role_category(bot, guild_id, FLAG_CATEGORY, FLAG_DEAD_LOCK)


def _fallback_role_id(category: str, subkey: str) -> int:
    if category in SINGLE_ROLE_FALLBACK:
        return int(getattr(config, SINGLE_ROLE_FALLBACK[category], 0) or 0)
    if category in MULTI_ROLE_FALLBACK:
        attr_name, caster = MULTI_ROLE_FALLBACK[category]
        table = getattr(config, attr_name, {}) or {}
        try:
            return int(table.get(caster(subkey), 0) or 0)
        except (TypeError, ValueError):
            return 0
    return 0


def get_role_id(bot, guild_id: int, category: str, subkey: str = "_") -> int:
    """NGUỒN DUY NHẤT nên dùng ở mọi Cog/core module để tra 1 role ID — ưu tiên override
    RIÊNG của `guild_id` (do `/server_setup_roles`/`/server_role_set` gán), rơi về đúng
    giá trị `.env` (config.py) nếu guild chưa có override nào — 100% tương thích ngược
    cho server đã cấu hình `.env` từ trước, không cần đổi gì nếu không muốn."""
    override = get_role_override(bot, guild_id, category, subkey)
    if override == ROLE_DISABLED:
        return 0  # server này đã TẮT category/subkey này (kể cả fallback .env).
    if override:
        return override
    return _fallback_role_id(category, subkey)


def get_role_id_map(bot, guild_id: int, category: str, subkeys: list[str]) -> dict[str, int]:
    """Tiện ích: trả nguyên 1 dict {subkey: role_id} cho 1 category multi — dùng để thay
    THẲNG cho `config.FIXER_GRADE_ROLE_IDS`/`config.CORROSION_TIER_ROLE_IDS`... tại các
    điểm gọi vốn đang lặp qua CẢ dict, chỉ cần thêm đúng 1 tham số `guild_id`."""
    return {k: get_role_id(bot, guild_id, category, k) for k in subkeys}


# =================================================================
# CHANNEL (single) — cùng kiểu override + fallback như role.
# =================================================================
def get_channel_override(bot, guild_id: int, slot: str) -> int:
    return _channel_overrides(bot).get(guild_id, {}).get(slot, 0)


def set_channel_override(bot, guild_id: int, slot: str, channel_id: int) -> None:
    _channel_overrides(bot).setdefault(guild_id, {})[slot] = channel_id


def get_channel_id(bot, guild_id: int, slot: str) -> int:
    override = get_channel_override(bot, guild_id, slot)
    if override:
        return override
    attr_name = SINGLE_CHANNEL_FALLBACK.get(slot)
    if not attr_name:
        return 0
    return int(getattr(config, attr_name, 0) or 0)


# =================================================================
# 🗺️ Đấu Ma Pháp — POOL nhiều kênh/map_key (KHÁC single channel ở trên), mirror
# ĐÚNG cogs/apocalypse.py::apoc_add_channel(). Cho phép Admin add NHIỀU kênh cùng lúc
# thay vì chỉ 1 kênh/map_key như config.FIELD_CHANNEL_IDS cũ.
# =================================================================
def get_duel_channel_pool(bot, guild_id: int, map_key: str) -> list[int]:
    return list(_duel_channels(bot).get(guild_id, {}).get(map_key, []))


def add_duel_channel(bot, guild_id: int, map_key: str, channel_id: int) -> bool:
    """True nếu vừa thêm mới, False nếu kênh đã có sẵn trong pool của map_key đó."""
    pool = _duel_channels(bot).setdefault(guild_id, {}).setdefault(map_key, [])
    if channel_id in pool:
        return False
    pool.append(channel_id)
    return True


def remove_duel_channel(bot, guild_id: int, map_key: str, channel_id: int) -> bool:
    pool = _duel_channels(bot).get(guild_id, {}).get(map_key, [])
    if channel_id not in pool:
        return False
    pool.remove(channel_id)
    return True


def resolve_map_key_for_channel(bot, guild_id: int, channel_id: int) -> str | None:
    """Map_key ứng với 1 channel_id — tra POOL riêng của guild TRƯỚC (add qua
    `/duel_add_channel`), rồi mới rơi về `config.FIELD_CHANNEL_IDS` (1 kênh cố định/map,
    kiểu .env cũ) làm fallback cuối — None nếu kênh không thuộc map nào cả."""
    guild_pools = _duel_channels(bot).get(guild_id, {})
    for map_key, pool in guild_pools.items():
        if channel_id in pool:
            return map_key
    for map_key, cid in (getattr(config, "FIELD_CHANNEL_IDS", {}) or {}).items():
        if cid and cid == channel_id:
            return map_key
    return None


# =================================================================
# 📖 CATALOG — mô tả từng category để build UI (/server_setup_roles, /server_role_status,
# cogs/guide.py) VÀ để tự tạo role Discord thật (tên gợi ý + màu) khi guild CHƯA có gì.
# =================================================================
class RoleCategory:
    __slots__ = ("key", "label", "multi", "keys_fn", "name_fn", "colour", "mentionable", "hoist")

    def __init__(self, key: str, label: str, multi: bool, keys_fn, name_fn,
                 colour: discord.Colour | None = None, mentionable: bool = True, hoist: bool = False):
        self.key = key
        self.label = label
        self.multi = multi
        self.keys_fn = keys_fn          # () -> list[str] (subkeys thật, gọi ĐỘNG lúc cần)
        self.name_fn = name_fn          # (subkey) -> tên role Discord gợi ý khi tự tạo
        self.colour = colour or discord.Colour.default()
        self.mentionable = mentionable
        self.hoist = hoist

    def keys(self) -> list[str]:
        return self.keys_fn()


def _single(_: str = "_") -> list[str]:
    return ["_"]


ROLE_CATALOG: list[RoleCategory] = [
    RoleCategory("tin_do", "🙏 Tín Đồ", False, _single, lambda k: "🙏 Tín Đồ",
                 discord.Colour.light_grey()),
    RoleCategory("bach_tu_te", "⚜️ Bạch Tư Tế", False, _single, lambda k: "⚜️ Bạch Tư Tế",
                 discord.Colour.gold()),
    RoleCategory("fixer_office", "🏢 Fixer Office", False, _single, lambda k: "🏢 Fixer Office",
                 discord.Colour.blurple()),
    RoleCategory("color_fixer", "🎨 Color Fixer", False, _single, lambda k: "🎨 Color Fixer",
                 discord.Colour.teal(), hoist=True),
    RoleCategory("fixer", "🛠️ Fixer", False, _single, lambda k: "🛠️ Fixer",
                 discord.Colour.blue()),
    RoleCategory("corrupted", "☣️ Ăn Mòn", False, _single, lambda k: "☣️ Ăn Mòn",
                 discord.Colour.dark_red(), hoist=True),
    RoleCategory("dead", "💀 Đã Chết", False, _single, lambda k: "💀 Đã Chết",
                 discord.Colour.darker_grey(), hoist=True),
    RoleCategory("tan_the", "🌋 Tận Thế", False, _single, lambda k: "🌋 Tận Thế",
                 discord.Colour.dark_orange()),
    RoleCategory("lcorp_breach_alert", "🚨 L Corp Breach Alert", False, _single,
                 lambda k: "🚨 L Corp Breach Alert", discord.Colour.red(), mentionable=True),
    RoleCategory("fixer_grade", "🎖️ Fixer Grade", True, lambda: FIXER_GRADE_KEYS,
                 lambda k: f"🎖️ Fixer Grade {k}", discord.Colour.blue(), hoist=True),
    RoleCategory("knight", "⚔️ Hiệp Sĩ", True, lambda: KNIGHT_KEYS,
                 lambda k: f"⚔️ Hiệp Sĩ {k}", discord.Colour.dark_teal()),
    RoleCategory("corrosion_tier", "☣️ Cấp Ăn Mòn", True, lambda: CORROSION_TIER_KEYS,
                 lambda k: f"☣️ Cấp Ăn Mòn — {k.title()}", discord.Colour.dark_purple(), hoist=True),
    RoleCategory("corrosion_class", "🏷️ Nhãn Quản Thúc", True, lambda: CORROSION_CLASS_KEYS,
                 lambda k: f"🏷️ Nhãn {k.title()}", discord.Colour.dark_magenta()),
    RoleCategory("lcorp_rank", "🏢 Cấp Bậc L Corp", True, lambda: LCORP_RANK_KEYS,
                 lambda k: f"🏢 L Corp — {k.replace('_', ' ').title()}", discord.Colour.dark_grey(), hoist=True),
    RoleCategory("map_passport", "🛂 Giấy Thông Hành", True, lambda: MAP_PASSPORT_KEYS,
                 lambda k: f"🛂 {k.replace('_', ' ').title()}", discord.Colour.green()),
    RoleCategory("shop_owner", "🍺 Chủ Quán", True, _shop_keys,
                 lambda k: f"🍺 Chủ Quán — {k.replace('_', ' ').title()}", discord.Colour.orange()),
    RoleCategory("clinic_doctor", "⚕️ Bác Sĩ", True, _clinic_keys,
                 lambda k: f"⚕️ Bác Sĩ — {k.replace('_', ' ').title()}", discord.Colour.blue()),
    RoleCategory("clinic_nurse", "🩹 Y Tá", True, _clinic_keys,
                 lambda k: f"🩹 Y Tá — {k.replace('_', ' ').title()}", discord.Colour.light_grey()),
]

ROLE_CATALOG_BY_KEY: dict[str, RoleCategory] = {c.key: c for c in ROLE_CATALOG}


async def create_missing_roles(bot, guild: discord.Guild, only_categories: list[str] | None = None,
                                only_if_unconfigured: bool = True) -> list[tuple[str, str, discord.Role]]:
    """Tự tạo role Discord THẬT cho MỌI subkey đang "trống" (chưa có override RIÊNG của
    guild này, VÀ — nếu `only_if_unconfigured=True` — `.env` toàn cục CŨNG chưa cấu hình
    gì) — dùng cho `/server_setup_roles`. Guild ĐÃ cấu hình sẵn qua `.env` (server chính
    của bạn) sẽ KHÔNG bị tạo trùng role nếu giữ `only_if_unconfigured=True` (mặc định) —
    chỉ những server MỚI (chưa từng có role nào ở cả 2 tầng) mới được tự tạo bộ role
    RIÊNG của chính họ, đúng yêu cầu "server chưa có thì tự tạo".

    Trả về list (category_key, subkey, role) VỪA TẠO — nơi gọi (cogs/server_setup.py) tự
    build embed báo cáo. KHÔNG tự `save_state()` — nơi gọi tự lo sau khi tạo xong hết."""
    created: list[tuple[str, str, discord.Role]] = []
    categories = [ROLE_CATALOG_BY_KEY[k] for k in only_categories] if only_categories else ROLE_CATALOG

    for cat in categories:
        for subkey in cat.keys():
            current = get_role_id(bot, guild.id, cat.key, subkey)
            already_has_override = bool(get_role_override(bot, guild.id, cat.key, subkey))
            if already_has_override:
                continue
            if only_if_unconfigured and current:
                continue  # .env toàn cục đã có sẵn -> giữ nguyên, không tạo trùng.

            role_name = cat.name_fn(subkey)
            # Tránh tạo trùng nếu server ĐÃ có sẵn 1 role cùng tên (VD chạy lệnh 2 lần,
            # hoặc Admin đã tự tay tạo trước) — gán luôn role trùng tên thay vì tạo mới.
            existing = discord.utils.get(guild.roles, name=role_name)
            if existing is not None:
                set_role_override(bot, guild.id, cat.key, existing.id, subkey)
                created.append((cat.key, subkey, existing))
                continue

            try:
                role = await guild.create_role(
                    name=role_name, colour=cat.colour, hoist=cat.hoist,
                    mentionable=cat.mentionable,
                    reason="Tự động tạo role riêng cho server qua /server_setup_roles",
                )
            except discord.Forbidden:
                continue  # bot thiếu quyền Manage Roles — bỏ qua, để Admin tự xử lý.
            except discord.HTTPException:
                continue  # lỗi mạng/rate-limit hiếm gặp — bỏ qua subkey này, không crash cả lệnh.

            set_role_override(bot, guild.id, cat.key, role.id, subkey)
            created.append((cat.key, subkey, role))

    return created


def status_lines(bot, guild_id: int) -> list[str]:
    """1 dòng/category cho `/server_role_status` — hiện SỐ subkey đã có role (override
    RIÊNG hoặc fallback `.env`) trên tổng số subkey của category đó."""
    lines = []
    for cat in ROLE_CATALOG:
        if not cat.multi and is_role_disabled(bot, guild_id, cat.key):
            lines.append(f"⛔ **{cat.label}** — đã TẮT cho server này")
            continue
        keys = cat.keys()
        configured = sum(1 for k in keys if get_role_id(bot, guild_id, cat.key, k))
        icon = "✅" if configured == len(keys) else ("⚠️" if configured else "❌")
        lines.append(f"{icon} **{cat.label}** — {configured}/{len(keys)} đã có role")
    return lines