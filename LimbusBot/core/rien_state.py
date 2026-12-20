"""core/rien_state.py — trạng thái riêng của Rien (boss) theo wiki Rien/Enemy. THUẦN Python, không import discord.

Lưu trong entity["rien"] = {"fortuna": int, "indulgence": bool, "phase_turns": int}.
  • Fortuna: mỗi 20 stack -1 Clash Power của Furioso; >=75 / >=150 làm mất [Clash Win] (rien_kit fortuna_off)
    và vũ khí cùng loại ít xuất hiện hơn (rien_kit.weapon_weights).
  • Indulgence in Prescripts (Phase 2): cứ 2 lượt kể từ lượt sau khi đổi phase thì có. Skill 4 xu có `indulgence`:
    mọi xu Unbreakable; Clash với skill khác loại / không phải Ryōshū: Coin Power +2 & +50% sát thương;
    thua trước skill cùng loại / Ryōshū: Coin Power -2 & -50% sát thương; không gây Stagger, không kích Sinking.
  • Mới: Prescript [Device] I-IV (device_executed), Shin, Karmic (turn_start_effects), Mask/Sizzling, 9 vũ khí (apply_weapon_hit).
  • Unlock: wiki ghi passive "Oracle Device [Caduceus] - Full Unlock" nên coi Unlock Stage = 3 (UNLOCK_STAGE).
"""
from __future__ import annotations

UNLOCK_STAGE = 3
INDULGENCE_EVERY = 2
INDULGENCE_COIN_POWER = 2
INDULGENCE_DAMAGE = 0.50
DOT_TAKEN_MULT = 0.25   # Phase 2 (Rien, the Father [Imitation]): -75% sát thương từ Tremor, Rupture, Sinking (wiki Rien/Enemy)
DOT_TAKEN_MULT_P1 = 0.50   # Phase 1 (Rien, The Index Nursefather): -50%


def _fresh() -> dict:
    return {"fortuna": 0, "indulgence": False, "phase_turns": 0, "turn_no": 0, "skill_idx": 0, "stamp": None,
            "target": None, "target_name": None, "hermes": 0, "hermes_seen": [], "furioso_turn": False, "powerful_used": False,
            "executed": False, "grace": 0, "ind_lost": [], "sizzling": 0, "lost_clash": False, "remember_lost": False, "pending_sp_loss": 0,
            "unlock": 0, "pending_karmic": 0, "pending_unlock_heal": 0, "cur_skill": None,
            "mask": True, "shin": False, "device": 1, "hit_target": False, "aimed": False, "attack_count": 0,
            "target_killed": False, "clear_shown": False, "wp_uses": {}, "off_up": 0, "off_up_next": 0, "karmic_def_down": 0, "ts_stamp": None}


def state(entity: dict) -> dict:
    s = entity.setdefault("rien", _fresh())
    for k, v in _fresh().items():
        s.setdefault(k, v)
    return s


def fortuna(entity: dict) -> int:
    return state(entity)["fortuna"]


def fortuna_cap(entity: dict) -> int:
    """Karmic Consequence tối đa 100 (Phase 1) / 200 (Phase 2, [Fortuna]) — wiki Unique Status Effects."""
    return 200 if entity.get("phase", 1) == 2 else 100


def add_fortuna(entity: dict, n: int) -> int:
    s = state(entity)
    s["fortuna"] = max(0, min(fortuna_cap(entity), s["fortuna"] + int(n)))
    return s["fortuna"]


def enter_phase2(entity: dict) -> None:
    """Đổi phase: Fortuna = 10 (wiki), bỏ Indulgence, đếm lượt lại từ 0."""
    s = state(entity)
    had_mask = s.get("mask", False)
    s.update(fortuna=min(200, s["fortuna"] + 10), indulgence=False, phase_turns=0, turn_no=0, hermes=0, hermes_seen=[], target=None,
             unlock=3, pending_karmic=0, shin=True, mask=False, device=0, wp_uses={})
    if had_mask:   # wiki: Rien's Mask -> Sizzling Wound (1 stack)
        s["sizzling"] = max(1, s.get("sizzling", 0))


def turn_start(entity: dict) -> list[str]:
    """(Giữ tên cũ) đếm lượt Phase 2 và bật Indulgence mỗi INDULGENCE_EVERY lượt. begin_turn() gọi hàm này."""
    s = state(entity)
    s["phase_turns"] += 1
    s["indulgence"] = (s["phase_turns"] % INDULGENCE_EVERY == 0)
    return ["🕷️ Rien nhận **Indulgence in Prescripts**!"] if s["indulgence"] else []


# ---------------------------------------------------------------------------
# Rotation skill (wiki Rien/Enemy, mục Behavior). Hàng chọn theo lượt, cột theo thứ tự Ô.
# ---------------------------------------------------------------------------
_S = {"slam": "Slam Down with Weight, Topple the Body", "lay": "Lay Vertical The End, Insert Up to the Wick",
      "side": "Lay the Blade on its Side, Slice Like a Severed Breath", "swing": "Swing to Fell, Have it Meet the Ground",
      "aim": "Aim Toward a Point, Let it Echo Within", "carve": "Carve at a Low Slant, Peel What Remains",
      "destroy": "Destroy the Sound, Crush Flat the Thought", "stab": "Stab the Silence's Heart, Penetrate the Memory",
      "stab2": "Stab the Heart of Silence, Penetrate the Memory", "temper": "With Tempered Secret, Cut the Form",
      "temper2": "With Tempered Secret, Sever the Form",
      "remember": "Remember This, Sweetheart? Only You Can Clash Against This Move."}
_TAIL = ["side", "lay", "slam"]
ROTATION_P1 = [
    ["carve", "aim", "swing"] + _TAIL, ["destroy", "aim", "swing"] + _TAIL,
    ["stab", "carve", "swing"] + _TAIL, ["temper", "carve", "aim"] + _TAIL,
]
ROTATION_P2 = [
    ["destroy", "aim", "swing"] + _TAIL, ["stab2", "carve", "swing"] + _TAIL,
    ["remember", "temper2", "stab2", "destroy", "slam", "slam"], ["temper", "carve", "aim"] + _TAIL,
]
INDULGENCE_PATTERN = ["remember", "temper2", "stab2", "destroy", "side", "slam"]
# Wiki: "At 25% or lower HP, gain a new pattern" nhưng KHÔNG ghi pattern nào -> SỐ TỰ ĐẶT: Phase 2-2 luôn dùng pattern Indulgence
# (Remember This -> Tempered -> Stab -> Destroy -> Lay the Blade -> Slam). Đặt False để tắt.
SUB2_ALWAYS_PATTERN = True
POWERFUL = {1: "Furioso-Replica", 2: "Furioso [Crescendo]", 3: "Furioso [Lacrimosa-Crescendo]"}
INDULGENCE_SKILLS = {_S["destroy"], _S["stab"], _S["stab2"], _S["temper"], _S["temper2"]}   # 3 skill có hiệu ứng Indulgence
REMEMBER = _S["remember"]
GRACE_MAX = 9
# Số theo từng Phase (Phase 1 = video/wiki bản Phase 1, Phase 2 = wiki Rien/Enemy).
P1 = dict(grace_per=0.025, grace_cap=0.20, grace9=0.30, exec_sp=10, exec_grace=3, miss_karmic=8, miss_power_up=1,
          miss_grace_loss=0, powerful_fragile=1, powerful_power_down=2, unopposed_taken=0.50)
P2 = dict(grace_per=0.05, grace_cap=0.40, grace9=0.50, exec_sp=15, exec_grace=1, miss_karmic=10, miss_power_up=2,
          miss_grace_loss=1, powerful_fragile=2, powerful_power_down=3, unopposed_taken=0.25)


def cfg(entity: dict) -> dict:
    return P2 if entity.get("phase", 1) == 2 else P1
POISE_CAP = 10   # khớp models.POISE_MAX
HERMES_MAX = 9


def stage(entity: dict) -> int:
    """1 = Phase 1, 2 = Phase 2-1, 3 = Phase 2-2 (khớp rien_kit.identity_skills_text)."""
    if entity.get("phase", 1) != 2:
        return 1
    return 3 if entity.get("sub_phase", 1) == 2 else 2


def _same_stamp(a, b) -> bool:
    """Stamp là tuple (tầng, lượt) nhưng sau khi nạp lại từ save_state.json (bot restart) nó thành list -> so sánh theo tuple."""
    if a is None or b is None:
        return a is b
    try:
        return tuple(a) == tuple(b)
    except TypeError:
        return a == b


def begin_turn(entity: dict, stamp, players: dict, is_ryoshu) -> list[str]:
    """Gọi ở Ô đầu tiên của Rien mỗi lượt. `players` = {pid: player dict}. `stamp` = (tầng, lượt) để không tính 2 lần.
    Việc làm: chọn Prescript's Target, Protection theo Grace, chu kỳ 4 lượt của Procuration [Hermes] (Phase 2),
    quyết định lượt Furioso (Procuration đủ 9)."""
    s = state(entity)
    s["skill_idx"] = 0
    if _same_stamp(s["stamp"], stamp):
        return []
    s["stamp"] = stamp
    logs = []
    s["turn_no"] += 1
    s.update(executed=False, powerful_used=False, furioso_turn=False, lost_clash=False, ind_lost=[], remember_lost=False,
             hit_target=False, aimed=False, attack_count=0, target_killed=False, clear_shown=False, wp_uses={})
    if s["pending_karmic"]:
        add_fortuna(entity, s["pending_karmic"])
        logs.append(f"🕷️ Unlock: nhận {s['pending_karmic']} Karmic Consequence")
        s["pending_karmic"] = 0
    if entity.get("phase", 1) != 2 and s["turn_no"] >= 5 and (s["turn_no"] - 5) % 4 == 0 and s["hermes"] < HERMES_MAX:
        gained = HERMES_MAX - s["hermes"]          # Phase 1: Turn 5 Start rồi mỗi 4 lượt
        s["hermes"] = HERMES_MAX
        add_fortuna(entity, gained * 5)
        logs.append(f"🕷️ Procuration [Hermes] dồn lên {HERMES_MAX}, Karmic +{gained * 5}")
    if entity.get("phase", 1) == 2:
        logs += turn_start(entity)
        if s["phase_turns"] % 4 == 0 and s["hermes"] < HERMES_MAX:
            gained = HERMES_MAX - s["hermes"]
            s["hermes"] = HERMES_MAX
            add_fortuna(entity, gained * 5)
            logs.append(f"🕷️ Procuration [Hermes] dồn lên {HERMES_MAX}, Fortuna +{gained * 5}")
    tgt = choose_target(entity, players, is_ryoshu, new_turn=True)
    _tname = players[tgt]["name"] if tgt is not None and tgt in players else None
    if tgt is not None:
        logs.append(f"📜 Prescript's Target: **{_tname}**")
    s["device"] = 0 if entity.get("phase", 1) == 2 else min(4, 1 + s["unlock"])
    logs.append(device_directive(entity, _tname))
    prot = max(0, min(s["grace"], GRACE_MAX) - fortuna(entity) // 20) if entity.get("phase", 1) == 2 else 0
    if prot:
        st = entity.setdefault("status", {})
        st["shield"] = st.get("shield", 0) + prot
        logs.append(f"🛡️ Grace of the Prescript {s['grace']}: +{prot} Protection")
    if s["hermes"] >= HERMES_MAX:
        s["furioso_turn"] = True
        s["hermes_seen"] = []
        logs.append("🕷️ Procuration [Hermes] 9/9 — Rien chuẩn bị đòn mạnh!")
    return logs


def choose_target(entity: dict, players: dict, is_ryoshu, new_turn: bool = False):
    """Prescript's Target: Sinner không phải Ryōshū ngẫu nhiên; chết thì chọn người ít HP nhất (ưu tiên HP > 1);
    hết Sinner khác thì Ryōshū. Trả pid hoặc None."""
    import random
    s = state(entity)
    alive = {pid: p for pid, p in players.items() if p.get("hp", 0) > 0}
    if not alive:
        return None
    others = {pid: p for pid, p in alive.items() if not is_ryoshu(p)}
    cur = s["target"]
    if cur in alive and (not is_ryoshu(alive[cur]) or not others):
        return cur
    pool = others or alive
    if new_turn and cur is None:
        s["target"] = random.choice(list(pool))
    else:
        big = {pid: p for pid, p in pool.items() if p.get("hp", 0) > 1} or pool
        s["target"] = min(big, key=lambda k: big[k].get("hp", 0)) if cur is not None else random.choice(list(pool))
    return s["target"]


def pick_skill(entity: dict) -> str | None:
    """Skill của Ô kế tiếp. Lượt Furioso: Ô đầu = Furioso, các Ô sau = None (Furioso [Attack End] End this turn)."""
    s = state(entity)
    j = s["skill_idx"]
    s["skill_idx"] += 1
    stg = stage(entity)
    if s["furioso_turn"]:
        if j > 0:
            return None
        s["powerful_used"] = True
        s["hermes"] = 0
        return POWERFUL[stg]
    if stg == 1:
        row = ROTATION_P1[(s["turn_no"] - 1) % 4]
    elif (s["indulgence"] or (stg == 3 and SUB2_ALWAYS_PATTERN)) and s["hermes"] < HERMES_MAX:
        row = INDULGENCE_PATTERN
    else:
        row = ROTATION_P2[(s["turn_no"] - 1) % 4]
    name = _S[row[j % len(row)]]
    s["cur_skill"] = name
    if name not in s["hermes_seen"]:
        s["hermes_seen"].append(name)
        s["hermes"] = min(HERMES_MAX, s["hermes"] + 1)
    if stg == 1:   # Phase 1: [Combat End] hồi 10/20/30 SP theo bậc Unlock mỗi skill dùng (trả ở end_turn)
        from data import rien_kit
        s["pending_unlock_heal"] = s.get("pending_unlock_heal", 0) + rien_kit.unlock_sp_heal(1, s["unlock"])
    return name


def player_skill_gate(entity: dict, skill_name: str) -> bool:
    """Rien NGƯỜI CHƠI: Furioso (skill mạnh) chỉ dùng được khi đủ HERMES_MAX Procuration [Hermes]; skill khác luôn dùng được."""
    if skill_name in POWERFUL.values():
        return state(entity)["hermes"] >= HERMES_MAX
    return True


def note_player_skill(entity: dict, skill_name: str) -> None:
    """Rien NGƯỜI CHƠI vừa dùng skill: Furioso -> Hermes về 0 (và làm mới danh sách skill đã dùng);
    skill khác loại chưa dùng trong chu kỳ này -> +1 Hermes (tối đa HERMES_MAX)."""
    s = state(entity)
    if skill_name in POWERFUL.values():
        s["hermes"] = 0
        s["hermes_seen"] = []
        s["powerful_used"] = True
        return
    if skill_name not in s["hermes_seen"]:
        s["hermes_seen"].append(skill_name)
        s["hermes"] = min(HERMES_MAX, s["hermes"] + 1)


DEVICE_TEXT = {1: "đánh trúng Prescript's Target trong lượt (Grace tối đa 3)",
               2: "đánh trúng Target, hoặc 4+ đòn trong lượt (Grace tối đa 6)",
               3: "dùng đòn mạnh với 9 loại vũ khí khác nhau (Grace tối đa 9)",
               4: "hạ Prescript's Target trước khi Prescript kế tới"}
DEVICE_GRACE_CAP = {0: 9, 1: 3, 2: 6, 3: 9, 4: 9}


DEVICE_ROMAN = {0: "Warning", 1: "I", 2: "II", 3: "III", 4: "IV"}


def _device_level(entity: dict) -> int:
    """0 = Warning (Phase 2), 1-4 = Device I-IV (Phase 1, = 1 + bậc Unlock)."""
    if entity.get("phase", 1) == 2:
        return 0
    return max(1, min(4, state(entity)["device"] or 1))


def device_directive(entity: dict, target_name: str | None = None, tag: str | None = None, progress: bool = True) -> str:
    """CHỈ THỊ CỤ THỂ của Prescript: [Device] lượt này bắt Rien phải LÀM GÌ để được "thực thi" (khớp device_executed()),
    kèm tiến độ và phần thưởng / hậu quả. `target_name` = tên Prescript's Target (None -> dùng tên đã nhớ), `tag` = "Q2"
    cho Rien người chơi (Target là quái). Thuần chữ, không đổi state (trừ việc nhớ tên Target)."""
    s = state(entity)
    if target_name:
        s["target_name"] = target_name
    name = target_name or s.get("target_name")
    who = f"**{name}**" + (f" ({tag})" if tag else "") if name else "**Prescript's Target**"
    d = _device_level(entity)
    hit = bool(s["hit_target"] or s["aimed"])
    n = s["attack_count"]
    if d in (0, 1):
        task, done, note = f"ĐÁNH TRÚNG {who} ít nhất 1 đòn trong lượt này", hit, ""
    elif d == 2:
        task = f"ĐÁNH TRÚNG {who}, HOẶC ra từ **4 đòn tấn công** trở lên trong lượt này"
        done, note = hit or n >= 4, f"đòn {min(n, 4)}/4"
    elif d == 3:
        task = f"DÙNG ĐÒN MẠNH (**{POWERFUL[stage(entity)]}**, đủ 9 vũ khí khác nhau) trong lượt này — cần Procuration [Hermes] 9/9"
        done, note = bool(s["powerful_used"]), f"Hermes {s['hermes']}/{HERMES_MAX}"
    else:
        task = f"HẠ GỤC {who} (HP về 0) trong lượt này, trước khi Prescript kế tới"
        done, note = bool(s["target_killed"]), ""
    c = cfg(entity)
    head = f"📟 **Prescript: [Device] {DEVICE_ROMAN[d]}** — Chỉ thị: {task}."
    if not progress:
        return head
    state_txt = ("✅ Đã đạt" if done else "⬜ Chưa đạt") + (f" ({note})" if note else "")
    return (f"{head}\n{state_txt} · ✔ Làm được: hồi {c['exec_sp']} SP, +{c['exec_grace']} Grace"
            f" · ✖ Không: +{c['miss_karmic']} Karmic, Target nhận {c['miss_power_up']} Power Up")


def note_aim(entity: dict, on_target: bool) -> None:
    """Rien vừa ra 1 đòn tấn công (đếm cho [Device] II); `on_target` = nhắm Prescript's Target."""
    s = state(entity)
    s["attack_count"] += 1
    if on_target:
        s["aimed"] = True


def note_hit(entity: dict, target_id, killed: bool = False) -> bool:
    """Đòn của Rien thật sự trúng (sát thương > 0; Block/Evade hết sát thương thì nơi gọi không gọi hàm này) `target_id`
    — xác nhận Prescript's Target bị đánh / bị hạ. Trả True nếu đây là LẦN ĐẦU trong lượt trúng Target (để bắn embed Clear)."""
    s = state(entity)
    first = False
    if target_id is not None and target_id == s.get("target"):
        first = not s["hit_target"]
        s["hit_target"] = True
        if killed:
            s["target_killed"] = True
    return first


def device_executed(entity: dict) -> bool:
    """Prescript: [Device] của lượt này có được thực thi không (wiki Unique Status Effects).
    I: trúng Target | II: trúng Target hoặc 4+ đòn | III: dùng đòn mạnh (9 vũ khí khác nhau) | IV: hạ Target ⚠️ (wiki chỉ ghi
    "Eliminate all obstacles" — bot hiểu là hạ Prescript's Target trong lượt) | Phase 2 Warning: ưu tiên đánh Target."""
    s = state(entity)
    hit = s["hit_target"] or s["aimed"]
    if entity.get("phase", 1) == 2 or s["device"] == 0:
        return hit
    d = s["device"]
    if d == 1:
        return hit
    if d == 2:
        return hit or s["attack_count"] >= 4
    if d == 3:
        return bool(s["powerful_used"])
    return bool(s["target_killed"])


def take_clear(entity: dict) -> bool:
    """True đúng 1 lần/lượt, ngay lúc Prescript [Device] của lượt này THẬT SỰ hoàn thành (device_executed()).
    Dùng để bắn embed "Clear": trúng Target mà Device chưa đạt (VD III cần đòn mạnh, IV cần hạ Target) thì chưa hiện."""
    s = state(entity)
    if s.get("clear_shown") or not device_executed(entity):
        return False
    s["clear_shown"] = True
    return True


def clear_text(entity: dict, target_name: str | None = None, tag: str | None = None) -> str:
    """Dòng mô tả Prescript vừa hoàn thành, theo đúng Device của lượt (khớp device_directive())."""
    s = state(entity)
    name = target_name or s.get("target_name")
    who = f"**{name}**" + (f" ({tag})" if tag else "") if name else "**Prescript's Target**"
    d = _device_level(entity)
    if d in (0, 1):
        what = f"đánh trúng {who}"
    elif d == 2:
        what = f"đánh trúng {who}" if (s["hit_target"] or s["aimed"]) else "ra từ **4 đòn tấn công** trong lượt"
    elif d == 3:
        what = f"dùng đòn mạnh **{POWERFUL[stage(entity)]}**"
    else:
        what = f"hạ gục {who}"
    return f"Prescript **[Device] {DEVICE_ROMAN[d]}**: {what}"


def grace_cap(entity: dict) -> int:
    return GRACE_MAX if entity.get("phase", 1) == 2 else DEVICE_GRACE_CAP.get(state(entity)["device"], GRACE_MAX)


def has_shin(entity: dict) -> bool:
    return bool(state(entity)["shin"])


def level_mod(entity: dict) -> int:
    """Rien's Mask (Phase 1) / Sizzling Wound: Offense Level -5, Defense Level -5 (không nhân theo stack)."""
    s = state(entity)
    return -5 if ((s["mask"] and entity.get("phase", 1) != 2) or s["sizzling"] > 0) else 0


def offense_level_mod(entity: dict) -> int:
    """Chênh Offense Level của Rien: Mask/Sizzling (-5) + Offense Level Up từ vũ khí (bastard sword)."""
    return level_mod(entity) + int(state(entity)["off_up"])


def burn_bleed_taken_mult(entity: dict, burn: bool, bleed: bool) -> float:
    """Rien nhận thêm sát thương từ skill gây Burn/Bleed: Mask +5% (cả hai +7.5%); Sizzling +10%/stack (cả hai +15%/stack)."""
    if not (burn or bleed):
        return 1.0
    s, both = state(entity), (burn and bleed)
    m = 1.0
    if s["mask"] and entity.get("phase", 1) != 2:
        m += 0.075 if both else 0.05
    n = min(5, int(s["sizzling"]))
    if n:
        m += n * (0.15 if both else 0.10)
    return m


def shin_damage_mult(entity: dict, target_sanity) -> float:
    """Shin: nếu SP của Rien > SP mục tiêu thì +1% sát thương mỗi 2 SP chênh (tối đa 30%)."""
    if not has_shin(entity):
        return 1.0
    diff = int(entity.get("sanity", 0)) - int(target_sanity or 0)
    return 1.0 + min(0.30, max(0, diff) // 2 * 0.01)


def adjust_fx(entity: dict, fx: list[dict]) -> list[dict]:
    """Chỉnh hiệu ứng skill theo trạng thái Rien: Shin +1 Poise Potency & Count mỗi lần nhận Poise (= +2 cộng chung);
    Indulgence in Prescripts +2 Sinking Potency & Count mỗi lần gây Sinking (= +4 cộng chung). Trả list mới."""
    s = state(entity)
    pe, se = (2 if s["shin"] else 0), (4 if s["indulgence"] else 0)
    if not (pe or se):
        return fx
    out = []
    for e in fx:
        if pe and e.get("do") == "gain_poise":
            e = {**e, "amount": e.get("amount", 0) + pe}
        elif se and e.get("do") == "inflict_status" and e.get("status") in ("sink", "sinking") and e.get("when") in ("on_hit", "heads_hit"):
            e = {**e, "amount": e.get("amount", 0) + se}
        out.append(e)
    return out


def turn_start_effects(entity: dict, stamp=None) -> list[str]:
    """[Turn Start] Gọi SAU promote_next_turn (hiệu ứng áp thẳng vào lượt này): Karmic (Defense Level Down mỗi 10, Fragile mỗi 20,
    Clash Power Down mỗi 40), Sizzling Wound (+Burn/Bleed Count mỗi stack), Shin (Damage Up mỗi 15% HP mất, Attack Power Up mỗi
    40%), Offense Level Up từ vũ khí lượt trước. `stamp` chống tính 2 lần trong cùng lượt."""
    s = state(entity)
    if stamp is not None:
        if _same_stamp(s["ts_stamp"], stamp):
            return []
        s["ts_stamp"] = stamp
    st = entity.setdefault("status", {})
    logs = []
    s["off_up"], s["off_up_next"] = s["off_up_next"], 0
    fort = s["fortuna"]
    s["karmic_def_down"] = fort // 10
    fr, cpd = fort // 20, fort // 40
    if fr:
        st["frag_pot"] = min(10, st.get("frag_pot", 0) + fr)
    if cpd:
        st["pwr_down"] = st.get("pwr_down", 0) + cpd
    if fort >= 10:
        logs.append(f"☄️ Karmic {fort}: Defense Level -{fort // 10}" + (f", +{fr} Fragile" if fr else "") + (f", -{cpd} Clash Power" if cpd else ""))
    n = min(5, int(s["sizzling"]))
    if n:
        st["burn"] = st.get("burn", 0) + n
        st["bleed"] = st.get("bleed", 0) + n
        logs.append(f"🔥 Sizzling Wound {n}: +{n} Burn, +{n} Bleed")
    if s["shin"] and entity.get("max_hp"):
        miss = max(0.0, 100.0 * (1 - entity.get("hp", 0) / entity["max_hp"]))
        du, pu = min(5, int(miss // 15)), min(2, int(miss // 40))
        if du:
            st["dmg_up"] = st.get("dmg_up", 0) + du
        if pu:
            st["pwr_up"] = st.get("pwr_up", 0) + pu
        if du or pu:
            logs.append(f"👁️ Shin (心): HP mất {miss:.0f}% -> +{du} Damage Up, +{pu} Attack Power Up")
    return logs


def tick_weapon_debuffs(status: dict) -> None:
    """Đầu lượt của MỌI entity: Fragility theo loại và Defense Level Down do vũ khí Rien gây hết hạn; bản "next turn" thành hiệu lực."""
    for t in ("slash", "pierce", "blunt"):
        status["frag_" + t] = 0
    status["def_lvl_down"] = status.pop("next_def_lvl_down", 0)


def apply_weapon_hit(entity: dict, target: dict, key: str, cracked: bool) -> list[str]:
    """[On Hit without Cracking] của vũ khí `key` (xu đã nứt -> không có gì). Áp Poise/Sinking/Offense Level Up/Defense Level Down/
    Stagger/Fragility theo bản Phase hiện tại; vũ khí có `limit` chỉ kích hoạt tối đa N lần/lượt. Trả list log."""
    if cracked:
        return []
    from data import rien_kit
    from core.status_effects import shift_stagger
    fx = rien_kit.weapon_fx(key, 2 if entity.get("phase", 1) == 2 else 1)
    s = state(entity)
    lim = fx.get("limit")
    uses = s["wp_uses"].get(key, 0)
    out = []
    if fx.get("poise"):
        entity["poise"] = min(POISE_CAP, entity.get("poise", 0) + fx["poise"])
        out.append(f"+{fx['poise']} Poise")
    ts = target.setdefault("status", {})
    if fx.get("sink"):
        ts["sink"] = ts.get("sink", 0) + fx["sink"]
        if ts.get("sink_count", 0) <= 0:
            ts["sink_count"] = 1   # Sinking Potency không có Count thì vô hiệu -> đặt Count 1 (cùng quy ước status_effects.gain_sink)
        out.append(f"{fx['sink']} Sinking lên mục tiêu")
    if fx.get("stagger"):
        shift_stagger(ts, fx["stagger"])
        out.append(f"nâng ngưỡng Stagger mục tiêu +{fx['stagger']}")
    if lim is None or uses < lim:
        did = False
        if fx.get("off_up"):
            k = "off_up_next" if fx.get("next_turn") else "off_up"
            s[k] += fx["off_up"]
            out.append("+1 Offense Level Up" + (" lượt sau" if fx.get("next_turn") else ""))
            did = True
        if fx.get("def_down"):
            k = "next_def_lvl_down" if fx.get("next_turn") else "def_lvl_down"
            ts[k] = ts.get(k, 0) + fx["def_down"]
            out.append("1 Defense Level Down lên mục tiêu" + (" lượt sau" if fx.get("next_turn") else ""))
            did = True
        if fx.get("frag"):
            k = "frag_" + fx["frag"]
            ts[k] = min(10, ts.get(k, 0) + 1)
            out.append(f"1 {fx['frag'].capitalize()} Fragility lên mục tiêu")
            did = True
        if lim is not None and did:
            s["wp_uses"][key] = uses + 1
    if fx.get("crit"):
        out.append("Crit chắc chắn")
    return [f"🗡️ {rien_kit.WEAPON_NAMES[key]}: " + ", ".join(out)] if out else []


def grace_damage_mult(entity: dict, is_target: bool) -> float:
    c, g = cfg(entity), min(state(entity)["grace"], GRACE_MAX)
    if g >= GRACE_MAX:
        return 1.0 + c["grace9"]
    return 1.0 + min(c["grace_cap"], c["grace_per"] * g) if is_target else 1.0


def mark_executed(entity: dict) -> None:
    state(entity)["executed"] = True


def note_clash_lost(entity: dict, skill_name: str) -> None:
    s = state(entity)
    s["lost_clash"] = True
    if skill_name == REMEMBER:
        s["remember_lost"] = True
    canon = {_S["stab2"]: _S["stab"], _S["temper2"]: _S["temper"]}.get(skill_name, skill_name)
    if skill_name in INDULGENCE_SKILLS and canon not in s["ind_lost"]:
        s["ind_lost"].append(canon)


def update_unlock(entity: dict, hp_pct: float | None = None) -> list[str]:
    """Unlock (Phase 1): Turn End, đạt 3/6/9 Grace HOẶC HP <= 95/85/75% -> Unlock I/II/III; hết lượt 1 >= I, hết lượt 4 >= II.
    Khi lên Unlock bằng HP/lượt mà Grace thấp hơn 3/6/9 thì nâng Grace lên mức đó và +10 Karmic đầu lượt sau cho mỗi stack."""
    s = state(entity)
    if entity.get("phase", 1) == 2:
        s["unlock"] = 3
        return []
    logs, old = [], s["unlock"]
    by_grace = sum(1 for t in (3, 6, 9) if s["grace"] >= t)
    by_hp = sum(1 for t in (95, 85, 75) if hp_pct is not None and hp_pct <= t)
    by_turn = 1 if s["turn_no"] >= 1 else 0
    if s["turn_no"] >= 4:
        by_turn = 2
    new = max(old, by_grace, by_hp, by_turn)
    non_grace = new > by_grace                     # lên bậc nhờ HP/lượt (không phải nhờ Grace)
    if new > old:
        s["unlock"] = new
        logs.append(f"🔓 Rien đạt Unlock {'I' * new if new < 3 else 'III'}")
        if non_grace:
            floor = new * 3
            if s["grace"] < floor:
                s["pending_karmic"] += 10 * (floor - s["grace"])
                s["grace"] = floor
    return logs


def dot_taken_mult(entity: dict) -> float:
    """Hệ số sát thương nhận từ Tremor/Rupture/Sinking: Phase 1 = 0.5, Phase 2 = 0.25."""
    return DOT_TAKEN_MULT if entity.get("phase", 1) == 2 else DOT_TAKEN_MULT_P1


def defense_level(entity: dict) -> int:
    """Defense Level thân Rien khi bị đánh. Phase 1: 88 + bậc Unlock (+1/+2/+3) nếu skill Rien đang dùng có [Combat Start] Unlock
    (wiki: áp lúc Rien dùng skill; xấp xỉ theo skill dùng gần nhất `cur_skill`). Phase 2: 88."""
    from data import rien_kit
    cur = state(entity).get("cur_skill")
    base = rien_kit.DEFENSE_LEVEL
    if entity.get("phase", 1) != 2 and cur and rien_kit.has_unlock_levels(cur, 1):
        base = rien_kit.defense_level(1, state(entity)["unlock"])
    return base + level_mod(entity) - int(state(entity)["karmic_def_down"])


def unlock_stage(entity: dict) -> int:
    return 3 if entity.get("phase", 1) == 2 else state(entity)["unlock"]


def unopposed_taken_mult(entity: dict) -> float:
    """Hệ số sát thương nhận từ đòn Unopposed (Phase 1: -50%, Phase 2: -75%). Engine nhân nếu muốn áp."""
    return cfg(entity)["unopposed_taken"]


def end_turn(entity: dict) -> dict:
    """Cuối lượt. Trả {"logs", "target_power_up", "fragile", "power_down", "heal_sp"?}. Số theo Phase (P1/P2).
    'Prescript executed' = mark_executed() (điều kiện Prescript: [Device] theo Unlock CHƯA rõ — xem rien_state/mark_executed)."""
    s, c = state(entity), cfg(entity)
    out = {"logs": [], "target_power_up": 0, "fragile": 0, "power_down": 0}
    if s["executed"] or device_executed(entity):
        s["grace"] = max(s["grace"], min(grace_cap(entity), s["grace"] + c["exec_grace"]))
        out["heal_sp"] = c["exec_sp"]
        out["executed"] = True
        out["logs"].append(f"📜 Undertake Prescript: ✅ Thực thi được chỉ thị [Device] {DEVICE_ROMAN[_device_level(entity)]} — hồi {c['exec_sp']} SP, +{c['exec_grace']} Grace")
    else:
        if entity.get("phase", 1) == 2:
            if s["powerful_used"]:
                add_fortuna(entity, 15)
                s["grace"] = max(0, s["grace"] - 3)
            else:
                add_fortuna(entity, c["miss_karmic"])
                s["grace"] = max(0, s["grace"] - c["miss_grace_loss"])
        else:
            if s["grace"] < GRACE_MAX:             # Phase 1: ở 9 Grace thì không nhận Karmic
                add_fortuna(entity, c["miss_karmic"])
            if s["unlock"] < 1:
                s["grace"] = min(GRACE_MAX, s["grace"] + 1)
        out["target_power_up"] = c["miss_power_up"]
        out["logs"].append(f"📜 Prescript KHÔNG thực thi — chưa làm được: {device_directive(entity, progress=False).split('Chỉ thị: ', 1)[1].rstrip('.')} · Karmic/Fortuna {fortuna(entity)}, Grace {s['grace']}")
    if s["powerful_used"] and not s["shin"] and not s.get("mask", True):
        # Shin chỉ có sau khi CỞI MẶT NẠ (Phase 2 / enter_phase2 đã tự bật shin). Còn đeo Rien's Mask thì dùng đòn mạnh cũng KHÔNG nhận Shin.
        s["shin"] = True
        out["shin_gained"] = True
        out["logs"].append("👁️ Rien nhận **Shin (心) - Rien** sau đòn mạnh đầu tiên")
    if s["indulgence"] and s["ind_lost"]:
        _k = 5 * len(s["ind_lost"])
        add_fortuna(entity, _k)
        out["logs"].append(f"🔥 Indulgence hết hạn: {len(s['ind_lost'])} skill thua Clash -> +{_k} Karmic")
    if s["powerful_used"]:
        out["fragile"], out["power_down"] = c["powerful_fragile"], c["powerful_power_down"]
        out["logs"].append(f"🕷️ Sau đòn mạnh: nhận {out['fragile']} Fragile và {out['power_down']} Power Down lượt sau")
    if s.get("remember_lost"):
        n = 2 if len(s["ind_lost"]) >= 3 else 1
        s["sizzling"] += n
        out["logs"].append(f"🔥 Thua Clash: +{n} Sizzling Wound (tổng {s['sizzling']})")
    _uh = s.pop("pending_unlock_heal", 0)
    if _uh:
        out["heal_sp"] = out.get("heal_sp", 0) + _uh
        out["logs"].append(f"💠 Unlock [Combat End]: hồi {_uh} SP")
    hp, mx = entity.get("hp"), entity.get("max_hp")
    out["logs"] += update_unlock(entity, (100.0 * hp / mx) if hp is not None and mx else None)
    return out


def clash_win_active(entity: dict, fortuna_off: int | None) -> bool:
    """[Clash Win] có chạy không (mất khi Fortuna >= mốc `fortuna_off` của skill)."""
    return fortuna_off is None or fortuna(entity) < fortuna_off


def furioso_clash_power(entity: dict, base: int, step: int = 20) -> int:
    """Clash Power +base, trừ 1 cho mỗi `step` Fortuna (Replica: 10, Crescendo/Lacrimosa: 20), tối thiểu 0."""
    return max(0, base - fortuna(entity) // step)


def carve_final_power(skill: dict, entity: dict | None = None) -> int:
    per = skill.get("final_power_per_unlock", 0)
    stage_n = unlock_stage(entity) if entity is not None else UNLOCK_STAGE
    return per * min(skill.get("final_power_max", 3), stage_n) if per else 0   # Phase 1: 6 skill nền, tối đa 2; Carve Phase 2: tối đa 3


def indulgence_active(entity: dict, skill: dict) -> bool:
    return bool(skill.get("indulgence")) and state(entity)["indulgence"]


def indulgence_advantage(skill: dict, opp_type: str | None, opp_is_ryoshu: bool) -> bool:
    """Wiki: đối đầu skill KHÁC loại HOẶC đơn vị không phải Ryōshū -> Coin Power +2, +50% sát thương."""
    return opp_type != skill["type"] or not opp_is_ryoshu


def indulgence_lose_penalty(skill: dict, opp_type: str | None, opp_is_ryoshu: bool) -> bool:
    """Wiki: thua trước skill CÙNG loại HOẶC Ryōshū -> Coin Power -2, -50% sát thương."""
    return opp_type == skill["type"] or opp_is_ryoshu


def _bar(n: int, cap: int) -> str:
    n = max(0, min(cap, int(n)))
    return "▰" * n + "▱" * (cap - n)


def choose_enemy_target(entity: dict, enemies: dict) -> int | None:
    """Rien do NGƯỜI CHƠI cầm trong Dungeon: Prescript's Target là một QUÁI (eid), do "sắc lệnh" giao nên TỰ ĐỘNG, không chọn tay.
    Giữ Target hiện tại nếu còn sống; chưa có/đã chết -> bốc NGẪU NHIÊN một quái còn sống (ưu tiên quái chính, không phải
    Phần Thân), giống Rien làm quái. Hết quái -> None."""
    import random
    s = state(entity)
    alive = {k: e for k, e in (enemies or {}).items() if e.get("hp", 0) > 0}
    main = {k: e for k, e in alive.items() if not e.get("is_boss_part")}
    pool = main or alive
    if not pool:
        s["target"] = None
        return None
    if s["target"] in pool:
        return s["target"]
    s["target"] = random.choice(list(pool))
    return s["target"]


def set_enemy_target(entity: dict, enemies: dict, eid: int) -> bool:
    """Người chơi tự khắc Prescript lên quái `eid` (còn sống). False nếu không hợp lệ."""
    e = (enemies or {}).get(eid)
    if e is None or e.get("hp", 0) <= 0:
        return False
    state(entity)["target"] = eid
    return True


def begin_turn_player(entity: dict, stamp, enemies: dict) -> list[str]:
    """[Turn Start] của Rien do NGƯỜI CHƠI cầm trong Dungeon (mirror battle.py::_rien_turn_start; bỏ Procuration/Furioso
    tự động của boss). `stamp` = (tầng, lượt) để không tính 2 lần. Target là quái (xem choose_enemy_target)."""
    s = state(entity)
    if _same_stamp(s["stamp"], stamp):
        return []
    s["stamp"] = stamp
    logs = []
    s["turn_no"] += 1
    s.update(executed=False, powerful_used=False, furioso_turn=False, lost_clash=False, ind_lost=[], remember_lost=False,
             hit_target=False, aimed=False, attack_count=0, target_killed=False, clear_shown=False, wp_uses={})
    if s["pending_karmic"]:
        add_fortuna(entity, s["pending_karmic"])
        logs.append(f"🕷️ Unlock: nhận {s['pending_karmic']} Karmic Consequence")
        s["pending_karmic"] = 0
    if entity.get("phase", 1) == 2:
        logs += turn_start(entity)
    tgt = choose_enemy_target(entity, enemies)
    if tgt is not None:
        logs.append(f"📜 Prescript's Target: **{enemies[tgt]['name']}** (Q{tgt}) — sắc lệnh đã giao")
    s["device"] = 0 if entity.get("phase", 1) == 2 else min(4, 1 + s["unlock"])
    logs.append(device_directive(entity, enemies[tgt]["name"] if tgt is not None else None, f"Q{tgt}" if tgt is not None else None))
    prot = max(0, min(s["grace"], GRACE_MAX) - fortuna(entity) // 20) if entity.get("phase", 1) == 2 else 0
    if prot:
        st = entity.setdefault("status", {})
        st["shield"] = st.get("shield", 0) + prot
        logs.append(f"🛡️ Grace of the Prescript {s['grace']}: +{prot} Protection")
    if s["hermes"] >= HERMES_MAX:   # 🖤 đã đủ 9 từ lượt trước -> lượt này mở Furioso (aura đen hiện ở đầu lượt, như boss)
        s["furioso_turn"] = True
        logs.append("🕷️ Procuration [Hermes] 9/9 — đòn mạnh đã mở khoá, Aura đen bao phủ!")
    return logs


FLOWER = "💠"   # bông hoa xanh Prescript trên đầu mục tiêu (UI game)


def flowered_ids(owners, key: str | None = None) -> set:
    """Tập id đang bị Prescript nhắm: Target của mọi Rien trong `owners` (iterable entity dict). `key` = equip_key
    của Rien (lọc); None = không lọc."""
    out = set()
    for o in owners:
        if key is not None and (o.get("equip_key") or o.get("identity_key")) != key:
            continue
        if o.get("hp", 0) > 0 and not o.get("is_boss_part") and state(o).get("target") is not None:
            out.add(state(o)["target"])
    return out


def target_line(entity: dict, players: dict | None = None, tag_q: bool = False) -> str:
    """Dòng riêng "📜 Prescript's Target: <tên>" (rỗng nếu chưa có Target / người đó không còn trong `players`).
    Tách khỏi passive_badge để UI đặt LÊN ĐẦU mục Kẻ Địch, không bị chìm trong badge dài.
    `tag_q=True` (Rien người chơi, Target là quái): thêm "(Q<số>)"."""
    tgt = state(entity).get("target")
    if tgt is not None and players and tgt in players:
        tag = f" (Q{tgt})" if tag_q else ""
        return f"📜 **Prescript's Target:** {players[tgt]['name']}{tag} (xu → Unbreakable)"
    return ""


def passive_badge(entity: dict, players: dict | None = None, include_target: bool = True, tag_q: bool = False) -> str:
    """UI nội tại của Rien cho embed trạng thái Quái: Prescript's Target, Grace (thanh 9 ô), Unlock, Karmic/Fortuna
    (kèm mốc 75/150 làm mất [Clash Win]), Procuration [Hermes] x/9, Indulgence, Sizzling Wound. Thuần chữ, không đụng state."""
    s = state(entity)
    p2 = entity.get("phase", 1) == 2
    fort = s["fortuna"]
    lines = []
    _tl = target_line(entity, players, tag_q) if include_target else ""
    if _tl:
        lines.append(_tl)
    g = min(s["grace"], GRACE_MAX)
    per = cfg(entity)["grace_per"] * 100
    bonus = f"+{cfg(entity)['grace9'] * 100:.0f}% mọi mục tiêu" if g >= GRACE_MAX else f"+{min(cfg(entity)['grace_cap'], cfg(entity)['grace_per'] * g) * 100:g}% lên Target"
    lines.append(f"🕊️ **Grace of the Prescript** {_bar(g, GRACE_MAX)} {g}/{GRACE_MAX} · {bonus}")
    stage_n = unlock_stage(entity)
    unlock = ("Full Unlock" if p2 else {0: "Chưa Unlock", 1: "Unlock I", 2: "Unlock II", 3: "Unlock III"}[stage_n])
    if not p2 and stage_n:   # Phase 1: tóm tắt hiệu ứng Unlock đang bật (wiki: Final Power, Level, hồi SP, xu Unbreakable)
        lines.append(f"🔓 Unlock {stage_n}: Final Power +{min(stage_n, 2)} (6 skill nền) · Offense/Defense Level +{stage_n} · hồi {10 * stage_n} SP cuối skill" + (" · xu cuối thành Unbreakable" if stage_n >= 2 else "") + (" · [Clash Win] riêng từng skill" if stage_n >= 3 else ""))
    lines.append(f"🔓 {unlock} · 🧵 Procuration [Hermes] {_bar(s['hermes'], HERMES_MAX)} {s['hermes']}/{HERMES_MAX}")
    _tid = s.get("target")
    _tn = players[_tid]["name"] if players and _tid is not None and _tid in players else None
    lines.append(device_directive(entity, _tn, f"Q{_tid}" if (tag_q and _tn) else None))
    mark = " ⚠️ mất [Clash Win] (≥150)" if fort >= 150 else (" ⚠️ mất 1 số [Clash Win] (≥75)" if fort >= 75 else "")
    lines.append(f"☄️ {'Karmic Consequence [Fortuna]' if p2 else 'Karmic Consequence'} {fort}{mark}")
    extra = []
    if s.get("indulgence"):
        extra.append("🔥 **Indulgence in Prescripts**")
    if s.get("sizzling"):
        extra.append(f"🩸 Sizzling Wound {s['sizzling']}")
    if s.get("mask") and not p2:
        extra.append("🎭 Rien's Mask")
    if s.get("shin"):
        extra.append("👁️ Shin (心)")
    if s.get("furioso_turn"):
        extra.append("💥 Chuẩn bị Furioso")
    if extra:
        lines.append(" · ".join(extra))
    return "\n".join(lines)


if __name__ == "__main__":
    e = {}
    enter_phase2(e)
    assert fortuna(e) == 10 and add_fortuna(e, 65) == 75 and not clash_win_active(e, 75) and clash_win_active(e, 150)
    assert furioso_clash_power(e, 5, 10) == 0 and furioso_clash_power(e, 10) == 7 and furioso_clash_power({"rien": {"fortuna": 400, "indulgence": False, "phase_turns": 0}}, 10) == 0
    assert [bool(turn_start(e)) for _ in range(4)] == [False, True, False, True]
    sk = {"type": "blunt", "indulgence": True, "final_power_per_unlock": 1}
    assert carve_final_power(sk) == 3 and indulgence_active(e, sk) and not indulgence_active(e, {"type": "blunt"})
    assert indulgence_advantage(sk, "pierce", True) and not indulgence_advantage(sk, "blunt", True) and indulgence_advantage(sk, "blunt", False)
    assert indulgence_lose_penalty(sk, "blunt", False) and indulgence_lose_penalty(sk, "pierce", True) and not indulgence_lose_penalty(sk, "pierce", False)
    # --- rotation / procuration / end turn ---
    r = {"phase": 1}
    players = {1: {"name": "A", "hp": 100}, 2: {"name": "Ryōshū", "hp": 50}}
    isr = lambda p: p["name"] == "Ryōshū"
    begin_turn(r, (1, 1), players, isr)
    assert state(r)["target"] == 1
    names = [pick_skill(r) for _ in range(6)]
    assert names[0].startswith("Carve") and state(r)["hermes"] == 6
    r["rien"]["hermes"] = 9; r["rien"]["stamp"] = None
    begin_turn(r, (1, 2), players, isr)
    assert pick_skill(r) == "Furioso-Replica" and pick_skill(r) is None and state(r)["hermes"] == 0
    mark_executed(r); assert end_turn(r)["fragile"] == 1 and state(r)["grace"] == 3   # Phase 1: +3 Grace, 1 Fragile
    r["rien"]["stamp"] = None; begin_turn(r, (1, 3), players, isr)
    o = end_turn(r); assert state(r)["fortuna"] == 8 and o["target_power_up"] == 1   # Phase 1: +8 Karmic
    players[1]["hp"] = 0; assert choose_target(r, players, isr) == 2     # hết Sinner khác -> Ryōshū
    assert grace_damage_mult({"rien": {"grace": 4}}, True) == 1.1 and grace_damage_mult({"rien": {"grace": 9}}, False) == 1.3   # Phase 1
    assert grace_damage_mult({"phase": 2, "rien": {"grace": 4}}, True) == 1.2 and grace_damage_mult({"phase": 2, "rien": {"grace": 9}}, False) == 1.5
    u = {"hp": 94, "max_hp": 100}; state(u)["turn_no"] = 1
    assert update_unlock(u, 94) and unlock_stage(u) == 1 and state(u)["grace"] == 3 and state(u)["pending_karmic"] == 30
    assert carve_final_power({"final_power_per_unlock": 1, "final_power_max": 2}, {"phase": 2}) == 2 and carve_final_power({"final_power_per_unlock": 1}, {"phase": 2}) == 3
    h = {"phase": 1}; players = {1: {"name": "A", "hp": 100}}; begin_turn(h, (1, 1), players, lambda p: False); state(h)["unlock"] = 2
    pick_skill(h); pick_skill(h); assert state(h)["pending_unlock_heal"] == 40 and end_turn(h)["heal_sp"] >= 40 and state(h)["pending_unlock_heal"] == 0
    assert DOT_TAKEN_MULT == 0.25 and unlock_stage({"phase": 2}) == 3 and unopposed_taken_mult({}) == 0.5 and unopposed_taken_mult({"phase": 2}) == 0.25
    _b = passive_badge({"phase": 2, "rien": {"grace": 4, "fortuna": 80, "hermes": 3, "indulgence": True, "target": 1}}, {1: {"name": "A"}})
    assert "Grace of the Prescript" in _b and "4/9" in _b and "Indulgence" in _b and "≥75" in _b and "A" in _b
    assert target_line({"rien": {"target": 1}}, {1: {"name": "A"}}).startswith("📜") and target_line({}, {1: {"name": "A"}}) == ""
    assert "📜 **Prescript's Target:**" not in passive_badge({"phase": 2, "rien": {"target": 1}}, {1: {"name": "A"}}, include_target=False)
    _en = {1: {"name": "Q", "hp": 50}, 2: {"name": "R", "hp": 10}, 3: {"name": "P", "hp": 1, "is_boss_part": True}}
    _pr = {"phase": 1}
    _t0 = choose_enemy_target(_pr, _en)
    assert _t0 in (1, 2) and choose_enemy_target(_pr, _en) == _t0     # ngẫu nhiên, bỏ Phần Thân, giữ Target
    _en[2]["hp"] = 0; _pr["rien"]["target"] = 2
    assert choose_enemy_target(_pr, _en) == 1 and set_enemy_target(_pr, _en, 1) and not set_enemy_target(_pr, _en, 2)
    _lg = begin_turn_player(_pr, (1, 1), _en)
    assert any("Prescript's Target" in l for l in _lg) and begin_turn_player(_pr, (1, 1), _en) == [] and state(_pr)["turn_no"] == 1
    note_aim(_pr, True); note_hit(_pr, 1); assert end_turn(_pr)["logs"] and state(_pr)["grace"] >= 3
    assert "(Q1)" in target_line(_pr, _en, tag_q=True)
    _pr["equip_key"] = "k"; _pr["hp"] = 5; state(_pr)["target"] = 2
    assert flowered_ids([_pr], "k") == {2} and flowered_ids([_pr], "zz") == set()
    assert dot_taken_mult({}) == 0.5 and dot_taken_mult({"phase": 2}) == 0.25
    d = {"phase": 1}; state(d)["unlock"] = 2; state(d)["cur_skill"] = _S["swing"]
    assert defense_level(d) == 85 and defense_level({"phase": 2}) == 88   # Phase 1: 88 + Unlock 2 - 5 (Rien's Mask)
    state(d)["cur_skill"] = _S["slam"]; assert defense_level(d) == 83     # Slam/Lay/Lay the Blade không có [Combat Start] Unlock
    # --- mới: Device / Shin / Karmic / Mask / vũ khí ---
    z = {"phase": 1, "hp": 600, "max_hp": 1000}; zs = state(z); zs["device"] = 1
    assert not device_executed(z); note_aim(z, False); assert not device_executed(z); note_aim(z, True); assert device_executed(z)
    zs.update(device=2, aimed=False, attack_count=3); assert not device_executed(z); zs["attack_count"] = 4; assert device_executed(z)
    zs.update(device=3, powerful_used=False); assert not device_executed(z); zs["powerful_used"] = True; assert device_executed(z)
    zs.update(device=4, hit_target=False, aimed=True); assert not device_executed(z); zs["target"] = 7; note_hit(z, 7, killed=True); assert device_executed(z)
    assert grace_cap({"phase": 1, **{"rien": {"device": 1}}}) == 3 and grace_cap({"phase": 2}) == 9
    g = {"phase": 1}; state(g).update(device=1, grace=0, executed=True); end_turn(g); assert state(g)["grace"] == 3
    state(g).update(executed=True, device=1); end_turn(g); assert state(g)["grace"] == 3   # kẹp trần Device I
    k = {"phase": 1}; add_fortuna(k, 500); assert fortuna(k) == 100; k["phase"] = 2; add_fortuna(k, 500); assert fortuna(k) == 200
    t = {"phase": 2, "hp": 400, "max_hp": 1000}; state(t).update(fortuna=80, shin=True, sizzling=2)
    lg = turn_start_effects(t, (1, 1)); st = t["status"]
    assert st["frag_pot"] == 4 and st["pwr_down"] == 2 and st["burn"] == 2 and st["bleed"] == 2 and st["dmg_up"] == 4 and st["pwr_up"] == 1 and lg
    assert turn_start_effects(t, (1, 1)) == [] and state(t)["karmic_def_down"] == 8
    assert level_mod({"phase": 1}) == -5 and level_mod({"phase": 2}) == 0 and defense_level({"phase": 2, "rien": {"karmic_def_down": 3}}) == 88 - 3
    assert burn_bleed_taken_mult({"phase": 1}, True, False) == 1.05 and burn_bleed_taken_mult({"phase": 1}, True, True) == 1.075
    assert abs(burn_bleed_taken_mult({"phase": 2, "rien": {"sizzling": 2, "mask": False}}, True, True) - 1.3) < 1e-9 and burn_bleed_taken_mult({}, False, False) == 1.0
    assert shin_damage_mult({"sanity": 40, "rien": {"shin": True}}, 0) == 1.2 and shin_damage_mult({"sanity": 40}, 0) == 1.0 and shin_damage_mult({"sanity": 90, "rien": {"shin": True}}, 0) == 1.3
    fxs = adjust_fx({"rien": {"shin": True, "indulgence": True}}, [{"when": "on_use", "do": "gain_poise", "amount": 2}, {"when": "on_hit", "do": "inflict_status", "status": "sink", "amount": 3}])
    assert fxs[0]["amount"] == 4 and fxs[1]["amount"] == 7
    p2 = {"phase": 1}; enter_phase2(p2); assert state(p2)["shin"] and state(p2)["sizzling"] == 1 and not state(p2)["mask"]
    w, tg = {"phase": 2, "poise": 0}, {}
    assert apply_weapon_hit(w, tg, "hatchet", True) == [] and "Poise" in apply_weapon_hit(w, tg, "hatchet", False)[0] and w["poise"] == 4
    for _ in range(3): apply_weapon_hit(w, tg, "greatsword", False)
    assert tg["status"]["frag_slash"] == 2 and state(w)["wp_uses"]["greatsword"] == 2        # tối đa 2 lần/lượt
    apply_weapon_hit(w, tg, "hammer", False); assert tg["status"]["stagger_mod"] == 5
    w1 = {"phase": 1}; apply_weapon_hit(w1, tg, "bastard", False); apply_weapon_hit(w1, tg, "rapier", False)
    assert state(w1)["off_up_next"] == 1 and state(w1)["off_up"] == 0 and tg["status"]["next_def_lvl_down"] == 1
    tick_weapon_debuffs(tg["status"]); assert tg["status"]["frag_slash"] == 0 and tg["status"]["def_lvl_down"] == 1 and "next_def_lvl_down" not in tg["status"]
    ind = {"phase": 2}; state(ind).update(indulgence=True, ind_lost=["a", "b"], fortuna=0); end_turn(ind); assert fortuna(ind) >= 10
    print("rien_state: đạt")