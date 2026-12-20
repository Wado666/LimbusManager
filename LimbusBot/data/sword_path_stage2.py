"""data/sword_path_stage2.py — CẤP 2 "KIẾM THUẬT TRUNG CẤP" (Hình Thái Thành Thục)

PURE PYTHON (không import discord/config). Hằng số XP của Cấp 2 nằm ở data/sword_path.py
(STAGE2_*), file này chứa phần còn lại: trụ cột, hướng đi trường phái, Ma Pháp Kiếm Kỹ (MPKK),
thể chất bẩm sinh, thầy Cấp 2 và các hàm thuần để core gọi.

===================================================================
QUY LUẬT CỦA CẤP 2 (rút ra từ nguyên mẫu, KHÔNG thêm nhân vật)
===================================================================
1. Trung Cấp là mốc "xuất sư": đủ tư cách xin vào đội kỵ sĩ / đi làm mạo hiểm giả
   (STAGE_QUALIFICATIONS — chỉ là cờ data cho các hệ thống khác đọc).
2. Cấp độ tính THEO TỪNG TRƯỜNG PHÁI (record["classes"][class_key]["stage"]): một người có
   thể Trung Cấp ở Trường Kiếm nhưng vẫn Sơ Cấp ở Rapier.
3. Ma Pháp Kiếm Kỹ (MPKK) = bọc ma lực quanh cơ thể, cường hoá tốc độ + sức mạnh.
   - Thức tỉnh là BẢN NĂNG VÔ THỨC, không có nút bấm: một thanh ẩn "Bản Năng Ma Lực"
     (instinct) tích dần qua những buổi luyện lâu dài, tới vùng chín muồi thì mỗi buổi có xác
     suất bừng tỉnh.
   - Thức tỉnh MPKK là điều kiện BẮT BUỘC để qua Cấp 2 -> Cấp 3. Luyện đủ XP mà chưa thức
     tỉnh = kẹt ở "đỉnh Trung Cấp" (vẫn luyện tiếp để tích bản năng + Thông Thạo).
4. LƯỢNG MANA KHÔNG GIÚP THỨC TỈNH (MANA_POOL_AFFECTS_AWAKENING = False). Mana chỉ quyết định
   bạn DUY TRÌ MPKK được bao lâu sau khi thức tỉnh.
5. Thể chất bẩm sinh BÀI XÍCH (MANA_TRAITS["bai_xich"]) khoá vĩnh viễn việc thức tỉnh dù mana
   khổng lồ -> dừng ở Trung Cấp mãi mãi. Hiếm, roll 1 lần như Thiên Phú, ẨN với người chơi
   cho tới khi có dấu hiệu rõ ràng (BLOCK_REVEAL_SESSIONS).
6. Thiên tài đi nhanh: Thiên Phú cao tăng cả tốc độ XP (đã có sẵn qua training_multiplier)
   lẫn tốc độ tích bản năng (instinct_talent_factor, tăng chậm hơn Thiên Phú một chút).

===================================================================
DỮ LIỆU LƯU THÊM (storage.py đã vá tương ứng)
===================================================================
record[người chơi]: "mana_trait": "thong_thuong" | "bai_xich"   (roll 1 lần, cố định)
record["classes"][class_key] thêm:
    "log2"        : {pillar_cấp_2: công sức}  — TÁCH khỏi "log" (Cấp 1) vì trụ cột khác nhau
    "instinct"    : float 0..INSTINCT_MAX     — thanh ẩn Bản Năng Ma Lực
    "signs_seen"  : list[int]                 — các mốc INSTINCT_SIGNS đã hiện (mỗi mốc 1 lần)
    "awakened"    : bool                      — đã thức tỉnh MPKK cho trường phái này
    "block_revealed": bool                    — đã tiết lộ thể chất bài xích
Khi lên Cấp 2: stage=2, xp=0 (xp tính theo từng cấp), log giữ nguyên, log2 bắt đầu rỗng.

===================================================================
CÁCH core/sword_path.py DÙNG (tóm tắt luồng 1 buổi Cấp 2)
===================================================================
    gain   = STAGE2_BASE_XP_PER_SESSION x training_multiplier   (như Cấp 1, dùng PILLARS_S2/SCHOOL_IDEAL_S2)
    inst   = instinct_gain(class_rec, talent_key, mode, effort_shares, mana_trait, teacher)
    rec["instinct"] = min(INSTINCT_MAX, rec["instinct"] + inst)
    signs  = new_signs(rec["instinct"], rec["signs_seen"])      -> thêm vào frame story
    if not rec["awakened"] and roll_awakening(rec["instinct"], mana_trait, rng): rec["awakened"] = True
    if can_advance_to_stage3(rec): ...   # hiện Cấp 3 chưa implemented -> chỉ đặt cờ "sẵn sàng"
"""
from __future__ import annotations

import random

from data import sword_path as sp

STAGE = 2

# ===================================================================
# 🏅 ĐẶC QUYỀN XÃ HỘI CỦA TRUNG CẤP (cờ data — hệ Kỵ Sĩ / Hội Mạo Hiểm Giả tự đọc)
# ===================================================================
STAGE_QUALIFICATIONS: dict[int, tuple[str, ...]] = {
    2: ("royal_knight_applicant", "adventurer_self_employed"),
}

# ===================================================================
# 🧱 4 TRỤ CỘT CẤP 2
# ===================================================================
PILLARS_S2: dict[str, dict] = {
    "lien_hoan": {"name": "Kỹ Thuật Liên Hoàn", "hint": "nối đòn, biến chiêu giữa chừng"},
    "doc_the":   {"name": "Đọc Thế Địch",       "hint": "quan sát, đoán ý, phản ứng kịp lúc"},
    "chien_dau": {"name": "Giao Đấu Thực Địa",  "hint": "đánh thật, chịu đòn thật, sống sót"},
    "vo_niem":   {"name": "Vô Niệm",            "hint": "chém mà không cần nghĩ"},
}
PILLAR_KEYS_S2: list[str] = list(PILLARS_S2.keys())

# Hướng đi đúng của từng trường phái ở Cấp 2 (tổng = 1, ẨN với người chơi).
SCHOOL_IDEAL_S2: dict[str, dict[str, float]] = {
    "longsword":  {"lien_hoan": 0.30, "doc_the": 0.25, "chien_dau": 0.25, "vo_niem": 0.20},
    "greatsword": {"lien_hoan": 0.20, "doc_the": 0.20, "chien_dau": 0.40, "vo_niem": 0.20},
    "katana":     {"lien_hoan": 0.20, "doc_the": 0.30, "chien_dau": 0.20, "vo_niem": 0.30},
    "rapier":     {"lien_hoan": 0.35, "doc_the": 0.35, "chien_dau": 0.15, "vo_niem": 0.15},
    "dagger":     {"lien_hoan": 0.30, "doc_the": 0.30, "chien_dau": 0.25, "vo_niem": 0.15},
}

# ===================================================================
# 🌀 MA PHÁP KIẾM KỸ — THANH BẢN NĂNG (ẩn)
# ===================================================================
MANA_POOL_AFFECTS_AWAKENING = False   # luật #4: mana khổng lồ KHÔNG giúp thức tỉnh

INSTINCT_MAX = 100.0
INSTINCT_BASE_PER_SESSION = 0.35      # ~285 buổi để đầy nếu mọi hệ số = 1
AWAKEN_ZONE_START = 60.0              # dưới mức này: không thể thức tỉnh
AWAKEN_ZONE_END = 100.0               # chạm mức này: chắc chắn thức tỉnh ở buổi kế
INSTINCT_TALENT_EXPONENT = 0.7        # factor = mult ** 0.7 (Quái Kiệt 3.0 -> ~2.16x, Vô Tài 0.6 -> ~0.70x)

# Bản năng là thứ vô thức: nghĩ nhiều thì cản, va chạm sống chết thì kích.
INSTINCT_MODE_MULT: dict[str, float] = {
    "self": 1.00,
    "he_thong": 0.85,
    "ban_nang": 1.25,
    "thuc_chien": 1.20,
}
# Trọng số từng trụ cột lên bản năng (trung bình đều = 0.6 -> chia 0.6 để chuẩn hoá về ~1).
INSTINCT_PILLAR_WEIGHT: dict[str, float] = {
    "vo_niem": 1.0, "chien_dau": 0.7, "doc_the": 0.4, "lien_hoan": 0.3,
}
INSTINCT_TEACHER_AWAKENED_MULT = 1.25  # thầy đã thức tỉnh MPKK: học trò thấy tận mắt cách ma lực chảy

# Dấu hiệu mơ hồ (mỗi mốc hiện 1 lần, KHÔNG hiện số): (mốc, câu).
INSTINCT_SIGNS: list[tuple[int, str]] = [
    (25, "Có lúc kiếm bỗng nhẹ hẳn đi, rồi cảm giác ấy tan mất trước khi bạn kịp nắm lấy."),
    (50, "Một luồng ấm chạy dọc sống lưng khi bạn chém — bạn không chắc mình vừa làm gì."),
    (75, "Ma lực trong người khẽ xao động mỗi lần vung kiếm, như thể nó đang chờ một cú hích."),
]

# ===================================================================
# 🧬 THỂ CHẤT MA LỰC BẨM SINH (roll 1 lần)
# ===================================================================
MANA_TRAITS: dict[str, dict] = {
    "thong_thuong": {"name": "Bình Thường", "weight": 95, "blocks_awakening": False,
                     "description": "Ma lực chảy tự nhiên trong cơ thể."},
    "bai_xich":     {"name": "Thể Chất Bài Xích Kiếm Kỹ", "weight": 5, "blocks_awakening": True,
                     "description": "Cơ thể bẩm sinh không cho ma lực bao bọc thân mình — dù ma lực dồi dào đến đâu."},
}
MANA_TRAIT_KEYS: list[str] = list(MANA_TRAITS.keys())
DEFAULT_MANA_TRAIT = "thong_thuong"
# Số buổi Cấp 2 đã luyện (instinct vẫn ~0 do bị chặn) để lộ ra rằng bạn bị chặn.
BLOCK_REVEAL_SESSIONS = 60

# ===================================================================
# ⚡ HIỆU ỨNG MPKK SAU KHI THỨC TỈNH (core quyết định cách áp vào đòn đánh / thứ tự lượt)
# ===================================================================
MPKK_DAMAGE_MULT = 1.30          # nhân phần sát thương gốc của đòn kiếm
MPKK_SPEED_MULT = 1.30           # nhân tốc độ (né/ưu tiên lượt, tuỳ core)
MPKK_MANA_DRAIN_PCT = 0.02       # % TRẦN mana tiêu hao mỗi lượt duy trì -> mana lớn duy trì lâu hơn
MPKK_MIN_MANA_TO_ACTIVATE_PCT = 0.10


def mpkk_turns_sustainable(mana_now: float, mana_cap: float) -> int:
    """Số lượt duy trì MPKK với lượng mana hiện có (0 nếu dưới ngưỡng kích hoạt)."""
    if mana_cap <= 0 or mana_now < mana_cap * MPKK_MIN_MANA_TO_ACTIVATE_PCT:
        return 0
    return int(mana_now // (mana_cap * MPKK_MANA_DRAIN_PCT))


# ===================================================================
# 🧑‍🏫 THẦY CẤP 2 (cùng schema data/sword_path.py::TEACHERS, max_stage = 2)
#   awakened: thầy đã thức tỉnh MPKK -> nhân INSTINCT_TEACHER_AWAKENED_MULT lên bản năng học trò
#   bias dùng khoá trụ cột CẤP 2.
# ===================================================================
STAGE2_TEACHERS: dict[str, dict] = {
    "kiem_su_chien_truong": {
        "min_level": 20, "npc_key": None, "min_affinity": 0, "tuition": 2500,
        "name": "Kiếm Sư Chiến Trường", "role": "su_pho",
        "classes": frozenset({"longsword", "greatsword", "katana"}),
        "depth": 0.85, "mode": "thuc_chien", "adaptive": False, "bias": ("chien_dau", 0.10),
        "max_stage": 2, "awakened": False,
        "description": "Lăn lộn qua bao trận thật; dạy bằng giao đấu, hơi thiên về đánh nhau.",
    },
    "ky_si_giao_quan": {
        "min_level": 20, "npc_key": None, "min_affinity": 0, "tuition": 3000,
        "name": "Kỵ Sĩ Giáo Quan", "role": "su_pho",
        "classes": frozenset({"longsword", "rapier"}),
        "depth": 0.85, "mode": "he_thong", "adaptive": True, "bias": ("lien_hoan", 0.05),
        "max_stage": 2, "awakened": False,
        "description": "Giáo quan đội kỵ sĩ: bài bản, biết uốn nắn theo học trò, chưa chạm tới MPKK.",
    },
    "kiem_khach_da_tinh": {
        "min_level": 30, "npc_key": None, "min_affinity": 0, "tuition": 4500,
        "name": "Kiếm Khách Đã Thức Tỉnh", "role": "su_pho",
        "classes": frozenset({"longsword", "katana", "greatsword", "rapier", "dagger"}),
        "depth": 0.80, "mode": "ban_nang", "adaptive": False, "bias": ("vo_niem", 0.10),
        "max_stage": 2, "awakened": True,
        "description": "Đã dùng được MPKK nhưng không giải thích nổi — học trò trực giác thì bừng sáng, lý trí thì mù tịt.",
    },
    "tho_san_lao_luyen": {
        "min_level": 20, "npc_key": None, "min_affinity": 0, "tuition": 2000,
        "name": "Thợ Săn Lão Luyện", "role": "su_pho",
        "classes": frozenset({"rapier", "dagger"}),
        "depth": 0.75, "mode": "thuc_chien", "adaptive": False, "bias": ("doc_the", 0.10),
        "max_stage": 2, "awakened": False,
        "description": "Sống nhờ đọc dấu vết và bắt sơ hở; đoản kiếm và kiếm nhẹ là sở trường.",
    },
}
STAGE2_TEACHER_KEYS: list[str] = list(STAGE2_TEACHERS.keys())


# ===================================================================
# 🧮 HÀM THUẦN
# ===================================================================
def roll_mana_trait(rng=random) -> str:
    keys = MANA_TRAIT_KEYS
    return rng.choices(keys, weights=[MANA_TRAITS[k]["weight"] for k in keys], k=1)[0]


def is_blocked(mana_trait: str | None) -> bool:
    return bool(MANA_TRAITS.get(mana_trait or DEFAULT_MANA_TRAIT, {}).get("blocks_awakening"))


def instinct_talent_factor(talent_key: str | None) -> float:
    mult = sp.TALENTS.get(talent_key or sp.DEFAULT_TALENT, sp.TALENTS[sp.DEFAULT_TALENT])["mult"]
    return mult ** INSTINCT_TALENT_EXPONENT


def pillar_instinct_factor(effort_shares: dict[str, float] | None) -> float:
    """effort_shares: {pillar_cấp_2: tỉ lệ công sức buổi này} (tự chuẩn hoá). Rỗng -> 1.0."""
    total = sum(v for v in (effort_shares or {}).values() if v and v > 0)
    if total <= 0:
        return 1.0
    return sum(INSTINCT_PILLAR_WEIGHT.get(k, 0.0) * v for k, v in effort_shares.items() if v and v > 0) / total / 0.6


def instinct_gain(*, talent_key, mode, effort_shares=None, mana_trait=None, teacher=None,
                  self_train=False, adapt_mult: float = 1.0) -> float:
    """Bản năng cộng thêm sau 1 buổi Cấp 2. Bị chặn -> 0. adapt_mult: ADAPT_MULT nếu đang thích nghi."""
    if is_blocked(mana_trait):
        return 0.0
    g = INSTINCT_BASE_PER_SESSION * instinct_talent_factor(talent_key)
    g *= INSTINCT_MODE_MULT.get("self" if self_train else mode, 1.0)
    g *= pillar_instinct_factor(effort_shares)
    if teacher and teacher.get("awakened"):
        g *= INSTINCT_TEACHER_AWAKENED_MULT
    return g * adapt_mult


def awakening_chance(instinct: float) -> float:
    span = AWAKEN_ZONE_END - AWAKEN_ZONE_START
    return max(0.0, min(1.0, (instinct - AWAKEN_ZONE_START) / span))


def roll_awakening(instinct: float, mana_trait: str | None = None, rng=random) -> bool:
    if is_blocked(mana_trait):
        return False
    return rng.random() < awakening_chance(instinct)


def new_signs(instinct: float, seen: list[int] | None) -> list[tuple[int, str]]:
    """Các dấu hiệu MỚI vừa vượt mốc (chưa có trong `seen`); caller tự append mốc vào seen."""
    seen_set = set(seen or ())
    return [(m, t) for m, t in INSTINCT_SIGNS if instinct >= m and m not in seen_set]


def block_should_reveal(sessions_in_stage2: int, mana_trait: str | None, already_revealed: bool) -> bool:
    return (is_blocked(mana_trait) and not already_revealed and sessions_in_stage2 >= BLOCK_REVEAL_SESSIONS)


def stage2_xp_full(rec: dict) -> bool:
    return float(rec.get("xp", 0.0)) >= sp.STAGE2_XP_REQUIRED


def can_advance_to_stage3(rec: dict) -> bool:
    """Đủ XP Cấp 2 VÀ đã thức tỉnh MPKK. (Cấp 3 chưa implemented -> core chỉ nên đặt cờ sẵn sàng.)"""
    return rec.get("stage") == 2 and stage2_xp_full(rec) and bool(rec.get("awakened"))


def is_stuck_at_peak(rec: dict) -> bool:
    """Đủ XP nhưng chưa thức tỉnh = 'đỉnh Trung Cấp' (kẹt cho tới khi thức tỉnh, hoặc mãi mãi nếu bị chặn)."""
    return rec.get("stage") == 2 and stage2_xp_full(rec) and not rec.get("awakened")
