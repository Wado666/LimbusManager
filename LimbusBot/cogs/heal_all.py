"""cogs/heal_all.py

Lệnh Admin `!heal_all` — hồi ĐẦY cùng lúc Đói, Khát (core/hunger.py) VÀ Sinh Mệnh Tuần
(Hardcore HP, core/economy.py) cho TOÀN BỘ thành viên server, dùng sau khi bot phải tắt
lâu (bảo trì, sự cố...) để Admin không phải gọi tay từng lệnh
!hunger_thirst_fill / !hardcore_hp_revive cho từng người một.

Tách RIÊNG file, KHÔNG đụng cogs/tavern.py hay cogs/dungeon.py hiện có — load độc lập
qua main.py::setup_hook() (thêm "cogs.heal_all" vào danh sách cog nạp), theo đúng quy
ước cogs/lcorp_hr.py, cogs/lcorp_captive.py.

⚠️ CÁCH LẶP QUA NGƯỜI CHƠI: lệnh này lặp qua `ctx.guild.members` (bỏ bot) thay vì tự dò
dict nội bộ của core/hunger.py / core/economy.py — an toàn hơn (không cần biết tên biến
lưu trữ nội bộ), và fill_both()/admin_revive_hardcore_hp() đều TỰ khởi tạo state mới nếu
người đó chưa từng có state (xem docstring 2 module đó), nên hồi luôn cả người chưa từng
tương tác gì với bot.
Đánh đổi: người ĐÃ RỜI server (nhưng vẫn còn state cũ trong save_state.json) sẽ KHÔNG
được hồi qua lệnh này (không có Member object để lặp tới) — không sao vì họ cũng không
dùng lệnh gì được nữa.

⚠️ QUYỀN HẠN: mặc định yêu cầu quyền Discord "Administrator" thật
(`@commands.has_permissions`) — đúng theo quy ước Admin hiện có trong dự án (xem ghi chú
main.py::global_hardcore_lock, dòng "ctx.author.guild_permissions.administrator"). Nếu
dự án đổi sang role Admin riêng qua config.py thì đổi decorator bên dưới cho khớp.

⚠️ Server đông người: lệnh gọi await liên tục cho từng member (đổi role Đã Chết nếu có)
nên có thể mất vài giây — đã defer() trước để tránh timeout 3s của Discord.

Dùng CHUNG với bản vá offline-catchup mới ở core/hunger.py (MAX_OFFLINE_DECAY_HOURS) và
core/economy.py (STARVATION_MAX_OFFLINE_HOURS) — lệnh này là công cụ THỦ CÔNG để Admin
chủ động hồi sạch ngay lập tức, còn 2 bản vá kia là lưới an toàn TỰ ĐỘNG chặn thiệt hại
quá tay do bot offline dài ngày dù Admin có gọi lệnh này hay không.
"""
import discord
from discord.ext import commands

from core import hunger
from core import economy
from core.hardcore_roles import sync_dead_role_for_member
from core.storage import save_state


# 🔁 Giá trị chấp nhận cho `!week_revive <on|off>` (không phân biệt hoa/thường).
_WEEK_REVIVE_ON = {"on", "bat", "bật", "1", "true", "yes"}
_WEEK_REVIVE_OFF = {"off", "tat", "tắt", "0", "false", "no"}


class HealAllCog(commands.Cog):
    """Cog chứa lệnh /heal_all — hồi đầy Đói/Khát + Hardcore HP cho cả server."""

    def __init__(self, bot):
        self.bot = bot

    @commands.command(
        name="heal_all",
        help="[Admin] Hồi ĐẦY Đói, Khát và Sinh Mệnh Tuần cho TOÀN BỘ thành viên server.",
    )
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def heal_all(self, ctx: commands.Context):
        await ctx.defer()

        members = [m for m in ctx.guild.members if not m.bot]
        healed_count = 0
        role_sync_failed = 0

        for member in members:
            hunger.fill_both(self.bot, member.id)
            economy.admin_revive_hardcore_hp(self.bot, member.id)
            try:
                await sync_dead_role_for_member(self.bot, member)
            except Exception:
                role_sync_failed += 1
            healed_count += 1

        save_state(self.bot)

        msg = (
            f"✅ Đã hồi **ĐẦY** Đói/Khát và Sinh Mệnh Tuần cho **{healed_count}** thành viên "
            f"(kể cả người trước đó bị khoá do cạn Sinh Mệnh Tuần — role Đã Chết đã tự gỡ)."
        )
        if role_sync_failed:
            msg += (
                f"\n⚠️ {role_sync_failed} người đồng bộ role Đã Chết thất bại "
                "(thiếu quyền Manage Roles / role bot nằm thấp hơn role liên quan)."
            )
        await ctx.send(msg)

    # ---------------------------------------------------------------
    # 🔁 !week_revive — bật/tắt HỒI SINH TỰ ĐỘNG khi sang tuần ISO mới (Thứ 2).
    # Xem core/economy.py::weekly_revive_enabled() để biết đầy đủ ý nghĩa BẬT/TẮT.
    # ⚠️ Công tắc này TOÀN CỤC cho cả bot (Sinh Mệnh Tuần vốn lưu theo user_id chung mọi
    # server, không tách theo server) — nên quyền: Bot Owner HOẶC Administrator. Muốn siết
    # chặt chỉ Owner thì bỏ nhánh `administrator` trong _can_toggle_week_revive() bên dưới.
    # ---------------------------------------------------------------
    async def _can_toggle_week_revive(self, ctx: commands.Context) -> bool:
        if await self.bot.is_owner(ctx.author):
            return True
        return isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator

    @commands.command(
        name="week_revive",
        help=(
            "[Admin] Bật/tắt hồi sinh tự động người đã chết khi sang tuần ISO mới. "
            "Cú pháp: !week_revive on | off (bỏ trống = xem trạng thái)"
        ),
    )
    async def week_revive(self, ctx: commands.Context, state: str | None = None):
        if not await self._can_toggle_week_revive(ctx):
            await ctx.send("❌ Chỉ **Admin** (hoặc Owner Bot) mới dùng được lệnh này.")
            return

        wallet = getattr(self.bot, "player_weekly_dungeon", {})
        dead_now = sum(1 for st in wallet.values() if st.get("hardcore_hp", 1) <= 0)

        if state is None:
            on = economy.weekly_revive_enabled(self.bot)
            await ctx.send(
                f"🔁 Hồi sinh tự động theo tuần ISO: **{'BẬT ✅' if on else 'TẮT ⛔'}**\n"
                f"💀 Hiện có **{dead_now}** người đang ở 0 Sinh Mệnh Tuần.\n"
                "Dùng `!week_revive on` / `!week_revive off` để đổi."
            )
            return

        key = state.strip().lower()
        if key in _WEEK_REVIVE_ON:
            enable = True
        elif key in _WEEK_REVIVE_OFF:
            enable = False
        else:
            await ctx.send("❌ Chỉ nhận `on` hoặc `off`. Ví dụ: `!week_revive off`")
            return

        was_on = economy.weekly_revive_enabled(self.bot)
        economy.set_weekly_revive(self.bot, enable)

        revived = 0
        if enable:
            # Áp NGAY cho những người đã bị giữ chết qua tuần (revive_pending) lúc công tắc
            # còn TẮT — đọc lại state là tự hồi đầy (core/economy.py::_get_weekly_dungeon_state()).
            for uid in list(wallet.keys()):
                if wallet[uid].get("revive_pending"):
                    economy.get_hardcore_hp(self.bot, uid)
                    if not wallet[uid].get("revive_pending"):
                        revived += 1
            if ctx.guild is not None:
                for uid in list(wallet.keys()):
                    member = ctx.guild.get_member(uid)
                    if member is not None:
                        try:
                            await sync_dead_role_for_member(self.bot, member)
                        except Exception:
                            pass

        save_state(self.bot)

        if enable:
            msg = "✅ Đã **BẬT** hồi sinh tự động theo tuần ISO — sang Thứ 2, mọi người (kể cả người đã chết) được hồi đầy Sinh Mệnh Tuần."
            if revived:
                msg += f"\n💚 Đã hồi sinh ngay **{revived}** người bị giữ chết từ tuần trước."
        else:
            msg = (
                "⛔ Đã **TẮT** hồi sinh tự động theo tuần ISO — sang Thứ 2, người CÒN SỐNG vẫn được "
                "hồi đầy như cũ, nhưng người **đã chết giữ nguyên ở 0** cho tới khi Admin hồi sinh "
                "tay (`!heal_all`, `/hardcore_hp_revive`) hoặc bật công tắc này lại."
            )
        if was_on == enable:
            msg = "ℹ️ (Không đổi — công tắc đã ở trạng thái này từ trước.)\n" + msg
        await ctx.send(msg)

    @heal_all.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** (quyền Discord Administrator) mới dùng được lệnh này.")
            return
        raise error


async def setup(bot):
    await bot.add_cog(HealAllCog(bot))