"""Pure data for Stage 3 swordsmanship: advanced body reinforcement, three schools, teachers."""

STAGE = 3

PILLARS_S3: dict[str, dict[str, str]] = {
    "the_luc": {"name": "Thể Lực Ma Kiếm", "hint": "chịu tải và phát lực khi ma lực bao bọc thân thể"},
    "buoc_tien": {"name": "Bước Tiến", "hint": "áp sát, đổi hướng và giữ nhịp di chuyển"},
    "lien_hoan": {"name": "Chuỗi Liên Hoàn", "hint": "nối nhiều nhịp kiếm thành một thế liên tục"},
    "vo_niem": {"name": "Vô Niệm", "hint": "ra đòn theo bản năng, không chần chừ suy tính"},
    "luu_phai": {"name": "Tuyệt Kỹ Lưu Phái", "hint": "luyện kỹ pháp riêng của lưu phái đã chọn"},
}
PILLAR_KEYS_S3 = list(PILLARS_S3)

SCHOOL_IDEALS_S3: dict[str, dict[str, float]] = {
    "kiem_than": {"the_luc": 0.20, "buoc_tien": 0.20, "lien_hoan": 0.25, "vo_niem": 0.15, "luu_phai": 0.20},
    "thuy_than": {"the_luc": 0.15, "buoc_tien": 0.25, "lien_hoan": 0.15, "vo_niem": 0.25, "luu_phai": 0.20},
    "bac_than": {"the_luc": 0.15, "buoc_tien": 0.25, "lien_hoan": 0.20, "vo_niem": 0.20, "luu_phai": 0.20},
}

# ===================================================================
# LƯU PHÁI THỨ HAI, THỨ BA (kiểu Paul: Kiếm Thần + Thủy Thần + Bắc Thần)
#   Chỉ được học lưu phái mới khi đã luyện CHÍN lưu phái hiện tại (đủ STAGE3_XP_REQUIRED).
#   Bắt đầu lưu phái mới: xp và log3 về 0 (công sức luyện lưu phái cũ không mang sang), nhưng
#   lưu phái cũ được giữ trong cs["schools_mastered"] nên skill lưu phái cũ vẫn dùng được.
# ===================================================================
MAX_SCHOOLS = 3

# ===================================================================
# ĐẶC TRƯNG CHIẾN ĐẤU TỪNG LƯU PHÁI — mỗi lưu phái chỉ cộng vào đúng thứ nguyên tác gắn với nó
# (mức cộng TỐI ĐA khi luyện đầy; lưu phái đã thành thục nhân thêm MASTERED_SCHOOL_BONUS_SHARE).
# Khoá stat khớp core/sword_path.py::stage3_combat_modifiers(). Giá trị ÂM = giảm (stamina_cost_mult).
#   kiem_than (Kiếm Thần): "tấn công là phòng thủ tốt nhất" — tốc độ chớp nhoáng + uy lực dồn một nhát.
#   thuy_than (Thủy Thần): phòng thủ, chệch hướng và mượn lực — né tốt hơn, PHẢN ĐÒN mạnh hơn.
#   bac_than  (Bắc Thần): thực dụng, ứng biến, sống sót bằng mọi giá — tiết kiệm sức, đổi chiêu liền mạch.
# ===================================================================
SCHOOL_TRAITS: dict[str, dict[str, float]] = {
    "kiem_than": {"damage_mult": 0.06, "speed_mult": 0.04},
    "thuy_than": {"speed_mult": 0.06, "counter_mult": 0.25},
    "bac_than": {"stamina_cost_mult": -0.08, "combo_mult": 0.06},
}
COUNTER_MULT_MAX = 1.5      # trần nhân phản đòn của Thủy Thần
COUNTER_VALUE_MAX = 0.8     # trần giá trị thế phản sau khi nhân (phản tối đa 80% dame nhận)

# 🌊 Thế phản NỀN của Thủy Thần Lưu: tự gài khi dùng đòn/thế cơ bản bằng kiếm (KHÔNG tốn thêm lượt/thể lực),
# chạy với mọi loại kiếm đã học Thủy Thần. Giá trị gốc, sẽ nhân counter_mult của lưu phái, kẹp COUNTER_VALUE_MAX.
# Skill Tuyệt Kỹ/Bí Truyền (counter_stance) vẫn mạnh hơn hẳn. Đặt "attack": 0 nếu chỉ muốn Thủ Thế/Né Tránh gài phản.
SCHOOL_BASIC_COUNTER: dict[str, float] = {"attack": 0.15, "block": 0.30, "evade": 0.30, "skill": 0.20}

# Lưu phái đã thành thục vẫn cộng thưởng chiến đấu nhỏ, tính như đã có ngần này "tỉ trọng" luyện lưu phái.
MASTERED_SCHOOL_BONUS_SHARE = 0.5

# ===================================================================
# THẦY CẤP 3 (cùng schema data/sword_path.py::TEACHERS, max_stage = 3)
#   awakened : thầy thượng cấp luôn đã dùng được Ma Pháp Kiếm Kỹ
#   schools  : lưu phái thầy thực sự truyền dạy (ngoài đó chỉ dạy nền tảng chung, kém vững)
#   bias dùng khoá trụ cột CẤP 3 (PILLARS_S3).
# ===================================================================
ALL_S3_SCHOOLS = frozenset({"kiem_than", "thuy_than", "bac_than"})
_ALL_CLASSES = frozenset({"longsword", "greatsword", "katana", "rapier", "dagger"})

STAGE3_TEACHERS: dict[str, dict] = {
    "kiem_than_truyen_nhan": {
        "min_level": 40, "npc_key": None, "min_affinity": 0, "tuition": 12000,
        "name": "Truyền Nhân Kiếm Thần Lưu", "role": "su_pho",
        "classes": frozenset({"longsword", "greatsword", "katana"}),
        "schools": frozenset({"kiem_than"}),
        "depth": 0.90, "mode": "thuc_chien", "adaptive": False, "bias": ("the_luc", 0.10),
        "max_stage": 3, "awakened": True,
        "description": "Dạy bằng những đường kiếm dồn sức, quyết đoán; chú trọng thể lực chịu tải.",
    },
    "thuy_than_ton_su": {
        "min_level": 40, "npc_key": None, "min_affinity": 0, "tuition": 12000,
        "name": "Tôn Sư Thủy Thần Lưu", "role": "su_pho",
        "classes": frozenset({"longsword", "rapier", "katana"}),
        "schools": frozenset({"thuy_than"}),
        "depth": 0.90, "mode": "he_thong", "adaptive": True, "bias": ("buoc_tien", 0.10),
        "max_stage": 3, "awakened": True,
        "description": "Giáo án tinh tế, uốn theo nhịp học trò; thiên về bước tiến và đọc nhịp giao tranh.",
    },
    "bac_than_ky_nhan": {
        "min_level": 40, "npc_key": None, "min_affinity": 0, "tuition": 12000,
        "name": "Kỳ Nhân Bắc Thần Lưu", "role": "su_pho",
        "classes": frozenset({"longsword", "dagger", "rapier", "katana"}),
        "schools": frozenset({"bac_than"}),
        "depth": 0.90, "mode": "ban_nang", "adaptive": False, "bias": ("vo_niem", 0.10),
        "max_stage": 3, "awakened": True,
        "description": "Ứng biến khó đoán, không theo khuôn; học trò trực giác thì bừng sáng.",
    },
    "kiem_khach_da_luu": {
        "min_level": 50, "npc_key": None, "min_affinity": 0, "tuition": 20000,
        "name": "Kiếm Khách Đa Lưu", "role": "su_pho",
        "classes": _ALL_CLASSES,
        "schools": ALL_S3_SCHOOLS,
        "depth": 0.80, "mode": "he_thong", "adaptive": True, "bias": ("lien_hoan", 0.05),
        "max_stage": 3, "awakened": True,
        "description": "Từng luyện tới thượng cấp ở cả ba lưu phái; rộng nhưng không chuyên sâu bằng người một lưu.",
    },
}
STAGE3_TEACHER_KEYS: list[str] = list(STAGE3_TEACHERS)


def teacher_teaches_school(teacher: dict, school_key: str | None) -> bool:
    """Thầy có dạy lưu phái này không (school_key None -> luôn True, chưa chọn lưu phái)."""
    return school_key is None or school_key in teacher.get("schools", ALL_S3_SCHOOLS)


def s3_teachers_for(class_key: str, school_key: str | None = None) -> list[str]:
    return [k for k, t in STAGE3_TEACHERS.items()
            if class_key in t["classes"] and teacher_teaches_school(t, school_key)]
