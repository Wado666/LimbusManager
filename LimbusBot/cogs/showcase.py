"""cogs/showcase.py

Lệnh PREFIX liệt kê các server mà bot đang ở: `!showcase` (alias `!servers`, `!guilds`).
Chỉ OWNER bot dùng được (danh sách server là thông tin riêng, không để người lạ xem).

  !showcase            -> danh sách tất cả server, sắp theo số thành viên, lật trang bằng ◀ ▶
  !showcase <từ khoá>  -> lọc theo tên server (không phân biệt hoa/thường)
  !showcase info <id>  -> chi tiết 1 server (chủ server, kênh, role, ngày bot vào, ảnh icon)

Nạp bằng cách thêm "cogs.showcase" vào danh sách extension trong main.py::setup_hook(), giống cogs/id_lookup.py.
"""
import discord
from discord.ext import commands

PER_PAGE = 10


class ShowcaseView(discord.ui.View):
    def __init__(self, pages: list[discord.Embed], owner_id: int):
        super().__init__(timeout=300)
        self.pages, self.owner_id, self.i, self.message = pages, owner_id, 0, None
        if len(pages) <= 1:
            self.clear_items()
        else:
            self._sync()

    def _sync(self):
        self.prev.disabled = self.i <= 0
        self.next.disabled = self.i >= len(self.pages) - 1

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("❌ Chỉ người gọi lệnh mới lật trang được!", ephemeral=True)
            return False
        return True

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def prev(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.i = max(0, self.i - 1)
        self._sync()
        await interaction.response.edit_message(embed=self.pages[self.i], view=self)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.i = min(len(self.pages) - 1, self.i + 1)
        self._sync()
        await interaction.response.edit_message(embed=self.pages[self.i], view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass


class ShowcaseCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _pages(self, guilds: list[discord.Guild], title: str) -> list[discord.Embed]:
        total_members = sum(g.member_count or 0 for g in guilds)
        pages = []
        chunks = [guilds[i:i + PER_PAGE] for i in range(0, len(guilds), PER_PAGE)] or [[]]
        for n, chunk in enumerate(chunks, 1):
            lines = []
            for idx, g in enumerate(chunk, (n - 1) * PER_PAGE + 1):
                lines.append(f"`{idx:>2}.` **{g.name}** — 👥 {g.member_count or '?'} · 🆔 `{g.id}`")
            emb = discord.Embed(title=title, description="\n".join(lines) or "Không có server nào khớp.", color=0x5865F2)
            emb.set_footer(text=f"Trang {n}/{len(chunks)} · {len(guilds)} server · tổng {total_members} thành viên · !showcase info <id> để xem chi tiết")
            pages.append(emb)
        return pages

    @commands.command(name="showcase", aliases=["servers", "guilds"], help="(Owner) Danh sách server bot đang ở")
    @commands.is_owner()
    async def showcase(self, ctx: commands.Context, *, query: str = ""):
        query = query.strip()
        if query.lower().startswith("info"):
            return await self._info(ctx, query[4:].strip())
        guilds = sorted(self.bot.guilds, key=lambda g: g.member_count or 0, reverse=True)
        if query:
            guilds = [g for g in guilds if query.lower() in g.name.lower()]
        title = f"🌐 Bot đang ở {len(self.bot.guilds)} server" + (f" · lọc “{query}”" if query else "")
        pages = self._pages(guilds, title)
        view = ShowcaseView(pages, ctx.author.id)
        view.message = await ctx.send(embed=pages[0], view=view if view.children else None)

    async def _info(self, ctx: commands.Context, arg: str):
        if not arg.isdigit():
            return await ctx.send("❌ Cú pháp: `!showcase info <id server>`")
        g = self.bot.get_guild(int(arg))
        if g is None:
            return await ctx.send("❌ Bot không ở server có ID này.")
        emb = discord.Embed(title=f"🌐 {g.name}", color=0x5865F2)
        emb.add_field(name="🆔 ID", value=f"`{g.id}`", inline=True)
        emb.add_field(name="👑 Chủ server", value=f"{g.owner} (`{g.owner_id}`)" if g.owner else f"`{g.owner_id}`", inline=True)
        emb.add_field(name="👥 Thành viên", value=str(g.member_count or "?"), inline=True)
        emb.add_field(name="💬 Kênh", value=f"{len(g.text_channels)} chữ · {len(g.voice_channels)} thoại", inline=True)
        emb.add_field(name="🎭 Role", value=str(len(g.roles)), inline=True)
        emb.add_field(name="📅 Tạo", value=discord.utils.format_dt(g.created_at, "D"), inline=True)
        me = g.me
        if me and me.joined_at:
            emb.add_field(name="🤖 Bot vào", value=discord.utils.format_dt(me.joined_at, "R"), inline=True)
        if g.icon:
            emb.set_thumbnail(url=g.icon.url)
        await ctx.send(embed=emb)

    @showcase.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.NotOwner):
            return await ctx.send("❌ Lệnh này chỉ dành cho chủ bot.")
        raise error


async def setup(bot):
    await bot.add_cog(ShowcaseCog(bot))
