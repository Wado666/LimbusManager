"""core/coin_types.py

Hệ thống "Phân Loại Kỹ Năng" (Coin Type) — theo đúng board Trello "Phân Loại Kỹ Năng":
    1. Normal Coin       — Kỹ năng bình thường, không hiệu ứng gì đặc biệt.
    2. Unbreakable Coin  — Lực đánh mạnh. Dù THUA Clash vẫn thi triển đòn, nhưng MỖI
                            Coin (Dice) của Skill bị ép cứng Power về 1 (khớp đúng cơ
                            chế "Coin Power fixed to 1" của game gốc — KHÔNG phải giảm
                            50% sát thương đã roll như bản trước đây).
    3. Counter Coin      — Khi dùng Counter nhắm đúng lúc đối thủ tung Skill, HUỶ BỎ
                            đòn tấn công của đối thủ đó (TRỪ Skill mang Unbreakable
                            Coin — Unbreakable vẫn xuyên qua Counter) và gây sát
                            thương ngược lại lên đối thủ.
    4. Follow-Up Coin    — CHỈ kích hoạt được khi đang có hiệu ứng [Follow-Up]. Các
                            Skill loại này thường RẤT MẠNH.
    5. Lucky Coin        — 5% cơ hội sát thương roll ra nhân 5 lần (5x VALUE).
    6. AOE Coin          — UNCLASHABLE: không thể bị/đem ra Clash — luôn xuyên thẳng,
                            và (đúng tên AOE) nhắm trúng TOÀN BỘ mục tiêu hợp lệ thay
                            vì chỉ 1 (chủ yếu có ý nghĩa trong Dungeon nhiều quái).

⚠️ Module này CHỈ LÀ LOGIC THUẦN (không import discord, không import core/battle.py hay
core/dungeon_battle.py) — dùng được từ CẢ 2 engine (PvP lẫn Dungeon/Apoc) mà không gây
import vòng, đúng quy ước "pure Python" mà ui_helpers.py/corrosion_tiers.py đã dùng.

✅ ĐÃ WIRING vào CẢ 2 engine (core/battle.py PvP + core/dungeon_battle.py Dungeon/Apoc)
— ghi chú "CHƯA WIRING" ở bản trước đây đã LỖI THỜI, giữ nguyên gây hiểu lầm. coin_types
(list, per-Dice) của Skill được gán qua data/coin_kit.py::apply_coin_kit() (gọi 1 lần
cuối data/identities.py), rồi 2 engine tự đọc `skill.coin_types` ngay lúc roll_skill()
và dùng xuyên suốt resolve_turn() (Clash/Counter/Unclashable) qua các hàm "_multi" —
xem phần MULTI-COIN bên dưới. Xem data/coin_kit.py để biết
CHÍNH XÁC Skill nào của Id nào đang mang Coin Type gì (đã đối chiếu với
limbuscompany.wiki.gg / libraryofruina.wiki.gg cho từng id).

---------------------------------------------------------------
🪙 MULTI-COIN (PER-DICE) — cập nhật mới
---------------------------------------------------------------
Đúng với cơ chế thật của Limbus Company, 1 Skill nhiều Dice có thể mang NHIỀU Coin
Type khác nhau CÙNG LÚC — mỗi Dice/Coin của Skill mang 1 Coin Type RIÊNG, không còn 1
nhãn chung áp cho cả cụm Skill như bản cũ. `Skill.coin_types` (models.py) giờ là 1
LIST độ dài ĐÚNG BẰNG `Skill.dice`, mỗi phần tử là 1 trong ALL_COIN_TYPES — VD Skill 4
Dice có thể là `["normal", "normal", "normal", "unbreakable"]` (3 Coin thường, 1 Coin
"cắn lại" khi thua Clash, giống case Zwei Ish thật trong game — đa số Skill KHÔNG toàn
bộ Dice đều đặc biệt).

Toàn bộ hàm CŨ phía trên (is_unbreakable, is_counter_coin, roll_lucky_damage,
resolve_clash_loss_damage, counter_cancels_action, coin_badge, ...) vẫn GIỮ NGUYÊN —
chúng thao tác trên ĐÚNG 1 coin_type (string), dùng làm building block cho các hàm
"_multi" bên dưới (thao tác trên CẢ list `coin_types`) — 2 engine (battle.py,
dungeon_battle.py) giờ gọi các hàm "_multi" này thay vì hàm đơn.

Quy tắc gộp hiệu ứng khi Skill có NHIỀU Coin Type trộn lẫn (engine hiện tại tính 1 cụm
dmg_min-dmg_max chung cho cả Skill, không tách sát thương riêng theo từng Dice — nên
các hiệu ứng "per-dice" được gộp lại theo quy tắc dưới đây thay vì áp riêng lẻ từng
Dice vào 1 phần sát thương tách biệt):
    • Unbreakable — ĐẾM số Coin Unbreakable trong list; khi thua Clash, sát thương vẫn
      gây ra = số Coin Unbreakable × 1 Power (Coin KHÔNG Unbreakable thua Clash vẫn
      đóng góp 0, y hệt bản cũ) — xem resolve_clash_loss_damage_multi().
    • Counter (đối thủ xuyên qua Counter) — CHỈ CẦN 1 Coin Unbreakable trong Skill là
      xuyên được qua Counter (đúng tinh thần "có ít nhất 1 phần lực đánh không gì cản
      nổi") — xem counter_cancels_action_multi().
    • AOE (Unclashable + nhắm toàn bộ mục tiêu) — CHỈ CẦN 1 Coin AOE trong Skill là cả
      Skill trở thành Unclashable + nhắm toàn bộ mục tiêu — xem is_unclashable_multi().
    • Follow-Up (Skill chỉ dùng được khi có hiệu ứng [Follow-Up]) — CHỈ CẦN 1 Coin
      Follow-Up trong Skill là cả Skill bị gate — xem any_is_follow_up().
    • Lucky — MỖI Coin Lucky trong Skill tự roll ĐỘC LẬP 5%; mỗi lần trúng nhân dồn
      thêm x5 vào giá trị đang có (Skill 2 Coin Lucky trúng CẢ 2 -> x25) — xem
      roll_lucky_damage_multi().
"""

import random

# ---------------------------------------------------------------
# Danh sách Coin Type hợp lệ — khớp ĐÚNG 6 mục trên board Trello "Phân Loại Kỹ Năng".
# ---------------------------------------------------------------
COIN_NORMAL = "normal"
COIN_UNBREAKABLE = "unbreakable"
COIN_COUNTER = "counter"
COIN_FOLLOW_UP = "follow_up"
COIN_LUCKY = "lucky"
COIN_AOE = "aoe"  # Unclashable + nhắm toàn bộ mục tiêu (Dungeon)

ALL_COIN_TYPES = [
    COIN_NORMAL, COIN_UNBREAKABLE, COIN_COUNTER,
    COIN_FOLLOW_UP, COIN_LUCKY, COIN_AOE,
]

COIN_DISPLAY_NAMES: dict[str, str] = {
    COIN_NORMAL: "Normal Coin",
    COIN_UNBREAKABLE: "Unbreakable Coin",
    COIN_COUNTER: "Counter Coin",
    COIN_FOLLOW_UP: "Follow-Up Coin",
    COIN_LUCKY: "Lucky Coin",
    COIN_AOE: "AOE Coin",
}

COIN_EMOJI: dict[str, str] = {
    COIN_NORMAL: "⚪",
    COIN_UNBREAKABLE: "🛡️",
    COIN_COUNTER: "🔁",
    COIN_FOLLOW_UP: "➡️",
    COIN_LUCKY: "🍀",
    COIN_AOE: "💥",
}

# Mô tả ngắn — khớp nguyên văn Description trên từng thẻ Trello (đã dịch/rút gọn),
# dùng cho /help hoặc /guide_dungeon khi liệt kê theo Coin Type.
COIN_DESCRIPTIONS: dict[str, str] = {
    COIN_NORMAL: "Kỹ Năng Bình Thường — không có hiệu ứng gì đặc biệt.",
    COIN_UNBREAKABLE: (
        "Kỹ năng có lực đánh mạnh — dù thua Clash vẫn thi triển, nhưng mỗi Coin bị ép "
        "Power về 1 (sát thương rất thấp so với lúc thắng Clash)."
    ),
    COIN_COUNTER: (
        "Dùng Counter đúng lúc đối thủ tung Skill sẽ huỷ đòn của họ (trừ Unbreakable "
        "Coin) và gây sát thương ngược lại."
    ),
    COIN_FOLLOW_UP: "Chỉ dùng được khi đang có hiệu ứng [Follow-Up] — thường rất mạnh.",
    COIN_LUCKY: "5% cơ hội sát thương roll ra nhân 5 lần (5x VALUE).",
    COIN_AOE: "Unclashable — không thể tham gia Clash, và nhắm trúng toàn bộ mục tiêu.",
}

LUCKY_TRIGGER_CHANCE = 0.05
LUCKY_MULTIPLIER = 5

# Power cố định mà MỖI Coin (Dice) của 1 Skill Unbreakable bị ép về sau khi thua Clash —
# khớp đúng cơ chế thật "Cracked Unbreakable Coin... Coin Power fixed to 1" của Limbus
# Company gốc (xem docstring resolve_clash_loss_damage() bên dưới). KHÔNG còn là %
# (bản cũ UNBREAKABLE_CLASH_LOSS_MULTIPLIER=0.5 đã bị xoá vì sai công thức).
UNBREAKABLE_CLASH_LOSS_FIXED_POWER = 1


def normalize_coin_type(coin_type: str | None) -> str:
    """Chuẩn hoá 1 coin_type bất kỳ về đúng 1 trong ALL_COIN_TYPES — None hoặc giá trị
    lạ (chưa khai báo/gõ sai) đều rơi về COIN_NORMAL, KHÔNG bao giờ raise lỗi. Dùng ở
    MỌI nơi đọc coin_type của 1 Skill để code luôn an toàn kể cả với Skill cũ/dữ liệu
    thiếu (Skill.__init__ mặc định coin_type="normal", xem models.py)."""
    if coin_type in ALL_COIN_TYPES:
        return coin_type
    return COIN_NORMAL


def is_unbreakable(coin_type: str | None) -> bool:
    return normalize_coin_type(coin_type) == COIN_UNBREAKABLE


def is_counter_coin(coin_type: str | None) -> bool:
    return normalize_coin_type(coin_type) == COIN_COUNTER


def is_follow_up_coin(coin_type: str | None) -> bool:
    return normalize_coin_type(coin_type) == COIN_FOLLOW_UP


def is_lucky_coin(coin_type: str | None) -> bool:
    return normalize_coin_type(coin_type) == COIN_LUCKY


def is_aoe_coin(coin_type: str | None) -> bool:
    return normalize_coin_type(coin_type) == COIN_AOE


def is_unclashable(coin_type: str | None) -> bool:
    """AOE Coin KHÔNG thể tham gia Clash — dùng ở bước ghép cặp Clash trong
    resolve_turn()/_resolve_normal_turn() của CẢ 2 engine: nếu 1 bên đang dùng Skill
    AOE Coin, buộc rơi về nhánh "Đánh Đơn Phương" (one-sided) thay vì Clash, kể cả khi
    action_type == 'clash' được submit nhầm (Cog nên chặn /clash với Skill AOE ngay từ
    lúc nhận lệnh, đây chỉ là lớp bảo vệ thứ 2 ở tầng engine)."""
    return is_aoe_coin(coin_type)


def roll_lucky_damage(base_value: int, coin_type: str | None,
                       rng: random.Random | None = None) -> tuple[int, bool]:
    """Áp dụng hiệu ứng Lucky Coin lên 1 giá trị sát thương/roll ĐÃ tính xong (base_value)
    — gọi ngay sau roll_attack()/roll_skill()/roll_focus_strike() trước khi giá trị đó
    được dùng để so Clash hay trừ HP. Trả về (giá_trị_sau_cùng, có_kích_hoạt_Lucky: bool)
    để tầng gọi tự thêm dòng log ăn mừng nếu muốn ("🍀 LUCKY! x5 sát thương!").

    KHÔNG áp dụng nếu coin_type khác Lucky -> trả nguyên base_value, False.
    `rng` optional (truyền random.Random riêng nếu cần seed test được, mặc định dùng
    module random dùng chung)."""
    if not is_lucky_coin(coin_type):
        return base_value, False
    roll = rng.random() if rng is not None else random.random()
    if roll < LUCKY_TRIGGER_CHANCE:
        return base_value * LUCKY_MULTIPLIER, True
    return base_value, False


def resolve_clash_loss_damage(dice: int, loser_coin_type: str | None) -> int:
    """Sát thương bên THUA Clash vẫn gây ra được, dựa theo Coin Type của Skill họ vừa
    dùng. Non-Unbreakable (Normal/Follow-Up/Lucky/AOE — AOE thực ra không nên vào tới
    đây vì is_unclashable() đã chặn từ bước ghép cặp) -> 0, giữ ĐÚNG hành vi Clash gốc
    hiện tại của battle.py/dungeon_battle.py (thua Clash = không gây sát thương gì).

    ⚠️ ĐÃ SỬA (bản cũ SAI): Unbreakable Coin trong game gốc Limbus Company KHÔNG giảm
    50% sát thương đã roll — cơ chế thật là "Cracked Unbreakable Coin... trigger after
    losing a Clash... but with their Coin Power fixed to 1" (xem
    limbuscompany.wiki.gg/wiki/Battles và wiki/Coin_Boost_&_Coin_Drop). Tức là mỗi Coin
    (Dice) của Skill đó KHÔNG roll random dmg_min-dmg_max nữa, mà bị ép cứng về Power=1
    trước khi tính sát thương — hoàn toàn không liên quan gì tới giá trị đã roll trước
    đó (`loser_value` cũ), nên bản cũ (lấy 50% của số đã roll) là sai công thức, chỉ
    tình cờ na ná cơ chế thật ở mức lời văn docstring, không khớp lúc code.

    Tham số đổi từ `loser_value` (sát thương đã roll xong) sang `dice` (số Coin/Dice
    của Skill, tức `Skill.dice`/`ego["dice"]`) để tính lại TỪ ĐẦU theo đúng công thức
    thật: mỗi Coin đóng góp ĐÚNG 1, tổng = dice * 1 = dice (KHÔNG cộng thêm Base Power
    vì engine hiện tại không tách riêng Base Power/Coin Power, dmg_min-dmg_max đã gộp
    chung cả 2 — coi cả cụm dmg_min-dmg_max của 1 Dice là "Coin Power" của Coin đó, nên
    ép về 1 nghĩa là Coin đó chỉ còn đóng góp 1 thay vì random(dmg_min, dmg_max))."""
    if is_unbreakable(loser_coin_type):
        return max(0, dice) * UNBREAKABLE_CLASH_LOSS_FIXED_POWER
    return 0


def counter_cancels_action(attacker_coin_type: str | None) -> bool:
    """True nếu 1 đòn Counter Coin ĐANG được dùng để chặn ĐÚNG lúc đối thủ tung Skill
    này có huỷ được đòn của đối thủ hay không. Counter huỷ được MỌI Skill, TRỪ Skill
    mang chính Unbreakable Coin (Unbreakable xuyên qua cả Counter, đúng tinh thần "lực
    đánh không gì cản nổi" nhất quán với cách nó xuyên qua cả Clash thua)."""
    return not is_unbreakable(attacker_coin_type)


def coin_badge(coin_type: str | None) -> str:
    """Chuỗi hiển thị ngắn gọn kèm emoji, VD '🛡️ Unbreakable Coin' — dùng trong /help,
    /guide_dungeon, hoặc field mô tả Skill khi build embed."""
    ct = normalize_coin_type(coin_type)
    return f"{COIN_EMOJI[ct]} {COIN_DISPLAY_NAMES[ct]}"


# =================================================================
# 🪙 MULTI-COIN (PER-DICE) — thao tác trên CẢ list `coin_types`, xem docstring đầu file.
# =================================================================

def normalize_coin_types(coin_types: list[str] | None, dice: int = 1) -> list[str]:
    """Chuẩn hoá `coin_types` về đúng 1 list[str] độ dài BẰNG `dice` (tối thiểu 1),
    mỗi phần tử ĐÃ qua normalize_coin_type() (giá trị lạ -> Normal, không raise lỗi).

    - None/[] (Skill chưa khai báo gì, mặc định __init__) -> [COIN_NORMAL] * dice.
    - List NGẮN hơn `dice` (data khai báo thiếu) -> đệm thêm COIN_NORMAL vào ĐẦU list,
      giữ nguyên các Coin ĐẶC BIỆT đã khai báo ở ĐUÔI list — khớp quy ước "gán Coin đặc
      biệt vào Coin cuối cùng" đang dùng ở data/coin_kit.py (Coin nặng nhất/quyết định
      thường là Coin cuối của combo).
    - List DÀI hơn `dice` (data khai báo dư, VD sửa dice mà quên sửa coin_types) -> cắt
      bớt từ ĐẦU, giữ lại đúng `dice` phần tử CUỐI (cùng lý do ưu tiên đuôi list ở trên)."""
    dice = max(1, dice)
    if not coin_types:
        return [COIN_NORMAL] * dice
    normalized = [normalize_coin_type(ct) for ct in coin_types]
    if len(normalized) < dice:
        return [COIN_NORMAL] * (dice - len(normalized)) + normalized
    if len(normalized) > dice:
        return normalized[-dice:]
    return normalized


def count_coin_type(coin_types: list[str] | None, coin_type: str) -> int:
    """Số Coin mang ĐÚNG `coin_type` trong `coin_types` (đã tự normalize)."""
    return sum(1 for ct in (coin_types or []) if normalize_coin_type(ct) == coin_type)


def any_is_unbreakable(coin_types: list[str] | None) -> bool:
    return count_coin_type(coin_types, COIN_UNBREAKABLE) > 0


def any_is_counter(coin_types: list[str] | None) -> bool:
    return count_coin_type(coin_types, COIN_COUNTER) > 0


def any_is_follow_up(coin_types: list[str] | None) -> bool:
    return count_coin_type(coin_types, COIN_FOLLOW_UP) > 0


def any_is_aoe(coin_types: list[str] | None) -> bool:
    return count_coin_type(coin_types, COIN_AOE) > 0


def is_unclashable_multi(coin_types: list[str] | None) -> bool:
    """CHỈ CẦN 1 Coin AOE trong Skill là cả Skill Unclashable + nhắm toàn bộ mục tiêu —
    xem quy tắc gộp ở docstring đầu file. Bản list của is_unclashable()."""
    return any_is_aoe(coin_types)


def roll_lucky_damage_multi(base_value: int, coin_types: list[str] | None,
                             rng: random.Random | None = None) -> tuple[int, int]:
    """Bản list của roll_lucky_damage() — MỖI Coin Lucky trong `coin_types` tự roll
    ĐỘC LẬP 5%, mỗi lần trúng nhân dồn thêm x5 vào giá trị đang có (2 Coin Lucky cùng
    trúng -> x25). Trả về (giá_trị_sau_cùng, số_lần_trúng) — số_lần_trúng dùng để build
    dòng log ("🍀 LUCKY! trúng 2 lần, x25 sát thương!"), 0 nếu Skill không có Coin Lucky
    nào hoặc không lần nào trúng."""
    value = base_value
    triggered = 0
    for _ in range(count_coin_type(coin_types, COIN_LUCKY)):
        roll = rng.random() if rng is not None else random.random()
        if roll < LUCKY_TRIGGER_CHANCE:
            value *= LUCKY_MULTIPLIER
            triggered += 1
    return value, triggered


def resolve_clash_loss_damage_multi(coin_types: list[str] | None) -> int:
    """Bản list của resolve_clash_loss_damage() — ĐẾM số Coin Unbreakable trong
    `coin_types` (Coin KHÔNG Unbreakable thua Clash vẫn đóng góp 0, y hệt bản cũ), tổng
    sát thương vẫn gây ra = số Coin Unbreakable × UNBREAKABLE_CLASH_LOSS_FIXED_POWER."""
    return count_coin_type(coin_types, COIN_UNBREAKABLE) * UNBREAKABLE_CLASH_LOSS_FIXED_POWER


def counter_cancels_action_multi(coin_types: list[str] | None) -> bool:
    """Bản list của counter_cancels_action() — CHỈ CẦN 1 Coin Unbreakable trong Skill
    là xuyên được qua Counter (xem quy tắc gộp ở docstring đầu file)."""
    return not any_is_unbreakable(coin_types)


# =================================================================
# 🎯 TRÚNG/TRƯỢT THEO TỪNG COIN (Coin Hit Chance) — LUẬT NHÀ (house rule) THEO YÊU CẦU,
# KHÔNG có trong game gốc Limbus Company (đòn 1 chiều/không bị Clash trong game gốc
# LUÔN trúng 100%, không hề có random miss cấp Coin — miss thật chỉ tới từ Evade/thua
# Clash). Áp dụng cho MỌI chỗ roll sát thương "N Coin" (Skill.dice, ego["dice"],
# player["dice"] cơ bản, Chain/Pull attack...) ở CẢ 2 engine (core/battle.py PvP +
# core/dungeon_battle.py Dungeon/Apoc) — MỖI Coin tự roll ĐỘC LẬP đúng COIN_HIT_CHANCE
# (90%) để Trúng; Coin Trượt đóng góp ĐÚNG 0 sát thương (đòn hụt hẳn cho riêng Coin đó),
# các Coin khác trong cùng Skill KHÔNG bị ảnh hưởng.
#
# ⚠️ Clash KHÔNG cần code riêng: cả 2 engine chỉ so sánh `action["value"]` — tổng dmg đã
# ROLL XONG của mỗi bên (xem battle.py::_resolve_normal_turn() `v1, v2 = act1["value"],
# act2["value"]`) — vì hiệu ứng Trượt áp dụng NGAY LÚC ROLL (roll_skill()/roll_ego()...,
# TRƯỚC khi vào resolve_turn()/Clash), tổng lực Clash tự động phản ánh đúng số Coin đã
# Trúng, không cần thêm 1 bước so sánh riêng nào.
# =================================================================
COIN_HIT_CHANCE = 0.9


def roll_coin_hit(hit_chance: float = COIN_HIT_CHANCE, rng: random.Random | None = None) -> bool:
    """1 lần roll Trúng/Trượt ĐỘC LẬP cho ĐÚNG 1 Coin — True = Trúng. `rng` optional
    (truyền random.Random riêng nếu cần seed test được, mặc định dùng module random
    dùng chung, giống mọi hàm random khác trong file này)."""
    roll = rng.random() if rng is not None else random.random()
    return roll < hit_chance


def roll_coin_hits(dice: int, hit_chance: float = COIN_HIT_CHANCE,
                    rng: random.Random | None = None) -> list[bool]:
    """List[bool] độ dài `dice` (tối thiểu 1), MỖI phần tử là 1 lần roll_coin_hit() ĐỘC
    LẬP — dùng ở TỪNG nơi tính tổng sát thương theo Dice (thay `range(dice)` bằng
    `roll_coin_hits(dice)` rồi lọc `if hit`), và cũng là nguồn DUY NHẤT để biết CHÍNH
    XÁC Coin nào (theo index, khớp thứ tự `coin_types`) Trúng/Trượt trong 1 lần dùng —
    cho phép hiệu ứng per-coin sau này (VD Poise theo Coin thật sự trúng) tra đúng thay
    vì cộng cố định mỗi lần dùng Skill bất kể trúng/trượt bao nhiêu Coin."""
    dice = max(1, dice)
    return [roll_coin_hit(hit_chance, rng) for _ in range(dice)]


def coin_types_badge(coin_types: list[str] | None) -> str:
    """Chuỗi hiển thị gọn cho CẢ list `coin_types` — dùng trong /help, /guide_dungeon.
    Toàn bộ Coin đều Normal (hoặc list rỗng) -> hiện y hệt coin_badge(COIN_NORMAL) như
    trước (không đổi hành vi hiển thị cho Skill thường). Có Coin ĐẶC BIỆT -> chỉ liệt
    kê các loại KHÁC Normal, kèm số lượng nếu >1 Coin cùng loại, nối nhau bằng " · ",
    VD '🛡️ Unbreakable Coin ×1' hoặc '🍀 Lucky Coin ×2 · 🔁 Counter Coin ×1'."""
    normalized = normalize_coin_types(coin_types, dice=len(coin_types) if coin_types else 1)
    special_order = [ct for ct in ALL_COIN_TYPES if ct != COIN_NORMAL]
    parts = []
    for ct in special_order:
        n = count_coin_type(normalized, ct)
        if n <= 0:
            continue
        suffix = f" ×{n}" if n > 1 else ""
        parts.append(f"{coin_badge(ct)}{suffix}")
    if not parts:
        return coin_badge(COIN_NORMAL)
    return " · ".join(parts)