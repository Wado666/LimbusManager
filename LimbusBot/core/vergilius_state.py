"""Trạng thái và hiệu ứng của Vergilius. Không import discord.

Trạng thái của Vergilius ở entity["vergilius"]; Superthermogenesis / Blinding Blood nằm trên MỤC TIÊU (status)."""
from data import vergilius_kit as K
from core.clash_bridge import COIN_UNBREAKABLE
from core.status_effects import ensure_status, queue_next_turn


def is_vergilius(e: dict | None) -> bool:
    return (isinstance(e, dict) and (e.get("identity_key") or e.get("equip_key")) == K.KEY
            and not e.get("is_boss_part"))


def state(e: dict) -> dict:
    return e.setdefault("vergilius", {"shin": False, "ego": False, "shin_turns": 0, "stamp": None})


def skill_names(e: dict) -> tuple:
    return K.EGO_NAMES if state(e)["ego"] else K.BASE_NAMES


def pick_best_skill(e: dict, pool: list):
    """Chọn skill mạnh nhất còn sẵn sàng (ưu tiên E.G.O > Mang khi SP >= 0 > CD > Weight > sát thương tối đa)."""
    if not pool:
        return None
    sp = int(e.get("sanity", 0))

    def _score(sk):
        d = K.SKILLS.get(getattr(sk, "name", "")) or {}
        is_ego = 1 if d.get("ego") else 0
        mang_ok = 1 if (d.get("mang") and sp >= 0) else 0
        cd = int(d.get("cd", getattr(sk, "cooldown", 0)) or 0)
        weight = int(d.get("weight", 1) or 1)
        max_dmg = int(d.get("base", 0)) + int(d.get("coin", 0)) * int(d.get("coins", 1))
        if not max_dmg:
            max_dmg = int(getattr(sk, "dmg_max", 0) or 0) * max(1, int(getattr(sk, "dice", 1) or 1))
        return (is_ego, mang_ok, cd, weight, max_dmg)

    return max(pool, key=_score)


def image_for(e: dict, kind: str = "idle") -> str:
    return K.image(kind, state(e)["ego"])


def skill_image_for_mang(e: dict, act: dict) -> str | None:
    """Lấy ảnh riêng cho đòn E.G.O Vergilius theo số Mang (0 Mang vs ≥ 2 Mang) từ skill_images JSON trên app."""
    if not is_vergilius(e):
        return None
    name = str(act.get("skill_name") or "")
    d = K.SKILLS.get(name) or {}
    try:
        from data.egos import EGO_DB
        simgs = (EGO_DB.get(K.KEY) or {}).get("skill_images") or {}
    except Exception:
        simgs = {}
    if d.get("ego"):
        mang = int(act.get("_mang", 0) or 0)
        if mang >= 3:
            for k in ("EGO 3 Mang", "Effloresced E.G.O [3 Mang]", "EGO 2 Mang", name):
                val = str(simgs.get(k) or "").strip()
                if val:
                    return val
        elif mang >= 2:
            for k in ("EGO 2 Mang", "Effloresced E.G.O [2 Mang]", "EGO 3 Mang", name):
                val = str(simgs.get(k) or "").strip()
                if val:
                    return val
        elif mang == 0:
            for k in ("EGO 0 Mang", "Effloresced E.G.O [0 Mang]", name):
                val = str(simgs.get(k) or "").strip()
                if val:
                    return val
    val = str(simgs.get(name) or "").strip()
    return val or (K.image("attack", bool(d.get("ego"))) or None)


def speed_bonus(e: dict) -> int:
    return K.EGO_HASTE if is_vergilius(e) and state(e)["ego"] else 0


def badge(e: dict) -> str:
    s = state(e)
    parts = ["👁️ Vergilius"]
    if s["shin"]:
        parts.append("Shin (心) - The Red Gaze")
    if s["ego"]:
        parts.append("Effloresced E.G.O::Lavacrum Sanguinis")
    return " · ".join(parts)


def begin_turn(e: dict, stamp, allies: list) -> tuple[list[str], list[str]]:
    """[Turn Start], đúng 1 lần/lượt. Trả (log, sự kiện mới: "shin" / "ego")."""
    s = state(e)
    if s["stamp"] == stamp or e.get("hp", 0) <= 0:
        return [], []
    s["stamp"] = stamp
    logs, events = [], []
    ratio = e["hp"] / max(1, e.get("max_hp", e["hp"]))
    if not s["shin"]:
        if int(e.get("sanity", 0)) >= K.SHIN_SP or ratio <= K.SHIN_HP:
            s["shin"] = True
            events.append("shin")
            logs.append("👁️ **Vergilius** tự nhận **Shin (心) - The Red Gaze** (+50% sát thương Wrath)")
    else:
        s["shin_turns"] += 1
        if not s["ego"] and (ratio <= K.EGO_HP or s["shin_turns"] >= K.EGO_AFTER_SHIN_TURNS):
            s["ego"] = True
            e["bleed_immune"] = True
            events.append("ego")
            logs.append("🩸 **Effloresced E.G.O::Lavacrum Sanguinis** — Haste 3 mỗi lượt, miễn sát thương Bleed, "
                        "đổi sang 4 Skill E.G.O")
    for a in allies:                      # Blood Barrier (không cộng dồn qua lượt)
        if a.get("hp", 0) > 0:
            st = ensure_status(a)
            st["shield"] = max(st.get("shield", 0), int(a.get("max_hp", a["hp"]) * K.BARRIER))
    logs.append(f"🛡️ Blood Barrier: cả đội có ít nhất {K.BARRIER:.0%} Max HP Shield")
    return logs, events


def adjust_profile(e: dict, act: dict, prof, target: dict | None) -> None:
    """Coin Power theo Burn+Bleed của mục tiêu và Mang; xu E.G.O là Unbreakable."""
    d = K.SKILLS.get(act.get("skill_name"))
    if not is_vergilius(e) or not d:
        return
    if d.get("ego"):
        prof.coin_types = [COIN_UNBREAKABLE] * len(prof.coin_types)
    if d.get("cp_max") and target is not None:
        st = ensure_status(target)
        prof.coin_power += min(d["cp_max"], (st.get("burn", 0) + st.get("bleed", 0)) // K.CP_STEP)
    if d.get("mang"):
        if "_mang" not in act:            # chốt 1 lần cho mỗi đòn: [On Use] At 0+ SP
            act["_mang"] = d["mang"][0] if int(e.get("sanity", 0)) >= 0 else 0
        prof.coin_power += act["_mang"]


def adjust_incoming(target: dict | None, prof) -> None:
    """The Red Gaze: kẻ dùng Attack Skill lên Vergilius bị Final Power -1."""
    if is_vergilius(target) and target.get("hp", 0) > 0:
        prof.base_power = max(0, prof.base_power - 1)


def damage_mult(dealer: dict, act: dict, target: dict) -> float:
    """Gọi ngay trước khi tính sát thương: chạy [On Use] 1 lần rồi trả hệ số Shin / Mang / Bleed."""
    name = act.get("skill_name")
    d = K.SKILLS.get(name)
    if not is_vergilius(dealer) or not d:
        return 1.0
    st = ensure_status(dealer)
    if not act.get("_vg_used"):
        act["_vg_used"] = True
        if d.get("self_bleed"):
            st["bleed"] = st.get("bleed", 0) + d["self_bleed"]
    bonus = K.SHIN_DMG if state(dealer)["shin"] else 0.0
    bonus += K.MANG_DMG * act.get("_mang", 0)
    if d.get("bleed_dmg"):
        total = st.get("bleed", 0) + ensure_status(target).get("bleed", 0)
        bonus += min(d["bleed_dmg"], K.BLEED_STEP * total)
    return 1.0 + bonus


def after_attack(dealer: dict, act: dict, target: dict, coins: list, total_damage: int) -> list[str]:
    name = act.get("skill_name")
    d = K.SKILLS.get(name)
    if not is_vergilius(dealer) or not d or not coins:
        return []
    logs, st, hits = [], ensure_status(target), len(coins)
    # White-hot Gladius: 1 Superthermogenesis mỗi xu trúng
    st["superthermo"] = min(K.SUPERTHERMO_CAP, st.get("superthermo", 0) + hits)
    logs.append(f"🗡️ Superthermogenesis {st['superthermo']}")
    for coin, cap in d.get("blind", {}).items():
        if hits >= coin:
            total = ensure_status(dealer).get("bleed", 0) + st.get("bleed", 0)
            n = min(cap, total // K.BLIND_PER)
            if n:
                st["blinding_blood"] = st.get("blinding_blood", 0) + n
                logs.append(f"🩸 Blinding Blood [盲血] +{n}")
    # Bloody Tears
    cost = int(dealer.get("max_hp", 0) * K.SELF_HP_COST)
    heal = int(max(0, total_damage) * K.LIFESTEAL)
    dealer["hp"] = max(1, dealer["hp"] - cost)
    dealer["hp"] = min(dealer.get("max_hp", dealer["hp"]), dealer["hp"] + heal)
    logs.append(f"💧 Bloody Tears: -{cost} HP, hồi {heal} HP")
    if act.get("_mang") and not act.get("_mang_paid"):
        act["_mang_paid"] = True
        sp = d["mang"][1]
        dealer["sanity"] = max(-45, dealer.get("sanity", 0) - sp)
        logs.append(f"望 Sinh {act['_mang']} Mang, tiêu {sp} SP (còn {dealer['sanity']})")
    return logs


def turn_end(players: dict, enemies: dict) -> list[str]:
    """Superthermogenesis, Blinding Blood, The Red Gaze và dòng trạng thái cuối lượt."""
    everyone = [*players.values(), *enemies.values()]
    logs: list[str] = []
    for e in everyone:
        if e.get("hp", 0) <= 0:
            continue
        st = ensure_status(e)
        heat = st.pop("superthermo", 0)
        if heat:
            dmg = int(e.get("max_hp", e["hp"]) * K.SUPERTHERMO_PCT * heat)
            e["hp"] = max(0, e["hp"] - dmg)
            logs.append(f"🔥 **{e.get('name', '?')}** chịu {dmg} sát thương Superthermogenesis ({heat})")
        blind = st.pop("blinding_blood", 0)
        if blind and e["hp"] > 0:
            dmg = st.get("bleed", 0) * blind
            e["hp"] = max(0, e["hp"] - dmg)
            queue_next_turn(st, "bind", blind)
            st["bleed"] = st.get("bleed", 0) + 3 * blind   # [Combat Start] lượt sau
            logs.append(f"🩸 **{e.get('name', '?')}** — Blinding Blood {blind}: mất {dmg} HP, Bind {blind}, +{3 * blind} Bleed")
    for side, foes in ((players, enemies), (enemies, players)):
        for v in side.values():
            if not is_vergilius(v) or v.get("hp", 0) <= 0:
                continue
            hit = 0
            for f in foes.values():
                if f.get("hp", 0) > 0 and f["hp"] >= f.get("max_hp", f["hp"]) * K.GAZE_HP:
                    queue_next_turn(ensure_status(f), "bind", K.GAZE_BIND)
                    hit += 1
            if hit:
                logs.append(f"👁️ The Red Gaze: Bind {K.GAZE_BIND} lượt sau lên {hit} mục tiêu còn >= 50% HP")
            logs.append(badge(v))
    return logs
