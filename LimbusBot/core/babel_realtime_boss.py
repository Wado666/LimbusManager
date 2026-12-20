"""core/babel_realtime_boss.py

Hạ tầng CHUNG cho "boss real-time" ở Tháp Zenith (Đại Mê Cung Babel,
core/babel_tower.py) — hiện CHỈ Alice (Tầng 50, core/babel_boss_alice.py) dùng,
nhưng viết data-driven qua 1 "profile" (xem BOSS_PROFILES bên dưới) để boss real-time
thứ 2 sau này chỉ cần thêm 1 module profile mới + 1 dòng đăng ký, KHÔNG cần sửa lại
engine này.

⚠️ KHÁC quy ước "pure Python" của core/babel_tower.py — module này CÓ import discord
(để tự gửi embed telegraph/resolve vào đúng kênh mà KHÔNG cần đợi 1 lệnh thật được
gõ), giống lý do core/lcorp_engage_link.py phá lệ tương tự (xem docstring module đó).

===================================================================
TẠI SAO CẦN 1 ENGINE RIÊNG (khác 999 tầng còn lại của Tháp Zenith):
===================================================================
Tháp Zenith bình thường THUẦN turn-based — mọi thứ chỉ tick khi core/babel_tower.py::
tick_run() được gọi, tức là khi CÓ 1 lệnh thật (!babel_move/!attack/!kynang...).
Alice có 2 cơ chế đòi hỏi ĐỒNG HỒ THẬT, không phụ thuộc người chơi có gõ lệnh hay
không:
    - Air Slash (Ranged): delay AIR_SLASH_HIT_DELAY_SECONDS/quả — dù người chơi im
      lặng, quả Air Slash vẫn tự "bay" tới sau đúng số giây đó.
    - Melee: cảnh báo "cảm nhận nguy hiểm" MELEE_WARNING_SECONDS giây — hết giờ mà
      không né đủ xa thì tự động ăn đòn, KHÔNG cần người chơi gõ gì.
=> Cần 1 asyncio.Task NỀN/kênh đang có boss real-time, tick mỗi TICK_INTERVAL_SECONDS
giây thật, đọc/ghi CHUNG 1 state với các Cog xử lý lệnh (không đụng độ nhờ chạy trên
CÙNG event loop của bot, giống cách cogs/music.py::MusicControlView tự quản
`_autoplay_task` — chỉ khác đây là 1 Task cấp BOT, không phải 1 View).

===================================================================
STATE (KHÔNG persist qua core/storage.py — boss real-time là combat NGẮN HẠN, restart
bot giữa chừng thì Task nền mất theo, xem docstring _cleanup() bên dưới về cách tự
dọn khi channel/run biến mất):
===================================================================
    bot._babel_realtime_states : dict[channel_id, dict] — state machine 1 encounter.
    bot._babel_realtime_tasks  : dict[channel_id, asyncio.Task] — Task nền đang chạy.
"""
from __future__ import annotations

import asyncio
import random
import time

import discord

from core import babel_tower as bt
from core import babel_boss_alice as alice
from core import babel_boss_briar_rose as briar_rose
from core import economy
from core import field_position as fp
from core.field_map_render import render_field_map

TICK_INTERVAL_SECONDS = 1.0
ALICE_IDLE_ACTION_INTERVAL_SECONDS = 6.0  # nhịp Alice tự hành động khi KHÔNG đang telegraph.

# 🗺️ Cỡ ô bản đồ vùng nguy hiểm — KHỚP ĐÚNG cogs/babel_party.py::BABEL_MAP_CELL_SIZE,
# để ảnh /babel_status và ảnh cảnh báo Vorpal Blade cùng 1 tỉ lệ, không gây rối mắt nếu
# người chơi thấy cả 2 gần nhau trong cùng kênh.
DANGER_MAP_CELL_SIZE = 30

PHASE_IDLE = "idle"
PHASE_APPROACHING = "approaching"
PHASE_TALKING = "talking"
PHASE_THINKING = "thinking"
PHASE_TELEGRAPH_RANGED = "telegraph_ranged"
PHASE_TELEGRAPH_MELEE = "telegraph_melee"
PHASE_STUNNED = "stunned"
PHASE_DEAD = "dead"

# 🌹 MỚI (Briar Rose) — 2 phase riêng cho 2 kiểu cast của Entangle, xem
# core/babel_boss_briar_rose.py::CAST_KIND_LINE / CAST_KIND_FIELD. KHÔNG tái dùng
# PHASE_TELEGRAPH_RANGED/MELEE của Alice vì công thức sát thương (DEF-based, không
# Execute) và cách né (nhiều vùng rời rạc chứ không phải 1 đường/1 điểm) khác hẳn.
PHASE_TELEGRAPH_LINE = "telegraph_line"    # kiểu (1) — đường gai xuyên đất, TÁI DÙNG
                                             # đúng thuật toán vệt Air Slash (Bresenham
                                             # + bề ngang) qua _air_slash_danger_cells().
PHASE_TELEGRAPH_FIELD = "telegraph_field"  # kiểu (2) — nhiều khối vuông đỏ random.

# profile_key -> module profile. Alice (core/babel_boss_alice.py) VÀ Briar Rose
# (core/babel_boss_briar_rose.py) — thêm boss real-time mới thì đăng ký thêm 1 dòng.
BOSS_PROFILES: dict[str, object] = {
    alice.ALICE_MOB_KEY: alice,
    briar_rose.BOSS_MOB_KEY: briar_rose,
}

# 🌹 MỚI — nhịp hành động mặc định cho boss real-time ĐỨNG YÊN (Briar Rose) khi
# KHÔNG có telegraph nào đang bay — ngắn hơn Alice (6s) vì Briar Rose không có nhánh
# "tiếp cận" tốn nhịp riêng, nhịp idle ở đây chỉ dùng để soát điều kiện tỉnh dậy/CD.
STATIONARY_IDLE_TICK_SECONDS = 2.0


# =================================================================
# STATE THÔ
# =================================================================
def _states(bot) -> dict:
    if not hasattr(bot, "_babel_realtime_states"):
        bot._babel_realtime_states = {}
    return bot._babel_realtime_states


def _tasks(bot) -> dict:
    if not hasattr(bot, "_babel_realtime_tasks"):
        bot._babel_realtime_tasks = {}
    return bot._babel_realtime_tasks


def is_realtime_mob(mob: dict) -> bool:
    """True nếu `mob` (MobInstance, core/babel_tower.py) là 1 boss real-time — đánh
    dấu qua field "is_realtime_boss" gắn bởi build_alice_template()/tương lai."""
    return bool(mob.get("is_realtime_boss"))


def get_state(bot, channel_id: int) -> dict | None:
    return _states(bot).get(channel_id)


def start_encounter(bot, channel_id: int, mob_id: str, mob: dict) -> dict:
    """Khởi tạo state + khởi động Task nền cho 1 encounter boss real-time MỚI ở
    `channel_id` — idempotent (gọi lại khi đã có state đang chạy chỉ trả về state cũ,
    KHÔNG tạo Task trùng)."""
    states = _states(bot)
    if channel_id in states:
        return states[channel_id]

    profile_key = mob.get("realtime_profile_key")
    state = {
        "channel_id": channel_id,
        "mob_id": mob_id,
        "profile_key": profile_key,
        "phase": PHASE_IDLE,
        "actions_since_vorpal": 0,
        "hits_landed_total": 0,
        "telegraph": None,
        "stunned_turns": 0,
        "next_idle_action_at": time.time() + ALICE_IDLE_ACTION_INTERVAL_SECONDS,
        "dead": False,
        # 🌹 MỚI — CHỈ có ý nghĩa cho boss đứng yên (profile.STATIONARY=True, VD Briar
        # Rose); vô hại (không đọc tới) với Alice/boss di chuyển bình thường.
        # ⚠️ "awake" GIỜ kích hoạt theo HÀNH ĐỘNG đầu tiên của người chơi trên tầng
        # (KHÔNG còn theo khoảng cách AGGRO_RANGE — đã đổi theo yêu cầu mới, xem
        # register_player_action()/_tick_stationary_boss() bên dưới).
        "awake": False,                       # đã tỉnh (có hành động đầu tiên) chưa.
        "wake_pending": False,                 # cờ TRUNG GIAN: register_player_action() (SYNC,
                                                 # không await được) chỉ bật cờ này; _tick_stationary_boss()
                                                 # (ASYNC, chạy mỗi TICK_INTERVAL_SECONDS=1s) đọc cờ ở
                                                 # nhịp KẾ TIẾP để thật sự tỉnh dậy + gửi embed + tung
                                                 # skill — độ trễ tối đa ~1 giây, đủ "ngay lập tức".
        "vine_barrier_stacks": [],             # list[epoch hết hạn] — tối đa profile.VINE_BARRIER_MAX_STACKS.
        "next_rejuvenation_at": None,          # đặt lúc "awake" = True (không hồi máu khi chưa ai tới).
        "player_debuffs": {},                  # user_id -> {"mov_mult","atkspd_mult","expire_at"}.
    }
    states[channel_id] = state

    task = bot.loop.create_task(_tick_loop(bot, channel_id))
    _tasks(bot)[channel_id] = task
    return state


async def send_encounter_intro(bot, channel_id: int, mob: dict) -> None:
    """Gửi 2 embed MỞ ĐẦU đúng thứ tự người dùng mô tả — gọi 1 LẦN ngay sau
    start_encounter() (từ cogs/babel_party.py::_start_floor()), KHÔNG gọi lại nếu
    encounter đã tồn tại từ trước (idempotent tương tự start_encounter(), nhưng
    hàm này không tự kiểm — nơi gọi chỉ gọi đúng 1 lần ngay lúc Post Tầng vừa tạo,
    trước khi start_encounter() có thể được gọi lại lần 2 cho cùng channel):
        1. Mô tả cảnh bước vào tầng (bàn cờ vua/lá bài Joker/vệt máu) + ảnh Reddit
           (floor_intro_embed).
        2. "Bảng thông tin mid boss" (stat/skill tóm tắt) + ảnh static.wikia
           (info_card).
    No-op an toàn nếu `mob` không phải boss real-time có profile hợp lệ, hoặc
    không tìm được kênh."""
    profile_key = mob.get("realtime_profile_key")
    profile = BOSS_PROFILES.get(profile_key)
    if profile is None:
        return
    channel = bot.get_channel(channel_id)
    if channel is None:
        return
    assets = profile.ALICE_ASSETS

    intro_text = getattr(profile, "ALICE_FLOOR_INTRO_TEXT", None)
    if intro_text:
        embed1 = discord.Embed(description=intro_text, color=0x2C2C2C)
        if assets.get("floor_intro_embed"):
            embed1.set_image(url=assets["floor_intro_embed"])
        try:
            await channel.send(embed=embed1)
        except discord.HTTPException:
            pass

    # 📊 Dòng stat ĐÚNG format ảnh game gốc người dùng cung cấp: "HP 13,869 / ATK 567
    # / DEF 249" — HP lấy từ mob["max_hp"] thật (đã = ALICE_HP_ABSOLUTE lúc spawn),
    # ATK lấy từ mob["atk_absolute"] (chính số combat thật, 567 + bonus), DEF từ mob["def_absolute"].
    atk_display = mob.get("atk_absolute")
    if atk_display is not None:
        atk_display = round(atk_display)
    def_display = mob.get("def_absolute", 0)
    stat_line = f"HP **{mob['max_hp']:,}**"
    if atk_display is not None:
        stat_line += f" / ATK **{atk_display:,}**"
    if def_display:
        stat_line += f" / DEF **{def_display:,}**"

    # 📖 Dòng mô tả skill — Alice (Vorpal Blade, dual-cast + Execute) và Briar Rose
    # (Entangle, đứng yên + 2 kiểu cast + debuff MOV/ATKSPD, KHÔNG Execute) có cơ chế
    # khác hẳn nhau -> build riêng theo `profile.STATIONARY`, KHÔNG dùng chung 1 câu
    # text cứng như bản trước (vốn hardcode luôn "Vorpal Blade").
    if getattr(profile, "STATIONARY", False):
        skill_line = (
            f"Skill: **Entangle** — {profile.ENTANGLE_DEF_MULT*100:.0f}% DMG dựa trên DEF "
            f"(cộng ATK gốc), 2 kiểu cast (đường gai xuyên đất / vùng ô đỏ ngẫu nhiên), "
            f"trúng đòn bị giảm {profile.ENTANGLE_MOV_DEBUFF_PERCENT*100:.0f}% tốc độ di "
            f"chuyển + {profile.ENTANGLE_ATKSPD_DEBUFF_PERCENT*100:.0f}% tốc độ đánh trong "
            f"{profile.ENTANGLE_DEBUFF_DURATION_SECONDS:.0f}s. Boss ĐỨNG YÊN, tỉnh dậy NGAY "
            f"khi có người hành động lần đầu trên tầng này (bất kể khoảng cách)."
        )
    else:
        skill_line = (
            f"Skill: **Vorpal Blade** — 3 hit liên tiếp, {profile.VORPAL_BLADE_MULT*100:.0f}% "
            f"tương đương (Ranged: Air Slash / Melee: áp sát chém liên hoàn), Execute nếu "
            f"mục tiêu <{profile.VORPAL_BLADE_EXECUTE_THRESHOLD*100:.0f}% trần."
        )

    embed2 = discord.Embed(
        title=f"⚠️ Boss xuất hiện — {mob['name']}",
        description=(
            f"{stat_line} (Ephemeral, không dùng Sinh Mệnh Tuần thật)\n"
            f"{skill_line}\n"
            f"Trait: Né tự nhiên {mob.get('evasion_chance', 0.0)*100:.0f}% / "
            f"Giảm **{mob.get('def_mitigation_percent', 0.0)*100:.1f}%** sát thương nhận vào (DEF)."
        ),
        color=0x7FB2D9,
    )
    if assets.get("info_card"):
        embed2.set_image(url=assets["info_card"])
    try:
        await channel.send(embed=embed2)
    except discord.HTTPException:
        pass


def stop_encounter(bot, channel_id: int) -> None:
    """Huỷ Task nền + xoá state — gọi khi boss chết, hoặc `run` bị xoá khỏi
    `bot.active_babel_runs` vì bất kỳ lý do gì (surrender/toàn diệt/dọn sạch)."""
    task = _tasks(bot).pop(channel_id, None)
    if task is not None and not task.done():
        task.cancel()
    _states(bot).pop(channel_id, None)


# =================================================================
# ☠️ NGƯỜI CHƠI GỤC (Sinh Mệnh Tuần về 0) TRONG LƯỢT LEO — dùng CHUNG cho đòn real-time
# của Alice (đánh thường/Vorpal Blade/Execute, bên dưới) LẪN đòn phản công turn-based
# (cogs/personal_skills.py::_apply_babel_mob_counters()).
#   - Người gục bị rút khỏi run (BabelRun.remove_player()) -> Alice/quái thôi nhắm xác,
#     người đó không còn là thành viên tổ đội của Post.
#   - Tổ đội CÒN người sống -> lượt leo tiếp tục bình thường.
#   - HẾT người (toàn diệt) -> tầng CHƯA hoàn thành: run bị xoá khỏi
#     bot.active_babel_runs, boss real-time dừng, Post bị XOÁ HẲN sau
#     BABEL_WIPE_DELETE_DELAY_SECONDS giây (khớp nhánh /babel_leave khi tổ đội trống ở
#     cogs/babel_party.py — tầng chưa dọn sạch thì không giữ log).
# =================================================================
BABEL_WIPE_DELETE_DELAY_SECONDS = 10.0   # chờ để người chơi kịp đọc thông báo toàn diệt.

_bg_tasks: set = set()   # giữ tham chiếu Task xoá Post, tránh bị GC giữa chừng.


async def remove_downed_player(bot, channel_id: int, user_id: int, *,
                                announce_down: bool = True) -> str | None:
    """Rút `user_id` khỏi lượt leo ở `channel_id` NẾU Sinh Mệnh Tuần của họ đã <= 0.

    Trả về:
        None      — không có run ở kênh này / người này không thuộc run / còn sống.
        "removed" — đã rút khỏi run, tổ đội CÒN người -> tiếp tục leo.
        "wiped"   — đã hết người: run bị xoá, Post sẽ bị xoá sau BABEL_WIPE_DELETE_DELAY_SECONDS.

    `announce_down=False` khi nơi gọi đã tự đăng dòng "X đã gục" (VD personal_skills)."""
    runs = getattr(bot, "active_babel_runs", None)
    run = runs.get(channel_id) if runs else None
    if run is None or user_id not in run.players:
        return None
    if economy.get_hardcore_hp(bot, user_id) > 0:
        return None

    channel = bot.get_channel(channel_id)
    run.remove_player(user_id)

    if run.players:
        if announce_down and channel is not None:
            try:
                await channel.send(
                    f"☠️ <@{user_id}> đã gục — bị đưa ra khỏi tầng. "
                    f"Tổ đội còn **{len(run.players)}** người, tiếp tục leo!"
                )
            except discord.HTTPException:
                pass
        return "removed"

    # 💀 TOÀN DIỆT — gỡ run NGAY (Task nền của Alice tự dừng ở nhịp kế: run is None).
    runs.pop(channel_id, None)
    if channel is not None:
        try:
            await channel.send(
                f"💀 **THẤT BẠI** — cả tổ đội đã gục, **Tầng {run.floor}** chưa hoàn thành. "
                f"Post này sẽ bị xoá sau **{BABEL_WIPE_DELETE_DELAY_SECONDS:.0f} giây**."
            )
        except discord.HTTPException:
            pass
    task = asyncio.create_task(_delete_wiped_post(bot, channel_id))
    _bg_tasks.add(task)
    task.add_done_callback(_bg_tasks.discard)
    return "wiped"


async def _delete_wiped_post(bot, channel_id: int) -> None:
    await asyncio.sleep(BABEL_WIPE_DELETE_DELAY_SECONDS)
    stop_encounter(bot, channel_id)   # no-op nếu Task nền đã tự dừng.
    channel = bot.get_channel(channel_id)
    if isinstance(channel, discord.Thread):
        try:
            await channel.delete(reason="Babel Tower: toàn đội gục khi tầng chưa dọn sạch — xoá Post, không giữ log.")
        except discord.HTTPException:
            pass


async def _handle_target_down(bot, channel_id: int, mob: dict, target_id: int,
                               hp_before: int | None) -> bool:
    """Gọi SAU khi đã đăng embed của 1 đòn Alice trúng `target_id`. Nếu họ vừa cạn Sinh
    Mệnh Tuần: đồng bộ role Đã Chết + đăng hồ sơ Nơi Tưởng Niệm (giống nhánh turn-based ở
    cogs/personal_skills.py::_handle_ko_if_needed()) rồi rút khỏi run / xử lý toàn diệt.
    Trả True nếu người đó vừa gục."""
    hp_after = economy.get_hardcore_hp(bot, target_id)
    if hp_after > 0:
        return False

    from core import personal_skill_duel as duel
    from core.hardcore_roles import sync_dead_role_for_member, announce_hardcore_death

    duel.clear_duel_transient_state(bot, target_id)
    channel = bot.get_channel(channel_id)
    guild = getattr(channel, "guild", None)
    member = guild.get_member(target_id) if guild is not None else None
    if member is not None:
        try:
            await sync_dead_role_for_member(bot, member)
        except discord.HTTPException:
            pass
        if hp_before is not None:
            try:
                await announce_hardcore_death(
                    bot, member, f"Bị **{mob['name']}** (Babel Tower) hạ gục.", hp_before, hp_after,
                )
            except discord.HTTPException:
                pass

    await remove_downed_player(bot, channel_id, target_id)
    return True


async def handle_terrain_death(bot, channel_id: int, target_id: int, hp_before: int,
                                cause_label: str = "gai rậm rạp") -> bool:
    """Y HỆT _handle_target_down() ở trên (đồng bộ role Đã Chết + đăng Nơi Tưởng Niệm
    + rút khỏi run/xử lý toàn diệt) nhưng dùng cho tử vong do ĐỊA HÌNH
    (`TerrainZone.instant_death` hoặc gai thường dồn về 0) — KHÔNG có `mob` tấn công
    thật nên không thể tái dùng thẳng _handle_target_down() (hàm đó đọc `mob["name"]`
    cho dòng thông báo). `cause_label` (mặc định "gai rậm rạp") thay cho tên quái trong
    embed Nơi Tưởng Niệm. Gọi SAU khi đã dùng babel_tower.apply_terrain_instant_death()/
    apply_terrain_hazard_damage() — `hp_before` truyền vào là giá trị TRƯỚC cú đó (dict
    trả về của 2 hàm đó có sẵn field này). Trả True nếu người đó vừa gục."""
    hp_after = economy.get_hardcore_hp(bot, target_id)
    if hp_after > 0:
        return False

    from core import personal_skill_duel as duel
    from core.hardcore_roles import sync_dead_role_for_member, announce_hardcore_death

    duel.clear_duel_transient_state(bot, target_id)
    channel = bot.get_channel(channel_id)
    guild = getattr(channel, "guild", None)
    member = guild.get_member(target_id) if guild is not None else None
    if member is not None:
        try:
            await sync_dead_role_for_member(bot, member)
        except discord.HTTPException:
            pass
        try:
            await announce_hardcore_death(
                bot, member, f"Bị **{cause_label}** (Babel Tower) hạ gục.", hp_before, hp_after,
            )
        except discord.HTTPException:
            pass

    await remove_downed_player(bot, channel_id, target_id)
    return True


def resume_encounter_if_needed(bot, channel_id: int) -> bool:
    """🔧 KHÔI PHỤC boss real-time SAU RESTART BOT. `bot.active_babel_runs` được lưu/nạp lại
    (core/storage.py) nhưng state + Task nền của encounter KHÔNG persist -> restart giữa trận
    thì Post còn, boss thì đứng im vĩnh viễn (tick_run() bỏ qua mob real-time). Hàm này dựng
    lại encounter (phase IDLE, boss ĐỨNG YÊN thì ngủ tới hành động kế tiếp) nếu `channel_id`
    có run với boss real-time CÒN SỐNG mà chưa có state. Idempotent, an toàn gọi nhiều lần;
    SYNC (create_task ngay trên event loop của bot). Trả True nếu vừa dựng lại."""
    if get_state(bot, channel_id) is not None:
        return False
    run = bot.active_babel_runs.get(channel_id) if hasattr(bot, "active_babel_runs") else None
    if run is None:
        return False
    for mob_id, mob in run.mobs.items():
        if (isinstance(mob, dict) and is_realtime_mob(mob) and bt.is_mob_alive(mob)
                and mob.get("realtime_profile_key") in BOSS_PROFILES):
            start_encounter(bot, channel_id, mob_id, mob)
            print(f"[babel_realtime_boss] Dựng lại encounter boss real-time ở kênh {channel_id} (sau restart).")
            return True
    return False


def resume_all_encounters(bot) -> int:
    """Gọi 1 lần lúc bot sẵn sàng (cogs/babel_party.py on_ready): dựng lại encounter cho MỌI
    run đang dở có boss real-time. Trả số encounter vừa dựng lại."""
    runs = getattr(bot, "active_babel_runs", None) or {}
    return sum(1 for channel_id in list(runs) if resume_encounter_if_needed(bot, channel_id))


def register_player_action(bot, channel_id: int) -> None:
    """Gọi từ MỌI lệnh hành động thật của người chơi (move/attack/kynang/skill...)
    trong lúc encounter real-time còn sống — cộng dồn đếm CD Vorpal Blade (quy đổi
    "sau 10 hành động", KHÔNG dùng đồng hồ thật cho phần CD này, xem
    core/babel_boss_alice.py::VORPAL_BLADE_CD_ACTIONS). No-op an toàn nếu kênh này
    không có encounter real-time nào đang chạy.

    🌹 MỚI — boss ĐỨNG YÊN (profile.STATIONARY=True, VD Briar Rose) giờ TỈNH DẬY
    ngay khi người chơi có HÀNH ĐỘNG ĐẦU TIÊN trên tầng, KHÔNG còn theo khoảng cách
    AGGRO_RANGE (yêu cầu mới thay cho bản quét bán kính cũ). Hàm này chạy ĐỒNG BỘ
    (gọi từ nhiều chỗ trong cogs/personal_skills.py mà KHÔNG await), nên KHÔNG tự
    gửi embed/tung skill (cần async) tại đây — chỉ bật cờ `wake_pending`;
    `_tick_stationary_boss()` đọc cờ này ở nhịp real-time KẾ TIẾP (tối đa
    TICK_INTERVAL_SECONDS=1s sau) để làm phần việc async thật."""
    resume_encounter_if_needed(bot, channel_id)   # 🔧 sau restart: dựng lại boss trước khi đếm hành động.
    state = get_state(bot, channel_id)
    if state is None or state["dead"]:
        return
    state["actions_since_vorpal"] += 1

    if not state["awake"] and not state.get("wake_pending"):
        profile = BOSS_PROFILES.get(state["profile_key"])
        if getattr(profile, "STATIONARY", False):
            state["wake_pending"] = True


def apply_stun(bot, channel_id: int, turns: int = 1) -> None:
    """Gọi khi 1 hiệu ứng CC/Đóng Băng/Choáng THẬT vừa áp lên boss real-time (VD
    Skill Thuỷ Đóng Băng) — huỷ NGAY telegraph đang bay dở (an toàn cho người chơi,
    đúng tinh thần "stun ngắt được combo") và chuyển sang PHASE_STUNNED trong
    `turns` NHỊP IDLE kế tiếp (không phải giây thật, để nhất quán với CD Vorpal
    Blade — boss real-time nhưng CC vẫn tính theo lượt như phần còn lại của bot)."""
    state = get_state(bot, channel_id)
    if state is None or state["dead"]:
        return
    state["telegraph"] = None
    state["phase"] = PHASE_STUNNED
    state["stunned_turns"] = max(state.get("stunned_turns", 0), turns)


# =================================================================
# 🗡️ ĐƯỜNG CHÉM AIR SLASH — 1 đường thẳng (Bresenham) từ vị trí Alice XUYÊN QUA
# người chơi tới tận rìa bản đồ (giống lưỡi kiếm Yoru thật — chém 1 đường dài, không
# phải chỉ tô 1 ô dưới chân mục tiêu), CỘNG bề ngang AIR_SLASH_WIDTH ô (chốt với
# người dùng = 3 ô ngang) để né đúng nghĩa phải TẠT NGANG ra khỏi cả bề rộng lưỡi
# kiếm, không phải chỉ nhích 1 ô bất kỳ như bản cũ.
# =================================================================
AIR_SLASH_WIDTH = 3  # số ô bề NGANG của lưỡi kiếm (vuông góc với hướng chém) — lẻ,
                       # tâm đường luôn nằm giữa (VD 3 -> lệch -1/0/+1 mỗi bên).


def _bresenham_line(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Toạ độ NGUYÊN từng ô trên đường thẳng (x0,y0)->(x1,y1), thuật toán Bresenham
    chuẩn — dùng để "chém" 1 đường liền mạch qua lưới ô vuông, không có ô nào bị
    nhảy cóc bỏ sót giữa 2 đầu."""
    cells: list[tuple[int, int]] = []
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        cells.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy
    return cells


def _air_slash_danger_cells(origin: dict, target: dict, chan_map: "fp.ChannelMap",
                             width: int = AIR_SLASH_WIDTH) -> list[dict]:
    """Trả về TOÀN BỘ ô (x, y) bị lưỡi Air Slash phủ lên — 1 đường thẳng bắt đầu
    ĐÚNG tại vị trí Alice (`origin`), đi XUYÊN QUA `target` (vị trí người chơi lúc
    tính đòn), kéo dài tới khi CHẠM RÌA bản đồ (không dừng lại ngay tại người chơi
    — 1 nhát chém thật không tự nhiên "biến mất" đúng lúc chạm mục tiêu), cộng thêm
    bề ngang `width` ô vuông góc với hướng chém tại MỖI điểm trên đường (giống lưỡi
    kiếm có bề dày thật, không phải 1 đường kẻ 1 pixel).

    Nếu Alice và người chơi ĐỨNG TRÙNG toạ độ (dx=dy=0, hiếm nhưng phải chặn chia 0)
    -> coi hướng chém là Đông (dx=1, dy=0) mặc định, không raise lỗi."""
    ox, oy = origin["x"], origin["y"]
    tx, ty = target["x"], target["y"]
    dx, dy = tx - ox, ty - oy
    if dx == 0 and dy == 0:
        dx = 1  # tránh hướng (0,0) không xác định — mặc định chém về Đông.

    # 🎯 Kéo dài đường chém từ origin, xuyên qua target, tới khi ra khỏi biên bản đồ
    # (nhân hướng lên đủ lớn rồi để Bresenham tự cắt qua từng ô, sau đó lọc lại theo
    # in_bounds() — đơn giản hơn giải phương trình biên chính xác, đủ dùng cho map
    # cỡ vài chục ô của Tháp Zenith).
    reach = chan_map.width + chan_map.height  # chắc chắn dư xa hơn đường chéo bản đồ.
    norm = max(abs(dx), abs(dy))
    far_x = ox + round(dx / norm * reach)
    far_y = oy + round(dy / norm * reach)

    center_line = _bresenham_line(ox, oy, far_x, far_y)

    # ↔️ Bề ngang: vector vuông góc với hướng chém (đảo trục + đổi dấu 1 trục), CHUẨN
    # HOÁ rồi nhân từng mức lệch -half..+half — cộng vào MỌI điểm trên center_line để
    # cả lưỡi kiếm dày `width` ô chứ không phải 1 đường mảnh 1 ô.
    perp_x, perp_y = -dy, dx
    perp_len = max(abs(perp_x), abs(perp_y)) or 1
    half = width // 2

    cells: set[tuple[int, int]] = set()
    for cx, cy in center_line:
        for offset in range(-half, half + 1):
            ox_off = cx + round(perp_x / perp_len * offset)
            oy_off = cy + round(perp_y / perp_len * offset)
            if chan_map.in_bounds(ox_off, oy_off):
                cells.add((ox_off, oy_off))

    return [{"x": x, "y": y} for x, y in cells]


def _build_danger_map_file(run: "bt.BabelRun", danger_zones: list[dict]) -> "discord.File | None":
    """Vẽ bản đồ PNG hiện tại của `run` (người chơi + quái CÒN SỐNG) kèm (các) ô đang
    bị Vorpal Blade đánh dấu tô ĐỎ — mirror ĐÚNG logic build players/mobs của
    cogs/babel_party.py::BabelPartyCog._render_map_file(), chỉ thêm tham số
    `danger_zones` mới của core/field_map_render.py::render_field_map(). Cho người
    chơi THẤY trực quan ô nào cần rời khỏi thay vì chỉ đọc text toạ độ/@mention.

    Trả None nếu render lỗi bất thường (VD môi trường thiếu Pillow) — nơi gọi tự bỏ
    qua, vẫn gửi được embed text/GIF flavor bình thường không kèm ảnh map."""
    try:
        players = [
            {"x": fs["x"], "y": fs["y"], "label": run.players[uid]["name"], "color_index": idx}
            for idx, (uid, fs) in enumerate(run.players_field.items())
            if uid in run.players
        ]
        mobs = [
            {"x": mob["x"], "y": mob["y"], "label": mob_id[1:], "is_boss": mob["is_boss"]}
            for mob_id, mob in run.mobs.items()
            if bt.is_mob_alive(mob)
        ]
        buf = render_field_map(
            run.chan_map, players=players, mobs=mobs,
            cell_size=DANGER_MAP_CELL_SIZE, danger_zones=danger_zones,
        )
        return discord.File(buf, filename="vorpal_blade_danger.png")
    except Exception:
        return None


# =================================================================
# 🔁 TASK NỀN — 1 vòng lặp/kênh, tick mỗi TICK_INTERVAL_SECONDS giây thật.
# =================================================================
async def _tick_loop(bot, channel_id: int) -> None:
    try:
        while True:
            await asyncio.sleep(TICK_INTERVAL_SECONDS)
            try:
                await _tick_once(bot, channel_id)
            except Exception:
                # 1 lỗi ở 1 nhịp KHÔNG được phép giết chết cả Task nền (encounter sẽ
                # "đứng hình" vĩnh viễn nếu Task chết oan) — log ngầm, thử lại nhịp
                # sau. Lỗi thật (data hỏng) sẽ lặp lại mỗi giây, dễ phát hiện qua log
                # console hơn là bot vào "trạng thái ma" không ai biết vì sao.
                import traceback
                traceback.print_exc()
            state = get_state(bot, channel_id)
            if state is None or state.get("dead"):
                return
    except asyncio.CancelledError:
        return


async def _tick_once(bot, channel_id: int) -> None:
    run = bot.active_babel_runs.get(channel_id) if hasattr(bot, "active_babel_runs") else None
    state = get_state(bot, channel_id)
    if run is None or state is None:
        stop_encounter(bot, channel_id)
        return

    profile = BOSS_PROFILES.get(state["profile_key"])

    mob = run.mobs.get(state["mob_id"])
    if mob is None or not bt.is_mob_alive(mob):
        await _announce_death(bot, channel_id, run, mob, profile)
        stop_encounter(bot, channel_id)
        return

    if not run.players:
        return  # cả team đã rời/rớt hết — chờ dọn dẹp ở tầng Cog, Task cứ đứng yên.

    if profile is None:
        stop_encounter(bot, channel_id)
        return

    # 🌹 MỚI — boss ĐỨNG YÊN (profile.STATIONARY=True, VD Briar Rose) đi theo NHÁNH
    # RIÊNG hoàn toàn (_tick_stationary_boss()), KHÔNG chạm gì tới các phase/hàm bên
    # dưới vốn viết CHUYÊN cho Vorpal Blade (Execute/Ranged-Melee) của Alice.
    if getattr(profile, "STATIONARY", False):
        await _tick_stationary_boss(bot, channel_id, run, mob, state, profile)
        return

    phase = state["phase"]
    if phase == PHASE_STUNNED:
        state["stunned_turns"] -= 1
        if state["stunned_turns"] <= 0:
            state["phase"] = PHASE_IDLE
            state["next_idle_action_at"] = time.time() + ALICE_IDLE_ACTION_INTERVAL_SECONDS
        return

    if phase == PHASE_TELEGRAPH_RANGED:
        await _tick_telegraph_ranged(bot, channel_id, run, mob, state, profile)
        return

    if phase == PHASE_TELEGRAPH_MELEE:
        await _tick_telegraph_melee(bot, channel_id, run, mob, state, profile)
        return

    if phase in (PHASE_TALKING, PHASE_THINKING, PHASE_APPROACHING):
        # 3 pha này CHỈ tồn tại đúng 1 nhịp (hiển thị embed xong là rơi lại IDLE ngay
        # nhịp sau) — xử lý xong ở _tick_idle_action() lúc quyết định, không cần xử
        # lý riêng ở đây, rơi thẳng về IDLE để chờ mốc hành động kế tiếp.
        state["phase"] = PHASE_IDLE

    if phase == PHASE_IDLE and time.time() >= state["next_idle_action_at"]:
        await _tick_idle_action(bot, channel_id, run, mob, state, profile)


def _nearest_player(run: "bt.BabelRun", origin: dict) -> tuple[int, dict, float] | None:
    best = None
    for uid, field_state in run.players_field.items():
        d = fp.distance_3d(origin, field_state)
        if best is None or d < best[2]:
            best = (uid, field_state, d)
    return best


async def _tick_idle_action(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                             state: dict, profile) -> None:
    """1 nhịp hành động của boss khi KHÔNG có telegraph nào đang bay — quyết định
    theo thứ tự ưu tiên: Vorpal Blade sẵn sàng (đủ CD) > nói chuyện/suy nghĩ (random
    nhỏ) > tiếp cận + đánh thường (mặc định)."""
    state["next_idle_action_at"] = time.time() + ALICE_IDLE_ACTION_INTERVAL_SECONDS

    if state["actions_since_vorpal"] >= profile.VORPAL_BLADE_CD_ACTIONS:
        await _start_vorpal_blade(bot, channel_id, run, mob, state, profile)
        return

    if random.random() < profile.ALICE_TALK_CHANCE:
        await _announce_talk(bot, channel_id, profile)
        return

    await _approach_and_basic_attack(bot, channel_id, run, mob, state, profile)


async def _approach_and_basic_attack(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                      state: dict, profile) -> None:
    # 🏹 Tầm đánh thường — mid-boss real-time (Alice) TẦM XA, dùng
    # profile.ALICE_BASIC_ATTACK_RANGE (mặc định = bt.RANGED_RANGE = 11 ô, khớp đúng
    # tầm quái tầm xa/người chơi ở core/babel_tower.py) THAY VÌ ép áp sát
    # bt.MELEE_RANGE (1 ô) như quái cận chiến thường — profile khác chưa khai báo
    # field này vẫn fallback về hành vi cận chiến cũ, không crash.
    basic_range = getattr(profile, "ALICE_BASIC_ATTACK_RANGE", bt.MELEE_RANGE)

    origin = {"x": mob["x"], "y": mob["y"], "z": mob["z"]}
    nearest = _nearest_player(run, origin)
    if nearest is None:
        return
    uid, target_field, dist = nearest

    if dist <= basic_range:
        result = bt.resolve_monster_hit_on_player(bot, mob, uid, _player_level(bot, uid))
        await _send_combat_result(bot, channel_id, uid, result, profile.ALICE_ASSETS.get("atk_embed"), mob)
        await _handle_target_down(bot, channel_id, mob, uid, result["hp_before"])
        return

    # Chưa đủ gần — tiến 1 bước về phía người chơi gần nhất (KHÔNG bỏ qua địa hình,
    # đơn giản hoá bằng cách nhích thẳng trục lệch nhiều hơn trước, đủ dùng cho 1
    # mid-boss đơn lẻ không cần pathfinding phức tạp).
    dx = target_field["x"] - mob["x"]
    dy = target_field["y"] - mob["y"]
    if abs(dx) >= abs(dy) and dx != 0:
        mob["x"] += 1 if dx > 0 else -1
    elif dy != 0:
        mob["y"] += 1 if dy > 0 else -1
    channel = bot.get_channel(channel_id)
    if channel is not None and profile.ALICE_ASSETS.get("move_embed"):
        embed = discord.Embed(title=f"{mob['name']} tiến lại gần...", color=0xB63A3A)
        embed.set_image(url=profile.ALICE_ASSETS["move_embed"])
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass


def _player_level(bot, user_id: int) -> int:
    from core import user_level
    return user_level.get_level(bot, user_id)


async def _announce_talk(bot, channel_id: int, profile) -> None:
    channel = bot.get_channel(channel_id)
    if channel is None:
        return
    line = random.choice(profile.ALICE_TALK_LINES)
    # Tên/màu người nói lấy từ PROFILE của boss (TALK_TITLE/TALK_COLOR) — trước đây hardcode
    # "🃏 Alice" nên Briar Rose nói mà embed lại ghi tên Alice. Thiếu key -> giữ nguyên Alice.
    embed = discord.Embed(
        title=getattr(profile, "TALK_TITLE", "🃏 Alice"),
        description=line,
        color=getattr(profile, "TALK_COLOR", 0x7FB2D9),
    )
    thinking_url = profile.ALICE_ASSETS.get("thinking_embed")
    if thinking_url:
        embed.set_thumbnail(url=thinking_url)
    try:
        await channel.send(embed=embed)
    except discord.HTTPException:
        pass


async def _announce_death(bot, channel_id: int, run, mob: dict | None, profile=None) -> None:
    """⚠️ SỬA — bản trước hardcode `alice.ALICE_ASSETS["death_embed"]` bất kể boss nào
    vừa chết (bug: Briar Rose chết vẫn hiện ảnh chết của Alice). Giờ dùng ĐÚNG assets
    của `profile` (module boss vừa chết) — `profile=None` (VD state đã bị dọn trước
    khi tick tới đây) fallback về KHÔNG có ảnh, vẫn gửi được embed text."""
    channel = bot.get_channel(channel_id)
    if channel is None or mob is None:
        return
    embed = discord.Embed(
        title=f"💀 {mob['name']} đã gục ngã!",
        description="Sinh Mệnh vừa cạn về 0.",
        color=0x2C2C2C,
    )
    death_url = profile.ALICE_ASSETS.get("death_embed") if profile is not None else None
    if death_url:
        embed.set_image(url=death_url)
    try:
        await channel.send(embed=embed)
    except discord.HTTPException:
        pass


def _counter_suffix(mob: dict | None, result: dict) -> str:
    """Dòng PHẢN ĐÒN (Thủy Thần Lưu / Skill Thuỷ counter_attack) gắn thêm vào embed đòn boss.
    babel_tower.resolve_monster_hit_on_player() đã trừ sẵn vào mob["hp"]; boss chết vì phản đòn thì
    _tick_once() nhịp sau tự đăng embed gục ngã. Rỗng nếu không có phản đòn."""
    counter = result.get("counter_damage", 0) if result else 0
    if counter <= 0 or mob is None:
        return ""
    line = f"\n🔁 **PHẢN ĐÒN!** phản lại **{counter}** sát thương vào **{mob['name']}**"
    if bt.is_mob_alive(mob):
        line += f" (HP `{mob['hp']}`/`{mob['max_hp']}`)."
    else:
        line += " — ☠️ **đã gục vì phản đòn!**"
    return line


async def _send_combat_result(bot, channel_id: int, target_id: int, result: dict,
                               image_url: str | None, mob: dict | None = None) -> None:
    channel = bot.get_channel(channel_id)
    if channel is None:
        return
    if result.get("evaded"):
        desc = f"<@{target_id}> đã NÉ được đòn tấn công!"
    else:
        desc = (
            f"<@{target_id}> nhận **{result['damage']}** sát thương "
            f"(`{result['hp_before']}` ➜ `{result['hp_after']}` / `{result['target_cap']}`)"
        ) + _counter_suffix(mob, result)
    embed = discord.Embed(title="⚔️ Alice tấn công!", description=desc, color=0xB63A3A)
    if image_url:
        embed.set_image(url=image_url)
    try:
        await channel.send(embed=embed)
    except discord.HTTPException:
        pass


# =================================================================
# 🗡️ VORPAL BLADE — random Ranged (Air Slash) / Melee.
# =================================================================
async def _start_vorpal_blade(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                               state: dict, profile) -> None:
    state["actions_since_vorpal"] = 0
    origin = {"x": mob["x"], "y": mob["y"], "z": mob["z"]}
    nearest = _nearest_player(run, origin)
    if nearest is None:
        return
    target_id, target_field, dist = nearest

    kind = "ranged" if random.random() < 0.5 else "melee"
    channel = bot.get_channel(channel_id)

    if kind == "ranged":
        state["phase"] = PHASE_TELEGRAPH_RANGED
        origin = {"x": mob["x"], "y": mob["y"]}
        target_now = run.players_field[target_id]
        state["telegraph"] = {
            "kind": "ranged",
            "target_id": target_id,
            "hit_index": 0,
            "next_hit_at": time.time() + profile.AIR_SLASH_HIT_DELAY_SECONDS,
            # 🗡️ ĐƯỜNG CHÉM (không còn là 1 ô) — chém từ vị trí Alice xuyên qua người
            # chơi tới rìa bản đồ, bề ngang AIR_SLASH_WIDTH ô — xem _air_slash_danger_cells().
            "danger_cells": _air_slash_danger_cells(origin, target_now, run.chan_map),
        }
        if channel is not None:
            embed = discord.Embed(
                title="🗡️ Alice thi triển Vorpal Blade — Air Slash!",
                description=(
                    f"3 nhát chém không gian đang lao tới <@{target_id}> — "
                    f"**RA KHỎI TOÀN BỘ ĐƯỜNG CHÉM ĐỎ** (rộng {AIR_SLASH_WIDTH} ô, "
                    f"tạt hẳn sang bên chứ không chỉ nhích 1 ô) trong "
                    f"{profile.AIR_SLASH_HIT_DELAY_SECONDS:.0f}s/đòn để né!"
                ),
                color=0xC0392B,
            )
            air_slash_url = profile.ALICE_ASSETS.get("air_slash_embed")
            if air_slash_url:
                # 🖼️ Ảnh flavor giữ vai trò THUMBNAIL (nhỏ, góc phải) — ảnh MAIN giờ
                # dành cho bản đồ ô nguy hiểm THẬT bên dưới, vì đó mới là thông tin
                # người chơi cần hành động theo, không phải cùng 1 GIF lặp lại mọi lần.
                embed.set_thumbnail(url=air_slash_url)
            map_file = _build_danger_map_file(run, state["telegraph"]["danger_cells"])
            if map_file is not None:
                embed.set_image(url=f"attachment://{map_file.filename}")
            try:
                if map_file is not None:
                    await channel.send(embed=embed, file=map_file)
                else:
                    await channel.send(embed=embed)
            except discord.HTTPException:
                pass
    else:
        state["phase"] = PHASE_TELEGRAPH_MELEE
        state["telegraph"] = {
            "kind": "melee",
            "target_id": target_id,
            "warning_origin": dict(target_field),
            "resolve_at": time.time() + profile.MELEE_WARNING_SECONDS,
        }
        if channel is not None:
            embed = discord.Embed(
                title="⚠️ Cảm Nhận Nguy Hiểm!",
                description=(
                    f"<@{target_id}> — Alice sắp áp sát chém liên hoàn! LÙI RA XA "
                    f"ÍT NHẤT **{profile.MELEE_WARNING_SAFE_DISTANCE:.0f} ô** trong "
                    f"**{profile.MELEE_WARNING_SECONDS:.0f} giây** để né!"
                ),
                color=0xE67E22,
            )
            map_file = _build_danger_map_file(run, [state["telegraph"]["warning_origin"]])
            if map_file is not None:
                embed.set_image(url=f"attachment://{map_file.filename}")
            try:
                if map_file is not None:
                    await channel.send(embed=embed, file=map_file)
                else:
                    await channel.send(embed=embed)
            except discord.HTTPException:
                pass


async def _tick_telegraph_ranged(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                  state: dict, profile) -> None:
    tel = state["telegraph"]
    if time.time() < tel["next_hit_at"]:
        return

    target_id = tel["target_id"]
    target_field = run.players_field.get(target_id)
    channel = bot.get_channel(channel_id)

    if target_field is None:
        # Người chơi đã rời trận giữa chừng — huỷ telegraph, không có gì để đánh nữa.
        state["phase"] = PHASE_IDLE
        state["telegraph"] = None
        return

    # Né đúng nghĩa: không đứng trên BẤT KỲ ô nào thuộc đường chém (không chỉ 1 ô).
    danger_coords = {(c["x"], c["y"]) for c in tel["danger_cells"]}
    dodged = (target_field["x"], target_field["y"]) not in danger_coords

    if dodged:
        if channel is not None:
            try:
                await channel.send(f"💨 <@{target_id}> đã né kịp nhát Air Slash thứ {tel['hit_index'] + 1}!")
            except discord.HTTPException:
                pass
    else:
        if await _resolve_vorpal_hit(bot, channel_id, mob, target_id, state, profile):
            # Mục tiêu vừa gục -> dừng cả chuỗi Air Slash, không chém tiếp vào xác.
            state["phase"] = PHASE_IDLE
            state["telegraph"] = None
            state["next_idle_action_at"] = time.time() + ALICE_IDLE_ACTION_INTERVAL_SECONDS
            return

    tel["hit_index"] += 1
    if tel["hit_index"] >= profile.VORPAL_BLADE_HITS:
        state["phase"] = PHASE_IDLE
        state["telegraph"] = None
        state["next_idle_action_at"] = time.time() + ALICE_IDLE_ACTION_INTERVAL_SECONDS
    else:
        # Đòn kế tiếp tính LẠI đường chém — vẫn từ vị trí Alice hiện tại, xuyên qua
        # đúng ô người chơi đang đứng NGAY LÚC NÀY (họ có thể đã né sang chỗ khác) —
        # mirror đúng tả "đánh dấu lại mỗi đòn", chỉ khác là cả đường chứ không phải 1 ô.
        origin = {"x": mob["x"], "y": mob["y"]}
        tel["danger_cells"] = _air_slash_danger_cells(origin, target_field, run.chan_map)
        tel["next_hit_at"] = time.time() + profile.AIR_SLASH_HIT_DELAY_SECONDS
        if channel is not None:
            map_file = _build_danger_map_file(run, tel["danger_cells"])
            if map_file is not None:
                try:
                    await channel.send(
                        content=(
                            f"🗡️ Nhát Air Slash thứ {tel['hit_index'] + 1} đang khoá vào đường "
                            f"chém mới xuyên qua <@{target_id}> — rời khỏi TOÀN BỘ vệt đỏ "
                            f"(rộng {AIR_SLASH_WIDTH} ô) trong {profile.AIR_SLASH_HIT_DELAY_SECONDS:.0f}s để né!"
                        ),
                        file=map_file,
                    )
                except discord.HTTPException:
                    pass


async def _tick_telegraph_melee(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                 state: dict, profile) -> None:
    tel = state["telegraph"]
    if time.time() < tel["resolve_at"]:
        return

    target_id = tel["target_id"]
    target_field = run.players_field.get(target_id)
    channel = bot.get_channel(channel_id)
    state["phase"] = PHASE_IDLE
    state["telegraph"] = None
    state["next_idle_action_at"] = time.time() + ALICE_IDLE_ACTION_INTERVAL_SECONDS

    if target_field is None:
        return

    dist = fp.distance_3d(tel["warning_origin"], target_field)
    if dist >= profile.MELEE_WARNING_SAFE_DISTANCE:
        if channel is not None:
            try:
                await channel.send(f"💨 <@{target_id}> đã lùi đủ xa, né trọn vẹn đòn áp sát của Alice!")
            except discord.HTTPException:
                pass
        return

    if channel is not None:
        try:
            await channel.send(f"⚔️ <@{target_id}> KHÔNG kịp né — Alice áp sát chém liên hoàn 3 nhát!")
        except discord.HTTPException:
            pass
    for _ in range(profile.VORPAL_BLADE_HITS):
        target_down = await _resolve_vorpal_hit(
            bot, channel_id, mob, target_id, state, profile,
            image_override=profile.ALICE_ASSETS.get("melee_chem_embed"),
        )
        if target_down:
            break   # mục tiêu đã gục giữa combo -> không chém tiếp nhát còn lại vào xác.


async def _resolve_vorpal_hit(bot, channel_id: int, mob: dict, target_id: int,
                               state: dict, profile, image_override: str | None = None) -> bool:
    """1 hit THẬT của Vorpal Blade — Execute nếu mục tiêu đang <20% trần, ngược lại
    roll dmg = ATK tuyệt đối × VORPAL_BLADE_MULT (bỏ qua Trait 2 Time Phase né tự nhiên —
    né đó CHỈ áp cho đòn NGƯỜI CHƠI nhắm vào Alice, KHÔNG áp ngược lại cho đòn của
    chính Alice)."""
    cap = economy.hardcore_hp_cap(bot, target_id)
    hp_before = economy.get_hardcore_hp(bot, target_id)
    hp_percent = hp_before / cap if cap > 0 else 0.0

    if profile.is_execute_ready(hp_percent):
        economy.admin_remove_hardcore_hp(bot, target_id)  # amount=None -> về thẳng 0.
        hp_after = economy.get_hardcore_hp(bot, target_id)
        desc = f"☠️ **EXECUTE!** <@{target_id}> gục hẳn (`{hp_before}` ➜ `{hp_after}`)."
    else:
        result = bt.resolve_monster_hit_on_player(
            bot, mob, target_id, _player_level(bot, target_id),
            damage_multiplier=profile.VORPAL_BLADE_MULT,
        )
        hp_after = result["hp_after"]
        if result.get("evaded"):
            desc = f"💨 <@{target_id}> né được 1 nhát Vorpal Blade!"
        else:
            desc = (
                f"<@{target_id}> nhận **{result['damage']}** sát thương "
                f"(`{result['hp_before']}` ➜ `{result['hp_after']}` / `{result['target_cap']}`)"
            ) + _counter_suffix(mob, result)

    state["hits_landed_total"] += 1
    profile.apply_lost_in_wonder_tick(state["hits_landed_total"])

    channel = bot.get_channel(channel_id)
    if channel is not None:
        embed = discord.Embed(title="🗡️ Vorpal Blade!", description=desc, color=0x8E1B1B)
        img = image_override or profile.ALICE_ASSETS.get("air_slash_embed")
        if img:
            embed.set_image(url=img)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass

    # ☠️ Đăng embed đòn TRƯỚC, rồi mới xử lý gục/toàn diệt — người chơi thấy nhát chí mạng.
    return await _handle_target_down(bot, channel_id, mob, target_id, hp_before)

# =================================================================
# 🌹 BRIAR ROSE (và bất kỳ boss real-time ĐỨNG YÊN nào sau này, profile.STATIONARY=
# True) — NHÁNH RIÊNG hoàn toàn, KHÔNG đụng gì tới Vorpal Blade/Execute/Ranged-Melee
# của Alice ở trên. Xem core/babel_boss_briar_rose.py cho toàn bộ số liệu/công thức
# thuần — file này CHỈ lo phần "nối dây" (đọc state thật, gửi embed thật, trừ/hồi HP
# thật qua core/babel_tower.py).
# =================================================================
async def _tick_stationary_boss(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                 state: dict, profile) -> None:
    now = time.time()
    _apply_passive_ticks(mob, state, profile, now)
    _expire_player_debuffs(state, now)

    phase = state["phase"]
    if phase == PHASE_STUNNED:
        state["stunned_turns"] -= 1
        if state["stunned_turns"] <= 0:
            state["phase"] = PHASE_IDLE
        return

    if phase == PHASE_TELEGRAPH_LINE:
        await _tick_telegraph_line(bot, channel_id, run, mob, state, profile)
        return

    if phase == PHASE_TELEGRAPH_FIELD:
        await _tick_telegraph_field(bot, channel_id, run, mob, state, profile)
        return

    if phase != PHASE_IDLE:
        state["phase"] = PHASE_IDLE   # PHASE_TALKING chỉ tồn tại đúng 1 nhịp, giống Alice.

    if not state["awake"]:
        # 🌹 THAY ĐỔI — tỉnh dậy theo cờ `wake_pending` (do register_player_action()
        # bật ngay khi người chơi có HÀNH ĐỘNG ĐẦU TIÊN trên tầng), KHÔNG còn quét
        # khoảng cách AGGRO_RANGE mỗi nhịp như bản cũ. Chưa ai hành động gì -> cờ vẫn
        # False -> bỏ qua nhịp này, KHÔNG tỉnh.
        if not state.get("wake_pending"):
            return
        origin = {"x": mob["x"], "y": mob["y"], "z": mob["z"]}
        nearest = _nearest_player(run, origin)
        if nearest is None:
            return  # phòng thủ — vừa có hành động nhưng không còn ai trên bản đồ (hiếm).
        state["awake"] = True
        state["wake_pending"] = False
        state["next_rejuvenation_at"] = now + profile.REJUVENATION_INTERVAL_SECONDS
        state["next_idle_action_at"] = now + STATIONARY_IDLE_TICK_SECONDS
        await _announce_wake(bot, channel_id, mob, profile, nearest[0])
        # "CHẮC CHẮN xảy ra khi vừa tỉnh" (yêu cầu gốc) — tung ngay 1 lần kiểu (1).
        await _start_entangle_line(bot, channel_id, run, mob, state, profile)
        return

    if now < state["next_idle_action_at"]:
        return
    state["next_idle_action_at"] = now + STATIONARY_IDLE_TICK_SECONDS

    if state["actions_since_vorpal"] >= profile.ENTANGLE_CD_ACTIONS:
        if random.random() < 0.5:
            await _start_entangle_line(bot, channel_id, run, mob, state, profile)
        else:
            await _start_entangle_field(bot, channel_id, run, mob, state, profile)
        return

    if random.random() < profile.ALICE_TALK_CHANCE:
        await _announce_talk(bot, channel_id, profile)


def _apply_passive_ticks(mob: dict, state: dict, profile, now: float) -> None:
    """Trait tự động — CHẠY MỖI NHỊP, kể cả lúc đang telegraph/choáng (đúng mô tả
    "trait 1/2 auto kích hoạt"). No-op nếu boss CHƯA tỉnh (chưa ai vào AGGRO_RANGE) —
    tránh hồi máu/tính DEF vô nghĩa trước khi trận thật sự bắt đầu."""
    if not state["awake"] or state["next_rejuvenation_at"] is None:
        return

    # 🩹 Vine Barrier — lọc bỏ stack hết hạn, TÍNH LẠI DEF hiệu dụng ngay (dùng cho cả
    # % giảm dmg người chơi gây ra LẪN sát thương gốc của Entangle kế tiếp).
    stacks = [t for t in state["vine_barrier_stacks"] if t > now]
    state["vine_barrier_stacks"] = stacks
    current_def = profile.vine_barrier_current_def_absolute(len(stacks))
    mob["def_absolute"] = current_def
    mob["def_mitigation_percent"] = current_def / (current_def + profile.BOSS_DEF_MITIGATION_FORMULA_K)

    # 🌱 Rejuvenation — hồi máu định kỳ, không vượt max_hp.
    if now >= state["next_rejuvenation_at"]:
        heal = profile.rejuvenation_heal_amount(mob["max_hp"])
        mob["hp"] = min(mob["max_hp"], mob["hp"] + heal)
        state["next_rejuvenation_at"] = now + profile.REJUVENATION_INTERVAL_SECONDS


def _expire_player_debuffs(state: dict, now: float) -> None:
    debuffs = state.get("player_debuffs")
    if not debuffs:
        return
    for uid in [u for u, d in debuffs.items() if d["expire_at"] <= now]:
        debuffs.pop(uid, None)


def get_player_speed_multipliers(bot, channel_id: int, user_id: int) -> tuple[float, float]:
    """(mov_mult, atkspd_mult) HIỆN TẠI của `user_id` do debuff Entangle (Briar Rose)
    gây ra — (1.0, 1.0) nếu không có debuff nào đang hiệu lực.

    ⚠️ CHƯA CÓ NƠI NÀO GỌI HÀM NÀY THẬT — bot hiện tại (theo các file được cung cấp)
    KHÔNG có cogs/personal_skills.py để biết chính xác đoạn nào tính cooldown giữa
    2 lệnh !babel_move/!attack của người chơi. Hàm này CHỈ lưu/tính đúng state; nơi
    xử lý lệnh di chuyển/đánh thật CẦN tự gọi hàm này và nhân thêm vào cooldown/tốc độ
    tương ứng để debuff có hiệu lực THẬT trong trận (xem "CẦN TÍCH HỢP ENGINE" cuối
    core/babel_boss_briar_rose.py)."""
    state = get_state(bot, channel_id)
    if state is None:
        return (1.0, 1.0)
    d = state.get("player_debuffs", {}).get(user_id)
    if d is None or d["expire_at"] <= time.time():
        return (1.0, 1.0)
    return (d["mov_mult"], d["atkspd_mult"])


async def _announce_wake(bot, channel_id: int, mob: dict, profile, target_id: int) -> None:
    channel = bot.get_channel(channel_id)
    if channel is None:
        return
    embed = discord.Embed(
        title=f"⚠️ {mob['name']} tỉnh dậy!",
        description=f"<@{target_id}> đã vào tầm — các cành gai bắt đầu chuyển động...",
        color=0xB63A3A,
    )
    # 🌹 MỚI — ảnh lúc Briar Rose vừa tỉnh (khác ảnh "info_card" đã gửi lúc vào tầng
    # và khác "entangle_cast_embed" của lúc thi triển skill), CHỈ dùng nếu profile có
    # khai "wake_embed" (Alice hiện chưa có key này -> .get() an toàn, không lỗi).
    wake_url = getattr(profile, "ALICE_ASSETS", {}).get("wake_embed") if profile is not None else None
    if wake_url:
        embed.set_image(url=wake_url)
    try:
        await channel.send(embed=embed)
    except discord.HTTPException:
        pass


# -----------------------------------------------------------------
# Kiểu (1) — đường gai xuyên đất, TÁI DÙNG đúng thuật toán vệt Air Slash
# (_air_slash_danger_cells(), Bresenham + bề ngang) vì cơ chế né Y HỆT nhau.
# -----------------------------------------------------------------
async def _start_entangle_line(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                state: dict, profile) -> None:
    state["actions_since_vorpal"] = 0
    origin = {"x": mob["x"], "y": mob["y"], "z": mob["z"]}
    nearest = _nearest_player(run, origin)
    if nearest is None:
        return
    target_id, target_field, _dist = nearest

    danger_cells = _air_slash_danger_cells(
        {"x": mob["x"], "y": mob["y"]}, target_field, run.chan_map,
        width=profile.ROOT_SPIKE_LINE_WIDTH,
    )
    state["phase"] = PHASE_TELEGRAPH_LINE
    state["telegraph"] = {
        "kind": profile.CAST_KIND_LINE,
        "target_id": target_id,
        "danger_cells": danger_cells,
        "resolve_at": time.time() + profile.ROOT_SPIKE_HIT_DELAY_SECONDS,
    }

    channel = bot.get_channel(channel_id)
    if channel is not None:
        embed = discord.Embed(
            title=f"🌵 {mob['name']} thi triển Entangle — đường gai xuyên đất!",
            description=(
                f"1 đường gai đang mọc lên nhắm <@{target_id}> — RA KHỎI TOÀN BỘ vệt "
                f"đỏ (rộng {profile.ROOT_SPIKE_LINE_WIDTH} ô) trong "
                f"{profile.ROOT_SPIKE_HIT_DELAY_SECONDS:.0f}s để né!"
            ),
            color=0xC0392B,
        )
        cast_url = profile.BOSS_ASSETS.get("entangle_cast_embed")
        if cast_url:
            embed.set_thumbnail(url=cast_url)
        map_file = _build_danger_map_file(run, danger_cells)
        if map_file is not None:
            embed.set_image(url=f"attachment://{map_file.filename}")
        try:
            if map_file is not None:
                await channel.send(embed=embed, file=map_file)
            else:
                await channel.send(embed=embed)
        except discord.HTTPException:
            pass


async def _tick_telegraph_line(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                state: dict, profile) -> None:
    tel = state["telegraph"]
    if time.time() < tel["resolve_at"]:
        return
    target_id = tel["target_id"]
    target_field = run.players_field.get(target_id)
    state["phase"] = PHASE_IDLE
    state["telegraph"] = None

    if target_field is None:
        return  # người chơi đã rời trận giữa chừng.

    danger_coords = {(c["x"], c["y"]) for c in tel["danger_cells"]}
    dodged = (target_field["x"], target_field["y"]) not in danger_coords
    channel = bot.get_channel(channel_id)
    if dodged:
        if channel is not None:
            try:
                await channel.send(f"💨 <@{target_id}> đã né kịp đường gai của {mob['name']}!")
            except discord.HTTPException:
                pass
        return

    await _resolve_entangle_hit(bot, channel_id, mob, target_id, state, profile)


# -----------------------------------------------------------------
# Kiểu (2) — nhiều khối vuông đỏ random (1x1/2x2/3x3), cảnh báo trước rồi gai trồi
# lên đồng loạt — KHÁC Air Slash ở chỗ nhiều vùng RỜI RẠC cùng lúc thay vì 1 đường.
# -----------------------------------------------------------------
def _random_square_zones(chan_map: "fp.ChannelMap", profile) -> list[dict]:
    count = random.randint(*profile.SPIKE_FIELD_ZONE_COUNT_RANGE)
    cells: set[tuple[int, int]] = set()
    for _ in range(count):
        size = random.choice(profile.SPIKE_FIELD_ZONE_SIZES)
        ox = random.randint(0, max(0, chan_map.width - size))
        oy = random.randint(0, max(0, chan_map.height - size))
        for dx in range(size):
            for dy in range(size):
                x, y = ox + dx, oy + dy
                if chan_map.in_bounds(x, y):
                    cells.add((x, y))
    return [{"x": x, "y": y} for x, y in cells]


async def _start_entangle_field(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                 state: dict, profile) -> None:
    state["actions_since_vorpal"] = 0
    zones = _random_square_zones(run.chan_map, profile)
    state["phase"] = PHASE_TELEGRAPH_FIELD
    state["telegraph"] = {
        "kind": profile.CAST_KIND_FIELD,
        "danger_cells": zones,
        "resolve_at": time.time() + profile.SPIKE_FIELD_WARNING_SECONDS,
    }

    channel = bot.get_channel(channel_id)
    if channel is not None:
        embed = discord.Embed(
            title=f"🌵 {mob['name']} thi triển Entangle — cọc gai trồi lên!",
            description=(
                f"Nhiều khối gai sắp trồi lên khắp bản đồ — TRÁNH XA MỌI Ô ĐỎ trong "
                f"{profile.SPIKE_FIELD_WARNING_SECONDS:.0f}s để né!"
            ),
            color=0xC0392B,
        )
        cast_url = profile.BOSS_ASSETS.get("entangle_cast_embed")
        if cast_url:
            embed.set_thumbnail(url=cast_url)
        map_file = _build_danger_map_file(run, zones)
        if map_file is not None:
            embed.set_image(url=f"attachment://{map_file.filename}")
        try:
            if map_file is not None:
                await channel.send(embed=embed, file=map_file)
            else:
                await channel.send(embed=embed)
        except discord.HTTPException:
            pass


async def _tick_telegraph_field(bot, channel_id: int, run: "bt.BabelRun", mob: dict,
                                 state: dict, profile) -> None:
    tel = state["telegraph"]
    if time.time() < tel["resolve_at"]:
        return
    state["phase"] = PHASE_IDLE
    state["telegraph"] = None

    danger_coords = {(c["x"], c["y"]) for c in tel["danger_cells"]}
    channel = bot.get_channel(channel_id)
    hit_anyone = False
    for target_id, fs in list(run.players_field.items()):
        if (fs["x"], fs["y"]) not in danger_coords:
            continue
        hit_anyone = True
        if not bt.is_mob_alive(mob):
            break
        await _resolve_entangle_hit(bot, channel_id, mob, target_id, state, profile)

    if not hit_anyone and channel is not None:
        try:
            await channel.send(f"💨 Cả tổ đội đã né sạch cọc gai của {mob['name']}!")
        except discord.HTTPException:
            pass


async def _resolve_entangle_hit(bot, channel_id: int, mob: dict, target_id: int,
                                 state: dict, profile) -> bool:
    """1 đòn TRÚNG Entangle (CẢ 2 kiểu cast) — sát thương = ATK gốc + phần riêng dựa
    trên DEF HIỆN TẠI của Briar Rose (đã cộng Vine Barrier nếu có — `mob["def_absolute"]`
    được `_apply_passive_ticks()` cập nhật mỗi nhịp), CỘNG debuff -MOV/-ATKSPD lên mục
    tiêu. KHÔNG có Execute (khác Vorpal Blade của Alice — Briar Rose không có cơ chế
    đó, đúng số liệu gốc)."""
    current_def = mob.get("def_absolute", profile.BOSS_DEF_ABSOLUTE)
    total_dmg = profile.entangle_total_damage(current_def)
    effective_atk = profile.briar_rose_effective_atk()
    # `resolve_monster_hit_on_player()` nhân sát thương gốc (atk_absolute) với 1 hệ số
    # — quy đổi tổng dmg Entangle thành ĐÚNG hệ số này (mirror cách Alice dùng
    # VORPAL_BLADE_MULT), KHÔNG cần sửa gì thêm ở core/babel_tower.py.
    multiplier = total_dmg / effective_atk if effective_atk > 0 else 1.0

    result = bt.resolve_monster_hit_on_player(
        bot, mob, target_id, _player_level(bot, target_id), damage_multiplier=multiplier,
    )

    state["hits_landed_total"] += 1
    if profile.apply_vine_barrier_tick(state["hits_landed_total"]):
        stacks = state["vine_barrier_stacks"]
        stacks.append(time.time() + profile.VINE_BARRIER_DURATION_SECONDS)
        if len(stacks) > profile.VINE_BARRIER_MAX_STACKS:
            del stacks[: len(stacks) - profile.VINE_BARRIER_MAX_STACKS]

    if not result.get("evaded") and result["damage"] > 0:
        state["player_debuffs"][target_id] = {
            "mov_mult": 1.0 - profile.ENTANGLE_MOV_DEBUFF_PERCENT,
            "atkspd_mult": 1.0 - profile.ENTANGLE_ATKSPD_DEBUFF_PERCENT,
            "expire_at": time.time() + profile.ENTANGLE_DEBUFF_DURATION_SECONDS,
        }

    channel = bot.get_channel(channel_id)
    if channel is not None:
        if result.get("evaded"):
            desc = f"💨 <@{target_id}> né được Entangle!"
        else:
            desc = (
                f"<@{target_id}> trúng gai — nhận **{result['damage']}** sát thương, "
                f"giảm {profile.ENTANGLE_MOV_DEBUFF_PERCENT*100:.0f}% tốc độ di chuyển / "
                f"{profile.ENTANGLE_ATKSPD_DEBUFF_PERCENT*100:.0f}% tốc độ đánh trong "
                f"{profile.ENTANGLE_DEBUFF_DURATION_SECONDS:.0f}s "
                f"(`{result['hp_before']}` ➜ `{result['hp_after']}` / `{result['target_cap']}`)"
            ) + _counter_suffix(mob, result)
        embed = discord.Embed(title="🌹 Entangle!", description=desc, color=0x8E1B1B)
        img = profile.BOSS_ASSETS.get("entangle_cast_embed")
        if img:
            embed.set_image(url=img)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass

    return await _handle_target_down(bot, channel_id, mob, target_id, result["hp_before"])
