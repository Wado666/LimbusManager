"""data/weapons.py

Database "Vũ Khí" — BẢN v2: mỗi trường phái (WEAPON_CLASSES) x Cấp Bậc (WEAPON_TIERS)
giờ có NHIỀU vật phẩm tên riêng (mặc định tối thiểu TARGET_ITEMS_PER_TIER=10 món/Cấp
Bậc, "sát số lượng game gốc" theo yêu cầu) THAY VÌ đúng 1 món/Cấp Bậc như bản v1.

===================================================================
NGUỒN TÊN — 2 NHÓM RÕ RÀNG (giữ đúng tinh thần VERIFIED/GIẢ ĐỊNH của
data/identity_tiers.py, KHÔNG bịa số liệu giả làm như thật):
===================================================================
1. ✅ 6 trường phái GỐC (longsword/greatsword/katana/rapier/spear/scythe) — TÊN THẬT
   tra được từ swordburst2.fandom.com (Category:Common — liệt "Rusty Longsword",
   "Rusty Greatsword", "Rusty Katana", "Rusty Rapier", "Rusty Spear", "Photon Spear")
   và en.namu.wiki/w/Swordburst_2/아이템 (trang con /Uncommon, /Rare, /Legendary —
   liệt kê ĐẦY ĐỦ tên + level + base attack power thật của game gốc) — xem
   REAL_WIKI_NAMES bên dưới, mỗi list đã SẮP ĐÚNG thứ tự level tăng dần thật của wiki.
   fandom.com CHẶN fetch trực tiếp (lỗi 402) nên không lấy được ảnh/toàn bộ 1,576 item,
   nhưng namu.wiki (mirror tiếng Anh, KHÔNG bị chặn) có bảng liệt kê riêng theo rarity
   ĐỦ để trích tên+level+base attack power thật cho phần lớn Rare/Legendary + 1 phần
   Uncommon (CHỈ Longsword có danh sách Uncommon đầy đủ — Greatsword/Katana/Rapier/
   Spear/Scythe trang Uncommon còn "bỏ trống", CHƯA có ai viết).
   ⚠️ Scythe THỰC TẾ trong game gốc gần như CHỈ tồn tại ở rarity Legendary (wiki:
   "every scythe is both above level 100 and at least legendary") — Common/Uncommon/
   Rare của Scythe KHÔNG có thật, phần đó dùng tên tự đặt (nhóm 2) để Scythe vẫn đủ 4
   Cấp Bậc chơi được trong bot, đánh dấu rõ trong ENGLISH_GENERATED_ADJ.
   Số liệu "base attack power"/level thật của wiki KHÔNG được import trực tiếp (thang
   điểm quá khác — game gốc tính theo hệ Level/Upgrade Crystal riêng, còn bot cộng
   dồn thẳng vào sát thương nội bộ đã có) — CHỈ dùng THỨ TỰ tương đối (item level thấp
   -> cao trong CÙNG 1 rarity) để rải biến thiên dmg NHẸ trong đúng dải của Cấp Bậc đó
   (xem ITEM_VARIANCE_SPREAD), giữ nguyên thang điểm cân bằng nội bộ đã có của bot.

2. ⚠️ GIẢ ĐỊNH/TỰ ĐẶT — phần CÒN THIẾU của 6 trường phái gốc (Common/Uncommon phần
   lớn, vài Rare/Legendary) + TOÀN BỘ 12 trường phái MỚI (KHÔNG tồn tại trong
   SwordBurst 2) — tự sinh bằng cách ghép [tính từ] + [danh từ trường phái] từ 2 kho từ
   cố định (ENGLISH_GENERATED_ADJ cho 6 lớp gốc — giữ phong cách tên Anh ngữ nhất quán
   với tên thật cùng lớp; VIETNAMESE_GENERATED_ADJ cho 12 lớp mới — giữ phong cách Việt
   hoá đã dùng từ bản v1), KHÔNG đoán bừa thành tên thật.

===================================================================
🔑 TƯƠNG THÍCH NGƯỢC KEY — QUAN TRỌNG:
===================================================================
Món ĐẦU TIÊN của mỗi (class, tier) VẪN giữ ĐÚNG key cũ "<class>_<tier>" (VD
"longsword_khoi_sinh") — người chơi đã sở hữu/trang bị từ TRƯỚC bản v2 này KHÔNG mất
gì cả, key cũ tra ra đúng 1 món thật (giờ có thể đổi TÊN hiển thị, VD từ "Trường Kiếm
Sắt" sang "Rusty Longsword", nhưng vẫn CÙNG 1 item, cùng dmg gần tương đương). Món THỨ
2 trở đi dùng key "<class>_<tier>_<02..N>" — HOÀN TOÀN MỚI, không đụng dữ liệu cũ.

===================================================================
CÔNG THỨC DAMAGE (mở rộng — xem core/equipment.py::compute_weapon_attack_bonus()):
===================================================================
    dmg_base_của_Cấp_Bậc = WEAPON_TIERS[tier]["base_damage"] * CLASS_DAMAGE_MULT[class]
    hệ_số_biến_thiên     = 1 + (thứ_tự_trong_tier / (N-1) - 0.5) * ITEM_VARIANCE_SPREAD
    dmg_của_1_item        = round(dmg_base_của_Cấp_Bậc * hệ_số_biến_thiên)

    -> món "yếu nhất" trong 1 Cấp Bậc thấp hơn ~15%, món "mạnh nhất" cao hơn ~15% so
    với dmg trung bình của đúng Cấp Bậc đó, theo ĐÚNG thứ tự "món wiki thật xếp
    trước = yếu hơn" khi có data thật (Longsword/Greatsword/Katana/Rapier), còn lại
    (Spear/Scythe + 12 lớp mới) xếp theo thứ tự sinh trong kho từ, không có ý nghĩa gì.

⚠️ BẢN CẬP NHẬT NÀY — `base_damage` của 4 Cấp Bậc (WEAPON_TIERS bên dưới) đổi từ thang
nội bộ ước lượng cũ (5/14/32/60, ~2-90 dmg sau nhân CLASS_DAMAGE_MULT) SANG ĐÚNG SỐ
LIỆU THẬT của SwordBurst 2 (theo yêu cầu người dùng: "dùng thẳng số thật trên wiki, dmg
có thể vài trăm/vài nghìn") — neo theo https://swordburst2.fandom.com/wiki/Rusty_Longsword
(✅ VERIFIED: "Rusty Longsword is a Common level 10 longsword... deals 21 damage", đúng
1 trong các món GỐC đang giữ key "longsword_khoi_sinh" ở bot này) làm mốc Cấp Bậc
Khởi Đầu (~21 dmg), rồi NHÂN LÊN theo đúng thứ tự tăng mạnh giữa các rarity mà wiki mô
tả (Uncommon/Rare/Legendary các item thật trong game gốc thường nhảy vọt cả chục tới
cả trăm lần so với Common, KHÔNG chỉ +40%/+60%/+100% như % nâng cấp +0->+10/+15/+20
CÙNG 1 item — xem https://swordburst2.fandom.com/wiki/Upgrading — 3 con số % đó là
mức TĂNG DẦN khi NÂNG CẤP 1 món ĐÃ có, không phải khoảng cách GIỮA CÁC RARITY, 2 khái
niệm khác nhau). Do wiki KHÔNG có 1 bảng "dmg trung bình/rarity" chính thức duy nhất
(mỗi item 1 con số riêng, có món Rare/Legendary lên tới hàng nghìn — VD trang
https://swordburst2.fandom.com/wiki/Rusty_Spear ghi nhận 1 phiên bản Rare từng có
"2,050 damage clean, 3,280 when maxed"), 4 mốc bên dưới là ƯỚC LƯỢNG THEO ĐÚNG BẬC
ĐỘ LỚN thật (order of magnitude) của wiki cho từng rarity, KHÔNG PHẢI trung bình cộng
chính xác — cùng tinh thần GIẢ ĐỊNH CÓ CĂN CỨ như data/identity_tiers.py.

⚠️ HỆ QUẢ CÂN BẰNG (đã đổi theo đúng ý người dùng, KHÔNG tự ý cân lại): số này lớn hơn
HẲN mọi thang HP nội bộ hiện có của bot (Ma Nộm 100 HP cố định — core/duel_dummy.py,
Sinh Mệnh Tuần Hardcore HP vài trăm ở Level cao — core/economy.py, HP quái/Boss Tháp
Zenith/Đợt Tràn — core/babel_tower.py, core/lcorp.py) — 1 phát trang bị vũ khí Huyền
Thoại/Tinh Anh có thể gây damage vượt xa/1-chạm cả những mục tiêu vốn cần nhiều lượt
đánh, vì dmg vũ khí giờ CỘNG THẲNG (flat) chứ không còn nhân %. Đây là hệ quả TRỰC TIẾP
của việc chuyển từ thang nội bộ sang thang wiki thật theo đúng yêu cầu — muốn cân lại
tương quan Vũ Khí vs HP thì sửa NGAY 4 con số base_damage bên dưới (hoặc CLASS_DAMAGE_MULT),
KHÔNG cần đụng gì ở core/equipment.py.

⚠️ `drop_weight` mỗi item = `drop_weight` GỐC của Cấp Bậc ĐÃ CHIA ĐỀU cho số món trong
đúng (class, tier) đó — giữ nguyên TỔNG tỉ lệ rơi của cả Cấp Bậc y hệt bản v1 (72 item),
KHÔNG để việc thêm nhiều tên món làm lệch cán cân roll_equipment_drop() (core/
equipment.py) nghiêng hẳn về Vũ Khí so với Giáp/Phụ Kiện/Khiên.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/guild_supplies.py, data/monster_materials.py.
"""

# ===================================================================
# 🏫 18 TRƯỜNG PHÁI (WEAPON_CLASSES) — KHÔNG đổi so với v1.
# ===================================================================
WEAPON_CLASSES: dict[str, dict] = {
    "longsword": {
        "display_name": "🗡️ Trường Kiếm (Longsword)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": True,
    },
    "greatsword": {
        "display_name": "⚔️ Đại Kiếm (Greatsword)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": False,
    },
    "katana": {
        "display_name": "🎌 Katana",
        "school": "melee", "range": "gan", "magic": False, "one_handed": True,
    },
    "rapier": {
        "display_name": "🤺 Kiếm Mảnh (Rapier)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": True,
    },
    "spear": {
        "display_name": "🔱 Thương (Spear)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": False,
    },
    "scythe": {
        "display_name": "⚰️ Lưỡi Hái (Scythe)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": False,
    },
    "hammer": {
        "display_name": "🔨 Búa Chiến (Hammer)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": False,
    },
    "axe": {
        "display_name": "🪓 Rìu Chiến (Axe)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": True,
    },
    "dagger": {
        "display_name": "🔪 Đoản Kiếm (Dagger)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": True,
    },
    "fan": {
        "display_name": "🪭 Quạt Chiến (Fan)",
        "school": "hybrid", "range": "ca_hai", "magic": False, "one_handed": True,
    },
    "disc": {
        "display_name": "💿 Phi Luân (Disc)",
        "school": "ranged", "range": "xa", "magic": False, "one_handed": True,
    },
    "pillar": {
        "display_name": "🗿 Thiết Trụ (Pillar)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": False,
    },
    "fist": {
        "display_name": "👊 Quyền Trảo (Fist)",
        "school": "melee", "range": "gan", "magic": False, "one_handed": True,
    },
    "bow": {
        "display_name": "🏹 Cung (Bow)",
        "school": "ranged", "range": "xa", "magic": False, "one_handed": False,
    },
    "crossbow": {
        "display_name": "🎯 Nỏ (Crossbow)",
        "school": "ranged", "range": "xa", "magic": False, "one_handed": False,
    },
    "staff": {
        "display_name": "🪄 Trượng Phép (Staff)",
        "school": "magic", "range": "xa", "magic": True, "one_handed": False,
    },
    "wand": {
        "display_name": "✨ Đũa Phép (Wand)",
        "school": "magic", "range": "xa", "magic": True, "one_handed": True,
    },
    "grimoire": {
        "display_name": "📖 Sách Phép (Grimoire)",
        "school": "magic", "range": "xa", "magic": True, "one_handed": True,
    },
}

WEAPON_CLASS_KEYS: list[str] = list(WEAPON_CLASSES.keys())

# 6 lớp có tên THẬT/phong cách Anh ngữ từ wiki gốc — 12 lớp còn lại dùng phong cách
# Việt hoá (xem docstring đầu file).
ENGLISH_STYLE_CLASSES: frozenset[str] = frozenset({
    "longsword", "greatsword", "katana", "rapier", "spear", "scythe",
})


def _emoji(class_key: str) -> str:
    return WEAPON_CLASSES[class_key]["display_name"].split(" ", 1)[0]


def _vi_noun(class_key: str) -> str:
    """Danh từ Việt của trường phái, ĐÃ bỏ emoji + phần (English) trong ngoặc —
    VD "🗡️ Trường Kiếm (Longsword)" -> "Trường Kiếm"."""
    rest = WEAPON_CLASSES[class_key]["display_name"].split(" ", 1)[1]
    return rest.split(" (")[0]


def _en_noun(class_key: str) -> str:
    """Danh từ Anh ngữ (phần trong ngoặc của display_name) — VD "Longsword". Với
    "katana" (không có ngoặc, tên đã là Anh ngữ luôn) -> trả về chính _vi_noun()."""
    dn = WEAPON_CLASSES[class_key]["display_name"]
    if "(" in dn and ")" in dn:
        return dn[dn.index("(") + 1: dn.index(")")]
    return _vi_noun(class_key)


# ===================================================================
# 🖼️ ẢNH VŨ KHÍ — CHỈ CÒN 1 TẦNG (theo TRƯỜNG PHÁI) từ bản v2. Với hàng trăm item
# riêng lẻ giờ có trong WEAPONS, bắt điền ảnh riêng cho TỪNG item (như tầng 2 cũ,
# WEAPON_ITEM_IMAGES) không còn khả thi — 18 key này là ảnh DUY NHẤT/DỰ PHÒNG cho MỌI
# item của đúng trường phái đó, bất kể Cấp Bậc/tên món. Muốn ảnh riêng cho 1 item CỤ
# THỂ (hiếm khi cần) -> thêm thủ công vào WEAPON_ITEM_IMAGE_OVERRIDES bên dưới, key =
# ĐÚNG item_key thật trong WEAPONS (VD "longsword_tinh_anh_03").
# ===================================================================
WEAPON_CLASS_IMAGES: dict[str, str] = {
    "longsword": "https://static.wikia.nocookie.net/swordburst2/images/2/22/Steel_Longsword.png/revision/latest?cb=20170523023051",
    "greatsword": "https://static.wikia.nocookie.net/swordburst2/images/d/d6/Steel_Greatsword.png/revision/latest?cb=20170722155318",
    "katana": "https://static.wikia.nocookie.net/swordburst2/images/f/fc/Steel_Katana.png/revision/latest?cb=20170413205850",
    "rapier": "https://static.wikia.nocookie.net/swordburst2/images/f/f7/Steel_Rapier.png/revision/latest?cb=20170414002250",
    "spear": "https://static.wikia.nocookie.net/swordburst2/images/6/6b/Photon_Spear_Icon.png/revision/latest?cb=20230730183449",
    "scythe": "https://static.wikia.nocookie.net/swordburst2/images/c/cf/Cataclysm.png/revision/latest?cb=20180425123751",
    "hammer": "",
    "axe": "",
    "dagger": "",
    "fan": "",
    "disc": "",
    "pillar": "",
    "fist": "",
    "bow": "",
    "crossbow": "",
    "staff": "",
    "wand": "",
    "grimoire": "",
}

# Override ẢNH RIÊNG cho item_key cụ thể — ĐÈ LÊN WEAPON_CLASS_IMAGES nếu có giá trị
# khác rỗng ("" bị coi là "chưa điền", tự rơi về ảnh trường phái, xem WEAPONS[...]
# ["image_url"] bên dưới: `WEAPON_ITEM_IMAGE_OVERRIDES.get(_item_key) or
# get_weapon_class_image(_cls_key)`).
#
# 🖼️ KHUNG SẴN 88 SLOT — đúng TOÀN BỘ item is_wiki_verified=True (6 trường phái gốc,
# tên thật lấy từ swordburst2.fandom.com) — Fandom chặn fetch tự động (lỗi 402) nên
# KHÔNG lấy được link ảnh bằng code, phải dán TAY: vào đúng trang
# https://swordburst2.fandom.com/wiki/<Tên_Món> (dấu cách -> gạch dưới, VD
# "Blade of Grass" -> .../wiki/Blade_of_Grass), bấm phải ảnh icon trong infobox ->
# "Copy image link" -> dán đè vào đúng chuỗi "" bên dưới (comment sau mỗi dòng ghi
# ĐÚNG tên thật + Cấp Bậc để dễ đối chiếu, KHÔNG cần sửa comment).
#
# Item CHƯA dán (còn "") vẫn hoạt động bình thường — tự dùng ảnh trường phái chung
# (WEAPON_CLASS_IMAGES) làm dự phòng, KHÔNG lỗi/KHÔNG thiếu ảnh. Dùng
# wiki_verified_pending_image_keys() bên dưới để xem còn thiếu bao nhiêu/những key nào.
# 🖼️ KHUNG SẴN 86 SLOT — đúng TOÀN BỘ item is_wiki_verified=True (6 trường phái gốc,
# tên thật lấy từ swordburst2.fandom.com) — Fandom chặn fetch tự động (lỗi 402) nên
# KHÔNG lấy được link ảnh bằng code, phải dán TAY: vào đúng trang
# https://swordburst2.fandom.com/wiki/<Tên_Món> (dấu cách -> gạch dưới, VD
# "Blade of Grass" -> .../wiki/Blade_of_Grass), bấm phải ảnh icon trong infobox ->
# "Copy image link" -> dán đè vào đúng chuỗi "" bên dưới (comment sau mỗi dòng ghi
# ĐÚNG tên thật + Cấp Bậc để dễ đối chiếu, KHÔNG cần sửa comment).
#
# Item CHƯA dán (còn "") vẫn hoạt động bình thường — tự dùng ảnh trường phái chung
# (WEAPON_CLASS_IMAGES) làm dự phòng, KHÔNG lỗi/KHÔNG thiếu ảnh. Dùng
# wiki_verified_pending_image_keys() bên dưới để xem còn thiếu bao nhiêu/những key nào.
WEAPON_ITEM_IMAGE_OVERRIDES: dict[str, str] = {
    # --- Longsword ---
    "longsword_khoi_sinh": "https://static.wikia.nocookie.net/swordburst2/images/7/79/Rusty_Longsword.png/revision/latest?cb=20220814223241",  # Rusty Longsword (Khởi Sinh)
    "longsword_khoi_sinh_02": "https://static.wikia.nocookie.net/swordburst2/images/4/4a/Steel_Longsword_fanart.png/revision/latest/scale-to-width-down/1000?cb=20230720081448",  # Steel Longsword (Khởi Sinh)
    "longsword_khoi_sinh_03": "https://static.wikia.nocookie.net/swordburst2/images/6/64/Ruined_Longsword.png/revision/latest?cb=20220913195739",  # Ruined Longsword (Khởi Sinh)
    "longsword_tinh_luyen": "https://static.wikia.nocookie.net/swordburst2/images/3/34/BladeOfGrassSOAB.jpg/revision/latest?cb=20170403215942",  # Blade of Grass (Tinh Luyện)
    "longsword_tinh_luyen_02": "https://static.wikia.nocookie.net/swordburst2/images/a/a6/Skyduster.png/revision/latest?cb=20170808052405",  # Skyprince (Tinh Luyện)
    "longsword_tinh_luyen_03": "https://static.wikia.nocookie.net/swordburst2/images/1/14/Vindicator_in-game.png/revision/latest?cb=20220106205245",  # Vindicator (Tinh Luyện)
    "longsword_tinh_luyen_04": "https://static.wikia.nocookie.net/swordburst2/images/2/2f/SBO_Stardust.jpg/revision/latest?cb=20170808075531",  # Star Duster (Tinh Luyện)
    "longsword_tinh_luyen_05": "https://static.wikia.nocookie.net/swordburst2/images/7/78/AndurilHold.png/revision/latest/scale-to-width-down/535?cb=20220106231804",  # Anduril (Tinh Luyện)
    "longsword_tinh_luyen_06": "https://static.wikia.nocookie.net/swordburst2/images/d/d0/Ss%2B%282017-11-04%2Bat%2B08.12.22%29.jpg/revision/latest?cb=20171104121246",  # Elfie Blade (Tinh Luyện)
    "longsword_tinh_luyen_07": "https://static.wikia.nocookie.net/swordburst2/images/a/a8/GoldenBlade.png/revision/latest?cb=20171117101828",  # Golden Blade (Tinh Luyện)
    "longsword_tinh_luyen_08": "https://static.wikia.nocookie.net/swordburst2/images/c/c2/Screen_Shot_2017-12-10_at_4.40.40_PM.png/revision/latest/scale-to-width-down/536?cb=20171212233844",  # GloomShroom Blade (Tinh Luyện)
    "longsword_tinh_luyen_09": "https://static.wikia.nocookie.net/swordburst2/images/6/6d/Dawnbreakeringame.png/revision/latest?cb=20171212234233",  # Dawnbreaker (Tinh Luyện)
    "longsword_tinh_luyen_10": "https://static.wikia.nocookie.net/swordburst2/images/0/0f/Endark.png/revision/latest?cb=20180816161629",  # Endarkener (Tinh Luyện)
    "longsword_tinh_luyen_11": "https://static.wikia.nocookie.net/swordburst2/images/1/1c/Final_wish.png/revision/latest?cb=20180816155818",  # Final Wish (Tinh Luyện)
    "longsword_tinh_luyen_12": "https://static.wikia.nocookie.net/swordburst2/images/6/68/Gladius-IG.png/revision/latest?cb=20180816151356",  # Gladius (Tinh Luyện)
    "longsword_tinh_luyen_13": "https://static.wikia.nocookie.net/swordburst2/images/b/b2/Mercurius_In-game.png/revision/latest?cb=20181227163425",  # Mercurius (Tinh Luyện)
    "longsword_tinh_luyen_14": "https://static.wikia.nocookie.net/swordburst2/images/3/36/Energy_Blade_%28Purple%29.png/revision/latest?cb=20200711021420",  # Energy Blade (Purple) (Tinh Luyện)
    "longsword_tinh_anh": "https://static.wikia.nocookie.net/swordburst2/images/2/23/Frost_bite.png/revision/latest?cb=20170808005159",  # Frost Bite (Tinh Anh)
    "longsword_tinh_anh_02": "https://static.wikia.nocookie.net/swordburst2/images/a/a7/Eterna_Ingame.png/revision/latest?cb=20220106231858",  # Eterna (Tinh Anh)
    "longsword_tinh_anh_03": "https://static.wikia.nocookie.net/swordburst2/images/2/27/SandstormIG.png/revision/latest?cb=20180816161059",  # Sandstorm (Tinh Anh)
    "longsword_tinh_anh_04": "https://static.wikia.nocookie.net/swordburst2/images/0/02/Screen_Shot_2017-12-10_at_8.18.57_PM.png/revision/latest?cb=20210312140151",  # Azurite Longsword (Tinh Anh)
    "longsword_tinh_anh_05": "https://static.wikia.nocookie.net/swordburst2/images/9/98/Breeze.png/revision/latest?cb=20190110154202",  # Breeze (Tinh Anh)
    "longsword_tinh_anh_06": "https://static.wikia.nocookie.net/swordburst2/images/4/42/SBO_Council.JPG/revision/latest?cb=20191214220851",  # Council (Tinh Anh)
    "longsword_tinh_anh_07": "https://static.wikia.nocookie.net/swordburst2/images/e/ed/Divine_InfernoIG.png/revision/latest?cb=20190129000356",  # Divine Inferno (Tinh Anh)
    "longsword_tinh_anh_08": "https://static.wikia.nocookie.net/swordburst2/images/2/2d/ChaosEdgeInGame.png/revision/latest/scale-to-width-down/1000?cb=20180424235758",  # Chaos Blade (Tinh Anh)
    "longsword_tinh_anh_09": "https://static.wikia.nocookie.net/swordburst2/images/e/e9/In-gameSolaris.png/revision/latest?cb=20190112040007",  # Solaris (Tinh Anh)
    "longsword_tinh_anh_10": "https://static.wikia.nocookie.net/swordburst2/images/8/8b/In-gameMysticGemblade.png/revision/latest?cb=20190112035846",  # Mystic Gemblade (Tinh Anh)
    "longsword_tinh_anh_11": "https://static.wikia.nocookie.net/swordburst2/images/5/58/Screenshot_133.png/revision/latest?cb=20200705104738",  # King's Legacy (Tinh Anh)
    "longsword_huyen_thoai": "https://static.wikia.nocookie.net/swordburst2/images/b/b3/SandAerosolingame.png/revision/latest?cb=20171212233758",  # Sand Aerosal (Huyền Thoại)
    "longsword_huyen_thoai_02": "https://static.wikia.nocookie.net/swordburst2/images/0/00/Susp-.png/revision/latest?cb=20201129005736",  # Suspension (Huyền Thoại)
    "longsword_huyen_thoai_03": "https://static.wikia.nocookie.net/swordburst2/images/e/e6/Life.png/revision/latest?cb=20180816154020",  # Life's Limit (Huyền Thoại)
    "longsword_huyen_thoai_04": "https://static.wikia.nocookie.net/swordburst2/images/4/4e/Retribution_In-game.png/revision/latest/scale-to-width-down/1000?cb=20210312144134",  # Retribution (Huyền Thoại)
    "longsword_huyen_thoai_05": "https://static.wikia.nocookie.net/swordburst2/images/3/38/Oathkeeper_in-game_%28v160%29.png/revision/latest?cb=20220131171035",  # Oathkeeper (Huyền Thoại)
    # --- Greatsword ---
    "greatsword_khoi_sinh": "https://static.wikia.nocookie.net/swordburst2/images/b/b0/Rusty_Greatsword.png/revision/latest?cb=20220814223240",  # Rusty Greatsword (Khởi Sinh)
    "greatsword_khoi_sinh_02": "https://static.wikia.nocookie.net/swordburst2/images/d/d6/Steel_Greatsword.png/revision/latest?cb=20170722155318",  # Steel Greatsword (Khởi Sinh)
    "greatsword_khoi_sinh_03": "https://static.wikia.nocookie.net/swordburst2/images/3/3d/Ruined_Greatsword.png/revision/latest?cb=20220913195854",  # Ruined Greatsword (Khởi Sinh)
    "greatsword_tinh_anh": "https://static.wikia.nocookie.net/swordburst2/images/a/a0/Emerald_Strike-0.PNG/revision/latest?cb=20220106232143",  # Emerald Strike (Tinh Anh)
    "greatsword_tinh_anh_02": "https://static.wikia.nocookie.net/swordburst2/images/5/52/Sunray_BusterSBO.png/revision/latest?cb=20191220034644",  # Sunray Buster (Tinh Anh)
    "greatsword_tinh_anh_03": "https://static.wikia.nocookie.net/swordburst2/images/7/77/Trinity-IG.png/revision/latest?cb=20180816150151",  # Trinity (Tinh Anh)
    "greatsword_tinh_anh_04": "https://static.wikia.nocookie.net/swordburst2/images/7/7c/Oculus.PNG/revision/latest/scale-to-width-down/1000?cb=20210312141620",  # Oculus (Tinh Anh)
    "greatsword_tinh_anh_05": "https://static.wikia.nocookie.net/swordburst2/images/0/0b/Rigor.png/revision/latest?cb=20180816154112",  # Rigormortis (Tinh Anh)
    "greatsword_tinh_anh_06": "https://static.wikia.nocookie.net/swordburst2/images/3/31/In-gameVorpalBlade.png/revision/latest?cb=20190112040159",  # Vorpal Blade (Tinh Anh)
    "greatsword_tinh_anh_07": "https://static.wikia.nocookie.net/swordburst2/images/f/f9/DarkStarInGame.PNG/revision/latest?cb=20220903102837",  # Dark Star (Tinh Anh)
    "greatsword_tinh_anh_08": "https://static.wikia.nocookie.net/swordburst2/images/e/ef/GodModuleInGame.PNG/revision/latest?cb=20220903123836",  # God Module (Tinh Anh)
    "greatsword_huyen_thoai": "https://static.wikia.nocookie.net/swordburst2/images/4/40/Durendal-IG.png/revision/latest?cb=20180816160337",  # Durendal (Huyền Thoại)
    "greatsword_huyen_thoai_02": "https://static.wikia.nocookie.net/swordburst2/images/c/c4/HellreaverNewerIGuess.png/revision/latest?cb=20220212092038",  # Hellreaver (Huyền Thoại)
    "greatsword_huyen_thoai_03": "https://static.wikia.nocookie.net/swordburst2/images/0/07/INGAME_FAITH.png/revision/latest?cb=20181228215747",  # Faithkeeper (Huyền Thoại)
    "greatsword_huyen_thoai_04": "https://static.wikia.nocookie.net/swordburst2/images/7/74/Ragnarok_In-game.png/revision/latest?cb=20220218234617",  # Ragnarok (Huyền Thoại)
    # --- Katana ---
    "katana_khoi_sinh": "https://static.wikia.nocookie.net/swordburst2/images/b/b5/Rusty_Katana.png/revision/latest?cb=20220814223241",  # Rusty Katana (Khởi Sinh)
    "katana_khoi_sinh_02": "https://static.wikia.nocookie.net/swordburst2/images/f/fc/Steel_Katana.png/revision/latest?cb=20170413205850",  # Steel Katana (Khởi Sinh)
    "katana_khoi_sinh_03": "https://static.wikia.nocookie.net/swordburst2/images/f/f7/Ruined_Katana.png/revision/latest?cb=20220913195939",  # Ruined Katana (Khởi Sinh)
    "katana_tinh_anh": "https://static.wikia.nocookie.net/swordburst2/images/6/60/Fiery.png/revision/latest?cb=20210128151827",  # Fiery Sabre (Tinh Anh)
    "katana_tinh_anh_02": "https://static.wikia.nocookie.net/swordburst2/images/4/43/Scarlet-IG.png/revision/latest?cb=20180816150900",  # Scarlet Katana (Tinh Anh)
    "katana_tinh_anh_03": "https://static.wikia.nocookie.net/swordburst2/images/3/3b/Shadow%27s_EdgeIG.png/revision/latest?cb=20201129010041",  # Shadow's Edge (Tinh Anh)
    "katana_tinh_anh_04": "https://static.wikia.nocookie.net/swordburst2/images/5/50/Middle.png/revision/latest?cb=20180816145815",  # Shadowfang (Tinh Anh)
    "katana_tinh_anh_05": "https://static.wikia.nocookie.net/swordburst2/images/f/f2/ReikoroInGame.png/revision/latest?cb=20180424235758",  # Reikoro (Tinh Anh)
    "katana_tinh_anh_06": "https://static.wikia.nocookie.net/swordburst2/images/6/66/In-gameInsomnia.png/revision/latest?cb=20190112035103",  # Insomnia (Tinh Anh)
    "katana_tinh_anh_07": "https://static.wikia.nocookie.net/swordburst2/images/9/93/In-gameCursed_Cleaver.png/revision/latest?cb=20190112034823",  # Cursed Cleaver (Tinh Anh)
    "katana_tinh_anh_08": "https://static.wikia.nocookie.net/swordburst2/images/0/08/Lichblade160.png/revision/latest?cb=20220914071219",  # Lich Blade (Tinh Anh)
    "katana_huyen_thoai": "https://static.wikia.nocookie.net/swordburst2/images/a/af/Valikazeingame.png/revision/latest?cb=20221114172926",  # Valikaze (Huyền Thoại)
    "katana_huyen_thoai_02": "https://static.wikia.nocookie.net/swordburst2/images/1/14/OrenmirinG.PNG/revision/latest?cb=20180914074447",  # Orenmir (Huyền Thoại)
    "katana_huyen_thoai_03": "https://static.wikia.nocookie.net/swordburst2/images/5/57/Oblivion1.png/revision/latest?cb=20221103143212",  # Oblivion (Huyền Thoại)
    "katana_huyen_thoai_04": "https://static.wikia.nocookie.net/swordburst2/images/f/f2/Soulrender_in-game_%28v160%29.png/revision/latest?cb=20220224151403",  # Soulrender (Huyền Thoại)
    "katana_huyen_thoai_05": "https://static.wikia.nocookie.net/swordburst2/images/f/f6/Kusanagiscreenshot.png/revision/latest?cb=20190718061024",  # Kusanagi (Huyền Thoại)
    "katana_huyen_thoai_06": "https://static.wikia.nocookie.net/swordburst2/images/f/fb/Worldslayer1.png/revision/latest?cb=20221103143533",  # Worldslayer (Huyền Thoại)
    # --- Rapier ---
    "rapier_khoi_sinh": "https://static.wikia.nocookie.net/swordburst2/images/d/d8/Rusty_Rapier.png/revision/latest?cb=20190715205941",  # Rusty Rapier (Khởi Sinh)
    "rapier_khoi_sinh_02": "https://static.wikia.nocookie.net/swordburst2/images/f/f7/Steel_Rapier.png/revision/latest?cb=20170414002250",  # Steel Rapier (Khởi Sinh)
    "rapier_khoi_sinh_03": "https://static.wikia.nocookie.net/swordburst2/images/b/b8/Ruined_Rapier.png/revision/latest?cb=20220913200057",  # Ruined Rapier (Khởi Sinh)
    "rapier_tinh_anh": "https://static.wikia.nocookie.net/swordburst2/images/0/0d/Lazarus-IG.png/revision/latest?cb=20220106225933",  # Lazarus (Tinh Anh)
    "rapier_tinh_anh_02": "https://static.wikia.nocookie.net/swordburst2/images/6/65/Salvaje-IG.png/revision/latest/scale-to-width-down/536?cb=20220106233128",  # Salvaje (Tinh Anh)
    "rapier_tinh_anh_03": "https://static.wikia.nocookie.net/swordburst2/images/8/87/VenomEtcheringame.png/revision/latest?cb=20171211150535",  # Venom Etcher (Tinh Anh)
    "rapier_tinh_anh_04": "https://static.wikia.nocookie.net/swordburst2/images/d/d0/Radiance-IG.png/revision/latest?cb=20180816145543",  # Radiance (Tinh Anh)
    "rapier_tinh_anh_05": "https://static.wikia.nocookie.net/swordburst2/images/8/8c/Conqueror-IG.png/revision/latest?cb=20180816162034",  # Conqueror (Tinh Anh)
    "rapier_tinh_anh_06": "https://static.wikia.nocookie.net/swordburst2/images/7/7e/Shatterthorn-IG.png/revision/latest?cb=20180726135600",  # Shatterthorn (Tinh Anh)
    "rapier_tinh_anh_07": "https://static.wikia.nocookie.net/swordburst2/images/7/73/Ravenmourne-IG.png/revision/latest?cb=20180816145322",  # Ravenmourne (Tinh Anh)
    "rapier_tinh_anh_08": "https://static.wikia.nocookie.net/swordburst2/images/e/e0/In-gameLightbringer.png/revision/latest?cb=20190112035334",  # Lightbringer (Tinh Anh)
    "rapier_tinh_anh_09": "https://static.wikia.nocookie.net/swordburst2/images/b/b8/AngelTearInGame.PNG/revision/latest?cb=20220903103334",  # Angel's Tears (Tinh Anh)
    "rapier_tinh_anh_10": "https://static.wikia.nocookie.net/swordburst2/images/9/91/Screenshot_132.png/revision/latest/scale-to-width-down/536?cb=20200705104504",  # Portalripper (Tinh Anh)
    "rapier_huyen_thoai": "https://static.wikia.nocookie.net/swordburst2/images/6/67/Requiem-IG.png/revision/latest?cb=20180715152313",  # Requiem (Huyền Thoại)
    "rapier_huyen_thoai_02": "https://static.wikia.nocookie.net/swordburst2/images/c/c8/INGAME_DESTINY.png/revision/latest?cb=20181228103804",  # Destiny's Song (Huyền Thoại)
    "rapier_huyen_thoai_03": "https://static.wikia.nocookie.net/swordburst2/images/5/51/EndlessLight.png/revision/latest?cb=20220219154817",  # Endless Light (Huyền Thoại)
    # --- Spear ---
    "spear_khoi_sinh": "https://static.wikia.nocookie.net/swordburst2/images/b/bb/Rusty_Spear.png/revision/latest?cb=20230827173855",  # Rusty Spear (Khởi Sinh)
    "spear_khoi_sinh_02": "https://static.wikia.nocookie.net/swordburst2/images/c/c5/Phantom_spear_new.jpeg/revision/latest?cb=20240420161535",  # Photon Spear (Khởi Sinh)
    "spear_tinh_anh": "https://static.wikia.nocookie.net/swordburst2/images/d/d7/FestivePikeIngame.png/revision/latest/scale-to-width-down/1000?cb=20260128105421",  # Festive Pike (Tinh Anh)
    # --- Scythe ---
    "scythe_huyen_thoai": "https://static.wikia.nocookie.net/swordburst2/images/f/fc/Cata.png/revision/latest?cb=20260123042613",  # Cataclysm (Huyền Thoại)
    "scythe_huyen_thoai_02": "https://static.wikia.nocookie.net/swordburst2/images/9/92/Miseryendyesscythe.png/revision/latest?cb=20251227083240",  # Misery's End (Huyền Thoại)
    # --- Hammer (CHỈ 2 món tên THẬT — "hammer_huyen_thoai" = "Sấm Rền Đại Địa" là tên
    # Việt hoá cũ, KHÔNG có trang wiki nên KHÔNG có slot ở đây, xem NON_WIKI_LEADING_NAMES) ---
    "hammer_huyen_thoai_02": "",  # Flame Hammer (Huyền Thoại)
    "hammer_huyen_thoai_03": "",  # Lightning Hammer (Huyền Thoại)

    # ===============================================================
    # 🆕 637 SLOT MỚI — TOÀN BỘ item CÒN LẠI trong WEAPONS (6 lớp gốc chưa dán hết
    # + 12 lớp hoàn toàn mới) CHƯA có ảnh riêng — thêm để bạn tự dán tay, KHÔNG cần
    # sửa gì ở WEAPONS/vòng lặp build phía dưới, code đã tự đọc dict này.
    #
    # Cách dán: tìm ảnh vũ khí (icon game khác, stock art, ảnh tự vẽ...) rồi thay
    # chuỗi "" bằng URL thật — GIỮ NGUYÊN comment phía sau (tên món + Cấp Bậc) để dễ
    # đối chiếu. Chưa dán (còn "") vẫn chạy bình thường — tự dùng ảnh dự phòng của
    # LỚP (WEAPON_CLASS_IMAGES) nếu lớp đó có, hoặc không ảnh nào nếu lớp cũng trống
    # (12 lớp mới — Hammer/Axe/Dagger/Fan/Disc/Pillar/Fist/Bow/Crossbow/Staff/Wand/
    # Grimoire — hiện KHÔNG có ảnh lớp dự phòng, xem WEAPON_CLASS_IMAGES).
    #
    # Dùng pending_image_keys() ở cuối file để xem còn thiếu bao nhiêu/key nào.
    # ===============================================================
    # --- 🗡️ Trường Kiếm (Longsword) ---
    "longsword_khoi_sinh_04": "",  # 🗡️ Novice Longsword (⚪ Khởi Đầu)
    "longsword_khoi_sinh_05": "",  # 🗡️ Iron Longsword (⚪ Khởi Đầu)
    "longsword_khoi_sinh_06": "",  # 🗡️ Worn Longsword (⚪ Khởi Đầu)
    "longsword_khoi_sinh_07": "",  # 🗡️ Copper Longsword (⚪ Khởi Đầu)
    "longsword_khoi_sinh_08": "",  # 🗡️ Cracked Longsword (⚪ Khởi Đầu)
    "longsword_khoi_sinh_09": "",  # 🗡️ Bronze Longsword (⚪ Khởi Đầu)
    "longsword_khoi_sinh_10": "",  # 🗡️ Chipped Longsword (⚪ Khởi Đầu)
    "longsword_huyen_thoai_06": "",  # 🟡 Doombringer Longsword (🟡 Huyền Thoại)
    "longsword_huyen_thoai_07": "",  # 🟡 Worldsplitter Longsword (🟡 Huyền Thoại)
    "longsword_huyen_thoai_08": "",  # 🟡 Godslayer Longsword (🟡 Huyền Thoại)
    "longsword_huyen_thoai_09": "",  # 🟡 Starforged Longsword (🟡 Huyền Thoại)
    "longsword_huyen_thoai_10": "",  # 🟡 Oblivionward Longsword (🟡 Huyền Thoại)
    # --- 🗡️ Song Kiếm Kirito (SPECIAL_WEAPONS, xem cuối vòng dựng WEAPONS) — DÁN LINK ẢNH VÀO ĐÂY ---
    "longsword_huyen_thoai_elucidator": "",     # 🟡 Elucidator (Black Long Sword)
    "longsword_huyen_thoai_dark_repulser": "",  # 🟡 Dark Repulser

    # --- ⚔️ Đại Kiếm (Greatsword) ---
    "greatsword_khoi_sinh_04": "",  # ⚔️ Novice Greatsword (⚪ Khởi Đầu)
    "greatsword_khoi_sinh_05": "",  # ⚔️ Iron Greatsword (⚪ Khởi Đầu)
    "greatsword_khoi_sinh_06": "",  # ⚔️ Worn Greatsword (⚪ Khởi Đầu)
    "greatsword_khoi_sinh_07": "",  # ⚔️ Copper Greatsword (⚪ Khởi Đầu)
    "greatsword_khoi_sinh_08": "",  # ⚔️ Cracked Greatsword (⚪ Khởi Đầu)
    "greatsword_khoi_sinh_09": "",  # ⚔️ Bronze Greatsword (⚪ Khởi Đầu)
    "greatsword_khoi_sinh_10": "",  # ⚔️ Chipped Greatsword (⚪ Khởi Đầu)
    "greatsword_tinh_luyen": "",  # ⚔️ Gleaming Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_02": "",  # ⚔️ Honed Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_03": "",  # ⚔️ Polished Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_04": "",  # ⚔️ Warded Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_05": "",  # ⚔️ Runed Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_06": "",  # ⚔️ Quick Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_07": "",  # ⚔️ Sturdy Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_08": "",  # ⚔️ Keen Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_09": "",  # ⚔️ Bright Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_luyen_10": "",  # ⚔️ Balanced Greatsword (🟢 Tinh Luyện)
    "greatsword_tinh_anh_09": "",  # ⚔️ Storm Greatsword (🔵 Tinh Anh)
    "greatsword_tinh_anh_10": "",  # ⚔️ Ember Greatsword (🔵 Tinh Anh)
    "greatsword_huyen_thoai_05": "",  # 🟡 Doombringer Greatsword (🟡 Huyền Thoại)
    "greatsword_huyen_thoai_06": "",  # 🟡 Worldsplitter Greatsword (🟡 Huyền Thoại)
    "greatsword_huyen_thoai_07": "",  # 🟡 Godslayer Greatsword (🟡 Huyền Thoại)
    "greatsword_huyen_thoai_08": "",  # 🟡 Starforged Greatsword (🟡 Huyền Thoại)
    "greatsword_huyen_thoai_09": "",  # 🟡 Oblivionward Greatsword (🟡 Huyền Thoại)
    "greatsword_huyen_thoai_10": "",  # 🟡 Eternum Greatsword (🟡 Huyền Thoại)

    # --- 🎌 Katana ---
    "katana_khoi_sinh_04": "https://surroundead.wiki.gg/images/thumb/Katana.png/1200px-Katana.png?7c848c",  # 🎌 Novice Katana (⚪ Khởi Đầu)
    "katana_khoi_sinh_05": "https://upload.wikimedia.org/wikipedia/commons/0/0c/Ninto.png?utm_source=en.wikipedia.org&utm_campaign=index&utm_content=original",  # 🎌 Iron Katana (⚪ Khởi Đầu)
    "katana_khoi_sinh_06": "https://www.ima-usa.com/cdn/shop/products/ONSV7716_03.jpg?v=1607750098",  # 🎌 Worn Katana (⚪ Khởi Đầu)
    "katana_khoi_sinh_07": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRqLErhB6PizMKUbWQ1gtNaTKCaxvsMD-E8T92dMw71fWmHmY9qa_tKiieI&s=10",  # 🎌 Copper Katana (⚪ Khởi Đầu)
    "katana_khoi_sinh_08": "https://katana.store/cdn/shop/files/cracked-katana-292.webp?v=1720041475&width=700",  # 🎌 Cracked Katana (⚪ Khởi Đầu)
    "katana_khoi_sinh_09": "https://katana-sword.com/cdn/shop/products/IMG_2252_20210612-231346_1200x.jpg?v=1761752195",  # 🎌 Bronze Katana (⚪ Khởi Đầu)
    "katana_khoi_sinh_10": "https://images-wixmp-ed30a86b8c4ca887773594c2.wixmp.com/f/8a8a873d-6b47-4eaf-9312-73570ac19193/duq2kp-5f25091c-5d13-4a79-b9d1-2fd39df19fb9.png/v1/fill/w_600,h_412,q_80,strp/broken_sword_of_a_goth_samurai_by_mcdraw_duq2kp-fullview.jpg?token=eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1cm46YXBwOjdlMGQxODg5ODIyNjQzNzNhNWYwZDQxNWVhMGQyNmUwIiwiaXNzIjoidXJuOmFwcDo3ZTBkMTg4OTgyMjY0MzczYTVmMGQ0MTVlYTBkMjZlMCIsIm9iaiI6W1t7ImhlaWdodCI6Ijw9NDEyIiwicGF0aCI6Ii9mLzhhOGE4NzNkLTZiNDctNGVhZi05MzEyLTczNTcwYWMxOTE5My9kdXEya3AtNWYyNTA5MWMtNWQxMy00YTc5LWI5ZDEtMmZkMzlkZjE5ZmI5LnBuZyIsIndpZHRoIjoiPD02MDAifV1dLCJhdWQiOlsidXJuOnNlcnZpY2U6aW1hZ2Uub3BlcmF0aW9ucyJdfQ.eZxORCJMpecVEQHcPK3DwSTsrHUVnbgrBa922Xqs2IA",  # 🎌 Chipped Katana (⚪ Khởi Đầu)
    "katana_tinh_luyen": "https://static.wikia.nocookie.net/bladeball/images/0/0e/Gleaming_Katana.png/revision/latest?cb=20250515055501",  # 🎌 Gleaming Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_02": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR9ztd4TasBfv0UaGDSO-cpZUvHHjBhbtGFwdbwNWBWnqmmYM1IrlVAjRk&s=10",  # 🎌 Honed Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_03": "https://preview.redd.it/new-sword-day-shadow-dancer-sashikomi-polish-ko-choji-katana-v0-kgyeykfy62we1.jpg?width=640&crop=smart&auto=webp&s=2ae060a32cdfd570dfe173579c5f2cd4ca4f42c1",  # 🎌 Polished Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_04": "https://fbi.cults3d.com/uploaders/24148929/illustration-file/2ffa5637-85c8-420a-8f9e-400f4491857a/WARDEN-KATANA-RENDER-03.jpg",  # 🎌 Warded Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_05": "https://espadasymas.com/cdn/shop/files/katana-ornamentale-gd-1856.webp?v=1737281476",  # 🎌 Runed Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_06": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wCEAAkGBwgHBgkIBwgKCgkLDRYPDQwMDRsUFRAWIB0iIiAdHx8kKDQsJCYxJx8fLT0tMTU3Ojo6Iys/RD84QzQ5OjcBCgoKDQwNGg8PGjclHyU3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3Nzc3N//AABEIAHAAcAMBIgACEQEDEQH/xAAbAAEAAQUBAAAAAAAAAAAAAAAAAwEEBQYHAv/EADUQAAEEAQIDBAgEBwAAAAAAAAEAAgMEBREhMUFRBhJhcRMiUpGx0eHwBxQVwSMyM2KBkqH/xAAWAQEBAQAAAAAAAAAAAAAAAAAAAQL/xAAWEQEBAQAAAAAAAAAAAAAAAAAAARH/2gAMAwEAAhEDEQA/AOGoiICIiAiIgIiICIiAiq0Fzg1oJJOgA5ra8J2ebAz85ki1gYO9o86Bg6nx+nFBZYLs/JccJrTS2Ibhp2J8+gUPaWTHSWm/p57zxqJXtaAxx207o9/h0U+f7Quth1SjrHTGxOmhk8+g8Pf0GvoCIiAiIgIiICIiAr3E04791teSV0Yc06Fre8ddPv3KKhSs5G3FUpQumnlOjGN5/IePALo5xWL7EYnv3JWTZOQeu9u519hg6dT/AJOmwVkGEw+Kp4yGS5dnbrHxfpt4ALBZ3Ny5OT0cesVRh9SIc/F3j8P+r1k82MhTfA+qyN3pQ9hY46NGhHDruFhllRERVBERAREQEREBXuIxdzM346OOhMs8nADgBzJPIDqvWFxFzN5COjj4u/K/ck7NY3m5x5Afe66Rdv4r8PcScdi+7Yykw1ln00c49T0aDwH76kB6l/Svw6xPooXNs5eZv8STmT7I6NB+9dhzLKZK1lLb7NyUvkdw6NHQDkFHeuWL9l9i1I6SV53J+9grdAREQEREBERAREQFfYbE3M1fjpUI+/K/ck7NY3m5x5Afe684nG2stejp0o+/K889g0cyTyAW+Xb1DsTiTjsWWzX5gDLKRu89T0aN9B9SpVTX8jQ7CYk4zEFs1+YazTkes89T0aOQ+pXNrNiW1O+exI6SR51c5x3KWJ5bMz5p3ufI86uc47kqJJEERFQREQEREBERAVxQpWMhbiq1IzJNIdGtHx8lHXglszsggYXyyODWtbxJW7g1exeMIb3J8tYbo53Jo6D+0H/Yj3QTWrVPsViTSolk2SnGs0vX5NHIc1oVieSzM+aZ5fI86uceZVbNiW1O+ad5fI86uceaiSRRERVBERAREQEREBVALiA0Ek7ABUW14KhBiKQzeTHr6a1oj1PA+Z5dBupaLmhBB2Tx/wCeutD8nM0iOLX+mOnn1PLh56ldtzXrL7Fh5dI87n9vJSZTIT5K4+xYO52DRwaOQCtEBERUEREBERAREQEREGf7N4qGRj8nki1tKDfR3B5HxHDzOys89l5ctcMrtWxN2jZr/KPmVS9kzNQq0YAWV4WAuHtP5n3k6LGqYoiIqgiIgIiICIiAiIgIiIP/2Q==",  # 🎌 Quick Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_07": "https://itbhfhyptogxcjbjfzwx.supabase.co/storage/v1/object/public/listing-images/tokyo-sword/L743921/01.jpg",  # 🎌 Sturdy Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_08": "https://static.wikia.nocookie.net/shadowfight/images/a/a1/Weapon_im_katana.png/revision/latest?cb=20150905205334",  # 🎌 Keen Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_09": "https://dreamssetup.com/cdn/shop/files/white-light-up-katana-sword-black-background-gaming-decor.jpg?v=1778331513&width=3840",  # 🎌 Bright Katana (🟢 Tinh Luyện)
    "katana_tinh_luyen_10": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcR8PfWU6lVilnIDlroXAGUvq9R1GQwakG4u4dqM4pDsOQY4seGJhX8dTggH&s=10",  # 🎌 Balanced Katana (🟢 Tinh Luyện)
    "katana_tinh_anh_09": "https://minikatana.com/cdn/shop/products/LongKatanaandScabbard-2-1.jpg?v=1675382523",  # 🎌 Storm Katana (🔵 Tinh Anh)
    "katana_tinh_anh_10": "https://www.katanawebshop.com/img_data/images/2025/251/Pa474c687bc67402994f0f15b33f0a8a1.jpg",  # 🎌 Ember Katana (🔵 Tinh Anh)
    "katana_huyen_thoai_07": "https://cdn.discordapp.com/attachments/1517544848918450191/1549245169507893370/content.png?ex=6aa9fe7f&is=6aa8acff&hm=798e7d985465713061a03778e0cc2ef71b1719e9977d094c61941228d64b466f&",  # 🟡 Doombringer Katana (🟡 Huyền Thoại)
    "katana_huyen_thoai_08": "https://i.etsystatic.com/42075993/r/il/99e7fb/5404957915/il_fullxfull.5404957915_qkbo.jpg",  # 🟡 Worldsplitter Katana (🟡 Huyền Thoại)
    "katana_huyen_thoai_09": "https://topkatana.com/wp-content/uploads/2026/03/the-god-slayer-twisted-damascus-steel-tang-dao-ebony-wood-copper-dragon-motif-battle-ready-02.jpg",  # 🟡 Godslayer Katana (🟡 Huyền Thoại)
    "katana_huyen_thoai_10": "https://cdn.discordapp.com/attachments/1517544848918450191/1549246651544375306/content.png?ex=6aa9ffe1&is=6aa8ae61&hm=72d9d305c65f837605af20a30520f748c3f645807265e648640ab973c00c186b&",  # 🟡 Starforged Katana (🟡 Huyền Thoại)

    # --- 🤺 Kiếm Mảnh (Rapier) ---
    "rapier_khoi_sinh_04": "",  # 🤺 Novice Rapier (⚪ Khởi Đầu)
    "rapier_khoi_sinh_05": "",  # 🤺 Iron Rapier (⚪ Khởi Đầu)
    "rapier_khoi_sinh_06": "",  # 🤺 Worn Rapier (⚪ Khởi Đầu)
    "rapier_khoi_sinh_07": "",  # 🤺 Copper Rapier (⚪ Khởi Đầu)
    "rapier_khoi_sinh_08": "",  # 🤺 Cracked Rapier (⚪ Khởi Đầu)
    "rapier_khoi_sinh_09": "",  # 🤺 Bronze Rapier (⚪ Khởi Đầu)
    "rapier_khoi_sinh_10": "",  # 🤺 Chipped Rapier (⚪ Khởi Đầu)
    "rapier_tinh_luyen": "",  # 🤺 Gleaming Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_02": "",  # 🤺 Honed Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_03": "",  # 🤺 Polished Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_04": "",  # 🤺 Warded Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_05": "",  # 🤺 Runed Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_06": "",  # 🤺 Quick Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_07": "",  # 🤺 Sturdy Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_08": "",  # 🤺 Keen Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_09": "",  # 🤺 Bright Rapier (🟢 Tinh Luyện)
    "rapier_tinh_luyen_10": "",  # 🤺 Balanced Rapier (🟢 Tinh Luyện)
    "rapier_huyen_thoai_04": "",  # 🟡 Doombringer Rapier (🟡 Huyền Thoại)
    "rapier_huyen_thoai_05": "",  # 🟡 Worldsplitter Rapier (🟡 Huyền Thoại)
    "rapier_huyen_thoai_06": "",  # 🟡 Godslayer Rapier (🟡 Huyền Thoại)
    "rapier_huyen_thoai_07": "",  # 🟡 Starforged Rapier (🟡 Huyền Thoại)
    "rapier_huyen_thoai_08": "",  # 🟡 Oblivionward Rapier (🟡 Huyền Thoại)
    "rapier_huyen_thoai_09": "",  # 🟡 Eternum Rapier (🟡 Huyền Thoại)
    "rapier_huyen_thoai_10": "",  # 🟡 Abyssal Rapier (🟡 Huyền Thoại)

    # --- 🔱 Thương (Spear) ---
    "spear_khoi_sinh_03": "",  # 🔱 Novice Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_04": "",  # 🔱 Iron Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_05": "",  # 🔱 Worn Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_06": "",  # 🔱 Copper Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_07": "",  # 🔱 Cracked Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_08": "",  # 🔱 Bronze Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_09": "",  # 🔱 Chipped Spear (⚪ Khởi Đầu)
    "spear_khoi_sinh_10": "",  # 🔱 Tarnished Spear (⚪ Khởi Đầu)
    "spear_tinh_luyen": "",  # 🔱 Gleaming Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_02": "",  # 🔱 Honed Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_03": "",  # 🔱 Polished Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_04": "",  # 🔱 Warded Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_05": "",  # 🔱 Runed Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_06": "",  # 🔱 Quick Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_07": "",  # 🔱 Sturdy Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_08": "",  # 🔱 Keen Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_09": "",  # 🔱 Bright Spear (🟢 Tinh Luyện)
    "spear_tinh_luyen_10": "",  # 🔱 Balanced Spear (🟢 Tinh Luyện)
    "spear_tinh_anh_02": "",  # 🔱 Storm Spear (🔵 Tinh Anh)
    "spear_tinh_anh_03": "",  # 🔱 Ember Spear (🔵 Tinh Anh)
    "spear_tinh_anh_04": "",  # 🔱 Frost Spear (🔵 Tinh Anh)
    "spear_tinh_anh_05": "",  # 🔱 Shadow Spear (🔵 Tinh Anh)
    "spear_tinh_anh_06": "",  # 🔱 Wraith Spear (🔵 Tinh Anh)
    "spear_tinh_anh_07": "",  # 🔱 Astral Spear (🔵 Tinh Anh)
    "spear_tinh_anh_08": "",  # 🔱 Void Spear (🔵 Tinh Anh)
    "spear_tinh_anh_09": "",  # 🔱 Crimson Spear (🔵 Tinh Anh)
    "spear_tinh_anh_10": "",  # 🔱 Nova Spear (🔵 Tinh Anh)
    "spear_huyen_thoai": "",  # 🟡 Doombringer Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_02": "",  # 🟡 Worldsplitter Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_03": "",  # 🟡 Godslayer Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_04": "",  # 🟡 Starforged Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_05": "",  # 🟡 Oblivionward Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_06": "",  # 🟡 Eternum Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_07": "",  # 🟡 Abyssal Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_08": "",  # 🟡 Sovereign Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_09": "",  # 🟡 Apex Spear (🟡 Huyền Thoại)
    "spear_huyen_thoai_10": "",  # 🟡 Genesis Spear (🟡 Huyền Thoại)

    # --- ⚰️ Lưỡi Hái (Scythe) ---
    "scythe_khoi_sinh": "",  # ⚰️ Novice Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_02": "",  # ⚰️ Iron Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_03": "",  # ⚰️ Worn Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_04": "",  # ⚰️ Copper Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_05": "",  # ⚰️ Cracked Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_06": "",  # ⚰️ Bronze Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_07": "",  # ⚰️ Chipped Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_08": "",  # ⚰️ Tarnished Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_09": "",  # ⚰️ Dull Scythe (⚪ Khởi Đầu)
    "scythe_khoi_sinh_10": "",  # ⚰️ Bent Scythe (⚪ Khởi Đầu)
    "scythe_tinh_luyen": "",  # ⚰️ Gleaming Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_02": "",  # ⚰️ Honed Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_03": "",  # ⚰️ Polished Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_04": "",  # ⚰️ Warded Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_05": "",  # ⚰️ Runed Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_06": "",  # ⚰️ Quick Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_07": "",  # ⚰️ Sturdy Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_08": "",  # ⚰️ Keen Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_09": "",  # ⚰️ Bright Scythe (🟢 Tinh Luyện)
    "scythe_tinh_luyen_10": "",  # ⚰️ Balanced Scythe (🟢 Tinh Luyện)
    "scythe_tinh_anh": "",  # ⚰️ Storm Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_02": "",  # ⚰️ Ember Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_03": "",  # ⚰️ Frost Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_04": "",  # ⚰️ Shadow Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_05": "",  # ⚰️ Wraith Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_06": "",  # ⚰️ Astral Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_07": "",  # ⚰️ Void Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_08": "",  # ⚰️ Crimson Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_09": "",  # ⚰️ Nova Scythe (🔵 Tinh Anh)
    "scythe_tinh_anh_10": "",  # ⚰️ Eclipse Scythe (🔵 Tinh Anh)
    "scythe_huyen_thoai_03": "",  # 🟡 Doombringer Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_04": "",  # 🟡 Worldsplitter Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_05": "",  # 🟡 Godslayer Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_06": "",  # 🟡 Starforged Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_07": "",  # 🟡 Oblivionward Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_08": "",  # 🟡 Eternum Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_09": "",  # 🟡 Abyssal Scythe (🟡 Huyền Thoại)
    "scythe_huyen_thoai_10": "",  # 🟡 Sovereign Scythe (🟡 Huyền Thoại)

    # --- 🔨 Búa Chiến (Hammer) ---
    "hammer_khoi_sinh": "",  # 🔨 Búa Chiến Sắt (⚪ Khởi Đầu)
    "hammer_khoi_sinh_02": "",  # 🔨 Búa Chiến Đồng (⚪ Khởi Đầu)
    "hammer_khoi_sinh_03": "",  # 🔨 Búa Chiến Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "hammer_khoi_sinh_04": "",  # 🔨 Búa Chiến Xương (⚪ Khởi Đầu)
    "hammer_khoi_sinh_05": "",  # 🔨 Búa Chiến Đá Thô (⚪ Khởi Đầu)
    "hammer_khoi_sinh_06": "",  # 🔨 Búa Chiến Da Thú (⚪ Khởi Đầu)
    "hammer_khoi_sinh_07": "",  # 🔨 Búa Chiến Gỉ Sét (⚪ Khởi Đầu)
    "hammer_khoi_sinh_08": "",  # 🔨 Búa Chiến Học Viên (⚪ Khởi Đầu)
    "hammer_khoi_sinh_09": "",  # 🔨 Búa Chiến Tập Sự (⚪ Khởi Đầu)
    "hammer_khoi_sinh_10": "",  # 🔨 Búa Chiến Cũ Kỹ (⚪ Khởi Đầu)
    "hammer_tinh_luyen": "",  # 🔨 Búa Chiến Thép Tinh Luyện (🟢 Tinh Luyện)
    "hammer_tinh_luyen_02": "",  # 🔨 Búa Chiến Bạc (🟢 Tinh Luyện)
    "hammer_tinh_luyen_03": "",  # 🔨 Búa Chiến Ngọc Bích (🟢 Tinh Luyện)
    "hammer_tinh_luyen_04": "",  # 🔨 Búa Chiến Hắc Thạch (🟢 Tinh Luyện)
    "hammer_tinh_luyen_05": "",  # 🔨 Búa Chiến Lôi Văn (🟢 Tinh Luyện)
    "hammer_tinh_luyen_06": "",  # 🔨 Búa Chiến Băng Giá (🟢 Tinh Luyện)
    "hammer_tinh_luyen_07": "",  # 🔨 Búa Chiến Hoả Diễm (🟢 Tinh Luyện)
    "hammer_tinh_luyen_08": "",  # 🔨 Búa Chiến Ánh Trăng (🟢 Tinh Luyện)
    "hammer_tinh_luyen_09": "",  # 🔨 Búa Chiến Huyết Ngọc (🟢 Tinh Luyện)
    "hammer_tinh_luyen_10": "",  # 🔨 Búa Chiến Song Long (🟢 Tinh Luyện)
    "hammer_tinh_anh": "",  # 🔨 Búa Chiến Bạc Nguyệt (🔵 Tinh Anh)
    "hammer_tinh_anh_02": "",  # 🔨 Búa Chiến Hoàng Kim (🔵 Tinh Anh)
    "hammer_tinh_anh_03": "",  # 🔨 Búa Chiến Huyết Nguyệt (🔵 Tinh Anh)
    "hammer_tinh_anh_04": "",  # 🔨 Búa Chiến Thiên Lang (🔵 Tinh Anh)
    "hammer_tinh_anh_05": "",  # 🔨 Búa Chiến Uy Long (🔵 Tinh Anh)
    "hammer_tinh_anh_06": "",  # 🔨 Búa Chiến Ám Ảnh (🔵 Tinh Anh)
    "hammer_tinh_anh_07": "",  # 🔨 Búa Chiến Thánh Giá (🔵 Tinh Anh)
    "hammer_tinh_anh_08": "",  # 🔨 Búa Chiến Hắc Diễm (🔵 Tinh Anh)
    "hammer_tinh_anh_09": "",  # 🔨 Búa Chiến Cuồng Phong (🔵 Tinh Anh)
    "hammer_tinh_anh_10": "",  # 🔨 Búa Chiến Tinh Anh (🔵 Tinh Anh)
    "hammer_huyen_thoai": "",  # 🟡 Sấm Rền Đại Địa (🟡 Huyền Thoại)
    "hammer_huyen_thoai_04": "",  # 🟡 Búa Chiến Vĩnh Cửu (🟡 Huyền Thoại)
    "hammer_huyen_thoai_05": "",  # 🟡 Búa Chiến Bất Diệt (🟡 Huyền Thoại)
    "hammer_huyen_thoai_06": "",  # 🟡 Búa Chiến Tối Thượng (🟡 Huyền Thoại)
    "hammer_huyen_thoai_07": "",  # 🟡 Búa Chiến Hủy Diệt (🟡 Huyền Thoại)
    "hammer_huyen_thoai_08": "",  # 🟡 Búa Chiến Cấm Kỵ (🟡 Huyền Thoại)
    "hammer_huyen_thoai_09": "",  # 🟡 Búa Chiến Thiên Mệnh (🟡 Huyền Thoại)
    "hammer_huyen_thoai_10": "",  # 🟡 Búa Chiến Vô Song (🟡 Huyền Thoại)

    # --- 🪓 Rìu Chiến (Axe) ---
    "axe_khoi_sinh": "",  # 🪓 Rìu Chiến Sắt (⚪ Khởi Đầu)
    "axe_khoi_sinh_02": "",  # 🪓 Rìu Chiến Đồng (⚪ Khởi Đầu)
    "axe_khoi_sinh_03": "",  # 🪓 Rìu Chiến Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "axe_khoi_sinh_04": "",  # 🪓 Rìu Chiến Xương (⚪ Khởi Đầu)
    "axe_khoi_sinh_05": "",  # 🪓 Rìu Chiến Đá Thô (⚪ Khởi Đầu)
    "axe_khoi_sinh_06": "",  # 🪓 Rìu Chiến Da Thú (⚪ Khởi Đầu)
    "axe_khoi_sinh_07": "",  # 🪓 Rìu Chiến Gỉ Sét (⚪ Khởi Đầu)
    "axe_khoi_sinh_08": "",  # 🪓 Rìu Chiến Học Viên (⚪ Khởi Đầu)
    "axe_khoi_sinh_09": "",  # 🪓 Rìu Chiến Tập Sự (⚪ Khởi Đầu)
    "axe_khoi_sinh_10": "",  # 🪓 Rìu Chiến Cũ Kỹ (⚪ Khởi Đầu)
    "axe_tinh_luyen": "",  # 🪓 Rìu Chiến Thép Tinh Luyện (🟢 Tinh Luyện)
    "axe_tinh_luyen_02": "",  # 🪓 Rìu Chiến Bạc (🟢 Tinh Luyện)
    "axe_tinh_luyen_03": "",  # 🪓 Rìu Chiến Ngọc Bích (🟢 Tinh Luyện)
    "axe_tinh_luyen_04": "",  # 🪓 Rìu Chiến Hắc Thạch (🟢 Tinh Luyện)
    "axe_tinh_luyen_05": "",  # 🪓 Rìu Chiến Lôi Văn (🟢 Tinh Luyện)
    "axe_tinh_luyen_06": "",  # 🪓 Rìu Chiến Băng Giá (🟢 Tinh Luyện)
    "axe_tinh_luyen_07": "",  # 🪓 Rìu Chiến Hoả Diễm (🟢 Tinh Luyện)
    "axe_tinh_luyen_08": "",  # 🪓 Rìu Chiến Ánh Trăng (🟢 Tinh Luyện)
    "axe_tinh_luyen_09": "",  # 🪓 Rìu Chiến Huyết Ngọc (🟢 Tinh Luyện)
    "axe_tinh_luyen_10": "",  # 🪓 Rìu Chiến Song Long (🟢 Tinh Luyện)
    "axe_tinh_anh": "",  # 🪓 Rìu Chiến Bạc Nguyệt (🔵 Tinh Anh)
    "axe_tinh_anh_02": "",  # 🪓 Rìu Chiến Hoàng Kim (🔵 Tinh Anh)
    "axe_tinh_anh_03": "",  # 🪓 Rìu Chiến Huyết Nguyệt (🔵 Tinh Anh)
    "axe_tinh_anh_04": "",  # 🪓 Rìu Chiến Thiên Lang (🔵 Tinh Anh)
    "axe_tinh_anh_05": "",  # 🪓 Rìu Chiến Uy Long (🔵 Tinh Anh)
    "axe_tinh_anh_06": "",  # 🪓 Rìu Chiến Ám Ảnh (🔵 Tinh Anh)
    "axe_tinh_anh_07": "",  # 🪓 Rìu Chiến Thánh Giá (🔵 Tinh Anh)
    "axe_tinh_anh_08": "",  # 🪓 Rìu Chiến Hắc Diễm (🔵 Tinh Anh)
    "axe_tinh_anh_09": "",  # 🪓 Rìu Chiến Cuồng Phong (🔵 Tinh Anh)
    "axe_tinh_anh_10": "",  # 🪓 Rìu Chiến Tinh Anh (🔵 Tinh Anh)
    "axe_huyen_thoai": "",  # 🟡 Bổ Sơn Phá Nhạc (🟡 Huyền Thoại)
    "axe_huyen_thoai_02": "",  # 🟡 Rìu Chiến Vĩnh Cửu (🟡 Huyền Thoại)
    "axe_huyen_thoai_03": "",  # 🟡 Rìu Chiến Bất Diệt (🟡 Huyền Thoại)
    "axe_huyen_thoai_04": "",  # 🟡 Rìu Chiến Tối Thượng (🟡 Huyền Thoại)
    "axe_huyen_thoai_05": "",  # 🟡 Rìu Chiến Hủy Diệt (🟡 Huyền Thoại)
    "axe_huyen_thoai_06": "",  # 🟡 Rìu Chiến Cấm Kỵ (🟡 Huyền Thoại)
    "axe_huyen_thoai_07": "",  # 🟡 Rìu Chiến Thiên Mệnh (🟡 Huyền Thoại)
    "axe_huyen_thoai_08": "",  # 🟡 Rìu Chiến Vô Song (🟡 Huyền Thoại)
    "axe_huyen_thoai_09": "",  # 🟡 Rìu Chiến Uy Nghiêm (🟡 Huyền Thoại)
    "axe_huyen_thoai_10": "",  # 🟡 Rìu Chiến Tàn Bạo (🟡 Huyền Thoại)

    # --- 🔪 Đoản Kiếm (Dagger) ---
    "dagger_khoi_sinh": "",  # 🔪 Đoản Kiếm Sắt (⚪ Khởi Đầu)
    "dagger_khoi_sinh_02": "",  # 🔪 Đoản Kiếm Đồng (⚪ Khởi Đầu)
    "dagger_khoi_sinh_03": "",  # 🔪 Đoản Kiếm Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "dagger_khoi_sinh_04": "",  # 🔪 Đoản Kiếm Xương (⚪ Khởi Đầu)
    "dagger_khoi_sinh_05": "",  # 🔪 Đoản Kiếm Đá Thô (⚪ Khởi Đầu)
    "dagger_khoi_sinh_06": "",  # 🔪 Đoản Kiếm Da Thú (⚪ Khởi Đầu)
    "dagger_khoi_sinh_07": "",  # 🔪 Đoản Kiếm Gỉ Sét (⚪ Khởi Đầu)
    "dagger_khoi_sinh_08": "",  # 🔪 Đoản Kiếm Học Viên (⚪ Khởi Đầu)
    "dagger_khoi_sinh_09": "",  # 🔪 Đoản Kiếm Tập Sự (⚪ Khởi Đầu)
    "dagger_khoi_sinh_10": "",  # 🔪 Đoản Kiếm Cũ Kỹ (⚪ Khởi Đầu)
    "dagger_tinh_luyen": "",  # 🔪 Đoản Kiếm Thép Tinh Luyện (🟢 Tinh Luyện)
    "dagger_tinh_luyen_02": "",  # 🔪 Đoản Kiếm Bạc (🟢 Tinh Luyện)
    "dagger_tinh_luyen_03": "",  # 🔪 Đoản Kiếm Ngọc Bích (🟢 Tinh Luyện)
    "dagger_tinh_luyen_04": "",  # 🔪 Đoản Kiếm Hắc Thạch (🟢 Tinh Luyện)
    "dagger_tinh_luyen_05": "",  # 🔪 Đoản Kiếm Lôi Văn (🟢 Tinh Luyện)
    "dagger_tinh_luyen_06": "",  # 🔪 Đoản Kiếm Băng Giá (🟢 Tinh Luyện)
    "dagger_tinh_luyen_07": "",  # 🔪 Đoản Kiếm Hoả Diễm (🟢 Tinh Luyện)
    "dagger_tinh_luyen_08": "",  # 🔪 Đoản Kiếm Ánh Trăng (🟢 Tinh Luyện)
    "dagger_tinh_luyen_09": "",  # 🔪 Đoản Kiếm Huyết Ngọc (🟢 Tinh Luyện)
    "dagger_tinh_luyen_10": "",  # 🔪 Đoản Kiếm Song Long (🟢 Tinh Luyện)
    "dagger_tinh_anh": "",  # 🔪 Đoản Kiếm Bạc Nguyệt (🔵 Tinh Anh)
    "dagger_tinh_anh_02": "",  # 🔪 Đoản Kiếm Hoàng Kim (🔵 Tinh Anh)
    "dagger_tinh_anh_03": "",  # 🔪 Đoản Kiếm Huyết Nguyệt (🔵 Tinh Anh)
    "dagger_tinh_anh_04": "",  # 🔪 Đoản Kiếm Thiên Lang (🔵 Tinh Anh)
    "dagger_tinh_anh_05": "",  # 🔪 Đoản Kiếm Uy Long (🔵 Tinh Anh)
    "dagger_tinh_anh_06": "",  # 🔪 Đoản Kiếm Ám Ảnh (🔵 Tinh Anh)
    "dagger_tinh_anh_07": "",  # 🔪 Đoản Kiếm Thánh Giá (🔵 Tinh Anh)
    "dagger_tinh_anh_08": "",  # 🔪 Đoản Kiếm Hắc Diễm (🔵 Tinh Anh)
    "dagger_tinh_anh_09": "",  # 🔪 Đoản Kiếm Cuồng Phong (🔵 Tinh Anh)
    "dagger_tinh_anh_10": "",  # 🔪 Đoản Kiếm Tinh Anh (🔵 Tinh Anh)
    "dagger_huyen_thoai": "",  # 🟡 Bóng Đêm Câm Lặng (🟡 Huyền Thoại)
    "dagger_huyen_thoai_02": "",  # 🟡 Đoản Kiếm Vĩnh Cửu (🟡 Huyền Thoại)
    "dagger_huyen_thoai_03": "",  # 🟡 Đoản Kiếm Bất Diệt (🟡 Huyền Thoại)
    "dagger_huyen_thoai_04": "",  # 🟡 Đoản Kiếm Tối Thượng (🟡 Huyền Thoại)
    "dagger_huyen_thoai_05": "",  # 🟡 Đoản Kiếm Hủy Diệt (🟡 Huyền Thoại)
    "dagger_huyen_thoai_06": "",  # 🟡 Đoản Kiếm Cấm Kỵ (🟡 Huyền Thoại)
    "dagger_huyen_thoai_07": "",  # 🟡 Đoản Kiếm Thiên Mệnh (🟡 Huyền Thoại)
    "dagger_huyen_thoai_08": "",  # 🟡 Đoản Kiếm Vô Song (🟡 Huyền Thoại)
    "dagger_huyen_thoai_09": "",  # 🟡 Đoản Kiếm Uy Nghiêm (🟡 Huyền Thoại)
    "dagger_huyen_thoai_10": "",  # 🟡 Đoản Kiếm Tàn Bạo (🟡 Huyền Thoại)

    # --- 🪭 Quạt Chiến (Fan) ---
    "fan_khoi_sinh": "",  # 🪭 Quạt Chiến Sắt (⚪ Khởi Đầu)
    "fan_khoi_sinh_02": "",  # 🪭 Quạt Chiến Đồng (⚪ Khởi Đầu)
    "fan_khoi_sinh_03": "",  # 🪭 Quạt Chiến Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "fan_khoi_sinh_04": "",  # 🪭 Quạt Chiến Xương (⚪ Khởi Đầu)
    "fan_khoi_sinh_05": "",  # 🪭 Quạt Chiến Đá Thô (⚪ Khởi Đầu)
    "fan_khoi_sinh_06": "",  # 🪭 Quạt Chiến Da Thú (⚪ Khởi Đầu)
    "fan_khoi_sinh_07": "",  # 🪭 Quạt Chiến Gỉ Sét (⚪ Khởi Đầu)
    "fan_khoi_sinh_08": "",  # 🪭 Quạt Chiến Học Viên (⚪ Khởi Đầu)
    "fan_khoi_sinh_09": "",  # 🪭 Quạt Chiến Tập Sự (⚪ Khởi Đầu)
    "fan_khoi_sinh_10": "",  # 🪭 Quạt Chiến Cũ Kỹ (⚪ Khởi Đầu)
    "fan_tinh_luyen": "",  # 🪭 Quạt Chiến Thép Tinh Luyện (🟢 Tinh Luyện)
    "fan_tinh_luyen_02": "",  # 🪭 Quạt Chiến Bạc (🟢 Tinh Luyện)
    "fan_tinh_luyen_03": "",  # 🪭 Quạt Chiến Ngọc Bích (🟢 Tinh Luyện)
    "fan_tinh_luyen_04": "",  # 🪭 Quạt Chiến Hắc Thạch (🟢 Tinh Luyện)
    "fan_tinh_luyen_05": "",  # 🪭 Quạt Chiến Lôi Văn (🟢 Tinh Luyện)
    "fan_tinh_luyen_06": "",  # 🪭 Quạt Chiến Băng Giá (🟢 Tinh Luyện)
    "fan_tinh_luyen_07": "",  # 🪭 Quạt Chiến Hoả Diễm (🟢 Tinh Luyện)
    "fan_tinh_luyen_08": "",  # 🪭 Quạt Chiến Ánh Trăng (🟢 Tinh Luyện)
    "fan_tinh_luyen_09": "",  # 🪭 Quạt Chiến Huyết Ngọc (🟢 Tinh Luyện)
    "fan_tinh_luyen_10": "",  # 🪭 Quạt Chiến Song Long (🟢 Tinh Luyện)
    "fan_tinh_anh": "",  # 🪭 Quạt Chiến Bạc Nguyệt (🔵 Tinh Anh)
    "fan_tinh_anh_02": "",  # 🪭 Quạt Chiến Hoàng Kim (🔵 Tinh Anh)
    "fan_tinh_anh_03": "",  # 🪭 Quạt Chiến Huyết Nguyệt (🔵 Tinh Anh)
    "fan_tinh_anh_04": "",  # 🪭 Quạt Chiến Thiên Lang (🔵 Tinh Anh)
    "fan_tinh_anh_05": "",  # 🪭 Quạt Chiến Uy Long (🔵 Tinh Anh)
    "fan_tinh_anh_06": "",  # 🪭 Quạt Chiến Ám Ảnh (🔵 Tinh Anh)
    "fan_tinh_anh_07": "",  # 🪭 Quạt Chiến Thánh Giá (🔵 Tinh Anh)
    "fan_tinh_anh_08": "",  # 🪭 Quạt Chiến Hắc Diễm (🔵 Tinh Anh)
    "fan_tinh_anh_09": "",  # 🪭 Quạt Chiến Cuồng Phong (🔵 Tinh Anh)
    "fan_tinh_anh_10": "",  # 🪭 Quạt Chiến Tinh Anh (🔵 Tinh Anh)
    "fan_huyen_thoai": "",  # 🟡 Cuồng Phong Thiên Vũ (🟡 Huyền Thoại)
    "fan_huyen_thoai_02": "",  # 🟡 Quạt Chiến Vĩnh Cửu (🟡 Huyền Thoại)
    "fan_huyen_thoai_03": "",  # 🟡 Quạt Chiến Bất Diệt (🟡 Huyền Thoại)
    "fan_huyen_thoai_04": "",  # 🟡 Quạt Chiến Tối Thượng (🟡 Huyền Thoại)
    "fan_huyen_thoai_05": "",  # 🟡 Quạt Chiến Hủy Diệt (🟡 Huyền Thoại)
    "fan_huyen_thoai_06": "",  # 🟡 Quạt Chiến Cấm Kỵ (🟡 Huyền Thoại)
    "fan_huyen_thoai_07": "",  # 🟡 Quạt Chiến Thiên Mệnh (🟡 Huyền Thoại)
    "fan_huyen_thoai_08": "",  # 🟡 Quạt Chiến Vô Song (🟡 Huyền Thoại)
    "fan_huyen_thoai_09": "",  # 🟡 Quạt Chiến Uy Nghiêm (🟡 Huyền Thoại)
    "fan_huyen_thoai_10": "",  # 🟡 Quạt Chiến Tàn Bạo (🟡 Huyền Thoại)

    # --- 💿 Phi Luân (Disc) ---
    "disc_khoi_sinh": "",  # 💿 Phi Luân Sắt (⚪ Khởi Đầu)
    "disc_khoi_sinh_02": "",  # 💿 Phi Luân Đồng (⚪ Khởi Đầu)
    "disc_khoi_sinh_03": "",  # 💿 Phi Luân Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "disc_khoi_sinh_04": "",  # 💿 Phi Luân Xương (⚪ Khởi Đầu)
    "disc_khoi_sinh_05": "",  # 💿 Phi Luân Đá Thô (⚪ Khởi Đầu)
    "disc_khoi_sinh_06": "",  # 💿 Phi Luân Da Thú (⚪ Khởi Đầu)
    "disc_khoi_sinh_07": "",  # 💿 Phi Luân Gỉ Sét (⚪ Khởi Đầu)
    "disc_khoi_sinh_08": "",  # 💿 Phi Luân Học Viên (⚪ Khởi Đầu)
    "disc_khoi_sinh_09": "",  # 💿 Phi Luân Tập Sự (⚪ Khởi Đầu)
    "disc_khoi_sinh_10": "",  # 💿 Phi Luân Cũ Kỹ (⚪ Khởi Đầu)
    "disc_tinh_luyen": "",  # 💿 Phi Luân Thép Tinh Luyện (🟢 Tinh Luyện)
    "disc_tinh_luyen_02": "",  # 💿 Phi Luân Bạc (🟢 Tinh Luyện)
    "disc_tinh_luyen_03": "",  # 💿 Phi Luân Ngọc Bích (🟢 Tinh Luyện)
    "disc_tinh_luyen_04": "",  # 💿 Phi Luân Hắc Thạch (🟢 Tinh Luyện)
    "disc_tinh_luyen_05": "",  # 💿 Phi Luân Lôi Văn (🟢 Tinh Luyện)
    "disc_tinh_luyen_06": "",  # 💿 Phi Luân Băng Giá (🟢 Tinh Luyện)
    "disc_tinh_luyen_07": "",  # 💿 Phi Luân Hoả Diễm (🟢 Tinh Luyện)
    "disc_tinh_luyen_08": "",  # 💿 Phi Luân Ánh Trăng (🟢 Tinh Luyện)
    "disc_tinh_luyen_09": "",  # 💿 Phi Luân Huyết Ngọc (🟢 Tinh Luyện)
    "disc_tinh_luyen_10": "",  # 💿 Phi Luân Song Long (🟢 Tinh Luyện)
    "disc_tinh_anh": "",  # 💿 Phi Luân Bạc Nguyệt (🔵 Tinh Anh)
    "disc_tinh_anh_02": "",  # 💿 Phi Luân Hoàng Kim (🔵 Tinh Anh)
    "disc_tinh_anh_03": "",  # 💿 Phi Luân Huyết Nguyệt (🔵 Tinh Anh)
    "disc_tinh_anh_04": "",  # 💿 Phi Luân Thiên Lang (🔵 Tinh Anh)
    "disc_tinh_anh_05": "",  # 💿 Phi Luân Uy Long (🔵 Tinh Anh)
    "disc_tinh_anh_06": "",  # 💿 Phi Luân Ám Ảnh (🔵 Tinh Anh)
    "disc_tinh_anh_07": "",  # 💿 Phi Luân Thánh Giá (🔵 Tinh Anh)
    "disc_tinh_anh_08": "",  # 💿 Phi Luân Hắc Diễm (🔵 Tinh Anh)
    "disc_tinh_anh_09": "",  # 💿 Phi Luân Cuồng Phong (🔵 Tinh Anh)
    "disc_tinh_anh_10": "",  # 💿 Phi Luân Tinh Anh (🔵 Tinh Anh)
    "disc_huyen_thoai": "",  # 🟡 Luân Hồi Bất Diệt (🟡 Huyền Thoại)
    "disc_huyen_thoai_02": "",  # 🟡 Phi Luân Vĩnh Cửu (🟡 Huyền Thoại)
    "disc_huyen_thoai_03": "",  # 🟡 Phi Luân Bất Diệt (🟡 Huyền Thoại)
    "disc_huyen_thoai_04": "",  # 🟡 Phi Luân Tối Thượng (🟡 Huyền Thoại)
    "disc_huyen_thoai_05": "",  # 🟡 Phi Luân Hủy Diệt (🟡 Huyền Thoại)
    "disc_huyen_thoai_06": "",  # 🟡 Phi Luân Cấm Kỵ (🟡 Huyền Thoại)
    "disc_huyen_thoai_07": "",  # 🟡 Phi Luân Thiên Mệnh (🟡 Huyền Thoại)
    "disc_huyen_thoai_08": "",  # 🟡 Phi Luân Vô Song (🟡 Huyền Thoại)
    "disc_huyen_thoai_09": "",  # 🟡 Phi Luân Uy Nghiêm (🟡 Huyền Thoại)
    "disc_huyen_thoai_10": "",  # 🟡 Phi Luân Tàn Bạo (🟡 Huyền Thoại)

    # --- 🗿 Thiết Trụ (Pillar) ---
    "pillar_khoi_sinh": "",  # 🗿 Thiết Trụ Sắt (⚪ Khởi Đầu)
    "pillar_khoi_sinh_02": "",  # 🗿 Thiết Trụ Đồng (⚪ Khởi Đầu)
    "pillar_khoi_sinh_03": "",  # 🗿 Thiết Trụ Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "pillar_khoi_sinh_04": "",  # 🗿 Thiết Trụ Xương (⚪ Khởi Đầu)
    "pillar_khoi_sinh_05": "",  # 🗿 Thiết Trụ Đá Thô (⚪ Khởi Đầu)
    "pillar_khoi_sinh_06": "",  # 🗿 Thiết Trụ Da Thú (⚪ Khởi Đầu)
    "pillar_khoi_sinh_07": "",  # 🗿 Thiết Trụ Gỉ Sét (⚪ Khởi Đầu)
    "pillar_khoi_sinh_08": "",  # 🗿 Thiết Trụ Học Viên (⚪ Khởi Đầu)
    "pillar_khoi_sinh_09": "",  # 🗿 Thiết Trụ Tập Sự (⚪ Khởi Đầu)
    "pillar_khoi_sinh_10": "",  # 🗿 Thiết Trụ Cũ Kỹ (⚪ Khởi Đầu)
    "pillar_tinh_luyen": "",  # 🗿 Thiết Trụ Thép Tinh Luyện (🟢 Tinh Luyện)
    "pillar_tinh_luyen_02": "",  # 🗿 Thiết Trụ Bạc (🟢 Tinh Luyện)
    "pillar_tinh_luyen_03": "",  # 🗿 Thiết Trụ Ngọc Bích (🟢 Tinh Luyện)
    "pillar_tinh_luyen_04": "",  # 🗿 Thiết Trụ Hắc Thạch (🟢 Tinh Luyện)
    "pillar_tinh_luyen_05": "",  # 🗿 Thiết Trụ Lôi Văn (🟢 Tinh Luyện)
    "pillar_tinh_luyen_06": "",  # 🗿 Thiết Trụ Băng Giá (🟢 Tinh Luyện)
    "pillar_tinh_luyen_07": "",  # 🗿 Thiết Trụ Hoả Diễm (🟢 Tinh Luyện)
    "pillar_tinh_luyen_08": "",  # 🗿 Thiết Trụ Ánh Trăng (🟢 Tinh Luyện)
    "pillar_tinh_luyen_09": "",  # 🗿 Thiết Trụ Huyết Ngọc (🟢 Tinh Luyện)
    "pillar_tinh_luyen_10": "",  # 🗿 Thiết Trụ Song Long (🟢 Tinh Luyện)
    "pillar_tinh_anh": "",  # 🗿 Thiết Trụ Bạc Nguyệt (🔵 Tinh Anh)
    "pillar_tinh_anh_02": "",  # 🗿 Thiết Trụ Hoàng Kim (🔵 Tinh Anh)
    "pillar_tinh_anh_03": "",  # 🗿 Thiết Trụ Huyết Nguyệt (🔵 Tinh Anh)
    "pillar_tinh_anh_04": "",  # 🗿 Thiết Trụ Thiên Lang (🔵 Tinh Anh)
    "pillar_tinh_anh_05": "",  # 🗿 Thiết Trụ Uy Long (🔵 Tinh Anh)
    "pillar_tinh_anh_06": "",  # 🗿 Thiết Trụ Ám Ảnh (🔵 Tinh Anh)
    "pillar_tinh_anh_07": "",  # 🗿 Thiết Trụ Thánh Giá (🔵 Tinh Anh)
    "pillar_tinh_anh_08": "",  # 🗿 Thiết Trụ Hắc Diễm (🔵 Tinh Anh)
    "pillar_tinh_anh_09": "",  # 🗿 Thiết Trụ Cuồng Phong (🔵 Tinh Anh)
    "pillar_tinh_anh_10": "",  # 🗿 Thiết Trụ Tinh Anh (🔵 Tinh Anh)
    "pillar_huyen_thoai": "",  # 🟡 Trụ Chống Trời (🟡 Huyền Thoại)
    "pillar_huyen_thoai_02": "",  # 🟡 Thiết Trụ Vĩnh Cửu (🟡 Huyền Thoại)
    "pillar_huyen_thoai_03": "",  # 🟡 Thiết Trụ Bất Diệt (🟡 Huyền Thoại)
    "pillar_huyen_thoai_04": "",  # 🟡 Thiết Trụ Tối Thượng (🟡 Huyền Thoại)
    "pillar_huyen_thoai_05": "",  # 🟡 Thiết Trụ Hủy Diệt (🟡 Huyền Thoại)
    "pillar_huyen_thoai_06": "",  # 🟡 Thiết Trụ Cấm Kỵ (🟡 Huyền Thoại)
    "pillar_huyen_thoai_07": "",  # 🟡 Thiết Trụ Thiên Mệnh (🟡 Huyền Thoại)
    "pillar_huyen_thoai_08": "",  # 🟡 Thiết Trụ Vô Song (🟡 Huyền Thoại)
    "pillar_huyen_thoai_09": "",  # 🟡 Thiết Trụ Uy Nghiêm (🟡 Huyền Thoại)
    "pillar_huyen_thoai_10": "",  # 🟡 Thiết Trụ Tàn Bạo (🟡 Huyền Thoại)

    # --- 👊 Quyền Trảo (Fist) ---
    "fist_khoi_sinh": "",  # 👊 Quyền Trảo Sắt (⚪ Khởi Đầu)
    "fist_khoi_sinh_02": "",  # 👊 Quyền Trảo Đồng (⚪ Khởi Đầu)
    "fist_khoi_sinh_03": "",  # 👊 Quyền Trảo Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "fist_khoi_sinh_04": "",  # 👊 Quyền Trảo Xương (⚪ Khởi Đầu)
    "fist_khoi_sinh_05": "",  # 👊 Quyền Trảo Đá Thô (⚪ Khởi Đầu)
    "fist_khoi_sinh_06": "",  # 👊 Quyền Trảo Da Thú (⚪ Khởi Đầu)
    "fist_khoi_sinh_07": "",  # 👊 Quyền Trảo Gỉ Sét (⚪ Khởi Đầu)
    "fist_khoi_sinh_08": "",  # 👊 Quyền Trảo Học Viên (⚪ Khởi Đầu)
    "fist_khoi_sinh_09": "",  # 👊 Quyền Trảo Tập Sự (⚪ Khởi Đầu)
    "fist_khoi_sinh_10": "",  # 👊 Quyền Trảo Cũ Kỹ (⚪ Khởi Đầu)
    "fist_tinh_luyen": "",  # 👊 Quyền Trảo Thép Tinh Luyện (🟢 Tinh Luyện)
    "fist_tinh_luyen_02": "",  # 👊 Quyền Trảo Bạc (🟢 Tinh Luyện)
    "fist_tinh_luyen_03": "",  # 👊 Quyền Trảo Ngọc Bích (🟢 Tinh Luyện)
    "fist_tinh_luyen_04": "",  # 👊 Quyền Trảo Hắc Thạch (🟢 Tinh Luyện)
    "fist_tinh_luyen_05": "",  # 👊 Quyền Trảo Lôi Văn (🟢 Tinh Luyện)
    "fist_tinh_luyen_06": "",  # 👊 Quyền Trảo Băng Giá (🟢 Tinh Luyện)
    "fist_tinh_luyen_07": "",  # 👊 Quyền Trảo Hoả Diễm (🟢 Tinh Luyện)
    "fist_tinh_luyen_08": "",  # 👊 Quyền Trảo Ánh Trăng (🟢 Tinh Luyện)
    "fist_tinh_luyen_09": "",  # 👊 Quyền Trảo Huyết Ngọc (🟢 Tinh Luyện)
    "fist_tinh_luyen_10": "",  # 👊 Quyền Trảo Song Long (🟢 Tinh Luyện)
    "fist_tinh_anh": "",  # 👊 Quyền Trảo Bạc Nguyệt (🔵 Tinh Anh)
    "fist_tinh_anh_02": "",  # 👊 Quyền Trảo Hoàng Kim (🔵 Tinh Anh)
    "fist_tinh_anh_03": "",  # 👊 Quyền Trảo Huyết Nguyệt (🔵 Tinh Anh)
    "fist_tinh_anh_04": "",  # 👊 Quyền Trảo Thiên Lang (🔵 Tinh Anh)
    "fist_tinh_anh_05": "",  # 👊 Quyền Trảo Uy Long (🔵 Tinh Anh)
    "fist_tinh_anh_06": "",  # 👊 Quyền Trảo Ám Ảnh (🔵 Tinh Anh)
    "fist_tinh_anh_07": "",  # 👊 Quyền Trảo Thánh Giá (🔵 Tinh Anh)
    "fist_tinh_anh_08": "",  # 👊 Quyền Trảo Hắc Diễm (🔵 Tinh Anh)
    "fist_tinh_anh_09": "",  # 👊 Quyền Trảo Cuồng Phong (🔵 Tinh Anh)
    "fist_tinh_anh_10": "",  # 👊 Quyền Trảo Tinh Anh (🔵 Tinh Anh)
    "fist_huyen_thoai": "",  # 🟡 Bạo Long Song Quyền (🟡 Huyền Thoại)
    "fist_huyen_thoai_02": "",  # 🟡 Quyền Trảo Vĩnh Cửu (🟡 Huyền Thoại)
    "fist_huyen_thoai_03": "",  # 🟡 Quyền Trảo Bất Diệt (🟡 Huyền Thoại)
    "fist_huyen_thoai_04": "",  # 🟡 Quyền Trảo Tối Thượng (🟡 Huyền Thoại)
    "fist_huyen_thoai_05": "",  # 🟡 Quyền Trảo Hủy Diệt (🟡 Huyền Thoại)
    "fist_huyen_thoai_06": "",  # 🟡 Quyền Trảo Cấm Kỵ (🟡 Huyền Thoại)
    "fist_huyen_thoai_07": "",  # 🟡 Quyền Trảo Thiên Mệnh (🟡 Huyền Thoại)
    "fist_huyen_thoai_08": "",  # 🟡 Quyền Trảo Vô Song (🟡 Huyền Thoại)
    "fist_huyen_thoai_09": "",  # 🟡 Quyền Trảo Uy Nghiêm (🟡 Huyền Thoại)
    "fist_huyen_thoai_10": "",  # 🟡 Quyền Trảo Tàn Bạo (🟡 Huyền Thoại)

    # --- 🏹 Cung (Bow) ---
    "bow_khoi_sinh": "",  # 🏹 Cung Sắt (⚪ Khởi Đầu)
    "bow_khoi_sinh_02": "",  # 🏹 Cung Đồng (⚪ Khởi Đầu)
    "bow_khoi_sinh_03": "",  # 🏹 Cung Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "bow_khoi_sinh_04": "",  # 🏹 Cung Xương (⚪ Khởi Đầu)
    "bow_khoi_sinh_05": "",  # 🏹 Cung Đá Thô (⚪ Khởi Đầu)
    "bow_khoi_sinh_06": "",  # 🏹 Cung Da Thú (⚪ Khởi Đầu)
    "bow_khoi_sinh_07": "",  # 🏹 Cung Gỉ Sét (⚪ Khởi Đầu)
    "bow_khoi_sinh_08": "",  # 🏹 Cung Học Viên (⚪ Khởi Đầu)
    "bow_khoi_sinh_09": "",  # 🏹 Cung Tập Sự (⚪ Khởi Đầu)
    "bow_khoi_sinh_10": "",  # 🏹 Cung Cũ Kỹ (⚪ Khởi Đầu)
    "bow_tinh_luyen": "",  # 🏹 Cung Thép Tinh Luyện (🟢 Tinh Luyện)
    "bow_tinh_luyen_02": "",  # 🏹 Cung Bạc (🟢 Tinh Luyện)
    "bow_tinh_luyen_03": "",  # 🏹 Cung Ngọc Bích (🟢 Tinh Luyện)
    "bow_tinh_luyen_04": "",  # 🏹 Cung Hắc Thạch (🟢 Tinh Luyện)
    "bow_tinh_luyen_05": "",  # 🏹 Cung Lôi Văn (🟢 Tinh Luyện)
    "bow_tinh_luyen_06": "",  # 🏹 Cung Băng Giá (🟢 Tinh Luyện)
    "bow_tinh_luyen_07": "",  # 🏹 Cung Hoả Diễm (🟢 Tinh Luyện)
    "bow_tinh_luyen_08": "",  # 🏹 Cung Ánh Trăng (🟢 Tinh Luyện)
    "bow_tinh_luyen_09": "",  # 🏹 Cung Huyết Ngọc (🟢 Tinh Luyện)
    "bow_tinh_luyen_10": "",  # 🏹 Cung Song Long (🟢 Tinh Luyện)
    "bow_tinh_anh": "",  # 🏹 Cung Bạc Nguyệt (🔵 Tinh Anh)
    "bow_tinh_anh_02": "",  # 🏹 Cung Hoàng Kim (🔵 Tinh Anh)
    "bow_tinh_anh_03": "",  # 🏹 Cung Huyết Nguyệt (🔵 Tinh Anh)
    "bow_tinh_anh_04": "",  # 🏹 Cung Thiên Lang (🔵 Tinh Anh)
    "bow_tinh_anh_05": "",  # 🏹 Cung Uy Long (🔵 Tinh Anh)
    "bow_tinh_anh_06": "",  # 🏹 Cung Ám Ảnh (🔵 Tinh Anh)
    "bow_tinh_anh_07": "",  # 🏹 Cung Thánh Giá (🔵 Tinh Anh)
    "bow_tinh_anh_08": "",  # 🏹 Cung Hắc Diễm (🔵 Tinh Anh)
    "bow_tinh_anh_09": "",  # 🏹 Cung Cuồng Phong (🔵 Tinh Anh)
    "bow_tinh_anh_10": "",  # 🏹 Cung Tinh Anh (🔵 Tinh Anh)
    "bow_huyen_thoai": "",  # 🟡 Tinh Thất Truy Nguyệt (🟡 Huyền Thoại)
    "bow_huyen_thoai_02": "",  # 🟡 Cung Vĩnh Cửu (🟡 Huyền Thoại)
    "bow_huyen_thoai_03": "",  # 🟡 Cung Bất Diệt (🟡 Huyền Thoại)
    "bow_huyen_thoai_04": "",  # 🟡 Cung Tối Thượng (🟡 Huyền Thoại)
    "bow_huyen_thoai_05": "",  # 🟡 Cung Hủy Diệt (🟡 Huyền Thoại)
    "bow_huyen_thoai_06": "",  # 🟡 Cung Cấm Kỵ (🟡 Huyền Thoại)
    "bow_huyen_thoai_07": "",  # 🟡 Cung Thiên Mệnh (🟡 Huyền Thoại)
    "bow_huyen_thoai_08": "",  # 🟡 Cung Vô Song (🟡 Huyền Thoại)
    "bow_huyen_thoai_09": "",  # 🟡 Cung Uy Nghiêm (🟡 Huyền Thoại)
    "bow_huyen_thoai_10": "",  # 🟡 Cung Tàn Bạo (🟡 Huyền Thoại)

    # --- 🎯 Nỏ (Crossbow) ---
    "crossbow_khoi_sinh": "",  # 🎯 Nỏ Sắt (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_02": "",  # 🎯 Nỏ Đồng (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_03": "",  # 🎯 Nỏ Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_04": "",  # 🎯 Nỏ Xương (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_05": "",  # 🎯 Nỏ Đá Thô (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_06": "",  # 🎯 Nỏ Da Thú (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_07": "",  # 🎯 Nỏ Gỉ Sét (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_08": "",  # 🎯 Nỏ Học Viên (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_09": "",  # 🎯 Nỏ Tập Sự (⚪ Khởi Đầu)
    "crossbow_khoi_sinh_10": "",  # 🎯 Nỏ Cũ Kỹ (⚪ Khởi Đầu)
    "crossbow_tinh_luyen": "",  # 🎯 Nỏ Thép Tinh Luyện (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_02": "",  # 🎯 Nỏ Bạc (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_03": "",  # 🎯 Nỏ Ngọc Bích (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_04": "",  # 🎯 Nỏ Hắc Thạch (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_05": "",  # 🎯 Nỏ Lôi Văn (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_06": "",  # 🎯 Nỏ Băng Giá (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_07": "",  # 🎯 Nỏ Hoả Diễm (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_08": "",  # 🎯 Nỏ Ánh Trăng (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_09": "",  # 🎯 Nỏ Huyết Ngọc (🟢 Tinh Luyện)
    "crossbow_tinh_luyen_10": "",  # 🎯 Nỏ Song Long (🟢 Tinh Luyện)
    "crossbow_tinh_anh": "",  # 🎯 Nỏ Bạc Nguyệt (🔵 Tinh Anh)
    "crossbow_tinh_anh_02": "",  # 🎯 Nỏ Hoàng Kim (🔵 Tinh Anh)
    "crossbow_tinh_anh_03": "",  # 🎯 Nỏ Huyết Nguyệt (🔵 Tinh Anh)
    "crossbow_tinh_anh_04": "",  # 🎯 Nỏ Thiên Lang (🔵 Tinh Anh)
    "crossbow_tinh_anh_05": "",  # 🎯 Nỏ Uy Long (🔵 Tinh Anh)
    "crossbow_tinh_anh_06": "",  # 🎯 Nỏ Ám Ảnh (🔵 Tinh Anh)
    "crossbow_tinh_anh_07": "",  # 🎯 Nỏ Thánh Giá (🔵 Tinh Anh)
    "crossbow_tinh_anh_08": "",  # 🎯 Nỏ Hắc Diễm (🔵 Tinh Anh)
    "crossbow_tinh_anh_09": "",  # 🎯 Nỏ Cuồng Phong (🔵 Tinh Anh)
    "crossbow_tinh_anh_10": "",  # 🎯 Nỏ Tinh Anh (🔵 Tinh Anh)
    "crossbow_huyen_thoai": "",  # 🟡 Tử Vong Chính Xác (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_02": "",  # 🟡 Nỏ Vĩnh Cửu (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_03": "",  # 🟡 Nỏ Bất Diệt (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_04": "",  # 🟡 Nỏ Tối Thượng (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_05": "",  # 🟡 Nỏ Hủy Diệt (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_06": "",  # 🟡 Nỏ Cấm Kỵ (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_07": "",  # 🟡 Nỏ Thiên Mệnh (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_08": "",  # 🟡 Nỏ Vô Song (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_09": "",  # 🟡 Nỏ Uy Nghiêm (🟡 Huyền Thoại)
    "crossbow_huyen_thoai_10": "",  # 🟡 Nỏ Tàn Bạo (🟡 Huyền Thoại)

    # --- 🪄 Trượng Phép (Staff) ---
    "staff_khoi_sinh": "",  # 🪄 Trượng Phép Sắt (⚪ Khởi Đầu)
    "staff_khoi_sinh_02": "",  # 🪄 Trượng Phép Đồng (⚪ Khởi Đầu)
    "staff_khoi_sinh_03": "",  # 🪄 Trượng Phép Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "staff_khoi_sinh_04": "",  # 🪄 Trượng Phép Xương (⚪ Khởi Đầu)
    "staff_khoi_sinh_05": "",  # 🪄 Trượng Phép Đá Thô (⚪ Khởi Đầu)
    "staff_khoi_sinh_06": "",  # 🪄 Trượng Phép Da Thú (⚪ Khởi Đầu)
    "staff_khoi_sinh_07": "",  # 🪄 Trượng Phép Gỉ Sét (⚪ Khởi Đầu)
    "staff_khoi_sinh_08": "",  # 🪄 Trượng Phép Học Viên (⚪ Khởi Đầu)
    "staff_khoi_sinh_09": "",  # 🪄 Trượng Phép Tập Sự (⚪ Khởi Đầu)
    "staff_khoi_sinh_10": "",  # 🪄 Trượng Phép Cũ Kỹ (⚪ Khởi Đầu)
    "staff_tinh_luyen": "",  # 🪄 Trượng Phép Thép Tinh Luyện (🟢 Tinh Luyện)
    "staff_tinh_luyen_02": "",  # 🪄 Trượng Phép Bạc (🟢 Tinh Luyện)
    "staff_tinh_luyen_03": "",  # 🪄 Trượng Phép Ngọc Bích (🟢 Tinh Luyện)
    "staff_tinh_luyen_04": "",  # 🪄 Trượng Phép Hắc Thạch (🟢 Tinh Luyện)
    "staff_tinh_luyen_05": "",  # 🪄 Trượng Phép Lôi Văn (🟢 Tinh Luyện)
    "staff_tinh_luyen_06": "",  # 🪄 Trượng Phép Băng Giá (🟢 Tinh Luyện)
    "staff_tinh_luyen_07": "",  # 🪄 Trượng Phép Hoả Diễm (🟢 Tinh Luyện)
    "staff_tinh_luyen_08": "",  # 🪄 Trượng Phép Ánh Trăng (🟢 Tinh Luyện)
    "staff_tinh_luyen_09": "",  # 🪄 Trượng Phép Huyết Ngọc (🟢 Tinh Luyện)
    "staff_tinh_luyen_10": "",  # 🪄 Trượng Phép Song Long (🟢 Tinh Luyện)
    "staff_tinh_anh": "",  # 🪄 Trượng Phép Bạc Nguyệt (🔵 Tinh Anh)
    "staff_tinh_anh_02": "",  # 🪄 Trượng Phép Hoàng Kim (🔵 Tinh Anh)
    "staff_tinh_anh_03": "",  # 🪄 Trượng Phép Huyết Nguyệt (🔵 Tinh Anh)
    "staff_tinh_anh_04": "",  # 🪄 Trượng Phép Thiên Lang (🔵 Tinh Anh)
    "staff_tinh_anh_05": "",  # 🪄 Trượng Phép Uy Long (🔵 Tinh Anh)
    "staff_tinh_anh_06": "",  # 🪄 Trượng Phép Ám Ảnh (🔵 Tinh Anh)
    "staff_tinh_anh_07": "",  # 🪄 Trượng Phép Thánh Giá (🔵 Tinh Anh)
    "staff_tinh_anh_08": "",  # 🪄 Trượng Phép Hắc Diễm (🔵 Tinh Anh)
    "staff_tinh_anh_09": "",  # 🪄 Trượng Phép Cuồng Phong (🔵 Tinh Anh)
    "staff_tinh_anh_10": "",  # 🪄 Trượng Phép Tinh Anh (🔵 Tinh Anh)
    "staff_huyen_thoai": "",  # 🟡 Hỗn Mang Chi Trượng (🟡 Huyền Thoại)
    "staff_huyen_thoai_02": "",  # 🟡 Trượng Phép Vĩnh Cửu (🟡 Huyền Thoại)
    "staff_huyen_thoai_03": "",  # 🟡 Trượng Phép Bất Diệt (🟡 Huyền Thoại)
    "staff_huyen_thoai_04": "",  # 🟡 Trượng Phép Tối Thượng (🟡 Huyền Thoại)
    "staff_huyen_thoai_05": "",  # 🟡 Trượng Phép Hủy Diệt (🟡 Huyền Thoại)
    "staff_huyen_thoai_06": "",  # 🟡 Trượng Phép Cấm Kỵ (🟡 Huyền Thoại)
    "staff_huyen_thoai_07": "",  # 🟡 Trượng Phép Thiên Mệnh (🟡 Huyền Thoại)
    "staff_huyen_thoai_08": "",  # 🟡 Trượng Phép Vô Song (🟡 Huyền Thoại)
    "staff_huyen_thoai_09": "",  # 🟡 Trượng Phép Uy Nghiêm (🟡 Huyền Thoại)
    "staff_huyen_thoai_10": "",  # 🟡 Trượng Phép Tàn Bạo (🟡 Huyền Thoại)

    # --- ✨ Đũa Phép (Wand) ---
    "wand_khoi_sinh": "",  # ✨ Đũa Phép Sắt (⚪ Khởi Đầu)
    "wand_khoi_sinh_02": "",  # ✨ Đũa Phép Đồng (⚪ Khởi Đầu)
    "wand_khoi_sinh_03": "",  # ✨ Đũa Phép Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "wand_khoi_sinh_04": "",  # ✨ Đũa Phép Xương (⚪ Khởi Đầu)
    "wand_khoi_sinh_05": "",  # ✨ Đũa Phép Đá Thô (⚪ Khởi Đầu)
    "wand_khoi_sinh_06": "",  # ✨ Đũa Phép Da Thú (⚪ Khởi Đầu)
    "wand_khoi_sinh_07": "",  # ✨ Đũa Phép Gỉ Sét (⚪ Khởi Đầu)
    "wand_khoi_sinh_08": "",  # ✨ Đũa Phép Học Viên (⚪ Khởi Đầu)
    "wand_khoi_sinh_09": "",  # ✨ Đũa Phép Tập Sự (⚪ Khởi Đầu)
    "wand_khoi_sinh_10": "",  # ✨ Đũa Phép Cũ Kỹ (⚪ Khởi Đầu)
    "wand_tinh_luyen": "",  # ✨ Đũa Phép Thép Tinh Luyện (🟢 Tinh Luyện)
    "wand_tinh_luyen_02": "",  # ✨ Đũa Phép Bạc (🟢 Tinh Luyện)
    "wand_tinh_luyen_03": "",  # ✨ Đũa Phép Ngọc Bích (🟢 Tinh Luyện)
    "wand_tinh_luyen_04": "",  # ✨ Đũa Phép Hắc Thạch (🟢 Tinh Luyện)
    "wand_tinh_luyen_05": "",  # ✨ Đũa Phép Lôi Văn (🟢 Tinh Luyện)
    "wand_tinh_luyen_06": "",  # ✨ Đũa Phép Băng Giá (🟢 Tinh Luyện)
    "wand_tinh_luyen_07": "",  # ✨ Đũa Phép Hoả Diễm (🟢 Tinh Luyện)
    "wand_tinh_luyen_08": "",  # ✨ Đũa Phép Ánh Trăng (🟢 Tinh Luyện)
    "wand_tinh_luyen_09": "",  # ✨ Đũa Phép Huyết Ngọc (🟢 Tinh Luyện)
    "wand_tinh_luyen_10": "",  # ✨ Đũa Phép Song Long (🟢 Tinh Luyện)
    "wand_tinh_anh": "",  # ✨ Đũa Phép Bạc Nguyệt (🔵 Tinh Anh)
    "wand_tinh_anh_02": "",  # ✨ Đũa Phép Hoàng Kim (🔵 Tinh Anh)
    "wand_tinh_anh_03": "",  # ✨ Đũa Phép Huyết Nguyệt (🔵 Tinh Anh)
    "wand_tinh_anh_04": "",  # ✨ Đũa Phép Thiên Lang (🔵 Tinh Anh)
    "wand_tinh_anh_05": "",  # ✨ Đũa Phép Uy Long (🔵 Tinh Anh)
    "wand_tinh_anh_06": "",  # ✨ Đũa Phép Ám Ảnh (🔵 Tinh Anh)
    "wand_tinh_anh_07": "",  # ✨ Đũa Phép Thánh Giá (🔵 Tinh Anh)
    "wand_tinh_anh_08": "",  # ✨ Đũa Phép Hắc Diễm (🔵 Tinh Anh)
    "wand_tinh_anh_09": "",  # ✨ Đũa Phép Cuồng Phong (🔵 Tinh Anh)
    "wand_tinh_anh_10": "",  # ✨ Đũa Phép Tinh Anh (🔵 Tinh Anh)
    "wand_huyen_thoai": "",  # 🟡 Tinh Vân Khởi Nguyên (🟡 Huyền Thoại)
    "wand_huyen_thoai_02": "",  # 🟡 Đũa Phép Vĩnh Cửu (🟡 Huyền Thoại)
    "wand_huyen_thoai_03": "",  # 🟡 Đũa Phép Bất Diệt (🟡 Huyền Thoại)
    "wand_huyen_thoai_04": "",  # 🟡 Đũa Phép Tối Thượng (🟡 Huyền Thoại)
    "wand_huyen_thoai_05": "",  # 🟡 Đũa Phép Hủy Diệt (🟡 Huyền Thoại)
    "wand_huyen_thoai_06": "",  # 🟡 Đũa Phép Cấm Kỵ (🟡 Huyền Thoại)
    "wand_huyen_thoai_07": "",  # 🟡 Đũa Phép Thiên Mệnh (🟡 Huyền Thoại)
    "wand_huyen_thoai_08": "",  # 🟡 Đũa Phép Vô Song (🟡 Huyền Thoại)
    "wand_huyen_thoai_09": "",  # 🟡 Đũa Phép Uy Nghiêm (🟡 Huyền Thoại)
    "wand_huyen_thoai_10": "",  # 🟡 Đũa Phép Tàn Bạo (🟡 Huyền Thoại)

    # --- 📖 Sách Phép (Grimoire) ---
    "grimoire_khoi_sinh": "",  # 📖 Sách Phép Sắt (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_02": "",  # 📖 Sách Phép Đồng (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_03": "",  # 📖 Sách Phép Gỗ Bọc Sắt (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_04": "",  # 📖 Sách Phép Xương (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_05": "",  # 📖 Sách Phép Đá Thô (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_06": "",  # 📖 Sách Phép Da Thú (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_07": "",  # 📖 Sách Phép Gỉ Sét (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_08": "",  # 📖 Sách Phép Học Viên (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_09": "",  # 📖 Sách Phép Tập Sự (⚪ Khởi Đầu)
    "grimoire_khoi_sinh_10": "",  # 📖 Sách Phép Cũ Kỹ (⚪ Khởi Đầu)
    "grimoire_tinh_luyen": "",  # 📖 Sách Phép Thép Tinh Luyện (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_02": "",  # 📖 Sách Phép Bạc (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_03": "",  # 📖 Sách Phép Ngọc Bích (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_04": "",  # 📖 Sách Phép Hắc Thạch (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_05": "",  # 📖 Sách Phép Lôi Văn (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_06": "",  # 📖 Sách Phép Băng Giá (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_07": "",  # 📖 Sách Phép Hoả Diễm (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_08": "",  # 📖 Sách Phép Ánh Trăng (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_09": "",  # 📖 Sách Phép Huyết Ngọc (🟢 Tinh Luyện)
    "grimoire_tinh_luyen_10": "",  # 📖 Sách Phép Song Long (🟢 Tinh Luyện)
    "grimoire_tinh_anh": "",  # 📖 Sách Phép Bạc Nguyệt (🔵 Tinh Anh)
    "grimoire_tinh_anh_02": "",  # 📖 Sách Phép Hoàng Kim (🔵 Tinh Anh)
    "grimoire_tinh_anh_03": "",  # 📖 Sách Phép Huyết Nguyệt (🔵 Tinh Anh)
    "grimoire_tinh_anh_04": "",  # 📖 Sách Phép Thiên Lang (🔵 Tinh Anh)
    "grimoire_tinh_anh_05": "",  # 📖 Sách Phép Uy Long (🔵 Tinh Anh)
    "grimoire_tinh_anh_06": "",  # 📖 Sách Phép Ám Ảnh (🔵 Tinh Anh)
    "grimoire_tinh_anh_07": "",  # 📖 Sách Phép Thánh Giá (🔵 Tinh Anh)
    "grimoire_tinh_anh_08": "",  # 📖 Sách Phép Hắc Diễm (🔵 Tinh Anh)
    "grimoire_tinh_anh_09": "",  # 📖 Sách Phép Cuồng Phong (🔵 Tinh Anh)
    "grimoire_tinh_anh_10": "",  # 📖 Sách Phép Tinh Anh (🔵 Tinh Anh)
    "grimoire_huyen_thoai": "",  # 🟡 Chân Lý Thất Truyền (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_02": "",  # 🟡 Sách Phép Vĩnh Cửu (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_03": "",  # 🟡 Sách Phép Bất Diệt (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_04": "",  # 🟡 Sách Phép Tối Thượng (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_05": "",  # 🟡 Sách Phép Hủy Diệt (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_06": "",  # 🟡 Sách Phép Cấm Kỵ (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_07": "",  # 🟡 Sách Phép Thiên Mệnh (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_08": "",  # 🟡 Sách Phép Vô Song (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_09": "",  # 🟡 Sách Phép Uy Nghiêm (🟡 Huyền Thoại)
    "grimoire_huyen_thoai_10": "",  # 🟡 Sách Phép Tàn Bạo (🟡 Huyền Thoại)
}


def get_weapon_class_image(class_key: str) -> str | None:
    url = WEAPON_CLASS_IMAGES.get(class_key)
    return url or None


def missing_weapon_images() -> dict[str, list[str]]:
    """[Tiện ích] Kiểm tra tiến độ dán ảnh — trả về:
        {"class_fallback_missing": [...class_key CHƯA có ảnh dự phòng...],
         "item_missing_final": [...item_key VẪN không có ảnh nào sau khi gộp override
             + ảnh dự phòng trường phái...]}"""
    return {
        "class_fallback_missing": [k for k in WEAPON_CLASS_KEYS if not WEAPON_CLASS_IMAGES.get(k)],
        "item_missing_final": [k for k in WEAPONS if not WEAPONS[k].get("image_url")],
    }


def wiki_verified_pending_image_keys() -> list[str]:
    """[Tiện ích] Đúng các item_key trong khung 88 slot của WEAPON_ITEM_IMAGE_OVERRIDES
    (is_wiki_verified=True) mà VẪN còn để trống ("") — chưa được dán link ảnh thật từ
    Fandom. Giữ NGUYÊN thứ tự khai báo trong dict (đã gom theo trường phái/Cấp Bậc) để
    dễ dò tiếp từ chỗ đang dở. Danh sách rỗng nghĩa là đã dán ĐỦ cả 78 món."""
    return [k for k, v in WEAPON_ITEM_IMAGE_OVERRIDES.items() if not v]


def pending_image_keys() -> list[str]:
    """[Tiện ích] TOÀN BỘ item_key (MỌI món trong WEAPONS, không riêng gì wiki-
    verified — khác wiki_verified_pending_image_keys() ở trên) hiện CHƯA có ảnh riêng
    trong WEAPON_ITEM_IMAGE_OVERRIDES (key không tồn tại HOẶC còn để trống "").
    Giữ nguyên thứ tự khai báo trong WEAPONS (theo lớp -> Cấp Bậc -> thứ tự tên) để
    dễ dò tiếp từ chỗ đang dở. Danh sách rỗng nghĩa là MỌI món (kể cả tên tự sinh)
    đã có ảnh riêng — không còn món nào phải dùng ảnh dự phòng của lớp nữa."""
    return [k for k in WEAPONS if not WEAPON_ITEM_IMAGE_OVERRIDES.get(k)]


# ===================================================================
# 🎚️ 4 CẤP BẬC — base_damage giờ neo theo ĐÚNG SỐ LIỆU THẬT của SwordBurst 2 (xem
# cảnh báo dài ở docstring đầu file) THAY VÌ thang nội bộ ước lượng cũ (5/14/32/60).
# shop_price/sellable/drop_weight GIỮ NGUYÊN — chỉ đổi base_damage.
# ===================================================================
WEAPON_TIERS: dict[str, dict] = {
    "khoi_sinh": {
        "display_name": "⚪ Khởi Đầu",  # = "Common"
        # ✅ VERIFIED — neo ĐÚNG theo Rusty Longsword (Common lvl 10): "deals 21
        # damage" (swordburst2.fandom.com/wiki/Rusty_Longsword) — chính món đang giữ
        # key "longsword_khoi_sinh" ở bot này.
        "base_damage": 21,
        "shop_price": 80,
        "sellable": True,
        "drop_weight": 60,
    },
    "tinh_luyen": {
        "display_name": "🟢 Tinh Luyện",  # ~ "Uncommon"
        # ⚠️ Wiki không có 1 con số Uncommon chuẩn duy nhất (mỗi item/floor 1 mức) —
        # ước lượng theo ĐÚNG bậc độ lớn Uncommon thật của game gốc (dải trăm thấp).
        "base_damage": 180,
        "shop_price": 350,
        "sellable": True,
        "drop_weight": 28,
    },
    "tinh_anh": {
        "display_name": "🔵 Tinh Anh",  # ~ "Rare"
        # ⚠️ Neo theo bậc độ lớn Rare thật (dải trăm cao -> nghìn thấp) — corroborated
        # bởi swordburst2.fandom.com/wiki/Rusty_Spear (1 bản Rare cũ: "2,050 damage
        # clean, 3,280 when maxed"), lấy mức GIỮA dải làm base "clean" (+0).
        "base_damage": 900,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 10,
    },
    "huyen_thoai": {
        "display_name": "🟡 Huyền Thoại",  # ~ "Legendary"
        # ⚠️ Neo theo bậc độ lớn Legendary thật (nghìn) — cao nhất game, đúng tinh
        # thần "Legendary is a group of weapons with the highest performance in-game,
        # excluding burst grade" (en.namu.wiki/w/Swordburst_2/아이템).
        "base_damage": 2800,
        "shop_price": None,
        "sellable": False,
        "drop_weight": 2,
    },
}

WEAPON_TIER_KEYS: list[str] = ["khoi_sinh", "tinh_luyen", "tinh_anh", "huyen_thoai"]

# ===================================================================
# ⚖️ HỆ SỐ CÂN BẰNG THEO TRƯỜNG PHÁI — KHÔNG đổi so với v1.
# ===================================================================
CLASS_DAMAGE_MULT: dict[str, float] = {
    "longsword": 1.00, "greatsword": 1.25, "katana": 1.10, "rapier": 0.90,
    "spear": 1.15, "scythe": 1.20,
    "hammer": 1.40, "axe": 1.20, "dagger": 0.75, "fan": 0.85, "disc": 0.95,
    "pillar": 1.50, "fist": 0.80, "bow": 1.00, "crossbow": 1.10,
    "staff": 0.60, "wand": 0.55, "grimoire": 0.65,
}

CLASS_CRIT_PERCENT: dict[str, int] = {
    "longsword": 12, "greatsword": 18, "katana": 15, "rapier": 15,
    "spear": 10, "scythe": 20,
    "hammer": 6, "axe": 14, "dagger": 26, "fan": 16, "disc": 20,
    "pillar": 4, "fist": 22, "bow": 15, "crossbow": 11,
    "staff": 8, "wand": 10, "grimoire": 6,
}

# ===================================================================
# 🗡️ ATK_PROC_EFFECTS — "dấu ấn" riêng của TỪNG trường phái áp cho ĐÁNH THƯỜNG
# (!atk), KHÁC HOÀN TOÀN với "special_effects" của Skill Vũ Khí/Cá Nhân (data/
# weapon_skills.py, data/personal_skills.py) — vốn CHỈ chạy khi thi triển /kynang
# (tốn Stamina/Mana + yêu cầu Thông Thạo). Đây là quyết định CÂN BẰNG có rủi ro CỐ
# Ý (đã thảo luận với người dùng): Đánh Thường giờ CŨNG có thể proc 1 hiệu ứng nhẹ,
# KHÔNG giới hạn số lần dùng/lượt, nhưng biên độ (chance/turns/ticks/bonus) CỐ Ý
# thấp hơn hẳn bản Skill cùng loại để không xoá lý do tồn tại của /kynang.
#
# Đọc bởi core/equipment.py::roll_atk_proc() — hàm đó CHỈ roll (không tự áp), 3 nơi
# gọi (core/personal_skill_duel.py::do_attack() [PvP], core/duel_dummy.py::
# resolve_attack_on_dummy() [Ma Nộm], core/babel_tower.py::resolve_player_hit_on_mob()
# [quái Tháp Zenith/Đợt Tràn]) tự áp hiệu ứng phù hợp với state mà mục tiêu đó CÓ:
#   - PvP (người chơi thật): áp ĐÚNG effect gốc (arm_stun/arm_blind/add_dot/
#     pierce_block khi resolve đòn).
#   - Ma Nộm/quái: KHÔNG có Thế Thủ/Né/Mù/DoT như người chơi -> "dot"/"blind_debuff"/
#     "pierce_block" tự quy đổi thành 1 khoản chip damage tức thời nhỏ (không dựng
#     thêm state riêng cho mục tiêu ephemeral); "stun_action" lên quái Tháp Zenith
#     TÁI DÙNG set_mob_frozen() có sẵn (mất đúng 1 lượt phản công kế tiếp), lên Ma
#     Nộm (không hề "hành động" nên stun vô nghĩa) cũng rơi về chip damage.
#
# "type" hỗ trợ:
#   - "pierce_block"   : {"chance"} — Thế Thủ của mục tiêu (nếu có) KHÔNG cản được.
#   - "stun_action"     : {"chance", "turns"} — mất `turns` lượt hành động kế tiếp.
#   - "blind_debuff"    : {"chance", "value"} — trừ thẳng vào tỉ lệ Né kế tiếp.
#   - "dot"             : {"chance", "ticks"} — rỉ máu thêm `ticks` lượt sau đòn.
#   - "chip_damage"     : {"chance", "percent"} — cộng thêm đúng `percent` x trần/
#     max_hp mục tiêu ngay lập tức, không điều kiện gì khác.
#   - "execute_low_hp"  : {"threshold", "bonus"} — KHÔNG có "chance" (LUÔN được xét,
#     chỉ có tác dụng NẾU %HP hiện tại của mục tiêu <= threshold, cộng thêm `bonus`
#     vào % sát thương của ĐÚNG đòn đó).
# ===================================================================
ATK_PROC_EFFECTS: dict[str, dict] = {
    "longsword":  {"type": "pierce_block", "chance": 0.10},
    "greatsword": {"type": "stun_action", "chance": 0.06, "turns": 1},
    "katana":     {"type": "dot", "chance": 0.12, "ticks": 2},
    "rapier":     {"type": "dot", "chance": 0.10, "ticks": 2},
    "spear":      {"type": "pierce_block", "chance": 0.14},
    "scythe":     {"type": "execute_low_hp", "threshold": 0.20, "bonus": 0.15},
    "hammer":     {"type": "stun_action", "chance": 0.08, "turns": 1},
    "axe":        {"type": "dot", "chance": 0.12, "ticks": 2},
    "dagger":     {"type": "dot", "chance": 0.16, "ticks": 2},
    "fan":        {"type": "blind_debuff", "chance": 0.10, "value": 0.15},
    "disc":       {"type": "chip_damage", "chance": 0.12, "percent": 0.01},
    "pillar":     {"type": "stun_action", "chance": 0.10, "turns": 1},
    "fist":       {"type": "chip_damage", "chance": 0.12, "percent": 0.01},
    "bow":        {"type": "pierce_block", "chance": 0.10},
    "crossbow":   {"type": "execute_low_hp", "threshold": 0.25, "bonus": 0.15},
    "staff":      {"type": "dot", "chance": 0.10, "ticks": 2},
    "wand":       {"type": "blind_debuff", "chance": 0.10, "value": 0.15},
    "grimoire":   {"type": "dot", "chance": 0.10, "ticks": 2},
}

# %max_hp/trần dùng làm khoản "chip damage" QUY ĐỔI cho mục tiêu KHÔNG có state
# Thủ/Né/Mù/DoT (Ma Nộm, quái Tháp Zenith) khi 1 proc thuộc loại "dot"/"blind_debuff"/
# "pierce_block" trúng — xem docstring ATK_PROC_EFFECTS ở trên.
ATK_PROC_FALLBACK_CHIP_PERCENT = 0.02


def get_atk_proc_effect(class_key: str) -> dict | None:
    """Data thô của proc trường phái `class_key`, None nếu lớp đó chưa khai (không
    nên xảy ra với 18 lớp hiện có, an toàn cho lớp mới thêm sau mà quên khai báo)."""
    return ATK_PROC_EFFECTS.get(class_key)


# ===================================================================
# ✅ TÊN THẬT — trích từ swordburst2.fandom.com (Category:Common, chỉ có tên, KHÔNG
# có stat) + en.namu.wiki/w/Swordburst%202/아이템 (trang /Uncommon, /Rare, /Legendary
# — CÓ bảng level/base attack power thật, đã SẮP đúng thứ tự level tăng dần ở đây).
# Danh sách RỖNG/không có key = KHÔNG tra được data thật cho đúng (class, tier) đó
# trong lần tra này (xem docstring đầu file lý do, đặc biệt Scythe/Spear) — phần đó
# rơi về nhóm 2 (tự sinh) ở _build_class_tier_items().
# ===================================================================
REAL_WIKI_NAMES: dict[tuple[str, str], list[str]] = {
    # --- Longsword ---
    # ⚠️ "Rusty Longsword" CỐ Ý đứng ĐẦU (giữ đúng key cũ "longsword_khoi_sinh" —
    # xem docstring "TƯƠNG THÍCH NGƯỢC KEY" đầu file) dù level thật (10) KHÔNG phải
    # thấp nhất trong 3 món — "Steel Longsword" (lvl 1, khởi đầu Novice Shop) và
    # "Ruined Longsword" (lvl 7, rơi từ Earthen Boar) mới xác minh thêm ở lần tra
    # sau (swordburst2.fandom.com, riêng từng trang) phải xếp SAU để không đổi key
    # của người chơi cũ.
    ("longsword", "khoi_sinh"): ["Rusty Longsword", "Steel Longsword", "Ruined Longsword"],
    ("longsword", "tinh_luyen"): [
        "Blade of Grass", "Skyprince", "Vindicator", "Star Duster", "Anduril",
        "Elfie Blade", "Golden Blade", "GloomShroom Blade", "Dawnbreaker",
        "Endarkener", "Final Wish", "Gladius", "Mercurius", "Energy Blade (Purple)",
    ],
    ("longsword", "tinh_anh"): [
        "Frost Bite", "Eterna", "Sandstorm", "Azurite Longsword", "Breeze",
        "Council", "Divine Inferno", "Chaos Blade", "Solaris", "Mystic Gemblade",
        "King's Legacy",
    ],
    ("longsword", "huyen_thoai"): [
        "Sand Aerosal", "Suspension", "Life's Limit", "Retribution", "Oathkeeper",
    ],

    # --- Greatsword (Steel/Ruined MỚI xác minh, xem ghi chú Longsword ở trên) ---
    ("greatsword", "khoi_sinh"): ["Rusty Greatsword", "Steel Greatsword", "Ruined Greatsword"],
    ("greatsword", "tinh_anh"): [
        "Emerald Strike", "Sunray Buster", "Trinity", "Oculus", "Rigormortis",
        "Vorpal Blade", "Dark Star", "God Module",
    ],
    ("greatsword", "huyen_thoai"): ["Durendal", "Hellreaver", "Faithkeeper", "Ragnarok"],

    # --- Katana (Steel/Ruined MỚI xác minh, xem ghi chú Longsword ở trên — "Ruined
    # Katana" tra được QUA Category:Common/Category:F1 fandom.com, CÙNG nhóm "Ruined
    # Longsword/Greatsword/Rapier" lvl 7, nhưng KHÔNG tìm được trang riêng ghi rõ
    # crit%/damage như 3 món kia trong lần tra này — độ tin cậy thấp hơn 1 bậc,
    # NHƯNG vẫn là tên THẬT có trong game, không phải tự đặt) ---
    ("katana", "khoi_sinh"): ["Rusty Katana", "Steel Katana", "Ruined Katana"],
    ("katana", "tinh_anh"): [
        "Fiery Sabre", "Scarlet Katana", "Shadow's Edge", "Shadowfang", "Reikoro",
        "Insomnia", "Cursed Cleaver", "Lich Blade",
    ],
    ("katana", "huyen_thoai"): [
        "Valikaze", "Orenmir", "Oblivion", "Soulrender", "Kusanagi", "Worldslayer",
    ],

    # --- Rapier (Steel/Ruined MỚI xác minh, xem ghi chú Longsword ở trên) ---
    ("rapier", "khoi_sinh"): ["Rusty Rapier", "Steel Rapier", "Ruined Rapier"],
    ("rapier", "tinh_anh"): [
        "Lazarus", "Salvaje", "Venom Etcher", "Radiance", "Conqueror",
        "Shatterthorn", "Ravenmourne", "Lightbringer", "Angel's Tears", "Portalripper",
    ],
    ("rapier", "huyen_thoai"): ["Requiem", "Destiny's Song", "Endless Light"],

    # --- Spear (rất ít data thật — game gốc gộp Spear chung Rapier 1 thời gian dài;
    # đã tra thêm Category:Common lần này, KHÔNG tìm thấy "Steel Spear"/"Ruined Spear"
    # nào — 2 món dưới đây vẫn là TOÀN BỘ data Common thật hiện có) ---
    ("spear", "khoi_sinh"): ["Rusty Spear", "Photon Spear"],
    ("spear", "tinh_anh"): ["Festive Pike"],

    # --- Scythe (⚠️ trong game gốc CHỈ tồn tại ở rarity Legendary, xem docstring —
    # đã tra thêm Category:Common lần này, KHÔNG tìm thấy Scythe Common nào, khớp
    # đúng khẳng định của wiki) ---
    ("scythe", "huyen_thoai"): ["Cataclysm", "Misery's End"],

    # --- 🔨 Hammer (⚠️ TRƯỜNG HỢP ĐẶC BIỆT) — Hammer LÀ 1 lớp vũ khí THẬT của
    # SwordBurst 2 (xác minh 2 món Legendary bên dưới trên fandom), NHƯNG trong bot nó
    # đã được xếp sẵn vào nhóm "12 trường phái tự chế" với tên Việt hoá từ v1. Để
    # KHÔNG phá key cũ của người chơi đã sở hữu, "Sấm Rền Đại Địa"
    # (CUSTOM_CLASS_LEGENDARY_ANCHOR) VẪN giữ nguyên vị trí ĐẦU (= key
    # "hammer_huyen_thoai"), 2 tên THẬT chỉ nối THÊM vào sau -> hammer trở thành lớp
    # DUY NHẤT trộn cả tên Việt hoá lẫn tên thật, đây là CỐ Ý, không phải lỗi.
    # 3 Cấp Bậc còn lại của hammer KHÔNG có data thật -> vẫn tự sinh tên Việt hoá.
    ("hammer", "huyen_thoai"): ["Sấm Rền Đại Địa", "Flame Hammer", "Lightning Hammer"],
}

# ===================================================================
# ⚠️ TỰ SINH — ghép [tính từ] + [danh từ trường phái], dùng để LẤP ĐẦY cho tới
# TARGET_ITEMS_PER_TIER món/Cấp Bậc ở MỌI (class, tier) chưa đủ data thật ở trên
# (bao gồm TOÀN BỘ 12 trường phái mới, KHÔNG tồn tại trong SwordBurst 2).
# ===================================================================
TARGET_ITEMS_PER_TIER = 10

ENGLISH_GENERATED_ADJ: dict[str, list[str]] = {
    "khoi_sinh": ["Novice", "Iron", "Worn", "Copper", "Cracked", "Bronze", "Chipped", "Tarnished", "Dull", "Bent"],
    "tinh_luyen": ["Gleaming", "Honed", "Polished", "Warded", "Runed", "Quick", "Sturdy", "Keen", "Bright", "Balanced"],
    "tinh_anh": ["Storm", "Ember", "Frost", "Shadow", "Wraith", "Astral", "Void", "Crimson", "Nova", "Eclipse"],
    "huyen_thoai": ["Doombringer", "Worldsplitter", "Godslayer", "Starforged", "Oblivionward", "Eternum", "Abyssal", "Sovereign", "Apex", "Genesis"],
}

VIETNAMESE_GENERATED_ADJ: dict[str, list[str]] = {
    "khoi_sinh": ["Sắt", "Đồng", "Gỗ Bọc Sắt", "Xương", "Đá Thô", "Da Thú", "Gỉ Sét", "Học Viên", "Tập Sự", "Cũ Kỹ"],
    "tinh_luyen": ["Thép Tinh Luyện", "Bạc", "Ngọc Bích", "Hắc Thạch", "Lôi Văn", "Băng Giá", "Hoả Diễm", "Ánh Trăng", "Huyết Ngọc", "Song Long"],
    "tinh_anh": ["Bạc Nguyệt", "Hoàng Kim", "Huyết Nguyệt", "Thiên Lang", "Uy Long", "Ám Ảnh", "Thánh Giá", "Hắc Diễm", "Cuồng Phong", "Tinh Anh"],
    "huyen_thoai": ["Vĩnh Cửu", "Bất Diệt", "Tối Thượng", "Hủy Diệt", "Cấm Kỵ", "Thiên Mệnh", "Vô Song", "Uy Nghiêm", "Tàn Bạo", "Thần Thánh"],
}

# Tên riêng (flavor, KHÔNG phải IP thật) cho món Huyền Thoại ĐẦU TIÊN của MỖI trường
# phái Việt hoá (12 lớp mới) — giữ NGUYÊN từ v1 để key "<class>_huyen_thoai" cũ hiển
# thị tên KHÔNG đổi cho người chơi đã sở hữu từ trước.
CUSTOM_CLASS_LEGENDARY_ANCHOR: dict[str, str] = {
    "hammer": "Sấm Rền Đại Địa", "axe": "Bổ Sơn Phá Nhạc",
    "dagger": "Bóng Đêm Câm Lặng", "fan": "Cuồng Phong Thiên Vũ",
    "disc": "Luân Hồi Bất Diệt", "pillar": "Trụ Chống Trời",
    "fist": "Bạo Long Song Quyền", "bow": "Tinh Thất Truy Nguyệt",
    "crossbow": "Tử Vong Chính Xác", "staff": "Hỗn Mang Chi Trượng",
    "wand": "Tinh Vân Khởi Nguyên", "grimoire": "Chân Lý Thất Truyền",
}

# ===================================================================
# 🔒 LEVEL YÊU CẦU ĐỂ TRANG BỊ (mirror cơ chế "item level" thật của SwordBurst 2 —
# mỗi món trên wiki đều ghi 1 Level tối thiểu, KHÔNG phải cứ mua/nhặt được là dùng ngay)
# ===================================================================
# ⚠️ KHÔNG dùng THẲNG con số Level thật của wiki (1 ~ 150+): Level trong bot này thuộc
# 1 thang HOÀN TOÀN KHÁC (core/user_level.py — XP_BASE=100, +50 XP/Level, người chơi
# thật hiện tại đang ở Level 2-7). Bê nguyên "Scythe cần Level 100+" sẽ khoá sạch mọi
# thứ, vô nghĩa. Thay vào đó: giữ ĐÚNG TRẬT TỰ TƯƠNG ĐỐI của wiki (Cấp Bậc cao hơn =
# cần Level cao hơn; trong CÙNG Cấp Bậc, món đứng sau trong REAL_WIKI_NAMES = item
# level thật cao hơn = cần Level cao hơn) rồi NÉN xuống đúng thang Level của bot.
#
#   level_req = base + round(vị_trí_tương_đối_trong_Cấp_Bậc * spread)
#
# Kết quả: Khởi Sinh 1-4 · Tinh Luyện 5-10 · Tinh Anh 12-20 · Huyền Thoại 22-35.
# Muốn nới/siết toàn hệ: chỉnh DUY NHẤT bảng dưới đây, KHÔNG cần đụng gì khác.
TIER_LEVEL_REQ: dict[str, dict[str, int]] = {
    "khoi_sinh": {"base": 1, "spread": 3},
    "tinh_luyen": {"base": 5, "spread": 5},
    "tinh_anh": {"base": 12, "spread": 8},
    "huyen_thoai": {"base": 22, "spread": 13},
}


def _level_req(tier_key: str, index: int, total: int) -> int:
    cfg = TIER_LEVEL_REQ[tier_key]
    if total <= 1:
        return cfg["base"]
    return cfg["base"] + round(index / (total - 1) * cfg["spread"])


ITEM_VARIANCE_SPREAD = 0.30  # dải biến thiên dmg trong CÙNG 1 Cấp Bậc — xem docstring đầu file.


def _item_multiplier(index: int, total: int) -> float:
    if total <= 1:
        return 1.0
    frac = index / (total - 1)
    return 1.0 + (frac - 0.5) * ITEM_VARIANCE_SPREAD


# ⚠️ Số tên ĐỨNG ĐẦU trong REAL_WIKI_NAMES[(class, tier)] thực ra KHÔNG phải tên thật
# từ wiki — hiện chỉ có đúng 1 trường hợp: ("hammer","huyen_thoai") mở đầu bằng
# "Sấm Rền Đại Địa" (tên Việt hoá cũ, GIỮ NGUYÊN vị trí đầu để không phá key
# "hammer_huyen_thoai" của người chơi đã sở hữu — xem ghi chú tại REAL_WIKI_NAMES).
# Nếu KHÔNG khai ở đây, món đó sẽ bị gắn nhầm is_wiki_verified=True và lọt vào khung
# dán ảnh Fandom dù nó không hề có trang wiki nào.
NON_WIKI_LEADING_NAMES: dict[tuple[str, str], int] = {
    ("hammer", "huyen_thoai"): 1,
}


def _build_name_list(class_key: str, tier_key: str) -> tuple[list[str], list[bool]]:
    """Trả về (danh_sách_tên, cờ_wiki_verified_theo_TỪNG_index).

    Trước đây hàm này trả về 1 SỐ ĐẾM ("N tên đầu là thật") — đã đổi sang list cờ vì
    giả định "tên thật luôn đứng đầu" KHÔNG còn đúng sau khi hammer phải giữ 1 tên
    Việt hoá ở vị trí 0 (xem NON_WIKI_LEADING_NAMES ngay trên)."""
    real_names = REAL_WIKI_NAMES.get((class_key, tier_key), [])
    names = list(real_names)
    is_english = class_key in ENGLISH_STYLE_CLASSES

    skip = NON_WIKI_LEADING_NAMES.get((class_key, tier_key), 0)
    flags = [i >= skip for i in range(len(names))]

    if tier_key == "huyen_thoai" and not is_english and not names:
        names.append(CUSTOM_CLASS_LEGENDARY_ANCHOR[class_key])
        flags.append(False)

    adj_pool = (ENGLISH_GENERATED_ADJ if is_english else VIETNAMESE_GENERATED_ADJ)[tier_key]
    noun = _en_noun(class_key) if is_english else _vi_noun(class_key)
    i = 0
    while len(names) < TARGET_ITEMS_PER_TIER:
        adj = adj_pool[i % len(adj_pool)]
        candidate = f"{adj} {noun}" if is_english else f"{noun} {adj}"
        if candidate not in names:
            names.append(candidate)
            flags.append(False)   # tên TỰ SINH — không bao giờ là wiki-verified.
        i += 1

    return names, flags


# ===================================================================
# 🗡️ DANH SÁCH VŨ KHÍ THẬT — build ĐỘNG từ REAL_WIKI_NAMES + tự sinh, KHÔNG viết tay
# 720 dòng. item_key = "<class>_<tier>" cho món ĐẦU TIÊN (tương thích ngược, xem
# docstring đầu file), "<class>_<tier>_<02..N>" cho các món tiếp theo.
# ===================================================================
WEAPONS: dict[str, dict] = {}
for _cls_key, _cls in WEAPON_CLASSES.items():
    _emoji_str = _emoji(_cls_key)
    for _tier_key in WEAPON_TIER_KEYS:
        _tier = WEAPON_TIERS[_tier_key]
        _names, _verified_flags = _build_name_list(_cls_key, _tier_key)
        _n = len(_names)
        _per_item_weight = _tier["drop_weight"] / _n
        for _idx, _raw_name in enumerate(_names):
            _item_key = f"{_cls_key}_{_tier_key}" if _idx == 0 else f"{_cls_key}_{_tier_key}_{_idx + 1:02d}"
            _mult = _item_multiplier(_idx, _n)
            _display_name = f"🟡 {_raw_name}" if _tier_key == "huyen_thoai" else f"{_emoji_str} {_raw_name}"
            WEAPONS[_item_key] = {
                "name": _display_name,
                "kind": "weapon",
                "class_key": _cls_key,
                "tier": _tier_key,
                "tier_display": _tier["display_name"],
                "damage": max(1, round(_tier["base_damage"] * CLASS_DAMAGE_MULT[_cls_key] * _mult)),
                "crit_percent": CLASS_CRIT_PERCENT[_cls_key],
                "shop_price": _tier["shop_price"],
                "sellable": _tier["sellable"],
                "drop_weight": _per_item_weight,
                "is_wiki_verified": _verified_flags[_idx],
                "level_req": _level_req(_tier_key, _idx, _n),
                "image_url": WEAPON_ITEM_IMAGE_OVERRIDES.get(_item_key) or get_weapon_class_image(_cls_key),
            }


# ===================================================================
# 🗡️🗡️ SPECIAL_WEAPONS — vũ khí ĐẶC BIỆT khai báo THỦ CÔNG (dmg cố định, KHÔNG qua công
# thức tier x CLASS_DAMAGE_MULT x biến thiên) — hiện là cặp song kiếm của Kirito (ALO).
#
# 🔑 Dùng key RIÊNG ("<class>_<tier>_<tên>") thay vì chèn vào REAL_WIKI_NAMES — chèn ở đó
# sẽ làm các tên tự sinh bị đẩy lùi và key `longsword_huyen_thoai_06..10` ĐỔI NGHĨA (ai
# đang giữ món cũ sẽ bị đổi sang món khác). Key riêng = KHÔNG đụng dữ liệu người chơi.
#
# ⚖️ "damage" là số tự đặt, nằm XEN GIỮA nhóm Huyền Thoại 3k+ hiện có (71 món từ 3029 tới
# ~4830; Longsword thường cao nhất 3220) — đổi thẳng 2 con số dưới đây nếu muốn cân lại.
# Cặp này cầm cùng lúc (Tay Chính + Tay Phụ, xem core/equipment.py::equip(weapon_slot=)) sẽ
# cộng dồn ≈ x2 dmg.
#
# 📦 "drop_weight": 0.2 = bằng đúng 1 món Huyền Thoại thường (2 / 10 tên) trong bảng rơi
# chung (roll_equipment_drop). Muốn KHÔNG rơi ngẫu nhiên (chỉ Admin/nhiệm vụ cấp) -> đặt 0.
# ===================================================================
SPECIAL_WEAPONS: dict[str, dict] = {
    "longsword_huyen_thoai_elucidator": {
        "raw_name": "Elucidator", "class_key": "longsword", "tier": "huyen_thoai",
        "damage": 3300, "level_req": 35, "drop_weight": 0.2,
    },
    "longsword_huyen_thoai_dark_repulser": {
        "raw_name": "Dark Repulser", "class_key": "longsword", "tier": "huyen_thoai",
        "damage": 3250, "level_req": 35, "drop_weight": 0.2,
    },
    # 🪄 Quà đánh dấu cột mốc "phép sơ cấp đầu tiên" của Con Đường Ma Thuật (data/magic_path.py::STAFF_GIFT_ITEM).
    # Thầy tự tay làm tặng (lễ thường hoặc lễ bù) — KHÔNG rơi ngẫu nhiên (drop_weight 0), không bán (sellable False
    # do vòng dựng bên dưới). Chỉ nhỉnh hơn Trượng Khởi Đầu thường (11–14) một chút: là biểu tượng, không phải bước nhảy sức mạnh.
    "staff_khoi_sinh_hoc_tro_dinh_da": {
        "raw_name": "Trượng Phép Nhỏ Đính Đá", "class_key": "staff", "tier": "khoi_sinh",
        "damage": 16, "level_req": 1, "drop_weight": 0,
    },
}

for _sp_key, _sp in SPECIAL_WEAPONS.items():
    _sp_cls, _sp_tier = _sp["class_key"], _sp["tier"]
    WEAPONS[_sp_key] = {
        "name": f"🟡 {_sp['raw_name']}" if _sp_tier == "huyen_thoai" else f"{_emoji(_sp_cls)} {_sp['raw_name']}",
        "kind": "weapon",
        "class_key": _sp_cls,
        "tier": _sp_tier,
        "tier_display": WEAPON_TIERS[_sp_tier]["display_name"],
        "damage": _sp["damage"],
        "crit_percent": CLASS_CRIT_PERCENT[_sp_cls],
        "shop_price": None,
        "sellable": False,
        "drop_weight": _sp["drop_weight"],
        "is_wiki_verified": False,
        "level_req": _sp["level_req"],
        "image_url": WEAPON_ITEM_IMAGE_OVERRIDES.get(_sp_key) or get_weapon_class_image(_sp_cls),
    }


# ===================================================================
# 💥 SÁT THƯƠNG CHUẨN (true damage) — CHỈ 1 cây duy nhất trong trường phái Katana:
# 🟡 Starforged Katana (katana_huyen_thoai_10). Cờ "true_damage": True nằm ngay trên dict
# của món trong WEAPONS. ⚠️ Cờ này MỘT MÌNH KHÔNG làm đòn nào thành sát thương chuẩn — phải
# đi cùng Skill có cờ "true_damage" (hiện chỉ katana_10, xem data/weapon_skills.py::
# skill_deals_true_damage()). Muốn thêm cây khác thì thêm key vào frozenset dưới đây.
# ===================================================================
TRUE_DAMAGE_WEAPON_KEYS: frozenset[str] = frozenset({"katana_huyen_thoai_10"})

for _td_key in TRUE_DAMAGE_WEAPON_KEYS:
    assert _td_key in WEAPONS, f"TRUE_DAMAGE_WEAPON_KEYS: không có item {_td_key!r}"
    WEAPONS[_td_key]["true_damage"] = True


def weapon_can_deal_true_damage(item_key: str | None) -> bool:
    """True nếu món này mở khoá được sát thương chuẩn (hiện chỉ Starforged Katana)."""
    return item_key in TRUE_DAMAGE_WEAPON_KEYS


def get_weapon(item_key: str) -> dict | None:
    return WEAPONS.get(item_key)


def weapon_level_req(item_key: str) -> int:
    """Level tối thiểu để TRANG BỊ món này (xem TIER_LEVEL_REQ) — 1 nếu item_key lạ
    (an toàn: không khoá nhầm người chơi vì 1 key hỏng)."""
    item = get_weapon(item_key)
    return item["level_req"] if item is not None else 1


def weapon_image_url(item_key: str) -> str | None:
    item = get_weapon(item_key)
    return item["image_url"] if item is not None else None


def weapon_class(class_key: str) -> dict | None:
    return WEAPON_CLASSES.get(class_key)


def weapon_display_name(item_key: str) -> str:
    item = get_weapon(item_key)
    return item["name"] if item is not None else f"❓ {item_key} (vũ khí đã ngừng hỗ trợ)"


def weapon_source_badge(item_key: str) -> str:
    """✅ nếu đây là tên THẬT tra từ wiki SwordBurst 2, ⚠️ nếu là tên tự đặt (xem
    docstring đầu file) — dùng cho UI muốn hiện rõ nguồn gốc tên món."""
    item = get_weapon(item_key)
    if item is None:
        return ""
    return "✅ Tên thật (wiki)" if item.get("is_wiki_verified") else "⚠️ Tự đặt (không có trong game gốc)"


def items_for_class_tier(class_key: str, tier_key: str) -> list[str]:
    """Toàn bộ item_key của ĐÚNG 1 (class, tier) — dùng cho UI duyệt/chọn món trong
    CÙNG 1 trường phái + Cấp Bậc (VD Cửa Hàng, sau khi đã chọn trường phái)."""
    return [k for k, v in WEAPONS.items() if v["class_key"] == class_key and v["tier"] == tier_key]


def weapons_by_class(class_key: str) -> list[str]:
    """Toàn bộ item_key (MỌI Cấp Bậc) của ĐÚNG 1 trường phái — dùng cho UI duyệt theo
    lớp. ⚠️ Từ v2: KHÔNG còn trả về đúng 4 key/lớp như v1 (giờ có thể vài chục key)."""
    return [k for k, v in WEAPONS.items() if v["class_key"] == class_key]


def shop_weapon_keys() -> list[str]:
    """Toàn bộ item_key CÓ bán ở Kho Vật Tư (shop_price is not None) — Khởi Sinh +
    Tinh Luyện của MỌI trường phái. ⚠️ Từ v2 có thể lên tới hàng trăm key — UI (
    cogs/soul_book_equipment.py) nên dùng shop_weapon_keys_for_class() sau khi người
    chơi đã chọn 1 trường phái cụ thể, thay vì đổ hết vào 1 dropdown (giới hạn 25
    option/dropdown của Discord)."""
    return [k for k, v in WEAPONS.items() if v["shop_price"] is not None]


def shop_weapon_keys_for_class(class_key: str) -> list[str]:
    """Toàn bộ item_key CÓ bán, CHỈ của ĐÚNG 1 trường phái — luôn <= 20 key/lớp
    (Khởi Sinh + Tinh Luyện x tối đa ~14 món/Cấp Bậc), an toàn nằm dưới trần 25
    option/dropdown của Discord mà không cần cắt bớt."""
    return [k for k, v in WEAPONS.items() if v["class_key"] == class_key and v["shop_price"] is not None]