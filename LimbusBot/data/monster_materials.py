"""data/monster_materials.py

Database "Nguyên Liệu Quái Vật" — phần THẬT cho ý tưởng gốc "Kho lưu trữ nguyên liệu
quái vật trước khi vận chuyển đi nơi khác" (🔑 Kho Lưu Trữ Vũ Khí/Vật Tư, khu Chức Năng
& Quản Lý Hội Mạo Hiểm Giả) — trước đây chỉ là flavor text, bản này cấp NGUỒN THẬT
(rơi ra khi hoàn thành nhiệm vụ hạng Vàng/Bạch Kim, xem core/guild_quests.py +
core/monster_materials.py::roll_material_drop() — HOẶC MỚI: dọn sạch 1 tầng Tháp
Zenith, xem BABEL_TOWER_DROP_TABLE bên dưới + core/monster_materials.py::
roll_babel_material_drop()) và NƠI TIÊU THẬT (bán lấy Goll).

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/guild_quests.py, data/guild_supplies.py.

Chỉ 2 hạng nhiệm vụ Vàng/Bạch Kim mới có bảng rơi (MATERIAL_DROP_TABLE) — Đồng/Bạc là
việc vặt an toàn, không đụng quái nên KHÔNG có nguyên liệu để nhặt, đúng lore.

===================================================================
🗼 BABEL_TOWER_DROP_TABLE (MỚI) — Tháp Zenith LÀ combat thật (không phải việc vặt như
Nhiệm Vụ Đồng/Bạc), nên MỌI tầng dọn sạch đều có cơ hội rơi nguyên liệu, kể cả tầng
thường — chỉ khác nhau ở TỈ LỆ/ĐỘ HIẾM theo 2 trục:
    1. `region_key` (data/babel_floors.py::BABEL_REGIONS) — Vùng càng sâu, nguyên liệu
       càng hiếm/giá trị càng cao, đúng tinh thần "quái mạnh hơn -> nguyên liệu quý hơn".
    2. "normal" (tầng thường, 2-4 quái) vs "boss" (mid-boss/Boss Giữ Tầng/Boss Vùng/
       Boss Cuối — LUÔN đúng 1 quái mạnh) — tầng boss tỉ lệ rơi CAO HƠN HẲN, pool cũng
       thiên về nguyên liệu quý hơn tầng thường CÙNG Vùng.
Dùng CHUNG 4 nguyên liệu ở MONSTER_MATERIALS phía trên — không tạo thêm loại nguyên
liệu mới riêng cho Tháp, giữ đúng 1 Kho Nguyên Liệu duy nhất cho toàn bộ nguồn rơi.
"""

MONSTER_MATERIALS: dict[str, dict] = {
    "mong_vuot_sac_ben": {
        "name": "🐾 Móng Vuốt Sắc Bén",
        "description": "Vuốt của quái nhỏ quanh Làng — dùng rèn vũ khí thô, thợ rèn thu mua đều tay.",
        "sell_price": 40,
        "mana_concentration": 0.05,  # nồng độ ma lực 0.0-1.0 — xem data/recipes.py (nhiễm khi nấu)
    },
    "loi_ma_thach_vo": {
        "name": "💠 Lõi Ma Thạch Vỡ",
        "description": "Mảnh vỡ từ lõi năng lượng của quái tầm trung — vẫn còn dư năng lượng dùng được.",
        "sell_price": 90,
        "mana_concentration": 0.35,  # nồng độ ma lực 0.0-1.0 — xem data/recipes.py (nhiễm khi nấu)
    },
    "vay_quai_khong_ro_nguon_goc": {
        "name": "🐉 Vảy Quái Không Rõ Nguồn Gốc",
        "description": "Vảy cứng bất thường nhặt được từ khu vực nguy hiểm — chưa ai xác định được loài quái nào.",
        "sell_price": 220,
        "mana_concentration": 0.6,  # nồng độ ma lực 0.0-1.0 — xem data/recipes.py (nhiễm khi nấu)
    },
    "tinh_the_hu_vo": {
        "name": "🔮 Tinh Thể Hư Vô",
        "description": "Tinh thể hiếm ngưng tụ từ dư âm một trận chiến sinh tử — thương hội lớn trả giá cao.",
        "sell_price": 600,
        "mana_concentration": 0.9,  # nồng độ ma lực 0.0-1.0 — xem data/recipes.py (nhiễm khi nấu)
    },
}

MATERIAL_KEYS: list[str] = list(MONSTER_MATERIALS.keys())

# tier (data/guild_quests.py::TIER_ORDER) -> bảng rơi khi HOÀN THÀNH THÀNH CÔNG nhiệm
# vụ tier đó (xem core/monster_materials.py::roll_material_drop()). Tier không có mặt
# ở đây (dong/bac) -> KHÔNG rơi gì.
MATERIAL_DROP_TABLE: dict[str, dict] = {
    "vang": {
        "pool": ["mong_vuot_sac_ben", "loi_ma_thach_vo"],
        "drop_chance": 0.7,
        "count_min": 1, "count_max": 2,
    },
    "bach_kim": {
        "pool": ["vay_quai_khong_ro_nguon_goc", "tinh_the_hu_vo"],
        "drop_chance": 0.9,
        "count_min": 1, "count_max": 3,
    },
}


# region_key (data/babel_floors.py) -> {"normal": {...}, "boss": {...}} — mỗi nhánh
# cùng hình dạng {"pool", "drop_chance", "count_min", "count_max"} như MATERIAL_DROP_TABLE
# ở trên, đọc bởi core/monster_materials.py::roll_babel_material_drop().
BABEL_TOWER_DROP_TABLE: dict[str, dict[str, dict]] = {
    "outer_rim": {  # Vùng I — Ngoại Vi (Tầng 1-200)
        "normal": {"pool": ["mong_vuot_sac_ben"], "drop_chance": 0.35, "count_min": 1, "count_max": 2},
        "boss": {"pool": ["mong_vuot_sac_ben", "loi_ma_thach_vo"], "drop_chance": 0.9, "count_min": 1, "count_max": 3},
    },
    "ancient_ruins": {  # Vùng II — Trung Tầng (Tầng 201-600)
        "normal": {"pool": ["mong_vuot_sac_ben", "loi_ma_thach_vo"], "drop_chance": 0.45, "count_min": 1, "count_max": 2},
        "boss": {"pool": ["loi_ma_thach_vo", "vay_quai_khong_ro_nguon_goc"], "drop_chance": 0.95, "count_min": 1, "count_max": 3},
    },
    "demon_realm": {  # Vùng III — Tầng Sâu (Tầng 601-1000)
        "normal": {"pool": ["loi_ma_thach_vo", "vay_quai_khong_ro_nguon_goc"], "drop_chance": 0.55, "count_min": 1, "count_max": 2},
        "boss": {"pool": ["vay_quai_khong_ro_nguon_goc", "tinh_the_hu_vo"], "drop_chance": 1.0, "count_min": 1, "count_max": 4},
    },
}


def get_mana_concentration(material_key: str) -> float:
    """Nồng độ ma lực 0.0-1.0 của 1 nguyên liệu (0.0 nếu key lạ) — quyết định độ dễ nhiễm
    khi nấu thành món (data/recipes.py::cook_taint_chance())."""
    material = MONSTER_MATERIALS.get(material_key)
    return material.get("mana_concentration", 0.0) if material else 0.0


def get_material(material_key: str) -> dict | None:
    return MONSTER_MATERIALS.get(material_key)


def material_display_name(material_key: str) -> str:
    material = get_material(material_key)
    return material["name"] if material is not None else f"❓ {material_key} (nguyên liệu đã ngừng hỗ trợ)"