"""core/clinic.py

Logic THUẦN (KHÔNG import discord) cho hệ "Phòng Khám" — điều trị Sinh Mệnh Tuần
(Hardcore HP, core/economy.py) theo ĐÚNG mức độ chấn thương hiện tại của bệnh nhân, TỰ
ĐỘNG suy ra từ Sinh Mệnh Tuần lúc gọi lệnh (KHÔNG cho Bác Sĩ tự chọn mức độ — tránh
"chọn mức nhẹ cho chắc ăn" khi bệnh nhân thực ra đang Nguy Kịch).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py,
core/gacha.py, core/lcorp_ranks.py. cogs/clinic.py tự lo build embed/lệnh.

===================================================================
BẢN CẬP NHẬT NÀY — TÍNH THEO % TRẦN, KHÔNG CÒN NGƯỠNG HP TUYỆT ĐỐI CỐ ĐỊNH:
===================================================================
Từ khi core/economy.py::hardcore_hp_cap() cho phép trần Sinh Mệnh Tuần TĂNG theo
Level user (core/user_level.py) thay vì luôn luôn = 100, 5 mức độ chấn thương dưới
đây được đổi sang tính theo **% trần HIỆN TẠI của đúng người đó**
(percent = hp / hardcore_hp_cap(bot, user_id) * 100), KHÔNG còn so trực tiếp với
ngưỡng HP tuyệt đối 1-15/16-35/... như trước — nếu không đổi, người Level cao (trần
200-300+) sẽ gần như KHÔNG BAO GIỜ rơi vào "Nguy Kịch"/"Chấn Thương Nặng" dù thực ra
đang rất ít máu theo tỉ lệ, khiến Phòng Khám mất tác dụng đúng lúc cần nhất.

Các con số dưới đây (1-15, 16-35, 36-65, 66-99) và heal_amount (30, 55, 35, 20, 10)
VẪN GIỮ NGUYÊN GIÁ TRỊ — chỉ đổi ĐƠN VỊ từ "điểm HP tuyệt đối" sang "% trần" (heal
cũng tính bằng % trần rồi quy đổi ngược ra số HP thật lúc hồi, xem attempt_treatment()).
Nhờ vậy hành vi ở Level 1 (trần = HARDCORE_MAX_HP = 100) giữ NGUYÊN Y HỆT bản cũ,
chỉ khác biệt xuất hiện ở người Level > 1.

    0.  hp <= 0             — 💀 Đã Cạn (lâm sàng "chết", đang bị khoá lệnh)
                              -> ⛔ BÁC SĨ KHÔNG CỨU ĐƯỢC NỮA (đã chết thì hết cách):
                              attempt_treatment() trả ok=False, reason="dead", KHÔNG
                              roll, KHÔNG cộng/trừ gì. Chỉ còn 2 đường sống lại: Admin
                              hồi sinh tay, hoặc sang tuần ISO mới nếu công tắc
                              `!week_revive` đang BẬT (core/economy.py). Tier "zero" bên
                              dưới GIỮ LẠI chỉ để get_severity_tier() vẫn phân loại/hiển thị
                              được "Đã Cạn" — các trường procedure_name/success_chance/
                              heal_amount của nó KHÔNG còn được dùng để điều trị.
    1.  1-15% trần          — 🩸 Nguy Kịch
                              -> Đại Phẫu Khẩn Cấp, ĐÚNG 50/50 (50% thành công), hồi
                              55% trần nếu thành công, THẤT BẠI thì rớt thẳng về 0
                              ("chết trên bàn mổ" — coi như cạn hẳn Sinh Mệnh Tuần, bị
                              khoá y hệt tử trận Dungeon quá nhiều lần).
    2.  16-35% trần         — 🚑 Chấn Thương Nặng
                              -> Phẫu Thuật Tiêu Chuẩn, 100% thành công (không rủi ro
                              chết), hồi 35% trần.
    3.  36-65% trần         — 🩹 Chấn Thương Trung Bình
                              -> Điều Trị/Băng Bó thường (KHÔNG cần phẫu thuật), 100%
                              thành công, hồi 20% trần.
    4.  66-99% trần         — 💊 Chấn Thương Nhẹ
                              -> Sơ Cứu nhẹ, 100% thành công, hồi 10% trần.
    (hp >= trần)            — 💪 Khoẻ Mạnh — KHÔNG có gì để điều trị, `attempt_treatment()`
                              trả về ok=False, reason="healthy".

⚠️ get_severity_tier(hp, cap) giờ BẮT BUỘC truyền `cap` (trần THẬT của đúng người đó,
economy.hardcore_hp_cap(bot, user_id)) — CỐ Ý KHÔNG đặt giá trị mặc định ngầm, để bất
kỳ chỗ gọi nào (VD cogs/clinic.py — nếu đang gọi trực tiếp get_severity_tier(hp) để
tiền-kiểm-tra quyền Y Tá TRƯỚC khi gọi attempt_treatment(), xem config.py dòng ghi chú
CLINIC_NURSE_*_ROLE_ID) LỠ QUÊN cập nhật sẽ báo lỗi NGAY (TypeError thiếu tham số) thay
vì âm thầm tính SAI mức độ (rủi ro cho phép Y Tá xử lý nhầm 1 ca thật ra cần phẫu thuật
chỉ vì tính theo ngưỡng tuyệt đối cũ). Nếu cogs/clinic.py đang gọi hàm này, SỬA lại
thành `get_severity_tier(hp, economy.hardcore_hp_cap(bot, patient_id))`.

⚠️ Đây là hồi Sinh Mệnh Tuần (Hardcore HP) — HOÀN TOÀN KHÁC HP-trong-1-trận-đấu
(player["hp"] của core/battle.py/core/dungeon_battle.py, hồi bằng cách khác, không
liên quan gì tới hệ này) và cũng KHÁC Đói/Khát (core/hunger.py, hồi bằng đồ ăn/uống ở
core/inventory.py + cogs/tavern.py). 3 thanh số liệu SONG SONG, ĐỘC LẬP nhau.
"""
import random

from core import economy

# Giữ nguyên tên hằng số này để không phá bất kỳ chỗ nào khác lỡ import
# HEALTHY_MIN_HP trực tiếp — giá trị 100 giờ đóng vai trò "100% trần" (ngưỡng % để so
# sánh), KHÔNG còn là 1 mốc HP tuyệt đối cố định nữa (xem docstring đầu file).
HEALTHY_MIN_HP = economy.HARDCORE_MAX_HP  # 100 — mốc % (100%) coi là khoẻ mạnh.

SEVERITY_TIERS: list[dict] = [
    {
        "key": "zero",
        "label": "💀 Đã Cạn (Lâm Sàng Chết)",
        "min_hp": None,   # hp <= 0, xử lý riêng ở get_severity_tier()
        "max_hp": 0,
        "procedure_name": "Cấp Cứu Hồi Sinh",
        "requires_surgery": True,
        "success_chance": 0.35,
        "heal_amount": 30,       # % TRẦN — xem attempt_treatment() để biết cách quy đổi ra HP thật.
        "fail_to_zero": False,   # đã ở 0 sẵn, thất bại thì cứ để nguyên, không "tệ hơn".
    },
    {
        "key": "critical",
        "label": "🩸 Nguy Kịch",
        "min_hp": 1,          # % TRẦN, không phải HP tuyệt đối — xem docstring đầu file.
        "max_hp": 15,         # % TRẦN.
        "procedure_name": "Đại Phẫu Khẩn Cấp",
        "requires_surgery": True,
        "success_chance": 0.5,
        "heal_amount": 55,    # % TRẦN.
        "fail_to_zero": True,    # ĐÚNG "50/50 tỉ lệ sống chết" — thất bại rớt thẳng về 0.
    },
    {
        "key": "severe",
        "label": "🚑 Chấn Thương Nặng",
        "min_hp": 16,         # % TRẦN.
        "max_hp": 35,         # % TRẦN.
        "procedure_name": "Phẫu Thuật Tiêu Chuẩn",
        "requires_surgery": True,
        "success_chance": 1.0,   # phẫu thuật nhưng KHÔNG rủi ro chết.
        "heal_amount": 35,    # % TRẦN.
        "fail_to_zero": False,
    },
    {
        "key": "moderate",
        "label": "🩹 Chấn Thương Trung Bình",
        "min_hp": 36,         # % TRẦN.
        "max_hp": 65,         # % TRẦN.
        "procedure_name": "Điều Trị & Băng Bó",
        "requires_surgery": False,
        "success_chance": 1.0,
        "heal_amount": 20,    # % TRẦN.
        "fail_to_zero": False,
    },
    {
        "key": "mild",
        "label": "💊 Chấn Thương Nhẹ",
        "min_hp": 66,                  # % TRẦN.
        "max_hp": HEALTHY_MIN_HP - 1,  # % TRẦN (99%).
        "procedure_name": "Sơ Cứu",
        "requires_surgery": False,
        "success_chance": 1.0,
        "heal_amount": 10,    # % TRẦN.
        "fail_to_zero": False,
    },
]

HEALTHY_TIER: dict = {
    "key": "healthy",
    "label": "💪 Khoẻ Mạnh",
    "procedure_name": None,
    "requires_surgery": False,
    "success_chance": 1.0,
    "heal_amount": 0,
    "fail_to_zero": False,
}


def get_severity_tier(hp: int, cap: int) -> dict:
    """Tra ĐÚNG 1 mức độ chấn thương ứng với Sinh Mệnh Tuần `hp` hiện tại, SO VỚI TRẦN
    THẬT `cap` của đúng người đó (economy.hardcore_hp_cap(bot, user_id) — KHÔNG được
    tự ý truyền hằng số cố định, vì trần tăng theo Level user, xem docstring đầu file).
    LUÔN trả về 1 dict hợp lệ (không None), kể cả hp âm bất thường (rơi về tier "zero")
    hoặc hp vượt `cap` bất thường (rơi về HEALTHY_TIER).

    `cap` <= 0 (dữ liệu lỗi, không nên xảy ra) được kẹp về 1 để tránh chia cho 0."""
    if hp <= 0:
        return SEVERITY_TIERS[0]
    if hp >= cap:
        return HEALTHY_TIER
    safe_cap = max(1, cap)
    percent = (hp / safe_cap) * 100
    for tier in SEVERITY_TIERS[1:]:
        if tier["min_hp"] <= percent <= tier["max_hp"]:
            return tier
    return HEALTHY_TIER  # an toàn dự phòng, không nên tới được đây với data hợp lệ.


def attempt_treatment(bot, patient_id: int) -> dict:
    """Bác Sĩ điều trị cho `patient_id` — TỰ ĐỘNG tra mức độ theo % Sinh Mệnh Tuần
    hiện tại so với TRẦN THẬT của người đó (get_severity_tier(), scaling theo Level —
    xem docstring đầu file), roll thành/bại theo `success_chance` của tier đó, rồi
    CỘNG/TRỪ THẲNG Sinh Mệnh Tuần qua core/economy.py (tái dùng admin_add_hardcore_hp()/
    admin_remove_hardcore_hp() — 2 hàm đó chỉ đơn thuần cộng/trừ có kẹp trần/sàn, tên
    "admin_" là lịch sử từ lúc chỉ Admin gọi, giờ Bác Sĩ gọi qua đây cũng hợp lệ).

    `heal_amount` của mỗi tier là % TRẦN (không phải số HP tuyệt đối) — quy đổi ngược
    ra số HP thật NGAY TẠI ĐÂY bằng `round(tier["heal_amount"] / 100 * cap)` trước khi
    gọi admin_add_hardcore_hp(), để người Level cao (trần lớn hơn) được hồi tương ứng
    nhiều HP thật hơn, đúng tỉ lệ % đã định nghĩa.

    Trả về dict:
        {"ok": True, "tier": dict, "success": bool, "hp_before": int, "hp_after": int,
         "heal_amount": int (số HP THẬT vừa hồi nếu thành công, 0 nếu thất bại)}
        — "ok": False, "reason": "healthy" nếu bệnh nhân đang ĐẦY Sinh Mệnh Tuần, KHÔNG
        có gì để điều trị (KHÔNG trừ/cộng gì, không tốn lượt Bác Sĩ).
        — "ok": False, "reason": "dead" nếu bệnh nhân ĐÃ CHẾT (Sinh Mệnh Tuần <= 0) — Bác
        Sĩ không cứu được, KHÔNG trừ/cộng gì. Cùng hình dạng dict với "healthy".
    """
    cap = economy.hardcore_hp_cap(bot, patient_id)
    hp_before = economy.get_hardcore_hp(bot, patient_id)
    tier = get_severity_tier(hp_before, cap)

    if tier["key"] == "healthy":
        return {"ok": False, "reason": "healthy", "tier": tier, "hp_before": hp_before, "hp_after": hp_before}

    # ⛔ Đã chết (hp <= 0, tier "zero") — không cứu được, xem docstring đầu file.
    if hp_before <= 0:
        return {"ok": False, "reason": "dead", "tier": tier, "hp_before": hp_before, "hp_after": hp_before}

    success = random.random() < tier["success_chance"]
    heal_amount_real = 0

    if success:
        heal_amount_real = max(1, round(tier["heal_amount"] / 100 * cap))
        hp_after = economy.admin_add_hardcore_hp(bot, patient_id, heal_amount_real)
    elif tier.get("fail_to_zero"):
        hp_after = economy.admin_remove_hardcore_hp(bot, patient_id)  # amount=None -> về thẳng 0.
    else:
        hp_after = hp_before  # tier 100% thành công không bao giờ rơi vào nhánh này.

    return {
        "ok": True,
        "reason": None,
        "tier": tier,
        "success": success,
        "hp_before": hp_before,
        "hp_after": hp_after,
        "heal_amount": heal_amount_real,
    }