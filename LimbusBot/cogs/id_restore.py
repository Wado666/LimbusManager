"""cogs/id_restore.py — !capid: cấp lại ID banner sau đợt mất dữ liệu (chỉ Owner, chỉ thành viên server đang gõ).

!capid   xem trước danh sách rồi bấm nút xác nhận.
Ai đủ điều kiện: thành viên server này TỪNG có Angelica hoặc The Black Silence (đang sở hữu / đang equip),
xét cả dữ liệu đang chạy lẫn các file sao lưu trong data/.
"""
import json
import logging
import os
import time

import discord
from discord.ext import commands

from config import CREATOR_ID
from core.storage import SAVE_PATH, save_state
from data.gacha_banners import BANNERS
from data.identities import IDENTITY_DB

LOG = logging.getLogger("limbus.capid")
BACKUPS = (SAVE_PATH + ".truoc_reset", SAVE_PATH + ".cu")   # .cu: bạn tự chép bản sao lưu cũ vào tên này
OLD_BANNER_IDS = ("angelica", "the black silence")           # banner Rate-Up đợt trước, nay không còn trong BANNERS


def banner_ids() -> list:
    ids = [k for b in BANNERS.values() for k in b.get("rate_up", [])]
    return [k for k in dict.fromkeys([*OLD_BANNER_IDS, *ids]) if k in IDENTITY_DB]


def load_backups() -> list:
    out = []
    for path in BACKUPS:
        try:
            with open(path, encoding="utf-8") as f:
                out.append(json.load(f))
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            LOG.exception("Không đọc được %s", path)
    return out


def survey(bot, member_ids, backups) -> dict:
    """{uid: {"old": mọi ID từng có (kể cả đang equip), "eligible": từng có ID banner cũ}}."""
    out = {}
    for uid in member_ids:
        old = set(getattr(bot, "player_collection", {}).get(uid, set()))
        used = {getattr(bot, "player_equips", {}).get(uid)}
        for b in backups:
            old |= set((b.get("player_collection") or {}).get(str(uid), []))
            used.add((b.get("player_equips") or {}).get(str(uid)))
        proof = old | used
        out[uid] = {"old": {k for k in old if k in IDENTITY_DB}, "eligible": bool(proof & set(OLD_BANNER_IDS))}
    return out


def grant(bot, plan: dict) -> int:
    """plan = {uid: set(id)} -> cộng thêm vào Bộ Sưu Tập (không bao giờ xoá), sao lưu trước khi ghi."""
    collection = bot.player_collection
    path = os.path.join(os.path.dirname(SAVE_PATH), f"collection_truoc_capid_{int(time.time())}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({str(u): sorted(v) for u, v in collection.items()}, f)
    added = 0
    for uid, ids in plan.items():
        owned = collection.setdefault(uid, set())
        added += len(ids - owned)
        owned |= ids
    save_state(bot)
    return added


class ConfirmView(discord.ui.View):
    def __init__(self, bot, author_id: int, banner_plan: dict, old_plan: dict):
        super().__init__(timeout=300)
        self.bot, self.author_id = bot, author_id
        for label, style, plan in (("Cấp ID banner", discord.ButtonStyle.success, banner_plan),
                                   ("Khôi phục ID cũ (sao lưu)", discord.ButtonStyle.primary, old_plan)):
            button = discord.ui.Button(label=label, style=style, disabled=not plan)
            button.callback = self._apply(button, plan)
            self.add_item(button)

    async def interaction_check(self, interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Chỉ người gõ lệnh mới bấm được.", ephemeral=True)
            return False
        return True

    def _apply(self, button, plan):
        async def callback(interaction: discord.Interaction):
            if button.disabled:
                return
            button.disabled = True
            added = grant(self.bot, plan)
            await interaction.response.edit_message(view=self)
            await interaction.followup.send(f"✅ {button.label}: thêm **{added}** ID cho **{len(plan)}** người.")
        return callback


class IdRestoreCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="capid", help="[OWNER] Cấp ID banner cho người từng có Angelica / The Black Silence")
    @commands.guild_only()
    async def capid(self, ctx: commands.Context):
        if ctx.author.id != CREATOR_ID and not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Chỉ Owner của bot dùng được lệnh này.")
        members = {m.id: m for m in ctx.guild.members if not m.bot}
        info = survey(self.bot, members, load_backups())
        ids = banner_ids()
        owned = self.bot.player_collection
        chosen = sorted((u for u, i in info.items() if i["eligible"]), key=lambda u: members[u].display_name.lower())
        banner_plan = {u: set(ids) for u in chosen if set(ids) - owned.get(u, set())}
        old_plan = {u: i["old"] for u, i in info.items() if i["old"] - owned.get(u, set())}
        lines = [f"**{members[u].display_name}**" for u in chosen]
        text = "\n".join(lines) or "Không thành viên nào từng có Angelica / The Black Silence."
        if len(text) > 3500:
            text = text[:3500].rsplit("\n", 1)[0] + "\n…"
        embed = discord.Embed(title=f"Xem trước: {len(chosen)} người từng roll banner cũ",
                              description=text, color=0xF1C40F)
        embed.add_field(name="ID banner sẽ cấp", value=", ".join(IDENTITY_DB[k].name for k in ids)[:1024], inline=False)
        embed.add_field(name="Khôi phục theo sao lưu", value=f"{len(old_plan)} người đang thiếu ID từng có.", inline=False)
        await ctx.send(embed=embed, view=ConfirmView(self.bot, ctx.author.id, banner_plan, old_plan))


async def setup(bot):
    await bot.add_cog(IdRestoreCog(bot))
