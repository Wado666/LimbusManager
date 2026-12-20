"""cogs/guild_hall.py

Hội Mạo Hiểm Giả (Fake Adventurer's Guild) — Cổng vào đặt tại 🏘️ Ngôi Làng Ven Vách
Đá (nơi đông dân cư, theo lựa chọn đã xác nhận). 5 khu vực = 5 map RIÊNG + 5 Thread
Discord RIÊNG cho từng server (core/guild_hall.py lo phần hạ tầng Thread/vị trí,
data/channel_maps.py lo phần bản đồ/Cổng — Cog này CHỈ lo lệnh + build embed).

⚠️ QUY ĐỔI Goll -> "cost" (UnbelievaBoat): bot CHỈ hiển thị tỉ giá THAM KHẢO
(core/goll.py::cost_rate_display()) — KHÔNG tự cộng/trừ "cost" thật (bot khác quản lý
ví đó), người chơi tự nhắn Admin/trung gian để đổi tay, đúng quyết định đã chốt.

Tách RIÊNG file, KHÔNG đụng Cog nào khác — load qua main.py::setup_hook() (thêm
"cogs.guild_hall" vào danh sách nạp), theo ĐÚNG quy ước cogs/server_setup.py,
cogs/lcorp_captive.py.
"""
import discord
from discord.ext import commands
from discord import app_commands

from core import guild_hall as gh
from core import goll
from core import field_position as fp
from core import guild_quests as gq
from core import guild_rank as grk
from core import guild_supplies as gs
from core import monster_materials as mat
from core import inventory
from core import user_level
from core.storage import save_state
from data.channel_maps import get_channel_map, GUILD_HALL_AREA_KEYS, GUILD_HALL_ENTRY_MAP_KEY
from data.guild_ranks import RANK_ORDER, rank_display, rank_flavor, rank_group, next_rank
from data.guild_quests import GUILD_QUESTS, QUEST_KEYS, TIER_ORDER, TIER_DISPLAY_NAMES, get_quest
from data.guild_supplies import GUILD_SUPPLIES, SUPPLY_KEYS, get_supply, supply_display_name, SUPPLY_DEPOT_SHOP_KEY
from data.monster_materials import MONSTER_MATERIALS, MATERIAL_KEYS, get_material, material_display_name

COLOR_GUILD_HALL = 0xC9A24B  # vàng đồng — tông màu roleplay cho Hội Mạo Hiểm Giả.

QUEST_BOARD_ZONE = "📜 Bảng Nhiệm Vụ"
RECEPTION_ZONE = "🗂️ Quầy Tiếp Tân"
SUPPLY_DEPOT_ZONE = "🔑 Kho Lưu Trữ Vũ Khí/Vật Tư"


def _area_choices() -> list[app_commands.Choice[str]]:
    return [
        app_commands.Choice(name=get_channel_map(k).display_name, value=k)
        for k in GUILD_HALL_AREA_KEYS
    ]


def _quest_choices() -> list[app_commands.Choice[str]]:
    return [
        app_commands.Choice(name=f"{TIER_DISPLAY_NAMES[q['tier']]} — {q['title']}", value=key)
        for key, q in GUILD_QUESTS.items()
    ][:25]


def _supply_choices() -> list[app_commands.Choice[str]]:
    return [
        app_commands.Choice(name=f"{item['name']} — {item['price']} Đồng", value=key)
        for key, item in GUILD_SUPPLIES.items()
    ][:25]


def _fmt_duration(seconds: float) -> str:
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h{minutes:02d}p"
    if minutes:
        return f"{minutes}p{secs:02d}s"
    return f"{secs}s"


class GuildHallCog(commands.Cog):
    """Cog Hội Mạo Hiểm Giả — setup, vào cổng, di chuyển giữa 5 khu vực, chức năng
    theo từng khu, và ví tiền tệ Goll."""

    def __init__(self, bot):
        self.bot = bot

    # ---------------------------------------------------------------
    # [Admin] Đăng ký kênh cha — nơi 5 Thread khu vực sẽ tự sinh ra.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="guildhall_setup",
        description="[Admin] Chọn 1 kênh làm 'kênh cha' — 5 Thread khu vực Hội Mạo Hiểm Giả sẽ tự tạo dưới đó.",
    )
    @app_commands.describe(channel="Kênh text sẽ chứa 5 Thread khu vực (Đại Sảnh, Quán Rượu...)")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def guildhall_setup(self, ctx: commands.Context, channel: discord.TextChannel):
        perms = channel.permissions_for(ctx.guild.me)
        if not (perms.create_public_threads and perms.send_messages_in_threads):
            await ctx.send(
                f"❌ Bot thiếu quyền **Tạo Thread Công Khai** / **Gửi tin trong Thread** ở {channel.mention}."
            )
            return
        gh.set_parent_channel(self.bot, ctx.guild.id, channel.id)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"✅ Đã đặt {channel.mention} làm kênh cha cho Hội Mạo Hiểm Giả — "
            f"dùng `/guildhall_enter` để mở Cổng, Thread từng khu vực sẽ tự sinh ra khi cần."
        )

    # ---------------------------------------------------------------
    # Vào Cổng — tạo/lấy Thread Đại Sảnh, cấp vị trí spawn.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="guildhall_enter",
        description="🏛️ Bước qua Cổng Hội Mạo Hiểm Giả — vào thẳng Đại Sảnh.",
    )
    @commands.guild_only()
    async def guildhall_enter(self, ctx: commands.Context):
        if not gh.is_configured(self.bot, ctx.guild.id):
            await ctx.send(
                "❌ Server này CHƯA cấu hình Hội Mạo Hiểm Giả — nhờ Admin dùng `/guildhall_setup` trước."
            )
            return

        thread = await gh.ensure_area_thread(self.bot, ctx.guild, GUILD_HALL_ENTRY_MAP_KEY)
        if thread is None:
            await ctx.send("❌ Không tạo được Thread Đại Sảnh — kiểm tra lại quyền bot ở kênh cha.")
            return

        state = gh.get_position(self.bot, ctx.author.id)
        # Bước vào lại từ đầu (dù đang dở dang ở khu khác) -> đưa THẲNG về spawn Đại
        # Sảnh, giống cảm giác "đi ra cổng chính rồi vào lại" thay vì kẹt nửa chừng.
        entry_map = get_channel_map(GUILD_HALL_ENTRY_MAP_KEY)
        state["x"], state["y"], state["z"] = entry_map.spawn_a
        state["spawn_x"], state["spawn_y"] = entry_map.spawn_a[0], entry_map.spawn_a[1]
        state["map_key"] = GUILD_HALL_ENTRY_MAP_KEY
        state["channel_key"] = GUILD_HALL_ENTRY_MAP_KEY

        await ctx.send(
            f"🏛️ {ctx.author.mention} bước qua Cổng Hội Mạo Hiểm Giả — vào {thread.mention}, "
            f"dùng `!move <hướng> <số_bước>` để đi lại trong đó."
        )
        try:
            await thread.send(f"👋 {ctx.author.mention} vừa bước vào **{entry_map.display_name}**.")
        except discord.HTTPException:
            pass

    # ---------------------------------------------------------------
    # 🪪 Thẻ Mạo Hiểm Giả (Cấp Bậc) — core/guild_rank.py lo toàn bộ logic thăng hạng.
    # LỆNH PREFIX THUẦN (commands.command, KHÔNG hybrid_command) CỐ Ý để KHÔNG tốn
    # thêm slash slot — theo ĐÚNG quy ước !nguyen_lieu/!guildhall_bu_nhiemvu ở dưới
    # (bot đã gần/sát trần 100 slash command toàn cục của Discord).
    # ---------------------------------------------------------------
    @commands.command(
        name="hmh_dangky",
        help="[Tại 🗂️ Quầy Tiếp Tân] Đăng ký làm Mạo Hiểm Giả, bắt đầu từ Hạng Đá. Cú pháp: !hmh_dangky",
    )
    async def hmh_dangky(self, ctx: commands.Context):
        if not await self._require_zone(ctx, RECEPTION_ZONE):
            return

        is_new = grk.register(self.bot, ctx.author.id)
        if not is_new:
            current = grk.get_rank(self.bot, ctx.author.id)
            await ctx.send(f"⚠️ Bạn đã đăng ký làm Mạo Hiểm Giả từ trước — hiện đang ở **{rank_display(current)}**.")
            return

        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"🪪 {ctx.author.mention} vừa đăng ký làm Mạo Hiểm Giả — bắt đầu từ **{rank_display('da')}**! "
            "Dùng `!hmh_the` để xem Thẻ, hoàn thành nhiệm vụ ở `/guildhall_nhiemvu` để tích luỹ thăng hạng."
        )

    @commands.command(
        name="hmh_the",
        help="Xem Thẻ Mạo Hiểm Giả (hạng hiện tại + điều kiện lên hạng kế) của bạn hoặc người khác. Cú pháp: !hmh_the [@người]",
    )
    async def hmh_the(self, ctx: commands.Context, member: discord.Member = None):
        target = member or ctx.author
        rank = grk.get_rank(self.bot, target.id)
        who = "Bạn" if target.id == ctx.author.id else target.mention

        if rank is None:
            await ctx.send(
                f"📭 {who} chưa đăng ký làm Mạo Hiểm Giả — dùng `!hmh_dangky` tại **{RECEPTION_ZONE}** để bắt đầu."
            )
            return

        embed = discord.Embed(
            title=f"🪪 Thẻ Mạo Hiểm Giả — {target.display_name}",
            description=f"{rank_display(rank)}\n*{rank_group(rank)}*\n\n{rank_flavor(rank)}",
            color=COLOR_GUILD_HALL,
        )

        progress = grk.get_progress(self.bot, target.id) or {}
        embed.add_field(
            name="📜 Nhiệm Vụ Đã Hoàn Thành (Tổng)",
            value=f"**{progress.get('total_quest_success', 0)}**",
            inline=True,
        )

        nxt = next_rank(rank)
        if nxt is None:
            embed.add_field(name="📈 Tiến Độ", value="👑 Đã ở hạng cao nhất — không còn gì để lên.", inline=False)
        else:
            lines = grk.requirement_lines(self.bot, target.id) or []
            embed.add_field(
                name=f"📈 Điều Kiện Lên {rank_display(nxt)}",
                value="\n".join(lines) if lines else "_(không xác định được điều kiện)_",
                inline=False,
            )

        embed.set_thumbnail(url=target.display_avatar.url)
        embed.set_footer(text=f"Dùng !hmh_thang_hang tại '{RECEPTION_ZONE}' khi đã đủ điều kiện.")
        await ctx.send(embed=embed)

    @commands.command(
        name="hmh_thang_hang",
        help="[Tại 🗂️ Quầy Tiếp Tân] Xin xét duyệt thăng hạng nếu đã đủ điều kiện. Cú pháp: !hmh_thang_hang",
    )
    async def hmh_thang_hang(self, ctx: commands.Context):
        if not await self._require_zone(ctx, RECEPTION_ZONE):
            return

        result = grk.attempt_rank_up(self.bot, ctx.author.id)
        if not result["ok"]:
            reason = result["reason"]
            if reason == "not_registered":
                await ctx.send("❌ Bạn chưa đăng ký làm Mạo Hiểm Giả — dùng `!hmh_dangky` trước.")
                return
            if reason == "max_rank":
                await ctx.send("👑 Bạn đã ở hạng cao nhất — không còn gì để thăng nữa.")
                return
            if reason == "legendary_admin_only":
                await ctx.send(
                    "👑 Từ **Orichalcum/Anh Hùng** lên **Cứu Thế** KHÔNG có đường tự động — "
                    "chỉ được phong qua Đặc Cách của Tổng Hội (Admin)."
                )
                return
            if reason == "requirements_not_met":
                lines = "\n".join(result["lines"])
                await ctx.send(f"❌ Chưa đủ điều kiện lên **{rank_display(result['next_rank'])}**:\n{lines}")
                return
            return

        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"🎉 **THĂNG HẠNG THÀNH CÔNG!** {ctx.author.mention} vừa lên "
            f"**{rank_display(result['new_rank'])}** (từ {rank_display(result['old_rank'])})."
        )

    @commands.command(
        name="hmh_dat_hang",
        help=(
            "[Admin] Đặc Cách gán thẳng 1 Hạng Mạo Hiểm Giả cho 1 người (kể cả Cứu Thế). "
            f"Cú pháp: !hmh_dat_hang @người rank_key — rank_key là 1 trong: {', '.join(RANK_ORDER)}"
        ),
    )
    @commands.has_permissions(administrator=True)
    async def hmh_dat_hang(self, ctx: commands.Context, member: discord.Member, rank_key: str):
        rank_key = rank_key.lower()
        ok = grk.admin_set_rank(self.bot, member.id, rank_key)
        if not ok:
            valid = ", ".join(f"`{r}`" for r in RANK_ORDER)
            await ctx.send(f"❌ Hạng `{rank_key}` không hợp lệ — chọn 1 trong: {valid}")
            return

        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Đã Đặc Cách gán {member.mention} lên **{rank_display(rank_key)}**.")

    # ---------------------------------------------------------------
    # ⚠️ ĐỒNG BỘ — !hmh_move / !hmh_vitri ĐÃ BỊ GỠ KHỎI FILE NÀY (không còn định nghĩa
    # riêng ở đây nữa). Di chuyển + xem vị trí trong Hội Mạo Hiểm Giả giờ dùng CHUNG
    # ĐÚNG 1 lệnh với Đấu Ma Pháp: `!move` / `!vitri`
    # (cogs/personal_skills.py::PersonalSkillsCog.move_cmd() / .vitri()) — 2 lệnh đó tự
    # nhận diện đang đứng trong 1 Thread khu vực Hội Mạo Hiểm Giả qua
    # gh.map_key_for_thread() rồi rẽ nhánh dùng ĐÚNG gh.get_position()/gh.apply_gate()/
    # gh.ensure_area_thread() ở dưới, KHÔNG có state hay logic riêng nào khác ở đây.
    #
    # 🚫 KHÔNG được thêm lại !hmh_move/!hmh_vitri (hay bất kỳ lệnh di chuyển/xem-vị-trí
    # nào khác) vào file này — sẽ tạo ra 2 NGUỒN xử lý cùng 1 việc lệch nhau, đúng loại
    # bug đã xảy ra trước đây (bot báo đúng vị trí nhưng !move vẫn từ chối vì đọc state
    # từ 1 nhánh khác không khớp gh.get_position()). Cần sửa hành vi di chuyển/vị trí
    # trong Hội Mạo Hiểm Giả -> sửa THẲNG ở nhánh `gh_map_key is not None` trong
    # cogs/personal_skills.py::move_cmd()/vitri(), KHÔNG sửa/thêm gì ở file này.
    # ---------------------------------------------------------------

    # ---------------------------------------------------------------
    # Chức năng theo từng khu — CHỈ dùng được khi đang đứng ĐÚNG zone tương ứng.
    # ---------------------------------------------------------------
    async def _require_zone(self, ctx: commands.Context, label: str) -> bool:
        state = gh.get_position(self.bot, ctx.author.id)
        chan_map = get_channel_map(state["map_key"])
        if not chan_map.is_in_labeled_zone(state["x"], state["y"], state["z"], label):
            await ctx.send(f"❌ Bạn cần đứng ở **{label}** để dùng chức năng này — `!vitri` để xem vị trí hiện tại.")
            return False
        return True

    # ---------------------------------------------------------------
    # 📜 Helper hiển thị — rẽ nhánh theo info["type"]/q["type"] (core/guild_quests.py:
    # "wait" | "fetch_material" | "kill_count") để KHÔNG giả định field chỉ "wait" mới
    # có (duration_seconds/remaining_seconds/success_chance) tồn tại ở 2 loại quest MỚI.
    # ---------------------------------------------------------------
    def _quest_status_line(self, info: dict) -> str:
        """1 dòng trạng thái cho nhiệm vụ ĐANG GIỮ (dùng ở /guildhall_nhiemvu)."""
        if info["ready"]:
            return "✅ ĐÃ SẴN SÀNG NỘP"
        qtype = info["type"]
        if qtype == "fetch_material":
            return f"📦 {info['have']}/{info['required']} {material_display_name(info['material_key'])}"
        if qtype == "kill_count":
            return f"⚔️ {info['progress']}/{info['required_kills']} quái"
        return f"⏳ còn **{_fmt_duration(info['remaining_seconds'])}**"

    def _quest_board_line(self, q: dict) -> str:
        """1 dòng mô tả điều kiện/thưởng cho 1 quest data trong bảng liệt kê — "wait"
        (có duration_seconds) giữ NGUYÊN hiển thị cũ; 2 loại mới hiện đúng điều kiện
        hoàn thành của chúng thay vì đọc nhầm field không tồn tại."""
        if "duration_seconds" in q:
            return (
                f"⏱️ {_fmt_duration(q['duration_seconds'])} · 💰 {q['reward_min']}-{q['reward_max']} Đồng · "
                f"🎲 {round(q['success_chance'] * 100)}% thành công"
            )
        qtype = q.get("type")
        if qtype == "fetch_material":
            return (
                f"📦 Mang về {q['required_count']}x {material_display_name(q['material_key'])} · "
                f"💰 {q['reward_min']}-{q['reward_max']} Đồng"
            )
        if qtype == "kill_count":
            scope = "Boss" if q.get("boss_only") else "quái"
            region = f" (Vùng: `{q['region_key']}`)" if q.get("region_key") else ""
            return f"⚔️ Hạ {q['required_kills']} {scope}{region} · 💰 {q['reward_min']}-{q['reward_max']} Đồng"
        return f"💰 {q.get('reward_min', '?')}-{q.get('reward_max', '?')} Đồng"

    def _quest_accept_hint(self, quest: dict) -> str:
        """Gợi ý ngắn hiện NGAY lúc vừa nhận nhiệm vụ — 'quay lại sau X giờ' chỉ đúng
        với 'wait' (có duration_seconds); 2 loại mới không có mốc thời gian cố định."""
        if "duration_seconds" in quest:
            return f"quay lại đây sau **{_fmt_duration(quest['duration_seconds'])}** để nộp."
        qtype = quest.get("type")
        if qtype == "fetch_material":
            return (
                f"mang đủ **{quest['required_count']}x {material_display_name(quest['material_key'])}** "
                "rồi quay lại nộp bất cứ lúc nào."
            )
        if qtype == "kill_count":
            scope = "Boss" if quest.get("boss_only") else "quái"
            return f"hạ đủ **{quest['required_kills']} {scope}** ở Tháp Zenith rồi quay lại nộp."
        return "quay lại đây khi đủ điều kiện để nộp."

    def _quest_daily_line(self, q: dict, quest_key: str, user_id: int) -> str | None:
        """Dòng phụ '🔁 X/Y hôm nay' cho 1 quest CÓ 'daily_limit' — None nếu quest
        KHÔNG giới hạn ngày (không hiện dòng này, giữ bảng gọn cho Đồng/Bạc)."""
        limit = gq.daily_limit_for(q)
        if limit is None:
            return None
        done_today = gq.get_daily_count(self.bot, user_id, quest_key)
        remaining = max(0, limit - done_today)
        if remaining <= 0:
            reset_in = _fmt_duration(gq.seconds_until_reset())
            return f"🔁 Hết lượt hôm nay ({done_today}/{limit}) — reset sau **{reset_in}**"
        return f"🔁 Còn {remaining}/{limit} lượt hôm nay"

    @commands.hybrid_command(
        name="hmh_giao_dich",
        description="⚖️ Xem tỉ giá quy đổi Goll <-> cost (dùng tại Quầy Thu Mua Vật Phẩm/Phòng Thẩm Định).",
    )
    async def hmh_giao_dich(self, ctx: commands.Context):
        state = gh.get_position(self.bot, ctx.author.id)
        chan_map = get_channel_map(state["map_key"])
        in_zone = (
            chan_map.is_in_labeled_zone(state["x"], state["y"], state["z"], "💰 Quầy Thu Mua Vật Phẩm")
            or chan_map.is_in_labeled_zone(state["x"], state["y"], state["z"], "🔍 Phòng Thẩm Định")
        )
        if not in_zone:
            await ctx.send("❌ Bạn cần đứng ở **Quầy Thu Mua Vật Phẩm** hoặc **Phòng Thẩm Định** (khu Giao Thương) để xem tỉ giá.")
            return

        balance = goll.get_goll(self.bot, ctx.author.id)
        embed = discord.Embed(
            title="⚖️ Quầy Giao Thương & Kiểm Định",
            description=(
                f"Ví của bạn: **{goll.format_goll(balance)}**\n\n"
                f"{goll.cost_rate_display(self.bot)}\n\n"
                "*Muốn đổi Goll sang cost (hoặc ngược lại) thật — nhắn Admin để đổi tay qua UnbelievaBoat.*"
            ),
            color=COLOR_GUILD_HALL,
        )
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # Ví Goll — xem số dư (dùng được mọi nơi), Admin cấp/thu (dùng ở Phòng Trưởng Hội).
    # ---------------------------------------------------------------
    @commands.hybrid_command(name="goll_vi", description="Xem số dư Goll hiện có của bạn.")
    async def goll_vi(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        balance = goll.get_goll(self.bot, target.id)
        who = "Bạn" if target.id == ctx.author.id else target.mention
        await ctx.send(f"💰 {who} hiện có: **{goll.format_goll(balance)}**")

    @commands.hybrid_command(
        name="goll_cap",
        description="[Admin] Cấp (hoặc thu, số âm) Goll cho 1 người chơi — dùng tại Phòng Trưởng Hội.",
    )
    @app_commands.describe(member="Người nhận/bị thu", amount="Số Đồng — âm để thu lại")
    @commands.has_permissions(administrator=True)
    async def goll_cap(self, ctx: commands.Context, member: discord.Member, amount: int):
        if not await self._require_zone(ctx, "🏢 Phòng Trưởng Hội"):
            return
        new_balance = goll.add_goll(self.bot, member.id, amount)
        try:
            save_state(self.bot)
        except Exception:
            pass
        verb = "Đã cấp" if amount >= 0 else "Đã thu"
        await ctx.send(f"✅ {verb} {goll.format_goll(abs(amount))} — {member.mention} hiện có **{goll.format_goll(new_balance)}**.")

    @commands.hybrid_command(
        name="goll_ty_gia",
        description="[Admin] Đặt tỉ giá tham khảo 1 Vàng (Goll) = bao nhiêu cost.",
    )
    @app_commands.describe(rate="Số cost tương ứng với 1 Vàng/Goll (VD 1.0)")
    @commands.has_permissions(administrator=True)
    async def goll_ty_gia(self, ctx: commands.Context, rate: float):
        new_rate = goll.set_cost_rate(self.bot, rate)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Tỉ giá mới: {goll.cost_rate_display(self.bot)}")

    # ---------------------------------------------------------------
    # 🎫 (MỚI) [Admin] Bù lại số nhiệm vụ đã hoàn thành bị MẤT do bug — guild_rank_state
    # (core/guild_rank.py) trước đây CHƯA được core/storage.py persist, nên bot restart
    # xoá sạch tiến trình thăng hạng. Lệnh này cộng THẲNG vào total_quest_success (và
    # tier_quest_success[tier] nếu có truyền tier) — KHÔNG bắt người chơi nộp lại từng
    # nhiệm vụ thật để lấy lại đúng con số đã có trước đó.
    # ---------------------------------------------------------------
    @commands.command(
        name="guildhall_bu_nhiemvu",
        help=(
            "[Admin] Bù thẳng N nhiệm vụ đã hoàn thành cho 1 người (do bug mất dữ liệu), "
            "KHÔNG cần họ nộp lại thật. Cú pháp: !guildhall_bu_nhiemvu @người count [tier]\n"
            "`count` cộng vào TỔNG (âm để trừ bớt nếu bù dư tay). `tier` (tuỳ chọn) — 1 trong "
            f"{', '.join(TIER_ORDER)} — cộng thêm vào đúng nhiệm vụ Đột Phá của tier đó "
            "(cần cho điều kiện Sắt/Thép->Bạc, Bạc->Vàng), bỏ trống nếu chỉ cần cộng tổng chung."
        ),
    )
    @commands.has_permissions(administrator=True)
    async def guildhall_bu_nhiemvu(self, ctx: commands.Context, member: discord.Member,
                                     count: int, tier: str = ""):
        tier_key = tier.lower() or None
        if tier_key is not None and tier_key not in TIER_ORDER:
            valid = ", ".join(f"`{t}`" for t in TIER_ORDER)
            await ctx.send(f"❌ Tier `{tier}` không hợp lệ — chọn 1 trong: {valid} (hoặc bỏ trống).")
            return

        progress = grk.admin_add_quest_progress(self.bot, member.id, count, tier_key)
        try:
            save_state(self.bot)
        except Exception:
            pass

        verb = "Đã bù" if count >= 0 else "Đã trừ bớt"
        tier_note = ""
        if tier_key is not None:
            tier_note = (
                f"\n⚔️ Nhiệm vụ Đột Phá ({TIER_DISPLAY_NAMES[tier_key]}): "
                f"**{progress['tier_quest_success'].get(tier_key, 0)}**"
            )
        await ctx.send(
            f"✅ {verb} **{abs(count)}** nhiệm vụ cho {member.mention} — "
            f"tổng nhiệm vụ hoàn thành hiện tại: **{progress['total_quest_success']}**.{tier_note}"
        )

    @guildhall_bu_nhiemvu.error
    async def _on_bu_nhiemvu_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** mới dùng được lệnh này.", ephemeral=True)
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ `count` phải là 1 số nguyên (dương để bù, âm để trừ bớt).", ephemeral=True)
            return
        raise error

    # ---------------------------------------------------------------
    # 📜 Bảng Nhiệm Vụ — nhận/xem/nộp/huỷ nhiệm vụ (core/guild_quests.py).
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="guildhall_nhiemvu",
        description="📜 Xem Bảng Nhiệm Vụ — toàn bộ nhiệm vụ theo hạng, và nhiệm vụ bạn đang làm (nếu có).",
    )
    async def guildhall_nhiemvu(self, ctx: commands.Context):
        embed = discord.Embed(title="📜 Bảng Nhiệm Vụ — Hội Mạo Hiểm Giả", color=COLOR_GUILD_HALL)

        info = gq.active_quest_info(self.bot, ctx.author.id)
        if info is not None:
            status = self._quest_status_line(info)
            embed.description = (
                f"**Đang làm:** {info['quest']['title']} — {status}\n"
                f"Dùng `/guildhall_nop_nhiemvu` khi sẵn sàng, hoặc `/guildhall_huy_nhiemvu` để bỏ ngang."
            )
        else:
            embed.description = "Bạn hiện KHÔNG giữ nhiệm vụ nào — dùng `/guildhall_nhan_nhiemvu` để nhận 1 cái."

        for tier in TIER_ORDER:
            lines = []
            for key, q in GUILD_QUESTS.items():
                if q["tier"] != tier:
                    continue
                line = f"`{key}` **{q['title']}**\n　{self._quest_board_line(q)}"
                daily_line = self._quest_daily_line(q, key, ctx.author.id)
                if daily_line:
                    line += f"\n　{daily_line}"
                lines.append(line)
            embed.add_field(name=TIER_DISPLAY_NAMES[tier], value="\n".join(lines), inline=False)

        embed.set_footer(
            text=(
                f"Đứng ở '{QUEST_BOARD_ZONE}' (Đại Sảnh) để /guildhall_nhan_nhiemvu · "
                f"đứng ở '{RECEPTION_ZONE}' để /guildhall_nop_nhiemvu."
            )
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="guildhall_nhan_nhiemvu",
        description="Nhận 1 nhiệm vụ từ Bảng Nhiệm Vụ — phải đứng đúng Bảng Nhiệm Vụ (Đại Sảnh).",
    )
    @app_commands.describe(quest_key="Nhiệm vụ muốn nhận (xem /guildhall_nhiemvu)")
    @app_commands.choices(quest_key=_quest_choices())
    async def guildhall_nhan_nhiemvu(self, ctx: commands.Context, quest_key: str):
        if not await self._require_zone(ctx, QUEST_BOARD_ZONE):
            return

        result = gq.accept_quest(self.bot, ctx.author.id, quest_key)
        if not result["ok"]:
            if result["reason"] == "invalid_quest":
                valid = ", ".join(f"`{k}`" for k in QUEST_KEYS)
                await ctx.send(f"❌ Nhiệm vụ `{quest_key}` không tồn tại — chọn 1 trong: {valid}")
                return
            if result["reason"] == "already_active":
                info = result["info"]
                await ctx.send(
                    f"❌ Bạn đang giữ **{info['quest']['title']}** rồi — nộp hoặc huỷ nó trước "
                    "(`/guildhall_nop_nhiemvu` / `/guildhall_huy_nhiemvu`)."
                )
                return
            if result["reason"] == "daily_limit_reached":
                reset_in = _fmt_duration(result["reset_in_seconds"])
                await ctx.send(
                    f"❌ Bạn đã dùng hết lượt hôm nay cho nhiệm vụ này "
                    f"(**{result['daily_count_today']}/{result['limit']}**) — có lượt mới sau "
                    f"**{reset_in}** (0h00 giờ Việt Nam)."
                )
                return
            return

        quest = result["quest"]
        await ctx.send(f"📜 Bạn vừa nhận nhiệm vụ **{quest['title']}** — {self._quest_accept_hint(quest)}")

    @commands.hybrid_command(
        name="guildhall_nop_nhiemvu",
        description="Nộp nhiệm vụ đang giữ (nếu đã đủ giờ) — phải đứng đúng Quầy Tiếp Tân (Đại Sảnh).",
    )
    async def guildhall_nop_nhiemvu(self, ctx: commands.Context):
        # 🔁 (Đổi zone) Nhận nhiệm vụ VẪN ở Bảng Nhiệm Vụ (xem guildhall_nhan_nhiemvu()
        # ở trên) — CHỈ riêng bước NỘP đổi sang Quầy Tiếp Tân, đúng tinh thần "Bảng chỉ
        # để xem/dán tờ rơi nhiệm vụ, còn xác nhận hoàn thành + nhận thưởng phải qua tay
        # người ở quầy", khớp lore thông thường của thể loại Hội Mạo Hiểm Giả.
        if not await self._require_zone(ctx, RECEPTION_ZONE):
            return

        result = gq.complete_quest(self.bot, ctx.author.id)
        if not result["ok"]:
            if result["reason"] == "no_active":
                await ctx.send("❌ Bạn hiện không giữ nhiệm vụ nào — dùng `/guildhall_nhan_nhiemvu` trước.")
                return
            if result["reason"] == "not_ready":
                info = result["info"]
                if info["type"] == "wait":
                    remaining = _fmt_duration(info["remaining_seconds"])
                    await ctx.send(f"⏳ Chưa xong — còn **{remaining}** nữa mới nộp được.")
                elif info["type"] == "fetch_material":
                    await ctx.send(
                        f"❌ Chưa đủ nguyên liệu — cần **{info['required']}x "
                        f"{material_display_name(info['material_key'])}**, hiện có **{info['have']}**."
                    )
                else:  # kill_count
                    scope = "Boss" if info.get("boss_only") else "quái"
                    await ctx.send(
                        f"❌ Chưa đủ tiến độ — cần hạ **{info['required_kills']} {scope}**, "
                        f"hiện mới đạt **{info['progress']}**."
                    )
                return
            return

        goll.add_goll(self.bot, ctx.author.id, result["reward"])
        material_line = ""
        if result["material_drop"] is not None:
            m_key, m_count = result["material_drop"]
            mat.add_material(self.bot, ctx.author.id, m_key, m_count)
            material_line = f"\n📦 Nhặt thêm được: **{material_display_name(m_key)} x{m_count}** (xem `!nguyen_lieu`)."

        # 🩹 (SỬA BUG) Trước đây quên gọi record_quest_result() — dù nộp bao nhiêu
        # nhiệm vụ, tổng ở Thẻ Mạo Hiểm Giả (/hmh_the) KHÔNG BAO GIỜ tăng vì
        # core/guild_rank.py chưa từng được báo có 1 nhiệm vụ vừa nộp xong. No-op an
        # toàn nếu chưa đăng ký Thẻ (record_quest_result() tự kiểm tra).
        grk.record_quest_result(self.bot, ctx.author.id, result["quest"]["tier"], result["success"])

        try:
            save_state(self.bot)
        except Exception:
            pass

        quest = result["quest"]
        daily_line = ""
        if result["daily_limit"] is not None:
            remaining = max(0, result["daily_limit"] - result["daily_count_today"])
            daily_line = f"\n🔁 Còn **{remaining}/{result['daily_limit']}** lượt hôm nay cho nhiệm vụ này."

        if result["success"]:
            await ctx.send(
                f"✅ Hoàn thành **{quest['title']}**! Nhận được **{goll.format_goll(result['reward'])}**."
                f"{material_line}{daily_line}"
            )
        else:
            await ctx.send(
                f"⚠️ **{quest['title']}** gặp trục trặc giữa chừng, không trọn vẹn — chỉ nhận bồi dưỡng "
                f"**{goll.format_goll(result['reward'])}**. Thử lại nhiệm vụ khác xem sao."
                f"{daily_line}"
            )

    @commands.hybrid_command(
        name="guildhall_huy_nhiemvu",
        description="Huỷ ngang nhiệm vụ đang giữ — KHÔNG phạt gì, dùng được ở bất kỳ đâu.",
    )
    async def guildhall_huy_nhiemvu(self, ctx: commands.Context):
        had_one = gq.abandon_quest(self.bot, ctx.author.id)
        if not had_one:
            await ctx.send("❌ Bạn hiện không giữ nhiệm vụ nào để huỷ.")
            return
        await ctx.send("🚫 Đã huỷ nhiệm vụ đang giữ — nhận 1 cái khác bất cứ lúc nào.")

    # ---------------------------------------------------------------
    # 🔑 Kho Lưu Trữ Vũ Khí/Vật Tư — bán nhu yếu phẩm đổi Goll (core/guild_supplies.py).
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="guildhall_kho",
        description="🔑 Xem Kho Vật Tư — nhu yếu phẩm đổi Goll (hồi Đói/Khát).",
    )
    async def guildhall_kho(self, ctx: commands.Context):
        balance = goll.get_goll(self.bot, ctx.author.id)
        embed = discord.Embed(
            title="🔑 Kho Lưu Trữ Vũ Khí/Vật Tư",
            description=f"Ví của bạn: **{goll.format_goll(balance)}**",
            color=COLOR_GUILD_HALL,
        )
        for key, item in GUILD_SUPPLIES.items():
            effect = item["effect"]
            effect_type = effect.get("type")
            # ⚠️ (SỬA BUG) Trước đây nhánh "else" giả định LUÔN có 2 key "hunger"/
            # "thirst" (đúng cho "both") — 2 món MỚI "health_potion"/"mana_potion"
            # dùng "type": "item" (không có 2 key đó) rơi vào chính nhánh này ->
            # KeyError, sập hẳn lệnh /guildhall_kho. Giờ dùng .get() an toàn + xử lý
            # ĐỦ 4 loại "type" hợp lệ (hunger/thirst/both/item, xem docstring
            # data/guild_supplies.py) + 1 nhánh fallback rõ ràng cho "type" thật sự lạ
            # — KHÔNG BAO GIỜ crash dù data khai thiếu/sai key.
            if effect_type == "hunger":
                effect_line = f"🍗 +{effect.get('value', 0)} Đói"
            elif effect_type == "thirst":
                effect_line = f"💧 +{effect.get('value', 0)} Khát"
            elif effect_type == "both":
                effect_line = f"🍗 +{effect.get('hunger', 0)} Đói, 💧 +{effect.get('thirst', 0)} Khát"
            elif effect_type == "item":
                use_effect = effect.get("use_effect") or {}
                use_type = use_effect.get("type")
                percent = round(use_effect.get("value", 0) * 100)
                if use_type == "heal_hardcore_hp_percent":
                    use_line = f"🩸 Hồi {percent}% trần Sinh Mệnh Tuần"
                elif use_type == "heal_mana_percent":
                    use_line = f"🔷 Hồi {percent}% trần Mana"
                elif use_type == "babel_restore_floor":
                    # 🆕 Đồng Hồ Quả Quýt Thỏ Trắng — KHÔNG hồi %, mà kích hoạt Khôi
                    # Phục Tiến Trình Tầng (core/babel_tower.py), nên không dùng `percent`.
                    use_line = (
                        f"🕰️ Kích hoạt Khôi Phục Tiến Trình Tầng {use_effect.get('floor')} "
                        "(đánh lại tầng đã vượt, không mất tiến trình hiện tại)"
                    )
                else:
                    use_line = "⚠️ Hiệu ứng dùng chưa cấu hình đúng — báo Admin kiểm tra `data/guild_supplies.py`."
                effect_line = f"{use_line}\n📦 Cất vào Túi Đồ — dùng sau qua `/dung {SUPPLY_DEPOT_SHOP_KEY} {key}`."
            else:
                effect_line = "⚠️ Hiệu ứng vật tư này chưa cấu hình đúng — báo Admin kiểm tra `data/guild_supplies.py`."
            embed.add_field(
                name=f"`{key}` {item['name']} — {item['price']} Đồng",
                value=f"{item['description']}\n{effect_line}",
                inline=False,
            )
        embed.set_footer(text=f"Đứng ở '{SUPPLY_DEPOT_ZONE}' (Chức Năng & Quản Lý) để /guildhall_mua.")
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="guildhall_mua",
        description="Mua 1 (hoặc nhiều) món từ Kho Vật Tư — phải đứng đúng Kho Lưu Trữ Vũ Khí/Vật Tư.",
    )
    @app_commands.describe(
        item_key="Món muốn mua (xem /guildhall_kho)",
        so_luong="Số lượng muốn mua cùng lúc (mặc định 1)",
    )
    @app_commands.choices(item_key=_supply_choices())
    async def guildhall_mua(self, ctx: commands.Context, item_key: str, so_luong: int = 1):
        if not await self._require_zone(ctx, SUPPLY_DEPOT_ZONE):
            return

        result = gs.buy_supply(self.bot, ctx.author.id, item_key, so_luong)
        if not result["ok"]:
            if result["reason"] == "invalid_item":
                valid = ", ".join(f"`{k}`" for k in SUPPLY_KEYS)
                await ctx.send(f"❌ Vật tư `{item_key}` không tồn tại — chọn 1 trong: {valid}")
                return
            if result["reason"] == "invalid_qty":
                await ctx.send("❌ `so_luong` phải lớn hơn 0.")
                return
            if result["reason"] == "insufficient_goll":
                await ctx.send(
                    f"❌ Không đủ Goll — cần **{goll.format_goll(result['total_price'])}** "
                    f"({so_luong} x {goll.format_goll(result['price'])}), "
                    f"bạn hiện có **{goll.format_goll(result['balance'])}**."
                )
                return
            return

        try:
            save_state(self.bot)
        except Exception:
            pass

        item = result["item"]
        qty = result["qty"]
        qty_note = f" x{qty}" if qty > 1 else ""
        if result["stored_item"]:
            await ctx.send(
                f"✅ Đã mua **{item['name']}**{qty_note} (-{goll.format_goll(result['total_price'])}) — "
                f"đã cất vào Túi Đồ (hiện có x{result['stored_qty']}), dùng qua "
                f"`/dung {SUPPLY_DEPOT_SHOP_KEY} {item_key}` bất cứ lúc nào.\n"
                f"💰 Số dư còn lại: **{goll.format_goll(result['balance_after'])}**."
            )
            return

        gain_lines = []
        if result["hunger_gain"]:
            gain_lines.append(f"🍗 +{result['hunger_gain']} Đói (hiện {result['hunger_after']}%)")
        if result["thirst_gain"]:
            gain_lines.append(f"💧 +{result['thirst_gain']} Khát (hiện {result['thirst_after']}%)")
        await ctx.send(
            f"✅ Đã mua **{item['name']}**{qty_note} (-{goll.format_goll(result['total_price'])}) — "
            + ", ".join(gain_lines)
            + f"\n💰 Số dư còn lại: **{goll.format_goll(result['balance_after'])}**."
        )

    # ---------------------------------------------------------------
    # 📦 Kho Nguyên Liệu Quái Vật — LỆNH PREFIX THUẦN (commands.command, KHÔNG
    # hybrid_command) CỐ Ý để KHÔNG tốn thêm slash slot — xem docstring đầu file
    # core/monster_materials.py để biết lý do (bot đã gần/sát trần 100 slash command
    # toàn cục của Discord). Rơi ra từ /guildhall_nop_nhiemvu (tier Vàng/Bạch Kim),
    # bán lại tại ĐÚNG Kho Lưu Trữ Vũ Khí/Vật Tư.
    # ---------------------------------------------------------------
    @staticmethod
    def _potion_use_line(item_key: str) -> str:
        """1 dòng ngắn mô tả use_effect của 1 Vật Tư dạng "item" (Bình Hồi Phục/Bình
        Ma Lực...) — dùng để người chơi biết ngay nó hồi bao nhiêu % mà không cần mở
        thêm /guildhall_kho tra lại."""
        item = get_supply(item_key)
        if item is None:
            return ""
        use_effect = item["effect"].get("use_effect", {})
        percent = round(use_effect.get("value", 0) * 100)
        if use_effect.get("type") == "heal_hardcore_hp_percent":
            return f" — hồi {percent}% trần Sinh Mệnh Tuần"
        if use_effect.get("type") == "heal_mana_percent":
            return f" — hồi {percent}% trần Mana"
        if use_effect.get("type") == "babel_restore_floor":
            return f" — kích hoạt Khôi Phục Tiến Trình Tầng {use_effect.get('floor')}"
        return ""

    @commands.command(
        name="nguyen_lieu",
        help=(
            "Xem Túi Đồ Hội Mạo Hiểm Giả — Nguyên Liệu Quái Vật + Vật Tư Kho Lưu Trữ "
            "(Bình Hồi Phục/Bình Ma Lực). Cú pháp: !nguyen_lieu"
        ),
    )
    async def nguyen_lieu(self, ctx: commands.Context):
        owned_materials = mat.get_materials(self.bot, ctx.author.id)
        owned_potions = inventory.get_potion_inventory(self.bot, ctx.author.id)

        embed = discord.Embed(title="🎒 Túi Đồ Hội Mạo Hiểm Giả", color=COLOR_GUILD_HALL)

        if not owned_materials and not owned_potions:
            embed.description = (
                "📭 Túi đồ hiện đang trống.\n"
                "📦 Nguyên Liệu Quái Vật rơi từ nhiệm vụ hạng 🟡 Vàng/⚪✨ Bạch Kim "
                "(`/guildhall_nop_nhiemvu`) hoặc dọn tầng Tháp Zenith.\n"
                "🧪 Vật Tư mua tại Kho Lưu Trữ Vũ Khí/Vật Tư (`/guildhall_mua`)."
            )
            await ctx.send(embed=embed)
            return

        if owned_materials:
            lines = []
            for key, count in sorted(owned_materials.items(), key=lambda kv: material_display_name(kv[0])):
                material = get_material(key)
                price = material["sell_price"] if material is not None else "?"
                lines.append(f"`{key}` **{material_display_name(key)}** x{count} — bán {price} Đồng/cái")
            embed.add_field(name="📦 Nguyên Liệu Quái Vật", value="\n".join(lines), inline=False)
        else:
            embed.add_field(
                name="📦 Nguyên Liệu Quái Vật",
                value="_(chưa có gì — hoàn thành nhiệm vụ Vàng/Bạch Kim hoặc dọn Tháp Zenith)_",
                inline=False,
            )

        if owned_potions:
            lines = []
            for key, count in sorted(owned_potions.items(), key=lambda kv: supply_display_name(kv[0])):
                use_line = self._potion_use_line(key)
                lines.append(f"`{key}` **{supply_display_name(key)}** x{count}{use_line}")
            embed.add_field(name="🧪 Vật Tư (Kho Lưu Trữ Vũ Khí/Vật Tư)", value="\n".join(lines), inline=False)
        else:
            embed.add_field(
                name="🧪 Vật Tư (Kho Lưu Trữ Vũ Khí/Vật Tư)",
                value="_(chưa có gì — mua Bình Hồi Phục/Bình Ma Lực qua `/guildhall_mua`)_",
                inline=False,
            )

        embed.set_footer(
            text=(
                f"Bán Nguyên Liệu: đứng ở '{SUPPLY_DEPOT_ZONE}' rồi !nguyen_lieu_ban <key> [số_lượng]. "
                f"Dùng Vật Tư: /dung {SUPPLY_DEPOT_SHOP_KEY} <key>."
            )
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="nguyen_lieu_ban",
        help="[Tại Kho Lưu Trữ Vũ Khí/Vật Tư] Bán nguyên liệu quái vật lấy Goll. Cú pháp: !nguyen_lieu_ban <key> [số_lượng=1]",
    )
    async def nguyen_lieu_ban(self, ctx: commands.Context, material_key: str, count: int = 1):
        if not await self._require_zone(ctx, SUPPLY_DEPOT_ZONE):
            return

        result = mat.sell_material(self.bot, ctx.author.id, material_key, count)
        if not result["ok"]:
            if result["reason"] == "invalid_material":
                valid = ", ".join(f"`{k}`" for k in MATERIAL_KEYS)
                await ctx.send(f"❌ Nguyên liệu `{material_key}` không tồn tại — chọn 1 trong: {valid}")
                return
            if result["reason"] == "invalid_count":
                await ctx.send("❌ Số lượng phải lớn hơn 0.")
                return
            if result["reason"] == "insufficient":
                await ctx.send(
                    f"❌ Bạn chỉ có **{result['have']}** {material_display_name(material_key)}, "
                    f"không đủ **{count}** để bán."
                )
                return
            return

        goll.add_goll(self.bot, ctx.author.id, result["total_price"])
        try:
            save_state(self.bot)
        except Exception:
            pass

        material = result["material"]
        await ctx.send(
            f"✅ Đã bán **{material['name']} x{result['count']}** — nhận **{goll.format_goll(result['total_price'])}**."
        )

    # ---------------------------------------------------------------
    # 🆕 [Admin] Cấp thẳng vật tư dạng Túi Đồ (Bình Hồi Phục/Bình Ma Lực/Đồng Hồ Quả
    # Quýt Thỏ Trắng...) từ Kho Vật Tư vào Túi Đồ 1 người — KHÔNG trừ Goll, dùng khi
    # bù đền/thưởng sự kiện. LỆNH PREFIX THUẦN (commands.command, KHÔNG hybrid_command)
    # cố ý để không tốn thêm slash slot, giống !nguyen_lieu/!nguyen_lieu_ban.
    # ---------------------------------------------------------------
    @commands.command(
        name="guildhall_cap_vat_tu",
        help=(
            "[Admin] Cấp thẳng N vật tư dạng Túi Đồ (Bình Hồi Phục/Bình Ma Lực/Đồng Hồ "
            "Quả Quýt Thỏ Trắng...) từ Kho Vật Tư vào Túi Đồ 1 người, KHÔNG trừ Goll — "
            "dùng khi bù đền/thưởng sự kiện. Cú pháp: "
            "!guildhall_cap_vat_tu @người item_key [số_lượng=1] (xem key ở `/guildhall_kho`)"
        ),
    )
    @commands.has_permissions(administrator=True)
    async def guildhall_cap_vat_tu(self, ctx: commands.Context, member: discord.Member,
                                     item_key: str, so_luong: int = 1):
        result = gs.admin_add_supply_item(self.bot, member.id, item_key, so_luong)
        if not result["ok"]:
            if result["reason"] == "invalid_item":
                valid = ", ".join(f"`{k}`" for k in SUPPLY_KEYS)
                await ctx.send(f"❌ Vật tư `{item_key}` không tồn tại — chọn 1 trong: {valid}")
                return
            if result["reason"] == "invalid_qty":
                await ctx.send("❌ `số_lượng` phải lớn hơn 0.")
                return
            if result["reason"] == "not_item_type":
                await ctx.send(
                    f"❌ `{item_key}` không phải vật tư dạng Túi Đồ (hồi Đói/Khát ngay lúc mua, "
                    "không có khái niệm 'cất trong Túi Đồ' để cấp thẳng) — dùng lệnh khác nếu cần bù nhóm này."
                )
                return
            return

        try:
            save_state(self.bot)
        except Exception:
            pass

        item = result["item"]
        qty = result["qty"]
        qty_note = f" x{qty}" if qty > 1 else ""
        await ctx.send(
            f"✅ Đã cấp **{item['name']}**{qty_note} cho {member.mention} — "
            f"hiện có x{result['stored_qty']} trong Túi Đồ."
        )

    # ---------------------------------------------------------------
    # 🆕 [Admin] Set thẳng Level (core/user_level.py) cho 1 người — hồi đầy Mana/Sinh
    # Mệnh Tuần theo trần MỚI, reset XP về 0. LỆNH PREFIX THUẦN, cùng lý do với
    # !guildhall_cap_vat_tu ở trên (không tốn slash slot).
    # ---------------------------------------------------------------
    @commands.command(
        name="guildhall_set_level",
        help=(
            f"[Admin] Set thẳng Level ({user_level.LEVEL_START}-{user_level.LEVEL_CAP}) cho 1 người, "
            "reset XP về 0, hồi đầy Mana + Sinh Mệnh Tuần theo trần Level mới. "
            "Cú pháp: !guildhall_set_level @người level"
        ),
    )
    @commands.has_permissions(administrator=True)
    async def guildhall_set_level(self, ctx: commands.Context, member: discord.Member, level: int):
        if not (user_level.LEVEL_START <= level <= user_level.LEVEL_CAP):
            await ctx.send(f"❌ Level phải trong khoảng **{user_level.LEVEL_START}-{user_level.LEVEL_CAP}**.")
            return

        result = user_level.admin_set_level(self.bot, member.id, level)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(
            f"✅ Đã set Level {member.mention}: **Level {result['level']}** "
            f"(XP reset về 0, đã hồi đầy Mana + Sinh Mệnh Tuần theo trần mới)."
        )

    @nguyen_lieu_ban.error
    async def _on_material_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ Số lượng phải là 1 số nguyên. Cú pháp: `!nguyen_lieu_ban <key> [số_lượng]`", ephemeral=True)
            return
        raise error

    @guildhall_nhan_nhiemvu.error
    @guildhall_mua.error
    async def _on_choice_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ Lựa chọn không hợp lệ.", ephemeral=True)
            return
        raise error

    @hmh_the.error
    @hmh_dat_hang.error
    @goll_cap.error
    @guildhall_cap_vat_tu.error
    @guildhall_set_level.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** mới dùng được lệnh này.", ephemeral=True)
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(GuildHallCog(bot))