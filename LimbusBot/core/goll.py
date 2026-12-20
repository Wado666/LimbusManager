"""core/goll.py

Tiền tệ "Goll" (Gold/Vàng) — đơn vị tiền chung của lục địa Laphroaig trong lore
Shinja Zero (Phá Đảo Dị Giới Cùng Nữ Thần Không Tín Đồ), dùng RIÊNG cho hệ Hội Mạo
Hiểm Giả (core/guild_hall.py) — HOÀN TOÀN TÁCH BIỆT với ví Lunacy/Vé Quay
(core/economy.py, currency "idea"/"ticket") của hệ Gacha/Dungeon chính.

===================================================================
4 MỆNH GIÁ (chỉ để HIỂN THỊ/roleplay — lưu trữ THẬT là 1 số nguyên duy nhất, tính
bằng đơn vị nhỏ nhất "Đồng"):
===================================================================
    🟤 Đồng (Bronze/Copper)   = 1 Đồng      — vặt vãnh hằng ngày.
    ⚪ Bạc (Silver)           = 10 Đồng     — ăn uống/trang bị phổ thông.
    🟡 Vàng/Goll (Gold)       = 100 Đồng    — đơn vị tiêu chuẩn cho giao dịch lớn.
    ⚪✨ Bạch Kim (Platinum)   = 1000 Đồng   — quý tộc/thương hội/nhiệm vụ hạng cao.

`format_goll()` bên dưới tự quy đổi 1 số Đồng thô thành chuỗi "X Bạch Kim, Y Vàng, Z
Bạc, W Đồng" đẹp mắt — ví người chơi (bot.player_goll) CHỈ lưu đúng 1 số nguyên tổng
(đơn vị Đồng), KHÔNG lưu riêng từng mệnh giá, để cộng/trừ luôn chính xác tuyệt đối
(không có vấn đề "đổi tiền lẻ" giữa các mệnh giá).

===================================================================
⚖️ QUY ĐỔI SANG "cost" (tiền tệ bot UnbelievaBoat, quản lý bởi 1 bot KHÁC) —
QUYẾT ĐỊNH ĐÃ CHỐT: bot CHỈ hiển thị tỉ giá CỐ ĐỊNH, KHÔNG tự động cộng/trừ "cost"
thật (bot này không có quyền truy cập ví UnbelievaBoat) — người chơi tự nhắn Admin
(trung gian) để đổi tay. `cost_display_rate()`/`goll_to_cost_display()` bên dưới CHỈ
phục vụ mục đích tính TOÁN HIỂN THỊ tham khảo, không di chuyển bất kỳ số dư thật nào.
===================================================================

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py,
core/inventory.py. Dùng chung state `bot.player_goll` (dict[user_id, int]) +
`bot.goll_cost_rate` (float, số "cost" quy đổi được từ 1 Goll/Vàng — mặc định
GOLL_TO_COST_DEFAULT_RATE), cả 2 nạp/lưu qua core/storage.py.
"""

# --- Mệnh giá, quy đổi sang đơn vị nhỏ nhất "Đồng" ---
DENOM_DONG = 1
DENOM_BAC = 10
DENOM_VANG = 100        # 1 Vàng = 1 Goll, đơn vị chuẩn.
DENOM_BACH_KIM = 1000

DENOMINATIONS: list[tuple[str, int, str]] = [
    ("Bạch Kim", DENOM_BACH_KIM, "⚪✨"),
    ("Vàng (Goll)", DENOM_VANG, "🟡"),
    ("Bạc", DENOM_BAC, "⚪"),
    ("Đồng", DENOM_DONG, "🟤"),
]

# Tỉ giá HIỂN THỊ mặc định: 1 Vàng/Goll = bao nhiêu "cost" (UnbelievaBoat) — Admin
# chỉnh qua /goll_ty_gia_set, KHÔNG có "đúng/sai" tuyệt đối, chỉ là con số tham khảo
# quy đổi tay. Mặc định 1 Goll = 1 cost (1:1) cho tới khi Admin đặt lại theo giá trị
# kinh tế thật của server (xem ảnh Leaderboard UnbelievaBoat người dùng cung cấp).
GOLL_TO_COST_DEFAULT_RATE = 1.0


# =================================================================
# VÍ GOLL — dict[user_id, int] (đơn vị Đồng)
# =================================================================
def _wallet(bot) -> dict:
    if not hasattr(bot, "player_goll"):
        bot.player_goll = {}
    return bot.player_goll


def get_goll(bot, user_id: int) -> int:
    return _wallet(bot).get(user_id, 0)


def add_goll(bot, user_id: int, amount: int) -> int:
    """Cộng (hoặc trừ nếu `amount` âm) — kẹp SÀN ở 0, KHÔNG cho ví âm. Trả về số dư
    MỚI. Dùng cho MỌI thao tác cộng/trừ Goll (Admin cấp, bán vật phẩm tại Quầy Thu
    Mua...), KHÔNG có hàm `remove_goll` riêng — gọi `add_goll(bot, uid, -amount)`."""
    wallet = _wallet(bot)
    wallet[user_id] = max(0, wallet.get(user_id, 0) + amount)
    return wallet[user_id]


def can_afford(bot, user_id: int, amount: int) -> bool:
    return get_goll(bot, user_id) >= amount


def format_goll(amount: int) -> str:
    """Quy đổi `amount` Đồng thô -> chuỗi hiển thị theo 4 mệnh giá, VD
    '⚪✨1 Bạch Kim, 🟡3 Vàng, ⚪2 Bạc' (mệnh giá nào = 0 thì bỏ qua, trừ khi TOÀN BỘ
    đều = 0 -> hiện '🟤0 Đồng' cho không bị rỗng chuỗi)."""
    remaining = max(0, amount)
    parts = []
    for name, value, emoji in DENOMINATIONS:
        count, remaining = divmod(remaining, value)
        if count > 0:
            parts.append(f"{emoji}{count} {name}")
    return ", ".join(parts) if parts else "🟤0 Đồng"


# =================================================================
# TỈ GIÁ HIỂN THỊ — Goll <-> "cost" (UnbelievaBoat), KHÔNG di chuyển tiền thật.
# =================================================================
def get_cost_rate(bot) -> float:
    """Trả về tỉ giá hiện có, hoặc GOLL_TO_COST_DEFAULT_RATE nếu chưa Admin nào từng
    đặt. ⚠️ CỐ Ý kiểm tra `is None` thay vì chỉ dựa vào getattr(..., default) —
    core/storage.py khởi tạo bot.goll_cost_rate = None cho bot MỚI/chưa cấu hình (và
    save_state.json lưu lại đúng giá trị null đó), nên attribute LUÔN tồn tại thật,
    getattr() sẽ KHÔNG BAO GIỜ rơi vào nhánh default nếu chỉ dựa vào nó — phải tự kiểm
    tra None ở đây mới đúng ý storage.py (xem comment dòng gán bot.goll_cost_rate =
    None ở core/storage.py)."""
    rate = getattr(bot, "goll_cost_rate", None)
    return rate if rate is not None else GOLL_TO_COST_DEFAULT_RATE


def set_cost_rate(bot, rate: float) -> float:
    """[Admin] Đặt lại tỉ giá 1 Vàng/Goll = bao nhiêu cost — kẹp SÀN 0.01 (tránh Admin
    lỡ gõ 0/âm khiến quy đổi vô nghĩa/chia cho 0). Trả về tỉ giá MỚI đã kẹp."""
    bot.goll_cost_rate = max(0.01, rate)
    return bot.goll_cost_rate


def goll_to_cost_display(bot, amount_dong: int) -> float:
    """Số "cost" THAM KHẢO quy đổi được từ `amount_dong` Đồng, theo tỉ giá hiện tại
    (tính trên đơn vị Vàng/Goll = 100 Đồng, xem docstring đầu file). CHỈ là con số
    hiển thị — KHÔNG trừ Goll, KHÔNG cộng cost thật vào đâu cả."""
    goll_units = amount_dong / DENOM_VANG
    return round(goll_units * get_cost_rate(bot), 2)


def cost_rate_display(bot) -> str:
    rate = get_cost_rate(bot)
    return f"🟡1 Vàng (Goll) ≈ {rate:g} cost *(tỉ giá tham khảo, đổi tay qua Admin — bot không tự cộng/trừ cost thật)*"