"""core/sword_path.py  (BẢN v7 — Cấp 7 Thần Cấp / ghế thần theo lưu phái, Cấp 2 + MPKK, Cấp 3 thầy NPC + học thêm lưu phái, Cấp 4 QTT, Cấp 5 Vương Cấp / Tranh Danh, Cấp 6 Thánh Cấp / Thử Thánh)

Logic THUẦN (KHÔNG import discord/config, KHÔNG tự save) cho Con Đường Kiếm Sĩ — hiện hoàn
thiện Cấp 1 "Kiếm Thuật Sơ Cấp". Giải thích quy luật: data/sword_path.py.

Giáo án KHÔNG còn là danh mục chọn sẵn. Nó là kinh nghiệm đã đúc kết của người đi trước:
trọng tâm luyện (emphasis) + độ chín (depth) + giọng dạy (mode) + có uốn nắn không (adaptive).

State: `bot.player_sword_path` : dict[user_id, record]
    record = {"talent": str, "learner_style": str, "classes": {class_key: cs}}
    cs = {
        "stage": int,        # 1 = đang học Sơ Cấp; 2 = đã tốt nghiệp Sơ Cấp
        "xp": float,         # điểm nhập môn ở Cấp hiện tại
        "sessions": int,     # tổng số buổi luyện đã làm ở trường phái này (CÔNG SỨC)
        "log": {pillar: float},   # công sức đã rải lên từng trụ cột (LỊCH SỬ LUYỆN THẬT)
        "source": None | {"kind": "self"}
                       | {"kind": "npc", "teacher": key}
                       | {"kind": "player", "author": uid, "plan": {...}},
                  # (MỚI) nguồn chọn CHỦ ĐỘNG có thêm: "since" (epoch giây), "since_sessions" (số buổi
                  # lúc chọn), "switched" (đây có phải lần ĐỔI không -> chịu thời gian thích nghi).
                  # Nguồn "self" do train_session tự gán ngầm KHÔNG có các key này -> đổi tự do 1 lần.
        "written": None | {...}   # giáo án do CHÍNH người chơi đúc kết (để truyền lại)
    }
    plan = {"emphasis": {pillar: w}, "depth": float, "mode": str, "adaptive": bool, ...}

RÀNG BUỘC NGUỒN HỌC (MỚI, hằng số ở data/sword_path.py): đổi nguồn phải qua cooldown + đủ số buổi
(switch_block), thầy NPC phải đủ điều kiện nhận học trò (teacher_gate), sư đồ giữa người chơi có giới
hạn học trò/độ chín/vòng tròn (check_learn), và vừa đổi nguồn thì chịu thời gian thích nghi
(adaptation_factor, đã nhân sẵn vào analyze()["multiplier"]). HỌC PHÍ bằng Goll (core/goll.py): thầy NPC
theo TEACHERS[...]["tuition"] (tiền bị huỷ), thầy người chơi theo độ chín giáo án (chuyển vào ví thầy).

Tích hợp: core/equipment.py::gain_weapon_mastery_exp() nhân EXP với training_multiplier();
core/storage.py lưu/nạp player_sword_path.
"""
import random
import time

from core import game_time
from data import sword_path as sp
from data import sword_path_stage2 as s2
from data import sword_path_stage3 as s3
from data import sword_path_stage4 as s4
from data import sword_path_stage5 as s5
from data import sword_path_stage6 as s6
from data import sword_path_stage7 as s7

MAX_TIMESKIP_DAYS = 3650

# ---------------------------------------------------------------- v3: CẤP 2
# Cùng MỘT bộ máy (giáo án / thầy / độ chín / thích nghi / học phí) cho cả 2 cấp; chỉ khác BỘ DỮ LIỆU
# theo cấp (_stage_cfg): trụ cột, hướng đi trường phái, danh sách thầy, log, giáo án đã đúc kết.
#   - log2 / written2 tách khỏi log / written của Cấp 1. Số buổi Cấp 2 = sum(log2) (mỗi buổi cộng đúng 1
#     đơn vị công sức đã chuẩn hoá) nên KHÔNG cần field mới.
#   - Khi tốt nghiệp Cấp 1: source bị RESET (thầy/giáo án Cấp 1 không dùng được cho Cấp 2).
#   - Cấp 3: thầy NPC (data/sword_path_stage3.py::STAGE3_TEACHERS, lọc theo lưu phái), học thêm lưu phái
#     (learn_additional_school) khi đã luyện chín lưu phái hiện tại; schools_mastered giữ các lưu phái cũ.


# ---------------------------------------------------------------- state
def _store(bot) -> dict:
    store = getattr(bot, "player_sword_path", None)
    if store is None:
        store = {}
        bot.player_sword_path = store
    return store


def _weighted_pick(table: dict[str, dict], rng) -> str:
    keys = list(table.keys())
    return rng.choices(keys, weights=[table[k]["weight"] for k in keys], k=1)[0]


def roll_talent(rng=random) -> str:
    return _weighted_pick(sp.TALENTS, rng)


def roll_learner_style(rng=random) -> str:
    return _weighted_pick(sp.LEARNER_STYLES, rng)


def get_record(bot, user_id: int, create: bool = True, rng=random) -> dict | None:
    """Hồ sơ Con Đường Kiếm Sĩ. Lần đầu tự roll Thiên Phú + Kiểu Học rồi GIỮ CỐ ĐỊNH."""
    store = _store(bot)
    rec = store.get(user_id)
    if rec is None:
        if not create:
            return None
        rec = {"talent": roll_talent(rng), "learner_style": roll_learner_style(rng),
               "mana_trait": s2.roll_mana_trait(rng), "classes": {}}
        store[user_id] = rec
    rec.setdefault("mana_trait", s2.DEFAULT_MANA_TRAIT)   # save cũ: không bị "bài xích" oan
    rec.setdefault("sword_title", None)            # Cấp 5+: danh hiệu tự đặt {"keyword","name"}
    rec.setdefault("title_keywords_found", [])     # từ khoá loại "found" đã lục được
    return rec


def _cs(rec: dict, class_key: str, create: bool = False) -> dict | None:
    cs = rec["classes"].get(class_key)
    if cs is None and create:
        cs = {"stage": 1, "xp": 0.0, "sessions": 0, "log": {}, "source": None, "written": None}
        rec["classes"][class_key] = cs
    if cs is not None:   # vá record cũ chưa có field Cấp 2
        cs.setdefault("log2", {})
        cs.setdefault("log3", {})
        cs.setdefault("written2", None)
        cs.setdefault("written3", None)
        cs.setdefault("school", sp.DEFAULT_SWORD_SCHOOL)
        cs.setdefault("schools_mastered", [])
        cs.setdefault("last_effort", None)
        cs.setdefault("last_self_effort", None)   # chỉ buổi TỰ LUYỆN (không lẫn giáo án thầy) — /lenh "lặp lại" đọc cái này
        cs.setdefault("last_trained_at", None)
        cs.setdefault("mpkk_combat_used", False)
        cs.setdefault("instinct", 0.0)
        cs.setdefault("signs_seen", [])
        cs.setdefault("awakened", False)
        cs.setdefault("block_revealed", False)
        # Cấp 4 (Siêu Cấp) + Quang Tốc Trảm — tích từ Cấp 3 nên setdefault cho mọi record
        cs.setdefault("log4", {})
        cs.setdefault("written4", None)
        cs.setdefault("qtt_instinct", 0.0)
        cs.setdefault("qtt_signs_seen", [])
        cs.setdefault("qtt_awakened", False)
        cs.setdefault("luu_mastery", 0.0)
        cs.setdefault("phan_don_mastery", 0.0)
        cs.setdefault("luu_signs_seen", [])
        cs.setdefault("promotion_path", None)
        cs.setdefault("super_duel_wins", [])
        cs.setdefault("special_pending", False)
        # Cấp 5 (Vương Cấp) — pha_khuon tích từ Cấp 4; da_tinh/hop_luu chỉ có nghĩa từ Cấp 5
        cs.setdefault("log5", {})
        cs.setdefault("written5", None)
        cs.setdefault("pha_khuon", 0.0)
        cs.setdefault("pha_khuon_signs_seen", [])
        cs.setdefault("da_tinh", 0.0)
        cs.setdefault("da_tinh_signs_seen", [])
        cs.setdefault("hop_luu", 0.0)
        cs.setdefault("hop_luu_signs_seen", [])
        cs.setdefault("king_path", None)
        cs.setdefault("title_match_wins", [])
        cs.setdefault("title_match_lost_at", None)
        # Cấp 6 (Thánh Cấp) — arts6 tích từ Cấp 5 (bí kỹ tối thượng, thanh ẩn 0..100); còn lại chỉ có nghĩa từ Cấp 5/6
        cs.setdefault("log6", {})
        cs.setdefault("written6", None)
        cs.setdefault("arts6", {})
        cs.setdefault("arts6_signs_seen", [])
        cs.setdefault("saint_path", None)
        cs.setdefault("saint_trial_wins", [])
        cs.setdefault("saint_trial_lost_at", None)
        cs.setdefault("saint_title_declined", False)
        # Cấp 7 (Thần Cấp) — saint_since quyết định "Kiếm Thánh lên Thánh sớm nhất"; còn lại chỉ có nghĩa với thần
        cs.setdefault("saint_since", None)
        cs.setdefault("god_path", None)
        cs.setdefault("god_ordinal", None)
        cs.setdefault("god_since", None)
        cs.setdefault("god_granted_by", None)
        cs.setdefault("god_trial_wins", [])
        cs.setdefault("god_trial_lost_at", None)
        cs.setdefault("god_lost_at", None)
        cs.setdefault("god_lost_reason", None)
    return cs


def _stage_cfg(stage: int, school_key: str | None = None) -> dict:
    """Bộ dữ liệu theo cấp. Đọc lazily để hằng số data đổi là ăn ngay."""
    if stage == 2:
        return {"keys": s2.PILLAR_KEYS_S2, "pillars": s2.PILLARS_S2, "ideal": s2.SCHOOL_IDEAL_S2,
                "teachers": s2.STAGE2_TEACHERS, "log": "log2", "written": "written2",
                "need": float(sp.STAGE2_XP_REQUIRED),
                "base_xp": float(getattr(sp, "STAGE2_BASE_XP_PER_SESSION", sp.STAGE1_BASE_XP_PER_SESSION)),
                "mastery_exp": getattr(sp, "STAGE2_MASTERY_EXP_PER_SESSION", sp.STAGE1_MASTERY_EXP_PER_SESSION)}
    if stage == 3:
        school_key = school_key if school_key in sp.SWORD_SCHOOLS else sp.DEFAULT_SWORD_SCHOOL
        return {"keys": s3.PILLAR_KEYS_S3, "pillars": s3.PILLARS_S3,
            "ideal": {class_key: s3.SCHOOL_IDEALS_S3[school_key]
                  for class_key in sp.SWORD_PATH_CLASSES},
            "teachers": s3.STAGE3_TEACHERS, "log": "log3", "written": "written3",
                "need": float(sp.STAGE3_XP_REQUIRED), "base_xp": float(sp.STAGE3_BASE_XP_PER_SESSION),
                "mastery_exp": sp.STAGE3_MASTERY_EXP_PER_SESSION}
    if stage == 4:
        school_key = school_key if school_key in s4.SCHOOL_IDEALS_S4 else sp.DEFAULT_SWORD_SCHOOL
        return {"keys": s4.PILLAR_KEYS_S4, "pillars": s4.PILLARS_S4,
                "ideal": {class_key: s4.SCHOOL_IDEALS_S4[school_key] for class_key in sp.SWORD_PATH_CLASSES},
                "teachers": s4.STAGE4_TEACHERS, "log": "log4", "written": "written4",
                "need": float(getattr(sp, "STAGE4_XP_REQUIRED", 6600)),
                "base_xp": float(getattr(sp, "STAGE4_BASE_XP_PER_SESSION", 3)),
                "mastery_exp": getattr(sp, "STAGE4_MASTERY_EXP_PER_SESSION", sp.STAGE3_MASTERY_EXP_PER_SESSION)}
    if stage >= 6:
        school_key = school_key if school_key in s6.SCHOOL_IDEALS_S6 else sp.DEFAULT_SWORD_SCHOOL
        return {"keys": s6.pillar_keys_for(school_key), "pillars": s6.pillars_for(school_key),
                "ideal": {class_key: s6.ideal_for(school_key) for class_key in sp.SWORD_PATH_CLASSES},
                "teachers": s6.STAGE6_TEACHERS, "log": "log6", "written": "written6",
                "need": float(s6.STAGE6_XP_REQUIRED), "base_xp": float(s6.STAGE6_BASE_XP_PER_SESSION),
                "mastery_exp": s6.STAGE6_MASTERY_EXP_PER_SESSION}
    if stage >= 5:
        school_key = school_key if school_key in s5.SCHOOL_IDEALS_S5 else sp.DEFAULT_SWORD_SCHOOL
        return {"keys": s5.PILLAR_KEYS_S5, "pillars": s5.PILLARS_S5,
                "ideal": {class_key: s5.SCHOOL_IDEALS_S5[school_key] for class_key in sp.SWORD_PATH_CLASSES},
                "teachers": s5.STAGE5_TEACHERS, "log": "log5", "written": "written5",
                "need": float(sp.STAGE5_XP_REQUIRED), "base_xp": float(sp.STAGE5_BASE_XP_PER_SESSION),
                "mastery_exp": sp.STAGE5_MASTERY_EXP_PER_SESSION}
    return {"keys": sp.PILLAR_KEYS, "pillars": sp.PILLARS, "ideal": sp.SCHOOL_IDEAL,
            "teachers": sp.TEACHERS, "log": "log", "written": "written",
            "need": float(sp.SWORD_PATH_STAGES[0]["xp_required"]),
            "base_xp": float(sp.STAGE1_BASE_XP_PER_SESSION),
            "mastery_exp": sp.STAGE1_MASTERY_EXP_PER_SESSION}


def _teacher(key) -> tuple[dict | None, int]:
    """(dữ liệu thầy, cấp của thầy) — (None, 0) nếu không có."""
    if key in sp.TEACHERS:
        return sp.TEACHERS[key], 1
    if key in s2.STAGE2_TEACHERS:
        return s2.STAGE2_TEACHERS[key], 2
    if key in s3.STAGE3_TEACHERS:
        return s3.STAGE3_TEACHERS[key], 3
    if key in s4.STAGE4_TEACHERS:
        return s4.STAGE4_TEACHERS[key], 4
    return None, 0


def teachers_for(stage: int, class_key: str, school_key: str | None = None) -> list[str]:
    """Khoá thầy NPC của `stage` dạy được `class_key` (Cấp 3: lọc thêm theo lưu phái) — cog dựng danh sách."""
    if stage == 3:
        return s3.s3_teachers_for(class_key, school_key)
    if stage == 4:
        return [k for k, t in s4.STAGE4_TEACHERS.items()
                if class_key in t["classes"] and s3.teacher_teaches_school(t, school_key)]
    return [k for k, t in _stage_cfg(stage)["teachers"].items() if class_key in t["classes"]]


def stage_sessions(cs: dict) -> int:
    """Số buổi đã luyện Ở CẤP HIỆN TẠI (Cấp 2: = tổng log2, vì mỗi buổi cộng đúng 1 đơn vị công sức)."""
    if cs["stage"] >= 6:
        return int(round(sum(cs.get("log6", {}).values())))
    if cs["stage"] >= 5:
        return int(round(sum(cs.get("log5", {}).values())))
    if cs["stage"] == 4:
        return int(round(sum(cs.get("log4", {}).values())))
    if cs["stage"] == 3:
        return int(round(sum(cs.get("log3", {}).values())))
    if cs["stage"] == 2:
        return int(round(sum(cs.get("log2", {}).values())))
    return cs["sessions"]


def _source_valid(cs: dict, src: dict | None) -> bool:
    """Nguồn học còn hợp với CẤP hiện tại không (thầy/giáo án Cấp 1 không dùng cho Cấp 2)."""
    if not src:
        return True
    kind = src.get("kind")
    if cs["stage"] >= 6 and s6.STAGE6_FORCE_SELF_TRAINING:
        return kind == "self"          # Thánh Cấp: không còn giáo trình nào
    if cs["stage"] >= 5 and s5.STAGE5_FORCE_SELF_TRAINING:
        return kind == "self"          # Vương Cấp: sư phụ hết bài để dạy
    if kind == "npc":
        return _teacher(src.get("teacher"))[1] == cs["stage"]
    if kind == "player":
        return isinstance(src.get("plan"), dict) and int(src["plan"].get("stage", 1)) == cs["stage"]
    return True


def sword_stage(bot, user_id: int, class_key: str, strict: bool = False) -> int | None:
    """Cấp Kiếm Thuật của `class_key` để truyền vào weapon_skills.unlocked_skills(..., stage=...) /
    skill_lock_reason(). None = KHÔNG chặn (chưa tham gia con đường này; đúng quy ước bản trước để khỏi
    nerf save cũ). strict=True: người chưa có record coi như Cấp 1 (đóng kẽ hở 'né chặn')."""
    if class_key not in sp.SWORD_PATH_CLASSES:
        return None
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return 1 if strict else None
    return int(cs["stage"])


def sword_school(bot, user_id: int, class_key: str) -> str | None:
    """Lưu phái đã chọn cho đúng trường phái vũ khí; None trước khi đạt Thượng Cấp."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or cs.get("stage", 1) < 3:
        return None
    school = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    return school if school in sp.SWORD_SCHOOLS else sp.DEFAULT_SWORD_SCHOOL


def set_mana_trait(bot, user_id: int, trait_key: str) -> bool:
    """Admin/sự kiện: gán Thể Chất Ma Lực ('thong_thuong' | 'bai_xich')."""
    if trait_key not in s2.MANA_TRAITS:
        return False
    get_record(bot, user_id)["mana_trait"] = trait_key
    return True


def set_talent(bot, user_id: int, talent_key: str, learner_style: str | None = None) -> bool:
    """Admin/sự kiện: gán Thiên Phú (và tuỳ chọn Kiểu Học). False nếu key sai."""
    if talent_key not in sp.TALENTS:
        return False
    if learner_style is not None and learner_style not in sp.LEARNER_STYLES:
        return False
    rec = get_record(bot, user_id)
    rec["talent"] = talent_key
    if learner_style is not None:
        rec["learner_style"] = learner_style
    return True


def available_schools() -> list[dict]:
    """Danh sách lưu phái Thượng Cấp để Cog dựng dropdown."""
    return [{"key": key, **value} for key, value in sp.SWORD_SCHOOLS.items()]


def record_mpkk_combat_use(bot, user_id: int, class_key: str) -> None:
    """Mark that this weapon path's MPKK was used in an actual combat resolution."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if cs and cs.get("stage") == 2 and cs.get("awakened"):
        cs["mpkk_combat_used"] = True


def stage3_advancement_status(bot, user_id: int, class_key: str) -> dict:
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or cs.get("stage") != 2:
        return {"eligible": False, "xp_ready": False, "awakened": False, "combat_used": False}
    xp_ready = s2.stage2_xp_full(cs)
    awakened = bool(cs.get("awakened"))
    combat_used = bool(cs.get("mpkk_combat_used"))
    return {"eligible": xp_ready and awakened and combat_used,
            "xp_ready": xp_ready, "awakened": awakened, "combat_used": combat_used}


def advance_to_stage3(bot, user_id: int, class_key: str, school_key: str) -> dict:
    """Thăng Trung Cấp -> Thượng Cấp cho đúng trường phái sau khi đủ XP và thức tỉnh MPKK."""
    if school_key not in sp.SWORD_SCHOOLS:
        return {"ok": False, "reason": "invalid_school"}
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if cs is None:
        return {"ok": False, "reason": "no_progress"}
    if cs.get("stage") != 2:
        return {"ok": False, "reason": "wrong_stage", "stage": cs.get("stage")}
    status = stage3_advancement_status(bot, user_id, class_key)
    if not status["eligible"]:
        return {
            "ok": False, "reason": "stage3_requirements",
            "xp": cs.get("xp", 0.0), "required": sp.STAGE2_XP_REQUIRED,
            **status,
        }
    cs["stage"] = 3
    cs["xp"] = 0.0
    cs["log3"] = {}
    cs["written3"] = None
    cs["school"] = school_key
    cs["source"] = {"kind": "self"}
    return {"ok": True, "stage": 3, "school": school_key,
            "school_name": sp.SWORD_SCHOOLS[school_key]["name"]}


def choose_stage3_school(bot, user_id: int, class_key: str, school_key: str) -> dict:
    """Đổi lưu phái trước khi đã luyện công sức Thượng Cấp; không reset tiến độ khác."""
    if school_key not in sp.SWORD_SCHOOLS:
        return {"ok": False, "reason": "invalid_school"}
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if cs is None or cs.get("stage") != 3:
        return {"ok": False, "reason": "wrong_stage"}
    if stage_sessions(cs) > 0 or cs.get("xp", 0) > 0:
        return {"ok": False, "reason": "school_locked"}
    cs["school"] = school_key
    return {"ok": True, "school": school_key, "school_name": sp.SWORD_SCHOOLS[school_key]["name"]}


def sword_schools_known(bot, user_id: int, class_key: str) -> list[str]:
    """Mọi lưu phái đã đạt/đang học ở Thượng Cấp của `class_key` (đã thành thục trước, đang học sau).
    Rỗng trước Thượng Cấp. core/weapon_skills nên dùng hàm này thay cho sword_school() để kiểm school_req."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or cs.get("stage", 1) < 3:
        return []
    known = [k for k in cs.get("schools_mastered", []) if k in sp.SWORD_SCHOOLS]
    cur = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    if cur in sp.SWORD_SCHOOLS and cur not in known:
        known.append(cur)
    return known


def second_school_status(bot, user_id: int, class_key: str) -> dict:
    """Điều kiện học thêm lưu phái (kiểu Paul): đang Cấp 3 và đã luyện chín lưu phái hiện tại."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or cs.get("stage") != 3:
        return {"eligible": False, "reason": "wrong_stage"}
    known = sword_schools_known(bot, user_id, class_key)
    if len(known) >= s3.MAX_SCHOOLS:
        return {"eligible": False, "reason": "all_schools_known", "known": known}
    ready = float(cs.get("xp", 0.0)) >= float(sp.STAGE3_XP_REQUIRED)
    return {"eligible": ready, "reason": None if ready else "current_not_mastered", "known": known,
            "xp": cs.get("xp", 0.0), "required": sp.STAGE3_XP_REQUIRED,
            "available": [k for k in sp.SWORD_SCHOOLS if k not in known]}


def learn_additional_school(bot, user_id: int, class_key: str, school_key: str) -> dict:
    """Học thêm một lưu phái Thượng Cấp. Lưu phái hiện tại chuyển vào schools_mastered (giữ skill),
    lưu phái mới bắt đầu từ 0 xp/log3, nguồn học về tự luyện (thầy cũ thuộc lưu phái khác)."""
    if school_key not in sp.SWORD_SCHOOLS:
        return {"ok": False, "reason": "invalid_school"}
    status = second_school_status(bot, user_id, class_key)
    if status["reason"] == "wrong_stage":
        return {"ok": False, "reason": "wrong_stage"}
    if school_key in status.get("known", []):
        return {"ok": False, "reason": "already_known"}
    if not status["eligible"]:
        return {"ok": False, **{k: v for k, v in status.items() if k != "eligible"}}
    cs = _cs(get_record(bot, user_id, create=False), class_key)
    mastered = list(cs.get("schools_mastered", []))
    cur = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    if cur not in mastered:
        mastered.append(cur)
    cs["schools_mastered"] = mastered
    cs["school"] = school_key
    cs["xp"] = 0.0
    cs["log3"] = {}
    cs["written3"] = None
    cs["last_effort"] = None
    cs["last_self_effort"] = None
    cs["source"] = {"kind": "self"}
    return {"ok": True, "school": school_key, "school_name": sp.SWORD_SCHOOLS[school_key]["name"],
            "mastered": mastered, "known": sword_schools_known(bot, user_id, class_key)}


# ---------------------------------------------------------------- toán học nền
def _normalize(vec: dict[str, float], stage: int = 1, school_key: str | None = None) -> dict[str, float]:
    keys = _stage_cfg(stage, school_key)["keys"]
    total = sum(max(0.0, vec.get(p, 0.0)) for p in keys)
    if total <= 0:
        return {p: 1.0 / len(keys) for p in keys}
    return {p: max(0.0, vec.get(p, 0.0)) / total for p in keys}


def clean_effort(raw, stage: int = 1, school_key: str | None = None) -> dict[str, float] | None:
    """Chuẩn hoá "công sức của 1 buổi tự luyện" do người chơi/AI mô tả: chỉ nhận trụ cột hợp
    lệ, trọng số là số dương (kẹp <= 1), rồi chuẩn về tổng 1. None nếu chẳng còn gì hợp lệ.
    Hàm THUẦN — dùng cả ở validate của prompt AI lẫn train_session (không tin đầu vào)."""
    if not isinstance(raw, dict):
        return None
    out: dict[str, float] = {}
    pillars = _stage_cfg(stage, school_key)["pillars"]
    for key, val in raw.items():
        if key not in pillars:
            continue
        try:
            w = float(val)
        except (TypeError, ValueError):
            continue
        if w != w or w <= 0:          # NaN hoặc <= 0
            continue
        out[key] = min(1.0, w)
    total = sum(out.values())
    return {k: w / total for k, w in out.items()} if total > 0 else None


def direction_score(emphasis: dict[str, float], class_key: str, stage: int = 1,
                    school_key: str | None = None) -> float:
    """0..1 — trọng tâm luyện khớp hướng đi của trường phái đến đâu."""
    cfg = _stage_cfg(stage, school_key)
    ideal = cfg["ideal"][class_key]
    l1 = sum(abs(emphasis.get(p, 0.0) - ideal[p]) for p in cfg["keys"])
    alignment = 1.0 - 0.5 * l1
    return max(0.0, min(1.0, (alignment - sp.DIRECTION_FLOOR) / (1.0 - sp.DIRECTION_FLOOR)))


def compute_depth(sessions: int, mastery_level: int) -> float:
    """Độ chín 0..1 = 50% công sức (số buổi luyện) + 50% trình độ (Thông Thạo)."""
    a = min(1.0, sessions / sp.DEPTH_FULL_SESSIONS)
    b = min(1.0, max(0, mastery_level - 1) / max(1, sp.DEPTH_FULL_MASTERY - 1))
    return 0.5 * a + 0.5 * b


def _mastery_level(bot, user_id: int, class_key: str) -> int:
    """Đọc thẳng bot.player_weapon_mastery (cùng dữ liệu core/equipment.py) — không import
    equipment để khỏi vòng phụ thuộc."""
    return int(getattr(bot, "player_weapon_mastery", {}).get(user_id, {}).get(class_key, {}).get("level", 1))


def _ideal_bias_mix(class_key: str, bias: tuple[str, float] | None, stage: int = 1,
                    school_key: str | None = None) -> dict[str, float]:
    cfg = _stage_cfg(stage, school_key)
    ideal = dict(cfg["ideal"][class_key])
    if not bias:
        return ideal
    pillar, k = bias
    return _normalize({p: (1 - k) * ideal[p] + (k if p == pillar else 0.0) for p in cfg["keys"]}, stage, school_key)


# ---------------------------------------------------------------- dựng "giáo án đang dùng"
def teacher_plan(teacher_key: str, class_key: str, school_key: str | None = None) -> dict:
    """Giáo án mà thầy NPC thực tế truyền cho `class_key`. Ngoài các trường phái thầy từng
    luyện: chỉ dạy nền tảng chung (đều các trụ cột) và kinh nghiệm giảm một nửa.
    Cấp 3: `school_key` là lưu phái học trò đang theo; thầy không dạy lưu phái đó cũng bị coi là ngoài sở trường."""
    t, tstage = _teacher(teacher_key)
    sk = school_key if tstage >= 3 else None
    in_school = class_key in t["classes"] and (tstage < 3 or s3.teacher_teaches_school(t, sk))
    if in_school:
        emphasis, depth = _ideal_bias_mix(class_key, t["bias"], tstage, sk), t["depth"]
    else:
        emphasis, depth = _normalize({}, tstage, sk), t["depth"] * sp.TEACHER_OFFSCHOOL_DEPTH_MULT
    plan = {"emphasis": emphasis, "depth": depth, "mode": t["mode"], "adaptive": t["adaptive"],
            "in_school": in_school, "label": t["name"]}
    if tstage >= 3:
        plan["school"] = sk if sk in sp.SWORD_SCHOOLS else sp.DEFAULT_SWORD_SCHOOL
    return plan


def self_plan(bot, user_id: int, rec: dict, class_key: str, cs: dict) -> dict:
    """Tự luyện: giáo án CHÍNH LÀ lịch sử luyện thật của mình. Giọng = theo kiểu học của mình."""
    mastery = _mastery_level(bot, user_id, class_key)
    stage = cs["stage"]
    school_key = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    return {"emphasis": _normalize(cs[_stage_cfg(stage, school_key)["log"]], stage, school_key),
            "depth": compute_depth(stage_sessions(cs), mastery),
            "mode": sp.LEARNER_STYLES[rec["learner_style"]]["writes_mode"],
            "adaptive": False, "in_school": True, "label": "Tự luyện", "school": school_key}


def active_plan(bot, user_id: int, class_key: str) -> tuple[dict, str] | None:
    """(plan, kind) đang áp dụng cho `class_key`; None nếu người chơi chưa luyện theo con đường này."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or (cs["source"] is None and cs["sessions"] == 0):
        return None
    src = cs["source"] or {"kind": "self"}
    if not _source_valid(cs, src):      # nguồn của Cấp cũ -> coi như tự luyện (train_session sẽ reset hẳn)
        return self_plan(bot, user_id, rec, class_key, cs), "self"
    if src["kind"] == "npc" and _teacher(src.get("teacher"))[0]:
        return teacher_plan(src["teacher"], class_key, cs.get("school")), "npc"
    if src["kind"] == "player" and isinstance(src.get("plan"), dict):
        return dict(src["plan"], label=src["plan"].get("label", "Người đi trước")), "player"
    return self_plan(bot, user_id, rec, class_key, cs), "self"


# ---------------------------------------------------------------- công thức tốc độ
def compute_fit(learner_style: str, class_key: str, plan: dict, stage: int = 1) -> dict:
    direction = direction_score(plan["emphasis"], class_key, stage, plan.get("school"))
    depth_eff = sp.DEPTH_FLOOR + (1.0 - sp.DEPTH_FLOOR) * max(0.0, min(1.0, plan["depth"]))
    mode_fit = sp.MODE_FIT[plan["mode"]][learner_style]
    if plan.get("adaptive"):
        mode_fit = max(mode_fit, sp.ADAPTIVE_MODE_FLOOR)
    fit = max(0.0, min(1.0, direction * depth_eff * mode_fit))
    return {"fit": fit, "direction": direction, "depth_eff": depth_eff, "mode_fit": mode_fit}


def speed_multiplier(talent_key: str, fit: float) -> float:
    t = sp.TALENTS[talent_key]["mult"]
    talent_eff = t if t < 1.0 else 1.0 + (t - 1.0) * (sp.TALENT_LEAK + (1.0 - sp.TALENT_LEAK) * fit)
    return talent_eff * (sp.CURRICULUM_FLOOR + sp.CURRICULUM_SPAN * fit)


def fit_band(fit: float) -> str:
    """'tot' | 'vua' | 'kem' — đúng band mà sword_train_story.build_train_story(fit_band=...) cần."""
    return "tot" if fit >= sp.FIT_GOOD else "kem" if fit < sp.FIT_BAD else "vua"


def verdict(talent_key: str, fit: float) -> str:
    tm = sp.TALENTS[talent_key]["mult"]
    tb = "cao" if tm >= sp.TALENT_HIGH_MULT else "thap" if tm <= sp.TALENT_LOW_MULT else "vua"
    return sp.VERDICTS[(tb, fit_band(fit))]


def _reasons_and_hint(parts: dict, plan: dict, class_key: str, stage: int = 1) -> tuple[list[str], str | None]:
    reasons = []
    if parts["direction"] < 0.5:
        reasons.append("Lối luyện đang lệch khỏi hướng đi của trường phái này.")
    if parts["depth_eff"] < 0.6:
        reasons.append("Kinh nghiệm phía sau giáo án còn non — cần thêm công sức.")
    if parts["mode_fit"] < 0.5:
        reasons.append("Cách truyền đạt không hợp với kiểu học của bạn.")
    if not plan.get("in_school", True):
        reasons.append("Người dạy chưa từng luyện trường phái này.")
    cfg = _stage_cfg(stage, plan.get("school"))
    ideal = cfg["ideal"][class_key]
    worst = max(cfg["keys"], key=lambda p: ideal[p] - plan["emphasis"].get(p, 0.0))
    deficit = ideal[worst] - plan["emphasis"].get(worst, 0.0)
    hint = None
    if deficit >= sp.HINT_MIN_DEFICIT:
        pl = cfg["pillars"][worst]
        hint = f"Cảm giác cho thấy phần **{pl['name']}** ({pl['hint']}) còn bị bỏ ngỏ."
    return reasons, hint


def _stamp(cs: dict, src: dict) -> dict:
    """Đóng dấu nguồn mới. GỌI TRƯỚC khi gán cs["source"] (còn thấy nguồn cũ để biết có phải
    'đổi' hay chỉ là lần chọn đầu -> chỉ 'đổi' mới bị phạt thích nghi)."""
    prev = cs.get("source")
    src["since"] = time.time()
    src["since_sessions"] = cs["sessions"]
    src["switched"] = bool(prev and "since" in prev)
    return src


def switch_block(cs: dict, now: float | None = None) -> dict | None:
    """None nếu được phép đổi nguồn; ngược lại dict lỗi."""
    src = cs.get("source")
    if not src or "since" not in src:
        return None
    # (đã BỎ cooldown đổi nguồn — chỉ còn kiểm tra số buổi tối thiểu bên dưới)
    trained = cs["sessions"] - int(src.get("since_sessions", cs["sessions"]))
    if trained < sp.SOURCE_MIN_SESSIONS_BEFORE_SWITCH:
        return {"ok": False, "reason": "switch_need_sessions",
                "need": sp.SOURCE_MIN_SESSIONS_BEFORE_SWITCH, "have": max(0, trained)}
    return None


def adaptation_factor(cs: dict) -> tuple[float, int]:
    """(hệ số nhân, số buổi thích nghi còn lại). (1.0, 0) nếu không đang thích nghi."""
    src = cs.get("source") or {}
    if not src.get("switched"):
        return 1.0, 0
    left = sp.ADAPT_SESSIONS - (cs["sessions"] - int(src.get("since_sessions", cs["sessions"])))
    return (sp.ADAPT_MULT, left) if left > 0 else (1.0, 0)


def teacher_gate(bot, user_id: int, teacher_key: str) -> dict | None:
    """None nếu đủ điều kiện được thầy NPC nhận; ngược lại dict lỗi."""
    t, _ts = _teacher(teacher_key)
    need_lv = int(t.get("min_level", 1))
    if need_lv > 1:
        try:
            from core import user_level   # import trễ chống vòng
            have = user_level.get_level(bot, user_id)
        except Exception:
            have = need_lv                # không tra được Level -> không chặn oan
        if have < need_lv:
            return {"ok": False, "reason": "teacher_locked_level", "need": need_lv, "have": have}
    npc_key, need_aff = t.get("npc_key"), int(t.get("min_affinity", 0))
    if npc_key and need_aff > 0:
        st = getattr(bot, "npc_player_state", {}).get(user_id) or {}
        have = int((st.get("affinity") or {}).get(npc_key, 0))
        if have < need_aff:
            return {"ok": False, "reason": "teacher_locked_affinity", "need": need_aff, "have": have}
    return None


def teacher_tuition(teacher_key: str) -> int:
    """Học phí (Đồng) của thầy NPC."""
    return max(0, int(_teacher(teacher_key)[0].get("tuition", 0)))


def mentor_fee(depth: float) -> int:
    """Học phí (Đồng) học trò trả thầy người chơi — càng chín càng đắt (xem data: MENTOR_TUITION_BASE)."""
    return int(sp.MENTOR_TUITION_BASE * (0.5 + max(0.0, min(1.0, float(depth)))))


def _written(cs: dict | None, stage: int) -> dict | None:
    """Giáo án đã đúc kết của `cs` cho ĐÚNG cấp `stage` (None nếu chưa có / lệch cấp)."""
    w = cs and cs.get(_stage_cfg(stage, cs.get("school"))["written"])
    return w if w and int(w.get("stage", 1)) == stage else None


def learn_fee(bot, author_id: int, class_key: str, stage: int = 1) -> int:
    """Học phí hiện tại để học theo giáo án đã đúc kết (của cấp `stage`) của `author_id` (0 nếu chưa có)."""
    rec = get_record(bot, author_id, create=False)
    cs = rec and _cs(rec, class_key)
    w = _written(cs, stage)
    return mentor_fee(w.get("depth", 0.0)) if w else 0


def afford_block(bot, user_id: int, fee: int) -> dict | None:
    """None nếu đủ Goll trả `fee` Đồng; ngược lại dict lỗi cannot_afford."""
    if fee <= 0:
        return None
    from core import goll   # import trễ chống vòng
    have = goll.get_goll(bot, user_id)
    if have < fee:
        return {"ok": False, "reason": "cannot_afford", "need": fee, "have": have}
    return None


def _pay(bot, user_id: int, fee: int, pay_to: int | None = None) -> None:
    """Trừ `fee` Đồng của người học; nếu có `pay_to` thì chuyển vào ví người đó (thầy người chơi),
    không thì tiền bị huỷ (thầy NPC). GỌI SAU KHI đã qua afford_block."""
    if fee <= 0:
        return
    from core import goll
    goll.add_goll(bot, user_id, -fee)
    if pay_to is not None:
        goll.add_goll(bot, pay_to, fee)


def count_students(bot, author_id: int, class_key: str, exclude_uid: int | None = None, stage: int = 1) -> int:
    """Số học trò ĐANG theo giáo án Cấp `stage` của `author_id` ở `class_key` (chưa tốt nghiệp cấp đó)."""
    n = 0
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        if uid in (author_id, exclude_uid):
            continue
        cs = (rec.get("classes") or {}).get(class_key)
        src = cs and cs.get("source")
        if src and src.get("kind") == "player" and src.get("author") == author_id and cs.get("stage", 1) == stage:
            n += 1
    return n


def analyze(bot, user_id: int, class_key: str) -> dict | None:
    """Báo cáo đầy đủ cho lối luyện hiện tại; None nếu chưa luyện theo con đường này.
    (MỚI) multiplier đã nhân hệ số THÍCH NGHI khi vừa đổi nguồn — train_session() và
    training_multiplier() đều đọc multiplier từ đây nên tự đồng bộ, không phải sửa thêm."""
    ap = active_plan(bot, user_id, class_key)
    if ap is None:
        return None
    plan, kind = ap
    rec = get_record(bot, user_id, create=False)
    cs = _cs(rec, class_key)
    stage = cs["stage"] if cs else 1
    parts = compute_fit(rec["learner_style"], class_key, plan, stage)
    reasons, hint = _reasons_and_hint(parts, plan, class_key, stage)
    adapt, left = adaptation_factor(cs) if cs else (1.0, 0)
    if left > 0:
        reasons = list(reasons) + [f"🔄 Đang làm quen nguồn học mới — tiến bộ giảm còn ×{adapt:g} trong **{left}** buổi nữa."]
    return {**parts, "stage": stage, "kind": kind, "label": plan.get("label"), "depth": plan["depth"], "mode": plan["mode"],
            "multiplier": speed_multiplier(rec["talent"], parts["fit"]) * adapt, "adapt": adapt,
            "verdict": verdict(rec["talent"], parts["fit"]), "reasons": reasons, "hint": hint}


def training_multiplier(bot, user_id: int, class_key: str) -> float:
    """Hệ số nhân EXP Thông Thạo của `class_key` (hook trong core/equipment.py).
    1.0 nếu: không phải kiếm phái / chưa luyện theo con đường này (NO_PLAN_MULTIPLIER) /
    đã qua Cấp 6 (đợi Cấp 7). Cấp 1 và Cấp 2 dùng chung công thức (khác bộ dữ liệu theo cấp)."""
    if class_key not in sp.SWORD_PATH_CLASSES:
        return 1.0
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return sp.NO_PLAN_MULTIPLIER
    if cs["stage"] not in (1, 2, 3, 4, 5, 6, 7):
        return 1.0
    info = analyze(bot, user_id, class_key)
    return sp.NO_PLAN_MULTIPLIER if info is None else info["multiplier"]


# ---------------------------------------------------------------- chọn nguồn học
def _open_class(bot, user_id: int, class_key: str):
    if class_key not in sp.SWORD_PATH_CLASSES:
        return None, None, {"ok": False, "reason": "not_sword_class"}
    rec = get_record(bot, user_id)
    cs = _cs(rec, class_key, create=True)
    stage = sp.get_stage(cs["stage"])
    if cs["stage"] < s6.STAGE and (not stage or not stage["implemented"]):   # Cấp 6 do s6 đảm nhiệm
        return None, None, {"ok": False, "reason": "stage_not_open"}
    if not _source_valid(cs, cs.get("source")):
        cs["source"] = None              # vừa lên cấp: thầy/giáo án cấp cũ không còn dùng được
    return rec, cs, None


def choose_teacher(bot, user_id: int, class_key: str, teacher_key: str, enforce: bool = True) -> dict:
    """Theo học một thầy NPC. Đổi thầy KHÔNG mất điểm/log đã tích, nhưng phải đủ điều kiện được
    nhận (teacher_gate), không đổi liên tục (switch_block) và chịu thời gian thích nghi."""
    if _teacher(teacher_key)[0] is None:
        return {"ok": False, "reason": "bad_teacher"}
    rec, cs, err = _open_class(bot, user_id, class_key)
    if err:
        return err
    tstage = _teacher(teacher_key)[1]
    if cs["stage"] >= 5:
        return {"ok": False, "reason": "no_teachers_at_stage"}   # Vương Cấp: sư phụ hết bài để dạy
    if tstage < cs["stage"]:
        return {"ok": False, "reason": "teacher_too_low"}
    if tstage > cs["stage"]:
        return {"ok": False, "reason": "teacher_too_high"}    # thầy Cấp 2 chỉ nhận người đã Sơ Cấp xong
    cur = cs.get("source") or {}
    if cur.get("kind") == "npc" and cur.get("teacher") == teacher_key:
        return {"ok": False, "reason": "same_source"}
    fee = teacher_tuition(teacher_key)
    if enforce:   # enforce=False CHỈ dùng cho _self_test / công cụ Admin: bỏ qua khoá Level + học phí
        gate = teacher_gate(bot, user_id, teacher_key)
        if gate:
            return gate
    block = switch_block(cs)
    if block:
        return block
    if enforce:
        poor = afford_block(bot, user_id, fee)
        if poor:
            return poor
        _pay(bot, user_id, fee)          # thầy NPC: tiền bị huỷ khỏi nền kinh tế
    else:
        fee = 0
    cs["source"] = _stamp(cs, {"kind": "npc", "teacher": teacher_key})
    return {"ok": True, "switched": cs["source"]["switched"], "fee": fee,
            "analysis": analyze(bot, user_id, class_key)}


def go_self_study(bot, user_id: int, class_key: str) -> dict:
    rec, cs, err = _open_class(bot, user_id, class_key)
    if err:
        return err
    if (cs.get("source") or {}).get("kind") == "self" and "since" in cs["source"]:
        return {"ok": False, "reason": "same_source"}
    block = switch_block(cs)
    if block:
        return block
    cs["source"] = _stamp(cs, {"kind": "self"})
    return {"ok": True, "switched": cs["source"]["switched"], "analysis": analyze(bot, user_id, class_key)}


def compile_plan(bot, user_id: int, class_key: str) -> dict:
    """Đúc kết giáo án từ LỊCH SỬ LUYỆN THẬT CỦA CẤP HIỆN TẠI (để truyền lại). Cấp 1 -> cs["written"],
    Cấp 2 -> cs["written2"] (giáo án Cấp 1 cũ vẫn giữ để dạy người mới). Đúc lại = cập nhật.
    Giáo án Cấp 2 ghi thêm `awakened`: người đã thức tỉnh MPKK dạy -> học trò tích bản năng nhanh hơn."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if class_key not in sp.SWORD_PATH_CLASSES:
        return {"ok": False, "reason": "not_sword_class"}
    if cs and cs["stage"] not in (1, 2, 3, 4):
        return {"ok": False, "reason": "stage_not_open"}
    n = stage_sessions(cs) if cs else 0
    if not cs or n < sp.COMPILE_MIN_SESSIONS:
        return {"ok": False, "reason": "not_enough_experience", "need": sp.COMPILE_MIN_SESSIONS, "have": n}
    stage = cs["stage"]
    cfg = _stage_cfg(stage, cs.get("school") if cs else None)
    mastery = _mastery_level(bot, user_id, class_key)
    plan = {
        "emphasis": _normalize(cs[cfg["log"]], stage, cs.get("school")),
        "depth": compute_depth(n, mastery),
        "mode": sp.LEARNER_STYLES[rec["learner_style"]]["writes_mode"],
        "adaptive": mastery >= sp.PLAYER_ADAPTIVE_MASTERY,
        "in_school": True, "author": user_id, "sessions": n, "mastery_level": mastery,
        "stage": stage,
    }
    if stage == 2:
        plan["awakened"] = bool(cs["awakened"])
    elif stage >= 3:
        plan["school"] = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
        plan["qtt"] = bool(cs.get("qtt_awakened"))   # người đã thành thục QTT dạy -> học trò lĩnh ngộ nhanh hơn
    cs[cfg["written"]] = plan
    return {"ok": True, "plan": plan, "direction": direction_score(
        plan["emphasis"], class_key, stage, plan.get("school"),
    )}


def check_learn(bot, student_id: int, author_id: int, class_key: str) -> dict | None:
    """DRY-RUN mọi điều kiện học từ người chơi (không ghi gì) — cog gọi TRƯỚC khi gửi lời xin,
    tránh bắt người kia bấm Đồng ý rồi mới báo lỗi. learn_from_player() gọi lại lúc chốt."""
    if student_id == author_id:
        return {"ok": False, "reason": "self"}
    s_rec = get_record(bot, student_id, create=False)
    s_cs = s_rec and _cs(s_rec, class_key)
    stage = s_cs["stage"] if s_cs else 1          # học trò ở cấp nào thì học giáo án đúng cấp đó
    a_rec = get_record(bot, author_id, create=False)
    a_cs = a_rec and _cs(a_rec, class_key)
    plan = _written(a_cs, stage)
    if not plan:
        return {"ok": False, "reason": "author_has_no_plan"}
    if plan.get("depth", 0.0) < sp.MENTOR_MIN_DEPTH:
        return {"ok": False, "reason": "mentor_too_green"}
    a_src = a_cs.get("source") or {}
    if a_src.get("kind") == "player" and a_src.get("author") == student_id:
        return {"ok": False, "reason": "mentor_cycle"}          # A học B mà B lại học A
    if s_cs:
        cur = s_cs.get("source") or {}
        if cur.get("kind") == "player" and cur.get("author") == author_id:
            return {"ok": False, "reason": "same_source"}
    if count_students(bot, author_id, class_key, exclude_uid=student_id, stage=stage) >= sp.MENTOR_MAX_STUDENTS:
        return {"ok": False, "reason": "mentor_full", "cap": sp.MENTOR_MAX_STUDENTS}
    if s_cs:
        block = switch_block(s_cs)
        if block:
            return block
    return afford_block(bot, student_id, mentor_fee(plan.get("depth", 0.0)))


def learn_from_player(bot, student_id: int, author_id: int, class_key: str) -> dict:
    """Học theo giáo án đã đúc kết của người đi trước (Cog PHẢI xin người đó Đồng ý trước).
    Chép SNAPSHOT (người viết đúc lại sau này không đổi giáo án của học trò)."""
    err = check_learn(bot, student_id, author_id, class_key)
    if err:
        return err
    rec, cs, err = _open_class(bot, student_id, class_key)
    if err:
        return err
    written = _written(_cs(get_record(bot, author_id, create=False), class_key), cs["stage"])
    snap = {**written, "emphasis": dict(written["emphasis"]), "label": "Người đi trước"}
    fee = mentor_fee(snap.get("depth", 0.0))
    _pay(bot, student_id, fee, pay_to=author_id)     # chuyển thẳng vào ví thầy (check_learn đã kiểm đủ tiền)
    cs["source"] = _stamp(cs, {"kind": "player", "author": author_id, "plan": snap})
    return {"ok": True, "switched": cs["source"]["switched"], "fee": fee,
            "analysis": analyze(bot, student_id, class_key)}


# ---------------------------------------------------------------- luyện tập
def _instinct_teacher(plan: dict, kind: str, cs: dict) -> dict | None:
    """Thầy 'đã thức tỉnh' (nhân bản năng học trò). NPC: theo data; người chơi: cờ awakened của giáo án."""
    if kind == "npc":
        return _teacher((cs.get("source") or {}).get("teacher"))[0]
    if kind == "player":
        return {"awakened": bool(plan.get("awakened")), "qtt": bool(plan.get("qtt"))}
    return None


def _advanced_session(rec: dict, cs: dict, stage: int, school_key: str, *, plan_kind, effort: dict,
                      rng, plan: dict, ideal: dict | None = None) -> dict:
    """Phần riêng của buổi luyện Cấp 3 / 4 / 5: tích Lĩnh Ngộ Quang Tốc (QTT), Lưu + Phản Đòn (Thủy Thần),
    roll thức tỉnh QTT, xét lên Siêu Cấp (Cấp 3 -> 4); Cấp 4: tích Phá Khuôn; Cấp 5: Phá Khuôn + Hợp Lưu + Dã Tính.
    Cấp 4 -> 5 KHÔNG xảy ra ở đây mà qua trận Tranh Danh (record_duel_win). Các thanh ẩn không trả ra (chỉ chữ dấu hiệu)."""
    kind, info = plan_kind
    signs, qtt_now, ldp_signs, promoted_now, path = [], False, [], False, None
    pk_signs, hl_signs, dt_signs = [], [], []
    if not cs.get("qtt_awakened"):
        g = s4.qtt_instinct_gain(talent_key=rec["talent"], mode=plan["mode"], effort_shares=effort,
                                 teacher=_instinct_teacher(plan, kind, cs), self_train=(kind == "self"),
                                 adapt_mult=info["adapt"])
        cs["qtt_instinct"] = min(s4.QTT_INSTINCT_MAX, float(cs.get("qtt_instinct", 0.0)) + g)
        signs = s4.new_qtt_signs(cs["qtt_instinct"], cs["qtt_signs_seen"])
        cs["qtt_signs_seen"].extend(m for m, _t in signs)
        if s4.roll_qtt_awakening(cs["qtt_instinct"]):
            cs["qtt_awakened"], qtt_now = True, True
    if stage == 3 and school_key == "thuy_than":
        s4.add_luu_phan_don(cs, rec["talent"], effort, adapt_mult=info["adapt"])
        new = s4.new_luu_phan_don_signs(cs, cs["luu_signs_seen"])
        cs["luu_signs_seen"].extend(sid for sid, _t in new)
        ldp_signs = [t for _sid, t in new]
    if stage in (4, 5):   # Phá Khuôn: lệch khỏi giáo án chuẩn thì tích nhanh (xem data/sword_path_stage5.py)
        cs["pha_khuon"] = min(s5.PHA_KHUON_MAX, float(cs.get("pha_khuon", 0.0)) + s5.pha_khuon_gain(
            talent_key=rec["talent"], mode=plan["mode"], effort_shares=effort, ideal=ideal, stage=stage,
            self_train=(kind == "self"), adapt_mult=info["adapt"]))
        new = s5.new_pha_khuon_signs(cs["pha_khuon"], cs["pha_khuon_signs_seen"])
        cs["pha_khuon_signs_seen"].extend(m for m, _t in new)
        pk_signs = [t for _m, t in new]
    if stage >= 5:
        cs["hop_luu"] = min(s5.HOP_LUU_MAX, float(cs.get("hop_luu", 0.0)) + s5.hop_luu_gain(
            talent_key=rec["talent"], effort_shares=effort, adapt_mult=info["adapt"]))
        new = s5.new_hop_luu_signs(cs["hop_luu"], cs["hop_luu_signs_seen"])
        cs["hop_luu_signs_seen"].extend(m for m, _t in new)
        hl_signs = [t for _m, t in new]
        if stage == 5:   # Thánh Cấp: Dã Tính GIỮ NGUYÊN (không tụt nữa)
            cs["da_tinh"] = s5.da_tinh_after_session(cs.get("da_tinh", 0.0), mode=plan["mode"], effort_shares=effort,
                                                     self_train=True)
            dt_signs, cs["da_tinh_signs_seen"] = s5.da_tinh_fading_signs(cs["da_tinh"], cs["da_tinh_signs_seen"])
    art_signs, arts_mastered = [], []
    if stage in (5, 6):   # Bí Kỹ Tối Thượng: chỉ tích bằng tự luyện (Cấp 5 chậm hơn x0.5, tự đổi khoá trụ 5 -> 6)
        s6.seed_arts(cs)
        got = s6.add_art_progress(cs, school_key, rec["talent"], effort)
        arts_mastered = [s6.arts_for(school_key)[k]["name"] for k in got["mastered"]]
        new = s6.new_art_signs(cs)
        cs["arts6_signs_seen"].extend(sid for sid, _t in new)
        art_signs = [t for _sid, t in new]
    if stage == 3:
        path = s4.promotion_path(cs)
        if path:
            s4.apply_promotion(cs, path)
            cs["source"] = None          # thầy/giáo án Cấp 3 không dùng cho Cấp 4
            promoted_now = True
    return {"advanced_practice": True, "school": school_key, "signs": signs,
            "qtt_awakened_now": qtt_now, "luu_phan_don_signs": ldp_signs,
            "promoted_now": promoted_now, "promotion_path": path if promoted_now else cs.get("promotion_path"),
            "qtt_stuck": s4.is_stuck_at_peak_s3(cs) if stage == 3 else False,
            "source_reset": promoted_now,
            # Cấp 4/5 — chỉ chữ, KHÔNG số (cog nối vào khung "Giữa buổi" qua extra_signs())
            "pha_khuon_signs": pk_signs, "hop_luu_signs": hl_signs, "da_tinh_fading_signs": dt_signs,
            "title_match_ready": s5.is_title_candidate(cs) if stage == 4 else False,
            "stuck_at_peak_s4": s5.is_stuck_at_peak_s4(cs) if stage == 4 else False,
            # Cấp 5/6 — Thánh Cấp: chỉ chữ + tên bí kỹ vừa làm chủ, KHÔNG số
            "art_signs": art_signs, "arts_mastered_now": arts_mastered,
            "saint_trial_ready": s6.is_saint_candidate(cs, rec["talent"]) if stage == 5 else False,
            "stuck_at_peak_s6": s6.is_stuck_at_peak_s6(cs) if stage == 6 else False}


# ⚔️ LUYỆN TƯỞNG TƯỢNG: không CẦM TRÊN TAY (slot weapon/weapon_2) vũ khí đúng lớp -> vẫn luyện được nhưng chỉ bằng
# tưởng tượng (XP nhân hệ số này, không cộng EXP Thông Thạo vũ khí). Có kiếm đúng lớp trên tay = luyện bình thường.
IMAGINATION_XP_MULT = 0.4


def holds_class_weapon(bot, user_id: int, class_key: str) -> bool:
    """True nếu đang CẦM (tay chính hoặc tay phụ) vũ khí đúng `class_key`. Lỗi tra cứu -> True (không phạt nhầm)."""
    try:
        from core import equipment as _eq   # import trễ chống vòng
        from data.weapons import get_weapon
        state = _eq.get_equipped(bot, user_id)
        for slot in ("weapon", "weapon_2"):
            raw = state.get(slot)
            w = get_weapon(raw) if raw else None
            if w and w.get("class_key") == class_key:
                return True
        return False
    except Exception:
        return True


def train_session(bot, user_id: int, class_key: str, focus: str | None = None,
                  base_xp: float | None = None, effort: dict | None = None, rng=random) -> dict:
    """1 buổi luyện Cấp 1~5 (theo cs["stage"]; Cấp 5 luôn tự luyện). Caller tự trừ Stamina/cooldown TRƯỚC và
    save_state SAU (hoặc dùng try_train() để có sẵn cooldown).
      - Có thầy/người đi trước: công sức rải theo emphasis của giáo án (`focus`/`effort` bị bỏ qua).
      - Tự luyện: BẮT BUỘC `effort` (dict trụ cột CỦA CẤP HIỆN TẠI -> trọng số, xem clean_effort)
        HOẶC `focus` (1 trụ cột).
    Công sức ghi vào log (Cấp 1) / log2 (Cấp 2) -> nguyên liệu để đúc kết giáo án.
    Cấp 2 thêm: tích Bản Năng Ma Lực, dấu hiệu mơ hồ, roll thức tỉnh MPKK, tiết lộ thể chất bài xích.
    Cấp 2 đủ XP + đã thức tỉnh + đã dùng MPKK trong trận: đặt res["ready_stage3"]; người chơi tự chọn lưu phái."""
    rec, cs, err = _open_class(bot, user_id, class_key)
    if err:
        return err
    stage = min(int(cs["stage"]), s6.STAGE)   # Thần Cấp (7) vẫn tự luyện như Thánh: XP/bí kỹ/thông thạo tiếp tục tích
    rec["last_class_key"] = class_key
    if stage not in (1, 2, 3, 4, 5, 6):
        return {"ok": False, "reason": "wrong_stage"}
    school_key = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    cfg = _stage_cfg(stage, school_key)
    if cs["source"] is None:
        cs["source"] = {"kind": "self"}
    kind = cs["source"]["kind"]

    if kind == "self":
        cleaned = clean_effort(effort, stage, school_key)
        if cleaned is not None:
            effort = cleaned
        elif focus in cfg["pillars"]:
            effort = {focus: 1.0}
        else:
            return {"ok": False, "reason": "need_focus"}
    else:
        effort = active_plan(bot, user_id, class_key)[0]["emphasis"]

    info = analyze(bot, user_id, class_key)   # tốc độ TRƯỚC khi buổi này ghi vào log
    imagination = not holds_class_weapon(bot, user_id, class_key)   # không cầm kiếm đúng lớp -> luyện tưởng tượng
    gained = (cfg["base_xp"] if base_xp is None else base_xp) * info["multiplier"]
    if imagination:
        gained *= IMAGINATION_XP_MULT
    if stage == 5 and base_xp is None:   # đoạn Vương -> Thánh: tự luyện hệ số cao (không còn giáo trình nào lên được Thánh)
        gained *= s6.STAGE5_SELF_TRAIN_XP_MULT
    need = cfg["need"]

    cs["sessions"] += 1
    cs["last_trained_at"] = time.time()
    cs["last_effort"] = dict(effort)
    if kind == "self":
        cs["last_self_effort"] = dict(effort)
    for p, w in effort.items():
        cs[cfg["log"]][p] = cs[cfg["log"]].get(p, 0.0) + w
    cs["xp"] = min(need, cs["xp"] + gained)

    graduated, mentor_bonus, source_reset = False, None, False
    res2 = {}
    if stage == 1:
        graduated = cs["xp"] >= need
        if graduated:
            src = cs["source"]
            if sp.MENTOR_GRADUATION_BONUS_DONG > 0 and src.get("kind") == "player" \
                    and src.get("author") not in (None, user_id):
                from core import goll   # import trễ chống vòng
                goll.add_goll(bot, src["author"], sp.MENTOR_GRADUATION_BONUS_DONG)
                mentor_bonus = {"author": src["author"], "amount": sp.MENTOR_GRADUATION_BONUS_DONG}
            cs["stage"], cs["xp"] = 2, 0.0
            cs["source"], source_reset = None, True   # thầy/giáo án Cấp 1 không dùng cho Cấp 2
    elif stage == 2:
        plan, _k = active_plan(bot, user_id, class_key)
        signs, awakened_now, block_now = [], False, False
        if not cs["awakened"]:
            inst = s2.instinct_gain(
                talent_key=rec["talent"], mode=plan["mode"], effort_shares=effort,
                mana_trait=rec["mana_trait"], teacher=_instinct_teacher(plan, kind, cs),
                self_train=(kind == "self"), adapt_mult=info["adapt"])
            cs["instinct"] = min(s2.INSTINCT_MAX, cs["instinct"] + inst)
            signs = s2.new_signs(cs["instinct"], cs["signs_seen"])
            cs["signs_seen"].extend(m for m, _t in signs)
            if s2.roll_awakening(cs["instinct"], rec["mana_trait"], rng):
                cs["awakened"], awakened_now = True, True
        if s2.block_should_reveal(stage_sessions(cs), rec["mana_trait"], cs["block_revealed"]):
            cs["block_revealed"], block_now = True, True
        res2 = {"signs": signs, "awakened_now": awakened_now, "block_revealed_now": block_now,
            "stuck_at_peak": s2.is_stuck_at_peak(cs),
            "ready_stage3": stage3_advancement_status(bot, user_id, class_key)["eligible"]}
    else:
        res2 = _advanced_session(rec, cs, stage, school_key, plan_kind=(kind, info), effort=effort, rng=rng,
                                 plan=active_plan(bot, user_id, class_key)[0], ideal=cfg["ideal"][class_key])

    seated = fill_god_seats(bot, school_key) if cs["stage"] == s6.STAGE else []   # Thủy Thánh vừa đủ điều kiện -> kế vị nếu ghế trống
    if seated:
        res2 = {**res2, "god_seated": seated}
    mastery_exp = s7.STAGE7_MASTERY_EXP_PER_SESSION if cs["stage"] >= s7.STAGE else cfg["mastery_exp"]
    mastery = None
    if mastery_exp > 0 and not imagination:   # tay không: không có vũ khí để tăng Thông Thạo
        from core import equipment as _eq   # import trễ chống vòng; hook tự nhân tốc độ
        mastery = _eq.gain_weapon_mastery_exp(bot, user_id, class_key, mastery_exp)
    # 🆕 XP Level (Hồn Thư) cho buổi luyện — trước đây luyện kiếm không cộng XP Level. Key cách luyện khớp
    # user_level.SWORD_TRAIN_XP_GAIN / hunger.TRAIN_HUNGER_DRAIN (self/he_thong/ban_nang/thuc_chien).
    from core import user_level   # import trễ chống vòng
    level_xp = user_level.add_sword_train_xp(bot, user_id, "self" if kind == "self" else info.get("mode"))
    return {"ok": True, "gained": gained, "progress": cs["xp"], "required": need, "stage": stage,
            "effort": dict(effort), "graduated": graduated, "source_reset": source_reset,
            "analysis": info, "mastery": mastery, "mentor_bonus": mentor_bonus, "level_xp": level_xp,
            "imagination": imagination, **res2}
    # (Cấp 3/4: res2 có thể ghi đè source_reset=True khi vừa lên Siêu Cấp)


def story_kwargs(bot, user_id: int, res: dict) -> dict:
    """Đổi kết quả train_session() thành kwargs cho data/sword_train_story.build_train_story().
    Caller tự thêm class_name, mastery_exp, costs, teacher_name. KHÔNG lộ thanh bản năng (chỉ chữ dấu hiệu)."""
    rec = get_record(bot, user_id, create=False)
    a = res["analysis"]
    return {"kind": a["kind"], "mode": a["mode"], "effort": res["effort"], "xp_gain": res["gained"],
            "fit_band": fit_band(a["fit"]), "talent_key": rec["talent"], "verdict": a["verdict"],
            "hint": a["hint"], "stage": res["stage"], "signs": res.get("signs"),
            "awakened_now": res.get("awakened_now", False),
            "block_revealed_now": res.get("block_revealed_now", False),
            "stuck_at_peak": res.get("stuck_at_peak", False),
            # Cấp 3/4 — Quang Tốc Trảm / Siêu Cấp (build_train_story đã nhận sẵn các tham số này)
            "qtt_awakened_now": res.get("qtt_awakened_now", False),
            "qtt_stuck": res.get("qtt_stuck", False),
            "promoted_now": res.get("promoted_now", False),
            "promotion_path": res.get("promotion_path") if res.get("promoted_now") else None,
            "luu_phan_don_signs": res.get("luu_phan_don_signs") or None}


def extra_signs(res: dict) -> list[str]:
    """Dấu hiệu CHỮ của Cấp 4/5/6 (Phá Khuôn, Hợp Lưu, Dã Tính suy giảm, Bí Kỹ Tối Thượng) — cog/story nối vào khung "Giữa buổi".
    Tách riêng khỏi story_kwargs() vì build_train_story chưa có tham số cho các loại dấu hiệu này."""
    return [*(res.get("pha_khuon_signs") or []), *(res.get("hop_luu_signs") or []),
            *(res.get("da_tinh_fading_signs") or []), *(res.get("art_signs") or [])]


# ---------------------------------------------------------------- Ma Pháp Kiếm Kỹ (đọc cho core chiến đấu)
def mpkk_awakened(bot, user_id: int, class_key: str) -> bool:
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    return bool(cs and cs["stage"] >= 2 and cs["awakened"])


def stage3_combat_modifiers(bot, user_id: int, class_key: str) -> dict[str, float]:
    """Small, earned combat bonuses from Stage 3 practice (+ Vương Cấp từ Cấp 5); neutral before practice.

    2 nguồn: (1) trụ cột đã luyện (Thể Lực/Bước Tiến/Liên Hoàn/Vô Niệm) theo log3 + tiến độ;
    (2) ĐẶC TRƯNG TỪNG LƯU PHÁI (s3.SCHOOL_TRAITS): lưu phái đang luyện theo tiến độ thật, lưu phái đã
    thành thục ở mức cố định — KHÔNG phụ thuộc log3, nên vừa học lưu phái mới (log3 rỗng) thì bonus của
    các lưu phái cũ vẫn còn. Khoá trả về: damage_mult, speed_mult, combo_mult, stamina_cost_mult, counter_mult."""
    neutral = {"damage_mult": 1.0, "speed_mult": 1.0, "combo_mult": 1.0, "stamina_cost_mult": 1.0,
               "counter_mult": 1.0}
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or cs.get("stage", 1) < 3:
        return neutral
    log = cs.get("log3") or {}
    total = sum(max(0.0, float(value)) for value in log.values())
    # Siêu Cấp (stage >= 4) đã luyện chín lưu phái Cấp 3 -> giữ nguyên thưởng đầy (xp đã reset về 0 cho Cấp 4).
    progress = 1.0 if cs["stage"] >= 4 else max(0.0, min(1.0, float(cs.get("xp", 0.0)) / sp.STAGE3_XP_REQUIRED))
    if total > 0:
        share = {key: max(0.0, float(log.get(key, 0.0))) / total for key in s3.PILLAR_KEYS_S3}
    else:
        share = {key: 0.0 for key in s3.PILLAR_KEYS_S3}
    school = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    mastered = cs.get("schools_mastered", [])

    def school_share(key: str) -> float:
        """Đang luyện: theo tiến độ thật. Đã thành thục trước đó: mức cố định (s3.MASTERED_SCHOOL_BONUS_SHARE)."""
        if key == school:
            # Tiến độ luyện chín × mức chú trọng trụ cột "Tuyệt Kỹ Lưu Phái" (đạt lý tưởng 0.20 là đủ 100%,
            # bỏ bê thì còn 50%). Luyện chín cân bằng => 1.0, LỚN HƠN mức cố định của lưu phái đã thành thục.
            emphasis = min(1.0, share["luu_phai"] / 0.20)
            return progress * (0.5 + 0.5 * emphasis)
        return s3.MASTERED_SCHOOL_BONUS_SHARE if key in mastered else 0.0

    out = {
        "damage_mult": 1.0 + 0.12 * share["the_luc"] * progress,
        "speed_mult": 1.0 + 0.15 * share["buoc_tien"] * progress,
        "combo_mult": 1.0 + 0.12 * share["lien_hoan"] * progress,
        "stamina_cost_mult": 1.0 - 0.15 * share["vo_niem"] * progress,
        "counter_mult": 1.0,
    }
    for key, traits in s3.SCHOOL_TRAITS.items():
        weight = school_share(key)
        if weight <= 0:
            continue
        for stat, bonus in traits.items():
            out[stat] += bonus * weight
    if cs["stage"] >= 5:   # Vương Cấp: thưởng nền + mượn đặc trưng lưu phái chưa học theo Hợp Lưu
        for stat, bonus in s5.king_combat_modifiers(cs).items():
            out[stat] = out.get(stat, 1.0) + bonus
    if cs["stage"] >= 6:   # Thánh Cấp: cộng thêm thưởng nền + đặc trưng lưu phái + hiệu ứng từng bí kỹ
        for stat, bonus in s6.saint_combat_modifiers(cs).items():
            out[stat] = out.get(stat, 1.0) + bonus
    if cs["stage"] >= 7:   # Thần Cấp: cộng thêm lên cả Thánh (thần vẫn là Thánh)
        for stat, bonus in s7.god_combat_modifiers(cs).items():
            out[stat] = out.get(stat, 1.0) + bonus
    out["stamina_cost_mult"] = max(0.75, out["stamina_cost_mult"])
    out["counter_mult"] = min(s3.COUNTER_MULT_MAX, out["counter_mult"])
    return out


def school_counter_multiplier(bot, user_id: int) -> float:
    """Hệ số nhân thế PHẢN ĐÒN (Thủy Thần Lưu) — lấy cao nhất trong các trường phái kiếm đã lên Cấp 3.
    1.0 nếu chưa có lưu phái nào tác dụng. core/personal_skill_duel.py nhân vào giá trị counter_stance."""
    rec = get_record(bot, user_id, create=False)
    if not rec:
        return 1.0
    best = 1.0
    for class_key, cs in rec.get("classes", {}).items():
        if cs and cs.get("stage", 1) >= 3:
            best = max(best, stage3_combat_modifiers(bot, user_id, class_key)["counter_mult"])
    return best


def school_basic_counter(bot, user_id: int, class_key: str, action: str) -> float:
    """Thế phản NỀN của Thủy Thần Lưu cho Đánh Thường/Thủ Thế/Né Tránh/skill vũ khí (action: 'attack'|'block'|'evade'|'skill').
    0.0 nếu loại kiếm `class_key` chưa học Thủy Thần (kể cả lưu phái đã thành thục). Có học thì chạy ngay từ đầu Cấp 3
    (counter_mult >= 1.0), luyện/thành thục càng cao thì càng mạnh. Kẹp s3.COUNTER_VALUE_MAX."""
    if "thuy_than" not in sword_schools_known(bot, user_id, class_key):
        return 0.0
    base = s3.SCHOOL_BASIC_COUNTER.get(action, 0.0)
    if base <= 0:
        return 0.0
    mult = max(1.0, stage3_combat_modifiers(bot, user_id, class_key)["counter_mult"])
    return min(s3.COUNTER_VALUE_MAX, base * mult)


def mpkk_state(bot, user_id: int, class_key: str, mana_now: float, mana_cap: float) -> dict:
    """Trạng thái MPKK cho 1 trận. core chiến đấu nhân damage_mult vào PHẦN SÁT THƯƠNG GỐC của đòn kiếm,
    speed_mult vào tốc độ (né/ưu tiên lượt), và trừ drain_per_turn mana mỗi lượt duy trì.
    `turns` = số lượt duy trì được (0 = chưa thức tỉnh hoặc mana dưới ngưỡng kích hoạt)."""
    neutral = {"active": False, "damage_mult": 1.0, "speed_mult": 1.0, "turns": 0, "drain_per_turn": 0.0}
    if not mpkk_awakened(bot, user_id, class_key):
        return neutral
    turns = s2.mpkk_turns_sustainable(mana_now, mana_cap)
    if turns <= 0:
        return neutral
    drain = mana_cap * s2.MPKK_MANA_DRAIN_PCT
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if cs and cs.get("stage", 1) >= 6:   # Tối Ưu MPKK của Thánh Cấp: hao mana ít hơn
        drain *= s6.SAINT_MPKK_DRAIN_MULT
        turns = int(turns / s6.SAINT_MPKK_DRAIN_MULT)
    return {"active": True, "damage_mult": s2.MPKK_DAMAGE_MULT, "speed_mult": s2.MPKK_SPEED_MULT,
            "turns": turns, "drain_per_turn": drain}


# ---------------------------------------------------------------- Quang Tốc Trảm (đọc cho core chiến đấu)
def quang_toc_for_user(bot, user_id: int, class_key: str | None = None) -> bool:
    """True nếu người chơi đang dùng được Quang Tốc Trảm. class_key = lớp vũ khí ĐANG cầm
    (core/weapon_skills.equipped_weapon_class); None = chấp nhận bất kỳ trường phái đủ điều kiện."""
    return s4.quang_toc_active(get_record(bot, user_id, create=False), class_key)


def qtt_state(bot, user_id: int, class_key: str, mana_now: float, mana_cap: float) -> dict:
    """Trạng thái QTT cho 1 nhát (giống mpkk_state). active=False nếu chưa có QTT hoặc mana dưới ngưỡng."""
    neutral = {"active": False, "damage_mult": 1.0, "ignore_range": False, "block_pierce": 0.0,
               "drain": 0.0}
    rec = get_record(bot, user_id, create=False)
    if not s4.quang_toc_active(rec, class_key) or not s4.quang_toc_mana_ok(mana_now, mana_cap):
        return neutral
    return {"active": True, "damage_mult": s4.QTT_DAMAGE_MULT, "ignore_range": s4.QTT_IGNORE_RANGE,
            "block_pierce": s4.QTT_BLOCK_PIERCE, "drain": mana_cap * s4.QTT_MANA_DRAIN_PCT}


def _highest_class(rec: dict, keys: list[str], min_stage: int):
    """cs đầu tiên trong `keys` có stage >= min_stage (None nếu không có)."""
    return next((c for c in (_cs(rec, k) for k in keys if k in rec["classes"]) if c and c.get("stage", 1) >= min_stage), None)


def _king_count(bot, school_key: str) -> int:
    """Số NGƯỜI CHƠI đang là Kiếm Vương của lưu phái `school_key` (cho KING_SEATS_PER_SCHOOL)."""
    n = 0
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        if uid < 0:   # uid<0 = Bóng (shadow_duel) — không chiếm ghế
            continue
        if any(c and c.get("stage", 1) == 5 and c.get("school") == school_key for c in (rec.get("classes") or {}).values()):
            n += 1     # Thánh đã rời ghế Vương nên không chiếm ghế Vương nữa
    return n


def _saint_count(bot, school_key: str) -> int:
    """Số NGƯỜI CHƠI đang là Kiếm Thánh của lưu phái `school_key` (cho s6.SAINT_SEATS_PER_SCHOOL)."""
    n = 0
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        if uid < 0:   # uid<0 = Bóng (shadow_duel): Bóng Thánh KHÔNG được tính là Thánh thật
            continue
        if any(c and c.get("stage", 1) >= 6 and c.get("school") == school_key for c in (rec.get("classes") or {}).values()):
            n += 1
    return n


def title_match_cooldown_remaining(cs: dict | None) -> float:
    """Giây (thật) còn lại của cooldown sau khi THUA Tranh Danh; 0 nếu không bị chặn."""
    lost = cs and cs.get("title_match_lost_at")
    if lost is None or lost is False:
        return 0.0
    cd = game_time.real_seconds_for_server_days(s5.TITLE_MATCH_LOSS_COOLDOWN_WORLD_DAYS)
    return max(0.0, cd - (time.time() - float(lost)))


def record_duel_win(bot, winner_id: int, loser_id: int, class_key: str | None = None,
                    loser_class_key: str | None = None, ko: bool = False) -> dict:
    """Gọi từ core đấu ma pháp khi PvP tay đôi THẬT kết thúc (không dummy/quái). Xử lý 3 việc:
      1. Đường ĐẶC CÁCH Siêu Cấp (người thắng Cấp 3 hạ người Siêu Cấp + QTT) — như cũ.
      2. TRANH DANH Kiếm Vương (Cấp 5): người thắng là ứng viên Cấp 4 hạ một ứng viên khác / Kiếm Vương -> lên Cấp 5
         ngay (không cần duyệt). Người thua là ứng viên bị cooldown (title_match_lost_at). Hết ghế -> "no_seat".
      3. DÃ TÍNH của Vương (thắng/thua đều nuôi lại nanh vuốt).
    Trả {"recorded","promoted","class_key","promotion_path","reason","pending_approval","newly_pending",
         "title_match_recorded","king_promoted","king_class_key"} — caller save_state + gửi khung phong
    (Siêu: promotion_path="duel_champion"; Vương: king_promoted=True)."""
    out = {"recorded": False, "promoted": False, "class_key": None, "promotion_path": None, "reason": None,
           "pending_approval": False, "newly_pending": False,
           "title_match_recorded": False, "king_promoted": False, "king_class_key": None,
           "saint_trial_recorded": False, "saint_promoted": False, "saint_class_key": None,
           "god_seated": [], "god_promoted": False, "god_class_key": None, "god_school": None,
           "god_ordinal": None, "god_deposed": None}
    if winner_id == loser_id:
        return out
    if s4.SUPER_DUEL_KO_ONLY and not ko:
        out["reason"] = "not_ko"          # đầu hàng/hết giờ không tính (chống nhường trận)
        return out
    w_rec = get_record(bot, winner_id, create=False)
    l_rec = get_record(bot, loser_id, create=False)
    if not w_rec or not l_rec:
        return out
    # class_key: lớp thắng cuộc đang cầm; không rõ -> thử mọi lớp Cấp 3 của người thắng
    w_keys = [class_key] if class_key in w_rec["classes"] else [k for k in w_rec["classes"]]
    l_keys = [loser_class_key] if loser_class_key in l_rec["classes"] else [k for k in l_rec["classes"]]

    # (3) Dã Tính của Vương: va chạm thật nhóm lại lửa (chỉ KO thật; đã lọc ở trên)
    w_king, l_king = _highest_class(w_rec, w_keys, 5), _highest_class(l_rec, l_keys, 5)
    w_stage = max((int((_cs(w_rec, k) or {}).get("stage", 1)) for k in w_keys if k in w_rec["classes"]), default=1)
    l_stage = max((int((_cs(l_rec, k) or {}).get("stage", 1)) for k in l_keys if k in l_rec["classes"]), default=1)
    if w_king:
        w_king["da_tinh"] = s5.da_tinh_after_duel(w_king.get("da_tinh", 0.0), won=True, opponent_stage=l_stage)
    if l_king:
        l_king["da_tinh"] = s5.da_tinh_after_duel(l_king.get("da_tinh", 0.0), won=False, opponent_stage=w_stage)

    # (4) THỬ THÁNH (Cấp 5 -> 6): người thắng là Vương đủ tư cách hạ KO một Thánh / Vương đã học đủ lưu phái
    _saint_trial_duel(bot, w_rec, l_rec, w_keys, l_keys, loser_id, ko, out)

    # (5) TRANH DANH THẦN (Cấp 6 -> 7, Kiếm Thần Lưu / Bắc Thần Lưu): hạ KO một thần đương nhiệm cùng lưu phái
    _god_duel(bot, w_rec, l_rec, w_keys, l_keys, winner_id, loser_id, ko, out)

    l_cs = next((c for c in (_cs(l_rec, k) for k in l_keys) if s4.is_super_with_qtt(c)), None)
    if l_cs is None:
        return out
    for k in w_keys:
        w_cs = _cs(w_rec, k)
        if not w_cs or w_cs.get("stage") != 3:
            continue
        if s4.record_super_duel_win(w_cs, loser_id, l_cs):
            out["recorded"] = True
        if s4.can_special_promote(w_cs):
            if s4.SUPER_DUEL_REQUIRE_APPROVAL:
                # Đủ điều kiện nhưng phải chờ người ở cấp kiếm thuật cao nhất duyệt (approve_special_promotion).
                newly = not w_cs.get("special_pending")
                w_cs["special_pending"] = True
                out.update(pending_approval=True, newly_pending=newly, class_key=k)
                break
            s4.apply_promotion(w_cs, s4.PATH_DUEL_CHAMPION)
            w_cs["source"] = None
            out.update(promoted=True, class_key=k, promotion_path=s4.PATH_DUEL_CHAMPION)
            break
        if out["recorded"]:
            out["class_key"] = k
            break

    # (2) Tranh Danh Kiếm Vương
    l_title_cs = next((c for c in (_cs(l_rec, k) for k in l_keys)
                       if s5.is_valid_title_opponent(c) and s4.is_super_with_qtt(c)), None)
    w_cand = next((c for c in (_cs(w_rec, k) for k in w_keys if k in w_rec["classes"])
                   if s5.is_title_candidate(c)), None)
    cd = game_time.real_seconds_for_server_days(s5.TITLE_MATCH_LOSS_COOLDOWN_WORLD_DAYS)
    # Chỉ là trận Tranh Danh HỢP LỆ khi người thắng là Vương hoặc ứng viên KHÔNG đang cooldown
    # (nếu không, người thua bị phạt oan vì một kẻ chưa đủ tư cách thách đấu).
    w_valid = w_king is not None or (w_cand is not None and s5.can_challenge(w_cand, time.time(), cd))
    if l_title_cs is not None and w_valid:
        l_cand = next((c for c in (_cs(l_rec, k) for k in l_keys) if s5.is_title_candidate(c)), None)
        if l_cand is not None:
            s5.record_title_match_loss(l_cand, time.time())     # ứng viên thua: chờ cooldown mới thách đấu lại
    if l_title_cs is not None:
        for k in w_keys:
            w_cs = _cs(w_rec, k) if k in w_rec["classes"] else None
            if not w_cs or w_cs.get("stage") != 4 or not s5.is_title_candidate(w_cs):
                continue
            if not s5.can_challenge(w_cs, time.time(), cd):
                out["reason"] = "title_match_cooldown"
                break
            if s5.record_title_match_win(w_cs, loser_id, l_title_cs, ko=ko):
                out["title_match_recorded"] = True
            if s5.can_title_promote(w_cs):
                if not s5.king_seat_available(_king_count(bot, w_cs.get("school", sp.DEFAULT_SWORD_SCHOOL))):
                    out["reason"] = "no_seat"
                    break
                s5.apply_king_promotion(w_cs, "title_match")
                w_cs["source"] = {"kind": "self"}
                out.update(king_promoted=True, king_class_key=k)
            break
    return out


def _saint_trial_duel(bot, w_rec: dict, l_rec: dict, w_keys: list[str], l_keys: list[str], loser_id: int,
                      ko: bool, out: dict) -> None:
    """Xử lý Thử Thánh cho 1 trận PvP KO thật. Ghi kết quả vào `out` (saint_*). Không tự save."""
    if s6.SAINT_TRIAL_KO_ONLY and not ko:
        return
    now = time.time()
    cd = game_time.real_seconds_for_server_days(s6.SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS)
    l_opp = next((c for c in (_cs(l_rec, k) for k in l_keys if k in l_rec["classes"])
                  if s6.is_valid_saint_trial_opponent(c)), None)
    if l_opp is None:
        return
    for k in w_keys:
        w_cs = _cs(w_rec, k) if k in w_rec["classes"] else None
        if not w_cs or w_cs.get("stage") != 5 or not s6.is_saint_candidate(w_cs, w_rec["talent"]):
            continue
        lost = w_cs.get("saint_trial_lost_at")
        if lost is not None and (now - float(lost)) < cd:
            out["reason"] = "saint_trial_cooldown"
            break
        # Người thua là ứng viên Thánh khác -> phạt cooldown (chỉ khi trận này hợp lệ với người thắng)
        l_cand = next((c for c in (_cs(l_rec, kk) for kk in l_keys if kk in l_rec["classes"])
                       if c.get("stage") == 5 and s6.is_saint_candidate(c, l_rec["talent"])), None)
        if l_cand is not None:
            s6.record_saint_trial_loss(l_cand, now)
        if s6.record_saint_trial_win(w_cs, loser_id, l_opp, winner_talent=w_rec["talent"], ko=ko):
            out["saint_trial_recorded"] = True
        school = w_cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
        if s6.can_saint_promote(w_cs, w_rec["talent"], _saint_count(bot, school)):
            s6.apply_saint_promotion(w_cs)
            s7.mark_saint_since(w_cs, now)
            w_cs["source"] = {"kind": "self"}
            out.update(saint_promoted=True, saint_class_key=k)
            out["god_seated"] = fill_god_seats(bot, school)   # ghế thần trống -> Thánh sớm nhất lên ngai ngay
        elif len(set(w_cs.get("saint_trial_wins") or ())) >= s6.SAINT_TRIAL_WINS_REQUIRED \
                and not s6.saint_seat_available(_saint_count(bot, school)):
            out["reason"] = "saint_no_seat"
        break


# ---------------------------------------------------------------- Thử Thánh (đọc cho cog)
def saint_trial_status(bot, user_id: int, class_key: str) -> dict:
    """Trạng thái Thử Thánh cho cog dựng gợi ý. 'blockers' gồm khoá 'stage'|'xp'|'da_tinh'|'hop_luu'|'talent'|'arts'|'seat'
    (KHÔNG số — cog diễn đạt mơ hồ, nhất là 'arts')."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return {"candidate": False, "saint": False, "blockers": ["stage"], "cooldown": 0.0, "seats_left": None}
    school = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    saints = _saint_count(bot, school)
    saint = s6.is_saint(cs)
    blockers = [] if saint else s6.saint_trial_blockers(cs, rec["talent"], saints)
    cd = game_time.real_seconds_for_server_days(s6.SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS)
    lost = cs.get("saint_trial_lost_at")
    left = max(0.0, cd - (time.time() - float(lost))) if lost not in (None, False) else 0.0
    seats = None if s6.SAINT_SEATS_PER_SCHOOL is None else max(0, s6.SAINT_SEATS_PER_SCHOOL - saints)
    return {"candidate": cs.get("stage") == 5 and not blockers, "saint": saint, "blockers": blockers,
            "cooldown": left, "seats_left": seats,
            "stuck_at_peak": s6.is_stuck_at_peak_s6(cs) if saint else False}


def list_saint_opponents(bot, user_id: int, class_key: str | None = None) -> list[dict]:
    """Những người có thể làm đối thủ Thử Thánh: Thánh, hoặc Vương đã học đủ 3 lưu phái.
    [{"user_id","class_key","kind": "saint"|"king","school"}] — cog lọc thêm cùng server."""
    out = []
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        if uid == user_id or uid < 0:   # uid<0 = Bóng (shadow_duel)
            continue
        for ck in (rec.get("classes") or {}):
            if class_key and ck != class_key:
                continue
            cs = _cs(rec, ck)
            if s6.is_valid_saint_trial_opponent(cs):
                out.append({"user_id": uid, "class_key": ck, "kind": "saint" if s6.is_saint(cs) else "king",
                            "school": cs.get("school")})
    return out


def force_saint_promotion(bot, user_id: int, class_key: str) -> dict:
    """[Admin] Phong Kiếm Thánh thẳng cho người đang Cấp 5 (server chưa có đối thủ để Thử Thánh). Bỏ qua điều kiện và ghế."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return {"ok": False, "reason": "no_progress"}
    if cs.get("stage") != 5:
        return {"ok": False, "reason": "wrong_stage", "stage": cs.get("stage")}
    s6.apply_saint_promotion(cs)
    s7.mark_saint_since(cs, time.time())
    cs["source"] = {"kind": "self"}
    return {"ok": True, "class_key": class_key, "title": s6.school_level_title(cs.get("school"), 6),
            "god_seated": fill_god_seats(bot, cs.get("school", sp.DEFAULT_SWORD_SCHOOL))}


def set_saint_title_declined(bot, user_id: int, class_key: str, declined: bool = True) -> dict:
    """Thánh từ chối (hoặc nhận lại) danh hiệu. Sức mạnh KHÔNG đổi; chỉ cấp hiển thị tụt về Cấp 5."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs or not s6.set_title_declined(cs, declined):
        return {"ok": False, "reason": "not_saint"}
    return {"ok": True, "declined": bool(declined), "class_key": class_key}


def saint_flags(bot, user_id: int, class_key: str) -> set[str]:
    """Cờ chiến đấu của các Bí Kỹ Tối Thượng đã làm chủ ('auto_counter', 'anti_gravity', ...) — core chiến đấu đọc."""
    rec = get_record(bot, user_id, create=False)
    return s6.active_flags(rec and _cs(rec, class_key))


def saint_arts_mastered(bot, user_id: int, class_key: str) -> set[str]:
    """Khoá bí kỹ đã đạt 100 — weapon_skills gate skill['art_req'] đọc cái này."""
    rec = get_record(bot, user_id, create=False)
    return s6.mastered_arts(rec and _cs(rec, class_key))


# ---------------------------------------------------------------- Cấp 7: Thần Cấp (ghế thần theo lưu phái)
# Luật chi tiết + dữ liệu: data/sword_path_stage7.py. Trạng thái ghế TOÀN SERVER nằm ở bot.sword_god_state (storage.py lưu/nạp).
def _god_state(bot) -> dict:
    st = getattr(bot, "sword_god_state", None)
    if not isinstance(st, dict) or "seats" not in st:
        st = s7.new_state()
        bot.sword_god_state = st
    return st


def _god_cooldown() -> float:
    """Cooldown sau khi thua Tranh Danh Thần, đổi từ ngày thế giới sang giây THẬT (cùng quy ước title_match/saint_trial)."""
    return game_time.real_seconds_for_server_days(s7.GOD_DUEL_LOSS_COOLDOWN_WORLD_DAYS)


def _school_saints(bot, school_key: str) -> list[tuple[int, str, dict]]:
    """[(user_id, class_key, cs)] mọi Kiếm Thánh THẬT (Cấp 6) của lưu phái. uid<0 = Bóng (shadow_duel) bị loại."""
    out = []
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        if uid < 0:
            continue
        for ck in (rec.get("classes") or {}):
            cs = _cs(rec, ck)
            if cs and cs.get("stage") == s6.STAGE and cs.get("school") == school_key:
                out.append((uid, ck, cs))
    return out


def reconcile_god_seats(bot) -> list[dict]:
    """Gỡ ghế của người không còn là thần trong hồ sơ (admin hạ cấp, xoá record...). Trả danh sách ghế đã gỡ. Không tự save."""
    state, removed = _god_state(bot), []
    for school in list(state["seats"]):
        for seat in list(state["seats"][school]):
            rec = get_record(bot, seat["user_id"], create=False)
            cs = rec and _cs(rec, seat["class_key"])
            if not cs or not s7.is_god(cs):
                state["seats"][school].remove(seat)
                removed.append({"school": school, **seat})
    return removed


def fill_god_seats(bot, school_key: str | None = None) -> list[dict]:
    """Đưa Thánh lên ngai khi lưu phái CHƯA CÓ thần nào (Kiếm/Bắc: Thánh sớm nhất; Thủy: lễ kế vị theo luật Ngũ Bí Kỹ).
    Gọi sau khi có người lên Thánh, sau khi ghế trống, và mỗi buổi luyện của Thánh. Trả [{school,user_id,class_key,path,ordinal}].
    Không tự save."""
    state, out = _god_state(bot), []
    reconcile_god_seats(bot)
    for school in ([school_key] if school_key else list(sp.SWORD_SCHOOL_KEYS)):
        if school not in sp.SWORD_SCHOOLS or state["seats"].get(school):
            continue
        res = s7.try_fill_seat(state, school, _school_saints(bot, school), time.time(),
                               game_time.real_seconds_for_server_days(s7.FORMER_GOD_RETURN_COOLDOWN_WORLD_DAYS))
        if res:
            out.append({"school": school, "user_id": res["user_id"], "class_key": res["class_key"],
                        "path": res["path"], "ordinal": res["seat"].get("ordinal")})
            rec = get_record(bot, res["user_id"], create=False)
            cs = rec and _cs(rec, res["class_key"])
            if cs:
                cs["source"] = {"kind": "self"}
    return out


def _god_duel(bot, w_rec: dict, l_rec: dict, w_keys: list[str], l_keys: list[str], winner_id: int, loser_id: int,
              ko: bool, out: dict) -> None:
    """Tranh Danh Thần cho 1 trận PvP KO thật (Kiếm Thần Lưu, Bắc Thần Lưu). Ghi vào `out` (god_*). Không tự save."""
    if s7.GOD_DUEL_KO_ONLY and not ko:
        return
    state, now, cd = _god_state(bot), time.time(), _god_cooldown()

    # (a) Ứng viên hạ một thần đương nhiệm cùng lưu phái
    l_seat = s7.seat_of(state, loser_id)
    if l_seat is not None:
        school, seat = l_seat
        l_cs = _cs(l_rec, seat["class_key"]) if seat["class_key"] in l_rec["classes"] else None
        for k in w_keys:
            w_cs = _cs(w_rec, k) if k in w_rec["classes"] else None
            if not w_cs or w_cs.get("stage") != s6.STAGE or w_cs.get("school") != school:
                continue
            if school not in s7.TITLE_MATCH_SCHOOLS or not s7.is_god_candidate(w_cs):
                continue
            if not s7.can_challenge_god(w_cs, now, cd):
                out["reason"] = "god_duel_cooldown"
                break
            s7.record_god_duel_win(state, winner_id, w_cs, loser_id, l_cs, ko=ko)
            if s7.can_god_promote_by_match(state, winner_id, w_cs):
                new_seat = s7.apply_title_match_promotion(state, winner_id, k, w_cs, loser_id, l_cs, now)
                if new_seat:
                    w_cs["source"] = {"kind": "self"}
                    out.update(god_promoted=True, god_class_key=k, god_school=school, god_ordinal=new_seat.get("ordinal"),
                               god_deposed=loser_id if s7.seat_of(state, loser_id) is None else None)
            break
        return

    # (b) Thần đương nhiệm hạ một ứng viên cùng lưu phái -> ứng viên chịu cooldown
    w_seat = s7.seat_of(state, winner_id)
    if w_seat is not None:
        school = w_seat[0]
        for k in l_keys:
            l_cs = _cs(l_rec, k) if k in l_rec["classes"] else None
            if l_cs and l_cs.get("stage") == s6.STAGE and l_cs.get("school") == school \
                    and school in s7.TITLE_MATCH_SCHOOLS and s7.can_challenge_god(l_cs, now, cd):
                s7.record_god_duel_loss(l_cs, now)
                break


def god_status(bot, user_id: int, class_key: str) -> dict:
    """Trạng thái Thần Cấp cho cog dựng gợi ý. 'blockers' gồm khoá 'stage'|'declined'|'xp'|'arts' (KHÔNG số — diễn đạt mơ hồ)."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return {"god": False, "candidate": False, "blockers": ["stage"], "cooldown": 0.0}
    state, school = _god_state(bot), cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    seat = s7.seat_of(state, user_id)
    god = s7.is_god(cs) and seat is not None
    blockers = [] if god else s7.god_candidate_blockers(cs)
    lost = cs.get("god_trial_lost_at")
    left = max(0.0, _god_cooldown() - (time.time() - float(lost))) if lost not in (None, False) else 0.0
    rules = s7.GOD_SCHOOL_RULES.get(school, {})
    return {"god": god, "school": school, "ordinal": cs.get("god_ordinal"), "path": cs.get("god_path"),
            "candidate": not blockers and not god, "blockers": blockers, "cooldown": left,
            "seats_left": max(0, s7.seat_capacity(state, school) - len(state["seats"].get(school, []))),
            "can_title_match": bool(rules.get("title_match")), "can_grant": bool(rules.get("grant")) and god,
            "can_designate": bool(rules.get("succession")) and god,
            "vacancy": (state.get("vacancies") or {}).get(school),
            "title": s6.school_level_title(school, s7.STAGE) if god else None}


def list_god_seats(bot) -> dict[str, list[dict]]:
    """{school: [{"user_id","class_key","ordinal","since"}]} theo thứ tự ghế — cog dựng bảng 'Ngai Vàng'."""
    state = _god_state(bot)
    return {s: [dict(x) for x in s7.gods_of(state, s)] for s in sp.SWORD_SCHOOL_KEYS}


def list_god_opponents(bot, user_id: int, class_key: str | None = None) -> list[dict]:
    """Thần đương nhiệm mà người chơi có thể thách đấu (cùng lưu phái, lưu phái cho phép tranh danh)."""
    rec = get_record(bot, user_id, create=False)
    out = []
    for ck in ([class_key] if class_key else list((rec or {}).get("classes") or {})):
        cs = rec and ck in rec["classes"] and _cs(rec, ck)
        if not cs or cs.get("stage") != s6.STAGE or not s7.can_challenge_god(cs, time.time(), _god_cooldown()):
            continue
        for seat in s7.gods_of(_god_state(bot), cs.get("school")):
            if seat["user_id"] != user_id:
                out.append({"user_id": seat["user_id"], "class_key": seat["class_key"], "ordinal": seat.get("ordinal"),
                            "school": cs.get("school"), "challenger_class_key": ck})
    return out


def step_down_god(bot, user_id: int, reason: str = "abdicate") -> dict:
    """Thần rời ngai. 'abdicate' (thoái vị / truyền ngôi) CHỈ cho lưu phái có kế vị (Thủy Thần Lưu); Kiếm Thần không có chuyện nhường ngôi;
    Bắc Thần dùng grant_north_title (giữ ghế). 'death'/'inactive': admin hoặc hệ thống gọi. Vacate xong chạy lễ kế vị/đưa Thánh lên ngai."""
    if reason not in s7.VACANCY_REASONS:
        return {"ok": False, "reason": "bad_reason"}
    state = _god_state(bot)
    found = s7.seat_of(state, user_id)
    if found is None:
        return {"ok": False, "reason": "not_god"}
    school, seat = found
    if reason == "abdicate" and not s7.GOD_SCHOOL_RULES[school]["succession"]:
        return {"ok": False, "reason": "no_abdication"}
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, seat["class_key"])
    s7.vacate_seat(state, school, user_id, reason, time.time(), cs=cs)
    return {"ok": True, "school": school, "seated": fill_god_seats(bot, school)}


def declare_god_death(bot, user_id: int) -> dict:
    """[Hệ thống/Admin] Thần qua đời -> ghế trống -> lễ kế vị / người kế tục."""
    return step_down_god(bot, user_id, "death")


def designate_god_successor(bot, user_id: int, successor_id: int) -> dict:
    """Thủy Thần chỉ định người kế vị (nguyện vọng; lễ kế vị vẫn đòi người đó đủ điều kiện)."""
    found = s7.seat_of(_god_state(bot), user_id)
    if found is None:
        return {"ok": False, "reason": "not_god"}
    if get_record(bot, successor_id, create=False) is None:
        return {"ok": False, "reason": "no_successor_record"}
    ok = s7.designate_successor(_god_state(bot), found[0], user_id, successor_id)
    return {"ok": ok, **({} if ok else {"reason": "cannot_designate"})}


def grant_north_title(bot, giver_id: int, grantee_id: int, grantee_class_key: str | None = None) -> dict:
    """Bắc Thần đương nhiệm nhường danh hiệu cho một Bắc Thánh (người nhường VẪN GIỮ ghế)."""
    g_rec = get_record(bot, grantee_id, create=False)
    if not g_rec or grantee_id < 0:
        return {"ok": False, "reason": "no_grantee"}
    keys = [grantee_class_key] if grantee_class_key in g_rec["classes"] else list(g_rec["classes"])
    cs_key = next((k for k in keys if (_cs(g_rec, k) or {}).get("school") == s7.NORTH_SCHOOL
                   and (_cs(g_rec, k) or {}).get("stage") == s6.STAGE), None)
    if cs_key is None:
        return {"ok": False, "reason": "wrong_school"}
    seat, why = s7.grant_north_title(_god_state(bot), giver_id, grantee_id, cs_key, _cs(g_rec, cs_key), time.time())
    if seat is None:
        return {"ok": False, "reason": why}
    _cs(g_rec, cs_key)["source"] = {"kind": "self"}
    return {"ok": True, "class_key": cs_key, "ordinal": seat.get("ordinal")}


def expand_north_seats(bot, approver_ids) -> dict:
    """Thêm 1 ghế Bắc Thần — cần TẤT CẢ Bắc Thần đương nhiệm đồng ý."""
    state = _god_state(bot)
    ok = s7.expand_north_seats(state, approver_ids)
    return {"ok": ok, "north_cap": s7.seat_capacity(state, s7.NORTH_SCHOOL), **({} if ok else {"reason": "not_approved_or_max"})}


def force_god_promotion(bot, user_id: int, class_key: str) -> dict:
    """[Admin] Phong thần thẳng cho một Kiếm Thánh còn ghế trống (bỏ qua điều kiện/lệ). Hết ghế -> 'no_seat'."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return {"ok": False, "reason": "no_progress"}
    if cs.get("stage") != s6.STAGE:
        return {"ok": False, "reason": "wrong_stage", "stage": cs.get("stage")}
    school = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    seat = s7.install_god(_god_state(bot), school, user_id, class_key, cs, s7.PATH_FIRST_SAINT, time.time())
    if seat is None:
        return {"ok": False, "reason": "no_seat"}
    cs["source"] = {"kind": "self"}
    return {"ok": True, "class_key": class_key, "school": school, "ordinal": seat.get("ordinal")}


# ---------------------------------------------------------------- Danh hiệu tự đặt (từ Cấp 5)
def _title_cs(rec: dict | None):
    """cs có cấp cao nhất (bằng nhau lấy cái đầu) — danh hiệu theo lưu phái/cấp của lớp này."""
    best = None
    for ck in (rec or {}).get("classes", {}):
        cs = _cs(rec, ck)
        if cs and (best is None or int(cs.get("stage", 1)) > int(best.get("stage", 1))):
            best = cs
    return best


def available_title_keywords(bot, user_id: int) -> dict[str, str]:
    """{khoá: chữ} các từ khoá ĐÃ mở khoá để chọn (cog dựng select). Chưa đủ Cấp 5 -> {}."""
    rec = get_record(bot, user_id, create=False)
    cs = _title_cs(rec)
    return s6.unlocked_keywords(cs, rec.get("title_keywords_found")) if rec and s6.can_set_custom_title(cs) else {}


def grant_title_keyword(bot, user_id: int, kw_key: str) -> bool:
    """Ghi 1 từ khoá loại 'found' là đã lục được (event/khám phá gọi). True nếu vừa thêm."""
    rec = get_record(bot, user_id, create=False)
    if not rec or s6.TITLE_KEYWORDS.get(kw_key, {}).get("unlock") != "found" or kw_key in rec["title_keywords_found"]:
        return False
    rec["title_keywords_found"].append(kw_key)
    return True


def set_custom_title(bot, user_id: int, *, keyword_key: str | None = None, keyword_text: str | None = None,
                     name: str | None = None) -> dict:
    """Đặt danh hiệu 'Cuồng Thủy Vương Ren'. Từ khoá: `keyword_key` (phải đã mở khoá) HOẶC `keyword_text` (tự gõ,
    bị chặn từ cấp bậc/lưu phái). Phần cấp lấy theo cấp ĐANG HIỂN THỊ — người chơi không sửa được. Caller save_state."""
    rec = get_record(bot, user_id, create=False)
    cs = _title_cs(rec)
    if not rec or not s6.can_set_custom_title(cs):
        return {"ok": False, "reason": "stage_too_low"}
    if keyword_key:
        if not s6.keyword_unlocked(keyword_key, cs, rec.get("title_keywords_found")):
            return {"ok": False, "reason": "keyword_locked"}
        kw = s6.TITLE_KEYWORDS[keyword_key]["text"]
    elif not (keyword_text or "").strip():
        kw = ""      # từ khoá TUỲ CHỌN: 'Thủy Vương Ren' / 'Thủy Thần Ren' / 'Bắc Thần Đệ Nhất Ren'
    else:
        kw, err = s7.sanitize_title_keyword(keyword_text)
        if err:
            return {"ok": False, "reason": "bad_keyword", "message": err}
    nm, err = s7.sanitize_title_name(name)
    if err:
        return {"ok": False, "reason": "bad_name", "message": err}
    rec["sword_title"] = {"keyword": kw, "name": nm}
    return {"ok": True, "title": custom_title(bot, user_id)}


def clear_custom_title(bot, user_id: int) -> bool:
    rec = get_record(bot, user_id, create=False)
    if not rec or not rec.get("sword_title"):
        return False
    rec["sword_title"] = None
    return True


def clear_title_keyword(bot, user_id: int) -> bool:
    """Gỡ riêng từ khoá, GIỮ tên: 'Cuồng Thủy Vương Ren' -> 'Thủy Vương Ren'. Caller save_state."""
    rec = get_record(bot, user_id, create=False)
    if not rec or not rec.get("sword_title"):
        return False
    rec["sword_title"]["keyword"] = ""
    return True


def default_custom_title(bot, user_id: int) -> str | None:
    """Danh hiệu GỐC theo lưu phái + cấp đang hiển thị ('Thủy Vương' / 'Thủy Thánh' / 'Bắc Thần'...). Không lưu, luôn tính lại."""
    rec = get_record(bot, user_id, create=False)
    cs = _title_cs(rec)
    if not rec or not cs or not s6.can_set_custom_title(cs):
        return None
    return s7.default_title(cs)


def _display_name_for_title(raw: str | None) -> str | None:
    """Tên hiển thị Discord -> tên gắn danh hiệu: bỏ emoji/ký tự đặc biệt/'_'/'.' (đổi thành khoảng trắng), tối đa
    TITLE_NAME_MAX_LEN ký tự, rồi qua bộ lọc s7 (chặn từ cấp bậc/số thứ tự). Không còn gì hợp lệ -> None."""
    import re, unicodedata
    t = unicodedata.normalize("NFC", raw or "")
    t = re.sub(r"[\W_]+", " ", t, flags=re.UNICODE).strip()
    if len(t) > s6.TITLE_NAME_MAX_LEN:      # cắt theo ranh giới từ, không cắt ngang chữ
        t = t[:s6.TITLE_NAME_MAX_LEN].rsplit(" ", 1)[0].strip() if " " in t[:s6.TITLE_NAME_MAX_LEN] else t[:s6.TITLE_NAME_MAX_LEN]
    nm, err = s7.sanitize_title_name(t) if t else (None, True)
    return nm if nm and not err else None


def custom_title(bot, user_id: int, default_name: str | None = None) -> str | None:
    """Dòng 'Danh Hiệu' (hiện TRÊN dòng Chức Nghiệp trong Hồn Thư) hoặc None.
    Đã tự đặt -> hiện bản tự đặt ('Cuồng Thủy Vương Ren'). Chưa đặt / đã gỡ -> danh hiệu gốc + default_name
    (tên hiển thị Discord, đã lọc): 'Thủy Thánh Ren'. Không có default_name hợp lệ -> chỉ 'Thủy Thánh'."""
    rec = get_record(bot, user_id, create=False)
    cs = _title_cs(rec)
    if not rec or not cs or not s6.can_set_custom_title(cs):
        return None
    saved = s7.compose_for(cs, rec.get("sword_title"))
    if saved:
        return saved
    base = s7.default_title(cs)
    if not base:
        return None
    nm = _display_name_for_title(default_name)
    return f"{base} {nm}" if nm else base


# ---------------------------------------------------------------- Tranh Danh Kiếm Vương (đọc cho cog)
def title_match_status(bot, user_id: int, class_key: str) -> dict:
    """Trạng thái Tranh Danh cho cog dựng gợi ý. KHÔNG lộ số của Phá Khuôn: 'blockers' chỉ gồm khoá
    'xp' | 'qtt' | 'pha_khuon' (cog nên diễn đạt mơ hồ cho 'pha_khuon')."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return {"candidate": False, "king": False, "blockers": ["stage"], "cooldown": 0.0}
    king = s5.is_king(cs)
    blockers = [] if king else s5.title_match_blockers(cs)
    return {"candidate": cs.get("stage") == 4 and not blockers, "king": king, "blockers": blockers,
            "cooldown": title_match_cooldown_remaining(cs),
            "stuck_at_peak": s5.is_stuck_at_peak_s4(cs) if cs.get("stage") == 4 else False}


def list_title_opponents(bot, user_id: int, class_key: str | None = None) -> list[dict]:
    """Những người có thể làm đối thủ Tranh Danh của `user_id`: ứng viên Cấp 4 khác hoặc Kiếm Vương.
    [{"user_id","class_key","kind": "candidate"|"king","school"}] — cog lọc thêm cùng server."""
    out = []
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        if uid == user_id or uid < 0:   # uid<0 = Bóng (shadow_duel)
            continue
        for ck in (rec.get("classes") or {}):
            if class_key and ck != class_key:
                continue
            cs = _cs(rec, ck)
            if not (s5.is_valid_title_opponent(cs) and s4.is_super_with_qtt(cs)):
                continue
            out.append({"user_id": uid, "class_key": ck, "kind": "king" if s5.is_king(cs) else "candidate",
                        "school": cs.get("school")})
    return out


def force_title_promotion(bot, user_id: int, class_key: str) -> dict:
    """[Admin] Phong Kiếm Vương thẳng cho người đang Cấp 4 (server chưa có ứng viên khác để Tranh Danh).
    Bỏ qua điều kiện ứng viên và ghế; path ghi 'title_match'."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return {"ok": False, "reason": "no_progress"}
    if cs.get("stage") != 4:
        return {"ok": False, "reason": "wrong_stage", "stage": cs.get("stage")}
    s5.apply_king_promotion(cs, "title_match")
    cs["source"] = {"kind": "self"}
    return {"ok": True, "class_key": class_key, "title": s5.school_title(cs.get("school"))}


def pending_special_promotions(bot) -> list[dict]:
    """Danh sách người đã đủ trận thắng và đang CHỜ duyệt: [{"user_id","class_key","wins"}]."""
    out = []
    for uid, rec in getattr(bot, "player_sword_path", {}).items():
        for ck, cs in (rec.get("classes") or {}).items():
            cs = _cs(rec, ck)
            if cs and cs.get("stage") == 3 and cs.get("special_pending") and s4.can_special_promote(cs):
                out.append({"user_id": uid, "class_key": ck, "wins": len(set(cs.get("super_duel_wins") or ()))})
    return out


def approve_special_promotion(bot, approver_id: int, candidate_id: int, class_key: str | None = None) -> dict:
    """Người ở CẤP KIẾM THUẬT CAO NHẤT hiện có duyệt đặc cách Siêu Cấp (kiểu Gal Farion phong Eris).
    Lỗi: self / approver_not_top / no_pending. Thành công: {"ok":True,"class_key","title","promotion_path"}.
    Caller save_state + gửi khung phong (PROMOTION_FRAMES["duel_champion"])."""
    if approver_id == candidate_id:
        return {"ok": False, "reason": "self"}
    if not s4.can_approve_special(get_record(bot, approver_id, create=False)):
        return {"ok": False, "reason": "approver_not_top", "need_stage": s4.top_implemented_stage()}
    rec = get_record(bot, candidate_id, create=False)
    if not rec:
        return {"ok": False, "reason": "no_pending"}
    keys = [class_key] if class_key else list(rec["classes"])
    for ck in keys:
        cs = _cs(rec, ck) if ck in rec["classes"] else None
        if cs and cs.get("stage") == 3 and cs.get("special_pending") and s4.can_special_promote(cs):
            s4.apply_promotion(cs, s4.PATH_DUEL_CHAMPION)
            cs["source"] = None
            cs["special_pending"] = False
            return {"ok": True, "class_key": ck, "title": s4.school_title(cs.get("school")),
                    "promotion_path": s4.PATH_DUEL_CHAMPION}
    return {"ok": False, "reason": "no_pending"}


def reject_special_promotion(bot, approver_id: int, candidate_id: int, class_key: str | None = None) -> dict:
    """Từ chối: xoá cờ chờ duyệt VÀ danh sách trận thắng (phải đánh lại từ đầu)."""
    if approver_id == candidate_id:
        return {"ok": False, "reason": "self"}
    if not s4.can_approve_special(get_record(bot, approver_id, create=False)):
        return {"ok": False, "reason": "approver_not_top", "need_stage": s4.top_implemented_stage()}
    rec = get_record(bot, candidate_id, create=False)
    for ck in ([class_key] if class_key else list((rec or {}).get("classes", {}))):
        cs = _cs(rec, ck) if rec and ck in rec["classes"] else None
        if cs and cs.get("special_pending"):
            cs["special_pending"] = False
            cs["super_duel_wins"] = []
            return {"ok": True, "class_key": ck}
    return {"ok": False, "reason": "no_pending"}


def super_title(bot, user_id: int, class_key: str) -> str | None:
    """Danh hiệu Siêu Cấp ("Kiếm Siêu"/"Thủy Siêu"/...) hoặc None nếu chưa Cấp 4."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    return s4.school_title(cs.get("school")) if cs and cs.get("stage", 1) >= 4 else None


def hon_thu_title(bot, user_id: int) -> dict | None:
    """Danh hiệu Hồn Thư của người chơi: {"title": "Thủy Thần Lưu Kiếm Thánh", "stage": 6, "class_key": ...}
    (Kiếm Thánh TRỘI HƠN Kiếm Vương/Siêu: chỉ trả danh hiệu cao nhất. Danh hiệu tự đặt lấy qua custom_title().)
    hoặc None nếu chưa trường phái nào đạt Cấp 4. Nhiều trường phái: lấy Cấp cao nhất (bằng nhau thì lấy cái đầu)."""
    rec = get_record(bot, user_id, create=False)
    best = None
    for ck in (rec or {}).get("classes", {}):
        cs = _cs(rec, ck)
        stage = s7.shown_stage(cs) if cs else 1      # Thần -> 7; Thánh từ chối danh hiệu -> hiện như Vương (sức mạnh không đổi)
        title = s4.hon_thu_title(cs.get("school"), stage) if cs else None
        if title and (best is None or stage > best["stage"]):
            best = {"title": title, "stage": stage, "class_key": ck}
    return best


def cooldown_remaining(bot, user_id: int, class_key: str) -> float:
    """Cooldown theo ngày thế giới, persist cùng hồ sơ nên không thể reset bằng restart."""
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    last = cs and cs.get("last_trained_at")
    if last is None:
        return 0.0
    cooldown_seconds = game_time.real_seconds_for_server_days(sp.TRAIN_COOLDOWN_SERVER_DAYS)
    return max(0.0, cooldown_seconds - (time.time() - float(last)))


# ⚡ Mỗi buổi luyện kiếm TỐN THỂ LỰC = SWORD_TRAIN_STAMINA_PCT x Thể Lực tối đa (tối thiểu 1). Không đủ -> "not_enough_stamina".
# (core/stamina.spend_stamina tự hao thêm 1 chút Đói; Thể Lực hồi theo thời gian thật.)
SWORD_TRAIN_STAMINA_PCT = 0.25


def train_stamina_cost(bot, user_id: int, class_key: str) -> int:
    from core import stamina as _st   # import trễ chống vòng
    _now, cap = _st.get_stamina(bot, user_id, class_key=class_key)
    return max(1, round(cap * SWORD_TRAIN_STAMINA_PCT))


def try_train(bot, user_id: int, class_key: str, focus: str | None = None,
              effort: dict | None = None) -> dict:
    """train_session() + cooldown dùng chung. Thêm reason "cooldown" (kèm "wait" giây).
    Caller vẫn tự save_state SAU."""
    wait = cooldown_remaining(bot, user_id, class_key)
    if wait > 0:
        return {"ok": False, "reason": "cooldown", "wait": wait}
    from core import stamina as _st   # import trễ chống vòng
    cost = train_stamina_cost(bot, user_id, class_key)
    now_st, _cap = _st.get_stamina(bot, user_id, class_key=class_key)
    if now_st < cost:
        return {"ok": False, "reason": "not_enough_stamina", "cost": cost, "stamina_now": now_st}
    res = train_session(bot, user_id, class_key, focus=focus, effort=effort)
    if res.get("ok"):
        _ok, left = _st.spend_stamina(bot, user_id, cost, class_key=class_key)
        res["stamina_cost"], res["stamina_left"] = cost, left
    return res


def timeskip_training(bot, user_id: int, days: int, class_key: str | None = None,
                      school_key: str | None = None, pause_for_school: bool = False) -> dict:
    """Mô phỏng một buổi luyện/ngày thế giới, dùng lịch sử bài tập gần nhất.

    pause_for_school=True (dùng cho ITEM timeskip của người chơi): nếu tới mốc đủ điều kiện thăng
    Thượng Cấp mà chưa chỉ định `school_key`, DỪNG tại đó thay vì tự gán lưu phái mặc định — người
    chơi tự chọn lưu phái trong Kiếm Đạo. Kết quả trả về `days` = số ngày THỰC SỰ đã trôi (có thể
    ít hơn yêu cầu), kèm "paused_for_school": True và "requested_days"."""
    try:
        days = int(days)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "invalid_days"}
    if days < 1 or days > MAX_TIMESKIP_DAYS:
        return {"ok": False, "reason": "invalid_days", "maximum": MAX_TIMESKIP_DAYS}
    rec = get_record(bot, user_id, create=False)
    if rec is None:
        return {"ok": False, "reason": "no_training"}
    # Tuổi thọ Hồn Thư (core/user_level.py, mặc định 70 năm): không cho timeskip vượt quá số ngày còn lại,
    # và không cho timeskip khi đã cạn. Chưa lập Hồn Thư (remaining None) -> không chặn.
    requested_days = days
    from core import user_level
    remaining = user_level.lifespan_remaining_days(bot, user_id)
    if remaining is not None:
        if int(remaining) < 1:
            return {"ok": False, "reason": "lifespan_exhausted"}
        days = min(days, int(remaining))
    class_key = class_key or rec.get("last_class_key")
    if class_key not in sp.SWORD_PATH_CLASSES:
        return {"ok": False, "reason": "no_training"}
    cs = _cs(rec, class_key, create=True)
    school_explicit = school_key is not None
    school_key = school_key or cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
    if school_key not in sp.SWORD_SCHOOLS:
        return {"ok": False, "reason": "invalid_school"}

    sessions_done = 0
    promotions = 0
    days_done = 0
    paused = False
    for _ in range(days):
        if cs["stage"] == 2 and stage3_advancement_status(bot, user_id, class_key)["eligible"]:
            if pause_for_school and not school_explicit:
                paused = True
                break
            promoted = advance_to_stage3(bot, user_id, class_key, school_key)
            if promoted["ok"]:
                promotions += 1
                cs = _cs(get_record(bot, user_id, create=False), class_key)
        effort = cs.get("last_effort")
        current_school = cs.get("school", school_key)
        effort = clean_effort(effort, cs["stage"], current_school)
        if not effort:
            ideal = _stage_cfg(cs["stage"], current_school)["ideal"][class_key]
            effort = dict(ideal)
        result = train_session(bot, user_id, class_key, effort=effort)
        if not result["ok"]:
            return {"ok": False, "reason": result["reason"], "sessions": sessions_done}
        sessions_done += 1
        days_done += 1
        cs = _cs(get_record(bot, user_id, create=False), class_key)
        if cs["stage"] == 2 and cs.get("awakened"):
            cs["mpkk_combat_used"] = True
        if cs["stage"] == 2 and stage3_advancement_status(bot, user_id, class_key)["eligible"]:
            if pause_for_school and not school_explicit:
                paused = True
                break
            promoted = advance_to_stage3(bot, user_id, class_key, school_key)
            if promoted["ok"]:
                promotions += 1
                cs = _cs(get_record(bot, user_id, create=False), class_key)

    if days_done > 0:
        user_level.add_timeskipped_days(bot, user_id, days_done)
    return {
        "ok": True, "days": days_done, "requested_days": requested_days,
        "capped_by_lifespan": days < requested_days,
        "paused_for_school": paused, "sessions": sessions_done,
        "class_key": class_key, "stage": cs["stage"],
        "school": cs.get("school", sp.DEFAULT_SWORD_SCHOOL), "promotions": promotions,
        "xp": cs["xp"], "required": _stage_cfg(cs["stage"], cs.get("school"))["need"],
        "awakened": bool(cs.get("awakened")),
        "qtt_awakened": bool(cs.get("qtt_awakened")),
    }


def progress_summary(bot, user_id: int, class_key: str) -> dict | None:
    rec = get_record(bot, user_id, create=False)
    cs = rec and _cs(rec, class_key)
    if not cs:
        return None
    stage = cs["stage"]
    cfg = _stage_cfg(stage if stage in (1, 2, 3, 4, 5, 6, 7) else 2, cs.get("school"))
    out = {"talent": sp.TALENTS[rec["talent"]]["name"],
           "learner_style": sp.LEARNER_STYLES[rec["learner_style"]]["name"],
           "stage": stage, "xp": cs["xp"], "sessions": cs["sessions"],
           "stage_sessions": stage_sessions(cs), "required": cfg["need"],
           "source": cs["source"], "can_compile": stage_sessions(cs) >= sp.COMPILE_MIN_SESSIONS,
           "has_written": bool(_written(cs, stage))}
    if stage == 2:   # KHÔNG trả instinct / mana_trait: thanh bản năng và thể chất bài xích là thông tin ẨN
        out.update({"awakened": bool(cs["awakened"]), "stuck_at_peak": s2.is_stuck_at_peak(cs),
                    "ready_stage3": stage3_advancement_status(bot, user_id, class_key)["eligible"],
                    "mpkk_combat_used": bool(cs.get("mpkk_combat_used")),
                    "block_revealed": bool(cs["block_revealed"])})
    if stage >= 3:
        out["school"] = cs.get("school", sp.DEFAULT_SWORD_SCHOOL)
        out["schools_mastered"] = list(cs.get("schools_mastered", []))
    if stage == 3:
        out["can_learn_school"] = second_school_status(bot, user_id, class_key)["eligible"]
        # KHÔNG trả qtt_instinct (ẨN). Chỉ trả cờ công khai.
        out["qtt_stuck"] = s4.is_stuck_at_peak_s3(cs)
        out["special_wins"] = len(set(cs.get("super_duel_wins") or ()))
    if stage >= 3:
        out["qtt_awakened"] = bool(cs.get("qtt_awakened"))
    if stage >= 4:
        out["title"] = (s6.school_level_title(cs.get("school"), s7.shown_stage(cs)) if stage >= 6
                        else (s5.school_title if stage >= 5 else s4.school_title)(cs.get("school")))
        out["promotion_path"] = cs.get("promotion_path")
    if stage == 4:   # KHÔNG trả pha_khuon (ẨN) — chỉ cờ công khai
        tm = title_match_status(bot, user_id, class_key)
        out["title_match_ready"] = tm["candidate"]
        out["stuck_at_peak_s4"] = tm["stuck_at_peak"]
        out["title_match_cooldown"] = tm["cooldown"]
    if stage >= 5:   # KHÔNG trả da_tinh / hop_luu (ẨN)
        out["king_path"] = cs.get("king_path")
    if stage == 5:   # Thử Thánh: chỉ cờ công khai + blockers dạng khoá (cog diễn đạt mơ hồ cho 'arts')
        st = saint_trial_status(bot, user_id, class_key)
        out["saint_trial_ready"] = st["candidate"]
        out["saint_blockers"] = st["blockers"]
        out["saint_trial_cooldown"] = st["cooldown"]
    if stage >= 6:   # KHÔNG trả arts6 (ẨN) — chỉ tên bí kỹ ĐÃ làm chủ
        out["saint_path"] = cs.get("saint_path")
        out["title_declined"] = bool(cs.get("saint_title_declined"))
        out["arts_mastered"] = [s6.arts_for(cs.get("school"))[k]["name"] for k in sorted(s6.mastered_arts(cs))
                                if k in s6.arts_for(cs.get("school"))]
        out["peak_ready"] = s6.saint_peak_ready(cs)
        out["stuck_at_peak_s6"] = s6.is_stuck_at_peak_s6(cs)
        out["god"] = god_status(bot, user_id, class_key)
    return out


# ---------------------------------------------------------------- tự kiểm
def _self_test() -> None:
    """python -c "from core.sword_path import _self_test; _self_test()" """
    from types import SimpleNamespace as NS
    print(f"{'kịch bản':<52}{'fit':>6}{'tốc độ':>9}")

    def row(label, talent, style, ck, setup):
        bot = NS(player_weapon_mastery={})
        set_talent(bot, 1, talent, style)
        setup(bot)
        a = analyze(bot, 1, ck)
        print(f"{label:<52}{a['fit']:>6.2f}{a['multiplier']:>8.2f}x")

    ideal_focus = lambda ck: [p for p in sp.PILLAR_KEYS for _ in range(round(sp.SCHOOL_IDEAL[ck][p] * 40))]

    def teach(t):   return lambda b: choose_teacher(b, 1, "katana", t, enforce=False)
    def selfstudy(n, mastery, lopsided=False):
        def f(b):
            go_self_study(b, 1, "katana")
            plan = ["the_luc"] * n if lopsided else (ideal_focus("katana") * 2)[:n]
            cs = _cs(b.player_sword_path[1], "katana")
            for p in plan:
                cs["log"][p] = cs["log"].get(p, 0) + 1
            cs["sessions"] = n
            b.player_weapon_mastery = {1: {"katana": {"level": mastery, "exp": 0}}}
        return f

    row("Quái Kiệt · Lý Trí · Sư Phụ Chính Quy (đúng)", "quai_kiet", "ly_tri", "katana", teach("su_pho_chinh_quy"))
    row("Quái Kiệt · Lý Trí · thầy dạy bản năng", "quai_kiet", "ly_tri", "katana", teach("su_pho_ban_nang"))
    row("Quái Kiệt · Trực Giác · thầy dạy bản năng", "quai_kiet", "truc_giac", "katana", teach("su_pho_ban_nang"))
    row("Quái Kiệt · Lý Trí · thầy KHÔNG chuyên Katana", "quai_kiet", "ly_tri", "katana", teach("kiem_su_toc_do"))
    row("Không thiên phú · Lý Trí · Sư Phụ Chính Quy", "vo_tai", "ly_tri", "katana", teach("su_pho_chinh_quy"))
    row("Bình thường · tự luyện mới bắt đầu (5 buổi, lệch)", "binh_thuong", "ly_tri", "katana", selfstudy(5, 1, True))
    row("Bình thường · tự luyện 40 buổi, Lv.30, đúng hướng", "binh_thuong", "ly_tri", "katana", selfstudy(40, 30))
    row("Không thiên phú · tự luyện lệch 40 buổi", "vo_tai", "ly_tri", "katana", selfstudy(40, 10, True))


def _self_test_stage2(trials: int = 400) -> None:
    """python -c "from core.sword_path import _self_test_stage2; _self_test_stage2()"
    Mô phỏng số buổi Cấp 2 để thức tỉnh MPKK (tự luyện, trụ cột đều)."""
    from types import SimpleNamespace as NS
    import statistics
    print(f"{'Thiên phú':<14}{'trung vị':>10}{'p90':>8}{'bị chặn':>9}")
    for tk in sp.TALENTS:
        ns, blocked = [], 0
        for _ in range(trials):
            bot = NS(player_weapon_mastery={})
            rng = random.Random()
            set_talent(bot, 1, tk, "ly_tri")
            rec = get_record(bot, 1)
            rec["mana_trait"] = s2.roll_mana_trait(rng)
            cs = _cs(rec, "katana", create=True)
            cs["stage"], cs["source"] = 2, {"kind": "self"}
            n = 0
            while not cs["awakened"] and n < 1500:
                cs["instinct"] = min(s2.INSTINCT_MAX, cs["instinct"] + s2.instinct_gain(
                    talent_key=tk, mode="self", effort_shares={p: 1.0 for p in s2.PILLAR_KEYS_S2},
                    mana_trait=rec["mana_trait"], self_train=True))
                if s2.roll_awakening(cs["instinct"], rec["mana_trait"], rng):
                    cs["awakened"] = True
                n += 1
            if cs["awakened"]:
                ns.append(n)
            else:
                blocked += 1
        ns.sort()
        print(f"{tk:<14}{statistics.median(ns):>10.0f}{ns[int(len(ns) * .9)]:>8}{blocked:>9}")