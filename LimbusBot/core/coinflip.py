"""core/coinflip.py

⚠️ ĐÃ THIẾT KẾ LẠI (thay hẳn mô hình Ngửa/Sấp nhị phân trước đây) để khớp ĐÚNG cơ chế
Coin gốc Limbus Company theo ảnh Wiki người dùng cung cấp: mỗi Coin có 1 khoảng Power
ROLL NGẪU NHIÊN TRONG [0, Level] (Level = ATK Level/DEF Level, lấy từ icon kiếm/khiên —
xem core/models.py::identity_atk_level()/identity_def_level()), KHÔNG còn là "Ngửa =
1+bonus / Sấp = 0" như bản cũ. Sanity KHÔNG còn quyết định tỉ lệ Ngửa/Sấp nữa — giờ co
giãn TRỰC TIẾP khoảng roll (sanity_level_multiplier(): SP=-45 -> x0.7, SP=0 -> x1.0,
SP=+45 -> x1.3), đúng tinh thần "Sanity cao thì Coin mạnh hơn" của game gốc.

Khác hẳn house-rule "Coin Hit 90%" cố định hiện có ở core/coin_types.py::
roll_coin_hits() (module đó GIỮ NGUYÊN, không đụng vào — "Trúng/Trượt" và "Power Coin"
là 2 khái niệm ĐỘC LẬP, chưa gộp chung).

===================================================================
BƯỚC 1 (roll_coin/roll_coins/total_power) — NỀN TẢNG THUẦN, CHƯA WIRING:
===================================================================
File này CHƯA được import/gọi ở bất kỳ đâu trong core/battle.py hay
core/dungeon_battle.py — tồn tại độc lập, test được riêng (xem cuối file, chạy thẳng
`python core/coinflip.py` để xem vài ví dụ số). Bước 3 mới chính thức CHUYỂN Clash
sang dùng kết quả từ module này (wiring vào roll_attack()/roll_skill(), rồi
resolve_turn() của 2 engine).

===================================================================
BƯỚC 2 (module NÀY, PHẦN DƯỚI) — LOGIC RESOLVE ROUND-BY-ROUND + STAGGER + SPLIT SCENE,
ĐÃ CHỐT SPEC, VẪN THUẦN LOGIC (chưa wiring vào 2 engine, giống Bước 1):
===================================================================
    1. resolve_clash() — Clash round-by-round kiểu Limbus Company thật: mỗi vòng CẢ 2
       bên lật ĐÚNG 1 Coin (roll_coin()), ai Power thấp hơn mất (vỡ) Coin đó, Coin bên
       thắng KHÔNG hao — lặp tới khi 1 bên hết Coin. Xem docstring hàm bên dưới.
    2. check_stagger_thresholds() — Stagger Threshold 75%/50%/25% Max HP, mỗi mốc chỉ
       nổ ĐÚNG 1 LẦN/trận (persist trong chính `player` dict, không cần state ngoài).
    3. roll_team_split_scene() — Đi Solo (đủ 12 ô mở khoá) LUÔN 100% tách thành cảnh
       1v1 riêng (Abram xác nhận); Đi Team chỉ 25% (TEAM_CLASH_SPLIT_SCENE_CHANCE,
       con số đã chốt theo yêu cầu, phỏng theo tỉ lệ thật Limbus Company).
       ⚠️ CHỈ áp dụng cho core/dungeon_battle.py (Dungeon thường + Apoc Engage — dùng
       chung 1 engine, tự ăn theo không cần code riêng). core/battle.py (World
       Corrosion Battle, luôn đúng 1 mục tiêu) GIỮ NGUYÊN, KHÔNG multi-target — mở
       rộng multi-target cho battle.py là quyết định lớn hơn, để bàn riêng sau, CHƯA
       làm ở bước này.

===================================================================
4 YẾU TỐ THEO ẢNH — TÌNH TRẠNG DATA HIỆN CÓ:
===================================================================
1. ✅ Sanity (SP, -45..+45) — ĐÃ có sẵn (player["sanity"], core/battle.py/
   dungeon_battle.py). SP càng cao, tỉ lệ Ngửa (giữ Power) càng lớn, tối đa 95% —
   xem heads_chance_from_sanity().
2. ⚠️ Chênh lệch Offense Level — CHƯA CÓ DATA. data/identities.py/data/coin_kit.py
   hiện KHÔNG lưu Offense Level cho từng Skill/Đánh Thường. offense_level_power_bonus()
   nhận 2 tham số rời, trả 0 (không cộng gì) nếu thiếu 1 trong 2 — KHÔNG suy đoán bừa.
   Cần bổ sung field thật vào data trước khi Bước sau wiring được số khác 0.
3. ✅ Buff/Debuff (Power, Fragile...) — ĐÃ có sẵn ở core/status_effects.py
   (gain_power()/fragile_multiplier()...). Module này KHÔNG làm lại, chỉ chừa tham số
   `power_bonus` để nơi gọi tự cộng dồn từ status_effects.py trước khi truyền vào.
4. ⚠️ Sin Resonance — CHƯA CÓ DATA. Skill hiện không có field "sin_affinity" và player
   không track "streak Skill cùng hệ Tội Lỗi vừa dùng" — cùng lý do với (2).
   sin_resonance_offense_level_bonus() là hàm thuần chờ sẵn, chưa có nơi gọi thật.

⚠️ Module PURE PYTHON (KHÔNG import discord, KHÔNG import core/battle.py hay
core/dungeon_battle.py) — đúng quy ước "pure Python" toàn dự án (core/gacha.py,
core/coin_types.py, core/status_effects.py).
"""
import random

# ---------------------------------------------------------------
# 1. SANITY (SP) -> HỆ SỐ CO GIÃN KHOẢNG ROLL POWER (thay cho "tỉ lệ Ngửa" cũ)
# ---------------------------------------------------------------
SANITY_MIN, SANITY_MAX = -45, 45  # khớp core/inventory.py, core/dungeon_rooms.py.

SANITY_MULT_AT_ZERO = 1.0   # SP = 0 -> khoảng roll giữ nguyên Level gốc.
SANITY_MULT_MIN = 0.7       # SP = -45 -> khoảng roll co còn 70% Level.
SANITY_MULT_MAX = 1.3       # SP = +45 -> khoảng roll giãn tới 130% Level.


def sanity_level_multiplier(sanity: int) -> float:
    """Hệ số nhân TRỰC TIẾP vào Level (ATK/DEF Level) để ra khoảng roll Power thật của
    1 Coin — tuyến tính đối xứng quanh 1.0: SP=0 -> x1.0, SP=+45 -> x1.3, SP=-45 ->
    x0.7. Sanity càng cao, Coin càng có khoảng roll rộng hơn (Power kỳ vọng cao hơn);
    Sanity càng âm, khoảng roll càng co hẹp — ĐÚNG tinh thần "Sanity cao thì Coin mạnh
    hơn" của ảnh gốc, chỉ khác là co giãn thẳng vào khoảng roll thay vì tỉ lệ Ngửa/Sấp
    nhị phân như bản trước."""
    sanity = max(SANITY_MIN, min(SANITY_MAX, sanity))
    half_range = (SANITY_MULT_MAX - SANITY_MULT_AT_ZERO)  # đối xứng cả 2 phía = 0.3.
    return SANITY_MULT_AT_ZERO + (sanity / SANITY_MAX) * half_range


# Giữ lại tên hàm cũ dưới dạng alias TRẢ VỀ multiplier (không phải % Ngửa nữa) — an
# toàn cho bất kỳ chỗ nào còn sót import tên cũ trong lúc migrate, KHÔNG khuyến khích
# dùng tiếp, dùng thẳng sanity_level_multiplier() ở code mới.
def heads_chance_from_sanity(sanity: int) -> float:  # pragma: no cover - deprecated alias
    return sanity_level_multiplier(sanity)


# ---------------------------------------------------------------
# 2. CHÊNH LỆCH OFFENSE LEVEL -> +1 Power/Coin (CHƯA CÓ DATA THẬT, xem docstring đầu file)
# ---------------------------------------------------------------
OFFENSE_LEVEL_DIFF_THRESHOLD = 3  # chênh lệch TỐI THIỂU để nhận bonus (đúng ảnh: "cao
                                    # hơn hẳn 3 đơn vị").
OFFENSE_LEVEL_DIFF_BONUS = 1       # +1 Power/Coin khi đủ ngưỡng.


def offense_level_power_bonus(own_offense_level: int | None, opponent_offense_level: int | None) -> int:
    """+OFFENSE_LEVEL_DIFF_BONUS nếu `own_offense_level` cao hơn `opponent_offense_level`
    ÍT NHẤT OFFENSE_LEVEL_DIFF_THRESHOLD, ngược lại 0. Trả 0 (an toàn) nếu 1 trong 2 là
    None — TOÀN BỘ nơi gọi hiện tại đều thiếu Offense Level thật nên hàm này LUÔN trả 0
    trong thực tế, cho tới khi data/identities.py hoặc data/coin_kit.py bổ sung field
    này. Giữ hàm sẵn ở đây để wiring ngay được, không cần đổi chữ ký về sau."""
    if own_offense_level is None or opponent_offense_level is None:
        return 0
    if own_offense_level - opponent_offense_level >= OFFENSE_LEVEL_DIFF_THRESHOLD:
        return OFFENSE_LEVEL_DIFF_BONUS
    return 0


# ---------------------------------------------------------------
# 3. SIN RESONANCE -> cộng thêm Offense Level (gián tiếp, qua mục 2)
# ---------------------------------------------------------------
# ⚠️ Vì Bước 1 CỐ Ý bỏ qua Offense Level thật (chưa có data, xem mục 2 ở trên), Sin
# Resonance ở ĐÂY không đi vòng qua "Offense Level" nữa — quy đổi TRỰC TIẾP streak đủ
# ngưỡng thành SIN_RESONANCE_POWER_BONUS Power/Coin (cộng thẳng vào power_bonus của
# roll_coin() cùng chỗ với buff Power/Fragile), đơn giản hơn nhưng vẫn giữ ĐÚNG tinh
# thần "nối 3 Skill cùng hệ Tội Lỗi -> Clash mạnh hơn" của ảnh gốc.
SIN_RESONANCE_STREAK_THRESHOLD = 3  # đúng ảnh: "từ 3 kỹ năng trở lên".
SIN_RESONANCE_POWER_BONUS = 1        # +1 Power/Coin khi đủ ngưỡng.


def sin_streak_after_use(prev_sin_key: str | None, prev_streak: int, current_sin_key: str | None) -> int:
    """Tính streak MỚI sau khi dùng 1 Skill có `current_sin_key` (từ
    data/sin_affinity.py::get_sin_affinity(), CÓ THỂ None nếu Skill/id chưa có data
    verified — xem docstring module đó). Gọi NGAY SAU khi user chọn xong Skill, TRƯỚC
    khi roll Coin, để streak mới phản ánh ĐÚNG luôn cả lượt hiện tại (khớp ảnh: "kể cả
    lượt hiện tại").

    - `current_sin_key` là None (Skill/id chưa có data Sin Affinity thật) -> LUÔN reset
      streak về 0 (KHÔNG cộng dồn mù quáng khi không biết chắc có cùng hệ hay không).
    - Khác `prev_sin_key` -> reset streak về 1 (bắt đầu chuỗi mới TỪ Skill này).
    - Trùng `prev_sin_key` -> streak += 1 (nối dài chuỗi).

    Nơi gọi (Bước 2/3, core/battle.py/dungeon_battle.py) tự lưu lại
    (player["last_sin_key"], player["last_sin_streak"]) = (current_sin_key,
    kết_quả_hàm_này) để dùng cho lượt kế tiếp — hàm này KHÔNG tự đọc/ghi player dict,
    giữ đúng tinh thần pure Python của module."""
    if current_sin_key is None:
        return 0
    if current_sin_key != prev_sin_key:
        return 1
    return prev_streak + 1


def sin_resonance_power_bonus(same_sin_streak: int) -> int:
    """+SIN_RESONANCE_POWER_BONUS Power/Coin nếu `same_sin_streak` (kết quả
    sin_streak_after_use(), ĐÃ TÍNH LUÔN lượt hiện tại) đạt SIN_RESONANCE_STREAK_THRESHOLD
    trở lên, ngược lại 0. Nơi gọi cộng thẳng kết quả này vào `power_bonus` truyền cho
    roll_coin()/roll_coins() — CÙNG chỗ với buff Power/Fragile từ status_effects.py."""
    return SIN_RESONANCE_POWER_BONUS if same_sin_streak >= SIN_RESONANCE_STREAK_THRESHOLD else 0


def sin_resonance_offense_level_bonus(same_sin_streak: int, threshold: int = 3, bonus: int = 1) -> int:
    """Bản GIỮ NGUYÊN theo Offense Level (thay vì Power trực tiếp) — CHƯA có nơi gọi
    thật vì Offense Level chưa có data (xem mục 2). Giữ hàm này lại (không xoá) phòng
    khi Offense Level được bổ sung sau và muốn Sin Resonance đi lại đúng con đường gốc
    "tăng Offense Level" thay vì quy đổi tắt qua sin_resonance_power_bonus() ở trên."""
    return bonus if same_sin_streak >= threshold else 0


def sin_resonance_bonus_for_action(player: dict, id_key: str | None, action_type: str | None,
                                    skill_name: str | None) -> int:
    """✅ ĐÃ WIRING — điểm gọi DUY NHẤT mà core/battle.py + core/dungeon_battle.py cần
    dùng để nối Sin Resonance vào Clash thật, thay vì tự lặp lại 3 dòng
    (sin_streak_after_use() + lưu 2 field + sin_resonance_power_bonus()) ở MỖI trong 5
    điểm gọi resolve_clash() của 2 engine.

    Tự đọc/ghi `player["last_sin_key"]`/`player["last_sin_streak"]` (KHÁC quy ước "pure
    logic không đụng dict ngoài" của sin_streak_after_use() gốc — đánh đổi có chủ đích
    để nơi gọi chỉ cần 1 dòng/bên thay vì 4-5 dòng lặp lại y hệt nhau) — CÓ THỂ gọi vô
    điều kiện cho MỌI loại action (attack/clash/skill/ego/block/evade...), an toàn:
        - `action_type != "skill"` (Đánh Thường/Clash/EGO/Block/Evade — data/sin_affinity.py
          CHỈ verify theo tên Skill, không có Affinity nào cho các loại này) -> LUÔN
          RESET streak về 0 (chuỗi Tội Lỗi bị ngắt nếu chen 1 hành động khác hệ vào
          giữa) và trả về bonus 0.
        - `id_key`/`skill_name` rỗng, hoặc data/sin_affinity.py CHƯA verify được cặp
          (id_key, skill_name) đó (get_sin_affinity() trả None) -> cũng reset về 0,
          KHÔNG đoán bừa streak vẫn đang tiếp diễn.
        - Đủ streak (>= SIN_RESONANCE_STREAK_THRESHOLD, tính LUÔN cả lượt Skill hiện
          tại) -> trả SIN_RESONANCE_POWER_BONUS, nơi gọi cộng thẳng vào `power_bonus_a`/
          `power_bonus_b` của resolve_clash().

    Import data.sin_affinity TRỄ (bên trong hàm) — core/coinflip.py là module "pure
    Python" tối giản (chỉ `import random`), tránh kéo thêm phụ thuộc data/ vào
    top-level, đúng quy ước core/damage_types.py::get_damage_type_for_action()."""
    from data.sin_affinity import get_sin_affinity

    current_sin_key = (
        get_sin_affinity(id_key, skill_name)
        if action_type == "skill" and id_key and skill_name
        else None
    )
    prev_sin_key = player.get("last_sin_key")
    prev_streak = player.get("last_sin_streak", 0)
    new_streak = sin_streak_after_use(prev_sin_key, prev_streak, current_sin_key)
    player["last_sin_key"] = current_sin_key
    player["last_sin_streak"] = new_streak
    return sin_resonance_power_bonus(new_streak)


# ---------------------------------------------------------------
# 4. 1 LẦN FLIP COIN — gộp yếu tố ĐÃ DÙNG NGAY ĐƯỢC (Sanity) + power_bonus tổng hợp
# (nơi gọi tự cộng offense_level_power_bonus() + sin_resonance_offense_level_bonus() +
# mọi buff Power/Fragile từ status_effects.py vào power_bonus TRƯỚC khi gọi hàm này —
# roll_coin() không tự biết gì về 3 nguồn đó, chỉ nhận 1 con số đã gộp sẵn).
# ---------------------------------------------------------------
def roll_coin(level: int, sanity: int = 0, power_bonus: int = 0,
              rng: random.Random | None = None) -> dict:
    """1 lần lật Coin THẬT theo đúng cơ chế gốc Limbus Company: Power roll NGẪU NHIÊN
    trong khoảng SỐ NGUYÊN [0, effective_level] (KHÔNG còn nhị phân Ngửa/Sấp).
    `level` = ATK Level/DEF Level của Identity (icon kiếm/khiên trong ảnh — xem
    core/models.py::identity_atk_level()/identity_def_level()).

    Trả về:
        {"power": int, "level": int, "base_level": int, "sanity_multiplier": float,
         "power_bonus": int}
    - "base_level": chính `level` gốc truyền vào, CHƯA co giãn theo Sanity.
    - "sanity_multiplier": hệ số đã dùng (sanity_level_multiplier(sanity)) — trả kèm để
      UI hiển thị (VD "x1.15 do Sanity +23").
    - "level": khoảng roll THẬT đã dùng cho lần này = round(base_level *
      sanity_multiplier) + max(0, power_bonus) — power_bonus (Offense Level Diff/Sin
      Resonance/buff Power đã gộp sẵn) CỘNG THẲNG vào TRẦN roll, không co giãn theo
      Sanity (đúng tinh thần "bonus cố định, không phụ thuộc Sanity" của game gốc).
    - "power": số THẬT vừa roll được, luôn nằm trong [0, level] ở trên (bao gồm cả 2
      đầu mút — random.randint()).
    - "power_bonus": CHÍNH giá trị `power_bonus` đã truyền vào (dù 0 hay khác 0) — trả
      kèm để UI phân biệt rõ phần TRẦN gốc và phần TRẦN cộng thêm từ bonus."""
    mult = sanity_level_multiplier(sanity)
    effective_level = max(0, round(max(0, level) * mult) + max(0, power_bonus))
    roll = rng.randint(0, effective_level) if rng is not None else random.randint(0, effective_level)
    return {
        "power": roll,
        "level": effective_level,
        "base_level": level,
        "sanity_multiplier": mult,
        "power_bonus": power_bonus,
    }


def roll_coins(count: int, level: int, sanity: int = 0, power_bonus: int = 0,
               rng: random.Random | None = None) -> list[dict]:
    """List[dict] độ dài `count` (tối thiểu 1) — MỖI phần tử là 1 lần roll_coin() ĐỘC
    LẬP, CÙNG `level`/`sanity`/`power_bonus`. Dùng đúng kiểu core/coin_types.py::
    roll_coin_hits() đang được gọi (thay `range(dice)` bằng hàm này) khi Bước sau
    chính thức wiring vào roll_attack()/roll_skill()."""
    count = max(1, count)
    return [roll_coin(level, sanity, power_bonus, rng) for _ in range(count)]



def total_power(coin_rolls: list[dict]) -> int:
    """Tổng Power cộng dồn của 1 list kết quả roll_coins() — Coin Sấp đóng góp 0, Coin
    Ngửa đóng góp `power` của nó. KHÔNG dùng để giải Clash round-by-round (xem
    resolve_clash() bên dưới, đúng luật thật "loser coin destroyed từng vòng" thay vì
    so tổng 1 lần) — hàm này chỉ tiện cho chỗ nào cần biết NHANH tổng Power thô của 1
    list Coin (VD hiển thị/log), không phải cách Clash thật được giải."""
    return sum(c["power"] for c in coin_rolls)


# ---------------------------------------------------------------
# 5. CLASH — SO TỪNG CẶP XU 1-VS-1 (mô hình MỚI, thay hẳn mô hình "chiến tranh hao mòn"
# cũ — bản trước lật lặp lại 1 Coin/vòng cho tới khi 1 bên hết Coin, KHÔNG ghép cặp
# theo đúng số Coin từng bên có, khiến "vòng thắng" của bên nhiều Coin hơn không thực
# sự tương ứng với ĐÚNG 1 xu vật lý cụ thể nào).
#
# LUẬT MỚI (theo yêu cầu): mỗi bên có đúng `dice_x` xu. Ghép CẶP xu 1-vs-1 theo
# min(dice_a, dice_b) — xu thứ i của A đấu với xu thứ i của B, ĐỘC LẬP với các cặp
# khác:
#     - Power A > Power B ở 1 CẶP -> xu B của cặp đó VỠ (không tính Power), xu A GIỮ
#       (Power của nó cộng vào tổng của A). Ngược lại thì đảo vai trò.
#     - Bằng nhau -> HOÀ, TUNG LẠI ĐÚNG cặp đó (xu KHÔNG bị mất, không ảnh hưởng các
#       cặp khác) cho tới khi cặp này có kết quả rõ ràng.
# Bên nào có NHIỀU xu hơn (dice chênh lệch) thì số xu DƯ (không có xu nào của bên kia
# để ghép cặp) coi như đối phương "đã hết xu" -> mỗi xu dư tự lật ĐỘC LẬP, KHÔNG bị
# cản, Power của nó LUÔN được cộng thẳng vào tổng của bên đó (không cần thắng ai).
#
# TỔNG KẾT: tổng Power mỗi bên = Power các cặp đã thắng + Power toàn bộ xu dư (nếu có)
# — bên tổng Power cao hơn THẮNG Clash. Bằng nhau (2 bên cùng số dice, chia đều thắng
# cặp với Power ngang nhau) -> "draw", giống hệt ý nghĩa "draw" cũ.
# ---------------------------------------------------------------
TIE_REROLL_SAFETY_CAP = 20  # trần số lần HOÀ LIÊN TIẾP của ĐÚNG 1 CẶP xu trước khi ép
                             # huỷ cả 2 xu của cặp đó — lưới an toàn chống vòng lặp vô
                             # hạn lý thuyết, xem docstring resolve_clash() bên dưới.


def resolve_clash(dice_a: int, dice_b: int, sanity_a: int, sanity_b: int,
                   level_a: int, level_b: int,
                   power_bonus_a: int = 0, power_bonus_b: int = 0,
                   rng: random.Random | None = None) -> dict:
    """Giải 1 lượt Clash bằng cách SO TỪNG CẶP XU 1-VS-1 — xem khối comment ngay phía
    trên hàm này để biết luật đầy đủ (ghép cặp theo min(dice_a, dice_b), xu dư của bên
    nhiều Coin hơn tự lật KHÔNG bị cản).

    `level_a`/`level_b` — ATK Level/DEF Level THẬT của mỗi bên (core/models.py::
    identity_atk_level()/identity_def_level()) — quyết định khoảng roll Power [0,
    level] của MỌI Coin bên đó trong suốt lượt Clash này (xem roll_coin()).

    Trả về:
        {
            "winner": "a" | "b" | "draw",
            "rounds": [ ... ],  # DANH SÁCH PHẲNG, ĐÚNG THỨ TỰ hiển thị UI — xem 2 dạng
                                 # entry bên dưới, TOÀN BỘ cặp (kể cả hoà tung lại) đi
                                 # TRƯỚC, rồi mới tới toàn bộ xu dư (nếu có).
            "pairs_count": int,       # số cặp ĐÃ ghép = min(dice_a, dice_b).
            "pairs_won_a": int,       # số cặp A thắng (Coin B vỡ).
            "pairs_won_b": int,       # số cặp B thắng.
            "extra_a": int,           # số xu DƯ của A (chỉ > 0 nếu dice_a > dice_b).
            "extra_b": int,           # số xu DƯ của B (chỉ > 0 nếu dice_b > dice_a).
            "total_power_a": int,     # tổng Power A cộng dồn (cặp thắng + xu dư).
            "total_power_b": int,     # tổng Power B cộng dồn (cặp thắng + xu dư).
            "remaining_a": int,       # = pairs_won_a + extra_a — số xu THẬT SỰ đã góp
                                       # Power cho A (GIỮ TÊN CŨ để 2 engine hiện có đọc
                                       # được mà không cần sửa gì, Ý NGHĨA đã đổi khác —
                                       # không còn là "xu sống sót của 1 cuộc chiến hao
                                       # mòn" như bản cũ).
            "remaining_b": int,       # tương tự remaining_a, cho B.
        }

    2 dạng entry trong "rounds":
        - {"kind": "pair", "pair_index": i, "coin_a": {...}, "coin_b": {...},
           "result": "a"|"b"|"tie"|"tie_forced"} — 1 lần lật của CẶP xu thứ i. "tie" có
          thể xuất hiện NHIỀU LẦN liên tiếp cho CÙNG 1 pair_index (mỗi lần hoà = 1 entry
          riêng, tung lại) trước khi tới entry quyết định (result khác "tie").
        - {"kind": "unopposed", "side": "a"|"b", "index": i, "coin": {...}} — 1 xu DƯ
          của bên có nhiều Coin hơn, lật ĐỘC LẬP không cần so với ai, Power LUÔN được
          cộng vào tổng của "side".

    ⚠️ AN TOÀN VÒNG LẶP: hoà LIÊN TIẾP của ĐÚNG 1 CẶP về lý thuyết có thể kéo dài (dù
    xác suất giảm theo cấp số nhân mỗi lần tung lại) — kẹp trần TIE_REROLL_SAFETY_CAP
    lần hoà liên tiếp; chạm trần thì ép huỷ CẢ 2 xu của cặp đó (result="tie_forced",
    KHÔNG bên nào được cộng Power cho cặp này) để Clash CHẮC CHẮN kết thúc — thực tế
    gần như không bao giờ chạm tới trần này.

    `dice_a`/`dice_b` <= 0 được kẹp về tối thiểu 0 (1 bên có 0 Coin nghĩa là MỌI Coin
    của bên kia đều là xu dư, tự thắng thẳng, không cần nơi gọi tự kiểm tra trước)."""
    dice_a = max(0, dice_a)
    dice_b = max(0, dice_b)
    pairs_count = min(dice_a, dice_b)
    extra_a = dice_a - pairs_count
    extra_b = dice_b - pairs_count

    rounds: list[dict] = []
    power_a = 0
    power_b = 0
    pairs_won_a = 0
    pairs_won_b = 0

    for pair_index in range(1, pairs_count + 1):
        consecutive_ties = 0
        while True:
            coin_a = roll_coin(level_a, sanity_a, power_bonus_a, rng)
            coin_b = roll_coin(level_b, sanity_b, power_bonus_b, rng)

            if coin_a["power"] > coin_b["power"]:
                result = "a"
            elif coin_b["power"] > coin_a["power"]:
                result = "b"
            else:
                consecutive_ties += 1
                result = "tie_forced" if consecutive_ties >= TIE_REROLL_SAFETY_CAP else "tie"

            rounds.append({
                "kind": "pair", "pair_index": pair_index,
                "coin_a": coin_a, "coin_b": coin_b, "result": result,
            })

            if result == "tie":
                continue  # 🔁 tung lại ĐÚNG cặp này, xu chưa mất, chưa sang cặp kế.
            break

        if result == "a":
            power_a += coin_a["power"]
            pairs_won_a += 1
        elif result == "b":
            power_b += coin_b["power"]
            pairs_won_b += 1
        # "tie_forced" -> ép huỷ CẢ 2 xu của cặp này, KHÔNG bên nào được cộng Power.

    for i in range(1, extra_a + 1):
        coin = roll_coin(level_a, sanity_a, power_bonus_a, rng)
        rounds.append({"kind": "unopposed", "side": "a", "index": i, "coin": coin})
        power_a += coin["power"]

    for i in range(1, extra_b + 1):
        coin = roll_coin(level_b, sanity_b, power_bonus_b, rng)
        rounds.append({"kind": "unopposed", "side": "b", "index": i, "coin": coin})
        power_b += coin["power"]

    if power_a > power_b:
        winner = "a"
    elif power_b > power_a:
        winner = "b"
    else:
        winner = "draw"

    return {
        "winner": winner,
        "rounds": rounds,
        "pairs_count": pairs_count,
        "pairs_won_a": pairs_won_a,
        "pairs_won_b": pairs_won_b,
        "extra_a": extra_a,
        "extra_b": extra_b,
        "total_power_a": power_a,
        "total_power_b": power_b,
        "remaining_a": pairs_won_a + extra_a,
        "remaining_b": pairs_won_b + extra_b,
    }


def clash_winner_power(clash_result: dict, side: str) -> int:
    """Tổng Power THẬT của `side` ("a"|"b") — chính `total_power_a`/`total_power_b` đã
    cộng dồn sẵn trong resolve_clash() (cặp đã thắng + xu dư không bị cản) — dùng làm
    SÁT THƯƠNG THẬT khi bên kia (thường là Block) thua Clash: "Sát thương gốc = Giá trị
    xúc xắc hiện tại của xu đó (Coin Power)", KHÔNG phải lấy nguyên dmg tổng đã roll từ
    đầu. Trả về 0 nếu `side` không phải bên thắng (winner khác `side`) hoặc "draw" —
    nơi gọi chỉ nên dùng hàm này SAU khi đã xác nhận `clash_result["winner"] == side`."""
    if clash_result.get("winner") != side:
        return 0
    key = "total_power_a" if side == "a" else "total_power_b"
    return clash_result.get(key, 0)


def clash_rounds_text(clash_result: dict, label_a: str = "A", label_b: str = "B") -> str:
    """1 dòng text tóm tắt TỪNG entry trong "rounds" của resolve_clash() — VD:
    'Cặp1: A P12/31 vs B P4/16 [A ăn] | Dư1: A P9/31 [không bị cản]' — dùng để chèn
    thẳng vào `logs`/embed (mỗi lượt combat vốn đã hiện qua `logs` -> embed
    description ở cogs/combat.py, xem docstring module này)."""
    parts = []
    for r in clash_result["rounds"]:
        if r["kind"] == "unopposed":
            side_label = label_a if r["side"] == "a" else label_b
            coin = r["coin"]
            parts.append(f"Dư{r['index']}: {side_label} P{coin['power']}/{coin['level']} [không bị cản]")
            continue
        pa, pb = r["coin_a"]["power"], r["coin_b"]["power"]
        la, lb = r["coin_a"]["level"], r["coin_b"]["level"]
        if r["result"] == "a":
            verdict = f"{label_a} ăn"
        elif r["result"] == "b":
            verdict = f"{label_b} ăn"
        elif r["result"] == "tie_forced":
            verdict = "hoà quá nhiều lần liên tiếp, ép huỷ cả 2 xu cặp này"
        else:
            verdict = "hoà, tung lại (không mất xu)"
        parts.append(
            f"Cặp{r['pair_index']}: {label_a} P{pa}/{la} vs "
            f"{label_b} P{pb}/{lb} [{verdict}]"
        )
    return " | ".join(parts)


# ---------------------------------------------------------------
# 5.5. NHÃN MỨC ĐỘ CHÊNH LỆCH CLASH (status label) — mượn ĐÚNG flavor text UI Clash
# gốc Limbus Company ("Dominating", "+26%"...) để mô tả rõ MỨC ĐỘ chênh lệch Power
# giữa 2 bên, THUẦN HIỂN THỊ (KHÔNG ảnh hưởng gì tới thắng/thua thật — winner vẫn
# tính bằng so Power ở resolve_clash() phía trên, hàm này chỉ mô tả LẠI kết quả đó
# cho dễ hình dung, giống game gốc thay vì chỉ nói "A > B" khô khan).
#
# ⚠️ ĐẶT Ở ĐÂY (core/coinflip.py), KHÔNG PHẢI cogs/combat.py — vì core/battle.py và
# core/dungeon_battle.py (2 engine PvP/Dungeon) đều cần gắn nhãn này thẳng vào dòng
# log "ĐỠ THÀNH CÔNG"/"ĐỠ TRƯỢT" (Block-vs-Skill Coin Clash), mà 2 module core đó
# KHÔNG được phép import ngược cogs/combat.py (cogs phụ thuộc core, không phải
# chiều ngược lại). cogs/combat.py giờ import lại ĐÚNG hàm này (KHÔNG tự định nghĩa
# bảng riêng nữa) để dùng cho embed round-by-round + lệnh xem trước `/nham` — chỉ
# 1 NGUỒN DUY NHẤT, tránh 2 nơi lệch ngưỡng nếu sau này có ai chỉnh 1 chỗ quên chỗ kia.
#
# ĐỐI XỨNG 2 CHIỀU — dùng được cho CẢ phía đang NHỈNH HƠN (ratio >= 1, 3 mốc trên)
# LẪN phía đang YẾU THẾ (ratio < 1, 2 mốc dưới): gọi với (power_self, power_opponent)
# của ĐÚNG bên muốn mô tả — bên THẮNG Clash sẽ luôn rơi vào 1 trong 3 mốc trên/Cân
# Bằng (không bao giờ ra Bất Lợi/Rất Bất Lợi vì power_self > power_opponent), còn
# bên THUA thì có thể rơi vào BẤT KỲ mốc nào trong 5 mốc, kể cả Rất Bất Lợi nếu
# chênh lệch quá lớn — đây chính là lý do dòng log "ĐỠ TRƯỢT" cần gọi hàm này với
# (power_của_bên_thua, power_của_bên_thắng) thay vì chỉ luôn khen bên thắng.
# Ngưỡng tỉ lệ (Power CỦA MÌNH / Power đối phương) LÀ ƯỚC LƯỢNG — chỉnh lại nếu thấy
# nhãn "nhảy" quá sớm/muộn so với cảm giác thực tế khi chơi.
# ---------------------------------------------------------------
CLASH_STATUS_THRESHOLDS: list[tuple[float, str]] = [
    (2.0, "🔥 Áp Đảo (Dominating)"),
    (1.5, "💪 Rất Lợi Thế"),
    (1.15, "🙂 Lợi Thế"),
    (1 / 1.15, "⚖️ Cân Bằng"),
    (0.5, "😟 Bất Lợi"),
    (0.0, "💀 Rất Bất Lợi"),
]


def clash_status_label(power_self: int, power_opponent: int) -> tuple[str, int]:
    """Trả về (nhãn trạng thái, %_chênh_lệch CÓ DẤU) so Power CỦA MÌNH với Power đối
    phương — dùng được cho CẢ 2 chiều (mình đang nhỉnh hơn LẪN đang yếu thế), xem
    giải thích đầy đủ ở khối comment ngay phía trên.

    % chênh lệch = (power_self - power_opponent) / max(power_opponent, 1) * 100 — DƯƠNG
    khi mình nhỉnh hơn, ÂM khi mình yếu thế, khớp đúng dấu +/- ở nơi hiển thị.

    Cả 2 Power <= 0 (hiếm, VD cả 2 xu đều Sấp không bonus) -> coi là Cân Bằng, tránh
    chia 0/0 vô nghĩa."""
    if power_self <= 0 and power_opponent <= 0:
        return "⚖️ Cân Bằng", 0
    ratio = float("inf") if power_opponent <= 0 else power_self / power_opponent
    pct = round((power_self - power_opponent) / max(power_opponent, 1) * 100)
    for threshold, label in CLASH_STATUS_THRESHOLDS:
        if ratio >= threshold:
            return label, pct
    return CLASH_STATUS_THRESHOLDS[-1][1], pct  # không nên tới được đây (threshold cuối = 0.0)


def clash_status_line(power_self: int, power_opponent: int) -> str:
    """Tiện ích gộp: '{nhãn} ({+/-}{pct}%)', VD '😟 Bất Lợi (-42%)' — dùng thẳng để
    nối vào dòng log ("... {clash_status_line(...)}") mà không cần nơi gọi tự format
    dấu +/- riêng (dễ quên dấu + cho số dương)."""
    label, pct = clash_status_label(power_self, power_opponent)
    sign = "+" if pct >= 0 else ""
    return f"{label} ({sign}{pct}%)"


# ---------------------------------------------------------------
# 6. STAGGER THRESHOLD 75% / 50% / 25% Max HP — mỗi mốc nổ ĐÚNG 1 LẦN/trận (khớp yêu
# cầu đã chốt), KHÁC HẲN Stagger hiện có ở core/coin_types.py/2 engine (Stagger đó gắn
# với việc PHÁ vỡ Block bằng Skill/EGO mạnh hơn — xem guide.py mục 6️⃣, module này
# KHÔNG đụng gì tới cơ chế đó, chỉ là 1 lớp cảnh báo/hiệu ứng RIÊNG theo % HP tụt qua).
# ---------------------------------------------------------------
STAGGER_HP_THRESHOLDS = [0.75, 0.50, 0.25]  # % Max HP, kiểm tra CAO -> THẤP.


def check_stagger_thresholds(player: dict, hp_before: int, hp_after: int, max_hp: int) -> list[float]:
    """Kiểm tra 1 cú đánh vừa khiến HP của `player` tụt từ `hp_before` -> `hp_after`
    (max_hp không đổi trong 1 trận) có xuyên qua 1 hoặc nhiều mốc STAGGER_HP_THRESHOLDS
    hay không. MỖI mốc chỉ tính ĐÚNG 1 LẦN trong SUỐT trận — đã kích hoạt rồi thì dù
    HP có hồi lên lại rồi tụt qua mốc đó LẦN NỮA cũng KHÔNG tính thêm (lưu ở
    `player["stagger_thresholds_hit"]`, 1 list các threshold ĐÃ kích hoạt — dùng list
    thay vì set để an toàn serialize JSON nếu `player` từng bị lỡ persist, giống quy
    ước list ở nơi khác trong dự án thay vì set/tuple).

    Trả về list các threshold (con số trong STAGGER_HP_THRESHOLDS) VỪA bị xuyên qua LẦN
    ĐẦU TIÊN ở cú đánh này, sắp CAO -> THẤP (VD [0.75, 0.50] nếu 1 đòn chí mạng xuyên
    thẳng qua cả 2 mốc cùng lúc) — rỗng nếu không mốc nào mới. Nơi gọi (Bước 3, wiring
    vào 2 engine) tự quyết định hiệu ứng thật (embed cảnh báo, buff/debuff...) khi list
    không rỗng, hàm này KHÔNG tự áp gì lên `player` ngoài việc đánh dấu đã kích hoạt.

    An toàn trả về [] nếu `max_hp` <= 0 (dữ liệu lỗi, không chia cho 0) hoặc HP không
    hề giảm (`hp_after` >= `hp_before`, VD hồi máu — threshold chỉ tính khi TỤT qua)."""
    if max_hp <= 0 or hp_after >= hp_before:
        return []

    hit_before: list[float] = player.setdefault("stagger_thresholds_hit", [])
    before_pct = hp_before / max_hp
    after_pct = max(0, hp_after) / max_hp

    # 🎚️ Dịch ngưỡng (Rien: "Lower/Raise Stagger Threshold by N") — status["stagger_mod"] tính bằng ĐIỂM % Max HP
    # (âm = ngưỡng thấp hơn = khó Stagger hơn), kẹp trong [5%, 95%]. Mốc vẫn ĐỊNH DANH theo giá trị gốc
    # (0.75/0.50/0.25) để cờ "đã kích hoạt" và nơi gọi (hiện chữ %) không đổi.
    shift = ((player.get("status") or {}).get("stagger_mod", 0) or 0) / 100.0
    newly_hit = [
        threshold for threshold in STAGGER_HP_THRESHOLDS
        if threshold not in hit_before
        and before_pct > min(0.95, max(0.05, threshold + shift)) >= after_pct
    ]
    hit_before.extend(newly_hit)
    return newly_hit


def reset_stagger_thresholds(player: dict) -> None:
    """[Dùng lúc dựng player MỚI đầu trận, hoặc hồi sinh/thay Fixer AFK giữa Dungeon]
    Xoá sạch cờ đã kích hoạt — KHÔNG gọi hàm này giữa trận nếu chỉ muốn hồi HP thường
    (hồi máu không tự mở khoá lại mốc cũ, xem docstring check_stagger_thresholds())."""
    player["stagger_thresholds_hit"] = []


# ---------------------------------------------------------------
# 7. TÁCH CẢNH 1v1 RIÊNG KHI ĐI TEAM (Dungeon/Apoc, dùng chung dungeon_battle.py) — Solo
# LUÔN 100% (Abram xác nhận rõ ràng), Team chỉ 25% (con số đã chốt). ⚠️ core/battle.py
# (World Corrosion Battle) KHÔNG dùng hàm này — luôn đúng 1 mục tiêu, không có khái
# niệm "tách cảnh" (xem docstring khối BƯỚC 2 ở đầu file).
# ---------------------------------------------------------------
TEAM_CLASH_SPLIT_SCENE_CHANCE = 0.25  # Đi Team: 25% tách cảnh 1v1 riêng. Solo: 100% cố định (không roll).


def roll_team_split_scene(is_solo: bool, rng: random.Random | None = None) -> bool:
    """True nếu Clash/Skill-vs-Skill lần này được TÁCH thành 1 cảnh 1v1 riêng (nơi gọi
    tự build 1 embed Clash riêng biệt, đầy đủ round-by-round) thay vì GỘP CHUNG vào log
    chung của cả turn (nhiều cặp đấu cùng lúc dồn vào 1 embed, chỉ hiện kết quả cuối).

    `is_solo` — True nếu người chơi đủ 12 ô mở khoá (đi 1 mình, không có đồng đội nào
    khác đang tham chiến cùng lượt) -> LUÔN trả True (100%, KHÔNG roll gì, khớp đúng
    lời Abram "khi đó cảnh 1 vs 1 hiện ra có tỉ lệ là 100%"). False (đi Team, có đồng
    đội khác cùng tham chiến) -> roll TEAM_CLASH_SPLIT_SCENE_CHANCE (25%)."""
    if is_solo:
        return True
    roll = rng.random() if rng is not None else random.random()
    return roll < TEAM_CLASH_SPLIT_SCENE_CHANCE


# ---------------------------------------------------------------
# TỰ KIỂM (chạy `python core/coinflip.py` để xem nhanh vài mốc Sanity tiêu biểu — không
# phải bộ test chính thức, chỉ để sanity-check công thức bằng mắt trước khi wiring).
# ---------------------------------------------------------------
if __name__ == "__main__":
    for sp in (-45, -20, 0, 20, 45):
        print(f"Sanity {sp:+d} -> Level multiplier x{sanity_level_multiplier(sp):.2f}")

    print()
    rolls = roll_coins(4, level=31, sanity=30, power_bonus=1)
    for i, r in enumerate(rolls, 1):
        print(f"Coin {i}: Power {r['power']}/{r['level']} (base_level={r['base_level']}, x{r['sanity_multiplier']:.2f} Sanity)")
    print(f"Tổng Power: {total_power(rolls)}")

    print()
    print("--- Demo Sin Resonance streak (3 lượt Skill cùng hệ Gloom liên tiếp) ---")
    prev_sin, streak = None, 0
    for turn, sin_this_turn in enumerate(["gloom", "gloom", "gloom", "wrath"], 1):
        streak = sin_streak_after_use(prev_sin, streak, sin_this_turn)
        bonus = sin_resonance_power_bonus(streak)
        print(f"Lượt {turn}: dùng Skill hệ {sin_this_turn} -> streak={streak}, +{bonus} Power/Coin")
        prev_sin = sin_this_turn

    print()
    print("--- Demo resolve_clash() — A: 4 Dice Lv40, Sanity +30 | B: 2 Dice Lv24, Sanity -10 ---")
    clash = resolve_clash(dice_a=4, dice_b=2, sanity_a=30, sanity_b=-10, level_a=40, level_b=24)
    for r in clash["rounds"]:
        if r["kind"] == "unopposed":
            print(f"  Dư {r['side']}#{r['index']}: P{r['coin']['power']}/{r['coin']['level']} — không bị cản")
        else:
            print(f"  Cặp {r['pair_index']}: A P{r['coin_a']['power']}/{r['coin_a']['level']} vs B P{r['coin_b']['power']}/{r['coin_b']['level']} -> {r['result']}")
    print(
        f"Kết quả: {clash['winner']} thắng — Tổng Power A={clash['total_power_a']} "
        f"(remaining_a={clash['remaining_a']}), Tổng Power B={clash['total_power_b']} "
        f"(remaining_b={clash['remaining_b']})"
    )

    print()
    print("--- Demo check_stagger_thresholds() — HP 100 -> 40 -> 10 (Max HP 100) ---")
    dummy_player: dict = {}
    print("Đòn 1 (100 -> 40):", check_stagger_thresholds(dummy_player, 100, 40, 100))
    print("Đòn 2 (40 -> 10):", check_stagger_thresholds(dummy_player, 40, 10, 100))
    print("Đòn 3 (10 -> 5, không mốc mới):", check_stagger_thresholds(dummy_player, 10, 5, 100))
    _p = {"status": {"stagger_mod": -15}}  # ngưỡng 75% -> 60%: đòn 100 -> 70 KHÔNG xuyên, 70 -> 55 xuyên
    assert check_stagger_thresholds(_p, 100, 70, 100) == [] and check_stagger_thresholds(_p, 70, 55, 100) == [0.75]

    print()
    print("--- Demo roll_team_split_scene() — Solo luôn True, Team ~25% qua 20 lần thử ---")
    print("Solo:", [roll_team_split_scene(is_solo=True) for _ in range(5)])
    team_hits = sum(roll_team_split_scene(is_solo=False) for _ in range(20))
    print(f"Team: {team_hits}/20 lần tách cảnh riêng")