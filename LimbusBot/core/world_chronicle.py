"""core/world_chronicle.py — BIÊN NIÊN SỬ LỊCH CỨU THẾ (lịch sử thế giới hiển thị trong Hồn Thư)

Ghi lại các sự kiện của người mang danh hiệu Kiếm Đạo TỪ SIÊU CẤP (Cấp 4) TRỞ LÊN:
    promote       — đạt danh hiệu mới (Kiếm Siêu / Kiếm Vương / Kiếm Thánh / Kiếm Thần), kèm TUỔI lúc đạt
    lose_throne   — mất ngôi thần (bị truất / thoái vị / bỏ ngai)
    death         — người mang danh hiệu qua đời (cạn Sinh Mệnh Tuần)
    rebirth       — hồi sinh: coi như được sinh ra lại, đồng hồ tuổi (Hồn Thư) bắt đầu lại từ 0
    tower         — chinh phục mốc tầng Tháp Zenith (kèm "người đầu tiên")
    guild_rank    — thăng hạng Hội Mạo Hiểm Giả (kèm "người đầu tiên")
    magic_awaken  — thức tỉnh nguyên tố ma pháp (kèm "người đầu tiên")
    magic_prof    — mốc Thông Thạo Ma Pháp (kèm "người đầu tiên")
    gear_drop     — nhận trang bị Huyền Thoại (vũ khí / giáp / phụ kiện / khiên)
    duel_kill     — hạ gục người khác trong Đấu Ma Pháp (gọi record_duel_kill)
    (death còn ghi nguyên nhân chấn thương / bệnh Ma Thạch nếu gọi record_death_cause)

LỊCH CỨU THẾ
    Năm 0 bắt đầu từ mốc `epoch` (tự đặt ở lần dùng đầu tiên, Admin có thể chỉnh bằng set_epoch()).
    Thời gian thế giới = thời gian thật x TIME_SCALE (4.5, khớp data/sword_path.py::TRAIN_COOLDOWN_SERVER_DAYS,
    1 ngày server = 86400/4.5 giây thật). 1 tháng = 30 ngày, 1 năm = 12 tháng = 360 ngày.

KHÔNG CẦN SỬA core/sword_path.py: sync() tự so sánh Cấp hiện tại với lần quét trước để phát hiện thăng cấp,
mất ngôi, và so bot.hardcore_dead_saved_roles để phát hiện chết / hồi sinh. Gọi sync() mỗi khi mở Hồn Thư
(cogs/soul_book.py đã gắn) và/hoặc trong autosave_loop để ghi sớm hơn. Cấp 6/7 dùng saint_since/god_since
làm thời điểm thật; Cấp 4/5 không có mốc thời gian nên lấy lúc phát hiện.

PURE PYTHON (không import discord).
"""
from __future__ import annotations

import json
import time

from data import sword_path as sp
from data import sword_path_stage4 as s4
from data import sword_path_stage7 as s7   # import để register_titles() chạy (Cấp 7 = Kiếm Thần)

# ⚙️ Lịch — ưu tiên số của core/game_time.py (cùng nguồn với tuổi trong Hồn Thư), không có thì dùng mặc định
from core import game_time as _gt

TIME_SCALE = _gt.TIME_SCALE
DAYS_PER_YEAR = _gt.DAYS_PER_YEAR


def _server_days(start: float, end: float) -> float:
    """Ngày server giữa 2 mốc thật — dùng đúng hàm của core/game_time.py (có tính TIME_SCALE_ANCHOR)."""
    return _gt.server_days_between(start, end)
DAYS_PER_MONTH = 30              # 12 tháng x 30 ngày; ngày dư cuối năm (nếu có) dồn vào Tháng 12
MONTHS_PER_YEAR = 12
CALENDAR_NAME = "Lịch Cứu Thế"
MIN_CHRONICLE_STAGE = 4          # từ Siêu Cấp trở đi
MAX_ENTRIES = 3000

# XP cần và XP/buổi của từng cấp (để ước tính thời điểm lên cấp khi không có mốc thật)
_STAGE_REQ = {s: getattr(sp, f"STAGE{s}_XP_REQUIRED", None) for s in range(1, 8)}
_STAGE_BASE = {s: getattr(sp, f"STAGE{s}_BASE_XP_PER_SESSION", None) for s in range(1, 8)}

CLASS_LABELS = {
    "longsword": "Trường Kiếm", "greatsword": "Đại Kiếm", "katana": "Katana",
    "rapier": "Kiếm Mảnh", "dagger": "Đoản Kiếm",
}


# ------------------------------------------------------------------
# State
# ------------------------------------------------------------------
def genesis_time(bot=None, fallback: float | None = None) -> float:
    """Mốc Năm 0 mặc định = Hồn Thư lập sớm nhất (server bắt đầu có người chơi), để sự kiện đã qua
    không rơi trước Năm 0. Không có Hồn Thư nào -> dùng `fallback` / bây giờ."""
    born = [float(r["soul_created_at"]) for r in (getattr(bot, "player_level", {}) or {}).values()
            if isinstance(r, dict) and isinstance(r.get("soul_created_at"), (int, float))]
    return min(born) if born else float(fallback if fallback is not None else time.time())


def new_state(now: float | None = None, bot=None) -> dict:
    return {"epoch": genesis_time(bot, now), "next_id": 1,
            "entries": [], "seen": {}, "dead": [], "firsts": {}, "prog": None, "causes": {},
            "undated_before": 0.0}


def get_state(bot) -> dict:
    st = getattr(bot, "world_chronicle", None)
    if not isinstance(st, dict) or "entries" not in st:
        st = new_state(bot=bot)
        bot.world_chronicle = st
    for k, v in (("firsts", {}), ("causes", {}), ("prog", None), ("undated_before", 0.0)):
        st.setdefault(k, v)
    return st


def set_epoch(bot, epoch: float) -> None:
    """Admin: dời mốc Năm 0 (không sửa các mục đã ghi — mỗi mục lưu sẵn ngày thế giới)."""
    get_state(bot)["epoch"] = float(epoch)


# ------------------------------------------------------------------
# Thời gian / tuổi
# ------------------------------------------------------------------
def world_day(bot, now: float | None = None) -> float:
    now = time.time() if now is None else now
    return _server_days(get_state(bot)["epoch"], now)


def format_date(wd: float) -> str:
    d = int(wd)
    year, rem = divmod(d, DAYS_PER_YEAR)
    month = min(rem // DAYS_PER_MONTH, MONTHS_PER_YEAR - 1)
    day = rem - month * DAYS_PER_MONTH
    return f"Ngày {day + 1} Tháng {month + 1} Năm {year} {CALENDAR_NAME}"


def today_text(bot, now: float | None = None) -> str:
    return format_date(world_day(bot, now))


def age_days(bot, uid: int, now: float | None = None) -> float | None:
    """Tuổi (NGÀY server) từ ngày sinh Hồn Thư (soul_created_at, đặt lại khi hồi sinh) + lifespan_skipped_days.
    Cùng công thức user_level.soul_age_display. None nếu chưa lập Hồn Thư."""
    rec = (getattr(bot, "player_level", {}) or {}).get(uid) or {}
    born = rec.get("soul_created_at")
    if not isinstance(born, (int, float)):
        return None
    now = time.time() if now is None else now
    return _server_days(float(born), now) + float(rec.get("lifespan_skipped_days", 0.0) or 0.0)


def age_years(bot, uid: int, now: float | None = None) -> float | None:
    d = age_days(bot, uid, now)
    return None if d is None else d / DAYS_PER_YEAR


START_AGE_YEARS = int(getattr(_gt, "SOUL_START_AGE_YEARS", 0))   # tuổi chính thức lúc lập Hồn Thư


def format_age(days: float | None) -> str:
    """'X tuổi Y ngày' giống Hồn Thư. Nhận số NGÀY đã sống kể từ lúc sinh Hồn Thư (age_days — giá trị
    lưu trong mục KHÔNG gồm tuổi khởi đầu); tuổi khởi đầu START_AGE_YEARS được cộng ở đây, lúc hiển thị."""
    if days is None:
        return "tuổi không rõ"
    years, d = divmod(max(0, int(days)), DAYS_PER_YEAR)
    return f"{years + START_AGE_YEARS} tuổi {d} ngày"


def reset_birth(bot, uid: int, now: float | None = None) -> None:
    """Hồi sinh = sinh ra lại: đặt lại ngày sinh Hồn Thư (tuổi về 0, tuổi thọ gốc tính lại từ đây).
    Giữ lifespan_bonus_days (thưởng tuổi thọ vĩnh viễn)."""
    now = time.time() if now is None else now
    pl = getattr(bot, "player_level", None)
    if pl is None:
        return
    rec = pl.setdefault(uid, {"level": 1, "xp": 0, "soul_created_at": None, "lifespan_bonus_days": 0.0,
                              "lifespan_skipped_days": 0.0, "mana": None, "mana_updated_at": None})
    rec["soul_created_at"] = float(now)
    rec["lifespan_skipped_days"] = 0.0


# ------------------------------------------------------------------
# Danh hiệu
# ------------------------------------------------------------------
def title_for(cs: dict, stage: int | None = None) -> str:
    stage = int(stage if stage is not None else cs.get("stage", 1))
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    t = s4.hon_thu_title(school, stage) or "Kiếm Sĩ"
    if stage >= 7 and school in s7.ORDINAL_SCHOOLS:
        rank = s7.ordinal_name(cs.get("god_ordinal"))
        if rank:
            t = f"{t} ({rank})"
    return t


def _best_titled(rec: dict) -> tuple[str, dict] | None:
    best = None
    for ck, cs in ((rec or {}).get("classes") or {}).items():
        if ck in sp.SWORD_PATH_CLASSES and int((cs or {}).get("stage", 1)) >= MIN_CHRONICLE_STAGE:
            if best is None or int(cs["stage"]) > int(best[1]["stage"]):
                best = (ck, cs)
    return best


# ------------------------------------------------------------------
# Ghi
# ------------------------------------------------------------------
def _add(bot, *, kind: str, uid: int, name: str, now: float, ck: str | None, cs: dict | None,
         stage: int | None, note: str = "", retro: bool = False, est: bool = False,
         extra: dict | None = None) -> dict:
    st = get_state(bot)
    entry = {
        "id": st["next_id"], "t": float(now), "wd": round(world_day(bot, now), 4),
        "uid": int(uid), "name": str(name)[:40], "kind": kind,
        "ck": ck, "stage": stage,
        "title": title_for(cs, stage) if cs else None,
        "age_days": (round(a, 2) if (a := age_days(bot, uid, now)) is not None else None),
        "note": note, "retro": retro, "est": est,
        "who_title": who_title(bot, uid),
    }
    if extra:
        entry.update(extra)
    st["next_id"] += 1
    st["entries"].append(entry)
    if len(st["entries"]) > MAX_ENTRIES:
        del st["entries"][: len(st["entries"]) - MAX_ENTRIES]
    return entry


# ------------------------------------------------------------------
# Sự kiện ĐÃ QUA: ước tính thời điểm lên cấp
# ------------------------------------------------------------------
def estimate_stage_times(cs: dict, t_start: float, t_end: float, start_stage: int = 1,
                         start_xp: float = 0.0) -> dict[int, float]:
    """{cấp: thời điểm đạt cấp đó} cho các cấp start_stage+1 .. cấp hiện tại.
    Mốc thật không được lưu, nên chia khoảng [t_start, t_end] theo SỐ BUỔI LUYỆN mỗi cấp
    (XP đã luyện / XP mỗi buổi). Đây là ƯỚC TÍNH — mục ghi ra được gắn est=True."""
    cur = int(cs.get("stage", 1))
    xp_now = float(cs.get("xp", 0.0) or 0.0)
    weights: dict[int, float] = {}
    for stg in range(start_stage, cur + 1):
        req, base = _STAGE_REQ.get(stg), _STAGE_BASE.get(stg)
        if not req or not base:
            continue
        done = xp_now if stg == cur else float(req)
        if stg == start_stage:
            done -= start_xp
        weights[stg] = max(0.0, done) / base
    total = sum(weights.values())
    out, acc = {}, 0.0
    for stg in range(start_stage, cur):
        acc += weights.get(stg, 0.0)
        frac = (acc / total) if total > 0 else 1.0
        out[stg + 1] = t_start + frac * max(0.0, t_end - t_start)
    return out


def _real_mark(cs: dict, stage: int) -> float | None:
    mark = cs.get("god_since") if stage >= 7 else cs.get("saint_since") if stage == 6 else None
    return float(mark) if isinstance(mark, (int, float)) else None


def _retro_promotions(bot, uid, name, ck, cs, *, t_start, t_end, start_stage=1, start_xp=0.0,
                      up_to: int | None = None, now: float) -> int:
    """Ghi các lần thăng cấp (>= MIN_CHRONICLE_STAGE) của start_stage+1..up_to bằng thời điểm ước tính."""
    last = int(up_to if up_to is not None else cs.get("stage", 1))
    est = estimate_stage_times(dict(cs, stage=last) if up_to is not None else cs, t_start, t_end, start_stage, start_xp)
    n = 0
    for stg in range(max(start_stage + 1, MIN_CHRONICLE_STAGE), last + 1):
        real = _real_mark(cs, stg)
        when = real if real is not None else est.get(stg, t_end)
        when = min(float(when), now)
        _add(bot, kind="promote", uid=uid, name=name, now=when, ck=ck, cs=cs, stage=stg,
             note="" if real is not None else "thời điểm ước tính", retro=True, est=real is None)
        n += 1
    return n


def _class_window(bot, uid, cs, now: float) -> tuple[float, float]:
    """(t_start, t_end) mặc định cho 1 trường phái: từ lúc bắt đầu học (source.since / ngày sinh Hồn Thư)
    tới buổi luyện gần nhất."""
    t_end = cs.get("last_trained_at")
    t_end = min(float(t_end), now) if isinstance(t_end, (int, float)) else now
    since = (cs.get("source") or {}).get("since")
    born = ((getattr(bot, "player_level", {}) or {}).get(uid) or {}).get("soul_created_at")
    t_start = since if isinstance(since, (int, float)) else born if isinstance(born, (int, float)) else t_end
    return min(float(t_start), t_end), t_end


def backfill_from_backup(bot, old_data: dict, old_time: float, name_of=lambda uid: str(uid),
                         now: float | None = None) -> int:
    """Dựng lại lịch sử bằng cách so SAVE CŨ (old_data = nội dung file .bak, đã json.load) với trạng thái hiện tại.
    Cấp nào tăng giữa 2 bản save thì ước tính thời điểm trong khoảng [old_time, lần luyện gần nhất].
    Gọi 1 LẦN, TRƯỚC sync() đầu tiên (sync sau đó sẽ không ghi trùng vì seen đã có). Trả số mục mới."""
    now = time.time() if now is None else now
    st = get_state(bot)
    old_sp = (old_data or {}).get("player_sword_path") or {}
    added = 0
    for uid, rec in (getattr(bot, "player_sword_path", {}) or {}).items():
        for ck, cs in ((rec or {}).get("classes") or {}).items():
            if ck not in sp.SWORD_PATH_CLASSES:
                continue
            key, cur = f"{uid}:{ck}", int((cs or {}).get("stage", 1))
            if key in st["seen"]:
                continue
            ocs = (((old_sp.get(str(uid)) or {}).get("classes") or {}).get(ck)) or {}
            o_stage, o_xp = int(ocs.get("stage", 1)), float(ocs.get("xp", 0.0) or 0.0)
            name = name_of(uid)
            _, t_end = _class_window(bot, uid, cs, now)
            if o_stage >= MIN_CHRONICLE_STAGE:
                # đã có danh hiệu từ TRƯỚC bản backup: chỉ biết "trước old_time"
                t0, _ = _class_window(bot, uid, ocs or cs, old_time)
                added += _retro_promotions(bot, uid, name, ck, dict(cs, stage=o_stage, xp=o_xp), t_start=t0,
                                           t_end=old_time, up_to=o_stage, now=now)
            if cur > o_stage:
                added += _retro_promotions(bot, uid, name, ck, cs, t_start=min(old_time, t_end), t_end=t_end,
                                           start_stage=o_stage, start_xp=o_xp, now=now)
            st["seen"][key] = cur
    # Người đã chết từ trước bản backup: coi là đã biết (không ghi lại lần nữa);
    # nếu có danh hiệu thì ghi 1 mục "qua đời" tại old_time (ước tính).
    old_dead = {int(u) for u in ((old_data or {}).get("hardcore_dead_saved_roles") or {})}
    for uid in old_dead:
        best = _best_titled((getattr(bot, "player_sword_path", {}) or {}).get(uid))
        if best:
            ck, cs = best
            _add(bot, kind="death", uid=uid, name=name_of(uid), now=min(old_time, now), ck=ck, cs=cs,
                 stage=int(cs["stage"]), note="thời điểm ước tính", retro=True, est=True)
            added += 1
    st["dead"] = sorted(old_dead)

    added += extend_from_backup(bot, old_data, old_time, name_of, now)
    return added


def extend_from_backup(bot, old_data: dict, old_time: float | None, name_of=lambda uid: str(uid),
                       now: float | None = None) -> int:
    """Chỉ phần MỞ RỘNG (Tháp Zenith / hạng Hội / ma pháp / trang bị Huyền Thoại). Dùng khi Biên Niên Sử đã có
    mục Kiếm Đạo từ trước (không đụng các mục đó). old_data=None -> không có save cũ: mọi thứ hiện có coi là
    'đã có từ trước' (ngày không rõ, trước hôm nay). Không làm gì nếu đã khởi tạo."""
    now = time.time() if now is None else now
    st = get_state(bot)
    if isinstance(st.get("prog"), dict):
        return 0
    if not old_data or old_time is None:
        return _seed(bot, st, snapshot(bot), now, name_of)
    added = _seed(bot, st, snapshot_from_data(old_data), old_time, name_of, title_src=_ns_from_data(old_data))
    pl = getattr(bot, "player_level", {}) or {}

    def when_for(uid: int) -> tuple[float, bool]:
        born = (pl.get(uid) or {}).get("soul_created_at")
        lo = max(old_time, float(born)) if isinstance(born, (int, float)) else old_time
        return min((lo + now) / 2.0, now), True

    return added + _diff(bot, st, snapshot(bot), when_for, name_of, retro=True)


# ==================================================================
# 🗼🏅✨🎒⚔️ MỞ RỘNG: Tháp Zenith / Hội Mạo Hiểm Giả / Ma Pháp / Trang Bị Huyền Thoại / Đấu Ma Pháp
# ==================================================================
# Mốc tầng Tháp Zenith (200 / 600 / 1000 trùng các cột mốc xét hạng Hội: Bạch Kim / Mithril / Orichalcum).
TOWER_MILESTONES = [10, 25, 50, 100, 150, 200, 300, 400, 500, 600, 800, 1000]
# Mốc Thông Thạo Ma Pháp (Level Thông Thạo Skill Cá Nhân CAO NHẤT của người đó; tối đa hiện là 50).
PROF_MILESTONES = [5, 10, 20, 30, 40, 50]
# Cấp bậc trang bị được "thông báo khi nhận" (key tier của data/weapons|armor|accessories).
ANNOUNCE_GEAR_TIERS = {"huyen_thoai"}
# Chết thì chỉ ghi người "có danh hiệu": Kiếm Đạo từ Siêu Cấp, HOẶC hạng Hội từ mức này trở lên.
DEATH_MIN_GUILD_RANK = "vang"
# Số lần ghi tối đa của "mục bổ sung ngày không rõ" cho 1 người ở mỗi loại (tránh tràn khi quét lần đầu).
RANK_FALLBACK_ORDER = ["da", "dong", "sat_thep", "bac", "vang", "bach_kim", "mithril", "orichalcum"]
RANK_LABELS = {"da": "Đá", "dong": "Đồng", "sat_thep": "Sắt/Thép", "sat": "Sắt/Thép", "thep": "Sắt/Thép",
               "bac": "Bạc", "vang": "Vàng", "bach_kim": "Bạch Kim", "mithril": "Mithril",
               "orichalcum": "Orichalcum / Anh Hùng", "cuu_the_chu": "Cứu Thế"}
ELEMENT_LABELS = {"earth": "Thổ", "fire": "Hỏa", "water": "Thủy", "wind": "Phong", "wood": "Mộc",
                  "moon": "Nguyệt", "sun": "Nhật", "dark": "Ám", "light": "Quang", "holy": "Thánh",
                  "fate": "Vận Mệnh", "sacrifice": "Hiến Tế", "space": "Không Gian", "spirit": "Linh",
                  "transformation": "Biến Hình", "lightning": "Lôi"}
GEAR_KIND_LABELS = {"weapon": "Vũ Khí", "armor": "Giáp", "accessory": "Phụ Kiện", "shield": "Khiên"}
TIER_LABELS = {"khoi_sinh": "Khởi Sinh", "tinh_luyen": "Tinh Luyện", "tinh_anh": "Tinh Anh",
               "huyen_thoai": "Huyền Thoại", "dot_pha": "Đột Phá"}


def _rank_order() -> list[str]:
    try:
        from data.guild_ranks import RANK_ORDER
        return list(RANK_ORDER)
    except Exception:
        return list(RANK_FALLBACK_ORDER)


def rank_label(key: str | None) -> str:
    return RANK_LABELS.get(key or "", str(key or "?").replace("_", " ").title())


def element_label(key: str) -> str:
    return ELEMENT_LABELS.get(key, key.replace("_", " ").title())


def skill_label(key: str | None) -> str:
    try:
        from data.personal_skills import PERSONAL_SKILLS
        nm = (PERSONAL_SKILLS.get(key) or {}).get("name")
        if nm:
            return str(nm)
    except Exception:
        pass
    return str(key or "?").replace("_", " ").title()


def _gear_db() -> dict[str, tuple[str, dict]]:
    """{raw_key: (kind, data)} từ 4 database trang bị; thiếu module nào thì bỏ qua module đó."""
    db: dict[str, tuple[str, dict]] = {}
    for mod, attr, kind in (("data.weapons", "WEAPONS", "weapon"), ("data.armor", "ARMORS", "armor"),
                            ("data.accessories", "ACCESSORIES", "accessory"), ("data.accessories", "SHIELDS", "shield")):
        try:
            m = __import__(mod, fromlist=[attr])
            for k, v in getattr(m, attr).items():
                db[k] = (kind, v)
        except Exception:
            continue
    return db


# ------------------------------------------------------------------
# Danh hiệu hiển thị cho MỌI "ai đó" trong sự kiện
# ------------------------------------------------------------------
def _guild_rank_of(bot, uid) -> str | None:
    return ((getattr(bot, "guild_rank_state", {}) or {}).get(uid) or {}).get("rank")


def who_title(bot, uid) -> str | None:
    """Danh hiệu hiện có của người đó: Kiếm Đạo (từ Siêu Cấp) nếu có, không thì hạng Hội (từ Đồng trở lên)."""
    best = _best_titled((getattr(bot, "player_sword_path", {}) or {}).get(uid))
    if best:
        return title_for(best[1])
    rk = _guild_rank_of(bot, uid)
    order = _rank_order()
    if rk in order and order.index(rk) >= 1:
        return f"Mạo Hiểm Giả Hạng {rank_label(rk)}"
    return None


def _is_titled_for_death(bot, uid) -> bool:
    if _best_titled((getattr(bot, "player_sword_path", {}) or {}).get(uid)):
        return True
    rk, order = _guild_rank_of(bot, uid), _rank_order()
    return rk in order and DEATH_MIN_GUILD_RANK in order and order.index(rk) >= order.index(DEATH_MIN_GUILD_RANK)


# ------------------------------------------------------------------
# "Người đầu tiên"
# ------------------------------------------------------------------
def _claim(st: dict, key: str, uid=None, eid=None) -> bool:
    """True nếu `key` CHƯA ai chiếm (người này là đầu tiên). uid=None: đã có người đạt từ trước nhưng không rõ ai."""
    firsts = st.setdefault("firsts", {})
    if key in firsts:
        return False
    firsts[key] = {"uid": uid, "id": eid}
    return True


# ------------------------------------------------------------------
# Ảnh chụp tiến trình (từ bot thật HOẶC từ save cũ) — dùng để so sánh hai thời điểm
# ------------------------------------------------------------------
def _intkeys(d) -> dict:
    out = {}
    for k, v in (d or {}).items():
        try:
            out[int(k)] = v
        except (TypeError, ValueError):
            continue
    return out


def _ns_from_data(data: dict):
    """Giả lập 'bot' từ nội dung 1 file save để dùng lại who_title()/snapshot()."""
    from types import SimpleNamespace
    return SimpleNamespace(**{k: _intkeys(data.get(k)) for k in (
        "player_sword_path", "babel_progress", "guild_rank_state", "player_awakened_elements",
        "player_skill_proficiency", "player_inventory", "player_equipment")})


def snapshot_from_data(data: dict) -> dict:
    """Dựng ảnh chụp từ nội dung 1 file save (đã json.load)."""
    return snapshot(_ns_from_data(data))


def snapshot(src) -> dict:
    g = lambda name: getattr(src, name, None) or {}
    tower = {str(u): int((v or {}).get("highest_floor_cleared", 0) or 0) for u, v in g("babel_progress").items()}
    rank = {str(u): (v or {}).get("rank") for u, v in g("guild_rank_state").items()}
    elem = {str(u): sorted(map(str, v or [])) for u, v in g("player_awakened_elements").items()}
    prof = {}
    for u, per in g("player_skill_proficiency").items():
        best_lv, best_sk = 1, None
        for sk, stt in (per or {}).items():
            lv = int((stt or {}).get("level", 1) or 1)
            if lv > best_lv:
                best_lv, best_sk = lv, sk
        prof[str(u)] = {"lv": best_lv, "skill": best_sk}
    db = _gear_db()
    gear: dict[str, list[str]] = {}
    owners = set(g("player_inventory")) | set(g("player_equipment"))
    for u in owners:
        keys = {k[5:] for k, n in (g("player_inventory").get(u) or {}).items()
                if isinstance(k, str) and k.startswith("gear:") and (n or 0) > 0}
        keys |= {v for v in (g("player_equipment").get(u) or {}).values() if v}
        keep = sorted(k for k in keys if k in db and db[k][1].get("tier") in ANNOUNCE_GEAR_TIERS)
        if keep:
            gear[str(u)] = keep
    return {"tower": tower, "rank": rank, "elem": elem, "prof": prof, "gear": gear}


def _ev(bot, st, kind, uid, name, when, est, retro, extra, key_first=None, title_src=None):
    """Ghi 1 mục tiến trình; key_first (nếu có) quyết định cờ 'đầu tiên'.
    title_src: nguồn danh hiệu TẠI THỜI ĐIỂM đó (save cũ); None = danh hiệu hiện tại."""
    eid = st["next_id"]
    first = _claim(st, key_first, int(uid), eid) if key_first else False
    ex = dict(extra or {}, first=first, key=key_first)
    if title_src is not None:
        ex["who_title"] = who_title(title_src, int(uid))
    _add(bot, kind=kind, uid=int(uid), name=name, now=when, ck=None, cs=None, stage=None,
         retro=retro, est=est, extra=ex)
    return first


def _seed(bot, st, snap: dict, t_seed: float, name_of, title_src=None) -> int:
    """Ảnh chụp ĐẦU TIÊN (hoặc của save cũ): những gì đã đạt từ trước chỉ có thể ghi 'ngày không rõ, trước t_seed'
    và KHÔNG được coi là 'người đầu tiên' (không biết thứ tự) — nhưng vẫn chiếm chỗ để người sau không bị gán nhầm
    là đầu tiên."""
    n, order = 0, _rank_order()
    st["undated_before"] = max(float(st.get("undated_before") or 0.0), float(t_seed))
    common = dict(retro=True, est=True)
    for u, fl in sorted(snap["tower"].items(), key=lambda kv: -kv[1]):
        ms = [m for m in TOWER_MILESTONES if fl >= m]
        for m in ms:
            _claim(st, f"tower:{m}")
        if ms:
            _ev(bot, st, "tower", u, name_of(int(u)), t_seed, extra={"floor": ms[-1], "undated": True}, title_src=title_src, **common); n += 1
    for u, rk in snap["rank"].items():
        if rk in order and order.index(rk) >= 1:
            for r in order[1:order.index(rk) + 1]:
                _claim(st, f"rank:{r}")
            _ev(bot, st, "guild_rank", u, name_of(int(u)), t_seed, extra={"rank": rk, "undated": True}, title_src=title_src, **common); n += 1
    for u, els in snap["elem"].items():
        for e in els:
            _claim(st, f"elem:{e}")
        if els:
            _ev(bot, st, "magic_awaken", u, name_of(int(u)), t_seed,
                extra={"elements": els, "undated": True, "summary": True}, title_src=title_src, **common); n += 1
    for u, pr in snap["prof"].items():
        ms = [m for m in PROF_MILESTONES if pr["lv"] >= m]
        for m in ms:
            _claim(st, f"prof:{m}")
        if ms:
            _ev(bot, st, "magic_prof", u, name_of(int(u)), t_seed,
                extra={"level": ms[-1], "skill": pr.get("skill"), "undated": True}, title_src=title_src, **common); n += 1
    db = _gear_db()
    for u, keys in snap["gear"].items():
        for k in keys:
            _claim(st, f"gear:{k}")
            kind, item = db[k]
            _ev(bot, st, "gear_drop", u, name_of(int(u)), t_seed,
                extra={"item": item.get("name", k), "gkind": kind, "tier": item.get("tier"), "undated": True}, title_src=title_src, **common); n += 1
    st["prog"] = json.loads(json.dumps(snap))
    return n


def _diff(bot, st, snap: dict, when_for, name_of, retro: bool = False) -> int:
    """So ảnh chụp mới với st['prog'] và ghi sự kiện mới. when_for(uid) -> (thời điểm, là_ước_tính)."""
    prog, n, order = st["prog"], 0, _rank_order()
    db = _gear_db()

    def ev(kind, u, key_first, extra):
        nonlocal n
        when, est = when_for(int(u))
        _ev(bot, st, kind, u, name_of(int(u)), when, est or retro, retro, extra, key_first)
        n += 1

    for u, fl in snap["tower"].items():
        prev = int(prog["tower"].get(u, 0))
        new = [m for m in TOWER_MILESTONES if prev < m <= fl]
        if new:
            for m in new[:-1]:
                _claim(st, f"tower:{m}", int(u), None)
            ev("tower", u, f"tower:{new[-1]}", {"floor": new[-1]})
    for u, rk in snap["rank"].items():
        prev = prog["rank"].get(u)
        pi = order.index(prev) if prev in order else 0
        ci = order.index(rk) if rk in order else 0
        if ci > pi and ci >= 1:
            for r in order[max(pi + 1, 1):ci]:
                _claim(st, f"rank:{r}", int(u), None)
            ev("guild_rank", u, f"rank:{rk}", {"rank": rk})
    for u, els in snap["elem"].items():
        have = set(prog["elem"].get(u, []))
        for e in els:
            if e not in have:
                ev("magic_awaken", u, f"elem:{e}", {"elements": [e]})
    for u, pr in snap["prof"].items():
        prev = int((prog["prof"].get(u) or {}).get("lv", 1))
        new = [m for m in PROF_MILESTONES if prev < m <= pr["lv"]]
        if new:
            for m in new[:-1]:
                _claim(st, f"prof:{m}", int(u), None)
            ev("magic_prof", u, f"prof:{new[-1]}", {"level": new[-1], "skill": pr.get("skill")})
    for u, keys in snap["gear"].items():
        have = set(prog["gear"].get(u, []))
        for k in keys:
            if k not in have:
                kind, item = db[k]
                ev("gear_drop", u, f"gear:{k}",
                   {"item": item.get("name", k), "gkind": kind, "tier": item.get("tier")})
    st["prog"] = json.loads(json.dumps(snap))
    return n


def scan_progress(bot, name_of=lambda uid: str(uid), now: float | None = None) -> int:
    """Quét tháp / hạng Hội / ma pháp / trang bị Huyền Thoại. Lần đầu: ghi 'bổ sung ngày không rõ'."""
    now = time.time() if now is None else now
    st = get_state(bot)
    snap = snapshot(bot)
    if not isinstance(st.get("prog"), dict):
        return _seed(bot, st, snap, now, name_of)
    return _diff(bot, st, snap, lambda uid: (now, False), name_of)


# ------------------------------------------------------------------
# API gọi từ nơi xảy ra sự kiện (không suy ra được từ trạng thái lưu)
# ------------------------------------------------------------------
def record_duel_kill(bot, killer_id: int, victim_id: int, name_of=lambda uid: str(uid),
                     now: float | None = None) -> dict:
    """Gọi 1 lần khi A hạ gục B trong Đấu Ma Pháp (nơi trừ HP về 0). Trả mục vừa ghi (nhớ save_state(bot))."""
    now = time.time() if now is None else now
    return _add(bot, kind="duel_kill", uid=killer_id, name=name_of(killer_id), now=now, ck=None, cs=None,
                stage=None, extra={"victim_uid": int(victim_id), "victim_name": str(name_of(victim_id))[:40],
                                   "victim_title": who_title(bot, victim_id)})


def record_death_cause(bot, uid: int, cause: str, detail: str = "", now: float | None = None) -> None:
    """Gọi NGAY lúc người chơi chết: cause = 'injury' (chấn thương) | 'mana_taint' (bệnh Ma Thạch) | 'other'.
    sync() sẽ gắn nguyên nhân này vào mục 'qua đời'."""
    st = get_state(bot)
    c = st.setdefault("causes", {})
    t = float(time.time() if now is None else now)
    # Nguyên nhân CỤ THỂ không bị ghi đè bởi nguyên nhân chung hơn vừa ghi cách đây <10 phút
    # (vd core/injury_status ghi 'mana_taint', rồi cog phòng khám ghi 'injury' cho cùng cái chết).
    rank = {"other": 0, "duel": 0, "dungeon": 1, "injury": 1, "starvation": 2, "mana_taint": 2}
    old = c.get(str(int(uid)))
    if old and rank.get(old.get("cause"), 0) > rank.get(cause, 0) and 0 <= t - float(old.get("t", 0)) < 600:
        return
    c[str(int(uid))] = {"cause": cause, "detail": str(detail)[:200], "t": t}
    if len(c) > 200:
        for k in sorted(c, key=lambda k: c[k]["t"])[: len(c) - 200]:
            del c[k]


def cause_from_reason(reason: str) -> str:
    """Đoán loại nguyên nhân chết từ dòng `reason` của announce_hardcore_death() khi nơi gọi không
    truyền `cause` tường minh. Không nhận ra -> 'other' (mục 'qua đời' không ghi lý do)."""
    r = (reason or "").lower()
    if "starvation" in r or "đói" in r or "khát" in r:
        return "starvation"
    if "hầm ngục" in r or "dungeon" in r:
        return "dungeon"
    if "đấu ma pháp" in r:
        return "duel"
    return "other"


def sync(bot, name_of=lambda uid: str(uid), now: float | None = None) -> int:
    """Quét state hiện tại, ghi các sự kiện mới. Trả số mục mới (>0 thì nên save_state(bot)).
    name_of(uid) -> tên hiển thị (vd lambda u: guild.get_member(u).display_name)."""
    now = time.time() if now is None else now
    st = get_state(bot)
    seen, added = st["seen"], 0

    # 1) Thăng cấp / mất ngôi
    for uid, rec in (getattr(bot, "player_sword_path", {}) or {}).items():
        for ck, cs in ((rec or {}).get("classes") or {}).items():
            if ck not in sp.SWORD_PATH_CLASSES:
                continue
            stage = int((cs or {}).get("stage", 1))
            key = f"{uid}:{ck}"
            prev = seen.get(key)
            seen[key] = stage
            if prev is None:
                if stage >= MIN_CHRONICLE_STAGE:      # lần đầu quét: dựng lại từng danh hiệu đã đạt (ước tính)
                    t0, t1 = _class_window(bot, uid, cs, now)
                    added += _retro_promotions(bot, uid, name_of(uid), ck, cs, t_start=t0, t_end=t1, now=now)
                continue
            if stage > prev and stage >= MIN_CHRONICLE_STAGE:
                when = now
                mark = cs.get("god_since") if stage >= 7 else cs.get("saint_since") if stage == 6 else None
                if isinstance(mark, (int, float)) and mark <= now:
                    when = float(mark)
                _add(bot, kind="promote", uid=uid, name=name_of(uid), now=when, ck=ck, cs=cs, stage=stage)
                added += 1
            elif stage < prev and prev >= 7:
                reason = cs.get("god_lost_reason")
                if reason != "death":                  # chết đã có mục riêng
                    note = {"deposed": "bị truất ngôi", "abdicate": "thoái vị",
                            "inactive": "bỏ ngai"}.get(reason, "mất ngôi")
                    _add(bot, kind="lose_throne", uid=uid, name=name_of(uid), now=now, ck=ck, cs=cs,
                         stage=prev, note=note)
                    added += 1

    # 2) Qua đời / hồi sinh (theo bot.hardcore_dead_saved_roles do main.py::hardcore_dead_role_sync_loop quản lý)
    dead_now = {int(u) for u in (getattr(bot, "hardcore_dead_saved_roles", {}) or {})}
    known_dead = {int(u) for u in st["dead"]}
    sword = getattr(bot, "player_sword_path", {}) or {}
    for uid in dead_now - known_dead:
        best = _best_titled(sword.get(uid))
        cause = st["causes"].pop(str(uid), None)
        if best or _is_titled_for_death(bot, uid):
            ck, cs = best if best else (None, None)
            _add(bot, kind="death", uid=uid, name=name_of(uid), now=now, ck=ck, cs=cs,
                 stage=int(cs["stage"]) if cs else None, extra={"cause": cause})
            added += 1
    for uid in known_dead - dead_now:
        best = _best_titled(sword.get(uid))
        titled = bool(best) or _is_titled_for_death(bot, uid)
        reset_birth(bot, uid, now)                     # sinh ra lại: tuổi về 0 (mọi người, không riêng người có danh hiệu)
        if titled:
            ck, cs = best if best else (None, None)
            _add(bot, kind="rebirth", uid=uid, name=name_of(uid), now=now, ck=ck, cs=cs,
                 stage=int(cs["stage"]) if cs else None)
        added += 1                                     # reset ngày sinh cũng cần save_state
    st["dead"] = sorted(dead_now)

    # 3) Tháp Zenith / hạng Hội / ma pháp / trang bị Huyền Thoại
    added += scan_progress(bot, name_of=name_of, now=now)
    return added


# ------------------------------------------------------------------
# Hiển thị
# ------------------------------------------------------------------
def _plain_item(name) -> str:
    """Bỏ emoji đầu tên món (tier đã hiện bằng chữ 'Huyền Thoại' rồi, khỏi lặp 🟡)."""
    import re
    return re.sub(r"^[^\w]+", "", str(name or "")).strip() or str(name or "?")


def _display_name(bot, uid, stored, resolver=None) -> str:
    """Tên hiển thị: script chạy ngoài bot chỉ lưu ID -> nếu tên lưu sẵn là dãy số thì tra tên thật
    từ cache Discord lúc hiển thị (không sửa dữ liệu đã lưu). Không tra được thì giữ nguyên."""
    stored = str(stored or "")
    if resolver is not None and uid is not None and (stored.isdigit() or not stored):
        try:
            got = resolver(int(uid))
        except Exception:
            got = None
        if got:
            return str(got)[:40]
    if bot is not None and uid is not None and (stored.isdigit() or not stored):
        getter = getattr(bot, "get_user", None)
        try:
            u = getter(int(uid)) if callable(getter) else None
        except (TypeError, ValueError):
            u = None
        if u is not None:
            return str(getattr(u, "display_name", None) or getattr(u, "name", None) or stored)[:40]
    return stored


def merge_entries(entries: list[dict]) -> list[dict]:
    """Gộp các mục 'thức tỉnh nguyên tố' của CÙNG 1 người, CÙNG thời điểm, CÙNG cờ 'đầu tiên' thành 1 mục
    (giữ chỗ của mục đầu nhóm). Chỉ gộp khi hiển thị, không đụng dữ liệu lưu."""
    out: list[dict] = []
    slot: dict[tuple, dict] = {}
    for e in entries:
        if e.get("kind") != "magic_awaken" or e.get("summary"):
            out.append(e)
            continue
        k = (e.get("uid"), e.get("t"), bool(e.get("first")), bool(e.get("undated")), e.get("who_title"))
        if k in slot:
            for x in e.get("elements") or []:
                if x not in slot[k]["elements"]:
                    slot[k]["elements"].append(x)
            continue
        c = dict(e, elements=list(e.get("elements") or []))
        slot[k] = c
        out.append(c)
    return out


def entry_line(e: dict, bot=None, name_of=None) -> str:
    """name_of(uid) -> tên hiển thị hoặc None (không tra được) — tuỳ chọn, vd tra theo thành viên server."""
    wd = world_day(bot, e["t"]) if (bot is not None and e.get("t") is not None) else e.get("wd", 0.0)
    date = format_date(wd)
    if e.get("undated"):
        date = f"Trước {date}"
    name_b = f"**{_display_name(bot, e.get('uid'), e.get('name'), name_of)}**"
    wt = e.get("who_title")
    who = f"**{wt}** {name_b}" if wt else name_b           # "ai đó" luôn kèm danh hiệu nếu có
    cls = CLASS_LABELS.get(e.get("ck") or "", "")
    via = f" bằng **{cls}**" if cls else ""
    title = f"**{e['title']}**" if e.get("title") else ""
    ad = e.get("age_days")
    if ad is None and e.get("age") is not None:      # mục kiểu cũ (tuổi tính theo năm)
        ad = float(e["age"]) * DAYS_PER_YEAR
    age = format_age(ad)
    kind = e.get("kind")
    first = bool(e.get("first"))
    at = f" lúc **{age}**" if (ad is not None and not e.get("undated")) else ""
    tail = ""
    if e.get("est") and not e.get("undated"):
        tail = " *(thời điểm ước tính)*"
    elif e.get("retro") and not e.get("est"):
        tail = " *(ghi nhận bổ sung)*"
    elif e.get("undated"):
        tail = " *(ghi nhận bổ sung, không rõ ngày)*"

    if kind == "promote":
        verb = "lên ngôi" if (e.get("stage") or 0) >= 7 else "đạt danh hiệu"
        s = f"{name_b} lúc **{age}** {verb} {title}{via}." + tail
    elif kind == "lose_throne":
        s = f"{name_b} {e.get('note') or 'mất ngôi'}, rời ngai {title}."
    elif kind == "death":
        t_txt = title or (f"**{wt}**" if wt else "")
        cause = e.get("cause") or {}
        why = {"injury": " vì chấn thương", "mana_taint": " vì bệnh Ma Thạch",
                "starvation": " vì đói khát", "dungeon": " khi tử trận trong Hầm Ngục", "duel": " trong Đấu Ma Pháp"}.get(cause.get("cause"), "")
        s = f"{t_txt} {name_b} đã qua đời ở **{age}**{why}.".strip() + tail
    elif kind == "rebirth":
        t_txt = title or (f"**{wt}**" if wt else "")
        s = f"{t_txt} {name_b} hồi sinh — được sinh ra lại, tuổi đời tính lại từ **{START_AGE_YEARS} tuổi**.".strip()
    elif kind == "tower":
        n = e.get("floor")
        s = (f"{who}{at} là **người đầu tiên** chinh phục tầng **{n}** Tháp Zenith." if first
             else f"{who}{at} chinh phục tầng **{n}** Tháp Zenith.") + tail
    elif kind == "guild_rank":
        r = f"**{rank_label(e.get('rank'))}**"
        if wt and wt.startswith("Mạo Hiểm Giả Hạng"):      # danh hiệu chính là hạng Hội -> khỏi lặp
            who = name_b
        s = (f"{who}{at} là **người đầu tiên** đạt hạng {r} Hội Mạo Hiểm Giả." if first
             else f"{who}{at} thăng lên hạng {r} Hội Mạo Hiểm Giả.") + tail
    elif kind == "magic_awaken":
        els = ", ".join(f"**{element_label(x)}**" for x in (e.get("elements") or []))
        if e.get("summary"):
            s = f"{who} đã thức tỉnh {len(e.get('elements') or [])} nguyên tố ma pháp: {els}." + tail
        else:
            s = (f"{who}{at} là **người đầu tiên** thức tỉnh nguyên tố {els}." if first
                 else f"{who}{at} thức tỉnh nguyên tố {els}.") + tail
    elif kind == "magic_prof":
        sk = f" (nhờ **{skill_label(e.get('skill'))}**)" if e.get("skill") else ""
        s = (f"{who}{at} là **người đầu tiên** đạt Thông Thạo Ma Pháp **Lv {e.get('level')}**{sk}." if first
             else f"{who}{at} đạt Thông Thạo Ma Pháp **Lv {e.get('level')}**{sk}.") + tail
    elif kind == "gear_drop":
        gk = GEAR_KIND_LABELS.get(e.get("gkind"), "Trang Bị")
        tr = TIER_LABELS.get(e.get("tier"), "")
        first_txt = " — lần đầu món này xuất hiện trên server" if first else ""
        s = f"{who}{at} nhận được {gk} {tr} **{_plain_item(e.get('item'))}**{first_txt}." + tail
    elif kind == "duel_kill":
        vt = e.get("victim_title")
        vn = _display_name(bot, e.get("victim_uid"), e.get("victim_name"), name_of)
        victim = f"**{vt}** **{vn}**" if vt else f"**{vn}**"
        s = f"{who}{at} đã hạ gục {victim} trong Đấu Ma Pháp."
    else:
        s = f"{who}: {e.get('note', '')}"
    return f"• *{date}* — {s}"


def _sorted_entries(bot) -> list[dict]:
    """Theo thời gian tăng dần (cùng thời điểm thì theo thứ tự ghi); mục 'ngày không rõ' đứng trước mốc của nó."""
    return sorted(get_state(bot)["entries"], key=lambda e: (e.get("t") or 0.0, 0 if e.get("undated") else 1, e.get("id", 0)))


def recent(bot, limit: int = 40, uid: int | None = None) -> list[dict]:
    es = _sorted_entries(bot)
    if uid is not None:
        es = [e for e in es if e.get("uid") == uid or e.get("victim_uid") == uid]
    return list(reversed(merge_entries(es)))[:limit]


def chronicle_text(bot, limit: int = 40, uid: int | None = None, name_of=None) -> str:
    es = recent(bot, limit, uid)
    if not es:
        return "_(Chưa có sự kiện nào. Lịch sử sẽ được ghi tại đây.)_"
    return "\n".join(entry_line(e, bot, name_of) for e in es)
