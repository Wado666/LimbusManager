"""data/don_kit.py

NGUỒN DUY NHẤT cho kit "The Index Proxy - Effloresced E.G.O::Procuration Don Quixote" (Identity người chơi)
theo limbuscompany.wiki.gg/wiki/The_Index_Proxy_-_Effloresced_E.G.O::Procuration_Don_Quixote + ảnh thẻ skill.
Thuần dữ liệu, KHÔNG import discord/battle/data.* (cùng khuôn data/rien_kit.py) nên identities.py / skill_power.py /
damage_kit.py / coin_kit.py / defense_skills.py import được mà không vòng.

Đọc thẻ: "4 + 3" = Base Power 4, Coin Power +3. Mọi skill Atk Weight 1. Level "67 (65+2)" = 67.
Hai FORM (khớp tab Gallery "Regular" / "Effloresced E.G.O::Procuration" trên wiki):
  • base        = Skill 1-1 / 2-1 / 3-1 + Defense          (Amt x3 / x2 / x1)
  • effloresced = Skill 1-2 / 2-2 / 3-2 + Defense 2        (Amt trên wiki = x0 vì chỉ thay vào khi vào trạng thái; bot
                  coi Amt giống form thường: 3/2/1). Mọi skill effloresced có [Attack End] Lose N SP (2 lần/lượt).
Quy đổi giống rien_kit: "+N Poise Count" / "+N Sinking Count" cộng CHUNG vào 1 số (bot chỉ có 1 số mỗi status).

⚠️ CHƯA CÓ NGUỒN / TỰ SUY (sửa tại đây):
  • Loại sát thương: ảnh chỉ có icon. Bot đọc ▲ = Pierce, ⌒ = Slash (Skill x-1 + Defense 1 = Pierce; Skill x-2 + Defense 2 = Slash).
  • Tên skill 1-2 và 3-1 bị wiki cắt ("..."): đang dùng bản cắt trong NAMES — thay bằng tên đầy đủ ở ĐÂY, mọi nơi khác tự theo.
  • Defense 2: ảnh chỉ thấy 2 dòng [On Hit] Inflict 1 Sinking, bot gán cho xu 2 và 3.
  • UNLOCK_EXTRA_HEAL ("Heal additional SP based on Unlock stage") wiki không ghi số -> tạm = bậc Unlock.
"""
from __future__ import annotations

DON_KEY = "the index proxy - don quixote"
LEVEL = 65
ATK_WEIGHT = 1
N, U = "normal", "unbreakable"
BASE_VI = {"blunt": "Blunt", "pierce": "Pierce", "slash": "Slash"}

# Tên hiển thị = KHOÁ skill (khớp skill.name trong skill_power / damage_kit / identities).
NAMES = {
    "1-1": "Skull Crushing",
    "1-2": "Let These Hands be the Proxy with Which...",
    "2-1": "B-be Thee Silent",
    "2-2": "Procuration: Engrave",
    "3-1": "T-the Prescript Must be Fulfilled Anan...",
    "3-2": "Procuration: Annihilate",
    "D1": "Prescript-granted, Prescript-woven Fabric",
    "D2": "Compulsory Unlock",
}
AMT = {1: 3, 2: 2, 3: 1}                     # số bản mỗi slot trên Dashboard (wiki: Skill 1 x3, Skill 2 x2, Skill 3 x1)
UNLOCK_EXTRA_HEAL = {0: 0, 1: 0, 2: 0, 3: 1}  # wiki KHÔNG ghi số; suy từ review Prydwen: tối đa 27 SP/lượt = 15 (Combat End III) + 4 (Prescript) + 2 hit x (3+1)
BASE_HEAL = 3                                 # [On Hit] Base Skill vào Prescript's Target: hồi 3 SP (1 lần/skill, 2 lần/lượt)
BASE_HEAL_PER_TURN = 2
UNLOCK_DEF_LEVEL = {0: 0, 1: 1, 2: 2, 3: 3}        # Unlock I/II/III: Defense Level +1/+2/+3
UNLOCK_COMBAT_END_SP = {0: 0, 1: 5, 2: 10, 3: 15}   # Combat End hồi SP
GRACE_OFFENSE_STEP = 3                              # Grace: Offense Level +1 mỗi 3 Stack
GRACE_CAP_BY_DEVICE = {1: 3, 2: 6, 3: 9, 4: 9}      # Device I/II/III giới hạn Grace tối đa 3/6/9
FAITH_SP_FLOOR = -15                                # Faith Beyond Question: Base Skill không kéo SP dưới -15
# --- Faith Beyond Question / Shin (心) - Procuration: số THẬT của Don Index (wiki.gg, khớp ảnh tooltip) ---
# Faith: Speed +1 · Offense/Defense Level +2 · +1 Poise Potency từ Base Skill · SP không tụt dưới -15 do Base Skill
# Shin : Speed +2 · Offense/Defense Level +1 · +1 Poise Potency VÀ Count từ Base Skill · Base Skill +(%HP đã mất / 2)% (max 40%)
SPEED_FAITH, SPEED_SHIN = 1, 2
OFFENSE_FAITH, OFFENSE_SHIN = 2, 1
DEFENSE_FAITH, DEFENSE_SHIN = 2, 1
POISE_POT_FAITH, POISE_POT_SHIN, POISE_CNT_SHIN = 1, 1, 1
SHIN_DMG_CAP = 0.40
# =====================================================================================
# 🖼️ KHUNG ẢNH DON — BẠN TỰ ĐIỀN URL VÀO ĐÂY (để "" = không có ảnh, bot tự rơi về ảnh form thường)
#   Quy tắc: Shin CHỈ ghi đè ảnh IDLE (cả idle thường lẫn idle Effloresced). Attack/Focus/Evade/Block/Hurt theo form.
#   Ảnh Shin hiện khi có Shin (心) - Procuration (Unlock III ở Turn Start) và ở /id khi đang có Shin.
#   transition = cutscene mở còng / tháo hai tay lúc VÀO Effloresced E.G.O::Procuration.
# =====================================================================================
IMG = {
    # --- form thường (Regular) ---
    "base_idle": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Idle_Animation.gif", "base_attack": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Moving_Sprite.png", "base_focus": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Moving_Sprite.png", "base_evade": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Evade_Sprite.png", "base_block": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Guard_Sprite.png",
    "base_hurt": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Hurt_Sprite.png",   # ảnh nhận sát thương (ô nhỏ trong embed Clash) — form thường
    # --- form Effloresced E.G.O::Procuration ---
    "eff_idle": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Procuration_Idle_Animation.gif", "eff_attack": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Procuration_Moving_Sprite.png", "eff_focus": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Procuration_Moving_Sprite.png", "eff_evade": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Procuration_Evade_Sprite.png", "eff_block": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Procuration_Guard_Sprite.png",
    "eff_hurt": "https://limbuscompany.wiki.gg/images/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Procuration_Hurt_Sprite.png",   # ảnh nhận sát thương — form Effloresced
    # --- sự kiện / trạng thái ---
    "transition": "https://cdn.discordapp.com/attachments/1517544848918450191/1574026737904525372/Video_Project_123.gif?ex=6b042622&is=6b02d4a2&hm=7e22a6c107255426a2d928be60356377e882fc3bec1c5e096db0a99f2547d1f9&",   # cutscene mở còng -> Effloresced
    "shin": "https://cdn.discordapp.com/attachments/1517544848918450191/1574022874120069140/Video_Project_122.gif?ex=6b042289&is=6b02d109&hm=e146f9b4f2eff2a4e7dd9a20d0cc6ff480188dc610442ce1351b80e574b45cf9&",         # ảnh Shin (心) - Procuration (ghi đè idle)
    "prescript": "https://cdn.discordapp.com/attachments/1517544848918450191/1574028490288799794/Video_Project_125.gif?ex=6b0427c4&is=6b02d644&hm=2c5e228abe567e25f33e0667631083cebf50c72bfbe349f594a7024e3f7bc54a&",        # embed Prescript mới ở Turn Start — để "" = dùng tạm gif của Rien (rien_kit.RIEN_PRESCRIPT_URL)
    "prescript_clear": "https://cdn.discordapp.com/attachments/1517544848918450191/1574026761879031970/Video_Project_124.gif?ex=6b042628&is=6b02d4a8&hm=ffba64198e0e5218ca1cc18a425ac2981630fa3a23b666f823d7334ab182bd3c&",  # embed 📜 Undertake Prescript — Clear (hoàn thành Prescript) — để "" = dùng tạm gif của Rien (RIEN_PRESCRIPT_CLEAR_URL)
}


def image(kind: str, form: str = "base", shin: bool = False) -> str:
    """URL ảnh theo loại (idle/attack/focus/evade/block/hurt). Shin chỉ ghi đè idle; thiếu URL thì rơi về form thường rồi "" ."""
    if kind == "idle" and shin and IMG["shin"]:
        return IMG["shin"]
    pre = "eff_" if form == "effloresced" else "base_"
    return IMG.get(pre + kind) or IMG.get("base_" + kind) or ""


# =====================================================================================
# 🎞️ ẢNH / CLIP THẺ SKILL CỦA DON — BẠN TỰ ĐIỀN URL (để "" = rơi về ảnh theo form như cũ)
#   Chia theo FORM (khớp Gallery > Skill Animations trên wiki: tab Regular / Effloresced E.G.O::Procuration).
#   Mỗi form có Skill 1 / 2 / 3 + Defense. Khoá = TÊN SKILL (NAMES ở trên).
#   Hiện ở embed kết quả khi Don tung skill (Clash lẫn đòn một chiều). Defense: hiện khi Don đỡ (Guard) hoặc đánh trả (Counter).
#   Discord embed KHÔNG phát được .webm/.mp4: dùng URL ảnh / GIF / WebP.
# =====================================================================================
SKILL_IMG = {
    # --- form thường (Regular) ---
    "base": {
        NAMES["1-1"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574037683704045588/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_1-1.gif?ex=6b3254d4&is=6b310354&hm=7cb3532cb18f6c39addd2de5d685447a740821dc9a6451f8bf3d267cf7b87d83&",   # Skill 1
        NAMES["2-1"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574037716813873215/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_2-1.gif?ex=6b3254db&is=6b31035b&hm=725c5b74366a8d2465b2a0fd44d73fc892e3c760e3b7118ad28fb56ea8c47325&",   # Skill 2
        NAMES["3-1"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574037805749768312/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_3-1.gif?ex=6b3254f1&is=6b310371&hm=af15dc66049b3a7e0a53512577572c2784e0e29db4a1e04fc3657764fd899064&",   # Skill 3
        NAMES["D1"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574037843163086879/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Defense_1.gif?ex=6b3254fa&is=6b31037a&hm=27b249c8fc60113040353be4b3643da93d27a2fd76d18f328a17fbf6db49f6e8&",    # Defense (Guard)
    },
    # --- form Effloresced E.G.O::Procuration ---
    "effloresced": {
        NAMES["1-2"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574040332063215686/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_1-2.gif?ex=6b32574b&is=6b3105cb&hm=4f99d510963836bb816aa67ed8fc46614480efd982e488379a1bdc97c55b0939&",   # Skill 1
        NAMES["2-2"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574040359556751410/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_2-2.gif?ex=6b325751&is=6b3105d1&hm=2b4d231988bdbab471f0ea29fee1b89d8e6242aea775862aee3f07a2802393a6&",   # Skill 2
        NAMES["3-2"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574040390271508712/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Skill_3-2.gif?ex=6b325759&is=6b3105d9&hm=70b3349935a7a561a45472985af0aebf43cbdeeab33796b00243d063ce1b5fe8&",   # Skill 3
        NAMES["D2"]: "https://cdn.discordapp.com/attachments/1517544848918450191/1574041045048631296/The_Index_Proxy_-_Effloresced_E.G.O_Procuration_Don_Quixote_Defense_2.gif?ex=6b3257f5&is=6b310675&hm=a8564aecdddf13ab9bce6ea7bb7628f4bbea8a1135cd19d71aaf4d802076b151&",    # Defense (Compulsory Unlock — Counter)
    },
}


def skill_image(name: str | None, form: str | None = None) -> str:
    """URL ảnh/clip thẻ skill của Don theo tên skill (tên mỗi form khác nhau nên không cần truyền `form`; truyền thì chỉ tìm trong form đó).
    Chưa điền / không phải skill của Don -> \"\"."""
    if not name:
        return ""
    for f in ((form,) if form in SKILL_IMG else ("base", "effloresced")):
        u = SKILL_IMG[f].get(name)
        if u:
            return u
    return ""


SUPPORT_HEAL = 15                             # Support Passive (Combat Start)


# --- helper dựng hiệu ứng, cùng schema core/skill_effects.py ---
def _on_use(poise): return {"when": "on_use", "if": None, "do": "gain_poise", "amount": poise}
def _poise(c, n): return {"when": "on_hit", "if": {"coin": c}, "do": "gain_poise", "amount": n}
def _sink(c, n): return {"when": "on_hit", "if": {"coin": c}, "do": "inflict_status", "status": "sink", "amount": n}
def _c_poise(c, n): return {"when": "on_crit", "if": {"coin": c}, "do": "gain_poise", "amount": n}
def _c_sink(c, n): return {"when": "on_crit", "if": {"coin": c}, "do": "inflict_status", "status": "sink", "amount": n}


# Coin Power +1 mỗi 6 (Poise bản thân + Sinking mục tiêu), tối đa 2 — có ở mọi skill trừ Skill 3-1 (Final Power mỗi 4, tối đa 4).
_CP6 = (6, 2)

SKILLS: dict[str, dict] = {
    # ---------------- Skill 1 (Blunt / Slash) ----------------
    NAMES["1-1"]: dict(
        slot=1, form="base", type="blunt", base=3, coin=4, coins=[N, N], level="67 (65+2)",
        mark=dict(final_power=1, dmg=0.15), coin_power_per=_CP6, on_use=[_on_use(2)],
        coin_fx={1: [_sink(1, 2)], 2: [_poise(2, 1), _c_poise(2, 1)]}),
    NAMES["1-2"]: dict(
        slot=1, form="effloresced", type="slash", base=4, coin=4, coins=[N, N], level="68 (65+3)",
        mark=dict(dmg=0.15), coin_power_per=_CP6, on_use=[_on_use(2)], sp_loss=(3, 2),
        coin_fx={1: [_sink(1, 2)], 2: [_sink(2, 1), _c_poise(2, 1)]}),
    # ---------------- Skill 2 (3 xu) ----------------
    NAMES["2-1"]: dict(
        slot=2, form="base", type="blunt", base=4, coin=4, coins=[N, N, N], level="68 (65+3)",
        mark=dict(final_power=1), coin_power_per=_CP6, on_use=[_on_use(3)],
        coin_fx={1: [_sink(1, 1)], 2: [_sink(2, 2)], 3: [_poise(3, 1), _c_sink(3, 1)]}),
    NAMES["2-2"]: dict(
        slot=2, form="effloresced", type="slash", base=5, coin=4, coins=[N, N, N], level="69 (65+4)",
        mark=dict(dmg=0.10), coin_power_per=_CP6, on_use=[_on_use(3)], sp_loss=(6, 2),
        coin_fx={1: [_sink(1, 2)], 2: [_sink(2, 2)], 3: [_poise(3, 1), _c_sink(3, 1)]}),
    # ---------------- Skill 3 ----------------
    # 3-1: 2 xu. Mark: Coin Power +1 & +40% sát thương khi Crit. Final Power +1 mỗi 4 (Poise + Sinking), tối đa 4.
    # [Combat Start] Unlock >= 2: mọi xu thành Unbreakable, +20% sát thương mỗi Unlock (tối đa 60%).
    # Xu 2: +40% sát thương mỗi Unlock (tối đa 120%).
    NAMES["3-1"]: dict(
        slot=3, form="base", type="blunt", base=6, coin=6, coins=[N, N], level="69 (65+4)",
        mark=dict(coin_power=1, crit_dmg=0.40), final_power_per=(4, 4),
        unbreakable_at=2, unlock_dmg=dict(per=0.20, max=0.60, at=2),
        on_use=[_on_use(3)], on_use_poise_unlock=True,
        coin_dmg_per_unlock={2: (0.40, 1.20)},
        coin_fx={1: [_poise(1, 2)], 2: [_sink(2, 3), _c_sink(2, 2)]}),
    # 3-2: 4 xu Unbreakable. Xu 4: Power +1 & +40% sát thương mỗi Unlock (tối đa 3 / 120%).
    NAMES["3-2"]: dict(
        slot=3, form="effloresced", type="slash", base=5, coin=3, coins=[U, U, U, U], level="70 (65+5)",
        mark=dict(dmg=0.25), coin_power_per=_CP6, on_use=[_on_use(3)], on_use_poise_unlock=True, sp_loss=(15, 2),
        coin_power_per_unlock={4: (1, 3)}, coin_dmg_per_unlock={4: (0.40, 1.20)},
        coin_fx={1: [_sink(1, 1)], 2: [_sink(2, 1)], 3: [_sink(3, 1)], 4: [_sink(4, 1), _c_sink(4, 2)]}),
}

# Skill PHÒNG THỦ (cùng schema data/defense_skills.py: kind/name/base/coin/coins [+counter]).
DEFENSES: dict[str, dict] = {
    NAMES["D1"]: dict(
        kind="guard", name=NAMES["D1"], base=3, coin=3, coins=3, type="blunt", level="65 (65+0)", form="base",
        fp_per_unlock=(1, 3), dmg_per_unlock=(0.15, 0.45),        # Final Power +1 & +15% sát thương mỗi Unlock (max 3 / 45%)
        shield_pct=0.15, shield_cut_per_5_karmic=0.015, shield_off_karmic=50,   # [Combat Start] Shield 15% max HP
        on_use=[_on_use(2)], turn_end="gain_unlock_1",
        coin_fx={1: [_poise(1, 1)], 2: [_sink(2, 1)], 3: [_sink(3, 1)]}),
    NAMES["D2"]: dict(
        kind="counter", counter=True, name=NAMES["D2"], base=4, coin=3, coins=3, type="slash", level="67 (65+2)", form="effloresced",
        fp_per_unlock=(1, 3), on_use=[_on_use(3)], turn_end="unlock_up",
        coin_fx={2: [_sink(2, 1)], 3: [_sink(3, 1)]}),          # ⚠️ xu 2/3 theo suy đoán từ ảnh
}

ALL = {**SKILLS, **DEFENSES}
BASE_SLOT_NAMES = {f: {sl: NAMES[f"{sl}-{1 if f == 'base' else 2}"] for sl in (1, 2, 3)} for f in ("base", "effloresced")}


def skill(name: str) -> dict:
    return ALL[name]


def all_names() -> list[str]:
    return list(ALL)


def form_skills(form: str = "base") -> dict[int, str]:
    """{slot: tên skill} của form 'base' | 'effloresced'."""
    return dict(BASE_SLOT_NAMES["effloresced" if form == "effloresced" else "base"])


def defense_for(form: str = "base") -> dict:
    """Skill phòng thủ theo form, dạng data/defense_skills.py (gắn vào get_guard_skill)."""
    d = DEFENSES[NAMES["D2" if form == "effloresced" else "D1"]]
    return {k: d[k] for k in ("kind", "name", "base", "coin", "coins") if k in d} | ({"counter": True} if d.get("counter") else {})


def dashboard(form: str = "base") -> list[tuple[int, str]]:
    """Dashboard theo Amt: [(slot, tên)] x3 Skill 1, x2 Skill 2, x1 Skill 3."""
    names = form_skills(form)
    return [(sl, names[sl]) for sl in (1, 2, 3) for _ in range(AMT[sl])]


def is_base_attack(name: str) -> bool:
    return name in SKILLS


def effective_skill(name: str, unlock: int = 0) -> dict:
    """Bản COPY nông đã áp Unlock: Skill 3-1 từ Unlock II mọi xu thành Unbreakable."""
    s = ALL[name]
    at = s.get("unbreakable_at")
    if at is None or unlock < at:
        return s
    return {**s, "coins": [U] * len(s["coins"])}


def profile_override(name: str, unlock: int = 0) -> tuple[int, int, list[str]] | None:
    if name not in ALL:
        return None
    e = effective_skill(name, unlock)
    coins = e["coins"] if isinstance(e["coins"], list) else [N] * int(e["coins"])
    return e["base"], e["coin"], list(coins)


def offense_level(name: str) -> int:
    return int(str(ALL[name]["level"]).split()[0])


def n_coins(name: str) -> int:
    c = ALL[name]["coins"]
    return len(c) if isinstance(c, list) else int(c)


def skill_mods(name: str, unlock: int = 0, marked: bool = False, poise: int = 0, target_sink: int = 0) -> dict:
    """Mọi cộng/trừ THEO SKILL (chưa gồm passive Beeper / Grace — xem core/don_state.damage_bonus).
    Trả: final_power, coin_power (mọi xu), dmg (+% cả skill), crit_dmg (+% khi Crit), coin_power_on {xu: n}, coin_dmg {xu: +%}."""
    s = ALL[name]
    m = dict(final_power=0, coin_power=0, dmg=0.0, crit_dmg=0.0, coin_power_on={}, coin_dmg={})
    if marked and "mark" in s:
        mk = s["mark"]
        m["final_power"] += mk.get("final_power", 0)
        m["coin_power"] += mk.get("coin_power", 0)
        m["dmg"] += mk.get("dmg", 0.0)
        m["crit_dmg"] += mk.get("crit_dmg", 0.0)
    if "coin_power_per" in s:
        step, cap = s["coin_power_per"]
        m["coin_power"] += min(cap, max(0, poise + target_sink) // step)
    if "final_power_per" in s:
        step, cap = s["final_power_per"]
        m["final_power"] += min(cap, max(0, poise + target_sink) // step)
    ud = s.get("unlock_dmg")
    if ud and unlock >= ud["at"]:
        m["dmg"] += min(ud["max"], ud["per"] * unlock)
    for c, (per, cap) in s.get("coin_dmg_per_unlock", {}).items():
        m["coin_dmg"][c] = min(cap, per * unlock)
    for c, (per, cap) in s.get("coin_power_per_unlock", {}).items():
        m["coin_power_on"][c] = min(cap, per * unlock)
    if "fp_per_unlock" in s:
        per, cap = s["fp_per_unlock"]
        m["final_power"] += min(cap, per * unlock)
    if "dmg_per_unlock" in s:
        per, cap = s["dmg_per_unlock"]
        m["dmg"] += min(cap, per * unlock)
    return m


def on_use_poise(name: str, unlock: int = 0) -> int:
    s = ALL[name]
    return sum(e["amount"] for e in s.get("on_use", [])) + (unlock if s.get("on_use_poise_unlock") else 0)


def skill_effects_for_engine(name: str, unlock: int = 0) -> list[dict]:
    """Danh sách hiệu ứng cho core/skill_effects.fire(): [On Use] + [On Hit] + [On Crit] theo xu."""
    s = ALL[name]
    out = [dict(e) for e in s.get("on_use", [])]
    if s.get("on_use_poise_unlock") and unlock:
        out.append(_on_use(unlock))
    for c in sorted(s.get("coin_fx", {})):
        out.extend(dict(e) for e in s["coin_fx"][c])
    return out


def damage_types() -> dict[str, str]:
    return {n: s["type"] for n, s in ALL.items()}


def coin_types_table() -> dict[str, list[str]]:
    return {n: ([N] * n_coins(n) if not isinstance(s["coins"], list) else list(s["coins"])) for n, s in ALL.items()}


def atk_weights() -> dict[str, int]:
    return {n: ATK_WEIGHT for n in ALL}


def skill_power_entries() -> dict[str, tuple]:
    """Mục cho data/skill_power.py::SKILL_POWER: (Base, Coin, [loại xu]) — số ở Unlock 0 (3-1 đổi Unbreakable lúc chạy bằng profile_override)."""
    return {n: (s["base"], s["coin"], coin_types_table()[n]) for n, s in ALL.items()}


def identity_skills_text(form: str = "base") -> str:
    """Chuỗi `skills` cho Identity (định dạng giống rien_kit.identity_skills_text)."""
    lines = []
    for n in list(form_skills(form).values()) + [NAMES["D2" if form == "effloresced" else "D1"]]:
        s = ALL[n]
        k = n_coins(n)
        lines.append(f"**{n}:** {k} Dice, {s['base']}-{s['base'] + s['coin'] * k} DMG, 0 CD")
    return "\n".join(lines)


def skill_card_lines(name: str, unlock: int = 0) -> list[str]:
    from data.atk_weight import weight_squares  # import trễ như rien_kit
    s = effective_skill(name, unlock)
    coins = s["coins"] if isinstance(s["coins"], list) else [N] * int(s["coins"])
    face = "".join("🔴" if t == U else "🟡" for t in coins)
    form = "Effloresced" if s["form"] == "effloresced" else "Thường"
    lines = [f"**{name}**", f"{BASE_VI[s['type']]} · {s['base']} +{s['coin']} · {face} · Lv {offense_level(name)} · Atk Weight {weight_squares(ATK_WEIGHT) or 1} · {form}"]
    if s.get("counter"):
        lines.append("[Clashable Counter]")
    mk = s.get("mark")
    if mk:
        bits = [f"Final Power +{mk['final_power']}" if mk.get("final_power") else "", f"Coin Power +{mk['coin_power']}" if mk.get("coin_power") else "",
                f"+{mk['dmg']:.0%} sát thương" if mk.get("dmg") else "", f"+{mk['crit_dmg']:.0%} sát thương khi Crit" if mk.get("crit_dmg") else ""]
        lines.append("Nếu có Mark of the Prescript: " + ", ".join(b for b in bits if b))
    if s.get("coin_power_per"):
        lines.append(f"Coin Power +1 mỗi {s['coin_power_per'][0]} (Poise bản thân + Sinking mục tiêu), tối đa {s['coin_power_per'][1]}")
    if s.get("final_power_per"):
        lines.append(f"Final Power +1 mỗi {s['final_power_per'][0]} (Poise + Sinking), tối đa {s['final_power_per'][1]}")
    if s.get("unbreakable_at"):
        lines.append(f"[Combat Start] Unlock {s['unbreakable_at']}+: mọi xu thành Unbreakable, +20% sát thương mỗi Unlock (tối đa 60%)")
    if s.get("fp_per_unlock"):
        lines.append(f"Final Power +{s['fp_per_unlock'][0]} mỗi Unlock (tối đa {s['fp_per_unlock'][1]})")
    for e in s.get("on_use", []):
        lines.append(f"[On Use] Gain {e['amount']} Poise" + (" + Poise bằng Unlock hiện tại" if s.get("on_use_poise_unlock") else ""))
    if s.get("sp_loss"):
        lines.append(f"[Attack End] Lose {s['sp_loss'][0]} SP ({s['sp_loss'][1]} lần/lượt)")
    for c in sorted(s.get("coin_fx", {})):
        for e in s["coin_fx"][c]:
            tag = "On Crit" if e["when"] == "on_crit" else "On Hit"
            what = f"Inflict {e['amount']} Sinking" if e["do"] == "inflict_status" else f"Gain {e['amount']} Poise"
            lines.append(f"Xu {c} [{tag}] {what}")
    return lines


if __name__ == "__main__":
    assert len(SKILLS) == 6 and len(DEFENSES) == 2 and all(offense_level(n) >= 65 for n in ALL)
    assert [n_coins(NAMES[k]) for k in ("1-1", "1-2", "2-1", "2-2", "3-1", "3-2", "D1", "D2")] == [2, 2, 3, 3, 2, 4, 3, 3]
    assert skill_power_entries()[NAMES["3-2"]] == (5, 3, [U] * 4) and skill_power_entries()[NAMES["3-1"]] == (6, 6, [N, N])
    assert profile_override(NAMES["3-1"], 1)[2] == [N, N] and profile_override(NAMES["3-1"], 2)[2] == [U, U]
    S11, S31, S32 = NAMES["1-1"], NAMES["3-1"], NAMES["3-2"]
    m = skill_mods(S11, marked=True, poise=8, target_sink=6)           # (8+6)//6 = 2 (max 2)
    assert m["final_power"] == 1 and m["dmg"] == 0.15 and m["coin_power"] == 2
    assert skill_mods(S11, poise=40)["coin_power"] == 2 and skill_mods(S11)["coin_power"] == 0
    m = skill_mods(S31, unlock=3, marked=True, poise=10, target_sink=9)    # FP (19//4=4 max 4); dmg +60% (max); xu2 +120%
    assert m["final_power"] == 4 and abs(m["dmg"] - 0.60) < 1e-9 and m["coin_power"] == 1 and abs(m["coin_dmg"][2] - 1.2) < 1e-9 and m["crit_dmg"] == 0.40
    assert skill_mods(S31, unlock=1)["dmg"] == 0 and abs(skill_mods(S31, unlock=2)["dmg"] - 0.40) < 1e-9
    m = skill_mods(S32, unlock=2)
    assert m["coin_power_on"] == {4: 2} and abs(m["coin_dmg"][4] - 0.8) < 1e-9
    assert on_use_poise(S31, 2) == 5 and on_use_poise(S11) == 2 and on_use_poise(NAMES["2-1"]) == 3
    d1 = skill_mods(NAMES["D1"], unlock=3)
    assert d1["final_power"] == 3 and abs(d1["dmg"] - 0.45) < 1e-9
    assert defense_for("base")["kind"] == "guard" and defense_for("effloresced")["counter"] is True
    assert [sl for sl, _ in dashboard()] == [1, 1, 1, 2, 2, 3] and list(form_skills("effloresced").values())[2] == S32
    assert any(e["when"] == "on_crit" for e in skill_effects_for_engine(S11)) and len(identity_skills_text("base").splitlines()) == 4
    assert all(skill_card_lines(n, 2) for n in ALL)
    print("don_kit: đạt")