"""core/injury_status.py

Logic THUẦN (KHÔNG import discord) cho hệ "Tình Trạng Thương Tổn" (data/injury_status.py)
— DÀNH RIÊNG CHO ĐẤU MA PHÁP (core/personal_skill_duel.py + core/weapon_skills.py +
cogs/personal_skills.py), KHÔNG áp dụng cho hệ Identity (core/battle.py, core/
dungeon_battle.py). BÀO DẦN Sinh Mệnh Tuần (Hardcore HP, core/economy.py) theo GIỜ/
PHÚT THẬT trôi qua, tính lại mỗi lần đọc/ghi — giống đúng cách core/hunger.py::
_apply_decay() không cần task loop riêng để tick (an toàn kể cả bot tắt/restart).

⚠️ Chạy SONG SONG với core/clinic.py — KHÔNG THAY THẾ. `!treat` (clinic.py) vẫn theo
%HP hiện tại để hồi máu; DOT ở đây là 1 tầng RIÊNG, không tự dừng khi `!treat` hồi máu,
phải chữa ĐÚNG thủ thuật tương ứng (xem TREATMENTS, data/injury_status.py) mới dừng.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py,
core/clinic.py, core/action_slots.py. Wiring combat thật (gọi roll_injury_from_damage()
ở core/personal_skill_duel.py) và lệnh Bác Sĩ (gọi treat_injury() ở 1 cog, VD
cogs/clinic.py hoặc cog riêng) là bước KẾ TIẾP, CHƯA làm ở module này.
"""
import random
import time

from core import economy
from data.injury_status import (
    INJURY_TYPES, SEVERITY_ORDER, get_severity_profile, get_treatment,
)

# Trần số TICK được tính hao mòn trong 1 lần đọc — nếu bot tắt/bảo trì dài ngày, phần
# tick VƯỢT mốc này được "tha" (giống MAX_OFFLINE_DECAY_HOURS ở core/hunger.py), tránh
# cảnh 1 người vừa bị Chảy Máu trước khi bot tắt 1 tuần thì mở app lên thấy mất sạch/
# chết oan vì dồn cả trăm tick 1 lúc.
MAX_OFFLINE_TICKS_PER_READ = 12

# Mức độ NẶNG/VỪA/NHẸ suy theo % sát thương vừa gây so với Max HP (trong 1 trận Đấu Ma
# Pháp) — càng nặng, ngưỡng càng cao. Đòn dưới 5% Max HP KHÔNG đủ để lại di chứng gì.
SEVERITY_BY_PERCENT: list[tuple[str, float]] = [
    ("severe", 0.35),
    ("moderate", 0.15),
    ("mild", 0.05),
]

# Dù đủ ngưỡng %, vẫn KHÔNG PHẢI lúc nào cũng để lại di chứng — roll thêm 1 lớp xác
# suất theo severity (đòn càng nặng, xác suất để lại di chứng càng cao).
INFLICT_CHANCE: dict[str, float] = {
    "mild": 0.25,
    "moderate": 0.45,
    "severe": 0.70,
}


# =================================================================
# STATE THÔ — dict[user_id, dict[injury_key, {"severity", "last_tick", "ticks_survived",
# "escalated"}]]
# =================================================================
def _wallet(bot) -> dict:
    if not hasattr(bot, "player_injuries"):
        bot.player_injuries = {}
    return bot.player_injuries


def _entries(bot, user_id: int) -> dict:
    return _wallet(bot).setdefault(user_id, {})


def has_any_injury(bot, user_id: int) -> bool:
    return bool(_wallet(bot).get(user_id))


def has_injury(bot, user_id: int, injury_key: str) -> bool:
    return injury_key in _wallet(bot).get(user_id, {})


# =================================================================
# GẮN THƯƠNG TỔN
# =================================================================
def apply_injury(bot, user_id: int, injury_key: str, severity: str = "mild") -> None:
    """Gắn/nâng cấp 1 thương tổn — nếu đã có sẵn CÙNG loại, chỉ NÂNG severity (không
    bao giờ tự hạ severity khi bị đánh trúng lại nhẹ hơn lần trước), và LUÔN reset
    đồng hồ tick (last_tick = ngay bây giờ) để không "cộng dồn oan" thời gian trước
    khi bị đánh lại."""
    if injury_key not in INJURY_TYPES or severity not in SEVERITY_ORDER:
        return
    store = _entries(bot, user_id)
    existing = store.get(injury_key)
    if existing is None or SEVERITY_ORDER.index(severity) > SEVERITY_ORDER.index(existing["severity"]):
        store[injury_key] = {
            "severity": severity,
            "last_tick": time.time(),
            "ticks_survived": 0,
            "escalated": False,
        }
    else:
        existing["last_tick"] = time.time()


# =================================================================
# TICK — bào Sinh Mệnh Tuần theo giờ/phút thật đã trôi qua.
# =================================================================
def _process_ticks(bot, user_id: int) -> None:
    store = _wallet(bot).get(user_id)
    if not store:
        return

    if economy.get_hardcore_hp(bot, user_id) <= 0:
        return  # đã chết — khoá lệnh riêng (core/hardcore_roles.py) lo, DOT dừng theo.

    now = time.time()
    to_remove: list[str] = []
    to_add: list[tuple[str, str]] = []  # (injury_key, severity) sinh ra do escalate

    for injury_key, entry in list(store.items()):
        info = INJURY_TYPES.get(injury_key)
        if info is None:
            to_remove.append(injury_key)
            continue

        severity = entry.get("severity", "mild")
        profile = get_severity_profile(injury_key, severity)
        interval = max(1, profile["tick_interval_seconds"])
        elapsed = max(0.0, now - entry.get("last_tick", now))
        ticks = int(elapsed // interval)
        if ticks <= 0:
            continue
        ticks = min(ticks, MAX_OFFLINE_TICKS_PER_READ)

        stopped_early = False
        for _ in range(ticks):
            hp_now = economy.get_hardcore_hp(bot, user_id)
            if hp_now <= 0:
                stopped_early = True
                break

            cap = economy.hardcore_hp_cap(bot, user_id)
            dmg = max(1, round(profile["damage_percent_per_tick"] / 100 * cap))
            economy.admin_remove_hardcore_hp(bot, user_id, dmg)

            if random.random() < profile.get("instant_death_chance_per_tick", 0.0):
                economy.admin_remove_hardcore_hp(bot, user_id)  # amount=None -> về thẳng 0.
                stopped_early = True
                break

            entry["ticks_survived"] = entry.get("ticks_survived", 0) + 1

            # 🩸 Tự cầm máu (CHỈ áp dụng cho loại can_clot=True).
            if info.get("can_clot") and random.random() < profile.get("clot_chance_per_tick", 0.0):
                to_remove.append(injury_key)
                stopped_early = True
                break

            # 🩻 -> 💔 Biến chứng nặng thêm nếu bị bỏ mặc quá lâu.
            escalate_key = info.get("escalates_to")
            escalate_after = info.get("escalate_after_ticks")
            if (
                escalate_key and escalate_after
                and entry["ticks_survived"] >= escalate_after
                and not entry.get("escalated")
            ):
                entry["escalated"] = True
                to_add.append((escalate_key, "severe"))

        if not stopped_early:
            entry["last_tick"] = now
        else:
            # Đã dừng sớm (chết/tự khỏi giữa vòng lặp) — vẫn cần đồng bộ last_tick về
            # hiện tại để lần đọc kế tiếp không tính lại đúng khoảng đã xử lý.
            entry["last_tick"] = now

    for key in to_remove:
        store.pop(key, None)
    for key, sev in to_add:
        apply_injury(bot, user_id, key, sev)


def get_active_injuries(bot, user_id: int) -> dict:
    """Trả về dict thương tổn ĐANG có, SAU KHI đã xử lý hết tick còn nợ — gọi hàm này
    (thay vì đọc thẳng bot.player_injuries) ở bất kỳ đâu cần số liệu mới nhất."""
    _process_ticks(bot, user_id)
    return dict(_wallet(bot).get(user_id, {}))


# =================================================================
# ROLL THƯƠNG TỔN TỪ 1 ĐÒN ĐÁNH THẬT (Đấu Ma Pháp) — xem docstring
# data/injury_status.py để biết cách gọi từ core/personal_skill_duel.py.
# =================================================================
def roll_injury_from_damage(
    bot, user_id: int, damage_dealt: float, max_hp: float,
    damage_type: str | None = None, forced_injury_key: str | None = None,
) -> dict | None:
    """Sau 1 đòn Đấu Ma Pháp trúng thật, tự suy severity theo %Max HP vừa mất, roll
    xác suất để lại di chứng, rồi gắn thương tổn tương ứng. Trả về
    {"injury_key": str, "severity": str} nếu VỪA gắn thành công, None nếu không đủ
    nặng / roll trượt / không có loại nào khớp `damage_type`."""
    max_hp = max(1.0, max_hp)
    percent = max(0.0, damage_dealt) / max_hp

    severity: str | None = None
    for key, threshold in SEVERITY_BY_PERCENT:
        if percent >= threshold:
            severity = key
            break
    if severity is None:
        return None

    injury_key = forced_injury_key
    if injury_key is None:
        candidates = [
            k for k, v in INJURY_TYPES.items()
            if damage_type is not None and damage_type in (v.get("damage_types") or [])
        ]
        if not candidates:
            return None
        injury_key = random.choice(candidates)
    elif injury_key not in INJURY_TYPES:
        return None

    if random.random() >= INFLICT_CHANCE[severity]:
        return None

    apply_injury(bot, user_id, injury_key, severity)
    return {"injury_key": injury_key, "severity": severity}


# =================================================================
# CHỮA TRỊ — mỗi thủ thuật CHỈ chữa đúng loại nó cover (data/injury_status.py::TREATMENTS).
# =================================================================
def treat_injury(bot, user_id: int, treatment_key: str) -> dict:
    """Bác Sĩ áp dụng 1 thủ thuật cho `user_id` — trả về:
        {"ok": False, "reason": "invalid_treatment"}
        {"ok": False, "reason": "nothing_to_treat"} — không có thương tổn nào khớp
            thủ thuật này đang hoạt động trên người đó.
        {"ok": True, "cured": [(injury_key, severity), ...], "failed": [(injury_key,
         severity), ...]} — mỗi thương tổn khớp được roll RIÊNG theo
         success_chance_by_severity của chính severity nó đang ở; "failed" vẫn tiếp
         tục bào máu bình thường, thử lại thủ thuật sau."""
    treatment = get_treatment(treatment_key)
    if treatment is None:
        return {"ok": False, "reason": "invalid_treatment"}

    injuries = get_active_injuries(bot, user_id)
    target_keys = [k for k in treatment["cures"] if k in injuries]
    if not target_keys:
        return {"ok": False, "reason": "nothing_to_treat"}

    store = _entries(bot, user_id)
    cured: list[tuple[str, str]] = []
    failed: list[tuple[str, str]] = []
    for key in target_keys:
        severity = injuries[key]["severity"]
        chance = treatment["success_chance_by_severity"].get(severity, 0.5)
        if random.random() < chance:
            store.pop(key, None)
            cured.append((key, severity))
        else:
            failed.append((key, severity))

    return {"ok": True, "cured": cured, "failed": failed}


# =================================================================
# HIỂN THỊ
# =================================================================
def injuries_display_lines(bot, user_id: int) -> list[str]:
    """Danh sách dòng hiển thị (VD cho `/id` hoặc embed cảnh báo Đấu Ma Pháp) — rỗng
    nếu không có thương tổn nào đang hoạt động."""
    from data.injury_status import injury_display_name, SEVERITY_DISPLAY

    injuries = get_active_injuries(bot, user_id)
    lines = []
    for key, entry in injuries.items():
        info = INJURY_TYPES[key]
        treatment = get_treatment(info["treatment_key"])
        sev_label = SEVERITY_DISPLAY.get(entry["severity"], entry["severity"])
        lines.append(
            f"{injury_display_name(key)} ({sev_label}) — cần: {treatment['display_name']}"
        )
    return lines
