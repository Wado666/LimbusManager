"""core/economy.py

Logic kinh tế thuần Python (KHÔNG import discord): ví tiền tệ (Idea/Vé Quay) và
ví Mảnh Vỡ THEO SINNER (không theo từng id/costume riêng lẻ — xem data/sinners.py
để biết id nào thuộc Sinner nào, VD "ardor blossom" và "heishou pack mao branch adept - faust" cùng
dồn Mảnh Vỡ vào chung 1 ví "faust").

Bảng quy đổi Mảnh Vỡ khi roll TRÙNG 1 Sinner đã sở hữu — khớp đúng bảng quy đổi
gốc Limbus Company (đã BỎ tier E.G.O x50 theo yêu cầu, chỉ còn 3 tier tương ứng
1-sao/2-sao/3-sao trong "Mảnh Bản Ngã"):
    Gold   (⭐⭐⭐ 3-sao, đã sở hữu chính id đó rồi -> quy đổi thay vì mở khoá lại) -> +50
    Purple (🟣🟣 2-sao, luôn quy đổi thẳng ngay, không có khái niệm "mở khoá")     -> +15
    Common (⚪ 1-sao, không trúng id nào nhưng vẫn quy đổi Mảnh Vỡ cho 1 Sinner
             ngẫu nhiên trong pool `off_rate` của banner)                          -> +3

Dùng chung state trên bot (bot.player_currency, bot.player_shards) — được
nạp/lưu sẵn ở core/storage.py, các Cog KHÔNG cần tự quản lý vòng đời riêng,
chỉ cần gọi các hàm ở đây.

Mục THƯỞNG DUNGEON (thêm cho Faust System — Vé Quay & Lunacy từ Dungeon):
    - Vượt qua 1 Tầng (bất kỳ, kể cả Tầng thường) -> +250 Lunacy / lượt / người,
      tối đa 3 lượt MỖI TUẦN cho MỖI người chơi (xem grant_weekly_floor_clear_reward()).
    - Hạ gục Boss Dungeon (Tầng chia hết cho 5) -> +3-5 Vé Quay ngẫu nhiên cho
      MỖI thành viên trong tổ đội (xem roll_boss_ticket_reward()).
"""
import datetime
import random
import time

from core.gacha import MAX_SHARD_PER_SINNER
from core import user_level
from core.corrosion_cult import is_locked_by_corrosion
from data.sinners import get_sinner_for_identity

# Số Mảnh Vỡ nhận được theo độ hiếm — khớp đúng bảng gốc Limbus Company
# (E.G.O x50 đã bị bỏ, chỉ còn 3-sao/2-sao/1-sao).
SHARD_VALUE = {
    "gold": 50,     # 3-sao
    "purple": 15,   # 2-sao
    "common": 3,    # 1-sao
}

# 1 Mảnh Vỡ (bất kỳ Sinner nào) quy đổi được đúng 10 Lunacy — dùng cho /shard_exchange.
LUNACY_PER_SHARD = 10

# ---------------------------------------------------------------
# THƯỞNG DUNGEON: Vượt Tầng (Lunacy, có trần theo tuần) & Hạ Boss (Vé Quay)
# ---------------------------------------------------------------
WEEKLY_FLOOR_CLEAR_REWARD = 250   # Lunacy / lượt vượt Tầng
WEEKLY_FLOOR_CLEAR_MAX = 3        # Tối đa số lượt được thưởng MỖI TUẦN / người
BOSS_TICKET_MIN = 3               # Vé Quay tối thiểu khi hạ Boss Dungeon
BOSS_TICKET_MAX = 5               # Vé Quay tối đa khi hạ Boss Dungeon

# ---------------------------------------------------------------
# HARDCORE MODE — "Sinh Mệnh Tuần" (ý tưởng từ cộng đồng: "chơi nếu id của bạn
# chết thì HP của bạn sẽ bị trừ -> không thể tham gia Dungeon hay roleplay
# trong thời gian nhất định" — kiểu "-1 aura farming, +10 hardcore").
#
# Cơ chế: MỖI người chơi có 1 lượng Sinh Mệnh Tuần CỐ ĐỊNH (HARDCORE_MAX_HP),
# HOÀN TOÀN TÁCH BIỆT khỏi HP trong trận đấu — chỉ reset khi sang tuần ISO mới
# (dùng chung _get_weekly_dungeon_state() với thưởng Vượt Tầng, không cần task
# định kỳ riêng). Mỗi khi Id của bạn TỬ TRẬN (HP <= 0) trong Dungeon, trừ
# HARDCORE_LOSS_PER_DEATH điểm. Cạn về 0 -> bị khoá gần như TOÀN BỘ lệnh của
# bot (trừ vài lệnh xem trạng thái/thoát trận) cho tới khi sang tuần sau:
#   - cogs/dungeon.py::dungeon()        -> chặn JOIN trận Dungeon mới.
#   - main.py::global_hardcore_lock()   -> global check chặn MỌI lệnh khác
#     (kể cả Gacha "cày waifu", PvP...) trừ danh sách HARDCORE_EXEMPT_COMMANDS.
#   - cogs/dungeon.py::hardcore_hp()    -> lệnh /hardcore_hp để tự xem trạng thái.
# Chỉ áp dụng cho tử trận trong DUNGEON (PvE) — thua PvP (/fight) KHÔNG trừ,
# vì PvP vốn đã có rủi ro/luật riêng (đầu hàng, thách đấu lại được ngay).
#
# ⚠️ TỪ BẢN CẬP NHẬT NÀY: is_hardcore_locked() (dùng ở main.py::global_hardcore_lock)
# là cờ khoá TỔNG HỢP của 2 LÝ DO ĐỘC LẬP với nhau, xử lý khác nhau ở main.py:
#   1. is_hardcore_hp_locked() — cạn Sinh Mệnh Tuần (logic gốc phía trên) -> khoá
#      TUYỆT ĐỐI, không có lệnh combat nào được miễn trừ thêm.
#   2. is_corrosion_locked()   — đang Chế Độ Ăn Mòn, CHƯA đạt đủ KPI lây nhiễm hôm nay/
#      chưa trong giai đoạn unlock 7 ngày (xem core/corrosion_cult.py) -> khoá phần lớn
#      lệnh NHƯNG main.py TỰ miễn trừ riêng nhóm lệnh combat (attack/skill/block...) để
#      họ tự vệ được trong trận World PvP (xem main.py::CORROSION_COMBAT_EXEMPT_COMMANDS)
#      — 2 người CÙNG bị khoá nhưng gõ `/attack` sẽ ra kết quả KHÁC NHAU tuỳ lý do khoá.
# ---------------------------------------------------------------
HARDCORE_MAX_HP = 100          # SÀN Cấp 1 (Level 1) — KHÔNG còn là trần cố định, xem
                                # hardcore_hp_cap() bên dưới. Giữ NGUYÊN tên/giá trị cũ
                                # để không phá core/clinic.py (đang import thẳng hằng số
                                # này làm HEALTHY_MIN_HP).
HARDCORE_HP_PER_LEVEL = 25      # GIẢ ĐỊNH cân bằng — +25 trần Sinh Mệnh Tuần mỗi Level (ban đầu là 5).
                                # Ràng buộc thiết kế: 5 < giá trị này < mức tăng Thể Lực mỗi Level
                                # (kiểm tra lại core/user_level.py nếu Thể Lực tăng <= 25/Level).
                                # USER (core/user_level.py::get_level(), Level RIÊNG
                                # theo user, KHÔNG phải ATK/DEF Level của Identity).
HARDCORE_LOSS_PER_DEATH = 25   # Trừ mỗi lần Id tử trận trong Dungeon (tối đa 4 lần "mạng"/tuần).


def hardcore_hp_cap(bot, user_id: int) -> int:
    """Trần Sinh Mệnh Tuần THẬT của 1 người — NGUỒN DUY NHẤT quyết định trần, THAY
    cho hằng số HARDCORE_MAX_HP cố định trước đây (hằng số đó giờ chỉ còn là SÀN của
    Level 1). Tăng theo Level RIÊNG của user (core/user_level.py), KHÔNG liên quan
    ATK/DEF Level của Identity đang /equip."""
    return HARDCORE_MAX_HP + max(0, user_level.get_level(bot, user_id) - 1) * HARDCORE_HP_PER_LEVEL

# ---------------------------------------------------------------
# ĐÓI/KHÁT CHẠM ĐÁY -> TRỪ DẦN SINH MỆNH TUẦN (core/hunger.py — LÝ DO KHOÁ THỨ 3, độc
# lập với tử trận Dungeon (HARDCORE_LOSS_PER_DEATH, trừ CỤC 1 lần) VÀ với is_corrosion_locked()).
#
# Cơ chế: KHÔNG trừ ngay lúc vừa chạm đáy — phải chạm đáy LIÊN TỤC ít nhất
# STARVATION_GRACE_SECONDS (tránh phạt oan người chỉ lỡ chạm đáy thoáng qua rồi ăn/
# uống ngay), sau đó mới bắt đầu trừ dần theo ĐÚNG số GIỜ THẬT đã trôi qua kể từ mốc
# hết grace — y hệt tinh thần "tự bù theo thời gian thật" của core/hunger.py, KHÔNG
# phụ thuộc tick loop chạy đều đặn hay không (gọi trễ bao lâu cũng tự tính bù đúng).
# Cả Đói LẪN Khát cùng về 0 -> tốc độ trừ NHÂN ĐÔI (nguy hiểm hơn hẳn chỉ thiếu 1 thứ).
#
# ⚠️ Module này CỐ Ý KHÔNG tự đọc core/hunger.py (tránh phụ thuộc ngược — core/hunger.py
# là state thuần không nên bị core/economy.py kéo vào) — nơi gọi (vòng lặp nền main.py)
# phải tự lấy (hunger, thirst) qua core.hunger.get_state() rồi truyền vào
# tick_starvation_penalty() bên dưới.
# ---------------------------------------------------------------
STARVATION_GRACE_SECONDS = 10 * 60       # 10 phút chạm đáy liên tục trước khi bắt đầu bị trừ.
STARVATION_LOSS_PER_HOUR = 5.0           # Sinh Mệnh Tuần / giờ khi CHỈ 1 trong 2 thanh chạm đáy.
STARVATION_LOSS_PER_HOUR_BOTH = 10.0     # Gấp đôi khi CẢ Đói lẫn Khát cùng chạm đáy.

# 🛡️ TRẦN THỜI GIAN "BÙ" MỖI LẦN TICK (giờ) — starvation_hardcore_loop (main.py) chạy
# mỗi 300s trong lúc bot ONLINE, nên khoảng cách bình thường giữa 2 lần tick chỉ ~0.08h.
# Nếu bot bị TẮT dài ngày trong lúc ai đó ĐANG chạm đáy (đã qua grace), elapsed_hours ở
# tick_starvation_penalty() sẽ tính ra NGUYÊN khoảng thời gian offline đó (VD tắt 1 ngày
# = 24h) và trừ CỘT MỘT LẦN ngay khi bot vừa bật lại (24h x 5-10/h vượt xa 100 HP -> cạn
# sạch NGAY LẬP TỨC hàng loạt người, dù họ không hề online lúc đó để tự cứu bằng cách ăn/
# uống) — đây là lỗi thật, KHÔNG phải hành vi mong muốn (tính năng này để phạt người CHƠI
# lơ là Đói/Khát trong lúc đang chơi, không phải phạt vì bot downtime). Kẹp elapsed_hours
# ở mốc này chặn đúng trường hợp đó mà KHÔNG ảnh hưởng hành vi bình thường lúc bot online
# liên tục (0.08h luôn nằm dưới trần này).
STARVATION_MAX_OFFLINE_HOURS = 1.0


# ---------------------------------------------------------------
# VÍ TIỀN TỆ (Idea / Vé Quay) — dùng cho cost_per_pull của banner Gacha, shop...
# ---------------------------------------------------------------
def _get_wallet(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_currency"):
        bot.player_currency = {}
    if user_id not in bot.player_currency:
        bot.player_currency[user_id] = {"idea": 0, "ticket": 0}
    return bot.player_currency[user_id]


def get_balance(bot, user_id: int, currency: str) -> int:
    return _get_wallet(bot, user_id).get(currency, 0)


def has_enough(bot, user_id: int, currency: str, amount: int) -> bool:
    return get_balance(bot, user_id, currency) >= amount


def add_currency(bot, user_id: int, currency: str, amount: int) -> int:
    """Cộng tiền, trả về số dư MỚI sau khi cộng."""
    wallet = _get_wallet(bot, user_id)
    wallet[currency] = wallet.get(currency, 0) + amount
    return wallet[currency]


def deduct_currency(bot, user_id: int, currency: str, amount: int) -> bool:
    """Trừ tiền NẾU đủ. Trả về True nếu trừ thành công, False nếu không đủ
    (không đủ thì KHÔNG trừ gì cả, giữ nguyên số dư — Cog tự quyết định báo lỗi gì)."""
    wallet = _get_wallet(bot, user_id)
    if wallet.get(currency, 0) < amount:
        return False
    wallet[currency] -= amount
    return True


# ---------------------------------------------------------------
# VÍ MẢNH VỠ (theo Sinner, KHÔNG theo id/costume riêng lẻ)
# ---------------------------------------------------------------
def _get_shard_wallet(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_shards"):
        bot.player_shards = {}
    if user_id not in bot.player_shards:
        bot.player_shards[user_id] = {}
    return bot.player_shards[user_id]


def get_shard_balance(bot, user_id: int, sinner_key: str) -> int:
    return _get_shard_wallet(bot, user_id).get(sinner_key, 0)


def add_shard_for_identity(bot, user_id: int, id_key: str | None, rarity: str) -> tuple[str | None, int]:
    """Cộng Mảnh Vỡ cho ĐÚNG Sinner sở hữu id_key vừa roll trúng (theo SHARD_VALUE[rarity]),
    có kẹp trần MAX_SHARD_PER_SINNER (đồng bộ core/gacha.py) cho mỗi Sinner.

    - id_key=None, HOẶC id_key không thuộc dàn 12 Sinner (VD boss "the black silence",
      xem data/sinners.py) -> KHÔNG cộng gì, trả về (None, 0). Từ bản cập nhật này, Common
      (1-sao) cũng mang theo 1 sinner_key ngẫu nhiên (xem core/gacha.py::roll_once) nên vẫn
      cộng được Mảnh Vỡ bình thường, không còn luôn luôn là None nữa.

    Trả về (sinner_key | None, số Mảnh Vỡ ĐÃ THỰC SỰ cộng được sau khi kẹp trần — có thể
    nhỏ hơn SHARD_VALUE[rarity] nếu Sinner đó đã gần chạm trần)."""
    sinner_key = get_sinner_for_identity(id_key)
    if sinner_key is None:
        return None, 0

    value = SHARD_VALUE.get(rarity, 0)
    if value <= 0:
        return sinner_key, 0

    wallet = _get_shard_wallet(bot, user_id)
    current = wallet.get(sinner_key, 0)
    new_total = min(MAX_SHARD_PER_SINNER, current + value)
    gained = new_total - current
    wallet[sinner_key] = new_total
    return sinner_key, gained


def deduct_shard(bot, user_id: int, sinner_key: str, amount: int) -> bool:
    """Trừ Mảnh Vỡ của 1 Sinner NẾU đủ (dùng cho /shard_exchange). Trả về True nếu
    trừ thành công, False nếu không đủ (không đủ thì KHÔNG trừ gì cả)."""
    wallet = _get_shard_wallet(bot, user_id)
    if wallet.get(sinner_key, 0) < amount:
        return False
    wallet[sinner_key] -= amount
    return True


def exchange_shard_for_lunacy(bot, user_id: int, sinner_key: str, amount: int) -> bool:
    """Đổi `amount` Mảnh Vỡ của 1 Sinner lấy Lunacy (tỷ giá LUNACY_PER_SHARD).
    Trả về True nếu đổi thành công (đủ Mảnh Vỡ), False nếu không đủ — không đủ thì
    KHÔNG trừ/cộng gì cả."""
    if amount <= 0:
        return False
    if not deduct_shard(bot, user_id, sinner_key, amount):
        return False
    add_currency(bot, user_id, "idea", amount * LUNACY_PER_SHARD)
    return True


# ---------------------------------------------------------------
# THƯỞNG DUNGEON — Vượt Tầng (Lunacy, trần theo tuần) & Hạ Boss (Vé Quay)
# ---------------------------------------------------------------
def _current_week_key() -> str:
    """VD '2026-W28' — dùng ISO calendar week để xác định mốc reset MỖI TUẦN."""
    year, week, _ = datetime.date.today().isocalendar()
    return f"{year}-W{week:02d}"


# ---------------------------------------------------------------
# 🔁 CÔNG TẮC "HỒI SINH TỰ ĐỘNG THEO TUẦN ISO" (bot.hardcore_weekly_revive, persist qua
# core/storage.py, mặc định BẬT = hành vi CŨ y hệt).
#   BẬT : sang tuần ISO mới, MỌI người (kể cả người đang chết, Sinh Mệnh Tuần = 0) đều được
#         hồi ĐẦY Sinh Mệnh Tuần như trước giờ.
#   TẮT : sang tuần ISO mới, người CÒN SỐNG vẫn được hồi đầy như cũ, nhưng người đang chết
#         (Sinh Mệnh Tuần = 0) GIỮ NGUYÊN ở 0 — chỉ Admin hồi sinh tay mới cứu được
#         (`!heal_all`, `/hardcore_hp_revive`...). Những người bị giữ lại được đánh dấu
#         state["revive_pending"] = True; nếu sau đó công tắc được BẬT lại, họ TỰ hồi
#         đầy ngay lần đọc kế tiếp (không phải đợi thêm 1 tuần nữa).
# Lệnh bật/tắt: `!week_revive` (cogs/heal_all.py).
# ---------------------------------------------------------------
def weekly_revive_enabled(bot) -> bool:
    return bool(getattr(bot, "hardcore_weekly_revive", True))


def set_weekly_revive(bot, enabled: bool) -> bool:
    bot.hardcore_weekly_revive = bool(enabled)
    return bot.hardcore_weekly_revive


def _get_weekly_dungeon_state(bot, user_id: int) -> dict:
    """Trạng thái thưởng vượt Tầng theo tuần của 1 người chơi — TỰ ĐỘNG reset về
    0 lượt ngay khi phát hiện sang tuần ISO mới (không cần task định kỳ riêng)."""
    if not hasattr(bot, "player_weekly_dungeon"):
        bot.player_weekly_dungeon = {}
    week_key = _current_week_key()
    state = bot.player_weekly_dungeon.get(user_id)
    if state is None or state.get("week") != week_key:
        # Sang tuần ISO mới. Công tắc hồi sinh TẮT + người này đang chết (hp <= 0) -> giữ
        # nguyên ở 0 (floor_clears vẫn reset về 0 như thường) — xem khối công tắc phía trên.
        carried_death = (
            state is not None
            and not weekly_revive_enabled(bot)
            and state.get("hardcore_hp", 1) <= 0
        )
        state = {
            "week": week_key, "floor_clears": 0,
            "hardcore_hp": 0 if carried_death else hardcore_hp_cap(bot, user_id),
        }
        if carried_death:
            state["revive_pending"] = True
        bot.player_weekly_dungeon[user_id] = state
    elif "hardcore_hp" not in state:
        # State cũ được tạo TRƯỚC khi có Hardcore Mode (hoặc save_state.json cũ chưa
        # có field này) -> vá thêm ĐÚNG field mới, KHÔNG đụng tới floor_clears/
        # boss_ticket_clears đã tích luỹ sẵn trong tuần hiện tại.
        state["hardcore_hp"] = hardcore_hp_cap(bot, user_id)

    # 🔁 Người bị GIỮ LẠI ở trạng thái chết qua tuần (công tắc TẮT lúc reset): nếu đã được
    # cứu bằng cách khác (Admin hồi sinh...) -> bỏ cờ; nếu công tắc vừa được BẬT lại -> hồi
    # đầy ngay bây giờ. Còn chết + công tắc vẫn TẮT -> không làm gì.
    if state.get("revive_pending"):
        if state["hardcore_hp"] > 0:
            state.pop("revive_pending", None)
        elif weekly_revive_enabled(bot):
            state["hardcore_hp"] = hardcore_hp_cap(bot, user_id)
            state.pop("revive_pending", None)

    # Vá thêm 3 field theo dõi Đói/Khát-chạm-đáy — an toàn cho state ĐÃ tồn tại từ
    # TRƯỚC bản cập nhật này (kể cả state vừa tạo mới ở nhánh trên lẫn state cũ nạp
    # từ save_state.json), luôn đảm bảo có đủ field mà KHÔNG đụng tới hardcore_hp/
    # floor_clears đã tích luỹ. setdefault() nên gọi lại nhiều lần vẫn an toàn.
    state.setdefault("starving_since", None)        # epoch giây lúc BẮT ĐẦU chạm đáy liên tục, None nếu không đói/khát.
    state.setdefault("starvation_last_tick", None)   # epoch giây lần tính trừ gần nhất (SAU khi đã qua grace).
    state.setdefault("starvation_debt", 0.0)          # phần dư thập phân chưa đủ 1 điểm để trừ, giữ lại cho lần sau.
    return state


def weekly_floor_clear_progress(bot, user_id: int) -> tuple[int, int]:
    """Trả về (số lượt đã thưởng, trần tối đa) trong tuần hiện tại của 1 người chơi."""
    state = _get_weekly_dungeon_state(bot, user_id)
    return state["floor_clears"], WEEKLY_FLOOR_CLEAR_MAX


def grant_weekly_floor_clear_reward(bot, user_id: int) -> int:
    """Thưởng WEEKLY_FLOOR_CLEAR_REWARD (250) Lunacy cho 1 người chơi vừa vượt qua
    1 Tầng Dungeon (gọi 1 lần / người / lần dọn sạch Tầng), tối đa
    WEEKLY_FLOOR_CLEAR_MAX (3) lần mỗi tuần ISO. Trả về số Lunacy ĐÃ THỰC SỰ cộng
    được (0 nếu người chơi đã đạt trần thưởng của tuần này — vẫn được vượt Tầng
    bình thường, chỉ là không nhận thêm Lunacy)."""
    state = _get_weekly_dungeon_state(bot, user_id)
    if state["floor_clears"] >= WEEKLY_FLOOR_CLEAR_MAX:
        return 0
    state["floor_clears"] += 1
    add_currency(bot, user_id, "idea", WEEKLY_FLOOR_CLEAR_REWARD)
    return WEEKLY_FLOOR_CLEAR_REWARD


def roll_boss_ticket_reward() -> int:
    """Roll ngẫu nhiên số Vé Quay (3-5) thưởng khi CẢ TỔ ĐỘI hạ gục 1 Boss Dungeon.
    Chỉ roll 1 LẦN cho cả tổ đội (không roll riêng từng người) — Cog gọi
    add_currency(bot, uid, "ticket", amount) cho từng thành viên với CÙNG 1 kết quả
    trả về từ hàm này."""
    return random.randint(BOSS_TICKET_MIN, BOSS_TICKET_MAX)


# ---------------------------------------------------------------
# HARDCORE MODE — Sinh Mệnh Tuần (xem khối hằng số HARDCORE_* phía trên để biết
# bối cảnh đầy đủ cơ chế).
# ---------------------------------------------------------------
def get_hardcore_hp(bot, user_id: int) -> int:
    """Trả về Sinh Mệnh Tuần hiện tại của 1 người chơi (0-HARDCORE_MAX_HP). Tự
    khởi tạo đầy (HARDCORE_MAX_HP) nếu đây là tuần ISO mới hoặc lần đầu người
    chơi đó xuất hiện — dùng chung state/reset-theo-tuần với thưởng Vượt Tầng."""
    return _get_weekly_dungeon_state(bot, user_id)["hardcore_hp"]


def hardcore_lives_left(bot, user_id: int) -> int:
    """Số lần tử trận Dungeon CÒN CHỊU ĐƯỢC trước khi cạn hẳn Sinh Mệnh Tuần —
    chỉ để HIỂN THỊ (VD '3 mạng còn lại'), không dùng để tính toán gì khác."""
    hp = get_hardcore_hp(bot, user_id)
    if hp <= 0:
        return 0
    return -(-hp // HARDCORE_LOSS_PER_DEATH)  # chia lấy trần (ceiling division)


def is_hardcore_hp_locked(bot, user_id: int) -> bool:
    """(Trước đây là is_hardcore_locked()) — True nếu người chơi đã cạn Sinh Mệnh Tuần
    (== 0) -> bị khoá TUYỆT ĐỐI gần như toàn bộ lệnh của bot cho tới khi sang tuần ISO
    mới (xem main.py::global_hardcore_lock và cogs/dungeon.py::dungeon()). TÁCH RIÊNG
    khỏi is_corrosion_locked() vì main.py xử lý 2 lý do khoá khác nhau (xem docstring
    khối hằng số HARDCORE_* phía trên)."""
    return get_hardcore_hp(bot, user_id) <= 0


def is_corrosion_locked(bot, user_id: int) -> bool:
    """True nếu người chơi đang bị khoá lệnh bot vì Chế Độ Ăn Mòn — Tín Đồ CHƯA đạt đủ
    KPI lây nhiễm hôm nay (chưa/không còn trong giai đoạn unlock 7 ngày), HOẶC Bạch Tư
    Tế đang Ăn Mòn (không có đường tự mở khoá, xem core/corrosion_cult.py::
    is_locked_by_corrosion()). False nếu người chơi chưa từng có CorrosionState (chưa
    nhận role Tín Đồ/Bạch Tư Tế) hoặc CHƯA/KHÔNG còn đang Ăn Mòn."""
    state = getattr(bot, "corrosion_states", {}).get(user_id)
    if state is None:
        return False
    return is_locked_by_corrosion(state)


def is_hardcore_locked(bot, user_id: int) -> bool:
    """Cờ khoá TỔNG HỢP — True nếu bị khoá vì BẤT KỲ lý do nào trong 2 lý do độc lập:
    is_hardcore_hp_locked() (cạn Sinh Mệnh Tuần) HOẶC is_corrosion_locked() (đang Ăn
    Mòn chưa đủ điều kiện mở khoá). Dùng cho nhánh khoá "cứng" cuối cùng ở
    main.py::global_hardcore_lock — main.py TỰ kiểm tra riêng is_hardcore_hp_locked()/
    is_corrosion_locked() để quyết định miễn trừ thêm lệnh combat hay không (KHÔNG dùng
    is_hardcore_locked() này để quyết định miễn trừ, vì nó không phân biệt được lý do)."""
    return is_hardcore_hp_locked(bot, user_id) or is_corrosion_locked(bot, user_id)


def apply_hardcore_death_penalty(bot, user_id: int) -> int:
    """Trừ HARDCORE_LOSS_PER_DEATH Sinh Mệnh Tuần khi Id của người chơi VỪA tử
    trận (HP <= 0) trong Dungeon. Cog PHẢI chỉ gọi hàm này ĐÚNG 1 LẦN / người /
    lần chết — lọc qua "newly_dead_players" mà core/dungeon_battle.py::resolve_turn()
    trả về, để không trừ lặp lại mỗi lượt sau đó khi Id vẫn đang nằm ở 0 HP chờ
    hết trận. Trả về Sinh Mệnh Tuần CÒN LẠI sau khi trừ (kẹp sàn ở 0, không âm)."""
    state = _get_weekly_dungeon_state(bot, user_id)
    state["hardcore_hp"] = max(0, state["hardcore_hp"] - HARDCORE_LOSS_PER_DEATH)
    return state["hardcore_hp"]


def tick_starvation_penalty(bot, user_id: int, hunger_value: int, thirst_value: int) -> int:
    """Tự tính + trừ Sinh Mệnh Tuần vì Đói/Khát chạm đáy, dựa ĐÚNG theo số GIỜ THẬT đã
    trôi qua kể từ lần tick gần nhất (SAU khi đã qua grace) — xem khối hằng số
    STARVATION_* phía trên để biết đầy đủ cơ chế. An toàn để gọi ở BẤT KỲ tần suất nào
    (vòng lặp nền main.py mỗi 5 phút hay 1 giờ đều tính bù đúng, giống core/hunger.py).

    `hunger_value`/`thirst_value`: kết quả ĐÃ ĐỌC từ core.hunger.get_state(bot, user_id)
    — hàm này KHÔNG tự gọi core.hunger để tránh phụ thuộc ngược (xem docstring khối
    hằng số STARVATION_*).

    Trả về số Sinh Mệnh Tuần THỰC SỰ vừa bị trừ ở lần gọi này (0 nếu: không chạm đáy,
    đang trong grace period, đã cạn sẵn từ trước, hoặc phần dư thập phân chưa đủ 1
    điểm nguyên để trừ — vẫn được tích luỹ vào `starvation_debt` cho lần gọi sau)."""
    now = time.time()
    starving_now = hunger_value <= 0 or thirst_value <= 0
    state = _get_weekly_dungeon_state(bot, user_id)

    if not starving_now:
        # Đã ăn/uống lại (ít nhất 1 trong 2 thanh > 0) -> dừng hẳn, xoá sạch tiến độ
        # grace/nợ dồn cũ. Lần chạm đáy KẾ TIẾP (nếu có) sẽ tính là 1 đợt HOÀN TOÀN
        # MỚI, phải chờ đủ grace lại từ đầu — không "nhớ" đợt đói cũ.
        if state["starving_since"] is not None:
            state["starving_since"] = None
            state["starvation_last_tick"] = None
            state["starvation_debt"] = 0.0
        return 0

    if state["starving_since"] is None:
        # Vừa mới chạm đáy ở lần đọc này -> chỉ đánh dấu mốc bắt đầu, CHƯA trừ gì.
        state["starving_since"] = now
        state["starvation_last_tick"] = now
        return 0

    grace_end = state["starving_since"] + STARVATION_GRACE_SECONDS
    if now < grace_end:
        return 0  # còn trong 10 phút ân hạn -> chưa trừ.

    # Mốc TÍNH TỪ luôn là max(last_tick, grace_end) — đảm bảo khoảng grace KHÔNG BAO
    # GIỜ bị tính vào thời gian trừ, kể cả khi đây là lần ĐẦU TIÊN vượt qua grace (lúc
    # đó last_tick vẫn còn = starving_since, tức là TRƯỚC grace_end).
    last_tick = state["starvation_last_tick"] or state["starving_since"]
    tick_from = max(last_tick, grace_end)
    elapsed_hours = max(0.0, (now - tick_from) / 3600.0)
    elapsed_hours = min(elapsed_hours, STARVATION_MAX_OFFLINE_HOURS)
    state["starvation_last_tick"] = now
    if elapsed_hours <= 0:
        return 0

    rate = STARVATION_LOSS_PER_HOUR_BOTH if (hunger_value <= 0 and thirst_value <= 0) else STARVATION_LOSS_PER_HOUR
    raw_loss = elapsed_hours * rate + state["starvation_debt"]
    whole_loss = int(raw_loss)  # phần nguyên trừ NGAY, phần dư thập phân giữ lại.
    state["starvation_debt"] = raw_loss - whole_loss
    if whole_loss <= 0:
        return 0

    before = state["hardcore_hp"]
    state["hardcore_hp"] = max(0, state["hardcore_hp"] - whole_loss)
    return before - state["hardcore_hp"]


def starvation_penalty_active(bot, user_id: int) -> bool:
    """True nếu người chơi ĐANG THỰC SỰ bị trừ Sinh Mệnh Tuần vì đói/khát (đã qua đủ
    STARVATION_GRACE_SECONDS) — CHỈ ĐỌC, không tính/trừ gì cả (xem
    tick_starvation_penalty() để biết nơi trừ thật). Dùng để hiển thị cảnh báo ở
    `/hunger_thirst` (cogs/tavern.py) — False cả khi CHƯA chạm đáy lẫn khi MỚI chạm đáy
    nhưng còn trong 10 phút ân hạn (tránh doạ người chơi khi chưa có gì thật sự mất)."""
    state = _get_weekly_dungeon_state(bot, user_id)
    since = state.get("starving_since")
    if since is None:
        return False
    return (time.time() - since) >= STARVATION_GRACE_SECONDS


def hardcore_hp_display(bot, user_id: int) -> str:
    """Chuỗi hiển thị ngắn gọn Sinh Mệnh Tuần, VD '50/100 (2 mạng còn lại)'."""
    hp = get_hardcore_hp(bot, user_id)
    cap = hardcore_hp_cap(bot, user_id)
    return f"{hp}/{cap} ({hardcore_lives_left(bot, user_id)} mạng còn lại)"


def refill_hardcore_hp_to_cap(bot, user_id: int) -> int:
    """[Level Up] Đưa THẲNG Sinh Mệnh Tuần về ĐÚNG trần MỚI (hardcore_hp_cap(), đã tăng
    theo Level) — gọi bởi core/user_level.py::add_xp() ngay khi user VỪA lên ít nhất 1
    Level, để trần Sinh Mệnh Tuần tăng theo Level không trở nên vô nghĩa (tăng trần mà
    HP thật không được hồi theo, người chơi vẫn kẹt ở mức HP cũ dù trần đã cao hơn).

    KHÁC admin_add_hardcore_hp() (chỉ CỘNG THÊM, kẹp trần, giữ nguyên phần đã mất nếu
    cộng chưa đủ) — hàm này ĐẶT THẲNG bằng đúng trần mới, bất kể Sinh Mệnh Tuần hiện
    tại đang bao nhiêu (kể cả đang 0, đang cạn, hay đang thấp hơn trần cũ trước khi lên
    Level) — đúng tinh thần "lên Level là được hồi đầy", không phải "cộng thêm 1 ít".

    Trả về Sinh Mệnh Tuần MỚI (luôn = hardcore_hp_cap(bot, user_id) tại thời điểm gọi)."""
    state = _get_weekly_dungeon_state(bot, user_id)
    state["hardcore_hp"] = hardcore_hp_cap(bot, user_id)
    return state["hardcore_hp"]


def admin_add_hardcore_hp(bot, user_id: int, amount: int) -> int:
    """[ADMIN] Cộng thêm `amount` Sinh Mệnh Tuần cho 1 người chơi — dùng khi Admin muốn
    ân xá/hoàn lại mạng đã mất oan (VD do bug tính sai, hoặc thưởng sự kiện đặc biệt).
    Kẹp trần ở hardcore_hp_cap() (theo Level), KHÔNG cho vượt quá dù cộng bao nhiêu.
    Trả về Sinh Mệnh Tuần CÒN LẠI sau khi cộng. `amount` âm/=0 do Cog tự chặn (xem
    cogs/dungeon.py::hardcore_hp_add), hàm này không tự validate dấu."""
    state = _get_weekly_dungeon_state(bot, user_id)
    state["hardcore_hp"] = min(hardcore_hp_cap(bot, user_id), state["hardcore_hp"] + amount)
    return state["hardcore_hp"]


def admin_remove_hardcore_hp(bot, user_id: int, amount: int | None = None) -> int:
    """[ADMIN] Trừ Sinh Mệnh Tuần của 1 người chơi — dùng khi Admin muốn phạt trực tiếp
    (VD gian lận, spam abuse ngoài luồng roll thường). `amount=None` (mặc định) -> TRIỆT
    TIÊU HOÀN TOÀN, đưa thẳng về 0 (khoá gần như toàn bộ lệnh của người đó ngay lập tức,
    xem is_hardcore_hp_locked()). Truyền `amount` cụ thể để chỉ trừ đúng số đó thay vì
    triệt tiêu hết (VD phạt bằng đúng 1 HARDCORE_LOSS_PER_DEATH như tử trận Dungeon
    thường). Kẹp sàn ở 0, không cho âm. Trả về Sinh Mệnh Tuần CÒN LẠI sau khi trừ."""
    state = _get_weekly_dungeon_state(bot, user_id)
    if amount is None:
        state["hardcore_hp"] = 0
    else:
        state["hardcore_hp"] = max(0, state["hardcore_hp"] - amount)
    return state["hardcore_hp"]


def admin_revive_hardcore_hp(bot, user_id: int) -> int:
    """[ADMIN] "Hồi sinh" — đưa THẲNG Sinh Mệnh Tuần của 1 người chơi về ĐẦY
    (hardcore_hp_cap(), theo Level) NGAY LẬP TỨC, bất kể đang ở mức nào (kể cả đang 0/
    đã "chết") — khác với admin_add_hardcore_hp() (chỉ CỘNG THÊM đúng số `amount`
    truyền vào, có thể vẫn chưa đầy nếu amount không đủ). Dùng khi Admin muốn ân xá/
    hồi sinh hoàn toàn 1 người ngay lập tức thay vì phải tự tính amount còn thiếu là
    bao nhiêu. Trả về trần hiện tại (theo Level), để tiện Cog build embed đồng nhất
    với các hàm admin_* khác."""
    state = _get_weekly_dungeon_state(bot, user_id)
    state["hardcore_hp"] = hardcore_hp_cap(bot, user_id)
    return state["hardcore_hp"]