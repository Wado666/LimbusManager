"""cogs/card_art.py — !anhthe: [Owner] thêm/xoá ảnh thẻ Uptie III / IV cho từng ID bằng giao diện."""
import asyncio
import io
import logging

import discord
from discord.ext import commands
from PIL import Image

from config import CREATOR_ID
from core import card_art, team_image
from data.identities import IDENTITY_DB

LOG = logging.getLogger("limbus.anhthe")
PAGE = 25


def preview(key: str) -> discord.File:
    """2 thẻ cạnh nhau: Uptie III | Uptie IV, vẽ đúng như ở màn chọn đội."""
    w, h, gap = team_image.CARD_W, team_image.CARD_H, team_image.GAP
    canvas = Image.new("RGB", (2 * w + 3 * gap, h + 2 * gap), (20, 14, 12))
    for i, (stage, label) in enumerate(card_art.STAGES.items()):
        x = gap + i * (w + gap)
        art = card_art.load(key, {key: stage}) if stage in card_art.stages(key) else None
        if art is None:
            team_image._card(canvas, x, gap, title=label, note="Chưa có ảnh")
        else:
            team_image._card(canvas, x, gap, title=label, key=key, order=1, portrait=art)
    out = io.BytesIO()
    canvas.save(out, "PNG")
    out.seek(0)
    return discord.File(out, filename="card.png")


class CardArtView(discord.ui.View):
    def __init__(self, bot, author_id: int, key: str):
        super().__init__(timeout=900)
        self.bot, self.author_id = bot, author_id
        self.keys = sorted(IDENTITY_DB, key=lambda k: IDENTITY_DB[k].name.lower())
        self.key = key
        self.page = self.keys.index(key) // PAGE
        self.waiting = False
        self._build()

    async def interaction_check(self, interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Chỉ người gõ lệnh mới dùng được.", ephemeral=True)
            return False
        return True

    def _build(self):
        self.clear_items()
        options = [discord.SelectOption(
            label=IDENTITY_DB[k].name[:100], value=k, default=k == self.key,
            description=" + ".join(card_art.STAGES[s] for s in card_art.stages(k)) or "Chưa có ảnh thẻ")
            for k in self.keys[self.page * PAGE:(self.page + 1) * PAGE]]
        select = discord.ui.Select(placeholder="Chọn ID", options=options, row=0)

        async def pick(interaction):
            self.key = select.values[0]
            await self._redraw(interaction)

        select.callback = pick
        self.add_item(select)
        for row, (stage, label) in enumerate(card_art.STAGES.items(), start=1):
            add = discord.ui.Button(label=f"📤 Ảnh {label}", style=discord.ButtonStyle.primary, row=row)
            add.callback = self._upload(stage)
            remove = discord.ui.Button(label=f"🗑 Xoá {label}", style=discord.ButtonStyle.secondary, row=row,
                                       disabled=stage not in card_art.stages(self.key))
            remove.callback = self._remove(stage)
            self.add_item(add)
            self.add_item(remove)
        if len(self.keys) > PAGE:
            for step, label in ((-1, "◀"), (1, "▶")):
                button = discord.ui.Button(label=label, row=3)
                button.callback = self._turn(step)
                self.add_item(button)

    def embed(self) -> discord.Embed:
        done = sum(1 for k in self.keys if card_art.stages(k))
        e = discord.Embed(title=f"🖼️ Ảnh thẻ — {IDENTITY_DB[self.key].name}",
                          description=f"Bấm 📤 rồi gửi ảnh. Ảnh dọc tỉ lệ khoảng 2:3 là đẹp nhất.\n"
                                      f"Đã có ảnh: **{done}/{len(self.keys)}** ID.", color=0x8E44AD)
        e.set_image(url="attachment://card.png")
        return e

    async def _redraw(self, interaction):
        self._build()
        await interaction.response.edit_message(embed=self.embed(), view=self, attachments=[preview(self.key)])

    def _turn(self, step):
        async def callback(interaction):
            pages = (len(self.keys) - 1) // PAGE + 1
            self.page = (self.page + step) % pages
            self.key = self.keys[self.page * PAGE]
            await self._redraw(interaction)
        return callback

    def _remove(self, stage):
        async def callback(interaction):
            card_art.delete(self.key, stage)
            await self._redraw(interaction)
        return callback

    def _upload(self, stage):
        async def callback(interaction: discord.Interaction):
            if self.waiting:
                return await interaction.response.send_message("⏳ Đang chờ ảnh trước đó.", ephemeral=True)
            self.waiting = True
            key, panel = self.key, interaction.message   # giữ đúng ID lúc bấm, dù sau đó đổi menu
            try:
                await interaction.response.send_message(
                    f"📤 Gửi ảnh **{card_art.STAGES[stage]}** của **{IDENTITY_DB[key].name}** vào kênh này (trong 2 phút).")

                def check(m):
                    return m.author.id == self.author_id and m.channel.id == interaction.channel_id and m.attachments

                message = await self.bot.wait_for("message", check=check, timeout=120)
                attachment = message.attachments[0]
                if attachment.size > card_art.MAX_UPLOAD:
                    raise ValueError("ảnh lớn hơn 8 MB")
                card_art.save(key, stage, await attachment.read())
            except asyncio.TimeoutError:
                return await interaction.followup.send("⌛ Hết giờ, bấm 📤 lại nhé.")
            except (ValueError, OSError, discord.HTTPException) as exc:
                LOG.warning("Lưu ảnh thẻ %s lỗi", key, exc_info=True)
                return await interaction.followup.send(f"❌ Không lưu được ảnh: {exc}")
            finally:
                self.waiting = False
            self._build()
            await panel.edit(embed=self.embed(), view=self, attachments=[preview(self.key)])
            await interaction.followup.send(f"✅ Đã lưu ảnh {card_art.STAGES[stage]} cho **{IDENTITY_DB[key].name}**.")
        return callback


class CardArtCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="anhthe", help="[OWNER] Thêm ảnh thẻ Uptie III / IV cho từng ID")
    async def anhthe(self, ctx: commands.Context, *, name: str = ""):
        if ctx.author.id != CREATOR_ID and not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Chỉ Owner của bot dùng được lệnh này.")
        key = name.strip().lower()
        if key and key not in IDENTITY_DB:
            return await ctx.send("❌ Không có ID này. Gõ `!anhthe` rồi chọn trong menu.")
        view = CardArtView(self.bot, ctx.author.id, key or min(IDENTITY_DB, key=lambda k: IDENTITY_DB[k].name.lower()))
        await ctx.send(embed=view.embed(), view=view, file=preview(view.key))


async def setup(bot):
    await bot.add_cog(CardArtCog(bot))
