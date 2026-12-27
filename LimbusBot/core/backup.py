"""core/backup.py — sao lưu save_state.json theo giờ vào data/backups/ và tự khôi phục khi file chính bị đè bằng bản cũ.

Muốn CỐ Ý quay về bản cũ: tắt bot, chép bản đó vào data/save_state.json rồi đổi tên thư mục data/backups.
"""
import glob
import json
import logging
import os
import shutil
import time

LOG = logging.getLogger("limbus.backup")
KEEP = 168   # số mốc giờ giữ lại (7 ngày chạy liên tục)


def _folder(save_path: str) -> str:
    return os.path.join(os.path.dirname(save_path), "backups")


def _saved_at(path: str):
    """Mốc lưu ghi trong file; 0 = bản chưa có mốc; None = không có file / hỏng."""
    try:
        with open(path, encoding="utf-8") as f:
            return float(json.load(f).get("saved_at", 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def write(save_path: str, payload: str) -> None:
    """Mỗi giờ 1 file, trong giờ đó luôn là bản mới nhất. Lỗi sao lưu không được làm hỏng lần lưu chính."""
    try:
        folder = _folder(save_path)
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, time.strftime("save_%Y%m%d_%H.json"))
        with open(target + ".tmp", "w", encoding="utf-8") as f:
            f.write(payload)
        os.replace(target + ".tmp", target)
        for old in sorted(glob.glob(os.path.join(folder, "save_*.json")))[:-KEEP]:
            os.remove(old)
    except OSError:
        LOG.warning("Không ghi được bản sao lưu", exc_info=True)


def restore_if_stale(save_path: str) -> None:
    """Gọi TRƯỚC khi nạp state: bản sao lưu mới hơn file chính -> file chính đã bị đè/hỏng -> lấy lại."""
    for backup in sorted(glob.glob(os.path.join(_folder(save_path), "save_*.json")), reverse=True):
        stamp = _saved_at(backup)
        if stamp is None:
            continue
        current = _saved_at(save_path)
        if current is None or stamp > current:
            if os.path.isfile(save_path):
                shutil.copy2(save_path, os.path.join(_folder(save_path), f"bi_de_{int(time.time())}.json"))
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            shutil.copy2(backup, save_path)
            LOG.warning("⚠️ save_state.json cũ hơn bản sao lưu -> đã khôi phục từ %s", backup)
        return
