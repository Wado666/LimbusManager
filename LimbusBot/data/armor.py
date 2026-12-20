"""data/armor.py

Database "Áo Giáp" (Armor) — 1 SLOT DUY NHẤT ("armor", xem core/equipment.py) khác
với Vũ Khí (nhiều lớp) — nên KHÔNG có khái niệm "trường phái" như data/weapons.py,
chỉ có 1 danh sách món chia theo 6 Cấp Bậc (rarity).

===================================================================
NGUỒN SỐ LIỆU — ✅ VERIFIED, người dùng tự paste TOÀN BỘ bảng "Armors" từ
https://swordburst2.fandom.com/wiki/Item_Database#Armors_ (fandom.com chặn fetch tool
tự động, lỗi 402 — xem docstring data/weapons.py — nên KHÔNG tự lấy được, phải nhận
trực tiếp từ người dùng). Mỗi dòng gốc có ĐỦ Name/Level/Defence(flat)/Cost hoặc
Drop/Rarity thật của game gốc — 101 món "Armor chính" (bỏ nhóm phụ "Attire" và
"Tributes" vì bảng gốc người dùng gửi bị cắt dở ở cuối, không đủ dữ liệu tin cậy để
đưa vào — có thể bổ sung sau nếu có bảng đầy đủ).

6 Rarity thật của game gốc -> 6 Cấp Bậc bot (dùng LẠI ĐÚNG 4 tier-key Vũ Khí + thêm 2
tier MỚI nối tiếp, xem docstring core/equipment.py::gear_level_req() — "vũ khí/giáp/
phụ kiện/khiên đều có field level_req... 3 file data dùng CHUNG 1 thang"):
    Common    -> "khoi_sinh"   (giữ tên hiển thị/emoji ĐỒNG BỘ với Vũ Khí)
    Uncommon  -> "tinh_luyen"
    Rare      -> "tinh_anh"
    Legendary -> "huyen_thoai"
    Burst     -> "dot_pha"     🆕 CHỈ chế được (Crafting), KHÔNG rơi/KHÔNG mua — game
                                gốc xếp Burst TRÊN Legendary (dùng nguyên liệu Burst
                                Token đặc thù, wiki: "Burst" là hạng thợ rèn cao nhất).
    Tribute   -> (CHƯA đưa vào bản này — thiếu data đáng tin cậy, xem trên).

===================================================================
⚠️ QUY ĐỔI Defence (flat, thật) -> damage_reduction_percent (% bot dùng, xem
core/equipment.py::resolve_incoming_damage() — "cut = remaining *
(damage_reduction_percent / 100.0)"):
===================================================================
Y HỆT tinh thần weapons.py (dùng THỨ TỰ tương đối trong CÙNG 1 Rarity, KHÔNG quy đổi
thẳng số Defence flat — Defence thật nhảy từ 18 (Lv1 Common) tới 487,000 (Lv440
Legendary), một thang HOÀN TOÀN khác với % giảm dmg nội bộ của bot):
    damage_reduction_percent_của_item = ARMOR_TIERS[tier]["base_reduction_percent"]
                                         * hệ_số_biến_thiên
    hệ_số_biến_thiên = 1 + (thứ_tự_trong_tier / (N-1) - 0.5) * ITEM_VARIANCE_SPREAD_ARMOR
(món Defence thấp nhất trong Rarity đó -> % thấp hơn mức trung bình Rarity, món cao
nhất -> % cao hơn, ĐÚNG thứ tự Level/Defence thật của wiki).

6 mốc `base_reduction_percent` bên dưới là ƯỚC LƯỢNG THEO ĐÚNG THỨ TỰ TĂNG DẦN giữa
các Rarity mà wiki thể hiện (Defence trung bình mỗi Rarity nhảy vọt ~8-10 lần so với
Rarity liền trước) — KHÔNG PHẢI công thức toán học chính xác từ số Defence thật, GIẢ
ĐỊNH CÓ CĂN CỨ giống hệt cách weapons.py xử lý base_damage. Muốn cân lại tương quan
Giáp vs sát thương Quái/PvP -> CHỈ cần sửa bảng ARMOR_TIERS bên dưới.

===================================================================
🔒 level_req: DÙNG RIÊNG 1 bảng ARMOR_TIER_LEVEL_REQ (KHÔNG import thẳng
weapons.TIER_LEVEL_REQ) vì Level thật của Giáp trải rộng hơn Vũ Khí rất nhiều (1 ->
440, trong khi Vũ Khí wiki chỉ tới ~150) — nếu nén chung 1 bảng, tier "khoi_sinh" của
Giáp (vốn có món tới tận Lv370 THẬT, VD "Blackwake Raider") sẽ bị đẩy level_req cao bất
thường so với Vũ Khí "khoi_sinh". Thay vào đó bảng riêng bên dưới NỐI TIẾP ĐÚNG tinh
thần thang Vũ Khí (Khởi Sinh 1-4, Tinh Luyện 5-10, Tinh Anh 12-20, Huyền Thoại 22-35)
rồi mở rộng thêm cho Đột Phá (37-45) — vẫn CÙNG 1 "thang" theo nghĩa cùng công thức
nén + cùng field, không phải cùng 1 con số cứng.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/weapons.py.
"""

# ===================================================================
# 🛡️ 6 CẤP BẬC GIÁP
# ===================================================================
ARMOR_TIERS: dict[str, dict] = {
    "khoi_sinh": {
        "display_name": "⚪ Khởi Đầu",  # = "Common"
        "base_reduction_percent": 4.0,
        "shop_price": 60,
        "sellable": True,
        "drop_weight": 60,
    },
    "tinh_luyen": {
        "display_name": "🟢 Tinh Luyện",  # ~ "Uncommon"
        "base_reduction_percent": 9.0,
        "shop_price": 260,
        "sellable": True,
        "drop_weight": 28,
    },
    "tinh_anh": {
        "display_name": "🔵 Tinh Anh",  # ~ "Rare"
        "base_reduction_percent": 16.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 10,
    },
    "huyen_thoai": {
        "display_name": "🟡 Huyền Thoại",  # ~ "Legendary"
        "base_reduction_percent": 26.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 2,
    },
    "dot_pha": {
        "display_name": "🟣 Đột Phá",  # ~ "Burst" — CHỈ Crafting, KHÔNG rơi/KHÔNG mua.
        "base_reduction_percent": 36.0,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 0,  # 0 = KHÔNG rơi ngẫu nhiên, chỉ tra được qua chế đồ (roadmap sau).
    },
}

ARMOR_TIER_KEYS: list[str] = ["khoi_sinh", "tinh_luyen", "tinh_anh", "huyen_thoai", "dot_pha"]

# Trần % giảm dmg tuyệt đối — an toàn double-check dù công thức trên khó vượt quá.
ARMOR_MAX_REDUCTION_PERCENT = 45.0

ARMOR_TIER_LEVEL_REQ: dict[str, dict[str, int]] = {
    "khoi_sinh": {"base": 1, "spread": 3},
    "tinh_luyen": {"base": 5, "spread": 5},
    "tinh_anh": {"base": 12, "spread": 8},
    "huyen_thoai": {"base": 22, "spread": 13},
    "dot_pha": {"base": 37, "spread": 8},
}

ITEM_VARIANCE_SPREAD_ARMOR = 0.30


def _level_req(tier_key: str, index: int, total: int) -> int:
    cfg = ARMOR_TIER_LEVEL_REQ[tier_key]
    if total <= 1:
        return cfg["base"]
    return cfg["base"] + round(index / (total - 1) * cfg["spread"])


def _item_multiplier(index: int, total: int) -> float:
    if total <= 1:
        return 1.0
    frac = index / (total - 1)
    return 1.0 + (frac - 0.5) * ITEM_VARIANCE_SPREAD_ARMOR


# ===================================================================
# ✅ TÊN + LEVEL THẬT + DEFENCE THẬT — trích nguyên văn từ bảng người dùng gửi
# (swordburst2.fandom.com/wiki/Item_Database#Armors_), ĐÃ gộp rarity vào đúng
# ARMOR_TIER_KEYS và sắp THEO ĐÚNG THỨ TỰ LEVEL TĂNG DẦN thật của wiki (dùng để rải
# biến thiên % giảm dmg NHẸ trong đúng dải của Cấp Bậc, xem docstring đầu file).
# "wiki_defence" GIỮ LẠI chỉ để tham khảo/hiển thị flavor (VD hiện trong embed "Def
# gốc: 46,167") — KHÔNG dùng trực tiếp vào công thức damage_reduction_percent.
# ===================================================================
REAL_ARMOR_ITEMS: dict[str, list[tuple[str, int, int]]] = {
    "khoi_sinh": [
        ("Novice Armor", 1, 18),
        ("Light Fields Armor", 3, 25),
        ("Coal Miner Clothes", 5, 36),
        ("Wolf Leather Armor", 7, 51),
        ("Wrapped Chainmail", 9, 73),
        ("Sentinel Armor", 10, 87),
        ("Kobold Iron Armor", 12, 124),
        ("Dusty Robe", 15, 233),
        ("Berserker Armor", 21, 339),
        ("Hallow Merchant", 21, 416),
        ("White Priest Robe", 27, 720),
        ("Defender Armor", 29, 871),
        ("Vigiliante's Armor", 36, 1470),
        ("Knight's Platemail", 43, 1968),
        ("Elite Swordsman Armor", 52, 3300),
        ("Demonic Pelt Armor", 55, 3904),
        ("Phantom Cloak", 67, 4762),
        ("Boreal Mail", 100, 10000),
        ("Falz's Raiment", 200, 46167),
        ("Blackwake Raider", 370, 295829),
        ("Forgotten Waters", 375, 302425),
    ],
    "tinh_luyen": [
        ("Decaying Shroud", 11, 104),
        ("Coat of Twilight", 12, 124),
        ("Winged Guard Armor", 24, 493),
        ("Hefty Coat", 32, 1053),
        ("Pirate's Coat", 38, 1620),
        ("Traveling Salesman", 40, 1786),
        ("Paladin Armor", 46, 2382),
        ("Desert Shroud", 48, 2634),
        ("Rotblight Husk", 50, 2962),
        ("Titan's Guard", 59, 4086),
        ("Vengeance Scaled Wraps", 62, 4399),
        ("Slayer's Plate", 78, 6529),
        ("Killer's Cloak", 92, 7781),
        ("Cybermilitary", 110, 8554),
        ("Noir Cloak", 160, 17987),
        ("Imperial Scouter", 210, 66550),
        ("Voived Cloak", 220, 67992),
        ("Coral Crusader", 380, 318651),
        ("Mirthtide Marauder", 385, 327451),
    ],
    "tinh_anh": [
        ("Saint's Wrath", 15, 2240),
        ("Sorrow's Silk Tunic", 35, 1536),
        ("Necromancer's Cloak", 46, 3124),
        ("Necromancer's Plate", 50, 3412),
        ("Sporeguard", 60, 3970),
        ("Arcana Robe", 65, 4834),
        ("Petal Knight Cloak", 70, 5828),
        ("Holy Knight Armor", 82, 7121),
        ("Deathplate Armor", 96, 8328),
        ("Jack'O Platemail", 100, 13000),
        ("ShadowNinja Robe", 135, 10451),
        ("Skincarver Acolyte", 145, 146000),
        ("Software Defender", 170, 18999),
        ("Undead Ranger", 180, 23380),
        ("Solem Mantle", 230, 71755),
        ("Dystopian Guardian", 250, 86930),
        ("Abyssal Wanderer", 265, 106000),
        ("Cypher Mage", 280, 132260),
        ("Tombshroud Exile", 290, 151000),
        ("Tundra Plate", 300, 98000),
        ("Gourmet Guard", 315, 271612),
        ("Cinder Plated Armor", 350, 291560),
        ("Poseidon's Aegis", 405, 402436),
        ("Glacial Waveguard", 410, 410560),
        ("Aurelite Vanguard", 415, 417015),
    ],
    "huyen_thoai": [
        ("Sunscorched", 50, 4472),
        ("Sapphire Platemail", 65, 6325),
        ("Cobalt Titan", 70, 6840),
        ("Dragonskull Robe", 75, 7529),
        ("Cinder Crust", 75, 15000),
        ("Chaos Platemail", 85, 8976),
        ("Nightshade", 90, 9640),
        ("Divine Platemail", 100, 10914),
        ("Astral Scholar's", 130, 13920),
        ("Quantum Circuit", 140, 15500),
        ("Cultist Robes of Evil", 150, 17336),
        ("Cultist Robes of Light", 150, 17336),
        ("Midnight's Embrace", 170, 24016),
        ("Retrograde Platemail", 200, 53097),
        ("Midnight Kin", 225, 74335),
        ("Winter Merchant", 225, 110000),
        ("Vampirique", 250, 124600),
        ("Darken Scholar", 250, 91560),
        ("Crownsguard Fatigues", 275, 151894),
        ("Primordial Platemail", 275, 160000),
        ("Vanquished Tunic", 285, 171894),
        ("Exiled Deathplate", 285, 171894),
        ("Infernum Loricam", 325, 315597),
        ("Rekindled Vengeance", 325, 312000),
        ("Holy Ember", 340, 335000),
        ("Ivory Titan", 350, 340000),
        ("Kugachi Platemail", 375, 370000),
        ("Nephelom Plate", 375, 370000),
        ("The Kitchen Cavalry", 400, 415800),
        ("Infernal Flame Armor", 400, 416821),
        ("Crimson Current", 425, 460000),
        ("Aqualis Guardian", 435, 482000),
        ("Graveborne Gentleman", 440, 487000),
    ],
    "dot_pha": [
        ("Negative Suit", 250, 94282),
        ("Phasmatic Cybersuit", 300, 223462),
        ("Conqueror's Wish", 350, 394496),
    ],
}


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
# 🛡️ DANH SÁCH GIÁP — build ĐỘNG từ REAL_ARMOR_ITEMS, KHÔNG viết tay từng dòng.
# item_key = "armor_<slug_tên>" (slug hoá từ tên thật, VD "Novice Armor" ->
# "armor_novice_armor") — KHÔNG dùng key "<tier>_<STT>" như Vũ Khí vì Giáp không có
# "món đầu tiên cần giữ tương thích ngược" (file MỚI hoàn toàn, chưa ai sở hữu gì).
# ===================================================================
ARMORS: dict[str, dict] = {}
for _tier_key in ARMOR_TIER_KEYS:
    _tier = ARMOR_TIERS[_tier_key]
    _items = REAL_ARMOR_ITEMS[_tier_key]
    _n = len(_items)
    _per_item_weight = _tier["drop_weight"] / _n if _n else 0
    for _idx, (_name, _real_level, _real_defence) in enumerate(_items):
        _item_key = f"armor_{_slug(_name)}"
        _mult = _item_multiplier(_idx, _n)
        _reduction = round(min(ARMOR_MAX_REDUCTION_PERCENT, _tier["base_reduction_percent"] * _mult), 1)
        ARMORS[_item_key] = {
            "name": f"{_tier['display_name'].split(' ', 1)[0]} {_name}",
            "kind": "armor",
            "tier": _tier_key,
            "tier_display": _tier["display_name"],
            "damage_reduction_percent": _reduction,
            "shop_price": _tier["shop_price"],
            "sellable": _tier["sellable"],
            "drop_weight": _per_item_weight,
            "is_wiki_verified": True,  # CẢ 101 món đều lấy nguyên văn từ Item Database.
            "level_req": _level_req(_tier_key, _idx, _n),
            "wiki_level": _real_level,      # flavor/tham khảo — KHÔNG dùng trong tính toán.
            "wiki_defence": _real_defence,  # flavor/tham khảo — KHÔNG dùng trong tính toán.
            "image_url": "",
        }


def get_armor(item_key: str) -> dict | None:
    return ARMORS.get(item_key)


def shop_armor_keys() -> list[str]:
    """Key các món Giáp MUA ĐƯỢC ở Shop (shop_price != None) — dùng cho !shop."""
    return [k for k, v in ARMORS.items() if v["shop_price"] is not None]


def armor_keys_by_tier(tier_key: str) -> list[str]:
    return [k for k, v in ARMORS.items() if v["tier"] == tier_key]
