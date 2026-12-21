"""data/qoh_don_kit.py

NGUỒN DUY NHẤT cho kit "Lobotomy E.G.O::In the Name of Love and Hate Don Quixote" (Identity người chơi, 3★, Walpurgisnacht VI)
theo limbuscompany.wiki.gg/wiki/Lobotomy_E.G.O::In_the_Name_of_Love_and_Hate_Don_Quixote + ảnh thẻ skill Uptie IV (thang x1).
Thuần Python, KHÔNG import discord/battle/core/data.* (cùng khuôn data/don_kit.py) nên identities / skill_power / coin_kit /
damage_kit / defense_skills import được mà không vòng.

Đọc thẻ: "3 + 4" = Base Power 3, Coin Power +4; "12 - 4" = Base 12, Coin Power -4 (ÂM). Mọi skill Atk Weight 1 (3-2 / 2-2 tự cộng thêm lúc dùng).
Hai DẠNG theo SP đầu lượt (Turn Start):
  • plus  (SP >= 0)  = "Here Comes Magical Girl!"                 -> Skill 1-1 / 2-1 / 3-1  (Coin Power DƯƠNG)
  • minus (SP <  0)  = "Regressive Transformation - Reversed"     -> Skill 1-2 / 2-2 / 3-2  (Coin Power ÂM)
  Defense "Rapid Chant" dùng chung cả hai dạng. Wiki ghi Amt x0 cho skill dạng minus (chỉ thay vào khi đổi dạng); bot coi Amt
  giống dạng plus (3/2/1), cùng quy ước data/don_kit.py.

Tài nguyên riêng (lưu ở core/qoh_state.py, hàm ở đây nhận dict `s` = {lh_pot, lh_cnt, lh_consumed, hyst, arcana, rc_uses}):
  • Love/Hate : "Potency" (lh_pot, các dòng "per Love/Hate on self") + "Count" (lh_cnt, tối đa 20, -1 mỗi cuối lượt, bị tiêu bởi skill).
                Passive: cứ 10 Count tiêu CỘNG DỒN -> +1 Potency.
  • Hysteria  : tối đa 3; cuối lượt SP>=0 thì -1, SP<0 thì +1.
  • Magical Arcana: tối đa 3; Base Attack Skill +5%/stack; cuối lượt có 3 stack và SP >= -25 thì SP = -25.
  • Mark of Villainy: mục tiêu nhận +10% sát thương từ Don (chỉ mục tiêu đầu tiên trúng mỗi lượt, có hiệu lực lượt sau).

⚠️ SUY ĐOÁN / CHƯA CÓ NGUỒN (sửa tại đây):
  • "Consume Love/Hate Count to gain Coin/Clash Power (+1 per 5 Count, max 4)" -> bot tiêu đúng 5xk Count, k = min(4, Count//5).
  • 3-2 [Turn End] hồi SP: wiki viết "heal 10 SP … 2 SP per missing SP, max 50" -> bot dùng clamp(2 x |SP|, 10, 50), điều kiện SP<0 và SP != -45.
  • Encounter Start "gain Love/Hate / Hysteria" -> bot cho Potency 1 (Count 0) / Hysteria 1 stack.
  • Trần Potency Love/Hate wiki không ghi -> LH_POTENCY_CAP = 99 chỉ để chặn tràn.
  • Support Passive "Magical Power Charging Support" (hồi HP/SP theo Charge của đồng minh) CHƯA nối — chỉ ghi hằng số hiển thị.
  • Thứ tự xử lý Turn End (Hysteria / Arcana / hồi SP của 3-2) wiki không ghi.
"""
from __future__ import annotations

QOH_KEY = "in the name of love and hate - don quixote"
N, U = "normal", "unbreakable"
BASE_VI = {"blunt": "Blunt", "pierce": "Pierce", "slash": "Slash"}

# ---- chỉ số (Uptie IV) ----
HP, DEFENSE_LEVEL, SPEED = 224, 67, (4, 7)
STAGGER_PCT = (0.70, 0.40, 0.15)                 # 157 / 90 / 34 HP
RESISTS_TEXT = "Slash: 2.0x\nPierce: 0.5x\nBlunt: 1.0x"   # Slash Fatal x2 / Pierce Ineff. x0.5 / Blunt Normal x1
OFFENSE_BASE = 65

# ---- hằng số cơ chế ----
LH_COUNT_MAX = 20
LH_POTENCY_CAP = 99                  # ⚠️ wiki không ghi
LH_CONSUME_PER_POTENCY = 10          # cứ 10 Count tiêu cộng dồn -> +1 Potency
HYST_MAX, ARCANA_MAX = 3, 3
SP_FLOOR_SKILL_LOSS = -40            # SP không tụt dưới -40 do SP loss của Base Attack Skill
SP_ARCANA_SNAP, SP_ARCANA_GATE = -25, -25
SP_MIN, SP_MAX = -45, 45
MARK_DMG = 0.10
PASSIVE_LH_DMG = (0.02, 0.10)        # Magical Girl of Love / Queen of Hatred: +2% mỗi Potency, tối đa 10%
PLUS_FORM_LH_DMG = (0.03, 0.15)      # Here Comes Magical Girl!: Base Attack Skill +3% mỗi Potency, tối đa 15% (dạng plus)
ARCANA_DMG_PER = 0.05                # Magical Arcana: +5%/stack cho Base Attack Skill
RAPID_CHANT_COUNT_PER_TURN = 2       # Defense: gain +4 Count, 2 lần/lượt
SUPPORT_NOTE = "Magical Power Charging Support: hồi HP (Charge x2, max 10) khi SP>=0 / hồi SP (Charge, max 5) khi SP<0 — chưa nối"

NAMES = {
    "1-1": "By Manager Esquire's Orders, I Am Here!",
    "1-2": "Where are… the villains…?",
    "2-1": "With Love! Hyah!",
    "2-2": "Get out of my head…",
    "3-1": "Arcana Beats!! / Minor Arcana Slave!!!",
    "3-2": "Reversed Beats / Reversed Arcana Slave",
    "D": "Rapid Chant",
}
_KEY_OF = {v: k for k, v in NAMES.items()}
AMT = {1: 3, 2: 2, 3: 1}
ATK_WEIGHT = 1
FORM_COL = {"plus": "1", "minus": "2"}

# ---- ảnh: để "" = không có ảnh (bot rơi về ảnh mặc định). ----
IMG = {
    "profile": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Profile.png",
    "plus_idle": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Idle_Animation.gif", "plus_attack": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Moving_Sprite.png", "plus_focus": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Moving_Sprite.png", "plus_evade": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Evade_Sprite.png", "plus_block": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Guard_Sprite.png", "plus_hurt": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Hurt_Sprite.png",
    "minus_idle": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Reversed_Idle_Animation.gif", "minus_attack": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Reversed_Moving_Sprite.png", "minus_focus": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Reversed_Moving_Sprite.png", "minus_evade": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Reversed_Evade_Sprite.png", "minus_block": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Reversed_Guard_Sprite.png", "minus_hurt": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Reversed_Hurt_Sprite.png",
    # Ảnh THẺ SKILL (tab Skill Animations): skill1/2/3 + biến thể Skill 3. ĐIỀN URL (Copy image address) — để "" thì rơi về ảnh Attack.
    #   Regular (Plus): plus_skill3_pot = "Skill 3 (2 Love/Hate Potency)"  |  Reversed (Minus): minus_skill3_hyst = "Skill 3 (3 Hysteria)"
    "plus_skill1": "https://cdn.discordapp.com/attachments/1517544848918450191/1577787625685647360/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_1-1.gif?ex=6b298fbb&is=6b283e3b&hm=c9f3f3d8b10e865128a7a1abce949bc8ec13d7ced9643bb1d3e9901af1355f84&", "plus_skill2": "https://cdn.discordapp.com/attachments/1517544848918450191/1577787735970947103/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_2-1.gif?ex=6b298fd6&is=6b283e56&hm=92eb516328893a997b349bb93686c8ca297dc83c8d8d0685c83819b2fb55effa&", "plus_skill3": "https://cdn.discordapp.com/attachments/1517544848918450191/1577787774768254996/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_3-1a.gif?ex=6b298fdf&is=6b283e5f&hm=a25b1f1c59199212f9a1f8d5c025795faaa1411baca5a1be9874a5c493d89a5d&", "plus_skill3_pot": "https://cdn.discordapp.com/attachments/1517544848918450191/1577787845173846186/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_3-1b.gif?ex=6b298ff0&is=6b283e70&hm=fa0b969493391d0619860df03bd0aac67a272634e1bc9e2898a2b3a5859ea69d&",
    "minus_skill1": "https://cdn.discordapp.com/attachments/1517544848918450191/1577790864342777916/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_1-2.gif?ex=6b2992bf&is=6b28413f&hm=dc0bce2438e40da22086470377aa6cfca3e8881819d4c213d5b3b18dd5fbb791&", "minus_skill2": "https://cdn.discordapp.com/attachments/1517544848918450191/1577790902284460102/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_2-2.gif?ex=6b2992c9&is=6b284149&hm=2351f2e4a13a6a7948f9720589787ad1b3269356946303136900f14861197a8a&", "minus_skill3": "https://cdn.discordapp.com/attachments/1517544848918450191/1577790994999410688/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_3-2a.gif?ex=6b2992df&is=6b28415f&hm=cc2bab44e2e2fce94ad505539221224a434dc0f4946c0bfe6fa4292fe11475ef&", "minus_skill3_hyst": "https://cdn.discordapp.com/attachments/1517544848918450191/1577791057326768158/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_3-2b.gif?ex=6b2992ee&is=6b28416e&hm=6c0320e77818ef3082ea4cf48d92c133f804a6107902e52169e092ce9b710109&",
    "transition": "https://cdn.discordapp.com/attachments/1517544848918450191/1577815275997503519/Lobotomy_E.G.O_In_the_Name_of_Love_and_Hate_Don_Quixote_Acquisition_Video.gif?ex=6b29a97c&is=6b2857fc&hm=e2c4fba6fcab8a05278cd805576bbe03e7eee2403f41ad0c454f6bd77508a61e&",   # cutscene đổi dạng (nếu có)
    "ego_awaken_idle": "https://limbuscompany.wiki.gg/images/In_the_Name_of_Love_and_Hate_Don_Quixote_Awakening_Attack.gif", "ego_corrosion_idle": "https://limbuscompany.wiki.gg/images/Corrosion_In_the_Name_of_Love_and_Hate_Don_Quixote_Attack.gif",   # ảnh IDLE (tụ lực) của E.G.O: hiện ở các VÒNG Clash của E.G.O (trống -> rơi về idle Plus/Minus)
    "ego_awaken": "https://cdn.discordapp.com/attachments/1517544848918450191/1577809892394401922/In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_Awakening.gif?ex=6b29a478&is=6b2852f8&hm=88150016dd3b30150d365ef72dc98e3eac331adf5cb7a1ce14cd7df41253a8da&", "ego_corrosion": "https://cdn.discordapp.com/attachments/1517544848918450191/1577809923683909705/In_the_Name_of_Love_and_Hate_Don_Quixote_Skill_Corrosion.gif?ex=6b29a480&is=6b285300&hm=7a1f3d39ba02804b3264b4f3f2d1054101e1cf40e2d7c39c74287236bd341d13&",   # ảnh E.G.O đánh ra: hiện ở embed tung lại xu sau Clash + đòn một chiều (tab Skill Animations -> "Awakening Attack" / "Corrosion Attack"; trống -> rơi về profile)
}


def image(kind: str, form: str = "plus") -> str:
    return IMG.get(f"{form}_{kind}") or IMG.get(f"plus_{kind}") or ""


def skill_image(name: str, s: dict | None = None) -> str:
    """Ảnh thẻ skill theo DẠNG (Regular/Plus vs Reversed/Minus). Không có URL -> "" (nơi gọi rơi về ảnh Attack).
    Biến thể Skill 3: 3-1 với Love/Hate Potency >= 2 -> plus_skill3_pot; 3-2 sau khi [On Use] tiêu 3 Hysteria -> minus_skill3_hyst."""
    k = _KEY_OF.get(name)
    if k not in ("1-1", "1-2", "2-1", "2-2", "3-1", "3-2"):
        return ""
    form, slot = ("plus" if k.endswith("1") else "minus"), k[0]
    s = s or {}
    if k == "3-1" and s.get("lh_pot", 0) >= 2:
        return IMG.get("plus_skill3_pot") or IMG.get("plus_skill3") or ""
    if k == "3-2" and s.get("hyst_used", 0) >= HYST_MAX:
        return IMG.get("minus_skill3_hyst") or IMG.get("minus_skill3") or ""
    return IMG.get(f"{form}_skill{slot}") or ""


# ---- helper hiệu ứng, cùng schema core/skill_effects.py ----
def _rupt(c, n, nocrack=False):
    return {"when": "on_hit", "if": {"coin": c, **({"coin_cracked": False} if nocrack else {})}, "do": "inflict_status", "status": "rupture", "amount": n}


def _sink(c, n, nocrack=False):
    return {"when": "on_hit", "if": {"coin": c, **({"coin_cracked": False} if nocrack else {})}, "do": "inflict_status", "status": "sink", "amount": n}


def _lh(c, n):    # hiệu ứng TỰ CHẾ: skill_effects.fire() bỏ qua do lạ -> qoh_state tự áp qua custom_hit_events()
    return {"when": "on_hit", "if": {"coin": c}, "do": "gain_lh_count", "amount": n}


def _mark(c):
    return {"when": "on_hit", "if": {"coin": c}, "do": "mark_villainy"}


SKILLS: dict[str, dict] = {
    NAMES["1-1"]: dict(slot=1, form="plus", type="blunt", base=3, coin=4, coins=[N, N], level="66 (65+1)", sin="wrath",
                       coin_fx={2: [_lh(2, 3), _rupt(2, 3)]}),
    NAMES["1-2"]: dict(slot=1, form="minus", type="blunt", base=12, coin=-4, coins=[N, N], level="68 (65+3)", sin="wrath", sp_loss=5,
                       coin_fx={2: [_lh(2, 3), _sink(2, 3)]}),
    NAMES["2-1"]: dict(slot=2, form="plus", type="blunt", base=6, coin=5, coins=[N, N], level="67 (65+2)", sin="envy",
                       coin_fx={1: [_lh(1, 4)], 2: [_rupt(2, 2), _mark(2)]}),
    NAMES["2-2"]: dict(slot=2, form="minus", type="blunt", base=15, coin=-6, coins=[N, N], level="69 (65+4)", sin="envy", sp_loss=8,
                       coin_fx={1: [_lh(1, 3)], 2: [_sink(2, 2), _mark(2)]}),
    NAMES["3-1"]: dict(slot=3, form="plus", type="blunt", base=5, coin=4, coins=[U, U, U], level="68 (65+3)", sin="envy",
                       coin_fx={2: [_rupt(2, 2, True)], 3: [_rupt(3, 2, True)]}),
    NAMES["3-2"]: dict(slot=3, form="minus", type="blunt", base=20, coin=-6, coins=[U, U, U], level="70 (65+5)", sin="envy", sp_loss=10,
                       coin_fx={2: [_sink(2, 2, True)], 3: [_sink(3, 2, True)]}),
}
DEFENSES: dict[str, dict] = {
    NAMES["D"]: dict(kind="guard", name=NAMES["D"], base=2, coin=10, coins=[U], type="blunt", level="65 (65+0)", form="both", sin="envy"),
}
ALL = {**SKILLS, **DEFENSES}
BASE_SLOT_NAMES = {f: {sl: NAMES[f"{sl}-{FORM_COL[f]}"] for sl in (1, 2, 3)} for f in ("plus", "minus")}


# =====================================================================================
# TRUY VẤN DỮ LIỆU (cùng chữ ký data/don_kit.py)
# =====================================================================================
def skill(name: str) -> dict:
    return ALL[name]


def all_names() -> list[str]:
    return list(ALL)


def is_base_attack(name: str) -> bool:
    return name in SKILLS


def form_skills(form: str = "plus") -> dict[int, str]:
    return dict(BASE_SLOT_NAMES["minus" if form == "minus" else "plus"])


def dashboard(form: str = "plus") -> list[tuple[int, str]]:
    names = form_skills(form)
    return [(sl, names[sl]) for sl in (1, 2, 3) for _ in range(AMT[sl])]


def defense_for(form: str = "plus") -> dict:
    d = DEFENSES[NAMES["D"]]
    return {"kind": d["kind"], "name": d["name"], "base": d["base"], "coin": d["coin"], "coins": len(d["coins"])}


def n_coins(name: str) -> int:
    return len(ALL[name]["coins"])


def offense_level(name: str) -> int:
    return int(str(ALL[name]["level"]).split()[0])


def form_of_sp(sp: int) -> str:
    return "plus" if sp >= 0 else "minus"


def damage_types() -> dict[str, str]:
    return {n: s["type"] for n, s in ALL.items()}


def coin_types_table() -> dict[str, list[str]]:
    return {n: list(s["coins"]) for n, s in ALL.items()}


def atk_weights() -> dict[str, int]:
    return {n: ATK_WEIGHT for n in ALL}


def skill_power_entries() -> dict[str, tuple]:
    """Mục cho data/skill_power.py::SKILL_POWER: (Base, Coin, [loại xu]). Coin Power có thể ÂM (skill dạng minus)."""
    return {n: (s["base"], s["coin"], list(s["coins"])) for n, s in ALL.items()}


def profile_override(name: str, *_a, **_k):
    if name not in ALL:
        return None
    s = ALL[name]
    return s["base"], s["coin"], list(s["coins"])


def identity_skills_text(form: str = "plus") -> str:
    """Chuỗi `skills` cho Identity (định dạng giống don_kit/rien_kit). DMG luôn in dạng min-max (Coin âm thì max là Base)."""
    lines = []
    for n in list(form_skills(form).values()) + [NAMES["D"]]:
        s, k = ALL[n], n_coins(n)
        ends = (s["base"], s["base"] + s["coin"] * k)
        lines.append(f"**{n}:** {k} Dice, {min(ends)}-{max(ends)} DMG, 0 CD")
    return "\n".join(lines)


def atk_range_text() -> str:
    """Giá trị cho Identity.atk (min-max sát thương thô của Skill 1-1)."""
    s = SKILLS[NAMES["1-1"]]
    return f"{s['base']}-{s['base'] + s['coin'] * len(s['coins'])}"


def skill_effects_for_engine(name: str, unlock: int = 0) -> list[dict]:
    """Hiệu ứng [On Hit] mà core/skill_effects.fire() chạy được (Rupture / Sinking). Hiệu ứng tự chế đã lọc ra."""
    s = ALL[name]
    out = []
    for c in sorted(s.get("coin_fx", {})):
        out.extend(dict(e) for e in s["coin_fx"][c] if e["do"] == "inflict_status")
    return out


def custom_hit_events(name: str) -> dict[int, list[dict]]:
    """{số xu 1-based: [hiệu ứng tự chế]} — gain_lh_count / mark_villainy, qoh_state.on_hit() áp."""
    s = ALL[name]
    return {c: [dict(e) for e in fx if e["do"] in ("gain_lh_count", "mark_villainy")] for c, fx in s.get("coin_fx", {}).items()
            if any(e["do"] in ("gain_lh_count", "mark_villainy") for e in fx)}


# =====================================================================================
# TÀI NGUYÊN: dict `s` = {lh_pot, lh_cnt, lh_consumed, hyst, arcana, rc_uses}
# =====================================================================================
def fresh_resources() -> dict:
    return {"lh_pot": 0, "lh_cnt": 0, "lh_consumed": 0, "hyst": 0, "arcana": 0, "rc_uses": 0, "hyst_used": 0}


def gain_count(s: dict, n: int) -> int:
    before = s["lh_cnt"]
    s["lh_cnt"] = max(0, min(LH_COUNT_MAX, before + int(n)))
    return s["lh_cnt"] - before


def consume_count(s: dict, n: int) -> bool:
    """Tiêu đúng n Count nếu đủ; cộng dồn vào lh_consumed và +1 Potency mỗi 10 Count tiêu."""
    n = int(n)
    if n <= 0 or s["lh_cnt"] < n:
        return False
    s["lh_cnt"] -= n
    old = s["lh_consumed"]
    s["lh_consumed"] = old + n
    gained = s["lh_consumed"] // LH_CONSUME_PER_POTENCY - old // LH_CONSUME_PER_POTENCY
    if gained:
        s["lh_pot"] = min(LH_POTENCY_CAP, s["lh_pot"] + gained)
    return True


def _mods() -> dict:
    return {"base_power": 0, "coin_power": 0, "clash_power": 0, "dmg": 0.0, "atk_weight": 0, "sp_loss": 0,
            "sub_target_mult": 1.0, "logs": []}


def _scaled(s: dict, m: dict, key: str, label: str, per: int = 5, cap: int = 4) -> None:
    k = min(cap, s["lh_cnt"] // per)
    if k and consume_count(s, per * k):
        m[key] += k
        m["logs"].append(f"[On Use] Tiêu {per * k} Love/Hate Count: {label} +{k}")


def on_use(name: str, s: dict, sp: int = 0) -> dict:
    """Chạy [On Use] của skill `name` lên tài nguyên `s` (có TIÊU/CỘNG Count, Hysteria) và trả mods:
    base_power / coin_power / clash_power (cộng vào SkillProfile: base_power / coin_power / clash_power_bonus),
    dmg (+% cả skill, cộng dồn: dyn *= 1 + dmg), atk_weight (+N), sp_loss (trừ SP, xem sp_after_loss), sub_target_mult."""
    m = _mods()
    L = m["logs"]
    k, pot = _KEY_OF.get(name), s["lh_pot"]
    if k == "1-1":
        if consume_count(s, 5):
            m["coin_power"] += 1
            L.append("[On Use] Tiêu 5 Love/Hate Count: Coin Power +1")
        if pot // 2:
            c = min(2, pot // 2)
            m["coin_power"] += c
            L.append(f"[On Use] Love/Hate {pot}: Coin Power +{c}")
        gain_count(s, 3)
    elif k == "1-2":
        d = min(0.15, 0.05 * s["hyst"])
        if d:
            m["dmg"] += d
            L.append(f"Hysteria {s['hyst']}: +{d:.0%} sát thương")
        if consume_count(s, 5):
            m["base_power"] += 1
            L.append("[On Use] Tiêu 5 Love/Hate Count: Base Power +1")
        if pot // 2:
            b = min(2, pot // 2)
            m["base_power"] += b
            L.append(f"[On Use] Love/Hate {pot}: Base Power +{b}")
        gain_count(s, 3)
        m["sp_loss"] = 5
    elif k == "2-1":
        d = min(0.75, 0.125 * pot)
        if d:
            m["dmg"] += d
            L.append(f"Love/Hate {pot}: +{d:.1%} sát thương")
        if consume_count(s, 6):
            m["coin_power"] += 1
            L.append("[On Use] Tiêu 6 Love/Hate Count: Coin Power +1")
        gain_count(s, 5)
    elif k == "2-2":
        b = min(2, s["hyst"])
        if b:
            m["base_power"] += b
            L.append(f"Hysteria {s['hyst']}: Base Power +{b}")
        if s["hyst"] >= HYST_MAX:
            m["atk_weight"] += 1
            L.append("3 Hysteria: Atk Weight +1")
        m["sub_target_mult"] = 0.5
        if consume_count(s, 6):
            m["base_power"] += 1
            L.append("[On Use] Tiêu 6 Love/Hate Count: Base Power +1")
        gain_count(s, 5)
        m["sp_loss"] = 8
    elif k == "3-1":
        d = min(0.90, 0.30 * s["arcana"])
        if d:
            m["dmg"] += d
            L.append(f"Magical Arcana {s['arcana']}: +{d:.0%} sát thương")
        if pot >= 2:
            m["base_power"] += 2
            e = min(1.25, 0.25 * pot)
            m["dmg"] += e
            L.append(f"[On Use] Love/Hate {pot}: Base Power +2, +{e:.0%} sát thương")
        _scaled(s, m, "coin_power", "Coin Power")
        gain_count(s, 6)
    elif k == "3-2":
        h = s["hyst"]
        s["hyst_used"] = h
        if h:
            s["hyst"] = 0
            m["clash_power"] += min(3, h)
            L.append(f"[On Use] Tiêu {h} Hysteria: Clash Power +{min(3, h)}")
        _scaled(s, m, "clash_power", "Clash Power")
        d = min(1.50, 0.30 * s["lh_pot"])
        if d:
            m["dmg"] += d
            L.append(f"Love/Hate {s['lh_pot']}: +{d:.0%} sát thương")
        m["sub_target_mult"] = 0.5
        m["sp_loss"] = 10
    elif k == "D":
        b = min(3, s["hyst"])
        if b:
            m["base_power"] += b
            L.append(f"[On Use] Hysteria {s['hyst']}: Base Power +{b}")
        if s["rc_uses"] < RAPID_CHANT_COUNT_PER_TURN:
            s["rc_uses"] += 1
            gain_count(s, 4)
    return m


def before_attack(name: str, s: dict, single_target: bool, cracked: int) -> dict:
    """[Before Attack] của 3-2: tiêu hết Magical Arcana -> +1 Atk Weight/stack (max 3), +1 nếu [On Use] đã tiêu 3 Hysteria;
    1 mục tiêu + Atk Weight>=2 -> +(20 x (AW-1))% (max 80%); Base Power -6 mỗi xu đã nứt (max -18). Skill khác -> mods rỗng."""
    m = _mods()
    if _KEY_OF.get(name) != "3-2":
        return m
    a = min(ARCANA_MAX, s["arcana"])
    if a:
        s["arcana"] = 0
        m["atk_weight"] += a
        m["logs"].append(f"[Before Attack] Tiêu {a} Magical Arcana: Atk Weight +{a}")
    if s.get("hyst_used", 0) >= HYST_MAX:
        m["atk_weight"] += 1
        m["logs"].append("[Before Attack] Đã tiêu 3 Hysteria: Atk Weight +1")
    aw = ATK_WEIGHT + m["atk_weight"]
    if single_target and aw >= 2:
        d = min(0.80, 0.20 * (aw - 1))
        m["dmg"] += d
        m["logs"].append(f"[Before Attack] 1 mục tiêu, Atk Weight {aw}: +{d:.0%} sát thương")
    pen = min(18, 6 * max(0, int(cracked)))
    if pen:
        m["base_power"] -= pen
        m["logs"].append(f"[Before Attack] {cracked} xu nứt: Base Power -{pen}")
    return m


def attack_end(name: str, s: dict) -> list[str]:
    """[Attack End] Skill 3-1: +1 Magical Arcana."""
    if _KEY_OF.get(name) == "3-1":
        s["arcana"] = min(ARCANA_MAX, s["arcana"] + 1)
        return [f"[Attack End] +1 Magical Arcana ({s['arcana']}/{ARCANA_MAX})"]
    return []


def passive_damage(s: dict, form: str) -> float:
    """+% sát thương của Base Attack Skill từ passive: Magical Girl of Love/Queen of Hatred (2%/Potency, max 10%),
    Here Comes Magical Girl! (3%/Potency, max 15%, dạng plus), Magical Arcana (5%/stack). Cộng dồn."""
    pot = s["lh_pot"]
    d = min(PASSIVE_LH_DMG[1], PASSIVE_LH_DMG[0] * pot) + ARCANA_DMG_PER * s["arcana"]
    if form == "plus":
        d += min(PLUS_FORM_LH_DMG[1], PLUS_FORM_LH_DMG[0] * pot)
    return d


def sp_after_loss(sp: int, loss: int) -> int:
    """SP sau khi mất `loss` do Base Attack Skill: không kéo xuống dưới -40 (nếu đã thấp hơn thì giữ nguyên)."""
    if loss <= 0:
        return sp
    return sp if sp <= SP_FLOOR_SKILL_LOSS else max(SP_FLOOR_SKILL_LOSS, sp - loss)


def reversed_beats_heal(sp: int) -> int:
    """3-2 [Turn End]: SP<0 và != -45 -> hồi clamp(2 x |SP|, 10, 50) (⚠️ suy đoán, xem docstring đầu file)."""
    if sp >= 0 or sp <= SP_MIN:
        return 0
    return max(10, min(50, 2 * (-sp)))


def skill_card_lines(name: str) -> list[str]:
    """Dòng mô tả tiếng Việt cho thẻ skill / `/nham`."""
    from data.atk_weight import weight_squares  # import trễ như don_kit
    s = ALL[name]
    face = "".join("🔴" if t == U else "🟡" for t in s["coins"])
    sign = f"+{s['coin']}" if s["coin"] >= 0 else str(s["coin"])
    form = {"plus": "Dạng Plus (SP≥0)", "minus": "Dạng Minus (SP<0)", "both": "Cả hai dạng"}[s["form"]]
    lines = [f"**{name}**", f"{BASE_VI[s['type']]} · {s['base']} {sign} · {face} · Lv {offense_level(name)} · Atk Weight {weight_squares(ATK_WEIGHT) or 1} · {form}"]
    if s.get("kind") == "guard":
        lines.append("[Clashable Guard]")
    if s.get("sp_loss"):
        lines.append(f"[On Use] Lose {s['sp_loss']} SP (không xuống dưới -40)")
    for c in sorted(s.get("coin_fx", {})):
        for e in s["coin_fx"][c]:
            tag = "On Hit without Cracking" if (e.get("if") or {}).get("coin_cracked") is False else "On Hit"
            if e["do"] == "gain_lh_count":
                what = f"Gain +{e['amount']} Love/Hate Count"
            elif e["do"] == "mark_villainy":
                what = "Inflict Mark of Villainy (mục tiêu chính, lượt sau)"
            else:
                what = f"Inflict {e['amount']} {e['status'].capitalize()}"
            lines.append(f"Xu {c} [{tag}] {what}")
    return lines


# =====================================================================================
# E.G.O (Uptie IV) — "In the Name of Love and Hate - Major Arcana Slave!!!" (Awakening, SP>=0 lúc dùng) /
#                    "Maximized Reversed Arcana Slave - Erasure of Hatred" (Corrosion, SP<0 lúc dùng). Wiki Threadspin Tier 4.
# Charge Potency = entity["status"]["charge_pot"], Charge Count = ["charge_cnt"] (core/status_effects.py mục 18).
# ⚠️ Giả định: Envy Reson. = 0 (bot chưa có); Magical Girl's Chant chỉ ghi log; Atk Weight gốc 5 (5 ô vàng) + phần cộng thêm theo Charge (tối đa +5);
#    chi phí 30 SP (Overclock 45 chưa làm); damage type Blunt như các skill của kit; xu Unbreakable tung ngửa theo SP (50% + SP%).
# =====================================================================================
EGO_COST, EGO_COOLDOWN = 30, 2
EGO_AW_CAP = 5            # phần Atk Weight CỘNG THÊM theo Charge (max 5)
EGO_ATK_WEIGHT = 5        # Atk Weight gốc của E.G.O (5 ô vàng trên thẻ, cả Awakening lẫn Corrosion)
EGO_QUOTES = {   # câu thoại trên wiki (ảnh chụp)
    "awaken": ("Heed me, thou that art more azure than justice and more crimson than love…\n"
               "In the name of those buried in destiny… I shall make this oath to the light.\n"
               "Mark the hateful beings who stand before us…\n"
               "Let your strength merge with mine, so that we may deliver the power of love to all…\nARCANA SLAVE!"),
    "corrosion": ("To those hateful beings that stand before my path…\n"
                  "Nngh… beings that are neither good nor evil, beings that deserve to be purged…\n"
                  "I shall show them the great power of love…\n"
                  "Hah. None of these matters. Someone has to fill the role of villain. And that's you.\n"
                  "I am the chosen one… I'm not like you… I'm different!!!"),
}
# Lồng tiếng câu thoại E.G.O (TUỲ CHỌN). "" = không phát gì (cứ để trống, thêm sau). Điền 1 trong 2 kiểu:
#   • URL trực tiếp tới file âm thanh (.mp3/.ogg/.wav) — ⚠️ link cdn.discordapp.com có ex=/is=/hm= sẽ HẾT HẠN sau vài ngày, nên ưu tiên host cố định;
#   • đường dẫn file trong repo, VD "data/audio/qoh_awaken.mp3" (ổn định nhất).
# Bot gửi file này ngay lúc câu thoại ĐẦU TIÊN hiện ra (1 file cho cả đoạn thoại của dạng đó).
EGO_AUDIO = {"awaken": "", "corrosion": ""}
EGO_QUOTE_DELAY = 3.0     # giây giữa hai câu thoại (câu cuối giữ thêm đúng chừng đó rồi mới tung lại xu)
EGO_QUOTE_HEADING = "##"       # cỡ chữ Discord của câu thoại: "#" siêu to · "##" to vừa · "###" nhỏ hơn · "" chữ thường
EGO_QUOTE_ACCUMULATE = False   # False: mỗi lúc chỉ 1 câu `# chữ to` (thay dần như phụ đề); True: giữ các câu trước, chồng dần
EGO = {
    "awaken": dict(name="In the Name of Love and Hate - Major Arcana Slave!!!", base=16, coin=5, coins=[U, U], level="68 (65+3)",
                   count_turn_cap=10, rupt_cap=4, status="rupture", heal_cap=0.10, heal_allies=5),
    "corrosion": dict(name="Maximized Reversed Arcana Slave - Erasure of Hatred", base=31, coin=-12, coins=[U, U], level="70 (65+5)",
                      count_turn_cap=14, rupt_cap=4, status="sink", cracked_pen=12, cracked_pen_cap=24),
}
for _k in EGO.values():
    _k.update(type="blunt")


def ego_offense_level(corrosion: bool) -> int:
    """Offense Level của thẻ E.G.O (wiki: Awakening 68 = 65+3, Corrosion 70 = 65+5)."""
    return int(str(EGO[ego_key(corrosion)]["level"]).split()[0])


def ego_key(corrosion: bool) -> str:
    return "corrosion" if corrosion else "awaken"


def ego_idle_image(corrosion: bool) -> str:
    """Ảnh idle (tụ lực) của E.G.O - hiện ở các vòng Clash trước khi đòn E.G.O đánh ra. Chưa điền -> chuỗi rỗng (nơi gọi rơi về idle Plus/Minus)."""
    return IMG.get("ego_" + ego_key(corrosion) + "_idle") or ""


def ego_attack_image(corrosion: bool) -> str:
    """Ảnh E.G.O đánh ra (lúc tung lại xu sau Clash). Chưa điền -> chuỗi rỗng."""
    return IMG.get("ego_" + ego_key(corrosion)) or ""


def ego_quote_lines(corrosion: bool) -> list[str]:
    """Các câu thoại của E.G.O (mỗi dòng của EGO_QUOTES là 1 câu, hiện lần lượt cách nhau EGO_QUOTE_DELAY giây)."""
    return [l.strip() for l in EGO_QUOTES[ego_key(corrosion)].split("\n") if l.strip()]


def ego_audio(corrosion: bool) -> str:
    """URL/đường dẫn file lồng tiếng của dạng E.G.O này; chưa điền -> chuỗi rỗng (bot bỏ qua phần âm thanh)."""
    return (EGO_AUDIO.get(ego_key(corrosion)) or "").strip()


def ego_quote_payload(corrosion: bool) -> dict:
    """Gói dữ liệu cho cutscene thoại E.G.O (đặt vào scene["ego_quote"]; combat.py đọc: lines / delay / audio / corrosion)."""
    return {"lines": ego_quote_lines(corrosion), "delay": float(EGO_QUOTE_DELAY), "audio": ego_audio(corrosion), "corrosion": bool(corrosion),
            "accumulate": bool(EGO_QUOTE_ACCUMULATE), "heading": EGO_QUOTE_HEADING}


def ego_names() -> list[str]:
    return [e["name"] for e in EGO.values()]


def ego_plan(corrosion: bool, form: str, pot: int, cnt: int, hyst: int, marked: bool, envy: int = 0) -> dict:
    """[Before Attack] của E.G.O: Atk Weight cộng thêm (max 5), % sát thương, Count sẽ bị tiêu (Corrosion), số đồng đội nhận Chant (Awakening)."""
    out = {"atk_weight": 0, "dmg": 0.0, "consume": 0, "chant": None, "logs": []}
    L = out["logs"]
    if not corrosion:
        out["chant"] = (min(4, 1 + envy // 2), 2 if form == "plus" else 1)
        L.append(f"[Before Attack] Magical Girl's Chant x{out['chant'][1]} lên {out['chant'][0]} đồng đội ngẫu nhiên (Max Stack 2)")
        aw = pot if form == "plus" else pot - 1
    else:
        aw = pot + 1 if form == "minus" else pot
        c = min(0.50, 0.025 * cnt)
        if cnt:
            out["consume"] = cnt
            out["dmg"] += c
            L.append(f"[Before Attack] Tiêu {cnt} Charge Count: +{c:.1%} sát thương")
        if marked:
            d = min(0.50, 0.10 * pot) if hyst > 0 else min(0.25, 0.05 * pot)
            if d:
                out["dmg"] += d
                L.append(f"[Before Attack] Mục tiêu có Mark of Villainy{' + Hysteria' if hyst > 0 else ''}: +{d:.0%} sát thương")
        e = min(0.30, 0.10 * (envy // 2))
        if e:
            out["dmg"] += e
            L.append(f"[Before Attack] Envy Reson. {envy}: +{e:.0%} sát thương")
    aw = max(0, min(EGO_AW_CAP, aw))
    if aw:
        out["atk_weight"] = aw
        L.append(f"[Before Attack] Charge {pot}: Atk Weight +{aw}")
    return out


if __name__ == "__main__":
    S = lambda **k: {**fresh_resources(), **k}
    assert len(SKILLS) == 6 and len(DEFENSES) == 1 and all(offense_level(n) >= 65 for n in ALL)
    assert [n_coins(NAMES[k]) for k in ("1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "D")] == [2, 2, 2, 2, 3, 3, 1]
    assert skill_power_entries()[NAMES["1-2"]] == (12, -4, [N, N]) and skill_power_entries()[NAMES["3-2"]] == (20, -6, [U, U, U])
    assert defense_for()["coin"] == 10 and [sl for sl, _ in dashboard("minus")] == [1, 1, 1, 2, 2, 3]
    assert form_skills("minus")[3] == NAMES["3-2"] and form_of_sp(0) == "plus" and form_of_sp(-1) == "minus"
    # 1-1: Count 7, Potency 4 -> tiêu 5 (CP+1), Potency//2 = 2 (CP+2), gain +3
    s = S(lh_pot=4, lh_cnt=7)
    m = on_use(NAMES["1-1"], s)
    assert m["coin_power"] == 3 and s["lh_cnt"] == 5 and s["lh_consumed"] == 5
    on_use(NAMES["1-1"], s)                                     # tiêu thêm 5 -> cộng dồn 10 -> Potency +1
    assert s["lh_consumed"] == 10 and s["lh_pot"] == 5
    # 1-2: Hysteria 3 -> +15% ; Count 4 không đủ để tiêu ; Potency 1 -> không cộng Base ; mất 5 SP
    s = S(lh_pot=1, lh_cnt=4, hyst=3)
    m = on_use(NAMES["1-2"], s)
    assert abs(m["dmg"] - 0.15) < 1e-9 and m["base_power"] == 0 and m["sp_loss"] == 5 and s["lh_cnt"] == 7
    # 2-1: Potency 8 -> +75% (trần) ; Count 6 -> tiêu 6 CP+1 ; gain 5 (Count 0 -> 5)
    s = S(lh_pot=8, lh_cnt=6)
    m = on_use(NAMES["2-1"], s)
    assert abs(m["dmg"] - 0.75) < 1e-9 and m["coin_power"] == 1 and s["lh_cnt"] == 5
    # 2-2: 3 Hysteria -> Base +2, AW +1, nhận 50% vs phụ
    s = S(hyst=3)
    m = on_use(NAMES["2-2"], s)
    assert m["base_power"] == 2 and m["atk_weight"] == 1 and m["sub_target_mult"] == 0.5 and m["sp_loss"] == 8
    # 3-1: Potency 5, Arcana 2, Count 20 -> dmg 0.6 + 1.25 = 1.85 ; Base +2 ; tiêu 20 -> CP +4 ; gain +6
    s = S(lh_pot=5, lh_cnt=20, arcana=2)
    m = on_use(NAMES["3-1"], s)
    assert abs(m["dmg"] - 1.85) < 1e-9 and m["base_power"] == 2 and m["coin_power"] == 4 and s["lh_cnt"] == 6 and s["lh_pot"] == 7
    assert attack_end(NAMES["3-1"], s) and s["arcana"] == 3 and not attack_end(NAMES["1-1"], s)
    # 3-2: Hysteria 3 + Count 10 -> Clash +3 +2 ; Potency 1 -> +30% ; [Before Attack]: Arcana 3 -> AW +3, +1 (3 Hysteria) -> AW 5 -> +80% ; 2 xu nứt -> -12
    s = S(lh_pot=1, lh_cnt=10, hyst=3, arcana=3)
    m = on_use(NAMES["3-2"], s)
    assert m["clash_power"] == 5 and s["hyst"] == 0 and m["sp_loss"] == 10 and s["lh_cnt"] == 0
    b = before_attack(NAMES["3-2"], s, True, 2)
    assert b["atk_weight"] == 4 and abs(b["dmg"] - 0.80) < 1e-9 and b["base_power"] == -12 and s["arcana"] == 0
    assert before_attack(NAMES["3-2"], S(), False, 9)["base_power"] == -18 and not before_attack(NAMES["1-1"], S(), True, 3)["logs"]
    # Defense: Hysteria 2 -> Base +2 ; gain +4 tối đa 2 lần/lượt
    s = S(hyst=2)
    assert on_use(NAMES["D"], s)["base_power"] == 2 and on_use(NAMES["D"], s)["base_power"] == 2 and on_use(NAMES["D"], s)["base_power"] == 2 and s["lh_cnt"] == 8
    # passive
    assert abs(passive_damage(S(lh_pot=9, arcana=3), "plus") - (0.10 + 0.15 + 0.15)) < 1e-9 and abs(passive_damage(S(lh_pot=2), "minus") - 0.04) < 1e-9
    # SP
    assert sp_after_loss(-37, 5) == -40 and sp_after_loss(-42, 5) == -42 and sp_after_loss(10, 5) == 5
    assert reversed_beats_heal(-3) == 10 and reversed_beats_heal(-20) == 40 and reversed_beats_heal(-40) == 50 and reversed_beats_heal(0) == 0 and reversed_beats_heal(-45) == 0
    # hiệu ứng
    assert {e["status"] for n in ALL for e in skill_effects_for_engine(n)} == {"rupture", "sink"}
    assert custom_hit_events(NAMES["2-1"]) == {1: [_lh(1, 4)], 2: [_mark(2)]} and 2 in custom_hit_events(NAMES["1-1"])
    assert len(identity_skills_text("plus").splitlines()) == 4
    assert identity_skills_text("minus").splitlines()[0].endswith("2 Dice, 4-12 DMG, 0 CD")   # Base 12, Coin -4 x2 -> in min-max
    print(identity_skills_text("minus"))
    # E.G.O
    p = ego_plan(False, "plus", 3, 4, 0, False); assert p["atk_weight"] == 3 and p["chant"] == (1, 2) and p["consume"] == 0
    p = ego_plan(False, "minus", 9, 0, 0, False); assert p["atk_weight"] == 5 and p["chant"][1] == 1
    p = ego_plan(True, "minus", 2, 30, 0, True); assert p["atk_weight"] == 3 and p["consume"] == 30 and abs(p["dmg"] - (0.5 + 0.10)) < 1e-9
    p = ego_plan(True, "plus", 9, 4, 1, True); assert abs(p["dmg"] - (0.10 + 0.50)) < 1e-9 and p["atk_weight"] == 5
    assert ego_key(True) == "corrosion" and len(ego_names()) == 2
    print("qoh_don_kit: đạt")
