"""data/injury_status.py

Database "Tình Trạng Thương Tổn" (Injury Status) — bổ sung cho hệ Sinh Mệnh Tuần
(Hardcore HP, core/economy.py) 1 tầng THEO THỜI GIAN THẬT mà core/clinic.py hiện tại
KHÔNG có: core/clinic.py chỉ đọc %HP hiện tại NGAY LÚC gọi lệnh (snapshot), không mô
phỏng được "đang chảy máu/đang ngạt dần giữa 2 lần gọi lệnh".

Module này gồm thương tổn DOT (Damage over Time) BÀO DẦN Sinh Mệnh Tuần theo GIỜ/PHÚT
THẬT trôi qua, KHÔNG tự hết nếu không chữa (trừ vài loại "can_clot": True có thể tự
khỏi), có thể GÂY TỬ VONG NGAY LẬP TỨC ở mức độ nặng nếu không cấp cứu kịp, VÀ (MỚI)
1 loại thuần DEBUFF NHẬN THỨC (Chấn Động Não — xem "combat_by_severity" bên dưới,
core/injury_status.py::combat_modifiers()) không bào máu là chính mà làm giảm khả
năng chiến đấu.

⚠️ PHẠM VI: CHỈ dành cho Đấu Ma Pháp (`!move`/`!atk`/`!skill`..., core/personal_skill_duel.py
+ core/weapon_skills.py + cogs/personal_skills.py) — KHÔNG áp dụng cho hệ Identity
(core/battle.py PvP `/fight`, core/dungeon_battle.py Dungeon/Apoc/L Corp). Mọi tham
chiếu "damage_type"/"forced_injury_key" bên dưới là gắn theo VŨ KHÍ/Chiêu Thức Ma Pháp
của Đấu Ma Pháp, KHÔNG phải theo core/damage_types.py (Slash/Pierce/Blunt của Identity).

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/vitals_warnings.py. core/injury_status.py (logic DOT + chữa
trị + MỚI: combat_modifiers()) đọc data ở đây; nơi wiring combat thật
(core/personal_skill_duel.py) + cogs (embed/lệnh Bác Sĩ) là bước KẾ TIẾP, CHƯA làm ở
module này.

===================================================================
CHẠY SONG SONG VỚI core/clinic.py — KHÔNG THAY THẾ:
===================================================================
`core/clinic.py::SEVERITY_TIERS` (theo %HP hiện tại) VẪN quyết định `heal_amount` khi
Bác Sĩ dùng `!treat` chữa Sinh Mệnh Tuần nói chung. Hệ Thương Tổn ở đây là 1 TẦNG DOT
RIÊNG, NẰM BÊN TRÊN: nếu không xử lý đúng THỦ THUẬT tương ứng (xem TREATMENTS), người
chơi vẫn tiếp tục mất máu đều đặn dù `!treat` đã hồi % HP cho họ.

===================================================================
🆕 BẢN CẬP NHẬT NÀY — 3 THÊM MỚI:
===================================================================
    1. "gay_xuong" (Gãy Xương) — tier NHẸ HƠN trước khi thành Đa Chấn Thương. Đòn Blunt
       giờ trước tiên gây Gãy Xương (KHÔNG còn thẳng ra multi_trauma), bỏ mặc quá lâu
       mới tự nặng thành Đa Chấn Thương — mirror ĐÚNG cấu trúc bleeding->hemorrhagic_shock.
    2. "chan_dong_nao" (Chấn Động Não) — thương tổn ĐẦU TIÊN mang field
       "combat_by_severity": ngoài DOT nhẹ, còn áp debuff combat THẬT (giảm né/dmg gây
       ra) qua core/injury_status.py::combat_modifiers() — CHƯA wire vào
       core/personal_skill_duel.py, xem cảnh báo ở hàm đó.
    3. "benh" (Bệnh — sốt/viêm phổi) — biến chứng của Hạ Thân Nhiệt bị bỏ mặc (KHÔNG
       gắn trực tiếp từ đòn đánh nào), bỏ mặc tiếp thì thành Nhiễm Trùng Huyết — dùng
       LẠI đúng nhánh "sepsis" -> "organ_failure" đã có, không tạo thêm biến chứng cuối
       chuỗi mới.

    "multi_trauma" (Đa Chấn Thương) ĐỔI VAI TRÒ: không còn bị đòn Blunt kích trực tiếp
    nữa (đó là việc của "gay_xuong" mới) — giờ là BIẾN CHỨNG THUẦN của Gãy Xương bị bỏ
    mặc, chuyển sang dùng COMPLICATION_PROFILES + requires_doctor=True, giống hệt
    hemorrhagic_shock/sepsis.

===================================================================
CÁCH GẮN 1 THƯƠNG TỔN LÊN NGƯỜI CHƠI (combat Đấu Ma Pháp, bước wiring KẾ TIẾP):
===================================================================
Nơi tính sát thương của Đấu Ma Pháp (core/personal_skill_duel.py, hàm resolve đòn
`!atk`/`!skill`/Đấu Ma Pháp thật) gọi core/injury_status.py::roll_injury_from_damage(
bot, user_id, damage_dealt, max_hp, damage_type=..., forced_injury_key=...) NGAY SAU
khi trừ HP-trong-trận:
    - `damage_type` — nhãn TỰ ĐẶT theo cách core/weapon_skills.py đang phân loại vũ khí/
      chiêu thức của Đấu Ma Pháp (VD "kiếm/dao" -> "slash", "giáo/kiếm dài đâm" ->
      "pierce", "búa/chuỳ/đấm" -> "blunt"). "blunt" giờ KHỚP CẢ 2 loại ("gay_xuong" VÀ
      "chan_dong_nao") — roll_injury_from_damage() random.choice() giữa 2 ứng viên đó,
      đúng thực tế "1 đòn Blunt có thể gãy xương HOẶC gây choáng đầu, không phải lúc
      nào cũng ra cùng 1 kiểu".
    - `forced_injury_key` — TUỲ CHỌN, dùng khi 1 chiêu Ma Pháp cụ thể muốn GẮN CỨNG 1
      loại (VD chiêu Hoả Pháp gắn cứng "burn", Lôi Pháp gắn "electrocution", Thuỷ Pháp
      gắn "drowning"/"hypothermia").
    - Mức độ NẶNG/VỪA/NHẸ tự suy theo % sát thương vừa gây so với Max HP — xem
      SEVERITY_BY_PERCENT + INFLICT_CHANCE ở core/injury_status.py.
"""

# ---------------------------------------------------------------
# LOẠI THƯƠNG TỔN — trực tiếp (từ đòn đánh) + biến chứng (chỉ phát sinh do escalate).
#
# ⚠️ "damage_types" bên dưới là NHÃN TỰ ĐẶT riêng cho Đấu Ma Pháp (KHÔNG liên quan
# core/damage_types.py của hệ Identity).
# ---------------------------------------------------------------
# ⏱️ Mốc thời gian (tính bằng TICK bào, 1 tick Ma Thạch = 30 phút thật) để Bệnh Ma Thạch bỏ mặc
# tiến triển — 1 con số gốc, các mốc Vừa/Nặng bên dưới tự chia theo nó. Đổi số này (VD 107 để
# khớp "tử vong ngày 24" nguyên tác ở thang 4.5 ngày server/ngày thật) là toàn bộ đường tiến
# triển giãn theo, không cần sửa chỗ khác.
_MANA_PETRIFICATION_ESCALATE_TICKS = 107

INJURY_TYPES: dict[str, dict] = {
    "bleeding": {
        "display_name": "🩸 Chảy Máu",
        "description": "Vết thương hở rỉ máu liên tục — không cầm máu kịp sẽ mất dần Sinh Mệnh Tuần.",
        "damage_types": ["slash"],
        "treatment_key": "cam_mau",
        "can_clot": True,
        "escalates_to": "hemorrhagic_shock",
        "escalate_after_ticks": 6,
    },
    "infection": {
        "display_name": "🦠 Nhiễm Trùng",
        "description": "Vết thương đâm sâu bị nhiễm khuẩn, sốt cao dần — cần kháng sinh đúng liều.",
        "damage_types": ["pierce"],
        "treatment_key": "khang_sinh",
        "can_clot": False,
        "escalates_to": "sepsis",
        "escalate_after_ticks": 5,
    },
    "gay_xuong": {
        "display_name": "🦴 Gãy Xương",
        "description": "Xương nứt/gãy do lực đánh mạnh — cử động sai cách hoặc bỏ mặc quá lâu sẽ chuyển nặng thành Đa Chấn Thương.",
        "damage_types": ["blunt"],
        "treatment_key": "nan_xuong",
        "can_clot": False,
        "escalates_to": "multi_trauma",
        "escalate_after_ticks": 4,
    },
    "chan_dong_nao": {
        "display_name": "🌀 Chấn Động Não",
        "description": (
            "Va đập mạnh vào đầu khiến đầu óc choáng váng, mất thăng bằng — phản xạ "
            "né tránh và độ chính xác giảm rõ rệt cho tới khi được nghỉ ngơi/điều trị. "
            "Nhẹ có thể tự thuyên giảm nếu không hoạt động mạnh thêm."
        ),
        "damage_types": ["blunt"],
        "treatment_key": "nghi_ngoi_theo_doi",
        "can_clot": True,  # nhẹ tự đỡ nếu để yên, giống Chảy Máu nhẹ tự cầm.
        # Debuff combat THẬT — xem core/injury_status.py::combat_modifiers(). Không có
        # nghĩa là "vô hại": vẫn bào máu nhẹ như DOT thường (SEVERITY_PROFILE mặc định),
        # phần NGUY HIỂM THẬT nằm ở chỗ khiến người chơi né/đánh trúng kém đi.
        "combat_by_severity": {
            "mild": {"evade_penalty": 0.08},
            "moderate": {"evade_penalty": 0.15, "damage_mult": 0.92},
            "severe": {"evade_penalty": 0.25, "damage_mult": 0.80},
        },
        # KHÔNG escalate — đây là debuff nhận thức, không phải vết thương lan rộng.
    },
    # --- 3 loại "nguyên nhân ngoài đòn vật lý thường" — CHỈ gắn qua `forced_injury_key`.
    "burn": {
        "display_name": "🔥 Bỏng",
        "description": "Vết bỏng ăn sâu, tiếp tục phá huỷ mô — cần điều trị bỏng chuyên biệt.",
        "damage_types": [],
        "treatment_key": "dieu_tri_bong",
        "can_clot": False,
    },
    "electrocution": {
        "display_name": "⚡ Điện Giật",
        "description": "Dòng điện làm rối loạn nhịp tim — nguy cơ ngừng tim đột ngột nếu không cấp cứu.",
        "damage_types": [],
        "treatment_key": "chong_soc_dien",
        "can_clot": False,
    },
    "drowning": {
        "display_name": "🌊 Ngạt Nước",
        "description": "Nước tràn vào phổi, ngạt thở dần — cần hút nước phổi/hồi sức hô hấp.",
        "damage_types": [],
        "treatment_key": "hoi_suc_ho_hap",
        "can_clot": False,
    },
    "poison": {
        "display_name": "☠️ Ngộ Độc",
        "description": "Độc tố ngấm dần vào máu, phá huỷ nội tạng từ bên trong — cần giải độc đúng loại.",
        "damage_types": [],
        "treatment_key": "giai_doc",
        "can_clot": False,
    },
    "hypothermia": {
        "display_name": "🥶 Hạ Thân Nhiệt",
        "description": "Cơ thể mất nhiệt nhanh hơn sinh nhiệt, tê cóng dần — cần ủ ấm, hồi nhiệt.",
        "damage_types": [],
        "treatment_key": "u_am_hoi_nhiet",
        "can_clot": False,
        # 🆕 Bỏ mặc quá lâu -> sinh Bệnh (sốt/viêm phổi), KHÔNG cần 1 đòn đánh nào kích.
        "escalates_to": "benh",
        "escalate_after_ticks": 6,
    },
    # --- Biến chứng — KHÔNG bao giờ gắn trực tiếp từ đòn đánh, CHỈ phát sinh do
    # escalate từ 1 thương tổn khác bị bỏ mặc. Luôn dùng hồ sơ riêng ở COMPLICATION_PROFILES. ---
    "hemorrhagic_shock": {
        "display_name": "🩸 Sốc Mất Máu",
        "description": "Mất quá nhiều máu, huyết áp tụt — tim không bơm đủ máu nuôi cơ thể. Cần truyền dịch/máu NGAY.",
        "damage_types": [],
        "treatment_key": "truyen_dich_mau",
        "can_clot": False,
        "escalates_to": "organ_failure",
        "escalate_after_ticks": 3,
    },
    "sepsis": {
        "display_name": "🧫 Nhiễm Trùng Huyết",
        "description": "Vi khuẩn tràn vào máu, cơ thể phản ứng quá mức và sụp đổ — cần kháng sinh tĩnh mạch NGAY.",
        "damage_types": [],
        "treatment_key": "khang_sinh_tinh_mach",
        "can_clot": False,
        "escalates_to": "organ_failure",
        "escalate_after_ticks": 4,
    },
    "multi_trauma": {
        "display_name": "🩻 Đa Chấn Thương",
        "description": "Gãy Xương bị bỏ mặc lan thành nội thương diện rộng — nguy cơ Suy Đa Tạng nếu không cấp cứu kịp.",
        "damage_types": [],  # KHÔNG còn bị đòn Blunt kích trực tiếp — xem "gay_xuong".
        "treatment_key": "co_dinh_chan_thuong",
        "can_clot": False,
        "escalates_to": "organ_failure",
        "escalate_after_ticks": 3,
    },
    "benh": {
        "display_name": "🤒 Bệnh (Sốt/Viêm Phổi)",
        "description": "Hạ Thân Nhiệt kéo dài không được ủ ấm đúng cách sinh sốt cao, ho dữ dội — bỏ mặc tiếp sẽ thành Nhiễm Trùng Huyết.",
        "damage_types": [],
        "treatment_key": "dieu_tri_benh",
        "can_clot": False,
        "escalates_to": "sepsis",  # dùng LẠI nhánh sẵn có, không tạo biến chứng cuối mới.
        "escalate_after_ticks": 5,
    },
    "mana_petrification": {
        "display_name": "💎 Bệnh Ma Thạch",
        "description": (
            "Ma lực nhiễm bẩn từ đồ ăn tích tụ trong cơ thể, kết tinh dần thành ma thạch — hồi Mana "
            "chậm lại, trần Mana tụt xuống, máu bào rất nhẹ nhưng dai dẳng. Không tự khỏi. CHỈ chữa "
            "được khi còn mức NHẸ (ma lực chưa kết tinh): cần LIỆU TRÌNH nhiều buổi của Bác Sĩ. Bỏ mặc "
            "để ma lực BẮT ĐẦU kết tinh (mức Vừa trở đi) là thành bệnh nan y — không thủ thuật nào chữa "
            "nổi nữa, chỉ ma thuật giải độc Thần cấp mới cứu được."
        ),
        "damage_types": [],  # KHÔNG do đòn đánh — chỉ đến từ ăn uống nhiễm ma lực (core/cooking.py).
        "treatment_key": "hut_ma_luc",
        "can_clot": False,
        "escalates_to": "mana_calcification",
        "escalate_after_ticks": _MANA_PETRIFICATION_ESCALATE_TICKS,  # 48 tick ≈ 24 giờ thật nếu KHÔNG được chăm sóc buổi nào -> Hoá Đá.
        # 📈 Bỏ mặc thì bệnh TỰ NẶNG LÊN theo số tick đã bào: {mức_hiện_tại: (mức_kế_tiếp, số_tick_mốc)}.
        # ⚠️ MỨC VỪA = "bắt đầu kết tinh" = ĐIỂM KHÔNG THỂ QUAY ĐẦU (hut_ma_luc có
        # "incurable_from_severity": "moderate"). Mỗi buổi liệu trình thành công lùi ticks_survived
        # 10 tick nên chữa tích cực ở mức Nhẹ sẽ giữ bệnh không kịp kết tinh.
        "severity_progression": {
            "mild": ("moderate", _MANA_PETRIFICATION_ESCALATE_TICKS // 2),
            "moderate": ("severe", _MANA_PETRIFICATION_ESCALATE_TICKS * 3 // 4),
        },
        # Ảnh hưởng Mana THẬT — xem core/injury_status.py::mana_modifiers(), hook ở core/user_level.py.
        "mana_effects_by_severity": {
            "mild": {"regen_mult": 0.5, "cap_mult": 0.90},
            "moderate": {"regen_mult": 0.2, "cap_mult": 0.75},
            "severe": {"regen_mult": 0.0, "cap_mult": 0.50},
        },
    },
    "mana_calcification": {
        "display_name": "🪨 Hoá Đá Ma Thạch",
        "description": (
            "Bệnh Ma Thạch bị bỏ mặc lâu ngày — ma thạch lan khắp cơ thể, Mana gần như tắt hẳn, máu bào nhanh. "
            "☠️ BỆNH NAN Y: không thủ thuật nào của Bác Sĩ chữa nổi nữa — chỉ ma thuật giải độc Thần cấp "
            "(cấp Thần mới có) mới cứu được."
        ),
        "damage_types": [],
        "treatment_key": "giai_ma_thach_cap_cuu",  # giữ key để code cũ tra được — thủ thuật này "incurable", xem TREATMENTS.
        "can_clot": False,
        "mana_effects_by_severity": {
            "severe": {"regen_mult": 0.0, "cap_mult": 0.30},
        },
    },
    "organ_failure": {
        "display_name": "💔 Suy Đa Tạng",
        "description": "Cơ thể mất kiểm soát — biến chứng nặng nhất, tử vong rất nhanh nếu không cấp cứu tích cực NGAY.",
        "damage_types": [],
        "treatment_key": "hoi_suc_tich_cuc",
        "can_clot": False,
    },
}

INJURY_KEYS: list[str] = list(INJURY_TYPES.keys())

SEVERITY_ORDER: list[str] = ["mild", "moderate", "severe"]

SEVERITY_DISPLAY: dict[str, str] = {
    "mild": "🟡 Nhẹ",
    "moderate": "🟠 Vừa",
    "severe": "🔴 Nặng",
}

# ---------------------------------------------------------------
# HỒ SƠ THEO MỨC ĐỘ — dùng CHUNG cho MỌI thương tổn TRỰC TIẾP (bleeding, infection,
# gay_xuong, chan_dong_nao, burn, electrocution, drowning, poison, hypothermia) —
# biến chứng (COMPLICATION_PROFILES) có hồ sơ RIÊNG, bỏ qua bảng này.
# ---------------------------------------------------------------
SEVERITY_PROFILE: dict[str, dict] = {
    "mild": {
        "tick_interval_seconds": 600,
        "damage_percent_per_tick": 2,
        "instant_death_chance_per_tick": 0.0,
        "clot_chance_per_tick": 0.15,
    },
    "moderate": {
        "tick_interval_seconds": 450,
        "damage_percent_per_tick": 4,
        "instant_death_chance_per_tick": 0.01,
        "clot_chance_per_tick": 0.05,
    },
    "severe": {
        "tick_interval_seconds": 300,
        "damage_percent_per_tick": 7,
        "instant_death_chance_per_tick": 0.05,
        "clot_chance_per_tick": 0.0,
    },
}

ORGAN_FAILURE_PROFILE: dict = {
    "tick_interval_seconds": 180,
    "damage_percent_per_tick": 12,
    "instant_death_chance_per_tick": 0.12,
    "clot_chance_per_tick": 0.0,
}

# 🚨 Hồ sơ RIÊNG của từng BIẾN CHỨNG — luôn dùng, bỏ qua `severity` truyền vào (biến
# chứng luôn ở mức cấp cứu). "multi_trauma"/"benh" MỚI thêm — xem docstring đầu file.
COMPLICATION_PROFILES: dict[str, dict] = {
    "organ_failure": ORGAN_FAILURE_PROFILE,
    "mana_petrification": {
        # Bào rất NHẸ nhưng dai dẳng — nguy hiểm thật nằm ở Mana + việc chữa cực khó.
        "tick_interval_seconds": 1800,
        "damage_percent_per_tick": 1,
        "instant_death_chance_per_tick": 0.0,
        "clot_chance_per_tick": 0.0,
    },
    "mana_calcification": {
        "tick_interval_seconds": 270,
        "damage_percent_per_tick": 8,
        "instant_death_chance_per_tick": 0.05,
        "clot_chance_per_tick": 0.0,
    },
    "hemorrhagic_shock": {
        "tick_interval_seconds": 240,
        "damage_percent_per_tick": 9,
        "instant_death_chance_per_tick": 0.08,
        "clot_chance_per_tick": 0.0,
    },
    "sepsis": {
        "tick_interval_seconds": 300,
        "damage_percent_per_tick": 8,
        "instant_death_chance_per_tick": 0.06,
        "clot_chance_per_tick": 0.0,
    },
    "multi_trauma": {
        # Đa Chấn Thương giờ là biến chứng của Gãy Xương bị bỏ mặc — ngang hàng
        # hemorrhagic_shock/sepsis (1 bước trước Suy Đa Tạng).
        "tick_interval_seconds": 270,
        "damage_percent_per_tick": 8,
        "instant_death_chance_per_tick": 0.06,
        "clot_chance_per_tick": 0.0,
    },
    "benh": {
        # Bệnh khởi phát TỪ TỪ hơn hẳn 3 biến chứng cấp cứu kia (sốt/viêm phổi không
        # giết ngay) — tick chậm, dmg thấp, KHÔNG có nguy cơ chết đột ngột; cái chết
        # thật sự tới từ Nhiễm Trùng Huyết nếu tiếp tục bỏ mặc.
        "tick_interval_seconds": 600,
        "damage_percent_per_tick": 3,
        "instant_death_chance_per_tick": 0.0,
        "clot_chance_per_tick": 0.0,
    },
}


def get_severity_profile(injury_key: str, severity: str) -> dict:
    """Hồ sơ tick DUY NHẤT áp dụng cho 1 (injury_key, severity) — biến chứng (xem
    COMPLICATION_PROFILES) luôn trả hồ sơ riêng của nó bất kể `severity` truyền vào."""
    if injury_key in COMPLICATION_PROFILES:
        return COMPLICATION_PROFILES[injury_key]
    return SEVERITY_PROFILE.get(severity, SEVERITY_PROFILE["mild"])


# ---------------------------------------------------------------
# THỦ THUẬT PHÒNG KHÁM — mỗi loại thương tổn cần ĐÚNG 1 thủ thuật riêng để chữa dứt
# điểm (KHÔNG dùng chung `!treat` của core/clinic.py).
#
# `requires_doctor` — True = CHỈ Bác Sĩ/Admin; False = cả Y Tá lẫn Bác Sĩ/Admin.
# ⚠️ "co_dinh_chan_thuong" ĐỔI từ False -> True bản này: giờ nó chữa "multi_trauma",
# 1 BIẾN CHỨNG (ngang hemorrhagic_shock/sepsis), không còn là chấn thương "thường quy"
# nữa — mirror ĐÚNG luật "biến chứng cần Bác Sĩ" đã áp cho 3 thủ thuật cấp cứu kia.
# ---------------------------------------------------------------
TREATMENTS: dict[str, dict] = {
    "cam_mau": {
        "display_name": "🩹 Ép Chặt Cầm Máu",
        "cures": ["bleeding"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.85, "severe": 0.6},
        "requires_doctor": False,
    },
    "khang_sinh": {
        "display_name": "🦠 Kháng Sinh Liều Cao",
        "cures": ["infection"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.85, "severe": 0.6},
        "requires_doctor": False,
    },
    "nan_xuong": {
        "display_name": "🦴 Nắn Xương + Bó Bột",
        "cures": ["gay_xuong"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.85, "severe": 0.6},
        "requires_doctor": False,
    },
    "nghi_ngoi_theo_doi": {
        "display_name": "🌀 Nghỉ Ngơi & Theo Dõi Chấn Thương Đầu",
        "cures": ["chan_dong_nao"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.85, "severe": 0.6},
        "requires_doctor": False,
    },
    "co_dinh_chan_thuong": {
        "display_name": "🩻 Cố Định + Nẹp Chấn Thương",
        "cures": ["multi_trauma"],
        "success_chance_by_severity": {"mild": 0.85, "moderate": 0.65, "severe": 0.5},
        "requires_doctor": True,
    },
    "dieu_tri_bong": {
        "display_name": "🔥 Băng Bỏng Chuyên Dụng",
        "cures": ["burn"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.8, "severe": 0.55},
        "requires_doctor": False,
    },
    "chong_soc_dien": {
        "display_name": "⚡ Chống Sốc Điện / Hồi Sức Tim",
        "cures": ["electrocution"],
        "success_chance_by_severity": {"mild": 0.9, "moderate": 0.7, "severe": 0.45},
        "requires_doctor": True,
    },
    "hoi_suc_ho_hap": {
        "display_name": "🌊 Hút Nước Phổi / Hồi Sức Hô Hấp",
        "cures": ["drowning"],
        "success_chance_by_severity": {"mild": 0.95, "moderate": 0.75, "severe": 0.5},
        "requires_doctor": True,
    },
    "giai_doc": {
        "display_name": "☠️ Giải Độc",
        "cures": ["poison"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.85, "severe": 0.6},
        "requires_doctor": False,
    },
    "u_am_hoi_nhiet": {
        "display_name": "🥶 Ủ Ấm / Hồi Nhiệt",
        "cures": ["hypothermia"],
        "success_chance_by_severity": {"mild": 1.0, "moderate": 0.85, "severe": 0.6},
        "requires_doctor": False,
    },
    "dieu_tri_benh": {
        "display_name": "🤒 Thuốc Hạ Sốt / Kháng Viêm",
        "cures": ["benh"],
        "success_chance_by_severity": {"mild": 0.85, "moderate": 0.65, "severe": 0.5},
        "requires_doctor": True,
    },
    "truyen_dich_mau": {
        "display_name": "🩸 Truyền Dịch / Truyền Máu",
        "cures": ["hemorrhagic_shock"],
        "success_chance_by_severity": {"mild": 0.85, "moderate": 0.65, "severe": 0.5},
        "requires_doctor": True,
    },
    "khang_sinh_tinh_mach": {
        "display_name": "🧫 Kháng Sinh Tĩnh Mạch",
        "cures": ["sepsis"],
        "success_chance_by_severity": {"mild": 0.85, "moderate": 0.6, "severe": 0.45},
        "requires_doctor": True,
    },
    "hut_ma_luc": {
        "display_name": "💎 Liệu Trình Rút Ma Lực Dư",
        "cures": ["mana_petrification"],
        # ☠️ CHỈ chữa được ở mức NHẸ. Từ mức VỪA ("bắt đầu kết tinh") trở đi là bệnh nan y: core/
        # injury_status.py::treat_injury() bỏ qua (kết quả "incurable"), 2 con số 0.0 chỉ là chốt
        # phòng thủ. Đường cứu duy nhất: giải độc Thần cấp (core/cooking.py::divine_cure()).
        "success_chance_by_severity": {"mild": 0.75, "moderate": 0.0, "severe": 0.0},
        "incurable_from_severity": "moderate",
        "requires_doctor": True,
        # 🧪 LIỆU TRÌNH — KHÔNG chữa dứt điểm 1 lần. Mỗi buổi thành công cộng tiến độ; đủ
        # `target` mới khỏi. Có hồi chiêu giữa 2 buổi; bỏ mặc quá `decay_grace_seconds` thì
        # tiến độ tụt lại; mỗi buổi thành công còn lùi bớt đồng hồ hoá đá (`ticks_relief`).
        "progressive": {
            "target": 100, "gain_min": 7, "gain_max": 13,
            "cooldown_seconds": 1800,
            "decay_grace_seconds": 21600, "decay_per_hour": 2.0,
            "ticks_relief": 10,
        },
    },
    "giai_ma_thach_cap_cuu": {
        "display_name": "✨ Giải Độc Thần Cấp",
        "cures": ["mana_calcification"],
        # ☠️ BỆNH NAN Y — như nguyên tác Mushoku Tensei: chỉ chữa được bằng ma thuật giải độc THẦN
        # cấp, ma thuật trung/cao cấp hoàn toàn vô dụng. Cờ "incurable" khiến core/injury_status.py::
        # treat_injury() bỏ qua thủ thuật này (kết quả "incurable"); số 0.0 dưới đây chỉ là chốt
        # phòng thủ. Đường cứu duy nhất hiện có: Admin `!giai_doc_than_cap` (core/cooking.py::
        # divine_cure()).
        "incurable": True,
        "success_chance_by_severity": {"mild": 0.0, "moderate": 0.0, "severe": 0.0},
        "requires_doctor": True,
        "leaves": ("mana_petrification", "severe"),  # không bao giờ tới được (chance 0.0) — giữ để code cũ tra được.
    },
    "hoi_suc_tich_cuc": {
        "display_name": "💔 Hồi Sức Tích Cực (ICU)",
        "cures": ["organ_failure"],
        "success_chance_by_severity": {"mild": 0.7, "moderate": 0.45, "severe": 0.25},
        "requires_doctor": True,
    },
}


# ---------------------------------------------------------------
# LỚP VŨ KHÍ -> LOẠI SÁT THƯƠNG mặc định (dùng khi KHÔNG có `forced_injury_key`).
# ⚠️ "blunt" giờ khớp CẢ "gay_xuong" LẪN "chan_dong_nao" (cả 2 đều khai damage_types=
# ["blunt"]) — roll_injury_from_damage() tự random.choice() giữa 2 ứng viên, KHÔNG cần
# sửa gì ở bảng này hay ở code combat.
# ---------------------------------------------------------------
WEAPON_CLASS_DAMAGE_TYPE: dict[str, str] = {
    "longsword": "slash", "greatsword": "slash", "katana": "slash",
    "dagger": "slash", "scythe": "slash", "axe": "slash", "disc": "slash",
    "rapier": "pierce", "spear": "pierce", "bow": "pierce", "crossbow": "pierce",
    # Đập/va chạm -> Gãy Xương HOẶC Chấn Động Não (50/50 ngẫu nhiên, xem docstring đầu file).
    "hammer": "blunt", "pillar": "blunt", "fist": "blunt", "fan": "blunt",
}


# ---------------------------------------------------------------
# 🎯 BẢNG "CHIÊU NÀO GÂY THƯƠNG TỔN GÌ" — KHÔNG thay đổi trong bản này.
# ---------------------------------------------------------------
def _sev_by_mastery(level: int) -> str:
    return "mild" if level <= 12 else ("moderate" if level <= 21 else "severe")


SKILL_INJURIES: dict[str, dict] = {
    **{k: {"injury_key": "bleeding", "chance": c, "severity": _sev_by_mastery(lv)} for k, lv, c in [
        ("katana_01", 3, 0.5), ("katana_04", 12, 0.5), ("katana_05", 15, 0.6),
        ("katana_07", 21, 0.7), ("katana_10", 30, 0.8),
        ("axe_04", 12, 0.55), ("axe_07", 21, 0.7), ("axe_10", 30, 0.8),
        ("disc_04", 12, 0.5), ("disc_07", 21, 0.65), ("disc_08", 24, 0.65), ("disc_10", 30, 0.8),
    ]},
    **{k: {"injury_key": "poison", "chance": c, "severity": _sev_by_mastery(lv)} for k, lv, c in [
        ("dagger_04", 12, 0.6), ("dagger_06", 18, 0.6), ("dagger_08", 24, 0.7), ("dagger_10", 30, 0.85),
    ]},
    **{k: {"injury_key": "hypothermia", "chance": 0.5, "severity": None} for k in [
        "blizzard_makoto", "eternal_death_blizzard", "sleeping_blizzard_undine",
        "cocytus_world_hell_ira", "ice_world", "ice_floor", "ice_block", "ice_prison_sofia",
        "frost_house_spirit_arm", "frost_seal_saint", "water_magic_cold",
        "twin_ice_dragon_dance_sofia", "ice_dragon_swarm_sofia", "ice_phoenix_sofia",
    ]},
    **{k: {"injury_key": "drowning", "chance": 0.5, "severity": None} for k in [
        "water_prison_undine", "water_prison_king", "thousand_meter_depth", "deep_sea_abyss",
    ]},
    **{k: {"injury_key": "bleeding", "chance": 0.45, "severity": None} for k in [
        "water_jet_cutter_undine", "water_slash_armament", "ice_blade_edge",
        "infinite_ice_blades", "ice_sword", "hundred_ice_arrows_sofia",
    ]},
    **{k: {"injury_key": "burn", "chance": 0.6, "severity": None} for k in [
        "fireball", "grand_flare", "fire_phoenix", "fire_king_magic",
    ]},
    # 🔮 Ma Thuật Trung Cấp (data/magic_path.py::S2_PERSONAL_SKILLS) — gắn thương tổn hợp tính chất từng phép.
    "fire_cannon_mid": {"injury_key": "burn", "chance": 0.7, "severity": None},        # Hoả Pháo
    "wind_cutter_mid": {"injury_key": "bleeding", "chance": 0.5, "severity": None},    # Phong Nhận (3 lưỡi cứa)
    "rock_cannon_mid": {"injury_key": "gay_xuong", "chance": 0.5, "severity": None},   # Nham Đạn Pháo (đạn đá nén đặc)
    **{k: {"injury_key": "electrocution", "chance": 0.6, "severity": None} for k in [
        "lightning_spear", "sun_magic_thunder", "sun_magic_lightning_sword",
    ]},
}


def get_skill_injury(skill_key: str | None) -> dict | None:
    if not skill_key:
        return None
    return SKILL_INJURIES.get(skill_key)


def damage_type_for_weapon_class(class_key: str | None) -> str | None:
    return WEAPON_CLASS_DAMAGE_TYPE.get(class_key) if class_key else None


def get_injury_type(injury_key: str) -> dict | None:
    return INJURY_TYPES.get(injury_key)


def get_treatment(treatment_key: str) -> dict | None:
    return TREATMENTS.get(treatment_key)


def treatment_key_for_injury(injury_key: str) -> str | None:
    info = get_injury_type(injury_key)
    return info["treatment_key"] if info is not None else None


def injury_display_name(injury_key: str) -> str:
    info = get_injury_type(injury_key)
    return info["display_name"] if info is not None else f"❓ {injury_key} (thương tổn đã ngừng hỗ trợ)"