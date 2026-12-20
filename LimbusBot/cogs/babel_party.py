"""cogs/babel_party.py

Lệnh TỔ ĐỘI + VÀO/RA "Đại Mê Cung Babel — Tháp Thiên Đường Zenith" — `/babel_enter`,
`/babel_leave`, `/babel_status`, `/babel_target`. CỐ Ý KHÔNG có lệnh
attack/kynang/move/block/evade/focus riêng ở đây — theo đúng yêu cầu người dùng, 4
lệnh chiến đấu ĐÃ có sẵn ở Đấu Ma Pháp PvP (`!atk`, `!move`, `!duel_block`,
`!duel_evade`, `!duel_focus`, `/kynang` — cogs/personal_skills.py) sẽ được TÁI SỬ DỤNG
cho PvE Babel Tower luôn, không đẻ thêm 1 bộ lệnh trùng.

⚠️ `!atk`/`!move`/`/kynang` (cogs/personal_skills.py) KHÔNG nằm trong phạm vi sửa của
bản cập nhật này (file đó không có trong bộ mã đang thao tác) — hàng rào "chỉ đúng tổ
đội mới thao tác được trong Post của họ" ở BẢN NÀY chỉ chắc chắn phủ đúng 4 lệnh của
chính Cog này (`/babel_enter`, `/babel_leave`, `/babel_status`, `/babel_target`) + nút
"⬆️ Vào Tầng Tiếp Theo". Nếu `cogs/personal_skills.py` có patch riêng cho BabelRun như
mô tả ở các bản trước, cần TỰ kiểm tra thêm 1 dòng chặn tương tự
`_is_party_member()` bên dưới ở đúng chỗ đó — KHÔNG giả định nó đã tự động an toàn.

Tách RIÊNG file, KHÔNG đụng cogs/dungeon.py (hệ Id) hay cogs/personal_skills.py (Đấu Ma
Pháp) hiện có — load độc lập qua main.py::setup_hook() (thêm "cogs.babel_party" vào
danh sách cog nạp), theo ĐÚNG quy ước cogs/lcorp_hr.py, cogs/heal_all.py.

Registry `bot.active_babel_runs: dict[channel_id, BabelRun]` — 1 lượt leo/Post, giống
HỆT quy ước `bot.active_dungeons` của cogs/dungeon.py (core/dungeon_battle.py) — CHỈ
khác ở chỗ `channel_id` giờ là ID của 1 Forum Post (Thread) do CHÍNH bot tạo riêng cho
từng tổ đội/tầng, KHÔNG còn là 1 kênh text cố định dùng chung cho mọi tổ đội.

===================================================================
🗼 KIẾN TRÚC "MỖI TẦNG 1 FORUM POST" (thay hẳn "1 kênh chân tháp cố định" bản cũ):
===================================================================
    1. 🚪 SẢNH CHÍNH (`config.BABEL_HALL_ID`) — 1 Post lore/tụ họp Admin tự tay tạo
       SẴN trong kênh Forum "🗡️ Tháp-Zenith-Đại-Mê-Cung-Babel" (KHÔNG phải do bot tạo,
       giữ nguyên Post Guidelines). `/babel_enter` giờ CHỈ chạy được khi gõ TỪ ĐÚNG
       Post này — 1 Forum Post không có toạ độ x/y/z để đi bộ tới nên KHÔNG thể tự nó
       thay thế y hệt "đi bộ qua Cổng bằng `!move`" bản cũ.
       ⚠️ CẢ 2 ĐIỀU KIỆN ĐỀU BẮT BUỘC (không phải chỉ 1 trong 2): ngoài việc gõ lệnh TỪ
       ĐÚNG Post Sảnh Chính, người gọi lệnh còn phải ĐÃ tự đi bộ tới bản đồ
       "chan_thap_zenith" bằng `!move` (cogs/personal_skills.py) TỪ TRƯỚC — trạng thái
       vị trí (`bot.personal_field_positions`) persist qua restart/đổi kênh, nên KHÔNG
       cần đang đứng trong kênh Chân Tháp Zenith NGAY LÚC gõ `/babel_enter`, chỉ cần đã
       từng đi tới đó và chưa rời khỏi bản đồ đó (channel_key vẫn = "chan_thap_zenith").
       Xem `_check_chan_thap_zenith()` bên dưới.
    2. 🧵 POST TẦNG — mỗi khi 1 tổ đội `/babel_enter` (từ Sảnh Chính) hoặc bấm nút
       "⬆️ Vào Tầng Tiếp Theo" (sau khi vừa dọn sạch 1 tầng), bot TỰ TẠO 1 Post MỚI
       trong kênh Forum CHA (`config.BABEL_FORUM_CHANNEL_ID`), tiêu đề kèm tên tổ đội
       (VD "🗼 Tầng 5 — Aiden, Ly") — "tạo khi cần", KHÔNG tạo sẵn hàng loạt Post cho
       1000 tầng. Post CŨ của tầng vừa dọn xong tự bị khoá (archive) ngay khi tổ đội
       rời đi/bấm tiếp tục, không bỏ hoang. 🆕 NGOẠI LỆ — Post của 1 tầng KHÔI PHỤC
       (VD Tầng 50 dùng Đồng Hồ Quả Quýt Thỏ Trắng) bị XOÁ HẲN thay vì archive khi dọn
       xong, KHÔNG giữ lại: đây là Post "đánh lại", không mang giá trị lịch sử tiến
       trình như Post thường, dùng đi dùng lại Item Khôi Phục nhiều lần mà cứ archive
       thì Forum chất đống hàng chục Post "🚧 Tầng 50" giống hệt nhau ở mục Older Posts
       — coi như spam. Xem `_ContinueFloorView`/`_start_floor(delete_instead_of_archive=...)`.
    3. 👁️ CÔNG KHAI NHƯNG CHỈ TỔ ĐỘI THAO TÁC ĐƯỢC — Forum Post là Public Thread
       (giới hạn nền tảng Discord: Forum Channel KHÔNG hỗ trợ Private Thread), nên AI
       trong server cũng THẤY được Post/tiêu đề, nhưng `_is_party_member()` bên dưới
       chặn ngay trong lệnh: chỉ ĐÚNG thành viên `run.players` của Post đó mới gõ được
       `/babel_status`/`/babel_target`/`/babel_leave`/bấm nút tiếp tục — người ngoài
       xem được, không thao tác được.

Thiếu cấu hình (`BABEL_HALL_ID`/`BABEL_FORUM_CHANNEL_ID` = 0, hoặc kênh không phải
Forum Channel thật) -> `/babel_enter` báo lỗi cấu hình rõ ràng, KHÔNG âm thầm rơi về
hành vi "kênh cố định" cũ.

🗡️ BOSS REAL-TIME (Alice, Tầng 50 Vùng I — core/babel_boss_alice.py +
core/babel_realtime_boss.py) — Cog này chỉ lo 2 việc: (1) `_start_floor()` tự phát
hiện mob "is_realtime_boss" ngay khi Post Tầng vừa tạo xong (channel_id chỉ có SAU
lúc đó) và gọi `babel_realtime_boss.start_encounter()`; (2) huỷ Task nền qua
`stop_encounter()` ở CẢ 2 nơi 1 `run` bị xoá khỏi `bot.active_babel_runs` (tầng dọn
sạch, tổ đội rời hết). `/babel_target` cũng gọi `register_player_action()` (chọn mục
tiêu tính là 1 hành động). ⚠️ CÁC LỆNH COMBAT THẬT (`!move`/`!atk`/`/kynang`...) nằm ở
cogs/personal_skills.py (KHÔNG có trong phạm vi sửa của bản cập nhật này, xem cảnh báo
đầu file) — CD Vorpal Blade ("sau 10 hành động") CHỈ đúng thật nếu file đó cũng tự gọi
`babel_realtime_boss.register_player_action(bot, channel_id)` ở mọi lệnh hành động,
và gọi `babel_realtime_boss.apply_stun()` khi có CC thật (VD Đóng Băng) — 2 việc đó
CHƯA được xác nhận đã làm, cần tự kiểm tra thêm ở file đó.

⚠️ Thiếu `FIELD_CHANNEL_CHAN_THAP_ZENITH_ID` (0/trống) -> điều kiện "đã đi bộ tới Chân
Tháp Zenith" KHÔNG BAO GIỜ thoả được (không ai có channel_key này trong
`bot.personal_field_positions` nếu Admin chưa cấu hình kênh cho bản đồ đó) —
`_check_chan_thap_zenith()` tự báo rõ luôn thiếu cấu hình gì, KHÔNG chỉ báo chung
chung "bạn chưa đi bộ tới".
"""
import re

import discord
from discord.ext import commands
from discord import app_commands

import config
from config import COLOR_EQUIP, COLOR_CHALLENGE, COLOR_RESULT
from core import babel_tower
from core import personal_skill_duel as duel   # 🌊 clear_counter(): dọn thế phản Thủy Thần khi rời/dọn xong tầng.
from core import guild_supplies as gs
from core import babel_realtime_boss
from core import economy
from core import user_level
from core import monster_materials
from core import babel_boss_alice
from core import babel_boss_briar_rose  # 🆕 đăng ký BRIAR_ROSE_GEAR_DROPS vào BOSS_GEAR_DROP_TABLES.
from core import equipment as eq
import random
from core import weapon_skills as wskill
from core import guild_quests as gq
from core.storage import save_state
from data.babel_floors import (
    get_region_for_floor, is_final_boss_floor, is_region_boss_floor,
    is_floor_guardian_floor, is_mid_boss_floor,
)
from data.monster_materials import material_display_name
from data.weapons import get_weapon, items_for_class_tier
from data.armor import get_armor, armor_keys_by_tier  # 🆕 kind="armor" trong _roll_boss_gear_drops().
from data.accessories import (  # 🆕 kind="accessory" trong _roll_boss_gear_drops().
    get_accessory, accessories_by_archetype, ACCESSORY_ARCHETYPES,
    SHIELDS, get_shield,
)
from core.field_position import describe_position, describe_distance, distance_3d
from core.field_map_render import render_field_map
from core.ui_helpers import hp_bar, add_field_chunked


def _is_boss_floor(floor: int) -> bool:
    """True nếu `floor` là mid-boss/Boss Giữ Tầng/Boss Vùng/Boss Cuối — gộp cả 4 mốc
    "1 quái mạnh duy nhất" của core/babel_tower.py thành 1 bool DUY NHẤT, dùng để tra
    đúng nhánh "boss" trong data/monster_materials.py::BABEL_TOWER_DROP_TABLE (xem
    core/monster_materials.py::roll_babel_material_drop())."""
    return (
        is_final_boss_floor(floor) or is_region_boss_floor(floor)
        or is_floor_guardian_floor(floor) or is_mid_boss_floor(floor)
    )


def _roll_floor_clear_materials(floor: int, member_ids: list[int]) -> dict[int, tuple[str, int]]:
    """Roll rơi nguyên liệu ĐỘC LẬP cho TỪNG người trong `member_ids` (không phải 1
    roll chung cho cả team) — trả về dict[user_id, (material_key, count)], CHỈ chứa
    những người THẬT SỰ trúng (bỏ qua None). Rỗng nếu `floor` không thuộc Vùng nào
    (data lỗi, không nên xảy ra) hoặc không ai trúng lượt này."""
    region = get_region_for_floor(floor)
    if region is None:
        return {}
    boss_floor = _is_boss_floor(floor)
    drops: dict[int, tuple[str, int]] = {}
    for uid in member_ids:
        result = monster_materials.roll_babel_material_drop(region["key"], boss_floor)
        if result is not None:
            drops[uid] = result
    return drops

# ---------------------------------------------------------------
# 🗡️🛡️💍 DROP TRANG BỊ CAO CẤP THEO BOSS — Tinh Anh/Huyền Thoại không bán ở shop trang bị
# nên chỉ có thể có từ drop. Bảng tỉ lệ khai báo theo TẦNG (mid-boss Alice: floor 50, data ở
# core/babel_boss_alice.py::ALICE_GEAR_DROPS — CHỈ Vũ Khí; mid-boss Briar Rose: floor 100,
# data ở core/babel_boss_briar_rose.py::BRIAR_ROSE_GEAR_DROPS — Giáp + Phụ Kiện + Khiên). Muốn thêm
# boss khác: thêm 1 dòng vào dict dưới với list dòng cùng định dạng
# {"kind"?, "class_key"/"tier", "chance", "items"?}.
#   - "kind": "weapon" (MẶC ĐỊNH nếu bỏ trống, giữ nguyên hành vi cũ của bảng Alice) /
#     "armor" / "accessory" / "shield" — quyết định tra đúng database bên trong
#     _roll_boss_gear_drops().
#   - weapon: cần "class_key" + "tier" (hoặc "items" khai tay).
#   - armor: cần "tier" (armor không có khái niệm "trường phái", xem docstring
#     data/armor.py) — hoặc "items" khai tay.
#   - accessory: cần "tier" — pool MẶC ĐỊNH gộp TOÀN BỘ archetype phụ kiện đúng tier đó
#     (accessories_by_archetype() từng archetype trong ACCESSORY_ARCHETYPES), hoặc
#     "items" khai tay nếu muốn giới hạn 1 archetype cụ thể.
#   - shield: cần "tier" — pool MẶC ĐỊNH gồm toàn bộ khiên trong SHIELDS đúng tier đó,
#     hoặc "items" khai tay.
# ---------------------------------------------------------------
BOSS_GEAR_DROP_TABLES: dict[int, list[dict]] = {
    babel_boss_alice.ALICE_FLOOR: babel_boss_alice.ALICE_GEAR_DROPS,
    babel_boss_briar_rose.BOSS_FLOOR: babel_boss_briar_rose.BRIAR_ROSE_GEAR_DROPS,
}


def _gear_pool_for_entry(entry: dict) -> list[str]:
    """Trả về pool item_key HỢP LỆ (đã lọc tồn tại thật trong đúng database) cho 1 dòng
    của BOSS_GEAR_DROP_TABLES, theo `entry.get("kind", "weapon")`. Bỏ qua (trả []) nếu
    khai sai class/tier/archetype hoặc item_key không tồn tại — KHÔNG raise lỗi, để 1
    dòng khai sai không sập cả bảng của boss đó."""
    kind = entry.get("kind", "weapon")
    if kind == "weapon":
        pool = list(entry.get("items") or items_for_class_tier(entry["class_key"], entry["tier"]))
        return [k for k in pool if get_weapon(k) is not None]
    if kind == "armor":
        pool = list(entry.get("items") or armor_keys_by_tier(entry["tier"]))
        return [k for k in pool if get_armor(k) is not None]
    if kind == "accessory":
        if entry.get("items"):
            pool = list(entry["items"])
        else:
            pool = [
                k
                for archetype in ACCESSORY_ARCHETYPES
                for k in accessories_by_archetype(archetype, entry["tier"])
            ]
        return [k for k in pool if get_accessory(k) is not None]
    if kind == "shield":
        pool = list(entry.get("items") or [
            key for key, shield in SHIELDS.items()
            if shield.get("tier") == entry["tier"]
        ])
        return [key for key in pool if get_shield(key) is not None]
    return []  # kind lạ — bỏ qua an toàn, không rơi gì từ dòng này.


def _roll_boss_gear_drops(floor: int, member_ids: list[int],
                          rng: "random.Random | None" = None) -> dict[int, list[str]]:
    """Roll ĐỘC LẬP cho TỪNG người trong `member_ids` — mỗi dòng của bảng tầng đó roll riêng,
    trúng thì rơi 1 món ngẫu nhiên đều trong pool (Vũ Khí/Giáp/Phụ Kiện/Khiên tuỳ "kind", xem
    _gear_pool_for_entry()). Trả dict[user_id, [item_key, ...]] CHỈ gồm người trúng ít nhất
    1 món. Rỗng nếu tầng không có bảng. Bỏ qua (không lỗi) dòng khai sai class/tier/archetype
    hoặc item_key không tồn tại."""
    table = BOSS_GEAR_DROP_TABLES.get(floor)
    if not table:
        return {}
    r = rng or random
    pools: list[tuple[float, list[str]]] = []
    for entry in table:
        pool = _gear_pool_for_entry(entry)
        if pool and entry["chance"] > 0:
            pools.append((entry["chance"], pool))
    drops: dict[int, list[str]] = {}
    for uid in member_ids:
        won = [r.choice(pool) for chance, pool in pools if r.random() < chance]
        if won:
            drops[uid] = won
    return drops


# Tiêu đề Forum Post giới hạn 100 ký tự (giới hạn cứng của Discord Forum thread name)
# — tên tổ đội dài/nhiều người sẽ bị cắt bớt, xem _floor_post_title().
FORUM_TITLE_MAX_LEN = 100

# BABEL_MAP_SIZE (core/babel_tower.py) = 24 ô/cạnh — lớn hơn hẳn khổ bản đồ Đấu Ma
# Pháp thường mà core/field_map_render.py vốn được viết cho. Giữ nguyên CELL_SIZE mặc
# định (44px) sẽ ra ảnh ~1100x1130px — nặng và vượt khổ hiển thị đẹp mặc định của
# Discord embed một cách không cần thiết. 30px/ô cho ra ảnh ~768x800px, vẫn đủ rõ để
# đọc số quái/chấm người chơi (xem render_field_map()::cell_size, MỚI).
BABEL_MAP_CELL_SIZE = 30


def _movement_label(movement: str) -> str:
    return {
        babel_tower.MOVEMENT_MELEE: "⚔️ Cận chiến",
        babel_tower.MOVEMENT_FLYING: "🦅 Bay",
        babel_tower.MOVEMENT_RANGED: "🏹 Tầm xa",
    }.get(movement, movement)


def _mob_field_pos(mob: dict) -> dict:
    return {"x": mob["x"], "y": mob["y"], "z": mob["z"]}


def _pick_thumbnail_mob(run: "babel_tower.BabelRun", preferred_target: dict | None = None) -> dict | None:
    """Chọn 1 quái CÒN SỐNG có "image_url" thật để làm `embed.set_thumbnail()` — dùng
    CHUNG cho cả `_build_status_embed()` (/babel_status) LẪN `/babel_enter` (trước đây
    CHỈ /babel_status có logic này, xem TODO cuối file trước bản sửa này).

    Ưu tiên: Boss trước (đáng chú ý nhất) -> `preferred_target` nếu có truyền vào
    (VD quái người xem đang `/babel_target` — /babel_enter KHÔNG có khái niệm này
    lúc vừa vào tầng nên tự nhiên bỏ qua, truyền None là đủ) -> quái CÒN SỐNG đầu
    tiên theo thứ tự `run.mobs`. Trả None nếu KHÔNG quái nào có "image_url" (hiện
    trạng THẬT của mọi mob trong data/babel_floors.py cho tới khi bạn tự bổ sung)."""
    alive_ids = run.alive_mob_ids()
    thumb_mob = next((m for mid in alive_ids if (m := run.mobs[mid])["is_boss"] and m.get("image_url")), None)
    if thumb_mob is None and preferred_target is not None and preferred_target.get("image_url"):
        thumb_mob = preferred_target
    if thumb_mob is None:
        thumb_mob = next((m for mid in alive_ids if (m := run.mobs[mid]).get("image_url")), None)
    return thumb_mob


def _build_status_embed(bot, run: "babel_tower.BabelRun", viewer: discord.abc.User) -> discord.Embed:
    embed = discord.Embed(
        title=run.chan_map.display_name,
        description=(
            f"👥 Tổ đội: {', '.join(info['name'] for info in run.players.values())}\n"
            f"📍 Vị trí của bạn: {describe_position(run.players_field.get(viewer.id, {}), run.chan_map)}"
            if viewer.id in run.players_field else
            f"👥 Tổ đội: {', '.join(info['name'] for info in run.players.values())}"
        ),
        color=COLOR_CHALLENGE,
    )

    alive_ids = run.alive_mob_ids()
    if not alive_ids:
        embed.add_field(
            name="✅ Tầng đã dọn sạch",
            value="Toàn bộ quái đã gục — dùng `/babel_enter` để lên tầng tiếp theo.",
            inline=False,
        )
        return embed

    viewer_fs = run.players_field.get(viewer.id)
    lines = []
    for idx, mob_id in enumerate(sorted(run.mobs.keys(), key=lambda k: int(k[1:])), start=1):
        mob = run.mobs[mob_id]
        if not babel_tower.is_mob_alive(mob):
            lines.append(f"~~`{mob_id}` {mob['name']}~~ — 💀 Đã gục")
            continue
        dist_text = ""
        if viewer_fs is not None:
            d = distance_3d(_mob_field_pos(mob), viewer_fs)
            # Tầm với THẬT của người xem (vũ khí/Skill) — trước đây luôn max(1, 11).
            in_range = "🟢 TRONG TẦM" if d <= wskill.user_attack_reach(bot, viewer) else ""
            dist_text = f" — {round(d, 1)} bước {in_range}".rstrip()
        boss_tag = " 👑BOSS" if mob["is_boss"] else ""
        lines.append(
            f"`{mob_id}` **{mob['name']}**{boss_tag} ({_movement_label(mob['movement'])}, "
            f"Lv~{mob['power_level']}) — {hp_bar(mob['hp'], mob['max_hp'])}{dist_text}"
        )
    add_field_chunked(embed, "🧟 Quái còn sống", "\n".join(lines))

    target = babel_tower.get_player_target_mob(run, viewer.id)

    # 🖼️ Thumbnail — xem docstring _pick_thumbnail_mob(). Rỗng/None -> KHÔNG gọi
    # set_thumbnail(), embed hiện y hệt trước khi có tính năng này (chưa mob nào có
    # "image_url" thật trong data/babel_floors.py hiện tại).
    thumb_mob = _pick_thumbnail_mob(run, preferred_target=target[1] if target else None)
    if thumb_mob is not None:
        embed.set_thumbnail(url=thumb_mob["image_url"])

    embed.add_field(
        name="🎯 Mục tiêu đang ngắm",
        value=(f"`{target[0]}` {target[1]['name']}" if target else "_(chưa chọn — dùng `/babel_target`)_"),
        inline=False,
    )
    embed.set_footer(text="⚠️ Đứng yên quá 2 phút không hành động nhắm 1 quái -> quái đó tự tiến sát bạn.")
    return embed


# =================================================================
# 🚪 SẢNH CHÍNH + 🧵 FORUM TẦNG — xem docstring đầu file mục "KIẾN TRÚC MỖI TẦNG 1
# FORUM POST". _check_babel_hall() thay _check_babel_entrance_channel()/
# _babel_entrance_channel_id() bản cũ (kênh chân tháp cố định) cho phần "gõ lệnh từ
# đâu". _check_chan_thap_zenith() (bên dưới _check_babel_hall()) là điều kiện THỨ 2,
# BẮT BUỘC SONG SONG — khôi phục lại phần "phải tự đi bộ tới Chân Tháp Zenith bằng
# !move trước" của cơ chế cũ, chỉ khác là không cần gõ /babel_enter TỪ kênh đó nữa.
# =================================================================
def _check_babel_hall(channel) -> str | None:
    """None nếu `channel` HỢP LỆ để gọi `/babel_enter` (đúng Post Sảnh Chính đã cấu
    hình qua `config.BABEL_HALL_ID`) — ngược lại trả về 1 dòng text lỗi để nơi gọi gửi
    thẳng cho người chơi.

    ⚠️ Chưa cấu hình (`BABEL_HALL_ID` = 0/trống) -> CHẶN LUÔN mọi kênh (báo rõ "Admin
    chưa cấu hình") thay vì âm thầm cho vào từ bất kỳ đâu, giữ đúng tinh thần các chỗ
    khác trong dự án (VD cogs/lcorp_hr.py)."""
    if not config.BABEL_HALL_ID:
        return (
            "❌ Chưa cấu hình **Sảnh Chính** (`BABEL_HALL_ID` đang để trống trong `.env`) "
            "— báo Admin điền ID Post Sảnh Chính (trong kênh Forum Tháp Zenith) rồi restart bot."
        )
    if getattr(channel, "id", None) != config.BABEL_HALL_ID:
        return (
            f"❌ Chỉ vào được Babel Tower từ <#{config.BABEL_HALL_ID}> (**Sảnh Chính**) — "
            "mở đúng Post đó rồi gõ `/babel_enter` lại."
        )
    return None


# Khớp ĐÚNG channel_key "chan_thap_zenith" trong data/channel_maps.py — dùng để tra
# trạng thái vị trí CỦA CHÍNH bản đồ đó trong bot.personal_field_positions bên dưới.
CHAN_THAP_ZENITH_MAP_KEY = "chan_thap_zenith"


def _check_chan_thap_zenith(bot, user: discord.abc.User, guild_id: int | None = None) -> str | None:
    """None nếu `user` HIỆN ĐANG đứng trên bản đồ "chan_thap_zenith" (đã tự đi bộ tới
    bằng `!move`, cogs/personal_skills.py, TỪ TRƯỚC) — ngược lại trả về 1 dòng text lỗi
    để nơi gọi gửi thẳng cho người chơi.

    ⚠️ KHÔNG cần `user` đang gõ lệnh TỪ kênh Chân Tháp Zenith — trạng thái vị trí
    (`bot.personal_field_positions[user_id]`) persist qua restart/đổi kênh (xem docstring
    cogs/personal_skills.py), nên chỉ cần họ ĐÃ đi bộ tới đó và CHƯA rời khỏi bản đồ đó
    (channel_key vẫn khớp) — có thể gõ `/babel_enter` từ Post Sảnh Chính ở kênh Forum
    khác hẳn, ngay cả khi hiện không có mặt trong kênh Chân Tháp Zenith.

    ⚠️ Đọc TRỰC TIẾP `bot.personal_field_positions` (KHÔNG import cogs/personal_skills.py
    — các Cog trong dự án này không import chéo nhau, giống cách core/lcorp_engage_link.py
    tránh phụ thuộc ngược vào core/dungeon_voice.py) — dùng `getattr(bot, ..., {})` để an
    toàn nếu Cog Đấu Ma Pháp chưa từng nạp/chưa ai từng `!move` lần nào (positions rỗng)."""
    positions = getattr(bot, "personal_field_positions", {})
    state = positions.get(user.id)
    if state is not None and state.get("channel_key") == CHAN_THAP_ZENITH_MAP_KEY:
        return None

    target_channel_id = 0
    if guild_id is not None:
        from core import guild_config as gcfg
        target_channel_id = gcfg.get_channel_id(bot, guild_id, "field_chan_thap_zenith")
        if not target_channel_id:
            pool = gcfg.get_duel_channel_pool(bot, guild_id, CHAN_THAP_ZENITH_MAP_KEY)
            target_channel_id = pool[0] if pool else 0
    if not target_channel_id:
        target_channel_id = config.FIELD_CHANNEL_IDS.get(CHAN_THAP_ZENITH_MAP_KEY, 0)
    if not target_channel_id:
        return (
            "❌ Chưa có kênh **Chân Tháp Zenith** nào được đăng ký cho server này — báo Admin "
            "dùng `/duel_add_channel chan_thap_zenith #kênh` để thêm."
        )
    return (
        f"❌ Bạn cần tự **đi bộ tới Chân Tháp Zenith** bằng `!move` trong "
        f"<#{target_channel_id}> trước đã, rồi quay lại Sảnh Chính gõ `/babel_enter` lại."
    )


def _floor_post_title(floor: int, party_info: list[dict]) -> str:
    """Tiêu đề Forum Post cho 1 lượt leo, VD '🗼 Tầng 5 — Aiden, Ly' — tự cắt bớt cho
    khớp giới hạn 100 ký tự của Discord (FORUM_TITLE_MAX_LEN), ưu tiên giữ số Tầng
    (luôn hiện đủ) và cắt bớt phần tên tổ đội nếu cần."""
    names = ", ".join(p["name"] for p in party_info)
    title = f"🗼 Tầng {floor} — {names}"
    if len(title) <= FORUM_TITLE_MAX_LEN:
        return title
    prefix = f"🗼 Tầng {floor} — "
    room = FORUM_TITLE_MAX_LEN - len(prefix) - 1  # chừa 1 ký tự cho dấu "…"
    return prefix + names[:max(0, room)] + "…"


async def _resolve_babel_forum(guild: discord.Guild) -> "discord.ForumChannel | None":
    """Kênh Forum CHA đã cấu hình (`config.BABEL_FORUM_CHANNEL_ID`) — None nếu chưa
    cấu hình, không tồn tại, hoặc không phải đúng loại kênh Forum thật (VD Admin lỡ
    điền nhầm ID 1 kênh text thường)."""
    if not config.BABEL_FORUM_CHANNEL_ID:
        return None
    channel = guild.get_channel(config.BABEL_FORUM_CHANNEL_ID)
    if channel is None:
        try:
            channel = await guild.fetch_channel(config.BABEL_FORUM_CHANNEL_ID)
        except discord.HTTPException:
            return None
    return channel if isinstance(channel, discord.ForumChannel) else None


class _ContinueFloorView(discord.ui.View):
    """Nút "⬆️ Vào Tầng Tiếp Theo" đính kèm embed 'Đã Dọn Sạch Tầng' — CHỈ đúng thành
    viên tổ đội vừa dọn sạch tầng (chụp lại `run.players` ngay lúc dọn xong, TRƯỚC khi
    `run` bị xoá khỏi `bot.active_babel_runs`) mới bấm được (`interaction_check()`),
    khớp đúng tinh thần "Post công khai, chỉ tổ đội thao tác được" ở docstring đầu
    file. Bấm xong tự tạo Post Tầng kế tiếp qua `BabelPartyCog._start_floor()` VÀ tự
    khoá Post cũ (`archive_thread=cleared_thread`)."""

    def __init__(self, cog: "BabelPartyCog", run: "babel_tower.BabelRun", cleared_thread: discord.Thread,
                 restored_ids: "list[int] | None" = None):
        super().__init__(timeout=600)
        self.cog = cog
        self.party_info = [{"id": uid, "name": info["name"]} for uid, info in run.players.items()]
        self.party_ids = set(run.players.keys())
        self.next_floor = run.floor + 1
        # 🆕 True nếu tầng vừa dọn là tầng KHÔI PHỤC (VD dùng Đồng Hồ Quả Quýt Thỏ
        # Trắng đánh lại Tầng 50) — dùng để XOÁ HẲN `cleared_thread` thay vì archive+
        # lock (cả ở continue_button() lẫn on_timeout() bên dưới), tránh spam Forum vì
        # Item Khôi Phục dùng lại được nhiều lần trên CÙNG 1 tầng.
        self.is_restore_completion = bool(restored_ids)
        if restored_ids:
            # 🕰️ Vừa dọn 1 tầng KHÔI PHỤC -> nút đưa về ĐÚNG tiến trình thật (VD tầng 71) thay vì
            # run.floor + 1. Tổ đội lệch tiến trình thì lấy tầng THẤP nhất trong số next_floor
            # của từng người (không ai bị đẩy vào tầng chưa mở khoá).
            self.next_floor = min(babel_tower.next_floor_to_enter(cog.bot, uid) for uid in self.party_ids)
            self.continue_button.label = f"↩️ Trở Về Tiến Trình (Tầng {self.next_floor})"
        self.cleared_thread = cleared_thread
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in self.party_ids:
            await interaction.response.send_message(
                "❌ Bạn không ở trong tổ đội vừa dọn sạch tầng này.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="⬆️ Vào Tầng Tiếp Theo", style=discord.ButtonStyle.success)
    async def continue_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.next_floor > 1000:
            return await interaction.response.send_message("🏆 Tổ đội đã lên tới tầng cao nhất (1000)!", ephemeral=True)

        await interaction.response.defer()
        button.disabled = True
        try:
            await interaction.message.edit(view=self)
        except discord.HTTPException:
            pass

        run, thread, error = await self.cog._start_floor(
            interaction.guild, self.next_floor, self.party_info, archive_thread=self.cleared_thread,
            delete_instead_of_archive=self.is_restore_completion,
        )
        if error is not None:
            return await interaction.followup.send(error, ephemeral=True)
        await interaction.followup.send(
            f"🗼 Đã mở Post riêng cho tổ đội — {thread.mention} (**Tầng {self.next_floor}**)."
        )

    async def on_timeout(self) -> None:
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass
        # 🔒 SỬA LỖ HỔNG THỨ 2: tầng đã dọn sạch (run đã bị xoá khỏi active_babel_runs
        # NGAY LÚC babel_status() phát hiện is_cleared(), TRƯỚC KHI view này được gửi)
        # nhưng KHÔNG ai bấm "⬆️ Vào Tầng Tiếp Theo" trong 600s -> Post này giờ là "Post
        # chết": không quái, không run, nút đã disable, KHÔNG còn thành viên nào thao
        # tác thêm được gì nữa ở đây. Nếu không tự khoá thì nó nằm ì mãi mãi ở mục Post
        # ACTIVE của Forum dù đúng nghĩa "clear + hết hành động" -> archive+lock để rơi
        # xuống Older Posts, khớp quy tắc: hết quái = coi như xong tầng = khoá tầng.
        # 🆕 Riêng tầng KHÔI PHỤC (is_restore_completion) -> XOÁ HẲN thay vì archive+lock,
        # cùng lý do với continue_button()/_start_floor(delete_instead_of_archive=...):
        # Post "đánh lại" không có giá trị lưu làm lịch sử, giữ lại lâu dài chỉ tổ spam
        # Forum vì Item Khôi Phục dùng lại nhiều lần trên CÙNG 1 tầng.
        try:
            if self.is_restore_completion:
                await self.cleared_thread.delete(
                    reason="Babel Tower: đã dọn sạch tầng Khôi Phục, không ai bấm tiếp trong 10 phút — xoá Post, không giữ log.",
                )
            else:
                await self.cleared_thread.edit(
                    archived=True, locked=True,
                    reason="Babel Tower: đã dọn sạch tầng, không ai chọn lên tầng tiếp theo trong 10 phút.",
                )
        except discord.HTTPException:
            pass


class BabelPartyCog(commands.Cog):
    """Cog vào/ra + tổ đội Babel Tower — /babel_enter, /babel_leave, /babel_status,
    /babel_target."""

    def __init__(self, bot):
        self.bot = bot
        if not hasattr(self.bot, "active_babel_runs"):
            # ⚠️ KHÔNG annotate thẳng trên attribute 2 cấp (self.bot.x: T = ...) —
            # Pylance báo "Type annotation not supported for this statement"
            # (reportInvalidTypeForm) vì PEP 526 chỉ cho phép annotate `name` hoặc
            # `self.attr`, KHÔNG cho `self.bot.attr`. Kiểu thật: dict[channel_id, BabelRun].
            self.bot.active_babel_runs = {}

    @commands.Cog.listener("on_ready")
    async def _resume_realtime_bosses(self):
        """🔧 Sau restart bot: run đang dở được nạp lại từ save nhưng Task boss real-time thì
        mất -> dựng lại ngay cho mọi Post còn boss sống. Idempotent (on_ready có thể bắn nhiều
        lần); nếu save chưa kịp nạp lúc này thì register_player_action() sẽ tự dựng lại ở hành
        động đầu tiên của người chơi."""
        try:
            babel_realtime_boss.resume_all_encounters(self.bot)
        except Exception:
            import traceback
            traceback.print_exc()

    def _get_run(self, channel_id: int) -> "babel_tower.BabelRun | None":
        return self.bot.active_babel_runs.get(channel_id)

    @staticmethod
    def _is_party_member(run: "babel_tower.BabelRun", user_id: int) -> bool:
        """True nếu `user_id` là thành viên tổ đội ĐANG SỞ HỮU `run` — dùng để chặn
        người ngoài thao tác trong 1 Forum Post CÔNG KHAI (ai cũng xem được Post, chỉ
        đúng tổ đội mới gõ lệnh được, xem docstring đầu file mục 3)."""
        return user_id in run.players

    def _find_active_thread_id_for_user(self, user_id: int) -> int | None:
        """ID Post (Thread) đang mở mà `user_id` VẪN CÒN là thành viên tổ đội — None
        nếu không có. Dùng để chặn `/babel_enter` tạo Post MỚI khi người chơi (hoặc 1
        đồng đội được tag) còn đang kẹt ở 1 Post tầng khác CHƯA `/babel_leave` — đây
        chính là nguồn gốc bug cũ (nhiều Post trùng tầng/tác giả tồn tại song song,
        không ai dọn) trước khi `babel_leave()` được sửa để tự archive+lock Post khi
        tổ đội trống. Giờ chặn thêm ở ĐẦU VÀO (`/babel_enter`) để không ai tạo được
        Post thứ 2 trong lúc Post thứ 1 của họ vẫn còn mở/còn quái."""
        for thread_id, run in self.bot.active_babel_runs.items():
            if user_id in run.players:
                return thread_id
        return None

    async def _start_floor(self, guild: discord.Guild, floor: int, party_info: list[dict],
                            archive_thread: "discord.Thread | None" = None,
                            delete_instead_of_archive: bool = False,
                            bypass_gate: bool = False
                            ) -> tuple["babel_tower.BabelRun | None", "discord.Thread | None", str | None]:
        """Dựng 1 `BabelRun` MỚI cho `floor` + tự tạo 1 Forum Post riêng cho `party_info`
        trong `config.BABEL_FORUM_CHANNEL_ID`, đăng embed/bản đồ mở đầu NGAY vào Post
        đó, rồi đăng ký `bot.active_babel_runs[thread.id] = run`.

        Nếu `archive_thread` được truyền (Post tầng VỪA dọn xong, dùng khi bấm nút
        "⬆️ Vào Tầng Tiếp Theo") -> tự khoá (archive+lock) Post cũ đó SAU KHI đã tạo
        xong Post mới thành công, tránh còn ai lỡ thao tác tiếp ở Post đã dọn sạch.
        🆕 `delete_instead_of_archive=True` (tầng vừa dọn là tầng KHÔI PHỤC, VD dùng
        Đồng Hồ Quả Quýt Thỏ Trắng đánh lại Tầng 50) -> XOÁ HẲN `archive_thread` thay
        vì archive+lock — Post "đánh lại" không có giá trị lưu làm lịch sử tiến trình
        như Post thường (tiến trình THẬT không đổi vì tầng này, xem babel_tower.py::
        RESTORE_FLOORS/complete_restore()), giữ lại lâu dài chỉ tổ spam Forum vì Item
        Khôi Phục dùng lại được nhiều lần trên CÙNG 1 tầng.

        Trả về (run, thread, error_text) — CHỈ 1 trong 2 (run/thread) hoặc error_text
        khác None tuỳ kết quả:
            - Lỗi cấu hình/data (chưa cấu hình Forum, tầng không có data, quái rỗng...)
              -> (None, None, "❌ ...").
            - Thành công -> (run, thread, None).

        `bypass_gate=True` (Owner/Admin gọi /babel_enter) bỏ qua kiểm tra quyền vào tầng
        của Item Khôi Phục (babel_tower.check_floor_access()), để tiện test."""
        # 🔒 Cổng vào tầng có Item Khôi Phục (VD Tầng 50): MỌI thành viên tổ đội đều phải hợp lệ
        # — đang ở đúng tầng đó, hoặc đang khôi phục nó. Đặt ở ĐÂY (không riêng /babel_enter)
        # để cả nút "⬆️ Vào Tầng Tiếp Theo" cũng bị chặn, tránh lách bằng cách dọn tầng 49 rồi
        # bấm nút sang tầng 50 miễn phí.
        if not bypass_gate:
            for member in party_info:
                reason = babel_tower.check_floor_access(self.bot, member["id"], floor)
                if reason is not None:
                    return None, None, f"🔒 **{member['name']}** {reason}"

        forum = await _resolve_babel_forum(guild)
        if forum is None:
            return None, None, (
                "❌ Chưa cấu hình đúng kênh **Forum Tháp Zenith** (`BABEL_FORUM_CHANNEL_ID` "
                "trống, hoặc ID đó không phải 1 kênh Forum thật) — báo Admin kiểm tra `.env`."
            )

        run = babel_tower.create_babel_run(self.bot, floor, party_info)
        if run is None:
            return None, None, (
                f"❌ Không dựng được lượt leo cho Tầng **{floor}** — data quái của tầng này rỗng/lỗi."
            )

        embed = discord.Embed(
            title=f"🗼 Bước Vào Tầng {floor}",
            description=(
                f"👥 Tổ đội: {', '.join(p['name'] for p in party_info)}\n"
                f"🧟 Quái xuất hiện: {', '.join(m['name'] for m in run.mobs.values())}\n\n"
                "Dùng `/babel_status` để xem vị trí/HP quái, `/babel_target` để chọn mục tiêu, "
                "rồi dùng `!move`/`!atk`/`/kynang` như Đấu Ma Pháp bình thường — quái ở đây "
                "KHÔNG dùng Sinh Mệnh Tuần thật, nhưng đòn của quái đánh trúng bạn thì có.\n\n"
                "🔒 *Post này công khai — ai cũng xem được, nhưng chỉ đúng tổ đội trên mới "
                "gõ lệnh/thao tác được ở đây.*"
            ),
            color=COLOR_EQUIP,
        )
        thumb_mob = _pick_thumbnail_mob(run)
        if thumb_mob is not None:
            embed.set_thumbnail(url=thumb_mob["image_url"])
        map_file = self._render_map_file(run)

        title = _floor_post_title(floor, party_info)
        try:
            if map_file is not None:
                embed.set_image(url=f"attachment://{map_file.filename}")
                created = await forum.create_thread(name=title, embed=embed, file=map_file)
            else:
                created = await forum.create_thread(name=title, embed=embed)
        except discord.HTTPException as e:
            return None, None, f"❌ Không tạo được Post cho Tầng {floor}: {e}"

        thread = created.thread
        self.bot.active_babel_runs[thread.id] = run

        # 🗡️ Boss real-time (VD Alice, Tầng 50 Vùng I — xem core/babel_boss_alice.py +
        # core/babel_realtime_boss.py) — nếu tầng vừa dựng có mang mob đánh dấu
        # "is_realtime_boss" (gắn bởi build_alice_template()/tương lai), khởi động
        # NGAY Task nền đếm giây thật cho encounter đó, đăng ký đúng theo `thread.id`
        # (channel_id CHỈ có được SAU KHI Post đã tạo xong, nên phải đặt Ở ĐÂY, không
        # thể làm sớm hơn trong babel_tower.create_babel_run()). start_encounter() tự
        # idempotent theo channel_id nên gọi lặp lại (nếu lỡ có nhiều hơn 1 mob real-
        # time trong cùng run — không nên xảy ra với data hiện tại) vẫn an toàn, không
        # tạo Task trùng.
        for mob_id, mob in run.mobs.items():
            if babel_realtime_boss.is_realtime_mob(mob):
                babel_realtime_boss.start_encounter(self.bot, thread.id, mob_id, mob)
                # 📖 2 embed mở đầu (mô tả cảnh + bảng thông tin mid-boss) — xem
                # docstring send_encounter_intro(), core/babel_realtime_boss.py.
                # Gửi NGAY SAU embed "Bước Vào Tầng" ở trên, TRƯỚC khi tổ đội có
                # cơ hội gõ lệnh gì (an toàn: đây là embed bổ sung, không chặn/
                # delay flow tạo Post).
                await babel_realtime_boss.send_encounter_intro(self.bot, thread.id, mob)

        if archive_thread is not None:
            try:
                if delete_instead_of_archive:
                    await archive_thread.delete(
                        reason="Babel Tower: đã dọn xong tầng Khôi Phục — xoá Post, không giữ log (tránh spam khi dùng lại Item nhiều lần).",
                    )
                else:
                    await archive_thread.edit(archived=True, locked=True, reason="Babel Tower: tổ đội đã rời tầng.")
            except discord.HTTPException:
                pass

        return run, thread, None

    def _render_map_file(self, run: "babel_tower.BabelRun") -> discord.File | None:
        """Vẽ bản đồ PNG (người chơi = chấm tròn, quái CÒN SỐNG = kim cương đỏ/vàng
        nếu Boss — core/field_map_render.py, mới mở rộng tham số `mobs`) cho `run`.
        Trả None nếu render lỗi bất thường (VD môi trường thiếu Pillow) thay vì để lỗi
        đó làm crash `/babel_enter`/`/babel_status` — 2 lệnh đó vẫn gửi được embed text
        bình thường (không kèm ảnh) trong trường hợp này, xem nơi gọi bên dưới.

        Label chấm quái dùng ĐÚNG số thứ tự trong `mob_id` (VD "m3" -> "3"), KHÔNG
        dùng ký tự đầu của `mob["name"]` (thường là emoji, VD 👺) — font hệ thống vẽ
        bản đồ không có glyph emoji, sẽ ra ô tofu vỡ thay vì số dễ đọc (xem ghi chú
        _FONT_PATHS ở core/field_map_render.py)."""
        try:
            players = [
                {
                    "x": fs["x"], "y": fs["y"],
                    "label": run.players[uid]["name"],
                    "color_index": idx,
                }
                for idx, (uid, fs) in enumerate(run.players_field.items())
                if uid in run.players
            ]
            mobs = [
                {"x": mob["x"], "y": mob["y"], "label": mob_id[1:], "is_boss": mob["is_boss"]}
                for mob_id, mob in run.mobs.items()
                if babel_tower.is_mob_alive(mob)
            ]
            buf = render_field_map(run.chan_map, players=players, mobs=mobs, cell_size=BABEL_MAP_CELL_SIZE)
            return discord.File(buf, filename="babel_map.png")
        except Exception:
            return None

    async def _announce_tick_events(self, ctx: commands.Context, events: dict) -> None:
        for e in events.get("aggro_events", []):
            mentions = ", ".join(f"<@{uid}>" for uid in e["target_ids"])
            await ctx.send(f"⚠️ **{e['mob_name']}** vừa để ý tới {mentions}!")
        for e in events.get("advance_events", []):
            await ctx.send(
                f"🚶 **{e['mob_name']}** tiến {e['steps']} bước về phía <@{e['target_id']}> "
                f"(còn cách {e['new_distance']} bước) — đứng yên quá lâu không an toàn!"
            )

    # ---------------------------------------------------------------
    # /babel_enter — vào tầng (mặc định = tầng tiếp theo CHƯA dọn của người gọi lệnh).
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="babel_enter",
        description="Vào Đại Mê Cung Babel — tầng mặc định là tầng tiếp theo chưa dọn của bạn.",
    )
    @app_commands.describe(
        teammates="Tag (@mention) KHÔNG GIỚI HẠN đồng đội (vd: @A @B)",
        floor="Tầng muốn vào (bỏ trống = tầng tiếp theo chưa dọn của bạn, 1-1000)",
    )
    async def babel_enter(self, ctx: commands.Context, floor: int = 0, *, teammates: str = ""):
        await ctx.defer()

        hall_error = _check_babel_hall(ctx.channel)
        if hall_error is not None:
            return await ctx.send(hall_error, ephemeral=True)
        position_error = _check_chan_thap_zenith(
            self.bot, ctx.author, guild_id=ctx.guild.id if ctx.guild else None
        )
        if position_error is not None:
            return await ctx.send(position_error, ephemeral=True)
        if ctx.guild is None:
            return await ctx.send("❌ Lệnh này chỉ dùng được trong server.", ephemeral=True)

        party_members = [ctx.author]
        if ctx.interaction is not None:
            mentions = re.findall(r'<@!?(\d+)>', teammates)
            for uid in mentions:
                member = ctx.guild.get_member(int(uid)) if ctx.guild else self.bot.get_user(int(uid))
                if member and member not in party_members and not member.bot:
                    party_members.append(member)
        else:
            for member in ctx.message.mentions:
                if member not in party_members and not member.bot:
                    party_members.append(member)

        target_floor = floor if floor > 0 else babel_tower.next_floor_to_enter(self.bot, ctx.author.id)
        if not (1 <= target_floor <= 1000):
            return await ctx.send("❌ Tầng phải từ 1 đến 1000.", ephemeral=True)

        # 🔒 CHẶN tạo Post trùng: nếu ai đó trong `party_members` (chính người gọi lệnh
        # HOẶC 1 đồng đội được tag) VẪN CÒN là thành viên 1 Post khác chưa `/babel_leave`
        # (Post đó có thể còn quái, đã dọn sạch nhưng chưa bấm "Vào Tầng Tiếp Theo", hoặc
        # đơn giản là đang treo) -> KHÔNG cho tạo Post mới, bắt họ xử lý dứt điểm Post cũ
        # trước (rời hẳn hoặc quay lại tiếp tục). Post cũ chỉ thật sự "biến mất" (tự
        # archive+lock) khi TOÀN BỘ tổ đội đã `/babel_leave` — xem babel_leave() bên dưới.
        for member in party_members:
            stuck_thread_id = self._find_active_thread_id_for_user(member.id)
            if stuck_thread_id is not None:
                who = "Bạn" if member.id == ctx.author.id else member.mention
                return await ctx.send(
                    f"❌ {who} vẫn còn đang dở 1 lượt leo khác ở <#{stuck_thread_id}> — "
                    "quay lại đó để tiếp tục, hoặc dùng `/babel_leave` TRONG Post đó để rời hẳn "
                    "rồi mới `/babel_enter` Post mới.",
                    ephemeral=True,
                )

        party_info = []
        for member in party_members:
            if economy.is_hardcore_hp_locked(self.bot, member.id):
                return await ctx.send(
                    f"☠️ **{member.display_name}** đã cạn **Sinh Mệnh Tuần** — không thể vào Babel Tower "
                    f"cho tới khi sang tuần sau.",
                    ephemeral=True,
                )
            party_info.append({"id": member.id, "name": member.display_name})

        is_staff = await self.bot.is_owner(ctx.author) or (
            isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator
        )
        run, thread, error = await self._start_floor(ctx.guild, target_floor, party_info, bypass_gate=is_staff)
        if error is not None:
            return await ctx.send(error, ephemeral=True)

        await ctx.send(
            f"🗼 Đã mở Post riêng cho tổ đội — {thread.mention} (**Tầng {target_floor}**). "
            "Vào đó để tiếp tục leo tháp."
        )

    # ---------------------------------------------------------------
    # /babel_leave — rút khỏi lượt leo hiện tại ở kênh này.
    # ---------------------------------------------------------------
    @commands.hybrid_command(name="babel_leave", description="Rời khỏi lượt leo Babel Tower đang diễn ra ở kênh này.")
    async def babel_leave(self, ctx: commands.Context):
        run = self._get_run(ctx.channel.id)
        if run is None:
            return await ctx.send("❌ Post này hiện không có lượt leo Babel Tower nào.", ephemeral=True)
        if not self._is_party_member(run, ctx.author.id):
            return await ctx.send("❌ Bạn không ở trong tổ đội đang leo tháp tại Post này.", ephemeral=True)

        run.remove_player(ctx.author.id)
        duel.clear_counter(self.bot, ctx.author.id)   # thế phản gài ở Tháp không mang sang PvP.
        if not run.players:
            del self.bot.active_babel_runs[ctx.channel.id]
            # 🗡️ Boss real-time (nếu có) — tổ đội trống thì Post sắp bị XOÁ HẲN ngay
            # bên dưới, huỷ Task nền TRƯỚC để nó không cố gửi embed vào 1 kênh vừa mất
            # (channel.send() vẫn tự try/except HTTPException an toàn, nhưng dọn ngay
            # ở đây sạch hơn là chờ Task tự phát hiện lỗi ở nhịp kế tiếp).
            babel_realtime_boss.stop_encounter(self.bot, ctx.channel.id)
            await ctx.send(
                f"🚪 {ctx.author.mention} rời tháp — tổ đội đã trống, tầng **CHƯA dọn sạch** "
                "nên Post này sẽ bị xoá luôn (không có gì đáng giữ lại)."
            )
            # 🗑️ Tầng CHƯA dọn sạch khi tổ đội trống -> KHÔNG có log đáng giữ (khác hẳn
            # tầng ĐÃ dọn sạch, xem _ContinueFloorView.on_timeout() bên trên — case đó
            # vẫn archive+lock để giữ lại làm "Older Post"). Nhánh này CHỈ chạy khi
            # `run` còn tồn tại trong active_babel_runs, nghĩa là is_cleared() CHƯA từng
            # đúng (nếu đã clear, `run` đã bị xoá khỏi active_babel_runs NGAY lúc phát
            # hiện is_cleared(), babel_leave() không bao giờ chạy tới đây với 1 run đã
            # cleared) — nên XOÁ HẲN Post ở đây LUÔN LUÔN đúng nghĩa "bỏ dở giữa chừng",
            # không có rủi ro lỡ xoá mất log 1 tầng đã hoàn thành.
            #
            # Gửi tin báo TRƯỚC rồi mới xoá (giữ nguyên thứ tự an toàn bản cũ từng áp
            # dụng cho archive+lock) — Post biến mất gần như ngay sau, nhưng đảm bảo
            # Discord vẫn ghi nhận phản hồi lệnh trước khi kênh mất hẳn.
            if isinstance(ctx.channel, discord.Thread):
                try:
                    await ctx.channel.delete(
                        reason="Babel Tower: tổ đội rời tháp khi tầng chưa dọn sạch — xoá Post, không giữ log.",
                    )
                except discord.HTTPException:
                    pass
        else:
            await ctx.send(f"🚪 {ctx.author.mention} đã rời tháp. Tổ đội còn lại tiếp tục.")

    # ---------------------------------------------------------------
    # /babel_status — xem tầng/quái/vị trí hiện tại.
    # ---------------------------------------------------------------
    @commands.hybrid_command(name="babel_status", description="Xem trạng thái lượt leo Babel Tower ở Post này.")
    async def babel_status(self, ctx: commands.Context):
        run = self._get_run(ctx.channel.id)
        if run is None:
            return await ctx.send("❌ Post này hiện không có lượt leo Babel Tower nào — dùng `/babel_enter` ở Sảnh Chính.", ephemeral=True)
        if not self._is_party_member(run, ctx.author.id):
            return await ctx.send("❌ Post này thuộc về 1 tổ đội khác — bạn không thao tác được ở đây.", ephemeral=True)

        events = babel_tower.tick_run(run)
        await self._announce_tick_events(ctx, events)

        if run.is_cleared():
            # Cộng tiến độ cho TOÀN BỘ tổ đội (KHÔNG chỉ riêng ctx.author) — cả team
            # cùng dọn sạch tầng thì cả team cùng được ghi nhận, đúng tinh thần leo
            # tháp theo tổ đội của tính năng này.
            member_ids = list(run.players.keys())
            for member_id in member_ids:
                babel_tower.mark_floor_cleared(self.bot, member_id, run.floor)

            # 🪨 MỚI — rơi Nguyên Liệu Quái Vật ĐỘC LẬP theo từng người (không phải 1
            # roll chung cho cả team), cộng THẲNG vào Kho Đồ chung của họ (core/
            # inventory.py, namespace "material:") — xem docstring
            # core/monster_materials.py::roll_babel_material_drop() để biết tỉ lệ/pool
            # theo Vùng + tầng thường/tầng Boss.
            # 🕰️ Ai đang KHÔI PHỤC đúng tầng này -> kết thúc khôi phục, tiến trình quay về mốc thật.
            restored_ids = [uid for uid in member_ids if babel_tower.complete_restore(self.bot, uid, run.floor)]
            # 🆕 CHỈ tới đây (dọn sạch tầng Khôi Phục THÀNH CÔNG) vật tư babel_restore_floor
            # tương ứng mới thật sự bị trừ khỏi Túi Đồ — lúc mua/kích hoạt/Toàn Diệt/bỏ dở
            # giữa chừng đều KHÔNG mất item (xem core/guild_supplies.py::
            # consume_restore_item_on_floor_clear()).
            for uid in restored_ids:
                gs.consume_restore_item_on_floor_clear(self.bot, uid, run.floor)

            # 🆕 XP Level cho cả tổ đội khi dọn sạch tầng (tầng Boss thưởng gấp BOSS_FLOOR_XP_MULT).
            _boss_floor_for_xp = _is_boss_floor(run.floor)
            for uid in member_ids:
                user_level.add_babel_floor_xp(self.bot, uid, run.floor, _boss_floor_for_xp)

            drops = _roll_floor_clear_materials(run.floor, member_ids)
            for uid, (material_key, count) in drops.items():
                monster_materials.add_material(self.bot, uid, material_key, count)

            # 🗡️ Vũ Khí cao cấp (Tinh Anh/Huyền Thoại) rơi riêng từ boss có bảng ở
            # BOSS_GEAR_DROP_TABLES — roll độc lập theo từng người còn trong tổ đội.
            gear_drops = _roll_boss_gear_drops(run.floor, member_ids)
            for uid, item_keys in gear_drops.items():
                for item_key in item_keys:
                    eq.add_gear(self.bot, uid, item_key, 1)  # core/equipment.py — key "gear:<item_key>" trong Kho Đồ chung.

            # 🛡️ MỚI — cộng tiến độ Nhiệm Vụ Diệt Trừ (type "kill_count",
            # data/guild_quests.py) cho TỪNG thành viên ĐỘC LẬP, giống hệt cách rơi
            # Nguyên Liệu ở trên — no-op an toàn (trả None) cho ai không giữ đúng loại
            # nhiệm vụ này, xem docstring core/guild_quests.py::register_kill_progress().
            # `len(run.mobs)` = ĐÚNG số quái vừa hạ ở tầng này (run.is_cleared() nghĩa
            # là toàn bộ mobs trong run đã chết, không còn ai sống).
            region = get_region_for_floor(run.floor)
            quest_progress_lines = []
            if region is not None:
                boss_floor = _is_boss_floor(run.floor)
                kill_count_this_floor = len(run.mobs)
                for uid in member_ids:
                    result = gq.register_kill_progress(
                        self.bot, uid, region["key"], boss_floor, kill_count_this_floor,
                    )
                    if result is None:
                        continue
                    status = "✅ ĐỦ ĐIỀU KIỆN NỘP!" if result["just_ready"] else (
                        f"{result['progress']}/{result['required_kills']}"
                    )
                    quest_progress_lines.append(
                        f"{run.players[uid]['name']}: {status} — `/guildhall_nop_nhiemvu` tại Đại Sảnh."
                        if result["just_ready"] else
                        f"{run.players[uid]['name']}: {status} quái"
                    )

            for _uid in member_ids:
                duel.clear_counter(self.bot, _uid)   # tầng đã sạch: dọn thế phản còn gài (Thủy Thần Lưu).
            del self.bot.active_babel_runs[ctx.channel.id]
            # 💾 (MỚI) LƯU NGAY — trước bản này babel_party.py KHÔNG hề gọi save_state()
            # ở đâu cả, chỉ trông chờ autosave_loop() (mỗi 60s, main.py) hoặc lúc bot
            # tắt sạch. Nghĩa là mốc tầng vừa dọn (mark_floor_cleared), trạng thái Khôi
            # Phục vừa kết thúc (complete_restore -> restore_floor = None) + vật tư vừa
            # bị trừ (consume_restore_item_on_floor_clear), Nguyên Liệu/Vũ Khí rơi ra,
            # và tiến độ Nhiệm Vụ Diệt Trừ đều có thể MẤT SẠCH nếu bot crash/restart
            # đúng lúc trong khoảng 60s đó — dù embed đã báo "tiến độ đã được lưu".
            # Gọi save_state() NGAY ở đây (ĐỒNG BỘ, không cần await, xem
            # core/storage.py::save_state()) để chốt cứng toàn bộ thay đổi trên xuống
            # đĩa trước khi thông báo cho người chơi, đúng convention save_state() ngay
            # sau mỗi hành động đổi state quan trọng mà cogs/guild_hall.py đã áp dụng.
            try:
                save_state(self.bot)
            except Exception:
                pass
            # 🗡️ Boss real-time (nếu có) — huỷ Task nền NGAY khi tầng được xác nhận
            # dọn sạch qua đường turn-based này. An toàn gọi kể cả khi Task nền đã tự
            # dừng từ trước (VD chính nó phát hiện boss chết ở 1 nhịp tick sớm hơn,
            # xem core/babel_realtime_boss.py::_tick_once()) — stop_encounter() là
            # no-op nếu không còn state/Task nào cho channel_id này.
            babel_realtime_boss.stop_encounter(self.bot, ctx.channel.id)

            desc = (
                f"Tầng **{run.floor}** đã sạch quái — tiến độ đã được lưu cho cả tổ đội.\n"
                "Bấm nút bên dưới để bot tự mở Post cho tầng kế tiếp (Post này sẽ tự khoá)."
            )
            embed = discord.Embed(title="✅ Đã Dọn Sạch Tầng!", description=desc, color=COLOR_RESULT)

            if drops:
                lines = [
                    f"{run.players[uid]['name']} nhận **{count}x {material_display_name(key)}**"
                    for uid, (key, count) in drops.items()
                ]
                embed.add_field(
                    name="🪨 Nguyên Liệu Quái Vật Rơi Ra",
                    value="\n".join(lines) + "\n*(Xem `!nguyen_lieu`, bán lấy Goll bằng `!nguyen_lieu_ban`.)*",
                    inline=False,
                )

            if gear_drops:
                # 🆕 Dùng eq._lookup_any() thay vì get_weapon() thẳng — gear_drops giờ có thể
                # gồm CẢ Giáp/Phụ Kiện (kind="armor"/"accessory", xem BOSS_GEAR_DROP_TABLES),
                # get_weapon() cũ sẽ trả None (KeyError khi ["name"]) với 2 loại đó.
                gear_lines = []
                for uid, item_keys in gear_drops.items():
                    bits = []
                    for k in item_keys:
                        _kind, item = eq._lookup_any(k)  # noqa: SLF001 — cùng package, tra generic đọc-only.
                        if item is not None:
                            bits.append(f"**{item['name']}** ({item['tier_display']})")
                    if bits:
                        gear_lines.append(f"{run.players[uid]['name']} nhận " + ", ".join(bits))
                embed.add_field(
                    name="🗡️🛡️💍 Trang Bị Cao Cấp Rơi Ra",
                    value="\n".join(gear_lines) + "\n*(Xem trong Hồn Thư ➜ Trang Bị.)*",
                    inline=False,
                )

            if restored_ids:
                restore_lines = [
                    f"{run.players[uid]['name']}: tiến trình quay về **Tầng {babel_tower.next_floor_to_enter(self.bot, uid)}**"
                    for uid in restored_ids
                ]
                embed.add_field(name="🕰️ Hoàn Tất Tầng Khôi Phục", value="\n".join(restore_lines), inline=False)

            if quest_progress_lines:
                embed.add_field(
                    name="🛡️ Tiến Độ Nhiệm Vụ Diệt Trừ",
                    value="\n".join(quest_progress_lines),
                    inline=False,
                )

            view = _ContinueFloorView(self, run, cleared_thread=ctx.channel, restored_ids=restored_ids)
            sent = await ctx.send(embed=embed, view=view)
            view.message = sent
            return

        embed = _build_status_embed(self.bot, run, ctx.author)
        map_file = self._render_map_file(run)
        if map_file is not None:
            embed.set_image(url=f"attachment://{map_file.filename}")
            await ctx.send(embed=embed, file=map_file)
        else:
            await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # /babel_target — chọn quái đang ngắm cho các lệnh combat sẵn có.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="babel_target",
        description="Chọn quái làm mục tiêu ngắm (dùng số thứ tự thấy ở /babel_status, VD 1 -> m1).",
    )
    @app_commands.describe(so_thu_tu="Số thứ tự quái (xem /babel_status), VD 1, 2, 3...")
    async def babel_target(self, ctx: commands.Context, so_thu_tu: int):
        run = self._get_run(ctx.channel.id)
        if run is None:
            return await ctx.send("❌ Post này hiện không có lượt leo Babel Tower nào.", ephemeral=True)
        if not self._is_party_member(run, ctx.author.id):
            return await ctx.send("❌ Post này thuộc về 1 tổ đội khác — bạn không thao tác được ở đây.", ephemeral=True)

        mob_id = f"m{so_thu_tu}"
        if not babel_tower.set_player_target(run, ctx.author.id, mob_id):
            return await ctx.send(f"❌ `{mob_id}` không tồn tại hoặc đã gục — xem lại `/babel_status`.", ephemeral=True)

        babel_tower.register_player_action(run.mobs[mob_id], ctx.author.id)
        # 🗡️ Boss real-time — cộng dồn đếm CD Vorpal Blade (xem docstring
        # core/babel_realtime_boss.py::register_player_action()). No-op an toàn nếu
        # Post này không có encounter real-time nào đang chạy.
        babel_realtime_boss.register_player_action(self.bot, ctx.channel.id)
        mob = run.mobs[mob_id]
        await ctx.send(f"🎯 Đã ngắm **{mob['name']}** (`{mob_id}`) — {hp_bar(mob['hp'], mob['max_hp'])}.")


async def setup(bot):
    await bot.add_cog(BabelPartyCog(bot))


# =====================================================================
# TODO — VIỆC CÒN LẠI:
#
#   1. [XONG] `!move` (cogs/personal_skills.py) — TỰ nhận biết BabelRun, di chuyển
#      trên run.chan_map/run.players_field (bản đồ riêng, không Cổng/Giấy Thông
#      Hành), gọi babel_tower.tick_run() sau mỗi bước và báo khoảng cách mới tới
#      mục tiêu đang /babel_target.
#   2. [XONG] `/kynang` (Skill Thuỷ, target_mode "single") — TỰ nhận biết BabelRun,
#      bỏ yêu cầu @mention, đánh quái đang /babel_target (tốn Mana/Thông Thạo y hệt
#      PvP, áp base_percent = dmg_base * hệ số Thông Thạo qua
#      duel.base_percent_for_skill() MỚI, cộng Tụ Lực nếu có). GIẢN LƯỢC CÓ CHỦ Ý:
#      chỉ giữ lại multi_hit/execute_low_hp (2 effect còn ý nghĩa với mob ephemeral),
#      bỏ qua dot/stun/prison_lock/blind/freeze/pierce_block/ignore_evade (gắn vào
#      state phòng thủ của 1 discord.Member thật, quái Babel không có) — xem comment
#      tại chỗ patch trong personal_skills.py. Các target_mode khác (self/ally/team/
#      aoe/Mê Hoặc) KHÔNG đổi gì, chạy y hệt PvP thường kể cả trong kênh Babel.
#   3. [XONG] `!atk` — TỰ nhận biết BabelRun, đánh quái đang /babel_target thay vì
#      bắt buộc @mention người, kiểm tầm đánh, tính Focus, và gọi quái phản công NGAY
#      sau đòn qua babel_tower.mobs_counter_attack() (hàm MỚI — "tất cả quái trong
#      tầm phản công 1 lượt" mà bản trước còn thiếu).
#   4. [XONG] `!thu`/`!ne`/`!tap` hoạt động bình thường trong Babel KHÔNG cần patch —
#      chúng chỉ tự gài trạng thái phòng thủ CỦA CHÍNH người gọi, không cần biết mục
#      tiêu là quái hay người (core/personal_skill_duel.py::do_block()/do_evade()/
#      do_focus() đã dùng chung state).
#
# CÒN LẠI, CHƯA LÀM (không nằm trong yêu cầu ban đầu, ghi lại để biết giới hạn hiện
# tại của bản vá):
#   - Skill Thuỷ target_mode "aoe" trong Babel vẫn chỉ nhắm người (không nhắm nhiều
#     quái cùng lúc) — muốn có "Skill AOE quét nhiều quái" cần viết riêng 1 nhánh
#     tương tự babel_damage_mode nhưng lặp qua run.alive_mob_ids() thay vì 1 mob.
#   - Không có lệnh nào để đổi mục tiêu quái GIỮA CHỪNG combo (VD !atk quái A rồi
#     muốn !atk quái B ngay) mà không gọi lại /babel_target trước — hành vi CHỦ Ý,
#     khớp đúng "1 mục tiêu đang ngắm" của thiết kế BABEL_TOWER_DESIGN.md.
# =====================================================================