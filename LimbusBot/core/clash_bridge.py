"""core/clash_bridge.py

Lớp NỐI giữa core/clash_engine.py (thuần, theo wiki) và core/battle.py. Thuần Python,
không import discord/battle. Mục đích: battle.py chỉ gọi vài hàm ngắn ở đây thay vì
tự lắp profile/xu/sát thương rải rác.

Schema trả về của run_clash() GIỮ các key cũ mà battle.py đang đọc
(winner "a"|"b"|"draw", remaining_a/b, total_power_a/b) và thêm:
    "engine": "v2"       -> combat.py dựa vào đây để chọn bộ embed mới
    "rounds": [...]      -> schema VÒNG (khác hẳn schema cặp xu cũ)
    "clash_count", "cancelled", "slots", "profile_a/b" (dict tóm tắt cho UI)
"""
from __future__ import annotations

import random

from core.clash_engine import (
    COIN_NORMAL, COIN_UNBREAKABLE, CLASH_COUNT_DAMAGE_STEP,
    SkillProfile, profile_from_range, resolve_clash as _engine_resolve_clash,
    attack_coins, resist_modifier, win_probability, clash_power_range, damage_range,
    level_clash_bonus,
)

__all__ = [
    "engine_coin_types", "make_profile", "run_clash", "engine_attack",
    "rounds_text", "coin_row", "forecast_between", "resist_modifier", "defense_profile",
    "CLASH_COUNT_DAMAGE_STEP", "expand_reuse",
]


def engine_coin_types(types, n: int) -> list[str]:
    """Coin type tự chế của bot (counter/follow_up/lucky/aoe...) -> engine chỉ phân biệt
    Unbreakable với phần còn lại (hiệu ứng khác do battle.py xử lý riêng)."""
    out = [COIN_UNBREAKABLE if t == "unbreakable" else COIN_NORMAL for t in list(types or [])[:n]]
    out += [COIN_NORMAL] * (n - len(out))
    return out


try:  # Base/Coin Power thật theo từng Skill (data/skill_power.py) — thiếu file thì dùng số quy đổi.
    from data.skill_power import SKILL_POWER
except Exception:  # pragma: no cover
    SKILL_POWER = {}


def make_profile(name: str, dice: int, dmg_min: int, dmg_max: int, coin_types=None,
                 damage_type: str = "slash", offense_level: int | None = None) -> SkillProfile:
    dice = max(1, int(dice or 1))
    real = SKILL_POWER.get(name)
    if real:
        types = real[2] if len(real) > 2 and len(real[2]) == dice else coin_types
        return SkillProfile(
            name=name, base_power=int(real[0]), coin_power=int(real[1]),
            coin_types=engine_coin_types(types, dice), damage_type=damage_type,
            offense_level=offense_level,
        )
    return profile_from_range(
        name, dice, int(dmg_min), int(dmg_max),
        coin_types=engine_coin_types(coin_types, dice), damage_type=damage_type,
        offense_level=offense_level,
    )


def defense_profile(d: dict, damage_type: str = "slash") -> SkillProfile:
    """SkillProfile cho skill phòng thủ (data/defense_skills.py): Evade/Guard/Counter đều Clash như skill thường."""
    n = max(1, int(d.get("coins", 1)))
    return SkillProfile(
        name=d.get("name", "Defense"), base_power=int(d.get("base", 0)), coin_power=int(d.get("coin", 0)),
        coin_types=[COIN_NORMAL] * n, damage_type=damage_type,
    )


def _alive(slots_side) -> int:
    return sum(1 for s in slots_side if s["state"] == "alive")


def run_clash(pa: SkillProfile, pb: SkillProfile, sanity_a: int, sanity_b: int, *,
              power_bonus_a: int = 0, power_bonus_b: int = 0, tie_rule: str = "reroll",
              rng=None) -> dict:
    res = _engine_resolve_clash(pa, pb, sanity_a, sanity_b, power_bonus_a=power_bonus_a,
                                power_bonus_b=power_bonus_b, tie_rule=tie_rule, rng=rng)
    w = res["winner"]
    last = res["rounds"][-1] if res["rounds"] else None
    res["winner"] = w if w in ("a", "b") else "draw"
    res["engine"] = "v2"
    res["remaining_a"] = _alive(res["slots"]["a"])
    res["remaining_b"] = _alive(res["slots"]["b"])
    # Power vòng cuối của mỗi bên (dùng cho Stagger khi phá Block — thay total_power cũ).
    res["total_power_a"] = last["a"]["power"] if last else 0
    res["total_power_b"] = last["b"]["power"] if last else 0
    res["profile_a"] = _profile_summary(pa)
    res["profile_b"] = _profile_summary(pb)
    return res


def _profile_summary(p: SkillProfile) -> dict:
    return {"name": p.name, "base": p.base_power, "coin": p.coin_power,
            "coin_types": list(p.coin_types)}


def expand_reuse(specs: list, reuse) -> list:
    """[On Hit] Reuse this Coin (N times max): `reuse` = (số thứ tự xu 1-based, số lần dùng lại). Xu đó được tung thêm
    N lần ngay sau lần đầu (cùng loại, cùng chỉ số) — VD Furioso: xu 2 dùng lại tối đa 7 lần => 2 + 7 = 9 lần tung."""
    if not reuse:
        return list(specs)
    coin_no, times = reuse
    out = []
    for sp in specs:
        out.append(sp)
        if sp[0] == int(coin_no) - 1:
            out.extend([sp] * int(times))
    return out


def engine_attack(profile: SkillProfile, res: dict, side: str, sanity: int, *,
                  is_winner: bool, static: float, dynamic: float, rng=None, coin_hook=None, reuse=None) -> dict | None:
    """Pha đánh một chiều của `side` sau Clash. Winner: mọi xu còn sống (tung lại) + xu
    Unbreakable đã nứt (Coin Power cố định 1). Loser: chỉ xu nứt. Trả None nếu không có xu."""
    specs = []
    for idx, slot in enumerate(res["slots"][side]):
        if slot["state"] == "alive" and is_winner:
            specs.append((idx, slot["coin_type"], False))
        elif slot["state"] == "cracked":
            specs.append((idx, slot["coin_type"], True))
    if not specs:
        return None
    specs = expand_reuse(specs, reuse)
    return attack_coins(profile, specs, sanity, static=static, dynamic=dynamic, rng=rng, coin_hook=coin_hook)


def coin_row(flips: list[bool], coin_types: list[str], coin_indexes: list[int],
             total: int, *, broken_index: int | None = None, kept: bool = False) -> str:
    """Hàng xu cho embed: 🟡 ngửa, ⚫ sấp, 🔴 Unbreakable ngửa, 🟤 Unbreakable sấp; xu vừa
    vỡ thêm ❌ (xu Unbreakable chỉ nứt -> 💢). Xu đã mất từ trước hiện ▫️."""
    flip_by_idx = dict(zip(coin_indexes, flips))
    cells = []
    for i in range(total):
        if i not in flip_by_idx:
            cells.append("▫️")
            continue
        unb = i < len(coin_types) and coin_types[i] == COIN_UNBREAKABLE
        face = ("🔴" if flip_by_idx[i] else "🟤") if unb else ("🟡" if flip_by_idx[i] else "⚫")
        if broken_index == i:
            face += "💢" if kept else "❌"
        cells.append(face)
    return "".join(cells)


def rounds_text(res: dict, label_a: str = "A", label_b: str = "B", max_rounds: int = 6) -> str:
    """Tóm tắt dòng text cho log (gộp bớt nếu Clash dài)."""
    rounds = res.get("rounds") or []
    verdict = {"a": f"{label_a} ăn", "b": f"{label_b} ăn", "tie": "hoà, tung lại"}
    def one(r):
        return f"V{r['round']}: {label_a} {r['a']['power']} vs {label_b} {r['b']['power']} [{verdict[r['result']]}]"
    if len(rounds) <= max_rounds:
        return " | ".join(one(r) for r in rounds)
    head, tail = rounds[:3], rounds[-2:]
    skipped = len(rounds) - 5
    return " | ".join(one(r) for r in head) + f" | … (+{skipped} vòng) … | " + " | ".join(one(r) for r in tail)


def forecast_between(pa: SkillProfile, pb: SkillProfile, sanity_a: int, sanity_b: int,
                     power_bonus_a: int = 0, power_bonus_b: int = 0,
                     static_a: float = 0.0) -> dict:
    """Dữ liệu cho /nham: xác suất thắng vòng đầu + khoảng Power + khoảng sát thương."""
    w = win_probability(pa, pb, sanity_a, sanity_b, power_bonus_a, power_bonus_b)
    return {
        **w,
        "power_a": clash_power_range(pa, power_bonus_a),
        "power_b": clash_power_range(pb, power_bonus_b),
        "damage_a": damage_range(pa, static_a),
    }