"""cogs/sword_path_god_cmds.py — LỆNH cho Cấp 7 "Thần Cấp" (Ngai Vàng).

cogs/sword_path_god.py chỉ có giao diện (nút/View), không có lệnh và không phải Cog. File này là Cog MỎNG bọc lại
đúng các hàm đó thành lệnh gõ được — để `/lenh` (core/prompt_command_registry.py) gọi hộ được:

    ngai_vang                 xem bảng Ngai Vàng (kèm nút Thách Đấu Thần... nếu bạn là Thánh/Thần)
    than_ke_vi <@người>       [Thủy Thần] chỉ định người kế vị
    than_nhuong <@người>      [Bắc Thần] nhường danh hiệu Bắc Thần (vẫn giữ ghế)
    than_mo_ghe               [Bắc Thần] đề nghị mở thêm ghế (cần mọi Bắc Thần đồng ý)
    than_thoai_vi             [Thần] thoái vị

Luật thật (quyền, ghế, đồng thuận...) vẫn do core/sword_path.py kiểm; file này không thêm luật nào.
PREFIX THUẦN (`!ngai_vang`...) — KHÔNG tốn slash slot (bot đã gần trần 100 lệnh slash).
Cần nạp trong main.py: "cogs.sword_path_god_cmds" (đặt SAU "cogs.sword_autotrain").
"""
from __future__ import annotations

import discord
from discord.ext import commands

from cogs import sword_path_god as god_ui
from core import sword_path as swp
from core.storage import save_state
from data import sword_path as sp
from data import sword_path_stage7 as s7

_NO_PING = discord.AllowedMentions.none()
_PING_USERS = discord.AllowedMentions(users=True)


class _Home:
    """Thay cho SwordPathHomeView khi mở Ngai Vàng bằng lệnh (ThroneView chỉ cần bot / class_key / owner / render)."""

    def __init__(self, bot, owner: discord.abc.User, class_key: str):
        self.bot, self.owner, self.class_key = bot, owner, class_key

    async def render(self, interaction: discord.Interaction) -> None:
        view = god_ui.ThroneView(self, self.owner)
        view.btn_back.disabled = True
        await interaction.response.edit_message(embed=god_ui.throne_embed(self.bot), view=view)


def _god_class_key(bot, user_id: int) -> str | None:
    """Trường phái kiếm đang ở Cấp 6+ của người chơi (ưu tiên Cấp cao hơn). None nếu chưa có."""
    rec = swp.get_record(bot, user_id, create=False)
    best, best_stage = None, 5
    for ck, cs in ((rec or {}).get("classes") or {}).items():
        stage = int((cs or {}).get("stage") or 1)
        if ck in sp.SWORD_PATH_CLASSES and stage > best_stage:
            best, best_stage = ck, stage
    return best


def _already_confirmed(ctx) -> bool:
    """/lenh đã hỏi [Xác nhận]/[Huỷ] trước khi chạy (ctx bị bọc bởi _StepContext) -> khỏi hỏi lần hai."""
    return getattr(ctx, "_ctx", None) is not None


class _AbdicateShim:
    def __init__(self, bot, owner):
        self.bot, self.owner = bot, owner


class SwordPathGodCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ------------------------------------------------------------ xem
    @commands.command(name="ngai_vang")
    @commands.guild_only()
    async def ngai_vang(self, ctx: commands.Context):
        embed = god_ui.throne_embed(self.bot)
        ck = _god_class_key(self.bot, ctx.author.id)
        if ck is None:
            return await ctx.send(embed=embed, allowed_mentions=_NO_PING)
        view = god_ui.ThroneView(_Home(self.bot, ctx.author, ck), ctx.author)
        view.btn_back.disabled = True        # không có trang Kiếm Đạo để quay lại khi mở bằng lệnh
        await ctx.send(embed=embed, view=view, allowed_mentions=_NO_PING)

    # ------------------------------------------------------------ Thủy Thần: chỉ định kế vị
    @commands.command(name="than_ke_vi")
    @commands.guild_only()
    async def than_ke_vi(self, ctx: commands.Context, member: discord.Member):
        if member.id == ctx.author.id or member.bot:
            return await ctx.send("❌ Hãy chọn một người chơi khác.")
        res = swp.designate_god_successor(self.bot, ctx.author.id, member.id)
        if not res.get("ok"):
            return await ctx.send(f"❌ {god_ui._reason(res)}")
        save_state(self.bot)
        await ctx.send(f"📜 Bạn đã chỉ định {member.mention} làm người kế vị.", allowed_mentions=_NO_PING)

    # ------------------------------------------------------------ Bắc Thần: nhường danh hiệu
    @commands.command(name="than_nhuong")
    @commands.guild_only()
    async def than_nhuong(self, ctx: commands.Context, member: discord.Member):
        if member.id == ctx.author.id or member.bot:
            return await ctx.send("❌ Hãy chọn một người chơi khác.")
        res = swp.grant_north_title(self.bot, ctx.author.id, member.id)
        if not res.get("ok"):
            return await ctx.send(f"❌ {god_ui._reason(res)}")
        save_state(self.bot)
        label = god_ui.seat_label(s7.NORTH_SCHOOL, res.get("ordinal"))
        await ctx.send(f"👑 {ctx.author.mention} đã nhường danh hiệu **{label}** cho {member.mention}!",
                       allowed_mentions=_PING_USERS)

    # ------------------------------------------------------------ Bắc Thần: mở thêm ghế
    @commands.command(name="than_mo_ghe")
    @commands.guild_only()
    async def than_mo_ghe(self, ctx: commands.Context):
        north = [s["user_id"] for s in swp.list_god_seats(self.bot).get(s7.NORTH_SCHOOL, [])]
        if ctx.author.id not in north:
            return await ctx.send(f"❌ {god_ui._REASON_TEXT['not_god']}")
        vote = god_ui._ExpandVote(self.bot, north, ctx.author.id)
        vote.message = await ctx.send(vote.prompt(), view=vote, allowed_mentions=_PING_USERS)
        if vote.approved >= set(north):      # chỉ có một Bắc Thần: tự đủ đồng thuận
            await vote.finish()

    # ------------------------------------------------------------ thoái vị
    @commands.command(name="than_thoai_vi")
    @commands.guild_only()
    async def than_thoai_vi(self, ctx: commands.Context):
        bot, uid = self.bot, ctx.author.id
        if s7.seat_of(swp._god_state(bot), uid) is None:
            return await ctx.send(f"❌ {god_ui._REASON_TEXT['not_god']}")
        if not _already_confirmed(ctx):
            return await ctx.send("Thoái vị là rời ngai vĩnh viễn. Bạn chắc chứ?",
                                  view=god_ui._ConfirmAbdicate(_AbdicateShim(bot, ctx.author)))
        res = swp.step_down_god(bot, uid, "abdicate")
        if not res.get("ok"):
            return await ctx.send(f"❌ {god_ui._reason(res)}")
        save_state(bot)
        extra = god_ui.seated_text(res.get("seated"))
        await ctx.send(f"🕊️ {ctx.author.mention} đã thoái vị." + (f"\n{extra}" if extra else ""),
                       allowed_mentions=_PING_USERS)


async def setup(bot: commands.Bot):
    await bot.add_cog(SwordPathGodCommands(bot))
