"""Hằng số cấu hình dùng chung cho toàn bộ bot: token, prefix, màu embed, link ảnh..."""
import os
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------
# Bot config
# ---------------------------------------------------------------
BOT_TOKEN = os.getenv("BOT_TOKEN")
COMMAND_PREFIX = "!"

# ID Discord của Creator/Owner — dùng cho cơ chế ưu tiên xúc xắc khi đấu với Creator.
# Thêm dòng CREATOR_ID=<user_id_của_bạn> vào file .env
CREATOR_ID = int(os.getenv("CREATOR_ID", 0))

# ---------------------------------------------------------------
# Role ID — Hệ thống Đợt Tràn Ô Nhiễm / Fixer / Cầu Nguyện (cogs/apocalypse.py)
# ---------------------------------------------------------------
# ĐANG ĐỂ TRỐNG (0) — Admin tự tạo role thật trong Discord rồi điền ID vào .env:
#   TIN_DO_ROLE_ID=<id_role_Tín_Đồ>
#   BACH_TU_TE_ROLE_ID=<id_role_Bạch_Tư_Tế>
#   FIXER_OFFICE_ROLE_ID=<id_role_Office_của_Fixer>
# Các lệnh liên quan (/pray, /fixer_quest_assign...) sẽ báo lỗi "cần role..." cho tới khi
# có ID thật. Riêng /fixer_quest (xem Quest của CHÍNH mình) KHÔNG cần role Office, chỉ
# cần đã có Chứng Chỉ Fixer — chỉ /fixer_quest_assign (Office giao Quest cho NGƯỜI KHÁC)
# mới bắt buộc role Office (xem cogs/apocalypse.py).
TIN_DO_ROLE_ID = int(os.getenv("TIN_DO_ROLE_ID", 0))
BACH_TU_TE_ROLE_ID = int(os.getenv("BACH_TU_TE_ROLE_ID", 0))
FIXER_OFFICE_ROLE_ID = int(os.getenv("FIXER_OFFICE_ROLE_ID", 0))

# 🎨 Color Fixer — danh xưng THỦ CÔNG, cao hơn Grade 1, Admin tự tuyển qua
# `/fixer_color_grant` (xem core/fixer.py, cogs/apocalypse.py) — KHÁC với FIXER_ROLE_ID
# bên dưới (role đó bot TỰ ĐỘNG gán khi qua thử thách Grade bình thường). Để trống (0)
# nếu chỉ muốn lưu nội bộ (bot.fixer_color_fixers), không cần gán role Discord riêng:
#   COLOR_FIXER_ROLE_ID=<id_role_Color_Fixer>
COLOR_FIXER_ROLE_ID = int(os.getenv("COLOR_FIXER_ROLE_ID", 0))

# 2 role dưới đây bot TỰ ĐỘNG gán/gỡ (KHÁC với FIXER_OFFICE_ROLE_ID ở trên — Office vẫn
# do Admin tự chọn người, không tự động, vì đó là vị trí "duy trì" cần Admin tin tưởng):
#   FIXER_ROLE_ID=<id_role_Fixer>       -> tự gán ngay khi /fixer_trial_claim thành công
#   CORRUPTED_ROLE_ID=<id_role_Ăn_Mòn>  -> tự gán khi tràn thanh Ăn Mòn, tự gỡ sau 7 ngày
# ⚠️ Bot cần quyền "Manage Roles" VÀ role của bot phải nằm CAO HƠN 2 role này trong danh
# sách Roles của server, nếu không Discord sẽ chặn gán/gỡ (bot tự bắt lỗi, không crash,
# nhưng sẽ không có tác dụng cho tới khi bạn sắp lại thứ tự role).
FIXER_ROLE_ID = int(os.getenv("FIXER_ROLE_ID", 0))
CORRUPTED_ROLE_ID = int(os.getenv("CORRUPTED_ROLE_ID", 0))

# 💀 Role RIÊNG cho người ĐANG cạn Sinh Mệnh Tuần (Hardcore HP = 0, xem core/economy.py
# HARDCORE_*) — bot TỰ ĐỘNG gán role này (xem main.py::hardcore_dead_role_sync_loop(),
# chạy định kỳ, xem docstring hàm đó để biết độ trễ tối đa). Khi gán: bot TƯỚC HẾT toàn
# bộ role hiện có của người đó (trừ những role bot không đủ quyền động tới) và LƯU LẠI
# để trả đúng khi họ hồi lại Sinh Mệnh Tuần (reset tuần ISO mới, hoặc được Admin
# /hardcore_hp_add / /hardcore_hp_bandage hồi) — lúc đó bot gỡ role Đã Chết và trả lại
# ĐÚNG những role đã tước lúc "chết", không phải trả tất cả role hiện có của server.
# Admin tự tạo role thật trong Discord rồi điền ID vào .env:
#   DEAD_ROLE_ID=<id_role_Đã_Chết>
# ⚠️ Việc "role này không xem được kênh nào" phải tự cấu hình THỦ CÔNG ngay trên role đó
# trong Discord (Server Settings -> Roles -> role Đã Chết -> tắt quyền "View Channel" ở
# từng kênh muốn giấu, hoặc tắt ở cấp Category). Bot KHÔNG tự động sửa quyền kênh nào cả.
# Cùng giới hạn thứ bậc role như FIXER_ROLE_ID/CORRUPTED_ROLE_ID phía trên — bot cần
# quyền "Manage Roles" VÀ role của bot phải nằm CAO HƠN role Đã Chết TRONG DANH SÁCH
# Roles, nếu không Discord sẽ chặn gán/gỡ (bot tự bắt lỗi, không crash, nhưng sẽ không có
# tác dụng cho tới khi bạn sắp lại thứ tự role). Role nào của người chơi nằm CAO HƠN role
# bot thì bot KHÔNG tước được (Discord chặn), sẽ tự bỏ qua và giữ nguyên role đó trên
# người chơi thay vì báo lỗi. Để trống (0, mặc định) -> tắt hẳn tính năng này.
DEAD_ROLE_ID = int(os.getenv("DEAD_ROLE_ID", 0))

# Role RIÊNG gán cho TOÀN BỘ thành viên server khi Admin kích hoạt Tận Thế/Cơn Mưa Ăn
# Mòn (Admin tự tạo role thật trong Discord rồi điền ID vào .env):
#   TAN_THE_ROLE_ID=<id_role_Tận_Thế>
# KHÁC với CORRUPTED_ROLE_ID (chỉ gán riêng người ĐANG bị Ăn Mòn cá nhân) — role này mang
# tính "cả server cùng chịu ảnh hưởng Tận Thế", dùng cho /apoc_admin_test (xem
# cogs/apocalypse.py) để test hiệu ứng gán role hàng loạt mà không cần chờ escaped_count
# leo thật tới ngưỡng.
TAN_THE_ROLE_ID = int(os.getenv("TAN_THE_ROLE_ID", 0))

# 🎖️ Role RIÊNG cho từng Fixer Grade (1 = khó nhất -> 9 = dễ nhất), CỘNG THÊM vào
# FIXER_ROLE_ID chung ở trên khi qua /fixer_trial_claim (xem cogs/apocalypse.py) — role
# Grade cũ (nếu có từ lần đạt trước) KHÔNG bị thu hồi. KHÔNG BẮT BUỘC điền đủ 9 dòng:
# Grade nào không điền ID (hoặc để 0) thì code tự bỏ qua, không lỗi, không cảnh báo — chỉ
# đơn giản là Grade đó không có role riêng, vẫn lưu/tính Grade bình thường qua
# fixer_certificates + fixer_grades_achieved.
#   FIXER_GRADE_1_ROLE_ID=<id_role_Fixer_Grade_1>
#   FIXER_GRADE_2_ROLE_ID=<id_role_Fixer_Grade_2>
#   ... (tương tự tới FIXER_GRADE_9_ROLE_ID)
# ⚠️ Cùng giới hạn thứ bậc role như FIXER_ROLE_ID/CORRUPTED_ROLE_ID phía trên — bot cần
# quyền Manage Roles VÀ role bot phải nằm CAO HƠN toàn bộ 9 role này.
FIXER_GRADE_ROLE_IDS: dict[int, int] = {
    grade: int(os.getenv(f"FIXER_GRADE_{grade}_ROLE_ID", 0)) for grade in range(1, 10)
}

# ---------------------------------------------------------------
# ⚔️ Role "Hiệp Sĩ" — dùng CÙNG với Fixer Grade (core/fixer.py::best_grade()) để suy
# ra lớp Chức Nghiệp "knight" cho hệ buff stat theo Level (core/user_level.py::
# CLASS_STAT_MULTIPLIERS, cogs/soul_book.py::_resolve_stat_class()) — 1 người được
# tính là Hiệp Sĩ nếu ĐÃ đạt ít nhất 1 Fixer Grade HOẶC đang giữ ÍT NHẤT 1 trong các
# role dưới đây (không cần cả 2). Đánh số 1-5 để gán được NHIỀU role Hiệp Sĩ khác
# nhau (VD theo môn phái/chi nhánh riêng) — để trống (0) role nào không dùng tới,
# KHÔNG bắt buộc điền đủ cả 5.
# Thêm vào .env:
#   KNIGHT_ROLE_1_ID=<id_role_hiệp_sĩ_1>
#   KNIGHT_ROLE_2_ID=<id_role_hiệp_sĩ_2>
#   ... (tới KNIGHT_ROLE_5_ID)
# ---------------------------------------------------------------
KNIGHT_ROLE_IDS: dict[int, int] = {
    i: int(os.getenv(f"KNIGHT_ROLE_{i}_ID", 0)) for i in range(1, 6)
}

# ☣️ Role RIÊNG cho từng "Cấp Ăn Mòn" (Zayin -> Teth -> He -> Waw -> Aleph, xem
# core/corrosion_tiers.py) — gán TỰ ĐỘNG song song với FIXER_GRADE_ROLE_IDS/
# COLOR_FIXER_ROLE_ID mỗi khi 1 người đạt Grade mới (hoặc được phong Color Fixer) VÀ
# đang là thực thể Ăn Mòn (bot.corrosion_states[uid].is_corrupted=True) — xem
# cogs/apocalypse.py::_sync_corrosion_tier_roles(). Role Cấp CŨ (nếu có từ Grade cũ
# thấp hơn) KHÔNG bị thu hồi khi lên Cấp mới, giống cách FIXER_GRADE_ROLE_IDS không thu
# hồi role Grade cũ. Admin tự tạo role thật trong Discord rồi điền ID vào .env:
#   CORROSION_TIER_ZAYIN_ROLE_ID=<id>   CORROSION_TIER_TETH_ROLE_ID=<id>
#   CORROSION_TIER_HE_ROLE_ID=<id>      CORROSION_TIER_WAW_ROLE_ID=<id>
#   CORROSION_TIER_ALEPH_ROLE_ID=<id>
# Để trống (0) thì Cấp đó không có role riêng, vẫn tính/lưu Cấp bình thường qua
# core/corrosion_tiers.py — không lỗi, không cảnh báo.
CORROSION_TIER_ROLE_IDS: dict[str, int] = {
    tier: int(os.getenv(f"CORROSION_TIER_{tier.upper()}_ROLE_ID", 0))
    for tier in ("zayin", "teth", "he", "waw", "aleph")
}

# 🏷️ Role RIÊNG cho Nhãn Quản Thúc song song (Safe -> Euclid -> Keter -> Thaumiel ->
# Apollyon, xem core/corrosion_tiers.py::TIER_TO_CONTAINMENT) — LUÔN gán CÙNG LÚC với
# role Cấp Ăn Mòn tương ứng ở trên (1 Cấp <-> đúng 1 Nhãn Quản Thúc, không lệch cặp).
# Admin tự tạo role thật trong Discord rồi điền ID vào .env:
#   CORROSION_CLASS_SAFE_ROLE_ID=<id>       CORROSION_CLASS_EUCLID_ROLE_ID=<id>
#   CORROSION_CLASS_KETER_ROLE_ID=<id>      CORROSION_CLASS_THAUMIEL_ROLE_ID=<id>
#   CORROSION_CLASS_APOLLYON_ROLE_ID=<id>
CORROSION_CONTAINMENT_ROLE_IDS: dict[str, int] = {
    cls_key: int(os.getenv(f"CORROSION_CLASS_{cls_key.upper()}_ROLE_ID", 0))
    for cls_key in ("safe", "euclid", "keter", "thaumiel", "apollyon")
}

# ---------------------------------------------------------------
# 🎵 Nhạc nền Voice Channel cho Dungeon/Đợt Tràn (core/dungeon_voice.py) — CHỈ cần cấu
# hình nếu `ffmpeg` KHÔNG nằm sẵn trong PATH hệ thống (VD Windows, thêm ffmpeg vào PATH
# hay bị lỗi vặt/phải mở lại terminal). Để trống (mặc định "ffmpeg") thì bot tự tìm
# ffmpeg qua PATH như bình thường — chỉ cần điền khi bot báo lỗi "ffmpeg was not found"
# dù bạn ĐÃ cài ffmpeg. Trỏ THẲNG tới file .exe (Windows) hoặc file thực thi (Linux/Mac),
# KHÔNG phải thư mục chứa nó:
#   FFMPEG_PATH=C:\ffmpeg\bin\ffmpeg.exe
# (Linux/Mac thường không cần set, `ffmpeg` cài qua apt/brew đã tự nằm sẵn trong PATH.)
# ---------------------------------------------------------------
FFMPEG_PATH = os.getenv("FFMPEG_PATH", "ffmpeg")

# ---------------------------------------------------------------
# 🍽️ Thanh Đói/Khát + Hệ Quán (core/hunger.py, cogs/tavern.py, data/shops.py) — mỗi
# quán roleplay (data/shops.py::SHOPS) có 1 role "Chủ Quán" RIÊNG, CHỈ người mang đúng
# role đó (hoặc Admin server) mới dùng được `!give <quán> ...` để tặng món cho khách.
# Chủ quán thu tiền qua bot tiền tệ KHÁC (UnbelievaBoat, ₡ — xem EMOJI_COST bên dưới),
# KHÔNG qua ví Lunacy/Vé Quay của bot này, nên `!give` không đụng gì tới core/economy.py.
#
# ⚙️ TỰ ĐỘNG SINH biến .env cho TỪNG quán đang có trong data/shops.py::SHOP_KEYS — thêm
# 1 quán mới trong data/shops.py là TỰ ĐỘNG có thêm 1 dòng biến .env tương ứng ở đây,
# KHÔNG cần sửa gì thêm ở config.py. Admin tự tạo role Discord thật cho từng quán rồi
# điền vào `.env` (KEY viết hoa, khớp đúng key quán trong data/shops.py::SHOPS):
#   SHOP_OWNER_QUAN_RUOU_VEN_DUONG_ROLE_ID=<id_role_chủ_quán_rượu>
#   SHOP_OWNER_QUAN_AN_LIEN_CHUNG_ROLE_ID=<id_role_chủ_quán_ăn>
# Để trống (0) quán nào -> `!give` của quán đó báo "chưa cấu hình role Chủ Quán", KHÔNG
# làm crash bot, KHÔNG ảnh hưởng các quán khác — Admin vẫn luôn dùng `!give` được dù
# role chưa cấu hình (xem cogs/tavern.py::_can_manage_shop()).
# ---------------------------------------------------------------
from data.shops import SHOP_KEYS

SHOP_OWNER_ROLE_IDS: dict[str, int] = {
    shop_key: int(os.getenv(f"SHOP_OWNER_{shop_key.upper()}_ROLE_ID", 0))
    for shop_key in SHOP_KEYS
}

# ---------------------------------------------------------------
# ⚕️ Hệ Phòng Khám (core/clinic.py, cogs/clinic.py, data/clinics.py) — mirror ĐÚNG kiến
# trúc SHOP_OWNER_ROLE_IDS ở trên: mỗi phòng khám roleplay (data/clinics.py::CLINICS)
# có 1 role "Bác Sĩ" RIÊNG, CHỈ người mang đúng role đó (hoặc Admin server) mới dùng
# được `!treat <phòng_khám> ...` để điều trị Sinh Mệnh Tuần (Hardcore HP) cho người
# khác — mức độ chấn thương (Nguy Kịch/Nặng/Trung Bình/Nhẹ) do bot TỰ suy ra theo Sinh
# Mệnh Tuần hiện tại của bệnh nhân, Bác Sĩ không tự chọn được.
#
# ⚙️ TỰ ĐỘNG SINH biến .env cho TỪNG phòng khám đang có trong data/clinics.py::
# CLINIC_KEYS — thêm 1 phòng khám mới trong data/clinics.py là TỰ ĐỘNG có thêm 1 dòng
# biến .env tương ứng ở đây, KHÔNG cần sửa gì thêm ở config.py. Admin tự tạo role
# Discord thật cho từng phòng khám rồi điền vào `.env` (KEY viết hoa, khớp đúng key
# phòng khám trong data/clinics.py::CLINICS):
#   CLINIC_DOCTOR_PHONG_KHAM_HOA_BINH_ROLE_ID=<id_role_bác_sĩ_phòng_khám_hoà_bình>
#   CLINIC_DOCTOR_BENH_VIEN_DA_KHOA_THANH_PHO_ROLE_ID=<id_role_bác_sĩ_bệnh_viện>
# Để trống (0) phòng khám nào -> `!treat` của phòng khám đó báo "chưa cấu hình role Bác
# Sĩ", KHÔNG làm crash bot, KHÔNG ảnh hưởng các phòng khám khác — Admin vẫn luôn dùng
# `!treat` được dù role chưa cấu hình (xem cogs/clinic.py::ClinicCog._can_treat()).
# ---------------------------------------------------------------
from data.clinics import CLINIC_KEYS

CLINIC_DOCTOR_ROLE_IDS: dict[str, int] = {
    clinic_key: int(os.getenv(f"CLINIC_DOCTOR_{clinic_key.upper()}_ROLE_ID", 0))
    for clinic_key in CLINIC_KEYS
}

# 🩹 Y Tá (MỚI) — CÙNG cấu trúc per-clinic như CLINIC_DOCTOR_ROLE_IDS ở trên, nhưng CHỈ
# xử lý được ca KHÔNG cần phẫu thuật (Trung Bình/Nhẹ, xem core/clinic.py::SEVERITY_TIERS
# — tier nào có requires_surgery=True thì Y Tá bị chặn, cần đúng Bác Sĩ phòng khám đó
# hoặc Admin). Đúng tinh thần "giúp việc vặt/chữa ngoài da, chưa đủ trình phẫu thuật" đã
# thống nhất — KHÔNG BẮT BUỘC cấu hình: để trống (0) thì phòng khám đó chỉ có Bác Sĩ,
# không có Y Tá, không lỗi không cảnh báo (xem cogs/clinic.py::ClinicCog._staff_level()).
# Admin tự tạo role Discord thật cho từng phòng khám rồi điền vào `.env`:
#   CLINIC_NURSE_PHONG_KHAM_HOA_BINH_ROLE_ID=<id_role_y_tá_phòng_khám_hoà_bình>
#   CLINIC_NURSE_BENH_VIEN_DA_KHOA_THANH_PHO_ROLE_ID=<id_role_y_tá_bệnh_viện>
CLINIC_NURSE_ROLE_IDS: dict[str, int] = {
    clinic_key: int(os.getenv(f"CLINIC_NURSE_{clinic_key.upper()}_ROLE_ID", 0))
    for clinic_key in CLINIC_KEYS
}

# ---------------------------------------------------------------
# Màu embed
# ---------------------------------------------------------------
COLOR_EQUIP = 0x00B0F4
COLOR_CHALLENGE = 0xF1C40F
COLOR_RESULT = 0xC0392B
COLOR_GACHA = 0x9B59B6
COLOR_LCORP = 0x2C3E50  # Màu embed riêng cho cogs/lcorp.py (L Corp — Bắt Giữ & Quản Thúc Dị Thường)
COLOR_LCORP_BREACH = 0x8B0000  # Màu embed CẢNH BÁO riêng khi 1 Dị Thường VƯỢT NGỤC (Breach)
COLOR_TAVERN = 0xD35400  # Màu embed riêng cho cogs/tavern.py (Thanh Đói/Khát + Hệ Quán)

# ---------------------------------------------------------------
# 🎫 Cấp Bậc Nhân Viên L Corp (Lobotomy Corp Employee Clearance) — quyết định ai được
# dùng lệnh /lcorp_* và xem/thao tác được Dị Thường tới Nhãn Quản Thúc nào (xem
# core/lcorp_ranks.py). 5 cấp, THẤP -> CAO: Trainee -> Agent -> Senior Agent -> Manager
# -> Director. Admin tự tạo 5 role thật trong Discord (càng cao càng "quý", gán tay cho
# đúng người — bot KHÔNG tự động thăng/giáng cấp, khác hẳn FIXER_ROLE_ID tự gán) rồi
# điền ID vào .env:
#   LCORP_RANK_TRAINEE_ROLE_ID=<id>      LCORP_RANK_AGENT_ROLE_ID=<id>
#   LCORP_RANK_SENIOR_AGENT_ROLE_ID=<id> LCORP_RANK_MANAGER_ROLE_ID=<id>
#   LCORP_RANK_DIRECTOR_ROLE_ID=<id>
# Để trống (0) toàn bộ 5 dòng -> mọi lệnh /lcorp_* sẽ báo "chưa cấu hình Cấp Bậc" thay
# vì âm thầm khoá hết mọi người (xem core/lcorp_ranks.py::rank_configured()). KHÔNG bắt
# buộc điền đủ 5 — Admin có thể để trống Cấp nào không dùng, người chơi coi như KHÔNG
# BAO GIỜ đạt được Cấp đó (không lỗi, không crash).
# ⚠️ 1 người có thể được gán NHIỀU role Cấp cùng lúc (VD lỡ gán cả Agent lẫn Manager) —
# core/lcorp_ranks.py luôn lấy CẤP CAO NHẤT họ đang có, không cộng dồn quyền.
#
# 👑 "owner" (MỚI) — Cấp CAO HƠN Director, đứng đầu toàn bộ L Corp, CHỈ Cấp này mới gọi
# được /lcorp_promote và /lcorp_fire (xem core/lcorp_ranks.py::can_manage_ranks(),
# cogs/lcorp_hr.py). Không bắt buộc điền — để trống (0) thì không ai đạt được Cấp
# Owner qua role Discord, CHỈ còn bot Owner thật (commands.is_owner(), tức CREATOR_ID/
# người sở hữu Application trên Discord Developer Portal) mới dùng được 2 lệnh đó, như
# 1 lớp dự phòng để không bao giờ bị khoá hẳn ngoài hệ thống của chính mình:
#   LCORP_RANK_OWNER_ROLE_ID=<id>
LCORP_RANK_ROLE_IDS: dict[str, int] = {
    rank: int(os.getenv(f"LCORP_RANK_{rank.upper()}_ROLE_ID", 0))
    for rank in ("trainee", "agent", "senior_agent", "manager", "director", "owner")
}

# 🚨 Role RIÊNG gán TỰ ĐỘNG cho TOÀN BỘ nhân viên L Corp (mọi Cấp) khi có ÍT NHẤT 1 Dị
# Thường đang trong trạng thái Breach (Vượt Ngục) — dùng để @mention/ping cả phòng ban
# lúc khẩn cấp (xem cogs/lcorp.py::_notify_breach()). Admin tự tạo role thật rồi điền
# ID vào .env: LCORP_BREACH_ALERT_ROLE_ID=<id>. Để trống (0) -> bot chỉ gửi embed cảnh
# báo vào kênh, KHÔNG ping ai (an toàn mặc định).
LCORP_BREACH_ALERT_ROLE_ID = int(os.getenv("LCORP_BREACH_ALERT_ROLE_ID", 0))

# 📢 Kênh Discord riêng để bot tự đăng cảnh báo Breach (Vượt Ngục) — TỪ BẢN CẬP NHẬT
# "Lan Breach ra kênh thật" (xem core/lcorp.py, cogs/lcorp.py::breach_escalation_loop()),
# đây CHÍNH LÀ "kênh CHÍNH của tổ chức" ở Tầng 2 leo thang: khi 1 Dị Thường không được
# /lcorp_recapture kịp trong Thread Phòng Quản Thúc riêng của nó, nó sẽ PHÁ RA và tràn
# THẬT vào đúng kênh này (không chỉ đăng tin cảnh báo suông nữa) — ai cũng thấy, ai đủ
# Cấp cũng dùng được `/lcorp_engage` ngay tại đây để phản công. Để trống (0) -> tắt hẳn
# khả năng leo Tầng 2/3 (Breach dừng lại ở Tầng 1, giam mãi trong Thread cho tới khi
# được recapture) — bot tự hiểu "chưa cấu hình kênh chính" nghĩa là Admin CHƯA sẵn sàng
# cho tính năng lan kênh thật, an toàn mặc định.
#   LCORP_BREACH_ALERT_CHANNEL_ID=<id_kênh_chính_tổ_chức>
LCORP_BREACH_ALERT_CHANNEL_ID = int(os.getenv("LCORP_BREACH_ALERT_CHANNEL_ID", 0))

# 🧵 Kênh Discord CHA (phải là Text Channel hoặc Forum Channel hỗ trợ tạo Thread) để bot
# tự tạo 1 Thread RIÊNG cho MỖI hồ sơ Dị Thường ngay khi bắt giữ — đây chính là "Phòng
# Quản Thúc" của hồ sơ đó (chiết xuất/UI thông tin Dị Thường đăng TRONG Thread này, xem
# cogs/lcorp.py::ensure_containment_thread()). Để trống (0) -> bot vẫn quản thúc bình
# thường (mọi lệnh /lcorp_* qua tương tác Slash/DM vẫn chạy được), chỉ là KHÔNG có Thread
# riêng nào được tạo -> Breach sẽ KHÔNG BAO GIỜ ở được Tầng 1 (không có "phòng" để giam),
# tự coi như đã ở Tầng 2 (tràn kênh chính) NGAY LÚC vừa Breach — nên khuyến khích LUÔN
# cấu hình biến này song song với LCORP_BREACH_ALERT_CHANNEL_ID.
#   LCORP_CONTAINMENT_PARENT_CHANNEL_ID=<id_kênh_cha_chứa_Thread_quản_thúc>
LCORP_CONTAINMENT_PARENT_CHANNEL_ID = int(os.getenv("LCORP_CONTAINMENT_PARENT_CHANNEL_ID", 0))

# 📢 Kênh Discord riêng để bot tự đăng thông báo MỖI KHI 1 người CẠN HẲN Sinh Mệnh Tuần
# (Hardcore HP về đúng 0), kèm rõ LÝ DO — tử trận Hầm Ngục/Đợt Tràn Ô Nhiễm, thua World
# Corrosion Battle (PvP lúc Ăn Mòn), bị Admin trừ thủ công/roleplay bắn
# (`/hardcore_hp_remove`, `/hardcore_hp_shoot`), hoặc chết đói/khát (core/hunger.py chạm
# đáy quá lâu) — xem core/hardcore_roles.py::announce_hardcore_death(). CHỈ bắn thông
# báo đúng LẦN ĐẦU TIÊN rơi về 0 (không lặp lại nếu Admin/hệ thống lỡ trừ thêm vào
# người đã chết sẵn). Để trống (0) -> tắt hẳn tính năng này, KHÔNG ảnh hưởng gì tới role
# Đã Chết (DEAD_ROLE_ID ở trên) hay cơ chế khoá lệnh — 2 tính năng ĐỘC LẬP nhau, tắt cái
# này vẫn giữ nguyên cái kia.
#   HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID=<id_kênh>
HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID = int(os.getenv("HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID", 0))

# ---------------------------------------------------------------
# Emoji dùng chung — Faust System (Gacha) & quy đổi tiền tệ
# ---------------------------------------------------------------
EMOJI_LUNACY = "<:lunacy:1526177323433464028>"   # Lunacy (nội bộ vẫn lưu dưới key "idea" trong ví)
EMOJI_COST = "<:Cost:1526184180243894322>"       # ₡ — tiền tệ UnbelievaBoat (chỉ dùng để hiển thị, KHÔNG lưu trong bot)
EMOJI_TICKET = "🎫"                               # Vé Quay (key "ticket" trong ví)
EMOJI_GOLD = "⭐"
EMOJI_PURPLE = "🟣"
EMOJI_COMMON = "⚪"
EMOJI_SHARD = "🧩"
EMOJI_ENKEPHALIN = "⚗️"  # EnkE — ví riêng "enkephalin" của core/economy.py, sinh ra qua core/lcorp.py
                          # (L Corp — quản thúc dị thường). Unicode tạm — đổi sang custom emoji server
                          # thật (như EMOJI_LUNACY/EMOJI_COST) khi có, KHÔNG cần sửa gì ở core/lcorp.py
                          # hay cogs/lcorp.py, chỉ đổi giá trị chuỗi ở đây.

# ---------------------------------------------------------------
# Quy đổi tiền tệ UnbelievaBoat (₡) <-> Lunacy — CHỈ dùng để hiển thị trong /gacha_info,
# việc cộng Lunacy thật sự luôn do Admin thao tác thủ công bằng /give_lunacy sau khi tự
# kiểm tra số dư ₡ qua `/bal` bên UnbelievaBoat (2 bot không kết nối trực tiếp).
# ---------------------------------------------------------------
COST_PER_LUNACY = 5000  # 5,000 ₡ = 1 Lunacy

# ---------------------------------------------------------------
# 🛂 "Giấy Thông Hành" (Map Passport) — 1 số map trong hệ Vị Trí Chiến Trường
# (core/field_position.py, data/channel_maps.py::MAP_GATE_REQUIRED_ROLES) CHỈ cho phép
# người đang giữ ÍT NHẤT 1 trong các role được liệt kê cho map đó bước qua Cổng (Gate)
# dẫn vào — thiếu đủ role thì bị CHẶN NGAY tại cổng (không dịch chuyển), báo rõ cần
# giấy thông hành nào (xem core/map_gates.py).
#
# ⚠️ "🕳️ Vực Thẳm" (giấy thông hành "Vật Thể Ăn Mòn") DÙNG CHUNG CORRUPTED_ROLE_ID đã
# khai ở trên (role bot TỰ ĐỘNG gán khi 1 người Ăn Mòn thật trong combat) — KHÔNG khai
# thêm biến .env riêng cho map này, xem core/map_gates.py::_role_id_for_key().
#
# 10 role còn lại (Nhà Nghiên Cứu/Trưởng Nghiên Cứu, Đao Phủ/Quản Ngục/Tù Nhân/Hiệp Sĩ/
# Trưởng Hiệp Sĩ, Quốc Vương/Trưởng Lữ Đoàn Pháp Sư Hoàng Gia/Pháp Sư Hoàng Gia) — Admin
# tự tạo role thật trong Discord rồi điền ID vào .env:
#   MAP_PASSPORT_NHA_NGHIEN_CUU_ROLE_ID=<id>
#   MAP_PASSPORT_TRUONG_NGHIEN_CUU_ROLE_ID=<id>
#   MAP_PASSPORT_DAO_PHU_ROLE_ID=<id>
#   MAP_PASSPORT_QUAN_NGUC_ROLE_ID=<id>
#   MAP_PASSPORT_TU_NHAN_ROLE_ID=<id>
#   MAP_PASSPORT_HIEP_SI_ROLE_ID=<id>
#   MAP_PASSPORT_TRUONG_HIEP_SI_ROLE_ID=<id>
#   MAP_PASSPORT_QUOC_VUONG_ROLE_ID=<id>
#   MAP_PASSPORT_TRUONG_LU_DOAN_PHAP_SU_HOANG_GIA_ROLE_ID=<id>
#   MAP_PASSPORT_PHAP_SU_HOANG_GIA_ROLE_ID=<id>
# Để trống (0) role nào -> role đó coi như CHƯA cấu hình (không ai qua cổng được BẰNG
# ĐÚNG role đó), nhưng người chơi vẫn qua được nếu đủ 1 role KHÁC còn lại trong danh
# sách "hoặc" của map đó — KHÔNG làm crash bot, KHÔNG ảnh hưởng map khác.
# ---------------------------------------------------------------
MAP_PASSPORT_ROLE_KEYS: list[str] = [
    "nha_nghien_cuu", "truong_nghien_cuu",
    "dao_phu", "quan_nguc", "tu_nhan",
    "hiep_si", "truong_hiep_si",
    "quoc_vuong", "truong_lu_doan_phap_su_hoang_gia", "phap_su_hoang_gia",
]
MAP_PASSPORT_ROLE_IDS: dict[str, int] = {
    key: int(os.getenv(f"MAP_PASSPORT_{key.upper()}_ROLE_ID", 0))
    for key in MAP_PASSPORT_ROLE_KEYS
}

# ---------------------------------------------------------------
# 🗺️ Vị Trí Chiến Trường (Field Position) — bản đồ 3D + di chuyển (core/field_position.py,
# data/channel_maps.py), áp dụng cho `/duel_challenge` (Đấu Ma Pháp,
# cogs/personal_skill_duel.py): NẾU trận diễn ra ở 1 kênh Discord thật đã map vào đây,
# bot tự spawn vị trí 2 bên + kích hoạt `!move`/né Nước Sâu cho trận đó. Kênh KHÔNG map
# vào đây -> trận chạy y hệt bình thường (không /move, không check khoảng cách gì cả),
# an toàn ngược cho mọi kênh chưa cấu hình.
# Admin CHỌN 1 kênh Discord thật cho TỪNG map_key trong data/channel_maps.py rồi điền
# ID vào .env — KHÔNG bắt buộc điền đủ 11, key nào để trống (0) thì kênh đó không kích
# hoạt hệ vị trí (vẫn hoạt động Đấu Ma Pháp bình thường như chưa có gì thay đổi):
#   FIELD_CHANNEL_RUNG_PHU_THUY_ID=<id>
#   FIELD_CHANNEL_HAM_MO_ID=<id>
#   ... (tương tự cho từng map_key khác, xem data/channel_maps.py::CHANNEL_MAP_KEYS)
#
# ✅ ĐÃ WIRE THẬT — cogs/personal_skills.py::resolve_channel_map() tra đúng dict này
# theo ctx.channel.id (KHÔNG phải cogs/personal_skill_duel.py — tên file trong ghi chú
# cũ ở đây đã lỗi thời/gõ nhầm, đã rà lại và xác nhận lại). `!move` ở đó tự spawn vị
# trí + xử lý Cổng thật (apply_gate_teleport()) khi kênh đã được cấu hình.
#
# 🗼 "chan_thap_zenith" (data/channel_maps.py) — cửa vào Đại Mê Cung Babel — CŨNG đọc
# qua đúng dict này (KHÔNG cần thêm code riêng, tự động có nhờ vòng lặp
# CHANNEL_MAP_KEYS bên dưới): điền
#       FIELD_CHANNEL_CHAN_THAP_ZENITH_ID=<id>
#   vào .env để chọn kênh Discord thật làm "Chân Tháp Zenith" — cogs/babel_party.py::
#   babel_enter() giờ CHỈ chạy được khi ctx.channel.id khớp ĐÚNG giá trị này (xem
#   docstring babel_enter() để biết hành vi khi để trống/chưa cấu hình).
# ---------------------------------------------------------------
from data.channel_maps import CHANNEL_MAP_KEYS

FIELD_CHANNEL_IDS: dict[str, int] = {
    key: int(os.getenv(f"FIELD_CHANNEL_{key.upper()}_ID", 0)) for key in CHANNEL_MAP_KEYS
}

# ---------------------------------------------------------------
# 🗼 ĐẠI MÊ CUNG BABEL — kiến trúc "mỗi tầng 1 Forum Post" (thay cho bản cũ dùng
# FIELD_CHANNEL_IDS["chan_thap_zenith"] làm cửa vào cố định — biến đó VẪN còn ở trên,
# giữ lại cho tương thích ngược/không phá config cũ, nhưng cogs/babel_party.py::
# babel_enter() KHÔNG còn đọc nó nữa kể từ bản Forum Post này).
#
# 2 biến CẦN cấu hình, ĐỘC LẬP nhau:
#
#   1. BABEL_HALL_ID — ID của "Sảnh Chính" (Post lore/tụ họp Admin tự tay tạo SẴN
#      trong kênh Forum "🗡️ Tháp-Zenith-Đại-Mê-Cung-Babel" — KHÔNG phải do bot tạo,
#      giữ nguyên nội dung Post Guidelines Admin đã viết). `/babel_enter` giờ CHỈ chạy
#      được khi gõ TỪ ĐÚNG post/kênh này (thay hẳn cơ chế "đi bộ qua Cổng" cũ — 1 Forum
#      Post không có toạ độ x/y/z để !move tới, nên bước "vào Sảnh Chính" giờ đơn thuần
#      là tự bấm mở đúng Post đó trong Discord, không cần lệnh `!move` nào nữa).
#      Copy ID Post đó (chuột phải -> Copy Channel ID, hoặc Copy Post ID tuỳ phiên bản
#      Discord — 1 Forum Post/Thread cũng có `.id` riêng như 1 kênh) rồi điền:
#           BABEL_HALL_ID=<id_post_sảnh_chính>
#
#   2. BABEL_FORUM_CHANNEL_ID — ID kênh Forum CHA (chính là kênh chứa luôn Sảnh Chính
#      ở trên) — nơi bot TỰ ĐỘNG tạo 1 Post MỚI cho MỖI lần 1 tổ đội bước vào 1 tầng
#      (`/babel_enter` từ Sảnh Chính, hoặc bấm nút "⬆️ Vào Tầng Tiếp Theo" sau khi dọn
#      sạch 1 tầng — xem cogs/babel_party.py::_start_floor()). MỖI tổ đội/lượt leo có
#      Post RIÊNG (tiêu đề kèm tên tổ đội, VD "🗼 Tầng 5 — Aiden, Ly") — Post này VẪN
#      HIỆN CÔNG KHAI với cả server (giới hạn nền tảng của Forum Channel: Discord CHỈ
#      hỗ trợ Public Thread cho Forum, không có Private Thread — xem cảnh báo đã trao
#      đổi), nhưng bot tự chặn NGAY trong lệnh: chỉ ĐÚNG thành viên tổ đội đang leo
#      tầng ở Post đó mới gõ được `/babel_status`, `/babel_target`, `/babel_leave`
#      hay bấm nút tiếp tục — người ngoài xem được nhưng không thao tác được.
#           BABEL_FORUM_CHANNEL_ID=<id_kênh_forum_cha>
#
# Để trống (0) 1 trong 2 biến -> `/babel_enter` báo lỗi cấu hình rõ ràng (KHÔNG âm
# thầm rơi về hành vi cũ), giống tinh thần mọi chỗ khác trong dự án (VD cogs/lcorp_hr.py).
# ---------------------------------------------------------------
BABEL_HALL_ID = int(os.getenv("BABEL_HALL_ID", 0))
BABEL_FORUM_CHANNEL_ID = int(os.getenv("BABEL_FORUM_CHANNEL_ID", 0))

# ---------------------------------------------------------------
# 🤖 AI Nhập Vai NPC — Hội Mạo Hiểm Giả & Chương Dạo Đầu Tháp Zenith (data/guild_npcs.py,
# core/npc_ai.py, core/npc_engine.py, cogs/guild_npcs.py, MỚI) — gọi THẬT ra Groq API
# (chat/completions, tương thích OpenAI) để mỗi NPC trả lời theo đúng cảm tính/thái độ
# người chơi thay vì chỉ random 1 câu có sẵn trong `fallback_lines`. ĐÂY LÀ 1 TÀI KHOẢN
# API HOÀN TOÀN TÁCH BIỆT với bản thân con bot Discord (bot Discord dùng BOT_TOKEN ở
# trên). (⚠️ Trước đây dùng Google Gemini — đã đổi sang Groq vì free tier rộng hơn hẳn
# và ổn định hơn, xem lịch sử đổi trong core/npc_ai.py nếu cần đối chiếu.)
#
# Free tier: KHÔNG cần thẻ, KHÔNG hết hạn — chỉ giới hạn số request/phút và request/
# ngày (rộng hơn hẳn Gemini, đủ dùng thoải mái cho quy mô 1 server Discord). Nếu server
# đông/spam nhiều và vượt free tier, Groq trả lỗi 429 -> core/npc_ai.py TỰ ĐỘNG rơi về
# `fallback_lines`, KHÔNG crash, chỉ là NPC tạm "kém linh hoạt" tới khi hết bị rate-limit.
#
# Lấy API key: https://console.groq.com/keys -> đăng nhập -> "Create API Key", rồi điền
# vào `.env`:
#   NPC_AI_API_KEY=gsk_...
# Để trống (rỗng) -> core/npc_ai.py::generate_npc_reply() luôn trả về None, khiến
# cogs/guild_npcs.py TỰ ĐỘNG rơi về `fallback_lines` có sẵn trong data/guild_npcs.py
# cho từng NPC (bot vẫn chạy được, chỉ là NPC không còn "nhập vai linh hoạt" theo từng
# câu người chơi gõ nữa, chỉ lặp lại vài câu có sẵn) — KHÔNG crash bot, an toàn mặc định
# khi chưa kịp/không muốn cấu hình AI.
#
# NPC_AI_MODEL — đổi tên model nếu Groq ngừng hỗ trợ model cũ hoặc muốn đổi model khác,
# KHÔNG cần sửa gì thêm ở core/npc_ai.py (endpoint chat/completions dùng chung cho mọi
# model text của Groq). Default ở đây dùng llama-3.3-70b-versatile: free tier ~14.400
# request/ngày, 30 request/phút — rộng hơn hẳn mức Gemini từng cho, đủ cho bot roleplay
# nhiều người chơi/chat cả ngày mà không lo hết quota giữa chừng. Nếu gặp lỗi HTTP
# 400/404 báo model không tồn tại/decommissioned, xem danh sách model hiện hành tại
# https://console.groq.com/docs/models rồi đổi lại dòng dưới:
#   NPC_AI_MODEL=llama-3.3-70b-versatile
# ---------------------------------------------------------------
NPC_AI_API_KEY = os.getenv("NPC_AI_API_KEY", "")
NPC_AI_MODEL = os.getenv("NPC_AI_MODEL", "llama-3.3-70b-versatile")

# ---------------------------------------------------------------
# 🔁 NHIỀU KEY GROQ DỰ PHÒNG (tuỳ chọn, core/npc_ai.py) — khi NPC_AI_API_KEY (key
# "chính" ở trên) hết quota (RPM/RPD/TPM/TPD), bot TỰ ĐỘNG thử tiếp key #2, #3... theo
# ĐÚNG thứ tự bên dưới, KHÔNG cần sửa code, KHÔNG cần restart bot. Mỗi key nên là 1 tài
# khoản Groq KHÁC NHAU (free tier tính theo từng tài khoản) — lấy thêm key miễn phí tại
# https://console.groq.com/keys. Dùng CHUNG model NPC_AI_MODEL ở trên cho mọi key.
# KHÔNG BẮT BUỘC điền — để trống hết thì hành vi y hệt bản chỉ có 1 key NPC_AI_API_KEY.
# Khi key nào đó hết quota rồi hồi lại (hết thời gian rate-limit), bot sẽ TỰ quay về ưu
# tiên dùng lại đúng key đó ở lượt chat kế tiếp (không cần thao tác gì thêm). Thêm vào
# `.env` (dòng nào không cần thì bỏ qua, không phải điền đủ):
#   NPC_AI_API_KEY_2=gsk_...
#   NPC_AI_API_KEY_3=gsk_...
#   NPC_AI_API_KEY_4=gsk_...
#   NPC_AI_API_KEY_5=gsk_...
# ---------------------------------------------------------------
NPC_AI_API_KEYS: list[str] = [
    key for key in (os.getenv(f"NPC_AI_API_KEY_{i}", "") for i in range(2, 6)) if key
]

# 🆘 PHAO CUỐI — Gemini (tuỳ chọn, core/npc_ai.py) — CHỈ được dùng khi NPC_AI_API_KEY VÀ
# TOÀN BỘ NPC_AI_API_KEYS ở trên đều đang hết quota cùng lúc. Đây đúng là provider dự án
# từng dùng chính trước khi đổi hẳn sang Groq — giờ quay lại làm lưới an toàn cuối cùng
# thay vì primary. CẦN cấu hình ĐỦ CẢ 2 biến dưới đây thì mới kích hoạt (thiếu 1 trong 2
# -> core/npc_ai.py tự bỏ qua hẳn Gemini, KHÔNG lỗi, KHÔNG crash, coi như chưa cấu hình):
# Lấy API key MIỄN PHÍ tại https://aistudio.google.com/apikey (không cần thẻ). Xem model
# hiện hành (có thể đổi theo thời gian, giống tinh thần NPC_AI_MODEL ở trên) tại
# https://ai.google.dev/gemini-api/docs/models rồi điền vào `.env`:
#   NPC_AI_FALLBACK_API_KEY=AIza...
#   NPC_AI_FALLBACK_MODEL=gemini-2.5-flash
NPC_AI_FALLBACK_API_KEY = os.getenv("NPC_AI_FALLBACK_API_KEY", "")
NPC_AI_FALLBACK_MODEL = os.getenv("NPC_AI_FALLBACK_MODEL", "gemini-2.5-flash")
# ---------------------------------------------------------------
# 🎮 AI ĐIỀU KHIỂN NHÂN VẬT BẰNG PROMPT (`/lenh`, `!lenh`) — core/prompt_control_api.py
# BỘ KEY RIÊNG, tách hẳn khỏi NPC_AI_* ở trên: NPC chat nhiều cũng không ăn quota của
# `/lenh`, và ngược lại. Nên dùng tài khoản Groq/Gemini KHÁC với các key NPC.
# KHÔNG BẮT BUỘC — để trống hết thì `/lenh` báo "Trợ lý AI đang không khả dụng" và người
# chơi dùng lệnh thường (!kynang, !atk, !thu...), bot KHÔNG crash. Thêm vào `.env`:
#   PROMPT_CONTROL_AI_API_KEY=gsk_...          (key Groq chính)
#   PROMPT_CONTROL_AI_API_KEY_2=gsk_...        (dự phòng, hết quota key trên thì tự dùng)
#   PROMPT_CONTROL_AI_API_KEY_3=gsk_...
#   PROMPT_CONTROL_AI_API_KEY_4=gsk_...
#   PROMPT_CONTROL_AI_API_KEY_5=gsk_...
#   PROMPT_CONTROL_AI_MODEL=llama-3.3-70b-versatile
#   PROMPT_CONTROL_AI_FALLBACK_API_KEY=AIza...     (Gemini, phao cuối — cần ĐỦ CẢ 2 biến)
#   PROMPT_CONTROL_AI_FALLBACK_MODEL=gemini-2.5-flash
# ---------------------------------------------------------------
PROMPT_CONTROL_AI_API_KEY = os.getenv("PROMPT_CONTROL_AI_API_KEY", "")
PROMPT_CONTROL_AI_API_KEYS: list[str] = [
    key for key in (os.getenv(f"PROMPT_CONTROL_AI_API_KEY_{i}", "") for i in range(2, 6)) if key
]
PROMPT_CONTROL_AI_MODEL = os.getenv("PROMPT_CONTROL_AI_MODEL", "llama-3.3-70b-versatile")
PROMPT_CONTROL_AI_FALLBACK_API_KEY = os.getenv("PROMPT_CONTROL_AI_FALLBACK_API_KEY", "")
PROMPT_CONTROL_AI_FALLBACK_MODEL = os.getenv("PROMPT_CONTROL_AI_FALLBACK_MODEL", "gemini-2.5-flash")

# True = nếu KHÔNG điền key riêng nào ở trên thì tạm mượn key NPC_AI_* (dùng chung quota).
PROMPT_CONTROL_AI_SHARE_NPC_KEYS = os.getenv("PROMPT_CONTROL_AI_SHARE_NPC_KEYS", "").lower() in ("1", "true", "yes")

# ---------------------------------------------------------------
# 🌦️ HỆ THỜI TIẾT (cogs/weather.py + data/weather.py)
# Đọc thẳng từ `.env` để không bị báo "chưa cấu hình" dù đã điền ID trên host.
#   WEATHER_FORECAST_CHANNEL_ID=<channel_id>   (kênh đăng bản tin dự báo 06:00/12:00/19:00)
#   WEATHER_PING_ROLE_ID=<role_id>             (role ping khi có bản tin, để 0 nếu không ping)
#   WEATHER_CHANNEL_<KEY>_ID=<channel_id>      (kênh thông báo thời tiết theo data/weather.py::WEATHER_CHANNEL_LABELS)
# ---------------------------------------------------------------
def _env_int(name: str, default: int = 0) -> int:
    raw = (os.getenv(name, "") or "").strip()
    try:
        return int(raw) if raw else default
    except ValueError:
        return default

WEATHER_FORECAST_CHANNEL_ID = _env_int("WEATHER_FORECAST_CHANNEL_ID", 0)
WEATHER_PING_ROLE_ID = _env_int("WEATHER_PING_ROLE_ID", 0)
WEATHER_CHANNEL_IDS: dict[str, int] = {}
try:
    from data.weather import WEATHER_CHANNEL_LABELS as _W_LABELS
    for _wk in _W_LABELS:
        _wid = _env_int(f"WEATHER_CHANNEL_{_wk.upper()}_ID", 0)
        if _wid:
            WEATHER_CHANNEL_IDS[_wk] = _wid
except Exception:
    pass
