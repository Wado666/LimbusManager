"""cogs/duel_channels.py

Lệnh Admin `/duel_add_channel` / `/duel_remove_channel` / `/duel_list_channels` — đăng
ký NHIỀU kênh Discord thật cho 1 bản đồ (`map_key`, data/channel_maps.py) của Đấu Ma
Pháp (`!move`, `!atk`... — cogs/personal_skills.py), RIÊNG CHO TỪNG SERVER, mirror ĐÚNG
cơ chế `/apoc_add_channel` của cogs/apocalypse.py (Đợt Tràn Ô Nhiễm).

⚠️ KHÁC với cách cũ (`.env` -> `config.FIELD_CHANNEL_IDS`, CHỈ 1 kênh CỐ ĐỊNH/map cho
CẢ BOT — dùng chung 1 server): lệnh ở đây lưu 1 POOL nhiều kênh/map_key, RIÊNG cho từng
server (xem core/guild_config.py::duel_map_channels) — Admin server nào cũng tự add
được kênh của server mình, KHÔNG cần sửa `.env`/restart bot. `.env` cũ (nếu server
chính của bạn đã cấu hình) VẪN còn tác dụng làm fallback cuối cùng qua
`core/guild_config.py::resolve_map_key_for_channel()` — không mất gì đã có.

⚠️ TÍCH HỢP: module `core/guild_config.py::resolve_map_key_for_channel(bot, guild_id,
channel_id)` là điểm tra cứu DUY NHẤT nên dùng ở logic combat Đấu Ma Pháp
(cogs/personal_skills.py) để biết 1 kênh thuộc map nào — Cog này CHỈ lo phần đăng ký
(CRUD pool), không tự đụng vào file combat.

Tách RIÊNG file, KHÔNG đụng Cog nào khác — load qua main.py::setup_hook() (thêm
"cogs.duel_channels" vào danh sách nạp), theo ĐÚNG quy ước cogs/apocalypse.py,
cogs/server_setup.py.
"""
import discord
from discord.ext import commands
from discord import app_commands

from core import guild_config as gcfg
from core.storage import save_state
from data.channel_maps import CHANNEL_MAP_KEYS, get_channel_map


def _map_display(map_key: str) -> str:
    chan_map = get_channel_map(map_key)
    return chan_map.display_name if chan_map is not None else map_key


def _map_choices() -> list[app_commands.Choice[str]]:
    return [app_commands.Choice(name=_map_display(k), value=k) for k in CHANNEL_MAP_KEYS][:25]


def _parse_channel_mentions(ctx: commands.Context, text: str) -> list[discord.abc.GuildChannel]:
    """Lặp lại ĐÚNG helper cogs/apocalypse.py::_parse_channel_mentions() — tag (#kênh)
    NHIỀU kênh liền nhau, lọc đúng kênh THẬT trong CÙNG guild với `ctx`."""
    if not ctx.guild:
        return []
    targets = []
    for ch in ctx.message.channel_mentions if ctx.message else []:
        if ch.guild and ch.guild.id == ctx.guild.id:
            targets.append(ch)
    return targets


class DuelChannelsCog(commands.Cog):
    """Cog chứa /duel_add_channel, /duel_remove_channel, /duel_list_channels — pool
    kênh Đấu Ma Pháp RIÊNG theo server, cho từng map_key."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="duel_add_channel",
        description="[Admin] Đăng ký 1 HOẶC NHIỀU kênh cho 1 bản đồ Đấu Ma Pháp (RIÊNG cho server này).",
    )
    @app_commands.describe(
        map_key="Bản đồ muốn thêm kênh vào",
        channels="Tag (#kênh) NHIỀU kênh liền nhau cách bởi dấu cách, hoặc bỏ trống = kênh đang gõ lệnh",
    )
    @app_commands.choices(map_key=_map_choices())
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def duel_add_channel(self, ctx: commands.Context, map_key: str, *, channels: str = ""):
        if get_channel_map(map_key) is None:
            valid = ", ".join(f"`{k}`" for k in CHANNEL_MAP_KEYS)
            await ctx.send(f"❌ `map_key` `{map_key}` không hợp lệ — chọn 1 trong: {valid}")
            return

        targets = _parse_channel_mentions(ctx, channels)
        if not targets:
            targets = [ctx.channel]

        added, already = [], []
        for target in targets:
            if gcfg.add_duel_channel(self.bot, ctx.guild.id, map_key, target.id):
                added.append(target)
            else:
                already.append(target)

        try:
            save_state(self.bot)
        except Exception:
            pass

        lines = [f"🗺️ Bản đồ: **{_map_display(map_key)}**"]
        if added:
            lines.append("✅ Đã thêm: " + ", ".join(t.mention for t in added))
        if already:
            lines.append("⚠️ Đã có sẵn trong pool (bỏ qua): " + ", ".join(t.mention for t in already))
        pool_size = len(gcfg.get_duel_channel_pool(self.bot, ctx.guild.id, map_key))
        lines.append(f"📊 Pool bản đồ này hiện có **{pool_size}** kênh.")
        await ctx.send("\n".join(lines))

    @commands.hybrid_command(
        name="duel_remove_channel",
        description="[Admin] Gỡ 1 HOẶC NHIỀU kênh khỏi pool của 1 bản đồ Đấu Ma Pháp.",
    )
    @app_commands.describe(
        map_key="Bản đồ muốn gỡ kênh",
        channels="Tag (#kênh) NHIỀU kênh liền nhau cách bởi dấu cách, hoặc bỏ trống = kênh đang gõ lệnh",
    )
    @app_commands.choices(map_key=_map_choices())
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def duel_remove_channel(self, ctx: commands.Context, map_key: str, *, channels: str = ""):
        if get_channel_map(map_key) is None:
            valid = ", ".join(f"`{k}`" for k in CHANNEL_MAP_KEYS)
            await ctx.send(f"❌ `map_key` `{map_key}` không hợp lệ — chọn 1 trong: {valid}")
            return

        targets = _parse_channel_mentions(ctx, channels)
        if not targets:
            targets = [ctx.channel]

        removed, missing = [], []
        for target in targets:
            if gcfg.remove_duel_channel(self.bot, ctx.guild.id, map_key, target.id):
                removed.append(target)
            else:
                missing.append(target)

        try:
            save_state(self.bot)
        except Exception:
            pass

        lines = [f"🗺️ Bản đồ: **{_map_display(map_key)}**"]
        if removed:
            lines.append("✅ Đã gỡ: " + ", ".join(t.mention for t in removed))
        if missing:
            lines.append("❌ Không có trong pool (bỏ qua): " + ", ".join(t.mention for t in missing))
        pool_size = len(gcfg.get_duel_channel_pool(self.bot, ctx.guild.id, map_key))
        lines.append(f"📊 Pool bản đồ này còn lại **{pool_size}** kênh.")
        await ctx.send("\n".join(lines))

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !duel_list_channels)
    # để giải phóng 1 slash slot — lệnh XEM pool kênh, chỉ cần lúc setup server.
    @commands.command(
        name="duel_list_channels",
        help="Xem toàn bộ pool kênh Đấu Ma Pháp đã đăng ký cho server này, theo từng bản đồ.",
    )
    @commands.guild_only()
    async def duel_list_channels(self, ctx: commands.Context):
        embed = discord.Embed(
            title="🗺️ Pool Kênh Đấu Ma Pháp — " + ctx.guild.name,
            color=discord.Color.dark_teal(),
        )
        any_configured = False
        for map_key in CHANNEL_MAP_KEYS:
            pool = gcfg.get_duel_channel_pool(self.bot, ctx.guild.id, map_key)
            if not pool:
                continue
            any_configured = True
            mentions = []
            for cid in pool:
                ch = self.bot.get_channel(cid)
                mentions.append(ch.mention if ch else f"`(kênh đã xoá — id {cid})`")
            embed.add_field(name=_map_display(map_key), value=", ".join(mentions), inline=False)

        if not any_configured:
            embed.description = (
                "📭 Server này CHƯA đăng ký kênh nào cho bất kỳ bản đồ nào — dùng "
                "`/duel_add_channel` để thêm. (Nếu server chính đã cấu hình `.env` "
                "`FIELD_CHANNEL_*_ID` từ trước, kênh đó VẪN hoạt động bình thường dù "
                "không hiện ở đây — đây chỉ liệt kê pool MỚI đăng ký qua lệnh.)"
            )
        embed.set_footer(text="Dùng /duel_add_channel <map_key> để đăng ký thêm kênh.")
        await ctx.send(embed=embed)

    @duel_add_channel.error
    @duel_remove_channel.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** (quyền Discord Administrator) mới dùng được lệnh này.")
            return
        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send("❌ Lệnh này chỉ dùng được trong server, không dùng được ở DM.")
            return
        raise error


async def setup(bot):
    await bot.add_cog(DuelChannelsCog(bot))