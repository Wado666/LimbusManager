"""core/don_state.py — trạng thái riêng của Don Quixote [The Index Proxy - Effloresced E.G.O::Procuration]. THUẦN Python, không import discord.

Mirror core/rien_state.py (bản người chơi: begin_turn_player / end_turn) theo 5 passive trên wiki. Lưu trong entity["don"]:
  grace (0-9) · unlock (0-3) · karmic · effloresced · faith · shin · target (eid quái) · device (1-4) · marks · bộ đếm theo lượt.
Entity dùng các khoá có sẵn của bot: "sanity" (SP), "max_sanity" (mặc định 45), "hp"/"max_hp", "status" (dict Poise/Sinking...).

Luồng gọi (giống Rien):
  begin_turn(p, (floor, turn), enemies, disabled=...)      # đầu lượt
  note_aim / note_hit / heal_on_base_hit / attack_end      # trong lượt
  damage_bonus(p, skill, ...) / defense_shield(p)          # tính sát thương / Combat Start
  end_turn(p, defense_used=<tên Defense hoặc None>)        # cuối lượt (đã ÁP THẲNG SP/Grace/Karmic vào entity)

⚠️ CHƯA CÓ NGUỒN (xem docstring data/don_kit.py cho phần dữ liệu):
  • Điều kiện Prescript: [Device] III/IV của Don: wiki bạn gửi không ghi. I/II theo luật bot đã dùng cho Rien. III tạm = đánh trúng Target
    bằng skill CÓ Mark; IV tạm = hạ Target. Sửa ở device_executed().
  • Faith Beyond Question / Shin (心): số thật của Don Index (Speed, Offense/Defense Level, Poise, +% sát thương) — xem hằng số trong data/don_kit.py.
  • Karmic Consequence: dùng đúng bảng của Rien (Defense Level -1/10, Fragile mỗi 20, Clash Power Down mỗi 40), trần 100.
"""
from __future__ import annotations

import math
import random

from data import don_kit

GRACE_MAX = 9
KARMIC_CAP = 100
SP_MAX_DEFAULT = 45
SP_MIN = -45
ENTER_SP = 25              # đủ 25 SP thì vào Effloresced (Turn Start)
ENTER_COST = 15
EXEC_PLAIN = (4, 1)        # (SP hồi, Grace) khi thực thi Prescript thường
EXEC_TARGET = (8, 3)       # khi main target có The Prescript's Target
MISS_KARMIC = 5
BEEPER_PER_GRACE, BEEPER_CAP, BEEPER_AT9 = 0.02, 0.16, 0.20
ROMAN = {0: "—", 1: "I", 2: "II", 3: "III", 4: "IV"}


def _fresh() -> dict:
    return {"grace": 0, "unlock": 0, "karmic": 0, "pending_karmic": 0, "effloresced": False, "faith": False, "shin": False,
            "stamp": None, "ts_stamp": None, "turn_no": 0, "target": None, "target_name": None, "device": 1, "disabled": False,
            "attempted": False, "attempt_failed": False, "hit_target": False, "aimed": False, "attack_count": 0, "target_killed": False,
            "marked_hit": False, "marked_used": False, "use_counts": {}, "dash_names": [], "ego_hit": False, "s3_marked_hit": False, "all_dead": False, "marks": [], "marked_names": [], "heal_uses": 0, "heal_keys": [], "sp_loss_uses": 0, "defense_done": False,
            "recover_stagger": False, "karmic_def_down": 0}


def state(entity: dict) -> dict:
    s = entity.setdefault("don", _fresh())
    for k, v in _fresh().items():
        s.setdefault(k, v)
    return s


# ---------------------------------------------------------------- SP / Grace / Karmic / Unlock
def _sp(e: dict) -> int:
    return int(e.get("sanity", 0))


def heal_sp(e: dict, n: int) -> int:
    old = _sp(e)
    e["sanity"] = min(int(e.get("max_sanity", SP_MAX_DEFAULT)), old + int(n))
    return e["sanity"] - old


def lose_sp(e: dict, n: int, floor: int | None = None) -> int:
    old = _sp(e)
    e["sanity"] = max(SP_MIN if floor is None else max(SP_MIN, min(old, floor)), old - int(n))
    return old - e["sanity"]


def add_karmic(e: dict, n: int) -> int:
    s = state(e)
    s["karmic"] = max(0, min(KARMIC_CAP, s["karmic"] + int(n)))
    return s["karmic"]


def add_grace(e: dict, n: int) -> int:
    s = state(e)
    cap = don_kit.GRACE_CAP_BY_DEVICE.get(s["device"], GRACE_MAX)
    s["grace"] = max(0, min(cap, s["grace"] + int(n)))
    return s["grace"]


def unlock_stage(e: dict) -> int:
    return state(e)["unlock"]


def form(e: dict) -> str:
    return "effloresced" if state(e)["effloresced"] else "base"


def image_for(e: dict, kind: str = "idle") -> str:
    """Ảnh Don theo trạng thái hiện tại: Shin ghi đè idle (cả idle thường lẫn Effloresced); loại khác theo form."""
    return don_kit.image(kind, form(e), bool(state(e)["shin"]))


def _floor_grace(e: dict, stage: int) -> int:
    """Đưa Grace lên mốc 3/6/9 của bậc Unlock; trả số Grace vừa cộng thêm."""
    s = state(e)
    gap = max(0, 3 * stage - s["grace"])
    s["grace"] += gap
    return gap


def _enter_effloresced(e: dict) -> list[str]:
    """Trước khi trừ SP: hồi SP lên 25 và nhận Karmic = ceil(SP hồi / 5); rồi trừ 15 SP, vào trạng thái, nhận Faith Beyond Question."""
    s, logs = state(e), []
    if _sp(e) < ENTER_SP:
        healed = heal_sp(e, ENTER_SP - _sp(e))
        k = math.ceil(healed / 5)
        if k:
            add_karmic(e, k)
            logs.append(f"☄️ Hồi SP lên {ENTER_SP}: +{k} Karmic Consequence")
    lose_sp(e, ENTER_COST)
    s.update(effloresced=True, faith=True, recover_stagger=True)
    logs.append(f"🌸 **Effloresced E.G.O::Procuration** — trừ {ENTER_COST} SP, nhận Faith Beyond Question (SP còn {_sp(e)})")
    return logs


def _set_unlock(e: dict, new: int, logs: list[str]) -> bool:
    """Nâng Unlock lên `new` (chỉ tăng). True nếu đây là lần ĐẦU có Unlock I."""
    s = state(e)
    if new <= s["unlock"]:
        return False
    first = s["unlock"] == 0
    s["unlock"] = min(3, new)
    logs.append(f"🔓 Unlock {ROMAN[s['unlock']]}")
    return first


# ---------------------------------------------------------------- Prescript's Target / Mark / Device
def choose_enemy_target(e: dict, enemies: dict) -> int | None:
    """Prescript's Target = một quái ngẫu nhiên còn sống (Focused Encounter: một Part). Giữ Target cũ nếu còn sống."""
    s = state(e)
    alive = {k: v for k, v in (enemies or {}).items() if v.get("hp", 0) > 0}
    if not alive:
        s["target"] = None
        return None
    if s["target"] not in alive:
        s["target"] = random.choice(list(alive))
    return s["target"]


def set_enemy_target(e: dict, enemies: dict, eid: int) -> bool:
    v = (enemies or {}).get(eid)
    if v is None or v.get("hp", 0) <= 0:
        return False
    state(e)["target"] = eid
    return True


def choose_marks(dash: list[tuple[int, str]], unlock: int, rng=None) -> list[int]:
    """Mark of the Prescript: tối đa 2 skill trên Dashboard, mỗi Slot 1 mark. Unlock II+: ưu tiên Skill 3. Trả chỉ số ô Dashboard."""
    rng = rng or random
    idx = list(range(len(dash)))
    rng.shuffle(idx)
    if unlock >= 2:
        idx.sort(key=lambda i: dash[i][0] != 3)      # sort ổn định: Skill 3 lên trước, còn lại giữ thứ tự ngẫu nhiên
    return sorted(idx[:2])


def consume_mark(e: dict, skill_name: str) -> bool:
    """Mỗi LẦN dùng skill chiếm 1 ô Dashboard (thứ tự: lần k của skill đó = ô thứ k mang tên đó, x3/x2/x1).
    Trả True nếu ô đó đang mang Mark of the Prescript. Hết ô (dùng quá Amt) hoặc không có Mark -> False."""
    s = state(e)
    idx = [i for i, n in enumerate(s["dash_names"]) if n == skill_name]
    k = s["use_counts"].get(skill_name, 0)
    s["use_counts"][skill_name] = k + 1
    return k < len(idx) and idx[k] in s["marks"]


def is_marked(e: dict, skill_name: str, slot_index: int | None = None) -> bool:
    s = state(e)
    return (slot_index in s["marks"]) if slot_index is not None else (skill_name in s["marked_names"])


DEVICE_TEXT = {1: "dùng skill có Mark of the Prescript (hoặc trúng bằng skill đó)",
               2: "đánh trúng Prescript's Target bằng skill có Mark of the Prescript",
               3: "trúng Target bằng E.G.O Awakening (đang Effloresced: Skill 3 có Mark)",
               4: "hạ hết kẻ địch"}


def note_aim(e: dict, on_target: bool, marked: bool = False) -> None:
    s = state(e)
    s["attack_count"] += 1
    if marked:
        s["marked_used"] = True
    if on_target:
        s["aimed"] = True


def note_hit(e: dict, target_id, killed: bool = False, marked: bool = False, ego: bool = False, slot: int | None = None) -> bool:
    """Đòn thật sự trúng. Trả True nếu là lần ĐẦU trong lượt trúng Target (bắn embed Clear)."""
    s = state(e)
    first = False
    if target_id is not None and target_id == s["target"]:
        first = not s["hit_target"]
        s["hit_target"] = True
        s["marked_hit"] = s["marked_hit"] or marked
        s["ego_hit"] = s["ego_hit"] or ego
        s["s3_marked_hit"] = s["s3_marked_hit"] or (marked and slot == 3)
        s["target_killed"] = s["target_killed"] or killed
    return first


def note_all_dead(e: dict) -> None:
    """[Device] IV: hạ hết kẻ địch."""
    state(e)["all_dead"] = True


def device_executed(e: dict) -> bool:
    """Điều kiện theo wiki: I = dùng/trúng bằng skill có Mark; II = trúng Target bằng skill có Mark;
    III = trúng Target bằng E.G.O Awakening (hoặc đang Effloresced: Skill 3 có Mark trúng); IV = hạ hết kẻ địch."""
    s = state(e)
    d = s["device"]
    if d == 1:
        return bool(s["marked_used"] or s["marked_hit"])
    if d == 2:
        return bool(s["marked_hit"])
    if d == 3:
        return bool(s["ego_hit"] or (s["effloresced"] and s["s3_marked_hit"]))
    return bool(s["all_dead"])


def device_directive(e: dict, target_name: str | None = None, tag: str | None = None) -> str:
    s = state(e)
    if target_name:
        s["target_name"] = target_name
    name = target_name or s.get("target_name")
    who = f"**{name}**" + (f" ({tag})" if tag else "") if name else "**Prescript's Target**"
    d = s["device"]
    done = device_executed(e)
    return (f"📟 **Prescript: [Device] {ROMAN[d]}** — Chỉ thị: {DEVICE_TEXT[d].replace('Prescript' + chr(39) + 's Target', who, 1)}.\n"
            f"{'✅ Đã đạt' if done else '⬜ Chưa đạt'} · ✔ hồi {EXEC_PLAIN[0]}/{EXEC_TARGET[0]} SP, +{EXEC_PLAIN[1]}/{EXEC_TARGET[1]} Grace"
            f" · ✖ +{MISS_KARMIC} Karmic" + (" (miễn ở Unlock III)" if s["unlock"] >= 3 else ""))


# ---------------------------------------------------------------- vòng đời lượt
def begin_turn(e: dict, stamp, enemies: dict, disabled: bool = False, dash: list | None = None) -> list[str]:
    """[Turn Start]. `disabled` = đang Staggered / Immobilized / Panic / E.G.O Corrosion: bỏ Device, Target, Mark và bước kiểm tra Prescript."""
    s = state(e)
    if _same(s["stamp"], stamp):
        return []
    s["stamp"] = stamp
    logs = []
    s["turn_no"] += 1
    s.update(hit_target=False, aimed=False, attack_count=0, target_killed=False, marked_hit=False, heal_uses=0, heal_keys=[],
             sp_loss_uses=0, defense_done=False, use_counts={}, dash_names=[], marked_used=False, ego_hit=False, s3_marked_hit=False, all_dead=False, _clear_shown=False, attempted=False, attempt_failed=False, marks=[], marked_names=[], disabled=bool(disabled))
    if s["pending_karmic"]:
        add_karmic(e, s["pending_karmic"])
        logs.append(f"☄️ Nhận {s['pending_karmic']} Karmic Consequence (từ Unlock/Grace lượt trước)")
        s["pending_karmic"] = 0
    if s["effloresced"] and _sp(e) <= 0:
        s.update(effloresced=False, faith=False)
        logs.append("🌸 SP ≤ 0 — thoát Effloresced E.G.O::Procuration (về skill thường)")
    elif not s["effloresced"] and s["unlock"] >= 1 and _sp(e) >= ENTER_SP and not disabled:
        logs += _enter_effloresced(e)
    if disabled:
        logs.append("⛔ Không nhận Prescript lượt này (Stagger/Immobilized/Panic/Corrosion)")
        return logs
    s["device"] = min(4, 1 + s["unlock"])
    tgt = choose_enemy_target(e, enemies)
    s["attempted"] = True
    s["attempt_failed"] = tgt is None
    if tgt is not None:
        logs.append(f"📜 Prescript's Target: **{enemies[tgt]['name']}** (Q{tgt})")
    logs.append(device_directive(e, enemies[tgt]["name"] if tgt is not None else None, f"Q{tgt}" if tgt is not None else None))
    dash = dash if dash is not None else don_kit.dashboard(form(e))
    s["marks"] = choose_marks(dash, s["unlock"])
    s["marked_names"] = sorted({dash[i][1] for i in s["marks"]})
    s["dash_names"] = [n for _, n in dash]
    logs.append("🔷 Mark of the Prescript: " + ", ".join(s["marked_names"]))
    if s["unlock"] >= 3 and not s["shin"]:
        s["shin"] = True
        logs.append("👁️ Nhận **Shin (心) - Procuration**")
    return logs


def _same(a, b) -> bool:
    if a is None or b is None:
        return a is b
    try:
        return tuple(a) == tuple(b)
    except TypeError:
        return a == b


def end_turn(e: dict, defense_used: str | None = None) -> dict:
    """[Turn End]. ÁP THẲNG SP/Grace/Karmic/Unlock vào entity. Trả {"logs","executed","entered_effloresced"}."""
    s, logs = state(e), []
    out = {"logs": logs, "executed": False, "entered_effloresced": False}
    if not s["disabled"]:
        if device_executed(e):
            sp, g = EXEC_TARGET if (s["hit_target"] or s["aimed"]) else EXEC_PLAIN
            healed = heal_sp(e, sp)
            add_grace(e, g)
            out["executed"] = True
            logs.append(f"📜 Undertake Prescript ✅ [Device] {ROMAN[s['device']]} — hồi {healed} SP, +{g} Grace (Grace {s['grace']})")
        else:
            if s["unlock"] < 3 and not s["attempt_failed"]:
                add_karmic(e, MISS_KARMIC)
                logs.append(f"📜 Prescript KHÔNG thực thi — +{MISS_KARMIC} Karmic ({s['karmic']})")
            else:
                logs.append("📜 Prescript KHÔNG thực thi — không nhận Karmic")
    if defense_used and not s["defense_done"]:
        s["defense_done"] = True
        logs += _defense_turn_end(e, defense_used)
    by_grace = sum(1 for t in (3, 6, 9) if s["grace"] >= t)
    first_unlock = _set_unlock(e, by_grace, logs)
    if first_unlock and not s["effloresced"]:
        logs += _enter_effloresced(e)
        out["entered_effloresced"] = True
    return out


def _defense_turn_end(e: dict, name: str) -> list[str]:
    """[Turn End] của Defense (data/don_kit.py): Fabric = nhận Unlock I nếu chưa có; Compulsory Unlock = Unlock +1 nếu đang dưới III."""
    s, logs = state(e), []
    kind = don_kit.skill(name).get("turn_end") if name in don_kit.ALL else None
    if kind == "gain_unlock_1" and s["unlock"] == 0:
        first = _set_unlock(e, 1, logs)
        gap = _floor_grace(e, 1)
        s["pending_karmic"] += 5 * gap
        logs.append(f"🛡️ {name}: Grace -> 3, lượt sau +{5 * gap} Karmic")
        if first and not s["effloresced"]:
            logs += _enter_effloresced(e)
    elif kind == "unlock_up" and 0 < s["unlock"] < 3:
        _set_unlock(e, s["unlock"] + 1, logs)
        gap = _floor_grace(e, s["unlock"])
        s["pending_karmic"] += 5 * gap
        logs.append(f"🛡️ {name}: Grace -> {s['grace']}, lượt sau +{5 * gap} Karmic")
    return logs


# ---------------------------------------------------------------- trong lượt
def heal_on_base_hit(e: dict, skill_name: str, target_id, use_id=None) -> int:
    """[On Hit] Base Skill vào Prescript's Target: hồi 3 SP + phần theo Unlock (1 lần/skill, 2 lần/lượt). Trả SP hồi."""
    s = state(e)
    key = use_id if use_id is not None else skill_name
    if (not don_kit.is_base_attack(skill_name) or target_id is None or target_id != s["target"] or key in s["heal_keys"]
            or s["heal_uses"] >= don_kit.BASE_HEAL_PER_TURN):
        return 0
    s["heal_keys"].append(key)
    s["heal_uses"] += 1
    return heal_sp(e, don_kit.BASE_HEAL + don_kit.UNLOCK_EXTRA_HEAL[s["unlock"]])


def attack_end(e: dict, skill_name: str) -> int:
    """[Attack End] Lose N SP của skill Effloresced (tối đa 2 lần/lượt). Trả SP đã mất."""
    s = state(e)
    sl = don_kit.ALL.get(skill_name, {}).get("sp_loss")
    if not sl or s["sp_loss_uses"] >= sl[1]:
        return 0
    s["sp_loss_uses"] += 1
    return lose_sp(e, sl[0], don_kit.FAITH_SP_FLOOR if s["faith"] else None)


def passive_damage_bonus(e: dict, marked: bool, is_base_skill: bool = True) -> float:
    """The Great Magicked Beeper Knoweth My Desire!: Skill có Mark +2%/Grace (max 16%); đủ 9 Grace thì Base Skill +20% THAY THẾ."""
    g = state(e)["grace"]
    if g >= GRACE_MAX and is_base_skill:
        return BEEPER_AT9
    return min(BEEPER_CAP, BEEPER_PER_GRACE * g) if marked else 0.0


def shin_damage_bonus(e: dict, skill_name: str) -> float:
    """Shin (心) - Procuration: Base Skill +(% HP đã mất / 2)%, tối đa 40%."""
    if not state(e)["shin"] or not don_kit.is_base_attack(skill_name) or not e.get("max_hp"):
        return 0.0
    lost = max(0.0, 1.0 - e.get("hp", 0) / e["max_hp"])
    return min(don_kit.SHIN_DMG_CAP, lost / 2)


def offense_level_bonus(e: dict) -> int:
    """Grace (+1 mỗi 3 Stack) + Faith (+2) + Shin (+1)."""
    s = state(e)
    return (s["grace"] // don_kit.GRACE_OFFENSE_STEP + (don_kit.OFFENSE_FAITH if s["faith"] else 0)
            + (don_kit.OFFENSE_SHIN if s["shin"] else 0))


def defense_level_bonus(e: dict) -> int:
    s = state(e)
    return (don_kit.UNLOCK_DEF_LEVEL[s["unlock"]] - s["karmic_def_down"]
            + (don_kit.DEFENSE_FAITH if s["faith"] else 0) + (don_kit.DEFENSE_SHIN if s["shin"] else 0))


def poise_gain_bonus(e: dict, skill_name: str = "") -> tuple[int, int]:
    """(Potency thêm, Count thêm) mỗi lần BASE Skill cho Poise: Faith +1 Potency; Shin +1 Potency và +1 Count."""
    s = state(e)
    if skill_name and not don_kit.is_base_attack(skill_name):
        return (0, 0)
    return ((don_kit.POISE_POT_FAITH if s["faith"] else 0) + (don_kit.POISE_POT_SHIN if s["shin"] else 0),
            don_kit.POISE_CNT_SHIN if s["shin"] else 0)


def speed_bonus(e: dict) -> int:
    s = state(e)
    return (don_kit.SPEED_FAITH if s["faith"] else 0) + (don_kit.SPEED_SHIN if s["shin"] else 0)


def adjust_fx(e: dict, name: str, fx: list[dict]) -> list[dict]:
    """Faith/Shin: Base Skill nhận thêm Poise mỗi lần cho Poise (Potency + Count cộng chung, như rien_state.adjust_fx). Trả list mới."""
    pe = sum(poise_gain_bonus(e, name))
    if not pe:
        return fx
    return [({**x, "amount": x.get("amount", 0) + pe} if x.get("do") == "gain_poise" else x) for x in fx]


def combat_end(e: dict) -> int:
    """[Combat End]: Unlock I/II/III hồi 5/10/15 SP."""
    return heal_sp(e, don_kit.UNLOCK_COMBAT_END_SP[state(e)["unlock"]])


def damage_bonus(e: dict, skill_name: str, marked: bool, coin: int | None = None, crit: bool = False) -> float:
    """Tổng +% sát thương CỘNG DỒN (skill + Unlock + xu + Crit + passive). Caller nhân (1 + bonus)."""
    s = state(e)
    st = e.get("status", {})
    m = don_kit.skill_mods(skill_name, s["unlock"], marked, st.get("poise", e.get("poise", 0)), 0)
    b = m["dmg"] + (m["crit_dmg"] if crit else 0.0) + (m["coin_dmg"].get(coin, 0.0) if coin else 0.0)
    return b + passive_damage_bonus(e, marked, don_kit.is_base_attack(skill_name)) + shin_damage_bonus(e, skill_name)


def defense_shield(e: dict) -> int:
    """Fabric [Combat Start]: Shield = 15% max HP, trừ 1.5% mỗi 5 Karmic, từ 50 Karmic không nhận."""
    d = don_kit.skill(don_kit.NAMES["D1"])
    k = state(e)["karmic"]
    if k >= d["shield_off_karmic"]:
        return 0
    pct = max(0.0, d["shield_pct"] - d["shield_cut_per_5_karmic"] * (k // 5))
    return int(e.get("max_hp", 0) * pct)


def turn_start_effects(e: dict, stamp=None) -> list[str]:
    """Karmic Consequence (wiki, Don): Turn Start nhận 1 Defense Level Down mỗi 10 Stack và 1 Fragile mỗi 20 Stack (tối đa 100). Gọi SAU promote_next_turn."""
    s = state(e)
    if stamp is not None:
        if _same(s["ts_stamp"], stamp):
            return []
        s["ts_stamp"] = stamp
    st = e.setdefault("status", {})
    k = s["karmic"]
    s["karmic_def_down"] = k // 10
    fr = k // 20
    if fr:
        st["frag_pot"] = min(10, st.get("frag_pot", 0) + fr)
    return [f"☄️ Karmic {k}: Defense Level -{k // 10}" + (f", +{fr} Fragile" if fr else "")] if k >= 10 else []


# ---------------------------------------------------------------- Support Passive
def support_heal(healer_id, allies: dict, is_plus=None, is_index=None, can_heal=None) -> tuple | None:
    """This, too, is the Grace of the Great Magicked Beeper! — [Combat Start] hồi 15 SP cho đồng đội ít SP nhất (ưu tiên Plus Coin);
    thuộc The Index thì +1 Damage Up. Trả (id, log) hoặc None. `allies` = {pid: entity}; callable tuỳ chọn nhận entity."""
    pool = {k: v for k, v in allies.items() if k != healer_id and v.get("hp", 1) > 0 and (can_heal is None or can_heal(v))}
    if not pool:
        return None
    plus = {k: v for k, v in pool.items() if is_plus and is_plus(v)}
    pick = min((plus or pool).items(), key=lambda kv: _sp(kv[1]))
    pid, ally = pick
    healed = heal_sp(ally, don_kit.SUPPORT_HEAL)
    txt = f"💚 Support Passive: hồi {healed} SP cho **{ally.get('name', pid)}**"
    if is_index and is_index(ally):
        st = ally.setdefault("status", {})
        st["dmg_up"] = st.get("dmg_up", 0) + 1
        txt += " (+1 Damage Up)"
    return pid, txt


# ---------------------------------------------------------------- UI
def flowered_ids(owners) -> set:
    return {state(o)["target"] for o in owners if o.get("hp", 0) > 0 and state(o).get("target") is not None}


def _bar(n: int, cap: int) -> str:
    n = max(0, min(cap, int(n)))
    return "▰" * n + "▱" * (cap - n)


def passive_badge(e: dict, enemies: dict | None = None) -> str:
    s = state(e)
    g = s["grace"]
    lines = []
    if s["target"] is not None and enemies and s["target"] in enemies:
        lines.append(f"📜 **Prescript's Target:** {enemies[s['target']]['name']} (Q{s['target']})")
    bonus = f"+{BEEPER_AT9:.0%} Base Skill" if g >= GRACE_MAX else f"+{min(BEEPER_CAP, BEEPER_PER_GRACE * g):.0%} skill có Mark"
    lines.append(f"🕊️ **Grace of the Prescript** {_bar(g, GRACE_MAX)} {g}/{GRACE_MAX} · {bonus}")
    lines.append(f"🔓 Unlock {ROMAN[s['unlock']] if s['unlock'] else 'chưa có'} · ☄️ Karmic {s['karmic']}/{KARMIC_CAP}")
    if s["marked_names"]:
        lines.append("🔷 Mark: " + ", ".join(s["marked_names"]))
    extra = []
    if s["effloresced"]:
        extra.append("🌸 **Effloresced E.G.O::Procuration**")
    if s["faith"]:
        extra.append("🙏 Faith Beyond Question")
    if s["shin"]:
        extra.append("👁️ Shin (心) - Procuration")
    if extra:
        lines.append(" · ".join(extra))
    if s["attempted"]:
        lines.append(device_directive(e))
    return "\n".join(lines)


if __name__ == "__main__":
    K = don_kit.NAMES
    en = {1: {"name": "Q1", "hp": 50}, 2: {"name": "Q2", "hp": 10}}
    p = {"sanity": 20, "hp": 100, "max_hp": 200}
    # --- Turn 1: Unlock 0, Device I, trúng Target -> 8 SP, +3 Grace -> Unlock I -> vào Effloresced
    lg = begin_turn(p, (1, 1), en)
    s = state(p)
    assert s["device"] == 1 and s["target"] in (1, 2) and len(s["marks"]) == 2 and begin_turn(p, (1, 1), en) == []
    note_aim(p, True, marked=True); note_hit(p, s["target"], marked=True)
    assert heal_on_base_hit(p, K["1-1"], s["target"]) == 3 and heal_on_base_hit(p, K["1-1"], s["target"]) == 0     # 1 lần/skill
    assert heal_on_base_hit(p, K["2-1"], s["target"], use_id="b") == 3 and heal_on_base_hit(p, K["3-1"], s["target"], use_id="c") == 0   # 2 lần/lượt
    sp_before = _sp(p)
    o = end_turn(p)
    assert o["executed"] and s["grace"] == 3 and s["unlock"] == 1 and s["effloresced"] and o["entered_effloresced"] and s["faith"]
    assert _sp(p) == sp_before + 8 - ENTER_COST and s["recover_stagger"] and form(p) == "effloresced"
    # --- vào Effloresced khi SP thấp: hồi lên 25, Karmic = ceil(healed/5)
    q = {"sanity": 0}; add_grace(q, 3)
    lg = []; _set_unlock(q, 1, lg); _enter_effloresced(q)
    assert _sp(q) == 10 and state(q)["karmic"] == 5 and state(q)["effloresced"]            # healed 25 -> ceil(25/5)=5, rồi -15
    # --- Turn 2: Unlock I -> Device II; SP < 25 không vào lại; SP <= 0 thoát
    begin_turn(p, (1, 2), en); assert s["device"] == 2 and s["effloresced"]
    p["sanity"] = 0; begin_turn(p, (1, 3), en); assert not s["effloresced"] and not s["faith"] and form(p) == "base"
    # --- Turn Start: có Unlock, SP >= 25 -> trừ 15, vào lại
    p["sanity"] = 30; begin_turn(p, (1, 4), en); assert s["effloresced"] and _sp(p) == 15
    # --- không thực thi: +5 Karmic (Unlock < III); Unlock III thì không
    z = {"sanity": 10}; begin_turn(z, (1, 1), en); k0 = state(z)["karmic"]; end_turn(z); assert state(z)["karmic"] == k0 + 5
    y = {"sanity": 10}; state(y)["unlock"] = 3; begin_turn(y, (1, 1), en); end_turn(y); assert state(y)["karmic"] == 0
    # --- không có quái để nhắm: không Karmic; disabled: không check
    x = {"sanity": 10}; begin_turn(x, (1, 1), {}); end_turn(x); assert state(x)["karmic"] == 0
    d = {"sanity": 10}; lg = begin_turn(d, (1, 1), en, disabled=True); assert state(d)["marks"] == [] and end_turn(d)["executed"] is False and state(d)["karmic"] == 0
    # --- Defense Fabric (Turn End): chưa Unlock -> Unlock I, Grace 3, +15 Karmic lượt sau (5 x 3), vào Effloresced
    f = {"sanity": 30, "max_hp": 100}; begin_turn(f, (1, 1), en); end_turn(f, defense_used=K["D1"])
    assert state(f)["unlock"] == 1 and state(f)["grace"] == 3 and state(f)["pending_karmic"] == 15 and state(f)["effloresced"]
    begin_turn(f, (1, 2), en); assert state(f)["karmic"] >= 15 and state(f)["pending_karmic"] == 0
    # --- Device theo wiki + Faith/Shin/level
    w = {"sanity": 10, "hp": 50, "max_hp": 100}; st = state(w); st["device"] = 2
    st["marked_used"] = True; assert not device_executed(w); st["marked_hit"] = True; assert device_executed(w)
    st["device"] = 3; assert not device_executed(w); st["effloresced"] = True; st["s3_marked_hit"] = True; assert device_executed(w)
    st["device"] = 4; assert not device_executed(w); note_all_dead(w); assert device_executed(w)
    st["shin"] = True; assert abs(shin_damage_bonus(w, K["1-1"]) - 0.25) < 1e-9 and shin_damage_bonus(w, K["D1"]) == 0
    st["grace"] = 7; st["unlock"] = 2; assert offense_level_bonus(w) == 2 + 1 and defense_level_bonus(w) == 2 + 1 and speed_bonus(w) == 2 and poise_gain_bonus(w) == (1, 1)
    st["faith"] = True; assert adjust_fx(w, K["1-1"], [{"do": "gain_poise", "amount": 2}])[0]["amount"] == 2 + 3 and adjust_fx(w, K["1-2"], [{"do": "gain_poise", "amount": 2}])[0]["amount"] == 5 and adjust_fx(w, K["D1"], [{"do": "gain_poise", "amount": 2}])[0]["amount"] == 2; w["sanity"] = -10; attack_end(w, K["2-2"]); assert w["sanity"] == -15; assert speed_bonus(w) == 3 and offense_level_bonus(w) == 2 + 1 + 2 and defense_level_bonus(w) == 2 + 1 + 2 and poise_gain_bonus(w) == (2, 1)
    w["sanity"] = 0; assert combat_end(w) == 10
    st["device"] = 1; add_grace(w, 9); assert st["grace"] == 3
    # --- Mark theo ô Dashboard: dùng hết 6 ô thì đúng 2 ô có Mark
    m = {"sanity": 10}; begin_turn(m, (9, 9), en); sm = state(m)
    got = [consume_mark(m, n) for n in sm["dash_names"]]
    assert sum(got) == 2 and consume_mark(m, K["1-1"]) is False and len(sm["dash_names"]) == 6
    # --- Karmic: chỉ Defense Level Down + Fragile
    kk = {"sanity": 10}; state(kk)["karmic"] = 45; lg = turn_start_effects(kk, (1, 1))
    assert state(kk)["karmic_def_down"] == 4 and kk["status"]["frag_pot"] == 2 and "pwr_down" not in kk["status"]
    state(kk)["unlock"] = 3; assert defense_level_bonus(kk) == 3 - 4  # chưa Faith/Shin
    # --- Defense 2 Compulsory Unlock: Unlock 1 -> 2, Grace lên 6, Karmic 5 x 3
    c = {"sanity": 30}; state(c).update(unlock=1, grace=3, effloresced=True); begin_turn(c, (1, 1), en); end_turn(c, defense_used=K["D2"])
    assert state(c)["unlock"] == 2 and state(c)["grace"] == 6 and state(c)["pending_karmic"] == 15
    m = {"sanity": 30}; state(m).update(unlock=3, grace=9); begin_turn(m, (1, 1), en); end_turn(m, defense_used=K["D2"]); assert state(m)["unlock"] == 3 and state(m)["pending_karmic"] == 0
    # --- Mark: Unlock II+ ưu tiên Skill 3
    dash = don_kit.dashboard("base")
    assert all(5 in choose_marks(dash, 2) for _ in range(30)) and len(choose_marks(dash, 0)) == 2
    # --- Beeper passive
    g4 = {"don": {"grace": 4}}; g9 = {"don": {"grace": 9}}
    assert abs(passive_damage_bonus(g4, True) - 0.08) < 1e-9 and passive_damage_bonus(g4, False) == 0 and passive_damage_bonus(g9, False) == 0.20
    assert passive_damage_bonus({"don": {"grace": 8}}, True) == 0.16 and passive_damage_bonus(g9, True) == 0.20
    t = {"don": {"grace": 9, "unlock": 3}, "status": {"poise": 4}}
    assert abs(damage_bonus(t, K["3-1"], True, coin=2, crit=True) - (0.60 + 0.40 + 1.20 + 0.20)) < 1e-9
    # --- Shield Fabric: 15% max HP, -1.5% mỗi 5 Karmic, 50+ = 0
    assert defense_shield({"max_hp": 200}) == 30 and defense_shield({"max_hp": 200, "don": {"karmic": 20}}) == 18 and defense_shield({"max_hp": 200, "don": {"karmic": 50}}) == 0
    # --- Attack End (2 lần/lượt)
    a = {"sanity": 30}; assert attack_end(a, K["3-2"]) == 15 and attack_end(a, K["2-2"]) == 6 and attack_end(a, K["1-2"]) == 0 and _sp(a) == 9 and attack_end(a, K["1-1"]) == 0
    # --- Karmic effects
    kk = {"don": {"karmic": 45}}; lgk = turn_start_effects(kk, (1, 1)); assert kk["status"]["frag_pot"] == 2 and "pwr_down" not in kk["status"] and state(kk)["karmic_def_down"] == 4 and lgk
    # --- Support passive
    al = {1: {"name": "A", "sanity": 10, "hp": 5}, 2: {"name": "B", "sanity": 5, "hp": 5, "plus": True}, 3: {"name": "Don", "sanity": 0, "hp": 5}}
    r = support_heal(3, al, is_plus=lambda v: v.get("plus"), is_index=lambda v: True)
    assert r[0] == 2 and al[2]["sanity"] == 20 and al[2]["status"]["dmg_up"] == 1 and support_heal(3, {3: al[3]}) is None
    assert "Grace of the Prescript" in passive_badge(p, en) and flowered_ids([p]) == {state(p)["target"]}
    print("don_state: đạt")