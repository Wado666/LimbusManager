"""data/magic_path.py — CON ĐƯỜNG MA THUẬT · CẤP 1 "MA THUẬT SƠ CẤP" (Hình Thái Nhập Môn)
                                         + CẤP 2 "MA THUẬT TRUNG CẤP" (Hình Thái Bộc Lộ Uy Lực)

⚠️ CHỈ LÀ DATA (KHÔNG import discord, KHÔNG import config). Logic ở core/magic_path.py.
Song song với data/sword_path.py (Con Đường Kiếm Sĩ) — cùng khung "giáo án sinh ra từ công sức":
trụ cột -> hướng đi ẨN -> giáo án/thầy/tự luyện -> Thiên Phú x độ khớp -> tốc độ.
Hằng số dùng chung (TALENTS mult, MODE_FIT, DIRECTION_FLOOR, DEPTH_*, ADAPT_*, nguồn học...) lấy THẲNG
từ data/sword_path.py để hai con đường cân bằng cùng một thước.

===================================================================
QUY LUẬT CỦA MA THUẬT SƠ CẤP (rút từ nguyên mẫu, KHÔNG thêm nhân vật)
===================================================================
L1. Ma thuật sơ cấp là BƯỚC ĐI CƠ BẢN của mọi pháp sư. Còn nhiều hình thái phía sau (Cấp 3+ chưa làm);
    Cấp 1 "viên mãn" (s1_complete) là điều kiện để bước sang Cấp 2 (xem khối CẤP 2 bên dưới).
L2. CỘT MỐC ĐẦU TIÊN: khi một học trò TỰ thi triển thành công phép sơ cấp đầu tiên, người thầy tự tay làm
    tặng một cây gậy phép để đánh dấu cột mốc. Cây gậy là BIỂU TƯỢNG, không phải điều kiện: không có gậy
    vẫn luyện và niệm được bình thường.
      - Thiên tài TỰ BIẾT dùng ma thuật từ trước khi có thầy (roll lúc tạo hồ sơ, chỉ Thiên Phú cao mới có thể):
        thầy "quên béng" nghi lễ ở cột mốc. Mãi tới khi đã học với thầy đủ lâu mới có lễ BÙ ĐẮP — vẫn là
        cây gậy nhỏ đính đá, chỉ muộn hơn.
      - Tự luyện một mình mà chưa có thầy: cột mốc vẫn ghi nhận, nghi lễ chờ tới buổi đầu tiên có thầy chứng kiến.
L3. THỰC CHIẾN: sơ cấp cực kỳ hữu dụng. Người biết LINH HOẠT tung phép sơ cấp (hoặc trung cấp về sau) theo
    tình huống ăn đứt kẻ đứng im một chỗ niệm chú dài để tung một đòn mạnh. -> trụ cột "Ứng Biến Linh Hoạt"
    + hàm thưởng đa dạng flexibility_bonus() cho core chiến đấu.
L4. HỖ TRỢ cũng đáng giá: Giải Độc sơ cấp đủ vô hiệu hoá hầu hết độc THƯỜNG; Trị Liệu sơ cấp đủ chữa vết cắt
    và thương tích nhẹ ngoài da (không chữa được thương nặng).
L5. Không có LƯU PHÁI riêng. "Trường phái" ở đây là LỚP VŨ KHÍ PHÉP (data/weapons.py, school == "magic":
    staff / wand / grimoire) — y như kiếm đạo dùng lớp vũ khí kiếm. Cấp tính THEO TỪNG LỚP; còn các PHÉP
    (Hoả/Thuỷ/Phong/Thổ + Trị Liệu + Giải Độc) thuộc về CHÍNH người pháp sư, dùng chung mọi lớp.

===================================================================
QUY LUẬT CỦA MA THUẬT TRUNG CẤP — CẤP 2 (rút từ nguyên mẫu; nhân vật chỉ MINH HOẠ quy luật, KHÔNG thêm vào data)
===================================================================
M1. Uy lực bắt đầu bộc lộ rõ nét; pháp sư đạt mốc này đủ độ chín để tự tin đứng vững trong trận chiến THÔNG THƯỜNG.
M2. Với TRẺ EM, thi triển được phép trung cấp là điều cực kỳ phi thường: người thân tin chắc đó là THẦN ĐỒNG
    (is_child_prodigy -> sự kiện + danh hiệu tuỳ chọn). Người lớn đạt mốc này chỉ là cột mốc trưởng thành bình thường.
M3. Phép trung cấp mạnh tới mức lần đầu niệm có thể QUÁ TAY (VD phép Thủy thổi bay cả một mảng tường) — chỉ là CẢNH
    (OVERSHOOT_CHANCE), không phá đồ thật, không trừ gì của người chơi.
M4. Phép tấn công trung cấp có thể vượt xa mặt bằng nhờ ba thứ cộng lại: VÔ NIỆM + LƯỢNG MA LỰC LỚN + HIỂU BIẾT NGUYÊN LÝ
    (kiến thức khoa học áp vào phép). Đủ cả ba, một phép trung cấp bình thường có thể sánh ma thuật cao hơn nhiều bậc
    (overcharge_dmg_base; trần theo từng phép, Nham Đạn Pháo cao nhất vì đạn đá nén đặc tận dụng nguyên lý vật lý tốt nhất).
M5. HỖ TRỢ: Trị Liệu Trung Cấp chữa được thương NẶNG (gãy xương: nối lại xương, xoa dịu đau) mà KHÔNG cần Bác Sĩ — trừ thương
    tổn hút/ăn mòn ma lực và các thương tổn cực khó chữa (heal2_can_cure). Giải Độc Trung Cấp xử lý được tới độc MẠNH.
M6. Phép hỗ trợ GIỮ NGUYÊN skill_key Cấp 1 (không sinh Skill mới), chỉ NÂNG KHẢ NĂNG; phép tấn công thuộc hệ nguyên tố thì
    có entry Skill MỚI đồng bộ với ELEMENT_DISPLAY_NAMES (S2_PERSONAL_SKILLS).

DỮ LIỆU LƯU THÊM CHO CẤP 2 (core/magic_path.py, storage.py cần vá tương ứng):
bot.player_magic_path[uid] += {
    "spells2": {spell2_key: lĩnh ngộ 0..100},           # CHUNG mọi lớp, như "spells"
    "prodigy": {"at", "age", "spell"} | None,            # ghi lần Thần Đồng (M2)
}
classes[class_key] += {"s2_xp","s2_sessions","s2_log","s2_complete","s2_flagged","s2_last_focus"}  # "stage" nhảy 1 -> 2 khi bắt đầu luyện Cấp 2

===================================================================
DỮ LIỆU LƯU (core/magic_path.py, storage.py đã vá)
===================================================================
bot.player_magic_path[uid] = {
    "talent", "learner_style", "self_taught": bool,
    "spells": {spell_key: lĩnh ngộ 0..100},            # CHUNG mọi lớp
    "first_cast": {"spell","at","with_teacher","class"} | None,
    "staff_gift": {"state": "given", "how": "ritual"|"makeup", "class","at","item"} | None,
    "mana_bonus": float,                                # Mana tối đa cộng thêm nhờ luyện cạn-hồi
    "teacher_sessions": int,                            # tổng buổi học DƯỚI thầy (tính lễ bù đắp)
    "last_class_key": str,
    "classes": {class_key: {"stage","xp","sessions","log","source","written","last_self_effort",
                            "last_focus","last_trained_at","autotrain","s1_complete","s1_flagged"}},
}
"""
from __future__ import annotations

import random

from data import sword_path as sp   # TALENTS, MODE_FIT, LEARNER_STYLES, DIRECTION_FLOOR... dùng chung thước đo

# ===================================================================
# 🔮 TRƯỜNG PHÁI = LỚP VŨ KHÍ PHÉP (school == "magic" ở data/weapons.py::WEAPON_CLASSES)
# ===================================================================
MAGIC_PATH_CLASSES: frozenset[str] = frozenset({"staff", "wand", "grimoire"})

# ===================================================================
# 🪜 CÁC CẤP ĐỘ (khung mở rộng — Cấp 1, 2 có dữ liệu; Cấp 3+ chưa làm)
# ===================================================================
MAGIC_PATH_STAGE_COUNT = 7
STAGE1_XP_REQUIRED = 1200.0           # ngang Kiếm Thuật Sơ Cấp
STAGE2_XP_REQUIRED = 3000.0           # Cấp 2 (chi tiết hằng số Cấp 2 ở khối "CẤP 2" phía dưới)
STAGE1_BASE_XP_PER_SESSION = 20.0     # ~60 buổi nếu mọi hệ số = 1
STAGE1_SPELL_EXP_PER_SESSION = 12     # EXP Thông Thạo Skill phép (bot.player_skill_proficiency) cộng kèm mỗi buổi
TRAIN_COOLDOWN_SECONDS = 8            # = 8 giây thật giữa hai buổi (cùng nhịp kiếm đạo)

MAGIC_PATH_STAGES: list[dict] = [
    {
        "stage": 1, "key": "so_cap", "name": "Ma Thuật Sơ Cấp", "form_name": "Hình Thái Nhập Môn",
        "implemented": True, "xp_required": STAGE1_XP_REQUIRED,
        "description": (
            "Bước đi cơ bản của mọi pháp sư: cảm nhận ma lực, niệm thần chú, hình dung hiện tượng rồi phóng ra "
            "những phép Hoả, Thuỷ, Phong, Thổ đơn giản — cùng Trị Liệu và Giải Độc sơ cấp. Nghe thì cơ bản, nhưng "
            "ngoài thực chiến, kẻ biết linh hoạt đổi phép theo tình huống ăn đứt kẻ đứng im niệm chú dài."
        ),
    },
    {
        "stage": 2, "key": "trung_cap", "name": "Ma Thuật Trung Cấp", "form_name": "Hình Thái Bộc Lộ Uy Lực",
        "implemented": True, "xp_required": STAGE2_XP_REQUIRED,
        "description": (
            "Uy lực của ma thuật bắt đầu bộc lộ rõ nét: Hoả Pháo, Thủy Pháo, Phong Nhận, Nham Đạn Pháo, cùng Trị Liệu "
            "và Giải Độc Trung Cấp. Đủ độ chín để đứng vững trong trận chiến thông thường — kẻ vô niệm, ma lực dày và "
            "hiểu nguyên lý có thể biến một phép trung cấp thành đòn đáng sợ. Với trẻ nhỏ, niệm được phép này là chuyện phi thường."
        ),
    },
    *[
        {"stage": n, "key": None, "name": None, "form_name": None,
         "implemented": False, "xp_required": None, "description": None}
        for n in range(3, MAGIC_PATH_STAGE_COUNT + 1)
    ],
]


def get_stage(stage: int) -> dict | None:
    for s in MAGIC_PATH_STAGES:
        if s["stage"] == stage:
            return s
    return None


# ===================================================================
# 🧱 4 TRỤ CỘT CẤP 1
# ===================================================================
PILLARS: dict[str, dict] = {
    "cam_nhan":  {"name": "Cảm Nhận Ma Lực",    "hint": "cảm thấy dòng ma lực, dẫn nó chảy ra đầu ngón tay, tiêu cạn rồi hồi phục"},
    "xuong_chu": {"name": "Ngâm Xướng Thần Chú", "hint": "thuộc lòng câu chú, đọc đúng nhịp, đúng âm"},
    "hinh_dung": {"name": "Hình Dung Hiện Tượng", "hint": "thấy rõ ngọn lửa, dòng nước, cơn gió trong đầu trước khi phóng"},
    "ung_bien":  {"name": "Ứng Biến Linh Hoạt",   "hint": "đổi phép giữa chừng, vừa di chuyển vừa niệm ngắn thay vì đứng im"},
}
PILLAR_KEYS: list[str] = list(PILLARS.keys())

# Cấp 2 dùng CHUNG 4 trụ cột + SCHOOL_IDEAL (hệ thống luyện y hệt Cấp 1); chỉ khác chữ gợi ý hiển thị.
PILLAR_HINTS_S2: dict[str, str] = {
    "cam_nhan":  "mở rộng bể ma lực, dẫn dòng lớn đi mà không vỡ — cạn kiệt rồi hồi phục ở quy mô lớn hơn",
    "xuong_chu": "rút ngắn câu chú từng chút một, tới khi không cần niệm vẫn thành phép (vô niệm)",
    "hinh_dung": "dựng hiện tượng bằng hiểu biết nguyên lý: áp lực nước, độ rắn của đá, cấu trúc xương và vết thương",
    "ung_bien":  "chọn phép đủ mạnh mà vẫn kịp đổi giữa trận — trung cấp mà đứng im thì cũng chỉ là bia sống",
}

# HƯỚNG ĐI ĐÚNG của từng lớp vũ khí phép (tổng = 1). ẨN với người chơi.
SCHOOL_IDEAL: dict[str, dict[str, float]] = {
    "staff":    {"cam_nhan": 0.30, "xuong_chu": 0.25, "hinh_dung": 0.25, "ung_bien": 0.20},
    "wand":     {"cam_nhan": 0.20, "xuong_chu": 0.20, "hinh_dung": 0.25, "ung_bien": 0.35},
    "grimoire": {"cam_nhan": 0.20, "xuong_chu": 0.40, "hinh_dung": 0.25, "ung_bien": 0.15},
}

# ===================================================================
# 🌟 THIÊN PHÚ MA THUẬT (roll riêng — kiếm tài không có nghĩa ma thuật tài) — cùng mult/weight với kiếm
# ===================================================================
TALENTS: dict[str, dict] = {
    "vo_tai":      {"name": "Không Thiên Phú", "mult": sp.TALENTS["vo_tai"]["mult"], "weight": sp.TALENTS["vo_tai"]["weight"],
                    "description": "Ma lực chảy ì ạch — mỗi phép phải mài từng chút."},
    "binh_thuong": {"name": "Bình Thường", "mult": sp.TALENTS["binh_thuong"]["mult"], "weight": sp.TALENTS["binh_thuong"]["weight"],
                    "description": "Người thường: học bao nhiêu lên bấy nhiêu."},
    "kha":         {"name": "Có Năng Khiếu", "mult": sp.TALENTS["kha"]["mult"], "weight": sp.TALENTS["kha"]["weight"],
                    "description": "Nghe một câu chú là nhớ, thấy một lần là hình dung ra."},
    "thien_tai":   {"name": "Thiên Tài", "mult": sp.TALENTS["thien_tai"]["mult"], "weight": sp.TALENTS["thien_tai"]["weight"],
                    "description": "Ma lực như một phần cơ thể — có kẻ chưa cần thầy đã tự phóng được phép đầu tiên."},
    "quai_kiet":   {"name": "Quái Kiệt", "mult": sp.TALENTS["quai_kiet"]["mult"], "weight": sp.TALENTS["quai_kiet"]["weight"],
                    "description": "Thiên phú hiếm có trăm năm mới xuất hiện một người."},
}
TALENT_KEYS: list[str] = list(TALENTS.keys())
DEFAULT_TALENT = "binh_thuong"

# Xác suất TỰ BIẾT ma thuật từ trước khi có thầy (L2) — roll 1 lần cùng lúc roll Thiên Phú.
SELF_TAUGHT_CHANCE: dict[str, float] = {
    "vo_tai": 0.0, "binh_thuong": 0.0, "kha": 0.02, "thien_tai": 0.35, "quai_kiet": 0.80,
}

# Kiểu học dùng CHUNG sp.LEARNER_STYLES (Lý Trí / Trực Giác) -> mode_fit y hệt kiếm đạo.

# ===================================================================
# 🪄 NGHI LỄ CÂY GẬY (L2)
# ===================================================================
STAFF_GIFT_ITEM = "staff_khoi_sinh_hoc_tro_dinh_da"   # khai báo ở data/weapons.py::SPECIAL_WEAPONS (patch kèm theo)
STAFF_MAKEUP_TEACHER_SESSIONS = 30   # học trò tự biết ma thuật: thầy bù lễ sau ngần này buổi học DƯỚI thầy

# ===================================================================
# 🔥 CÁC PHÉP SƠ CẤP (S1_SPELLS) — "các phép của nó"
#   branch   : "attack" | "support"
#   element  : khoá ở data/personal_skills.py::ELEMENT_DISPLAY_NAMES (Trị Liệu/Giải Độc ghi "water" như water_heal)
#   skill_key: khoá trong PERSONAL_SKILLS. Hoả Cầu dùng entry CÓ SẴN ("fireball"); 5 phép còn lại là entry MỚI
#              (S1_PERSONAL_SKILLS bên dưới, personal_skills.py nạp vào cuối file).
#   mana_pct : % TRẦN mana mỗi lần niệm (sơ cấp rẻ — tiền đề cho L3).
# ===================================================================
S1_SPELLS: dict[str, dict] = {
    "hoa_cau":   {"name": "Hoả Cầu",             "branch": "attack",  "element": "fire",  "skill_key": "fireball",
                  "mana_pct": 0.04, "emoji": "🔥"},
    "thuy_dan":  {"name": "Thủy Cầu",            "branch": "attack",  "element": "water", "skill_key": "ice_block",
                  "mana_pct": 0.04, "emoji": "💧"},
    "phong_dao": {"name": "Phong Đao",           "branch": "attack",  "element": "wind",  "skill_key": "wind_blade_basic",
                  "mana_pct": 0.04, "emoji": "🌬️"},
    "tho_dan":   {"name": "Thạch Đạn",           "branch": "attack",  "element": "earth", "skill_key": "earth_bullet_basic",
                  "mana_pct": 0.04, "emoji": "⛰️"},
    "tri_lieu":  {"name": "Trị Liệu Sơ Cấp",     "branch": "support", "element": "water", "skill_key": "basic_healing",
                  "mana_pct": 0.06, "emoji": "💚"},
    "giai_doc":  {"name": "Giải Độc Sơ Cấp",     "branch": "support", "element": "water", "skill_key": "basic_detox",
                  "mana_pct": 0.05, "emoji": "🧪"},
}
S1_SPELL_KEYS: list[str] = list(S1_SPELLS.keys())


# Emoji mặc định cho phép lấy từ PERSONAL_SKILLS (theo nguyên tố) — chỉnh tay nếu muốn.
_READY_EMOJI = {"fire": "🔥", "water": "💧", "wind": "🌬️", "earth": "⛰️", "moon": "🌙", "light": "✨", "dark": "🌑",
                "lightning": "⚡", "holy": "🕊️", "spirit": "🧚", "fate": "🔮", "sun": "🌞"}


def register_ready_spells(personal_skills: dict) -> list[str]:
    """Thêm vào S1_SPELLS / S1_SPELL_KEYS (sửa TẠI CHỖ) mọi skill Sơ Cấp trong `personal_skills` có cờ "ready": True,
    thuộc nhóm ma thuật (category "magic"), có nguyên tố, và CHƯA nằm trong S1_SPELLS. Skill không có cờ -> bị bỏ qua.
    branch: combat True -> "attack", False -> "support". Trả list key phép vừa thêm (idempotent)."""
    have = {s["skill_key"] for s in S1_SPELLS.values()}
    added = []
    for skill_key, sd in personal_skills.items():
        if not sd.get("ready") or sd.get("tier") != "so_cap" or sd.get("category") != "magic":
            continue
        els = sd.get("elements") or []
        if not els or skill_key in have or skill_key in S1_SPELLS:
            continue
        attack = bool(sd.get("combat", True))
        S1_SPELLS[skill_key] = {
            "name": sd["name"], "branch": "attack" if attack else "support", "element": els[0], "skill_key": skill_key,
            "mana_pct": 0.04 if attack else 0.05, "emoji": _READY_EMOJI.get(els[0], "✨"),
        }
        S1_SPELL_KEYS.append(skill_key)
        added.append(skill_key)
    return added

SPELL_MAX = 100.0
SPELL_CAST_AT = 50.0          # đủ mốc này = TỰ thi triển thành công lần đầu (kích hoạt cột mốc, mở Skill)
SPELL_BASE_PER_SESSION = 3.0  # lĩnh ngộ/buổi cho phép đang tập trung (x Thiên Phú x độ khớp giáo án)
SPELL_FOCUS_SHARE = 1.0       # phần lĩnh ngộ vào phép chọn tập trung
SPELL_SPILLOVER = 0.15        # mỗi phép KHÁC đã mở khoá được thêm ngần này x gain (học một phép giúp phép khác nhẹ hơn)
ELEMENT_OFF_AFFINITY_MULT = 0.5   # đã thẩm định Nguyên Tố (!cham_qua_cau) mà luyện phép KHÁC hệ -> chậm lại. Chưa thẩm định: không phạt.

# Hoàn tất Cấp 1 cần: đủ XP VÀ thuần thục ít nhất ngần này phép (>= SPELL_CAST_AT là "niệm được").
S1_MIN_SPELLS_CAST = 3

# Mana tối đa cộng thêm nhờ luyện "cạn rồi hồi" (trụ Cảm Nhận): mana_bonus += MANA_BONUS_PER_SESSION x share(cam_nhan).
MANA_BONUS_PER_SESSION = 1.2
MANA_BONUS_MAX = 120.0        # trần cộng thêm của Cấp 1 (core/user_level cộng vào Mana tối đa qua mana_bonus())

# ===================================================================
# ⚔️ THỰC CHIẾN (L3) — core chiến đấu gọi flexibility_bonus() ở core/magic_path.py
# ===================================================================
FLEX_WINDOW = 4                   # xét ngần này phép tung gần nhất
FLEX_BONUS_PER_DISTINCT = 0.04    # mỗi phép KHÁC NHAU thêm (ngoài phép đầu) cộng +4% sát thương/tốc niệm
FLEX_BONUS_MAX_BASE = 0.12        # trần khi trụ Ứng Biến còn thấp
FLEX_BONUS_MAX_FULL = 0.20        # trần khi trụ Ứng Biến đã đầy (log["ung_bien"] share cao)
FLEX_STILL_PENALTY = 0.0          # (neo cho Cấp sau) đứng im niệm dài KHÔNG được thưởng gì ở Cấp 1
S1_CAST_TURNS = 1                 # sơ cấp niệm ngắn: 1 lượt, không tụ lực dài

# ===================================================================
# 🧰 HỖ TRỢ (L4)
# ===================================================================
POISON_TIERS = {"nhe": 0, "thuong": 1, "manh": 2, "chet_nguoi": 3}   # thang để core độc/Debuff so sánh
DETOX_MAX_POISON_TIER = POISON_TIERS["thuong"]       # Giải Độc Sơ Cấp xử lý được tới độc THƯỜNG
HEAL_BASE_PCT = 0.04                                  # % trần HP hồi mỗi lần Trị Liệu ở lĩnh ngộ 0
HEAL_PCT_AT_MASTERY = 0.06                            # ở lĩnh ngộ 100 (< Thuỷ Hồi Phục trung cấp 0.08)
WOUND_SEVERITY = {"xuoc": 0, "cat": 1, "nhe": 1, "nang": 2, "chi_mang": 3}
HEAL_MAX_WOUND_SEVERITY = WOUND_SEVERITY["nhe"]       # chỉ chữa vết cắt / thương nhẹ ngoài da

# 🩸 NỐI VỚI HỆ THƯƠNG TỔN (core/injury_status.py, data/injury_status.py::INJURY_TYPES — mức mild < moderate < severe):
#   Trị Liệu Sơ Cấp xoá được thương tổn NGOÀI DA thuộc HEAL_CURES_INJURIES ở mức tối đa HEAL_MAX_INJURY_SEVERITY.
#   Giải Độc Sơ Cấp xoá được thương tổn do ĐỘC thuộc DETOX_CURES_INJURIES ở mức tối đa DETOX_MAX_INJURY_SEVERITY
#   ("moderate" = độc THƯỜNG; "severe" ~ độc mạnh -> vượt tầm sơ cấp).
# Key khớp data/injury_status.py::INJURY_TYPES. Trị Liệu CHỈ chữa "bleeding" (vết cắt hở): Nhiễm Trùng (đâm sâu), Gãy
# Xương, Bỏng, Sốc Mất Máu... không phải vết thương nhẹ ngoài da nên vượt tầm. Muốn cho chữa cả Bỏng nhẹ thì thêm "burn".
# Giải Độc CHỈ xử lý "poison" tới mức "moderate" (độc thường); "severe" (độc nặng) vượt tầm sơ cấp.
HEAL_CURES_INJURIES: frozenset[str] = frozenset({"bleeding"})
HEAL_MAX_INJURY_SEVERITY = "mild"
DETOX_CURES_INJURIES: frozenset[str] = frozenset({"poison"})
DETOX_MAX_INJURY_SEVERITY = "moderate"

# ===================================================================
# 🧑‍🏫 THẦY MA THUẬT CẤP 1 — mẫu chung, KHÔNG gắn nhân vật (cùng schema data/sword_path.py::TEACHERS)
#   classes: lớp vũ khí phép họ THỰC SỰ thạo. bias: (trụ, mức) thói quen thiên lệch.
# ===================================================================
TEACHERS: dict[str, dict] = {
    "gia_su_phap_thuat": {
        "min_level": 5, "npc_key": None, "min_affinity": 0, "tuition": 300,
        "name": "Gia Sư Pháp Thuật", "role": "gia_su",
        "classes": frozenset({"wand", "staff"}),
        "depth": 0.60, "mode": "he_thong", "adaptive": True, "bias": None, "max_stage": 1,
        "description": "Kèm từng bước cơ bản, kiên nhẫn chỉnh theo người học — kinh nghiệm không sâu.",
    },
    "phap_su_chinh_quy": {
        "min_level": 10, "npc_key": None, "min_affinity": 0, "tuition": 800,
        "name": "Pháp Sư Chính Quy", "role": "su_pho",
        "classes": frozenset(MAGIC_PATH_CLASSES),
        "depth": 0.90, "mode": "he_thong", "adaptive": False, "bias": ("xuong_chu", 0.10), "max_stage": 2,
        "description": "Giáo án chặt chẽ, thần chú chuẩn từng âm; hơi cứng và thiên về ngâm xướng.",
    },
    "phap_su_mao_hiem": {
        "min_level": 10, "npc_key": None, "min_affinity": 0, "tuition": 700,
        "name": "Pháp Sư Mạo Hiểm", "role": "su_pho",
        "classes": frozenset({"wand", "staff"}),
        "depth": 0.80, "mode": "thuc_chien", "adaptive": False, "bias": ("ung_bien", 0.10), "max_stage": 2,
        "description": "Sống sót bằng việc đổi phép liên tục; dạy bằng thực chiến, ghét đứng im niệm dài.",
    },
    "phap_su_truc_giac": {
        "min_level": 10, "npc_key": None, "min_affinity": 0, "tuition": 600,
        "name": "Pháp Sư Dạy Bằng Trực Giác", "role": "su_pho",
        "classes": frozenset({"staff", "wand", "grimoire"}),
        "depth": 0.85, "mode": "ban_nang", "adaptive": False, "bias": ("hinh_dung", 0.10), "max_stage": 2,
        "description": "Phóng phép cực giỏi nhưng chẳng giải thích nổi — học trò trực giác thì bay, lý trí thì mù tịt.",
    },
    "nguoi_nha_vo_long": {
        "min_level": 1, "npc_key": None, "min_affinity": 0, "tuition": 0,
        "name": "Người Nhà Dạy Vỡ Lòng", "role": "nguoi_nha",
        "classes": frozenset({"grimoire", "wand"}),
        "depth": 0.45, "mode": "thuc_chien", "adaptive": True, "bias": ("xuong_chu", 0.30), "max_stage": 1,
        "description": "Đọc cho nghe vài câu chú đầu đời — tận tâm nhưng kiến thức còn nông.",
    },
}
TEACHER_KEYS: list[str] = list(TEACHERS.keys())

# Sư đồ giữa NGƯỜI CHƠI + ràng buộc nguồn học: dùng nguyên hằng số sword_path (SOURCE_*, MENTOR_*, ADAPT_*).

# ===================================================================
# 🧪 ENTRY SKILL MỚI cho data/personal_skills.py::PERSONAL_SKILLS (Hoả Cầu dùng entry "fireball" có sẵn).
#   personal_skills.py thêm cuối file:
#       from data import magic_path as _mp
#       for _k, _v in _mp.S1_PERSONAL_SKILLS.items(): PERSONAL_SKILLS.setdefault(_k, _v)
#   (data/magic_path chỉ import data.sword_path nên KHÔNG vòng import.)
# ===================================================================
S1_PERSONAL_SKILLS: dict[str, dict] = {
    "basic_healing": {
        "name": "Trị Liệu Sơ Cấp", "tier": "so_cap", "owners": [],
        "category": "magic", "elements": ["water"], "combat": False,
        "target_mode": "ally", "dmg_base": None,
        "special_effects": [{"type": "heal", "value": HEAL_PCT_AT_MASTERY, "scale": "magic_heal"}],
        "activation": "Niệm chú Trị Liệu Sơ Cấp, đặt tay lên vết thương.",
        "effect": "Chữa lành vết cắt và thương tích nhẹ ngoài da; không chữa nổi thương nặng.",
        "image_url": "", "path_locked": True,   # không tự cấp theo Nguyên Tố (xem cogs/personal_skills.py::_so_cap_keys_for_element)
    },
    "basic_detox": {
        "name": "Giải Độc Sơ Cấp", "tier": "so_cap", "owners": [],
        "category": "magic", "elements": ["water"], "combat": False,
        "target_mode": "ally", "dmg_base": None,
        "special_effects": [{"type": "cleanse_poison", "max_tier": DETOX_MAX_POISON_TIER}],
        "activation": "Niệm chú Giải Độc Sơ Cấp lên người trúng độc.",
        "effect": "Vô hiệu hoá hầu hết các loại độc thông thường; độc mạnh/chí mạng vẫn vượt quá tầm sơ cấp.",
        "image_url": "", "path_locked": True,   # không tự cấp theo Nguyên Tố (xem cogs/personal_skills.py::_so_cap_keys_for_element)
    },
}

# ===================================================================
# ✨ CẤP 2 — "MA THUẬT TRUNG CẤP" (Hình Thái Bộc Lộ Uy Lực)
# ===================================================================
# Hệ thống luyện tập Y HỆT Cấp 1 (cùng 4 trụ cột, SCHOOL_IDEAL, Thiên Phú x độ khớp, thầy/tự luyện, hằng số
# MODE_FIT/ADAPT_* của kiếm đạo) — chỉ khác: (a) đầu ra là các PHÉP TRUNG CẤP, (b) cần Cấp 1 viên mãn, (c) mỗi
# phép trung cấp đòi phép sơ cấp CÙNG HỆ đã niệm được làm nền, (d) số liệu lớn hơn.
STAGE2_BASE_XP_PER_SESSION = 25.0      # ~120 buổi nếu mọi hệ số = 1 (Cấp 1: ~60 buổi)
STAGE2_SPELL_EXP_PER_SESSION = 18      # EXP Thông Thạo Skill phép cộng kèm mỗi buổi (Cấp 1: 12)
STAGE2_REQUIRES_S1_COMPLETE = True     # bắt buộc classes[ck]["s1_complete"] trước khi luyện Cấp 2

SPELL2_MAX = 100.0
SPELL2_CAST_AT = 50.0                  # đủ mốc này = TỰ thi triển được phép trung cấp (mở Skill / nâng khả năng Hỗ Trợ)
SPELL2_BASE_PER_SESSION = 2.0          # lĩnh ngộ/buổi (chậm hơn Cấp 1: 3.0) — x Thiên Phú x độ khớp giáo án
SPELL2_SPILLOVER = 0.12                # phép trung cấp KHÁC đã mở khoá được thêm ngần này x gain
S2_MIN_SPELLS_CAST = 3                 # hoàn tất Cấp 2 cần: đủ XP VÀ niệm được ít nhất ngần này phép trung cấp

MANA_BONUS_PER_SESSION_S2 = 2.0        # "lượng ma lực khổng lồ": luyện cạn-hồi ở quy mô lớn hơn Cấp 1 (1.2)
MANA_BONUS_MAX_S2 = 260.0              # trần cộng thêm RIÊNG của Cấp 2; tổng trần = MANA_BONUS_MAX + MANA_BONUS_MAX_S2


def mana_bonus_cap(s2_started: bool = False) -> float:
    """Trần mana_bonus hiện hành (Cấp 1: 120; đã bước vào Cấp 2: 120 + 260)."""
    return MANA_BONUS_MAX + (MANA_BONUS_MAX_S2 if s2_started else 0.0)


# Thầy dạy được Cấp 2: nâng max_stage của 3 thầy "su_pho" lên 2 (xem TEACHERS ở trên). Gia Sư / Người Nhà vẫn chỉ Cấp 1.
S2_TEACHER_MIN_LEVEL = 15               # core ghi đè min_level của thầy khi học Cấp 2 (max(min_level, giá trị này))
S2_TUITION_MULT = 2.0                   # học phí Cấp 2 = tuition x hệ số này

# --- 🧒 THẦN ĐỒNG (M2): trẻ em thi triển được phép trung cấp là điều phi thường -------------------------------------
CHILD_PRODIGY_MAX_AGE = 12              # tuổi nhân vật <= mốc này khi LẦN ĐẦU niệm được phép trung cấp -> sự kiện Thần Đồng
PRODIGY_TITLE_KEY = "than_dong_ma_thuat"
PRODIGY_TITLE_NAME = "Thần Đồng Ma Thuật"   # core có thể gắn làm danh hiệu; data chỉ khai tên (không bắt buộc dùng)


def is_child_prodigy(age: float | int | None) -> bool:
    """True nếu tuổi (đã biết) <= CHILD_PRODIGY_MAX_AGE. age None -> False (không biết tuổi thì không phát sự kiện)."""
    return age is not None and age <= CHILD_PRODIGY_MAX_AGE


# --- 💥 UY LỰC BỘC LỘ (M3): lần niệm đầu có thể quá tay, chỉ là CẢNH (KHÔNG phá đồ, KHÔNG trừ gì của người chơi) ----
OVERSHOOT_CHANCE_DEFAULT = 0.20
OVERSHOOT_CHANCE: dict[str, float] = {"thuy_phao": 0.45}   # Thủy hay "quá tay" nhất ở lần đầu


# ===================================================================
# 🔥 CÁC PHÉP TRUNG CẤP (S2_SPELLS) — đồng bộ với S1_SPELLS (cùng schema + các trường thêm bên dưới)
#   prereq           : key phép SƠ CẤP cùng hệ phải đạt >= SPELL_CAST_AT mới luyện được phép này.
#   overcharge_ceiling: (phép tấn công) trần dmg_base khi dồn đủ vô niệm + mana + hiểu nguyên lý (xem overcharge_dmg_base).
#   upgrade_of       : (phép hỗ trợ) KHÔNG sinh Skill mới — GIỮ NGUYÊN skill_key của phép sơ cấp, chỉ NÂNG KHẢ NĂNG
#                      (support_caps / skill_view). Đạt SPELL2_CAST_AT là phép sơ cấp đó "lên tầm cao mới".
#   Hệ phép tấn công đồng bộ ELEMENT_DISPLAY_NAMES ở data/personal_skills.py (fire/water/wind/earth).
# ===================================================================
S2_SPELLS: dict[str, dict] = {
    "hoa_phao":      {"name": "Hoả Pháo",       "branch": "attack",  "element": "fire",  "skill_key": "fire_cannon_mid",
                      "mana_pct": 0.08, "emoji": "🔥", "prereq": "hoa_cau",   "overcharge_ceiling": 0.19},
    "thuy_phao":     {"name": "Thủy Pháo",      "branch": "attack",  "element": "water", "skill_key": "water_cannon_mid",
                      "mana_pct": 0.08, "emoji": "💧", "prereq": "thuy_dan",  "overcharge_ceiling": 0.22},
    "phong_nhan":    {"name": "Phong Nhận",     "branch": "attack",  "element": "wind",  "skill_key": "wind_cutter_mid",
                      "mana_pct": 0.08, "emoji": "🌬️", "prereq": "phong_dao", "overcharge_ceiling": 0.17},
    "nham_dan_phao": {"name": "Nham Đạn Pháo",  "branch": "attack",  "element": "earth", "skill_key": "rock_cannon_mid",
                      "mana_pct": 0.08, "emoji": "⛰️", "prereq": "tho_dan",   "overcharge_ceiling": 0.28},
    "tri_lieu_tc":   {"name": "Trị Liệu Trung Cấp", "branch": "support", "element": "water", "skill_key": "basic_healing",
                      "mana_pct": 0.10, "emoji": "💚", "prereq": "tri_lieu",  "upgrade_of": "tri_lieu"},
    "giai_doc_tc":   {"name": "Giải Độc Trung Cấp", "branch": "support", "element": "water", "skill_key": "basic_detox",
                      "mana_pct": 0.08, "emoji": "🧪", "prereq": "giai_doc",  "upgrade_of": "giai_doc"},
}
S2_SPELL_KEYS: list[str] = list(S2_SPELLS.keys())


def s2_prereq_met(spell2_key: str, spells1: dict | None) -> bool:
    """Phép sơ cấp nền (prereq) của `spell2_key` đã đạt SPELL_CAST_AT trong `spells1` ({s1_key: lĩnh ngộ}) chưa."""
    sp2 = S2_SPELLS.get(spell2_key)
    if not sp2:
        return False
    need = sp2.get("prereq")
    return need is None or float((spells1 or {}).get(need, 0.0)) >= SPELL_CAST_AT


def register_ready_spells2(personal_skills: dict) -> list[str]:
    """Như register_ready_spells nhưng cho CẤP 2: thêm vào S2_SPELLS mọi skill tier "trung_cap" có cờ "ready": True,
    category "magic", có nguyên tố, CHƯA nằm trong S2_SPELLS (kể cả qua skill_key). Phép nền (prereq) = phép sơ cấp đầu
    tiên cùng nguyên tố trong S1_SPELLS (không có -> None = không đòi nền). Idempotent. Trả list key vừa thêm."""
    have = {s["skill_key"] for s in S2_SPELLS.values()}
    added = []
    for skill_key, sd in personal_skills.items():
        if not sd.get("ready") or sd.get("tier") != "trung_cap" or sd.get("category") != "magic":
            continue
        els = sd.get("elements") or []
        if not els or skill_key in have or skill_key in S2_SPELLS:
            continue
        attack = bool(sd.get("combat", True))
        prereq = next((k for k, s in S1_SPELLS.items() if s["element"] == els[0] and s["branch"] == "attack"), None)
        S2_SPELLS[skill_key] = {
            "name": sd["name"], "branch": "attack" if attack else "support", "element": els[0], "skill_key": skill_key,
            "mana_pct": 0.08 if attack else 0.10, "emoji": _READY_EMOJI.get(els[0], "✨"), "prereq": prereq,
            **({"overcharge_ceiling": 0.17} if attack else {}),
        }
        S2_SPELL_KEYS.append(skill_key)
        added.append(skill_key)
    return added


# ===================================================================
# ⚔️ UY LỰC & THỰC CHIẾN CẤP 2 (M1, M4) — core chiến đấu gọi overcharge_dmg_base() / munen_unlocked()
# ===================================================================
# Trung cấp "đủ độ chín để đứng vững trong trận chiến thông thường": dmg_base 0.07–0.09 (Sơ Cấp 0.04–0.05).
# Ba thứ đẩy một phép trung cấp vượt hẳn mặt bằng (M4): VÔ NIỆM + LƯỢNG MA LỰC LỚN + HIỂU BIẾT NGUYÊN LÝ.
MUNEN_AT = 85.0                  # lĩnh ngộ phép trung cấp >= mốc này -> VÔ NIỆM (không cần ngâm xướng)
MUNEN_SPEED_BONUS = 0.10         # +10% tốc niệm khi vô niệm (core cộng như FLEX bonus)
OVERCHARGE_MANA_REF = 1500.0     # ⚠️ CHỈNH theo thang Mana tối đa thật của game: đạt mốc này = mana_f 1.0
OVERCHARGE_INSIGHT_REF = 0.40    # share trụ "hinh_dung" trong log đạt mốc này = insight_f 1.0 (hiểu nguyên lý)
OVERCHARGE_CURVE = 2.0           # >1: khó chạm trần, phải đủ cả ba yếu tố
# Trọng số (tổng = 1): lĩnh ngộ phép / vô niệm / mana / hiểu nguyên lý
OVERCHARGE_WEIGHTS = {"mastery": 0.35, "munen": 0.15, "mana": 0.30, "insight": 0.20}
FLEX_BONUS_MAX_FULL_S2 = 0.25    # trần thưởng linh hoạt (L3) khi đã có Cấp 2 — thay FLEX_BONUS_MAX_FULL
S2_CAST_TURNS = 1                # trung cấp vẫn 1 lượt (vô niệm không tốn thêm lượt niệm)


def munen_unlocked(mastery: float) -> bool:
    return float(mastery or 0.0) >= MUNEN_AT


def overcharge_dmg_base(spell2_key: str, base_dmg: float, mastery: float, mana_max: float,
                        insight_share: float) -> float:
    """dmg_base thực dùng khi niệm phép tấn công trung cấp.
        mastery       : lĩnh ngộ phép (0..100) — dưới SPELL2_CAST_AT trả nguyên base_dmg (chưa niệm được).
        mana_max      : Mana tối đa hiện tại của người chơi.
        insight_share : phần trụ "hinh_dung" trong log luyện (0..1).
    Kết quả nằm trong [base_dmg, overcharge_ceiling]. Phép không có overcharge_ceiling -> trả base_dmg."""
    ceiling = (S2_SPELLS.get(spell2_key) or {}).get("overcharge_ceiling")
    mastery = float(mastery or 0.0)
    if not ceiling or ceiling <= base_dmg or mastery < SPELL2_CAST_AT:
        return base_dmg
    w = OVERCHARGE_WEIGHTS
    power = (w["mastery"] * min(1.0, mastery / SPELL2_MAX)
             + w["munen"] * (1.0 if munen_unlocked(mastery) else 0.0)
             + w["mana"] * min(1.0, max(0.0, mana_max) / OVERCHARGE_MANA_REF)
             + w["insight"] * min(1.0, max(0.0, insight_share) / OVERCHARGE_INSIGHT_REF))
    power = max(0.0, min(1.0, power)) ** OVERCHARGE_CURVE
    return base_dmg + (ceiling - base_dmg) * power


# ===================================================================
# 🧰 HỖ TRỢ CẤP 2 (M5) — GIỮ NGUYÊN skill_key Sơ Cấp, chỉ nâng khả năng khi lĩnh ngộ phép trung cấp >= SPELL2_CAST_AT
# ===================================================================
HEAL2_BASE_PCT = 0.08                       # % trần HP hồi mỗi lần ở lĩnh ngộ 0 (= Thuỷ Hồi Phục)
HEAL2_PCT_AT_MASTERY = 0.11                 # ở lĩnh ngộ 100
HEAL2_MAX_WOUND_SEVERITY = WOUND_SEVERITY["nang"]   # chữa tới thương NẶNG (gãy xương, rách sâu); "chi_mang" vẫn vượt tầm
HEAL2_MAX_CURES_PER_CAST = 2                # số thương tổn tối đa xử lý trong 1 lần niệm
HEAL2_MAX_INJURY_SEVERITY = "severe"        # tự chữa được cả mức NẶNG — KHÔNG cần Bác Sĩ (khác Cấp 1: chỉ "mild")
# Xác suất khỏi theo mức: base + HEAL2_MASTERY_BONUS x (lĩnh ngộ/100), tối đa HEAL2_CHANCE_CAP.
HEAL2_CURE_CHANCE = {"mild": 0.90, "moderate": 0.75, "severe": 0.55}
HEAL2_MASTERY_BONUS = 0.30
HEAL2_CHANCE_CAP = 0.99
# NGOẠI LỆ — "trừ hút ma lực hay các thương tổn cực khó chữa": phép KHÔNG đụng tới
# Khớp data/injury_status.py::INJURY_TYPES: Hoá Đá (mana_petrification, thủ thuật "hút ma lực" hut_ma_luc) và Ma Thạch
# (mana_calcification, nan y) là bệnh ma lực; Suy Đa Tạng (organ_failure, cần ICU) là ca cực nặng.
HEAL2_EXCLUDED_INJURIES: frozenset[str] = frozenset({"mana_petrification", "mana_calcification", "mana_drain"})
HEAL2_TOO_HARD_INJURIES: frozenset[str] = frozenset({"organ_failure"})
HEAL2_EXCLUDED_PREFIXES: tuple[str, ...] = ("mana_",)   # mọi bệnh/hút ma lực hiện tại và tương lai
# BIẾN CHỨNG (có hồ sơ riêng ở injury_status.COMPLICATION_PROFILES): chữa được nhưng khó hơn thương tổn trực tiếp.
HEAL2_COMPLICATIONS: frozenset[str] = frozenset({"hemorrhagic_shock", "sepsis", "multi_trauma", "benh"})
HEAL2_COMPLICATION_CHANCE_MULT = 0.8
HEAL2_BLOCK_INCURABLE = True        # thủ thuật khai "incurable"/"incurable_from_severity" (đã tới ngưỡng) -> bỏ qua
HEAL2_BLOCK_PROGRESSIVE = True      # thủ thuật LIỆU TRÌNH ("progressive" — cần nhiều buổi) = cực khó chữa -> bỏ qua

DETOX2_MAX_POISON_TIER = POISON_TIERS["manh"]   # Giải Độc Trung Cấp: tới độc MẠNH (chí mạng vẫn vượt tầm)
DETOX2_MAX_INJURY_SEVERITY = "severe"

_INJURY_SEVERITY_ORDER = ("mild", "moderate", "severe")   # khớp thứ tự data/injury_status.py::SEVERITY_ORDER (nhẹ -> nặng)


def _sev_idx(severity: str) -> int:
    return _INJURY_SEVERITY_ORDER.index(severity) if severity in _INJURY_SEVERITY_ORDER else 0


def heal2_cure_chance(severity: str, mastery: float, injury_key: str | None = None) -> float:
    base = HEAL2_CURE_CHANCE.get(severity, 0.5)
    p = min(HEAL2_CHANCE_CAP, base + HEAL2_MASTERY_BONUS * max(0.0, min(1.0, float(mastery or 0.0) / SPELL2_MAX)))
    return p * HEAL2_COMPLICATION_CHANCE_MULT if injury_key in HEAL2_COMPLICATIONS else p


def heal2_pct(mastery: float) -> float:
    t = max(0.0, min(1.0, float(mastery or 0.0) / SPELL2_MAX))
    return HEAL2_BASE_PCT + (HEAL2_PCT_AT_MASTERY - HEAL2_BASE_PCT) * t


def heal2_can_cure(injury_key: str, severity: str, injury_types: dict, treatments: dict | None = None
                   ) -> tuple[bool, str | None]:
    """Trị Liệu Trung Cấp có chữa được thương tổn này không? Trả (ok, lý_do_nếu_không).
    lý do: "unknown" | "mana_taint" | "too_hard" | "too_severe" | "incurable" | "long_treatment".
    PURE: truyền INJURY_TYPES / TREATMENTS của data/injury_status.py vào (data này không import chúng)."""
    info = (injury_types or {}).get(injury_key)
    if info is None:
        return False, "unknown"
    if injury_key in HEAL2_EXCLUDED_INJURIES or injury_key.startswith(HEAL2_EXCLUDED_PREFIXES):
        return False, "mana_taint"
    if injury_key in HEAL2_TOO_HARD_INJURIES:
        return False, "too_hard"
    if _sev_idx(severity) > _sev_idx(HEAL2_MAX_INJURY_SEVERITY):
        return False, "too_severe"
    tr = (treatments or {}).get(info.get("treatment_key") or "")
    if tr:
        if HEAL2_BLOCK_INCURABLE:
            if tr.get("incurable"):
                return False, "incurable"
            floor = tr.get("incurable_from_severity")
            if floor in _INJURY_SEVERITY_ORDER and _sev_idx(severity) >= _sev_idx(floor):
                return False, "incurable"
        if HEAL2_BLOCK_PROGRESSIVE and "progressive" in tr:
            return False, "long_treatment"
    return True, None


def heal2_plan(active: dict, injury_types: dict, treatments: dict | None, mastery: float,
               rng: "random.Random | None" = None, max_cures: int = HEAL2_MAX_CURES_PER_CAST) -> dict:
    """Lập kế hoạch 1 lần Trị Liệu Trung Cấp lên `active` = {injury_key: {"severity": ...}} (bot.player_injuries[uid]).
    KHÔNG sửa dữ liệu — core tự xoá các key trong "cured". Thương tổn NẶNG được thử trước.
    Trả {"cured":[(key,sev)], "failed":[(key,sev)], "blocked":[(key,sev,reason)], "untouched":[(key,sev)]}."""
    r = rng or random
    items = [(k, (e or {}).get("severity", "mild")) for k, e in (active or {}).items()]
    items.sort(key=lambda ks: -_sev_idx(ks[1]))
    out = {"cured": [], "failed": [], "blocked": [], "untouched": []}
    tried = 0
    for key, sev in items:
        ok, reason = heal2_can_cure(key, sev, injury_types, treatments)
        if not ok:
            out["blocked"].append((key, sev, reason))
        elif tried >= max_cures:
            out["untouched"].append((key, sev))
        else:
            tried += 1
            (out["cured"] if r.random() < heal2_cure_chance(sev, mastery, key) else out["failed"]).append((key, sev))
    return out


def support_caps(skill_key: str, spells2: dict | None) -> dict:
    """Khả năng HIỆN HÀNH của skill hỗ trợ `skill_key` ("basic_healing" | "basic_detox") theo lĩnh ngộ Cấp 2.
    Trả dict {"stage": 1|2, ...} — core hồi máu / giải độc đọc dict này thay vì đọc hằng số Cấp 1 trực tiếp."""
    key2 = next((k for k, s in S2_SPELLS.items() if s.get("upgrade_of") and s["skill_key"] == skill_key), None)
    mastery2 = float((spells2 or {}).get(key2, 0.0)) if key2 else 0.0
    up = mastery2 >= SPELL2_CAST_AT
    if skill_key == "basic_healing":
        return ({"stage": 2, "mastery2": mastery2, "heal_pct": heal2_pct(mastery2),
                 "max_wound_severity": HEAL2_MAX_WOUND_SEVERITY, "heals_injuries": True,
                 "max_injury_severity": HEAL2_MAX_INJURY_SEVERITY, "needs_doctor": False}
                if up else
                {"stage": 1, "heal_pct": HEAL_BASE_PCT, "max_wound_severity": HEAL_MAX_WOUND_SEVERITY,
                 "heals_injuries": True, "cures": HEAL_CURES_INJURIES, "max_injury_severity": HEAL_MAX_INJURY_SEVERITY,
                 "needs_doctor": True})
    if skill_key == "basic_detox":
        return ({"stage": 2, "mastery2": mastery2, "max_poison_tier": DETOX2_MAX_POISON_TIER,
                 "max_injury_severity": DETOX2_MAX_INJURY_SEVERITY}
                if up else
                {"stage": 1, "max_poison_tier": DETOX_MAX_POISON_TIER, "max_injury_severity": DETOX_MAX_INJURY_SEVERITY})
    return {"stage": 1}


# Chữ hiển thị của skill hỗ trợ khi đã nâng Cấp 2 (cogs/personal_skills.py dùng qua skill_view để /kynang hiện đúng).
S2_SKILL_TEXT_OVERRIDES: dict[str, dict] = {
    "basic_healing": {
        "name": "Trị Liệu Trung Cấp",
        "activation": "Niệm chú rút gọn (hoặc vô niệm) rồi đặt tay lên chỗ bị thương.",
        "effect": ("Chữa được cả thương nặng như gãy xương: nối lại xương, cầm máu, xoa dịu cơn đau — không cần tới bác sĩ. "
                   "Chỉ bó tay trước thương tổn hút/ăn mòn ma lực và những bệnh cực khó chữa."),
    },
    "basic_detox": {
        "name": "Giải Độc Trung Cấp",
        "activation": "Niệm chú Giải Độc Trung Cấp lên người trúng độc.",
        "effect": "Hoá giải cả độc mạnh; độc chí mạng vẫn vượt quá tầm trung cấp.",
    },
}


def skill_view(skill_key: str, base: dict, spells2: dict | None) -> dict:
    """Bản sao `base` (entry PERSONAL_SKILLS) đã ghi chữ Cấp 2 nếu người chơi đã nâng skill hỗ trợ đó; không thì trả base."""
    ov = S2_SKILL_TEXT_OVERRIDES.get(skill_key)
    if ov and support_caps(skill_key, spells2).get("stage") == 2:
        return {**base, **ov, "tier": "trung_cap"}
    return base


# ===================================================================
# 🧪 ENTRY SKILL MỚI CẤP 2 cho PERSONAL_SKILLS (4 phép tấn công — mỗi nguyên tố đã có của Cấp 1 một phép).
#   Trị Liệu/Giải Độc KHÔNG có entry mới (giữ nguyên basic_healing / basic_detox, xem support_caps).
#   personal_skills.py nạp ở cuối file (setdefault, cùng cách với S1_PERSONAL_SKILLS). path_locked: không tự cấp theo Nguyên Tố.
#   dmg_base 0.07–0.09 = đúng dải tier "trung_cap" hiện có (Sơ Cấp 0.04–0.05, Siêu Cấp 0.11+); overcharge_dmg_base nâng thêm.
# ===================================================================
S2_PERSONAL_SKILLS: dict[str, dict] = {
    "fire_cannon_mid": {
        "name": "Hoả Ma Pháp Trung Cấp: Hoả Pháo", "tier": "trung_cap", "owners": [],
        "category": "magic", "elements": ["fire"], "combat": True,
        "target_mode": "single", "dmg_base": 0.085, "range": "ranged",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "activation": "Niệm chú rút gọn hoặc vô niệm; nén ma lực Hoả thành khối lửa lớn.",
        "effect": "Bắn quả cầu lửa nén chặt, nổ ở điểm chạm và thiêu cháy mục tiêu thêm vài nhịp.",
        "image_url": "", "path_locked": True,
    },
    "water_cannon_mid": {
        "name": "Thủy Ma Pháp Trung Cấp: Thủy Pháo", "tier": "trung_cap", "owners": [],
        "category": "magic", "elements": ["water"], "combat": True,
        "target_mode": "single", "dmg_base": 0.09, "range": "ranged",
        "special_effects": [{"type": "bonus_soaked_stack", "value": 2}],
        "activation": "Niệm chú rút gọn hoặc vô niệm; gom nước thành khối lớn rồi nén lại.",
        "effect": "Bắn khối nước nén áp lực dữ dội, đủ sức xô đổ cả bức tường; mục tiêu ướt sũng sau cú va chạm.",
        "image_url": "", "path_locked": True,
    },
    "wind_cutter_mid": {
        "name": "Phong Ma Pháp Trung Cấp: Phong Nhận", "tier": "trung_cap", "owners": [],
        "category": "magic", "elements": ["wind"], "combat": True,
        "target_mode": "single", "dmg_base": 0.07, "range": "ranged",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}],
        "activation": "Niệm chú rút gọn hoặc vô niệm; vung tay chém ngang không khí.",
        "effect": "Ba lưỡi gió sắc liên tiếp cứa vào mục tiêu, nhanh và khó né.",
        "image_url": "", "path_locked": True,
    },
    "rock_cannon_mid": {
        "name": "Thổ Ma Pháp Trung Cấp: Nham Đạn Pháo", "tier": "trung_cap", "owners": [],
        "category": "magic", "elements": ["earth"], "combat": True,
        "target_mode": "single", "dmg_base": 0.09, "range": "ranged",
        "special_effects": [{"type": "pierce_block"}],
        "activation": "Niệm chú rút gọn hoặc vô niệm; nén đất đá thành viên đạn rắn.",
        "effect": ("Bắn viên đạn đá nén đặc xuyên thẳng vào kẻ địch. Vô niệm, ma lực dày và hiểu rõ nguyên lý "
                   "(độ rắn, vận tốc, hình dạng đầu đạn) có thể đẩy sức công phá lên ngang cấp cao hơn nhiều."),
        "image_url": "", "path_locked": True,
    },
}


# ===================================================================
# 🖼️ ẢNH MINH HOẠ BUỔI LUYỆN (điền url sau; list rỗng = không hiện, không lỗi)
# ===================================================================
TRAIN_IMAGE_SECONDS = sp.TRAIN_IMAGE_SECONDS
TRAIN_IMAGES: dict[str, list[str]] = {
    "self": ["https://cdn.discordapp.com/attachments/1517544848918450191/1557349712267579452/39717890c0d84f4fda76de2dff2dd1bc.gif?ex=6ac77a71&is=6ac628f1&hm=fbf400976ffe6d12d53b3b48e74da3c5a3553fab21fc11b30c1c90ed06a1c72b&",
             "https://media.tenor.com/zLUfSWdZp5cAAAAM/mushoku-tensei-rudeus.gif",
             "https://media.discordapp.net/attachments/1517544848918450191/1557350224815718430/anime-mushoku-tensei.gif?backend=b2&ex=6ac77aeb&is=6ac6296b&hm=5f75b30e5469d619f1cc8755c2a19a4d1bdc2848cc24891cbcbd91f77f9bdb7e&=",
             "https://i.makeagif.com/media/12-06-2021/SRd5zb.gif",
             "https://media.tenor.com/65FScwdGOXMAAAAM/mushoku-tensei-rudeus-greyrat.gif",
             "https://media.tenor.com/-qI_XoJE8YcAAAAM/mushoku-tensei-anime.gif",
             "https://i.pinimg.com/originals/68/ce/12/68ce12aa4f97224fce2e2106d8141d8c.gif",
             "https://i.pinimg.com/originals/95/3b/b1/953bb1ca848e83a458c2d30c457ee8b1.gif",
             "https://media.tenor.com/gBO1ao8nnQAAAAAM/anime-spell.gif",
             "https://giffiles.alphacoders.com/931/93121.gif",
             "https://media.indiedb.com/images/groups/1/1/84/l4KhK6tXhG18SWT5u.gif",
             "https://i.pinimg.com/originals/bb/97/ee/bb97ee0f127ac0f921180b35dbea4ca7.gif",
             "https://i.pinimg.com/originals/3e/e8/96/3ee89643cddd71145dc342afacd15e83.gif",
             "https://cdn.discordapp.com/attachments/1517544848918450191/1557297200353116170/tenor.gif?backend=b2&ex=6ac74989&is=6ac5f809&hm=383f59f2f18070f926e76993ee4ad6496f59ce9fc39a0589f62c02f4a552c040&",
             "https://i.pinimg.com/originals/5e/eb/42/5eeb42a59a32a4f89dd7166d3de2d417.gif",
             "https://i.pinimg.com/originals/7a/56/e5/7a56e5658960ee62375b8d8c979a7b9e.gif",
             "https://tenor.com/view/amiya-guard-arknights-amiya-arknights-arknights-amiya-gif-22363488",
             ], 
    "ban_nang": ["https://cdn.discordapp.com/attachments/1517544848918450191/1557349712267579452/39717890c0d84f4fda76de2dff2dd1bc.gif?ex=6ac77a71&is=6ac628f1&hm=fbf400976ffe6d12d53b3b48e74da3c5a3553fab21fc11b30c1c90ed06a1c72b&",
                 "https://media.tenor.com/zLUfSWdZp5cAAAAM/mushoku-tensei-rudeus.gif",
                 "https://i.makeagif.com/media/12-06-2021/SRd5zb.gif",
                 "https://media.tenor.com/65FScwdGOXMAAAAM/mushoku-tensei-rudeus-greyrat.gif",
                 "https://media.tenor.com/-qI_XoJE8YcAAAAM/mushoku-tensei-anime.gif",
                 "https://i.pinimg.com/originals/68/ce/12/68ce12aa4f97224fce2e2106d8141d8c.gif",
                 "https://i.pinimg.com/originals/95/3b/b1/953bb1ca848e83a458c2d30c457ee8b1.gif",
                 "https://media.tenor.com/gBO1ao8nnQAAAAAM/anime-spell.gif",
                 "https://giffiles.alphacoders.com/931/93121.gif",
                 "https://media.indiedb.com/images/groups/1/1/84/l4KhK6tXhG18SWT5u.gif",
                 "https://i.pinimg.com/originals/bb/97/ee/bb97ee0f127ac0f921180b35dbea4ca7.gif",
                 "https://i.pinimg.com/originals/3e/e8/96/3ee89643cddd71145dc342afacd15e83.gif",
                 "https://cdn.discordapp.com/attachments/1517544848918450191/1557297200353116170/tenor.gif?backend=b2&ex=6ac74989&is=6ac5f809&hm=383f59f2f18070f926e76993ee4ad6496f59ce9fc39a0589f62c02f4a552c040&",
                 "https://i.pinimg.com/originals/5e/eb/42/5eeb42a59a32a4f89dd7166d3de2d417.gif",
                 "https://i.pinimg.com/originals/7a/56/e5/7a56e5658960ee62375b8d8c979a7b9e.gif",
                 "https://tenor.com/view/amiya-guard-arknights-amiya-arknights-arknights-amiya-gif-22363488",
                 ], 
    "he_thong": ["https://cdn.discordapp.com/attachments/1517544848918450191/1557349712267579452/39717890c0d84f4fda76de2dff2dd1bc.gif?ex=6ac77a71&is=6ac628f1&hm=fbf400976ffe6d12d53b3b48e74da3c5a3553fab21fc11b30c1c90ed06a1c72b&",
                 "https://media.tenor.com/zLUfSWdZp5cAAAAM/mushoku-tensei-rudeus.gif",
                 "https://giffiles.alphacoders.com/218/218650.gif",
                 "https://media.discordapp.net/attachments/1517544848918450191/1557350224815718430/anime-mushoku-tensei.gif?backend=b2&ex=6ac77aeb&is=6ac6296b&hm=5f75b30e5469d619f1cc8755c2a19a4d1bdc2848cc24891cbcbd91f77f9bdb7e&=",
                 "https://i.makeagif.com/media/12-06-2021/SRd5zb.gif",
                 "https://media.tenor.com/65FScwdGOXMAAAAM/mushoku-tensei-rudeus-greyrat.gif",
                 "https://i.pinimg.com/originals/68/ce/12/68ce12aa4f97224fce2e2106d8141d8c.gif",
                 "https://i.pinimg.com/originals/95/3b/b1/953bb1ca848e83a458c2d30c457ee8b1.gif",
                 "https://media.tenor.com/gBO1ao8nnQAAAAAM/anime-spell.gif",
                 "https://giffiles.alphacoders.com/931/93121.gif",
                 "https://media.indiedb.com/images/groups/1/1/84/l4KhK6tXhG18SWT5u.gif",
                 "https://i.pinimg.com/originals/bb/97/ee/bb97ee0f127ac0f921180b35dbea4ca7.gif",
                 "https://i.pinimg.com/originals/3e/e8/96/3ee89643cddd71145dc342afacd15e83.gif",
                 "https://cdn.discordapp.com/attachments/1517544848918450191/1557297200353116170/tenor.gif?backend=b2&ex=6ac74989&is=6ac5f809&hm=383f59f2f18070f926e76993ee4ad6496f59ce9fc39a0589f62c02f4a552c040&",
                 "https://i.pinimg.com/originals/5e/eb/42/5eeb42a59a32a4f89dd7166d3de2d417.gif",
                 "https://i.pinimg.com/originals/7a/56/e5/7a56e5658960ee62375b8d8c979a7b9e.gif",
                 "https://tenor.com/view/amiya-guard-arknights-amiya-arknights-arknights-amiya-gif-22363488",
                 ], 
    "thuc_chien": ["https://cdn.discordapp.com/attachments/1517544848918450191/1557349712267579452/39717890c0d84f4fda76de2dff2dd1bc.gif?ex=6ac77a71&is=6ac628f1&hm=fbf400976ffe6d12d53b3b48e74da3c5a3553fab21fc11b30c1c90ed06a1c72b&",
                   "https://media.tenor.com/zLUfSWdZp5cAAAAM/mushoku-tensei-rudeus.gif",
                   "https://giffiles.alphacoders.com/218/218650.gif",
                   "https://media.tenor.com/65FScwdGOXMAAAAM/mushoku-tensei-rudeus-greyrat.gif",
                   "https://media.tenor.com/-qI_XoJE8YcAAAAM/mushoku-tensei-anime.gif",
                   "https://i.pinimg.com/originals/68/ce/12/68ce12aa4f97224fce2e2106d8141d8c.gif",
                   "https://i.pinimg.com/originals/95/3b/b1/953bb1ca848e83a458c2d30c457ee8b1.gif",
                   "https://media.tenor.com/gBO1ao8nnQAAAAAM/anime-spell.gif",
                   "https://media.indiedb.com/images/groups/1/1/84/l4KhK6tXhG18SWT5u.gif",
                   "https://i.pinimg.com/originals/3e/e8/96/3ee89643cddd71145dc342afacd15e83.gif",
                   "https://cdn.discordapp.com/attachments/1517544848918450191/1557297200353116170/tenor.gif?backend=b2&ex=6ac74989&is=6ac5f809&hm=383f59f2f18070f926e76993ee4ad6496f59ce9fc39a0589f62c02f4a552c040&",
                   "https://i.pinimg.com/originals/5e/eb/42/5eeb42a59a32a4f89dd7166d3de2d417.gif",
                   "https://i.pinimg.com/originals/7a/56/e5/7a56e5658960ee62375b8d8c979a7b9e.gif",
                   "https://tenor.com/view/amiya-guard-arknights-amiya-arknights-arknights-amiya-gif-22363488",
                   ], 
    "default": ["https://cdn.discordapp.com/attachments/1517544848918450191/1557349712267579452/39717890c0d84f4fda76de2dff2dd1bc.gif?ex=6ac77a71&is=6ac628f1&hm=fbf400976ffe6d12d53b3b48e74da3c5a3553fab21fc11b30c1c90ed06a1c72b&",
                "https://media.tenor.com/zLUfSWdZp5cAAAAM/mushoku-tensei-rudeus.gif",
                "https://media.discordapp.net/attachments/1517544848918450191/1557350224815718430/anime-mushoku-tensei.gif?backend=b2&ex=6ac77aeb&is=6ac6296b&hm=5f75b30e5469d619f1cc8755c2a19a4d1bdc2848cc24891cbcbd91f77f9bdb7e&=",
                "https://i.makeagif.com/media/12-06-2021/SRd5zb.gif",
                "https://media.tenor.com/65FScwdGOXMAAAAM/mushoku-tensei-rudeus-greyrat.gif",
                "https://i.pinimg.com/originals/95/3b/b1/953bb1ca848e83a458c2d30c457ee8b1.gif",
                "https://media.tenor.com/gBO1ao8nnQAAAAAM/anime-spell.gif",
                "https://i.pinimg.com/originals/bb/97/ee/bb97ee0f127ac0f921180b35dbea4ca7.gif",
                "https://i.pinimg.com/originals/5e/eb/42/5eeb42a59a32a4f89dd7166d3de2d417.gif",
                "https://i.pinimg.com/originals/7a/56/e5/7a56e5658960ee62375b8d8c979a7b9e.gif",
                "https://tenor.com/view/amiya-guard-arknights-amiya-arknights-arknights-amiya-gif-22363488",
                ],
}


def pick_train_image(kind: str | None, mode: str | None, rng=None) -> str | None:
    import random
    rng = rng or random
    key = "self" if kind in (None, "self") else mode
    for k in (key, "default"):
        pool = TRAIN_IMAGES.get(k) or []
        if pool:
            return rng.choice(pool)
    return None


# ===================================================================
# 💬 NHẬN XÉT (dùng lại thang sp.VERDICTS nhưng đổi chữ kiếm -> phép)
# ===================================================================
VERDICTS: dict[tuple[str, str], str] = {
    ("cao", "tot"):  "🌟 Thiên phú gặp đúng con đường — ma lực nghe lời với tốc độ đáng kinh ngạc.",
    ("cao", "vua"):  "✨ Thiên phú tốt nhưng lối luyện chưa thật khớp — còn phí một phần tài năng.",
    ("cao", "kem"):  "💤 Tài năng đặt nhầm chỗ — lối luyện sai khiến thiên phú gần như vô dụng.",
    ("vua", "tot"):  "📈 Lối luyện hợp lý — tiến bộ đều và nhanh hơn mức bình thường.",
    ("vua", "vua"):  "🙂 Tiến bộ ở mức trung bình.",
    ("vua", "kem"):  "🐌 Lối luyện không hợp — tiến rất chậm.",
    ("thap", "tot"): "🌱 Không thiên phú nhưng đi đúng đường — lên chậm mà chắc, rồi sẽ niệm được.",
    ("thap", "vua"): "🐢 Thiếu thiên phú, lối luyện tạm ổn — cần kiên trì.",
    ("thap", "kem"): "🪨 Vừa thiếu thiên phú vừa sai đường — gần như dậm chân tại chỗ.",
}


# Nạp cờ "ready" ngay khi data.magic_path được import (kể cả khi nó được import TRƯỚC data.personal_skills) — idempotent,
# data.personal_skills cũng gọi lại ở cuối file sau khi đã nạp S1_PERSONAL_SKILLS.
try:
    from data import personal_skills as _ps_boot
    register_ready_spells(_ps_boot.PERSONAL_SKILLS)
    register_ready_spells2(_ps_boot.PERSONAL_SKILLS)
except Exception:
    pass
