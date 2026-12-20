"""cogs/soul_book_equipment.py

Trang "🎒 Trang Bị" MỚI trong Hồn Thư (魂書) — mở qua lệnh `/hon_thu` hiện có (xem
HƯỚNG DẪN GẮN VÀO HỒN THƯ ở cuối file) hoặc trực tiếp qua `/trang_bi` (entry riêng
trong lúc chờ gắn nút vào View Hồn Thư chính, cogs/soul_book.py) — TOÀN BỘ equip/
unequip/mua/bán đều qua NÚT BẤM + DROPDOWN (discord.ui.Select), KHÔNG có lệnh gõ tay
nào cho việc này (đúng yêu cầu "không dùng qua lệnh nữa mà dùng qua hệ thống tương
tác nút bấm").

Mỗi lần mở 1 trang loại Trang Bị (Vũ Khí/Giáp/Phụ Kiện/Khiên) -> TỰ ĐỘNG hiện đúng
Kho Đồ (Inventory) ĐANG CÓ của loại đó — mirror ĐÚNG tinh thần lệnh `!nguyen_lieu`
(core/monster_materials.py) nhưng qua dropdown thay vì gõ tay tên item, dùng CHUNG 1
`bot.player_inventory` (namespace "gear:<item_key>", xem core/equipment.py).

⚠️ Logic thật (equip/unequip/thông thạo/dmg) nằm HẾT ở core/equipment.py — Cog này
CHỈ build embed + View, KHÔNG tự tính toán gì, theo đúng quy ước toàn dự án (Cog =
Discord I/O, core/ = pure logic).
"""
import asyncio
import logging
import re
import unicodedata

import discord
from discord.ext import commands
from discord import app_commands

from config import COLOR_EQUIP
from core import equipment as eq
from core import goll
from core.storage import save_state
from data.weapons import (
    get_weapon, WEAPON_CLASSES, WEAPON_CLASS_KEYS, weapons_by_class,
    shop_weapon_keys, shop_weapon_keys_for_class,
    get_weapon_class_image,  # 🖼️ ảnh dự phòng theo trường phái (thumbnail nhỏ).
)
from data import weapon_skills as wdata  # 🆕 đếm Skill Song Vũ Khí đã mở khoá (dual_skills_field).
from data.armor import get_armor, shop_armor_keys, ARMORS, ARMOR_TIERS, ARMOR_TIER_KEYS
from data.accessories import (
    get_accessory, get_shield, get_gear_generic, ACCESSORY_ARCHETYPES,
    accessories_by_archetype, shop_accessory_keys, shop_shield_keys,
)

KIND_LABELS = {
    "weapon": "🗡️ Vũ Khí", "armor": "🛡️ Giáp",
    "accessory": "💍 Phụ Kiện", "shield": "🔰 Khiên",
}

SLOT_LABELS = {
    "weapon": "🗡️ Vũ Khí (Tay Chính)", "weapon_2": "🗡️ Vũ Khí (Tay Phụ)", "armor": "🛡️ Giáp",
    "accessory_1": "💍 Phụ Kiện I", "accessory_2": "💍 Phụ Kiện II", "shield": "🔰 Khiên",
}


def _level_tag(item: dict) -> str:
    """Hậu tố ' · 🔒Lv N' cho mọi dòng mô tả món đồ — bỏ hẳn nếu món chỉ cần Lv1
    (không làm rối danh sách đồ khởi đầu ai cũng dùng được)."""
    need = item.get("level_req", 1)
    return f" · 🔒Lv{need}" if need > 1 else ""


class _SafeItem(dict):
    """dict trả '?' cho key thiếu (chỉ dùng để in dòng mô tả)."""
    def __missing__(self, key):
        return "?"


def _gear_line(kind: str, item: dict) -> str:
    item = _SafeItem(item)  # thiếu field -> "?" thay vì KeyError làm sập cả Cửa Hàng.
    if kind == "weapon":
        return (f"{item['name']} — dmg base **+{item['damage']}** (cộng thẳng), crit **{item['crit_percent']}%** "
                f"({item['tier_display']}){_level_tag(item)}")
    if kind == "armor":
        return (f"{item['name']} — giảm **{item['damage_reduction_percent']}%** sát thương nhận vào "
                f"({item['tier_display']}){_level_tag(item)}")
    if kind == "shield":
        return (f"{item['name']} — **{item['block_chance_percent']}%** cơ hội chặn, "
                f"chặn trúng giảm **{item['block_reduction_percent']}%** ({item['tier_display']}){_level_tag(item)}")
    # accessory
    bits = []
    if item.get("bonus_damage_percent"):
        bits.append(f"+{item['bonus_damage_percent']}% dmg")
    if item.get("crit_bonus_percent"):
        bits.append(f"+{item['crit_bonus_percent']}% crit")
    if item.get("mana_cost_reduction_percent"):
        bits.append(f"-{item['mana_cost_reduction_percent']}% Mana")
    return f"{item['name']} — {', '.join(bits)} ({item['tier_display']}){_level_tag(item)}"


_EQ_LOG = logging.getLogger(__name__)
_EQ_LOG.warning("[soul_book_equipment] ĐÃ NẠP build v5 từ file: %s", __file__)



# ---- Làm sạch text cho dropdown (Discord hay trả 500 khi gặp ký tự lạ) --------------
_INVISIBLE = re.compile("[\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufe00-\ufe0f\ufeff]")


def _clean_opt(text, limit: int = 100, fallback: str = "-") -> str:
    """Bỏ markdown **, ký tự điều khiển/vô hình/variation selector, gộp khoảng trắng,
    cắt <= limit, KHÔNG bao giờ trả chuỗi rỗng."""
    t = str(text if text is not None else "")
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = _INVISIBLE.sub("", t)
    t = "".join(ch for ch in t if unicodedata.category(ch) not in ("Cc", "Cs", "Co", "Cn"))
    t = re.sub(r"\s+", " ", t).strip()
    return (t[:limit].rstrip() or fallback)


# Nếu Discord từ chối nhãn có emoji -> chuyển sang nhãn thuần chữ (tự bật khi chẩn đoán).
_PLAIN_LABELS = False


def _lbl(text, limit: int = 100, fallback: str = "-") -> str:
    t = str(text if text is not None else "")
    if _PLAIN_LABELS:
        t = "".join(ch for ch in t if not (ord(ch) > 0x2000 and unicodedata.category(ch) in ("So", "Sk", "Cf", "Mn")))
    return _clean_opt(t, limit, fallback)


# item_key đã được chứng minh làm Discord trả 500 -> tự động ẩn khỏi Cửa Hàng.
_BAD_SHOP_KEYS: set[str] = set()


async def safe_edit(interaction: discord.Interaction, **kwargs) -> None:
    """Sửa message sau khi đã defer(). Thử edit_original_response 2 lần, rồi fallback
    sang interaction.message.edit(). LOG rõ status/code/text của MỌI lỗi HTTP (kể cả
    400 Invalid Form Body — trước đây lọt ra ngoài mà không ai thấy) và log khi thành công."""
    last_err = None
    for _attempt in range(2):
        try:
            await interaction.edit_original_response(**kwargs)
            _EQ_LOG.warning("[shop] edit_original_response OK")
            return
        except discord.HTTPException as e:
            last_err = e
            _EQ_LOG.warning("[shop] edit_original_response lỗi: status=%s code=%s text=%s",
                            e.status, e.code, e.text)
            if e.status == 400:  # lỗi payload — thử lại vô ích
                break
            await asyncio.sleep(0.6)
    try:
        if interaction.message is not None:
            await interaction.message.edit(**kwargs)
            _EQ_LOG.warning("[shop] message.edit OK (fallback)")
            return
    except discord.HTTPException as e:
        last_err = e
        _EQ_LOG.warning("[shop] message.edit lỗi: status=%s code=%s text=%s", e.status, e.code, e.text)
    _EQ_LOG.error("[shop] safe_edit thất bại hoàn toàn: %r", last_err)
    try:
        await interaction.followup.send(
            "⚠️ Không mở được trang này (Discord từ chối). Admin đã có log lỗi.",
            ephemeral=True,
        )
    except discord.HTTPException:
        pass


def gear_image_url(raw_key: str | None) -> str | None:
    """Ảnh RIÊNG của 1 món BẤT KỲ (weapon/armor/accessory/shield) — None nếu không có
    (item chưa dán ảnh, hoặc raw_key rỗng/lạ). Tra CHUNG cả 4 database qua
    eq._lookup_any() rồi đọc thẳng field "image_url" — từ bản cập nhật này CẢ 4 loại
    đều có field này (Vũ Khí: data/weapons.py::WEAPON_ITEM_IMAGE_OVERRIDES + fallback
    theo trường phái; Giáp/Phụ Kiện/Khiên: override thẳng theo item_key, xem
    data/armor.py::ARMOR_ITEM_IMAGE_OVERRIDES, data/accessories.py::
    ACCESSORY_ITEM_IMAGE_OVERRIDES/SHIELD_ITEM_IMAGE_OVERRIDES)."""
    if not raw_key:
        return None
    _kind, item = eq._lookup_any(raw_key)  # noqa: SLF001 — cùng package, tra generic đọc-only.
    return item.get("image_url") if item is not None else None


def gear_class_icon_url(raw_key: str | None) -> str | None:
    """Ảnh ĐẠI DIỆN theo LỚP/trường phái (VD icon chung 'Katana') — dùng cho
    thumbnail nhỏ, LUÔN cố định theo trường phái bất kể món cụ thể có ảnh riêng hay
    không. KHÁC với gear_image_url() (ảnh RIÊNG của từng món, dùng cho ảnh lớn).
    Hiện chỉ Vũ Khí có khái niệm "lớp" — Giáp/Phụ Kiện/Khiên trả None."""
    if not raw_key:
        return None
    item = get_weapon(raw_key)
    if item is None:
        return None
    return get_weapon_class_image(item["class_key"])


# 🆕 Trần cứng của Discord cho `embed.fields[i].value` — vượt số này là bị từ chối
# thẳng (400 Bad Request, "Must be 1024 or fewer in length"), KHÔNG phải warning.
EMBED_FIELD_VALUE_LIMIT = 1024


def _gear_inventory_field_value(kind: str, owned: dict) -> str:
    """Nội dung field "📦 Kho Đồ — <loại>" (dùng ở `_open_kind()`) — liệt kê MỖI món
    `kind` đang sở hữu, `\\n`-nối như cũ. 🆕 CẮT GỌN nếu vượt trần
    EMBED_FIELD_VALUE_LIMIT (VD sở hữu quá nhiều loại Vũ Khí khác nhau, mỗi dòng mô tả
    lại khá dài) — trước bản này KHÔNG có giới hạn gì, dễ crash thẳng lúc mở trang
    (discord.errors.HTTPException: 400 ... fields.N.value). Giữ NGUYÊN VẸN từng dòng
    (không cắt cụt giữa dòng), chỉ bớt dòng từ CUỐI danh sách rồi báo rõ còn bao nhiêu
    món chưa hiện — người chơi vẫn chọn được ĐẦY ĐỦ mọi món qua dropdown bên dưới
    (GearEquipSelect), field này chỉ là bảng tóm tắt để xem nhanh."""
    if not owned:
        return "_(Chưa sở hữu món nào loại này — ghé Cửa Hàng hoặc đi săn quái.)_"

    lines = [f"`x{v['count']}` {_gear_line(kind, v['data'])}" for v in owned.values()]
    value = "\n".join(lines)
    if len(value) <= EMBED_FIELD_VALUE_LIMIT:
        return value

    kept: list[str] = []
    total = 0
    # Chừa sẵn chỗ cho dòng ghi chú "...và N món khác" ở cuối (ước lượng rộng rãi,
    # số món tối đa 3-4 chữ số nên 60 ký tự luôn dư).
    budget = EMBED_FIELD_VALUE_LIMIT - 60
    for line in lines:
        added = len(line) + (1 if kept else 0)  # +1 cho '\n' nối, trừ dòng đầu tiên.
        if total + added > budget:
            break
        kept.append(line)
        total += added

    remaining = len(lines) - len(kept)
    if remaining > 0:
        kept.append(f"_...và **{remaining}** món khác (xem đầy đủ + trang bị qua dropdown bên dưới)._")
    return "\n".join(kept)


def build_equipment_embed(bot, member: discord.abc.User,
                          highlight_key: str | None = None) -> discord.Embed:
    """`highlight_key` (TUỲ CHỌN) — item_key vừa được thao tác (mua/trang bị) để ưu
    tiên hiện ảnh LỚN của ĐÚNG MÓN ĐÓ, BẤT KỂ đó là Vũ Khí/Giáp/Phụ Kiện/Khiên. Bỏ
    trống -> tự dò qua TỪNG slot ĐANG trang bị theo đúng thứ tự eq.EQUIPMENT_SLOTS
    (Vũ Khí -> Giáp -> Phụ Kiện I -> Phụ Kiện II -> Khiên), dùng ảnh của món ĐẦU TIÊN
    tìm được có ảnh thật — để trang này LUÔN cố gắng hiện ảnh 1 món đang mặc thay vì
    chỉ riêng Vũ Khí như trước."""
    equipped = eq.get_equipped(bot, member.id)
    embed = discord.Embed(
        title=f"🎒 Trang Bị — {member.display_name}",
        description="Hồn Thư ghi lại toàn bộ Vũ Khí, Giáp và Phụ Kiện bạn đang mang trên người.",
        color=COLOR_EQUIP,
    )

    # 🖼️ Ảnh LỚN — ảnh RIÊNG của đúng món vừa thao tác (nếu có ảnh), ngược lại dò
    # từng slot đang trang bị cho tới khi tìm được 1 món có ảnh thật (xem
    # gear_image_url() — giờ đọc CHUNG field "image_url" của cả 4 loại đồ).
    main_image = gear_image_url(highlight_key)
    if not main_image:
        for slot in eq.EQUIPMENT_SLOTS:
            main_image = gear_image_url(equipped.get(slot))
            if main_image:
                break
    if main_image:
        embed.set_image(url=main_image)

    # 🖼️ Thumbnail NHỎ — LUÔN là icon trường phái (VD Katana) của vũ khí đang cầm,
    # bất kể món đó có ảnh riêng hay không — để nhận diện nhanh loại vũ khí đang cầm
    # dù ảnh lớn phía trên đang hiện món cụ thể nào.
    class_icon = gear_class_icon_url(equipped.get("weapon"))
    if class_icon:
        embed.set_thumbnail(url=class_icon)

    main_can_dual = bool(equipped.get("weapon"))  # 🆕 song vũ khí mở cho cả 18 lớp — chỉ cần tay chính có vũ khí.
    for slot in eq.EQUIPMENT_SLOTS:
        raw_key = equipped.get(slot)
        label = SLOT_LABELS[slot]
        if slot == "weapon_2" and not raw_key and not main_can_dual:
            continue  # ẩn ô Tay Phụ khi tay chính đang trống (chưa thể cầm vũ khí phụ).
        if not raw_key:
            value = "_(Trống — cầm thêm 1 vũ khí bất kỳ để song vũ khí)_" if slot == "weapon_2" else "_(Trống)_"
            embed.add_field(name=label, value=value, inline=False)
            continue
        kind, item = eq._lookup_any(raw_key)  # noqa: SLF001 — cùng package, tra generic đọc-only.
        if item is None:
            # 🔧 SỬA BUG (AttributeError 'NoneType'.get trong _gear_line): người chơi đang mặc
            # 1 item id KHÔNG CÒN trong data/*.py (bị xoá/đổi key) -> _lookup_any trả None.
            embed.add_field(
                name=label,
                value=f"_(Món không còn trong dữ liệu: `{raw_key}` — hãy cởi ra rồi mặc lại)_",
                inline=False,
            )
            continue
        embed.add_field(name=label, value=_gear_line(kind, item), inline=False)

    weapon_raw = equipped.get("weapon")
    weapon = get_weapon(weapon_raw) if weapon_raw else None
    if weapon:  # 🔧 weapon None (id cũ đã biến mất khỏi data) -> bỏ qua dòng Thông Thạo, không crash.
        class_key = weapon["class_key"]
        cls = WEAPON_CLASSES[class_key]
        if cls["magic"]:
            level = eq.magic_mastery_level(bot, member.id)
            prof_line = f"🧙 Thông Thạo Ma Pháp (chung) — **Level {level}** *(qua Skill Cá Nhân có Hệ)*"
        else:
            mastery = eq.get_weapon_mastery(bot, member.id, class_key)
            prof_line = f"📈 Thông Thạo {cls['display_name']} — **Level {mastery['level']}**/{eq.MASTERY_LEVEL_CAP}"
        embed.add_field(name="Độ Thông Thạo", value=prof_line, inline=False)

    if equipped.get("weapon_2") and get_weapon(equipped["weapon_2"]):
        off_item = get_weapon(equipped["weapon_2"])
        off_mult = eq.offhand_damage_mult(off_item)
        dual_text = (f"Đang cầm 2 vũ khí — dmg vũ khí tay phụ **cộng dồn** vào mỗi đòn "
                     f"(hệ số x{off_mult:g}). Không đeo được Khiên khi song vũ khí.")
        dual_class = eq.dual_wield_class(bot, member.id)
        if dual_class is not None:
            mastery_lv = eq._mastery_level_for_class(bot, member.id, dual_class)  # noqa: SLF001
            total = len(wdata.get_dual_class_skills(dual_class))
            opened = len(wdata.unlocked_dual_skills(dual_class, mastery_lv))
            dual_text += (f"\n🌟 **Cùng lớp {WEAPON_CLASSES[dual_class]['display_name']}** — mở khoá Skill "
                          f"Song Vũ Khí: **{opened}/{total}** (dùng qua `/kynang`).")
            nxt = wdata.next_locked_dual_skill(dual_class, mastery_lv)
            if nxt is not None:
                dual_text += f"\n🔒 Kế tiếp: {nxt['name']} — cần Thông Thạo Lv.{nxt['mastery_level_req']}."
        else:
            dual_text += "\n*(2 vũ khí khác lớp — cầm 2 vũ khí CÙNG LỚP để mở Skill Song Vũ Khí.)*"
        embed.add_field(name="⚔️ Song Vũ Khí", value=dual_text, inline=False)

    acc = eq.accessory_bonus_totals(bot, member.id)
    if any(acc.values()):
        embed.add_field(
            name="✨ Tổng Cộng Từ Phụ Kiện",
            value=(f"+{acc['bonus_damage_percent']:g}% dmg, +{acc['crit_bonus_percent']:g}% crit, "
                   f"-{acc['mana_cost_reduction_percent']:g}% Mana"),
            inline=False,
        )

    embed.set_footer(text=f"🟡 Goll hiện có: {goll.format_goll(goll.get_goll(bot, member.id))}")
    return embed


# =================================================================
# 🎛️ VIEW GỐC — 4 nút mở trang Kho Đồ theo loại, 1 nút Cởi Trang Bị, 1 nút Cửa Hàng.
# `return_view`/`return_embed` (TÙY CHỌN) — khi được gọi TỪ `/hon_thu`
# (cogs/soul_book.py), 2 tham số này giữ lại View + Embed gốc của Hồn Thư để thêm 1 nút
# "📖 Quay Lại Hồn Thư" quay thẳng về đúng chỗ đang xem dở (KHÔNG mở lại `/hon_thu` từ
# đầu). Gọi qua `/trang_bi` độc lập (KHÔNG truyền 2 tham số này) thì đơn giản KHÔNG có
# nút Quay Lại — hành vi CŨ giữ nguyên 100%.
# =================================================================
class EquipmentHomeView(discord.ui.View):
    def __init__(self, bot, owner: discord.abc.User,
                 return_view: discord.ui.View | None = None,
                 return_embed: discord.Embed | None = None):
        super().__init__(timeout=180)
        self.bot = bot
        self.owner = owner
        self.return_view = return_view
        self.return_embed = return_embed
        self.message: discord.Message | None = None

        if return_view is not None:
            back = discord.ui.Button(
                label="Quay Lại Hồn Thư", emoji="📖", style=discord.ButtonStyle.secondary, row=2,
            )
            back.callback = self._on_back
            self.add_item(back)

    async def _on_back(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message(
                "❌ Đây không phải Hồn Thư của bạn!", ephemeral=True
            )
            return
        await interaction.response.edit_message(embed=self.return_embed, view=self.return_view)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message(
                "❌ Đây không phải Hồn Thư của bạn!", ephemeral=True
            )
            return False
        return True

    async def _refresh(self, interaction: discord.Interaction):
        embed = build_equipment_embed(self.bot, self.owner)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Vũ Khí", emoji="🗡️", style=discord.ButtonStyle.primary, row=0)
    async def btn_weapon(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_kind(interaction, "weapon")

    @discord.ui.button(label="Giáp", emoji="🛡️", style=discord.ButtonStyle.primary, row=0)
    async def btn_armor(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_kind(interaction, "armor")

    @discord.ui.button(label="Phụ Kiện", emoji="💍", style=discord.ButtonStyle.primary, row=0)
    async def btn_accessory(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_kind(interaction, "accessory")

    @discord.ui.button(label="Khiên", emoji="🔰", style=discord.ButtonStyle.primary, row=0)
    async def btn_shield(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open_kind(interaction, "shield")

    @discord.ui.button(label="Cởi Trang Bị", emoji="❌", style=discord.ButtonStyle.danger, row=1)
    async def btn_unequip(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = UnequipView(self.bot, self.owner, parent=self)
        embed = build_equipment_embed(self.bot, self.owner)
        await interaction.response.edit_message(embed=embed, view=view)

    @discord.ui.button(label="Cửa Hàng Trang Bị", emoji="🛒", style=discord.ButtonStyle.success, row=1)
    async def btn_shop(self, interaction: discord.Interaction, button: discord.ui.Button):
        _lag = (discord.utils.utcnow() - interaction.created_at).total_seconds()
        _EQ_LOG.warning("[shop] interaction lag=%.2fs gateway_latency=%.2fs", _lag, self.bot.latency)
        try:
            await interaction.response.defer()  # giữ interaction sống, tránh 404 Unknown interaction
            _EQ_LOG.warning("[shop] 1/3 defer OK")
        except Exception:
            _EQ_LOG.exception("[shop] defer THẤT BẠI")
            return
        try:
            await open_shop_resilient(interaction, self.bot, self.owner, self)
            _EQ_LOG.warning("[shop] 3/3 mở Cửa Hàng OK")
        except Exception:
            _EQ_LOG.exception("[shop] mở Cửa Hàng thất bại hoàn toàn")
            try:
                await interaction.followup.send(
                    "⚠️ Cửa Hàng đang lỗi, admin đã có log. Thử lại sau nhé.", ephemeral=True)
            except discord.HTTPException:
                pass

    async def _open_kind(self, interaction: discord.Interaction, kind: str):
        owned = eq.get_owned_gear_by_kind(self.bot, self.owner.id, kind)
        view = GearInventoryView(self.bot, self.owner, kind, owned, parent=self)
        embed = build_equipment_embed(self.bot, self.owner)
        embed.add_field(
            name=f"📦 Kho Đồ — {KIND_LABELS[kind]}",
            value=_gear_inventory_field_value(kind, owned),
            inline=False,
        )
        await interaction.response.edit_message(embed=embed, view=view)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


# =================================================================
# 📦 VIEW KHO ĐỒ THEO LOẠI — dropdown chọn item ĐANG SỞ HỮU để trang bị.
# =================================================================
class GearEquipSelect(discord.ui.Select):
    def __init__(self, bot, owner: discord.abc.User, kind: str, owned: dict, parent: "EquipmentHomeView"):
        self.bot = bot
        self.owner = owner
        self.kind = kind
        self.equipment_home = parent
        options = []
        for raw_key, entry in list(owned.items())[:25]:
            item = entry["data"]
            options.append(discord.SelectOption(
                label=item["name"][:100],
                description=f"x{entry['count']} — {item.get('tier_display', '')}"[:100],
                value=raw_key,
            ))
        if not options:
            options = [discord.SelectOption(label="(Chưa sở hữu món nào)", value="_none_")]
        super().__init__(
            placeholder=f"Chọn {KIND_LABELS[kind]} để trang bị...",
            options=options, min_values=1, max_values=1,
            disabled=not owned,
        )

    async def callback(self, interaction: discord.Interaction):
        raw_key = self.values[0]
        if raw_key == "_none_":
            await interaction.response.send_message("❌ Bạn chưa sở hữu món nào ở đây.", ephemeral=True)
            return

        if self.kind == "accessory":
            view = AccessorySlotPickView(self.bot, self.owner, raw_key, self.equipment_home)
            await interaction.response.send_message(
                f"Trang bị **{get_gear_generic(raw_key)['name']}** vào ô nào?",
                view=view, ephemeral=True,
            )
            return

        # 🗡️🗡️ Chọn vũ khí khi tay chính ĐÃ có vũ khí (bất kỳ lớp nào) -> hỏi Tay Chính/Tay Phụ.
        equipped_now = eq.get_equipped(self.bot, self.owner.id)
        if self.kind == "weapon" and equipped_now.get("weapon"):
            view = WeaponHandPickView(self.bot, self.owner, raw_key, self.equipment_home)
            await interaction.response.send_message(
                f"Cầm **{get_weapon(raw_key)['name']}** "
                f"ở tay nào?\n*(Tay Phụ = song vũ khí: dmg 2 vũ khí cộng dồn, không đeo được Khiên. Cầm 2 vũ khí cùng lớp để mở Skill Song Vũ Khí.)*",
                view=view, ephemeral=True,
            )
            return

        result = eq.equip(self.bot, self.owner.id, raw_key)
        await _apply_equip_result(interaction, self.bot, self.owner, result, self.equipment_home,
                                   highlight_key=raw_key)


class GearInventoryView(discord.ui.View):
    def __init__(self, bot, owner: discord.abc.User, kind: str, owned: dict, parent: EquipmentHomeView):
        super().__init__(timeout=180)
        self.add_item(GearEquipSelect(bot, owner, kind, owned, parent))
        back = discord.ui.Button(label="← Quay Lại", style=discord.ButtonStyle.secondary, row=1)

        async def _back(interaction: discord.Interaction):
            if interaction.user.id != owner.id:
                await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
                return
            embed = build_equipment_embed(bot, owner)
            await interaction.response.edit_message(embed=embed, view=parent)

        back.callback = _back
        self.add_item(back)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return True  # từng Select/Button con tự kiểm owner riêng.


class AccessorySlotPickView(discord.ui.View):
    """Popup ephemeral RIÊNG khi trang bị Phụ Kiện — cần biết đeo vào Ô I hay Ô II."""

    def __init__(self, bot, owner: discord.abc.User, raw_key: str, parent: EquipmentHomeView):
        super().__init__(timeout=60)
        self.bot = bot
        self.owner = owner
        self.raw_key = raw_key
        self.equipment_home = parent

    @discord.ui.button(label="Ô Phụ Kiện I", style=discord.ButtonStyle.primary)
    async def slot1(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._equip(interaction, "accessory_1")

    @discord.ui.button(label="Ô Phụ Kiện II", style=discord.ButtonStyle.primary)
    async def slot2(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._equip(interaction, "accessory_2")

    async def _equip(self, interaction: discord.Interaction, slot: str):
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
            return
        result = eq.equip(self.bot, self.owner.id, self.raw_key, accessory_slot=slot)
        try:
            save_state(self.bot)
        except Exception:
            pass
        if not result["ok"]:
            if result.get("reason") == "level_too_low":
                msg = (f"🔒 **{result['item_name']}** cần **Level {result['level_need']}** mới đeo được "
                       f"— bạn đang ở Level {result['level_have']}.")
            else:
                msg = "❌ Có lỗi khi trang bị."
            await interaction.response.edit_message(content=msg, view=None)
            return
        await interaction.response.edit_message(
            content=f"✅ Đã trang bị **{get_gear_generic(self.raw_key)['name']}** vào {SLOT_LABELS[slot]}.",
            view=None,
        )

        # 🖼️ Đây là popup EPHEMERAL riêng (chỉ chủ nhân thấy) — không phải message
        # gốc của trang Trang Bị, nên phải tự đồng bộ NGƯỢC lại message gốc (nếu còn
        # theo dõi được, xem EquipmentHomeView.message) để ảnh lớn cũng đổi sang đúng
        # Phụ Kiện vừa đeo, KHÔNG phải chờ người chơi tự bấm nút nào đó để refresh.
        if self.equipment_home.message is not None:
            try:
                refreshed_embed = build_equipment_embed(self.bot, self.owner, highlight_key=self.raw_key)
                await self.equipment_home.message.edit(embed=refreshed_embed, view=self.equipment_home)
            except discord.HTTPException:
                pass


class WeaponHandPickView(discord.ui.View):
    """Popup ephemeral khi trang bị 1 vũ khí (bất kỳ lớp nào) trong lúc tay chính ĐÃ có vũ khí —
    chọn thay Tay Chính hay cầm thêm ở Tay Phụ (song vũ khí). Mirror AccessorySlotPickView."""

    def __init__(self, bot, owner: discord.abc.User, raw_key: str, parent: EquipmentHomeView):
        super().__init__(timeout=60)
        self.bot = bot
        self.owner = owner
        self.raw_key = raw_key
        self.equipment_home = parent

    @discord.ui.button(label="Tay Chính (thay vũ khí hiện tại)", style=discord.ButtonStyle.primary)
    async def main_hand(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._equip(interaction, "weapon")

    @discord.ui.button(label="Tay Phụ (song vũ khí)", emoji="🗡️", style=discord.ButtonStyle.success)
    async def off_hand(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._equip(interaction, "weapon_2")

    async def _equip(self, interaction: discord.Interaction, slot: str):
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
            return
        result = eq.equip(self.bot, self.owner.id, self.raw_key, weapon_slot=slot)
        if not result["ok"]:
            await interaction.response.edit_message(content=_equip_error_text(result), view=None)
            return
        try:
            save_state(self.bot)
        except Exception:
            pass
        note = ""
        if result.get("auto_unequipped_shield"):
            note += "\n⚠️ Đã tự gỡ Khiên (tay còn lại đã cầm vũ khí)."
        if result.get("auto_unequipped_offhand"):
            note += "\n⚠️ Đã tự gỡ vũ khí Tay Phụ."
        await interaction.response.edit_message(
            content=f"✅ Đã trang bị **{get_weapon(self.raw_key)['name']}** vào {SLOT_LABELS[slot]}.{note}",
            view=None,
        )
        if self.equipment_home.message is not None:
            try:
                refreshed = build_equipment_embed(self.bot, self.owner, highlight_key=self.raw_key)
                await self.equipment_home.message.edit(embed=refreshed, view=self.equipment_home)
            except discord.HTTPException:
                pass


def _equip_error_text(result: dict) -> str:
    """Câu báo lỗi CHUNG cho mọi result["ok"] == False của eq.equip()."""
    reason = result.get("reason")
    if reason == "shield_needs_one_handed_weapon":
        return "❌ Cần trang bị Vũ Khí MỘT TAY trước mới đeo được Khiên (vũ khí 2 tay không rảnh tay cầm khiên)."
    if reason == "shield_blocked_by_offhand":
        return "❌ Đang cầm vũ khí Tay Phụ (song vũ khí) nên không đeo được Khiên — cởi vũ khí Tay Phụ trước."
    if reason == "offhand_needs_main_weapon":
        return "❌ Cần trang bị vũ khí Tay Chính trước rồi mới cầm thêm được vũ khí Tay Phụ."
    if reason == "already_in_other_hand":
        return "❌ Món này đang nằm ở tay kia — cần sở hữu 2 bản mới cầm cả 2 tay được."
    if reason == "not_owned":
        return "❌ Bạn không còn sở hữu món này."
    if reason == "level_too_low":
        return (f"🔒 **{result['item_name']}** cần **Level {result['level_need']}** mới trang bị được "
                f"— bạn đang ở Level {result['level_have']}.\n"
                f"*(Món vẫn nằm nguyên trong Kho Đồ, không mất đi — đủ Level là dùng được ngay.)*")
    return "❌ Không thể trang bị món này."


async def _apply_equip_result(interaction: discord.Interaction, bot, owner: discord.abc.User,
                               result: dict, parent: EquipmentHomeView,
                               highlight_key: str | None = None) -> None:
    if not result.get("ok"):
        await interaction.response.send_message(_equip_error_text(result), ephemeral=True)
        return

    try:
        save_state(bot)
    except Exception:
        pass

    note = ""
    if result.get("auto_unequipped_shield"):
        note = "\n⚠️ Đã tự gỡ Khiên (vũ khí 2 tay không cầm khiên được)."
    if result.get("auto_unequipped_offhand"):
        note += "\n⚠️ Đã tự gỡ vũ khí Tay Phụ (vũ khí 2 tay chiếm cả 2 tay)."
    embed = build_equipment_embed(bot, owner, highlight_key=highlight_key)
    await interaction.response.edit_message(embed=embed, view=parent, content=None)
    if note:
        await interaction.followup.send(note.strip(), ephemeral=True)


# =================================================================
# ❌ VIEW CỞI TRANG BỊ — dropdown chọn 1 slot ĐANG có đồ để cởi.
# =================================================================
class UnequipSelect(discord.ui.Select):
    def __init__(self, bot, owner: discord.abc.User, parent: EquipmentHomeView):
        self.bot = bot
        self.owner = owner
        self.equipment_home = parent
        equipped = eq.get_equipped(bot, owner.id)
        options = []
        for slot, raw_key in equipped.items():
            if not raw_key:
                continue
            item = get_gear_generic(raw_key) or get_weapon(raw_key) or get_armor(raw_key)
            name = item["name"] if item else raw_key
            options.append(discord.SelectOption(label=f"{SLOT_LABELS[slot]}: {name}"[:100], value=slot))
        if not options:
            options = [discord.SelectOption(label="(Không có gì đang trang bị)", value="_none_")]
        super().__init__(placeholder="Chọn ô muốn cởi...", options=options, disabled=not any(equipped.values()))

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "_none_":
            await interaction.response.send_message("❌ Bạn không đang trang bị gì.", ephemeral=True)
            return
        removed = eq.unequip(self.bot, self.owner.id, self.values[0])
        try:
            save_state(self.bot)
        except Exception:
            pass
        embed = build_equipment_embed(self.bot, self.owner)
        await interaction.response.edit_message(embed=embed, view=self.equipment_home)


class UnequipView(discord.ui.View):
    def __init__(self, bot, owner: discord.abc.User, parent: EquipmentHomeView):
        super().__init__(timeout=180)
        self.add_item(UnequipSelect(bot, owner, parent))
        back = discord.ui.Button(label="← Quay Lại", style=discord.ButtonStyle.secondary, row=1)

        async def _back(interaction: discord.Interaction):
            if interaction.user.id != owner.id:
                await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
                return
            embed = build_equipment_embed(bot, owner)
            await interaction.response.edit_message(embed=embed, view=parent)

        back.callback = _back
        self.add_item(back)


# =================================================================
# 🛒 CỬA HÀNG TRANG BỊ — CHỈ bán item có shop_price (Khởi Sinh/Tinh Luyện — Tinh Anh/
# Huyền Thoại CHỈ rơi từ quái, xem data/weapons.py).
# =================================================================
def build_shop_embed(bot, member: discord.abc.User,
                     highlight_key: str | None = None) -> discord.Embed:
    """`highlight_key` — item_key vừa mua/vừa xem, để hiện ảnh minh hoạ của đúng món
    đó (xem gear_image_url())."""
    embed = discord.Embed(
        title="🛒 Cửa Hàng Trang Bị — Hội Mạo Hiểm Giả",
        description=(
            "Chỉ bán Trang Bị **Khởi Sinh**/**Tinh Luyện** — Trang Bị **Tinh Anh**/"
            "**Huyền Thoại** CHỈ rơi ra từ quái, không mua được ở đây.\n"
            "🗡️ Vũ Khí: chọn **trường phái** trước, rồi chọn đúng món muốn mua "
            "(mỗi trường phái giờ có nhiều tên món riêng theo từng Cấp Bậc)."
        ),
        color=COLOR_EQUIP,
    )
    thumb = gear_image_url(highlight_key)
    if thumb:
        embed.set_thumbnail(url=thumb)
    embed.set_footer(text=f"🟡 Goll hiện có: {goll.format_goll(goll.get_goll(bot, member.id))}")
    return embed


class ShopBuySelect(discord.ui.Select):
    def __init__(self, bot, owner: discord.abc.User, kind: str, keys: list[str], parent: EquipmentHomeView):
        self.bot = bot
        self.owner = owner
        self.kind = kind
        self.equipment_home = parent
        self.item_keys: list[str] = []
        options = []
        seen_vals: set[str] = set()
        for raw_key in keys:
            if len(options) >= 25:
                break
            if raw_key in _BAD_SHOP_KEYS or raw_key in seen_vals:
                continue
            try:
                _, item = eq._lookup_any(raw_key)  # noqa: SLF001
                if item is None:
                    raise KeyError(raw_key)
                desc = _lbl(f"{item['shop_price']} Goll - {_gear_line(kind, item)}")
                options.append(discord.SelectOption(
                    label=_lbl(item["name"], fallback=str(raw_key)),
                    description=desc,
                    value=str(raw_key)[:100],
                ))
                seen_vals.add(raw_key)
                self.item_keys.append(raw_key)
            except Exception:
                _EQ_LOG.exception("[shop] bỏ qua item lỗi khi dựng dropdown: kind=%s key=%r", kind, raw_key)
        super().__init__(placeholder=_clean_opt(f"Mua {KIND_LABELS[kind]}..."), options=options or
                          [discord.SelectOption(label="(Chưa có hàng)", value="_none_")],
                          disabled=not options)

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "_none_":
            return
        result = eq.buy_gear(self.bot, self.owner.id, self.values[0])
        if not result["ok"]:
            reason = result["reason"]
            if reason == "insufficient_goll":
                text = f"❌ Không đủ Goll — cần 🟡{result['price']}, bạn có {result['balance']}."
            elif reason == "level_too_low":
                text = (f"🔒 **{result['item_name']}** cần **Level {result['level_need']}** mới dùng được "
                        f"— bạn đang ở Level {result['level_have']}. Chưa cho mua để bạn khỏi mất Goll oan.")
            else:
                text = "❌ Không thể mua món này."
            await interaction.response.send_message(text, ephemeral=True)
            return
        try:
            save_state(self.bot)
        except Exception:
            pass
        embed = build_shop_embed(self.bot, self.owner, highlight_key=self.values[0])
        await interaction.response.edit_message(embed=embed, view=self.view)
        await interaction.followup.send(
            f"✅ Đã mua **{result['item']['name']}** (🟡{result['price']} Goll) — "
            f"hiện có x{result['owned_now']} trong Kho Đồ.",
            ephemeral=True,
        )


# =================================================================
# 🗡️ VŨ KHÍ giờ có ~20-24 món BÁN ĐƯỢC/trường phái (data/weapons.py bản v2, mỗi Cấp
# Bậc nhiều tên riêng thay vì đúng 1) — dồn CẢ 18 trường phái vào 1 dropdown như Giáp/
# Phụ Kiện/Khiên sẽ VƯỢT trần 25 option/dropdown của Discord. Thêm 1 bước CHỌN TRƯỜNG
# PHÁI TRƯỚC (18 option, vẫn nằm dưới trần) rồi mới mở dropdown mua món CỤ THỂ của
# ĐÚNG trường phái đó (luôn <= 24 món, xem shop_weapon_keys_for_class()).
# =================================================================
class WeaponClassPickSelect(discord.ui.Select):
    def __init__(self, bot, owner: discord.abc.User, parent: EquipmentHomeView):
        self.bot = bot
        self.owner = owner
        self.equipment_home = parent
        options = [
            discord.SelectOption(label=_lbl(cls["display_name"], fallback=class_key), value=class_key)
            for class_key, cls in WEAPON_CLASSES.items()
        ]
        super().__init__(placeholder="🗡️ Chọn trường phái Vũ Khí muốn xem/mua...", options=options)

    async def callback(self, interaction: discord.Interaction):
        class_key = self.values[0]
        view = WeaponClassShopView(self.bot, self.owner, class_key, self.equipment_home)
        embed = build_shop_embed(self.bot, self.owner)
        embed.title = f"🛒 Cửa Hàng Vũ Khí — {WEAPON_CLASSES[class_key]['display_name']}"
        # 🖼️ Ảnh ĐẠI DIỆN của trường phái (WEAPON_CLASS_IMAGES) — chưa chọn món cụ thể
        # nên chưa có ảnh riêng từng món để hiện.
        class_image = get_weapon_class_image(class_key)
        if class_image:
            embed.set_thumbnail(url=class_image)
        await interaction.response.edit_message(embed=embed, view=view)


class WeaponClassShopView(discord.ui.View):
    """Dropdown mua món (Khởi Sinh/Tinh Luyện) CHỈ của 1 trường phái đã chọn — quay
    lại được cả về danh sách trường phái LẪN thẳng về Cửa Hàng chung."""

    def __init__(self, bot, owner: discord.abc.User, class_key: str, equipment_parent: EquipmentHomeView):
        super().__init__(timeout=180)
        self.bot = bot
        self.owner = owner
        self.equipment_parent = equipment_parent
        keys = shop_weapon_keys_for_class(class_key)
        self.add_item(ShopBuySelect(bot, owner, "weapon", keys, equipment_parent))

        back_class = discord.ui.Button(label="← Trường Phái Khác", style=discord.ButtonStyle.secondary, row=1)
        back_shop = discord.ui.Button(label="← Cửa Hàng", style=discord.ButtonStyle.secondary, row=1)

        async def _back_class(interaction: discord.Interaction):
            if interaction.user.id != owner.id:
                await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
                return
            view = ShopHomeView(bot, owner, equipment_parent)
            embed = build_shop_embed(bot, owner)
            await interaction.response.edit_message(embed=embed, view=view)

        async def _back_shop(interaction: discord.Interaction):
            if interaction.user.id != owner.id:
                await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
                return
            embed = build_equipment_embed(bot, owner)
            await interaction.response.edit_message(embed=embed, view=equipment_parent)

        back_class.callback = _back_class
        back_shop.callback = _back_shop
        self.add_item(back_class)
        self.add_item(back_shop)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
            return False
        return True


# =================================================================
# 🛡️ GIÁP: 40 món (21 Khởi Sinh + 19 Tinh Luyện) > trần 25 option/dropdown -> chọn CẤP BẬC
# trước (giống chọn trường phái Vũ Khí) rồi mới mở dropdown mua đúng cấp đó (<= 25 món).
# =================================================================
def _shop_armor_keys_by_tier() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for k in shop_armor_keys():
        out.setdefault(ARMORS[k]["tier"], []).append(k)
    return out


class ArmorTierPickSelect(discord.ui.Select):
    def __init__(self, bot, owner: discord.abc.User, parent):
        self.bot = bot
        self.owner = owner
        self.equipment_home = parent
        options = []
        for tier_key, keys in _shop_armor_keys_by_tier().items():
            t = ARMOR_TIERS[tier_key]
            options.append(discord.SelectOption(
                label=_lbl(f"Giáp {t['display_name']}", fallback=tier_key),
                description=_clean_opt(f"{len(keys)} món - {t['shop_price']} Goll/món"),
                value=tier_key,
            ))
        super().__init__(placeholder="🛡️ Chọn Cấp Bậc Giáp muốn xem/mua...",
                         options=options or [discord.SelectOption(label="(Chưa có hàng)", value="_none_")],
                         disabled=not options)

    async def callback(self, interaction: discord.Interaction):
        tier_key = self.values[0]
        if tier_key == "_none_":
            return
        view = ArmorTierShopView(self.bot, self.owner, tier_key, self.equipment_home)
        embed = build_shop_embed(self.bot, self.owner)
        embed.title = _clean_opt(f"🛒 Cửa Hàng Giáp — {ARMOR_TIERS[tier_key]['display_name']}")
        await interaction.response.edit_message(embed=embed, view=view)


class ArmorTierShopView(discord.ui.View):
    def __init__(self, bot, owner: discord.abc.User, tier_key: str, equipment_parent):
        super().__init__(timeout=180)
        self.bot = bot
        self.owner = owner
        keys = _shop_armor_keys_by_tier().get(tier_key, [])
        self.add_item(ShopBuySelect(bot, owner, "armor", keys, equipment_parent))
        back_tier = discord.ui.Button(label="← Cấp Bậc Khác", style=discord.ButtonStyle.secondary, row=1)
        back_eq = discord.ui.Button(label="← Trang Bị", style=discord.ButtonStyle.secondary, row=1)

        async def _back_tier(interaction: discord.Interaction):
            await interaction.response.edit_message(
                embed=build_shop_embed(bot, owner), view=ShopHomeView(bot, owner, equipment_parent))

        async def _back_eq(interaction: discord.Interaction):
            await interaction.response.edit_message(
                embed=build_equipment_embed(bot, owner), view=equipment_parent)

        back_tier.callback = _back_tier
        back_eq.callback = _back_eq
        self.add_item(back_tier)
        self.add_item(back_eq)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
            return False
        return True


_SHOP_PARTS = ("weapon", "armor", "accessory", "shield")


class ShopHomeView(discord.ui.View):
    def __init__(self, bot, owner: discord.abc.User, parent: EquipmentHomeView, parts=_SHOP_PARTS):
        super().__init__(timeout=180)
        self.bot = bot
        self.owner = owner
        self.equipment_home = parent
        self.parts = tuple(parts)
        if "weapon" in parts:
            self.add_item(WeaponClassPickSelect(bot, owner, parent))
        if "armor" in parts:
            self.add_item(ArmorTierPickSelect(bot, owner, parent))
        if "accessory" in parts:
            self.add_item(ShopBuySelect(bot, owner, "accessory", shop_accessory_keys(), parent))
        if "shield" in parts:
            self.add_item(ShopBuySelect(bot, owner, "shield", shop_shield_keys(), parent))
        back = discord.ui.Button(label="← Quay Lại", style=discord.ButtonStyle.secondary, row=4)

        async def _back(interaction: discord.Interaction):
            if interaction.user.id != owner.id:
                await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
                return
            embed = build_equipment_embed(bot, owner)
            await interaction.response.edit_message(embed=embed, view=parent)

        back.callback = _back
        self.add_item(back)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải Hồn Thư của bạn!", ephemeral=True)
            return False
        return True


# =================================================================
# 🩹 TỰ CHẨN ĐOÁN + TỰ SỬA khi Discord trả 5xx cho payload Cửa Hàng.
# Thử tách từng dropdown -> tìm dropdown hỏng -> nhị phân tìm item_key hỏng ->
# thêm vào _BAD_SHOP_KEYS (ẩn khỏi Cửa Hàng) và log rõ để bạn sửa data.
# =================================================================
async def _try_edit(interaction: discord.Interaction, **kwargs) -> bool:
    try:
        await interaction.edit_original_response(**kwargs)
        return True
    except discord.HTTPException as e:
        if e.status < 500 and e.status != 400:
            raise
        return False


async def _find_bad_keys(interaction, bot, owner, parent, kind: str, keys: list[str], embed) -> list[str]:
    """Nhị phân: trả về các key làm Discord từ chối (view chỉ chứa 1 dropdown + nút Quay Lại)."""
    if not keys:
        return []

    class _Probe(discord.ui.View):
        def __init__(self):
            super().__init__(timeout=60)
            self.add_item(ShopBuySelect(bot, owner, kind, keys, parent))
            self.add_item(discord.ui.Button(label="Quay Lại", row=1))

    if await _try_edit(interaction, embed=embed, view=_Probe()):
        return []
    if len(keys) == 1:
        return keys
    mid = len(keys) // 2
    return (await _find_bad_keys(interaction, bot, owner, parent, kind, keys[:mid], embed)
            + await _find_bad_keys(interaction, bot, owner, parent, kind, keys[mid:], embed))


async def open_shop_resilient(interaction: discord.Interaction, bot, owner, parent) -> None:
    global _PLAIN_LABELS
    embed = build_shop_embed(bot, owner)
    for _try in range(2):  # 5xx thoáng qua từ phía Discord -> thử lại 1 lần trước khi chẩn đoán
        if await _try_edit(interaction, embed=embed, view=ShopHomeView(bot, owner, parent)):
            return
        await asyncio.sleep(1.0)
    _EQ_LOG.warning("[shop] payload đầy đủ bị Discord từ chối (5xx) 2 lần -> bắt đầu chẩn đoán")
    if not _PLAIN_LABELS and not await _try_edit(
            interaction, embed=embed, view=ShopHomeView(bot, owner, parent, parts=("weapon",))):
        _PLAIN_LABELS = True
        _EQ_LOG.error("[shop] dropdown Vũ Khí bị từ chối -> chuyển sang nhãn KHÔNG emoji")
    key_src = {"accessory": shop_accessory_keys(), "shield": shop_shield_keys()}
    for _tk, _ks in _shop_armor_keys_by_tier().items():
        key_src[f"armor:{_tk}"] = _ks
    dropped = []
    for kind, keys in key_src.items():
        kind = kind.split(":")[0]
        bad = await _find_bad_keys(interaction, bot, owner, parent, kind, list(keys)[:25], embed)
        for k in bad:
            _, item = eq._lookup_any(k)  # noqa: SLF001
            _EQ_LOG.error("[shop] ITEM GÂY LỖI DISCORD: kind=%s key=%r name=%r data=%r", kind, k,
                          (item or {}).get("name"), item)
            _BAD_SHOP_KEYS.add(k)
            dropped.append(k)
    # vũ khí: chọn trường phái (không có item_key) — nếu hỏng thì chỉ ghi log
    view = ShopHomeView(bot, owner, parent)
    if await _try_edit(interaction, embed=embed, view=view):
        note = ""
        if dropped:
            note = ("⚠️ Một số món tạm ẩn vì dữ liệu lỗi: " + ", ".join(f"`{k}`" for k in dropped[:10]))
        if note:
            await interaction.followup.send(note, ephemeral=True)
        return
    # vẫn hỏng -> lỗi nằm ở embed hoặc dropdown Vũ Khí: thử embed trần
    _EQ_LOG.error("[shop] vẫn lỗi sau khi ẩn item hỏng — thử embed tối giản + chỉ dropdown Vũ Khí")
    plain = discord.Embed(title="🛒 Cửa Hàng Trang Bị", color=COLOR_EQUIP)
    plain.set_footer(text=embed.footer.text or "")
    for parts in (("weapon",), ("armor",), ("accessory",), ("shield",), ()):
        if await _try_edit(interaction, embed=plain, view=ShopHomeView(bot, owner, parent, parts=parts)):
            _EQ_LOG.error("[shop] chỉ hiển thị được parts=%s (embed tối giản)", parts)
            await interaction.followup.send(
                "⚠️ Cửa Hàng đang chạy chế độ rút gọn vì Discord từ chối một phần dữ liệu. Admin đã có log.",
                ephemeral=True)
            return
    raise RuntimeError("Discord từ chối mọi biến thể Cửa Hàng")


# =================================================================
# 🎬 COG — entry điểm riêng `/trang_bi` (dùng ngay được độc lập); xem HƯỚNG DẪN cuối
# file để gắn 1 nút "🎒 Trang Bị" thẳng vào View `/hon_thu` chính.
# =================================================================
class SoulBookEquipmentCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="trang_bi",
        description="Mở trang Trang Bị trong Hồn Thư — equip/gỡ Vũ Khí, Giáp, Phụ Kiện, Khiên bằng nút bấm.",
    )
    async def trang_bi(self, ctx: commands.Context):
        view = EquipmentHomeView(self.bot, ctx.author)
        embed = build_equipment_embed(self.bot, ctx.author)
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(SoulBookEquipmentCog(bot))


# =================================================================
# 📌 HƯỚNG DẪN GẮN VÀO `/hon_thu` (cogs/soul_book.py, KHÔNG có trong bản upload nên
# KHÔNG tự sửa mù ở đây) — thêm ĐÚNG 1 nút vào View chính của Hồn Thư:
#
#   from cogs.soul_book_equipment import EquipmentHomeView, build_equipment_embed
#
#   # trong __init__ của View Hồn Thư hiện có, thêm 1 nút:
#   self.equip_button = discord.ui.Button(label="Trang Bị", emoji="🎒", row=<hàng trống>)
#   self.equip_button.callback = self.on_open_equipment
#   self.add_item(self.equip_button)
#
#   async def on_open_equipment(self, interaction: discord.Interaction):
#       view = EquipmentHomeView(self.bot, self.author)
#       embed = build_equipment_embed(self.bot, self.author)
#       await interaction.response.edit_message(embed=embed, view=view)
#       view.message = interaction.message
#
# (Nút "← Quay Lại Hồn Thư" có thể thêm tương tự ở EquipmentHomeView bằng cách truyền
# thêm 1 View "hon_thu_view" vào constructor và gọi lại interaction.response.edit_message
# với embed/view gốc — để nguyên đơn giản ở bản đầu này, KHÔNG bắt buộc.)
# =================================================================