"""core/shadow_duel.py — "Bóng": đối thủ Tranh Danh là bản sao của chính người chơi (BẢN NHÁP v3, chưa chạy với bot thật).

LUẬT
  0. HAI CHẾ ĐỘ (meta["mode"]): "title" = Tranh Danh với Bóng (CHỈ ứng viên Cấp 4 chưa là Vương, đúng luật cũ bên dưới);
     "practice" = LUYỆN TẬP với Bóng — mọi cấp 1-5, kể cả Kiếm Vương: KHÔNG phong Vương, KHÔNG ghi thắng/thua Tranh Danh,
     KHÔNG cooldown, KHÔNG bị chặn bởi người thật đồng cấp. Bóng luôn dựng theo ĐÚNG lớp kiếm được chọn (pick_class_key):
     đã có lớp lên Vương -> chỉ lớp Cấp 5 (Vương) được tính; chưa có Vương -> ứng viên Tranh Danh; còn lại -> lớp Cấp cao nhất.
  0b. CHẾ ĐỘ "saint" = Thử Thánh với Bóng: CHỈ mở LỐI CHO NGƯỜI ĐẦU TIÊN — lớp Cấp 5 đủ tư cách Thử Thánh
     (s6.is_saint_candidate) VÀ server CHƯA có Thánh nào cùng lưu phái. Bóng được dựng thành Thánh (apply_saint_promotion
     trên bản sao) nên mạnh hơn bản gốc. Thắng = ghi saint_trial_wins + phong Thánh; thua = cooldown Thử Thánh.
     Đã có Thánh cùng lưu phái -> chỉ còn chế độ "practice" (phải đấu Thánh/Vương thật).
  1. (chế độ "title") Ưu tiên NGƯỜI THẬT: Bóng CHỈ được tạo khi không có ai đồng cấp (ứng viên Cấp 4 / Kiếm Vương có QTT,
     theo swp.list_title_opponents) để đấu. Có người -> spawn_shadow trả {"ok": False, "reason": "real_opponent_exists"}.
  2. Chỉ người đã lập Hồn Thư (user_level.has_soul_book) mới có Bóng.
  3. Bóng DÙNG Y HỆT bạn: sao chép MỌI dict bot.player_* đang chứa uid (Level/Mana, trang bị, mastery, proficiency kỹ năng,
     kho đồ, record Kiếm Đạo, Sinh Mệnh Tuần...). Nhờ đó HP trần, vũ khí, MPKK/QTT, kỹ năng đều giống từng người.
  4. Mỗi Bóng có image_url riêng: set_shadow_image() > ảnh avatar cog truyền vào > SHADOW_DEFAULT_IMAGE_URL.
  5. Bóng chỉ tồn tại trong trận; xong là xoá sạch (finally).
  6. AI lượt Bóng (shadow_turn): dùng Skill Cá Nhân (Mana) VÀ Skill Vũ Khí (Thể Lực) như người chơi; ngoài tầm thì
     ưu tiên bắn skill hoặc áp sát; kề sát mà còn skill dùng được thì có thể lùi ra để "kite". Cog truyền khoảng cách
     (in_reach / can_retreat / weapon_ok) và tự xử lý hai action "approach" / "retreat".

VÁ BẮT BUỘC ở core/sword_path.py::list_title_opponents (để người khác không thấy Bóng):
        if uid == user_id or uid < 0:
            continue
Gọi purge_orphan_shadows(bot) lúc bot khởi động (phòng bot sập giữa trận).
"""
from __future__ import annotations

import copy
import random
import time

from core import economy, stamina, user_level
from core import personal_skill_duel as psd
from core import sword_path as swp
from core import weapon_skills as wskill
from data import sword_path_stage6 as s6
from data.personal_skills import PERSONAL_SKILLS

SHADOW_DEFAULT_IMAGE_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1555563672917516298/the-blade-lineage-mentor-from-a-not-so-distant-future-v0-l0hx76kjesqg1.webp?backend=b2&ex=6ac0fb10&is=6abfa990&hm=7c470331655e87620517e39ea433904e2fa45e198ba444681289e1b9aad86b99&"   # <- ĐỔI thành ảnh bóng mặc định của bạn
_IMG_ATTR = "player_shadow_image"          # dict[user_id, url]; nhớ đăng ký vào save/load state nếu muốn lưu lâu dài
_CLONE_PREFIX = "player_"
_CLONE_SKIP_PREFIXES = ("player_golem", "player_shadow_image")   # trạng thái tạm / meta Bóng, không bê sang Bóng
SKILL_CHANCE = 0.35        # xác suất mỗi lượt Bóng thử dùng kỹ năng (nếu có skill dùng được)
HEAL_BELOW_PCT = 0.5       # chỉ dùng skill hồi máu khi HP Bóng dưới mức này
FAR_SKILL_CHANCE = 0.6     # xác suất thử dùng skill khi người chơi Ở NGOÀI TẦM Đánh Thường của Bóng (ưu tiên bắn xa)
WEAPON_SKILL_SHARE = 0.5   # khi đã quyết dùng skill: xác suất thử Skill Vũ Khí TRƯỚC (còn lại thử Skill Cá Nhân trước)
MAX_WEAPON_TRIES = 3       # số Skill Vũ Khí thử tối đa mỗi lượt (skill bị gate từ chối không tốn Thể Lực nên thử cái khác)
SAINT_SURRENDER_COOLDOWN_WORLD_DAYS = 7.0   # bỏ cuộc Bóng Thánh: chờ ngắn hơn thua KO (60). Không bằng 0 để khỏi lách cooldown.
SHADOW_SAINT_XP_PROGRESS = 0.5   # Bóng Thánh: coi như đã luyện ngần này tỉ lệ XP Cấp 6 (đẩy đặc trưng lưu phái lên)
KITE_CHANCE = 0.4          # xác suất Bóng lùi ra khi đang kề sát, được phép lùi và còn skill dùng được từ xa


def shadow_id(pid: int) -> int:
    return -abs(pid)


def is_shadow(uid: int) -> bool:
    return uid < 0


def has_shadow(bot, pid: int) -> bool:
    return shadow_id(pid) in getattr(bot, "_shadow_clones", {})


def shadow_mode(bot, pid: int) -> str | None:
    """Chế độ trận Bóng đang diễn ra: "title" | "saint" | "practice" (None nếu không có trận)."""
    meta = getattr(bot, "_shadow_clones", {}).get(shadow_id(pid))
    return None if meta is None else (meta.get("mode") or "title")


# ---------------------------------------------------------------- ảnh bóng
def set_shadow_image(bot, pid: int, url: str | None) -> None:
    if not hasattr(bot, _IMG_ATTR):
        setattr(bot, _IMG_ATTR, {})
    d = getattr(bot, _IMG_ATTR)
    if url:
        d[pid] = url
    else:
        d.pop(pid, None)


def get_shadow_image_url(bot, pid: int, avatar_url: str | None = None) -> str:
    return getattr(bot, _IMG_ATTR, {}).get(pid) or avatar_url or SHADOW_DEFAULT_IMAGE_URL


# ---------------------------------------------------------------- điều kiện tạo Bóng
def real_opponents(bot, pid: int, opponent_filter=None) -> list[dict]:
    """Người thật đồng cấp (Cấp 4 / Vương, có QTT), BỎ QUA mọi Bóng. opponent_filter(entry)->bool để cog lọc thêm
    (cùng server, đang online...). Không lọc theo class_key: đồng cấp là đủ."""
    out = [o for o in swp.list_title_opponents(bot, pid, None) if not is_shadow(o["user_id"])]
    if opponent_filter:
        out = [o for o in out if opponent_filter(o)]
    return out


def shadow_available(bot, pid: int, class_key: str, opponent_filter=None) -> dict:
    """Trả {"ok": True, "mode": "title" | "practice"} hoặc {"ok": False, "reason": ...}.
    - Ứng viên Tranh Danh (Cấp 4, chưa Vương): chế độ "title" — giữ nguyên luật cooldown + ưu tiên người thật.
    - Mọi trường hợp còn lại (Cấp 1-4 chưa đủ tư cách, Kiếm Vương Cấp 5): chế độ "practice" — luyện tập, không ảnh hưởng Tranh Danh."""
    if not user_level.has_soul_book(bot, pid):
        return {"ok": False, "reason": "no_soul_book"}
    if has_shadow(bot, pid):
        return {"ok": False, "reason": "already_active"}
    rec = swp.get_record(bot, pid, create=False)
    if class_key not in ((rec or {}).get("classes") or {}):
        return {"ok": False, "reason": "no_class"}
    st = swp.title_match_status(bot, pid, class_key)
    if st["candidate"] and not st["king"]:
        if st["cooldown"] > 0:
            return {"ok": False, "reason": "cooldown", "cooldown": st["cooldown"]}
        opps = real_opponents(bot, pid, opponent_filter)
        if opps:
            return {"ok": False, "reason": "real_opponent_exists", "opponents": opps}   # ưu tiên người thật
        return {"ok": True, "mode": "title"}
    if st["king"] and saint_shadow_check(bot, pid, class_key)["ok"]:
        return {"ok": True, "mode": "saint"}
    return {"ok": True, "mode": "practice"}


# ---------------------------------------------------------------- Bóng Thánh (chỉ mở lối cho người đầu tiên)
def _saints_in_school(bot, school: str | None):
    """Số Thánh THẬT (uid >= 0) cùng lưu phái trên server; None nếu core chưa có hàm đếm (ĐÓNG: không mở Bóng Thánh).
    Dùng swp._saint_count (đã bỏ qua uid<0); lỗi/thiếu -> tự đếm, BỎ QUA Bóng."""
    fn = getattr(swp, "_saint_count", None)
    if callable(fn):
        try:
            return int(fn(bot, school))
        except Exception:
            pass
    store = getattr(bot, "player_sword_path", None)
    if not isinstance(store, dict):
        return None
    return sum(1 for uid, rec in store.items()
               if uid >= 0 and any(c and c.get("stage", 1) >= 6 and c.get("school") == school
                                   for c in (rec.get("classes") or {}).values()))


def _cooldown_seconds(days: float | None = None) -> float:
    gt = getattr(swp, "game_time", None)
    days = s6.SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS if days is None else days
    fn = getattr(gt, "real_seconds_for_server_days", None)
    try:
        return float(fn(days)) if callable(fn) else days * 86400.0
    except Exception:
        return days * 86400.0


def saint_shadow_check(bot, pid: int, class_key: str) -> dict:
    """{"ok": True} nếu được Thử Thánh với Bóng, hoặc {"ok": False, "reason": ...}."""
    rec = swp.get_record(bot, pid, create=False) or {}
    cs = swp._cs(rec, class_key)
    if int(cs.get("stage", 0)) != 5:
        return {"ok": False, "reason": "not_king"}
    talent = rec.get("talent")
    blockers = s6.saint_trial_blockers(cs, talent)          # không truyền saints_in_school: ghế tự kiểm bên dưới
    if blockers:
        return {"ok": False, "reason": "not_candidate", "blockers": blockers}
    n = _saints_in_school(bot, cs.get("school"))
    if n is None:
        return {"ok": False, "reason": "cannot_count_saints"}
    if n > 0:
        return {"ok": False, "reason": "saint_exists"}      # đã có Thánh: phải đấu người thật
    lost = cs.get("saint_trial_lost_at")
    if lost is not None and (time.time() - float(lost)) < _cooldown_seconds():
        return {"ok": False, "reason": "cooldown"}
    return {"ok": True}


def _make_shadow_saint(bot, sid: int, class_key: str) -> None:
    """Dựng Bóng thành Thánh trên BẢN SAO record (không đụng record thật)."""
    rec_s = swp.get_record(bot, sid, create=False)
    if not rec_s:
        return
    cs = swp._cs(rec_s, class_key)
    s6.apply_saint_promotion(cs)
    cs["xp"] = s6.STAGE6_XP_REQUIRED * SHADOW_SAINT_XP_PROGRESS
    cs["saint_trial_wins"] = []


# ---------------------------------------------------------------- sao chép / dọn
def _clone_player_state(bot, pid: int, sid: int) -> list[str]:
    cloned = []
    for name, d in list(vars(bot).items()):
        if not name.startswith(_CLONE_PREFIX) or name.startswith(_CLONE_SKIP_PREFIXES):
            continue
        if isinstance(d, dict) and pid in d:
            try:
                d[sid] = copy.deepcopy(d[pid])
                cloned.append(name)
            except Exception:
                continue
    return cloned


def _scrub(bot, uid_pred) -> int:
    n = 0
    for name, d in list(vars(bot).items()):
        if isinstance(d, dict) and (name.startswith(("player_", "duel_"))):
            for k in [k for k in d if isinstance(k, int) and uid_pred(k)]:
                d.pop(k, None)
                n += 1
    return n


def spawn_shadow(bot, pid: int, class_key: str, hp_pct: float = 1.0, avatar_url: str | None = None,
                 opponent_filter=None) -> dict:
    """Tạo Bóng. hp_pct<=1.0 (trần HP theo Level đã sao chép). Trả {"ok","shadow_id","image_url"} hoặc {"ok":False,"reason"}."""
    chk = shadow_available(bot, pid, class_key, opponent_filter)
    if not chk["ok"]:
        return chk
    sid = shadow_id(pid)
    if not hasattr(bot, "_shadow_clones"):
        bot._shadow_clones = {}
    mana_now, _ = user_level.get_mana(bot, pid)
    bot._shadow_clones[sid] = {"owner": pid, "class_key": class_key, "mode": chk["mode"],
                               "player_hp_start": economy.get_hardcore_hp(bot, pid),
                               "player_mana_start": mana_now,
                               "player_stamina_start": stamina.get_stamina(bot, pid)[0],
                               "week": getattr(economy, "_current_week_key", lambda: None)(),
                               "image_url": get_shadow_image_url(bot, pid, avatar_url)}
    try:
        _clone_player_state(bot, pid, sid)
        economy.admin_revive_hardcore_hp(bot, sid)               # Bóng đầy máu
        if hp_pct < 1.0:
            cap = economy.hardcore_hp_cap(bot, sid)
            economy.admin_remove_hardcore_hp(bot, sid, round((1.0 - hp_pct) * cap))
        _, mcap = user_level.get_mana(bot, sid)
        user_level.admin_add_mana(bot, sid, mcap)                # Bóng đầy mana (MPKK/QTT dùng được như bạn lúc đầy)
        stamina.fill_stamina(bot, sid)                           # Bóng đầy Thể Lực (trần theo Level đã sao chép), giống Mana
        if chk["mode"] == "saint":
            try:
                _make_shadow_saint(bot, sid, class_key)           # Bóng Thánh: lỗi thì vẫn đấu được, chỉ kém mạnh hơn
            except Exception:
                pass
    except Exception:
        despawn_shadow(bot, pid)
        raise
    return {"ok": True, "shadow_id": sid, "mode": chk["mode"], "image_url": bot._shadow_clones[sid]["image_url"]}


def pick_class_key(bot, pid: int) -> str | None:
    """Lớp kiếm để dựng Bóng (None = chưa có lớp kiếm nào). Thứ tự ưu tiên:
    1) lớp ĐÃ lên Vương (Cấp 5) — đã là Vương thì chỉ Bóng Cấp 5 được tính;
    2) lớp là ứng viên Tranh Danh (chế độ "title");
    3) lớp có Cấp kiếm thuật cao nhất (chế độ "practice")."""
    rec = swp.get_record(bot, pid, create=False)
    classes = (rec or {}).get("classes") or {}
    if not classes:
        return None
    status = {ck: swp.title_match_status(bot, pid, ck) for ck in classes}
    for ck in classes:
        if status[ck]["king"]:
            return ck
    for ck in classes:
        if status[ck]["candidate"]:
            return ck
    return max(classes, key=lambda ck: (classes[ck] or {}).get("stage", 1))


def shadow_image(bot, pid: int) -> str | None:
    return getattr(bot, "_shadow_clones", {}).get(shadow_id(pid), {}).get("image_url")


def despawn_shadow(bot, pid: int) -> None:
    sid = shadow_id(pid)
    psd.clear_duel_transient_state(bot, sid)
    _scrub(bot, lambda k: k == sid)
    getattr(bot, "_shadow_clones", {}).pop(sid, None)


def purge_orphan_shadows(bot) -> int:
    """Gọi 1 lần khi khởi động bot, NGAY SAU load_state: (1) hoàn HP/Mana thật cho người đang đấu Bóng lúc bot sập
    (chỉ khi vẫn cùng tuần ISO — sang tuần mới thì HP đã reset, không hoàn); (2) xoá mọi user_id ÂM còn sót."""
    week_now = getattr(economy, "_current_week_key", lambda: None)()
    for sid, meta in list(getattr(bot, "_shadow_clones", {}).items()):
        pid = meta.get("owner")
        if pid is None:
            continue
        same_week = meta.get("week") in (None, week_now)   # sang tuần mới: HP đã reset -> chỉ hoàn Mana
        try:
            _restore_player(bot, pid, meta, restore_hp=same_week)
        except Exception:
            continue
    if hasattr(bot, "_shadow_clones"):
        bot._shadow_clones.clear()
    return _scrub(bot, lambda k: k < 0)


# ---------------------------------------------------------------- trận đấu
def shadow_hp(bot, pid: int) -> int:
    return economy.get_hardcore_hp(bot, shadow_id(pid))


def _try_skill(bot, sid: int, pid: int, rng) -> dict | None:
    """Thử dùng 1 kỹ năng Bóng đang sở hữu (bản sao skill của người chơi). Trả result của cast_skill nếu thành công,
    None nếu không có skill dùng được / thiếu mana / không thuộc hệ Thuỷ (khi đó Bóng quay về đánh thường)."""
    owned = list(getattr(bot, "player_personal_skills", {}).get(sid, ()))
    rng.shuffle(owned)
    hp_pct = economy.get_hardcore_hp(bot, sid) / max(1, economy.hardcore_hp_cap(bot, sid))
    for key in owned:
        data = PERSONAL_SKILLS.get(key)
        if not data:
            continue
        try:
            sub = psd.classify_water_subtype(data)
        except Exception:
            continue
        if sub == "heal" and hp_pct >= HEAL_BELOW_PCT:
            continue
        if sub == "support" and rng.random() > 0.3:
            continue
        res = psd.cast_skill(bot, sid, pid, key, in_duel=True, ally_id=sid)   # ally_id=sid: skill "ally" buff chính Bóng, không buff người chơi
        if res.get("ok"):
            return res
    return None


def _weapon_candidates(bot, sid: int) -> list[dict]:
    """Skill Vũ Khí đã mở khoá của vũ khí Bóng đang cầm (bản sao trang bị của người chơi). Bỏ Skill Song Vũ Khí.
    Lỗi/không có vũ khí -> []."""
    try:
        info = wskill.available_skills_for_equipped(bot, sid)
    except Exception:
        return []
    if not info.get("ok"):
        return []
    return [s for s in info.get("unlocked", []) if not s.get("dual_wield")]


def _weapon_cost(bot, sid: int, skill: dict) -> int:
    """Thể Lực thật mà prepare_weapon_skill() sẽ trừ cho skill này (cùng công thức: nhân stamina_cost_mult của Cấp
    Kiếm Thuật). Lỗi tra hệ số -> dùng giá gốc."""
    cost = skill["stamina_cost"]
    try:
        class_key = skill.get("weapon_class")
        if class_key in wskill.equipment.WEAPON_CLASSES:
            cost = max(1, round(cost * swp.stage3_combat_modifiers(bot, sid, class_key)["stamina_cost_mult"]))
    except Exception:
        pass
    return cost


def _try_weapon_skill(bot, sid: int, pid: int, rng, weapon_ok=None) -> dict | None:
    """Thử dùng 1 Skill Vũ Khí lên người chơi. weapon_ok(skill_data)->bool do cog truyền: skill này với tới người chơi
    ở khoảng cách hiện tại không (None = không giới hạn). Trả result của use_weapon_skill nếu thành công, None nếu không
    có skill nào dùng được (use_weapon_skill từ chối trước khi trừ Thể Lực nên thử tiếp skill khác không tốn gì)."""
    cands = _weapon_candidates(bot, sid)
    rng.shuffle(cands)
    tries = 0
    for skill in cands:
        if weapon_ok is not None and not weapon_ok(skill):
            continue
        if not stamina.has_enough_stamina(bot, sid, _weapon_cost(bot, sid, skill)):
            continue
        tries += 1
        res = wskill.use_weapon_skill(bot, sid, pid, skill["key"], in_duel=True, rng=rng)
        if res.get("ok"):
            return res
        if tries >= MAX_WEAPON_TRIES:
            break
    return None


def _has_offensive_skill(bot, sid: int) -> bool:
    """Bóng còn Mana và có ít nhất 1 Skill Cá Nhân tấn công (không phải hồi máu / hỗ trợ). Mana chỉ kiểm > 0
    (chưa biết chi phí từng skill) -> Bóng có thể lùi rồi không đủ Mana, lúc đó nó chỉ mất 1 lượt."""
    try:
        if user_level.get_mana(bot, sid)[0] <= 0:
            return False
    except Exception:
        return False
    for key in getattr(bot, "player_personal_skills", {}).get(sid, ()):
        data = PERSONAL_SKILLS.get(key)
        if not data:
            continue
        try:
            if psd.classify_water_subtype(data) not in ("heal", "support"):
                return True
        except Exception:
            continue
    return False


def _has_ranged_weapon_skill(bot, sid: int) -> bool:
    """Bóng có Skill Vũ Khí TẦM XA mà đủ Thể Lực thật để dùng ngay."""
    for skill in _weapon_candidates(bot, sid):
        if wskill.weapon_skill_range(skill) == "ranged" and stamina.has_enough_stamina(bot, sid, _weapon_cost(bot, sid, skill)):
            return True
    return False


def shadow_turn(bot, pid: int, rng=random, in_reach: bool = True, can_retreat: bool = False, weapon_ok=None) -> dict:
    """AI 1 lượt của Bóng (cog gọi sau mỗi lượt của người chơi, kể cả lúc Bóng đang áp sát).

    in_reach: người chơi đang trong tầm Đánh Thường của Bóng. can_retreat: lùi 1 bước đủ đưa Bóng ra khỏi tầm Đánh
    Thường của người chơi (cog tính, đã loại trường hợp QTT / chạm khoảng cách tối đa). weapon_ok(skill_data)->bool: Skill
    Vũ Khí này với tới người chơi ở khoảng cách hiện tại không. Mặc định (in_reach=True, can_retreat=False, weapon_ok=None)
    chạy như bản cũ cộng thêm Skill Vũ Khí.

    action trả về: down | stunned | frozen | skill | wskill | retreat | approach | attack | block | evade | focus.
    Cog tự xử lý "approach" / "retreat" (di chuyển bằng ngân sách bước của Bóng)."""
    sid = shadow_id(pid)
    out: dict = {"dots": psd.consume_dot_ticks(bot, sid)}
    if economy.get_hardcore_hp(bot, sid) <= 0:
        out["action"] = "down"
        return out
    if psd.consume_stun(bot, sid):
        out["action"] = "stunned"
        return out

    if rng.random() < (SKILL_CHANCE if in_reach else FAR_SKILL_CHANCE):
        if psd.consume_frozen(bot, sid):
            out["action"] = "frozen"
            return out
        order = ("wskill", "skill") if rng.random() < WEAPON_SKILL_SHARE else ("skill", "wskill")
        for kind in order:
            res = (_try_weapon_skill(bot, sid, pid, rng, weapon_ok) if kind == "wskill"
                   else _try_skill(bot, sid, pid, rng))
            if res is not None:
                out.update(res)
                out["action"] = kind      # đặt SAU update: use_weapon_skill trả "action": "kynang"
                return out

    # kite: đang kề sát, lùi được ra ngoài tầm Đánh Thường của bạn, và còn skill dùng được từ xa -> lùi để lượt sau bắn
    if (in_reach and can_retreat and rng.random() < KITE_CHANCE
            and (_has_ranged_weapon_skill(bot, sid) or _has_offensive_skill(bot, sid))):
        out["action"] = "retreat"
        return out

    r = rng.random()
    if r < 0.55:
        if not in_reach:                       # không với tới -> áp sát, không đánh hụt
            out["action"] = "approach"
            return out
        if psd.consume_frozen(bot, sid):
            out["action"] = "frozen"
            return out
        out.update(psd.do_attack(bot, sid, pid, rng))
        out["action"] = "attack"
    elif r < 0.75:
        out.update(psd.do_block(bot, sid))
        out["action"] = "block"
    elif r < 0.90:
        out.update(psd.do_evade(bot, sid))
        out["action"] = "evade"
    else:
        out.update(psd.do_focus(bot, sid))
        out["action"] = "focus"
    return out


def _record_loss_vs_shadow(bot, pid: int, class_key: str) -> dict:
    """Người chơi thua Bóng: chỉ ghi cooldown Tranh Danh cho người chơi (đúng luật record_duel_win),
    KHÔNG gọi record_duel_win với Bóng là người thắng vì nó sẽ chạy record_title_match_win/apply_king_promotion
    trên record sao chép và trả king_promoted=True oan."""
    rec = swp.get_record(bot, pid, create=False)
    cs = rec and swp._cs(rec, class_key)
    if cs and swp.s5.is_title_candidate(cs):
        swp.s5.record_title_match_loss(cs, swp.time.time())
        return {"recorded": True, "title_match_recorded": False, "king_promoted": False}
    return {"recorded": False, "reason": "not_candidate", "king_promoted": False}


def mark_surrender(bot, pid: int) -> None:
    """Cog gọi TRƯỚC khi đưa HP người chơi về 0 trong !bong thua: trận Bóng Thánh sẽ tính là BỎ CUỘC (cooldown nhẹ)."""
    meta = getattr(bot, "_shadow_clones", {}).get(shadow_id(pid))
    if meta is not None:
        meta["surrender"] = True


def _saint_result(bot, pid: int, class_key: str, won: bool, surrender: bool = False) -> dict:
    """Kết quả Thử Thánh với Bóng. Ghi thẳng vào record THẬT (không qua s6.record_saint_trial_win vì Bóng không phải
    'Vương đủ lưu phái / Thánh'). Thắng mà trong lúc đấu đã có người khác lên Thánh cùng lưu phái -> KHÔNG phong."""
    out = {"recorded": False, "practice": False, "king_promoted": False, "saint_promoted": False,
           "saint_trial": True}
    rec = swp.get_record(bot, pid, create=False)
    cs = rec and swp._cs(rec, class_key)
    if not cs:
        return out
    if not won:
        now = time.time()
        if surrender and not s6.is_saint(cs):
            # lùi mốc "thua" để cooldown còn lại đúng SAINT_SURRENDER_COOLDOWN_WORLD_DAYS (core kiểm: now - lost < cd_đầy_đủ)
            full, short = _cooldown_seconds(), _cooldown_seconds(SAINT_SURRENDER_COOLDOWN_WORLD_DAYS)
            cs["saint_trial_lost_at"] = now - max(0.0, full - short)
            out["surrendered"] = True
        else:
            s6.record_saint_trial_loss(cs, now)
        out["recorded"] = True
        return out
    n = _saints_in_school(bot, cs.get("school"))
    if n is None or n > 0:
        out["reason"] = "saint_exists" if n else "cannot_count_saints"
        return out
    if not s6.is_saint_candidate(cs, rec.get("talent")):
        out["reason"] = "not_candidate"
        return out
    wins = cs.setdefault("saint_trial_wins", [])
    sid = shadow_id(pid)
    if sid not in wins:
        wins.append(sid)
    out["recorded"] = True
    if s6.can_saint_promote(cs, rec.get("talent"), n):
        s6.apply_saint_promotion(cs)
        cs["source"] = {"kind": "self"}   # như core: Thánh chỉ tự luyện
        out.update(saint_promoted=True, saint_class_key=class_key)
    return out


def _restore_player(bot, pid: int, meta: dict, restore_hp: bool = True) -> None:
    """Trả HP + Mana + Thể Lực THẬT của người chơi về mức trước trận (dùng cho cả finish_shadow_duel lẫn purge sau khi sập).
    restore_hp=False khi trận kéo qua tuần ISO mới (HP tuần đã reset -> không kéo về mức tuần cũ); Mana không theo
    tuần nên luôn được hoàn. Mana rồi Thể Lực được hoàn TRƯỚC, nên nếu bước HP lỗi thì chúng vẫn đã về đúng."""
    m = meta["player_mana_start"] - user_level.get_mana(bot, pid)[0]
    if m > 0:
        user_level.admin_add_mana(bot, pid, m)
    elif m < 0:
        user_level.spend_mana(bot, pid, -m)
    s0 = meta.get("player_stamina_start")   # .get: meta cũ (trước bản vá) không có khoá này
    if s0 is not None:
        try:
            lack = s0 - stamina.get_stamina(bot, pid)[0]
            if lack > 0:
                stamina.admin_add_stamina(bot, pid, lack)   # chỉ hoàn phần Skill Vũ Khí đã tiêu, không trừ bớt
        except Exception:
            pass   # Thể Lực hồi rất nhanh; lỗi ở đây không được chặn bước hoàn HP
    if not restore_hp:
        return
    d = meta["player_hp_start"] - economy.get_hardcore_hp(bot, pid)
    if d > 0:
        economy.admin_add_hardcore_hp(bot, pid, d)
    elif d < 0:
        economy.admin_remove_hardcore_hp(bot, pid, -d)
    if meta["player_hp_start"] > 0 and economy.is_hardcore_hp_locked(bot, pid):
        # thua Bóng về 0 HP -> mở khoá, đưa về đúng mức trước trận
        economy.admin_revive_hardcore_hp(bot, pid)
        over = economy.hardcore_hp_cap(bot, pid) - meta["player_hp_start"]
        if over > 0:
            economy.admin_remove_hardcore_hp(bot, pid, over)


def finish_shadow_duel(bot, pid: int, restore: bool = True) -> dict:
    """Gọi khi 1 bên KO. Chế độ "title": ghi kết quả Tranh Danh. Chế độ "practice": KHÔNG ghi gì (res["practice"]=True).
    Cuối cùng dọn Bóng. restore=True: trả HP + Mana + Thể Lực THẬT của người chơi về mức trước trận (đánh Bóng không tốn
    mạng tuần/mana). Caller: save_state(bot); gửi khung phong nếu res["king_promoted"]."""
    sid = shadow_id(pid)
    meta = getattr(bot, "_shadow_clones", {}).get(sid)
    if meta is None:
        return {"recorded": False, "reason": "no_shadow"}
    mode = meta.get("mode")
    practice = mode == "practice"   # .get: meta cũ (trước bản vá) coi như "title"
    try:
        try:
            hp_p, hp_s = economy.get_hardcore_hp(bot, pid), economy.get_hardcore_hp(bot, sid)
            if hp_s <= 0 < hp_p:
                if mode == "saint":
                    res = _saint_result(bot, pid, meta["class_key"], won=True)
                else:
                    res = ({"recorded": False, "practice": True, "king_promoted": False} if practice
                           else psd.record_duel_outcome(bot, pid, sid, ko=True))
                res["player_won"] = True
            elif hp_p <= 0 < hp_s:
                if mode == "saint":
                    res = _saint_result(bot, pid, meta["class_key"], won=False,
                                        surrender=bool(meta.get("surrender")))
                else:
                    res = ({"recorded": False, "practice": True, "king_promoted": False} if practice
                           else _record_loss_vs_shadow(bot, pid, meta["class_key"]))   # KHÔNG để Bóng "thắng" (sẽ bị phong Vương)
                res["player_won"] = False
            else:
                res = {"recorded": False, "reason": "no_ko", "player_won": None, "practice": practice}
        finally:
            # luôn hoàn HP/Mana thật, kể cả khi bước ghi kết quả ở trên ném lỗi (lỗi vẫn được ném tiếp cho cog)
            if restore:
                same_week = meta.get("week") in (None, getattr(economy, "_current_week_key", lambda: None)())
                _restore_player(bot, pid, meta, restore_hp=same_week)
        return res
    finally:
        despawn_shadow(bot, pid)
