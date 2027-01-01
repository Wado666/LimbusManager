"""cogs/rp_prisoner.py

Lệnh prefix thuần (không tốn slash slot) cho Owner / Admin:
- !rp_tunhan on     : bật chế độ RP Tù Nhân & tự tạo role "Tù Nhân".
- !rp_tunhan off    : tắt chế độ, khôi phục role cũ cho người bị bắt & tự xoá role "Tù Nhân".
- !rp_tunhan status : xem trạng thái hiện tại.
"""
from __future__ import annotations

import discord
from discord.ext import commands

from core import rp_prisoner


class RpPrisonerCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(
        name="rp_tunhan",
        aliases=["rptunhan", "tunhan"],
        help="[Owner/Admin] Bật/tắt chế độ RP Tù Nhân (on|off|status).",
    )
    @commands.guild_only()
    async def rp_tunhan(self, ctx: commands.Context, mode: str = "status"):
        if not rp_prisoner.is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ **Owner / Admin** mới dùng được lệnh này!", ephemeral=True)

        action = (mode or "status").strip().lower()
        if action in ("on", "bat", "enable", "start"):
            try:
                role, created = await rp_prisoner.enable_mode(ctx.guild)
            except discord.Forbidden:
                return await ctx.send("❌ Bot thiếu quyền **`Manage Roles`** để tạo role **Tù Nhân**.")
            except Exception as exc:
                return await ctx.send(f"❌ Không bật được chế độ RP Tù Nhân: `{exc}`")
            note = "đã tự tạo" if created else "dùng lại"
            return await ctx.send(
                f"⛓️ **ĐÃ BẬT** chế độ RP **Tù Nhân** ({note} role {role.mention}).\n"
                "-# Khi Owner/Admin dùng `!skill` / `!attack` / `!focus` / `!block` / `!ego` / `!slots` lên `@mention` ngoài trận, "
                "người đó sẽ bị tạm gỡ hết role có thể gỡ và gắn role **Tù Nhân**.\n"
                "-# Gõ `!rp_tunhan off` để khôi phục role cũ và tự xoá role **Tù Nhân**."
            )

        if action in ("off", "tat", "disable", "stop"):
            restored, deleted = await rp_prisoner.disable_mode(ctx.guild)
            del_txt = "đã tự xoá role **Tù Nhân**" if deleted else "role **Tù Nhân** không tồn tại hoặc không xoá được"
            return await ctx.send(
                f"🔓 **ĐÃ TẮT** chế độ RP **Tù Nhân** — đã khôi phục role cho **`{restored}`** thành viên và {del_txt}."
            )

        st = rp_prisoner.get_guild_state(ctx.guild.id)
        enabled = bool(st.get("enabled"))
        rid = st.get("role_id")
        role = ctx.guild.get_role(int(rid)) if rid else None
        count = len(st.get("backups") or {})
        role_txt = role.mention if role else "*(chưa tạo)*"
        return await ctx.send(
            f"⛓️ Trạng thái RP **Tù Nhân**: **{'BẬT' if enabled else 'TẮT'}**\n"
            f"• Role: {role_txt}\n"
            f"• Số người đang bị giữ backup role: **`{count}`**\n"
            f"-# Dùng `!rp_tunhan on` hoặc `!rp_tunhan off`."
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(RpPrisonerCog(bot))
