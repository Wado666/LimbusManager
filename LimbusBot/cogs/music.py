"""cogs/music.py

Lệnh `/music` — lấy random 1 bài nhạc chờ từ kho nhạc chung Dungeon
(data/assets.py -> DUNGEON_MUSIC_FOLDER) ra NGOÀI dungeon để nghe thư giãn,
không cần vào trận/voice. Dùng chung đúng 1 nguồn nhạc với Dungeon, không có
kho nhạc riêng -> thêm/bớt file .mp3 trong assets/music là tự động có tác dụng
ở cả 2 nơi, không cần sửa gì thêm.

⚠️ GIỚI HẠN NỀN TẢNG (không có cách nào né được từ phía bot):
Khi bot gửi 1 file mp3 đính kèm, chính Discord (web/app/mobile) tự vẽ ra thanh
phát nhạc RIÊNG của client — bot KHÔNG có API nào để pause/tua thanh đó hộ
người dùng, và KHÔNG có sự kiện nào báo cho bot biết "người này đã nghe hết
file". Vì vậy nút bấm ở đây CHỈ làm được:
    🔁 Phát Lại   -> xoá file cũ, đính lại ĐÚNG file đó (restart từ đầu)
    🔀 Bài Khác   -> random 1 file mp3 mới, đính thay vào
    🔄 Tự Động    -> (MỚI) bật/tắt đếm ngược ĐÚNG BẰNG độ dài file hiện tại,
                     hết giờ tự động đổi sang bài random kế tiếp — LẶP LẠI liên
                     tục cho tới khi tắt hoặc View timeout (10 phút không ai bấm gì).
                     Đây là cơ chế ĐOÁN GẦN ĐÚNG dựa theo thời lượng file (đọc qua
                     mutagen), KHÔNG PHẢI bot "nghe" được lúc bạn nghe xong — nếu
                     bạn pause/tua bài thật trên thanh Discord, bộ đếm của bot vẫn
                     chạy theo giờ thật nên có thể đổi bài sớm/muộn hơn thực tế bạn
                     nghe. Không có cách nào né được nếu không cho bot vào voice
                     channel để tự stream nhạc.
Pause và tua (thậm chí tua tới BẤT KỲ giây nào, không giới hạn 10s) đã có sẵn
MIỄN PHÍ ngay trên thanh phát nhạc gốc của Discord — không cần nút riêng.
"""
import asyncio

import discord
from discord.ext import commands

from config import COLOR_GACHA
from cogs.dungeon import pick_random_music

# Khoảng đệm nhỏ (giây) cộng thêm sau khi đếm hết độ dài thật của file, tránh
# trường hợp đổi bài đúng lúc file vừa dứt tiếng (cảm giác bị cắt ngang quá gấp).
AUTOPLAY_BUFFER_SECONDS = 2


def _build_embed(
    music_path: str | None,
    duration: int,
    requested_by: discord.abc.User,
    autoplay: bool = False,
) -> discord.Embed:
    if music_path is None:
        return discord.Embed(
            title="🎵 Nhạc Thư Giãn",
            description=(
                "❌ Kho nhạc hiện đang **trống** (chưa có file `.mp3` nào trong "
                "`assets/music`) — nhờ Admin bỏ thêm nhạc vào thư mục đó."
            ),
            color=COLOR_GACHA,
        )

    minutes, seconds = divmod(duration, 60)
    autoplay_line = (
        "🔄 **Tự Động: BẬT** — hết bài sẽ tự random bài kế tiếp (đếm gần đúng theo "
        "thời lượng file, có thể lệch nếu bạn pause/tua)."
        if autoplay else
        "🔄 Tự Động: TẮT — bấm nút bên dưới để bot tự chuyển bài random khi hết giờ."
    )
    embed = discord.Embed(
        title="🎵 Nhạc Thư Giãn — Kho Nhạc Dungeon",
        description=(
            f"Đang phát ngẫu nhiên 1 bài từ kho nhạc chờ Hầm Ngục "
            f"(~{minutes}:{seconds:02d}).\n\n"
            "⏯️ Pause/tua: dùng thẳng thanh phát nhạc **của Discord** bên dưới file "
            "đính kèm (kéo tới đâu cũng được, không giới hạn 10s).\n"
            "🔁 / 🔀 : dùng 2 nút bên dưới để phát lại hoặc đổi bài khác.\n"
            f"{autoplay_line}"
        ),
        color=COLOR_GACHA,
    )
    embed.set_footer(text=f"Yêu cầu bởi {requested_by.display_name}")
    return embed


class MusicControlView(discord.ui.View):
    """View 3 nút: Phát Lại (loop thủ công), Bài Khác, và Tự Động (đếm ngược theo
    độ dài file rồi tự đổi bài) — AI cũng bấm được, không giới hạn riêng người
    gọi lệnh, vì đây là "jukebox chung" của kênh."""

    def __init__(self, music_path: str | None, duration: int, requested_by: discord.abc.User):
        super().__init__(timeout=600)
        self.music_path = music_path
        self.duration = duration
        self.requested_by = requested_by
        self.autoplay = False
        self._autoplay_task: asyncio.Task | None = None
        self.message: discord.Message | None = None

        if music_path is None:
            # Kho nhạc rỗng -> vô hiệu hoá cả 3 nút, không có gì để loop/đổi/tự động.
            for child in self.children:
                child.disabled = True

        self._refresh_autoplay_button()

    # ---------------------------------------------------------------
    def _refresh_autoplay_button(self):
        self.autoplay_button.label = "Tự Động: BẬT" if self.autoplay else "Tự Động: TẮT"
        self.autoplay_button.style = (
            discord.ButtonStyle.success if self.autoplay else discord.ButtonStyle.secondary
        )

    def _cancel_autoplay_task(self):
        if self._autoplay_task is not None and not self._autoplay_task.done():
            self._autoplay_task.cancel()
        self._autoplay_task = None

    def _start_autoplay_task(self):
        """(Re)khởi động đếm ngược cho bài ĐANG hiện — gọi lại mỗi khi đổi bài
        (replay/shuffle/auto) trong lúc autoplay đang BẬT, để đếm đúng bài mới
        thay vì đếm tiếp thời gian của bài cũ."""
        self._cancel_autoplay_task()
        if not self.autoplay or self.music_path is None:
            return
        self._autoplay_task = asyncio.create_task(self._autoplay_loop())

    async def _autoplay_loop(self):
        try:
            await asyncio.sleep(self.duration + AUTOPLAY_BUFFER_SECONDS)
        except asyncio.CancelledError:
            return

        # Hết giờ -> tự random bài mới. Không có interaction ở đây (đây là task
        # nền, không phải do người dùng bấm) nên phải tự edit thẳng qua self.message.
        new_path, new_duration = pick_random_music()
        self.music_path = new_path
        self.duration = new_duration

        if self.message is not None:
            embed = _build_embed(new_path, new_duration, self.requested_by, autoplay=self.autoplay)
            try:
                if new_path is not None:
                    await self.message.edit(embed=embed, attachments=[discord.File(new_path)], view=self)
                else:
                    await self.message.edit(embed=embed, attachments=[], view=self)
            except discord.HTTPException:
                pass

        # Lặp lại: tự khởi động vòng đếm kế tiếp cho bài vừa đổi, cho tới khi bị
        # tắt (autoplay=False) hoặc View timeout (on_timeout sẽ tự cancel task).
        if self.autoplay and new_path is not None:
            self._autoplay_task = asyncio.create_task(self._autoplay_loop())

    # ---------------------------------------------------------------
    async def _swap_track(self, interaction: discord.Interaction, new_path: str, new_duration: int):
        self.music_path = new_path
        self.duration = new_duration
        embed = _build_embed(new_path, new_duration, interaction.user, autoplay=self.autoplay)

        # QUAN TRỌNG: phải defer() TRƯỚC, KHÔNG dùng thẳng interaction.response.edit_message()
        # kèm file — Discord chỉ cho đúng 3 GIÂY để "ack" 1 interaction, mà đọc + đính lại
        # nguyên file mp3 (discord.File(new_path)) có thể mất hơn 3s (file lớn/mạng chậm/bot
        # đang bận việc khác) -> token hết hạn giữa chừng -> lỗi `404 Unknown interaction`.
        # defer() ack NGAY LẬP TỨC (gần như luôn kịp trong 3s vì không kèm file), sau đó
        # edit_original_response() là 1 followup request, KHÔNG bị giới hạn 3s (có tới 15
        # phút) -> đủ thời gian đính file mới dù chậm cỡ nào.
        await interaction.response.defer()
        # attachments=[] xoá file cũ khỏi message TRƯỚC khi đính file mới vào,
        # nếu không Discord sẽ giữ nguyên file cũ song song với file mới.
        await interaction.edit_original_response(
            embed=embed,
            attachments=[discord.File(new_path)],
            view=self,
        )
        # Đổi bài thủ công (replay/shuffle) trong lúc autoplay đang BẬT -> phải
        # reset lại bộ đếm theo đúng bài MỚI, không thì bot sẽ đổi bài lần nữa
        # theo thời lượng của bài CŨ (sai giờ).
        self._start_autoplay_task()

    @discord.ui.button(label="Phát Lại", style=discord.ButtonStyle.secondary, emoji="🔁")
    async def replay(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.music_path is None:
            return await interaction.response.send_message("❌ Kho nhạc đang trống!", ephemeral=True)
        await self._swap_track(interaction, self.music_path, self.duration)

    @discord.ui.button(label="Bài Khác", style=discord.ButtonStyle.primary, emoji="🔀")
    async def shuffle(self, interaction: discord.Interaction, button: discord.ui.Button):
        new_path, new_duration = pick_random_music()
        if new_path is None:
            return await interaction.response.send_message("❌ Kho nhạc đang trống!", ephemeral=True)
        await self._swap_track(interaction, new_path, new_duration)

    @discord.ui.button(label="Tự Động: TẮT", style=discord.ButtonStyle.secondary, emoji="🔄")
    async def autoplay_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.music_path is None:
            return await interaction.response.send_message("❌ Kho nhạc đang trống!", ephemeral=True)

        self.autoplay = not self.autoplay
        self._refresh_autoplay_button()

        embed = _build_embed(self.music_path, self.duration, interaction.user, autoplay=self.autoplay)
        # Không kèm file (chỉ đổi embed/view) nên bình thường sẽ kịp trong 3s, nhưng vẫn
        # defer() để an toàn cho trường hợp bấm đúng lúc bot đang bận (VD autoplay task
        # nền vừa edit message cùng lúc) — tránh lặp lại đúng lỗi 404 Unknown interaction.
        await interaction.response.defer()
        await interaction.edit_original_response(embed=embed, view=self)

        if self.autoplay:
            self._start_autoplay_task()
        else:
            self._cancel_autoplay_task()

    async def on_timeout(self):
        self._cancel_autoplay_task()
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class MusicCog(commands.Cog):
    """Cog chứa lệnh /music — nghe nhạc chờ Dungeon ngoài trận, không cần voice."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="music",
        description="Random 1 bài nhạc chờ từ kho nhạc Dungeon ra nghe thư giãn, không cần vào voice.",
    )
    @commands.cooldown(1, 5, commands.BucketType.user)
    async def music(self, ctx: commands.Context):
        music_path, duration = pick_random_music()
        embed = _build_embed(music_path, duration, ctx.author)
        view = MusicControlView(music_path, duration, ctx.author)

        music_file = discord.File(music_path) if music_path else None
        msg = await ctx.send(embed=embed, file=music_file, view=view) if music_file \
            else await ctx.send(embed=embed, view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(MusicCog(bot))