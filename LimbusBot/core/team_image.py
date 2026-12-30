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
_FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "weather_bold.ttf")
CARD_W, CARD_H, GAP, COLS = 200, 320, 10, 6
HEAD = 64   # chiều cao dòng "TEAM · n/12"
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


# tên quá dài -> tên gọn in trên thẻ (menu và lúc đánh vẫn dùng tên đầy đủ)
CARD_NAMES = {
    "Lobotomy E.G.O::In the Name of Love and Hate Don Quixote": "In the Name of Love and Hate",
    "Lobotomy E.G.O::The Sword Sharpened with Tears Rodion": "The Sword Sharpened with Tears",
    "The Index Proxy - Effloresced E.G.O::Procuration Don Quixote": "The Index Proxy",
    "Ryōshū (Blade of the House of Spiders)": "Blade of the House of Spiders",
    "The House of Spiders: The Thumb Nursefather Rodion": "The Thumb Nursefather",
    "The Index Nursefather - Rien": "The Index Nursefather",
}


def _wrap(draw, text: str, font, width: int) -> list:
    """Xuống dòng theo từ; "::" trong tên ID (E.G.O::...) luôn xuống dòng."""
    lines = []
    for part in text.replace("::", "::\n").split("\n"):
        line = ""
        for word in part.split():
            trial = f"{line} {word}".strip()
            if line and draw.textlength(trial, font=font) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


def _fit_name(draw, text: str, width: int):
    """Cỡ chữ to nhất mà tên vẫn gọn trong 4 dòng; tên quá dài thì nhỏ dần."""
    for size in range(28, 15, -1):
        font = _font(size)
        lines = _wrap(draw, text, font, width)
        if len(lines) <= 4 and size * len(lines) <= 120 and all(draw.textlength(l, font=font) <= width for l in lines):
            break
    return font, size, lines[:5]


def _shade(canvas, x, y, height: int):
    """Phủ tối dần ở đáy thẻ để chữ nổi trên ảnh."""
    alpha = Image.new("L", (1, height))
    alpha.putdata([int(225 * min(1, i / (height * 0.6))) for i in range(height)])
    alpha = alpha.resize((CARD_W, height))
    mask = Image.new("L", (CARD_W, CARD_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, CARD_W - 1, CARD_H - 1), 12, fill=255)
    alpha = ImageChops.multiply(alpha, mask.crop((0, CARD_H - height, CARD_W, CARD_H)))
    canvas.paste((8, 4, 2), (x, y + CARD_H - height, x + CARD_W, y + CARD_H), alpha)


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
        font, size, lines = _fit_name(draw, CARD_NAMES.get(IDENTITY_DB[key].name, IDENTITY_DB[key].name), CARD_W - 20)
        step = size + 2
        top = y + CARD_H - 10 - step * len(lines)
        _shade(canvas, x, y, min(CARD_H, y + CARD_H - top + 45))
        for i, line in enumerate(lines):
            draw.text((x + CARD_W - 10, top + step * i), line, font=font, fill=GOLD, anchor="ra",
                      stroke_width=3, stroke_fill=(0, 0, 0))
        if portrait is None:
            draw.text((x + CARD_W // 2, y + 80), "Không tải được ảnh", font=_font(17), fill=WHITE, anchor="mm")
        mid = y + CARD_H // 2 - 20
        draw.rectangle((x + 5, mid - 20, x + CARD_W - 5, mid + 20), fill=GOLD)
        draw.text((x + CARD_W // 2, mid), f"SELECTED #{order}", font=_font(25), fill=(20, 10, 0), anchor="mm")
    elif plus:
        draw.text((x + CARD_W // 2, y + CARD_H // 2 - 14), "+", font=_font(110), fill=GOLD, anchor="mm")
        draw.text((x + CARD_W // 2, y + CARD_H - 45), note, font=_font(27), fill=WHITE, anchor="mm")
    else:
        draw.text((x + CARD_W // 2, y + CARD_H // 2), note, font=_font(26), fill=(185, 170, 150), anchor="mm")
    draw.text((x + 10, y + 8), title, font=_font(26 if draw.textlength(title, font=_font(26)) <= CARD_W - 20 else 22), fill=WHITE, stroke_width=3, stroke_fill=(0, 0, 0))
    draw.rounded_rectangle(box, 12, outline=GOLD if key else GREY, width=5 if key else 3)
    if browsing:
        draw.rounded_rectangle((x - 4, y - 4, x + CARD_W + 4, y + CARD_H + 4), 15, outline=WHITE, width=3)


def render_media(picks: list, owned: list, portraits: dict, browsing: str | None = None,
                 chosen: dict | None = None) -> tuple[bytes, str]:
    """Trả (bytes, filename): 'team.gif' nếu trong đội có thẻ GIF động, ngược lại 'team.png'."""
    chosen = {} if chosen is None else chosen
    anim_map: dict[str, tuple[list, list[int]]] = {}
    max_len = 1
    durations: list[int] = [100]
    for k in picks:
        st = chosen.get(k)
        if not st or not card_art.is_gif(k, st):
            st = next((s for s in card_art.stages(k) if card_art.is_gif(k, s)), None)
        if st:
            data = card_art.load_frames(k, st, max_frames=36)
            if data and len(data[0]) > 1:
                anim_map[k] = data
                if len(data[0]) > max_len:
                    max_len = len(data[0])
                    durations = data[1]

    if not anim_map:
        return render(picks, owned, portraits, browsing), "team.png"

    extras = [k for k in picks if multi_id.sinner_of(k) is None]
    outside = [k for k in owned if multi_id.sinner_of(k) is None]
    cells = [dict(title="Ngoài Sinner", key=k) for k in extras]
    if len(extras) < len(outside) and len(picks) < multi_id.MAX_UNITS:
        cells.append(dict(title="Ngoài Sinner", plus=True, note="Thêm ID", browsing=browsing is None))
    total = len(ALL_SINNERS) + len(cells)
    rows = (total + COLS - 1) // COLS
    all_cells = []
    for sinner in ALL_SINNERS:
        key = next((k for k in picks if multi_id.sinner_of(k) == sinner), None)
        count = sum(1 for k in owned if multi_id.sinner_of(k) == sinner)
        all_cells.append(dict(title=sinner_display_name(sinner), key=key, browsing=sinner == browsing,
                              note=f"{count} ID" if count else "Chưa có ID"))

    def _encode_gif(frame_step: int, scale: float) -> bytes:
        kept_indices = list(range(0, max_len, frame_step))
        orig_total = sum(durations)
        per_dur = max(10, round(orig_total / len(kept_indices)))
        out_durs = durations if frame_step == 1 else [per_dur] * len(kept_indices)
        canvases: list[Image.Image] = []
        base_w = GAP + COLS * (CARD_W + GAP)
        base_h = HEAD + rows * (CARD_H + GAP)
        for fi in kept_indices:
            canvas = Image.new("RGB", (base_w, base_h), (20, 14, 12))
            ImageDraw.Draw(canvas).text((GAP + 4, HEAD // 2), f"TEAM  ·  {len(picks)}/{multi_id.MAX_UNITS} ID",
                                        font=_font(36), fill=WHITE, anchor="lm")
            for i, cell in enumerate(all_cells + cells):
                c = dict(cell)
                key = c.get("key")
                if key:
                    c["order"] = picks.index(key) + 1
                    if key in anim_map:
                        frs = anim_map[key][0]
                        c["portrait"] = frs[fi % len(frs)]
                    else:
                        c["portrait"] = portraits.get(key)
                _card(canvas, GAP + (i % COLS) * (CARD_W + GAP), HEAD + (i // COLS) * (CARD_H + GAP), **c)
            if scale < 0.99:
                canvas = canvas.resize((max(1, int(base_w * scale)), max(1, int(base_h * scale))), Image.BILINEAR)
            canvases.append(canvas)
        buf = io.BytesIO()
        canvases[0].save(
            buf, format="GIF", save_all=True, append_images=canvases[1:],
            duration=out_durs, loop=0, disposal=2, optimize=False,
        )
        return buf.getvalue()

    # Giữ chất lượng & tốc độ gốc; chỉ tự nén nhẹ nếu vượt trần upload Discord (~9.5 MB)
    for step, scale in ((1, 1.0), (1, 0.75), (2, 0.65), (3, 0.55)):
        raw = _encode_gif(step, scale)
        if len(raw) <= int(9.5 * 1024 * 1024):
            return raw, "team.gif"
    return raw, "team.gif"


def render(picks: list, owned: list, portraits: dict, browsing: str | None = None) -> bytes:
    """`browsing` = sinner đang mở ở menu (None = nhóm ngoài Sinner)."""
    extras = [k for k in picks if multi_id.sinner_of(k) is None]
    outside = [k for k in owned if multi_id.sinner_of(k) is None]
    cells = [dict(title="Ngoài Sinner", key=k) for k in extras]
    if len(extras) < len(outside) and len(picks) < multi_id.MAX_UNITS:
        cells.append(dict(title="Ngoài Sinner", plus=True, note="Thêm ID", browsing=browsing is None))
    total = len(ALL_SINNERS) + len(cells)
    rows = (total + COLS - 1) // COLS
    canvas = Image.new("RGB", (GAP + COLS * (CARD_W + GAP), HEAD + rows * (CARD_H + GAP)), (20, 14, 12))
    ImageDraw.Draw(canvas).text((GAP + 4, HEAD // 2), f"TEAM  ·  {len(picks)}/{multi_id.MAX_UNITS} ID",
                                font=_font(36), fill=WHITE, anchor="lm")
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
        _card(canvas, GAP + (i % COLS) * (CARD_W + GAP), HEAD + (i // COLS) * (CARD_H + GAP), **cell)
    out = io.BytesIO()
    canvas.save(out, "PNG")
    return out.getvalue()
