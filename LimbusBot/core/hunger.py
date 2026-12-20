"""core/hunger.py

Hệ "Thanh Đói" (Hunger) & "Thanh Khát" (Thirst) — mô phỏng nhu cầu ăn uống NHƯ NGOÀI
ĐỜI THỰC: cả 2 thanh (0-100) tự TRỪ DẦN theo THỜI GIAN THẬT trôi qua, KHÔNG cần bất kỳ
lệnh/hành động nào tác động — giống hệt cách core/economy.py::_get_weekly_dungeon_state()
tự phát hiện "đã sang tuần ISO mới" mỗi lần đọc, module này tự tính "đã trôi qua bao
nhiêu GIỜ THẬT" mỗi lần đọc/ghi (KHÔNG cần task loop định kỳ riêng để tick — an toàn kể
cả khi bot tắt/restart nhiều ngày, lần đọc đầu tiên sau khi bật lại sẽ tự trừ đúng phần
thời gian đã trôi qua, không "khựng" lại như task loop bị gián đoạn).

⚖️ Tốc độ trừ ĐÚNG tinh thần đời thực: Khát cạn NHANH HƠN Đói nhiều (người thường có thể
nhịn ăn được vài tuần nhưng chỉ nhịn uống được vài ngày) — xem HUNGER_DECAY_PER_HOUR /
THIRST_DECAY_PER_HOUR bên dưới.

🍽️ Nguồn hồi 2 thanh này:
    1. Admin dùng lệnh thủ công (`!hunger_add`, `!thirst_add`...) — xem cogs/tavern.py.
    2. Chủ quán (role riêng theo từng quán, config.SHOP_OWNER_ROLE_IDS) dùng `!give` để
       "tặng" món ăn/nước uống trong data/shops.py — họ thu tiền qua bot tiền tệ KHÁC
       (UnbelievaBoat, xem config.py::EMOJI_COST) nên lệnh `!give` ở đây KHÔNG đụng gì
       tới ví Lunacy/Vé Quay của core/economy.py, chỉ cộng thẳng Đói/Khát.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/economy.py,
core/gacha.py, core/lcorp_ranks.py. Dùng chung state `bot.player_hunger_thirst` (dict
{user_id: {"hunger": float, "thirst": float, "updated_at": epoch_giây}}), được nạp/lưu
sẵn ở core/storage.py — các Cog KHÔNG cần tự quản lý vòng đời, chỉ cần gọi hàm ở đây.

Cố Ý KHÔNG gắn phạt trực tiếp (mất máu/mất Sinh Mệnh Tuần...) khi Đói/Khát chạm đáy —
module này chỉ lo đúng phần "thanh số liệu + tự trừ theo giờ thật", tránh đụng chạm cân
bằng combat/Hardcore HP đã có sẵn. Muốn gắn hiệu ứng (VD giảm hồi Tinh Thần khi đói lả)
thì hook thêm ở core/dungeon_battle.py sau, KHÔNG cần sửa gì ở module này — get_state()
đã trả sẵn đúng % hiện tại để nơi khác tự quyết định làm gì với nó.
"""
import time

HUNGER_MAX = 100.0
THIRST_MAX = 100.0

# Tốc độ tự trừ mỗi 1 GIỜ THẬT trôi qua (không phụ thuộc bot online/offline, xem
# docstring đầu file — tính lại đúng theo epoch time mỗi lần đọc, không "trôi" theo
# nhịp task loop). Đói: 100 -> 0 mất ~50 giờ (~2 ngày). Khát: 100 -> 0 mất ~25 giờ
# (~1 ngày) — Khát LUÔN cạn nhanh gấp đôi Đói, đúng tỉ lệ đời thực.
HUNGER_DECAY_PER_HOUR = 2.0
THIRST_DECAY_PER_HOUR = 4.0

# Trần số GIỜ THẬT được tính hao mòn trong 1 lần _apply_decay() — nếu bot tắt/bảo trì
# dài ngày, phần thời gian offline VƯỢT mốc này được "tha", KHÔNG cộng dồn thêm hao mòn.
# Tránh cảnh bot tắt 1 tuần thì mọi người mở app lên thấy cả 2 thanh cạn sạch về 0 dù
# chẳng ai làm gì sai. Chỉnh số này nếu muốn khắt khe hơn (VD 12) hoặc dễ thở hơn (VD 48)
# — không ảnh hưởng tốc độ trừ/giờ ở trên, chỉ giới hạn TỔNG số giờ tối đa/1 lần đọc.
MAX_OFFLINE_DECAY_HOURS = 24.0

# Ngưỡng hiển thị cảnh báo (chỉ dùng để build embed/status text, KHÔNG ảnh hưởng số
# liệu thật) — dưới WARN là "đang đói/khát", dưới CRITICAL là "sắp lả/sắp kiệt sức".
WARN_THRESHOLD = 40
CRITICAL_THRESHOLD = 15


# ---------------------------------------------------------------
# ⚔️ Hao mòn THÊM khi CHIẾN ĐẤU — cộng dồn lên trên phần tự trừ theo giờ thật ở trên
# (KHÔNG thay thế _apply_decay(), chỉ CỘNG THÊM đúng lúc có 1 hành động tốn xúc xắc
# thật sự trong trận: attack/skill/clash/ego — KHÔNG tính block/evade/awaken thuần
# phòng thủ, xem "acted_player_ids" ở core/battle.py::resolve_turn()/
# core/dungeon_battle.py::resolve_turn()).
#
# 4 mức, thấp -> cao, ứng với 4 dạng trận cogs/combat.py phân biệt được qua
# game.world_corrosion_mode (PvP) / game.is_apoc_encounter (PvE):
#   - PVP thường (`/fight`, KHÔNG có Ăn Mòn tham chiến)      -> mức thấp nhất.
#   - Dungeon thường (`/dungeon`)                              -> hơn PvP (trận dài
#     hơi, nhiều quái, HP quái x5.6 kéo dài số lượt đánh).
#   - World Corrosion Battle (đánh "id tràn"/Ăn Mòn ngoài đời) -> NGANG Dungeon (cũng
#     là dạng chiến đấu kéo dài, căng thẳng hơn PvP thường).
#   - Đợt Tràn Ô Nhiễm / Boss (`/apoc_engage`, is_apoc_encounter=True) -> GẤP ĐÔI
#     Dungeon (áp lực sinh tồn cao nhất, thoát ra thật ngoài kênh).
#
# ⚠️ CỐ Ý giữ mức trừ/lượt NHỎ (0.3-1.6) — 1 trận Dungeon/Apoc thường kéo dài hàng
# chục lượt, nếu trừ quá tay 1 trận dài SẼ ăn hết sạch (thậm chí âm giả định) thanh
# Đói/Khát dù đang đầy, khiến người chơi "chết đói giữa trận" phi lý. Mức hiện tại
# (Dungeon dài ĐIỂN HÌNH ~15-20 lượt) chỉ tốn thêm ~10-25% thanh mỗi trận — ĐỦ để
# đánh nhau khiến Đói/Khát cạn nhanh hơn rõ rệt so với đứng yên, nhưng KHÔNG BAO GIỜ
# tự nó đủ để 1 trận đơn lẻ kéo ai đó từ ĐẦY xuống 0 — sàn 0 ở add_hunger()/
# add_thirst() vẫn kẹp an toàn nếu lỡ ai đó đã đói/khát sẵn từ trước khi vào trận.
# ---------------------------------------------------------------
COMBAT_HUNGER_DRAIN = {
    "pvp": 0.3,
    "dungeon": 0.5,
    "world_corrosion": 0.5,   # ngang Dungeon — xem giải thích ở trên.
    "apoc": 1.0,              # gấp đôi Dungeon.
}
COMBAT_THIRST_DRAIN = {
    "pvp": 0.5,
    "dungeon": 0.8,
    "world_corrosion": 0.8,
    "apoc": 1.6,
}


def apply_combat_drain(bot, user_id: int, category: str) -> tuple[int, int]:
    """Cộng thêm hao mòn Đói/Khát cho 1 hành động tấn công VỪA thực hiện xong trong 1
    lượt combat thật (attack/skill/clash/ego) — gọi 1 LẦN cho MỖI uid nằm trong
    outcome["acted_player_ids"] (core/battle.py / core/dungeon_battle.py::resolve_turn())
    ngay sau mỗi lần cogs/combat.py gọi game.resolve_turn() thành công.

    `category` — 1 trong 4 key của COMBAT_HUNGER_DRAIN/COMBAT_THIRST_DRAIN
    ("pvp" | "dungeon" | "world_corrosion" | "apoc"); category lạ/không nhận diện được
    sẽ CỐ Ý không trừ gì thêm (fallback 0.0) thay vì raise lỗi, để không lỡ làm crash
    `/result` nếu sau này có thêm 1 loại trận mới chưa kịp khai báo mức hao mòn riêng.

    Đây là hao mòn CỘNG THÊM — vẫn tự động cộng dồn lên phần trừ-theo-giờ-thật của
    add_hunger()/add_thirst() (2 hàm này TỰ gọi _apply_decay() trước khi cộng/trừ), nên
    hàm này chỉ cần gọi thẳng add_hunger(..., -giá_trị) / add_thirst(..., -giá_trị),
    KHÔNG cần tự lo phần decay theo giờ.

    Trả về (hunger_mới, thirst_mới) sau khi trừ, đã kẹp sàn 0 (xem add_hunger()/
    add_thirst())."""
    hunger_cost = COMBAT_HUNGER_DRAIN.get(category, 0.0)
    thirst_cost = COMBAT_THIRST_DRAIN.get(category, 0.0)
    new_hunger = add_hunger(bot, user_id, -hunger_cost) if hunger_cost else get_state(bot, user_id)[0]
    new_thirst = add_thirst(bot, user_id, -thirst_cost) if thirst_cost else get_state(bot, user_id)[1]
    return new_hunger, new_thirst


# ---------------------------------------------------------------
# 🗡️ Hao mòn khi LUYỆN KIẾM (Con Đường Kiếm Sĩ, core/sword_path.py) — trừ 1 LẦN cho mỗi
# buổi luyện thành công (nút Kiếm Đạo / `/lenh`). Khoá = cách luyện: "self" (tự luyện,
# chưa chọn thầy) hoặc plan["mode"] của giáo án (he_thong/ban_nang/thuc_chien).
# Thực chiến tốn sức nhất (giao đấu, sửa lỗi tại chỗ), bài bản ngồi giảng nhẹ hơn.
# Mức cao hơn 1 lượt combat (0.3-1.6) vì 1 buổi luyện = cả buổi, nhưng vẫn nhỏ so với
# 50 giờ / 25 giờ cạn hết — ai luyện liên tục mới thấy thanh tụt rõ.
# ---------------------------------------------------------------
TRAIN_HUNGER_DRAIN = {"self": 2.0, "he_thong": 2.0, "ban_nang": 2.5, "thuc_chien": 3.0}
TRAIN_THIRST_DRAIN = {"self": 3.0, "he_thong": 3.0, "ban_nang": 3.5, "thuc_chien": 4.5}


def apply_training_drain(bot, user_id: int, mode: str | None = None) -> tuple[int, int]:
    """Trừ Đói/Khát cho 1 buổi luyện kiếm. `mode` None hoặc lạ -> dùng mức "self".
    Trả về (hunger_mới, thirst_mới), đã kẹp sàn 0 như add_hunger()/add_thirst()."""
    key = mode if mode in TRAIN_HUNGER_DRAIN else "self"
    return (
        add_hunger(bot, user_id, -TRAIN_HUNGER_DRAIN[key]),
        add_thirst(bot, user_id, -TRAIN_THIRST_DRAIN[key]),
    )


# ---------------------------------------------------------------
# STATE THÔ — dict[user_id, {"hunger", "thirst", "updated_at"}]
# ---------------------------------------------------------------
def _get_raw(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_hunger_thirst"):
        bot.player_hunger_thirst = {}
    if user_id not in bot.player_hunger_thirst:
        # Người chơi MỚI (chưa từng có state) -> khởi tạo ĐẦY cả 2 thanh, coi như
        # "vừa mới bắt đầu", KHÔNG bắt họ đói/khát oan ngay từ lần đầu xuất hiện.
        bot.player_hunger_thirst[user_id] = {
            "hunger": HUNGER_MAX,
            "thirst": THIRST_MAX,
            "updated_at": time.time(),
        }
    return bot.player_hunger_thirst[user_id]


def _apply_decay(state: dict) -> None:
    """Trừ Đói/Khát THEO ĐÚNG số giờ thật đã trôi qua kể từ `updated_at` gần nhất, rồi
    cập nhật `updated_at` = ngay bây giờ. Kẹp sàn ở 0, KHÔNG cho âm. An toàn để gọi lặp
    lại nhiều lần liên tiếp (idempotent) — gọi lần 2 ngay sau lần 1 sẽ trừ thêm ~0."""
    now = time.time()
    elapsed_hours = max(0.0, (now - state.get("updated_at", now)) / 3600.0)
    elapsed_hours = min(elapsed_hours, MAX_OFFLINE_DECAY_HOURS)
    if elapsed_hours > 0:
        state["hunger"] = max(0.0, state.get("hunger", HUNGER_MAX) - elapsed_hours * HUNGER_DECAY_PER_HOUR)
        state["thirst"] = max(0.0, state.get("thirst", THIRST_MAX) - elapsed_hours * THIRST_DECAY_PER_HOUR)
    state["updated_at"] = now


def get_state(bot, user_id: int) -> tuple[int, int]:
    """Trả về (hunger, thirst) hiện tại (đã tự trừ theo thời gian thật, làm tròn số
    nguyên để hiển thị) — gọi hàm này ở BẤT KỲ đâu cần đọc số liệu mới nhất."""
    state = _get_raw(bot, user_id)
    _apply_decay(state)
    return round(state["hunger"]), round(state["thirst"])


def add_hunger(bot, user_id: int, amount: float) -> int:
    """Cộng thêm Đói (dùng khi ăn món/được Admin cộng) — tự trừ hao theo thời gian
    thật TRƯỚC khi cộng, kẹp trần HUNGER_MAX. Trả về Đói MỚI (đã làm tròn)."""
    state = _get_raw(bot, user_id)
    _apply_decay(state)
    state["hunger"] = max(0.0, min(HUNGER_MAX, state["hunger"] + amount))
    return round(state["hunger"])


def add_thirst(bot, user_id: int, amount: float) -> int:
    """Tương tự add_hunger() nhưng cho Khát, kẹp trần THIRST_MAX."""
    state = _get_raw(bot, user_id)
    _apply_decay(state)
    state["thirst"] = max(0.0, min(THIRST_MAX, state["thirst"] + amount))
    return round(state["thirst"])


def set_hunger(bot, user_id: int, value: float) -> int:
    """[ADMIN] Đặt THẲNG Đói về đúng `value` (kẹp 0-HUNGER_MAX), KHÔNG cộng dồn — dùng
    cho `!hunger_set`. `updated_at` cũng được đặt lại về ngay bây giờ, nên lần đọc kế
    tiếp sẽ tự trừ hao tiếp từ ĐÚNG giá trị vừa đặt, không bị "truy thu" hao mòn cũ."""
    state = _get_raw(bot, user_id)
    state["hunger"] = max(0.0, min(HUNGER_MAX, value))
    state["updated_at"] = time.time()
    return round(state["hunger"])


def set_thirst(bot, user_id: int, value: float) -> int:
    """[ADMIN] Tương tự set_hunger() nhưng cho Khát — dùng cho `!thirst_set`."""
    state = _get_raw(bot, user_id)
    state["thirst"] = max(0.0, min(THIRST_MAX, value))
    state["updated_at"] = time.time()
    return round(state["thirst"])


def fill_both(bot, user_id: int) -> tuple[int, int]:
    """[ADMIN] Đưa THẲNG cả 2 thanh về ĐẦY ngay lập tức — dùng cho `!hunger_thirst_fill`
    (tiện hơn phải gọi set_hunger + set_thirst 2 lần với đúng giá trị Max)."""
    state = _get_raw(bot, user_id)
    state["hunger"] = HUNGER_MAX
    state["thirst"] = THIRST_MAX
    state["updated_at"] = time.time()
    return round(state["hunger"]), round(state["thirst"])


# ---------------------------------------------------------------
# HIỂN THỊ — thanh bar dạng emoji-block + nhãn trạng thái, dùng ở cogs/tavern.py khi
# build embed. Viết RIÊNG (không tái dùng core/ui_helpers.py::hp_bar) để module này giữ
# ĐÚNG quy ước "pure Python, chỉ import time" — tránh kéo thêm core.coin_types/
# core.damage_types (dependency của ui_helpers.py) vào 1 module vốn không liên quan gì
# tới combat.
# ---------------------------------------------------------------
BAR_LENGTH = 10


def render_bar(value: int, max_value: float = 100.0, length: int = BAR_LENGTH) -> str:
    """VD: 🟩🟩🟩🟩🟩🟩🟩⬛⬛⬛ `68%` — cùng phong cách core/ui_helpers.py::hp_bar()."""
    if max_value <= 0:
        return "⬛" * length + " `0%`"
    ratio = max(0.0, min(1.0, value / max_value))
    filled = round(ratio * length)
    if value <= 0:
        block = "⬛"
        filled = 0
    elif ratio > 0.5:
        block = "🟩"
    elif ratio > CRITICAL_THRESHOLD / 100:
        block = "🟨"
    else:
        block = "🟥"
    bar = block * filled + "⬛" * (length - filled)
    return f"{bar} `{round(ratio * 100)}%`"


def hunger_label(value: int) -> str:
    if value <= 0:
        return "💀 Đói lả — kiệt sức vì không ăn gì"
    if value <= CRITICAL_THRESHOLD:
        return "😣 Rất đói — cần ăn ngay"
    if value <= WARN_THRESHOLD:
        return "😐 Hơi đói"
    return "😋 No đủ"


def thirst_label(value: int) -> str:
    if value <= 0:
        return "💀 Khát khô — kiệt sức vì mất nước"
    if value <= CRITICAL_THRESHOLD:
        return "🥵 Rất khát — cần uống ngay"
    if value <= WARN_THRESHOLD:
        return "😐 Hơi khát"
    return "💧 Đủ nước"


def status_lines(bot, user_id: int) -> tuple[str, str, bool]:
    """Trả về (dòng_hiển_thị_Đói, dòng_hiển_thị_Khát, có_cảnh_báo: bool) — `có_cảnh_báo`
    True nếu ÍT NHẤT 1 trong 2 thanh đã <= WARN_THRESHOLD, để Cog tự quyết định đổi màu
    embed/thêm dòng nhắc nhở."""
    hunger, thirst = get_state(bot, user_id)
    hunger_line = f"🍗 **Đói:** {render_bar(hunger)} — {hunger_label(hunger)}"
    thirst_line = f"💧 **Khát:** {render_bar(thirst)} — {thirst_label(thirst)}"
    warn = hunger <= WARN_THRESHOLD or thirst <= WARN_THRESHOLD
    return hunger_line, thirst_line, warn