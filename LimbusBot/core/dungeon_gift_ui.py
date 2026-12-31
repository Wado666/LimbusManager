"""core/dungeon_gift_ui.py — giữa 2 Tầng: chọn 1 trong 3 E.G.O Gift, rồi chọn Pack (hệ Gift) cho Tầng sắp vào."""
import logging

import discord

from core import dungeon_gift_engine as engine
from core import multi_id
from data.dungeon_gifts_db import DUNGEON_GIFTS, KEYWORDS, RARITY_DISPLAY

TIMEOUT = 120


class _ChoiceView(discord.ui.View):
    def __init__(self, run, on_pick):
        super().__init__(timeout=TIMEOUT)
        self.run, self.on_pick = run, on_pick
        self.done, self.message = False, None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not multi_id.has_living(self.run, interaction.user.id):
            await interaction.response.send_message("❌ Chỉ người còn sống trong tổ đội được chọn.", ephemeral=True)
            return False
        return True

    async def finish(self, value, who: str):
        if self.done:
            return
        self.done = True
        self.stop()
        try:
            await self.on_pick(value, who)
        except Exception:
            logging.exception("Chọn E.G.O Gift/Pack lỗi")

    def add_choice(self, label: str, value):
        button = discord.ui.Button(label=label[:80], style=discord.ButtonStyle.primary)

        async def callback(interaction: discord.Interaction):
            await interaction.response.defer()
            if self.message:
                try:
                    await self.message.edit(view=None)
                except discord.HTTPException:
                    pass
            await self.finish(value, interaction.user.display_name)

        button.callback = callback
        self.add_item(button)

    async def on_timeout(self):
        if self.children and not self.done:
            await self.finish(self.default, "Hết giờ, tự chọn")


async def send_pack_choice(destination, run, then):
    """Chọn Pack rồi mới gọi `then()` (mở sảnh Room của Tầng)."""
    if getattr(run, "is_event_encounter", False) or getattr(run, "event_tag", None) == "day_gieng":
        return await then()
    async def picked(keyword, who):
        run.gift_pack = keyword
        await destination.send(f"📦 **{who}**: Pack **{KEYWORDS[keyword]}** cho Tầng {run.floor}. Gift nhận được sẽ thuộc hệ này.")
        await then()

    view = _ChoiceView(run, picked)
    keys = list(KEYWORDS)
    for k in keys:
        view.add_choice(KEYWORDS[k], k)
    view.default = getattr(run, "gift_pack", None) or keys[0]
    view.message = await destination.send(f"📦 **Chọn Pack cho Tầng {run.floor}** (cả đội chung 1 lựa chọn):", view=view)


async def send_gift_reward(destination, run, then):
    """Thưởng qua Tầng: 3 Gift theo Pack của Tầng vừa xong, chọn 1."""
    if getattr(run, "is_event_encounter", False) or getattr(run, "event_tag", None) == "day_gieng":
        return await then()
    choices = engine.roll_choices(run)
    if not choices:
        return await then()

    async def picked(key, who):
        result = engine.obtain_gift(run, key)
        if result:
            await destination.send(f"🎁 **{who}** chọn **{engine.received_text(key, result)}** cho cả đội.")
        await then()

    view = _ChoiceView(run, picked)
    embed = discord.Embed(title="🎁 Qua Tầng! Chọn 1 E.G.O Gift", color=0xF1C40F)
    for i, key in enumerate(choices, 1):
        d = DUNGEON_GIFTS[key]
        dup = " · ♻️ đã có, nhận sẽ thành Chai" if engine.has_gift(run, key) else ""
        embed.add_field(name=f"{i}. {d['emoji']} {d['name']} · {RARITY_DISPLAY[d['rarity']]}{dup}", value=d["desc"][:1024], inline=False)
        view.add_choice(f"{i}. {d['name']}", key)
    view.default = choices[0]
    view.message = await destination.send(embed=embed, view=view)
