"""core/guild_hall.py

Hạ tầng "Hội Mạo Hiểm Giả" (Fake Adventurer's Guild) — 5 khu vực
(data/channel_maps.py::GUILD_HALL_AREA_KEYS), MỖI khu vực = 1 map RIÊNG (core/
field_position.py::ChannelMap) + 1 Thread Discord PUBLIC RIÊNG cho TỪNG SERVER, tự
tạo (không cần Admin tạo tay từng cái) NGAY DƯỚI 1 kênh cha do Admin đăng ký 1 LẦN
qua `/guildhall_setup` (cogs/guild_hall.py).

⚠️ KHÁC hẳn hệ 11 kênh chính (Đấu Ma Pháp `!move`, config.FIELD_CHANNEL_IDS/
bot.duel_map_channels) — ở ĐÓ 1 map_key gắn với 1 KÊNH THẬT do Admin tự chọn/tag tay
qua `/duel_add_channel`. Ở ĐÂY, 5 map_key gắn với 5 THREAD do CHÍNH BOT tạo và quản lý
vòng đời — Admin chỉ cần chọn 1 kênh cha DUY NHẤT (`/guildhall_setup`), mọi Thread con
tự sinh ra khi có người bước vào khu vực đó lần đầu tiên trong server này.

===================================================================
STATE trên `bot` (persist qua core/storage.py):
===================================================================
    bot.guildhall_parent_channel : dict[guild_id, channel_id]
        — kênh cha nơi 5 Thread khu vực được tạo. Chưa cấu hình = Hội Mạo Hiểm Giả
        CHƯA hoạt động ở server đó (`/guildhall_enter` báo lỗi rõ ràng).
    bot.guildhall_threads        : dict[guild_id, dict[map_key, thread_id]]
        — Thread THẬT ứng với từng khu vực, RIÊNG cho từng server. 1 map_key có tối
        đa 1 Thread/server (KHÔNG phải pool nhiều kênh như bot.duel_map_channels).
    bot.guildhall_positions      : dict[user_id, dict]
        — Vị trí 3D + map_key hiện tại của MỖI người, dùng lại NGUYÊN cấu trúc
        core/field_position.py::new_field_state() (chỉ thêm field "map_key" để biết
        đang đứng map nào, vì field_state gốc chỉ có "channel_key" — 2 field TRỎ
        CÙNG 1 giá trị, giữ cả hai để tái dùng thẳng các hàm move_budget_this_turn()/
        resolve_move()/apply_gate_teleport() của field_position.py mà không cần sửa
        module đó).
"""
from __future__ import annotations

import asyncio

import discord

from core import field_position as fp
from data.channel_maps import get_channel_map, GUILD_HALL_ENTRY_MAP_KEY


# =================================================================
# STATE THÔ — tự khởi tạo an toàn (giống core/guild_config.py::_role_overrides()).
# =================================================================
def _parent_channels(bot) -> dict:
    if not hasattr(bot, "guildhall_parent_channel"):
        bot.guildhall_parent_channel = {}
    return bot.guildhall_parent_channel


def _threads(bot) -> dict:
    if not hasattr(bot, "guildhall_threads"):
        bot.guildhall_threads = {}
    return bot.guildhall_threads


def _positions(bot) -> dict:
    if not hasattr(bot, "guildhall_positions"):
        bot.guildhall_positions = {}
    return bot.guildhall_positions


# ⚠️ Lock TRONG BỘ NHỚ THUẦN (asyncio.Lock, KHÔNG persist qua core/storage.py — không
# cần thiết, lock chỉ có ý nghĩa TRONG lúc bot đang chạy, restart là tự về trạng thái
# sạch) — CHỐNG RACE CONDITION khi NHIỀU người cùng lúc băng Cổng/`/guildhall_enter`
# vào ĐÚNG 1 map_key CHƯA từng có Thread: nếu không có lock, 2+ coroutine cùng thấy
# get_thread_id() trả 0 (chưa có), cùng gọi parent.create_thread() song song -> RA
# NHIỀU THREAD TRÙNG NHAU cho cùng 1 khu vực (chỉ Thread tạo XONG SAU CÙNG được lưu
# vào bot.guildhall_threads, các Thread khác thành "rác" trôi nổi, gây nhầm lẫn nghiêm
# trọng — người chơi có thể tán loạn ra nhiều Thread khác nhau tưởng là cùng 1 nơi).
def _thread_locks(bot) -> dict[tuple[int, str], asyncio.Lock]:
    if not hasattr(bot, "_guildhall_thread_locks"):
        bot._guildhall_thread_locks = {}
    return bot._guildhall_thread_locks


def _lock_for(bot, guild_id: int, map_key: str) -> asyncio.Lock:
    locks = _thread_locks(bot)
    key = (guild_id, map_key)
    if key not in locks:
        locks[key] = asyncio.Lock()
    return locks[key]


# =================================================================
# CẤU HÌNH KÊNH CHA (Admin)
# =================================================================
def get_parent_channel_id(bot, guild_id: int) -> int:
    return _parent_channels(bot).get(guild_id, 0)


def set_parent_channel(bot, guild_id: int, channel_id: int) -> None:
    _parent_channels(bot)[guild_id] = channel_id


def is_configured(bot, guild_id: int) -> bool:
    return get_parent_channel_id(bot, guild_id) != 0


# =================================================================
# THREAD KHU VỰC — tự tạo (idempotent) NGAY DƯỚI kênh cha.
# =================================================================
def get_thread_id(bot, guild_id: int, map_key: str) -> int:
    return _threads(bot).get(guild_id, {}).get(map_key, 0)


def map_key_for_thread(bot, guild_id: int, channel_id: int) -> str | None:
    """Tra NGƯỢC — channel_id (của 1 Thread) đang thuộc khu vực nào, None nếu
    channel_id đó KHÔNG phải 1 trong 5 Thread Hội Mạo Hiểm Giả của server này (VD
    người chơi gõ lệnh `!move` nhầm kênh thường)."""
    for mk, cid in _threads(bot).get(guild_id, {}).items():
        if cid == channel_id:
            return mk
    return None


async def ensure_area_thread(bot, guild: discord.Guild, map_key: str) -> discord.Thread | None:
    """Trả về Thread THẬT ứng với `map_key` ở `guild` này — tạo mới (public thread,
    KHÔNG auto-archive quá sớm) nếu chưa có hoặc Thread cũ đã bị xoá/archive hẳn
    (Discord không cho unarchive Thread đã bị xoá — tạo lại 1 cái mới, tự cập nhật
    lại `bot.guildhall_threads`, KHÔNG mất map/vị trí người chơi vì field_state chỉ
    lưu `map_key`, không lưu thread_id).

    Trả về None nếu server CHƯA cấu hình kênh cha (`/guildhall_setup`), hoặc kênh cha
    đã cấu hình bị xoá/bot mất quyền tạo Thread ở đó."""
    parent_id = get_parent_channel_id(bot, guild.id)
    if not parent_id:
        return None
    parent = guild.get_channel(parent_id)
    if parent is None or not isinstance(parent, discord.TextChannel):
        return None

    chan_map = get_channel_map(map_key)
    if chan_map is None:
        return None

    # 🔒 Từ đây trở xuống là đoạn "kiểm tra rồi tạo" (check-then-create) — PHẢI giữ
    # ĐÚNG 1 coroutine chạy tại 1 thời điểm cho CÙNG 1 (guild_id, map_key), nếu không
    # nhiều người cùng băng Cổng/`/guildhall_enter` lần đầu vào 1 khu vực sẽ tạo ra
    # NHIỀU Thread trùng nhau — xem docstring _thread_locks() ở trên.
    async with _lock_for(bot, guild.id, map_key):
        existing_id = get_thread_id(bot, guild.id, map_key)
        if existing_id:
            thread = guild.get_thread(existing_id)
            if thread is None:
                try:
                    thread = await guild.fetch_channel(existing_id)
                except (discord.NotFound, discord.HTTPException):
                    thread = None
            if isinstance(thread, discord.Thread):
                if thread.archived:
                    try:
                        await thread.edit(archived=False)
                    except discord.HTTPException:
                        pass
                return thread
            # Thread cũ không còn tồn tại -> rơi xuống tạo mới bên dưới.

        try:
            thread = await parent.create_thread(
                name=chan_map.display_name[:100],
                type=discord.ChannelType.public_thread,
                auto_archive_duration=10080,  # 7 ngày không ai nhắn -> tự archive (unarchive lại được ở lần vào sau).
                reason="Hội Mạo Hiểm Giả — tự tạo Thread khu vực.",
            )
        except discord.HTTPException:
            return None

        _threads(bot).setdefault(guild.id, {})[map_key] = thread.id
        return thread


# =================================================================
# VỊ TRÍ NGƯỜI CHƠI — tái dùng core/field_position.py, KHÔNG tự chế lại logic.
# =================================================================
def get_position(bot, user_id: int) -> dict:
    """Field_state hiện tại — spawn MỚI ở Đại Sảnh (GUILD_HALL_ENTRY_MAP_KEY) nếu
    người này CHƯA từng vào Hội Mạo Hiểm Giả lần nào."""
    positions = _positions(bot)
    if user_id not in positions:
        entry_map = get_channel_map(GUILD_HALL_ENTRY_MAP_KEY)
        state = fp.new_field_state(entry_map.spawn_a)
        state["map_key"] = GUILD_HALL_ENTRY_MAP_KEY
        state["channel_key"] = GUILD_HALL_ENTRY_MAP_KEY
        positions[user_id] = state
    return positions[user_id]


def current_map(bot, user_id: int) -> "fp.ChannelMap":
    state = get_position(bot, user_id)
    return get_channel_map(state["map_key"])


def positions_on_map(bot, map_key: str, exclude_user_id: int | None = None) -> dict[int, dict]:
    """Toàn bộ field_state hiện có đang đứng ĐÚNG `map_key` này — dùng để vẽ chấm
    NHỮNG NGƯỜI KHÁC cũng đang ở cùng khu vực lên bản đồ PNG (core/field_map_render.py),
    giống cách core/babel_tower.py liệt kê players trong 1 BabelRun.

    ⚠️ `bot.guildhall_positions` là dict TOÀN CỤC theo user_id (KHÔNG tách riêng theo
    guild — xem docstring đầu file), nên 2 người ở 2 SERVER KHÁC NHAU nhưng cùng đứng
    map_key trùng tên (VD cả hai cùng ở "Đại Sảnh") VẪN lọt qua bộ lọc này — nơi gọi
    (cogs/guild_hall.py) tự lọc thêm 1 lớp `ctx.guild.get_member(uid) is not None` để
    chỉ vẽ đúng người CÙNG SERVER, tránh "bóng ma" từ server khác hiện lên bản đồ.

    `exclude_user_id` — tuỳ chọn, bỏ qua ĐÚNG 1 user_id (VD chính người vừa gọi lệnh,
    nếu nơi gọi muốn tự thêm họ vào đầu danh sách players với thứ tự/màu riêng)."""
    return {
        uid: state for uid, state in _positions(bot).items()
        if state.get("map_key") == map_key and uid != exclude_user_id
    }


def apply_gate(bot, user_id: int, gate: "fp.Gate") -> None:
    """Wrapper apply_gate_teleport() — đồng bộ luôn field 'map_key' (field_position.py
    gốc chỉ tự cập nhật 'channel_key', module này giữ CẢ HAI trỏ cùng giá trị)."""
    state = get_position(bot, user_id)
    fp.apply_gate_teleport(state, gate)
    state["map_key"] = gate.target_map_key