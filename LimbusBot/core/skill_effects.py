"""core/skill_effects.py — executor THUẦN cho data/skill_effects.py (không import discord).

fire(trigger, ctx) chạy mọi hiệu ứng khớp mốc, trả về SkillMods (cộng vào Power của engine Clash)
và tự áp hiệu ứng lên trạng thái (Poise, status...). Engine chỉ cần gọi fire() ở đúng mốc.

ctx = {"id_key", "skill_name", "user": player dict, "target": entity dict, "coin": chỉ số xu (1-based, nếu có)}

Hành động hỗ trợ: coin_power | base_power | final_power | gain_poise | gain_status | inflict_status | stagger_threshold | gain_charge
  • gain_charge: {"do": "gain_charge", "amount": <Count>, "potency": <Potency, tuỳ chọn>} -> Charge của NGƯỜI DÙNG (status_effects mục 18)
  • gain_status/inflict_status với "next_turn": True (hoặc status power_up/power_down/damage_up) -> xếp hàng cho lượt SAU
    (status_effects mục 17), KHÔNG cộng thẳng vào số stack hiện tại.
  • stagger_threshold: {"who": "self"|"target", "amount": N} -> status["stagger_mod"] (core/coinflip.py::check_stagger_thresholds() đọc, xem shift_stagger()).
  • Mốc on_use còn tự cộng Power Up/Down đang hiệu lực của người dùng vào Coin Power.
"""
from dataclasses import dataclass, field

from core.status_effects import (
    ensure_status, queue_next_turn, coin_power_delta, shift_stagger, NEXT_TURN_STATUSES, gain_charge, gain_sink,
)

POISE_CAP = 10  # khớp models.POISE_MAX


@dataclass
class SkillMods:
    coin_power: int = 0
    base_power: int = 0
    final_power: int = 0
    logs: list[str] = field(default_factory=list)

    def merge(self, other: "SkillMods") -> None:
        self.coin_power += other.coin_power
        self.base_power += other.base_power
        self.final_power += other.final_power
        self.logs += other.logs


def _source(name: str, ctx: dict) -> int:
    user, target = ctx.get("user") or {}, ctx.get("target") or {}
    ts, us = ensure_status(target) if target else {}, ensure_status(user) if user else {}
    if name == "self_poise":
        return user.get("poise", 0)
    if name == "target_burn_bleed":
        return ts.get("burn", 0) + ts.get("bleed", 0)
    if name == "self_target_burn":
        return us.get("burn", 0) + ts.get("burn", 0)
    if name == "target_bleed_tremor":
        return ts.get("bleed", 0) + ts.get("tremor", 0)
    return ts.get(name, 0)


def _cond_ok(cond: dict | None, ctx: dict) -> bool:
    if not cond:
        return True
    if "self_poise_gte" in cond and (ctx.get("user") or {}).get("poise", 0) < cond["self_poise_gte"]:
        return False
    if "target_status_gte" in cond:
        name, n = cond["target_status_gte"]
        if _source(name, ctx) < n:
            return False
    if "coin" in cond and ctx.get("coin") != cond["coin"]:
        return False
    # "coin_cracked": False -> chỉ khi xu KHÔNG phải xu Unbreakable đã nứt ([On Hit without Cracking]);
    # True -> chỉ khi xu đã nứt. ctx["coin_cracked"] do nơi gọi điền (atk coin "fixed_power").
    if "coin_cracked" in cond and bool(ctx.get("coin_cracked", False)) != bool(cond["coin_cracked"]):
        return False
    if "coin_heads" in cond and bool(ctx.get("coin_heads", False)) != bool(cond["coin_heads"]):
        return False
    return True


def _amount(eff: dict, ctx: dict) -> int:
    if "per" in eff:
        src, step = eff["per"]
        n = _source(src, ctx) // step
        if "max" in eff:
            n = min(n, eff["max"])
        return n * eff.get("amount", 1)
    return eff.get("amount", 0)


_TAG = {"on_use": "On Use", "on_hit": "On Hit", "heads_hit": "Heads Hit",
        "clash_win": "Clash Win", "clash_lose": "Clash Lose"}
_LABEL = {"coin_power": "Coin Power", "base_power": "Base Power", "final_power": "Final Power"}
_NICE = {"power_up": "Power Up", "power_down": "Power Down", "damage_up": "Damage Up"}


def _log(trigger: str, ctx: dict, text: str) -> str:
    coin = f" Xu {ctx['coin']}:" if ctx.get("coin") else ""
    return f"[{_TAG.get(trigger, trigger)}]{coin} {text}"


def fire(trigger: str, ctx: dict, effects: list[dict]) -> SkillMods:
    mods = SkillMods()
    # Power Up/Down đang hiệu lực của người dùng: cộng vào Coin Power ngay lúc dựng profile (mốc on_use).
    if trigger == "on_use" and ctx.get("user"):
        d = coin_power_delta(ensure_status(ctx["user"]))
        if d:
            mods.coin_power += d
            mods.logs.append(_log(trigger, ctx, f"{'Power Up' if d > 0 else 'Power Down'} {d:+d} Coin Power"))
    for eff in effects:
        if eff.get("when") != trigger or not _cond_ok(eff.get("if"), ctx):
            continue
        n, do = _amount(eff, ctx), eff["do"]
        if n == 0:
            continue
        if do in ("coin_power", "base_power", "final_power"):
            setattr(mods, do, getattr(mods, do) + n)
            mods.logs.append(_log(trigger, ctx, f"{_LABEL[do]} {n:+d}"))
        elif do == "gain_poise":
            u = ctx["user"]
            u["poise"] = min(POISE_CAP, u.get("poise", 0) + n)
            mods.logs.append(_log(trigger, ctx, f"+{n} Poise"))
        elif do == "gain_charge":
            gain_charge(ensure_status(ctx["user"]), eff.get("potency", 0), n)
            mods.logs.append(_log(trigger, ctx, f"+{n} Charge Count" + (f", +{eff['potency']} Charge Potency" if eff.get("potency") else "")))
        elif do == "stagger_threshold":
            who = ctx["target"] if eff.get("who") == "target" else ctx["user"]
            shift_stagger(ensure_status(who), n)
            mods.logs.append(_log(trigger, ctx, f"Ngưỡng Stagger {'mục tiêu' if eff.get('who') == 'target' else 'bản thân'} {n:+d}"))
        elif do in ("gain_status", "inflict_status"):
            holder = ctx["user"] if do == "gain_status" else ctx["target"]
            st, name = ensure_status(holder), eff["status"]
            who_txt = "(bản thân)" if do == "gain_status" else "lên mục tiêu"
            if eff.get("next_turn") or name in NEXT_TURN_STATUSES:
                queue_next_turn(st, name, n)
                mods.logs.append(_log(trigger, ctx, f"{n} {_NICE.get(name, name.capitalize())} lượt sau {who_txt}"))
            elif name in ("sink", "sinking"):
                gain_sink(st, n)   # Potency n (+Count 1 nếu chưa có)
                verb = "+%d Sinking (bản thân)" % n if do == "gain_status" else "Gây %d Sinking lên mục tiêu" % n
                mods.logs.append(_log(trigger, ctx, verb))
            else:
                st[name] = st.get(name, 0) + n
                verb = "+%d %s (bản thân)" % (n, name.capitalize()) if do == "gain_status" else "Gây %d %s lên mục tiêu" % (n, name.capitalize())
                mods.logs.append(_log(trigger, ctx, verb))
    return mods


if __name__ == "__main__":
    from core.status_effects import promote_next_turn, damage_dealt_multiplier
    user, target = {"poise": 0}, {}
    eff = [{"when": "clash_win", "if": None, "do": "gain_status", "status": "power_up", "amount": 2, "next_turn": True},
           {"when": "clash_win", "if": None, "do": "inflict_status", "status": "power_down", "amount": 2, "next_turn": True},
           {"when": "clash_win", "if": None, "do": "stagger_threshold", "who": "self", "amount": -15}]
    m = fire("clash_win", {"user": user, "target": target}, eff)
    assert coin_power_delta(user["status"]) == 0 and user["status"]["next_pwr_up"] == 2 and target["status"]["next_pwr_down"] == 2
    promote_next_turn(user["status"]); promote_next_turn(target["status"])
    assert fire("on_use", {"user": user, "target": target}, []).coin_power == 2
    assert fire("on_use", {"user": target, "target": user}, []).coin_power == -2
    assert user["status"]["stagger_mod"] == -15
    print("core/skill_effects: đạt")