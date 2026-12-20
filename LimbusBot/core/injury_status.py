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

🆕 BẢN CẬP NHẬT NÀY — thêm combat_modifiers()/injury_damage_multiplier()/
injury_evade_penalty() ở CUỐI FILE cho "chan_dong_nao" (Chấn Động Não, MỚI trong
data/injury_status.py) — xem docstring 3 hàm đó để biết lý do CHƯA wire vào
core/personal_skill_duel.py và cảnh báo trùng tên hàm với core/vitals_warning.py.
Mọi phần còn lại của file GIỮ NGUYÊN 100% không đổi.
"""
import random
import time

from core import economy
from data.injury_status import (
    INJURY_TYPES, SEVERITY_ORDER, get_severity_profile, get_treatment,
    damage_type_for_weapon_class,  # re-export: core/personal_skill_duel.py gọi qua injury_status.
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


def clear_all_injuries(bot, user_id: int) -> int:
    """[ADMIN] Gỡ SẠCH toàn bộ thương tổn (DOT) đang có của `user_id`, KHÔNG hồi/đụng
    gì tới Sinh Mệnh Tuần (economy.py) — dùng cho `!heal_all` (cogs/heal_all.py), vì
    hồi đầy máu KHÔNG tự tắt DOT (mỗi thương tổn phải chữa ĐÚNG thủ thuật tương ứng
    qua `treat_injury()`, xem docstring đầu file: "!treat vẫn theo %HP hiện tại để
    hồi máu; DOT ở đây là 1 tầng RIÊNG, không tự dừng khi !treat hồi máu").

    Trả về SỐ LƯỢNG thương tổn vừa gỡ (0 nếu người này không có thương tổn nào —
    an toàn để gọi vô điều kiện cho MỌI member khi lặp `!heal_all`, không cần
    `has_any_injury()` kiểm tra trước)."""
    wallet = _wallet(bot)
    existing = wallet.get(user_id)
    if not existing:
        return 0
    count = len(existing)
    wallet[user_id] = {}
    return count


def clear_injuries(bot, user_id: int) -> int:
    """Alias của clear_all_injuries() — cogs/injury_clinic.py gọi tên này khi 1 người
    vừa chết vì DOT (dọn sạch thương tổn còn treo)."""
    return clear_all_injuries(bot, user_id)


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
# 📜 Ghi nguyên nhân chết vào Biên Niên Sử (core/world_chronicle.py)
# =================================================================
_MANA_DISEASE_KEYS = ("mana_petrification", "mana_calcification")


def _record_dot_death(bot, user_id: int, severities: dict[str, str]) -> None:
    """Gọi khi DOT VỪA đưa người chơi về 0 Sinh Mệnh Tuần. Nguyên nhân = thương tổn đang bào MẠNH NHẤT
    mỗi tick (damage_percent_per_tick cao nhất): thuộc Bệnh Ma Thạch / Hoá Đá -> 'mana_taint', còn lại
    -> 'injury'. Không bao giờ để lỗi ghi sử làm hỏng tick."""
    try:
        from core import world_chronicle as _wc
        best_key, best_dmg = None, -1.0
        for key, sev in severities.items():
            try:
                dmg = float(get_severity_profile(key, sev).get("damage_percent_per_tick", 0.0))
            except Exception:
                dmg = 0.0
            if dmg > best_dmg:
                best_key, best_dmg = key, dmg
        if best_key is None:
            return
        cause = "mana_taint" if best_key in _MANA_DISEASE_KEYS else "injury"
        _wc.record_death_cause(bot, user_id, cause, detail=best_key)
    except Exception:
        pass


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
    hp_at_start = economy.get_hardcore_hp(bot, user_id)
    to_remove: list[str] = []
    to_add: list[tuple[str, str]] = []  # (injury_key, severity) sinh ra do escalate

    for injury_key, entry in list(store.items()):
        info = INJURY_TYPES.get(injury_key)
        if info is None:
            to_remove.append(injury_key)
            continue

        _cure_progress_decay(bot, user_id, injury_key, entry, now)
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

            # 📈 Bệnh TỰ NẶNG LÊN mức kế tiếp nếu bỏ mặc đủ lâu (VD Bệnh Ma Thạch: Nhẹ -> Vừa ->
            # Nặng, xem "severity_progression" trong data). Sửa TRỰC TIẾP entry["severity"] (KHÔNG
            # qua apply_injury() — nó sẽ reset ticks_survived/cure_progress). Tra lại mức MỖI vòng
            # nên 1 lần đọc dồn nhiều tick có thể nhảy qua nhiều mức.
            step = (info.get("severity_progression") or {}).get(entry.get("severity", "mild"))
            if step and entry["ticks_survived"] >= step[1]:
                entry["severity"] = step[0]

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

    # 📜 VỪA chết vì DOT trong lần xử lý này -> ghi nguyên nhân (trước khi dọn/đổi state bên dưới).
    if hp_at_start > 0 and economy.get_hardcore_hp(bot, user_id) <= 0:
        _sev = {k: e.get("severity", "mild") for k, e in store.items() if k in INJURY_TYPES}
        _sev.update(dict(to_add))
        _record_dot_death(bot, user_id, _sev)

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
# 🎯 THƯƠNG TỔN THEO CHIÊU (data/injury_status.py::SKILL_INJURIES)
# injury_spec = {"injury_key": str, "chance": float, "severity": str|None}
# severity None -> suy theo %Max HP vừa mất (tối thiểu "mild").
# =================================================================
def roll_skill_injury(bot, user_id: int, injury_spec: dict, total_damage: float,
                      cap: float, rng: "random.Random | None" = None) -> dict | None:
    """Roll thương tổn gắn theo CHIÊU (khác roll_injury_from_damage vốn theo lớp vũ
    khí). `chance` đã khai sẵn trong bảng nên KHÔNG roll thêm INFLICT_CHANCE và KHÔNG
    có ngưỡng % tối thiểu. Trả {"injury_key","severity"} nếu VỪA gắn mới/nặng thêm,
    None nếu trượt roll / đã có thương tổn cùng loại ngang hoặc nặng hơn."""
    r = rng or random
    injury_key = injury_spec.get("injury_key")
    if injury_key not in INJURY_TYPES:
        return None
    if r.random() >= injury_spec.get("chance", 0.0):
        return None

    severity = injury_spec.get("severity")
    if severity not in SEVERITY_ORDER:
        percent = max(0.0, total_damage) / max(1.0, cap)
        severity = "mild"
        for key, threshold in SEVERITY_BY_PERCENT:
            if percent >= threshold:
                severity = key
                break

    existing = _wallet(bot).get(user_id, {}).get(injury_key)
    apply_injury(bot, user_id, injury_key, severity)  # chỉ nâng severity / reset đồng hồ
    if existing is not None and SEVERITY_ORDER.index(severity) <= SEVERITY_ORDER.index(existing["severity"]):
        return None
    return {"injury_key": injury_key, "severity": severity}


# =================================================================
# ⏱️ TICK NỀN CHO MỌI NGƯỜI (cogs/injury_clinic.py::injury_tick_loop, 60s/lần)
# =================================================================
def tick_all_injuries(bot) -> dict:
    """Chốt tick DOT còn nợ cho MỌI người đang có thương tổn (kể cả người không gõ
    lệnh nào). Ai VỪA chết vì DOT trong lượt này bị dọn sạch thương tổn và đưa vào
    "deaths". Trả về:
        {"deaths": [{"user_id", "injury_keys": list[str], "hp_before", "hp_after"}],
         "changed": bool}  # True nếu có state đổi -> cog gọi save_state()."""
    import copy

    wallet = _wallet(bot)
    deaths: list[dict] = []
    changed = False

    for user_id in list(wallet.keys()):
        store = wallet.get(user_id)
        if not store:
            continue

        snapshot = copy.deepcopy(store)
        keys_before = list(store.keys())
        hp_before = economy.get_hardcore_hp(bot, user_id)

        get_active_injuries(bot, user_id)  # xử lý mọi tick còn nợ

        hp_after = economy.get_hardcore_hp(bot, user_id)
        if hp_after <= 0 < hp_before:
            deaths.append({
                "user_id": user_id, "injury_keys": keys_before,
                "hp_before": hp_before, "hp_after": hp_after,
            })
            clear_all_injuries(bot, user_id)
            changed = True
        elif hp_after != hp_before or wallet.get(user_id) != snapshot:
            changed = True

    return {"deaths": deaths, "changed": changed}


# =================================================================
# CHỮA TRỊ — mỗi thủ thuật CHỈ chữa đúng loại nó cover (data/injury_status.py::TREATMENTS).
# =================================================================
def _cure_progress_decay(bot, user_id: int, injury_key: str, entry: dict, now: float) -> None:
    """Tiến độ liệu trình (entry["cure_progress"]) tụt dần nếu bỏ mặc quá
    `decay_grace_seconds` sau buổi chữa gần nhất — tính lazily theo giờ thật, idempotent
    (mốc `decay_at` đánh dấu phần đã tụt, không tính trùng khi đọc nhiều lần)."""
    progress = entry.get("cure_progress", 0.0)
    if progress <= 0:
        return
    info = INJURY_TYPES.get(injury_key) or {}
    treatment = get_treatment(info.get("treatment_key") or "") or {}
    cfg = treatment.get("progressive")
    if not cfg:
        return
    start = max(entry.get("last_treated_at", 0.0) + cfg["decay_grace_seconds"], entry.get("decay_at", 0.0))
    if now <= start:
        return
    entry["cure_progress"] = max(0.0, progress - (now - start) / 3600.0 * cfg["decay_per_hour"])
    entry["decay_at"] = now


def treatment_incurable_for(treatment: dict | None, severity: str) -> bool:
    """True nếu `treatment` KHÔNG chữa nổi thương tổn đang ở mức `severity` — BỆNH NAN Y.
    2 kiểu khai báo trong data/injury_status.py::TREATMENTS:
        "incurable": True                   — thủ thuật này vô dụng với MỌI mức (VD Hoá Đá).
        "incurable_from_severity": "moderate" — chỉ chữa được TRƯỚC mức đó (VD Ma Thạch: hết thuốc
                                              từ khi "bắt đầu kết tinh" = mức Vừa)."""
    if not treatment:
        return False
    if treatment.get("incurable"):
        return True
    min_sev = treatment.get("incurable_from_severity")
    if min_sev in SEVERITY_ORDER and severity in SEVERITY_ORDER:
        return SEVERITY_ORDER.index(severity) >= SEVERITY_ORDER.index(min_sev)
    return False


def is_incurable(injury_key: str, severity: str) -> bool:
    """True nếu thương tổn `injury_key` đang ở `severity` đã là bệnh nan y (thủ thuật chuyên
    trị của nó không còn chữa nổi) — dùng để hiển thị ở cogs/injury_clinic.py."""
    info = INJURY_TYPES.get(injury_key) or {}
    return treatment_incurable_for(get_treatment(info.get("treatment_key") or ""), severity)


def treat_injury(bot, user_id: int, treatment_key: str) -> dict:
    """Bác Sĩ áp dụng 1 thủ thuật cho `user_id` — trả về:
        {"ok": False, "reason": "invalid_treatment"}
        {"ok": False, "reason": "nothing_to_treat"} — không có thương tổn nào khớp.
        {"ok": True, "cured": [(key, severity)], "failed": [(key, severity)],
         "progressed": [{"injury_key","severity","gained","progress","target"}],
         "cooldown": [{"injury_key","remaining"}],
         "incurable": [(key, severity)]}  — bệnh nan y: thủ thuật KHÔNG roll, KHÔNG tốn lượt,
         xem treatment_incurable_for().
    Thủ thuật THƯỜNG: mỗi thương tổn khớp roll RIÊNG theo success_chance_by_severity, trúng
    là khỏi ngay. Thủ thuật LIỆU TRÌNH (có "progressive" trong data, VD Bệnh Ma Thạch): mỗi
    buổi thành công chỉ CỘNG TIẾN ĐỘ, đủ `target` mới khỏi; có hồi chiêu giữa 2 buổi
    ("cooldown"); buổi trượt vẫn tính là đã dùng lượt. Thủ thuật có "leaves" thì khi chữa
    xong sẽ để lại 1 bệnh nhẹ hơn (VD Hoá Đá -> Ma Thạch nặng)."""
    treatment = get_treatment(treatment_key)
    if treatment is None:
        return {"ok": False, "reason": "invalid_treatment"}

    injuries = get_active_injuries(bot, user_id)
    target_keys = [k for k in treatment["cures"] if k in injuries]
    if not target_keys:
        return {"ok": False, "reason": "nothing_to_treat"}

    store = _entries(bot, user_id)
    cfg = treatment.get("progressive")
    now = time.time()
    cured: list[tuple[str, str]] = []
    failed: list[tuple[str, str]] = []
    progressed: list[dict] = []
    cooldown: list[dict] = []
    incurable: list[tuple[str, str]] = []

    for key in target_keys:
        entry = store[key]
        severity = entry.get("severity", "mild")
        if treatment_incurable_for(treatment, severity):
            incurable.append((key, severity))  # ☠️ bệnh nan y — bỏ qua, không roll, không đụng entry.
            continue
        chance = treatment["success_chance_by_severity"].get(severity, 0.5)

        if cfg:
            _cure_progress_decay(bot, user_id, key, entry, now)
            remaining = cfg["cooldown_seconds"] - (now - entry.get("last_treated_at", 0.0))
            if remaining > 0:
                cooldown.append({"injury_key": key, "remaining": int(remaining) + 1})
                continue
            entry["last_treated_at"] = now  # buổi này đã dùng, dù thành hay bại.
            if random.random() < chance:
                gained = random.randint(cfg["gain_min"], cfg["gain_max"])
                entry["cure_progress"] = min(cfg["target"], entry.get("cure_progress", 0.0) + gained)
                entry["ticks_survived"] = max(0, entry.get("ticks_survived", 0) - cfg.get("ticks_relief", 0))
                if entry["cure_progress"] >= cfg["target"]:
                    store.pop(key, None)
                    cured.append((key, severity))
                else:
                    progressed.append({
                        "injury_key": key, "severity": severity, "gained": gained,
                        "progress": round(entry["cure_progress"]), "target": cfg["target"],
                    })
            else:
                failed.append((key, severity))
            continue

        if random.random() < chance:
            store.pop(key, None)
            cured.append((key, severity))
        else:
            failed.append((key, severity))

    leaves = treatment.get("leaves")
    if leaves and cured:
        apply_injury(bot, user_id, leaves[0], leaves[1])

    return {
        "ok": True, "cured": cured, "failed": failed, "progressed": progressed,
        "cooldown": cooldown, "incurable": incurable,
    }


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
        if treatment_incurable_for(treatment, entry["severity"]):
            lines.append(
                f"{injury_display_name(key)} ({sev_label}) — ☠️ bệnh nan y, chỉ giải độc Thần cấp cứu được"
            )
        else:
            lines.append(
                f"{injury_display_name(key)} ({sev_label}) — cần: {treatment['display_name']}"
            )
    return lines


def injury_event_line(event: dict | None, target_mention: str) -> str | None:
    """1 dòng cảnh báo cho ĐÚNG 1 injury_event VỪA gắn mới/nâng severity (dict
    {"injury_key": str, "severity": str}, do roll_injury_from_damage()/
    roll_skill_injury() trả về) — dùng ở cogs/personal_skills.py::
    _combat_result_embed()/_combat_result_embed_aoe() để build dòng kiểu
    "@Alice dính 🩸 Chảy Máu (🟠 Vừa)! Cần: 🩹 Ép Chặt Cầm Máu." (Cog tự thêm tiền tố
    "⚠️ " phía trước, hàm này KHÔNG tự thêm).

    Trả về None nếu `event` là None (không có gì mới) — nơi gọi lọc bằng
    `if injury_line:` mà KHÔNG cần tự kiểm tra None trước khi gọi hàm này, an toàn để
    gọi vô điều kiện cho MỌI phần tử trong list injury_events (kể cả các None xen kẽ
    của những hit không để lại thương tổn gì)."""
    if event is None:
        return None
    from data.injury_status import (
        injury_display_name, SEVERITY_DISPLAY, get_treatment, treatment_key_for_injury,
    )
    injury_key = event.get("injury_key")
    severity = event.get("severity")
    name = injury_display_name(injury_key)
    sev_label = SEVERITY_DISPLAY.get(severity, severity)
    treatment_key = treatment_key_for_injury(injury_key)
    treatment = get_treatment(treatment_key) if treatment_key else None
    treat_text = f" Cần: {treatment['display_name']}." if treatment else ""
    return f"{target_mention} dính {name} ({sev_label})!{treat_text}"


# =================================================================
# ⚔️ HIỆU ỨNG COMBAT THẬT (MỚI) — hiện CHỈ "chan_dong_nao" (Chấn Động Não) khai
# "combat_by_severity" trong data/injury_status.py; mọi thương tổn khác KHÔNG có field
# này -> không góp gì vào 2 hàm dưới đây (trung tính tuyệt đối).
#
# ⚠️ CHƯA WIRE vào core/personal_skill_duel.py — module này CHỈ cấp sẵn hàm tính, y
# hệt cách roll_injury_from_damage()/treat_injury() lúc mới thêm còn đợi bước wiring
# riêng. Muốn có tác dụng THẬT trong combat, nơi tính sát thương/né tránh của Đấu Ma
# Pháp cần tự gọi và áp dụng — làm TƯƠNG TỰ 4 điểm core/vitals_warning.py::
# combat_modifiers() đã được wire vào:
#     - core/equipment.py::apply_weapon_bonus()              -> nhân vào damage_multiplier()
#     - core/personal_skill_duel.py::_resolve_incoming()       -> cộng vào evade_penalty()
#       (áp cho NGƯỜI BỊ ĐÁNH, không phải người đánh — Chấn Động Não làm người CÓ nó dễ
#       bị trúng đòn hơn LẪN tự đánh trúng kém hơn, nên injury_evade_penalty() nên cộng
#       vào công thức né của CHÍNH người mang thương tổn, còn injury_damage_multiplier()
#       nhân vào sát thương HỌ GÂY RA, không phải sát thương họ NHẬN VÀO).
#     - core/babel_tower.py::resolve_monster_hit_on_player()   -> cộng vào evade_penalty()
#     - core/field_position.py::move_budget_this_turn()        -> KHÔNG áp dụng (Chấn
#       Động Não không có "move_mult" trong data, chỉ 2 field damage_mult/evade_penalty).
#
# ⚠️ TRÙNG TÊN HÀM với core/vitals_warning.py (combat_modifiers/damage_multiplier/
# evade_penalty). Nếu wiring cả 2 module vào CÙNG 1 file combat, PHẢI import có alias
# (VD `from core import injury_status as injury_vitals`) hoặc gọi qua tên module đầy
# đủ (`injury_status.combat_modifiers(...)` thay vì `from core.injury_status import
# combat_modifiers`) — import sau sẽ ÂM THẦM ghi đè import trước cùng tên, tạo bug khó
# phát hiện (1 trong 2 hệ hiệu ứng combat sẽ bị "biến mất" khỏi tính toán mà không có
# lỗi/crash nào báo hiệu). 2 hệ hiệu ứng (Vitals + Injury) PHẢI cộng/nhân RIÊNG rồi mới
# gộp vào công thức cuối cùng, KHÔNG gọi chồng lên nhau qua 1 tên biến dùng chung.
# =================================================================
_INJURY_COMBAT_NEUTRAL = {"damage_mult": 1.0, "evade_penalty": 0.0}
INJURY_COMBAT_LIMITS = {"damage_mult_min": 0.5, "evade_penalty_max": 0.4}


def combat_modifiers(bot, user_id: int) -> dict:
    """{"damage_mult": float, "evade_penalty": float} — gộp hiệu ứng combat của MỌI
    thương tổn `user_id` đang có (mỗi thương tổn tra "combat_by_severity"[severity]
    của CHÍNH NÓ trong data/injury_status.py::INJURY_TYPES nếu có khai báo — đa số
    KHÔNG có, hiện chỉ "chan_dong_nao"), nhân dồn damage_mult, cộng dồn evade_penalty,
    rồi kẹp theo INJURY_COMBAT_LIMITS. Trung tính (1.0/0.0) nếu không có thương tổn
    nào mang hiệu ứng combat, hoặc có lỗi bất kỳ khi đọc state (KHÔNG BAO GIỜ raise, an
    toàn để gọi vô điều kiện trước mỗi đòn — cùng nguyên tắc phòng thủ với
    core/vitals_warning.py::combat_modifiers())."""
    mods = dict(_INJURY_COMBAT_NEUTRAL)
    try:
        injuries = get_active_injuries(bot, user_id)
        for key, entry in injuries.items():
            info = INJURY_TYPES.get(key)
            if info is None:
                continue
            by_severity = info.get("combat_by_severity") or {}
            effect = by_severity.get(entry.get("severity", "mild")) or {}
            mods["damage_mult"] *= effect.get("damage_mult", 1.0)
            mods["evade_penalty"] += effect.get("evade_penalty", 0.0)
    except Exception:
        return dict(_INJURY_COMBAT_NEUTRAL)
    mods["damage_mult"] = max(INJURY_COMBAT_LIMITS["damage_mult_min"], mods["damage_mult"])
    mods["evade_penalty"] = min(INJURY_COMBAT_LIMITS["evade_penalty_max"], mods["evade_penalty"])
    return mods


def injury_damage_multiplier(bot, user_id: int) -> float:
    """Hệ số nhân vào SÁT THƯƠNG GÂY RA của `user_id` (áp cho người ĐANG mang thương
    tổn, KHÔNG phải mục tiêu họ đánh) — 1.0 nếu không có thương tổn nào ảnh hưởng."""
    return combat_modifiers(bot, user_id)["damage_mult"]


def injury_evade_penalty(bot, user_id: int) -> float:
    """Điểm % TRỪ vào cơ hội NÉ của `user_id` (cộng vào công thức né hiện có, cùng đơn
    vị điểm % như core/vitals_warning.py::evade_penalty()) — 0.0 nếu không có thương
    tổn nào ảnh hưởng."""
    return combat_modifiers(bot, user_id)["evade_penalty"]


# =================================================================
# 🔷 ẢNH HƯỞNG MANA (Bệnh Ma Thạch...) — đọc "mana_effects_by_severity" trong data.
# Hook ở core/user_level.py (hồi Mana + trần Mana). Đọc THẲNG state, KHÔNG tick DOT
# (tránh gọi đệ quy khi user_level được gọi từ trong luồng tick), KHÔNG BAO GIỜ raise.
# =================================================================
def mana_modifiers(bot, user_id: int) -> dict:
    """{"regen_mult": float, "cap_mult": float} — 1.0/1.0 = trung tính."""
    mods = {"regen_mult": 1.0, "cap_mult": 1.0}
    try:
        for key, entry in _wallet(bot).get(user_id, {}).items():
            effect = ((INJURY_TYPES.get(key) or {}).get("mana_effects_by_severity") or {}).get(entry.get("severity"))
            if not effect:
                continue
            mods["regen_mult"] *= effect.get("regen_mult", 1.0)
            mods["cap_mult"] = min(mods["cap_mult"], effect.get("cap_mult", 1.0))
    except Exception:
        return {"regen_mult": 1.0, "cap_mult": 1.0}
    return mods
