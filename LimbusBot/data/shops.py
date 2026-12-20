"""data/shops.py

Database "Quán" (Shop) — CÁC quán roleplay bán đồ ăn/thức uống, do NGƯỜI CHƠI làm chủ
quán (role riêng theo TỪNG quán, xem config.py::SHOP_OWNER_ROLE_IDS) dùng lệnh `!give`
(cogs/tavern.py) để "tặng" món cho khách sau khi đã thu tiền qua bot tiền tệ KHÁC
(UnbelievaBoat, ₡ — xem config.py::EMOJI_COST) — 2 bot KHÔNG kết nối trực tiếp, nên
`!give` ở đây KHÔNG trừ/cộng ví Lunacy/Vé Quay nào cả, chỉ cộng thẳng Đói/Khát
(core/hunger.py) cho người được tặng.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/gacha_banners.py. config.py IMPORT NGƯỢC lại `SHOP_KEYS` ở đây
(để tự sinh `SHOP_OWNER_<KEY>_ROLE_ID` trong .env cho TỪNG quán) — nên module này TUYỆT
ĐỐI không được import config.py, tránh vòng lặp import.

===================================================================
➕ THÊM 1 QUÁN MỚI — CHỈ CẦN SỬA Ở ĐÂY, không cần đụng gì tới cogs/tavern.py:
===================================================================
    1. Thêm 1 entry mới vào SHOPS bên dưới, key là 1 chuỗi ngắn KHÔNG dấu/KHÔNG
       khoảng trắng (VD "quan_ruou_ven_duong") — key này chính là `shop_key` người
       chơi gõ ở lệnh `!menu <shop_key>` / `!give <shop_key> ...`.
    2. Điền "display_name" (tên hiển thị kèm emoji) + "items" (xem cấu trúc 1 item bên
       dưới, gom theo "category" để hiển thị đúng thứ tự trong menu).
    3. Admin tạo 1 role Discord thật cho chủ quán MỚI, rồi điền vào `.env`:
           SHOP_OWNER_<KEY_VIẾT_HOA>_ROLE_ID=<id_role>
       VD key "quan_moi" -> biến `.env` là `SHOP_OWNER_QUAN_MOI_ROLE_ID`.
       config.py TỰ ĐỘNG sinh biến .env tương ứng cho MỌI key có trong SHOPS (xem
       config.py::SHOP_OWNER_ROLE_IDS) — không cần sửa gì thêm ở config.py.
    Để trống (0) role của quán nào -> `!give` của quán đó báo "chưa cấu hình role chủ
    quán", KHÔNG làm crash bot, KHÔNG ảnh hưởng các quán khác.

Cấu trúc 1 item:
    {
        "name": str            — tên hiển thị kèm emoji + giá (dùng trong menu + log !give).
        "type": str            — "food" (chỉ hồi Đói) | "drink" (chỉ hồi Khát) |
                                   "combo" (hồi CẢ HAI, dùng cho set/combo).
        "hunger": float        — số điểm Đói hồi được (0 nếu type="drink").
        "thirst": float        — số điểm Khát hồi được (0 nếu type="food").
        "alcohol": bool        — CHỈ để hiển thị badge 🍷 cảnh báo (đồ có cồn) — số điểm
                                   "thirst" ở trên ĐÃ được tính thấp hơn hẳn so với đồ
                                   không cồn CÙNG MỨC GIÁ (đúng đời thực: rượu càng mạnh
                                   càng lợi tiểu/mất nước, giải khát kém hơn nước lọc).
    }
Item key (VD "nuoc_khoang_tinh_khiet") là ID DÙNG TRONG LỆNH `!give` — ngắn gọn, không
dấu, không khoảng trắng.
"""

from data.recipes import COOKING_SHOP_KEY, COOKING_SHOP_DISPLAY, dish_as_shop_item  # món tự nấu (data/recipes.py)

SHOPS: dict[str, dict] = {
    # =================================================================
    # QUÁN 1 — Quán Rượu Ven Đường
    # =================================================================
    "quan_ruou_ven_duong": {
        "display_name": "🍷 Quán Rượu Ven Đường",
        "categories": [
            "🥂 Bàn Tay Bạc", "🍸 Pha Chế", "🍺 Bình Dân", "🥃 Mạnh",
            "🍾 Thượng Lưu", "🍿 Đồ Ăn Nhấm", "🎲 Tự Chọn",
        ],
        "items": {
            # --- 🥂 Bàn Tay Bạc ---
            "nuoc_pha_che_bartender": {"name": "🍹 Nước Pha Chế Của Bartender (500k)", "type": "drink", "hunger": 0, "thirst": 45, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "ruou_bi_truyen": {"name": "🍶 Rượu Bí Truyền Của Quán (999k)", "type": "drink", "hunger": 0, "thirst": 55, "alcohol": True, "category": "🥂 Bàn Tay Bạc"},
            "nuoc_khoang_tinh_khiet": {"name": "💧 Nước Khoáng Tinh Khiết (10k)", "type": "drink", "hunger": 0, "thirst": 8, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "nuoc_co_ga": {"name": "🥤 Có Ga (25k)", "type": "drink", "hunger": 0, "thirst": 12, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "tra_xanh_da_lanh": {"name": "🍵 Trà Xanh Đá Lạnh (20k)", "type": "drink", "hunger": 0, "thirst": 10, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "tra_thao_moc_giai_ruou": {"name": "🌿 Trà Thảo Mộc Giải Rượu (50k)", "type": "drink", "hunger": 0, "thirst": 20, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "nuoc_ep_trai_cay": {"name": "🍊 Nước Ép Trái Cây Tươi (40k)", "type": "drink", "hunger": 0, "thirst": 18, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "nuoc_dua_tuoi": {"name": "🥥 Nước Dừa Tươi (45k)", "type": "drink", "hunger": 0, "thirst": 20, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "nuoc_tang_luc": {"name": "⚡ Nước Tăng Lực (30k)", "type": "drink", "hunger": 0, "thirst": 14, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "soda_chanh_duong": {"name": "🍋 Soda Chanh Đường (35k)", "type": "drink", "hunger": 0, "thirst": 15, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "mocktail_binh_minh": {"name": "🌅 Mocktail \"Bình Minh\" - Không cồn (60k)", "type": "drink", "hunger": 0, "thirst": 24, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "sinh_to_nang_luong_sach": {"name": "🥤 Sinh Tố \"Năng Lượng Sạch\" (75k)", "type": "drink", "hunger": 0, "thirst": 28, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "ca_phe_den_tinh_tao": {"name": "☕ Cà Phê Đen \"Tỉnh Táo\" (30k)", "type": "drink", "hunger": 0, "thirst": 12, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},
            "ca_phe_sua_dam_da": {"name": "☕ Cà Phê Sữa \"Đậm Đà\" (40k)", "type": "drink", "hunger": 0, "thirst": 16, "alcohol": False, "category": "🥂 Bàn Tay Bạc"},

            # --- 🍸 Pha Chế (cocktail, toàn bộ có cồn) ---
            "martini_co_dien": {"name": "🍸 Martini \"Cổ Điển\" (150k)", "type": "drink", "hunger": 0, "thirst": 30, "alcohol": True, "category": "🍸 Pha Chế"},
            "mojito_bac_ha_dem": {"name": "🍸 Mojito \"Bạc Hà Đêm\" (120k)", "type": "drink", "hunger": 0, "thirst": 26, "alcohol": True, "category": "🍸 Pha Chế"},
            "long_island_toi_pham": {"name": "🍸 Long Island \"Tội Phạm\" (200k)", "type": "drink", "hunger": 0, "thirst": 34, "alcohol": True, "category": "🍸 Pha Chế"},
            "cosmopolitan_sanh_dieu": {"name": "🍸 Cosmopolitan \"Sành Điệu\" (180k)", "type": "drink", "hunger": 0, "thirst": 32, "alcohol": True, "category": "🍸 Pha Chế"},
            "margarita_muoi_bien": {"name": "🍸 Margarita \"Muối Biển\" (160k)", "type": "drink", "hunger": 0, "thirst": 30, "alcohol": True, "category": "🍸 Pha Chế"},
            "old_fashioned_bui_bam": {"name": "🥃 Old Fashioned \"Bụi Bặm\" (220k)", "type": "drink", "hunger": 0, "thirst": 36, "alcohol": True, "category": "🍸 Pha Chế"},
            "bloody_mary_bao_thu": {"name": "🍹 Bloody Mary \"Báo Thù\" (250k)", "type": "drink", "hunger": 0, "thirst": 38, "alcohol": True, "category": "🍸 Pha Chế"},
            "negroni_pho_vang": {"name": "🍸 Negroni \"Phố Vắng\" (240k)", "type": "drink", "hunger": 0, "thirst": 37, "alcohol": True, "category": "🍸 Pha Chế"},

            # --- 🍺 Bình Dân ---
            "tra_da_via_he": {"name": "🧊 Trà Đá \"Vỉa Hè\" (20k)", "type": "drink", "hunger": 0, "thirst": 10, "alcohol": False, "category": "🍺 Bình Dân"},
            "bia_hoi_pho_cu": {"name": "🍺 Bia Hơi Phố Cũ (30k)", "type": "drink", "hunger": 0, "thirst": 16, "alcohol": True, "category": "🍺 Bình Dân"},
            "cocktail_khoi_nghiep": {"name": "🍹 Cocktail \"Khởi Nghiệp\" (50k)", "type": "drink", "hunger": 0, "thirst": 20, "alcohol": True, "category": "🍺 Bình Dân"},
            "ruou_gao_truyen_thong": {"name": "🍶 Rượu Gạo Truyền Thống (80k)", "type": "drink", "hunger": 0, "thirst": 26, "alcohol": True, "category": "🍺 Bình Dân"},
            "bia_lon_dai_chung": {"name": "🍺 Bia Lon \"Đại Chúng\" (40k)", "type": "drink", "hunger": 0, "thirst": 18, "alcohol": True, "category": "🍺 Bình Dân"},

            # --- 🥃 Mạnh (rượu mạnh, luôn có cồn) ---
            "vodka_tau_thoat": {"name": "🥃 Vodka \"Tẩu Thoát\" (250k)", "type": "drink", "hunger": 0, "thirst": 34, "alcohol": True, "category": "🥃 Mạnh"},
            "whiskey_vao_tu_ra_toi": {"name": "🥃 Whiskey \"Vào Tù Ra Tội\" (350k)", "type": "drink", "hunger": 0, "thirst": 40, "alcohol": True, "category": "🥃 Mạnh"},
            "tequila_duoi_bat": {"name": "🥃 Tequila \"Đuổi Bắt\" (450k)", "type": "drink", "hunger": 0, "thirst": 44, "alcohol": True, "category": "🥃 Mạnh"},
            "gin_pha_ket": {"name": "🥃 Gin \"Phá Két\" (400k)", "type": "drink", "hunger": 0, "thirst": 42, "alcohol": True, "category": "🥃 Mạnh"},
            "ruou_manh_dac_biet": {"name": "🥃 Rượu Mạnh \"Đặc Biệt\" (500k)", "type": "drink", "hunger": 0, "thirst": 46, "alcohol": True, "category": "🥃 Mạnh"},

            # --- 🍾 Thượng Lưu ---
            "champagne_quyen_ru": {"name": "🥂 Champagne \"Quyến Rũ\" (300k)", "type": "drink", "hunger": 0, "thirst": 38, "alcohol": True, "category": "🍾 Thượng Lưu"},
            "vang_do_dem_khong_ngu": {"name": "🍷 Vang Đỏ \"Đêm Không Ngủ\" (500k)", "type": "drink", "hunger": 0, "thirst": 45, "alcohol": True, "category": "🍾 Thượng Lưu"},
            "ruou_mo_say_dam": {"name": "🍷 Rượu Mơ \"Say Đắm\" (700k)", "type": "drink", "hunger": 0, "thirst": 50, "alcohol": True, "category": "🍾 Thượng Lưu"},
            "cognac_doc_quyen": {"name": "🥃 Cognac \"Độc Quyền\" (1.000k)", "type": "drink", "hunger": 0, "thirst": 58, "alcohol": True, "category": "🍾 Thượng Lưu"},
            "vang_bac_cao_cap": {"name": "🍷 Vang Bạc Cao Cấp (1.500k)", "type": "drink", "hunger": 0, "thirst": 65, "alcohol": True, "category": "🍾 Thượng Lưu"},

            # --- 🍿 Đồ Ăn Nhấm (food) ---
            "dau_phong_luoc": {"name": "🥜 Đậu Phộng Luộc (20k)", "type": "food", "hunger": 10, "thirst": 0, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "kho_muc_nuong": {"name": "🦑 Khô Mực Nướng (80k)", "type": "food", "hunger": 22, "thirst": 0, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "kho_bo_cay": {"name": "🥩 Khô Bò Cay (120k)", "type": "food", "hunger": 28, "thirst": 0, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "pho_mai_va_trai_cay": {"name": "🧀 Phô Mai & Trái Cây (250k)", "type": "food", "hunger": 40, "thirst": 0, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "canh_ga_chien_mam": {"name": "🍗 Cánh Gà Chiên Mắm (150k)", "type": "food", "hunger": 32, "thirst": 0, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "khoai_tay_chien": {"name": "🍟 Khoai Tây Chiên (80k)", "type": "food", "hunger": 22, "thirst": 0, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "combo_tuu_quan": {"name": "🍽️ Combo \"Tửu Quán\" (300k)", "type": "combo", "hunger": 45, "thirst": 20, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},
            "set_dai_gia": {"name": "👑 Set \"Đại Gia\" (600k)", "type": "combo", "hunger": 70, "thirst": 40, "alcohol": False, "category": "🍿 Đồ Ăn Nhấm"},

            # --- 🎲 Tự Chọn ---
            "tu_chon_nuoc_coctail_ruou_bia": {"name": "🎲 Nước/Cocktail/Rượu/Bia Tự Chọn (100k)", "type": "drink", "hunger": 0, "thirst": 25, "alcohol": False, "category": "🎲 Tự Chọn"},
        },
    },

    # =================================================================
    # QUÁN 2 — Quán Ăn Liên Chủng (fantasy race BBQ/quán ăn)
    # =================================================================
    "quan_an_lien_chung": {
        "display_name": "🍗 Quán Ăn Liên Chủng",
        "categories": ["🍜 Món Chính", "🍖 BBQ", "🍲 Súp", "🥗 Salad", "🥤 Đồ Uống"],
        "items": {
            # --- 🍜 Món Chính ---
            "udon_lon_rung": {"name": "🍜 Udon Lợn Rừng (100k)", "type": "food", "hunger": 30, "thirst": 0, "alcohol": False, "category": "🍜 Món Chính"},
            "hamburger_nhan_dwarf": {"name": "🍔 Hamburger Nhân Dwarf (80k)", "type": "food", "hunger": 26, "thirst": 0, "alcohol": False, "category": "🍜 Món Chính"},
            "com_chien_trung_harpy": {"name": "🍳 Cơm Chiên Trứng Harpy (70k)", "type": "food", "hunger": 24, "thirst": 0, "alcohol": False, "category": "🍜 Món Chính"},

            # --- 🍖 BBQ ---
            "duoi_dragonborn": {"name": "🍖 Đuôi Dragonborn (500k)", "type": "food", "hunger": 65, "thirst": 0, "alcohol": False, "category": "🍖 BBQ"},
            "chan_lizardfolk": {"name": "🍖 Chân Lizardfolk (350k)", "type": "food", "hunger": 50, "thirst": 0, "alcohol": False, "category": "🍖 BBQ"},
            "than_siren": {"name": "🍖 Thân Siren (300k)", "type": "food", "hunger": 46, "thirst": 0, "alcohol": False, "category": "🍖 BBQ"},
            "suon_gnome": {"name": "🍖 Sườn Gnome (250k)", "type": "food", "hunger": 40, "thirst": 0, "alcohol": False, "category": "🍖 BBQ"},

            # --- 🍲 Súp ---
            "orc_thai_soi": {"name": "🍲 Orc Thái Sợi (90k)", "type": "food", "hunger": 26, "thirst": 0, "alcohol": False, "category": "🍲 Súp"},
            "rau_cu_human_vien": {"name": "🍲 Rau Củ Human Viên (70k)", "type": "food", "hunger": 22, "thirst": 0, "alcohol": False, "category": "🍲 Súp"},
            "beastfolk_bam_nho": {"name": "🍲 Beastfolk Băm Nhỏ (80k)", "type": "food", "hunger": 24, "thirst": 0, "alcohol": False, "category": "🍲 Súp"},
            "bi_do": {"name": "🎃 Bí Đỏ (35k)", "type": "food", "hunger": 14, "thirst": 0, "alcohol": False, "category": "🍲 Súp"},

            # --- 🥗 Salad ---
            "uc_tengu": {"name": "🥗 Ức Tengu (60k)", "type": "food", "hunger": 18, "thirst": 0, "alcohol": False, "category": "🥗 Salad"},
            "rau_nhiet_doi": {"name": "🥗 Rau Nhiệt Đới (55k)", "type": "food", "hunger": 16, "thirst": 0, "alcohol": False, "category": "🥗 Salad"},
            "merfolk": {"name": "🥗 Merfolk (60k)", "type": "food", "hunger": 18, "thirst": 0, "alcohol": False, "category": "🥗 Salad"},

            # --- 🥤 Đồ Uống ---
            "nuoc_phao_hoa": {"name": "🥤 Nước Pháo Hoa (50k)", "type": "drink", "hunger": 0, "thirst": 20, "alcohol": False, "category": "🥤 Đồ Uống"},
            "nuoc_lua_mach_len_men": {"name": "🍺 Nước Lúa Mạch Lên Men (30k)", "type": "drink", "hunger": 0, "thirst": 16, "alcohol": True, "category": "🥤 Đồ Uống"},
            "nuoc_gao_tuoi": {"name": "🥤 Nước Gạo Tươi (25k)", "type": "drink", "hunger": 0, "thirst": 12, "alcohol": False, "category": "🥤 Đồ Uống"},
            "nuoc_hoi_carbon": {"name": "🥤 Nước Hơi Carbon (15k)", "type": "drink", "hunger": 0, "thirst": 8, "alcohol": False, "category": "🥤 Đồ Uống"},
        },
    },

    # ĐỂ THÊM QUÁN MỚI: copy 1 block phía trên, đổi key + display_name + items, rồi
    # điền role .env tương ứng (xem docstring đầu file) — KHÔNG cần sửa gì thêm.
}

# Danh sách key quán hiện có — config.py dùng để TỰ SINH biến .env
# `SHOP_OWNER_<KEY>_ROLE_ID` cho TỪNG quán (xem config.py::SHOP_OWNER_ROLE_IDS).
SHOP_KEYS: list[str] = list(SHOPS.keys())


def get_shop(shop_key: str) -> dict | None:
    """Data của 1 quán theo key, None nếu key lạ/không tồn tại."""
    return SHOPS.get(shop_key)


def get_item(shop_key: str, item_key: str) -> dict | None:
    """Data của 1 item trong 1 quán cụ thể, None nếu quán hoặc item không tồn tại."""
    if shop_key == COOKING_SHOP_KEY:  # quán ẢO "Món Tự Nấu" — xem data/recipes.py.
        return dish_as_shop_item(item_key)
    shop = get_shop(shop_key)
    if shop is None:
        return None
    return shop["items"].get(item_key)


def shop_display_name(shop_key: str) -> str:
    """Tên hiển thị an toàn — trả về chính `shop_key` (kèm dấu ❓) nếu key lạ."""
    if shop_key == COOKING_SHOP_KEY:
        return COOKING_SHOP_DISPLAY
    shop = get_shop(shop_key)
    return shop["display_name"] if shop is not None else f"❓ {shop_key} (quán không tồn tại)"


def items_by_category(shop_key: str) -> list[tuple[str, list[tuple[str, dict]]]]:
    """Gom item của 1 quán theo `category`, SẮP ĐÚNG thứ tự khai báo ở `categories` —
    trả về list[(category_name, list[(item_key, item_data)])]. Quán key lạ -> []."""
    shop = get_shop(shop_key)
    if shop is None:
        return []
    result = []
    for category in shop.get("categories", []):
        rows = [(k, v) for k, v in shop["items"].items() if v.get("category") == category]
        if rows:
            result.append((category, rows))
    # Item nào lỡ không khớp category nào trong "categories" (VD gõ sai chính tả) vẫn
    # được gom vào 1 nhóm "Khác" ở cuối, KHÔNG bị lặng lẽ biến mất khỏi /menu.
    known_categories = set(shop.get("categories", []))
    leftover = [(k, v) for k, v in shop["items"].items() if v.get("category") not in known_categories]
    if leftover:
        result.append(("📦 Khác", leftover))
    return result
