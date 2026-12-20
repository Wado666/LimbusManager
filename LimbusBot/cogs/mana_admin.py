"""cogs/mana_admin.py

Lệnh Admin `/mana_add` — cộng thẳng Mana (Ma Lực) cho 1 người chơi, dùng
core/user_level.py::admin_add_mana() (MỚI thêm) — kẹp trần theo Level của đúng người
đó (mana_cap_for_level()), giống hệt tinh thần `/hardcore_hp_add` (cogs/dungeon.py)
đã áp dụng cho Sinh Mệnh Tuần.

Dùng khi Admin muốn bù/thưởng Mana NGOÀI luồng hồi tự nhiên (core/user_level.py::
_apply_mana_regen() — CHỈ tự hồi khi Đói VÀ Khát (core/hunger.py) cùng đầy 100%, xem
docstring module đó) — VD sự kiện đặc biệt, hoặc hoàn lại Mana đã tốn oan do bug ở
`/kynang` (core/personal_skill_duel.py::cast_skill()).

Tách RIÊNG file, KHÔNG đụng bất kỳ Cog nào khác (đặc biệt KHÔNG đụng cog xử lý
`/kynang`/Đấu Ma Pháp) — load độc lập qua main.py::setup_hook() (thêm "cogs.mana_admin"
vào danh sách cog nạp), theo ĐÚNG quy ước cogs/heal_all.py, cogs/id_give.py,
cogs/lcorp_hr.py.

⚠️ QUYỀN HẠN: yêu cầu quyền Discord "Administrator" thật (`@commands.has_permissions`)
— đúng theo quy ước Admin hiện có cho các lệnh sửa số liệu trực tiếp kiểu này
(`/hardcore_hp_add`, `!heal_all`), KHÔNG cần Owner riêng như `/id_give` (Mana không
nhạy bằng việc cấp thẳng 1 Id vào Bộ Sưu Tập Gacha).
"""
import discord
from discord.ext import commands
from discord import app_commands

from core import user_level
from core.storage import save_state


class ManaAdminCog(commands.Cog):
    """Cog chứa lệnh /mana_add — [Admin] cộng thêm Mana cho 1 người chơi."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="mana_add",
        description="[Admin] Cộng thêm Mana cho 1 người chơi (kẹp trần theo Level).",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        member="Người được cộng Mana",
        amount="Số Mana muốn cộng thêm (bắt buộc, phải > 0)",
    )
    async def mana_add(self, ctx: commands.Context, member: discord.Member, amount: int):
        await ctx.defer()
        if amount <= 0:
            await ctx.send("❌ `amount` phải lớn hơn 0!", ephemeral=True)
            return

        before, cap = user_level.get_mana(self.bot, member.id)
        after, cap = user_level.admin_add_mana(self.bot, member.id, amount)
        try:
            save_state(self.bot)
        except Exception:
            pass

        capped_note = ""
        if after - before < amount:
            capped_note = "\n\n⚠️ Đã kẹp TRẦN — phần Mana dư (nếu có) không được cộng vào."

        embed = discord.Embed(
            title="🔮 [ADMIN] Cộng Mana",
            description=(
                f"Đã cộng thêm **{amount}** Mana cho {member.mention} (**{member.display_name}**).\n"
                f"`{before}/{cap}` ➜ `{after}/{cap}`"
                f"{capped_note}"
            ),
            color=0x3498DB,
        )
        await ctx.send(embed=embed)

    @mana_add.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send(
                "❌ Chỉ **Admin** (quyền Discord Administrator) mới dùng được lệnh này.",
                ephemeral=True,
            )
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(ManaAdminCog(bot))
