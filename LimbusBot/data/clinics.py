"""data/clinics.py

Database "Phòng Khám" (Clinic) — CÁC phòng khám roleplay, do NGƯỜI CHƠI làm "Bác Sĩ"
(role riêng theo TỪNG phòng khám, xem config.py::CLINIC_DOCTOR_ROLE_IDS) dùng lệnh
`!treat` (cogs/clinic.py) để điều trị Sinh Mệnh Tuần (Hardcore HP, core/economy.py) cho
1 người chơi khác — mức độ chấn thương/thủ thuật cần dùng được TỰ ĐỘNG suy ra từ ĐÚNG
Sinh Mệnh Tuần HIỆN TẠI của bệnh nhân (xem core/clinic.py::SEVERITY_TIERS), Bác Sĩ
KHÔNG tự chọn "món điều trị" như Chủ Quán chọn món ăn — 1 phòng khám không có menu
riêng, chỉ khác nhau ở TÊN/HÌNH ẢNH roleplay và role Bác Sĩ nào được phép chữa ở đó.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/shops.py, data/artifacts.py. config.py IMPORT NGƯỢC lại `CLINIC_KEYS` ở đây (để tự
sinh `CLINIC_DOCTOR_<KEY>_ROLE_ID` trong .env cho TỪNG phòng khám) — nên module này
TUYỆT ĐỐI không được import config.py, tránh vòng lặp import.

===================================================================
➕ THÊM 1 PHÒNG KHÁM MỚI — CHỈ CẦN SỬA Ở ĐÂY, không cần đụng gì tới cogs/clinic.py:
===================================================================
    1. Thêm 1 entry mới vào CLINICS bên dưới, key là 1 chuỗi ngắn KHÔNG dấu/KHÔNG
       khoảng trắng (VD "phong_kham_hoa_binh") — key này chính là `clinic_key` người
       chơi gõ ở lệnh `!treat <clinic_key> ...` / `/clinics`.
    2. Điền "display_name" (tên hiển thị kèm emoji).
    3. Admin tạo 1 role Discord thật cho Bác Sĩ MỚI, rồi điền vào `.env`:
           CLINIC_DOCTOR_<KEY_VIẾT_HOA>_ROLE_ID=<id_role>
       VD key "phong_kham_moi" -> biến `.env` là `CLINIC_DOCTOR_PHONG_KHAM_MOI_ROLE_ID`.
       config.py TỰ ĐỘNG sinh biến .env tương ứng cho MỌI key có trong CLINICS (xem
       config.py::CLINIC_DOCTOR_ROLE_IDS) — không cần sửa gì thêm ở config.py.
    Để trống (0) role của phòng khám nào -> `!treat` của phòng khám đó báo "chưa cấu
    hình role Bác Sĩ", KHÔNG làm crash bot, KHÔNG ảnh hưởng các phòng khám khác.
"""

CLINICS: dict[str, dict] = {
    "phong_kham_hoa_binh": {
        "display_name": "🏥 Phòng Khám Hoà Bình",
        "description": "Phòng khám tư nhỏ, thân thiện — nơi đa số Fixer ghé băng bó sau mỗi trận.",
    },
    "benh_vien_da_khoa_thanh_pho": {
        "display_name": "🚑 Bệnh Viện Đa Khoa Thành Phố",
        "description": "Cơ sở lớn, đầy đủ trang thiết bị — nơi duy nhất đủ sức xử lý ca Nguy Kịch.",
    },
}

CLINIC_KEYS: list[str] = list(CLINICS.keys())


def get_clinic(clinic_key: str) -> dict | None:
    """Data của 1 phòng khám theo key, None nếu key lạ/không tồn tại."""
    return CLINICS.get(clinic_key)


def clinic_display_name(clinic_key: str) -> str:
    """Tên hiển thị an toàn — trả về chính `clinic_key` (kèm dấu ❓) nếu key lạ."""
    clinic = get_clinic(clinic_key)
    return clinic["display_name"] if clinic is not None else f"❓ {clinic_key} (phòng khám không tồn tại)"
