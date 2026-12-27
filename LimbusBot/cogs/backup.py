"""cogs/backup.py — lưu dữ liệu RA NGOÀI máy chạy bot (DM của Owner) và tự lấy lại khi khởi động.

Vì sao: host dựng lại ổ đĩa mỗi lần restart thì mọi file trên máy quay về bản trong git.
Mỗi ngày 1 tin nhắn, 3 phút cập nhật 1 lần. Muốn CỐ Ý dùng file trên máy: tạo file trống data/KHOIPHUC_TAY rồi restart.
"""
import asyncio
import gzip
import io
import json
import logging
import os
import time

import discord
from discord.ext import commands, tasks

from config import CREATOR_ID
from core.storage import SAVE_PATH, flush_state

LOG = logging.getLogger("limbus.backup")
PREFIX = "save_state_"


async def _dm(bot):
    owner = bot.get_user(CREATOR_ID) or await bot.fetch_user(CREATOR_ID)
    return owner.dm_channel or await owner.create_dm()


async def _copies(bot, channel):
    """Các tin sao lưu của bot, mới nhất trước."""
    async for message in channel.history(limit=500):
        if message.author.id == bot.user.id and message.attachments \
                and message.attachments[0].filename.startswith(PREFIX):
            yield message


def _stamp(raw: bytes) -> float:
    return float(json.loads(raw).get("saved_at", 0))


async def restore_from_discord(bot) -> None:
    """Gọi trong setup_hook TRƯỚC load_state. Không đọc được DM -> khoá việc gửi lên để khỏi đè bản tốt bằng bản cũ."""
    bot.backup_upload_ok = False
    marker = os.path.join(os.path.dirname(SAVE_PATH), "KHOIPHUC_TAY")
    if os.path.isfile(marker):
        os.remove(marker)
        bot.backup_upload_ok = True
        return
    try:
        best, best_stamp = None, -1.0
        async for message in _copies(bot, await _dm(bot)):
            try:
                raw = gzip.decompress(await message.attachments[0].read())
                stamp = _stamp(raw)
            except (OSError, ValueError, EOFError):
                continue   # tin hỏng -> thử tin cũ hơn
            if stamp > best_stamp:
                best, best_stamp = raw, stamp
            break
        try:
            with open(SAVE_PATH, "rb") as f:
                current = _stamp(f.read())
        except (OSError, ValueError):
            current = -1.0
        if best is not None and best_stamp > current:
            os.makedirs(os.path.dirname(SAVE_PATH), exist_ok=True)
            with open(SAVE_PATH + ".tmp", "wb") as f:
                f.write(best)
            os.replace(SAVE_PATH + ".tmp", SAVE_PATH)
            print(f"☁️ Đã lấy lại dữ liệu từ DM (lưu lúc {time.ctime(best_stamp)}).")
        bot.backup_upload_ok = True
    except Exception:
        LOG.error("KHÔNG đọc được bản sao lưu trong DM -> phiên này không gửi lên, hãy kiểm tra DM rồi restart", exc_info=True)


def restore_before_load(bot, token) -> None:
    """Gọi trong LimbusBot.__init__ (chưa có event loop): đăng nhập tạm chỉ để đọc DM, rồi mới load_state."""
    async def run():
        async with discord.Client(intents=discord.Intents.none()) as client:
            await client.login(token)
            await restore_from_discord(client)
            bot.backup_upload_ok = client.backup_upload_ok

    bot.backup_upload_ok = False
    try:
        asyncio.run(run())
    except Exception:
        LOG.error("Không đăng nhập được để lấy bản sao lưu -> phiên này không gửi lên", exc_info=True)


class BackupCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.send_loop.start()

    def cog_unload(self):
        self.send_loop.cancel()

    async def send_copy(self) -> bool:
        if not getattr(self.bot, "backup_upload_ok", False):
            return False
        try:
            with open(SAVE_PATH, "rb") as f:
                raw = f.read()
            if not json.loads(raw).get("player_currency"):
                return False   # dữ liệu rỗng -> không bao giờ đè lên bản sao lưu
            name = PREFIX + time.strftime("%Y%m%d") + ".json.gz"
            file = discord.File(io.BytesIO(gzip.compress(raw)), filename=name)
            channel = await _dm(self.bot)
            async for message in _copies(self.bot, channel):
                if message.attachments[0].filename == name:
                    await message.edit(attachments=[file])
                    return True
                break
            await channel.send("💾 Bản sao lưu dữ liệu bot (đừng xoá)", file=file)
            return True
        except (OSError, ValueError, discord.HTTPException):
            LOG.warning("Không gửi được bản sao lưu cho Owner (đóng DM?)", exc_info=True)
            return False

    @tasks.loop(minutes=3)
    async def send_loop(self):
        await self.send_copy()

    @send_loop.before_loop
    async def _ready(self):
        await self.bot.wait_until_ready()

    async def final_copy(self):
        flush_state(self.bot)
        await self.send_copy()

    @commands.command(name="saoluu", help="[OWNER] Lưu dữ liệu vào DM ngay")
    async def saoluu(self, ctx: commands.Context):
        if ctx.author.id != CREATOR_ID and not await self.bot.is_owner(ctx.author):
            return await ctx.send("❌ Chỉ Owner của bot dùng được lệnh này.")
        ok = await self.send_copy()
        await ctx.send("✅ Đã lưu vào DM." if ok else "❌ Chưa lưu được, kiểm tra DM của bạn và log của bot.")


async def setup(bot):
    await bot.add_cog(BackupCog(bot))
