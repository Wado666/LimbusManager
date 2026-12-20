"""core/vitals_warning.py

Logic THUẦN (KHÔNG import discord) cho hệ Cảnh Báo Thể Trạng — xác định người chơi đang
ở trạng thái nào (Sinh Mệnh Tuần / Đói / Khát / thanh tích tụ Ma Lực / Bệnh Ma Thạch),
roll theo tần suất từng trạng thái, và chọn ảnh xoay vòng riêng cho từng trạng thái.
Data (lời báo, ảnh, ngưỡng) ở data/vitals_warnings.py; cogs/vitals_warning.py lo phần
gửi embed.

⚠️ Module này CHỈ ĐỌC state (economy.get_hardcore_hp / hunger.get_state / hệ Ma Thạch)
— không sửa gì ở ví/Đói/Khát/Sinh Mệnh Tuần/thanh tích tụ của ai cả.

===================================================================
⚠️ ADAPTER — CÁC HÀM DƯỚI ĐÂY LÀ ĐIỂM NỐI VỚI HỆ NẤU ĂN/BỆNH MA THẠCH (core/cooking.py):
===================================================================
    1. _safe_incubation_stage() — gọi `core.cooking.incubation_stage(bot, user_id)`:
       giai đoạn Ủ BỆNH hiện tại -> "taint_warn" | "taint_critical" | None. Đây chính là
       2 state "cảnh báo sớm" — chúng đi theo ĐỒNG HỒ Ủ BỆNH (đếm bằng ngày server,
       core/game_time.py), KHÔNG còn đọc thanh tích tụ nữa.
    2. _safe_disease_severity() — gọi `core.cooking.get_disease_severity(bot, user_id)`,
       trả về "nhe"|"vua"|"nang"|"da"|None (hàm này ĐÃ được thêm vào core/cooking.py; trước
       đó adapter gọi 1 hàm không tồn tại nên luôn nhận None và 4 state "mathach_*" không
       bao giờ hiện). Gọi hàm này cũng là lúc ủ bệnh đủ giờ tự PHÁT BỆNH.
    3. _safe_is_pregnant() — gọi `core.cooking.is_pregnant(bot, user_id)` (đã có sẵn,
       dùng ở `!nhiem_ma_thach`/`!mang_thai`), chỉ để tăng "chance" hiển thị cảnh báo
       Ma Thạch cho người đang mang thai (dễ tổn thương hơn — data/recipes.py::
       VULN_PREGNANT), KHÔNG bắt buộc, lỗi thì coi như không mang thai.
    4. _safe_worst_injury_severity() — gọi `core.injury_status.get_active_injuries(bot,
       user_id)` (Tình Trạng Thương Tổn Đấu Ma Pháp, đã có sẵn) — chỉ cần severity
       CAO NHẤT đang hoạt động, KHÔNG cần biết tên injury_key cụ thể.
Cả 4 đều try/except nuốt gọn — 1 lỗi đọc trạng thái Ma Thạch KHÔNG được làm hỏng lệnh
gốc của người chơi.
"""
import random
from collections import deque

from core import economy
from core import hunger
from data.vitals_warnings import (
    VITALS_WARNINGS, HP_TIER_THRESHOLDS, COMBAT_LIMITS,
    DISEASE_SEVERITY_TO_STATE, INJURY_SEVERITY_TO_STATE,
)

# Thứ tự NẶNG -> NHẸ để chọn severity thương tổn CAO NHẤT khi 1 người dính nhiều
# thương tổn cùng lúc — khớp đúng data/injury_status.py::SEVERITY_ORDER (nhẹ->nặng),
# đảo ngược lại ở đây để duyệt từ nặng nhất trước.
_INJURY_SEVERITY_RANK = ["severe", "moderate", "mild"]

# Thương tổn thuộc hệ Bệnh Ma Thạch (data/injury_status.py) — có state "mathach_*" riêng.
_MANA_DISEASE_KEYS = frozenset({"mana_petrification", "mana_calcification"})

# Túi bốc thăm ảnh RIÊNG theo từng state_key (trong bộ nhớ, không persist — restart bot
# chỉ đơn giản là xáo lại túi, không mất gì).
_image_bags: dict[str, deque] = {}
_last_image: dict[str, str] = {}

# Mang thai nhân thêm vào "chance" hiển thị của CÁC STATE MA THẠCH ("taint_*"/
# "mathach_*") — KHÔNG đổi ngưỡng/severity thật, chỉ khiến cảnh báo hiện thường xuyên
# hơn cho người dễ tổn thương nhất, đúng tinh thần VULN_PREGNANT (data/recipes.py).
PREGNANT_CHANCE_MULT = 1.5


# =================================================================
# ADAPTER — xem docstring đầu file.
# =================================================================
def _safe_incubation_stage(bot, user_id: int) -> str | None:
    try:
        from core import cooking
        return cooking.incubation_stage(bot, user_id)
    except Exception:
        return None


def _safe_disease_severity(bot, user_id: int) -> str | None:
    try:
        from core import cooking
        return cooking.get_disease_severity(bot, user_id)
    except Exception:
        return None


def _safe_is_pregnant(bot, user_id: int) -> bool:
    try:
        from core import cooking
        return bool(cooking.is_pregnant(bot, user_id))
    except Exception:
        return False


def _safe_worst_injury_severity(bot, user_id: int) -> str | None:
    """Severity CAO NHẤT đang hoạt động trong core/injury_status.py::get_active_injuries()
    — None nếu không có thương tổn nào (hoặc lỗi đọc). Không cần biết TÊN injury_key cụ
    thể, chỉ cần severity nặng nhất để chọn đúng state cảnh báo (xem
    INJURY_SEVERITY_TO_STATE, data/vitals_warnings.py)."""
    try:
        from core import injury_status
        active = injury_status.get_active_injuries(bot, user_id)
        # Bệnh Ma Thạch đã có state "mathach_*" riêng (xem current_states()) — loại khỏi đây,
        # nếu không sẽ vừa báo trùng vừa nhận lời "vết thương từ trận đấu" sai ngữ cảnh.
        active = {k: v for k, v in active.items() if k not in _MANA_DISEASE_KEYS}
        if not active:
            return None
        severities = {entry.get("severity") for entry in active.values()}
        for rank in _INJURY_SEVERITY_RANK:
            if rank in severities:
                return rank
        return None
    except Exception:
        return None


def current_states(bot, user_id: int) -> list[str]:
    """Danh sách state_key người chơi ĐANG ở (chưa roll tần suất). Tối đa 1 trạng thái
    HP + 1 Đói + 1 Khát + 1 Ma Thạch. Sinh Mệnh Tuần <= 0 (đã chết/bị khoá) KHÔNG tính
    — người chết đã có cơ chế khoá riêng (core/hardcore_roles.py).

    Ma Thạch: nếu ĐANG mắc bệnh thật (_safe_disease_severity() khác None) -> CHỈ thêm
    ĐÚNG 1 state "mathach_*" tương ứng. Nếu CHƯA bệnh nhưng đang Ủ BỆNH -> thêm state
    "taint_warn"/"taint_critical" theo giai đoạn ủ (nửa đầu thời gian ủ là giai đoạn im
    lặng: không state nào). Thanh tích tụ Ma Lực KHÔNG còn tự sinh cảnh báo."""
    states: list[str] = []

    hp = economy.get_hardcore_hp(bot, user_id)
    cap = economy.hardcore_hp_cap(bot, user_id)
    if cap > 0 and hp > 0:
        ratio = hp / cap
        for key, limit in HP_TIER_THRESHOLDS:  # thấp -> cao, khớp cái đầu tiên là dừng
            if ratio <= limit:
                states.append(key)
                break

    hunger_now, thirst_now = hunger.get_state(bot, user_id)
    for prefix, value in (("hunger", hunger_now), ("thirst", thirst_now)):
        if value <= hunger.CRITICAL_THRESHOLD:
            states.append(f"{prefix}_critical")
        elif value <= hunger.WARN_THRESHOLD:
            states.append(f"{prefix}_warn")

    severity = _safe_disease_severity(bot, user_id)
    if severity is not None:
        state_key = DISEASE_SEVERITY_TO_STATE.get(severity)
        if state_key:
            states.append(state_key)
    else:
        incubation_state = _safe_incubation_stage(bot, user_id)
        if incubation_state:
            states.append(incubation_state)

    # 🩸 Tình Trạng Thương Tổn (Đấu Ma Pháp, core/injury_status.py) — ĐỘC LẬP với Ma
    # Thạch ở trên (2 hệ khác nhau), nên KHÔNG loại trừ lẫn nhau — 1 người có thể vừa
    # bệnh Ma Thạch vừa dính thương tổn combat, cả 2 state cùng lọt vào `states`.
    worst_injury = _safe_worst_injury_severity(bot, user_id)
    if worst_injury is not None:
        injury_state_key = INJURY_SEVERITY_TO_STATE.get(worst_injury)
        if injury_state_key:
            states.append(injury_state_key)

    return states


def roll_warnings(bot, user_id: int) -> list[str]:
    """Các state_key TRÚNG lần này (đã roll theo `chance` của từng trạng thái), sắp theo
    priority tăng dần (nghiêm trọng nhất đứng đầu). Rỗng = lần này không hiện gì.

    Riêng state Ma Thạch ("taint_*"/"mathach_*"): nhân thêm PREGNANT_CHANCE_MULT vào
    "chance" nếu người chơi đang mang thai (_safe_is_pregnant())."""
    pregnant_mult = PREGNANT_CHANCE_MULT if _safe_is_pregnant(bot, user_id) else 1.0
    hits = []
    for key in current_states(bot, user_id):
        chance = VITALS_WARNINGS[key]["chance"]
        if key.startswith("taint_") or key.startswith("mathach_"):
            chance = min(1.0, chance * pregnant_mult)
        if random.random() < chance:
            hits.append(key)
    hits.sort(key=lambda k: VITALS_WARNINGS[k]["priority"])
    return hits


def pick_line(state_key: str) -> str:
    return random.choice(VITALS_WARNINGS[state_key]["lines"])


def pick_image(state_key: str) -> str | None:
    """Ảnh kế tiếp trong kho RIÊNG của `state_key` — xoay vòng ngẫu nhiên kiểu túi bốc
    thăm (dùng hết cả kho rồi mới xáo lại; lượt đầu túi mới không trùng ảnh vừa hiện).
    None nếu kho ảnh của trạng thái đó còn trống."""
    pool = VITALS_WARNINGS[state_key]["images"]
    if not pool:
        return None

    bag = _image_bags.get(state_key)
    if not bag:
        items = list(pool)
        random.shuffle(items)
        if len(items) > 1 and items[0] == _last_image.get(state_key):
            items[0], items[-1] = items[-1], items[0]
        bag = deque(items)
        _image_bags[state_key] = bag

    url = bag.popleft()
    _last_image[state_key] = url
    return url


# =================================================================
# ⚔️ HIỆU ỨNG THẬT TRONG ĐẤU MA PHÁP — cùng nguồn trạng thái với embed cảnh báo ở trên.
# Áp DỤNG LIÊN TỤC khi đang ở trạng thái đó (không roll "chance"). 4 nơi gọi:
#   - core/equipment.py::apply_weapon_bonus()          -> damage_multiplier()
#   - core/personal_skill_duel.py::_resolve_incoming()  -> evade_penalty() (người bị đánh)
#   - core/babel_tower.py::resolve_monster_hit_on_player() -> evade_penalty()
#   - core/field_position.py::move_budget_this_turn()   -> move_multiplier() qua
#     field_state["vitals_move_mult"], do sync_move_penalty() gắn TRƯỚC mỗi lệnh.
# 🆕 mana_regen_multiplier()/mana_cap_multiplier() — CHƯA wiring vào core/user_level.py
# (giống ghi chú "CHƯA WIRE VÀO CHIẾN ĐẤU THẬT" ở core/house_of_spiders.py::
# consume_shield()) — sẵn logic, chỉ cần core/user_level.py gọi khi cần.
# ⚠️ Mọi hàm ở đây KHÔNG BAO GIỜ raise — lỗi bất kỳ đều rơi về "trung tính" (không debuff),
# để 1 lỗi đọc trạng thái không thể làm hỏng đòn đánh/di chuyển/hồi Mana của ai.
# =================================================================
_NEUTRAL = {
    "damage_mult": 1.0, "evade_penalty": 0.0, "move_mult": 1.0,
    "mana_regen_mult": 1.0, "mana_cap_mult": 1.0,
}


def combat_modifiers(bot, user_id: int) -> dict:
    """{"damage_mult", "evade_penalty", "move_mult", "mana_regen_mult", "mana_cap_mult"}
    — gộp hiệu ứng combat của MỌI trạng thái `user_id` đang ở (nhân với
    damage/move/mana, cộng với evade), rồi kẹp theo COMBAT_LIMITS. Trung tính
    (1.0/0.0/1.0/1.0/1.0) nếu khoẻ mạnh hoặc lỗi."""
    mods = dict(_NEUTRAL)
    try:
        for key in current_states(bot, user_id):
            effect = VITALS_WARNINGS[key].get("combat") or {}
            mods["damage_mult"] *= effect.get("damage_mult", 1.0)
            mods["evade_penalty"] += effect.get("evade_penalty", 0.0)
            mods["move_mult"] *= effect.get("move_mult", 1.0)
            mods["mana_regen_mult"] *= effect.get("mana_regen_mult", 1.0)
            mods["mana_cap_mult"] *= effect.get("mana_cap_mult", 1.0)
    except Exception:
        return dict(_NEUTRAL)
    mods["damage_mult"] = max(COMBAT_LIMITS["damage_mult_min"], mods["damage_mult"])
    mods["evade_penalty"] = min(COMBAT_LIMITS["evade_penalty_max"], mods["evade_penalty"])
    mods["move_mult"] = max(COMBAT_LIMITS["move_mult_min"], mods["move_mult"])
    mods["mana_regen_mult"] = max(COMBAT_LIMITS["mana_regen_mult_min"], mods["mana_regen_mult"])
    mods["mana_cap_mult"] = max(COMBAT_LIMITS["mana_cap_mult_min"], mods["mana_cap_mult"])
    return mods


def damage_multiplier(bot, user_id: int) -> float:
    return combat_modifiers(bot, user_id)["damage_mult"]


def evade_penalty(bot, user_id: int) -> float:
    return combat_modifiers(bot, user_id)["evade_penalty"]


def move_multiplier(bot, user_id: int) -> float:
    return combat_modifiers(bot, user_id)["move_mult"]


def mana_regen_multiplier(bot, user_id: int) -> float:
    """Hệ số nhân vào tốc độ hồi Mana tự nhiên — 1.0 nếu khoẻ, thấp dần theo mức Bệnh
    Ma Thạch, 0.0 ở mức Hoá Đá (chặn đứng hồi Mana). CHƯA wiring vào
    core/user_level.py — xem ghi chú ở trên."""
    return combat_modifiers(bot, user_id)["mana_regen_mult"]


def mana_cap_multiplier(bot, user_id: int) -> float:
    """Hệ số nhân vào TRẦN Mana — 1.0 nếu khoẻ, kẹp sàn COMBAT_LIMITS["mana_cap_mult_min"]
    (30% trần gốc) ở mức Hoá Đá. CHƯA wiring vào core/user_level.py — xem ghi chú ở trên."""
    return combat_modifiers(bot, user_id)["mana_cap_mult"]


def is_stoned(bot, user_id: int) -> bool:
    """True nếu đang ở mức Bệnh Ma Thạch nặng nhất (Hoá Đá, "hp_drain": True) — dùng để
    hook thêm hiệu ứng bào máu thật ở hệ Bệnh Ma Thạch nếu module đó cần biết qua đây
    thay vì tự đọc lại severity. An toàn trả False nếu lỗi."""
    try:
        return "mathach_da" in current_states(bot, user_id)
    except Exception:
        return False


def sync_move_penalty(bot, user_id: int) -> None:
    """Gắn/gỡ field_state["vitals_move_mult"] cho vị trí của `user_id` (Đấu Ma Pháp +
    Tháp Zenith dùng bot.personal_field_positions, Hội Mạo Hiểm Giả dùng
    bot.guildhall_positions). Cần vì core/field_position.py::move_budget_this_turn()
    chỉ nhận field_state chứ không biết user_id — gọi hàm này TRƯỚC mỗi lệnh (cog làm
    qua global check). Key này chỉ là giá trị tạm, storage.py nạp lại sẽ bỏ qua."""
    try:
        mult = combat_modifiers(bot, user_id)["move_mult"]
        for attr in ("personal_field_positions", "guildhall_positions"):
            state = getattr(bot, attr, {}).get(user_id)
            if state is None:
                continue
            if mult < 1.0:
                state["vitals_move_mult"] = round(mult, 3)
            else:
                state.pop("vitals_move_mult", None)
    except Exception:
        pass


def combat_effect_text(bot, user_id: int) -> str:
    """1 dòng mô tả hiệu ứng combat/Mana đang dính (dùng ở embed cảnh báo) — rỗng nếu
    không có. Gộp cả 5 hệ số của combat_modifiers() + dòng riêng cho Hoá Đá
    (is_stoned(), không nằm trong mods vì "hp_drain" là cờ bool, không phải hệ số)."""
    mods = combat_modifiers(bot, user_id)
    parts = []
    if mods["damage_mult"] < 1.0:
        parts.append(f"⚔️ Sát thương gây ra −{round((1 - mods['damage_mult']) * 100)}%")
    if mods["evade_penalty"] > 0:
        parts.append(f"🌀 Cơ hội Né −{round(mods['evade_penalty'] * 100)} điểm %")
    if mods["move_mult"] < 1.0:
        parts.append(f"🦶 Tốc độ di chuyển −{round((1 - mods['move_mult']) * 100)}%")
    if mods["mana_regen_mult"] < 1.0:
        parts.append(f"🔷 Hồi Mana −{round((1 - mods['mana_regen_mult']) * 100)}%")
    if mods["mana_cap_mult"] < 1.0:
        parts.append(f"📉 Trần Mana −{round((1 - mods['mana_cap_mult']) * 100)}%")
    if is_stoned(bot, user_id):
        parts.append("🩸 Đang bào Sinh Mệnh Tuần nhanh")
    return " · ".join(parts)
