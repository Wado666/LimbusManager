"""Trạng thái và hiệu ứng của Garion. Không import discord.

Fairy/Chain/Lock nằm trên MỤC TIÊU; phase, vòng skill, đếm ultimate nằm trên entity["garion"]."""
from data import garion_kit as K
from core.clash_bridge import COIN_UNBREAKABLE
from core.status_effects import ensure_status, queue_next_turn


GARION_KEYS = (K.KEY, "arbiter - garion")


def is_garion(e: dict) -> bool:
    return (e.get("identity_key") or e.get("equip_key")) in GARION_KEYS and not e.get("is_boss_part")


def state(e: dict) -> dict:
    return e.setdefault("garion", {"phase2": False, "idx": 0, "turns": 0, "warn": False, "ult": False})


def badge(e: dict) -> str:
    s = state(e)
    if not s["phase2"]:
        return "Garion · Phase 1"
    nxt = " · ⚠️ lượt sau: ???" if s["warn"] else ""
    return "Garion · Phase 2 (+4 Coin Power)" + nxt


def status_lines(enemies: dict, players: dict) -> list[str]:
    """Dòng state in cuối lượt. Trận không có Garion thì trả rỗng."""
    bosses = [e for e in [*enemies.values(), *players.values()] if is_garion(e) and e.get("hp", 0) > 0]
    if not bosses:
        return []
    lines = ["👁️ " + badge(e) for e in bosses]
    for p in players.values():
        st = ensure_status(p)
        n = st.get("garion_fairy", 0)
        if n > 0 and p.get("hp", 0) > 0:
            lines.append(f"🧚 {p.get('name', '?')}: Fairy {n}/{K.FAIRY_CAP}")
        if st.get("garion_locked", 0) > 0 and p.get("hp", 0) > 0:
            lines.append(f"🔒 {p.get('name', '?')}: **LOCK** (khóa cứng Skill/E.G.O)")
    return lines


def is_locked(e: dict | None) -> bool:
    """True nếu entity đang bị Garion khóa cứng (Lock) trong lượt này."""
    if not isinstance(e, dict):
        return False
    return int(ensure_status(e).get("garion_locked", 0) or 0) > 0


def new_turn(e: dict) -> list[str]:
    """Gọi đầu lượt cho MỌI entity: kích hoạt Lock nếu bị dính lượt trước, giảm nửa Fairy; riêng Garion xét Phase và ultimate."""
    st = ensure_status(e)
    logs: list[str] = []
    if st.get("garion_locked_next", 0) > 0:
        st["garion_locked"] = st.pop("garion_locked_next")
        logs.append(f"🔒 **{e.get('name', '?')}** bị **LOCK** — khóa cứng toàn bộ Skill/E.G.O trong lượt này!")
    elif st.get("garion_locked", 0) > 0:
        st["garion_locked"] -= 1
    if st.get("garion_fairy", 0) > 0:
        st["garion_fairy"] //= 2
    if not is_garion(e) or e.get("hp", 0) <= 0:
        return logs
    s = state(e)
    if not s["phase2"] and e["hp"] <= e.get("max_hp", e["hp"]) * K.PHASE2_HP:
        s["phase2"] = True
        logs.append("👁️ **Garion** — An Arbiter: Phase 2 (+4 Coin Power)")
    if s["phase2"] and e.get("is_boss_id"):   # người chơi (storyteller) tự chọn đòn, không cần báo trước
        if s["warn"]:
            s["warn"], s["ult"] = False, True
        s["turns"] += 1
        if s["turns"] % K.ULTIMATE_EVERY == 1:
            s["warn"] = True
            logs.append("⚠️ **Garion**: “???” — lượt SAU sẽ tung đòn diện rộng. Chuẩn bị né hoặc đỡ!")
    return logs


def pick_skill(e: dict) -> str:
    s = state(e)
    if s["ult"]:
        s["ult"] = False
        return K.ULTIMATE
    name = K.ROTATION[s["idx"] % len(K.ROTATION)]
    s["idx"] += 1
    return name


def adjust_profile(e: dict, name: str, prof) -> None:
    """Mọi xu của Arbiter đều Unbreakable; Phase 2 thêm Coin Power."""
    if not is_garion(e) or name not in K.SKILLS:
        return
    prof.coin_types = [COIN_UNBREAKABLE] * len(prof.coin_types)
    if state(e)["phase2"]:
        prof.coin_power += K.PHASE2_COIN_POWER


def _fairy(target: dict, n: int) -> int:
    st = ensure_status(target)
    st["garion_fairy"] = min(K.FAIRY_CAP, st.get("garion_fairy", 0) + n)
    return st["garion_fairy"]


def fairy_damage(dealer: dict, coins: int) -> list[str]:
    """Kẻ mang Fairy nhận sát thương = số stack cho MỖI xu nó tung. Không kết liễu (để lại 1 HP)."""
    stacks = ensure_status(dealer).get("garion_fairy", 0)
    if stacks <= 0 or coins <= 0 or is_garion(dealer):
        return []
    dmg = stacks * coins
    dealer["hp"] = max(1, dealer["hp"] - dmg)
    return [f"🧚 Fairy {stacks} × {coins} xu: **{dealer.get('name', '?')}** mất {dmg} HP"]


def after_attack(dealer: dict, act: dict, target: dict, coins: list) -> list[str]:
    logs = fairy_damage(dealer, len(coins))
    name = act.get("skill_name")
    if not is_garion(dealer) or name not in K.SKILLS or not coins:
        return logs
    st, hits = ensure_status(target), len(coins)
    if name == K.S1:
        _fairy(target, 5 * min(2, hits))
        if hits >= 3:
            cds = target.setdefault("skill_cooldowns", {})
            ident = target.get("identity")
            for sk in (getattr(ident, "skill_list", None) or []):
                sk_name = getattr(sk, "name", None)
                if sk_name:
                    cds[sk_name] = int(cds.get(sk_name, 0) or 0) + 2
            for k in list(cds):
                if not ident:
                    cds[k] += 2
            st["garion_locked_next"] = 1
            queue_next_turn(st, "bind", 2)
        logs.append(
            f"🧚 Fairy & Lock: Fairy {st.get('garion_fairy', 0)}"
            + (", 🔒 **LOCK** (khóa cứng Skill/E.G.O lượt sau), mọi Skill +2 CD, Bind 2" if hits >= 3 else "")
        )
    elif name == K.S2:
        queue_next_turn(st, "bind", 5)
        st["rupture"] = st.get("rupture", 0) + 4 * hits
        logs.append(f"⛓️ Chain & Executioners: Bind 5, Rupture +{4 * hits}")
    elif name == K.S31:
        _fairy(target, 8)
        queue_next_turn(st, "bind", 3)
        logs.append(f"🏛️ Pillar: Fairy {st['garion_fairy']}, Bind 3")
    elif name in (K.S32, K.S33):
        fairy, sp = (15, 30) if name == K.S33 else (8, 20)
        _fairy(target, fairy)
        target["sanity"] = max(-45, target.get("sanity", 0) - sp)
        logs.append(f"💥 {name}: Fairy +{fairy}, SP -{sp}")
    return logs
