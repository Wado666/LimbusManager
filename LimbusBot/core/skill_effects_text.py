"""core/skill_effects_text.py

Mô tả hiệu ứng skill (data/skill_effects.py) thành dòng chữ tiếng Việt cho /nham — KHÔNG chạy hiệu ứng,
KHÔNG tung xu, chỉ đọc bảng dữ liệu. Thuần Python.
"""
from __future__ import annotations

_TRIGGER = {
    "on_use": "[On Use]", "on_hit": "[On Hit]", "heads_hit": "[Heads Hit]", "clash_win": "[Clash Win]",
    "clash_lose": "[Clash Lose]", "on_crit": "[On Crit]", "on_evade": "[On Evade]",
    "on_kill": "[On Kill]", "skill_end": "[Skill End]",
}
_ORDER = list(_TRIGGER)
_STATUS = {"burn": "Burn", "bleed": "Bleed", "tremor": "Tremor", "rupture": "Rupture", "sink": "Sinking",
           "poise": "Poise", "sinking": "Sinking", "sink_count": "Sinking Count"}
_SOURCE = {
    "self_poise": "Poise của người dùng", "target_burn_bleed": "(Burn + Bleed) của mục tiêu",
    "target_bleed_tremor": "(Bleed + Tremor) của mục tiêu", "self_target_burn": "(Burn người dùng + mục tiêu)",
}


def _st(name: str) -> str:
    return _STATUS.get(name, name.capitalize())


def _cond(c) -> str:
    if not c:
        return ""
    parts = []
    if "coin" in c:
        parts.append(f"Xu {c['coin']}")
    if c.get("coin_cracked") is False:
        parts.append("xu chưa nứt")
    if c.get("coin_heads"):
        parts.append("xu ngửa")
    if "self_poise_gte" in c:
        parts.append(f"người dùng có {c['self_poise_gte']}+ Poise")
    if "target_status_gte" in c:
        name, n = c["target_status_gte"]
        parts.append(f"mục tiêu có {n}+ {_st(name)}")
    return ", ".join(parts)


def _action(e: dict) -> str:
    do = e.get("do")
    amt = e.get("amount")
    per = e.get("per")
    label = {"coin_power": "Coin Power", "base_power": "Base Power", "final_power": "Final Power"}.get(do)
    if label:
        if per:
            src, n = per
            mx = f" (tối đa {e['max']})" if e.get("max") else ""
            return f"{label} +1 mỗi {n} {_SOURCE.get(src, _st(src))}{mx}"
        return f"{label} {amt:+d}" if isinstance(amt, int) else label
    if do == "inflict_status":
        return f"gây {amt} {_st(e.get('status', '?'))} lên mục tiêu"
    if do == "gain_status":
        return f"nhận {amt} {_st(e.get('status', '?'))}"
    if do == "gain_poise":
        return f"nhận {amt} Poise"
    if do == "gain_charge":
        return f"nhận {amt} Charge Count" + (f" và {e['potency']} Charge Potency" if e.get("potency") else "")
    return str(do)


def describe_effects(effects: list[dict] | None, triggers: tuple[str, ...] | None = None) -> list[str]:
    """Danh sách dòng mô tả, sắp theo mốc. VD '[On Hit] Xu 2: gây 2 Burn lên mục tiêu'."""
    out = []
    for e in sorted(effects or [], key=lambda x: _ORDER.index(x.get("when")) if x.get("when") in _ORDER else 99):
        w = e.get("when")
        if triggers and w not in triggers:
            continue
        cond = _cond(e.get("if"))
        out.append(f"{_TRIGGER.get(w, w)} {cond + ': ' if cond else ''}{_action(e)}")
    return out


if __name__ == "__main__":
    fx = [
        {"when": "on_use", "if": {"self_poise_gte": 6}, "do": "coin_power", "amount": 1},
        {"when": "on_use", "if": None, "do": "final_power", "per": ("target_burn_bleed", 6), "max": 2},
        {"when": "on_hit", "if": {"coin": 3, "coin_cracked": False}, "do": "inflict_status", "status": "burn", "amount": 3},
        {"when": "clash_win", "if": None, "do": "inflict_status", "status": "sink", "amount": 3},
    ]
    for l in describe_effects(fx):
        print(l)