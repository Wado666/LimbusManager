"""cogs/babel_restore.py

Lệnh XEM item KHÔI PHỤC TIẾN TRÌNH TẦNG của Tháp Zenith (Babel) — mua bằng Goll (giá
cao), dùng để ĐÁNH LẠI 1 tầng đã vượt (hiện có: Tầng 50 — Alice, Tầng 100 — Briar Rose) mà KHÔNG mất tiến
trình hiện tại.

    Mỗi lúc chỉ khôi phục được 1 tầng (đang dở thì báo already_active).
    Bạn đang ở Tầng 71, dùng item -> `/babel_enter` (không chỉ định tầng) đưa bạn vào
    Tầng 50. Dọn sạch Tầng 50 (nhận drop/nguyên liệu/tiến độ nhiệm vụ boss như bình
    thường) -> tiến trình tự quay về Tầng 71. 🆕 Item CHỈ thật sự bị trừ NGAY LÚC dọn
    sạch thành công tầng đó (không mất lúc dùng/kích hoạt) — Chết/Toàn diệt/bỏ dở giữa
    chừng KHÔNG mất item, khôi phục vẫn còn, dùng `/babel_enter` vào lại bất cứ lúc nào
    tới khi dọn được.

🆕 BÁN QUA KHO VẬT TƯ — item này giờ MUA/DÙNG qua đúng luồng Kho Lưu Trữ Vũ Khí/Vật
Tư có sẵn (KHÔNG còn lệnh `!babel_restore_buy`/`!babel_restore_use` riêng nữa):
    Mua : `/guildhall_mua babel_restore_floor_50` (hoặc `_100`; đứng đúng zone 🔑, xem cogs/guild_hall.py)
    Dùng: `/dung kho_vat_tu babel_restore_floor_50` (hoặc `_100`; xem cogs/tavern.py)
Logic mua/dùng nằm ở core/guild_supplies.py::buy_supply()/use_supply_item(), nối sang
core/babel_tower.py::activate_restore_floor() lúc DÙNG. Data (giá/tên/mô tả) nằm ở
data/guild_supplies.py::GUILD_SUPPLIES["babel_restore_floor_50"/"babel_restore_floor_100"]. Cog này CHỈ còn lo
lệnh xem trạng thái — mọi tầng Khôi Phục khác (nếu sau này thêm) tự động hiện ra nếu
được khai báo đúng cặp RESTORE_FLOORS (babel_tower.py) + GUILD_SUPPLIES (khớp floor).

    !babel_restore   — xem item đang có (đọc từ Túi Đồ), giá, trạng thái khôi phục.

Load qua main.py::setup_hook() (thêm "cogs.babel_restore" vào danh sách nạp, đặt cạnh
"cogs.babel_party").
"""
import discord
from discord.ext import commands

from config import COLOR_EQUIP
from core import babel_tower
from core import goll
from core import guild_supplies as gs
from core import inventory
from data.guild_supplies import SUPPLY_DEPOT_SHOP_KEY

# 🆕 Dùng CHUNG guild_supplies.find_restore_item_for_floor() (thay vì tự quét
# GUILD_SUPPLIES riêng ở đây) — cùng 1 chỗ với use_supply_item() và
# consume_restore_item_on_floor_clear(), tránh lệch nhau nếu sau này sửa cách quét.
_restore_item_for_floor = gs.find_restore_item_for_floor


class BabelRestoreCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(
        name="babel_restore",
        help="Xem item Khôi Phục Tiến Trình Tầng (đánh lại tầng đã vượt mà không mất tiến trình). Cú pháp: !babel_restore",
    )
    async def babel_restore(self, ctx: commands.Context):
        uid = ctx.author.id
        highest = babel_tower.get_highest_floor_cleared(self.bot, uid)
        active = babel_tower.get_active_restore_floor(self.bot, uid)

        embed = discord.Embed(
            title="🕰️ Khôi Phục Tiến Trình Tầng",
            description=(
                "Đánh lại 1 tầng ĐÃ vượt mà **không mất tiến trình hiện tại**: mua ở Kho Lưu Trữ "
                "Vũ Khí/Vật Tư, dùng bằng `/dung`, vào lại tầng đó (`/babel_enter` không chỉ định "
                "tầng), dọn sạch để nhận drop/nguyên liệu/tiến độ nhiệm vụ boss rồi tự quay về "
                "đúng tầng tiến trình của bạn.\n"
                "🆕 Item chỉ **thật sự mất** khi bạn **dọn sạch thành công** tầng đó — Chết/Toàn "
                "diệt/bỏ dở giữa chừng không mất gì, cứ vào lại đánh tiếp."
            ),
            color=COLOR_EQUIP,
        )
        for floor in babel_tower.RESTORE_FLOORS:
            item_key, item = _restore_item_for_floor(floor)
            if item is None:
                # Khai báo ở babel_tower.RESTORE_FLOORS nhưng chưa thêm vào shop —
                # báo rõ thay vì âm thầm bỏ qua, để bắt lỗi cấu hình sớm.
                embed.add_field(
                    name=f"⚠️ Tầng {floor}",
                    value="Chưa có item tương ứng trong Kho Vật Tư (thiếu entry `babel_restore_floor` khớp floor này).",
                    inline=False,
                )
                continue
            have = inventory.get_item_count(self.bot, uid, inventory.potion_item_key(item_key))
            embed.add_field(
                name=f"{item['name']} — Tầng {floor}",
                value=(f"Giá: **{goll.format_goll(item['price'])}** · Đang có: **{have}**\n"
                       f"Mua: `/guildhall_mua {item_key}` · Dùng: `/dung {SUPPLY_DEPOT_SHOP_KEY} {item_key}`"),
                inline=False,
            )
        status = f"Tiến trình thật: đã dọn tới **Tầng {highest}** (tiếp theo: Tầng {highest + 1})."
        if active is not None:
            status += f"\n🕰️ ĐANG khôi phục **Tầng {active}** — `/babel_enter` sẽ vào Tầng {active}; dọn xong sẽ về Tầng {highest + 1}."
        embed.add_field(name="📍 Trạng Thái", value=status, inline=False)
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(BabelRestoreCog(bot))
