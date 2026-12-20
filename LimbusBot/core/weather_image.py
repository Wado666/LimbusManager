"""Tạo ẢNH BẢN TIN DỰ BÁO THỜI TIẾT bằng Pillow (không cần file ảnh nào có sẵn).

    png_bytes = render_forecast(plan)      # plan = gs["plan"] của core/weather.py

Ảnh chỉ vẽ phần DỰ BÁO (seg["forecast"], seg["f_temp"], seg["rain_pct"]), không lộ thời tiết thật.
Hàm này CPU-bound nhẹ (~vài chục ms) nhưng cogs/weather.py vẫn gọi qua asyncio.to_thread.

Font: cần font có tiếng Việt. Thứ tự tìm: assets/fonts/weather.ttf (+ weather_bold.ttf) do bạn
tự bỏ vào -> Segoe UI / Arial / Tahoma (Windows) -> DejaVu / Noto / Liberation (Linux).
"""
from __future__ import annotations

import io
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core.weather import VN_TZ, WEEKDAYS, fuzzy_range, ts_to_vn
from data import weather as wd

_FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_REG = ["weather.ttf", "segoeui.ttf", "arial.ttf", "tahoma.ttf", "DejaVuSans.ttf",
        "NotoSans-Regular.ttf", "LiberationSans-Regular.ttf"]
_BOLD = ["weather_bold.ttf", "segoeuib.ttf", "arialbd.ttf", "tahomabd.ttf", "DejaVuSans-Bold.ttf",
         "NotoSans-Bold.ttf", "LiberationSans-Bold.ttf"]

S = 2                     # supersampling
W, H = 1000, 545          # kích thước logic (ảnh xuất ra đúng cỡ này)


def px(v: float) -> int:
    return int(round(v * S))


@lru_cache(maxsize=64)
def _font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    for name in (_BOLD if bold else _REG):
        for path in (_FONT_DIR / name, name):
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def _fit(text: str, size: int, bold: bool, max_w: int) -> ImageFont.FreeTypeFont:
    while size > px(12):
        f = _font(size, bold)
        if f.getlength(text) <= max_w:
            return f
        size -= 2
    return _font(px(12), bold)


def _text(d, xy, text, font, fill=(255, 255, 255, 255), anchor="ma", shadow=True):
    if shadow:
        d.text((xy[0] + px(1.5), xy[1] + px(1.5)), text, font=font, fill=(0, 0, 0, 110), anchor=anchor)
    d.text(xy, text, font=font, fill=fill, anchor=anchor)


# ===============================================================
# Icon (vẽ trên layer riêng 4r x 4r, tâm = (2r, 2r))
# ===============================================================
SUN = (255, 204, 51)
CLOUD_L = (240, 244, 250)
CLOUD_M = (196, 204, 218)
CLOUD_D = (120, 130, 150)
CLOUD_DD = (78, 86, 104)
RAIN_C = (130, 195, 255)
BOLT_C = (255, 224, 70)
WHITE = (255, 255, 255)


def _sun(L, cx, cy, r, color=SUN, rays=12, ray_color=None):
    d = ImageDraw.Draw(L)
    rc = ray_color or color
    for i in range(rays):
        a = 2 * math.pi * i / rays
        d.line((cx + math.cos(a) * r * 1.3, cy + math.sin(a) * r * 1.3,
                cx + math.cos(a) * r * 1.7, cy + math.sin(a) * r * 1.7),
               fill=rc, width=max(2, int(r * 0.16)))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)


def _moon(L, cx, cy, r):
    sub = Image.new("RGBA", L.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sub)
    sd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(245, 240, 200, 255))
    sd.ellipse((cx - r * 0.35, cy - r * 1.15, cx + r * 1.55, cy + r * 0.75), fill=(0, 0, 0, 0))
    L.alpha_composite(sub)


def _stars(L, pts, r):
    d = ImageDraw.Draw(L)
    c = L.size[0] / 2
    for fx, fy, fs in pts:
        x, y, sz = c + fx * r, c + fy * r, r * fs
        w = max(1, int(sz * 0.35))
        d.line((x - sz, y, x + sz, y), fill=(255, 255, 220), width=w)
        d.line((x, y - sz, x, y + sz), fill=(255, 255, 220), width=w)


def _cloud(L, cx, cy, r, color=CLOUD_L):
    d = ImageDraw.Draw(L)
    for ox, oy, rr in ((-0.65, 0.1, 0.62), (0.0, -0.25, 0.9), (0.72, 0.08, 0.6)):
        d.ellipse((cx + (ox - rr) * r, cy + (oy - rr) * r, cx + (ox + rr) * r, cy + (oy + rr) * r), fill=color)
    d.rounded_rectangle((cx - 1.25 * r, cy + 0.0 * r, cx + 1.32 * r, cy + 0.72 * r), radius=0.36 * r, fill=color)


def _rain(L, cx, y0, r, n=5, length=0.5, slant=0.3, color=RAIN_C):
    d = ImageDraw.Draw(L)
    span = r * 2.0
    for i in range(n):
        x = cx - span / 2 + span * i / max(1, n - 1)
        y = y0 + (i % 2) * r * 0.2
        d.line((x, y, x - r * length * slant, y + r * length), fill=color, width=max(2, int(r * 0.09)))


def _bolt(L, cx, cy, r):
    pts = [(0.1, -0.55), (-0.3, 0.1), (0.0, 0.1), (-0.15, 0.62), (0.32, -0.08), (0.03, -0.08)]
    ImageDraw.Draw(L).polygon([(cx + x * r, cy + y * r) for x, y in pts], fill=BOLT_C)


def _flake(d, x, y, s, color=WHITE):
    for i in range(3):
        a = math.pi * i / 3
        dx, dy = math.cos(a) * s, math.sin(a) * s
        d.line((x - dx, y - dy, x + dx, y + dy), fill=color, width=max(1, int(s * 0.3)))


def _flakes(L, cx, cy, r, n=5):
    d = ImageDraw.Draw(L)
    spots = [(-0.75, 0.6), (-0.3, 1.05), (0.15, 0.55), (0.65, 1.0), (0.0, 0.1), (-0.95, 1.1), (0.95, 0.55)]
    for fx, fy in spots[:n]:
        _flake(d, cx + fx * r, cy + fy * r + r * 0.25, r * 0.17)


def _wind(L, cx, cy, r):
    d = ImageDraw.Draw(L)
    col = (255, 255, 255, 235)
    for dy, ln in ((-0.35, 1.5), (0.0, 1.9), (0.35, 1.3)):
        x1, x2, y = cx - ln * r / 2, cx + ln * r / 2, cy + dy * r
        c = r * 0.2
        d.line((x1, y, x2, y), fill=col, width=max(2, int(r * 0.08)))
        d.arc((x2 - c, y - 2 * c, x2 + c, y), -90, 90, fill=col, width=max(2, int(r * 0.08)))


def _rainbow(L, cx, cy, r):
    d = ImageDraw.Draw(L)
    colors = [(231, 76, 60), (243, 156, 18), (241, 196, 15), (46, 204, 113), (52, 152, 219), (155, 89, 182)]
    bw = r * 0.17
    base = cy + r * 0.5
    for i, c in enumerate(colors):
        rr = r * 1.5 - i * bw
        d.arc((cx - rr, base - rr, cx + rr, base + rr), 180, 360, fill=c, width=int(bw) + 1)


def _ripples(L, cx, cy, r):
    d = ImageDraw.Draw(L)
    for rw, rh in ((0.9, 0.24), (0.5, 0.14)):
        d.ellipse((cx - rw * r, cy - rh * r, cx + rw * r, cy + rh * r), outline=RAIN_C,
                  width=max(2, int(r * 0.06)))


def _heat(L, cx, cy, r):
    d = ImageDraw.Draw(L)
    for k, dy in enumerate((1.28, 1.46)):
        pts = [(cx - 0.85 * r + t * 1.7 * r / 24, cy + dy * r + math.sin(t / 24 * 4 * math.pi) * r * 0.06)
               for t in range(25)]
        d.line(pts, fill=(255, 170, 80), width=max(2, int(r * 0.07)))


# --- icon theo từng kiểu (L, cx, cy, r, night) ---
def _i_clear(L, cx, cy, r, night):
    if night:
        _moon(L, cx, cy, r * 0.85)
        _stars(L, [(-0.95, -0.9, 0.1), (0.9, -0.6, 0.13), (0.85, 0.7, 0.09), (-0.8, 0.85, 0.08)], r)
    else:
        _sun(L, cx, cy, r * 0.72)


def _i_nang_nhe(L, cx, cy, r, night):
    _sun(L, cx - 0.15 * r, cy - 0.15 * r, r * 0.6)
    _cloud(L, cx + 0.4 * r, cy + 0.4 * r, r * 0.55, CLOUD_L)


def _i_nang_gat(L, cx, cy, r, night):
    _sun(L, cx, cy - 0.22 * r, r * 0.66, color=(255, 160, 40), rays=16, ray_color=(255, 120, 30))
    _heat(L, cx, cy, r)


def _i_nhieu_may(L, cx, cy, r, night):
    if night:
        _moon(L, cx - 0.45 * r, cy - 0.45 * r, r * 0.5)
    else:
        _sun(L, cx - 0.45 * r, cy - 0.45 * r, r * 0.45)
    _cloud(L, cx + 0.1 * r, cy + 0.2 * r, r * 0.85, CLOUD_L)


def _i_am_u(L, cx, cy, r, night):
    _cloud(L, cx - 0.35 * r, cy - 0.2 * r, r * 0.7, CLOUD_D)
    _cloud(L, cx + 0.15 * r, cy + 0.2 * r, r * 0.85, CLOUD_M)


def _i_mua_phun(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.4 * r, r * 0.85, CLOUD_M)
    _rain(L, cx, cy + 0.55 * r, r, n=6, length=0.28, slant=0.2)


def _i_mua(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.4 * r, r * 0.85, CLOUD_M)
    _rain(L, cx, cy + 0.5 * r, r, n=5, length=0.5)


def _i_mua_dong(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.4 * r, r * 0.85, CLOUD_D)
    _rain(L, cx, cy + 0.5 * r, r, n=6, length=0.6, slant=0.4)


def _i_sam_set(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.5 * r, r * 0.85, CLOUD_D)
    _bolt(L, cx, cy + 0.55 * r, r * 0.8)


def _i_bao(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.5 * r, r * 0.85, CLOUD_DD)
    _rain(L, cx, cy + 0.4 * r, r, n=5, length=0.55, slant=0.7)
    _wind(L, cx, cy + 1.45 * r, r)


def _i_nang_mua(L, cx, cy, r, night):
    _sun(L, cx - 0.55 * r, cy - 0.55 * r, r * 0.42)
    _cloud(L, cx + 0.05 * r, cy - 0.15 * r, r * 0.8, CLOUD_L)
    _rain(L, cx, cy + 0.55 * r, r * 0.8, n=4, length=0.45)


def _i_sau_mua(L, cx, cy, r, night):
    _sun(L, cx + 0.5 * r, cy - 0.6 * r, r * 0.38)
    _cloud(L, cx - 0.2 * r, cy - 0.25 * r, r * 0.8, CLOUD_L)
    _rain(L, cx - 0.2 * r, cy + 0.5 * r, r * 0.5, n=2, length=0.3)
    _ripples(L, cx, cy + 1.2 * r, r)


def _i_cau_vong(L, cx, cy, r, night):
    _rainbow(L, cx, cy, r)
    _cloud(L, cx - 1.1 * r, cy + 0.55 * r, r * 0.4, CLOUD_L)
    _cloud(L, cx + 1.1 * r, cy + 0.55 * r, r * 0.4, CLOUD_L)


def _i_tuyet(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.45 * r, r * 0.85, (215, 225, 238))
    _flakes(L, cx, cy, r, n=5)


def _i_bao_tuyet(L, cx, cy, r, night):
    _cloud(L, cx, cy - 0.5 * r, r * 0.85, CLOUD_D)
    _flakes(L, cx, cy, r, n=7)
    _wind(L, cx, cy + 1.65 * r, r)


_ICONS = {
    "troi_quang": _i_clear, "nang_nhe": _i_nang_nhe, "nang_gat": _i_nang_gat,
    "nhieu_may": _i_nhieu_may, "am_u": _i_am_u, "mua_phun": _i_mua_phun, "mua": _i_mua,
    "mua_dong": _i_mua_dong, "sam_set": _i_sam_set, "bao": _i_bao, "nang_mua": _i_nang_mua,
    "sau_mua": _i_sau_mua, "cau_vong": _i_cau_vong, "tuyet": _i_tuyet, "bao_tuyet": _i_bao_tuyet,
}


def draw_icon(canvas: Image.Image, key: str, cx: float, cy: float, r: float, night: bool) -> None:
    size = int(r * 4)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    c = size // 2
    _ICONS.get(key, _i_nhieu_may)(layer, c, c, r, night)
    canvas.alpha_composite(layer, (int(cx - c), int(cy - c)))


# ===============================================================
# Ảnh bản tin
# ===============================================================
_GRADIENTS = {  # slot_hour -> (màu trên, màu dưới)
    6: ((255, 176, 112), (92, 160, 218)),
    12: ((70, 160, 238), (176, 222, 250)),
    19: ((26, 30, 74), (88, 62, 124)),
}


def _gradient(w: int, h: int, top, bottom) -> Image.Image:
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line((0, y, w, y), fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    return img


def render_forecast(plan: dict) -> bytes:
    segs = plan["segments"]
    slot_hour = plan.get("slot_hour", 6)
    top, bottom = _GRADIENTS.get(slot_hour, _GRADIENTS[6])

    canvas = _gradient(px(W), px(H), top, bottom)
    # Vẽ card + chữ lên layer trong suốt riêng rồi alpha_composite: ImageDraw trên ảnh RGBA
    # KHÔNG tự blend alpha, vẽ thẳng lên canvas sẽ ra màu đặc.
    cards = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    texts = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(cards)
    d = ImageDraw.Draw(texts)

    # --- header ---
    start = ts_to_vn(plan["start"])
    _text(d, (px(40), px(24)), "DỰ BÁO THỜI TIẾT", _font(px(40), True), anchor="la")
    sub = f"{wd.SLOT_NAMES.get(slot_hour, '')}  •  {WEEKDAYS[start.weekday()]}, {start:%d/%m/%Y}"
    _text(d, (px(40), px(76)), sub, _font(px(22), False), fill=(255, 255, 255, 235), anchor="la")
    _text(d, (px(W - 40), px(26)), f"BẢN TIN {slot_hour:02d}:00", _font(px(28), True), anchor="ra")
    _text(d, (px(W - 40), px(64)), "Giờ Việt Nam (UTC+7)", _font(px(18), False),
          fill=(255, 255, 255, 220), anchor="ra")
    dc.line((px(40), px(118), px(W - 40), px(118)), fill=(255, 255, 255, 110), width=px(2))

    # --- thẻ từng đoạn ---
    n = max(1, len(segs))
    margin, gap = 36, 18
    card_w = (W - 2 * margin - gap * (n - 1)) / n
    y0, y1 = 138, 482
    icons = []
    for i, seg in enumerate(segs):
        x0 = margin + i * (card_w + gap)
        cxm = px(x0 + card_w / 2)
        key = seg["forecast"]
        info = wd.WEATHER[key]
        night = bool(seg.get("night"))

        dc.rounded_rectangle((px(x0), px(y0), px(x0 + card_w), px(y1)), radius=px(22), fill=(0, 0, 0, 92),
                             outline=(255, 255, 255, 70), width=px(1.5))

        rng_txt = fuzzy_range(seg, compact=True)
        _text(d, (cxm, px(y0 + 16)), rng_txt, _fit(rng_txt, px(24), True, px(card_w - 24)))

        icons.append((key, cxm, px(y0 + 112), px(min(50, (card_w - 40) / 2.6)), night))

        name = info["name"]
        _text(d, (cxm, px(y0 + 200)), name, _fit(name, px(28), True, px(card_w - 24)))

        lo, hi = seg["f_temp"]
        temp = f"{lo}° – {hi}°C"
        _text(d, (cxm, px(y0 + 244)), temp, _fit(temp, px(26), False, px(card_w - 24)),
              fill=(255, 236, 170, 255))

        label = f"Khả năng {info.get('precip', 'mưa')}: {seg['rain_pct']}%"
        _text(d, (cxm, px(y0 + 286)), label, _fit(label, px(19), False, px(card_w - 24)),
              fill=(255, 255, 255, 235))
        bx0, bx1, by = px(x0 + 22), px(x0 + card_w - 22), px(y0 + 316)
        dc.rounded_rectangle((bx0, by, bx1, by + px(10)), radius=px(5), fill=(255, 255, 255, 60))
        fill_w = int((bx1 - bx0) * seg["rain_pct"] / 100)
        if fill_w > px(10):
            dc.rounded_rectangle((bx0, by, bx0 + fill_w, by + px(10)), radius=px(5), fill=(120, 195, 255, 255))

    # --- footer ---
    _text(d, (px(W / 2), px(500)), "Đài Khí Tượng Khách Sạn  •  Dự báo có thể sai lệch so với thực tế",
          _font(px(18), False), fill=(255, 255, 255, 215))

    canvas.alpha_composite(cards)
    for key, cx, cy, r, night in icons:
        draw_icon(canvas, key, cx, cy, r, night)
    canvas.alpha_composite(texts)

    out = canvas.resize((W, H), Image.LANCZOS).convert("RGB")
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=True)
    return buf.getvalue()