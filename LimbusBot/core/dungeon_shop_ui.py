"""core/dungeon_shop_ui.py — giao diện Discord cho Shop (luật nằm ở core/dungeon_shop.py)."""
import logging

import discord

from core import dungeon_gift_engine as engine
from core import dungeon_shop as shop
from core import multi_id
from core.economy import is_hardcore_hp_locked
from core.storage import save_state
from data.dungeon_gifts_db import DUNGEON_GIFTS, FUSION_RECIPES, KEYWORDS, RARITY_DISPLAY, TIER_ROMAN

PAGE = 25


class _Picker(discord.ui.View):
    """Menu riêng (ephemeral) chọn `count` món, có lật trang khi hơn 25."""

    def __init__(self, parent, items: list, action, count: int = 1):
        super().__init__(timeout=300)
        self.parent, self.items, self.action, self.count, self.page = parent, items, action, count, 0
        self._render()

    def _render(self):
        self.clear_items()
        chunk = self.items[self.page * PAGE:(self.page + 1) * PAGE]
        if len(chunk) >= self.count:
            select = discord.ui.Select(
                placeholder=f"Chọn {self.count} mục", min_values=self.count, max_values=self.count,
                options=[discord.SelectOption(label=label[:100], value=str(value), description=desc[:100] or None)
                         for value, label, desc in chunk])

            async def chosen(interaction: discord.Interaction):
                await self.parent.apply(interaction, lambda: self.action(*select.values))

            select.callback = chosen
            self.add_item(select)
        pages = (len(self.items) - 1) // PAGE + 1
        if pages > 1:
            for text, step in (("◀", -1), ("▶", 1)):
                button = discord.ui.Button(label=text)

                async def turn(interaction: discord.Interaction, step=step):
                    self.page = (self.page + step) % pages
                    self._render()
                    await interaction.response.edit_message(view=self)

                button.callback = turn
                self.add_item(button)


class _FusionView(discord.ui.View):
    """Chọn 2-3 nguyên liệu + hệ, xem trước công dụng và kết quả rồi mới ghép."""

    def __init__(self, parent):
        super().__init__(timeout=300)
        self.parent, self.chosen, self.keyword, self.page = parent, [], None, 0
        self._render()

    def content(self) -> str:
        run = self.parent.run
        lines = ["⚗️ **Fusion** (miễn phí) — chọn 2 hoặc 3 nguyên liệu. Nguyên liệu và cấp nâng của chúng sẽ mất."]
        for m in self.chosen:
            lines.append(f"• **{shop.item_name(run, m)}** (Bậc {TIER_ROMAN[shop.item_rarity(m)]}): {shop.item_desc(run, m)}")
        if len(self.chosen) >= 2:
            p = shop.fusion_preview(run, self.chosen, self.keyword)
            if "error" in p:
                lines.append(f"❌ {p['error']}")
            elif "recipe" in p:
                d = DUNGEON_GIFTS[p["recipe"]]
                dup = " (đã có → sẽ thành Chai)" if engine.has_gift(run, p["recipe"]) else ""
                lines.append(f"✨ **Đúng công thức:** {d['name']} · {RARITY_DISPLAY[d['rarity']]}{dup}\n{d['desc']}")
            else:
                hint = f"ngẫu nhiên hệ {KEYWORDS[self.keyword]}" if self.keyword else "hãy chọn hệ"
                lines.append(f"🎲 Kết quả: 1 Gift **Bậc {TIER_ROMAN[p['rarity']]}**, {hint} ({p['points']} điểm).")
        return "\n".join(lines)[:2000]

    def _render(self):
        self.clear_items()
        run = self.parent.run
        items = shop.inventory_items(run)
        self.chosen = [m for m in self.chosen if m in items]
        pages = max(1, (len(items) - 1) // PAGE + 1)
        self.page %= pages
        chunk = items[self.page * PAGE:(self.page + 1) * PAGE]
        if chunk:
            materials = discord.ui.Select(
                placeholder=f"Nguyên liệu (trang {self.page + 1}/{pages})", min_values=0, max_values=min(3, len(chunk)), row=0,
                options=[discord.SelectOption(
                    label=f"{shop.item_name(run, m)} · Bậc {TIER_ROMAN[shop.item_rarity(m)]}"[:100], value=m,
                    description=shop.item_desc(run, m)[:100], default=m in self.chosen) for m in chunk])

            async def pick_materials(interaction: discord.Interaction, select=materials, chunk=chunk):
                kept = [m for m in self.chosen if m not in chunk]
                self.chosen = (kept + list(select.values))[:3]
                await self._redraw(interaction)

            materials.callback = pick_materials
            self.add_item(materials)
        keyword = discord.ui.Select(
            placeholder="Hệ của thành phẩm (bỏ qua nếu đúng công thức)", row=1,
            options=[discord.SelectOption(label=label, value=k, default=k == self.keyword) for k, label in KEYWORDS.items()])

        async def pick_keyword(interaction: discord.Interaction, select=keyword):
            self.keyword = select.values[0]
            await self._redraw(interaction)

        keyword.callback = pick_keyword
        self.add_item(keyword)
        if pages > 1:
            for text, step in (("◀", -1), ("▶", 1)):
                button = discord.ui.Button(label=text, row=2)

                async def turn(interaction: discord.Interaction, step=step):
                    self.page += step
                    await self._redraw(interaction)

                button.callback = turn
                self.add_item(button)
        confirm = discord.ui.Button(label="⚗️ Ghép", style=discord.ButtonStyle.danger, row=2)

        async def do_fuse(interaction: discord.Interaction):
            chosen, chosen_keyword = list(self.chosen), self.keyword
            await self.parent.apply(interaction, lambda: shop.fuse(self.parent.run, chosen, chosen_keyword))

        confirm.callback = do_fuse
        self.add_item(confirm)

    async def _redraw(self, interaction: discord.Interaction):
        self._render()
        await interaction.response.edit_message(content=self.content(), view=self)


class ShopView(discord.ui.View):
    def __init__(self, bot, channel_id: int, run, on_leave):
        super().__init__(timeout=None)
        self.bot, self.channel_id, self.run, self.on_leave = bot, channel_id, run, on_leave
        self.floor, self.message = run.floor, None
        for label, style, handler, row in (
            ("🛒 Mua Gift", discord.ButtonStyle.primary, self.buy, 0),
            ("💰 Bán", discord.ButtonStyle.primary, self.sell, 0),
            ("🔄 Refresh", discord.ButtonStyle.secondary, self.refresh, 0),
            ("🎯 Refresh theo hệ", discord.ButtonStyle.secondary, self.refresh_keyword, 0),
            ("⬆️ Nâng cấp", discord.ButtonStyle.primary, self.upgrade, 1),
            ("⚗️ Fusion", discord.ButtonStyle.primary, self.fusion, 1),
            ("📖 Công thức", discord.ButtonStyle.secondary, self.recipes, 1),
            ("❤️ Hồi máu / SP", discord.ButtonStyle.success, self.heal, 2),
            ("✨ Hồi sinh", discord.ButtonStyle.success, self.revive, 2),
            ("🔁 Đổi ID", discord.ButtonStyle.secondary, self.swap, 2),
            ("🚪 Rời Shop", discord.ButtonStyle.danger, self.leave, 3),
        ):
            button = discord.ui.Button(label=label, style=style, row=row)
            button.callback = handler
            self.add_item(button)

    def embed(self) -> discord.Embed:
        run = self.run
        e = discord.Embed(title=f"🛒 Shop trước Tầng Boss {self.floor} — 💰 {run.cost} Cost", color=0x2ECC71)
        for key in (run.shop or {}).get("offers", []):
            d = DUNGEON_GIFTS[key]
            dup = " · ♻️ đã có → Chai" if engine.has_gift(run, key) else ""
            e.add_field(name=f"{d['emoji']} {d['name']} · {RARITY_DISPLAY[d['rarity']]} · {d['cost']} Cost{dup}",
                        value=d["desc"][:1024], inline=False)
        bottles = " · ".join(f"{engine.bottle_name(r)} ×{n}" for r, n in getattr(run, "bottles", {}).items() if n)
        if bottles:
            e.add_field(name="Kho Chai", value=bottles, inline=False)
        e.add_field(name="🔄 Đổi hàng", value=f"Thường: {shop.refresh_price(run)} Cost · Theo hệ: {shop.refresh_price(run, True)} Cost",
                    inline=False)
        e.add_field(name="👥 Tổ đội", value="\n".join(
            f"{p['name']} — {p['identity'].name}: " + (f"{p['hp']}/{p['max_hp']} HP · {p.get('sanity', 0)} SP" if p["hp"] > 0 else "☠️ đã gục")
            for p in run.players.values())[:1024], inline=False)
        e.set_footer(text="Cost dùng chung cả đội. Bấm Rời Shop để vào Tầng. Mất nút thì gõ !dshop.")
        return e

    def _is_open(self) -> bool:
        return (self.bot.active_dungeons.get(self.channel_id) is self.run
                and bool(self.run.shop) and self.run.shop["floor"] == self.floor)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in self.run.players:
            await interaction.response.send_message("❌ Bạn không nằm trong tổ đội này.", ephemeral=True)
            return False
        if not self._is_open():
            await interaction.response.send_message("❌ Shop này đã đóng.", ephemeral=True)
            return False
        return True

    def _save(self):
        try:
            save_state(self.bot)
        except Exception:
            logging.exception("save_state ở Shop lỗi")

    async def apply(self, interaction: discord.Interaction, action):
        if not await self.interaction_check(interaction):
            return
        ok, text = action()
        if ok:
            self._save()
        await interaction.response.edit_message(content=("✅ " if ok else "❌ ") + text, view=None)
        if ok:
            await interaction.channel.send(f"💰 **{interaction.user.display_name}**: {text} (còn {self.run.cost} Cost)")
            if self.message:
                try:
                    await self.message.edit(embed=self.embed(), view=self)
                except discord.HTTPException:
                    pass

    async def _ask(self, interaction, title: str, items: list, action, count: int = 1):
        if len(items) < count:
            return await interaction.response.send_message(f"❌ {title}: không có mục nào chọn được.", ephemeral=True)
        await interaction.response.send_message(
            f"{title} (đang có {self.run.cost} Cost)", view=_Picker(self, items, action, count), ephemeral=True)

    async def buy(self, interaction):
        items = [(k, f"{DUNGEON_GIFTS[k]['name']} — {DUNGEON_GIFTS[k]['cost']} Cost", DUNGEON_GIFTS[k]["desc"])
                 for k in self.run.shop["offers"]]
        await self._ask(interaction, "🛒 Mua Gift", items, lambda k: shop.buy_gift(self.run, k))

    async def upgrade(self, interaction):
        items = [(k, f"{engine.gift_title(self.run, k)} — {shop.upgrade_price(self.run, k)} Cost",
                  "Sau: " + engine.gift_desc(self.run, k, engine.gift_level(self.run, k) + 1))
                 for k in shop.upgradable(self.run)]
        await self._ask(interaction, "⬆️ Nâng cấp", items, lambda k: shop.upgrade(self.run, k))

    async def fusion(self, interaction):
        if len(shop.inventory_items(self.run)) < 2:
            return await interaction.response.send_message("❌ Cần ít nhất 2 Gift hoặc Chai.", ephemeral=True)
        view = _FusionView(self)
        await interaction.response.send_message(view.content(), view=view, ephemeral=True)

    async def sell(self, interaction):
        items = [(m, f"{shop.item_name(self.run, m)} — bán {shop.sell_price(m)} Cost", shop.item_desc(self.run, m))
                 for m in shop.inventory_items(self.run)]
        await self._ask(interaction, "💰 Bán", items, lambda m: shop.sell(self.run, m))

    async def refresh(self, interaction):
        await self.apply_refresh(interaction, None)

    async def apply_refresh(self, interaction, keyword):
        ok, text = shop.refresh(self.run, keyword)
        if not ok:
            return await interaction.response.send_message(f"❌ {text}", ephemeral=True)
        self._save()
        if keyword:   # bấm từ menu riêng: sửa menu đó, rồi cập nhật tin Shop
            await interaction.response.edit_message(content="✅ " + text, view=None)
            if self.message:
                try:
                    await self.message.edit(embed=self.embed(), view=self)
                except discord.HTTPException:
                    pass
        else:
            await interaction.response.edit_message(embed=self.embed(), view=self)

    async def refresh_keyword(self, interaction):
        view = discord.ui.View(timeout=300)
        select = discord.ui.Select(placeholder="Chọn hệ",
                                   options=[discord.SelectOption(label=label, value=k) for k, label in KEYWORDS.items()])

        async def chosen(i: discord.Interaction):
            if await self.interaction_check(i):
                await self.apply_refresh(i, select.values[0])

        select.callback = chosen
        view.add_item(select)
        await interaction.response.send_message(
            f"🎯 Refresh theo hệ — {shop.refresh_price(self.run, True)} Cost", view=view, ephemeral=True)

    async def recipes(self, interaction):
        have = set(self.run.team_gifts)
        e = discord.Embed(title="📖 Công thức Fusion (✅ = đang có)", color=0x9B59B6)
        for result, need in FUSION_RECIPES.items():
            d = DUNGEON_GIFTS[result]
            parts = " + ".join(("✅ " if k in have else "") + DUNGEON_GIFTS[k]["name"] for k in need)
            e.add_field(name=f"{d['emoji']} {d['name']} · Bậc {TIER_ROMAN[d['rarity']]}",
                        value=f"{parts}\n_{d['desc']}_"[:1024], inline=False)
        await interaction.response.send_message(embed=e, ephemeral=True)

    async def heal(self, interaction):
        items = [("team_hp", f"Cả đội +{shop.HEAL_TEAM_PCT}% HP — {shop.HEAL_TEAM_COST} Cost", ""),
                 ("team_sp", f"Cả đội +{shop.SP_TEAM} SP — {shop.SP_TEAM_COST} Cost", "")]
        for uid, p in self.run.players.items():
            if p["hp"] > 0:
                items.append((f"hp:{uid}", f"{p['name']} +{shop.HEAL_ONE_PCT}% HP — {shop.HEAL_ONE_COST} Cost", f"{p['hp']}/{p['max_hp']} HP"))
                items.append((f"sp:{uid}", f"{p['name']} +{shop.SP_ONE} SP — {shop.SP_ONE_COST} Cost",
                              f"{p.get('sanity', 0)} SP" + (" · đang Ăn Mòn, mua sẽ gỡ" if p.get("corroded") else "")))

        def do(value):
            if value == "team_hp":
                return shop.heal_team(self.run)
            if value == "team_sp":
                return shop.sanity_team(self.run)
            kind, uid = value.split(":")
            return (shop.heal_one if kind == "hp" else shop.sanity_one)(self.run, int(uid))

        await self._ask(interaction, "❤️ Hồi phục", items, do)

    async def revive(self, interaction):
        items = [(uid, f"{p['name']} — {shop.REVIVE_COST} Cost", f"{p['identity'].name}, sống lại {shop.REVIVE_PCT}% HP")
                 for uid, p in self.run.players.items() if p["hp"] <= 0]

        def do(value):
            uid = int(value)
            if is_hardcore_hp_locked(self.bot, multi_id.owner_of_uid(uid)):
                return False, "Người này đã cạn Sinh Mệnh Tuần, không hồi sinh được."
            return shop.revive(self.run, uid)

        await self._ask(interaction, "✨ Hồi sinh", items, do)

    async def swap(self, interaction):
        uid = interaction.user.id
        if multi_id.is_multi(self.run):
            return await interaction.response.send_message("❌ Chế độ nhiều ID chốt đội từ lúc chọn, không đổi ID ở Shop.", ephemeral=True)
        key = self.bot.player_equips.get(uid)
        if key is None:
            return await interaction.response.send_message("❌ Hãy `/equip` ID muốn đổi trước.", ephemeral=True)
        items = [(key, f"Đổi sang ID đang equip: {key} — {shop.SWAP_COST} Cost", "Muốn ID khác: /equip rồi mở lại menu này")]
        await self._ask(interaction, "🔁 Đổi ID", items, lambda k: shop.swap_identity(self.run, uid, k))

    async def leave(self, interaction):
        if not multi_id.has_living(self.run, interaction.user.id):
            return await interaction.response.send_message("❌ Người còn sống mới được bấm rời Shop.", ephemeral=True)
        shop.close_shop(self.run)
        self._save()
        self.stop()
        await interaction.response.edit_message(view=None)
        await self.on_leave()


async def send_shop(destination, bot, channel_id: int, run, on_leave):
    shop.open_shop(run)
    view = ShopView(bot, channel_id, run, on_leave)
    view.message = await destination.send(embed=view.embed(), view=view)
