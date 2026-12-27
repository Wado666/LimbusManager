"""core/team_image.py — vẽ màn chọn đội kiểu Limbus: 12 Sinner xếp 2 hàng x 6 thẻ, ID ngoài Sinner + ô "+" ở hàng dưới."""
import asyncio
import io
import logging
import os
import time

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from core import card_art, multi_id
from data.identities import IDENTITY_DB
from data.sinners import ALL_SINNERS, sinner_display_name

LOG = logging.getLogger("limbus.team_image")
_FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "weather.ttf")
CARD_W, CARD_H, GAP, COLS = 200, 290, 12, 6
GOLD, GREY, WHITE = (255, 200, 40), (90, 72, 56), (245, 240, 230)
_cache: dict = {}    # url -> ảnh
_failed: dict = {}   # url -> lúc tải hỏng (1 phút sau mới thử lại)
MAX_BYTES = 40 * 1024 * 1024
PORTRAIT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "portraits")


def _font(size: int):
    try:
        return ImageFont.truetype(_FONT, size)
    except OSError:
        return ImageFont.load_default(size)


def _visible_frame(image):
    """GIF idle hay mở đầu bằng khung trống/đen -> lấy khung đầu tiên thật sự có hình."""
    frame = None
    for index in range(min(getattr(image, "n_frames", 1), 40)):
        image.seek(index)
        frame = image.convert("RGBA")
        box = frame.getchannel("A").getbbox()
        if box and max(hi for _, hi in frame.crop(box).convert("RGB").getextrema()) > 40:
            break
    return frame


async def _download(session, url: str, source: str):
    if url in _cache:
        return _cache[url]
    if time.time() - _failed.get(url, 0) < 60:
        return None
    try:
        async with session.get(source) as resp:
            resp.raise_for_status()
            data = bytearray()
            async for chunk in resp.content.iter_chunked(65536):   # đọc HẾT file, không chỉ gói đầu
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise ValueError("ảnh quá lớn")
        image = _visible_frame(Image.open(io.BytesIO(bytes(data))))
        image.thumbnail((400, 500))
        _cache[url] = image
        return image
    except Exception as exc:
        LOG.warning("Không tải được ảnh ID %s: %s", url, exc)
        _failed[url] = time.time()
        return None


async def _refresh_discord(bot, urls: list) -> dict:
    """Link đính kèm Discord hết hạn sau ~1 ngày -> nhờ API cấp link mới. Trả {link gốc: link tải được}."""
    hosts = ("https://cdn.discordapp.com/attachments/", "https://media.discordapp.net/attachments/")
    wanted = {u.replace(hosts[1], hosts[0]): u for u in urls if u and u.startswith(hosts) and u not in _cache}
    if bot is None or not wanted:
        return {}
    try:
        from discord.http import Route
        data = await bot.http.request(Route("POST", "/attachments/refresh-urls"),
                                      json={"attachment_urls": list(wanted)})
        return {wanted[x["original"]]: x["refreshed"] for x in data["refreshed_urls"] if x["original"] in wanted}
    except Exception:
        LOG.warning("Không làm mới được link ảnh Discord", exc_info=True)
        return {}


async def load_portraits(keys, bot=None, chosen: dict | None = None) -> dict:
    """{id_key: ảnh hoặc None}. Link hỏng/hết hạn thì thẻ vẫn vẽ, chỉ không có hình."""
    import aiohttp
    local, chosen = {}, {} if chosen is None else chosen
    for key in keys:   # ưu tiên ảnh thẻ (!anhthe), rồi assets/portraits/<tên id>.png, cuối cùng ảnh idle
        art = card_art.load(key, chosen)
        if art is not None:
            local[key] = art
            continue
        path = os.path.join(PORTRAIT_DIR, f"{key}.png")
        if os.path.isfile(path):
            try:
                local[key] = Image.open(path).convert("RGBA")
            except OSError:
                LOG.warning("Ảnh %s hỏng", path)
    urls = {k: IDENTITY_DB[k].image_url for k in keys if k not in local}
    fresh = await _refresh_discord(bot, list(urls.values()))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30),
                                     headers={"User-Agent": "Mozilla/5.0 LimbusBot"}) as session:
        images = await asyncio.gather(*[_download(session, u, fresh.get(u, u)) if u else asyncio.sleep(0) for u in urls.values()])
    return {**local, **dict(zip(urls, images))}


def _wrap(draw, text: str, font, width: int) -> list:
    lines = [""]
    for word in text.split():
        trial = f"{lines[-1]} {word}".strip()
        if draw.textlength(trial, font=font) <= width or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines[:4]


def _card(canvas, x, y, *, title, key=None, order=None, portrait=None, note="", browsing=False, plus=False):
    draw = ImageDraw.Draw(canvas)
    box = (x, y, x + CARD_W, y + CARD_H)
    draw.rounded_rectangle(box, 12, fill=(52, 30, 24) if key else (30, 24, 22))
    if portrait is not None and portrait.info.get("card"):   # ảnh thẻ: phủ kín cả ô
        art = ImageOps.fit(portrait, (CARD_W, CARD_H), centering=(0.5, 0.3))
        mask = Image.new("L", art.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), 12, fill=255)
        canvas.paste(art, (x, y), ImageChops.multiply(mask, art.getchannel("A")))
    elif portrait is not None:
        art = ImageOps.contain(portrait, (CARD_W - 12, CARD_H - 70))
        canvas.paste(art, (x + (CARD_W - art.width) // 2, y + CARD_H - 62 - art.height), art)
    if key:
        lines = _wrap(draw, IDENTITY_DB[key].name, _font(17), CARD_W - 18)
        top = y + CARD_H - 10 - 21 * len(lines)
        draw.rectangle((x + 5, top - 4, x + CARD_W - 5, y + CARD_H - 6), fill=(12, 10, 10))
        for i, line in enumerate(lines):
            draw.text((x + CARD_W - 10, top + 21 * i), line, font=_font(17), fill=GOLD, anchor="ra")
        if portrait is None:
            draw.text((x + CARD_W // 2, y + CARD_H // 2 - 45), "Không tải được ảnh", font=_font(16), fill=WHITE, anchor="mm")
        draw.rectangle((x + 6, y + CARD_H // 2 - 17, x + CARD_W - 6, y + CARD_H // 2 + 17), fill=GOLD)
        draw.text((x + CARD_W // 2, y + CARD_H // 2), f"SELECTED #{order}", font=_font(20), fill=(20, 10, 0), anchor="mm")
    elif plus:
        draw.text((x + CARD_W // 2, y + CARD_H // 2 - 14), "+", font=_font(110), fill=GOLD, anchor="mm")
        draw.text((x + CARD_W // 2, y + CARD_H - 40), note, font=_font(17), fill=WHITE, anchor="mm")
    else:
        draw.text((x + CARD_W // 2, y + CARD_H // 2), note, font=_font(18), fill=(150, 135, 120), anchor="mm")
    draw.text((x + 10, y + 8), title, font=_font(19), fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    draw.rounded_rectangle(box, 12, outline=GOLD if key else GREY, width=5 if key else 3)
    if browsing:
        draw.rounded_rectangle((x - 4, y - 4, x + CARD_W + 4, y + CARD_H + 4), 15, outline=WHITE, width=3)


def render(picks: list, owned: list, portraits: dict, browsing: str | None = None) -> bytes:
    """`browsing` = sinner đang mở ở menu (None = nhóm ngoài Sinner)."""
    extras = [k for k in picks if multi_id.sinner_of(k) is None]
    outside = [k for k in owned if multi_id.sinner_of(k) is None]
    cells = [dict(title="Ngoài Sinner", key=k) for k in extras]
    if len(extras) < len(outside) and len(picks) < multi_id.MAX_UNITS:
        cells.append(dict(title="Ngoài Sinner", plus=True, note="Thêm ID", browsing=browsing is None))
    total = len(ALL_SINNERS) + len(cells)
    rows = (total + COLS - 1) // COLS
    canvas = Image.new("RGB", (GAP + COLS * (CARD_W + GAP), 56 + rows * (CARD_H + GAP)), (20, 14, 12))
    ImageDraw.Draw(canvas).text((GAP + 4, 28), f"TEAM  ·  {len(picks)}/{multi_id.MAX_UNITS} ID",
                                font=_font(28), fill=WHITE, anchor="lm")
    all_cells = []
    for sinner in ALL_SINNERS:
        key = next((k for k in picks if multi_id.sinner_of(k) == sinner), None)
        count = sum(1 for k in owned if multi_id.sinner_of(k) == sinner)
        all_cells.append(dict(title=sinner_display_name(sinner), key=key, browsing=sinner == browsing,
                              note=f"{count} ID" if count else "Chưa có ID"))
    for i, cell in enumerate(all_cells + cells):
        key = cell.get("key")
        if key:
            cell.update(order=picks.index(key) + 1, portrait=portraits.get(key))
        _card(canvas, GAP + (i % COLS) * (CARD_W + GAP), 56 + (i // COLS) * (CARD_H + GAP), **cell)
    out = io.BytesIO()
    canvas.save(out, "PNG")
    return out.getvalue()
