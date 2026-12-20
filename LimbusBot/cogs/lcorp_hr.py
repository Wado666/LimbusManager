"""cogs/lcorp_hr.py

Lệnh Nhân Sự L Corp — `/lcorp_promote` (tuyển/thăng Cấp) và `/lcorp_fire` (đuổi, gỡ
toàn bộ role Cấp) — tách RIÊNG khỏi cogs/lcorp.py để không đụng vào file cog hiện có
của bạn, load độc lập qua main.py (xem hướng dẫn thêm "cogs.lcorp_hr" vào
setup_hook()).

⚠️ QUYỀN HẠN: CHỈ 2 loại người gọi được 2 lệnh này:
    1. Cấp `owner` trong game (role Discord khớp config.LCORP_RANK_OWNER_ROLE_ID) —
       xem core/lcorp_ranks.py::can_manage_ranks(). Director dù cao thứ 2 cũng
       KHÔNG được, đúng ý "chỉ 1 người đứng đầu duy nhất".
    2. Bot Owner thật (commands.is_owner() — CREATOR_ID/người sở hữu Application trên
       Discord Developer Portal) — LỚP DỰ PHÒNG để không bao giờ bị khoá hẳn ngoài hệ
       thống của chính mình nếu lỡ chưa cấu hình LCORP_RANK_OWNER_ROLE_ID, hoặc role
       Owner lỡ bị xoá nhầm khỏi server.

Việc gán/gỡ role Discord thật vẫn cần bot có quyền "Manage Roles" VÀ role của bot nằm
CAO HƠN toàn bộ 6 role Cấp trong danh sách Roles server — giống mọi role tự động khác
của bot (FIXER_ROLE_ID, CORRUPTED_ROLE_ID...), không có ngoại lệ riêng cho L Corp.
"""
import discord
from discord.ext import commands

import config
from core.lcorp_ranks import (
    RANK_ORDER, RANK_DISPLAY_NAMES, can_manage_ranks, member_rank, display_name,
)
from core import lcorp as lcorp_core
from core.corrosion_tiers import tier_display
from core.storage import save_state

# ⚠️ Trước bản sửa này, `rank` ở /lcorp_promote là 1 ô chọn (Slash Choice, RANK_CHOICES)
# nên gõ sai KHÔNG THỂ xảy ra. Giờ lệnh chỉ còn dạng prefix (`!lcorp_promote`, xem
# docstring cuối file) — người gõ tay có thể gõ sai key, nên _validate_rank() bên dưới
# tự kiểm tra thủ công thay cho phần Choice đã mất, báo rõ danh sách key hợp lệ nếu sai.
RANK_KEYS_DISPLAY = ", ".join(f"`{r}`" for r in RANK_ORDER)


class LCorpHRCog(commands.Cog):
    """Cog chứa lệnh tuyển (/lcorp_promote) và đuổi (/lcorp_fire) nhân viên L Corp."""

    def __init__(self, bot):
        self.bot = bot

    async def _check_permission(self, ctx: commands.Context) -> bool:
        """True nếu ctx.author đủ quyền quản lý nhân sự — xem docstring đầu file để
        biết 2 loại người được phép. Tự gửi luôn thông báo lỗi nếu KHÔNG đủ quyền, để
        2 lệnh bên dưới chỉ cần `if not await self._check_permission(ctx): return`."""
        if await ctx.bot.is_owner(ctx.author):
            return True
        if isinstance(ctx.author, discord.Member) and can_manage_ranks(ctx.author, bot=self.bot):
            return True
        await ctx.send(
            "❌ Chỉ **Owner** (Cấp cao nhất L Corp) mới dùng được lệnh này.",
            ephemeral=True,
        )
        return False

    @commands.command(
        name="lcorp_promote",
        help=(
            "[Owner] Tuyển hoặc thăng 1 người lên đúng Cấp Bậc chỉ định. "
            f"Cú pháp: !lcorp_promote @người rank — rank là 1 trong: {RANK_KEYS_DISPLAY}"
        ),
    )
    async def lcorp_promote(self, ctx: commands.Context, member: discord.Member, rank: str):
        if not await self._check_permission(ctx):
            return

        rank = rank.lower()
        if rank not in RANK_ORDER:
            await ctx.send(
                f"❌ Cấp `{rank}` không hợp lệ — chọn 1 trong: {RANK_KEYS_DISPLAY}.",
                ephemeral=True,
            )
            return

        from core import guild_config as gcfg
        role_id = gcfg.get_role_id(self.bot, ctx.guild.id, "lcorp_rank", rank)
        if not role_id:
            await ctx.send(
                f"❌ Cấp **{RANK_DISPLAY_NAMES.get(rank, rank)}** chưa có role cho server này — "
                "dùng `/server_setup_roles` để tự động tạo, hoặc `/server_role_set` để gán role "
                "có sẵn (category `lcorp_rank`).",
                ephemeral=True,
            )
            return

        role = ctx.guild.get_role(role_id)
        if role is None:
            await ctx.send(
                f"❌ Role Cấp **{RANK_DISPLAY_NAMES.get(rank, rank)}** (ID `{role_id}`) không "
                "tồn tại (đã bị xoá?) ở server này.",
                ephemeral=True,
            )
            return

        if role >= ctx.guild.me.top_role:
            await ctx.send(
                "❌ Role bot đang nằm THẤP HƠN hoặc BẰNG role Cấp này trong danh sách "
                "Roles server — Discord chặn gán. Kéo role bot lên cao hơn rồi thử lại.",
                ephemeral=True,
            )
            return

        try:
            await member.add_roles(
                role, reason=f"L Corp: {ctx.author} tuyển/thăng {member} lên {rank}."
            )
        except discord.HTTPException as e:
            await ctx.send(f"❌ Không gán được role: {e}", ephemeral=True)
            return

        await ctx.send(
            f"✅ Đã tuyển/thăng {member.mention} lên **{RANK_DISPLAY_NAMES.get(rank, rank)}**.\n"
            "*(Role Cấp cũ, nếu có, KHÔNG bị thu hồi tự động — dùng `/lcorp_fire` nếu "
            "muốn gỡ sạch trước khi gán Cấp mới, tránh 1 người giữ nhiều role Cấp cùng lúc.)*"
        )

    @commands.command(
        name="lcorp_fire",
        help="[Owner] Đuổi 1 người khỏi L Corp — gỡ TOÀN BỘ role Cấp Bậc họ đang giữ. Cú pháp: !lcorp_fire @người",
    )
    async def lcorp_fire(self, ctx: commands.Context, member: discord.Member):
        if not await self._check_permission(ctx):
            return

        current_rank = member_rank(member, bot=self.bot)
        if current_rank is None:
            await ctx.send(f"❌ {member.mention} hiện không phải nhân viên L Corp.", ephemeral=True)
            return

        # Gỡ TOÀN BỘ role Cấp họ đang giữ (đề phòng trường hợp lỡ có nhiều role Cấp
        # cùng lúc, xem ghi chú ở config.py::LCORP_RANK_ROLE_IDS) — không chỉ đúng
        # Cấp cao nhất mà member_rank() trả về.
        from core import guild_config as gcfg
        roles_to_remove = []
        for rank_key in RANK_ORDER:
            role_id = gcfg.get_role_id(self.bot, ctx.guild.id, "lcorp_rank", rank_key)
            if not role_id:
                continue
            role = ctx.guild.get_role(role_id)
            if role is not None and role in member.roles:
                roles_to_remove.append(role)

        removable = [r for r in roles_to_remove if r < ctx.guild.me.top_role]
        blocked = [r for r in roles_to_remove if r not in removable]

        if removable:
            try:
                await member.remove_roles(
                    *removable, reason=f"L Corp: {ctx.author} đuổi {member} khỏi L Corp."
                )
            except discord.HTTPException as e:
                await ctx.send(f"❌ Không gỡ được role: {e}", ephemeral=True)
                return

        msg = f"✅ Đã đuổi {member.mention} khỏi L Corp (gỡ {len(removable)} role Cấp)."
        if blocked:
            blocked_names = ", ".join(r.name for r in blocked)
            msg += (
                f"\n⚠️ KHÔNG gỡ được: {blocked_names} — role bot đang nằm thấp hơn/bằng "
                "role này, phải kéo role bot lên cao hơn rồi tự gỡ tay."
            )
        await ctx.send(msg)

    @commands.command(
        name="lcorp_resync_tiers",
        help="[Owner] Cập nhật ngược Cấp hồ sơ Quái/Boss Thoát Ra theo bảng id_key mới. Cú pháp: !lcorp_resync_tiers",
    )
    async def lcorp_resync_tiers(self, ctx: commands.Context):
        if not await self._check_permission(ctx):
            return

        changed = lcorp_core.resync_apoc_identity_tiers(self.bot)
        if not changed:
            await ctx.send(
                "✅ Không có hồ sơ nào cần cập nhật — mọi hồ sơ Quái/Boss Thoát Ra đã "
                "khớp đúng Cấp cố định theo `data/identity_tiers.py` (hoặc id_key của "
                "chúng chưa được xếp hạng ở đó)."
            )
            return

        save_state(self.bot)
        lines = [
            f"`#{abnormality_id}` {tier_display(old)} ➜ **{tier_display(new)}**"
            for abnormality_id, old, new in changed
        ]
        # Discord giới hạn 2000 ký tự/tin nhắn thường — cắt bớt nếu danh sách quá dài,
        # vẫn báo đúng tổng số đã đổi ở dòng đầu.
        body = "\n".join(lines[:30])
        if len(lines) > 30:
            body += f"\n… và {len(lines) - 30} hồ sơ khác."
        await ctx.send(f"✅ Đã cập nhật **{len(changed)}** hồ sơ:\n{body}")

    @lcorp_promote.error
    @lcorp_fire.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(LCorpHRCog(bot))