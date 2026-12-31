"""Vergilius, The Red Gaze - ID storyteller như Garion (chỉ Owner/Admin; không vào Dungeon làm quái/boss).
Số liệu theo limbuscompany.wiki.gg/wiki/Vergilius/Assist_Unit (bản 9-42 / 9-45). Thuần dữ liệu.

Bot chỉ có 1 số cho mỗi status nên "+N Burn/Bleed Count" được cộng chung vào số Burn/Bleed."""

KEY = "vergilius"
NAME = "Vergilius, The Red Gaze"

HP, ATK, DEF = "3500", "14-20", "89"
SPEED_TEXT = "Speed gốc 6-8"
SPEED = (6, 8)
SLOT_CAP = 3
RESISTS = "Slash: 1.0x\nPierce: 1.0x\nBlunt: 1.0x"

# 🖼️ Điền link ảnh/GIF sau (để "" = không có ảnh). eff_* = dạng Effloresced E.G.O, thiếu thì dùng ảnh thường.
IMG = {
    "idle": "", "attack": "", "evade": "", "block": "", "hurt": "",
    "eff_idle": "", "eff_attack": "", "eff_evade": "", "eff_block": "", "eff_hurt": "",
    "shin": "",         # cutscene khi nhận Shin (心) - The Red Gaze
    "transition": "",   # cutscene khi Manifest E.G.O
}

S1, S2, S3, S4, S5 = ("Heated Puncture", "Scorching Incision", "Following the Flow",
                      "I Shall Open the Path", "Silence")
E1, E2, E3, E4 = ("Internal Bleeding", "Blinding Bloodcleaver", "Drown in Blood",
                  "Funeral for a Dead Bloodfiend")


def _burn(n):
    return ("burn", n)


def _bleed(n):
    return ("bleed", n)


# base/coin/level/atk weight theo wiki; cd là số TỰ ĐẶT (wiki không có).
# cp_max: Coin Power +1 mỗi 6 (Burn + Bleed) trên mục tiêu. bleed_dmg: trần +% sát thương E.G.O.
# mang: (số Mang, SP tiêu ở Attack End). blind: {xu: trần stack Blinding Blood}.
SKILLS = {
    S1: dict(base=14, coin=2, coins=3, level=92, weight=1, cd=0, cp_max=2,
             fx={1: [_burn(1)], 2: [_burn(2)], 3: [_burn(2)]}),
    S2: dict(base=15, coin=2, coins=3, level=93, weight=1, cd=0, cp_max=2,
             fx={1: [_burn(2)], 2: [_burn(2)], 3: [_burn(2)]}),
    S3: dict(base=18, coin=2, coins=3, level=93, weight=2, cd=1, cp_max=2,
             fx={1: [_burn(3)], 2: [("fragile", 1)], 3: [_burn(3)]}),
    S4: dict(base=21, coin=3, coins=3, level=94, weight=3, cd=2, cp_max=3, mang=(1, 1),
             fx={1: [_burn(3)], 2: [_burn(3), ("frag_slash", 1)], 3: [_burn(3)]}),
    S5: dict(base=23, coin=3, coins=4, level=95, weight=4, cd=3, cp_max=4, mang=(2, 3),
             fx={i: [_burn(2)] for i in (1, 2, 3, 4)}),
    E1: dict(base=26, coin=2, coins=3, level=95, weight=3, cd=0, ego=True, bleed_dmg=0.20, self_bleed=8,
             fx={i: [_burn(1), _bleed(3)] for i in (1, 2, 3)}),
    E2: dict(base=27, coin=2, coins=3, level=96, weight=4, cd=1, ego=True, bleed_dmg=0.20, self_bleed=8,
             fx={1: [_burn(1), _bleed(3)], 2: [_bleed(4), ("fragile", 1)], 3: [_bleed(4)]}),
    E3: dict(base=35, coin=3, coins=5, level=98, weight=5, cd=2, ego=True, bleed_dmg=0.30, self_bleed=11, mang=(2, 5),
             fx={i: [_burn(1), _bleed(4)] for i in (1, 2, 3, 4, 5)}, blind={2: 3}),
    E4: dict(base=45, coin=1, coins=6, level=100, weight=7, cd=4, ego=True, bleed_dmg=0.50, self_bleed=15, mang=(3, 3),
             fx={1: [_bleed(3)], 2: [_bleed(3)], 3: [_bleed(5)], 4: [_bleed(5)], 5: [_bleed(5)], 6: [_bleed(5)]}, blind={3: 5}),
}
BASE_NAMES = (S1, S2, S3, S4, S5)
EGO_NAMES = (E1, E2, E3, E4)

# --- Điều kiện TỰ kích (thay cho điều kiện Valencina trên wiki; số tự đặt, sửa tại đây) ---
SHIN_SP = 25                 # Turn Start: SP >= 25 ...
SHIN_HP = 0.70               # ... hoặc HP <= 70%
EGO_HP = 0.40                # đang có Shin và HP <= 40% ...
EGO_AFTER_SHIN_TURNS = 3     # ... hoặc đã giữ Shin 3 lượt
SHIN_DMG = 0.50              # +50% sát thương Wrath (mọi skill của Vergilius là Wrath)
MANG_DMG = 0.30              # mỗi Mang: +1 Coin Power, +30% sát thương
EGO_HASTE = 3
CP_STEP = 6
BLEED_STEP = 0.01            # +1% sát thương mỗi Bleed (bản thân + mục tiêu)
BLIND_PER = 5                # 1 Blinding Blood mỗi 5 Bleed (bản thân + mục tiêu)
SELF_HP_COST = 0.03          # Bloody Tears
LIFESTEAL = 0.10             # Bloody Tears
BARRIER = 0.05               # Blood Barrier: Shield = 5% Max HP (wiki không ghi số)
GAZE_BIND, GAZE_HP = 3, 0.50
SUPERTHERMO_PCT, SUPERTHERMO_CAP = 0.005, 20   # trần 20 stack là số tự đặt


def skill_power_entries() -> dict:
    return {n: (v["base"], v["coin"]) for n, v in SKILLS.items()}


def atk_weight_entries() -> dict:
    return {n: v["weight"] for n, v in SKILLS.items()}


def skills_text(ego: bool = False) -> str:
    return "\n".join(
        f"**{n}:** {v['coins']} Dice, {v['base']}-{v['base'] + v['coin'] * v['coins']} DMG, {v['cd']} CD"
        for n, v in ((n, SKILLS[n]) for n in (EGO_NAMES if ego else BASE_NAMES)))


def effects_for_engine(name: str) -> list[dict]:
    """[On Hit] theo từng xu, cùng schema core/skill_effects.py."""
    return [{"when": "on_hit", "if": {"coin": c}, "do": "inflict_status", "status": s, "amount": n}
            for c, lst in SKILLS.get(name, {}).get("fx", {}).items() for s, n in lst]


def image(kind: str, ego: bool = False) -> str:
    return (IMG.get("eff_" + kind) if ego else "") or IMG.get(kind) or ""
