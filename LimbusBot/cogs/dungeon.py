import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import os
import random
import re

from core.dungeon_battle import DungeonRun
from core import multi_id
from core import user_level
from core.models import RYOSHU_BLADE_KEY
from core.ui_helpers import hp_bar, hp_state_color
from core.economy import (
    is_hardcore_hp_locked, get_hardcore_hp,
    HARDCORE_MAX_HP,
    admin_add_hardcore_hp, admin_remove_hardcore_hp, admin_revive_hardcore_hp,
)
from core.storage import save_state
from core.hardcore_roles import sync_dead_role_for_member, announce_hardcore_death
from core.dungeon_rooms_ui import send_floor_room_lobby
from core import dungeon_gift_ui
from core import dungeon_gift_engine
from core import dungeon_shop_ui
from core import inventory as inv
from data.artifacts import get_artifact, DUNGEON_ARTIFACTS
from data.dungeon_gifts_db import DUNGEON_GIFTS, TIER_ROMAN
import data.assets as assets

# Emoji hiển thị theo tier Cổ Vật ở embed /inventory — chỉ để trang trí, KHÔNG ảnh
# hưởng logic (xem data/artifacts.py để biết field "tier" thật của từng item).
ARTIFACT_TIER_EMOJI = {"common": "⚪", "rare": "🟣", "legendary": "✨"}

# Emoji hiển thị theo rarity E.G.O Gift ở embed /dungeon_gifts — cùng quy ước
# ARTIFACT_TIER_EMOJI ở trên, chỉ thêm "epic" (Gift có 4 rarity, Cổ Vật chỉ có 3).
GIFT_RARITY_EMOJI = {"common": "⚪", "rare": "🟣", "epic": "🟠", "legendary": "✨"}

# ---------------------------------------------------------------
# 🔫 Loại súng dùng cho lệnh roleplay /hardcore_hp_shoot (Admin) — key ngắn (dùng khi gõ
# `!` prefix, không cần ngoặc kép) map sang tên hiển thị đầy đủ (hiện trong embed + dropdown
# Slash). Thêm loại súng mới chỉ cần thêm 1 dòng ở đây, KHÔNG cần sửa gì thêm ở
# hardcore_hp_shoot() bên dưới.
# ---------------------------------------------------------------
GUN_TYPES: dict[str, str] = {
    "pistol": "Súng Ngắn",
    "smg": "Súng Tiểu Liên",
    "ar": "Súng Trường Tấn Công",
    "sniper": "Súng Bắn Tỉa",
    "shotgun": "Súng Bắn Đạn Ghém",
    "mg": "Súng Máy",
    "grenade_launcher": "Súng Phóng Lựu",
    "at": "Súng Chống Tăng",
}


def _resolve_key(raw: str, mapping: dict[str, str]) -> str | None:
    """Nhận diện KEY (không phải tên hiển thị) trong `mapping` (GUN_TYPES hoặc
    DISTANCE_TYPES) từ input `raw` — chấp nhận CẢ key ngắn (dễ gõ ở lệnh `!` prefix) LẪN
    tên hiển thị đầy đủ có dấu (thường có sẵn khi chọn qua dropdown Slash `/`), không
    phân biệt hoa/thường. Trả về KEY nếu khớp (dùng để tra GUN_ACCURACY/hiển thị), None
    nếu không khớp gì."""
    raw_key = raw.strip().lower()
    if raw_key in mapping:
        return raw_key
    for k, display in mapping.items():
        if display.lower() == raw_key:
            return k
    return None


def _resolve_gun_type(raw: str) -> str | None:
    """Tên hiển thị đầy đủ của loại súng khớp với `raw` (key ngắn hoặc tên đầy đủ),
    None nếu không khớp loại súng nào trong GUN_TYPES. (Giữ lại tên hàm CŨ để không phá
    chỗ nào lỡ còn gọi trực tiếp — hành vi giống hệt GUN_TYPES.get(_resolve_key(raw,
    GUN_TYPES))."""
    key = _resolve_key(raw, GUN_TYPES)
    return GUN_TYPES[key] if key else None


# ---------------------------------------------------------------
# 📏 Khoảng cách nổ súng — CÙNG cấu trúc key ngắn -> tên hiển thị như GUN_TYPES, dùng
# chung _resolve_key() ở trên để nhận diện, KHÔNG cần viết riêng 1 hàm resolve nữa.
# ---------------------------------------------------------------
DISTANCE_TYPES: dict[str, str] = {
    "cuc_gan": "Cực Gần (0-5m)",
    "gan": "Gần (5-30m)",
    "trung": "Trung Bình (30-150m)",
    "xa": "Xa (150-600m)",
    "rat_xa": "Rất Xa (600m-2km)",
    "cuc_xa": "Cực Xa (2km-5km)",
}

# ⚠️ Tỉ lệ trúng (0.0-1.0) theo TỪNG loại súng x TỪNG khoảng cách (0-5km, 6 mốc) — ƯỚC
# LƯỢNG BAN ĐẦU (ASSUMPTION) dựa theo tầm hiệu quả thực tế của từng loại súng: Súng
# Ngắn/SMG/Shotgun gần như VÔ DỤNG quá 600m (rơi về 0%); Súng Trường Tấn Công/Súng Máy
# vẫn còn tác dụng tới ~2km nhưng giảm mạnh; Súng Bắn Tỉa NGƯỢC LẠI — yếu khi quá gần
# (khó lấy điểm ngắm), mạnh nhất ở Rất Xa (600m-2km), giảm nhẹ ở Cực Xa (2-5km, vượt tầm
# bắn hiệu quả thông thường); Súng Phóng Lựu tệ ở Cực Gần (mảnh văng nguy hiểm cho chính
# người bắn) và giảm mạnh sau ~2km (hết tầm bắn đạn cầu vồng); Súng Chống Tăng (tên lửa
# dẫn đường kiểu Javelin) là loại DUY NHẤT còn tác dụng đáng kể ở Cực Xa (2-5km). Chỉnh
# trực tiếp dict bên dưới để cân bằng lại khi cần, không cần sửa logic roll.
GUN_ACCURACY: dict[str, dict[str, float]] = {
    "pistol":            {"cuc_gan": 0.95, "gan": 0.75, "trung": 0.30, "xa": 0.05, "rat_xa": 0.00, "cuc_xa": 0.00},
    "smg":               {"cuc_gan": 0.95, "gan": 0.85, "trung": 0.45, "xa": 0.15, "rat_xa": 0.02, "cuc_xa": 0.00},
    "ar":                {"cuc_gan": 0.85, "gan": 0.85, "trung": 0.75, "xa": 0.55, "rat_xa": 0.20, "cuc_xa": 0.05},
    "sniper":            {"cuc_gan": 0.30, "gan": 0.40, "trung": 0.60, "xa": 0.85, "rat_xa": 0.95, "cuc_xa": 0.70},
    "shotgun":           {"cuc_gan": 0.98, "gan": 0.85, "trung": 0.30, "xa": 0.05, "rat_xa": 0.00, "cuc_xa": 0.00},
    "mg":                {"cuc_gan": 0.75, "gan": 0.80, "trung": 0.80, "xa": 0.65, "rat_xa": 0.35, "cuc_xa": 0.10},
    "grenade_launcher":  {"cuc_gan": 0.20, "gan": 0.45, "trung": 0.65, "xa": 0.60, "rat_xa": 0.30, "cuc_xa": 0.05},
    "at":                {"cuc_gan": 0.35, "gan": 0.50, "trung": 0.65, "xa": 0.75, "rat_xa": 0.80, "cuc_xa": 0.60},
}


def gun_hit_chance(gun_key: str, distance_key: str) -> float:
    """Tỉ lệ trúng (0.0-1.0) của `gun_key` (key trong GUN_TYPES) ở `distance_key` (key
    trong DISTANCE_TYPES). Trả về 0.5 (mặc định trung tính) nếu lỡ gặp tổ hợp lạ không có
    trong bảng — về lý thuyết không xảy ra vì Cog luôn validate qua _resolve_gun_type()/
    _resolve_distance() trước khi gọi hàm này, chỉ là lưới an toàn phòng hờ."""
    return GUN_ACCURACY.get(gun_key, {}).get(distance_key, 0.5)
    return None

try:
    from mutagen.mp3 import MP3
    _MUTAGEN_AVAILABLE = True
except ImportError:
    # Nếu chưa cài `pip install mutagen` thì bot vẫn chạy bình thường,
    # chỉ là sẽ tự rơi về mặc định 60s thay vì tự đọc file mp3.
    _MUTAGEN_AVAILABLE = False

# Cache thời lượng đã đọc được (giây) theo đường dẫn file, tránh phải mở lại
# cùng 1 file mp3 nhiều lần khi nó được random trúng lại ở lượt sau.
_music_duration_cache: dict[str, int] = {}

def get_floor_image(floor_number: int) -> str:
    max_floor = max(assets.DUNGEON_FLOORS.keys())
    return assets.DUNGEON_FLOORS[floor_number if floor_number <= max_floor else max_floor]

def _get_music_duration(music_path: str) -> int:
    """Đọc độ dài (giây) của 1 file mp3, có cache. Lỗi/thiếu mutagen -> mặc định 60s."""
    if music_path in _music_duration_cache:
        return _music_duration_cache[music_path]
    if not _MUTAGEN_AVAILABLE:
        return assets.DUNGEON_DEFAULT_LOADING_SECONDS
    try:
        duration = round(MP3(music_path).info.length)
        _music_duration_cache[music_path] = duration
        return duration
    except Exception:
        # File mp3 lỗi/không đọc được -> an toàn, dùng lại mặc định 60s.
        return assets.DUNGEON_DEFAULT_LOADING_SECONDS

def pick_random_music() -> tuple[str | None, int]:
    """Random 1 bài mp3 bất kỳ trong kho nhạc chung (data/assets.py -> DUNGEON_MUSIC_FOLDER),
    KHÔNG phân biệt theo Tầng. Trả về (đường_dẫn_file, thời_lượng_giây).
    Nếu thư mục rỗng/không tồn tại -> trả về (None, 60s mặc định)."""
    try:   # ưu tiên bài loading/bài thường, loại nhạc boss/phase (core/dungeon_voice.py)
        from core.dungeon_voice import pick_loading_track
        _p = pick_loading_track()
        if _p and os.path.isfile(_p):
            return _p, _get_music_duration(_p)
    except Exception:
        pass
    folder = getattr(assets, "DUNGEON_MUSIC_FOLDER", None)
    if not folder or not os.path.isdir(folder):
        return None, assets.DUNGEON_DEFAULT_LOADING_SECONDS

    mp3_files = [f for f in os.listdir(folder) if f.lower().endswith(".mp3")]
    if not mp3_files:
        return None, assets.DUNGEON_DEFAULT_LOADING_SECONDS

    chosen = os.path.join(folder, random.choice(mp3_files))
    return chosen, _get_music_duration(chosen)

class _SkipLoadingView(discord.ui.View):
    """View chỉ có 1 nút Bỏ Qua — giống cơ chế `/quit`: cần TOÀN BỘ tổ đội
    (`allowed_user_ids`) bấm đồng ý mới thực sự bỏ qua nhạc chờ, trừ khi đi solo
    (chỉ 1 người) thì bấm phát bỏ qua ngay. Khi đủ vote, set skip_event để vòng
    lặp ở send_loading_screen() thoát sớm, không cần đợi hết thời lượng nhạc."""

    def __init__(self, skip_event: asyncio.Event, allowed_user_ids: set[int], duration: int):
        super().__init__(timeout=duration + 10)
        self.skip_event = skip_event
        self.allowed_user_ids = allowed_user_ids
        self.votes: set[int] = set()
        self.total = len(allowed_user_ids)

        self.skip_button = discord.ui.Button(label=self._label(), style=discord.ButtonStyle.secondary)
        self.skip_button.callback = self.on_skip
        self.add_item(self.skip_button)

    def _label(self) -> str:
        if self.total <= 1:
            return "⏭️ Bỏ Qua Nhạc Chờ"
        return f"⏭️ Bỏ Qua Nhạc Chờ ({len(self.votes)}/{self.total})"

    async def on_skip(self, interaction: discord.Interaction):
        if self.total > 0 and interaction.user.id not in self.allowed_user_ids:
            await interaction.response.send_message("❌ Chỉ thành viên trong tổ đội mới được vote bỏ qua nhạc chờ!", ephemeral=True)
            return

        if interaction.user.id in self.votes:
            await interaction.response.send_message("✅ Bạn đã vote rồi — đang chờ đồng đội còn lại!", ephemeral=True)
            return

        self.votes.add(interaction.user.id)

        # Solo (1 mình) hoặc đã đủ phiếu cả tổ đội -> bỏ qua ngay.
        if self.total <= 1 or len(self.votes) >= self.total:
            self.skip_event.set()
            self.skip_button.disabled = True
            self.skip_button.label = "⏭️ Đã Bỏ Qua!"
            try:
                await interaction.response.edit_message(view=self)
            except discord.HTTPException:
                pass
            self.stop()
            return

        # Chưa đủ phiếu -> cập nhật số phiếu trên nút, tiếp tục chờ đồng đội.
        self.skip_button.label = self._label()
        try:
            await interaction.response.edit_message(view=self)
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        self.skip_button.disabled = True


async def send_loading_screen(
    destination,
    floor_number: int,
    title: str = "⏳ Đang Tải Tầng...",
    allowed_skip_user_ids: set[int] | None = None,
) -> None:
    """Wrapper: chọn bài, cho VOICE phát ĐÚNG bài đó cùng lúc với tin nhắn loading, và tắt nhạc loading khi xong
    (hết giờ / cả tổ đội bấm bỏ qua / lỗi). Phần hiển thị nằm ở _send_loading_screen_inner()."""
    music_path, duration = pick_random_music()
    _ch = getattr(destination, "channel", None) or destination
    _cid = getattr(_ch, "id", None)
    _bot = getattr(destination, "bot", None)   # Context có .bot; TextChannel thì lấy client qua _state
    if _bot is None:
        _bot = getattr(getattr(_ch, "_state", None), "_get_client", lambda: None)()
    try:
        if _bot is not None and _cid is not None:
            from core.dungeon_voice import loading_begin
            loading_begin(_bot, _cid, music_path)
    except Exception as e:
        print(f"[dungeon_voice] loading_begin lỗi: {e}")
    try:
        await _send_loading_screen_inner(destination, floor_number, title, allowed_skip_user_ids, music_path, duration)
    finally:
        try:
            if _bot is not None and _cid is not None:
                from core.dungeon_voice import loading_end
                loading_end(_bot, _cid)
        except Exception as e:
            print(f"[dungeon_voice] loading_end lỗi: {e}")


async def _send_loading_screen_inner(
    destination,
    floor_number: int,
    title: str,
    allowed_skip_user_ids: set[int] | None,
    music_path: str | None,
    duration: int,
) -> None:
    """Hiện 1 embed loading (thanh progress giả lập theo % thời gian nhạc chờ) rồi tự xoá
    khi xong — dùng thay cho việc hiện luôn nội dung Tầng ngay lập tức.
    Nhạc được RANDOM hoàn toàn trong kho nhạc chung, không phân biệt Tầng đang vào.
    `destination` cần có sẵn hàm .send() (Context, TextChannel, Thread...).

    Có kèm nút "⏭️ Bỏ Qua Nhạc Chờ" — giống `/quit`: cần TOÀN BỘ
    `allowed_skip_user_ids` (cả tổ đội) bấm đồng ý mới thực sự bỏ qua, trừ khi
    chỉ có 1 người (đi solo) thì bấm phát bỏ qua ngay. Để None/rỗng nếu muốn
    ai bấm cũng bỏ qua ngay lập tức (không cần vote)."""
    bar_length = 10

    def build_embed(filled: int, remaining: int) -> discord.Embed:
        bar = "🟩" * filled + "⬛" * (bar_length - filled)
        percent = round((filled / bar_length) * 100)
        status = "Chuẩn bị vào trận..." if remaining <= 0 else f"còn khoảng **{remaining}s**"
        return discord.Embed(
            title=title,
            description=f"🎵 Nhạc chờ đang phát...\n`{bar}` {percent}% — {status}",
            color=0x2C2F33
        )

    # Nếu random trúng file mp3 hợp lệ -> đính kèm luôn để người chơi bấm nghe trong lúc chờ.
    music_file = discord.File(music_path) if music_path else None

    skip_event = asyncio.Event()
    view = _SkipLoadingView(skip_event, allowed_skip_user_ids or set(), duration)

    msg = await destination.send(embed=build_embed(0, duration), file=music_file, view=view) if music_file \
        else await destination.send(embed=build_embed(0, duration), view=view)
    view.message = msg

    steps = 8 if duration >= 16 else max(1, duration)
    interval = duration / steps
    for i in range(1, steps + 1):
        try:
            # Chờ interval như cũ, NHƯNG thoát sớm ngay khi skip_event được set (bấm nút).
            await asyncio.wait_for(skip_event.wait(), timeout=interval)
        except asyncio.TimeoutError:
            pass
        if skip_event.is_set():
            break
        filled = round((i / steps) * bar_length)
        remaining = max(0, round(duration - i * interval))
        try:
            await msg.edit(embed=build_embed(filled, remaining))
        except discord.HTTPException:
            pass

    try:
        await msg.delete()
    except discord.HTTPException:
        pass

class BossPartTargetView(discord.ui.View):
    """Nút bấm chọn mục tiêu CHO RIÊNG Phần Thân (Cánh Tay Trái/Phải..., xem
    core/boss_parts.py) — thay cho việc phải tự gõ số Quái, giống UI "1 Left Arm
    / 2 Right Arm" của Library of Ruina gốc. CHỈ hiện khi trận đang có ít nhất 1 Boss
    thuộc BOSS_BODY_ANATOMY còn sống (build_boss_target_view() bên dưới tự kiểm tra,
    trả None nếu không cần).

    ⚠️ CHỈ liệt kê Phần Thân — THÂN CHÍNH (dù có Phần Thân hay không) KHÔNG có nút
    riêng ở đây nữa, luôn chọn bằng cách gõ số Quái như quái thường (VD `/skill 1 1`
    để nhắm thẳng thân chính nếu nó là Quái số 1). Quái/Boss KHÔNG có Phần Thân cũng
    vẫn chọn bằng số Quái như trước, không có gì đổi — đúng phạm vi đã thống nhất: chỉ
    thay CÁCH CHỌN MỤC TIÊU cho riêng Phần Thân, cơ chế đánh (`/attack`, `/skill`,
    `/focus`, `/clash`, `/ego`...) giữ NGUYÊN 100%.

    Bấm 1 nút CHỈ LƯU LẠI lựa chọn (game.players[uid]["pending_target"]) — KHÔNG tự ra
    đòn thay người chơi. Người chơi vẫn phải tự gõ lệnh như bình thường; nếu gõ lệnh mà
    KHÔNG kèm số Quái ở cuối, bot sẽ tự lấy ĐÚNG mục tiêu vừa bấm ở đây (xem
    cogs/combat.py::_resolve_pending_target()) thay vì mặc định Quái 1 — gõ số Quái
    tường minh vẫn luôn được ưu tiên tuyệt đối, nút bấm chỉ "điền hộ" khi bỏ trống.

    KHÔNG giới hạn riêng người bấm (giống MusicControlView ở cogs/music.py) — cả tổ đội
    cùng thấy 1 View chung dưới embed trạng thái, ai bấm cũng chỉ đổi pending_target CỦA
    CHÍNH họ, không ảnh hưởng lựa chọn của đồng đội khác."""

    MAX_BUTTONS = 25  # trần nút Discord cho 1 View (5 hàng x 5 nút)

    def __init__(self, game, timeout: int = 900):
        super().__init__(timeout=timeout)
        self.game = game
        self._build_buttons()

    def _build_buttons(self):
        from core.boss_parts import is_boss_part

        self.clear_items()
        count = 0
        for eid, e in self.game.enemies.items():
            if e.get("hp", 0) <= 0:
                continue
            if not is_boss_part(e):
                continue  # CHỈ hiện nút cho Phần Thân — thân chính (dù có Phần Thân
                # hay không) LUÔN chọn bằng cách gõ số Quái như quái thường, không có
                # nút riêng nữa (tránh trùng/rối với chính lệnh không kèm số Quái).
            if count >= self.MAX_BUTTONS:
                break
            label = f"{eid} · {e['name']}"
            if len(label) > 80:  # trần label nút của Discord
                label = label[:77] + "..."
            button = discord.ui.Button(label=label, style=discord.ButtonStyle.primary, row=min(count // 5, 4))
            button.callback = self._make_callback(eid)
            self.add_item(button)
            count += 1

    def _make_callback(self, eid: int):
        async def callback(interaction: discord.Interaction):
            uid = multi_id.acting_uid(self.game, interaction.user.id)
            player = self.game.players.get(uid)
            if player is None:
                return await interaction.response.send_message(
                    "❌ Bạn không ở trong trận này!", ephemeral=True
                )
            entry = self.game.enemies.get(eid)
            if entry is None or entry.get("hp", 0) <= 0:
                return await interaction.response.send_message(
                    "❌ Mục tiêu này đã bị hạ hoặc không còn tồn tại!", ephemeral=True
                )
            player["pending_target"] = eid
            await interaction.response.send_message(
                f"🎯 Đã chọn **{entry['name']}** (Quái {eid}) làm mục tiêu — gõ `/attack`, "
                f"`/skill`, `/focus`, `/clash` hoặc `/ego` mà **KHÔNG kèm số Quái** để tự "
                f"nhắm vào đây (gõ kèm số Quái vẫn ưu tiên hơn lựa chọn này).",
                ephemeral=True,
            )
        return callback

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


def build_boss_target_view(game) -> "BossPartTargetView | None":
    """Trả về 1 BossPartTargetView MỚI nếu `game.enemies` hiện có Boss có Phần Thân
    còn sống (core/boss_parts.py::boss_target_buttons_needed()), None nếu không — nơi
    gọi (combat.py, apocalypse.py, apoc_idle.py, dungeon_rooms_ui.py...) chỉ cần gắn
    thẳng kết quả vào `view=` của lệnh gửi embed trạng thái, không cần tự import
    core.boss_parts hay tự kiểm tra điều kiện ở từng nơi."""
    from core.boss_parts import boss_target_buttons_needed
    if not boss_target_buttons_needed(game.enemies):
        return None
    return BossPartTargetView(game)


def insert_ghost_easter_egg(embeds: list[discord.Embed], run) -> list[discord.Embed]:
    """👻 Easter egg "Araya" — chèn THÊM 1 embed CHỈ có ảnh (không tiêu đề/mô tả) ngay
    SAU embed của 1 con quái được chọn NGẪU NHIÊN mỗi lần gọi, tạo cảm giác "araya nấp
    sau lưng" đúng 1 con quái bất kỳ trong danh sách (xem data/assets.py::
    GHOST_IMAGE_URLS + get_random_ghost_url() — 3 ảnh/gif khác nhau, random 1 cái mỗi
    lần kích hoạt).

    ⚠️ CHỈ dành riêng cho Ryōshū [HoS] (RYOSHU_BLADE_KEY) — "ghost" ở đây CHÍNH LÀ
    Araya (xem core/araya.py), nên easter egg này giờ CHỈ kích hoạt nếu có ÍT NHẤT 1
    người chơi trong `run.players` đang trang bị ĐÚNG id đó (tra qua "equip_key",
    khớp field DungeonRun dùng — KHÁC "identity_key" của PvP thuần battle.py). Trước
    đây hàm này kích hoạt vô điều kiện cho MỌI trận, không phân biệt có Ryōshū hay
    không — đã sửa lại đúng ý nghĩa "araya nấp sau lưng quái của Ryōshū".

    Dùng chung cho MỌI nơi hiển thị danh sách embed Quái/Boss (Tầng Dungeon, Đợt Ô
    Nhiễm/apocalypse.py, Apoc Idle - World Event/apoc_idle.py — cả 3 đều gọi
    create_enemy_embeds() bên dưới, nên chỉ cần sửa đúng 1 chỗ này là tự động áp dụng
    cho cả 3), KHÔNG đổi list gốc `embeds` (trả về list MỚI).

    An toàn no-op (trả nguyên `embeds`) nếu:
        - `embeds` rỗng (không có quái nào để "nấp sau lưng").
        - KHÔNG có Ryōshū [HoS] nào trong `run.players`.
        - CẢ 3 URL trong GHOST_IMAGE_URLS đều đang để trống (chưa điền ảnh thật) —
          get_random_ghost_url() trả về None trong trường hợp đó, tránh gửi embed ảnh
          rỗng ra Discord.
    """
    has_ryoshu = any(
        p.get("equip_key") == RYOSHU_BLADE_KEY for p in getattr(run, "players", {}).values()
    )
    if not embeds or not has_ryoshu:
        return embeds

    ghost_url = assets.get_random_ghost_url()
    if not ghost_url:
        return embeds

    ghost_embed = discord.Embed()
    ghost_embed.set_image(url=ghost_url)

    insert_after = random.randrange(len(embeds))
    new_embeds = list(embeds)
    new_embeds.insert(insert_after + 1, ghost_embed)
    return new_embeds


def create_enemy_embeds(run) -> list[discord.Embed]:
    """Tạo danh sách các embed riêng biệt cho từng con quái/Boss (giống lúc `/equip`).

    ⚠️ Phần Thân (Cánh Tay Trái/Phải..., xem core/boss_parts.py) KHÔNG còn tách thành 1
    embed ĐẦY ĐỦ Tấn Công/Phòng Thủ/Tốc Độ/Kháng Tính/TOÀN BỘ Kỹ Năng như trước — bug cũ:
    part entries dùng CHUNG `identity` với thân chính (core/boss_parts.py::
    build_part_entries(), vì cần identity đó để tra kháng cự/damage type), nên embed
    riêng của 1 Phần Thân hiện ra y hệt thân chính, kể cả liệt kê ĐỦ 8-9 Skill của thân
    chính dù Phần Thân đó THẬT SỰ chỉ dùng đúng 1 Chiêu Thức riêng (part_skill) + Đánh
    Thường — gây rối, không đúng bản chất. Giờ Phần Thân CÒN SỐNG chỉ gộp chung thành 1
    field tóm tắt ("🦾 Phần Thân") ngay trong embed của ĐÚNG thân chính sở hữu chúng —
    mỗi dòng chỉ hiện HP + tên ngắn + ĐÚNG Chiêu Thức riêng của phần đó, không lặp lại
    info của thân chính."""
    from core.boss_parts import is_boss_part
    from core.ui_helpers import add_field_chunked

    # Gom Phần Thân CÒN SỐNG theo đúng thân chính sở hữu (parent_id) — dùng để nhét vào
    # field tóm tắt của thân chính đó thay vì tự tách embed riêng bên dưới.
    parts_by_parent: dict[int, list[tuple[int, dict]]] = {}
    for eid, e in run.enemies.items():
        if e["hp"] <= 0 or not is_boss_part(e):
            continue
        parts_by_parent.setdefault(e.get("parent_id"), []).append((eid, e))

    # 💠 Prescript (Rien): quái bị Rien NGƯỜI CHƠI nhắm hiện bông hoa 💠 ở tiêu đề + dòng Target; Rien là QUÁI thì hiện
    # người chơi nó nhắm. Lỗi ở đây KHÔNG được làm hỏng embed quái -> ghi log và bỏ qua.
    _flower, _rien_line = set(), {}
    try:
        from core import rien_state as _rs
        from data import rien_kit as _rk
        if hasattr(run, "rien_player_sync"):
            run.rien_player_sync()   # chọn Target ngay từ đầu trận (idempotent)
        _flower = _rs.flowered_ids(run.players.values(), _rk.RIEN_KEY)
        for _reid, _re in run.enemies.items():
            if _re.get("equip_key") == _rk.RIEN_KEY and not _re.get("is_boss_part") and _re.get("hp", 0) > 0:
                _l = _rs.target_line(_re, run.players)
                if _l:
                    _rien_line[_reid] = _l
    except Exception:
        import logging
        logging.exception("create_enemy_embeds: Prescript UI lỗi")
    # 🌸 Prescript (Don): quái là Prescript's Target của Don NGƯỜI CHƠI cũng hiện 💠 + dòng Target (target chọn ở run._don_player_sync()).
    _don_flower = set()
    try:
        from core import don_state as _ds
        from data import don_kit as _dk
        _don_owners = [p for p in run.players.values() if (p.get("equip_key") or p.get("identity_key")) == _dk.DON_KEY]
        _don_flower = {t for t in _ds.flowered_ids(_don_owners) if t in run.enemies and run.enemies[t].get("hp", 0) > 0}
        _flower = set(_flower) | _don_flower
    except Exception:
        import logging
        logging.exception("create_enemy_embeds: Prescript UI (Don) lỗi")

    embeds = []
    for eid, e in run.enemies.items():
        if e["hp"] <= 0 or is_boss_part(e):
            continue  # Phần Thân xử lý gộp vào field của thân chính bên dưới, không tự embed riêng.
        intent = ""
        if e["action"]:
            if e["action"]["type"] in ("attack", "clash"):
                t_name = run.players[e["action"]["target_id"]]["name"]
                intent = f"🎯 Nhắm: **{t_name}**"
            elif e["action"]["type"] == "block": intent = "🛡️ Thủ thế"
            elif e["action"]["type"] == "evade": intent = "💨 Đợi né"
        
        # 🦾 Thân chính sở hữu Phần Thân (Boss body parts) -> hiển thị HP dạng "1 pool
        # chung" (lõi + tổng Phần Thân còn sống, xem core/boss_parts.py::total_hp(),
        # quy tắc 6) THAY vì chỉ riêng con số lõi — đúng ý nghĩa "đánh trúng Phần Thân
        # cũng kéo tụt luôn HP thân chính hiển thị". Quái/Boss KHÔNG có Phần Thân nào
        # (parts rỗng) vẫn hiện y hệt raw e['hp']/e['max_hp'] như trước, không đổi.
        # ⚠️ Tra parts_by_parent NGAY TẠI ĐÂY (thay vì để ở vị trí cũ bên dưới, sau khi
        # embed đã dựng xong) vì display_hp/display_max_hp cần biết trước khi build
        # embed — field "🦾 Phần Thân" bên dưới TÁI SỬ DỤNG lại đúng biến `parts` này.
        parts = parts_by_parent.get(eid)
        display_hp, display_max_hp = e['hp'], e['max_hp']
        if parts:
            from core.boss_parts import total_hp as _bp_total_hp, total_max_hp as _bp_total_max_hp
            display_hp = _bp_total_hp(eid, run.enemies)
            display_max_hp = _bp_total_max_hp(eid, run.enemies)

        _desc = intent if intent else "⏳ Đang chờ hành động..."
        if eid in _don_flower:
            _desc = "📜 **Prescript's Target** — Don đang nhắm quái này (đánh trúng bằng skill có Mark of the Prescript để hoàn thành [Device])\n" + _desc
        elif eid in _flower:
            _desc = "📜 **Prescript's Target** — Rien đã khắc sắc lệnh lên quái này (xu của Rien → Unbreakable)\n" + _desc
        if eid in _rien_line:
            _desc = _rien_line[eid] + "\n" + _desc
        embed = discord.Embed(
            title=f"{'💠' if eid in _flower else '🔸'} Quái {eid}: {e['name']}",
            description=_desc,
            color=hp_state_color(display_hp, display_max_hp)
        )
        
        # Hàng 1: HP (thanh trực quan) / Tấn Công / Phòng Thủ (3 field inline)
        embed.add_field(name="Máu (HP)", value=hp_bar(display_hp, display_max_hp), inline=True)
        embed.add_field(name="Tấn Công", value=e['identity'].atk, inline=True)
        embed.add_field(name="Phòng Thủ", value=e['identity'].df, inline=True)

        # Các hàng riêng: Tốc Độ / Kháng Tính / Kỹ Năng
        embed.add_field(name="Tốc Độ", value=e['identity'].speed, inline=False)
        embed.add_field(name="Kháng Tính", value=e['identity'].resists, inline=False)
        embed.add_field(name="Kỹ Năng", value=e['identity'].skills, inline=False)

        # 🦾 Phần Thân CÒN SỐNG của ĐÚNG con này (nếu có, xem docstring đầu hàm) — tóm
        # tắt HP + Chiêu Thức riêng, KHÔNG lặp lại Tấn Công/Phòng Thủ/Kháng Tính/Kỹ Năng
        # của thân chính (đã hiện đủ ở trên). `parts` đã tra ở trên (dùng chung cho
        # display_hp/display_max_hp), không tra lại lần 2.
        if parts:
            part_lines = []
            for peid, part_e in parts:
                ps = part_e.get("part_skill") or {}
                short_name = ps.get("name", "Phần Thân")
                bar = hp_bar(part_e["hp"], part_e["max_hp"])
                skill_desc = (
                    f"{ps.get('skill_name', '???')} ({ps.get('skill_dice', 1)} Dice, "
                    f"{ps.get('skill_dmg_min', 0)}-{ps.get('skill_dmg_max', 0)} DMG, "
                    f"{ps.get('skill_cd', 0)} CD)"
                )
                part_lines.append(
                    f"`{peid}` **{short_name}** — {bar}\n　⚔️ Đánh Thường hoặc **{skill_desc}**"
                )
            add_field_chunked(embed, "🦾 Phần Thân", "\n".join(part_lines))
        
        embed.set_image(url=e['identity'].image_url)
        embeds.append(embed)
    # 👻 Easter egg "araya" — CHỈ khi có Ryōshū trong đội, random 1 vị trí, xem
    # docstring insert_ghost_easter_egg().
    return insert_ghost_easter_egg(embeds, run)

class DungeonCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        if not hasattr(self.bot, 'active_dungeons'):
            self.bot.active_dungeons = {}

    @commands.hybrid_command(name="dungeon", description="Bắt đầu hầm ngục vô tận.")
    @app_commands.describe(teammates="Tag (@mention) KHÔNG GIỚI HẠN đồng đội (vd: @A @B)")
    async def dungeon(self, ctx: commands.Context, *, teammates: str = ""):
        await ctx.defer()
        
        party_members = [ctx.author]
        if ctx.interaction is not None:
            mentions = re.findall(r'<@!?(\d+)>', teammates)
            for uid in mentions:
                member = ctx.guild.get_member(int(uid)) if ctx.guild else self.bot.get_user(int(uid))
                if member and member not in party_members and not member.bot: party_members.append(member)
        else:
            for member in ctx.message.mentions:
                if member not in party_members and not member.bot: party_members.append(member)

        multi_cog = self.bot.get_cog("DungeonMultiCog")
        if multi_cog is not None and len(party_members) == 1:   # đi 1 mình: chọn chế độ
            from cogs.dungeon_multi import ModeView
            view = ModeView(multi_cog, ctx, lambda: self._start_dungeon(ctx, party_members))
            return await ctx.send("Chọn chế độ Hầm Ngục:", view=view)
        await self._start_dungeon(ctx, party_members)

    async def _start_dungeon(self, ctx: commands.Context, party_members: list):
        party_info = []
        for member in party_members:
            equip_key = self.bot.player_equips.get(member.id)
            if equip_key is None:
                return await ctx.send(f"❌ **{member.display_name}** chưa trang bị id!", ephemeral=True)
            # HARDCORE MODE: id nào đã cạn Sinh Mệnh Tuần (0/HARDCORE_MAX_HP, xem
            # core/economy.py) không được phép tham gia trận Dungeon MỚI nào cho tới
            # khi sang tuần ISO sau — chặn NGAY TỪ ĐÂY để không phí lượt cả tổ đội chờ
            # loading xong mới phát hiện ra 1 thành viên bị khoá.
            # ⚠️ CHỈ kiểm tra is_hardcore_hp_locked() (cạn Sinh Mệnh Tuần thật sự), KHÔNG
            # dùng is_hardcore_locked() (gộp cả is_corrosion_locked()) — "dungeon" đã được
            # main.py::CORROSION_COMBAT_EXEMPT_COMMANDS cố ý miễn trừ khi CHỈ đang bị khoá
            # Ăn Mòn (chưa đủ KPI hôm nay), để Tín Đồ/Bạch Tư Tế vẫn tự đi Dungeon cày tiến
            # độ Fixer được. Dùng is_hardcore_locked() ở đây sẽ VÔ HIỆU HOÁ đúng miễn trừ
            # đó và còn báo sai lý do (luôn đổ cho "Sinh Mệnh Tuần" dù nguyên nhân thật là
            # Ăn Mòn) — khớp lỗi thực tế: /hardcore_hp vẫn hiện 75/100 nhưng /dungeon vẫn
            # báo "đã cạn Sinh Mệnh Tuần".
            if is_hardcore_hp_locked(self.bot, member.id):
                return await ctx.send(
                    f"☠️ **{member.display_name}** đã cạn **Sinh Mệnh Tuần** (Hardcore HP) — "
                    f"không thể tham gia Dungeon cho tới khi sang tuần sau. Dùng `/med_status` để xem chi tiết.",
                    ephemeral=True,
                )
            party_info.append({"id": member.id, "name": member.display_name, "equip_key": equip_key})
            
        if ctx.channel.id in self.bot.active_dungeons:
            return await ctx.send("❌ Kênh này đang có một tổ đội rồi!", ephemeral=True)

        run = DungeonRun(
            party_info,
            # ⭐ Level RIÊNG THEO USER (core/user_level.py) — mirror ĐÚNG wiring đã làm
            # ở cogs/combat.py cho Battle() PvP, xem docstring DungeonRun.__init__().
            offense_levels={p["id"]: user_level.get_level(self.bot, p["id"]) for p in party_info},
        )
        self.bot.active_dungeons[ctx.channel.id] = run
        
        embed_start = discord.Embed(title="Dungeon Run Started!", color=0xF1C40F)
        embed_start.set_image(url=assets.URL_DUNGEON_ENTRY)
        await ctx.send(embed=embed_start)

        # UI loading (thay cho nhạc chờ) trước khi vào Tầng — mặc định 60s nếu tầng
        # chưa được khai báo trong data/assets.py (DUNGEON_FLOOR_MUSIC_DURATION).
        await send_loading_screen(
            ctx, run.floor,
            title="⏳ Đang Vào Hầm Ngục...",
            allowed_skip_user_ids={p["id"] for p in party_info},
        )

        party_names = ", ".join([p["name"] for p in party_info])
        await ctx.send(f"**Tổ đội ({len(party_info)} người):** {party_names}")

        # Sảnh chờ Room 1-5 + Main Chamber (core/dungeon_rooms_ui.py) — thay cho việc
        # gửi thẳng embed Tầng + quái ngay lập tức như trước. Combat của Tầng này vẫn
        # đã được DungeonRun tự sinh sẵn ở trên (run = DungeonRun(party_info)), chỉ
        # LỘ RA khi có người bấm 1 Room loại Combat hoặc bấm "Main Chamber".
        run.interlude = True

        async def _open_floor():
            run.interlude = False
            await send_floor_room_lobby(ctx, self.bot, ctx.channel.id, run)

        await dungeon_gift_ui.send_pack_choice(ctx, run, _open_floor)

    @commands.hybrid_command(name="quit", description="Bỏ phiếu thoát khỏi hầm ngục hiện tại.")
    async def quit(self, ctx: commands.Context):
        if ctx.channel.id not in self.bot.active_dungeons:
            return await ctx.send("❌ Kênh này hiện không có tổ đội nào!", ephemeral=True)
            
        run = self.bot.active_dungeons[ctx.channel.id]
        if ctx.author.id not in run.players:
            return await ctx.send("❌ Bạn không nằm trong tổ đội này!", ephemeral=True)

        total_players = len(run.players)
        if multi_id.is_multi(run):   # cả đội là của 1 người -> thoát luôn
            total_players = 1
            multi_cog = self.bot.get_cog("DungeonMultiCog")
            if multi_cog is not None:
                del self.bot.active_dungeons[ctx.channel.id]
                save_state(self.bot)
                await ctx.send("🏳️ Đã rút lui. Đang xoá các bài của trận này...")
                return await multi_cog.delete_posts(run)
        
        # Thoát thẳng nếu chỉ đi 1 mình
        if total_players == 1:
            floor = run.floor
            del self.bot.active_dungeons[ctx.channel.id]
            embed = discord.Embed(title="🏳️ Rút Lui Khỏi Hầm Ngục", description=f"Đã rút lui ở **Tầng {floor}**.", color=0x95A5A6)
            return await ctx.send(embed=embed)
            
        # Thêm vào danh sách bầu chọn nếu đi nhiều người
        run.exit_votes.add(ctx.author.id)
        if len(run.exit_votes) >= total_players:
            floor = run.floor
            del self.bot.active_dungeons[ctx.channel.id]
            embed = discord.Embed(title="🏳️ Rút Lui Khỏi Hầm Ngục", description=f"Toàn bộ tổ đội đã đồng ý rút lui ở **Tầng {floor}**.", color=0x95A5A6)
            return await ctx.send(embed=embed)
        else:
            return await ctx.send(f"✅ **{ctx.author.display_name}** muốn rút lui khỏi hầm ngục! ({len(run.exit_votes)}/{total_players} phiếu đồng ý)")

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !dungeon_resend_room)
    # để giải phóng 1 slash slot — lệnh KHÔI PHỤC chỉ cần khi bot vừa restart
    # giữa trận, trường hợp hiếm.
    @commands.command(
        name="dungeon_resend_room",
        help="Gửi lại sảnh chờ Room (nút bấm mới, hoạt động ngay) nếu nút cũ bị 'chết' sau khi bot restart.",
    )
    async def dungeon_resend_room(self, ctx: commands.Context):
        # ⚠️ LỆNH KHÔI PHỤC — core/dungeon_rooms_ui.py cố ý KHÔNG lưu
        # bot.dungeon_room_state xuống save_state.json (xem docstring
        # _room_state_store()), và View của nó không có custom_id/không được
        # bot.add_view() đăng ký lại lúc khởi động -> MỌI tin nhắn Room (sảnh chờ
        # 5 Room LẪN Room Sự Kiện 2 lựa chọn) đang mở lúc bot restart sẽ có nút bấm
        # "chết" vĩnh viễn (Discord báo "didn't respond in time", console không có
        # traceback vì interaction chưa từng chạm tới code). DungeonRun (quái/HP/
        # Tầng) vẫn nguyên vẹn qua restart — CHỈ riêng lớp UI Room này mất theo RAM.
        # Lệnh này tự roll 1 layout Room MỚI, gửi 1 sảnh chờ MỚI với nút bấm sống
        # ngay trong tiến trình hiện tại -> khôi phục ngay, không cần restart lại
        # lần nữa. Đánh đổi: Room nào đội đã dùng trước lúc kẹt (nếu có) sẽ được
        # random lại từ đầu cho Tầng này — chấp nhận được vì đây chỉ là lớp
        # flavor/phụ, không đụng gì tới HP/Tầng/quái thật của DungeonRun.
        if ctx.channel.id not in self.bot.active_dungeons:
            return await ctx.send("❌ Kênh này hiện không có tổ đội Dungeon nào đang hoạt động!", ephemeral=True)

        run = self.bot.active_dungeons[ctx.channel.id]
        if ctx.author.id not in run.players:
            return await ctx.send("❌ Bạn không nằm trong tổ đội này!", ephemeral=True)

        if getattr(run, "shop", None):
            return await ctx.send("🛒 Shop đang mở — gõ `!dshop` để lấy lại nút.", ephemeral=True)
        run.interlude = False

        await ctx.send(
            f"🔄 Đang gửi lại sảnh chờ Room mới cho **Tầng {run.floor}** (nút cũ có thể đã "
            "bị 'chết' do bot vừa restart giữa lúc đội đang ở màn chọn Room)..."
        )
        await send_floor_room_lobby(ctx, self.bot, ctx.channel.id, run)

    @commands.command(name="dshop", help="Gửi lại Shop Dungeon đang mở (khi mất nút / bot vừa restart).")
    async def dshop(self, ctx: commands.Context):
        run = self.bot.active_dungeons.get(ctx.channel.id)
        if run is None or ctx.author.id not in run.players:
            return await ctx.send("❌ Bạn không ở trong Dungeon nào ở kênh này!")
        if not getattr(run, "shop", None):
            return await ctx.send("❌ Hiện không có Shop. Shop mở trước mỗi Tầng Boss.")

        async def _enter_floor():
            run.interlude = False
            await send_floor_room_lobby(ctx, self.bot, ctx.channel.id, run)

        await dungeon_shop_ui.send_shop(ctx, self.bot, ctx.channel.id, run, _enter_floor)

    @commands.command(
        name="dungeon_force_end",
        help="[ADMIN] Ép buộc kết thúc Hầm Ngục đang treo trong kênh này, không cần cả tổ đội biểu quyết.",
    )
    @commands.has_permissions(administrator=True)
    async def dungeon_force_end(self, ctx: commands.Context):
        if ctx.channel.id not in self.bot.active_dungeons:
            return await ctx.send("❌ Kênh này hiện không có tổ đội nào!", ephemeral=True)

        run = self.bot.active_dungeons[ctx.channel.id]
        floor = run.floor
        player_names = [
            (ctx.guild.get_member(uid).display_name if ctx.guild and ctx.guild.get_member(uid) else str(uid))
            for uid in multi_id.reward_members(run)
        ]

        # Không đụng gì tới Sinh Mệnh Tuần (Hardcore HP) — ép kết thúc KHÔNG phải "tử
        # trận", giống hệt cách /quit (rút lui thường/biểu quyết đủ) không trừ Hardcore
        # HP, chỉ có chết THẬT trong lúc đánh (resolve_turn()) mới trừ.
        del self.bot.active_dungeons[ctx.channel.id]
        save_state(self.bot)

        embed = discord.Embed(
            title="🛠️ [ADMIN] Ép Buộc Kết Thúc Hầm Ngục",
            description=(
                f"Đã ép buộc kết thúc phiên Hầm Ngục đang treo ở **Tầng {floor}**, "
                f"không cần biểu quyết.\n"
                f"**Tổ đội:** {', '.join(player_names) if player_names else '—'}\n\n"
                "Ai muốn chơi lại chỉ cần gõ `/dungeon` để bắt đầu phiên mới ở kênh này."
            ),
            color=0xE67E22,
        )
        embed.set_footer(text=f"Thực hiện bởi {ctx.author.display_name}")
        await ctx.send(embed=embed)
        if multi_id.is_multi(run) and self.bot.get_cog("DungeonMultiCog") is not None:
            await self.bot.get_cog("DungeonMultiCog").delete_posts(run)

    @commands.command(
        name="hardcore_hp_remove",
        help="[ADMIN] Trừ (hoặc triệt tiêu hoàn toàn) Sinh Mệnh Tuần của 1 người.",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        member="Người bị trừ Sinh Mệnh Tuần",
        amount="Số điểm muốn trừ (bỏ trống = TRIỆT TIÊU HOÀN TOÀN, đưa thẳng về 0)",
    )
    async def hardcore_hp_remove(self, ctx: commands.Context, member: discord.Member, amount: int = None):
        await ctx.defer()
        if amount is not None and amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0 (bỏ trống nếu muốn triệt tiêu hết về 0)!", ephemeral=True)

        before = get_hardcore_hp(self.bot, member.id)
        after = admin_remove_hardcore_hp(self.bot, member.id, amount)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await sync_dead_role_for_member(self.bot, member)
        await announce_hardcore_death(
            self.bot, member,
            f"Bị Admin **{ctx.author.display_name}** trừ thủ công qua `/hardcore_hp_remove`"
            + (f" ({amount} điểm)." if amount is not None else " (triệt tiêu hoàn toàn)."),
            before, after,
        )

        verb = "**TRIỆT TIÊU HOÀN TOÀN**" if amount is None else f"trừ **{amount}**"
        embed = discord.Embed(
            title="☠️ [ADMIN] Trừ Sinh Mệnh Tuần",
            description=(
                f"Đã {verb} Sinh Mệnh Tuần của **{member.display_name}**.\n"
                f"`{before}/{HARDCORE_MAX_HP}` → `{after}/{HARDCORE_MAX_HP}`"
                + ("\n\n☠️ Đã cạn — gần như toàn bộ lệnh của bot sẽ bị khoá cho tới khi sang tuần ISO sau." if after <= 0 else "")
            ),
            color=0x992D22,
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="hardcore_hp_add",
        help="[ADMIN] Cộng thêm Sinh Mệnh Tuần cho 1 người (kẹp trần ở mức tối đa).",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        member="Người được cộng Sinh Mệnh Tuần",
        amount="Số điểm muốn cộng thêm (bắt buộc, phải > 0)",
    )
    async def hardcore_hp_add(self, ctx: commands.Context, member: discord.Member, amount: int):
        await ctx.defer()
        if amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0!", ephemeral=True)

        before = get_hardcore_hp(self.bot, member.id)
        after = admin_add_hardcore_hp(self.bot, member.id, amount)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await sync_dead_role_for_member(self.bot, member)

        embed = discord.Embed(
            title="💚 [ADMIN] Cộng Sinh Mệnh Tuần",
            description=(
                f"Đã cộng thêm **{amount}** Sinh Mệnh Tuần cho **{member.display_name}**.\n"
                f"`{before}/{HARDCORE_MAX_HP}` → `{after}/{HARDCORE_MAX_HP}`"
                + (f"\n\n✅ Đã hết khoá — {member.display_name} dùng lệnh & tham gia Dungeon lại bình thường." if before <= 0 and after > 0 else "")
            ),
            color=0x2ECC71,
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="hardcore_hp_shoot",
        help="[ADMIN] Trừ Sinh Mệnh Tuần kiểu roleplay 'bị bắn' — súng+khoảng cách quyết định tỉ lệ trúng.",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        shooter_name="Tên người/thực thể cầm súng bắn (chỉ để hiển thị, KHÔNG cần là thành viên Discord thật)",
        gun_type="Loại súng sử dụng",
        distance="Khoảng cách nổ súng — mỗi súng có tỉ lệ trúng khác nhau tuỳ khoảng cách",
        member="Người bị bắn (bị trừ Sinh Mệnh Tuần NẾU trúng)",
        damage="Tổng lượng sát thương NẾU trúng (số điểm Sinh Mệnh Tuần bị trừ)",
    )
    @app_commands.choices(
        gun_type=[app_commands.Choice(name=display, value=key) for key, display in GUN_TYPES.items()],
        distance=[app_commands.Choice(name=display, value=key) for key, display in DISTANCE_TYPES.items()],
    )
    async def hardcore_hp_shoot(
        self, ctx: commands.Context, shooter_name: str, gun_type: str, distance: str,
        member: discord.Member, damage: int,
    ):
        await ctx.defer()
        if damage <= 0:
            return await ctx.send("❌ `damage` phải lớn hơn 0!", ephemeral=True)

        gun_key = _resolve_key(gun_type, GUN_TYPES)
        if gun_key is None:
            valid_list = "\n".join(f"　• `{key}` — {display}" for key, display in GUN_TYPES.items())
            return await ctx.send(
                f"❌ Loại súng không hợp lệ! Chọn 1 trong danh sách sau:\n{valid_list}",
                ephemeral=True,
            )
        gun_display = GUN_TYPES[gun_key]

        distance_key = _resolve_key(distance, DISTANCE_TYPES)
        if distance_key is None:
            valid_list = "\n".join(f"　• `{key}` — {display}" for key, display in DISTANCE_TYPES.items())
            return await ctx.send(
                f"❌ Khoảng cách không hợp lệ! Chọn 1 trong danh sách sau:\n{valid_list}",
                ephemeral=True,
            )
        distance_display = DISTANCE_TYPES[distance_key]

        hit_chance = gun_hit_chance(gun_key, distance_key)
        is_hit = random.random() < hit_chance
        percent = round(hit_chance * 100)

        if not is_hit:
            # TRƯỢT — không trừ HP gì cả, chỉ hiện embed báo trượt kèm tỉ lệ trúng đã roll
            # để Admin/người xem biết vì sao trượt (không phải bug).
            current_hp = get_hardcore_hp(self.bot, member.id)
            embed = discord.Embed(
                title="💨 Trượt Phát Bắn",
                description=(
                    f"**{shooter_name}** nhắm bắn **{member.display_name}** bằng **{gun_display}** "
                    f"ở cự ly **{distance_display}** nhưng **TRƯỢT** (tỉ lệ trúng chỉ **{percent}%** ở cự ly này)."
                ),
                color=0x95A5A6,
            )
            embed.add_field(
                name="☠️ Sinh Mệnh Tuần",
                value=f"`{current_hp}/{HARDCORE_MAX_HP}` (không đổi)",
                inline=False,
            )
            embed.set_footer(text="💡 Vui lòng dùng /med_status để kiểm tra lại chính xác Sinh Mệnh Tuần.")
            return await ctx.send(embed=embed)

        before = get_hardcore_hp(self.bot, member.id)
        after = admin_remove_hardcore_hp(self.bot, member.id, damage)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await sync_dead_role_for_member(self.bot, member)
        await announce_hardcore_death(
            self.bot, member,
            f"Bị **{shooter_name}** bắn bằng **{gun_display}** (cự ly {distance_display}).",
            before, after,
        )

        # Chỉ tính là "chết ngay từ đầu, không kịp giãy" (headshot) khi phát bắn NÀY đưa
        # thẳng từ ĐẦY Sinh Mệnh Tuần (before == HARDCORE_MAX_HP) về 0 trong DUY NHẤT 1
        # lệnh — mọi trường hợp về 0 khác (đã bị trừ dở trước đó, tức "cấu máu từ từ") đều
        # tính là "bắn chết" thường, KHÔNG phải headshot.
        if after <= 0:
            if before >= HARDCORE_MAX_HP:
                title = "☠️ TỬ VONG — Trúng Đầu"
                description = (
                    f"**{shooter_name}** đã bắn viên đạn găm thẳng vào đầu **{member.display_name}** "
                    f"bằng **{gun_display}** (cự ly {distance_display}). **{member.display_name}** đã tử vong."
                )
            else:
                title = "☠️ TỬ VONG"
                description = (
                    f"**{shooter_name}** đã bắn chết **{member.display_name}** bằng **{gun_display}** "
                    f"(cự ly {distance_display})."
                )
            color = 0x992D22
        else:
            title = "🔫 Trúng Đạn"
            description = (
                f"**{member.display_name}** bị **{shooter_name}** bắn **{damage}** phát từ **{gun_display}** "
                f"ở cự ly {distance_display}."
            )
            color = 0xE67E22

        embed = discord.Embed(title=title, description=description, color=color)
        embed.add_field(
            name="🎯 Tỉ Lệ Trúng",
            value=f"`{percent}%` ở cự ly **{distance_display}** — đã TRÚNG.",
            inline=False,
        )
        embed.add_field(
            name="☠️ Sinh Mệnh Tuần",
            value=f"`{before}/{HARDCORE_MAX_HP}` → `{after}/{HARDCORE_MAX_HP}`",
            inline=False,
        )
        embed.set_footer(text="💡 Vui lòng dùng /med_status để kiểm tra lại chính xác Sinh Mệnh Tuần.")
        await ctx.send(embed=embed)

    @commands.command(
        name="hardcore_hp_bandage",
        help="[ADMIN] Cộng HP kiểu roleplay 'băng bó vết thương' — tự nhập người băng bó, lượng hồi.",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(
        bandager_name="Tên người/thực thể thực hiện băng bó (chỉ để hiển thị, KHÔNG cần là thành viên Discord thật)",
        member="Người được băng bó (được cộng Sinh Mệnh Tuần)",
        amount="Lượng Sinh Mệnh Tuần được hồi lại",
    )
    async def hardcore_hp_bandage(
        self, ctx: commands.Context, bandager_name: str, member: discord.Member, amount: int,
    ):
        await ctx.defer()
        if amount <= 0:
            return await ctx.send("❌ `amount` phải lớn hơn 0!", ephemeral=True)

        before = get_hardcore_hp(self.bot, member.id)
        after = admin_add_hardcore_hp(self.bot, member.id, amount)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await sync_dead_role_for_member(self.bot, member)

        embed = discord.Embed(
            title="🩹 Băng Bó Vết Thương",
            description=(
                f"**{member.display_name}** đã được **{bandager_name}** băng bó vết thương "
                f"và hồi lại **{amount}** Sinh Mệnh Tuần."
            ),
            color=0x2ECC71,
        )
        embed.add_field(
            name="☠️ Sinh Mệnh Tuần",
            value=f"`{before}/{HARDCORE_MAX_HP}` → `{after}/{HARDCORE_MAX_HP}`",
            inline=False,
        )
        if before <= 0 and after > 0:
            embed.add_field(
                name="✅ Đã Hết Khoá",
                value=f"{member.display_name} dùng lệnh & tham gia Dungeon lại bình thường.",
                inline=False,
            )
        embed.set_footer(text="💡 Vui lòng dùng /med_status để kiểm tra lại chính xác Sinh Mệnh Tuần.")
        await ctx.send(embed=embed)

    @commands.command(
        name="hardcore_hp_revive",
        help="[ADMIN] Hồi sinh — đưa Sinh Mệnh Tuần của 1 người về ĐẦY ngay lập tức.",
    )
    @commands.has_permissions(administrator=True)
    @app_commands.describe(member="Người được hồi sinh (đưa Sinh Mệnh Tuần về đầy ngay lập tức)")
    async def hardcore_hp_revive(self, ctx: commands.Context, member: discord.Member):
        await ctx.defer()
        before = get_hardcore_hp(self.bot, member.id)
        was_dead = before <= 0
        after = admin_revive_hardcore_hp(self.bot, member.id)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await sync_dead_role_for_member(self.bot, member)

        embed = discord.Embed(
            title="✨ [ADMIN] Hồi Sinh",
            description=(
                f"**{member.display_name}** đã được hồi sinh — Sinh Mệnh Tuần trở về **ĐẦY**.\n"
                f"`{before}/{HARDCORE_MAX_HP}` → `{after}/{HARDCORE_MAX_HP}`"
            ),
            color=0x2ECC71,
        )
        if was_dead:
            embed.add_field(
                name="✅ Đã Hết Khoá",
                value=(
                    f"{member.display_name} dùng lệnh & tham gia Dungeon lại bình thường. "
                    f"Nếu server có gán role Đã Chết (config.DEAD_ROLE_ID), role đó và role "
                    f"cũ đã được gỡ/trả lại NGAY LẬP TỨC."
                ),
                inline=False,
            )
        embed.set_footer(text="💡 Vui lòng dùng /med_status để kiểm tra lại chính xác Sinh Mệnh Tuần.")
        await ctx.send(embed=embed)

    @commands.command(name="setfloor", help="[ADMIN] Dịch chuyển hầm ngục")
    @commands.has_permissions(administrator=True)
    async def setfloor(self, ctx: commands.Context, floor: int):
        if floor < 1: return await ctx.send("❌ Tầng >= 1!", ephemeral=True)
        if ctx.channel.id not in self.bot.active_dungeons: return await ctx.send("❌ Không có tổ đội!", ephemeral=True)
        
        run = self.bot.active_dungeons[ctx.channel.id]
        run.floor = floor
        run.turn = 1
        run.exit_votes.clear()
        run._spawn_enemies()
        run.generate_ai_actions()
        for p in run.players.values(): p["action"] = None

        embed_floor = discord.Embed(title="🛠️ [ADMIN OVERRIDE] Dịch Chuyển", description=f"Nhảy đến **Tầng {floor}**.", color=0xE67E22)
        embed_floor.set_image(url=get_floor_image(run.floor))
        
        enemy_embeds = create_enemy_embeds(run)
        all_embeds = [embed_floor] + enemy_embeds
        target_view = build_boss_target_view(run)
        for i in range(0, len(all_embeds), 10):
            is_last = i + 10 >= len(all_embeds)
            if is_last and target_view is not None:
                await ctx.send(embeds=all_embeds[i:i + 10], view=target_view)
            else:
                await ctx.send(embeds=all_embeds[i:i+10])

    # =================================================================
    # 🎒 KHO ĐỒ CỔ VẬT — /inventory (xem) + /use_item (dùng) — xem core/inventory.py
    # =================================================================
    @commands.hybrid_command(
        name="dungeon_gifts",
        description="Xem các E.G.O Gift cả tổ đội đang sở hữu trong lượt Dungeon hiện tại.",
    )
    async def dungeon_gifts(self, ctx: commands.Context):
        run = self.bot.active_dungeons.get(ctx.channel.id)
        if run is None:
            return await ctx.send("❌ Kênh này hiện không có Dungeon nào đang diễn ra!", ephemeral=True)

        # `team_gifts` được core/dungeon_gift_engine.py::give_random_gift() tự tạo lười
        # (setattr trên run) khi Gift ĐẦU TIÊN được cấp — getattr(..., []) an toàn cho
        # cả trường hợp trận chưa từng roll trúng Gift nào.
        gift_keys: list[str] = getattr(run, "team_gifts", [])

        embed = discord.Embed(title=f"🎁 E.G.O Gift Của Tổ Đội — 💰 {getattr(run, 'cost', 0)} Cost", color=0xF1C40F)

        bottles = " · ".join(f"{dungeon_gift_engine.bottle_name(r)} ×{n}" for r, n in getattr(run, "bottles", {}).items() if n)
        if bottles:
            embed.add_field(name="Kho Chai (bán / fusion ở Shop)", value=bottles, inline=False)

        if not gift_keys:
            embed.description = (
                "Tổ đội **chưa nhận được** E.G.O Gift nào trong lượt Dungeon này.\n"
                "Qua mỗi Tầng được chọn 1 trong 3 Gift; Gift cũng rơi từ 1 số Room Sự Kiện nhất định (VD *Bàn Thờ "
                "Cầu Nguyện Bỏ Hoang*, *Rương Khoá Kép*, *Hộp Tiếp Tế Còn Sót Lại Từ Đợt "
                "Tràn Trước*...). Cũng mua được ở Shop trước mỗi Tầng Boss."
            )
        else:
            rarity_order = {"common": 0, "rare": 1, "epic": 2, "legendary": 3}

            def _sort_key(key: str):
                data = DUNGEON_GIFTS.get(key)
                return (rarity_order.get(data["rarity"], 99) if data else 99, key)

            lines = []
            for key in sorted(gift_keys, key=_sort_key):
                data = DUNGEON_GIFTS.get(key)
                if data is None:
                    lines.append(f"❓ `{key}` — _(Gift đã ngừng hỗ trợ)_")
                    continue
                rarity_emoji = GIFT_RARITY_EMOJI.get(data["rarity"], "⚪")
                lines.append(f"{rarity_emoji} **{dungeon_gift_engine.gift_title(run, key)}** · Bậc {TIER_ROMAN[data['rarity']]}\n　_{dungeon_gift_engine.gift_desc(run, key)}_")
            embed.description = "\n\n".join(lines)
            if len(embed.description) > 4000:
                embed.description = "\n".join(l.split("\n")[0] for l in lines)[:4000]

        embed.set_footer(
            text="Gift áp dụng TỰ ĐỘNG mỗi lượt, cả team dùng chung — không có lệnh nào "
                 "để 'dùng' Gift, chỉ xem được ở đây."
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="inventory",
        description="Xem Kho Đồ Cổ Vật hiện có (nhặt được từ Room Sự Kiện Dungeon).",
    )
    @app_commands.describe(member="[Tuỳ chọn] Xem Kho Đồ của người khác (chỉ để xem, không thao tác được gì)")
    async def inventory(self, ctx: commands.Context, member: discord.Member = None):
        target = member or ctx.author
        items = inv.get_artifact_inventory(self.bot, target.id)

        embed = discord.Embed(
            title=f"🎒 Kho Đồ Cổ Vật — {target.display_name}",
            color=0x9B59B6,
        )
        if not items:
            embed.description = (
                "Kho đồ hiện đang **trống**. Khám phá các Room Sự Kiện trong Dungeon "
                "(VD *Hầm Trú Ẩn Của Người Sống Sót*, *Quý Cô Maria*, *Rương Khoá Kép*) "
                "để nhặt Cổ Vật.\n"
                "*(Món ăn/uống Quán Xá không hiện ở đây — dùng `/tui_do_an` để xem.)*"
            )
        else:
            # Sắp theo Tier (common -> rare -> legendary) cho dễ nhìn, item lạ (đã bị
            # xoá khỏi DUNGEON_ARTIFACTS) rơi xuống cuối.
            tier_order = {"common": 0, "rare": 1, "legendary": 2}

            def _sort_key(kv):
                key, _qty = kv
                data = DUNGEON_ARTIFACTS.get(key)
                return (tier_order.get(data["tier"], 99) if data else 99, key)

            lines = []
            for item_key, qty in sorted(items.items(), key=_sort_key):
                item = get_artifact(item_key)
                if item is None:
                    lines.append(f"❓ `{item_key}` x{qty} — _(Cổ Vật đã ngừng hỗ trợ)_")
                    continue
                tier_emoji = ARTIFACT_TIER_EMOJI.get(item["tier"], "⚪")
                lines.append(f"{tier_emoji} **{item['name']}** x{qty}\n　_{item['description']}_")
            embed.description = "\n\n".join(lines)

        embed.set_footer(
            text="Dùng /use_item <tên cổ vật> để kích hoạt — phần lớn Cổ Vật chỉ dùng được khi đang ở trong Dungeon."
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="use_item",
        description="Dùng 1 Cổ Vật trong Kho Đồ (đa số cần đang ở trong Dungeon để có tác dụng).",
    )
    @app_commands.describe(item="Tên Cổ Vật muốn dùng (VD: 'Đồng Xu Rỉ Sét' hoặc gõ 1 phần tên)")
    async def use_item(self, ctx: commands.Context, *, item: str):
        query = item.strip()
        owned = inv.get_inventory(self.bot, ctx.author.id)

        # Khớp trực tiếp theo item_key (Slash gõ đúng key nếu copy từ /inventory) TRƯỚC,
        # rồi mới rơi về khớp gần đúng theo TÊN HIỂN THỊ (không phân biệt hoa/thường,
        # bỏ qua emoji) — vì đa số người dùng sẽ gõ tay tên tiếng Việt, không phải key
        # kỹ thuật (VD gõ "đồng xu" thay vì "rusty_coin").
        item_key = query if query in owned else None
        if item_key is None:
            query_lower = query.lower()
            candidates = []
            for key in owned:
                data = get_artifact(key)
                name_lower = (data["name"] if data else key).lower()
                if query_lower in name_lower:
                    candidates.append(key)
            if len(candidates) == 1:
                item_key = candidates[0]
            elif len(candidates) > 1:
                names = ", ".join(f"**{get_artifact(k)['name']}**" for k in candidates)
                return await ctx.send(
                    f"❌ Có nhiều Cổ Vật khớp với `{query}`: {names}. Gõ tên đầy đủ hơn để chọn chính xác.",
                    ephemeral=True,
                )
            else:
                item_key = query  # không khớp gì -> để core.inventory.use_item() tự báo lỗi rõ ràng

        player = None
        run = self.bot.active_dungeons.get(ctx.channel.id)
        if run is not None and ctx.author.id in run.players:
            player = run.players[ctx.author.id]

        result = inv.use_item(self.bot, ctx.author.id, item_key, player)
        if result["success"]:
            try:
                save_state(self.bot)
            except Exception:
                pass

        embed = discord.Embed(
            title="🎒 Đã Dùng Cổ Vật" if result["success"] else "❌ Không Thể Dùng",
            description=result["text"],
            color=0x2ECC71 if result["success"] else 0x992D22,
        )
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(DungeonCog(bot))