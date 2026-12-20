"""cogs/sword_path.py

Trang "🗡️ Kiếm Đạo" (Con Đường Kiếm Sĩ) TRONG HỒN THƯ — mở từ dropdown `/hon_thu` (xem
cogs/soul_book.py::SoulBookView, giống hệt cách trang 🎒 Trang Bị được gắn vào).

⚠️ KHÔNG CÓ LỆNH MỚI NÀO (không prefix, không slash, không hybrid) — file này CHỈ chứa
Embed + View, và KHÔNG có Cog/setup() nên KHÔNG nạp qua load_extension (không thêm vào
danh sách setup_hook của main.py). soul_book.py import TRỄ trong on_select(). Hot-reload
qua `!reloadcore` (đã khai báo trong main.py::CORE_MODULES).

Logic thật nằm ở core/sword_path.py (pure), file này chỉ là Discord I/O:
    - Chọn trường phái kiếm (dropdown) — xem tiến độ, Thiên Phú, Kiểu Học, lối luyện.
    - ⚔️ Luyện Tập: có thầy/người đi trước -> luyện luôn theo giáo án; tự luyện -> chọn 1 trụ cột.
    - 🧑‍🏫 Đổi Nguồn Học: tự luyện hoặc theo 1 trong các thầy NPC.
    - 📜 Đúc Kết Giáo Án: chốt lịch sử luyện thật của mình thành giáo án để truyền lại.
    - 🤝 Học Từ Người Đi Trước: xin học giáo án của người chơi khác (CẦN họ bấm Đồng ý).
"""
import asyncio

import discord

from config import COLOR_EQUIP
from core import equipment as eq
from core import goll
from core import hunger
from core import sword_path as swp
from core import sword_plan
from core import sword_tracker as tracker
from cogs import sword_path_god as god_ui
from core.storage import save_state
from data import sword_path as sp
from data import sword_path_stage2 as s2
from data import sword_path_stage3 as s3
from data import sword_path_stage4 as s4
from data import sword_path_stage5 as s5
from data import sword_path_stage6 as s6
from data import sword_path_stage7 as s7
from data import sword_train_story as story
from data import weapon_skills as wsk
from data.weapons import WEAPON_CLASSES

_CLASS_ORDER: list[str] = [c for c in WEAPON_CLASSES if c in sp.SWORD_PATH_CLASSES]

# Cooldown luyện tập nằm ở core/sword_path.py (try_train) — dùng CHUNG với `/lenh` để không lách được.

_REASON_TEXT = {
    "not_sword_class": "Trường phái này không thuộc Con Đường Kiếm Sĩ.",
    "stage_not_open": "Cấp học này chưa mở.",
    "wrong_stage": "Cấp học hiện tại của bạn ở trường phái này chưa mở tiếp.",
    "stage_too_low": "Kỹ năng này cần cấp Kiếm Thuật cao hơn ở trường phái này (ví dụ Trung Cấp).",
    "need_focus": "Tự luyện thì phải chọn 1 trụ cột để dồn công sức.",
    "bad_teacher": "Thầy này không tồn tại.",
    "teacher_too_low": "Thầy này không dạy được Cấp bạn đang học.",
    "self": "Bạn không thể học giáo án của chính mình.",
    "cooldown": "Nghỉ tay một chút rồi luyện tiếp.",
    "author_has_no_plan": "Người này chưa đúc kết giáo án cho trường phái này.",
    "same_source": "Bạn đang theo nguồn học này rồi.",
    "mentor_too_green": "Giáo án của người này còn quá non (chưa đủ độ chín) để dạy người khác.",
    "mentor_cycle": "Người này đang học theo chính bạn — không thể học vòng tròn.",
    "teacher_too_high": "Thầy này dạy cấp cao hơn cấp bạn đang học.",
    "invalid_school": "Lưu phái này không tồn tại.",
    "school_locked": "Bạn đã luyện Thượng Cấp, không thể đổi lưu phái theo cách này.",
    "already_known": "Bạn đã học lưu phái này rồi.",
    "all_schools_known": "Bạn đã học đủ cả ba lưu phái.",
    "current_not_mastered": "Hãy luyện chín lưu phái hiện tại (đủ điểm Thượng Cấp) trước khi học lưu phái mới.",
    "stage3_requirements": "Chưa đủ điều kiện thăng Thượng Cấp: cần đủ điểm Trung Cấp, thức tỉnh MPKK và dùng MPKK trong thực chiến.",
    "no_progress": "Bạn chưa có tiến trình ở trường phái này.",
    "no_teachers_at_stage": "Từ Vương Cấp trở lên không còn thầy hay giáo trình nào dạy được bạn — chỉ có tự luyện.",
    "not_saint": "Chỉ Kiếm Thánh mới có thể từ chối hay nhận lại danh hiệu.",
    "stage_too_low_title": "Cần đạt Vương Cấp trở lên mới đặt được danh hiệu riêng.",
    "keyword_locked": "Từ khoá này bạn chưa mở khoá.",
    # Kết quả dùng Item Timeskip (core/guild_supplies.py::use_supply_item) — cog tavern/guild_hall dùng lại chuỗi này.
    "choose_school_first": ("Bạn đã đủ điều kiện thăng Thượng Cấp — hãy vào 📖 Hồn Thư → 🗡️ Kiếm Đạo, "
                            "bấm **Thăng Thượng Cấp** để chọn lưu phái rồi mới dùng Item Timeskip. "
                            "(Chưa có Item nào bị trừ.)"),
}


IMAGINATION_LINE = ("🌫️ **Luyện tưởng tượng** — tay không cầm kiếm đúng lớp nên bạn chỉ vung kiếm vô hình: "
                    "tiến bộ chậm hẳn và không cộng Thông Thạo vũ khí. Cầm kiếm lên để luyện thật.")


def mastery_gained(before: dict | None, after: dict | None) -> int | None:
    """EXP Thông Thạo THẬT vừa cộng (đã nhân thiên phú/giáo án bên trong equipment.py).
    eq.gain_weapon_mastery_exp() không trả lượng này nên phải lấy chênh lệch trước/sau."""
    if not before or not after:
        return None
    total = after["exp"] - before["exp"]
    for lv in range(before["level"], after["level"]):
        total += eq._mastery_xp_to_next(lv)
    return total if total > 0 else None


def snapshot_mastery(bot, user_id: int, class_key: str) -> dict | None:
    """Chụp Thông Thạo TRƯỚC khi luyện (gọi ngay trước swp.try_train)."""
    try:
        return eq.get_weapon_mastery(bot, user_id, class_key)
    except Exception:
        return None


def settle_training(bot, user_id: int, class_key: str, res: dict, mastery_before: dict | None) -> dict:
    """Việc PHẢI làm ngay sau khi try_train thành công và TRƯỚC save_state(): trừ Đói/Khát,
    tính EXP Thông Thạo thật, chọn ảnh minh hoạ. Trả dict đưa cho story_frames(settle=...)."""
    kind = _source_kind(bot, user_id, class_key)
    mode = (res.get("analysis") or {}).get("mode")
    key = "self" if kind in (None, "self") else mode
    if key not in hunger.TRAIN_HUNGER_DRAIN:
        key = "self"

    costs, costs_line = None, None
    try:
        h_now, t_now = hunger.apply_training_drain(bot, user_id, key)
        # build_train_story nhận {"Tên chỉ số": số ÂM đã bị trừ}.
        costs = {"Đói": -hunger.TRAIN_HUNGER_DRAIN[key], "Khát": -hunger.TRAIN_THIRST_DRAIN[key]}
        costs_line = (f"🍗 Đói **−{hunger.TRAIN_HUNGER_DRAIN[key]:g}** (còn {h_now}%) · "
                      f"💧 Khát **−{hunger.TRAIN_THIRST_DRAIN[key]:g}** (còn {t_now}%)")
    except Exception:
        pass

    if res.get("stamina_cost"):
        sta = f"💪 Thể Lực **−{res['stamina_cost']}** (còn {res.get('stamina_left', '?')})"
        costs_line = f"{costs_line} · {sta}" if costs_line else sta
        costs = {**(costs or {}), "Thể Lực": -res["stamina_cost"]}

    gained = mastery_gained(mastery_before, snapshot_mastery(bot, user_id, class_key))

    image = None
    try:
        url = sp.pick_train_image(kind, mode)
        if url:
            image = discord.Embed(color=COLOR_EQUIP)
            image.set_image(url=url)
    except Exception:
        image = None
    return {"mastery_gained": gained, "costs": costs, "costs_line": costs_line, "image": image}


def _story_kwargs(res: dict, cs: dict, stage: int) -> dict:
    """Tham số riêng Cấp 2 cho build_train_story. Ưu tiên res["story_kwargs"] (core dựng sẵn:
    signs / awakened_now / block_revealed_now / stuck_at_peak); thiếu thì tự suy từ hồ sơ."""
    kw = dict(res.get("story_kwargs") or {})
    for key in ("signs", "awakened_now", "block_revealed_now", "stuck_at_peak", "qtt_awakened_now", "qtt_stuck",
                "promoted_now", "luu_phan_don_signs", "title_match_ready", "stuck_at_peak_s4"):
        if key not in kw and res.get(key):
            kw[key] = res[key]
    if "promotion_path" not in kw and res.get("promoted_now"):
        kw["promotion_path"] = res.get("promotion_path")
    extra = swp.extra_signs(res)          # Phá Khuôn / Hợp Lưu / Dã Tính suy giảm / Bí Kỹ Tối Thượng (chỉ chữ)
    if extra and "extra_signs" not in kw:
        kw["extra_signs"] = extra
    kw["stage"] = stage
    if stage == 2:
        kw.setdefault("stuck_at_peak", s2.is_stuck_at_peak(cs))
    return kw


def story_frames(bot, user_id: int, class_key: str, res: dict, log_before: dict,
                 *, scene: str | None = None, settle: dict | None = None,
                 stage: int | None = None) -> list[dict]:
    """Dựng các khung diễn biến từ kết quả swp.try_train(). DÙNG CHUNG cho nút Kiếm Đạo và /lenh.
    stage = cấp của buổi vừa luyện (chụp TRƯỚC try_train; None = đọc cấp hiện tại — /lenh cũ vẫn chạy).
    log_before = dict(cs["log"] hoặc cs["log2"] ở Cấp 2) chụp TRƯỚC khi luyện (công sức vừa cộng = log sau - log trước).
    scene = đoạn tường thuật do AI viết (/lenh) — nếu có thì thay lời dẫn mở đầu có sẵn."""
    rec = swp.get_record(bot, user_id, create=False) or {}
    cs = (rec.get("classes") or {}).get(class_key) or {}
    src = cs.get("source") or {}
    stage = stage or cs.get("stage", 1)
    log_after = cs.get(_log_key(stage)) or {}
    effort = {k: log_after.get(k, 0.0) - log_before.get(k, 0.0) for k in _pillars_for_stage(stage, cs.get("school"))}

    teacher_name = None
    if src.get("kind") == "npc" and src.get("teacher") in _all_teachers():
        teacher_name = _all_teachers()[src["teacher"]]["name"]

    an = res.get("analysis") or {}          # try_train trả sẵn (tính TRƯỚC khi buổi này ghi log)
    fit = an.get("fit")
    band = "vua" if fit is None else "tot" if fit >= sp.FIT_GOOD else "kem" if fit < sp.FIT_BAD else "vua"
    m = res.get("mastery") or {}
    settle = settle or {}

    story_kw = _story_kwargs(res, cs, stage)
    if stage >= 3:
        # Thượng/Siêu Cấp: lời dẫn theo lưu phái đang luyện; khung "Lưu Phái Viên Mãn" khi buổi này vừa đủ XP.
        # (Quang Tốc Trảm: core đưa signs / qtt_awakened_now / qtt_stuck / promoted_now / promotion_path /
        #  luu_phan_don_signs qua res["story_kwargs"] — data/sword_path_stage4.py.)
        progress, required = res.get("progress", 0.0), res.get("required")
        mastered_now = bool(required) and progress >= required > progress - res.get("gained", 0.0)
        second = swp.second_school_status(bot, user_id, class_key)
        story_kw.update(
            school_key=cs.get("school", sp.DEFAULT_SWORD_SCHOOL),
            school_mastered_now=mastered_now,
            can_learn_next_school=bool(second.get("eligible")),
        )

    frames = story.build_train_story(
        class_name=_short_name(class_key), kind=src.get("kind"), mode=an.get("mode"),
        effort=effort, xp_gain=res["gained"], fit_band=band, talent_key=rec.get("talent"),
        mastery_exp=settle.get("mastery_gained"),   # chênh lệch trước/sau (settle_training); None = ẩn dòng
        costs=settle.get("costs"),                  # {"Đói": -x, "Khát": -y} -> dòng ▼ ở khung kết quả
        verdict=an.get("verdict"), hint=an.get("hint"), teacher_name=teacher_name,
        **story_kw,
    )
    if scene:
        head = frames[0]["description"].split("\n\n", 1)
        frames[0]["description"] = f"*{scene}*" + (f"\n\n{head[1]}" if len(head) > 1 else "")

    extra = []
    if res.get("imagination"):    # core/sword_path.py: không cầm kiếm đúng lớp -> luyện tưởng tượng
        extra.append(IMAGINATION_LINE)
    if not res.get("graduated") and "progress" in res and res.get("required") is not None:
        extra.append(f"📈 Tiến độ {'thánh cấp' if stage >= 6 else 'vương cấp' if stage == 5 else 'siêu cấp' if stage == 4 else 'thượng cấp' if stage == 3 else 'thành thục' if stage == 2 else 'nhập môn'}: **{res['progress']:.0f}/{res['required']:.0f}**")
    for name in res.get("arts_mastered_now") or ():       # Cấp 5/6: Bí Kỹ Tối Thượng vừa làm chủ (chỉ tên, không số)
        extra.append(f"🌟 Bạn đã làm chủ bí kỹ **{name}**.")
    if m.get("leveled_up"):
        extra.append(f"🎉 Thông Thạo {_short_name(class_key)} lên **Lv.{m['level']}**!")
    if res.get("graduated") and stage < 3:   # Cấp 3+ đã có khung "Lưu Phái Viên Mãn"/"Bước Vào Siêu Cấp" riêng
        extra.append(f"🎓 Bạn đã tốt nghiệp **{sp.get_stage(stage)['name']}**!")
        mb = res.get("mentor_bonus")
        if mb:
            extra.append(f"🎁 Thầy <@{mb['author']}> nhận thưởng **{goll.format_goll(mb['amount'])}** vì học trò tốt nghiệp.")
    if extra:
        frames[-1]["description"] += "\n\n" + "\n".join(extra)
    return frames


def _plain_goll(amount: int) -> str:
    """Số Đồng -> chữ KHÔNG emoji (dùng cho description dropdown, né lỗi Discord 500 với emoji lạ)."""
    remaining, parts = max(0, int(amount)), []
    for name, value, _emoji in goll.DENOMINATIONS:
        count, remaining = divmod(remaining, value)
        if count:
            parts.append(f"{count} {name}")
    return ", ".join(parts) if parts else "0 Đồng"


def _fmt_wait(sec: float) -> str:
    sec = int(sec)
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h} giờ {m} phút" if h else f"{max(m, 1)} phút"


def stamina_fail_text(res: dict) -> str:
    """Báo khi try_train trả reason="not_enough_stamina" (kèm cost / stamina_now). Dùng chung cho /lenh, timeskip."""
    return (f"💪 Không đủ Thể Lực để luyện — mỗi buổi tốn **{res.get('cost', '?')}**, "
            f"bạn còn **{res.get('stamina_now', '?')}**. Nghỉ ngơi chờ hồi rồi luyện tiếp.")


def fail_text(res: dict) -> str:
    """Chuỗi báo lỗi cho mọi kết quả {"ok": False, ...} của choose_teacher / go_self_study /
    learn_from_player / check_learn (gồm các ràng buộc nguồn học mới)."""
    r = res["reason"]
    if r == "not_enough_stamina":
        return stamina_fail_text(res)
    if r == "switch_cooldown":
        return f"⏳ Bạn vừa đổi nguồn học — còn **{_fmt_wait(res['wait'])}** nữa mới được đổi tiếp."
    if r == "switch_need_sessions":
        return (f"📚 Hãy theo nguồn học hiện tại thêm — cần ít nhất **{res['need']}** buổi luyện "
                f"trước khi đổi (bạn có **{res['have']}**).")
    if r == "teacher_locked_level":
        return f"🔒 Thầy này chỉ nhận học trò từ **Level {res['need']}** (bạn Lv.{res['have']})."
    if r == "teacher_locked_affinity":
        return f"🔒 Bạn chưa đủ thân thiết với thầy này (thiện cảm {res['have']}/{res['need']})."
    if r == "cannot_afford":
        return (f"💰 Không đủ học phí — cần **{goll.format_goll(res['need'])}**, "
                f"hiện chỉ có **{goll.format_goll(res['have'])}**.")
    if r == "mentor_full":
        return f"🧑‍🎓 Người này đã nhận đủ **{res['cap']}** học trò, không nhận thêm được."
    return f"❌ {_REASON_TEXT.get(r, r)}"


# ---------------------------------------------------------------- tiện ích
def _plain_name(class_key: str) -> str:
    """'🗡️ Trường Kiếm (Longsword)' -> 'Trường Kiếm (Longsword)' (bỏ emoji đầu — nhãn dropdown
    không dùng emoji để né lỗi Discord 500 với variation selector)."""
    return WEAPON_CLASSES[class_key]["display_name"].split(" ", 1)[1]


def _short_name(class_key: str) -> str:
    return _plain_name(class_key).split(" (")[0]


# ---------------------------------------------------------------- Duyệt Đặc Cách Siêu Cấp
_APPROVE_TEXT = {
    "self": "Bạn không thể tự duyệt đặc cách cho chính mình.",
    "approver_not_top": "Chỉ người đã đạt cấp kiếm thuật cao nhất hiện có (ở ít nhất một trường phái kiếm) mới được duyệt.",
    "no_pending": "Người này không còn ở trạng thái chờ duyệt (có thể đã được xử lý rồi).",
}


def _pending_entries(bot) -> list[tuple[int, str | None]]:
    """Chuẩn hoá swp.pending_special_promotions(bot) -> [(user_id, class_key | None)].
    Chấp nhận list[int] / list[tuple] / list[dict] / dict{uid: info} (chưa biết core trả dạng nào)."""
    try:
        raw = swp.pending_special_promotions(bot)
    except Exception:
        return []
    out: list[tuple[int, str | None]] = []
    for it in (raw.items() if isinstance(raw, dict) else raw) or []:
        uid = ck = None
        if isinstance(it, dict):
            uid = it.get("user_id") or it.get("uid") or it.get("candidate_id") or it.get("id")
            ck = it.get("class_key") or it.get("class")
        elif isinstance(it, (tuple, list)) and it:
            uid = it[0]
            if len(it) > 1 and isinstance(it[1], str):
                ck = it[1]
            elif len(it) > 1 and isinstance(it[1], dict):
                ck = it[1].get("class_key") or it[1].get("class")
        else:
            uid = it
        try:
            out.append((int(uid), ck if ck in WEAPON_CLASSES else None))
        except (TypeError, ValueError):
            continue
    return out


def _user_label(bot, guild: discord.Guild | None, uid: int) -> str:
    u = (guild.get_member(uid) if guild else None) or bot.get_user(uid)
    return u.display_name if u else f"Người chơi {uid}"


def _promotion_frames(bot, user_id: int, class_key: str | None) -> list[dict]:
    """Khung phong story.PROMOTION_FRAMES["duel_champion"], điền {title} bằng danh hiệu Siêu Cấp
    của lưu phái người được phong (giống build_train_story)."""
    raw = (getattr(story, "PROMOTION_FRAMES", None) or {}).get("duel_champion")
    if not raw:
        return []
    rec = swp.get_record(bot, user_id, create=False)
    cs = ((rec or {}).get("classes") or {}).get(class_key) or {}
    frame = dict(raw)
    try:
        frame["description"] = frame["description"].format(title=s4.school_title(cs.get("school")))
    except (KeyError, IndexError):
        pass
    return [frame]


def saint_promotion_frames(bot, user_id: int, class_key: str | None) -> list[dict]:
    """Khung phong Kiếm Thánh cho cog đấu gọi khi swp.record_duel_win() trả saint_promoted=True (giống king_promoted)."""
    rec = swp.get_record(bot, user_id, create=False)
    cs = ((rec or {}).get("classes") or {}).get(class_key) or {}
    builder = getattr(story, "build_saint_promotion_story", None)
    return builder(school_key=cs.get("school"), class_name=_short_name(class_key) if class_key else None) if builder else []


async def _announce_promotion(interaction: discord.Interaction, content: str, frames: list[dict],
                              candidate_id: int) -> None:
    """Gửi CÔNG KHAI vào kênh: lời báo + phát lần lượt các khung phong (không ephemeral)."""
    mentions = discord.AllowedMentions(users=[discord.Object(id=candidate_id)])
    msg = None
    try:
        if not frames:
            await interaction.followup.send(content=content, allowed_mentions=mentions)
            return
        for i, f in enumerate(frames):
            embed = discord.Embed(title=f.get("title"), description=f.get("description"), color=COLOR_EQUIP)
            if msg is None:
                msg = await interaction.followup.send(content=content, embed=embed, wait=True,
                                                      allowed_mentions=mentions)
            else:
                await asyncio.sleep(story.FRAME_DELAY_SECONDS)
                await msg.edit(embed=embed)
    except discord.HTTPException:
        pass


def _bar(value: float, total: float, n: int = 10) -> str:
    filled = 0 if total <= 0 else max(0, min(n, round(n * value / total)))
    return "▰" * filled + "▱" * (n - filled)


def _default_class(bot, user_id: int) -> str:
    """Trường phái mặc định = lớp vũ khí ĐANG cầm (nếu thuộc kiếm phái), rồi tới lớp đã
    từng luyện, cuối cùng là lớp đầu danh sách."""
    try:
        key = eq.get_equipped(bot, user_id).get("weapon")
        if key:
            _, item = eq._lookup_any(key)  # noqa: SLF001 — cùng package, tra generic đọc-only.
            ck = item.get("class_key") if item else None
            if ck in sp.SWORD_PATH_CLASSES:
                return ck
    except Exception:
        pass
    rec = swp.get_record(bot, user_id, create=False)
    if rec:
        for ck in rec["classes"]:
            if ck in sp.SWORD_PATH_CLASSES:
                return ck
    return _CLASS_ORDER[0]


def _mastery_level(bot, user_id: int, class_key: str) -> int:
    try:
        return eq.get_weapon_mastery(bot, user_id, class_key)["level"]
    except Exception:
        return 1


def _source_kind(bot, user_id: int, class_key: str) -> str | None:
    rec = swp.get_record(bot, user_id, create=False)
    cs = rec and rec["classes"].get(class_key)
    if not cs:
        return None
    return (cs["source"] or {}).get("kind")


def _specialty_text(teacher: dict) -> str:
    names = [_short_name(c) for c in _CLASS_ORDER if c in teacher["classes"]]
    return ", ".join(names) if names else "—"


def _school_names_text(teacher: dict) -> str:
    """Tên lưu phái thầy Cấp 3 dạy ('' nếu thầy không có trường schools = thầy cấp thấp)."""
    schools = teacher.get("schools")
    if not schools:
        return ""
    return ", ".join(sp.SWORD_SCHOOLS[k]["name"] for k in sp.SWORD_SCHOOLS if k in schools)


def _teachers_for_stage(stage: int) -> dict:
    """Thầy dạy ĐÚNG `stage` (khớp core: thầy cấp khác bị choose_teacher từ chối teacher_too_low/high)."""
    return {k: t for k, t in _all_teachers().items() if swp._teacher(k)[1] == stage}


def _all_teachers() -> dict:
    return {**sp.TEACHERS, **s2.STAGE2_TEACHERS, **s3.STAGE3_TEACHERS, **s4.STAGE4_TEACHERS}


def _pillars_for_stage(stage: int, school_key: str | None = None) -> dict:
    if stage >= 6:
        return s6.pillars_for(school_key)       # Thánh Cấp: mỗi lưu phái một bộ trụ cột riêng
    if stage == 5:
        return s5.PILLARS_S5
    if stage >= 4:
        return s4.PILLARS_S4
    if stage == 3:
        return s3.PILLARS_S3
    return s2.PILLARS_S2 if stage == 2 else sp.PILLARS


def _log_key(stage: int) -> str:
    return {2: "log2", 3: "log3", 4: "log4", 5: "log5", 6: "log6", 7: "log6"}.get(stage, "log")


# 🛠️ Bộ đếm tiến độ Siêu Cấp (core/sword_tracker.py). Thanh Lĩnh Ngộ QTT / Lưu / Phản Đòn vốn ẨN
# với người chơi -> mặc định CHỈ Admin thấy. Đổi True nếu muốn mọi người xem được số liệu thật.
SHOW_SIEU_TRACKER_TO_ALL = False


def _stage_info(stage_no: int) -> dict | None:
    """sp.get_stage(), nhưng Cấp 6 (Thánh Cấp) dự phòng bằng dữ liệu s6 nếu data/sword_path.py chưa có mục này."""
    info = sp.get_stage(stage_no)
    if stage_no >= s7.STAGE and (not info or not info.get("implemented")):
        return {"name": "Kiếm Thuật Thần Cấp", "form_name": "Hình Thái Thứ Bảy",
                "description": ("Đỉnh cao tối thượng: danh hiệu thần gắn liền với lưu phái và một chiếc ngai. "
                                "Không còn thanh kinh nghiệm — chỉ có ngai vàng và kẻ dám tranh nó."),
                "xp_required": None, "implemented": True}
    if stage_no >= s6.STAGE and (not info or not info.get("implemented")):
        return {"name": "Kiếm Thuật Thánh Cấp", "form_name": "Hình Thái Thứ Sáu",
                "description": ("Hàng quái vật chạm ngưỡng thần: thể chất lẫn kỹ thuật đã hoàn hảo, phát huy toàn bộ tinh hoa "
                                "lưu phái. Không còn giáo trình nào dạy được bạn — chỉ có tự luyện."),
                "xp_required": s6.STAGE6_XP_REQUIRED, "implemented": True}
    return info


def _saint_text(bot, owner, class_key: str, cs: dict | None, summary: dict | None) -> tuple[str, str] | None:
    """(tên field, nội dung) cho Cấp 5 (Thử Thánh) / Cấp 6 (Bí Kỹ Tối Thượng). KHÔNG hiện số của thanh ẩn."""
    if not cs or not summary:
        return None
    stage = cs.get("stage", 1)
    if stage == 5:
        st = swp.saint_trial_status(bot, owner.id, class_key)
        hints = {"xp": "Luyện chín Vương Cấp", "da_tinh": "Giữ vững nanh vuốt (Dã Tính)", "hop_luu": "Hợp nhất các lưu phái",
                 "talent": "Thiên phú đủ tầm", "arts": "Làm chủ đủ bí kỹ tối thượng của lưu phái", "seat": "Ghế Thánh của lưu phái còn trống"}
        mark = lambda k: "⏳" if k in st["blockers"] else "✅"   # noqa: E731
        lines = [f"{mark(k)} {v}" for k, v in hints.items()]
        if st["cooldown"] > 0:
            lines.append(f"🌑 Vừa thua Thử Thánh — chờ **{_fmt_wait(st['cooldown'])}** nữa mới thách đấu lại.")
        if st["candidate"]:
            lines.append("⚔️ Bạn đã đủ tư cách. Hãy đấu tay đôi PvP thật và **hạ KO** một Kiếm Thánh, hoặc một Kiếm Vương đã học đủ ba lưu phái.")
        else:
            lines.append("*Không hiện số — bí kỹ chỉ tích bằng tự luyện, dấu hiệu hiện qua cảm giác khi luyện.*")
        return "👑 Điều Kiện Thử Thánh", "\n".join(lines)
    if stage >= 6:
        done = summary.get("arts_mastered") or []
        lines = ["🌟 Bí kỹ đã làm chủ: " + (", ".join(f"**{n}**" for n in done) if done else "*chưa có*")]
        if stage >= s7.STAGE:     # Thần: đã ngồi ghế, không còn "cánh cửa phía trên" hay "kẹt đỉnh Thánh"
            lines.append("👑 Bạn đang giữ ngai — vẫn tự luyện để mài sắc bí kỹ và Thông Thạo.")
        elif summary.get("peak_ready"):
            lines.append("🏔️ Bạn đã chạm **đỉnh Thánh Cấp** — cánh cửa phía trên chưa mở.")
        elif summary.get("stuck_at_peak_s6"):
            lines.append("*Thánh Đạo đã đầy nhưng bí kỹ còn thiếu — cứ tiếp tục tự luyện.*")
        if summary.get("title_declined"):
            lines.append("🙈 Bạn đang **từ chối danh hiệu** — sức mạnh vẫn là Thánh, Hồn Thư hiện như Vương.")
        return ("🌟 Thánh Đạo" if stage >= s7.STAGE else "🌟 Thánh Cấp"), "\n".join(lines)
    return None


def _tracker_text(bot, owner, class_key, rec, cs) -> str | None:
    is_admin = bool(getattr(getattr(owner, "guild_permissions", None), "administrator", False))
    if not (SHOW_SIEU_TRACKER_TO_ALL or is_admin) or not rec or not cs:
        return None
    try:
        src = cs.get("source") or {}
        teacher, mode, self_train = None, "self", True
        if src.get("kind") == "npc" and src.get("teacher") in _all_teachers():
            teacher = {**_all_teachers()[src["teacher"]], "key": src["teacher"]}
            mode, self_train = teacher.get("mode", "self"), False
        log = cs.get("log3") or {}
        if src.get("kind") == "player":   # core: thầy người chơi -> cờ awakened/qtt lấy từ giáo án
            plan = src.get("plan") or {}
            teacher = {"awakened": bool(plan.get("awakened")), "qtt": bool(plan.get("qtt"))}
            mode, self_train = plan.get("mode", "self"), False
        xp_rate = sp.STAGE3_BASE_XP_PER_SESSION * swp.training_multiplier(bot, owner.id, class_key)
        prog = tracker.progress(cs, talent_key=rec.get("talent"), mode=mode, self_train=self_train, xp_rate=xp_rate,
                                effort_shares=log if sum(log.values()) > 0 else None, teacher=teacher)
        return "```\n" + tracker.format_lines(prog) + "\n```"
    except Exception:
        return None   # tracker lỗi không được làm sập trang Kiếm Đạo


# 🧭 Giáo án gợi ý tự luyện Cấp 3 (core/sword_plan.py). Giáo án này cho thấy trụ cột nào tích Lưu/Phản Đòn/QTT
# nhanh -> hơi lộ thiết kế ẩn, nên mặc định CHỈ Admin thấy. Đổi True nếu muốn mọi người xem được.
SHOW_PLAN_HINT_TO_ALL = False


def _plan_visible(owner) -> bool:
    is_admin = bool(getattr(getattr(owner, "guild_permissions", None), "administrator", False))
    return SHOW_PLAN_HINT_TO_ALL or is_admin


def _plan_gate(owner, rec, cs) -> bool:
    """Được hiện gợi ý giáo án không: Admin (hoặc SHOW_PLAN_HINT_TO_ALL) + đang TỰ LUYỆN (có thầy/người đi trước thì
    giáo án do nguồn đó quyết). Cấp 5 luôn tự luyện (không có thầy) nên luôn qua cổng nguồn."""
    if not _plan_visible(owner) or not rec or not cs:
        return False
    return int(cs.get("stage") or 1) >= 5 or (cs.get("source") or {}).get("kind") in (None, "self")


def _plan_text(owner, rec, cs) -> str | None:
    """Giáo án gợi ý cho người đang TỰ LUYỆN ở Cấp 3 (có thầy/người đi trước thì giáo án do nguồn đó quyết)."""
    if not _plan_gate(owner, rec, cs):
        return None
    try:
        return sword_plan.format_plan(cs.get("school") or sp.DEFAULT_SWORD_SCHOOL, rec.get("talent") or sp.DEFAULT_TALENT)
    except Exception:
        return None   # lỗi giáo án không được làm sập trang Kiếm Đạo


async def _warm_plan(owner, rec) -> None:
    """Tính sẵn (cache) giáo án gợi ý trong LUỒNG RIÊNG để lần đầu không chặn event loop / làm trễ interaction.
    recommend() là hàm thuần có lru_cache nên gọi từ thread an toàn."""
    if not _plan_visible(owner) or not rec:
        return
    try:
        talent = rec.get("talent") or sp.DEFAULT_TALENT
        schools = {c.get("school") for c in (rec.get("classes") or {}).values()
                   if c.get("stage") == 3 and c.get("school")}
        for sc in schools:
            await asyncio.to_thread(sword_plan.recommend, sc, talent)
    except Exception:
        pass


def _plan_next_focus(owner, rec, cs, class_key: str | None = None) -> str | None:
    """Trụ cột nên dồn cho buổi kế tiếp, MỌI Cấp 1~5 (khi _plan_gate cho phép). None -> không gợi ý.
    class_key cần cho Cấp 1~2 (hướng chuẩn theo loại kiếm). Chỉ trả TÊN trụ cột, không lộ số của thanh ẩn."""
    if not _plan_gate(owner, rec, cs):
        return None
    try:
        return sword_plan.next_focus(cs, rec.get("talent") or sp.DEFAULT_TALENT, class_key)
    except Exception:
        return None


def _auto_text(cs: dict | None) -> str:
    """Trạng thái 🤖 Tự Luyện (core lưu ở cs["autotrain"], cogs/sword_autotrain.py quản lý)."""
    auto = (cs or {}).get("autotrain")
    if not auto:
        off = "⚪ **Tắt.** Bấm **Bật Tự Luyện** để bot tự luyện mỗi khi hết cooldown."
        st_ = int((cs or {}).get("stage") or 1)
        if st_ == 5:
            off += ("\n🎯 Ở Vương Cấp, bot sẽ **bù thanh Thử Thánh**: bù Dã Tính / Hợp Lưu còn thiếu trước, "
                    "rồi nghiêng về các bí kỹ còn thiếu. Thấy đủ hết thì quay về hướng chuẩn.")
        elif st_ == 6:
            off += ("\n🎯 Ở Thánh Cấp, bot sẽ **bù bí kỹ đỉnh Thánh**: nghiêng công sức về các bí kỹ còn thiếu "
                    "(lệch vừa phải để XP không tụt nhiều). Đủ bí kỹ thì quay về hướng chuẩn.")
        return off
    how = {"chuan": "giáo án chuẩn", "phakhuon": "công thức lệch chuẩn nhẹ",
           "bu_thanh": "bù bí kỹ đỉnh Thánh" if int((cs or {}).get("stage") or 1) == 6 else "bù thanh Thử Thánh"}.get(auto.get("style"), "lặp công thức lần trước")
    lines = [f"🟢 **Đang bật** — {how}" + (f" · kênh <#{int(auto['channel'])}>" if auto.get("channel") else "")]
    if auto.get("style") == "bu_thanh":
        if int((cs or {}).get("stage") or 1) == 6:
            lines.append("Ưu tiên: bí kỹ còn thiếu cho đỉnh Thánh → hướng chuẩn. Đủ Thánh Đạo lẫn bí kỹ sẽ tự dừng.")
        else:
            lines.append("Ưu tiên: Dã Tính / Hợp Lưu còn thiếu → bí kỹ còn thiếu → hướng chuẩn. Lên Cấp 6 sẽ tự dừng, bật lại để tiếp tục.")
    runs = int(auto.get("runs") or 0)
    if runs:
        lines.append(f"Đã tự luyện **{runs}** buổi (+{float(auto.get('gained') or 0.0):.0f} điểm).")
    if auto.get("resting"):
        lines.append("⏸️ Đang nghỉ vì Đói/Khát — ăn uống xong sẽ tự luyện tiếp.")
    lines.append("Tự dừng và báo khi cần bạn quyết định.")
    return "\n".join(lines)


def _sieu_conditions_text(cs: dict | None) -> str | None:
    """Điều kiện lên Siêu Cấp (Cấp 3 -> 4) cho MỌI người chơi — CHỈ cờ đạt/chưa, KHÔNG số liệu thanh ẩn
    (số thật vẫn chỉ Admin thấy qua _tracker_text). Siêu Cấp tự đến ở buổi luyện đủ điều kiện, không có nút bấm."""
    if not cs or cs.get("stage") != 3:
        return None
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    need = s4.SCHOOL_REQUIREMENTS.get(school, {"qtt": True})
    mark = lambda ok: "✅" if ok else "⏳"   # noqa: E731
    xp_ok = s4.stage3_xp_full(cs)
    lines = [f"{mark(xp_ok)} Luyện chín lưu phái hiện tại"]
    if need.get("qtt"):
        lines.append(f"{mark(bool(cs.get('qtt_awakened')))} Lĩnh ngộ Quang Tốc Trảm")
    if need.get("luu_phan_don"):
        lines.append(f"{mark(s4.luu_phan_don_perfect(cs))} Lưu & Phản Đòn đạt mức hoàn hảo")
    if s4.can_advance_to_stage4(cs):
        lines.append("🌟 Đã đủ — bạn sẽ lên **Siêu Cấp** ở buổi luyện kế tiếp.")
    elif xp_ok:
        lines.append("*Phần còn lại không hiện số — cứ luyện tiếp (bật 🤖 Tự Luyện cho đỡ mỏi tay), "
                     "dấu hiệu sẽ hiện qua cảm giác khi luyện. Siêu Cấp tự đến, không có nút bấm.*")
    return "\n".join(lines)


# ---------------------------------------------------------------- EMBED
def _source_text(bot, class_key: str, summary: dict | None) -> str:
    src = summary and summary["source"]
    if not src:
        return ("_Chưa bắt đầu._ Bấm **Luyện Tập** để tự luyện, hoặc **Đổi Nguồn Học** để tìm thầy, "
                "hoặc **Học Từ Người Đi Trước**.")
    if src["kind"] == "self":
        return "🧍 **Tự luyện** — giáo án chính là những gì bạn thật sự đã luyện."
    if src["kind"] == "npc" and src.get("teacher") in _all_teachers():
        t = _all_teachers()[src["teacher"]]
        warn = "" if class_key in t["classes"] else "\n⚠️ Thầy này **chưa từng luyện** trường phái này — chỉ dạy được nền tảng chung."
        school_line = ""
        if t.get("schools"):
            school_line = f"\nLưu phái: {_school_names_text(t)}"
            cur_school = summary.get("school") if summary else None
            if cur_school and cur_school not in t["schools"]:
                warn += "\n⚠️ Thầy này **không dạy lưu phái bạn đang theo** — chỉ dạy được nền tảng chung."
        return f"🧑‍🏫 **{t['name']}** — {t['description']}\nChuyên: {_specialty_text(t)}{school_line}{warn}"
    if src["kind"] == "player":
        plan = src.get("plan") or {}
        return (f"🤝 Giáo án của <@{src.get('author')}> (người đi trước) — "
                f"độ chín **{round(plan.get('depth', 0) * 100)}%**, "
                f"{plan.get('sessions', '?')} buổi luyện, Thông Thạo Lv.{plan.get('mastery_level', '?')}.")
    return "—"


_STAGE_NAME = {1: "Sơ Cấp", 2: "Trung Cấp", 3: "Thượng Cấp"}


def _short_skill_name(skill: dict) -> str:
    name = skill["name"]
    if ": " in name:                      # "🎌 Trường phái Katana: Nhất Thiểm" -> "Nhất Thiểm"
        return name.split(": ", 1)[1]
    if " - " in name:                     # "🎌 Song Katana - Nhị Đao Lưu" -> "Nhị Đao Lưu"
        return name.split(" - ", 1)[1]
    return name


def _skill_line(skill: dict, mastery: int, stage: int) -> str:
    why = wsk.skill_lock_reason(skill, mastery, stage)
    short = _short_skill_name(skill)
    if why is None:
        return f"✅ {short}"
    if why == "stage":
        return f"🔒 {short} — cần **{_STAGE_NAME.get(wsk.skill_stage_req(skill), '?')}**"
    return f"🔒 {short} — cần Thông Thạo Lv.{skill['mastery_level_req']}"


def build_skill_overview(class_key: str, mastery: int, stage: int) -> str:
    """Nội dung field '⚔️ Kiếm Kỹ' (<= 1024 ký tự): skill đã mở/khoá kèm lý do."""
    singles = [x for x in wsk.get_class_skills(class_key) if not x.get("school_req")]
    duals = wsk.get_dual_class_skills(class_key)
    ok_s = sum(wsk.skill_lock_reason(x, mastery, stage) is None for x in singles)
    ok_d = sum(wsk.skill_lock_reason(x, mastery, stage) is None for x in duals)
    lines = [f"**Một tay: {ok_s}/{len(singles)}** · **Song kiếm: {ok_d}/{len(duals)}**"]
    lines += [_skill_line(x, mastery, stage) for x in singles]
    locked_d = [x for x in duals if wsk.skill_lock_reason(x, mastery, stage)]
    if locked_d:
        stage_locked = [wsk.skill_stage_req(x) for x in locked_d if wsk.skill_lock_reason(x, mastery, stage) == "stage"]
        tail = f" — cần **{_STAGE_NAME.get(min(stage_locked), '?')}**" if stage_locked else ""
        lines.append(f"🔒 {len(locked_d)} skill song kiếm nữa{tail}")
    text = "\n".join(lines)
    return text if len(text) <= 1024 else text[:1020] + "…"


def build_sword_embed(bot, owner: discord.abc.User, class_key: str, note: str | None = None) -> discord.Embed:
    rec = swp.get_record(bot, owner.id, create=False)
    summary = swp.progress_summary(bot, owner.id, class_key)
    stage_no = summary["stage"] if summary else 1
    stage = _stage_info(stage_no)

    embed = discord.Embed(title=f"🗡️ Kiếm Đạo — {owner.display_name}", color=COLOR_EQUIP)
    if stage and stage["implemented"]:
        embed.description = f"**Cấp {stage_no}/{sp.SWORD_PATH_STAGE_COUNT} · {stage['name']}** — *{stage['form_name']}*\n{stage['description']}"
    else:
        prev = sp.get_stage(stage_no - 1) if stage_no > 1 else None
        embed.description = (f"🎓 Bạn đã tốt nghiệp **{prev['name'] if prev else 'cấp trước'}** ở trường phái này.\n"
                             f"Cấp {stage_no}/{sp.SWORD_PATH_STAGE_COUNT} chưa mở — hãy đợi các Hình Thái tiếp theo.")
    if note:
        embed.add_field(name="📣 Vừa xong", value=note[:1000], inline=False)

    embed.add_field(
        name="🏫 Trường Phái",
        value=f"{WEAPON_CLASSES[class_key]['display_name']}\nThông Thạo: **Lv.{_mastery_level(bot, owner.id, class_key)}**",
        inline=True,
    )
    if stage_no >= 3 and summary:
        school = sp.SWORD_SCHOOLS[summary["school"]]
        school_text = f"**{school['name']}** *({'đang luyện' if stage_no == 3 else 'lưu phái chính'})*\n{school['description']}"
        mastered = [m for m in summary.get("schools_mastered", []) if m in sp.SWORD_SCHOOLS and m != summary["school"]]
        if mastered:
            school_text += "\n✅ Đã thành thục: " + ", ".join(f"**{sp.SWORD_SCHOOLS[m]['name']}**" for m in mastered)
        embed.add_field(name="🏫 Lưu Phái", value=school_text[:1024], inline=False)
    if rec:
        talent = sp.TALENTS[rec["talent"]]
        style = sp.LEARNER_STYLES[rec["learner_style"]]
        embed.add_field(
            name="🌟 Bản Thân",
            value=f"Thiên Phú: **{talent['name']}**\n*{talent['description']}*\nKiểu học: **{style['name']}**\n*{style['description']}*",
            inline=True,
        )

    if stage and stage["implemented"]:
        xp, need = (summary["xp"], stage["xp_required"]) if summary else (0.0, stage["xp_required"])
        embed.add_field(
            name={1: "📈 Tiến Độ Nhập Môn", 2: "📈 Tiến Độ Thành Thục", 3: "📈 Tiến Độ Thượng Cấp",
                  4: "📈 Tiến Độ Siêu Cấp", 5: "📈 Tiến Độ Vương Cấp", 6: "📈 Tiến Độ Thánh Cấp",
                  7: "📈 Thần Cấp"}.get(stage_no, "📈 Tiến Độ"),
            value=(f"{_bar(xp, need)} **{xp:.0f}/{need:.0f}**\nSố buổi đã luyện: **{summary['sessions'] if summary else 0}**"
                   if need is not None else
                   f"Không có thanh kinh nghiệm — chỉ còn ngai vàng.\nSố buổi đã luyện: **{summary['sessions'] if summary else 0}**"),
            inline=False,
        )
        cs2 = rec and rec["classes"].get(class_key)
        if stage_no == 2 and cs2:
            if cs2.get("awakened"):
                mp = "🌀 **Đã thức tỉnh.** Ma lực bao bọc thân mình mỗi khi bạn vung kiếm."
                if not cs2.get("mpkk_combat_used"):
                    mp += (" Để chứng minh đã vận dụng được, hãy **đánh một đòn bất kỳ bằng vũ khí thuộc trường phái này** "
                           f"(Đánh Thường hoặc skill kiếm kỹ, ở Ma Nộm/Tháp/đấu) khi mana còn "
                           f"≥ **{round(s2.MPKK_MIN_MANA_TO_ACTIVATE_PCT * 100)}%** trần.")
            elif cs2.get("block_revealed"):
                mp = "🪨 Cơ thể bạn không cho ma lực bao bọc — kiếm thuật vẫn tiến bộ, nhưng sẽ dừng ở Trung Cấp."
            elif s2.is_stuck_at_peak(cs2):
                mp = s2.PEAK_NOTE if hasattr(s2, "PEAK_NOTE") else story.PEAK_NOTE
            else:
                mp = None   # chưa có dấu hiệu -> ẨN hoàn toàn (không lộ thanh bản năng)
            if mp:
                embed.add_field(name="🌀 Ma Pháp Kiếm Kỹ", value=mp[:1024], inline=False)
            if summary.get("ready_stage3"):
                embed.add_field(
                    name="🎓 Đủ Điều Kiện Thăng Cấp",
                    value="Đã đủ kinh nghiệm, thức tỉnh MPKK và dùng MPKK trong thực chiến. "
                          "Bấm **Thăng Thượng Cấp** để chọn lưu phái.",
                    inline=False,
                )
            elif s2.stage2_xp_full(cs2) and not cs2.get("block_revealed"):
                st = swp.stage3_advancement_status(bot, owner.id, class_key)
                mark = lambda ok: "✅" if ok else "❌"   # noqa: E731
                embed.add_field(
                    name="🎓 Điều Kiện Thăng Thượng Cấp",
                    value=(f"{mark(st['xp_ready'])} Luyện chín Trung Cấp\n"
                           f"{mark(st['awakened'])} Thức tỉnh Ma Pháp Kiếm Kỹ\n"
                           f"{mark(st['combat_used'])} Dùng MPKK trong một trận thực chiến"),
                    inline=False,
                )

    if stage_no == 3 and summary:
        sieu = _sieu_conditions_text(rec and rec["classes"].get(class_key))
        if sieu:
            embed.add_field(name="🎓 Điều Kiện Lên Siêu Cấp", value=sieu[:1024], inline=False)
        trk = _tracker_text(bot, owner, class_key, rec, rec and rec["classes"].get(class_key))
        if trk:
            embed.add_field(name="🛠️ Tiến Độ Lên Siêu Cấp (ước tính)", value=trk[:1024], inline=False)
        cs3 = rec and rec["classes"].get(class_key)
        plan_txt = _plan_text(owner, rec, cs3)
        if plan_txt:
            nf = _plan_next_focus(owner, rec, cs3)
            if nf:
                plan_txt += f"\n👉 Buổi kế nên dồn: **{s3.PILLARS_S3[nf]['name']}**"
            embed.add_field(name="🧭 Giáo Án Gợi Ý", value=plan_txt[:1024], inline=False)

    saint = _saint_text(bot, owner, class_key, rec and rec["classes"].get(class_key), summary) if stage_no >= 5 else None
    if saint:
        embed.add_field(name=saint[0], value=saint[1][:1024], inline=False)
    if stage_no >= 5:     # Danh hiệu tự đặt (hiện TRÊN dòng Chức Nghiệp trong Hồn Thư)
        ct = swp.custom_title(bot, owner.id)
        embed.add_field(name="🏷️ Danh Hiệu",
                        value=(f"**{ct}**" if ct else "*Chưa đặt.* Bấm **Danh Hiệu** để ghép từ khoá + cấp + tên của bạn.")[:1024],
                        inline=False)
    if stage_no >= s6.STAGE and summary:      # 👑 Cấp 6+: con đường tới ngai / ghế đang giữ (gợi ý mơ hồ, không số)
        for name, value, inline in god_ui.god_fields(bot, summary):
            embed.add_field(name=name, value=value[:1024], inline=inline)

    if stage_no == 3 and summary and summary.get("can_learn_school"):
        embed.add_field(
            name="🎓 Có Thể Học Thêm Lưu Phái",
            value="Bạn đã luyện chín lưu phái hiện tại. Bấm **Học Lưu Phái Mới** để học thêm  "
                  "lưu phái cũ vẫn được giữ, kỹ năng của nó vẫn dùng được.",
            inline=False,
        )

    if stage and stage["implemented"] and stage_no in (1, 2, 3):
        embed.add_field(
            name="⚔️ Kiếm Kỹ",
            value=build_skill_overview(class_key, _mastery_level(bot, owner.id, class_key), stage_no),
            inline=False,
        )

    src_text = _source_text(bot, class_key, summary)
    cs_ = rec and rec["classes"].get(class_key)
    blk = swp.switch_block(cs_) if cs_ else None
    if blk and blk["reason"] == "switch_cooldown":
        src_text += f"\n🔒 Đổi nguồn được sau **{_fmt_wait(blk['wait'])}**."
    elif blk:
        src_text += f"\n🔒 Cần luyện thêm **{blk['need'] - blk['have']}** buổi nữa mới đổi được nguồn."
    embed.add_field(name="📜 Nguồn Học", value=src_text[:1024], inline=False)
    if stage and stage["implemented"]:
        embed.add_field(name="🤖 Tự Luyện", value=_auto_text(cs_)[:1024], inline=False)

    analysis = swp.analyze(bot, owner.id, class_key) if summary and summary["stage"] == 1 else None
    if analysis:
        lines = [analysis["verdict"], f"Tốc độ tiến bộ: **×{analysis['multiplier']:.2f}**"]
        lines += [f"• {r}" for r in analysis["reasons"]]
        if analysis["hint"]:
            lines.append(f"💭 {analysis['hint']}")
        embed.add_field(name="🧭 Lối Luyện Hiện Tại", value="\n".join(lines)[:1024], inline=False)

    cs = rec and rec["classes"].get(class_key)
    if cs and cs["sessions"] > 0:
        lg = cs.get(_log_key(stage_no)) or {}
        pil = _pillars_for_stage(stage_no, cs.get("school"))
        total = sum(lg.values()) or 1.0
        rows = [f"{pil[p]['name']:<18} {_bar(lg.get(p, 0.0), total)} {lg.get(p, 0.0) / total * 100:>3.0f}%"
                for p in pil]
        embed.add_field(name="🧱 Công Sức Đã Rải", value="```\n" + "\n".join(rows) + "\n```", inline=False)

    w = swp._written(cs, stage_no) if cs else None
    if w:
        embed.add_field(
            name="🧾 Giáo Án Bạn Đã Đúc Kết",
            value=f"Độ chín **{round(w['depth'] * 100)}%** · {w['sessions']} buổi · Thông Thạo Lv.{w['mastery_level']}"
                  f"{' · biết uốn nắn học trò' if w.get('adaptive') else ''}"
                  f"\n🧑‍🎓 Học trò đang theo: **{swp.count_students(bot, owner.id, class_key)}/{sp.MENTOR_MAX_STUDENTS}**"
                  f"{'' if w['depth'] >= sp.MENTOR_MIN_DEPTH else ' · ⚠️ giáo án còn non, chưa đủ tư cách dạy'}",
            inline=False,
        )
    if any(uid == owner.id for uid, _ in _pending_entries(bot)):
        embed.add_field(name="⏳ Chờ Duyệt Đặc Cách Siêu Cấp",
                        value="Bạn đã hạ đủ đối thủ — đang chờ một Kiếm Sĩ cấp cao nhất duyệt.", inline=False)
    embed.set_footer(text=f"Kiếm Đạo · {_short_name(class_key)} · Thiên Phú & Kiểu Học cố định từ lần đầu mở")
    return embed


# ---------------------------------------------------------------- VIEW nền
class _OwnerView(discord.ui.View):
    def __init__(self, owner: discord.abc.User, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.owner = owner

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        lat = (discord.utils.utcnow() - interaction.created_at).total_seconds()
        if lat > 1.5:
            print(f"[sword_path] ⚠️ interaction tới handler trễ {lat:.2f}s (hạn 3s) — event loop đang bị "
                  f"chặn hoặc mạng/gateway chậm, KHÔNG phải lỗi của cog này.")
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải Kiếm Đạo của bạn!", ephemeral=True)
            return False
        return True


class _BackButton(discord.ui.Button):
    def __init__(self, home: "SwordPathHomeView"):
        super().__init__(label="Quay Lại Kiếm Đạo", emoji="⬅️", style=discord.ButtonStyle.secondary, row=4)
        self.home = home

    async def callback(self, interaction: discord.Interaction):
        await self.home.render(interaction)


# ---------------------------------------------------------------- VIEW chính
class _ClassSelect(discord.ui.Select):
    def __init__(self, home: "SwordPathHomeView"):
        self.home = home
        super().__init__(
            placeholder="Chọn trường phái kiếm...", row=0,
            options=[discord.SelectOption(label=_plain_name(c)[:100], value=c, default=(c == home.class_key))
                     for c in _CLASS_ORDER],
        )

    async def callback(self, interaction: discord.Interaction):
        self.home.class_key = self.values[0]
        for opt in self.options:
            opt.default = (opt.value == self.home.class_key)
        await self.home.render(interaction)


class SwordPathHomeView(_OwnerView):
    def __init__(self, bot, owner: discord.abc.User, class_key: str,
                 return_view: discord.ui.View | None = None, return_embed: discord.Embed | None = None):
        super().__init__(owner)
        self.bot = bot
        self.class_key = class_key
        self.return_view = return_view
        self.return_embed = return_embed
        self.message: discord.Message | None = None
        self.class_select = _ClassSelect(self)
        self.add_item(self.class_select)
        if return_view is not None:
            back = discord.ui.Button(label="Quay Lại Hồn Thư", emoji="📖", style=discord.ButtonStyle.secondary, row=3)
            back.callback = self._on_back_soul_book
            self.add_item(back)
        self._sync()

    async def _on_back_soul_book(self, interaction: discord.Interaction):
        # Danh hiệu có thể vừa đổi ở trang Kiếm Đạo -> tính lại dòng '🏷️ Danh Hiệu' ở Tổng Quan rồi dựng lại embed
        # (return_embed là bản chụp cũ lúc mở Kiếm Đạo, sẽ lệch danh hiệu).
        embed = self.return_embed
        sync = getattr(self.return_view, "sync_title", None)
        if callable(sync):
            try:
                sync()
                embed = self.return_view.build_embed()
            except Exception:
                embed = self.return_embed
        await interaction.response.edit_message(embed=embed, view=self.return_view)

    def _stage(self) -> int:
        s = swp.progress_summary(self.bot, self.owner.id, self.class_key)
        return s["stage"] if s else 1

    def _school(self) -> str | None:
        s = swp.progress_summary(self.bot, self.owner.id, self.class_key)
        return (s or {}).get("school")

    def _sync(self):
        stage = self._stage()
        graduated = not (_stage_info(stage) or {}).get("implemented", False)
        self.btn_train.disabled = graduated
        self.btn_source.disabled = graduated
        self.btn_learn.disabled = graduated or stage >= 5      # Vương Cấp trở lên: chỉ tự luyện
        if stage >= 5:
            self.btn_source.disabled = True
        self.btn_compile.disabled = stage >= 5
        rec_ = swp.get_record(self.bot, self.owner.id, create=False)
        auto_on = bool((((rec_ or {}).get("classes") or {}).get(self.class_key) or {}).get("autotrain"))
        self.btn_auto.label = "Tắt Tự Luyện" if auto_on else "Bật Tự Luyện"
        self.btn_auto.style = discord.ButtonStyle.danger if auto_on else discord.ButtonStyle.secondary
        self.btn_auto.disabled = graduated and not auto_on      # đang bật thì luôn cho tắt được
        cs_pk = ((rec_ or {}).get("classes") or {}).get(self.class_key) or {}
        self_train_pk = (cs_pk.get("source") or {}).get("kind") in (None, "self")
        # 💥 Phá Khuôn: chỉ Cấp 4 + đang tự luyện + chưa bật tự luyện (đang bật thì phải tắt trước, tránh đè chế độ).
        self.btn_pha_khuon.disabled = not (stage == 4 and self_train_pk and not auto_on)
        summary = swp.progress_summary(self.bot, self.owner.id, self.class_key) or {}
        self.btn_promote.disabled = not (stage == 2 and bool(summary.get("ready_stage3")))
        self.btn_new_school.disabled = not (stage == 3 and bool(summary.get("can_learn_school")))
        self.btn_title.disabled = stage < s6.CUSTOM_TITLE_MIN_STAGE
        declined = bool(cs_pk.get("saint_title_declined"))
        self.btn_decline.disabled = stage < s6.STAGE
        self.btn_throne.disabled = stage < s6.STAGE          # 👑 Ngai Vàng: từ Thánh Cấp trở lên
        self.btn_decline.label = "Nhận Lại Danh Hiệu" if declined else "Từ Chối Danh Hiệu"
        # Duyệt đặc cách: bật khi có người KHÁC đang chờ (core còn kiểm người duyệt đủ cấp hay chưa).
        self.btn_special.disabled = not any(uid != self.owner.id for uid, _ in _pending_entries(self.bot))

    async def render(self, interaction: discord.Interaction, note: str | None = None):
        self._sync()
        embed = build_sword_embed(self.bot, self.owner, self.class_key, note)
        try:
            if interaction.response.is_done():
                await interaction.edit_original_response(embed=embed, view=self)
            else:
                await interaction.response.edit_message(embed=embed, view=self)
        except discord.NotFound:
            # 10062 Unknown interaction: nút bấm được xử lý quá 3s. Tiến độ vẫn được lưu (finally
            # ở train/btn_compile) — cố cập nhật thẳng message để người chơi vẫn thấy kết quả.
            if self.message is not None:
                try:
                    await self.message.edit(embed=embed, view=self)
                except discord.HTTPException:
                    pass

    # ---- luyện tập
    @discord.ui.button(label="Luyện Tập", emoji="⚔️", style=discord.ButtonStyle.success, row=1)
    async def btn_train(self, interaction: discord.Interaction, button: discord.ui.Button):
        if _source_kind(self.bot, self.owner.id, self.class_key) in (None, "self"):
            # defer TRƯỚC (build embed + giáo án gợi ý có thể mất >3s ở lần đầu -> 10062 Unknown interaction)
            await interaction.response.defer()
            await _warm_plan(self.owner, swp.get_record(self.bot, self.owner.id, create=False))
            embed = build_sword_embed(self.bot, self.owner, self.class_key,
                                      "Tự luyện: hãy chọn **1 trụ cột** để dồn công sức cho buổi này.")
            await interaction.edit_original_response(embed=embed, view=FocusPickView(self))
            return
        await self.train(interaction, None)

    def _build_frames(self, res: dict, log_before: dict, settle: dict | None = None,
                      stage: int | None = None) -> list[dict]:
        return story_frames(self.bot, self.owner.id, self.class_key, res, log_before, settle=settle, stage=stage)

    async def _play_story(self, interaction: discord.Interaction, frames: list[dict]):
        for i, f in enumerate(frames):
            embed = discord.Embed(title=f["title"], description=f["description"], color=COLOR_EQUIP)
            if i < len(frames) - 1:
                await interaction.edit_original_response(embed=embed, view=None)
                await asyncio.sleep(story.FRAME_DELAY_SECONDS)
            else:
                self._sync()
                embed.set_footer(text="Bấm 🔄 Làm Mới để quay lại trang Kiếm Đạo.")
                await interaction.edit_original_response(embed=embed, view=self)

    async def _send_train_image(self, interaction: discord.Interaction, settle: dict):
        """Gửi gif/ảnh minh hoạ buổi luyện (dùng chung mọi cấp), tự xoá sau TRAIN_IMAGE_SECONDS."""
        if not settle.get("image"):
            return
        try:
            # Gửi link thẳng (content) thay vì embed: Discord tự unfurl gif Tenor, embed set_image thì hay trống.
            msg = await interaction.followup.send(content=settle["image"].image.url, wait=True)
            await msg.delete(delay=sp.TRAIN_IMAGE_SECONDS)
        except discord.HTTPException:
            pass

    async def train(self, interaction: discord.Interaction, focus: str | None):
        self._god_seated = None
        try:
            await self._train_impl(interaction, focus)
        finally:
            seated, self._god_seated = self._god_seated, None
            if seated:      # 👑 Thánh vừa lên ngai ngay trong buổi luyện (ghế trống / lễ kế vị) -> báo công khai
                await self._announce_god_seated(interaction, seated)

    async def _announce_god_seated(self, interaction: discord.Interaction, seated: list[dict]) -> None:
        text = god_ui.seated_text(seated)
        if not text or not interaction.response.is_done():
            return
        try:
            await interaction.followup.send(
                text, allowed_mentions=discord.AllowedMentions(users=[discord.Object(id=s["user_id"]) for s in seated]))
        except discord.HTTPException:
            pass

    async def _train_impl(self, interaction: discord.Interaction, focus: str | None):
        rec0 = swp.get_record(self.bot, self.owner.id, create=False)
        cs0 = (rec0 or {}).get("classes", {}).get(self.class_key) or {}
        stage_before = cs0.get("stage", 1)
        log_before = dict(cs0.get(_log_key(stage_before)) or {})
        mastery_before = snapshot_mastery(self.bot, self.owner.id, self.class_key)

        res = swp.try_train(self.bot, self.owner.id, self.class_key, focus=focus)
        if not res["ok"]:
            if res["reason"] == "cooldown":
                await interaction.response.send_message(
                    f"⏳ Nghỉ tay một chút — còn **{res['wait']:.0f}s** nữa mới luyện tiếp.", ephemeral=True)
            elif res["reason"] == "not_enough_stamina":
                await interaction.response.send_message(stamina_fail_text(res), ephemeral=True)
            else:
                await interaction.response.send_message(f"❌ {_REASON_TEXT.get(res['reason'], res['reason'])}", ephemeral=True)
            return

        settle = settle_training(self.bot, self.owner.id, self.class_key, res, mastery_before)

        # Xác nhận interaction NGAY (Discord chỉ cho 3 giây) rồi mới phát các khung; lưu file
        # ngay sau đó để dù phát khung lỗi/hết hạn thì tiến độ vẫn được giữ.
        try:
            await interaction.response.defer()
            can_play = True
        except discord.HTTPException:
            can_play = False
        save_state(self.bot)
        self._god_seated = res.get("god_seated") or None

        if stage_before >= 3:
            school_name = sp.SWORD_SCHOOLS.get(res.get("school"), {}).get("name", "Lưu phái")
            mastery_text = f"\nThông Thạo lên **Lv.{res['mastery']['level']}**." if res.get("mastery", {}).get("leveled_up") else ""
            prog_text = f"(**{res['progress']:.0f}/{res['required']:.0f}**)" if res.get("required") is not None else ""
            note = (
                f"⚔️ Luyện **{school_name}** xong một buổi: **+{res['gained']:.1f} XP** "
                f"{prog_text}.{mastery_text}"
            )
            if res.get("imagination"):
                note += f"\n{IMAGINATION_LINE}"
            if settle.get("costs_line"):
                note += f"\n{settle['costs_line']}"
            for name in res.get("arts_mastered_now") or ():
                note += f"\n🌟 Bạn đã làm chủ bí kỹ **{name}**."
            if can_play:
                try:
                    await self._play_story(interaction, self._build_frames(res, log_before, settle, stage_before))
                    await self._send_train_image(interaction, settle)
                    return
                except discord.HTTPException:
                    pass  # rơi xuống bản tóm tắt
            await self.render(interaction, note)
            return

        if can_play:
            try:
                await self._play_story(interaction, self._build_frames(res, log_before, settle, stage_before))
                await self._send_train_image(interaction, settle)
                return
            except discord.HTTPException:
                pass  # rơi xuống bản tóm tắt cũ bên dưới

        parts = [f"⚔️ Luyện xong một buổi: **+{res['gained']:.1f}** điểm {'thành thục' if stage_before == 2 else 'nhập môn'}."]
        if stage_before == 2 and (res.get("story_kwargs") or {}).get("awakened_now"):
            parts.append("🌀 **Bạn đã thức tỉnh Ma Pháp Kiếm Kỹ.**")
        if res.get("imagination"):
            parts.append(IMAGINATION_LINE)
        if settle.get("costs_line"):
            parts.append(settle["costs_line"])
        m = res.get("mastery")
        if m and m.get("leveled_up"):
            parts.append(f"🎉 Thông Thạo {_short_name(self.class_key)} lên **Lv.{m['level']}**!")
        if res["graduated"]:
            parts.append(f"🎓 Bạn đã tốt nghiệp **{sp.get_stage(stage_before)['name']}**!")
            mb = res.get("mentor_bonus")
            if mb:
                parts.append(f"🎁 Thầy <@{mb['author']}> nhận thưởng **{goll.format_goll(mb['amount'])}** vì học trò tốt nghiệp.")
        await self.render(interaction, "\n".join(parts))

    # ---- đổi nguồn học
    @discord.ui.button(label="Đổi Nguồn Học", emoji="🧑‍🏫", style=discord.ButtonStyle.primary, row=1)
    async def btn_source(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = build_sword_embed(self.bot, self.owner, self.class_key, "Chọn tự luyện hoặc một vị thầy:")
        await interaction.response.edit_message(embed=embed, view=TeacherPickView(self))

    # ---- đúc kết giáo án
    @discord.ui.button(label="Đúc Kết Giáo Án", emoji="📜", style=discord.ButtonStyle.primary, row=1)
    async def btn_compile(self, interaction: discord.Interaction, button: discord.ui.Button):
        res = swp.compile_plan(self.bot, self.owner.id, self.class_key)
        if not res["ok"]:
            if res["reason"] == "not_enough_experience":
                msg = (f"❌ Kinh nghiệm chưa đủ để đúc kết giáo án — cần ít nhất **{res['need']}** buổi luyện "
                       f"ở {_short_name(self.class_key)} (bạn có **{res['have']}**).")
            else:
                msg = f"❌ {_REASON_TEXT.get(res['reason'], res['reason'])}"
            await interaction.response.send_message(msg, ephemeral=True)
            return
        p = res["plan"]
        try:
            await self.render(
                interaction,
                f"📜 Đã đúc kết giáo án {_short_name(self.class_key)} từ chính công sức của bạn "
                f"(độ chín **{round(p['depth'] * 100)}%**). Người khác giờ có thể xin học theo bạn. "
                f"Luyện thêm rồi đúc kết lại để giáo án chín hơn.",
            )
        finally:
            save_state(self.bot)

    # ---- 🤖 bật/tắt tự luyện (cogs/sword_autotrain.py: vòng nền luyện mỗi khi hết cooldown, dừng ở "cửa" cần quyết định)
    @discord.ui.button(label="Bật Tự Luyện", emoji="🤖", style=discord.ButtonStyle.secondary, row=1)
    async def btn_auto(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.bot.get_cog("SwordAutoTrain") is None:
            await interaction.response.send_message(
                "❌ Tính năng tự luyện chưa được nạp trên bot này (cog `sword_autotrain`).", ephemeral=True)
            return
        from cogs import sword_autotrain as sat   # import trễ: tránh vòng import với cog này
        rec = swp.get_record(self.bot, self.owner.id, create=False)
        cs = ((rec or {}).get("classes") or {}).get(self.class_key) or {}
        if cs.get("autotrain"):
            sat.disable_autotrain(self.bot, self.owner.id, self.class_key)
            note = f"⏹️ Đã tắt tự luyện **{_short_name(self.class_key)}**."
        else:
            # Cấp 5 (Vương): "bu_thanh" = bù Dã Tính/Hợp Lưu rồi nghiêng về bí kỹ còn thiếu cho Thử Thánh. Cấp 6 (Thánh): nghiêng về bí kỹ còn thiếu cho đỉnh Thánh.
            # Không có công thức bù thanh -> rơi về style mặc định (chuan) thay vì báo lỗi.
            style = "bu_thanh" if int(cs.get("stage") or 1) in (5, 6) else None
            ok, note = sat.enable_autotrain(self.bot, self.owner.id, self.class_key, interaction.channel_id, style)
            if not ok and style is not None:
                ok, note = sat.enable_autotrain(self.bot, self.owner.id, self.class_key, interaction.channel_id)
            if not ok:
                await interaction.response.send_message(note, ephemeral=True)
                return
        await self.render(interaction, note)

    # ---- học từ người chơi
    @discord.ui.button(label="Học Từ Người Đi Trước", emoji="🤝", style=discord.ButtonStyle.primary, row=2)
    async def btn_learn(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = build_sword_embed(self.bot, self.owner, self.class_key,
                                  "Chọn một người chơi đã đúc kết giáo án — họ phải bấm **Đồng ý** thì bạn mới được học.")
        await interaction.response.edit_message(embed=embed, view=UserPickView(self))

    @discord.ui.button(label="Làm Mới", emoji="🔄", style=discord.ButtonStyle.secondary, row=2)
    async def btn_refresh(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.render(interaction)

    @discord.ui.button(label="Thăng Thượng Cấp", emoji="🌀", style=discord.ButtonStyle.success, row=2)
    async def btn_promote(self, interaction: discord.Interaction, button: discord.ui.Button):
        summary = swp.progress_summary(self.bot, self.owner.id, self.class_key)
        if not summary or not summary.get("ready_stage3"):
            await interaction.response.send_message("❌ Cần đủ kinh nghiệm Trung Cấp và thức tỉnh MPKK trước.", ephemeral=True)
            return
        await interaction.response.edit_message(
            embed=build_sword_embed(self.bot, self.owner, self.class_key, "Chọn lưu phái Ma Kiếm để bước vào Thượng Cấp:"),
            view=SchoolPickView(self),
        )

    # ---- 💥 Phá Khuôn: bật tự luyện chế độ `phakhuon` SAU 3 embed xác nhận liên tiếp (cogs/sword_autotrain.py).
    @discord.ui.button(label="Phá Khuôn", emoji="💥", style=discord.ButtonStyle.danger, row=2)
    async def btn_pha_khuon(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.bot.get_cog("SwordAutoTrain") is None:
            await interaction.response.send_message(
                "❌ Tính năng tự luyện chưa được nạp trên bot này (cog `sword_autotrain`).", ephemeral=True)
            return
        await interaction.response.edit_message(embed=_pha_khuon_embed(self.class_key, 1),
                                                view=PhaKhuonConfirmView(self, 1))

    @discord.ui.button(label="Học Lưu Phái Mới", emoji="☯️", style=discord.ButtonStyle.success, row=3)
    async def btn_new_school(self, interaction: discord.Interaction, button: discord.ui.Button):
        status = swp.second_school_status(self.bot, self.owner.id, self.class_key)
        if not status["eligible"]:
            await interaction.response.send_message(f"❌ {_REASON_TEXT.get(status['reason'], status['reason'])}", ephemeral=True)
            return
        await interaction.response.edit_message(
            embed=build_sword_embed(self.bot, self.owner, self.class_key,
                                    "Chọn lưu phái thứ hai để học. Điểm Thượng Cấp và công sức luyện sẽ bắt đầu lại từ 0 "
                                    "cho lưu phái mới; lưu phái cũ vẫn được giữ."),
            view=NewSchoolPickView(self),
        )

    @discord.ui.button(label="Duyệt Đặc Cách", emoji="⚖️", style=discord.ButtonStyle.primary, row=3)
    async def btn_special(self, interaction: discord.Interaction, button: discord.ui.Button):
        entries = [e for e in _pending_entries(self.bot) if e[0] != self.owner.id][:25]
        if not entries:
            await interaction.response.send_message("❌ Hiện không có ai đang chờ duyệt.", ephemeral=True)
            return
        await interaction.response.edit_message(
            embed=build_sword_embed(self.bot, self.owner, self.class_key,
                                    "⚖️ Chọn người đang chờ **Đặc Cách Siêu Cấp**, rồi bấm **Duyệt** hoặc **Từ chối**.\n"
                                    "Từ chối sẽ xoá hết trận thắng của họ — họ phải đánh lại từ đầu."),
            view=PendingPromotionView(self, entries, interaction.guild),
        )

    # ---- 🏷️ Danh hiệu tự đặt (Cấp 5+): <từ khoá> + <Thủy/Thủy Vương/Thủy Thánh> + <tên>
    @discord.ui.button(label="Danh Hiệu", emoji="🏷️", style=discord.ButtonStyle.primary, row=3)
    async def btn_title(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self._stage() < s6.CUSTOM_TITLE_MIN_STAGE:
            await interaction.response.send_message(f"❌ {_REASON_TEXT['stage_too_low_title']}", ephemeral=True)
            return
        await interaction.response.edit_message(
            embed=build_sword_embed(self.bot, self.owner, self.class_key,
                                    "Chọn từ khoá có sẵn, hoặc **tự gõ** từ khoá của bạn. Phần cấp (Vương/Thánh) và lưu phái "
                                    "do hệ thống ghép — không sửa được."),
            view=TitlePickView(self))

    # ---- 🙈 Thánh từ chối / nhận lại danh hiệu (sức mạnh không đổi)
    @discord.ui.button(label="Từ Chối Danh Hiệu", emoji="🙈", style=discord.ButtonStyle.secondary, row=3)
    async def btn_decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        rec = swp.get_record(self.bot, self.owner.id, create=False)
        cs = ((rec or {}).get("classes") or {}).get(self.class_key) or {}
        declined_now = not bool(cs.get("saint_title_declined"))
        res = swp.set_saint_title_declined(self.bot, self.owner.id, self.class_key, declined_now)
        if not res["ok"]:
            await interaction.response.send_message(f"❌ {_REASON_TEXT.get(res['reason'], res['reason'])}", ephemeral=True)
            return
        try:
            await self.render(interaction, "🙈 Bạn từ chối danh hiệu — sức mạnh vẫn nguyên, nhưng Hồn Thư sẽ không gọi bạn là Thánh."
                              if declined_now else "🌟 Bạn nhận lại danh hiệu Kiếm Thánh.")
        finally:
            save_state(self.bot)

    # ---- 👑 Ngai Vàng (Cấp 7): bảng ghế thần + thách đấu / kế vị / nhường danh hiệu (cogs/sword_path_god.py)
    @discord.ui.button(label="Ngai Vàng", emoji="👑", style=discord.ButtonStyle.primary, row=4)
    async def btn_throne(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self._stage() < s6.STAGE:
            await interaction.response.send_message("❌ Chỉ Kiếm Thánh trở lên mới nhìn thấy Ngai Vàng.", ephemeral=True)
            return
        await god_ui.open_throne(interaction, self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


# ---------------------------------------------------------------- VIEW con
class _TitleModal(discord.ui.Modal):
    """Nhập tên (và từ khoá tự gõ nếu `keyword_key` là None). Từ khoá tự gõ trùng từ khoá CHƯA mở khoá bị chặn."""

    def __init__(self, home: "SwordPathHomeView", keyword_key: str | None = None):
        super().__init__(title="Đặt Danh Hiệu", timeout=180)
        self.home = home
        self.keyword_key = keyword_key
        self.keyword_in = None
        if keyword_key is None:
            self.keyword_in = discord.ui.TextInput(label="Từ khoá (1-2 từ, không bắt buộc)", max_length=s6.TITLE_KEYWORD_MAX_LEN, required=False)
            self.add_item(self.keyword_in)
        self.name_in = discord.ui.TextInput(label="Tên của bạn", max_length=s6.TITLE_NAME_MAX_LEN, required=True)
        self.add_item(self.name_in)

    async def on_submit(self, interaction: discord.Interaction):
        home = self.home
        kw_key, kw_text = self.keyword_key, None
        if kw_key is None:
            typed = (self.keyword_in.value or "").strip()
            norm = " ".join(typed.lower().split())
            for k, v in s6.TITLE_KEYWORDS.items():       # gõ trùng từ khoá có sẵn -> xử như chọn (và phải đã mở khoá)
                if v["text"].lower() == norm:
                    kw_key = k
                    break
            else:
                kw_text = typed
        res = swp.set_custom_title(home.bot, home.owner.id, keyword_key=kw_key, keyword_text=kw_text, name=self.name_in.value)
        if not res["ok"]:
            msg = res.get("message") or _REASON_TEXT.get(res["reason"], res["reason"])
            await interaction.response.send_message(f"❌ {msg}", ephemeral=True)
            return
        try:
            await home.render(interaction, f"🏷️ Danh hiệu mới: **{res['title']}**")
        finally:
            save_state(home.bot)


class _TitleKeywordSelect(discord.ui.Select):
    def __init__(self, home: "SwordPathHomeView"):
        self.home = home
        kws = swp.available_title_keywords(home.bot, home.owner.id)
        super().__init__(placeholder="Chọn từ khoá có sẵn...", row=0,
                         options=[discord.SelectOption(label=text[:100], value=key) for key, text in list(kws.items())[:25]]
                         or [discord.SelectOption(label="(chưa có từ khoá nào)", value="_none_")])

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "_none_":
            await interaction.response.send_message("Bạn chưa mở khoá từ khoá nào — hãy tự gõ từ khoá.", ephemeral=True)
            return
        await interaction.response.send_modal(_TitleModal(self.home, self.values[0]))


class TitlePickView(_OwnerView):
    def __init__(self, home: "SwordPathHomeView"):
        super().__init__(home.owner, timeout=180)
        self.home = home
        self.add_item(_TitleKeywordSelect(home))
        self.add_item(_BackButton(home))

    @discord.ui.button(label="Đặt Tên / Tự Gõ Từ Khoá", emoji="⌨️", style=discord.ButtonStyle.primary, row=1)
    async def btn_custom(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(_TitleModal(self.home, None))

    @discord.ui.button(label="Gỡ Từ Khoá", emoji="✂️", style=discord.ButtonStyle.secondary, row=1)
    async def btn_clear_keyword(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not swp.clear_title_keyword(self.home.bot, self.home.owner.id):
            await interaction.response.send_message("Bạn chưa đặt danh hiệu nào.", ephemeral=True)
            return
        try:
            await self.home.render(interaction, "✂️ Đã gỡ từ khoá, giữ nguyên tên.")
        finally:
            save_state(self.home.bot)

    @discord.ui.button(label="Gỡ Danh Hiệu", emoji="🗑️", style=discord.ButtonStyle.danger, row=1)
    async def btn_clear(self, interaction: discord.Interaction, button: discord.ui.Button):
        swp.clear_custom_title(self.home.bot, self.home.owner.id)
        try:
            await self.home.render(interaction, "🗑️ Đã gỡ danh hiệu.")
        finally:
            save_state(self.home.bot)



class _FocusSelect(discord.ui.Select):
    def __init__(self, home: SwordPathHomeView):
        self.home = home
        rec = swp.get_record(home.bot, home.owner.id, create=False)
        suggest = _plan_next_focus(home.owner, rec, rec and rec["classes"].get(home.class_key), home.class_key)
        super().__init__(
            placeholder="Dồn công sức buổi này vào...", row=0,
            options=[discord.SelectOption(label=p["name"], value=k,
                                          description=(("⭐ Gợi ý · " if k == suggest else "") + p["hint"])[:100])
                     for k, p in _pillars_for_stage(home._stage(), home._school()).items()],
        )

    async def callback(self, interaction: discord.Interaction):
        await self.home.train(interaction, self.values[0])


class FocusPickView(_OwnerView):
    def __init__(self, home: SwordPathHomeView):
        super().__init__(home.owner, timeout=120)
        self.add_item(_FocusSelect(home))
        self.add_item(_BackButton(home))


class _TeacherSelect(discord.ui.Select):
    def __init__(self, home: SwordPathHomeView):
        self.home = home
        cur = (swp.get_record(home.bot, home.owner.id) or {"classes": {}})["classes"].get(home.class_key)
        cur_src = (cur or {}).get("source") or {}
        options = [discord.SelectOption(
            label="Tự luyện", value="_self_", description="Không thầy — tự mò, kinh nghiệm chỉ đến từ công sức của bạn"[:100],
            default=(cur_src.get("kind") == "self"))]
        teachers = _teachers_for_stage(home._stage())
        if home._stage() == 3:   # chỉ hiện thầy dạy đúng vũ khí này (thầy trái lưu phái vẫn hiện, có cảnh báo)
            teachers = {k: t for k, t in teachers.items() if home.class_key in t["classes"]}
        for key, t in list(teachers.items())[:24]:
            gate = swp.teacher_gate(home.bot, home.owner.id, key)
            lock = f"[Khoá: cần Lv.{gate['need']}] " if gate and gate["reason"] == "teacher_locked_level" \
                else "[Khoá: chưa đủ thân thiết] " if gate else ""
            fee = swp.teacher_tuition(key)
            fee_txt = f"Học phí {_plain_goll(fee)} · " if fee else "Miễn học phí · "
            spec = _school_names_text(t) or _specialty_text(t)   # thầy Cấp 3: hiện lưu phái thay cho danh sách vũ khí
            options.append(discord.SelectOption(
                label=t["name"][:100], value=key,
                description=f"{lock}{fee_txt}Chuyên: {spec}"[:100],
                default=(cur_src.get("kind") == "npc" and cur_src.get("teacher") == key)))
        super().__init__(placeholder="Chọn nguồn học...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        home, val = self.home, self.values[0]
        res = swp.go_self_study(home.bot, home.owner.id, home.class_key) if val == "_self_" \
            else swp.choose_teacher(home.bot, home.owner.id, home.class_key, val)
        if not res["ok"]:
            await interaction.response.send_message(fail_text(res), ephemeral=True)
            return
        note = "🧑‍🏫 Đã đổi nguồn học. Điểm và công sức đã tích được giữ nguyên."
        if res.get("fee"):
            note += f" Đã trả học phí **{goll.format_goll(res['fee'])}**."
        if res.get("switched"):
            note += f" Nhưng **{sp.ADAPT_SESSIONS}** buổi đầu phải làm quen nên tiến bộ chỉ còn ×{sp.ADAPT_MULT:g}."
        try:
            await home.render(interaction, note)
        finally:
            save_state(home.bot)


class TeacherPickView(_OwnerView):
    def __init__(self, home: SwordPathHomeView):
        super().__init__(home.owner, timeout=120)
        self.add_item(_TeacherSelect(home))
        self.add_item(_BackButton(home))


class _SchoolSelect(discord.ui.Select):
    def __init__(self, home: SwordPathHomeView):
        self.home = home
        options = [
            discord.SelectOption(
                label=school["name"], value=key, description=school["description"][:100],
            )
            for key, school in sp.SWORD_SCHOOLS.items()
        ]
        super().__init__(placeholder="Chọn lưu phái Thượng Cấp...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        home = self.home
        result = swp.advance_to_stage3(home.bot, home.owner.id, home.class_key, self.values[0])
        if not result["ok"]:
            await interaction.response.send_message(
                f"❌ {_REASON_TEXT.get(result['reason'], 'Chưa đủ điều kiện thăng cấp hoặc tiến trình đã thay đổi.')}",
                ephemeral=True,
            )
            return
        save_state(home.bot)
        await home.render(
            interaction,
            f"🎓 Đã đạt **Kiếm Thuật Thượng Cấp** theo **{result['school_name']}**.",
        )


class SchoolPickView(_OwnerView):
    def __init__(self, home: SwordPathHomeView):
        super().__init__(home.owner, timeout=120)
        self.add_item(_SchoolSelect(home))
        self.add_item(_BackButton(home))


class _NewSchoolSelect(discord.ui.Select):
    def __init__(self, home: SwordPathHomeView):
        self.home = home
        known = swp.sword_schools_known(home.bot, home.owner.id, home.class_key)
        options = [
            discord.SelectOption(label=school["name"], value=key, description=school["description"][:100])
            for key, school in sp.SWORD_SCHOOLS.items() if key not in known
        ]
        super().__init__(placeholder="Chọn lưu phái muốn học thêm...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        home = self.home
        result = swp.learn_additional_school(home.bot, home.owner.id, home.class_key, self.values[0])
        if not result["ok"]:
            await interaction.response.send_message(f"❌ {_REASON_TEXT.get(result['reason'], result['reason'])}", ephemeral=True)
            return
        save_state(home.bot)
        await home.render(
            interaction,
            f"☯️ Bạn bắt đầu học thêm **{result['school_name']}**. Điểm Thượng Cấp và công sức luyện bắt đầu lại từ 0; "
            f"nguồn học về **tự luyện**. Các lưu phái đã thành thục vẫn giữ kỹ năng.",
        )


class NewSchoolPickView(_OwnerView):
    def __init__(self, home: SwordPathHomeView):
        super().__init__(home.owner, timeout=120)
        self.add_item(_NewSchoolSelect(home))
        self.add_item(_BackButton(home))


class _UserSelect(discord.ui.UserSelect):
    def __init__(self, home: SwordPathHomeView):
        self.home = home
        super().__init__(placeholder="Chọn người đi trước...", min_values=1, max_values=1, row=0)

    async def callback(self, interaction: discord.Interaction):
        home, author = self.home, self.values[0]
        if author.bot or author.id == home.owner.id:
            await interaction.response.send_message("❌ Hãy chọn một người chơi khác.", ephemeral=True)
            return
        rec = swp.get_record(home.bot, author.id, create=False)
        cs = rec and rec["classes"].get(home.class_key)
        stage = home._stage()
        w = swp._written(cs, stage) if cs else None      # giáo án đúng CẤP của người học
        if not w:
            await interaction.response.send_message(
                f"❌ **{author.display_name}** chưa đúc kết giáo án {_short_name(home.class_key)}.", ephemeral=True)
            return
        err = swp.check_learn(home.bot, home.owner.id, author.id, home.class_key)
        if err:
            await interaction.response.send_message(fail_text(err), ephemeral=True)
            return
        fee_txt = goll.format_goll(swp.learn_fee(home.bot, author.id, home.class_key, stage))
        await home.render(interaction, f"🤝 Đã gửi lời xin học tới **{author.display_name}** — chờ họ đồng ý. "
                                       f"Học phí **{fee_txt}** chỉ bị trừ khi họ đồng ý.")
        view = ConsentView(home, author)
        view.message = await interaction.followup.send(
            content=(f"{author.mention}, **{home.owner.display_name}** muốn học theo giáo án "
                     f"**{_short_name(home.class_key)}** của bạn (độ chín {round(w['depth'] * 100)}%). Học phí **{fee_txt}** sẽ chuyển vào ví bạn. "
                     f"Bạn có đồng ý truyền lại không?"),
            view=view, wait=True,
            allowed_mentions=discord.AllowedMentions(users=[author]),
        )


class UserPickView(_OwnerView):
    def __init__(self, home: SwordPathHomeView):
        super().__init__(home.owner, timeout=120)
        self.add_item(_UserSelect(home))
        self.add_item(_BackButton(home))


class _PendingSelect(discord.ui.Select):
    def __init__(self, parent: "PendingPromotionView"):
        self.parent = parent
        super().__init__(
            placeholder="Chọn người đang chờ duyệt...", row=0,
            options=[
                discord.SelectOption(
                    label=_user_label(parent.home.bot, parent.guild, uid)[:100], value=str(uid),
                    description=(_short_name(ck) if ck else "Chờ duyệt Siêu Cấp")[:100])
                for uid, ck in parent.entries
            ],
        )

    async def callback(self, interaction: discord.Interaction):
        self.parent.selected = int(self.values[0])
        for opt in self.options:
            opt.default = (opt.value == self.values[0])
        await interaction.response.edit_message(view=self.parent)


# 💥 PHÁ KHUÔN — 3 embed xác nhận. LỜI CẢNH BÁO LÀ VĂN PHONG TRONG TRUYỆN: hiện KHÔNG có hình phạt cơ chế nào đi kèm
# (không trừ XP/mất đồ). Nếu sau này muốn rủi ro THẬT, thêm ở sword_autotrain/core rồi sửa lại lời cho khớp.
_PHA_KHUON_STEPS = (
    ("⚠️ Phá Khuôn (1/3) — Rời lối mòn",
     "Phá Khuôn là bỏ cách luyện an toàn mà ai cũng theo. Từ nay kiếm của bạn không còn bám sát giáo án chuẩn từng buổi.\n\n"
     "Không ai chỉ đường. Tiến bộ có thể đến theo cách chưa ai từng đi — hoặc không đến.\n\n"
     "**Bạn có chắc muốn đặt chân lên con đường này?**"),
    ("🔥 Phá Khuôn (2/3) — Không có thầy sửa sai",
     "Những người từng bước vào đây có kẻ gãy kiếm, có kẻ mất nhiều năm. Mọi buổi luyện đều do một mình bạn gánh; "
     "sai lầm sẽ không có ai uốn nắn.\n\n"
     "Bot sẽ tự luyện thay bạn mỗi khi hết cooldown. Đói và Khát vẫn bào mòn bạn như thường — thiếu ăn uống thì tự luyện sẽ tạm nghỉ.\n\n"
     "**Bạn vẫn muốn tiếp tục?**"),
    ("💀 Phá Khuôn (3/3) — Lần xác nhận cuối",
     "Khi đã nhìn thấy giáo án chỉ là một cái khuôn, bạn sẽ không thể coi nó là chân lý nữa. Đây là bước đi có chủ đích, "
     "không phải một cú bấm thử.\n\n"
     "Bạn vẫn có thể bấm **Tắt Tự Luyện** bất cứ lúc nào để dừng.\n\n"
     "**Bấm xác nhận để bắt đầu Phá Khuôn.**"),
)


def _pha_khuon_embed(class_key: str, step: int) -> discord.Embed:
    title, text = _PHA_KHUON_STEPS[max(1, min(3, step)) - 1]
    embed = discord.Embed(title=title, description=text, color=discord.Color.dark_red())
    embed.set_footer(text=f"Kiếm Đạo · {_short_name(class_key)} · Xác nhận {step}/3")
    return embed


class PhaKhuonConfirmView(_OwnerView):
    _LABELS = ("Tôi hiểu — tiếp tục (1/3)", "Tôi vẫn muốn — tiếp tục (2/3)", "Phá Khuôn! (3/3)")

    def __init__(self, home: "SwordPathHomeView", step: int = 1):
        super().__init__(home.owner, timeout=120)
        self.home, self.step = home, step
        go = discord.ui.Button(label=self._LABELS[step - 1], emoji="💥", row=0,
                               style=discord.ButtonStyle.danger if step == 3 else discord.ButtonStyle.primary)
        go.callback = self._on_go
        self.add_item(go)
        cancel = discord.ui.Button(label="Thôi, quay lại", emoji="⬅️", style=discord.ButtonStyle.secondary, row=0)
        cancel.callback = self._on_cancel
        self.add_item(cancel)

    async def _on_go(self, interaction: discord.Interaction):
        home = self.home
        if self.step < 3:
            await interaction.response.edit_message(embed=_pha_khuon_embed(home.class_key, self.step + 1),
                                                    view=PhaKhuonConfirmView(home, self.step + 1))
            return
        if home.bot.get_cog("SwordAutoTrain") is None:
            await home.render(interaction, "❌ Tính năng tự luyện chưa được nạp trên bot này (cog `sword_autotrain`).")
            return
        from cogs import sword_autotrain as sat   # import trễ: tránh vòng import với cog này
        ok, note = sat.enable_autotrain(home.bot, home.owner.id, home.class_key, interaction.channel_id, "phakhuon")
        await home.render(interaction, ("💥 **Bạn đã Phá Khuôn.** " + note) if ok else note)

    async def _on_cancel(self, interaction: discord.Interaction):
        await self.home.render(interaction, "Bạn chùn bước và quay lại lối cũ. Chưa có gì thay đổi.")


class PendingPromotionView(_OwnerView):
    """Người duyệt chọn 1 ứng viên rồi Duyệt / Từ chối (core/sword_path.py kiểm tra tư cách người duyệt)."""

    def __init__(self, home: SwordPathHomeView, entries: list[tuple[int, str | None]],
                 guild: discord.Guild | None):
        super().__init__(home.owner, timeout=120)
        self.home = home
        self.entries = entries
        self.guild = guild
        self.selected: int | None = None
        self.add_item(_PendingSelect(self))
        self.add_item(_BackButton(home))

    async def _decide(self, interaction: discord.Interaction, approve: bool):
        if self.selected is None:
            await interaction.response.send_message("❌ Hãy chọn một người trước.", ephemeral=True)
            return
        h = self.home
        cand_id = self.selected
        class_key = dict(self.entries).get(cand_id)
        fn = swp.approve_special_promotion if approve else swp.reject_special_promotion
        res = fn(h.bot, h.owner.id, cand_id, class_key=class_key)
        if not res.get("ok"):
            r = res.get("reason", "")
            await interaction.response.send_message(f"❌ {_APPROVE_TEXT.get(r, _REASON_TEXT.get(r, r))}", ephemeral=True)
            return
        name = _user_label(h.bot, self.guild, cand_id)
        try:
            if approve:
                await h.render(interaction, f"✅ Bạn đã duyệt đặc cách Siêu Cấp cho **{name}**.")
            else:
                await h.render(interaction, f"✖️ Bạn đã từ chối **{name}** — mọi trận thắng của họ bị xoá.")
        finally:
            save_state(h.bot)
        if approve:
            await _announce_promotion(
                interaction,
                f"🌟 <@{cand_id}> được **{h.owner.display_name}** duyệt đặc cách bước vào **Siêu Cấp**!",
                _promotion_frames(h.bot, cand_id, res.get("class_key") or class_key), cand_id)

    @discord.ui.button(label="Duyệt", emoji="✅", style=discord.ButtonStyle.success, row=1)
    async def btn_approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._decide(interaction, True)

    @discord.ui.button(label="Từ chối", emoji="✖️", style=discord.ButtonStyle.danger, row=1)
    async def btn_reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._decide(interaction, False)


class ConsentView(discord.ui.View):
    """Người đi trước phải tự bấm Đồng ý — học trò không thể tự lấy giáo án của người khác."""

    def __init__(self, home: SwordPathHomeView, author: discord.abc.User):
        super().__init__(timeout=180)
        self.home = home
        self.author = author
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("❌ Chỉ người được xin mới quyết định được.", ephemeral=True)
            return False
        return True

    async def _finish(self, interaction: discord.Interaction, text: str):
        for child in self.children:
            child.disabled = True
        self.stop()
        await interaction.response.edit_message(content=text, view=self)

    @discord.ui.button(label="Đồng ý", emoji="✅", style=discord.ButtonStyle.success)
    async def btn_accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        h = self.home
        res = swp.learn_from_player(h.bot, h.owner.id, self.author.id, h.class_key)
        if not res["ok"]:
            await self._finish(interaction, f"Không truyền được: {fail_text(res)}")
            return
        try:
            await self._finish(
                interaction,
                f"✅ **{self.author.display_name}** đã truyền lại giáo án **{_short_name(h.class_key)}** cho "
                f"{h.owner.mention} (học phí **{goll.format_goll(res.get('fee', 0))}** đã chuyển cho thầy). "
                f"Bấm 🔄 Làm Mới trong Kiếm Đạo để thấy lối luyện mới.")
        finally:
            save_state(h.bot)

    @discord.ui.button(label="Từ chối", emoji="✖️", style=discord.ButtonStyle.danger)
    async def btn_decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finish(interaction, f"✖️ **{self.author.display_name}** đã từ chối truyền giáo án.")

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(content="⌛ Lời xin học đã hết hạn.", view=self)
            except discord.HTTPException:
                pass


# ---------------------------------------------------------------- ĐIỂM VÀO (Hồn Thư gọi)
async def open_sword_path(interaction: discord.Interaction, bot, owner: discord.abc.User,
                          return_view: discord.ui.View, return_embed: discord.Embed) -> None:
    """Thay message Hồn Thư hiện tại bằng trang Kiếm Đạo. Lần đầu mở sẽ roll Thiên Phú +
    Kiểu Học (cố định về sau) và lưu ngay."""
    is_new = owner.id not in (getattr(bot, "player_sword_path", None) or {})
    swp.get_record(bot, owner.id)
    view = SwordPathHomeView(bot, owner, _default_class(bot, owner.id), return_view, return_embed)
    try:
        # defer NGAY (hạn 3s) rồi mới tính giáo án + dựng embed -> không còn 10062 Unknown interaction
        await interaction.response.defer()
        await _warm_plan(owner, swp.get_record(bot, owner.id, create=False))
        embed = build_sword_embed(bot, owner, view.class_key)
        await interaction.edit_original_response(embed=embed, view=view)
        view.message = interaction.message
    finally:
        if is_new:
            save_state(bot)