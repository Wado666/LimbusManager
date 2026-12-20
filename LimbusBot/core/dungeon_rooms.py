"""core/dungeon_rooms.py

Hệ thống "Phòng" trong mỗi Tầng Hầm Ngục — lấy cảm hứng từ cấu trúc `Room 1-5 +
Main Chamber` (xem ảnh mẫu "Faust System" bạn gửi): mỗi Tầng được chia thành nhiều
Phòng nhánh, mỗi Phòng random 1 trong 3 loại:

    ROOM_COMBAT — Phòng có quái, dùng chung ĐÚNG engine Dungeon thật
                  (core/dungeon_battle.py::DungeonRun) như hiện tại. Module này
                  KHÔNG tự spawn quái (tránh đụng vào 2713 dòng dungeon_battle.py) —
                  Cog tự gọi DungeonRun như bình thường khi Room type == ROOM_COMBAT.
    ROOM_EVENT   — Phòng Sự Kiện: 1 mô tả ngắn + ẢNH + ĐÚNG 2 lựa chọn (giống mẫu
                  "Quý Cô Maria"/"Faust System" bạn gửi). Nhãn lựa chọn CÓ THỂ hé lộ
                  cái giá phải trả (VD "Mất 15% HP") giống ảnh mẫu, nhưng KẾT QUẢ THẬT
                  (thành công/thất bại, phần thưởng cụ thể) CHỈ được roll và trả về
                  ĐÚNG lúc người chơi bấm nút — xem resolve_choice() bên dưới. Trước
                  khi bấm, Cog KHÔNG được gọi resolve_choice() hay hiển thị bất kỳ số
                  liệu roll nào, chỉ hiển thị description() + choice labels.
    ROOM_EMPTY   — Phòng trống/nghỉ chân: hiệu ứng CỐ ĐỊNH (không phải chọn 1-trong-2),
                  chỉ để đổi nhịp giữa các Phòng nặng đô hơn.

⚠️ Module này CHỦ Ý giữ "pure Python" (KHÔNG import discord), đúng quy ước
core/coin_types.py, core/status_effects.py, core/corrosion_tiers.py — Cog
(cogs/dungeon.py) tự lo phần build embed/View/nút bấm, module này chỉ cung cấp
DATA + LOGIC roll/resolve.

📦 CÁCH DÙNG (gợi ý tích hợp vào cogs/dungeon.py):
    1. Đầu mỗi Tầng, gọi `roll_floor_layout()` -> list 5 ROOM_* (Room 1..5). KHÔNG còn
       nút "Main Chamber" làm đường tắt — muốn lộ combat/qua Tầng kế BẮT BUỘC phải bấm
       trúng đúng 1 Room loại ROOM_COMBAT trong 5 Room đó (xem core/dungeon_rooms_ui.py).
    2. Khi người chơi bấm 1 Room:
        - ROOM_COMBAT -> Cog tự spawn DungeonRun/enemies như hiện tại, KHÔNG liên
          quan gì tới module này.
        - ROOM_EVENT  -> gọi `pick_event()` lấy 1 RoomEvent ngẫu nhiên, build embed
          từ `.title`/`.flavor`/`.image_url` + 2 nút theo `.choices[i].label` —
          TUYỆT ĐỐI không gọi `.choices[i].resolve` cho tới khi người chơi bấm.
        - ROOM_EMPTY  -> gọi `pick_empty_room()` rồi `resolve_empty_room()` NGAY (Phòng
          trống không có lựa chọn nên không cần "giấu kết quả").
    3. Khi người chơi bấm 1 trong 2 nút của ROOM_EVENT, gọi
       `resolve_choice(event, choice_index, bot, user_id, player)` — hàm này vừa
       MUTATE thẳng `player` (dict trong `DungeonRun.players[uid]`, hoặc bất kỳ dict
       nào có đủ key "hp"/"max_hp"/"sanity"/"status"/"skill_cooldowns"/...) vừa TRẢ VỀ
       1 dict kết quả — edit lại đúng message đó để lộ kết quả, y hệt cách
       cogs/music.py::MusicControlView dùng `interaction.response.defer()` +
       `edit_original_response()`.

⚠️ AN TOÀN HARDCORE: mọi hiệu ứng mất HP trong module này đều bị kẹp SÀN Ở 1 HP
(KHÔNG BAO GIỜ đưa hp về 0 qua 1 Sự Kiện) — vì hp=0 do Sự Kiện gây ra sẽ KHÔNG đi
qua `resolve_turn()`/"newly_dead_players" của core/dungeon_battle.py, nên
core/economy.py::apply_hardcore_death_penalty() sẽ không bao giờ được gọi cho
trường hợp đó -> người chơi sẽ kẹt ở trạng thái "hp=0 nhưng không bị tính là đã
chết" (không đúng luật Hardcore, không đúng luật Dungeon). Muốn 1 Phòng có khả năng
giết chết thật, phải cho nó là ROOM_COMBAT (đi qua đúng DungeonRun), không phải
ROOM_EVENT.
"""
import random

from core import status_effects as se
from core import economy
from core import inventory as inv
from core.fixer import best_grade
from data.artifacts import DUNGEON_ARTIFACTS_BY_TIER, get_artifact
# 🎁 Gift Engine — cấp E.G.O Gift thật (buff cả team, xem core/dungeon_gift_engine.py).
# 2 Sự Kiện "phần thưởng lớn" (Bàn Thờ — rarity rare, Rương Khoá Kép — mọi rarity) vẫn
# là nguồn Gift CHÍNH. Từ bản cập nhật này, thêm 3 Sự Kiện phụ (Người Bán Rong, Cánh Cửa
# Bị Niêm Phong, Hầm Trú Ẩn Người Sống Sót) có thêm CƠ HỘI NHỎ (xem GIFT_CHANCE_COMMON)
# cấp thêm 1 Gift rarity common — tăng tổng số nguồn Gift lên 6/16 Sự Kiện (thêm cả
# EVT_GIFT_BOX — Gift THUẦN, xem Sự Kiện #15) mà không phá
# cân bằng độ hiếm. Cổ Vật (data/artifacts.py, hiệu ứng THẬT + persist qua
# core/inventory.py) vẫn là phần thưởng nền của các Sự Kiện này như trước.
from data.dungeon_gifts_db import DUNGEON_GIFTS
from core.dungeon_gift_engine import give_random_gift

# ---------------------------------------------------------------
# Loại Phòng
# ---------------------------------------------------------------
ROOM_COMBAT = "combat"
ROOM_EVENT = "event"
ROOM_EMPTY = "empty"

# Trọng số random khi rải 5 Phòng nhánh/Tầng — chỉnh trực tiếp nếu muốn cân bằng lại
# tần suất (không còn "Main Chamber" nào khác để tính riêng).
# 📉 Phòng quái GIẢM (0.45 -> 0.30), Phòng Sự Kiện TĂNG (0.35 -> 0.50): quái/Boss Dungeon mạnh dần theo mốc 5 Tầng nên người chơi
# cần nhiều Sự Kiện hơn để nhặt E.G.O Gift/Cổ Vật. Mỗi Tầng vẫn luôn có ÍT NHẤT 1 Phòng quái (xem roll_floor_layout()).
ROOM_TYPE_WEIGHTS: dict[str, float] = {
    ROOM_COMBAT: 0.30,
    ROOM_EVENT: 0.50,
    ROOM_EMPTY: 0.20,
}

DEFAULT_ROOMS_PER_FLOOR = 5

# 🎁 Tỉ lệ E.G.O Gift "phụ" (rarity common cố định) ở 3 Sự Kiện thưởng nhỏ hơn (Người
# Bán Rong, Cánh Cửa Bị Niêm Phong, Hầm Trú Ẩn Người Sống Sót) — cố định rarity common
# (thấp hơn hẳn Rương Khoá Kép, vốn roll mọi rarity kể cả legendary), nhưng TẦN SUẤT đã
# nâng lên 50% theo yêu cầu. Chỉnh số này nếu muốn tăng/giảm tần suất Gift rơi ra ở cả 3
# Sự Kiện cùng lúc, không cần sửa từng hàm _rX_a riêng lẻ.
GIFT_CHANCE_COMMON = 0.5

# Sanity bị kẹp CHÍNH XÁC cùng biên -45..45 mà core/dungeon_battle.py đang dùng (xem
# resolve_turn() dòng ép player["sanity"] = max(-45, ...)/min(45, ...)) — lặp lại 2
# hằng số ở đây thay vì import chéo dungeon_battle.py (tránh kéo theo toàn bộ 2700+
# dòng phụ thuộc discord/asyncio không cần thiết cho 1 module pure-logic).
SANITY_MIN, SANITY_MAX = -45, 45


# =================================================================
# HÀM TIỆN ÍCH DÙNG CHUNG CHO NHIỀU SỰ KIỆN
# =================================================================
def _lose_hp_percent(player: dict, percent: float) -> int:
    """Trừ `percent` (0.0-1.0) Max HP của `player`, KẸP SÀN Ở 1 (không bao giờ giết
    chết qua Sự Kiện — xem cảnh báo Hardcore ở docstring đầu file). Trả về lượng HP
    THẬT SỰ đã mất (có thể ít hơn số lý thuyết nếu player đã gần 1 HP)."""
    before = player["hp"]
    loss = max(1, int(player["max_hp"] * percent))
    player["hp"] = max(1, before - loss)
    return before - player["hp"]


def _heal_hp_percent(player: dict, percent: float) -> int:
    """Hồi `percent` Max HP, kẹp trần ở max_hp. Trả về lượng HP thật sự đã hồi."""
    before = player["hp"]
    heal = max(1, int(player["max_hp"] * percent))
    player["hp"] = min(player["max_hp"], before + heal)
    return player["hp"] - before


def _add_sanity(player: dict, delta: int) -> int:
    """Cộng/trừ Tinh Thần, kẹp đúng biên SANITY_MIN..SANITY_MAX. Trả về Tinh Thần MỚI."""
    player["sanity"] = max(SANITY_MIN, min(SANITY_MAX, player.get("sanity", 0) + delta))
    return player["sanity"]


def _pick_artifact(tier: str) -> str:
    """Trả về ITEM_KEY (KHÔNG phải tên hiển thị — đổi từ bản cũ) ngẫu nhiên trong đúng
    tier của data/artifacts.py. Nơi gọi (_r1_a/_r4_a/_r12_a bên dưới) tự
    inv.add_item(bot, uid, item_key) để cộng THẬT vào Kho Đồ (core/inventory.py) rồi
    build text hiển thị qua get_artifact(item_key)["name"] — KHÁC bản cũ (chỉ trả về 1
    chuỗi text thuần, không lưu/không dùng được gì)."""
    pool = DUNGEON_ARTIFACTS_BY_TIER.get(tier) or DUNGEON_ARTIFACTS_BY_TIER["common"]
    return random.choice(pool)


def _reset_all_cooldowns(player: dict) -> None:
    """Đưa toàn bộ cooldown (Skill/Focus/Clash/EGO) của `player` về 0/rỗng — dùng cho
    Sự Kiện 'Con Lắc Đồng Hồ Ngược'. KHÔNG đụng gì tới HP/Sanity/status DoT."""
    player["skill_cooldowns"] = {}
    player["focus_cooldown"] = 0
    player["clash_cooldown"] = 0
    player["ego_cooldown"] = 0


# =================================================================
# ROOM EVENT — cấu trúc 1 Sự Kiện Phòng
# =================================================================
class RoomChoice:
    """1 trong 2 lựa chọn của 1 RoomEvent. `label` là dòng hiển thị TRÊN NÚT (có thể
    hé lộ cái giá phải trả, giống mẫu 'Đổi Máu Để Nhận Một Thánh Vật Từ Maria (Mất 15%
    HP)') — nhưng `resolve` (kết quả THẬT: random thành/bại, số liệu cụ thể) chỉ được
    gọi ĐÚNG lúc người chơi bấm, không được gọi trước để "xem trước"."""

    def __init__(self, label: str, resolve):
        self.label = label
        self.resolve = resolve  # callable(bot, user_id, player, run=None) -> dict
        # `run` (tuỳ chọn, mặc định None) là instance DungeonRun hiện tại — TỪ bản cập
        # nhật này được truyền vào để các Sự Kiện có thể cấp E.G.O Gift qua
        # core.dungeon_gift_engine.give_random_gift(run, ...) (VD Rương Khoá Kép, Bàn
        # Thờ). Handler nào không cần `run` cứ bỏ qua tham số (giữ chữ ký 3 tham số cũ
        # vẫn chạy được nhờ default None — KHÔNG bắt buộc sửa lại toàn bộ 28 hàm).


class RoomEvent:
    def __init__(self, key: str, title: str, flavor: str, choice_a: RoomChoice,
                 choice_b: RoomChoice, image_url: str | None = None):
        self.key = key
        self.title = title
        self.flavor = flavor          # mô tả ngắn — KHÔNG được tiết lộ kết quả roll
        self.image_url = image_url    # để None -> Cog tự dùng ảnh Tầng mặc định
        self.choices = [choice_a, choice_b]


def resolve_choice(event: RoomEvent, choice_index: int, bot, user_id: int, player: dict,
                    run=None) -> dict:
    """Điểm gọi DUY NHẤT để "mở" kết quả 1 lựa chọn — mutate `player`/ví tiền của
    `user_id` NGAY tại đây rồi trả về dict kết quả để Cog build embed reveal. Luôn có
    key "text" (chuỗi mô tả kết quả, hiển thị được thẳng). Có thể có thêm key phụ tuỳ
    Sự Kiện (VD "skip_next_room": True, "peek_room_type": "combat") — Cog tự đọc thêm
    nếu muốn, bỏ qua nếu không cần.

    `run` (tuỳ chọn) — instance DungeonRun hiện tại, truyền xuống cho handler nào cần
    cấp E.G.O Gift qua core.dungeon_gift_engine.give_random_gift(run, ...). Bỏ trống
    (None) vẫn an toàn cho MỌI Sự Kiện không cần Gift — hiện có 5 Sự Kiện đọc tham số
    này: Bàn Thờ, Rương Khoá Kép (nguồn chính, rate cao hơn), và Người Bán Rong, Cánh
    Cửa Bị Niêm Phong, Hầm Trú Ẩn Người Sống Sót (nguồn phụ, chỉ common, rate thấp — xem
    GIFT_CHANCE_COMMON)."""
    choice = event.choices[choice_index]
    result = choice.resolve(bot, user_id, player, run)
    result.setdefault("text", "...")
    return result


# =================================================================
# 20 SỰ KIỆN
# =================================================================

# --- 1. Người Bán Rong Không Mặt ---------------------------------
def _r1_a(bot, uid, player, run=None):
    lost = _lose_hp_percent(player, 0.20)
    item_key = _pick_artifact("rare")
    inv.add_item(bot, uid, item_key, 1)
    item = get_artifact(item_key)
    text = (f"Bóng người chìa ra **{item['name']}**, đổi lại bạn mất **{lost}** HP.\n"
            f"*(Đã thêm vào Kho Đồ — dùng `/use_item` để kích hoạt.)*")
    # 🎁 50% cơ hội CỘNG THÊM 1 E.G.O Gift common cho cả đội — xem GIFT_CHANCE_COMMON ở
    # đầu file (rarity vẫn thấp hơn Rương Khoá Kép, nhưng tần suất cao hơn nhiều).
    if run is not None and random.random() < GIFT_CHANCE_COMMON:
        gift_key = give_random_gift(run, rarity="common")
        if gift_key:
            gift_name = DUNGEON_GIFTS[gift_key]["name"]
            text += f"\n✨ Bóng người còn dúi thêm cho cả đội **{gift_name}**!"
    return {"text": text}


def _r1_b(bot, uid, player, run=None):
    return {"text": "Bạn lặng lẽ rời đi. Bóng người không nói gì, chỉ nhìn theo."}


EVT_PEDDLER = RoomEvent(
    key="peddler",
    title="Quý Cô Maria của Tháp đồng hồ Astra",
    flavor="**Bạn Bước Vào Một Căn Phòng Có Cấu Trúc Giống Tháp Đồng Hồ. Bạn Có 2 Lựa Chọn Sau :",
    choice_a=RoomChoice("Đổi Máu Lấy Cổ Vật từ Maria (Mất 20% HP)", _r1_a),
    choice_b=RoomChoice("Rời Đi", _r1_b),
)


# --- 2. Gương Vỡ Tự Soi -------------------------------------------
def _r2_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    _add_sanity(player, -10)
    if random.random() < 0.5:
        se.gain_power(status, 2)
        return {"text": "Hình ảnh trong gương gật đầu với bạn. (-10 Sanity, +2 Power)"}
    return {"text": "Hình ảnh trong gương chỉ nhìn bạn trân trối, không có gì xảy ra thêm. (-10 Sanity)"}


def _r2_b(bot, uid, player, run=None):
    lost = _lose_hp_percent(player, 0.05)
    new_sanity = _add_sanity(player, 15)
    return {"text": f"Gương vỡ tan trong tay bạn. (-{lost} HP, Sanity -> {new_sanity})"}


EVT_MIRROR = RoomEvent(
    key="mirror",
    title="Gương Vỡ Tự Soi",
    flavor="Một mảnh gương lớn phản chiếu hình ảnh méo mó của chính bạn, thì thầm gọi tên bạn.",
    choice_a=RoomChoice("Nhìn Vào Gương (Mất 10 Sanity)", _r2_a),
    choice_b=RoomChoice("Đập Vỡ Gương (Mất 5% HP)", _r2_b),
)


# --- 3. Bàn Thờ Cầu Nguyện Bỏ Hoang --------------------------------
def _r3_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    if random.random() < 0.6:
        healed = _heal_hp_percent(player, 0.20)
        # 🎁 25% trong nhánh thành công -> thêm 1 E.G.O Gift RARE cho CẢ ĐỘI (chỉ khi có
        # `run` — Cog cũ gọi resolve_choice() không kèm run vẫn an toàn, rơi về None và
        # bỏ qua nhánh này y hệt hành vi trước bản cập nhật). Không lấn hiệu ứng hồi HP
        # gốc, chỉ là phần thưởng CỘNG THÊM khi "được ban ơn".
        if run is not None and random.random() < 0.25:
            gift_key = give_random_gift(run, rarity="rare")
            if gift_key:
                gift_name = DUNGEON_GIFTS[gift_key]["name"]
                return {"text": f"Một luồng ấm áp lan khắp cơ thể. (+{healed} HP)\n"
                                 f"✨ Cả đội nhận được **{gift_name}**!"}
        return {"text": f"Một luồng ấm áp lan khắp cơ thể. (+{healed} HP)"}
    se.gain_bleed(status, 1)
    return {"text": "Một cơn đau nhói xuyên qua ngực bạn. (Dính 1 stack Chảy Máu)"}


def _r3_b(bot, uid, player, run=None):
    return {"text": "Bạn cúi đầu rồi bước tiếp, không chạm vào bàn thờ."}


EVT_ALTAR = RoomEvent(
    key="altar",
    title="Bàn Thờ Cầu Nguyện Bỏ Hoang",
    flavor="Một bàn thờ phủ tro tàn, còn sót lại vài nén hương chưa tàn hẳn — dấu tích của Tín Đồ nào đó.",
    choice_a=RoomChoice("Cầu Nguyện", _r3_a),
    choice_b=RoomChoice("Bỏ Qua", _r3_b),
)


# --- 4. Rương Khoá Kép --------------------------------------------
def _r4_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    if random.random() < 0.7:
        # 🎁 Ưu tiên cấp 1 E.G.O Gift thật cho CẢ ĐỘI (random rarity theo RARITY_WEIGHTS
        # của dungeon_gift_engine.py) khi có `run` — đây là "phần thưởng lớn" tự nhiên
        # nhất để nối vào Gift Engine (rương khoá = mở hộp quà thật). Rơi về Cổ Vật cũ
        # (data/artifacts.py, thuần text) nếu: không có `run` (Cog cũ chưa truyền), hoặc
        # give_random_gift() trả None (team đã có SẠCH mọi Gift cùng rarity roll được).
        if run is not None:
            gift_key = give_random_gift(run)
            if gift_key:
                gift_name = DUNGEON_GIFTS[gift_key]["name"]
                return {"text": f"Ổ khoá bật ra! Cả đội nhận được **{gift_name}**!"}
        item_key = _pick_artifact("legendary")
        inv.add_item(bot, uid, item_key, 1)
        item = get_artifact(item_key)
        return {
            "text": f"Ổ khoá bật ra! Bên trong là **{item['name']}**.\n"
                    f"*(Đã thêm vào Kho Đồ — dùng `/use_item` để kích hoạt.)*"
        }
    se.gain_rupture(status, 3)
    return {"text": "Một cơ quan bẫy bật ra từ trong rương! (Dính 3 stack Rách Da)"}


def _r4_b(bot, uid, player, run=None):
    return {"text": "Bạn quyết định không mạo hiểm, để nguyên chiếc rương lại."}


EVT_CHEST = RoomEvent(
    key="locked_chest",
    title="Rương Khoá Kép",
    flavor="Một rương sắt khoá 2 lớp, có dấu hiệu bị cạy dở bởi ai đó trước bạn.",
    choice_a=RoomChoice("Cạy Khoá", _r4_a),
    choice_b=RoomChoice("Bỏ Đi", _r4_b),
)


# --- 5. Đứa Trẻ Lạc Trong Sương ------------------------------------
def _r5_a(bot, uid, player, run=None):
    if random.random() < 0.5:
        amount = random.randint(300, 500)
        economy.add_currency(bot, uid, "idea", amount)
        return {"text": f"Đứa trẻ dẫn bạn tới 1 căn phòng bí mật, để lại **{amount} Lunacy** rồi biến mất."}
    new_sanity = _add_sanity(player, -20)
    return {"text": f"Sương mù dày đặc bất chợt siết lấy tâm trí bạn. (Sanity -> {new_sanity})"}


def _r5_b(bot, uid, player, run=None):
    return {"text": "Bạn phớt lờ và tiếp tục đi, bóng dáng nhỏ dần khuất sau sương mù."}


EVT_CHILD = RoomEvent(
    key="foggy_child",
    title="Đứa Trẻ Lạc Trong Sương",
    flavor="Một bóng nhỏ đứng cuối hành lang, tay vẫy gọi bạn lại gần.",
    choice_a=RoomChoice("Đi Theo", _r5_a),
    choice_b=RoomChoice("Phớt Lờ, Tiếp Tục Đi", _r5_b),
)


# --- 6. Kẻ Bị Ăn Mòn Xin Được Giải Thoát ---------------------------
def _r6_a(bot, uid, player, run=None):
    amount = random.randint(80, 200)
    economy.add_currency(bot, uid, "idea", amount)
    return {"text": f"Bạn ra tay dứt khoát. Thứ còn sót lại trên người nó quy đổi được **{amount} Lunacy**."}


def _r6_b(bot, uid, player, run=None):
    new_sanity = _add_sanity(player, 10)
    return {"text": f"Bạn buông tha, quay lưng bước đi. (Sanity -> {new_sanity})"}


EVT_MERCY = RoomEvent(
    key="corrupted_mercy",
    title="Kẻ Bị Ăn Mòn Xin Được Giải Thoát",
    flavor="Một sinh vật gần như không còn hình người, quỳ gối, xin bạn ra tay.",
    choice_a=RoomChoice("Kết Liễu", _r6_a),
    choice_b=RoomChoice("Buông Tha, Rời Đi", _r6_b),
)


# --- 7. Máy Hát Cũ Kỹ ----------------------------------------------
def _r7_a(bot, uid, player, run=None):
    new_sanity = _add_sanity(player, 15)
    return {"text": f"Giai điệu méo mó vang khắp phòng, tâm trí bạn dịu lại. (Sanity -> {new_sanity})"}


def _r7_b(bot, uid, player, run=None):
    status = se.ensure_status(player)
    had_follow_up = se.has_follow_up(status)
    se.consume_follow_up(status)
    if had_follow_up:
        return {"text": "Máy hát im bặt. Nhịp điệu bạn vừa bắt được cũng vỡ tan theo. (Mất hiệu ứng Follow-Up)"}
    return {"text": "Máy hát im bặt. Căn phòng trở lại tĩnh lặng."}


EVT_GRAMOPHONE = RoomEvent(
    key="gramophone",
    title="Máy Hát Cũ Kỹ",
    flavor="Một chiếc máy hát quay tay vẫn còn chạy, phát ra giai điệu méo mó vọng khắp phòng.",
    choice_a=RoomChoice("Nghe Hết Bài", _r7_a),
    choice_b=RoomChoice("Đập Máy Cho Im Lặng", _r7_b),
)


# --- 8. Vết Máu Dẫn Đường ------------------------------------------
def _r8_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    se.gain_bleed(status, 1)
    return {
        "text": "Bạn lần theo vết máu, băng thẳng qua 1 đoạn hành lang. (Dính 1 stack Chảy Máu, bỏ qua Phòng kế tiếp)",
        "skip_next_room": True,
    }


def _r8_b(bot, uid, player, run=None):
    return {"text": "Bạn chọn đường vòng an toàn hơn, dù có hơi xa."}


EVT_BLOOD_TRAIL = RoomEvent(
    key="blood_trail",
    title="Vết Máu Dẫn Đường",
    flavor="Một vệt máu tươi kéo dài từ cửa phòng này sang phòng khác, chưa kịp khô.",
    choice_a=RoomChoice("Lần Theo Vết Máu", _r8_a),
    choice_b=RoomChoice("Đi Đường Vòng An Toàn", _r8_b),
)


# --- 9. Kỷ Vật Của Một Fixer Vô Danh --------------------------------
def _r9_a(bot, uid, player, run=None):
    achieved = getattr(bot, "fixer_grades_achieved", {}).get(uid, set())
    if best_grade(achieved) is None:
        amount = 500
        economy.add_currency(bot, uid, "idea", amount)
        return {"text": f"Bạn chưa từng là Fixer — tấm thẻ như đang dạy bạn điều gì đó. (+{amount} Lunacy)"}
    amount = 150
    economy.add_currency(bot, uid, "idea", amount)
    return {"text": f"Với bạn, nó giờ chỉ còn giá trị vật chất. (+{amount} Lunacy)"}


def _r9_b(bot, uid, player, run=None):
    return {"text": "Bạn để nguyên tấm thẻ, không chạm vào."}


EVT_FIXER_TOKEN = RoomEvent(
    key="fixer_relic",
    title="Kỷ Vật Của Một Fixer Vô Danh",
    flavor="Một tấm thẻ bài ám máu, khắc số Grade mờ nhạt — có vẻ của 1 Fixer đã \"biến mất\" ở đây.",
    choice_a=RoomChoice("Nhặt Lấy", _r9_a),
    choice_b=RoomChoice("Để Nguyên, Không Đụng Vào", _r9_b),
)


# --- 10. Cánh Cửa Bị Niêm Phong Bằng Xích --------------------------
def _r10_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    se.gain_rupture(status, 3)
    tickets = random.randint(2, 4)
    economy.add_currency(bot, uid, "ticket", tickets)
    text = f"Xích đứt tung, thứ gì đó phía sau để lại **{tickets} Vé Quay** — cái giá là 3 stack Rách Da."
    if run is not None and random.random() < GIFT_CHANCE_COMMON:
        gift_key = give_random_gift(run, rarity="common")
        if gift_key:
            gift_name = DUNGEON_GIFTS[gift_key]["name"]
            text += f"\n✨ Cả đội còn tìm thấy **{gift_name}** phía sau cánh cửa!"
    return {"text": text}


def _r10_b(bot, uid, player, run=None):
    return {"text": "Tiếng gõ vẫn đều đặn vang lên sau lưng bạn khi bạn rời đi."}


EVT_CHAINED_DOOR = RoomEvent(
    key="chained_door",
    title="Cánh Cửa Bị Niêm Phong Bằng Xích",
    flavor="Một cánh cửa lớn quấn đầy xích sắt hoen gỉ, phía sau vọng ra tiếng gõ đều đặn.",
    choice_a=RoomChoice("Phá Xích, Mở Cửa", _r10_a),
    choice_b=RoomChoice("Rời Đi, Không Mở", _r10_b),
)


# --- 11. Bể Nước Đen Phản Chiếu Sai Lệch ---------------------------
def _r11_a(bot, uid, player, run=None):
    if random.random() < 0.5:
        new_sanity = _add_sanity(player, 25)
        return {"text": f"Mặt nước lặng đi, bạn cảm thấy nhẹ nhõm hẳn. (Sanity -> {new_sanity})"}
    new_sanity = _add_sanity(player, -25)
    return {"text": f"Hình phản chiếu kéo tay bạn xuống sâu hơn 1 nhịp. (Sanity -> {new_sanity})"}


def _r11_b(bot, uid, player, run=None):
    return {"text": "Bạn không chạm vào mặt nước, chỉ lặng lẽ nhìn hình phản chiếu trễ nhịp của mình."}


EVT_BLACK_POOL = RoomEvent(
    key="black_pool",
    title="Bể Nước Đen Phản Chiếu",
    flavor="Mặt nước đen tuyền không gợn sóng, nhưng hình phản chiếu của bạn cử động trễ hơn một nhịp.",
    choice_a=RoomChoice("Nhúng Tay Vào Nước", _r11_a),
    choice_b=RoomChoice("Không Chạm Vào", _r11_b),
)


# --- 12. Hầm Trú Ẩn Của Người Sống Sót -----------------------------
def _r12_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    item_keys = [_pick_artifact("common") for _ in range(random.randint(1, 2))]
    for key in item_keys:
        inv.add_item(bot, uid, key, 1)
    names = [get_artifact(key)["name"] for key in item_keys]
    text = f"Bạn tìm thấy: {', '.join(names)}. *(Đã thêm vào Kho Đồ.)*"
    if random.random() < 0.2:
        se.apply_fragile(status)
        text += " Một sợi dây bẫy giật lên — bạn trở nên Dễ Vỡ (Fragile) trong ít lâu."
    if run is not None and random.random() < GIFT_CHANCE_COMMON:
        gift_key = give_random_gift(run, rarity="common")
        if gift_key:
            gift_name = DUNGEON_GIFTS[gift_key]["name"]
            text += f"\n✨ Trong góc hầm còn sót lại **{gift_name}**!"
    return {"text": text}


def _r12_b(bot, uid, player, run=None):
    tickets = 1
    economy.add_currency(bot, uid, "ticket", tickets)
    return {"text": f"Bạn không đụng vào đồ đạc của người đã khuất. (+{tickets} Vé Quay, coi như 1 sự đền đáp)"}


EVT_SURVIVOR_SHELTER = RoomEvent(
    key="survivor_shelter",
    title="Hầm Trú Ẩn Của Người Sống Sót",
    flavor="Một góc phòng nhỏ được rào chắn tạm bợ bằng bàn ghế, còn sót lại vài vật dụng quý giá.",
    choice_a=RoomChoice("Lục Soát", _r12_a),
    choice_b=RoomChoice("Không Lục Soát", _r12_b),
)


# --- 13. Con Lắc Đồng Hồ Ngược --------------------------------------
def _r13_a(bot, uid, player, run=None):
    _reset_all_cooldowns(player)
    return {"text": "Con lắc hoàn thành đúng 1 chu kỳ ngược. Mọi hồi chiêu của bạn đã sẵn sàng trở lại."}


def _r13_b(bot, uid, player, run=None):
    return {"text": "Bạn đi ngang qua nhanh, tiếng tích tắc sai nhịp dần khuất phía sau."}


EVT_REVERSE_PENDULUM = RoomEvent(
    key="reverse_pendulum",
    title="Con Lắc Đồng Hồ Ngược",
    flavor="Một con lắc lớn đang đung đưa ngược chiều kim đồng hồ, phát ra tiếng tích tắc sai nhịp.",
    choice_a=RoomChoice("Đứng Dưới Con Lắc Chờ Đủ 1 Chu Kỳ", _r13_a),
    choice_b=RoomChoice("Đi Ngang Qua Nhanh", _r13_b),
)


# --- 14. Tiếng Thì Thầm Từ Đợt Tràn ---------------------------------
def _r14_a(bot, uid, player, run=None):
    new_sanity = _add_sanity(player, -10)
    preview = roll_room_type()
    return {
        "text": f"Bạn nghe được hình dạng của Phòng kế tiếp trước khi bước vào. (Sanity -> {new_sanity})",
        "peek_room_type": preview,
    }


def _r14_b(bot, uid, player, run=None):
    return {"text": "Bạn bịt tai, bước tiếp mà không nghe thêm gì."}


EVT_APOC_WHISPER = RoomEvent(
    key="apoc_whisper",
    title="Tiếng Thì Thầm Từ Đợt Tràn",
    flavor="Âm thanh rì rầm không rõ nguồn, giống hệt lời cầu nguyện của Tín Đồ — báo hiệu Đợt Tràn Ô Nhiễm đang lan gần khu vực này.",
    choice_a=RoomChoice("Lắng Nghe (Mất 10 Sanity)", _r14_a),
    choice_b=RoomChoice("Bịt Tai, Đi Tiếp", _r14_b),
)


# --- 15. Hộp Quà Còn Sót Lại Từ Đợt Tràn Trước -----------------------
# 🎁 Sự Kiện "Gift THUẦN" — CHỈ nhắm tới Gift Engine, KHÔNG đụng tới Cổ Vật
# (data/artifacts.py/core/inventory.py) ở bất kỳ nhánh nào, khác hẳn Bàn Thờ/Rương Khoá
# Kép (2 Sự Kiện chính, vẫn có nhánh phụ Cổ Vật) hay 3 Sự Kiện phụ ở trên (Cổ Vật là
# thưởng chính, Gift chỉ CỘNG THÊM). Nhánh thành công LUÔN gọi give_random_gift(run)
# không giới hạn rarity (theo RARITY_WEIGHTS chuẩn) — không có cơ chế "mất mát" nào đi
# kèm ở đây (khác Rương Khoá Kép có nhánh phạt Rách Da nếu trật bẫy).
def _r15_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    if run is not None:
        gift_key = give_random_gift(run)
        if gift_key:
            gift_name = DUNGEON_GIFTS[gift_key]["name"]
            return {"text": f"Nắp hộp bật mở, một luồng sáng hiện ra! Cả đội nhận được **{gift_name}**!"}
    # `run` là None (Cog chưa truyền) HOẶC team đã sở hữu sạch mọi Gift hiện có -> vẫn
    # phải trả về 1 kết quả có ý nghĩa, không được "hụt" hoàn toàn phần thưởng của Sự
    # Kiện Gift thuần này.
    se.gain_power(status, 3)
    return {"text": "Hộp trống rỗng — nhưng dư âm E.G.O còn sót lại giúp bạn tích thêm sức mạnh. (+3 Power)"}


def _r15_b(bot, uid, player, run=None):
    return {"text": "Bạn không dám mở — thứ gì đó bên trong hộp khiến bạn rùng mình."}


EVT_GIFT_BOX = RoomEvent(
    key="incursion_gift_box",
    title="Hộp Tiếp tế Còn Sót Lại Từ Đợt Tràn Trước",
    flavor="Một chiếc hộp phát sáng mờ ảo, dấu vết còn sót lại từ một Đợt Tràn Ô Nhiễm đã qua.",
    choice_a=RoomChoice("Mở Hộp", _r15_a),
    choice_b=RoomChoice("Không Chạm Vào", _r15_b),
)


# --- 16. Kho Cổ Vật Bị Bỏ Quên ---------------------------------------
# 📦 Sự Kiện "Cổ Vật THUẦN" — CHỈ nhắm tới data/artifacts.py/core/inventory.py, KHÔNG
# bao giờ gọi give_random_gift() ở bất kỳ nhánh nào (đối xứng với EVT_GIFT_BOX ở trên).
def _r16_a(bot, uid, player, run=None):
    item_key = _pick_artifact("rare")
    inv.add_item(bot, uid, item_key, 1)
    item = get_artifact(item_key)
    return {
        "text": f"Bạn tìm thấy **{item['name']}** giữa đống đồ đạc phủ bụi.\n"
                f"*(Đã thêm vào Kho Đồ — dùng `/use_item` để kích hoạt.)*"
    }


def _r16_b(bot, uid, player, run=None):
    new_sanity = _add_sanity(player, 5)
    return {"text": f"Bạn bỏ qua, không muốn phí thời gian lục lọi. (Sanity -> {new_sanity})"}


EVT_ARTIFACT_STASH = RoomEvent(
    key="forgotten_stash",
    title="Kho Cổ Vật Bị Bỏ Quên",
    flavor="Một góc phòng chất đầy rương hòm cũ, phủ đầy bụi — có vẻ chưa ai từng chạm tới.",
    choice_a=RoomChoice("Lục Soát Kỹ Càng", _r16_a),
    choice_b=RoomChoice("Bỏ Qua", _r16_b),
)


# =================================================================
# 🌌 4 SỰ KIỆN THEO CHỦ ĐỀ — 2 Limbus Company (Thư Viện Ruina, Enkephalin/L Corp) + 2
# Ender Lilies (Linh Hồn Ô Nhiễm cần thanh tẩy, Nơi Nghỉ Chân được ban phước — quy đổi
# từ cơ chế "Respite" gốc của game đó). Dùng ĐÚNG các hàm tiện ích sẵn có
# (_lose_hp_percent/_heal_hp_percent/_add_sanity/se.*), không thêm cơ chế mới nào.
# =================================================================

# --- 17. Một Trang Sách Từ Thư Viện Ruina (Limbus Company) -----------
def _r17_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    if random.random() < 0.5:
        se.gain_power(status, 4)
        return {"text": "Những dòng chữ cổ ngấm dần vào tâm trí bạn, một Tri Thức đã bị lãng quên nay tái hiện. (+4 Power)"}
    new_sanity = _add_sanity(player, -15)
    return {"text": f"Trang sách viết về những điều không nên biết. Tâm trí bạn lảo đảo. (Sanity -> {new_sanity})"}


def _r17_b(bot, uid, player, run=None):
    return {"text": "Bạn gấp trang sách lại, không dám đọc tiếp."}


EVT_RUINA_PAGE = RoomEvent(
    key="ruina_page",
    title="Một Trang Sách Từ Thư Viện Ruina",
    flavor="Một trang sách rời rơi ra từ đống đổ nát, nét chữ vẫn còn tươi mới như vừa được viết.",
    choice_a=RoomChoice("Đọc Trang Sách", _r17_a),
    choice_b=RoomChoice("Gấp Lại, Không Đọc", _r17_b),
)


# --- 18. Ống Dẫn Enkephalin Rò Rỉ (Limbus Company / L Corp) ----------
def _r18_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    amount = random.randint(100, 250)
    economy.add_currency(bot, uid, "idea", amount)
    if random.random() < 0.3:
        se.gain_rupture(status, 2)
        return {"text": f"Bạn hứng được **{amount} Lunacy** rò rỉ ra, nhưng dòng chảy sắc bén cứa qua da. (Dính 2 stack Rách Da)"}
    return {"text": f"Bạn hứng được **{amount} Lunacy** từ ống dẫn cũ, không có gì bất trắc."}


def _r18_b(bot, uid, player, run=None):
    return {"text": "Bạn để ống dẫn tự rò rỉ, không muốn mạo hiểm lại gần."}


EVT_ENKEPHALIN_PIPE = RoomEvent(
    key="enkephalin_pipe",
    title="Ống Dẫn Enkephalin Rò Rỉ",
    flavor="Một đường ống công nghiệp cũ của L Corp, Enkephalin tinh khiết vẫn còn nhỏ giọt qua khe nứt.",
    choice_a=RoomChoice("Hứng Lấy Enkephalin", _r18_a),
    choice_b=RoomChoice("Tránh Xa", _r18_b),
)


# --- 19. Linh Hồn Ô Nhiễm Đang Khóc (Ender Lilies) --------------------
def _r19_a(bot, uid, player, run=None):
    status = se.ensure_status(player)
    cleared = se.clear_all_dots(status)
    new_sanity = _add_sanity(player, -10)
    cleared_text = ", ".join(f"{v} {k}" for k, v in cleared.items()) if cleared else "không có gì để thanh tẩy"
    return {"text": f"Bạn ôm lấy linh hồn đang khóc, gánh lấy nỗi đau thay nó. (Thanh tẩy: {cleared_text}, Sanity -> {new_sanity})"}


def _r19_b(bot, uid, player, run=None):
    new_sanity = _add_sanity(player, 5)
    return {"text": f"Bạn không đủ can đảm lại gần. Tiếng khóc dần tắt sau lưng bạn. (Sanity -> {new_sanity})"}


EVT_BLIGHTED_SPIRIT = RoomEvent(
    key="blighted_spirit",
    title="Linh Hồn Ô Nhiễm Gục Xuống",
    flavor="Một bóng hình mờ ảo co ro trong góc phòng, thân thể cùng lớp giáp phủ đầy vết Ô Nhiễm đen sẫm.",
    choice_a=RoomChoice("Ôm Lấy, Thanh Tẩy Cho Nó (Mất 10 Sanity)", _r19_a),
    choice_b=RoomChoice("Lặng Lẽ Rời Đi", _r19_b),
)


# --- 20. Nơi Nghỉ Chân Được Ban Phước (Ender Lilies — quy đổi "Respite") ---
def _r20_a(bot, uid, player, run=None):
    healed = _heal_hp_percent(player, 1.0)
    new_sanity = _add_sanity(player, 45)
    return {
        "text": f"Ánh sáng ấm áp bao trùm lấy bạn, mọi vết thương và u uất tan biến. (+{healed} HP, Sanity -> {new_sanity})",
        "skip_next_room": True,
    }


def _r20_b(bot, uid, player, run=None):
    healed = _heal_hp_percent(player, 0.15)
    return {"text": f"Bạn chỉ ghé ngang, không nán lại lâu. (+{healed} HP)"}


EVT_BLESSED_RESPITE = RoomEvent(
    key="blessed_respite",
    title="Nơi Nghỉ Chân Được Ban Phước",
    flavor="Một khoảng sân nhỏ ngập tràn ánh sáng dịu, hoa trắng nở rộ dù xung quanh chỉ toàn đổ nát.",
    choice_a=RoomChoice("Ngồi Nghỉ Trọn Vẹn (Bỏ Qua Phòng Kế Tiếp)", _r20_a),
    choice_b=RoomChoice("Chỉ Ghé Qua Chốc Lát", _r20_b),
)


EVENT_ROOMS: list[RoomEvent] = [
    EVT_PEDDLER, EVT_MIRROR, EVT_ALTAR, EVT_CHEST, EVT_CHILD, EVT_MERCY,
    EVT_GRAMOPHONE, EVT_BLOOD_TRAIL, EVT_FIXER_TOKEN, EVT_CHAINED_DOOR,
    EVT_BLACK_POOL, EVT_SURVIVOR_SHELTER, EVT_REVERSE_PENDULUM, EVT_APOC_WHISPER,
    EVT_GIFT_BOX, EVT_ARTIFACT_STASH,
    EVT_RUINA_PAGE, EVT_ENKEPHALIN_PIPE, EVT_BLIGHTED_SPIRIT, EVT_BLESSED_RESPITE,
]

# ---------------------------------------------------------------
# 🖼️ ẢNH RIÊNG cho từng Sự Kiện — GOM VỀ 1 DICT DUY NHẤT thay vì rải rác 14 chỗ
# `RoomEvent(...)` ở trên, để bạn chỉ cần sửa Ở ĐÂY khi có ảnh (giống quy ước
# "để trống 0/None cho Admin tự điền" của config.py/gacha_banners.py).
#
# Cách điền: dán link ẢNH TĨNH (.png/.jpg/.webp) vào giữa 2 dấu ngoặc kép, VD:
#     "peddler": "https://cdn.discordapp.com/attachments/.../peddler.png",
# Muốn lấy link ổn định (không hết hạn như link CDN Discord có ex=/is=/hm=): đăng
# ảnh vào 1 kênh Discord rồi bấm chuột phải -> "Copy Link" trên chính ảnh đã đăng
# (không phải link tin nhắn) — xem đúng lưu ý TODO ở data/gacha_banners.py.
#
# Key nào để trống ("") -> event đó KHÔNG có ảnh riêng, cog/dungeon_rooms_ui.py sẽ tự
# fallback về ảnh Tầng chung (get_floor_image(run.floor)) — KHÔNG lỗi, chỉ là không có
# ảnh minh hoạ riêng như ảnh mẫu "Quý Cô Maria" bạn gửi.
# ---------------------------------------------------------------
EVENT_IMAGE_URLS: dict[str, str] = {
    "peddler": "https://media.discordapp.net/attachments/1374385379192344747/1428019661769019492/maria.png?ex=6a7b2af2&is=6a79d972&hm=3cf2c2bae35469cfe143a8ec8ce26923310ecd0f2a3fca3e873484e02942af3e&=&format=webp&quality=lossless&width=689&height=1024",             # 1. Người Bán Rong Không Mặt
    "mirror": "https://i.pinimg.com/736x/c9/ee/dc/c9eedcdb9b7853e833c72d9daccb62d8.jpg",              # 2. Gương Vỡ Tự Soi
    "altar": "https://i.pinimg.com/736x/6a/e9/f7/6ae9f7a22e242f9f51b82a869cf9c30c.jpg",               # 3. Bàn Thờ Cầu Nguyện Bỏ Hoang
    "locked_chest": "https://i.pinimg.com/736x/dc/2b/34/dc2b34de514681c73785fe0d16488f15.jpg",        # 4. Rương Khoá Kép
    "foggy_child": "https://i.pinimg.com/736x/76/1f/b4/761fb4aa5aa751ea30757df8d345240f.jpg",         # 5. Đứa Trẻ Lạc Trong Sương
    "corrupted_mercy": "https://media.discordapp.net/attachments/1517544848918450191/1536486120987164672/Blight_lump.png?ex=6a7b93b5&is=6a7a4235&hm=de50caa4e71d51d071341f0ce8a4bd6c914a502b99fa483941f270727f367de7&=&format=webp&quality=lossless",     # 6. Kẻ Bị Ăn Mòn Xin Được Giải Thoát
    "gramophone": "https://i.pinimg.com/736x/9d/17/f7/9d17f72e333bc34a173ccedc9265610f.jpg",          # 7. Máy Hát Cũ Kỹ
    "blood_trail": "https://media.discordapp.net/attachments/1517544848918450191/1536489280489136278/Pngtreescary_frame_png_bloods_stain_8275229.png?ex=6a7b96a7&is=6a7a4527&hm=8dd0f96f171772422f1f9a04cd7a6f6da73bc6417510b18c4902f3502cd15518&=&format=webp&quality=lossless&width=512&height=512",         # 8. Vết Máu Dẫn Đường
    "fixer_relic": "https://i.imgur.com/2mIlyD1.png",         # 9. Kỷ Vật Của Một Fixer Vô Danh
    "chained_door": "https://media.discordapp.net/attachments/1517544848918450191/1536491877224677549/content.png?ex=6a7b9912&is=6a7a4792&hm=65b3580dc3f013e985a5a26145c6a84a710bcf75422979763cd9f79acc0475f2&=&format=webp&quality=lossless&width=409&height=512",        # 10. Cánh Cửa Bị Niêm Phong Bằng Xích
    "black_pool": "https://i.pinimg.com/736x/cd/ed/2c/cded2ce083802ac5a497f3dcaa6ef877.jpg",          # 11. Bể Nước Đen Phản Chiếu Sai Lệch — ĐÃ BỎ link cũ (ran.com.vn):
    "survivor_shelter": "https://media.discordapp.net/attachments/1517544848918450191/1536494790659678299/content.png?ex=6a7b9bc8&is=6a7a4a48&hm=77294165ffb8390e731b6fe1e19f6a2585ef9ba765ae8ab05aebd9f19a2c87d3&=&format=webp&quality=lossless",    # 12. Hầm Trú Ẩn Của Người Sống Sót
    "reverse_pendulum": "https://i.pinimg.com/736x/90/97/0a/90970a30b739b8cfabe6f35d170f56c3.jpg",    # 13. Con Lắc Đồng Hồ Ngược
    "apoc_whisper": "https://cdn.discordapp.com/attachments/1517544848918450191/1536495707664547840/image.png?ex=6a7b9ca3&is=6a7a4b23&hm=a0cf59cebb3812ec20991d6ea2e1f1863f29350623877fd671f6df50d459a37d&",        # 14. Tiếng Thì Thầm Từ Đợt Tràn
    "incursion_gift_box": "https://dontstarve.wiki.gg/images/Cachebox.png?e6955d",  # 15. Hộp Quà Còn Sót Lại Từ Đợt Tràn Trước — chưa có ảnh riêng, fallback ảnh Tầng.
    "forgotten_stash": "https://i.pinimg.com/736x/87/3d/95/873d951ee9767cdd5ebbaa6ae053218a.jpg",     # 16. Kho Cổ Vật Bị Bỏ Quên — chưa có ảnh riêng, fallback ảnh Tầng.
    "ruina_page": "https://img.succesone.fr/2021/08/success_library-of-ruina-xbox-one_the-story-of-the-city.jpg",          # 17. Một Trang Sách Từ Thư Viện Ruina (Limbus Company) — chưa có ảnh riêng.
    "enkephalin_pipe": "https://i.pinimg.com/736x/3d/e9/1e/3de91e8dd77a9c880123e39eaba4eddc.jpg",     # 18. Ống Dẫn Enkephalin Rò Rỉ (Limbus Company) — chưa có ảnh riêng.
    "blighted_spirit": "https://media.discordapp.net/attachments/1517544848918450191/1538036062385868840/image.png?ex=6a813734&is=6a7fe5b4&hm=45d8cbc3cb6f5e78c76fd79c52d69da8d95900fe9ddeb9ed4221f42627d583eb&=&format=webp&quality=lossless",     # 19. Linh Hồn Ô Nhiễm Đang Khóc (Ender Lilies) — chưa có ảnh riêng.
    "blessed_respite": "https://media.discordapp.net/attachments/1513944771658256626/1516408700162543766/image.png?ex=6a80fa67&is=6a7fa8e7&hm=43b5a5bd6368baa198d87393f77863b46219a8515450473e21923cd5efd4c3bf&=&format=webp&quality=lossless",     # 20. Nơi Nghỉ Chân Được Ban Phước (Ender Lilies) — chưa có ảnh riêng.
}

_EVENTS_BY_KEY: dict[str, RoomEvent] = {e.key: e for e in EVENT_ROOMS}

# Áp ảnh từ EVENT_IMAGE_URLS lên ĐÚNG RoomEvent tương ứng (theo .key) — chạy 1 lần lúc
# import module, KHÔNG cần sửa gì thêm ở các RoomEvent(...) phía trên khi bạn điền ảnh
# mới, chỉ cần sửa dict ngay trên đây rồi restart bot.
for _evt in EVENT_ROOMS:
    _url = EVENT_IMAGE_URLS.get(_evt.key)
    if _url:
        _evt.image_url = _url


# ⚖️ TRỌNG SỐ SỰ KIỆN (mặc định 1.0). Sự Kiện có E.G.O Gift/Cổ Vật được TĂNG; Sự Kiện chủ yếu làm yếu người chơi
# (trừ Sanity, gây Chảy Máu/Rách Da...) được GIẢM. Key = RoomEvent.key. Chỉnh số ở đây, không cần sửa từng Sự Kiện.
EVENT_WEIGHTS: dict[str, float] = {
    # 🎁 Có E.G.O Gift (nguồn chính) — tăng mạnh
    "altar": 3.0,                # Bàn Thờ Cầu Nguyện (Gift rare)
    "locked_chest": 3.0,         # Rương Khoá Kép (Gift mọi rarity)
    "incursion_gift_box": 3.0,   # Hộp Quà (Gift thuần)
    # 🎁 Có cơ hội Gift phụ / Cổ Vật — tăng vừa
    "peddler": 2.0,
    "chained_door": 2.0,
    "survivor_shelter": 2.0,
    "forgotten_stash": 1.5,      # Cổ Vật thuần
    "blessed_respite": 1.5,      # hồi đầy HP/Sanity
    # 😵 Debuff / làm yếu — giảm
    "mirror": 0.5,
    "foggy_child": 0.5,
    "blood_trail": 0.4,
    "black_pool": 0.4,
    "apoc_whisper": 0.5,
    "ruina_page": 0.5,
    "enkephalin_pipe": 0.5,
    "blighted_spirit": 0.5,
}
DEFAULT_EVENT_WEIGHT = 1.0


def pick_event() -> RoomEvent:
    """Random 1 trong 20 Sự Kiện theo EVENT_WEIGHTS (nhiều E.G.O Gift hơn, ít debuff hơn) — gọi khi người chơi bước vào 1 Phòng ROOM_EVENT."""
    weights = [max(0.0, float(EVENT_WEIGHTS.get(e.key, DEFAULT_EVENT_WEIGHT))) for e in EVENT_ROOMS]
    if not any(weights):
        return random.choice(EVENT_ROOMS)
    return random.choices(EVENT_ROOMS, weights=weights, k=1)[0]


def get_event(key: str) -> RoomEvent | None:
    """Tra lại 1 RoomEvent theo `.key` — dùng khi Cog cần khôi phục ĐÚNG event đang
    hiển thị từ 1 interaction (VD lưu key vào custom_id của nút thay vì lưu cả object)."""
    return _EVENTS_BY_KEY.get(key)


# =================================================================
# ROOM EMPTY — Phòng trống/nghỉ chân (KHÔNG có lựa chọn, hiệu ứng cố định)
# =================================================================
EMPTY_ROOM_FLAVORS: list[str] = [
    "Một hành lang trống trải, gió lùa qua khe cửa vỡ. Không có gì ở đây ngoài vài phút yên tĩnh.",
    "Một căn phòng bỏ hoang, bụi phủ dày trên sàn — dấu chân duy nhất là của chính bạn.",
    "Ánh sáng yếu ớt lọt qua khe tường nứt. Nơi đây, hiếm hoi, chẳng có gì đe doạ bạn.",
]

EMPTY_ROOM_HEAL_PERCENT = 0.10
EMPTY_ROOM_SANITY_GAIN = 5


def pick_empty_room() -> str:
    """Random 1 dòng mô tả cho Phòng trống — chỉ để hiển thị, không ảnh hưởng cơ chế."""
    return random.choice(EMPTY_ROOM_FLAVORS)


def resolve_empty_room(player: dict) -> dict:
    """Hiệu ứng CỐ ĐỊNH của Phòng trống (hồi nhẹ HP + Sanity) — không cần "giấu kết
    quả" như ROOM_EVENT vì không có lựa chọn nào để bấm, gọi thẳng ngay khi người chơi
    bước vào Phòng. Trả về dict cùng khuôn "text" như resolve_choice() để Cog xử lý
    đồng nhất."""
    healed = _heal_hp_percent(player, EMPTY_ROOM_HEAL_PERCENT)
    new_sanity = _add_sanity(player, EMPTY_ROOM_SANITY_GAIN)
    return {"text": f"Bạn nghỉ chân một lát. (+{healed} HP, Sanity -> {new_sanity})"}


# =================================================================
# LAYOUT 1 TẦNG — random loại của N Phòng nhánh (Room 1..N)
# =================================================================
def roll_room_type() -> str:
    """Random 1 loại Phòng (ROOM_COMBAT/ROOM_EVENT/ROOM_EMPTY) theo ROOM_TYPE_WEIGHTS."""
    types = list(ROOM_TYPE_WEIGHTS.keys())
    weights = list(ROOM_TYPE_WEIGHTS.values())
    return random.choices(types, weights=weights, k=1)[0]


def roll_floor_layout(num_rooms: int = DEFAULT_ROOMS_PER_FLOOR,
                       force_last_event: bool = True) -> list[str]:
    """Rải loại Phòng cho 1 Tầng — trả về list[str] độ dài `num_rooms` (mặc định 5,
    khớp mẫu Room 1..5 trong ảnh). `force_last_event=True` (mặc định) ép Phòng CUỐI
    CÙNG luôn là ROOM_EVENT — giữ đúng gợi ý ban đầu "Room 5 luôn là 1 Event nặng đô";
    truyền False nếu muốn random hoàn toàn cả 5 Phòng.

    ⚠️ ÉP LUÔN CÓ ÍT NHẤT 1 ROOM_COMBAT: vì không còn nút "Main Chamber" làm đường tắt
    qua Tầng kế (đã bỏ ở core/dungeon_rooms_ui.py), 1 Tầng chỉ lộ được combat/qua Tầng
    nếu có ÍT NHẤT 1 Room là ROOM_COMBAT — nếu random ra layout KHÔNG có Room nào là
    Combat, hàm này tự ép 1 Room ngẫu nhiên (trong số Room CHƯA bị `force_last_event`
    khoá cứng thành Event) thành ROOM_COMBAT trước khi trả về, đảm bảo mọi Tầng luôn
    qua được, không bao giờ "kẹt cứng". Nếu `num_rooms` quá nhỏ (VD 1, và
    `force_last_event=True` khoá luôn Room duy nhất đó thành Event) thì không còn Room
    nào để ép — trường hợp này giữ nguyên (không có gì ép được), Cog tự chịu trách
    nhiệm không gọi `num_rooms` nhỏ tới mức đó."""
    layout = [roll_room_type() for _ in range(num_rooms)]
    if force_last_event and num_rooms > 0:
        layout[-1] = ROOM_EVENT

    lockable = num_rooms - 1 if force_last_event and num_rooms > 0 else num_rooms
    if lockable > 0 and ROOM_COMBAT not in layout[:lockable]:
        layout[random.randrange(lockable)] = ROOM_COMBAT

    return layout