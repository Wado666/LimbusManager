"""core/card_art.py — ảnh thẻ riêng của từng ID cho màn chọn đội (không ảnh hưởng ảnh idle lúc đánh).

Mỗi ID có tối đa 2 ảnh: assets/cards/<tên id>/uptie3.{png,gif} (chưa awaken) và uptie4.{png,gif}.
Hỗ trợ cả ảnh tĩnh (PNG/JPG/WEBP) lẫn GIF động (tự giữ animation bằng Pillow).
Lưu thẳng file (link đính kèm Discord sẽ hết hạn). Nhớ sao lưu thư mục assets/cards khi reset/chuyển máy.
"""
import io
import os
import random

from PIL import Image, ImageSequence

CARD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cards")
STAGES = {"uptie3": "Uptie III", "uptie4": "Uptie IV"}
MAX_UPLOAD = 25 * 1024 * 1024  # 25 MB (giới hạn thực tế khi gửi còn tuỳ cấp Nitro/boost của Discord)
MAX_GIF_SIZE = (600, 900)
MAX_GIF_FRAMES = 120


def _ext_path(key: str, stage: str, ext: str) -> str:
    return os.path.join(CARD_DIR, key, f"{stage}.{ext}")


def existing_path(key: str, stage: str) -> str | None:
    for ext in ("gif", "png"):
        p = _ext_path(key, stage, ext)
        if os.path.isfile(p):
            return p
    return None


def path(key: str, stage: str) -> str:
    return existing_path(key, stage) or _ext_path(key, stage, "png")


def is_gif(key: str, stage: str) -> bool:
    return os.path.isfile(_ext_path(key, stage, "gif"))


def stages(key: str) -> list:
    return [s for s in STAGES if existing_path(key, s) is not None]


def save(key: str, stage: str, data: bytes) -> bool:
    """Lưu ảnh thẻ (hỗ trợ cả GIF động). Trả True nếu lưu dạng GIF động.
    Ném ValueError/OSError nếu không phải ảnh hợp lệ."""
    if len(data) > MAX_UPLOAD:
        raise ValueError(f"ảnh lớn hơn {MAX_UPLOAD // (1024 * 1024)} MB")
    try:
        image = Image.open(io.BytesIO(data))
    except Image.DecompressionBombError as exc:
        raise ValueError("ảnh có kích thước quá lớn") from exc

    os.makedirs(os.path.join(CARD_DIR, key), exist_ok=True)
    animated = bool(getattr(image, "is_animated", False) and getattr(image, "n_frames", 1) > 1)

    if animated:
        n_frames = int(image.n_frames)
        step = max(1, (n_frames + MAX_GIF_FRAMES - 1) // MAX_GIF_FRAMES)
        default_dur = int(image.info.get("duration", 80) or 80)
        all_frames: list[Image.Image] = []
        all_durs: list[int] = []
        for idx, frame in enumerate(ImageSequence.Iterator(image)):
            d = max(10, int(frame.info.get("duration", default_dur) or default_dur))
            all_durs.append(d)
            if idx % step == 0:
                fr = frame.convert("RGBA")
                fr.thumbnail(MAX_GIF_SIZE)
                all_frames.append(fr)
        if not all_frames:
            raise ValueError("không đọc được khung hình GIF")
        frames = all_frames
        # Giữ ĐÚNG tổng thời lượng phát của GIF gốc (không kẹp tốc độ làm nhanh/chậm sai)
        orig_total = sum(all_durs)
        per_dur = max(10, round(orig_total / len(frames)))
        if step == 1:
            durations = all_durs
        else:
            durations = [per_dur] * len(frames)
        target = _ext_path(key, stage, "gif")
        tmp = target + ".tmp"
        frames[0].save(
            tmp,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=durations,
            loop=int(image.info.get("loop", 0) or 0),
            disposal=2,
            optimize=True,
        )
        os.replace(tmp, target)
        old_png = _ext_path(key, stage, "png")
        if os.path.isfile(old_png):
            os.remove(old_png)
        return True

    static = image.convert("RGBA")
    static.thumbnail(MAX_GIF_SIZE)
    target = _ext_path(key, stage, "png")
    tmp = target + ".tmp"
    static.save(tmp, "PNG")
    os.replace(tmp, target)
    old_gif = _ext_path(key, stage, "gif")
    if os.path.isfile(old_gif):
        os.remove(old_gif)
    return False


def delete(key: str, stage: str) -> None:
    for ext in ("gif", "png"):
        p = _ext_path(key, stage, ext)
        if os.path.isfile(p):
            os.remove(p)


def load(key: str, chosen: dict):
    """Ảnh thẻ (khung hình đầu nếu là GIF) của ID hoặc None. Có cả 2 thì bốc ngẫu nhiên,
    `chosen` giữ nguyên lựa chọn trong 1 lần chọn đội."""
    have = stages(key)
    if not have:
        return None
    if chosen.get(key) not in have:
        chosen[key] = random.choice(have)
    p = existing_path(key, chosen[key])
    if not p:
        return None
    try:
        image = Image.open(p).convert("RGBA")
    except OSError:
        return None
    image.info["card"] = True
    return image


def load_frames(key: str, stage: str, max_frames: int = 40) -> tuple[list[Image.Image], list[int]] | None:
    """Trả (danh sách frame RGBA, danh sách duration_ms từng frame) giữ nguyên tốc độ gốc."""
    p = existing_path(key, stage)
    if not p:
        return None
    try:
        img = Image.open(p)
        animated = bool(getattr(img, "is_animated", False) and getattr(img, "n_frames", 1) > 1)
        if not animated:
            fr = img.convert("RGBA")
            fr.info["card"] = True
            return [fr], [100]
        n_frames = int(img.n_frames)
        step = max(1, (n_frames + max_frames - 1) // max_frames)
        default_dur = int(img.info.get("duration", 80) or 80)
        frames: list[Image.Image] = []
        all_durs: list[int] = []
        for idx, frame in enumerate(ImageSequence.Iterator(img)):
            d = max(10, int(frame.info.get("duration", default_dur) or default_dur))
            all_durs.append(d)
            if idx % step == 0:
                fr = frame.convert("RGBA")
                fr.info["card"] = True
                frames.append(fr)
        if not frames:
            return None
        if step == 1:
            return frames, all_durs
        # Chia đều tổng thời lượng gốc cho các frame được giữ -> tốc độ phát giống hệt GIF gốc
        orig_total = sum(all_durs)
        per_dur = max(10, round(orig_total / len(frames)))
        return frames, [per_dur] * len(frames)
    except OSError:
        return None
