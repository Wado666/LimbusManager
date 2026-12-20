"""core/field_position.py

Hệ "Vị Trí Chiến Trường" (Field Position) — tọa độ 3D + khoảng cách + địa hình nước.
TÁCH RIÊNG hoàn toàn khỏi core/battle.py — `/fight` cũ KHÔNG đụng gì tới file này,
KHÔNG có khái niệm vị trí/khoảng cách.

Người dùng thật hiện tại: cogs/personal_skills.py (Đấu Ma Pháp — `!move`, tự động kích
hoạt theo config.FIELD_CHANNEL_IDS, xem docstring đầu file đó).

⚠️ (Đã xoá) cogs/field_duel.py — 1 chế độ PvP field độc lập từng dùng module này (thách
đấu riêng qua `!field_start`, HP/sát thương giả lập, không đụng Identity/Skill thật) —
KHÔNG có mặt trong main.py::setup_hook() nên chưa từng thật sự chạy, đã bị xoá hẳn khỏi
repo (cùng core/field_duel_state.py, core/field_map_render.py) để tránh trùng tên lệnh
`!move` với cogs/personal_skills.py. Nếu bạn thấy comment nào khác trong repo còn nhắc
tên file này, đó chỉ là tàn dư docstring, không phải phụ thuộc thật.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/action_slots.py,
core/coin_types.py. Nơi gọi (cogs/personal_skills.py) tự lo build embed hiển thị (dịch
toạ độ số sang "Bắc X, Đông Y" + tên tầng, xem describe_position() cuối file).

===================================================================
HỆ TOẠ ĐỘ (đã chốt với người dùng — xem lịch sử trao đổi):
===================================================================
    x — trục Đông (Đông+, Tây-)       — bước chân, số nguyên, 0 = mép Tây bản đồ.
    y — trục Bắc (Bắc+, Nam-)         — bước chân, số nguyên, 0 = mép Nam bản đồ.
    z — trục cao độ/tầng              — số nguyên, 0 = Mặt Đất (mặc định cho MỌI ô
                                          không khai báo riêng), âm = xuống thấp (Đáy
                                          Nước/Đáy Hầm), dương = lên cao (Trên Không/
                                          Vách Đá).

    Khoảng cách 2 người = Euclidean 3D bình thường: sqrt(dx² + dy² + dz²).

Người chơi hiển thị KHÔNG BAO GIỜ thấy số x/y/z thô — nơi gọi luôn dùng
describe_position()/describe_distance() ở cuối file để dịch sang "Bắc 4, Đông 2 (🌍 Mặt
Đất)" như đã thống nhất, giữ đúng cảm giác fantasy thay vì toạ độ toán học khô khan.

===================================================================
ĐỊA HÌNH — 3 loại depth trên MỖI Ô (x, y), ĐỘC LẬP với z:
===================================================================
    "land"    🟩 Đất Liền   — di chuyển tốc độ chuẩn, không giới hạn gì.
    "shallow" 🟦 Nước Nông  — băng qua được BÌNH THƯỜNG, nhưng chậm hơn
                              (SHALLOW_SPEED_MULT, mặc định x0.5).
    "deep"    🟥 Nước Sâu   — KHÔNG băng qua được bằng di chuyển thường (resolve_move()
                              chặn lại, trả blocked=True) — bắt buộc đang có buff
                              "cross_deep_water" (từ Kỹ Năng, xem MOVEMENT_SKILLS bên
                              dưới) mới qua được.

1 zone nước có thể kèm theo `tầng` riêng (z_range) cho trường hợp bản đồ có cả khái
niệm "Đáy Sông" thấp hơn "Mặt Nước" — z_range là TUỲ CHỌN, bỏ trống thì zone đó áp dụng
cho MỌI z (coi như "cột nước" xuyên suốt từ đáy lên mặt, đủ dùng cho hầu hết kênh không
cần phân tầng cao độ chi tiết).
"""
from dataclasses import dataclass, field

# ---------------------------------------------------------------
# Hằng số tốc độ / khoảng cách
# ---------------------------------------------------------------
BASE_MOVE_PER_TURN = 3          # số bước chân đi được / lượt trên Đất Liền, không buff.
SHALLOW_SPEED_MULT = 0.5        # Nước Nông chậm hơn Đất Liền — làm tròn XUỐNG, tối thiểu 1 bước.
DASH_SPEED_MULT = 3.0           # "Phi Thân" / "Thuỷ Lưu Tiễn" — tăng tốc x3 (khớp effect text gốc).

DEPTH_LAND = "land"
DEPTH_SHALLOW = "shallow"
DEPTH_DEEP = "deep"

DEPTH_DISPLAY = {
    DEPTH_LAND: "🟩 Đất Liền",
    DEPTH_SHALLOW: "🟦 Nước Nông",
    DEPTH_DEEP: "🟥 Nước Sâu",
}

# Tên tầng z hiển thị — dịch số z sang tên, KHÔNG hiện số thô (xem docstring đầu file).
# z lạ không khớp mốc nào -> describe_position() tự làm tròn về mốc gần nhất.
Z_TIER_NAMES: list[tuple[int, str]] = [
    (2, "🌤️ Trên Không"),
    (1, "🪨 Trên Vách Đá"),
    (0, "🌍 Mặt Đất"),
    (-1, "🌊 Mặt Nước"),      # z=-1 dùng riêng cho "đang đứng TRÊN mặt nước sâu nhờ buff
                               # cross_deep_water" — xem apply_move() nhánh Nước Sâu.
    (-2, "🕳️ Đáy Nước / Đáy Hầm"),
]


# ---------------------------------------------------------------
# Vùng địa hình + Bản đồ 1 kênh
# ---------------------------------------------------------------
@dataclass
class TerrainZone:
    """1 vùng chữ nhật trên bản đồ — x/y_range là (min, max) INCLUSIVE (bước chân),
    z_range là (min, max) INCLUSIVE hoặc None (áp dụng mọi z, xem docstring đầu file).
    `damage_per_turn` (mặc định 0) — sát thương % Max HP tự động mỗi lượt ĐỨNG TRONG
    zone này (dùng cho Sương Uế ở vùng-đất-cấm, xem data/channel_maps.py) — 0 nghĩa là
    zone nước bình thường, không gây hại, chỉ cản đường.

    🌹 GAI TĨNH (Briar Rose, Tầng 100 Vùng I) — 3 field MỚI, ĐỘC LẬP với `depth`/
    `damage_percent_per_turn` ở trên (1 ô có thể chồng NHIỀU TerrainZone, xem
    zones_at() — 1 zone gai thường KHÔNG cần đụng gì tới zone nước/depth sẵn có,
    chỉ thêm 1 lớp riêng đè lên):
      - `poison` (mặc định False) — ĐỨNG TRONG zone này bị nhiễm độc (nơi gọi tự áp
        status effect độc thật, module này KHÔNG biết gì về hệ status — chỉ trả flag
        qua hazard_poison_at(), xem docstring hazard_damage_percent_at() bên dưới để
        biết lý do tách riêng % dmg/lượt khỏi %HP mỗi tick độc).
      - `blocks_attack` (mặc định False) — ĐỨNG TRONG zone này KHÔNG thể ra đòn
        (`!atk`/`!kynang`) — nơi gọi tự chặn lệnh, module này KHÔNG đụng gì tới combat.
      - `instant_death` (mặc định False) — BƯỚC VÀO zone này (dù chỉ 1 ô, dù đi ngang
        qua giữa đường) là CHẾT NGAY LẬP TỨC — dùng cho "bụi gai cực kỳ rậm rạp" (khác
        gai thường chỉ gây damage_percent_per_turn/poison/blocks_attack). Module này
        KHÔNG tự trừ HP (không biết state combat) — chỉ trả `hit_instant_death=True`
        trong resolve_move(), nơi gọi (cogs/personal_skills.py) tự xử lý gục/tử vong
        qua ĐÚNG hàm damage thật của Babel (core/babel_tower.py), giữ nguyên nguyên
        tắc "field_position.py thuần vị trí, không chạm HP" của cả file này."""
    x_range: tuple[int, int]
    y_range: tuple[int, int]
    depth: str
    z_range: tuple[int, int] | None = None
    damage_percent_per_turn: float = 0.0
    poison: bool = False
    blocks_attack: bool = False
    instant_death: bool = False
    # 🌿 TƯỜNG DÂY LEO (Briar Rose, Tầng 100) — True = KHÔNG BƯỚC VÀO ĐƯỢC ô này (resolve_move()
    # dừng ngay trước ô đó, trả blocked_by_vine=True, giống cách Nước Sâu chặn nhưng KHÔNG có
    # buff nào vượt qua được). Chỉ chặn ĐI BỘ — không chặn tầm đánh/kỹ năng.
    blocks_movement: bool = False
    # 🌿 Chỉ ảnh hưởng HÌNH VẼ (core/field_map_render.py): True = vẽ ô này như tường dây leo
    # (xanh rêu + gạch chéo). Cơ chế do các cờ khác quyết định — Briar Rose dùng cờ này cùng
    # instant_death=True: trông như tường nhưng chạm vào là chết, KHÔNG chặn bước chân.
    vine_wall: bool = False
    # 🥀 Chỉ ảnh hưởng HÌNH VẼ: True = vẽ ô này như gai thường (tím hồng) nhưng KHÔNG có poison/
    # khoá đánh/sát thương nào — "gai giả" tạo lối an toàn ẩn trong bụi gai (Briar Rose). Đừng đặt
    # label cho zone này (label làm ô hiện tên trong !vitri, lộ luôn đây là ô an toàn).
    thorn_look: bool = False
    label: str = ""  # tên roleplay riêng của zone (VD "Khúc Sông Chính") — CHỈ để hiển thị.

    def contains(self, x: int, y: int, z: int = 0) -> bool:
        if not (self.x_range[0] <= x <= self.x_range[1]):
            return False
        if not (self.y_range[0] <= y <= self.y_range[1]):
            return False
        if self.z_range is not None and not (self.z_range[0] <= z <= self.z_range[1]):
            return False
        return True


@dataclass
class Gate:
    """1 vùng "Cổng" trên bản đồ — bước CHÂN vào bất kỳ ô nào trong x_range/y_range
    (INCLUSIVE, giống TerrainZone) tự động dịch chuyển người chơi sang ĐÚNG
    `target_position` (x, y, z) trên bản đồ `target_map_key`, KHÔNG cần lệnh riêng
    (`!move` bình thường tự kích hoạt nếu bước dừng của Ô cuối cùng rơi vào cổng — xem
    ChannelMap.gate_at() + core/field_position.py::apply_gate_teleport()).

    ⚠️ 2 CHIỀU nhưng KHÔNG TỰ SUY: mỗi Gate chỉ mô tả ĐÚNG 1 CHIỀU (map này -> map kia).
    Muốn cổng đi lại được cả 2 hướng, khai 2 entry Gate — 1 ở mỗi map, trỏ ngược lại
    nhau (xem data/channel_maps.py::_link_gate(), hàm tiện ích làm sẵn việc này cho 2
    map bất kỳ, tự thêm đúng 2 Gate cùng lúc).

    `label` — tên roleplay hiện trong thông báo lúc đi qua (VD "🚪 Cổng Rừng Già"),
    KHÔNG bắt buộc, để trống thì thông báo chỉ hiện tên map đích."""
    x_range: tuple[int, int]
    y_range: tuple[int, int]
    target_map_key: str
    target_position: tuple[int, int, int]
    z_range: tuple[int, int] | None = None
    label: str = ""

    def contains(self, x: int, y: int, z: int = 0) -> bool:
        if not (self.x_range[0] <= x <= self.x_range[1]):
            return False
        if not (self.y_range[0] <= y <= self.y_range[1]):
            return False
        if self.z_range is not None and not (self.z_range[0] <= z <= self.z_range[1]):
            return False
        return True


@dataclass
class ChannelMap:
    """Bản đồ 1 kênh — kích thước (width x height, tính bằng bước chân, x: 0..width-1,
    y: 0..height-1) + danh sách TerrainZone + điểm spawn mặc định cho 2 bên PvP.

    ⚠️ TÊN GỌI: field `map_key` (TRƯỚC ĐÂY là `channel_key`, đã đổi tên) là ID của 1
    BẢN ĐỒ DỮ LIỆU tĩnh (VD "rung_phu_thuy", "ham_mo") — KHÔNG PHẢI ID kênh Discord
    thật. `!field_start @đối_thủ <map_key>` chỉ CHỌN bản đồ nào dùng cho trận, hoàn
    toàn không liên quan tới việc trận đang chạy ở kênh Discord nào — 2 khái niệm ĐỘC
    LẬP nhau, đổi tên field để tránh nhầm 2 thứ này với nhau (tên cũ `channel_key` dễ
    khiến tưởng lầm đây là ID kênh Discord)."""
    map_key: str
    display_name: str
    width: int
    height: int
    zones: list[TerrainZone] = field(default_factory=list)
    spawn_a: tuple[int, int, int] = (0, 0, 0)
    spawn_b: tuple[int, int, int] = (0, 0, 0)
    gates: list["Gate"] = field(default_factory=list)

    def zones_at(self, x: int, y: int, z: int = 0) -> list[TerrainZone]:
        """Mọi zone phủ lên ô (x, y, z) — có thể NHIỀU zone chồng nhau (VD 1 zone nước
        + 1 zone sát thương riêng), nơi gọi tự quyết định ưu tiên (xem depth_at() lấy
        depth NGUY HIỂM NHẤT nếu chồng lấn)."""
        return [z_ for z_ in self.zones if z_.contains(x, y, z)]

    def depth_at(self, x: int, y: int, z: int = 0) -> str:
        """Depth thật của ô (x, y, z) — nếu KHÔNG rơi vào zone nào -> DEPTH_LAND (mặc
        định). Nếu rơi vào NHIỀU zone chồng nhau -> lấy depth NGUY HIỂM NHẤT (deep >
        shallow > land), an toàn hơn là lấy zone đầu tiên duyệt được."""
        zones = self.zones_at(x, y, z)
        if not zones:
            return DEPTH_LAND
        if any(z_.depth == DEPTH_DEEP for z_ in zones):
            return DEPTH_DEEP
        if any(z_.depth == DEPTH_SHALLOW for z_ in zones):
            return DEPTH_SHALLOW
        return DEPTH_LAND

    def hazard_damage_percent_at(self, x: int, y: int, z: int = 0) -> float:
        """Tổng % Max HP/lượt từ MỌI zone gây hại phủ lên ô này (cộng dồn nếu chồng
        nhau — hiếm khi xảy ra với data hợp lệ, nhưng an toàn hơn là chỉ lấy 1 zone)."""
        return sum(z_.damage_percent_per_turn for z_ in self.zones_at(x, y, z))

    def hazard_poison_at(self, x: int, y: int, z: int = 0) -> bool:
        """True nếu ÍT NHẤT 1 zone phủ ô này có `poison=True` (VD gai thường của Briar
        Rose) — nơi gọi tự áp status độc thật, xem docstring `TerrainZone` ở trên."""
        return any(z_.poison for z_ in self.zones_at(x, y, z))

    def hazard_blocks_attack_at(self, x: int, y: int, z: int = 0) -> bool:
        """True nếu ÍT NHẤT 1 zone phủ ô này có `blocks_attack=True` — nơi gọi (lệnh
        `!atk`/`!kynang`) tự chặn ra đòn trong khi đứng trong zone này."""
        return any(z_.blocks_attack for z_ in self.zones_at(x, y, z))

    def movement_blocked_at(self, x: int, y: int, z: int = 0) -> bool:
        """True nếu ÍT NHẤT 1 zone phủ ô này có `blocks_movement=True` (tường dây leo) —
        resolve_move() không cho bước vào ô này."""
        return any(z_.blocks_movement for z_ in self.zones_at(x, y, z))

    def hazard_instant_death_at(self, x: int, y: int, z: int = 0) -> bool:
        """True nếu ÍT NHẤT 1 zone phủ ô này có `instant_death=True` (bụi gai rậm
        rạp) — resolve_move() tự dừng NGAY tại ô này (không đi tiếp xuyên qua) và trả
        `hit_instant_death=True` cho nơi gọi xử lý tử vong thật."""
        return any(z_.instant_death for z_ in self.zones_at(x, y, z))

    def zone_labels_at(self, x: int, y: int, z: int = 0) -> list[str]:
        """Tên roleplay (`TerrainZone.label`) của MỌI zone phủ lên (x, y, z), bỏ qua
        zone không đặt label (label rỗng, mặc định) — thuần HIỂN THỊ, KHÔNG ảnh hưởng
        gì tới depth/hazard/movement. Dùng để `!vitri` báo "bạn đang đứng ở khu nào"
        (VD "🔮 Sảnh Thẩm Định", "Khúc Sông Chính"), xem describe_position()."""
        return [z_.label for z_ in self.zones_at(x, y, z) if z_.label]

    def zones_with_label(self, label: str) -> list["TerrainZone"]:
        """Toàn bộ TerrainZone của map này có ĐÚNG `label` — dùng ở
        core/field_map_render.py để VẼ vùng đó lên ảnh (trước bản sửa này TerrainZone.label
        chỉ được ĐỌC qua zone_labels_at()/is_in_labeled_zone() cho mục đích TEXT, không có
        chỗ nào tra theo hướng ngược lại "map này có zone tên X ở toạ độ nào" — cần thiết
        vì renderer vẽ theo HÌNH (x_range/y_range), không lặp qua từng ô hỏi label như
        describe_position() làm)."""
        return [z_ for z_ in self.zones if z_.label == label]

    def is_in_labeled_zone(self, x: int, y: int, z: int, label: str) -> bool:
        """True nếu (x, y, z) đang nằm trong ÍT NHẤT 1 zone có ĐÚNG `label` này — dùng
        để gate 1 hành động theo VỊ TRÍ THẬT (VD `!cham_qua_cau` chỉ dùng được khi
        đứng trong zone INITIATION_HALL_ZONE_LABEL), thay vì chỉ kiểm tra đúng kênh
        Discord như trước."""
        return label in self.zone_labels_at(x, y, z)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def clamp(self, x: int, y: int) -> tuple[int, int]:
        return max(0, min(self.width - 1, x)), max(0, min(self.height - 1, y))

    def gate_at(self, x: int, y: int, z: int = 0) -> "Gate | None":
        """Cổng (nếu có) phủ lên ô (x, y, z) — trả về Gate ĐẦU TIÊN khớp, None nếu ô
        này không phải cổng. Gọi ở CUỐI mỗi lần resolve_move() thành công (vị trí MỚI
        sau khi đi) — xem apply_gate_teleport() bên dưới để biết cách dịch chuyển,
        cogs/personal_skills.py::move_cmd() là nơi wiring thật."""
        for g in self.gates:
            if g.contains(x, y, z):
                return g
        return None


# ---------------------------------------------------------------
# 📍 CHUẨN HOÁ SPAWN — 1 quy tắc DUY NHẤT áp dụng cho MỌI kênh trong
# data/channel_maps.py, thay vì mỗi kênh tự tay chọn spawn_a/spawn_b riêng (trước đây
# dẫn tới lệch nhau: có kênh chọn đúng 2 góc chéo (0,0)/(w-1,h-1), có kênh né sang cạnh
# giữa (VD "vung_dat_cam" dùng (0,5)/(9,5) để né dải Sương Uế) — hành vi không thống
# nhất, người thêm kênh mới phải tự nhớ luật né nước mỗi lần).
#
# LUẬT: luôn ưu tiên 2 GÓC CHÉO xa nhau nhất bản đồ (Tây Nam-Đông Bắc trước, rồi Đông
# Nam-Tây Bắc) — CHỈ loại 1 góc nếu nó rơi vào Nước Sâu (kẹt cứng ngay từ đầu trận nếu
# chưa có buff di chuyển) HOẶC có hazard sát thương/lượt (damage_percent_per_turn > 0,
# VD Sương Uế nếu sau này bật sát thương thật). Nước Nông KHÔNG bị né (băng qua bình
# thường, chỉ chậm hơn — spawn trong Nước Nông không có gì bất thường).
# ---------------------------------------------------------------
def _spawn_cell_safe(chan_map: "ChannelMap", x: int, y: int) -> bool:
    if chan_map.depth_at(x, y) == DEPTH_DEEP:
        return False
    if chan_map.hazard_damage_percent_at(x, y) > 0:
        return False
    if chan_map.hazard_instant_death_at(x, y):
        return False
    return True


def assign_default_spawns(chan_map: "ChannelMap") -> None:
    """Gán THẲNG `chan_map.spawn_a`/`chan_map.spawn_b` (mutate in-place) theo luật ở
    trên — gọi 1 LẦN ngay sau khi `zones` đã có đủ (data/channel_maps.py gọi hàm này
    thay vì tự tay điền spawn_a/spawn_b cho từng kênh).

    3 tầng fallback, từ lý tưởng nhất xuống an toàn nhất:
        1. Cặp góc chéo Tây Nam (0,0) / Đông Bắc (w-1,h-1) — nếu CẢ 2 đều an toàn.
        2. Cặp góc chéo Đông Nam (w-1,0) / Tây Bắc (0,h-1) — nếu cặp 1 dính nước
           sâu/hazard mà cặp 2 thì không.
        3. Quét TOÀN BỘ viền bản đồ (4 cạnh), chọn 2 ô an toàn XA NHAU NHẤT — dùng khi
           bản đồ có zone quá lớn che mất cả 2 cặp góc (không nên xảy ra với data hợp
           lệ, nhưng vẫn tự phục hồi thay vì crash).
        4. Nếu VIỀN không còn ô nào an toàn (cực đoan) — chấp nhận đứng CHUNG 1 ô giữa
           bản đồ, còn hơn kẹt Nước Sâu ngay lúc vào trận."""
    w, h = chan_map.width, chan_map.height
    corner_pairs = [
        ((0, 0), (w - 1, h - 1)),
        ((w - 1, 0), (0, h - 1)),
    ]
    for a, b in corner_pairs:
        if _spawn_cell_safe(chan_map, *a) and _spawn_cell_safe(chan_map, *b):
            chan_map.spawn_a = (a[0], a[1], 0)
            chan_map.spawn_b = (b[0], b[1], 0)
            return

    border_cells = set()
    for x in range(w):
        border_cells.add((x, 0))
        border_cells.add((x, h - 1))
    for y in range(h):
        border_cells.add((0, y))
        border_cells.add((w - 1, y))
    safe_cells = [c for c in border_cells if _spawn_cell_safe(chan_map, *c)]

    if len(safe_cells) >= 2:
        (ax, ay), (bx, by) = max(
            ((p, q) for p in safe_cells for q in safe_cells if p != q),
            key=lambda pq: (pq[0][0] - pq[1][0]) ** 2 + (pq[0][1] - pq[1][1]) ** 2,
        )
        chan_map.spawn_a = (ax, ay, 0)
        chan_map.spawn_b = (bx, by, 0)
        return

    cx, cy = w // 2, h // 2
    chan_map.spawn_a = (cx, cy, 0)
    chan_map.spawn_b = (cx, cy, 0)


# ---------------------------------------------------------------
# Buff di chuyển từ Kỹ Năng (data/personal_skills.py, combat=False, tự áp lên mình —
# xem cogs/personal_skill_duel.py, target bỏ trống = target chính mình).
# ---------------------------------------------------------------
# "type" hỗ trợ:
#   - "cross_deep_water" : cho phép băng qua Nước Sâu như Đất Liền (KHÔNG bị chặn),
#                          đứng ở z=-1 (🌊 Mặt Nước) khi đang ở trong 1 ô Nước Sâu.
#   - "dive_deep_water"   : cho phép LẶN qua Nước Sâu (khác cross_deep_water ở chỗ đi ở
#                          z=-2 Đáy Nước, TỐC ĐỘ giảm như Nước Nông thay vì đi bình
#                          thường) — dùng cho Thuỷ Tức (chỉ hỗ trợ thở dưới nước, không
#                          hẳn "đi trên mặt nước" như Thủy Diện Bộ Hành).
#   - "speed_mult"        : nhân tốc độ di chuyển trên Đất Liền/Nước Nông theo `value`
#                          (KHÔNG áp dụng cho Nước Sâu — muốn qua Nước Sâu vẫn cần 1
#                          buff cross/dive riêng cùng lúc).
MOVE_CROSS_DEEP_WATER = "cross_deep_water"
MOVE_DIVE_DEEP_WATER = "dive_deep_water"
MOVE_SPEED_MULT = "speed_mult"

MOVEMENT_SKILLS: dict[str, dict] = {
    # key khớp ĐÚNG key trong data/personal_skills.py::PERSONAL_SKILLS.
    "water_walking": {  # [Thủy Ma Pháp: Thủy Diện Bộ Hành]
        "type": MOVE_CROSS_DEEP_WATER,
        "duration_turns": 5,
    },
    "water_current_arrow": {  # [Thủy Ma Pháp: Thuỷ Lưu Tiễn]
        "type": MOVE_SPEED_MULT,
        "value": DASH_SPEED_MULT,
        "duration_turns": 3,
    },
    "underwater_breathing": {  # [Thủy Ma Pháp: Thuỷ Tức]
        "type": MOVE_DIVE_DEEP_WATER,
        "duration_turns": 5,
    },
    "dash": {  # [Phi Thân]
        "type": MOVE_SPEED_MULT,
        "value": DASH_SPEED_MULT,
        "duration_turns": 3,
    },
}


def is_movement_skill(skill_key: str) -> bool:
    return skill_key in MOVEMENT_SKILLS


def movement_skill_effect(skill_key: str) -> dict | None:
    return MOVEMENT_SKILLS.get(skill_key)


# ---------------------------------------------------------------
# State di chuyển của 1 người trong 1 trận field — player["field"] = dict trả về bởi
# new_field_state(), lưu NGAY TRONG player dict combat hiện có (giống cách
# core/status_effects.py::ensure_status() gắn thêm 1 sub-dict, không tạo cấu trúc song
# song rời rạc).
# ---------------------------------------------------------------
def new_field_state(spawn: tuple[int, int, int]) -> dict:
    return {
        "x": spawn[0], "y": spawn[1], "z": spawn[2],
        # Lưu lại ĐÚNG điểm spawn ban đầu (KHÔNG đổi dù di chuyển sau này) — dùng làm
        # GỐC RIÊNG của từng người khi describe_position() hiện Bắc/Nam/Đông/Tây tương
        # đối, thay vì lấy chung 1 tâm bản đồ cho mọi người (theo yêu cầu người dùng).
        "spawn_x": spawn[0], "spawn_y": spawn[1],
        "move_buffs": {},  # skill_key -> số lượt còn lại (đếm NGƯỢC mỗi lượt, xem tick_move_buffs()).
    }


def apply_move_buff(field_state: dict, skill_key: str) -> dict | None:
    """Kích hoạt 1 buff di chuyển từ Kỹ Năng — no-op (trả None) nếu `skill_key` không
    phải Kỹ Năng di chuyển hợp lệ. Dùng lại (refresh) về đúng `duration_turns` gốc nếu
    buff đã đang có sẵn, KHÔNG cộng dồn thời lượng."""
    effect = MOVEMENT_SKILLS.get(skill_key)
    if effect is None:
        return None
    field_state.setdefault("move_buffs", {})[skill_key] = effect["duration_turns"]
    return effect


def tick_move_buffs(field_state: dict) -> list[str]:
    """Gọi 1 LẦN đầu mỗi lượt thật — giảm 1 lượt mọi buff di chuyển đang có, xoá buff
    nào về 0. Trả về danh sách skill_key VỪA HẾT HẠN lượt này (để nơi gọi báo tin)."""
    buffs = field_state.get("move_buffs", {})
    expired = []
    for key in list(buffs.keys()):
        buffs[key] -= 1
        if buffs[key] <= 0:
            del buffs[key]
            expired.append(key)
    return expired


def _active_effects(field_state: dict) -> list[dict]:
    buffs = field_state.get("move_buffs", {})
    return [MOVEMENT_SKILLS[k] for k in buffs if k in MOVEMENT_SKILLS]


def can_cross_deep_water(field_state: dict) -> bool:
    return any(e["type"] == MOVE_CROSS_DEEP_WATER for e in _active_effects(field_state))


def can_dive_deep_water(field_state: dict) -> bool:
    return any(e["type"] == MOVE_DIVE_DEEP_WATER for e in _active_effects(field_state))


def current_speed_mult(field_state: dict) -> float:
    """Tích các hệ số speed_mult đang active — mặc định 1.0 (không buff)."""
    mult = 1.0
    for e in _active_effects(field_state):
        if e["type"] == MOVE_SPEED_MULT:
            mult *= e.get("value", 1.0)
    return mult


# ---------------------------------------------------------------
# Khoảng cách & di chuyển
# ---------------------------------------------------------------
def distance_3d(a: dict, b: dict) -> float:
    """Khoảng cách Euclidean 3D thật giữa 2 field_state (dict có x/y/z)."""
    dx = a["x"] - b["x"]
    dy = a["y"] - b["y"]
    dz = a["z"] - b["z"]
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def move_budget_this_turn(chan_map: ChannelMap, field_state: dict) -> int:
    """Số bước chân TỐI ĐA đi được trong lượt này, dựa theo depth Ô ĐANG ĐỨNG + buff
    speed_mult đang active. Nước Nông chậm hơn, Nước Sâu (nếu đang lặn qua bằng
    dive_deep_water) CŨNG chậm như Nước Nông; cross_deep_water (đi TRÊN mặt) giữ tốc độ
    chuẩn vì bản chất là "đi như trên đất, chỉ là mặt nước thay vì mặt đất"."""
    depth = chan_map.depth_at(field_state["x"], field_state["y"], field_state["z"])
    base = BASE_MOVE_PER_TURN
    if depth == DEPTH_SHALLOW:
        base = max(1, int(base * SHALLOW_SPEED_MULT))
    elif depth == DEPTH_DEEP and can_dive_deep_water(field_state) and not can_cross_deep_water(field_state):
        base = max(1, int(base * SHALLOW_SPEED_MULT))
    # 🩸 DEBUFF THỂ TRẠNG — hệ số do core/vitals_warning.py::sync_move_penalty() gắn lên
    # field_state trước mỗi lệnh (mặc định 1.0 nếu khoẻ mạnh/chưa gắn). Vẫn tối thiểu 1 bước.
    vitals_mult = field_state.get("vitals_move_mult", 1.0)
    # ☀️ QUANG TỐC TRẢM (Kiếm Thuật Siêu Cấp, data/sword_path_stage4.py::QTT_MOVE_SPEED_MULT) — hệ số do
    # cogs/personal_skills.py::_sync_quang_toc_move() gắn lên field_state trước mỗi lần di chuyển
    # (mặc định 1.0 nếu chưa Siêu Cấp/chưa thức tỉnh). Giúp lao tới vị trí đối thủ / vị trí ra skill cực nhanh.
    # Chỉ nhân ngân sách bước: Nước Sâu vẫn bị chặn đúng luật cũ (resolve_move kiểm TỪNG ô, không nhảy cóc).
    quang_mult = field_state.get("quang_toc_move_mult", 1.0)
    return max(1, round(base * current_speed_mult(field_state) * vitals_mult * quang_mult))


def resolve_move(chan_map: ChannelMap, field_state: dict, target_x: int, target_y: int) -> dict:
    """Thử di chuyển field_state tới gần (target_x, target_y) nhất có thể trong budget
    lượt này — đi theo đường thẳng từng bước 1 (kiểm tra Nước Sâu ở TỪNG ô đi qua, chặn
    lại ngay ô đầu tiên không qua được thay vì "nhảy cóc" xuyên qua Nước Sâu).

    Trả về dict:
        {"new_x", "new_y", "steps_taken", "blocked_by_deep_water": bool,
         "entered_deep_water": bool, "final_depth": str, "hit_instant_death": bool}

    🌹 GAI RẬM RẠP (`TerrainZone.instant_death=True`) — kiểm tra ở TỪNG ô đi qua,
    y hệt cách chặn Nước Sâu: vừa BƯỚC VÀO ô đó là dừng lại NGAY tại ô đó (KHÔNG lùi
    lại, KHÔNG đi tiếp xuyên qua dù còn budget) và trả `hit_instant_death=True` — nơi
    gọi tự xử lý tử vong thật qua hàm damage của Babel (module này không chạm HP, xem
    docstring TerrainZone). Khác Nước Sâu ở chỗ KHÔNG có buff nào né được — đây là bẫy
    chết, không phải địa hình cản đường.

    `target_x/target_y` bị CLAMP về trong biên bản đồ trước khi tính đường đi — không
    cho đi ra ngoài map."""
    target_x, target_y = chan_map.clamp(target_x, target_y)
    budget = move_budget_this_turn(chan_map, field_state)

    x, y = field_state["x"], field_state["y"]
    z = field_state["z"]
    steps_taken = 0
    blocked = False
    blocked_by_vine = False
    hit_instant_death = False

    for _ in range(budget):
        if x == target_x and y == target_y:
            break
        step_x = x + (1 if target_x > x else (-1 if target_x < x else 0))
        step_y = y + (1 if target_y > y else (-1 if target_y < y else 0))
        # Ưu tiên đi chéo (đổi cả x lẫn y cùng lúc nếu cả 2 còn lệch) — 1 bước chân
        # tính là 1 ô kể cả đi chéo, khớp cảm giác "1 bước" trong fantasy, không cần
        # phân biệt Chebyshev/Manhattan phức tạp.
        # 🌿 Tường dây leo: nếu ô đích bị chặn, thử trượt theo 1 trục (khi đang đi chéo);
        # không còn ô nào đi được -> dừng tại chỗ, báo blocked_by_vine.
        is_diag = step_x != x and step_y != y
        # 🌿 Không cho "lách góc" giữa 2 tường chỉ chạm nhau ở đỉnh (đi chéo qua khe không
        # có thật) — nếu không, mê cung dây leo bị xuyên qua ở các góc tường.
        cut_corner = (is_diag and chan_map.movement_blocked_at(step_x, y, z)
                      and chan_map.movement_blocked_at(x, step_y, z))
        if cut_corner or chan_map.movement_blocked_at(step_x, step_y, z):
            slid = False
            if is_diag and not cut_corner:
                for cx, cy in ((step_x, y), (x, step_y)):
                    if not chan_map.movement_blocked_at(cx, cy, z):
                        step_x, step_y = cx, cy
                        slid = True
                        break
            if not slid:
                blocked_by_vine = True
                break
        # 🥀 Đi chéo qua khe giữa 2 ô gai rậm rạp chỉ chạm nhau ở đỉnh cũng KHÔNG né được —
        # coi như đâm vào 1 trong 2 ô gai (chết tại đó), tránh lách góc tường-gai đi tắt.
        if (is_diag and not chan_map.movement_blocked_at(step_x, step_y, z)
                and chan_map.hazard_instant_death_at(step_x, y, z)
                and chan_map.hazard_instant_death_at(x, step_y, z)):
            x, y = step_x, y
            steps_taken += 1
            hit_instant_death = True
            break
        depth_here = chan_map.depth_at(step_x, step_y, z)
        if depth_here == DEPTH_DEEP and not can_cross_deep_water(field_state) and not can_dive_deep_water(field_state):
            blocked = True
            break
        x, y = step_x, step_y
        steps_taken += 1
        if chan_map.hazard_instant_death_at(x, y, z):
            hit_instant_death = True
            break

    final_depth = chan_map.depth_at(x, y, z)
    # Đứng hẳn trên Nước Sâu nhờ cross_deep_water -> z hiển thị đổi thành "Mặt Nước"
    # (-1) cho đúng cảm giác đang bước trên mặt nước thay vì z=0 "mặt đất" vô lý.
    if final_depth == DEPTH_DEEP and can_cross_deep_water(field_state):
        z = -1
    elif final_depth == DEPTH_DEEP and can_dive_deep_water(field_state):
        z = -2

    field_state["x"], field_state["y"], field_state["z"] = x, y, z

    return {
        "new_x": x, "new_y": y, "new_z": z,
        "steps_taken": steps_taken,
        "blocked_by_deep_water": blocked,
        "blocked_by_vine": blocked_by_vine,
        "entered_deep_water": final_depth == DEPTH_DEEP,
        "final_depth": final_depth,
        "hit_instant_death": hit_instant_death,
    }


def apply_gate_teleport(field_state: dict, gate: "Gate") -> None:
    """Dịch chuyển `field_state` THẲNG tới `gate.target_position` trên
    `gate.target_map_key` — MUTATE IN-PLACE (giữ nguyên object, không tạo dict mới),
    an toàn vì nơi gọi (cogs/personal_skills.py) luôn giữ field_state này trong
    bot.personal_field_positions[user_id] qua tham chiếu, không cần gán lại.

    2 việc quan trọng:
        1. Đặt lại `channel_key` = gate.target_map_key — để lần đọc TIẾP THEO ở ĐÚNG
           kênh Discord map tới (get_field_state() so `channel_key` với
           `chan_map.map_key`) nhận ra người này ĐÃ ở map đích, KHÔNG bị spawn lại từ
           góc bản đồ. Ngược lại, nếu người chơi lỡ gõ lệnh vị trí ở LẠI kênh cũ sau
           khi qua cổng, get_field_state() sẽ thấy channel_key lệch map cũ -> tự spawn
           lại họ ở map cũ như bình thường (ĐÚNG hành vi hiện có khi đổi kênh, không
           cần xử lý gì thêm ở đây).
        2. Đặt lại `spawn_x`/`spawn_y` = ĐÚNG điểm vừa hiện ra (KHÔNG giữ spawn map cũ)
           — để describe_position() hiện Bắc/Nam/Đông/Tây tương đối ĐÚNG theo góc nhìn
           mới ngay từ bước chân đầu tiên ở map đích, giống hệt cách 1 lần spawn mới
           bình thường qua new_field_state() hoạt động.

    `move_buffs` (Kỹ Năng di chuyển đang active, VD Thủy Diện Bộ Hành) được GIỮ NGUYÊN
    — qua cổng KHÔNG làm mất buff đang có, chỉ đổi vị trí/bản đồ."""
    x, y, z = gate.target_position
    field_state["x"], field_state["y"], field_state["z"] = x, y, z
    field_state["spawn_x"], field_state["spawn_y"] = x, y
    field_state["channel_key"] = gate.target_map_key


# ---------------------------------------------------------------
# Hiển thị fantasy — dịch số x/y/z sang "Bắc/Đông + tên tầng", KHÔNG BAO GIỜ để cogs lộ
# số thô ra embed (xem docstring đầu file).
# ---------------------------------------------------------------
# 🔮 Nhãn zone dùng chung cho "Sảnh Thẩm Định" (Khối Cầu Pha Lê) — đặt CỐ ĐỊNH ở đây
# (KHÔNG phải data/channel_maps.py hay cogs/personal_skills.py) để CẢ 2 nơi luôn tra
# ĐÚNG 1 chuỗi giống hệt nhau, tránh gõ tay lệch nhau (VD 1 bên gõ thiếu emoji) khiến
# is_in_labeled_zone() không bao giờ khớp dù zone đã đặt đúng vị trí.
INITIATION_HALL_ZONE_LABEL = "🔮 Sảnh Thẩm Định"


def _z_tier_name(z: int) -> str:
    closest = min(Z_TIER_NAMES, key=lambda item: abs(item[0] - z))
    return closest[1]


def describe_position(field_state: dict, chan_map: "ChannelMap | None" = None) -> str:
    """VD KHÔNG có gốc nào xác định được (field_state thiếu cả spawn_x/spawn_y LẪN
    không truyền `chan_map` — hành vi CŨ NHẤT, tương thích ngược): 'Bắc 4, Đông 1
    (🌍 Mặt Đất)' — luôn dương, gốc (0,0) = góc Tây-Nam bản đồ, KHÔNG BAO GIỜ hiện chữ
    Tây/Nam (vì x/y lưu trữ không bao giờ âm, xem clamp() ở ChannelMap).

    ƯU TIÊN 1 — `field_state` có "spawn_x"/"spawn_y" (LUÔN có nếu tạo qua
    new_field_state(), xem hàm đó): dùng ĐÚNG điểm spawn ban đầu của CHÍNH người đó
    làm gốc — MỖI NGƯỜI 1 GỐC RIÊNG (không dùng chung 1 tâm bản đồ), theo yêu cầu
    người dùng. LUÔN hiện ĐỦ CẢ 4 NHÃN cố định (Bắc, Nam, Đông, Tây) — mỗi cặp đối
    nghịch (Bắc/Nam hoặc Đông/Tây) là SỐ ĐỐI DẤU của nhau trên CÙNG 1 trục: đi hướng
    nào thì hướng đó dương, hướng ngược lại tự động ÂM theo đúng độ lớn đó (KHÔNG phải
    0). VD: 'Bắc 5, Nam -5, Đông 0, Tây 0' nếu đã đi 5 bước về Bắc kể từ lúc spawn,
    không lệch Đông/Tây — KHÔNG đổi toạ độ lưu trữ x/y thật, chỉ đổi CÁCH DIỄN ĐẠT.

    ƯU TIÊN 2 (fallback) — `field_state` KHÔNG có spawn_x/spawn_y (VD dict cũ dựng thủ
    công trước bản cập nhật này) NHƯNG có truyền `chan_map`: dùng TÂM bản đồ
    (width//2, height//2) làm gốc thay thế, cùng format 4 nhãn ở trên — giữ hành vi
    bản trước cho tới khi field_state đó được tạo lại qua new_field_state()."""
    x, y, z = field_state["x"], field_state["y"], field_state["z"]
    z_name = _z_tier_name(z)

    spawn_x = field_state.get("spawn_x")
    spawn_y = field_state.get("spawn_y")
    if spawn_x is not None and spawn_y is not None:
        origin_x, origin_y = spawn_x, spawn_y
    elif chan_map is not None:
        origin_x, origin_y = chan_map.width // 2, chan_map.height // 2
    else:
        return f"Bắc {y}, Đông {x} ({z_name})"

    rel_x = x - origin_x
    rel_y = y - origin_y
    text = f"Bắc {rel_y}, Nam {-rel_y}, Đông {rel_x}, Tây {-rel_x} ({z_name})"

    # 📍 Tên khu vực (nếu (x,y,z) hiện tại rơi vào 1 zone có đặt label, VD "🔮 Sảnh Thẩm
    # Định", "Khúc Sông Chính") — CHỈ hiện được khi có `chan_map` (fallback ở trên,
    # không có bản đồ thì không tra được zone nào). Đây là chỗ DUY NHẤT describe_position()
    # đọc TerrainZone.label — trước bản sửa này field đó tồn tại nhưng KHÔNG nơi nào
    # từng đọc, khiến người chơi không biết mình đang đứng ở khu roleplay nào qua !vitri.
    if chan_map is not None:
        labels = chan_map.zone_labels_at(x, y, z)
        if labels:
            text += " · 📍 " + ", ".join(labels)
    return text


def describe_distance(a: dict, b: dict) -> str:
    """VD: '5 bước'. Làm tròn tới 1 chữ số thập phân chỉ khi lệch nhiều cao độ (z khác
    0 ở 1 trong 2 bên) — đa số trường hợp z bằng nhau nên hiện số nguyên gọn."""
    d = distance_3d(a, b)
    if abs(d - round(d)) < 0.05:
        return f"{round(d)} bước"
    return f"{d:.1f} bước"