"""LOGIC thuần của hệ Thời Tiết (không import discord) — sinh kế hoạch thời tiết theo khung
giờ Việt Nam, lưu state, chọn GIF/ảnh. UI (embed, lệnh, vòng lặp) nằm ở cogs/weather.py,
ảnh dự báo ở core/weather_image.py.

Cách hoạt động:
  - Mỗi ngày có 3 khung bản tin: 06:00 (Sáng), 12:00 (Trưa – Chiều), 19:00 (Tối & Đêm, kéo tới
    06:00 hôm sau). Tới giờ khung, bot sinh 1 "kế hoạch" (plan) gồm 1–4 đoạn (segment) thời tiết.
  - Mỗi đoạn có `forecast` (cái bản tin báo) và `weather` (cái xảy ra THẬT). ~80% trùng nhau, còn
    lại lệch sang kiểu lân cận -> thời tiết có thể "sai dự báo" cho vui.
  - Bản tin KHÔNG báo giờ chính xác: giờ đổi kiểu trong bản tin (f_start/f_end) bị lệch ngẫu nhiên
    30–90 phút so với giờ thật (start/end) và làm tròn 30 phút -> dự báo chỉ là ước chừng.
  - Thời tiết thật chỉ đổi theo chuỗi Markov (data/weather.py::TRANSITIONS) nên không nhảy lung
    tung; ban đêm tự loại kiểu cần mặt trời.
  - State lưu ở weather_state.json (cạnh main.py), ghi nguyên tử.
"""
from __future__ import annotations

import json
import os
import random
import tempfile
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from data import weather as wd

# Việt Nam không có giờ mùa hè -> dùng offset cố định, khỏi phụ thuộc tzdata (Windows hay thiếu).
VN_TZ = timezone(timedelta(hours=7))

_ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = _ROOT / "weather_state.json"
MEDIA_DIR = _ROOT / "assets" / "weather"

BULLETIN_HOURS = (6, 12, 19)
BULLETIN_GRACE = timedelta(minutes=60)   # trễ quá mức này (bot tắt) thì bỏ qua bản tin, chỉ cập nhật plan
FORECAST_ACCURACY = 0.8                  # xác suất thời tiết thật đúng như dự báo
MIN_SEGMENT = timedelta(minutes=90)
FORECAST_JITTER_MIN = (30, 60, 90)       # độ lệch giờ đổi kiểu giữa dự báo và thực tế (phút)
FORECAST_STEP_SEC = 30 * 60            # giờ trong bản tin làm tròn theo bước này
SUNRISE_H = 5.5
SUNSET_H = 18.0
MAX_LOCAL_MEDIA_BYTES = 8 * 1024 * 1024
IMAGE_EXTS = {".gif", ".png", ".jpg", ".jpeg", ".webp"}
WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


# ===============================================================
# State
# ===============================================================
def load_state(bot) -> dict:
    state: dict = {"gifs": {}, "guilds": {}}
    try:
        if STATE_PATH.exists():
            with STATE_PATH.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                state["gifs"] = data.get("gifs") or {}
                state["guilds"] = data.get("guilds") or {}
    except (OSError, ValueError) as e:
        print(f"⚠️ [Weather] Không đọc được {STATE_PATH.name}, dùng state rỗng: {e}")
    bot.weather_state = state
    return state


def save_state(bot) -> None:
    state = getattr(bot, "weather_state", None)
    if state is None:
        return
    try:
        fd, tmp = tempfile.mkstemp(dir=str(STATE_PATH.parent), prefix=".weather_", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
        os.replace(tmp, STATE_PATH)
    except OSError as e:
        print(f"⚠️ [Weather] Lưu state thất bại: {e}")


def get_guild(bot, guild_id: int, create: bool = True) -> dict | None:
    guilds = bot.weather_state["guilds"]
    key = str(guild_id)
    gs = guilds.get(key)
    if gs is None and create:
        gs = {"enabled": False, "plan": None, "last_bulletin": None, "last_announced": None}
        guilds[key] = gs
    return gs


# ===============================================================
# Thời gian / khung bản tin
# ===============================================================
def vn_now() -> datetime:
    return datetime.now(VN_TZ)


def ts_to_vn(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, VN_TZ)


def fmt_hm(ts: float) -> str:
    return ts_to_vn(ts).strftime("%H:%M")


def is_night(dt: datetime) -> bool:
    t = dt.hour + dt.minute / 60
    return t >= SUNSET_H or t < SUNRISE_H


def current_slot_start(now: datetime) -> datetime:
    """Mốc bản tin GẦN NHẤT đã qua (VD 05:00 -> 19:00 hôm qua)."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    cands = [midnight - timedelta(days=1) + timedelta(hours=BULLETIN_HOURS[-1])]
    cands += [midnight + timedelta(hours=h) for h in BULLETIN_HOURS]
    return max(c for c in cands if c <= now)


def next_slot_start(slot_dt: datetime) -> datetime:
    idx = BULLETIN_HOURS.index(slot_dt.hour)
    if idx + 1 < len(BULLETIN_HOURS):
        return slot_dt.replace(hour=BULLETIN_HOURS[idx + 1])
    return (slot_dt + timedelta(days=1)).replace(hour=BULLETIN_HOURS[0])


def slot_id(slot_dt: datetime) -> str:
    return slot_dt.strftime("%Y-%m-%d@%H")


# ===============================================================
# Sinh thời tiết
# ===============================================================
def normalize_key(text: str) -> str:
    t = text.strip().lower().replace("đ", "d")
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return "_".join(t.replace("-", " ").split())


def resolve_weather_key(text: str) -> str | None:
    """'mưa dông' / 'mua_dong' / 'Mua Dong' -> 'mua_dong'."""
    k = normalize_key(text)
    return k if k in wd.WEATHER else None


def _season_mult(key: str, month: int) -> float:
    season = "rainy" if month in wd.RAINY_MONTHS else "dry"
    m = wd.SEASON_MULT[season].get(key, 1.0)
    if month in wd.COLD_MONTHS:
        m *= wd.COLD_MULT.get(key, 1.0)
    return m


def pick_next(prev: str | None, month: int, night: bool, rng=random) -> str:
    base = wd.INITIAL_WEIGHTS if prev is None else wd.TRANSITIONS.get(prev, wd.INITIAL_WEIGHTS)
    weights: dict[str, float] = {}
    for k, w in base.items():
        w *= _season_mult(k, month)
        if night and k in wd.DAY_ONLY:
            w = 0
        if w > 0:
            weights[k] = w
    if not weights:
        return "troi_quang"
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


def _round5(x: float) -> int:
    return int(round(x / 5) * 5)


def roll_temp(key: str, night: bool, rng=random) -> list[int]:
    lo, hi = wd.WEATHER[key]["temp"]
    lo += rng.randint(-1, 1)
    hi += rng.randint(-1, 1)
    if night:
        lo -= 2
        hi -= 3
    if hi < lo + 2:
        hi = lo + 2
    return [lo, hi]


def roll_rain(key: str, rng=random) -> int:
    lo, hi = wd.WEATHER[key]["rain"]
    return max(0, min(100, _round5(rng.randint(lo, hi))))


def make_segment(start_ts: float, end_ts: float, forecast: str, actual: str, night: bool,
                 rng=random, forced: bool = False) -> dict:
    f_temp = roll_temp(forecast, night, rng)
    return {
        "start": start_ts, "end": end_ts,
        "forecast": forecast, "weather": actual, "night": night,
        "f_temp": f_temp,
        "temp": f_temp if actual == forecast else roll_temp(actual, night, rng),
        "rain_pct": roll_rain(forecast, rng),
        "announced": False, "forced": forced,
    }


def _cut_points(total: timedelta, n: int, rng) -> list[timedelta]:
    secs = total.total_seconds()
    if n <= 1:
        return [timedelta(0), total]
    for _ in range(40):
        bounds = [0.0] + sorted(rng.uniform(0, 1) for _ in range(n - 1)) + [1.0]
        if all((bounds[i + 1] - bounds[i]) * secs >= MIN_SEGMENT.total_seconds() for i in range(n)):
            out = [timedelta(seconds=round(b * secs / 300) * 300) for b in bounds]
            out[-1] = total
            return out
    return [timedelta(seconds=secs * i / n) for i in range(n + 1)]


def _round_step(ts: float) -> float:
    return round(ts / FORECAST_STEP_SEC) * FORECAST_STEP_SEC


def assign_fuzzy_times(plan: dict, rng=random) -> None:
    """Gắn f_start/f_end (giờ HIỆN TRONG BẢN TIN) cho từng đoạn: các mốc đổi kiểu ở giữa khung bị
    lệch ngẫu nhiên 30–90 phút so với giờ thật rồi làm tròn 30 phút. Mốc đầu/cuối khung giữ nguyên."""
    segs = plan["segments"]
    bounds = [plan["start"]] + [sg["end"] for sg in segs[:-1]] + [plan["end"]]
    last = len(bounds) - 1
    f = [bounds[0]]
    for i in range(1, last):
        shift = rng.choice(FORECAST_JITTER_MIN) * 60 * rng.choice((-1, 1))
        v = _round_step(bounds[i] + shift)
        lo = f[-1] + FORECAST_STEP_SEC                      # mỗi đoạn dự báo dài tối thiểu 30 phút
        hi = bounds[last] - FORECAST_STEP_SEC * (last - i)  # chừa chỗ cho các mốc phía sau
        f.append(max(lo, min(hi, v)))
    f.append(bounds[last])
    for i, sg in enumerate(segs):
        sg["f_start"], sg["f_end"] = f[i], f[i + 1]


def fuzzy_range(seg: dict, compact: bool = False) -> str:
    """Khoảng giờ hiển thị trong bản tin/ảnh dự báo (KHÔNG phải giờ thật). Đoạn không có f_start/f_end
    (VD đoạn Admin ép) thì làm tròn giờ thật."""
    a = fmt_hm(_round_step(seg.get("f_start", seg["start"])))
    b = fmt_hm(_round_step(seg.get("f_end", seg["end"])))
    return f"~{a} – {b}" if compact else f"khoảng {a} – {b}"


def generate_plan(gs: dict, slot_dt: datetime, rng=random) -> dict:
    """Sinh plan cho khung [slot_dt, mốc kế tiếp) và gán vào gs['plan']."""
    end_dt = next_slot_start(slot_dt)
    total = end_dt - slot_dt
    long_slot = total.total_seconds() / 3600 > 7
    n = rng.choices([2, 3, 4] if long_slot else [1, 2, 3], weights=[30, 50, 20])[0]
    cuts = _cut_points(total, n, rng)

    old = gs.get("plan")
    prev = old["segments"][-1]["forecast"] if old and old.get("segments") else None

    segs: list[dict] = []
    for i in range(n):
        s, e = slot_dt + cuts[i], slot_dt + cuts[i + 1]
        night = is_night(s + (e - s) / 2)
        forecast = pick_next(prev, s.month, night, rng)
        actual = forecast
        if rng.random() > FORECAST_ACCURACY:
            for _ in range(6):
                alt = pick_next(forecast, s.month, night, rng)
                if alt != forecast:
                    actual = alt
                    break
        segs.append(make_segment(s.timestamp(), e.timestamp(), forecast, actual, night, rng))
        prev = forecast

    merged: list[dict] = []
    for seg in segs:  # gộp đoạn liền kề giống hệt nhau cho bản tin đỡ lặp
        if merged and merged[-1]["forecast"] == seg["forecast"] and merged[-1]["weather"] == seg["weather"]:
            merged[-1]["end"] = seg["end"]
        else:
            merged.append(seg)

    plan = {
        "slot_id": slot_id(slot_dt), "slot_hour": slot_dt.hour,
        "start": slot_dt.timestamp(), "end": end_dt.timestamp(), "segments": merged,
    }
    assign_fuzzy_times(plan, rng)
    gs["plan"] = plan
    return plan


def plan_is_current(gs: dict, slot_dt: datetime) -> bool:
    plan = gs.get("plan")
    return bool(plan) and plan.get("slot_id") == slot_id(slot_dt)


def bulletin_due(gs: dict, now: datetime, slot_dt: datetime) -> bool:
    return gs.get("last_bulletin") != slot_id(slot_dt) and (now - slot_dt) <= BULLETIN_GRACE


def current_segment(gs: dict, now: datetime | None = None) -> dict | None:
    plan = gs.get("plan")
    if not plan:
        return None
    ts = (now or vn_now()).timestamp()
    for seg in plan["segments"]:
        if seg["start"] <= ts < seg["end"]:
            return seg
    return None


def force_weather(gs: dict, key: str, minutes: int | None, now: datetime, rng=random) -> dict:
    """Ép thời tiết hiện tại thành `key` trong `minutes` phút (mặc định tới hết khung hiện tại,
    không bao giờ vượt khung). Cần gs['plan'] đã là plan của khung hiện tại."""
    plan = gs["plan"]
    ts = now.timestamp()
    end = plan["end"] if minutes is None else min(ts + minutes * 60, plan["end"])

    kept: list[dict] = []
    for seg in plan["segments"]:
        if seg["end"] <= ts:
            kept.append(seg)
        elif seg["start"] < ts and ts - seg["start"] >= 60:
            kept.append({k: v for k, v in seg.items() if k != "f_end"} | {"end": ts})

    remaining = [dict(s) for s in plan["segments"] if s["end"] > end]
    if remaining:
        if remaining[0]["end"] - end < 600:  # phần dư <10 phút: nuốt luôn vào đoạn ép
            end = remaining.pop(0)["end"]
        else:
            remaining[0]["start"] = end
            remaining[0].pop("f_start", None)

    forced = make_segment(ts, end, key, key, is_night(now), rng, forced=True)
    plan["segments"] = kept + [forced] + remaining
    return forced


# ===============================================================
# Nội dung / GIF
# ===============================================================
def weather_emoji(key: str, night: bool) -> str:
    w = wd.WEATHER[key]
    return w.get("emoji_night", w["emoji"]) if night else w["emoji"]


def pick_flavor(key: str, night: bool = False, rng=random) -> str:
    w = wd.WEATHER[key]
    pool = (w.get("lines_night") if night else None) or w["lines"]
    return rng.choice(pool)


def pick_bulletin_intro(slot_hour: int, rng=random) -> str:
    return rng.choice(wd.BULLETIN_INTROS.get(slot_hour) or [""])


def gif_urls(state: dict, key: str) -> list[str]:
    out: list[str] = []
    for u in list(wd.WEATHER_GIFS.get(key, [])) + list(state.get("gifs", {}).get(key, [])):
        if u and u not in out:
            out.append(u)
    return out


def local_media(key: str) -> list[Path]:
    try:
        return [p for p in (MEDIA_DIR / key).iterdir()
                if p.is_file() and p.suffix.lower() in IMAGE_EXTS
                and p.stat().st_size <= MAX_LOCAL_MEDIA_BYTES]
    except OSError:
        return []


def media_count(state: dict, key: str) -> int:
    return len(gif_urls(state, key)) + len(local_media(key))


def pick_media(state: dict, key: str, rng=random) -> tuple[str, str | Path] | None:
    pool: list[tuple[str, str | Path]] = [("url", u) for u in gif_urls(state, key)]
    pool += [("file", p) for p in local_media(key)]
    return rng.choice(pool) if pool else None


def add_gif(state: dict, key: str, url: str) -> bool:
    lst = state.setdefault("gifs", {}).setdefault(key, [])
    if url in lst or url in wd.WEATHER_GIFS.get(key, []):
        return False
    lst.append(url)
    return True


def remove_gif(state: dict, key: str, url: str) -> bool:
    lst = state.get("gifs", {}).get(key, [])
    if url in lst:
        lst.remove(url)
        return True
    return False