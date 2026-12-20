"""🌦️ Hệ Thời Tiết — UI + vòng lặp nền (logic ở core/weather.py, ảnh ở core/weather_image.py,
dữ liệu ở data/weather.py).

  • Bản tin DỰ BÁO: 06:00 / 12:00 / 19:00 (giờ VN) -> kênh WEATHER_FORECAST_CHANNEL_ID, embed + ảnh
    Pillow, ping role WEATHER_PING_ROLE_ID.
  • Thời tiết THẬT: mỗi lần đổi kiểu -> embed + GIF/ảnh ngẫu nhiên gửi vào các kênh ngoài trời
    (config.WEATHER_CHANNEL_IDS). Có thể lệch dự báo (~20%).
  • MẶC ĐỊNH TẮT cho mọi server — Admin gõ `!weather on` mới chạy.

Toàn bộ lệnh là PREFIX (không tốn slot Slash), gom trong group `!weather` (alias `!thoitiet`):
    !weather                     xem thời tiết hiện tại            (ai cũng dùng)
    !weather forecast            xem ảnh dự báo khung hiện tại      (ai cũng dùng, 30s/server)
    !weather types               danh sách kiểu thời tiết           (ai cũng dùng)
    !weather on | off            [Admin] bật/tắt cho server này
    !weather status              [Admin] kiểm tra cấu hình + kế hoạch hiện tại
    !weather force <kiểu> [phút] [Admin] ép thời tiết (tối đa tới hết khung hiện tại)
    !weather reroll              [Admin] sinh lại kế hoạch khung này + đăng lại bản tin
    !weather bulletin            [Admin] đăng lại bản tin dự báo hiện tại
    !weather gif_add <kiểu> <link>     [Owner Bot] thêm GIF
    !weather gif_remove <kiểu> <link>  [Owner Bot] xoá GIF
    !weather gif_list [kiểu]           [Owner Bot] xem GIF
"""
from __future__ import annotations

import asyncio
import io
import time

import discord
from discord.ext import commands, tasks

import config
from core import weather as wcore
from core.weather_image import render_forecast
from data import weather as wd


def _channel_ids() -> dict[str, int]:
    return getattr(config, "WEATHER_CHANNEL_IDS", None) or {}


def _forecast_channel_id() -> int:
    return int(getattr(config, "WEATHER_FORECAST_CHANNEL_ID", 0) or 0)


def _ping_role_id() -> int:
    return int(getattr(config, "WEATHER_PING_ROLE_ID", 0) or 0)


class WeatherCog(commands.Cog, name="Weather"):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._forecast_cd: dict[int, float] = {}
        wcore.load_state(bot)

    async def cog_load(self):
        self.tick.start()

    async def cog_unload(self):
        self.tick.cancel()
        wcore.save_state(self.bot)

    # ===========================================================
    # Vòng lặp nền
    # ===========================================================
    @tasks.loop(seconds=30)
    async def tick(self):
        dirty = False
        for guild in list(self.bot.guilds):
            gs = wcore.get_guild(self.bot, guild.id, create=False)
            if not gs or not gs.get("enabled"):
                continue
            try:
                if await self._process_guild(guild, gs):
                    dirty = True
            except Exception as e:  # 1 guild lỗi không được giết cả vòng lặp
                print(f"⚠️ [Weather] Lỗi xử lý guild {guild.id}: {e!r}")
        if dirty:
            wcore.save_state(self.bot)

    @tick.before_loop
    async def _before_tick(self):
        await self.bot.wait_until_ready()

    async def _process_guild(self, guild: discord.Guild, gs: dict) -> bool:
        """Đảm bảo plan đúng khung -> đăng bản tin nếu tới giờ -> báo thời tiết thật nếu vừa đổi.
        Trả về True nếu state đã đổi (cần lưu). Cờ trạng thái luôn đặt TRƯỚC khi await gửi tin
        để 2 luồng chạy đan xen (tick + lệnh) không bao giờ gửi trùng."""
        changed = False
        now = wcore.vn_now()
        slot_dt = wcore.current_slot_start(now)

        if not wcore.plan_is_current(gs, slot_dt):
            wcore.generate_plan(gs, slot_dt)
            changed = True

        if wcore.bulletin_due(gs, now, slot_dt):
            gs["last_bulletin"] = wcore.slot_id(slot_dt)
            changed = True
            await self._post_bulletin(guild, gs)

        seg = wcore.current_segment(gs, now)
        if seg and not seg.get("announced"):
            seg["announced"] = True
            changed = True
            # Đoạn tiếp nối cùng kiểu thời tiết đang diễn ra thì không báo lại (trừ khi bị ép).
            if seg.get("forced") or seg["weather"] != gs.get("last_announced"):
                gs["last_announced"] = seg["weather"]
                await self._announce_weather(guild, seg)
        return changed

    # ===========================================================
    # Embed / gửi tin
    # ===========================================================
    def _build_weather_embed(self, seg: dict, flavor: str, with_media: bool = True):
        key = seg["weather"]
        w = wd.WEATHER[key]
        night = bool(seg.get("night"))
        embed = discord.Embed(
            title=f"{wcore.weather_emoji(key, night)} {w['name']}",
            description=flavor, color=w["color"],
        )
        lo, hi = seg["temp"]
        embed.add_field(name="🌡️ Nhiệt độ", value=f"{lo}° – {hi}°C", inline=True)
        embed.add_field(name="🕒 Kéo dài đến", value=f"<t:{int(seg['end'])}:t>", inline=True)
        if not seg.get("forced") and seg["forecast"] != seg["weather"]:
            embed.add_field(
                name="📡 Lệch dự báo",
                value=f"Bản tin đã báo **{wd.WEATHER[seg['forecast']]['name']}**, nhưng thực tế lại khác.",
                inline=False,
            )
        embed.set_footer(text="Thời tiết thật • giờ Việt Nam (UTC+7)")

        file = None
        if with_media:
            media = wcore.pick_media(self.bot.weather_state, key)
            if media:
                kind, val = media
                if kind == "url":
                    embed.set_image(url=str(val))
                else:
                    file = discord.File(val, filename=f"weather{val.suffix.lower()}")
                    embed.set_image(url=f"attachment://{file.filename}")
        return embed, file

    async def _send_weather(self, channel, seg: dict, flavor: str) -> bool:
        embed, file = self._build_weather_embed(seg, flavor)
        try:
            await channel.send(embed=embed, file=file)
            return True
        except discord.HTTPException:
            pass
        try:  # thử lại không kèm ảnh (link GIF hỏng / file quá nặng / thiếu quyền đính kèm)
            embed, _ = self._build_weather_embed(seg, flavor, with_media=False)
            await channel.send(embed=embed)
            return True
        except discord.HTTPException:
            return False

    async def _announce_weather(self, guild: discord.Guild, seg: dict) -> int:
        flavor = wcore.pick_flavor(seg["weather"], bool(seg.get("night")))
        sent = 0
        for cid in _channel_ids().values():
            if not cid:
                continue
            ch = guild.get_channel_or_thread(cid)
            if ch is None or not hasattr(ch, "send"):
                continue
            if await self._send_weather(ch, seg, flavor):
                sent += 1
        return sent

    @staticmethod
    def _forecast_lines(plan: dict) -> str:
        lines = []
        for seg in plan["segments"]:
            key = seg["forecast"]
            w = wd.WEATHER[key]
            lo, hi = seg["f_temp"]
            lines.append(
                f"`{wcore.fuzzy_range(seg)}` "
                f"{wcore.weather_emoji(key, bool(seg.get('night')))} **{w['name']}** · {lo}–{hi}°C · "
                f"{w.get('precip', 'mưa')} {seg['rain_pct']}%"
            )
        return "\n".join(lines)

    async def _build_forecast_message(self, plan: dict, intro: str | None, title: str):
        png = await asyncio.to_thread(render_forecast, plan)
        file = discord.File(io.BytesIO(png), filename="forecast.png")
        desc = (intro + "\n\n" if intro else "") + self._forecast_lines(plan)
        embed = discord.Embed(title=title, description=desc, color=0x5DADE2)
        embed.set_image(url="attachment://forecast.png")
        embed.set_footer(text="Giờ chỉ là ước chừng, thời tiết có thể đến sớm hoặc muộn hơn • giờ Việt Nam (UTC+7)")
        return embed, file

    async def _post_bulletin(self, guild: discord.Guild, gs: dict) -> bool:
        cid = _forecast_channel_id()
        ch = guild.get_channel_or_thread(cid) if cid else None
        plan = gs.get("plan")
        if ch is None or not hasattr(ch, "send") or not plan:
            return False
        hour = plan.get("slot_hour", 6)
        embed, file = await self._build_forecast_message(
            plan, wcore.pick_bulletin_intro(hour), wd.BULLETIN_TITLES.get(hour, "📺 Dự Báo Thời Tiết"),
        )
        role = guild.get_role(_ping_role_id()) if _ping_role_id() else None
        try:
            await ch.send(
                content=role.mention if role else None, embed=embed, file=file,
                allowed_mentions=discord.AllowedMentions(roles=[role] if role else False,
                                                         users=False, everyone=False),
            )
            return True
        except discord.HTTPException as e:
            print(f"⚠️ [Weather] Đăng bản tin thất bại ở guild {guild.id}: {e}")
            return False

    def _status_embed(self, guild: discord.Guild, gs: dict, headline: str) -> discord.Embed:
        warn: list[str] = []
        cid = _forecast_channel_id()
        fch = guild.get_channel_or_thread(cid) if cid else None
        if fch is None:
            warn.append("Chưa có kênh dự báo hợp lệ (`WEATHER_FORECAST_CHANNEL_ID`) -> sẽ không đăng bản tin.")
        rid = _ping_role_id()
        role = guild.get_role(rid) if rid else None

        chan_lines = []
        configured = 0
        for key, label in wd.WEATHER_CHANNEL_LABELS.items():
            ch_id = _channel_ids().get(key, 0)
            if not ch_id:
                if key not in wd.WEATHER_CHANNEL_OPTIONAL:
                    chan_lines.append(f"❌ {label} — chưa điền `WEATHER_CHANNEL_{key.upper()}_ID`")
                continue
            ch = guild.get_channel_or_thread(ch_id)
            if ch is None:
                chan_lines.append(f"⚠️ {label} — ID `{ch_id}` không thuộc server này")
            else:
                chan_lines.append(f"✅ {ch.mention}")
                configured += 1
        if configured == 0:
            warn.append("Không có kênh ngoài trời nào hợp lệ -> không có thời tiết thật nào được gửi.")

        embed = discord.Embed(
            title="🌦️ Hệ thống thời tiết", description=headline,
            color=0x2ECC71 if gs.get("enabled") else 0x95A5A6,
        )
        embed.add_field(name="Trạng thái", value="🟢 ĐANG BẬT" if gs.get("enabled") else "🔴 ĐANG TẮT", inline=True)
        embed.add_field(name="Kênh dự báo", value=fch.mention if fch else "❌ chưa cấu hình", inline=True)
        embed.add_field(name="Role ping", value=role.mention if role else "— (không ping)", inline=True)
        embed.add_field(name="Kênh ngoài trời", value="\n".join(chan_lines) or "—", inline=False)

        plan = gs.get("plan")
        if plan:
            cur = wcore.current_segment(gs)
            rows = []
            for seg in plan["segments"]:
                mark = "▶️ " if seg is cur else ""
                f, a = wd.WEATHER[seg["forecast"]]["name"], wd.WEATHER[seg["weather"]]["name"]
                tail = f"{f}" if f == a else f"báo {f} → thật **{a}**"
                if seg.get("forced"):
                    tail = f"**{a}** (ép)"
                rows.append(f"{mark}`{wcore.fmt_hm(seg['start'])}–{wcore.fmt_hm(seg['end'])}` {tail}")
            embed.add_field(name="Kế hoạch khung hiện tại (Admin xem được cả thời tiết thật)",
                            value="\n".join(rows), inline=False)

        no_media = [wd.WEATHER[k]["name"] for k in wd.WEATHER if wcore.media_count(self.bot.weather_state, k) == 0]
        if no_media:
            embed.add_field(name="Chưa có GIF/ảnh", value=", ".join(no_media)[:1000], inline=False)
        if warn:
            embed.add_field(name="⚠️ Cần chú ý", value="\n".join(f"• {w}" for w in warn), inline=False)
        return embed

    # ===========================================================
    # Helper quyền (tự báo lỗi thay vì CheckFailure im lặng của on_command_error toàn cục)
    # ===========================================================
    async def _need_guild(self, ctx) -> bool:
        if ctx.guild is None:
            await ctx.send("❌ Lệnh này chỉ dùng trong server.")
            return False
        return True

    async def _need_admin(self, ctx) -> bool:
        if not await self._need_guild(ctx):
            return False
        if ctx.author.guild_permissions.administrator or await self.bot.is_owner(ctx.author):
            return True
        await ctx.send("❌ Chỉ **Admin** server mới dùng được lệnh này.")
        return False

    async def _need_owner(self, ctx) -> bool:
        if await self.bot.is_owner(ctx.author):
            return True
        await ctx.send("❌ Chỉ **Owner Bot** mới quản lý kho GIF (dùng chung mọi server).")
        return False

    async def _need_enabled(self, ctx):
        """Trả về gs nếu server đã bật, ngược lại báo lỗi và trả None."""
        if not await self._need_guild(ctx):
            return None
        gs = wcore.get_guild(self.bot, ctx.guild.id, create=False)
        if not gs or not gs.get("enabled"):
            await ctx.send("🌫️ Hệ thống thời tiết chưa được bật ở server này (Admin dùng `!weather on`).")
            return None
        return gs

    def _ensure_plan(self, gs: dict, mark_bulletin: bool) -> None:
        slot_dt = wcore.current_slot_start(wcore.vn_now())
        if not wcore.plan_is_current(gs, slot_dt):
            wcore.generate_plan(gs, slot_dt)
            if mark_bulletin:
                gs["last_bulletin"] = wcore.slot_id(slot_dt)

    # ===========================================================
    # Lệnh
    # ===========================================================
    @commands.group(name="weather", aliases=["thoitiet"], invoke_without_command=True)
    async def weather(self, ctx: commands.Context):
        gs = await self._need_enabled(ctx)
        if gs is None:
            return
        seg = wcore.current_segment(gs)
        if seg is None:
            await ctx.send("⏳ Bản tin thời tiết đang được cập nhật, thử lại sau ít phút.")
            return
        embed, file = self._build_weather_embed(seg, wcore.pick_flavor(seg["weather"], bool(seg.get("night"))))
        await ctx.send(embed=embed, file=file)

    @weather.command(name="forecast", aliases=["dubao"])
    async def weather_forecast(self, ctx: commands.Context):
        gs = await self._need_enabled(ctx)
        if gs is None:
            return
        plan = gs.get("plan")
        if not plan:
            await ctx.send("⏳ Chưa có bản tin dự báo, thử lại sau ít phút.")
            return
        now = time.monotonic()
        if now - self._forecast_cd.get(ctx.guild.id, 0) < 30:
            await ctx.send("⏱️ Vừa có người xem dự báo xong, đợi chút rồi thử lại nhé.")
            return
        self._forecast_cd[ctx.guild.id] = now
        async with ctx.typing():
            hour = plan.get("slot_hour", 6)
            embed, file = await self._build_forecast_message(plan, None, wd.BULLETIN_TITLES.get(hour, "📺 Dự Báo"))
        await ctx.send(embed=embed, file=file)

    @weather.command(name="types", aliases=["loai"])
    async def weather_types(self, ctx: commands.Context):
        rows = [f"{w['emoji']} **{w['name']}** — `{k}`" for k, w in wd.WEATHER.items()]
        await ctx.send(embed=discord.Embed(title="☁️ Các kiểu thời tiết", description="\n".join(rows), color=0x5DADE2))

    @weather.command(name="on", aliases=["bat"])
    async def weather_on(self, ctx: commands.Context):
        if not await self._need_admin(ctx):
            return
        gs = wcore.get_guild(self.bot, ctx.guild.id)
        already = bool(gs.get("enabled"))
        gs["enabled"] = True
        self._ensure_plan(gs, mark_bulletin=True)   # bật giữa khung thì không đăng bản tin muộn
        await self._process_guild(ctx.guild, gs)    # báo thời tiết hiện tại ngay
        wcore.save_state(self.bot)
        head = "Đã bật từ trước, đã kiểm tra lại cấu hình." if already else \
            "✅ Đã **BẬT** thời tiết. Bản tin dự báo kế tiếp lúc **06:00 / 12:00 / 19:00** (giờ VN)."
        await ctx.send(embed=self._status_embed(ctx.guild, gs, head))

    @weather.command(name="off", aliases=["tat"])
    async def weather_off(self, ctx: commands.Context):
        if not await self._need_admin(ctx):
            return
        gs = wcore.get_guild(self.bot, ctx.guild.id)
        gs["enabled"] = False
        wcore.save_state(self.bot)
        await ctx.send("🔴 Đã **TẮT** hệ thống thời tiết ở server này. Bật lại bằng `!weather on`.")

    @weather.command(name="status", aliases=["config"])
    async def weather_status(self, ctx: commands.Context):
        if not await self._need_admin(ctx):
            return
        gs = wcore.get_guild(self.bot, ctx.guild.id)
        await ctx.send(embed=self._status_embed(ctx.guild, gs, "Tình trạng cấu hình & kế hoạch hiện tại."))

    @weather.command(name="force", aliases=["set"])
    async def weather_force(self, ctx: commands.Context, *, args: str = ""):
        if not await self._need_admin(ctx):
            return
        gs = await self._need_enabled(ctx)
        if gs is None:
            return
        tokens = args.split()
        minutes = None
        if tokens and tokens[-1].isdigit():
            minutes = int(tokens.pop())
            if minutes < 1:
                await ctx.send("❌ Số phút phải ≥ 1.")
                return
        key = wcore.resolve_weather_key(" ".join(tokens)) if tokens else None
        if key is None:
            names = ", ".join(f"`{k}`" for k in wd.WEATHER)
            await ctx.send(f"❌ Cú pháp: `!weather force <kiểu> [số phút]`. Kiểu hợp lệ: {names}")
            return
        self._ensure_plan(gs, mark_bulletin=False)
        seg = wcore.force_weather(gs, key, minutes, wcore.vn_now())
        await self._process_guild(ctx.guild, gs)
        wcore.save_state(self.bot)
        await ctx.send(f"✅ Đã ép thời tiết thành **{wd.WEATHER[key]['name']}** đến <t:{int(seg['end'])}:t> "
                       f"(không vượt quá khung bản tin hiện tại).")

    @weather.command(name="reroll")
    async def weather_reroll(self, ctx: commands.Context):
        if not await self._need_admin(ctx):
            return
        gs = await self._need_enabled(ctx)
        if gs is None:
            return
        slot_dt = wcore.current_slot_start(wcore.vn_now())
        wcore.generate_plan(gs, slot_dt)
        gs["last_bulletin"] = wcore.slot_id(slot_dt)
        gs["last_announced"] = None
        async with ctx.typing():
            posted = await self._post_bulletin(ctx.guild, gs)
            await self._process_guild(ctx.guild, gs)
        wcore.save_state(self.bot)
        await ctx.send("🔄 Đã sinh lại kế hoạch khung hiện tại" + (" và đăng bản tin mới." if posted else
                       " (không đăng được bản tin — kiểm tra `!weather status`)."))

    @weather.command(name="bulletin")
    async def weather_bulletin(self, ctx: commands.Context):
        if not await self._need_admin(ctx):
            return
        gs = await self._need_enabled(ctx)
        if gs is None:
            return
        self._ensure_plan(gs, mark_bulletin=True)
        async with ctx.typing():
            posted = await self._post_bulletin(ctx.guild, gs)
        wcore.save_state(self.bot)
        await ctx.send("📺 Đã đăng bản tin." if posted else "❌ Không đăng được — kiểm tra `!weather status`.")

    # --- Kho GIF (Owner Bot) ---
    @staticmethod
    def _parse_key_url(args: str):
        tokens = args.split()
        if len(tokens) < 2:
            return None, None
        return wcore.resolve_weather_key(" ".join(tokens[:-1])), tokens[-1]

    @weather.command(name="gif_add")
    async def weather_gif_add(self, ctx: commands.Context, *, args: str = ""):
        if not await self._need_owner(ctx):
            return
        key, url = self._parse_key_url(args)
        if key is None or not url:
            await ctx.send("❌ Cú pháp: `!weather gif_add <kiểu> <link ảnh trực tiếp>` (xem `!weather types`).")
            return
        if not url.lower().startswith(("http://", "https://")):
            await ctx.send("❌ Link phải bắt đầu bằng `http://` hoặc `https://`.")
            return
        low = url.lower()
        if "tenor.com/view" in low or "giphy.com/gifs/" in low:
            await ctx.send("❌ Đây là link **trang web**, Discord không hiện được. Dùng link ảnh trực tiếp "
                           "(`media.tenor.com/...gif`, `media.giphy.com/.../giphy.gif`, hoặc link file Discord).")
            return
        if wcore.add_gif(self.bot.weather_state, key, url):
            wcore.save_state(self.bot)
            n = wcore.media_count(self.bot.weather_state, key)
            await ctx.send(f"✅ Đã thêm GIF cho **{wd.WEATHER[key]['name']}** (hiện có {n}).")
        else:
            await ctx.send("ℹ️ Link này đã có sẵn rồi.")

    @weather.command(name="gif_remove")
    async def weather_gif_remove(self, ctx: commands.Context, *, args: str = ""):
        if not await self._need_owner(ctx):
            return
        key, url = self._parse_key_url(args)
        if key is None or not url:
            await ctx.send("❌ Cú pháp: `!weather gif_remove <kiểu> <link>`.")
            return
        if wcore.remove_gif(self.bot.weather_state, key, url):
            wcore.save_state(self.bot)
            await ctx.send("🗑️ Đã xoá.")
        else:
            await ctx.send("❌ Không thấy link này trong kho lưu bằng lệnh (link ghi cứng trong "
                           "`data/weather.py` phải xoá bằng cách sửa file).")

    @weather.command(name="gif_list")
    async def weather_gif_list(self, ctx: commands.Context, *, args: str = ""):
        if not await self._need_owner(ctx):
            return
        keys = [wcore.resolve_weather_key(args)] if args.strip() else list(wd.WEATHER)
        if keys == [None]:
            await ctx.send("❌ Kiểu thời tiết không hợp lệ (xem `!weather types`).")
            return
        state = self.bot.weather_state
        lines = []
        for k in keys:
            urls, files = wcore.gif_urls(state, k), wcore.local_media(k)
            lines.append(f"**{wd.WEATHER[k]['name']}** (`{k}`): {len(urls)} link, {len(files)} file")
            if args.strip():
                lines += [f"• {u}" for u in urls[:20]] + [f"• 📁 {p.name}" for p in files[:20]]
        await ctx.send(embed=discord.Embed(title="🎞️ Kho GIF thời tiết",
                                           description="\n".join(lines)[:3900], color=0x5DADE2))


async def setup(bot: commands.Bot):
    await bot.add_cog(WeatherCog(bot))