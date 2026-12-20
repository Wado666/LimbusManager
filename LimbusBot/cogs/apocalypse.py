"""cogs/apocalypse.py

Cog Discord wiring 3 module core mới:
    - core/world_event.py     -> Đợt Tràn Ô Nhiễm (Apocalypse Wave) toàn server
    - core/fixer.py           -> Chứng Chỉ Fixer (Final Selection style, 9 Grade)
    - core/corrosion_cult.py  -> Cầu Nguyện & Ăn Mòn (Tín Đồ / Bạch Tư Tế)

⚠️ GIỚI HẠN TÍCH HỢP (đọc kỹ trước khi coi đây là bản HOÀN CHỈNH):
- (ĐÃ SỬA) Tiến độ Chứng Chỉ Fixer (quái/Boss hạ, Tầng vượt qua, tử trận giữa thử thách)
  VÀ Quest Office giờ được ghi nhận TỰ ĐỘNG ngay trong core/dungeon_battle.py::resolve_turn()
  (qua "newly_dead_enemies"/"newly_dead_enemies_is_boss"/"cleared_floor"/"newly_dead_players"),
  áp dụng ngay ở cogs/combat.py mỗi lượt Dungeon — KHÔNG còn dựa vào người chơi tự khai số
  liệu nữa. 2 lệnh cũ `/fixer_trial_report` và `/fixer_quest_report` (tự báo cáo, dễ bị gõ
  khống số liệu để qua thử thách/Quest ngay lập tức) đã bị XOÁ hẳn. `/fixer_trial_mark_death`
  (Admin) vẫn còn giữ lại, chỉ để dùng cho trường hợp hiếm ngoài Dungeon (VD tử trận PvP nếu
  sau này có luật riêng) — chết trong Dungeon giờ tự động THẤT BẠI ngay, không cần Admin gõ tay.
- (ĐÃ VÁ) Trước đây, thử thách Fixer đã THẤT BẠI (trial.alive=False) không có cách nào thoát ra:
  `/fixer_trial_claim` luôn báo chưa đủ điều kiện (alive=False khoá cứng vĩnh viễn ở
  core/fixer.py::check_trial_result()), còn `/fixer_trial_start` luôn chặn vì
  bot.fixer_trials[uid] vẫn còn tồn tại -> người chơi bị KẸT VĨNH VIỄN, không thử lại được
  Grade đó. Đã thêm lệnh `/fixer_trial_abandon` để tự huỷ thử thách dở dang (Thất Bại hay
  chưa đều huỷ được) và bắt đầu lại — KHÔNG đụng tới fixer_grades_achieved/fixer_certificates
  nên Grade đã đạt trước đó không mất.
- Role Tín Đồ / Bạch Tư Tế / Fixer Office lấy qua ID cấu hình ở config.py — ĐANG ĐỂ
  TRỐNG (0), Admin phải điền ID role thật vào .env rồi mới dùng được các lệnh liên quan.
- (ĐÃ SỬA) Quest Office giờ tách bạch rõ 2 vai trò: Office (role Discord riêng) CHỈ
  GIAO Quest cho Fixer khác qua `/fixer_quest_assign <target>` (KHÔNG tự cày Quest cho
  chính mình như bản cũ), còn BẤT KỲ Fixer nào đã có Chứng Chỉ (`bot.fixer_certificates`)
  đều tự xem tiến độ Quest đang được giao cho mình qua `/fixer_quest` — không còn bị
  chặn bởi role Office nữa. `cogs/combat.py` phần auto-track kill cũng bỏ điều kiện
  "người hạ quái phải có role Office", giờ CHỈ cần họ đang có 1 Quest active
  (`bot.fixer_quests[pid]`) là tự cộng tiến độ, bất kể có role Office hay không.
- Kênh thông báo Đợt Spawn (`/apoc_set_channel`) lưu RIÊNG trong bot.apoc_channels (dict
  thường, KHÔNG qua core/world_event.py để giữ module đó thuần Python không đụng gì
  discord) — CÓ được lưu xuống save_state.json qua core/storage.py (xem phần đã thêm).
"""
import datetime
import random
import re

import discord
from discord.ext import commands, tasks
from discord import app_commands

import config
from core import guild_config as gcfg
from core.world_event import (
    WorldEventState, start_wave, stop_wave, force_reset_world, is_spawn_due,
    roll_spawn_batch, record_quest_kill, trigger_corrosion_rain, progress_percent,
    phase_display, PHASE_POST_APOCALYPSE, PHASE_APOCALYPSE,
    snapshot_state as world_snapshot_state, restore_state as world_restore_state,
    admin_force_phase,
)
from core.fixer import (
    FixerTrialState, start_trial, record_death as fixer_record_death,
    record_kill as fixer_record_kill,
    check_trial_result, trial_progress_display, FIXER_GRADE_TEMPLATES,
    is_color_fixer, grant_color_fixer, revoke_color_fixer, fixer_rank_display, COLOR_FIXER_TITLE,
    best_grade, set_color_fixer_nickname, get_color_fixer_role_id, set_color_fixer_role,
    color_fixer_display_name, NICKNAME_MAX_LENGTH,
    get_color_fixer_corrosion_role_id, set_color_fixer_corrosion_role_id,
    all_weekly_kill_stats,
)
# 🌫️ Quái/id THẬT SỰ thoát ra và chờ trong kênh (xem docstring đầu core/apoc_mobs.py) —
# thay cho embed thông báo suông trước đây. `/apoc_engage` (xem bên dưới) đưa bể chờ này
# vào ĐÚNG engine Dungeon thật (core/dungeon_battle.py::DungeonRun, custom_enemies=...)
# để dùng nguyên bộ lệnh `/attack /skill /block /evade /clash /focus /ego /result`.
from core.apoc_mobs import spawn_mobs, build_dungeon_enemies, total_escape_weight, mobs_from_dungeon_enemies
from core.dungeon_battle import DungeonRun
from core import user_level
from data.identities import IDENTITY_DB
from core.economy import is_hardcore_hp_locked
from core.corrosion_cult import (
    CorrosionState, ROLE_TIN_DO, ROLE_BACH_TU_TE, pray, corrosion_display,
    TIN_DO_MIN_PRAYERS, is_respawn_ready, complete_respawn, mark_corrupted_death,
    max_corrosion, admin_set_corrosion,
    snapshot_state as corrosion_snapshot_state, restore_state as corrosion_restore_state,
    daily_kpi_display, record_infection_kill, check_mass_escape,
    is_purify_ready, complete_purify,
    set_control_mode, is_ai_mode, control_mode_display,
    CONTROL_MODE_AI, CONTROL_MODE_ROLEPLAY,
    ensure_daily_targets, daily_targets_display,
    daily_kpi_progress, is_unlocked_by_kpi,
)
from core.storage import save_state
from core.corrosion_tiers import (
    entity_tier, containment_class_for_tier, TIER_ORDER, tier_display, containment_display,
)

COLOR_APOC = 0x8B0000
COLOR_FIXER = 0x3498DB
COLOR_CULT = 0xFFFFFF

# Quest cho Fixer có role "office" — mỗi lần hoàn thành, trừ ngược escaped_count của
# world_event theo trọng số Boss NẶNG hơn quái thường (ASSUMPTION, tinh chỉnh sau).
FIXER_QUEST_KILL_MIN, FIXER_QUEST_KILL_MAX = 10, 30
FIXER_QUEST_BOSS_MIN, FIXER_QUEST_BOSS_MAX = 0, 2
BOSS_ESCAPE_WEIGHT = 5  # 1 Boss hạ được coi như trừ 5 "id thoát ra" thay vì 1

# 🌫️ Đợt Tràn Ô Nhiễm LAN VÀO NHIỀU KÊNH thật (không chỉ 1 kênh tổng hợp
# bot.apoc_channels) — pool kênh nạn nhân do Admin đăng ký qua /apoc_add_channel, xem
# _announce_spawn() bên dưới. SPAWN_SPREAD_MAX_CHANNELS giới hạn số kênh BỊ lan trong
# CÙNG 1 đợt Spawn (ASSUMPTION, tinh chỉnh sau nếu muốn lan rộng/hẹp hơn).
SPAWN_SPREAD_MAX_CHANNELS = 3


def _split_amount_randomly(total: int, parts: int) -> list[int]:
    """Chia `total` (số quái/Boss) thành `parts` phần nguyên dương NGẪU NHIÊN, tổng vẫn
    đúng bằng `total` — mỗi phần tối thiểu 1 (không có kênh nào nhận 0 nếu đã được chọn
    lan vào). Dùng để chia đều 1 cách ngẫu nhiên số quái xuất hiện ở TỪNG kênh trong
    danh sách kênh bị lan của 1 đợt Spawn."""
    parts = max(1, min(parts, total))
    shares = [1] * parts
    for _ in range(total - parts):
        shares[random.randrange(parts)] += 1
    random.shuffle(shares)
    return shares


def _parse_channel_mentions(ctx: commands.Context, text: str) -> list[discord.abc.GuildChannel]:
    """Bóc TOÀN BỘ tag `#kênh` (dạng `<#123456789012345678>`) có trong `text` -> danh
    sách kênh thật trong CÙNG guild với `ctx` — dùng cho `apoc_add_channel`/
    `apoc_remove_channel` để add/remove NHIỀU kênh trong 1 lệnh (gõ tay `#a #b #c` liền
    nhau), thay vì bị giới hạn 1 kênh/lệnh như dùng tham số kiểu `discord.TextChannel`
    cũ (kiểu đó ép Slash Command dùng dropdown channel-picker RIÊNG của Discord client —
    dropdown đó tự Discord giới hạn số kênh hiện ra, KHÔNG phải do bot hay font chữ).

    CHỈ nhận `discord.TextChannel`/`discord.Thread` (loại kênh thật sự gửi tin nhắn
    được, khớp ĐÚNG kiểu mà bot.apoc_spawn_channels dùng để .send() lúc lan Spawn) — bỏ
    qua ID không hợp lệ/không tồn tại/sai loại thay vì lỗi cả lệnh, để 1 tag gõ nhầm
    không chặn mất các tag đúng còn lại trong CÙNG lệnh. Trả về list ĐÃ loại trùng,
    giữ nguyên thứ tự xuất hiện trong `text`."""
    seen_ids: set[int] = set()
    result: list[discord.abc.GuildChannel] = []
    for cid_str in re.findall(r"<#(\d+)>", text):
        cid = int(cid_str)
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        channel = ctx.guild.get_channel(cid) if ctx.guild else None
        if isinstance(channel, (discord.TextChannel, discord.Thread)):
            result.append(channel)
    return result


# =================================================================
# 🔁 ROLE TRANSITION KHI is_corrupted ĐỔI TRẠNG THÁI — CỐ Ý để module-level (KHÔNG phải
# method của ApocalypseCog) để cogs/combat.py import và gọi TRỰC TIẾP được, giống cách
# combat.py đã `from cogs.apocalypse import BOSS_ESCAPE_WEIGHT` — tránh phải gọi ngược
# qua 1 instance Cog khác (bot.get_cog() có thể trả None nếu Cog chưa nạp xong) và tránh
# nhân đôi logic role Fixer/Cấp Ăn Mòn ở 2 nơi.
#
# QUY TẮC (1 người tại 1 THỜI ĐIỂM chỉ mang ĐÚNG 1 bộ danh xưng hiển thị — HOẶC là
# Fixer/Grade/Color Fixer, HOẶC là 1 thực thể Ăn Mòn có Cấp/Nhãn Quản Thúc, KHÔNG mang
# cả 2 cùng lúc — dữ liệu GỐC fixer_certificates/fixer_grades_achieved/
# fixer_color_fixers KHÔNG BAO GIỜ bị xoá bởi các hàm này, chỉ role Discord hiển thị bị
# gỡ/trả lại):
#   - VỪA rơi vào Ăn Mòn (False -> True): gỡ role Fixer chung + toàn bộ role Grade đang
#     có + role Color Fixer (chung lẫn riêng) -> gán role Cấp (Zayin..Aleph) + Nhãn Quản
#     Thúc (Safe..Apollyon) tương ứng Grade/Color Fixer tốt nhất của họ.
#   - VỪA THOÁT Ăn Mòn (True -> False, qua respawn 7 ngày/thanh tẩy/Thoát Ăn Mòn Hàng
#     Loạt/Admin restore-test): gỡ TOÀN BỘ role Cấp + Nhãn Quản Thúc (gồm cả Aleph/
#     Apollyon — cùng 1 cơ chế, không xử lý riêng) -> TRẢ LẠI đúng role Fixer/Grade/Color
#     Fixer theo dữ liệu gốc.
# =================================================================
async def _add_role(member: discord.Member, role_id: int) -> bool:
    if not role_id:
        return False
    role = member.guild.get_role(role_id)
    if role is None or role in member.roles:
        return False
    try:
        await member.add_roles(role, reason="Tự động — hệ thống Fixer/Ăn Mòn")
        return True
    except (discord.Forbidden, discord.HTTPException):
        return False


async def _remove_role(member: discord.Member, role_id: int) -> bool:
    if not role_id:
        return False
    role = member.guild.get_role(role_id)
    if role is None or role not in member.roles:
        return False
    try:
        await member.remove_roles(role, reason="Tự động — hệ thống Fixer/Ăn Mòn")
        return True
    except (discord.Forbidden, discord.HTTPException):
        return False


async def sync_corrosion_tier_roles(bot, member: discord.Member) -> None:
    """Bản module-level của ApocalypseCog._sync_corrosion_tier_roles() (method bên dưới
    giờ chỉ delegate lại đây) — CHỈ gán role Cấp/Nhãn nếu member ĐANG là thực thể Ăn Mòn.
    Xem core/corrosion_tiers.py cho toàn bộ quy tắc ánh xạ Grade -> Cấp -> Nhãn."""
    state = getattr(bot, "corrosion_states", {}).get(member.id)
    if state is None or not state.is_corrupted:
        return
    tier = entity_tier(bot, member.id)
    if tier is None:
        return
    containment = containment_class_for_tier(tier)
    await _add_role(member, gcfg.get_role_id(bot, member.guild.id, "corrosion_tier", tier))
    await _add_role(member, gcfg.get_role_id(bot, member.guild.id, "corrosion_class", containment))


async def _sync_fixer_grade_role(bot, member: discord.Member) -> None:
    """✅ ĐỔI HÀNH VI: trước đây mỗi Grade từng đạt đều CỘNG THÊM 1 role riêng, không role
    nào bị thu hồi (VD đạt cả Grade 9 lẫn Grade 8 thì giữ NGUYÊN cả 2 role cùng lúc) —
    giờ CHỈ giữ ĐÚNG 1 role: role của Grade TỐT NHẤT (số thấp nhất) member từng đạt
    (bot.fixer_certificates/best_grade()), gỡ role của MỌI Grade khác member từng có
    (kể cả Grade thấp hơn đạt trước đó). ⚠️ Dữ liệu LỊCH SỬ (bot.fixer_grades_achieved —
    toàn bộ Grade từng đạt) KHÔNG bị đụng/xoá gì — chỉ role Discord hiển thị gọn lại còn
    đúng 1 cái, giống hệt cách Cấp Ăn Mòn (Zayin..Aleph) chỉ hiện 1 role tại 1 thời điểm.
    Không làm gì nếu member chưa từng đạt Grade nào."""
    achieved = getattr(bot, "fixer_grades_achieved", {}).get(member.id, set())
    if not achieved:
        return
    best = best_grade(achieved)
    for grade in config.FIXER_GRADE_ROLE_IDS:  # 1..9 — chỉ dùng để biết danh sách Grade, ID thật tra qua gcfg bên dưới.
        role_id = gcfg.get_role_id(bot, member.guild.id, "fixer_grade", str(grade))
        if grade == best:
            await _add_role(member, role_id)
        else:
            await _remove_role(member, role_id)


async def _strip_fixer_roles(bot, member: discord.Member) -> None:
    """Gỡ TOÀN BỘ role 'danh xưng Fixer' hiển thị (chung + từng Grade đang có + Color
    Fixer chung/riêng) — dữ liệu gốc (fixer_certificates/fixer_grades_achieved/
    fixer_color_fixers) KHÔNG bị đụng, chỉ gỡ role Discord hiển thị."""
    await _remove_role(member, gcfg.get_role_id(bot, member.guild.id, "fixer"))
    for grade in config.FIXER_GRADE_ROLE_IDS:
        await _remove_role(member, gcfg.get_role_id(bot, member.guild.id, "fixer_grade", str(grade)))
    await _remove_role(member, gcfg.get_role_id(bot, member.guild.id, "color_fixer"))
    personal_role_id = get_color_fixer_role_id(bot, member.id)
    if personal_role_id:
        await _remove_role(member, personal_role_id)


async def _strip_corrosion_tier_roles(bot, member: discord.Member) -> None:
    """Gỡ TOÀN BỘ role Cấp Ăn Mòn (Zayin..Aleph) + Nhãn Quản Thúc (Safe..Apollyon) —
    kể cả Aleph/Apollyon, dùng CHUNG 1 vòng lặp, không xử lý riêng lẻ."""
    for tier in config.CORROSION_TIER_ROLE_IDS:
        await _remove_role(member, gcfg.get_role_id(bot, member.guild.id, "corrosion_tier", tier))
    for cls_key in config.CORROSION_CONTAINMENT_ROLE_IDS:
        await _remove_role(member, gcfg.get_role_id(bot, member.guild.id, "corrosion_class", cls_key))


# =================================================================
# ☣️ ROLE ☣️ CÁ NHÂN RIÊNG cho Color Fixer LÚC ĐANG ĂN MÒN — CƠ CHẾ THỨ 2, độc lập với
# cơ chế role CHUNG (COLOR_FIXER_ROLE_ID <-> CORROSION_TIER_ROLE_IDS["aleph"]/
# CORROSION_CONTAINMENT_ROLE_IDS["apollyon"], xem sync_corrosion_tier_roles() +
# _strip_fixer_roles()/_restore_fixer_roles() ở trên — KHÔNG đụng gì tới cơ chế đó).
#
# Ở đây là CẶP RIÊNG thứ 2, cấp độ CÁ NHÂN, chỉ áp dụng cho Color Fixer:
#   - role_id (🎨, xem core/fixer.py)            <-> hiện khi Color Fixer KHÔNG Ăn Mòn
#   - corrosion_role_id (☣️, module này)          <-> hiện khi Color Fixer ĐANG Ăn Mòn
# 2 role này ẩn/hiện ĐỐI XỨNG nhau, y hệt tinh thần cặp role CHUNG ở trên, nhưng đây là
# role DO TỪNG NGƯỜI tự đặt tên/màu riêng qua /fixer_color_customize — không dùng
# chung 1 role cho mọi Color Fixer.
#
# Role ☣️ được tạo TRỄ — CHỈ tạo ở lần đầu tiên Color Fixer đó THẬT SỰ rơi vào Ăn Mòn
# (hoặc lúc /fixer_color_grant nếu người được phong ĐANG SẴN Ăn Mòn) — không tạo trước
# lúc /fixer_color_grant như role 🎨, để đỡ tốn role Discord nếu họ không bao giờ Ăn Mòn.
# =================================================================
async def _sync_color_fixer_corrosion_role(bot, member: discord.Member) -> None:
    """Gán role ☣️ cá nhân cho Color Fixer ĐANG Ăn Mòn — tự tạo (guild.create_role) nếu
    đây là lần đầu tiên (corrosion_role_id chưa có, hoặc role cũ đã bị xoá khỏi server).
    Không làm gì nếu member KHÔNG phải Color Fixer (Fixer Grade thường không có role
    riêng lúc Ăn Mòn, chỉ dùng chung CORROSION_TIER_ROLE_IDS như bình thường)."""
    if not is_color_fixer(bot, member.id):
        return
    role_id = get_color_fixer_corrosion_role_id(bot, member.id)
    role = member.guild.get_role(role_id) if role_id else None
    if role is None:
        try:
            role = await member.guild.create_role(
                name=f"☣️ {member.display_name}",
                colour=discord.Colour.dark_red(),
                reason=f"Role Ăn Mòn riêng cho Color Fixer {member.display_name}",
            )
        except (discord.Forbidden, discord.HTTPException):
            return  # Thiếu quyền Manage Roles -> bỏ qua, không crash, thử lại lần sau.
        set_color_fixer_corrosion_role_id(bot, member.id, role.id)
    await _add_role(member, role.id)


async def _strip_color_fixer_corrosion_role(bot, member: discord.Member) -> None:
    """Gỡ role ☣️ cá nhân (nếu có) — gọi khi Color Fixer VỪA thoát Ăn Mòn, đối xứng với
    _sync_color_fixer_corrosion_role(). Role KHÔNG bị xoá khỏi server, chỉ gỡ khỏi
    member — role_id vẫn được giữ lại trong core/fixer.py để dùng lại lần Ăn Mòn kế
    tiếp mà không phải tạo mới."""
    role_id = get_color_fixer_corrosion_role_id(bot, member.id)
    if role_id:
        await _remove_role(member, role_id)


async def _restore_fixer_roles(bot, member: discord.Member) -> None:
    """Trả lại ĐÚNG role Fixer/Grade/Color Fixer member ĐÁNG có theo dữ liệu gốc
    (fixer_certificates/fixer_grades_achieved/fixer_color_fixers) — gọi NGAY sau khi
    thoát Ăn Mòn, đối xứng với _strip_fixer_roles(). ✅ Role Grade CHỈ còn 1 cái (Grade
    tốt nhất) — xem _sync_fixer_grade_role()."""
    if member.id in getattr(bot, "fixer_certificates", {}):
        await _add_role(member, gcfg.get_role_id(bot, member.guild.id, "fixer"))
    await _sync_fixer_grade_role(bot, member)
    if is_color_fixer(bot, member.id):
        await _add_role(member, gcfg.get_role_id(bot, member.guild.id, "color_fixer"))
        personal_role_id = get_color_fixer_role_id(bot, member.id)
        if personal_role_id:
            await _add_role(member, personal_role_id)


async def on_became_corrupted(bot, member: discord.Member) -> None:
    """Cog (apocalypse.py HOẶC combat.py) gọi hàm này ngay khi phát hiện 1 người VỪA
    chuyển is_corrupted: False -> True (qua /pray, bị lây trong World Corrosion Battle,
    hoặc Admin ép test) — xử lý ĐẦY ĐỦ 1 lượt chuyển trạng thái: gán CORRUPTED_ROLE_ID,
    gỡ role Fixer/Grade/Color Fixer, gán role Cấp/Nhãn Quản Thúc tương ứng."""
    await _add_role(member, gcfg.get_role_id(bot, member.guild.id, "corrupted"))
    await _strip_fixer_roles(bot, member)
    await sync_corrosion_tier_roles(bot, member)
    await _sync_color_fixer_corrosion_role(bot, member)  # role ☣️ cá nhân (Color Fixer)


async def on_left_corrosion(bot, member: discord.Member) -> None:
    """Đối xứng với on_became_corrupted() — gọi khi 1 người VỪA chuyển is_corrupted:
    True -> False (respawn 7 ngày, được thanh tẩy, Thoát Ăn Mòn Hàng Loạt, hoặc Admin
    restore/test): gỡ CORRUPTED_ROLE_ID + Cấp/Nhãn Quản Thúc, TRẢ LẠI role Fixer/Grade/
    Color Fixer gốc."""
    await _remove_role(member, gcfg.get_role_id(bot, member.guild.id, "corrupted"))
    await _strip_corrosion_tier_roles(bot, member)
    await _strip_color_fixer_corrosion_role(bot, member)  # gỡ role ☣️ cá nhân (Color Fixer)
    await _restore_fixer_roles(bot, member)  # trả lại role 🎨 cá nhân (Color Fixer)


class ApocalypseCog(commands.Cog):
    """Cog cho hệ thống Đợt Tràn Ô Nhiễm, Chứng Chỉ Fixer, và Cầu Nguyện/Ăn Mòn."""

    def __init__(self, bot):
        self.bot = bot
        if not hasattr(bot, "world_event_state"):
            bot.world_event_state = {}       # {guild_id: WorldEventState}
        if not hasattr(bot, "apoc_channels"):
            bot.apoc_channels = {}            # {guild_id: channel_id}
        if not hasattr(bot, "apoc_spawn_channels"):
            bot.apoc_spawn_channels = {}      # {guild_id: [channel_id, ...]} — pool kênh
            # THẬT SỰ bị quái lan vào mỗi đợt Spawn, xem /apoc_add_channel + _announce_spawn().
            # ⚠️ core/storage.py cần lưu THÊM key này xuống save_state.json (tương tự
            # apoc_channels) nếu muốn pool sống sót qua restart bot — kiểm tra lại nếu
            # danh sách kênh bị reset về rỗng sau mỗi lần restart.
        if not hasattr(bot, "apoc_active_mobs"):
            bot.apoc_active_mobs = {}         # {channel_id: [ChannelMob, ...]} — BỂ CHỜ
            # quái/Boss ĐÃ thoát ra nhưng CHƯA ai `/apoc_engage`, xem core/apoc_mobs.py.
            # Một khi đã engage, danh sách này bị RÚT KHỎI đây và "sống" thật trong
            # bot.active_dungeons[channel_id] (DungeonRun, is_apoc_encounter=True). CHỦ Ý
            # KHÔNG persist (giống active_battles/active_dungeons ở main.py) — xem
            # docstring core/apoc_mobs.py để biết lý do restart mất bể chờ này KHÔNG ảnh
            # hưởng escaped_count.
        if not hasattr(bot, "apoc_mob_wait_start"):
            bot.apoc_mob_wait_start = {}      # {channel_id: float (time.time())} — mốc
            # giờ bắt đầu ĐẾM chờ engage của bể chờ đó, dùng bởi
            # core/apoc_idle.py::tick_apoc_waiting_pools() để biết khi nào hết
            # WAIT_ENGAGE_SECONDS (300s) mà vẫn chưa ai `/apoc_engage` -> tự chọn 1 nạn
            # nhân ngẫu nhiên trong server, tự engage hộ. CHỦ Ý KHÔNG persist (giống
            # apoc_active_mobs ở trên) — mất mốc giờ sau restart chỉ khiến bộ đếm của
            # kênh đó tính lại từ đầu ở lượt quét kế tiếp, không gây lỗi gì.
        if not hasattr(bot, "active_dungeons"):
            bot.active_dungeons = {}          # {channel_id: DungeonRun} — dùng CHUNG với
            # cogs/dungeon.py/cogs/combat.py (KHÔNG khởi tạo riêng bản thứ 2!) —
            # `/apoc_engage` tự tạo 1 phiên ở đây (is_apoc_encounter=True) khi có người
            # vào trận với quái thoát ra thật.
        if not hasattr(bot, "fixer_trials"):
            bot.fixer_trials = {}             # {user_id: FixerTrialState}
        if not hasattr(bot, "fixer_certificates"):
            bot.fixer_certificates = {}       # {user_id: grade(int) — Grade TỐT NHẤT từng đạt}
        if not hasattr(bot, "fixer_grades_achieved"):
            bot.fixer_grades_achieved = {}    # {user_id: set[int] — TOÀN BỘ Grade từng đạt}
        if not hasattr(bot, "fixer_quests"):
            bot.fixer_quests = {}             # {user_id: dict}
        if not hasattr(bot, "corrosion_states"):
            bot.corrosion_states = {}         # {user_id: CorrosionState}
        if not hasattr(bot, "corrosion_test_backups"):
            bot.corrosion_test_backups = {}   # {user_id: dict snapshot} — ĐÃ lưu xuống
            # save_state.json qua core/storage.py, sống sót qua restart bot.
        if not hasattr(bot, "apoc_test_backups"):
            bot.apoc_test_backups = {}        # {guild_id: dict snapshot} — tương tự.

        # Nếu bot vừa restart mà vẫn còn backup CHƯA được Admin restore từ phiên trước
        # -> dữ liệu HIỆN TẠI của những người/server đó đang là giá trị TEST, không phải
        # thật. Cảnh báo ngay ra console để Admin biết mà xử lý sớm, tránh nhầm lẫn.
        if bot.corrosion_test_backups or bot.apoc_test_backups:
            print(
                "⚠️ [Apocalypse] Phát hiện phiên TEST dở dang từ TRƯỚC lần restart này — "
                f"{len(bot.corrosion_test_backups)} người đang test Ăn Mòn, "
                f"{len(bot.apoc_test_backups)} server đang test Tận Thế CHƯA được restore. "
                "Dữ liệu hiện tại của họ ĐANG là giá trị TEST — dùng /test_sessions_status "
                "rồi /corrosion_admin_restore hoặc /apoc_admin_restore để trả về đúng "
                "trạng thái ban đầu."
            )

        self.spawn_watch_loop.start()

    def cog_unload(self):
        self.spawn_watch_loop.cancel()

    # ---------------------------------------------------------------
    def get_world_state(self, guild_id: int) -> WorldEventState:
        if guild_id not in self.bot.world_event_state:
            self.bot.world_event_state[guild_id] = WorldEventState()
        return self.bot.world_event_state[guild_id]

    def get_corrosion_state(self, user_id: int, role: str) -> CorrosionState:
        if user_id not in self.bot.corrosion_states:
            self.bot.corrosion_states[user_id] = CorrosionState(role)
        return self.bot.corrosion_states[user_id]

    def _member_role(self, member: discord.Member) -> str | None:
        """Trả về ROLE_BACH_TU_TE / ROLE_TIN_DO nếu member có role tương ứng (ưu tiên
        Bạch Tư Tế nếu lỡ có cả 2), None nếu không có role tôn giáo nào."""
        role_ids = {r.id for r in member.roles}
        bach_tu_te_id = gcfg.get_role_id(self.bot, member.guild.id, "bach_tu_te")
        tin_do_id = gcfg.get_role_id(self.bot, member.guild.id, "tin_do")
        if bach_tu_te_id and bach_tu_te_id in role_ids:
            return ROLE_BACH_TU_TE
        if tin_do_id and tin_do_id in role_ids:
            return ROLE_TIN_DO
        return None

    def _has_office_role(self, member: discord.Member) -> bool:
        office_id = gcfg.get_role_id(self.bot, member.guild.id, "fixer_office")
        if not office_id:
            return False
        return any(r.id == office_id for r in member.roles)

    async def _try_add_role(self, member: discord.Member, role_id: int) -> bool:
        """Gán role AN TOÀN — tự bắt lỗi thiếu quyền Manage Roles hoặc role bot thấp hơn
        role_id (Discord sẽ raise Forbidden trong 2 trường hợp đó), KHÔNG làm crash lệnh
        đang chạy. Trả về True nếu gán thành công. (Delegate cho hàm module-level ở đầu
        file — xem đó nếu cần logic dùng chung với cogs/combat.py.)"""
        return await _add_role(member, role_id)

    async def _try_remove_role(self, member: discord.Member, role_id: int) -> bool:
        return await _remove_role(member, role_id)

    async def _sync_corrosion_tier_roles(self, member: discord.Member) -> None:
        """Gán role Cấp Ăn Mòn (Zayin/Teth/He/Waw/Aleph) + role Nhãn Quản Thúc song
        song (Safe/Euclid/Keter/Thaumiel/Apollyon) tương ứng với Grade Fixer TỐT NHẤT
        `member` hiện có — xem core/corrosion_tiers.py cho toàn bộ quy tắc ánh xạ Grade
        -> Cấp -> Nhãn. CHỈ gán nếu `member` ĐANG là thực thể Ăn Mòn
        (bot.corrosion_states[uid].is_corrupted=True); người bình thường KHÔNG có 2 role
        này dù Grade cao tới đâu — KHÔNG có 1 hệ "Final Selection" riêng cho Ăn Mòn,
        thực thể vẫn tự đi qua Final Selection Fixer GỐC (fixer_trial_claim) như bình
        thường để nâng Cấp, gọi hàm này ngay sau đó để đồng bộ role. ✅ Bản thân hàm này
        vẫn CHỈ CỘNG role (không tự gỡ Cấp/Nhãn cũ) — nơi đảm bảo không tích luỹ là Cog
        gọi nó (fixer_trial_claim() giờ LUÔN _strip_corrosion_tier_roles() trước khi gọi
        hàm này, dọn sạch role Cấp/Nhãn cũ dù đang Ăn Mòn hay không, trước khi gán lại
        đúng 1 role hiện tại). (Delegate cho hàm module-level sync_corrosion_tier_roles()
        ở đầu file.)"""
        await sync_corrosion_tier_roles(self.bot, member)

    async def _grant_role(self, member: discord.Member, role_id: int) -> tuple[bool, bool]:
        """Giống `_try_add_role()` nhưng trả thêm cờ `already_had` để phân biệt "vốn dĩ
        ĐÃ có role từ trước" (im lặng, không phải lỗi) với "gán thất bại thật sự" (thiếu
        quyền Manage Roles / role bot xếp thấp hơn role_id trong danh sách Roles) — cần
        thiết cho `/fixer_trial_claim` vì lệnh này giờ có thể được gọi NHIỀU LẦN cho
        CÙNG 1 người (mỗi lần đạt 1 Grade khác nhau), nên role chung FIXER_ROLE_ID rất
        hay rơi vào tình huống "đã có từ lần claim trước" — không nên báo cảnh báo nhầm.
        Trả về (đang_có_role_sau_khi_gọi, đã_có_sẵn_từ_trước)."""
        if not role_id:
            return False, False
        role = member.guild.get_role(role_id)
        if role is None:
            return False, False
        if role in member.roles:
            return True, True
        try:
            await member.add_roles(role, reason="Tự động — hệ thống Fixer/Ăn Mòn")
            return True, False
        except (discord.Forbidden, discord.HTTPException):
            return False, False

    # =================================================================
    # TASK NỀN — tự phát hiện đợt Spawn tới hạn (mỗi 60s, giống autosave_loop) và
    # tự phát hiện respawn Ăn Mòn đã tới hạn (7 ngày sau khi chết trong Ăn Mòn).
    # =================================================================
    @tasks.loop(seconds=60)
    async def spawn_watch_loop(self):
        for guild_id, state in list(self.bot.world_event_state.items()):
            if not is_spawn_due(state):
                continue
            event = roll_spawn_batch(state)
            await self._announce_spawn(guild_id, state, event)

        for user_id, cstate in list(self.bot.corrosion_states.items()):
            if is_respawn_ready(cstate):
                complete_respawn(cstate)
                for guild in self.bot.guilds:
                    member = guild.get_member(user_id)
                    if member is not None:
                        # ☣️➡️✅ Vừa hồi sinh — gỡ CORRUPTED_ROLE_ID + role Cấp/Nhãn
                        # Quản Thúc, TRẢ LẠI role Fixer/Grade/Color Fixer gốc (nếu có).
                        await on_left_corrosion(self.bot, member)
                continue  # vừa respawn -> không cần check purify cùng lượt (đã reset sạch)

            # 🕊️ Thanh Tẩy Thật — người được /pray target:@ai đó chọn thanh tẩy, đủ
            # PURIFY_DELAY_SECONDS (5 phút) kể từ lúc bắt đầu -> tự động thoát Ăn Mòn,
            # KHÔNG cần chờ đủ 7 ngày respawn tự nhiên.
            if is_purify_ready(cstate):
                complete_purify(cstate)
                for guild in self.bot.guilds:
                    member = guild.get_member(user_id)
                    if member is not None:
                        await on_left_corrosion(self.bot, member)

    @spawn_watch_loop.before_loop
    async def _before_spawn_watch(self):
        await self.bot.wait_until_ready()

    async def _announce_spawn(self, guild_id: int, state: WorldEventState, event: dict) -> None:
        channel_id = self.bot.apoc_channels.get(guild_id)
        channel = self.bot.get_channel(channel_id) if channel_id else None
        if channel is None:
            return  # Admin chưa /apoc_set_channel -> chỉ âm thầm cộng số, không thông báo

        kind_label = "🔥 BOSS" if event["kind"] == "boss" else "👹 Quái"
        desc = (
            f"**{event['amount']}** {kind_label} vừa thoát ra khỏi Dungeon, tràn vào các kênh!\n"
            f"Tích luỹ hiện tại: **{state.escaped_count}/{state.threshold}** "
            f"(**{progress_percent(state)}%**)"
        )
        color = COLOR_APOC
        if event.get("apocalypse_triggered"):
            desc += "\n\n🟠 **TẬN THẾ ĐÃ KÍCH HOẠT!** Phải dọn sạch quái thoát ra trước khi quá muộn..."
        if event.get("corrosion_rain_triggered"):
            desc += "\n\n⚫ **CƠN MƯA ĂN MÒN ĐÃ XẢY RA — THẾ GIỚI CHÍNH THỨC BƯỚC VÀO HẬU TẬN THẾ.**"
            color = 0x000000

        embed = discord.Embed(title="⚠️ Đợt Tràn Ô Nhiễm", description=desc, color=color)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass

        # 🌫️ LAN THẬT vào nhiều kênh ngẫu nhiên trong pool (bot.apoc_spawn_channels) —
        # trước đây "tràn vào các kênh" chỉ là chữ mô tả trong embed tổng hợp, KHÔNG có
        # gì thực sự xảy ra ở các kênh khác. Giờ mỗi đợt Spawn sẽ CHỌN NGẪU NHIÊN 1-3
        # kênh trong pool (tối đa SPAWN_SPREAD_MAX_CHANNELS), CHIA NGẪU NHIÊN số quái/
        # Boss của đợt đó cho các kênh được chọn, và gửi 1 embed riêng vào TỪNG kênh.
        await self._spread_spawn_to_channels(guild_id, event, kind_label)

        try:
            save_state(self.bot)
        except Exception:
            pass

    async def _spread_spawn_to_channels(self, guild_id: int, event: dict, kind_label: str) -> None:
        """Lan `event['amount']` quái/Boss vào 1-3 kênh NGẪU NHIÊN lấy từ
        bot.apoc_spawn_channels[guild_id] (pool do Admin đăng ký qua /apoc_add_channel).
        Nếu pool rỗng (chưa đăng ký kênh nào) -> im lặng bỏ qua, KHÔNG fallback gửi vào
        toàn bộ kênh của server (tránh spam/vi phạm quyền kênh Admin không muốn dùng).

        🌫️ (ĐÃ NÂNG CẤP) Không còn CHỈ là dòng chữ mô tả — mỗi kênh được chọn giờ NHẬN
        THẬT các ChannelMob (core/apoc_mobs.py) chờ trong bot.apoc_active_mobs[channel_id].
        Ai cũng dùng `/apoc_engage` NGAY TẠI kênh đó (solo hoặc tag đồng đội như
        `/dungeon`) để vào trận THẬT với ĐÚNG engine Dungeon — hạ gục sẽ tự trừ
        escaped_count VÀ cộng tiến độ Fixer Trial/Quest Office đang có (xem
        apoc_engage() bên dưới)."""
        pool = list(dict.fromkeys(self.bot.apoc_spawn_channels.get(guild_id, [])))
        if not pool:
            return

        amount = max(1, event["amount"])
        is_boss = event["kind"] == "boss"
        k = random.randint(1, min(SPAWN_SPREAD_MAX_CHANNELS, len(pool), amount))
        chosen_ids = random.sample(pool, k)
        shares = _split_amount_randomly(amount, k)

        # 🎯 Sinh TOÀN BỘ `amount` con của đợt này CÙNG 1 LẦN với
        # total_weight=event["contribution"] (số điểm ĐÚNG đã cộng vào escaped_count lúc
        # roll_spawn_batch()) — core/apoc_mobs.py::spawn_mobs() sẽ tự chia trọng số ĐỀU
        # cho từng con (xem _distribute_weight()), rồi ta CHIA LẠI đúng list đã tạo cho
        # từng kênh theo `shares` (KHÔNG gọi spawn_mobs() riêng cho mỗi kênh với 1
        # total_weight tách lẻ nữa — làm vậy dễ lệch tổng do làm tròn nhiều lần). Nhờ đó
        # dọn sạch TẤT CẢ quái/Boss của đợt Spawn này (dù rải rác nhiều kênh khác nhau)
        # sẽ trừ escaped_count ĐÚNG CHÍNH XÁC bằng contribution đã cộng, KHÔNG còn dư lại
        # điểm nào (khác hành vi cũ: mỗi con chỉ trừ cố định 1/5, luôn ít hơn nhiều so
        # với contribution thật tính theo % threshold).
        all_mobs = spawn_mobs(amount, is_boss, total_weight=event.get("contribution"))

        idx = 0
        for channel_id, share in zip(chosen_ids, shares):
            channel_mobs = all_mobs[idx: idx + share]
            idx += share

            target = self.bot.get_channel(channel_id)
            if target is None:
                continue

            self.bot.apoc_active_mobs.setdefault(channel_id, []).extend(channel_mobs)

            spread_embed = discord.Embed(
                title="☣️ Quái Tràn Vào Kênh Này!",
                description=(
                    f"**{share}** {kind_label} vừa xuất hiện tại đây.\n"
                    f"Dùng `/apoc_engage` NGAY TẠI kênh này (solo hoặc `teammates:@A @B` như "
                    f"`/dungeon`) để vào trận THẬT — Skill/EGO/phản đòn như Dungeon, hạ gục sẽ tự "
                    f"trừ Đợt Tràn Ô Nhiễm, VÀ cộng tiến độ Quest Office/Trial Fixer đang có "
                    f"(nếu bạn đang giữ 1 trong 2)!"
                ),
                color=COLOR_APOC,
            )
            try:
                await target.send(embed=spread_embed)
            except discord.HTTPException:
                continue

    # =================================================================
    # LỆNH ADMIN — điều khiển Đợt Tràn Ô Nhiễm
    # =================================================================
    @commands.command(name="apoc_start", help="[ADMIN] Kích hoạt 1 Đợt Tràn Ô Nhiễm mới.")
    @commands.has_permissions(administrator=True)
    async def apoc_start(self, ctx: commands.Context):
        state = self.get_world_state(ctx.guild.id)
        if state.world_phase == PHASE_POST_APOCALYPSE:
            return await ctx.send(
                "❌ Server đang ở trạng thái **Hậu Tận Thế** — dùng `/apoc_reset` trước nếu muốn chơi lại từ đầu.",
                ephemeral=True,
            )
        threshold = start_wave(state)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(embed=discord.Embed(
            title="⚠️ Đợt Tràn Ô Nhiễm Bắt Đầu!",
            description=(
                f"Ngưỡng Tận Thế đợt này: **{threshold}** id thoát ra cùng lúc.\n"
                f"Cứ 1-2 tiếng sẽ có 1 đợt Spawn (5-10 quái hoặc 1-2 Boss). "
                f"Dùng `/apoc_set_channel` để nhận thông báo tổng hợp mỗi đợt, và "
                f"`/apoc_add_channel` để đăng ký thêm kênh THẬT SỰ bị quái lan vào."
            ),
            color=COLOR_APOC,
        ))

    @commands.command(name="apoc_stop", help="[ADMIN] Tạm dừng Đợt Tràn Ô Nhiễm hiện tại.")
    @commands.has_permissions(administrator=True)
    async def apoc_stop(self, ctx: commands.Context):
        state = self.get_world_state(ctx.guild.id)
        stop_wave(state)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send("✅ Đã tạm dừng Đợt Tràn Ô Nhiễm (world_phase giữ nguyên).")

    @commands.command(name="apoc_reset", help="[ADMIN] Reset HOÀN TOÀN trạng thái thế giới (kể cả Hậu Tận Thế).")
    @commands.has_permissions(administrator=True)
    async def apoc_reset(self, ctx: commands.Context):
        state = self.get_world_state(ctx.guild.id)
        force_reset_world(state)

        # 🌫️ Dọn sạch quái THẬT còn sống trong pool kênh của server này — tránh 1 Đợt Tràn
        # MỚI (sau reset) lỡ "thừa hưởng" quái sống sót từ Đợt Tràn CŨ, gây lệch cảm giác
        # (hạ 1 con quái từ đợt trước lại trừ escaped_count của đợt MỚI vừa bắt đầu).
        cleared_channels = set(self.bot.apoc_spawn_channels.get(ctx.guild.id, []))
        main_channel_id = self.bot.apoc_channels.get(ctx.guild.id)
        if main_channel_id:
            cleared_channels.add(main_channel_id)
        ended_encounters = 0
        for channel_id in cleared_channels:
            self.bot.apoc_active_mobs.pop(channel_id, None)
            # Xoá luôn mốc giờ chờ engage (nếu có) — tránh vòng lặp tick_apoc_waiting_pools()
            # lỡ đọc mốc giờ CŨ (thuộc Đợt Tràn vừa bị reset) rồi tự auto-engage cho 1 bể
            # chờ giờ đã RỖNG (vô hại vì hàm đó tự kiểm tra `mobs` rỗng thì bỏ qua, nhưng
            # dọn sạch cho gọn, khỏi để entry mồ côi tồn tại vô nghĩa trong dict).
            self.bot.apoc_mob_wait_start.pop(channel_id, None)
            # 🌫️ Ai đó lỡ đang `/apoc_engage` dở dang (đã thành 1 DungeonRun THẬT trong
            # bot.active_dungeons, is_apoc_encounter=True) khi Admin reset -> ép kết thúc
            # LUÔN trận đó, tránh 1 trận "mồ côi" (escaped_count của nó thuộc Đợt Tràn CŨ
            # đã bị reset) vẫn tiếp tục chiếm kênh vô thời hạn.
            run = self.bot.active_dungeons.get(channel_id)
            if run is not None and getattr(run, "is_apoc_encounter", False):
                del self.bot.active_dungeons[channel_id]
                ended_encounters += 1

        try:
            save_state(self.bot)
        except Exception:
            pass
        note = f" ({ended_encounters} trận `/apoc_engage` dở dang bị buộc kết thúc)" if ended_encounters else ""
        await ctx.send(f"♻️ Đã reset HOÀN TOÀN trạng thái thế giới về Bình Thường (kể cả quái còn sống/đang đánh dở trong kênh){note}.")

    @commands.command(name="apoc_admin_test", help="[ADMIN/TEST] Ép Tận Thế + gán role toàn server, lưu trạng thái gốc để khôi phục.")
    @app_commands.describe(phase="Phase muốn ép tới")
    @app_commands.choices(phase=[
        app_commands.Choice(name="🟠 apocalypse (Cảnh Báo)", value=PHASE_APOCALYPSE),
        app_commands.Choice(name="⚫ post_apocalypse (Cơn Mưa Ăn Mòn)", value=PHASE_POST_APOCALYPSE),
    ])
    @commands.has_permissions(administrator=True)
    async def apoc_admin_test(self, ctx: commands.Context, phase: str = PHASE_POST_APOCALYPSE):
        tan_the_role_id = gcfg.get_role_id(self.bot, ctx.guild.id, "tan_the")
        if not tan_the_role_id:
            return await ctx.send(
                "❌ Server này CHƯA có role Tận Thế — dùng `/server_setup_roles` để tự tạo, "
                "hoặc `/server_role_set` để gán role có sẵn, trước khi dùng lệnh test này.", ephemeral=True,
            )
        guild_id = ctx.guild.id
        if guild_id in self.bot.apoc_test_backups:
            return await ctx.send(
                "⚠️ Server đang có 1 phiên test Tận Thế dở dang — dùng `/apoc_admin_restore` "
                "trước khi test tiếp.", ephemeral=True,
            )

        state = self.get_world_state(guild_id)
        # Lưu NGUYÊN trạng thái thật TRƯỚC khi ép, để restore đúng sau này — kể cả nếu
        # server đang có 1 Đợt Tràn THẬT dang dở (escaped_count/threshold/lịch sử spawn).
        self.bot.apoc_test_backups[guild_id] = world_snapshot_state(state)
        admin_force_phase(state, phase)

        await ctx.send("🧪 [TEST] Đang gán role Tận Thế cho toàn bộ thành viên, có thể mất chút thời gian nếu server đông người...")

        members = [m for m in ctx.guild.members if not m.bot]
        granted = 0
        for member in members:
            if await self._try_add_role(member, tan_the_role_id):
                granted += 1

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="🧪 [TEST] Đã Ép Kích Hoạt Tận Thế",
            description=(
                f"**Phase:** {phase_display(state.world_phase)}\n"
                f"**Đã gán role Tận Thế cho:** {granted}/{len(members)} thành viên "
                f"(số còn lại có thể đã có role từ trước, hoặc bot thiếu quyền/role thứ "
                f"bậc thấp hơn — xem ghi chú `TAN_THE_ROLE_ID` trong config.py).\n\n"
                f"⚠️ Test xong nhớ chạy `/apoc_admin_restore` để gỡ role Tận Thế khỏi toàn "
                f"bộ thành viên VÀ trả world_phase/escaped_count về đúng trạng thái server "
                f"TRƯỚC lúc test — lệnh này KHÔNG tự động gỡ."
            ),
            color=0x000000 if phase == PHASE_POST_APOCALYPSE else COLOR_APOC,
        ))

    @commands.command(name="apoc_admin_restore", help="[ADMIN] Gỡ role Tận Thế khỏi toàn bộ thành viên & khôi phục trạng thái thế giới về trước lúc test.")
    @commands.has_permissions(administrator=True)
    async def apoc_admin_restore(self, ctx: commands.Context):
        guild_id = ctx.guild.id
        backup = self.bot.apoc_test_backups.pop(guild_id, None)
        if backup is None:
            return await ctx.send("❌ Server không có phiên test Tận Thế nào đang chờ khôi phục.", ephemeral=True)

        await ctx.send("♻️ Đang gỡ role Tận Thế khỏi toàn bộ thành viên, có thể mất chút thời gian...")

        removed = 0
        tan_the_role_id = gcfg.get_role_id(self.bot, guild_id, "tan_the")
        if tan_the_role_id:
            for member in ctx.guild.members:
                if member.bot:
                    continue
                if await self._try_remove_role(member, tan_the_role_id):
                    removed += 1

        state = self.get_world_state(guild_id)
        world_restore_state(state, backup)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="♻️ Đã Khôi Phục Trạng Thái Thế Giới",
            description=(
                f"**Đã gỡ role Tận Thế khỏi:** {removed} thành viên\n"
                f"**Phase khôi phục về:** {phase_display(state.world_phase)}\n"
                f"**Tích luỹ khôi phục về:** {state.escaped_count}/{state.threshold}"
            ),
            color=COLOR_APOC,
        ))

    @commands.command(name="apoc_spawn_now", help="[ADMIN] Ép roll ngay 1 đợt Spawn (bỏ qua thời gian chờ).")
    @commands.has_permissions(administrator=True)
    async def apoc_spawn_now(self, ctx: commands.Context):
        state = self.get_world_state(ctx.guild.id)
        if not state.wave_active:
            return await ctx.send("❌ Chưa có Đợt Tràn nào đang hoạt động! Dùng `/apoc_start` trước.", ephemeral=True)
        event = roll_spawn_batch(state)
        await self._announce_spawn(ctx.guild.id, state, event)
        await ctx.send(f"✅ Đã ép roll 1 đợt Spawn: **{event['amount']}** {event['kind']}.")

    @commands.command(name="apoc_set_channel", help="[ADMIN] Đặt kênh nhận thông báo Đợt Spawn.")
    @commands.has_permissions(administrator=True)
    async def apoc_set_channel(self, ctx: commands.Context, channel: discord.TextChannel = None):
        target = channel or ctx.channel
        self.bot.apoc_channels[ctx.guild.id] = target.id
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Sẽ thông báo Đợt Spawn tại {target.mention}.")

    @commands.command(
        name="apoc_add_channel",
        help="[ADMIN] Thêm 1 HOẶC NHIỀU kênh cùng lúc vào pool BỊ QUÁI LAN VÀO ngẫu nhiên mỗi đợt Spawn.",
    )
    @app_commands.describe(channels="Tag (#kênh) NHIỀU kênh liền nhau cách bởi dấu cách, hoặc bỏ trống = kênh đang gõ lệnh")
    @commands.has_permissions(administrator=True)
    async def apoc_add_channel(self, ctx: commands.Context, *, channels: str = ""):
        # Nhận text tự do thay vì kiểu discord.TextChannel cố định — vừa cho phép add
        # NHIỀU kênh trong 1 lệnh (tag liên tiếp #a #b #c), vừa lách được giới hạn dropdown
        # channel-picker riêng của Discord client (chỉ hiện được 1 phần danh sách kênh,
        # không phải do bot/font) vì giờ gõ trực tiếp #kênh không cần mở dropdown đó nữa.
        targets = _parse_channel_mentions(ctx, channels)
        if not targets:
            targets = [ctx.channel]

        pool = self.bot.apoc_spawn_channels.setdefault(ctx.guild.id, [])
        added, already = [], []
        for target in targets:
            if target.id in pool:
                already.append(target)
                continue
            pool.append(target.id)
            added.append(target)

        try:
            save_state(self.bot)
        except Exception:
            pass

        lines = []
        if added:
            lines.append("✅ Đã thêm: " + ", ".join(t.mention for t in added))
        if already:
            lines.append("⚠️ Đã có sẵn trong pool (bỏ qua): " + ", ".join(t.mention for t in already))
        lines.append(f"📊 Pool hiện có **{len(pool)}** kênh.")
        await ctx.send("\n".join(lines))

    @commands.command(
        name="apoc_remove_channel",
        help="[ADMIN] Gỡ 1 HOẶC NHIỀU kênh cùng lúc khỏi pool bị quái lan vào.",
    )
    @app_commands.describe(channels="Tag (#kênh) NHIỀU kênh liền nhau cách bởi dấu cách, hoặc bỏ trống = kênh đang gõ lệnh")
    @commands.has_permissions(administrator=True)
    async def apoc_remove_channel(self, ctx: commands.Context, *, channels: str = ""):
        targets = _parse_channel_mentions(ctx, channels)
        if not targets:
            targets = [ctx.channel]

        pool = self.bot.apoc_spawn_channels.get(ctx.guild.id, [])
        removed, missing = [], []
        for target in targets:
            if target.id not in pool:
                missing.append(target)
                continue
            pool.remove(target.id)
            removed.append(target)

        try:
            save_state(self.bot)
        except Exception:
            pass

        lines = []
        if removed:
            lines.append("✅ Đã gỡ: " + ", ".join(t.mention for t in removed))
        if missing:
            lines.append("❌ Không có trong pool (bỏ qua): " + ", ".join(t.mention for t in missing))
        lines.append(f"📊 Pool còn lại **{len(pool)}** kênh.")
        await ctx.send("\n".join(lines))

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !apoc_list_channels)
    # để giải phóng 1 slash slot — đây là lệnh Admin XEM pool, chỉ cần lúc setup, không
    # cần gợi ý slash. Xem giải thích chung ở docstring core/monster_materials.py.
    @commands.command(name="apoc_list_channels", help="Xem danh sách kênh đang trong pool bị quái lan vào.")
    async def apoc_list_channels(self, ctx: commands.Context):
        pool = self.bot.apoc_spawn_channels.get(ctx.guild.id, [])
        if not pool:
            return await ctx.send(
                "📭 Pool đang RỖNG — quái sẽ KHÔNG lan vào kênh nào ngoài kênh thông báo "
                "chính. Dùng `/apoc_add_channel` để thêm kênh."
            )
        mentions = []
        for cid in pool:
            ch = self.bot.get_channel(cid)
            mentions.append(ch.mention if ch else f"`(kênh đã xoá — id {cid})`")
        await ctx.send(embed=discord.Embed(
            title="📋 Pool Kênh Bị Quái Lan Vào",
            description="\n".join(mentions),
            color=COLOR_APOC,
        ))

    @commands.command(name="apoc_quest_reduce", help="[ADMIN] Trừ thẳng escaped_count (VD sau khi xác nhận thủ công 1 đợt dọn dẹp).")
    @commands.has_permissions(administrator=True)
    async def apoc_quest_reduce(self, ctx: commands.Context, amount: int):
        state = self.get_world_state(ctx.guild.id)
        remaining = record_quest_kill(state, amount)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Đã trừ **{amount}** — còn lại **{remaining}/{state.threshold}**.")

    @commands.hybrid_command(name="apoc_status", description="Xem trạng thái Đợt Tràn Ô Nhiễm hiện tại của server.")
    async def apoc_status(self, ctx: commands.Context):
        state = self.get_world_state(ctx.guild.id)
        embed = discord.Embed(
            title="🌫️ Trạng Thái Thế Giới",
            description=(
                f"**Phase:** {phase_display(state.world_phase)}\n"
                f"**Đợt đang hoạt động:** {'✅ Có' if state.wave_active else '❌ Không'}\n"
                f"**Tích luỹ:** {state.escaped_count}/{state.threshold} ({progress_percent(state)}%)\n"
            ),
            color=COLOR_APOC,
        )
        if state.spawn_history:
            recent = state.spawn_history[-5:]
            lines = [f"`{e['kind']}` +{e['amount']} lúc {e['at'][:16].replace('T', ' ')}" for e in recent]
            embed.add_field(name="📜 5 Đợt Spawn Gần Nhất", value="\n".join(lines), inline=False)
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="apoc_engage",
        description="Vào trận THẬT (như /dungeon) với quái/Boss thoát ra đang chờ trong kênh này.",
    )
    @app_commands.describe(teammates="Tag (@mention) KHÔNG GIỚI HẠN đồng đội, hoặc bỏ trống để đi solo")
    async def apoc_engage(self, ctx: commands.Context, *, teammates: str = ""):
        await ctx.defer()

        mobs = self.bot.apoc_active_mobs.get(ctx.channel.id)
        if not mobs:
            return await ctx.send(
                "📭 Kênh này hiện KHÔNG có quái/Boss nào đang chờ — chờ đợt Spawn kế tiếp lan "
                "vào đây (Admin đã đăng ký kênh này qua `/apoc_add_channel` chưa?), hoặc dùng "
                "`/apoc_status` để xem tiến độ chung.",
                ephemeral=True,
            )

        if ctx.channel.id in self.bot.active_dungeons:
            return await ctx.send(
                "❌ Kênh này đang có 1 trận Dungeon/Đợt Tràn khác diễn ra rồi — chờ trận đó kết "
                "thúc (hoặc `/quit`) trước khi `/apoc_engage` tiếp.",
                ephemeral=True,
            )

        # Lập team (giống hệt /dungeon) — solo mặc định nếu không tag ai.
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

        party_info = []
        for member in party_members:
            equip_key = self.bot.player_equips.get(member.id)
            if equip_key is None:
                return await ctx.send(f"❌ **{member.display_name}** chưa trang bị id!", ephemeral=True)
            # Hardcore: y hệt /dungeon — cạn Sinh Mệnh Tuần thì KHÔNG được vào trận mới,
            # kể cả trận với quái thoát ra (đánh ở đây cũng tính hình phạt Hardcore y hệt
            # Dungeon thật nếu tử trận, xem cogs/combat.py -> apply_hardcore_death_penalty).
            if is_hardcore_hp_locked(self.bot, member.id):
                return await ctx.send(
                    f"☠️ **{member.display_name}** đã cạn **Sinh Mệnh Tuần** (Hardcore HP) — "
                    f"không thể tham gia cho tới khi sang tuần sau. Dùng `/hardcore_hp` để xem chi tiết.",
                    ephemeral=True,
                )
            party_info.append({"id": member.id, "name": member.display_name, "equip_key": equip_key})

        # Rút TOÀN BỘ bể chờ của kênh này ra khỏi apoc_active_mobs — chúng giờ "sống"
        # thật bên trong DungeonRun (is_apoc_encounter=True), không còn nằm chờ nữa.
        engaged_mobs = self.bot.apoc_active_mobs.pop(ctx.channel.id)
        # Ai đó vừa TỰ TAY engage kịp lúc -> xoá mốc giờ chờ (nếu có), tránh
        # tick_apoc_waiting_pools() ở lượt quét kế tiếp lỡ đọc mốc CŨ (dù bản thân hàm đó
        # cũng đã tự kiểm tra `channel_id in bot.active_dungeons` trước khi làm gì thêm).
        self.bot.apoc_mob_wait_start.pop(ctx.channel.id, None)
        custom_enemies = build_dungeon_enemies(engaged_mobs)

        run = DungeonRun(
            party_info, custom_enemies=custom_enemies,
            # ⭐ Level RIÊNG THEO USER — mirror ĐÚNG wiring của cogs/dungeon.py.
            offense_levels={p["id"]: user_level.get_level(self.bot, p["id"]) for p in party_info},
        )
        # apoc_is_boss_wave dùng cho core/dungeon_battle.py::resolve_turn() suy is_boss
        # kill (xem ghi chú ở đó) — ASSUMPTION: lấy loại của con ĐẦU TIÊN trong bể chờ
        # làm chuẩn cho cả trận (bể chờ thường đồng nhất Boss/quái thường, vì 1 đợt Spawn
        # chỉ sinh ra 1 loại — chỉ pha trộn trong trường hợp hiếm 2 đợt Spawn khác loại
        # cùng rơi trúng kênh này TRƯỚC khi ai engage). Riêng escaped_count vẫn LUÔN được
        # trừ CHÍNH XÁC theo apoc_escape_weight lưu trên TỪNG con (xem cogs/combat.py),
        # không phụ thuộc cờ này.
        run.apoc_is_boss_wave = engaged_mobs[0].is_boss
        self.bot.active_dungeons[ctx.channel.id] = run

        try:
            save_state(self.bot)
        except Exception:
            pass

        party_names = ", ".join(p["name"] for p in party_info)
        embed_start = discord.Embed(
            title="☣️ Giao Chiến Với Đợt Tràn Ô Nhiễm!",
            description=(
                f"**Tổ đội ({len(party_info)} người):** {party_names}\n\n"
                f"Dùng `/attack`, `/skill`, `/block`, `/evade`, `/clash`, `/focus`, `/ego` "
                f"(kèm số quái) y hệt Dungeon để chiến! Dọn sạch quái sẽ tự trừ Đợt Tràn Ô "
                f"Nhiễm VÀ cộng tiến độ Quest Office/Trial Fixer đang có."
            ),
            color=COLOR_APOC,
        )
        from cogs.dungeon import create_enemy_embeds, build_boss_target_view
        enemy_embeds = create_enemy_embeds(run)
        all_embeds = [embed_start] + enemy_embeds
        # 🎯 Boss thoát ra từ Đợt Tràn CŨNG có Phần Thân y hệt Boss Dungeon thường (xem
        # core/apoc_mobs.py::build_dungeon_enemies() -> core/boss_parts.py) -> gắn kèm
        # nút chọn mục tiêu NẾU có, giống hệt cách Dungeon thường làm.
        target_view = build_boss_target_view(run)
        for i in range(0, len(all_embeds), 10):
            is_last = i + 10 >= len(all_embeds)
            if is_last and target_view is not None:
                await ctx.send(embeds=all_embeds[i:i + 10], view=target_view)
            else:
                await ctx.send(embeds=all_embeds[i:i + 10])

    @commands.hybrid_command(
        name="apoc_flee",
        description="Chạy trốn khỏi Đợt Tràn Ô Nhiễm đang đánh dở — LUÔN thành công 100%.",
    )
    async def apoc_flee(self, ctx: commands.Context):
        run = self.bot.active_dungeons.get(ctx.channel.id)
        if run is None or ctx.author.id not in run.players:
            return await ctx.send("❌ Bạn không nằm trong trận nào ở kênh này!", ephemeral=True)

        if not getattr(run, "is_apoc_encounter", False):
            return await ctx.send(
                "❌ Đây là 1 phiên Dungeon THƯỜNG, không phải Đợt Tràn Ô Nhiễm — dùng `/quit` "
                "(bỏ phiếu cả đội) hoặc `/surrender` (rời riêng mình) thay vì `/apoc_flee`.",
                ephemeral=True,
            )

        player = run.players[ctx.author.id]
        if player.get("is_afk"):
            return await ctx.send("❌ Bạn đang AFK! Bấm nút ở cảnh báo trước để tiếp tục.", ephemeral=True)
        if player["hp"] <= 0:
            return await ctx.send("❌ Bạn đã gục ngã — không thể chạy trốn được nữa!", ephemeral=True)

        # 100% thành công — KHÔNG roll gì cả, rời trận NGAY LẬP TỨC. Rút thẳng khỏi
        # run.players (giống cogs/combat.py::surrender() đã làm cho Dungeon thường) —
        # KHÔNG tính là tử trận nên KHÔNG đụng gì tới Sinh Mệnh Tuần (Hardcore HP).
        run.players.pop(ctx.author.id, None)
        run.exit_votes.discard(ctx.author.id)

        if run.players:
            # Còn đồng đội khác trong trận -> họ tiếp tục đánh bình thường, quái/Boss
            # KHÔNG đứng yên (vẫn còn người thật để giao chiến).
            try:
                save_state(self.bot)
            except Exception:
                pass
            return await ctx.send(
                f"🏃 **{ctx.author.display_name}** đã chạy trốn khỏi Đợt Tràn Ô Nhiễm! Những "
                f"đồng đội còn lại tiếp tục chiến đấu."
            )

        # Là người CUỐI CÙNG rời trận -> quái/Boss CÒN SỐNG không biến mất, quay lại
        # đúng trạng thái "đứng chờ" ban đầu (bể chờ apoc_active_mobs) — KHÔNG tấn công
        # ai nữa, KHÔNG bị trừ khỏi escaped_count (chỉ hạ gục THẬT mới trừ, xem
        # cogs/combat.py) -> Đợt Tràn Ô Nhiễm coi như VẪN CÒN đó, chờ ai đó quay lại
        # `/apoc_engage` hoặc bị tick_apoc_waiting_pools() tự chọn nạn nhân ngẫu nhiên
        # sau WAIT_ENGAGE_SECONDS giây (core/apoc_idle.py), y hệt 1 đợt Spawn chưa ai
        # đụng tới.
        survivors = mobs_from_dungeon_enemies(run.enemies)
        del self.bot.active_dungeons[ctx.channel.id]

        if survivors:
            existing = self.bot.apoc_active_mobs.setdefault(ctx.channel.id, [])
            existing.extend(survivors)
            # Xoá mốc giờ chờ cũ (nếu có) để tick_apoc_waiting_pools() tính lại từ đầu
            # cho lượt bể chờ MỚI này — không cộng dồn oan thời gian của lượt trước.
            self.bot.apoc_mob_wait_start.pop(ctx.channel.id, None)
            desc = (
                f"🏃 **{ctx.author.display_name}** đã chạy trốn — không còn ai giao chiến, "
                f"**{len(survivors)}** quái/Boss còn sống đứng lại chờ, KHÔNG tấn công ai. "
                f"Dùng `/apoc_engage` để quay lại đánh tiếp, hoặc chúng sẽ tự chọn 1 nạn nhân "
                f"ngẫu nhiên sau ít lâu nếu không ai đụng tới."
            )
        else:
            desc = f"🏃 **{ctx.author.display_name}** đã chạy trốn — trận đấu kết thúc."

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(title="🏃 Chạy Trốn", description=desc, color=COLOR_APOC))

    @commands.hybrid_command(
        name="apoc_mobs",
        description="Xem quái/Boss thoát ra đang CHỜ (chưa engage) trong kênh này.",
    )
    async def apoc_mobs_status(self, ctx: commands.Context):
        mobs = self.bot.apoc_active_mobs.get(ctx.channel.id, [])
        if not mobs:
            return await ctx.send(
                "📭 Kênh này hiện KHÔNG có quái/Boss nào đang chờ. Dùng `/apoc_status` để xem "
                "tiến độ chung, hoặc kiểm tra `/active_dungeons`-kiểu (nếu đã có ai `/apoc_engage` "
                "rồi thì bể chờ ở đây sẽ RỖNG — quái đang sống trong 1 trận Dungeon thật).",
                ephemeral=True,
            )
        kind_label = "💀 Boss" if mobs[0].is_boss else "👹 Quái"
        lines = [f"• {m.name}" for m in mobs]
        await ctx.send(embed=discord.Embed(
            title=f"☣️ Bể Chờ — {kind_label} ({len(mobs)} con, tổng trọng số {total_escape_weight(mobs)})",
            description=(
                "\n".join(lines) + "\n\nDùng `/apoc_engage` để vào trận (solo hoặc "
                "`teammates:@A @B`)."
            ),
            color=COLOR_APOC,
        ))

    def _is_free_to_engage(self, user_id: int) -> bool:
        """True nếu `user_id` hiện KHÔNG là người chơi trong bất kỳ trận PvP
        (`bot.active_battles`) hay Dungeon/Đợt Tràn (`bot.active_dungeons`) nào đang
        diễn ra, ở BẤT KỲ kênh nào trên server — dùng làm điều kiện "đang rảnh" cho
        `/apoc_takeover` (xem bên dưới), khớp đúng cách `cogs/combat.py::
        find_battle_for_admin_target()` quét chéo kênh cho Admin, viết lại gọn ở đây để
        ApocalypseCog không phải phụ thuộc ngược vào CombatCog."""
        for key in getattr(self.bot, "active_battles", {}):
            if user_id in key[1]:
                return False
        for dungeon in getattr(self.bot, "active_dungeons", {}).values():
            if user_id in dungeon.players:
                return False
        return True

    @commands.hybrid_command(
        name="apoc_takeover",
        description="Thay thế 1 Fixer đang AFK trong Đợt Tràn Ô Nhiễm ở kênh này bằng chính bạn.",
    )
    @app_commands.describe(
        target="[Tuỳ chọn] Tag người đang AFK muốn thay thế — bỏ trống nếu trận chỉ có đúng 1 người đang AFK."
    )
    async def apoc_takeover(self, ctx: commands.Context, target: discord.Member = None):
        await ctx.defer()

        run = self.bot.active_dungeons.get(ctx.channel.id)
        if run is None or not getattr(run, "is_apoc_encounter", False):
            return await ctx.send(
                "❌ Kênh này hiện KHÔNG có Đợt Tràn Ô Nhiễm nào đang diễn ra để thay thế "
                "(quái đã engage phải đang \"sống\" trong 1 trận thật — dùng `/apoc_mobs` "
                "nếu chỉ đang đứng chờ, hoặc `/apoc_engage` nếu chưa ai vào trận).",
                ephemeral=True,
            )

        if ctx.author.id in run.players:
            return await ctx.send("❌ Bạn đang có mặt trong CHÍNH trận này rồi, không cần thay thế ai cả!", ephemeral=True)

        if not self._is_free_to_engage(ctx.author.id):
            return await ctx.send(
                "❌ Bạn đang dở 1 trận PvP/Dungeon khác — thoát trận đó trước (`/quit` hoặc "
                "`/surrender`) rồi mới thay thế được.",
                ephemeral=True,
            )

        # Chỉ được thay thế người ĐANG AFK (is_afk=True) VÀ còn sống — người vẫn đang tự
        # chơi bình thường thì không ai "nhảy vào thay" được. is_afk=True bật lên qua 1
        # trong 2 nguồn: (1) apply_afk_ai() ở core/dungeon_battle.py — im lặng 300s/5
        # phút không hành động (per-person), HOẶC (2) force_ai_action_for() — vừa bị AI
        # đánh hộ do cả team im lặng quá 120s (Đồng Hồ Im Lặng riêng của Đợt Tràn, xem
        # core/apoc_idle.py) — (2) mới được thêm ở bản sửa này, trước đó force_ai_action_for()
        # KHÔNG bật is_afk nên /apoc_takeover từng KHÔNG nhận diện được nhóm người này.
        afk_uids = [uid for uid, p in run.players.items() if p.get("is_afk") and p["hp"] > 0]
        if not afk_uids:
            return await ctx.send(
                "❌ Hiện KHÔNG có ai trong trận đang AFK để thay thế — mọi người vẫn đang tự chơi bình thường.",
                ephemeral=True,
            )

        if target is not None:
            if target.id not in afk_uids:
                return await ctx.send(
                    f"❌ **{target.display_name}** hiện không nằm trong trận này hoặc chưa AFK — "
                    f"chỉ thay thế được người ĐANG AFK.",
                    ephemeral=True,
                )
            old_uid = target.id
        elif len(afk_uids) == 1:
            old_uid = afk_uids[0]
        else:
            names = ", ".join(run.players[uid]["name"] for uid in afk_uids)
            return await ctx.send(
                f"⚠️ Có **{len(afk_uids)}** người đang AFK cùng lúc ({names}) — chỉ rõ ai bằng "
                f"`target:@tên` (VD `/apoc_takeover target:@{run.players[afk_uids[0]]['name']}`).",
                ephemeral=True,
            )

        equip_key = self.bot.player_equips.get(ctx.author.id)
        if equip_key is None:
            return await ctx.send("❌ Bạn chưa trang bị id! Dùng `/equip` trước.", ephemeral=True)

        if is_hardcore_hp_locked(self.bot, ctx.author.id):
            return await ctx.send(
                "☠️ Bạn đã cạn **Sinh Mệnh Tuần** (Hardcore HP) — không thể tham gia cho tới khi "
                "sang tuần sau. Dùng `/hardcore_hp` để xem chi tiết.",
                ephemeral=True,
            )

        old_entry = run.replace_player(old_uid, {
            "id": ctx.author.id, "name": ctx.author.display_name, "equip_key": equip_key,
        })

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="🔄 Thay Người Giữa Trận",
            description=(
                f"**{ctx.author.display_name}** đã nhảy vào thay thế **{old_entry['name']}** đang "
                f"AFK — tiếp tục giao chiến với Đợt Tràn Ô Nhiễm ngay tại kênh này!\n\n"
                f"Dùng `/attack`, `/skill`, `/block`, `/evade`, `/clash`, `/focus`, `/ego` như bình "
                f"thường. Quái/Boss vẫn giữ nguyên HP hiện tại, không hồi máu lại."
            ),
            color=COLOR_APOC,
        ))

    @commands.command(name="test_sessions_status", help="[ADMIN] Xem toàn bộ phiên test Ăn Mòn/Tận Thế đang CHỜ khôi phục về trạng thái ban đầu.")
    @commands.has_permissions(administrator=True)
    async def test_sessions_status(self, ctx: commands.Context):
        lines = []
        for guild_id in self.bot.apoc_test_backups:
            guild = self.bot.get_guild(guild_id)
            lines.append(f"🌫️ Server **{guild.name if guild else guild_id}** — Tận Thế test dở dang -> `/apoc_admin_restore`.")
        for user_id in self.bot.corrosion_test_backups:
            member = ctx.guild.get_member(user_id) if ctx.guild else None
            lines.append(f"☣️ **{member.display_name if member else user_id}** — Ăn Mòn test dở dang -> `/corrosion_admin_restore`.")

        if not lines:
            return await ctx.send("✅ Không có phiên test nào đang chờ khôi phục — mọi trạng thái đều sạch (đúng dữ liệu thật).")
        await ctx.send(embed=discord.Embed(
            title="🧪 Phiên Test Đang Chờ Khôi Phục",
            description="\n".join(lines),
            color=0xE74C3C,
        ))

    # =================================================================
    # CHỨNG CHỈ FIXER
    # =================================================================
    @commands.hybrid_command(name="fixer_trial_start", description="Bắt đầu thử thách Fixer Selection (theo đúng tiến độ 9 -> 1 của bạn).")
    async def fixer_trial_start(self, ctx: commands.Context):
        if ctx.author.id in self.bot.fixer_trials:
            existing = self.bot.fixer_trials[ctx.author.id]
            hint = (
                "\n💡 Đã Thất Bại và muốn thử lại? Dùng `/fixer_trial_abandon` để huỷ lượt này."
                if not existing.alive else
                "\n💡 Muốn bỏ ngang? Dùng `/fixer_trial_abandon`."
            )
            return await ctx.send(
                f"❌ Bạn đang có 1 thử thách dở dang!\n{trial_progress_display(existing)}{hint}",
                ephemeral=True,
            )
        equip_key = self.bot.player_equips.get(ctx.author.id)
        if equip_key is None:
            return await ctx.send("❌ Bạn cần `/equip` 1 Id trước khi bắt đầu thử thách Fixer!", ephemeral=True)

        # Grade luôn đi theo TIẾN ĐỘ TUẦN TỰ của người chơi (9 -> 1), KHÔNG còn roll theo
        # Id đang trang bị nữa — mọi người bình đẳng, bắt đầu từ Grade 9, chỉ được thử
        # Grade khó hơn sau khi ĐÃ đạt đúng Grade liền kề số cao hơn (core/fixer.py::
        # next_trial_grade()).
        achieved = self.bot.fixer_grades_achieved.get(ctx.author.id, set())
        trial = start_trial(equip_key, achieved)
        if trial is None:
            return await ctx.send(
                "🏆 Bạn đã đạt **Grade 1** — hạng cao nhất trong thang Fixer! Không còn Grade "
                "nào để thử thách tiếp nữa.", ephemeral=True,
            )
        self.bot.fixer_trials[ctx.author.id] = trial
        try:
            save_state(self.bot)
        except Exception:
            pass

        tpl = FIXER_GRADE_TEMPLATES[trial.grade]
        embed = discord.Embed(
            title="🩸 Fixer Selection Bắt Đầu",
            description=(
                f"Thử thách của bạn: **Grade {trial.grade}**\n"
                f"🎯 Hạ **{tpl['kill_quota']}** quái thường, **{tpl['boss_quota']}** Boss, "
                f"vượt tới **Tầng {tpl['min_floor']}** trong Dungeon.\n"
                + ("⚠️ **Chết dù chỉ 1 lần trong lúc thử thách = THẤT BẠI NGAY.**" if tpl["last_survivor"]
                   else "Chết giữa thử thách vẫn tính là thất bại — cẩn thận!")
            ),
            color=COLOR_FIXER,
        )
        embed.set_footer(text="Dùng /fixer_trial_status để xem tiến độ, /fixer_trial_claim khi đã đủ điều kiện.")
        await ctx.send(embed=embed)

    @commands.command(name="fixer_trial_mark_death", help="[ADMIN] Đánh dấu 1 người THẤT BẠI thử thách Fixer (dùng ngoài Dungeon — trong Dungeon đã tự động).")
    @commands.has_permissions(administrator=True)
    async def fixer_trial_mark_death(self, ctx: commands.Context, member: discord.Member):
        trial = self.bot.fixer_trials.get(member.id)
        if trial is None:
            return await ctx.send(f"❌ **{member.display_name}** không có thử thách Fixer nào đang diễn ra.", ephemeral=True)
        fixer_record_death(trial)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"💀 Đã đánh dấu thử thách của **{member.display_name}** THẤT BẠI (tử trận giữa chừng).")

    @commands.hybrid_command(name="fixer_trial_status", description="Xem tiến độ thử thách Fixer Selection hiện tại.")
    async def fixer_trial_status(self, ctx: commands.Context):
        trial = self.bot.fixer_trials.get(ctx.author.id)
        if trial is None:
            return await ctx.send("❌ Bạn chưa bắt đầu thử thách nào! Dùng `/fixer_trial_start`.", ephemeral=True)
        desc = trial_progress_display(trial)
        if not trial.alive:
            desc += "\n\n💡 Dùng `/fixer_trial_abandon` để huỷ lượt này và bắt đầu lại."
        await ctx.send(embed=discord.Embed(
            title="📋 Tiến Độ Fixer Selection", description=desc, color=COLOR_FIXER,
        ))

    @commands.hybrid_command(
        name="fixer_trial_abandon",
        description="Huỷ thử thách Fixer đang dở dang (kể cả đã Thất Bại) để bắt đầu lại từ đầu.",
    )
    async def fixer_trial_abandon(self, ctx: commands.Context):
        """Van xả cho trường hợp trial.alive == False (đã chết giữa thử thách) — nếu
        không có lệnh này, check_trial_result() sẽ mãi mãi trả False (xem core/fixer.py)
        nên /fixer_trial_claim không bao giờ pass được nữa, MÀ /fixer_trial_start cũng
        chặn không cho bắt đầu thử thách mới vì bot.fixer_trials[uid] vẫn còn tồn tại ->
        người chơi bị KẸT VĨNH VIỄN không thể thử lại Grade đó. Lệnh này chỉ xoá đúng
        bot.fixer_trials[uid] (tiến độ lượt hiện tại) — KHÔNG đụng gì tới
        bot.fixer_grades_achieved/fixer_certificates, nên Grade đã đạt từ trước không hề
        bị ảnh hưởng. Cũng cho phép huỷ 1 thử thách ĐANG SỐNG (chưa fail) nếu người chơi
        muốn bỏ ngang, giống tinh thần /quit hay /surrender."""
        trial = self.bot.fixer_trials.get(ctx.author.id)
        if trial is None:
            return await ctx.send("❌ Bạn không có thử thách Fixer nào đang dở dang.", ephemeral=True)

        del self.bot.fixer_trials[ctx.author.id]
        try:
            save_state(self.bot)
        except Exception:
            pass

        status_note = "💀 đã **Thất Bại** (tử trận giữa chừng)" if not trial.alive else "⏳ vẫn đang thi (chưa fail)"
        await ctx.send(embed=discord.Embed(
            title="🚪 Đã Huỷ Thử Thách Fixer",
            description=(
                f"Thử thách **Grade {trial.grade}** ({status_note}) đã bị huỷ — toàn bộ tiến độ "
                f"quái/Boss/Tầng của LƯỢT NÀY bị xoá sạch.\n"
                f"📜 Grade bạn đã từng ĐẠT trước đó (nếu có) hoàn toàn KHÔNG bị ảnh hưởng.\n"
                f"Dùng `/fixer_trial_start` để bắt đầu lại — vẫn đúng **Grade {trial.grade}** vì "
                f"đây là Grade kế tiếp theo đúng tiến độ 9→1 của bạn."
            ),
            color=COLOR_FIXER,
        ))

    @commands.hybrid_command(name="fixer_trial_claim", description="Chốt kết quả thử thách nếu đã đủ điều kiện — nhận Chứng Chỉ Fixer.")
    async def fixer_trial_claim(self, ctx: commands.Context):
        trial = self.bot.fixer_trials.get(ctx.author.id)
        if trial is None:
            return await ctx.send("❌ Bạn chưa bắt đầu thử thách nào!", ephemeral=True)
        if not check_trial_result(trial):
            return await ctx.send(
                f"❌ Chưa đủ điều kiện!\n{trial_progress_display(trial)}", ephemeral=True,
            )
        trial.passed = True

        # Ghi nhận Grade vừa đạt vào TOÀN BỘ lịch sử Grade từng đạt (KHÔNG chỉ ghi đè
        # Grade "chính" — mỗi Trial re-roll Grade theo Id đang trang bị lúc bắt đầu, nên
        # 1 người có thể lần lượt đạt nhiều Grade khác nhau qua thời gian). Chứng Chỉ
        # "chính" hiển thị (fixer_certificates) LUÔN là Grade TỐT NHẤT (số thấp nhất)
        # trong toàn bộ lịch sử đó — xem core/fixer.py::best_grade().
        achieved = self.bot.fixer_grades_achieved.setdefault(ctx.author.id, set())
        is_new_grade = trial.grade not in achieved
        achieved.add(trial.grade)
        self.bot.fixer_certificates[ctx.author.id] = best_grade(achieved)
        del self.bot.fixer_trials[ctx.author.id]

        # --- Auto gán role: FIXER_ROLE_ID (chung, "đang là Fixer") LUÔN thử gán. Role
        # Grade: ✅ ĐỔI HÀNH VI — CHỈ giữ 1 role của Grade TỐT NHẤT (best_grade()), role
        # Grade thấp hơn (kể cả Grade vừa đạt lần trước) TỰ ĐỘNG bị gỡ — xem
        # _sync_fixer_grade_role(). Dữ liệu lịch sử fixer_grades_achieved vẫn giữ ĐẦY ĐỦ,
        # chỉ role Discord hiển thị gọn lại còn đúng 1 cái, giống Cấp Ăn Mòn.
        # ✅ ĐÃ VÁ LỖ HỔNG: LUÔN _strip_corrosion_tier_roles() (gỡ SẠCH mọi role Cấp/Nhãn
        # Quản Thúc member đang có) TRƯỚC KHI quyết định gán lại — áp dụng cho CẢ 2
        # trường hợp:
        #   1. Đang Ăn Mòn, vừa nâng Cấp giữa chừng (Grade mới -> Cấp mới cao hơn) — nếu
        #      không dọn trước, role Cấp/Nhãn CŨ (VD Teth/Euclid) sẽ dính chung với Cấp
        #      MỚI (VD Waw/Thaumiel) do sync_corrosion_tier_roles() chỉ CỘNG, không gỡ.
        #   2. KHÔNG Ăn Mòn — dọn sạch bất kỳ role Cấp/Nhãn nào lỡ dính (gán tay bởi
        #      Admin, hoặc sót lại từ 1 lỗi/thao tác trước đó) — người không Ăn Mòn không
        #      bao giờ nên mang role này.
        # ☣️ NGOẠI LỆ hiển thị Fixer/Grade: nếu ctx.author ĐANG là thực thể Ăn Mòn (giờ họ
        # CÓ THỂ tự đi Trial ngay cả lúc đang bị khoá — xem main.py::
        # CORROSION_COMBAT_EXEMPT_COMMANDS), thì KHÔNG hiện role Fixer/Grade — 1 người chỉ
        # mang ĐÚNG 1 bộ danh xưng hiển thị tại 1 thời điểm (xem khối docstring
        # on_became_corrupted()/on_left_corrosion() ở đầu file). Dữ liệu Grade vẫn được
        # ghi nhận ĐẦY ĐỦ vào fixer_grades_achieved ở trên — role Fixer/Grade sẽ TỰ hiện
        # lại khi họ thoát Ăn Mòn (on_left_corrosion()). Grade mới có thể vừa nâng Cấp Ăn
        # Mòn của họ -> đồng bộ role Cấp/Nhãn NGAY (sau khi đã dọn sạch role cũ). ---
        role_ok, role_already = False, False
        author_is_corrupted = False
        if isinstance(ctx.author, discord.Member):
            corrosion_state = getattr(self.bot, "corrosion_states", {}).get(ctx.author.id)
            author_is_corrupted = corrosion_state is not None and corrosion_state.is_corrupted
            await _strip_corrosion_tier_roles(self.bot, ctx.author)
            if author_is_corrupted:
                await self._sync_corrosion_tier_roles(ctx.author)
            else:
                role_ok, role_already = await self._grant_role(
                    ctx.author, gcfg.get_role_id(self.bot, ctx.author.guild.id, "fixer")
                )
                await _sync_fixer_grade_role(self.bot, ctx.author)

        try:
            save_state(self.bot)
        except Exception:
            pass

        desc = f"**{ctx.author.display_name}** vừa đạt **Fixer Grade {trial.grade}**!"
        if not is_new_grade:
            desc += "\n_(Đã từng đạt Grade này từ trước — không có thành tích mới.)_"
        elif len(achieved) > 1:
            desc += (
                f"\n📜 Toàn bộ Grade từng đạt: {', '.join(str(g) for g in sorted(achieved))} "
                f"— role hiển thị chỉ còn **Grade {best_grade(achieved)}** (tốt nhất)."
            )

        if author_is_corrupted:
            desc += (
                "\n☣️ Bạn ĐANG Ăn Mòn nên role Fixer/Grade tạm ẨN — role Cấp/Nhãn Quản "
                "Thúc tương ứng đã được đồng bộ ngay. Role Fixer/Grade sẽ TỰ hiện lại khi "
                "bạn thoát Ăn Mòn (dữ liệu Grade của bạn không hề mất)."
            )
        else:
            warn_parts = []
            if gcfg.get_role_id(self.bot, ctx.author.guild.id, "fixer") and not role_ok and not role_already:
                warn_parts.append("role Fixer chung")
            if warn_parts:
                desc += f"\n⚠️ Không tự gán được: {', '.join(warn_parts)} (kiểm tra quyền Manage Roles / thứ bậc role của bot)."

        await ctx.send(embed=discord.Embed(
            title="🎖️ Chứng Chỉ Fixer — ĐẠT!",
            description=desc,
            color=COLOR_FIXER,
        ))

    @commands.hybrid_command(name="fixer_grade", description="Xem hạng Fixer hiện có (Grade + Color Fixer nếu có).")
    @app_commands.describe(member="Xem hạng của người khác (bỏ trống = xem của bạn)")
    async def fixer_grade(self, ctx: commands.Context, member: discord.Member = None):
        target = member or ctx.author
        grade = self.bot.fixer_certificates.get(target.id)
        if grade is None and not is_color_fixer(self.bot, target.id):
            return await ctx.send(f"**{target.display_name}** chưa có Chứng Chỉ Fixer nào.")
        target_display = color_fixer_display_name(self.bot, target.id, target.display_name)
        text = f"🎖️ **{target_display}** — {fixer_rank_display(self.bot, target.id, grade)}"
        achieved = sorted(self.bot.fixer_grades_achieved.get(target.id, set()))
        if len(achieved) > 1:
            text += (
                f"\n📜 Toàn bộ Grade từng đạt: {', '.join(str(g) for g in achieved)} "
                "_(role Discord chỉ hiện Grade tốt nhất — các Grade thấp hơn vẫn được ghi nhận ở đây nhưng không còn giữ role riêng)_"
            )
        await ctx.send(text)

    @commands.hybrid_command(name="fixer_leaderboard", description="🏆 Bảng Xếp Hạng Fixer của server — xếp theo Grade cao nhất từng đạt.")
    async def fixer_leaderboard(self, ctx: commands.Context):
        if ctx.guild is None:
            return await ctx.send("❌ Lệnh này chỉ dùng được trong server!", ephemeral=True)

        entries = []
        for uid, grade in self.bot.fixer_certificates.items():
            member = ctx.guild.get_member(uid)
            if member is None:
                continue  # Không còn (hoặc chưa từng) ở server này -> bỏ khỏi BXH tại đây
            achieved = sorted(self.bot.fixer_grades_achieved.get(uid, {grade}))
            entries.append((grade, len(achieved), member, achieved))

        if not entries:
            return await ctx.send("📉 Server này chưa có ai đạt Chứng Chỉ Fixer nào.")

        # Grade số càng THẤP càng cao cấp (Grade 1 = khó/mạnh nhất) -> sort tăng dần theo
        # Grade tốt nhất; đồng Grade thì ai đạt NHIỀU Grade khác nhau hơn (đa dạng thử
        # thách) xếp trên; cuối cùng mới xếp theo tên cho ổn định thứ tự.
        entries.sort(key=lambda e: (e[0], -e[1], e[2].display_name.lower()))

        medal = {0: "🥇", 1: "🥈", 2: "🥉"}
        lines = []
        for i, (grade, _count, member, achieved) in enumerate(entries[:15]):
            rank_icon = medal.get(i, f"`#{i + 1}`")
            color_tag = "🎨 " if is_color_fixer(self.bot, member.id) else ""
            display = color_fixer_display_name(self.bot, member.id, member.display_name)
            achieved_str = ", ".join(str(g) for g in achieved)
            lines.append(f"{rank_icon} {color_tag}**{display}** — Grade **{grade}** _(đã đạt: {achieved_str})_")

        embed = discord.Embed(
            title="🏆 Bảng Xếp Hạng Fixer",
            description="\n".join(lines),
            color=COLOR_FIXER,
        )
        footer = "🎨 = Color Fixer · Grade càng THẤP số càng cao cấp (Grade 1 = khó/mạnh nhất)."
        if len(entries) > 15:
            footer = f"...và {len(entries) - 15} Fixer khác. " + footer
        embed.set_footer(text=footer)
        await ctx.send(embed=embed)

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !fixer_weekly_stats)
    # để giải phóng 1 slash slot — bảng thống kê PHỤ (đã có /fixer_leaderboard là bảng
    # xếp hạng chính), ít người cần tra mỗi tuần.
    @commands.command(
        name="fixer_weekly_stats",
        help="📊 Bảng thống kê Quái/Boss các Fixer đã hạ trong TUẦN này (reset mỗi tuần ISO).",
    )
    async def fixer_weekly_stats(self, ctx: commands.Context):
        if ctx.guild is None:
            return await ctx.send("❌ Lệnh này chỉ dùng được trong server!", ephemeral=True)

        # all_weekly_kill_stats() trả TOÀN BỘ server/DM bot có mặt (không tách theo
        # guild vì bot.fixer_weekly_kills không lưu guild_id, chỉ lưu user_id) — lọc lại
        # ở đây theo ctx.guild.members để chỉ hiện đúng người còn ở server này.
        raw_stats = all_weekly_kill_stats(self.bot)
        entries = []
        for uid, (kills, boss_kills) in raw_stats.items():
            member = ctx.guild.get_member(uid)
            if member is None:
                continue
            total = kills + boss_kills
            entries.append((total, kills, boss_kills, member))

        if not entries:
            return await ctx.send("📭 Chưa có ai hạ quái/Boss nào trong Dungeon TUẦN này cả — bảng đang trống.")

        # Xếp theo TỔNG (quái + Boss) giảm dần — nhiều nhất lên đầu; đồng tổng thì ai hạ
        # nhiều Boss hơn xếp trên (Boss khó/nặng hơn quái thường); cuối cùng xếp theo tên
        # cho ổn định thứ tự giữa các lần gọi lệnh.
        entries.sort(key=lambda e: (-e[0], -e[2], e[3].display_name.lower()))

        medal = {0: "🥇", 1: "🥈", 2: "🥉"}
        lines = []
        for i, (total, kills, boss_kills, member) in enumerate(entries[:20]):
            rank_icon = medal.get(i, f"`#{i + 1}`")
            display = color_fixer_display_name(self.bot, member.id, member.display_name)
            lines.append(f"{rank_icon} **{display}** — 👹 {kills} Quái · 👑 {boss_kills} Boss _(tổng {total})_")

        embed = discord.Embed(
            title="📊 Thống Kê Fixer Trong Tuần",
            description="\n".join(lines),
            color=COLOR_FIXER,
        )
        footer = "Tự reset về 0 khi sang tuần ISO mới (Thứ 2) — tính TOÀN BỘ kill trong Dungeon, kể cả Đợt Tràn Ô Nhiễm."
        if len(entries) > 20:
            footer = f"...và {len(entries) - 20} người khác. " + footer
        embed.set_footer(text=footer)
        await ctx.send(embed=embed)

    @commands.command(name="fixer_color_grant", help="[ADMIN] Phong Color Fixer cho 1 người (thủ công, cao hơn Grade 1) — tự tạo role riêng.")
    @commands.has_permissions(administrator=True)
    async def fixer_color_grant(self, ctx: commands.Context, member: discord.Member):
        is_new = grant_color_fixer(self.bot, member.id)

        # ☣️ Nếu member ĐANG là thực thể Ăn Mòn — KHÔNG hiện role Color Fixer (chung lẫn
        # riêng) lên người, giữ đúng quy tắc "1 người chỉ mang 1 bộ danh xưng hiển thị tại
        # 1 thời điểm" (xem docstring on_became_corrupted()/on_left_corrosion() đầu file).
        # Dữ liệu Color Fixer vẫn được ghi (grant_color_fixer() ở trên) — role sẽ TỰ hiện
        # lại khi họ thoát Ăn Mòn.
        corrosion_state = getattr(self.bot, "corrosion_states", {}).get(member.id)
        member_is_corrupted = corrosion_state is not None and corrosion_state.is_corrupted

        role_granted = False
        if not member_is_corrupted:
            role_granted = await self._try_add_role(
                member, gcfg.get_role_id(self.bot, member.guild.id, "color_fixer")
            )

        # Tạo 1 role Discord RIÊNG cho ĐÚNG người này (KHÁC config.COLOR_FIXER_ROLE_ID
        # dùng CHUNG ở trên). ⚠️ FIX: KHÔNG còn chỉ tạo đúng 1 lần lúc is_new=True như
        # bản cũ — bản cũ khiến role bị "kẹt thiếu vĩnh viễn" nếu lần tạo ĐẦU TIÊN thất
        # bại (VD thiếu quyền Manage Roles lúc đó): mọi lần Admin gọi lại lệnh sau đó đều
        # rơi vào is_new=False, không bao giờ thử tạo lại, member CHƯA từng có role riêng
        # dù bị báo "đã là Color Fixer từ trước". Giờ LUÔN kiểm tra role riêng hiện tại
        # (get_color_fixer_role_id) có còn tồn tại THẬT trên server không — thiếu (chưa
        # từng tạo, tạo lỗi trước đó, hoặc role đã bị ai xoá tay khỏi server) thì tự tạo
        # lại NGAY, bất kể đây là lần phong đầu hay Admin gọi lại lệnh cho người cũ.
        # Role vẫn được TẠO dù member đang Ăn Mòn (để họ có sẵn role dùng customize sau
        # này), chỉ KHÔNG add lên người ngay lúc này nếu đang Ăn Mòn.
        existing_role_id = get_color_fixer_role_id(self.bot, member.id)
        existing_role = ctx.guild.get_role(existing_role_id) if existing_role_id else None

        personal_role = None
        personal_role_error = False
        if existing_role is None:
            try:
                personal_role = await ctx.guild.create_role(
                    name=f"🎨 {member.display_name}",
                    colour=discord.Colour.gold(),
                    reason=f"Color Fixer riêng cho {member.display_name} (phong/đồng bộ lại bởi {ctx.author.display_name})",
                )
                if not member_is_corrupted:
                    await member.add_roles(personal_role, reason="Color Fixer — role riêng")
                set_color_fixer_role(self.bot, member.id, personal_role.id)
            except (discord.Forbidden, discord.HTTPException):
                personal_role = None
                personal_role_error = True
        elif not member_is_corrupted and existing_role not in member.roles:
            # Role riêng đã tồn tại thật (không cần tạo lại) nhưng vì lý do gì đó (VD lỗi
            # add_roles() tạm thời ở lần gọi trước) lại chưa nằm trên member -> gán lại
            # cho chắc, KHÔNG tạo role trùng mới.
            try:
                await member.add_roles(existing_role, reason="Color Fixer — role riêng (đồng bộ lại)")
            except (discord.Forbidden, discord.HTTPException):
                pass

        # ☣️ Color Fixer luôn xếp thẳng Cấp Aleph / Nhãn Apollyon (xem
        # core/corrosion_tiers.py::grade_to_tier()) — đồng bộ NGAY nếu member đang là
        # thực thể Ăn Mòn, kể cả khi is_new=False (Admin gọi lại lệnh không đổi gì về
        # Color Fixer, nhưng phòng trường hợp role Cấp/Nhãn từng gán thiếu/lỗi trước đó).
        await self._sync_corrosion_tier_roles(member)
        # ☣️ Đồng bộ luôn role ☣️ CÁ NHÂN riêng (cơ chế thứ 2, xem
        # _sync_color_fixer_corrosion_role()) — cần gọi Ở ĐÂY riêng vì on_became_corrupted()
        # (nơi thường trigger role này) CHỈ chạy lúc member VỪA chuyển trạng thái; nếu họ
        # ĐÃ Ăn Mòn từ trước lúc được phong Color Fixer, on_became_corrupted() sẽ không tự
        # chạy lại -> phải tự đồng bộ ở đây để role ☣️ không bị thiếu.
        if member_is_corrupted:
            await _sync_color_fixer_corrosion_role(self.bot, member)

        try:
            save_state(self.bot)
        except Exception:
            pass
        if not is_new:
            msg = f"ℹ️ **{member.display_name}** đã là **{COLOR_FIXER_TITLE}** từ trước."
            if personal_role is not None:
                msg += (
                    f"\n✅ Vừa tự tạo lại role riêng còn THIẾU: **{personal_role.name}** — "
                    "giờ dùng `/fixer_color_customize` được bình thường."
                )
            elif personal_role_error:
                msg += (
                    "\n⚠️ Role riêng vẫn ĐANG THIẾU và tạo lại KHÔNG thành công (kiểm tra quyền "
                    "**Manage Roles** của bot) — `/fixer_color_customize` sẽ tiếp tục báo lỗi."
                )
            return await ctx.send(msg)
        desc = f"🎨 **{member.display_name}** vừa được phong **{COLOR_FIXER_TITLE}**!"
        if member_is_corrupted:
            desc += (
                "\n☣️ Họ ĐANG Ăn Mòn nên role Color Fixer tạm ẨN — role Cấp Aleph/Nhãn "
                "Apollyon đã được đồng bộ ngay thay vào đó. Role Color Fixer sẽ TỰ hiện "
                "lại khi họ thoát Ăn Mòn."
            )
        elif gcfg.get_role_id(self.bot, member.guild.id, "color_fixer") and not role_granted:
            desc += "\n⚠️ Không tự gán được role Color Fixer chung (kiểm tra quyền Manage Roles / thứ bậc role của bot)."
        if personal_role is not None:
            desc += (
                f"\n✅ Đã tạo role riêng **{personal_role.name}** — họ có thể tự đổi tên/màu role và "
                "biệt danh BXH qua `/fixer_color_customize`."
            )
        elif personal_role_error:
            desc += (
                "\n⚠️ Không tự tạo được role riêng (kiểm tra quyền **Manage Roles** của bot) — "
                "`/fixer_color_customize` sẽ báo lỗi cho tới khi Admin tạo role thủ công và liên hệ Dev để gán."
            )
        await ctx.send(embed=discord.Embed(title="🎨 Color Fixer — TUYỂN CHỌN!", description=desc, color=COLOR_FIXER))

    @commands.command(name="fixer_color_revoke", help="[ADMIN] Thu hồi danh xưng Color Fixer của 1 người (kèm xoá role riêng nếu có).")
    @commands.has_permissions(administrator=True)
    async def fixer_color_revoke(self, ctx: commands.Context, member: discord.Member):
        old_data = revoke_color_fixer(self.bot, member.id)
        await self._try_remove_role(member, gcfg.get_role_id(self.bot, member.guild.id, "color_fixer"))

        # Xoá luôn CẢ 2 role RIÊNG (🎨 lẫn ☣️, nếu có) — role này chỉ tồn tại cho đúng
        # người vừa bị thu hồi, giữ lại sau khi thu hồi chỉ còn là rác không ai dùng
        # tới nữa. ☣️ có thể chưa từng tồn tại (nếu người này chưa từng Ăn Mòn lần nào)
        # -> .get("corrosion_role_id") trả None, vòng lặp tự bỏ qua, không lỗi.
        deleted_role_names = []
        if old_data:
            for key in ("role_id", "corrosion_role_id"):
                role_id = old_data.get(key)
                if not role_id:
                    continue
                role = ctx.guild.get_role(role_id)
                if role is None:
                    continue
                try:
                    await role.delete(reason=f"Thu hồi Color Fixer của {member.display_name}")
                    deleted_role_names.append(role.name)
                except (discord.Forbidden, discord.HTTPException):
                    pass

        try:
            save_state(self.bot)
        except Exception:
            pass
        if old_data is None:
            return await ctx.send(f"❌ **{member.display_name}** không phải Color Fixer.", ephemeral=True)
        desc = f"🎨 Đã thu hồi danh xưng **{COLOR_FIXER_TITLE}** của **{member.display_name}**."
        if deleted_role_names:
            desc += f" Role riêng đã xoá: {', '.join(f'`{n}`' for n in deleted_role_names)}."
        await ctx.send(desc)

    @staticmethod
    def _parse_hex_colour(hex_str: str) -> "discord.Colour | None":
        """Parse 1 chuỗi hex (có/không dấu #) -> discord.Colour, None nếu không hợp lệ.
        Dùng chung cho CẢ role_color (🎨, lúc bình thường) LẪN corrosion_role_color (☣️,
        lúc Ăn Mòn) trong fixer_color_customize() — tránh lặp code parse 2 lần."""
        cleaned = hex_str.strip().lstrip("#")
        try:
            colour_value = int(cleaned, 16)
            if not (0 <= colour_value <= 0xFFFFFF):
                raise ValueError
        except ValueError:
            return None
        return discord.Colour(colour_value)

    async def _apply_role_customize(
        self, ctx: commands.Context, role, label: str,
        role_name: str | None, role_color: str | None, changes: list[str],
    ) -> None:
        """Áp dụng name/color mới lên `role` (có thể là role 🎨 hoặc role ☣️) — dùng
        chung cho cả 2 role cá nhân trong fixer_color_customize(). `label` là emoji/tên
        ngắn để phân biệt trong thông báo kết quả (VD "🎨" hay "☣️")."""
        edit_kwargs = {}
        if role_name is not None:
            edit_kwargs["name"] = role_name.strip()[:100]
        if role_color is not None:
            colour = self._parse_hex_colour(role_color)
            if colour is None:
                changes.append(f"⚠️ Màu `{role_color}` không hợp lệ ({label}) — dùng dạng hex VD `#C0392B`, bỏ qua phần màu.")
            else:
                edit_kwargs["colour"] = colour
        if edit_kwargs:
            try:
                await role.edit(reason=f"{ctx.author.display_name} tự đổi role {label} qua /fixer_color_customize", **edit_kwargs)
                if "name" in edit_kwargs:
                    changes.append(f"🏷️ Tên role {label}: **{edit_kwargs['name']}**")
                if "colour" in edit_kwargs:
                    changes.append(f"{label} Màu role: `#{edit_kwargs['colour'].value:06X}`")
            except (discord.Forbidden, discord.HTTPException):
                changes.append(f"⚠️ Không sửa được role {label} (kiểm tra quyền Manage Roles / thứ bậc role của bot).")

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !fixer_color_customize)
    # để giải phóng 1 slash slot — tính năng cosmetic, CHỈ Color Fixer dùng, và chỉ vài
    # lần (đổi tên/màu role). Bỏ @app_commands.describe() vì không còn là slash command,
    # tham số vẫn dùng tay theo cú pháp `!fixer_color_customize <nickname> <role_name>
    # <role_color> <corrosion_role_name> <corrosion_role_color>` (help text bên dưới
    # liệt kê rõ, để trống 1 tham số giữa chừng thì gõ `"` `"` hoặc bỏ hẳn phần đuôi).
    @commands.command(
        name="fixer_color_customize",
        help=(
            f"[Color Fixer] Tự đổi biệt danh BXH và/hoặc tên/màu role riêng (🎨 thường / "
            f"☣️ lúc Ăn Mòn). Cú pháp: !fixer_color_customize [nickname] [role_name] "
            f"[role_color] [corrosion_role_name] [corrosion_role_color] — để trống tham "
            f"số nào thì giữ nguyên giá trị cũ. nickname tối đa {NICKNAME_MAX_LENGTH} ký tự."
        ),
    )
    async def fixer_color_customize(
        self, ctx: commands.Context,
        nickname: str = None, role_name: str = None, role_color: str = None,
        corrosion_role_name: str = None, corrosion_role_color: str = None,
    ):
        if not isinstance(ctx.author, discord.Member):
            return await ctx.send("❌ Lệnh này chỉ dùng được trong server!", ephemeral=True)
        if not is_color_fixer(self.bot, ctx.author.id):
            return await ctx.send(f"❌ Bạn cần là **{COLOR_FIXER_TITLE}** để dùng lệnh này!", ephemeral=True)
        if all(v is None for v in (nickname, role_name, role_color, corrosion_role_name, corrosion_role_color)):
            return await ctx.send(
                "❌ Cần truyền ít nhất 1 trong 5: `nickname`, `role_name`, `role_color`, "
                "`corrosion_role_name`, `corrosion_role_color`.", ephemeral=True,
            )

        changes = []

        if nickname is not None:
            # Chuỗi rỗng (VD gõ khoảng trắng rồi xoá) -> coi như XOÁ biệt danh, quay lại
            # display_name Discord gốc — không phải lỗi, đây là cách "reset" hợp lệ.
            clean_nickname = nickname.strip()[:NICKNAME_MAX_LENGTH] or None
            set_color_fixer_nickname(self.bot, ctx.author.id, clean_nickname)
            changes.append(f"📛 Biệt danh BXH: **{clean_nickname or ctx.author.display_name}**"
                            + ("" if clean_nickname else " _(đã xoá, dùng lại tên Discord gốc)_"))

        if role_name is not None or role_color is not None:
            role_id = get_color_fixer_role_id(self.bot, ctx.author.id)
            role = ctx.guild.get_role(role_id) if role_id else None
            if role is None:
                changes.append(
                    "⚠️ Bạn CHƯA có role 🎨 riêng (Admin chưa tạo được lúc phong `/fixer_color_grant`, "
                    "thường do thiếu quyền Manage Roles lúc đó) — liên hệ Admin để tạo lại."
                )
            else:
                await self._apply_role_customize(ctx, role, "🎨", role_name, role_color, changes)

        if corrosion_role_name is not None or corrosion_role_color is not None:
            # ☣️ Role riêng lúc Ăn Mòn — được TẠO TRỄ (lần đầu người này thật sự rơi vào
            # Ăn Mòn, xem _sync_color_fixer_corrosion_role()) nên CÓ THỂ chưa tồn tại nếu
            # họ chưa từng Ăn Mòn lần nào — báo rõ lý do khác với trường hợp role 🎨.
            corrosion_role_id = get_color_fixer_corrosion_role_id(self.bot, ctx.author.id)
            corrosion_role = ctx.guild.get_role(corrosion_role_id) if corrosion_role_id else None
            if corrosion_role is None:
                changes.append(
                    "⚠️ Bạn CHƯA có role ☣️ riêng — role này chỉ được tự tạo vào lần ĐẦU TIÊN "
                    "bạn thật sự rơi vào Ăn Mòn, chưa Ăn Mòn lần nào thì chưa có gì để đổi."
                )
            else:
                await self._apply_role_customize(ctx, corrosion_role, "☣️", corrosion_role_name, corrosion_role_color, changes)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="🎨 Đã Cập Nhật Color Fixer",
            description="\n".join(changes) if changes else "Không có gì thay đổi.",
            color=COLOR_FIXER,
        ))

    # --- Quest cho Fixer: Office GIAO (không tự cày), Fixer thường CHỈ xem/nhận tiến
    # độ Quest đã được giao cho mình — tách bạch rõ 2 vai trò, KHÁC bản cũ (Office tự
    # tạo Quest cho chính mình qua /fixer_quest, Fixer thường không có cách nào nhận
    # Quest). Xem giới hạn tích hợp ở docstring đầu file. ---
    @commands.hybrid_command(name="fixer_quest", description="Xem tiến độ Quest dọn quái thoát ra hiện đang được Office giao cho bạn.")
    async def fixer_quest(self, ctx: commands.Context):
        if ctx.author.id not in self.bot.fixer_certificates:
            return await ctx.send("❌ Cần có Chứng Chỉ Fixer trước (`/fixer_trial_start`)!", ephemeral=True)

        quest = self.bot.fixer_quests.get(ctx.author.id)
        if quest is None:
            return await ctx.send(
                "📭 Bạn hiện **CHƯA được Office giao Quest nào** — nhờ 1 Fixer có role **Office** dùng "
                "`/fixer_quest_assign @bạn` để nhận Quest dọn quái thoát ra.",
                ephemeral=True,
            )

        await ctx.send(embed=discord.Embed(
            title="📜 Quest Dọn Quái Thoát Ra",
            color=COLOR_FIXER,
        ).add_field(
            name="👹 Quái Thường", value=f"**{quest['kills']}/{quest['kill_target']}**", inline=True,
        ).add_field(
            name="🔥 Boss", value=f"**{quest['boss_kills']}/{quest['boss_target']}**", inline=True,
        ).add_field(
            name="📌 Cách hoàn thành",
            value="Cứ đi Dungeon hạ đủ số lượng trên — tiến độ tự động cộng dồn ngay khi quái/Boss chết thật, không cần báo cáo gì thêm. Dùng `/fixer_quest` lại bất cứ lúc nào để xem tiến độ hiện tại.",
            inline=False,
        ).set_footer(
            text="✅ Tự động ghi nhận trực tiếp từ Dungeon."
        ))

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !fixer_quest_assign)
    # để giải phóng 1 slash slot — vai trò [Office] đặc thù, hiếm khi gọi.
    @commands.command(
        name="fixer_quest_assign",
        help="[Office] Giao Quest dọn quái thoát ra cho 1 Fixer khác. Cú pháp: !fixer_quest_assign @người",
    )
    async def fixer_quest_assign(self, ctx: commands.Context, target: discord.Member):
        if not isinstance(ctx.author, discord.Member) or not self._has_office_role(ctx.author):
            return await ctx.send("❌ Cần role **Office** (Admin cấp) để giao Quest cho người khác!", ephemeral=True)
        if target.id not in self.bot.fixer_certificates:
            return await ctx.send(
                f"❌ **{target.display_name}** cần có Chứng Chỉ Fixer trước (`/fixer_trial_start` ... "
                f"`/fixer_trial_claim`) mới nhận được Quest!",
                ephemeral=True,
            )

        existing = self.bot.fixer_quests.get(target.id)
        if existing is not None:
            return await ctx.send(
                f"⚠️ **{target.display_name}** đang có 1 Quest **CHƯA hoàn thành** (Quái "
                f"{existing['kills']}/{existing['kill_target']} · Boss {existing['boss_kills']}/"
                f"{existing['boss_target']}) — đợi họ hoàn thành xong (tự động xoá Quest cũ) rồi mới "
                "giao Quest mới được.",
                ephemeral=True,
            )

        import random
        quest = {
            "kill_target": random.randint(FIXER_QUEST_KILL_MIN, FIXER_QUEST_KILL_MAX),
            "boss_target": random.randint(FIXER_QUEST_BOSS_MIN, FIXER_QUEST_BOSS_MAX),
            "kills": 0,
            "boss_kills": 0,
            "assigned_at": datetime.datetime.utcnow().isoformat(),
            "assigned_by": ctx.author.id,
        }
        self.bot.fixer_quests[target.id] = quest

        await ctx.send(embed=discord.Embed(
            title="📜 Quest Dọn Quái Thoát Ra — Vừa Giao",
            description=f"Office **{ctx.author.display_name}** vừa giao Quest cho **{target.display_name}**.",
            color=COLOR_FIXER,
        ).add_field(
            name="👹 Quái Thường", value=f"**0/{quest['kill_target']}**", inline=True,
        ).add_field(
            name="🔥 Boss", value=f"**0/{quest['boss_target']}**", inline=True,
        ).add_field(
            name="📌 Cách hoàn thành",
            value=f"{target.display_name} cứ đi Dungeon hạ đủ số lượng trên — tiến độ tự động cộng dồn, "
                  "không cần báo cáo gì thêm. Cả 2 bên dùng `/fixer_quest` để xem tiến độ hiện tại.",
            inline=False,
        ))


    # =================================================================
    # CẦU NGUYỆN & ĂN MÒN (Tín Đồ / Bạch Tư Tế)
    # =================================================================
    @commands.hybrid_command(name="pray", description="Cầu nguyện (Tín Đồ cần >=3 người cùng lượt; Bạch Tư Tế cầu một mình).")
    @app_commands.describe(
        teammates="[Chỉ Tín Đồ] Tag thêm Tín Đồ khác cùng cầu nguyện (vd: @A @B)",
        target="[Tuỳ chọn] Người đã bị Fixer hạ gục lúc Ăn Mòn, muốn thanh tẩy giúp (thoát Ăn Mòn sau 5 phút)",
    )
    async def pray_cmd(self, ctx: commands.Context, *, teammates: str = "", target: discord.Member = None):
        if not isinstance(ctx.author, discord.Member):
            return await ctx.send("❌ Lệnh này chỉ dùng được trong server!", ephemeral=True)

        role = self._member_role(ctx.author)
        if role is None:
            return await ctx.send("❌ Bạn cần role **Tín Đồ** hoặc **Bạch Tư Tế** để cầu nguyện!", ephemeral=True)

        participants: list[discord.Member] = [ctx.author]
        if role == ROLE_TIN_DO:
            import re
            mentions = re.findall(r'<@!?(\d+)>', teammates)
            for uid in mentions:
                member = ctx.guild.get_member(int(uid))
                if member and member not in participants and self._member_role(member) == ROLE_TIN_DO:
                    participants.append(member)
            if len(participants) < TIN_DO_MIN_PRAYERS:
                return await ctx.send(
                    f"❌ Cầu nguyện nhóm Tín Đồ cần tối thiểu **{TIN_DO_MIN_PRAYERS}** người — "
                    f"tag thêm Tín Đồ khác vào, VD: `/pray teammates:@A @B`.",
                    ephemeral=True,
                )

        states = [self.get_corrosion_state(m.id, role) for m in participants]

        # 🕊️ target là NGƯỜI KHÁC (không cần cùng role với nhóm đang cầu nguyện) đang Ăn
        # Mòn muốn được thanh tẩy giúp — lấy/tạo CorrosionState cho họ theo ĐÚNG role
        # thật của target (self._member_role), không phải role của người đang cầu nguyện.
        target_state = None
        if target is not None:
            target_role = self._member_role(target)
            if target_role is None:
                return await ctx.send(f"❌ **{target.display_name}** chưa có role Tín Đồ/Bạch Tư Tế, không có gì để thanh tẩy.", ephemeral=True)
            target_state = self.get_corrosion_state(target.id, target_role)

        try:
            result = pray(states, target=target_state)
        except ValueError as e:
            return await ctx.send(f"❌ {e}", ephemeral=True)

        world_state = self.get_world_state(ctx.guild.id)
        if result["overflowed_priest"]:
            trigger_corrosion_rain(world_state)
        # 🕊️ Thanh Tẩy Thật — trừ ngược escaped_count server (dùng chung hàm với Fixer Quest).
        record_quest_kill(world_state, result["world_purify_amount"])

        # Gán role "Đang Ăn Mòn" cho đúng những người VỪA tràn thanh ở lượt này — khớp
        # participants với states theo THỨ TỰ (2 list được build cùng lúc, cùng chỉ số).
        for member, state in zip(participants, states):
            if state in result["newly_corrupted"]:
                # ☣️ Vừa Ăn Mòn -> gỡ role Fixer/Grade/Color Fixer (nếu có, dữ liệu gốc
                # KHÔNG mất) rồi xếp role Cấp/Nhãn Quản Thúc ngay theo Grade tốt nhất họ
                # từng đạt — không cần đợi đi Final Selection lại từ đầu (on_became_corrupted()).
                await on_became_corrupted(self.bot, member)

        try:
            save_state(self.bot)
        except Exception:
            pass

        names = ", ".join(m.display_name for m in participants)
        lines = [corrosion_display(s) for s in states]
        desc = f"**Người tham gia:** {names}\n\n" + "\n\n".join(lines)
        desc += f"\n\n🕊️ Thanh tẩy được **{result['world_purify_amount']}** điểm Tận Thế server (`/apoc_status`)."
        if result["target_purify_started"]:
            desc += (
                f"\n\n🙏 Cả nhóm vừa dồn sức thanh tẩy cho **{target.display_name}** — "
                f"họ sẽ TỰ ĐỘNG thoát Ăn Mòn sau **5 phút** nữa, trừ khi bị hạ gục trước lúc đó."
            )
        if result["overflowed_priest"]:
            desc += (
                "\n\n🌧️ **BẠCH TƯ TẾ ĐÃ BỊ ĂN MÒN HOÀN TOÀN — CƠN MƯA ĂN MÒN VỪA XẢY RA. "
                "THẾ GIỚI CHÍNH THỨC BƯỚC VÀO HẬU TẬN THẾ.**"
            )
        elif result["newly_corrupted"]:
            desc += "\n\n☣️ Có người VỪA rơi vào **Chế Độ Ăn Mòn** — cẩn thận, họ sẽ tự động tấn công ngẫu nhiên!"

        await ctx.send(embed=discord.Embed(title="🙏 Cầu Nguyện", description=desc, color=COLOR_CULT))

    @commands.hybrid_command(name="corrosion_status", description="Xem thanh Ăn Mòn hiện tại (Tín Đồ/Bạch Tư Tế).")
    @app_commands.describe(member="Xem của người khác (bỏ trống = xem của bạn)")
    async def corrosion_status(self, ctx: commands.Context, member: discord.Member = None):
        target = member or ctx.author
        if target.id not in self.bot.corrosion_states:
            return await ctx.send(f"**{target.display_name}** chưa có dữ liệu Ăn Mòn nào (chưa từng cầu nguyện).")
        state = self.bot.corrosion_states[target.id]
        description = corrosion_display(state)
        # ☣️ Đang Ăn Mòn -> hiện thêm tiến độ KPI lây nhiễm hôm nay / trạng thái unlock 7
        # ngày (xem core/corrosion_cult.py::daily_kpi_display()) — KHÔNG hiện gì thêm nếu
        # chưa/không còn Ăn Mòn, tránh spam thông tin không liên quan.
        if state.is_corrupted:
            description += f"\n\n{daily_kpi_display(state)}"
            # 🎯 Tín Đồ Ăn Mòn -> roll sẵn (nếu chưa có cho hôm nay) + hiện mục tiêu chỉ
            # định cụ thể — candidate_ids lấy từ member server CHƯA Ăn Mòn (trừ chính họ).
            if state.role == ROLE_TIN_DO and ctx.guild:
                candidate_ids = [
                    m.id for m in ctx.guild.members
                    if not m.bot and m.id != target.id
                    and not (
                        self.bot.corrosion_states.get(m.id) is not None
                        and self.bot.corrosion_states[m.id].is_corrupted
                    )
                ]
                ensure_daily_targets(state, candidate_ids)
                description += f"\n{daily_targets_display(state)}"
                try:
                    save_state(self.bot)
                except Exception:
                    pass
        await ctx.send(embed=discord.Embed(
            title=f"☣️ Trạng Thái Ăn Mòn — {target.display_name}",
            description=description,
            color=COLOR_CULT,
        ))

    # ⬇️ ĐÃ ĐỔI từ hybrid_command -> command (prefix thuần, chỉ dùng !corrosion_leaderboard)
    # để giải phóng 1 slash slot — bảng xếp hạng PHỤ (đã có /fixer_leaderboard chính).
    @commands.command(
        name="corrosion_leaderboard",
        help="☣️ Bảng Xếp Hạng Dị Thường Ăn Mòn — những người ĐANG Ăn Mòn, xếp theo Cấp.",
    )
    async def corrosion_leaderboard(self, ctx: commands.Context):
        if ctx.guild is None:
            return await ctx.send("❌ Lệnh này chỉ dùng được trong server!", ephemeral=True)

        # Cấp Ăn Mòn (TIER_ORDER: zayin -> teth -> he -> waw -> aleph, xem
        # core/corrosion_tiers.py) suy ra từ Grade Fixer TỐT NHẤT từng đạt trước khi sa
        # ngã (hoặc Aleph thẳng nếu là Color Fixer) -> dùng LUÔN làm tiêu chí xếp hạng
        # chính, giống cách /fixer_leaderboard xếp theo Grade. Chỉ số càng CAO (gần cuối
        # TIER_ORDER) càng mạnh.
        tier_rank = {tier: i for i, tier in enumerate(TIER_ORDER)}

        entries = []
        for uid, state in self.bot.corrosion_states.items():
            if not state.is_corrupted:
                continue  # Chỉ xếp hạng thực thể ĐANG Ăn Mòn — đã thoát thì không tính.
            member = ctx.guild.get_member(uid)
            if member is None:
                continue  # Không còn (hoặc chưa từng) ở server này -> bỏ khỏi BXH tại đây.
            tier = entity_tier(self.bot, uid)
            entries.append((tier, state, member))

        if not entries:
            return await ctx.send("📉 Server này hiện KHÔNG có Dị Thường Ăn Mòn nào (chưa ai đang Ăn Mòn).")

        # Cấp CÀNG CAO (Aleph) xếp CÀNG TRÊN; chưa từng đạt Grade nào (None) xếp CUỐI
        # cùng, dưới cả Zayin. Đồng Cấp -> thanh Ăn Mòn (state.corrosion) hiện tại ai cao
        # hơn xếp trên (gần "bùng phát"/Cơn Mưa Ăn Mòn hơn); cuối cùng mới xếp theo tên để
        # thứ tự luôn ổn định giữa các lần gọi lệnh (giống /fixer_leaderboard).
        def _sort_key(entry):
            tier, state, member = entry
            rank = tier_rank.get(tier, -1)
            return (-rank, -state.corrosion, member.display_name.lower())

        entries.sort(key=_sort_key)

        medal = {0: "🥇", 1: "🥈", 2: "🥉"}
        lines = []
        for i, (tier, state, member) in enumerate(entries[:15]):
            rank_icon = medal.get(i, f"`#{i + 1}`")
            role_icon = "⛪ Bạch Tư Tế" if state.role == ROLE_BACH_TU_TE else "🕯️ Tín Đồ"
            color_tag = "🎨 " if is_color_fixer(self.bot, member.id) else ""
            containment = containment_class_for_tier(tier)
            cap = max_corrosion(state.role)

            if state.role == ROLE_BACH_TU_TE:
                # Bạch Tư Tế Ăn Mòn KHÔNG có KPI tự mở khoá (xem is_locked_by_corrosion())
                # -> luôn hiện khoá vĩnh viễn, không gọi daily_kpi_progress() (vô nghĩa
                # với vai trò này, xem daily_kpi_display()).
                status = "🔒 Khoá vĩnh viễn (chỉ thoát qua Respawn 7 ngày)"
            else:
                progress, target = daily_kpi_progress(state)
                status = (
                    f"🔓 Mở khoá (KPI {progress}/{target})" if is_unlocked_by_kpi(state)
                    else f"🔒 Khoá (KPI {progress}/{target})"
                )

            display = color_fixer_display_name(self.bot, member.id, member.display_name)
            lines.append(
                f"{rank_icon} {color_tag}**{display}** — {role_icon}\n"
                f"　Cấp **{tier_display(tier)}** · Nhãn: **{containment_display(containment)}** · "
                f"Ăn Mòn: `{state.corrosion}/{cap}` · {status}"
            )

        embed = discord.Embed(
            title="☣️ Bảng Xếp Hạng Dị Thường Ăn Mòn",
            description="\n".join(lines),
            color=COLOR_CULT,
        )
        footer = (
            "🎨 = Color Fixer (luôn xếp Aleph dù đang Ăn Mòn). Cấp suy ra từ Grade Fixer "
            "tốt nhất từng đạt TRƯỚC khi sa ngã — Cấp càng cao càng nguy hiểm."
        )
        if len(entries) > 15:
            footer = f"...và {len(entries) - 15} Dị Thường khác. " + footer
        embed.set_footer(text=footer)
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="corrosion_mode",
        description="Đổi Chế Độ Điều Khiển khi Ăn Mòn: AI (mất kiểm soát hoàn toàn) hoặc Roleplay (tự gõ lệnh).",
    )
    @app_commands.describe(mode="Bỏ trống để xem Chế Độ hiện tại, không đổi gì.")
    @app_commands.choices(mode=[
        app_commands.Choice(name="🤖 AI — bot tự hành động thay hoàn toàn", value=CONTROL_MODE_AI),
        app_commands.Choice(name="🎭 Roleplay — tự gõ lệnh như PvP thường", value=CONTROL_MODE_ROLEPLAY),
    ])
    async def corrosion_mode(self, ctx: commands.Context, mode: str = None):
        state = self.bot.corrosion_states.get(ctx.author.id)
        if state is None or not state.is_corrupted:
            return await ctx.send(
                "❌ Chỉ áp dụng khi bạn ĐANG ở Chế Độ Ăn Mòn (thanh Ăn Mòn đã đầy) — "
                "dùng `/corrosion_status` để xem tiến độ.",
                ephemeral=True,
            )

        if mode is None:
            return await ctx.send(f"Chế Độ hiện tại của bạn: {control_mode_display(state)}", ephemeral=True)

        if not set_control_mode(state, mode):
            return await ctx.send("❌ Chế Độ không hợp lệ.", ephemeral=True)

        try:
            save_state(self.bot)
        except Exception:
            pass

        note = (
            "⚠️ Trận World Corrosion Battle nào ĐANG DIỄN RA (nếu có) vẫn dùng đúng Chế "
            "Độ đã chọn lúc bắt đầu trận — thay đổi này CHỈ áp dụng cho trận MỚI bắt đầu "
            "sau đây."
        )
        await ctx.send(f"✅ Đã đổi Chế Độ: {control_mode_display(state)}\n{note}")

    @commands.command(name="corrosion_kill", help="[ADMIN] Đánh dấu 1 người Đang Ăn Mòn bị hạ gục — bắt đầu đếm ngược 7 ngày hồi sinh.")
    @commands.has_permissions(administrator=True)
    async def corrosion_kill(self, ctx: commands.Context, member: discord.Member):
        state = self.bot.corrosion_states.get(member.id)
        if state is None or not state.is_corrupted:
            return await ctx.send(f"❌ **{member.display_name}** hiện KHÔNG ở Chế Độ Ăn Mòn.", ephemeral=True)
        mark_corrupted_death(state)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"💀 **{member.display_name}** đã bị hạ gục trong lúc Ăn Mòn — cần **7 ngày** mới hồi sinh "
            f"(role Đang Ăn Mòn vẫn giữ nguyên tới lúc đó, tự gỡ khi hồi sinh)."
        )

    # =================================================================
    # ☣️ ÉP ĂN MÒN / THOÁT ĂN MÒN THẬT (vĩnh viễn) — KHÁC HẲN khối "🧪 ADMIN / TEST" bên
    # dưới: 2 lệnh này KHÔNG lưu snapshot vào bot.corrosion_test_backups, KHÔNG cần
    # /corrosion_admin_restore sau đó — coi như đang chỉnh trạng thái THẬT của người chơi
    # (VD sự kiện cốt truyện, theo yêu cầu riêng), không phải demo rồi khôi phục lại.
    # =================================================================
    @commands.command(
        name="corrosion_admin_corrupt",
        help="[ADMIN] Ép 1 người rơi vào Ăn Mòn THẬT (vĩnh viễn) — không cần restore sau.",
    )
    @app_commands.describe(member="Người muốn ép Ăn Mòn — có thể là BẤT KỲ ai, không cần đã có role Tín Đồ/Bạch Tư Tế.")
    @commands.has_permissions(administrator=True)
    async def corrosion_admin_corrupt(self, ctx: commands.Context, member: discord.Member):
        # ☣️ KHÔNG còn bắt buộc member phải ĐÃ có role Discord Tín Đồ/Bạch Tư Tế nữa —
        # từ khi có cơ chế lây Ăn Mòn áp dụng cho MỌI người (chết dưới tay thực thể Ăn
        # Mòn/quái Đợt Tràn, xem cogs/combat.py), 1 người THƯỜNG (chưa từng theo giáo
        # phái nào) vẫn hoàn toàn có thể trở thành thực thể Ăn Mòn ngoài đời thật -> lệnh
        # Admin ép THỦ CÔNG cũng phải làm được y hệt, không được chặn hẹp hơn cơ chế tự
        # nhiên. Mặc định về ROLE_TIN_DO nếu chưa có role tôn giáo nào (KHỚP ĐÚNG cách
        # apply_infection_gain() ở core/corrosion_cult.py tự tạo CorrosionState mới cho
        # nạn nhân bị lây tự nhiên, xem cogs/combat.py -> CorrosionState(ROLE_TIN_DO)).
        role = self._member_role(member) or ROLE_TIN_DO
        defaulted_note = "" if self._member_role(member) else (
            f"\nℹ️ **{member.display_name}** chưa có role Tín Đồ/Bạch Tư Tế trên Discord — "
            f"mặc định xếp làm **Tín Đồ** (đổi role Discord thủ công sau nếu cần)."
        )
        if member.id in self.bot.corrosion_test_backups:
            return await ctx.send(
                f"⚠️ **{member.display_name}** đang có 1 phiên TEST dở dang — dùng "
                f"`/corrosion_admin_restore` trước để tránh lẫn dữ liệu test với dữ liệu thật.",
                ephemeral=True,
            )

        state = self.get_corrosion_state(member.id, role)
        if state.is_corrupted:
            return await ctx.send(f"❌ **{member.display_name}** ĐÃ đang Ăn Mòn rồi.", ephemeral=True)

        admin_set_corrosion(state, max_corrosion(state.role))  # ép đầy thanh -> tự set is_corrupted=True
        await on_became_corrupted(self.bot, member)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="☣️ Đã Ép Ăn Mòn (THẬT)",
            description=(
                f"{corrosion_display(state)}\n\n"
                f"✅ Đây là trạng thái THẬT, KHÔNG phải test — KHÔNG cần chạy lệnh restore nào "
                f"sau đó. Muốn đưa {member.mention} thoát Ăn Mòn ngay, dùng `/corrosion_admin_purify`."
                f"{defaulted_note}"
            ),
            color=COLOR_CULT,
        ))

    @commands.command(
        name="corrosion_admin_purify",
        help="[ADMIN] Ép 1 người thoát Ăn Mòn THẬT NGAY LẬP TỨC — bỏ qua chờ 7 ngày/5 phút.",
    )
    @app_commands.describe(member="Người muốn ép thoát Ăn Mòn ngay.")
    @commands.has_permissions(administrator=True)
    async def corrosion_admin_purify(self, ctx: commands.Context, member: discord.Member):
        """Đối xứng với /corrosion_admin_corrupt — dùng complete_respawn() (reset chuẩn,
        giống hệt hồi sinh tự nhiên: corrosion về 0, streak Tín Đồ GIỮ NGUYÊN, KPI/mục
        tiêu ngày dọn sạch) nhưng bỏ qua toàn bộ thời gian chờ (7 ngày respawn / 5 phút
        thanh tẩy). KHÔNG lưu/cần snapshot vì đây không phải test."""
        state = self.bot.corrosion_states.get(member.id)
        if state is None or not state.is_corrupted:
            return await ctx.send(f"❌ **{member.display_name}** hiện KHÔNG ở Chế Độ Ăn Mòn.", ephemeral=True)
        if member.id in self.bot.corrosion_test_backups:
            return await ctx.send(
                f"⚠️ **{member.display_name}** đang có 1 phiên TEST dở dang — dùng "
                f"`/corrosion_admin_restore` trước để tránh lẫn dữ liệu test với dữ liệu thật.",
                ephemeral=True,
            )

        complete_respawn(state)
        await on_left_corrosion(self.bot, member)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(f"🕊️ Đã ép **{member.display_name}** thoát Ăn Mòn NGAY (thật, không cần restore).")

    @commands.command(name="corrosion_admin_test", help="[ADMIN] Ép đầy thanh Ăn Mòn của 1 người để test — không đụng thanh Tận Thế server.")
    @app_commands.describe(percent="% muốn ép tới (mặc định 100 = đầy hẳn để test Chế Độ Ăn Mòn)")
    @commands.has_permissions(administrator=True)
    async def corrosion_admin_test(self, ctx: commands.Context, member: discord.Member, percent: int = 100):
        # ☣️ Giống /corrosion_admin_corrupt — KHÔNG còn bắt buộc member phải ĐÃ có role
        # Tín Đồ/Bạch Tư Tế nữa (xem ghi chú đầy đủ ở corrosion_admin_corrupt()), mặc
        # định ROLE_TIN_DO nếu chưa có role tôn giáo nào.
        role = self._member_role(member) or ROLE_TIN_DO
        if member.id in self.bot.corrosion_test_backups:
            return await ctx.send(
                f"⚠️ **{member.display_name}** đang có 1 phiên test dở dang — dùng "
                f"`/corrosion_admin_restore` trước khi test tiếp.", ephemeral=True,
            )

        state = self.get_corrosion_state(member.id, role)
        # Lưu NGUYÊN trạng thái thật TRƯỚC khi ép, để restore đúng sau này.
        self.bot.corrosion_test_backups[member.id] = corrosion_snapshot_state(state)

        cap = max_corrosion(state.role)
        target_value = round(cap * max(0, min(100, percent)) / 100)
        was_corrupted = state.is_corrupted
        admin_set_corrosion(state, target_value)

        if state.is_corrupted and not was_corrupted:
            await on_became_corrupted(self.bot, member)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="🧪 [TEST] Đã Ép Thanh Ăn Mòn",
            description=(
                f"{corrosion_display(state)}\n\n"
                f"✅ Đây CHỈ ảnh hưởng cá nhân **{member.display_name}** — thanh Tận Thế "
                f"server (`/apoc_status`) không hề bị đụng tới.\n"
                f"⚠️ Test xong nhớ chạy `/corrosion_admin_restore member:{member.mention}` "
                f"để trả họ về đúng trạng thái Ăn Mòn thật trước lúc test."
            ),
            color=COLOR_CULT,
        ))

    @commands.command(name="corrosion_admin_restore", help="[ADMIN] Khôi phục thanh Ăn Mòn của 1 người về ĐÚNG trạng thái trước khi bị ép để test.")
    @commands.has_permissions(administrator=True)
    async def corrosion_admin_restore(self, ctx: commands.Context, member: discord.Member):
        backup = self.bot.corrosion_test_backups.pop(member.id, None)
        if backup is None:
            return await ctx.send(f"❌ **{member.display_name}** không có phiên test nào đang chờ khôi phục.", ephemeral=True)

        state = self.bot.corrosion_states.get(member.id)
        if state is None:
            state = CorrosionState(backup["role"])
            self.bot.corrosion_states[member.id] = state

        was_corrupted_during_test = state.is_corrupted
        corrosion_restore_state(state, backup)

        if was_corrupted_during_test and not state.is_corrupted:
            await on_left_corrosion(self.bot, member)
        elif state.is_corrupted and not was_corrupted_during_test:
            await on_became_corrupted(self.bot, member)

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(f"♻️ Đã khôi phục **{member.display_name}** về đúng trạng thái Ăn Mòn TRƯỚC lúc test:\n{corrosion_display(state)}")

    @commands.command(
        name="corrosion_admin_simulate_kill",
        help="[ADMIN/TEST] Mô phỏng 1 Tín Đồ Ăn Mòn hạ gục 1 người chưa Ăn Mòn — test KPI ngày/unlock 7 ngày.",
    )
    @app_commands.describe(
        attacker="Tín Đồ ĐANG Ăn Mòn (thực thể tấn công)",
        victim="Người CHƯA Ăn Mòn bị hạ gục (chỉ cần hợp lệ để test, KHÔNG cần trận đấu thật)",
    )
    @commands.has_permissions(administrator=True)
    async def corrosion_admin_simulate_kill(self, ctx: commands.Context, attacker: discord.Member, victim: discord.Member):
        """KHÔNG chạy trận đấu thật (core/battle.py) — chỉ gọi thẳng
        record_infection_kill() để Admin test nhanh cơ chế KPI/unlock 7 ngày mà không
        cần dàn dựng cả 1 trận World Corrosion Battle hoàn chỉnh. Dùng khi hệ combat
        thật (Cog gắn core/battle.py::Battle(world_corrosion_mode=True)) CHƯA xong."""
        state = self.bot.corrosion_states.get(attacker.id)
        if state is None or not state.is_corrupted:
            return await ctx.send(f"❌ **{attacker.display_name}** hiện KHÔNG ở Chế Độ Ăn Mòn.", ephemeral=True)
        if state.role != ROLE_TIN_DO:
            return await ctx.send("❌ Chỉ Tín Đồ Ăn Mòn mới có KPI lây nhiễm để test (Bạch Tư Tế không có).", ephemeral=True)

        victim_state = self.bot.corrosion_states.get(victim.id)
        if victim_state is not None and victim_state.is_corrupted:
            return await ctx.send(f"❌ **{victim.display_name}** ĐANG Ăn Mòn rồi — cần chọn 1 người CHƯA Ăn Mòn để test KPI.", ephemeral=True)

        result = record_infection_kill(state)
        try:
            save_state(self.bot)
        except Exception:
            pass

        lines = [
            f"🗡️ Đã mô phỏng **{attacker.display_name}** hạ gục **{victim.display_name}**.",
            f"📊 KPI hôm nay: **{result['progress']}/{result['target']}**.",
        ]
        if result["newly_unlocked"]:
            lines.append("🔓 **Vừa đủ KPI!** Đã tự động mở khoá lệnh bot **7 ngày** cho attacker.")
        await ctx.send(embed=discord.Embed(title="🧪 [TEST] Mô Phỏng Lây Nhiễm", description="\n".join(lines), color=COLOR_CULT))

    @commands.command(
        name="corrosion_admin_mass_escape",
        help="[ADMIN/TEST] Ép kiểm tra Thoát Ăn Mòn Hàng Loạt (chỉ có tác dụng nếu TOÀN BỘ đang Ăn Mòn).",
    )
    @commands.has_permissions(administrator=True)
    async def corrosion_admin_mass_escape(self, ctx: commands.Context):
        """Gọi thẳng check_mass_escape() — chỉ THỰC SỰ chọn ra 1-5 người thoát nếu
        bot.corrosion_states hiện KHÔNG rỗng VÀ TOÀN BỘ đều is_corrupted=True. Muốn
        test nhanh mà không cần ép đầy thanh của cả server thật, dùng
        `/corrosion_admin_test` với percent:100 cho TỪNG người trong danh sách trước."""
        states = self.bot.corrosion_states
        if not states:
            return await ctx.send("❌ Server chưa có ai từng cầu nguyện (bot.corrosion_states rỗng).", ephemeral=True)

        escaped_ids = check_mass_escape(states)
        if not escaped_ids:
            not_corrupted = sum(1 for s in states.values() if not s.is_corrupted)
            return await ctx.send(
                f"⏳ Chưa đủ điều kiện — vẫn còn **{not_corrupted}** người CHƯA Ăn Mòn trong tổng số "
                f"{len(states)} người có dữ liệu Ăn Mòn.", ephemeral=True,
            )

        # Toàn bộ escaped_ids vừa được complete_respawn() bên trong check_mass_escape()
        # -> gỡ luôn role Ăn Mòn Discord (CORRUPTED_ROLE_ID) tương ứng, khớp cách
        # corrosion_admin_restore()/corrosion_kill() đã xử lý role ở trên.
        mentions = []
        for uid in escaped_ids:
            member = ctx.guild.get_member(uid) if ctx.guild else None
            if member is not None:
                await on_left_corrosion(self.bot, member)
                mentions.append(member.mention)
            else:
                mentions.append(f"`{uid}`")

        try:
            save_state(self.bot)
        except Exception:
            pass

        await ctx.send(embed=discord.Embed(
            title="🌀 Thoát Ăn Mòn Hàng Loạt!",
            description=(
                f"Cả server vừa 100% Ăn Mòn — **{len(escaped_ids)}** người ngẫu nhiên đã thoát:\n"
                + "\n".join(mentions)
            ),
            color=COLOR_CULT,
        ))


async def setup(bot):
    await bot.add_cog(ApocalypseCog(bot))