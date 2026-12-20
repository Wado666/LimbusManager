"""core/weapon_skills.py

Logic THUẦN (KHÔNG import discord) dùng Skill Vũ Khí (data/weapon_skills.py) — thi
triển qua ĐÚNG lệnh `/kynang` sẵn có (Cog tra `skill_key` ở PERSONAL_SKILLS TRƯỚC,
không thấy mới tra tiếp WEAPON_SKILLS_BY_KEY ở đây rồi gọi use_weapon_skill()).

===================================================================
VÌ SAO SÁT THƯƠNG "PHỤ THUỘC CẢ 2" MÀ KHÔNG CẦN VIẾT CÔNG THỨC MỚI:
===================================================================
Skill Vũ Khí dùng LẠI ĐÚNG 2 hàm nội bộ của core/personal_skill_duel.py mà 49 Skill
Thuỷ (/kynang thường) đang dùng — _apply_damage_special_effects() -> _resolve_incoming():

    1. `dmg_base` của Skill (data/weapon_skills.py, % trần Sinh Mệnh Tuần mục tiêu) ->
       base_percent_for_skill() nhân thêm hệ số Thông Thạo — ĐÂY LÀ "dmg base ban đầu
       của skill đó" mà bạn yêu cầu.
    2. _resolve_incoming() LUÔN tự gọi core/equipment.py::apply_weapon_bonus(...,
       skill_data=skill) — CỘNG THẲNG dmg cố định của vũ khí ĐANG TRANG BỊ (damage
       của item * hệ số Thông Thạo Vũ Khí, x2 nếu crit, + % Nhẫn Sát Thương) — ĐÂY LÀ
       "base dmg của vũ khí bạn equip".

Nói cách khác: gọi thẳng `_apply_damage_special_effects(..., skill_data=<Skill Vũ
Khí>)` là ĐỦ để có sát thương = (2 nguồn trên cộng lại), KHÔNG cần viết lại pipeline
Block/Evade/Khiên/Golem/Phản Đòn — dùng NGUYÊN những gì Skill Thuỷ đã có.

===================================================================
3 NHÁNH MỤC TIÊU — CÙNG 1 BỘ ĐIỀU KIỆN, KHÁC NHAU Ở CHỖ TRỪ MÁU:
===================================================================
    prepare_weapon_skill()        — gate CHUNG (đúng lớp vũ khí / đủ Thông Thạo / đủ
                                    Thể Lực) + trừ Thể Lực. 3 hàm dưới đều gọi nó,
                                    KHÔNG ai tự chép lại luật riêng.
    use_weapon_skill()            — PvP thật (`!atk`/`!kynang` nhắm 1 người chơi) ->
                                    core/personal_skill_duel.py::_resolve_incoming().
    use_weapon_skill_on_mob()     — quái Tháp Zenith -> core/babel_tower.py::
                                    resolve_player_hit_on_mob().
    core/duel_dummy.py::resolve_weapon_skill_on_dummy()
                                  — Ma Nộm Luyện Tập (đặt ở module đó vì nó sở hữu
                                    state `bot.duel_dummy_state`).

Điểm KHÁC BIỆT DUY NHẤT so với /kynang thường:
    - Tài nguyên tiêu hao: THỂ LỰC (core/stamina.py, hồi rất nhanh + hao 1 chút Đói)
      THAY VÌ Mana (core/user_level.py) — Skill Vũ Khí KHÔNG đụng gì tới Mana.
    - Điều kiện mở khoá: PHẢI đang trang bị ĐÚNG lớp vũ khí (`weapon_class`) VÀ Thông
      Thạo lớp đó ĐÃ ĐỦ `mastery_level_req` — THAY VÌ "đã sở hữu Skill" như hệ Thuỷ.
"""
import random

from core import equipment
from core import stamina
from data.weapon_skills import get_skill_by_key


def _mastery_level_for(bot, user_id: int, class_key: str) -> int:
    """Mirror ĐÚNG core/equipment.py::_mastery_level_for_class() (hàm private, không
    import tên nội bộ) — 3 lớp "magic" dùng magic_mastery_level(), còn lại dùng
    get_weapon_mastery()."""
    cls = equipment.WEAPON_CLASSES.get(class_key)
    if cls is None:
        return 1
    if cls.get("magic"):
        return equipment.magic_mastery_level(bot, user_id)
    return equipment.get_weapon_mastery(bot, user_id, class_key)["level"]


def _equipped_class(bot, user_id: int) -> tuple[str | None, str | None]:
    """(class_key, weapon_name) của vũ khí ĐANG trang bị — (None, None) nếu trống/lỗi."""
    from data.weapons import get_weapon
    equipped = equipment.get_equipped(bot, user_id)
    weapon_raw = equipped.get("weapon")
    if not weapon_raw:
        return None, None
    item = get_weapon(weapon_raw)
    if item is None:
        return None, None
    return item["class_key"], item["name"]


def equipped_weapon_class(bot, user_id: int) -> str | None:
    """class_key của vũ khí ĐANG trang bị (None nếu trống/lỗi) — bản công khai của _equipped_class()[0],
    cogs/personal_skills.py::quang_toc_active() gọi hàm này."""
    return _equipped_class(bot, user_id)[0]


def quang_toc_ignores_range(bot, user_id: int) -> bool:
    """Quang Tốc Trảm xoá tầm đánh: True nếu người chơi cầm kiếm thuộc trường phái đã Siêu Cấp + thức tỉnh QTT.
    Dùng cho Đánh Thường (kể cả tụ lực) và Skill Vũ Khí kiếm ở PvP/Tháp Zenith/Ma Nộm."""
    from core import sword_path as swp   # import trễ giống _sword_stage
    ck = _equipped_class(bot, user_id)[0]
    return ck is not None and swp.quang_toc_for_user(bot, user_id, ck)


def _sword_stage(bot, user_id: int, class_key: str) -> int | None:
    """Cấp Kiếm Thuật của class_key (None = không chặn: lớp ngoài Con Đường Kiếm Sĩ, hoặc chưa
    có record — giữ đúng quy ước sword_path.sword_stage(strict=False) để khỏi nerf save cũ)."""
    from core import sword_path as swp   # import trễ: sword_path.py cũng import trễ equipment
    return swp.sword_stage(bot, user_id, class_key)


def _saint_arts(bot, user_id: int, class_key: str, stage: int | None) -> "set[str] | None":
    """Tập khoá Bí Kỹ Tối Thượng đã đạt 100 để gate skill["art_req"] (Tuyệt Kỹ Thánh Cấp). None = không kiểm
    (lớp ngoài Con Đường Kiếm Sĩ / chưa có record -> hành vi cũ, không nerf save cũ)."""
    if stage is None:
        return None
    from core import sword_path as swp
    return swp.saint_arts_mastered(bot, user_id, class_key)


def _arts_progress(bot, user_id: int, class_key: str) -> dict:
    """{art_key: lĩnh ngộ 0..100} của Bí Kỹ Tối Thượng (cs["arts6"]) của lớp này. Chưa có record -> {}."""
    from core import sword_path as swp
    rec = swp.get_record(bot, user_id, create=False)
    cs = ((rec or {}).get("classes") or {}).get(class_key) or {}
    return dict(cs.get("arts6") or {})


def _art_info(skill: dict, arts6: dict) -> dict:
    """Bí kỹ gắn với 1 Tuyệt Kỹ Thánh Cấp (skill["art_req"]) để UI hiện TIẾN ĐỘ lĩnh ngộ:
    {"name", "progress" (0..100), "waiting_for": [tên bí kỹ tiên quyết CHƯA đạt 100]}.
    Bí kỹ có `requires` chưa xong thì chưa bắt đầu tích (xem data/sword_path_stage6.add_art_progress)."""
    from data import sword_path_stage6 as s6   # import trễ: tránh phụ thuộc vòng khi nạp module.
    arts = s6.arts_for(skill.get("school_req"))
    art = arts.get(skill["art_req"]) or {}
    waiting = [arts[r]["name"] for r in art.get("requires", ())
               if r in arts and float(arts6.get(r, 0.0)) < s6.ART_MASTERY_MAX]
    return {"name": art.get("name", skill["art_req"]),
            "progress": float(arts6.get(skill["art_req"], 0.0)),
            "waiting_for": waiting}


def available_skills_for_equipped(bot, user_id: int) -> dict:
    """[Tiện ích UI] Trả về:
        {"ok": False, "reason": "no_weapon"}
        {"ok": True, "class_key": str, "weapon_name": str, "mastery_level": int,
         "unlocked": list[dict], "next_locked": dict | None,
         "locked": list[{"skill": dict, "reasons": list[str], "art": {...} (chỉ skill Thánh Cấp)}]}
    Dùng để build danh sách Skill Vũ Khí khả dụng (VD `/kynang_list` thêm 1 mục riêng)
    mà không cần thi triển thật."""
    from data.weapon_skills import unlocked_skills, next_locked_skill

    class_key, weapon_name = _equipped_class(bot, user_id)
    if class_key is None:
        return {"ok": False, "reason": "no_weapon"}

    mastery_level = _mastery_level_for(bot, user_id, class_key)
    stage = _sword_stage(bot, user_id, class_key)
    from data.weapon_skills import get_class_skills, skill_lock_reason, skill_stage_req
    from data.weapon_skills import unlocked_skills, next_locked_skill
    school = None
    known_schools: list[str] = []
    if stage is not None:
        from core import sword_path as swp
        school = swp.sword_school(bot, user_id, class_key)
        known_schools = swp.sword_schools_known(bot, user_id, class_key)   # gồm cả lưu phái đã học trước đó
    class_skills = [
        skill for skill in get_class_skills(class_key)
        if not skill.get("school_req") or skill.get("school_req") in known_schools
    ]
    arts = _saint_arts(bot, user_id, class_key, stage)
    unlocked = [skill for skill in class_skills
                if skill_lock_reason(skill, mastery_level, stage, arts) is None]
    locked = [skill for skill in class_skills
              if skill_lock_reason(skill, mastery_level, stage, arts) is not None]
    # 🔒 Mọi skill còn khoá KÈM ĐỦ lý do (skill_lock_reason chỉ trả lý do đầu tiên). Lý do: "mastery" (thiếu Thông
    # Thạo) / "stage" (thiếu Cấp Kiếm Thuật) / "art" (chưa lĩnh ngộ đủ Bí Kỹ Tối Thượng — bí kỹ ẨN: KHÔNG trả tên/độ
    # lĩnh ngộ, cog chỉ được diễn đạt mơ hồ). UI dùng để ghi ĐÚNG điều còn thiếu thay vì luôn ghi "Thông Thạo Lv.X".
    # ⚠️ ĐỔI THEO YÊU CẦU CHỦ BOT: skill Thánh Cấp (art_req) giờ KÈM entry["art"] = {name, progress, waiting_for} để
    # người chơi thấy TIẾN ĐỘ bí kỹ của từng skill khi xem !kynang_list vu_khi (trước đây ẩn hoàn toàn).
    locked_info = []
    arts6 = _arts_progress(bot, user_id, class_key) if stage is not None else {}
    for skill in locked:
        reasons = []
        if mastery_level < skill["mastery_level_req"]:
            reasons.append("mastery")
        if stage is not None and skill_stage_req(skill) > stage:
            reasons.append("stage")
        if arts is not None and skill.get("art_req") and skill["art_req"] not in arts:
            reasons.append("art")
        entry = {"skill": skill, "reasons": reasons}
        if skill.get("art_req"):
            entry["art"] = _art_info(skill, arts6)
        locked_info.append(entry)
    return {
        "ok": True,
        "class_key": class_key,
        "weapon_name": weapon_name,
        "mastery_level": mastery_level,
        "stage": stage,
        "unlocked": unlocked,
        "next_locked": locked[0] if locked else None,
        "locked": locked_info,
        "school": school,
        "known_schools": known_schools,
    }


def available_dual_skills_for_equipped(bot, user_id: int) -> dict:
    """[Tiện ích UI] Bộ Skill SONG VŨ KHÍ của lớp vũ khí tay chính đang cầm (song song với
    available_skills_for_equipped(), KHÔNG lẫn vào bộ 1 tay). Trả về:
        {"ok": False, "reason": "no_weapon"}
        {"ok": True, "class_key", "weapon_name", "mastery_level", "unlocked": list[dict],
         "next_locked": dict | None, "total": int, "dual_active": bool}
    `dual_active` = đang cầm 2 vũ khí cùng lớp (equipment.dual_wield_class()) — chỉ để
    hiển thị, việc chặn thật nằm ở prepare_weapon_skill()."""
    from data.weapon_skills import (
        get_dual_class_skills, unlocked_dual_skills, next_locked_dual_skill,
    )

    class_key, weapon_name = _equipped_class(bot, user_id)
    if class_key is None:
        return {"ok": False, "reason": "no_weapon"}

    mastery_level = _mastery_level_for(bot, user_id, class_key)
    stage = _sword_stage(bot, user_id, class_key)
    return {
        "ok": True,
        "class_key": class_key,
        "weapon_name": weapon_name,
        "mastery_level": mastery_level,
        "stage": stage,
        "unlocked": unlocked_dual_skills(class_key, mastery_level, stage),
        "next_locked": next_locked_dual_skill(class_key, mastery_level, stage),
        "total": len(get_dual_class_skills(class_key)),
        "dual_active": equipment.dual_wield_class(bot, user_id) == class_key,
    }


def resolve_weapon_skill(query: str) -> tuple[str, dict] | None:
    """Tra 1 Skill Vũ Khí theo `skill_key` (VD "longsword_01") HOẶC theo TÊN HIỂN THỊ
    (VD "Trường Kiếm - Khởi Chiêu", gõ kèm/không kèm emoji đều được) — trả về
    (skill_key, skill_data), None nếu không khớp cái nào.

    ⭐ ĐÂY LÀ ĐIỂM TÍCH HỢP DUY NHẤT cho `/kynang` (cogs/personal_skills.py): Cog tra
    data/personal_skills.py::get_skill_by_name() TRƯỚC (giữ nguyên hành vi cũ 100%),
    CHỈ KHI không thấy mới gọi hàm này — nhờ vậy 49 Skill Cá Nhân luôn được ưu tiên,
    Skill Vũ Khí chỉ là nhánh fallback, KHÔNG có nguy cơ trùng tên cướp lệnh."""
    from data.weapon_skills import get_skill_by_key, get_skill_by_name

    skill = get_skill_by_key(query.strip())
    if skill is not None:
        return skill["key"], skill
    return get_skill_by_name(query)


# Giá trị `"range"` của 1 lớp vũ khí (data/weapons.py::WEAPON_CLASSES) được coi là đánh
# TẦM XA: "xa" (Cung, Nỏ, Phi Luân, 3 lớp Phép) và "ca_hai" (Quạt Chiến — lai cả cận lẫn
# xa). Nguồn DUY NHẤT cho luật này — Skill Vũ Khí (weapon_skill_range()) LẪN Đánh Thường
# (equipped_basic_attack_range()) đều tra qua weapon_class_is_ranged() bên dưới, để 2 nơi
# không bao giờ lệch nhau.
RANGED_WEAPON_RANGE_VALUES = ("xa", "ca_hai")


def weapon_class_is_ranged(class_key: str | None) -> bool:
    """True nếu lớp vũ khí `class_key` đánh được tầm xa (xem RANGED_WEAPON_RANGE_VALUES).
    `class_key` None/lạ -> False (coi như cận chiến, an toàn)."""
    cls = equipment.WEAPON_CLASSES.get(class_key)
    return cls is not None and cls.get("range") in RANGED_WEAPON_RANGE_VALUES


def equipped_basic_attack_range(bot, user_id: int) -> str:
    """"ranged" | "melee" — TẦM ĐÁNH THƯỜNG (`!atk`) theo lớp vũ khí ĐANG trang bị: Cung,
    Nỏ, Phi Luân, Quạt Chiến (và 3 lớp Phép) -> "ranged"; mọi lớp cận chiến, hoặc tay
    không/chưa trang bị -> "melee". Dùng CHUNG cho cả Đấu Ma Pháp (PvP) lẫn Tháp Zenith
    (cogs/personal_skills.py) để 2 chế độ có đúng 1 luật tầm cho Đánh Thường."""
    class_key, _weapon_name = _equipped_class(bot, user_id)
    return "ranged" if weapon_class_is_ranged(class_key) else "melee"


def has_ranged_option(bot, user_id: int, owns_all_skills: bool = False) -> bool:
    """True nếu `user_id` có ÍT NHẤT 1 cách đánh TẦM XA dùng được ngay lúc này:
        (a) đang cầm vũ khí tầm xa -> Đánh Thường đã là tầm xa (equipped_basic_attack_range()).
        (b) sở hữu 1 Skill Cá Nhân chiến đấu có `dmg_base` và tầm xa (`"range": "ranged"`)
            hoặc AOE (AOE gom mục tiêu theo bán kính tầm xa, xem cogs/personal_skills.py::
            field_range_for_skill()). `owns_all_skills=True` (Owner/Admin) coi như sở hữu hết.
        (c) đã mở khoá ÍT NHẤT 1 Skill Vũ Khí tầm xa của lớp đang cầm (VD 4 chiêu Katana).
    KHÔNG xét Mana/Thể Lực/hồi chiêu — chỉ là "có khả năng với tới xa hay không", dùng để
    hiện dấu "trong tầm" ở `!move`/`!vitri`/Tháp Zenith mà không phải nói rõ là đòn nào."""
    if equipped_basic_attack_range(bot, user_id) == "ranged":
        return True

    from data.personal_skills import PERSONAL_SKILLS, is_combat_skill
    owned = getattr(bot, "player_personal_skills", {}).get(user_id, set())
    for skill_key, data in PERSONAL_SKILLS.items():
        if not is_combat_skill(data) or data.get("dmg_base") is None:
            continue
        if not (data.get("range") == "ranged" or data.get("target_mode") == "aoe"):
            continue
        if owns_all_skills or skill_key in owned:
            return True

    info = available_skills_for_equipped(bot, user_id)
    if info.get("ok"):
        return any(weapon_skill_range(sk) == "ranged" for sk in info["unlocked"])
    return False


def user_attack_reach(bot, user) -> float:
    """Tầm với TỐI ĐA (số bước) của `user` (discord.Member) — RANGED_RANGE nếu có bất kỳ
    cách đánh tầm xa nào (has_ranged_option()), ngược lại MELEE_RANGE. Hằng số lấy từ
    core/babel_tower.py — nguồn DUY NHẤT của tầm cho cả Tháp Zenith lẫn Đấu Ma Pháp.
    Owner/Admin (config.CREATOR_ID hoặc quyền Administrator) luôn được coi là sở hữu mọi
    Skill, giống cogs/personal_skills.py::_has_skill()."""
    from core import babel_tower
    from config import CREATOR_ID

    perms = getattr(user, "guild_permissions", None)
    owns_all = user.id == CREATOR_ID or (perms is not None and perms.administrator)
    if has_ranged_option(bot, user.id, owns_all_skills=owns_all):
        return babel_tower.RANGED_RANGE
    return babel_tower.MELEE_RANGE


def weapon_skill_range(skill: dict | None) -> str:
    """"ranged" | "melee" — TẦM ĐÁNH của 1 Skill Vũ Khí khi thi triển lên quái Tháp
    Zenith (core/babel_tower.py::skill_effective_range() đọc field "range" của Skill).

    ƯU TIÊN 1 — override THỦ CÔNG trên chính Skill: nếu `skill["range"]` đã được khai
    báo rõ ("melee" hoặc "ranged", VD 4 chiêu tầm xa của Katana — "lướt tới tức thời
    từ xa" — trong data/weapon_skills.py), dùng THẲNG giá trị đó, KHÔNG suy đoán gì
    thêm. Đây là lối thoát cho các Skill "đặc cách" tầm đánh khác hẳn lớp vũ khí gốc
    của nó (VD 1 chiêu Katana có thể xa dù cả lớp Katana là cận chiến).

    ƯU TIÊN 2 (fallback, hành vi CŨ) — Skill KHÔNG khai `"range"` (đa số Skill hiện
    có) -> suy THẲNG từ lớp vũ khí bắt buộc của Skill đó (data/weapons.py::
    WEAPON_CLASSES[...]["range"]): "xa"/"ca_hai" (Cung, Nỏ, Phi Luân, Quạt, 3 lớp
    Phép...) -> "ranged"; mọi lớp cận chiến còn lại -> "melee". Nhờ vậy 1 Skill Cung
    KHÔNG bị ép đứng sát quái y hệt Đại Kiếm, mà KHÔNG cần sửa data/weapon_skills.py
    hay core/babel_tower.py cho MỌI Skill khác ngoài các trường hợp đặc cách."""
    if skill is None:
        return "melee"
    override = skill.get("range")
    if override in ("melee", "ranged"):
        return override
    return "ranged" if weapon_class_is_ranged(skill.get("weapon_class")) else "melee"


def skill_data_for_babel(skill: dict) -> dict:
    """BẢN SAO của `skill` có thêm field "range" đúng theo weapon_skill_range() — truyền
    cái này (KHÔNG phải `skill` gốc) vào core/babel_tower.py::player_can_hit_mob() /
    resolve_player_hit_on_mob(skill_data=...) để tầm đánh + luật chặn Phép/Kiếm Kỹ
    đều tra đúng. Trả về BẢN SAO (không sửa dict gốc trong WEAPON_SKILLS)."""
    patched = dict(skill)
    patched["range"] = weapon_skill_range(skill)
    return patched


def _is_true_damage(bot, caster_id: int, skill: dict) -> bool:
    """💥 Đòn này có phải SÁT THƯƠNG CHUẨN không — Skill có cờ "true_damage" VÀ vũ khí tay
    chính đang cầm (slot "weapon") mở khoá được nó. Điều kiện nằm ở
    data/weapon_skills.py::skill_deals_true_damage() (nguồn DUY NHẤT của luật này)."""
    from data.weapon_skills import skill_deals_true_damage
    weapon_key = equipment.get_equipped(bot, caster_id).get("weapon")
    return skill_deals_true_damage(skill, weapon_key)


def prepare_weapon_skill(bot, caster_id: int, skill_key: str) -> dict:
    """Kiểm ĐỦ 4 điều kiện dùng 1 Skill Vũ Khí (tồn tại / đang cầm đúng lớp vũ khí /
    đủ Thông Thạo / đủ Thể Lực) rồi TRỪ LUÔN Thể Lực — tách riêng khỏi
    use_weapon_skill() để 3 nhánh mục tiêu KHÁC NHAU (PvP thật, quái Tháp Zenith, Ma
    Nộm Luyện Tập) dùng CHUNG đúng 1 bộ điều kiện + đúng 1 bộ `reason`, không ai tự
    chép lại logic gate riêng (dễ lệch nhau khi cân bằng lại sau này).

    ⚠️ HÀM NÀY ĐÃ TRỪ THỂ LỰC khi trả về ok=True — nơi gọi PHẢI tự kiểm mọi điều kiện
    KHÁC (VD đủ tầm đánh tới quái, mục tiêu còn sống) TRƯỚC khi gọi, hoặc gọi
    refund_weapon_skill() để hoàn lại nếu buộc phải huỷ sau đó.

    Trả về y hệt bộ reason của use_weapon_skill() ("unknown_skill", "no_weapon",
    "wrong_weapon_class", "mastery_too_low", "stage_too_low" (thiếu Cấp Kiếm Thuật, kèm
    "stage"/"required_stage"), "dual_wield_required" — chỉ với Skill Song
    Vũ Khí, kèm "class_key" —, "not_enough_stamina"), hoặc khi ok=True:
        {"ok": True, "skill": dict, "skill_key": str, "skill_name": str,
         "class_key": str, "weapon_name": str, "mastery_level": int,
         "stamina_cost": int, "stamina_left": int, "stamina_cap": int,
         "base_percent": float}
    """
    skill = get_skill_by_key(skill_key)
    if skill is None:
        return {"ok": False, "reason": "unknown_skill"}

    class_key, weapon_name = _equipped_class(bot, caster_id)
    if class_key is None:
        return {"ok": False, "reason": "no_weapon", "skill_name": skill["name"]}
    if class_key != skill["weapon_class"]:
        return {
            "ok": False, "reason": "wrong_weapon_class",
            "need_class": skill["weapon_class"], "have_class": class_key,
            "skill_name": skill["name"],
        }

    mastery_level = _mastery_level_for(bot, caster_id, class_key)
    if mastery_level < skill["mastery_level_req"]:
        return {
            "ok": False, "reason": "mastery_too_low",
            "mastery_level": mastery_level, "required": skill["mastery_level_req"],
            "skill_name": skill["name"],
        }

    if skill.get("school_req"):
        from core import sword_path as swp
        have_school = swp.sword_school(bot, caster_id, class_key)
        known_schools = swp.sword_schools_known(bot, caster_id, class_key)
        if skill["school_req"] not in known_schools:
            return {
                "ok": False, "reason": "wrong_sword_school",
                "need_school": skill["school_req"], "have_school": have_school,
                "known_schools": known_schools,   # cog hiện đủ mọi lưu phái đã học
                "skill_name": skill["name"],
            }

    # 🪜 Cấp Kiếm Thuật (Con Đường Kiếm Sĩ): skill có stage_req > Cấp hiện tại của ĐÚNG trường phái
    # này -> chặn. Đặt SAU mastery_too_low (báo thiếu Thông Thạo trước) và TRƯỚC khi trừ Thể Lực.
    from data.weapon_skills import skill_lock_reason, skill_stage_req
    stage = _sword_stage(bot, caster_id, class_key)
    if skill_lock_reason(skill, mastery_level, stage) == "stage":
        return {
            "ok": False, "reason": "stage_too_low",
            "stage": stage, "required_stage": skill_stage_req(skill),
            "class_key": class_key, "skill_name": skill["name"],
        }
    # 🌟 Tuyệt Kỹ Thánh Cấp: skill có art_req (Bí Kỹ Tối Thượng) mà chưa lĩnh ngộ đủ -> chặn. KHÔNG trả tên/độ lĩnh ngộ
    # bí kỹ (bí kỹ ẨN) — cog chỉ diễn đạt mơ hồ. Đặt cùng chỗ gate Cấp: trước khi trừ Thể Lực.
    if skill_lock_reason(skill, mastery_level, stage, _saint_arts(bot, caster_id, class_key, stage)) == "art":
        return {"ok": False, "reason": "art_locked", "class_key": class_key, "skill_name": skill["name"]}

    # ⚔️⚔️ Skill Song Vũ Khí (`"dual_wield": True`) — PHẢI đang cầm 2 vũ khí CÙNG lớp.
    # Đặt SAU wrong_weapon_class/mastery_too_low (báo lỗi cụ thể hơn trước) và TRƯỚC khi
    # trừ Thể Lực để không mất Thể Lực oan. Skill 1 tay -> dual_skill_gate() trả None.
    dual_gate = equipment.dual_skill_gate(bot, caster_id, skill)
    if dual_gate is not None:
        dual_gate.setdefault("skill_name", skill["name"])
        return dual_gate  # {"ok": False, "reason": "dual_wield_required", "class_key": ...}

    cost = skill["stamina_cost"]
    if class_key in equipment.WEAPON_CLASSES:
        from core import sword_path as swp
        cost = max(1, round(cost * swp.stage3_combat_modifiers(bot, caster_id, class_key)["stamina_cost_mult"]))
    spent_ok, stamina_left = stamina.spend_stamina(bot, caster_id, cost)
    if not spent_ok:
        return {"ok": False, "reason": "not_enough_stamina", "cost": cost,
                "stamina_now": stamina_left, "skill_name": skill["name"]}

    from core import personal_skill_duel as duel
    _cur, stamina_cap = stamina.get_stamina(bot, caster_id)

    return {
        "ok": True,
        "skill": skill,
        "skill_key": skill_key,
        "skill_name": skill["name"],
        "class_key": class_key,
        "weapon_name": weapon_name,
        "mastery_level": mastery_level,
        "stamina_cost": cost,
        "stamina_left": stamina_left,
        "stamina_cap": stamina_cap,
        "base_percent": duel.base_percent_for_skill(skill, mastery_level),
    }


def refund_weapon_skill(bot, caster_id: int, gate: dict) -> None:
    """Hoàn lại ĐÚNG số Thể Lực mà prepare_weapon_skill() vừa trừ — dùng khi nơi gọi
    buộc phải huỷ đòn SAU khi đã gate xong (VD phát hiện quái vừa chết/ngoài tầm).
    KHÔNG hoàn lại phần Đói đã hao (core/stamina.py::spend_stamina() trừ Đói kèm theo)
    — coi như đã "lấy đà" thật, phần hao đó nhỏ và cố ý không truy hoàn."""
    if gate.get("ok"):
        stamina.admin_add_stamina(bot, caster_id, gate["stamina_cost"])


def _arm_school_counters(bot, caster_id: int, class_key: str, effects: list) -> float:
    """🌊 Gài thế phản sau khi tung skill vũ khí lên QUÁI Tháp: counter_stance của skill (nếu có, nhân hệ số Thủy Thần)
    + thế phản nền của Thủy Thần Lưu (chạy với mọi skill kiếm). Không ghi đè thế phản mạnh hơn. Trả về giá trị đã gài.
    (Nhánh PvP không dùng hàm này vì _apply_damage_special_effects() đã tự gài counter_stance.)"""
    from core import personal_skill_duel as duel
    from core import sword_path as swp
    armed = 0.0
    eff = next((e for e in effects if e["type"] == "counter_stance"), None)
    if eff is not None:
        armed = duel.arm_counter_stance(bot, caster_id, float(eff.get("value", 0.0)))
    basic = swp.school_basic_counter(bot, caster_id, class_key, "skill")
    if basic > getattr(bot, "duel_counter_state", {}).get(caster_id, 0.0):
        duel.arm_counter(bot, caster_id, basic)
        armed = max(armed, basic)
    return armed


def use_weapon_skill_on_mob(bot, caster_id: int, mob: dict, player_level: int,
                             skill_key: str, rng: "random.Random | None" = None) -> dict:
    """Thi triển 1 Skill Vũ Khí lên 1 QUÁI Tháp Zenith (core/babel_tower.py) — bản
    song song của use_weapon_skill() (PvP thật) cho nhánh `babel_damage_mode` của
    cogs/personal_skills.py::kynang().

    Dùng LẠI ĐÚNG core/babel_tower.py::resolve_player_hit_on_mob() mà Skill Thuỷ đang
    dùng (truyền `skill_data` = bản đã vá "range", xem skill_data_for_babel()) nên vũ
    khí đang cầm vẫn cộng dmg cố định + áp đúng luật chặn Phép/Kiếm Kỹ, Ướt Sũng của
    quái vẫn khuếch đại đòn, one-shot theo chênh lệch Cấp vẫn chạy — KHÔNG có công
    thức riêng nào bị viết lại ở đây.

    ⚠️ Nơi gọi PHẢI tự kiểm TẦM ĐÁNH trước (babel.player_can_hit_mob(
    skill_data_for_babel(skill), mob, field_state)) — hàm này KHÔNG biết vị trí người
    chơi, và đã trừ Thể Lực ngay khi vào.

    Trả về bộ reason y hệt prepare_weapon_skill(), hoặc khi ok=True: toàn bộ field của
    resolve_player_hit_on_mob() ("damage", "oneshot", "mob_hp_after", "weapon_*") CỘNG
    {"ok", "action": "kynang", "resource": "stamina", "skill_key", "skill_name",
     "class_key", "weapon_name", "stamina_cost", "stamina_left", "stamina_cap",
     "mastery_level", "weapon_mastery", "level_xp", "focus_used", "hit_count",
     "hits" (MỚI: list[int] sát thương THỰC TẾ của TỪNG hit riêng lẻ, theo đúng thứ tự
     đã đánh — dùng để hiển thị breakdown "241 + 290 = 531" thay vì chỉ show tổng, xem
     cogs/personal_skills.py; nếu quái gục sớm giữa multi_hit, "hits" ngắn hơn
     "hit_count", đúng số đòn THẬT SỰ đã đánh), "mob_killed"}.
    """
    import random as _random

    gate = prepare_weapon_skill(bot, caster_id, skill_key)
    if not gate["ok"]:
        return gate

    from core import babel_tower as babel
    from core import personal_skill_duel as duel
    from core import user_level

    r = rng or _random
    skill = gate["skill"]
    base_percent = gate["base_percent"]

    # 🎯 Tụ Lực (`!focus`) — tiêu thụ + cộng dmg y hệt Skill Thuỷ lên quái, để 2 hệ
    # Skill không lệch nhau ở cùng 1 cơ chế nền.
    focus_used = duel.consume_focus(bot, caster_id)
    if focus_used:
        base_percent *= (1 + duel.FOCUS_DAMAGE_BONUS)

    skill_for_babel = skill_data_for_babel(skill)
    effects = skill.get("special_effects") or []
    # ⚡ execute_low_hp — đọc %HP HIỆN TẠI của quái (TRƯỚC đòn đầu), cùng công thức nhánh
    # Skill Thuỷ lên quái (cogs/personal_skills.py) và PvP (_apply_damage_special_effects()).
    execute_eff = next((e for e in effects if e["type"] == "execute_low_hp"), None)
    if execute_eff is not None and mob["max_hp"] > 0 and (mob["hp"] / mob["max_hp"]) <= execute_eff.get("threshold", 0.3):
        base_percent *= (1 + execute_eff.get("bonus", 0.0))
    multi_eff = next((e for e in effects if e["type"] == "multi_hit"), None)
    hit_count = multi_eff.get("hit_count", 1) if multi_eff else 1
    per_hit_percent = base_percent / max(1, hit_count)
    pierce_block = any(e["type"] == "pierce_block" for e in effects)
    # 💥 SÁT THƯƠNG CHUẨN — skill có cờ "true_damage" (chỉ katana_10) VÀ đang cầm Starforged
    # Katana (data/weapons.py::TRUE_DAMAGE_WEAPON_KEYS). Đọc theo skill GỐC, không phải bản
    # skill_for_babel; Skill Song Vũ Khí không có cờ nên luôn False.
    true_damage = _is_true_damage(bot, caster_id, skill)

    total_damage = 0
    last_hit: dict = {}
    per_hit_damages: list[int] = []  # sát thương THỰC TẾ từng hit riêng lẻ, xem "hits" bên dưới.
    for _ in range(max(1, hit_count)):
        last_hit = babel.resolve_player_hit_on_mob(
            mob, per_hit_percent, player_level, r,
            pierce_block=pierce_block, bot=bot, attacker_id=caster_id,
            skill_data=skill_for_babel, true_damage=true_damage,
        )
        total_damage += last_hit["damage"]
        per_hit_damages.append(last_hit["damage"])
        if not babel.is_mob_alive(mob):
            break  # quái đã gục — N-1 đòn phụ còn lại không cần đánh tiếp.

    counter_armed = _arm_school_counters(bot, caster_id, gate["class_key"], effects)   # 🌊 Thủy Thần Lưu

    result = dict(last_hit)
    result.update({
        "ok": True,
        "counter_armed": counter_armed,
        "action": "kynang",
        "resource": "stamina",
        "skill_key": skill_key,
        "skill_name": skill["name"],
        "class_key": gate["class_key"],
        "weapon_name": gate["weapon_name"],
        "stamina_cost": gate["stamina_cost"],
        "stamina_left": gate["stamina_left"],
        "stamina_cap": gate["stamina_cap"],
        "mastery_level": gate["mastery_level"],
        "weapon_mastery": duel.grant_weapon_mastery(bot, caster_id),
        "level_xp": user_level.add_personal_skill_xp(bot, caster_id, "duel_cast"),
        "focus_used": focus_used,
        "hit_count": hit_count,
        "true_damage": true_damage,
        "damage": total_damage,
        "hits": per_hit_damages,  # MỚI: breakdown từng hit, dùng cho embed !kynang lên quái (xem cogs/personal_skills.py).
        "mob_killed": not babel.is_mob_alive(mob),
    })
    return result


def use_weapon_skill(bot, caster_id: int, target_id: int, skill_key: str, in_duel: bool,
                      rng: "random.Random | None" = None) -> dict:
    """Thi triển 1 Skill Vũ Khí — CÙNG CHỮ KÝ tinh thần với
    core/personal_skill_duel.py::cast_skill() để Cog gọi qua đúng 1 nhánh `/kynang`
    chung, KHÔNG cần thêm lệnh riêng. Trả về:
        {"ok": False, "reason": "not_in_duel", "skill_name": str | None}
        {"ok": False, "reason": "unknown_skill"}
        {"ok": False, "reason": "no_weapon"} — slot "weapon" đang trống.
        {"ok": False, "reason": "wrong_weapon_class", "need_class": str,
         "have_class": str | None, "skill_name": str}
        {"ok": False, "reason": "mastery_too_low", "mastery_level": int, "required": int,
         "skill_name": str}
        {"ok": False, "reason": "not_enough_stamina", "cost": int, "stamina_now": int,
         "skill_name": str}
        {"ok": True, "action": "kynang", "resource": "stamina", "skill_key": str,
         "skill_name": str, "class_key": str, "weapon_name": str,
         "stamina_cost": int, "stamina_left": int, "stamina_cap": int,
         "mastery_level": int, "weapon_mastery": dict | None,
         + toàn bộ field kết quả của _apply_damage_special_effects() ("damage",
         "evaded", "blocked", "hp_before", "hp_after", "target_cap"...)}
    """
    if not in_duel:
        skill = get_skill_by_key(skill_key)
        return {"ok": False, "reason": "not_in_duel", "skill_name": skill["name"] if skill else None}

    gate = prepare_weapon_skill(bot, caster_id, skill_key)
    if not gate["ok"]:
        return gate

    skill = gate["skill"]
    class_key = gate["class_key"]
    weapon_name = gate["weapon_name"]
    mastery_level = gate["mastery_level"]
    cost = gate["stamina_cost"]
    stamina_left = gate["stamina_left"]
    base_percent = gate["base_percent"]

    # 🎯 Tái dùng NGUYÊN pipeline sát thương của /kynang thường — cộng cả dmg_base của
    # Skill LẪN dmg cố định của vũ khí đang trang bị (xem docstring đầu file). Import
    # trễ để tránh import vòng (personal_skill_duel.py có thể import equipment.py).
    from core import personal_skill_duel as duel

    # 💥 SÁT THƯƠNG CHUẨN (PvP) — skill có cờ "true_damage" (chỉ katana_10) VÀ đang cầm
    # Starforged Katana -> truyền xuống pipeline, bỏ qua Block/Khiên phép/Golem/Giáp/Khiên đồ
    # của mục tiêu (xem core/personal_skill_duel.py::_resolve_incoming()).
    true_damage = _is_true_damage(bot, caster_id, skill)
    hit = duel._apply_damage_special_effects(
        bot, caster_id, target_id, base_percent, skill["special_effects"],
        rng, dot_source=skill["name"], skill_data=skill, true_damage=true_damage,
    )

    weapon_mastery_result = duel.grant_weapon_mastery(bot, caster_id)
    _cur, stamina_cap = stamina.get_stamina(bot, caster_id)

    # 🌊 Thủy Thần Lưu: thế phản NỀN cho mọi skill kiếm (counter_stance của skill đã được gài trong
    # _apply_damage_special_effects() ở trên). Không ghi đè thế phản mạnh hơn.
    from core import sword_path as _swp
    _basic_counter = _swp.school_basic_counter(bot, caster_id, class_key, "skill")
    if _basic_counter > getattr(bot, "duel_counter_state", {}).get(caster_id, 0.0):
        duel.arm_counter(bot, caster_id, _basic_counter)
        hit["counter_armed"] = max(hit.get("counter_armed", 0.0), _basic_counter)

    hit.update({
        "ok": True,
        "action": "kynang",
        "resource": "stamina",
        "skill_key": skill_key,
        "skill_name": skill["name"],
        "class_key": class_key,
        "weapon_name": weapon_name,
        "stamina_cost": cost,
        "stamina_left": stamina_left,
        "stamina_cap": stamina_cap,
        "mastery_level": mastery_level,
        "weapon_mastery": weapon_mastery_result,
        "true_damage": true_damage,
        "damage": hit["total_damage"],
    })
    return hit