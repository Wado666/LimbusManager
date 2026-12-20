"""core/npc_engine.py

State MÁY (KHÔNG gọi API/network, KHÔNG import discord) cho hệ NPC Hội Mạo Hiểm Giả +
Chương Dạo Đầu Tháp Zenith (data/guild_npcs.py). cogs/guild_npcs.py gọi các hàm ở đây
để đọc/ghi state trên `bot`; core/npc_ai.py lo riêng phần gọi Claude API + parse JSON.
Tách 3 lớp (data thuần / state máy / gọi AI) theo ĐÚNG tinh thần data/weapons.py +
core/equipment.py đã có trong dự án.

===================================================================
STATE LƯU TRÊN BOT (persist qua core/storage.py — xem ghi chú thêm ở _serialize()/
load_state() bên đó):
===================================================================
- bot.npc_channel_bindings: dict[guild_id -> dict[npc_key -> channel_id]]
      Kênh/Thread THẬT admin đã /npc_bind cho từng NPC, RIÊNG THEO SERVER.
- bot.npc_image_overrides: dict[npc_key -> {"avatar": url|None, "portraits": {emotion: [url, ...]}}]
      Ghi đè ảnh qua /npc_set_image — KHÔNG theo server (nhân vật/lore dùng chung). Mỗi
      biểu cảm giờ là 1 LIST url (không phải 1 url cố định) — resolve_portrait_url() chọn
      ngẫu nhiên 1 url trong list mỗi lần NPC trả lời, để đỡ lặp ảnh liên tục.
- bot.npc_player_state: dict[user_id -> {
        "flags": [flag, ...],                 # mốc BEATS đã hoàn thành (data.guild_npcs.BEATS)
        "affinity": {npc_key: int},            # thiện cảm TÍCH LŨY theo từng NPC, không tự reset
        "beat_turns": {beat_key: int},         # số lượt đã nói trong ĐÚNG beat đó (còn đang mở)
        "history": {npc_key: [{"role": "user"|"npc", "content": str}, ...]},
        "memories": {npc_key: [str, ...]},     # 🆕 TRÍ NHỚ DÀI HẠN — khác hẳn "history" ở
              # trên: "history" chỉ giữ HISTORY_MAX_TURNS lượt GẦN NHẤT rồi tự rớt (mất
              # vĩnh viễn), còn "memories" là danh sách các CÂU TÓM TẮT dài hạn do CHÍNH
              # AI tự quyết định "đáng nhớ" (qua field "new_memory" trong JSON trả về, xem
              # core/npc_ai.py), được add_memory() ghi thẳng xuống đây rồi PERSIST xuống
              # save_state.json (core/storage.py) — sống sót qua restart, không phụ thuộc
              # cửa sổ history. Nhồi lại NGUYÊN VẸN vào system prompt mỗi lượt sau (xem
              # core/npc_ai.py::_build_system_prompt()), y hệt cách "affinity"/"flags"
              # được nhồi lại — RIÊNG THEO TỪNG npc_key (đúng tinh thần cảnh báo "rò rỉ
              # giữa các NPC" ở core/npc_player_context.py: 1 bí mật kể cho NPC A không tự
              # nhiên bị NPC B "biết" theo).
    }] — GLOBAL theo user_id (không theo server), giống bot.guildhall_positions.

- bot._npc_activity_cache, bot._npc_ambient_next: TẠM THỜI, KHÔNG persist (reset khi
      bot restart, chấp nhận được) — phục vụ hoạt động nền/tường thuật tự động
      (current_activity() / should_send_ambient() bên dưới), giống bot._npc_cooldowns.
"""
from __future__ import annotations

import random
import time

from data.guild_npcs import BEATS, FINAL_FLAG, NPCS

HISTORY_MAX_TURNS = 12  # số LƯỢT (user+npc = 2 dòng/lượt) giữ lại làm ngữ cảnh gần nhất cho prompt AI.
MEMORY_MAX_ENTRIES = 30  # số câu trí nhớ DÀI HẠN tối đa giữ lại / user / npc_key — vượt
    # quá thì XOÁ câu CŨ NHẤT trước (FIFO), để prompt không phình vô hạn theo thời gian
    # (nhiều tháng roleplay dồn lại). Chỉnh hằng số này nếu thấy quá ít/quá dài prompt.
AFFINITY_MIN, AFFINITY_MAX = -10, 20
NPC_COOLDOWN_SECONDS = 4  # chặn spam gọi API liên tục — tính theo user, KHÔNG theo từng NPC riêng.
NPC_ACTIVITY_TTL_SECONDS = (45, 150)  # (min, max) giây trước khi 1 NPC đổi sang hoạt động khác.
NPC_AMBIENT_INTERVAL_SECONDS = (240, 600)  # (min, max) giây giữa 2 lần tự thả tường thuật/kênh.


# ---------------------------------------------------------------
# Khởi tạo/đọc state gốc — lazy-init phòng khi core/storage.py load_state() chạy trên
# 1 bản save CŨ hơn (chưa có field này), hoặc cog vô tình được truy cập trước setup_hook.
# ---------------------------------------------------------------
def _ensure_root(bot) -> None:
    if not hasattr(bot, "npc_channel_bindings"):
        bot.npc_channel_bindings = {}
    if not hasattr(bot, "npc_image_overrides"):
        bot.npc_image_overrides = {}
    if not hasattr(bot, "npc_player_state"):
        bot.npc_player_state = {}
    if not hasattr(bot, "npc_dynamic_beats"):
        bot.npc_dynamic_beats = {}  # npc_key -> [beat động do Admin định nghĩa, xem check_dynamic_beats()].
    if not hasattr(bot, "_npc_cooldowns"):
        bot._npc_cooldowns = {}  # TẠM THỜI, KHÔNG persist — chỉ chặn spam trong đúng phiên chạy hiện tại.
    if not hasattr(bot, "_npc_activity_cache"):
        bot._npc_activity_cache = {}  # npc_key -> (activity_text, expire_monotonic) — TẠM THỜI, KHÔNG persist.
    if not hasattr(bot, "_npc_ambient_next"):
        bot._npc_ambient_next = {}  # channel_id -> mốc monotonic được phép tự thả tường thuật tiếp theo.


def _default_player_state() -> dict:
    return {"flags": [], "affinity": {}, "beat_turns": {}, "history": {}, "memories": {}}


def get_player_state(bot, user_id: int) -> dict:
    _ensure_root(bot)
    state = bot.npc_player_state.setdefault(int(user_id), _default_player_state())
    # 🆕 Tương thích ngược: state cũ nạp từ save_state.json TRƯỚC bản có "memories" sẽ
    # thiếu hẳn key này (core/storage.py::load_state() cũng .get() rỗng an toàn) —
    # backfill ngay tại đây để mọi hàm push_history-style bên dưới không cần tự kiểm
    # tra `"memories" not in state` lặp lại ở từng nơi.
    state.setdefault("memories", {})
    return state


# ---------------------------------------------------------------
# Bind kênh <-> NPC — RIÊNG THEO SERVER, admin dùng /npc_bind ngay trong kênh muốn gắn.
# ---------------------------------------------------------------
def bind_npc(bot, guild_id: int, npc_key: str, channel_id: int) -> None:
    _ensure_root(bot)
    bot.npc_channel_bindings.setdefault(int(guild_id), {})[npc_key] = int(channel_id)


def unbind_npc(bot, guild_id: int, npc_key: str) -> bool:
    _ensure_root(bot)
    guild_map = bot.npc_channel_bindings.get(int(guild_id), {})
    return guild_map.pop(npc_key, None) is not None


def npc_key_for_channel(bot, guild_id: int, channel_id: int) -> str | None:
    _ensure_root(bot)
    guild_map = bot.npc_channel_bindings.get(int(guild_id), {})
    for npc_key, cid in guild_map.items():
        if cid == int(channel_id):
            return npc_key
    return None


def channel_for_npc(bot, guild_id: int, npc_key: str) -> int | None:
    _ensure_root(bot)
    return bot.npc_channel_bindings.get(int(guild_id), {}).get(npc_key)


def all_bindings(bot, guild_id: int) -> dict:
    _ensure_root(bot)
    return dict(bot.npc_channel_bindings.get(int(guild_id), {}))


# ---------------------------------------------------------------
# Thiện cảm — tích luỹ, KHÔNG tự reset theo beat/theo ngày.
# ---------------------------------------------------------------
def get_affinity(bot, user_id: int, npc_key: str) -> int:
    state = get_player_state(bot, user_id)
    return int(state["affinity"].get(npc_key, 0))


def add_affinity(bot, user_id: int, npc_key: str, delta: int) -> int:
    state = get_player_state(bot, user_id)
    current = state["affinity"].get(npc_key, 0)
    new_value = max(AFFINITY_MIN, min(AFFINITY_MAX, current + int(delta)))
    state["affinity"][npc_key] = new_value
    return new_value


# ---------------------------------------------------------------
# Flags (mốc BEATS đã hoàn thành) + beat hiện tại.
# ---------------------------------------------------------------
def has_flag(bot, user_id: int, flag: str) -> bool:
    return flag in get_player_state(bot, user_id)["flags"]


def set_flag(bot, user_id: int, flag: str) -> None:
    state = get_player_state(bot, user_id)
    if flag not in state["flags"]:
        state["flags"].append(flag)


def current_beat(bot, user_id: int) -> dict | None:
    """Beat ĐẦU TIÊN trong BEATS mà cờ `sets_flag` CHƯA có trong flags người chơi —
    None nếu đã xong hết (FINAL_FLAG đã set). BEATS là chuỗi TUYẾN TÍNH nên `requires`
    của beat đầu tiên còn thiếu LUÔN đã được thoả (beat liền trước nó đã set flag đó)."""
    state = get_player_state(bot, user_id)
    flags = set(state["flags"])
    for beat in BEATS:
        if beat["sets_flag"] not in flags:
            return beat
    return None


def is_prologue_complete(bot, user_id: int) -> bool:
    return has_flag(bot, user_id, FINAL_FLAG)


def get_beat_turns(bot, user_id: int, beat_key: str) -> int:
    return int(get_player_state(bot, user_id)["beat_turns"].get(beat_key, 0))


def record_beat_turn(bot, user_id: int, beat_key: str) -> int:
    state = get_player_state(bot, user_id)
    n = state["beat_turns"].get(beat_key, 0) + 1
    state["beat_turns"][beat_key] = n
    return n


def beat_requirements_met(bot, user_id: int, beat: dict) -> bool:
    """Kiểm tra ĐỘC LẬP với những gì AI 'nghĩ' — engine mới là bên quyết định cuối cùng
    có cho chốt beat hay không (min_affinity + min_turns + requires), đúng tinh thần
    docstring data/guild_npcs.py ('người chơi không thể xin AI cho qua')."""
    npc_key = beat["npc"]
    if get_affinity(bot, user_id, npc_key) < beat.get("min_affinity", 0):
        return False
    if get_beat_turns(bot, user_id, beat["key"]) < beat.get("min_turns", 1):
        return False
    for req_flag in beat.get("requires", []):
        if not has_flag(bot, user_id, req_flag):
            return False
    return True


def try_complete_beat(bot, user_id: int, beat: dict) -> bool:
    """Gọi SAU khi AI phát đúng `tag` của beat hiện tại — chỉ thật sự chốt (set flag)
    nếu đủ điều kiện engine; trả về True nếu vừa chốt xong, False nếu bị engine chặn
    (AI phát tag sớm, hoặc người chơi cố nói vài câu để "ép" AI cho qua nhưng chưa đủ
    min_turns/min_affinity thật)."""
    if not beat_requirements_met(bot, user_id, beat):
        return False
    set_flag(bot, user_id, beat["sets_flag"])
    return True


# ---------------------------------------------------------------
# Lịch sử hội thoại ngắn hạn — CHỈ giữ HISTORY_MAX_TURNS lượt gần nhất để nhồi vào
# prompt AI, không lưu toàn bộ lịch sử (tránh phình prompt/tốn token thật mỗi tin nhắn).
# ---------------------------------------------------------------
def push_history(bot, user_id: int, npc_key: str, role: str, content: str) -> None:
    state = get_player_state(bot, user_id)
    hist = state["history"].setdefault(npc_key, [])
    hist.append({"role": role, "content": content})
    max_lines = HISTORY_MAX_TURNS * 2
    if len(hist) > max_lines:
        del hist[: len(hist) - max_lines]


def get_history(bot, user_id: int, npc_key: str) -> list:
    return list(get_player_state(bot, user_id)["history"].get(npc_key, []))


# ---------------------------------------------------------------
# 🆕 Trí nhớ DÀI HẠN — khác "history" ở trên (history chỉ giữ ngắn hạn rồi rớt): đây là
# các câu TÓM TẮT do CHÍNH AI tự chọn ra là "đáng nhớ lâu dài" (thân thế, lời hứa, bí
# mật người chơi vừa tiết lộ...) qua field "new_memory" ở core/npc_ai.py, PERSIST xuống
# save_state.json (core/storage.py) nên sống sót qua restart/rớt khỏi cửa sổ history.
# RIÊNG THEO TỪNG npc_key (giống "history"/"affinity") — 1 NPC không tự nhiên "biết"
# trí nhớ đã ghi với NPC khác, tránh đúng lỗi "rò rỉ giữa các NPC" đã ghi chú ở
# core/npc_player_context.py.
# ---------------------------------------------------------------
def get_memories(bot, user_id: int, npc_key: str) -> list[str]:
    return list(get_player_state(bot, user_id)["memories"].get(npc_key, []))


def add_memory(bot, user_id: int, npc_key: str, text: str) -> bool:
    """Thêm 1 câu trí nhớ dài hạn — trả về False (KHÔNG thêm) nếu text rỗng/toàn
    khoảng trắng, hoặc trùng NGUYÊN VĂN (sau khi rstrip/lstrip) 1 câu đã có sẵn (tránh
    AI lỡ lặp lại "new_memory" y hệt lượt trước làm phình danh sách vô ích) — ngược lại
    trả về True. Vượt quá MEMORY_MAX_ENTRIES thì tự xoá câu CŨ NHẤT trước (FIFO)."""
    text = str(text or "").strip()
    if not text:
        return False
    state = get_player_state(bot, user_id)
    mem_list = state["memories"].setdefault(npc_key, [])
    if text in mem_list:
        return False
    mem_list.append(text)
    if len(mem_list) > MEMORY_MAX_ENTRIES:
        del mem_list[: len(mem_list) - MEMORY_MAX_ENTRIES]
    return True


def clear_memories(bot, user_id: int, npc_key: str | None = None) -> None:
    """Xoá trí nhớ dài hạn — CHỈ đúng 1 NPC nếu truyền npc_key, hoặc TOÀN BỘ mọi NPC
    của người chơi này nếu để None (dùng khi Admin cần "cho làm lại từ đầu" quan hệ
    với NPC, tương tự tinh thần reset_player() bên dưới nhưng không đụng flags/beat)."""
    state = get_player_state(bot, user_id)
    if npc_key is None:
        state["memories"] = {}
    else:
        state["memories"].pop(npc_key, None)


# 🔧 SỬA BUG (thread "Yue" — NPC tự lặp lại 1 thành tích ĐÃ BỊA từ TRƯỚC khi có data
# BXH thật): clear_memories() ở trên chỉ dọn trí nhớ DÀI HẠN (field "new_memory") —
# nhưng history NGẮN HẠN (12 lượt gần nhất, push_history() ở trên) vẫn giữ NGUYÊN VĂN
# lượt chat CŨ lúc NPC bịa ra cái tên đó, nên dù đã có khối BXH thật + guard rail mới,
# model vẫn đọc thấy CHÍNH LỜI NÓ vừa nói trong history và ưu tiên nhất quán với bản
# thân hơn là tin dữ liệu mới. Cần xoá CẢ 2 nguồn khi 1 niềm tin sai đã lỡ bị "ghi sổ"
# — dùng khi Admin cần dọn sạch 1 hội thoại đã nhiễm thông tin bịa, KHÔNG đụng
# flags/beat/affinity (chỉ đúng phần lời thoại + trí nhớ dài hạn).
def clear_history(bot, user_id: int, npc_key: str | None = None) -> None:
    """Xoá history NGẮN HẠN (12 lượt gần nhất nhồi vào prompt AI) — CHỈ đúng 1 NPC nếu
    truyền npc_key, hoặc TOÀN BỘ mọi NPC của người chơi này nếu để None. Dùng CHUNG với
    clear_memories() khi cần dọn sạch 1 niềm tin sai NPC đã lỡ khẳng định trước đó
    (VD 1 thành tích bịa của người chơi khác), vì bản thân niềm tin sai đó có thể nằm ở
    CẢ 2 nơi (history ngắn hạn LẪN memories dài hạn nếu đã lỡ được ghi qua "new_memory")."""
    state = get_player_state(bot, user_id)
    if npc_key is None:
        state["history"] = {}
    else:
        state["history"].pop(npc_key, None)


# ---------------------------------------------------------------
# 🆕 "secrets" mở khoá theo thiện cảm — CHỈ trả về những secret đã đủ điều kiện, dùng
# để nhồi vào system prompt. Secret CHƯA đủ thiện cảm KHÔNG BAO GIỜ được đưa cho AI
# thấy, để AI không thể "lỡ miệng" tiết lộ trước hạn dù cố tình bị người chơi hỏi dồn.
#
# ĐỊNH DẠNG mỗi secret trong data/guild_npcs.py::NPCS[npc_key]["secrets"] LÀ 1 tuple:
#   - (min_affinity, text)                   — dạng CŨ, y hệt trước đây, vẫn hoạt động.
#   - (min_affinity, text, keyword)          — dạng MỚI: NGOÀI đủ affinity, còn bắt
#     buộc phải có ÍT NHẤT 1 câu trong "memories" (core/npc_engine.py::get_memories())
#     của ĐÚNG người chơi + ĐÚNG npc_key này chứa `keyword` (khớp KHÔNG phân biệt
#     hoa/thường, chỉ cần là SUBSTRING) — dùng cho bí mật chỉ nên hé lộ SAU KHI người
#     chơi đã thật sự kể/xác nhận 1 chi tiết cụ thể trước đó (VD chỉ tiết lộ thân thế
#     thật của NPC nếu người chơi đã từng thổ lộ chuyện gia đình mình), thay vì chỉ
#     dựa vào 1 con số affinity chung chung.
# ---------------------------------------------------------------
def unlocked_secrets(bot, user_id: int, npc_key: str) -> list:
    npc = NPCS.get(npc_key)
    if npc is None:
        return []
    affinity = get_affinity(bot, user_id, npc_key)
    memories_lower: list[str] | None = None  # lazy — chỉ tính nếu THẬT SỰ có secret cần keyword.
    result = []
    for entry in npc.get("secrets", []):
        min_aff, text = entry[0], entry[1]
        if affinity < min_aff:
            continue
        keyword = entry[2] if len(entry) > 2 else None
        if keyword:
            if memories_lower is None:
                memories_lower = [m.lower() for m in get_memories(bot, user_id, npc_key)]
            if not any(keyword.lower() in m for m in memories_lower):
                continue
        result.append(text)
    return result


# ---------------------------------------------------------------
# 🆕 "Bậc quan hệ" — tóm gọn affinity + SỐ LƯỢNG trí nhớ dài hạn đã tích luỹ thành 1
# nhãn tiếng Việt duy nhất, nhồi thẳng vào system prompt (core/npc_ai.py) để AI tự
# điều chỉnh GIỌNG ĐIỆU/mức độ thân mật cho hợp — KHÔNG ảnh hưởng gì tới việc mở khoá
# secrets/beat (2 cái đó vẫn kiểm tra affinity/memories TRỰC TIẾP, độc lập, xem
# unlocked_secrets()/beat_requirements_met() — bậc quan hệ CHỈ là 1 gợi ý văn phong).
#
# Ý tưởng: 2 người chơi CÙNG affinity nhưng 1 người đã kể rất nhiều chuyện (nhiều
# memories) với NPC này thì NÊN được NPC đối xử "có chiều sâu" hơn — mỗi
# MEMORY_TIER_BONUS_THRESHOLDS[i] cái memory đã tích luỹ thì +1 bậc so với bậc gốc
# tính riêng từ affinity, tối đa không vượt quá bậc cao nhất trong RELATIONSHIP_TIERS.
# ---------------------------------------------------------------
RELATIONSHIP_TIERS: list[tuple[int, str]] = [
    (AFFINITY_MIN, "xa lạ, còn dè dặt/cảnh giác"),
    (0, "quen mặt, chưa thật sự thân"),
    (5, "thân thiện, đã cởi mở hơn"),
    (10, "thân thiết, tin tưởng nhau"),
    (15, "tri kỷ, tin tưởng gần như tuyệt đối"),
]
MEMORY_TIER_BONUS_THRESHOLDS: tuple[int, ...] = (3, 6, 10, 15)


def relationship_tier(bot, user_id: int, npc_key: str) -> str:
    """Trả về 1 nhãn tiếng Việt mô tả bậc quan hệ HIỆN TẠI với ĐÚNG NPC này — KHÔNG
    BAO GIỜ raise (an toàn để gọi thẳng vào system prompt mỗi lượt)."""
    affinity = get_affinity(bot, user_id, npc_key)
    base_idx = 0
    for i, (threshold, _label) in enumerate(RELATIONSHIP_TIERS):
        if affinity >= threshold:
            base_idx = i
    mem_count = len(get_memories(bot, user_id, npc_key))
    bonus = sum(1 for t in MEMORY_TIER_BONUS_THRESHOLDS if mem_count >= t)
    idx = min(base_idx + bonus, len(RELATIONSHIP_TIERS) - 1)
    return RELATIONSHIP_TIERS[idx][1]


# ---------------------------------------------------------------
# 🆕 BEAT ĐỘNG (dynamic beats) — KHÁC HẲN "BEATS" ở data/guild_npcs.py (BEATS là
# TUYẾN TÍNH, viết cứng lúc code, dùng cho đúng 1 lần Chương Dạo Đầu): đây là các mốc
# quan hệ PHỤ, Admin tự định nghĩa LÚC BOT ĐANG CHẠY (không cần sửa code/redeploy),
# GẮN VÀO 1 npc_key cụ thể, tự động "chốt" khi 1 người chơi vừa đủ affinity VỪA đã
# tích luỹ đủ trí nhớ có chứa 1 `keyword` nhất định — dùng cho quan hệ "phát triển
# ngoài lề" không nằm trong tuyến chính (VD "NPC coi người chơi như em út" sau khi đã
# thân + từng kể chuyện gia đình), CHỨ KHÔNG PHẢI để AI tự bịa beat mới — AI KHÔNG hề
# tham gia định nghĩa/qua quyết định chốt beat động, chỉ có Admin (qua lệnh
# /npc_dynamic_beat_add) và engine (khớp keyword/số liệu) mới quyết định.
#
# LƯU Ở ĐÂU: bot.npc_dynamic_beats: dict[npc_key -> list[{
#     "key": str,                 # định danh DUY NHẤT trong phạm vi 1 npc_key
#     "keyword": str,             # substring cần khớp trong ÍT NHẤT 1 memory (KHÔNG
#                                 # phân biệt hoa/thường), rỗng nghĩa là KHÔNG yêu cầu
#                                 # keyword (chỉ cần đủ affinity/min_memories)
#     "min_affinity": int,        # affinity tối thiểu (mặc định 0)
#     "min_memories": int,        # SỐ memory tối thiểu đã có với npc_key này (mặc định 0)
#     "announce": str | None,     # dòng thông báo cogs/guild_npcs.py gửi vào kênh khi
#                                 # vừa chốt xong — None thì KHÔNG thông báo gì (chỉ
#                                 # lặng lẽ set flag, dùng cho mốc nội bộ không cần
#                                 # tuyên bố ồn ào)
# }]] — GLOBAL theo npc_key (KHÔNG theo server, giống bot.npc_image_overrides: đây là
# LORE/NỘI DUNG do Admin viết, dùng chung mọi server, không phải state của 1 người).
#
# ⚠️ Đã HOÀN THÀNH với 1 người chơi thì set_flag(f"dynamic:{npc_key}:{key}") NGAY, để
# KHÔNG chốt lặp lại + KHÔNG tự "quên" nếu sau đó Admin sửa/xoá định nghĩa gốc.
# ---------------------------------------------------------------
def add_dynamic_beat(bot, npc_key: str, key: str, keyword: str = "",
                      min_affinity: int = 0, min_memories: int = 0,
                      announce: str | None = None) -> bool:
    """Thêm 1 định nghĩa beat động cho npc_key — trả về False (KHÔNG thêm) nếu `key`
    đã tồn tại sẵn cho ĐÚNG npc_key này (phải remove_dynamic_beat() trước nếu muốn sửa,
    tránh Admin lỡ tay tạo trùng làm rối), ngược lại trả về True."""
    _ensure_root(bot)
    defs = bot.npc_dynamic_beats.setdefault(npc_key, [])
    if any(d["key"] == key for d in defs):
        return False
    defs.append({
        "key": key,
        "keyword": (keyword or "").strip(),
        "min_affinity": int(min_affinity),
        "min_memories": int(min_memories),
        "announce": (announce or "").strip() or None,
    })
    return True


def remove_dynamic_beat(bot, npc_key: str, key: str) -> bool:
    _ensure_root(bot)
    defs = bot.npc_dynamic_beats.get(npc_key, [])
    before = len(defs)
    bot.npc_dynamic_beats[npc_key] = [d for d in defs if d["key"] != key]
    return len(bot.npc_dynamic_beats[npc_key]) < before


def list_dynamic_beats(bot, npc_key: str) -> list[dict]:
    _ensure_root(bot)
    return list(bot.npc_dynamic_beats.get(npc_key, []))


def _dynamic_flag(npc_key: str, key: str) -> str:
    return f"dynamic:{npc_key}:{key}"


def seed_default_dynamic_beats(bot) -> int:
    """🆕 Nạp sẵn data/guild_npcs.py::DEFAULT_DYNAMIC_BEATS (nếu có khai báo) vào
    bot.npc_dynamic_beats — gọi 1 LẦN lúc bot khởi động (VD setup_hook/on_ready của
    cogs/guild_npcs.py) để Admin có sẵn vài mốc quan hệ phụ MẪU cho từng NPC mà KHÔNG
    cần gõ tay từng /npc_dynamic_beat_add. AN TOÀN gọi lại nhiều lần (VD mỗi lần bot
    restart): add_dynamic_beat() tự bỏ qua (không tạo trùng/không ghi đè) bất kỳ `key`
    nào đã tồn tại sẵn cho đúng npc_key đó — kể cả nếu Admin đã /npc_dynamic_beat_remove
    rồi lại muốn seed lại, hàm này KHÔNG tự "hồi sinh" cái đã bị xoá (vì key vẫn coi là
    chưa tồn tại và sẽ được add lại đúng như định nghĩa gốc — nếu không muốn vậy, Admin
    nên sửa/xoá thẳng DEFAULT_DYNAMIC_BEATS thay vì remove lúc chạy).

    Trả về SỐ beat MỚI vừa thêm (0 nếu data/guild_npcs.py không khai báo
    DEFAULT_DYNAMIC_BEATS, hoặc mọi key trong đó đã tồn tại sẵn — an toàn gọi bất kể
    trường hợp nào, KHÔNG BAO GIỜ raise)."""
    try:
        from data.guild_npcs import DEFAULT_DYNAMIC_BEATS
    except ImportError:
        return 0
    added = 0
    for entry in DEFAULT_DYNAMIC_BEATS:
        try:
            ok = add_dynamic_beat(
                bot,
                entry["npc"],
                entry["key"],
                keyword=entry.get("keyword", ""),
                min_affinity=entry.get("min_affinity", 0),
                min_memories=entry.get("min_memories", 0),
                announce=entry.get("announce"),
            )
        except Exception:
            continue  # 1 entry lỗi/thiếu field không được làm sập seed các entry còn lại.
        if ok:
            added += 1
    return added


def check_dynamic_beats(bot, user_id: int, npc_key: str) -> list[dict]:
    """Gọi SAU MỖI lượt chat (dù có memory mới hay không — affinity 1 mình cũng có thể
    vừa đủ ngưỡng) — trả về danh sách CÁC định nghĩa VỪA chốt xong ở lượt này (rỗng
    nếu không có gì mới). Mỗi định nghĩa vừa chốt sẽ được set_flag() NGAY bên trong
    hàm này, nên gọi lại lần nữa (VD lượt kế tiếp) sẽ KHÔNG trả lại nó nữa."""
    _ensure_root(bot)
    defs = bot.npc_dynamic_beats.get(npc_key, [])
    if not defs:
        return []
    affinity = get_affinity(bot, user_id, npc_key)
    memories = get_memories(bot, user_id, npc_key)
    memories_lower = [m.lower() for m in memories]
    completed = []
    for d in defs:
        flag = _dynamic_flag(npc_key, d["key"])
        if has_flag(bot, user_id, flag):
            continue  # đã chốt từ trước, KHÔNG chốt lại lần 2.
        if affinity < d["min_affinity"]:
            continue
        if len(memories) < d["min_memories"]:
            continue
        if d["keyword"] and not any(d["keyword"].lower() in m for m in memories_lower):
            continue
        set_flag(bot, user_id, flag)
        completed.append(d)
    return completed


# ---------------------------------------------------------------
# Cooldown chống spam — KHÔNG persist (reset khi bot restart), chấp nhận được vì đây
# chỉ để hạn chế gọi API dồn dập trong 1 phiên chạy, không phải cơ chế cân bằng game.
# ---------------------------------------------------------------
def check_and_set_cooldown(bot, user_id: int) -> float:
    """Trả về SỐ GIÂY còn phải chờ (0.0 nếu được phép gọi ngay — và NGAY LẬP TỨC cập
    nhật mốc cooldown mới trong trường hợp đó)."""
    _ensure_root(bot)
    now = time.monotonic()
    last = bot._npc_cooldowns.get(int(user_id), 0.0)
    remaining = NPC_COOLDOWN_SECONDS - (now - last)
    if remaining > 0:
        return remaining
    bot._npc_cooldowns[int(user_id)] = now
    return 0.0


# ---------------------------------------------------------------
# "Hoạt động hiện tại" của NPC — CHỈ để tường thuật cho sống động (không phải state/
# toạ độ thật, KHÔNG đụng core/field_position.py), luân phiên ngẫu nhiên theo thời gian.
# DÙNG CHUNG 1 hoạt động cho 1 NPC ở MỌI server/kênh (NPC là 1 người, không bị nhân bản
# theo server) — đúng tinh thần bot.npc_image_overrides (không theo server).
# ---------------------------------------------------------------
def current_activity(bot, npc_key: str) -> str | None:
    """Trả về 1 dòng hoạt động NGẮN hiện tại của NPC (tự đổi ngẫu nhiên sau mỗi
    NPC_ACTIVITY_TTL_SECONDS, KHÔNG persist) — None nếu NPC không khai báo `activities`
    trong data/guild_npcs.py."""
    _ensure_root(bot)
    npc = NPCS.get(npc_key)
    activities = npc.get("activities") if npc else None
    if not activities:
        return None
    now = time.monotonic()
    cached = bot._npc_activity_cache.get(npc_key)
    if cached is not None and cached[1] > now:
        return cached[0]
    text = random.choice(activities)
    bot._npc_activity_cache[npc_key] = (text, now + random.uniform(*NPC_ACTIVITY_TTL_SECONDS))
    return text


# ---------------------------------------------------------------
# Cooldown tường thuật nền theo TỪNG KÊNH — dùng bởi task chạy nền (cogs/guild_npcs.py::
# ambient_task) để rải ngẫu nhiên, tránh dội tin nhắn dồn dập dù task có chạy mỗi vài
# phút. KHÔNG persist (chấp nhận được, chỉ là tường thuật vặt, không phải cơ chế game).
# ---------------------------------------------------------------
def should_send_ambient(bot, channel_id: int) -> bool:
    """Có nên tự thả 1 dòng tường thuật vào kênh này NGAY BÂY GIỜ không — nếu True thì
    NGAY LẬP TỨC dời mốc lần sau (random trong NPC_AMBIENT_INTERVAL_SECONDS) luôn."""
    _ensure_root(bot)
    now = time.monotonic()
    next_allowed = bot._npc_ambient_next.get(int(channel_id), 0.0)
    if now < next_allowed:
        return False
    bot._npc_ambient_next[int(channel_id)] = now + random.uniform(*NPC_AMBIENT_INTERVAL_SECONDS)
    return True


# ---------------------------------------------------------------
# Reset (Admin) — dùng khi cần cho 1 người chơi làm lại Chương Dạo Đầu từ đầu.
# ---------------------------------------------------------------
def reset_player(bot, user_id: int) -> None:
    _ensure_root(bot)
    bot.npc_player_state[int(user_id)] = _default_player_state()


# ---------------------------------------------------------------
# Ảnh (avatar + portrait theo emotion) — ưu tiên override /npc_set_image, rơi về
# data/guild_npcs.py, rơi về neutral, rồi rơi về avatar, rồi None (embed engine tự ẩn
# ảnh nếu None — xem docstring "CÁCH ĐIỀN ẢNH" ở data/guild_npcs.py).
# ---------------------------------------------------------------
def resolve_avatar_url(bot, npc_key: str) -> str | None:
    _ensure_root(bot)
    override = bot.npc_image_overrides.get(npc_key, {}).get("avatar")
    if override:
        return override
    npc = NPCS.get(npc_key)
    return (npc.get("avatar_url") or None) if npc else None


def _as_url_list(value) -> list[str]:
    """Chuẩn hoá 1 giá trị portrait thành list[str] — chấp nhận CẢ url đơn lẻ kiểu CŨ
    (str, tương thích ngược với data/guild_npcs.py chưa kịp đổi sang list) LẪN list url
    kiểu MỚI, bỏ qua chuỗi rỗng/None."""
    if not value:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, (list, tuple)):
        return [v for v in value if v]
    return []


def resolve_portrait_url(bot, npc_key: str, emotion: str) -> str | None:
    """Chọn NGẪU NHIÊN 1 url trong list override (nếu có ảnh) -> list trong data file ->
    rơi về neutral -> rơi về avatar -> None."""
    _ensure_root(bot)
    overrides = bot.npc_image_overrides.get(npc_key, {}).get("portraits", {})
    override_list = _as_url_list(overrides.get(emotion))
    if override_list:
        return random.choice(override_list)
    npc = NPCS.get(npc_key)
    if npc:
        data_list = _as_url_list(npc.get("portraits", {}).get(emotion))
        if data_list:
            return random.choice(data_list)
    if emotion != "neutral":
        return resolve_portrait_url(bot, npc_key, "neutral") or resolve_avatar_url(bot, npc_key)
    return resolve_avatar_url(bot, npc_key)


def set_avatar_override(bot, npc_key: str, url: str | None) -> None:
    _ensure_root(bot)
    entry = bot.npc_image_overrides.setdefault(npc_key, {"avatar": None, "portraits": {}})
    entry["avatar"] = url or None


def add_portrait_override(bot, npc_key: str, emotion: str, url: str) -> int:
    """THÊM 1 ảnh vào override của 1 biểu cảm (KHÔNG ghi đè các ảnh đã thêm trước đó) —
    trả về TỔNG số ảnh override hiện có cho biểu cảm đó sau khi thêm."""
    _ensure_root(bot)
    entry = bot.npc_image_overrides.setdefault(npc_key, {"avatar": None, "portraits": {}})
    lst = entry.setdefault("portraits", {}).setdefault(emotion, [])
    lst.append(url)
    return len(lst)


def remove_portrait_override(bot, npc_key: str, emotion: str, url: str) -> bool:
    """Gỡ ĐÚNG 1 url khỏi override của 1 biểu cảm (lỡ thêm nhầm qua add_portrait_override)
    — trả về True nếu tìm thấy và gỡ được, False nếu url đó không có trong override."""
    _ensure_root(bot)
    lst = bot.npc_image_overrides.get(npc_key, {}).get("portraits", {}).get(emotion)
    if not lst or url not in lst:
        return False
    lst.remove(url)
    return True


def clear_portrait_overrides(bot, npc_key: str, emotion: str) -> None:
    """Xoá TOÀN BỘ override (mọi ảnh đã thêm) của 1 biểu cảm — rơi về lại list ảnh gốc
    trong data/guild_npcs.py."""
    _ensure_root(bot)
    portraits = bot.npc_image_overrides.get(npc_key, {}).get("portraits", {})
    portraits.pop(emotion, None)


def image_fill_status(bot, npc_key: str) -> dict:
    """Đếm ảnh avatar/portraits (data file HOẶC override, ưu tiên override nếu biểu cảm
    đó có ít nhất 1 ảnh override) — dùng cho lệnh /npc_image_status giúp admin biết còn
    thiếu ảnh nào VÀ biểu cảm nào chỉ có đúng 1 ảnh (dễ lặp khi random)."""
    from data.guild_npcs import EMOTION_KEYS

    npc = NPCS.get(npc_key, {})
    has_avatar = bool(resolve_avatar_url(bot, npc_key))
    overrides = bot.npc_image_overrides.get(npc_key, {}).get("portraits", {})
    portrait_counts: dict[str, int] = {}
    for emotion in EMOTION_KEYS:
        override_list = _as_url_list(overrides.get(emotion))
        if override_list:
            portrait_counts[emotion] = len(override_list)
        else:
            portrait_counts[emotion] = len(_as_url_list(npc.get("portraits", {}).get(emotion)))
    filled_emotions = [e for e, n in portrait_counts.items() if n > 0]
    return {
        "has_avatar": has_avatar,
        "filled_emotions": filled_emotions,
        "missing_emotions": [e for e in EMOTION_KEYS if e not in filled_emotions],
        "portrait_counts": portrait_counts,
        "npc_name": npc.get("name", npc_key),
    }
