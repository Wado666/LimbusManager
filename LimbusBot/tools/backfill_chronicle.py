"""tools/backfill_chronicle.py — dựng lại Biên Niên Sử cho các sự kiện ĐÃ QUA.

CÁCH DÙNG (chạy ở thư mục gốc bot, TẮT BOT trước, vì bot đang chạy sẽ ghi đè file save):
    python tools/backfill_chronicle.py data/save_state.json data/save_state.json.bak
    python tools/backfill_chronicle.py data/save_state.json            # không có bản .bak: coi mọi thứ hiện có là "đã có từ trước"

Hai trường hợp, script tự nhận biết:
  • Save CHƯA có Biên Niên Sử  -> dựng đủ: Kiếm Đạo (Siêu Cấp+), qua đời, Tháp Zenith, hạng Hội, ma pháp, trang bị Huyền Thoại.
  • Save ĐÃ có Biên Niên Sử (chạy bản trước rồi) nhưng chưa có phần mở rộng -> chỉ BỔ SUNG Tháp / hạng Hội / ma pháp /
    trang bị Huyền Thoại, không đụng các mục cũ.
Tham số 3 (tuỳ chọn): thời điểm epoch giây của bản .bak; bỏ trống thì lấy mốc thời gian lớn nhất trong .bak.
Bản gốc được lưu thành <save>.pre_chronicle (hoặc .pre_chronicle2, 3... nếu đã có), không ghi đè bản lưu cũ.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import world_chronicle as wc  # noqa: E402

KEYS = ("player_sword_path", "player_level", "hardcore_dead_saved_roles", "babel_progress", "guild_rank_state",
        "player_awakened_elements", "player_skill_proficiency", "player_inventory", "player_equipment")


def _newest_timestamp(o) -> float:
    best, stack = 0.0, [o]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, float) and 1.5e9 < x < 4e9:
            best = max(best, x)
    return best


def _backup_path(save_path: str) -> str:
    n, p = 1, save_path + ".pre_chronicle"
    while Path(p).exists():
        n += 1
        p = f"{save_path}.pre_chronicle{n}"
    return p


def main(save_path: str, bak_path: str | None, bak_time: float | None = None) -> None:
    save = json.loads(Path(save_path).read_text(encoding="utf-8"))
    old = json.loads(Path(bak_path).read_text(encoding="utf-8")) if bak_path else None
    old_time = (bak_time or _newest_timestamp(old)) if old else None
    now = time.time()

    bot = SimpleNamespace(world_chronicle=None, **{k: wc._intkeys(save.get(k)) for k in KEYS})

    def name_of(uid: int) -> str:
        rec = bot.player_sword_path.get(uid) or {}
        return str((rec.get("sword_title") or {}).get("name") or uid)

    existing = save.get("world_chronicle")
    if isinstance(existing, dict) and existing.get("epoch") is not None:
        bot.world_chronicle = existing
        if isinstance(existing.get("prog"), dict):
            sys.exit("Biên Niên Sử đã có phần mở rộng (prog) — dừng để không ghi trùng.")
        n = wc.extend_from_backup(bot, old, old_time, name_of=name_of, now=now)
        print("Chế độ BỔ SUNG (giữ nguyên các mục cũ).")
    else:
        n = wc.backfill_from_backup(bot, old or {}, old_time or now, name_of=name_of, now=now)
        n += wc.sync(bot, name_of=name_of, now=now)      # quét phần còn lại (vd người chết sau bản .bak)

    backup = _backup_path(save_path)
    shutil.copyfile(save_path, backup)
    save["world_chronicle"] = json.loads(json.dumps(bot.world_chronicle))
    Path(save_path).write_text(json.dumps(save, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã ghi {n} mục (bản gốc lưu ở {backup}). Hôm nay: {wc.today_text(bot, now)}")
    print(wc.chronicle_text(bot, 60))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None,
         float(sys.argv[3]) if len(sys.argv) > 3 else None)
