"""Cog chứa lệnh /start — hồ sơ nhập môn tương tác cho người chơi mới, dùng buttons
để đi qua từng bước hướng dẫn + khoe điểm mạnh của bot, thay vì dồn hết vào 1 embed dài."""
import discord
from discord.ext import commands

from config import COLOR_RESULT, COLOR_CHALLENGE, COLOR_EQUIP

# ---------------------------------------------------------------
# Nội dung 5 bước hướng dẫn — sửa/thêm ở đây khi cần cập nhật nội dung,
# không cần đụng vào phần logic View bên dưới.
# ---------------------------------------------------------------
STEPS = [
    {
        "roman": "I",
        "title": "Trang Bị Danh Tính",
        "cmd": "/equip <tên id>",
        "desc": (
            "Mỗi Id là một nhân cách khác nhau — chỉ số, Skill và cả một \"bản năng\" tiềm ẩn "
            "(Hardblood, Bloodied Hand, Ăn Mòn hay Manifest) sẽ trồi lên tuỳ hoàn cảnh trận đấu. "
            "Một số Id (VD Ryōshū) còn có hẳn 1 bộ nội tại riêng biệt — gõ `/id` hoặc `/help` "
            "sau khi equip để xem đầy đủ.\n"
            "Chưa equip thì chưa được vào bất kỳ trận nào, kể cả Dungeon."
        ),
        "tip": "💡 Gõ `/help` để xem toàn bộ Id và Skill hiện có.",
    },
    {
        "roman": "II",
        "title": "Khai Chiến",
        "cmd": "/fight @đối_thủ  ·  /dungeon teammates:@A @B",
        "desc": (
            "**PvP:** thách đấu bất kỳ ai đang online, họ bấm Chấp Nhận là vào trận ngay — không "
            "cần chờ ghép trận.\n**Dungeon:** tag không giới hạn đồng đội, cả team dồn sát thương "
            "chung vào từng con quái, xuyên tầng vô tận."
        ),
        "tip": "⚠️ Quái trong Dungeon có HP nhân **2.5-3 lần** (Boss **8 lần**) — không hợp để đi một mình.",
    },
    {
        "roman": "III",
        "title": "Tung Xúc Xắc",
        "cmd": "/attack · /block · /evade · /skill",
        "desc": (
            "Xúc xắc hồi 1 viên mỗi lượt và quyết định sát thương thật — không có RNG mù mờ, bạn "
            "thấy rõ mình roll bao nhiêu. Tấn công thường không bị Block chặn; muốn phá thế thủ của "
            "địch phải dùng Skill đủ mạnh để gây **Stagger** (nhân đôi sát thương)."
        ),
        "tip": "💡 Dùng Slash Command thay vì `!` để giấu số liệu roll khỏi đối thủ.",
    },
    {
        "roman": "IV",
        "title": "Bung E.G.O",
        "cmd": "/ego <mục tiêu>  ·  /awaken",
        "desc": (
            "Tuyệt Kỹ gây sát thương gấp 1.5–2 lần Skill mạnh nhất, đổi lại tốn nhiều Tinh Thần và "
            "hồi chiêu 2 lượt. Sanity đang âm lúc bung ra → **Ăn Mòn**: dmg tăng nhưng nhắm ngẫu "
            "nhiên, kể cả đồng đội. Butler/Heishou/Contempt AWE dùng `/awaken` để vào **Manifest** "
            "thay vì `/ego`, đổi 30% Max HP lấy 5 lượt phòng ngự đặc biệt."
        ),
        "tip": "🎲 Đây là lượt bài quyết định cả trận.",
    },
    {
        "roman": "V",
        "title": "Xem Kết Quả",
        "cmd": "/result · /id",
        "desc": (
            "`/result` cho xem diễn biến lượt vừa rồi của cả hai bên. `/id` cho biết ngay lúc này "
            "Danh Tính của bạn đang ở trạng thái nào — bình thường, đang tích Hardblood, đã rơi vào "
            "Bloodied Hand, hay đang Ăn Mòn/Manifest — để tính nước đi kế tiếp."
        ),
        "tip": "📖 Lạc lối giữa chừng? Gõ `/guide_dungeon` bất cứ lúc nào.",
    },
]

FEATURES = [
    ("🩸 Danh Tính không đứng yên",
     "Hardblood tích luỹ theo từng đòn, Bloodied Hand đảo theo % máu, Ăn Mòn bùng khi Tinh Thần "
     "cạn — cùng một Id nhưng đầu trận và cuối trận là hai lối chơi khác nhau."),
    ("🎲 Xúc xắc thấy tận mắt",
     "Không có công thức ẩn quyết định thắng thua. Mọi con số roll, mọi ngưỡng Stagger đều hiện "
     "ra rõ ràng trong embed kết quả."),
    ("🕳️ Hầm ngục không giới hạn người",
     "Tag bao nhiêu bạn bè tuỳ thích, cả team tự động dồn lực vào từng con quái, xuyên tầng đến "
     "khi cả team đồng ý rút lui."),
    ("⚔️ Clash và đọc bài đối thủ",
     "Đoán đúng lúc đối thủ Block để tung Skill phá thế, hoặc rình Clash để ăn trọn sát thương — "
     "thắng thua nằm ở phán đoán, không chỉ ở chỉ số."),
    ("🎭 Giấu bài bằng Slash Command",
     "Dùng `/` thay vì `!` để chỉ mình bạn thấy số liệu — đối thủ phải đoán mù thay vì đọc được "
     "nước đi tiếp theo."),
    ("⚡ Vào trận trong một câu lệnh",
     "Không ghép trận, không chờ đợi. Tag một người là thách đấu, tag cả nhóm là vào hầm ngục — "
     "sẵn sàng chỉ sau `/equip`."),
]

CTA_COMMANDS = (
    "```\n"
    "/equip <tên id>\n"
    "/fight @đối thủ\n"
    "/dungeon teammates:@A @B\n"
    "/help — xem toàn bộ lệnh & Id\n"
    "```"
)


class GuideView(discord.ui.View):
    """View chính sau khi bấm Bắt Đầu — điều hướng 5 bước + toggle Điểm Mạnh / Lệnh Nhanh."""

    def __init__(self, author: discord.abc.User):
        super().__init__(timeout=300)
        self.author = author
        self.step = 0
        self.showing = "steps"  # "steps" | "features" | "cta"
        self.message: discord.Message | None = None

        self.prev_button = discord.ui.Button(label="← Trước", style=discord.ButtonStyle.secondary, row=0)
        self.prev_button.callback = self.on_prev
        self.next_button = discord.ui.Button(label="Tiếp →", style=discord.ButtonStyle.secondary, row=0)
        self.next_button.callback = self.on_next
        self.feat_button = discord.ui.Button(style=discord.ButtonStyle.primary, row=1)
        self.feat_button.callback = self.on_feat
        self.cta_button = discord.ui.Button(style=discord.ButtonStyle.success, row=1)
        self.cta_button.callback = self.on_cta

        for item in (self.prev_button, self.next_button, self.feat_button, self.cta_button):
            self.add_item(item)

        self._refresh_buttons()

    # ---------------------------------------------------------------
    def _refresh_buttons(self):
        on_steps = self.showing == "steps"
        self.prev_button.disabled = (not on_steps) or self.step == 0
        self.next_button.disabled = (not on_steps) or self.step == len(STEPS) - 1
        self.feat_button.label = "↩ Về Hướng Dẫn" if self.showing == "features" else "✨ Điểm Mạnh"
        self.cta_button.label = "↩ Về Hướng Dẫn" if self.showing == "cta" else "🚀 Bắt Đầu Chơi"

    def build_embed(self) -> discord.Embed:
        if self.showing == "features":
            embed = discord.Embed(
                title="✨ Vì Sao Đáng Chơi",
                description="Không chỉ là roll xúc xắc — mỗi cơ chế tồn tại để một trận đấu không bao giờ diễn ra giống hệt lần trước.",
                color=COLOR_CHALLENGE,
            )
            for name, desc in FEATURES:
                embed.add_field(name=name, value=desc, inline=False)
            embed.set_footer(text="LIMBUS SYSTEM")
            return embed

        if self.showing == "cta":
            embed = discord.Embed(
                title="📋 Sẵn Sàng Vào Trận",
                description=(
                    "Không cần đọc hết luật trước — cứ trang bị một Id và để trận đấu đầu tiên dạy "
                    f"bạn phần còn lại.\n{CTA_COMMANDS}"
                ),
                color=COLOR_EQUIP,
            )
            embed.set_footer(text="LIMBUS SYSTEM · Chúc may mắn, Sếp.")
            return embed

        s = STEPS[self.step]
        embed = discord.Embed(
            title=f"{s['roman']}. {s['title']}",
            description=f"`{s['cmd']}`\n\n{s['desc']}\n\n{s['tip']}",
            color=COLOR_RESULT,
        )
        embed.set_footer(text=f"Bước {self.step + 1}/{len(STEPS)} · LIMBUS SYSTEM")
        return embed

    # ---------------------------------------------------------------
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message(
                "❌ Đây không phải hồ sơ của bạn! Dùng `/start` để mở hồ sơ riêng.", ephemeral=True
            )
            return False
        return True

    async def on_prev(self, interaction: discord.Interaction):
        self.step = max(0, self.step - 1)
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_next(self, interaction: discord.Interaction):
        self.step = min(len(STEPS) - 1, self.step + 1)
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_feat(self, interaction: discord.Interaction):
        self.showing = "steps" if self.showing == "features" else "features"
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_cta(self, interaction: discord.Interaction):
        self.showing = "steps" if self.showing == "cta" else "cta"
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class StartView(discord.ui.View):
    """View splash ban đầu — chỉ có 1 nút Bắt Đầu, bấm vào sẽ đổi sang GuideView."""

    def __init__(self, author: discord.abc.User):
        super().__init__(timeout=180)
        self.author = author
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message(
                "❌ Đây không phải hồ sơ của bạn! Dùng `/start` để mở hồ sơ riêng.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="◆ Bắt Đầu Hồ Sơ ◆", style=discord.ButtonStyle.danger, emoji="🩸")
    async def start_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = GuideView(self.author)
        await interaction.response.edit_message(embed=view.build_embed(), view=view)
        view.message = interaction.message
        self.stop()

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class StartCog(commands.Cog):
    """Cog chứa lệnh /start — hồ sơ nhập môn tương tác cho người chơi mới."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="start", description="Mở hồ sơ nhập môn Limbus System — hướng dẫn từng bước.")
    async def start(self, ctx: commands.Context):
        embed = discord.Embed(
            title="🩸 LIMBUS SYSTEM",
            description=(
                "*Mỗi lượt xúc xắc là một lời khai. Mỗi Tinh Thần tụt xuống là một bước gần hơn "
                "đến Ăn Mòn.*\n\nTrang bị một Danh Tính, đối mặt kẻ khác — và xem bản chất thật "
                "của bạn hiện ra."
            ),
            color=COLOR_RESULT,
        )
        embed.set_footer(text="Hồ Sơ Tham Chiến · Case No. 000")
        view = StartView(ctx.author)
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(StartCog(bot))