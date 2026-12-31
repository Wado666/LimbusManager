"""core/dungeon_rooms_ui.py

Discord UI (Embed/View) cho hệ thống "Phòng" mỗi Tầng — dùng logic THUẦN đã có sẵn ở
core/dungeon_rooms.py (roll_floor_layout/pick_event/resolve_choice/pick_empty_room/
resolve_empty_room). Module này CHỈ lo phần hiển thị:

    1. "Sảnh chờ" mỗi Tầng — 1 embed + 5 nút Room, khớp ẢNH MẪU 1 ("Floor 1" /
       "Team Status" / Room 1..5) — KHÔNG còn nút "Main Chamber" (đã bỏ theo yêu cầu:
       muốn lộ combat/qua Tầng kế bắt buộc phải bấm trúng đúng 1 Room loại ROOM_COMBAT
       trong 5 Room, không còn đường tắt bỏ qua các Room còn lại).
    2. Room Sự Kiện (ROOM_EVENT) — mở 1 tin nhắn RIÊNG (không đè lên sảnh chờ) với
       flavor + ảnh + ĐÚNG 2 nút lựa chọn, khớp ẢNH MẪU 2 ("Quý Cô Maria"). Bấm xong
       mới `defer()` + `edit_original_response()` để lộ kết quả — TUYỆT ĐỐI không gọi
       `resolve_choice()` trước khi có người bấm (xem docstring core/dungeon_rooms.py).
    3. Room Trống (ROOM_EMPTY) — resolve ngay (không có gì để "giấu"), gửi kết quả
       thành 1 tin nhắn riêng, không chặn các Room khác.

⚠️ PHẠM VI TÍCH HỢP — ĐỌC KỸ TRƯỚC KHI WIRING:
Module này CHỦ Ý KHÔNG đụng vào core/dungeon_battle.py (engine chiến đấu 2700+ dòng,
auto-spawn/auto-advance-floor NGAY khi dọn sạch quái — xem resolve_turn() nhánh
`if cleared:`). "Sảnh chờ Room" ở đây chỉ là 1 MÀN CHẮN đặt TRƯỚC lúc combat của
ĐÚNG Tầng đó lộ ra:
    - Bấm 1 Room loại ROOM_COMBAT -> LỘ RA đúng trận chiến DungeonRun ĐÃ tự sinh sẵn
      cho Tầng đó (enemies không đổi, không tạo thêm quái nào cả) — y hệt hành vi
      `create_enemy_embeds()` hiện tại của cogs/dungeon.py, chỉ khác là được gọi trễ
      hơn (sau khi người chơi bấm) thay vì gửi ngay lập tức. ⚠️ Vì KHÔNG còn "Main
      Chamber" làm đường tắt, nếu 1 Tầng chẳng may random ra layout KHÔNG có Room nào
      là ROOM_COMBAT, đội sẽ không có cách nào lộ combat/qua Tầng ở Tầng đó nữa — xem
      ghi chú "CÂN NHẮC" ở roll_floor_layout() (core/dungeon_rooms.py) nếu muốn đảm bảo
      luôn có ít nhất 1 Room Combat mỗi Tầng.
    - Room ROOM_EVENT/ROOM_EMPTY chỉ là nội dung PHỤ (HP/Sanity/vật phẩm nhẹ, đã tự
      kẹp sàn an toàn Hardcore trong core/dungeon_rooms.py) — KHÔNG đụng gì tới
      enemies/turn/floor.
Nói cách khác: đây KHÔNG phải 1 hệ combat-theo-từng-phòng riêng biệt (engine hiện tại
chỉ hỗ trợ 1 trận/1 Tầng) — đây là 1 lớp "trước combat" thuần hiển thị/flavor.

CÁCH WIRING (2 chỗ):
    1. cogs/dungeon.py::dungeon() — sau khi `send_loading_screen()` xong, THAY đoạn
       build+gửi thẳng `embed_floor` + `create_enemy_embeds()` bằng:
           from core.dungeon_rooms_ui import send_floor_room_lobby
           await send_floor_room_lobby(ctx, self.bot, ctx.channel.id, run)
    2. Bất kỳ đâu Tầng MỚI được thông báo cho người chơi sau khi dọn sạch Tầng cũ
       (nhánh `outcome["cleared_floor"]` — hiện nằm trong cogs/combat.py, không có
       trong các file đã upload nên tôi không tự sửa được) — thay đúng đoạn gửi embed
       "--- Tầng X ---" + enemy embeds bằng CÙNG 1 lệnh gọi `send_floor_room_lobby()`
       (dùng `channel`/`ctx` tương ứng thay cho `ctx`).

Nếu KHÔNG wiring bước 2: Tầng 1 sẽ có sảnh Room, nhưng từ Tầng 2 trở đi sẽ tự động lộ
combat ngay như hành vi hiện tại (không lỗi, chỉ là không có sảnh Room nữa) — an toàn
để triển khai từng phần, không bắt buộc phải sửa cả 2 chỗ cùng lúc.
"""
import discord

from core import multi_id

from core.dungeon_rooms import (
    ROOM_COMBAT, ROOM_EVENT, ROOM_EMPTY,
    roll_floor_layout, pick_event, resolve_choice,
    pick_empty_room, resolve_empty_room,
)
import data.assets as assets

ROOM_LABELS = ["Room 1", "Room 2", "Room 3", "Room 4", "Room 5"]

ROOM_TYPE_EMOJI: dict[str, str] = {
    ROOM_COMBAT: "⚔️",
    ROOM_EVENT: "❔",
    ROOM_EMPTY: "🕯️",
}

COLOR_LOBBY = 0xC0392B
COLOR_EVENT = 0x9B59B6
COLOR_REVEAL = 0x2ECC71


# =================================================================
# Tiện ích chung
# =================================================================
def _get_floor_image(floor_number: int) -> str:
    max_floor = max(assets.DUNGEON_FLOORS.keys())
    return assets.DUNGEON_FLOORS[floor_number if floor_number <= max_floor else max_floor]


def _team_status_text(run) -> str:
    """Dòng 'Team Status' — HP từng thành viên, khớp ẢNH MẪU 1."""
    lines = [f"**{p['name']}**: ❤️ {p['hp']}/{p['max_hp']}" for p in run.players.values()]
    return "\n".join(lines) if lines else "—"


def _room_state_store(bot) -> dict:
    """bot.dungeon_room_state[channel_id] -> state của Tầng ĐANG hiển thị sảnh Room ở
    kênh đó. KHÔNG persist xuống save_state.json (giống bot.active_dungeons/
    bot.apoc_active_mobs) — mất khi bot restart, người chơi bấm `/dungeon` lại hoặc
    Tầng kế tiếp sẽ tự tạo state mới, không cần dọn dẹp thủ công."""
    if not hasattr(bot, "dungeon_room_state"):
        bot.dungeon_room_state = {}
    return bot.dungeon_room_state


def _new_floor_state(run) -> dict:
    return {
        "floor": run.floor,
        "layout": roll_floor_layout(),
        "resolved": set(),       # {room_index (0-based)} đã dùng (Event/Empty)
        "combat_revealed": False,
    }


_LCORP_FLOOR_TITLES: dict[int, str] = {
    1: "Tầng 1 · Sảnh Tiếp Tân — L Corp",
    2: "Tầng 2 · Ban Điều Khiển — L Corp",
    3: "Tầng 3 · Ban Thông Tin — L Corp",
    4: "Tầng 4 · Ban Thông Tin (Sâu) — L Corp",
    5: "Tầng 5 · Ban An Toàn — L Corp",
    6: "Tầng 6 · Ban An Toàn (Sâu) — L Corp",
    7: "Tầng 7 · Ban Đào Tạo — L Corp",
    8: "Tầng 8 · Ban Đào Tạo (Sâu) — L Corp",
    9: "Tầng 9 · Ban Trung Tâm — L Corp",
    10: "Tầng 10 · Ban Trung Tâm (Sâu) — L Corp",
    11: "Tầng 11 · Ban Kỷ Luật — L Corp",
    12: "Tầng 12 · Ban Kỷ Luật (Sâu) — L Corp",
    13: "Tầng 13 · Ban Phúc Lợi — L Corp",
    14: "Tầng 14 · Ban Phúc Lợi (Sâu) — L Corp",
    15: "Tầng 15 · Ban Ghi Chép — L Corp",
    16: "Tầng 16 · Ban Ghi Chép (Sâu) — L Corp",
    17: "Tầng 17 · Ban Khai Thác — L Corp",
    18: "Tầng 18 · Ban Khai Thác (Sâu) — L Corp",
    19: "Tầng 19 · Ban Kiến Trúc — Giọng Dưới Đáy",
    20: "Tầng 20 · Trọng Tài — Đáy Giếng L Corp",
}


def _build_lobby_embed(run, state: dict) -> discord.Embed:
    if getattr(run, "event_tag", None) == "day_gieng":
        s_floor = int(getattr(run, "story_floor", None) or run.floor or 1)
        f_title = _LCORP_FLOOR_TITLES.get(s_floor, f"Tầng {s_floor} · Cơ sở L Corp")
        embed = discord.Embed(
            title=f"— {f_title} —",
            description=f"Tổ đội tiến vào **{f_title}**.\n*(Sự kiện L Corp: không dùng E.G.O Gift — phòng chỉ mang hiệu ứng buff/debuff.)*",
            color=0x8E1E24,
        )
    else:
        embed = discord.Embed(
            title=f"--- Floor {run.floor} ---",
            description=f"The team advances to Floor {run.floor}.",
            color=COLOR_LOBBY,
        )
    embed.add_field(name="Team Status", value=_team_status_text(run), inline=False)
    embed.set_image(url=_get_floor_image(run.floor))
    return embed


async def _reveal_combat(channel, run) -> None:
    """Lộ ĐÚNG trận chiến DungeonRun đã tự sinh sẵn cho Tầng hiện tại — tái dùng
    create_enemy_embeds() của cogs/dungeon.py để không viết trùng cách build embed
    quái. Import trễ (bên trong hàm) để tránh import vòng — cogs/dungeon.py hiện
    KHÔNG import module này, nhưng nếu sau này có wiring 2 chiều thì vẫn an toàn."""
    from cogs.dungeon import create_enemy_embeds, build_boss_target_view

    embed_combat = discord.Embed(
        title="⚔️ Trận Chiến Bắt Đầu",
        description="Dùng `/clash`, `/attack` hoặc `/skill` (kèm số quái) để chiến!",
        color=COLOR_LOBBY,
    )
    all_embeds = [embed_combat] + create_enemy_embeds(run)
    # 🎯 Boss có Phần Thân (Tầng chia hết 5, xem core/boss_parts.py) -> gắn kèm nút bấm
    # chọn mục tiêu ngay từ lúc lộ trận, thay vì đợi tới `/result` đầu tiên mới có.
    target_view = None if getattr(run, "event_tag", None) == "day_gieng" else build_boss_target_view(run)
    for i in range(0, len(all_embeds), 10):
        is_last = i + 10 >= len(all_embeds)
        if is_last and target_view is not None:
            await channel.send(embeds=all_embeds[i:i + 10], view=target_view)
        else:
            await channel.send(embeds=all_embeds[i:i + 10])


# =================================================================
# View: sảnh chờ 5 Room
# =================================================================
class FloorRoomView(discord.ui.View):
    """Bất kỳ ai trong tổ đội cũng bấm được (hành động chung của cả team, giống
    cogs/music.py::MusicControlView) — KHÔNG giới hạn riêng người gọi `/dungeon`.
    timeout=None vì đây là màn chờ có thể đứng nguyên suốt cả Tầng, không nên tự hết
    hạn giữa lúc team còn đang bàn nhau bấm Room nào."""

    def __init__(self, bot, channel_id: int, run):
        super().__init__(timeout=None)
        self.bot = bot
        self.channel_id = channel_id
        self.run = run
        self.message: discord.Message | None = None
        self._build_buttons()

    def _state(self) -> dict:
        return _room_state_store(self.bot)[self.channel_id]

    def _build_buttons(self):
        self.clear_items()
        state = self._state()
        layout = state["layout"]
        locked = state["combat_revealed"]

        for i, room_type in enumerate(layout):
            label = ROOM_LABELS[i] if i < len(ROOM_LABELS) else f"Room {i + 1}"
            used = i in state["resolved"]
            btn = discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.secondary,
                disabled=locked or used,
                row=0,
            )
            btn.callback = self._make_room_callback(i)
            self.add_item(btn)

    async def _sync_message(self):
        self._build_buttons()
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    def _make_room_callback(self, index: int):
        async def callback(interaction: discord.Interaction):
            await self._on_room(interaction, index)
        return callback

    async def _require_teammate(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in self.run.players:
            await interaction.response.send_message(
                "❌ Bạn không nằm trong tổ đội này!", ephemeral=True
            )
            return False
        return True

    async def _on_room(self, interaction: discord.Interaction, index: int):
        if not await self._require_teammate(interaction):
            return
        state = self._state()
        if state["combat_revealed"] or index in state["resolved"]:
            return await interaction.response.send_message(
                "❌ Phòng này không còn dùng được nữa!", ephemeral=True
            )

        room_type = state["layout"][index]

        if room_type == ROOM_COMBAT:
            state["combat_revealed"] = True
            await interaction.response.send_message(
                f"⚔️ **{interaction.user.display_name}** mở cửa {ROOM_LABELS[index]} — quái đang chờ ở dưới!"
            )
            await _reveal_combat(interaction.channel, self.run)
            await self._sync_message()
            return

        if room_type == ROOM_EVENT:
            event = pick_event()
            embed = discord.Embed(
                title=f"❔ {event.title}",
                description=f"{event.flavor}\n\n**Bạn có 2 lựa chọn sau:**",
                color=COLOR_EVENT,
            )
            if event.image_url:
                embed.set_image(url=event.image_url)
            else:
                embed.set_image(url=_get_floor_image(self.run.floor))
            view = RoomEventChoiceView(self.bot, self.run, self.channel_id, index, event)
            await interaction.response.send_message(embed=embed, view=view)
            view.message = await interaction.original_response()
            state["resolved"].add(index)  # 1 Room chỉ mở Event được đúng 1 lần
            await self._sync_message()
            return

        # ROOM_EMPTY — không có lựa chọn, resolve ngay cho ĐÚNG người vừa bấm.
        player = self.run.players[multi_id.acting_uid(self.run, interaction.user.id)]
        flavor = pick_empty_room()
        result = resolve_empty_room(player)
        state["resolved"].add(index)
        embed = discord.Embed(
            title=f"🕯️ {ROOM_LABELS[index]} — Phòng Nghỉ Chân",
            description=f"{flavor}\n\n**{interaction.user.display_name}**: {result['text']}",
            color=COLOR_REVEAL,
        )
        await interaction.response.send_message(embed=embed)
        await self._sync_message()

    async def on_timeout(self):
        # timeout=None nên về lý thuyết không tự gọi, giữ lại cho an toàn nếu sau này
        # đổi ý muốn giới hạn thời gian sảnh chờ.
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


# =================================================================
# View: 2 nút lựa chọn của 1 Room Event
# =================================================================
class RoomEventChoiceView(discord.ui.View):
    """2 nút lựa chọn — hiển thị ĐÚNG `.label` (có thể hé lộ cái giá phải trả, giống
    ẢNH MẪU 2). `resolve_choice()` CHỈ được gọi ĐÚNG lúc có người bấm — xem
    core/dungeon_rooms.py để biết vì sao không được gọi trước."""

    def __init__(self, bot, run, channel_id: int, room_index: int, event):
        super().__init__(timeout=300)
        self.bot = bot
        self.run = run
        self.channel_id = channel_id
        self.room_index = room_index
        self.event = event
        self.message: discord.Message | None = None

        for i, choice in enumerate(event.choices):
            btn = discord.ui.Button(
                label=choice.label,
                style=discord.ButtonStyle.danger if i == 0 else discord.ButtonStyle.secondary,
            )
            btn.callback = self._make_callback(i)
            self.add_item(btn)

    def _make_callback(self, idx: int):
        async def callback(interaction: discord.Interaction):
            await self._on_choice(interaction, idx)
        return callback

    async def _on_choice(self, interaction: discord.Interaction, idx: int):
        if interaction.user.id not in self.run.players:
            return await interaction.response.send_message(
                "❌ Bạn không nằm trong tổ đội này!", ephemeral=True
            )

        # QUAN TRỌNG: defer() TRƯỚC — resolve_choice() có thể gọi economy.add_currency()/
        # I/O nhẹ khác, giữ đúng khuôn "defer() rồi mới edit_original_response()" như
        # cogs/music.py::MusicControlView để không dính lỗi 404 Unknown interaction nếu
        # xử lý hơi lâu hơn 3 giây.
        await interaction.response.defer()

        player = self.run.players[multi_id.acting_uid(self.run, interaction.user.id)]
        # `run=self.run` — truyền xuống để Bàn Thờ/Rương Khoá Kép cấp được E.G.O Gift
        # qua core.dungeon_gift_engine.give_random_gift() (xem core/dungeon_rooms.py).
        result = resolve_choice(self.event, idx, self.bot, interaction.user.id, player, run=self.run)

        for child in self.children:
            child.disabled = True

        embed = interaction.message.embeds[0]
        embed.title = f"✅ {self.event.title}"
        embed.color = COLOR_REVEAL
        embed.add_field(
            name="📜 Kết Quả",
            value=(
                f"**{interaction.user.display_name}** chọn *{self.event.choices[idx].label}*:\n"
                f"{result['text']}"
            ),
            inline=False,
        )
        await interaction.edit_original_response(embed=embed, view=self)
        self.stop()

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


# =================================================================
# Điểm gọi DUY NHẤT từ Cog — xem "CÁCH WIRING" ở docstring đầu file
# =================================================================
async def send_floor_room_lobby(destination, bot, channel_id: int, run) -> None:
    """Gửi sảnh chờ Room 1-5 cho ĐÚNG `run.floor` hiện tại. Tự roll 1
    layout MỚI mỗi lần gọi (nghĩa là gọi đúng 1 lần/Tầng — gọi 2 lần cho cùng 1 Tầng sẽ
    tạo 2 sảnh chờ độc lập, KHÔNG có gì chặn việc đó ở tầng module này, Cog gọi tự chịu
    trách nhiệm chỉ gọi đúng lúc Tầng vừa đổi).

    `destination` cần có `.send()` (Context, TextChannel, Thread...). `channel_id`
    dùng làm key lưu state (`bot.dungeon_room_state`), tách biệt với `destination` để
    Cog có thể truyền `ctx` (Context) lúc `/dungeon` khởi động NHƯNG vẫn dùng đúng
    `ctx.channel.id` làm key — khớp cách `bot.active_dungeons` đang khoá theo
    channel_id hiện có."""
    hook = getattr(bot, "multi_floor_hook", None)
    if hook is not None and getattr(run, "multi_owner", None):   # 👥 mỗi Tầng 1 cặp bài Forum mới
        destination, channel_id = await hook(destination, channel_id, run)

    state = _new_floor_state(run)
    _room_state_store(bot)[channel_id] = state

    embed = _build_lobby_embed(run, state)
    view = FloorRoomView(bot, channel_id, run)
    msg = await destination.send(embed=embed, view=view)
    view.message = msg