"""cogs/magic_autotrain.py — TỰ LUYỆN MA THUẬT mỗi buổi (song song cogs/sword_autotrain.py).

Luật (giữ đúng tinh thần auto của kiếm đạo):
  - Đi cùng đường với nút Luyện Tập: core.magic_path.try_train (cùng cooldown) + trừ Đói/Khát -> KHÔNG nhanh hơn bấm tay.
  - Bỏ qua (không tắt) khi đang combat / có BabelRun ở kênh đã bật / cooldown / đang Đói-Khát nguy hiểm.
  - Tự DỪNG + báo khi tới "cửa" cần người chơi: Ma Thuật Sơ Cấp viên mãn (Cấp 2 chưa mở), thiếu công thức tự luyện.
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


def pause_reason(res: dict) -> str | None:
    """Kết quả 1 buổi -> lý do phải DỪNG chờ người chơi (None = cứ luyện tiếp). Hàm thuần."""
    if res.get("s1_complete_now") or res.get("s1_complete"):
        return "🌟 Ma Thuật Sơ Cấp đã viên mãn — các hình thái cao hơn chưa mở, không còn gì để tự luyện thêm."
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


def phep_effort(rec: dict, ck: str) -> dict | None:
    """Kiểu `phep`: còn thiếu phép nền tảng -> nghiêng công sức sang Ngâm Xướng + Hình Dung; đủ rồi -> hướng chuẩn."""
    ideal = mpc.standard_effort(ck)
    if ideal is None:
        return None
    if len(mpc.known_spells(rec)) >= mp.S1_MIN_SPELLS_CAST:
        return ideal
    tilt = {"xuong_chu": 0.5, "hinh_dung": 0.5}
    mix = {k: (1 - PHEP_TILT) * ideal.get(k, 0.0) + PHEP_TILT * tilt.get(k, 0.0) for k in mp.PILLARS}
    return mpc.clean_effort(mix)


def style_effort(rec: dict, cs: dict, ck: str, style: str) -> dict | None:
    if style == "chuan":
        return mpc.standard_effort(ck)
    if style == "phep":
        return phep_effort(rec, ck)
    return mpc.clean_effort(cs.get("last_self_effort"))


def enable_autotrain(bot, uid: int, ck: str, channel_id: int, style: str | None = None) -> tuple[bool, str]:
    """Bật tự luyện cho 1 lớp vũ khí phép (dùng chung cho lệnh và nút trong Hồn Thư). Đồng bộ, KHÔNG gửi tin."""
    rec = mpc.get_record(bot, uid, create=False)
    cs = ((rec or {}).get("classes") or {}).get(ck)
    if not cs:
        return False, "❌ Bạn chưa bắt đầu luyện lớp vũ khí phép này."
    src = cs.get("source") or {"kind": "self"}
    if style is None:
        style = "chuan" if src.get("kind", "self") == "self" else "lap"
    if style not in STYLES:
        return False, "❌ Kiểu tự luyện không hợp lệ (lap / chuan / phep)."
    if mpc.stage1_done(rec, cs) or cs.get("s1_complete"):
        return False, "🌟 Ma Thuật Sơ Cấp ở lớp này đã viên mãn — không còn gì để tự luyện."
    if style == "lap" and src.get("kind", "self") == "self" and mpc.clean_effort(cs.get("last_self_effort")) is None:
        return False, ("❓ Chưa có công thức tự luyện — hãy luyện tay một buổi (chọn trụ cột) rồi bật lại, "
                       "hoặc dùng kiểu `chuan` / `phep`.")
    cs["autotrain"] = {"channel": int(channel_id), "style": style, "runs": 0, "gained": 0.0, "msg": None}
    save_state(bot)
    how = {"lap": "lặp lại cách luyện lần trước của bạn", "chuan": "theo hướng chuẩn của lớp vũ khí",
           "phep": "nghiêng về Ngâm Xướng + Hình Dung cho đủ phép nền tảng"}[style]
    return True, (f"▶️ Bật tự luyện **{_short(ck)}**: mỗi khi hết cooldown tôi luyện {how}. "
                  "Sẽ tự dừng và báo khi Ma Thuật Sơ Cấp viên mãn.")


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
        src = cs.get("source") or {"kind": "self"}
        effort = None
        if src.get("kind", "self") == "self":
            effort = style_effort(rec, cs, ck, style)
            if effort is None:
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện **{name}** đã dừng: chưa có công thức hợp lệ. "
                                         "Hãy luyện tay một buổi (chọn trụ cột) rồi bật lại.")
                return False

        res = mpc.try_train(bot, uid, ck, effort=effort)
        if not res["ok"]:
            if res["reason"] == "cooldown":
                return False
            cs["autotrain"] = None
            save_state(bot)
            from cogs.magic_path import _REASON_TEXT
            await self._notify(auto, f"⏹️ Tự luyện **{name}** đã dừng: {_REASON_TEXT.get(res['reason'], res['reason'])}")
            return False

        auto["runs"] = int(auto.get("runs") or 0) + 1
        auto["gained"] = float(auto.get("gained") or 0.0) + float(res.get("gained") or 0.0)
        why = pause_reason(res)
        if why:
            cs["autotrain"] = None
        save_state(bot)

        info = mpc.analyze(bot, uid, ck)
        try:
            frames = story.build_train_story(class_name=name, res=res, verdict=info.get("verdict"), hint=info.get("hint"))
        except Exception:
            log.exception("[magic_autotrain] không dựng được khung luyện uid=%s class=%s", uid, ck)
            frames = [{"title": f"🤖 {name} tự luyện", "description": f"▲ +{res['gained']:.1f}", "footer": None}]
        how = {"chuan": "giáo án chuẩn", "phep": "dồn cho đủ phép"}.get(style, "lặp công thức")
        footer = None if why else f"🤖 Tự luyện ({how}) · buổi {auto['runs']} (+{auto['gained']:.0f}) · tắt: !mathuat_auto off {ck}"
        try:
            await self._play_story(auto, frames, footer)
        except discord.HTTPException:
            log.warning("[magic_autotrain] phát khung luyện lỗi", exc_info=True)

        # Cột mốc: tin riêng có ping (không bị buổi sau ghi đè)
        for k in res.get("spells_cast_now") or ():
            await self._notify(auto, f"<@{uid}> ✨ Qua **{auto['runs']}** buổi tự luyện **{name}**, bạn đã niệm được **{mp.S1_SPELLS[k]['name']}**.")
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
        await self._send_image((uid, ck), auto, (cs.get("source") or {}).get("kind"), res.get("mode"))
        return True


async def setup(bot: commands.Bot):
    await bot.add_cog(MagicAutoTrain(bot))
