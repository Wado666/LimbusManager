"""cogs/help.py

Lệnh `/help_skills` — TRƯỚC ĐÂY tên là `/help` (đã đổi tên trong bản cập nhật thêm
`cogs/guide.py`, để `/guide` giữ đúng vai trò "cẩm nang tổng hợp" và lệnh này chỉ còn lo
đúng phần tra cứu SÂU: chi tiết Skill/Coin Type/Damage Type của TỪNG Id. main.py không
còn nạp Cog này dưới quyền `/help` mặc định nữa — `/guide` mục "🪪 Id & Kỹ Năng" dẫn
thẳng người chơi qua đây.

===================================================================
⚠️ BẢN VÁ NÀY — CHUYỂN SANG DẠNG NHIỀU TRANG (PHÂN TRANG), KHÔNG CÒN 1 EMBED KHỔNG LỒ:
===================================================================
Bản trước nhồi TOÀN BỘ (6 field tổng quan + N field/Id, mỗi Id có thể 1-9 Skill kèm
Hardblood/Bloodied Hand/Manifest/Corrosion/Ryōshū/Mortenax passive text) vào ĐÚNG 1
embed duy nhất. Điều này gây ra 2 lỗi THẬT (không phải lý thuyết):

    1. Field "🪙 Phân Loại Kỹ Năng (Coin Type)" dùng thẳng `embed.add_field()` (KHÔNG
       qua `add_field_chunked()`) — riêng phần text TĨNH của field này đã dài hơn 1024
       ký tự (giới hạn CỨNG của Discord cho 1 field), CHƯA kể badge nối thêm sau ->
       lệnh FAIL 100% mỗi lần gọi (HTTPException 50035).
    2. Dù (1) được vá bằng `add_field_chunked()`, tổng số field TOÀN BỘ embed (6 field
       tổng quan + field/Id, có Id chunk ra 2-3 field vì Skill list dài) cũng dễ chạm/
       vượt trần CỨNG 25 field/embed VÀ 6000 ký tự/embed của Discord — 2 giới hạn mà
       `add_field_chunked()` (chỉ lo đúng 1024/field) KHÔNG hề kiểm tra.

Cách sửa: tách thành NHIỀU EMBED (mỗi embed 1 "trang"), giống đúng tinh thần
`cogs/guide.py`/`cogs/start.py` (build_page_embed / GuideView) — mỗi trang lo ĐÚNG
1 nhóm nội dung nhỏ, không bao giờ chạm 2 giới hạn trên dù thêm bao nhiêu Id mới:

    Trang 1-3  : nội dung tổng quan (Id/PvP/Dungeon, Ô Hành Động + Coin Type, Gacha).
    Trang 4+   : ĐÚNG 1 Id/trang (dùng lại HỆT logic build skill_text/Hardblood/
                 Bloodied Hand/Manifest/Corrosion/Ryōshū/Mortenax của bản cũ — chỉ khác
                 chỗ chứa: 1 embed riêng thay vì 1 field trong embed chung).

Điều hướng bằng View (HelpPaginatorView bên dưới):
    - Nút "◀ Trước" / "Tiếp ▶" — lật tuần tự qua từng trang.
    - Select Menu — nhảy thẳng tới 1 Id bất kỳ (hoặc về trang Tổng Quan), không cần
      bấm Tiếp nhiều lần nếu danh sách Id dài. Discord giới hạn 25 option/Select —
      IDENTITY_DB hiện có ít hơn 25 Id nên đủ dùng; nếu sau này vượt mốc 24 Id (chừa 1
      cho "📋 Tổng Quan"), cần tách thêm Select thứ 2 — CHƯA cần thiết ở quy mô hiện tại.
    - Timeout 300s (giống GuideView) — hết giờ tự khoá hết nút, không lỗi khi bấm tiếp.
"""
import discord
from discord.ext import commands

from config import COLOR_EQUIP
from data.identities import IDENTITY_DB
from data.egos import EGO_DB
from core.models import (
    has_hardblood, get_hardblood_config, has_bloodied_hand, get_bloodied_hand_config,
    has_ryoshu_kit, get_ryoshu_passive_text,
)
from core import mortenax
from core.ui_helpers import add_field_chunked
from core.coin_types import coin_badge, coin_types_badge
from core.damage_types import damage_badge, normalize_damage_type, DAMAGE_SLASH

COMMAND_PREFIX_DISPLAY = "!"

# Discord: tối đa 25 option/Select — trừ 1 cho "📋 Tổng Quan" -> tối đa 24 Id/Select
# trước khi cần tách thêm Select thứ 2 (CHƯA cần thiết ở quy mô hiện tại, xem docstring).
MAX_SELECT_IDENTITY_OPTIONS = 24


# =====================================================================
# XÂY DỰNG TỪNG TRANG — mỗi hàm trả về 1 discord.Embed HOÀN CHỈNH, KHÔNG phụ thuộc
# hàm khác — an toàn giữ riêng biệt dưới trần 25 field/6000 ký tự của Discord.
# =====================================================================
def _build_overview_page_1() -> discord.Embed:
    embed = discord.Embed(
        title="📖 LIMBUS SYSTEM — Tổng Quan (1/3)",
        description="Dùng dạng `!lệnh` hoặc `/lệnh` (Slash được khuyến khích để ẩn thông tin khỏi đối thủ).",
        color=COLOR_EQUIP,
    )
    embed.add_field(
        name="🪪 Id",
        value="`equip <tên>` — Trang bị một Id để chiến đấu",
        inline=False,
    )
    embed.add_field(
        name="⚔️ Chiến Đấu (PvP 1vs1)",
        value=(
            "`fight @đối_thủ` — Thách đấu 1vs1\n"
            "`attack` — Roll sát thương tấn công\n"
            "`block` — Roll phòng thủ (chỉ đỡ Skill, KHÔNG chặn Attack cơ bản)\n"
            "`evade` — 50% cơ hội né đòn hoàn toàn\n"
            "`skill <tên/số>` — Dùng Skill trong danh sách Id đang trang bị. VD: `skill 1` hoặc `skill Rupturing Talisman`.\n"
            "*(Trong PvP không cần chọn mục tiêu vì chỉ có 1 đối thủ duy nhất.)*\n"
            "`awaken` — *(Sancho)* Kích hoạt Manifest E.G.O (5 lượt, tốn 30% Max HP) — counter tự động mọi đòn tấn công\n"
            "`focus` — *(Sancho)* Đòn Tụ Lực: sát thương cố định = ATK tối đa\n"
            "`result` — Xem kết quả lượt đấu\n"
            "`surrender` — Đầu hàng, thoát trận và tự động xử thua"
        ),
        inline=False,
    )
    embed.add_field(
        name="🗝️ Chiến Đấu (Dungeon / PvE — nhiều quái)",
        value=(
            "Trong Hầm Ngục, các lệnh `attack`, `skill`, `clash`, `focus` cần thêm **số thứ tự Quái** ở cuối "
            "(mặc định = Quái 1 nếu bỏ trống):\n"
            "`skill <tên/số> <số_quái>` — VD: `skill 1 2` = dùng Skill số 1, nhắm Quái số 2.\n"
            "*(Dùng Slash `/skill` sẽ tiện hơn vì có ô nhập riêng cho tên Skill và số Quái. Nếu dùng lệnh `!` với tên Skill nhiều từ, nhớ để trong ngoặc kép: `!skill \"Let All Blossom Free\" 2`.)*\n"
            "Xem `/guide_dungeon` để biết chi tiết đầy đủ cơ chế Hầm Ngục.\n\n"
            "🎁 **Thưởng:** Vượt qua 1 Tầng bất kỳ = +250 Lunacy (tối đa 3 lần/tuần/người). "
            "Hạ gục Boss Dungeon (Tầng chia hết 5) = cả tổ đội nhận 3-5 Vé Quay."
        ),
        inline=False,
    )
    return embed


def _build_overview_page_2() -> discord.Embed:
    embed = discord.Embed(
        title="📖 LIMBUS SYSTEM — Tổng Quan (2/3)",
        color=COLOR_EQUIP,
    )
    embed.add_field(
        name="🎰 Ô Hành Động (Action Slots)",
        value=(
            "Mỗi Turn, bạn (hoặc cả team) được cấp 1 số **Ô Hành Động** — mỗi lần gõ `attack`, "
            "`skill`, `clash`, `focus`, `block`, `evade`, `ego` hay `awaken` tốn đúng 1 Ô. Còn Ô là "
            "đánh tiếp được ngay, không cần đợi `result`; hết Ô của Turn mới cần `result` để sang Turn kế.\n"
            "Ô tăng dần theo cấp số cộng mỗi Turn (Turn 1 = 1 Ô/người, Turn 2+ ngẫu nhiên +1 Ô cho 1 "
            "người còn sống trong team), cộng dồn tới trần **12 Ô**/team. Áp dụng cho cả PvP, World "
            "Corrosion Battle lẫn Dungeon — riêng Quái/AI vẫn đánh đúng 1 lần/Turn.\n"
            "Xem `/guide_dungeon` mục **2️⃣🔸** để biết chi tiết đầy đủ."
        ),
        inline=False,
    )
    # ⚠️ Field này TỪNG vượt 1024 ký tự khi dùng embed.add_field() thẳng (lỗi gốc đã vá)
    # — giờ qua add_field_chunked() để KHÔNG BAO GIỜ crash nữa dù nội dung dài thêm.
    coin_type_text = (
        "Mỗi Skill có 1 hoặc nhiều Dice (Coin) — MỖI Coin mang 1 trong 6 Loại Xu "
        "bên dưới ĐỘC LẬP với nhau (1 Skill nhiều Dice có thể trộn nhiều Loại Xu "
        "khác nhau cùng lúc). Coin nào không ghi riêng nghĩa là Normal Coin (không "
        "hiệu ứng đặc biệt). Nhãn Loại Xu (nếu khác Normal) sẽ hiện ngay sau tên "
        "từng Skill ở trang chi tiết của từng Id — gộp + đếm số lượng nếu Skill mang "
        "nhiều Coin cùng loại đặc biệt.\n"
        f"{coin_badge('normal')} — Không có hiệu ứng gì đặc biệt.\n"
        f"{coin_badge('unbreakable')} — Thua Clash vẫn thi triển đòn, nhưng MỖI Coin Unbreakable trong Skill chỉ còn đóng góp đúng 1 sát thương (Power ép về 1).\n"
        f"{coin_badge('counter')} — Dùng đúng lúc đối thủ tung Skill sẽ huỷ đòn của họ (trừ khi Skill đó có ÍT NHẤT 1 Coin Unbreakable) và phản sát thương.\n"
        f"{coin_badge('follow_up')} — Chỉ dùng được khi đang có hiệu ứng [Follow-Up] — thường rất mạnh.\n"
        f"{coin_badge('lucky')} — MỖI Coin Lucky trong Skill tự roll ĐỘC LẬP 5% cơ hội, mỗi lần trúng nhân dồn thêm x5 sát thương.\n"
        f"{coin_badge('aoe')} — Unclashable, không thể tham gia Clash, nhắm trúng toàn bộ mục tiêu (Dungeon)."
    )
    add_field_chunked(embed, "🪙 Phân Loại Kỹ Năng (Coin Type)", coin_type_text)
    return embed


def _build_overview_page_3() -> discord.Embed:
    embed = discord.Embed(
        title="📖 LIMBUS SYSTEM — Tổng Quan (3/3)",
        color=COLOR_EQUIP,
    )
    embed.add_field(
        name="🎰 Faust System (Gacha)",
        value=(
            "`gacha` — Mở bảng điều khiển Gacha: chọn Banner, Roll x1/x10, Spark.\n"
            "`gacha_rates [banner]` — Xem chi tiết tỉ lệ cơ bản (bỏ trống để xem tất cả banner).\n"
            "`gacha_spark <banner>` — Đổi thẳng lấy id Rate-Up nếu đã tích đủ 200 lượt Spark, MIỄN PHÍ.\n"
            "`shards` — Xem Mảnh Vỡ hiện có theo từng Sinner.\n"
            "`shard_exchange <sinner> <số_lượng>` — Đổi Mảnh Vỡ lấy Lunacy (1 Mảnh Vỡ = 10 Lunacy).\n"
            "`balance` — Xem nhanh số dư Lunacy / Vé Quay / EnkE (EnkE chỉ hiện nếu > 0).\n"
            "*(Vé Quay luôn được trừ TRƯỚC Lunacy khi roll. Vé Quay nhận qua sự kiện hoặc hạ Boss Dungeon.)*"
        ),
        inline=False,
    )
    embed.set_footer(text="💡 Slash command giúp giữ bí mật sát thương/phòng thủ với đối thủ! Dùng Select bên dưới để nhảy thẳng tới 1 Id.")
    return embed


def _skill_line(i: int, sk) -> str:
    line = f"　`{i+1}.` **{sk.name}** — {sk.dice} Dice, {sk.dmg_min}-{sk.dmg_max} DMG, {sk.cooldown} CD"
    # ⚔️ Damage Type (Slash/Pierce/Blunt) — LUÔN hiện (khác Coin Type, mọi Skill
    # thật đều mang đúng 1 loại sát thương, không có khái niệm "Normal" để ẩn đi).
    dt = normalize_damage_type(getattr(sk, "damage_type", DAMAGE_SLASH))
    line += f" · {damage_badge(dt)}"
    # 🪙 Coin Type — per-Dice (list), coin_types_badge() tự bỏ qua hoàn toàn nếu MỌI
    # Coin đều Normal, và tự gộp + đếm số lượng nếu Skill trộn nhiều Coin đặc biệt.
    coin_types = getattr(sk, "coin_types", None) or []
    if any(ct != "normal" for ct in coin_types):
        line += f" · {coin_types_badge(coin_types)}"
    return line


def _build_identity_page(key: str, identity) -> discord.Embed:
    """1 embed RIÊNG cho ĐÚNG 1 Id — giữ nguyên hệt logic nội dung của bản cũ (chỉ khác
    chỗ chứa: embed riêng thay vì 1 field trong 1 embed chung khổng lồ), nên vẫn an
    toàn dưới trần 25 field/embed dù Id đó có nhiều Skill + nhiều passive text."""
    embed = discord.Embed(title=f"🪪 {identity.name}", color=COLOR_EQUIP)
    image_url = getattr(identity, "image_url", None)
    if image_url:
        embed.set_thumbnail(url=image_url)

    if identity.skill_list:
        skill_text = "\n".join(
            _skill_line(i, sk) for i, sk in enumerate(identity.skill_list)
        )
    else:
        skill_text = "　_Chưa có Skill nào._"

    if has_hardblood(key):
        hb = get_hardblood_config(key)
        variants = hb.get("variants", {})
        variant_lines = "\n".join(
            f"　　↳ Bậc 2 (Stack ≥{hb.get('tier2_threshold', 10)}): **{v['name']}** (+{v['dmg_bonus_tier2']} dmg) "
            f"| Bậc 3 (Stack ≥{hb.get('tier3_threshold', 20)}): +{v['dmg_bonus_tier3']} dmg"
            for base_name, v in variants.items()
            for _ in [None] if base_name in {sk.name for sk in identity.skill_list}
        )
        skill_text += (
            f"\n　🩸 **Nội Tại: Hardblood** *(tự động, KHÔNG cần lệnh riêng, không tốn HP)* — "
            f"Stack 0-{hb.get('max_stack', 30)}, tăng {hb.get('gain_per_action', 5)} mỗi khi ra đòn "
            f"(attack/clash/skill/focus/ego), tự tụt {hb.get('decay_per_turn', 3)}/lượt nếu không hành động. "
            f"Đủ Stack sẽ tự nâng cấp Skill đang dùng:\n{variant_lines}"
        )

    if has_bloodied_hand(key):
        bh = get_bloodied_hand_config(key)
        skill_text += (
            f"\n　🩸 **Nội Tại: Bloodied Hand (Ngưỡng Máu)** *(tự động, KHÔNG cần lệnh riêng)* — "
            f"HP ≤{bh.get('tier2_hp_percent', 50)}% chuyển **{bh.get('tier2_name', 'Bloodied Hand II')}** "
            f"(+{bh.get('tier2_dmg_bonus', 0)} dmg Skill) | HP ≤{bh.get('tier3_hp_percent', 20)}% chuyển "
            f"**{bh.get('tier3_name', 'Bloodied Hand III')}** (+{bh.get('tier3_dmg_bonus', 0)} dmg Skill, Skill "
            f"trúng đích gây thêm Rách Da + Chảy Máu). Tự đảo ngược nếu hồi máu lên lại ngưỡng cao hơn — "
            f"dùng `/id` để xem trạng thái biến đổi hiện tại."
        )

    m_skill = EGO_DB.get(key, {}).get("manifest_skill")
    if m_skill:
        skill_text += (
            f"\n　🔓 **{m_skill['name']}** *(chỉ dùng khi `/awaken`)* — "
            f"{m_skill['dice']} Dice, {m_skill['dmg_min']}-{m_skill['dmg_max']} DMG, {m_skill['cooldown']} CD"
        )

    c_skill = EGO_DB.get(key, {}).get("corrosion_skill")
    if c_skill:
        skill_text += (
            f"\n　☣️ **{c_skill['name']}** *(THAY THẾ toàn bộ Skill khi Ăn Mòn — dùng qua `/skill`, "
            f"KHÔNG THỂ dùng lại `/ego`)* — {c_skill['dice']} Dice, {c_skill['dmg_min']}-{c_skill['dmg_max']} DMG "
            f"(+ Bỏng/Wrath Resonance)"
        )

    if has_ryoshu_kit(key):
        skill_text += f"\n　🕸️ **Nội Tại — Ryōshū:**\n　{get_ryoshu_passive_text(key)}"

    if key == mortenax.MORTENAX_KEY:
        skill_text += f"\n　🩸🔥 **Nội Tại — Mortenax Blade:**\n　{mortenax.static_help_text()}"

    add_field_chunked(embed, "📜 Skill & Nội Tại", skill_text)
    return embed


def build_help_pages() -> list[tuple[str, discord.Embed]]:
    """Trả về list[(select_label, embed)] — 3 trang tổng quan đầu tiên, kế tiếp ĐÚNG
    1 trang/Id (thứ tự y hệt IDENTITY_DB, tự cập nhật khi thêm Id mới)."""
    pages: list[tuple[str, discord.Embed]] = [
        ("📋 Tổng Quan (1/3)", _build_overview_page_1()),
        ("📋 Tổng Quan (2/3)", _build_overview_page_2()),
        ("📋 Tổng Quan (3/3)", _build_overview_page_3()),
    ]
    for key, identity in IDENTITY_DB.items():
        pages.append((identity.name, _build_identity_page(key, identity)))
    return pages


# =====================================================================
# VIEW — điều hướng Prev/Next + Select nhảy thẳng
# =====================================================================
class HelpPaginatorView(discord.ui.View):
    def __init__(self, author: discord.abc.User, pages: list[tuple[str, discord.Embed]]):
        super().__init__(timeout=300)
        self.author = author
        self.pages = pages
        self.index = 0
        self.message: discord.Message | None = None

        self.prev_button = discord.ui.Button(label="◀ Trước", style=discord.ButtonStyle.secondary, row=0)
        self.prev_button.callback = self.on_prev
        self.next_button = discord.ui.Button(label="Tiếp ▶", style=discord.ButtonStyle.secondary, row=0)
        self.next_button.callback = self.on_next
        self.add_item(self.prev_button)
        self.add_item(self.next_button)

        # Select nhảy thẳng — trang 0 = "📋 Tổng Quan" gộp chung (nhảy tới trang 0),
        # phần còn lại là từng Id riêng. Giới hạn 25 option/Select của Discord ->
        # chỉ liệt Id đầu tiên nếu danh sách vượt MAX_SELECT_IDENTITY_OPTIONS (xem
        # docstring đầu file — CHƯA cần thiết ở quy mô hiện tại, chỉ để an toàn).
        options = [discord.SelectOption(label="📋 Tổng Quan", value="0", description="Lệnh chung, Coin Type, Gacha...")]
        identity_pages = pages[3:]
        for offset, (label, _embed) in enumerate(identity_pages[:MAX_SELECT_IDENTITY_OPTIONS]):
            page_index = offset + 3
            options.append(discord.SelectOption(label=label[:100], value=str(page_index)))

        self.select = discord.ui.Select(placeholder="🔎 Nhảy thẳng tới 1 Id...", options=options, row=1)
        self.select.callback = self.on_select
        self.add_item(self.select)

        self._refresh_buttons()

    def _refresh_buttons(self):
        self.prev_button.disabled = self.index == 0
        self.next_button.disabled = self.index == len(self.pages) - 1

    def current_embed(self) -> discord.Embed:
        _label, embed = self.pages[self.index]
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message(
                "❌ Đây không phải phiên `/help_skills` của bạn! Gõ `/help_skills` để mở phiên riêng.",
                ephemeral=True,
            )
            return False
        return True

    async def on_prev(self, interaction: discord.Interaction):
        self.index = max(0, self.index - 1)
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.current_embed(), view=self)

    async def on_next(self, interaction: discord.Interaction):
        self.index = min(len(self.pages) - 1, self.index + 1)
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.current_embed(), view=self)

    async def on_select(self, interaction: discord.Interaction):
        self.index = int(self.select.values[0])
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.current_embed(), view=self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class HelpCog(commands.Cog):
    """Cog chứa lệnh help — tra cứu chi tiết Skill/Coin Type của TỪNG Id, dạng phân trang."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="help_skills",
        description="Xem chi tiết Skill/Coin Type từng Id (dạng phân trang) — trước đây là /help.",
    )
    async def help_skills(self, ctx: commands.Context):
        pages = build_help_pages()
        view = HelpPaginatorView(ctx.author, pages)
        msg = await ctx.send(embed=view.current_embed(), view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(HelpCog(bot))