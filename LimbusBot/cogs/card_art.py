"""cogs/card_art.py — !anhthe: [Owner] thêm/xoá ảnh thẻ Uptie III / IV cho từng ID bằng giao diện."""
import asyncio
import io
import logging
import re

import discord
from discord.ext import commands
from PIL import Image

from config import CREATOR_ID
from core import card_art, team_image
from data.identities import IDENTITY_DB

LOG = logging.getLogger("limbus.anhthe")
PAGE = 25


def preview(key: str) -> tuple[discord.File, str]:
    """2 thẻ cạnh nhau: Uptie III | Uptie IV, vẽ đúng như ở màn chọn đội.
    Nếu 1 trong 2 thẻ là GIF động thì xuất preview GIF động, ngược lại xuất PNG."""
    w, h, gap = team_image.CARD_W, team_image.CARD_H, team_image.GAP
    loaded = {}
    max_len = 1
    durations: list[int] = [100]
    for stage in card_art.STAGES:
        data = card_art.load_frames(key, stage, max_frames=36)
        loaded[stage] = data
        if data:
            frames, durs = data
            if len(frames) > max_len:
                max_len = len(frames)
                durations = durs

    out = io.BytesIO()
    if max_len > 1:
        canvases: list[Image.Image] = []
        for fi in range(max_len):
            canvas = Image.new("RGB", (2 * w + 3 * gap, h + 2 * gap), (20, 14, 12))
            for i, (stage, label) in enumerate(card_art.STAGES.items()):
                x = gap + i * (w + gap)
                data = loaded[stage]
                if data is None:
                    team_image._card(canvas, x, gap, title=label, note="Chưa có ảnh")
                else:
                    frames, _ = data
                    team_image._card(canvas, x, gap, title=label, key=key, order=1, portrait=frames[fi % len(frames)])
            canvases.append(canvas)
        canvases[0].save(
            out,
            format="GIF",
            save_all=True,
            append_images=canvases[1:],
            duration=durations,
            loop=0,
            disposal=2,
            optimize=False,
        )
        out.seek(0)
        return discord.File(out, filename="card.gif"), "card.gif"

    canvas = Image.new("RGB", (2 * w + 3 * gap, h + 2 * gap), (20, 14, 12))
    for i, (stage, label) in enumerate(card_art.STAGES.items()):
        x = gap + i * (w + gap)
        data = loaded[stage]
        if data is None:
            team_image._card(canvas, x, gap, title=label, note="Chưa có ảnh")
        else:
            team_image._card(canvas, x, gap, title=label, key=key, order=1, portrait=data[0][0])
    canvas.save(out, "PNG")
    out.seek(0)
    return discord.File(out, filename="card.png"), "card.png"


async def _dm(bot):
    owner = bot.get_user(CREATOR_ID) or await bot.fetch_user(CREATOR_ID)
    return owner.dm_channel or await owner.create_dm()


async def remember(bot, key: str, stage: str, deleted: bool = False) -> None:
    """Gửi ảnh (hoặc dấu đã xoá) vào DM của Owner: file trên máy có thể mất khi restart."""
    try:
        channel = await _dm(bot)
        if deleted:
            await channel.send(f"CARDDEL|{key}|{stage}")
        else:
            p = card_art.path(key, stage)
            fname = "card.gif" if p.lower().endswith(".gif") else "card.png"
            await channel.send(f"CARD|{key}|{stage}", file=discord.File(p, filename=fname))
    except (OSError, discord.HTTPException):
        LOG.warning("Không sao lưu được ảnh thẻ %s vào DM", key, exc_info=True)


async def sync_cards(bot) -> None:
    """Lúc khởi động: tải về ảnh bị mất, gửi lên ảnh chưa có bản sao. Tin mới nhất của mỗi ảnh quyết định."""
    seen = set()
    async for message in (await _dm(bot)).history(limit=None):
        parts = message.content.split("|")
        if message.author.id != bot.user.id or len(parts) != 3 or parts[0] not in ("CARD", "CARDDEL"):
            continue
        kind, key, stage = parts
        if (key, stage) in seen or key not in IDENTITY_DB or stage not in card_art.STAGES:
            continue
        seen.add((key, stage))
        if kind == "CARD" and message.attachments and stage not in card_art.stages(key):
            card_art.save(key, stage, await message.attachments[0].read())
    for key in IDENTITY_DB:
        for stage in card_art.stages(key):
            if (key, stage) not in seen:
                await remember(bot, key, stage)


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

    def embed(self, filename: str = "card.png") -> discord.Embed:
        done = sum(1 for k in self.keys if card_art.stages(k))
        e = discord.Embed(title=f"🖼️ Ảnh thẻ — {IDENTITY_DB[self.key].name}",
                          description=f"Bấm 📤 rồi gửi ảnh/GIF động (tối đa **{card_art.MAX_UPLOAD // (1024 * 1024)} MB**). Tỉ lệ dọc ~2:3 là đẹp nhất.\n"
                                      f"Đã có ảnh: **{done}/{len(self.keys)}** ID.", color=0x8E44AD)
        e.set_image(url=f"attachment://{filename}")
        return e

    async def _redraw(self, interaction: discord.Interaction):
        await interaction.response.defer()
        self._build()
        pf, fname = await asyncio.to_thread(preview, self.key)
        await interaction.edit_original_response(embed=self.embed(fname), view=self, attachments=[pf])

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
            await remember(self.bot, self.key, stage, deleted=True)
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
                    raise ValueError(f"ảnh lớn hơn {card_art.MAX_UPLOAD // (1024 * 1024)} MB")
                raw = await attachment.read()
                await asyncio.to_thread(card_art.save, key, stage, raw)
                await remember(self.bot, key, stage)
            except asyncio.TimeoutError:
                return await interaction.followup.send("⌛ Hết giờ, bấm 📤 lại nhé.")
            except (ValueError, OSError, discord.HTTPException) as exc:
                LOG.warning("Lưu ảnh thẻ %s lỗi", key, exc_info=True)
                return await interaction.followup.send(f"❌ Không lưu được ảnh: {exc}")
            finally:
                self.waiting = False
            self._build()
            pf, fname = await asyncio.to_thread(preview, self.key)
            await panel.edit(embed=self.embed(fname), view=self, attachments=[pf])
            await interaction.followup.send(f"✅ Đã lưu ảnh {card_art.STAGES[stage]} cho **{IDENTITY_DB[key].name}**.")
        return callback


class CardArtCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self._sync = asyncio.create_task(self._startup())

    async def _startup(self):
        await self.bot.wait_until_ready()
        try:
            await sync_cards(self.bot)
        except Exception:
            LOG.warning("Không đồng bộ được ảnh thẻ với DM", exc_info=True)

    @commands.command(name="khoiphucanh", help="[OWNER] Lấy lại ảnh thẻ từ lịch sử kênh đã dùng !anhthe")
    async def khoiphucanh(self, ctx: commands.Context):
        if ctx.author.id != CREATOR_ID and not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Chỉ Owner của bot dùng được lệnh này.")
        await ctx.send("⏳ Đang đọc lại tin nhắn trong kênh này…")
        names = {d.name: k for k, d in IDENTITY_DB.items()}
        labels = {v: k for k, v in card_art.STAGES.items()}
        messages = [m async for m in ctx.channel.history(limit=3000)]
        pending, found = None, {}
        for message in reversed(messages):   # cũ -> mới, ảnh gửi sau đè ảnh trước
            if message.author.id == self.bot.user.id:
                match = re.search(r"Gửi ảnh \*\*(Uptie III|Uptie IV)\*\* của \*\*(.+?)\*\*", message.content)
                if match and match[2] in names:
                    pending = (names[match[2]], labels[match[1]])
            elif pending and message.author.id == ctx.author.id and message.attachments:
                found[pending] = message.attachments[0]
                pending = None
        done = 0
        for (key, stage), attachment in found.items():
            try:
                card_art.save(key, stage, await attachment.read())
            except (ValueError, OSError, discord.HTTPException):
                LOG.warning("Không lấy lại được ảnh %s %s", key, stage, exc_info=True)
                continue
            await remember(self.bot, key, stage)
            done += 1
        await ctx.send(f"✅ Lấy lại được **{done}** ảnh (tìm thấy {len(found)}).")

    @commands.command(name="anhthe", help="[OWNER] Thêm ảnh thẻ Uptie III / IV cho từng ID")
    async def anhthe(self, ctx: commands.Context, *, name: str = ""):
        if ctx.author.id != CREATOR_ID and not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Chỉ Owner của bot dùng được lệnh này.")
        key = name.strip().lower()
        if key and key not in IDENTITY_DB:
            return await ctx.send("❌ Không có ID này. Gõ `!anhthe` rồi chọn trong menu.")
        view = CardArtView(self.bot, ctx.author.id, key or min(IDENTITY_DB, key=lambda k: IDENTITY_DB[k].name.lower()))
        pf, fname = await asyncio.to_thread(preview, view.key)
        await ctx.send(embed=view.embed(fname), view=view, file=pf)


async def setup(bot):
    await bot.add_cog(CardArtCog(bot))
