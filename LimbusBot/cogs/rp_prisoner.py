"""cogs/rp_prisoner.py

Lệnh prefix thuần (không tốn slash slot) cho Owner / Admin:
- !rp_tunhan on     : bật chế độ RP Tù Nhân & tự tạo role "Tù Nhân".
- !rp_tunhan off    : tắt chế độ, khôi phục role cũ cho người bị bắt & tự xoá role "Tù Nhân".
- !rp_tunhan status : xem trạng thái hiện tại.
"""
from __future__ import annotations

import time

import discord
from discord.ext import commands, tasks

from core import rp_prisoner


class RpPrisonerCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._auto_release_loop.start()

    def cog_unload(self):
        self._auto_release_loop.cancel()

    @tasks.loop(seconds=15)
    async def _auto_release_loop(self):
        due = rp_prisoner.pop_expired_prisoners()
        for gid, uid in due:
            guild = self.bot.get_guild(gid)
            if guild is None:
                continue
            member = guild.get_member(uid)
            if member is None:
                try:
                    member = await guild.fetch_member(uid)
                except Exception:
                    continue
            await rp_prisoner.release_member(guild, member)

    @_auto_release_loop.before_loop
    async def _before_auto_release(self):
        await self.bot.wait_until_ready()

    @commands.command(
        name="rp_tunhan",
        aliases=["rptunhan", "tunhan"],
        help="[Owner/Admin] Bật/tắt chế độ RP Tù Nhân (on [thời_gian]|off|thoihan <thời_gian>|tha @ten|status).",
    )
    @commands.guild_only()
    async def rp_tunhan(self, ctx: commands.Context, mode: str = "status", arg: str = ""):
        if not rp_prisoner.is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ **Owner / Admin** mới dùng được lệnh này!", ephemeral=True)

        action = (mode or "status").strip().lower()
        if action in ("on", "bat", "enable", "start"):
            dur_sec = None
            if arg:
                dur_sec = rp_prisoner.parse_duration(arg)
                if dur_sec is None:
                    return await ctx.send("❌ Thời gian không hợp lệ (vd: `30s`, `10m`, `2h`, `1d`, hoặc `0` = vô thời hạn).", ephemeral=True)
            try:
                role, created = await rp_prisoner.enable_mode(ctx.guild, default_duration_sec=dur_sec)
            except discord.Forbidden:
                return await ctx.send("❌ Bot thiếu quyền **`Manage Roles`** để tạo role **Tù Nhân**.")
            except Exception as exc:
                return await ctx.send(f"❌ Không bật được chế độ RP Tù Nhân: `{exc}`")
            st = rp_prisoner.get_guild_state(ctx.guild.id)
            eff_dur = int(st.get("default_duration_sec", 0) or 0)
            note = "đã tự tạo" if created else "dùng lại"
            return await ctx.send(
                f"⛓️ **ĐÃ BẬT** chế độ RP **Tù Nhân** ({note} role {role.mention} · mặc định: **{rp_prisoner.format_duration(eff_dur)}**).\n"
                "-# Khi Owner/Admin dùng `!skill` / `!attack` / `!focus` / `!block` / `!ego` / `!slots` lên `@mention` ngoài trận, "
                "người đó sẽ bị tạm gỡ hết role có thể gỡ và gắn role **Tù Nhân**.\n"
                "-# Đặt thời hạn mặc định: `!rp_tunhan thoihan 15m` (`0` = vô thời hạn) · Bắt tay: `!battu @ten 10m` · Thả: `!thatu @ten`."
            )

        if action in ("thoihan", "time", "duration", "timer"):
            if not arg:
                return await ctx.send("❌ Nhập thời hạn mặc định, vd: `!rp_tunhan thoihan 15m`, `2h`, `1d`, hoặc `0` (vô thời hạn).", ephemeral=True)
            dur_sec = rp_prisoner.parse_duration(arg)
            if dur_sec is None:
                return await ctx.send("❌ Thời gian không hợp lệ (vd: `30s`, `10m`, `2h`, `1d`, `0`).", ephemeral=True)
            rp_prisoner.set_default_duration(ctx.guild.id, dur_sec)
            return await ctx.send(f"⏱️ Đã đặt thời hạn tù mặc định: **{rp_prisoner.format_duration(dur_sec)}**.")

        if action in ("off", "tat", "disable", "stop"):
            restored, deleted = await rp_prisoner.disable_mode(ctx.guild)
            del_txt = "đã tự xoá role **Tù Nhân**" if deleted else "role **Tù Nhân** không tồn tại hoặc không xoá được"
            return await ctx.send(
                f"🔓 **ĐÃ TẮT** chế độ RP **Tù Nhân** — đã khôi phục role cho **`{restored}`** thành viên và {del_txt}."
            )

        if action in ("tha", "release", "free", "unprison"):
            if not ctx.message.mentions:
                return await ctx.send("❌ Hãy tag người cần thả, ví dụ: `!rp_tunhan tha @ten`.", ephemeral=True)
            replies = []
            for m in ctx.message.mentions:
                _ok, msg = await rp_prisoner.release_member(ctx.guild, m)
                replies.append(msg)
            return await ctx.send("\n".join(replies))

        st = rp_prisoner.get_guild_state(ctx.guild.id)
        enabled = bool(st.get("enabled"))
        rid = st.get("role_id")
        role = ctx.guild.get_role(int(rid)) if rid else None
        backups = st.get("backups") or {}
        rmap = st.get("release_at") or {}
        def_dur = int(st.get("default_duration_sec", 0) or 0)
        role_txt = role.mention if role else "*(chưa tạo)*"
        prisoner_lines = []
        now = time.time()
        for uid_str in list(backups.keys())[:10]:
            ts = rmap.get(uid_str)
            if ts is not None:
                rem = max(0, float(ts) - now)
                prisoner_lines.append(f"• <@{uid_str}> — còn **{rp_prisoner.format_duration(rem)}**")
            else:
                prisoner_lines.append(f"• <@{uid_str}> — **vô thời hạn**")
        extra_block = ("\n" + "\n".join(prisoner_lines)) if prisoner_lines else ""
        return await ctx.send(
            f"⛓️ Trạng thái RP **Tù Nhân**: **{'BẬT' if enabled else 'TẮT'}**\n"
            f"• Role: {role_txt}\n"
            f"• Thời hạn mặc định: **{rp_prisoner.format_duration(def_dur)}**\n"
            f"• Số người đang bị giữ backup role: **`{len(backups)}`**{extra_block}\n"
            f"-# Dùng `!rp_tunhan on [15m]`, `!rp_tunhan thoihan 10m`, `!battu @ten 15m`, `!thatu @ten`, `!rp_tunhan off`."
        )

    @commands.command(
        name="battu",
        aliases=["bat_tu", "giam"],
        help="[Owner/Admin] Bắt giữ trực tiếp 1 thành viên với thời hạn tuỳ chọn (vd: !battu @ten 15m).",
    )
    @commands.guild_only()
    async def battu(self, ctx: commands.Context, member: discord.Member, duration: str = ""):
        if not rp_prisoner.is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ **Owner / Admin** mới dùng được lệnh này!", ephemeral=True)
        dur_sec = None
        if duration:
            dur_sec = rp_prisoner.parse_duration(duration)
            if dur_sec is None:
                return await ctx.send("❌ Thời gian không hợp lệ (vd: `30s`, `10m`, `2h`, `1d`, `0`).", ephemeral=True)
        msg = await rp_prisoner.capture_member(ctx.guild, member, duration_sec=dur_sec)
        if msg:
            await ctx.send(msg)

    @commands.command(
        name="thatu",
        aliases=["tha_tu", "release_prisoner"],
        help="[Owner/Admin] Thả 1 hoặc nhiều người khỏi role Tù Nhân và khôi phục role cũ.",
    )
    @commands.guild_only()
    async def thatu(self, ctx: commands.Context, *members: discord.Member):
        if not rp_prisoner.is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ **Owner / Admin** mới dùng được lệnh này!", ephemeral=True)
        if not members:
            return await ctx.send("❌ Hãy tag người cần thả, ví dụ: `!thatu @ten`.", ephemeral=True)
        replies = []
        for m in members:
            _ok, msg = await rp_prisoner.release_member(ctx.guild, m)
            replies.append(msg)
        await ctx.send("\n".join(replies))


async def setup(bot: commands.Bot):
    await bot.add_cog(RpPrisonerCog(bot))
