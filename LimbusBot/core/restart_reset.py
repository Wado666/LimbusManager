"""core/restart_reset.py — mỗi lần bot khởi động: bỏ mọi thứ đang diễn ra, hồi đói khát, xoá bệnh.

GIỮ NGUYÊN: ID đang equip, tiền, bộ sưu tập, trang bị, kho đồ, level, tiến trình.
Muốn tắt: đổi RESET_ON_RESTART = False.
"""
import logging
import os
import shutil

from core.storage import SAVE_PATH

RESET_ON_RESTART = True
_LOG = logging.getLogger("limbus.reset")


def reset_on_startup(bot) -> None:
    """Gọi 1 lần NGAY SAU load_state()."""
    bot._uncorrupted_on_reset = []
    if not RESET_ON_RESTART:
        return
    backup = SAVE_PATH + ".truoc_reset"
    if os.path.exists(SAVE_PATH) and not os.path.exists(backup):
        shutil.copy2(SAVE_PATH, backup)   # chỉ lần đầu: để lấy lại được dữ liệu cũ nếu cần

    # Trận đang dở
    bot.active_dungeons.clear()
    bot.active_babel_runs.clear()

    # Apoc và quái đang chờ
    from core.world_event import force_reset_world
    for state in bot.world_event_state.values():
        force_reset_world(state)
    bot.apoc_active_mobs = {}
    bot.apoc_mob_wait_start = {}

    # Ăn Mòn: xoá lây nhiễm, giữ vai Tín Đồ / Bạch Tư Tế
    from core.corrosion_cult import complete_respawn
    for uid, state in bot.corrosion_states.items():
        if state.is_corrupted:
            bot._uncorrupted_on_reset.append(uid)
        complete_respawn(state)

    # L Corp: hết Breach, hết giam người (hồ sơ Dị Thường vẫn còn)
    from core.lcorp import STABILITY_MAX
    for ab in bot.lcorp_abnormalities.values():
        ab.breached, ab.breach_stage, ab.spread_channel_ids = False, 0, []
        ab.breach_started_at = ab.stage_changed_at = None
        ab.stability = STABILITY_MAX
        ab.captive_locked = False

    # Tự luyện
    for records in (bot.player_sword_path, bot.player_magic_path):
        for record in records.values():
            for cls in (record.get("classes") or {}).values():
                if cls.get("autotrain"):
                    cls["autotrain"] = None

    # Đói khát đầy (chưa có hồ sơ = đầy), không còn bệnh / thương tích
    bot.player_hunger_thirst = {}
    bot.player_injuries = {}
    bot.player_mana_taint = {}
    bot.player_mana_incubation = {}
    bot.player_tainted_dishes = {}
    _LOG.warning("Đã dọn trận đang dở, Apoc, bệnh và đói khát sau khi khởi động.")


async def restore_roles(bot) -> None:
    """Gọi ở on_ready: trả role gốc cho người vừa được xoá Ăn Mòn."""
    pending, bot._uncorrupted_on_reset = getattr(bot, "_uncorrupted_on_reset", []), []
    if not pending:
        return
    from cogs.apocalypse import on_left_corrosion
    for uid in pending:
        for guild in bot.guilds:
            member = guild.get_member(uid)
            if member is not None:
                try:
                    await on_left_corrosion(bot, member)
                except Exception:
                    _LOG.exception("Không trả được role cho %s", uid)
