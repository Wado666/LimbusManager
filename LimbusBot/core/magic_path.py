"""core/magic_path.py — LOGIC Con Đường Ma Thuật (Cấp 1 "Ma Thuật Sơ Cấp" + Cấp 2 "Ma Thuật Trung Cấp").

Song song core/sword_path.py: cùng công thức "giáo án sinh ra từ công sức", nhưng state riêng
(bot.player_magic_path) để hai con đường không đụng nhau. Data nằm ở data/magic_path.py.

⚠️ Không import discord. Import TRỄ core.equipment / core.goll / core.user_level / core.hunger trong hàm
(giống cách core/equipment.py import trễ sword_path) để tránh vòng import lúc nạp Cog.

CÔNG THỨC (dựng lại đúng theo docstring data/sword_path.py):
    direction = clamp((1 - 0.5 x L1(emphasis, ideal) - DIRECTION_FLOOR) / (1 - DIRECTION_FLOOR))
    depth_eff = DEPTH_FLOOR + (1 - DEPTH_FLOOR) x depth
    mode_fit  = MODE_FIT[mode][kiểu_học]  (adaptive -> tối thiểu ADAPTIVE_MODE_FLOOR; tự luyện = 1.0)
    fit       = direction x depth_eff x mode_fit
    tốc độ    = talent_effective(thiên_phú, fit) x (CURRICULUM_FLOOR + CURRICULUM_SPAN x fit)
"""
from __future__ import annotations

import random
import time

from data import magic_path as mp
from data import sword_path as sp

STAGE = 1


# ===================================================================
# 🗃️ STATE
# ===================================================================
def _store(bot) -> dict:
    if not hasattr(bot, "player_magic_path") or bot.player_magic_path is None:
        bot.player_magic_path = {}
    return bot.player_magic_path


def new_class_record() -> dict:
    return {
        "stage": 1, "xp": 0.0, "sessions": 0, "log": {},
        "source": None, "source2": None, "written": None,
        "last_self_effort": None, "last_focus": None,
        "last_trained_at": None, "autotrain": None,
        "s1_complete": False,
        # Cấp 2 (Trung Cấp) — log/xp riêng; bản ghi cũ thiếu các trường này vẫn chạy (đọc bằng .get)
        "s2_xp": 0.0, "s2_sessions": 0, "s2_log": {}, "s2_complete": False, "s2_last_focus": None, "written2": None,
    }


def roll_talent(rng=random) -> str:
    keys = mp.TALENT_KEYS
    return rng.choices(keys, weights=[mp.TALENTS[k]["weight"] for k in keys], k=1)[0]


def _awakened(bot, uid: int) -> set:
    return set(getattr(bot, "player_awakened_elements", {}).get(uid, ()) or ())


# 🎁 Người chơi đã thức tỉnh nguyên tố (Quả Cầu Ma Pháp ở Sảnh Thẩm Định) -> tự mở Skill Sơ Cấp TẤN CÔNG của nguyên tố đó,
# không bắt phải luyện tới mốc niệm được mới có skill. (Tiến độ lĩnh ngộ vẫn tính riêng — Cấp 1 vẫn đòi đủ phép niệm được.)
# Đặt False nếu muốn quay lại luật cũ: skill chỉ mở khi luyện tới mốc niệm được.
AUTO_GRANT_ELEMENT_SKILLS = False


def sync_element_skills(bot, uid: int) -> list[str]:
    """Mở Skill Sơ Cấp tấn công cho mọi nguyên tố đã thức tỉnh. Trả key phép vừa được mở thêm. Lỗi -> bỏ qua."""
    if not AUTO_GRANT_ELEMENT_SKILLS:
        return []
    try:
        aw = _awakened(bot, uid)
        if not aw:
            return []
        have = (getattr(bot, "player_personal_skills", None) or {}).get(uid, set())
        added = []
        for k in mp.S1_SPELL_KEYS:
            sp_ = mp.S1_SPELLS[k]
            if sp_["branch"] == "attack" and sp_["element"] in aw and sp_["skill_key"] not in have:
                grant_skill(bot, uid, k)
                added.append(k)
        return added
    except Exception:
        return []


def normalize_unlocked_spells(bot, uid: int, rec: dict) -> list[str]:
    """Phép Sơ Cấp đã MỞ (tiến độ >= SPELL_CAST_AT, hoặc đã sở hữu Skill của phép) -> tiến độ = SPELL_MAX (100%).
    Không đụng phép bị khoá khác hệ nguyên tố. Trả key các phép vừa được đẩy lên 100%. Lỗi -> bỏ qua."""
    try:
        spells = rec.setdefault("spells", {})
        have = (getattr(bot, "player_personal_skills", None) or {}).get(uid, set())
        fixed = []
        for k in mp.S1_SPELL_KEYS:
            v = float(spells.get(k, 0.0))
            if v >= mp.SPELL_MAX:
                continue
            owned = mp.S1_SPELLS[k]["skill_key"] in have
            if (v >= mp.SPELL_CAST_AT or owned) and not spell_locked(bot, uid, k):
                spells[k] = mp.SPELL_MAX
                fixed.append(k)
        return fixed
    except Exception:
        return []


def get_record(bot, uid: int, create: bool = True, rng=random) -> dict | None:
    rec = _get_record(bot, uid, create, rng)
    if rec is not None:
        sync_element_skills(bot, uid)
        normalize_unlocked_spells(bot, uid, rec)
    return rec


def _get_record(bot, uid: int, create: bool = True, rng=random) -> dict | None:
    store = _store(bot)
    rec = store.get(uid)
    if rec is not None or not create:
        return rec
    talent = roll_talent(rng)
    sword = getattr(bot, "player_sword_path", {}).get(uid) or {}
    style = sword.get("learner_style") if sword.get("learner_style") in sp.LEARNER_STYLES else None
    if style is None:   # Kiểu học là tính cách người học -> dùng chung với kiếm đạo nếu đã có
        ks = sp.LEARNER_STYLE_KEYS
        style = rng.choices(ks, weights=[sp.LEARNER_STYLES[k]["weight"] for k in ks], k=1)[0]
    self_taught = rng.random() < mp.SELF_TAUGHT_CHANCE.get(talent, 0.0)
    rec = {
        "talent": talent, "learner_style": style, "self_taught": self_taught,
        "spells": {}, "first_cast": None, "staff_gift": None,
        "spells2": {}, "first_cast2": None, "prodigy": None, "munen_at": None,
        "mana_bonus": 0.0, "teacher_sessions": 0, "classes": {},
    }
    if self_taught:   # L2: tự biết dùng ma thuật từ trước khi có thầy -> đã niệm được 1 phép, chưa ai tặng gậy
        aff = [k for k in mp.S1_SPELL_KEYS if mp.S1_SPELLS[k]["branch"] == "attack"
               and mp.S1_SPELLS[k]["element"] in _awakened(bot, uid)] or \
              [k for k in mp.S1_SPELL_KEYS if mp.S1_SPELLS[k]["branch"] == "attack"]
        first = rng.choice(aff)
        rec["spells"][first] = mp.SPELL_MAX   # đã mở = 100%
        rec["first_cast"] = {"spell": first, "at": time.time(), "with_teacher": False,
                             "class": None, "self_taught": True}
        grant_skill(bot, uid, first)
    store[uid] = rec
    return rec


def get_class(bot, uid: int, ck: str, create: bool = False) -> dict | None:
    rec = get_record(bot, uid, create=create)
    if rec is None:
        return None
    cs = rec["classes"].get(ck)
    if cs is None and create and ck in mp.MAGIC_PATH_CLASSES:
        cs = rec["classes"][ck] = new_class_record()
    return cs


def start_class(bot, uid: int, ck: str) -> dict | None:
    if ck not in mp.MAGIC_PATH_CLASSES:
        return None
    rec = get_record(bot, uid, create=True)
    return rec["classes"].setdefault(ck, new_class_record())


def default_class(bot, uid: int) -> str:
    rec = get_record(bot, uid, create=False) or {}
    last = rec.get("last_class_key")
    if last in mp.MAGIC_PATH_CLASSES:
        return last
    return next(iter(rec.get("classes") or {}), "staff")


def magic_stage(bot, uid: int) -> int:
    """Cấp ma thuật cao nhất của người chơi (0 = chưa luyện)."""
    rec = get_record(bot, uid, create=False) or {}
    return max((int(c.get("stage") or 1) for c in (rec.get("classes") or {}).values()), default=0)


def title_tier(bot, uid: int) -> int:
    """Cấp danh hiệu pháp sư cho Hồn Thư (cùng thang Cấp Kiếm Đạo). Cấp 1 chưa có danh hiệu -> 0."""
    return 0


# ===================================================================
# 🧮 HÀM THUẦN: công sức, độ khớp, tốc độ
# ===================================================================
def clean_effort(effort: dict | None, stage: int = 1, school=None) -> dict | None:
    """Giữ trụ cột hợp lệ, > 0, chuẩn hoá tổng = 1. Rỗng -> None. (school để tương thích chữ ký kiếm đạo.)"""
    if not isinstance(effort, dict):
        return None
    out = {k: float(v) for k, v in effort.items() if k in mp.PILLARS and isinstance(v, (int, float)) and v > 0}
    tot = sum(out.values())
    return {k: v / tot for k, v in out.items()} if tot > 0 else None


def standard_effort(ck: str) -> dict | None:
    return clean_effort(mp.SCHOOL_IDEAL.get(ck))


def _normalize(log: dict) -> dict:
    tot = sum(v for v in log.values() if v > 0)
    return {k: v / tot for k, v in log.items() if v > 0} if tot > 0 else {}


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def l1(a: dict, b: dict) -> float:
    return sum(abs(a.get(k, 0.0) - b.get(k, 0.0)) for k in set(a) | set(b))


def direction_score(emphasis: dict, ideal: dict) -> float:
    d = 1.0 - 0.5 * l1(emphasis, ideal)
    return _clamp((d - sp.DIRECTION_FLOOR) / (1.0 - sp.DIRECTION_FLOOR))


def depth_eff(depth: float) -> float:
    return sp.DEPTH_FLOOR + (1.0 - sp.DEPTH_FLOOR) * _clamp(depth)


def mode_fit(mode: str | None, style: str, adaptive: bool) -> float:
    if mode is None:
        return 1.0
    v = sp.MODE_FIT.get(mode, {}).get(style, 1.0)
    return max(v, sp.ADAPTIVE_MODE_FLOOR) if adaptive else v


def talent_effective(mult: float, fit: float) -> float:
    """Thiên phú cao chỉ phát sáng khi fit cao (vẫn rò TALENT_LEAK); thiên phú thấp luôn kéo tốc độ xuống."""
    if mult >= 1.0:
        return 1.0 + (mult - 1.0) * (sp.TALENT_LEAK + (1.0 - sp.TALENT_LEAK) * _clamp(fit))
    return mult


def speed_of(mult: float, fit: float) -> float:
    return talent_effective(mult, fit) * (sp.CURRICULUM_FLOOR + sp.CURRICULUM_SPAN * _clamp(fit))


def fit_band(fit: float) -> str:
    return "tot" if fit >= sp.FIT_GOOD else "kem" if fit < sp.FIT_BAD else "vua"


def talent_band(talent_key: str | None) -> str:
    m = mp.TALENTS.get(talent_key or mp.DEFAULT_TALENT, mp.TALENTS[mp.DEFAULT_TALENT])["mult"]
    return "cao" if m >= sp.TALENT_HIGH_MULT else "thap" if m <= sp.TALENT_LOW_MULT else "vua"


def apply_bias(ideal: dict, bias) -> dict:
    """Thói quen của thầy: dồn thêm `amt` khối lượng vào 1 trụ, các trụ còn lại co lại tương ứng."""
    if not bias:
        return dict(ideal)
    pillar, amt = bias
    e = {k: v * (1.0 - amt) for k, v in ideal.items()}
    e[pillar] = e.get(pillar, 0.0) + amt
    return e


def spell_pillar_factor(effort: dict | None) -> float:
    """Ngâm Xướng + Hình Dung quyết định tốc độ lĩnh ngộ phép (ideal ~0.5 -> ~1.1x)."""
    if not effort:
        return 1.0
    share = effort.get("xuong_chu", 0.0) + effort.get("hinh_dung", 0.0)
    return 0.6 + 0.8 * _clamp(share / 0.8)


# ===================================================================
# 🔥 PHÉP: tra cứu, ái lực, tiêu điểm
# ===================================================================
def spell_progress(rec: dict, spell_key: str) -> float:
    return float((rec.get("spells") or {}).get(spell_key, 0.0))


def known_spells(rec: dict | None, at: float | None = None) -> list[str]:
    at = mp.SPELL_CAST_AT if at is None else at
    return [k for k in mp.S1_SPELL_KEYS if spell_progress(rec or {}, k) >= at]


def spell_locked(bot, uid: int, spell_key: str) -> bool:
    """Phép TẤN CÔNG khác hệ với nguyên tố đã thức tỉnh -> KHOÁ (không luyện được).
    Không khoá khi: phép hỗ trợ (Trị Liệu/Giải Độc), chưa thức tỉnh nguyên tố nào, hoặc người chơi
    không có nguyên tố nào trong 4 hệ của Cấp 1 (VD chỉ có Quang) -> tránh kẹt không đủ phép hoàn tất."""
    sp_ = mp.S1_SPELLS[spell_key]
    aw = _awakened(bot, uid)
    if sp_["branch"] == "support" or not aw or sp_["element"] in aw:
        return False
    return any(v["branch"] == "attack" and v["element"] in aw for v in mp.S1_SPELLS.values())


def affinity_mult(bot, uid: int, spell_key: str) -> float:
    sp_ = mp.S1_SPELLS[spell_key]
    aw = _awakened(bot, uid)
    if spell_locked(bot, uid, spell_key):
        return 0.0
    if sp_["branch"] == "support" or not aw:
        return 1.0
    return 1.0 if sp_["element"] in aw else mp.ELEMENT_OFF_AFFINITY_MULT


def next_focus(bot, uid: int) -> str:
    """Phép nên tập trung kế tiếp: gần mốc niệm được nhất -> ... -> chưa đủ S1_MIN_SPELLS_CAST thì phép chưa đụng tới -> thuần thục."""
    rec = get_record(bot, uid, create=False) or {}
    keys = [k for k in mp.S1_SPELL_KEYS if not spell_locked(bot, uid, k)] or list(mp.S1_SPELL_KEYS)

    def key(k):
        return (-affinity_mult(bot, uid, k), -spell_progress(rec, k))

    below = [k for k in keys if 0 < spell_progress(rec, k) < mp.SPELL_CAST_AT]
    if below:
        return sorted(below, key=key)[0]
    if len(known_spells(rec)) < mp.S1_MIN_SPELLS_CAST:
        fresh = [k for k in keys if spell_progress(rec, k) <= 0]
        if fresh:
            return sorted(fresh, key=key)[0]
    rest = [k for k in keys if spell_progress(rec, k) < mp.SPELL_MAX]
    return sorted(rest, key=key)[0] if rest else keys[0]


def grant_skill(bot, uid: int, spell_key: str) -> None:
    """Mở Skill Cá Nhân của phép (để /kynang niệm được). Cùng kho bot.player_personal_skills."""
    skill_key = (mp.S1_SPELLS.get(spell_key) or mp.S2_SPELLS[spell_key])["skill_key"]
    if not hasattr(bot, "player_personal_skills") or bot.player_personal_skills is None:
        bot.player_personal_skills = {}
    bot.player_personal_skills.setdefault(uid, set()).add(skill_key)


def _prof_xp_to_next(level: int) -> int:     # mirror core/personal_skill_duel.py: PROF_XP_BASE=20, STEP=8
    return 20 + max(0, level - 1) * 8


def add_spell_proficiency(bot, uid: int, spell_key: str, amount: float, rng=random) -> int:
    """Cộng EXP Thông Thạo cho Skill của phép (bot.player_skill_proficiency[uid][skill] = {"level","exp"})."""
    skill_key = (mp.S1_SPELLS.get(spell_key) or mp.S2_SPELLS[spell_key])["skill_key"]
    if not hasattr(bot, "player_skill_proficiency") or bot.player_skill_proficiency is None:
        bot.player_skill_proficiency = {}
    st = bot.player_skill_proficiency.setdefault(uid, {}).setdefault(skill_key, {"level": 1, "exp": 0})
    amt = int(amount) + (1 if rng.random() < (amount - int(amount)) else 0)
    st["exp"] = int(st.get("exp", 0)) + amt
    lv = int(st.get("level", 1))
    while lv < 50 and st["exp"] >= _prof_xp_to_next(lv):
        st["exp"] -= _prof_xp_to_next(lv)
        lv += 1
    st["level"] = lv
    if lv >= 50:
        st["exp"] = 0
    return amt


# ===================================================================
# ⚔️ THỰC CHIẾN (L3) + 🧰 HỖ TRỢ (L4) — core chiến đấu / Skill gọi các hàm này
# ===================================================================
def ung_bien_share(bot, uid: int) -> float:
    """Tỉ trọng công sức dồn vào Ứng Biến trong toàn bộ log (0..1)."""
    rec = get_record(bot, uid, create=False) or {}
    tot = ung = 0.0
    for cs in (rec.get("classes") or {}).values():
        for field in ("log", "s2_log"):
            for k, v in (cs.get(field) or {}).items():
                tot += v
                if k == "ung_bien":
                    ung += v
    return ung / tot if tot > 0 else 0.0


def flexibility_bonus(recent_spells: list[str], ung_bien: float = 0.0, has_stage2: bool = False) -> float:
    """Thưởng nhân vào sát thương / tốc niệm khi LINH HOẠT đổi phép (L3).
    recent_spells: key phép đã tung gần nhất (cũ -> mới). Đứng im niệm một phép lặp đi lặp lại: 0."""
    window = [s for s in recent_spells[-mp.FLEX_WINDOW:] if s in mp.S1_SPELLS or s in mp.S2_SPELLS]
    distinct = len(set(window))
    if distinct <= 1:
        return 0.0
    top = mp.FLEX_BONUS_MAX_FULL_S2 if has_stage2 else mp.FLEX_BONUS_MAX_FULL   # has_stage2: _s2_started(rec)
    cap = mp.FLEX_BONUS_MAX_BASE + (top - mp.FLEX_BONUS_MAX_BASE) * _clamp(ung_bien / 0.35)
    return min(cap, (distinct - 1) * mp.FLEX_BONUS_PER_DISTINCT)


def can_neutralize_poison(poison_tier: int, rec: dict | None = None) -> bool:
    """Giải Độc: Cấp 1 tới độc THƯỜNG; đã nâng Trung Cấp (rec["spells2"]) tới độc MẠNH (mp.POISON_TIERS)."""
    caps = mp.support_caps("basic_detox", (rec or {}).get("spells2"))
    return int(poison_tier) <= caps["max_poison_tier"]


def can_heal_wound(severity: int, rec: dict | None = None) -> bool:
    """Trị Liệu: Cấp 1 chỉ vết cắt / thương nhẹ ngoài da; đã nâng Trung Cấp chữa tới thương NẶNG (mp.WOUND_SEVERITY)."""
    caps = mp.support_caps("basic_healing", (rec or {}).get("spells2"))
    return int(severity) <= caps["max_wound_severity"]


def heal_pct(rec: dict | None) -> float:
    caps = mp.support_caps("basic_healing", (rec or {}).get("spells2"))
    if caps["stage"] >= 2:
        return caps["heal_pct"]
    p = _clamp(spell_progress(rec or {}, "tri_lieu") / mp.SPELL_MAX)
    return mp.HEAL_BASE_PCT + (mp.HEAL_PCT_AT_MASTERY - mp.HEAL_BASE_PCT) * p


def mana_bonus(bot, uid: int) -> float:
    """Mana tối đa cộng thêm nhờ luyện Cảm Nhận — core/user_level.py cộng vào trần Mana."""
    rec = get_record(bot, uid, create=False) or {}
    return min(mp.mana_bonus_cap(_s2_started(rec)), float(rec.get("mana_bonus", 0.0)))


# ===================================================================
# 🧑‍🏫 NGUỒN HỌC: tự luyện / thầy NPC / giáo án người chơi
# ===================================================================
def _mastery_fraction(rec: dict) -> float:
    return _clamp(max((spell_progress(rec, k) for k in mp.S1_SPELL_KEYS), default=0.0) / mp.SPELL_MAX)


def own_depth(rec: dict, cs: dict) -> float:
    """Độ chín = 50% số buổi + 50% trình độ (phép giỏi nhất) — cùng cấu trúc sp.DEPTH_*."""
    return 0.5 * _clamp((cs.get("sessions") or 0) / sp.DEPTH_FULL_SESSIONS) + 0.5 * _mastery_fraction(rec)


def _mastery_fraction2(rec: dict) -> float:
    return _clamp(max((spell_progress2(rec, k) for k in mp.S2_SPELL_KEYS), default=0.0) / mp.SPELL2_MAX)


def own_depth2(rec: dict, cs: dict) -> float:
    """Như own_depth nhưng theo số buổi + phép giỏi nhất của Cấp 2."""
    return 0.5 * _clamp((cs.get("s2_sessions") or 0) / sp.DEPTH_FULL_SESSIONS) + 0.5 * _mastery_fraction2(rec)


def can_compile(rec: dict, cs: dict, stage: int = 1) -> bool:
    return (cs.get("s2_sessions" if stage >= 2 else "sessions") or 0) >= sp.COMPILE_MIN_SESSIONS


def compile_plan(bot, uid: int, ck: str, name: str | None = None, stage: int = 1) -> dict | None:
    """Đúc kết giáo án từ log THẬT. Giáo án mang 'giọng' kiểu học của người viết.
    stage=2: đúc từ log Cấp 2, lưu ở cs["written2"] (chỉ dạy được Cấp 2; giáo án Cấp 1 ở cs["written"] không đổi)."""
    s2 = stage >= 2
    rec = get_record(bot, uid, create=False)
    cs = (rec or {}).get("classes", {}).get(ck)
    if not cs or not can_compile(rec, cs, stage):
        return None
    emphasis = _normalize(cs.get("s2_log" if s2 else "log") or {})
    if not emphasis:
        return None
    depth = own_depth2(rec, cs) if s2 else own_depth(rec, cs)
    mastery_equiv = (_mastery_fraction2(rec) if s2 else _mastery_fraction(rec)) * sp.DEPTH_FULL_MASTERY
    plan = {
        "author": int(uid), "class": ck, "name": (name or "Giáo Án Ma Thuật")[:40],
        "emphasis": emphasis, "depth": depth,
        "mode": sp.LEARNER_STYLES[rec["learner_style"]]["writes_mode"],
        "adaptive": mastery_equiv >= sp.PLAYER_ADAPTIVE_MASTERY,
        "written_at": time.time(), "stage": 2 if s2 else 1,
    }
    cs["written2" if s2 else "written"] = plan
    return plan


def source_key(stage: int = 1) -> str:
    """Mỗi Cấp có nguồn học RIÊNG: Cấp 1 -> cs["source"], Cấp 2 -> cs["source2"] (không thừa hưởng nguồn Cấp 1)."""
    return "source2" if stage >= 2 else "source"


def source_of(cs: dict | None, stage: int = 1) -> dict | None:
    return (cs or {}).get(source_key(stage))


def _plan_of_source(bot, uid: int, ck: str, rec: dict, cs: dict, stage: int = 1) -> dict:
    """Trả {emphasis, depth, mode, adaptive, kind, label, teacher} của nguồn học hiện tại."""
    src = source_of(cs, stage) or {"kind": "self"}
    kind = src.get("kind", "self")
    if kind == "npc":
        t = mp.TEACHERS.get(src.get("key"))
        if t:
            ideal = mp.SCHOOL_IDEAL[ck]
            depth = t["depth"] * (1.0 if ck in t["classes"] else sp.TEACHER_OFFSCHOOL_DEPTH_MULT)
            return {"emphasis": apply_bias(ideal, t["bias"]), "depth": depth, "mode": t["mode"],
                    "adaptive": t["adaptive"], "kind": "npc", "label": t["name"], "teacher": t}
    if kind == "player" and isinstance(src.get("plan"), dict):
        p = src["plan"]
        return {"emphasis": p["emphasis"], "depth": float(p.get("depth", 0.0)), "mode": p.get("mode"),
                "adaptive": bool(p.get("adaptive")), "kind": "player",
                "label": p.get("name", "Giáo án người chơi"), "teacher": None}
    return {"emphasis": None, "depth": own_depth2(rec, cs) if stage >= 2 else own_depth(rec, cs), "mode": None, "adaptive": False,
            "kind": "self", "label": "Tự luyện", "teacher": None}


def compute_fit(bot, uid: int, ck: str, effort: dict | None = None, stage: int = 1) -> dict:
    """Độ khớp + tốc độ của buổi luyện kế tiếp (effort chỉ dùng khi tự luyện)."""
    rec = get_record(bot, uid, create=True)
    cs = rec["classes"].setdefault(ck, new_class_record())
    plan = _plan_of_source(bot, uid, ck, rec, cs, stage)
    ideal = mp.SCHOOL_IDEAL[ck]
    if plan["kind"] == "self":
        log = dict(cs.get("s2_log" if stage >= 2 else "log") or {})
        for k, v in (effort or {}).items():
            log[k] = log.get(k, 0.0) + v
        emphasis = _normalize(log) or (effort or {})
    else:
        emphasis = plan["emphasis"]
    direction = direction_score(emphasis, ideal) if emphasis else 0.0
    style = rec["learner_style"]
    f = direction * depth_eff(plan["depth"]) * mode_fit(plan["mode"], style, plan["adaptive"])
    mult = mp.TALENTS[rec["talent"]]["mult"]
    return {"fit": f, "direction": direction, "speed": speed_of(mult, f), "band": fit_band(f),
            "talent_band": talent_band(rec["talent"]), "emphasis": emphasis, "plan": plan}


def analyze(bot, uid: int, ck: str, stage: int = 1) -> dict:
    """Nhận xét MƠ HỒ cho người chơi (không lộ con số hướng chuẩn)."""
    rec = get_record(bot, uid, create=True)
    cs = rec["classes"].setdefault(ck, new_class_record())
    effort = clean_effort(cs.get("last_self_effort"))
    info = compute_fit(bot, uid, ck, effort=effort if (source_of(cs, stage) or {}).get("kind", "self") == "self" else None,
                       stage=stage)
    verdict = mp.VERDICTS.get((info["talent_band"], info["band"]))
    hint = None
    log_n = _normalize(cs.get("s2_log" if stage >= 2 else "log") or {})
    if log_n:
        ideal = mp.SCHOOL_IDEAL[ck]
        k, deficit = max(((p, ideal[p] - log_n.get(p, 0.0)) for p in ideal), key=lambda kv: kv[1])
        if deficit >= sp.HINT_MIN_DEFICIT:
            hint = f"Dường như còn thiếu chút gì đó ở phần *{mp.PILLARS[k]['name']}* — {mp.PILLARS[k]['hint']}."
    return {**info, "verdict": verdict, "hint": hint}


def _player_level(bot, uid: int) -> int:
    from core import user_level
    return int(user_level.get_level(bot, uid))


def teacher_gate(bot, uid: int, teacher_key: str, ck: str, stage: int = 1) -> str | None:
    """None = được nhận; ngược lại mã lý do."""
    t = mp.TEACHERS.get(teacher_key)
    if t is None:
        return "unknown_teacher"
    if ck not in t["classes"]:
        return "wrong_class"
    if int(t.get("max_stage", 1)) < stage:
        return "teacher_stage"   # thầy này chưa dạy nổi cấp đang luyện
    need_level = max(t["min_level"], mp.S2_TEACHER_MIN_LEVEL) if stage >= 2 else t["min_level"]
    if _player_level(bot, uid) < need_level:
        return "level_too_low"
    if t.get("npc_key"):
        aff = (getattr(bot, "npc_player_state", {}).get(uid) or {}).get("affinity", {}).get(t["npc_key"], 0)
        if aff < t["min_affinity"]:
            return "low_affinity"
    return None


def _can_switch(cs: dict, now: float, stage: int = 1) -> str | None:
    src = source_of(cs, stage)
    if src is None:
        return None   # lần chọn đầu tiên Ở MỖI CẤP luôn tự do (Cấp 2 có nguồn riêng)
    if now - float(src.get("since", 0)) < sp.SOURCE_SWITCH_COOLDOWN_SECONDS:
        return "switch_cooldown"
    if int(src.get("sessions", 0)) < sp.SOURCE_MIN_SESSIONS_BEFORE_SWITCH:
        return "switch_too_soon"
    return None


def switch_wait_info(cs: dict, now: float, stage: int = 1) -> dict:
    """Còn phải chờ bao nhiêu để đổi nguồn: {"seconds": giây còn lại, "sessions": số buổi còn thiếu}."""
    src = source_of(cs, stage) or {}
    return {"seconds": max(0.0, float(sp.SOURCE_SWITCH_COOLDOWN_SECONDS) - (now - float(src.get("since", 0)))),
            "sessions": max(0, int(sp.SOURCE_MIN_SESSIONS_BEFORE_SWITCH) - int(src.get("sessions", 0)))}


def set_source(bot, uid: int, ck: str, kind: str, key=None, now: float | None = None, stage: int = 1) -> dict:
    """Đổi nguồn học. kind: "self" | "npc" (key = teacher_key) | "player" (key = uid người viết giáo án).
    Trả {"ok", "reason", "tuition"}. Học phí thầy NPC bị huỷ khỏi kinh tế; giáo án người chơi chuyển thẳng vào ví người viết."""
    from core import goll
    now = time.time() if now is None else now
    rec = get_record(bot, uid, create=True)
    cs = rec["classes"].get(ck)
    if cs is None:
        return {"ok": False, "reason": "not_started"}
    why = _can_switch(cs, now, stage)
    if why:
        return {"ok": False, "reason": why, **switch_wait_info(cs, now, stage)}
    tuition, payee, plan = 0, None, None
    if kind == "npc":
        why = teacher_gate(bot, uid, key, ck, stage)
        if why:
            return {"ok": False, "reason": why}
        tuition = int(mp.TEACHERS[key]["tuition"] * (mp.S2_TUITION_MULT if stage >= 2 else 1.0))
    elif kind == "player":
        author = int(key)
        if author == uid:
            return {"ok": False, "reason": "self_mentor"}
        arec = get_record(bot, author, create=False) or {}
        plan = ((arec.get("classes") or {}).get(ck) or {}).get("written2" if stage >= 2 else "written")
        if not plan or float(plan.get("depth", 0)) < sp.MENTOR_MIN_DEPTH:
            return {"ok": False, "reason": "plan_unavailable"}
        students = sum(1 for r in _store(bot).values() for c in (r.get("classes") or {}).values()
                       if (source_of(c, stage) or {}).get("kind") == "player"
                       and int((source_of(c, stage) or {}).get("author", -1)) == author)
        if students >= sp.MENTOR_MAX_STUDENTS:
            return {"ok": False, "reason": "mentor_full"}
        tuition = int(sp.MENTOR_TUITION_BASE * (0.5 + float(plan["depth"])))
        payee = author
    elif kind != "self":
        return {"ok": False, "reason": "bad_kind"}
    if tuition > 0:
        if goll.get_goll(bot, uid) < tuition:
            return {"ok": False, "reason": "no_money", "tuition": tuition}
        goll.add_goll(bot, uid, -tuition)
        if payee is not None:
            goll.add_goll(bot, payee, tuition)
    first_ever = source_of(cs, stage) is None
    src = {"kind": kind, "since": now, "sessions": 0, "stage": int(stage),
           "adapt_left": 0 if first_ever else sp.ADAPT_SESSIONS}
    if kind == "npc":
        src["key"] = key
    elif kind == "player":
        src["author"] = int(key)
        src["plan"] = dict(plan)
    cs[source_key(stage)] = src
    return {"ok": True, "reason": None, "tuition": tuition}


# ===================================================================
# ⏱️ CHẠY 1 BUỔI LUYỆN
# ===================================================================
def cooldown_remaining(bot, uid: int, ck: str, now: float | None = None) -> float:
    cs = get_class(bot, uid, ck)
    last = (cs or {}).get("last_trained_at")
    if last is None:
        return 0.0
    now = time.time() if now is None else now
    return max(0.0, mp.TRAIN_COOLDOWN_SECONDS - (now - float(last)))


def stage1_done(rec: dict, cs: dict) -> bool:
    return (float(cs.get("xp", 0.0)) >= mp.STAGE1_XP_REQUIRED
            and len(known_spells(rec)) >= mp.S1_MIN_SPELLS_CAST)


def blockers(rec: dict, cs: dict) -> list[str]:
    out = []
    if float(cs.get("xp", 0.0)) < mp.STAGE1_XP_REQUIRED:
        out.append("xp")
    if len(known_spells(rec)) < mp.S1_MIN_SPELLS_CAST:
        out.append("spells")
    return out


def _give_staff(bot, uid: int, rec: dict, ck: str, how: str, now: float) -> dict:
    try:
        from core import equipment
        equipment.add_gear(bot, uid, mp.STAFF_GIFT_ITEM, 1)
    except Exception:     # thiếu item / lỗi kho: vẫn ghi nhận nghi lễ để không lặp vô hạn
        pass
    rec["staff_gift"] = {"state": "given", "how": how, "class": ck, "at": now, "item": mp.STAFF_GIFT_ITEM}
    return {"event": how, "item": mp.STAFF_GIFT_ITEM}


def _staff_step(bot, uid: int, rec: dict, ck: str, has_teacher: bool, now: float) -> dict | None:
    """L2 — nghi lễ cây gậy. Trả {"event": "ritual"|"makeup"|"forgotten", "item"?} khi có sự kiện mới."""
    if rec.get("staff_gift") or not rec.get("first_cast") or not has_teacher:
        return None
    if not rec.get("self_taught"):
        return _give_staff(bot, uid, rec, ck, "ritual", now)
    if int(rec.get("teacher_sessions", 0)) >= mp.STAFF_MAKEUP_TEACHER_SESSIONS:
        return _give_staff(bot, uid, rec, ck, "makeup", now)
    fc = rec["first_cast"]
    if not fc.get("forgot_noted"):
        fc["forgot_noted"] = True
        return {"event": "forgotten"}
    return None


def _grant_train_xp(bot, uid: int, mode: str | None) -> dict:
    """Cộng XP Level CHUNG (+ Tuổi Thọ) cho 1 buổi luyện ma thuật — song song sword_path -> user_level.add_sword_train_xp.
    Nuốt lỗi -> {} (không để XP Level làm hỏng buổi luyện)."""
    try:
        from core import user_level
        return user_level.add_magic_train_xp(bot, uid, mode) or {}
    except Exception:
        return {}


def _drain_hunger(bot, uid: int) -> dict:
    """Trừ Đói/Khát nhẹ như luyện tay (pháp sư ít tốn sức hơn kiếm sĩ: lấy mức NHỎ NHẤT trong bảng của kiếm)."""
    try:
        from core import hunger
        hunger.get_state(bot, uid)   # áp hao mòn theo thời gian trước
        raw = bot.player_hunger_thirst.get(uid)
        if raw is None:
            return {}
        dh = float(min(hunger.TRAIN_HUNGER_DRAIN.values()))
        dt = float(min(hunger.TRAIN_THIRST_DRAIN.values()))
        raw["hunger"] = max(0.0, float(raw["hunger"]) - dh)
        raw["thirst"] = max(0.0, float(raw["thirst"]) - dt)
        return {"Đói": -dh, "Khát": -dt}
    except Exception:
        return {}


# 🔮 Mỗi buổi luyện ma thuật TỐN MANA = MAGIC_TRAIN_MANA_PCT x Mana tối đa (tối thiểu 1). Không đủ -> "not_enough_mana".
MAGIC_TRAIN_MANA_PCT = 0.10


def train_mana_cost(bot, uid: int) -> int:
    from core import user_level
    _now, cap = user_level.get_mana(bot, uid)
    return max(1, round(cap * MAGIC_TRAIN_MANA_PCT))


def try_train(bot, uid: int, ck: str, effort: dict | None = None, focus: str | None = None,
              now: float | None = None, rng=random, drain: bool = True, stage: int = 1) -> dict:
    """Một buổi luyện. stage=1: Cấp 1 (mặc định); stage=2: Cấp 2 Trung Cấp (_train_stage2).
    effort chỉ dùng khi TỰ LUYỆN; thầy/giáo án tự rải theo emphasis của họ."""
    now = time.time() if now is None else now
    if int(stage) >= 2:
        return _train_stage2(bot, uid, ck, effort, focus, now, rng, drain)
    if ck not in mp.MAGIC_PATH_CLASSES:
        return {"ok": False, "reason": "bad_class"}
    rec = get_record(bot, uid, create=True)
    cs = rec["classes"].setdefault(ck, new_class_record())
    if cooldown_remaining(bot, uid, ck, now) > 0:
        return {"ok": False, "reason": "cooldown"}
    mana_cost = 0
    if drain:   # drain=False (mô phỏng/admin) -> không tốn Mana, cùng quy ước với Đói/Khát
        from core import user_level
        mana_cost = train_mana_cost(bot, uid)
        mana_now, _mcap = user_level.get_mana(bot, uid)
        if mana_now < mana_cost:
            return {"ok": False, "reason": "not_enough_mana", "cost": mana_cost, "mana_now": mana_now}
    if cs.get("source") is None:
        cs["source"] = {"kind": "self", "since": now, "sessions": 0, "adapt_left": 0}
    src = cs["source"]
    plan = _plan_of_source(bot, uid, ck, rec, cs)
    kind = plan["kind"]
    if kind == "self":
        effort = clean_effort(effort) or clean_effort(cs.get("last_self_effort"))
        if effort is None:
            return {"ok": False, "reason": "no_effort"}
        cs["last_self_effort"] = dict(effort)
    else:
        effort = clean_effort(plan["emphasis"])
    if focus not in mp.S1_SPELLS:
        # Không chọn tay: giữ phép đang tập tới khi niệm được, rồi tự chuyển sang phép kế (để đủ S1_MIN_SPELLS_CAST).
        lf = cs.get("last_focus")
        focus = lf if (lf in mp.S1_SPELLS and spell_progress(rec, lf) < mp.SPELL_CAST_AT) else next_focus(bot, uid)
    focus_was_locked = spell_locked(bot, uid, focus)
    if focus_was_locked:   # phép khác hệ bị khoá -> chuyển sang phép hợp nguyên tố
        focus = next_focus(bot, uid)
    cs["last_focus"] = focus

    info = compute_fit(bot, uid, ck, effort=effort if kind == "self" else None)
    adapt = sp.ADAPT_MULT if int(src.get("adapt_left", 0)) > 0 else 1.0
    speed = info["speed"] * adapt
    had_teacher = kind in ("npc", "player")

    # --- XP Cấp 1 + log công sức ---
    was_done = bool(cs.get("s1_complete"))
    xp_before = float(cs.get("xp", 0.0))
    gained_raw = mp.STAGE1_BASE_XP_PER_SESSION * speed
    cs["xp"] = min(mp.STAGE1_XP_REQUIRED, xp_before + gained_raw)
    gained = cs["xp"] - xp_before
    log = cs.setdefault("log", {})
    for k, v in effort.items():
        log[k] = log.get(k, 0.0) + v
    cs["sessions"] = int(cs.get("sessions", 0)) + 1
    src["sessions"] = int(src.get("sessions", 0)) + 1
    if int(src.get("adapt_left", 0)) > 0:
        src["adapt_left"] = int(src["adapt_left"]) - 1
    if had_teacher:
        rec["teacher_sessions"] = int(rec.get("teacher_sessions", 0)) + 1

    # --- Lĩnh ngộ phép: tập trung 1 phép + lan nhẹ sang phép đã niệm được ---
    spells = rec.setdefault("spells", {})
    base = mp.SPELL_BASE_PER_SESSION * speed * spell_pillar_factor(effort)
    deltas: dict[str, float] = {}
    cast_now: list[str] = []
    mastered_now: list[str] = []
    for k in mp.S1_SPELL_KEYS:
        before = float(spells.get(k, 0.0))
        if k == focus:
            d = base * mp.SPELL_FOCUS_SHARE * affinity_mult(bot, uid, k)
        elif before >= mp.SPELL_CAST_AT:
            d = base * mp.SPELL_SPILLOVER * affinity_mult(bot, uid, k)
        else:
            continue
        after = min(mp.SPELL_MAX, before + d)
        if before < mp.SPELL_CAST_AT <= after:
            after = mp.SPELL_MAX   # vừa mở khoá = lĩnh ngộ trọn vẹn (100%)
        if after - before <= 0:
            continue
        spells[k] = after
        deltas[k] = after - before
        if before < mp.SPELL_CAST_AT <= after:
            cast_now.append(k)
            grant_skill(bot, uid, k)
        if before < mp.SPELL_MAX <= after:
            mastered_now.append(k)

    # --- Cột mốc phép đầu tiên (L2) ---
    first_cast_now = False
    if cast_now and rec.get("first_cast") is None:
        rec["first_cast"] = {"spell": cast_now[0], "at": now, "with_teacher": had_teacher, "class": ck}
        first_cast_now = True
    staff = _staff_step(bot, uid, rec, ck, had_teacher, now)

    # --- Thông Thạo Skill phép + Mana ---
    prof = 0
    if spells.get(focus, 0.0) >= mp.SPELL_CAST_AT:
        prof = add_spell_proficiency(bot, uid, focus, mp.STAGE1_SPELL_EXP_PER_SESSION * speed, rng)
    mana_gain = 0.0
    if rec.get("mana_bonus", 0.0) < mp.MANA_BONUS_MAX:
        mana_gain = mp.MANA_BONUS_PER_SESSION * (effort.get("cam_nhan", 0.0) / 0.25)
        mana_gain = max(0.0, min(mana_gain, mp.MANA_BONUS_MAX - rec.get("mana_bonus", 0.0)))
        rec["mana_bonus"] = float(rec.get("mana_bonus", 0.0)) + mana_gain

    # --- Hoàn tất Cấp 1 ---
    complete_now = False
    if not was_done and stage1_done(rec, cs):
        cs["s1_complete"] = True
        complete_now = True

    cs["last_trained_at"] = now
    rec["last_class_key"] = ck
    costs = _drain_hunger(bot, uid) if drain else {}
    if drain and mana_cost:
        from core import user_level
        user_level.spend_mana(bot, uid, mana_cost)
        costs["Mana"] = -float(mana_cost)
    level_xp = _grant_train_xp(bot, uid, plan["mode"]) if drain else {}

    return {
        "ok": True, "reason": None, "stage": 1, "class": ck, "kind": kind, "mode": plan["mode"],
        "teacher_name": plan["label"] if kind != "self" else None, "teacher": plan["teacher"],
        "effort": dict(effort), "gained": gained, "progress": cs["xp"], "required": mp.STAGE1_XP_REQUIRED,
        "fit": info["fit"], "fit_band": info["band"], "talent_band": info["talent_band"], "speed": speed,
        "adapting": adapt < 1.0, "focus": focus, "focus_was_locked": focus_was_locked, "spell_deltas": deltas, "spells_cast_now": cast_now,
        "spells_mastered_now": mastered_now, "first_cast_now": first_cast_now, "staff": staff,
        "proficiency_exp": prof, "mana_gain": mana_gain, "costs": costs,
        "level_xp": level_xp.get("xp_gain", 0), "leveled_up": bool(level_xp.get("leveled_up")),
        "level": level_xp.get("level"),
        "s1_complete": bool(cs.get("s1_complete")), "s1_complete_now": complete_now,
        "blockers": blockers(rec, cs), "xp_full": cs["xp"] >= mp.STAGE1_XP_REQUIRED,
        # Đã niệm phép đầu tiên nhưng chưa có thầy nào chứng kiến để tặng gậy (L2)
        "awaiting_teacher": bool(rec.get("first_cast") and not rec.get("staff_gift")
                                 and not had_teacher and not rec.get("self_taught")),
    }


# ===================================================================
# ✨ CẤP 2 — MA THUẬT TRUNG CẤP (hệ thống luyện y hệt Cấp 1; data: data/magic_path.py khối "CẤP 2")
# ===================================================================
def _s2_started(rec: dict | None) -> bool:
    rec = rec or {}
    return any(int(c.get("stage") or 1) >= 2 or float(c.get("s2_xp", 0.0)) > 0 for c in (rec.get("classes") or {}).values())


def spell_progress2(rec: dict, spell_key: str) -> float:
    return float((rec.get("spells2") or {}).get(spell_key, 0.0))


def known_spells2(rec: dict | None, at: float | None = None) -> list[str]:
    at = mp.SPELL2_CAST_AT if at is None else at
    return [k for k in mp.S2_SPELL_KEYS if spell_progress2(rec or {}, k) >= at]


def _elem_locked2(bot, uid: int, spell2_key: str) -> bool:
    """Phép trung cấp TẤN CÔNG khác hệ với nguyên tố đã thức tỉnh -> KHOÁ, theo nguyên tố CỦA CHÍNH phép trung cấp (y hệt
    spell_locked của Cấp 1). Cần vì phép không có phép nền (VD Lôi Thương: chưa có phép sơ cấp hệ Lôi) thì khoá theo prereq
    không bắt được. Không khoá khi: phép hỗ trợ, chưa thức tỉnh nguyên tố nào, hoặc người chơi không có nguyên tố nào
    trong các phép tấn công Cấp 2 (VD chỉ có Quang) -> tránh kẹt không đủ phép hoàn tất."""
    sp2 = mp.S2_SPELLS[spell2_key]
    aw = _awakened(bot, uid)
    if sp2["branch"] == "support" or not aw or sp2["element"] in aw:
        return False
    return any(v["branch"] == "attack" and v["element"] in aw for v in mp.S2_SPELLS.values())


def _locked2(bot, uid: int, spell2_key: str) -> bool:
    """Phép trung cấp bị khoá nếu phép sơ cấp nền bị khoá theo nguyên tố đã thức tỉnh (spell_locked) HOẶC chính nó khác hệ."""
    pre = mp.S2_SPELLS[spell2_key].get("prereq")
    return bool((pre in mp.S1_SPELLS and spell_locked(bot, uid, pre)) or _elem_locked2(bot, uid, spell2_key))


def _affinity2(bot, uid: int, spell2_key: str) -> float:
    sp2 = mp.S2_SPELLS[spell2_key]
    pre = sp2.get("prereq")
    if pre in mp.S1_SPELLS:
        aff = affinity_mult(bot, uid, pre)
        return 0.0 if (aff > 0 and _elem_locked2(bot, uid, spell2_key)) else aff
    # Không có phép nền (VD Lôi Thương): tính theo nguyên tố của chính phép, giống affinity_mult của Cấp 1.
    if _elem_locked2(bot, uid, spell2_key):
        return 0.0
    aw = _awakened(bot, uid)
    if sp2["branch"] == "support" or not aw:
        return 1.0
    return 1.0 if sp2["element"] in aw else mp.ELEMENT_OFF_AFFINITY_MULT


def available_spells2(bot, uid: int, rec: dict | None = None) -> list[str]:
    """Phép trung cấp luyện được: phép nền đủ mốc (hoặc đã có tiến độ) và không bị khoá nguyên tố."""
    rec = rec if rec is not None else (get_record(bot, uid, create=False) or {})
    s1 = rec.get("spells") or {}
    return [k for k in mp.S2_SPELL_KEYS
            if (mp.s2_prereq_met(k, s1) or spell_progress2(rec, k) > 0) and not _locked2(bot, uid, k)]


def next_focus2(bot, uid: int) -> str | None:
    rec = get_record(bot, uid, create=False) or {}
    keys = available_spells2(bot, uid, rec)
    if not keys:
        return None

    def key(k):
        return (-_affinity2(bot, uid, k), -spell_progress2(rec, k))

    below = [k for k in keys if 0 < spell_progress2(rec, k) < mp.SPELL2_CAST_AT]
    if below:
        return sorted(below, key=key)[0]
    # Hoàn tất Cấp 2 đòi niệm được MỌI phép đang luyện được (xem s2_missing) -> luôn chọn phép chưa đụng tới trước,
    # chỉ khi mọi phép đã tới mốc niệm được mới quay lại mài phép lên 100%. (Luật cũ chỉ đi tìm phép mới khi chưa đủ 3.)
    fresh = [k for k in keys if spell_progress2(rec, k) <= 0]
    if fresh:
        return sorted(fresh, key=key)[0]
    rest = [k for k in keys if spell_progress2(rec, k) < mp.SPELL2_MAX]
    return sorted(rest, key=key)[0] if rest else keys[0]


def s2_missing(rec: dict, bot=None, uid: int | None = None) -> list[str]:
    """Phép trung cấp ĐANG LUYỆN ĐƯỢC (available_spells2: đủ phép nền, không khoá khác hệ) mà CHƯA niệm được.
    Hoàn tất Cấp 2 đòi danh sách này rỗng. Phép khoá khác hệ / thiếu phép nền KHÔNG tính (tránh kẹt vĩnh viễn).
    Không có bot/uid (gọi kiểu cũ) -> danh sách rỗng, chỉ còn luật S2_MIN_SPELLS_CAST."""
    if bot is None or uid is None:
        return []
    return [k for k in available_spells2(bot, uid, rec) if spell_progress2(rec, k) < mp.SPELL2_CAST_AT]


def s2_required_count(bot, uid: int, rec: dict | None = None) -> int:
    """Số phép trung cấp cần niệm được để hoàn tất Cấp 2 (dùng cho nhãn giao diện '(cần niệm được N)')."""
    rec = rec if rec is not None else (get_record(bot, uid, create=False) or {})
    return max(mp.S2_MIN_SPELLS_CAST, len(available_spells2(bot, uid, rec)))


def stage2_done(rec: dict, cs: dict, bot=None, uid: int | None = None) -> bool:
    return (float(cs.get("s2_xp", 0.0)) >= mp.STAGE2_XP_REQUIRED
            and len(known_spells2(rec)) >= mp.S2_MIN_SPELLS_CAST
            and not s2_missing(rec, bot, uid))


def blockers2(rec: dict, cs: dict, bot=None, uid: int | None = None) -> list[str]:
    out = []
    if float(cs.get("s2_xp", 0.0)) < mp.STAGE2_XP_REQUIRED:
        out.append("xp")
    if len(known_spells2(rec)) < mp.S2_MIN_SPELLS_CAST or s2_missing(rec, bot, uid):
        out.append("spells")
    return out


def refresh_s2_complete(bot, uid: int, rec: dict | None = None) -> bool:
    """Gỡ cờ s2_complete đã bật theo luật CŨ (mới 3 phép) nếu theo luật hiện tại còn phép chưa niệm được.
    Trả True nếu có đổi cờ (caller nhớ save_state). Gọi trước khi đọc cs['s2_complete'] (enable_autotrain, _train_stage2)."""
    rec = rec if rec is not None else (get_record(bot, uid, create=False) or {})
    changed = False
    for c in (rec.get("classes") or {}).values():
        if c.get("s2_complete") and not stage2_done(rec, c, bot, uid):
            c["s2_complete"] = False
            changed = True
    return changed


def _player_age(bot, uid: int):
    """HOOK tuổi nhân vật (M2 Thần Đồng). Thử vài nguồn quen thuộc; không có -> None (không phát sự kiện).
    ⚠️ Nối vào nguồn tuổi thật của game bằng cách sửa hàm này."""
    for attr in ("player_age", "player_ages"):
        v = (getattr(bot, attr, None) or {}).get(uid)
        if isinstance(v, dict):
            v = v.get("age")
        if isinstance(v, (int, float)):
            return float(v)
    return None


def _train_stage2(bot, uid: int, ck: str, effort, focus, now, rng, drain) -> dict:
    """Một buổi luyện Cấp 2. Cùng công thức Cấp 1 (compute_fit/speed), khác bảng phép + hằng số mp.*2/STAGE2."""
    if ck not in mp.MAGIC_PATH_CLASSES:
        return {"ok": False, "reason": "bad_class"}
    rec = get_record(bot, uid, create=True)
    cs = rec["classes"].setdefault(ck, new_class_record())
    if mp.STAGE2_REQUIRES_S1_COMPLETE and not cs.get("s1_complete"):
        return {"ok": False, "reason": "s1_incomplete"}
    refresh_s2_complete(bot, uid, rec)   # cờ cũ (luật 3 phép) -> gỡ nếu còn phép chưa niệm được
    if cooldown_remaining(bot, uid, ck, now) > 0:
        return {"ok": False, "reason": "cooldown"}
    mana_cost = 0
    if drain:
        from core import user_level
        mana_cost = train_mana_cost(bot, uid)
        mana_now, _mcap = user_level.get_mana(bot, uid)
        if mana_now < mana_cost:
            return {"ok": False, "reason": "not_enough_mana", "cost": mana_cost, "mana_now": mana_now}
    if cs.get("source2") is None:
        cs["source2"] = {"kind": "self", "since": now, "sessions": 0, "stage": 2, "adapt_left": 0}
    src = cs["source2"]
    plan = _plan_of_source(bot, uid, ck, rec, cs, stage=2)
    kind = plan["kind"]
    # Nguồn học phải dạy được Cấp 2 (thầy max_stage >= 2 / giáo án đúc kết ở Cấp 2)
    if kind == "npc" and int((plan.get("teacher") or {}).get("max_stage", 1)) < 2:
        return {"ok": False, "reason": "teacher_stage"}
    if kind == "player" and int((src.get("plan") or {}).get("stage", 1)) < 2:
        return {"ok": False, "reason": "teacher_stage"}
    if kind == "self":
        effort = clean_effort(effort) or clean_effort(cs.get("last_self_effort"))
        if effort is None:
            return {"ok": False, "reason": "no_effort"}
        cs["last_self_effort"] = dict(effort)
    else:
        effort = clean_effort(plan["emphasis"])

    avail = available_spells2(bot, uid, rec)
    if not avail:
        return {"ok": False, "reason": "spell_prereq"}
    if focus not in avail:
        lf = cs.get("s2_last_focus")
        focus = lf if (lf in avail and spell_progress2(rec, lf) < mp.SPELL2_CAST_AT) else next_focus2(bot, uid)
    cs["s2_last_focus"] = focus
    cs["stage"] = 2

    info = compute_fit(bot, uid, ck, effort=effort if kind == "self" else None, stage=2)
    adapt = sp.ADAPT_MULT if int(src.get("adapt_left", 0)) > 0 else 1.0
    speed = info["speed"] * adapt
    had_teacher = kind in ("npc", "player")

    # --- XP Cấp 2 + log công sức riêng ---
    was_done = bool(cs.get("s2_complete"))
    xp_before = float(cs.get("s2_xp", 0.0))
    cs["s2_xp"] = min(mp.STAGE2_XP_REQUIRED, xp_before + mp.STAGE2_BASE_XP_PER_SESSION * speed)
    gained = cs["s2_xp"] - xp_before
    log = cs.setdefault("s2_log", {})
    for k, v in effort.items():
        log[k] = log.get(k, 0.0) + v
    cs["s2_sessions"] = int(cs.get("s2_sessions", 0)) + 1
    src["sessions"] = int(src.get("sessions", 0)) + 1
    if int(src.get("adapt_left", 0)) > 0:
        src["adapt_left"] = int(src["adapt_left"]) - 1
    if had_teacher:
        rec["teacher_sessions"] = int(rec.get("teacher_sessions", 0)) + 1

    # --- Lĩnh ngộ phép trung cấp ---
    spells2 = rec.setdefault("spells2", {})
    base = mp.SPELL2_BASE_PER_SESSION * speed * spell_pillar_factor(effort)
    deltas: dict[str, float] = {}
    cast_now: list[str] = []
    mastered_now: list[str] = []
    munen_cross = False
    for k in mp.S2_SPELL_KEYS:
        before = float(spells2.get(k, 0.0))
        aff = _affinity2(bot, uid, k)
        if k == focus:
            d = base * mp.SPELL_FOCUS_SHARE * aff
        elif before >= mp.SPELL2_CAST_AT:
            d = base * mp.SPELL2_SPILLOVER * aff
        else:
            continue
        after = min(mp.SPELL2_MAX, before + d)
        if after - before <= 0:
            continue
        spells2[k] = after
        deltas[k] = after - before
        if before < mp.SPELL2_CAST_AT <= after:
            cast_now.append(k)
            grant_skill(bot, uid, k)
        if before < mp.SPELL2_MAX <= after:
            mastered_now.append(k)
        if before < mp.MUNEN_AT <= after:
            munen_cross = True

    # --- Cột mốc: phép trung cấp đầu tiên (+ Thần Đồng M2), quá tay (M3), vô niệm (M4) ---
    first_cast_now = prodigy_now = False
    if cast_now and rec.get("first_cast2") is None:
        rec["first_cast2"] = {"spell": cast_now[0], "at": now, "with_teacher": had_teacher, "class": ck}
        first_cast_now = True
        age = _player_age(bot, uid)
        if mp.is_child_prodigy(age) and rec.get("prodigy") is None:
            rec["prodigy"] = {"at": now, "age": age, "spell": cast_now[0]}
            prodigy_now = True
    overshoot = None
    for k in cast_now:
        if mp.S2_SPELLS[k]["branch"] == "attack":
            if rng.random() < mp.OVERSHOOT_CHANCE.get(k, mp.OVERSHOOT_CHANCE_DEFAULT):
                overshoot = k
                break
    munen_now = False
    if munen_cross and not rec.get("munen_at"):
        rec["munen_at"] = now
        munen_now = True

    # --- Thông Thạo Skill + Mana ---
    prof = 0
    if spells2.get(focus, 0.0) >= mp.SPELL2_CAST_AT:
        prof = add_spell_proficiency(bot, uid, focus, mp.STAGE2_SPELL_EXP_PER_SESSION * speed, rng)
    mana_gain = 0.0
    cap = mp.mana_bonus_cap(True)
    if rec.get("mana_bonus", 0.0) < cap:
        mana_gain = mp.MANA_BONUS_PER_SESSION_S2 * (effort.get("cam_nhan", 0.0) / 0.25)
        mana_gain = max(0.0, min(mana_gain, cap - rec.get("mana_bonus", 0.0)))
        rec["mana_bonus"] = float(rec.get("mana_bonus", 0.0)) + mana_gain

    # --- Hoàn tất Cấp 2 ---
    complete_now = False
    if not was_done and stage2_done(rec, cs, bot, uid):
        cs["s2_complete"] = True
        complete_now = True

    cs["last_trained_at"] = now
    rec["last_class_key"] = ck
    costs = _drain_hunger(bot, uid) if drain else {}
    if drain and mana_cost:
        from core import user_level
        user_level.spend_mana(bot, uid, mana_cost)
        costs["Mana"] = -float(mana_cost)
    level_xp = _grant_train_xp(bot, uid, plan["mode"]) if drain else {}

    return {
        "ok": True, "reason": None, "stage": 2, "class": ck, "kind": kind, "mode": plan["mode"],
        "teacher_name": plan["label"] if kind != "self" else None, "teacher": plan["teacher"],
        "effort": dict(effort), "gained": gained, "progress": cs["s2_xp"], "required": mp.STAGE2_XP_REQUIRED,
        "fit": info["fit"], "fit_band": info["band"], "talent_band": info["talent_band"], "speed": speed,
        "adapting": adapt < 1.0, "focus": focus, "spell_deltas": deltas, "spells_cast_now": cast_now,
        "spells_mastered_now": mastered_now, "first_cast_now": first_cast_now, "prodigy_now": prodigy_now,
        "overshoot_spell": overshoot, "munen_now": munen_now, "staff": None,
        "proficiency_exp": prof, "mana_gain": mana_gain, "costs": costs,
        "level_xp": level_xp.get("xp_gain", 0), "leveled_up": bool(level_xp.get("leveled_up")),
        "level": level_xp.get("level"),
        "s2_complete": bool(cs.get("s2_complete")), "s2_complete_now": complete_now,
        "blockers": blockers2(rec, cs, bot, uid), "xp_full": cs["s2_xp"] >= mp.STAGE2_XP_REQUIRED,
        "awaiting_teacher": False,
    }


# ===================================================================
# ⚔️ UY LỰC CẤP 2 (M4) — core chiến đấu / skill gọi
# ===================================================================
def spell2_for_skill(skill_key: str) -> str | None:
    """Key phép trung cấp TẤN CÔNG ứng với skill_key (None nếu không phải phép trung cấp tấn công)."""
    return next((k for k, s in mp.S2_SPELLS.items() if s["skill_key"] == skill_key and s["branch"] == "attack"), None)


def insight_share(bot, uid: int) -> float:
    """Tỉ trọng trụ Hình Dung (hiểu nguyên lý) trong log luyện Cấp 2 (rỗng -> log Cấp 1)."""
    rec = get_record(bot, uid, create=False) or {}
    for field in ("s2_log", "log"):
        tot = hd = 0.0
        for cs in (rec.get("classes") or {}).values():
            for k, v in (cs.get(field) or {}).items():
                tot += v
                if k == "hinh_dung":
                    hd += v
        if tot > 0:
            return hd / tot
    return 0.0


def _mana_max(bot, uid: int) -> float:
    try:
        from core import user_level
        return float(user_level.get_mana(bot, uid)[1])
    except Exception:
        return 0.0


def skill_dmg_base(bot, uid: int, skill_key: str, base_dmg: float) -> float:
    """dmg_base thực dùng khi niệm `skill_key`: phép trung cấp tấn công -> overcharge (vô niệm + mana + nguyên lý);
    skill khác -> trả nguyên base_dmg."""
    k = spell2_for_skill(skill_key)
    if not k:
        return base_dmg
    rec = get_record(bot, uid, create=False) or {}
    return mp.overcharge_dmg_base(k, base_dmg, spell_progress2(rec, k), _mana_max(bot, uid), insight_share(bot, uid))


def is_munen(bot, uid: int, skill_key: str) -> bool:
    """Phép trung cấp này đã vô niệm chưa (lĩnh ngộ >= MUNEN_AT) -> core cộng MUNEN_SPEED_BONUS tốc niệm."""
    k = spell2_for_skill(skill_key)
    rec = get_record(bot, uid, create=False) or {}
    return bool(k) and mp.munen_unlocked(spell_progress2(rec, k))


def support_caps_for(bot, uid: int, skill_key: str) -> dict:
    rec = get_record(bot, uid, create=False) or {}
    return mp.support_caps(skill_key, rec.get("spells2"))


# ===================================================================
# 🧰 HỖ TRỢ THƯƠNG TỔN (M5) — dùng khi niệm Trị Liệu / Giải Độc lên người bị thương tổn (hệ DOT, core/injury_status.py)
# ===================================================================
def _injury_env():
    from core import injury_status as _inj
    from data.injury_status import INJURY_TYPES, TREATMENTS
    return _inj, INJURY_TYPES, TREATMENTS


def heal_injuries(bot, caster: int, target: int, rng=random) -> dict:
    """Trị Liệu lên thương tổn của `target`. Cấp 1: chỉ Chảy Máu NHẸ (cần Bác Sĩ cho phần còn lại). Cấp 2: gần như mọi
    thương tổn, KHÔNG cần Bác Sĩ — trừ bệnh ma lực (Hoá Đá, Ma Thạch, hút ma lực) và ca cực nặng (Suy Đa Tạng).
    Trả {"ok", "stage", "cured", "failed", "blocked", "untouched"} (mỗi mục: list (key, severity[, reason])).
    Mana / hồi HP do tầng skill lo; hàm này CHỈ xoá thương tổn đã khỏi."""
    _inj, INJURY_TYPES, TREATMENTS = _injury_env()
    caps = support_caps_for(bot, caster, "basic_healing")
    active = _inj.get_active_injuries(bot, target)
    if not active:
        return {"ok": False, "reason": "nothing_to_treat"}
    if caps["stage"] >= 2:
        plan = mp.heal2_plan(active, INJURY_TYPES, TREATMENTS, caps.get("mastery2", 0.0), rng)
    else:
        plan = {"cured": [], "failed": [], "blocked": [], "untouched": []}
        for key, e in active.items():
            sev = (e or {}).get("severity", "mild")
            ok = key in mp.HEAL_CURES_INJURIES and mp._sev_idx(sev) <= mp._sev_idx(mp.HEAL_MAX_INJURY_SEVERITY)
            (plan["cured"].append((key, sev)) if ok else plan["blocked"].append((key, sev, "beyond_stage1")))
    store = _inj._entries(bot, target)
    for key, _sev in plan["cured"]:
        store.pop(key, None)
    return {"ok": True, "stage": caps["stage"], **plan}


def detox_injuries(bot, caster: int, target: int, rng=random) -> dict:
    """Giải Độc lên thương tổn "poison" của `target`: Cấp 1 tới mức Vừa (độc thường); Cấp 2 tới mức Nặng (độc mạnh;
    mức Nặng có xác suất theo lĩnh ngộ)."""
    _inj, _types, _tr = _injury_env()
    caps = support_caps_for(bot, caster, "basic_detox")
    active = _inj.get_active_injuries(bot, target)
    entry = (active or {}).get("poison")
    if not entry:
        return {"ok": False, "reason": "nothing_to_treat"}
    sev = entry.get("severity", "mild")
    if mp._sev_idx(sev) > mp._sev_idx(caps["max_injury_severity"]):
        return {"ok": True, "stage": caps["stage"], "cured": [], "failed": [], "blocked": [("poison", sev, "beyond_stage")]}
    chance = 1.0 if sev != "severe" else mp.heal2_cure_chance("severe", caps.get("mastery2", 0.0))
    if rng.random() < chance:
        _inj._entries(bot, target).pop("poison", None)
        return {"ok": True, "stage": caps["stage"], "cured": [("poison", sev)], "failed": [], "blocked": []}
    return {"ok": True, "stage": caps["stage"], "cured": [], "failed": [("poison", sev)], "blocked": []}