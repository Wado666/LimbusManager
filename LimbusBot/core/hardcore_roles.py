"""core/hardcore_roles.py

Đồng bộ role "Đã Chết" (config.DEAD_ROLE_ID) theo Sinh Mệnh Tuần (Hardcore HP) của 1
người — TÁCH RIÊNG khỏi main.py để dùng lại được ở CẢ 2 nơi:
    1. main.py::hardcore_dead_role_sync_loop() — vòng lặp định kỳ (mỗi 90s), bắt hết
       MỌI trường hợp HP đổi mà không tiện gọi trực tiếp hàm này (VD chết trong Dungeon/
       World Corrosion Battle — không phải lúc nào cũng có sẵn `member` Discord trong
       tay ngay tại chỗ resolve_turn()).
    2. cogs/dungeon.py — các lệnh Admin sửa HP trực tiếp (hardcore_hp_shoot,
       hardcore_hp_remove, hardcore_hp_add, hardcore_hp_bandage, hardcore_hp_revive) gọi
       THẲNG hàm này ngay sau khi sửa xong, để role cập nhật NGAY LẬP TỨC thay vì phải
       đợi tới lượt loop định kỳ chạy tiếp (tối đa 90s) — đây là lý do module này tồn
       tại tách riêng thay vì viết thẳng trong main.py.

⚠️ File này CÓ import discord (khác quy ước "pure Python, không import discord" của đa
số core/*.py khác) vì bản chất việc gán/tước role BẮT BUỘC phải gọi Discord API — không
tách được thành logic thuần.
"""
import datetime

import discord

import config
from core.economy import is_hardcore_hp_locked, HARDCORE_MAX_HP, hardcore_hp_cap


async def _vacate_god_on_death(bot, member) -> None:
    """👑 Nếu `member` đang ngồi ghế thần (Cấp 7) thì cho qua đời: bỏ ghế, về Thánh, chạy lễ kế vị / đưa Thánh lên ngai
    (core/sword_path.py::declare_god_death). Thủy/Bắc giữ tiến độ Thánh -> Thần, Kiếm Thần reset
    (data/sword_path_stage7.py::DEATH_RESETS_PROGRESS). Mọi lỗi chỉ in cảnh báo — không được làm hỏng việc đồng bộ role."""
    try:
        from core import sword_path as swp   # import trễ chống vòng
        seat = next(((school, s) for school, seats in swp.list_god_seats(bot).items()
                     for s in seats if s["user_id"] == member.id), None)
        if seat is None:
            return
        school, info = seat
        res = swp.declare_god_death(bot, member.id)
        if not res.get("ok"):
            return
        from core.storage import save_state
        save_state(bot)
        from cogs import sword_path_god as god_ui
        from data import sword_path_stage7 as s7
        keep = school not in s7.DEATH_RESETS_PROGRESS
        lines = [f"☠️ {member.mention} — **{god_ui.seat_label(school, info.get('ordinal'))}** — đã qua đời, ngai bỏ trống.",
                 "Khi hồi sinh, người này trở lại làm Kiếm Thánh " +
                 ("và giữ nguyên tiến độ lên thần." if keep else "và mất toàn bộ tiến độ lên thần (cá lớn nuốt cá bé).")]
        seated = god_ui.seated_text(res.get("seated"))
        if seated:
            lines.append(seated)
        from core import guild_config as gcfg
        channel_id = gcfg.get_channel_id(bot, member.guild.id, "hardcore_death_announce") or config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID
        channel = bot.get_channel(channel_id) if channel_id else None
        if channel is not None:
            await channel.send("\n".join(lines)[:1900], allowed_mentions=discord.AllowedMentions(users=True))
    except Exception as e:
        print(f"⚠️ Không xử lý được thần qua đời uid={getattr(member, 'id', '?')}: {e}")


def _stash_dead_roles(bot, guild: discord.Guild, uid: int, role_ids: list[int]) -> None:
    """Lưu danh sách role vừa tước ở `guild`, GIỮ NGUYÊN phần đã lưu của server khác.
    bot.hardcore_dead_saved_roles khoá theo uid CHUNG mọi server, nên ghi đè thẳng sẽ làm
    mất danh sách của server kia khi 1 người ở nhiều server cùng bật role Đã Chết."""
    other = [rid for rid in bot.hardcore_dead_saved_roles.get(uid, []) if guild.get_role(rid) is None]
    bot.hardcore_dead_saved_roles[uid] = other + list(role_ids)


def _take_dead_roles(bot, guild: discord.Guild, uid: int) -> list[int]:
    """Lấy ra các role đã lưu THUỘC `guild` để trả lại; phần của server khác giữ nguyên."""
    saved = bot.hardcore_dead_saved_roles.get(uid, [])
    mine = [rid for rid in saved if guild.get_role(rid) is not None]
    other = [rid for rid in saved if guild.get_role(rid) is None]
    if other:
        bot.hardcore_dead_saved_roles[uid] = other
    else:
        bot.hardcore_dead_saved_roles.pop(uid, None)
    return mine


async def sync_dead_role_for_member(bot, member: discord.Member) -> None:
    """Đồng bộ role Đã Chết cho ĐÚNG 1 `member` — xem docstring đầu file để biết 2 nơi
    gọi hàm này. Tự bỏ qua (không làm gì) nếu chưa cấu hình config.DEAD_ROLE_ID, hoặc
    role đó chưa tồn tại/đã bị xoá ở server của `member`.

    💀 LÚC "CHẾT" (locked, chưa có role): TƯỚC HẾT toàn bộ role hiện có của `member`
    (trừ @everyone và những role bot KHÔNG ĐỦ QUYỀN động tới — role managed bởi
    integration khác, hoặc role nằm CAO HƠN/BẰNG role cao nhất của chính bot), LƯU LẠI
    đúng danh sách role vừa gỡ vào bot.hardcore_dead_saved_roles[uid] (persist xuống
    save_state.json qua core/storage.py, sống sót qua restart), rồi mới gán role Đã
    Chết.

    💚 LÚC HỒI (unlocked, đang có role): gỡ role Đã Chết, TRẢ LẠI đúng những role đã lưu
    ở bot.hardcore_dead_saved_roles[uid] (role nào lỡ bị xoá khỏi server thì tự bỏ qua,
    không lỗi), rồi xoá entry đó khỏi dict.

    Không làm gì (no-op) nếu trạng thái role đã KHỚP với is_hardcore_hp_locked() hiện
    tại — an toàn để gọi lặp lại nhiều lần (idempotent), kể cả gọi TRÙNG giữa lệnh Admin
    (gọi ngay lập tức) và lượt loop định kỳ kế tiếp (gọi lại lần nữa) mà không gây tước/
    trả role 2 lần."""
    from core import guild_config as gcfg
    # 👑 Thần chết thật (cạn Sinh Mệnh Tuần) -> mất ghế. Đặt TRƯỚC kiểm tra role: server chưa có role Đã Chết vẫn phải
    # trống ngai. Idempotent (không còn ghế thì no-op) nên gọi lặp từ loop 90s cũng an toàn.
    if is_hardcore_hp_locked(bot, member.id):
        await _vacate_god_on_death(bot, member)
    dead_role_id = gcfg.get_role_id(bot, member.guild.id, "dead")
    if not dead_role_id:
        return  # Server này chưa có role Đã Chết (chưa /server_setup_roles) -> tắt hẳn tính năng.

    guild = member.guild
    role = guild.get_role(dead_role_id)
    if role is None:
        return  # Role chưa được tạo (hoặc đã bị xoá) ở server này -> bỏ qua.

    uid = member.id
    locked = is_hardcore_hp_locked(bot, uid)
    has_role = role in member.roles

    try:
        if locked and not has_role:
            # Chỉ tước những role bot THỰC SỰ đủ quyền động tới — tránh gọi
            # remove_roles() với 1 role cao hơn/bằng role bot (Discord sẽ từ chối TOÀN
            # BỘ request, không riêng role đó) hoặc role managed bởi integration.
            removable = [
                r for r in member.roles
                if r != guild.default_role and r != role and not r.managed
                and r < guild.me.top_role
            ]
            if removable:
                await member.remove_roles(
                    *removable, reason="Cạn Sinh Mệnh Tuần — tước role cũ để gán role Đã Chết."
                )
            _stash_dead_roles(bot, guild, uid, [r.id for r in removable])
            await member.add_roles(
                role, reason="Cạn Sinh Mệnh Tuần (Hardcore HP) — tự động gán role Đã Chết."
            )

        elif not locked and has_role:
            await member.remove_roles(role, reason="Đã hồi lại Sinh Mệnh Tuần — tự động gỡ role Đã Chết.")

            saved_ids = _take_dead_roles(bot, guild, uid)
            restore_roles = [guild.get_role(rid) for rid in saved_ids]
            restore_roles = [r for r in restore_roles if r is not None]
            if restore_roles:
                await member.add_roles(
                    *restore_roles, reason="Đã hồi lại Sinh Mệnh Tuần — trả lại role trước khi 'chết'."
                )
    except discord.HTTPException:
        # Thiếu quyền Manage Roles, hoặc role bot nằm THẤP HƠN role liên quan trong danh
        # sách Roles server -> Discord chặn gán/gỡ. Bỏ qua, KHÔNG làm crash lệnh/loop
        # đang gọi hàm này (ảnh hưởng người chơi khác / phản hồi lệnh Admin).
        pass


async def release_dead_role_for_member(bot, member: discord.Member) -> bool:
    """Gỡ role Đã Chết + trả lại role đã lưu cho `member`, KHÔNG phụ thuộc họ còn bị khoá
    hay không — dùng khi Admin tắt tính năng role Đã Chết (`!dead_role off`). Phải gọi TRƯỚC
    khi tắt category "dead" (sau khi tắt, get_role_id() trả 0 nên không tìm được role).
    True nếu có gỡ."""
    from core import guild_config as gcfg
    guild = member.guild
    role = guild.get_role(gcfg.get_role_id(bot, guild.id, "dead"))
    if role is None or role not in member.roles:
        return False
    try:
        await member.remove_roles(role, reason="Admin tắt tính năng role Đã Chết.")
        saved = _take_dead_roles(bot, guild, member.id)
        restore = [r for r in (guild.get_role(i) for i in saved) if r is not None]
        if restore:
            await member.add_roles(*restore, reason="Admin tắt role Đã Chết — trả lại role cũ.")
    except discord.HTTPException:
        return False
    return True


async def announce_hardcore_death(bot, member, reason: str, hp_before: int, hp_after: int,
                                  cause: str | None = None) -> None:
    """📢 Đăng 1 embed vào `config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID` (nếu đã cấu hình)
    mỗi khi `member` VỪA cạn hẳn Sinh Mệnh Tuần (Hardcore HP) — TÁCH RIÊNG khỏi
    sync_dead_role_for_member() ở trên (hàm đó lo role Discord, hàm này lo THÔNG BÁO có
    LÝ DO) vì 2 việc có thể cần gọi ở những chỗ khác nhau (VD starvation_hardcore_loop ở
    main.py cố ý KHÔNG tự gọi sync_dead_role_for_member() ngay — xem docstring hàm đó —
    nhưng vẫn cần thông báo được ngay).

    `member` chỉ cần có `.mention` + (`.display_name` HOẶC `.name`) — nhận CẢ
    discord.Member (có server, dùng ở combat.py/dungeon.py) LẪN discord.User (không cần
    cùng server, dùng ở main.py::starvation_hardcore_loop() nơi không tiện tra
    `guild.get_member()` cho từng người mỗi 5 phút).

    `reason` là 1 dòng text mô tả NGUYÊN NHÂN tử vong do NƠI GỌI tự soạn (VD "Tử trận
    trong Hầm Ngục", "Bị Admin ABC trừ thủ công qua /hardcore_hp_remove"...) — hàm này
    không tự đoán lý do, chỉ hiển thị nguyên văn.

    An toàn no-op (không gửi gì) nếu:
        - `hp_before` <= 0 — nghĩa là ĐÃ cạn từ TRƯỚC lần trừ này rồi, không phải lần
          VỪA cạn -> tránh spam thông báo lặp lại mỗi lần có thêm 1 khoản trừ vào người
          đã chết sẵn (VD Admin gọi `/hardcore_hp_remove` nhiều lần, hoặc starvation
          loop tick nhiều lần liên tiếp trong lúc vẫn đang ở 0).
        - `hp_after` > 0 — chưa thực sự cạn ở lần trừ này.
        - config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID chưa cấu hình (0), hoặc kênh không
          tồn tại/bot không thấy được (đã rời server, kênh bị xoá...).
    """
    if hp_before <= 0 or hp_after > 0:
        return
    # 📜 Biên Niên Sử: ghi NGUYÊN NHÂN chết (làm TRƯỚC khi kiểm tra kênh thông báo — chưa cấu hình kênh
    # vẫn phải ghi). `cause` truyền tường minh thì dùng, không thì đoán từ dòng `reason`. Không để lỗi
    # ghi sử làm hỏng việc thông báo.
    try:
        from core import world_chronicle as _wc
        _wc.record_death_cause(bot, member.id, cause or _wc.cause_from_reason(reason), detail=reason)
    except Exception:
        pass
    from core import guild_config as gcfg
    guild = getattr(member, "guild", None)
    if guild is not None:
        channel_id = gcfg.get_channel_id(bot, guild.id, "hardcore_death_announce")
    else:
        # discord.User (không có .guild, VD main.py::starvation_hardcore_loop) -> không
        # biết server nào để tra override riêng, rơi về đúng `.env` toàn cục như cũ.
        channel_id = config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID
    if not channel_id:
        return
    channel = bot.get_channel(channel_id)
    if channel is None:
        return

    display = getattr(member, "display_name", None) or getattr(member, "name", "???")
    embed = discord.Embed(
        title="☠️ Cạn Sinh Mệnh Tuần",
        description=f"{member.mention} (**{display}**) vừa cạn hẳn Sinh Mệnh Tuần (Hardcore HP).",
        color=0x992D22,
    )
    embed.add_field(name="📋 Lý Do", value=reason, inline=False)
    cap = hardcore_hp_cap(bot, member.id)
    embed.add_field(name="☠️ Sinh Mệnh Tuần", value=f"`{hp_before}` ➜ `0/{cap}`", inline=False)
    embed.set_footer(text="Gần như toàn bộ lệnh của bot sẽ bị khoá cho tới khi sang tuần ISO mới (Thứ 2).")
    try:
        await channel.send(embed=embed)
    except discord.HTTPException:
        pass


# ---------------------------------------------------------------
# 🔍 QUÉT BÙ — báo những lượt "cạn Sinh Mệnh Tuần" đã XẢY RA THẬT TRƯỚC KHI
# announce_hardcore_death() tồn tại trong code (hoặc trước khi 1 đường gây chết cụ thể
# — VD Đấu Ma Pháp — được vá để gọi hàm đó). Dùng CHUNG kiểu week_key 'YYYY-Www' với
# core/economy.py::_current_week_key() nhưng CHỦ Ý viết lại 3 dòng thay vì import chéo
# core.economy — giữ đúng nguyên tắc mỗi module core/*.py độc lập, đúng lý do
# core/fixer.py đã tự viết lại hàm này thay vì import (xem docstring ở đó).
#
# ⚠️ GHI TAY — chỉ dùng cho những ca bạn ĐÃ BIẾT CHẮC lý do thật (VD tự nhớ/tự tra log
# lúc nó xảy ra) mà save_state.json KHÔNG lưu lại (chỉ lưu đúng con số HP hiện tại,
# không lưu diễn biến/nguyên nhân). Key = user_id, value = dòng lý do hiển thị THAY
# THẾ dòng mặc định "_(Không rõ...)_" ở embed quét bù bên dưới. Ca nào KHÔNG có mặt ở
# đây vẫn hiện dòng mặc định như cũ — hàm quét bù không tự đoán được lý do nếu bạn
# không điền tay vào đây.
# ---------------------------------------------------------------
KNOWN_BACKFILL_REASONS: dict[int, str] = {
    932487822097674252: "Cạn Sinh Mệnh Tuần vì trúng đòn trong Đấu Ma Pháp (trước khi "
                          "đường gây chết này được nối tới tính năng thông báo).",
}


def _current_week_key() -> str:
    """VD '2026-W28' — dùng ISO calendar week để xác định mốc reset MỖI TUẦN, KHỚP
    ĐÚNG core/economy.py::_current_week_key() (cùng công thức, viết lại độc lập)."""
    year, week, _ = datetime.date.today().isocalendar()
    return f"{year}-W{week:02d}"


async def backfill_hardcore_death_announcements(bot) -> int:
    """[STARTUP] Gọi ĐÚNG 1 LẦN lúc bot vừa nạp xong state (xem main.py — SAU
    load_state(), sau khi bot đã `wait_until_ready()`) để bắt kịp những lượt "cạn Sinh
    Mệnh Tuần" đã XẢY RA THẬT nhưng CHƯA từng có embed thông báo nào được gửi — VD
    người chơi chết ở `/dungeon`/`/fight`/Đấu Ma Pháp từ 1 bản build CŨ (trước khi
    announce_hardcore_death() tồn tại, hoặc trước khi đường gây chết đó được vá để gọi
    tới nó), nên hardcore_hp của họ đã về 0 sẵn trong save_state.json mà server chưa
    từng thấy thông báo nào cả.

    ⚠️ KHÔNG tái dùng announce_hardcore_death() ở trên — hàm đó CỐ Ý no-op khi
    `hp_before <= 0` (tránh spam lặp lại mỗi lần có thêm 1 khoản trừ vào người ĐÃ chết
    sẵn, xem docstring hàm đó), mà đúng bản chất của lượt quét bù này LÀ hp_before đã
    <= 0 từ trước khi ta biết tới nó. Hàm này build 1 embed RIÊNG, đánh dấu rõ "phát
    hiện qua quét bù" thay vì giả vờ biết chính xác NGUYÊN NHÂN/hp_before thật trước đó
    — dữ liệu đó không còn lưu lại, save_state.json chỉ giữ đúng state HIỆN TẠI, không
    giữ lịch sử diễn biến.

    ✅ CHỈ báo cho người:
        - Đang ở ĐÚNG tuần ISO HIỆN TẠI (`state["week"]` khớp tuần thật bây giờ) VÀ
          `state["hardcore_hp"] <= 0`. Người đã SANG TUẦN MỚI kể từ lúc chết tới giờ
          coi như đã "tự hồi" (core/economy.py::_get_weekly_dungeon_state() reset đầy
          mỗi tuần mới, KHÔNG đợi ai đọc lại mới reset — state cũ nằm im trong dict
          cho tới lần đọc kế tiếp) -> KHÔNG còn gì để báo, bỏ qua (đúng cơ chế reset
          theo tuần, không phải bug bỏ sót).
        - CHƯA từng được đánh dấu đã báo cho ĐÚNG tuần đó
          (`bot.hardcore_death_announced`, persist qua core/storage.py) — đảm bảo CHỈ
          báo 1 LẦN/tuần/người, kể cả bot restart nhiều lần liên tiếp trong lúc người
          đó vẫn đang "chết".

    Đánh dấu ĐÃ báo TRƯỚC KHI thử gửi (không phải sau) — nếu Discord/fetch_user lỗi
    (VD user đã xoá tài khoản, rời hết mọi server chung với bot), coi như "đã xử lý",
    KHÔNG thử lại mỗi lần bot restart tiếp theo (tránh loop gọi API vô ích mãi mãi cho
    1 người không bao giờ resolve được).

    An toàn no-op (trả về 0) nếu chưa cấu hình config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID,
    hoặc kênh không tồn tại/bot không thấy được — giống hệt điều kiện no-op của
    announce_hardcore_death() ở trên.

    Trả về số người VỪA được báo (gửi embed thành công) — main.py in ra console để biết
    tác dụng của lần quét, KHÔNG cần gọi lại lần 2 trong cùng 1 lần khởi động.

    ⚠️ GIỚI HẠN CÓ CHỦ ĐÍCH: hàm này quét MỌI người "chết" trên TOÀN BỘ bot (nhiều
    server cùng lúc) NGAY LÚC KHỞI ĐỘNG, trước khi biết từng người thuộc server nào —
    khác 2 hàm phía trên (LUÔN có sẵn `member`/`guild` cụ thể để tra role/kênh RIÊNG
    theo server, xem core/guild_config.py), hàm này CHỈ dùng đúng `.env` toàn cục làm
    kênh báo — server MỚI (chưa cấu hình `.env`) sẽ không có backfill lúc khởi động
    (không ảnh hưởng gameplay, chỉ mất đúng phần thông báo hồi tố 1 lần lúc bot vừa bật)."""
    if not config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID:
        return 0
    channel = bot.get_channel(config.HARDCORE_DEATH_ANNOUNCE_CHANNEL_ID)
    if channel is None:
        return 0

    if not hasattr(bot, "hardcore_death_announced"):
        bot.hardcore_death_announced = {}

    current_week = _current_week_key()
    announced_count = 0

    for uid, state in list(getattr(bot, "player_weekly_dungeon", {}).items()):
        if state.get("week") != current_week:
            continue  # tuần cũ -> đã tự "hồi" qua reset tuần mới, không còn gì để báo.
        if state.get("hardcore_hp", 1) > 0:
            continue  # không đang chết.
        if bot.hardcore_death_announced.get(uid) == current_week:
            continue  # đã báo đúng tuần này rồi (VD lần quét/restart trước).

        bot.hardcore_death_announced[uid] = current_week  # đánh dấu TRƯỚC, xem docstring.

        member = bot.get_user(uid)
        if member is None:
            try:
                member = await bot.fetch_user(uid)
            except discord.HTTPException:
                continue  # không resolve được -> vẫn giữ đã đánh dấu, không thử lại nữa.

        display = getattr(member, "display_name", None) or getattr(member, "name", "???")
        cap = hardcore_hp_cap(bot, uid)
        embed = discord.Embed(
            title="☠️ Cạn Sinh Mệnh Tuần (Phát Hiện Qua Quét Bù)",
            description=(
                f"{member.mention} (**{display}**) đang ở trạng thái CẠN Sinh Mệnh Tuần "
                "(Hardcore HP) — phát hiện lúc bot khởi động lại, KHÔNG có thông báo nào "
                "từng được gửi trước đó (xảy ra trước khi bot có tính năng thông báo này, "
                "hoặc đường gây chết đó chưa kịp được nối tới tính năng này)."
            ),
            color=0x992D22,
        )
        reason = KNOWN_BACKFILL_REASONS.get(
            uid, "_(Không rõ — xảy ra trước khi bot ghi lại lý do tử vong cụ thể cho trường hợp này.)_"
        )
        embed.add_field(name="📋 Lý Do", value=reason, inline=False)
        embed.add_field(name="☠️ Sinh Mệnh Tuần", value=f"`0/{cap}`", inline=False)
        embed.set_footer(text="Gần như toàn bộ lệnh của bot sẽ bị khoá cho tới khi sang tuần ISO mới (Thứ 2).")
        try:
            await channel.send(embed=embed)
            announced_count += 1
        except discord.HTTPException:
            pass

    return announced_count