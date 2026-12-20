"""data/accessories.py

Database "Phụ Kiện" (ACCESSORIES, slot accessory_1/accessory_2) + "Khiên" (SHIELDS,
slot shield) — xem core/equipment.py cho cách 2 database này được dùng trong combat.

===================================================================
NGUỒN SỐ LIỆU — ✅ VERIFIED, người dùng tự paste bảng "Dropped/Vel-Bought
Accessories" và "Shields" từ https://swordburst2.fandom.com/wiki/Item_Database (cùng
nguồn với data/armor.py). Đã CHỦ ĐỘNG BỎ 2 nhóm phụ dù có trong bảng gốc:
  - "Cape/Body Aura" thuộc mục cosmetics-only (Stats: "None", mua = Robux/Chest thật,
    KHÔNG rơi/farm được trong game) — không có ý nghĩa gameplay để đưa vào 1 bot kinh
    tế nội bộ (không bán Robux thật). Muốn thêm dạng "phụ kiện thời trang thuần túy,
    KHÔNG cộng stat" (chỉ để khoe) thì làm 1 bảng riêng, đừng trộn vào đây.
  - "Egg of..." (chỉ +2%/+5% Jump Boost) — bot hiện KHÔNG có cơ chế Jump Boost, bỏ qua.

===================================================================
⚠️ QUY ĐỔI STAT THẬT (%Health/%Stamina + Defense flat) -> field mà core/
equipment.py::accessory_bonus_totals() ĐANG ĐỌC ĐƯỢC (chỉ 3 field:
bonus_damage_percent / crit_bonus_percent / mana_cost_reduction_percent — KHÔNG có
khái niệm "%Health"/"%Stamina" nào trong code hiện tại):
===================================================================
GIẢ ĐỊNH CÓ CĂN CỨ (như tinh thần weapons.py/armor.py) — mapping 1 "archetype" cho
MỖI phụ kiện dựa theo stat thật NỔI TRỘI nhất, rồi 1 mình field đó nhận
% bot (2 field còn lại = 0), CHỨ KHÔNG cộng dồn cả 3:
    - Tên có "Regen"                       -> "hoi_phuc"  -> mana_cost_reduction_percent
    - %Health thật >= %Stamina thật         -> "sinh_ton"  -> crit_bonus_percent
    - %Stamina thật > %Health thật          -> "suc_manh"  -> bonus_damage_percent
(archetype CHỈ mang tính hiển thị/UX — 2 phụ kiện CÙNG archetype đeo cùng lúc ở
accessory_1 + accessory_2 sẽ cộng dồn ĐÚNG 1 field, xem accessory_bonus_totals()).

    bot_percent = round(base_percent[tier] * hệ_số_biến_thiên, 1)
    hệ_số_biến_thiên = 1 + (thứ_tự_trong_tier / (N-1) - 0.5) * ITEM_VARIANCE_SPREAD_ACC

"wiki_defense"/"wiki_hp_percent"/"wiki_stamina_percent" GIỮ LẠI CHỈ ĐỂ FLAVOR/hiển thị
tham khảo (VD "% Health/Stamina gốc trong game thật") — KHÔNG dùng trong công thức.

===================================================================
🛡️🗡️ KHIÊN (SHIELDS) — core/equipment.py::resolve_incoming_damage() đọc
"block_chance_percent" (% cơ hội chặn HẲN 1 đòn) + "block_reduction_percent" (% giảm
dmg NẾU chặn trúng). Game gốc KHÔNG có 2 số này (chỉ có Defense flat) -> gán theo
Cấp Bậc, GIẢ ĐỊNH CÓ CĂN CỨ y hệt Giáp — Defense flat thật CHỈ dùng để SẮP THỨ TỰ
trong Cấp Bậc (biến thiên nhẹ), không quy đổi trực tiếp.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/weapons.py, data/armor.py.
"""

# ===================================================================
# 💍 4 CẤP BẬC PHỤ KIỆN (game gốc bảng Accessories chỉ có 4 Rarity xuất hiện —
# KHÔNG có Burst/Tribute trong dữ liệu người dùng gửi, nên KHÔNG thêm 2 tier đó ở
# đây để tránh bịa số).
# ===================================================================
ACCESSORY_TIERS: dict[str, dict] = {
    "khoi_sinh": {
        "display_name": "⚪ Khởi Đầu",
        "base_percent": 2.0,
        "shop_price": 50,
        "sellable": True,
        "drop_weight": 60,
    },
    "tinh_luyen": {
        "display_name": "🟢 Tinh Luyện",
        "base_percent": 4.5,
        "shop_price": 220,
        "sellable": True,
        "drop_weight": 28,
    },
    "tinh_anh": {
        "display_name": "🔵 Tinh Anh",
        "base_percent": 8.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 10,
    },
    "huyen_thoai": {
        "display_name": "🟡 Huyền Thoại",
        "base_percent": 13.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 2,
    },
}
ACCESSORY_TIER_KEYS: list[str] = ["khoi_sinh", "tinh_luyen", "tinh_anh", "huyen_thoai"]

ACCESSORY_TIER_LEVEL_REQ: dict[str, dict[str, int]] = {
    "khoi_sinh": {"base": 1, "spread": 3},
    "tinh_luyen": {"base": 5, "spread": 5},
    "tinh_anh": {"base": 12, "spread": 8},
    "huyen_thoai": {"base": 22, "spread": 13},
}

ITEM_VARIANCE_SPREAD_ACC = 0.30
ACCESSORY_MAX_PERCENT = 20.0

ARCHETYPE_FIELD: dict[str, str] = {
    "hoi_phuc": "mana_cost_reduction_percent",
    "sinh_ton": "crit_bonus_percent",
    "suc_manh": "bonus_damage_percent",
}
ARCHETYPE_LABEL: dict[str, str] = {
    "hoi_phuc": "💧 Hồi Phục",
    "sinh_ton": "❤️ Sinh Tồn",
    "suc_manh": "🔥 Sức Mạnh",
}
# 🆕 Danh sách archetype THẬT (khoá của 2 dict trên) — cogs/soul_book_equipment.py và
# core/babel_party.py (BOSS_GEAR_DROP_TABLES, kind="accessory") đều cần liệt kê/lặp
# qua TỪNG archetype (VD gộp cả 3 archetype thành 1 pool theo tier để roll drop, hoặc
# tách dropdown "chọn trường" trước khi chọn món cụ thể) — thêm hằng số này để 2 nơi
# đó import được thay vì tự đoán lại `list(ARCHETYPE_FIELD)` mỗi nơi 1 kiểu.
ACCESSORY_ARCHETYPES: list[str] = list(ARCHETYPE_FIELD.keys())


def _archetype(name: str, hp: int, stam: int) -> str:
    if "regen" in name.lower():
        return "hoi_phuc"
    return "sinh_ton" if hp >= stam else "suc_manh"


def _level_req(table: dict, tier_key: str, index: int, total: int) -> int:
    cfg = table[tier_key]
    if total <= 1:
        return cfg["base"]
    return cfg["base"] + round(index / (total - 1) * cfg["spread"])


def _item_multiplier(index: int, total: int, spread: float) -> float:
    if total <= 1:
        return 1.0
    frac = index / (total - 1)
    return 1.0 + (frac - 0.5) * spread


def _slug(name: str) -> str:
    out = []
    for ch in name.lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in " _-'":
            out.append("_")
    slug = "".join(out)
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug.strip("_")


# ===================================================================
# ✅ TÊN + LEVEL + Defense(flat, flavor) + %Health/%Stamina THẬT — trích nguyên văn
# từ bảng "Dropped/Vel-Bought Accessories" (Item Database), sắp theo Level tăng dần.
# tuple = (tên, level_thật, defense_thật_flavor, %Health_thật, %Stamina_thật)
# ===================================================================
REAL_ACCESSORY_ITEMS: dict[str, list[tuple[str, int, int, int, int]]] = {
    "khoi_sinh": [
        ("Hanging Jack O'lantern", 1, 0, 12, 6),
        ("Hip Jack O'lantern", 1, 0, 6, 12),
        ("Ruined Kobold Helmet", 7, 0, 4, 0),
        ("Feathered Autumn Hat", 15, 0, 0, 8),
        ("Wood Mask", 21, 0, 10, 0),
        ("Festive Top Hat", 29, 0, 0, 11),
        ("Hanging Lantern", 92, 0, 12, 6),
        ("Hip Lantern", 92, 0, 6, 12),
    ],
    "tinh_luyen": [
        ("Kobold Helmet", 9, 0, 6, 0),
        ("Health Regen Necklace", 38, 0, 15, 0),
        ("Stamina Regen Necklace", 46, 0, 0, 15),
        ("Hanging Firefly Jar", 59, 0, 8, 4),
        ("Hip Firefly Jar", 59, 0, 4, 8),
        ("Balanced Regen Necklace", 62, 250, 8, 8),
        ("Petal Knight Helmet", 70, 700, 0, 10),
        ("Horns", 78, 0, 16, 0),
        ("Top Hat", 88, 0, 8, 15),
    ],
    "tinh_anh": [
        ("Yellow Cape", 1, 0, 3, 12),
        ("Purple Cape", 1, 0, 8, 8),
        ("Pink Cape", 1, 0, 12, 3),
        ("Easterian Cape", 1, 0, 30, 30),
        ("Borik's Mask", 24, 0, 6, 6),
        ("Sa'jun's Helmet", 50, 500, 4, 3),
        ("Skull Mask", 72, 0, -3, 21),
        ("Formaug's Necklace", 75, 0, 0, 21),
        ("Coffin", 82, 675, 20, -7),
        ("Crown of Thorns", 92, -375, 23, 5),
    ],
    "huyen_thoai": [
        ("Nightmare Cape", 1, 0, 40, 40),
        ("Midnight Bunny Helm", 100, 5000, 35, 35),
        ("Dracula's Cape", 100, 0, 50, 30),
        ("Carrot Claw Gauntlet", 200, 12000, 42, 42),
        ("Carrot Cartridge Belt", 270, 32000, 50, 50),
        ("Chef's Embrace", 400, 140000, 37, 5),
    ],
}

ACCESSORIES: dict[str, dict] = {}
for _tier_key in ACCESSORY_TIER_KEYS:
    _tier = ACCESSORY_TIERS[_tier_key]
    _items = REAL_ACCESSORY_ITEMS[_tier_key]
    _n = len(_items)
    _per_item_weight = _tier["drop_weight"] / _n if _n else 0
    for _idx, (_name, _real_level, _real_defense, _real_hp, _real_stam) in enumerate(_items):
        _item_key = f"accessory_{_slug(_name)}"
        _mult = _item_multiplier(_idx, _n, ITEM_VARIANCE_SPREAD_ACC)
        _percent = round(min(ACCESSORY_MAX_PERCENT, _tier["base_percent"] * _mult), 1)
        _arche = _archetype(_name, _real_hp, _real_stam)
        _entry = {
            "name": f"{_tier['display_name'].split(' ', 1)[0]} {_name}",
            "kind": "accessory",
            "archetype": _arche,
            "archetype_label": ARCHETYPE_LABEL[_arche],
            "tier": _tier_key,
            "tier_display": _tier["display_name"],
            "bonus_damage_percent": 0.0,
            "crit_bonus_percent": 0.0,
            "mana_cost_reduction_percent": 0.0,
            "shop_price": _tier["shop_price"],
            "sellable": _tier["sellable"],
            "drop_weight": _per_item_weight,
            "is_wiki_verified": True,
            "level_req": _level_req(ACCESSORY_TIER_LEVEL_REQ, _tier_key, _idx, _n),
            "wiki_level": _real_level,
            "wiki_defense": _real_defense,
            "wiki_hp_percent": _real_hp,
            "wiki_stamina_percent": _real_stam,
            "image_url": "",
        }
        _entry[ARCHETYPE_FIELD[_arche]] = _percent
        ACCESSORIES[_item_key] = _entry


# ===================================================================
# 🛡️🗡️ KHIÊN (SHIELDS) — trích từ mục "Shields" cùng trang Item Database.
# ===================================================================
SHIELD_TIERS: dict[str, dict] = {
    "khoi_sinh": {
        "display_name": "⚪ Khởi Đầu",
        "base_block_chance_percent": 8.0,
        "base_block_reduction_percent": 20.0,
        "shop_price": 70,
        "sellable": True,
        "drop_weight": 60,
    },
    "tinh_luyen": {
        "display_name": "🟢 Tinh Luyện",
        "base_block_chance_percent": 14.0,
        "base_block_reduction_percent": 32.0,
        "shop_price": 300,
        "sellable": True,
        "drop_weight": 28,
    },
    "tinh_anh": {
        "display_name": "🔵 Tinh Anh",
        "base_block_chance_percent": 20.0,
        "base_block_reduction_percent": 45.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 10,
    },
    "huyen_thoai": {
        "display_name": "🟡 Huyền Thoại",
        "base_block_chance_percent": 28.0,
        "base_block_reduction_percent": 60.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 2,
    },
}
SHIELD_TIER_KEYS: list[str] = ["khoi_sinh", "tinh_luyen", "tinh_anh", "huyen_thoai"]

SHIELD_TIER_LEVEL_REQ: dict[str, dict[str, int]] = {
    "khoi_sinh": {"base": 1, "spread": 3},
    "tinh_luyen": {"base": 5, "spread": 5},
    "tinh_anh": {"base": 12, "spread": 8},
    "huyen_thoai": {"base": 22, "spread": 13},
}

ITEM_VARIANCE_SPREAD_SHIELD = 0.30
SHIELD_MAX_BLOCK_CHANCE_PERCENT = 40.0
SHIELD_MAX_BLOCK_REDUCTION_PERCENT = 75.0

# tuple = (tên, level_thật, defense_thật_flavor)
REAL_SHIELD_ITEMS: dict[str, list[tuple[str, int, int]]] = {
    "khoi_sinh": [
        ("Holy Knight Shield", 70, 950),
        ("Light Paladin Shield", 88, 1475),
        ("Void Paladin Shield", 88, 1475),
        ("Dark Paladin Shield", 88, 1475),
        ("The Relic", 200, 11750),
    ],
    "tinh_luyen": [
        ("Novice Shield", 12, 75),
        ("Redguard Shield", 24, 175),
        ("Sunshine Shield", 35, 350),
        ("Clover Shield", 40, 500),
        ("Golem Shield", 48, 750),
        ("Boneplated Shield", 160, 3250),
    ],
    "tinh_anh": [
        ("Crimson Aegis", 1, 250),
        ("Rahjin's Shield", 15, 125),
        ("Snowflake Shield", 32, 625),
        ("Vel Coin Shield", 50, 1100),
        ("Wooden Bulwark Shield", 50, 815),
        ("Righteous Shield", 65, 875),
        ("Trident Shield", 75, 1100),
        ("Ashrune Shield", 80, 1350),
        ("Nightplate Shield", 96, 1800),
        ("Ruby Bulwark", 135, 5665),
        ("Hallow's Shield", 180, 4500),
        ("Mecha Shield", 200, 19000),
        ("Emerald Bulwark", 230, 19238),
        ("Astra Guidant", 250, 22167),
    ],
    "huyen_thoai": [
        ("Voided Embrace Shield", 60, 925),
        ("Demon Shield", 85, 1875),
        ("Fire Seeker Shield", 85, 1725),
        ("Liberator's Vengeance", 100, 2250),
        ("Volcanic Core", 100, 2362),
        ("Azured Bastion Shield", 150, 8500),
        ("Boomshock Shield", 200, 12650),
        ("Easterian Shield", 200, 12750),
        ("Tombo", 200, 5750),
        ("Nutcracker", 200, 13500),
        ("Ars Seraph Shield", 200, 12750),
        ("Spirit Shield", 225, 22400),
        ("Medusa", 250, 23400),
        ("Chronolyx", 275, 30750),
        ("Verdant Shield", 285, 32000),
        ("Geryon", 325, 44250),
    ],
}

SHIELDS: dict[str, dict] = {}
for _tier_key in SHIELD_TIER_KEYS:
    _tier = SHIELD_TIERS[_tier_key]
    _items = REAL_SHIELD_ITEMS[_tier_key]
    _n = len(_items)
    _per_item_weight = _tier["drop_weight"] / _n if _n else 0
    for _idx, (_name, _real_level, _real_defense) in enumerate(_items):
        _item_key = f"shield_{_slug(_name)}"
        _mult = _item_multiplier(_idx, _n, ITEM_VARIANCE_SPREAD_SHIELD)
        _chance = round(min(SHIELD_MAX_BLOCK_CHANCE_PERCENT, _tier["base_block_chance_percent"] * _mult), 1)
        _reduction = round(min(SHIELD_MAX_BLOCK_REDUCTION_PERCENT, _tier["base_block_reduction_percent"] * _mult), 1)
        SHIELDS[_item_key] = {
            "name": f"{_tier['display_name'].split(' ', 1)[0]} {_name}",
            "kind": "shield",
            "tier": _tier_key,
            "tier_display": _tier["display_name"],
            "block_chance_percent": _chance,
            "block_reduction_percent": _reduction,
            "shop_price": _tier["shop_price"],
            "sellable": _tier["sellable"],
            "drop_weight": _per_item_weight,
            "is_wiki_verified": True,
            "level_req": _level_req(SHIELD_TIER_LEVEL_REQ, _tier_key, _idx, _n),
            "wiki_level": _real_level,
            "wiki_defense": _real_defense,
            "image_url": "",
        }


def get_accessory(item_key: str) -> dict | None:
    return ACCESSORIES.get(item_key)


def accessories_by_archetype(archetype: str, tier_key: str) -> list[str]:
    """🆕 item_key của MỌI Phụ Kiện thuộc ĐÚNG `archetype` (xem ACCESSORY_ARCHETYPES)
    + `tier_key` này — cùng tinh thần data/weapons.py::items_for_class_tier() /
    data/armor.py::armor_keys_by_tier(), dùng bởi cogs/soul_book_equipment.py (dropdown
    lọc theo trường) và core/babel_party.py::_gear_pool_for_entry() (kind="accessory"
    trong BOSS_GEAR_DROP_TABLES). Rỗng nếu archetype/tier lạ hoặc không có món nào khớp
    — KHÔNG raise."""
    return [
        k for k, v in ACCESSORIES.items()
        if v.get("archetype") == archetype and v.get("tier") == tier_key
    ]


def get_shield(item_key: str) -> dict | None:
    return SHIELDS.get(item_key)


def get_gear_generic(item_key: str) -> dict | None:
    """Tra `item_key` (KHÔNG tiền tố) qua CẢ Phụ Kiện lẫn Khiên — dùng khi Cog chỉ
    biết đây là 1 trong 2 loại, không biết chính xác loại nào (VD hiển thị Kho Đồ)."""
    return ACCESSORIES.get(item_key) or SHIELDS.get(item_key)


def shop_accessory_keys() -> list[str]:
    return [k for k, v in ACCESSORIES.items() if v["shop_price"] is not None]


def shop_shield_keys() -> list[str]:
    return [k for k, v in SHIELDS.items() if v["shop_price"] is not None]
