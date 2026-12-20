"""cogs/id_give.py

Lệnh Admin `/id_give` — cấp THẲNG 1 id vào `bot.player_collection` của 1 người chơi,
coi như họ đã tự Roll trúng CHÍNH id đó từ Gacha thật — TÁCH RIÊNG khỏi
`/grant_beta` (cogs/identity.py) vốn CHỈ ghi vào `bot.player_beta_access` (1 whitelist
quyền `/equip` TẠM THỜI, thu hồi được bằng `/revoke_beta`, KHÔNG đụng gì tới
player_collection — xem core/models.py? không, xem cogs/identity.py::_has_restricted_access()).

⚠️ KHÁC BIỆT với `/grant_beta`:
    - `/grant_beta`  -> chỉ mở khoá QUYỀN `/equip` cho id GIỚI HẠN (RESTRICTED_IDENTITY_KEYS),
      KHÔNG thêm vào Bộ Sưu Tập thật -> KHÔNG hiện trong `/collection` (nếu có), KHÔNG
      tính vào Pity/thống kê Gacha, và mất NGAY nếu bị `/revoke_beta`.
    - `/id_give`     -> ghi THẲNG vào `bot.player_collection[user.id]`, giống HỆT 1 lần
      roll Gacha trúng thật (core/gacha.py) -> id ở lại VĨNH VIỄN (trừ khi Owner/Admin
      chủ động `/id_take` gỡ lại), hiện đúng trong Bộ Sưu Tập, và áp dụng được cho
      MỌI id trong IDENTITY_DB (không riêng gì id giới hạn — id thường vốn ai `/equip`
      cũng được sẵn, nhưng `/id_give` vẫn hữu ích để họ có id đó nằm trong Bộ Sưu Tập/
      Mảnh Vỡ như thật, VD test hoặc đền bù sự kiện).

Tách RIÊNG file, KHÔNG đụng cogs/identity.py hiện có — load độc lập qua
main.py::setup_hook() (thêm "cogs.id_give" vào danh sách cog nạp), theo đúng quy ước
cogs/lcorp_hr.py, cogs/heal_all.py.

⚠️ QUYỀN HẠN: CHỈ Owner (config.CREATOR_ID) hoặc Admin server thật
(`guild_permissions.administrator`) — lặp lại ĐÚNG logic `_is_owner_or_admin()` của
cogs/identity.py (không import chéo Cog khác, giữ 2 Cog độc lập hoàn toàn).
"""
import discord
from discord.ext import commands

from config import COLOR_EQUIP, CREATOR_ID
from data.identities import IDENTITY_DB
from core.storage import save_state


class IdGiveCog(commands.Cog):
    """Cog chứa lệnh /id_give (cấp thẳng vào Bộ Sưu Tập) và /id_take (thu hồi lại)."""

    def __init__(self, bot):
        self.bot = bot

    @property
    def player_collection(self) -> dict:
        # Dùng CHUNG state với cogs/identity.py, cogs/gacha.py qua bot.player_collection
        # (dict[user_id, set(id_key)]) — core/storage.py đã lo nạp/lưu sẵn.
        if not hasattr(self.bot, "player_collection"):
            self.bot.player_collection = {}
        return self.bot.player_collection

    def _is_owner_or_admin(self, user: discord.abc.User) -> bool:
        """Lặp lại ĐÚNG logic cogs/identity.py::_is_owner_or_admin() — xem docstring
        đầu file lý do không import chéo."""
        if user.id == CREATOR_ID:
            return True
        guild_perms = getattr(user, "guild_permissions", None)
        return guild_perms is not None and guild_perms.administrator

    # ---------------------------------------------------------------
    # id_give  ->  /id_give và !id_give  — [Owner/Admin] cấp THẲNG 1 id vào Bộ Sưu Tập
    # ---------------------------------------------------------------
    @commands.command(
        name="id_give",
        help="[Owner/Admin] Cấp thẳng 1 id vào Bộ Sưu Tập của người chơi, như roll Gacha trúng thật. Cú pháp: !id_give <tên_id> @người_chơi",
    )
    async def id_give(self, ctx: commands.Context, id_name: str, user: discord.Member):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!", ephemeral=True)
            return

        id_name = id_name.lower()
        if id_name not in IDENTITY_DB:
            await ctx.send("❌ Không tìm thấy nhân vật!", ephemeral=True)
            return

        char = IDENTITY_DB[id_name]
        owned = self.player_collection.setdefault(user.id, set())

        if id_name in owned:
            await ctx.send(f"⚠️ {user.mention} đã sở hữu **{char.name}** trong Bộ Sưu Tập từ trước rồi.", ephemeral=True)
            return

        owned.add(id_name)
        save_state(self.bot)

        embed = discord.Embed(
            title="🎁 Đã Cấp Danh Tính",
            description=f"{user.mention} vừa nhận thẳng **{char.name}** vào Bộ Sưu Tập — dùng `/equip {id_name}` ngay được.",
            color=COLOR_EQUIP,
        )
        embed.set_thumbnail(url=char.image_url)
        embed.set_footer(text=f"Cấp bởi {ctx.author.display_name} · Dùng /id_take để thu hồi lại nếu cấp nhầm.")
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # id_take  ->  /id_take và !id_take  — [Owner/Admin] thu hồi lại 1 id đã cấp/roll trúng
    # ---------------------------------------------------------------
    @commands.command(
        name="id_take",
        help="[Owner/Admin] Thu hồi 1 id khỏi Bộ Sưu Tập của người chơi. Cú pháp: !id_take <tên_id> @người_chơi",
    )
    async def id_take(self, ctx: commands.Context, id_name: str, user: discord.Member):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!", ephemeral=True)
            return

        id_name = id_name.lower()
        if id_name not in IDENTITY_DB:
            await ctx.send("❌ Không tìm thấy nhân vật!", ephemeral=True)
            return

        char = IDENTITY_DB[id_name]
        owned = self.player_collection.get(user.id)

        if not owned or id_name not in owned:
            await ctx.send(f"⚠️ {user.mention} hiện không sở hữu **{char.name}** trong Bộ Sưu Tập.", ephemeral=True)
            return

        owned.discard(id_name)

        # Nếu đang trang bị ĐÚNG id vừa bị thu hồi và không phải Owner/Admin (Owner/Admin
        # luôn được /equip mọi id, không cần sở hữu) -> tự gỡ trang bị để tránh kẹt trạng
        # thái "đang dùng id mình không còn sở hữu" — chỉ áp dụng thật sự chặt cho id giới
        # hạn (id thường ai cũng /equip được sẵn dù không sở hữu, xem cogs/identity.py),
        # nhưng gỡ chung cho gọn vì id vừa bị thu hồi rõ ràng không nên tự nhận là "sở hữu".
        player_equips = getattr(self.bot, "player_equips", {})
        unequipped_note = ""
        if player_equips.get(user.id) == id_name and not self._is_owner_or_admin(user):
            from cogs.identity import RESTRICTED_IDENTITY_KEYS
            if id_name in RESTRICTED_IDENTITY_KEYS:
                del player_equips[user.id]
                unequipped_note = " Đã tự động gỡ trang bị vì họ không còn sở hữu id giới hạn này."

        save_state(self.bot)
        await ctx.send(f"🚫 Đã thu hồi **{char.name}** khỏi Bộ Sưu Tập của {user.mention}.{unequipped_note}")

    # ---------------------------------------------------------------
    # id_purge_free  ->  !id_purge_free  — [Owner/Admin] gỡ id GIỚI HẠN khỏi người đang equip mà KHÔNG sở hữu thật
    # ---------------------------------------------------------------
    @commands.command(
        name="id_purge_free",
        help=(
            "[Owner/Admin] Gỡ trang bị id giới hạn của người đang equip mà KHÔNG roll/được cấp (không có trong Bộ Sưu Tập, "
            "không phải Owner/Admin, không có beta). Cú pháp: !id_purge_free [tên_id] [confirm] — bỏ confirm = chỉ xem trước."
        ),
    )
    async def id_purge_free(self, ctx: commands.Context, *args: str):
        if not self._is_owner_or_admin(ctx.author):
            await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")
            return
        from cogs.identity import RESTRICTED_IDENTITY_KEYS

        confirm = any(a.lower() == "confirm" for a in args)
        name = " ".join(a for a in args if a.lower() != "confirm").lower().strip()
        default_keys = ["the index nursefather - rien", "the index proxy - don quixote"]
        keys = [name] if name else default_keys
        bad = [k for k in keys if k not in IDENTITY_DB or k not in RESTRICTED_IDENTITY_KEYS]
        if bad:
            await ctx.send("❌ Id không hợp lệ hoặc không phải id giới hạn: " + ", ".join(f"`{k}`" for k in bad))
            return

        player_equips = getattr(self.bot, "player_equips", {})
        beta = getattr(self.bot, "player_beta_access", {})
        hits: list[tuple[int, str]] = []
        for uid, equipped in list(player_equips.items()):
            if equipped not in keys:
                continue
            if equipped in self.player_collection.get(uid, set()):
                continue   # đã roll/được cấp thật
            if uid in beta.get(equipped, set()):
                continue   # đang có quyền beta
            member = ctx.guild.get_member(uid) if ctx.guild else None
            if member is not None and self._is_owner_or_admin(member):
                continue   # Owner/Admin luôn equip được
            if uid == CREATOR_ID:
                continue
            hits.append((uid, equipped))

        if not hits:
            await ctx.send("✅ Không có ai đang equip id giới hạn mà không sở hữu — không cần gỡ.")
            return

        listing = "\n".join(f"• <@{uid}> — `{k}`" for uid, k in hits[:40])
        if len(hits) > 40:
            listing += f"\n… và {len(hits) - 40} người nữa."
        if not confirm:
            await ctx.send(
                f"🔎 **Xem trước:** {len(hits)} người đang equip id giới hạn mà KHÔNG roll/được cấp:\n{listing}\n\n"
                f"Gõ `!id_purge_free{(' ' + name) if name else ''} confirm` để gỡ thật."
            )
            return

        for uid, _ in hits:
            player_equips.pop(uid, None)
        save_state(self.bot)
        await ctx.send(f"🚫 Đã gỡ trang bị id giới hạn của **{len(hits)}** người:\n{listing}")

    @id_give.error
    @id_take.error
    @id_purge_free.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(
                "❌ Thiếu tham số. Cú pháp: `!id_give \"<tên_id>\" @người_chơi` — tên id có khoảng trắng "
                "phải đặt trong dấu nháy kép, ví dụ `!id_give \"the thumb nursefather - rodion\" @người`.",
                ephemeral=True,
            )
            return
        if isinstance(error, commands.UserInputError):
            # ArgumentParsingError (dấu nháy kép không đóng/lệch), BadArgument... — trước đây bị
            # `raise error` nuốt vào console nên người dùng thấy bot "im lặng".
            await ctx.send(f"❌ Sai cú pháp lệnh: {error}", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(IdGiveCog(bot))