"""core/sword_rodion_state.py — trạng thái riêng của "Lobotomy E.G.O::The Sword Sharpened with Tears Rodion". THUẦN Python, không import discord.

Lưu ở entity["sword"] = {tears, prot, pierce, pierce_cbt, tear, tear_fired, consumed, ...   # tài nguyên (cùng khoá data/sword_rodion_kit.py)
                         form, started, pwr_up, dmg_up, cp_up, protection, _used_def}.
SP đọc/ghi ở entity["sanity"] (cùng khoá dungeon_battle đang dùng cho SP). Mẫu theo core/qoh_state.py.

Vòng đời một lượt (nơi gọi — dungeon_battle — chỉ cần gọi đúng mốc):
  turn_start(e)                       đầu lượt: chốt DẠNG theo SP (blessing/despair), cấp Sword, Tear-sharpened +Deep Tears, [Combat Start] của passive
  m = use_skill(e, name, target_sink) khi DỰNG profile: [On Use] (tiêu Deep Tears, +Power), trừ SP; m = base_power/coin_power/clash_power/final_power/dmg/...
  m = before_attack(e, name, target, n_coins)   Piercing Sword -> Sinking; Tear-sharpened nổ ở xu cuối (xấp xỉ theo skill)
  on_hit(e, name, coin_no, target)    mỗi xu [On Hit]: +Deep Tears; Despair xu đầu +Sinking Count
  attack_end(e, name, defeated)       [Attack End] hoàn Deep Tears
  turn_end(e, used_defense)           cuối lượt: Tear-sharpened mất SP, nổ -> reset/hồi SP, Sword hết hạn
Sát thương cuối = (1 + m["dmg"] + passive_bonus(e) [+ ba["dmg"]]) x ...  (cộng dồn các nguồn %, như qoh_state).
"""
from __future__ import annotations

from data import sword_rodion_kit as kit
from core.status_effects import ensure_status, gain_sink, DAMAGE_UP_BONUS_PER_STACK


def _fresh() -> dict:
    return {**kit.fresh_resources(), "form": "blessing", "started": False,
            "pwr_up": 0, "dmg_up": 0, "cp_up": 0, "protection": 0, "_used_def": False, "_ba_done": False}


def state(entity: dict) -> dict:
    s = entity.setdefault("sword", _fresh())
    for k, v in _fresh().items():
        s.setdefault(k, v)
    return s


def is_sword(entity: dict | None) -> bool:
    return bool(entity) and (entity.get("equip_key") or entity.get("identity_key")) == kit.SWORD_KEY


def sp(entity: dict) -> int:
    return int(entity.get("sanity", 0))


def _set_sp(entity: dict, v: int) -> None:
    entity["sanity"] = max(kit.SP_MIN, min(kit.SP_MAX, int(v)))


def form(entity: dict) -> str:
    """Dạng ĐANG áp dụng (chốt ở Turn Start): 'blessing' (SP>=0) hoặc 'despair' (SP<0)."""
    return state(entity)["form"]


def view_form(entity: dict) -> str:
    """Dạng theo SP TỨC THỜI (chỉ để HIỂN THỊ: ảnh, /id, badge). Cơ chế vẫn theo form() — chốt ở Turn Start."""
    return kit.form_of_sp(sp(entity))


def skills_for(entity: dict) -> dict[int, str]:
    return kit.form_skills(form(entity))


def defense_for(entity: dict) -> dict:
    return kit.defense_for(form(entity))


def turn_start(entity: dict) -> list[str]:
    s = state(entity)
    old = s["form"]
    r = kit.turn_start(s, sp(entity))
    s["form"] = r["form"]
    s["_used_def"], s["_ba_done"] = False, False
    g = kit.combat_start(s, r["form"])
    # [Combat Start] của passive: lưu trong state, áp lúc dựng profile (use_skill) — tránh bị promote_next_turn ghi đè đầu lượt.
    s["pwr_up"] = g["power_up"] + g["pierce_power_up"]
    s["dmg_up"], s["cp_up"], s["protection"] = g["damage_up"], g["clash_power_up"], g["protection"]
    logs = list(r["logs"])
    if r["form"] != old and s["started"]:
        logs.append("🛡️ Blessing (dùng Skill Plus-Coin)" if r["form"] == "blessing" else "🌑 Despair (dùng Skill Minus-Coin)")
    s["started"] = True
    bits = [f"{n} {lab}" for n, lab in ((g["protection"], "Protection"), (g["clash_power_up"], "Clash Power Up"),
                                        (g["damage_up"], "Damage Up"), (s["pwr_up"], "Power Up")) if n]
    if bits:
        logs.append("[Combat Start] " + ", ".join(bits))
    return logs


def use_skill(entity: dict, name: str, target_sink: int = 0) -> dict:
    """[On Use] (tiêu Deep Tears...) + buff đứng của passive; trừ SP (không dưới -40). Trả mods của kit.on_use() đã cộng thêm
    Power Up (coin_power), Clash Power Up (clash_power), Damage Up (dmg), Support Passive (despair)."""
    s = state(entity)
    m = kit.on_use(name, s, sp(entity), target_sink)
    if name in kit.SKILLS:
        if s["pwr_up"]:
            m["coin_power"] += s["pwr_up"]
            m["logs"].append(f"Power Up {s['pwr_up']}: Coin Power +{s['pwr_up']}")
        if s["dmg_up"]:
            d = min(1.0, DAMAGE_UP_BONUS_PER_STACK * s["dmg_up"])
            m["dmg"] += d
            m["logs"].append(f"Damage Up {s['dmg_up']}: +{d:.0%} sát thương")
    if s["cp_up"]:
        m["clash_power"] += s["cp_up"]
        m["logs"].append(f"Clash Power Up {s['cp_up']}: Clash Power +{s['cp_up']}")
    if m["sp_loss"]:
        old = sp(entity)
        _set_sp(entity, kit.sp_after_loss(old, m["sp_loss"]))
        if sp(entity) != old:
            m["logs"].append(f"[On Use] Mất {old - sp(entity)} SP (SP {sp(entity)})")
    if name in kit.DEFENSES:
        s["_used_def"] = True
    return m


def before_attack(entity: dict, name: str, target: dict | None, n_coins: int, per_coin: bool = False) -> dict:
    """Trước khi Base Attack Skill trúng (gọi 1 lần/skill): Piercing Sword -> Sinking lên mục tiêu; đủ 3 Tear-sharpened -> nổ:
    3 Sinking + 3 Sinking Count và +50% sát thương CỦA XU CUỐI (xấp xỉ: +50%/n_coins cho cả skill vì bot chưa có hook theo xu).
    per_coin=True: KHÔNG chia đều — trả "burst_dmg" (+50%) để nơi gọi gán đúng cho XU CUỐI qua coin_hook; "dmg" chỉ còn 0.
    Trả {"dmg", "burst_dmg", "had_tear", "logs"}; had_tear = đang có Tear-sharpened TRƯỚC khi nổ (cho +20% xu 3 của Arcana Pierce).
    Skill không phải Base Attack -> rỗng."""
    out = {"dmg": 0.0, "burst_dmg": 0.0, "had_tear": False, "logs": []}
    if name not in kit.SKILLS:
        return out
    s = state(entity)
    ts = ensure_status(target) if target is not None else None
    n = kit.before_hit_piercing(s, final_skill_final_coin=False)
    if n and ts is not None:
        gain_sink(ts, n)
        out["logs"].append(f"[Piercing Sword] Tiêu {n} -> gây {n} Sinking")
    out["had_tear"] = s["tear"] > 0
    b = kit.final_coin_burst(s)
    if b:
        if ts is not None:
            gain_sink(ts, b["sink"], b["count"])
        if per_coin:
            out["burst_dmg"] = b["dmg"]
        else:
            out["dmg"] += b["dmg"] / max(1, int(n_coins))
        out["logs"].append(f"[Tear-sharpened] Nổ ở xu cuối: {b['sink']} Sinking + {b['count']} Sinking Count, +{b['dmg']:.0%} sát thương xu đó")
    return out


def coin_bonus(entity: dict, name: str, coin_no: int, burst_fired: bool, had_tear: bool) -> float:
    """+% sát thương RIÊNG của xu `coin_no` (1-based): Arcana Pierce xu 3 +20% nếu có / vừa tiêu Tear-sharpened."""
    return kit.coin_dmg_bonus(name, int(coin_no), state(entity), consumed_tear_now=burst_fired, had_tear=had_tear)


def reuse_for(entity: dict, name: str, burst_fired: bool):
    """Arcana: Tear and Pierce xu 3: tiêu Tear-sharpened bằng xu này -> Reuse xu 3 một lần (1 lần/lượt). Trả (xu, lần) hoặc None."""
    return kit.reuse_for(name, state(entity), burst_fired)


def on_hit(entity: dict, name: str, coin_no: int, target: dict | None = None) -> list[str]:
    """[On Hit] của xu `coin_no` (1-based): +Deep Tears; Despair: xu ĐẦU của Base Attack Skill gây +Sinking Count (1 lần/lượt)."""
    s, logs = state(entity), []
    for e in kit.custom_hit_events(name, s).get(int(coin_no), []):
        logs.append(kit.apply_hit_event(e, s).replace("[On Hit]", f"Xu {coin_no} [On Hit]"))
    if name in kit.SKILLS and int(coin_no) == 1 and target is not None:
        n = kit.despair_first_coin_sink(s, sp(entity)) if form(entity) == "despair" else 0
        if n:
            gain_sink(ensure_status(target), 0, n)
            logs.append(f"Xu 1 [Despair] +{n} Sinking Count")
    return [l for l in logs if l]


def attack_end(entity: dict, name: str, target_defeated: bool = False) -> list[str]:
    return kit.attack_end(name, state(entity), target_defeated)


def passive_bonus(entity: dict) -> float:
    """+% sát thương Base Attack Skill từ passive: Tear-sharpened (+10%/stack, max 30%) + Despair (+(-SP/2)%, max 20%)."""
    return kit.passive_damage(state(entity), form(entity), sp(entity))


def damage_taken_mult(entity: dict) -> float:
    """Blessing: nhận -(SP/2)% sát thương từ đòn tấn công (max 20%)."""
    return kit.damage_taken_mult(form(entity), sp(entity))


def clash_end_sink(entity: dict) -> int:
    """Khi Clash kết thúc: Blessing +2 Sinking, Despair +1 Sinking Count (cộng +1 mỗi 20 |SP|, max +2) lên đối thủ — 1 lần/lượt. Trả số Sinking."""
    s = state(entity)
    return kit.blessing_clash_end_sink(s, sp(entity)) if form(entity) == "blessing" else kit.despair_clash_end_sink(s, sp(entity))


def hit_taken_sink(entity: dict) -> int:
    """Blessing: khi bị đánh gây 2 Sinking (+1 mỗi 20 SP, max +2) lên kẻ tấn công — 1 lần/lượt. Despair -> 0."""
    return kit.blessing_on_hit_sink(state(entity), sp(entity)) if form(entity) == "blessing" else 0


def offense_level_bonus(entity: dict) -> int:
    """Piercing Sword: +1 Offense Level mỗi stack (max 5). Stack còn lại ở thời điểm tính (Sword bị tiêu khi gây Sinking), nên dùng bản chốt ở Combat Start."""
    return min(kit.SWORD_MAX, int(state(entity).get("pierce_cbt", 0)))


def defense_level_bonus(entity: dict) -> int:
    """Protecting Sword: +1 Defense Level mỗi stack (max 5)."""
    return min(kit.SWORD_MAX, int(state(entity).get("prot", 0)))


def aggro_slots(entity: dict, n_slots: int, synced: bool = True) -> list[float]:
    """Aggro của từng Ô hành động của Rodion (mặc định mỗi Ô = 1): Protecting Sword +(stack x 3) (max 15) cho Ô TRÁI NHẤT,
    Piercing Sword -(stack x 0.15) (max 0.75) cho MỌI Ô. synced=False: chưa tới [Turn Start] của lượt này (VD quái chọn mục tiêu
    cuối lượt trước) -> đoán số Sword sẽ được cấp từ SP hiện tại thay vì đọc stack cũ. Trả list độ dài n_slots, mỗi giá trị >= 0."""
    s = state(entity)
    if synced:
        prot, pierce = int(s["prot"]), int(s["pierce"])
    else:
        v = sp(entity)
        prot = min(kit.SWORD_MAX, max(0, v) // kit.SWORD_SP_STEP)
        pierce = min(kit.SWORD_MAX, max(0, -v) // kit.SWORD_SP_STEP) if v < 0 else 0
    m = kit.aggro_mod({"prot": prot, "pierce": pierce})
    w = [max(0.0, 1.0 + m["all_slots"]) for _ in range(max(1, int(n_slots)))]
    w[0] = max(0.0, w[0] + m["leftmost"])
    return w


def damage_sp(entity: dict, amount: int) -> int:
    """Bị đánh SP (KHÔNG dùng cho tiêu SP kiểu E.G.O): áp Whispers of the Betrayed Knight (giữ -44, 1 lần/Encounter). Trả SP mới."""
    _set_sp(entity, kit.guard_sp_damage(state(entity), sp(entity) - int(amount)))
    return sp(entity)


def turn_end(entity: dict, panic_or_corrosion: bool = False) -> list[str]:
    s = state(entity)
    r = kit.turn_end(s, sp(entity), used_defense=bool(s.get("_used_def")), panic_or_corrosion=panic_or_corrosion)
    _set_sp(entity, r["sp"])
    s["_used_def"] = False
    s["pwr_up"] = s["dmg_up"] = s["cp_up"] = s["protection"] = 0
    return r["logs"]


def badge(entity: dict) -> str:
    s = state(entity)
    f = "🛡️ Blessing" if view_form(entity) == "blessing" else "🌑 Despair"
    if view_form(entity) != form(entity):
        f += " (đổi thật ở đầu lượt sau)"
    sw = f"🛡️ Protecting {s['prot']}" if form(entity) == "blessing" else f"🗡️ Piercing {s['pierce']}"
    return f"{f} · 💧 Deep Tears {s['tears']}/{kit.TEARS_MAX} · {sw} · ✨ Tear-sharpened {s['tear']}/{kit.TS_MAX} · SP {sp(entity)}"


def image_for(entity: dict, kind: str = "idle") -> str:
    """Ảnh theo dạng của SP TỨC THỜI. Chưa điền URL -> "" (nơi gọi rơi về ảnh mặc định)."""
    return kit.image(kind, view_form(entity))


def skill_image(entity: dict, name: str) -> str:
    return kit.skill_image(name)


if __name__ == "__main__":
    e = {"equip_key": kit.SWORD_KEY, "sanity": 24}
    assert is_sword(e) and view_form(e) == "blessing"
    turn_start(e)
    s = state(e)
    assert form(e) == "blessing" and s["prot"] == 3 and s["protection"] == 1
    m = use_skill(e, kit.NAMES["1-1"], target_sink=6)          # Sinking 6+ -> Coin Power +1 ; 3 Protecting -> Clash Power +1
    assert m["coin_power"] == 1 and m["clash_power"] == 1 and sp(e) == 24
    tgt = {}
    assert on_hit(e, kit.NAMES["1-1"], 2, tgt) and s["tears"] == 3            # 2 + 1 (3 Protecting // 2)
    # Despair: SP -35 -> 4 Piercing Sword; Piercing tiêu 1 -> 1 Sinking; xu đầu +Sinking Count (1 + 35//20 = 2)
    d = {"equip_key": kit.SWORD_KEY, "sanity": -35}
    turn_start(d)
    sd = state(d)
    assert form(d) == "despair" and sd["pierce"] == 4 and sd["pierce_cbt"] == 4
    m = use_skill(d, kit.NAMES["1-2"], target_sink=9)
    assert m["final_power"] == 3 and sp(d) == -40 and passive_bonus(d) > 0.17
    t2 = {}
    ba = before_attack(d, kit.NAMES["1-2"], t2, 2)
    assert t2["status"]["sink"] == 1 and sd["pierce"] == 3
    on_hit(d, kit.NAMES["1-2"], 1, t2)
    assert t2["status"]["sink"] == 1 and t2["status"]["sink_count"] == 4   # SP đã -40 -> 1 + 40//20 = 3 Sinking Count (+1 Count sẵn có từ Piercing)
    # Tear-sharpened nổ
    sd["tear"] = 3
    ba = before_attack(d, kit.NAMES["1-2"], t2, 2)
    assert abs(ba["dmg"] - 0.25) < 1e-9 and sd["tear_fired"] == 1
    lg = turn_end(d)
    assert sp(d) == 30 and sd["pierce"] == 0
    # Defense -> Turn End +1 Tear-sharpened
    f = {"equip_key": kit.SWORD_KEY, "sanity": 30}
    turn_start(f)
    use_skill(f, kit.NAMES["D1"])
    assert state(f)["tears"] == 5
    turn_end(f)
    assert state(f)["tear"] == 1 and sp(f) == 15
    assert damage_sp({"sanity": -40, **{}} if False else f, 0) == 15
    # per-coin: burst_dmg tách riêng, Arcana Pierce xu 3 +20%, Arcana: Tear and Pierce Reuse xu 3
    p = {"equip_key": kit.SWORD_KEY, "sanity": 24}
    turn_start(p)
    sp_ = state(p)
    sp_["tear"] = 3
    ba = before_attack(p, kit.NAMES["3-1"], {}, 3, per_coin=True)
    assert ba["dmg"] == 0.0 and abs(ba["burst_dmg"] - 0.5) < 1e-9 and ba["had_tear"] and sp_["tear"] == 0
    assert coin_bonus(p, kit.NAMES["3-1"], 3, True, ba["had_tear"]) == 0.20 and coin_bonus(p, kit.NAMES["3-1"], 2, True, True) == 0.0
    assert reuse_for(p, kit.NAMES["3-2"], True) == (3, 1) and reuse_for(p, kit.NAMES["3-2"], True) is None   # 1 lần/lượt
    assert reuse_for(p, kit.NAMES["3-1"], True) is None
    # Aggro: Blessing SP 24 -> 3 Protecting -> Ô trái 1+9, Ô khác 1; Despair SP -35 -> 4 Piercing -> mọi Ô 0.4
    ag = {"equip_key": kit.SWORD_KEY, "sanity": 24}
    assert aggro_slots(ag, 3, synced=False) == [10.0, 1.0, 1.0]
    assert aggro_slots({"equip_key": kit.SWORD_KEY, "sanity": 45}, 2, synced=False) == [16.0, 1.0]
    assert all(abs(x - 0.4) < 1e-9 for x in aggro_slots({"equip_key": kit.SWORD_KEY, "sanity": -35}, 2, synced=False))
    assert all(abs(x - 0.25) < 1e-9 for x in aggro_slots({"equip_key": kit.SWORD_KEY, "sanity": -45}, 2, synced=False))
    # Whispers: SP -> -45 giữ -44 (1 lần/Encounter), lần sau xuống -45
    w = {"equip_key": kit.SWORD_KEY, "sanity": -30}
    state(w)
    assert damage_sp(w, 15) == -44 and damage_sp(w, 5) == -45
    assert badge(e) and image_for(e, "idle") == "" and skill_image(e, kit.NAMES["1-1"]) == ""
    print("sword_rodion_state: đạt")