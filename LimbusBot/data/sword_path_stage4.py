"""data/sword_path_stage4.py — CẤP 4 "KIẾM THUẬT SIÊU CẤP" (Hình Thái Siêu Việt / "Kiếm Siêu")

PURE PYTHON (không import discord/config). Hằng số XP của Cấp 4 nằm ở data/sword_path.py
(STAGE4_*), file này chứa phần còn lại: điều kiện lên Siêu Cấp, thanh Lĩnh Ngộ Quang Tốc Trảm,
đường "đặc cách" kiểu Eris, hiệu ứng chiến đấu của Quang Tốc Trảm, bậc mở skill, thầy Cấp 4 và
các hàm thuần để core gọi.

===================================================================
QUY LUẬT CỦA CẤP 4 (rút ra từ nguyên mẫu — nhân vật chỉ minh hoạ quy luật, KHÔNG thêm nhân vật)
===================================================================
1. Siêu Cấp KHÔNG chỉ là "dùng được Ma Pháp Kiếm Kỹ". Điểm mấu chốt để được công nhận ở tầm này
   là LĨNH NGỘ và thi triển thành thục tuyệt kỹ tối thượng đặc trưng của lưu phái đang theo:
     - Kiếm Thần Lưu : Quang Tốc Trảm ("Quang Chi Thái Đao") -> danh hiệu "Kiếm Siêu".
     - Thủy Thần Lưu : Quang Tốc Trảm + phải HOÀN HẢO "Lưu" (đọc dòng chảy ma lực/đấu khí của
                       địch để bẻ hướng đòn) và "Phản Đòn" -> danh hiệu "Thủy Siêu".
     - Bắc Thần Lưu  : Quang Tốc Trảm (nguyên mẫu chưa nêu tuyệt kỹ riêng -> tạm chỉ cần QTT,
                       sửa SCHOOL_REQUIREMENTS["bac_than"] khi có thiết kế).
2. Quang Tốc Trảm (QTT) = dồn TOÀN BỘ Ma Pháp Kiếm Kỹ vào một nhát chém thẳng, đẩy tốc độ ra đòn
   tới vận tốc ánh sáng; gần như không thể cản bằng phòng thủ thông thường; đối thủ và vũ khí của
   họ có thể bị chém làm đôi trong chớp mắt.
3. QTT THỨC TỈNH Y NHƯ MPKK: không có nút bấm, một thanh ẩn "Lĩnh Ngộ Quang Tốc" (qtt_instinct)
   tích dần qua những buổi luyện lâu dài ở CẤP 3 (lúc đang luyện lưu phái), tới vùng chín muồi thì
   mỗi buổi có xác suất bừng tỉnh. Thiên tài đi nhanh (cùng công thức tài năng mũ 0.7 như MPKK).
   "Điên cuồng / dục vọng" (khat_vong) là thứ Kiếm Thần chê hai đứa trẻ thiếu -> trụ cột này
   kích Lĩnh Ngộ mạnh nhất. Thiếu nó thì có tài vẫn khó chạm đỉnh.
4. CÁCH THỨ HAI LÊN SIÊU (kiểu Eris): "đặc cách". Người Thượng Cấp đã thức tỉnh MPKK mà đánh
   thắng đủ SỐ NGƯỜI KHÁC NHAU đã thành thục QTT (Siêu Cấp + QTT) trong đấu tay đôi thì được
   phong Siêu Cấp dù CHƯA tự thức tỉnh QTT. Kẻ được phong kiểu này có danh hiệu nhưng CHƯA dùng
   được QTT — vẫn luyện tiếp để thức tỉnh sau (qtt_awakened vẫn False).
5. Siêu Cấp là "ngưỡng cửa chạm tay vào những kỹ năng nguy hiểm nhất": bậc skill mở theo cấp
   (SKILL_TIER_REQUIRED_STAGE): Tam Liên Tàn (Cấp 3) -> Tất Sát (Cấp 4) -> Không Gian Trảm Tàn
   (Cấp 5) -> Nhục Trảm Cốt Đoạn (cấp cuối). Mọi trường phái kiếm đều có skill cùng bậc tương ứng.
6. Trường phái tính THEO TỪNG class_key như Cấp 2/3: người chơi có thể Siêu Cấp ở Katana nhưng vẫn
   Thượng Cấp ở Rapier. Lưu phái (school) đã chọn từ Cấp 3 giữ nguyên.

===================================================================
DỮ LIỆU LƯU THÊM (core/storage.py cần giữ nguyên các khoá lạ khi load/save)
===================================================================
record["classes"][class_key] thêm (đều mặc định rỗng/0/False khi chưa có):
    "log4"            : {pillar_cấp_4: công sức}      — TÁCH khỏi log/log2/log3
    "qtt_instinct"    : float 0..QTT_INSTINCT_MAX     — thanh ẩn Lĩnh Ngộ Quang Tốc (tích từ Cấp 3)
    "qtt_signs_seen"  : list[int]                     — mốc QTT_INSTINCT_SIGNS đã hiện
    "qtt_awakened"    : bool                          — đã thức tỉnh Quang Tốc Trảm
    "luu_mastery"     : float 0..100                  — Thủy Thần: độ hoàn hảo của "Lưu"
    "phan_don_mastery": float 0..100                  — Thủy Thần: độ hoàn hảo của "Phản Đòn"
    "promotion_path"  : "awakening" | "duel_champion" — cách đã lên Siêu Cấp
    "super_duel_wins" : list[int]                     — user_id các đối thủ QTT đã đánh thắng
Khi lên Cấp 4: stage=4, xp=0 (xp tính theo từng cấp), log/log2/log3 giữ nguyên, log4 rỗng.

===================================================================
CÁCH core/sword_path.py DÙNG (tóm tắt luồng 1 buổi Cấp 3 và Cấp 4)
===================================================================
  Mỗi buổi Cấp 3 (cs = record["classes"][class_key], effort_shares = công sức vừa cộng theo trụ Cấp 3):
    g = s4.qtt_instinct_gain(talent_key=..., mode=..., effort_shares=..., teacher=..., self_train=...,
                             adapt_mult=...)
    cs["qtt_instinct"] = min(QTT_INSTINCT_MAX, cs.get("qtt_instinct", 0) + g)
    signs = s4.new_qtt_signs(cs["qtt_instinct"], cs.get("qtt_signs_seen"))   # -> story_kwargs["signs"]
    if not cs.get("qtt_awakened") and s4.roll_qtt_awakening(cs["qtt_instinct"], rng): cs["qtt_awakened"] = True
    if school_key == "thuy_than": s4.add_luu_phan_don(cs, talent_key, effort_shares)
    if s4.can_advance_to_stage4(cs): ...   # đủ điều kiện -> đặt stage=4, xp=0, promotion_path="awakening"
  Cấp 4: giống Cấp 3 nhưng dùng PILLARS_S4 / SCHOOL_IDEALS_S4; nếu chưa qtt_awakened thì vẫn gọi
  qtt_instinct_gain để tích tiếp (đường duel_champion). Trong đấu tay đôi thắng người có QTT:
  s4.record_super_duel_win(winner_cs, loser_id, loser_cs); rồi s4.can_special_promote(winner_cs).
  Chiến đấu / di chuyển: xem has_quang_toc(), quang_toc_active() và các hằng QTT_* bên dưới.
"""
from __future__ import annotations

import random

from data import sword_path as sp

STAGE = 4

# ===================================================================
# 🏷️ DANH HIỆU THEO LƯU PHÁI (⚙️ chỉnh được; nguyên mẫu chỉ nêu "Kiếm Siêu" và "Thủy Thánh")
# ===================================================================
SCHOOL_TITLES: dict[str, str] = {
    "kiem_than": "Kiếm Siêu",
    "thuy_than": "Thủy Siêu",
    "bac_than": "Bắc Siêu",
}
DEFAULT_TITLE = "Kiếm Siêu"

# 🏷️ DANH HIỆU HỒN THƯ: "<Môn phái> + <Kiếm Siêu>", vd "Thủy Thần Lưu Kiếm Siêu". Danh hiệu này TRỘI HƠN mọi danh hiệu
# Chức Nghiệp khác trong Hồn Thư (xem cogs/soul_book.py). Cấp 6+ có dữ liệu thì thêm vào HON_THU_STAGE_TITLES.
SCHOOL_FULL_NAMES: dict[str, str] = {
    "kiem_than": "Kiếm Thần Lưu",
    "thuy_than": "Thủy Thần Lưu",
    "bac_than": "Bắc Thần Lưu",
}
HON_THU_STAGE_TITLES: dict[int, str] = {4: "Kiếm Siêu", 5: "Kiếm Vương", 6: "Kiếm Thánh"}


def hon_thu_title(school_key: str | None, stage: int) -> str | None:
    """'Thủy Thần Lưu Kiếm Siêu' cho Cấp >= 4; None nếu chưa đủ cấp. Cấp lớn hơn chưa có tên thì dùng tên cấp gần nhất."""
    known = [s for s in HON_THU_STAGE_TITLES if s <= stage]
    if not known:
        return None
    school = SCHOOL_FULL_NAMES.get(school_key or "") or sp.SWORD_SCHOOLS.get(school_key or "", {}).get("name") \
        or SCHOOL_FULL_NAMES.get(sp.DEFAULT_SWORD_SCHOOL, "")
    return f"{school} {HON_THU_STAGE_TITLES[max(known)]}".strip()

# ===================================================================
# 🧱 5 TRỤ CỘT CẤP 4 — luyện sau khi đã lên Siêu Cấp
# ===================================================================
PILLARS_S4: dict[str, dict[str, str]] = {
    "toc_do":    {"name": "Tốc Độ Giới Hạn",   "hint": "ép nhát chém tới ngưỡng nhanh hơn mắt thường theo kịp"},
    "tu_luc":    {"name": "Tụ Lực Một Nhát",   "hint": "dồn toàn bộ ma lực vào đúng một đường chém"},
    "khat_vong": {"name": "Khát Vọng Đỉnh Cao", "hint": "cái điên cuồng và dục vọng muốn vượt lên trên tất cả"},
    "vo_niem":   {"name": "Vô Niệm",           "hint": "ra đòn mà không còn ý nghĩ nào chen vào"},
    "luu_phai":  {"name": "Tuyệt Kỹ Lưu Phái", "hint": "mài tuyệt kỹ tối thượng của lưu phái đã chọn"},
}
PILLAR_KEYS_S4: list[str] = list(PILLARS_S4)

# Hướng đi đúng của từng lưu phái ở Cấp 4 (tổng = 1, ẨN với người chơi).
SCHOOL_IDEALS_S4: dict[str, dict[str, float]] = {
    "kiem_than": {"toc_do": 0.25, "tu_luc": 0.30, "khat_vong": 0.15, "vo_niem": 0.10, "luu_phai": 0.20},
    "thuy_than": {"toc_do": 0.20, "tu_luc": 0.15, "khat_vong": 0.10, "vo_niem": 0.25, "luu_phai": 0.30},
    "bac_than":  {"toc_do": 0.20, "tu_luc": 0.20, "khat_vong": 0.20, "vo_niem": 0.20, "luu_phai": 0.20},
}

# ===================================================================
# 🌟 THANH LĨNH NGỘ QUANG TỐC TRẢM (ẩn) — tích từ CẤP 3, thức tỉnh y như MPKK
# ===================================================================
QTT_INSTINCT_MAX = 100.0
QTT_INSTINCT_BASE_PER_SESSION = 0.07     # ~1430 buổi để đầy nếu mọi hệ số = 1 (vùng thức tỉnh bắt đầu ~1000 buổi, khớp nhịp Cấp 3 Bình Thường ~1100 buổi)
QTT_AWAKEN_ZONE_START = 70.0             # dưới mức này: không thể thức tỉnh
QTT_AWAKEN_ZONE_END = 100.0              # chạm mức này: chắc chắn thức tỉnh ở buổi kế
QTT_TALENT_EXPONENT = 0.7                # factor = mult ** 0.7 (giống MPKK: Quái Kiệt ~2.16x, Vô Tài ~0.70x)

QTT_INSTINCT_MODE_MULT: dict[str, float] = {
    "self": 1.00,
    "he_thong": 0.80,       # bài bản, nghĩ nhiều -> cản
    "ban_nang": 1.25,
    "thuc_chien": 1.25,     # va chạm sống chết kích mạnh
}
# Trọng số từng trụ cột lên Lĩnh Ngộ. Khoá Cấp 3 (the_luc, buoc_tien, lien_hoan, vo_niem, luu_phai)
# DÙNG khi đang luyện Cấp 3 (lúc tích Lĩnh Ngộ); khoá Cấp 4 dùng khi đã lên Siêu mà chưa thức tỉnh.
QTT_PILLAR_WEIGHT: dict[str, float] = {
    # Cấp 3
    "vo_niem": 1.0, "luu_phai": 0.9, "buoc_tien": 0.6, "the_luc": 0.5, "lien_hoan": 0.4,
    # Cấp 4
    "khat_vong": 1.0, "tu_luc": 0.9, "toc_do": 0.8,
}
QTT_PILLAR_WEIGHT_MEAN = 0.68            # trung bình đều 5 trụ Cấp 3 -> chia để chuẩn hoá về ~1
QTT_TEACHER_AWAKENED_MULT = 1.25         # thầy đã thành thục QTT: học trò thấy tận mắt một nhát chém ánh sáng

# Dấu hiệu mơ hồ (mỗi mốc hiện 1 lần, KHÔNG hiện số): (mốc, câu).
QTT_INSTINCT_SIGNS: list[tuple[int, str]] = [
    (30, "Có một nhát bạn chém nhanh tới mức tiếng gió đến sau lưỡi kiếm — rồi cảm giác ấy biến mất, như chưa từng có."),
    (55, "Bạn bắt đầu thấy khoảng cách giữa mình và mục tiêu co lại mỗi khi dồn toàn bộ ma lực vào một nhát."),
    (80, "Ma lực trong người đã tự gom về một điểm ngay trước khi bạn kịp vung kiếm — nó đang chờ bạn dám buông."),
]

# ===================================================================
# 🌊 THỦY THẦN LƯU — "LƯU" (Flow) và "PHẢN ĐÒN" (Reversal) phải đạt mức hoàn hảo
# ===================================================================
SKILL_MASTERY_MAX = 100.0
LUU_PHAN_DON_REQUIRED = 100.0            # cả hai phải chạm mức này mới đủ điều kiện Thủy Siêu
LUU_BASE_PER_SESSION = 0.10              # ~1000 buổi nếu hệ số = 1 (đi song song với luyện lưu phái Cấp 3)
PHAN_DON_BASE_PER_SESSION = 0.10
LUU_TALENT_EXPONENT = 0.7
# "Lưu": đọc dòng chảy ma lực/đấu khí của địch để bẻ hướng đòn -> thiên về vô niệm + bước tiến + lưu phái.
LUU_PILLAR_WEIGHT: dict[str, float] = {"luu_phai": 1.0, "vo_niem": 0.7, "buoc_tien": 0.5,
                                       "the_luc": 0.1, "lien_hoan": 0.2}
# "Phản Đòn": mượn lực địch bẻ ngược -> thiên về lưu phái + liên hoàn + thể lực chịu tải.
PHAN_DON_PILLAR_WEIGHT: dict[str, float] = {"luu_phai": 1.0, "lien_hoan": 0.6, "the_luc": 0.4,
                                            "vo_niem": 0.3, "buoc_tien": 0.2}
LUU_PHAN_DON_WEIGHT_MEAN = 0.5           # chia để chuẩn hoá về ~1 khi công sức rải đều

# Dấu hiệu "Lưu"/"Phản Đòn" tiến bộ (mỗi mốc 1 lần): (mốc, kind, câu)
LUU_PHAN_DON_SIGNS: list[tuple[int, str, str]] = [
    (40, "luu", "Có lúc bạn thấy rõ ma lực của thầy chảy về đâu — rồi mất dấu ngay khi định thần lại."),
    (80, "luu", "Đòn của thầy vừa nhấc lên bạn đã biết nó sẽ trượt đi đâu; thân kiếm tự xoay để đón."),
    (40, "phan_don", "Bạn mượn nhẹ lực đánh của thầy, và nó vòng ngược lại gần như không cần bạn tốn sức."),
    (80, "phan_don", "Đòn phản đến trước cả cú đỡ — như thể hai nhịp đã được nối thành một."),
]

# ===================================================================
# 🎓 ĐIỀU KIỆN LÊN SIÊU CẤP THEO LƯU PHÁI
# ===================================================================
# "qtt": cần Quang Tốc Trảm thức tỉnh. "luu_phan_don": cần Lưu + Phản Đòn hoàn hảo.
SCHOOL_REQUIREMENTS: dict[str, dict[str, bool]] = {
    "kiem_than": {"qtt": True, "luu_phan_don": False},
    "thuy_than": {"qtt": True, "luu_phan_don": True},
    "bac_than":  {"qtt": True, "luu_phan_don": False},   # ⚙️ nguyên mẫu chưa nêu tuyệt kỹ riêng của Bắc Thần
}

# ===================================================================
# ⚔️ ĐƯỜNG ĐẶC CÁCH (kiểu Eris) — thắng đủ người đã thành thục QTT trong đấu tay đôi
# ===================================================================
PATH_AWAKENING = "awakening"
PATH_DUEL_CHAMPION = "duel_champion"
SUPER_DUEL_WINS_REQUIRED = 2             # nguyên mẫu: hạ hai người đã thành thục QTT
# 🔒 Chống thông đồng / "nhường trận" giữa tài khoản phụ:
#   - Chỉ tính thắng bằng KO thật. Đầu hàng KHÔNG tính.
#   - ĐỦ SỐ TRẬN CHƯA ĐƯỢC PHONG NGAY: phải có người đang ở CẤP KIẾM THUẬT CAO NHẤT hiện có duyệt (như Gal Farion
#     đích thân phong cho Eris). Không còn cooldown. Người chờ duyệt có cờ cs["special_pending"] = True.
SUPER_DUEL_KO_ONLY = True
SUPER_DUEL_REQUIRE_APPROVAL = True
# ⚠️ Chống farm bằng tài khoản phụ: chỉ tính đối thủ KHÁC NHAU (user_id) và đối thủ phải thật sự
# là Siêu Cấp + đã thức tỉnh QTT (is_super_with_qtt). core/duel nên gọi record_super_duel_win()
# CHỈ khi đấu tay đôi PvP thật, không tính dummy/quái.

# ===================================================================
# ⚡ HIỆU ỨNG QUANG TỐC TRẢM SAU KHI THỨC TỈNH (core/cog quyết định cách áp)
# ===================================================================
# Khi has_quang_toc: nhát chém dồn toàn bộ MPKK -> gần như XOÁ MỌI KHOẢNG CÁCH, áp cho:
#   Đánh Thường (kể cả tụ lực), Skill Vũ Khí kiếm, ở: PvP (đấu ma pháp), Tháp Zenith, Ma Nộm.
QTT_IGNORE_RANGE = True
# Di chuyển: nhân ngân sách bước/lượt (field_position.BASE_MOVE_PER_TURN = 3 -> 3 x 6 = 18 bước).
# Áp qua field_state["quang_toc_move_mult"] (xem core/field_position.py::move_budget_this_turn).
# KHÔNG nhân khi qua Nước Sâu (vẫn cần cross/dive riêng — luật cũ của field_position).
QTT_MOVE_SPEED_MULT = 6.0
# Gợi ý cho core đòn đánh (không bắt buộc): nhát QTT khó bị phòng thủ thường chặn.
QTT_DAMAGE_MULT = 1.50                   # nhân sát thương gốc của đòn kiếm dưới QTT (chồng lên MPKK_DAMAGE_MULT)
QTT_BASIC_ATTACK_CHARGED_MULT = 1.25     # Đánh Thường tụ lực
QTT_BLOCK_PIERCE = 0.60                  # % hiệu quả phòng thủ thường bị bỏ qua (Block/Evade thường)
QTT_MANA_DRAIN_PCT = 0.05                # % TRẦN mana mỗi nhát QTT (nặng hơn MPKK 0.02)
QTT_MIN_MANA_PCT = 0.15                  # dưới mức mana này thì không kích hoạt được

# ===================================================================
# 🗡️ BẬC SKILL KIẾM MỞ THEO CẤP KIẾM THUẬT (tham chiếu cho data/weapon_skills.py / core/weapon_skills.py)
#   Mỗi trường phái kiếm có skill "cùng bậc" với Katana. Gate hiện có trả reason "stage_too_low" +
#   required_stage — đặt required_stage của skill đúng theo bảng này.
#   ⚙️ Nguyên mẫu: Thượng Cấp chỉ mở Tam Liên Tàn; Tất Sát ở cấp cao hơn; Không Gian Trảm Tàn cao
#   hơn nữa; Nhục Trảm Cốt Đoạn là cấp cuối cùng.
# ===================================================================
SKILL_TIER_REQUIRED_STAGE: dict[str, int] = {
    "tam_lien_tan":        3,
    "tat_sat":             4,
    "khong_gian_tram_tan": 5,
    "nhuc_tram_cot_doan":  sp.SWORD_PATH_STAGE_COUNT,
}

# ===================================================================
# 🏅 ĐẶC QUYỀN XÃ HỘI (cờ data — hệ khác tự đọc)
# ===================================================================
STAGE_QUALIFICATIONS: dict[int, tuple[str, ...]] = {
    4: ("sword_saint_title", "sword_sanctuary_admission"),
}

# ===================================================================
# 🧑‍🏫 THẦY CẤP 3 ĐÃ THÀNH THỤC QTT & THẦY CẤP 4 (cùng schema data/sword_path.py::TEACHERS)
#   qtt: thầy đã thành thục Quang Tốc Trảm -> nhân QTT_TEACHER_AWAKENED_MULT lên Lĩnh Ngộ học trò.
#   bias dùng khoá trụ cột CẤP 4.
# ===================================================================
QTT_STAGE3_TEACHER_KEYS: frozenset[str] = frozenset({"kiem_than_truyen_nhan", "thuy_than_ton_su"})

_ALL_CLASSES = frozenset({"longsword", "greatsword", "katana", "rapier", "dagger"})

STAGE4_TEACHERS: dict[str, dict] = {
    "kiem_sieu_lao_luyen": {
        "min_level": 60, "npc_key": None, "min_affinity": 0, "tuition": 40000,
        "name": "Kiếm Siêu Lão Luyện", "role": "su_pho",
        "classes": frozenset({"longsword", "greatsword", "katana"}),
        "schools": frozenset({"kiem_than"}),
        "depth": 0.92, "mode": "thuc_chien", "adaptive": False, "bias": ("tu_luc", 0.10),
        "max_stage": 4, "awakened": True, "qtt": True,
        "description": "Một nhát chém là cả bài giảng; dạy bằng cách buộc học trò đứng trước ánh kiếm của mình.",
    },
    "thuy_sieu_an_si": {
        "min_level": 60, "npc_key": None, "min_affinity": 0, "tuition": 40000,
        "name": "Thủy Siêu Ẩn Sĩ", "role": "su_pho",
        "classes": frozenset({"longsword", "rapier", "katana"}),
        "schools": frozenset({"thuy_than"}),
        "depth": 0.92, "mode": "he_thong", "adaptive": True, "bias": ("vo_niem", 0.10),
        "max_stage": 4, "awakened": True, "qtt": True,
        "description": "Đứng yên như mặt nước; dạy học trò đọc dòng chảy ma lực rồi mới cho phép chém.",
    },
    "kiem_sieu_da_luu": {
        "min_level": 70, "npc_key": None, "min_affinity": 0, "tuition": 60000,
        "name": "Kiếm Siêu Phiêu Bạt", "role": "su_pho",
        "classes": _ALL_CLASSES,
        "schools": frozenset({"kiem_than", "thuy_than", "bac_than"}),
        "depth": 0.85, "mode": "ban_nang", "adaptive": False, "bias": ("khat_vong", 0.10),
        "max_stage": 4, "awakened": True, "qtt": True,
        "description": "Đi khắp nơi tìm kẻ đáng chém; không giảng, chỉ để lại cảm giác của một nhát kiếm không ai đỡ nổi.",
    },
}
STAGE4_TEACHER_KEYS: list[str] = list(STAGE4_TEACHERS)


# ===================================================================
# 🧮 HÀM THUẦN
# ===================================================================
def school_title(school_key: str | None) -> str:
    return SCHOOL_TITLES.get(school_key or "", DEFAULT_TITLE)


def _talent_mult(talent_key: str | None) -> float:
    return sp.TALENTS.get(talent_key or sp.DEFAULT_TALENT, sp.TALENTS[sp.DEFAULT_TALENT])["mult"]


def qtt_talent_factor(talent_key: str | None) -> float:
    return _talent_mult(talent_key) ** QTT_TALENT_EXPONENT


def _weighted_factor(effort_shares: dict[str, float] | None, weights: dict[str, float], mean: float) -> float:
    total = sum(v for v in (effort_shares or {}).values() if v and v > 0)
    if total <= 0:
        return 1.0
    return sum(weights.get(k, 0.0) * v for k, v in effort_shares.items() if v and v > 0) / total / mean


def qtt_pillar_factor(effort_shares: dict[str, float] | None) -> float:
    """effort_shares: {pillar: công sức buổi này} (khoá Cấp 3 hoặc Cấp 4, tự chuẩn hoá). Rỗng -> 1.0."""
    return _weighted_factor(effort_shares, QTT_PILLAR_WEIGHT, QTT_PILLAR_WEIGHT_MEAN)


def qtt_instinct_gain(*, talent_key, mode, effort_shares=None, teacher=None,
                      self_train=False, adapt_mult: float = 1.0) -> float:
    """Lĩnh Ngộ QTT cộng thêm sau 1 buổi (Cấp 3, hoặc Cấp 4 nếu chưa thức tỉnh)."""
    g = QTT_INSTINCT_BASE_PER_SESSION * qtt_talent_factor(talent_key)
    g *= QTT_INSTINCT_MODE_MULT.get("self" if self_train else mode, 1.0)
    g *= qtt_pillar_factor(effort_shares)
    if teacher and (teacher.get("qtt") or teacher.get("key") in QTT_STAGE3_TEACHER_KEYS):
        g *= QTT_TEACHER_AWAKENED_MULT
    return g * adapt_mult


def qtt_awakening_chance(instinct: float) -> float:
    span = QTT_AWAKEN_ZONE_END - QTT_AWAKEN_ZONE_START
    return max(0.0, min(1.0, (instinct - QTT_AWAKEN_ZONE_START) / span))


def roll_qtt_awakening(instinct: float, rng=random) -> bool:
    return rng.random() < qtt_awakening_chance(instinct)


def new_qtt_signs(instinct: float, seen: list[int] | None) -> list[tuple[int, str]]:
    """Dấu hiệu MỚI vừa vượt mốc (chưa có trong `seen`); caller tự append mốc vào qtt_signs_seen."""
    seen_set = set(seen or ())
    return [(m, t) for m, t in QTT_INSTINCT_SIGNS if instinct >= m and m not in seen_set]


# ---- Thủy Thần: Lưu + Phản Đòn ----
def luu_gain(talent_key, effort_shares=None, adapt_mult: float = 1.0) -> float:
    g = LUU_BASE_PER_SESSION * (_talent_mult(talent_key) ** LUU_TALENT_EXPONENT)
    return g * _weighted_factor(effort_shares, LUU_PILLAR_WEIGHT, LUU_PHAN_DON_WEIGHT_MEAN) * adapt_mult


def phan_don_gain(talent_key, effort_shares=None, adapt_mult: float = 1.0) -> float:
    g = PHAN_DON_BASE_PER_SESSION * (_talent_mult(talent_key) ** LUU_TALENT_EXPONENT)
    return g * _weighted_factor(effort_shares, PHAN_DON_PILLAR_WEIGHT, LUU_PHAN_DON_WEIGHT_MEAN) * adapt_mult


def add_luu_phan_don(cs: dict, talent_key, effort_shares=None, adapt_mult: float = 1.0) -> dict:
    """Cộng Lưu/Phản Đòn vào cs (chỉ gọi khi lưu phái hiện tại là thuy_than). Trả {'luu': +x, 'phan_don': +y}."""
    a = luu_gain(talent_key, effort_shares, adapt_mult)
    b = phan_don_gain(talent_key, effort_shares, adapt_mult)
    cs["luu_mastery"] = min(SKILL_MASTERY_MAX, float(cs.get("luu_mastery", 0.0)) + a)
    cs["phan_don_mastery"] = min(SKILL_MASTERY_MAX, float(cs.get("phan_don_mastery", 0.0)) + b)
    return {"luu": a, "phan_don": b}


def luu_phan_don_perfect(cs: dict) -> bool:
    return (float(cs.get("luu_mastery", 0.0)) >= LUU_PHAN_DON_REQUIRED
            and float(cs.get("phan_don_mastery", 0.0)) >= LUU_PHAN_DON_REQUIRED)


def new_luu_phan_don_signs(cs: dict, seen: list[str] | None) -> list[tuple[str, str]]:
    """[(id_mốc 'luu40', câu)] — caller append id vào cs['luu_signs_seen'] (list[str])."""
    seen_set = set(seen or ())
    out = []
    for mark, kind, text in LUU_PHAN_DON_SIGNS:
        val = float(cs.get("luu_mastery" if kind == "luu" else "phan_don_mastery", 0.0))
        sid = f"{kind}{mark}"
        if val >= mark and sid not in seen_set:
            out.append((sid, text))
    return out


# ---- Điều kiện lên Siêu Cấp ----
def stage3_xp_full(cs: dict) -> bool:
    return float(cs.get("xp", 0.0)) >= sp.STAGE3_XP_REQUIRED


def school_requirements_met(cs: dict) -> bool:
    """Điều kiện RIÊNG của lưu phái hiện tại (QTT; Thủy Thần thêm Lưu + Phản Đòn hoàn hảo)."""
    req = SCHOOL_REQUIREMENTS.get(cs.get("school") or sp.DEFAULT_SWORD_SCHOOL, {"qtt": True})
    if req.get("qtt") and not cs.get("qtt_awakened"):
        return False
    if req.get("luu_phan_don") and not luu_phan_don_perfect(cs):
        return False
    return True


def can_advance_to_stage4(cs: dict) -> bool:
    """Đường lĩnh ngộ: Cấp 3 + luyện CHÍN lưu phái hiện tại + đủ điều kiện riêng của lưu phái."""
    return cs.get("stage") == 3 and stage3_xp_full(cs) and school_requirements_met(cs)


def is_stuck_at_peak_s3(cs: dict) -> bool:
    """Đủ XP lưu phái nhưng chưa đủ điều kiện Siêu = 'đỉnh Thượng Cấp' (kẹt tới khi lĩnh ngộ)."""
    return cs.get("stage") == 3 and stage3_xp_full(cs) and not school_requirements_met(cs)


def is_super_with_qtt(cs: dict | None) -> bool:
    return bool(cs) and cs.get("stage", 0) >= 4 and bool(cs.get("qtt_awakened"))


def record_super_duel_win(winner_cs: dict, loser_id: int, loser_cs: dict | None) -> bool:
    """Ghi 1 trận thắng đối thủ QTT (chỉ khi đối thủ thật sự Siêu Cấp + QTT và CHƯA được tính).
    Trả True nếu vừa ghi thêm. Winner phải ở Cấp 3 (người đã Siêu thì không cần đường này)."""
    if winner_cs.get("stage") != 3 or not is_super_with_qtt(loser_cs):
        return False
    wins = winner_cs.setdefault("super_duel_wins", [])
    if loser_id in wins:
        return False
    wins.append(loser_id)
    return True


def can_special_promote(cs: dict) -> bool:
    """Đường đặc cách (Eris): Cấp 3 + đã thức tỉnh MPKK + đủ số đối thủ QTT khác nhau bị đánh bại."""
    return (cs.get("stage") == 3 and bool(cs.get("awakened"))
            and len(set(cs.get("super_duel_wins") or ())) >= SUPER_DUEL_WINS_REQUIRED)


def promotion_path(cs: dict) -> str | None:
    """Đường nào đang đủ điều kiện (ưu tiên lĩnh ngộ thật). None = chưa đủ."""
    if can_advance_to_stage4(cs):
        return PATH_AWAKENING
    if can_special_promote(cs):
        return PATH_DUEL_CHAMPION
    return None


def apply_promotion(cs: dict, path: str) -> None:
    """Đặt stage=4, xp=0, log4 rỗng, ghi đường lên Siêu. KHÔNG đụng qtt_awakened (đặc cách vẫn False)."""
    cs["stage"] = 4
    cs["xp"] = 0.0
    cs.setdefault("log4", {})
    cs["promotion_path"] = path


# ---- Quang Tốc Trảm trong chiến đấu ----
def has_quang_toc(cs: dict | None) -> bool:
    """Đã Siêu Cấp VÀ thức tỉnh QTT cho trường phái này (đặc cách chưa thức tỉnh -> False)."""
    return bool(cs) and cs.get("stage", 0) >= 4 and bool(cs.get("qtt_awakened"))


def quang_toc_active(rec: dict | None, equipped_class: str | None = None) -> bool:
    """True nếu người chơi đang dùng được QTT: có trường phái kiếm Siêu Cấp + QTT.
    equipped_class: lớp vũ khí ĐANG cầm (None = không rõ -> chỉ cần BẤT KỲ trường phái đủ điều kiện)."""
    classes = (rec or {}).get("classes") or {}
    if equipped_class is not None:
        return equipped_class in sp.SWORD_PATH_CLASSES and has_quang_toc(classes.get(equipped_class))
    return any(k in sp.SWORD_PATH_CLASSES and has_quang_toc(v) for k, v in classes.items())


def quang_toc_move_mult(rec: dict | None, equipped_class: str | None = None) -> float:
    return QTT_MOVE_SPEED_MULT if quang_toc_active(rec, equipped_class) else 1.0


def quang_toc_mana_ok(mana_now: float, mana_cap: float) -> bool:
    return mana_cap > 0 and mana_now >= mana_cap * QTT_MIN_MANA_PCT


def skill_unlocked(tier_key: str, stage: int) -> bool:
    """Bậc skill `tier_key` đã mở ở cấp kiếm thuật `stage` chưa (tra SKILL_TIER_REQUIRED_STAGE)."""
    return stage >= SKILL_TIER_REQUIRED_STAGE.get(tier_key, 99)


def top_implemented_stage() -> int:
    """Cấp kiếm thuật cao nhất ĐÃ implement (tự tăng khi Cấp 5+ có dữ liệu)."""
    return max((int(s["stage"]) for s in sp.SWORD_PATH_STAGES if s.get("implemented")), default=1)


def can_approve_special(approver_rec: dict | None) -> bool:
    """Người duyệt phải có ít nhất 1 trường phái kiếm đang ở cấp cao nhất hiện có."""
    top = top_implemented_stage()
    classes = (approver_rec or {}).get("classes") or {}
    return any(k in sp.SWORD_PATH_CLASSES and int((v or {}).get("stage", 1)) >= top for k, v in classes.items())
