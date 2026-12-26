"""core/dungeon_gift_engine.py — chạy luật E.G.O Gift (data/dungeon_gifts_db.py) trên 1 DungeonRun. Không import discord.

4 hook do core/dungeon_battle.py gọi sẵn: on_combat_start, on_turn_start, on_pre_action_reset (mỗi vòng Ô), on_turn_end.
"""
import random

from data.dungeon_gifts_db import DUNGEON_GIFTS, KEYWORDS, TIER_ROMAN, gifts_by_rarity, describe
from core.status_effects import (
    ensure_status, gain_burn, gain_bleed, gain_rupture, gain_tremor, gain_sink, gain_power,
    apply_fragile, queue_next_turn, grant_shield_percent_hp,
)
from core.damage_types import get_damage_type_for_action, normalize_damage_type

# Tỉ lệ ra theo BẬC (I, II, III, IV): chọn bậc trước rồi mới chọn món trong bậc.
RARITY_WEIGHTS: dict[str, int] = {"common": 50, "rare": 32, "epic": 14, "legendary": 4}
# Giá bán Chai (đổi từ Gift trùng). Luôn thấp hơn giá mua rẻ nhất cùng bậc để không mua-bán lấy lời.
BOTTLE_VALUE: dict[str, int] = {"common": 120, "rare": 160, "epic": 210, "legendary": 340}
CHOICES_PER_FLOOR = 3
CHARGE_COST, CHARGE_BONUS = 5, 0.30
POISE_CHANCE, POISE_BONUS, POISE_MAX = 0.05, 0.50, 20
SANITY_MAX = 45
_GAIN = {"burn": gain_burn, "bleed": gain_bleed, "rupture": gain_rupture, "tremor": gain_tremor,
         "sink": lambda st, n: gain_sink(st, n, max(1, n // 2))}


def _state(run) -> dict:
    if not hasattr(run, "gift_state"):
        run.gift_state = {}
    run.team_gifts = getattr(run, "team_gifts", [])
    run.gift_state.setdefault("dead_seen", set())
    run.gift_state.setdefault("once", set())
    return run.gift_state


def has_gift(run, key: str) -> bool:
    return key in getattr(run, "team_gifts", [])


MAX_GIFT_LEVEL = 2


def gift_level(run, key: str) -> int:
    return getattr(run, "gift_levels", {}).get(key, 0)


def scaled(n: int, level: int) -> int:
    """Mỗi cấp nâng +50% chỉ số gốc (làm tròn lên, tối thiểu +1)."""
    return n + level * max(1, (n + 1) // 2)


def gift_title(run, key: str) -> str:
    return DUNGEON_GIFTS[key]["name"] + "+" * gift_level(run, key)


def gift_desc(run, key: str, level: int | None = None) -> str:
    level = gift_level(run, key) if level is None else level
    data = DUNGEON_GIFTS[key]
    if not data.get("rules"):
        return data.get("desc", "")
    return describe([(w, c, v, scaled(n, level)) for w, c, v, n in data["rules"]])


def upgrade_gift(run, key: str) -> bool:
    """+1 cấp. Đang ở đầu Tầng thì cộng ngay phần chênh của hiệu ứng 'đầu Tầng'."""
    level = gift_level(run, key)
    if not has_gift(run, key) or level >= MAX_GIFT_LEVEL:
        return False
    run.gift_levels = {**getattr(run, "gift_levels", {}), key: level + 1}
    if getattr(run, "turn", 1) == 1:
        for w, conds, verb, n in DUNGEON_GIFTS[key].get("rules", ()):
            if w == "floor" and _check(run, conds):
                _apply(run, verb, scaled(n, level + 1) - scaled(n, level), _alive_players(run), _alive_enemies(run))
    return True


def remove_gift(run, key: str) -> None:
    run.team_gifts.remove(key)
    getattr(run, "gift_levels", {}).pop(key, None)


def _rules(run, when: str):
    for key in list(getattr(run, "team_gifts", [])):
        data = DUNGEON_GIFTS.get(key)
        if data:
            for w, conds, verb, n in data.get("rules", ()):
                if w == when:
                    yield key, data, conds, verb, scaled(n, gift_level(run, key))


def speed_bonus(run) -> int:
    """Speed cộng cho mọi Ô của người chơi."""
    return sum(n for _k, _d, _c, verb, n in _rules(run, "passive") if verb == "haste")


def enemy_speed_penalty(run) -> int:
    return sum(n for _k, _d, _c, verb, n in _rules(run, "passive") if verb == "slow")


def devotion_bleed_multiplier(run) -> int:
    return 2 if has_gift(run, "devotion") else 1


def _alive_players(run) -> list[dict]:
    return [p for p in run.players.values() if p.get("hp", 0) > 0]


def _alive_enemies(run) -> list[dict]:
    return [e for e in run.enemies.values() if e.get("hp", 0) > 0]


def _is_boss_floor(run) -> bool:
    return run.floor % 5 == 0 and not getattr(run, "is_apoc_encounter", False)


def _check(run, conds, target=None, dtype=None, dice=1, value=0) -> bool:
    for c in conds:
        if c in ("slash", "pierce", "blunt"):
            ok = dtype is not None and normalize_damage_type(dtype) == normalize_damage_type(c.title())
        elif c == "coin1":
            ok = dice == 1
        elif c == "multicoin":
            ok = dice >= 2
        elif c == "dmg12":
            ok = value >= 12
        elif c == "boss":
            ok = _is_boss_floor(run)
        elif c == "nonboss":
            ok = not _is_boss_floor(run)
        elif target is None:
            ok = False
        elif c == "stag":
            ok = target.get("stagger_turns", 0) > 0 or target.get("global_stagger_stun_turns", 0) > 0
        else:
            ok = ensure_status(target).get(c[4:], 0) > 0
        if not ok:
            return False
    return True


def _hurt(e: dict, amount: int) -> int:
    before = e.get("hp", 0)
    e["hp"] = max(0, before - max(0, int(amount)))
    return before - e["hp"]


def _heal(p: dict, percent: int) -> None:
    if p.get("hp", 0) > 0 and p.get("max_hp", 0) > 0:
        p["hp"] = min(p["max_hp"], p["hp"] + max(1, p["max_hp"] * percent // 100))


def _apply(run, verb: str, n: int, players: list, enemies: list, value: int = 0) -> None:
    """Áp 1 hiệu ứng lên danh sách người chơi / Quái mục tiêu."""
    if verb in _GAIN:
        for e in enemies:
            _GAIN[verb](ensure_status(e), n)
    elif verb.startswith("spread_"):
        for _ in range(n if enemies else 0):
            _GAIN[verb[7:]](ensure_status(random.choice(enemies)), 1)
    elif verb == "bonus":
        for e in enemies:
            _hurt(e, max(1, round(value * n / 100)))
    elif verb == "flat":
        for e in enemies:
            _hurt(e, n)
    elif verb == "maxhp":
        for e in enemies:
            _hurt(e, e.get("max_hp", 0) * n // 100)
    elif verb == "fragile":
        for e in enemies:
            apply_fragile(ensure_status(e), turns=n)
    elif verb == "heal":
        for p in players:
            _heal(p, n)
    elif verb == "heallow":
        alive = _alive_players(run)
        if alive:
            _heal(min(alive, key=lambda p: p["hp"] / max(1, p.get("max_hp", 1))), n)
    elif verb == "power":
        for p in players:
            gain_power(ensure_status(p), n)
    elif verb == "dmgup":
        for p in players:
            queue_next_turn(ensure_status(p), "damage_up", n)
    elif verb == "shield":
        for p in players:
            grant_shield_percent_hp(p, n / 100)
    elif verb == "poise":
        for p in players:
            st = ensure_status(p)
            st["gift_poise"] = min(POISE_MAX, st.get("gift_poise", 0) + n)
    elif verb == "charge":
        for p in players:
            st = ensure_status(p)
            st["gift_charge"] = min(20, st.get("gift_charge", 0) + n)
    elif verb == "sp":
        for p in players:
            if not p.get("corroded", False):
                p["sanity"] = min(SANITY_MAX, p.get("sanity", 0) + n)


def _run_team_rules(run, when: str, logs: list, only_key: str | None = None) -> None:
    fired = []
    for key, data, conds, verb, n in _rules(run, when):
        if (only_key and key != only_key) or not _check(run, conds):
            continue
        _apply(run, verb, n, _alive_players(run), _alive_enemies(run))
        if data["name"] not in fired:
            fired.append(data["name"])
    if fired:
        logs.append(f"🎁 **E.G.O Gift** ({'đầu Tầng' if when == 'floor' else 'đầu lượt' if when == 'turn' else 'cuối lượt'}): {', '.join(fired)}")


def on_combat_start(run, logs: list | None = None) -> None:
    st = _state(run)
    st["dead_seen"], st["once"] = set(), set()
    _run_team_rules(run, "floor", logs if logs is not None else [])


def on_turn_start(run, logs: list) -> None:
    _state(run)["once"] = set()
    _run_team_rules(run, "turn", logs)


def on_turn_end(run, logs: list) -> None:
    _state(run)
    _run_team_rules(run, "end", logs)


def on_pre_action_reset(run, logs: list) -> None:
    st = _state(run)
    fired: dict[str, list] = {}
    for uid, p in run.players.items():
        act = p.get("action")
        if p.get("hp", 0) <= 0 or not act or act.get("type") not in ("attack", "skill", "clash", "ego"):
            continue
        tid = act.get("target_id")
        target = run.enemies.get(tid)
        if target is None or tid in st["dead_seen"]:
            continue
        dtype = get_damage_type_for_action(p.get("equip_key"), act)
        value = act.get("value", 0) or 0
        ctx = dict(target=target, dtype=dtype, dice=act.get("dice", 1) or 1, value=value)
        # Điều kiện chốt TRƯỚC khi áp, để gift không tự mở khoá gift khác trong cùng 1 đòn.
        ready = [r for r in _rules(run, "hit") if _check(run, r[2], **ctx)]
        status = ensure_status(p)
        extra = 0.0
        if status.get("gift_poise", 0) > 0 and random.random() < POISE_CHANCE * status["gift_poise"]:
            status["gift_poise"] -= 1
            extra += POISE_BONUS
            fired.setdefault(p["name"], []).append("🎯 Poise")
        if status.get("gift_charge", 0) >= CHARGE_COST:
            status["gift_charge"] -= CHARGE_COST
            extra += CHARGE_BONUS
            fired.setdefault(p["name"], []).append("⚡ Charge")
        if extra:
            _hurt(target, round(value * extra))
        for key, data, _conds, verb, n in ready:
            if verb in ("heal", "power", "dmgup", "echo"):   # tối đa 1 lần/người/lượt
                if (key, verb, uid) in st["once"]:
                    continue
                st["once"].add((key, verb, uid))
            if verb == "echo":
                others = [e for e in _alive_enemies(run) if e is not target]
                if not others:
                    continue
                _apply(run, "bonus", n, [], [random.choice(others)], value)
            else:
                _apply(run, verb, n, [p], [target], value)
            names = fired.setdefault(p["name"], [])
            if data["name"] not in names:
                names.append(data["name"])
        if target.get("hp", 0) <= 0:
            st["dead_seen"].add(tid)
            for key, data, conds, verb, n in _rules(run, "kill"):
                if _check(run, conds, **ctx):
                    _apply(run, verb, n, [p], _alive_enemies(run), value)
                    fired.setdefault(p["name"], []).append(data["name"])
    for name, names in fired.items():
        logs.append(f"🎁 **{name}** kích hoạt: {', '.join(names)}")


# ---------------- CẤP GIFT ----------------
def add_specific_gift(run, gift_key: str) -> bool:
    """Thêm 1 Gift cho cả đội. False nếu key lạ hoặc đã có. Nhận lúc Tầng chưa đánh (turn 1) thì hiệu ứng đầu Tầng chạy ngay."""
    _state(run)
    if gift_key not in DUNGEON_GIFTS or gift_key in run.team_gifts:
        return False
    run.team_gifts.append(gift_key)
    if getattr(run, "turn", 1) == 1:
        _run_team_rules(run, "floor", [], only_key=gift_key)
    return True


def droppable() -> list[str]:
    """Gift rơi được bình thường (trừ thành phẩm chỉ Fusion)."""
    return [k for k, d in DUNGEON_GIFTS.items() if not d.get("fusion_only")]


def pick(pool: list, count: int = 1) -> list[str]:
    """`count` món khác nhau: chọn bậc theo RARITY_WEIGHTS, rồi chọn đều trong bậc."""
    pool, picked = list(pool), []
    while pool and len(picked) < count:
        tiers = sorted({DUNGEON_GIFTS[k]["rarity"] for k in pool})
        tier = random.choices(tiers, weights=[RARITY_WEIGHTS.get(t, 1) for t in tiers], k=1)[0]
        key = random.choice([k for k in pool if DUNGEON_GIFTS[k]["rarity"] == tier])
        pool.remove(key)
        picked.append(key)
    return picked


def bottle_name(rarity: str) -> str:
    return f"🧪 Chai E.G.O Bậc {TIER_ROMAN[rarity]}"


def obtain_gift(run, key: str) -> str | None:
    """Nhận 1 Gift: món mới -> "gift"; đã có rồi -> đổi thành Chai cùng bậc, trả "bottle"."""
    if key not in DUNGEON_GIFTS:
        return None
    if add_specific_gift(run, key):
        return "gift"
    rarity = DUNGEON_GIFTS[key]["rarity"]
    bottles = dict(getattr(run, "bottles", {}))
    bottles[rarity] = bottles.get(rarity, 0) + 1
    run.bottles = bottles
    return "bottle"


def received_text(key: str, result: str) -> str:
    name = DUNGEON_GIFTS[key]["name"]
    if result == "bottle":
        return f"{name} (trùng → {bottle_name(DUNGEON_GIFTS[key]['rarity'])})"
    return name


def _pool(run) -> list[str]:
    """Gift rơi được, đúng hệ của Pack đang chọn. Có thể gồm món đã có (nhận trùng -> Chai)."""
    pack = getattr(run, "gift_pack", None)
    return [k for k in droppable() if DUNGEON_GIFTS[k].get("keyword") == pack] or droppable()


def roll_choices(run, count: int = CHOICES_PER_FLOOR) -> list[str]:
    """`count` Gift KHÁC NHAU. Thiếu hàng trong hệ thì bù Gift hệ khác."""
    pool = _pool(run)
    if len(pool) < count:
        pool += [k for k in droppable() if k not in pool]
    return pick(pool, count)


def give_random_gift(run, rarity: str | None = None) -> str | None:
    """1 Gift ngẫu nhiên (Room sự kiện). Trả tên để hiển thị (ghi rõ nếu đã đổi thành Chai)."""
    pool = _pool(run)
    if rarity:
        pool = [k for k in pool if DUNGEON_GIFTS[k]["rarity"] == rarity] or pool
    if not pool:
        return None
    key = pick(pool)[0]
    return received_text(key, obtain_gift(run, key))
