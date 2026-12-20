"""cogs/lcorp_work_actions.py

3 lệnh HÀNH ĐỘNG CHỦ ĐỘNG mới cho 3/4 nhóm Công Việc L Corp — `/lcorp_feed`
(Instinct), `/lcorp_survey` (Insight), `/lcorp_bond` (Attachment). Nhóm còn lại,
Repression, ĐÃ có hành động chủ động riêng từ trước (`/lcorp_suppress`, xem
core/lcorp.py::suppress_containment() + cogs/lcorp.py) nên KHÔNG lặp lại ở đây.

Tách RIÊNG file, KHÔNG đụng cogs/lcorp.py hiện có — load độc lập qua
main.py::setup_hook() (thêm "cogs.lcorp_work_actions" vào danh sách cog nạp), theo
ĐÚNG quy ước cogs/lcorp_hr.py, cogs/lcorp_employee.py, cogs/lcorp_captive.py.

Logic RNG/tác động thật nằm ở core/lcorp.py::attempt_instinct_feed() /
attempt_insight_survey() / attempt_attachment_bond() — module này chỉ lo permission
gate (đủ Cấp L Corp theo Nhãn Quản Thúc, xem core/lcorp_ranks.py) + build embed kết
quả, KHÔNG tự tính toán gì.

⚠️ QUYỀN HẠN: giống mọi lệnh /lcorp_* khác (xem core/lcorp_ranks.py) — người gọi PHẢI
đủ Cấp L Corp tương ứng Nhãn Quản Thúc (containment) của Dị Thường đó (Trainee chỉ đụng
Safe, Director mới đụng Apollyon). Ngoài ra, mỗi lệnh còn đòi hỏi thêm 1 điều kiện
riêng: người gọi phải ĐANG được `/lcorp_assign` vào ĐÚNG nhóm Công Việc tương ứng của
Dị Thường đó (Instinct/Insight/Attachment) — core/lcorp.py tự kiểm tra và trả về None
nếu không đúng, module này chỉ hiển thị lỗi cho rõ ràng.
"""
import discord
from discord.ext import commands
from discord import app_commands

from core import lcorp as lcorp_core
from core import lcorp_ranks
from core.storage import save_state

COLOR_LCORP = 0x5D4E8C


def _fmt_seconds(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}p{secs:02d}s" if secs else f"{minutes} phút"


def _panic_line(panic: dict | None) -> str:
    """1 dòng bổ sung mô tả cơn Hoảng Loạn (core/lcorp_employees.py::trigger_panic_event())
    — trả về chuỗi rỗng nếu `panic` là None (VD người gọi chưa từng có hồ sơ Đức Hạnh,
    xem docstring trigger_panic_event()), để nơi gọi nối thẳng vào message mà không cần
    tự kiểm tra None riêng."""
    if panic is None:
        return ""
    return (
        f"\n{panic['name']} *(Cấp {panic['level']})* — {panic['flavor']}\n"
        f"⏳ Cơn hoảng loạn đã đẩy nhanh tiến trình leo Tầng Breach thêm "
        f"**~{round(panic['shock_hours'] * 60)} phút**."
    )


class LCorpWorkActionsCog(commands.Cog):
    """Cog chứa 3 lệnh hành động chủ động: /lcorp_feed, /lcorp_survey, /lcorp_bond."""

    def __init__(self, bot):
        self.bot = bot

    # ---------------------------------------------------------------
    async def _resolve_and_gate(self, ctx: commands.Context, abnormality_id: int,
                                  work_type: str, work_display: str) -> lcorp_core.Abnormality | None:
        """Tra Dị Thường + kiểm tra Cấp L Corp — tự gửi lỗi và trả None nếu KHÔNG hợp
        lệ, để 3 lệnh bên dưới chỉ cần `ab = await self._resolve_and_gate(...); if ab
        is None: return`. KHÔNG kiểm tra "có đứng đúng nhóm hay không" ở đây — việc đó
        core/lcorp.py tự kiểm (trả None), 3 lệnh bên dưới tự phân biệt lý do."""
        ab = lcorp_core.get_abnormality(self.bot, abnormality_id)
        if ab is None:
            await ctx.send(f"❌ Không tìm thấy hồ sơ Dị Thường `#{abnormality_id}`.", ephemeral=True)
            return None

        if not isinstance(ctx.author, discord.Member) or not lcorp_ranks.has_clearance(ctx.author, ab.containment, bot=self.bot):
            min_rank = lcorp_ranks.min_rank_for_containment(ab.containment)
            await ctx.send(
                f"❌ Bạn cần ÍT NHẤT Cấp **{lcorp_ranks.RANK_DISPLAY_NAMES.get(min_rank, min_rank)}** "
                f"để thao tác với hồ sơ Nhãn **{lcorp_core.containment_display(ab.containment)}** này.",
                ephemeral=True,
            )
            return None

        if ab.breached:
            await ctx.send(
                f"❌ **{ab.display_name}** hiện ĐANG Vượt Ngục — dùng `/lcorp_recapture` trước đã, "
                f"{work_display} không có tác dụng gì lúc này.",
                ephemeral=True,
            )
            return None

        return ab

    # ---------------------------------------------------------------
    # 🍗 Instinct — /lcorp_feed
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_feed",
        description="[Instinct] Cho ăn/uống ngay 1 Dị Thường đang giữ — thưởng tức thời 1 khoản Enke.",
    )
    @app_commands.describe(abnormality_id="ID hồ sơ Dị Thường (xem /lcorp_list)")
    async def lcorp_feed(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._resolve_and_gate(ctx, abnormality_id, "instinct", "🍗 Cho Ăn")
        if ab is None:
            return

        result = lcorp_core.attempt_instinct_feed(self.bot, abnormality_id, ctx.author.id)
        if result is None:
            await ctx.send(
                f"❌ Bạn hiện KHÔNG đứng nhóm **Instinct** của **{ab.display_name}** — "
                "dùng `/lcorp_assign` trước đã.",
                ephemeral=True,
            )
            return

        if not result["ready"]:
            if result["just_breached"]:
                await ctx.send(
                    f"⚠️ **{ab.display_name}** VỪA Vượt Ngục ngay lúc bạn định cho ăn — huỷ thao tác!"
                    f"{_panic_line(result.get('panic'))}"
                )
                return
            await ctx.send(
                f"⏳ Chưa hồi phục — thử lại sau **{_fmt_seconds(result['cooldown_seconds'])}**.",
                ephemeral=True,
            )
            return

        save_state(self.bot)
        embed = discord.Embed(
            title="🍗 Đáp Ứng Nhu Cầu Sinh Học",
            description=(
                f"{ctx.author.mention} vừa cho **{ab.display_name}** ăn/uống — dị thể có vẻ dễ chịu hơn hẳn."
            ),
            color=COLOR_LCORP,
        )
        embed.add_field(name="⚗️ Enke Thưởng Tức Thời", value=f"**+{result['enke_bonus']}**", inline=True)
        embed.add_field(
            name="📦 Enke Đang Chờ Thu",
            value=f"`{round(result['pending_enke'])}` (dùng `/lcorp_collect` để hốt về ví)",
            inline=True,
        )
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # 🛠️ Insight — /lcorp_survey
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_survey",
        description="[Insight] Khảo sát + tu sửa buồng quản thúc ngay — hồi thẳng Stability, luôn thành công.",
    )
    @app_commands.describe(abnormality_id="ID hồ sơ Dị Thường (xem /lcorp_list)")
    async def lcorp_survey(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._resolve_and_gate(ctx, abnormality_id, "insight", "🛠️ Khảo Sát")
        if ab is None:
            return

        result = lcorp_core.attempt_insight_survey(self.bot, abnormality_id, ctx.author.id)
        if result is None:
            await ctx.send(
                f"❌ Bạn hiện KHÔNG đứng nhóm **Insight** của **{ab.display_name}** — "
                "dùng `/lcorp_assign` trước đã.",
                ephemeral=True,
            )
            return

        if not result["ready"]:
            if result["just_breached"]:
                await ctx.send(
                    f"⚠️ **{ab.display_name}** VỪA Vượt Ngục ngay lúc bạn định khảo sát — huỷ thao tác!"
                    f"{_panic_line(result.get('panic'))}"
                )
                return
            await ctx.send(
                f"⏳ Chưa hồi phục — thử lại sau **{_fmt_seconds(result['cooldown_seconds'])}**.",
                ephemeral=True,
            )
            return

        save_state(self.bot)
        embed = discord.Embed(
            title="🛠️ Cải Thiện Môi Trường Sống",
            description=(
                f"{ctx.author.mention} vừa khảo sát + tu sửa buồng quản thúc của **{ab.display_name}** — "
                "môi trường sống dễ chịu hơn giúp ổn định lại tinh thần dị thể."
            ),
            color=COLOR_LCORP,
        )
        embed.add_field(name="🧭 Stability", value=lcorp_core.stability_bar(ab), inline=False)
        embed.add_field(name="📈 Thay Đổi", value=f"+{round(result['delta'], 1)}", inline=True)
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # 🤝 Attachment — /lcorp_bond
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_bond",
        description="[Attachment] Giao tiếp/gắn kết với Dị Thường — hồi nhẹ Stability, có thể giúp nạn nhân thoát ngục.",
    )
    @app_commands.describe(abnormality_id="ID hồ sơ Dị Thường (xem /lcorp_list)")
    async def lcorp_bond(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._resolve_and_gate(ctx, abnormality_id, "attachment", "🤝 Gắn Kết")
        if ab is None:
            return

        result = lcorp_core.attempt_attachment_bond(self.bot, abnormality_id, ctx.author.id)
        if result is None:
            await ctx.send(
                f"❌ Bạn hiện KHÔNG đứng nhóm **Attachment** của **{ab.display_name}** — "
                "dùng `/lcorp_assign` trước đã.",
                ephemeral=True,
            )
            return

        if not result["ready"]:
            if result["just_breached"]:
                await ctx.send(
                    f"⚠️ **{ab.display_name}** VỪA Vượt Ngục ngay lúc bạn định gắn kết — huỷ thao tác!"
                    f"{_panic_line(result.get('panic'))}"
                )
                return
            await ctx.send(
                f"⏳ Chưa hồi phục — thử lại sau **{_fmt_seconds(result['cooldown_seconds'])}**.",
                ephemeral=True,
            )
            return

        save_state(self.bot)
        embed = discord.Embed(
            title="🤝 Giao Tiếp Với Dị Thể",
            description=f"{ctx.author.mention} vừa dành thời gian gắn kết với **{ab.display_name}**.",
            color=COLOR_LCORP,
        )
        embed.add_field(name="🧭 Stability", value=lcorp_core.stability_bar(ab), inline=False)
        embed.add_field(name="📈 Thay Đổi", value=f"+{round(result['stability_delta'], 1)}", inline=True)

        if result["captive_resolve"] is not None:
            embed.add_field(
                name="🔓 Ý Chí Phản Kháng (Nạn Nhân Thật)",
                value=(
                    f"+{result['captive_gain']} — {lcorp_core.captive_resolve_bar(ab)}\n"
                    "*(Gắn kết với bản sao dị thường cũng gián tiếp tiếp thêm ý chí cho "
                    "chính nạn nhân đang bị giam.)*"
                ),
                inline=False,
            )
            if result["captive_escaped"]:
                embed.add_field(
                    name="🎉 Thoát Ngục!",
                    value=f"<@{ab.source_user_id}> vừa **THOÁT KHỎI Phòng Quản Thúc** nhờ cuộc gắn kết này!",
                    inline=False,
                )

        await ctx.send(embed=embed)

    @lcorp_feed.error
    @lcorp_survey.error
    @lcorp_bond.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ ID hồ sơ Dị Thường phải là 1 số nguyên (xem `/lcorp_list`).", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(LCorpWorkActionsCog(bot))