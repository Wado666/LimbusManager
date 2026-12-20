"""data/channel_maps.py

Bản đồ tĩnh cho 10 kênh dùng ở `!field_start`/`!move` (cogs/field_duel.py) —
core/field_position.py::ChannelMap là kiểu dữ liệu thật, module này chỉ build sẵn 10
instance theo ĐÚNG mô tả bạn đã xác nhận (rừng-phù-thủy làm mẫu chi tiết, 4 kênh có
nước phác theo mô tả định tính, 6 kênh còn lại toàn Đất Liền).

📍 SPAWN: TỪ BẢN CẬP NHẬT NÀY, spawn_a/spawn_b KHÔNG còn tự tay điền cho từng kênh nữa
— mọi kênh đi qua đúng 1 hàm dựng chung `_build_map()` (cuối phần import bên dưới), tự
gọi `core/field_position.py::assign_default_spawns()` để chọn — theo 1 luật DUY NHẤT
cho toàn bộ 10 kênh (2 góc chéo xa nhau nhất, tự né Nước Sâu/hazard, xem docstring hàm
đó). Thêm kênh mới chỉ cần khai `zones`, KHÔNG cần tự nghĩ spawn ở đâu là an toàn nữa.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/identity_tiers.py. config.py sẽ cần thêm 1 dict
FIELD_CHANNEL_ROLE... không, ĐÚNG hơn là 1 dict map map_key -> channel_id THẬT
(giống hệt pattern data/clinics.py::CLINIC_KEYS -> config.py::CLINIC_DOCTOR_ROLE_IDS),
VD:

    from data.channel_maps import CHANNEL_MAP_KEYS
    FIELD_CHANNEL_IDS: dict[str, int] = {
        key: int(os.getenv(f"FIELD_CHANNEL_{key.upper()}_ID", 0)) for key in CHANNEL_MAP_KEYS
    }

— CHƯA thêm vào config.py thật ở bản này, để tránh sửa file đó khi cogs/field_duel.py
(bước kế tiếp) còn chưa tồn tại và có thể cần đổi tên biến. Thêm khi bắt tay viết Cog.

⚠️ Sương Uế ở vùng-đất-cấm: theo xác nhận của bạn, bản ĐẦU TIÊN này CHỈ coi là Nước Sâu
bình thường (cản đường, chưa gây sát thương) — `damage_percent_per_turn` để mặc định 0
cho toàn bộ zone của kênh này. Muốn bật sát thương/lượt thật thì chỉ cần sửa đúng field
đó ở zone tương ứng bên dưới, core/field_position.py::hazard_damage_percent_at() đã có
sẵn cơ chế đọc, KHÔNG cần sửa gì thêm ở core.
"""
from core.field_position import (
    ChannelMap, TerrainZone, Gate, DEPTH_LAND, DEPTH_SHALLOW, DEPTH_DEEP,
    assign_default_spawns, INITIATION_HALL_ZONE_LABEL,
)

# 🎯 Ma Nộm Luyện Tập (Training Dummy) — 1 zone TRONG map "hoi_mao_hiem_san_tap" (Sân
# Tập, Hội Mạo Hiểm Giả). 2 hằng số đặt CHUNG ở đây (giống INITIATION_HALL_ZONE_LABEL)
# để cogs/personal_skills.py + core/duel_dummy.py cùng import lại, tránh gõ tay lặp
# lại map_key/label ở nhiều nơi dễ lệch chính tả.
DUMMY_MAP_KEY = "hoi_mao_hiem_san_tap"
DUMMY_ZONE_LABEL = "🎯 Bia Tập"

# 🔮 Sảnh Thẩm Định (Khối Cầu Pha Lê) — 1 VÙNG (không phải 1 ô đơn) rộng 2x2, đặt ở
# ĐÚNG 4 kênh cogs/personal_skills.py::INITIATION_HALL_KEYS dùng cho `!cham_qua_cau`.
# depth=DEPTH_LAND (KHÔNG cản đường/không hazard) — zone này THUẦN đánh dấu vị trí,
# đứng TRONG vùng (không cần đúng 1 ô) là đủ điều kiện chạm Quả Cầu, xem
# core/field_position.py::ChannelMap.is_in_labeled_zone(). Toạ độ MỖI kênh chọn riêng
# để né chồng lên zone nước đã có sẵn (chỉ "rung_phu_thuy" có nước) — 3 kênh còn lại
# toàn Đất Liền nên đặt giữa bản đồ cho gọn.
def _initiation_hall_zone(x_range: tuple[int, int], y_range: tuple[int, int]) -> TerrainZone:
    return TerrainZone(
        x_range=x_range, y_range=y_range, depth=DEPTH_LAND,
        label=INITIATION_HALL_ZONE_LABEL,
    )


def _function_zone(x_range: tuple[int, int], y_range: tuple[int, int], label: str) -> TerrainZone:
    """1 vùng chức năng THUẦN HIỂN THỊ (đất liền, không cản đường/không hazard) —
    dùng cho 5 khu vực Hội Mạo Hiểm Giả (Quầy Tiếp Tân, Bảng Nhiệm Vụ...), giống hệt
    tinh thần _initiation_hall_zone() ở trên nhưng label tự do (không cố định 1 chuỗi
    dùng chung) — cogs/guild_hall.py tự tra is_in_labeled_zone() theo ĐÚNG label này để
    biết người chơi đang đứng ở đúng bàn/quầy nào trước khi cho dùng lệnh chức năng."""
    return TerrainZone(x_range=x_range, y_range=y_range, depth=DEPTH_LAND, label=label)


def _build_map(key: str, name: str, width: int = 10, height: int = 10,
                zones: list[TerrainZone] | None = None) -> ChannelMap:
    """Dựng 1 ChannelMap rồi TỰ ĐỘNG gán spawn_a/spawn_b qua
    core/field_position.py::assign_default_spawns() — NGUỒN DUY NHẤT quyết định spawn
    cho MỌI kênh (2 góc chéo xa nhau nhất, tự né Nước Sâu/hazard), thay vì mỗi kênh tự
    tay điền toạ độ spawn riêng như trước (dễ lệch luật, dễ quên né nước khi thêm kênh
    mới). `zones=None` -> kênh toàn Đất Liền (spawn luôn rơi đúng 2 góc (0,0)/(w-1,h-1),
    không cần né gì)."""
    chan_map = ChannelMap(
        map_key=key, display_name=name, width=width, height=height,
        zones=zones or [],
    )
    assign_default_spawns(chan_map)
    return chan_map


CHANNEL_MAPS: dict[str, ChannelMap] = {
    # =================================================================
    # RỪNG PHÙ THỦY — bản mẫu chi tiết đã duyệt.
    # =================================================================
    "rung_phu_thuy": _build_map(
        "rung_phu_thuy", "🌲 Rừng Phù Thủy",
        zones=[
            TerrainZone(
                x_range=(3, 6), y_range=(2, 8), depth=DEPTH_DEEP,
                label="Khúc Sông Chính",
            ),
            TerrainZone(
                x_range=(7, 9), y_range=(1, 3), depth=DEPTH_SHALLOW,
                label="Bờ Sông Cạn (Đông Bắc)",
            ),
            TerrainZone(
                x_range=(2, 4), y_range=(9, 10), depth=DEPTH_DEEP,
                label="Chân Thác Nước",
            ),
            # 🔮 Sảnh Thẩm Định — góc Tây (x0-1, y6-7), né hết cả 3 zone nước ở trên
            # (Khúc Sông Chính x3-6, Bờ Sông Cạn x7-9/y1-3, Chân Thác Nước x2-4/y9-10).
            _initiation_hall_zone((0, 1), (6, 7)),
        ],
        # spawn TỰ ĐỘNG rơi đúng 2 góc chéo (0,0)/(9,9) — cả 2 đều Đất Liền
        # (Khúc Sông Chính x3-6, Bờ Sông Cạn x7-9/y1-3, Chân Thác Nước x2-4/y9-10 đều
        # không phủ lên góc nào trong 4 góc), xem assign_default_spawns().
    ),

    # =================================================================
    # HẦM MỘ — hồ nước ngầm cực sâu dưới đáy, tầng trên là đất liền.
    # =================================================================
    "ham_mo": _build_map(
        "ham_mo", "⚰️ Hầm Mộ",
        zones=[
            TerrainZone(
                x_range=(0, 9), y_range=(0, 9), depth=DEPTH_DEEP,
                z_range=(-2, -2),  # CHỈ áp dụng ở tầng Đáy Hầm (z=-2) — tầng trên (z=0)
                                    # vẫn là Đất Liền bình thường, không bị chặn gì.
                label="Hồ Nước Ngầm Đáy Hầm",
            ),
        ],
        # spawn ở z=0 (Mặt Đất) nên zone Đáy Hầm (z=-2) không ảnh hưởng gì — TỰ ĐỘNG
        # rơi đúng 2 góc chéo (0,0)/(9,9).
    ),

    # =================================================================
    # VÙNG ĐẤT CẤM — "sông" Sương Uế, 1 dải dọc xuyên suốt Bắc-Nam giữa bản đồ.
    # =================================================================
    "vung_dat_cam": _build_map(
        "vung_dat_cam", "🚫 Vùng Đất Cấm",
        zones=[
            TerrainZone(
                x_range=(4, 5), y_range=(0, 9), depth=DEPTH_DEEP,
                label="Dải Sương Uế (Bắc-Nam)",
                damage_percent_per_turn=0.0,  # xem cảnh báo docstring đầu file — TẮT
                                                # sát thương ở bản đầu tiên theo xác nhận.
            ),
        ],
        # Dải Sương Uế phủ x=4-5 cho MỌI y (0-9) -> chặn ngang toàn bộ chiều Bắc-Nam,
        # nhưng KHÔNG phủ lên góc nào (góc chỉ ở x=0 hoặc x=9) -> spawn TỰ ĐỘNG vẫn rơi
        # đúng 2 góc chéo (0,0)/(9,9) — 2 bên vẫn đứng đối diện qua dải sông, đúng tinh
        # thần bản gốc (0,5)/(9,5), chỉ khác là chuẩn hoá về đúng góc thay vì cạnh giữa.
    ),

    # =================================================================
    # NGỤC TỐI — nước ngầm ngập tầng móng, 1 khu lớn ở nửa dưới bản đồ.
    # =================================================================
    "nguc_toi": _build_map(
        "nguc_toi", "🔗 Ngục Tối",
        zones=[
            TerrainZone(
                x_range=(0, 9), y_range=(0, 4), depth=DEPTH_DEEP,
                label="Tầng Móng Ngập Nước",
            ),
        ],
        # Tầng Móng Ngập Nước phủ y=0-4 CHO MỌI x (0-9) -> cả 2 góc Nam ((0,0) VÀ (9,0))
        # đều dính Nước Sâu -> assign_default_spawns() loại cả 2 cặp góc chéo (cặp nào
        # cũng dính đúng 1 góc Nam), rơi xuống bước 3 (quét viền) -> đã CHẠY THẬT ra kết
        # quả (9,5,0)/(0,9,0): cả 2 vẫn nằm ngoài vùng ngập, xa nhau nhất có thể trong
        # phần bản đồ đi lại được (spawn cũ (0,9)/(9,9) gần nhau hơn — chỉ cách 9 bước,
        # cặp thuật toán chọn cách nhau ~9.85 bước).
    ),

    # =================================================================
    # NGÔI LÀNG VEN VÁCH ĐÁ — vũng nước mưa nông, rải rác, không cản đường.
    # =================================================================
    "ngoi_lang_ven_vach_da": _build_map(
        "ngoi_lang_ven_vach_da", "🏘️ Ngôi Làng Ven Vách Đá",
        zones=[
            TerrainZone(x_range=(1, 2), y_range=(1, 2), depth=DEPTH_SHALLOW, label="Vũng Nước Mưa A"),
            TerrainZone(x_range=(6, 7), y_range=(4, 5), depth=DEPTH_SHALLOW, label="Vũng Nước Mưa B"),
            TerrainZone(x_range=(3, 4), y_range=(7, 8), depth=DEPTH_SHALLOW, label="Vũng Nước Mưa C"),
        ],
        # Toàn bộ 3 vũng đều Nước Nông (không bị né, chỉ chậm hơn khi đứng trong) ->
        # spawn TỰ ĐỘNG rơi đúng 2 góc chéo (0,0)/(9,9).
    ),

    # =================================================================
    # 6 KÊNH CÒN LẠI — toàn Đất Liền, không có zone nước (xem docstring đầu file).
    # 3/6 kênh (Thánh Đường/Lâu Đài Hoàng Gia/Tháp Đôi) là Sảnh Thẩm Định — đặt
    # zone 🔮 Sảnh Thẩm Định 2x2 giữa bản đồ (không có zone nước nào để né).
    # =================================================================
    "thanh_duong": _build_map(
        "thanh_duong", "⛪ Thánh Đường",
        zones=[_initiation_hall_zone((4, 5), (4, 5))],
    ),
    "giao_duong_trang": _build_map("giao_duong_trang", "🕊️ Giáo Đường Trắng"),
    "lau_dai_hoang_gia": _build_map(
        "lau_dai_hoang_gia", "🏰 Lâu Đài Hoàng Gia",
        zones=[_initiation_hall_zone((4, 5), (4, 5))],
    ),
    "thap_doi": _build_map(
        "thap_doi", "🗼 Tháp Đôi",
        zones=[_initiation_hall_zone((4, 5), (4, 5))],
    ),
    "vung_ria": _build_map("vung_ria", "🌫️ Vùng Rìa"),
    "vuc_tham": _build_map("vuc_tham", "🕳️ Vực Thẳm"),

    # =================================================================
    # 🗼 CHÂN THÁP ZENITH — cửa vào Đại Mê Cung Babel (core/babel_tower.py,
    # cogs/babel_party.py). KHÔNG nằm trong vòng khép kín 11 kênh chính — chỉ nối
    # DUY NHẤT 1 Cổng vào/ra với "vung_ria" (xem _link_gate bên dưới), giống 1 nhánh
    # cụt (spur) thay vì 1 mắt xích trong vòng, đúng tinh thần "cửa riêng dẫn tới
    # tháp" chứ không phải 1 điểm dừng chân giữa đường như 11 kênh kia. Toàn Đất Liền,
    # không zone nước/hazard — chỉ là sảnh chờ trước khi vào `/babel_enter`.
    # =================================================================
    "chan_thap_zenith": _build_map("chan_thap_zenith", "🗼 Chân Tháp Zenith"),

    # =================================================================
    # 🏛️ HỘI MẠO HIỂM GIẢ (Fake Adventurer's Guild) — 5 khu vực, MỖI khu vực là 1 map
    # RIÊNG + 1 Thread Discord RIÊNG (xem core/guild_hall.py) — đổi khu vực = băng qua
    # Cổng sang map khác (giống hệt cơ chế 11 kênh chính), CHỈ khác ở chỗ Cổng ở đây
    # không đổi "kênh Discord" mà đổi "Thread Discord" (channel_key vẫn hoạt động y hệt,
    # vì Thread cũng có channel_id thật, xem apply_gate_teleport()).
    #
    # Bản đồ nhỏ (6x6, đủ dùng cho 1 sảnh chức năng) — mỗi khu có 1-2 zone chức năng
    # (label) đặt giữa bản đồ, dùng chung helper _function_zone() bên dưới, KHÔNG đè
    # lên spawn góc mặc định ((0,0)/(5,5)).
    # =================================================================
    "hoi_mao_hiem_dai_sanh": _build_map(
        "hoi_mao_hiem_dai_sanh", "🏛️ Hội Mạo Hiểm Giả — Đại Sảnh",
        width=6, height=6,
        zones=[
            _function_zone((1, 1), (2, 3), "🗂️ Quầy Tiếp Tân"),
            _function_zone((4, 4), (2, 3), "📜 Bảng Nhiệm Vụ"),
        ],
    ),
    "hoi_mao_hiem_quan_ruou": _build_map(
        "hoi_mao_hiem_quan_ruou", "🍺 Hội Mạo Hiểm Giả — Quán Rượu / Nhà Hàng",
        width=6, height=6,
    ),
    "hoi_mao_hiem_giao_thuong": _build_map(
        "hoi_mao_hiem_giao_thuong", "⚖️ Hội Mạo Hiểm Giả — Giao Thương & Kiểm Định",
        width=6, height=6,
        zones=[
            _function_zone((1, 1), (2, 3), "💰 Quầy Thu Mua Vật Phẩm"),
            _function_zone((4, 4), (2, 3), "🔍 Phòng Thẩm Định"),
        ],
    ),
    "hoi_mao_hiem_quan_ly": _build_map(
        "hoi_mao_hiem_quan_ly", "🗝️ Hội Mạo Hiểm Giả — Chức Năng & Quản Lý",
        width=6, height=6,
        zones=[
            _function_zone((1, 1), (2, 3), "🏢 Phòng Trưởng Hội"),
            _function_zone((4, 4), (2, 3), "🔑 Kho Lưu Trữ Vũ Khí/Vật Tư"),
        ],
    ),
    "hoi_mao_hiem_san_tap": _build_map(
        "hoi_mao_hiem_san_tap", "🏋️ Hội Mạo Hiểm Giả — Sân Tập / Phòng Huấn Luyện",
        width=6, height=6,
        zones=[
            # 🎯 Bia Tập — nơi ĐỨNG để dùng !atk/!kynang/!focus lên Ma Nộm Luyện Tập
            # (core/duel_dummy.py) khi không tag đối thủ nào — xem cogs/duel_dummy.py::
            # is_at_training_dummy(). Đặt giữa bản đồ (không đè spawn góc mặc định
            # (0,0)/(5,5)), giống 2 zone chức năng của "hoi_mao_hiem_quan_ly".
            _function_zone((2, 3), (2, 3), DUMMY_ZONE_LABEL),
        ],
    ),
}

# =================================================================
# 🚪 CỔNG (Gate) — dịch chuyển 2 chiều giữa 2 map khác nhau khi bước chân vào đúng ô.
# =================================================================
def _link_gate(
    map_a_key: str, a_zone: tuple[tuple[int, int], tuple[int, int]], a_spawn_at_b: tuple[int, int, int],
    map_b_key: str, b_zone: tuple[tuple[int, int], tuple[int, int]], b_spawn_at_a: tuple[int, int, int],
    label_a_to_b: str = "🚪 Cổng", label_b_to_a: str = "🚪 Cổng",
) -> None:
    """Nối 2 map ĐÃ TỒN TẠI trong CHANNEL_MAPS thành 1 cặp Cổng 2 CHIỀU — gọi SAU KHI
    toàn bộ CHANNEL_MAPS đã dựng xong (2 map phải có sẵn trong dict).

    Đứng ở BẤT KỲ ô nào trong `a_zone` (x_range, y_range) của `map_a_key` -> tự động
    dịch tới `a_spawn_at_b` (x, y, z) bên `map_b_key`, và ngược lại. Chỉ cần gọi 1 LẦN
    cho 1 cặp map — hàm tự thêm ĐÚNG 2 Gate (1 mỗi map, trỏ ngược nhau), KHÔNG cần tự
    tay viết Gate(...) 2 lần.

    ⚠️ Hàm KHÔNG tự kiểm tra `a_zone`/`b_zone` có đè lên spawn_a/spawn_b hay zone Nước
    Sâu có sẵn của map đó hay không — tự chọn toạ độ AN TOÀN (Đất Liền, không phải góc
    spawn mặc định) khi gọi, để tránh vòng lặp "vừa spawn đã bị hút qua cổng ngay".
    """
    map_a = CHANNEL_MAPS[map_a_key]
    map_b = CHANNEL_MAPS[map_b_key]
    map_a.gates.append(Gate(
        x_range=a_zone[0], y_range=a_zone[1],
        target_map_key=map_b_key, target_position=a_spawn_at_b,
        label=label_a_to_b,
    ))
    map_b.gates.append(Gate(
        x_range=b_zone[0], y_range=b_zone[1],
        target_map_key=map_a_key, target_position=b_spawn_at_a,
        label=label_b_to_a,
    ))


# =================================================================
# 🚪🔗 MẠNG LƯỚI CỔNG — nối toàn bộ 11 kênh thành 1 VÒNG KHÉP KÍN theo đúng thứ tự
# hiển thị trong danh sách kênh Discord (xem ảnh xác nhận từ người dùng):
#   ngôi_làng -> thánh_đường -> giáo_đường_trắng -> hầm_mộ -> lâu_đài_hoàng_gia
#   -> tháp_đôi -> rừng_phù_thủy -> vùng_rìa -> ngục_tối -> vùng_đất_cấm
#   -> vực_thẳm -> (khép vòng về) ngôi_làng
#
# "rừng_phù_thủy" và "ngôi_làng" có THÊM 1 cổng thứ 3 (cặp gốc đã có từ trước) —
# 2 map này tự nhiên trở thành HUB của vòng, cho phép đi tắt thay vì phải đi hết
# 1 vòng đủ 11 bước. Mọi toạ độ cổng/điểm hạ cánh bên dưới đã được kiểm tra thủ
# công để KHÔNG đè lên: vùng nước (Deep/Shallow), vùng Sảnh Thẩm Định (4-5,4-5)
# của 4 map hub, spawn mặc định (0,0)/(9,9), VÀ spawn THẬT LỆCH của "nguc_toi"
# ((9,5)/(0,9) — xem ghi chú tại _build_map("nguc_toi", ...) phía trên).
# =================================================================

# --- Cổng gốc (đã có từ trước) — ngôi_làng <-> rừng_phù_thủy — GIỮ NGUYÊN Y HỆT bản
# gốc (ô đơn (5,9), KHÔNG phải cả vùng 5x5 — bản nháp trước đó của tôi từng gõ nhầm
# thành ((5,9),(5,9)), đè lên Vũng Nước Mưa B (6-7,4-5), đã kiểm tra lại và sửa đúng). ---
_link_gate(
    "ngoi_lang_ven_vach_da", ((5, 5), (9, 9)), (8, 5, 0),
    "rung_phu_thuy", ((8, 8), (8, 8)), (5, 0, 0),
    label_a_to_b="🚪 Cổng Rừng Già", label_b_to_a="🚪 Cổng Ngôi Làng",
)

# --- ngôi_làng <-> thánh_đường ---
_link_gate(
    "ngoi_lang_ven_vach_da", ((8, 8), (1, 1)), (8, 0, 0),
    "thanh_duong", ((1, 1), (8, 8)), (4, 0, 0),
    label_a_to_b="🚪 Cổng Thánh Đường", label_b_to_a="🚪 Cổng Ngôi Làng",
)

# --- thánh_đường <-> giáo_đường_trắng ---
_link_gate(
    "thanh_duong", ((8, 8), (8, 8)), (2, 9, 0),
    "giao_duong_trang", ((1, 1), (8, 8)), (0, 1, 0),
    label_a_to_b="🚪 Cổng Giáo Đường Trắng", label_b_to_a="🚪 Cổng Thánh Đường",
)

# --- giáo_đường_trắng <-> hầm_mộ ---
_link_gate(
    "giao_duong_trang", ((8, 8), (1, 1)), (0, 2, 0),
    "ham_mo", ((1, 1), (8, 8)), (7, 0, 0),
    label_a_to_b="🚪 Cổng Hầm Mộ", label_b_to_a="🚪 Cổng Giáo Đường Trắng",
)

# --- hầm_mộ <-> lâu_đài_hoàng_gia ---
_link_gate(
    "ham_mo", ((8, 8), (1, 1)), (8, 0, 0),
    "lau_dai_hoang_gia", ((1, 1), (8, 8)), (9, 7, 0),
    label_a_to_b="🚪 Cổng Lâu Đài Hoàng Gia", label_b_to_a="🚪 Cổng Hầm Mộ",
)

# --- lâu_đài_hoàng_gia <-> tháp_đôi ---
_link_gate(
    "lau_dai_hoang_gia", ((8, 8), (8, 8)), (0, 2, 0),
    "thap_doi", ((1, 1), (8, 8)), (0, 1, 0),
    label_a_to_b="🚪 Cổng Tháp Đôi", label_b_to_a="🚪 Cổng Lâu Đài Hoàng Gia",
)

# --- tháp_đôi <-> rừng_phù_thủy ---
_link_gate(
    "thap_doi", ((8, 8), (1, 1)), (9, 4, 0),
    "rung_phu_thuy", ((9, 9), (0, 0)), (9, 7, 0),
    label_a_to_b="🚪 Cổng Rừng Phù Thủy", label_b_to_a="🚪 Cổng Tháp Đôi",
)

# --- rừng_phù_thủy <-> vùng_rìa ---
_link_gate(
    "rung_phu_thuy", ((0, 0), (9, 9)), (0, 2, 0),
    "vung_ria", ((1, 1), (8, 8)), (0, 4, 0),
    label_a_to_b="🚪 Cổng Vùng Rìa", label_b_to_a="🚪 Cổng Rừng Phù Thủy",
)

# --- vùng_rìa <-> ngục_tối ---
_link_gate(
    "vung_ria", ((8, 8), (1, 1)), (0, 7, 0),
    "nguc_toi", ((1, 1), (8, 8)), (9, 7, 0),
    label_a_to_b="🚪 Cổng Ngục Tối", label_b_to_a="🚪 Cổng Vùng Rìa",
)

# --- ngục_tối <-> vùng_đất_cấm ---
_link_gate(
    "nguc_toi", ((8, 8), (6, 6)), (2, 0, 0),
    "vung_dat_cam", ((1, 1), (8, 8)), (9, 8, 0),
    label_a_to_b="🚪 Cổng Vùng Đất Cấm", label_b_to_a="🚪 Cổng Ngục Tối",
)

# --- vùng_đất_cấm <-> vực_thẳm ---
_link_gate(
    "vung_dat_cam", ((8, 8), (1, 1)), (0, 2, 0),
    "vuc_tham", ((1, 1), (8, 8)), (7, 9, 0),
    label_a_to_b="🚪 Cổng Vực Thẳm", label_b_to_a="🚪 Cổng Vùng Đất Cấm",
)

# --- vực_thẳm <-> ngôi_làng (KHÉP VÒNG) ---
_link_gate(
    "vuc_tham", ((8, 8), (1, 1)), (0, 2, 0),
    "ngoi_lang_ven_vach_da", ((0, 0), (5, 5)), (9, 7, 0),
    label_a_to_b="🚪 Cổng Ngôi Làng", label_b_to_a="🚪 Cổng Vực Thẳm",
)

# --- vùng_rìa <-> chân_tháp_zenith (NHÁNH CỤT, ngoài vòng chính) ---
# Toạ độ (5,0) trên "vung_ria" và (5,9) trên "chan_thap_zenith" đều KHÔNG đè lên 2
# Cổng có sẵn của vung_ria (cell (1,8) nối rừng_phù_thủy, cell (8,1) nối ngục_tối)
# hay spawn mặc định (0,0)/(9,9) của cả 2 map (cả 2 map đều không có zone nước nên
# spawn tự động rơi đúng 2 góc chéo đó) — đã kiểm tra thủ công để không trùng.
_link_gate(
    "vung_ria", ((5, 5), (0, 0)), (5, 2, 0),
    "chan_thap_zenith", ((5, 5), (9, 9)), (5, 2, 0),
    label_a_to_b="🗼 Cổng Chân Tháp Zenith", label_b_to_a="🚪 Cổng Vùng Rìa",
)

# =================================================================
# 🏛️ MẠNG LƯỚI CỔNG — HỘI MẠO HIỂM GIẢ, kiểu HÌNH SAO (Đại Sảnh làm hub, nối thẳng
# tới cả 4 khu còn lại — khớp mô tả "Đại sảnh chính... trung tâm hoạt động hằng ngày",
# đi khu nào cũng chỉ mất đúng 1 lần băng Cổng qua Đại Sảnh, không cần vòng qua hết).
#
# Mỗi map 6x6 (x/y: 0-5), spawn mặc định rơi đúng 2 góc chéo (0,0)/(5,5) (toàn Đất
# Liền, không zone nước/hazard nào che góc). Toạ độ Cổng/điểm hạ cánh bên dưới đã
# kiểm tra thủ công (chạy thử qua core/field_position.py thật) để KHÔNG đè lên:
# 2 góc spawn, 2 zone chức năng (Đại Sảnh/Giao Thương/Quản Lý: cột x1,y2-3 và cột
# x4,y2-3), hay bất kỳ Cổng nào khác của CÙNG map.
#
# 🚪 CỔNG VÀO — đặt tại "ngoi_lang_ven_vach_da" (nơi đông dân cư, theo lựa chọn đã xác
# nhận), ô (5,2) — KHÔNG đè lên 3 Vũng Nước Mưa (1-2,1-2)/(6-7,4-5)/(3-4,7-8), 3 Cổng
# khác đã có của map này (5,9)/(8,1)/(0,5), hay spawn (0,0)/(9,9).
# =================================================================
_link_gate(
    "ngoi_lang_ven_vach_da", ((5, 5), (2, 2)), (1, 1, 0),
    "hoi_mao_hiem_dai_sanh", ((2, 2), (0, 0)), (7, 2, 0),
    label_a_to_b="🏛️ Cổng Hội Mạo Hiểm Giả", label_b_to_a="🚪 Cổng Ngôi Làng",
)
_link_gate(
    "hoi_mao_hiem_dai_sanh", ((3, 3), (0, 0)), (3, 4, 0),
    "hoi_mao_hiem_quan_ruou", ((2, 2), (0, 0)), (4, 1, 0),
    label_a_to_b="🍺 Cổng Quán Rượu", label_b_to_a="🏛️ Cổng Đại Sảnh",
)
_link_gate(
    "hoi_mao_hiem_dai_sanh", ((0, 0), (2, 2)), (3, 4, 0),
    "hoi_mao_hiem_giao_thuong", ((2, 2), (0, 0)), (1, 4, 0),
    label_a_to_b="⚖️ Cổng Giao Thương", label_b_to_a="🏛️ Cổng Đại Sảnh",
)
_link_gate(
    "hoi_mao_hiem_dai_sanh", ((0, 0), (3, 3)), (3, 4, 0),
    "hoi_mao_hiem_quan_ly", ((2, 2), (0, 0)), (4, 4, 0),
    label_a_to_b="🗝️ Cổng Quản Lý", label_b_to_a="🏛️ Cổng Đại Sảnh",
)
_link_gate(
    "hoi_mao_hiem_dai_sanh", ((5, 5), (2, 2)), (3, 4, 0),
    "hoi_mao_hiem_san_tap", ((2, 2), (0, 0)), (2, 4, 0),
    label_a_to_b="🏋️ Cổng Sân Tập", label_b_to_a="🏛️ Cổng Đại Sảnh",
)

# map_key -> tên hiển thị ngắn (KHÔNG kèm "Hội Mạo Hiểm Giả —") cho tab điều hướng
# nhanh trong embed, dùng ở cogs/guild_hall.py — tách riêng khỏi display_name đầy đủ
# của ChannelMap vì display_name cần đủ ngữ cảnh khi hiện ở /vitri chung, còn tab
# điều hướng cần ngắn gọn.
GUILD_HALL_AREA_KEYS: list[str] = [
    "hoi_mao_hiem_dai_sanh", "hoi_mao_hiem_quan_ruou", "hoi_mao_hiem_giao_thuong",
    "hoi_mao_hiem_quan_ly", "hoi_mao_hiem_san_tap",
]
GUILD_HALL_ENTRY_MAP_KEY = "hoi_mao_hiem_dai_sanh"

# =================================================================
# 🛂 "Giấy Thông Hành" (Map Passport) — map_key -> list role KEY (khớp
# config.py::MAP_PASSPORT_ROLE_IDS; riêng "vat_the_an_mon" là NGOẠI LỆ trỏ thẳng tới
# config.CORRUPTED_ROLE_ID thay vì 1 biến MAP_PASSPORT_* riêng, xem
# core/map_gates.py::_role_id_for_key()). Chỉ cần giữ ĐÚNG 1 TRONG các role liệt kê
# (OR, KHÔNG cần đủ hết) mới được bước qua Cổng dẫn VÀO map đó — map KHÔNG có mặt
# trong dict này thì KHÔNG giới hạn gì, ai cũng qua được như trước (giữ nguyên hành vi
# mặc định cho 6 map còn lại: rung_phu_thuy, thanh_duong, giao_duong_trang, thap_doi,
# vung_ria, ngoi_lang_ven_vach_da).
#
# ⚠️ Việc chặn CHỈ áp dụng đúng tại Cổng dẫn THẲNG vào map bị giới hạn — mọi Cổng khác
# nối 2 map KHÔNG bị giới hạn (VD ngục_tối <-> vùng_rìa) hoàn toàn không bị ảnh hưởng,
# vì mỗi Gate (core/field_position.py::Gate) là 1 liên kết ĐỘC LẬP giữa đúng 2 map —
# không có khái niệm "phải đi xuyên qua map bị chặn mới sang được map khác". Ai thiếu
# giấy thông hành của "vực_thẳm" chẳng hạn vẫn tự do đi lại BÌNH THƯỜNG giữa mọi map
# còn lại trong vòng, chỉ riêng đúng Cổng vào "vực_thẳm" là bị chặn.
# =================================================================
MAP_GATE_REQUIRED_ROLES: dict[str, list[str]] = {
    "vuc_tham": ["vat_the_an_mon"],
    "vung_dat_cam": ["nha_nghien_cuu", "truong_nghien_cuu"],
    "ham_mo": ["dao_phu", "quan_nguc", "tu_nhan", "hiep_si", "truong_hiep_si"],
    "nguc_toi": ["dao_phu", "quan_nguc", "tu_nhan"],
    "lau_dai_hoang_gia": [
        "quoc_vuong", "hiep_si", "truong_hiep_si",
        "truong_lu_doan_phap_su_hoang_gia", "phap_su_hoang_gia",
    ],
}


def gate_required_roles(map_key: str) -> list[str]:
    """Danh sách role KEY (quan hệ OR — cần đúng 1) để được bước vào `map_key` — rỗng
    (`[]`) nghĩa là map đó không giới hạn gì."""
    return MAP_GATE_REQUIRED_ROLES.get(map_key, [])


CHANNEL_MAP_KEYS: list[str] = list(CHANNEL_MAPS.keys())


def get_channel_map(map_key: str) -> ChannelMap | None:
    """Bản đồ theo key, None nếu key lạ/chưa khai báo. Tên hàm giữ nguyên
    "get_channel_map" (module vẫn tên data/channel_maps.py) vì đã có nơi khác
    (config.py::FIELD_CHANNEL_IDS) import theo tên này — chỉ tham số đổi tên
    channel_key -> map_key cho khớp ChannelMap.map_key, không đổi tên hàm/module để
    tránh phải sửa dây chuyền sang các file chưa kiểm tra hết."""
    return CHANNEL_MAPS.get(map_key)