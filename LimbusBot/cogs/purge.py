"""cogs/purge.py

Lệnh Owner-only `/purge` (và `!purge`) — xoá NHANH các tin nhắn GẦN NHẤT do CHÍNH bot
gửi trong kênh hiện tại, dùng được ở BẤT KỲ server nào bot có mặt — KHÔNG phụ thuộc
quyền Admin/role Discord của server đó, CHỈ Owner bot thật (commands.is_owner(),
CREATOR_ID/người sở hữu Application trên Discord Developer Portal) mới gọi được, dùng
ĐÚNG cơ chế "lớp dự phòng" mà cogs/lcorp_hr.py đang dùng cho `/lcorp_promote`.

Tách RIÊNG file, KHÔNG đụng Cog nào khác — load độc lập qua main.py::setup_hook()
(thêm "cogs.purge" vào danh sách cog nạp), theo ĐÚNG quy ước cogs/heal_all.py,
cogs/id_give.py, cogs/mana_admin.py.

⚠️ CHỈ xoá tin của BOT, KHÔNG đụng tin nhắn của người chơi khác trong kênh — quét
NGƯỢC lịch sử kênh (ctx.channel.history()), lọc đúng `message.author.id ==
self.bot.user.id`, dừng lại khi đã xoá đủ `count` tin HOẶC đã quét chạm trần an toàn
SCAN_SAFETY_LIMIT (tránh Owner gõ nhầm count quá lớn khiến bot quét ngược cả nghìn tin
nhắn cũ, tốn rate limit vô ích nếu kênh đó bot gửi rất ít).

⚠️ Xoá TỪNG tin MỘT (message.delete()), KHÔNG dùng bulk delete API
(channel.purge()/delete_messages()) — bulk delete của Discord LUÔN yêu cầu quyền
"Manage Messages" bất kể xoá tin của ai, còn xoá tin CỦA CHÍNH BOT theo kiểu từng cái
một thì KHÔNG cần quyền đó (bot luôn xoá được tin do chính nó gửi, đúng quyền cơ bản
của mọi bot Discord) — nhờ vậy lệnh này chạy được ở CẢ những server bot CHƯA từng được
cấp Manage Messages, khớp đúng yêu cầu "dù ở bất kỳ server nào".

⚠️ Gõ qua prefix (`!purge`) -> tin nhắn GỌI LỆNH (chứa "!purge ...") cũng bị xoá LUÔN
NGAY TỪ ĐẦU, cho gọn kênh (không cần Owner tự xoá tay dòng lệnh sau khi bot dọn xong).
Gõ qua Slash (`/purge`) -> KHÔNG có tin nhắn người dùng thật nào để xoá (Discord tự xử
lý dòng lệnh Slash riêng, không phải 1 Message thường trong kênh), bỏ qua bước này.
"""
import discord
from discord.ext import commands

DEFAULT_PURGE_COUNT = 10
MAX_PURGE_COUNT = 200        # trần tối đa được PHÉP yêu cầu 1 lần gọi lệnh.
SCAN_SAFETY_LIMIT = 1000     # trần số tin nhắn được QUÉT QUA (không phải số bị xoá) —
                              # tránh quét vô hạn ngược lịch sử nếu kênh có rất ít tin
                              # của bot lẫn trong hàng trăm/nghìn tin của người khác.


class PurgeCog(commands.Cog):
    """Cog chứa lệnh /purge — [Owner Bot] xoá N tin nhắn gần nhất do chính bot gửi."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="purge",
        description="[Owner Bot] Xoá N tin nhắn gần nhất do chính bot gửi trong kênh này.",
    )
    async def purge(self, ctx: commands.Context, count: int = DEFAULT_PURGE_COUNT):
        if not await self.bot.is_owner(ctx.author):
            await ctx.send("❌ Chỉ **Owner Bot** mới dùng được lệnh này.", ephemeral=True)
            return

        if count <= 0:
            await ctx.send("❌ `count` phải lớn hơn 0.", ephemeral=True)
            return
        count = min(count, MAX_PURGE_COUNT)

        is_prefix_call = ctx.interaction is None
        if is_prefix_call:
            # Xoá NGAY dòng lệnh gọi (!purge ...) trước khi quét lịch sử — vừa cho gọn
            # kênh, vừa tránh nó vô tình lẫn vào phần quét bên dưới (dù check() có lọc
            # đúng theo tác giả nên không ảnh hưởng kết quả, xoá sớm vẫn sạch hơn).
            try:
                await ctx.message.delete()
            except discord.HTTPException:
                pass
        else:
            # Slash command: defer ngay vì việc xoá từng tin một (không bulk) có thể
            # mất hơn 3s nếu count lớn hoặc kênh có nhiều tin không phải của bot lẫn
            # vào giữa — tránh lỗi "404 Unknown interaction" do token hết hạn.
            await ctx.defer(ephemeral=True)

        deleted_count = 0
        scanned = 0
        async for message in ctx.channel.history(limit=None):
            scanned += 1
            if message.author.id == self.bot.user.id:
                try:
                    await message.delete()
                    deleted_count += 1
                except discord.HTTPException:
                    pass  # tin đã bị xoá từ trước/thiếu quyền hiếm gặp -> bỏ qua, tiếp tục quét.
            if deleted_count >= count or scanned >= SCAN_SAFETY_LIMIT:
                break

        note = ""
        if deleted_count < count and scanned >= SCAN_SAFETY_LIMIT:
            note = (
                f"\n⚠️ Đã quét chạm trần an toàn **{SCAN_SAFETY_LIMIT}** tin nhắn trong kênh "
                f"mà vẫn chưa đủ **{count}** tin của bot — có thể kênh này bot gửi rất ít."
            )

        result_text = f"🧹 Đã xoá **{deleted_count}/{count}** tin nhắn gần nhất của bot trong kênh này.{note}"

        # Kết quả CỐ Ý gửi ephemeral (Slash) hoặc tự huỷ sau vài giây (prefix, vì
        # !purge không có khái niệm ephemeral) — Owner chỉ cần xác nhận đã xoá xong,
        # không cần giữ lại 1 tin thông báo "rác" tồn tại lâu trong kênh vừa mới dọn.
        if is_prefix_call:
            await ctx.send(result_text, delete_after=6)
        else:
            await ctx.send(result_text, ephemeral=True)

    @purge.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ `count` phải là 1 số nguyên.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(PurgeCog(bot))