"""core/clash_engine.py

Engine Clash/Coin theo cơ chế Limbus Company (limbuscompany.wiki.gg: Battles, Damage
Formula, Offense Level & Defense Level, Trait Keywords). MODULE THUẦN PYTHON — không
import discord, không import core/battle.py hay core/dungeon_battle.py, không phụ thuộc
data/ — dùng được từ cả 2 engine và test được riêng (chạy `python core/clash_engine.py`).

===================================================================
LUẬT ĐÃ CÀI (nguồn wiki.gg)
===================================================================
1. Xu NGỬA/SẤP theo Sanity: P(ngửa) = 50% + SP (%), SP trong [-45, 45] -> 5%..95%.
2. Final Power của skill = Base Power + Coin Power x (số xu NGỬA) (+ các bonus).
3. CLASH LÀ VÒNG LẶP: mỗi vòng CẢ 2 bên tung lại TOÀN BỘ xu còn sống, so Final Power;
   bên thấp hơn bị vỡ 1 xu; còn xu thì sang vòng mới. Một bên hết xu -> Clash dừng, bên
   kia chuyển sang pha ĐÁNH MỘT CHIỀU bằng các xu còn lại (tung xu lại từ đầu).
4. Unbreakable Coin: không vỡ khi thua (chỉ "nứt", không còn tính vào Power các vòng
   sau); sau Clash vẫn đánh với Coin Power cố định = 1.
5. Chênh Offense Level: bên cao hơn được +1 Clash Power mỗi 3 level (làm tròn xuống).
6. Sát thương TỪNG XU = Coin Roll x (1 + static) x (1 + dynamic), làm tròn xuống,
   tối thiểu 1 và không dưới 5% Coin Roll. static = kháng Sin + kháng loại sát thương
   (hoặc Stagger) + (Off-Def)/(|Off-Def|+25) + crit + 0.03 x số vòng Clash.
   Kháng >= 1: cộng (x-1); 0 <= kháng < 1: cộng (x-1)/2; kháng < 0: -0.5.
7. Dự báo Clash = XÁC SUẤT thắng vòng tung xu đầu tiên: <10% Hopeless, 10-40%
   Struggling, 40-60% Neutral, 60-90% Favored, >90% Dominating.
8. Vòng Clash thứ 99 -> Clash bị huỷ, cả 2 skill không được dùng.

===================================================================
GIẢ ĐỊNH (wiki không nói rõ — chỉnh ở hằng số/tham số bên dưới)
===================================================================
A1. Hoà Power trong 1 vòng: mặc định "reroll" (không ai mất xu, tung lại). Có thể
    đổi sang "both_break" qua tham số tie_rule.
A2. Xu vỡ theo thứ tự TỪ ĐẦU ĐẾN CUỐI (nguồn cộng đồng, không phải wiki).
A3. Xu Unbreakable đã nứt của bên THẮNG cũng bắn ở pha một chiều với Coin Power cố
    định 1 (giống bên thua).
A4. Final Power từng xu ở pha đánh CỘNG DỒN: xu thứ i = Base + Coin Power x (số ngửa
    từ xu 1 tới xu i). Đặt CUMULATIVE_COIN_POWER = False để mỗi xu độc lập.
A5. Xu Unbreakable thua vẫn dùng Base Power (UNBREAKABLE_LOSS_USES_BASE = True).
A6. Mỗi vòng (kể cả hoà) tính 1 Clash Count cho hệ số +3% sát thương.
A7. Quy đổi tạm dữ liệu cũ "N Dice, min-max DMG": Base Power = min,
    Coin Power = (max - min) / N (xem profile_from_range()). Thay bằng số thật của
    wiki khi có (nhớ nhân x10 nếu giữ house rule ngày trước).

Chưa làm: Evade/Guard/Counter trong Clash (cần đọc kỹ trang Skills), Critical (Poise),
hiệu ứng [On Hit]/[Heads Hit]... — engine chỉ trả đủ dữ liệu từng xu để nơi gọi gắn.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

# ---------------------------------------------------------------
# HẰNG SỐ
# ---------------------------------------------------------------
SANITY_MIN, SANITY_MAX = -45, 45
HEADS_CHANCE_MIN, HEADS_CHANCE_MAX = 0.05, 0.95
MAX_CLASH_ROUNDS = 99
CLASH_COUNT_DAMAGE_STEP = 0.03
LEVELS_PER_CLASH_POWER = 3
MIN_DAMAGE_FRACTION = 0.05
UNBREAKABLE_LOSS_COIN_POWER = 1
UNBREAKABLE_LOSS_USES_BASE = True      # A5
CUMULATIVE_COIN_POWER = True           # A4
BREAK_ORDER_FIRST_TO_LAST = True       # A2

COIN_NORMAL = "normal"
COIN_UNBREAKABLE = "unbreakable"

FORECAST_THRESHOLDS: list[tuple[float, str]] = [
    (0.90, "Dominating"),
    (0.60, "Favored"),
    (0.40, "Neutral"),
    (0.10, "Struggling"),
    (0.00, "Hopeless"),
]


# ---------------------------------------------------------------
# 1. XU NGỬA / SẤP
# ---------------------------------------------------------------
def heads_chance(sanity: int) -> float:
    """P(ngửa) = 0.5 + SP/100, SP kẹp [-45, 45] -> [0.05, 0.95]."""
    sp = max(SANITY_MIN, min(SANITY_MAX, sanity))
    return max(HEADS_CHANCE_MIN, min(HEADS_CHANCE_MAX, 0.5 + sp / 100))


def flip_coins(count: int, sanity: int, rng=None) -> list[bool]:
    """`count` lần tung xu độc lập, True = ngửa."""
    rng = rng or random
    p = heads_chance(sanity)
    return [rng.random() < p for _ in range(max(0, count))]


# ---------------------------------------------------------------
# 2. HỒ SƠ SKILL
# ---------------------------------------------------------------
@dataclass
class SkillProfile:
    """Dữ liệu tối thiểu để engine chạy 1 skill. Số xu = len(coin_types)."""
    name: str
    base_power: int
    coin_power: int
    coin_types: list[str]
    offense_level: int | None = None   # None -> bỏ qua mọi hiệu ứng Level
    damage_type: str = "slash"
    sin: str | None = None
    clash_power_bonus: int = 0         # buff Clash Power (Power Up...) đã gộp sẵn
    paralyzed: int = 0                 # Paralyze (wiki): Power của X xu ĐẦU (theo chỉ số) bị cố định = 0 trong lượt này
    cracked_base_penalty: int = 0      # [Before Attack] Base Power -N cho mỗi xu ĐÃ NỨT của chính bên này (VD QoH Corrosion: 12)
    cracked_base_penalty_cap: int = 0  # trần tổng giảm (VD 24); 0 = không giới hạn
    coin_power_extra: dict = field(default_factory=dict)   # {chỉ số xu 0-based: +Coin Power riêng xu đó} (VD Don 3-2 xu 4); chỉ tính khi xu ngửa

    def __post_init__(self):
        if not self.coin_types:
            self.coin_types = [COIN_NORMAL]

    @property
    def n_coins(self) -> int:
        return len(self.coin_types)


def profile_from_range(name: str, dice: int, dmg_min: int, dmg_max: int,
                       coin_types: list[str] | None = None, damage_type: str = "slash",
                       sin: str | None = None, offense_level: int | None = None) -> SkillProfile:
    """Quy đổi TẠM dữ liệu cũ (A7): Base = min, Coin Power = (max-min)/dice. Với
    CUMULATIVE_COIN_POWER, xu cuối ngửa hết ra đúng ~max."""
    dice = max(1, dice)
    lo, hi = min(dmg_min, dmg_max), max(dmg_min, dmg_max)
    types = list(coin_types or [])[:dice]
    types += [COIN_NORMAL] * (dice - len(types))
    return SkillProfile(
        name=name, base_power=lo, coin_power=round((hi - lo) / dice),
        coin_types=types, offense_level=offense_level, damage_type=damage_type, sin=sin,
    )


def profile_from_skill(skill, offense_level: int | None = None, sin: str | None = None) -> SkillProfile:
    """Dựng SkillProfile từ core.models.Skill (name, dice, dmg_min, dmg_max,
    coin_types, damage_type)."""
    return profile_from_range(
        skill.name, skill.dice, skill.dmg_min, skill.dmg_max,
        coin_types=getattr(skill, "coin_types", None),
        damage_type=getattr(skill, "damage_type", "slash"),
        sin=sin, offense_level=offense_level,
    )


# ---------------------------------------------------------------
# 3. SÁT THƯƠNG: STATIC MODIFIER + DAMAGE PER COIN
# ---------------------------------------------------------------
def resist_modifier(value: float) -> float:
    """Kháng (x0..x2) -> modifier cộng vào static. >=1: x-1; [0,1): (x-1)/2; <0: -0.5."""
    if value < 0:
        return -0.5
    if value < 1:
        return (value - 1) / 2
    return value - 1


def level_damage_modifier(offense_level: int | None, defense_level: int | None) -> float:
    """(Off - Def) / (|Off - Def| + 25). Thiếu 1 trong 2 -> 0."""
    if offense_level is None or defense_level is None:
        return 0.0
    diff = offense_level - defense_level
    return diff / (abs(diff) + 25)


def level_clash_bonus(own_level: int | None, opp_level: int | None) -> int:
    """+1 Clash Power mỗi 3 level cao hơn (làm tròn xuống). Chỉ bên cao hơn được."""
    if own_level is None or opp_level is None:
        return 0
    return max(0, (own_level - opp_level) // LEVELS_PER_CLASH_POWER)


def static_modifier(*, sin_res: float = 1.0, type_res: float = 1.0, stagger_level: int = 0,
                    offense_level: int | None = None, defense_level: int | None = None,
                    crit: float = 0.0, clash_count: int = 0) -> float:
    """Tổng static modifier. Stagger (1..3) thay kháng loại sát thương bằng
    0.5 x level + 0.5 nhưng KHÔNG cộng dồn với điểm yếu có sẵn -> lấy max."""
    phys = resist_modifier(type_res)
    if stagger_level > 0:
        phys = max(phys, 0.5 * min(3, stagger_level) + 0.5)
    return (
        resist_modifier(sin_res) + phys
        + level_damage_modifier(offense_level, defense_level)
        + crit + clash_count * CLASH_COUNT_DAMAGE_STEP
    )


def coin_damage(coin_power: int, static: float = 0.0, dynamic: float = 0.0) -> int:
    """Sát thương 1 xu = floor(Roll x (1+static) x (1+dynamic)); sàn 5% Roll; tối thiểu 1."""
    raw = coin_power * max(0.0, 1 + static) * max(0.0, 1 + dynamic)
    raw = max(raw, MIN_DAMAGE_FRACTION * coin_power)
    return max(1, math.floor(raw))


# ---------------------------------------------------------------
# 4. DỰ BÁO (cho /nham và UI)
# ---------------------------------------------------------------
def clash_power_range(profile: SkillProfile, power_bonus: int = 0) -> tuple[int, int]:
    """(min, max) Final Power VÒNG ĐẦU: toàn sấp .. toàn ngửa."""
    base = profile.base_power + profile.clash_power_bonus + power_bonus
    ends = (base, base + profile.coin_power * profile.n_coins)   # Coin Power ÂM: toàn ngửa mới là mức THẤP nhất
    return min(ends), max(ends)


def _power_distribution(profile: SkillProfile, sanity: int, bonus: int) -> dict[int, float]:
    n, p = profile.n_coins, heads_chance(sanity)
    base = profile.base_power + profile.clash_power_bonus + bonus
    dist: dict[int, float] = {}
    for k in range(n + 1):
        power = base + profile.coin_power * k
        dist[power] = dist.get(power, 0.0) + math.comb(n, k) * (p ** k) * ((1 - p) ** (n - k))
    return dist


def forecast_label(p: float) -> str:
    for threshold, label in FORECAST_THRESHOLDS:
        if p >= threshold:
            return label
    return "Hopeless"


def win_probability(a: SkillProfile, b: SkillProfile, sanity_a: int, sanity_b: int,
                    power_bonus_a: int = 0, power_bonus_b: int = 0) -> dict:
    """Xác suất CHÍNH XÁC (không mô phỏng) A thắng/hoà/thua VÒNG TUNG XU ĐẦU TIÊN. Nhãn
    dự báo dùng p_win + p_tie/2 (wiki không nói hoà tính thế nào)."""
    bonus_a = power_bonus_a + level_clash_bonus(a.offense_level, b.offense_level)
    bonus_b = power_bonus_b + level_clash_bonus(b.offense_level, a.offense_level)
    da = _power_distribution(a, sanity_a, bonus_a)
    db = _power_distribution(b, sanity_b, bonus_b)
    p_win = p_tie = 0.0
    for pa, wa in da.items():
        for pb, wb in db.items():
            if pa > pb:
                p_win += wa * wb
            elif pa == pb:
                p_tie += wa * wb
    p_lose = max(0.0, 1.0 - p_win - p_tie)
    return {"p_win": p_win, "p_tie": p_tie, "p_lose": p_lose,
            "label": forecast_label(p_win + p_tie / 2)}


def damage_range(profile: SkillProfile, static: float = 0.0, dynamic: float = 0.0) -> tuple[int, int]:
    """(min, max) TỔNG sát thương đánh một chiều: toàn sấp .. toàn ngửa."""
    tails = heads = 0
    for i in range(1, profile.n_coins + 1):
        tails += coin_damage(profile.base_power, static, dynamic)
        steps = i if CUMULATIVE_COIN_POWER else 1
        heads += coin_damage(profile.base_power + profile.coin_power * steps, static, dynamic)
    return min(tails, heads), max(tails, heads)   # Coin Power ÂM: toàn ngửa cho sát thương THẤP hơn toàn sấp


# ---------------------------------------------------------------
# 5. CLASH: VÒNG LẶP
# ---------------------------------------------------------------
@dataclass
class _Slot:
    coin_type: str
    state: str = "alive"      # alive | cracked (Unbreakable đã thua vòng) | broken


def _alive(slots: list[_Slot]) -> list[int]:
    return [i for i, s in enumerate(slots) if s.state == "alive"]


def resolve_clash(a: SkillProfile, b: SkillProfile, sanity_a: int, sanity_b: int, *,
                  power_bonus_a: int = 0, power_bonus_b: int = 0,
                  tie_rule: str = "reroll", max_rounds: int = MAX_CLASH_ROUNDS,
                  rng=None) -> dict:
    """Giải Clash dạng vòng lặp (xem docstring module). Trả về:
        {
          "winner": "a" | "b" | None,     # None = huỷ (vòng 99) hoặc cả 2 không có xu
          "cancelled": bool,
          "clash_count": int,             # số vòng đã diễn ra
          "rounds": [ { "round": i,
                        "a": {"flips": [bool], "coin_indexes": [int], "heads": int, "power": int},
                        "b": {...},
                        "result": "a" | "b" | "tie",      # bên THẮNG vòng
                        "cracked": {"side","coin_index","coin_type","kept"} | None,
                        "alive_after": {"a": int, "b": int} }, ... ],
          "slots": {"a": [{"coin_type","state"}], "b": [...]},
        }
    UI chỉ cần phát lại `rounds` theo thứ tự."""
    rng = rng or random
    profiles = {"a": a, "b": b}
    sanity = {"a": sanity_a, "b": sanity_b}
    bonus = {
        "a": a.clash_power_bonus + power_bonus_a + level_clash_bonus(a.offense_level, b.offense_level),
        "b": b.clash_power_bonus + power_bonus_b + level_clash_bonus(b.offense_level, a.offense_level),
    }
    slots = {"a": [_Slot(t) for t in a.coin_types], "b": [_Slot(t) for t in b.coin_types]}
    rounds: list[dict] = []
    winner: str | None = None
    cancelled = False

    while True:
        alive = {s: _alive(slots[s]) for s in "ab"}
        if not alive["a"] and not alive["b"]:
            break
        if not alive["a"]:
            winner = "b"
            break
        if not alive["b"]:
            winner = "a"
            break
        if len(rounds) >= max_rounds:
            cancelled = True
            break

        side_data = {}
        for s in "ab":
            flips = flip_coins(len(alive[s]), sanity[s], rng)
            heads = sum(f for f, ci in zip(flips, alive[s]) if ci >= profiles[s].paralyzed)   # xu bị Paralyze không cộng Coin Power
            _xcp = sum(profiles[s].coin_power_extra.get(ci, 0) for f, ci in zip(flips, alive[s]) if f and ci >= profiles[s].paralyzed)   # Coin Power riêng từng xu
            _pen = 0
            if profiles[s].cracked_base_penalty:
                _pen = profiles[s].cracked_base_penalty * sum(1 for x in slots[s] if x.state == "cracked")
                if profiles[s].cracked_base_penalty_cap:
                    _pen = min(_pen, profiles[s].cracked_base_penalty_cap)
            power = profiles[s].base_power - _pen + bonus[s] + profiles[s].coin_power * heads + _xcp
            side_data[s] = {"flips": flips, "coin_indexes": list(alive[s]), "heads": heads, "power": power}

        pa, pb = side_data["a"]["power"], side_data["b"]["power"]
        cracked = None
        if pa > pb:
            result, losers = "a", ["b"]
        elif pb > pa:
            result, losers = "b", ["a"]
        else:
            result = "tie"
            losers = ["a", "b"] if tie_rule == "both_break" else []

        cracked_list = []
        for loser in losers:
            idx = alive[loser][0] if BREAK_ORDER_FIRST_TO_LAST else alive[loser][-1]
            slot = slots[loser][idx]
            kept = slot.coin_type == COIN_UNBREAKABLE
            slot.state = "cracked" if kept else "broken"
            cracked_list.append({"side": loser, "coin_index": idx, "coin_type": slot.coin_type, "kept": kept})
        if cracked_list:
            cracked = cracked_list[0] if len(cracked_list) == 1 else cracked_list

        rounds.append({
            "round": len(rounds) + 1,
            "a": side_data["a"], "b": side_data["b"],
            "result": result, "cracked": cracked,
            "alive_after": {s: len(_alive(slots[s])) for s in "ab"},
        })

    return {
        "winner": winner, "cancelled": cancelled, "clash_count": len(rounds), "rounds": rounds,
        "slots": {s: [{"coin_type": x.coin_type, "state": x.state} for x in slots[s]] for s in "ab"},
    }


# ---------------------------------------------------------------
# 6. PHA ĐÁNH MỘT CHIỀU (tung xu lại, sát thương từng xu)
# ---------------------------------------------------------------
def attack_coins(profile: SkillProfile, coin_specs: list[tuple[int, str, bool]], sanity: int, *,
                 static: float = 0.0, dynamic: float = 0.0, rng=None,
                 flips: list[bool] | None = None, coin_hook=None) -> dict:
    """Tung `coin_specs` = [(coin_index, coin_type, fixed_power), ...] theo thứ tự.
    fixed_power=True: xu Unbreakable đã thua -> Coin Power cố định 1 (A3/A5).
    `coin_hook(coin_index) -> dict | None` (tuỳ chọn): gọi TRƯỚC khi tính sát thương từng xu, trả
    {"static": +x, "dynamic": +y, "damage_type": "slash"|...} — cộng thêm vào static/dynamic CHỈ cho xu đó
    (VD Rien: mỗi xu 1 vũ khí ngẫu nhiên, khớp Attack Type +40%, lệch -20%). damage_type được ghi vào
    kết quả từng xu để UI hiển thị.
    Trả {"coins": [{coin_index, coin_type, heads, final_power, damage, fixed_power, damage_type}],
         "total_damage": int}."""
    rng = rng or random
    coins, total, heads_so_far, extra_acc = [], 0, 0, 0
    for n, (coin_index, coin_type, fixed) in enumerate(coin_specs):
        # `flips`: kết quả ngửa/sấp đã tung sẵn (VD roll_skill() tung lúc ra lệnh, Shin ép
        # toàn ngửa) — None thì tung mới tại đây.
        heads = flips[n] if (flips is not None and n < len(flips)) else flip_coins(1, sanity, rng)[0]
        cp = UNBREAKABLE_LOSS_COIN_POWER if fixed else profile.coin_power
        base = profile.base_power if (not fixed or UNBREAKABLE_LOSS_USES_BASE) else 0
        paralyzed = coin_index < profile.paralyzed   # Paralyze: Power của xu này cố định = 0
        if heads and not paralyzed:
            heads_so_far += 1
        multiplier = heads_so_far if CUMULATIVE_COIN_POWER else (1 if heads else 0)
        _xc = 0 if (fixed or paralyzed or not heads) else profile.coin_power_extra.get(coin_index, 0)   # Coin Power riêng của xu này (xu ngửa, không phải xu nứt)
        extra_acc += _xc
        power = 0 if paralyzed else base + cp * multiplier + (extra_acc if CUMULATIVE_COIN_POWER else _xc)
        extra = (coin_hook(coin_index) if coin_hook else None) or {}
        dmg = coin_damage(power, static + extra.get("static", 0.0), dynamic + extra.get("dynamic", 0.0))
        total += dmg
        coins.append({"coin_index": coin_index, "coin_type": coin_type, "heads": heads,
                      "final_power": power, "damage": dmg, "fixed_power": fixed,
                      "damage_type": extra.get("damage_type"), "crit": bool(extra.get("crit"))})
    return {"coins": coins, "total_damage": total}


def play_clash(a: SkillProfile, b: SkillProfile, sanity_a: int, sanity_b: int, *,
               static_a: float = 0.0, static_b: float = 0.0,
               dynamic_a: float = 0.0, dynamic_b: float = 0.0,
               power_bonus_a: int = 0, power_bonus_b: int = 0,
               win_coin_type_a: str | None = None, win_coin_type_b: str | None = None,
               tie_rule: str = "reroll", rng=None) -> dict:
    """Clash trọn vẹn: vòng lặp + pha đánh một chiều của bên thắng + xu Unbreakable
    của bên thua đánh trả. `static_x`/`dynamic_x` = modifier sát thương CỦA bên x gây ra
    (từ static_modifier() và buff/debuff); +0.03/vòng Clash được cộng thêm tự động.
    `win_coin_type_x`: nếu kit đổi xu thành loại khác khi thắng (VD "unbreakable").

    Trả resolve_clash() + {"attacks": {"a": {...}|None, "b": {...}|None},
                           "attack_order": ["a","b"] theo thứ tự đánh}."""
    rng = rng or random
    res = resolve_clash(a, b, sanity_a, sanity_b, power_bonus_a=power_bonus_a,
                        power_bonus_b=power_bonus_b, tie_rule=tie_rule, rng=rng)
    attacks: dict[str, dict | None] = {"a": None, "b": None}
    order: list[str] = []
    if res["cancelled"] or res["winner"] is None:
        res.update({"attacks": attacks, "attack_order": order})
        return res

    profiles = {"a": a, "b": b}
    sanity = {"a": sanity_a, "b": sanity_b}
    static = {"a": static_a, "b": static_b}
    dynamic = {"a": dynamic_a, "b": dynamic_b}
    override = {"a": win_coin_type_a, "b": win_coin_type_b}
    clash_bonus = res["clash_count"] * CLASH_COUNT_DAMAGE_STEP

    win = res["winner"]
    lose = "b" if win == "a" else "a"

    for side in (win, lose):
        specs: list[tuple[int, str, bool]] = []
        for idx, slot in enumerate(res["slots"][side]):
            if slot["state"] == "alive" and side == win:
                specs.append((idx, override[side] or slot["coin_type"], False))
            elif slot["state"] == "cracked":
                specs.append((idx, slot["coin_type"], True))
        if not specs:
            continue
        specs.sort(key=lambda t: t[0])
        attacks[side] = attack_coins(
            profiles[side], specs, sanity[side],
            static=static[side] + clash_bonus, dynamic=dynamic[side], rng=rng,
        )
        order.append(side)

    res.update({"attacks": attacks, "attack_order": order})
    return res


# ---------------------------------------------------------------
# TỰ KIỂM TRA: python core/clash_engine.py
# ---------------------------------------------------------------
def _selftest() -> None:
    # 1. Xác suất ngửa
    assert heads_chance(0) == 0.5 and heads_chance(45) == 0.95 and heads_chance(-45) == 0.05
    assert heads_chance(100) == 0.95 and heads_chance(27) == 0.77

    # 2. Ví dụ wiki: kháng Slash x1.5 + Wrath x0.75 -> +37.5%
    assert abs(static_modifier(sin_res=0.75, type_res=1.5) - 0.375) < 1e-9
    assert resist_modifier(0) == -0.5 and abs(resist_modifier(0.5) + 0.25) < 1e-9
    # Stagger không cộng dồn với Fatal x2 (+1 vẫn là +1)
    assert static_modifier(type_res=2.0, stagger_level=1) == 1.0
    assert static_modifier(type_res=1.0, stagger_level=3) == 2.0
    # Off/Def: chênh 3 -> 0.10; 25 -> 0.50; 100 -> 0.80
    assert round(level_damage_modifier(33, 30), 2) == 0.11 or round(level_damage_modifier(33, 30), 2) == 0.10
    assert round(level_damage_modifier(25, 0), 2) == 0.50 and round(level_damage_modifier(100, 0), 2) == 0.80
    assert level_clash_bonus(14, 10) == 1 and level_clash_bonus(10, 14) == 0 and level_clash_bonus(None, 3) == 0

    # 3. Sát thương 1 xu: sàn 1 và 5%
    assert coin_damage(0) == 1 and coin_damage(40, 0.0, 0.0) == 40
    assert coin_damage(100, -2.0, 0.0) == 5  # sàn 5% Coin Roll

    # 4. Xác suất: tổng = 1; đối xứng
    A = SkillProfile("A", 4, 2, ["normal"] * 3)
    B = SkillProfile("B", 3, 2, ["normal"] * 2)
    w = win_probability(A, B, 0, 0)
    assert abs(w["p_win"] + w["p_tie"] + w["p_lose"] - 1) < 1e-9
    w2 = win_probability(B, A, 0, 0)
    assert abs(w["p_win"] - w2["p_lose"]) < 1e-9
    strong = SkillProfile("S", 50, 10, ["normal"] * 3)
    weak = SkillProfile("W", 1, 1, ["normal"] * 1)
    assert win_probability(strong, weak, 0, 0)["label"] == "Dominating"
    assert win_probability(weak, strong, 0, 0)["label"] == "Hopeless"

    # 5. Clash luôn kết thúc, có vòng lặp, bên thắng còn xu
    rng = random.Random(7)
    for _ in range(300):
        r = play_clash(A, B, rng.randint(-45, 45), rng.randint(-45, 45), rng=rng)
        assert r["cancelled"] is False and r["winner"] in ("a", "b")
        assert r["clash_count"] >= 1
        win = r["winner"]
        alive_w = sum(1 for s in r["slots"][win] if s["state"] == "alive")
        assert alive_w >= 1
        assert r["attacks"][win] is not None and r["attacks"][win]["total_damage"] >= 1
    # Hoà: reroll không mất xu
    T = SkillProfile("T", 5, 0, ["normal", "normal"])
    r = resolve_clash(T, T, 0, 0, max_rounds=5, rng=random.Random(1))
    assert r["cancelled"] is True and r["clash_count"] == 5
    assert all(x["result"] == "tie" and x["cracked"] is None for x in r["rounds"])

    # 6. Unbreakable: bên thua vẫn đánh trả bằng xu nứt, Coin Power cố định 1
    U = SkillProfile("U", 2, 3, ["normal", "unbreakable"])
    big = SkillProfile("Big", 100, 10, ["normal"] * 4)
    r = play_clash(U, big, 0, 0, rng=random.Random(3))
    assert r["winner"] == "b"
    atk = r["attacks"]["a"]
    assert atk is not None and atk["coins"][0]["fixed_power"] is True
    assert atk["coins"][0]["final_power"] in (2, 3)  # base 2 + 1 x (0 hoặc 1 ngửa)

    # 7. Phạm vi Power/sát thương
    assert clash_power_range(A) == (4, 10)
    assert damage_range(A)[0] == 12 and damage_range(A)[1] == 6 + 8 + 10

    # 8. Quy đổi dữ liệu cũ
    p = profile_from_range("Goodbye", 6, 1, 75, ["normal"] * 5 + ["unbreakable"])
    assert p.base_power == 1 and p.coin_power == 12 and p.n_coins == 6
    print("clash_engine: tất cả kiểm tra đều đạt")


def _demo() -> None:
    rng = random.Random(42)
    a = SkillProfile("Skill A", 4, 2, ["normal", "normal", "unbreakable"])
    b = SkillProfile("Skill B", 3, 2, ["normal", "normal"])
    w = win_probability(a, b, 0, 0)
    print(f"Dự báo A: thắng {w['p_win']:.0%} / hoà {w['p_tie']:.0%} -> {w['label']}")
    r = play_clash(a, b, 0, 0, rng=rng)
    for rd in r["rounds"]:
        fa = "".join("🟡" if f else "⚫" for f in rd["a"]["flips"])
        fb = "".join("🟡" if f else "⚫" for f in rd["b"]["flips"])
        print(f"Vòng {rd['round']}: A {fa} = {rd['a']['power']}  vs  B {fb} = {rd['b']['power']}"
              f"  -> {rd['result']}  còn {rd['alive_after']}")
    print("Thắng:", r["winner"], "| số vòng:", r["clash_count"])
    for side in r["attack_order"]:
        atk = r["attacks"][side]
        print(f"  {side} đánh:", [(c['final_power'], c['damage']) for c in atk['coins']],
              "tổng", atk["total_damage"])


if __name__ == "__main__":
    _selftest()
    _demo()