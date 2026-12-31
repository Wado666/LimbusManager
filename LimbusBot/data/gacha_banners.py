"""data/gacha_banners.py

Cấu hình các Banner cho hệ thống Gacha "Faust System".
Mỗi banner gồm: nguồn (Arknights / Limbus Company), tiêu đề, mô tả, ảnh banner,
giá mỗi lượt roll, pool Rate-Up (3-sao được đẩy tỷ lệ) và pool "Lệch" (Off-Rate).

⚠️ LƯU Ý QUAN TRỌNG:
- Banner "Target Extraction: Angelica" ĐÃ HẾT HẠN và bị gỡ. Angelica giống "the black silence": vẫn là id giới hạn,
  ai đã roll trúng giữ nguyên; những người khác chỉ có qua Owner/Admin hoặc `/grant_beta`.
  Banner đang chạy theo LỊCH (xem BANNERS_START): Rien + Don chạy song song, mỗi banner 4 tuần; Standard luôn mở;
  banner mới (tự dev) mở sau 2 tuần (NEXT_BANNER_START).
- "the black silence" KHÔNG còn nằm trong `rate_up` của
  banner nào nữa (những ai đã roll trúng nó từ trước vẫn giữ nguyên trong
  player_collection/player_equips, không bị thu hồi) — muốn mở lại banner Boss
  cũ thì đổi `rate_up` bên dưới về BOSS_IDENTITY_KEY như trước.
- Banner "limbus_standard" (index 5, cuối danh sách) là "Standard Extraction" — banner THƯỜNG
  TRỰC, KHÔNG có Rate-Up, chỉ roll ra toàn bộ id có sẵn: Solemn Lament, Ardor
  Blossom, Heishou Pack Adept, Talisman, Butler, Contempt AWE, Priest, Sancho.
- Banner "arknights_kaltist" đã bị XOÁ (rate_up trỏ tới id "the old hag" không tồn tại
  trong IDENTITY_DB, khiến banner này hỏng hoàn toàn — roll ra id vô danh, không dùng được).
  Muốn dùng lại: thêm 1 Identity thật vào identities.py rồi khai báo lại banner ở đây.
- `banner_image` của "limbus_standard" đã được cập nhật sang link ảnh ổn định (không có
  tham số ex=/is=/hm= dễ hết hạn như link CDN Discord cũ).
"""
from datetime import datetime, timedelta, timezone

from data.identities import IDENTITY_DB

# Toàn bộ id hiện có trong bot -> dùng làm pool "Lệch" / pool Standard cho Limbus Company.
LIMBUS_OFFRATE_POOL = list(IDENTITY_DB.keys())

# ID Boss/giới hạn ("the black silence" — Roland, Library of Ruina; "angelica" — Library
# of Ruina; "ryoshu blade" — Blade of the House of Spiders Ryōshū, ⚠️ id gacha THẬT của
# Sinner Ryōshū, Season 7 Limbus Company, KHÔNG PHẢI Library of Ruina — bị hạn chế/xếp
# Boss-tier là QUYẾT ĐỊNH CÂN BẰNG riêng của bot do độ mạnh thật ngoài game, xem
# data/identity_tiers.py + data/sinners.py, MỚI nâng thành Boss, xem
# cogs/identity.py::RESTRICTED_IDENTITY_KEYS) CHỈ được phép roll ra
# từ đúng banner Rate-Up dành riêng cho nó, KHÔNG BAO GIỜ được rơi vào pool "Lệch"/
# Standard của banner khác — loại hẳn cả ba khỏi LIMBUS_OFFRATE_POOL_NO_BOSS bên dưới để
# không ai vô tình roll trúng qua banner thường.
BOSS_IDENTITY_KEY = "the black silence"
ANGELICA_IDENTITY_KEY = "angelica"
# ⚠️ "ryoshu blade" HIỆN CHƯA có banner Rate-Up riêng nào chạy (xem BANNERS bên dưới) —
# loại khỏi pool Lệch/Standard NGAY TỪ BÂY GIỜ để không ai roll trúng nhầm qua banner
# thường trong lúc chờ banner riêng, giống cách "the black silence" đang bị "treo" sau khi
# banner Rate-Up cũ của nó bị Angelica thay thế (xem ghi chú BANNERS["limbus_rateup"] bên
# dưới) — id vẫn `/equip` được cho Owner/Admin hoặc qua `/grant_beta` trong lúc chờ.
RYOSHU_IDENTITY_KEY = "ryoshu blade"
# ⚠️ "mortenax blade" — MỚI nâng thành Id Boss giới hạn (xem cogs/identity.py::
# RESTRICTED_IDENTITY_KEYS), CHƯA có banner Gacha riêng nào chạy — loại khỏi pool Lệch/
# Standard NGAY TỪ BÂY GIỜ giống RYOSHU_IDENTITY_KEY ở trên, để không ai roll trúng nhầm
# qua banner thường trong lúc chờ banner riêng. Id vẫn `/equip` được cho Owner/Admin
# hoặc qua `/grant_beta`/`/id_give` trong lúc chờ.
MORTENAX_IDENTITY_KEY = "mortenax blade"
# ⚠️ "the thumb nursefather - rodion" — id GIVE-ONLY (Boss-tier WAW, xem data/identity_tiers.py +
# cogs/identity.py::RESTRICTED_IDENTITY_KEYS), KHÔNG có banner nào -> loại khỏi pool Lệch/Standard để
# không ai roll trúng. Chỉ Owner/Admin `/equip` được, hoặc qua `/grant_beta`/`/id_give`.
RODION_IDENTITY_KEY = "the thumb nursefather - rodion"
# 🔒 "the index nursefather - rien" (Rien) và "the index proxy - don quixote" (Don) — id GIỚI HẠN The Index,
# mỗi id có BANNER Rate-Up riêng bên dưới (limbus_rateup_rien / limbus_rateup_don). Loại khỏi pool Lệch/Standard
# để CHỈ roll ra được từ đúng banner của nó. Khoá /equip cho mem thường: thêm 2 key này vào
# cogs/identity.py::RESTRICTED_IDENTITY_KEYS (Owner/Admin vẫn /equip được).
RIEN_IDENTITY_KEY = "the index nursefather - rien"
DON_IDENTITY_KEY = "the index proxy - don quixote"
# 💗 "in the name of love and hate - don quixote" (Lobotomy E.G.O::In the Name of Love and Hate Don Quixote, QoH) — id GIỚI HẠN,
# có banner Rate-Up riêng (limbus_rateup_qoh, mở sau 2 tuần = NEXT_BANNER_START). Loại khỏi pool Lệch/Standard; khoá /equip ở cogs/identity.py.
QOH_IDENTITY_KEY = "in the name of love and hate - don quixote"
# 🗡️ "Lobotomy E.G.O::The Sword Sharpened with Tears Rodion" (Blessing / Despair) — id GIỚI HẠN, banner Rate-Up riêng (limbus_rateup_sword).
# Loại khỏi pool Lệch/Standard để chỉ roll ra từ đúng banner của nó; khoá /equip ở cogs/identity.py::RESTRICTED_IDENTITY_KEYS.
from data.sword_rodion_kit import SWORD_KEY as SWORD_IDENTITY_KEY, IMG as _SWORD_IMG
LIMBUS_OFFRATE_POOL_NO_BOSS = [
    k for k in LIMBUS_OFFRATE_POOL
    if k not in (BOSS_IDENTITY_KEY, ANGELICA_IDENTITY_KEY, RYOSHU_IDENTITY_KEY, MORTENAX_IDENTITY_KEY, RODION_IDENTITY_KEY,
                 RIEN_IDENTITY_KEY, DON_IDENTITY_KEY, QOH_IDENTITY_KEY, SWORD_IDENTITY_KEY,
                 "vergilius")   # storyteller: không có trong Gacha
]

# 🖼️ ẢNH BANNER RIÊNG — ĐIỀN NHIỀU URL GIF/ẢNH VÀO 2 DANH SÁCH DƯỚI, embed /gacha sẽ xoay lần lượt từng cái
# (15 giây/ảnh, theo đúng thứ tự bạn viết; ảnh đầu tiên hiện ĐẦU TIÊN). Mỗi url cách nhau dấu phẩy, 1 url/dòng.
# Để danh sách TRỐNG [] = tự xoay quanh ảnh của chính id (idle/attack/evade...), banner hiện tạm ảnh Standard.
BANNER_IMAGES_RIEN: list[str] = [
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574062185846546603/5yctaxNdP6GgVHRm.gif?ex=6b044725&is=6b02f5a5&hm=c0fbad95fe16dffc163423b5f617f2a558694794615154ae5450a1919cc41bca&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1573969771534229536/YTSave.to_YouTube_Media_6_dwL3Oh9FA_Furioso-Lacrimosa-Crescendo_003_720p.gif?ex=6b03f114&is=6b029f94&hm=8a09461a721b4d539e5028520c38b1801dd79275169fdba2e273e40304734d43&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574062857807601694/8GhQjgep8vXJEhcMVtzc.gif?ex=6b0447c5&is=6b02f645&hm=12272b77a1a18b6adb388081baec63331094ca846fb30e4e13b7d81dde622713&",
]
BANNER_IMAGES_DON: list[str] = [
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574061515265540187/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Acquisition_Video.gif?ex=6b044685&is=6b02f505&hm=56514256e43ac8110a1acaaec1f004c4374242a15a11f353b07ad0b2d8d1d38e&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574040390271508712/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_3-2.gif?ex=6b0432d9&is=6b02e159&hm=bfcc4a700a25662255e3a68e9010a8e31189db39ea1e309f81fa6b7d27305e20&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574061616658382958/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Uptie_III_Animation.gif?ex=6b04469e&is=6b02f51e&hm=d23229a5b371d264f065f6dbd726b27dda39bdd0620b7b8fb7431238ff3b7e51&",
]
# 💗 Ảnh banner QoH — để TRỐNG [] = tự xoay ảnh của id (khi đã điền IMG trong data/qoh_don_kit.py), không thì hiện ảnh tạm.
# Lấy từ IMG trong data/qoh_don_kit.py (đã là URL động: idle GIF + GIF skill 1/2/3 + biến thể Skill 3) nên đổi URL ở một chỗ là banner tự theo.
# Thứ tự: Awakening (Plus) rồi Corrosion (Reversed). Ảnh tĩnh (.png) bỏ ra, ô trống bỏ qua; muốn thêm GIF khác thì nối vào cuối danh sách.
from data.qoh_don_kit import IMG as _QOH_IMG
_QOH_BANNER_KEYS = (
    "plus_idle", "plus_skill1", "plus_skill2", "plus_skill3", "plus_skill3_pot",
    "minus_idle", "minus_skill1", "minus_skill2", "minus_skill3", "minus_skill3_hyst",
)
_QOH_EXTRA_BANNER_URLS: tuple[str, ...] = (
    "https://cdn.discordapp.com/attachments/1517544848918450191/1577815275997503519/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Acquisition_Video.gif?ex=6b29a97c&is=6b2857fc&hm=e2c4fba6fcab8a05278cd805576bbe03e7eee2403f41ad0c454f6bd77508a61e&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1577815320536686674/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Uptie_III_Animation.gif?ex=6b29a986&is=6b285806&hm=d3ff9da8f80d4b50baf548890183151dcb8dbaab828f95e514bd9902bffb76c6&",
    "https://media.discordapp.net/attachments/1517544848918450191/1577815221723078686/In_the_Name_of_Love_and_Hate_Don_Quixote_Acquisition_Video.gif?ex=6b29a96f&is=6b2857ef&hm=455a076525a0d1392cc23ee819bfe549db097d5d00b395087a8df30bc70dfb96",
)
BANNER_IMAGES_QOH: list[str] = list(dict.fromkeys([
    *_QOH_EXTRA_BANNER_URLS,
    *sorted(
        (u for u in (_QOH_IMG.get(k) for k in _QOH_BANNER_KEYS) if u),
        key=lambda u: 0 if "cdn.discordapp.com" in u.lower() else 1,
    ),
]))
# 🗡️ Ảnh banner Rodion Sword — ưu tiên GIF từ Discord CDN (Acquisition Video đầu tiên) rồi tới wiki.gg để tránh lỗi chặn hotlink.
_SWORD_BANNER_KEYS = (
    "transition",
    "blessing_skill3", "despair_skill3",
    "blessing_skill2", "despair_skill2",
    "blessing_skill1", "despair_skill1",
    "blessing_defense", "despair_defense",
    "blessing_idle", "despair_idle",
)
BANNER_IMAGES_SWORD: list[str] = list(dict.fromkeys(
    u for u in (_SWORD_IMG.get(k) for k in _SWORD_BANNER_KEYS)
    if isinstance(u, str) and u.startswith("http") and ".gif" in u.lower()
))
# Standard cũng điền được nhiều URL như trên. Để TRỐNG [] = tự xoay qua mọi id trong pool (mỗi id 1 ảnh, đều nhau).
BANNER_IMAGES_STANDARD: list[str] = [
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574066328258486312/LCE_E.G.O_Ardor_Blossom_Star_Faust_Acquisition_Video.gif?ex=6b044b01&is=6b02f981&hm=ee35b05507df238a322217889cdaaeb5de7d8f2ec3d5440986a21ea955cc864d&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574066333195174078/LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_3-2a.gif?ex=6b044b02&is=6b02f982&hm=a75da89b80b6049fd2cb9513e82180f5db3f571d9ca6228bf3738ee6c911f351&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574066430582857938/Ardor_Blossom_Star_Faust_Skill_Corrosion.gif?ex=6b044b19&is=6b02f999&hm=3a26350b8f9a04862038c98463a1441394c6e497dae21bccbb245405843ecb0a&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574066446508761108/LCE_E.G.O_Ardor_Blossom_Star_Faust_Uptie_III_Animation.gif?ex=6b044b1d&is=6b02f99d&hm=c1dbfcf6d7959bc26156972d1cfe6bbf31fd634e13a8b626ee4e2e75ac701ee1&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574067685845766244/Heishou_Pack_-_Mao_Branch_Adept_Faust_Acquisition_Video.gif?ex=6b044c45&is=6b02fac5&hm=d0e70a8c440c9c92ad98ef97708a64cb3e5b77215d728ff6661f32eab611f06d&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574067694855266384/Heishou_Pack_-_Mao_Branch_Adept_Faust_Skill_3-2.gif?ex=6b044c47&is=6b02fac7&hm=fde57ef97e8367f5b297bbaf22dd3a3a296c8bc169d59851cd3906e1a296b8b2&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574067777982169098/Heishou_Pack_-_Mao_Branch_Adept_Faust_Uptie_III_Animation.gif?ex=6b044c5b&is=6b02fadb&hm=1287f1d33a328bfc2d38d831a33d3961de0f2a300cba2d8620d8ff70813a014c&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574068502489333952/Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Acquisition_Video.gif?ex=6b044d07&is=6b02fb87&hm=e74a4abe79bce8eaea53e9da931db5ff5bb264aab325f1596b75b9a35f44e368&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574068529228157140/Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Skill_3.gif?ex=6b044d0e&is=6b02fb8e&hm=32b8f9267fc9970261ad2c110b43d97f96557243b0cd65508062696fc67648dd&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574068653929009344/Solemn_Lament_Yi_Sang_Skill_Corrosion.gif?ex=6b044d2b&is=6b02fbab&hm=b16e5ad39b33bb81bd2ff85b4fcfb9846ce2a73bc2d0cd3e4bf4826e907a42dc&",
     "https://cdn.discordapp.com/attachments/1517544848918450191/1574068658957975692/Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Uptie_III_Animation.gif?ex=6b044d2d&is=6b02fbad&hm=c67a4db1048c8ac3fb3d5a1b55a95fa8864d4088ead3496335a660b9f12a2110&",
]
_PLACEHOLDER_BANNER = "https://cdn.phototourl.com/free/2026-07-13-ebfc6a84-26c1-476f-b3b9-69336f7a4e2b.jpg"

# ⏰ LỊCH BANNER — Rien và Don chạy SONG SONG, cùng mở từ BANNERS_START, mỗi banner 4 tuần (1 tháng).
# Standard không có starts_at/ends_at = luôn mở. Banner mới (do bạn dev) sẽ mở SAU 2 tuần: thêm 1 entry vào BANNERS với
# "starts_at": NEXT_BANNER_START (xem mẫu ở cuối dict BANNERS). ⚠️ CHỈNH NGÀY BẮT ĐẦU Ở ĐÂY (giờ Việt Nam, UTC+7).
VN_TZ = timezone(timedelta(hours=7))
BANNER_DURATION = timedelta(weeks=4)
BANNERS_START = datetime(2026, 11, 22, 0, 0, tzinfo=VN_TZ)       # Rien + Don mở cùng lúc
NEXT_BANNER_START = BANNERS_START + timedelta(weeks=2)           # banner mới mở sau 2 tuần

BANNERS = {
    "limbus_standard": {
        "index": 5,   # không có starts_at/ends_at = luôn mở
        "permanent": True,   # thường trực: không bị tự khoá dù không có thời hạn
        "source": "Limbus Company",
        "title": "Standard Extraction",
        "description": "Trích Xuất Tiêu Chuẩn — KHÔNG có Rate-Up, luôn có sẵn toàn bộ Danh Tính hiện có.",
        # TODO: link CDN Discord có tham số ex=/is=/hm= sẽ HẾT HẠN sau một thời gian
        # (Discord tự ký lại link theo phiên) — nếu ảnh không hiện nữa sau vài ngày,
        # đăng lại ảnh vào kênh Discord và lấy link Copy Link mới.
        "banner_image": BANNER_IMAGES_STANDARD[0] if BANNER_IMAGES_STANDARD else _PLACEHOLDER_BANNER,
        "showcase_images": BANNER_IMAGES_STANDARD,   # rỗng -> tự xoay qua mọi id trong pool
        "cost_per_pull": 130,
        "currency": "idea",
        "rate_up": [],                        # Standard KHÔNG có Rate-Up
        "off_rate": LIMBUS_OFFRATE_POOL_NO_BOSS,  # toàn bộ id thường — Boss/Angelica KHÔNG rơi ở đây.
    },
    "limbus_rateup_rien": {
        "index": 1,
        "starts_at": BANNERS_START, "ends_at": BANNERS_START + BANNER_DURATION,
        "source": "Limbus Company",
        "title": "Target Extraction: The Index Nursefather - Rien",
        "description": (
            "Cơ hội nhận Danh Tính giới hạn **The Index Nursefather - Rien**.\n"
            "Mỗi lượt trúng Gold (⭐) có đúng 50% rơi vào Rate-Up (Rien), 50% còn lại rơi vào 1 id "
            "Lệch ngẫu nhiên trong toàn bộ danh sách hiện có."
        ),
        "banner_image": BANNER_IMAGES_RIEN[0] if BANNER_IMAGES_RIEN else _PLACEHOLDER_BANNER,
        "showcase_images": BANNER_IMAGES_RIEN,   # rỗng -> tự xoay ảnh của id (get_banner_showcase)
        "cost_per_pull": 130,
        "currency": "idea",
        "rate_up": [RIEN_IDENTITY_KEY],
        "off_rate": LIMBUS_OFFRATE_POOL_NO_BOSS,
    },
    "limbus_rateup_don": {
        "index": 2,
        "starts_at": BANNERS_START, "ends_at": BANNERS_START + BANNER_DURATION,
        "source": "Limbus Company",
        "title": "Target Extraction: The Index Proxy - Don Quixote",
        "description": (
            "Cơ hội nhận Danh Tính giới hạn **The Index Proxy - Effloresced E.G.O::Procuration Don Quixote**.\n"
            "Mỗi lượt trúng Gold (⭐) có đúng 50% rơi vào Rate-Up (Don Quixote), 50% còn lại rơi vào 1 id "
            "Lệch ngẫu nhiên trong toàn bộ danh sách hiện có."
        ),
        "banner_image": BANNER_IMAGES_DON[0] if BANNER_IMAGES_DON else _PLACEHOLDER_BANNER,
        "showcase_images": BANNER_IMAGES_DON,
        "cost_per_pull": 130,
        "currency": "idea",
        "rate_up": [DON_IDENTITY_KEY],
        "off_rate": LIMBUS_OFFRATE_POOL_NO_BOSS,
    },
    "limbus_rateup_qoh": {
        "index": 3,
        "starts_at": NEXT_BANNER_START, "ends_at": NEXT_BANNER_START + BANNER_DURATION,
        "source": "Limbus Company",
        "title": "Target Extraction: Lobotomy E.G.O::In the Name of Love and Hate Don Quixote",
        "description": (
            "Cơ hội nhận Danh Tính giới hạn **Lobotomy E.G.O::In the Name of Love and Hate Don Quixote**.\n"
            "Mỗi lượt trúng Gold (⭐) có đúng 50% rơi vào Rate-Up (QoH), 50% còn lại rơi vào 1 id "
            "Lệch ngẫu nhiên trong toàn bộ danh sách hiện có."
        ),
        "banner_image": BANNER_IMAGES_QOH[0] if BANNER_IMAGES_QOH else _PLACEHOLDER_BANNER,
        "showcase_images": BANNER_IMAGES_QOH,
        "cost_per_pull": 130,
        "currency": "idea",
        "rate_up": [QOH_IDENTITY_KEY],
        "off_rate": LIMBUS_OFFRATE_POOL_NO_BOSS,
    },
    "limbus_rateup_sword": {
        "index": 4,
        "starts_at": NEXT_BANNER_START, "ends_at": NEXT_BANNER_START + BANNER_DURATION,
        "source": "Limbus Company",
        "title": "Target Extraction: Lobotomy E.G.O::The Sword Sharpened with Tears Rodion",
        "description": (
            "Cơ hội nhận Danh Tính giới hạn **Lobotomy E.G.O::The Sword Sharpened with Tears Rodion**.\n"
            "Mỗi lượt trúng Gold (⭐) có đúng 50% rơi vào Rate-Up (Rodion), 50% còn lại rơi vào 1 id "
            "Lệch ngẫu nhiên trong toàn bộ danh sách hiện có."
        ),
        "banner_image": BANNER_IMAGES_SWORD[0] if BANNER_IMAGES_SWORD else _PLACEHOLDER_BANNER,
        "showcase_images": BANNER_IMAGES_SWORD,
        "cost_per_pull": 130,
        "currency": "idea",
        "rate_up": [SWORD_IDENTITY_KEY],
        "off_rate": LIMBUS_OFFRATE_POOL_NO_BOSS,
    },
    # 🆕 PHASE 2 = 1 HOẶC 2 banner mới, mở sau 2 tuần, mỗi banner chạy 4 tuần. Banner mới đặt index 5 trở đi và đẩy Standard xuống cuối (hiện: Rien 1, Don 2, QoH 3, Rodion Sword 4, Standard 5).
    # 🆕 MẪU cho banner mới (mở sau 2 tuần) — bỏ dấu # rồi điền: index 5 trở đi (đẩy Standard xuống, nhớ đổi index Standard), rate_up = key id mới.
    # "limbus_rateup_moi": {
    #     "index": 5, "source": "Limbus Company", "title": "Target Extraction: ...", "description": "...",
    #     "banner_image": "", "cost_per_pull": 130, "currency": "idea",
    #     "starts_at": NEXT_BANNER_START, "ends_at": NEXT_BANNER_START + BANNER_DURATION,
    #     "rate_up": ["key_id_moi"], "off_rate": LIMBUS_OFFRATE_POOL_NO_BOSS,
    # },
    # ĐÃ XOÁ banner "arknights_kaltist": rate_up trỏ tới "the old hag" — id này KHÔNG tồn tại
    # trong IDENTITY_DB (identities.py), nên banner này roll trúng Gold sẽ ra 1 id vô danh,
    # không hiển thị được và không /equip được. Muốn dùng lại banner Arknights: thêm 1 Identity
    # thật (đủ stat/skill/ảnh) vào identities.py rồi khai báo lại banner ở đây với key đó.
}


# 🎞️ BIỂN QUẢNG CÁO — danh sách ảnh để embed gacha tự xoay (embed /gacha đổi ảnh mỗi 15 giây, xem get_banner_showcase()).
#   • Banner Rate-Up (Rien/Don/banner mới): xoay QUANH id của chính banner đó (idle/attack/focus/evade/block + ảnh form 2).
#   • Standard (không có Rate-Up): xoay qua MỌI id trong pool "Lệch" (đều nhau; pool đã loại sẵn id Library of Ruina + id riêng/Boss).
#   • Banner có khoá "showcase_images": [...] thì dùng đúng danh sách đó thay cho tự lấy.
_IMG_ATTRS = ("image_url", "attack_image_url", "secondary_attack_image_url", "evade_image_url", "block_image_url", "shin_image_url")
_P2_KEYS = ("idle", "attack", "focus", "evade", "block", "idle_sub2")   # bỏ "transition*" (cutscene dài, không hợp làm khung quảng cáo)


def _identity_images(key: str, every_form: bool = True) -> list[str]:
    ident = IDENTITY_DB.get(key)
    if ident is None:
        return []
    urls = [getattr(ident, a, None) for a in _IMG_ATTRS]
    if every_form:
        p2 = getattr(ident, "phase2_image_urls", None) or {}
        urls += [p2.get(k) for k in _P2_KEYS]
    return [u for u in urls if u]


def get_banner_showcase(key: str, shuffle: bool = False) -> list[str]:
    """Danh sách URL ảnh cho embed gacha xoay vòng của banner `key` (đã bỏ trùng/rỗng, giữ thứ tự).
    Ảnh banner_image (GIF bạn điền) luôn đứng ĐẦU. Danh sách rỗng -> cog chỉ hiện banner_image."""
    b = BANNERS.get(key)
    if b is None:
        return []
    if b.get("showcase_images"):
        urls = list(b["showcase_images"])
    elif b.get("rate_up"):
        urls = [u for k in b["rate_up"] for u in _identity_images(k)]
    else:   # Standard: mỗi id 1 ảnh đại diện, đều nhau
        urls = [u for k in b.get("off_rate", []) for u in _identity_images(k, every_form=False)[:1]]
    out, seen = [], set()
    for u in ([b.get("banner_image")] if b.get("banner_image") else []) + urls:
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    if shuffle and len(out) > 1:
        import random
        head, rest = out[0], out[1:]
        random.shuffle(rest)
        out = [head] + rest
    return out


# =====================================================================================
# 🔒 KHOÁ / GHI ĐÈ LỊCH BANNER (do `!banneradmin` của Owner điều khiển — xem cogs/banner_admin.py)
#   • Mỗi banner có cờ b["locked"]. Mặc định: banner KHÔNG có starts_at/ends_at và không "permanent" -> tự khoá
#     (banner tạo sẵn, chưa đặt hạn). Banner khoá / chưa mở / ... vẫn HIỆN trong /gacha để xem nhưng không roll được
#     (economy.py::roll_block_reason chặn). Banner đã hết hạn thì ẩn.
#   • Owner chỉnh tay (khoá/mở/đặt hạn) -> lưu vào BANNER_OVERRIDES + file data/banner_overrides.json (sống qua lần khởi động lại);
#     "Reset lịch gốc" xoá override, trả về lịch viết trong BANNERS.
# =====================================================================================
import json
from pathlib import Path

_OVERRIDE_FILE = Path(__file__).with_name("banner_overrides.json")
BANNER_OVERRIDES: dict[str, dict] = {}   # key -> {"locked": bool, "starts_at": dt|None, "ends_at": dt|None} (chỉ gồm field đã chỉnh tay)
_BASE: dict[str, dict] = {k: {"starts_at": b.get("starts_at"), "ends_at": b.get("ends_at")} for k, b in BANNERS.items()}
_OVERRIDE_FIELDS = ("locked", "starts_at", "ends_at")


def _aware(dt):
    return dt if dt is None or dt.tzinfo is not None else dt.replace(tzinfo=VN_TZ)


def _default_locked(key: str) -> bool:
    base = _BASE[key]
    return not base["starts_at"] and not base["ends_at"] and not BANNERS[key].get("permanent")


def _apply_overrides() -> None:
    """Dựng lại starts_at/ends_at/locked của mọi banner = lịch gốc + override."""
    for k, b in BANNERS.items():
        o = BANNER_OVERRIDES.get(k, {})
        for f in ("starts_at", "ends_at"):
            b[f] = o[f] if f in o else _BASE[k][f]
        b["locked"] = bool(o["locked"]) if "locked" in o else _default_locked(k)


def _save_overrides() -> None:
    data = {k: {f: (v.isoformat() if hasattr(v, "isoformat") else v) for f, v in o.items()} for k, o in BANNER_OVERRIDES.items() if o}
    try:
        _OVERRIDE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass   # không ghi được file thì override chỉ sống tới lúc bot tắt


def _load_overrides() -> None:
    try:
        data = json.loads(_OVERRIDE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for k, o in (data or {}).items():
        if k not in BANNERS or not isinstance(o, dict):
            continue
        out = {}
        for f in _OVERRIDE_FIELDS:
            if f not in o:
                continue
            if f == "locked":
                out[f] = bool(o[f])
            else:
                try:
                    out[f] = _aware(datetime.fromisoformat(o[f])) if o[f] else None
                except (TypeError, ValueError):
                    continue
        if out:
            BANNER_OVERRIDES[k] = out


def set_banner_override(key: str, **kw) -> None:
    """Chỉnh tay 1 banner: locked=True/False, starts_at=datetime|None, ends_at=datetime|None (None = bỏ giới hạn)."""
    if key not in BANNERS:
        raise KeyError(key)
    o = BANNER_OVERRIDES.setdefault(key, {})
    for f, v in kw.items():
        if f not in _OVERRIDE_FIELDS:
            raise TypeError(f"Trường không hợp lệ: {f}")
        o[f] = bool(v) if f == "locked" else _aware(v)
    _save_overrides()
    _apply_overrides()


def clear_banner_override(key: str) -> None:
    BANNER_OVERRIDES.pop(key, None)
    _save_overrides()
    _apply_overrides()


def has_override(key: str) -> bool:
    return bool(BANNER_OVERRIDES.get(key))


def banner_status(key: str, now: datetime | None = None) -> str:
    """'locked' | 'upcoming' | 'ended' | 'open' | 'always' (luôn mở, không thời hạn)."""
    b = BANNERS.get(key)
    if b is None:
        return "ended"
    if b.get("locked"):
        return "locked"
    now = now or datetime.now(VN_TZ)
    start, end = b.get("starts_at"), b.get("ends_at")
    if start is None and end is None:
        return "always"
    if start is not None and now < start:
        return "upcoming"
    if end is not None and now >= end:
        return "ended"
    return "open"


def is_banner_active(key: str, now: datetime | None = None) -> bool:
    """Banner đang mở để roll? (không khoá, trong khoảng starts_at/ends_at; không thời hạn = luôn mở)."""
    return banner_status(key, now) in ("open", "always")


def get_banner_time_text(key: str, now: datetime | None = None) -> str:
    """Chữ hiển thị thời gian banner cho embed. Dùng timestamp Discord (<t:...>) nên đồng hồ tự đếm ngược
    và tự đổi theo múi giờ của từng người xem. Không có ends_at (Standard) -> 'Vô hạn'."""
    b = BANNERS.get(key)
    if b is None:
        return "—"
    now = now or datetime.now(VN_TZ)
    start, end = b.get("starts_at"), b.get("ends_at")
    if b.get("locked"):
        extra = f"\n⏳ Dự kiến mở <t:{int(start.timestamp())}:f>" if start is not None and now < start else ""
        return "🔒 Đang khoá — chỉ xem, chưa roll được" + extra
    if start is None and end is None:
        return "♾️ Vô hạn — luôn mở"
    if start is not None and now < start:
        return f"⏳ Mở <t:{int(start.timestamp())}:R> (<t:{int(start.timestamp())}:f>)"
    if end is not None and now >= end:
        return "⌛ Đã kết thúc"
    parts = []
    if start is not None:
        parts.append(f"Mở: <t:{int(start.timestamp())}:D>")
    if end is not None:
        parts.append(f"Hết: <t:{int(end.timestamp())}:f> (<t:{int(end.timestamp())}:R>)")
    return "🕒 " + "\n".join(parts)


def get_banner_keys(active_only: bool = True, now: datetime | None = None) -> list[str]:
    """Danh sách key banner sắp theo `index` (thứ tự Next Banner).
    active_only=True (mặc định, dùng cho /gacha): mọi banner CÒN HIỆN — đang mở, luôn mở, ĐANG KHOÁ hoặc SẮP MỞ (xem được nhưng
    chưa roll được); chỉ ẩn banner đã hết hạn. active_only=False: toàn bộ (cho !banneradmin)."""
    keys = [k for k, _ in sorted(BANNERS.items(), key=lambda item: item[1]["index"])]
    return [k for k in keys if banner_status(k, now) != "ended"] if active_only else keys


def get_rateup_identity_keys() -> set[str]:
    """Toàn bộ id được coi là 'Rate-Up' (đặc biệt/giới hạn) — dùng cho World PvP tự động
    (xem cogs/combat.py: /attack, /skill, /focus, /ego, /evade kèm @mention ngoài trận).
    Gồm: id Boss giới hạn (BOSS_IDENTITY_KEY — "the black silence", giữ nguyên dù đã bị rút
    khỏi banner, vì những người đã roll trúng từ trước vẫn cần được xử lý như 1 id đặc biệt;
    RYOSHU_IDENTITY_KEY — "ryoshu blade", MỚI nâng thành Boss, CHƯA có banner riêng; MORTENAX_
    IDENTITY_KEY — "mortenax blade", cùng lý do — cả 2 vẫn liệt kê thẳng ở đây giống "the
    black silence" để World PvP tự động xử lý đúng ngay từ bây giờ, không cần đợi banner)
    HỢP với toàn bộ id đang nằm trong `rate_up` của BẤT KỲ banner nào hiện có (hiện gồm cả
    "angelica" qua banner "limbus_rateup") — tự động cập nhật theo BANNERS, không cần sửa
    tay chỗ khác khi đổi banner Rate-Up mới."""
    keys = {BOSS_IDENTITY_KEY, ANGELICA_IDENTITY_KEY, RYOSHU_IDENTITY_KEY, MORTENAX_IDENTITY_KEY, RODION_IDENTITY_KEY}
    for banner in BANNERS.values():
        keys.update(banner.get("rate_up") or [])
    return keys


_load_overrides()
_apply_overrides()
