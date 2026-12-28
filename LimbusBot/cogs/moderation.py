"""cogs/moderation.py — Lệnh kiểm duyệt PREFIX THUẦN cho cả Discord Server và hệ thống Limbus Bot.

1) Discord Server:
   !warn @user [lý do]            — cảnh cáo trên server (lưu theo guild)
   !unwarn @user <stt|all>        — gỡ 1 cảnh cáo hoặc toàn bộ
   !warnings [@user] (!warns)     — xem danh sách cảnh cáo server
   !kick @user [lý do]            — kick khỏi server
   !ban @user [lý do]             — ban khỏi server
   !unban <user_id> [lý do]       — gỡ ban server
   !timeout @user <phút> [lý do]  — cấm chat tạm thời (!mute)
   !untimeout @user               — gỡ cấm chat (!unmute)

2) Hệ thống Limbus Bot (áp dụng cho quyền dùng bot, lưu tại data/moderation.json):
   !lwarn @user [lý do]           — cảnh cáo người chơi trên hệ thống Limbus
   !lunwarn @user <stt|all>       — gỡ cảnh cáo Limbus
   !lwarns [@user]                — xem cảnh cáo Limbus
   !lban @user [lý do]            — cấm người chơi dùng lệnh Limbus Bot
   !lunban @user                  — gỡ cấm dùng Limbus Bot
   !lbanlist                      — xem danh sách đang bị cấm Limbus Bot
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import discord
from discord.ext import commands

LOG = logging.getLogger("limbus.moderation")

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "moderation.json"

EXEMPT_COMMANDS = {"lban", "lunban", "lbanlist", "lwarn", "lunwarn", "lwarns"}


def _default_store() -> dict[str, Any]:
    return {
        "server_warns": {},   # guild_id -> user_id -> list[{reason, by, at}]
        "limbus_warns": {},   # user_id -> list[{reason, by, at}]
        "limbus_bans": {},    # user_id -> {reason, by, at}
    }


def _load_store() -> dict[str, Any]:
    try:
        raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            base = _default_store()
            base.update({k: raw[k] for k in base if isinstance(raw.get(k), dict)})
            return base
    except (OSError, ValueError):
        pass
    return _default_store()


def _save_store(store: dict[str, Any]) -> None:
    try:
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = DATA_PATH.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, DATA_PATH)
    except OSError as exc:
        LOG.error("Không thể lưu data/moderation.json: %s", exc)


_STORE: dict[str, Any] = _load_store()


def is_limbus_banned(user_id: int) -> bool:
    return str(user_id) in _STORE["limbus_bans"]


def get_limbus_ban(user_id: int) -> dict[str, Any] | None:
    return _STORE["limbus_bans"].get(str(user_id))


def _fmt_time(ts: float) -> str:
    return f"<t:{int(ts)}:f>"


def _fmt_warn_lines(entries: list[dict[str, Any]]) -> str:
    lines = []
    for i, e in enumerate(entries, 1):
        reason = e.get("reason") or "Không ghi lý do"
        by = e.get("by", "?")
        at = _fmt_time(e.get("at", time.time()))
        lines.append(f"**#{i}** — {reason} *(bởi `{by}` lúc {at})*")
    return "\n".join(lines)


def _check_hierarchy(ctx: commands.Context, target: discord.Member) -> str | None:
    if target.id == ctx.author.id:
        return "❌ Bạn không thể tự thực hiện thao tác này lên chính mình."
    if ctx.guild and target.id == ctx.guild.owner_id:
        return "❌ Không thể thao tác lên Chủ sở hữu server."
    if ctx.guild and isinstance(ctx.author, discord.Member) and ctx.author.id != ctx.guild.owner_id:
        if target.top_role >= ctx.author.top_role:
            return "❌ Role của bạn phải cao hơn role của người này."
    if ctx.guild and ctx.guild.me and target.top_role >= ctx.guild.me.top_role:
        return "❌ Role của Bot phải cao hơn role của người này."
    return None


class ModerationCog(commands.Cog):
    """Kiểm duyệt Server Discord & hệ thống Limbus Bot (prefix thuần)."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _is_limbus_staff(self, ctx: commands.Context) -> bool:
        if await self.bot.is_owner(ctx.author):
            return True
        if isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator:
            return True
        return False

    # =========================================================================
    # 1. DISCORD SERVER MODERATION
    # =========================================================================

    @commands.command(name="warn", help="[MOD] Cảnh cáo thành viên trên server. Cú pháp: !warn @user [lý do]")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def warn_cmd(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Không ghi lý do"):
        err = _check_hierarchy(ctx, member)
        if err:
            return await ctx.send(err)

        gid, uid = str(ctx.guild.id), str(member.id)
        guild_warns = _STORE["server_warns"].setdefault(gid, {})
        items = guild_warns.setdefault(uid, [])
        items.append({"reason": reason.strip()[:300], "by": str(ctx.author), "at": time.time()})
        _save_store(_STORE)

        embed = discord.Embed(
            title="⚠️ Cảnh Cáo Server",
            description=f"Đã cảnh cáo {member.mention} (tổng: **{len(items)}** lần).\n**Lý do:** {reason.strip()[:300]}",
            color=discord.Color.orange(),
        )
        embed.set_footer(text=f"Bởi {ctx.author}")
        await ctx.send(embed=embed)

    @commands.command(name="unwarn", help="[MOD] Gỡ cảnh cáo server. Cú pháp: !unwarn @user <stt|all>")
    @commands.guild_only()
    @commands.has_permissions(manage_messages=True)
    async def unwarn_cmd(self, ctx: commands.Context, member: discord.Member, target: str = "all"):
        gid, uid = str(ctx.guild.id), str(member.id)
        items: list[dict[str, Any]] = _STORE["server_warns"].get(gid, {}).get(uid, [])
        if not items:
            return await ctx.send(f"ℹ️ {member.mention} hiện không có cảnh cáo nào trên server.")

        t = target.strip().lower()
        if t in ("all", "het", "hết"):
            count = len(items)
            _STORE["server_warns"][gid].pop(uid, None)
            _save_store(_STORE)
            return await ctx.send(f"✅ Đã gỡ toàn bộ **{count}** cảnh cáo server của {member.mention}.")

        if not t.isdigit():
            return await ctx.send("❌ Dùng `!unwarn @user <số thứ tự>` hoặc `!unwarn @user all`.")
        idx = int(t) - 1
        if idx < 0 or idx >= len(items):
            return await ctx.send(f"❌ Không tìm thấy cảnh cáo #{t} (hiện có {len(items)} cảnh cáo).")

        removed = items.pop(idx)
        if not items:
            _STORE["server_warns"][gid].pop(uid, None)
        _save_store(_STORE)
        await ctx.send(f"✅ Đã gỡ cảnh cáo **#{t}** của {member.mention}: *{removed.get('reason', '')}*")

    @commands.command(name="warnings", aliases=["warns"], help="Xem cảnh cáo server. Cú pháp: !warnings [@user]")
    @commands.guild_only()
    async def warnings_cmd(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        gid, uid = str(ctx.guild.id), str(target.id)
        items = _STORE["server_warns"].get(gid, {}).get(uid, [])
        if not items:
            return await ctx.send(f"✅ {target.mention} không có cảnh cáo nào trên server.")

        embed = discord.Embed(
            title=f"⚠️ Cảnh Cáo Server — {target.display_name} ({len(items)})",
            description=_fmt_warn_lines(items)[:3900],
            color=discord.Color.orange(),
        )
        await ctx.send(embed=embed)

    @commands.command(name="kick", help="[MOD] Kick thành viên khỏi server. Cú pháp: !kick @user [lý do]")
    @commands.guild_only()
    @commands.has_permissions(kick_members=True)
    async def kick_cmd(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Không ghi lý do"):
        err = _check_hierarchy(ctx, member)
        if err:
            return await ctx.send(err)
        await member.kick(reason=f"{ctx.author}: {reason[:300]}")
        await ctx.send(f"👢 Đã kick **{member}** khỏi server. Lý do: {reason[:300]}")

    @commands.command(name="ban", help="[MOD] Ban thành viên khỏi server. Cú pháp: !ban @user [lý do]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    async def ban_cmd(self, ctx: commands.Context, member: discord.Member, *, reason: str = "Không ghi lý do"):
        err = _check_hierarchy(ctx, member)
        if err:
            return await ctx.send(err)
        await member.ban(reason=f"{ctx.author}: {reason[:300]}", delete_message_days=0)
        await ctx.send(f"🔨 Đã ban **{member}** khỏi server. Lý do: {reason[:300]}")

    @commands.command(name="unban", help="[MOD] Gỡ ban server theo User ID. Cú pháp: !unban <user_id> [lý do]")
    @commands.guild_only()
    @commands.has_permissions(ban_members=True)
    async def unban_cmd(self, ctx: commands.Context, user_id: int, *, reason: str = "Gỡ ban bởi quản trị viên"):
        user = discord.Object(id=user_id)
        try:
            await ctx.guild.unban(user, reason=f"{ctx.author}: {reason[:300]}")
        except discord.NotFound:
            return await ctx.send(f"❌ Không tìm thấy user ID `{user_id}` trong danh sách ban.")
        await ctx.send(f"✅ Đã gỡ ban cho user ID `{user_id}`.")

    @commands.command(name="timeout", aliases=["mute"], help="[MOD] Cấm chat tạm thời. Cú pháp: !timeout @user <phút> [lý do]")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    async def timeout_cmd(self, ctx: commands.Context, member: discord.Member, minutes: int = 10, *, reason: str = "Không ghi lý do"):
        err = _check_hierarchy(ctx, member)
        if err:
            return await ctx.send(err)
        minutes = max(1, min(minutes, 40320))  # tối đa 28 ngày theo Discord
        until = discord.utils.utcnow() + timedelta(minutes=minutes)
        await member.timeout(until, reason=f"{ctx.author}: {reason[:300]}")
        await ctx.send(f"🔇 Đã timeout {member.mention} trong **{minutes} phút**. Lý do: {reason[:300]}")

    @commands.command(name="untimeout", aliases=["unmute"], help="[MOD] Gỡ timeout thành viên. Cú pháp: !untimeout @user")
    @commands.guild_only()
    @commands.has_permissions(moderate_members=True)
    async def untimeout_cmd(self, ctx: commands.Context, member: discord.Member):
        err = _check_hierarchy(ctx, member)
        if err:
            return await ctx.send(err)
        await member.timeout(None, reason=f"Gỡ timeout bởi {ctx.author}")
        await ctx.send(f"🔊 Đã gỡ timeout cho {member.mention}.")

    # =========================================================================
    # 2. HỆ THỐNG LIMBUS BOT MODERATION
    # =========================================================================

    @commands.command(name="lwarn", help="[OWNER/ADMIN] Cảnh cáo người chơi trên hệ thống Limbus. Cú pháp: !lwarn @user [lý do]")
    async def lwarn_cmd(self, ctx: commands.Context, member: discord.User, *, reason: str = "Không ghi lý do"):
        if not await self._is_limbus_staff(ctx):
            return await ctx.send("❌ Chỉ Owner hoặc Administrator mới được dùng lệnh này.")
        if await self.bot.is_owner(member):
            return await ctx.send("❌ Không thể cảnh cáo Owner của bot.")

        uid = str(member.id)
        items = _STORE["limbus_warns"].setdefault(uid, [])
        items.append({"reason": reason.strip()[:300], "by": str(ctx.author), "at": time.time()})
        _save_store(_STORE)

        embed = discord.Embed(
            title="⚠️ Cảnh Cáo Hệ Thống Limbus",
            description=f"Đã cảnh cáo {member.mention} (tổng: **{len(items)}** lần).\n**Lý do:** {reason.strip()[:300]}",
            color=discord.Color.gold(),
        )
        embed.set_footer(text=f"Bởi {ctx.author}")
        await ctx.send(embed=embed)

    @commands.command(name="lunwarn", help="[OWNER/ADMIN] Gỡ cảnh cáo Limbus. Cú pháp: !lunwarn @user <stt|all>")
    async def lunwarn_cmd(self, ctx: commands.Context, member: discord.User, target: str = "all"):
        if not await self._is_limbus_staff(ctx):
            return await ctx.send("❌ Chỉ Owner hoặc Administrator mới được dùng lệnh này.")

        uid = str(member.id)
        items: list[dict[str, Any]] = _STORE["limbus_warns"].get(uid, [])
        if not items:
            return await ctx.send(f"ℹ️ {member.mention} không có cảnh cáo Limbus nào.")

        t = target.strip().lower()
        if t in ("all", "het", "hết"):
            count = len(items)
            _STORE["limbus_warns"].pop(uid, None)
            _save_store(_STORE)
            return await ctx.send(f"✅ Đã gỡ toàn bộ **{count}** cảnh cáo Limbus của {member.mention}.")

        if not t.isdigit():
            return await ctx.send("❌ Dùng `!lunwarn @user <số thứ tự>` hoặc `!lunwarn @user all`.")
        idx = int(t) - 1
        if idx < 0 or idx >= len(items):
            return await ctx.send(f"❌ Không tìm thấy cảnh cáo #{t} (hiện có {len(items)} cảnh cáo).")

        removed = items.pop(idx)
        if not items:
            _STORE["limbus_warns"].pop(uid, None)
        _save_store(_STORE)
        await ctx.send(f"✅ Đã gỡ cảnh cáo Limbus **#{t}** của {member.mention}: *{removed.get('reason', '')}*")

    @commands.command(name="lwarns", help="Xem cảnh cáo hệ thống Limbus. Cú pháp: !lwarns [@user]")
    async def lwarns_cmd(self, ctx: commands.Context, member: discord.User | None = None):
        target = member or ctx.author
        items = _STORE["limbus_warns"].get(str(target.id), [])
        ban_info = get_limbus_ban(target.id)
        if not items and not ban_info:
            return await ctx.send(f"✅ {target.mention} hiện sạch trên hệ thống Limbus.")

        parts = []
        if ban_info:
            parts.append(f"⛔ **Đang bị BAN khỏi Limbus Bot** — {ban_info.get('reason', 'Không ghi lý do')} *(bởi `{ban_info.get('by', '?')}` lúc {_fmt_time(ban_info.get('at', time.time()))})*")
        if items:
            parts.append(_fmt_warn_lines(items))

        embed = discord.Embed(
            title=f"📋 Hồ Sơ Limbus — {target.display_name}",
            description="\n\n".join(parts)[:3900],
            color=discord.Color.red() if ban_info else discord.Color.gold(),
        )
        await ctx.send(embed=embed)

    @commands.command(name="lban", help="[OWNER/ADMIN] Cấm người chơi dùng lệnh Limbus Bot. Cú pháp: !lban @user [lý do]")
    async def lban_cmd(self, ctx: commands.Context, member: discord.User, *, reason: str = "Vi phạm quy định hệ thống Limbus"):
        if not await self._is_limbus_staff(ctx):
            return await ctx.send("❌ Chỉ Owner hoặc Administrator mới được dùng lệnh này.")
        if await self.bot.is_owner(member):
            return await ctx.send("❌ Không thể ban Owner của bot.")

        _STORE["limbus_bans"][str(member.id)] = {
            "reason": reason.strip()[:300],
            "by": str(ctx.author),
            "at": time.time(),
        }
        _save_store(_STORE)
        await ctx.send(f"⛔ Đã cấm {member.mention} sử dụng hệ thống **Limbus Bot**. Lý do: {reason.strip()[:300]}")

    @commands.command(name="lunban", help="[OWNER/ADMIN] Gỡ cấm dùng Limbus Bot. Cú pháp: !lunban @user")
    async def lunban_cmd(self, ctx: commands.Context, member: discord.User):
        if not await self._is_limbus_staff(ctx):
            return await ctx.send("❌ Chỉ Owner hoặc Administrator mới được dùng lệnh này.")
        if _STORE["limbus_bans"].pop(str(member.id), None) is None:
            return await ctx.send(f"ℹ️ {member.mention} không nằm trong danh sách cấm Limbus.")
        _save_store(_STORE)
        await ctx.send(f"✅ Đã gỡ cấm hệ thống **Limbus Bot** cho {member.mention}.")

    @commands.command(name="lbanlist", help="[OWNER/ADMIN] Xem danh sách người đang bị cấm dùng Limbus Bot.")
    async def lbanlist_cmd(self, ctx: commands.Context):
        if not await self._is_limbus_staff(ctx):
            return await ctx.send("❌ Chỉ Owner hoặc Administrator mới được dùng lệnh này.")
        bans: dict[str, dict[str, Any]] = _STORE["limbus_bans"]
        if not bans:
            return await ctx.send("✅ Hiện không có ai bị cấm dùng Limbus Bot.")
        lines = [
            f"• <@{uid}> (`{uid}`) — {info.get('reason', '')} *(bởi `{info.get('by', '?')}`)*"
            for uid, info in bans.items()
        ]
        embed = discord.Embed(
            title=f"⛔ Danh Sách Cấm Limbus Bot ({len(bans)})",
            description="\n".join(lines)[:3900],
            color=discord.Color.red(),
        )
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
