"""cogs/vitals_warning.py

Mỗi lần người chơi dùng 1 lệnh bot (prefix `!` lẫn Slash `/`, của BẤT KỲ Cog nào), nếu
Sinh Mệnh Tuần đang ở ngưỡng nguy hiểm (nặng nhất là "ngưỡng máu tử"), Đói/Khát đang
cạn, HOẶC thanh tích tụ Ma Lực/Bệnh Ma Thạch đang ở mức đáng lo, bot chèn thêm 1 embed
cảnh báo kiểu "debuff" kèm ảnh riêng theo trạng thái. Ngưỡng máu tử + Hoá Đá hiện LIÊN
TỤC (chance 1.0), các ngưỡng nhẹ hơn thưa dần — xem data/vitals_warnings.py để chỉnh
ngưỡng/tần suất/lời báo/URL ảnh, core/vitals_warning.py cho phần logic.

Tách RIÊNG file, KHÔNG đụng Cog nào khác — load độc lập qua main.py::setup_hook() (thêm
"cogs.vitals_warning" vào danh sách nạp), theo đúng quy ước cogs/heal_all.py,
cogs/lcorp_captive.py. Dùng @commands.Cog.listener() nên chạy SONG SONG, không ghi đè
hook nào của main.py.

⚔️ ĐẤU MA PHÁP: cog này còn đăng ký 1 global check (bot.add_check, cùng cách
cogs/lcorp_captive.py) để TRƯỚC MỖI lệnh gắn hệ số di chuyển lên vị trí người chơi
(core/vitals_warning.py::sync_move_penalty()) — sát thương/né tránh thì đọc trực tiếp
trạng thái ở core/equipment.py + core/personal_skill_duel.py + core/babel_tower.py,
không cần cog. Check LUÔN trả True, không bao giờ chặn lệnh nào.

⚠️ Chỉ bắt lệnh chạy XONG thành công (on_command_completion) — lệnh bị chặn/lỗi (thiếu
quyền, bị khoá bởi global check...) không kích hoạt cảnh báo. Hybrid command (dạng
/ và !) đều được bắt; lệnh Slash THUẦN `app_commands.command` (không phải hybrid) sẽ
KHÔNG được bắt — dự án hiện dùng hybrid_command là chính.

🆕 CÔNG KHAI — cảnh báo giờ gửi CÔNG KHAI trong kênh (mọi người trong kênh đều thấy),
kể cả khi lệnh gốc là Slash. Trước bản này, nhánh Slash gửi `ephemeral=True` (chỉ người
dùng lệnh thấy) — giờ bỏ hẳn `ephemeral`, đồng nhất với nhánh prefix (đã public sẵn từ
đầu). `delete_after` GIỮ NGUYÊN cho cả 2 nhánh để cảnh báo tự dọn sau
PREFIX_WARNING_LIFETIME_SECONDS, tránh rác kênh khi giờ ai cũng thấy.
"""
import discord
from discord.ext import commands

from core import vitals_warning
from data.vitals_warnings import (
    VITALS_WARNINGS, RECOVERY_HINTS, DEATH_NOTICE_REVIVE_ON, DEATH_NOTICE_REVIVE_OFF,
)

def build_death_embed(member, bot=None) -> discord.Embed:
    """Embed TỬ VONG (Sinh Mệnh Tuần = 0) — gọi từ main.py::global_hardcore_lock mỗi khi
    1 người đã cạn máu thử dùng lệnh bị khoá. Lời + ảnh lấy từ trạng thái "hp_dead"
    (kho ảnh xoay vòng RIÊNG, cùng cơ chế túi bốc thăm với các trạng thái khác).
    Hàm module-level (không cần cog instance) để main.py import trễ và gọi thẳng.

    `bot` (tuỳ chọn) — truyền vào để chọn đúng lời nhắc theo công tắc hồi sinh tuần ISO
    (`!week_revive`); bỏ trống = giả định BẬT (hành vi mặc định)."""
    death = VITALS_WARNINGS["hp_dead"]
    embed = discord.Embed(
        title=death["title"],
        description=f"*{vitals_warning.pick_line('hp_dead')}*",
        color=death["color"],
    )
    embed.set_author(name=member.display_name, icon_url=member.display_avatar.url)
    revive_on = True
    if bot is not None:
        from core import economy
        revive_on = economy.weekly_revive_enabled(bot)
    notice = DEATH_NOTICE_REVIVE_ON if revive_on else DEATH_NOTICE_REVIVE_OFF
    embed.add_field(name="🔒 Bạn đang bị khoá", value=notice, inline=False)
    image_url = vitals_warning.pick_image("hp_dead")
    if image_url:
        embed.set_image(url=image_url)
    return embed


# Lệnh KHÔNG hiện cảnh báo (VD lệnh dọn kênh — cảnh báo chen vào sẽ lệch mục đích).
EXCLUDED_COMMANDS: set[str] = {"purge"}

PREFIX_WARNING_LIFETIME_SECONDS = 20  # Tự xoá sau chừng này giây cho gọn kênh (áp dụng CẢ prefix lẫn Slash — xem docstring đầu file).


class VitalsWarningCog(commands.Cog):
    """Cog chèn cảnh báo thể trạng (Sinh Mệnh Tuần/Đói/Khát/Ma Thạch) sau mỗi lệnh."""

    def __init__(self, bot):
        self.bot = bot
        self.bot.add_check(self._sync_move_check)

    def cog_unload(self):
        self.bot.remove_check(self._sync_move_check)

    def _sync_move_check(self, ctx: commands.Context) -> bool:
        """Gắn/gỡ hệ số di chuyển debuff cho ctx.author rồi LUÔN cho lệnh chạy tiếp."""
        if not ctx.author.bot:
            vitals_warning.sync_move_penalty(self.bot, ctx.author.id)
        return True

    @commands.Cog.listener()
    async def on_command_completion(self, ctx: commands.Context):
        if ctx.author.bot or ctx.command is None:
            return
        if ctx.command.qualified_name in EXCLUDED_COMMANDS:
            return

        try:
            hits = vitals_warning.roll_warnings(self.bot, ctx.author.id)
        except Exception:
            # Cảnh báo chỉ là phần phụ — KHÔNG bao giờ để nó làm hỏng lệnh gốc.
            return
        if not hits:
            return

        top = VITALS_WARNINGS[hits[0]]
        embed = discord.Embed(
            title=top["title"],
            description="\n\n".join(f"*{vitals_warning.pick_line(key)}*" for key in hits),
            color=top["color"],
        )
        embed.set_author(name=ctx.author.display_name, icon_url=ctx.author.display_avatar.url)

        image_url = vitals_warning.pick_image(hits[0])
        if image_url:
            embed.set_image(url=image_url)

        effect_text = vitals_warning.combat_effect_text(self.bot, ctx.author.id)
        if effect_text:
            # ⚠️ Đổi tên field từ "Ảnh hưởng khi chiến đấu (Đấu Ma Pháp)" — giờ gộp
            # chung cả hiệu ứng combat LẪN hiệu ứng Mana (Bệnh Ma Thạch), nên đặt tên
            # trung tính, không chỉ nói riêng "chiến đấu" nữa.
            embed.add_field(name="⚠️ Ảnh hưởng hiện tại", value=effect_text, inline=False)

        # 🩸 State thương tổn ("injury_*") chỉ có lời flavor CHUNG — chèn thêm danh
        # sách thương tổn THẬT (tên/mô tả cụ thể) qua core/injury_status.py, KHÔNG
        # bao giờ để lỗi ở đây làm hỏng embed cảnh báo đã build xong.
        if any(key.startswith("injury_") for key in hits):
            try:
                from core import injury_status
                lines = injury_status.injuries_display_lines(self.bot, ctx.author.id)
                if lines:
                    embed.add_field(name="🩹 Thương Tổn Hiện Có", value="\n".join(lines), inline=False)
            except Exception:
                pass

        hint_groups = []
        for key in hits:
            group = key.split("_", 1)[0]
            if group not in hint_groups:
                hint_groups.append(group)
        embed.set_footer(text="\n".join(RECOVERY_HINTS[g] for g in hint_groups if g in RECOVERY_HINTS))

        try:
            # 🆕 CÔNG KHAI — bỏ `ephemeral=True` ở nhánh Slash, giờ CẢ 2 nhánh (Slash
            # lẫn prefix) đều gửi công khai trong kênh, chỉ khác cơ chế gửi bên dưới
            # (interaction webhook vs. tin nhắn thường); `delete_after` áp dụng CHUNG
            # cho cả 2 để cảnh báo tự dọn, không phải giữ ephemeral chỉ để đỡ rác kênh.
            await ctx.send(embed=embed, delete_after=PREFIX_WARNING_LIFETIME_SECONDS)
        except discord.HTTPException:
            pass


async def setup(bot):
    await bot.add_cog(VitalsWarningCog(bot))
