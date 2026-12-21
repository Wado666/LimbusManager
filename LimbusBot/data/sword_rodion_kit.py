"""data/sword_rodion_kit.py

NGUỒN DUY NHẤT cho kit "Lobotomy E.G.O::The Sword Sharpened with Tears Rodion" (Identity người chơi, 3★, Walpurgisnacht VI,
Uptie IV, thang x1) theo limbuscompany.wiki.gg + ảnh thẻ skill + tooltip bạn gửi. Thuần Python, KHÔNG import discord/battle/core/data.*
(cùng khuôn data/qoh_don_kit.py) nên identities / skill_power / coin_kit / damage_kit / defense_skills import được mà không vòng.

Đọc thẻ: "4 + 4" = Base Power 4, Coin Power +4; "10 - 4" = Base 10, Coin Power -4 (ÂM). Mọi skill Atk Weight 1.
Hai DẠNG theo SP đầu lượt (Turn Start) — khớp tab Gallery "Blessing" / "Despair":
  • blessing (SP >= 0) = Plus Coin Skills  -> Skill 1-1 / 2-1 / 3-1 + Defense 1 "The Knight's Faith" (Clashable GUARD)
  • despair  (SP <  0) = Minus Coin Skills -> Skill 1-2 / 2-2 / 3-2 + Defense 2 "Weathered Pride"   (Clashable COUNTER)
  Wiki ghi Amt x0 cho skill dạng despair (chỉ thay vào khi đổi dạng); bot coi Amt giống blessing (3/2/1), cùng quy ước don_kit/qoh_don_kit.

Tài nguyên riêng — dict `s` (xem fresh_resources(); nơi gọi lưu trong player dict):
  • Deep Tears    : Unique Charge (Potency cố định), tối đa 20, do skill TIÊU. Khi nhận Charge Count thì nhận Deep Tears thay thế.
  • Protecting Sword (blessing) / Piercing Sword (despair): mỗi 8 |SP| = +1 stack (max 5), hết hạn cuối lượt.
  • Tear-sharpened: tối đa 3 stack; +10% sát thương/stack (max 30%); cuối lượt mất (stack x 15) SP; đủ 3 stack -> nổ ở xu cuối của Base Skill.

Quy đổi giống don_kit/rien_kit: "+N Sinking Count" cộng CHUNG vào 1 số Sinking (bot chỉ có 1 số mỗi status).

⚠️ SUY ĐOÁN / CHƯA CÓ NGUỒN (sửa tại đây):
  • Loại sát thương: wiki xác nhận 6 skill = Pierce; icon Defense chưa thấy -> tạm Pierce (sửa ở TYPE_DEF / TYPE_OVERRIDE).
  • Thứ tự coin: Skill 2-x/3-x xu 1 không có hiệu ứng; hiệu ứng nằm ở xu 2/3 theo bảng Uptie.
  • Defense Turn End "(Stack x 15) more SP" coi là CÙNG hiệu ứng mất SP của Tear-sharpened (không trừ hai lần).
  • "reset to 0 SP ... (when in Panic or E.G.O Corrosion, recover)": bot reset về 0 SP; Panic/Corrosion chỉ đặt cờ `recovered`.
  • Aggro (Protecting +3/stack bên trái nhất, Piercing -0.15/stack): bot chưa có Aggro -> chỉ trả số qua aggro_mod().
  • Support Passive "For All Those Who Despair…" áp lên đồng đội — chỉ có hàm tính support_bonus(), chưa nối.
  • Tên identity / KEY tự đặt (SWORD_KEY) — đổi cho khớp IDENTITY_DB nếu bạn đặt khác.
"""
from __future__ import annotations

SWORD_KEY = "the sword sharpened with tears - rodion"
N, U = "normal", "unbreakable"
BASE_VI = {"blunt": "Blunt", "pierce": "Pierce", "slash": "Slash"}

# ---- chỉ số (Uptie IV) ----
HP, DEFENSE_LEVEL, SPEED = 294, 70, (4, 7)
STAGGER_PCT = (0.50,)                                   # 1 ngưỡng: 50% (147 HP)
RESISTS_TEXT = "Slash: 1.0x\nPierce: 0.5x\nBlunt: 2.0x"   # Slash Normal x1 / Pierce Ineff. x0.5 / Blunt Fatal x2
OFFENSE_BASE = 65
ATK_WEIGHT = 1

# ---- hằng số cơ chế ----
TEARS_MAX = 20                       # Deep Tears: Max Stack 20
SWORD_MAX, SWORD_SP_STEP = 5, 8      # Protecting/Piercing Sword: 1 mỗi 8 |SP|, tối đa 5
TS_MAX = 3                           # Tear-sharpened Max Stack
TS_TEARS, TS_TEARS_FULL = 5, 5       # Turn Start +5 Deep Tears; đủ 3 stack: +5 nữa
TS_DMG_PER, TS_DMG_CAP = 0.10, 0.30  # Base Attack Skill +(Stack x 10)% (max 30%)
TS_SP_PER = 15                       # Turn End: mất (Stack x 15) SP
TS_BURST_SINK, TS_BURST_COUNT, TS_BURST_DMG, TS_BURST_HEAL = 3, 3, 0.50, 30   # xu cuối: 3 Sinking (Potency) + 3 Sinking Count, +50% dmg; hồi 30 SP
SP_FLOOR_SKILL_LOSS = -40            # Whispers of the Betrayed Knight
SP_WHISPER_TRIGGER, SP_WHISPER_HOLD = -45, -44
SP_MIN, SP_MAX = -45, 45
PROT_TAKEN_PER_SP, PROT_TAKEN_CAP = 0.5, 20   # Blessing: nhận -(SP/2)% sát thương (max 20%)
DESPAIR_DMG_PER_SP, DESPAIR_DMG_CAP = 0.5, 20  # Despair: +(-SP/2)% sát thương Base Skill (max 20%)
SINK_PER_20SP_CAP = 2                # +1 Sinking mỗi 20 SP (max +2)
DEEP_TEARS_PER_USE, DEFENSE_TEARS_USES = 5, 2  # Defense [On Use] +5 Deep Tears, 2 lần/lượt
SHIELD_SP_DIV = 3                    # Defense 1: Shield = (SP / 3)% max HP (1 lần/lượt)
SUPPORT_NOTE = "For All Those Who Despair…: SP<=-15: +1 Final Power cho Minus Coin Skill của đồng đội; SP<=-30: +15% sát thương và +1 Final Power — chưa nối"

NAMES = {
    "1-1": "The Knight's Sanctuary",
    "1-2": "Faded Faith",
    "2-1": "With the Power of Justice",
    "2-2": "With the Tear-sharpened Sword",
    "3-1": "Arcana Pierce",
    "3-2": "Arcana: Tear and Pierce",
    "D1": "The Knight's Faith",
    "D2": "Weathered Pride",
}
_KEY_OF = {v: k for k, v in NAMES.items()}
AMT = {1: 3, 2: 2, 3: 1}
FORM_COL = {"blessing": "1", "despair": "2"}
TYPE_ATK, TYPE_DEF = "pierce", "pierce"   # ⚠️ chưa xác nhận icon (xem docstring)
TYPE_OVERRIDE: dict[str, str] = {}        # {"Tên skill": "blunt"} khi biết đúng

# =====================================================================================
# 🖼️ KHUNG ẢNH RODION — BẠN TỰ ĐIỀN URL (để "" = bot rơi về ảnh Blessing / ảnh mặc định)
#   Gallery > Sprites có: Idle Animation / Idle Animation (Despair) / Idle Sprite / Idle Sprite (Despair) /
#   Moving / Guard / Evade / Hurt (chỉ 1 bản, dùng chung hai dạng).  Gallery > Skill Animations: tab Blessing (Skill 1/2/3, Defense)
#   và tab Despair (Skill 1-2 / 2-2 / 3-2, Defense 2).  Discord embed KHÔNG phát .webm/.mp4: dùng ảnh / GIF / WebP.
# =====================================================================================
IMG = {
    "profile": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Profile.png",   # og:image của trang wiki
    # --- Blessing ---
    "blessing_idle": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Idle_Animation.gif",
    "blessing_idle_sprite": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Idle_Sprite.png",
    "blessing_attack": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Moving_Sprite.png",
    "blessing_focus": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Moving_Sprite.png",
    "blessing_evade": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Evade_Sprite.png",
    "blessing_block": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Guard_Sprite.png",
    "blessing_hurt": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Hurt_Sprite.png",
    # --- Despair (thiếu -> rơi về Blessing) ---
    "despair_idle": "https://limbuscompany.wiki.gg/images/thumb/Lobotomy_EGO_The_Sword_Sharpened_with_Tears_Rodion_Idle_Animation_Despair.gif/1024px-Lobotomy_EGO_The_Sword_Sharpened_with_Tears_Rodion_Idle_Animation_Despair.gif?988e88",
    "despair_idle_sprite": "https://limbuscompany.wiki.gg/images/thumb/Lobotomy_EGO_The_Sword_Sharpened_with_Tears_Rodion_Idle_Sprite_Despair.png/1024px-Lobotomy_EGO_The_Sword_Sharpened_with_Tears_Rodion_Idle_Sprite_Despair.png?fa56a2",
    "despair_attack": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Moving_Sprite.png",
    "despair_focus": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Moving_Sprite.png",
    "despair_evade": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Evade_Sprite.png",
    "despair_block": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Guard_Sprite.png",
    "despair_hurt": "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Hurt_Sprite.png",
    # --- ảnh/clip thẻ skill ---
    "blessing_skill1": "https://cdn.discordapp.com/attachments/1517544848918450191/1578144242381889577/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Skill_1-1.gif?ex=6b298a5b&is=6b2838db&hm=c11b64d1c72c1bf7270e77e1b3f8c04dcdd119c6bf718a2392409d73bde6a572&",
    "blessing_skill2": "https://cdn.discordapp.com/attachments/1517544848918450191/1578144365271060490/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Skill_2-1.gif?ex=6b298a79&is=6b2838f9&hm=807f21af68ad33605fce49b286923303e19b92f17a8f24cc94eec7f717aadf20&",
    "blessing_skill3": "https://cdn.discordapp.com/attachments/1517544848918450191/1578144391397113876/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Skill_3-1.gif?ex=6b298a7f&is=6b2838ff&hm=01cc9658ee19cd620e9c761e76ce06962f3d6f228d0dd83008f2d2b4750980be&",
    "blessing_defense": "https://cdn.discordapp.com/attachments/1517544848918450191/1578144495428440104/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Defense_1.gif?ex=6b298a98&is=6b283918&hm=dff14ee8d8b7cb8087175296d82cc231073327ee5b635cc7dc64faa763161c86&",
    "despair_skill1": "https://cdn.discordapp.com/attachments/1517544848918450191/1578146678110945280/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Skill_1-2.gif?ex=6b298ca0&is=6b283b20&hm=90dc52ebf2e32157a36aaf323956dfee62473720dec7796553d7d2c51884585f&",
    "despair_skill2": "https://cdn.discordapp.com/attachments/1517544848918450191/1578146708636962856/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Skill_2-2.gif?ex=6b298ca7&is=6b283b27&hm=1d084674f67008f5b87f0474b64975709f593dbf6ee1ab8acc08902151b9fad0&",
    "despair_skill3": "https://cdn.discordapp.com/attachments/1517544848918450191/1578146866200191198/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Skill_3-2.gif?ex=6b298ccd&is=6b283b4d&hm=ae6109d6207c0d941129a29787fdd78ec5989bd36338957765f663121253435d&",
    "despair_defense": "https://cdn.discordapp.com/attachments/1517544848918450191/1578146935171453128/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Defense_2.gif?ex=6b298cdd&is=6b283b5d&hm=e30901e17f4f30a6418133e90bfdb4019a21ccafaf55b71c9bf8b68b5d6c497c&",
    "transition": "https://cdn.discordapp.com/attachments/1517544848918450191/1578148923837517824/Lobotomy_E.G.O_The_Sword_Sharpened_with_Tears_Rodion_Acquisition_Video.gif?ex=6b298eb8&is=6b283d38&hm=999f3362b2192ce85048bca719718f9fe8907c6d5133aba1e446a6e7b96fcc72&",   # cutscene đổi dạng (nếu có)
}


def image(kind: str, form: str = "blessing") -> str:
    """kind: idle | idle_sprite | attack | focus | evade | block | hurt. Thiếu URL -> rơi về Blessing -> ""."""
    return IMG.get(f"{form}_{kind}") or IMG.get(f"blessing_{kind}") or ""


def skill_image(name: str) -> str:
    """Ảnh thẻ skill theo TÊN (mỗi dạng tên khác nhau). Chưa điền / không phải skill của Rodion -> ''."""
    k = _KEY_OF.get(name)
    if not k:
        return ""
    form = "despair" if k in ("1-2", "2-2", "3-2", "D2") else "blessing"
    slot = "defense" if k.startswith("D") else f"skill{k[0]}"
    return IMG.get(f"{form}_{slot}") or ""


# ---- helper hiệu ứng, cùng schema core/skill_effects.py ----
def _sink(c, n, **extra):
    return {"when": "on_hit", "if": {"coin": c}, "do": "inflict_status", "status": "sink", "amount": n, **extra}


def _sink_count(c, n, **extra):   # [On Hit] +n Sinking COUNT (không đổi Potency)
    return {"when": "on_hit", "if": {"coin": c}, "do": "inflict_status", "status": "sink_count", "amount": n, **extra}


def _sink_prot(c, cap):    # Inflict Sinking = Protecting Sword (max cap) — dựng lúc chạy từ `s`
    return {"when": "on_hit", "if": {"coin": c}, "do": "inflict_status", "status": "sink", "amount": 0, "dyn": ("prot", 1, cap)}


def _tears(c, base, src=None, step=1, cap=0):
    """Gain `base` Deep Tears (+min(cap, src//step) nếu có `src`: 'prot' | 'pierce_cbt'). Do tự chế -> qua custom_hit_events()."""
    e = {"when": "on_hit", "if": {"coin": c}, "do": "gain_deep_tears", "amount": base}
    if src:
        e["extra"] = (src, step, cap)
    return e


SKILLS: dict[str, dict] = {
    # ---------------- Skill 1 ----------------
    NAMES["1-1"]: dict(slot=1, form="blessing", type=TYPE_ATK, base=4, coin=4, coins=[N, N], level="66 (65+1)",
                       coin_fx={1: [_sink(1, 1)], 2: [_sink(2, 1), _tears(2, 2, "prot", 2, 2)]}),
    NAMES["1-2"]: dict(slot=1, form="despair", type=TYPE_ATK, base=10, coin=-4, coins=[N, N], level="68 (65+3)", sp_loss=7,
                       coin_fx={1: [_sink(1, 2)], 2: [_sink(2, 1), _tears(2, 2, "pierce_cbt", 2, 2)]}),
    # ---------------- Skill 2 (3 xu) ----------------
    NAMES["2-1"]: dict(slot=2, form="blessing", type=TYPE_ATK, base=4, coin=4, coins=[N, N, N], level="67 (65+2)",
                       coin_fx={2: [_sink(2, 3)], 3: [_sink_count(3, 2), _tears(3, 3, "prot", 1, 5)]}),   # xu 3: +2 Sinking Count
    NAMES["2-2"]: dict(slot=2, form="despair", type=TYPE_ATK, base=16, coin=-4, coins=[N, N, N], level="69 (65+4)", sp_loss=10,
                       coin_fx={2: [_sink(2, 3)], 3: [_sink(3, 2), _sink_count(3, 2), _tears(3, 3, "pierce_cbt", 1, 5)]}),  # xu 3: 2 Sinking + 2 Sinking Count
    # ---------------- Skill 3 (3 xu) ----------------
    NAMES["3-1"]: dict(slot=3, form="blessing", type=TYPE_ATK, base=5, coin=4, coins=[N, N, N], level="68 (65+3)",
                       coin_fx={2: [_sink_count(2, 3)], 3: [_sink_prot(3, 5)]}),   # xu 2: +3 Sinking Count; xu 3: +20% nếu Tear-sharpened
    NAMES["3-2"]: dict(slot=3, form="despair", type=TYPE_ATK, base=20, coin=-5, coins=[N, N, N], level="70 (65+5)", sp_loss=15,
                       coin_fx={2: [_sink_count(2, 4)], 3: [_sink(3, 5, once_per_skill=True)]}),   # xu 2: +4 Sinking Count; xu 3: 5 Sinking (1 lần/skill), Reuse nếu tiêu Tear-sharpened
}
DEFENSES: dict[str, dict] = {
    NAMES["D1"]: dict(kind="guard", name=NAMES["D1"], base=3, coin=10, coins=[U], type=TYPE_DEF, level="66 (65+1)", form="blessing"),
    NAMES["D2"]: dict(kind="counter", counter=True, name=NAMES["D2"], base=12, coin=-4, coins=[U, U], type=TYPE_DEF, level="67 (65+2)",
                      form="despair", coin_fx={1: [_sink(1, 1)], 2: [_sink(2, 2)]}),
}
ALL = {**SKILLS, **DEFENSES}
BASE_SLOT_NAMES = {f: {sl: NAMES[f"{sl}-{FORM_COL[f]}"] for sl in (1, 2, 3)} for f in ("blessing", "despair")}


# =====================================================================================
# TRUY VẤN DỮ LIỆU (cùng chữ ký data/qoh_don_kit.py)
# =====================================================================================
def skill(name: str) -> dict:
    return ALL[name]


def all_names() -> list[str]:
    return list(ALL)


def is_base_attack(name: str) -> bool:
    return name in SKILLS


def form_of_sp(sp: int) -> str:
    return "blessing" if sp >= 0 else "despair"


def form_skills(form: str = "blessing") -> dict[int, str]:
    return dict(BASE_SLOT_NAMES["despair" if form == "despair" else "blessing"])


def dashboard(form: str = "blessing") -> list[tuple[int, str]]:
    names = form_skills(form)
    return [(sl, names[sl]) for sl in (1, 2, 3) for _ in range(AMT[sl])]


def defense_for(form: str = "blessing") -> dict:
    """Skill phòng thủ theo dạng, dạng data/defense_skills.py: Blessing = Guard, Despair = Counter."""
    d = DEFENSES[NAMES["D2" if form == "despair" else "D1"]]
    return {"kind": d["kind"], "name": d["name"], "base": d["base"], "coin": d["coin"], "coins": len(d["coins"])} | ({"counter": True} if d.get("counter") else {})


def n_coins(name: str) -> int:
    return len(ALL[name]["coins"])


def offense_level(name: str) -> int:
    return int(str(ALL[name]["level"]).split()[0])


def damage_types() -> dict[str, str]:
    return {n: TYPE_OVERRIDE.get(n, s["type"]) for n, s in ALL.items()}


def coin_types_table() -> dict[str, list[str]]:
    return {n: list(s["coins"]) for n, s in ALL.items()}


def atk_weights() -> dict[str, int]:
    return {n: ATK_WEIGHT for n in ALL}


def skill_power_entries() -> dict[str, tuple]:
    """Mục cho data/skill_power.py::SKILL_POWER: (Base, Coin, [loại xu]). Coin Power ÂM ở dạng despair."""
    return {n: (s["base"], s["coin"], list(s["coins"])) for n, s in ALL.items()}


def profile_override(name: str, *_a, **_k):
    if name not in ALL:
        return None
    s = ALL[name]
    return s["base"], s["coin"], list(s["coins"])


def atk_range_text() -> str:
    s = SKILLS[NAMES["1-1"]]
    return f"{s['base']}-{s['base'] + s['coin'] * len(s['coins'])}"


def identity_skills_text(form: str = "blessing") -> str:
    lines = []
    for n in list(form_skills(form).values()) + [NAMES["D2" if form == "despair" else "D1"]]:
        s, k = ALL[n], n_coins(n)
        ends = (s["base"], s["base"] + s["coin"] * k)
        lines.append(f"**{n}:** {k} Dice, {min(ends)}-{max(ends)} DMG, 0 CD")
    return "\n".join(lines)


# =====================================================================================
# TÀI NGUYÊN: dict `s`
# =====================================================================================
def fresh_resources() -> dict:
    return {"tears": 0, "prot": 0, "pierce": 0, "pierce_cbt": 0, "tear": 0, "tear_fired": 0, "consumed": 0,
            "def_uses": 0, "shield_used": 0, "tear_gain_used": 0, "bl_clash_used": 0, "bl_hit_used": 0,
            "first_coin_used": 0, "dp_clash_used": 0, "reuse_used": 0, "whisper_used": 0, "recovered": 0}


_PER_TURN = ("def_uses", "shield_used", "tear_gain_used", "bl_clash_used", "bl_hit_used", "first_coin_used", "dp_clash_used", "reuse_used", "recovered", "consumed")


def gain_tears(s: dict, n: int) -> int:
    before = s["tears"]
    s["tears"] = max(0, min(TEARS_MAX, before + int(n)))
    return s["tears"] - before


def consume_tears(s: dict, n: int) -> bool:
    n = int(n)
    if n <= 0 or s["tears"] < n:
        return False
    s["tears"] -= n
    return True


def sp_after_loss(sp: int, loss: int) -> int:
    """SP sau khi mất `loss` do Base Skill / Tear-sharpened / Support: không kéo xuống dưới -40 (đã thấp hơn thì giữ nguyên)."""
    if loss <= 0:
        return sp
    return sp if sp <= SP_FLOOR_SKILL_LOSS else max(SP_FLOOR_SKILL_LOSS, sp - loss)


def guard_sp_damage(s: dict, new_sp: int) -> int:
    """Whispers of the Betrayed Knight: bị đánh SP xuống -45 -> giữ -44 (1 lần/Encounter). CHỈ cho sát thương SP, không cho tiêu SP (E.G.O)."""
    if new_sp <= SP_WHISPER_TRIGGER and not s["whisper_used"]:
        s["whisper_used"] = 1
        return SP_WHISPER_HOLD
    return max(SP_MIN, new_sp)


# =====================================================================================
# VÒNG ĐỜI LƯỢT
# =====================================================================================
def turn_start(s: dict, sp: int) -> dict:
    """[Turn Start]: chốt dạng theo SP; cấp Protecting (blessing) / Piercing (despair) Sword; Tear-sharpened +Deep Tears.
    Trả {form, logs}. Gọi ĐÚNG MỘT LẦN đầu lượt (cơ chế chốt dạng ở đây, UI có thể xem trước bằng form_of_sp)."""
    for k in _PER_TURN:
        s[k] = 0
    form = form_of_sp(sp)
    logs = []
    s["prot"] = s["pierce"] = 0
    if form == "blessing":
        s["prot"] = min(SWORD_MAX, max(0, sp) // SWORD_SP_STEP)
        if s["prot"]:
            logs.append(f"[Blessing] +{s['prot']} Protecting Sword")
    else:
        s["pierce"] = min(SWORD_MAX, (-sp) // SWORD_SP_STEP)
        if s["pierce"]:
            logs.append(f"[Despair] +{s['pierce']} Piercing Sword")
    s["pierce_cbt"] = s["pierce"]          # "Piercing Sword this unit had at Combat Start"
    if s["tear"] > 0:
        g = gain_tears(s, TS_TEARS + (TS_TEARS_FULL if s["tear"] >= TS_MAX else 0))
        logs.append(f"[Tear-sharpened {s['tear']}] +{g} Deep Tears")
    return {"form": form, "logs": logs}


def combat_start(s: dict, form: str) -> dict:
    """[Combat Start] của passive Magical Girl of Justice / Knight of Despair + Level từ Sword + Power Up của Tear-sharpened.
    Trả các status CỘNG THÊM cho lượt này: protection, clash_power_up, damage_up, power_up, pierce_power_up, offense_level, defense_level."""
    g = {"protection": 0, "clash_power_up": 0, "damage_up": 0, "power_up": 0, "pierce_power_up": 0,
         "offense_level": min(SWORD_MAX, s["pierce"]), "defense_level": min(SWORD_MAX, s["prot"])}
    if form == "blessing":
        if s["prot"] >= 5:
            g["protection"], g["clash_power_up"] = 2, 1
        elif s["prot"] >= 3:
            g["protection"] = 1
        g["clash_power_up"] += s["tear"]                   # Tear-sharpened (Blessing): Clash Power Up bằng số stack
    else:
        if s["pierce"] >= 5:
            g["damage_up"], g["power_up"] = 2, 1
        elif s["pierce"] >= 3:
            g["damage_up"] = 1
        g["pierce_power_up"] += s["tear"]                  # Tear-sharpened (Despair): Pierce Power Up bằng số stack
    return g


def aggro_mod(s: dict) -> dict:
    """Aggro (bot chưa dùng): Protecting +3/stack (max 15) cho Skill Slot TRÁI NHẤT; Piercing -0.15/stack (max 0.75) cho MỌI slot."""
    return {"leftmost": min(15, 3 * s["prot"]), "all_slots": -min(0.75, 0.15 * s["pierce"])}


def turn_end(s: dict, sp: int, *, used_defense: bool = False, panic_or_corrosion: bool = False) -> dict:
    """[Turn End]. Thứ tự: (1) Defense: <3 Tear-sharpened -> mất 15 SP, +1 stack (1 lần/lượt); (2) Tear-sharpened mất (stack x 15) SP
    (tính stack TRƯỚC khi +1); (3) nếu Tear-sharpened đã nổ lượt này: SP<0 -> reset 0, rồi hồi 30 SP. Sword hết hạn.
    Trả {sp, logs}."""
    logs = []
    stack_before = s["tear"]
    loss = TS_SP_PER * stack_before
    if used_defense and stack_before < TS_MAX and not s["tear_gain_used"]:
        s["tear_gain_used"] = 1
        s["tear"] = stack_before + 1
        loss += TS_SP_PER
        logs.append(f"[Defense Turn End] Mất {TS_SP_PER} SP: +1 Tear-sharpened ({s['tear']}/{TS_MAX})")
    if loss:
        sp = sp_after_loss(sp, loss)
        logs.append(f"[Turn End] Tear-sharpened: mất {loss} SP -> SP {sp}")
    if s["tear_fired"]:
        if sp < 0:
            sp = 0
            s["recovered"] = 1 if panic_or_corrosion else 0
            logs.append("[Turn End] Tear-sharpened đã nổ: SP < 0 -> reset 0 SP" + (" (hồi phục Panic/Corrosion)" if panic_or_corrosion else ""))
        sp = min(SP_MAX, sp + TS_BURST_HEAL)
        logs.append(f"[Turn End] Tear-sharpened đã nổ: hồi {TS_BURST_HEAL} SP -> SP {sp}")
        s["tear_fired"] = 0
    s["prot"] = s["pierce"] = s["pierce_cbt"] = 0
    return {"sp": sp, "logs": logs}


# =====================================================================================
# PASSIVE
# =====================================================================================
def passive_damage(s: dict, form: str, sp: int) -> float:
    """+% sát thương của Base Attack Skill: Tear-sharpened (+10%/stack, max 30%) + Despair (+(-SP/2)%, max 20%)."""
    d = min(TS_DMG_CAP, TS_DMG_PER * s["tear"])
    if form == "despair" and sp < 0:
        d += min(DESPAIR_DMG_CAP, DESPAIR_DMG_PER_SP * (-sp)) / 100
    return d


def damage_taken_mult(form: str, sp: int) -> float:
    """Blessing: nhận -(SP/2)% sát thương từ đòn tấn công (max 20%). Despair -> 1.0."""
    if form != "blessing" or sp <= 0:
        return 1.0
    return 1.0 - min(PROT_TAKEN_CAP, PROT_TAKEN_PER_SP * sp) / 100


def _sink_bonus(sp: int) -> int:
    return min(SINK_PER_20SP_CAP, abs(sp) // 20)


def blessing_clash_end_sink(s: dict, sp: int) -> int:
    """Blessing: khi Clash kết thúc gây 2 Sinking (+1 mỗi 20 SP, max +2) lên đối thủ — 1 lần/lượt. 0 nếu đã dùng / không phải blessing."""
    if sp < 0 or s["bl_clash_used"]:
        return 0
    s["bl_clash_used"] = 1
    return 2 + _sink_bonus(sp)


def blessing_on_hit_sink(s: dict, sp: int) -> int:
    """Blessing: khi bị đánh gây 2 Sinking (+1 mỗi 20 SP, max +2) lên kẻ tấn công — 1 lần/lượt."""
    if sp < 0 or s["bl_hit_used"]:
        return 0
    s["bl_hit_used"] = 1
    return 2 + _sink_bonus(sp)


def despair_first_coin_sink(s: dict, sp: int) -> int:
    """Despair: [On Hit] bằng xu ĐẦU của Base Attack Skill gây +1 Sinking Count (+1 mỗi -20 SP, max +2) — 1 lần/lượt."""
    if sp >= 0 or s["first_coin_used"]:
        return 0
    s["first_coin_used"] = 1
    return 1 + _sink_bonus(sp)


def despair_clash_end_sink(s: dict, sp: int) -> int:
    """Despair: khi Clash kết thúc gây +1 Sinking Count (+1 mỗi -20 SP, max +2) lên đối thủ — 1 lần/lượt (tooltip Despair)."""
    if sp >= 0 or s["dp_clash_used"]:
        return 0
    s["dp_clash_used"] = 1
    return 1 + _sink_bonus(sp)


def support_bonus(sp: int) -> dict:
    """Support Passive (áp lên đồng đội Deploy sớm nhất, chỉ cho Minus Coin Skill): SP<=-15: +1 Final Power; SP<=-30: +15% dmg & +1 Final Power."""
    if sp <= -30:
        return {"final_power": 1, "dmg": 0.15}
    if sp <= -15:
        return {"final_power": 1, "dmg": 0.0}
    return {"final_power": 0, "dmg": 0.0}


# --- Break, Tear, and Pierce ---
def before_hit_piercing(s: dict, final_skill_final_coin: bool = False) -> int:
    """Trước khi Base Attack Skill trúng: tiêu 1 Piercing Sword -> 1 Sinking; nếu >= 2 trước xu cuối của Base Skill cuối lượt -> tiêu HẾT, gây bằng đó Sinking."""
    n = s["pierce"]
    if n <= 0:
        return 0
    take = n if (final_skill_final_coin and n >= 2) else 1
    s["pierce"] -= take
    return take


def final_coin_burst(s: dict) -> dict | None:
    """Trước xu CUỐI của Base Attack Skill: đủ 3 Tear-sharpened -> tiêu hết, gây 3 Sinking + 3 Sinking Count và +50% sát thương xu đó.
    Trả {"sink", "count", "dmg"} hoặc None. Đặt tear_fired để turn_end() reset SP / hồi 30 SP."""
    if s["tear"] < TS_MAX:
        return None
    s["tear"] = 0
    s["tear_fired"] = 1
    return {"sink": TS_BURST_SINK, "count": TS_BURST_COUNT, "dmg": TS_BURST_DMG}


def coin_dmg_bonus(name: str, coin_no: int, s: dict, consumed_tear_now: bool = False, had_tear: bool = False) -> float:
    """Arcana Pierce xu 3: +20% sát thương nếu đơn vị đang có Tear-sharpened (had_tear) hoặc vừa tiêu nó bằng chính xu này."""
    if _KEY_OF.get(name) == "3-1" and coin_no == 3 and (had_tear or consumed_tear_now):
        return 0.20
    return 0.0


def reuse_for(name: str, s: dict, consumed_tear_now: bool) -> tuple[int, int] | None:
    """Arcana: Tear and Pierce xu 3: tiêu Tear-sharpened bằng xu này -> Reuse xu 1 lần (1 lần/lượt). Trả (xu, lần) cho clash_bridge.expand_reuse()."""
    if _KEY_OF.get(name) == "3-2" and consumed_tear_now and not s["reuse_used"]:
        s["reuse_used"] = 1
        return (3, 1)
    return None


# =====================================================================================
# [ON USE] CỦA TỪNG SKILL
# =====================================================================================
def _mods() -> dict:
    return {"base_power": 0, "coin_power": 0, "clash_power": 0, "final_power": 0, "dmg": 0.0, "sp_loss": 0,
            "shield_pct": 0.0, "logs": []}


def _sink_checks(m: dict, sink: int) -> None:
    if sink >= 6:
        m["coin_power"] += 1
        m["logs"].append(f"Mục tiêu có {sink} Sinking (6+): Coin Power +1")


def on_use(name: str, s: dict, sp: int = 0, target_sink: int = 0) -> dict:
    """Chạy [On Use]/[Combat Start] của skill lên tài nguyên `s` (CÓ tiêu / cộng Deep Tears) và trả mods:
    base_power / coin_power / clash_power / final_power (cộng vào SkillProfile), dmg (+% cả skill, dyn *= 1+dmg),
    sp_loss (trừ SP, xem sp_after_loss), shield_pct (% max HP của Shield, Defense 1)."""
    m = _mods()
    L = m["logs"]
    k = _KEY_OF.get(name)
    if k == "1-1":
        _sink_checks(m, target_sink)
        if s["prot"] >= 3:
            m["clash_power"] += 1
            L.append(f"{s['prot']} Protecting Sword (3+): Clash Power +1")
    elif k in ("1-2", "2-2", "3-2"):
        f = min(4 if k == "3-2" else 3, target_sink // 3)
        if f:
            m["final_power"] += f
            L.append(f"Mục tiêu {target_sink} Sinking: Final Power +{f}")
        m["sp_loss"] = SKILLS[name]["sp_loss"]
    if k == "2-1":
        _sink_checks(m, target_sink)
        c = min(2, s["prot"] // 2)
        if c:
            m["clash_power"] += c
            L.append(f"{s['prot']} Protecting Sword: Clash Power +{c}")
    if k in ("2-1", "2-2"):
        d = 0.15 if k == "2-1" else 0.20
        if s["tears"] >= 15 and consume_tears(s, 5):
            m["dmg"] += d
            L.append(f"[On Use] 15+ Deep Tears: tiêu 5 -> +{d:.0%} sát thương")
    elif k in ("3-1", "3-2"):
        if k == "3-1":
            _sink_checks(m, target_sink)
            c = min(5, s["prot"])
            if c:
                m["clash_power"] += c
                L.append(f"{s['prot']} Protecting Sword: Clash Power +{c}")
        if s["tears"] >= 10:
            n = min(20, s["tears"])
            consume_tears(s, n)
            s["consumed"] = n
            per = 0.015 if k == "3-1" else 0.03
            m["dmg"] += per * n
            m["base_power"] += n // 5
            L.append(f"[On Use] Tiêu {n} Deep Tears: +{per * n:.1%} sát thương, Base Power +{n // 5}")
    elif k == "D1":
        c = min(2, s["prot"] // 2)
        if c:
            m["coin_power"] += c
            L.append(f"[Combat Start] {s['prot']} Protecting Sword: Coin Power +{c}")
        if not s["shield_used"] and sp > 0:
            s["shield_used"] = 1
            m["shield_pct"] = sp / SHIELD_SP_DIV / 100
            L.append(f"[Combat Start] Shield {sp / SHIELD_SP_DIV:.1f}% max HP")
    elif k == "D2":
        f = min(2, s["pierce_cbt"] // 2)
        if f:
            m["final_power"] += f
            L.append(f"[Combat Start] {s['pierce_cbt']} Piercing Sword: Final Power +{f}")
    if k in ("D1", "D2") and s["def_uses"] < DEFENSE_TEARS_USES:
        s["def_uses"] += 1
        g = gain_tears(s, DEEP_TEARS_PER_USE)
        L.append(f"[On Use] +{g} Deep Tears")
    return m


def sink_mods(name: str, target_sink: int) -> dict:
    """Phần [On Use] phụ thuộc Sinking của MỤC TIÊU (biết sau khi chọn mục tiêu): Coin Power +1 nếu 6+ (skill Blessing),
    Final Power +1 mỗi 3 (max 3; Skill 3-2 max 4) ở skill Despair. Dùng khi mục tiêu đã rõ (dungeon_battle._sword_adjust_profile)."""
    k = _KEY_OF.get(name)
    out = {"coin_power": 0, "final_power": 0}
    if k in ("1-1", "2-1", "3-1") and target_sink >= 6:
        out["coin_power"] = 1
    elif k in ("1-2", "2-2", "3-2"):
        out["final_power"] = min(4 if k == "3-2" else 3, max(0, target_sink) // 3)
    return out


def attack_end(name: str, s: dict, target_defeated: bool) -> list[str]:
    """[Attack End] Skill 3: mục tiêu bị hạ -> hoàn một nửa Deep Tears đã tiêu bởi skill này."""
    if _KEY_OF.get(name) in ("3-1", "3-2") and target_defeated and s["consumed"]:
        g = gain_tears(s, s["consumed"] // 2)
        s["consumed"] = 0
        return [f"[Attack End] Hạ mục tiêu: hoàn {g} Deep Tears"]
    return []


# =====================================================================================
# HIỆU ỨNG [ON HIT] CHO ENGINE
# =====================================================================================
def skill_effects_for_engine(name: str, s: dict | None = None) -> list[dict]:
    """Hiệu ứng inflict Sinking mà core/skill_effects.fire() chạy được. Dòng 'Sinking = Protecting Sword' dựng từ `s` (không có -> bỏ)."""
    out = []
    for c in sorted(ALL[name].get("coin_fx", {})):
        for e in ALL[name]["coin_fx"][c]:
            if e["do"] != "inflict_status":
                continue
            e = dict(e)
            dyn = e.pop("dyn", None)
            if dyn:
                if s is None:
                    continue
                src, step, cap = dyn
                e["amount"] = min(cap, s[src] // step)
                if e["amount"] <= 0:
                    continue
            out.append(e)
    return out


def custom_hit_events(name: str, s: dict | None = None) -> dict[int, list[dict]]:
    """{xu 1-based: [gain_deep_tears đã dựng số]} — `amount` = tổng Deep Tears nhận khi xu đó trúng (gồm phần cộng theo Sword)."""
    out: dict[int, list[dict]] = {}
    for c, fx in ALL[name].get("coin_fx", {}).items():
        for e in fx:
            if e["do"] != "gain_deep_tears":
                continue
            amt = e["amount"]
            if e.get("extra") and s is not None:
                src, step, cap = e["extra"]
                amt += min(cap, s[src] // step)
            out.setdefault(c, []).append({**{k: v for k, v in e.items() if k != "extra"}, "amount": amt})
    return out


def apply_hit_event(e: dict, s: dict) -> str:
    if e["do"] == "gain_deep_tears":
        g = gain_tears(s, e["amount"])
        return f"[On Hit] +{g} Deep Tears ({s['tears']}/{TEARS_MAX})"
    return ""


def skill_card_lines(name: str) -> list[str]:
    from data.atk_weight import weight_squares  # import trễ như qoh_don_kit
    s = ALL[name]
    face = "".join("🔴" if t == U else "🟡" for t in s["coins"])
    sign = f"+{s['coin']}" if s["coin"] >= 0 else str(s["coin"])
    form = {"blessing": "Dạng Blessing (SP≥0)", "despair": "Dạng Despair (SP<0)"}[s["form"]]
    typ = TYPE_OVERRIDE.get(name, s["type"])
    lines = [f"**{name}**", f"{BASE_VI[typ]} · {s['base']} {sign} · {face} · Lv {offense_level(name)} · Atk Weight {weight_squares(ATK_WEIGHT) or 1} · {form}"]
    lines.append("[Clashable Counter]" if s.get("counter") else "[Clashable Guard]" if s.get("kind") == "guard" else "")
    if s.get("sp_loss"):
        lines.append(f"[On Use] Lose {s['sp_loss']} SP (không xuống dưới -40)")
    for c in sorted(s.get("coin_fx", {})):
        for e in s["coin_fx"][c]:
            if e["do"] == "gain_deep_tears":
                x = e.get("extra")
                tail = f" (+{'1 mỗi ' + str(x[1]) if x[1] > 1 else 'bằng'} {'Protecting' if x[0] == 'prot' else 'Piercing'} Sword, tối đa {x[2]})" if x else ""
                lines.append(f"Xu {c} [On Hit] Gain {e['amount']} Deep Tears{tail}")
            elif e.get("dyn"):
                lines.append(f"Xu {c} [On Hit] Inflict Sinking bằng Protecting Sword (tối đa {e['dyn'][2]})")
            elif e.get("status") == "sink_count":
                lines.append(f"Xu {c} [On Hit] Inflict {e['amount']} Sinking Count")
            else:
                lines.append(f"Xu {c} [On Hit] Inflict {e['amount']} Sinking")
    return [l for l in lines if l]


if __name__ == "__main__":
    S = lambda **k: {**fresh_resources(), **k}
    assert len(SKILLS) == 6 and len(DEFENSES) == 2 and all(offense_level(n) >= 65 for n in ALL)
    assert [n_coins(NAMES[k]) for k in ("1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "D1", "D2")] == [2, 2, 3, 3, 3, 3, 1, 2]
    spe = skill_power_entries()
    assert spe[NAMES["1-2"]] == (10, -4, [N, N]) and spe[NAMES["3-2"]] == (20, -5, [N, N, N]) and spe[NAMES["D1"]] == (3, 10, [U])
    assert defense_for("blessing")["kind"] == "guard" and defense_for("despair")["counter"] is True and defense_for("despair")["coins"] == 2
    assert [sl for sl, _ in dashboard("despair")] == [1, 1, 1, 2, 2, 3] and form_skills("despair")[3] == NAMES["3-2"]
    assert form_of_sp(0) == "blessing" and form_of_sp(-1) == "despair"
    # turn_start: Blessing SP 20 -> 2 Protecting; Despair SP -33 -> 4 Piercing (cbt lưu lại); Tear-sharpened 3 -> +10 Deep Tears
    s = S(tear=3)
    r = turn_start(s, 20); assert r["form"] == "blessing" and s["prot"] == 2 and s["pierce"] == 0 and s["tears"] == 10
    r = turn_start(s, -33); assert r["form"] == "despair" and s["pierce"] == 4 and s["pierce_cbt"] == 4 and s["prot"] == 0
    s2 = S(); turn_start(s2, 45); assert s2["prot"] == 5
    turn_start(s2, -45); assert s2["pierce"] == 5 and s2["prot"] == 0
    # combat start
    assert combat_start(S(prot=5, tear=2), "blessing") == {"protection": 2, "clash_power_up": 3, "damage_up": 0, "power_up": 0, "pierce_power_up": 0, "offense_level": 0, "defense_level": 5}
    g = combat_start(S(pierce=3, tear=1), "despair"); assert g["damage_up"] == 1 and g["pierce_power_up"] == 1 and g["offense_level"] == 3
    # on_use
    m = on_use(NAMES["1-1"], S(prot=3), target_sink=6); assert m["coin_power"] == 1 and m["clash_power"] == 1
    m = on_use(NAMES["1-2"], S(), sp=-10, target_sink=10); assert m["final_power"] == 3 and m["sp_loss"] == 7
    s = S(prot=5, tears=15); m = on_use(NAMES["2-1"], s, target_sink=0); assert m["clash_power"] == 2 and abs(m["dmg"] - 0.15) < 1e-9 and s["tears"] == 10
    s = S(tears=14); assert on_use(NAMES["2-2"], s, target_sink=20)["dmg"] == 0 and on_use(NAMES["2-2"], s, target_sink=20)["final_power"] == 3
    s = S(prot=4, tears=20); m = on_use(NAMES["3-1"], s, target_sink=6)
    assert m["clash_power"] == 4 and m["coin_power"] == 1 and m["base_power"] == 4 and abs(m["dmg"] - 0.30) < 1e-9 and s["tears"] == 0 and s["consumed"] == 20
    assert attack_end(NAMES["3-1"], s, True) and s["tears"] == 10 and not attack_end(NAMES["3-1"], s, True)
    s = S(tears=12); m = on_use(NAMES["3-2"], s, target_sink=15)
    assert m["final_power"] == 4 and m["base_power"] == 2 and abs(m["dmg"] - 0.36) < 1e-9 and m["sp_loss"] == 15 and s["tears"] == 0
    s = S(prot=4)
    m = on_use(NAMES["D1"], s, sp=30); assert m["coin_power"] == 2 and abs(m["shield_pct"] - 0.10) < 1e-9 and s["tears"] == 5
    on_use(NAMES["D1"], s, sp=30); on_use(NAMES["D1"], s, sp=30); assert s["tears"] == 10   # 2 lần/lượt
    assert on_use(NAMES["D2"], S(pierce_cbt=5))["final_power"] == 2
    assert sink_mods(NAMES["1-1"], 6) == {"coin_power": 1, "final_power": 0} and sink_mods(NAMES["3-2"], 20)["final_power"] == 4 and sink_mods(NAMES["2-2"], 20)["final_power"] == 3
    # [On Hit]
    s = S(prot=4, pierce_cbt=5)
    assert custom_hit_events(NAMES["1-1"], s)[2][0]["amount"] == 4 and custom_hit_events(NAMES["2-1"], s)[3][0]["amount"] == 7
    assert custom_hit_events(NAMES["2-2"], s)[3][0]["amount"] == 8 and custom_hit_events(NAMES["1-2"], s)[2][0]["amount"] == 4
    assert [e["amount"] for e in skill_effects_for_engine(NAMES["3-1"], s)] == [3, 4] and [e["amount"] for e in skill_effects_for_engine(NAMES["3-1"])] == [3]
    # passive
    assert abs(passive_damage(S(tear=3), "blessing", 10) - 0.30) < 1e-9 and abs(passive_damage(S(tear=1), "despair", -30) - 0.25) < 1e-9
    assert abs(damage_taken_mult("blessing", 30) - 0.85) < 1e-9 and damage_taken_mult("blessing", 90) == 0.8 and damage_taken_mult("despair", -30) == 1.0
    s = S(); assert blessing_clash_end_sink(s, 45) == 4 and blessing_clash_end_sink(s, 45) == 0 and blessing_on_hit_sink(s, 10) == 2
    s = S(); assert despair_clash_end_sink(s, -45) == 3 and despair_clash_end_sink(s, -45) == 0 and despair_clash_end_sink(S(), 5) == 0
    s = S(); assert despair_first_coin_sink(s, -45) == 3 and despair_first_coin_sink(s, -45) == 0 and despair_first_coin_sink(S(), 5) == 0
    assert support_bonus(-30) == {"final_power": 1, "dmg": 0.15} and support_bonus(-15)["dmg"] == 0 and support_bonus(-14)["final_power"] == 0
    s = S(pierce=3); assert before_hit_piercing(s) == 1 and before_hit_piercing(s, True) == 2 and before_hit_piercing(s) == 0
    s = S(pierce=1); assert before_hit_piercing(s, True) == 1
    s = S(tear=3); b = final_coin_burst(s); assert b == {"sink": 6, "dmg": 0.5} and s["tear"] == 0 and s["tear_fired"] == 1 and final_coin_burst(s) is None
    assert coin_dmg_bonus(NAMES["3-1"], 3, S(), had_tear=True) == 0.2 and coin_dmg_bonus(NAMES["3-1"], 2, S(), True) == 0
    s = S(); assert reuse_for(NAMES["3-2"], s, True) == (3, 1) and reuse_for(NAMES["3-2"], s, True) is None and reuse_for(NAMES["3-2"], S(), False) is None
    # SP
    assert sp_after_loss(-37, 5) == -40 and sp_after_loss(-42, 5) == -42 and sp_after_loss(10, 5) == 5
    s = S(); assert guard_sp_damage(s, -50) == -44 and guard_sp_damage(s, -50) == -45
    # turn_end: dùng Defense với 1 Tear-sharpened -> mất 15 (stack cũ) + 15 (gain), SP 30 -> 0 ; stack 2
    s = S(tear=1, prot=3); r = turn_end(s, 30, used_defense=True)
    assert r["sp"] == 0 and s["tear"] == 2 and s["prot"] == 0
    # nổ Tear-sharpened: SP -20 -> reset 0 -> hồi 30
    s = S(tear_fired=1); r = turn_end(s, -20); assert r["sp"] == 30 and s["tear_fired"] == 0
    s = S(tear_fired=1); assert turn_end(s, 40)["sp"] == 45
    assert aggro_mod(S(prot=5, pierce=0)) == {"leftmost": 15, "all_slots": 0} and aggro_mod(S(pierce=5))["all_slots"] == -0.75
    assert all(skill_card_lines(n) for n in ALL) and len(identity_skills_text("blessing").splitlines()) == 4
    assert identity_skills_text("despair").splitlines()[0].endswith("2 Dice, 2-10 DMG, 0 CD")   # Base 10, Coin -4 x2 -> min-max
    assert skill_image(NAMES["1-1"]) == "" and image("idle", "despair") == ""
    print(identity_skills_text("blessing")); print(identity_skills_text("despair"))
    print("sword_rodion_kit: đạt")
