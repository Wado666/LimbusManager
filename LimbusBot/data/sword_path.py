"""data/sword_path.py  (GIÁO ÁN SINH RA TỪ CÔNG SỨC, KHÔNG CÒN DANH MỤC CHỌN SẴN)

CON ĐƯỜNG KIẾM SĨ — 7 CẤP ĐỘ. Cấp 1~6 đã có dữ liệu; Cấp 7 vẫn để khung mở rộng.

⚠️ CHỈ LÀ DATA (KHÔNG import discord, KHÔNG import config). Logic ở core/sword_path.py.

===================================================================
GIÁO ÁN LÀ GÌ? (đổi hẳn so với v1)
===================================================================
Không có "menu giáo án" do hệ thống phát. Một giáo án là KINH NGHIỆM ĐÃ ĐÚC KẾT của một
người đi trước, gồm 4 thứ:

    emphasis  — trọng tâm luyện: phân bổ công sức lên 4 TRỤ CỘT nhập môn (PILLARS).
    depth     — độ chín (0..1): người viết đã bỏ bao nhiêu công sức (số buổi luyện) và
                đã đạt Thông Thạo bao nhiêu ở đúng trường phái này.
    mode      — cách truyền đạt (bài bản / bản năng / thực chiến). Giáo án mang "giọng"
                của người viết: người thiên Lý Trí viết ra giáo án bài bản, người thiên
                Trực Giác viết ra giáo án bản năng.
    adaptive  — người viết có đủ trải nghiệm để nhìn học trò mà chỉnh cách dạy hay không.

"ĐÚNG HƯỚNG" = emphasis khớp với HƯỚNG ĐI của trường phái (SCHOOL_IDEAL). Người chơi KHÔNG
được cho biết con số này; chỉ tự cảm nhận qua nhận xét/gợi ý mơ hồ (core: analyze()["hint"]).

Ba nguồn giáo án:
    1. TỰ LUYỆN   — giáo án chính là lịch sử luyện tập THẬT của mình (log). Đi đúng hướng
                    hay không tuỳ mình tự mò; độ chín tăng CHẬM theo công sức của chính mình.
    2. THẦY NPC   — sư phụ/gia sư có kinh nghiệm sẵn (TEACHERS) nhưng có "giọng" dạy riêng,
                    và chỉ thật sự vững ở những trường phái họ từng luyện.
    3. NGƯỜI CHƠI ĐI TRƯỚC — người đã luyện đủ có thể "đúc kết" giáo án từ log của mình rồi
                    truyền lại. Giáo án tốt/dở đúng bằng công sức và hướng đi thật của người viết.

Mỗi buổi luyện có thầy/người đi trước: công sức của học trò được rải theo emphasis của giáo án
(học trò làm theo). Buổi tự luyện: tự chọn 1 trụ cột để dồn công sức. Cả hai đều ghi vào log
của học trò -> sau này chính họ có thể đúc kết giáo án từ những gì đã thật sự luyện.

===================================================================
CÔNG THỨC
===================================================================
    direction = clamp((1 - 0.5 x L1(emphasis, ideal) - DIRECTION_FLOOR) / (1 - DIRECTION_FLOOR))
    depth_eff = DEPTH_FLOOR + (1 - DEPTH_FLOOR) x depth
    mode_fit  = MODE_FIT[mode][kiểu_học]     (adaptive -> tối thiểu ADAPTIVE_MODE_FLOOR)
    fit       = direction x depth_eff x mode_fit                 (0..1)

    tốc độ = talent_effective(thiên_phú, fit) x (CURRICULUM_FLOOR + CURRICULUM_SPAN x fit)

    Thiên phú CAO chỉ phát sáng khi fit cao ("tài năng đặt nhầm chỗ" nếu fit thấp).
    Thiên phú THẤP luôn kéo tốc độ xuống nhưng fit cao vẫn cho lên đều.
    Tự luyện: depth ban đầu ~0 nên rất khó lên thông thạo, càng cày càng khá.
"""

# ===================================================================
# 🗡️ TRƯỜNG PHÁI THUỘC CON ĐƯỜNG KIẾM THUẬT (class_key của data/weapons.py::WEAPON_CLASSES)
# ===================================================================
SWORD_PATH_CLASSES: frozenset[str] = frozenset({
    "longsword", "greatsword", "katana", "rapier", "dagger",
})

# ===================================================================
# 🪜 7 CẤP ĐỘ
# ===================================================================
SWORD_PATH_STAGE_COUNT = 7
STAGE1_XP_REQUIRED = 1200.0
STAGE1_BASE_XP_PER_SESSION = 20.0
# EXP Thông Thạo Vũ Khí cộng kèm MỖI buổi luyện (TRƯỚC khi hook trong
# core/equipment.py::gain_weapon_mastery_exp() nhân tốc độ). Đặt 0 để tắt.
STAGE1_MASTERY_EXP_PER_SESSION = 12
# ---- CẤP 2 "Kiếm Thuật Trung Cấp" (chi tiết trụ cột/Ma Pháp Kiếm Kỹ: data/sword_path_stage2.py) ----
STAGE2_XP_REQUIRED = 6000.0            # điểm để "luyện chín" Trung Cấp (chưa đủ để lên Cấp 3 — còn phải thức tỉnh MPKK)
STAGE2_BASE_XP_PER_SESSION = 25.0
STAGE2_MASTERY_EXP_PER_SESSION = 18    # EXP Thông Thạo cộng kèm mỗi buổi Cấp 2 (Cấp 1 = 12)
# ---- CẤP 3 "Kiếm Thuật Thượng Cấp" (data/sword_path_stage3.py) ----
STAGE3_XP_REQUIRED = 3300.0
STAGE3_BASE_XP_PER_SESSION = 3.0   # ~1100 buổi/lưu phái (Bình Thường); 1 buổi/ngày server ≈ 3 năm server
STAGE3_MASTERY_EXP_PER_SESSION = 24
# ---- CẤP 4 "Kiếm Thuật Siêu Cấp" (data/sword_path_stage4.py) ----
# XP Cấp 4 = thanh tiến độ "luyện chín Siêu Cấp"; luyện chín CHƯA đủ lên Cấp 5 (còn QTT + Phá Khuôn + Tranh Danh).
STAGE4_XP_REQUIRED = 6600.0            # gấp đôi Cấp 3 (khó hơn, đúng tinh thần nguyên tác)
STAGE4_BASE_XP_PER_SESSION = 3.0       # ngang Cấp 3 hiện tại
STAGE4_MASTERY_EXP_PER_SESSION = 30    # EXP Thông Thạo cộng kèm mỗi buổi Cấp 4 (Cấp 3 = 24)
# Một buổi luyện thường mỗi ngày thế giới; core/game_time.py đổi sang thời gian thật.
# ---- CẤP 5 "Kiếm Thuật Vương Cấp" (data/sword_path_stage5.py) ----
# Lên Vương bằng trận Tranh Danh, KHÔNG bằng XP. XP Cấp 5 = thanh "Vương Đạo viên mãn", là tiền đề để thách đấu lên Cấp 6.
# Cấp 5 không có thầy (sư phụ hết bài dạy) -> chỉ tự luyện. ⚙️ 9900 = 1.5 x Cấp 4; chỉnh tuỳ nhịp game.
STAGE5_XP_REQUIRED = 9900.0
STAGE5_BASE_XP_PER_SESSION = 3.0       # ngang Cấp 3/4
STAGE5_MASTERY_EXP_PER_SESSION = 36    # EXP Thông Thạo cộng kèm mỗi buổi Cấp 5 (Cấp 4 = 30)
# ---- CẤP 6 "Kiếm Thuật Thánh Cấp" (data/sword_path_stage6.py) ----
# Lên Thánh bằng Thử Thánh (đánh bại Vương đủ lưu phái / Thánh), không bằng XP. KHÔNG có thầy/giáo án: chỉ tự luyện,
# hệ số mỗi buổi CAO (Kiếm Vương). XP Cấp 6 = "Thánh Đạo viên mãn". ⚙️ 19800 = 2 x Cấp 5; chỉnh tuỳ nhịp game.
STAGE6_XP_REQUIRED = 19800.0
STAGE6_BASE_XP_PER_SESSION = 10.0      # Cấp 3/4/5 = 3.0
STAGE6_MASTERY_EXP_PER_SESSION = 42    # Cấp 5 = 36
# ---- CẤP 7 "Kiếm Thuật Thần Cấp" (data/sword_path_stage7.py) ----
# KHÔNG có thanh XP: lên thần = chiếm một GHẾ của lưu phái (nhận ngôi / lễ kế vị / tranh danh / nhường danh hiệu).
STAGE7_MASTERY_EXP_PER_SESSION = 48    # Cấp 6 = 42 (thần vẫn tự luyện như Thánh)
TRAIN_COOLDOWN_SERVER_DAYS = 8 * 4.5 / 86400   # = 8 GIÂY THẬT giữa các buổi luyện (TIME_SCALE=4.5, core/game_time.py). Đổi TIME_SCALE thì sửa số 4.5 này cho khớp.

SWORD_PATH_STAGES: list[dict] = [
    {
        "stage": 1, "key": "so_cap", "name": "Kiếm Thuật Sơ Cấp", "form_name": "Hình Thái Nhập Môn",
        "implemented": True, "xp_required": STAGE1_XP_REQUIRED,
        "description": (
            "Chưa có gì phức tạp: rèn thể lực, làm quen vũ khí, học các bài quyền cơ bản và "
            "cách di chuyển bước chân theo chỉ dẫn của thầy. Bài tập nền tảng mà bất kỳ kiếm "
            "sĩ nào cũng phải trải qua lúc mới bắt đầu."
        ),
    },
    {
        "stage": 2, "key": "trung_cap", "name": "Kiếm Thuật Trung Cấp", "form_name": "Hình Thái Thành Thục",
        "implemented": True, "xp_required": STAGE2_XP_REQUIRED,
        "description": (
            "Đủ lông đủ cánh: chuỗi đòn liên hoàn, đọc thế địch, giao đấu thật. Đủ tư cách xin vào "
            "đội kỵ sĩ hoàng gia hoặc đi làm mạo hiểm giả. Nhưng đây cũng là ranh giới nghiệt ngã: "
            "không thức tỉnh được Ma Pháp Kiếm Kỹ thì mãi mãi dừng ở Trung Cấp."
        ),
    },
    {
        "stage": 3, "key": "thuong_cap", "name": "Kiếm Thuật Thượng Cấp", "form_name": "Hình Thái Ma Kiếm",
        "implemented": True, "xp_required": STAGE3_XP_REQUIRED,
        "description": (
            "Ma lực đã bao bọc cơ thể và được vận dụng trong thực chiến. Chọn một lưu phái: "
            "Kiếm Thần, Thủy Thần hoặc Bắc Thần; luyện chuyên sâu để mở các tuyệt kỹ thượng cấp."
        ),
    },
    {
        "stage": 4, "key": "sieu_cap", "name": "Kiếm Thuật Siêu Cấp", "form_name": "Hình Thái Siêu Việt",
        "implemented": True, "xp_required": STAGE4_XP_REQUIRED,
        "description": (
            "Không chỉ là dùng được Ma Pháp Kiếm Kỹ: phải lĩnh ngộ và thi triển thành thục tuyệt kỹ tối thượng "
            "của lưu phái. Kiếm Thần Lưu có Quang Tốc Trảm — dồn toàn bộ ma lực vào một nhát chém nhanh như ánh "
            "sáng, xoá gần hết khoảng cách; Thủy Thần Lưu còn phải hoàn hảo cả Lưu lẫn Phản Đòn. Cũng có kẻ được "
            "phong Siêu Cấp bằng cách đánh bại những người đã thành thục Quang Tốc Trảm."
        ),
    },
    {
        "stage": 5, "key": "vuong_cap", "name": "Kiếm Thuật Vương Cấp", "form_name": "Hình Thái Vương Giả",
        "implemented": True, "xp_required": STAGE5_XP_REQUIRED,
        "description": (
            "Điểm dừng chân cuối cùng của người phàm xuất chúng — đếm trên đầu ngón tay. Sư phụ hết bài để dạy; "
            "chỉ còn tự mình phá vỡ mọi lối mòn, ứng biến vô khuôn. Lên Vương không bằng luyện đủ mà bằng một trận "
            "Tranh Danh: kẻ thắng có tất cả. Danh hiệu \"<Môn phái> Kiếm Vương\" trội hơn mọi danh hiệu thấp hơn. "
            "Kẻ quá ngoan ngoãn sẽ mất nanh vuốt và kẹt mãi ở đây."
        ),
    },
    {
        "stage": 6, "key": "thanh_cap", "name": "Kiếm Thuật Thánh Cấp", "form_name": "Hình Thái Thánh Giả",
        "implemented": True, "xp_required": STAGE6_XP_REQUIRED,
        "description": (
            "Quái vật chạm ngưỡng thần: mỗi lưu phái chưa tới 5 người. Không còn giáo trình nào đưa bạn lên được — chỉ "
            "tự luyện, và mỗi lưu phái lên Thánh một kiểu khác nhau: Kiếm Thần nâng Quang Tử Kiếm tới không sơ hở, "
            "Thủy Thần lĩnh ngộ Ngũ Bí Kỹ, Bắc Thần làm chủ mọi thủ đoạn. Lên Thánh bằng Thử Thánh: hạ một Vương "
            "giống y hệt mình ở mọi lưu phái. Danh hiệu \"<Môn phái> Kiếm Thánh\" trội hơn Kiếm Vương và Kiếm Siêu."
        ),
    },
    {
        "stage": 7, "key": "than_cap", "name": "Kiếm Thuật Thần Cấp", "form_name": "Hình Thái Thần Giả",
        "implemented": True, "xp_required": None,
        "description": (
            "Đỉnh cao tối thượng: chức danh thần gắn liền với lưu phái. Kiếm Thần Lưu theo luật cá lớn nuốt cá bé "
            "(chưa có thần thì Kiếm Thánh lên Thánh sớm nhất ngồi ngai, có rồi thì phải hạ thần đương nhiệm). Thủy Thần Lưu "
            "bài bản: lĩnh ngộ ít nhất 3/5 Ngũ Bí Kỹ rồi chờ lễ kế vị khi thần qua đời hoặc truyền ngôi. Bắc Thần Lưu dị biệt: "
            "nhiều thần cùng lúc (Đệ Nhất, Đệ Nhị, Đệ Tam), nhường danh hiệu hoặc tranh danh đều được. Danh hiệu "
            "\"<Môn phái> Kiếm Thần\" trội hơn mọi danh hiệu thấp hơn trong Hồn Thư."
        ),
    },
    *[
        {"stage": n, "key": None, "name": None, "form_name": None,
         "implemented": False, "xp_required": None, "description": None}
        for n in range(8, SWORD_PATH_STAGE_COUNT + 1)
    ],
]

SWORD_SCHOOLS: dict[str, dict[str, str]] = {
    "kiem_than": {
        "name": "Kiếm Thần Lưu",
        "description": "Áp sát và dồn sức vào những đường kiếm quyết đoán.",
    },
    "thuy_than": {
        "name": "Thủy Thần Lưu",
        "description": "Đọc nhịp giao tranh, chuyển thủ thành công và phản kích.",
    },
    "bac_than": {
        "name": "Bắc Thần Lưu",
        "description": "Ứng biến, đánh lạc hướng và tận dụng sơ hở.",
    },
}
DEFAULT_SWORD_SCHOOL = "kiem_than"
SWORD_SCHOOL_KEYS = tuple(SWORD_SCHOOLS)


def get_stage(stage: int) -> dict | None:
    for s in SWORD_PATH_STAGES:
        if s["stage"] == stage:
            return s
    return None


# ===================================================================
# 🧱 4 TRỤ CỘT NHẬP MÔN (khớp mô tả Cấp 1)
# ===================================================================
PILLARS: dict[str, dict] = {
    "the_luc":   {"name": "Thể Lực",           "hint": "sức bền và sức mạnh cơ thể"},
    "cam_kiem":  {"name": "Làm Quen Vũ Khí",   "hint": "cách cầm nắm, cảm giác với thanh kiếm"},
    "bai_quyen": {"name": "Bài Quyền Cơ Bản",  "hint": "đường kiếm nền tảng, lặp cho thuần"},
    "buoc_chan": {"name": "Bước Chân",         "hint": "di chuyển, giữ thăng bằng và khoảng cách"},
}
PILLAR_KEYS: list[str] = list(PILLARS.keys())

# HƯỚNG ĐI ĐÚNG của từng trường phái (tổng = 1). ẨN với người chơi.
SCHOOL_IDEAL: dict[str, dict[str, float]] = {
    "longsword":  {"the_luc": 0.20, "cam_kiem": 0.25, "bai_quyen": 0.30, "buoc_chan": 0.25},
    "greatsword": {"the_luc": 0.40, "cam_kiem": 0.25, "bai_quyen": 0.20, "buoc_chan": 0.15},
    "katana":     {"the_luc": 0.15, "cam_kiem": 0.30, "bai_quyen": 0.30, "buoc_chan": 0.25},
    "rapier":     {"the_luc": 0.10, "cam_kiem": 0.25, "bai_quyen": 0.25, "buoc_chan": 0.40},
    "dagger":     {"the_luc": 0.15, "cam_kiem": 0.30, "bai_quyen": 0.20, "buoc_chan": 0.35},
}

# ===================================================================
# 🌟 THIÊN PHÚ & 🧠 KIỂU HỌC
# ===================================================================
TALENTS: dict[str, dict] = {
    "vo_tai":      {"name": "Không Thiên Phú", "mult": 0.6, "weight": 30,
                    "description": "Kiếm thuật không nằm trong máu — mọi thứ phải mài từng chút."},
    "binh_thuong": {"name": "Bình Thường",     "mult": 1.0, "weight": 40,
                    "description": "Người thường: học bao nhiêu lên bấy nhiêu."},
    "kha":         {"name": "Có Năng Khiếu",   "mult": 1.5, "weight": 18,
                    "description": "Nhìn một lần là bắt được nhịp."},
    "thien_tai":   {"name": "Thiên Tài",       "mult": 2.2, "weight": 9,
                    "description": "Kiếm như một phần cơ thể — nếu gặp đúng đường."},
    "quai_kiet":   {"name": "Quái Kiệt",       "mult": 3.0, "weight": 3,
                    "description": "Thiên phú hiếm có trăm năm mới xuất hiện một người."},
}
TALENT_KEYS: list[str] = list(TALENTS.keys())
DEFAULT_TALENT = "binh_thuong"
TALENT_HIGH_MULT = 1.5
TALENT_LOW_MULT = 0.6
FIT_GOOD = 0.60
FIT_BAD = 0.30

LEARNER_STYLES: dict[str, dict] = {
    "ly_tri":    {"name": "Lý Trí",    "weight": 50, "writes_mode": "he_thong",
                  "description": "Học tốt khi được giải thích từng bước, có bài bản, có lý lẽ."},
    "truc_giac": {"name": "Trực Giác", "weight": 50, "writes_mode": "ban_nang",
                  "description": "Học tốt bằng cảm giác, va chạm thực tế, bắt chước và thử sai."},
}
LEARNER_STYLE_KEYS: list[str] = list(LEARNER_STYLES.keys())
DEFAULT_LEARNER_STYLE = "ly_tri"

# ===================================================================
# 🗣️ CÁCH TRUYỀN ĐẠT (mode) x KIỂU HỌC  -> độ hợp 0..1
# ===================================================================
TEACHING_MODES: dict[str, str] = {
    "he_thong":   "Bài bản, chia bước, có giải thích",
    "ban_nang":   "Theo bản năng và cảm giác, ít giải thích",
    "thuc_chien": "Học qua giao đấu, sửa lỗi tại chỗ",
}
MODE_FIT: dict[str, dict[str, float]] = {
    #              ly_tri  truc_giac
    "he_thong":   {"ly_tri": 1.00, "truc_giac": 0.70},
    "ban_nang":   {"ly_tri": 0.15, "truc_giac": 1.00},   # ca "mù tịt": thầy dạy theo bản năng
    "thuc_chien": {"ly_tri": 0.55, "truc_giac": 0.90},
}

# ===================================================================
# ⚖️ HỆ SỐ CÂN BẰNG
# ===================================================================
DIRECTION_FLOOR = 0.60      # độ khớp hướng <= mức này coi như hoàn toàn sai hướng
DEPTH_FLOOR = 0.25          # depth_eff khi depth = 0 (chưa có kinh nghiệm gì)
ADAPTIVE_MODE_FLOOR = 0.85  # sàn mode_fit khi người dạy biết uốn nắn theo học trò
CURRICULUM_FLOOR = 0.60     # hệ số giáo án khi fit = 0 (trước đây 0.35)
CURRICULUM_SPAN = 0.90      # FLOOR + SPAN = 1.5 (giữ nguyên trần khi fit = 1)
TALENT_LEAK = 0.10          # phần thiên phú vẫn phát huy dù fit = 0
TEACHER_OFFSCHOOL_DEPTH_MULT = 0.5  # thầy dạy trường phái mình KHÔNG từng luyện

# Độ chín (depth) của giáo án = 50% công sức (số buổi) + 50% trình độ (Thông Thạo).
DEPTH_FULL_SESSIONS = 40    # đủ số buổi luyện này -> phần công sức đạt 100%
DEPTH_FULL_MASTERY = 30     # Thông Thạo này -> phần trình độ đạt 100% (= mốc Skill 10)
COMPILE_MIN_SESSIONS = 8    # tối thiểu số buổi luyện ở trường phái đó để đúc kết giáo án
PLAYER_ADAPTIVE_MASTERY = 18  # người viết đạt Thông Thạo này mới biết chỉnh theo học trò

# Người chơi CHƯA từng luyện theo con đường này -> giữ nguyên tốc độ cũ (không nerf save cũ).
NO_PLAN_MULTIPLIER = 1.0

HINT_MIN_DEFICIT = 0.06     # trụ cột thiếu hụt tối thiểu (so với hướng đúng) mới gợi ý

# ===================================================================
# 🤝 RÀNG BUỘC NGUỒN HỌC (MỚI) — bái sư là cam kết, không phải công tắc
# ===================================================================
# Lần chọn nguồn ĐẦU TIÊN (source = None) luôn tự do. Từ lần đổi thứ 2 trở đi (kể cả bỏ thầy về
# tự luyện, hay đổi sang người đi trước) phải thoả CẢ 2:
SOURCE_SWITCH_COOLDOWN_SECONDS = 6 * 3600   # tối thiểu 6 giờ kể từ lần chọn nguồn trước
SOURCE_MIN_SESSIONS_BEFORE_SWITCH = 5       # và đã luyện ít nhất 5 buổi dưới nguồn hiện tại
# (Đổi thầy vẫn KHÔNG mất điểm/log đã tích — chỉ là không đổi liên tục để dò thầy hợp nhất được nữa.)
# "Thời gian thích nghi": sau khi ĐỔI nguồn (không tính lần chọn đầu tiên), ADAPT_SESSIONS buổi
# luyện đầu chỉ nhận ADAPT_MULT lần tốc độ (cả điểm nhập môn lẫn EXP Thông Thạo).
ADAPT_SESSIONS = 5
ADAPT_MULT = 0.8   # trước đây 0.5

# Sư đồ giữa NGƯỜI CHƠI:
MENTOR_MAX_STUDENTS = 3        # 1 người đi trước nhận tối đa N học trò ĐANG học Cấp 1 cùng trường phái
MENTOR_MIN_DEPTH = 0.30        # giáo án phải chín tối thiểu mức này mới đủ tư cách dạy
# 💰 Học phí (đơn vị ĐỒNG — core/goll.py: 1 Vàng/Goll = 100 Đồng, 1 Bạch Kim = 1000 Đồng):
# Học trò trả cho thầy NGƯỜI CHƠI = MENTOR_TUITION_BASE x (0.5 + độ chín giáo án) -> giáo án chín 0% trả
# 50% mức gốc, chín 100% trả 150%. CHUYỂN thẳng vào ví thầy (tổng tiền trong game không đổi).
MENTOR_TUITION_BASE = 400
# Thưởng KHI HỌC TRÒ TỐT NGHIỆP Cấp 1 — tiền MỚI SINH RA từ hệ thống (cộng vào ví thầy).
# ⚠️ Mặc định 0 (TẮT) vì có thể bị farm: lập tài khoản phụ học theo mình rồi cày tốt nghiệp (~10 phút/lần).
# Chỉ bật khi bạn có cơ chế chống alt (vd: học trò phải đạt Level/tuổi tài khoản tối thiểu).
MENTOR_GRADUATION_BONUS_DONG = 0

# ===================================================================
# 🧑‍🏫 THẦY / GIA SƯ NPC — mẫu chung, KHÔNG gắn nhân vật cụ thể.
#   classes : trường phái họ THỰC SỰ từng luyện (ngoài đó họ chỉ dạy nền tảng chung, kém vững)
#   depth   : kinh nghiệm của họ (0..1)
#   mode    : giọng dạy;  adaptive: có uốn nắn theo học trò không
#   bias    : (trụ_cột, mức 0..1) — thói quen thiên lệch, làm giáo án lệch khỏi hướng đúng
#   max_stage : Cấp cao nhất dạy được
#   tuition   : học phí (đơn vị ĐỒNG, xem core/goll.py: 100 Đồng = 1 Vàng/Goll) trả MỖI LẦN theo học thầy này — tiền bị
#               huỷ khỏi nền kinh tế (money sink). 0 = miễn phí (người nhà).
#   min_level : Level người chơi tối thiểu để được nhận làm học trò (core/user_level.py)
#   npc_key / min_affinity : nếu gán npc_key (khoá NPC trong hệ NPC Hội Mạo Hiểm Giả) thì còn cần
#                thiện cảm với NPC đó >= min_affinity (bot.npc_player_state[uid]['affinity'][npc_key])
# ===================================================================
TEACHERS: dict[str, dict] = {
    "su_pho_ban_nang": {
        "min_level": 10, "npc_key": "bram", "min_affinity": 7, "tuition": 600,   # ⚙️ điều kiện được nhận làm học trò
        "name": "Sư Phụ Dạy Bằng Bản Năng", "role": "su_pho",
        "classes": frozenset({"longsword", "katana", "greatsword"}),
        "depth": 0.85, "mode": "ban_nang", "adaptive": False, "bias": None, "max_stage": 1,
        "description": "Kiếm rất giỏi nhưng dạy hoàn toàn theo cảm giác — học trò trực giác thì bay, học trò lý trí thì mù tịt.",
    },
    "su_pho_chinh_quy": {
        "min_level": 10, "npc_key": None, "min_affinity": 0, "tuition": 800,   # ⚙️ điều kiện được nhận làm học trò
        "name": "Sư Phụ Chính Quy", "role": "su_pho",
        "classes": frozenset(SWORD_PATH_CLASSES),
        "depth": 0.90, "mode": "he_thong", "adaptive": False, "bias": ("bai_quyen", 0.10), "max_stage": 1,
        "description": "Giáo án chặt chẽ, nền tảng vững; hơi cứng và thiên về bài quyền.",
    },
    "kiem_su_uon_nan": {
        "min_level": 10, "npc_key": "kaela", "min_affinity": 5, "tuition": 1000,   # ⚙️ điều kiện được nhận làm học trò
        "name": "Kiếm Sư Uốn Nắn", "role": "su_pho",
        "classes": frozenset({"longsword", "katana", "greatsword", "rapier"}),
        "depth": 0.85, "mode": "thuc_chien", "adaptive": True, "bias": None, "max_stage": 1,
        "description": "Nhìn học trò rồi chỉnh cách dạy — kéo cả kẻ bướng bỉnh vào quỹ đạo chuẩn mực.",
    },
    "kiem_su_toc_do": {
        "min_level": 10, "npc_key": None, "min_affinity": 0, "tuition": 600,   # ⚙️ điều kiện được nhận làm học trò
        "name": "Kiếm Sư Thiên Tốc Độ", "role": "su_pho",
        "classes": frozenset({"rapier", "dagger"}),
        "depth": 0.80, "mode": "thuc_chien", "adaptive": False, "bias": ("buoc_chan", 0.10), "max_stage": 1,
        "description": "Chuyên kiếm nhẹ và đoản kiếm; giao đấu là bài học chính.",
    },
    "gia_su_kem_cap": {
        "min_level": 5, "npc_key": None, "min_affinity": 0, "tuition": 300,   # ⚙️ điều kiện được nhận làm học trò
        "name": "Gia Sư Kèm Cặp", "role": "gia_su",
        "classes": frozenset({"longsword", "katana"}),
        "depth": 0.60, "mode": "he_thong", "adaptive": True, "bias": None, "max_stage": 1,
        "description": "Kèm từng bước cơ bản nhất, kiên nhẫn chỉnh theo người học — kinh nghiệm không sâu.",
    },
    "nguoi_nha_vo_long": {
        "min_level": 1, "npc_key": None, "min_affinity": 0, "tuition": 0,   # ⚙️ điều kiện được nhận làm học trò
        "name": "Người Nhà Dạy Vỡ Lòng", "role": "nguoi_nha",
        "classes": frozenset({"longsword"}),
        "depth": 0.45, "mode": "thuc_chien", "adaptive": True, "bias": ("bai_quyen", 0.30), "max_stage": 1,
        "description": "Cầm kiếm gỗ chỉ những nhát chém đầu đời — tận tâm nhưng kiến thức còn nông.",
    },
}
TEACHER_KEYS: list[str] = list(TEACHERS.keys())

# ===================================================================
# 💬 NHẬN XÉT KỊCH BẢN (talent_band, fit_band)
# ===================================================================
VERDICTS: dict[tuple[str, str], str] = {
    ("cao", "tot"):   "🌟 Thiên phú gặp đúng con đường — thông thạo với tốc độ đáng kinh ngạc.",
    ("cao", "vua"):   "✨ Thiên phú tốt nhưng lối luyện chưa thật khớp — còn phí một phần tài năng.",
    ("cao", "kem"):   "💤 Tài năng đặt nhầm chỗ — lối luyện sai khiến thiên phú gần như vô dụng.",
    ("vua", "tot"):   "📈 Lối luyện hợp lý — tiến bộ đều và nhanh hơn mức bình thường.",
    ("vua", "vua"):   "🙂 Tiến bộ ở mức trung bình.",
    ("vua", "kem"):   "🐌 Lối luyện không hợp — tiến rất chậm.",
    ("thap", "tot"):  "🌱 Không thiên phú nhưng đi đúng đường — lên chậm mà chắc, rồi sẽ thông thạo.",
    ("thap", "vua"):  "🐢 Thiếu thiên phú, lối luyện tạm ổn — cần kiên trì.",
    ("thap", "kem"):  "🪨 Vừa thiếu thiên phú vừa sai đường — gần như dậm chân tại chỗ.",
}


# ===================================================================
# 🖼️ ẢNH MINH HOẠ MỖI BUỔI LUYỆN TẬP
# Mỗi lần luyện xong, cog gửi 1 embed ảnh NGẪU NHIÊN trong danh sách khớp với cách bạn đang luyện,
# rồi tự xoá sau TRAIN_IMAGE_SECONDS giây. Dán thêm url vào list nào cũng được (càng nhiều càng đỡ lặp).
# Khoá chọn ảnh:
#   "self"       : luyện một mình (nguồn Tự luyện / chưa chọn thầy)
#   "ban_nang"   : giáo án/thầy dạy bằng BẢN NĂNG
#   "he_thong"   : giáo án/thầy dạy có HỆ THỐNG
#   "thuc_chien" : giáo án/thầy dạy THỰC CHIẾN
#   "default"    : dự phòng — dùng khi list của khoá trên rỗng
# List rỗng ([]) thì không hiện ảnh nào, không lỗi.
# ===================================================================
TRAIN_IMAGE_SECONDS = 10
TRAIN_IMAGES: dict[str, list[str]] = {
    "self": ["https://cdn.discordapp.com/attachments/1517544848918450191/1554915843375104070/tenor.gif?backend=b2&ex=6abe9fba&is=6abd4e3a&hm=a06f819599df520f2bfa35a7c87fef831817752162e635f8b6b5d838efe0de09&",
             "https://cdn.discordapp.com/attachments/1517544848918450191/1554925939194986536/ikki-kurogane-shadow-iron-training-anime-sword-bee5vbdhiv6hsy46.gif?ex=6abea921&is=6abd57a1&hm=da39eacee57f54bea25fd1540dc2b12d51f47c5673f658a8ef77651dc1459b25&",
             "https://heyitszel.wordpress.com/wp-content/uploads/2017/07/kanesada_touken-ranbu_katsugeki.gif",
             "https://cdn.discordapp.com/attachments/1517544848918450191/1554927501413847140/tanjiro-kamado.gif?ex=6abeaa95&is=6abd5915&hm=e9749779f8ae626b17d16332834ed3ee2dbd6f0fc37dd995d4686ad16859173a&",
             "https://cdn.discordapp.com/attachments/1517544848918450191/1554927790326022164/Wzxan0.gif?backend=b2&ex=6abeaada&is=6abd595a&hm=e064ebf5817f9f4d72bf46956c69579ae0406af3daec41d6e92ab42a96d7bc3a&",
             ],
    "ban_nang": ["https://cdn.discordapp.com/attachments/1517544848918450191/1554915843375104070/tenor.gif?backend=b2&ex=6abe9fba&is=6abd4e3a&hm=a06f819599df520f2bfa35a7c87fef831817752162e635f8b6b5d838efe0de09&",
                 "https://cdn.discordapp.com/attachments/1517544848918450191/1554916220090712194/tenor_1.gif?backend=b2&ex=6abea013&is=6abd4e93&hm=3a60c5d0396f7f7573e8dd336066a86513bc5236448a3d48cd5d28f2278f195a&",
                 ],
    "he_thong": ["https://cdn.discordapp.com/attachments/1517544848918450191/1554915843375104070/tenor.gif?backend=b2&ex=6abe9fba&is=6abd4e3a&hm=a06f819599df520f2bfa35a7c87fef831817752162e635f8b6b5d838efe0de09&",
                 "https://cdn.discordapp.com/attachments/1517544848918450191/1554916392170430577/tenor_2.gif?ex=6abea03c&is=6abd4ebc&hm=a14e81cc149a102336427562a8b5152246493f599de810b8023d06e808410dc0&",
                 "https://cdn.discordapp.com/attachments/1517544848918450191/1554916613700980828/tenor_3.gif?ex=6abea071&is=6abd4ef1&hm=e86fcfe4505a5dcf773f71fbf5fb39e8cf9b84dc30d47d2ba3bd32a63423c5e9&",
                 "https://cdn.discordapp.com/attachments/1517544848918450191/1554916862620606545/tenor_4.gif?backend=b2&ex=6abea0ad&is=6abd4f2d&hm=6468066602c3b3fcca115bfa02debe631ac934a19cdc6fadd3d3420ba1ec5b34&",
                 ],
    "thuc_chien": ["https://cdn.discordapp.com/attachments/1517544848918450191/1554915843375104070/tenor.gif?backend=b2&ex=6abe9fba&is=6abd4e3a&hm=a06f819599df520f2bfa35a7c87fef831817752162e635f8b6b5d838efe0de09&",
                   "https://cdn.discordapp.com/attachments/1517544848918450191/1554916392170430577/tenor_2.gif?ex=6abea03c&is=6abd4ebc&hm=a14e81cc149a102336427562a8b5152246493f599de810b8023d06e808410dc0&",
                   "https://cdn.discordapp.com/attachments/1517544848918450191/1554916613700980828/tenor_3.gif?ex=6abea071&is=6abd4ef1&hm=e86fcfe4505a5dcf773f71fbf5fb39e8cf9b84dc30d47d2ba3bd32a63423c5e9&",
                   "https://cdn.discordapp.com/attachments/1517544848918450191/1554916862620606545/tenor_4.gif?backend=b2&ex=6abea0ad&is=6abd4f2d&hm=6468066602c3b3fcca115bfa02debe631ac934a19cdc6fadd3d3420ba1ec5b34&",
                   ],
    "default": ["https://cdn.discordapp.com/attachments/1517544848918450191/1554915843375104070/tenor.gif?backend=b2&ex=6abe9fba&is=6abd4e3a&hm=a06f819599df520f2bfa35a7c87fef831817752162e635f8b6b5d838efe0de09&",
                "https://cdn.discordapp.com/attachments/1517544848918450191/1554916862620606545/tenor_4.gif?backend=b2&ex=6abea0ad&is=6abd4f2d&hm=6468066602c3b3fcca115bfa02debe631ac934a19cdc6fadd3d3420ba1ec5b34&",
                ],
}


def pick_train_image(kind: str | None, mode: str | None, rng=None) -> str | None:
    """Chọn ngẫu nhiên 1 url ảnh cho buổi luyện. kind: source["kind"] ("self"/"npc"/"player"/None),
    mode: plan["mode"] ("ban_nang"/"he_thong"/"thuc_chien"). Không có ảnh nào -> None."""
    import random
    rng = rng or random
    key = "self" if kind in (None, "self") else mode
    for k in (key, "default"):
        pool = TRAIN_IMAGES.get(k) or []
        if pool:
            return rng.choice(pool)
    return None
