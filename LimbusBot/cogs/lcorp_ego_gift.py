"""cogs/lcorp_ego_gift.py

Lệnh `/lcorp_ego_gift_*` — chỗ TIÊU đầu tiên cho ví Enke ("enkephalin", core/economy.py,
sinh ra từ /lcorp_collect) NGOÀI PE-Box.

⚠️ ĐỔI THIẾT KẾ (từ bản trước — lúc đó mua xong CẤP THẲNG luôn vào trận đang đánh, y hệt
give_random_gift() gốc): Gift giờ được MUA xong CẤT VÀO KHO ĐỒ RIÊNG (core/inventory.py,
namespace `ego_gift:<gift_key>`, tách biệt hoàn toàn Cổ Vật Dungeon lẫn món ăn/uống Quán
Xá dù CHUNG 1 dict lưu trữ) — giống hệt cách cogs/tavern.py cất món ăn/uống vào Kho Đồ
qua `!give` rồi người chơi tự `!dung` ra dùng SAU, KHÔNG còn cộng/áp hiệu ứng NGAY LÚC
mua nữa. Lý do đổi: Gift đã mua giờ:
    1. DÙNG ĐƯỢC khi đang ở trong 1 trận Dungeon/Apoc còn sống (`/lcorp_ego_gift_use`) —
       y hệt hành vi cũ, chỉ khác là chọn TỪ Kho Đồ đã có sẵn thay vì roll-rồi-cấp-luôn.
    2. HOẶC ở NGOÀI Dungeon, có thể TẶNG/"BÁN" cho người chơi khác qua
       `/lcorp_ego_gift_give` — y hệt tinh thần `!give` của cogs/tavern.py: lệnh này
       KHÔNG đụng gì tới ví Lunacy/Vé Quay/EnkE của người nhận (tiền nếu có trao đổi
       thật thì thu qua bot tiền tệ KHÁC — VD UnbelievaBoat, ₡ — hoàn toàn NGOÀI phạm vi
       bot, giống cách Chủ Quán thu tiền món ăn/uống), bot chỉ lo đúng phần chuyển item.

4 lệnh:
    /lcorp_ego_gift_buy       — [Enke] Mua 1 Gift (theo rarity chỉ định hoặc random giá
                                 rẻ hơn), CẤT vào Kho Đồ riêng. KHÔNG cần đang trong trận.
    /lcorp_ego_gift_inventory — Xem các Gift đang có trong Kho Đồ (của mình, hoặc người
                                 khác nếu bạn là Admin).
    /lcorp_ego_gift_use       — Kích hoạt 1 Gift ĐÃ MUA cho CẢ ĐỘI đang đánh — CHỈ dùng
                                 được khi đang ở kênh có 1 trận Dungeon/Apoc còn sống VÀ
                                 bạn là thành viên trận đó (Gift áp thẳng vào
                                 run.team_gifts qua core/dungeon_gift_engine.py::
                                 add_specific_gift(), KHÔNG lưu trước được cho trận sau —
                                 y hệt giới hạn gốc của give_random_gift()). Trừ đúng 1
                                 Gift khỏi Kho Đồ NẾU áp dụng thành công (đội CHƯA sở hữu
                                 sẵn Gift đó) — thất bại thì KHÔNG mất item.
    /lcorp_ego_gift_give      — Tặng/"bán" 1 (hoặc nhiều) Gift từ Kho Đồ CỦA BẠN sang Kho
                                 Đồ của người khác — KHÔNG trừ/cộng bất kỳ tiền tệ nào
                                 của bot, giao dịch thật (nếu có) diễn ra NGOÀI bot.

Tách RIÊNG file, KHÔNG đụng cogs/lcorp.py hay cogs/dungeon.py hiện có — load độc lập
qua main.py::setup_hook() (thêm "cogs.lcorp_ego_gift" vào danh sách cog nạp), theo ĐÚNG
quy ước cogs/lcorp_hr.py, cogs/lcorp_work_actions.py.

💰 GIÁ MUA — quy đổi theo RARITY (Cấp càng hiếm càng đắt, mirror tinh thần
INSTINCT_FEED_ENKE_BONUS_BY_TIER của core/lcorp.py: EnkE "quý" tăng dần theo độ hiếm
đổi được). Không chỉ định rarity -> random theo ĐÚNG trọng số gốc
(dungeon_gift_engine.RARITY_WEIGHTS), giá RẺ HƠN vì người chơi chịu rủi ro RNG.
"""
import random

import discord
from discord.ext import commands
from discord import app_commands

from config import COLOR_LCORP, EMOJI_ENKEPHALIN
from core import economy
from core import dungeon_gift_engine
from core.storage import save_state
from core.inventory import (
    add_item as inv_add_item,
    remove_item as inv_remove_item,
    get_item_count as inv_get_item_count,
    ego_gift_item_key,
    get_ego_gift_inventory,
)
from data.dungeon_gifts_db import DUNGEON_GIFTS, RARITY_DISPLAY, RARITY_ORDER

ENKE_CURRENCY = "enkephalin"

# Giá quy đổi CỐ ĐỊNH theo rarity — chỉ định rõ rarity nào thì trả ĐÚNG giá đó, chắc
# chắn nhận được 1 Gift thuộc đúng rarity đó (roll ngẫu nhiên TRONG tier).
EGO_GIFT_ENKE_COST_BY_RARITY: dict[str, int] = {
    "common": 150,
    "rare": 350,
    "epic": 700,
    "legendary": 1500,
}
# Không chỉ định rarity -> random theo trọng số gốc (RARITY_WEIGHTS) — giá RẺ HƠN cả
# "common" vì có rủi ro roll trúng rarity thấp, đổi lại có cơ hội (dù nhỏ) trúng
# "legendary" chỉ với giá này.
EGO_GIFT_ENKE_COST_RANDOM = 120

RARITY_CHOICES = [
    app_commands.Choice(name=RARITY_DISPLAY[r], value=r) for r in RARITY_ORDER
]

RARITY_SORT_ORDER = {r: i for i, r in enumerate(RARITY_ORDER)}


def _gift_display(gift_key: str) -> tuple[str, str, str]:
    """(tên hiển thị, rarity, mô tả) an toàn — trả về dòng '❓ đã ngừng hỗ trợ' nếu
    gift_key lạ (VD Gift bị xoá khỏi DUNGEON_GIFTS sau 1 bản cập nhật, Kho Đồ người chơi
    vẫn còn key cũ)."""
    data = DUNGEON_GIFTS.get(gift_key)
    if data is None:
        return f"❓ {gift_key} (Gift đã ngừng hỗ trợ)", "zzz", "_(không còn dữ liệu)_"
    return data["name"], data["rarity"], data["desc"]


def _sorted_gift_keys(gift_keys) -> list[str]:
    return sorted(
        gift_keys,
        key=lambda k: (RARITY_SORT_ORDER.get(DUNGEON_GIFTS.get(k, {}).get("rarity"), 99), k),
    )


class LCorpEgoGiftCog(commands.Cog):
    """Cog chứa 4 lệnh /lcorp_ego_gift_* — mua Gift bằng Enke, cất Kho Đồ, dùng vào
    trận đang đánh, hoặc tặng/"bán" cho người chơi khác."""

    def __init__(self, bot):
        self.bot = bot

    def _safe_save(self) -> None:
        try:
            save_state(self.bot)
        except Exception:
            pass

    # ---------------------------------------------------------------
    # 💰 MUA — cất thẳng vào Kho Đồ, KHÔNG cần đang trong trận nào.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_ego_gift_buy",
        description="[Enke] Mua 1 E.G.O Gift thật, cất vào Kho Đồ — dùng vào trận sau qua /lcorp_ego_gift_use.",
    )
    @app_commands.describe(rarity="Chỉ định Cấp hiếm muốn mua (bỏ trống = random, giá rẻ hơn nhưng may rủi)")
    @app_commands.choices(rarity=RARITY_CHOICES)
    async def lcorp_ego_gift_buy(self, ctx: commands.Context, rarity: str | None = None):
        cost = EGO_GIFT_ENKE_COST_BY_RARITY.get(rarity, EGO_GIFT_ENKE_COST_RANDOM) if rarity else EGO_GIFT_ENKE_COST_RANDOM
        balance = economy.get_balance(self.bot, ctx.author.id, ENKE_CURRENCY)
        if balance < cost:
            await ctx.send(
                f"❌ Không đủ EnkE — cần **{cost}{EMOJI_ENKEPHALIN}**, bạn hiện có "
                f"**{balance}{EMOJI_ENKEPHALIN}** (thu hoạch thêm qua `/lcorp_collect`).",
                ephemeral=True,
            )
            return

        pool = dungeon_gift_engine.gifts_by_rarity(rarity) if rarity else list(DUNGEON_GIFTS.keys())
        if not pool:
            await ctx.send("❌ Hiện chưa có Gift nào thuộc Cấp hiếm này trong dữ liệu.", ephemeral=True)
            return

        if rarity:
            gift_key = random.choice(pool)
        else:
            weights = [dungeon_gift_engine.RARITY_WEIGHTS.get(DUNGEON_GIFTS[k]["rarity"], 1) for k in pool]
            gift_key = random.choices(pool, weights=weights, k=1)[0]

        economy.deduct_currency(self.bot, ctx.author.id, ENKE_CURRENCY, cost)
        new_count = inv_add_item(self.bot, ctx.author.id, ego_gift_item_key(gift_key), 1)
        self._safe_save()

        name, gift_rarity, desc = _gift_display(gift_key)
        new_balance = economy.get_balance(self.bot, ctx.author.id, ENKE_CURRENCY)

        embed = discord.Embed(
            title="🎁 Đã Mua E.G.O Gift",
            description=(
                f"{ctx.author.mention} vừa chi **{cost}{EMOJI_ENKEPHALIN}** — nhận được "
                f"{RARITY_DISPLAY.get(gift_rarity, '')} **{name}**, đã cất vào Kho Đồ "
                f"(hiện có **{new_count}**)."
            ),
            color=COLOR_LCORP,
        )
        embed.add_field(name="📋 Hiệu Ứng", value=desc, inline=False)
        embed.add_field(name=f"{EMOJI_ENKEPHALIN} Số Dư Enke Còn Lại", value=f"`{new_balance}`", inline=True)
        embed.set_footer(text="Dùng /lcorp_ego_gift_use khi đang ở trong 1 trận Dungeon/Apoc để kích hoạt cho cả đội.")
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # 🎒 XEM KHO ĐỒ
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_ego_gift_inventory",
        description="Xem các E.G.O Gift đang có trong Kho Đồ (chưa dùng vào trận nào).",
    )
    @app_commands.describe(member="[Tuỳ chọn] Xem Kho Đồ của người khác (chỉ Admin)")
    async def lcorp_ego_gift_inventory(self, ctx: commands.Context, member: discord.Member = None):
        target = ctx.author
        if member is not None and member.id != ctx.author.id:
            is_admin = isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator
            if not is_admin:
                await ctx.send("❌ Chỉ Admin mới xem được Kho Đồ Gift của người khác!", ephemeral=True)
                return
            target = member

        gifts = get_ego_gift_inventory(self.bot, target.id)
        embed = discord.Embed(title=f"🎁 Kho Đồ E.G.O Gift — {target.display_name}", color=COLOR_LCORP)

        if not gifts:
            embed.description = (
                "_(Trống — chưa mua Gift nào. Dùng `/lcorp_ego_gift_buy` để mua bằng EnkE.)_"
            )
        else:
            lines = []
            for gift_key in _sorted_gift_keys(gifts.keys()):
                qty = gifts[gift_key]
                name, rarity, desc = _gift_display(gift_key)
                emoji = RARITY_DISPLAY.get(rarity, "⚪")
                lines.append(f"{emoji} **{name}** x**{qty}**\n　_{desc}_")
            embed.description = "\n\n".join(lines)
            embed.set_footer(
                text="/lcorp_ego_gift_use để kích hoạt vào trận đang đánh · "
                     "/lcorp_ego_gift_give để tặng/bán cho người khác."
            )
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # ⚡ DÙNG — kích hoạt 1 Gift đã mua cho cả đội đang đánh.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_ego_gift_use",
        description="Kích hoạt 1 E.G.O Gift đã mua cho cả đội — phải đang ở trong 1 trận Dungeon/Apoc.",
    )
    @app_commands.describe(gift="Tên Gift muốn dùng (VD: 'Faith' hoặc gõ 1 phần tên)")
    async def lcorp_ego_gift_use(self, ctx: commands.Context, *, gift: str):
        run = self.bot.active_dungeons.get(ctx.channel.id) if hasattr(self.bot, "active_dungeons") else None
        if run is None:
            await ctx.send(
                "❌ Lệnh này chỉ dùng được TRONG kênh đang có 1 trận Dungeon/Apoc còn sống "
                "— Gift được áp thẳng vào trận đang đánh, không dùng trước được.",
                ephemeral=True,
            )
            return

        if ctx.author.id not in run.players:
            await ctx.send("❌ Bạn không phải thành viên tổ đội đang đánh ở trận này.", ephemeral=True)
            return

        owned = get_ego_gift_inventory(self.bot, ctx.author.id)
        if not owned:
            await ctx.send(
                "❌ Bạn chưa sở hữu Gift nào trong Kho Đồ — dùng `/lcorp_ego_gift_buy` để mua trước.",
                ephemeral=True,
            )
            return

        # Khớp trực tiếp theo gift_key TRƯỚC, rồi mới rơi về khớp gần đúng theo TÊN HIỂN
        # THỊ (không phân biệt hoa/thường) — cùng kiểu cogs/dungeon.py::/use_item.
        query = gift.strip()
        gift_key = query if query in owned else None
        if gift_key is None:
            query_lower = query.lower()
            candidates = [k for k in owned if query_lower in _gift_display(k)[0].lower()]
            if len(candidates) == 1:
                gift_key = candidates[0]
            elif len(candidates) > 1:
                names = ", ".join(f"**{_gift_display(k)[0]}**" for k in candidates)
                await ctx.send(
                    f"❌ Có nhiều Gift khớp với `{query}`: {names}. Gõ tên đầy đủ hơn để chọn chính xác.",
                    ephemeral=True,
                )
                return
            else:
                await ctx.send(
                    f"❌ Bạn không có Gift nào khớp `{query}` trong Kho Đồ — xem `/lcorp_ego_gift_inventory`.",
                    ephemeral=True,
                )
                return

        # Roll TRƯỚC (ở đây là áp dụng thẳng, không có RNG), chỉ trừ item NẾU thật sự
        # cấp được — tránh mất Gift oan khi đội đã sở hữu sẵn Gift đó rồi.
        applied = dungeon_gift_engine.add_specific_gift(run, gift_key)
        name, rarity, desc = _gift_display(gift_key)
        if not applied:
            await ctx.send(
                f"⚠️ Đội đã sở hữu sẵn **{name}** trong trận này rồi — Gift KHÔNG trùng lặp được, "
                "chưa tiêu Gift nào trong Kho Đồ. Thử Gift khác.",
                ephemeral=True,
            )
            return

        inv_remove_item(self.bot, ctx.author.id, ego_gift_item_key(gift_key), 1)
        self._safe_save()

        remaining = inv_get_item_count(self.bot, ctx.author.id, ego_gift_item_key(gift_key))
        embed = discord.Embed(
            title="🎁 Đã Kích Hoạt E.G.O Gift",
            description=(
                f"{ctx.author.mention} vừa kích hoạt {RARITY_DISPLAY.get(rarity, '')} **{name}** "
                f"cho cả đội trong trận này — còn lại **{remaining}** trong Kho Đồ."
            ),
            color=COLOR_LCORP,
        )
        embed.add_field(name="📋 Hiệu Ứng", value=desc, inline=False)
        embed.set_footer(text="Gift áp dụng NGAY cho trận đang đánh — không lưu được cho trận sau.")
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # 🎁 TẶNG / "BÁN" — chuyển Gift sang Kho Đồ người khác, KHÔNG đụng tiền tệ bot.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="lcorp_ego_gift_give",
        description="Tặng/bán 1 E.G.O Gift từ Kho Đồ của bạn cho người khác — KHÔNG đụng ví Lunacy/Vé Quay/EnkE của bot.",
    )
    @app_commands.describe(
        gift="Tên Gift muốn tặng (VD: 'Faith' hoặc gõ 1 phần tên)",
        member="Người nhận",
        qty="Số lượng muốn tặng (mặc định 1)",
    )
    async def lcorp_ego_gift_give(self, ctx: commands.Context, gift: str, member: discord.Member, qty: int = 1):
        if qty <= 0:
            await ctx.send("❌ `qty` phải lớn hơn 0!", ephemeral=True)
            return
        if member.id == ctx.author.id:
            await ctx.send("❌ Không tặng được cho chính mình!", ephemeral=True)
            return
        if member.bot:
            await ctx.send("❌ Không tặng được cho bot!", ephemeral=True)
            return

        owned = get_ego_gift_inventory(self.bot, ctx.author.id)
        query = gift.strip()
        gift_key = query if query in owned else None
        if gift_key is None:
            query_lower = query.lower()
            candidates = [k for k in owned if query_lower in _gift_display(k)[0].lower()]
            if len(candidates) == 1:
                gift_key = candidates[0]
            elif len(candidates) > 1:
                names = ", ".join(f"**{_gift_display(k)[0]}**" for k in candidates)
                await ctx.send(
                    f"❌ Có nhiều Gift khớp với `{query}`: {names}. Gõ tên đầy đủ hơn để chọn chính xác.",
                    ephemeral=True,
                )
                return
            else:
                await ctx.send(
                    f"❌ Bạn không có Gift nào khớp `{query}` trong Kho Đồ — xem `/lcorp_ego_gift_inventory`.",
                    ephemeral=True,
                )
                return

        have = owned.get(gift_key, 0)
        if have < qty:
            name, _, _ = _gift_display(gift_key)
            await ctx.send(
                f"❌ Bạn chỉ có **{have}** **{name}**, không đủ **{qty}** để tặng.",
                ephemeral=True,
            )
            return

        item_key = ego_gift_item_key(gift_key)
        inv_remove_item(self.bot, ctx.author.id, item_key, qty)
        new_count = inv_add_item(self.bot, member.id, item_key, qty)
        self._safe_save()

        name, rarity, _ = _gift_display(gift_key)
        qty_text = f" x{qty}" if qty > 1 else ""
        embed = discord.Embed(
            title="🎁 Đã Chuyển Nhượng E.G.O Gift",
            description=(
                f"{ctx.author.mention} vừa chuyển {RARITY_DISPLAY.get(rarity, '')} **{name}{qty_text}** "
                f"cho {member.mention} — {member.mention} hiện có **{new_count}** món này trong Kho Đồ."
            ),
            color=COLOR_LCORP,
        )
        embed.set_footer(
            text="Lệnh này KHÔNG thu/trả bất kỳ Lunacy, Vé Quay hay EnkE nào — nếu có giao dịch "
                 "thật (VD bán lấy ₡), 2 bên tự thoả thuận NGOÀI bot (VD qua bot tiền tệ khác)."
        )
        await ctx.send(embed=embed)

    @lcorp_ego_gift_buy.error
    @lcorp_ego_gift_use.error
    @lcorp_ego_gift_give.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ Tham số không hợp lệ.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(LCorpEgoGiftCog(bot))