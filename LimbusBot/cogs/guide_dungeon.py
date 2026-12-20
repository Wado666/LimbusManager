"""cogs/guide_dungeon.py

Cẩm nang Hầm Ngục — lệnh `!guide_dungeon` (đúng tên mà trang /guide "PvP & Hầm Ngục" đang
trỏ tới). Mô tả TỪNG lệnh chiến đấu, cơ chế Ô Hành Động, Clash/Stagger, Block/Evade nhắm
Quái, trinh sát, và bộ skill phòng thủ của Rodion (Fuck Off!/Precognition).

⚠️ Dùng prefix `!` thuần (KHÔNG hybrid/slash): bot đã chạm trần 100 Slash Command của
Discord (xem ghi chú đầu cogs/combat.py), không còn chỗ cho lệnh slash mới.

Các con số của Rodion đọc THẲNG từ core/rodion.py nên tự khớp khi bạn chỉnh
FO_DMG_MIN/MAX, PRECOG_DMG_MIN/MAX... — không cần sửa lại text ở đây.
"""
import discord
from discord.ext import commands

from core import rodion

GUIDE_COLOR = 0x2ECC71


def _r(name: str, default):
    """Đọc hằng số từ core/rodion.py, rơi về default nếu hằng đó không tồn tại."""
    return getattr(rodion, name, default)


def _build_sections() -> dict[str, tuple[str, str, str]]:
    """{key: (label, emoji, nội dung)} — dựng lúc gọi lệnh để số của Rodion luôn mới nhất."""
    fo_min, fo_max = _r("FO_DMG_MIN", "?"), _r("FO_DMG_MAX", "?")
    pc_min, pc_max = _r("PRECOG_DMG_MIN", "?"), _r("PRECOG_DMG_MAX", "?")
    fo_dice, pc_dice = _r("FO_DICE", 2), _r("PRECOG_DICE", 2)

    overview = (
        "Hầm Ngục là chế độ PvE: bạn (và đồng đội) đánh dọn từng tầng Quái, tầng nào cũng khó hơn.\n\n"
        "**Vào / ra trận**\n"
        "`/dungeon teammates:@A @B` — vào Hầm Ngục, tag không giới hạn đồng đội, cả team dồn sát thương chung.\n"
        "`/quit` — thoát ngay.\n"
        "`/dungeon_gifts` — xem E.G.O Gift cả tổ đội đang sở hữu.\n"
        "`!dungeon_resend_room` — gửi lại sảnh chờ Room nếu nút bấm cũ bị 'chết' sau khi bot restart.\n\n"
        "**Quy ước gõ lệnh**\n"
        "Các lệnh chiến đấu bên dưới đều gõ bằng `!` (không còn dùng `/`).\n"
        "Trong Dungeon, hầu hết lệnh cần thêm **SỐ THỨ TỰ QUÁI** ở cuối, ví dụ `!attack 2` = đánh Quái số 2. "
        "Với `!skill`, số Skill đứng trước, số Quái đứng sau: `!skill 1 2` = Skill số 1, nhắm Quái số 2.\n"
        "Gõ `!result` để xem kết quả lượt vừa rồi."
    )

    commands_text = (
        "**Tấn công** (cần số Quái nếu đang ở Dungeon)\n"
        "`!attack [số quái]` — đánh thường.\n"
        "`!skill <tên/số> [số quái]` — dùng Skill (có hồi chiêu riêng).\n"
        "`!focus [số quái]` — Đòn Tụ Lực: sát thương cố định = ATK tối đa, có hồi chiêu riêng.\n"
        "`!clash [số quái]` — chủ động lao vào Đụng Độ với đòn của Quái.\n"
        "`!ego [số quái]` — Tuyệt Kỹ E.G.O (Burst): tốn Sanity, có nguy cơ Ăn Mòn.\n"
        "`!awaken` — Manifest E.G.O (Trạng Thái): tốn HP, tự động Counter nhiều lượt.\n\n"
        "**Phòng thủ**\n"
        "`!block [số quái]` — đỡ đòn (so Coin từng vòng với đòn của Quái).\n"
        "`!evade [số quái]` — né đòn, tỉ lệ dựa vào Sanity.\n\n"
        "**Khác**\n"
        "`!result` — xem kết quả lượt.\n"
        "`!surrender` — đầu hàng, thoát trận và tự xử thua."
    )

    slots_text = (
        "Mỗi lệnh hành động (attack, skill, block, evade...) tiêu **1 Ô**. Sau mỗi lệnh bot báo "
        "`đã dùng X/Y — còn Z Ô`.\n\n"
        "• Turn 1: mỗi Fixer có 1 Ô.\n"
        "• Từ Turn 2: mỗi turn thêm 1 Ô cho 1 Fixer còn sống (ngẫu nhiên), cộng dồn tới trần 12 Ô chung cả team.\n"
        "• Turn chỉ kết thúc khi mọi Fixer còn sống đã dùng hết Ô.\n\n"
        "**Quái không có Ô.** Quái chỉ đánh đúng 1 lần mỗi turn, ở **Ô đầu tiên** của turn. "
        "Vì vậy:\n"
        "• Lệnh đầu tiên của bạn trong turn là lúc Quái ra đòn — đây là lúc Block/Evade/Clash có tác dụng.\n"
        "• Các Ô còn lại trong cùng turn, Quái không còn đòn mới để đấu lại, nên đòn tấn công của bạn là "
        "**Đánh Đơn Phương** (resolve ngay).\n"
        "• Mục \"Kẻ Địch (Lượt Tiếp Theo)\" cho biết Quái đang nhắm ai hoặc đang Thủ thế/Đợi né."
    )

    clash_text = (
        "**Block / Evade nhắm Quái**\n"
        "`!block 3` / `!evade 3` — chỉ đối đầu với đòn của **đúng Quái 3**. Quái khác đánh vào bạn thì "
        "coi như không bị cản (Unopposed). Bỏ trống số = đỡ/né mọi Quái.\n\n"
        "**Block thắng/thua (so Coin từng vòng)**\n"
        "• Thắng: chặn được đòn, bên đỡ có thể kèm hiệu ứng riêng của id.\n"
        "• Hòa: cả hai vỡ sạch Coin, không ai mất máu.\n"
        "• Thua: bị **Stagger** — nhận sát thương bằng Coin Power ×2, rồi trong lúc choáng còn bị bồi thêm đòn.\n"
        "Clash ăn trọn sát thương; phá Block bằng Skill thì Stagger nhân đôi.\n\n"
        "**Đọc kết quả lượt**\n"
        "Embed \"Kết Quả Lượt\" chỉ chứa phần mở đầu lượt (Burn/Tremor/DoT). Diễn biến từng actor "
        "(Quái đánh, Clash, né, sát thương) nằm ở các embed riêng ngay bên dưới nó — cuộn xuống để xem."
    )

    scout_text = (
        "`!check <hành_động> [số quái]` — trinh sát khoảng ATK/DEF của Quái/đối thủ (KHÔNG lộ số thật, "
        "chỉ mình bạn thấy). `hành_động` là một trong: attack, focus, block, clash, skill.\n"
        "`!nham <hành_động> [số quái] [skill]` — xem trước khoảng Power Clash dự kiến của BẠN so với mục tiêu "
        "trước khi quyết định ra đòn. Chỉ cần điền `skill` (tên hoặc số) khi hành động là skill.\n\n"
        "Cả hai chỉ để tham khảo, **không tiêu Ô**."
    )

    rodion_text = (
        "Rodion có 2 skill phòng thủ riêng, **không dùng ATK**, có dice + sát thương riêng, **0 CD**.\n\n"
        f"🔫 **Fuck Off!** (`!block [số quái]`, Defense 1)\n"
        f"• {fo_dice} Coin, [Clashable Counter]. Chỉ tốn Eye khi có Quái thật sự đánh vào bạn "
        f"(−{_r('FO_EYE_COST', 4)} Eye).\n"
        f"• Final Power +1 cho mỗi {_r('FO_FINAL_POWER_PER', 4)} (Bỏng + Chấn Động) trên mục tiêu, tối đa +{_r('FO_FINAL_POWER_CAP', 2)}.\n"
        f"• Thắng Clash: kẻ tấn công nhận **2 Bỏng + 2 Chấn Động**, và bị phản đòn — mỗi Coin còn lại gây "
        f"**{fo_min}–{fo_max}** sát thương.\n"
        f"• Cuối lượt, nếu Acceleration Round < {_r('DEFENSE_RELOAD_TO', 5)} thì nạp lại lên {_r('DEFENSE_RELOAD_TO', 5)}.\n\n"
        f"💨 **Precognition** (`!evade [số quái]`, Defense 2)\n"
        f"• Giải bằng **Clash Coin như Block**: Coin Precognition (+Power theo Eye) so từng vòng với Coin đòn của Quái — "
        f"thắng = né thành công, hòa = cả hai vỡ Coin không ai mất máu, thua = bị trúng đòn.\n"
        f"• Coin Power +1 mỗi 2 Eye (tối đa +4); Base Power +1 mỗi 2 Eye vượt 10 (tối đa +4).\n"
        f"• Khi dùng: +{_r('PRECOG_ON_USE_POISE', 3)} Poise (1 lần/lượt). Skill End: −{_r('PRECOG_SKILL_END_EYE', 2)} Eye.\n"
        f"• Né thành công: +{_r('PRECOG_ON_EVADE_POISE', 2)} Poise và +{_r('PRECOG_ON_EVADE_SP', 3)} SP "
        f"(mỗi thứ tối đa {_r('PRECOG_EVADE_REWARD_CAP', 2)} lần/lượt).\n"
        f"• Né sạch đòn: phản đòn {pc_dice} Coin, mỗi Coin **{pc_min}–{pc_max}** sát thương (1 lần/lượt).\n\n"
        f"👁️ **Eye of Precognition** — vào trận có {_r('EYE_START', 30)} Stack, mất tối đa "
        f"{_r('EYE_MAX_LOSS_PER_TURN', '?')} mỗi lượt. Block/Evade không tốn Eye nếu không có ai nhắm bạn."
    )

    return {
        "overview": ("Tổng Quan", "🗝️", overview),
        "commands": ("Các Lệnh Chiến Đấu", "⚔️", commands_text),
        "slots": ("Ô Hành Động & Lượt", "🎰", slots_text),
        "clash": ("Block / Evade / Clash", "🛡️", clash_text),
        "scout": ("Trinh Sát & Xem Trước", "🔎", scout_text),
        "rodion": ("Rodion — Fuck Off! & Precognition", "🕷️", rodion_text),
    }


def _build_embed(sections: dict, key: str) -> discord.Embed:
    label, emoji, text = sections[key]
    embed = discord.Embed(title=f"{emoji} Cẩm Nang Hầm Ngục — {label}", description=text, color=GUIDE_COLOR)
    embed.set_footer(text="LIMBUS SYSTEM · !guide_dungeon · Dùng menu bên dưới để xem mục khác")
    return embed


class GuideDungeonView(discord.ui.View):
    def __init__(self, author_id: int, sections: dict):
        super().__init__(timeout=300)
        self.author_id = author_id
        self.sections = sections
        self.message: discord.Message | None = None
        self.select = discord.ui.Select(
            placeholder="📖 Chọn 1 mục để xem chi tiết...",
            options=[
                discord.SelectOption(label=label, value=key, emoji=emoji)
                for key, (label, emoji, _) in sections.items()
            ],
        )
        self.select.callback = self.on_select
        self.add_item(self.select)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Đây là cẩm nang của người gõ lệnh — hãy tự gõ `!guide_dungeon`.", ephemeral=True)
            return False
        return True

    async def on_select(self, interaction: discord.Interaction):
        await interaction.response.edit_message(embed=_build_embed(self.sections, self.select.values[0]), view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class GuideDungeonCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(
        name="guide_dungeon",
        aliases=["guidedungeon", "huongdan_dungeon"],
        description="Cẩm nang Hầm Ngục: mô tả các lệnh chiến đấu, Ô Hành Động, Clash/Stagger, Rodion...",
    )
    async def guide_dungeon(self, ctx: commands.Context):
        sections = _build_sections()
        view = GuideDungeonView(ctx.author.id, sections)
        view.message = await ctx.send(embed=_build_embed(sections, "overview"), view=view)


async def setup(bot):
    await bot.add_cog(GuideDungeonCog(bot))