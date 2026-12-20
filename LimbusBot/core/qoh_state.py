"""core/qoh_state.py — trạng thái riêng của "Lobotomy E.G.O::In the Name of Love and Hate Don Quixote". THUẦN Python, không import discord.

Lưu ở entity["qoh"] = {lh_pot, lh_cnt, lh_consumed, hyst, arcana, rc_uses, hyst_used,   # tài nguyên (cùng khoá data/qoh_don_kit.py)
                       form, started, mark_pending, mark_target, mark_given}.
SP đọc/ghi ở entity["sanity"] (cùng khoá mà dungeon_battle đang dùng cho SP).

Vòng đời một lượt (nơi gọi — dungeon_battle — chỉ cần gọi đúng mốc):
  encounter_start(e)                      đầu trận (Passive: gain Love/Hate + Hysteria, Combat Start: +1 Magical Arcana)
  turn_start(e)                           đầu lượt: chọn DẠNG theo SP (plus/minus), reset đếm Rapid Chant, Mark lượt trước có hiệu lực
  m = use_skill(e, name)                  khi DỰNG profile: chạy [On Use], trừ SP; m = base_power/coin_power/clash_power/dmg/atk_weight/…
  on_hit(e, name, coin_no, target_id)     mỗi xu [On Hit]: +Count, Mark of Villainy (Rupture/Sinking do skill_effects.fire lo)
  m = before_attack(e, name, single, cracked)   [Before Attack] của 3-2
  attack_end(e, name)                     [Attack End] của 3-1 (+1 Arcana)
  turn_end(e, used_names)                 cuối lượt: Count -1, Hysteria ±1, Arcana snap SP, hồi SP của 3-2
Sát thương cuối của skill = (1 + m["dmg"] + passive_bonus(e) + mark_bonus(e, target_id)) x … (cộng dồn các nguồn %, như don_state.damage_bonus).
"""
from __future__ import annotations

from data import qoh_don_kit as kit
import random
from core.status_effects import ensure_status, gain_charge, charge_count, consume_charge, CHARGE_MAX_COUNT, NEXT_TURN_MAX_STACKS


def _fresh() -> dict:
    return {**kit.fresh_resources(), "form": "plus", "started": False, "mark_pending": None, "mark_target": None, "mark_given": False,
            "sup_uses": 0, "sup_hp": 0, "sup_sp": 0, "ego_gain": 0, "charge_consumed": 0}


def state(entity: dict) -> dict:
    s = entity.setdefault("qoh", _fresh())
    for k, v in _fresh().items():
        s.setdefault(k, v)
    return s


def is_qoh(entity: dict | None) -> bool:
    return bool(entity) and (entity.get("equip_key") or entity.get("identity_key")) == kit.QOH_KEY


def sp(entity: dict) -> int:
    return int(entity.get("sanity", 0))


def _set_sp(entity: dict, v: int) -> None:
    entity["sanity"] = max(kit.SP_MIN, min(kit.SP_MAX, int(v)))


def form(entity: dict) -> str:
    """Dạng ĐANG áp dụng (chốt ở Turn Start): 'plus' (SP>=0) hoặc 'minus' (SP<0)."""
    return state(entity)["form"]


def view_form(entity: dict) -> str:
    """Dạng theo SP TỨC THỜI (chỉ để HIỂN THỊ: ảnh, /id, badge). SP đổi giữa lượt (mất/hồi SP) thì ảnh đổi ngay.
    Cơ chế (bộ skill dùng được, buff dạng Plus) vẫn theo form() — chốt ở Turn Start."""
    return kit.form_of_sp(sp(entity))


def skills_for(entity: dict) -> dict[int, str]:
    return kit.form_skills(form(entity))


def encounter_start(entity: dict) -> list[str]:
    s = state(entity)
    if s["started"]:
        return []
    s["started"] = True
    s["lh_pot"] = max(1, s["lh_pot"])      # ⚠️ "gain Love/Hate" -> Potency 1, Count 0 (suy đoán)
    s["hyst"] = max(1, s["hyst"])          # ⚠️ "gain Hysteria" -> 1 stack (suy đoán)
    s["arcana"] = min(kit.ARCANA_MAX, s["arcana"] + 1)   # Combat Start: Magical Girl of Love / Queen of Hatred
    return ["💗 Encounter Start: Love/Hate, Hysteria, +1 Magical Arcana"]


def turn_start(entity: dict) -> list[str]:
    s = state(entity)
    s["rc_uses"] = 0
    s["hyst_used"] = 0
    s["sup_uses"] = s["sup_hp"] = s["sup_sp"] = 0   # Support Passive: bộ đếm theo lượt
    s["ego_gain"] = 0                                # E.G.O: Charge Count nhận từ [On Hit] trong lượt
    s["mark_target"], s["mark_pending"], s["mark_given"] = s["mark_pending"], None, False
    new = kit.form_of_sp(sp(entity))
    logs = []
    if new != s["form"]:
        logs.append("✨ Here Comes Magical Girl! (dùng Skill Plus-Coin)" if new == "plus"
                    else "🌑 Regressive Transformation - Reversed (dùng Skill Minus-Coin)")
    s["form"] = new
    return logs


def use_skill(entity: dict, name: str) -> dict:
    """Chạy [On Use] (tiêu/cộng Count, Hysteria) và trừ SP (không dưới -40). Trả mods của kit.on_use()."""
    s = state(entity)
    m = kit.on_use(name, s, sp(entity))
    if m["sp_loss"]:
        old = sp(entity)
        _set_sp(entity, kit.sp_after_loss(old, m["sp_loss"]))
        if sp(entity) != old:
            m["logs"].append(f"[On Use] Mất {old - sp(entity)} SP (SP {sp(entity)})")
    return m


def on_hit(entity: dict, name: str, coin_no: int, target_id=None) -> list[str]:
    """[On Hit] tự chế của xu `coin_no` (1-based): +Love/Hate Count, Mark of Villainy (chỉ mục tiêu ĐẦU TIÊN trong lượt)."""
    s, logs = state(entity), []
    for e in kit.custom_hit_events(name).get(int(coin_no), []):
        if e["do"] == "gain_lh_count":
            g = kit.gain_count(s, e["amount"])
            if g:
                logs.append(f"Xu {coin_no} [On Hit] +{g} Love/Hate Count ({s['lh_cnt']}/{kit.LH_COUNT_MAX})")
        elif e["do"] == "mark_villainy" and not s["mark_given"] and target_id is not None:
            s["mark_given"], s["mark_pending"] = True, target_id
            logs.append(f"Xu {coin_no} [On Hit] Mark of Villainy lên mục tiêu (hiệu lực lượt sau)")
    return logs


def before_attack(entity: dict, name: str, single_target: bool, cracked: int) -> dict:
    return kit.before_attack(name, state(entity), single_target, cracked)


def attack_end(entity: dict, name: str) -> list[str]:
    return kit.attack_end(name, state(entity))


def passive_bonus(entity: dict) -> float:
    """+% sát thương Base Attack Skill từ passive (Love/Hate, dạng Plus, Magical Arcana)."""
    return kit.passive_damage(state(entity), form(entity))


def mark_bonus(entity: dict, target_id) -> float:
    s = state(entity)
    return kit.MARK_DMG if target_id is not None and s["mark_target"] == target_id else 0.0


def turn_end(entity: dict, used_names=()) -> list[str]:
    """Cuối lượt: Love/Hate Count -1; Hysteria SP>=0 -1 / SP<0 +1; có 3 Arcana và SP>=-25 -> SP=-25; dùng 3-2 và SP<0 -> hồi SP."""
    s, logs = state(entity), []
    if s["lh_cnt"]:
        s["lh_cnt"] -= 1
    cur = sp(entity)
    if cur >= 0 and s["hyst"]:
        s["hyst"] -= 1
    elif cur < 0 and s["hyst"] < kit.HYST_MAX:
        s["hyst"] += 1
    if s["arcana"] >= kit.ARCANA_MAX and cur >= kit.SP_ARCANA_GATE:
        _set_sp(entity, kit.SP_ARCANA_SNAP)
        logs.append(f"🌑 3 Magical Arcana: SP -> {kit.SP_ARCANA_SNAP}")
    if kit.NAMES["3-2"] in set(used_names):
        h = kit.reversed_beats_heal(sp(entity))
        if h:
            _set_sp(entity, sp(entity) + h)
            logs.append(f"[Turn End] Reversed Beats hồi {h} SP (SP {sp(entity)})")
    return logs


def badge(entity: dict) -> str:
    """Dòng trạng thái gọn cho UI/log."""
    s = state(entity)
    f = "✨ Plus" if view_form(entity) == "plus" else "🌑 Minus"
    if view_form(entity) != form(entity):
        f += " (đổi thật ở đầu lượt sau)"
    mk = f" · 🎯 Mark→{s['mark_target']}" if s["mark_target"] is not None else ""
    return (f"{f} · 💗 Love/Hate {s['lh_pot']} (Count {s['lh_cnt']}/{kit.LH_COUNT_MAX}) · 🌀 Hysteria {s['hyst']}/{kit.HYST_MAX}"
            f" · 🔮 Arcana {s['arcana']}/{kit.ARCANA_MAX} · SP {sp(entity)}{mk}")


# ---------------------------------------------------------------- E.G.O (Awakening: SP>=0 lúc dùng / Corrosion: SP<0)
def _consume_all_count(entity: dict) -> int:
    """Tiêu hết Charge Count của QoH; cứ 10 Count tiêu cộng dồn -> +1 Charge Potency (Passive Arcana Aptitude Circuit)."""
    st, s = ensure_status(entity), state(entity)
    n = charge_count(st)
    if n <= 0 or not consume_charge(st, n):
        return 0
    old = s["charge_consumed"]
    s["charge_consumed"] = old + n
    g = s["charge_consumed"] // 10 - old // 10
    if g:
        gain_charge(st, g, 0)
    return n


CHANT_MAX = 2          # Magical Girl's Chant: Max Stack 2
CHANT_FINAL_POWER = 1   # Attack Skill gain/consume Charge Count: Final Power +1
CHANT_DMG = 0.10        # ... và +10% sát thương


def apply_chant(ally: dict, stacks: int) -> int:
    """Áp Magical Girl's Chant lên `ally` (tối đa 2). Mỗi stack THẬT SỰ nhận thêm: +1 Power Up và +1 Damage Up (hiệu lực lượt này,
    tự hết đầu lượt sau qua promote_next_turn). Trả số stack đã nhận."""
    st = ensure_status(ally)
    got = 0
    for _ in range(max(0, int(stacks))):
        if int(st.get("chant", 0)) >= CHANT_MAX:
            break
        st["chant"] = int(st.get("chant", 0)) + 1
        st["pwr_up"] = min(NEXT_TURN_MAX_STACKS, int(st.get("pwr_up", 0)) + 1)
        st["dmg_up"] = min(NEXT_TURN_MAX_STACKS, int(st.get("dmg_up", 0)) + 1)
        got += 1
    return got


def chant_stacks(entity: dict) -> int:
    return int(ensure_status(entity).get("chant", 0))


def chant_skill_bonus(entity: dict, gained_or_consumed_charge: bool) -> tuple[int, float]:
    """(+Final Power, +% sát thương) cho Attack Skill của người đang có Chant mà có nhận/tiêu Charge Count. Không có -> (0, 0.0)."""
    if not gained_or_consumed_charge or chant_stacks(entity) <= 0:
        return 0, 0.0
    return CHANT_FINAL_POWER, CHANT_DMG


def chant_turn_end(entity: dict) -> bool:
    """[Turn End] Chant giảm 1. Trả True nếu vừa hết."""
    st = ensure_status(entity)
    if int(st.get("chant", 0)) <= 0:
        return False
    st["chant"] -= 1
    return st["chant"] == 0


def ego_use(entity: dict, corrosion: bool, target_id=None, target: dict | None = None, allies=(), rng=None, envy: int = 0) -> dict:
    """Chạy trọn E.G.O (Before Attack -> 2 xu Unbreakable [On Hit] -> Attack End). KHÔNG trừ SP/cooldown (nơi gọi lo).
    `target` = entity mục tiêu chính (None nếu là đồng đội); `allies` = đồng đội còn sống (KHÔNG gồm QoH) để Awakening hồi HP.
    Trả {damage (mỗi mục tiêu, thô), atk_weight (TỔNG, gốc 5 + Charge), logs, name}. Rupture/Sinking đã áp thẳng vào `target`."""
    rng = rng or random
    s, st, f = state(entity), ensure_status(entity), form(entity)
    cfg = kit.EGO[kit.ego_key(corrosion)]
    marked = target_id is not None and s["mark_target"] == target_id
    plan = kit.ego_plan(corrosion, f, int(st.get("charge_pot", 0)), charge_count(st), s["hyst"], marked, envy)
    logs = list(plan["logs"])
    if plan["chant"]:
        n_ally, n_stack = plan["chant"]
        pool = [a for a in allies if a.get("hp", 0) > 0 and a is not entity]
        picked = rng.sample(pool, min(n_ally, len(pool))) if pool else []
        for a in picked:
            got = apply_chant(a, n_stack)
            logs.append(f"[Before Attack] Magical Girl's Chant +{got} lên **{a.get('name', '?')}** ({chant_stacks(a)}/{CHANT_MAX}; +{got} Power Up, +{got} Damage Up)")
        if not picked:
            logs.append("[Before Attack] Magical Girl's Chant: không có đồng đội để áp")
    if plan["consume"]:
        _consume_all_count(entity)
    p_heads = max(0.05, min(0.95, 0.5 + sp(entity) / 100))
    heads, dmg = 0, 0
    for c in (1, 2):
        h = rng.random() < p_heads
        heads += 1 if h else 0
        power = max(0, cfg["base"] + cfg["coin"] * heads)
        dmg += power
        if c == 1:
            g = min(2, max(0, cfg["count_turn_cap"] - s["ego_gain"]))
            if g:
                gain_charge(st, 0, g)
                s["ego_gain"] += g
                logs.append(f"Xu 1 [On Hit] +{g} Charge Count ({charge_count(st)}) — {'ngửa' if h else 'sấp'}, Power {power}")
            else:
                logs.append(f"Xu 1 — {'ngửa' if h else 'sấp'}, Power {power} (hết lượt nhận Charge Count)")
        else:
            logs.append(f"Xu 2 — {'ngửa' if h else 'sấp'}, Power {power}")
            if target_id is not None:
                s["mark_pending"], s["mark_given"] = target_id, True
                logs.append("Xu 2 [On Hit] Mark of Villainy lên mục tiêu chính (hiệu lực lượt sau)")
            n = min(cfg["rupt_cap"], int(st.get("charge_pot", 0)) - 1)
            if n > 0 and target is not None:
                n += 1 if ((not corrosion and f == "plus") or (corrosion and f == "minus")) else 0
                ts = ensure_status(target)
                ts[cfg["status"]] = ts.get(cfg["status"], 0) + n
                logs.append(f"Xu 2 [On Hit] Gây {n} {cfg['status'].capitalize()} lên mục tiêu chính")
    if corrosion:
        s["hyst"] = min(kit.HYST_MAX, s["hyst"] + 1)
        logs.append(f"[Attack End] +1 Hysteria ({s['hyst']}/{kit.HYST_MAX})")
    else:
        n = _consume_all_count(entity)
        if n:
            pct = min(cfg["heal_cap"] * 100, n) / 100
            pool = sorted((a for a in allies if a.get("hp", 0) > 0), key=lambda a: a["hp"] / max(1, a.get("max_hp", a["hp"])))[:min(cfg["heal_allies"], 2 + envy // 2)]
            for a in pool:
                mx = int(a.get("max_hp", a["hp"]))
                gain = min(mx - int(a["hp"]), max(1, round(mx * pct)))
                if gain > 0:
                    a["hp"] += gain
                    logs.append(f"[Attack End] Hồi {gain} HP cho **{a.get('name', '?')}** ({pct:.0%}, tiêu {n} Charge Count)")
        s["arcana"] = min(kit.ARCANA_MAX, s["arcana"] + 1)
        logs.append(f"[Attack End] +1 Magical Arcana ({s['arcana']}/{kit.ARCANA_MAX})")
    return {"damage": int(round(dmg * (1.0 + plan["dmg"]))), "atk_weight": kit.EGO_ATK_WEIGHT + plan["atk_weight"], "logs": logs, "name": cfg["name"],
            "dmg_mult": 1.0 + plan["dmg"], "base": cfg["base"], "coin": cfg["coin"], "key": kit.ego_key(corrosion),
            "cracked_pen": cfg.get("cracked_pen", 0), "cracked_pen_cap": cfg.get("cracked_pen_cap", 0)}


def ego_preview(entity: dict, corrosion: bool, target_id=None, target: dict | None = None, allies=(), rng=None, envy: int = 0) -> dict:
    """Chạy thử ego_use() trên BẢN SAO (status/state/HP) — KHÔNG đổi gì ở bản thật. Dùng để hiện số xem trước lúc gõ /ego,
    còn lần chạy THẬT nằm ở lúc chốt lượt (khi đã biết đủ skill xếp cho Envy Reson.)."""
    import copy
    e = dict(entity)
    e["status"] = copy.deepcopy(ensure_status(entity))
    e["qoh"] = copy.deepcopy(state(entity))
    t = None if target is None else {**target, "status": copy.deepcopy(ensure_status(target))}
    al = [{**a, "status": copy.deepcopy(ensure_status(a))} for a in allies]
    return ego_use(e, corrosion, target_id, t, al, rng=rng, envy=envy)


# ---------------------------------------------------------------- ảnh theo dạng (URL điền ở data/qoh_don_kit.py::IMG; trống -> "")
def image_for(entity: dict, kind: str = "idle") -> str:
    """Ảnh idle/attack/focus/evade/block/hurt theo dạng Plus/Minus của SP TỨC THỜI (view_form). Chưa điền URL -> "" (nơi gọi rơi về ảnh mặc định của Identity)."""
    return kit.image(kind, view_form(entity))


def skill_image(entity: dict, name: str) -> str:
    """Ảnh thẻ skill theo dạng Regular/Reversed (+ biến thể Skill 3 theo Love/Hate Potency / Hysteria đã tiêu). Chưa điền URL -> ""."""
    return kit.skill_image(name, state(entity))


# ---------------------------------------------------------------- Support Passive: Magical Power Charging Support
# Wiki: trong số đồng đội nhận Charge Count từ Base Attack Skill, 1 đồng đội có ÍT Charge Count nhất khi dùng Base Attack Skill
# nhận được Charge thì +2 Charge Count (2 lần/lượt). Rồi: SP >= 0 hồi (Charge của target x2) HP (tối đa 10/lần, 20/lượt);
# SP < 0 hồi (Charge của target) SP (tối đa 5/lần, 10/lượt).
# ⚠️ Suy đoán: bot CHƯA có skill nào cho Charge, nên mọi đồng đội (trừ QoH) dùng skill đánh đều tính là "nhận Charge";
# SP xét là SP của QoH (this unit); Charge Count lưu ở entity["status"]["charge_cnt"] (core/status_effects.py mục 18, trần 99, không tự giảm).
SUPPORT_USES, SUPPORT_GAIN = 2, 2
SUPPORT_HP = (2, 10, 20)      # (nhân Charge, tối đa mỗi lần, tối đa mỗi lượt)
SUPPORT_SP = (1, 5, 10)
SP_DEFAULT_MAX = 45


def charge(entity: dict) -> int:
    """Charge Count của đồng đội — dùng CHUNG Charge ở core/status_effects.py (mục 18): entity["status"]["charge_cnt"]."""
    return charge_count(ensure_status(entity))


def support_on_base_skill(supporter: dict, user_id, allies: dict) -> list[str]:
    """Gọi khi đồng đội `user_id` dùng Base Attack Skill. `allies` = {id: entity} gồm đồng đội còn sống (KHÔNG gồm QoH)."""
    s = state(supporter)
    if user_id not in allies or s["sup_uses"] >= SUPPORT_USES:
        return []
    ally = allies[user_id]
    if charge(ally) != min(charge(v) for v in allies.values()):
        return []
    gain_charge(ensure_status(ally), 0, SUPPORT_GAIN)
    s["sup_uses"] += 1
    name = ally.get("name", str(user_id))
    logs = [f"🔋 Magical Power Charging Support: **{name}** +{SUPPORT_GAIN} Charge Count (Count {charge(ally)})"]
    if sp(supporter) >= 0:
        mult, per, cap = SUPPORT_HP
        want = min(per, mult * charge(ally), cap - s["sup_hp"])
        hp = int(ally.get("hp", 0))
        new = min(int(ally.get("max_hp", hp)), hp + max(0, want))
        if new > hp:
            ally["hp"] = new
            s["sup_hp"] += new - hp
            logs.append(f"💚 Hồi {new - hp} HP cho **{name}** (SP QoH ≥ 0)")
    else:
        mult, per, cap = SUPPORT_SP
        want = min(per, mult * charge(ally), cap - s["sup_sp"])
        cur = int(ally.get("sanity", 0))
        new = min(int(ally.get("max_sanity", SP_DEFAULT_MAX)), cur + max(0, want))
        if new > cur:
            ally["sanity"] = new
            s["sup_sp"] += new - cur
            logs.append(f"💙 Hồi {new - cur} SP cho **{name}** (SP QoH < 0)")
    return logs


if __name__ == "__main__":
    N = kit.NAMES
    e = {"equip_key": kit.QOH_KEY, "sanity": 0}
    assert is_qoh(e) and not is_qoh({"equip_key": "x"})
    encounter_start(e)
    assert encounter_start(e) == [] and state(e)["lh_pot"] == 1 and state(e)["hyst"] == 1 and state(e)["arcana"] == 1
    turn_start(e)
    assert form(e) == "plus" and skills_for(e)[1] == N["1-1"]
    # Lượt 1: dùng 1-1 -> Count +3 ; xu 2 trúng -> +3 Count ; cuối lượt SP>=0 -> Hysteria 1->0, Count 6-1=5
    m = use_skill(e, N["1-1"])
    assert state(e)["lh_cnt"] == 3 and m["coin_power"] == 0
    on_hit(e, N["1-1"], 1, "q1"); assert state(e)["lh_cnt"] == 3
    on_hit(e, N["1-1"], 2, "q1"); assert state(e)["lh_cnt"] == 6
    turn_end(e, [N["1-1"]])
    assert state(e)["lh_cnt"] == 5 and state(e)["hyst"] == 0 and state(e)["arcana"] == 1
    # Mark: chỉ mục tiêu đầu tiên; có hiệu lực SAU turn_start
    turn_start(e)
    use_skill(e, N["2-1"])
    on_hit(e, N["2-1"], 2, "q2"); on_hit(e, N["2-1"], 2, "q3")
    assert state(e)["mark_pending"] == "q2" and mark_bonus(e, "q2") == 0
    turn_end(e, [N["2-1"]]); turn_start(e)
    assert mark_bonus(e, "q2") == 0.10 and mark_bonus(e, "q3") == 0 and mark_bonus(e, None) == 0
    # SP: 1-2 mất 5 SP, không dưới -40 ; SP<0 -> Hysteria +1 ; sang lượt sau là dạng minus
    e2 = {"equip_key": kit.QOH_KEY, "sanity": -37}
    encounter_start(e2); turn_start(e2)
    assert form(e2) == "minus" and skills_for(e2)[3] == N["3-2"]
    m = use_skill(e2, N["1-2"])
    assert sp(e2) == -40 and m["sp_loss"] == 5
    turn_end(e2, [N["1-2"]])
    assert state(e2)["hyst"] == 2
    # Arcana snap: 3 Arcana và SP>=-25 -> SP=-25 ; 3-2 hồi SP
    e3 = {"equip_key": kit.QOH_KEY, "sanity": 5}
    encounter_start(e3); state(e3)["arcana"] = 3
    turn_end(e3)
    assert sp(e3) == -25
    e4 = {"equip_key": kit.QOH_KEY, "sanity": -30}
    encounter_start(e4); turn_start(e4)
    use_skill(e4, N["3-2"])                 # mất 10 SP -> -40 ; hồi min(50, 80) = 50 -> 10
    turn_end(e4, [N["3-2"]])
    assert sp(e4) == 10, sp(e4)
    # Rapid Chant: 2 lần/lượt rồi reset
    e5 = {"equip_key": kit.QOH_KEY, "sanity": 0}
    encounter_start(e5); turn_start(e5)
    for _ in range(3):
        use_skill(e5, N["D"])
    assert state(e5)["lh_cnt"] == 8
    turn_start(e5); use_skill(e5, N["D"]); assert state(e5)["lh_cnt"] == 12
    # Count tối đa 20, tiêu cộng dồn -> Potency
    e6 = {"equip_key": kit.QOH_KEY, "sanity": 0}
    encounter_start(e6); state(e6)["lh_cnt"] = 19; use_skill(e6, N["3-1"]); assert state(e6)["lh_cnt"] <= 20
    print(badge(e6))
    # Support Passive: chỉ đồng đội ÍT Charge nhất; 2 lần/lượt; SP>=0 hồi HP, SP<0 hồi SP
    q = {"equip_key": kit.QOH_KEY, "sanity": 0}; encounter_start(q); turn_start(q)
    al = {1: {"name": "A", "hp": 50, "max_hp": 100, "sanity": 0}, 2: {"name": "B", "hp": 50, "max_hp": 100, "sanity": 0, "status": {"charge_cnt": 5}}}
    assert support_on_base_skill(q, 2, al) == [] and charge(al[2]) == 5          # B không phải ít Charge nhất
    r = support_on_base_skill(q, 1, al); assert charge(al[1]) == 2 and al[1]["hp"] == 54 and len(r) == 2   # +2 Charge, hồi 2x2=4 HP
    support_on_base_skill(q, 1, {1: al[1]}); assert state(q)["sup_uses"] == 2 and support_on_base_skill(q, 1, {1: al[1]}) == []   # hết 2 lần/lượt
    turn_start(q); state(q)["sup_uses"] == 0
    q["sanity"] = -10; al[1]["status"]["charge_cnt"] = 0; support_on_base_skill(q, 1, {1: al[1]}); assert al[1]["sanity"] == 2     # SP<0: hồi SP = Charge(2)
    assert image_for(q, "idle") == "" or image_for(q, "idle").startswith("http")
    v = {"equip_key": kit.QOH_KEY, "sanity": 5}; encounter_start(v); turn_start(v)
    assert form(v) == "plus" and view_form(v) == "plus"
    v["sanity"] = -3                                   # mất SP giữa lượt: cơ chế vẫn Plus, ảnh/hiển thị đã Minus
    assert form(v) == "plus" and view_form(v) == "minus" and image_for(v, "idle") == kit.image("idle", "minus") and "đổi thật" in badge(v)
    v["sanity"] = 0; assert view_form(v) == "plus"
    # E.G.O
    class R:
        def __init__(s, v): s.v = v
        def random(s): return s.v
    g = {"equip_key": kit.QOH_KEY, "sanity": 10}; encounter_start(g); turn_start(g)
    t = {"name": "Q"}; al = [{"name": "A", "hp": 50, "max_hp": 100}, {"name": "B", "hp": 90, "max_hp": 100}, {"name": "C", "hp": 10, "max_hp": 100}]
    ensure_status(g)["charge_pot"] = 3; ensure_status(g)["charge_cnt"] = 4
    r = ego_use(g, False, 1, t, al, rng=R(0.0))            # 2 ngửa: 21 + 26 = 47 ; AW 5+3 ; Count 4+2=6 -> hồi 6% ; Rupture min(4, 3-1)+1 (Plus)
    assert r["damage"] == 47 and r["atk_weight"] == 8 and t["status"]["rupture"] == 3, r
    assert al[2]["hp"] == 16 and al[0]["hp"] == 56 and al[1]["hp"] == 90 and state(g)["arcana"] == 2 and state(g)["mark_pending"] == 1
    assert charge_count(g["status"]) == 0
    g2 = {"equip_key": kit.QOH_KEY, "sanity": -10}; encounter_start(g2); turn_start(g2)
    ensure_status(g2)["charge_pot"] = 2; ensure_status(g2)["charge_cnt"] = 20; state(g2)["mark_target"] = 7
    t2 = {}
    r = ego_use(g2, True, 7, t2, rng=R(0.99))             # 2 sấp: 31 + 31 = 62 ; +50% (20 Count) +20% (Mark + Hysteria, Pot 2) ; AW 5+3
    assert r["damage"] == round(62 * 1.7) and r["atk_weight"] == 8 and state(g2)["hyst"] == 2, r
    assert charge_count(g2["status"]) == 2 and g2["status"]["charge_pot"] == 2        # tiêu 20 -> +2 Potency; rồi coin 1 +2 Count (Potency 0+2)
    print("qoh_state E.G.O: đạt")
    print("qoh_state: đạt")