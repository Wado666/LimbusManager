"""sword_plan.py — đề xuất GIÁO ÁN TỰ LUYỆN nhanh nhất lên Siêu Cấp (PURE PYTHON, không import discord).

Với 1 lưu phái Cấp 3 + thiên phú, tìm cách chia công sức mỗi buổi (effort_shares, khoá PILLARS_S3) sao cho
điều kiện CHẬM NHẤT xong sớm nhất. Các thanh tích song song cùng một buổi nên thời gian = max(các thanh):
    xp       : 3300 điểm, tốc độ phụ thuộc fit (log3 tích luỹ so với SCHOOL_IDEALS_S3)
    qtt      : kỳ vọng số buổi tới lúc bừng tỉnh (xác suất tăng tuyến tính từ vùng 70 -> 100)
    luu / phan_don : chỉ Thủy Thần, cần 100
Mô hình: giáo án GIỮ NGUYÊN mọi buổi (log tích luỹ -> emphasis = chính giáo án), độ chín thầy = 1, tự luyện
(mode_fit = 1 vì giọng tự viết khớp kiểu học). Hệ số lấy từ data nên đổi data là đề xuất tự đổi.
MỞ RỘNG MỌI CẤP (Cấp 1~5): recommend_stage()/next_effort() dùng cùng mô hình cho Cấp 1 (chỉ XP -> đúng hướng chuẩn),
Cấp 2 (XP + Bản Năng MPKK), Cấp 4 (XP + Lĩnh Ngộ QTT + Phá Khuôn — đủ 3 điều kiện Tranh Danh), Cấp 5 (XP; thêm Hợp Lưu + Dã Tính nếu Thiên Phú
đủ SAINT_BARS_MIN_TALENT). Mỗi thanh tính theo LƯỢNG CÒN THIẾU THẬT của cs (lượng tử 5%), không chỉ bật/tắt.
Cấp 3 giữ nguyên recommend()/next_focus(). next_effort(cs, talent, class_key) trả effort_shares dùng thẳng cho train_session.
Dùng: recommend("thuy_than", "binh_thuong") -> {"effort": {...}, "sessions": N, "bottleneck": "..."}
      train_session(..., effort=rec["effort"])   # đã chuẩn hoá tổng 1
"""
from __future__ import annotations
import itertools
import math
from functools import lru_cache
from data import sword_path as sp, sword_path_stage2 as s2, sword_path_stage3 as s3, sword_path_stage4 as s4
from data import sword_path_stage5 as s5
from data import sword_path_stage6 as s6

K = s3.PILLAR_KEYS_S3
LABEL = {"xp": "Điểm Cấp 3", "qtt": "Lĩnh Ngộ QTT", "luu": "Lưu", "phan_don": "Phản Đòn"}


def _speed(talent: str, fit: float) -> float:
    t = sp.TALENTS[talent]["mult"]
    eff = t if t < 1.0 else 1.0 + (t - 1.0) * (sp.TALENT_LEAK + (1.0 - sp.TALENT_LEAK) * fit)
    return eff * (sp.CURRICULUM_FLOOR + sp.CURRICULUM_SPAN * fit)


def _direction(e: dict, ideal: dict) -> float:
    a = 1.0 - 0.5 * sum(abs(e[k] - ideal[k]) for k in K)
    return max(0.0, min(1.0, (a - sp.DIRECTION_FLOOR) / (1.0 - sp.DIRECTION_FLOOR)))


def _expected_qtt_sessions(g: float, q0: float = 0.0) -> float:
    if g <= 0:
        return 1e9
    q, alive, total = max(0.0, float(q0)), 1.0, 0.0
    for _ in range(6000):
        if alive < 1e-4:
            break
        total += alive
        q = min(s4.QTT_INSTINCT_MAX, q + g)
        span = s4.QTT_AWAKEN_ZONE_END - s4.QTT_AWAKEN_ZONE_START
        alive *= 1.0 - max(0.0, min(1.0, (q - s4.QTT_AWAKEN_ZONE_START) / span))
    return total


def estimate(school: str, talent: str, effort: dict) -> dict:
    """Số buổi (ước tính) của từng điều kiện nếu giữ nguyên `effort` mọi buổi."""
    need = s4.SCHOOL_REQUIREMENTS.get(school, {"qtt": True})
    ideal = s3.SCHOOL_IDEALS_S3[school]
    fit = _direction(effort, ideal) * 1.0       # độ chín = 1 -> DEPTH_FLOOR + (1-DEPTH_FLOOR) = 1
    out = {"xp": sp.STAGE3_XP_REQUIRED / (sp.STAGE3_BASE_XP_PER_SESSION * _speed(talent, fit))}
    if need.get("qtt"):
        g = s4.qtt_instinct_gain(talent_key=talent, mode="self", effort_shares=effort, self_train=True)
        out["qtt"] = _expected_qtt_sessions(g)
    if need.get("luu_phan_don"):
        out["luu"] = s4.LUU_PHAN_DON_REQUIRED / s4.luu_gain(talent, effort)
        out["phan_don"] = s4.LUU_PHAN_DON_REQUIRED / s4.phan_don_gain(talent, effort)
    return out


def _grid(n: int):
    for c in itertools.product(range(n + 1), repeat=len(K) - 1):
        if sum(c) <= n:
            v = [*c, n - sum(c)]
            yield {k: x / n for k, x in zip(K, v)}


@lru_cache(maxsize=None)
def _search(school: str, talent: str) -> tuple:
    best = None
    for e in _grid(10):
        t = estimate(school, talent, e)
        worst = max(t.values())
        if best is None or worst < best[0]:
            best = (worst, tuple(e.items()), tuple(t.items()))
    return best


def recommend(school: str, talent: str = sp.DEFAULT_TALENT) -> dict:
    worst, e, t = _search(school, talent)
    even = estimate(school, talent, {k: 1 / len(K) for k in K})
    ideal = estimate(school, talent, s3.SCHOOL_IDEALS_S3[school])
    t = dict(t)
    return {"effort": dict(e), "sessions": round(worst), "per_bar": {k: round(v) for k, v in t.items()},
            "bottleneck": max(t, key=t.get), "even_sessions": round(max(even.values())),
            "ideal_sessions": round(max(ideal.values()))}


def _focus_when_xp_full(cs: dict, talent: str) -> str | None:
    """XP lưu phái đã đầy -> chỉ còn QTT (+ Lưu/Phản Đòn nếu Thủy Thần) cần tích. Chọn trụ cột khiến thanh
    CHẬM NHẤT còn lại xong sớm nhất nếu giữ nguyên trụ cột đó; tính lại mỗi buổi nên tự đổi trụ cột khi
    thanh chậm nhất đổi. Hết thanh cần tích (hoặc không cần) -> None, để next_focus dùng giáo án thường."""
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    need = s4.SCHOOL_REQUIREMENTS.get(school, {"qtt": True})
    req = s4.LUU_PHAN_DON_REQUIRED
    luu, pd = float(cs.get("luu_mastery", 0.0)), float(cs.get("phan_don_mastery", 0.0))
    q0 = float(cs.get("qtt_instinct", 0.0))
    want_qtt = bool(need.get("qtt")) and not cs.get("qtt_awakened")
    want_luu = bool(need.get("luu_phan_don")) and luu < req
    want_pd = bool(need.get("luu_phan_don")) and pd < req
    if not (want_qtt or want_luu or want_pd):
        return None
    best_key, best = None, None
    for k in K:                                   # thứ tự K cố định -> hoà thì lấy trụ cột đứng trước
        e = {x: (1.0 if x == k else 0.0) for x in K}
        t = []
        if want_qtt:
            g = s4.qtt_instinct_gain(talent_key=talent, mode="self", effort_shares=e, self_train=True)
            t.append(_expected_qtt_sessions(g, q0))
        if want_luu:
            t.append((req - luu) / s4.luu_gain(talent, e))
        if want_pd:
            t.append((req - pd) / s4.phan_don_gain(talent, e))
        key = (max(t), sum(t))
        if best_key is None or key < best_key:
            best_key, best = key, k
    return best


def next_focus(cs: dict, talent: str = sp.DEFAULT_TALENT, class_key: str | None = None) -> str:
    """Trụ cột nên dồn cho buổi KẾ TIẾP. UI tự luyện chỉ cho chọn 1 trụ cột/buổi, nên giáo án gợi ý được
    thực hiện bằng cách xoay vòng: chọn trụ cột đang thiếu nhất so với tỉ lệ mục tiêu trên log3 tích luỹ.
    (Mọi hệ số đều tuyến tính theo công sức và hướng đi tính trên log tích luỹ -> xoay vòng = chia đều tỉ lệ.)"""
    stage = int(cs.get("stage") or 3)
    if stage == 6:
        # Cấp 6 (Thánh Cấp): trụ cột THEO LƯU PHÁI (s6.PILLARS_S6), log6. Chưa có mô hình tối ưu -> xoay vòng theo hướng
        # đi chuẩn của lưu phái (cùng tinh thần Cấp 1/2/4/5). Trước đây rơi xuống nhánh Cấp 5 và trả khoá trụ cột Cấp 5 (sai).
        sk = cs.get("school") if cs.get("school") in s6.SCHOOL_IDEALS_S6 else sp.DEFAULT_SWORD_SCHOOL
        keys, ideal = list(s6.PILLARS_S6[sk]), s6.SCHOOL_IDEALS_S6[sk]
        log = cs.get("log6") or {}
        n = sum(float(v) for v in log.values())
        return max(keys, key=lambda k: ideal.get(k, 0.0) * (n + 1) - float(log.get(k, 0.0)))
    if stage != 3:
        # Cấp 1/2/4/5: trụ cột đang thiếu nhất so với tỉ lệ mục tiêu trên log tích luỹ của đúng Cấp (xoay vòng).
        target = next_effort(cs, talent, class_key) or {}
        keys, _i, log_key, _n, _b = _stage_data(stage if stage in (1, 2, 4, 5) else 5,
                                                cs.get("school") or sp.DEFAULT_SWORD_SCHOOL, class_key)
        log = cs.get(log_key) or {}
        n = sum(float(v) for v in log.values())
        return max(keys, key=lambda k: target.get(k, 0.0) * (n + 1) - float(log.get(k, 0.0)))
    if float(cs.get("xp", 0.0)) >= sp.STAGE3_XP_REQUIRED:
        focus = _focus_when_xp_full(cs, talent)
        if focus:
            return focus
    target = recommend(cs.get("school") or sp.DEFAULT_SWORD_SCHOOL, talent)["effort"]
    log = cs.get("log3") or {}
    n = sum(float(v) for v in log.values())
    return max(K, key=lambda k: target[k] * (n + 1) - float(log.get(k, 0.0)))


# ===================================================================
# MỌI CẤP (1, 2, 4, 5) — cùng mô hình: giáo án giữ nguyên mọi buổi, độ chín = 1, tự luyện (mode_fit = 1)
# Mỗi thanh còn cần được tính theo LƯỢNG CÒN THIẾU THẬT (xp còn lại, bản năng hiện có, Phá Khuôn còn lại...), lượng tử
# hoá theo 5% để cache theo tiến độ. Cấp 5 thêm Hợp Lưu + Dã Tính (điều kiện Thánh — BẢN NHÁP bên s5), chỉ khi Thiên Phú
# đủ SAINT_BARS_MIN_TALENT (dưới mức đó Thánh không thể đạt nên không tối ưu cho nó).
# ===================================================================
SAINT_BARS_MIN_TALENT = s5.SAINT_MIN_TALENT_MULT
_Q = 20                      # mỗi thanh chia 20 nấc (5%)
_INF = 1e9
_GATE = {2: (s2.AWAKEN_ZONE_START, s2.AWAKEN_ZONE_END, s2.INSTINCT_MAX),
         4: (s4.QTT_AWAKEN_ZONE_START, s4.QTT_AWAKEN_ZONE_END, s4.QTT_INSTINCT_MAX)}
_GATE_NAME = {2: "instinct", 4: "qtt"}


def _stage_data(stage: int, school: str, class_key: str | None):
    """(keys, ideal, log_key, xp_need, base_xp) của Cấp. class_key chỉ cần cho Cấp 1~2 (ideal theo trường phái kiếm)."""
    if stage == 1:
        ck = class_key if class_key in sp.SCHOOL_IDEAL else next(iter(sp.SCHOOL_IDEAL))
        return (sp.PILLAR_KEYS, sp.SCHOOL_IDEAL[ck], "log", float(sp.SWORD_PATH_STAGES[0]["xp_required"]),
                float(sp.STAGE1_BASE_XP_PER_SESSION))
    if stage == 2:
        ck = class_key if class_key in s2.SCHOOL_IDEAL_S2 else next(iter(s2.SCHOOL_IDEAL_S2))
        return (s2.PILLAR_KEYS_S2, s2.SCHOOL_IDEAL_S2[ck], "log2", float(sp.STAGE2_XP_REQUIRED),
                float(getattr(sp, "STAGE2_BASE_XP_PER_SESSION", sp.STAGE1_BASE_XP_PER_SESSION)))
    sk = school if school in s4.SCHOOL_IDEALS_S4 else sp.DEFAULT_SWORD_SCHOOL
    if stage == 4:
        return (s4.PILLAR_KEYS_S4, s4.SCHOOL_IDEALS_S4[sk], "log4", float(sp.STAGE4_XP_REQUIRED),
                float(sp.STAGE4_BASE_XP_PER_SESSION))
    sk = school if school in s5.SCHOOL_IDEALS_S5 else sp.DEFAULT_SWORD_SCHOOL
    return (s5.PILLAR_KEYS_S5, s5.SCHOOL_IDEALS_S5[sk], "log5", float(sp.STAGE5_XP_REQUIRED),
            float(sp.STAGE5_BASE_XP_PER_SESSION))


def _expected_roll_sessions(g: float, q0: float, zone_start: float, zone_end: float, qmax: float) -> float:
    """Kỳ vọng số buổi tới lúc bừng tỉnh khi thanh tăng g/buổi, xác suất tuyến tính từ zone_start -> zone_end."""
    if g <= 0:
        return _INF
    q, alive, total = max(0.0, float(q0)), 1.0, 0.0
    span = zone_end - zone_start
    if q < zone_start:                 # dưới vùng chín muồi xác suất = 0 -> nhảy thẳng, khỏi lặp từng buổi.
        k = int((zone_start - q) / g)
        total += k
        q += k * g
    for _ in range(6000):
        if alive < 1e-4:
            break
        total += alive
        q = min(qmax, q + g)
        alive *= 1.0 - max(0.0, min(1.0, (q - zone_start) / span))
    return total


@lru_cache(maxsize=65536)
def _roll_cached(g: float, q0: float, zs: float, ze: float, qmax: float) -> float:
    return _expected_roll_sessions(g, q0, zs, ze, qmax)


def _grid_keys(keys, n: int):
    for c in itertools.product(range(n + 1), repeat=len(keys) - 1):
        if sum(c) <= n:
            v = [*c, n - sum(c)]
            yield {k: x / n for k, x in zip(keys, v)}


@lru_cache(maxsize=None)
def _rate_table(stage: int, school: str, talent: str, class_key: str | None) -> tuple:
    """Tốc độ từng thanh (mỗi buổi) cho MỌI tổ hợp trên lưới 10% — không phụ thuộc tiến độ nên cache 1 lần/(Cấp, phái, phú)."""
    keys, ideal, _log, _xp_need, base_xp = _stage_data(stage, school, class_key)
    rows = []
    for e in _grid_keys(keys, 10):
        a = 1.0 - 0.5 * sum(abs(e.get(k, 0.0) - ideal.get(k, 0.0)) for k in keys)
        fit = max(0.0, min(1.0, (a - sp.DIRECTION_FLOOR) / (1.0 - sp.DIRECTION_FLOOR)))
        r = {"xp": base_xp * _speed(talent, fit)}
        if stage == 2:
            r["gate"] = s2.instinct_gain(talent_key=talent, mode="self", effort_shares=e, self_train=True)
        elif stage == 4:
            r["gate"] = s4.qtt_instinct_gain(talent_key=talent, mode="self", effort_shares=e, self_train=True)
            r["pk"] = s5.pha_khuon_gain(talent_key=talent, mode="self", effort_shares=e, ideal=ideal, stage=4,
                                        self_train=True)
        elif stage == 5:
            r["hl"] = s5.hop_luu_gain(talent_key=talent, effort_shares=e)
            # tăng RÒNG mỗi buổi (đã trừ phần tụt); đo ở giữa thang để không dính kẹp 0/100.
            r["dt"] = s5.da_tinh_after_session(50.0, mode="self", effort_shares=e, self_train=True) - 50.0
        rows.append((e, r))
    return tuple(rows)


def _ceil_q(frac: float) -> int:
    return max(0, min(_Q, math.ceil(frac * _Q - 1e-9)))


def _floor_q(frac: float) -> int:
    return max(0, min(_Q, int(frac * _Q + 1e-9)))


def _state_for(stage: int, cs: dict, talent: str) -> tuple:
    """Tiến độ THẬT của cs -> (xp_còn, gate_hiện_có, pk_còn, hl_còn, dt_hiện_có), mỗi số là nấc 0.._Q.
    còn = làm tròn LÊN (thận trọng); hiện_có = làm tròn XUỐNG; gate/dt = -1 nghĩa là KHÔNG theo dõi thanh đó.
    Khớp storage: xp, awakened/instinct, qtt_awakened/qtt_instinct, pha_khuon, hop_luu, da_tinh."""
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    xp_need = _stage_data(stage, school, None)[3]
    xp_l = _ceil_q(1.0 - float(cs.get("xp", 0.0)) / xp_need)
    gate_q, pk_l, hl_l, dt_q = -1, 0, 0, -1
    if stage == 2 and not cs.get("awakened"):
        gate_q = _floor_q(float(cs.get("instinct", 0.0)) / s2.INSTINCT_MAX)
    elif stage == 4:
        if not cs.get("qtt_awakened"):
            gate_q = _floor_q(float(cs.get("qtt_instinct", 0.0)) / s4.QTT_INSTINCT_MAX)
        pk_l = _ceil_q(1.0 - float(cs.get("pha_khuon", 0.0)) / s5.PHA_KHUON_REQUIRED)
    elif stage == 5 and sp.TALENTS[talent]["mult"] >= SAINT_BARS_MIN_TALENT:
        hl_l = _ceil_q(1.0 - float(cs.get("hop_luu", 0.0)) / s5.SAINT_MIN_HOP_LUU)
        cur = float(cs.get("da_tinh", 0.0))
        if cur < s5.SAINT_MIN_DA_TINH or xp_l > 0 or hl_l > 0:   # xong hết thì thôi, không bắt dồn Dã Tính nữa
            dt_q = _floor_q(cur / s5.DA_TINH_MAX)
    return (xp_l, gate_q, pk_l, hl_l, dt_q)


def _legacy_state(stage: int, flags: tuple) -> tuple:
    """flags kiểu cũ (want_xp, want_gate, want_pk) -> tiến độ 'bắt đầu từ 0' cho các thanh đang bật."""
    want_xp, want_gate, want_pk = flags
    return (_Q if want_xp else 0, 0 if (want_gate and stage in _GATE) else -1, _Q if (want_pk and stage == 4) else 0, 0, -1)


def _bar_times(stage: int, r: dict, st: tuple, xp_need: float) -> dict:
    xp_l, gate_q, pk_l, hl_l, dt_q = st
    t = {}
    if xp_l > 0:
        t["xp"] = xp_l / _Q * xp_need / r["xp"]
    if gate_q >= 0 and stage in _GATE:
        zs, ze, qm = _GATE[stage]
        t[_GATE_NAME[stage]] = _roll_cached(round(r["gate"], 9), gate_q / _Q * qm, zs, ze, qm)
    if pk_l > 0:
        t["pha_khuon"] = pk_l / _Q * s5.PHA_KHUON_REQUIRED / max(r["pk"], 1e-9)
    if hl_l > 0:
        t["hop_luu"] = hl_l / _Q * s5.HOP_LUU_MAX / max(r["hl"], 1e-9)
    if dt_q >= 0:
        # Dã Tính phải >= ngưỡng ở LÚC hoàn tất (nó tụt khi luyện hiền hoà) -> ràng buộc theo thanh chậm nhất còn lại.
        cur, net, need = dt_q / _Q * s5.DA_TINH_MAX, r["dt"], s5.SAINT_MIN_DA_TINH
        t_other = max(t.values(), default=0.0)
        if cur >= need:
            t["da_tinh"] = 0.0 if net >= 0 else (-net * 1e-2 if cur + net * t_other >= need else _INF)
        else:
            t["da_tinh"] = (need - cur) / net if net > 0 else _INF
    return t


@lru_cache(maxsize=None)
def _search_stage(stage: int, school: str, talent: str, class_key: str | None, st: tuple) -> tuple:
    keys, ideal, _log, xp_need, _base = _stage_data(stage, school, class_key)
    rows = [(e, _bar_times(stage, r, st, xp_need)) for e, r in _rate_table(stage, school, talent, class_key)]
    # thanh VÔ CỰC ở mọi hướng (không thể xong) bị bỏ khỏi bài toán, để không làm hỏng việc chọn cho thanh còn lại.
    dead = sorted({k for k in rows[0][1] if all(t.get(k, 0.0) >= _INF for _, t in rows)})
    best = None
    for e, t in rows:
        live = {k: v for k, v in t.items() if k not in dead}
        if not live:
            continue
        key = (max(live.values()), sum(live.values()))   # hoà thanh chậm nhất -> chọn hướng làm TỔNG nhanh hơn
        if best is None or key < best[0]:
            best = (key, tuple(e.items()), tuple(live.items()))
    if best is None:                                   # không còn thanh nào cần tích -> hướng chuẩn.
        return (0.0, tuple(ideal.items()), (), tuple(dead))
    return (best[0][0], best[1], best[2], tuple(dead))


def recommend_stage(stage: int, school: str | None, talent: str = sp.DEFAULT_TALENT, class_key: str | None = None,
                    flags: tuple = (True, True, True), cs: dict | None = None) -> dict:
    """Giáo án tối ưu cho Cấp 1/2/4/5 (Cấp 3 dùng recommend()). effort đã chuẩn hoá tổng 1.
    Có `cs` -> tính theo tiến độ thật; không có -> tính từ đầu với `flags` (want_xp, want_gate, want_pha_khuon)."""
    school = school or sp.DEFAULT_SWORD_SCHOOL
    st = _state_for(stage, cs, talent) if cs is not None else _legacy_state(stage, tuple(flags))
    ck = class_key if stage in (1, 2) else None        # Cấp 4/5 không phụ thuộc loại kiếm -> chung cache.
    worst, e, t, dead = _search_stage(stage, school, talent, ck, st)
    t = dict(t)
    return {"effort": dict(e), "sessions": round(worst), "per_bar": {k: round(v) for k, v in t.items()},
            "bottleneck": max(t, key=t.get) if t else None, "unreachable": list(dead)}


def next_effort(cs: dict, talent: str = sp.DEFAULT_TALENT, class_key: str | None = None) -> dict | None:
    """effort_shares gợi ý cho buổi KẾ TIẾP ở MỌI Cấp (dùng thẳng cho train_session(effort=...)); None nếu Cấp lạ.
    Cấp 3 = 1 trụ cột theo next_focus (giữ hành vi cũ); Cấp khác = nguyên vectơ tối ưu theo trạng thái thật."""
    stage = int(cs.get("stage") or 1)
    if stage == 3:
        return {next_focus(cs, talent): 1.0}
    if stage not in (1, 2, 4, 5):
        return None
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    return {k: v for k, v in recommend_stage(stage, school, talent, class_key, cs=cs)["effort"].items() if v > 0}


def format_plan(school: str, talent: str = sp.DEFAULT_TALENT) -> str:
    r = recommend(school, talent)
    rows = [f"{s3.PILLARS_S3[k]['name']:<18} {round(v * 100):>3}%" for k, v in r["effort"].items() if v > 0]
    bars = " · ".join(f"{LABEL[k]} ~{v}" for k, v in r["per_bar"].items())
    return ("**Giáo án gợi ý (tự luyện, xoay vòng theo tỉ lệ)**\n" + "\n".join(rows)
            + f"\n→ Ước tính ~{r['sessions']} buổi lên Siêu Cấp ({bars})."
            f"\nSo với chia đều: ~{r['even_sessions']} buổi.")


if __name__ == "__main__":
    for sc in ("thuy_than", "kiem_than", "bac_than"):
        for tl in ("binh_thuong", "kha"):
            print(sc, tl, recommend(sc, tl))
    print(format_plan("thuy_than", "binh_thuong"))
    for stg in (1, 2, 4, 5):
        for tl in ("binh_thuong", "thien_tai"):
            print(stg, tl, recommend_stage(stg, "bac_than", tl, "katana"))
