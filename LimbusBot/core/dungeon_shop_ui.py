"""core/dungeon_shop_ui.py — giao diện Discord cho Shop (luật nằm ở core/dungeon_shop.py)."""
import logging

import discord

from core import dungeon_gift_engine as engine
from core import dungeon_shop as shop
from core.economy import is_hardcore_hp_locked
from core.storage import save_state
from data.dungeon_gifts_db import DUNGEON_GIFTS, RARITY_DISPLAY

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


class ShopView(discord.ui.View):
    def __init__(self, bot, channel_id: int, run, on_leave):
        super().__init__(timeout=None)
        self.bot, self.channel_id, self.run, self.on_leave = bot, channel_id, run, on_leave
        self.floor, self.message = run.floor, None
        for label, style, handler, row in (
            ("🛒 Mua Gift", discord.ButtonStyle.primary, self.buy, 0),
            ("⬆️ Nâng cấp", discord.ButtonStyle.primary, self.upgrade, 0),
            ("⚗️ Fusion", discord.ButtonStyle.primary, self.fusion, 0),
            ("❤️ Hồi máu / SP", discord.ButtonStyle.success, self.heal, 1),
            ("✨ Hồi sinh", discord.ButtonStyle.success, self.revive, 1),
            ("🔁 Đổi ID", discord.ButtonStyle.secondary, self.swap, 1),
            ("🚪 Rời Shop", discord.ButtonStyle.danger, self.leave, 2),
        ):
            button = discord.ui.Button(label=label, style=style, row=row)
            button.callback = handler
            self.add_item(button)

    def embed(self) -> discord.Embed:
        run = self.run
        e = discord.Embed(title=f"🛒 Shop trước Tầng Boss {self.floor} — 💰 {run.cost} Cost", color=0x2ECC71)
        for key in (run.shop or {}).get("offers", []):
            d = DUNGEON_GIFTS[key]
            e.add_field(name=f"{d['emoji']} {d['name']} · {RARITY_DISPLAY[d['rarity']]} · {d['cost']} Cost",
                        value=d["desc"][:1024], inline=False)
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
        items = [(k, f"{engine.gift_title(self.run, k)} ({DUNGEON_GIFTS[k]['rarity']})", engine.gift_desc(self.run, k))
                 for k in sorted(self.run.team_gifts, key=lambda k: DUNGEON_GIFTS.get(k, {}).get("keyword", ""))
                 if k in DUNGEON_GIFTS]
        await self._ask(interaction, f"⚗️ Fusion 2 Gift thành 1 Gift bậc cao hơn, phí {shop.FUSION_COST} Cost. "
                        "Cấp nâng của 2 món sẽ mất", items, lambda a, b: shop.fuse(self.run, a, b), count=2)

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
            if is_hardcore_hp_locked(self.bot, uid):
                return False, "Người này đã cạn Sinh Mệnh Tuần, không hồi sinh được."
            return shop.revive(self.run, uid)

        await self._ask(interaction, "✨ Hồi sinh", items, do)

    async def swap(self, interaction):
        uid = interaction.user.id
        key = self.bot.player_equips.get(uid)
        if key is None:
            return await interaction.response.send_message("❌ Hãy `/equip` ID muốn đổi trước.", ephemeral=True)
        items = [(key, f"Đổi sang ID đang equip: {key} — {shop.SWAP_COST} Cost", "Muốn ID khác: /equip rồi mở lại menu này")]
        await self._ask(interaction, "🔁 Đổi ID", items, lambda k: shop.swap_identity(self.run, uid, k))

    async def leave(self, interaction):
        player = self.run.players[interaction.user.id]
        if player["hp"] <= 0:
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
