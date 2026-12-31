"""core/npc_profile.py

Cơ chế NPC / Color Fixer / Arbiter / Bari:
- Ẩn toàn bộ chỉ số hiển thị thành "???" (HP, ATK, DEF, Speed, Kháng, Skill, Clash, Evade, Block, E.G.O).
- Tùy chọn Bất tử (HP không bao giờ rơi xuống dưới 1).
- Tùy chọn ép cố định Clash Base Power, Coin Power, Defense (Evade/Block) Base Power và Sát thương.
Không import discord. Dữ liệu cấu hình từ `identities.json -> extra.npc_profile`.
"""
from __future__ import annotations

import re
from typing import Any

NPC_PROFILES: dict[str, dict[str, Any]] = {}

_SKILL_NUM_RE = re.compile(
    r"(\b\d+\s+Dice\b|\bPower\s+\d+(?:-\d+)?\b|\b\d+-\d+\s+DMG\b|\b\d+\s+CD\b)",
    re.IGNORECASE,
)


def _key_of(obj_or_key: Any) -> str:
    if isinstance(obj_or_key, str):
        return obj_or_key.strip().lower()
    if isinstance(obj_or_key, dict):
        return str(obj_or_key.get("equip_key") or obj_or_key.get("identity_key") or "").strip().lower()
    return ""


def get_profile(obj_or_key: Any) -> dict[str, Any] | None:
    if isinstance(obj_or_key, dict):
        ident = obj_or_key.get("identity")
        prof = getattr(ident, "npc_profile", None) if ident is not None else None
        if isinstance(prof, dict) and prof:
            return prof
    key = _key_of(obj_or_key)
    if key and key in NPC_PROFILES:
        return NPC_PROFILES[key]
    return None


def set_profile(key: str, profile: dict[str, Any] | None) -> None:
    norm = key.strip().lower()
    if not norm:
        return
    if isinstance(profile, dict) and profile:
        NPC_PROFILES[norm] = dict(profile)
    else:
        NPC_PROFILES.pop(norm, None)


def clear_all() -> None:
    NPC_PROFILES.clear()


def _to_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return int(val)
    except Exception:
        return None


def is_hidden(obj_or_key: Any) -> bool:
    p = get_profile(obj_or_key)
    return bool(p and p.get("hidden_stats"))


def is_immortal(obj_or_key: Any) -> bool:
    if isinstance(obj_or_key, dict) and obj_or_key.get("is_story_ally"):
        return False
    p = get_profile(obj_or_key)
    return bool(p and p.get("immortal"))


def hide_ego(obj_or_key: Any) -> bool:
    p = get_profile(obj_or_key)
    return bool(p and (p.get("hide_ego") or p.get("hidden_stats")))


def apply_clash_profile(owner: Any, prof: Any, *, is_defense: bool = False) -> None:
    """Áp dụng Base Power / Coin Power / Defense Base cố định (nếu cấu hình)."""
    cfg = get_profile(owner)
    if not cfg or prof is None:
        return
    if is_defense:
        d_base = _to_int(cfg.get("fixed_defense_base"))
        if d_base is not None:
            prof.base_power = d_base
    else:
        c_base = _to_int(cfg.get("fixed_clash_base"))
        if c_base is not None:
            prof.base_power = c_base
    c_coin = _to_int(cfg.get("fixed_coin_power"))
    if c_coin is not None:
        prof.coin_power = c_coin


def fixed_damage(owner: Any) -> int | None:
    cfg = get_profile(owner)
    if not cfg:
        return None
    dmg = _to_int(cfg.get("fixed_damage"))
    return dmg if dmg is not None and dmg > 0 else None


def apply_immortal_floor(owner: Any, floor: int) -> int:
    return max(1, floor) if is_immortal(owner) else floor


def mask_hp(owner: Any, fallback: str) -> str:
    return "???/???" if is_hidden(owner) else fallback


def mask_stat(owner: Any, fallback: str) -> str:
    return "???" if is_hidden(owner) else fallback


def mask_skills_text(owner: Any, text: str) -> str:
    if not is_hidden(owner) or not text:
        return text
    def _repl(m: re.Match) -> str:
        s = m.group(0)
        low = s.lower()
        if "dice" in low:
            return "??? Dice"
        if "power" in low:
            return "Power ???"
        if "dmg" in low:
            return "??? DMG"
        if "cd" in low:
            return "??? CD"
        return "???"
    return _SKILL_NUM_RE.sub(_repl, text)


def badge_text(owner: Any) -> str | None:
    cfg = get_profile(owner)
    if not cfg:
        return None
    parts = []
    if cfg.get("hidden_stats"):
        parts.append("Chỉ số: `???`")
    if cfg.get("immortal"):
        parts.append("Bất tử (HP ≥ 1)")
    if cfg.get("hide_ego"):
        parts.append("E.G.O: `???`")
    if _to_int(cfg.get("fixed_clash_base")) is not None:
        parts.append("Clash Base cố định")
    if _to_int(cfg.get("fixed_coin_power")) is not None:
        parts.append("Coin Power cố định")
    if _to_int(cfg.get("fixed_defense_base")) is not None:
        parts.append("Evade/Block cố định")
    if fixed_damage(owner) is not None:
        parts.append("Sát thương cố định")
    return " · ".join(parts) if parts else None
