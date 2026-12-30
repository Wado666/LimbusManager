"""core/day_gieng_battle.py

Lớp nối chiến đấu cho sự kiện THE WELL: BENEATH L CORP với engine DungeonRun sẵn có.
Tách riêng bằng cờ `is_event_encounter=True, event_tag="day_gieng"` (KHÔNG đụng nhánh Đợt Tràn).
4 Elite chưa có trong IDENTITY_DB + Vergilius + Kali dùng chỉ số tạm (ghi chú rõ để thay sau).
"""
from __future__ import annotations

from typing import Any

from core.models import Identity
from data.identities import IDENTITY_DB

# Chỉ số tạm cho 4 Elite chưa có trong bot + Vergilius & Kali
TEMP_IDENTITIES: dict[str, dict[str, Any]] = {
    "lantern_don": {
        "name": "Lantern Don Quixote",
        "hp": "260", "atk": "14-26", "df": "16-28", "speed": "Speed gốc 3-6",
        "resists": "Slash: 1.0x\nPierce: 1.0x\nBlunt: 1.0x",
        "skills": "**Lantern Swing:** 2 Dice, 10-20 DMG, 0 CD\n**Lure of Light:** 2 Dice, 14-28 DMG, 1 CD",
    },
    "sloshing_ishmael": {
        "name": "Sloshing Ishmael",
        "hp": "320", "atk": "16-28", "df": "20-34", "speed": "Speed gốc 2-5",
        "resists": "Slash: 0.8x\nPierce: 1.0x\nBlunt: 1.0x",
        "skills": "**Slosh:** 2 Dice, 12-24 DMG, 0 CD\n**Empty Barrel:** 3 Dice, 16-30 DMG, 1 CD",
    },
    "regret_faust": {
        "name": "Regret Faust",
        "hp": "300", "atk": "18-32", "df": "18-30", "speed": "Speed gốc 3-7",
        "resists": "Slash: 1.0x\nPierce: 0.8x\nBlunt: 1.0x",
        "skills": "**Metallic Ringing:** 2 Dice, 14-26 DMG, 0 CD\n**Unleashed Regret:** 3 Dice, 20-38 DMG, 1 CD",
    },
    "magic_bullet_outis": {
        "name": "Magic Bullet Outis",
        "hp": "290", "atk": "20-36", "df": "16-28", "speed": "Speed gốc 4-7",
        "resists": "Slash: 1.0x\nPierce: 0.7x\nBlunt: 1.2x",
        "skills": "**Magic Bullet:** 2 Dice, 16-30 DMG, 0 CD\n**The Seventh Bullet:** 1 Dice, 38-60 DMG, 2 CD",
    },
    "vergilius": {
        "name": "Color Fixer Huyết Dạ Vergilius",
        "hp": "999", "atk": "40-65", "df": "40-65", "speed": "Speed gốc 5-9",
        "resists": "Slash: 0.3x\nPierce: 0.3x\nBlunt: 0.3x",
        "skills": "**Gladius Slash:** 2 Dice, 24-40 DMG, 0 CD\n**Crimson Gaze:** 3 Dice, 30-50 DMG, 1 CD",
    },
    "kali": {
        "name": "Huyết Vụ Kali (The Red Mist)",
        "hp": "1200", "atk": "50-80", "df": "45-70", "speed": "Speed gốc 6-10",
        "resists": "Slash: 0.3x\nPierce: 0.3x\nBlunt: 0.3x",
        "skills": "**Level Slash:** 2 Dice, 28-46 DMG, 0 CD\n**Great Split: Horizontal:** 3 Dice, 36-64 DMG, 1 CD",
    },
}

# Ánh xạ key event -> key thật trong IDENTITY_DB (nếu đã có sẵn trong bot)
BOT_KEY_MAP: dict[str, str] = {
    "red_sheet_sinclair": "talisman",
    "love_hate_don": "in the name of love and hate - don quixote",
    "sword_rodion": "the sword sharpened with tears - rodion",
    "solemn_lament_yi_sang": "solemn lament",
    "ardor_blossom_faust": "ardor blossom",
}


def resolve_identity(key: str) -> tuple[str, Identity, bool]:
    """Trả (equip_key, Identity, is_temporary)."""
    real_key = BOT_KEY_MAP.get(key, key)
    if real_key in IDENTITY_DB:
        return real_key, IDENTITY_DB[real_key], False
    if key == "garion":
        for gk in ("arbiter - garion", "garion"):
            if gk in IDENTITY_DB:
                return gk, IDENTITY_DB[gk], False
    cfg = TEMP_IDENTITIES[key]
    ident = Identity(
        name=cfg["name"],
        hp=cfg["hp"],
        atk=cfg["atk"],
        df=cfg["df"],
        speed=cfg["speed"],
        resists=cfg["resists"],
        skills=cfg["skills"],
        image_url="",
    )
    return key, ident, True


def build_enemy_dict(key: str, *, hp_mult: float = 1.0, power_bonus: int = 0) -> dict[int, dict[str, Any]]:
    equip_key, ident, is_temp = resolve_identity(key)
    base_hp = int(ident.hp) if str(ident.hp).isdigit() else 300
    max_hp = max(1, int(round(base_hp * hp_mult)))
    return {
        1: {
            "name": ident.name,
            "equip_key": equip_key,
            "identity_key": equip_key,
            "identity": ident,
            "hp": max_hp,
            "max_hp": max_hp,
            "sanity": 0,
            "dice": 1,
            "is_boss_id": True,
            "is_event_enemy": True,
            "is_temporary_profile": is_temp,
            "pw_delta": int(power_bonus),
            "status": {},
            "skill_cooldowns": {},
            "action": None,
        }
    }


def create_event_dungeon_run(
    players_info: list[dict],
    enemy_key: str,
    *,
    alert_level: int = 0,
    offense_levels: dict | None = None,
):
    """Tạo DungeonRun riêng cho sự kiện THE WELL: BENEATH L CORP (tách khỏi nhánh Đợt Tràn)."""
    from core.dungeon_battle import DungeonRun

    hp_mult = 1.0 + 0.05 * max(0, min(5, int(alert_level)))
    pw_bonus = (1 if alert_level >= 3 else 0) + (1 if alert_level >= 5 else 0)
    enemies = build_enemy_dict(enemy_key, hp_mult=hp_mult, power_bonus=pw_bonus)
    return DungeonRun(
        players_info=players_info,
        custom_enemies=enemies,
        offense_levels=offense_levels,
        is_event_encounter=True,
        event_tag="day_gieng",
    )
