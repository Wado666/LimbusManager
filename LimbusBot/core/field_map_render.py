"""core/field_map_render.py

Vẽ bản đồ Field Position (core/field_position.py) thành 1 ẢNH PNG THẬT bằng Pillow —
gắn kèm embed qua `discord.File` + `embed.set_image(url="attachment://...")`.

Người dùng thật: cogs/personal_skills.py (Đấu Ma Pháp — `!move`, `!vitri`). Module này
ban đầu viết cho cogs/field_duel.py (1 chế độ PvP field 1v1 riêng, ĐÃ XOÁ khỏi repo vì
trùng tên lệnh `!move` và chưa từng được nạp thật trong main.py) — logic vẽ không phụ
thuộc gì vào file đó nên tái dùng lại được nguyên vẹn cho hệ N-người hiện tại, chỉ mở
rộng thêm PLAYER_COLORS (xem bên dưới).

⚠️ TẠI SAO LÀ PNG, KHÔNG PHẢI SVG: Discord KHÔNG render SVG trong embed (chỉ nhận
ảnh raster thật — PNG/JPG/GIF/WebP qua file đính kèm hoặc URL ảnh). Muốn có "bản đồ
trực quan" hiện được trong Discord bắt buộc phải xuất ra ảnh raster ngay tại runtime,
đây là lý do module này dùng PIL thay vì vẽ SVG.

⚠️ Module CÓ import PIL (Pillow) — KHÔNG import discord (đóng gói thành discord.File
là việc của cogs/field_duel.py, giữ đúng ranh giới "core lo dữ liệu/logic, cogs lo
Discord" như phần lớn core/*.py khác, dù core/hardcore_roles.py có phá lệ tương tự vì
lý do khác — mỗi module chỉ import ĐÚNG những gì bản thân nó cần).

⚠️ PHỤ THUỘC MỚI: dự án cần cài `pillow` (`pip install pillow`) nếu chưa có trong
requirements — KHÔNG có sẵn từ trước ở bất kỳ core/*.py nào khác trong dự án.

===================================================================
QUY ƯỚC VẼ:
===================================================================
- Vẽ TẠI z=0 (lớp Mặt Đất) — bản đồ 2D top-down, không phân tầng cao độ trên ảnh này
  (người chơi ở z khác 0 vẫn hiện đúng ô x/y, chỉ không thấy cao độ qua ảnh — xem
  describe_position() ở core/field_position.py để biết cao độ dạng text).
- Trục: x = Đông (phải), y = Bắc (trên) — ẢNH có gốc (0,0) ở GÓC TRÊN-TRÁI nên phải
  LẬT NGƯỢC hàng khi vẽ (hàng ảnh = height - 1 - y), để "Bắc" luôn nằm phía TRÊN ảnh,
  đúng cảm giác la bàn thật, khớp quy ước describe_position()/describe_distance().
- Màu đất/nước khớp ĐÚNG bộ emoji đã dùng ở DEPTH_DISPLAY (core/field_position.py):
  🟩 Đất Liền = xanh lá, 🟦 Nước Nông = xanh dương, 🟥 Nước Sâu = đỏ.
- 🔮 MỌI zone LAND (không hazard/nước) có đặt label (không riêng gì
  INITIATION_HALL_ZONE_LABEL — "Sảnh Thẩm Định" như bản cũ) đều được tô overlay tím
  bán trong suốt + viền tím đặc + 1 chữ cái đại diện giữa khối, ĐÈ LÊN màu depth thường
  (không thay thế) — phân biệt với 🟪 "G" (Cổng) bằng tông tím ĐẬM hơn. Zone label gắn
  trên zone NƯỚC/hazard (VD "Khúc Sông Chính") CỐ Ý không được highlight kiểu này, giữ
  nguyên chỉ tô theo màu depth như trước — xem lý do ở khối "--- Vùng có label ---"
  trong render_field_map(). Mỗi label KHÁC NHAU trên CÙNG 1 map được vẽ THÀNH CỤM
  RIÊNG (viền/chữ cái riêng), không gộp lẫn nhau.
"""
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from core.field_position import DEPTH_LAND, DEPTH_SHALLOW, DEPTH_DEEP

CELL_SIZE = 44
MARGIN_LEFT = 34
MARGIN_TOP = 34
MARGIN_RIGHT = 14
MARGIN_BOTTOM = 46  # +16 so với trước — chừa thêm 1 dòng cho nhãn "↓ Nam · ← Tây" dưới hàng số x.

COLOR_BG = (24, 26, 31)
COLOR_GRID = (60, 64, 72)
COLOR_LAND = (52, 96, 58)
COLOR_SHALLOW = (44, 92, 130)
COLOR_DEEP = (120, 40, 40)
COLOR_TEXT = (230, 230, 230)
COLOR_TEXT_DIM = (150, 154, 160)
COLOR_RANGE_RING = (240, 196, 64)
COLOR_GATE = (200, 90, 235)  # tím — viền + chữ "G" đánh dấu ô Cổng (core/field_position.py::Gate),
                              # KHÔNG dùng emoji thật (font DejaVu không có glyph, ra ô tofu vỡ).
COLOR_HALL = (120, 60, 200)  # tím ĐẬM hơn COLOR_GATE (dễ phân biệt 2 loại vùng cùng tông tím) —
                              # overlay bán trong suốt + viền đặc cho MỌI zone có đặt label
                              # (TerrainZone.label khác rỗng) — trước bản sửa này CHỈ đúng 1
                              # label cố định (INITIATION_HALL_ZONE_LABEL — "Sảnh Thẩm Định")
                              # được đặc cách vẽ, mọi zone label khác (VD 6 zone chức năng của
                              # Hội Mạo Hiểm Giả — Bảng Nhiệm Vụ, Quầy Thu Mua Vật Phẩm, Phòng
                              # Trưởng Hội...) CHỈ hiện qua text (!vitri), không hề được vẽ lên
                              # ảnh — 1 khối đất y hệt terrain thường, không ai biết đứng đúng
                              # vùng hay chưa nếu không gõ lệnh riêng để kiểm tra/đọc source.
COLOR_HALL_FILL = (*COLOR_HALL, 90)  # alpha 90/255 — đủ rõ để thấy khác biệt với nền LAND
                              # thường, nhưng KHÔNG che mất lưới ô/chấm người chơi đứng trong đó.

# 🚨 VÙNG NGUY HIỂM (MỚI) — ô đang bị Vorpal Blade (Alice, core/babel_realtime_boss.py)
# đánh dấu Air Slash/cảnh báo Melee, xem tham số `danger_zones` mới ở render_field_map().
# Alpha CAO HƠN HẲN COLOR_HALL_FILL (170 so với 90) — đây là cảnh báo "phải rời NGAY",
# cần nổi bật hơn hẳn 1 zone chức năng/roleplay thuần tuý.
COLOR_DANGER = (225, 30, 30)
COLOR_DANGER_FILL = (*COLOR_DANGER, 170)

DEPTH_COLOR = {
    DEPTH_LAND: COLOR_LAND,
    DEPTH_SHALLOW: COLOR_SHALLOW,
    DEPTH_DEEP: COLOR_DEEP,
}

# Màu chấm người chơi theo color_index — mở rộng 6 màu cho hệ N-người của
# cogs/personal_skills.py (Đấu Ma Pháp, không còn khái niệm "2 phe cố định" như
# cogs/field_duel.py cũ, xem docstring core/field_position.py) — hết 6 màu thì tự lặp
# lại (color_index % len(PLAYER_COLORS), xem vòng lặp vẽ chấm bên dưới), không crash
# dù bao nhiêu người cùng đứng trên 1 bản đồ.
PLAYER_COLORS = [
    (240, 196, 64),   # vàng
    (94, 190, 240),   # xanh dương nhạt
    (120, 220, 120),  # xanh lá nhạt
    (230, 120, 200),  # hồng magenta
    (240, 140, 60),   # cam
    (170, 140, 240),  # tím nhạt
]

# 🧟 Chấm QUÁI (Babel Tower, core/babel_tower.py) — vẽ dạng KIM CƯƠNG (diamond), KHÁC
# HẲN hình dạng chấm tròn của người chơi ở trên, để 2 loại không bị nhầm lẫn khi cùng
# xuất hiện chung 1 bản đồ (trước bản này render_field_map() chỉ biết vẽ người chơi —
# xem tham số `mobs` mới ở render_field_map()). Quái thường 1 màu cố định (không random
# theo index như PLAYER_COLORS, vì số lượng quái/tầng biến động và không cần phân biệt
# "quái nào với quái nào" bằng màu — số thứ tự ghi TRONG hình kim cương đã đủ để đối
# chiếu với /babel_status), Boss dùng màu vàng-cam nổi bật hơn hẳn để nhận ra ngay.
COLOR_MOB = (205, 70, 70)        # đỏ — quái thường.
COLOR_MOB_BOSS = (255, 196, 40)  # vàng cam đậm — quái Boss (mob["is_boss"] = True).

# ⚠️ FONT ĐA NỀN TẢNG — bản gốc chỉ có 2 đường dẫn Linux (DejaVu), nên trên Windows (dev
# máy cá nhân chạy `python main.py` trực tiếp, không qua Docker/Linux server) luôn rơi
# về ImageFont.load_default() — font bitmap built-in của Pillow KHÔNG có glyph tiếng
# Việt có dấu (Bắc/Đông/Nam/Tây...), hiện ra ký tự vỡ/tofu thay vì chữ thật (đã xảy ra
# thật, xem ảnh lỗi người dùng gửi). Thêm path Windows (Arial — có sẵn trên MỌI bản
# Windows, hỗ trợ Unicode Latin Extended đủ cho tiếng Việt) VÀ macOS làm phương án dự
# phòng tiếp theo, TRƯỚC KHI rơi về load_default() như cũ (vẫn giữ làm phương án cuối
# cùng, không bao giờ crash dù thiếu hết mọi path).
import os as _os

_FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    _os.path.join(_os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arialbd.ttf"),
    _os.path.join(_os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf"),
    _os.path.join(_os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeui.ttf"),
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


def _font(size: int) -> ImageFont.ImageFont:
    """Font hệ thống DejaVu (có sẵn trên hầu hết môi trường Linux chạy bot) — rơi về
    font mặc định PIL (bitmap, xấu hơn nhưng KHÔNG BAO GIỜ crash) nếu môi trường thiếu
    cả 2 đường dẫn trên."""
    for path in _FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _label_letter(label: str) -> str:
    """1 chữ cái đại diện cho 1 TerrainZone.label bất kỳ (VD "🗂️ Quầy Tiếp Tân" -> "Q"),
    dùng để vẽ giữa khối highlight trên bản đồ (xem khối '--- Vùng có label ---' ở
    render_field_map()) — THAY cho chữ "S" hard-code cũ (trước bản sửa này chỉ đúng 1
    label "🔮 Sảnh Thẩm Định" được vẽ, nên 1 chữ cố định là đủ; giờ MỌI label đều được
    vẽ nên cần suy ra đúng chữ cái của TỪNG label).

    Bỏ qua emoji/ký tự không phải chữ cái ở đầu label (font DejaVu không có glyph
    emoji, ra ô tofu vỡ nếu lỡ lấy nhầm emoji — xem docstring COLOR_GATE) — lấy CHỮ CÁI
    LATIN (kể cả có dấu tiếng Việt, DejaVu hỗ trợ đủ) ĐẦU TIÊN tìm thấy, viết hoa. Trả
    về "?" nếu label không có chữ cái Latin nào (không nên xảy ra với data hiện có,
    nhưng an toàn không crash)."""
    for ch in label:
        if ch.isalpha():  # str.isalpha() nhận diện được cả chữ Latin có dấu tiếng
                            # Việt (đã kiểm chứng), tự bỏ qua emoji/khoảng trắng/ký tự
                            # variation-selector (VD "️" đi kèm sau emoji 🗂️) — không
                            # cần tự liệt kê tay bảng chữ cái tiếng Việt.
            return ch.upper()
    return "?"


def render_field_map(chan_map, players: list[dict] | None = None,
                      attack_range: int | None = None,
                      mobs: list[dict] | None = None,
                      cell_size: int | None = None,
                      danger_zones: list[dict] | None = None) -> BytesIO:
    """Vẽ `chan_map` (core/field_position.py::ChannelMap) ra 1 ảnh PNG, trả về BytesIO
    đã seek(0) (sẵn sàng đưa thẳng vào `discord.File(buf, filename=...)`).

    `players` — list các dict, mỗi dict:
        {"x": int, "y": int, "label": str (chỉ lấy KÝ TỰ ĐẦU hiển thị trong chấm),
         "color_index": int (0/1, tuỳ chọn — mặc định lấy theo thứ tự trong list)}
    Rỗng/None -> chỉ vẽ bản đồ trống (dùng cho `!field_map` xem trước, chưa có trận).

    `attack_range` — nếu truyền (VD ATTACK_RANGE của cogs/field_duel.py) VÀ có ÍT
    NHẤT 2 người trong `players`, vẽ thêm 1 vòng tròn tầm đánh quanh người ĐẦU TIÊN
    trong list — bỏ qua (không vẽ vòng) nếu players không đủ 2 hoặc None.

    `mobs` — MỚI, dùng cho core/babel_tower.py (Babel Tower). List các dict:
        {"x": int, "y": int, "label": str (thường là số thứ tự "1"/"2"... khớp
         /babel_status, KHÔNG nên truyền ký tự emoji — font hệ thống không có glyph,
         ra ô tofu vỡ, xem ghi chú _FONT_PATHS ở trên), "is_boss": bool (tuỳ chọn,
         mặc định False)}
    Vẽ dạng KIM CƯƠNG (COLOR_MOB/COLOR_MOB_BOSS) — KHÁC HẲN hình chấm tròn của
    `players`, để 2 loại không lẫn nhau khi cùng xuất hiện. Rỗng/None -> không vẽ gì
    thêm (mọi lệnh gọi CŨ không truyền `mobs` vẫn chạy y hệt trước bản cập nhật này,
    KHÔNG cần sửa gì ở cogs/personal_skills.py).

    `cell_size` — MỚI, ghi đè CELL_SIZE (44px) mặc định cho ĐÚNG 1 lần gọi này. Dùng
    khi bản đồ lớn hơn hẳn khổ Đấu Ma Pháp thường (VD Babel Tower BABEL_MAP_SIZE=24 ô
    — nếu giữ nguyên 44px/ô, ảnh ra tới ~1100x1130px, vượt khổ hiển thị đẹp mặc định
    của Discord embed và tải nặng hơn cần thiết). None (mặc định) -> giữ nguyên CELL_SIZE
    như trước bản cập nhật này, KHÔNG ảnh hưởng bản đồ Đấu Ma Pháp hiện có. Font chữ
    hiện TRONG từng ô (số trục, chữ G/S, chữ cái trong chấm/kim cương) tự co giãn theo
    tỉ lệ `cell_size / CELL_SIZE` để không bị vỡ/tràn ô khi cell nhỏ lại; `font_title`
    (dòng "Bắc ↑ · Đông →" phía trên/dưới, không nằm trong ô nào) giữ nguyên cỡ.

    `danger_zones` — MỚI, dùng cho boss real-time (VD Alice, core/babel_realtime_boss.py)
    — list các dict {"x": int, "y": int}, MỖI ô được tô overlay ĐỎ bán trong suốt +
    viền đỏ đặc + dấu "!" giữa ô (Vorpal Blade Air Slash/cảnh báo Melee đang khoá vào ô
    đó). Vẽ SAU nền/label chức năng nhưng TRƯỚC Gate/quái/người chơi, để chấm người
    chơi vẫn nổi rõ trên nền đỏ nếu họ CHƯA kịp rời khỏi ô nguy hiểm. Rỗng/None (mặc
    định) -> không vẽ gì thêm, mọi lệnh gọi CŨ chạy y hệt trước bản cập nhật này."""
    players = players or []
    mobs = mobs or []
    cell = cell_size or CELL_SIZE
    font_scale = cell / CELL_SIZE
    w, h = chan_map.width, chan_map.height
    img_w = MARGIN_LEFT + w * cell + MARGIN_RIGHT
    img_h = MARGIN_TOP + h * cell + MARGIN_BOTTOM

    img = Image.new("RGB", (img_w, img_h), COLOR_BG)
    draw = ImageDraw.Draw(img)
    font_small = _font(max(9, round(13 * font_scale)))
    font_label = _font(max(10, round(16 * font_scale)))
    font_title = _font(15)

    def cell_xy(x: int, y: int) -> tuple[int, int]:
        row = h - 1 - y  # lật trục — Bắc (y lớn) nằm TRÊN ảnh, xem docstring đầu file.
        return MARGIN_LEFT + x * cell, MARGIN_TOP + row * cell

    # --- Nền từng ô, theo depth THẬT tại z=0 ---
    for x in range(w):
        for y in range(h):
            depth = chan_map.depth_at(x, y, 0)
            px, py = cell_xy(x, y)
            draw.rectangle(
                [px, py, px + cell - 1, py + cell - 1],
                fill=DEPTH_COLOR.get(depth, COLOR_LAND),
                outline=COLOR_GRID,
            )

    # --- Vùng có label (chức năng/roleplay THUẦN đất liền, depth=DEPTH_LAND) —
    # highlight VÙNG (không phải điểm), khác nền LAND thường, để nhìn ra ngay trên ảnh
    # thay vì chỉ biết qua dòng text của !vitri. TRƯỚC ĐÂY chỉ đặc cách đúng 1 label cố
    # định (INITIATION_HALL_ZONE_LABEL — "Sảnh Thẩm Định"), khiến mọi zone label KHÁC
    # cùng depth=LAND (VD 6 zone chức năng của Hội Mạo Hiểm Giả — Bảng Nhiệm Vụ, Quầy
    # Thu Mua Vật Phẩm, Phòng Trưởng Hội...) hoàn toàn vô hình trên ảnh, không ai biết
    # đứng đúng ô hay chưa nếu không đọc source. BẢN SỬA NÀY: gom mọi TerrainZone LAND
    # có label khác rỗng (zone label gắn trên zone NƯỚC/hazard CỐ Ý bị loại — xem lý do
    # ngay trong vòng lặp bên dưới), GOM RIÊNG THEO TỪNG LABEL (1 map có thể có nhiều
    # label khác nhau cùng lúc, VD Giao Thương có cả "💰 Quầy Thu Mua Vật Phẩm" LẪN "🔍
    # Phòng Thẩm Định") — mỗi label 1 tập ô/1 khối viền/1 chữ cái đại diện RIÊNG, không
    # gộp lẫn giữa 2 label khác nhau dù chúng có thể liền kề nhau trên bản đồ.
    labeled_cells: dict[str, set[tuple[int, int]]] = {}
    for zone in chan_map.zones:
        # ⚠️ CHỈ highlight zone THUẦN chức năng/roleplay (depth=DEPTH_LAND, VD 🔮 Sảnh
        # Thẩm Định + 6 zone Hội Mạo Hiểm Giả) — zone label gắn trên zone NƯỚC/hazard
        # (VD "Khúc Sông Chính" DEPTH_DEEP, "Vũng Nước Mưa A/B/C" DEPTH_SHALLOW) CỐ Ý
        # bỏ qua ở đây, giữ NGUYÊN hành vi cũ (chỉ tô màu theo depth, tên đọc qua
        # !vitri) vì 2 lý do: (1) tô tím đè lên sẽ làm mờ đúng ý nghĩa màu xanh/đỏ
        # (Nước Nông/Nước Sâu) đang dùng để báo hazard — 2 tầng ý nghĩa màu chồng lên
        # nhau gây rối chứ không giúp gì; (2) 1 map có thể có NHIỀU zone nước label gần
        # giống nhau (VD "Vũng Nước Mưa A"/"B"/"C" cùng 1 map) mà _label_letter() chỉ
        # lấy đúng 1 chữ cái đầu — cả 3 sẽ trùng chữ "V", mất khả năng phân biệt trên
        # ảnh nếu áp highlight chung cách này cho cả zone nước.
        if not zone.label or zone.depth != DEPTH_LAND:
            continue
        # 🌿🥀 Tường dây leo / gai thường / gai rậm (Briar Rose) vẽ RIÊNG TỪNG Ô ở khối bên
        # dưới — gộp bounding-box theo label sẽ tô cả vùng trống giữa các mảng.
        if zone.blocks_movement or zone.instant_death or zone.poison:
            continue
        cells = labeled_cells.setdefault(zone.label, set())
        for zx in range(zone.x_range[0], zone.x_range[1] + 1):
            for zy in range(zone.y_range[0], zone.y_range[1] + 1):
                if 0 <= zx < w and 0 <= zy < h:
                    cells.add((zx, zy))

    if labeled_cells:
        # Overlay RGBA riêng rồi composite 1 lần — tô đè trực tiếp bằng draw.rectangle()
        # (RGB, không có alpha) sẽ XOÁ MẤT màu nền depth thật bên dưới thay vì hoà trộn.
        # Gộp CHUNG 1 overlay cho TẤT CẢ label (không cần tách overlay riêng từng label
        # vì cùng 1 màu tô COLOR_HALL_FILL) — chỉ viền + chữ cái là vẽ riêng theo từng
        # cụm bên dưới.
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        for cells in labeled_cells.values():
            for (zx, zy) in cells:
                px, py = cell_xy(zx, zy)
                odraw.rectangle(
                    [px, py, px + cell - 1, py + cell - 1],
                    fill=COLOR_HALL_FILL,
                )
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        # ⚠️ img vừa bị THAY bằng object ẢNH MỚI (alpha_composite trả về ảnh mới, không
        # sửa tại chỗ) — `draw` cũ ở đầu hàm giờ trỏ vào ảnh CŨ đã bị vứt bỏ. Phải tạo
        # lại ImageDraw trên `img` hiện tại, nếu không mọi draw.* phía sau (Gate, nhãn
        # trục, vòng tầm đánh, chấm người chơi) sẽ vẽ vào ảnh không ai thấy được nữa.
        draw = ImageDraw.Draw(img)

        for label, cells in labeled_cells.items():
            # Viền đặc quanh BOUNDING BOX của TỪNG cụm label riêng (đơn giản, đủ dùng vì
            # zone khai theo dạng chữ nhật x_range/y_range — không cần dò contour cho
            # hình dạng lẻ; 2 label khác nhau trên cùng map luôn tách rời nhau theo data
            # hiện có, xem data/channel_maps.py::_function_zone()).
            min_x = min(c[0] for c in cells)
            max_x = max(c[0] for c in cells)
            min_y = min(c[1] for c in cells)
            max_y = max(c[1] for c in cells)
            top_left = cell_xy(min_x, max_y)       # trục y bị LẬT khi vẽ ảnh (Bắc ở trên) ->
            bottom_right = cell_xy(max_x, min_y)   # góc TRÊN-TRÁI ảnh ứng với y LỚN NHẤT.
            draw.rectangle(
                [top_left[0] + 1, top_left[1] + 1,
                 bottom_right[0] + cell - 2, bottom_right[1] + cell - 2],
                outline=COLOR_HALL, width=3,
            )

            # 1 chữ cái đại diện ở tâm khối — cùng quy ước với "G" của Gate bên dưới
            # (font DejaVu không có glyph emoji, xem docstring COLOR_GATE) — LẤY từ ký
            # tự chữ cái ĐẦU TIÊN (bỏ qua emoji/khoảng trắng ở đầu label) thay vì hard-code
            # "S" như bản cũ, để mỗi label hiện đúng chữ cái gợi nhớ riêng của nó (VD "Q"
            # cho "🗂️ Quầy Tiếp Tân", "B" cho "📜 Bảng Nhiệm Vụ").
            center_x = (top_left[0] + bottom_right[0] + cell) / 2
            center_y = (top_left[1] + bottom_right[1] + cell) / 2
            draw.text((center_x, center_y), _label_letter(label),
                       font=font_label, fill=COLOR_HALL, anchor="mm")

    # --- 🌿🥀 ĐỊA HÌNH BRIAR ROSE — vẽ TỪNG Ô: gai thường (tím hồng, bán trong suốt), gai rậm
    # (đỏ sẫm + "x"), tường dây leo (xanh rêu đặc + gạch chéo, không đi xuyên được).
    thorn_cells, dense_cells, wall_cells = set(), set(), set()
    for zone in chan_map.zones:
        if zone.depth != DEPTH_LAND:
            continue
        target = (wall_cells if (zone.blocks_movement or zone.vine_wall) else
                  dense_cells if zone.instant_death else
                  thorn_cells if (zone.poison or zone.thorn_look) else None)
        if target is None:
            continue
        for zx in range(zone.x_range[0], zone.x_range[1] + 1):
            for zy in range(zone.y_range[0], zone.y_range[1] + 1):
                if 0 <= zx < w and 0 <= zy < h:
                    target.add((zx, zy))
    if thorn_cells or dense_cells:
        hz_overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(hz_overlay)
        for (zx, zy) in thorn_cells - dense_cells:
            px, py = cell_xy(zx, zy)
            hdraw.rectangle([px, py, px + cell - 1, py + cell - 1], fill=(170, 60, 150, 105))
        for (zx, zy) in dense_cells:
            px, py = cell_xy(zx, zy)
            hdraw.rectangle([px, py, px + cell - 1, py + cell - 1], fill=(120, 10, 10, 200))
        img = Image.alpha_composite(img.convert("RGBA"), hz_overlay).convert("RGB")
        draw = ImageDraw.Draw(img)
        for (zx, zy) in dense_cells:
            px, py = cell_xy(zx, zy)
            draw.text((px + cell / 2, py + cell / 2), "x", font=font_label,
                       fill=(255, 200, 200), anchor="mm")
    for (zx, zy) in wall_cells:
        px, py = cell_xy(zx, zy)
        draw.rectangle([px, py, px + cell - 1, py + cell - 1],
                       fill=(16, 64, 26), outline=(8, 34, 14))
        draw.line([px + 3, py + cell - 4, px + cell - 4, py + 3], fill=(60, 130, 60), width=2)
        draw.line([px + 3, py + 3, px + cell - 4, py + cell - 4], fill=(40, 100, 44), width=1)

    # --- 🚨 Vùng nguy hiểm (Vorpal Blade — Alice, MỚI) — vẽ TƯƠNG TỰ khối label ở
    # trên (overlay RGBA riêng rồi composite, vì draw.rectangle() thường không có
    # alpha sẽ xoá mất nền depth thật bên dưới) nhưng alpha CAO HƠN + màu ĐỎ riêng
    # (COLOR_DANGER), để không lẫn với overlay tím của zone chức năng/roleplay. Vẽ
    # SAU zone label nhưng TRƯỚC Gate/quái/người chơi — xem docstring tham số
    # `danger_zones` ở trên.
    danger_zones = danger_zones or []
    danger_cells = {
        (dz["x"], dz["y"]) for dz in danger_zones
        if 0 <= dz["x"] < w and 0 <= dz["y"] < h
    }
    if danger_cells:
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        for (zx, zy) in danger_cells:
            px, py = cell_xy(zx, zy)
            odraw.rectangle([px, py, px + cell - 1, py + cell - 1], fill=COLOR_DANGER_FILL)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        # ⚠️ Y HỆT ghi chú ở khối label phía trên — img vừa bị THAY bằng object MỚI,
        # phải tạo lại ImageDraw trên `img` hiện tại trước khi vẽ tiếp.
        draw = ImageDraw.Draw(img)
        for (zx, zy) in danger_cells:
            px, py = cell_xy(zx, zy)
            draw.rectangle(
                [px + 1, py + 1, px + cell - 2, py + cell - 2],
                outline=COLOR_DANGER, width=3,
            )
            draw.text((px + cell / 2, py + cell / 2), "!",
                       font=font_label, fill=(255, 255, 255), anchor="mm")

    # --- Cổng (Gate) — viền tím dày + chữ "G" giữa ô, vẽ ĐÈ LÊN nền TRƯỚC khi vẽ chấm
    # người chơi (để chấm người chơi, nếu đứng đúng ô Cổng, vẫn nổi lên trên rõ ràng
    # thay vì bị chữ G che mất) — chỉ vẽ những ô Cổng NẰM TRONG biên ảnh (đề phòng data
    # lỗi khai x_range/y_range vượt width/height thật của map). "G" đủ để phân biệt với
    # terrain thường ngay trên ảnh — chú thích đầy đủ ("Cổng — bước vào tự chuyển bản
    # đồ") do cogs/personal_skills.py tự thêm vào footer embed, KHÔNG lặp lại text dài ở
    # đây (ảnh chỉ có chỗ cho 1 ký tự ngắn/ô).
    for gate in getattr(chan_map, "gates", []):
        for gx in range(gate.x_range[0], gate.x_range[1] + 1):
            for gy in range(gate.y_range[0], gate.y_range[1] + 1):
                if not (0 <= gx < w and 0 <= gy < h):
                    continue
                px, py = cell_xy(gx, gy)
                draw.rectangle(
                    [px + 2, py + 2, px + cell - 3, py + cell - 3],
                    outline=COLOR_GATE, width=3,
                )
                draw.text((px + cell / 2, py + cell / 2), "G",
                           font=font_label, fill=COLOR_GATE, anchor="mm")

    # --- Nhãn trục --- (KHÔNG dùng emoji ở đây — font DejaVu không có glyph emoji,
    # hiện ô vuông rỗng "tofu" thay vì icon, đã test thấy lỗi này thật khi dùng 🧭).
    # 2 dòng ĐỐI XỨNG trên/dưới — Bắc/Đông chỉ chiều TĂNG của trục (y lên, x sang phải),
    # Nam/Tây chỉ chiều GIẢM (y xuống, x sang trái) — full 4 hướng, tránh hiểu lầm "bản
    # đồ không có Tây/Nam" (thực ra biên x=0/y=0 CHÍNH LÀ Tây/Nam, chỉ là bản gốc không
    # ghi rõ, xem góp ý người dùng đã sửa ở bản này).
    draw.text((MARGIN_LEFT + (w * cell) / 2, 4), "Bắc ↑  ·  Đông →",
               font=font_title, fill=COLOR_TEXT, anchor="ma")
    draw.text((MARGIN_LEFT + (w * cell) / 2, img_h - 4), "↓ Nam  ·  ← Tây",
               font=font_title, fill=COLOR_TEXT, anchor="md")
    for x in range(w):
        px, _ = cell_xy(x, 0)
        draw.text((px + cell / 2, img_h - MARGIN_BOTTOM + 6), str(x),
                   font=font_small, fill=COLOR_TEXT_DIM, anchor="ma")
    for y in range(h):
        _, py = cell_xy(0, y)
        draw.text((MARGIN_LEFT - 6, py + cell / 2), str(y),
                   font=font_small, fill=COLOR_TEXT_DIM, anchor="rm")

    # --- Vòng tầm đánh (tuỳ chọn) ---
    if attack_range is not None and len(players) >= 2:
        ax, ay = players[0]["x"], players[0]["y"]
        cx, cy = cell_xy(ax, ay)
        cx += cell / 2
        cy += cell / 2
        r = attack_range * cell
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=COLOR_RANGE_RING, width=2)

    # --- Chấm quái (Babel Tower, tuỳ chọn) — vẽ TRƯỚC chấm người chơi, để nếu 1 người
    # chơi lỡ đứng chung ô với quái (VD vừa bước vào tầm Kề Sát), chấm tròn của họ vẫn
    # nổi lên trên, không bị viên kim cương che mất hoàn toàn.
    for m in mobs:
        px, py = cell_xy(m["x"], m["y"])
        cx, cy = px + cell / 2, py + cell / 2
        color = COLOR_MOB_BOSS if m.get("is_boss") else COLOR_MOB
        half = cell * 0.30
        draw.polygon(
            [(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)],
            fill=color, outline=(15, 15, 15),
        )
        draw.text((cx, cy), (m.get("label") or "?")[:1].upper(),
                   font=font_label, fill=(20, 20, 20), anchor="mm")

    # --- Chấm người chơi ---
    for i, p in enumerate(players):
        px, py = cell_xy(p["x"], p["y"])
        cx, cy = px + cell / 2, py + cell / 2
        color = PLAYER_COLORS[p.get("color_index", i) % len(PLAYER_COLORS)]
        radius = cell * 0.32
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                     fill=color, outline=(15, 15, 15), width=2)
        draw.text((cx, cy), (p.get("label") or "?")[:1].upper(),
                   font=font_label, fill=(20, 20, 20), anchor="mm")

    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf