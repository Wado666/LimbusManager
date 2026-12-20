"""core/maid_engine.py - Logic cốt lõi, State Machine và Đồ thị.

BẢN NÂNG CẤP MULTIPLAYER:
- MaidGame giờ nhận vào 1 `party` (danh sách nhiều người chơi) giống hệt cách DungeonRun
  (core/dungeon_battle.py) nhận `players_info`, thay vì chỉ 1 `player_id` duy nhất.
- Cả nhóm dùng CHUNG 1 bản đồ dinh thự, CHUNG Ánh Sáng / Nỗi Sợ / Túi Đồ / Đồng Hành —
  đúng tinh thần "đi hầm ngục cùng nhau" của /dungeon, chỉ khác là thay vì mỗi người có HP
  riêng, ở đây cả nhóm sống chết có nhau trong 1 tình huống trốn chạy chung.
- Bất kỳ thành viên nào trong self.players cũng có quyền bấm nút hành động (không còn khoá
  cứng theo player_id như bản gốc) — tương tự cách /dungeon cho phép mọi thành viên tổ đội
  dùng lệnh chiến đấu.
- Các hàm hành động (move/hide/search/use_candle/interact) nhận thêm actor_name để log tường
  thuật nêu đích danh ai vừa hành động khi chơi nhóm (im lặng dùng "Bạn" khi chơi 1 mình).
"""
import random
from data.maid_assets import (
    HIDING_SPOTS, MAID_DATA, IMPOSTER_HINTS, IMPOSTER_OBS_HINTS, ENDINGS, EXIT_ROOM,
    FALSE_ALARM_LINES, ESCAPE_RELIEF_LINES, AMBIENT_UNEASE_LINES, GAME_OVER_TIPS,
    CAPTURE_SURVIVAL_CHANCE, FAINT_SURVIVE_LINES, FAINT_SURVIVE_SOLO_LINE,
    FAKE_COMFORT_LINES,
    # MỚI: puzzle Dây Leo / Mảnh Chìa Khóa / Bùa Cừu (xem khối ghi chú trong maid_assets.py)
    VINE_DURABILITY_MAX, VINE_BURN_MIN, VINE_BURN_MAX, VINE_BLOCK_LINE, VINE_BURN_LINES,
    VINE_CLEARED_LINE, VINE_NO_MATCH_LINE, CHARM_ROOM, CHARM_ROOM_HIDING_SPOT,
    CHARM_DURABILITY_MAX, CHARM_ABSORB_LINE, CHARM_TORN_LINE, CHARM_GIVE_LINE,
    CHARM_NONE_LINE, KEY_FRAGMENT_MERGE_LINE, EXIT_LOCKED_LINE,
    # MỚI: Độ Khó / Tội Lỗi / Hầu Gái đi lạc / Trượt vỏ chuối / Vũ khí phá Dây Leo-Khóa
    # (xem khối ghi chú tương ứng trong data/maid_assets.py để đối chiếu bản gốc).
    DIFFICULTY_LABELS, DIFFICULTY_FEAR_MULT, DEFAULT_DIFFICULTY,
    GUILT_REJECT_BASE, GUILT_SWAP_BASE, GUILT_REJECT_LINE, GUILT_SWAP_LINE,
    STRAY_CHANCE, STRAY_TURNS_MIN, STRAY_TURNS_MAX, STRAY_FEAR_PER_TURN,
    STRAY_CHASE_CHANCE_BONUS,
    SLIP_CHANCE, SLIP_LOSE_WEIGHT, SLIP_LOSE_MIN, SLIP_LOSE_MAX, SLIP_GAIN_MIN,
    SLIP_GAIN_MAX, SLIP_LOSE_LINE, SLIP_LOSE_LINE_EMPTY, SLIP_GAIN_LINE,
    WEAPON_DATA, EXIT_LOCK_DURABILITY_MAX, LUCY_VINE_FREE_LINE, WEAPON_NO_WEAPON_LINE,
    WEAPON_BREAK_PROGRESS_LINE, WEAPON_BREAK_CLEARED_VINE_LINE,
    WEAPON_BREAK_CLEARED_LOCK_LINE,
)

# Xác suất sự kiện "an ủi/mời nước" (CE189/190) xảy ra ngẫu nhiên xen giữa lúc di chuyển.
# ĐỐI CHIẾU BẢN GỐC: game gốc dùng CE182 "★ランダムイベント" - 1 vòng roll chạy nền mỗi ~5s,
# 2/10 khả năng ứng với đúng 2 sự kiện này (khi đang có đồng hành). Ở đây gộp lại thành 1 xác
# suất mỗi lượt di chuyển thay vì roll theo thời gian thực, cho hợp với nhịp lượt của bot.
AMBIENT_COMFORT_CHANCE = 0.12

ROOM_TYPES = [
    # SỬA: 12 tên phòng cũ (Thư Viện/Phòng Bếp/Phòng Ăn/Phòng Tắm/Hầm Rượu/Phòng Tranh/
    # Nhà Kính...) là bịa hoàn toàn - game gốc (65 map trong www/data/) KHÔNG có phòng nào
    # tên vậy. Đối chiếu MapInfos.json, dinh thự gốc chỉ random hoá phòng sau cửa quanh 9
    # loại thật: 廊下(hành lang), クローゼット(tủ quần áo), テレビ(phòng TV), ソファ(phòng sofa),
    # レア(phòng bí ẩn/kho báu), 使用人部屋(phòng người hầu), 書斎(phòng làm việc), 物置(kho),
    # 園芸倉庫(kho vườn). Đổi lại đúng 9 loại này để ảnh phòng ghép từ tileset khớp tên.
    "Hành Lang Tối", "Tủ Quần Áo Cũ", "Phòng Xem TV",
    "Phòng Sofa", "Phòng Bí Ẩn", "Phòng Người Hầu",
    "Phòng Làm Việc Của Ông", "Kho Chứa Đồ", "Kho Ngoài Vườn"
]

class RoomNode:
    def __init__(self, room_id: int, name: str):
        self.id = room_id
        self.name = name
        self.edges = {}
        self.hiding_spot = HIDING_SPOTS.get(name)
        self.maid_here = None
        self.items = []
        self.searched = False

class MaidGame:
    def __init__(self, party: list[dict], difficulty: str = DEFAULT_DIFFICULTY):
        """`party`: danh sách dict [{"id": user_id, "name": display_name}, ...] — giống hệt
        `party_info` mà DungeonCog dựng lên ở cogs/dungeon.py. Người đầu tiên trong danh sách
        chỉ đơn thuần được xem là người mở ván (host) để hiển thị, KHÔNG có đặc quyền thao tác
        gì hơn các thành viên còn lại — bất kỳ ai trong self.players đều bấm nút được.
        `difficulty`: MỚI - 1 trong "normal"/"hard"/"extreme" (đối chiếu CE286 "難易度選択"
        gốc), nhân hệ số vào mọi lượng Sợ Hãi/Tội Lỗi cộng thêm - xem DIFFICULTY_FEAR_MULT
        trong data/maid_assets.py."""
        self.players: dict[int, str] = {p["id"]: p["name"] for p in party}
        self.player_id = party[0]["id"]  # giữ lại để tương thích ngược (vd. code cũ có chỗ nào lỡ tham chiếu)

        self.difficulty = difficulty if difficulty in DIFFICULTY_FEAR_MULT else DEFAULT_DIFFICULTY
        self.fear_mult = DIFFICULTY_FEAR_MULT[self.difficulty]

        self.state = "prologue_1" 
        # Nguồn: CommonEvents.json, event 200 "opイベント1" (đúng nguyên văn mở màn game gốc,
        # thay cho câu dẫn tự viết thêm trước đây "Giữa đêm khuya tĩnh mịch, bạn bỗng giật
        # mình tỉnh giấc..." - bản gốc mở màn lặng và rời rạc hơn nhiều).
        self.log = (
            "*\"......\"*\n\n"
            "*\"...Tôi đã ngủ bao lâu rồi?\"*\n\n"
            "*\"...Nơi này tối quá.\"*"
        )
        
        self.light = 100
        self.fear = 0
        self.chase_dist = 0
        # MỚI: "matches" (Diêm, đối chiếu Items.json id2/25) - đốt Dây Leo chặn lối VÀ đốt
        # Nến/Đèn Dầu; "key_fragments"/"otherworld_key" (id20/21/22/23) - 2 Mảnh Chìa Khóa
        # ghép thành Chìa Khóa Dị Giới để mở Cửa Đại Sảnh; "charm_durability" (id15 "Bùa
        # Cừu") - gánh Nỗi Sợ thay cả nhóm tới khi rách đôi; "weapon" (id11/12/13 Súng
        # Lục/Rìu/Búa Tạ) - MỚI, dùng để phá Dây Leo/Khóa thay cho tốn Diêm (xem
        # break_vines()/break_lock() bên dưới). Bắt đầu với 1 Diêm đúng như thoại
        # prologue_3 "【NHẬN】 Diêm x 1".
        self.inventory = {
            "candles": 1, "diary": False, "matches": 1,
            "key_fragments": 0, "otherworld_key": False, "charm_durability": 0,
            "weapon": None,
        }

        self.imposter = ""
        self.current_room = 0
        self.mansion = None
        self.companion = None
        self.exit_room_id = None  # gán khi _generate_real_game() chạy
        self.ending_key = None    # key trong ENDINGS, gán khi ván kết thúc ở state "ended"
                                   # (17 ending Sảnh Chính) HOẶC state "won" (2 ending Chỉ
                                   # Điểm đúng kẻ giả mạo - xem _resolve_win() bên dưới).
        # MỚI: {(room_id, direction): độ_bền_còn_lại} - các cạnh đang bị Dây Leo chặn.
        # Chỉ chứa cạnh dẫn TỚI Phòng Bùa (nhánh phụ) - xem _generate_real_game().
        self.vine_blocks: dict[tuple[int, str], int] = {}

        # MỚI: "Hầu Gái đi lạc" (đối chiếu CE169-172 "--<Tên>失踪中") - khi > 0, đồng hành
        # đang tự rời nhóm tạm thời; self.stray_companion nhớ ai đã rời để lúc quay lại
        # gán ngược self.companion, vì trong lúc "mất tích" self.companion bị đặt về None.
        self.stray_turns_left = 0
        self.stray_companion: str | None = None

        # MỚI: độ bền ổ khóa Cửa Đại Sảnh khi chọn phá bằng vũ khí thay vì tìm đủ Chìa Khóa
        # Dị Giới (đối chiếu CE118 "★玄関扉" lựa chọn "Phá khóa") - chỉ khởi tạo khi thực sự
        # dùng tới (xem break_lock()), None nghĩa là chưa từng thử phá.
        self.exit_lock_durability: int | None = None
        self.lock_broken = False

    # ---------------------------------------------------------------
    # TIỆN ÍCH MULTIPLAYER
    # ---------------------------------------------------------------
    def is_member(self, user_id: int) -> bool:
        """Kiểm tra 1 user có nằm trong tổ đội đang chơi ván này không."""
        return user_id in self.players

    def _who(self, actor_name: str | None) -> str:
        """Trả về chủ ngữ tường thuật phù hợp:
        - Chơi 1 mình -> "Bạn" (giữ nguyên trải nghiệm gốc).
        - Chơi nhóm + biết tên người vừa bấm nút -> "**Tên**".
        - Chơi nhóm nhưng không rõ actor (vd. log nội bộ) -> "Cả nhóm"."""
        if len(self.players) <= 1:
            return "Bạn"
        if actor_name:
            return f"**{actor_name}**"
        return "Cả nhóm"

    def advance_prologue(self):
        """Kịch bản mở màn bám sát cốt truyện gốc."""
        if self.state == "prologue_1":
            self.state = "prologue_2"
            self.log = (
                "*\"Tôi nên bật công tắc đèn.\"*\n\n"
                "Tôi bật công tắc đèn... nhưng không có gì xảy ra.\n"
                "Bên ngoài cửa sổ rất... tối. Có lẽ mất điện chăng.\n"
                "...điện thoại cũng không có tín hiệu."
            )
        elif self.state == "prologue_2":
            self.state = "prologue_3"
            self.log = (
                "*\"Phải có gì đó ở đây tôi có thể dùng để chiếu sáng...\"*\n\n"
                "**【NHẬN】 🏮 Đèn Dầu x 1**\n"
                "**【NHẬN】 🪥 Diêm x 1**\n\n"
                "*\"Tôi có thể đốt nó nếu tôi có diêm.\"\n"
                "\"...ít ra giờ tôi có thể thấy rõ.\"*"
            )
        elif self.state == "prologue_3":
            self.state = "prologue_4"
            self.log = (
                "*\"Dinh Thự này rất lớn. Nhưng những Hầu Gái trực đêm chắc quanh quẩn gần đây thôi.\"\n"
                "\"Có thể họ biết gì đó về vụ cúp điện này.\"*\n\n"
                "(Bạn vặn nắm đấm cửa và bước ra ngoài hành lang...)"
            )
        elif self.state == "prologue_4":
            self.state = "prologue_5"
            self.log = (
                "...có ai đó đang tới.\n\n"
                "... ... ... !?\n\n"
                "*\"Tôi có linh cảm xấu về việc này...\"*"
            )
        elif self.state == "prologue_5":
            self.state = "prologue_6"
            self.log = (
                "*\"Tôi nên trốn ở đâu đó... trước khi người đó tìm thấy tôi!\"*\n\n"
                "(Bạn hoảng hốt lùi lại vào phòng và chui tọt vào trong tủ quần áo)\n\n"
                "*\"Dù đó là ai đi nữa... Tôi nghi người đó sẽ theo tôi vào đây.\"*"
            )
        elif self.state == "prologue_6":
            self.state = "prologue_7"
            self.log = (
                "*\"...có lẽ tôi nên nhìn qua khe cửa.\"*\n\n"
                "(Bạn nín thở hé mắt nhìn qua khe nứt của cánh cửa tủ...)"
            )
        elif self.state == "prologue_7":
            self.state = "prologue_8"
            self.log = (
                "**XỌẸTTT!!!**\n\n"
                "Tim bạn đập thình thịch trong lồng ngực...\n\n"
                "*\"...mình vừa thấy thứ gì vậy...?\"\n"
                "\"Đồ Hầu Gái... người của mình sao?\"\n"
                "\"Không thể nào... Nó chỉ là người nếu tính từ cổ xuống...\"*"
            )
        elif self.state == "prologue_8":
            self.state = "playing"
            self._generate_real_game()
            self.log = (
                "*\"Có gì đó khủng khiếp đã xảy ra với dinh thự này...\"\n"
                "\"Cha mẹ mình... những Hầu Gái trực đêm... Họ đã biến thành thứ gì rồi?\"\n"
                "\"Một người không thể nào trở thành quái vật như vậy...\"\n"
                "\"Tôi phải trốn ra ngoài và tìm sự giúp đỡ.\"*\n\n"
                "Bạn đẩy cửa tủ bước ra, nắm chặt chiếc đèn dầu. Bạn nhận ra thế lực tâm linh đó CÓ THẬT, "
                "và nó đang mượn xác giả dạng thành 1 trong 4 hầu gái của bạn!\n\n"
                "Nếu gặp họ, bạn có thể **Dắt theo** để quan sát, nhưng cẩn thận đừng dắt nhầm ác quỷ."
            )
            if len(self.players) > 1:
                self.log += (
                    f"\n\n👥 *(Cả tổ đội {len(self.players)} người đều đang kẹt chung trong dinh thự này — "
                    f"sống chết có nhau, ai bấm nút cũng điều khiển được cả nhóm.)*"
                )

    def _generate_real_game(self):
        self.imposter = random.choice(list(MAID_DATA.keys()))
        # SỬA: "Phòng Ngủ Chủ Nhân" là tên bịa. Game gốc, nhân vật chính (Nicholas) mở màn
        # tỉnh dậy trong 自分の部屋 (Map028/060) = "Phòng Của Bạn" - đổi lại đúng tên + có
        # ảnh phòng thật tương ứng trong assets/rooms/your_room.png.
        self.mansion = {0: RoomNode(0, "Phòng Của Bạn")}
        size = 12
        
        maids_to_place = list(MAID_DATA.keys())
        for i in range(1, size):
            self.mansion[i] = RoomNode(i, random.choice(ROOM_TYPES))
            if maids_to_place and random.random() < 0.3:
                self.mansion[i].maid_here = maids_to_place.pop()
            if random.random() < 0.4: 
                self.mansion[i].items.append("candle")
            # MỚI: Diêm (Items.json id2/25) - cần thiết để đốt Dây Leo, nên rải rộng rãi
            # hơn candle 1 chút để hạn chế nguy cơ hết diêm giữa chừng không thể qua Phòng Bùa.
            if random.random() < 0.3:
                self.mansion[i].items.append("match")
            # MỚI: Vũ khí (Items.json id11/12/13 Súng Lục/Rìu/Búa Tạ) - cách thay thế cho
            # đốt Diêm khi phá Dây Leo/Khóa (xem break_vines()/break_lock()). Hiếm hơn Diêm
            # vì đây là phương án phụ, không phải đường thắng chính.
            if random.random() < 0.12:
                self.mansion[i].items.append("weapon")

        # Xếp các maid còn dư vào các phòng TRỐNG và KHÔNG TRÙNG NHAU (trừ phòng 0 - phòng
        # khởi đầu). Trước đây dùng random.choice() độc lập cho từng maid nên có xác suất
        # đáng kể 2 maid rơi cùng 1 phòng, khiến maid xếp sau ghi đè mất maid xếp trước -
        # nếu maid biến mất chính là kẻ giả mạo thì ván game trở thành KHÔNG THỂ THẮNG.
        empty_rooms = [r for r in self.mansion.values() if r.id != 0 and r.maid_here is None]
        random.shuffle(empty_rooms)
        for m, room in zip(maids_to_place, empty_rooms):
            room.maid_here = m

        dirs = ["Tiến Lên", "Phòng Bên Trái", "Phòng Bên Phải", "Quay Lại"]
        rev_map = {"Tiến Lên": "Quay Lại", "Quay Lại": "Tiến Lên", "Phòng Bên Trái": "Phòng Bên Phải", "Phòng Bên Phải": "Phòng Bên Trái"}
        for i in range(1, size):
            # QUAN TRỌNG: chỉ chọn parent trong số các phòng CÒN HƯỚNG TRỐNG (chưa đủ 4 cạnh).
            # Trước đây chọn parent hoàn toàn ngẫu nhiên trong range(0, i) - nếu trúng phải 1
            # phòng đã dùng hết cả 4 hướng, phòng i sẽ KHÔNG được nối vào bản đồ, trở thành
            # phòng cô lập không ai tới được. Nếu kẻ giả mạo hoặc nhật ký rơi vào phòng đó,
            # ván chơi trở thành KHÔNG THỂ THẮNG được (đã kiểm chứng qua mô phỏng ~3.7% số ván).
            candidates = [j for j in range(i) if len(self.mansion[j].edges) < 4]
            parent = random.choice(candidates) if candidates else random.randint(0, i - 1)
            free_dirs = [d for d in dirs if d not in self.mansion[parent].edges]
            if not free_dirs:
                continue  # an toàn tuyệt đối, thực tế không xảy ra vì candidates đã lọc sẵn
            d = random.choice(free_dirs)
            rev = rev_map[d]
            self.mansion[parent].edges[d] = i
            self.mansion[i].edges[rev] = parent

        leaf_nodes = [r.id for r in self.mansion.values() if len(r.edges) == 1 and r.id != 0]
        if not leaf_nodes: leaf_nodes = [size - 1]
        diary_room = random.choice(leaf_nodes)
        self.mansion[diary_room].items.append("diary")

        # ĐỐI CHIẾU BẢN GỐC: chỉ định 1 phòng lá (leaf, chắc chắn tới được, không phải
        # phòng khởi đầu, khác phòng đặt nhật ký để tránh trùng mục tiêu) làm "Sảnh
        # Chính" / Cổng Ra Vào - nơi kích hoạt lựa chọn Giải Cứu/Bỏ Lại đồng hành
        # (tương ứng 玄関扉 + EDxxx判定 của game gốc). Dọn sạch maid/item ở đây để
        # phòng thoát luôn "an toàn", đúng cảm giác về tới cửa chính trong bản gốc.
        exit_candidates = [r for r in leaf_nodes if r != diary_room] or leaf_nodes
        exit_room_id = random.choice(exit_candidates)
        exit_room = self.mansion[exit_room_id]
        exit_room.name = EXIT_ROOM
        # LƯU Ý ĐỒNG BỘ: giữ nguyên bất biến "mọi phòng phải có 1 chỗ trốn" (đã ghi chú
        # trong data/maid_assets.py::HIDING_SPOTS) - nếu bị đuổi ngay khi vừa bước vào
        # Sảnh Chính, người chơi vẫn phải bấm Trốn được, không thì kẹt game y hệt lỗi
        # từng gặp ở các phòng ROOM_TYPES trước đây.
        exit_room.hiding_spot = "Sau cánh cửa gỗ nặng của Sảnh Chính"
        exit_room.maid_here = None
        exit_room.items = []
        self.exit_room_id = exit_room_id

        # --- MỚI: 2 Mảnh Chìa Khóa (Items.json id21/22) rải ở 2 phòng THƯỜNG bất kỳ,
        # KHÔNG BAO GIỜ đặt sau Dây Leo - đảm bảo đường thắng chính (đủ 2 mảnh -> ghép
        # Chìa Khóa Dị Giới -> mở Sảnh Chính) không bao giờ bị Dây Leo chặn cứng, tránh
        # lặp lại đúng lỗi "phòng cô lập -> KHÔNG THỂ THẮNG" mà bản đồ/nhật ký từng gặp
        # (xem ghi chú ~3.7% số ván phía trên).
        key_candidates = [r for r in self.mansion if r not in (0, diary_room, exit_room_id)]
        random.shuffle(key_candidates)
        key_fragment_rooms = key_candidates[:2]
        for rid in key_fragment_rooms:
            self.mansion[rid].items.append("key_fragment")

        # --- MỚI: Phòng Bùa (Bùa Cừu, Items.json id15) là nhánh PHỤ - luôn bị 1 đoạn
        # Dây Leo chặn ngay lối vào, đốt bằng Diêm mới lấy được. Chọn 1 phòng LÁ (chỉ có
        # đúng 1 cạnh nối về phòng cha) để biến thành Phòng Bùa - vừa dễ xác định "cạnh
        # nào cần chặn" (cạnh nối phòng cha -> phòng lá này), vừa đảm bảo việc chặn cạnh
        # đó không cô lập bất kỳ phòng nào khác (phòng lá không có "con" nào phía sau).
        charm_candidates = [
            r for r in leaf_nodes
            if r not in (0, diary_room, exit_room_id) and r not in key_fragment_rooms
        ]
        if charm_candidates:
            charm_room_id = random.choice(charm_candidates)
            charm_room = self.mansion[charm_room_id]
            back_dir, parent_id = next(iter(charm_room.edges.items()))
            block_dir = next(d for d, t in self.mansion[parent_id].edges.items() if t == charm_room_id)

            charm_room.name = CHARM_ROOM
            charm_room.hiding_spot = CHARM_ROOM_HIDING_SPOT  # LƯU Ý ĐỒNG BỘ: mọi phòng phải có chỗ trốn
            charm_room.items.append("charm")
            self.vine_blocks[(parent_id, block_dir)] = VINE_DURABILITY_MAX
        # Nếu bản đồ hiếm khi không có phòng lá nào hợp lệ (toàn phòng bị chiếm bởi
        # diary/exit/key) thì bỏ qua Phòng Bùa cho ván đó - an toàn tuyệt đối, không kẹt game.

    def move(self, direction: str, actor_name: str | None = None):
        who = self._who(actor_name)

        # MỚI: Dây Leo chặn lối (đối chiếu CommonEvents.json "Đám dây leo này đã chặn
        # con đường phía trước..." + biến 261 "Độ Bền Dây Leo：x/10"). Kiểm tra TRƯỚC cả
        # tường thường, vì về mặt đồ thị cạnh này vẫn tồn tại (không phải ngõ cụt) - chỉ
        # là chưa đốt xong nên chưa qua được.
        vine_key = (self.current_room, direction)
        vine_left = self.vine_blocks.get(vine_key, 0)
        if vine_left > 0:
            if self.state == "chasing":
                self._capture(f"ĐƯỜNG CỤT! Đám dây leo vẫn chặn lối, {who} không kịp thoát khỏi móng vuốt phía sau...")
            else:
                self.log = (
                    f"{VINE_BLOCK_LINE}\n"
                    f"*(Đốt bằng Diêm hoặc phá bằng vũ khí để dọn đường — Độ Bền Dây Leo còn: "
                    f"{vine_left}/{VINE_DURABILITY_MAX})*"
                )
            return

        if direction not in self.mansion[self.current_room].edges:
            if self.state == "chasing":
                self._capture(f"ĐƯỜNG CỤT! {who} hoảng loạn quay lại nhưng móng vuốt của nó đã cắm phập vào ngực {'bạn' if who == 'Bạn' else 'cả nhóm'}...")
            else:
                self.log = "❌ Phía đó là bức tường lạnh ngắt, không có lối đi."
            return

        self.current_room = self.mansion[self.current_room].edges[direction]
        room = self.mansion[self.current_room]

        if self.state == "chasing":
            self.chase_dist += 1
            if self.chase_dist >= 3:
                self.state = "playing"
                self.chase_dist = 0
                self.log = f"{who} lao vào **{room.name}** và nấp chặt vào một góc. Tiếng bước chân thình thịch đi qua... Đã cắt đuôi được nó!\n{random.choice(ESCAPE_RELIEF_LINES)}"
            else:
                self.log = f"{who} cắm đầu chạy sang **{room.name}**! Tiếng gầm gừ quái dị vẫn đang đuổi sát phía sau..."
        elif room.id == self.exit_room_id:
            # MỚI: Cửa Đại Sảnh giờ cần Chìa Khóa Dị Giới (Items.json id23, ghép từ 2
            # Mảnh Chìa Khóa) mới mở được - TRƯỚC ĐÂY bot bỏ sót hẳn ổ khóa này, chạm
            # phòng là kết thúc ván ngay. Chưa đủ khóa thì chỉ đứng nhìn cửa, phải quay
            # lại tìm nốt Mảnh Chìa Khóa còn thiếu, HOẶC phá thẳng ổ khóa bằng vũ khí
            # (đối chiếu CE118 "★玄関扉" - xem break_lock() bên dưới, self.lock_broken).
            if not self.inventory.get("otherworld_key", False) and not self.lock_broken:
                self.log = f"{who} đẩy thử cánh cửa nặng nề của Sảnh Chính...\n\n{EXIT_LOCKED_LINE}"
                return
            # ĐỐI CHIẾU BẢN GỐC: chạm 玄関扉/Sảnh Chính khi KHÔNG bị đuổi = tới được
            # cửa thoát. Nếu có đồng hành -> mở màn lựa chọn Giải Cứu/Bỏ Lại (EDxxx判定
            # gốc). Nếu đi một mình -> thẳng vào ENDING 0 "Bình Minh Mới" (CE237).
            if self.companion:
                self.state = "trust_choice"
                c_name = MAID_DATA[self.companion]["name"]
                self.log = (
                    f"{who} và **{c_name}** cuối cùng cũng đẩy được cánh cửa **Sảnh Chính** ra ngoài trời.\n\n"
                    f"*\"...Trăng non. Đó là ánh sáng lạc lối trong bóng tối sâu thẳm nhất.\"*\n\n"
                    f"Bạn có thể tin tưởng **{c_name}** không... hay bạn đang bị lừa?"
                )
            else:
                self._resolve_ending("solo")
        else:
            self.light = max(0, self.light - 10)
            self.log = f"{who} trổ bước sang **{room.name}**.\n"
            
            # Ánh Sáng càng thấp thì Nỗi Sợ tăng càng nhanh (đúng như lời cảnh báo đã đưa ra
            # ở tooltip prologue_3: "Tinh Thần suy giảm nhanh trong khu vực không ánh sáng").
            if self.light <= 30:
                base_gain = 15
            elif self.light <= 60:
                base_gain = 10
            else:
                base_gain = 5

            if self.companion == self.imposter:
                gained = self._gain_fear(base_gain + 10)
                if gained > 0:
                    self.log += f"*(Cả nhóm cảm thấy luồng khí lạnh buốt gáy từ người đi cạnh mình... Nỗi sợ +{gained})*\n"
                if random.random() < 0.3:
                    self.log += f"*{random.choice(AMBIENT_UNEASE_LINES)}*\n"
            else:
                gained = self._gain_fear(base_gain)
                if base_gain > 5 and gained > 0:
                    self.log += f"*(Bóng tối vây quanh khiến cả nhóm hoảng loạn hơn... Nỗi sợ +{gained})*\n"

            # MỚI: "Hầu Gái đi lạc" (đối chiếu CE169-172 "--<Tên>失踪中") - nếu đang có đồng
            # hành đi cùng, mỗi lượt di chuyển có 1 xác suất nhỏ cô ấy đột ngột tách nhóm.
            # Trong lúc "mất tích", Nỗi Sợ rỉ ra dần mỗi lượt và rủi ro bị quái vật phát
            # hiện tăng lên (đi một mình, thiếu người cảnh giới) - TRƯỚC ĐÂY đồng hành chỉ
            # đổi khi người chơi tự bấm nút, không bao giờ tự rời đi.
            extra_chase_chance = 0.0
            if self.stray_turns_left > 0:
                self.stray_turns_left -= 1
                drip = self._gain_fear(STRAY_FEAR_PER_TURN)
                extra_chase_chance = STRAY_CHASE_CHANCE_BONUS
                if drip > 0:
                    self.log += f"\n*(...vẫn chưa thấy {MAID_DATA[self.stray_companion]['name']} quay lại. Nỗi Sợ +{drip})*"
                if self.stray_turns_left <= 0:
                    returned = MAID_DATA[self.stray_companion]
                    self.companion = self.stray_companion
                    self.log += f"\n🤝 **{returned['name']}**: *\"{returned['stray_return']}\"*"
                    self.stray_companion = None
            elif self.companion and random.random() < STRAY_CHANCE:
                leaving = MAID_DATA[self.companion]
                self.stray_companion = self.companion
                self.companion = None
                self.stray_turns_left = random.randint(STRAY_TURNS_MIN, STRAY_TURNS_MAX)
                self.log += f"\n🤝 **{leaving['name']}**: *\"{leaving['stray_leave']}\"*"

            if random.random() < (0.15 + extra_chase_chance):
                self.state = "chasing"
                self.chase_dist = 0
                self.log += f"\n⚠️ BÁO ĐỘNG! Một bóng đen quái dị vặn vẹo xuất hiện ở góc phòng! NÓ ĐANG LAO ĐẾN! CHẠY NGAY!"
            elif room.maid_here:
                maid = MAID_DATA[room.maid_here]
                self.log += f"\nCả nhóm bắt gặp **{maid['name']}** đang đứng ở đây."
            elif self.companion and random.random() < AMBIENT_COMFORT_CHANCE:
                self._ambient_comfort_event()
            elif random.random() < SLIP_CHANCE:
                # MỚI: "Trượt vỏ chuối / rớt đồ" (đối chiếu CE242/246) - xem khối ghi chú
                # trong data/maid_assets.py. TRƯỚC ĐÂY hoàn toàn không có cơ chế này.
                self._slip_event(who)
            elif random.random() < 0.08:
                self.log += f"\n{random.choice(FALSE_ALARM_LINES)}"

        if self.fear >= 100 and self.state not in ("ended", "trust_choice"):
            self._die(self.log)

    def _gain_fear(self, amount: int, cap: int = 100) -> int:
        """MỚI: cộng Nỗi Sợ, nhưng nếu đang mang Bùa Cừu (Items.json id15: 'Sẽ gánh tổn
        thương Tinh Thần cho bạn. Tới khi nó không chịu nổi nữa…') thì lá bùa hấp thụ
        TRƯỚC, cả nhóm chỉ chịu phần dư nếu bùa không gánh nổi hết. Trả về phần Nỗi Sợ
        THỰC SỰ được cộng vào self.fear, để log hiển thị đúng số đã bị bùa che chắn.
        MỚI: `amount` đầu vào được nhân với self.fear_mult TRƯỚC KHI bùa hấp thụ - đối
        chiếu CE175/186 "罪悪感" gốc, nơi Độ Khó (switch 347/348/349) nhân hệ số vào MỌI
        lượng Nỗi Sợ/Tội Lỗi cộng thêm, không riêng gì tội lỗi."""
        amount = round(amount * self.fear_mult)
        charm = self.inventory.get("charm_durability", 0)
        if charm > 0 and amount > 0:
            absorbed = min(charm, amount)
            self.inventory["charm_durability"] -= absorbed
            amount -= absorbed
            if self.inventory["charm_durability"] <= 0:
                self.log += f"\n{CHARM_TORN_LINE}"
            else:
                self.log += f"\n{CHARM_ABSORB_LINE} *(-{absorbed} Nỗi Sợ được Bùa gánh)*"
        if amount > 0:
            self.fear = min(cap, self.fear + amount)
        return amount

    def _capture(self, message: str):
        """Bị quái vật tóm được trực tiếp (đường cụt lúc đang bị đuổi / trốn thất bại).
        ĐỐI CHIẾU BẢN GỐC CE163 'メイド一言・捕捉後': game gốc không giết nhân vật ngay khi bị
        tóm - có 1 tỉ lệ (CAPTURE_SURVIVAL_CHANCE) chỉ ngất xỉu rồi tỉnh lại, kèm 1 câu thoại
        trấn an riêng theo đồng hành hiện tại, ván chơi vẫn tiếp tục. Trượt tỉ lệ này thì xử lý
        y hệt _die() như trước (không thay đổi hành vi mặc định, chỉ mở thêm 1 khả năng sống).
        LƯU Ý: chỉ dùng hàm này cho đúng tình huống "bị tóm khi đang chạy trốn" - cái chết do
        Nỗi Sợ cạn kiệt (fear>=100) hay bị vạch mặt nhầm người vẫn dùng _die() thẳng, vì đó là
        2 kiểu chết khác về mặt cốt truyện, bản gốc cũng không áp dụng CE163 cho 2 trường hợp đó."""
        if random.random() >= CAPTURE_SURVIVAL_CHANCE:
            self._die(message)
            return

        self.state = "playing"
        self.chase_dist = 0
        self.light = max(0, self.light - 15)

        if self.companion:
            c_name = MAID_DATA[self.companion]["name"]
            line = FAINT_SURVIVE_LINES.get(self.companion, FAINT_SURVIVE_SOLO_LINE)
            faint_line = f"💬 **{c_name}**: *\"{line}\"*"
        else:
            faint_line = f"*\"{FAINT_SURVIVE_SOLO_LINE}\"*"

        self.log = (
            f"{message}\n\n"
            f"...Bóng tối phủ trùm lấy cả nhóm... rồi mọi thứ chìm vào im lặng.\n\n"
            f"...Không. Vẫn còn thở. Chỉ là ngất xỉu trong chốc lát, chứ chưa chết.\n\n"
            f"{faint_line}"
        )
        # Ngất xỉu xong tỉnh dậy vẫn hoảng loạn tột độ (gần kịch trần Nỗi Sợ) - nhưng KHÔNG
        # chết, khác hẳn _die(). Gọi SAU khi self.log đã dựng xong vì _gain_fear() có thể
        # nối thêm dòng "Bùa Cừu hấp thụ/rách đôi" vào self.log (nếu đang mang Bùa Cừu).
        self._gain_fear(25, cap=95)

    def _ambient_comfort_event(self):
        """Sự kiện ngẫu nhiên "an ủi/mời nước" - ĐỐI CHIẾU BẢN GỐC CE189 '-励まし' + CE190
        '-ジュースあげる', cả hai được CE182 '★ランダムイベント' roll ra ngẫu nhiên xen giữa lúc
        đi lại (KHÔNG phải hành động người chơi tự bấm - đã sửa lại đúng bản gốc theo phản hồi
        của bạn). Gộp chung "an ủi" và "mời nước" thành 1 sự kiện duy nhất như đã thống nhất.

        QUAN TRỌNG - đối chiếu CE189/190: phần hồi Sanity (biến 114 ★正気度, tức Nỗi Sợ trong
        bot) chỉ thực thi khi switch 89 "闇と行動中" (đang đi cùng Kẻ Giả Mạo) đang TẮT. Nếu
        đồng hành hiện tại chính là imposter, chỉ có đoạn thoại rỗng/gượng gạo hiện ra
        (FAKE_COMFORT_LINES) mà KHÔNG hồi Nỗi Sợ - tạo gợi ý ngầm giống bản gốc."""
        maid = MAID_DATA[self.companion]

        if self.companion == self.imposter:
            self.log += f"\n🤗 **{maid['name']}**: *\"{random.choice(FAKE_COMFORT_LINES)}\"*"
        else:
            heal = random.randint(10, 20)
            self.fear = max(0, self.fear - heal)
            self.log += f"\n🤗 **{maid['name']}**: *\"{maid['comfort']}\"*\n*(Nỗi Sợ -{heal})*"

    def _slip_event(self, who: str):
        """MỚI: "Trượt vỏ chuối / rớt đồ" - đối chiếu CE242 "-マッチばらまく" (xui, mất bớt
        Diêm) / CE246 "-マッチ拾う" (hên, "trong cái rủi có cái may" tìm thêm được Diêm) -
        cả 2 sự kiện gốc đều là nhân vật vấp ngã khi di chuyển, kèm 1 đoạn thoại phản ứng
        RIÊNG theo từng đồng hành hiện tại (nếu có). TRƯỚC ĐÂY move()/search() không có bất
        kỳ khả năng mất/được thêm Diêm ngẫu nhiên nào cả."""
        if random.random() < SLIP_LOSE_WEIGHT:
            if self.inventory["matches"] <= 0:
                self.log += f"\n{SLIP_LOSE_LINE_EMPTY.format(who=who)}"
            else:
                amount = min(self.inventory["matches"], random.randint(SLIP_LOSE_MIN, SLIP_LOSE_MAX))
                self.inventory["matches"] -= amount
                self.log += f"\n{SLIP_LOSE_LINE.format(who=who, amount=amount)}"
        else:
            amount = random.randint(SLIP_GAIN_MIN, SLIP_GAIN_MAX)
            self.inventory["matches"] += amount
            self.log += f"\n{SLIP_GAIN_LINE.format(who=who, amount=amount)}"

        if self.companion:
            maid = MAID_DATA[self.companion]
            reactions = maid.get("slip_react")
            if reactions:
                self.log += f"\n💬 **{maid['name']}**: *\"{random.choice(reactions)}\"*"

    def _die(self, message: str):
        """Đặt state='dead' và luôn kèm 1 mẹo Game Over ngẫu nhiên (đối chiếu bản gốc
        CE136 'ゲームオーバー' - đã diễn giải lại/rút gọn, không dịch nguyên văn)."""
        self.state = "dead"
        self.log = f"{message}\n\n{random.choice(GAME_OVER_TIPS)}"

    def _resolve_ending(self, key: str):
        """Tra ENDINGS[key] và khóa ván chơi vào state 'ended'. `key` là 'solo' hoặc
        '<maid_id>_<human|dark>_<rescue|abandon>' (xem data/maid_assets.py::ENDINGS)."""
        self.ending_key = key
        ending = ENDINGS[key]
        self.state = "ended"
        self.log = f"**{ending['title']}**\n🏅 *Thành Tích: {ending['achievement']}*\n\n{ending['text']}"

    def _resolve_win(self, key: str, **fmt):
        """Tra ENDINGS[key] và khóa ván chơi vào state 'won' - dùng cho 2 kết thúc THẮNG
        đạt được NGAY TẠI CHỖ qua hành động 🗡️ Chỉ Điểm đúng kẻ giả mạo (key
        'expose_true'/'expose_normal'), khác nhánh 17 ending ở Sảnh Chính (_resolve_ending,
        state='ended'). TRƯỚC ĐÂY 2 kết thúc này viết text CỨNG ngay trong interact() và
        KHÔNG gán self.ending_key - không đồng bộ với hệ thống thành tích của 17 ending
        kia. Nay dùng chung ENDINGS + luôn gán ending_key giống hệt _resolve_ending(),
        chỉ khác state khóa lại là 'won' (thắng tại chỗ) thay vì 'ended' (thoát ra ngoài).
        `**fmt` được .format() vào ending['text'] (vd. who=..., name=...) vì 2 ending này
        cần chèn động tên người thắng/tên kẻ bị vạch mặt, khác 17 ending Sảnh Chính vốn
        có text cố định hoàn toàn."""
        self.ending_key = key
        ending = ENDINGS[key]
        self.state = "won"
        text = ending["text"].format(**fmt) if fmt else ending["text"]
        self.log = f"**{ending['title']}**\n🏅 *Thành Tích: {ending['achievement']}*\n\n{text}"

    def choose_trust(self, trust: bool, actor_name: str | None = None):
        """Lựa chọn cuối cùng ở Sảnh Chính: Giải Cứu (trust=True) hay Bỏ Lại (trust=False)
        người đồng hành. Đây chính là nhánh A/B (EDxxx判定) của game gốc - kết hợp với
        companion có phải imposter hay không (Người/闇) sẽ ra đúng 1 trong 16 ending."""
        if self.state != "trust_choice" or not self.companion:
            return
        maid_id = self.companion
        is_dark = maid_id == self.imposter
        key = f"{maid_id}_{'dark' if is_dark else 'human'}_{'rescue' if trust else 'abandon'}"
        self._resolve_ending(key)

    def hide(self, actor_name: str | None = None):
        if self.state != "chasing": return
        who = self._who(actor_name)
        room = self.mansion[self.current_room]
        
        success_chance = max(0.3, 0.9 - (self.fear / 100.0) * 0.6)
        self.log = f"{who} nín thở chui vào **{room.hiding_spot}**... Tiếng lết chân quái dị chậm rãi tiến vào phòng..."
        
        if random.random() < success_chance:
            self.state = "playing"
            self.chase_dist = 0
            self.fear = max(0, self.fear - 10)
            self.log += f"\nNó khịt mũi đánh hơi một lúc, rồi gầm gừ bỏ đi. Cả nhóm an toàn chui ra ngoài.\n{random.choice(ESCAPE_RELIEF_LINES)}"
        else:
            self._capture(self.log + "\nVì quá hoảng sợ, ai đó lỡ phát ra tiếng thở dốc. Cánh cửa đột ngột bị xé toạc ra...")

    def search(self, actor_name: str | None = None):
        who = self._who(actor_name)
        room = self.mansion[self.current_room]
        if room.searched: 
            self.log = "🔍 Phòng này đã bị lục tung rồi."
            return
        
        room.searched = True
        self.light = max(0, self.light - 5)
        
        if not room.items:
            self.log = f"🔍 {who} chẳng tìm thấy gì ngoài lớp bụi dày."
            return
        
        found = []
        if "diary" in room.items:
            self.inventory["diary"] = True
            found.append("📓 **Nhật Ký Cũ** (Manh mối ẩn)")
        if "candle" in room.items:
            self.inventory["candles"] += 1
            found.append("🕯️ **Nến**")
        # MỚI: Diêm (đốt Dây Leo/Nến), Mảnh Chìa Khóa (ghép Chìa Khóa Dị Giới), Bùa Cừu
        # (gánh Nỗi Sợ) - xem khối ghi chú puzzle trong data/maid_assets.py.
        if "match" in room.items:
            self.inventory["matches"] += 1
            found.append("🔥 **Diêm**")
        if "key_fragment" in room.items:
            self.inventory["key_fragments"] += 1
            found.append(f"🗝️ **Mảnh Chìa Khóa** ({self.inventory['key_fragments']}/2)")
        if "charm" in room.items:
            self.inventory["charm_durability"] = CHARM_DURABILITY_MAX
            found.append("🐑 **Bùa Cừu**")
        # MỚI: Vũ khí (Súng Lục/Rìu/Búa Tạ) - dùng phá Dây Leo/Khóa thay cho Diêm/Chìa Khóa.
        # Chỉ giữ 1 món tại 1 thời điểm (đúng tinh thần "vũ khí cùn" phụ trợ, không phải
        # trọng tâm), nhặt món mới sẽ thay thế món cũ nếu mạnh hơn.
        if "weapon" in room.items:
            new_weapon = random.choice(list(WEAPON_DATA.keys()))
            current = self.inventory.get("weapon")
            if not current or WEAPON_DATA[new_weapon]["power_max"] > WEAPON_DATA[current]["power_max"]:
                self.inventory["weapon"] = new_weapon
                found.append(f"{WEAPON_DATA[new_weapon]['emoji']} **{WEAPON_DATA[new_weapon]['name']}**")
            else:
                found.append(f"{WEAPON_DATA[new_weapon]['emoji']} {WEAPON_DATA[new_weapon]['name']} (đã có vũ khí tốt hơn, bỏ qua)")

        self.log = f"🔍 {who} tìm thấy: {', '.join(found)}!"

        if self.inventory["key_fragments"] >= 2 and not self.inventory["otherworld_key"]:
            self.inventory["otherworld_key"] = True
            self.log += f"\n{KEY_FRAGMENT_MERGE_LINE}"

    def use_candle(self, actor_name: str | None = None):
        who = self._who(actor_name)
        if self.inventory["candles"] <= 0: 
            self.log = "❌ Không còn nến!"
            return
        self.inventory["candles"] -= 1
        self.light = 100
        self.fear = max(0, self.fear - 35)
        self.log = f"🕯️ {who} đánh lửa. Ánh nến xua tan màn đêm rợn ngợp. (Light 100, Fear -35)"

    def vine_blocked_here(self) -> int:
        """MỚI: helper CÔNG KHAI cho cogs/maid_in_the_dark.py - trả về độ bền Dây Leo còn
        lại chặn 1 cạnh xuất phát từ phòng hiện tại (0 nếu không có cạnh nào bị chặn),
        dùng để quyết định có hiện nút '🔥 Đốt Dây Leo' hay không."""
        key = self._current_vine_key()
        return self.vine_blocks.get(key, 0) if key else 0

    def _current_vine_key(self):
        """Trả về (room_id, direction) của cạnh Dây Leo ĐANG chặn xuất phát từ phòng hiện
        tại (nếu có), dùng chung cho burn_vines() và cogs/maid_in_the_dark.py (hiện nút
        '🔥 Đốt Dây Leo' đúng lúc)."""
        for d in self.mansion[self.current_room].edges:
            key = (self.current_room, d)
            if self.vine_blocks.get(key, 0) > 0:
                return key
        return None

    def burn_vines(self, actor_name: str | None = None):
        """MỚI: đốt Dây Leo chặn lối bằng Diêm - đối chiếu CommonEvents.json biến 261
        'Độ Bền Dây Leo：x/10', mỗi lần dùng Diêm chỉ đốt được 1 phần, phải lặp lại nhiều
        lần mới thông đường ('Phải mất rất nhiều diêm, đám dây leo mới thành tro bụi.')."""
        if self.state != "playing":
            return
        who = self._who(actor_name)
        vine_key = self._current_vine_key()
        if vine_key is None:
            return
        if self.inventory["matches"] <= 0:
            self.log = VINE_NO_MATCH_LINE
            return

        self.inventory["matches"] -= 1
        self.vine_blocks[vine_key] = max(0, self.vine_blocks[vine_key] - random.randint(VINE_BURN_MIN, VINE_BURN_MAX))
        self.log = f"🔥 {who} {random.choice(VINE_BURN_LINES)}"
        if self.vine_blocks[vine_key] <= 0:
            self.log += f"\n{VINE_CLEARED_LINE}"
        else:
            self.log += f"\n*(Độ Bền Dây Leo còn lại: {self.vine_blocks[vine_key]}/{VINE_DURABILITY_MAX} — còn {self.inventory['matches']} Diêm)*"

    def break_vines(self, actor_name: str | None = None):
        """MỚI: cách thứ 2 để xử lý Dây Leo - "Phá Nó" bằng vũ khí thay vì "Đốt Nó" bằng
        Diêm (đối chiếu CE258 "-草の壁" gốc, lựa chọn "Phá Nó"/"Đốt Nó"/"Không làm gì").
        Nếu đồng hành hiện tại là Lucy, cô ấy tự rút kiếm chặt MIỄN PHÍ - đối chiếu switch
        299 kiểm tra Lucy TRƯỚC KHI game gốc hiện lựa chọn, tương tác RIÊNG chỉ Lucy mới
        có. TRƯỚC ĐÂY bot chỉ có đúng 1 cách (đốt bằng Diêm), Lucy không có gì đặc biệt."""
        if self.state != "playing":
            return
        who = self._who(actor_name)
        vine_key = self._current_vine_key()
        if vine_key is None:
            return

        if self.companion == "lucy":
            self.vine_blocks[vine_key] = 0
            self.log = LUCY_VINE_FREE_LINE
            return

        if not self.inventory.get("weapon"):
            self.log = WEAPON_NO_WEAPON_LINE
            return

        weapon = WEAPON_DATA[self.inventory["weapon"]]
        power = random.randint(weapon["power_min"], weapon["power_max"])
        self.vine_blocks[vine_key] = max(0, self.vine_blocks[vine_key] - power)
        self.log = WEAPON_BREAK_PROGRESS_LINE.format(
            who=who, weapon=f"{weapon['emoji']} {weapon['name']}",
            left=self.vine_blocks[vine_key], max=VINE_DURABILITY_MAX,
        )
        if self.vine_blocks[vine_key] <= 0:
            self.log += f"\n{WEAPON_BREAK_CLEARED_VINE_LINE}"

    def break_lock(self, actor_name: str | None = None):
        """MỚI: cách thứ 2 để mở Cửa Đại Sảnh - "Phá khóa" bằng vũ khí thay vì ghép đủ 2
        Mảnh Chìa Khóa (đối chiếu CE118 "★玄関扉" gốc, lựa chọn "Mở Nó"/"Phá khóa"/"Không
        làm gì"). TRƯỚC ĐÂY dù chính URL_TIPS["lock"] trong bot đã ngầm nhắc "2 cách mở Cửa
        Đại Sảnh: tìm chìa khóa hoặc phá khóa", code chỉ làm đúng 1 cách (ghép chìa khóa).
        LƯU Ý QUY MÔ: xem ghi chú EXIT_LOCK_DURABILITY_MAX trong data/maid_assets.py - rút
        gọn thang độ bền gốc /100 xuống /30 cho vừa nhịp chơi theo lượt."""
        room = self.mansion[self.current_room]
        if room.id != self.exit_room_id or self.inventory.get("otherworld_key") or self.lock_broken:
            return
        who = self._who(actor_name)
        if not self.inventory.get("weapon"):
            self.log = WEAPON_NO_WEAPON_LINE
            return

        if self.exit_lock_durability is None:
            self.exit_lock_durability = EXIT_LOCK_DURABILITY_MAX

        weapon = WEAPON_DATA[self.inventory["weapon"]]
        power = random.randint(weapon["power_min"], weapon["power_max"])
        self.exit_lock_durability = max(0, self.exit_lock_durability - power)
        self.log = WEAPON_BREAK_PROGRESS_LINE.format(
            who=who, weapon=f"{weapon['emoji']} {weapon['name']}",
            left=self.exit_lock_durability, max=EXIT_LOCK_DURABILITY_MAX,
        )
        if self.exit_lock_durability <= 0:
            self.lock_broken = True
            self.log += f"\n{WEAPON_BREAK_CLEARED_LOCK_LINE}"

    def give_charm(self, actor_name: str | None = None):
        """MỚI: Tặng Bùa Cừu cho đồng hành hiện tại (đối chiếu CommonEvents.json 【TẶNG】
        Bùa Cừu 1). Chủ yếu là hành động tường thuật gắn kết - Nỗi Sợ vẫn là chỉ số DÙNG
        CHUNG của cả nhóm (xem docstring MaidGame) nên lá bùa vẫn gánh Nỗi Sợ y hệt như
        khi tự mang, bất kể đang "cầm" bởi ai."""
        if self.inventory.get("charm_durability", 0) <= 0 or not self.companion:
            self.log = CHARM_NONE_LINE
            return
        c_name = MAID_DATA[self.companion]["name"]
        self.log = CHARM_GIVE_LINE.format(name=f"**{c_name}**")

    def interact(self, action: str, target_type: str = "room", actor_name: str | None = None):
        who = self._who(actor_name)
        room = self.mansion[self.current_room]
        maid_id = room.maid_here if target_type == "room" else self.companion
        if not maid_id: return
        maid = MAID_DATA[maid_id]

        if action == "talk":
            if maid_id == self.imposter and random.random() < 0.25:
                quote = random.choice(IMPOSTER_HINTS)
            else:
                quote = random.choice(maid["quotes"])
            self.log = f"💬 **{maid['name']}**: *\"{quote}\"*"

        elif action == "observe":
            if maid_id == self.imposter and random.random() < 0.35:
                obs = random.choice(IMPOSTER_OBS_HINTS)
            else:
                obs = maid["obs"]
            self.log = f"👁️ **Quan sát**: {obs}"

        elif action == "follow":
            self.companion = maid_id
            room.maid_here = None
            self.log = f"🤝 **{maid['name']}**: *\"{maid['follow']}\"*\n({who} để cô ấy đi theo cả nhóm)"

        elif action == "reject":
            self.log = f"👋 **{maid['name']}**: *\"{maid['reject']}\"*\n(Cô ấy ở lại trong phòng)"
            # MỚI: đối chiếu CE175 "罪悪感（大" - từ chối 1 Hầu Gái cộng thẳng Nỗi Sợ ngay
            # lập tức (mức cộng nhân theo Độ Khó qua _gain_fear). TRƯỚC ĐÂY hành động này
            # không cộng Nỗi Sợ chút nào dù GAME_OVER_TIPS đã ngầm nhắc cơ chế này.
            gained = self._gain_fear(GUILT_REJECT_BASE)
            if gained > 0:
                self.log += f"\n{GUILT_REJECT_LINE.format(amount=gained)}"

        elif action == "swap":
            old_maid_id = self.companion
            old_maid = MAID_DATA[old_maid_id]
            self.companion = maid_id
            room.maid_here = old_maid_id
            self.log = f"💔 **{old_maid['name']}**: *\"{old_maid['swapped']}\"*\n🤝 **{maid['name']}**: *\"{maid['follow']}\"*\n({who} đã đổi người đồng hành)"
            # MỚI: đối chiếu CE186 "罪悪感（小" - đổi đồng hành cũng gánh 1 phần tội lỗi,
            # nhẹ hơn từ chối hẳn (GUILT_SWAP_BASE < GUILT_REJECT_BASE).
            gained = self._gain_fear(GUILT_SWAP_BASE)
            if gained > 0:
                self.log += f"\n{GUILT_SWAP_LINE.format(amount=gained)}"

        elif action == "accuse":
            if maid_id == self.imposter:
                # SỬA: trước đây 2 kết thúc này viết text CỨNG ngay tại đây và không gán
                # ending_key - nay tra từ ENDINGS qua _resolve_win() để đồng bộ với hệ
                # thống thành tích/achievement của 17 ending Sảnh Chính (xem ghi chú
                # "HỆ THỐNG 19 KẾT THÚC" trong data/maid_assets.py).
                key = "expose_true" if self.inventory["diary"] else "expose_normal"
                self._resolve_win(key, who=who, name=f"**{maid['name']}**")
            else:
                self._die(f"{who} chĩa vũ khí vào **{maid['name']}**. Cô ấy khóc lóc van xin... Đột nhiên, móng vuốt lạnh toát đâm xuyên ngực từ phía sau. Kẻ giả mạo thật sự đang đứng ngay sau lưng cả nhóm!")