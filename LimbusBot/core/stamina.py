"""core/stamina.py

Hệ "Thể Lực" (Stamina) — thanh số liệu RIÊNG dùng để thi triển Skill Vũ Khí
(data/weapon_skills.py + core/weapon_skills.py), mirror cơ chế tiêu hao/hồi phục theo
THỜI GIAN THẬT giống core/user_level.py (Mana) — NHƯNG có 2 điểm khác biệt CỐ Ý theo
đúng yêu cầu:

    1. ⚡ HỒI RẤT NHANH — đầy từ 0 LUÔN mất ĐÚNG STAMINA_FILL_MINUTES phút (mặc định 2
       phút) BẤT KỂ trần cao hay thấp (tốc độ hồi/phút tự tính lại theo trần hiện tại,
       xem stamina_regen_per_minute()) — nhanh hơn hẳn Mana (core/user_level.py::
       MANA_REGEN_PER_HOUR), KHÔNG phụ thuộc Đói/Khát (khác Mana — health_ratio của
       Mana bị giảm khi đói/khát, Stamina hồi ỔN ĐỊNH bất kể đang đói/khát hay không).
    2. 🍗 TIÊU STAMINA => HAO ĐÓI — MỖI lần dùng hết 1 khoản Stamina (spend_stamina()),
       hàm TỰ ĐỘNG trừ thêm 1 khoản NHỎ vào Thanh Đói (core/hunger.py) tương ứng, mô
       phỏng "vận động tốn sức thì đói bụng nhanh hơn" — KHÔNG đụng Thanh Khát.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py,
core/user_level.py, core/gacha.py. State lưu `bot.player_stamina` (dict[user_id,
{"stamina": float | None, "updated_at": epoch_giây | None}]), TÁCH RIÊNG HOÀN TOÀN với
bot.player_mana_state (Mana) — 2 thanh số liệu ĐỘC LẬP nhau dù cùng dùng cho combat.

===================================================================
🆕 BẢN CẬP NHẬT NÀY — TRẦN THỂ LỰC GIỜ SCALE THEO STR (core/user_level.py::
status_for_level()), KHÔNG CÒN CỐ ĐỊNH:
===================================================================
Trước đây module này CỐ Ý KHÔNG scale STAMINA_CAP theo Level user (mọi người trần 100
như nhau) — theo yêu cầu MỚI, trần giờ tăng theo ĐÚNG chỉ số STR (Sức Mạnh, suy ra từ
Level RIÊNG của user qua core/user_level.py::status_for_level(), CÙNG chỉ số hiển thị ở
Hồn Thư/core/soul_book.py) — và mỗi điểm STR KẾ TIẾP cộng thêm NHIỀU HƠN điểm trước đó
(tăng dần theo cấp số CỘNG trên chính mức tăng, không phải +X cố định/điểm như
mana_cap_for_level()/hardcore_hp_cap()) — xem stamina_cap_for_str() để biết công thức.

STR càng cao (build STR chuyên biệt, VD Chức Nghiệp "knight" có str_mult=1.5, xem
core/user_level.py::CLASS_STAT_MULTIPLIERS) càng "lời" thêm Thể Lực mỗi điểm — đúng
tinh thần thưởng cho người đầu tư STR để dùng Skill Vũ Khí (Thể Lực) thoải mái hơn hẳn.

STAMINA_CAP (hằng số cũ) GIỮ NGUYÊN giá trị 100 — giờ đóng vai trò SÀN, đúng bằng trần
ở mốc STR tham chiếu (STAMINA_STR_REFERENCE = STR_BASE của core/user_level.py, tức STR
ở Level 1, hệ số Chức Nghiệp trung tính) — nên hành vi ở Level 1/chưa có STR dư vẫn
GIỮ NGUYÊN Y HỆT bản cũ, chỉ khác biệt xuất hiện khi STR vượt mốc tham chiếu.

⚠️ CỐ Ý KHÔNG scale theo Level trực tiếp nữa (khác docstring bản cũ) — giờ scale theo
STR, và STR vốn ĐÃ suy ra từ Level (+ hệ số Chức Nghiệp) ở core/user_level.py, nên vẫn
gián tiếp tăng theo Level như trước, chỉ đi qua đúng 1 chỉ số trung gian (STR) thay vì
đọc thẳng Level, để nhất quán với ý nghĩa "STR quyết định Thể Lực" trong Hồn Thư.
"""
import time

# 🔻 Giờ là SÀN (trần ở ĐÚNG mốc STR tham chiếu STAMINA_STR_REFERENCE), KHÔNG còn là
# trần cố định cho mọi người — xem stamina_cap_for_str() bên dưới. GIỮ NGUYÊN tên/giá
# trị 100 để không phá bất kỳ chỗ nào khác lỡ import hằng số này (VD default
# `max_value` của render_bar() bên dưới).
STAMINA_CAP = 100.0

# = core/user_level.py::STR_BASE (STR ở Level 1, hệ số Chức Nghiệp trung tính 1.0) —
# mốc "0 điểm cộng thêm", để trần ở Level 1/chưa build STR riêng giữ NGUYÊN = 100 y hệt
# bản cũ. STR thấp hơn mốc này (không nên xảy ra với data hợp lệ) bị kẹp về 0 điểm cộng
# thêm ở stamina_cap_for_str(), KHÔNG trừ ngược trần xuống dưới STAMINA_CAP.
STAMINA_STR_REFERENCE = 8

# Điểm STR ĐẦU TIÊN vượt mốc tham chiếu cộng +2 trần Thể Lực...
STAMINA_PER_STR = 2.0
# ...và MỖI điểm STR kế tiếp lại cộng thêm bấy nhiêu vào CHÍNH mức tăng đó (tăng dần —
# điểm STR thứ 2 cộng 2.4, thứ 3 cộng 2.8, ...) — xem stamina_cap_for_str(). GIẢ ĐỊNH
# cân bằng, chỉnh 2 hằng số này nếu độ dốc chưa vừa ý.
STAMINA_PER_STR_GROWTH = 0.4

# ⏱️ Hồi ĐẦY từ 0 LUÔN mất ĐÚNG 2 phút — CỐ Ý KHÔNG phải 1 tốc độ/phút CỐ ĐỊNH (khác
# bản trước, khi STAMINA_CAP còn là trần cố định 100 cho mọi người thì 50/phút = 2
# phút là đúng, nhưng từ khi trần scale theo STR, giữ 50/phút cố định sẽ khiến người
# STR cao (trần lớn hơn hẳn 100) mất NHIỀU HƠN 2 phút mới đầy — SAI với yêu cầu "Level
# cao thì tốc độ hồi phải tương xứng, vẫn đúng 2 phút thì đầy"). Giờ tốc độ hồi/phút
# được TÍNH LẠI theo ĐÚNG trần hiện tại của từng người (xem stamina_regen_per_minute()
# bên dưới) — trần càng lớn thì hồi càng nhanh hơn theo TỈ LỆ THUẬN, để LUÔN mất đúng
# STAMINA_FILL_MINUTES phút dù trần là bao nhiêu.
STAMINA_FILL_MINUTES = 2.0

# Nhanh hơn hẳn Mana (core/user_level.py::MANA_REGEN_PER_HOUR=400 -> ~6.7/phút ở
# trạng thái khoẻ mạnh 100% Đói/Khát), bất kể trần Thể Lực là bao nhiêu.
def stamina_regen_per_minute(cap: int) -> float:
    """Tốc độ hồi Thể Lực/phút ứng với `cap` (trần hiện tại của 1 người, xem
    stamina_cap()) — LUÔN = cap / STAMINA_FILL_MINUTES, để đầy từ 0 tốn ĐÚNG
    STAMINA_FILL_MINUTES phút thật dù trần cao hay thấp (người STR cao trần lớn hơn
    thì hồi/phút cũng lớn hơn theo ĐÚNG tỉ lệ, không "hồi chậm hơn tương đối" như giữ
    nguyên 1 tốc độ cố định sẽ gây ra)."""
    return cap / STAMINA_FILL_MINUTES

# Trần số PHÚT THẬT được tính hồi trong 1 lần _apply_regen() — bot tắt/bảo trì dài
# ngày không cần "hồi bù" quá lâu vì Stamina vốn hồi cực nhanh, phút thứ 2 trở đi coi
# như đã đầy — giữ trần nhỏ (10 phút) là đủ an toàn, tránh tính toán vô nghĩa.
MAX_OFFLINE_REGEN_MINUTES = 10.0

# Mỗi lần spend_stamina() thành công, hao thêm vào Thanh Đói (core/hunger.py) theo tỉ
# lệ NHỎ so với `amount` vừa tiêu — xem docstring đầu file. Kẹp SÀN 0.3 để dù Skill rẻ
# nhất (stamina_cost thấp) vẫn có hao (rất nhỏ), không "miễn phí" hoàn toàn về mặt Đói.
STAMINA_TO_HUNGER_DRAIN_RATIO = 0.08
STAMINA_HUNGER_DRAIN_MIN = 0.3


# ---------------------------------------------------------------
# 💪 TRẦN THEO STR — thay cho hằng số STAMINA_CAP cố định trước đây.
# ---------------------------------------------------------------
def stamina_cap_for_str(str_value: int) -> int:
    """Trần Thể Lực suy ra từ ĐÚNG chỉ số STR — n điểm STR vượt mốc tham chiếu
    (n = str_value - STAMINA_STR_REFERENCE, kẹp SÀN 0 nếu STR thấp hơn mốc, không trừ
    ngược trần) cộng tổng:

        n * STAMINA_PER_STR + STAMINA_PER_STR_GROWTH * n * (n - 1) / 2

    (tổng 1 dãy cấp số CỘNG — điểm STR thứ i, i chạy 1..n, cộng đúng STAMINA_PER_STR +
    (i - 1) * STAMINA_PER_STR_GROWTH) — nghĩa là điểm STR CÀNG CAO thì điểm KẾ TIẾP
    càng cộng thêm NHIỀU Thể Lực hơn điểm trước đó, KHÔNG PHẢI +X cố định/điểm như
    kiểu tuyến tính của mana_cap_for_level()/economy.hardcore_hp_cap()."""
    n = max(0, str_value - STAMINA_STR_REFERENCE)
    bonus = n * STAMINA_PER_STR + STAMINA_PER_STR_GROWTH * n * (n - 1) / 2
    return round(STAMINA_CAP + bonus)


def stamina_cap(bot, user_id: int, class_key: str | None = None) -> int:
    """Trần Thể Lực THẬT của 1 người — tra STR hiện tại qua core/user_level.py::
    status_for_level(level, class_key) (STR suy ra từ Level RIÊNG của user, cộng thêm
    hệ số Chức Nghiệp nếu `class_key` được truyền, VD "knight" có str_mult=1.5, xem
    core/user_level.py::CLASS_STAT_MULTIPLIERS), rồi quy đổi qua stamina_cap_for_str().

    `class_key` TUỲ CHỌN (mặc định None = hệ số Chức Nghiệp trung tính 1.0) — nơi gọi
    (Cog) tự truyền vào nếu đã tra được Chức Nghiệp của người chơi (cùng cách
    core/soul_book.py::build_soul_book_data() nhận `stat_class`), KHÔNG bắt buộc —
    mọi lệnh gọi get_stamina()/spend_stamina()/... cũ (chưa truyền class_key) vẫn chạy
    đúng, chỉ không cộng thêm hệ số Chức Nghiệp vào STR dùng để tính trần."""
    from core import user_level  # import trễ — tránh phụ thuộc vòng không cần thiết
                                  # (user_level.py không cần biết gì về stamina.py).
    level = user_level.get_level(bot, user_id)
    str_value = user_level.status_for_level(level, class_key=class_key)["str"]
    return stamina_cap_for_str(str_value)


# ---------------------------------------------------------------
# STATE THÔ — dict[user_id, {"stamina": float | None, "updated_at": epoch_giây | None}]
# `stamina`/`updated_at` = None nghĩa là "chưa từng đọc lần nào" -> _apply_regen() tự
# khởi tạo ĐẦY theo ĐÚNG trần hiện tại (theo STR) ngay lần đọc đầu tiên, giống cách
# core/user_level.py::_apply_mana_regen() xử lý state["mana"] is None.
# ---------------------------------------------------------------
def _get_raw(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_stamina"):
        bot.player_stamina = {}
    if user_id not in bot.player_stamina:
        bot.player_stamina[user_id] = {"stamina": None, "updated_at": None}
    return bot.player_stamina[user_id]


def _apply_regen(state: dict, cap: int) -> None:
    """Hồi Stamina THEO ĐÚNG số phút thật đã trôi qua kể từ `updated_at` gần nhất —
    idempotent, an toàn gọi lặp lại nhiều lần liên tiếp. Luôn kẹp lại theo `cap` MỚI
    NHẤT (trần có thể đổi giữa 2 lần đọc nếu STR người chơi vừa tăng/giảm — VD lên
    Level hoặc đổi Chức Nghiệp), giống cách core/user_level.py::_apply_mana_regen()
    kẹp theo mana_cap_for_level() mới mỗi lần gọi."""
    now = time.time()
    if state.get("stamina") is None:
        state["stamina"] = float(cap)
        state["updated_at"] = now
        return

    elapsed_minutes = max(0.0, (now - state.get("updated_at", now)) / 60.0)
    elapsed_minutes = min(elapsed_minutes, MAX_OFFLINE_REGEN_MINUTES)
    if elapsed_minutes > 0:
        # Tốc độ hồi/phút tính lại theo ĐÚNG `cap` HIỆN TẠI (không phải hằng số cố
        # định) — xem stamina_regen_per_minute(): trần càng lớn hồi càng nhanh theo
        # tỉ lệ thuận, để LUÔN mất đúng STAMINA_FILL_MINUTES phút cho 1 lần đầy từ 0,
        # bất kể người chơi Level/STR bao nhiêu.
        state["stamina"] = state["stamina"] + elapsed_minutes * stamina_regen_per_minute(cap)
    state["stamina"] = min(cap, state["stamina"])  # kẹp nếu trần MỚI thấp hơn giá trị đang giữ.
    state["updated_at"] = now


def get_stamina(bot, user_id: int, class_key: str | None = None) -> tuple[int, int]:
    """Trả về (stamina_hiện_tại, trần) — trần giờ ĐỘNG theo STR (xem stamina_cap()),
    đã tự hồi theo thời gian thật, làm tròn số nguyên để hiển thị. `class_key` tuỳ
    chọn — xem docstring stamina_cap()."""
    state = _get_raw(bot, user_id)
    cap = stamina_cap(bot, user_id, class_key=class_key)
    _apply_regen(state, cap)
    return round(state["stamina"]), cap


def has_enough_stamina(bot, user_id: int, amount: float, class_key: str | None = None) -> bool:
    current, _cap = get_stamina(bot, user_id, class_key=class_key)
    return current >= amount


def spend_stamina(bot, user_id: int, amount: float, class_key: str | None = None) -> tuple[bool, int]:
    """Trừ `amount` Stamina NẾU đủ — tự hồi theo giờ thật TRƯỚC khi kiểm tra/trừ (trần
    tính theo STR hiện tại, xem stamina_cap()). Nếu đủ, TỰ ĐỘNG hao thêm 1 khoản nhỏ
    vào Thanh Đói (core/hunger.py, xem STAMINA_TO_HUNGER_DRAIN_RATIO). Trả về (True,
    stamina_còn_lại) nếu trừ thành công, (False, stamina_hiện_tại) nếu KHÔNG đủ
    (KHÔNG trừ gì, KHÔNG hao Đói). `class_key` tuỳ chọn — xem docstring stamina_cap()."""
    state = _get_raw(bot, user_id)
    cap = stamina_cap(bot, user_id, class_key=class_key)
    _apply_regen(state, cap)
    if state["stamina"] < amount:
        return False, round(state["stamina"])

    state["stamina"] -= amount
    state["updated_at"] = time.time()

    hunger_drain = max(STAMINA_HUNGER_DRAIN_MIN, amount * STAMINA_TO_HUNGER_DRAIN_RATIO)
    from core import hunger
    hunger.add_hunger(bot, user_id, -hunger_drain)

    return True, round(state["stamina"])


def admin_add_stamina(bot, user_id: int, amount: float, class_key: str | None = None) -> tuple[int, int]:
    """[Admin/tiện ích] Cộng thẳng Stamina, kẹp trần (theo STR hiện tại) — KHÔNG hao
    Đói (khác spend_stamina(), vì đây không phải "tiêu dùng" mà là "cấp/bù thủ công").
    Trả về (stamina_mới, trần). `class_key` tuỳ chọn — xem docstring stamina_cap()."""
    state = _get_raw(bot, user_id)
    cap = stamina_cap(bot, user_id, class_key=class_key)
    _apply_regen(state, cap)
    state["stamina"] = max(0.0, min(cap, state["stamina"] + amount))
    return round(state["stamina"]), cap


def fill_stamina(bot, user_id: int, class_key: str | None = None) -> tuple[int, int]:
    """[Admin/tiện ích] Đưa thẳng Stamina về ĐẦY ngay lập tức (theo ĐÚNG trần STR hiện
    tại). `class_key` tuỳ chọn — xem docstring stamina_cap()."""
    cap = stamina_cap(bot, user_id, class_key=class_key)
    state = _get_raw(bot, user_id)
    state["stamina"] = float(cap)
    state["updated_at"] = time.time()
    return round(state["stamina"]), cap


# ---------------------------------------------------------------
# HIỂN THỊ — thanh bar dạng emoji-block, cùng phong cách core/hunger.py::render_bar().
# ---------------------------------------------------------------
BAR_LENGTH = 10


def render_bar(value: int, max_value: float = STAMINA_CAP, length: int = BAR_LENGTH) -> str:
    if max_value <= 0:
        return "⬛" * length + " `0%`"
    ratio = max(0.0, min(1.0, value / max_value))
    filled = round(ratio * length)
    if value <= 0:
        filled = 0
    bar = "🟦" * filled + "⬛" * (length - filled)
    return f"{bar} `{round(ratio * 100)}%`"


def stamina_status_line(bot, user_id: int, class_key: str | None = None) -> str:
    current, cap = get_stamina(bot, user_id, class_key=class_key)
    return f"⚡ **Thể Lực:** {render_bar(current, cap)} ({current}/{cap})"