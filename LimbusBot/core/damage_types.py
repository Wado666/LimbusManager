"""core/damage_types.py

Hệ "Loại Sát Thương" (Damage Type) — Slash / Pierce / Blunt — ĐÚNG thuật ngữ CHÍNH
THỨC của Limbus Company / Library of Ruina (khác Coin Type ở core/coin_types.py, vốn
là hệ tự chế theo board Trello). Mỗi NGUỒN sát thương (đòn Đánh Thường, TỪNG Skill
riêng, EGO/Tuyệt Kỹ) mang ĐÚNG 1 nhãn Slash/Pierce/Blunt theo dữ liệu thật của Identity
đó — không phải 1 nhãn chung cố định cho cả Identity. Nhãn này dùng để tra ĐÚNG dòng
kháng cự tương ứng trong `Identity.resists` (VD "Slash: 1.1x\\nPierce: 0.8x\\nBlunt:
1.3x") khi tính sát thương cuối cùng, THAY vì lấy trung bình cộng cả 3 dòng như
`get_resist_multiplier()` (core/models.py) đang làm — xem get_resist_multiplier_for_type()
ở cuối file này.

⚠️ Module này CHỈ LÀ LOGIC THUẦN (không import discord), theo đúng quy ước "pure
Python" của core/coin_types.py, core/corrosion_tiers.py — dùng được từ CẢ 2 engine
(core/battle.py PvP lẫn core/dungeon_battle.py Dungeon/Apoc) mà không gây import vòng.

Emoji dùng ĐÚNG 3 custom emoji người dùng cung cấp (server wado666) — KHÔNG dùng emoji
Unicode tự chọn thay thế, để khớp hình ảnh mũi kiếm/rìu thật trong bảng Trello gốc.
"""

DAMAGE_SLASH = "slash"
DAMAGE_PIERCE = "pierce"
DAMAGE_BLUNT = "blunt"

ALL_DAMAGE_TYPES = [DAMAGE_SLASH, DAMAGE_PIERCE, DAMAGE_BLUNT]

DAMAGE_DISPLAY_NAMES: dict[str, str] = {
    DAMAGE_SLASH: "Slash",
    DAMAGE_PIERCE: "Pierce",
    DAMAGE_BLUNT: "Blunt",
}

# Custom emoji do người dùng cung cấp trực tiếp (server wado666) — GIỮ NGUYÊN ID, không
# đổi sang Unicode. Nếu bot rời server chứa emoji này hoặc emoji bị xoá, Discord sẽ hiện
# text thô "<:slash:...>" thay vì icon — không crash, chỉ mất hình.
DAMAGE_EMOJI: dict[str, str] = {
    DAMAGE_PIERCE: "<:pierce:1535924106866851910>",
    DAMAGE_SLASH: "<:slash:1535923989749305404>",
    DAMAGE_BLUNT: "<:blunt:1535923888989405194>",
}

# "random" — CHỈ dùng riêng cho case đặc biệt "the index nursefather - rien" (xem
# data/damage_kit.py): mỗi Coin của Skill được game gốc gán NGẪU NHIÊN 1 trong 3 loại vũ
# khí (hatchet=Blunt, stiletto=Pierce, bastard sword=Slash, rapier=Pierce, hammer=Blunt),
# KHÔNG cố định theo Skill như mọi Identity khác — xác nhận qua limbuscompany.wiki.gg:
# "This Identity is the first to have all three damage types in their Base Attack
# Skills." Hệ "1 Skill = 1 damage_type" của bot không mô phỏng đúng được cơ chế per-Coin
# này, nên roll_random_damage_type() dưới đây được gọi riêng cho id_key này thay vì tra
# bảng cố định.
DAMAGE_RANDOM = "random"


def normalize_damage_type(damage_type: str | None) -> str:
    """Chuẩn hoá 1 damage_type bất kỳ về đúng 1 trong ALL_DAMAGE_TYPES — None hoặc giá
    trị lạ (chưa khai báo/gõ sai) đều rơi về Slash (mặc định trung tính, khớp quy ước
    Skill.__init__ coin_type="normal" của core/coin_types.py), KHÔNG bao giờ raise lỗi.
    "random" được giữ nguyên (không ép về Slash) vì đây là giá trị hợp lệ có xử lý riêng
    ở roll_random_damage_type() — chỉ gọi hàm này khi cần 1 type CỐ ĐỊNH để tra kháng."""
    if damage_type == DAMAGE_RANDOM:
        return DAMAGE_RANDOM
    if damage_type in ALL_DAMAGE_TYPES:
        return damage_type
    return DAMAGE_SLASH


def roll_random_damage_type() -> str:
    """Roll ngẫu nhiên 1 trong 3 Slash/Pierce/Blunt — dùng CHỈ khi Skill.damage_type ==
    DAMAGE_RANDOM (hiện tại chỉ có "the index nursefather - rien"), gọi mỗi lần Skill đó
    được dùng (không cache lại, đúng tinh thần "mỗi Coin 1 vũ khí ngẫu nhiên" của game
    gốc dù bot chỉ mô phỏng ở mức 1 type/lần dùng Skill thay vì per-Coin)."""
    import random
    return random.choice(ALL_DAMAGE_TYPES)


def damage_badge(damage_type: str | None) -> str:
    """Chuỗi hiển thị ngắn gọn kèm custom emoji, VD '<:slash:...> Slash' — dùng trong
    /help, /guide_dungeon, hoặc log kết quả đòn đánh. "random" hiển thị badge riêng
    (không tra DAMAGE_EMOJI vì không có emoji cố định cho case này)."""
    dt = normalize_damage_type(damage_type)
    if dt == DAMAGE_RANDOM:
        return "🎲 Ngẫu Nhiên (Slash/Pierce/Blunt)"
    return f"{DAMAGE_EMOJI[dt]} {DAMAGE_DISPLAY_NAMES[dt]}"


# ---------------------------------------------------------------
# Tra kháng cự ĐÚNG theo damage_type — thay cho get_resist_multiplier() (core/models.py)
# vốn lấy trung bình cộng cả 3 dòng Slash/Pierce/Blunt do trước đây Skill chưa có field
# damage_type riêng (xem ASSUMPTION ghi tại get_resist_multiplier()).
# ---------------------------------------------------------------
import re

_RESIST_LINE_RE = re.compile(
    r"(Slash|Pierce|Blunt)\s*:\s*(\d+(?:\.\d+)?)\s*x", re.IGNORECASE
)


def get_resist_multiplier_for_type(identity, damage_type: str | None) -> float:
    """Hệ số Kháng Sát Thương CỦA ĐÚNG `damage_type` (Slash/Pierce/Blunt), tra thẳng
    dòng tương ứng trong `identity.resists` (VD "Slash: 1.1x\\nPierce: 0.8x\\nBlunt:
    1.3x") — theo ĐÚNG tiêu chí đã thống nhất: mỗi 0.1 hệ số = +/-10% sát thương NHẬN
    VÀO (1.0 = trung tính). Nếu damage_type == "random" (chỉ Rien), tự roll 1 type CỐ
    ĐỊNH cho lần tra này qua roll_random_damage_type() rồi tra như bình thường — KHÔNG
    lấy trung bình 3 dòng như get_resist_multiplier() cũ.

    Trả về 1.0 (trung tính) nếu không tìm thấy dòng tương ứng hoặc identity.resists
    trống/format lạ — an toàn cho Identity nào lỡ chưa có đủ 3 dòng resists."""
    dt = normalize_damage_type(damage_type)
    if dt == DAMAGE_RANDOM:
        dt = roll_random_damage_type()

    for name, value in _RESIST_LINE_RE.findall(identity.resists or ""):
        if name.lower() == dt:
            return float(value)
    return 1.0


def get_resist_multiplier_for_action(target_identity, attacker_id_key: str | None,
                                      action: dict | None, ranged: bool = False) -> float:
    """Tiện ích gộp: suy ra damage_type THẬT của `action` (get_damage_type_for_action())
    rồi tra thẳng hệ số Kháng của `target_identity` cho ĐÚNG loại đó
    (get_resist_multiplier_for_type()) — 1 lệnh gọi duy nhất cho nơi tính sát thương
    (core/battle.py, core/dungeon_battle.py), tránh phải tự chắp 2 hàm lại mỗi chỗ gọi
    (dễ quên truyền `ranged` hoặc lệch logic tra Skill/EGO/Attack giữa các điểm gọi).
    Cùng 1 `action` sẽ LUÔN tra ra cùng 1 damage_type ở đây và ở damage_badge_for_action()
    — 2 hàm dùng chung get_damage_type_for_action(), không thể lệch nhau."""
    dt = get_damage_type_for_action(attacker_id_key, action, ranged=ranged)
    return get_resist_multiplier_for_type(target_identity, dt)


# ---------------------------------------------------------------
# Badge cho 1 HÀNH ĐỘNG cụ thể (attack/skill/ego) — dùng ở log chiến đấu
# (core/battle.py, core/dungeon_battle.py) để chèn thẳng emoji Slash/Pierce/Blunt vào
# dòng "X dùng Y trúng đích, gây Z sát thương" mà KHÔNG cần plumbing damage_type qua
# từng action dict — tra lại trực tiếp theo id_key + tên Skill/EGO ngay tại lúc build
# log, dùng chung data/damage_kit.py::get_damage_type()/get_atk_damage_type() (nguồn
# damage_type "thật" duy nhất, khớp với apply_damage_kit() đã gán lên Identity/Skill).
#
# Import data.damage_kit TRỄ (bên trong hàm) để tránh IMPORT VÒNG: data/damage_kit.py
# import CÁC HẰNG SỐ (DAMAGE_SLASH...) từ chính core/damage_types.py ở top-level, nên
# module này không thể import ngược data.damage_kit ở top-level — giống lý do
# core/corrosion_tiers.py import trễ core.fixer (xem docstring file đó).
# ---------------------------------------------------------------
def get_damage_type_for_action(id_key: str | None, action: dict | None, ranged: bool = False) -> str:
    """Loại Sát Thương (Slash/Pierce/Blunt) THẬT của 1 `action` (dict có "type" ==
    "attack"/"skill"/"ego"/"focus"/"clash"...) do Identity/Quái mang `id_key` vừa thực
    hiện. Skill/EGO tra theo tên (`action["skill_name"]`/`action["ego_name"]`) qua
    get_damage_type(); mọi action khác (attack thường, Đòn Tụ Lực, Clash cơ bản...) coi
    như dùng ĐÚNG vũ khí của đòn Đánh Thường (atk_damage_type) — khớp quy ước "Đánh
    Thường dùng chung vũ khí Skill 1" ghi ở data/damage_kit.py.

    Đây là NGUỒN DUY NHẤT xác định damage_type của 1 action — dùng để cả (1) chọn emoji
    hiển thị (damage_badge_for_action() bên dưới) LẪN (2) tra hệ số kháng cự thật
    (get_resist_multiplier_for_type()) khi tính sát thương — 2 nơi PHẢI tra RA CÙNG 1
    kết quả cho cùng 1 action, nên gộp chung về đúng 1 hàm thay vì để mỗi nơi tự suy ra
    logic riêng (dễ lệch nhau nếu sau này sửa 1 chỗ quên chỗ kia).

    Trả về DAMAGE_SLASH (mặc định an toàn) nếu `id_key` là None (VD hành động không
    gắn với Identity nào, hoặc dữ liệu cũ) hoặc `action` rỗng."""
    if id_key is None or not action:
        return DAMAGE_SLASH
    from data.damage_kit import get_damage_type, get_atk_damage_type  # import trễ, xem ghi chú trên

    action_type = action.get("type")
    if action_type == "skill":
        return get_damage_type(id_key, action.get("skill_name", ""), ranged=ranged)
    if action_type == "ego":
        return get_damage_type(id_key, action.get("ego_name", ""), ranged=ranged)
    return get_atk_damage_type(id_key)


def damage_badge_for_action(id_key: str | None, action: dict | None, ranged: bool = False) -> str:
    """Badge emoji+tên (VD '<:slash:...> Slash') cho ĐÚNG loại sát thương của 1 `action`
    — xem get_damage_type_for_action() để biết cách tra. Trả về "" (rỗng, không phải
    lỗi) nếu `id_key` là None (VD hành động không gắn với Identity nào, hoặc dữ liệu
    cũ) — nơi gọi chỉ cần nối thẳng vào chuỗi log mà không cần kiểm tra None riêng."""
    if id_key is None or not action:
        return ""
    dt = get_damage_type_for_action(id_key, action, ranged=ranged)
    return damage_badge(dt)


# ---------------------------------------------------------------
# VŨ KHÍ THEO TỪNG XU (Rien kiểu mới): mỗi xu bốc 1 vũ khí theo trọng số; vũ khí khớp
# Attack Type của skill được cộng sát thương, lệch thì bị trừ (VD skill 1: +40% / -20%).
# Thuần logic, nơi gọi (battle.py / dungeon_battle.py) tự cấp trọng số từ data/skill_effects.py.
# ---------------------------------------------------------------
def roll_coin_weapon(weights: dict[str, float], rng=None) -> str:
    """Bốc 1 loại sát thương theo trọng số {"slash": 2, "pierce": 1, ...}. Trọng số <= 0 bị bỏ;
    rỗng -> Slash."""
    import random as _random
    rng = rng or _random
    items = [(normalize_damage_type(k), float(v)) for k, v in (weights or {}).items() if float(v) > 0]
    items = [(k, v) for k, v in items if k != DAMAGE_RANDOM]
    if not items:
        return DAMAGE_SLASH
    pick = rng.random() * sum(v for _, v in items)
    for k, v in items:
        pick -= v
        if pick < 0:
            return k
    return items[-1][0]


def roll_coin_weapon_karmic(attack_type: str | None, karmic: int = 0, base_chance: float = 0.75,
                            karmic_divisor: float = 2.0, rng=None) -> str:
    """Rien (The Index Nursefather) trên wiki.gg: (75 - Karmic Consequence / 2)% xu ra vũ khí ĐÚNG loại
    Attack Type của skill; còn lại ra loại khác (GIẢ ĐỊNH: chia đều 2 loại còn lại, wiki không ghi rõ)."""
    import random as _random
    rng = rng or _random
    at = normalize_damage_type(attack_type)
    p = max(0.0, min(1.0, base_chance - (max(0, karmic) / karmic_divisor) / 100.0))
    if rng.random() < p:
        return at
    return rng.choice([t for t in ALL_DAMAGE_TYPES if t != at])


def weapon_match_bonus(coin_weapon: str | None, attack_type: str | None,
                       match: float = 0.15, mismatch: float = 0.0) -> float:
    """Cộng `match` nếu vũ khí của xu trùng Attack Type của skill, ngược lại `mismatch`. Mặc định theo wiki.gg
    (Rien: +15% skill 1/2, +25% skill 3, KHÔNG có phạt khi lệch)."""
    return match if normalize_damage_type(coin_weapon) == normalize_damage_type(attack_type) else mismatch