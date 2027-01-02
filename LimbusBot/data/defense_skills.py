"""data/defense_skills.py

Skill PHÒNG THỦ thật (Guard / Evade / Counter) theo thẻ Limbus (Prydwen, wiki.gg, limbusdeck), thang x1.
Cả 3 loại đều CLASH được với đòn tấn công (core/clash_bridge.py::defense_profile()):
  - Thắng Clash: bên phòng thủ không nhận sát thương. Chỉ khi skill có "counter": True (hoặc kind == "counter")
    thì bên phòng thủ đánh trả bằng các xu còn sống.
  - Thua Clash: như thua Clash thường (bên tấn công thắng, tung lại xu còn sống). Guard còn bị trừ Final Power của Guard.
Identity KHÔNG có ở đây: Guard dùng khoảng DEF của identities.py; Evade dùng DEFAULT_EVADE.
"""
from __future__ import annotations

from data import don_kit, sword_rodion_kit

# Evade mặc định khi identity chưa có thẻ (Base 4, Coin +10, 1 xu — giống 3 Evade đã tra được bên dưới).
DEFAULT_EVADE: dict = {"kind": "evade", "name": "Evade", "base": 4, "coin": 10, "coins": 1}

DEFENSE_SKILLS: dict[str, dict] = {
    # Don Quixote [Index Proxy]: Guard thường; form Effloresced = Compulsory Unlock (Counter) — dungeon_battle._guard_skill_for() đổi theo form
    "the index proxy - don quixote": don_kit.defense_for("base"),
    # Lobotomy E.G.O::The Sword Sharpened with Tears Rodion: Blessing = Guard (The Knight's Faith); Despair = Counter (Weathered Pride) — dungeon_battle._guard_skill_for() đổi theo dạng
    sword_rodion_kit.SWORD_KEY: sword_rodion_kit.defense_for("blessing"),
    # Lobotomy E.G.O::Red Sheet Sinclair — Guard, [On Use] Gain 1 Talisman (chưa nối hiệu ứng)
    "talisman": {"kind": "guard", "name": "Guard", "base": 8, "coin": 8, "coins": 1},
    # LCE E.G.O::Ardor Blossom Star Faust — Evade, [On Use] 10+ Burn: Coin Power +3; mất 5 Burn
    "ardor blossom": {"kind": "evade", "name": "Resonating by Raising A.B.S Attunement.", "base": 4, "coin": 10, "coins": 1},
    # Wuthering Heights Chief Butler Outis — Evade
    "butler": {"kind": "evade", "name": "Insolent Fool...!", "base": 4, "coin": 10, "coins": 1},
    # The House of Spiders: The Index Nursefather Yi Sang — Evade
    "the index nursefather - rien": {"kind": "evade", "name": "By Unpredictable Whim", "base": 4, "coin": 10, "coins": 1},
    # The Manager of La Manchaland Don Quixote — [Clashable Counter] 6 / +5, 2 xu (Prydwen). Thắng Clash thì đánh trả.
    "sancho": {"kind": "counter", "name": "Counter", "base": 6, "coin": 5, "coins": 2, "counter": True},
    # Heishou Pack - Mao Branch Adept Faust — [Clashable Counter] It Shall be Done. (wiki.gg: 5 / +4, 2 xu).
    "heishou pack mao branch adept - faust": {"kind": "counter", "name": "It Shall be Done.", "base": 5, "coin": 4, "coins": 2, "counter": True},
}


def get_defense_skill(id_key: str | None) -> dict | None:
    return DEFENSE_SKILLS.get(id_key or "")


def get_guard_skill(id_key: str | None) -> dict | None:
    """Skill dùng khi BLOCK: Guard hoặc Counter."""
    d = get_defense_skill(id_key)
    return d if d and d.get("kind") in ("guard", "counter") else None


def get_evade_skill(id_key: str | None) -> dict:
    """Skill dùng khi EVADE; identity chưa có thẻ -> DEFAULT_EVADE."""
    d = get_defense_skill(id_key)
    return d if d and d.get("kind") == "evade" else DEFAULT_EVADE


def is_counter(d: dict | None) -> bool:
    return bool(d and (d.get("counter") or d.get("kind") == "counter"))

# Kali: Focus Spirit (Block)
from data import kali_kit
DEFENSE_SKILLS[kali_kit.KEY] = dict(kali_kit.GUARD)
