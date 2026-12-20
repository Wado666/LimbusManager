"""cogs/economy.py

Cog chứa TOÀN BỘ lệnh Discord của Faust System (Gacha) và ví Idea/Vé Quay/Mảnh Vỡ:
`/balance`, `/shards`, `/shard_exchange`, `/gacha`, `/gacha_rates`, `/gacha_spark`.

⚠️ LƯU Ý REPO (giống hệt cảnh báo đã có sẵn ở core/storage.py): file này đã từng bị
GHI ĐÈ bởi nội dung của core/economy.py (trùng tên "economy.py") khiến
`load_extension("cogs.economy")` báo lỗi `NoEntryPointError: Extension 'cogs.economy'
has no setup function` — vì bản bị ghi đè không có class Cog / setup() nào cả, chỉ có
các hàm logic thuần. HAI FILE NÀY PHẢI LUÔN KHÁC NHAU:
    - core/economy.py  -> logic thuần (KHÔNG import discord), Cog này GỌI hàm ở đó.
    - cogs/economy.py  -> (chính file này) định nghĩa lệnh Discord thật + build embed,
      KHÔNG tự chứa logic tính toán ví/Mảnh Vỡ (chỉ gọi core/economy.py, core/gacha.py,
      core/gacha_reveal.py).
Nếu copy/paste nhầm 1 trong 2 lần nữa, `!reload economy` hoặc bot khởi động sẽ báo lỗi
y hệt lỗi cũ — kiểm tra dòng đầu file (docstring "core/economy.py" vs "cogs/economy.py")
trước khi ghi đè.

Quy tắc "Vé Quay luôn được trừ TRƯỚC Lunacy khi roll" (help.py) áp dụng tại
_pull_cost_preview()/_charge_pulls() bên dưới: mỗi lượt roll ưu tiên tiêu 1 Vé Quay
đang có, chỉ trừ Lunacy (theo cost_per_pull của banner) cho phần lượt CÒN THIẾU vé.
"""
import asyncio
import os

import discord
from discord.ext import commands
from discord import app_commands

from config import (
    COLOR_GACHA, COLOR_EQUIP, EMOJI_LUNACY, EMOJI_TICKET,
    EMOJI_GOLD, EMOJI_PURPLE, EMOJI_COMMON, EMOJI_SHARD,
)
from data.identities import IDENTITY_DB
import weakref
from data.gacha_banners import BANNERS, get_banner_keys, get_banner_showcase, get_banner_time_text, is_banner_active
from data.sinners import ALL_SINNERS, SINNER_DISPLAY_NAMES, sinner_display_name
from core.gacha import (
    PlayerGachaState, roll_once, roll_multi, pity_display, can_spark, consume_spark,
    spark_display, rate_breakdown, MAX_SHARD_PER_SINNER,
)
from core.gacha_reveal import (
    pick_x10_result_image, roll_x10_click2_reveal, pick_x1_result_image,
    X10_CLICK1_PLACEHOLDER,
)
from core.economy import (
    get_balance, has_enough, deduct_currency, add_currency,
    get_shard_balance, add_shard_for_identity, exchange_shard_for_lunacy, LUNACY_PER_SHARD,
)
from core.ui_helpers import add_field_chunked
from core.storage import save_state

BANNER_CHOICES = [app_commands.Choice(name=b["title"], value=k) for k, b in BANNERS.items()]
RATEUP_BANNER_CHOICES = [
    app_commands.Choice(name=b["title"], value=k) for k, b in BANNERS.items() if b.get("rate_up")
]
SINNER_CHOICES = [app_commands.Choice(name=SINNER_DISPLAY_NAMES[k], value=k) for k in ALL_SINNERS]


def _identity_name(id_key: str | None) -> str:
    if id_key is None:
        return "???"
    identity = IDENTITY_DB.get(id_key)
    return identity.name if identity is not None else id_key


def _resolve_embed_image(embed: discord.Embed, path_or_url: str) -> discord.File | None:
    """Gán ảnh cho `embed`, xử lý ĐÚNG CẢ 2 trường hợp ảnh trong bot:
        - URL thật (http/https, VD banner_image, ảnh Identity...) -> set_image(url=...)
          thẳng như cũ, KHÔNG cần đính kèm gì.
        - Đường dẫn file CỤC BỘ (VD data/assets.py::GACHA_FX_* — data/gacha_fx/*.png) ->
          KHÔNG được truyền thẳng vào set_image(url=...), Discord sẽ từ chối với lỗi
          "Not a well formed URL" (HTTPException 50035) vì đó không phải 1 URL. Phải trả
          về 1 discord.File để nơi gọi tự đính kèm CÙNG LÚC gửi/edit message (qua
          file=/files=/attachments=), rồi set_image trỏ về đúng "attachment://<tên_file>"
          khớp với filename của File đó — đây là cách DUY NHẤT Discord cho phép hiện ảnh
          từ file đính kèm trong embed.

    Trả về discord.File cần đính kèm, hoặc None nếu là URL thật (không cần đính kèm gì)."""
    if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
        embed.set_image(url=path_or_url)
        return None
    filename = os.path.basename(path_or_url)
    embed.set_image(url=f"attachment://{filename}")
    return discord.File(path_or_url, filename=filename)


async def _safe_edit_via(interaction: discord.Interaction | None, message: discord.Message | None, **kwargs) -> None:
    """Bản dùng chung (module-level, KHÔNG gắn vào 1 View cụ thể) của cùng ý tưởng
    GachaX10RevealView._safe_edit() — sửa qua `interaction.edit_original_response()`
    trước (hành vi cũ), nếu token đã chết (`discord.NotFound` — VD event loop bận >3s
    khiến Discord tự huỷ token trước khi kịp defer()/edit) thì tự rơi về sửa THẲNG
    `message.edit()` (quyền bot, không cần token). Tách riêng thành hàm module-level vì
    handle_roll()/handle_spark() thao tác trên `view` (GachaView) được TRUYỀN VÀO từ
    callback của View đó — không có `self` của View để gắn method như reveal_button()
    (nơi callback nằm NGAY TRONG chính View bị sửa). Không raise gì nếu cả 2 đường đều
    thất bại — coi như mất khả năng cập nhật UI, không crash bot."""
    if interaction is not None:
        try:
            await interaction.edit_original_response(**kwargs)
            return
        except discord.NotFound:
            pass
    if message is not None:
        try:
            await message.edit(**kwargs)
        except discord.HTTPException:
            pass


GACHA_ROTATE_SECONDS = 15   # 🎞️ biển quảng cáo: ảnh embed /gacha tự đổi sau mỗi 15 giây
BANNER_CMD_ROTATE_TOTAL = 600   # !banner: mỗi tin tự xoay ảnh trong 10 phút rồi dừng (đỡ chạy mãi tới khi bot tắt)


class BannerBookView(discord.ui.View):
    """!banner — mỗi banner 1 trang (có ảnh banner), lướt ◀ ▶ như sách. Chỉ người gọi lệnh bấm được."""

    def __init__(self, author_id: int, pages: list[discord.Embed], timeout: float = 180):
        super().__init__(timeout=timeout)
        self.author_id = author_id
        self.pages = pages
        self.index = 0
        self.message: discord.Message | None = None
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        self.prev_button.disabled = self.index <= 0
        self.next_button.disabled = self.index >= len(self.pages) - 1
        self.page_button.label = f"{self.index + 1}/{len(self.pages)}"

    async def _go(self, interaction: discord.Interaction, step: int) -> None:
        self.index = max(0, min(len(self.pages) - 1, self.index + step))
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.pages[self.index], view=self)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Chỉ người gõ lệnh mới lật trang được — gõ `!banner` để xem riêng.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="◀", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, -1)

    @discord.ui.button(label="1/1", style=discord.ButtonStyle.primary, disabled=True)
    async def page_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        pass

    @discord.ui.button(label="▶", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._go(interaction, 1)

    async def on_timeout(self) -> None:
        for item in self.children:
            item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except Exception:
                pass


class GachaBannerSelect(discord.ui.Select):
    """Dropdown đổi Banner đang xem trong bảng /gacha — luôn đồng bộ `default` với
    banner_key hiện tại của GachaView cha để hiển thị đúng lựa chọn đang chọn."""

    def __init__(self, banner_key: str):
        options = [
            discord.SelectOption(
                label=BANNERS[k]["title"],
                description=BANNERS[k]["source"],
                value=k,
                default=(k == banner_key),
            )
            for k in get_banner_keys()
        ]
        super().__init__(placeholder="Chọn Banner...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        view: "GachaView" = self.view
        view.banner_key = self.values[0]
        view.frame_index = 0          # banner mới: xoay lại từ ảnh đầu
        view.resume_rotation()
        for option in self.options:
            option.default = (option.value == view.banner_key)
        view.refresh_spark_button()
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class GachaView(discord.ui.View):
    """Bảng điều khiển Gacha chính — chọn Banner, Roll x1/x10, Spark. Chỉ tác giả gọi
    lệnh /gacha mới thao tác được (interaction_check), giống quy ước StartView/GuideView
    ở cogs/start.py."""

    def __init__(self, cog: "EconomyCog", author: discord.abc.User, banner_key: str):
        super().__init__(timeout=180)
        self.cog = cog
        self.author = author
        self.banner_key = banner_key
        self.message: discord.Message | None = None
        self.frame_index = 0                  # ảnh đang hiện trong vòng xoay của banner
        self.rotating = True                  # False khi đang hiện kết quả roll (tránh xoá mất kết quả)
        self._rotate_task: asyncio.Task | None = None
        self.add_item(GachaBannerSelect(banner_key))
        self.refresh_spark_button()

    @property
    def banner(self) -> dict:
        return BANNERS[self.banner_key]

    def current_frame(self) -> str | None:
        frames = get_banner_showcase(self.banner_key)
        return frames[self.frame_index % len(frames)] if frames else None

    def build_embed(self) -> discord.Embed:
        return self.cog.build_gacha_embed(self.author.id, self.banner_key, image_url=self.current_frame())

    # ---------- biển quảng cáo: ảnh tự đổi mỗi GACHA_ROTATE_SECONDS ----------
    def start_rotation(self) -> None:
        if self._rotate_task is None:
            self._rotate_task = asyncio.create_task(self._rotate_loop())

    def pause_rotation(self) -> None:
        """Gọi khi roll/spark: embed đang hiện KẾT QUẢ, xoay tiếp sẽ ghi đè mất nó."""
        self.rotating = False

    def resume_rotation(self) -> None:
        self.rotating = True

    async def _rotate_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(GACHA_ROTATE_SECONDS)
                if not self.rotating or self.message is None:
                    continue
                frames = get_banner_showcase(self.banner_key)
                if len(frames) <= 1:
                    continue
                self.frame_index = (self.frame_index + 1) % len(frames)
                await self.message.edit(embed=self.build_embed())
        except asyncio.CancelledError:
            raise
        except Exception:   # tin nhắn bị xoá / hết quyền / lỗi mạng -> dừng xoay, không crash bot
            return

    def stop(self) -> None:
        if self._rotate_task is not None and not self._rotate_task.done():
            self._rotate_task.cancel()
        super().stop()

    def refresh_spark_button(self) -> None:
        state = self.cog.get_gacha_state(self.author.id, self.banner_key)
        ready = can_spark(state, self.banner)
        self.spark_button.disabled = not ready
        self.spark_button.label = f"✨ Spark ({spark_display(state)})"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message(
                "❌ Đây không phải bảng Gacha của bạn! Dùng `/gacha` để tự mở bảng riêng.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="Roll x1", style=discord.ButtonStyle.primary, row=1)
    async def roll_x1_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_roll(interaction, self, count=1)

    @discord.ui.button(label="Roll x10", style=discord.ButtonStyle.success, row=1)
    async def roll_x10_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_roll(interaction, self, count=10)

    @discord.ui.button(label="✨ Spark", style=discord.ButtonStyle.secondary, row=1)
    async def spark_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_spark(interaction, self)

    async def on_timeout(self):
        if self._rotate_task is not None and not self._rotate_task.done():
            self._rotate_task.cancel()
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class GachaX10RevealView(discord.ui.View):
    """View 1 nút "Xem Kết Quả" riêng cho kết quả Roll x10 — tách khỏi GachaView chính
    để bảng điều khiển gốc (pity/ví) không bị đóng băng chờ người chơi bấm mở quà, đúng
    tinh thần "2-click reveal" mô tả ở core/gacha_reveal.py."""

    def __init__(self, author: discord.abc.User, results: list[dict], reward_lines: list[str]):
        super().__init__(timeout=180)
        self.author = author
        self.results = results
        self.reward_lines = reward_lines
        self.revealed = False
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message(
                "❌ Đây không phải kết quả Roll của bạn!", ephemeral=True
            )
            return False
        return True

    async def _safe_edit(self, interaction: discord.Interaction | None, **kwargs) -> None:
        """Sửa lại message kết quả — ưu tiên qua `interaction.edit_original_response()`
        (hành vi cũ) nếu token interaction còn sống; nếu KHÔNG (interaction đã hết hạn —
        VD event loop bận >3s khiến Discord tự huỷ token TRƯỚC KHI kịp defer(), hoặc bản
        thân edit_original_response() lỡ dính NotFound giữa chừng), tự động rơi về
        `self.message.edit()` — sửa THẲNG message thật bằng quyền bot, KHÔNG cần token
        interaction nào cả, đảm bảo người chơi vẫn thấy đúng kết quả Roll dù interaction
        gốc có chết giữa chừng do lag. Không raise gì cả nếu cả 2 đường đều thất bại
        (VD message cũng đã bị xoá) — coi như mất khả năng cập nhật UI, không crash bot."""
        if interaction is not None:
            try:
                await interaction.edit_original_response(**kwargs)
                return
            except discord.NotFound:
                pass
        if self.message is not None:
            try:
                await self.message.edit(**kwargs)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="🎁 Xem Kết Quả", style=discord.ButtonStyle.danger)
    async def reveal_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.revealed:
            try:
                await interaction.response.defer()
            except discord.NotFound:
                pass  # Token đã chết (VD double-click/lag) — không còn gì để làm, bỏ qua an toàn.
            return
        self.revealed = True
        button.disabled = True
        button.label = "Đã Mở"

        # ⚠️ FIX (báo lỗi 404 "Unknown interaction" tại đúng dòng defer() này): nếu event
        # loop bận >3s (VD 1 resolve_turn() Dungeon nặng đang chạy đồng thời) TRƯỚC KHI
        # callback này kịp chạy tới đây, Discord tự huỷ token interaction — defer() ném
        # discord.NotFound. Bắt lỗi, chuyển `interaction` thành None để _safe_edit() bên
        # dưới TỰ ĐỘNG rơi về sửa thẳng self.message (không cần token) thay vì crash.
        try:
            await interaction.response.defer()
        except discord.NotFound:
            interaction = None

        transition_image, happened = roll_x10_click2_reveal()
        if happened and transition_image:
            transition_embed = discord.Embed(title="🎰 ...", color=COLOR_GACHA)
            transition_file = _resolve_embed_image(transition_embed, transition_image)
            await self._safe_edit(
                interaction, embed=transition_embed, view=self,
                attachments=[transition_file] if transition_file else [],
            )
            await asyncio.sleep(2)

        gold_count = sum(1 for r in self.results if r["rarity"] == "gold")
        purple_count = sum(1 for r in self.results if r["rarity"] == "purple")
        final_embed = discord.Embed(
            title="🎰 Kết Quả Roll x10",
            description=f"{EMOJI_GOLD} Gold: **{gold_count}** · {EMOJI_PURPLE} Purple: **{purple_count}**",
            color=COLOR_GACHA,
        )
        final_file = _resolve_embed_image(final_embed, pick_x10_result_image(self.results))
        add_field_chunked(final_embed, "🎁 Chi Tiết Từng Lượt", "\n".join(self.reward_lines))
        await self._safe_edit(
            interaction, embed=final_embed, view=self,
            attachments=[final_file] if final_file else [],
        )

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class EconomyCog(commands.Cog):
    """Cog Faust System (Gacha) + Ví Idea/Vé Quay/Mảnh Vỡ — xem docstring đầu file."""

    def __init__(self, bot):
        self.bot = bot
        self._banner_tasks: set[asyncio.Task] = set()   # giữ tham chiếu task xoay ảnh !banner
        self._live_gacha: "weakref.WeakSet[GachaView]" = weakref.WeakSet()   # các bảng /gacha đang mở (để tự cập nhật khi !banneradmin đổi banner)

    # ---------------------------------------------------------------
    # Helper nội bộ
    # ---------------------------------------------------------------
    def get_gacha_state(self, user_id: int, banner_key: str) -> PlayerGachaState:
        if not hasattr(self.bot, "player_gacha_state"):
            self.bot.player_gacha_state = {}
        key = (user_id, banner_key)
        if key not in self.bot.player_gacha_state:
            self.bot.player_gacha_state[key] = PlayerGachaState()
        return self.bot.player_gacha_state[key]

    def get_collection(self, user_id: int) -> set:
        if not hasattr(self.bot, "player_collection"):
            self.bot.player_collection = {}
        return self.bot.player_collection.setdefault(user_id, set())

    def roll_block_reason(self, user_id: int, banner_key: str) -> str | None:
        """Lý do KHÔNG cho roll/spark ở banner này (None = cho phép).
        - Banner hết hạn / chưa mở: chặn (kể cả tin nhắn /gacha mở từ trước).
        - Banner Rate-Up: chặn người ĐÃ SỞ HỮU hết id Rate-Up của banner (không roll thêm để đổi ra Mảnh Vỡ).
        Standard (không có Rate-Up) không bao giờ bị chặn theo sở hữu."""
        if not is_banner_active(banner_key):
            if BANNERS[banner_key].get("locked"):
                return "🔒 Banner này đang khóa — chỉ xem được, chưa thể roll."
            return "⌛ Banner này hiện không mở (đã kết thúc hoặc chưa tới ngày mở)."
        rate_up = BANNERS[banner_key].get("rate_up") or []
        if rate_up and all(k in self.get_collection(user_id) for k in rate_up):
            names = ", ".join(f"**{_identity_name(k)}**" for k in rate_up)
            return f"🔒 Bạn đã sở hữu {names} nên không thể roll banner này nữa."
        return None

    def wallet_display(self, user_id: int) -> str:
        idea = get_balance(self.bot, user_id, "idea")
        ticket = get_balance(self.bot, user_id, "ticket")
        # ⚗️ Enkephalin (L Corp) — KHÔNG có emoji cấu hình riêng trong config.py, dùng
        # thẳng literal ⚗️ để khớp EXACTLY cách hiển thị đã dùng ở core/lcorp.py/
        # cogs/lcorp_hr.py, tránh phải sửa thêm config.py chỉ để thêm 1 hằng emoji.
        # Chỉ hiện dòng này nếu > 0 — người CHƯA từng thu hoạch Enke lần nào (đa số
        # người chơi trước khi hệ L Corp ra mắt) sẽ không thấy dòng "0 EnkE" thừa thãi
        # làm rối ví, giữ ví gọn như cũ cho tới khi họ thực sự có Enke.
        enke = get_balance(self.bot, user_id, "enkephalin")
        lines = [f"{EMOJI_LUNACY} **{idea:,}** Lunacy", f"{EMOJI_TICKET} **{ticket}** Vé Quay"]
        if enke > 0:
            lines.append(f"⚗️ **{enke:,}** EnkE (thu hoạch từ L Corp)")
        return "\n".join(lines)

    def pull_cost_preview(self, user_id: int, banner: dict, count: int) -> tuple[int, int]:
        """Trả về (số Vé Quay sẽ dùng, tổng Lunacy cần cho phần lượt còn lại) — Vé Quay
        LUÔN được ưu tiên trừ trước, khớp mô tả trong help.py."""
        tickets_available = get_balance(self.bot, user_id, "ticket")
        tickets_used = min(tickets_available, count)
        idea_pulls = count - tickets_used
        idea_cost = idea_pulls * banner["cost_per_pull"]
        return tickets_used, idea_cost

    def charge_pulls(self, user_id: int, tickets_used: int, idea_cost: int) -> None:
        if tickets_used > 0:
            deduct_currency(self.bot, user_id, "ticket", tickets_used)
        if idea_cost > 0:
            deduct_currency(self.bot, user_id, "idea", idea_cost)

    def apply_roll_reward(self, user_id: int, result: dict) -> str:
        """Cộng thưởng THẬT (mở khoá id hoặc quy đổi Mảnh Vỡ) cho 1 kết quả roll_once(),
        trả về 1 dòng mô tả ngắn dùng để hiển thị trong embed kết quả."""
        rarity = result["rarity"]
        id_key = result.get("id_key")
        emoji = {"gold": EMOJI_GOLD, "purple": EMOJI_PURPLE, "common": EMOJI_COMMON}[rarity]

        if rarity == "gold" and id_key is not None:
            name = _identity_name(id_key)
            collection = self.get_collection(user_id)
            if id_key not in collection:
                collection.add(id_key)
                tag = " 🌟 RATE-UP" if result.get("is_rate_up") else ""
                return f"{emoji} **{name}**{tag} — 🆕 Mở Khoá Mới!"
            sinner_key, gained = add_shard_for_identity(self.bot, user_id, id_key, "gold")
            return f"{emoji} **{name}** (đã sở hữu) — {EMOJI_SHARD} +{gained} Mảnh Vỡ {sinner_display_name(sinner_key)}"

        sinner_key, gained = add_shard_for_identity(self.bot, user_id, id_key, rarity)
        if sinner_key is None:
            return f"{emoji} Không trúng gì."
        return f"{emoji} {EMOJI_SHARD} +{gained} Mảnh Vỡ {sinner_display_name(sinner_key)}"

    def build_gacha_embed(self, user_id: int, banner_key: str, image_url: str | None = None) -> discord.Embed:
        banner = BANNERS[banner_key]
        state = self.get_gacha_state(user_id, banner_key)
        embed = discord.Embed(
            title=f"🎰 {banner['title']}",
            description=banner["description"],
            color=COLOR_GACHA,
        )
        _img = image_url or banner.get("banner_image")   # image_url = khung đang xoay (GachaView.current_frame)
        if _img:
            embed.set_image(url=_img)
        embed.add_field(name="💰 Ví", value=self.wallet_display(user_id), inline=True)
        embed.add_field(name="🎯 Pity", value=pity_display(state), inline=True)
        if banner.get("rate_up"):
            embed.add_field(name="✨ Spark", value=spark_display(state), inline=True)
        embed.add_field(name="⏰ Thời Gian Banner", value=get_banner_time_text(banner_key), inline=False)
        embed.add_field(
            name="💸 Giá / Lượt",
            value=f"{banner['cost_per_pull']} {EMOJI_LUNACY} (Vé Quay được trừ trước, nếu có)",
            inline=False,
        )
        _block = self.roll_block_reason(user_id, banner_key)
        if _block:
            embed.add_field(name="🚫 Không thể roll", value=_block, inline=False)
        embed.set_footer(text="Dùng menu bên dưới để đổi Banner · /gacha_rates để xem tỉ lệ chi tiết")
        return embed

    # ---------------------------------------------------------------
    # Xử lý nút bấm — gọi từ GachaView
    # ---------------------------------------------------------------
    async def handle_roll(self, interaction: discord.Interaction, view: GachaView, count: int):
        user_id = interaction.user.id
        banner = view.banner
        reason = self.roll_block_reason(user_id, view.banner_key)
        if reason:
            await interaction.response.send_message(reason, ephemeral=True)
            return
        view.pause_rotation()   # đang roll: không cho vòng xoay ghi đè embed
        tickets_used, idea_cost = self.pull_cost_preview(user_id, banner, count)

        if not has_enough(self.bot, user_id, "idea", idea_cost):
            balance = get_balance(self.bot, user_id, "idea")
            await interaction.response.send_message(
                f"❌ Không đủ {EMOJI_LUNACY} Lunacy! Cần thêm **{idea_cost - balance:,}** nữa "
                f"(sau khi đã tự động dùng {tickets_used} {EMOJI_TICKET} Vé Quay đang có).",
                ephemeral=True,
            )
            return

        # ⚠️ FIX (cùng lỗi 404 "Unknown interaction" như reveal_button — VD event loop bận
        # >3s TRƯỚC KHI callback này kịp chạy tới đây, Discord tự huỷ token). Bắt lỗi và
        # THOÁT NGAY, KHÔNG charge_pulls()/roll gì cả — vì chưa trừ tiền/roll gì nên
        # không có gì cần hoàn lại, người chơi chỉ cần bấm lại nút là được, an toàn hơn
        # là cố roll xong mà không có cách nào báo kết quả cho họ.
        try:
            await interaction.response.defer()
        except discord.NotFound:
            return
        self.charge_pulls(user_id, tickets_used, idea_cost)

        state = self.get_gacha_state(user_id, view.banner_key)
        if count == 1:
            result = roll_once(state, banner)
            reward_line = self.apply_roll_reward(user_id, result)
            view.refresh_spark_button()
            embed = view.build_embed()
            image_file = _resolve_embed_image(embed, pick_x1_result_image(result["rarity"], result.get("id_key")))
            embed.add_field(name="🎁 Kết Quả", value=reward_line, inline=False)
            # defer() đã thành công ở trên -> token còn sống ÍT NHẤT 15 phút cho
            # edit_original_response(), nên NotFound ở đây gần như không xảy ra — vẫn bọc
            # cho nhất quán/an toàn, rơi về sửa thẳng view.message nếu có gì bất thường.
            await _safe_edit_via(
                interaction, view.message, embed=embed, view=view,
                attachments=[image_file] if image_file else [],
            )
            return

        results = roll_multi(state, banner, count)
        reward_lines = [self.apply_roll_reward(user_id, r) for r in results]
        view.refresh_spark_button()

        view.resume_rotation()   # x10: kết quả nằm ở message riêng (reveal) -> bảng chính xoay tiếp được
        await _safe_edit_via(interaction, view.message, embed=view.build_embed(), view=view)

        placeholder_embed = discord.Embed(
            title="🎰 Kết Quả Roll x10",
            description="Bấm **🎁 Xem Kết Quả** để mở 10 lượt Faust vừa quay!",
            color=COLOR_GACHA,
        )
        placeholder_file = _resolve_embed_image(placeholder_embed, X10_CLICK1_PLACEHOLDER)
        reveal_view = GachaX10RevealView(interaction.user, results, reward_lines)
        # followup.send() TẠO message MỚI (khác edit_original_response() sửa message có
        # sẵn) — nếu token đã chết KHÔNG có message nào để "sửa thẳng" thay thế, nhưng
        # vẫn có thể gửi 1 message mới qua kênh (interaction.channel không cần token, chỉ
        # cần quyền Send Messages của bot) để người chơi không mất trắng kết quả đã roll.
        try:
            reveal_msg = await interaction.followup.send(
                embed=placeholder_embed, view=reveal_view,
                file=placeholder_file if placeholder_file else discord.utils.MISSING,
            )
        except discord.NotFound:
            channel = interaction.channel
            reveal_msg = await channel.send(
                embed=placeholder_embed, view=reveal_view,
                file=placeholder_file if placeholder_file else discord.utils.MISSING,
            ) if channel is not None else None
        reveal_view.message = reveal_msg

    async def handle_spark(self, interaction: discord.Interaction, view: GachaView):
        user_id = interaction.user.id
        banner = view.banner
        reason = self.roll_block_reason(user_id, view.banner_key)
        if reason:
            await interaction.response.send_message(reason, ephemeral=True)
            return
        view.pause_rotation()   # Spark hiện kết quả ngay trên embed chính
        state = self.get_gacha_state(user_id, view.banner_key)

        if not can_spark(state, banner):
            await interaction.response.send_message(
                f"❌ Chưa đủ điều kiện Spark! Tiến độ hiện tại: {spark_display(state)}.",
                ephemeral=True,
            )
            return

        consume_spark(state)
        rate_up_pool = banner.get("rate_up") or []
        id_key = rate_up_pool[0] if rate_up_pool else None
        result = {"rarity": "gold", "id_key": id_key, "is_rate_up": True}
        reward_line = self.apply_roll_reward(user_id, result)

        view.refresh_spark_button()
        embed = view.build_embed()
        embed.add_field(name="✨ Spark", value=reward_line, inline=False)
        # ⚠️ FIX — response.edit_message() là lần ACK ĐẦU TIÊN (giống defer() ở
        # handle_roll/reveal_button), cũng có thể dính NotFound nếu token chết trước khi
        # tới đây. Khác 2 chỗ kia: consume_spark()/apply_roll_reward() đã CHẠY XONG (đã
        # trừ Spark + cấp thưởng) TRƯỚC dòng này, nên KHÔNG thể chỉ "return" im lặng như
        # handle_roll (sẽ mất tích phần thưởng đã cấp khỏi mắt người chơi) — phải rơi về
        # sửa thẳng view.message để họ vẫn thấy kết quả.
        try:
            await interaction.response.edit_message(embed=embed, view=view)
        except discord.NotFound:
            if view.message is not None:
                try:
                    await view.message.edit(embed=embed, view=view)
                except discord.HTTPException:
                    pass

    # ---------------------------------------------------------------
    # Lệnh
    # ---------------------------------------------------------------
    @commands.hybrid_command(name="balance", description="Xem nhanh số dư Lunacy / Vé Quay / EnkE")
    async def balance(self, ctx: commands.Context):
        embed = discord.Embed(
            title=f"💰 Ví Của {ctx.author.display_name}",
            description=self.wallet_display(ctx.author.id),
            color=COLOR_EQUIP,
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="shards", description="Xem Mảnh Vỡ hiện có theo từng Sinner")
    async def shards(self, ctx: commands.Context):
        lines = [
            f"{EMOJI_SHARD} **{sinner_display_name(key)}** — "
            f"{get_shard_balance(self.bot, ctx.author.id, key)}/{MAX_SHARD_PER_SINNER}"
            for key in ALL_SINNERS
        ]
        embed = discord.Embed(
            title=f"🧩 Mảnh Vỡ Bản Ngã — {ctx.author.display_name}",
            description="\n".join(lines),
            color=COLOR_GACHA,
        )
        embed.set_footer(text=f"1 Mảnh Vỡ = {LUNACY_PER_SHARD} Lunacy · Dùng /shard_exchange để đổi")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="shard_exchange", description="Đổi Mảnh Vỡ của 1 Sinner lấy Lunacy")
    @app_commands.describe(sinner="Sinner muốn đổi Mảnh Vỡ", so_luong="Số lượng Mảnh Vỡ muốn đổi")
    @app_commands.choices(sinner=SINNER_CHOICES)
    async def shard_exchange(self, ctx: commands.Context, sinner: str, so_luong: int):
        if so_luong <= 0:
            await ctx.send("❌ Số lượng phải lớn hơn 0!", ephemeral=True)
            return

        ok = exchange_shard_for_lunacy(self.bot, ctx.author.id, sinner, so_luong)
        if not ok:
            have = get_shard_balance(self.bot, ctx.author.id, sinner)
            await ctx.send(
                f"❌ Không đủ Mảnh Vỡ **{sinner_display_name(sinner)}**! Hiện có: {have}.",
                ephemeral=True,
            )
            return

        gained = so_luong * LUNACY_PER_SHARD
        await ctx.send(
            f"✅ Đã đổi **{so_luong}** {EMOJI_SHARD} Mảnh Vỡ {sinner_display_name(sinner)} "
            f"lấy **{gained}** {EMOJI_LUNACY} Lunacy!"
        )

    @commands.hybrid_command(name="gacha", description="Mở bảng điều khiển Gacha Faust System")
    async def gacha(self, ctx: commands.Context):
        default_key = get_banner_keys()[0]
        view = GachaView(self, ctx.author, default_key)
        embed = view.build_embed()
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg
        view.start_rotation()
        self._live_gacha.add(view)

    async def refresh_live_gacha(self) -> int:
        """Cập nhật mọi bảng /gacha đang mở sau khi Owner khoá/mở/đổi thời hạn banner (!banneradmin): dựng lại menu banner,
        banner đang xem mà bị khoá/hết hạn thì nhảy sang banner đầu danh sách. Bảng đang hiện KẾT QUẢ roll chỉ đổi menu, giữ nguyên embed."""
        n = 0
        for view in list(self._live_gacha):
            if view.is_finished() or view.message is None:
                continue
            keys = get_banner_keys()
            if not keys:
                continue
            try:
                moved = view.banner_key not in keys
                if moved:
                    view.banner_key, view.frame_index = keys[0], 0
                    view.resume_rotation()
                for child in list(view.children):
                    if isinstance(child, GachaBannerSelect):
                        view.remove_item(child)
                view.add_item(GachaBannerSelect(view.banner_key))
                view.refresh_spark_button()
                if moved or view.rotating:
                    await view.message.edit(embed=view.build_embed(), view=view)
                else:
                    await view.message.edit(view=view)
                n += 1
            except discord.HTTPException:
                continue
        return n

    @commands.Cog.listener()
    async def on_banner_changed(self, *_args):
        await self.refresh_live_gacha()

    @commands.command(name="banner", aliases=["banners"], help="Xem các banner Rate-Up đang mở, ảnh tự xoay như /gacha. `!banner book` = lật từng trang")
    async def banner(self, ctx: commands.Context, mode: str = ""):
        # Bỏ Standard (banner thường trực, không có Rate-Up) — chỉ hiện banner Rate-Up đang mở.
        keys = [k for k in get_banner_keys() if BANNERS[k].get("rate_up")]
        if not keys:
            return await ctx.send("Hiện không có banner Rate-Up nào đang mở. (Standard luôn mở — dùng `/gacha` để quay.)")

        def info_embed(key: str, i: int, with_image: bool) -> discord.Embed:
            b = BANNERS[key]
            rate_up = b.get("rate_up") or []
            up_line = ", ".join(f"**{_identity_name(k)}**" for k in rate_up) if rate_up else "Không có Rate-Up"
            embed = discord.Embed(title=f"🎰 {b['title']}", description=b["description"], color=COLOR_GACHA)
            if with_image:
                frames = get_banner_showcase(key)
                img = (frames[0] if frames else None) or b.get("banner_image")
                if img:
                    embed.set_image(url=img)
            embed.add_field(name="🌟 Rate-Up", value=up_line, inline=True)
            embed.add_field(name="💸 Giá / Lượt", value=f"{b['cost_per_pull']} {EMOJI_LUNACY}", inline=True)
            embed.add_field(name="⏰ Thời Gian", value=get_banner_time_text(key), inline=False)
            embed.set_footer(text=f"Banner {i}/{len(keys)}")
            return embed

        if mode.lower() in ("book", "sach", "sách", "trang", "page"):
            pages = [info_embed(k, i, True) for i, k in enumerate(keys, start=1)]
            pages[-1].set_footer(text=pages[-1].footer.text + " · /gacha để quay · /gacha_rates xem tỉ lệ")
            view = BannerBookView(ctx.author.id, pages)
            view.message = await ctx.send(embed=pages[0], view=view)
            return

        # Mặc định: mỗi banner 1 tin riêng, ảnh TỰ XOAY như /gacha (mỗi GACHA_ROTATE_SECONDS giây,
        # đúng thứ tự trong showcase_images, hết thì quay lại ảnh đầu).
        def frame_embed(key: str, i: int, frame: str | None) -> discord.Embed:
            embed = info_embed(key, i, False)
            if frame:
                embed.set_image(url=frame)
            if i == len(keys):
                embed.set_footer(text=embed.footer.text + " · /gacha để quay · /gacha_rates xem tỉ lệ · !banner book để lật trang")
            return embed

        for i, key in enumerate(keys, start=1):
            frames = get_banner_showcase(key) or [b for b in [BANNERS[key].get("banner_image")] if b]
            msg = await ctx.send(embed=frame_embed(key, i, frames[0] if frames else None))
            if len(frames) > 1:
                task = asyncio.create_task(self._rotate_banner_msg(msg, key, i, frames, frame_embed))
                self._banner_tasks.add(task)
                task.add_done_callback(self._banner_tasks.discard)

    async def _rotate_banner_msg(self, msg: discord.Message, key: str, i: int, frames: list[str], frame_embed) -> None:
        """Xoay ảnh cho 1 tin !banner. Dừng khi tin bị xoá / lỗi mạng / hết BANNER_CMD_ROTATE_TOTAL giây."""
        idx = 0
        try:
            for _ in range(BANNER_CMD_ROTATE_TOTAL // GACHA_ROTATE_SECONDS):
                await asyncio.sleep(GACHA_ROTATE_SECONDS)
                idx = (idx + 1) % len(frames)
                await msg.edit(embed=frame_embed(key, i, frames[idx]))
        except asyncio.CancelledError:
            raise
        except Exception:
            return

    @commands.hybrid_command(name="gacha_rates", description="Xem chi tiết tỉ lệ cơ bản của banner Gacha")
    @app_commands.describe(banner="Bỏ trống để xem tất cả banner")
    @app_commands.choices(banner=BANNER_CHOICES)
    async def gacha_rates(self, ctx: commands.Context, banner: str = None):
        keys = [banner] if banner else get_banner_keys()
        embed = discord.Embed(title="📊 Tỉ Lệ Cơ Bản — Faust System", color=COLOR_GACHA)
        for key in keys:
            b = BANNERS[key]
            rows = sorted(rate_breakdown(b), key=lambda r: -r["rate_percent"])
            lines = [
                f"{EMOJI_GOLD if row['rarity'] == 'gold' else EMOJI_PURPLE} "
                f"{_identity_name(row['id_key'])}"
                f"{' 🌟 RATE-UP' if row['is_rate_up'] else ''} — {row['rate_percent']:.3f}%"
                for row in rows
            ]
            add_field_chunked(embed, b["title"], "\n".join(lines) or "—", inline=False)
        embed.set_footer(text="Tỉ lệ CƠ BẢN (chưa tính Soft Pity từ lượt 50 trở đi)")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="gacha_spark", description="Đổi thẳng lấy id Rate-Up nếu đã đủ Spark, MIỄN PHÍ")
    @app_commands.describe(banner="Banner muốn đổi Spark")
    @app_commands.choices(banner=RATEUP_BANNER_CHOICES)
    async def gacha_spark(self, ctx: commands.Context, banner: str):
        b = BANNERS[banner]
        state = self.get_gacha_state(ctx.author.id, banner)

        if not can_spark(state, b):
            await ctx.send(
                f"❌ Chưa đủ điều kiện Spark cho **{b['title']}**! Tiến độ hiện tại: {spark_display(state)}.",
                ephemeral=True,
            )
            return

        consume_spark(state)
        rate_up_pool = b.get("rate_up") or []
        id_key = rate_up_pool[0] if rate_up_pool else None
        result = {"rarity": "gold", "id_key": id_key, "is_rate_up": True}
        reward_line = self.apply_roll_reward(ctx.author.id, result)

        embed = discord.Embed(title=f"✨ Spark — {b['title']}", description=reward_line, color=COLOR_GACHA)
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # Lệnh Admin — cộng/trừ thủ công (xem config.py::COST_PER_LUNACY, quy đổi ₡
    # UnbelievaBoat <-> Lunacy KHÔNG tự động, Admin luôn phải tự tay đối chiếu số dư ₡
    # qua `/bal` bên UnbelievaBoat rồi mới cộng Lunacy ở đây — 2 bot không kết nối trực
    # tiếp, xem docstring COST_PER_LUNACY ở config.py).
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="give_lunacy",
        description="[ADMIN] Cộng (hoặc trừ, dùng số âm) Lunacy cho 1 người chơi.",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        nguoi_choi="Người nhận/bị trừ Lunacy",
        so_luong="Số Lunacy muốn cộng — dùng số ÂM để trừ ngược lại (VD -100)",
    )
    async def give_lunacy(self, ctx: commands.Context, nguoi_choi: discord.Member, so_luong: int):
        if so_luong == 0:
            await ctx.send("❌ Số lượng phải khác 0!", ephemeral=True)
            return

        add_currency(self.bot, nguoi_choi.id, "idea", so_luong)
        new_balance = get_balance(self.bot, nguoi_choi.id, "idea")
        save_state(self.bot)

        verb = "Cộng" if so_luong > 0 else "Trừ"
        embed = discord.Embed(
            title=f"💠 [ADMIN] {verb} Lunacy",
            description=(
                f"Đã **{verb.lower()}** **{abs(so_luong):,}** {EMOJI_LUNACY} Lunacy "
                f"cho {nguoi_choi.mention}.\n"
                f"Số dư hiện tại: **{new_balance:,}** {EMOJI_LUNACY}."
            ),
            color=COLOR_GACHA,
        )
        embed.set_footer(text=f"Thực hiện bởi {ctx.author.display_name}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="give_ticket",
        description="[ADMIN] Cộng (hoặc trừ, dùng số âm) Vé Quay cho 1 người chơi.",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        nguoi_choi="Người nhận/bị trừ Vé Quay",
        so_luong="Số Vé Quay muốn cộng — dùng số ÂM để trừ ngược lại (VD -1)",
    )
    async def give_ticket(self, ctx: commands.Context, nguoi_choi: discord.Member, so_luong: int):
        if so_luong == 0:
            await ctx.send("❌ Số lượng phải khác 0!", ephemeral=True)
            return

        add_currency(self.bot, nguoi_choi.id, "ticket", so_luong)
        new_balance = get_balance(self.bot, nguoi_choi.id, "ticket")
        save_state(self.bot)

        verb = "Cộng" if so_luong > 0 else "Trừ"
        embed = discord.Embed(
            title=f"🎫 [ADMIN] {verb} Vé Quay",
            description=(
                f"Đã **{verb.lower()}** **{abs(so_luong)}** {EMOJI_TICKET} Vé Quay "
                f"cho {nguoi_choi.mention}.\n"
                f"Số dư hiện tại: **{new_balance}** {EMOJI_TICKET}."
            ),
            color=COLOR_GACHA,
        )
        embed.set_footer(text=f"Thực hiện bởi {ctx.author.display_name}")
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(EconomyCog(bot))