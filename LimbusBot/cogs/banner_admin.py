"""cogs/banner_admin.py

`!banneradmin` (CHỈ Owner của bot) — bảng điều khiển khoá / mở banner gacha và đặt thời hạn bằng giao diện.
(Tên khác `!banner` vì `!banner` đã là lệnh xem banner của cogs/economy.py.)

  • Menu chọn banner + 5 nút: 🔓 Mở ngay · 🔒 Khoá · 🔓 Bỏ khoá · 🕒 Đặt thời hạn · ♻️ Reset lịch gốc.
  • Sau mỗi thao tác: lưu (data/gacha_banners.py::set_banner_override) rồi bắn sự kiện `banner_changed`
    -> EconomyCog.on_banner_changed tự cập nhật mọi bảng /gacha đang mở (menu banner, ảnh, thời gian).
  • Giờ nhập theo giờ Việt Nam (UTC+7): `dd/mm/yyyy HH:MM`, `dd/mm/yyyy`, `yyyy-mm-dd HH:MM`, `now`,
    `+3d` / `+2w` / `+12h` (tính từ bây giờ), `-` hoặc `none` = bỏ giới hạn, để trống = giữ nguyên.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import discord
from discord.ext import commands

from data import gacha_banners as gb

_FORMATS = ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d")
_NONE_WORDS = {"-", "none", "null", "off", "xoa", "xóa", "vo han", "vô hạn"}
_NOW_WORDS = {"now", "bay gio", "bây giờ", "ngay"}
_STATUS_ICON = {"locked": "🔒 Khoá (chỉ xem, chưa roll)", "open": "🟢 Đang mở", "upcoming": "⏳ Chưa mở", "ended": "⌛ Đã hết hạn", "always": "♾️ Luôn mở"}


def parse_when(text: str, now: datetime | None = None):
    """-> ("keep", None) | ("none", None) | ("set", datetime). Raise ValueError nếu không hiểu."""
    now = now or datetime.now(gb.VN_TZ)
    t = (text or "").strip().lower()
    if not t:
        return "keep", None
    if t in _NONE_WORDS:
        return "none", None
    if t in _NOW_WORDS:
        return "set", now
    m = re.fullmatch(r"\+\s*(\d+)\s*([hdw])", t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        return "set", now + {"h": timedelta(hours=n), "d": timedelta(days=n), "w": timedelta(weeks=n)}[unit]
    for fmt in _FORMATS:
        try:
            return "set", datetime.strptime(t, fmt).replace(tzinfo=gb.VN_TZ)
        except ValueError:
            continue
    raise ValueError(f"Không hiểu giờ `{text}`. Dùng `dd/mm/yyyy HH:MM`, `now`, `+3d`, `-` (bỏ giới hạn).")


def _fmt(dt: datetime | None) -> str:
    return dt.astimezone(gb.VN_TZ).strftime("%d/%m/%Y %H:%M") if dt else ""


def _ts(dt: datetime | None, style: str = "f") -> str:
    return f"<t:{int(dt.timestamp())}:{style}>" if dt else "—"


class ScheduleModal(discord.ui.Modal):
    def __init__(self, panel: "BannerPanel"):
        b = gb.BANNERS[panel.key]
        super().__init__(title="Đặt thời hạn banner (giờ VN)", timeout=300)
        self.panel = panel
        self.start_in = discord.ui.TextInput(label="Giờ MỞ (trống = giữ, - = bỏ)", required=False, default=_fmt(b.get("starts_at")), max_length=32,
                                             placeholder="22/11/2026 00:00 · now · +3d")
        self.end_in = discord.ui.TextInput(label="Giờ HẾT HẠN (trống = giữ, - = bỏ)", required=False, default=_fmt(b.get("ends_at")), max_length=32,
                                           placeholder="20/12/2026 00:00 · +4w")
        self.add_item(self.start_in)
        self.add_item(self.end_in)

    async def on_submit(self, interaction: discord.Interaction):
        key, b, now = self.panel.key, gb.BANNERS[self.panel.key], datetime.now(gb.VN_TZ)
        try:
            ks, vs = parse_when(self.start_in.value, now)
            ke, ve = parse_when(self.end_in.value, now)
        except ValueError as e:
            return await interaction.response.send_message(f"❌ {e}", ephemeral=True)
        start = vs if ks == "set" else (None if ks == "none" else b.get("starts_at"))
        end = ve if ke == "set" else (None if ke == "none" else b.get("ends_at"))
        if start and end and end <= start:
            return await interaction.response.send_message("❌ Giờ hết hạn phải SAU giờ mở.", ephemeral=True)
        kw = {}
        if ks != "keep":
            kw["starts_at"] = start
        if ke != "keep":
            kw["ends_at"] = end
        auto = ""
        # Banner đang khoá chỉ vì mặc định (tạo sẵn, chưa thời hạn) mà Owner vừa đặt thời hạn -> tự mở khoá. Khoá do Owner bấm tay thì giữ.
        if kw and b.get("locked") and "locked" not in gb.BANNER_OVERRIDES.get(key, {}) and (start or end):
            kw["locked"] = False
            auto = " (tự bỏ khoá vì đã có thời hạn)"
        if kw:
            gb.set_banner_override(key, **kw)
        await self.panel.apply_done(interaction, f"🕒 Đã đặt thời hạn **{b['title']}**{auto}")


class BannerSelect(discord.ui.Select):
    def __init__(self, panel: "BannerPanel"):
        opts = []
        for k in gb.get_banner_keys(active_only=False):
            b = gb.BANNERS[k]
            opts.append(discord.SelectOption(label=b["title"][:100], value=k, default=(k == panel.key),
                                             description=_STATUS_ICON[gb.banner_status(k)] + (" · đã chỉnh tay" if gb.has_override(k) else "")))
        super().__init__(placeholder="Chọn banner để chỉnh...", options=opts, row=0)

    async def callback(self, interaction: discord.Interaction):
        self.view.key = self.values[0]
        await self.view.redraw(interaction)


class BannerPanel(discord.ui.View):
    def __init__(self, bot: commands.Bot, key: str | None = None):
        super().__init__(timeout=600)
        self.bot = bot
        self.key = key or gb.get_banner_keys(active_only=False)[0]
        self.message: discord.Message | None = None
        self._rebuild_select()

    def _rebuild_select(self):
        for c in list(self.children):
            if isinstance(c, BannerSelect):
                self.remove_item(c)
        self.add_item(BannerSelect(self))

    def embed(self, note: str | None = None) -> discord.Embed:
        e = discord.Embed(title="🛠️ Quản lý Banner Gacha (Owner)", color=0x9B59B6,
                          description=(note + "\n\n" if note else "") + "Chọn banner ở menu rồi bấm nút. Banner đang khoá vẫn hiện trong `/gacha` để xem nhưng không roll được. Banner tạo sẵn chưa có thời hạn tự khoá. Mọi bảng `/gacha` đang mở tự cập nhật.")
        for k in gb.get_banner_keys(active_only=False):
            b = gb.BANNERS[k]
            mark = "👉 " if k == self.key else ""
            st = gb.banner_status(k)
            lines = [_STATUS_ICON[st] + (" · ✏️ đã chỉnh tay" if gb.has_override(k) else "")]
            if b.get("starts_at") or b.get("ends_at"):
                lines.append(f"Mở: {_ts(b.get('starts_at'))}\nHết: {_ts(b.get('ends_at'))}" + (f" ({_ts(b.get('ends_at'), 'R')})" if b.get("ends_at") and st in ("open", "locked") else ""))
            e.add_field(name=f"{mark}{b['title']}"[:256], value="\n".join(lines), inline=False)
        return e

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if await self.bot.is_owner(interaction.user):
            return True
        await interaction.response.send_message("❌ Chỉ Owner mới dùng được bảng này.", ephemeral=True)
        return False

    async def redraw(self, interaction: discord.Interaction, note: str | None = None):
        self._rebuild_select()
        await interaction.response.edit_message(embed=self.embed(note), view=self)

    async def apply_done(self, interaction: discord.Interaction, note: str):
        """Đã lưu thay đổi: vẽ lại bảng này + báo mọi bảng /gacha đang mở tự cập nhật."""
        self.bot.dispatch("banner_changed", self.key)
        await self.redraw(interaction, note)

    @discord.ui.button(label="Mở ngay", emoji="🔓", style=discord.ButtonStyle.success, row=1)
    async def open_now(self, interaction: discord.Interaction, button: discord.ui.Button):
        b, now = gb.BANNERS[self.key], datetime.now(gb.VN_TZ)
        kw = {"locked": False}
        if b.get("starts_at"):
            kw["starts_at"] = now
        if b.get("ends_at") is not None and b["ends_at"] <= now:
            kw["ends_at"] = now + gb.BANNER_DURATION   # đã hết hạn -> cho thêm 4 tuần, chỉnh lại bằng nút Đặt thời hạn
        gb.set_banner_override(self.key, **kw)
        no_time = not b.get("starts_at") and not b.get("ends_at")
        await self.apply_done(interaction, f"🔓 Đã **mở** {b['title']}" + (" — chưa có thời hạn nên mở vô hạn, dùng 🕒 để đặt hạn" if no_time and not b.get("permanent") else ""))

    @discord.ui.button(label="Khoá", emoji="🔒", style=discord.ButtonStyle.danger, row=1)
    async def lock(self, interaction: discord.Interaction, button: discord.ui.Button):
        gb.set_banner_override(self.key, locked=True)
        await self.apply_done(interaction, f"🔒 Đã **khoá** {gb.BANNERS[self.key]['title']}")

    @discord.ui.button(label="Bỏ khoá", emoji="🔓", style=discord.ButtonStyle.secondary, row=1)
    async def unlock(self, interaction: discord.Interaction, button: discord.ui.Button):
        gb.set_banner_override(self.key, locked=False)
        await self.apply_done(interaction, f"🔓 Đã **bỏ khoá** {gb.BANNERS[self.key]['title']} (chạy theo thời hạn; chưa đặt thì mở vô hạn)")

    @discord.ui.button(label="Đặt thời hạn", emoji="🕒", style=discord.ButtonStyle.primary, row=1)
    async def schedule(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ScheduleModal(self))

    @discord.ui.button(label="Reset lịch gốc", emoji="♻️", style=discord.ButtonStyle.secondary, row=1)
    async def reset(self, interaction: discord.Interaction, button: discord.ui.Button):
        gb.clear_banner_override(self.key)
        await self.apply_done(interaction, f"♻️ Đã reset **{gb.BANNERS[self.key]['title']}** về lịch gốc")

    async def on_timeout(self):
        for c in self.children:
            c.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class BannerAdminCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="banneradmin", aliases=["banneradm", "bset"], help="(Owner) Khoá/mở banner gacha và đặt thời hạn bằng giao diện")
    @commands.is_owner()
    async def banneradmin(self, ctx: commands.Context):
        panel = BannerPanel(self.bot)
        panel.message = await ctx.send(embed=panel.embed(), view=panel)

    @banneradmin.error
    async def _banneradmin_error(self, ctx: commands.Context, error: Exception):
        if isinstance(error, commands.NotOwner):
            await ctx.send("❌ Lệnh này chỉ dành cho Owner.")
        else:
            raise error


async def setup(bot: commands.Bot):
    await bot.add_cog(BannerAdminCog(bot))