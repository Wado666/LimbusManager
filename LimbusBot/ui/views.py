"""Các View / UI component của Discord (button, select...)."""
import discord

from core.battle import Battle


class ChallengeView(discord.ui.View):
    """Nút Chấp Nhận / Từ Chối cho lệnh fight."""

    def __init__(self, cog, challenger: discord.abc.User, opponent: discord.abc.User, channel_id: int):
        super().__init__(timeout=60)
        self.cog = cog  # CombatCog — cần player_equips / active_battles / find_battle
        self.challenger = challenger
        self.opponent = opponent
        self.channel_id = channel_id
        self.message: discord.Message | None = None

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(content="⌛ Lời thách đấu đã hết hạn.", embed=None, view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="Chấp Nhận Kèo", style=discord.ButtonStyle.success, emoji="⚔️")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            await interaction.response.send_message("❌ Chỉ người được thách đấu mới có thể chấp nhận!", ephemeral=True)
            return

        author_key = self.cog.player_equips.get(self.challenger.id)
        opp_key = self.cog.player_equips.get(self.opponent.id)

        if author_key is None or opp_key is None:
            await interaction.response.send_message("❌ Một trong hai người chưa trang bị id! Dùng `equip` trước.", ephemeral=True)
            return

        mode, key, existing = self.cog.find_battle(self.channel_id, self.challenger.id)
        
        if existing is not None:
            await interaction.response.send_message("❌ Người thách đấu đang trong một trận khác rồi!", ephemeral=True)
            return

        battle = Battle(self.challenger.id, self.challenger.display_name, author_key,
                         self.opponent.id, self.opponent.display_name, opp_key)
        
        # ĐÃ SỬA LỖI Ở ĐÂY: Thêm .bot vào giữa self.cog và active_battles
        self.cog.bot.active_battles[(self.channel_id, frozenset({self.challenger.id, self.opponent.id}))] = battle

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(
            content=(
                f"**{self.opponent.display_name}** Đã Chấp Nhận Kèo, Trận Đấu BẮT ĐẦU!\n"
                f"**Turn 1**\n"
                f"Cả hai dùng `attack`, `block` hoặc `evade` rồi dùng `result` để xem kết quả."
            ),
            embed=None,
            view=self
        )
        self.stop()

    @discord.ui.button(label="Từ Chối", style=discord.ButtonStyle.danger, emoji="🚫")
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            await interaction.response.send_message("❌ Chỉ người được thách đấu mới có thể từ chối!", ephemeral=True)
            return

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(
            content=f"❌ **{self.opponent.display_name}** đã từ chối lời thách đấu.",
            embed=None,
            view=self
        )
        self.stop()