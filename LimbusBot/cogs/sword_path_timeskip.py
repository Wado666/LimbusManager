"""Admin command for deterministic sword-path timeskips."""
import discord
from discord.ext import commands

from core import sword_path
from core.storage import save_state
from data import sword_path as sword_data
from data.weapons import WEAPON_CLASSES


class SwordPathTimeskipCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(
        name="timeskip",
        help="[Admin] Bỏ qua ngày trong thế giới và mô phỏng luyện kiếm. Cú pháp: !timeskip @user <ngày> [class_key] [school_key]",
    )
    @commands.guild_only()
    @commands.has_permissions(administrator=True)
    async def timeskip(
        self,
        ctx: commands.Context,
        member: discord.Member,
        days: int,
        class_key: str | None = None,
        school_key: str | None = None,
    ):
        if days < 1 or days > sword_path.MAX_TIMESKIP_DAYS:
            return await ctx.send(
                f"❌ Số ngày phải từ 1 đến {sword_path.MAX_TIMESKIP_DAYS:,} (10 năm)."
            )
        if class_key is not None and class_key not in sword_data.SWORD_PATH_CLASSES:
            keys = ", ".join(sorted(sword_data.SWORD_PATH_CLASSES))
            return await ctx.send(f"❌ `class_key` không hợp lệ. Chọn: `{keys}`.")
        if school_key is not None and school_key not in sword_data.SWORD_SCHOOLS:
            keys = ", ".join(sword_data.SWORD_SCHOOLS)
            return await ctx.send(f"❌ `school_key` không hợp lệ. Chọn: `{keys}`.")

        await ctx.defer()
        result = sword_path.timeskip_training(
            self.bot, member.id, days, class_key=class_key, school_key=school_key,
        )
        if not result["ok"]:
            if result["reason"] == "no_training":
                return await ctx.send(
                    f"❌ {member.mention} chưa có buổi luyện kiếm nào để tiếp tục. "
                    "Hãy mở Kiếm Đạo trong Hồn Thư và luyện ít nhất một buổi trước."
                )
            if result["reason"] == "lifespan_exhausted":
                return await ctx.send(f"❌ Tuổi Thọ Hồn Thư của {member.mention} đã cạn, không thể timeskip thêm.")
            return await ctx.send(f"❌ Timeskip thất bại: `{result['reason']}`.")

        save_state(self.bot)
        school_name = sword_data.SWORD_SCHOOLS[result["school"]]["name"] if result["stage"] >= 3 else "chưa chọn (từ Thượng Cấp)"
        stage = sword_data.get_stage(result["stage"])
        stage_name = stage["name"] if stage else f"Cấp {result['stage']}"
        embed = discord.Embed(
            title="⌛ Timeskip Hoàn Tất",
            description=(
                f"{member.mention}: **{result['days']:,} ngày** trôi qua, "
                f"mô phỏng **{result['sessions']:,} buổi luyện**.\n"
                f"Trường phái: **{WEAPON_CLASSES[result['class_key']]['display_name']}** · "
                f"Lưu phái: **{school_name}**\n"
                f"Hiện tại: **{stage_name}**, {result['xp']:.0f}/{result['required']:.0f} XP · "
                f"MPKK: **{'Đã thức tỉnh' if result['awakened'] else 'Chưa thức tỉnh'}**\n"
                f"Tuổi thọ Hồn Thư cũng đã trôi qua {result['days']:,} ngày thế giới."
                + ("\n⏳ Bị cắt ngắn vì Tuổi Thọ không còn đủ ngày." if result.get("capped_by_lifespan") else "")
            ),
            color=0xC9A24B,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(SwordPathTimeskipCog(bot))
