"""cogs/magic_autotrain.py — TỰ LUYỆN MA THUẬT mỗi buổi (song song cogs/sword_autotrain.py).

CẤP: tự động theo tiến trình — Cấp 1 (Sơ Cấp) cho tới khi viên mãn + niệm được mọi phép Sơ Cấp, rồi TỰ chuyển sang Cấp 2
(Trung Cấp, try_train(..., stage=2)) và dừng khi Cấp 2 viên mãn. Cấp 2 cần nguồn học dạy được Cấp 2 (thầy max_stage >= 2).
Luật (giữ đúng tinh thần auto của kiếm đạo):
  - Đi cùng đường với nút Luyện Tập: core.magic_path.try_train (cùng cooldown) + trừ Đói/Khát -> KHÔNG nhanh hơn bấm tay.
  - Bỏ qua (không tắt) khi đang combat / có BabelRun ở kênh đã bật / cooldown / đang Đói-Khát nguy hiểm.
  - Tự DỪNG + báo khi tới "cửa" cần người chơi: Ma Thuật Trung Cấp viên mãn (Cấp 3 chưa mở), thiếu công thức tự luyện, nguồn học chưa dạy được Cấp 2.
  - Sự kiện cột mốc (phép đầu tiên, tặng gậy/bù gậy) gửi thêm 1 tin RIÊNG có ping vì khung luyện bị buổi sau ghi đè.
Kiểu luyện:
  lap   (mặc định) = lặp công thức tự luyện + phép tập trung lần trước (thầy/giáo án thì tự rải theo emphasis của họ).
  chuan            = tự luyện đúng hướng chuẩn của lớp vũ khí phép (SCHOOL_IDEAL).
  phep             = nghiêng về Ngâm Xướng + Hình Dung tới khi đủ S1_MIN_SPELLS_CAST phép, xong thì về chuan.
Bật/tắt:  !mathuat_auto on|off [lap|chuan|phep] [lớp: staff|wand|grimoire]   (cũng là slash command)
"""
from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands, tasks

from cogs import personal_skills as ps
from core import hunger
from core import magic_path as mpc
from core.storage import save_state
from data import magic_path as mp
from data import magic_train_story as story

log = logging.getLogger(__name__)

TICK_SECONDS = 2
COLOR_FALLBACK = 0x6A4C93
PHEP_TILT = 0.5        # kiểu `phep`: 50% công sức nghiêng về Ngâm Xướng + Hình Dung
STYLES = ("lap", "chuan", "phep")


def _short(ck: str) -> str:
    from cogs.magic_path import short_name
    return short_name(ck)


def unlearned_spells(bot, uid: int, rec: dict | None = None) -> list[str]:
    """Phép Sơ Cấp CÒN luyện được mà CHƯA niệm được: không bị khoá khác hệ, tiến độ < SPELL_CAST_AT.
    Danh sách phép (mp.S1_SPELLS) có thể thêm sau khi người chơi đã đủ XP Cấp 1, nên "viên mãn" chưa có nghĩa là hết phép."""
    rec = rec if rec is not None else (mpc.get_record(bot, uid, create=False) or {})
    return [k for k in mp.S1_SPELL_KEYS
            if not mpc.spell_locked(bot, uid, k) and mpc.spell_progress(rec, k) < mp.SPELL_CAST_AT]


def unlearned_spells2(bot, uid: int, rec: dict | None = None) -> list[str]:
    """Phép Trung Cấp CÒN luyện được (phép nền đủ mốc, không khoá khác hệ) mà CHƯA niệm được (tiến độ < SPELL2_CAST_AT)."""
    rec = rec if rec is not None else (mpc.get_record(bot, uid, create=False) or {})
    return [k for k in mpc.available_spells2(bot, uid, rec) if mpc.spell_progress2(rec, k) < mp.SPELL2_CAST_AT]


def stage_of(bot, uid: int, rec: dict | None = None, cs: dict | None = None) -> int:
    """Cấp đang tự luyện: 2 khi Cấp 1 ĐÃ viên mãn (cờ s1_complete) VÀ niệm được mọi phép Sơ Cấp; ngược lại 1.
    (Phép Sơ Cấp mới thêm sau này -> quay về luyện Cấp 1 cho tới khi niệm được hết, như trước.)"""
    rec = rec if rec is not None else (mpc.get_record(bot, uid, create=False) or {})
    cs = cs if cs is not None else {}
    return 2 if cs.get("s1_complete") and not unlearned_spells(bot, uid, rec) else 1


S2_DONE_TEXT = "🌟 Ma Thuật Trung Cấp đã viên mãn — các hình thái cao hơn chưa mở, không còn gì để tự luyện thêm."
# Lý do try_train từ chối mà cogs/magic_path._REASON_TEXT có thể chưa có chữ (Cấp 2) -> chữ dự phòng dễ hiểu.
EXTRA_REASON_TEXT = {
    "teacher_stage": "Nguồn học hiện tại chưa dạy được Cấp 2 — hãy đổi **Nguồn Học** (thầy/giáo án Cấp 2 hoặc tự luyện) rồi bật lại.",
    "spell_prereq": "Chưa có phép Trung Cấp nào luyện được — cần niệm được phép Sơ Cấp cùng hệ làm nền.",
    "s1_incomplete": "Cần hoàn tất Ma Thuật Sơ Cấp trước khi luyện Trung Cấp.",
}


def pause_reason(res: dict, remaining: int = 0) -> str | None:
    """Kết quả 1 buổi -> lý do phải DỪNG chờ người chơi (None = cứ luyện tiếp). Hàm thuần.
    Cấp 1 viên mãn KHÔNG còn dừng: buổi sau tự chuyển sang Cấp 2 (stage_of). Chỉ dừng khi Cấp 2 viên mãn."""
    if int(res.get("stage") or 1) >= 2 and (res.get("s2_complete_now") or res.get("s2_complete")):
        return S2_DONE_TEXT
    return None


def hunger_block(h: float, t: float) -> str | None:
    """Đói/Khát hiện tại -> lý do NÊN NGHỈ (None = luyện được). Chỉ luyện nếu SAU buổi tệ nhất vẫn >= CRITICAL_THRESHOLD."""
    need_h = hunger.CRITICAL_THRESHOLD + max(hunger.TRAIN_HUNGER_DRAIN.values())
    need_t = hunger.CRITICAL_THRESHOLD + max(hunger.TRAIN_THIRST_DRAIN.values())
    low = []
    if h < need_h:
        low.append(f"🍗 Đói còn {h:.0f}%")
    if t < need_t:
        low.append(f"💧 Khát còn {t:.0f}%")
    return " · ".join(low) or None


def phep_effort(rec: dict, ck: str, stage: int = 1) -> dict | None:
    """Kiểu `phep`: còn thiếu phép nền tảng -> nghiêng công sức sang Ngâm Xướng + Hình Dung; đủ rồi -> hướng chuẩn."""
    ideal = mpc.standard_effort(ck)
    if ideal is None:
        return None
    enough = (len(mpc.known_spells2(rec)) >= mp.S2_MIN_SPELLS_CAST if stage >= 2
              else len(mpc.known_spells(rec)) >= mp.S1_MIN_SPELLS_CAST)
    if enough:
        return ideal
    tilt = {"xuong_chu": 0.5, "hinh_dung": 0.5}
    mix = {k: (1 - PHEP_TILT) * ideal.get(k, 0.0) + PHEP_TILT * tilt.get(k, 0.0) for k in mp.PILLARS}
    return mpc.clean_effort(mix)


def style_effort(rec: dict, cs: dict, ck: str, style: str, stage: int = 1) -> dict | None:
    if style == "chuan":
        return mpc.standard_effort(ck)
    if style == "phep":
        return phep_effort(rec, ck, stage)
    return mpc.clean_effort(cs.get("last_self_effort"))


def enable_autotrain(bot, uid: int, ck: str, channel_id: int, style: str | None = None,
                     focus: str | None = None) -> tuple[bool, str]:
    """Bật tự luyện cho 1 lớp vũ khí phép (dùng chung cho lệnh và nút trong Hồn Thư). Đồng bộ, KHÔNG gửi tin."""
    rec = mpc.get_record(bot, uid, create=False)
    cs = ((rec or {}).get("classes") or {}).get(ck)
    if not cs:
        return False, "❌ Bạn chưa bắt đầu luyện lớp vũ khí phép này."
    stage = stage_of(bot, uid, rec, cs)
    src = mpc.source_of(cs, stage) or {"kind": "self"}   # mỗi Cấp có nguồn học riêng
    if style is None:
        style = "chuan" if src.get("kind", "self") == "self" else "lap"
    if style not in STYLES:
        return False, "❌ Kiểu tự luyện không hợp lệ (lap / chuan / phep)."
    if stage >= 2:
        mpc.refresh_s2_complete(bot, uid, rec)   # cờ viên mãn cũ (luật 3 phép) -> gỡ nếu còn phép chưa niệm được
        if cs.get("s2_complete"):
            return False, S2_DONE_TEXT.replace("không còn gì để tự luyện thêm", "không còn gì để tự luyện")
        t = mp.TEACHERS.get(src.get("key")) if src.get("kind") == "npc" else None
        if (src.get("kind") == "npc" and int((t or {}).get("max_stage", 1)) < 2) or \
                (src.get("kind") == "player" and int((src.get("plan") or {}).get("stage", 1)) < 2):
            return False, "❌ " + EXTRA_REASON_TEXT["teacher_stage"]
    if style == "lap" and src.get("kind", "self") == "self" and mpc.clean_effort(cs.get("last_self_effort")) is None:
        return False, ("❓ Chưa có công thức tự luyện — hãy luyện tay một buổi (chọn trụ cột) rồi bật lại, "
                       "hoặc dùng kiểu `chuan` / `phep`.")
    focus = focus if focus in (mp.S2_SPELLS if stage >= 2 else mp.S1_SPELLS) else None   # phép tập trung đã chọn trong panel (None = tự chọn)
    cs["autotrain"] = {"channel": int(channel_id), "style": style, "runs": 0, "gained": 0.0, "msg": None, "focus": focus}
    save_state(bot)
    how = {"lap": "lặp lại cách luyện lần trước của bạn", "chuan": "theo hướng chuẩn của lớp vũ khí",
           "phep": "nghiêng về Ngâm Xướng + Hình Dung cho đủ phép nền tảng"}[style]
    fnote = f" Phép tập trung: **{(mp.S2_SPELLS if stage >= 2 else mp.S1_SPELLS)[focus]['name']}** (tới khi niệm được)." if focus else ""
    tier = "Trung Cấp (Cấp 2)" if stage >= 2 else "Sơ Cấp (Cấp 1)"
    return True, (f"▶️ Bật tự luyện **{_short(ck)}** — Ma Thuật {tier}: mỗi khi hết cooldown tôi luyện {how}.{fnote} "
                  "Cấp 1 viên mãn tôi tự chuyển sang Cấp 2; sẽ tự dừng và báo khi Ma Thuật Trung Cấp viên mãn.")


def disable_autotrain(bot, uid: int, ck: str) -> bool:
    rec = mpc.get_record(bot, uid, create=False)
    cs = ((rec or {}).get("classes") or {}).get(ck)
    was_on = bool(cs and cs.get("autotrain"))
    if cs is not None:
        cs["autotrain"] = None
        save_state(bot)
    return was_on


class MagicAutoTrain(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._busy: set[tuple[int, str]] = set()
        self._tasks: set[asyncio.Task] = set()
        self._img: dict[tuple[int, str], discord.Message] = {}

    async def cog_load(self) -> None:
        self._loop.start()

    async def cog_unload(self) -> None:
        self._loop.cancel()
        for t in list(self._tasks):
            t.cancel()

    # ---- bật / tắt ------------------------------------------------------
    @commands.hybrid_command(name="mathuat_auto", description="Bật/tắt tự luyện ma thuật (lặp lại cách luyện lần trước của bạn)")
    async def mathuat_auto(self, ctx: commands.Context, mode: str = "on", style: str = "lap", class_key: str | None = None):
        uid, bot = ctx.author.id, self.bot
        if class_key is None and style.lower() not in STYLES:
            class_key, style = style, "lap"      # `off wand` -> đó là lớp vũ khí.
        if mode.lower() in mp.MAGIC_PATH_CLASSES and class_key is None:
            class_key, mode = mode, "on"         # `!mathuat_auto wand` -> bật cho lớp wand (không phải mode lạ).
        elif mode.lower() in STYLES and class_key is None:
            mode, style = "on", mode             # `!mathuat_auto chuan` -> bật kiểu chuan.
        ck = (class_key or mpc.default_class(bot, uid)).lower()
        if ck not in mp.MAGIC_PATH_CLASSES:
            return await ctx.send("❌ Lớp vũ khí phép hợp lệ: " + ", ".join(sorted(mp.MAGIC_PATH_CLASSES)))
        if mode.lower() in ("off", "tat", "tắt"):
            disable_autotrain(bot, uid, ck)
            return await ctx.send(f"⏹️ Đã tắt tự luyện **{_short(ck)}**.")
        mpc.start_class(bot, uid, ck)
        _ok, msg = enable_autotrain(bot, uid, ck, ctx.channel.id, style.lower())
        await ctx.send(msg)

    # ---- vòng nền -------------------------------------------------------
    @tasks.loop(seconds=TICK_SECONDS)
    async def _loop(self):
        store = mpc._store(self.bot)
        for uid, rec in list(store.items()):
            for ck, cs in list((rec.get("classes") or {}).items()):
                if not cs.get("autotrain"):
                    continue
                key = (int(uid), ck)
                if key in self._busy or mpc.cooldown_remaining(self.bot, key[0], ck) > 0:
                    continue
                self._busy.add(key)
                t = asyncio.create_task(self._session(key))
                self._tasks.add(t)
                t.add_done_callback(self._tasks.discard)

    @_loop.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()

    async def _session(self, key: tuple[int, str]) -> None:
        try:
            await self._run_one(*key)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("[magic_autotrain] lỗi khi tự luyện uid=%s class=%s", *key)
        finally:
            self._busy.discard(key)

    # ---- gửi / sửa tin --------------------------------------------------
    def _channel(self, auto: dict):
        return self.bot.get_channel(int(auto.get("channel") or 0))

    async def _notify(self, auto: dict, text: str) -> None:
        ch = self._channel(auto)
        if ch:
            try:
                await ch.send(text[:1900], allowed_mentions=discord.AllowedMentions(users=True))
            except discord.HTTPException:
                log.warning("[magic_autotrain] không gửi được thông báo", exc_info=True)

    async def _show(self, auto: dict, embed: discord.Embed) -> None:
        ch = self._channel(auto)
        if not ch:
            return
        mid = auto.get("msg")
        if mid:
            try:
                await ch.get_partial_message(int(mid)).edit(content=None, embed=embed)
                return
            except discord.HTTPException:
                auto["msg"] = None
        try:
            m = await ch.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            auto["msg"] = m.id
        except discord.HTTPException:
            log.warning("[magic_autotrain] không gửi được khung luyện", exc_info=True)

    async def _play_story(self, auto: dict, frames: list[dict], footer: str | None) -> None:
        try:
            from config import COLOR_EQUIP as color
        except Exception:
            color = COLOR_FALLBACK
        for i, f in enumerate(frames):
            if i:
                await asyncio.sleep(story.FRAME_DELAY_SECONDS)
            emb = discord.Embed(title=f["title"], description=f["description"], color=color)
            if i == len(frames) - 1 and footer:
                emb.set_footer(text=footer)
            await self._show(auto, emb)

    async def _send_image(self, key: tuple[int, str], auto: dict, kind, mode) -> None:
        prev = self._img.pop(key, None)
        if prev is not None:
            try:
                await prev.delete()
            except discord.HTTPException:
                pass
        img, ch = mp.pick_train_image(kind, mode), self._channel(auto)
        if not img or not ch:
            return
        try:
            m = await ch.send(content=img, allowed_mentions=discord.AllowedMentions.none())
            await m.delete(delay=mp.TRAIN_IMAGE_SECONDS)
            self._img[key] = m
        except discord.HTTPException:
            pass

    # ---- 1 buổi ---------------------------------------------------------
    async def _run_one(self, uid: int, ck: str) -> bool:
        bot = self.bot
        rec = mpc.get_record(bot, uid, create=False) or {}
        cs = (rec.get("classes") or {}).get(ck) or {}
        auto = cs.get("autotrain")
        if not auto:
            return False
        if uid in ps._active_set(bot):
            return False
        if ps._active_babel_run(bot, int(auto.get("channel") or 0)):
            return False
        if mpc.cooldown_remaining(bot, uid, ck) > 0:
            return False
        name = _short(ck)

        h_now, t_now = hunger.get_state(bot, uid)
        low = hunger_block(h_now, t_now)
        if low:
            if not auto.get("resting"):
                auto["resting"] = True
                auto["msg"] = None
                save_state(bot)
                await self._notify(auto, f"<@{uid}> ⏸️ Tự luyện **{name}** tạm nghỉ: {low}. Ăn uống xong tôi tự luyện tiếp.")
            return False
        if auto.get("resting"):
            auto["resting"] = False
            auto["msg"] = None

        style = auto.get("style") or "lap"
        stage = stage_of(bot, uid, rec, cs)
        src = mpc.source_of(cs, stage) or {"kind": "self"}
        effort = None
        if src.get("kind", "self") == "self":
            effort = style_effort(rec, cs, ck, style, stage)
            if effort is None:
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện **{name}** đã dừng: chưa có công thức hợp lệ. "
                                         "Hãy luyện tay một buổi (chọn trụ cột) rồi bật lại.")
                return False

        # Phép tập trung người chơi đã chọn: giữ tới khi niệm được rồi để core tự chuyển sang phép kế (như luyện tay).
        focus = auto.get("focus")
        if stage >= 2:
            # Cấp 2: phép tập trung phải là phép Trung Cấp còn luyện được; không có -> để core tự chọn (next_focus2).
            if focus not in mp.S2_SPELLS or mpc.spell_progress2(rec, focus) >= mp.SPELL2_CAST_AT:
                focus = None
        else:
            if focus not in mp.S1_SPELLS or mpc.spell_progress(rec, focus) >= mp.SPELL_CAST_AT:
                focus = None
            if focus is None and cs.get("s1_complete"):
                # Cấp 1 đã viên mãn nhưng còn phép chưa niệm được (danh sách phép có thể thêm sau): ưu tiên các phép đó
                # thay vì để core nâng phép đã niệm được lên 100% trước. Giữ phép đang tập tới khi niệm được.
                todo = unlearned_spells(bot, uid, rec)
                if todo:
                    lf = cs.get("last_focus")
                    focus = lf if lf in todo else max(
                        todo, key=lambda k: (mpc.affinity_mult(bot, uid, k), mpc.spell_progress(rec, k)))
        res = mpc.try_train(bot, uid, ck, effort=effort, focus=focus, stage=stage)
        if not res["ok"]:
            if res["reason"] == "cooldown":
                return False
            if res["reason"] == "not_enough_mana":   # nghỉ chờ Mana hồi, KHÔNG tắt tự luyện (báo 1 lần)
                if not auto.get("resting_mana"):
                    auto["resting_mana"] = True
                    auto["msg"] = None
                    save_state(bot)
                    await self._notify(auto, f"<@{uid}> ⏸️ Tự luyện **{name}** tạm nghỉ: không đủ Mana "
                                             f"(cần {res.get('cost')}, còn {res.get('mana_now')}). Mana hồi xong tôi tự luyện tiếp.")
                return False
            cs["autotrain"] = None
            save_state(bot)
            from cogs.magic_path import _REASON_TEXT
            why_stop = _REASON_TEXT.get(res["reason"]) or EXTRA_REASON_TEXT.get(res["reason"]) or res["reason"]
            await self._notify(auto, f"<@{uid}> ⏹️ Tự luyện **{name}** đã dừng: {why_stop}")
            return False

        auto["resting_mana"] = False
        auto["runs"] = int(auto.get("runs") or 0) + 1
        auto["gained"] = float(auto.get("gained") or 0.0) + float(res.get("gained") or 0.0)
        why = pause_reason(res, len(unlearned_spells(bot, uid)))
        if why:
            cs["autotrain"] = None
        save_state(bot)

        info = mpc.analyze(bot, uid, ck, stage=stage)
        try:
            frames = story.build_train_story(class_name=name, res=res, verdict=info.get("verdict"), hint=info.get("hint"),
                                             stage=stage)
        except Exception:
            log.exception("[magic_autotrain] không dựng được khung luyện uid=%s class=%s", uid, ck)
            frames = [{"title": f"🤖 {name} tự luyện", "description": f"▲ +{res['gained']:.1f}", "footer": None}]
        how = {"chuan": "giáo án chuẩn", "phep": "dồn cho đủ phép"}.get(style, "lặp công thức")
        footer = None if why else f"🤖 Tự luyện Cấp {stage} ({how}) · buổi {auto['runs']} (+{auto['gained']:.0f}) · tắt: !mathuat_auto off {ck}"
        try:
            await self._play_story(auto, frames, footer)
        except discord.HTTPException:
            log.warning("[magic_autotrain] phát khung luyện lỗi", exc_info=True)

        # Cột mốc: tin riêng có ping (không bị buổi sau ghi đè)
        spell_tbl = mp.S2_SPELLS if stage >= 2 else mp.S1_SPELLS
        for k in res.get("spells_cast_now") or ():
            await self._notify(auto, f"<@{uid}> ✨ Qua **{auto['runs']}** buổi tự luyện **{name}**, bạn đã niệm được **{spell_tbl[k]['name']}**.")
        if stage < 2 and res.get("s1_complete_now") and not unlearned_spells(bot, uid):
            await self._notify(auto, f"<@{uid}> 🌟 Qua **{auto['runs']}** buổi tự luyện **{name}**, Ma Thuật Sơ Cấp đã viên mãn — "
                                     "buổi sau tôi tự luyện tiếp ở **Ma Thuật Trung Cấp (Cấp 2)**.")
        if res.get("leveled_up"):
            await self._notify(auto, f"<@{uid}> 🎉 Qua **{auto['runs']}** buổi tự luyện **{name}**, bạn đã lên **Level {res.get('level')}**!")
        ev = (res.get("staff") or {}).get("event")
        if ev == "ritual":
            await self._notify(auto, f"<@{uid}> 🪄 Thầy tự tay làm tặng bạn **Trượng Phép Nhỏ Đính Đá** để đánh dấu phép đầu tiên!")
        elif ev == "makeup":
            await self._notify(auto, f"<@{uid}> 🎂 Thầy chợt nhớ ra và bù cho bạn **Trượng Phép Nhỏ Đính Đá** — món quà muộn cho cột mốc đã bị bỏ quên.")

        if why:
            auto["msg"] = None
            await self._notify(auto, f"<@{uid}> ⏹️ Tự luyện **{name}** dừng sau **{auto['runs']}** buổi. {why}")
            return True
        save_state(bot)
        await self._send_image((uid, ck), auto, (mpc.source_of(cs, int(res.get("stage", 1))) or {}).get("kind"), res.get("mode"))
        return True


async def setup(bot: commands.Bot):
    await bot.add_cog(MagicAutoTrain(bot))