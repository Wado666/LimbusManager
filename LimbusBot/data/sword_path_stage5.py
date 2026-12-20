"""data/sword_path_stage5.py — CẤP 5 "KIẾM THUẬT VƯƠNG CẤP" (Hình Thái Vương Giả / "Kiếm Vương")

PURE PYTHON (không import discord/config). Hằng số XP của Cấp 5 nằm ở data/sword_path.py
(STAGE5_*), file này chứa phần còn lại: điều kiện Tranh Danh Kiếm Vương, thanh ẩn Phá Khuôn / Dã Tính /
Hợp Lưu, hiệu ứng chiến đấu của Vương Cấp, danh hiệu và các hàm thuần để core gọi.

===================================================================
QUY LUẬT CỦA CẤP 5 (rút ra từ nguyên mẫu — nhân vật chỉ minh hoạ quy luật, KHÔNG thêm nhân vật)
===================================================================
1. Vương Cấp là điểm dừng chân cuối cùng của người phàm xuất chúng (Thánh/Thần tiệm cận quái vật).
   Áp dụng cho MỌI trường phái kiếm (SWORD_PATH_CLASSES), tính THEO TỪNG class_key như Cấp 2/3/4.
2. HẾT BÀI ĐỂ DẠY: lên tới Vương thì sư phụ chỉ biết khoanh tay đứng nhìn. Cấp 5 KHÔNG có thầy NPC
   (STAGE5_TEACHERS rỗng) và không có sư đồ người chơi -> core ép nguồn học = "self" ở Cấp 5.
   Vương Cấp là MỐC CUỐI của hệ thống tập luyện & học hỏi: lên Thánh không còn là chuyện luyện đủ XP.
3. PHÁ KHUÔN: Vương Cấp đòi hỏi phá vỡ mọi lối mòn, ứng biến linh hoạt, không đánh theo dập khuôn
   (nguyên mẫu: thắng nhờ áp thêm tư duy của lưu phái khác). -> thanh ẩn "Phá Khuôn" (pha_khuon) tích từ
   CẤP 4, và LUYỆN ĐÚNG GIÁO ÁN CHUẨN thì tích CHẬM NHẤT (lệch khỏi SCHOOL_IDEALS mới tích nhanh).
4. TRANH DANH: lên Vương KHÔNG bằng XP mà bằng một trận ĐẤU TAY ĐÔI định danh. Hai người Siêu Cấp đã đủ điều
   kiện (ứng viên) đấu nhau, hoặc ứng viên đấu một Kiếm Vương đương nhiệm. "Kẻ chiến thắng có tất cả":
   thắng là được phong ngay (không cần ai duyệt), thua thì không được gì và phải chờ cooldown.
5. DÃ TÍNH: kẻ quá ngoan ngoãn sẽ mất nanh vuốt, mất sự hoang dại và dục vọng -> kẹt mãi ở Vương, mất cơ hội
   lên Thánh. Thanh ẩn "Dã Tính" (da_tinh) tích bằng sinh tử chiến / khát vọng, và TỤT DẦN khi luyện hiền hoà.
6. HỢP LƯU: Thánh Cấp cần áp dụng mọi loại chiến đấu, mọi lưu phái (giống Bắc Thần Lưu). Thanh "Hợp Lưu"
   (hop_luu) đo mức nhập tinh hoa các lưu phái KHÁC vào kiếm của mình; ngay ở Cấp 5 nó đã mượn một phần
   đặc trưng chiến đấu của các lưu phái chưa học.
7. DANH HIỆU: "<Môn phái> Kiếm Vương" (vd "Thủy Thần Lưu Kiếm Vương"), TRỘI HƠN Kiếm Siêu. Các danh hiệu thấp
   hơn không hiện trong Hồn Thư nữa (xử lý bằng s4.HON_THU_STAGE_TITLES[5]).

===================================================================
DỮ LIỆU LƯU THÊM (đã vá core/storage.py::_load_sword_class tương ứng)
===================================================================
record["classes"][class_key] thêm:
    "log5"                 : {pillar_cấp_5: công sức}   — TÁCH khỏi log/log2/log3/log4
    "written5"             : dict | None                 — (dự phòng giáo án Cấp 5; hiện không dùng)
    "pha_khuon"            : float 0..PHA_KHUON_MAX      — tích từ Cấp 4
    "pha_khuon_signs_seen" : list[int]
    "da_tinh"              : float 0..DA_TINH_MAX        — đặt lúc lên Vương (da_tinh_start)
    "da_tinh_signs_seen"   : list[int]                   — dấu hiệu SUY GIẢM đã hiện (tự xoá khi hồi phục)
    "hop_luu"              : float 0..HOP_LUU_MAX
    "hop_luu_signs_seen"   : list[int]
    "king_path"            : "title_match" | None
    "title_match_wins"     : list[int]                   — user_id các đối thủ đã hạ trong trận Tranh Danh
    "title_match_lost_at"  : float | None                — mốc (epoch giây thật) của lần thua Tranh Danh gần nhất
Khi lên Cấp 5: stage=5, xp=0, log..log4 giữ nguyên, log5 rỗng.

===================================================================
CÁCH core/sword_path.py DÙNG
===================================================================
  Mỗi buổi Cấp 4 (effort_shares theo PILLARS_S4, ideal = s4.SCHOOL_IDEALS_S4[school]):
    cs["pha_khuon"] = min(PHA_KHUON_MAX, cs.get("pha_khuon", 0) + s5.pha_khuon_gain(
        talent_key=..., mode=..., effort_shares=..., ideal=..., stage=4, self_train=..., adapt_mult=...))
    signs = s5.new_pha_khuon_signs(cs["pha_khuon"], cs.get("pha_khuon_signs_seen"))  # caller append mốc
  Mỗi buổi Cấp 5 (effort_shares theo PILLARS_S5, ideal = SCHOOL_IDEALS_S5[school], nguồn LUÔN là self):
    pha_khuon_gain(..., stage=5) như trên;  cs["hop_luu"] = min(HOP_LUU_MAX, cs.get("hop_luu", 0) + s5.hop_luu_gain(...))
    cs["da_tinh"] = s5.da_tinh_after_session(cs["da_tinh"], mode=..., effort_shares=..., self_train=True)
    texts, cs["da_tinh_signs_seen"] = s5.da_tinh_fading_signs(cs["da_tinh"], cs.get("da_tinh_signs_seen"))
  Đấu tay đôi PvP thật (KO), người thua/thắng đều gọi:
    s5.record_title_match_win(winner_cs, loser_id, loser_cs, ko=True) -> bool
    s5.record_title_match_loss(loser_cs, time.time())
    if s5.can_title_promote(winner_cs): s5.apply_king_promotion(winner_cs, "title_match")
    cs["da_tinh"] = s5.da_tinh_after_duel(cs["da_tinh"], won=..., opponent_stage=...)   # chỉ khi cs đã Cấp 5
  Chiến đấu: s5.king_combat_modifiers(cs) -> {damage_mult, speed_mult, ...} cộng vào stage3_combat_modifiers().
"""
from __future__ import annotations

from data import sword_path as sp
from data import sword_path_stage3 as s3
from data import sword_path_stage4 as s4

STAGE = 5

# ===================================================================
# 🏷️ DANH HIỆU (Hồn Thư lấy từ s4.HON_THU_STAGE_TITLES[5] = "Kiếm Vương" -> "<Môn phái> Kiếm Vương")
# ===================================================================
KING_TITLE = "Kiếm Vương"
SCHOOL_TITLES_S5: dict[str, str] = {   # tên gọi tắt theo lưu phái (nguyên mẫu có "Bắc Vương")
    "kiem_than": "Kiếm Vương",
    "thuy_than": "Thủy Vương",
    "bac_than": "Bắc Vương",
}


def school_title(school_key: str | None) -> str:
    return SCHOOL_TITLES_S5.get(school_key or "", KING_TITLE)


# ===================================================================
# 🧱 5 TRỤ CỘT CẤP 5 — luyện sau khi đã lên Vương Cấp (KHÔNG có thầy: luôn tự luyện)
# ===================================================================
PILLARS_S5: dict[str, dict[str, str]] = {
    "ung_bien": {"name": "Ứng Biến Vô Khuôn", "hint": "đổi cách đánh theo từng nhịp, để đối thủ không đọc được"},
    "hop_luu":  {"name": "Hợp Lưu",           "hint": "mượn tư duy của lưu phái khác, hoà vào đường kiếm của mình"},
    "sinh_tu":  {"name": "Sinh Tử Chiến",     "hint": "đặt mình vào tuyệt cảnh, đánh như thể chỉ một người sống sót"},
    "da_tinh":  {"name": "Dã Tính",           "hint": "nuôi nanh vuốt: cái hoang dại và dục vọng không chịu yên"},
    "tuyet_ky": {"name": "Tuyệt Kỹ Vương Giả", "hint": "mài đòn mang dấu ấn riêng của chính mình, không còn của lưu phái nào"},
}
PILLAR_KEYS_S5: list[str] = list(PILLARS_S5)

# Hướng đi đúng của từng lưu phái ở Cấp 5 (tổng = 1, ẨN). Dùng cho tốc độ XP (như các cấp trước);
# NGƯỢC LẠI Phá Khuôn thưởng cho việc LỆCH khỏi hướng này (xem pha_khuon_gain).
SCHOOL_IDEALS_S5: dict[str, dict[str, float]] = {
    "kiem_than": {"ung_bien": 0.15, "hop_luu": 0.15, "sinh_tu": 0.25, "da_tinh": 0.25, "tuyet_ky": 0.20},
    "thuy_than": {"ung_bien": 0.25, "hop_luu": 0.20, "sinh_tu": 0.15, "da_tinh": 0.15, "tuyet_ky": 0.25},
    "bac_than":  {"ung_bien": 0.30, "hop_luu": 0.25, "sinh_tu": 0.15, "da_tinh": 0.15, "tuyet_ky": 0.15},
}

# ===================================================================
# 🧑‍🏫 KHÔNG CÓ THẦY Ở CẤP 5 (sư phụ hết bài để dạy)
# ===================================================================
STAGE5_TEACHERS: dict[str, dict] = {}
STAGE5_TEACHER_KEYS: list[str] = []
STAGE5_FORCE_SELF_TRAINING = True    # core: ở Cấp 5 bỏ qua source npc/player, luôn tự luyện (self)

# ===================================================================
# 🔓 PHÁ KHUÔN (ẩn) — tích từ CẤP 4; điều kiện BẮT BUỘC để được Tranh Danh
# ===================================================================
PHA_KHUON_MAX = 100.0
PHA_KHUON_REQUIRED = 70.0               # đạt mức này mới đủ tư cách Tranh Danh
PHA_KHUON_BASE_PER_SESSION = 0.05       # ~1400 buổi tới mức yêu cầu nếu mọi hệ số = 1 (Cấp 4 ~2200 buổi ở tốc độ gốc)
PHA_KHUON_TALENT_EXPONENT = 0.5         # tư duy nhiều hơn tài năng: Quái Kiệt ~1.73x, Vô Tài ~0.77x
# Lối mòn = làm đúng giáo án chuẩn. L1 càng xa hướng đúng càng nhanh: factor = FLOOR + SPAN x dev.
PHA_KHUON_DEV_FLOOR = 0.5               # luyện y hệt giáo án chuẩn -> chỉ còn 0.5x
PHA_KHUON_DEV_SPAN = 1.0                # lệch tối thiểu DEV_FULL_L1 -> 1.5x
PHA_KHUON_DEV_FULL_L1 = 0.8
PHA_KHUON_MODE_MULT: dict[str, float] = {
    "self": 1.15,        # không ai vạch khuôn cho mình
    "he_thong": 0.70,    # giáo án bài bản = khuôn
    "ban_nang": 1.20,
    "thuc_chien": 1.10,
}
# Trụ cột nào gần với "phá khuôn". Khoá Cấp 4 dùng khi đang ở Cấp 4, khoá Cấp 5 khi đã Vương.
PHA_KHUON_PILLAR_WEIGHT_S4: dict[str, float] = {
    "vo_niem": 0.8, "khat_vong": 0.5, "luu_phai": 0.5, "toc_do": 0.4, "tu_luc": 0.4,
}
PHA_KHUON_PILLAR_WEIGHT_S5: dict[str, float] = {
    "ung_bien": 1.0, "hop_luu": 0.7, "tuyet_ky": 0.5, "sinh_tu": 0.5, "da_tinh": 0.4,
}
PHA_KHUON_SIGNS: list[tuple[int, str]] = [
    (30, "Bạn bắt gặp mình sắp vung một đường kiếm đúng như giáo án — và lần đầu tiên, bạn cố tình chém sai nó. Lạ thay, nhát sai ấy lại hiệu quả."),
    (55, "Những đường kiếm từng là chân lý giờ chỉ còn là vật liệu. Bạn đã bắt đầu tháo chúng ra rồi ghép lại theo cách chưa ai dạy."),
    (80, "Đối thủ trong đầu bạn không còn đọc được nhịp nào nữa — vì chính bạn cũng không biết nhát kế tiếp sẽ là gì."),
]

# ===================================================================
# ⚔️ TRANH DANH KIẾM VƯƠNG — đường lên Vương Cấp DUY NHẤT
# ===================================================================
# Ứng viên (is_title_candidate): Cấp 4 + luyện chín Siêu Cấp (STAGE4_XP_REQUIRED) + ĐÃ thức tỉnh Quang Tốc Trảm
# + Phá Khuôn >= PHA_KHUON_REQUIRED. (Siêu Cấp "đặc cách" chưa có QTT thì chưa đủ tư cách.)
TITLE_MATCH_OPPONENT_KINDS: tuple[str, ...] = ("candidate", "king")   # đấu ứng viên khác HOẶC Kiếm Vương đương nhiệm
TITLE_MATCH_WINS_REQUIRED = 1            # "kẻ chiến thắng có tất cả": một trận là đủ
TITLE_MATCH_KO_ONLY = True               # chỉ tính KO thật; đầu hàng KHÔNG tính
TITLE_MATCH_REQUIRE_APPROVAL = False     # đấu thắng là được phong ngay, không cần ai duyệt
TITLE_MATCH_LOSS_COOLDOWN_WORLD_DAYS = 30.0   # thua phải chờ ngần này ngày thế giới mới được thách đấu lại
# ⚠️ Chống thông đồng/tài khoản phụ: chỉ tính đối thủ KHÁC NHAU (user_id), đối thủ phải thật sự là ứng viên hoặc
# Vương, và core chỉ gọi record_title_match_win() cho đấu tay đôi PvP thật (không dummy/quái).
# ⚙️ Giới hạn số ghế Vương mỗi lưu phái/server (vương cấp "đếm trên đầu ngón tay"). None = không giới hạn.
KING_SEATS_PER_SCHOOL: int | None = None

# ===================================================================
# 🐺 DÃ TÍNH (ẩn) — nanh vuốt của kẻ cầu thăng tiến; tụt khi luyện hiền hoà
# ===================================================================
DA_TINH_MAX = 100.0
DA_TINH_START_MIN, DA_TINH_START_MAX = 30.0, 80.0
DA_TINH_START_DEFAULT = 60.0
DA_TINH_START_BASE, DA_TINH_START_PER_SHARE = 30.0, 200.0   # start = 30 + 200 x tỉ lệ "khat_vong" trong log4 (kẹp 30..80)
DA_TINH_BASE_GAIN_PER_SESSION = 0.06
DA_TINH_DECAY_PER_SESSION = 0.04         # luyện thuần hiền hoà (trụ cột chẳng chạm Dã Tính/Sinh Tử) -> tụt dần
DA_TINH_MODE_MULT: dict[str, float] = {"self": 1.00, "thuc_chien": 1.25, "ban_nang": 1.10, "he_thong": 0.70}
DA_TINH_PILLAR_WEIGHT: dict[str, float] = {
    "da_tinh": 1.0, "sinh_tu": 0.8, "ung_bien": 0.3, "tuyet_ky": 0.3, "hop_luu": 0.1,
}
# Va chạm thật nhóm lại lửa: (thắng, đối thủ cùng tầm Vương+) / (thắng, đối thủ thấp hơn) / (thua).
DA_TINH_DUEL_WIN_VS_PEER = 1.5
DA_TINH_DUEL_WIN_VS_LOWER = 0.3
DA_TINH_DUEL_LOSS = 1.0
# Dấu hiệu SUY GIẢM (mốc giảm dần, mỗi mốc 1 lần, KHÔNG hiện số). Hồi phục quá mốc + margin thì được hiện lại.
DA_TINH_FADING_SIGNS: list[tuple[int, str]] = [
    (40, "Đã lâu bạn không còn thấy máu sôi khi cầm kiếm. Mọi trận đấu giờ giống một bài tập được thực hiện đúng quy củ."),
    (20, "Thanh kiếm chỉ còn là một công cụ. Cái đói khát muốn vượt lên tất cả, bạn không nhớ nó đã tắt từ lúc nào."),
]
DA_TINH_SIGN_RESET_MARGIN = 10.0

# ===================================================================
# 🌐 HỢP LƯU (ẩn) — nhập tinh hoa các lưu phái khác (tư duy Bắc Thần Lưu)
# ===================================================================
HOP_LUU_MAX = 100.0
HOP_LUU_BASE_PER_SESSION = 0.10          # ~1000 buổi nếu hệ số = 1
HOP_LUU_TALENT_EXPONENT = 0.6
HOP_LUU_PILLAR_WEIGHT: dict[str, float] = {
    "hop_luu": 1.0, "ung_bien": 0.5, "sinh_tu": 0.3, "tuyet_ky": 0.2, "da_tinh": 0.1,
}
HOP_LUU_SIGNS: list[tuple[int, str]] = [
    (35, "Bạn chợt thấy nhịp bước của một lưu phái chưa từng học nằm ngay trong đường kiếm của mình, như thể nó vốn ở đó."),
    (70, "Ranh giới giữa các lưu phái nhoè đi. Thế thủ, thế công, ứng biến — chỉ còn là những mặt của cùng một thanh kiếm."),
]
# Mượn đặc trưng các lưu phái CHƯA học (s3.SCHOOL_TRAITS) với tỉ lệ = HOP_LUU_BORROW_MAX_SHARE x hop_luu/100.
HOP_LUU_BORROW_MAX_SHARE = 0.5

# ===================================================================
# ⚡ HIỆU ỨNG VƯƠNG CẤP TRONG CHIẾN ĐẤU (cộng thêm; khoá stat khớp core stage3_combat_modifiers)
# ===================================================================
KING_BASE_TRAITS: dict[str, float] = {"damage_mult": 0.04, "speed_mult": 0.04}

# ===================================================================
# 🏅 ĐẶC QUYỀN XÃ HỘI (cờ data — hệ khác tự đọc)
# ===================================================================
STAGE_QUALIFICATIONS: dict[int, tuple[str, ...]] = {
    # magic_sword_grant: nguyên mẫu — người ở cấp cao hơn trao Ma Kiếm cho tân Vương (⚙️ chưa gắn data/weapons.py).
    5: ("sword_king_title", "magic_sword_grant"),
}

# ===================================================================
# 🔭 TIỀN ĐỀ CẤP 6 "THÁNH CẤP" — ⚙️ BẢN NHÁP, Cấp 6 CHƯA implement (chỉnh khi làm Cấp 6)
#   Nguyên mẫu: lên Thánh phải tự tay hạ một Thánh/Vương khác "giống y hệt mình ở mọi lưu phái", và cần ám ảnh
#   điên cuồng + khát khao cháy bỏng + tài năng vượt ranh giới người phàm.
# ===================================================================
SAINT_MIN_DA_TINH = 70.0
SAINT_MIN_HOP_LUU = 100.0
SAINT_MIN_TALENT_MULT = 2.2              # Thiên Tài trở lên
SAINT_DUEL_OPPONENT_MIN_STAGE = 5
SAINT_OPPONENT_MUST_KNOW_ALL_SCHOOLS = True


# ===================================================================
# 🧮 HÀM THUẦN
# ===================================================================
def _talent_mult(talent_key: str | None) -> float:
    return sp.TALENTS.get(talent_key or sp.DEFAULT_TALENT, sp.TALENTS[sp.DEFAULT_TALENT])["mult"]


def _weighted_factor(effort_shares: dict[str, float] | None, weights: dict[str, float]) -> float:
    """Trung bình có trọng số của công sức, chuẩn hoá theo trung bình các trọng số -> ~1 khi rải đều. Rỗng -> 1.0."""
    total = sum(v for v in (effort_shares or {}).values() if v and v > 0)
    if total <= 0 or not weights:
        return 1.0
    mean = sum(weights.values()) / len(weights)
    return sum(weights.get(k, 0.0) * v for k, v in effort_shares.items() if v and v > 0) / total / mean


def _l1_deviation(effort_shares: dict[str, float] | None, ideal: dict[str, float] | None) -> float | None:
    """L1 giữa công sức (đã chuẩn hoá) và hướng đúng. None nếu thiếu dữ liệu."""
    total = sum(v for v in (effort_shares or {}).values() if v and v > 0)
    if total <= 0 or not ideal:
        return None
    keys = set(ideal) | {k for k, v in effort_shares.items() if v and v > 0}
    return sum(abs((effort_shares.get(k, 0.0) or 0.0) / total - ideal.get(k, 0.0)) for k in keys)


# ---- Phá Khuôn ----
def pha_khuon_gain(*, talent_key, mode, effort_shares=None, ideal=None, stage: int = 4,
                   self_train: bool = False, adapt_mult: float = 1.0) -> float:
    """Phá Khuôn cộng thêm sau 1 buổi Cấp 4 hoặc Cấp 5. effort_shares/ideal dùng khoá ĐÚNG CẤP đang luyện."""
    g = PHA_KHUON_BASE_PER_SESSION * _talent_mult(talent_key) ** PHA_KHUON_TALENT_EXPONENT
    g *= PHA_KHUON_MODE_MULT.get("self" if self_train else mode, 1.0)
    weights = PHA_KHUON_PILLAR_WEIGHT_S5 if stage >= 5 else PHA_KHUON_PILLAR_WEIGHT_S4
    g *= _weighted_factor(effort_shares, weights)
    dev = _l1_deviation(effort_shares, ideal)
    if dev is not None:
        g *= PHA_KHUON_DEV_FLOOR + PHA_KHUON_DEV_SPAN * min(1.0, dev / PHA_KHUON_DEV_FULL_L1)
    return g * adapt_mult


def new_pha_khuon_signs(value: float, seen: list[int] | None) -> list[tuple[int, str]]:
    seen_set = set(seen or ())
    return [(m, t) for m, t in PHA_KHUON_SIGNS if value >= m and m not in seen_set]


def pha_khuon_ok(cs: dict) -> bool:
    return float(cs.get("pha_khuon", 0.0)) >= PHA_KHUON_REQUIRED


# ---- Điều kiện / Tranh Danh ----
def stage4_xp_full(cs: dict) -> bool:
    return float(cs.get("xp", 0.0)) >= sp.STAGE4_XP_REQUIRED


def stage5_xp_full(cs: dict) -> bool:
    return float(cs.get("xp", 0.0)) >= sp.STAGE5_XP_REQUIRED


def is_king(cs: dict | None) -> bool:
    return bool(cs) and int(cs.get("stage", 0)) >= 5


def title_match_blockers(cs: dict) -> list[str]:
    """Các điều kiện CÒN THIẾU để làm ứng viên: 'stage' | 'xp' | 'qtt' | 'pha_khuon'. Rỗng = đủ tư cách.
    (Chỉ để core dựng gợi ý mơ hồ — KHÔNG hiện con số cho người chơi.)"""
    if cs.get("stage") != 4:
        return ["stage"]
    out = []
    if not stage4_xp_full(cs):
        out.append("xp")
    if not s4.has_quang_toc(cs):
        out.append("qtt")
    if not pha_khuon_ok(cs):
        out.append("pha_khuon")
    return out


def is_title_candidate(cs: dict | None) -> bool:
    return bool(cs) and not title_match_blockers(cs)


def is_stuck_at_peak_s4(cs: dict) -> bool:
    """Đã luyện chín Siêu Cấp nhưng chưa đủ tư cách Tranh Danh (thiếu QTT hoặc Phá Khuôn) = 'đỉnh Siêu Cấp'."""
    return cs.get("stage") == 4 and stage4_xp_full(cs) and not is_title_candidate(cs)


def is_valid_title_opponent(cs: dict | None) -> bool:
    return is_title_candidate(cs) or is_king(cs)


def king_seat_available(current_kings_in_school: int) -> bool:
    return KING_SEATS_PER_SCHOOL is None or current_kings_in_school < KING_SEATS_PER_SCHOOL


def can_challenge(cs: dict, now: float, cooldown: float = TITLE_MATCH_LOSS_COOLDOWN_WORLD_DAYS) -> bool:
    """Ứng viên và không đang trong cooldown sau lần thua gần nhất. `now`/`cooldown` cùng đơn vị do caller chọn
    (core/sword_path.py dùng epoch giây thật + game_time.real_seconds_for_server_days)."""
    if not is_title_candidate(cs):
        return False
    lost = cs.get("title_match_lost_at")
    return lost is None or (now - float(lost)) >= cooldown


def record_title_match_win(winner_cs: dict, loser_id: int, loser_cs: dict | None, *, ko: bool = True) -> bool:
    """Ghi 1 trận Tranh Danh thắng. True nếu vừa ghi thêm. Winner phải là ứng viên; loser phải là ứng viên/Vương
    và CHƯA được tính; chỉ KO thật (đầu hàng không tính)."""
    if TITLE_MATCH_KO_ONLY and not ko:
        return False
    if not is_title_candidate(winner_cs) or not is_valid_title_opponent(loser_cs):
        return False
    wins = winner_cs.setdefault("title_match_wins", [])
    if loser_id in wins:
        return False
    wins.append(loser_id)
    return True


def record_title_match_loss(cs: dict, now: float) -> None:
    """Người thua Tranh Danh (ứng viên): đặt mốc cooldown. Vương đương nhiệm thua thì KHÔNG mất danh hiệu."""
    if not is_king(cs):
        cs["title_match_lost_at"] = float(now)


def can_title_promote(cs: dict) -> bool:
    return is_title_candidate(cs) and len(set(cs.get("title_match_wins") or ())) >= TITLE_MATCH_WINS_REQUIRED


def da_tinh_start(cs: dict) -> float:
    """Dã Tính lúc lên Vương: theo tỉ lệ công sức 'khat_vong' đã luyện ở Cấp 4 (log4)."""
    log4 = cs.get("log4") or {}
    total = sum(v for v in log4.values() if v and v > 0)
    if total <= 0:
        return DA_TINH_START_DEFAULT
    share = float(log4.get("khat_vong", 0.0)) / total
    return max(DA_TINH_START_MIN, min(DA_TINH_START_MAX, DA_TINH_START_BASE + DA_TINH_START_PER_SHARE * share))


def apply_king_promotion(cs: dict, path: str = "title_match") -> None:
    """stage=5, xp=0, log5 rỗng, đặt Dã Tính khởi điểm. KHÔNG đụng pha_khuon/qtt_awakened/log cũ."""
    cs["stage"] = 5
    cs["xp"] = 0.0
    cs.setdefault("log5", {})
    cs["king_path"] = path
    cs["da_tinh"] = da_tinh_start(cs)
    cs.setdefault("hop_luu", 0.0)
    cs["title_match_lost_at"] = None


# ---- Dã Tính ----
def da_tinh_after_session(current: float, *, mode, effort_shares=None, self_train: bool = False) -> float:
    gain = DA_TINH_BASE_GAIN_PER_SESSION * DA_TINH_MODE_MULT.get("self" if self_train else mode, 1.0)
    gain *= _weighted_factor(effort_shares, DA_TINH_PILLAR_WEIGHT)
    return max(0.0, min(DA_TINH_MAX, float(current) + gain - DA_TINH_DECAY_PER_SESSION))


def da_tinh_after_duel(current: float, *, won: bool, opponent_stage: int) -> float:
    if won:
        bonus = DA_TINH_DUEL_WIN_VS_PEER if opponent_stage >= STAGE else DA_TINH_DUEL_WIN_VS_LOWER
    else:
        bonus = DA_TINH_DUEL_LOSS
    return max(0.0, min(DA_TINH_MAX, float(current) + bonus))


def da_tinh_fading_signs(value: float, seen: list[int] | None) -> tuple[list[str], list[int]]:
    """(các câu MỚI vừa tụt qua mốc, danh sách seen đã cập nhật). Mốc nào đã hồi phục quá mốc + margin thì bị
    xoá khỏi seen để lần tụt sau hiện lại. Caller gán lại cs['da_tinh_signs_seen']."""
    seen_set = set(seen or ())
    kept = [m for m in seen_set if value <= m + DA_TINH_SIGN_RESET_MARGIN]
    fired = [(m, t) for m, t in DA_TINH_FADING_SIGNS if value <= m and m not in kept]
    return [t for _, t in fired], sorted(set(kept) | {m for m, _ in fired}, reverse=True)


# ---- Hợp Lưu ----
def hop_luu_gain(*, talent_key, effort_shares=None, adapt_mult: float = 1.0) -> float:
    g = HOP_LUU_BASE_PER_SESSION * _talent_mult(talent_key) ** HOP_LUU_TALENT_EXPONENT
    return g * _weighted_factor(effort_shares, HOP_LUU_PILLAR_WEIGHT) * adapt_mult


def new_hop_luu_signs(value: float, seen: list[int] | None) -> list[tuple[int, str]]:
    seen_set = set(seen or ())
    return [(m, t) for m, t in HOP_LUU_SIGNS if value >= m and m not in seen_set]


def known_schools(cs: dict) -> set[str]:
    """Lưu phái đã học/đang theo: schools_mastered + lưu phái hiện tại."""
    out = set(cs.get("schools_mastered") or ())
    out.add(cs.get("school") or sp.DEFAULT_SWORD_SCHOOL)
    return out


def king_combat_modifiers(cs: dict | None) -> dict[str, float]:
    """Cộng thêm cho Vương Cấp: KING_BASE_TRAITS + phần MƯỢN đặc trưng các lưu phái CHƯA học theo Hợp Lưu.
    Chưa Cấp 5 -> {}. (Lưu phái đã học đã được core tính qua stage3_combat_modifiers — không cộng lại ở đây.)"""
    if not is_king(cs):
        return {}
    mods = dict(KING_BASE_TRAITS)
    share = HOP_LUU_BORROW_MAX_SHARE * max(0.0, min(HOP_LUU_MAX, float(cs.get("hop_luu", 0.0)))) / HOP_LUU_MAX
    if share > 0:
        known = known_schools(cs)
        for school, traits in s3.SCHOOL_TRAITS.items():
            if school in known:
                continue
            for stat, v in traits.items():
                mods[stat] = mods.get(stat, 0.0) + v * share
    return mods


# ---- Tiền đề Cấp 6 (bản nháp) ----
def saint_trial_blockers(cs: dict, talent_key: str | None) -> list[str]:
    """⚙️ Cấp 6 chưa implement: các điều kiện còn thiếu để được thách đấu Thánh. Rỗng = đủ."""
    if cs.get("stage") != 5:
        return ["stage"]
    out = []
    if not stage5_xp_full(cs):
        out.append("xp")
    if float(cs.get("da_tinh", 0.0)) < SAINT_MIN_DA_TINH:
        out.append("da_tinh")
    if float(cs.get("hop_luu", 0.0)) < SAINT_MIN_HOP_LUU:
        out.append("hop_luu")
    if _talent_mult(talent_key) < SAINT_MIN_TALENT_MULT:
        out.append("talent")
    return out
