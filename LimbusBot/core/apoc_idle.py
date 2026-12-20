"""core/apoc_idle.py

⏱️ "Đồng Hồ Im Lặng" cho Đợt Tràn Ô Nhiễm — module này xử lý CẢ 2 GIAI ĐOẠN riêng biệt
của 1 đợt quái/Boss thoát ra, xem 2 phần dưới đây. Cả 2 đều chạy CHỦ ĐỘNG qua vòng lặp
nền định kỳ (xem main.py::apoc_idle_watch_loop(), mỗi 15s).

═══════════════════════════════════════════════════════════════════════════════════
GIAI ĐOẠN 1 — ĐANG CHỜ ENGAGE (`bot.apoc_active_mobs`, xem tick_apoc_waiting_pools())
═══════════════════════════════════════════════════════════════════════════════════
Quái ĐÃ thoát ra nhưng CHƯA ai `/apoc_engage` — chỉ là 1 "bể chờ" thụ động
(core/apoc_mobs.py), KHÔNG có trận nào đang diễn ra:

    ⏳ WAIT_ENGAGE_SECONDS (300) giây KHÔNG ai `/apoc_engage` -> quái mất kiên nhẫn, TỰ
       CHỌN 1 người NGẪU NHIÊN trong server (đủ điều kiện: đã `/equip`, còn Sinh Mệnh
       Tuần, nhìn thấy được kênh) rồi TỰ ĐỘNG "/apoc_engage" HỘ người đó (solo) — dựng
       hẳn 1 DungeonRun thật (is_apoc_encounter=True) y hệt người tự gõ lệnh, không có
       hệ đánh nhau giả lập riêng. Ping thẳng người đó vào trận.
    Không tìm được ai đủ điều kiện (server chưa ai `/equip`...) -> bể chờ tiếp tục chờ,
    tự thử lại sau mỗi WAIT_ENGAGE_SECONDS giây (không spam thử mỗi 15s).

═══════════════════════════════════════════════════════════════════════════════════
GIAI ĐOẠN 2 — ĐÃ ENGAGE (`bot.active_dungeons`, is_apoc_encounter=True), xem
tick_apoc_idle_encounters() — PHẦN GỐC, viết từ trước
═══════════════════════════════════════════════════════════════════════════════════
KHÁC với hệ AFK 300s/người có sẵn (core/dungeon_battle.py::apply_afk_ai(), chỉ được
đánh giá THỤ ĐỘNG mỗi khi có người tự gõ lệnh combat khác trong CÙNG trận), module này
theo dõi CẢ ĐỘI (không phải riêng từng người) im lặng bao lâu — không ai gõ BẤT KỲ lệnh
chiến đấu nào (attack/skill/block/evade/clash/focus/ego/awaken/result):

    ⏳ IDLE_PING_SECONDS (300, 5 phút) giây im lặng -> Ping 1 người NGẪU NHIÊN trong số
       những ai CHƯA ra lệnh ở lượt hiện tại, báo quái/boss sắp ra đòn, giục vào đánh
       (hoặc để AI tự lo). Đánh dấu qua mark_encounter_pinged() (xem bên dưới) — dùng
       CHUNG bởi cả 2 nguồn ping: ping "quái đang chờ" tự nhiên ở đây, LẪN ping "quái
       tấn công ngẫu nhiên" tự chế của Giai Đoạn 1 khi auto-engage — để mốc AI-ép-đánh ở
       dưới tính ĐÚNG khoảng cách kể từ LẦN PING GẦN NHẤT, bất kể ping đến từ đâu.
    ⏳ IDLE_FORCE_AFTER_PING_SECONDS (60, 1 phút) giây SAU LẦN PING GẦN NHẤT (tổng 360s,
       6 phút tính từ lúc im lặng nếu ping đến tự nhiên từ chính giai đoạn này) -> AI TỰ
       ĐỘNG ra đòn hộ
       TOÀN BỘ những ai vẫn chưa ra lệnh (tái dùng ĐÚNG logic random Attack/Block/Evade/
       Clash của apply_afk_ai(), xem core/dungeon_battle.py::DungeonRun.force_ai_action_for()),
       rồi tự gọi `/result` HỘ 1 người chơi thật trong đội — để quái/boss thực sự ra đòn
       qua ĐÚNG engine resolve_turn() có sẵn (cogs/combat.py::result()), thay vì viết lại
       1 bản logic/embed riêng ở đây. Nhờ vậy MỌI hiệu ứng đi kèm 1 lượt Dungeon bình
       thường (trừ Sinh Mệnh Tuần -25/lần Id tử trận qua
       core/economy.py::apply_hardcore_death_penalty, cộng tiến độ Fixer Trial/Quest,
       thưởng Vượt Tầng...) đều tự động áp dụng ĐÚNG như 1 lượt người chơi thật tự gõ
       /result — KHÔNG cần code trùng lặp.
       🔁 (Đã sửa) force_ai_action_for() giờ CŨNG bật is_afk=True cho từng người bị đánh
       hộ ở bước này (trước đây CHỦ Ý không bật, gây bug: `/apoc_takeover` không nhận
       diện được người vừa bị AI đánh hộ qua Đồng Hồ Im Lặng này, vì lệnh đó chỉ đọc
       is_afk). `_force_resolve()` tự gửi kèm 1 nút "Quay lại trận đấu" (RejoinView,
       giống hệt luồng AFK 300s thường) cho từng người vừa bị bật cờ, để họ vẫn tự thoát
       AFK được ngay nếu quay lại gõ lệnh, không bắt buộc phải chờ `/apoc_takeover`.

    🔇 CHỈ PING ĐÚNG 1 LẦN MỖI ĐỢT AFK (bản cập nhật này) — sau lần ép AI ĐẦU TIÊN,
       `game.apoc_idle_ai_takeover` bật True: mọi lượt idle KẾ TIẾP (đội tiếp tục im
       lặng) AI cứ lặng lẽ tự đánh hộ mỗi IDLE_PING_SECONDS giây, KHÔNG ping lại nữa —
       y hệt tinh thần AFK 5 phút của `/dungeon` thường (chỉ cảnh báo 1 lần, sau đó AI
       cầm luôn cho tới khi người chơi thật quay lại). Cờ này tự tắt (về False) ngay khi
       phát hiện có người chơi THẬT sự hành động (last_active tăng) — xem
       _tick_single_encounter() — lúc đó chu kỳ ping/ép AI lại tính từ đầu như bình
       thường nếu đội lại im lặng tiếp.

Đồng hồ này tự RESET về 0 (bắt đầu đếm lại từ đầu) ngay khi phát hiện có người chơi
THẬT sự vừa hành động (last_active của bất kỳ ai trong đội vừa tăng) — xem
_tick_single_encounter(). Sau mỗi lần ép AI (mốc IDLE_FORCE_AFTER_PING_SECONDS sau
ping), đồng hồ cũng tự reset để lượt kế tiếp có đủ 60s riêng trước khi AI tiếp tục đánh
hộ (không ping), tránh ép AI dồn dập liên tục nếu đội tiếp tục im lặng.

CHỦ Ý chỉ áp dụng cho Đợt Tràn Ô Nhiễm (is_apoc_encounter=True) — Dungeon thường
(`/dungeon`) không bị ép, giữ nguyên trải nghiệm cũ (chỉ có AFK 300s/người).
"""
import random
import time
import traceback

import discord

# --- Giai Đoạn 1: đang chờ /apoc_engage (bể chờ, chưa có trận) ---
WAIT_ENGAGE_SECONDS = 300

# --- Giai Đoạn 2: đã engage (đang có trận is_apoc_encounter=True) ---
# 5 phút im lặng -> ping 1 lần, im lặng thêm 1 phút SAU ping đó -> AI tiếp quản (khớp
# đúng nhịp AFK 300s/người tiêu chuẩn của Dungoen thường, thay vì 60s/60s cũ).
IDLE_PING_SECONDS = 300
IDLE_FORCE_AFTER_PING_SECONDS = 60
# Giữ tên cũ làm alias (mốc TỔNG tính từ lúc bắt đầu im lặng, KHÔNG dùng trực tiếp trong
# logic nữa — logic mới tính theo "sau lần ping gần nhất", xem mark_encounter_pinged())
# — tránh phá bất kỳ chỗ nào khác lỡ còn import IDLE_FORCE_SECONDS theo tên cũ.
IDLE_FORCE_SECONDS = IDLE_PING_SECONDS + IDLE_FORCE_AFTER_PING_SECONDS


def mark_encounter_pinged(game) -> None:
    """Đánh dấu 1 DungeonRun (Đợt Tràn, is_apoc_encounter=True) VỪA được ping — dùng
    CHUNG cho ping "quái đang chờ" tự nhiên (_send_idle_ping() bên dưới) LẪN ping
    "quái tấn công ngẫu nhiên" tự chế khi auto-engage (xem _auto_engage_random_victim()).
    Gọi hàm này ngay sau khi tự gửi 1 tin nhắn ping bất kỳ vào kênh của `game`, để
    _tick_single_encounter() tính đúng mốc AI-ép-đánh (IDLE_FORCE_AFTER_PING_SECONDS
    giây SAU lần ping này), KHÔNG gửi ping trùng lặp."""
    game.apoc_idle_ping_sent = True
    game.apoc_idle_ping_sent_at = time.time()


async def tick_apoc_idle_encounters(bot) -> None:
    """Quét toàn bộ bot.active_dungeons, chỉ xử lý những phiên Đợt Tràn Ô Nhiễm
    (is_apoc_encounter=True). Cog gọi hàm này định kỳ qua main.py::apoc_idle_watch_loop().
    list(...) để an toàn nếu 1 phiên bị xoá khỏi active_dungeons NGAY GIỮA lúc đang
    quét (VD vừa dọn sạch/toàn diệt do 1 lệnh /result thật chạy song song)."""
    for channel_id, game in list(getattr(bot, "active_dungeons", {}).items()):
        if not getattr(game, "is_apoc_encounter", False):
            continue
        try:
            await _tick_single_encounter(bot, channel_id, game)
        except Exception:
            # KHÔNG để lỗi ở 1 kênh làm hỏng lượt quét của các kênh khác — bỏ qua, thử
            # lại ở lượt quét kế tiếp (mỗi TICK_INTERVAL_SECONDS giây, xem main.py).
            traceback.print_exc()


async def _tick_single_encounter(bot, channel_id: int, game) -> None:
    alive_ids = game.alive_player_ids()
    if not alive_ids:
        return  # Toàn đội đã gục — cogs/combat.py::result() tự dọn active_dungeons khi lượt cuối resolve, không việc gì của vòng lặp này.

    # --- Có ai đó THẬT SỰ vừa hành động kể từ lượt quét trước? (last_active tăng) ->
    # reset Đồng Hồ Im Lặng, cho chu kỳ ping/ép AI kế tiếp tính lại từ 0, VÀ tắt chế độ
    # "AI lặng lẽ tiếp quản" (apoc_idle_ai_takeover) — người chơi thật vừa quay lại nên
    # nếu đội lại im lặng tiếp thì được ping lại 1 lần như 1 đợt AFK hoàn toàn mới. ---
    current_max_active = max(game.players[uid].get("last_active", 0) for uid in alive_ids)
    if current_max_active > getattr(game, "apoc_last_seen_activity", 0):
        game.apoc_last_seen_activity = current_max_active
        game.apoc_idle_window_start = time.time()
        game.apoc_idle_ping_sent = False
        game.apoc_idle_ping_sent_at = None
        game.apoc_idle_ai_takeover = False

    idle_seconds = time.time() - getattr(game, "apoc_idle_window_start", time.time())
    if idle_seconds < IDLE_PING_SECONDS:
        return

    pending_ids = game.pending_alive_player_ids()
    if not pending_ids:
        # Mọi người ĐÃ ra lệnh hết nhưng lượt vẫn chưa resolve (hiếm — VD người cuối
        # cùng vừa /attack nhưng chưa kịp trigger _check_and_auto_result) -> không phải
        # tình huống "im lặng không hành động" mà cơ chế này nhắm tới, bỏ qua.
        print(f"[apoc_idle] Kênh {channel_id}: idle {idle_seconds:.0f}s nhưng pending_ids RỖNG "
              f"(mọi người đã ra lệnh, chỉ đang chờ resolve) -> bỏ qua lượt quét này.")
        return

    # bot.get_channel() chỉ đọc từ CACHE nội bộ — nếu bot chưa từng "thấy" kênh này qua
    # gateway (hay gặp nhất với Thread mới/kênh bot vừa join), cache-miss -> trả None dù
    # kênh vẫn tồn tại thật. fetch_channel() gọi thẳng API Discord để lấy chắc chắn,
    # chỉ dùng làm FALLBACK (không gọi mặc định vì tốn 1 request HTTP mỗi lần).
    channel = bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except discord.HTTPException as e:
            print(f"[apoc_idle] Kênh {channel_id}: idle {idle_seconds:.0f}s, KHÔNG lấy được kênh "
                  f"kể cả qua fetch_channel() ({e}) -> bỏ qua lượt quét này.")
            return

    # 🔇 ĐÃ ping đủ 1 lần cho đợt AFK này rồi (từ lần ép AI trước) -> KHÔNG ping lại nữa,
    # cứ lặng lẽ để AI tiếp tục đánh hộ mỗi khi đủ IDLE_PING_SECONDS giây im lặng, cho
    # tới khi người chơi thật quay lại (khối reset ở trên sẽ tắt cờ này).
    if getattr(game, "apoc_idle_ai_takeover", False):
        print(f"[apoc_idle] Kênh {channel_id}: idle {idle_seconds:.0f}s, đã ở chế độ AI tiếp quản "
              f"(không ping lại) -> lặng lẽ ép AI ra đòn hộ {pending_ids} rồi tự /result.")
        await _force_resolve(bot, channel, game, pending_ids, alive_ids)
        return

    # Mốc AI-ép-đánh tính theo THỜI GIAN KỂ TỪ LẦN PING GẦN NHẤT (mark_encounter_pinged()),
    # KHÔNG phải mốc tổng idle_seconds nữa — để dùng CHUNG được với ping "tấn công ngẫu
    # nhiên" tự chế lúc auto-engage (Giai Đoạn 1, xem _auto_engage_random_victim()), nơi
    # ping xảy ra NGAY lúc bắt đầu trận thay vì sau đúng IDLE_PING_SECONDS giây im lặng.
    ping_sent_at = getattr(game, "apoc_idle_ping_sent_at", None)
    if getattr(game, "apoc_idle_ping_sent", False) and ping_sent_at is not None \
            and time.time() - ping_sent_at >= IDLE_FORCE_AFTER_PING_SECONDS:
        print(f"[apoc_idle] Kênh {channel_id}: idle {idle_seconds:.0f}s, "
              f"{time.time() - ping_sent_at:.0f}s kể từ lần ping gần nhất >= "
              f"{IDLE_FORCE_AFTER_PING_SECONDS}s -> ép AI ra đòn hộ {pending_ids} rồi tự /result "
              f"(BẬT chế độ AI tiếp quản — sẽ KHÔNG ping thêm cho tới khi có người chơi thật quay lại).")
        await _force_resolve(bot, channel, game, pending_ids, alive_ids)
    elif not getattr(game, "apoc_idle_ping_sent", False):
        print(f"[apoc_idle] Kênh {channel_id}: idle {idle_seconds:.0f}s >= {IDLE_PING_SECONDS}s "
              f"-> gửi ping cho 1 người trong {pending_ids} (CHỈ 1 LẦN cho đợt AFK này).")
        await _send_idle_ping(channel, game, pending_ids)
        mark_encounter_pinged(game)


async def _send_idle_ping(channel, game, pending_ids: list[int]) -> None:
    target_uid = random.choice(pending_ids)
    target_name = game.players[target_uid]["name"]
    try:
        await channel.send(
            f"⚠️ <@{target_uid}> — quái/boss đang chờ! Cả đội im lặng hơn 5 phút rồi, "
            f"**{target_name}** vào `/attack`, `/block`, `/skill`... ngay đi — không thì "
            f"1 phút nữa AI sẽ tự động ra đòn hộ luôn!"
        )
    except discord.HTTPException as e:
        # VD thiếu quyền Send Messages/View Channel ở kênh đó -> Discord từ chối gửi.
        # Log rõ thay vì để traceback chung chung bay lên tick_apoc_idle_encounters().
        print(f"[apoc_idle] Gửi ping thất bại ở kênh {channel.id} (target={target_uid}): {e}")


async def _force_resolve(bot, channel, game, pending_ids: list[int], alive_ids: list[int]) -> None:
    combat_cog = bot.get_cog("CombatCog")
    if combat_cog is None:
        return

    # Import trễ (tránh phụ thuộc vòng — cùng lý do các import trễ khác trong file này,
    # xem _auto_engage_random_victim()) — cần RejoinView để gửi kèm nút "Quay lại trận
    # đấu" cho từng người SẮP bị force_ai_action_for() bật is_afk=True bên dưới, vì đó
    # là cách DUY NHẤT tự gỡ is_afk (giống hệt luồng AFK 300s thường ở cogs/combat.py) —
    # thiếu bước này người chơi sẽ bị khoá lệnh vĩnh viễn cho tới khi có ai
    # `/apoc_takeover` thay họ, không tự quay lại được.
    from cogs.combat import RejoinView

    for uid in pending_ids:
        p = game.players.get(uid)
        was_afk_before = p is not None and p.get("is_afk")
        game.force_ai_action_for(uid)
        # Chỉ gửi nút Rejoin cho người VỪA MỚI bị bật is_afk (True) do force_ai_action_for()
        # gây ra ở lượt này — người ĐÃ is_afk từ trước (VD AFK 300s thật) đã có nút riêng
        # gửi lúc đó rồi, không gửi trùng lặp thêm 1 nút nữa.
        if p is not None and p.get("is_afk") and not was_afk_before:
            view = RejoinView(bot, channel.id, uid, "pve")
            try:
                await channel.send(
                    f"☣️ <@{uid}> im lặng quá lâu — quái/boss đã tự ra đòn hộ! Bấm nút dưới "
                    f"đây bất cứ lúc nào để tự quay lại điều khiển (hoặc nhờ đồng đội "
                    f"`/apoc_takeover` thay bạn).",
                    view=view,
                )
            except discord.HTTPException as e:
                print(f"[apoc_idle] Gửi nút Rejoin thất bại ở kênh {channel.id} (uid={uid}): {e}")

    ctx, temp_unlocked_uid = await _fabricate_ctx(bot, channel, game, pending_ids, alive_ids)

    # Reset Đồng Hồ Im Lặng NGAY, kể cả khi không dựng được ctx (kênh trống, member
    # rời server...) — tránh vòng lặp thử ép AI dồn dập mỗi lượt quét (TICK_INTERVAL_SECONDS
    # giây) nếu gặp lỗi, tối đa cách nhau 1 chu kỳ IDLE_PING_SECONDS mới thử lại.
    # 🔇 CHỦ Ý KHÔNG reset apoc_idle_ping_sent về False nữa — BẬT hẳn apoc_idle_ai_takeover
    # thay vào đó, để mọi lượt idle KẾ TIẾP của CÙNG đợt AFK này chỉ lặng lẽ ép AI đánh
    # hộ (xem nhánh takeover ở _tick_single_encounter()), KHÔNG ping lại thêm lần nào
    # nữa — chỉ ping đúng 1 lần/đợt AFK. Cờ tự tắt khi có người chơi thật quay lại.
    game.apoc_idle_window_start = time.time()
    game.apoc_idle_ai_takeover = True

    if ctx is None:
        return
    await ctx.invoke(combat_cog.result)

    # 🐛 FIX: `temp_unlocked_uid` (nếu có) là người bị _fabricate_ctx() TẠM set
    # is_afk=False chỉ để đứng tên gọi /result hộ (xem docstring _fabricate_ctx()) —
    # PHẢI trả lại True ngay sau khi gọi xong, vì họ KHÔNG hề thật sự quay lại, chỉ đang
    # được AI đánh hộ tiếp. Thiếu bước này, is_afk của họ bị "rớt" về False, khiến lượt
    # quét/ép AI KẾ TIẾP coi is_afk=True là "vừa mới AFK lần đầu" (was_afk_before=False)
    # -> gửi lại ping + nút Rejoin MỖI LẦN AI ra đòn hộ, thay vì chỉ đúng 1 lần/đợt AFK
    # (đây chính là bug ping lặp liên tục quan sát được trên thực tế, dễ gặp nhất khi
    # solo hoặc CẢ đội đều đang is_afk cùng lúc — trường hợp duy nhất kích hoạt nhánh
    # "mượn tạm" trong _fabricate_ctx()).
    if temp_unlocked_uid is not None:
        p = game.players.get(temp_unlocked_uid)
        if p is not None:
            p["is_afk"] = True

    # ⚠️ FIX: combat.py::result() LUÔN tự set game.players[ctx.author.id]["last_active"]
    # = now() cho BẤT KỲ ai gọi nó (dòng "player last_active" đầu hàm result()) — kể cả
    # khi ctx.author ở đây chỉ là 1 người được _fabricate_ctx() CHỌN ĐẠI để "đứng tên"
    # gọi hộ, KHÔNG phải họ vừa thật sự hành động. Nếu không đồng bộ lại
    # apoc_last_seen_activity NGAY tại đây, lượt quét kế tiếp (_tick_single_encounter())
    # sẽ thấy last_active vừa tăng -> tưởng nhầm có người chơi THẬT vừa quay lại -> tắt
    # OAN apoc_idle_ai_takeover về False và ping lại từ đầu, dù cả đội vẫn đang im lặng
    # y hệt trước đó (bug gây ping lặp lại liên tục quan sát được trên thực tế). Cập
    # nhật lại mốc NGAY sau khi result() chạy xong để tick kế tiếp không hiểu lầm.
    game.apoc_last_seen_activity = max(
        (game.players[uid].get("last_active", 0) for uid in alive_ids),
        default=game.apoc_last_seen_activity,
    )


async def _fabricate_ctx(bot, channel, game, pending_ids: list[int], alive_ids: list[int]):
    """Tự dựng 1 `commands.Context` "hộ" 1 người chơi thật trong đội để gọi được
    `/result` giống hệt họ tự gõ lệnh — tái dùng TOÀN BỘ logic thưởng/phạt/embed có sẵn
    ở cogs/combat.py::result(), KHÔNG viết lại logic đó ở đây. discord.py không cho tự
    khởi tạo Context tay không, nên cần 1 discord.Message THẬT làm "khung" — lấy tạm
    tin nhắn GẦN NHẤT của kênh (nội dung/tác giả tin đó KHÔNG quan trọng, `ctx.author`
    bị ghi đè thủ công ngay bên dưới).

    Trả về (ctx, temp_unlocked_uid): `temp_unlocked_uid` là uid VỪA bị hàm này tạm set
    is_afk=False để đứng tên gọi lệnh (xem nhánh "không có candidates" bên dưới), hoặc
    None nếu không cần mượn tạm ai. 🐛 QUAN TRỌNG: người gọi hàm này (_force_resolve())
    PHẢI tự set lại is_afk=True cho `temp_unlocked_uid` NGAY SAU KHI `/result` chạy xong
    — bản thân hàm này KHÔNG được phép tự trả lại (phải trả sau khi result() đã đọc
    xong is_afk lúc đầu hàm), nếu không is_afk của người đó sẽ "rớt" về False vĩnh viễn
    dù họ chưa hề thật sự quay lại, khiến lượt ép AI kế tiếp hiểu nhầm là "vừa mới AFK
    lần đầu" và ping lại từ đầu — lặp lại mỗi lần AI ra đòn hộ thay vì chỉ đúng 1 lần."""
    if channel.guild is None:
        return None, None

    base_message = channel.last_message
    if base_message is None:
        async for msg in channel.history(limit=1):
            base_message = msg
            break
    if base_message is None:
        return None, None  # Kênh trống trơn, chưa từng có tin nhắn nào -> bỏ qua lượt quét này.

    # Ưu tiên người CHƯA ra lệnh (pending) và KHÔNG đang is_afk (result() tự chặn ngay
    # đầu hàm nếu ctx.author đang is_afk) — hợp lý nhất để đứng tên "gọi" /result vì họ
    # chính là người vừa được AI ra đòn hộ. Rơi về bất kỳ ai còn sống KHÔNG is_afk nếu
    # toàn bộ pending đều đang is_afk.
    candidates = [uid for uid in pending_ids if not game.players[uid].get("is_afk")] \
        or [uid for uid in alive_ids if not game.players[uid].get("is_afk")]

    temp_unlocked_uid = None
    if not candidates:
        # Toàn đội còn sống ĐANG is_afk (im lặng thật >5 phút, không riêng gì Đợt
        # Tràn) — vẫn cần "ai đó" đứng tên gọi /result để lượt được resolve. Gỡ tạm
        # is_afk của 1 người NGAY TRƯỚC lệnh; result() gọi lại apply_afk_ai() ngay sau
        # đó sẽ tự đánh giá lại và bật lại is_afk nếu vẫn còn đúng điều kiện — nhưng vì
        # result() cũng tự cập nhật last_active = now() cho chính người này (ctx.author),
        # apply_afk_ai() sẽ KHÔNG tự bật lại is_afk (mốc 300s vừa bị reset) -> _force_resolve()
        # phải TỰ TAY set lại True ngay sau khi invoke() xong (xem docstring hàm này).
        if not alive_ids:
            return None, None
        target_uid = alive_ids[0]
        game.players[target_uid]["is_afk"] = False
        temp_unlocked_uid = target_uid
    else:
        target_uid = candidates[0]

    member = channel.guild.get_member(target_uid)
    if member is None:
        try:
            member = await channel.guild.fetch_member(target_uid)
        except discord.HTTPException:
            return None, None

    ctx = await bot.get_context(base_message)
    ctx.author = member
    return ctx, temp_unlocked_uid


# ═══════════════════════════════════════════════════════════════════════════════════
# GIAI ĐOẠN 1 — quái ĐANG CHỜ (bot.apoc_active_mobs), CHƯA ai `/apoc_engage`.
# Xem docstring đầu file để biết luồng tổng quan (300s không ai engage -> tự chọn 1 nạn
# nhân ngẫu nhiên, tự "/apoc_engage" hộ họ, ping vào trận).
# ═══════════════════════════════════════════════════════════════════════════════════
async def tick_apoc_waiting_pools(bot) -> None:
    """Quét toàn bộ bot.apoc_active_mobs (bể chờ CHƯA engage) — Cog gọi hàm này định kỳ
    qua main.py::apoc_idle_watch_loop(), CÙNG vòng lặp với tick_apoc_idle_encounters()
    (2 hàm độc lập, không đụng chạm dữ liệu của nhau: hàm này chỉ đọc/ghi
    bot.apoc_active_mobs + bot.apoc_mob_wait_start, hàm kia chỉ đọc/ghi
    bot.active_dungeons). list(...) để an toàn nếu 1 kênh bị rút hết mobs (VD ai đó vừa
    `/apoc_engage` xong) NGAY GIỮA lúc đang quét."""
    if not hasattr(bot, "apoc_active_mobs"):
        return
    for channel_id, mobs in list(bot.apoc_active_mobs.items()):
        if not mobs:
            continue
        try:
            await _tick_single_waiting_pool(bot, channel_id, mobs)
        except Exception:
            # KHÔNG để lỗi ở 1 kênh làm hỏng lượt quét của các kênh khác — bỏ qua, thử
            # lại ở lượt quét kế tiếp.
            traceback.print_exc()


async def _tick_single_waiting_pool(bot, channel_id: int, mobs: list) -> None:
    if not hasattr(bot, "apoc_mob_wait_start"):
        bot.apoc_mob_wait_start = {}  # {channel_id: float} — mốc giờ bắt đầu ĐẾM chờ engage.

    if channel_id in getattr(bot, "active_dungeons", {}):
        # Kênh đã có 1 trận khác đang diễn ra (VD ai đó vừa `/apoc_engage` kịp lúc) —
        # KHÔNG tự engage chồng lên. Xoá mốc giờ cũ (nếu có) để tính lại từ đầu cho lượt
        # bể chờ MỚI sau khi trận đó kết thúc (mobs mới lan vào sau này không nên bị tính
        # dồn thời gian chờ của lượt trước).
        bot.apoc_mob_wait_start.pop(channel_id, None)
        return

    wait_start = bot.apoc_mob_wait_start.get(channel_id)
    if wait_start is None:
        # Lần đầu vòng lặp "thấy" bể chờ này có mobs -> bắt đầu đếm từ NGAY BÂY GIỜ.
        bot.apoc_mob_wait_start[channel_id] = time.time()
        return

    if time.time() - wait_start < WAIT_ENGAGE_SECONDS:
        return

    channel = bot.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except discord.HTTPException as e:
            print(f"[apoc_wait] Kênh {channel_id}: hết {WAIT_ENGAGE_SECONDS}s chờ engage nhưng "
                  f"KHÔNG lấy được kênh ({e}) -> bỏ qua lượt quét này.")
            return

    handled = await _auto_engage_random_victim(bot, channel_id, channel, mobs)
    if handled:
        bot.apoc_mob_wait_start.pop(channel_id, None)
    else:
        # KHÔNG tìm được ai đủ điều kiện (server chưa ai `/equip`, hoặc ai đủ điều kiện
        # cũng đang cạn Sinh Mệnh Tuần...) -> đặt lại mốc giờ, thử lại sau đúng
        # WAIT_ENGAGE_SECONDS giây nữa thay vì thử dồn dập mỗi lượt quét (15s).
        bot.apoc_mob_wait_start[channel_id] = time.time()


def _busy_player_ids(bot) -> set:
    """Toàn bộ user_id ĐANG có mặt trong BẤT KỲ trận nào của bot.active_dungeons — bao
    gồm CẢ `/dungeon` thường LẪN Đợt Tràn (`/apoc_engage`, is_apoc_encounter=True) ở
    MỌI kênh, không riêng kênh đang xét. Dùng để loại khỏi pool "nạn nhân ngẫu nhiên" ở
    _eligible_victims() bên dưới.

    🐛 FIX: trước bản này, mỗi kênh tự chọn ngẫu nhiên ĐỘC LẬP trên CÙNG 1 pool ứng viên
    (mọi người đã `/equip`, còn Sinh Mệnh Tuần trong server) mà KHÔNG loại trừ ai đang
    bận đánh trận khác — nếu server có nhiều bể chờ hết giờ gần cùng lúc (VD nhiều Đợt
    Tràn lan ra nhiều kênh), 2-3 kênh hoàn toàn có thể random trúng ĐÚNG 1 người đang
    đánh dở ở kênh khác, lôi họ vào thêm 1-2 trận nữa cùng lúc — không ai rảnh chia thân
    ra 2-3 kênh đánh song song. Loại sẵn người "đang bận" khỏi pool trước khi random giải
    quyết đúng gốc vấn đề, thay vì né bằng cách vá random (bản thân random.choice() luôn
    đúng thống kê, chỉ là pool đầu vào thiếu điều kiện lọc)."""
    busy = set()
    for run in getattr(bot, "active_dungeons", {}).values():
        busy.update(run.players.keys())
    return busy


def _eligible_victims(bot, channel) -> list:
    """Danh sách member ĐỦ ĐIỀU KIỆN bị quái "tự chọn" tấn công khi hết giờ chờ engage:
    không phải bot, ĐÃ `/equip` 1 Id, CHƯA cạn Sinh Mệnh Tuần (Hardcore HP — y hệt điều
    kiện `/apoc_engage` thật kiểm tra ở apoc_engage()), nhìn thấy + gửi tin nhắn được ở
    CHÍNH kênh này (tránh chọn trúng người không có quyền xem kênh — ping vô ích), VÀ
    CHƯA đang bận đánh 1 trận khác (`/dungeon` thường hoặc Đợt Tràn ở BẤT KỲ kênh nào,
    xem _busy_player_ids() — fix lỗi bị lôi vào 2-3 kênh cùng lúc)."""
    if channel.guild is None:
        return []

    from core.economy import is_hardcore_hp_locked  # import trễ, tránh vòng lặp import không cần thiết ở top-level

    busy_ids = _busy_player_ids(bot)

    candidates = []
    for member in channel.guild.members:
        if member.bot:
            continue
        if member.id in busy_ids:
            continue
        if bot.player_equips.get(member.id) is None:
            continue
        if is_hardcore_hp_locked(bot, member.id):
            continue
        perms = channel.permissions_for(member)
        if not perms.view_channel or not perms.send_messages:
            continue
        candidates.append(member)
    return candidates


async def _auto_engage_random_victim(bot, channel_id: int, channel, mobs: list) -> bool:
    """Tự động "/apoc_engage" HỘ 1 người chơi NGẪU NHIÊN đủ điều kiện — dựng đúng 1
    DungeonRun thật (is_apoc_encounter=True) y hệt cogs/apocalypse.py::apoc_engage() làm
    khi có người tự gõ lệnh (KHÔNG viết lại 1 hệ đánh nhau giả lập riêng), rồi ping
    thẳng nạn nhân vào trận.

    Trả về True nếu tình huống ĐÃ ĐƯỢC XỬ LÝ xong (dù là tự engage thành công, HAY phát
    hiện ai đó đã lỡ tự tay `/apoc_engage` ngay trước đó — cả 2 trường hợp đều không cần
    thử lại), False nếu KHÔNG tìm được nạn nhân hợp lệ (Cog gọi hàm này sẽ tự đặt lại
    mốc giờ để thử lại sau)."""
    if channel_id in getattr(bot, "active_dungeons", {}):
        return True  # Ai đó vừa engage kịp lúc ngay trước khi tick này chạy tới đây.

    candidates = _eligible_victims(bot, channel)
    if not candidates:
        print(f"[apoc_wait] Kênh {channel_id}: hết {WAIT_ENGAGE_SECONDS}s chờ engage nhưng KHÔNG "
              f"tìm được ai đủ điều kiện (đã `/equip`, còn Sinh Mệnh Tuần, xem được kênh) để tự "
              f"động lôi vào trận -> tiếp tục chờ.")
        return False

    # Rút NGAY bể chờ khỏi apoc_active_mobs (atomic, không có `await` nào chen giữa lúc
    # check candidates và lúc pop) — an toàn nếu 1 lệnh `/apoc_engage` thật chạy xen kẽ.
    engaged_mobs = bot.apoc_active_mobs.pop(channel_id, None)
    if not engaged_mobs:
        return True  # Bị rút mất giữa chừng (ai đó vừa engage) -> không phải lỗi.

    from core.apoc_mobs import build_dungeon_enemies
    from core.dungeon_battle import DungeonRun
    from core.storage import save_state
    # Import trễ core.dungeon.create_enemy_embeds (module Cog) để tránh phụ thuộc vòng
    # lúc main.py nạp core/apoc_idle.py TRƯỚC khi cogs.dungeon được load — cùng cách
    # cogs/apocalypse.py::apoc_engage() đã làm.
    from cogs.dungeon import create_enemy_embeds, build_boss_target_view

    victim = random.choice(candidates)
    party_info = [{
        "id": victim.id,
        "name": victim.display_name,
        "equip_key": bot.player_equips[victim.id],
    }]
    custom_enemies = build_dungeon_enemies(engaged_mobs)
    run = DungeonRun(party_info, custom_enemies=custom_enemies)
    run.apoc_is_boss_wave = engaged_mobs[0].is_boss

    # Ping tự chế này ĐÓNG VAI TRÒ ping đầu tiên của Giai Đoạn 2 — đánh dấu NGAY để
    # tick_apoc_idle_encounters() không gửi thêm 1 ping "quái đang chờ" trùng lặp nữa,
    # và tính đúng mốc AI-ép-đánh là IDLE_FORCE_AFTER_PING_SECONDS giây SAU ping này
    # (xem mark_encounter_pinged() ở đầu file).
    mark_encounter_pinged(run)

    bot.active_dungeons[channel_id] = run

    try:
        save_state(bot)
    except Exception:
        pass

    kind_label = "💀 Boss" if run.apoc_is_boss_wave else "👹 Quái"
    embed_start = discord.Embed(
        title="☣️ Quái Mất Kiên Nhẫn — Ra Tay Trước!",
        description=(
            f"Không ai `/apoc_engage` trong **{WAIT_ENGAGE_SECONDS}s** — {kind_label} lao thẳng "
            f"vào <@{victim.id}>!\n\n"
            f"**{victim.display_name}**, dùng `/attack`, `/block`, `/evade`, `/skill`... NGAY — im "
            f"lặng thêm **{IDLE_FORCE_AFTER_PING_SECONDS}s** nữa, AI sẽ tự động ra đòn hộ bạn!"
        ),
        color=0x8B0000,
    )
    try:
        enemy_embeds = create_enemy_embeds(run)
        all_embeds = [embed_start] + enemy_embeds
        target_view = build_boss_target_view(run)
        for i in range(0, len(all_embeds), 10):
            is_last = i + 10 >= len(all_embeds)
            if is_last and target_view is not None:
                await channel.send(embeds=all_embeds[i:i + 10], view=target_view)
            else:
                await channel.send(embeds=all_embeds[i:i + 10])
    except discord.HTTPException as e:
        print(f"[apoc_wait] Kênh {channel_id}: auto-engage {victim.id} thành công nhưng gửi "
              f"embed thất bại: {e}")

    return True