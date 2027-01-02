"""Color Fixer: Kali - The Red Mist. Khuôn như data/garion_kit.py: thuần dữ liệu, muốn chỉnh số/ảnh thì sửa tại đây.
Nguồn: libraryofruina.wiki.gg/wiki/The_Red_Mist_(reception).

Quy đổi: khoảng xúc xắc trên wiki x ~2.5 (cho ngang tầm Garion), số xúc xắc -> số xu.
⚠️ TỰ ĐẶT (wiki không có, hoặc bot không có cơ chế tương ứng): ATK/DEF, mọi CD, Atk Weight,
Base/Coin cụ thể, ngưỡng 100 sát thương, Stagger 40/100, đổi "rút bài/Light" thành giảm CD."""

KEY = "color fixer - kali"
NAME = "Color Fixer: Kali - The Red Mist"

HP, ATK, DEF = "700", "90-150", "120-160"          # HP theo wiki
SPEED_TEXT = "30% extra turn"
SPEED = (1, 7)                                     # wiki 1~7 + The Strongest
SLOT_CAP = 5
RESISTS = "Slash: 1.0x\nPierce: 1.0x\nBlunt: 0.5x"  # wiki: Normal / Normal / Endured

# 🖼️ Điền link ảnh/GIF sau (để "" = không có ảnh, hoặc nhập trong LimbusManager)
IMG = {"idle": "", "attack": "", "evade": "", "block": "",
       "shin": "",         # cutscene khi nhận Shin (心)
       "shin_idle": "",    # idle khi đang có Shin (chưa bung E.G.O)
       "transition": "",
       "protocol": ""}     # cutscene khi dùng Courage to Defend   # cutscene khi Manifest E.G.O
EGO_IMG = {"idle": "", "attack": "", "evade": "", "block": ""}

EGO_TAG = " [E.G.O]"
UPSTANDING, SPEAR, LEVEL = "Upstanding Slash", "Spear", "Level Slash"
FOCUS, ONRUSH, VERTICAL = "Focus Spirit", "Onrush", "Greater Split: Vertical"
HORIZONTAL = "Greater Split: Horizontal" + EGO_TAG

# tên: (số xu, Base, Coin, Atk Weight, CD, loại sát thương)
_BASE = {
    UPSTANDING: (2, 30, 9, 1, 0, "blunt"),    # wiki 6~10 + 6~9
    SPEAR:      (3, 22, 11, 1, 0, "pierce"),  # wiki 3~8 + 3~7 + 3~7
    LEVEL:      (2, 26, 9, 1, 0, "slash"),    # wiki 5~9 + 5~8
    FOCUS:      (1, 13, 5, 1, 2, "blunt"),    # wiki 5~7
    ONRUSH:     (1, 35, 30, 1, 2, "slash"),   # wiki 14~26
    VERTICAL:   (1, 50, 48, 1, 3, "slash"),   # wiki 20~39
}
# E.G.O Skill: bộ riêng khi Effloresced (nhiều xu hơn, xu Unbreakable). Số TỰ ĐẶT.
_EGO = {
    UPSTANDING: (3, 30, 8, 2, 0, "blunt"),
    SPEAR:      (4, 24, 10, 3, 0, "pierce"),
    LEVEL:      (3, 28, 8, 3, 0, "slash"),
    FOCUS:      (1, 18, 8, 1, 2, "blunt"),
    ONRUSH:     (3, 35, 15, 2, 2, "slash"),
    VERTICAL:   (1, 55, 55, 1, 3, "slash"),
}
SKILLS = dict(_BASE)
SKILLS.update({n + EGO_TAG: v for n, v in _EGO.items()})
SKILLS[HORIZONTAL] = (1, 70, 45, 7, 4, "slash")   # wiki 28~42, Mass-Summation

# E.G.O Skill "Protocol: Courage to Defend" (chỉ dạng E.G.O). Số TỰ ĐẶT.
P_SPEAR, P_HAMMER = "Courage to Defend: Spear", "Courage to Defend: Hammer"
PROTOCOL = (P_SPEAR, P_HAMMER)
SKILLS[P_SPEAR] = (3, 40, 15, 5, 5, "pierce")
SKILLS[P_HAMMER] = (2, 50, 25, 3, 5, "blunt")
PROTOCOL_SHIELD = 0.10                                        # Shield = 10% Max HP cho cả đội
PROTOCOL_DEBUFF = {P_SPEAR: ("bind", 3), P_HAMMER: ("fragile", 3)}   # lên mục tiêu, lượt sau

# Ảnh/GIF riêng cho từng Skill (trống -> ảnh Attack theo dạng)
SKILL_IMG = {n: "" for n in SKILLS}

SHIN_SP = 25             # SP >= 25 ...
SHIN_HP = 0.75           # ... hoặc HP <= 75% ...
SHIN_TURNS = 3           # ... hoặc bước vào lượt thứ 3
SHIN_DMG = 0.30          # +30% sát thương
SHIN_COIN = 1            # +1 Coin Power
EGO_BLEED_COIN = {UPSTANDING: 2, SPEAR: 2, LEVEL: 4}   # Bleed mỗi xu (E.G.O)
VERTICAL_BLEED = 3       # wiki: E.G.O page Vertical gây 3 Bleed
EGO_FOCUS_STRENGTH = 5
ONRUSH_CHAIN = (1, 2)    # số lần lao tiếp: (thường, E.G.O)

# Focus Spirit: xúc xắc Block 8~12 -> Guard qua /block
GUARD = {"kind": "guard", "name": "Focus Spirit (Block)", "base": 20, "coin": 10, "coins": 1}

EGO_HP = 0.50            # wiki 350/700
EGO_BASE_POWER = 5       # wiki Dice Power +2
MIST_POWER = 2           # mỗi stack Red Mist
MIST_CAP = 5
DAMAGE_REQUIRED = 100    # wiki 40 (x2.5)
STAGGER_STEP = 40        # wiki 40% Max Stagger Resist
REGAIN_TURNS = 3
LEVEL_BLEED = 3          # mỗi xu Level Slash
HORIZONTAL_BLEED = 5
FOCUS_STRENGTH = 3
RETALIATE = (4, 8, 2.5)  # xúc xắc Counter Slash 4~8, hệ số quy đổi


def base_name(name: str) -> str:
    return name[:-len(EGO_TAG)] if name.endswith(EGO_TAG) else name


def skill_names(ego: bool) -> list:
    return [n + EGO_TAG for n in _BASE] + [HORIZONTAL, *PROTOCOL] if ego else list(_BASE)


def skill_power_entries() -> dict:
    return {n: (v[1], v[2]) for n, v in SKILLS.items()}


def atk_weight_entries() -> dict:
    return {n: v[3] for n, v in SKILLS.items()}


def damage_types() -> dict:
    return {n: v[5] for n, v in SKILLS.items()}


def skills_text(ego: bool = False) -> str:
    lines = []
    for name in skill_names(ego):
        n, b, c, _w, cd, _t = SKILLS[name]
        lines.append(f"**{name}:** {n} Dice, {b}-{b + c * n} DMG, {cd} CD")
    return "\n".join(lines)
