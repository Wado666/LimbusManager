"""core/slot_planner.py

Lập kế hoạch NHẮM Ô cho nút 🎯 Win Rate của bảng nháp (cogs/combat.py::AutoPlanView). Thuần Python, KHÔNG import discord/battle
-> test riêng được: `python core/slot_planner.py`.

Win Rate không chỉ là "mỗi Ô tự chọn skill đẹp nhất" mà là xếp THẾ TRẬN sao cho:
  1. Mỗi đòn Quái nhắm vào bạn đều có người đỡ: Ô bị nhắm Clash trả đòn NHANH NHẤT nhắm nó (đúng luật `tự ghép` của engine).
  2. Các đòn THỪA (cùng nhắm 1 Ô, hoặc nhắm Ô đã bận) được một Ô KHÁC NHANH HƠN HẲN "chặn hộ" (slot_phase.can_intercept:
     Speed lớn hơn, bằng nhau thì không chặn) -> đòn bị kéo sang Clash thay vì đánh thẳng vào bạn.
  3. Ô nào thắng Clash cao nhất thì được giao đòn khó nhất; đòn mà không Ô nào chặn được tử tế (xác suất < min_cover) thì bỏ,
     để Ô đó đi đánh thay vì Clash vô ích.
Chỉ trả về MỤC TIÊU cho các Ô cần Clash/chặn; skill của từng Ô vẫn do vòng chọn skill của bảng nháp quyết định.
"""
from __future__ import annotations

from typing import Callable, Iterable

COVER_MIN = 0.30   # Ô chặn hộ phải có >= 30% thắng Clash mới đáng chặn (thấp hơn: để Ô đó đi đánh)


def can_intercept(speed_fast, speed_slow) -> bool:
    """Giống slot_phase.can_intercept: nhanh HƠN HẲN mới chặn được (bằng nhau không)."""
    return speed_fast is not None and speed_slow is not None and speed_fast > speed_slow


def classify(my_k: int, my_speed, offensive: bool, targets_me: bool, target_slot, enemy_speed, has_target: bool = True) -> str:
    """So tốc Ô của bạn với Ô Quái: "clash" (nó nhắm đúng Ô này) | "intercept" (nó đánh Ô khác và bạn NHANH HƠN HẲN -> chặn hộ được)
    | "too_slow" (nó đánh Ô khác nhưng bạn chậm hơn/bằng -> KHÔNG chặn được, chỉ đánh một chiều) | "free" (nó không đánh ai: Block/Evade...)."""
    if not offensive or not has_target:
        return "free"
    if targets_me and target_slot == my_k:
        return "clash"
    return "intercept" if can_intercept(my_speed, enemy_speed) else "too_slow"


def plan_win_targets(
    free_slots: Iterable[int],
    speeds: dict[int, int],
    attackers: dict[int, list[tuple]],
    claimed: set[tuple],
    fixed: set[int],
    best_win: Callable[[int, int, int], float],
    min_cover: float = COVER_MIN,
    report: list | None = None,
) -> dict[int, tuple]:
    """Trả {Ô của bạn: (eid, ô_quái, vai_trò)}; vai_trò = "clash" (Ô bị nhắm đỡ đòn nhanh nhất) | "cover" (chặn hộ).

    free_slots : Ô còn trống để xếp (0-based).
    speeds     : Speed từng Ô của bạn.
    attackers  : {Ô_bị_nhắm: [(speed_quái, eid, ô_quái), ...]} nhanh nhất trước (game._find_attackers).
    claimed    : {(eid, ô_quái)} đã có Ô của bạn nhắm rõ ràng — coi như đã có người đỡ.
    fixed      : Ô đã bị bạn nhắm tay (giữ nguyên, không đụng).
    best_win   : best_win(k, eid, ô_quái) = xác suất thắng Clash TỐT NHẤT của Ô k vs Ô quái đó (mọi skill dùng được).
    report     : nếu truyền list, các đòn KHÔNG ai chặn nổi (không Ô nào nhanh hơn, hoặc thắng < min_cover) được thêm vào dạng
                 (speed_quái, eid, ô_quái, lý_do) với lý_do = "no_faster" | "low_win".
    """
    slots = list(free_slots)
    plan: dict[int, tuple] = {}
    used = set(fixed)
    need_cover: list[tuple] = []   # (speed_quái, eid, ô_quái)

    # (1) Ô bị nhắm đỡ đòn nhanh nhất nhắm nó; các đòn còn lại cần người chặn hộ.
    for t in slots:
        att = [a for a in attackers.get(t, []) if (a[1], a[2]) not in claimed]
        if not att:
            continue
        if t in used:           # Ô đó đã bị nhắm tay đi chỗ khác -> mọi đòn nhắm nó đều cần chặn hộ
            need_cover.extend(att)
            continue
        _, eid, j = att[0]
        plan[t] = (eid, j, "clash")
        used.add(t)
        need_cover.extend(att[1:])

    # (2) Chặn hộ: đòn nhanh nhất trước (ít Ô chặn nổi nhất nên xử lý trước).
    need_cover.sort(key=lambda a: (-a[0], a[1], a[2]))
    for spd_e, eid, j in need_cover:
        best_k, best_key = None, None
        faster = [k for k in slots if k not in used and can_intercept(speeds.get(k), spd_e)]
        for k in faster:
            w = best_win(k, eid, j)
            if w < min_cover:
                continue
            key = (w, -(speeds.get(k) or 0), -k)   # thắng cao nhất; hoà thì dùng Ô chậm hơn (giữ Ô nhanh cho đòn nhanh hơn)
            if best_key is None or key > best_key:
                best_k, best_key = k, key
        if best_k is not None:
            plan[best_k] = (eid, j, "cover")
            used.add(best_k)
        elif report is not None:
            report.append((spd_e, eid, j, "low_win" if faster else "no_faster"))
    return plan


if __name__ == "__main__":
    # Cảnh trong ảnh: 9 Ô, Ô 1 bị 2 Ô Quái nhắm (spd 5 và spd 4). Ô 1 spd 7 đỡ đòn nhanh nhất; spd 4 cần chặn hộ.
    sp = {0: 7, 1: 4, 2: 5, 3: 4, 4: 4, 5: 4, 6: 7, 7: 7, 8: 4}
    att = {0: [(5, 2, 1), (4, 2, 2)]}
    win = lambda k, eid, j: 0.9 if k == 6 else 0.6
    p = plan_win_targets(range(9), sp, att, set(), set(), win)
    assert p[0] == (2, 1, "clash")                       # Ô 1 Clash Q2.Ô2 (nhanh nhất)
    covers = {k: v for k, v in p.items() if v[2] == "cover"}
    assert covers == {6: (2, 2, "cover")}                # Ô 7 (spd 7 > 4, thắng cao nhất) chặn hộ Q2.Ô3
    assert all(sp[k] > 4 for k in covers)                # Ô spd 4 không bao giờ chặn đòn spd 4

    # Không ai nhanh hơn -> không chặn được
    assert plan_win_targets(range(3), {0: 4, 1: 4, 2: 4}, {0: [(5, 1, 0), (4, 1, 1)]}, set(), set(), win) == {0: (1, 0, "clash")}
    # Thắng quá thấp -> bỏ chặn
    low = lambda k, eid, j: 0.1
    assert plan_win_targets(range(3), {0: 4, 1: 7, 2: 7}, {0: [(5, 1, 0), (4, 1, 1)]}, set(), set(), low) == {0: (1, 0, "clash")}
    # Đã có Ô nhắm tay vào đòn đó -> không xếp lại
    assert plan_win_targets(range(3), {0: 4, 1: 7, 2: 7}, {0: [(5, 1, 0), (4, 1, 1)]}, {(1, 1)}, {1}, win) == {0: (1, 0, "clash")}
    # Ô bị nhắm đã bị nhắm tay đi chỗ khác -> mọi đòn nhắm nó cần chặn hộ
    r = plan_win_targets(range(3), {0: 4, 1: 7, 2: 6}, {0: [(5, 1, 0)]}, set(), {0}, win)
    assert r == {2: (1, 0, "cover")}                      # hoà xác suất -> dùng Ô chậm hơn đủ chặn (Ô 3 spd 6 > 5)
    # Hai đòn cần chặn, hai Ô nhanh: mỗi Ô một đòn
    r = plan_win_targets(range(4), {0: 3, 1: 8, 2: 7, 3: 3}, {0: [(6, 1, 0), (5, 1, 1), (4, 1, 2)]}, set(), set(), lambda k, e, j: 0.5)
    assert r[0] == (1, 0, "clash") and {r[1][1], r[2][1]} == {1, 2} and len(r) == 3
    # classify: so tốc
    assert classify(0, 7, True, False, 2, 4) == "intercept"          # nhanh hơn hẳn -> chặn hộ
    assert classify(0, 4, True, False, 2, 4) == "too_slow"           # bằng tốc -> không chặn được
    assert classify(0, 3, True, False, 2, 5) == "too_slow"           # chậm hơn -> không chặn được
    assert classify(2, 3, True, True, 2, 9) == "clash"               # nó nhắm đúng Ô này: Clash bất kể tốc
    assert classify(0, 9, False, False, None, 4) == "free" and classify(0, 9, True, False, None, 4, has_target=False) == "free"
    # report: đòn không ai chặn nổi
    rep = []
    plan_win_targets(range(3), {0: 4, 1: 4, 2: 4}, {0: [(5, 1, 0), (4, 1, 1)]}, set(), set(), win, report=rep)
    assert rep == [(4, 1, 1, "no_faster")]
    rep = []
    plan_win_targets(range(3), {0: 4, 1: 7, 2: 7}, {0: [(5, 1, 0), (4, 1, 1)]}, set(), set(), low, report=rep)
    assert rep == [(4, 1, 1, "low_win")]
    print("slot_planner: đạt")
