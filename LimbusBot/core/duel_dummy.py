"""core/duel_dummy.py

"Ma Nộm Luyện Tập" (Training Dummy) — đứng ở ĐÚNG ô "🎯 Bia Tập" trong bản đồ
"hoi_mao_hiem_san_tap" (🏋️ Sân Tập / Phòng Huấn Luyện, Hội Mạo Hiểm Giả — xem
data/channel_maps.py::DUMMY_ZONE_LABEL) để `!atk`/`!kynang` (cogs/personal_skills.py)
KHÔNG @mention ai vẫn có mục tiêu để luyện — thay vì bắt buộc phải tìm 1 đối thủ PvP
thật (hoặc tự đấm Babel Tower) chỉ để tập tay/lên Thông Thạo.

===================================================================
THIẾT KẾ — mirror ĐÚNG pattern "mục tiêu ephemeral" đã có sẵn cho quái Babel Tower
(core/babel_tower.py::resolve_player_hit_on_mob()/base_percent_for_skill()):
===================================================================
    1. Ma Nộm có 1 kho HP RIÊNG, CỐ ĐỊNH 100 (DUMMY_MAX_HP) — KHÔNG đụng
       core/economy.py (Sinh Mệnh Tuần thật), KHÔNG scale theo Level như trần Sinh
       Mệnh Tuần thật của người chơi (đúng yêu cầu "nó chỉ có 100 máu thôi").
    2. RIÊNG theo TỪNG người (`bot.duel_dummy_state: dict[user_id, dict]`) — nhiều
       người luyện cùng lúc ở Sân Tập không đụng máu của nhau.
    3. Nhận dame trừ thẳng vào HP đó, tính công thức Y HỆT PvP thật
       (core/personal_skill_duel.py::ATTACK_BASE_PERCENT/DAMAGE_VARIANCE/
       FOCUS_DAMAGE_BONUS cho !atk, base_percent_for_skill()/Mana/Thông Thạo cho
       !kynang) — CHỈ khác ở chỗ Ma Nộm KHÔNG có Block/Evade/Khiên/Golem/Phản Đòn
       (đứng yên chịu đòn hoàn toàn, không "phòng thủ" gì), nên bỏ hẳn phần thủ của
       _resolve_incoming() thay vì tái dùng nguyên hàm đó.
    4. Sau DUMMY_REGEN_DELAY_SECONDS giây KHÔNG ăn thêm đòn nào -> tự hồi ĐẦY 100%
       (tính LAZY theo epoch time, giống core/hunger.py::_apply_decay(), KHÔNG cần
       task loop riêng cho state) — cogs/personal_skills.py TỰ lên lịch 1 task
       asyncio.sleep() riêng để gửi thêm 1 embed thông báo khi hồi xong (module này
       chỉ cung cấp state, không tự gửi Discord).
    5. `!kynang` lên Ma Nộm VẪN tốn Mana thật + cộng Thông Thạo/XP Level thật — đúng
       tinh thần "luyện thông thạo", không phải sandbox miễn phí vô hạn.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/babel_tower.py,
core/personal_skill_duel.py. cogs/personal_skills.py tự lo build embed + lên lịch
thông báo hồi máu.
"""
import random
import time

from core import personal_skill_duel as duel
from core import user_level
from core import equipment as eq  # 🎒 Trang Bị — xem ghi chú import ở personal_skill_duel.py
from data.personal_skills import PERSONAL_SKILLS, has_element

DUMMY_MAX_HP = 100
DUMMY_REGEN_DELAY_SECONDS = 5.0


# =================================================================
# STATE THÔ — dict[user_id, {"hp": int, "last_hit_at": float}]
# =================================================================
def _raw_state(bot) -> dict:
    if not hasattr(bot, "duel_dummy_state"):
        bot.duel_dummy_state = {}
    return bot.duel_dummy_state


def _get_or_init(bot, user_id: int) -> dict:
    state = _raw_state(bot)
    if user_id not in state:
        state[user_id] = {"hp": DUMMY_MAX_HP, "last_hit_at": 0.0}
    return state[user_id]


def _apply_regen(entry: dict) -> bool:
    """Hồi ĐẦY nếu đã đủ DUMMY_REGEN_DELAY_SECONDS kể từ đòn cuối VÀ hp chưa đầy —
    trả về True nếu VỪA hồi (để nơi gọi biết mà gửi embed thông báo), False nếu
    không có gì để hồi (đã đầy sẵn, hoặc chưa từng bị đánh, hoặc chưa đủ giờ)."""
    if entry["hp"] >= DUMMY_MAX_HP or entry["last_hit_at"] <= 0:
        return False
    if time.time() - entry["last_hit_at"] < DUMMY_REGEN_DELAY_SECONDS:
        return False
    entry["hp"] = DUMMY_MAX_HP
    entry["last_hit_at"] = 0.0
    return True


def get_dummy_status(bot, user_id: int) -> dict:
    """Đọc trạng thái hiện tại (TỰ áp dụng hồi máu nếu đã đủ giờ) — dùng cho `!bia_tap`
    (xem trạng thái) LẪN cho task hồi máu định kỳ tự kiểm tra lại. Trả về
    {"hp", "max_hp", "just_healed", "seconds_left": float | None (None nếu đã đầy hoặc
    chưa từng bị đánh — không có gì đang đếm ngược)}."""
    entry = _get_or_init(bot, user_id)
    just_healed = _apply_regen(entry)
    seconds_left = None
    if entry["hp"] < DUMMY_MAX_HP and entry["last_hit_at"] > 0:
        seconds_left = max(0.0, DUMMY_REGEN_DELAY_SECONDS - (time.time() - entry["last_hit_at"]))
    return {
        "hp": entry["hp"], "max_hp": DUMMY_MAX_HP,
        "just_healed": just_healed, "seconds_left": seconds_left,
    }


def reset_dummy(bot, user_id: int) -> None:
    """[Tiện ích/Admin] Đặt thẳng Ma Nộm của `user_id` về đầy máu ngay lập tức — dùng
    cho `!bia_tap_reset` nếu cần, KHÔNG bắt buộc phải có để tính năng chính hoạt động
    (Ma Nộm tự hồi sau 5s dù không gọi hàm này)."""
    _raw_state(bot)[user_id] = {"hp": DUMMY_MAX_HP, "last_hit_at": 0.0}


def _record_hit(bot, user_id: int, damage: int) -> dict:
    """Trừ THẲNG `damage` vào Ma Nộm của `user_id` (đã tự hồi trước đó nếu đủ giờ),
    cập nhật mốc giờ đòn cuối. Trả về {"hp_before","hp_after","destroyed"}."""
    entry = _get_or_init(bot, user_id)
    _apply_regen(entry)
    hp_before = entry["hp"]
    entry["hp"] = max(0, entry["hp"] - max(0, damage))
    entry["last_hit_at"] = time.time()
    return {"hp_before": hp_before, "hp_after": entry["hp"], "destroyed": entry["hp"] <= 0}


# =================================================================
# ⚔️ !atk lên Ma Nộm — mirror duel.do_attack(), CHỈ khác chỗ trừ HP (Ma Nộm thay vì
# economy), KHÔNG có Block/Evade/Khiên (Ma Nộm luôn "trúng 100%").
# =================================================================
def _qtt_charged_mult(bot, user_id: int) -> float:
    """⚡ Quang Tốc Trảm: hệ số Đánh Thường TỤ LỰC (QTT_BASIC_ATTACK_CHARGED_MULT) nếu đang cầm kiếm đã thức tỉnh QTT
    VÀ đủ mana (qtt_state cùng ngưỡng với lúc eq.apply_weapon_bonus trừ mana thật); ngược lại 1.0. CHỈ ĐỌC, không trừ mana.
    Import trễ chống vòng; mọi lỗi -> 1.0."""
    try:
        from core import sword_path as swp
        from core import weapon_skills as wskill
        from data import sword_path_stage4 as s4
        ck = wskill.equipped_weapon_class(bot, user_id)
        if not ck:
            return 1.0
        now, cap = user_level.get_mana(bot, user_id)
        return s4.QTT_BASIC_ATTACK_CHARGED_MULT if swp.qtt_state(bot, user_id, ck, now, cap)["active"] else 1.0
    except Exception:
        return 1.0


def resolve_attack_on_dummy(bot, user_id: int, rng: "random.Random | None" = None) -> dict:
    r = rng or random

    # 🗡️ PROC TRƯỜNG PHÁI (MỚI) — xem data/weapons.py::ATK_PROC_EFFECTS. Ma Nộm
    # KHÔNG có Thế Thủ/Né/Mù/DoT (chỉ đứng chịu đòn), nên CHỈ 2 loại proc có ý nghĩa
    # ÁP ĐÚNG BẢN CHẤT ở đây: "execute_low_hp" (đọc %HP ma nộm hiện tại) và
    # "chip_damage" (cộng thẳng). 4 loại còn lại ("pierce_block"/"stun_action"/
    # "blind_debuff"/"dot" — đều giả định mục tiêu có Thủ/Né/hành động riêng để phát
    # huy tác dụng, Ma Nộm không có gì trong số đó) quy đổi THÀNH 1 khoản chip damage
    # nhỏ tương đương (data/weapons.py::ATK_PROC_FALLBACK_CHIP_PERCENT), để lượt roll
    # trúng % không bị "phí" hoàn toàn mà vẫn không cần dựng thêm state riêng cho 1
    # con nộm gỗ đứng yên.
    proc = eq.roll_atk_proc(bot, user_id, r)
    atk_proc_name = None
    execute_bonus = 0.0
    if proc is not None:
        ptype = proc["type"]
        if ptype == "execute_low_hp":
            status_now = get_dummy_status(bot, user_id)
            if status_now["max_hp"] > 0 and (status_now["hp"] / status_now["max_hp"]) <= proc.get("threshold", 0.3):
                execute_bonus = proc.get("bonus", 0.0)
                atk_proc_name = "execute_low_hp"
        elif ptype == "chip_damage":
            atk_proc_name = "chip_damage"
        else:
            atk_proc_name = ptype  # hiển thị đúng loại gốc, dù xử lý bằng chip damage.

    focus_used = duel.consume_focus(bot, user_id)
    bonus_next = duel.consume_bonus_next_attack(bot, user_id)

    base_damage = duel.ATTACK_BASE_PERCENT * DUMMY_MAX_HP * (1 + execute_bonus)
    if focus_used:
        base_damage *= (1 + duel.FOCUS_DAMAGE_BONUS)
        base_damage *= _qtt_charged_mult(bot, user_id)   # ⚡ QTT: Đánh Thường tụ lực (khớp PvP/Tháp Zenith)
    if bonus_next:
        base_damage *= (1 + bonus_next)
    rolled = max(0.0, base_damage * (1 + r.uniform(-duel.DAMAGE_VARIANCE, duel.DAMAGE_VARIANCE)))
    # 🎒 VŨ KHÍ — dmg cố định CỘNG THẲNG, CÙNG công thức với PvP/Tháp Zenith (xem
    # core/equipment.py), để số liệu tập trên Ma Nộm phản ánh ĐÚNG sức mạnh thật khi
    # ra trận. `skill_data=None` -> đây là !atk (Đánh Thường) — MỌI vũ khí đều cộng.
    damage, weapon_info = eq.apply_weapon_bonus(bot, user_id, rolled, r, skill_data=None)

    if proc is not None and proc["type"] not in ("execute_low_hp",):
        from data.weapons import ATK_PROC_FALLBACK_CHIP_PERCENT
        chip_percent = proc.get("percent", ATK_PROC_FALLBACK_CHIP_PERCENT)
        damage += max(1, round(DUMMY_MAX_HP * chip_percent))

    hit = _record_hit(bot, user_id, damage)
    level_xp = user_level.add_personal_skill_xp(bot, user_id, "duel_attack")
    return {
        "action": "attack", "damage": damage, "focus_used": focus_used,
        "hp_before": hit["hp_before"], "hp_after": hit["hp_after"],
        "destroyed": hit["destroyed"], "max_hp": DUMMY_MAX_HP, "level_xp": level_xp,
        "weapon_name": weapon_info["weapon_name"], "weapon_crit": weapon_info["crit"],
        "weapon_multiplier": weapon_info["multiplier"], "weapon_flat_bonus": weapon_info["flat_bonus"],
        "weapon_mastery": duel.grant_weapon_mastery(bot, user_id),
        "atk_proc": atk_proc_name,
    }


# =================================================================
# 🔮 !kynang lên Ma Nộm — mirror NGUYÊN đoạn "babel_damage_mode" của
# cogs/personal_skills.py::kynang() (dùng base_percent_for_skill() + Mana thật + Thông
# Thạo thật), KHÔNG đụng gì tới Block/Evade/Ướt Sũng/Đóng Băng/DoT (Ma Nộm không có
# state phòng thủ/hiệu ứng bất lợi nào để gắn lên).
# =================================================================
def can_target_dummy_with_skill(skill_data: dict) -> bool:
    """True nếu Skill này có ý nghĩa nhắm Ma Nộm — cần có `dmg_base` THẬT (49 Skill
    Thuỷ hiện có) VÀ target_mode "single" HOẶC "aoe" (self/ally/team/Mê Hoặc không có
    ý nghĩa đánh 1 mục tiêu ephemeral đơn lẻ như thế này, vẫn bị loại). Cog tự gọi hàm
    này TRƯỚC khi rẽ nhánh dummy, y hệt cách nó đã tự tính `babel_damage_mode`.

    🆕 AOE ĐƯỢC PHÉP — Ma Nộm chỉ có ĐÚNG 1 mục tiêu (chính nó), nên 1 Skill diện rộng
    dùng lên nó không khác gì dùng lên 1 mục tiêu đơn: base_percent_for_skill() KHÔNG
    hề chia nhỏ theo số mục tiêu trúng AOE (mỗi mục tiêu ăn ĐỦ base_percent, xem
    core/personal_skill_duel.py::_compute_base_percent_v2() — không phụ thuộc
    target_mode), nên resolve_skill_on_dummy() xử lý AOE ĐÚNG NHƯ single, không cần
    sửa gì thêm ở đó. Trước bản này, Skill AOE (VD "Thủy Ma Pháp, Siêu cấp: Rồng Bay
    Khổng Lồ") KHÔNG luyện lên Ma Nộm được dù đang đứng ĐÚNG ô Bia Tập, dẫn tới thông
    báo lỗi sai lệch "cần !move tới đúng ô" (xem cogs/personal_skills.py::
    _in_training_dummy_thread_wrong_tile(), đã sửa kèm bản này)."""
    return skill_data.get("dmg_base") is not None and skill_data.get("target_mode", "single") in ("single", "aoe")


def resolve_skill_on_dummy(bot, user_id: int, skill_key: str, rng: "random.Random | None" = None) -> dict:
    """Trả {"ok": False, "reason": ...} theo ĐÚNG bộ reason của duel.cast_skill()
    ("unknown_skill", "not_enough_mana") cho Cog tái dùng y hệt message lỗi cũ, hoặc
    {"ok": True, "action": "kynang", "skill_name", "tier_display", "mana_cost",
    "mana_left", "proficiency", "level_xp", "damage", "hits", "hit_count", "hp_before",
    "hp_after", "destroyed", "max_hp"} khi thi triển thành công.

    "hits" — MỚI: list[int] số sát thương THỰC TẾ của TỪNG hit riêng lẻ (theo đúng thứ
    tự đã roll), để nơi gọi (cogs/personal_skills.py::_dummy_hit_embed()) hiện được
    breakdown "hit1 + hit2 + ... = tổng" thay vì chỉ 1 con số tổng gộp không rõ ràng.
    len(hits) == hit_count LUÔN đúng (trừ khi Ma Nộm gục giữa chừng — vòng lặp break
    sớm, "hits" khi đó ngắn hơn hit_count, đúng số đòn THẬT SỰ đã đánh)."""
    r = rng or random
    skill_data = PERSONAL_SKILLS.get(skill_key)
    if skill_data is None:
        return {"ok": False, "reason": "unknown_skill"}

    can_cast, cost, mana_now = duel.can_cast_skill(bot, user_id, skill_key, skill_data)
    if not can_cast:
        return {"ok": False, "reason": "not_enough_mana", "cost": cost, "mana_now": mana_now,
                "skill_name": skill_data["name"]}

    _spent_ok, mana_left = user_level.spend_mana(bot, user_id, cost)

    tier = duel.get_skill_tier(skill_data)
    cfg = duel.tier_config(tier)
    prof_before = duel.get_proficiency(bot, user_id, skill_key)
    base_percent = duel.base_percent_for_skill(skill_data, prof_before["level"])

    focus_used = duel.consume_focus(bot, user_id)
    if focus_used:
        base_percent *= (1 + duel.FOCUS_DAMAGE_BONUS)

    # ⚡ execute_low_hp — đọc % HP HIỆN TẠI của chính Ma Nộm (thay vì mob["hp"] như
    # bản Babel Tower), cùng công thức. multi_hit — chia đều thành N đòn nhỏ, MỖI đòn
    # tự roll biến thiên riêng (Ma Nộm không né/thủ nên không cần ignore_defense).
    effects = skill_data.get("special_effects") or []
    execute_eff = next((e for e in effects if e["type"] == "execute_low_hp"), None)
    if execute_eff is not None:
        status_now = get_dummy_status(bot, user_id)
        if status_now["max_hp"] > 0 and (status_now["hp"] / status_now["max_hp"]) <= execute_eff.get("threshold", 0.3):
            base_percent *= (1 + execute_eff.get("bonus", 0.0))

    multi_eff = next((e for e in effects if e["type"] == "multi_hit"), None)
    hit_count = multi_eff.get("hit_count", 1) if multi_eff else 1
    per_hit_percent = base_percent / max(1, hit_count)

    total_damage = 0
    per_hit_damages: list[int] = []  # 🆕 breakdown THẬT của từng hit — xem docstring hàm.
    hp_before_all = get_dummy_status(bot, user_id)["hp"]
    hp_after = hp_before_all
    destroyed = False
    weapon_info = None  # phòng trường hợp hit_count <= 0 (data lỗi) -> vòng lặp không chạy lần nào.
    for _ in range(hit_count):
        rolled = max(0.0, per_hit_percent * DUMMY_MAX_HP * (1 + r.uniform(-duel.DAMAGE_VARIANCE, duel.DAMAGE_VARIANCE)))
        # 🎒 VŨ KHÍ — áp cho TỪNG đòn nhỏ của multi_hit (mỗi đòn roll crit vũ khí
        # RIÊNG), khớp ĐÚNG cách core/personal_skill_duel.py::_resolve_incoming() xử lý
        # đòn phụ multi_hit trong PvP thật.
        # 🔒 skill_data=skill_data -> áp luật chặn Phép/Kiếm Kỹ (core/equipment.py):
        # 49 Skill Thuỷ hiện có đều CÓ "elements" -> CHỈ vũ khí Phép (staff/wand/
        # grimoire) mới cộng dmg cố định ở đây, vũ khí thường (kiếm/cung/búa...) sẽ
        # trả flat_bonus=0 đúng như khi !kynang trong PvP/Tháp Zenith thật.
        damage, weapon_info = eq.apply_weapon_bonus(bot, user_id, rolled, r, skill_data=skill_data)
        total_damage += damage
        per_hit_damages.append(damage)
        hit = _record_hit(bot, user_id, damage)
        hp_after = hit["hp_after"]
        if hit["destroyed"]:
            destroyed = True
            break  # Ma Nộm đã gục — N-1 đòn phụ còn lại (nếu multi_hit) không cần đánh tiếp.

    prof_result = duel.add_proficiency_exp(bot, user_id, skill_key, cfg["exp"])
    level_xp_result = user_level.add_personal_skill_xp(bot, user_id, "duel_cast")

    return {
        "ok": True, "action": "kynang", "skill_key": skill_key, "skill_name": skill_data["name"],
        "tier": tier, "tier_display": cfg["display"], "mana_cost": cost, "mana_left": mana_left,
        "focus_used": focus_used, "proficiency": prof_result, "level_xp": level_xp_result,
        "damage": total_damage, "hits": per_hit_damages, "hit_count": hit_count,
        "hp_before": hp_before_all, "hp_after": hp_after, "destroyed": destroyed, "max_hp": DUMMY_MAX_HP,
        "weapon_name": weapon_info["weapon_name"] if weapon_info else None,
        "weapon_multiplier": weapon_info["multiplier"] if weapon_info else 1.0,
        "weapon_flat_bonus": weapon_info["flat_bonus"] if weapon_info else 0,
        "weapon_mastery": duel.grant_weapon_mastery(bot, user_id),
    }

# =================================================================
# ⚔️ !kynang Skill VŨ KHÍ lên Ma Nộm — bản song song của resolve_skill_on_dummy()
# (Skill Thuỷ) cho hệ Skill Vũ Khí (data/weapon_skills.py + core/weapon_skills.py).
#
# 3 KHÁC BIỆT CỐ Ý so với resolve_skill_on_dummy():
#   1. Tài nguyên: THỂ LỰC (core/stamina.py) thay Mana — toàn bộ phần kiểm tra/trừ do
#      core/weapon_skills.py::prepare_weapon_skill() lo, module này KHÔNG tự chép lại
#      luật gate (đang cầm đúng lớp vũ khí / đủ Thông Thạo / đủ Thể Lực).
#   2. Hệ số dmg theo THÔNG THẠO VŨ KHÍ của lớp đang cầm, KHÔNG phải Thông Thạo riêng
#      từng Skill (bot.duel_skill_proficiency) — nên KHÔNG gọi add_proficiency_exp(),
#      chỉ gọi duel.grant_weapon_mastery() y hệt nhánh PvP/Tháp Zenith.
#   3. Xử lý execute_low_hp (đọc %HP Ma Nộm) + multi_hit; pierce_block/ignore_evade không
#      cần vì Ma Nộm không Block/Evade.
# Mọi thứ còn lại (Ma Nộm 100 HP riêng/người, không Block/Evade, tự hồi sau 5s, vũ khí
# cộng dmg cố định qua eq.apply_weapon_bonus(skill_data=...)) DÙNG CHUNG y hệt.
# =================================================================
def resolve_weapon_skill_on_dummy(bot, user_id: int, skill_key: str,
                                   rng: "random.Random | None" = None) -> dict:
    """Trả {"ok": False, "reason": ...} theo ĐÚNG bộ reason của
    core/weapon_skills.py::prepare_weapon_skill() ("unknown_skill", "no_weapon",
    "wrong_weapon_class", "mastery_too_low", "dual_wield_required", "not_enough_stamina") để Cog tái dùng y
    hệt message lỗi đã viết cho nhánh PvP, hoặc {"ok": True, "action": "kynang",
    "resource": "stamina", "skill_key", "skill_name", "class_key", "weapon_name",
    "stamina_cost", "stamina_left", "stamina_cap", "mastery_level", "weapon_mastery",
    "level_xp", "focus_used", "damage", "hits", "hit_count", "hp_before", "hp_after",
    "destroyed", "max_hp", "weapon_*"} khi thi triển thành công.

    "hits" — MỚI: list[int] số sát thương THỰC TẾ của TỪNG hit riêng lẻ, xem docstring
    resolve_skill_on_dummy() ở trên để biết ý nghĩa đầy đủ (breakdown UI)."""
    from core import weapon_skills as wskill

    r = rng or random
    gate = wskill.prepare_weapon_skill(bot, user_id, skill_key)
    if not gate["ok"]:
        return gate

    skill = gate["skill"]
    base_percent = gate["base_percent"]
    # 💥 SÁT THƯƠNG CHUẨN — Ma Nộm KHÔNG có Block/Khiên/Giáp/DEF nên sát thương vốn đã "chuẩn"
    # (không lớp giảm nào để bỏ qua). Chỉ tính cờ để Cog hiện đúng dòng thông báo như PvP/Tháp.
    true_damage = wskill._is_true_damage(bot, user_id, skill)

    focus_used = duel.consume_focus(bot, user_id)
    if focus_used:
        base_percent *= (1 + duel.FOCUS_DAMAGE_BONUS)

    effects = skill.get("special_effects") or []
    # ⚡ execute_low_hp — đọc %HP HIỆN TẠI của Ma Nộm, y hệt resolve_skill_on_dummy() (Skill Thuỷ).
    execute_eff = next((e for e in effects if e["type"] == "execute_low_hp"), None)
    if execute_eff is not None:
        status_now = get_dummy_status(bot, user_id)
        if status_now["max_hp"] > 0 and (status_now["hp"] / status_now["max_hp"]) <= execute_eff.get("threshold", 0.3):
            base_percent *= (1 + execute_eff.get("bonus", 0.0))
    multi_eff = next((e for e in effects if e["type"] == "multi_hit"), None)
    hit_count = multi_eff.get("hit_count", 1) if multi_eff else 1
    per_hit_percent = base_percent / max(1, hit_count)

    total_damage = 0
    per_hit_damages: list[int] = []  # 🆕 breakdown THẬT của từng hit — xem docstring hàm.
    hp_before_all = get_dummy_status(bot, user_id)["hp"]
    hp_after = hp_before_all
    destroyed = False
    weapon_info = None
    for _ in range(max(1, hit_count)):
        rolled = max(0.0, per_hit_percent * DUMMY_MAX_HP * (1 + r.uniform(-duel.DAMAGE_VARIANCE, duel.DAMAGE_VARIANCE)))
        # 🔒 skill_data=skill -> áp ĐÚNG luật chặn Phép/Kiếm Kỹ (core/equipment.py):
        # Skill Vũ Khí của 3 lớp Phép (staff/wand/grimoire) CÓ "elements" nên chỉ vũ
        # khí Phép cộng dmg; 15 lớp còn lại KHÔNG có field đó nên được cộng bình thường
        # — y hệt cách nhánh PvP thật (_resolve_incoming()) xử lý.
        damage, weapon_info = eq.apply_weapon_bonus(bot, user_id, rolled, r, skill_data=skill)
        total_damage += damage
        per_hit_damages.append(damage)
        hit = _record_hit(bot, user_id, damage)
        hp_after = hit["hp_after"]
        if hit["destroyed"]:
            destroyed = True
            break

    return {
        "ok": True, "action": "kynang", "resource": "stamina",
        "skill_key": skill_key, "skill_name": skill["name"],
        "class_key": gate["class_key"], "weapon_name": gate["weapon_name"],
        "stamina_cost": gate["stamina_cost"], "stamina_left": gate["stamina_left"],
        "stamina_cap": gate["stamina_cap"], "mastery_level": gate["mastery_level"],
        "weapon_mastery": duel.grant_weapon_mastery(bot, user_id),
        "level_xp": user_level.add_personal_skill_xp(bot, user_id, "duel_cast"),
        "focus_used": focus_used, "true_damage": true_damage,
        "damage": total_damage, "hits": per_hit_damages, "hit_count": hit_count,
        "hp_before": hp_before_all, "hp_after": hp_after,
        "destroyed": destroyed, "max_hp": DUMMY_MAX_HP,
        "weapon_name_used": weapon_info["weapon_name"] if weapon_info else None,
        "weapon_multiplier": weapon_info["multiplier"] if weapon_info else 1.0,
        "weapon_flat_bonus": weapon_info["flat_bonus"] if weapon_info else 0,
    }


def can_target_dummy_with_weapon_skill(skill_data: dict) -> bool:
    """True nếu Skill Vũ Khí này có ý nghĩa nhắm Ma Nộm — bản song song của
    can_target_dummy_with_skill() (Skill Thuỷ), CÙNG áp dụng luật "single HOẶC aoe
    đều được" (xem docstring can_target_dummy_with_skill() để biết lý do AOE an toàn
    trên Ma Nộm). Toàn bộ Skill Vũ Khí hiện có đều "single" + có dmg_base nên LUÔN
    True trong thực tế hiện tại — hàm vẫn tồn tại (dù CHƯA được gọi ở đâu, xem
    cogs/personal_skills.py::_cast_weapon_skill()) để tự lọc đúng NGAY khi data bổ
    sung Skill Vũ Khí AOE/hỗ trợ thuần sau này, không cần sửa lại hàm này lần nữa."""
    return skill_data.get("dmg_base") is not None and skill_data.get("target_mode", "single") in ("single", "aoe")