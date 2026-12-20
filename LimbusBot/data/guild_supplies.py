"""data/guild_supplies.py

Database "Kho Lưu Trữ Vũ Khí/Vật Tư" (🔑, khu Chức Năng & Quản Lý Hội Mạo Hiểm Giả) —
bán nhu yếu phẩm CƠ BẢN cho Hội viên, đổi lấy Goll (core/goll.py). Đây là NGUỒN TIÊU
Goll đầu tiên của hệ (trước đây Goll chỉ CÓ vào ví qua /goll_cap Admin hoặc nhiệm vụ,
KHÔNG có chỗ nào để TIÊU cả) — ban đầu CHỈ bán đồ ăn/nước uống hồi Đói/Khát
(core/hunger.py), KHÔNG đụng tới Sinh Mệnh Tuần (đã có Phòng Khám riêng,
core/clinic.py) hay Cổ Vật Dungeon (đã có Room Sự Kiện riêng, data/artifacts.py).

🆕 BẢN NÀY — THÊM VẬT TƯ DẠNG "item" (Bình Hồi Phục/Bình Ma Lực, + 🆕 Đồng Hồ Quả
Quýt Thỏ Trắng — Khôi Phục Tiến Trình Tầng): KHÁC với 4 món ăn/uống gốc (áp hiệu ứng
NGAY lúc mua), các món này CẤT vào Túi Đồ (core/inventory.py, namespace
`potion:<item_key>`) và dùng SAU bằng ĐÚNG lệnh `/dung` đã có sẵn cho món ăn/uống
Quán Xá (cogs/tavern.py) — gọi dạng `/dung kho_vat_tu <item_key>`
(SUPPLY_DEPOT_SHOP_KEY bên dưới là "shop_key" ẢO, không phải 1 quán thật trong
data/shops.py, chỉ để tái dùng chung 1 lệnh /dung thay vì đẻ thêm lệnh riêng).
Đồng Hồ Quả Quýt Thỏ Trắng KHÁC 2 Bình ở chỗ dùng xong không hồi HP/Mana mà KÍCH HOẠT
Khôi Phục Tiến Trình Tầng bên core/babel_tower.py — xem chi tiết ở entry
"babel_restore_floor_50" bên dưới và core/guild_supplies.py::use_supply_item().

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/clinics.py.

Cấu trúc "effect":
    {"type": "hunger", "value": int}          — cộng thẳng Đói NGAY LÚC MUA.
    {"type": "thirst", "value": int}          — cộng thẳng Khát NGAY LÚC MUA.
    {"type": "both", "hunger": int, "thirst": int} — cộng cả hai NGAY LÚC MUA.
    {"type": "item", "use_effect": {...}}     — MỚI: KHÔNG áp gì lúc mua, CẤT vào Túi
        Đồ, dùng SAU qua `/dung kho_vat_tu <item_key>`. `use_effect` hỗ trợ:
            {"type": "heal_hardcore_hp_percent", "value": float} — hồi % TRẦN Sinh
                Mệnh Tuần hiện tại (economy.hardcore_hp_cap(), scale theo Level user —
                CÙNG cách tính % mà core/clinic.py đang dùng, KHÔNG phải HP-trong-1-trận).
            {"type": "heal_mana_percent", "value": float} — hồi % TRẦN Mana hiện tại
                (user_level.mana_cap_for_level()).
            {"type": "babel_restore_floor", "floor": int} — 🆕 KHÔNG hồi gì, mà KÍCH
                HOẠT Khôi Phục Tiến Trình Tầng của Tháp Zenith (core/babel_tower.py::
                activate_restore_floor()): cho phép đánh lại `floor` (tầng ĐÃ vượt) mà
                KHÔNG mất tiến trình hiện tại. CHỈ dùng được qty=1 mỗi lần (xem
                core/guild_supplies.py). `floor` PHẢI có mặt trong
                core/babel_tower.py::RESTORE_FLOORS, nếu không activate_restore_floor()
                trả reason="invalid_floor".
        Xem core/guild_supplies.py::use_supply_item() để biết cách áp dụng thật.
3 hiệu ứng "hunger"/"thirst"/"both" áp dụng NGAY LẬP TỨC lúc mua (KHÔNG lưu vào Kho
Đồ, giống hệt tinh thần `!give` của cogs/tavern.py) — CHỈ "item" (MỚI) là ngoại lệ,
cất vào Túi Đồ để dùng sau.
"""

# "shop_key" ẢO dùng khi gọi CHUNG lệnh /dung (cogs/tavern.py) cho các món dạng "item"
# ở Kho Vật Tư này — /dung vốn thiết kế cho món ăn/uống Quán Xá (data/shops.py, NHIỀU
# quán thật, mỗi quán 1 shop_key riêng); Kho Vật Tư chỉ có ĐÚNG 1 "quán" duy nhất, nên
# dùng 1 sentinel cố định thay vì bịa thêm khái niệm shop_key thật không cần thiết.
SUPPLY_DEPOT_SHOP_KEY = "kho_vat_tu"

GUILD_SUPPLIES: dict[str, dict] = {
    "khau_phan_kho": {
        "name": "🍞 Khẩu Phần Khô",
        "description": "Bánh mì khô + thịt muối — không ngon nhưng rẻ, đủ dằn bụng qua ngày.",
        "price": 30,
        "effect": {"type": "hunger", "value": 25},
    },
    "bau_nuoc_suoi": {
        "name": "💧 Bầu Nước Suối",
        "description": "Nước suối lọc sạch, đựng trong bầu da dê — giải khát nhanh gọn.",
        "price": 20,
        "effect": {"type": "thirst", "value": 25},
    },
    "khau_phan_day_du": {
        "name": "🍖 Khẩu Phần Đầy Đủ",
        "description": "Bữa ăn nóng hổi kèm nước uống — no đủ cả hai thanh, giá tốt hơn mua lẻ.",
        "price": 55,
        "effect": {"type": "both", "hunger": 35, "thirst": 35},
    },
    "tui_luong_kho_dai_ngay": {
        "name": "🎒 Túi Lương Khô Dài Ngày",
        "description": "Khẩu phần cỡ lớn dành cho chuyến đi xa — hồi gần đầy cả hai thanh, giá cao nhất kho.",
        "price": 140,
        "effect": {"type": "both", "hunger": 70, "thirst": 70},
    },

    # =================================================================
    # 🆕 VẬT TƯ DẠNG "item" — CẤT Túi Đồ lúc mua, dùng SAU qua /dung kho_vat_tu.
    # =================================================================
    "health_potion": {
        "name": "🧪 Bình Hồi Phục (Health Potion)",
        "description": (
            "Dược liệu cô đặc, đóng chai — hồi ngay một phần Sinh Mệnh Tuần khi dùng. "
            "Mua xong CẤT vào Túi Đồ, dùng lúc nào tuỳ ý qua /dung."
        ),
        "price": 300,  # = 🟡3 Vàng
        "effect": {"type": "item", "use_effect": {"type": "heal_hardcore_hp_percent", "value": 0.25}},
    },
    "mana_potion": {
        "name": "🔷 Bình Ma Lực (Mana Potion)",
        "description": (
            "Tinh chất Ma Lực cô đặc, đóng chai — hồi ngay một phần Mana khi dùng. "
            "Mua xong CẤT vào Túi Đồ, dùng lúc nào tuỳ ý qua /dung."
        ),
        "price": 250,  # = 🟡2 Vàng ⚪5 Bạc
        "effect": {"type": "item", "use_effect": {"type": "heal_mana_percent", "value": 0.3}},
    },
    "sword_path_timeskip_year": {
        "name": "⌛ Đồng Hồ Cát Tu Luyện (1 năm)",
        "description": (
            "Bỏ qua tối đa một năm thời gian thế giới và mô phỏng một buổi luyện kiếm mỗi ngày "
            "cho trường phái kiếm gần nhất bạn đã tập. Số ngày trôi cũng trừ vào Tuổi Thọ. "
            "Mô phỏng sẽ dừng sớm nếu tới mốc chọn Lưu Phái Thượng Cấp hoặc Tuổi Thọ không đủ "
            "một năm; khi đó đồng hồ vẫn bị tiêu hao trọn một cái. Nếu bạn đã đủ điều kiện "
            "chọn lưu phái ngay từ đầu thì đồng hồ không bị trừ."
        ),
        "price": 100000,
        "effect": {"type": "item", "use_effect": {"type": "sword_path_timeskip_days", "days": 365}},
    },

    # 🆕 Đồng Hồ Quả Quýt Thỏ Trắng — item KÍCH HOẠT Khôi Phục Tiến Trình Tầng (Tháp
    # Zenith), KHÁC hẳn 2 Bình ở trên (không hồi HP/Mana). Dùng để đánh lại 1 tầng ĐÃ
    # vượt (VD Tầng 50 — Alice) mà KHÔNG mất tiến trình hiện tại — xem
    # core/babel_tower.py mục "🕰️ KHÔI PHỤC TIẾN TRÌNH TẦNG" và cogs/babel_restore.py.
    # Giá CỐ TÌNH rất cao (vật phẩm hiếm, không phải nhu yếu phẩm hàng ngày).
    "babel_restore_floor_50": {
        "name": "🕰️ Đồng Hồ Quả Quýt Thỏ Trắng",
        "description": (
            "Vật phẩm hiếm — dùng để đánh lại Tầng 50 Tháp Zenith (Alice) đã vượt mà "
            "KHÔNG mất tiến trình hiện tại. Dọn sạch tầng đó nhận đủ drop/nguyên liệu/"
            "tiến độ nhiệm vụ boss như bình thường, rồi tự quay về đúng tầng đang leo. "
            "Mua xong CẤT vào Túi Đồ, dùng lúc nào tuỳ ý qua /dung."
        ),
        # ⚠️ Nguồn giá THẬT là đây (guild_supplies) — core/babel_tower.py::RESTORE_FLOORS
        # chỉ còn giữ "price" làm chú thích/lịch sử, KHÔNG dùng để trừ Goll nữa. Đổi giá
        # thì sửa Ở ĐÂY; muốn đồng bộ cho khỏi lệch thì sửa luôn bên RESTORE_FLOORS.
        "price": 1000,  # hạ từ 5000 -> 1000 theo yêu cầu.
        "effect": {"type": "item", "use_effect": {"type": "babel_restore_floor", "floor": 50}},
    },

    # 🆕 Đồng Hồ Quả Quýt Hoa Hồng — CÔNG DỤNG Y HỆT bản Tầng 50 ở trên (đánh lại tầng
    # ĐÃ vượt mà KHÔNG mất tiến trình hiện tại), chỉ khác tầng (100 — Briar Rose) + giá.
    # Cần khớp đúng floor với core/babel_tower.py::RESTORE_FLOORS[100] (đã khai sẵn) —
    # thiếu 1 trong 2 bên (entry ở đây HOẶC floor bên RESTORE_FLOORS) sẽ khiến
    # cogs/babel_restore.py báo "⚠️ Tầng 100: Chưa có item tương ứng trong Kho Vật Tư"
    # thay vì lỗi ngầm, xem find_restore_item_for_floor() ở core/guild_supplies.py.
    "babel_restore_floor_100": {
        "name": "🕰️ Đồng Hồ Quả Quýt Hoa Hồng",
        "description": (
            "Vật phẩm hiếm — dùng để đánh lại Tầng 100 Tháp Zenith (Briar Rose) đã "
            "vượt mà KHÔNG mất tiến trình hiện tại. Dọn sạch tầng đó nhận đủ drop/"
            "nguyên liệu/tiến độ nhiệm vụ boss như bình thường, rồi tự quay về đúng "
            "tầng đang leo. Mua xong CẤT vào Túi Đồ, dùng lúc nào tuỳ ý qua /dung."
        ),
        "price": 2000,
        "effect": {"type": "item", "use_effect": {"type": "babel_restore_floor", "floor": 100}},
    },
}

SUPPLY_KEYS: list[str] = list(GUILD_SUPPLIES.keys())


def get_supply(item_key: str) -> dict | None:
    return GUILD_SUPPLIES.get(item_key)


def supply_display_name(item_key: str) -> str:
    item = get_supply(item_key)
    return item["name"] if item is not None else f"❓ {item_key} (vật tư đã ngừng bán)"


def is_usable_item(item_key: str) -> bool:
    """True nếu vật tư này thuộc dạng "item" (cất Túi Đồ, dùng sau qua /dung) — dùng ở
    cogs/tavern.py::/dung để biết có rẽ nhánh sang core/guild_supplies.py::
    use_supply_item() hay không."""
    item = get_supply(item_key)
    return item is not None and item["effect"]["type"] == "item"