"""core/lcorp_engage_link.py

Cầu nối GIỮA hook `__delitem__` có sẵn của core/dungeon_voice.py::TrackedActiveDungeons
(vốn ban đầu CHỈ để tự tắt nhạc nền khi 1 trận kết thúc — xem docstring module đó) VÀ
core/lcorp.py::resolve_engage_battle_outcome() — tách RIÊNG thành 1 module CÓ import
discord (để tự thông báo kết quả ra kênh) nhưng KHÔNG phụ thuộc gì tới
core/dungeon_voice.py hay ngược lại, để dungeon_voice.py (module âm thanh thuần) không
phải "biết" gì về hệ L Corp — mỗi module giữ đúng phạm vi của mình theo quy ước toàn dự
án (xem cách core/hardcore_roles.py cũng tách riêng khỏi main.py vì lý do tương tự).

Gọi từ TrackedActiveDungeons.__delitem__() NGAY TRƯỚC KHI 1 entry bị xoá khỏi
bot.active_dungeons — bất kể lý do xoá là gì (thắng/thua/toàn diệt/surrender/dọn Đợt
Tràn...), vì MỌI nhánh code trong cogs/combat.py, cogs/apocalypse.py cuối cùng đều đi
qua chung 1 chỗ `del bot.active_dungeons[key]` — hook đúng NGAY TẠI ĐÓ (1 chỗ duy nhất,
đã có sẵn cho nhạc) thay vì phải sửa rải rác từng nhánh outcome khác nhau ở 2 Cog kia.

Chỉ có tác dụng nếu `run.lcorp_engage_ctx` đã được cogs/lcorp.py gắn lên DungeonRun lúc
dựng trận (xem core/lcorp.py::engage_uses_real_battle() +
cogs/lcorp.py::LCorpCog._engage_with_real_battle()) — mọi DungeonRun BÌNH THƯỜNG khác
(Dungeon/Apoc thường, không liên quan L Corp) KHÔNG có attribute này, hàm dưới đây tự
bỏ qua ngay lập tức (no-op) cho chúng.
"""
import discord


def _run_is_victory(run) -> bool:
    """True nếu TOÀN BỘ quái/Boss trong `run.enemies` đã gục (hp <= 0) — đúng điều kiện
    "cleared"/"apoc_cleared" mà cogs/combat.py đã tự tính trước khi xoá active_dungeons.
    Bất kỳ trường hợp nào khác (toàn diệt, surrender, còn quái sống, hoặc run.enemies
    rỗng bất thường) đều tính là THẤT BẠI — Dị Thường vẫn còn hoành hành ở kênh đó."""
    enemies = getattr(run, "enemies", None) or {}
    if not enemies:
        return False
    return all(e.get("hp", 0) <= 0 for e in enemies.values())


async def resolve_if_lcorp_engage(bot, run) -> None:
    """Gọi 1 LẦN cho MỖI entry vừa bị xoá khỏi bot.active_dungeons — no-op ngay nếu
    `run` là None (key không tồn tại, không nên xảy ra) hoặc không phải 1 trận
    `/lcorp_engage` thật (không có `lcorp_engage_ctx`)."""
    if run is None:
        return
    ctx = getattr(run, "lcorp_engage_ctx", None)
    if ctx is None:
        return

    # Import trễ — tránh core/dungeon_voice.py (nơi gọi module này) phải kéo thêm
    # core.lcorp/core.storage vào top-level chỉ vì 1 nhánh hiếm khi dùng tới.
    from core import lcorp as lcorp_core
    from core.storage import save_state

    success = _run_is_victory(run)
    result = lcorp_core.resolve_engage_battle_outcome(
        bot, ctx["abnormality_id"], ctx["channel_id"], ctx["is_main_channel"], success,
    )
    if result is None:
        return  # Hồ sơ đã đổi trạng thái từ nơi khác (VD đã recapture) ngay trong lúc
        # đang đánh — bỏ qua, không có gì để áp thêm nữa.

    try:
        save_state(bot)
    except Exception:
        pass

    channel = bot.get_channel(ctx["channel_id"])
    if channel is None:
        return

    ab = lcorp_core.get_abnormality(bot, ctx["abnormality_id"])
    display_name = ab.display_name if ab is not None else "Dị Thường"

    if not success:
        text = f"❌ Phản công thất bại — **{display_name}** vẫn đang hoành hành ở đây!"
    elif result["back_to_room"]:
        text = (
            f"✅ Đẩy lùi thành công! **{display_name}** đã bị dồn ngược trở lại Phòng Quản "
            f"Thúc — dùng `/lcorp_recapture` để chính thức đóng hồ sơ Breach."
        )
    else:
        text = f"✅ Đã dập sạch **{display_name}** tại kênh này. Vẫn còn ảnh hưởng ở nơi khác."

    try:
        await channel.send(text)
    except discord.HTTPException:
        pass
