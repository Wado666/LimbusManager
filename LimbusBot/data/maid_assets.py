"""data/maid_assets.py - Kho dữ liệu cho Maid in the Dark."""
import os

URL_COVER = "https://img.youtube.com/vi/q4x1Fz_A9fI/maxresdefault.jpg"

# Phòng đóng vai trò "Cổng Ra Vào" / Sảnh Chính - nơi kết thúc ván chơi khi tới được.
# ĐỐI CHIẾU BẢN GỐC: game gốc dùng 玄関扉 (cửa chính) làm điểm thoát cuối game, nơi
# xảy ra lựa chọn EDxxx判定 (Giải Cứu / Bỏ Lại đồng hành). "Sảnh Chính" trước đây chỉ
# tồn tại trong URL_ROOMS làm ảnh dự phòng (fallback) chứ chưa từng được dùng làm 1
# phòng thật trong core/maid_engine.py - nay tái sử dụng đúng mục đích của nó.
EXIT_ROOM = "Sảnh Chính"

# ---------------------------------------------------------------------------
# Ảnh phòng đính kèm qua attachment:// (xem MaidView._use_asset() trong
# cogs/maid_in_the_dark.py) - giống hệt cơ chế URL_MAIDS, không cần host ảnh ngoài.
_ROOM_ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "rooms")

# SỬA: URL_ROOMS trước đây dùng 13 tên phòng bịa (Thư Viện/Phòng Bếp/Phòng Ăn/Phòng Tắm/
# Hầm Rượu/Phòng Tranh/Nhà Kính...) không khớp game gốc nên không thể ghép ảnh thật từ
# tileset. Đã dựng lại từ www/data/MapXXX.json + Tilesets.json thật (RPG Maker MV, đa số
# map chỉ dùng tileset A5+B+C - dạng lưới đơn giản, không phải autotile - nên ghép chuẩn).
# 12 file .png bên dưới ĐÃ ĐƯỢC RENDER SẴN, đặt vào assets/rooms/ là dùng được ngay,
# không cần tự chụp màn hình nữa.
URL_ROOMS = {
    "Sảnh Chính": os.path.join(_ROOM_ASSET_DIR, "hall.png"),                       # Map002 - 玄関ホール
    "Hành Lang Tối": os.path.join(_ROOM_ASSET_DIR, "corridor.png"),                # Map005 - 右廊下：ドア2A
    "Phòng Của Bạn": os.path.join(_ROOM_ASSET_DIR, "your_room.png"),               # Map028 - 自分の部屋
    "Tủ Quần Áo Cũ": os.path.join(_ROOM_ASSET_DIR, "closet.png"),                  # Map027 - クローゼット
    "Phòng Xem TV": os.path.join(_ROOM_ASSET_DIR, "tv_room.png"),                  # Map030 - テレビ
    "Phòng Sofa": os.path.join(_ROOM_ASSET_DIR, "sofa_room.png"),                  # Map032 - ソファ
    "Phòng Bí Ẩn": os.path.join(_ROOM_ASSET_DIR, "rare_room.png"),                 # Map036 - レア
    "Phòng Người Hầu": os.path.join(_ROOM_ASSET_DIR, "servant_room.png"),          # Map047 - Servant's Quarters
    "Phòng Làm Việc Của Ông": os.path.join(_ROOM_ASSET_DIR, "study.png"),          # Map053 - Grandfather's Study
    "Kho Chứa Đồ": os.path.join(_ROOM_ASSET_DIR, "storage.png"),                   # Map050 - 物置
    "Kho Ngoài Vườn": os.path.join(_ROOM_ASSET_DIR, "garden_storage.png"),         # Map048 - 園芸倉庫
    # "Phòng Bùa" đổi tên thành "Phòng Nghi Lễ" (xem CHARM_ROOM bên dưới) - khớp 儀式部屋
    "Phòng Nghi Lễ": os.path.join(_ROOM_ASSET_DIR, "ritual_room.png"),             # Map041 - 儀式部屋
}

# Chỗ trốn ẩn nấp theo từng loại phòng
# LƯU Ý ĐỒNG BỘ: core/maid_engine.py có 9 loại phòng trong ROOM_TYPES + "Phòng Của Bạn"
# (phòng khởi đầu, room 0). cogs/maid_in_the_dark.py chỉ hiện nút "Trốn" khi
# room.hiding_spot khác None (xem hàm build_buttons, state == "chasing"). Vì vậy PHẢI có đủ
# 1 chỗ trốn cho TẤT CẢ các loại phòng, nếu không người chơi sẽ bị kẹt không có lựa chọn ẩn
# nấp khi bị quái vật đuổi trong 1 số phòng nhất định.
HIDING_SPOTS = {
    "Phòng Của Bạn": "Tủ quần áo khổng lồ trong phòng ngủ",
    "Tủ Quần Áo Cũ": "Chen mình giữa những chiếc áo choàng cũ treo lủng lẳng",
    "Phòng Xem TV": "Sau chiếc ghế bành cũ kỹ cạnh TV",
    "Phòng Sofa": "Nép sau bộ sofa da đã sờn rách",
    "Phòng Bí Ẩn": "Sau chiếc rương phủ vải bí ẩn trong góc",
    "Hành Lang Tối": "Sau tấm rèm cửa sổ dài",
    "Phòng Người Hầu": "Trong tủ đựng đồ vải",
    "Phòng Làm Việc Của Ông": "Sau kệ sách cao ngất trong phòng làm việc",
    "Kho Chứa Đồ": "Trong chiếc rương rỗng",
    "Kho Ngoài Vườn": "Sau bụi cây héo rậm rạp trong kho vườn"
}

# ---------------------------------------------------------------------------
# MỚI: Puzzle "Dây Leo chặn lối" + "2 Mảnh Chìa Khóa ghép Chìa Khóa Dị Giới" + "Bùa Cừu"
# ---------------------------------------------------------------------------
# ĐỐI CHIẾU BẢN GỐC: Items.json id 2/25 "Diêm", id 15 "Bùa Cừu" ("Sẽ gánh tổn thương
# Tinh Thần cho bạn. Tới khi nó không chịu nổi nữa…"), id 20/21/22 "Mảnh Chìa Khóa",
# id 23 "Chìa Khóa Dị Giới" ("Dùng mở Cửa Đại Sảnh."). CommonEvents.json còn có đoạn
# thoại "Đám dây leo này đã chặn con đường phía trước..." + biến 261 theo dõi "Độ Bền
# Dây Leo：x/10", đốt hết bằng Diêm mới thông đường ("Phải mất rất nhiều diêm, đám dây
# leo mới thành tro bụi."). TRƯỚC ĐÂY core/maid_engine.py bỏ sót HOÀN TOÀN 2 nhánh
# puzzle này - inventory chỉ có "candles"/"diary", chạm phòng Sảnh Chính là xong ngay,
# không hề có ổ khóa hay dây leo nào cả. Khối dữ liệu + logic dưới đây bổ sung lại.

VINE_DURABILITY_MAX = 10  # đối chiếu biến 261 gốc "Độ Bền Dây Leo：x/10"
VINE_BURN_MIN, VINE_BURN_MAX = 2, 4  # mỗi que Diêm đốt được ngần này độ bền / lần dùng

VINE_BLOCK_LINE = "🌿 Đám dây leo dày đặc, đen kịt như tro đã chặn kín lối đi phía trước..."
VINE_BURN_LINES = [
    "Que diêm bén lửa, đám dây leo co rúm lại và cháy xém một mảng...",
    "Lửa liếm qua từng nhánh dây leo, khói đen bốc lên nghi ngút...",
]
VINE_CLEARED_LINE = "Phải mất rất nhiều diêm, đám dây leo mới thành tro bụi. Lối đi đã thông!"
VINE_NO_MATCH_LINE = "❌ Không còn Diêm để đốt đám dây leo này!"

# "Phòng Nghi Lễ" (SỬA: trước tên "Phòng Bùa" - bịa, không khớp map thật; đổi sang khớp
# 儀式部屋/Ritual Room thật trong game, hợp lý hơn về mặt bối cảnh cho vật phẩm "Bùa Cừu")
# - phòng PHỤ (không nằm trên đường thắng chính) chứa đúng 1 vật phẩm hiếm: Bùa Cừu.
# Luôn bị 1 đoạn Dây Leo chặn trước cửa, đúng tinh thần "đánh đổi Diêm lấy
# phần thưởng phụ" - bỏ qua không đốt cũng không thể kẹt game (xem core/maid_engine.py
# ::_generate_real_game, key_fragment KHÔNG BAO GIỜ bị đặt sau Dây Leo).
CHARM_ROOM = "Phòng Nghi Lễ"
CHARM_ROOM_HIDING_SPOT = "Sau bệ thờ phủ đầy bụi của Phòng Nghi Lễ"
CHARM_DURABILITY_MAX = 50  # tổng lượng Nỗi Sợ mà Bùa Cừu gánh thay được trước khi rách đôi
CHARM_FOUND_LINE = "🐑 Trong góc phòng có 1 lá **Bùa Cừu** cũ kỹ, còn ấm như vừa được ai đó nắm chặt."
CHARM_ABSORB_LINE = "🐑 *Bùa Cừu bỗng nóng rực lên, gánh hết phần Nỗi Sợ đáng lẽ dồn vào cả nhóm...*"
CHARM_TORN_LINE = "🐑 **Bùa Cừu** bị rách làm đôi... nó không thể gánh thêm được nữa."
CHARM_GIVE_LINE = "🎁 Bạn đặt **Bùa Cừu** vào tay {name}. Cô ấy nắm chặt lấy nó như một lời hứa."
CHARM_NONE_LINE = "❌ Bạn không có Bùa Cừu nào để tặng, hoặc hiện không có đồng hành."

KEY_FRAGMENT_MERGE_LINE = "🗝️ Mảnh Chìa Khóa trong túi bỗng phát sáng... rồi ghép lại thành **Chìa Khóa Dị Giới**!"
EXIT_LOCKED_LINE = (
    "🔒 Cửa Đại Sảnh khóa chặt bằng thứ ổ khóa kỳ dị, không phải ổ khóa bình thường. "
    "Cần đủ **Chìa Khóa Dị Giới** (ghép từ 2 Mảnh Chìa Khóa) mới mở được — hoặc phá thẳng ổ khóa "
    "nếu bạn có vũ khí đủ mạnh trong tay."
)

# ---------------------------------------------------------------------------
# MỚI: Độ Khó (đối chiếu CE286 "難易度選択" - 3 mức 【Bình Thường】/【Khó】/【Cực Khó】,
# switch 347/348/349). Game gốc nhân hệ số này vào MỌI lượng Sợ Hãi/Tội Lỗi cộng thêm
# (CE175/186 "罪悪感" đều rẽ nhánh theo switch 347/348/349 với giá trị tăng dần).
# TRƯỚC ĐÂY core/maid_engine.py không có lựa chọn Độ Khó nào, luôn cố định 1 mức.
# ---------------------------------------------------------------------------
DIFFICULTY_LABELS = {"normal": "Bình Thường", "hard": "Khó", "extreme": "Cực Khó"}
DIFFICULTY_FEAR_MULT = {"normal": 1.0, "hard": 1.3, "extreme": 1.6}
DEFAULT_DIFFICULTY = "normal"

# ---------------------------------------------------------------------------
# MỚI: "Tội Lỗi" (đối chiếu CE175 "罪悪感（大" khi Từ Chối / CE186 "罪悪感（小" khi Đổi
# đồng hành - cả 2 đều cộng thẳng vào biến 114 ★正気度 (Nỗi Sợ) NGAY LẬP TỨC, số lượng
# tăng dần theo Độ Khó (347/348/349) - VD nhánh lớn: 10/20/30 Nỗi Sợ). TRƯỚC ĐÂY
# reject()/swap() trong core/maid_engine.py không cộng Nỗi Sợ chút nào, dù chính
# GAME_OVER_TIPS đã có dòng tip nhắc tới cơ chế này (một khoảng lệch giữa lời và logic).
# ---------------------------------------------------------------------------
GUILT_REJECT_BASE = 10   # đối chiếu CE175 "罪悪感（大" (mức Bình Thường)
GUILT_SWAP_BASE = 5      # đối chiếu CE186 "罪悪感（小" (mức Bình Thường)
GUILT_REJECT_LINE = "*(...Một cảm giác tội lỗi mơ hồ dâng lên trong lòng bạn vì đã từ chối cô ấy... Nỗi Sợ +{amount})*"
GUILT_SWAP_LINE = "*(...Bạn thoáng chột dạ vì vừa đổi người đồng hành... Nỗi Sợ +{amount})*"

# ---------------------------------------------------------------------------
# MỚI: "Hầu Gái đi lạc" (đối chiếu CE169-172 "--<Tên>失踪中": đồng hành tự động rời khỏi
# nhóm một lúc rồi tự quay lại, trong lúc đó người chơi phải đối mặt một mình + Nỗi Sợ vẫn
# tiếp tục bị cộng dần ("罪悪感（小" được gọi lặp lại trong lúc mất tích)). TRƯỚC ĐÂY đồng
# hành trong core/maid_engine.py chỉ đổi khi người chơi tự bấm nút, không bao giờ tự rời đi.
# ---------------------------------------------------------------------------
STRAY_CHANCE = 0.08              # xác suất mỗi lượt di chuyển đồng hành đột ngột rời đi
STRAY_TURNS_MIN, STRAY_TURNS_MAX = 2, 4
STRAY_FEAR_PER_TURN = 4          # Nỗi Sợ rỉ ra mỗi lượt trong lúc đồng hành "mất tích"
STRAY_CHASE_CHANCE_BONUS = 0.07  # tăng thêm rủi ro bị quái vật phát hiện khi đi một mình

# ---------------------------------------------------------------------------
# MỚI: "Trượt vỏ chuối / rớt đồ" (đối chiếu CE242 "-マッチばらまく" / CE246 "-マッチ拾う":
# nhân vật vấp ngã khi di chuyển, hoặc mất bớt Diêm đang mang, hoặc "trong cái rủi có cái
# may" tìm thêm được Diêm rơi trên sàn - kèm thoại phản ứng riêng theo từng đồng hành, xem
# MAID_DATA[...]["slip_react"]). TRƯỚC ĐÂY move()/search() không có khả năng mất/được thêm
# Diêm ngẫu nhiên nào cả.
# ---------------------------------------------------------------------------
SLIP_CHANCE = 0.09
SLIP_LOSE_WEIGHT = 0.6   # trong số các lần trượt ngã, 60% là xui (mất Diêm), 40% là hên
SLIP_LOSE_MIN, SLIP_LOSE_MAX = 1, 3
SLIP_GAIN_MIN, SLIP_GAIN_MAX = 1, 2
SLIP_LOSE_LINE = "🍌 {who} trượt chân ngã sõng soài! Vài que Diêm rơi ra khỏi túi và lăn mất hút trong bóng tối. *(-{amount} Diêm)*"
SLIP_LOSE_LINE_EMPTY = "🍌 {who} trượt chân ngã sõng soài! May mà túi rỗng nên chẳng có gì để mất."
SLIP_GAIN_LINE = "🍌 {who} trượt chân ngã sõng soài... nhưng trong cái rủi có cái may, lại vớ được thêm Diêm rơi vãi trên sàn! *(+{amount} Diêm)*"

# ---------------------------------------------------------------------------
# MỚI: Vũ khí cùn (đối chiếu Items.json id11 "Súng Lục"/id12 "Rìu"/id13 "Búa Tạ" - đều
# dùng để "gây sát thương lên ổ khóa", tức phá Dây Leo/Khóa thay cho tốn Diêm). CE258
# "-草の壁" (Dây Leo) cho chọn giữa "Phá Nó" (dùng vũ khí) / "Đốt Nó" (dùng Diêm) / "Không
# làm gì" - và nếu đồng hành là Lucy, cô ấy tự rút kiếm chặt MIỄN PHÍ (switch 299 kiểm tra
# trước, xem CE258 gốc), không tốn Diêm hay lượt phá nào của người chơi. CE118 "★玄関扉"
# (Cửa Đại Sảnh) cũng cho lựa chọn tương tự: "Mở Nó" (chìa khóa) / "Phá khóa" (vũ khí).
# TRƯỚC ĐÂY bot chỉ có đúng 1 cách xử lý cho mỗi puzzle (đốt Dây Leo bằng Diêm / ghép đủ
# Mảnh Chìa Khóa), Lucy không có tương tác riêng nào, và URL_TIPS["lock"] dù đã ngầm nhắc
# "2 cách mở Cửa Đại Sảnh: tìm chìa khóa hoặc phá khóa" nhưng code chưa từng làm cách 2.
# LƯU Ý QUY MÔ: bản gốc dùng thang Độ Bền Khóa Cửa Đại Sảnh /100 (biến 221) - ở đây rút gọn
# về /30 cho vừa nhịp chơi theo lượt của 1 bot Discord, cùng tinh thần đã rút gọn Độ Bền Dây
# Leo gốc /10 -> vẫn giữ /10 (không đổi, đã khớp sẵn).
# ---------------------------------------------------------------------------
WEAPON_DATA = {
    "pistol": {"name": "Súng Lục", "emoji": "🔫", "power_min": 1, "power_max": 3},
    "axe": {"name": "Rìu", "emoji": "🪓", "power_min": 2, "power_max": 4},
    "hammer": {"name": "Búa Tạ", "emoji": "🔨", "power_min": 4, "power_max": 8},
}
EXIT_LOCK_DURABILITY_MAX = 30
LUCY_VINE_FREE_LINE = (
    "🗡️ **Lucy** lặng lẽ rút thanh kiếm giấu trong tay áo, chém sạch đám dây leo chỉ trong vài "
    "nhát... rồi khẽ cúi đầu: *\"Em xin lỗi vì để ngài chứng kiến việc này.\"* Lối đi đã thông, "
    "không tốn của cả nhóm một que Diêm nào."
)
WEAPON_NO_WEAPON_LINE = "❌ Bạn cần một món vũ khí (Súng Lục/Rìu/Búa Tạ) mới đủ sức phá được thứ này."
WEAPON_BREAK_PROGRESS_LINE = "🔨 {who} dùng {weapon} nện thẳng vào chướng ngại vật... *(Độ bền còn lại: {left}/{max})*"
WEAPON_BREAK_CLEARED_VINE_LINE = "Sau nhiều nhát mạnh, đám dây leo cuối cùng cũng nát vụn. Lối đi đã thông!"
WEAPON_BREAK_CLEARED_LOCK_LINE = "Sau nhiều nhát mạnh, ổ khóa kỳ dị của Cửa Đại Sảnh cuối cùng cũng vỡ tan!"

# THAY ĐỔI: URL_MAIDS trước đây trỏ tới link imgur giả (placeholder_xxx.png, không tồn tại
# thật) nên ảnh sẽ luôn bị lỗi không hiện trên Discord embed. Vì bot không có sẵn 1 nơi host
# ảnh public ổn định, ta chuyển sang dùng ẢNH THẬT lấy từ file game gốc
# (Maid_In_The_Dark_AowVN.rar -> www/img/pictures/), đặt cục bộ trong assets/maids/ ngay
# cạnh source code, rồi để cogs/maid_in_the_dark.py tự đính kèm bằng discord.File +
# "attachment://" khi gửi embed. Cách này KHÔNG cần link ngoài, không sợ ảnh die link.
#
# Tương ứng gốc trong game (RPG Maker MV, bản "_b" là bản mặt biến dạng khi lộ ra là quái):
#   olivia_01.png / olivia_01b.png   -> olivia_normal / olivia_creepy
#   layla_01.png  / layla_01b.png    -> layla_normal  / layla_creepy
#   lucy_01.png   / lucy_01b.png     -> lucy_normal   / lucy_creepy
#   charlotte_01.png / charlotte_01b.png -> charlotte_normal / charlotte_creepy
#   eroded_01.png                    -> monster (ảnh quái vật lộ diện lao vào màn hình)
_ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "maids")

URL_MAIDS = {
    "olivia_normal": os.path.join(_ASSET_DIR, "olivia_normal.png"),
    "olivia_creepy": os.path.join(_ASSET_DIR, "olivia_creepy.png"),
    "layla_normal": os.path.join(_ASSET_DIR, "layla_normal.png"),
    "layla_creepy": os.path.join(_ASSET_DIR, "layla_creepy.png"),
    "lucy_normal": os.path.join(_ASSET_DIR, "lucy_normal.png"),
    "lucy_creepy": os.path.join(_ASSET_DIR, "lucy_creepy.png"),
    "charlotte_normal": os.path.join(_ASSET_DIR, "charlotte_normal.png"),
    "charlotte_creepy": os.path.join(_ASSET_DIR, "charlotte_creepy.png"),
    "monster": os.path.join(_ASSET_DIR, "monster.png"),  # Ảnh quái vật lao vào màn hình
}

# ---------------------------------------------------------------------------
# MỚI: Ảnh tutorial "Mẹo" dạng ảnh (không phải text field) - đúng phong cách bảng "Mẹo"
# nền game mờ + panel chữ đỏ bên phải của game gốc (3 ảnh mẫu người dùng cung cấp:
# "Dùng Diêm đốt Đèn Dầu/Nến", "Bóng Tối bào mòn Tinh Thần", "Tinh Thần cạn = Game Over").
# Dùng lại đúng cơ chế attachment:// mà URL_MAIDS đang dùng (không cần host ảnh ngoài).
#
# BẠN CẦN TỰ BỎ 3 FILE ẢNH THẬT VÀO thư mục assets/tips/ (ngay cạnh assets/maids/) với
# đúng 3 tên file bên dưới. Nếu 1 key không có file tương ứng trên đĩa, get_files() sẽ tự
# bỏ qua (os.path.isfile check) nên sẽ không lỗi crash, ảnh chỉ đơn giản là không hiện.
_TIP_ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "tips")

URL_TIPS = {
    "matches": os.path.join(_TIP_ASSET_DIR, "tip_matches.png"),          # Ảnh 1: [X]Menu > Vật Phẩm > Diêm
    "darkness": os.path.join(_TIP_ASSET_DIR, "tip_darkness.png"),        # Ảnh 2: Bóng Tối bào mòn Tinh Thần
    "spirit_drain": os.path.join(_TIP_ASSET_DIR, "tip_spirit_drain.png"),  # Ảnh 3: Tinh Thần cạn kiệt = Game Over
    # MỚI (từ ảnh gốc tips_04..07 - đã OCR đối chiếu nội dung để gán đúng):
    "hiding": os.path.join(_TIP_ASSET_DIR, "tip_hiding.png"),            # [Z]Mở/Đóng cửa, trốn khi bị truy đuổi
    "lock": os.path.join(_TIP_ASSET_DIR, "tip_lock.png"),                # 2 cách mở Cửa Đại Sảnh: tìm chìa khóa hoặc phá khóa
    "companion_info": os.path.join(_TIP_ASSET_DIR, "tip_companion_info.png"),  # Đồng hành cung cấp thông tin, mở cửa khóa
    "companion_warn": os.path.join(_TIP_ASSET_DIR, "tip_companion_warn.png"),  # Cảnh báo: đồng hành có thể không phải người
}

# GHI CHÚ: file gốc còn có 4 ảnh tip nữa (đã OCR, đặt tên *_UNUSED trong assets/tips/) nói
# về Chuông Triệu Tập Hầu Gái, vứt bớt vật phẩm, "Bóng Hoa Bóng Tối" lan rộng theo thời
# gian, và nghỉ ngơi trên giường hồi Tinh Thần - 4 cơ chế NÀY CHƯA TỒN TẠI trong
# core/maid_engine.py hiện tại nên chưa đưa vào URL_TIPS/gắn vào game. Giữ lại file để
# dùng sau nếu bạn muốn code thêm các cơ chế đó.

MAID_DATA = {
    "olivia": {
        "name": "Olivia", "color": 0xFFB6C1,
        # Nguồn: CommonEvents.json, event 104 "--オリヴィア" & 120 "--オリヴィアと話す"
        "quotes": [
            "Chừng nào Đèn Dầu còn cháy, Bóng Tối có lẽ sẽ không làm hại ngài đâu, Cậu Chủ.",
            "Khi chúng ta ra được khỏi đây... hãy dạy kèm em nữa nha, được không?"
        ],
        "obs": "Đây là Olivia. Một cô gái ngọt ngào, tốt bụng, bằng tuổi tôi.",
        "follow": "Sẽ an toàn hơn nếu chúng ta đi cùng nhau. Ngài có nghĩ thế không?",
        "reject": "...Em hiểu rồi. Hãy cẩn thận cho tới khi chúng ta gặp lại nhau.",
        "swapped": "...Vậy thì thôi. Em nghĩ em sẽ ở một mình... Nếu ngài muốn vậy, Cậu Chủ...",
        # MỚI: gộp tinh thần CE189 "-励まし" (an ủi) + CE190 "-ジュースあげる" (mời nước)
        # thành 1 field duy nhất, dùng cho action interact("comfort") - diễn giải lại bằng
        # lời riêng, không dịch nguyên văn 2 sự kiện gốc.
        "comfort": "Cậu Chủ đừng lo quá... hãy uống chút nước và nghỉ một chút đã, em ở đây mà.",
        # MỚI: đối chiếu CE169 "--オリヴィア失踪中" (đồng hành tự rời đi rồi quay lại giữa
        # game) - diễn giải lại, không dịch nguyên văn.
        "stray_leave": "Cậu Chủ... em quên vài thứ, cho em quay lại lấy nhé? Em sẽ tìm ngài ngay khi xong!",
        "stray_return": "Cậu Chủ! Xin lỗi vì để ngài chờ... em không sao, mình đi tiếp thôi.",
        # MỚI: đối chiếu CE242/246 (trượt vỏ chuối, phản ứng riêng theo từng đồng hành) -
        # diễn giải lại, không dịch nguyên văn.
        "slip_react": [
            "Ôi không! Ngài không sao chứ?! Hãy đi đứng... cẩn thận...",
        ]
    },
    "layla": {
        "name": "Layla", "color": 0xFFD700,
        # Nguồn: CommonEvents.json, event 112 "--レイラ" & 121 "--レイラと話す"
        "quotes": [
            "Có lẽ có thể xua tan màn đêm bằng cách thắp sáng thôi, ngài nhỉ?",
            "Ngài có biết... con ong chăm chỉ làm việc cả đời chỉ để kiếm mật? Hay chỉ có em nghĩ vậy thôi?"
        ],
        "obs": "Đây là Layla. Một cô gái duyên dáng, nhưng chỉ khi đã nhìn quen.",
        "follow": "Ngài muốn đi cùng không?",
        "reject": "Huh... vậy thì thôi. Chà, hãy hét lên nếu ngài cần em.",
        "swapped": "Thật ạ? Ngài muốn chia ra á?... Quý ngài cứng rắn đơn độc sao? Chúc vui.",
        "comfort": "Này, đừng làm mặt đó nữa. Ngồi xuống uống chút nước đi, rồi mọi thứ sẽ ổn thôi.",
        "stray_leave": "Ngài chờ em một lát nhé? Có thứ em bỏ quên, đi nhanh thôi mà.",
        "stray_return": "Nhớ em không? Đùa thôi. Đi tiếp nào, đừng đứng đực ra đó.",
        "slip_react": [
            "Ahaha... ngài có dành thời gian để nhìn xuống sàn không đấy? Chà, vẫn ổn thì em cười tí nhé.",
        ]
    },
    "lucy": {
        "name": "Lucy", "color": 0x2E8B57,
        # Nguồn: CommonEvents.json, event 114 "--ルーシー" & 122 "--ルーシーと話す"
        "quotes": [
            "Cậu Chủ, thoát khỏi Dinh Thự này là ưu tiên hàng đầu của chúng ta.",
            "Ồ, ngài tò mò về thanh kiếm của em à? Tò mò không tốt đâu."
        ],
        "obs": "Đây là Lucy. Vẻ ngoài cô ấy đã chứng tỏ cô ấy là Hầu Gái hạng nhất.",
        "follow": "Chúng ta đi cùng nhau nhé? Không nên lãng phí thời gian nữa.",
        "reject": "...Tùy ngài vậy. Em sẽ theo dõi và chờ ngài gọi.",
        "swapped": "Một Hầu Gái mà không được Cậu Chủ tin tưởng thì đâu còn là Hầu Gái nữa. Có lẽ không có em... sẽ đỡ vướng chân ngài hơn.",
        "comfort": "Ngài không cần phải cứng rắn mãi đâu, Cậu Chủ. Uống chút nước rồi hẵng lo tiếp.",
        "stray_leave": "...Tôi nghĩ có ai đó đang tới. Cậu Chủ chờ ở đây, em đi kiểm tra rồi quay lại ngay.",
        "stray_return": "Xin lỗi vì để ngài chờ một mình. Không nên lặp lại việc đó nữa.",
        "slip_react": [
            "Ngài có đau không? Em biết ngài đang gấp, nhưng phải cẩn thận chứ.",
        ]
    },
    "charlotte": {
        "name": "Charlotte", "color": 0x2F4F4F,
        # Nguồn: CommonEvents.json, event 116 "--シャーロット" & 123 "--シャーロットと話す"
        "quotes": [
            "Nếu... nếu chúng ta ra được khỏi đây, ngài sẽ làm gì?",
            "Em rất cảm kích về công việc này, nhưng em không thích mấy bộ phim kinh dị!"
        ],
        "obs": "Đây là Charlotte. Tôi xem cô ấy như người bạn hơn Hầu Gái bình thường.",
        "follow": "...Ngài... sẽ đi cùng em chứ?",
        "reject": "C-chỉ một lúc thôi, phải không? Chúng ta sẽ... lập nhóm sau... phải không?",
        "swapped": "...Ngài đùa sao? Ngài đang cố bỏ rơi em... phải không?",
        "comfort": "...Ngài cũng sợ à? Ừm... uống chút nước đi, ít ra tay ngài đỡ run hơn.",
        "stray_leave": "Đ-đợi em một chút được không? Em quên mất thứ quan trọng, em quay lại liền!",
        "stray_return": "Em về rồi đây! Xin lỗi vì để ngài đợi một mình lâu vậy...",
        "slip_react": [
            "Ngài-! Ngài làm gì thế?! Xin đừng chết mà, em cần ngài để ra được khỏi đây.",
        ]
    }
}

# ---------------------------------------------------------------------------
# MỚI: "Bị Bắt Nhưng Còn Sống" (đối chiếu CE163 gốc "メイド一言・捕捉後")
# ---------------------------------------------------------------------------
# Bản gốc KHÔNG coi bị quái vật tóm được là chết ngay: có 1 lượt roll ẩn, nếu qua được thì
# nhân vật chỉ ngất xỉu trong chốc lát rồi tỉnh dậy (kèm 1 câu thoại trấn an riêng theo từng
# đồng hành), ván chơi vẫn tiếp tục. Trước đây core/maid_engine.py coi MỌI lần bị tóm là
# _die() ngay lập tức - CAPTURE_SURVIVAL_CHANCE + FAINT_SURVIVE_LINES bên dưới tái hiện lại
# đúng cơ chế "sống sót trong gang tấc" đó. Chỉ áp dụng cho các tình huống "bị quái vật tóm
# trực tiếp" (đường cụt lúc đang bị đuổi / trốn thất bại) - KHÔNG áp dụng cho cái chết do
# Nỗi Sợ cạn kiệt hay bị vạch mặt nhầm người, vì đó là 2 kiểu "chết" khác về mặt cốt truyện.
CAPTURE_SURVIVAL_CHANCE = 0.3  # chỉnh số này để tăng/giảm độ khó

# Thoại "ngất xỉu nhưng còn sống" theo từng đồng hành - diễn giải lại tinh thần CE163,
# KHÔNG dịch nguyên văn kịch bản gốc (bản gốc có 1 đoạn thoại 2 dòng riêng cho từng hầu gái).
FAINT_SURVIVE_LINES = {
    "olivia": "...Cậu Chủ? ...Ơn trời, cả hai ta vẫn còn thở. Em cứ ngỡ chúng ta đã chết rồi.",
    "layla": "...Ơ? Ta chưa chết à? ...Lạ thật, em chắc chắn vừa nãy chúng ta vừa bị tóm...",
    "lucy": "Cậu Chủ, ngài không sao chứ? Đừng bận tâm em, tập trung vào việc thoát ra trước đã.",
    "charlotte": "C-chúng ta còn sống sao?? Đi thôi, phải rời khỏi đây trước khi nó quay lại!",
}
FAINT_SURVIVE_SOLO_LINE = "...vẫn còn sống. Không thể tin được. Phải đứng dậy ngay thôi."

# MỚI: dùng khi sự kiện ambient "an ủi/mời nước" (CE189/190) roll trúng NHƯNG đồng hành hiện
# tại chính là kẻ giả mạo - đối chiếu switch 89 "闇と行動中" trong CE189/190 gốc, phần hồi
# Sanity chỉ chạy khi switch đó TẮT (tức không đi cùng kẻ giả mạo). Khi companion == imposter,
# chỉ hiện 1 câu thoại rỗng/gượng gạo, KHÔNG hồi Nỗi Sợ - gợi ý ngầm không lộ liễu.
FAKE_COMFORT_LINES = [
    "...Vâng, Cậu Chủ. Cứ yên tâm.",
    "Mọi thứ... sẽ ổn thôi mà.",
    "...(Cô ấy chỉ mỉm cười gượng gạo, không nói gì thêm.)",
]

IMPOSTER_HINTS = [
    "...Da của ngài... trông thật mềm mại...",
    "...Tại sao ngài lại chạy? Đằng nào thì tất cả cũng phải chết mà...",
    "...Chủ nhân... cái đầu của ngài... nếu bẻ ra chắc sẽ vui lắm..."
]

IMPOSTER_OBS_HINTS = [
    "Bạn chợt nhận ra... gót chân cô ấy đang lơ lửng, không hề chạm đất.",
    "Khóe miệng cô ấy vừa giật nhẹ, để lộ một hàm răng nhọn hoắt như răng cưa trong tíc tắc.",
    "Có những vệt máu đen sền sệt rỉ ra từ kẽ móng tay của cô ấy."
]

# ---------------------------------------------------------------------------
# THOẠI SỰ KIỆN GIỮA GAME (đối chiếu CommonEvents.json - đã diễn giải lại bằng
# lời riêng, không dịch/chép nguyên văn kịch bản gốc)
# ---------------------------------------------------------------------------

# ĐỐI CHIẾU BẢN GỐC CE109 "-撒いた": 1 lần "báo động hụt" trong lúc dò dẫm - nghe
# như có ai đó tới gần rồi lại thôi, không dẫn tới chasing thật sự. Dùng làm event
# hiếm gặp xen giữa lúc di chuyển bình thường để tạo hồi hộp mà không phạt gì cả.
FALSE_ALARM_LINES = [
    "Cả nhóm khựng lại, chắc chắn vừa nghe tiếng bước chân... nhưng rồi không có gì cả.",
    "Một tiếng cọt kẹt vang lên đâu đó rất gần. Mọi người nín thở... nhưng chẳng có gì xuất hiện.",
]

# ĐỐI CHIẾU BẢN GỐC CE161 "メイド一言・逃げ切り": lời thở phào sau khi thoát truy
# đuổi thành công (dùng cho cả hide() thành công lẫn move() cắt đuôi thành công).
ESCAPE_RELIEF_LINES = [
    "*\"...cái quái gì vừa lướt qua vậy? Chắc không phải là chúng đâu nhỉ...\"* - có ai đó thì thầm, giọng vẫn còn run.",
    "*\"Lần này thoát rồi... nhưng thứ vừa thấy đó, chắc chắn không thuộc về thế giới này...\"*",
]

# ĐỐI CHIẾU BẢN GỐC CE174 "なんとなくざわつく": cảm giác bất an mơ hồ, thường xuất
# hiện gần một Hầu Gái không hoàn toàn là người. Dùng làm gợi ý ngầm (không lộ liễu
# như IMPOSTER_HINTS) khi companion chính là imposter.
AMBIENT_UNEASE_LINES = [
    "Đột nhiên trong lòng bạn dâng lên một cảm giác bất an không rõ lý do...",
    "Bạn thoáng rùng mình. Có phải chỉ là do bóng tối... hay còn điều gì khác?",
]

# ĐỐI CHIẾU BẢN GỐC CE136 "ゲームオーバー": các dòng mẹo/tiếc nuối hiện ra ở màn
# hình Game Over gốc (đã diễn giải lại, rút gọn). Random 1-2 dòng để đa dạng hoá
# màn hình "dead" thay vì luôn hiện đúng 1 câu.
GAME_OVER_TIPS = [
    "💡 Mẹo: Nến chỉ xua tan bóng tối chứ không bảo vệ được Tinh Thần nếu người đồng hành của bạn không phải là người.",
    "💡 Mẹo: Từ chối một Hầu Gái quá nhiều lần có thể khiến cảm giác tội lỗi bào mòn Tinh Thần của bạn.",
    "💡 Mẹo: Nếu tầm nhìn dần trở nên hư ảo, rất có thể người đang đứng cạnh bạn không hoàn toàn là con người.",
    "💡 Mẹo: Ánh sáng chính là thứ khiến những kẻ giả mạo phải dè chừng.",
]

# ---------------------------------------------------------------------------
# HỆ THỐNG 19 KẾT THÚC: 17 ENDING "thoát qua Sảnh Chính" (đối chiếu bản gốc
# CommonEvents.json CE220-241) + 2 ENDING "thắng ngay tại chỗ" (chỉ điểm đúng
# kẻ giả mạo giữa game, KHÔNG cần đi tới Sảnh Chính)
# ---------------------------------------------------------------------------
# ĐỐI CHIẾU BẢN GỐC: game gốc có CE221-236 = 4 hầu gái × (Người/闇=Bóng Tối) ×
# (救助 A=Giải Cứu / 見捨てB=Bỏ Lại) = 16 ending, cộng CE237 "ひとりで脱出" (thoát
# một mình, không đồng hành) = ending thứ 17. Cơ chế gốc xác định "Người hay Bóng
# Tối" hoàn toàn giống engine hiện tại: đó chính là companion có trùng imposter
# hay không. "Giải Cứu/Bỏ Lại" là lựa chọn MỚI cần thêm vào lúc tới cửa thoát,
# tương ứng ED phán quyết CE238-241 (EDxxx判定) của bản gốc.
#
# 2 ENDING CÒN LẠI ("expose_true"/"expose_normal"): đạt được qua nút "🗡️ Chỉ Điểm"
# (MaidGame.interact(action="accuse")) khi chọn đúng kẻ giả mạo - đây là nhánh THẮNG
# RIÊNG, độc lập với 17 ending ở Sảnh Chính (không đi qua trust_choice/Giải Cứu-Bỏ
# Lại). TRƯỚC ĐÂY 2 kết thúc này được viết CỨNG (hard-code) trực tiếp trong
# core/maid_engine.py::interact() thay vì tra từ ENDINGS - khiến state="won" không
# hề gán self.ending_key (không đồng bộ với hệ thống thành tích/achievement của 17
# ending kia). Nay đưa cả 2 vào chung ENDINGS + dùng MaidGame._resolve_win() (xem
# core/maid_engine.py) để LUÔN gán ending_key, giống hệt cách 17 ending kia hoạt
# động - chỉ khác là state khóa lại thành "won" (thắng tại chỗ) thay vì "ended"
# (thoát ra ngoài), vì đây là 2 kiểu kết thúc khác nhau về mặt cốt truyện.
#
# GHI CHÚ BẢN QUYỀN: Nội dung thoại ED gốc dài nhiều đoạn hội thoại nguyên văn có
# bản quyền của game, nên các đoạn "text" dưới đây là bản TÓM TẮT/DIỄN GIẢI LẠI
# bằng lời văn riêng (giữ đúng nút thắt cốt truyện, KHÔNG dịch/chép nguyên văn),
# ngắn gọn vừa cho 1 embed Discord thay vì trích dẫn cả kịch bản gốc.
#
# Key format: "solo" hoặc "<maid_id>_<human|dark>_<rescue|abandon>" (17 ending Sảnh
# Chính) hoặc "expose_true"/"expose_normal" (2 ending Chỉ Điểm - dùng {who}/{name}
# làm placeholder, format() ở MaidGame._resolve_win()).
ENDINGS = {
    "expose_true": {
        "title": "TRUE ENDING「Người Không Được Sinh Ra」",
        "achievement": "Vạch Trần Kẻ Giả Mạo (Bí Mật Ẩn)",
        "text": (
            "{who} vạch trần {name} và giơ cuốn nhật ký ra: *'Dinh thự này chỉ có 3 cô "
            "hầu gái...'*. Bị lộ tẩy, lớp da của cô ta nứt toác, lộ ra hình dáng ác quỷ "
            "rùng rợn và thét lên đau đớn rồi tan biến vào hư vô. Cô ta chưa bao giờ tồn "
            "tại. {who} đã giải mã được bí ẩn kinh hoàng nhất!"
        )
    },
    "expose_normal": {
        "title": "NORMAL ENDING「Sống Sót」",
        "achievement": "Vạch Trần Kẻ Giả Mạo",
        "text": (
            "{who} vạch trần {name}. Ác quỷ hiện nguyên hình thét lên đau đớn rồi tan "
            "biến. {who} đã sống sót, dù bí mật về thân thế thực sự của thực thể này vẫn "
            "bị chôn vùi mãi mãi..."
        )
    },
    "solo": {
        "title": "ENDING 0「Bình Minh Mới」",
        "achievement": "Tẩu Thoát Một Mình",
        "text": (
            "Không có ai đi cùng, bạn một mình đẩy cửa Sảnh Chính lao ra ngoài trời. "
            "Bạn không cứu được ai, nhưng ít nhất giữ được mạng sống của chính mình. "
            "Khi trời sáng, bạn quay lại cùng cảnh sát — Dinh Thự đã biến mất, như thể "
            "nó chưa từng tồn tại. Nỗi kinh hoàng đêm nay có lẽ sẽ theo bạn suốt đời."
        )
    },
    "olivia_human_rescue": {
        "title": "ENDING - Olivia 01「Hầu Gái Của Bạn」",
        "achievement": "Giải Cứu Olivia",
        "text": (
            "Olivia thực sự là chính cô ấy — không phải thực thể giả mạo. Bạn quyết định "
            "tin tưởng và dắt cô ấy ra ngoài cùng mình. Mất việc ở Dinh Thự, cô ấy xin được "
            "làm Hầu Gái riêng cho bạn từ nay, vẫn nhờ bạn dạy kèm bài vở như trước. "
            "Dinh Thự biến mất không dấu vết khi trời sáng, nhưng ít nhất hai người còn có nhau."
        )
    },
    "olivia_human_abandon": {
        "title": "ENDING - Olivia 02「Hẹn Gặp Lại」",
        "achievement": "Bỏ Lại Olivia",
        "text": (
            "Dù Olivia là người thật, nỗi nghi ngờ khiến bạn quyết định rời đi một mình, để "
            "cô ấy ở lại tìm chỗ trốn chờ bạn quay lại cùng cảnh sát. Khi bình minh lên, bạn "
            "quay lại — nhưng Dinh Thự đã biến mất, và Olivia cũng không còn dấu vết nào."
        )
    },
    "olivia_dark_rescue": {
        "title": "ENDING - Olivia 03「Em Hứa」",
        "achievement": "Giải Cứu Bóng Ma Olivia",
        "text": (
            "\"Olivia\" trước mặt bạn thực chất chính là thực thể giả mạo. Nhưng bạn vẫn chọn "
            "tin tưởng và đưa cô ấy đi. Cô ấy cảm động trước sự bao dung đó, thì thầm lời hứa "
            "sẽ không bao giờ để bạn rời đi nữa — rồi trút hơi thở cuối và tan dần vào bóng tối, "
            "để lại một lời hứa vừa ấm áp vừa rợn người."
        )
    },
    "olivia_dark_abandon": {
        "title": "ENDING - Olivia 04「Tạm Biệt」",
        "achievement": "Bỏ Lại Bóng Ma Olivia",
        "text": (
            "Linh cảm của bạn đúng: đây chính là thực thể giả mạo đội lốt Olivia. Bạn từ chối "
            "mang nó theo. Không tỏ ra oán trách, nó lặng lẽ chấp nhận và biến mất theo Dinh Thự "
            "khi trời sáng — Olivia thật, nếu từng tồn tại, mãi mãi không rõ tung tích."
        )
    },
    "layla_human_rescue": {
        "title": "ENDING - Layla 01「Cậu Chủ」",
        "achievement": "Giải Cứu Layla",
        "text": (
            "Layla thú nhận cô không hẳn là người thường — cô được cử tới để giám sát một giao "
            "kèo cũ giữa ông nội bạn và thế lực hắc ám, và đêm nay giao kèo đã đến hạn tất toán. "
            "Việc của cô đã xong, cô không còn nơi nào để về. Bạn vẫn chọn tin tưởng và đưa cô đi "
            "cùng, bắt đầu một cuộc sống mới bên nhau."
        )
    },
    "layla_human_abandon": {
        "title": "ENDING - Layla 02「Bảo Trọng」",
        "achievement": "Bỏ Lại Layla",
        "text": (
            "Layla thừa nhận thân phận kỳ lạ của mình, nhưng bạn chọn rời đi một mình. Cô không "
            "trách bạn, chỉ dặn đừng quay lại Dinh Thự trước bình minh — có những thứ tốt hơn "
            "không nên nhìn thấy. Khi bạn quay lại cùng cảnh sát, cả Dinh Thự lẫn Layla đều "
            "đã biến mất không dấu vết."
        )
    },
    "layla_dark_rescue": {
        "title": "ENDING - Layla 03「Giọng Nói Bí Ẩn」",
        "achievement": "Giải Cứu Bóng Ma Layla",
        "text": (
            "Layla chính là thực thể đứng sau những gì xảy ra đêm nay — hậu quả trực tiếp từ "
            "giao kèo bị phá vỡ của ông nội bạn. Dù vậy bạn vẫn chọn tin cô. Cô thì thầm một lời "
            "cảnh báo cay đắng, ngụ ý tội lỗi của người đi trước rồi luôn phải có người gánh chịu, "
            "trước khi tan biến vào màn đêm."
        )
    },
    "layla_dark_abandon": {
        "title": "ENDING - Layla 04「Tạm Biệt」",
        "achievement": "Bỏ Lại Bóng Ma Layla",
        "text": (
            "Bạn đúng khi nghi ngờ: Layla chính là thực thể gắn liền với giao kèo của ông nội "
            "bạn. Bạn từ chối mang cô theo. Cô thừa nhận lỗi thực sự thuộc về người đã phá vỡ "
            "lời hứa, rồi lặng lẽ biến mất cùng Dinh Thự lúc bình minh."
        )
    },
    "lucy_human_rescue": {
        "title": "ENDING - Lucy 01「Kể Từ Bây Giờ」",
        "achievement": "Giải Cứu Lucy",
        "text": (
            "Lucy thú nhận cô được cử đến làm sát thủ nhắm vào ông nội bạn vì những giao kèo "
            "hắc ám của ông, nhưng đã chần chừ không ra tay kịp lúc. Cô xin lỗi vì không cứu "
            "được gia đình bạn. Bạn chọn tha thứ và đưa cô đi cùng — từ nay cô nguyện làm Hầu "
            "Gái thật sự của riêng bạn, không còn vì bất kỳ nhiệm vụ nào khác."
        )
    },
    "lucy_human_abandon": {
        "title": "ENDING - Lucy 02「Đáng Chết」",
        "achievement": "Bỏ Lại Lucy",
        "text": (
            "Lucy thú nhận thân phận sát thủ hụt của mình, nhưng bạn chọn rời đi một mình. Cô "
            "tự nhận mình xứng đáng ở lại gánh chịu hậu quả, tự nguyện trông coi những gì còn "
            "sót lại trong Dinh Thự. Khi trời sáng, cả Dinh Thự lẫn Lucy đều không còn dấu vết."
        )
    },
    "lucy_dark_rescue": {
        "title": "ENDING - Lucy 03「Tội Lỗi Của Người Cha」",
        "achievement": "Giải Cứu Bóng Ma Lucy",
        "text": (
            "Lucy đã ra tay đêm nay, nhưng ngay sau đó bị một thế lực hắc ám choán lấy tâm trí — "
            "chính cô mới là thực thể bạn đang đối mặt. Bạn vẫn chọn tin cô. Trong khoảnh khắc "
            "tỉnh táo cuối cùng, cô chỉ kịp nói tội lỗi của người cha không nên đổ lên đầu người "
            "con, trước khi trút hơi thở cuối và tan vào bóng tối."
        )
    },
    "lucy_dark_abandon": {
        "title": "ENDING - Lucy 04「Chỉ Còn Là Ký Ức」",
        "achievement": "Bỏ Lại Bóng Ma Lucy",
        "text": (
            "Bạn đúng khi không tin: Lucy chính là thực thể đêm nay, hệ quả từ việc cô ra tay "
            "rồi bị thế lực hắc ám xâm chiếm. Bạn từ chối mang cô theo. Ý nghĩ cuối cùng của cô "
            "chỉ đơn giản là được thấy bạn an toàn rời đi — rồi mọi thứ chỉ còn là ký ức."
        )
    },
    "charlotte_human_rescue": {
        "title": "ENDING - Charlotte 01「Đôi Bên Cùng Có Lợi」",
        "achievement": "Giải Cứu Charlotte",
        "text": (
            "Charlotte hoàn toàn là chính cô — người bạn thân thiết từ nhỏ của bạn. Bạn tin "
            "tưởng và đưa cô đi cùng. Nếu không còn Dinh Thự để quay về, cô đề nghị tiếp tục làm "
            "Hầu Gái cho bạn ở nơi ở mới, vừa có tiền học vừa có nhau — một cái kết ấm áp hiếm "
            "hoi giữa đêm kinh hoàng."
        )
    },
    "charlotte_human_abandon": {
        "title": "ENDING - Charlotte 02「Hầu Gái Bị Phản Bội」",
        "achievement": "Bỏ Lại Charlotte",
        "text": (
            "Charlotte chết lặng khi biết bạn nghi ngờ cô chính là thực thể giả mạo. Dù cô hoàn "
            "toàn vô tội, bạn vẫn chọn rời đi một mình. Bị tổn thương nhưng vẫn ngoan ngoãn ở "
            "lại chờ lệnh, cô tiễn bạn đi — rồi biến mất cùng Dinh Thự khi trời sáng."
        )
    },
    "charlotte_dark_rescue": {
        "title": "ENDING - Charlotte 03「Chạy Đi」",
        "achievement": "Giải Cứu Bóng Ma Charlotte",
        "text": (
            "Charlotte kiên quyết từ chối lời đề nghị giải cứu của bạn dù bạn đã chọn tin cô — "
            "cô nhận ra phần \"thực thể\" trong mình chưa hoàn toàn biến mất và sợ gây hại cho "
            "bạn. Cô chỉ kịp thều thào bảo bạn chạy đi trong khi cô vẫn còn là chính mình, rồi "
            "lạc mất trong bóng tối."
        )
    },
    "charlotte_dark_abandon": {
        "title": "ENDING - Charlotte 04「Không Phải Ngài May Mắn Quá Sao?」",
        "achievement": "Bỏ Lại Bóng Ma Charlotte",
        "text": (
            "Charlotte từng vô tình lấy mạng người trong hoảng loạn đêm nay và từ đó bị một thế "
            "lực hắc ám xâm nhập mà chính cô cũng không hay biết. Bạn chọn không mang cô theo. "
            "Cô cay đắng đáp lại rằng cô chưa từng mong được ai giải cứu — rồi lạc mất trong "
            "Dinh Thự đang biến mất."
        )
    },
}