"""cogs/server_setup.py

Lệnh Admin `/server_setup_roles` — TỰ ĐỘNG tạo TOÀN BỘ role Discord mà bot cần (Fixer
Grade, Cấp/Nhãn Ăn Mòn, Cấp Bậc L Corp, Giấy Thông Hành, Hiệp Sĩ, Chủ Quán, Bác Sĩ/Y Tá,
Tín Đồ/Bạch Tư Tế, Fixer/Color Fixer/Đã Chết/Tận Thế/Ăn Mòn...) NGAY TRONG server đang
gõ lệnh, RIÊNG cho server đó — KHÔNG cần Admin tự tạo tay + sửa `.env` + restart bot như
trước (xem core/guild_config.py để biết toàn bộ kiến trúc "Cấu Hình Riêng Theo Server").

⚠️ CHỈ tạo role cho subkey nào server này CHƯA có (không override riêng, VÀ `.env` toàn
cục cũng chưa cấu hình) — server ĐÃ chạy `.env` từ trước (server chính của bạn) sẽ
KHÔNG bị tạo role trùng, hành vi giữ NGUYÊN 100% như cũ. Dùng `/server_setup_roles
force:true` nếu muốn CƯỠNG BỨC tạo bộ role RIÊNG cho server này dù `.env` đã có (VD
muốn tách hẳn, không dùng chung role với server chính nữa).

Tách RIÊNG file, KHÔNG đụng Cog nào khác — load qua main.py::setup_hook() (thêm
"cogs.server_setup" vào danh sách nạp), theo ĐÚNG quy ước cogs/heal_all.py,
cogs/purge.py.
"""
import discord
from discord.ext import commands
from discord import app_commands

from core import guild_config as gcfg
from core.hardcore_roles import release_dead_role_for_member
from core.storage import save_state

_ON = {"on", "bat", "bật", "1", "true", "yes"}
_OFF = {"off", "tat", "tắt", "0", "false", "no"}


class ServerSetupCog(commands.Cog):
    """Cog chứa /server_setup_roles + /server_role_status — cấu hình role riêng theo server."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="server_setup_roles",
        description="[Admin] Tự động tạo TOÀN BỘ role bot cần, RIÊNG cho server này.",
    )
    @app_commands.describe(force="True = tạo bộ role riêng dù .env server chính đã có sẵn (mặc định False)")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def server_setup_roles(self, ctx: commands.Context, force: bool = False):
        if not ctx.guild.me.guild_permissions.manage_roles:
            await ctx.send(
                "❌ Bot thiếu quyền **Manage Roles** ở server này — cấp quyền đó cho bot rồi thử lại."
            )
            return

        await ctx.defer()
        created = await gcfg.create_missing_roles(
            self.bot, ctx.guild, only_if_unconfigured=not force,
        )
        try:
            save_state(self.bot)
        except Exception:
            pass

        if not created:
            note = (
                "Toàn bộ role đã có sẵn (override riêng hoặc `.env` toàn cục) — không có gì để tạo thêm. "
                "Dùng `force:true` nếu muốn ép tạo bộ role RIÊNG cho server này."
                if not force else
                "Không tạo được role nào — kiểm tra lại quyền Manage Roles / vị trí role của bot."
            )
            await ctx.send(f"ℹ️ {note}")
            return

        by_category: dict[str, list[discord.Role]] = {}
        for category_key, _subkey, role in created:
            by_category.setdefault(category_key, []).append(role)

        embed = discord.Embed(
            title="✅ Đã Tạo Role Riêng Cho Server",
            description=f"Tổng cộng **{len(created)}** role mới, gán RIÊNG cho **{ctx.guild.name}**.",
            color=discord.Color.green(),
        )
        for category_key, roles in by_category.items():
            label = gcfg.ROLE_CATALOG_BY_KEY[category_key].label
            mentions = ", ".join(r.mention for r in roles[:15])
            if len(roles) > 15:
                mentions += f" … (+{len(roles) - 15} role khác)"
            embed.add_field(name=f"{label} ({len(roles)})", value=mentions, inline=False)

        embed.set_footer(text="Dùng /server_role_status để xem tổng quan cấu hình hiện tại.")
        await ctx.send(embed=embed)

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !server_role_status)
    # để giải phóng 1 slash slot — lệnh XEM tổng quan cấu hình, chỉ cần lúc setup server.
    @commands.command(
        name="server_role_status",
        help="Xem tổng quan role bot đã/chưa cấu hình cho server này.",
    )
    @commands.guild_only()
    async def server_role_status(self, ctx: commands.Context):
        lines = gcfg.status_lines(self.bot, ctx.guild.id)
        embed = discord.Embed(
            title=f"📋 Cấu Hình Role — {ctx.guild.name}",
            description="\n".join(lines),
            color=discord.Color.blurple(),
        )
        embed.set_footer(
            text="✅ = đủ role · ⚠️ = thiếu 1 phần · ❌ = chưa có gì · "
                 "Admin dùng /server_setup_roles để tự động tạo phần còn thiếu."
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="server_role_set",
        description="[Admin] Gán THỦ CÔNG 1 role có sẵn vào đúng 1 vị trí cấu hình.",
    )
    @app_commands.describe(
        category="Tên category (xem /server_role_status)",
        subkey="Subkey trong category đó (VD số Grade, tên Cấp...) — để trống nếu category chỉ có 1 role",
        role="Role Discord đã có sẵn muốn gán vào vị trí này",
    )
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def server_role_set(self, ctx: commands.Context, category: str, role: discord.Role, subkey: str = "_"):
        cat = gcfg.ROLE_CATALOG_BY_KEY.get(category)
        if cat is None:
            valid = ", ".join(f"`{k}`" for k in gcfg.ROLE_CATALOG_BY_KEY)
            await ctx.send(f"❌ Category `{category}` không hợp lệ — chọn 1 trong: {valid}")
            return
        if subkey not in cat.keys():
            valid = ", ".join(f"`{k}`" for k in cat.keys())
            await ctx.send(f"❌ Subkey `{subkey}` không hợp lệ cho **{cat.label}** — chọn 1 trong: {valid}")
            return

        gcfg.set_role_override(self.bot, ctx.guild.id, category, role.id, subkey)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Đã gán {role.mention} vào **{cat.label}** (`{subkey}`) cho server này.")

    # ---------------------------------------------------------------
    # 💀 !dead_role — bật/tắt TỰ ĐỘNG gán/tước role Đã Chết, RIÊNG server đang gõ lệnh.
    # Dùng được TRƯỚC hay SAU /server_setup_roles: tắt trước thì setup bỏ qua role này,
    # tắt sau thì trả lại role cho người đang chết rồi mới tắt.
    # ---------------------------------------------------------------
    @commands.command(
        name="dead_role",
        help="[Admin] Bật/tắt tự động gán/tước role Đã Chết ở server này. Cú pháp: !dead_role on|off (bỏ trống = xem)",
    )
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def dead_role(self, ctx: commands.Context, state: str | None = None):
        gid = ctx.guild.id
        disabled = gcfg.is_role_disabled(self.bot, gid, "dead")
        if state is None:
            await ctx.send(
                f"💀 Role Đã Chết tự động ở server này: **{'TẮT ⛔' if disabled else 'BẬT ✅'}**\n"
                "Dùng `!dead_role on` / `!dead_role off` để đổi."
            )
            return

        key = state.strip().lower()
        if key in _ON:
            was_disabled = gcfg.enable_role_category(self.bot, gid, "dead")
            msg = (
                "✅ Đã **BẬT** role Đã Chết tự động cho server này. Nếu server chưa có role Đã Chết, "
                "chạy `/server_setup_roles` hoặc `/server_role_set dead @role`."
            )
            if not was_disabled:
                msg = "ℹ️ (Không đổi — công tắc đã BẬT từ trước.)\n" + msg
        elif key in _OFF:
            released = 0
            for member in ctx.guild.members:
                if not member.bot and await release_dead_role_for_member(self.bot, member):
                    released += 1
            gcfg.disable_role_category(self.bot, gid, "dead")
            msg = "⛔ Đã **TẮT** role Đã Chết tự động cho server này (các server khác không bị ảnh hưởng)."
            if released:
                msg += f"\n♻️ Đã gỡ role Đã Chết và trả lại role cũ cho **{released}** người đang chết."
            if disabled:
                msg = "ℹ️ (Không đổi — công tắc đã TẮT từ trước.)\n" + msg
        else:
            await ctx.send("❌ Chỉ nhận `on` hoặc `off`. Ví dụ: `!dead_role off`")
            return

        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(msg)

    # ---------------------------------------------------------------
    # 🔒 !dead_lock — bật/tắt KHOÁ LỆNH người cạn Sinh Mệnh Tuần, RIÊNG server đang gõ lệnh.
    # Chỉ ảnh hưởng khoá do cạn Sinh Mệnh Tuần (khoá Ăn Mòn giữ nguyên). Sinh Mệnh Tuần vẫn
    # tính chung mọi server — người chết vẫn "chết" ở server khác còn bật khoá.
    # ---------------------------------------------------------------
    @commands.command(
        name="dead_lock",
        help="[Admin] Bật/tắt khoá lệnh với người cạn Sinh Mệnh Tuần ở server này. Cú pháp: !dead_lock on|off (bỏ trống = xem)",
    )
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def dead_lock(self, ctx: commands.Context, state: str | None = None):
        gid = ctx.guild.id
        disabled = gcfg.is_death_lock_disabled(self.bot, gid)
        if state is None:
            await ctx.send(
                f"🔒 Khoá lệnh khi cạn Sinh Mệnh Tuần ở server này: **{'TẮT ⛔ (người chết vẫn dùng lệnh được)' if disabled else 'BẬT ✅'}**\n"
                "Dùng `!dead_lock on` / `!dead_lock off` để đổi."
            )
            return

        key = state.strip().lower()
        if key in _ON:
            gcfg.set_death_lock_enabled(self.bot, gid, True)
            msg = "✅ Đã **BẬT** khoá lệnh khi cạn Sinh Mệnh Tuần ở server này."
        elif key in _OFF:
            gcfg.set_death_lock_enabled(self.bot, gid, False)
            msg = (
                "⛔ Đã **TẮT** khoá lệnh khi cạn Sinh Mệnh Tuần ở server này — người chết vẫn dùng lệnh bình thường "
                "tại đây (khoá Ăn Mòn và các server khác không bị ảnh hưởng)."
            )
        else:
            await ctx.send("❌ Chỉ nhận `on` hoặc `off`. Ví dụ: `!dead_lock off`")
            return

        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(msg)

    @server_setup_roles.error
    @server_role_set.error
    @dead_role.error
    @dead_lock.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** (quyền Discord Administrator) mới dùng được lệnh này.")
            return
        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send("❌ Lệnh này chỉ dùng được trong server, không dùng được ở DM.")
            return
        raise error


async def setup(bot):
    await bot.add_cog(ServerSetupCog(bot))