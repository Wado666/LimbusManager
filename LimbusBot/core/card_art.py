"""core/card_art.py — ảnh thẻ riêng của từng ID cho màn chọn đội (không ảnh hưởng ảnh idle lúc đánh).

Mỗi ID có tối đa 2 ảnh: assets/cards/<tên id>/uptie3.png (chưa awaken) và uptie4.png.
Lưu thẳng file (link đính kèm Discord sẽ hết hạn). Nhớ sao lưu thư mục assets/cards khi reset/chuyển máy.
"""
import io
import os
import random

from PIL import Image

CARD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cards")
STAGES = {"uptie3": "Uptie III", "uptie4": "Uptie IV"}
MAX_UPLOAD = 8 * 1024 * 1024


def path(key: str, stage: str) -> str:
    return os.path.join(CARD_DIR, key, f"{stage}.png")


def stages(key: str) -> list:
    return [s for s in STAGES if os.path.isfile(path(key, s))]


def save(key: str, stage: str, data: bytes) -> None:
    """Ném ValueError/OSError nếu không phải ảnh hợp lệ."""
    if len(data) > MAX_UPLOAD:
        raise ValueError("ảnh lớn hơn 8 MB")
    try:
        image = Image.open(io.BytesIO(data)).convert("RGBA")
    except Image.DecompressionBombError as exc:
        raise ValueError("ảnh có kích thước quá lớn") from exc
    image.thumbnail((600, 900))
    target = path(key, stage)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    image.save(target + ".tmp", "PNG")
    os.replace(target + ".tmp", target)


def delete(key: str, stage: str) -> None:
    if os.path.isfile(path(key, stage)):
        os.remove(path(key, stage))


def load(key: str, chosen: dict):
    """Ảnh thẻ của ID hoặc None. Có cả 2 thì bốc ngẫu nhiên, `chosen` giữ nguyên lựa chọn trong 1 lần chọn đội."""
    have = stages(key)
    if not have:
        return None
    if chosen.get(key) not in have:
        chosen[key] = random.choice(have)
    try:
        image = Image.open(path(key, chosen[key])).convert("RGBA")
    except OSError:
        return None
    image.info["card"] = True
    return image
