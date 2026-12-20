"""cogs/lcorp_captive.py

Cog "Nhốt Nạn Nhân Thật" (Captive Lockup) — phần MỞ RỘNG cho hệ L Corp
(core/lcorp.py + cogs/lcorp.py), cố ý tách RIÊNG file để KHÔNG đụng vào
cogs/lcorp.py hiện có (giảm rủi ro conflict khi merge, load độc lập qua
main.py::setup_hook()).

    Từ lúc 1 người chơi bị L Corp bắt giữ (capture_abnormality() tạo ra Abnormality
    mới với source_user_id = họ), CHÍNH họ (không phải bản sao "ID tràn" do AI điều
    khiển) bị NHỐT: chặn HẲN gửi tin nhắn ở MỌI kênh khác trong server, CHỈ chat được
    trong đúng Thread Phòng Quản Thúc của hồ sơ mình.

    Thoát ngục = thanh `captive_resolve` (0-100, xem core/lcorp.py) đầy:
        🕰️ NỀN — tự tăng theo thời gian thật (Cấp càng cao càng nhanh), không cần làm gì
           (captive_watch_loop() bên dưới tự quét + đăng thông báo khi phát hiện đầy).
        ⚡ CHỦ ĐỘNG — `/lcorp_break_free` (CHỈ dùng được TRONG chính Thread giam của
           mình), roll thêm 1 cú lớn hơn hẳn tốc độ nền, có hồi chiêu.

    Cơ chế này ĐỘC LẬP HOÀN TOÀN với `stability`/Breach (bản sao "ID tràn", đã có sẵn ở
    core/lcorp.py + cogs/lcorp.py) — thoát khỏi lockup ở đây KHÔNG ảnh hưởng gì tới việc
    bản sao Dị Thường vẫn tiếp tục bị L Corp quản thúc/khai thác Enke như thường.

⚠️ ENFORCEMENT — 2 lớp bổ trợ nhau, vì Slash Command (Interaction) KHÔNG đi qua
on_message nên riêng việc xoá tin nhắn là KHÔNG đủ:
    1. Global check (`bot.add_check`, đăng ký ở __init__) — chặn MỌI lệnh (`!` lẫn
       Slash `/`, của BẤT KỲ Cog nào khác, không riêng Cog này) của người đang bị nhốt
       nếu gọi NGOÀI đúng Thread giam của họ.
    2. Listener `on_message` (@commands.Cog.listener — KHÔNG phải @bot.event, nên chạy
       SONG SONG với on_message đã có sẵn ở main.py, không ghi đè/xung đột) — xoá THẲNG
       tin nhắn CHAT THƯỜNG (không phải lệnh) của người đang bị nhốt nếu gửi ngoài
       Thread giam — global check ở trên KHÔNG bắt được case này vì chat thường không
       đi qua pipeline lệnh.

Dùng lại ĐÚNG `ab.containment_thread_id` do cogs/lcorp.py::ensure_containment_thread()
tạo/quản lý — module này KHÔNG tự tạo Thread nào cả, chỉ tra ID có sẵn.
"""
import discord
from discord.ext import commands, tasks

from core.storage import save_state
from core import lcorp as lcorp_core

CAPTIVE_LOOP_INTERVAL_SECONDS = 120  # 2 phút/lần quét — đủ nhanh để phát hiện thoát ngục
                                      # "nền" (không ai chủ động /lcorp_break_free) mà
                                      # không cần polling liên tục.


class LCorpCaptiveCog(commands.Cog):
    """Cog Nhốt Nạn Nhân Thật — lệnh /lcorp_break_free + enforcement chặn chat ngoài Thread."""

    def __init__(self, bot):
        self.bot = bot
        self.bot.add_check(self._global_lock_check)
        self.captive_watch_loop.start()

    def cog_unload(self):
        self.captive_watch_loop.cancel()
        self.bot.remove_check(self._global_lock_check)

    # =================================================================
    # 🔒 Global check — chặn MỌI lệnh (prefix lẫn Slash) của người đang bị nhốt nếu gọi
    # NGOÀI Thread giam của họ. Đây là bot-wide check (bot.add_check), áp dụng cho lệnh
    # của TOÀN BỘ Cog khác, không riêng Cog này.
    # =================================================================
    def _global_lock_check(self, ctx: commands.Context) -> bool:
        if ctx.guild is None:
            return True  # DM — không áp dụng lockup.
        ab = lcorp_core.is_user_locked(self.bot, ctx.author.id)
        if ab is None:
            return True
        if ctx.channel.id == ab.containment_thread_id:
            return True

        thread_ref = f"<#{ab.containment_thread_id}>" if ab.containment_thread_id else "_(Thread chưa được tạo)_"
        # Cố tình tự gửi cảnh báo ngắn NGAY tại đây rồi trả False, thay vì để rơi vào
        # on_command_error mặc định (thường chỉ log CheckFailure, không báo gì cho
        # người chơi) — rõ ràng hơn cho người chơi mà KHÔNG cần sửa on_command_error ở
        # main.py hay cogs/lcorp.py.
        self.bot.loop.create_task(self._notify_locked(ctx, thread_ref))
        return False

    @staticmethod
    async def _notify_locked(ctx: commands.Context, thread_ref: str) -> None:
        try:
            await ctx.send(
                f"🔒 Bạn đang bị **L Corp giam giữ** — chỉ dùng lệnh được TRONG {thread_ref}.",
                delete_after=8,
            )
        except discord.HTTPException:
            pass

    # =================================================================
    # 🧹 Xoá tin nhắn CHAT THƯỜNG (không phải lệnh) của người bị nhốt, gửi NGOÀI Thread.
    # =================================================================
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        ab = lcorp_core.is_user_locked(self.bot, message.author.id)
        if ab is None or message.channel.id == ab.containment_thread_id:
            return
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        thread_ref = f"<#{ab.containment_thread_id}>" if ab.containment_thread_id else "_(Thread chưa được tạo)_"
        try:
            warn = await message.channel.send(
                f"🔒 {message.author.mention} đang bị **L Corp giam giữ** — chỉ chat được TRONG {thread_ref}."
            )
            await warn.delete(delay=6)
        except discord.HTTPException:
            pass

    # =================================================================
    # ⚡ Lệnh chủ động thoát ngục — CHỈ dùng được TRONG Thread giam của chính mình.
    # =================================================================
    @commands.hybrid_command(
        name="lcorp_break_free",
        description="[Nạn nhân bị L Corp giam] Cố gắng vùng vẫy thoát ngục — chỉ dùng được trong Thread giam của bạn.",
    )
    async def lcorp_break_free(self, ctx: commands.Context):
        ab = lcorp_core.is_user_locked(self.bot, ctx.author.id)
        if ab is None:
            await ctx.send("❌ Bạn hiện không bị L Corp giam giữ.")
            return
        if ctx.channel.id != ab.containment_thread_id:
            thread_ref = f"<#{ab.containment_thread_id}>" if ab.containment_thread_id else "_(Thread chưa được tạo)_"
            await ctx.send(f"❌ Chỉ dùng được lệnh này TRONG {thread_ref}.")
            return

        result = lcorp_core.attempt_break_free(self.bot, ab.abnormality_id, ctx.author.id)
        if result is None:
            remaining = lcorp_core.captive_cooldown_remaining_seconds(ab)
            await ctx.send(f"⏳ Chưa hồi phục — thử lại sau **{remaining}s**.")
            return
        save_state(self.bot)

        if result["escaped"]:
            await ctx.send(
                "🎉 **THOÁT NGỤC THÀNH CÔNG!** Bạn đã vùng vẫy thoát khỏi Phòng Quản Thúc "
                "— chat lại bình thường ở mọi kênh."
            )
            await self._announce_escape(ab)
            return

        verb = "✅ Thành công" if result["success"] else "❌ Thất bại"
        await ctx.send(
            f"{verb} — Ý Chí Phản Kháng: {lcorp_core.captive_resolve_bar(ab)}\n"
            f"⏳ Hồi chiêu **{lcorp_core.BREAK_FREE_COOLDOWN_MINUTES} phút** trước khi thử lại."
        )

    async def _announce_escape(self, ab) -> None:
        if not ab.containment_thread_id:
            return
        thread = self.bot.get_channel(ab.containment_thread_id)
        if isinstance(thread, discord.Thread):
            try:
                await thread.send(
                    f"🎉 <@{ab.source_user_id}> vừa **thoát khỏi Phòng Quản Thúc** — có thể "
                    f"chat/chơi bình thường ở mọi kênh trở lại. *(Bản sao Dị Thường "
                    f"`#{ab.abnormality_id}` vẫn tiếp tục bị L Corp quản thúc như thường, "
                    f"không liên quan tới việc này.)*"
                )
            except discord.HTTPException:
                pass

    # =================================================================
    # 🕰️ TASK NỀN — tự phát hiện thoát ngục "nền" (không ai chủ động /lcorp_break_free)
    # =================================================================
    @tasks.loop(seconds=CAPTIVE_LOOP_INTERVAL_SECONDS)
    async def captive_watch_loop(self):
        changed = False
        for ab in list(lcorp_core.list_abnormalities(self.bot)):
            if not ab.captive_locked:
                continue
            just_escaped = lcorp_core.tick_captive(ab)
            if just_escaped:
                changed = True
                await self._announce_escape(ab)
        if changed:
            try:
                save_state(self.bot)
            except Exception:
                pass

    @captive_watch_loop.before_loop
    async def _before_captive_loop(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(LCorpCaptiveCog(bot))
