"""core/npc_player_context.py

Gom TOÀN BỘ data CÁ NHÂN LÂU DÀI của 1 người chơi — đúng những dict mà
core/storage.py::_serialize() liệt kê là "tài sản/tiến trình lâu dài" theo user_id
(tiền, Goll, Mảnh Vỡ, Kho Đồ, trang bị, Bộ Sưu Tập Gacha, Level/XP, Đói/Khát, Thương
Tổn, Thông Thạo Vũ Khí/Kỹ Năng, Hạng + nhiệm vụ Hội Mạo Hiểm Giả, 4 Đức Hạnh L Corp...)
— thành 1 khối text gọn để nhét vào system prompt của NPC AI (core/npc_ai.py), mục
tiêu: NPC "biết hết" ngay từ đầu, không cần người chơi tự khai báo lại.

⚠️ CỐ Ý KHÔNG lấy trạng thái TẠM THỜI trong 1 trận/1 lượt (active_battles,
duel_defense_state, duel_focus_state, personal_combat_active...) — core/storage.py
cũng cố ý không persist những cái đó (mất khi bot restart là chấp nhận được), nên
cũng không có ý nghĩa gì để nhét vào đây.

⚠️ AN TOÀN — Y HỆT triết lý core/npc_knowledge.py: đọc THẲNG attribute trên `bot`
(KHÔNG import core/cogs nào khác -> tránh vòng lặp import + tránh lệch tên hàm hiển
thị của từng module), MỖI field bọc an toàn riêng qua `_safe()` — 1 field lỗi/thiếu/
đổi cấu trúc KHÔNG được làm rỗng hay crash toàn bộ context, chỉ bỏ qua đúng field đó.

⚠️ ĐỘ DÀI PROMPT + THỨ TỰ FIELD (SỬA BUG — MỚI, xem thread debug "Zenith tầng 60 biến
mất"): càng nhiều field, system prompt càng dài -> mỗi lượt chat tốn token/chậm hơn, và
có thể chạm trần MAX_CONTEXT_CHARS nếu 1 người chơi có RẤT nhiều dữ liệu tích luỹ (VD
account chơi lâu, sở hữu 80 kỹ năng cá nhân -> riêng field "Thông Thạo Kỹ Năng Cá Nhân"
một mình đã ngót nghét hết cả ngân sách 4000 ký tự, đẩy field "Tầng Zenith" nằm SAU nó
ra khỏi giới hạn — ĐÂY chính là nguyên nhân thật của bug, không phải lỗi logic). Truncate
CUỐI CÙNG (text[:N]) cắt theo ĐÚNG THỨ TỰ field được add() vào `lines` — nên 2 nguyên
tắc BẮT BUỘC giữ khi thêm/sửa field trong hàm dưới:
  1. THỨ TỰ field = độ ưu tiên thật. Field ngắn + hay được hỏi trong hội thoại roleplay
     (Level, Tầng Zenith, Hạng/nhiệm vụ Hội, Đói/Khát, Thương Tổn, trạng thái đặc biệt,
     4 Đức Hạnh L Corp, tiền...) PHẢI nằm ở NỬA ĐẦU. Field vốn tự nhiên phình to theo số
     lượng entry của người chơi (Kho Đồ, Thông Thạo Kỹ Năng Cá Nhân, Thông Thạo Vũ Khí,
     Bộ Sưu Tập) đẩy xuống NỬA CUỐI — nếu có bị cắt vì vượt MAX_CONTEXT_CHARS thì mất
     đúng phần ít quan trọng nhất, KHÔNG bao giờ để 1 field dài nằm GIỮA danh sách đẩy
     field ngắn/quan trọng nằm SAU nó ra ngoài.
  2. Field nào tự nhiên phình to theo số lượng entry của người chơi (dict lồng dict/
     nhiều key) PHẢI dùng hàm format GỌN riêng (`_fmt_*` phía dưới) thay vì thả nguyên
     `dict`/`repr()` Python vào — bỏ dấu ngoặc/nháy/key lặp không cần thiết, giữ đúng
     THÔNG TIN, giảm ĐÁNG KỂ số ký tự (VD 80 kỹ năng dạng dict Python ~3600 ký tự ->
     dạng "tên Lv<cấp>" gọn ~1900 ký tự, tức giảm gần nửa).
"""
from __future__ import annotations

MAX_CONTEXT_CHARS = 6000
# 🔧 SỬA BUG (2/3, thread debug "Kỹ Năng Cá Nhân sở hữu nuốt Kho Đồ"): tăng từ 4000
# -> 6000, khớp ngân sách mới bên core/npc_knowledge.py::MAX_BUILD_CONTEXT_CHARS —
# account chơi lâu/nhiều data tích luỹ (VD 80 kỹ năng cá nhân) cần nhiều chỗ hơn
# 4000 mới đủ hiện hết field quan trọng (Thông Thạo Kỹ Năng, Kho Đồ) mà không bị cắt.

_MAX_SKILL_NAMES_SHOWN = 40  # 🔧 SỬA BUG (3/3): trần cứng RIÊNG cho field liệt kê tên
# kỹ năng cá nhân sở hữu (xem _fmt_capped_name_list bên dưới) — field này thuần list
# TÊN (không số liệu), tự nhiên phình theo số kỹ năng người chơi có, và không có cách
# nào "gọn hoá" nó như _fmt_leveled_map (không bỏ được phần nào mà vẫn giữ đủ thông
# tin, vì thông tin CHÍNH LÀ danh sách tên). Thay vì để nó ăn hết ngân sách còn lại
# của TOÀN BỘ context (như đã xảy ra: 1 field ăn 1.468 ký tự, đẩy 2 field sau nó ra
# ngoài), chặn cứng ở đây — dù field này có đứng ở VỊ TRÍ NÀO trong danh sách, nó
# không bao giờ tự phình vượt quá 1 mức cố định.


def _safe(fn):
    """Chạy fn(), trả None nếu bất kỳ lỗi gì xảy ra (thiếu attribute, sai kiểu dữ
    liệu, entry rỗng, cấu trúc data đổi khác...) — KHÔNG BAO GIỜ raise, giữ đúng tinh
    thần an toàn của core/npc_knowledge.py (1 module data lỗi không được làm sập NPC
    AI)."""
    try:
        return fn()
    except Exception:
        return None


def _fmt_leveled_map(entry: dict | None) -> str | None:
    """Gọn hoá 1 dict dạng {tên: {"level": int, "exp": int, ...}} (VD Thông Thạo Vũ
    Khí, Thông Thạo Kỹ Năng Cá Nhân) thành "tên Lv<cấp>, tên2 Lv<cấp>, ..." — CỐ Ý bỏ
    "exp" (chỉ có ý nghĩa nội bộ để tính lên cấp tiếp theo, NPC không cần số lẻ này để
    nhập vai tự nhiên) để giảm mạnh độ dài so với thả nguyên dict Python vào prompt.
    Sort theo tên cho ổn định (không đổi thứ tự lộn xộn giữa các lượt chat)."""
    if not entry:
        return None
    parts = []
    for name, info in sorted(entry.items()):
        level = info.get("level", 1) if isinstance(info, dict) else info
        parts.append(f"{name} Lv{level}")
    return ", ".join(parts) or None


def _fmt_item_counts(entry: dict | None) -> str | None:
    """Gọn hoá 1 dict dạng {item_key: số_lượng} (VD Kho Đồ) thành "item x số_lượng,
    ..." — bỏ dấu ngoặc/nháy Python, giảm độ dài so với thả nguyên dict vào prompt.
    Sort theo tên cho ổn định."""
    if not entry:
        return None
    parts = [f"{name} x{qty}" for name, qty in sorted(entry.items())]
    return ", ".join(parts) or None


def _fmt_capped_name_list(names: list[str] | None) -> str | None:
    """Gọn hoá 1 list TÊN THUẦN (không số liệu đi kèm, VD danh sách kỹ năng cá nhân
    SỞ HỮU — khác với Thông Thạo Kỹ Năng vốn có Lv đi kèm) — CHẶN CỨNG ở
    _MAX_SKILL_NAMES_SHOWN phần tử, phần dư nêu số lượng thay vì liệt kê hết. Field
    dạng này không có cách "nén" nào khác vì bản thân danh sách tên MỚI LÀ thông tin
    (không phải dict lồng dict có thể bỏ bớt sub-field như level/exp), nên phải chặn
    theo SỐ LƯỢNG PHẦN TỬ thay vì giảm ký tự/phần tử — tránh lặp lại đúng bug đã xảy
    ra: 1 field không có trần riêng có thể ăn hết ngân sách còn lại của toàn bộ
    context, đẩy các field đứng sau nó ra ngoài hoàn toàn."""
    if not names:
        return None
    sorted_names = sorted(names)
    if len(sorted_names) <= _MAX_SKILL_NAMES_SHOWN:
        return ", ".join(sorted_names)
    shown = sorted_names[:_MAX_SKILL_NAMES_SHOWN]
    remaining = len(sorted_names) - _MAX_SKILL_NAMES_SHOWN
    return ", ".join(shown) + f" (và {remaining} kỹ năng khác)"


def build_player_data_dump(bot, user_id: int) -> str:
    """Trả về 1 khối text liệt kê MỌI data cá nhân lâu dài đang có của user_id — chuỗi
    rỗng nếu người chơi chưa từng tương tác gì với hệ thống nào cả (an toàn để nhét
    thẳng vào prompt mà không cần kiểm tra rỗng riêng ở nơi gọi).

    ⚠️ THỨ TỰ add() dưới đây LÀ ĐỘ ƯU TIÊN thật khi bị MAX_CONTEXT_CHARS cắt — xem
    ghi chú "ĐỘ DÀI PROMPT + THỨ TỰ FIELD" ở docstring đầu file trước khi thêm field
    mới hoặc đổi thứ tự."""
    lines: list[str] = []

    def add(label: str, fn):
        value = _safe(fn)
        if value:
            lines.append(f"- {label}: {value}")

    # ⭐ Nhân Vật — ngắn, hay được hỏi nhất trong hội thoại roleplay -> lên ĐẦU.
    add("Level / XP / Mana / Tuổi Thọ", lambda: getattr(bot, "player_level", {}).get(user_id))
    add("Chủng Tộc đặc biệt (Ngạ Quỷ...)", lambda: getattr(bot, "player_race_override", {}).get(user_id))

    # 🗺️ Đấu Ma Pháp / Tháp Zenith — field đúng cái bị mất trước đây, luôn để GẦN ĐẦU.
    add("Vị trí Đấu Ma Pháp hiện tại", lambda: getattr(bot, "personal_field_positions", {}).get(user_id))
    # ⚠️ SỬA BUG (cũ): bot.babel_progress[user_id] chỉ được TẠO LAZY qua
    # core/babel_tower.py::_get_progress_raw() (dict.setdefault(), chỉ chạy khi
    # user_id thật sự gọi 1 hàm liên quan tới Tháp Zenith) — người chơi CHƯA từng
    # đụng tới hệ thống này (kể cả chưa dọn tầng nào) sẽ KHÔNG có key nào trong
    # bot.babel_progress cả. .get(user_id) trực tiếp (không có default) khi đó trả về
    # None -> add() coi là falsy -> dòng này biến mất hoàn toàn khỏi context -> NPC
    # tưởng "không có bản ghi nào" thay vì đúng ra phải biết "tầng cao nhất = 0". Thêm
    # default {"highest_floor_cleared": 0} để khớp ĐÚNG hành vi mặc định thật của
    # get_highest_floor_cleared() (KHÔNG import core.babel_tower ở đây — giữ đúng
    # triết lý "không import core/cogs khác" của module này, xem docstring đầu file).
    add(
        "Tầng Zenith cao nhất đã dọn",
        lambda: getattr(bot, "babel_progress", {}).get(user_id) or {"highest_floor_cleared": 0},
    )

    # 🏛️ Hội Mạo Hiểm Giả — ngắn, hay được hỏi (VD chính Mary Gold ở Quầy Tiếp Tân).
    add("Hạng Mạo Hiểm Giả (chi tiết)", lambda: getattr(bot, "guild_rank_state", {}).get(user_id))
    add("Nhiệm vụ Hội đang giữ", lambda: getattr(bot, "guild_quest_state", {}).get(user_id))
    add("Lượt nộp nhiệm vụ Hội hôm nay", lambda: getattr(bot, "guild_quest_daily_state", {}).get(user_id))
    add("Vị trí đang đứng trong Hội", lambda: getattr(bot, "guildhall_positions", {}).get(user_id))

    # 🩸 Thể Trạng — ngắn, ảnh hưởng trực tiếp tới cách NPC nhập vai lượt này.
    add("Đói / Khát", lambda: getattr(bot, "player_hunger_thirst", {}).get(user_id))
    add("Thương Tổn (DOT) đang mang", lambda: getattr(bot, "player_injuries", {}).get(user_id))
    add("Nhiễm Ma Lực (nấu ăn)", lambda: getattr(bot, "player_mana_taint", {}).get(user_id))
    add("Sinh Mệnh Tuần / thưởng Dungeon tuần này", lambda: getattr(bot, "player_weekly_dungeon", {}).get(user_id))
    add("Đang mang thai", lambda: True if user_id in getattr(bot, "player_pregnant", set()) else None)
    add("Đang bị Mê Hoặc bởi user_id", lambda: getattr(bot, "player_charm_state", {}).get(user_id))
    add("Danh hiệu Nguyệt Vu Nữ", lambda: True if user_id in getattr(bot, "player_nguyet_vu_nu", set()) else None)

    # 🏢 L Corp — ngắn, đúng 4 số.
    add("4 Đức Hạnh nhân viên L Corp", lambda: getattr(bot, "lcorp_employee_stats", {}).get(user_id))

    # 💰 Kinh tế — ngắn (Kho Đồ đẩy xuống cuối cùng với các field tự nhiên dài).
    add("Ví tiền", lambda: getattr(bot, "player_currency", {}).get(user_id))
    add("Goll", lambda: getattr(bot, "player_goll", {}).get(user_id))
    add("Mảnh Vỡ (Shards)", lambda: getattr(bot, "player_shards", {}).get(user_id))

    # 🪪 Danh Tính / Trang Bị — phần "đang mặc" ngắn, giữ ở giữa.
    add("Đang trang bị Id", lambda: getattr(bot, "player_equips", {}).get(user_id))
    add("Trang bị Vũ Khí/Giáp/Phụ Kiện/Khiên", lambda: getattr(bot, "player_equipment", {}).get(user_id))
    add("Đang dùng Dạng Tầm Xa (Shi Faust)", lambda: getattr(bot, "player_ranged_form", {}).get(user_id))
    add("Nguyên Liệu Quái Vật đang giữ", lambda: getattr(bot, "guild_materials", {}).get(user_id))

    # ⬇️ TỪ ĐÂY XUỐNG: field TỰ NHIÊN phình to theo số lượng entry của người chơi
    # (account chơi lâu/sưu tầm nhiều có thể dài gấp chục lần account mới) — ĐẶT CUỐI
    # DANH SÁCH CỐ Ý, và field nào là dict lồng dict thì BẮT BUỘC qua `_fmt_leveled_map`/
    # `_fmt_item_counts` để gọn hơn thả nguyên dict Python vào (xem docstring đầu file).
    add("Nguyên Tố đã thẩm định (Quả Cầu)", lambda: sorted(getattr(bot, "player_awakened_elements", {}).get(user_id, [])) or None)
    add("Bộ Sưu Tập Id đã sở hữu", lambda: sorted(getattr(bot, "player_collection", {}).get(user_id, [])) or None)
    add("Thông Thạo Vũ Khí", lambda: _fmt_leveled_map(getattr(bot, "player_weapon_mastery", {}).get(user_id)))
    add("Thông Thạo Kỹ Năng Cá Nhân", lambda: _fmt_leveled_map(getattr(bot, "player_skill_proficiency", {}).get(user_id)))
    add("Kho Đồ (item x số lượng)", lambda: _fmt_item_counts(getattr(bot, "player_inventory", {}).get(user_id)))
    # 🔧 SỬA BUG (1/3, thread debug "Kỹ Năng Cá Nhân sở hữu nuốt Kho Đồ"): field này
    # dời XUỐNG CUỐI CÙNG (trước đây đứng TRƯỚC "Thông Thạo Kỹ Năng Cá Nhân" + "Kho
    # Đồ") — đây thuần list TÊN kỹ năng, không có Lv/số liệu đi kèm, nên là field ÍT
    # GIÁ TRỊ ROLEPLAY NHẤT trong nhóm 3 field liên quan kỹ năng/đồ đạc (2 field kia
    # đều có thêm số liệu cụ thể: Lv hoặc số lượng). Đúng nguyên tắc "field ít ưu tiên
    # PHẢI đứng sau field nhiều ưu tiên hơn" đã ghi ở docstring đầu file — vị trí cũ vi
    # phạm đúng nguyên tắc đó, khiến 2 field giá trị cao hơn bị đẩy ra ngoài
    # MAX_CONTEXT_CHARS khi field này phình to (account 80 kỹ năng -> field 1 mình ăn
    # 1.468 ký tự). Cũng qua `_fmt_capped_name_list` (3/3) để tự nó không bao giờ ăn
    # quá _MAX_SKILL_NAMES_SHOWN phần tử, dù account có phình to đến đâu.
    add(
        "Kỹ Năng Cá Nhân sở hữu",
        lambda: _fmt_capped_name_list(getattr(bot, "player_personal_skills", {}).get(user_id, [])),
    )

    text = "\n".join(lines)
    if len(text) > MAX_CONTEXT_CHARS:
        text = text[:MAX_CONTEXT_CHARS] + "\n… (còn nữa, đã cắt bớt để đỡ nặng prompt — chỉnh MAX_CONTEXT_CHARS nếu cần)"
    return text


# =================================================================
# 🏆 BXH TOÀN HỘI (KHÁC HẲN build_player_data_dump ở trên) — SỬA BUG (thread ảnh chụp
# "Mary Gold nhận vơ tầng 60 làm kỷ lục Hội, rồi tin sái cổ khi bị bảo 'Fretia lên
# tầng 61'"): trước bản vá này, NPC hoàn toàn KHÔNG có dữ liệu thật nào về NGƯỜI CHƠI
# KHÁC — build_player_data_dump(bot, user_id) CHỈ đọc đúng 1 user_id. Chặn AI đừng bịa
# (xem core/npc_ai.py::_build_system_prompt()) là ĐÚNG nhưng CHƯA ĐỦ nếu câu hỏi hoàn
# toàn hợp lệ và hệ thống THỰC SỰ có số liệu để trả lời — bot.babel_progress vốn dĩ
# ĐÃ LÀ dict CHUNG {user_id: {"highest_floor_cleared": int}} của MỌI người chơi từng
# đụng Tháp Zenith (không chỉ 1 user_id như build_player_data_dump lọc), nên tính BXH
# TOÀN HỘI ở đây không cần thêm bảng dữ liệu mới — chỉ cần quét lại đúng dict đã có.
#
# ⚠️ KHÁC BẢN CHẤT với build_player_data_dump(): hàm dưới đây KHÔNG nhận `user_id`
# (không lọc theo 1 người) — gọi 1 LẦN /lượt chat (không cache tĩnh như TOPIC_FACTS
# vì bot.babel_progress đổi liên tục mỗi khi có người dọn tầng mới), kết quả đưa
# THẲNG vào core/npc_ai.py qua tham số MỚI `babel_leaderboard` (xem
# generate_npc_reply()) — bên gọi (cogs/guild_npcs.py) cần tự thêm 1 dòng gọi hàm này
# và truyền vào, xem hướng dẫn wiring ở cuối docstring hàm.
MAX_LEADERBOARD_ENTRIES = 5


def build_babel_leaderboard_facts(bot, top_n: int = MAX_LEADERBOARD_ENTRIES) -> str:
    """BXH THẬT (không phải suy luận/AI bịa) của Tầng Zenith cao nhất hiện do những ai
    nắm giữ, tính trực tiếp từ bot.babel_progress — dict CHUNG toàn bộ user_id, KHÔNG
    lọc theo 1 người như build_player_data_dump(). Cho NPC (VD Mary Gold — Tiếp Tân
    Hội Mạo Hiểm Giả, người tự nhận giữ "sổ sách của Hội") số liệu THẬT để trả lời câu
    "còn người khác thì sao" thay vì phải bịa hoặc né tránh hoàn toàn.

    Trả về chuỗi rỗng nếu bot chưa có bot.babel_progress / dict rỗng / mọi entry đều
    tầng 0 (an toàn để nhét thẳng vào prompt, giống build_player_data_dump()) —
    KHÔNG BAO GIỜ raise (bọc qua _safe(), y hệt triết lý an toàn của cả file).

    ⚠️ WIRING CẦN THÊM Ở cogs/guild_npcs.py (file này KHÔNG có trong repo được cung
    cấp nên không thể tự sửa) — trước dòng gọi `npc_ai.generate_npc_reply(...)`, thêm:
        babel_leaderboard = npc_player_context.build_babel_leaderboard_facts(bot)
    rồi truyền `babel_leaderboard=babel_leaderboard` vào lời gọi generate_npc_reply()
    (tham số mới, xem core/npc_ai.py). Thiếu bước wiring này thì NPC vẫn chỉ có
    hướng dẫn "đừng bịa/né tránh" như trước, KHÔNG tự nhiên có số liệu thật."""

    def _run() -> str:
        progress: dict = getattr(bot, "babel_progress", {}) or {}
        if not progress:
            return ""

        rows: list[tuple[int, int]] = []
        for uid, info in progress.items():
            floor = info.get("highest_floor_cleared", 0) if isinstance(info, dict) else 0
            if floor:
                rows.append((floor, uid))
        if not rows:
            return ""

        rows.sort(key=lambda pair: pair[0], reverse=True)

        get_user = getattr(bot, "get_user", None)
        parts = []
        for floor, uid in rows[:top_n]:
            user = get_user(uid) if callable(get_user) else None
            name = (
                getattr(user, "display_name", None)
                or getattr(user, "name", None)
                or f"người chơi #{uid}"
            )
            parts.append(f"{name} (tầng {floor})")

        return (
            f"BXH Tầng Zenith cao nhất TOÀN HỘI hiện tại (dữ liệu THẬT, top {len(parts)}): "
            + ", ".join(parts)
        )

    return _safe(_run) or ""


def build_rank_leaderboard_facts(bot, top_n: int = MAX_LEADERBOARD_ENTRIES) -> str:
    """BXH THẬT Hạng Mạo Hiểm Giả cao nhất TOÀN HỘI — Y HỆT triết lý/cấu trúc
    build_babel_leaderboard_facts() ở trên, chỉ khác nguồn: quét bot.guild_rank_state
    (core/guild_rank.py::_state(), dict CHUNG toàn bộ user_id đã /hmh_dangky, KHÔNG
    lọc theo 1 người như build_player_data_dump()) thay vì bot.babel_progress.

    Trả về chuỗi rỗng nếu bot chưa có bot.guild_rank_state / dict rỗng — an toàn để
    nhét thẳng vào prompt, KHÔNG BAO GIỜ raise (bọc qua _safe()).

    ⚠️ WIRING CẦN THÊM Ở cogs/guild_npcs.py — y hệt babel_leaderboard: gọi
        rank_leaderboard = npc_player_context.build_rank_leaderboard_facts(bot)
    rồi truyền `rank_leaderboard=rank_leaderboard` vào generate_npc_reply() (tham số
    mới, xem core/npc_ai.py)."""

    def _run() -> str:
        from data.guild_ranks import rank_index, rank_display

        state: dict = getattr(bot, "guild_rank_state", {}) or {}
        if not state:
            return ""

        rows: list[tuple[int, int, str]] = []
        for uid, entry in state.items():
            rank = entry.get("rank") if isinstance(entry, dict) else None
            if not rank:
                continue
            rows.append((rank_index(rank), uid, rank))
        if not rows:
            return ""

        rows.sort(key=lambda triple: triple[0], reverse=True)

        get_user = getattr(bot, "get_user", None)
        parts = []
        for _, uid, rank in rows[:top_n]:
            user = get_user(uid) if callable(get_user) else None
            name = (
                getattr(user, "display_name", None)
                or getattr(user, "name", None)
                or f"người chơi #{uid}"
            )
            parts.append(f"{name} ({rank_display(rank)})")

        return (
            f"BXH Hạng Mạo Hiểm Giả cao nhất TOÀN HỘI hiện tại (dữ liệu THẬT, top "
            f"{len(parts)}): " + ", ".join(parts)
        )

    return _safe(_run) or ""


# 🆕 SỬA BUG (thread "player_data_dump giành ngân sách TĨNH trước system_knowledge ở
# MỌI lượt chat, kể cả câu hỏi hoàn toàn KHÔNG phải về bản thân"): sau khi đảo thứ tự
# ưu tiên ngân sách để fix bug "Mary Gold quên tầng Zenith của chính người chơi hỏi",
# phát sinh đánh đổi ngược — player_data_dump được cogs/guild_npcs.py build VÔ ĐIỀU
# KIỆN mỗi lượt (không gate theo nội dung câu hỏi), nên nếu LUÔN cho nó giành ngân
# sách trước, thì system_knowledge (kiến thức chung — cần cho câu hỏi thuần lore/cơ
# chế, VD "công thức nấu Bệnh Ma Thạch làm sao") lại dễ bị cắt oan ở NHỮNG LƯỢT
# không hề liên quan gì tới dữ liệu cá nhân. Hàm dưới đây (Y HỆT khuôn
# mentions_leaderboard_topic() ngay dưới, chỉ khác chủ đề) cho core/npc_ai.py::
# _build_system_prompt() biết lượt chat NÀY có thật sự đang hỏi về CHÍNH người chơi
# hay không, để chỉ ưu tiên player_data_dump khi thật sự cần — còn lại vẫn nhường chỗ
# cho system_knowledge như hành vi gốc.
_SELF_REFERENCE_KEYWORDS = (
    "tôi", "toi", "của tôi", "cua toi", "của mình", "cua minh",
    "mình", "minh", "bản thân", "ban than", "tui", "của tui", "cua tui", "tớ", "của tớ",
)


def mentions_self(user_message: str) -> bool:
    """True nếu câu chat của người chơi tự nhắc tới BẢN THÂN (tôi/của tôi/mình/tui/
    tớ...) — dùng để quyết định LƯỢT NÀY nên ưu tiên ngân sách cho player_data_dump
    (dữ liệu cá nhân) hay system_knowledge (kiến thức chung) trước, xem
    core/npc_ai.py::_build_system_prompt(). Bọc qua _safe() — lỗi gì cũng trả False
    (an toàn hơn: thà bỏ lỡ 1 câu hỏi cá nhân rìa, rơi về hành vi gốc, còn hơn crash)."""

    def _run() -> bool:
        text = (user_message or "").lower()
        return any(kw in text for kw in _SELF_REFERENCE_KEYWORDS)

    return bool(_safe(_run))


# 🔧 SỬA BUG (thread "Groq HTTP 413 — Request too large, TPM Limit 8000"): 2 hàm
# build_babel_leaderboard_facts()/build_rank_leaderboard_facts() ở trên TỰ BẢN THÂN
# đều an toàn/gọn (mỗi cái top 5 dòng) — vấn đề KHÔNG nằm ở kích thước 1 khối, mà ở
# chỗ cogs/guild_npcs.py trước đây gọi CẢ HAI ở MỌI lượt chat, bất kể người chơi có
# hỏi gì liên quan hay không. Cộng dồn với player_data_dump (tới 6000 ký tự) vốn đã
# gần trần, 2 khối full-guild này là giọt nước tràn ly, gây 413 trên TẤT CẢ Groq key.
# Hàm dưới đây quyết định CÓ CẦN build 2 khối đó cho lượt chat này không — chỉ khi câu
# chat thật sự nhắc tới chủ đề BXH/kỷ lục/hạng, tránh tốn token cho >90% lượt chat
# bình thường (mua bán, nhiệm vụ, tán gẫu) không liên quan gì tới xếp hạng người khác.
# 🔧 SỬA BUG (thread ảnh chụp "Mary Gold không biết tiến độ Tháp Zenith của người chơi
# khác, đẩy qua Torren dù hệ thống THẬT ĐÃ có babel_leaderboard"): câu hỏi gốc dẫn tới
# ảnh chụp đó là hỏi tiến độ/tầng Tháp Zenith của 1 NGƯỜI CHƠI KHÁC — đúng loại câu hỏi
# babel_leaderboard được sinh ra để trả lời — nhưng người chơi dùng từ "tiến độ" (rất tự
# nhiên khi hỏi ai đó đang ở tầng nào), một từ HOÀN TOÀN KHÔNG có trong danh sách keyword
# cũ (chỉ có "kỷ lục", "cao nhất", "xếp hạng"...). Gate không khớp -> babel_leaderboard
# không được build/truyền vào -> Mary Gold ĐÚNG THEO THIẾT KẾ phải từ chối (không bịa số
# liệu người khác, xem _build_system_prompt() ở npc_ai.py) -> đẩy sang Torren, y hệt như
# đang tự bịa 1 lối thoát cho vai diễn thay vì THỰC SỰ có mà không dùng. Đây KHÔNG phải
# lỗi AI hallucination — là lỗ hổng Ở GATE khiến 1 câu hỏi hợp lệ bị coi là "không liên
# quan tới BXH". Thêm các cách hỏi "tiến độ/tầng của ai đó" tự nhiên khác vào danh sách.
_LEADERBOARD_KEYWORDS = (
    "kỷ lục", "ky luc", "bxh", "xếp hạng", "xep hang", "thứ hạng", "thu hang",
    "đứng đầu", "dung dau", "cao nhất", "cao nhat", "giỏi nhất", "gioi nhat",
    "hạng mạo hiểm", "hang mao hiem", "lên tầng", "len tang", "leaderboard",
    "ai giữ", "ai giu", "record",
    "tiến độ", "tien do", "tầng mấy", "tang may", "tầng bao nhiêu", "tang bao nhieu",
    "lên tới tầng", "len toi tang", "dọn tới tầng", "don toi tang", "dọn tầng", "don tang",
    "tầng của", "tang cua",
    # 🔧 SỬA BUG (tiếp — mở rộng phòng ngừa, cùng thread "tiến độ" bị sót): keyword
    # matching thủ công về bản chất KHÔNG BAO GIỜ phủ hết mọi cách hỏi tự nhiên — thêm
    # loạt cách hỏi phổ biến khác cùng chủ đề "so sánh tầng/hạng với người khác" mà
    # danh sách cũ chưa phủ, để giảm xác suất lặp lại đúng dạng bug này với 1 từ khác.
    "leo tầng", "leo tang", "leo tới", "leo toi", "leo lên", "leo len",
    "vượt qua", "vuot qua", "qua mặt", "qua mat", "vượt", "vuot",
    "so với", "so voi", "so sánh", "so sanh", "hơn ai", "hon ai",
    "ai hơn", "ai hon", "ai cao hơn", "ai cao hon", "cao hơn", "cao hon",
    "hạng của", "hang cua", "top mấy", "top may", "đứng thứ", "dung thu",
    "hạng cao nhất", "hang cao nhat", "giữ kỷ lục", "giu ky luc",
)


def mentions_leaderboard_topic(user_message: str) -> bool:
    """True nếu câu chat của người chơi (KHÔNG phải data hệ thống) có nhắc tới chủ đề
    BXH/kỷ lục/hạng — dùng để quyết định CÓ CẦN gọi build_babel_leaderboard_facts()/
    build_rank_leaderboard_facts() cho lượt này không, tránh nhét 2 khối full-guild
    vào MỌI lượt chat (xem comment ngay trên). Bọc qua _safe() — lỗi/thiếu gì cũng
    trả False (an toàn hơn: thà bỏ lỡ 1 câu hỏi rìa còn hơn tràn token mọi lượt)."""

    def _run() -> bool:
        text = (user_message or "").lower()
        return any(kw in text for kw in _LEADERBOARD_KEYWORDS)

    return bool(_safe(_run))
