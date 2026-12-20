"""cogs/lcorp_employee.py

Lệnh `/lcorp_employee` — xem 4 chỉ số Đức Hạnh (Fortitude/Prudence/Temperance/Justice,
core/lcorp_employees.py MỚI) của CHÍNH mình hoặc 1 nhân viên L Corp khác.

Tách RIÊNG file, KHÔNG đụng cogs/lcorp.py hiện có — load độc lập qua
main.py::setup_hook() (thêm "cogs.lcorp_employee" vào danh sách cog nạp), theo ĐÚNG quy
ước cogs/lcorp_hr.py, cogs/lcorp_captive.py, cogs/heal_all.py.

⚠️ 4 chỉ số này TỰ động lên theo thời gian THẬT làm ĐÚNG loại việc tương ứng khi đang
được `/lcorp_assign` (Instinct/Insight/Attachment/Repression) — KHÔNG có lệnh nào ở đây
để "cày tay"/set thủ công, xem docstring core/lcorp_employees.py::gain_virtue_xp()
(được gọi từ core/lcorp.py::_tick(), không phải từ Cog này).
"""
import discord
from discord.ext import commands

from config import COLOR_EQUIP
from core import lcorp_employees
from core import lcorp as lcorp_core
from core import lcorp_ranks
from core.ui_helpers import add_field_chunked


class LCorpEmployeeCog(commands.Cog):
    """Cog chứa lệnh /lcorp_employee — xem hồ sơ 4 Đức Hạnh của 1 nhân viên L Corp."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="lcorp_employee",
        description="Xem 4 chỉ số Đức Hạnh (Fortitude/Prudence/Temperance/Justice) của 1 nhân viên L Corp.",
    )
    async def lcorp_employee(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author

        # 🩹 BACKFILL — nếu đã có hồ sơ (is_employee) HOẶC đang đứng tên nhân viên ở
        # BẤT KỲ Dị Thường nào (kể cả đã /lcorp_assign TỪ TRƯỚC khi tính năng 4 Đức
        # Hạnh tồn tại, nên hồ sơ chưa kịp tự tạo qua tick — xem docstring
        # is_currently_assigned_anywhere()) -> coi là nhân viên hợp lệ, và
        # get_employee_stats() sẽ TỰ tạo hồ sơ ở sàn ngay nếu vẫn chưa có, không cần
        # đợi thêm 1 lần tick nào nữa.
        has_profile = lcorp_employees.is_employee(self.bot, target.id)
        currently_assigned = lcorp_core.is_currently_assigned_anywhere(self.bot, target.id)

        if not has_profile and not currently_assigned:
            who = "Bạn" if target.id == ctx.author.id else target.mention
            await ctx.send(
                f"📋 {who} chưa từng được `/lcorp_assign` vào bất kỳ Dị Thường nào — "
                "chưa có hồ sơ 4 Đức Hạnh nào để xem. Nhận việc ở 1 Dị Thường đang được "
                "quản thúc để bắt đầu tích luỹ."
            )
            return

        lcorp_employees.get_employee_stats(self.bot, target.id)  # tạo hồ sơ nếu backfill

        embed = discord.Embed(
            title=f"📋 Hồ Sơ Nhân Viên — {target.display_name}",
            description=(
                "4 chỉ số Đức Hạnh lên dần theo THỜI GIAN THẬT đang được `/lcorp_assign` "
                "làm ĐÚNG loại việc tương ứng (Instinct→Fortitude, Insight→Prudence, "
                "Attachment→Temperance, Repression→Justice) — càng chuyên 1 nhóm việc, "
                "chỉ số đó càng lên nhanh, và hiệu ứng của nó càng rõ.\n"
                f"{lcorp_employees.agent_level_display(self.bot, target.id)} "
                "*(tổng cộng dồn Cấp I~V/EX của cả 4 Đức Hạnh — THUẦN hiển thị, không mở "
                "khoá thêm quyền hạn gì, quyền dùng lệnh /lcorp_* vẫn tính theo Cấp Bậc "
                "riêng ở `/lcorp_employee_list`).*"
            ),
            color=COLOR_EQUIP,
        )
        for line in lcorp_employees.employee_stats_lines(self.bot, target.id):
            name, value = line.split("\n", 1)
            embed.add_field(name=name, value=value, inline=False)

        embed.set_thumbnail(url=target.display_avatar.url)
        embed.set_footer(text="Dùng /lcorp_assign để nhận việc và bắt đầu (hoặc tiếp tục) tích luỹ.")
        await ctx.send(embed=embed)


    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !lcorp_employee_list)
    # để giải phóng 1 slash slot — lệnh XEM danh sách toàn bộ, ít cần bằng /lcorp_employee
    # (xem 1 người) vốn dùng thường xuyên hơn hẳn.
    @commands.command(
        name="lcorp_employee_list",
        help="Xem danh sách TOÀN BỘ nhân viên L Corp hiện có, gom theo Cấp Bậc.",
    )
    @commands.guild_only()
    async def lcorp_employee_list(self, ctx: commands.Context):
        # "Nhân viên" ở đây = đã CÓ ÍT NHẤT 1 role Cấp Bậc thật (core/lcorp_ranks.py::
        # is_lcorp_employee(), khớp ĐÚNG định nghĩa /lcorp_promote dùng để tuyển) — KHÁC
        # với "đã có hồ sơ 4 Đức Hạnh" (lcorp_employees.is_employee()), vì 1 người có thể
        # đã /lcorp_assign làm việc (có hồ sơ Đức Hạnh) nhưng CHƯA từng được tuyển Cấp
        # Bậc chính thức — /lcorp_employee (xem 1 người) vẫn hiện được cho case đó qua
        # backfill, nhưng danh sách TỔNG QUAN này chỉ liệt kê đúng nhân viên CHÍNH THỨC,
        # tránh liệt kê nhầm người ngoài lỡ có hồ sơ Đức Hạnh cũ.
        members = [m for m in ctx.guild.members if not m.bot and lcorp_ranks.is_lcorp_employee(m, bot=self.bot)]

        embed = discord.Embed(
            title="📋 Danh Sách Nhân Viên L Corp",
            color=COLOR_EQUIP,
        )

        if not members:
            embed.description = (
                "_(Chưa có ai được tuyển — dùng `/lcorp_promote` để tuyển người đầu tiên. "
                "Chỉ Owner (Cấp cao nhất L Corp) mới dùng được lệnh đó.)_"
            )
            await ctx.send(embed=embed)
            return

        # Gom theo Cấp Bậc, CAO -> THẤP (Owner/Director hiện trước) — trong cùng 1 Cấp,
        # sắp theo Đức Hạnh trung bình GIẢM DẦN (average_virtue_score(), xem
        # core/lcorp_employees.py) để người "kỳ cựu/chuyên sâu" nhất của Cấp đó nổi lên
        # đầu danh sách.
        by_rank: dict[str, list[discord.Member]] = {}
        for m in members:
            rank = lcorp_ranks.member_rank(m, bot=self.bot)
            by_rank.setdefault(rank, []).append(m)

        for rank in reversed(lcorp_ranks.RANK_ORDER):
            group = by_rank.get(rank)
            if not group:
                continue
            group.sort(key=lambda m: lcorp_employees.average_virtue_score(self.bot, m.id), reverse=True)
            lines = [
                f"{m.mention} — {lcorp_employees.agent_level_display(self.bot, m.id)} "
                f"(Đức Hạnh TB **{round(lcorp_employees.average_virtue_score(self.bot, m.id))}/100**)"
                for m in group
            ]
            add_field_chunked(
                embed,
                f"{lcorp_ranks.RANK_DISPLAY_NAMES.get(rank, rank)} ({len(group)})",
                "\n".join(lines),
            )

        embed.set_footer(
            text=(
                f"Tổng {len(members)} nhân viên · Cấp Bậc do Owner tự tay tuyển/thăng qua "
                "/lcorp_promote (KHÔNG tự động), Đức Hạnh tự lên qua /lcorp_assign làm việc. "
                "Dùng /lcorp_employee @ai_đó để xem chi tiết 4 chỉ số của 1 người."
            )
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(LCorpEmployeeCog(bot))