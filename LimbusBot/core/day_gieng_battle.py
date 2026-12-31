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
        "name": "Huyết Vụ Kali",
        "hp": "1200", "atk": "50-80", "df": "45-70", "speed": "Speed gốc 6-10",
        "resists": "Slash: 0.3x\nPierce: 0.3x\nBlunt: 0.3x",
        "skills": "**Level Slash:** 2 Dice, 28-46 DMG, 0 CD\n**Great Split: Horizontal:** 3 Dice, 36-64 DMG, 1 CD",
    },
}

# Chỉ số ĐỒNG MINH (khi Vergilius / Kali vào đội mình) — sẽ tự ưu tiên data import nếu có trong IDENTITY_DB.
# Khi ĐỐI ĐẦU với đội (enemy), chỉ số hiển thị mặc định là ??? (display_stats_masked=True).
TEMP_ALLY_IDENTITIES: dict[str, dict[str, Any]] = {
    "vergilius": {
        "name": "Color Fixer Huyết Dạ Vergilius [Đồng minh]",
        "hp": "420", "atk": "22-36", "df": "24-38", "speed": "Speed gốc 5-8",
        "resists": "Slash: 0.7x\nPierce: 0.7x\nBlunt: 0.8x",
        "skills": "**Gladius Slash:** 2 Dice, 16-28 DMG, 0 CD\n**Crimson Gaze:** 2 Dice, 20-34 DMG, 1 CD",
    },
    "kali": {
        "name": "Huyết Vụ Kali [Đồng minh]",
        "hp": "520", "atk": "26-42", "df": "24-38", "speed": "Speed gốc 6-9",
        "resists": "Slash: 0.6x\nPierce: 0.7x\nBlunt: 0.7x",
        "skills": "**Level Slash:** 2 Dice, 18-32 DMG, 0 CD\n**Great Split: Horizontal:** 3 Dice, 24-44 DMG, 1 CD",
    },
}

# Các nhân vật khi LÀM ĐỊCH luôn che chỉ số thành ??? (mặc định của Garion, Vergilius, Kali).
MASKED_ENEMY_KEYS: set[str] = {"garion", "arbiter - garion", "vergilius", "kali"}

# Ánh xạ key event -> key thật trong IDENTITY_DB (nếu đã có sẵn trong bot)
BOT_KEY_MAP: dict[str, str] = {
    "red_sheet_sinclair": "talisman",
    "love_hate_don": "in the name of love and hate - don quixote",
    "sword_rodion": "the sword sharpened with tears - rodion",
    "solemn_lament_yi_sang": "solemn lament",
    "ardor_blossom_faust": "ardor blossom",
}


def resolve_identity(key: str, *, as_ally: bool = False) -> tuple[str, Identity, bool]:
    """Trả (equip_key, Identity, is_temporary).

    - as_ally=True: ưu tiên hồ sơ đồng minh (máu & chỉ số riêng khi Vergilius/Kali vào đội).
    - as_ally=False: hồ sơ địch (Garion/Vergilius/Kali bị che hiển thị ???).
    """
    real_key = BOT_KEY_MAP.get(key, key)
    if real_key in IDENTITY_DB and not (as_ally and key in TEMP_ALLY_IDENTITIES):
        return real_key, IDENTITY_DB[real_key], False
    if key == "garion":
        for gk in ("arbiter - garion", "garion"):
            if gk in IDENTITY_DB:
                return gk, IDENTITY_DB[gk], False
    if as_ally and key in TEMP_ALLY_IDENTITIES:
        cfg = TEMP_ALLY_IDENTITIES[key]
    else:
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


def is_masked_enemy(key: str) -> bool:
    """Vergilius, Kali, và Garion mặc định hiển thị ??? khi đối đầu với đội."""
    return key.strip().lower() in MASKED_ENEMY_KEYS


def list_lcorp_event_abnormalities(bot: Any) -> list[Any]:
    """Lấy danh sách Dị Thường thật từ mode L Corp cũ (bot.lcorp_abnormalities), bỏ qua Garion."""
    raw = getattr(bot, "lcorp_abnormalities", None)
    if not raw:
        return []
    items = raw.values() if isinstance(raw, dict) else list(raw)
    out = []
    for ab in items:
        id_key = str(getattr(ab, "id_key", "") or "").lower()
        name = str(getattr(ab, "name", "") or "").lower()
        if "garion" in id_key or "garion" in name:
            continue
        out.append(ab)
    return out


def build_enemy_dict(
    key: str,
    *,
    hp_mult: float = 1.0,
    power_bonus: int = 0,
    bot: Any = None,
) -> dict[int, dict[str, Any]]:
    # Nhánh "abno": rút ngẫu nhiên 1 Dị Thường thật từ mode L Corp cũ (bỏ qua Garion)
    if key == "abno" and bot is not None:
        abnos = list_lcorp_event_abnormalities(bot)
        if abnos:
            import random
            ab = random.choice(abnos)
            ab_key = str(getattr(ab, "id_key", "") or "")
            if ab_key and ab_key in IDENTITY_DB:
                equip_key, ident, is_temp = ab_key, IDENTITY_DB[ab_key], False
            else:
                ab_name = getattr(ab, "name", "Dị Thể L Corp")
                ab_hp = str(int(getattr(ab, "max_hp", 260) or 260))
                ident = Identity(
                    name=f"[L Corp] {ab_name}",
                    hp=ab_hp, atk="14-26", df="16-28", speed="Speed gốc 3-6",
                    resists="Slash: 1.0x\nPierce: 1.0x\nBlunt: 1.0x",
                    skills="**Containment Breach:** 2 Dice, 12-24 DMG, 0 CD\n**Overload:** 2 Dice, 16-30 DMG, 1 CD",
                    image_url="",
                )
                equip_key, is_temp = f"lcorp_abno_{getattr(ab, 'id', 0)}", True
            base_hp = int(ident.hp) if str(ident.hp).isdigit() else 260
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
                    "is_boss_id": False,
                    "is_event_enemy": True,
                    "is_lcorp_abno": True,
                    "is_temporary_profile": is_temp,
                    "display_stats_masked": False,
                    "pw_delta": int(power_bonus),
                    "status": {},
                    "skill_cooldowns": {},
                    "action": None,
                }
            }
        key = "lantern_don"

    equip_key, ident, is_temp = resolve_identity(key, as_ally=False)
    base_hp = int(ident.hp) if str(ident.hp).isdigit() else 300
    max_hp = max(1, int(round(base_hp * hp_mult)))
    masked = is_masked_enemy(key) or is_masked_enemy(equip_key)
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
            "display_stats_masked": masked,
            "pw_delta": int(power_bonus),
            "status": {},
            "skill_cooldowns": {},
            "action": None,
        }
    }


def build_story_allies(day_gieng_run: Any) -> list[dict[str, Any]]:
    """Dựng danh sách Đồng minh Cốt truyện (tối đa 2 Elite + Vergilius + Kali nếu đã chiêu mộ).
    Tất cả đều mang cờ is_story_ally=True, npc_readonly=True, taunt_priority=True
    (tự nối dây/tự chọn chiêu như Canto 9, người chơi KHÔNG điều khiển được).
    """
    if day_gieng_run is None:
        return []
    keys: list[str] = []
    # Vergilius & Kali không chiếm 2 suất Elite
    if getattr(day_gieng_run, "phase", "") == "running" or getattr(day_gieng_run, "chapter_index", 0) >= 1:
        keys.append("vergilius")
    if getattr(day_gieng_run, "kali_recruited", False):
        keys.append("kali")
    active = list(getattr(day_gieng_run, "active_elites", []) or [])
    for ek in active[:2]:
        if ek not in keys:
            keys.append(ek)

    allies: list[dict[str, Any]] = []
    for idx, k in enumerate(keys):
        try:
            equip_key, ident, _is_temp = resolve_identity(k, as_ally=True)
        except KeyError:
            continue
        allies.append({
            "id": -(910001 + idx),
            "name": f"★ {ident.name}",
            "equip_key": equip_key,
            "identity_override": ident,
            "is_story_ally": True,
            "npc_readonly": True,
            "taunt_priority": True,
        })
    return allies


def create_event_dungeon_run(
    players_info: list[dict],
    enemy_key: str,
    *,
    alert_level: int = 0,
    offense_levels: dict | None = None,
    bot: Any = None,
    story_allies: list[dict[str, Any]] | None = None,
    story_floor: int | None = None,
):
    """Tạo DungeonRun riêng cho sự kiện THE WELL: BENEATH L CORP (tách khỏi nhánh Đợt Tràn).
    Tách riêng `story_floor` (tầng cốt truyện 1..20) khỏi `drun.floor` (bộ đếm trận dungeon).
    """
    from core.dungeon_battle import DungeonRun

    hp_mult = 1.0 + 0.05 * max(0, min(5, int(alert_level)))
    pw_bonus = (1 if alert_level >= 3 else 0) + (1 if alert_level >= 5 else 0)
    enemies = build_enemy_dict(enemy_key, hp_mult=hp_mult, power_bonus=pw_bonus, bot=bot)
    party = list(players_info)
    if story_allies:
        party.extend(story_allies)
    drun = DungeonRun(
        players_info=party,
        custom_enemies=enemies,
        offense_levels=offense_levels,
        is_event_encounter=True,
        event_tag="day_gieng",
    )
    drun.story_floor = int(story_floor) if story_floor is not None else 1
    if story_allies:
        drun.apply_story_ally_ai()
    return drun
