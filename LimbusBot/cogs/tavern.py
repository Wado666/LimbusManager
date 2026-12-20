"""cogs/tavern.py

Cog "Quán Xá" — Thanh Đói/Khát (core/hunger.py) + hệ Quán (data/shops.py):
    1. Lệnh ADMIN (chỉ `!` prefix, theo đúng yêu cầu — KHÔNG đăng ký Slash) để cộng/
       trừ/đặt thẳng Đói-Khát thủ công cho 1 thành viên bất kỳ: `!hunger_add`,
       `!hunger_remove`, `!hunger_set`, `!thirst_add`, `!thirst_remove`, `!thirst_set`,
       `!hunger_thirst_fill`.
    2. Lệnh `!give <shop_key> <item_key> <member> [số_lượng]` — CHỈ role Chủ Quán ĐÚNG
       của quán đó (config.py::SHOP_OWNER_ROLE_IDS, hoặc Admin/Owner bot) mới tặng
       được. KHÔNG đụng tới ví Lunacy/Vé Quay (core/economy.py) — tiền đã được thu qua
       bot tiền tệ KHÁC (UnbelievaBoat, ₡) ở ngoài, lệnh này chỉ CỘNG THẲNG món vào
       Túi Đồ (Kho Đồ) của người nhận — xem mục 3 dưới đây, KHÔNG còn cộng thẳng Đói/
       Khát ngay lúc tặng nữa (đổi hành vi từ bản trước: món ăn/uống giờ CẤT vào túi,
       không tự động ăn/uống hộ).
    3. Túi Đồ Ăn/Uống — dùng LẠI đúng hệ Kho Đồ chung `core/inventory.py`
       (`bot.player_inventory`, đã được `core/storage.py` lưu/nạp sẵn cho Cổ Vật —
       KHÔNG cần sửa gì thêm ở storage.py, món ăn/uống chỉ là thêm entry MỚI trong
       CÙNG 1 dict đó). Để không đụng độ với item_key của Cổ Vật
       (`data/artifacts.py`, VD "rusty_coin"), mỗi món quán được lưu dưới 1 key
       namespace riêng dạng `food:<shop_key>:<item_key>` (xem `_food_key()` /
       `_parse_food_key()` bên dưới) — hoàn toàn tách biệt khỏi Cổ Vật Dungeon dù
       CHUNG 1 dict lưu trữ.
           - `!dung <shop_key> <item_key> [số_lượng]` / `/dung` — TỰ MÌNH dùng món
             đã có trong Túi Đồ, BẤT CỨ LÚC NÀO (không cần đang ở quán, không cần chủ
             quán có mặt) — lúc này mới thật sự cộng Đói/Khát, tự động biết món đó
             cộng Đói (`item["hunger"]`), Khát (`item["thirst"]`) hay cả hai, giống
             hệt cách `!give` bản cũ tự suy luận.
             🆕 CÙNG lệnh `/dung` này còn dùng được LUÔN cho vật tư dạng "item" mua ở
             Kho Vật Tư (Bình Hồi Phục/Bình Ma Lực, data/guild_supplies.py) — gọi dạng
             `/dung kho_vat_tu <item_key>` (SUPPLY_DEPOT_SHOP_KEY là "shop_key" ẢO cố
             định, KHÔNG phải 1 quán thật trong data/shops.py) — hồi % Sinh Mệnh Tuần/
             Mana thay vì Đói/Khát, xem `_dung_supply_item()` bên dưới.
           - `!dut <shop_key> <item_key> <@member> [số_lượng]` / `/dut` — ĐÚT món ăn/
             uống CHO NGƯỜI KHÁC: món bị TRỪ khỏi Túi Đồ của NGƯỜI ĐÚT (ctx.author),
             nhưng Đói/Khát được cộng cho NGƯỜI ĐƯỢC ĐÚT (`member`) — ngược hoàn toàn
             với `/dung` (tự dùng, tự trừ, tự cộng). Không đút được cho chính mình
             (dùng `/dung`) hoặc cho bot.
           - `!tui_do_an` / `/tui_do_an` — xem danh sách món ăn/uống đang có trong Túi
             Đồ (số lượng từng món), của chính mình hoặc người khác nếu là Admin.
    4. Lệnh công khai (hybrid, `!` lẫn `/`) để bất kỳ ai xem menu quán / Đói-Khát của
       chính mình: `!menu`/`/menu`, `!shops`/`/shops`, `!hunger_thirst`/`/hunger_thirst`.

Thêm quán mới KHÔNG cần sửa gì ở file này — chỉ cần thêm entry vào data/shops.py rồi
điền role .env tương ứng (xem docstring đầu data/shops.py).
"""
import discord
from discord.ext import commands
from discord import app_commands

import config
from core import guild_config as gcfg
from core import hunger
from core import cooking  # 🍲 Nấu ăn + nhiễm ma lực (core/cooking.py)
from core.economy import starvation_penalty_active, hardcore_hp_display
from core.storage import save_state
from core.ui_helpers import add_field_chunked
from core import guild_supplies as gs
from core.inventory import (
    add_item as inv_add_item,
    remove_item as inv_remove_item,
    get_item_count as inv_get_item_count,
    get_inventory as inv_get_inventory,
    FOOD_KEY_PREFIX,
)
from data.shops import SHOPS, SHOP_KEYS, get_shop, get_item, shop_display_name, items_by_category
from data.guild_supplies import SUPPLY_DEPOT_SHOP_KEY, get_supply as get_supply_item

# Tiền tố namespace cho item_key món quán khi lưu trong `bot.player_inventory` (dùng
# CHUNG dict với Cổ Vật Dungeon — core/inventory.py) — xem docstring mục 3 ở trên.
# GIỜ import THẲNG từ core/inventory.py (nguồn duy nhất) thay vì định nghĩa riêng ở đây
# — tránh 2 nơi định nghĩa cùng 1 hằng số dễ lệch nhau (đã từng gây bug: cogs/dungeon.py
# ::/inventory không biết tiền tố này, hiển thị nhầm món ăn/uống thành Cổ Vật hỏng).


def _food_key(shop_key: str, item_key: str) -> str:
    """Key namespace lưu trong Kho Đồ chung, VD 'food:quan_ruou_ven_duong:bia_lon'."""
    return f"{FOOD_KEY_PREFIX}{shop_key}:{item_key}"


def _parse_food_key(food_key: str) -> tuple[str, str] | None:
    """Ngược lại `_food_key()` — trả về (shop_key, item_key), None nếu `food_key`
    không đúng định dạng món quán (VD lỡ là key Cổ Vật thường, không có tiền tố)."""
    if not food_key.startswith(FOOD_KEY_PREFIX):
        return None
    rest = food_key[len(FOOD_KEY_PREFIX):]
    shop_key, sep, item_key = rest.partition(":")
    if not sep:
        return None
    return shop_key, item_key


class TavernCog(commands.Cog):
    """Cog Thanh Đói/Khát + Quán Xá."""

    def __init__(self, bot):
        self.bot = bot

    # =================================================================
    # 🔒 Helper quyền hạn
    # =================================================================
    @staticmethod
    def _is_admin(ctx: commands.Context) -> bool:
        return isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator

    @staticmethod
    def _can_manage_shop(ctx: commands.Context, shop_key: str) -> bool:
        """True nếu ctx.author đủ quyền `!give` cho ĐÚNG quán `shop_key` — Admin server
        LUÔN được (giống mọi lệnh Admin khác trong bot), hoặc có ĐÚNG role Chủ Quán của
        quán đó (config.SHOP_OWNER_ROLE_IDS[shop_key]). Role Chủ Quán của quán KHÁC
        KHÔNG dùng chéo được — mỗi quán tách biệt hoàn toàn."""
        if TavernCog._is_admin(ctx):
            return True
        if not isinstance(ctx.author, discord.Member) or ctx.guild is None:
            return False
        role_id = gcfg.get_role_id(ctx.bot, ctx.guild.id, "shop_owner", shop_key)
        if not role_id:
            return False
        return any(r.id == role_id for r in ctx.author.roles)

    # =================================================================
    # 🍗💧 LỆNH ADMIN — chỉ prefix `!`, KHÔNG đăng ký Slash (đúng yêu cầu)
    # =================================================================
    @commands.command(name="hunger_add", help="[ADMIN] Cộng thêm Đói cho 1 người (kẹp trần 100).")
    @commands.has_permissions(administrator=True)
    async def hunger_add(self, ctx: commands.Context, member: discord.Member, amount: int):
        if amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0!")
        before, _ = hunger.get_state(self.bot, member.id)
        after = hunger.add_hunger(self.bot, member.id, amount)
        self._safe_save()
        await ctx.send(
            f"🍗 [ADMIN] Đã cộng **{amount}** Đói cho **{member.display_name}** — "
            f"`{before}` → `{after}` {hunger.render_bar(after)}"
        )

    @commands.command(name="hunger_remove", help="[ADMIN] Trừ Đói của 1 người (kẹp sàn 0).")
    @commands.has_permissions(administrator=True)
    async def hunger_remove(self, ctx: commands.Context, member: discord.Member, amount: int):
        if amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0!")
        before, _ = hunger.get_state(self.bot, member.id)
        after = hunger.add_hunger(self.bot, member.id, -amount)
        self._safe_save()
        await ctx.send(
            f"🍗 [ADMIN] Đã trừ **{amount}** Đói của **{member.display_name}** — "
            f"`{before}` → `{after}` {hunger.render_bar(after)}"
        )

    @commands.command(name="hunger_set", help="[ADMIN] Đặt THẲNG Đói của 1 người về đúng giá trị (0-100).")
    @commands.has_permissions(administrator=True)
    async def hunger_set(self, ctx: commands.Context, member: discord.Member, amount: int):
        if not (0 <= amount <= 100):
            return await ctx.send("❌ `amount` phải nằm trong khoảng 0-100!")
        before, _ = hunger.get_state(self.bot, member.id)
        after = hunger.set_hunger(self.bot, member.id, amount)
        self._safe_save()
        await ctx.send(
            f"🍗 [ADMIN] Đã đặt Đói của **{member.display_name}** — "
            f"`{before}` → `{after}` {hunger.render_bar(after)}"
        )

    @commands.command(name="thirst_add", help="[ADMIN] Cộng thêm Khát cho 1 người (kẹp trần 100).")
    @commands.has_permissions(administrator=True)
    async def thirst_add(self, ctx: commands.Context, member: discord.Member, amount: int):
        if amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0!")
        _, before = hunger.get_state(self.bot, member.id)
        after = hunger.add_thirst(self.bot, member.id, amount)
        self._safe_save()
        await ctx.send(
            f"💧 [ADMIN] Đã cộng **{amount}** Khát cho **{member.display_name}** — "
            f"`{before}` → `{after}` {hunger.render_bar(after)}"
        )

    @commands.command(name="thirst_remove", help="[ADMIN] Trừ Khát của 1 người (kẹp sàn 0).")
    @commands.has_permissions(administrator=True)
    async def thirst_remove(self, ctx: commands.Context, member: discord.Member, amount: int):
        if amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0!")
        _, before = hunger.get_state(self.bot, member.id)
        after = hunger.add_thirst(self.bot, member.id, -amount)
        self._safe_save()
        await ctx.send(
            f"💧 [ADMIN] Đã trừ **{amount}** Khát của **{member.display_name}** — "
            f"`{before}` → `{after}` {hunger.render_bar(after)}"
        )

    @commands.command(name="thirst_set", help="[ADMIN] Đặt THẲNG Khát của 1 người về đúng giá trị (0-100).")
    @commands.has_permissions(administrator=True)
    async def thirst_set(self, ctx: commands.Context, member: discord.Member, amount: int):
        if not (0 <= amount <= 100):
            return await ctx.send("❌ `amount` phải nằm trong khoảng 0-100!")
        _, before = hunger.get_state(self.bot, member.id)
        after = hunger.set_thirst(self.bot, member.id, amount)
        self._safe_save()
        await ctx.send(
            f"💧 [ADMIN] Đã đặt Khát của **{member.display_name}** — "
            f"`{before}` → `{after}` {hunger.render_bar(after)}"
        )

    @commands.command(
        name="hunger_thirst_fill",
        help="[ADMIN] Đưa THẲNG cả Đói lẫn Khát của 1 người về ĐẦY 100 ngay lập tức.",
    )
    @commands.has_permissions(administrator=True)
    async def hunger_thirst_fill(self, ctx: commands.Context, member: discord.Member):
        before_h, before_t = hunger.get_state(self.bot, member.id)
        after_h, after_t = hunger.fill_both(self.bot, member.id)
        self._safe_save()
        await ctx.send(
            f"✨ [ADMIN] Đã đưa Đói/Khát của **{member.display_name}** về ĐẦY.\n"
            f"🍗 Đói: `{before_h}` → `{after_h}` | 💧 Khát: `{before_t}` → `{after_t}`"
        )

    def _safe_save(self) -> None:
        try:
            save_state(self.bot)
        except Exception:
            pass

    # =================================================================
    # 🍽️ CHỦ QUÁN — `!give` (prefix, role riêng theo từng quán)
    #
    # ⚠️ ĐỔI HÀNH VI: từ bản này, `!give` KHÔNG còn cộng thẳng Đói/Khát ngay lúc tặng
    # nữa — món được CẤT vào Túi Đồ (core/inventory.py, key namespace `food:...`) của
    # người nhận, họ tự `!dung` ra dùng bất cứ lúc nào (xem mục 3 ở docstring đầu file).
    # =================================================================
    @commands.command(
        name="give",
        help=(
            "[Chủ Quán] Tặng 1 món ăn/nước uống cho khách — CẤT vào Túi Đồ của họ "
            "(KHÔNG cộng Đói/Khát ngay, khách tự !dung ra dùng lúc nào tuỳ ý). "
            "KHÔNG trừ Lunacy/Vé Quay (tiền đã thu qua bot tiền tệ khác). "
            "Cú pháp: !give <quán> <món> <@khách> [số_lượng]"
        ),
    )
    async def give(
        self, ctx: commands.Context, shop_key: str, item_key: str,
        member: discord.Member, qty: int = 1,
    ):
        shop = get_shop(shop_key)
        if shop is None:
            valid = ", ".join(f"`{k}`" for k in SHOP_KEYS) or "_(chưa có quán nào)_"
            return await ctx.send(f"❌ Không tìm thấy quán `{shop_key}`. Các quán hiện có: {valid}")

        is_bot_owner = await self.bot.is_owner(ctx.author)
        if not is_bot_owner and not self._can_manage_shop(ctx, shop_key):
            role_id = gcfg.get_role_id(self.bot, ctx.guild.id, "shop_owner", shop_key) if ctx.guild else 0
            if not role_id:
                return await ctx.send(
                    f"❌ Quán **{shop_display_name(shop_key)}** CHƯA có role Chủ Quán cho server này — "
                    "dùng `/server_setup_roles` để tự tạo, hoặc `/server_role_set` để gán role có sẵn "
                    f"(category `shop_owner`, subkey `{shop_key}`)."
                )
            return await ctx.send(
                f"❌ Chỉ **Chủ Quán {shop_display_name(shop_key)}** (hoặc Admin) mới dùng được lệnh này!"
            )

        item = get_item(shop_key, item_key)
        if item is None:
            return await ctx.send(
                f"❌ Không tìm thấy món `{item_key}` trong **{shop_display_name(shop_key)}** — "
                f"dùng `!menu {shop_key}` để xem đầy đủ danh sách + đúng key từng món."
            )

        qty = max(1, min(20, qty))  # kẹp 1-20/lượt, tránh gõ nhầm số khổng lồ

        food_key = _food_key(shop_key, item_key)
        new_count = inv_add_item(self.bot, member.id, food_key, qty)
        self._safe_save()

        qty_text = f" x{qty}" if qty > 1 else ""
        embed = discord.Embed(
            title="🎒 Đã Cất Vào Túi Đồ",
            description=(
                f"**{ctx.author.display_name}** ({shop_display_name(shop_key)}) đã tặng "
                f"**{item['name']}{qty_text}** cho {member.mention} — CẤT thẳng vào Túi Đồ, "
                f"hiện có **{new_count}** món này."
            ),
            color=config.COLOR_TAVERN,
        )
        bits = []
        if item["hunger"]:
            bits.append(f"🍗 +{item['hunger']} Đói/món")
        if item["thirst"]:
            bits.append(f"💧 +{item['thirst']} Khát/món")
        if bits:
            embed.add_field(name="Hiệu Ứng Khi Dùng", value=" · ".join(bits), inline=False)
        if item.get("alcohol"):
            embed.set_footer(text="🍷 Đồ uống có cồn — hồi Khát ít hơn nước thường do gây mất nước.")
        embed.add_field(
            name="💡 Dùng Thế Nào?",
            value=f"`!dung {shop_key} {item_key}` (hoặc `/dung`) — dùng bất cứ lúc nào, không cần chờ ở quán.",
            inline=False,
        )
        await ctx.send(embed=embed)

    # =================================================================
    # 🎒 TÚI ĐỒ ĂN/UỐNG — dùng lại core/inventory.py, key namespace `food:...`
    # =================================================================
    async def _dung_supply_item(self, ctx: commands.Context, item_key: str, qty: int):
        """Nhánh riêng của `/dung` khi shop_key == SUPPLY_DEPOT_SHOP_KEY — dùng vật tư
        dạng "item" mua từ Kho Vật Tư (data/guild_supplies.py), hồi % Sinh Mệnh Tuần/
        Mana thay vì Đói/Khát. Xem core/guild_supplies.py::use_supply_item()."""
        supply = get_supply_item(item_key)
        if supply is None or supply["effect"]["type"] != "item":
            return await ctx.send(
                f"❌ Không tìm thấy vật tư dạng dùng-sau `{item_key}` ở Kho Vật Tư — "
                f"dùng `/guildhall_kho` để xem đúng key.",
                ephemeral=True,
            )

        result = gs.use_supply_item(self.bot, ctx.author.id, item_key, qty)
        if not result["ok"]:
            if result["reason"] == "insufficient":
                return await ctx.send(
                    f"❌ Bạn chỉ có **{result['have']}** **{supply['name']}** trong Túi Đồ, "
                    f"không đủ **{qty}** để dùng — mua thêm qua `/guildhall_mua` (đứng đúng "
                    f"Kho Vật Tư).",
                    ephemeral=True,
                )
            # 🆕 3 lý do riêng của "babel_restore_floor" (core/babel_tower.py::
            # activate_restore_floor()) — trước đây rơi hết vào câu chung chung bên
            # dưới, KHÔNG nói rõ lý do lẫn việc vật tư không hề bị mất (đã được
            # core/guild_supplies.py::use_supply_item() tự hoàn lại Túi Đồ trước khi
            # trả lỗi về đây).
            if result["reason"] == "invalid_qty":
                return await ctx.send(
                    f"❌ **{supply['name']}** chỉ dùng được `qty=1` mỗi lần (không phải hiệu "
                    f"ứng cộng dồn theo số lượng).",
                    ephemeral=True,
                )
            if result["reason"] == "no_training":
                return await ctx.send(
                    f"❌ Chưa có trường phái kiếm nào để luyện timeskip. Hãy luyện một buổi ở "
                    f"Hồn Thư → Kiếm Đạo trước; vật phẩm **không bị mất**.",
                    ephemeral=True,
                )
            if result["reason"] == "invalid_days":
                return await ctx.send("❌ Số ngày timeskip không hợp lệ.", ephemeral=True)
            if result["reason"] == "lifespan_exhausted":
                return await ctx.send(
                    "❌ Tuổi Thọ Hồn Thư của bạn đã cạn — không thể timeskip thêm. "
                    "Vật phẩm **không bị mất**, vẫn còn trong Túi Đồ.",
                    ephemeral=True,
                )
            if result["reason"] == "choose_school_first":
                # Đã đủ điều kiện thăng Thượng Cấp nhưng chưa chọn lưu phái: core dừng ngay, CHƯA trừ item nào.
                return await ctx.send(
                    "❌ Bạn đã đủ điều kiện thăng **Thượng Cấp** — hãy vào 📖 Hồn Thư → 🗡️ Kiếm Đạo, "
                    "bấm **Thăng Thượng Cấp** để chọn lưu phái rồi mới dùng tiếp. "
                    "Vật phẩm **không bị mất**, vẫn còn trong Túi Đồ.",
                    ephemeral=True,
                )
            if result["reason"] == "already_active":
                return await ctx.send(
                    f"❌ Bạn đang khôi phục dở **Tầng {result['floor']}** rồi — dọn sạch tầng đó "
                    f"trước (`/babel_enter` sẽ đưa bạn vào) rồi mới dùng tiếp được. Vật tư "
                    f"**không bị mất**, vẫn còn trong Túi Đồ.",
                    ephemeral=True,
                )
            if result["reason"] == "not_cleared_yet":
                return await ctx.send(
                    f"❌ Bạn mới dọn tới **Tầng {result['highest']}** — chưa vượt tầng cần khôi "
                    f"phục nên chưa cần dùng (cứ leo bình thường, không tốn vật tư). Vật tư "
                    f"**không bị mất**, vẫn còn trong Túi Đồ.",
                    ephemeral=True,
                )
            return await ctx.send(f"❌ Không dùng được **{supply['name']}** lúc này.", ephemeral=True)

        self._safe_save()

        kind = result["kind"]

        # 🆕 "babel_restore_floor" — KHÔNG hồi % HP/Mana như 2 kind dưới, nên tách
        # nhánh embed riêng NGAY TỪ ĐẦU (result không có "gained"/"value_after"/"cap",
        # dùng chung code bên dưới sẽ KeyError). Xem core/guild_supplies.py::
        # use_supply_item() nhánh "babel_restore_floor" để biết shape kết quả.
        if kind == "babel_restore_floor":
            embed = discord.Embed(
                title="🕰️ Đã Kích Hoạt Khôi Phục Tiến Trình Tầng",
                description=(
                    f"{ctx.author.mention} đã dùng **{supply['name']}** — tiến trình được đưa về "
                    f"**Tầng {result['floor']}**.\n"
                    f"Dùng `/babel_enter` (không chỉ định tầng) ở Sảnh Chính để vào lại. Dọn sạch "
                    f"xong bạn sẽ tự quay về **Tầng {result['resume_floor']}**.\n"
                    f"Còn lại **{result['remaining']}** trong Túi Đồ."
                ),
                color=config.COLOR_TAVERN,
            )
            await ctx.send(embed=embed)
            return

        if kind == "sword_path_timeskip_days":
            from data.sword_path import SWORD_SCHOOLS, get_stage
            from data.weapons import WEAPON_CLASSES
            stage_data = get_stage(result["stage"])
            stage_name = stage_data["name"] if stage_data else f"Cấp {result['stage']}"
            class_name = WEAPON_CLASSES.get(result.get("class_key"), {}).get("display_name", "kiếm")
            # Lưu phái CHỈ tồn tại từ Thượng Cấp — trước đó `school` trong kết quả chỉ là giá trị mặc định, không hiện.
            school_part = ""
            if result["stage"] >= 3:
                school_name = SWORD_SCHOOLS.get(result["school"], {}).get("name", result["school"])
                school_part = f" · Lưu phái **{school_name}**"
            desc = (
                f"{ctx.author.mention} đã bỏ qua **{result['days']} ngày** và mô phỏng "
                f"**{result['sessions']} buổi luyện** cho **{class_name}**{school_part} ({stage_name}).\n"
                f"Tiến độ hiện tại: **{result['xp']:.0f}/{result['required']:.0f} XP**"
                f" · Thức tỉnh MPKK: **{'Có' if result['awakened'] else 'Chưa'}**\n"
                f"Còn lại **{result['remaining']}** vật phẩm timeskip."
            )
            if result.get("capped_by_lifespan"):
                desc += "\n⏳ Timeskip bị cắt ngắn vì **Tuổi Thọ Hồn Thư** không còn đủ ngày."
            if result.get("paused_for_school"):
                desc += ("\n🎓 **Đã đủ điều kiện thăng Thượng Cấp** — timeskip dừng lại để bạn tự chọn lưu phái: "
                         "vào 📖 Hồn Thư → 🗡️ Kiếm Đạo → **Thăng Thượng Cấp**.")
            embed = discord.Embed(
                title="⌛ Timeskip Tu Luyện Hoàn Tất",
                description=desc,
                color=config.COLOR_TAVERN,
            )
            await ctx.send(embed=embed)
            return

        stat_name, emoji = {
            "heal_hardcore_hp_percent": ("Sinh Mệnh Tuần", "❤️"),
            "heal_mana_percent": ("Mana", "🔷"),
        }.get(kind, ("?", "✨"))

        qty_text = f" x{qty}" if qty > 1 else ""
        embed = discord.Embed(
            title="🍽️ Đã Dùng",
            description=(
                f"{ctx.author.mention} đã dùng **{supply['name']}{qty_text}** — "
                f"còn lại **{result['remaining']}** trong Túi Đồ."
            ),
            color=config.COLOR_TAVERN,
        )
        embed.add_field(
            name=f"{emoji} {stat_name}",
            value=f"+{result['gained']} — hiện `{result['value_after']}/{result['cap']}`",
            inline=True,
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="dung",
        description="Dùng 1 món trong Túi Đồ — đồ ăn/uống Quán Xá, HOẶC vật tư Kho Vật Tư (Bình Hồi Phục/Bình Ma Lực...).",
    )
    @app_commands.describe(
        shop_key=f"Key của quán đã tặng món (xem qua /shops), hoặc `{SUPPLY_DEPOT_SHOP_KEY}` cho vật tư Kho Vật Tư",
        item_key="Key của món/vật tư (xem qua /menu hoặc /guildhall_kho)",
        qty="Số lượng muốn dùng cùng lúc (mặc định 1)",
    )
    async def dung(
        self, ctx: commands.Context, shop_key: str, item_key: str, qty: int = 1,
    ):
        if qty <= 0:
            return await ctx.send("❌ `qty` phải lớn hơn 0!", ephemeral=True)

        # 🔑 Kho Vật Tư (Goll, data/guild_supplies.py) — RẼ NHÁNH riêng hoàn toàn khỏi
        # hệ Quán Xá (Đói/Khát, data/shops.py) bên dưới, chỉ dùng CHUNG đúng 1 lệnh
        # /dung như đã chốt — phân biệt bằng sentinel shop_key cố định.
        if shop_key == SUPPLY_DEPOT_SHOP_KEY:
            return await self._dung_supply_item(ctx, item_key, qty)

        item = get_item(shop_key, item_key)
        if item is None:
            return await ctx.send(
                f"❌ Không tìm thấy món `{item_key}` trong quán `{shop_key}` — "
                f"dùng `/tui_do_an` để xem đúng key các món bạn đang có.",
                ephemeral=True,
            )

        food_key = _food_key(shop_key, item_key)
        have = inv_get_item_count(self.bot, ctx.author.id, food_key)
        if have < qty:
            return await ctx.send(
                f"❌ Bạn chỉ có **{have}** **{item['name']}** trong Túi Đồ, không đủ **{qty}** để dùng.",
                ephemeral=True,
            )

        inv_remove_item(self.bot, ctx.author.id, food_key, qty)

        before_h, before_t = hunger.get_state(self.bot, ctx.author.id)
        after_h, after_t = before_h, before_t
        if item["hunger"]:
            after_h = hunger.add_hunger(self.bot, ctx.author.id, item["hunger"] * qty)
        if item["thirst"]:
            after_t = hunger.add_thirst(self.bot, ctx.author.id, item["thirst"] * qty)

        # 💎 Nhiễm ma lực (món nấu nhiễm ẩn / món quán trúng tỉ lệ cố định) + hồi Mana của món nấu.
        eat_event = cooking.on_eat(
            self.bot, eater_id=ctx.author.id, owner_id=ctx.author.id,
            shop_key=shop_key, item_key=item_key, qty=qty, stock_before=have,
        )
        self._safe_save()

        remaining = inv_get_item_count(self.bot, ctx.author.id, food_key)
        qty_text = f" x{qty}" if qty > 1 else ""
        embed = discord.Embed(
            title="🍽️ Đã Dùng",
            description=f"{ctx.author.mention} đã dùng **{item['name']}{qty_text}** — còn lại **{remaining}** trong Túi Đồ.",
            color=config.COLOR_TAVERN,
        )
        if item["hunger"]:
            embed.add_field(name="🍗 Đói", value=f"`{before_h}` → `{after_h}`", inline=True)
        if item["thirst"]:
            embed.add_field(name="💧 Khát", value=f"`{before_t}` → `{after_t}`", inline=True)
        for _name, _value in cooking.eat_event_fields(eat_event):
            embed.add_field(name=_name, value=_value, inline=False)
        if item.get("alcohol"):
            embed.set_footer(text="🍷 Đồ uống có cồn — hồi Khát ít hơn nước thường do gây mất nước.")
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="dut",
        description="Đút 1 món ăn/uống từ Túi Đồ CỦA BẠN cho người khác — tiêu hao từ túi bạn, cộng Đói/Khát cho họ.",
    )
    @app_commands.describe(
        shop_key="Key của quán đã tặng món (xem qua /shops)",
        item_key="Key của món trong quán đó (xem qua /menu)",
        member="Người bạn muốn đút ăn/uống",
        qty="Số lượng muốn đút cùng lúc (mặc định 1)",
    )
    async def dut(
        self, ctx: commands.Context, shop_key: str, item_key: str,
        member: discord.Member, qty: int = 1,
    ):
        if qty <= 0:
            return await ctx.send("❌ `qty` phải lớn hơn 0!", ephemeral=True)

        if member.id == ctx.author.id:
            return await ctx.send(
                "❌ Tự đút cho chính mình thì dùng `/dung` là được rồi, không cần `/dut`!",
                ephemeral=True,
            )

        if member.bot:
            return await ctx.send("❌ Không đút ăn/uống được cho bot!", ephemeral=True)

        item = get_item(shop_key, item_key)
        if item is None:
            return await ctx.send(
                f"❌ Không tìm thấy món `{item_key}` trong quán `{shop_key}` — "
                f"dùng `/tui_do_an` để xem đúng key các món bạn đang có.",
                ephemeral=True,
            )

        # ⚠️ Trừ TỪ TÚI ĐỒ CỦA NGƯỜI ĐÚT (ctx.author), KHÔNG phải người được đút — đây
        # là điểm khác biệt cốt lõi so với `/dung` (tự dùng, tự trừ túi mình).
        food_key = _food_key(shop_key, item_key)
        have = inv_get_item_count(self.bot, ctx.author.id, food_key)
        if have < qty:
            return await ctx.send(
                f"❌ Bạn chỉ có **{have}** **{item['name']}** trong Túi Đồ, không đủ "
                f"**{qty}** để đút cho {member.mention}.",
                ephemeral=True,
            )

        inv_remove_item(self.bot, ctx.author.id, food_key, qty)

        # Đói/Khát được cộng cho NGƯỜI ĐƯỢC ĐÚT (member), không phải người đút.
        before_h, before_t = hunger.get_state(self.bot, member.id)
        after_h, after_t = before_h, before_t
        if item["hunger"]:
            after_h = hunger.add_hunger(self.bot, member.id, item["hunger"] * qty)
        if item["thirst"]:
            after_t = hunger.add_thirst(self.bot, member.id, item["thirst"] * qty)

        # 💎 Người ĂN là `member` (bị nhiễm/hồi Mana), món trừ từ túi người ĐÚT (`ctx.author`).
        eat_event = cooking.on_eat(
            self.bot, eater_id=member.id, owner_id=ctx.author.id,
            shop_key=shop_key, item_key=item_key, qty=qty, stock_before=have,
        )
        self._safe_save()

        remaining = inv_get_item_count(self.bot, ctx.author.id, food_key)
        qty_text = f" x{qty}" if qty > 1 else ""
        embed = discord.Embed(
            title="🍽️ Đút Ăn/Uống",
            description=(
                f"{ctx.author.mention} đút **{item['name']}{qty_text}** cho {member.mention} — "
                f"tiêu hao từ Túi Đồ của {ctx.author.mention}, còn lại **{remaining}**."
            ),
            color=config.COLOR_TAVERN,
        )
        if item["hunger"]:
            embed.add_field(
                name=f"🍗 Đói ({member.display_name})",
                value=f"`{before_h}` → `{after_h}`",
                inline=True,
            )
        if item["thirst"]:
            embed.add_field(
                name=f"💧 Khát ({member.display_name})",
                value=f"`{before_t}` → `{after_t}`",
                inline=True,
            )
        for _name, _value in cooking.eat_event_fields(eat_event, member.display_name):
            embed.add_field(name=_name, value=_value, inline=False)
        if item.get("alcohol"):
            embed.set_footer(text="🍷 Đồ uống có cồn — hồi Khát ít hơn nước thường do gây mất nước.")
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="tui_do_an",
        description="Xem các món ăn/uống đang có trong Túi Đồ (của bạn, hoặc người khác nếu bạn là Admin).",
    )
    @app_commands.describe(member="Xem người khác — CHỈ Admin dùng được tham số này")
    async def tui_do_an(self, ctx: commands.Context, member: discord.Member = None):
        target = ctx.author
        if member is not None and member.id != ctx.author.id:
            if not self._is_admin(ctx):
                return await ctx.send("❌ Chỉ Admin mới xem được Túi Đồ của người khác!", ephemeral=True)
            target = member

        inv = inv_get_inventory(self.bot, target.id)
        food_rows = []
        for key, count in inv.items():
            if count <= 0:
                continue
            parsed = _parse_food_key(key)
            if parsed is None:
                continue  # bỏ qua Cổ Vật Dungeon — Túi Đồ Ăn/Uống chỉ hiện món quán.
            shop_key, item_key = parsed
            item = get_item(shop_key, item_key)
            name = item["name"] if item is not None else f"❓ {item_key} (món đã ngừng hỗ trợ)"
            food_rows.append((shop_display_name(shop_key) if item is not None else shop_key, name, item_key, shop_key, count))

        embed = discord.Embed(
            title=f"🎒 Túi Đồ Ăn/Uống — {target.display_name}",
            color=config.COLOR_TAVERN,
        )
        if not food_rows:
            embed.description = "_(Trống — chưa có món nào. Nhờ Chủ Quán `!give` cho bạn.)_"
        else:
            by_shop: dict[str, list[str]] = {}
            for shop_name, name, item_key, shop_key, count in food_rows:
                by_shop.setdefault(shop_name, []).append(f"　`{shop_key} {item_key}` — {name} x**{count}**")
            for shop_name, lines in by_shop.items():
                add_field_chunked(embed, shop_name, "\n".join(lines))
            embed.set_footer(
                text="💡 /dung <quán> <món> [số_lượng] để tự dùng · /dut <quán> <món> <@người> [số_lượng] để đút cho người khác."
            )
        await ctx.send(embed=embed)

    # =================================================================
    # 📖 CÔNG KHAI — hybrid (`!` lẫn `/`)
    # =================================================================
    @commands.hybrid_command(name="shops", description="Xem danh sách toàn bộ quán hiện có.")
    async def shops_list(self, ctx: commands.Context):
        if not SHOPS:
            return await ctx.send("❌ Hiện chưa có quán nào được cấu hình.")

        embed = discord.Embed(
            title="🏘️ Danh Sách Quán",
            description="Dùng `!menu <key_quán>` hoặc `/menu` để xem menu chi tiết từng quán.",
            color=config.COLOR_TAVERN,
        )
        for key in SHOP_KEYS:
            shop = SHOPS[key]
            role_id = gcfg.get_role_id(self.bot, ctx.guild.id, "shop_owner", key) if ctx.guild else 0
            owner_text = f"<@&{role_id}>" if role_id else "_(chưa có role Chủ Quán — dùng /server_setup_roles)_"
            embed.add_field(
                name=shop["display_name"],
                value=f"Key: `{key}`\nChủ Quán: {owner_text}",
                inline=False,
            )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="menu", description="Xem menu chi tiết 1 quán.")
    @app_commands.describe(shop_key="Key của quán — xem danh sách qua /shops")
    async def menu(self, ctx: commands.Context, shop_key: str):
        shop = get_shop(shop_key)
        if shop is None:
            valid = ", ".join(f"`{k}`" for k in SHOP_KEYS) or "_(chưa có quán nào)_"
            return await ctx.send(f"❌ Không tìm thấy quán `{shop_key}`. Các quán hiện có: {valid}")

        embed = discord.Embed(title=f"📜 Menu — {shop['display_name']}", color=config.COLOR_TAVERN)
        for category, rows in items_by_category(shop_key):
            lines = []
            for item_key, item in rows:
                tag = " 🍷" if item.get("alcohol") else ""
                bits = []
                if item["hunger"]:
                    bits.append(f"🍗+{item['hunger']}")
                if item["thirst"]:
                    bits.append(f"💧+{item['thirst']}")
                lines.append(f"　`{item_key}` — {item['name']}{tag} ({' '.join(bits)})")
            add_field_chunked(embed, category, "\n".join(lines))

        embed.set_footer(
            text=(
                f"💡 Chủ Quán dùng !give {shop_key} <key_món> @khách [số_lượng] để tặng — "
                "món sẽ vào Túi Đồ, khách tự !dung ra dùng, hoặc !dut <key_món> @ai_đó để đút cho người khác."
            )
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="hunger_thirst",
        description="Xem thanh Đói/Khát hiện tại của bạn (hoặc người khác nếu bạn là Admin).",
    )
    @app_commands.describe(member="Xem người khác — CHỈ Admin dùng được tham số này")
    async def hunger_thirst_status(self, ctx: commands.Context, member: discord.Member = None):
        target = ctx.author
        if member is not None and member.id != ctx.author.id:
            if not self._is_admin(ctx):
                return await ctx.send("❌ Chỉ Admin mới xem được Đói/Khát của người khác!", ephemeral=True)
            target = member

        hunger_line, thirst_line, warn = hunger.status_lines(self.bot, target.id)
        starving = starvation_penalty_active(self.bot, target.id)

        embed = discord.Embed(
            title=f"🍽️ Nhu Cầu Sinh Tồn — {target.display_name}",
            description=f"{hunger_line}\n{thirst_line}",
            color=0x8B0000 if starving else (0xE74C3C if warn else config.COLOR_TAVERN),
        )
        if starving:
            # ĐANG THỰC SỰ bị trừ Sinh Mệnh Tuần (đã qua 10 phút ân hạn) — cảnh báo
            # nghiêm trọng hơn hẳn mốc "sắp hết" thường (warn), kèm luôn số Sinh Mệnh
            # Tuần hiện tại để người chơi thấy ngay hậu quả, không chỉ đoán mò.
            embed.add_field(
                name="💀 ĐANG MẤT SINH MỆNH TUẦN",
                value=(
                    f"Đói hoặc Khát đã chạm đáy quá lâu — Sinh Mệnh Tuần đang tự hao mòn theo giờ.\n"
                    f"Hiện tại: **{hardcore_hp_display(self.bot, target.id)}**\n"
                    f"Dùng ngay đồ trong Túi Đồ (`/tui_do_an` → `/dung`) để dừng lại!"
                ),
                inline=False,
            )
        elif warn:
            embed.set_footer(text="⚠️ Đói/Khát đang thấp — dùng đồ trong Túi Đồ (`/tui_do_an`) hoặc nhờ Admin bổ sung sớm, kẻo mất Sinh Mệnh Tuần!")
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(TavernCog(bot))