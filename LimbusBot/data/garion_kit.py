"""Garion (Binah), The Head's Arbiter - ID storyteller, chỉ Owner/Admin; không vào Dungeon làm boss. Kit tự thiết kế từ Library of Ruina + video người dùng gửi.
Thuần dữ liệu. Muốn chỉnh số/ảnh thì sửa tại đây."""

KEY = "garion"
NAME = "Garion, Arbiter of The Head"

# Identity (HP boss Dungeon = HP x 8)
HP, ATK, DEF = "999", "90-150", "120-160"
SPEED_TEXT = "30% extra turn"
SPEED = (2, 7)
SLOT_CAP = 5
RESISTS = "Slash: 0.3x\nPierce: 0.5x\nBlunt: 0.5x"

# 🖼️ Điền link ảnh/GIF sau
IMAGE_URL = ""
ATTACK_IMAGE_URL = ""
EVADE_IMAGE_URL = ""

# tên: (số xu, Base, Coin, Atk Weight, CD)
S1, S2, S31, S32, S33 = "Fairy & Lock", "Chain & Executioners", "Pillar", "Shockwave", "Pillar of the Arbiter"
SKILLS = {
    S1:  (3, 20, 12, 1, 0),
    S2:  (3, 24, 12, 1, 1),
    S31: (4, 22, 10, 1, 2),
    S32: (3, 30, 16, 7, 3),
    S33: (5, 30, 15, 7, 4),
}
ULTIMATE = S33
ROTATION = (S1, S2, S31, S1, S32, S2)

PHASE2_HP = 0.50        # máu còn <= 50% -> Phase 2
PHASE2_COIN_POWER = 4
ULTIMATE_EVERY = 4
FAIRY_CAP = 30


def skill_power_entries() -> dict:
    return {name: (v[1], v[2]) for name, v in SKILLS.items()}


def atk_weight_entries() -> dict:
    return {name: v[3] for name, v in SKILLS.items()}


def skills_text() -> str:
    return "\n".join(f"**{name}:** {n} Dice, {b}-{b + c * n} DMG, {cd} CD" for name, (n, b, c, _w, cd) in SKILLS.items())
