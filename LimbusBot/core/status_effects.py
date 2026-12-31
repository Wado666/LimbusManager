"""core/status_effects.py

Engine THUẦN PYTHON (KHÔNG import discord) cho 13 Status Effects trong board Trello
"Status Effects (Hiệu Ứng Đặc Biệt)":

    Freeze, Fragile, Power, Heal, Follow-Up, Mang (望), Shin (心),
    Bleed, Burn, Sink, Rupture, Tremor, Poison

⚠️ NGUỒN SỰ THẬT: 5 hiệu ứng có mô tả RÕ trên Trello được cài ĐÚNG 1:1 theo text thẻ
(xem docstring từng hàm, trích nguyên văn tiếng Việt của bạn):
    - Freeze   : "Bị Stun 1 Turn Nếu Dính Freeze"
    - Fragile  : "Bạn Bị Nhận Thêm 10% Sát Thương Từ Attack Và Skill"
    - Power    : "Kỹ Năng Tiếp Theo Của Bạn Gây Thêm 10% Sát Thương Với Mỗi Stack Power
                  Mà Bạn Có (Max 10 Stacks)"
    - Heal     : "Khi Có Heal Effect Bạn Sẽ Hồi 10% HP Cho Mỗi Stack Bạn Có (Max 5 Stacks)"
    - Shin (心) : "Khi Có Shin, Người Chơi Sẽ Luôn Roll Ra Max Giá Trị Khi Dùng
                  /block /attack /skill"
    - Follow-Up: cơ chế MỞ KHOÁ 1 số Skill "Follow-Up" sau khi thi triển 1 Skill nhất
                 định (thẻ Trello dẫn ví dụ Heishou Pack Adept Skill 4) — mỗi Identity
                 tự khai báo qua egos.py/identities.py Skill nào GIVE follow-up và Skill
                 nào CẦN follow-up để dùng được, engine chỉ giữ cờ has_follow_up.

⚠️ 6 hiệu ứng KHÔNG có mô tả cơ chế trên Trello lúc lấy dữ liệu:
    - Mang (望): thẻ Trello ghi rõ "Gây Sát Thương Chí Mạng (x2 Dmg)" kèm dòng "Tạm Thời
      Chưa Nghĩ Ra Code T_T — SOON". ✅ ĐÃ CHỐT ĐIỀU KIỆN (phiên cập nhật này): gain_mang()
      được gọi qua data/status_kit.py::RIEN_KIT["on_ego"] (Rien tung EGO trúng đích -> +1
      stack Mang cho chính nó, 100%, không giới hạn trần stack), và consume_mang_crit()
      được gọi TỰ ĐỘNG ở đúng lượt Attack/Skill kế tiếp của chủ stack trong CẢ
      core/battle.py (roll_attack()/use_skill()) LẪN core/dungeon_battle.py
      (roll_attack()/roll_skill()/generate_ai_actions()) — xem comment "望 Mang" ở từng
      hàm đó. 2 hàm gain_mang()/consume_mang_crit() bên dưới GIỮ NGUYÊN chữ ký (không đổi
      gì) — chỉ khác là giờ đã có nơi gọi tới thật, không còn là hàm tiện ích nằm chờ.
    - Burn, Bleed: ĐÃ tồn tại sẵn trong models.py/battle.py/dungeon_battle.py trước khi
      có module này (status["burn"], status["bleed"]) — giữ NGUYÊN quy tắc cũ (1 stack =
      1 dmg/lượt, tự giảm 1 sau mỗi lần tick, khớp đúng "1 Bleed = 1 Damage" của Trello)
      để KHÔNG phá vỡ số liệu đã cân bằng sẵn. Module này chỉ BỌC LẠI 2 hiệu ứng đó qua
      cùng 1 API thống nhất với 11 hiệu ứng còn lại (xem tick_all_dots()), không đổi
      công thức.
    - Sink, Rupture, Tremor: thẻ Trello để trống mô tả. Cài theo đúng tinh thần cơ chế
      gốc trong Library of Ruina/Limbus Company (dạng "tích lũy rồi bùng nổ ở ngưỡng",
      KHÁC với Bleed/Burn dạng "tick đều mỗi lượt") — xem hằng số *_BURST_THRESHOLD bên
      dưới. Đây là GIẢ ĐỊNH (ASSUMPTION), chỉnh trực tiếp hằng số nếu cần cân bằng lại.
    - Poison: thẻ Trello để trống mô tả. Cài dạng tick đều mỗi lượt giống Bleed/Burn
      (1 stack = 1 dmg/lượt) nhưng KHÔNG tự giảm stack (Độc thường "bám dai" hơn Chảy
      Máu/Bỏng trong đa số game) — cũng là GIẢ ĐỊNH, chỉnh POISON_DECAY_PER_TURN nếu
      muốn nó tự hết theo thời gian.

📦 CÁCH DÙNG (tích hợp vào battle.py / dungeon_battle.py):
    1. Thay MỌI chỗ `container.setdefault("status", {"burn": 0, "bleed": 0, "tremor": 0})`
       bằng `ensure_status(container)` — an toàn 100%, tự bổ sung đủ 13 key mới vào
       dict "status" cũ (kể cả dict đã tồn tại từ trước/đã lưu trong save_state.json),
       KHÔNG xóa hay reset bất kỳ giá trị burn/bleed/tremor nào đang có.
    2. Ở đúng chỗ đang gọi `_process_dot()`/tương đương mỗi đầu lượt, gọi thêm
       `tick_all_dots(entity, logs)` — hàm này tự xử lý ĐỦ 6 hiệu ứng dạng DoT/burst
       (Burn, Bleed, Poison, Rupture, Tremor, Sink) theo đúng thứ tự, tự lo hp -= dmg,
       tự append log, tự return sớm nếu entity đã chết giữa chừng.
    3. Trước khi roll dmg Attack/Block/Skill, gọi `roll_with_shin(entity_status, low,
       high)` thay cho `random.randint(low, high)` trực tiếp, để tự động ép giá trị max
       khi Shin đang hoạt động.
    4. Trước khi cộng dmg vào damage nhận của mục tiêu (Attack/Skill), nhân thêm
       `fragile_multiplier(target_status)`.
    5. Trước khi roll dmg Skill của người tấn công, cộng thêm
       `consume_power_bonus(attacker_status, base_dmg)` (hàm tự trả dmg đã cộng bonus
       VÀ tự reset Power về 0 — đúng nghĩa "Kỹ Năng TIẾP THEO").
    6. Ở đầu lượt (trước khi cho phép hành động), gọi `is_stunned_by_freeze(status)` —
       True thì bỏ qua lượt hành động của entity đó, y hệt cách check Panic/Choáng đã
       có sẵn trong battle.py/dungeon_battle.py.
"""
import math
import random

# =================================================================
# 0. STATUS DICT THỐNG NHẤT — tương thích ngược với {"burn","bleed","tremor"} cũ
# =================================================================
DEFAULT_STATUS_KEYS: dict = {
    # --- DoT / burst (6 hiệu ứng gây sát thương theo lượt) ---
    "burn": 0,          # Bỏng — ĐÃ CÓ TỪ TRƯỚC, giữ nguyên công thức cũ.
    "bleed": 0,         # Chảy Máu — ĐÃ CÓ TỪ TRƯỚC, giữ nguyên công thức cũ ("1 Bleed = 1 Dmg").
    "poison": 0,        # Độc — MỚI, tick đều, không tự giảm (xem POISON_DECAY_PER_TURN).
    "rupture": 0,       # Rách Da — MỚI, tick theo %Max HP, có trần stack (xem RUPTURE_CAP_STACKS).
    "tremor": 0,        # Chấn Động — MỚI, tích lũy rồi bùng nổ ở ngưỡng (xem TREMOR_BURST_THRESHOLD).
    "sink": 0,          # Sinking POTENCY — SP cố định mất mỗi lần bị đánh (xem sinking_hit()).
    "sink_count": 0,    # Sinking COUNT — còn bao nhiêu lần bị đánh Sinking còn hiệu lực.
    # --- Buff/debuff không gây sát thương trực tiếp ---
    "fragile_turns": 0, # Dễ Vỡ — còn bao nhiêu lượt đang chịu +10% dmg từ Attack/Skill.
    "power": 0,         # Sức Mạnh — số stack chờ cộng %dmg vào Skill KẾ TIẾP (max 10).
    "heal_stack": 0,    # Hồi Phục — số stack chờ 1 "Heal Effect" kích hoạt (max 5).
    "freeze_turns": 0,  # Đóng Băng — còn bao nhiêu lượt bị Stun (Trello: dính Freeze = Stun 1 Turn).
    "follow_up": False, # Đã mở khóa Skill Follow-Up cho lượt kế tiếp hay chưa.
    "mang": 0,          # 望 — CHƯA CÓ ĐIỀU KIỆN KÍCH HOẠT CHÍNH THỨC, xem docstring đầu file.
    "shin_turns": 0,    # 心 — còn bao nhiêu lượt luôn roll ra giá trị MAX cho block/attack/skill.
    "shin_permanent": False,  # 心 — Shin VĨNH VIỄN (không hết theo lượt), xem apply_shin(permanent=True).
    # --- MỚI (khung mở rộng cho House of Spiders — core/house_of_spiders.py) ---
    "defense_level": 0,  # Defense Level — chỉ số CỘNG DỒN VĨNH VIỄN, +%Block (mục 14 bên dưới).
    "shield": 0,          # Shield — kho hấp thụ dmg trực tiếp, trừ trước khi chạm HP (mục 15).
    "crit_dmg_up": 0,     # Crit DMG Up — stack cộng thêm %dmg Crit, độc lập Poise (mục 16).
    # --- MỚI: Power Up/Down, Damage Up "next turn" (mục 17) + dịch ngưỡng Stagger (Rien) ---
    "pwr_up": 0, "pwr_down": 0, "dmg_up": 0, "frag_pot": 0, "next_frag_pot": 0,                  # đang HIỆU LỰC trong lượt này
    "next_pwr_up": 0, "next_pwr_down": 0, "next_dmg_up": 0,   # xếp hàng, thành hiệu lực ở đầu lượt SAU
    "charge_pot": 0, "charge_cnt": 0,   # Charge (Potency/Count) — mục 18; Count dùng cho Support Passive của QoH
    "stagger_mod": 0,     # tổng dịch ngưỡng Stagger (điểm % Max HP, core/coinflip.py đọc — mục 17)
}


# =================================================================
# 18. CHARGE (Potency / Count) — theo wiki Limbus: tài nguyên Potency + Count, KHÔNG tự giảm theo lượt (chỉ bị tiêu bởi skill/passive).
#     ⚠️ Trần 99/99 là số TỰ ĐẶT (wiki không ghi trong nguồn bạn gửi) — sửa CHARGE_MAX_* nếu biết số thật.
#     "Love/Hate" của QoH là Charge ĐỘC LẬP (Unique Charge, Count tối đa 20, tự -1 mỗi cuối lượt) — nằm riêng ở core/qoh_state.py.
# =================================================================
CHARGE_MAX_POTENCY = 99
CHARGE_MAX_COUNT = 99


def gain_charge(status: dict, potency: int = 0, count: int = 0) -> tuple[int, int]:
    """Cộng Charge. Trả (Potency, Count) mới. Số âm (giảm Charge) được kẹp ở 0."""
    status["charge_pot"] = max(0, min(CHARGE_MAX_POTENCY, int(status.get("charge_pot", 0)) + int(potency)))
    status["charge_cnt"] = max(0, min(CHARGE_MAX_COUNT, int(status.get("charge_cnt", 0)) + int(count)))
    return status["charge_pot"], status["charge_cnt"]


def charge_count(status: dict) -> int:
    return int(status.get("charge_cnt", 0))


def consume_charge(status: dict, count: int) -> bool:
    """Tiêu đúng `count` Charge Count nếu đủ (True), không đủ thì không đổi gì (False). Hết Count -> Potency về 0."""
    count = int(count)
    if count <= 0 or charge_count(status) < count:
        return False
    status["charge_cnt"] -= count
    if status["charge_cnt"] == 0:
        status["charge_pot"] = 0
    return True


def ensure_status(container: dict) -> dict:
    """Lấy (hoặc tạo mới) dict 'status' của `container` (player dict hoặc enemy dict),
    tự bổ sung đủ 13 key ở DEFAULT_STATUS_KEYS nếu thiếu — KHÔNG đụng vào giá trị đã có
    sẵn (kể cả dict cũ chỉ có đúng 3 key {"burn","bleed","tremor"} từ trước khi có module
    này, hoặc dict đã persist trong save_state.json qua nhiều bản trước).

    Dùng hàm này THAY CHO mọi chỗ đang viết:
        container.setdefault("status", {"burn": 0, "bleed": 0, "tremor": 0})
    """
    status = container.setdefault("status", {})
    for key, default in DEFAULT_STATUS_KEYS.items():
        status.setdefault(key, default)
    return status


# =================================================================
# 1. FREEZE — "Bị Stun 1 Turn Nếu Dính Freeze"
# =================================================================
FREEZE_STUN_TURNS = 1


def apply_freeze(status: dict, turns: int = FREEZE_STUN_TURNS) -> None:
    """Dính Freeze -> Stun đúng `turns` lượt (mặc định 1, đúng text Trello). Nếu đang
    Freeze sẵn, KHÔNG cộng dồn thời lượng — chỉ làm mới về `turns` (Stun không stack
    dài thêm, tránh khóa chân vĩnh viễn nếu bị Freeze liên tục)."""
    status["freeze_turns"] = max(status.get("freeze_turns", 0), turns)


def is_stunned_by_freeze(status: dict) -> bool:
    """True nếu entity ĐANG bị Stun do Freeze ở lượt này."""
    return status.get("freeze_turns", 0) > 0


def tick_freeze(status: dict) -> bool:
    """Gọi ở CUỐI lượt (sau khi đã kiểm tra is_stunned_by_freeze() để chặn hành động
    lượt này) để giảm dần thời lượng Stun. Trả về True nếu Freeze vừa hết hẳn."""
    if status.get("freeze_turns", 0) <= 0:
        return False
    status["freeze_turns"] -= 1
    return status["freeze_turns"] == 0


# =================================================================
# 2. FRAGILE — "Bạn Bị Nhận Thêm 10% Sát Thương Từ Attack Và Skill"
# =================================================================
FRAGILE_DAMAGE_TAKEN_BONUS = 0.10  # +10%, KHÔNG stack (Trello không nhắc số stack).
FRAGILE_DEFAULT_TURNS = 3          # Trello không ghi thời lượng — mặc định 3 lượt, tự chỉnh nếu cần.


def apply_fragile(status: dict, turns: int = FRAGILE_DEFAULT_TURNS) -> None:
    status["fragile_turns"] = max(status.get("fragile_turns", 0), turns)


def is_fragile(status: dict) -> bool:
    return status.get("fragile_turns", 0) > 0


def fragile_multiplier(status: dict) -> float:
    """Nhân thẳng vào dmg mà mục tiêu (chủ của `status`) SẮP NHẬN từ 1 đòn Attack hoặc
    Skill: `dmg = round(dmg * fragile_multiplier(target_status))`. Trả 1.0 (không đổi)
    nếu không đang Fragile."""
    # Fragile theo wiki (Status Effects): "Take +(X*10)% damage this turn (Max 100%)" — X = `frag_pot`, xếp hàng bằng
    # queue_next_turn(st, "fragile", X) cho "next turn" (kit Rien). Cộng với Fragile cũ (+10%/N lượt) từ nguồn khác.
    pot = min(NEXT_TURN_MAX_STACKS, max(0, int(status.get("frag_pot", 0))))
    return 1.0 + (FRAGILE_DAMAGE_TAKEN_BONUS if is_fragile(status) else 0.0) + 0.10 * pot


def tick_fragile(status: dict) -> None:
    """Gọi mỗi đầu/cuối lượt để giảm dần thời lượng Fragile."""
    if status.get("fragile_turns", 0) > 0:
        status["fragile_turns"] -= 1


# =================================================================
# 3. POWER — "Kỹ Năng Tiếp Theo Gây Thêm 10%/Stack (Max 10 Stacks)"
# =================================================================
POWER_DMG_BONUS_PER_STACK = 0.10
POWER_MAX_STACKS = 10


def gain_power(status: dict, amount: int = 1) -> int:
    """Cộng thêm `amount` stack Power, chặn trần POWER_MAX_STACKS. Trả về stack HIỆN TẠI
    sau khi cộng."""
    status["power"] = min(POWER_MAX_STACKS, status.get("power", 0) + amount)
    return status["power"]


def consume_power_bonus(status: dict, base_dmg: int) -> int:
    """Gọi ĐÚNG lúc tính dmg của Skill KẾ TIẾP (skill đầu tiên dùng sau khi có Power) —
    cộng thêm `base_dmg * 10% * số_stack` rồi RESET Power về 0 (đúng nghĩa "Kỹ Năng Tiếp
    Theo" — chỉ ăn 1 lần duy nhất, không áp dụng cho Skill sau đó nữa trừ khi có Power
    mới). Trả về dmg đã cộng bonus (làm tròn xuống)."""
    stacks = status.get("power", 0)
    if stacks <= 0:
        return base_dmg
    bonus = math.floor(base_dmg * POWER_DMG_BONUS_PER_STACK * stacks)
    status["power"] = 0
    return base_dmg + bonus


# =================================================================
# 4. HEAL — "Khi Có Heal Effect, Hồi 10%HP/Stack (Max 5 Stacks)"
# =================================================================
HEAL_PERCENT_PER_STACK = 0.10
HEAL_MAX_STACKS = 5


def gain_heal_stack(status: dict, amount: int = 1) -> int:
    status["heal_stack"] = min(HEAL_MAX_STACKS, status.get("heal_stack", 0) + amount)
    return status["heal_stack"]


def trigger_heal(status: dict, entity: dict) -> int:
    """Kích hoạt 1 'Heal Effect' — hồi `10% * số_stack` Max HP cho `entity` (dict có key
    'hp'/'max_hp'), RESET heal_stack về 0 (mỗi lần trigger tiêu thụ HẾT stack đang có,
    khớp đúng nghĩa 'khi có Heal Effect... cho mỗi stack bạn có'). Trả về lượng HP vừa
    hồi (0 nếu không có stack nào hoặc entity đã chết — không hồi máu người đã gục ngã)."""
    stacks = status.get("heal_stack", 0)
    max_hp = entity.get("max_hp", 0)
    if stacks <= 0 or entity.get("hp", 0) <= 0 or max_hp <= 0:
        status["heal_stack"] = 0
        return 0
    heal_amount = math.floor(max_hp * HEAL_PERCENT_PER_STACK * stacks)
    entity["hp"] = min(max_hp, entity["hp"] + heal_amount)
    status["heal_stack"] = 0
    return heal_amount


# =================================================================
# 5. FOLLOW-UP — mở khóa Skill Follow-Up sau khi thi triển 1 Skill nhất định
# =================================================================
def grant_follow_up(status: dict) -> None:
    """Gọi ngay sau khi 1 Skill được khai báo là 'skill mở Follow-Up' (tự khai báo theo
    từng Identity ở egos.py/identities.py, VD Heishou Pack Adept Skill 4) vừa được dùng
    thành công."""
    status["follow_up"] = True


def has_follow_up(status: dict) -> bool:
    """Cog dùng để quyết định có cho phép người chơi gõ đúng tên/chỉ số Skill Follow-Up
    riêng của Identity đó hay không (Skill Follow-Up nên bị chặn nếu has_follow_up() ==
    False, y hệt cách Skill Ăn Mòn bị chặn nếu chưa is_corrupted)."""
    return bool(status.get("follow_up", False))


def consume_follow_up(status: dict) -> None:
    """Gọi ngay sau khi Skill Follow-Up đã được dùng — chỉ dùng được ĐÚNG 1 lần cho mỗi
    lần mở khóa, không tồn tại xuyên nhiều lượt."""
    status["follow_up"] = False


# =================================================================
# 6. MANG (望) — "Gây Sát Thương Chí Mạng (x2 Dmg)" — ⚠️ CHƯA CHỐT ĐIỀU KIỆN KÍCH HOẠT
# =================================================================
# Trello: "Tạm Thời Chưa Nghĩ Ra Code T_T — SOON". 2 hàm dưới đây làm sẵn phần DUY NHẤT
# đã rõ ràng trên thẻ (nhân đôi dmg khi tiêu thụ) để khi bạn chốt xong ĐIỀU KIỆN kích
# hoạt (skill nào cho stack Mang? có giới hạn stack không? tự động proc theo % hay
# phải chủ động dùng?) thì chỉ cần gọi 2 hàm này ở đúng chỗ, KHÔNG cần viết lại cơ chế
# nhân dmg từ đầu. HIỆN TẠI KHÔNG có Identity/Skill nào gán stack Mang (chưa gọi
# gain_mang() ở đâu) nên hiệu ứng này TỒN TẠI trong engine nhưng CHƯA hoạt động trong
# gameplay thật — an toàn 100%, không ảnh hưởng gì tới trận đấu cho tới khi bạn tự bật.
MANG_CRIT_MULTIPLIER = 2.0


def gain_mang(status: dict, amount: int = 1) -> int:
    status["mang"] = status.get("mang", 0) + amount
    return status["mang"]


def consume_mang_crit(status: dict, dmg: int) -> tuple[int, bool]:
    """Nếu đang có stack Mang (>0) -> tiêu thụ 1 stack, nhân đôi `dmg`, trả về
    (dmg_x2, True). Không có stack -> trả về (dmg, False) không đổi gì."""
    if status.get("mang", 0) > 0:
        status["mang"] -= 1
        return math.floor(dmg * MANG_CRIT_MULTIPLIER), True
    return dmg, False


# =================================================================
# 7. SHIN (心) — "Luôn Roll Ra Max Giá Trị Khi Dùng /block /attack /skill"
#
# ⚠️ BẢN VÁ NÀY (round 2, theo yêu cầu làm nốt phần còn thiếu):
#   1. +10% dmg Chí Mạng (Crit) — models.py::roll_poise_crit().
#   2. -20% sát thương NHẬN VÀO — shin_damage_reduction_multiplier()/
#      incoming_damage_multiplier() bên dưới, GIẢN LƯỢC áp cho MỌI nguồn sát thương
#      (game gốc CHỈ giảm dmg từ đòn Unbreakable/Unopposed — engine không track được
#      loại Coin của đòn ĐANG TỚI tại điểm cộng/trừ HP, xem incoming_damage_multiplier()).
#   3. VĨNH VIỄN thật (KHÔNG còn giả lập bằng 99 lượt) — status["shin_permanent"], xem
#      apply_shin(permanent=True)/is_shin_active() bên dưới. Chỉ Ryōshū (Blade of the
#      House of Spiders) dùng permanent=True (core/battle.py, core/dungeon_battle.py);
#      Rien (data/status_kit.py::RIEN_KIT, turns=2) vẫn giữ Shin CÓ HẠN như cũ, vì Shin
#      của Rien không phải "Dihui Star" thật, chỉ là suy đoán narrative (xem status_kit.py).
#   4. +2 Haste — GIẢN LƯỢC: bot không có hệ turn-order/initiative thật, NHƯNG có 1 cơ
#      chế tương đương "Lượt Tốc Độ" (get_speed_percent(): mỗi 1 điểm Speed = 5% cơ hội
#      nhận thêm 1 Lượt EXTRA/turn — battle.py::_roll_speed_bonus_turns()) — quy đổi
#      "+2 Haste" -> +2 điểm Speed -> +10 điểm % cộng thẳng vào tỉ lệ roll đó, xem
#      SHIN_HASTE_EXTRA_TURN_PERCENT. ⚠️ CHỈ áp dụng được ở PvP (battle.py) — Dungeon
#      (dungeon_battle.py) KHÔNG có cơ chế Lượt Tốc Độ này (nhiều quái + nhiều đồng đội
#      khiến "1 lượt extra đơn phương" không rõ nghĩa để mô phỏng), nên Haste của Shin
#      KHÔNG có tác dụng gì trong Dungeon.
#   5. Tăng Poise Potency/Count — GIẢN LƯỢC: quy đổi thành +1 Poise Stack MỖI HÀNH ĐỘNG
#      (gấp đôi gain_per_action mặc định của Ryōshū, 1 -> 2) khi đang Shin — xem
#      SHIN_POISE_GAIN_BONUS, wire ở models.py::gain_poise(). KHÔNG đổi max_stack (trần
#      Stack Poise) để tránh hiển thị "x/N" ở /result vượt quá N (get_poise_max_stack()
#      vẫn tra tĩnh theo Identity, không biết Shin đang bật hay không).
# =================================================================
SHIN_DEFAULT_TURNS = 3  # Trello không ghi thời lượng — mặc định 3 lượt, tự chỉnh nếu cần.
SHIN_CRIT_DMG_BONUS = 0.10       # +10% dmg Crit khi đang Shin (khớp thật) — models.py::roll_poise_crit().
SHIN_DAMAGE_TAKEN_REDUCTION = 0.20  # -20% dmg nhận khi đang Shin (GIẢN LƯỢC, xem ghi chú trên).
SHIN_HASTE_EXTRA_TURN_PERCENT = 10  # +2 Haste quy đổi -> +10 điểm % Lượt Tốc Độ (battle.py, CHỈ PvP).
SHIN_POISE_GAIN_BONUS = 1           # +1 Stack Poise/hành động khi đang Shin (models.py::gain_poise()).


def apply_shin(status: dict, turns: int = SHIN_DEFAULT_TURNS, permanent: bool = False) -> None:
    """Gắn Shin cho `status`. `permanent=True` -> Shin KHÔNG BAO GIỜ tự hết (đúng bản
    chất thật "vĩnh viễn tới hết trận" của Shin - Dihui Star, dùng cho Ryōshū) — 1 khi
    đã bật `shin_permanent`, `turns`/tick_shin() không còn ý nghĩa gì với is_shin_active()
    nữa (xem hàm đó), CHỈ hết khi bị 1 hiệu ứng khác chủ động gỡ (hiện chưa có cơ chế
    gỡ Shin nào trong engine, nên trên thực tế permanent = tới hết trận, khớp thật).
    `permanent=False` (mặc định) giữ NGUYÊN hành vi cũ (buff có hạn `turns` lượt, cộng
    dồn kiểu max() nếu gọi lại khi đang có sẵn) — dùng cho Rien (turns=2)."""
    if permanent:
        status["shin_permanent"] = True
        return
    status["shin_turns"] = max(status.get("shin_turns", 0), turns)


def is_shin_active(status: dict) -> bool:
    return status.get("shin_permanent", False) or status.get("shin_turns", 0) > 0


def roll_with_shin(status: dict, dmg_min: int, dmg_max: int) -> int:
    """Thay THẲNG cho `random.randint(dmg_min, dmg_max)` ở MỌI chỗ roll dmg Attack/Block/
    Skill — nếu Shin đang hoạt động, luôn trả về `dmg_max` (roll max giá trị), ngược lại
    roll random như bình thường."""
    if is_shin_active(status):
        return dmg_max
    return random.randint(dmg_min, dmg_max)


def tick_shin(status: dict) -> None:
    """Giảm dần `shin_turns` — KHÔNG đụng gì tới `shin_permanent` (Shin vĩnh viễn không
    có countdown để tick, is_shin_active() đã tự ưu tiên cờ này trước khi xét turns)."""
    if status.get("shin_turns", 0) > 0:
        status["shin_turns"] -= 1


def shin_damage_reduction_multiplier(status: dict) -> float:
    """Hệ số nhân vào dmg mà mục tiêu (chủ của `status`) SẮP NHẬN — trả về 0.8 (giảm
    20%) nếu đang Shin, ngược lại 1.0 (không đổi). Dùng CHUNG với fragile_multiplier()
    qua incoming_damage_multiplier() bên dưới, KHÔNG gọi riêng lẻ ở nơi tính dmg (dễ
    quên 1 trong 2 hệ số nếu tách ra gọi 2 lần)."""
    return 1.0 - SHIN_DAMAGE_TAKEN_REDUCTION if is_shin_active(status) else 1.0


def incoming_damage_multiplier(status: dict) -> float:
    """Hệ số TỔNG HỢP áp lên dmg mà mục tiêu (chủ của `status`) SẮP NHẬN — gộp Fragile
    (+10%, fragile_multiplier()) VÀ Shin (-20%, shin_damage_reduction_multiplier()) vào
    ĐÚNG 1 lời gọi duy nhất: `dmg = round(dmg * incoming_damage_multiplier(target_status))`.

    THAY THẾ fragile_multiplier() tại MỌI điểm tính dmg cuối cùng trong
    battle.py/dungeon_battle.py (đã đổi tên gọi ở toàn bộ ~17 vị trí) — để sau này
    thêm 1 hiệu ứng tăng/giảm dmg nhận mới chỉ cần sửa ĐÚNG 1 chỗ (hàm này), không phải
    dò lại từng điểm gọi rải rác. fragile_multiplier() vẫn giữ nguyên, không đổi hành
    vi cũ, dùng khi chỉ cần riêng hệ số Fragile (VD hiển thị UI).

    ⚠️ GIẢN LƯỢC: Shin thật trong game chỉ giảm dmg từ đòn Unbreakable/Unopposed, không
    phải MỌI dmg — nhưng các điểm gọi hàm này chỉ có `status` của mục tiêu, KHÔNG có
    thông tin Coin Type của đòn đang tới (muốn tách đúng phải thread thêm action/coin
    info qua toàn bộ điểm tính dmg trong 2 file, là 1 refactor lớn ngoài phạm vi lần
    sửa này) — nên áp dụng giảm ĐỀU cho mọi nguồn sát thương khi đang Shin."""
    return round(fragile_multiplier(status) * shin_damage_reduction_multiplier(status), 4)


# =================================================================
# 8-13. CÁC HIỆU ỨNG GÂY SÁT THƯƠNG THEO LƯỢT (DoT) — Burn, Bleed, Poison, Rupture,
#        Tremor, Sink — thống nhất qua tick_all_dots()
# =================================================================

# --- 8. BURN (Bỏng) — ĐÃ CÓ TỪ TRƯỚC (models.py::FLAT_BURN_ON_HIT/apply_flat_burn),
#     giữ NGUYÊN công thức cũ: dmg = stack hiện tại, rồi tự giảm 1/lượt. ---
def gain_burn(status: dict, amount: int) -> int:
    status["burn"] = status.get("burn", 0) + amount
    return status["burn"]


# --- 9. BLEED (Chảy Máu) — ĐÃ CÓ TỪ TRƯỚC, Trello xác nhận đúng "1 Bleed = 1 Damage"
#     (tick này dùng nguyên trạng bằng stack -> giữ nguyên công thức cũ). ---
def gain_bleed(status: dict, amount: int) -> int:
    status["bleed"] = status.get("bleed", 0) + amount
    return status["bleed"]


# --- 10. POISON (Độc) — MỚI, GIẢ ĐỊNH: tick đều mỗi lượt như Bleed (1 stack = 1 dmg)
#     nhưng KHÔNG tự giảm stack (bám dai hơn) — chỉnh POISON_DECAY_PER_TURN nếu muốn
#     đổi lại thành tự hết theo thời gian. ---
POISON_DECAY_PER_TURN = 0
POISON_MAX_STACKS = 30


def gain_poison(status: dict, amount: int) -> int:
    status["poison"] = min(POISON_MAX_STACKS, status.get("poison", 0) + amount)
    return status["poison"]


# --- 11. RUPTURE (Rách Da) — MỚI, GIẢ ĐỊNH: tick theo %Max HP thay vì số cố định
#     (đúng tinh thần "Rupture" gốc LCB/LOR — càng máu trâu càng đau theo %), có trần
#     stack hiệu dụng để không one-shot Boss máu khủng. ---
RUPTURE_PERCENT_PER_STACK = 0.02   # mỗi stack = 2% Max HP / lượt
RUPTURE_CAP_STACKS = 10            # chỉ tính tối đa 10 stack hiệu dụng dù stack thật cao hơn
RUPTURE_DECAY_PER_TURN = 1
RUPTURE_MAX_STACKS = 30


def gain_rupture(status: dict, amount: int) -> int:
    status["rupture"] = min(RUPTURE_MAX_STACKS, status.get("rupture", 0) + amount)
    return status["rupture"]


# --- 12. TREMOR (Chấn Động) — MỚI, GIẢ ĐỊNH: KHÔNG tick đều — tích lũy âm thầm, chỉ
#     "nổ" 1 cú dmg lớn khi chạm ngưỡng rồi reset về 0 (đúng cơ chế Tremor gốc LCB: dồn
#     3 lần rồi bùng phát). ---
TREMOR_BURST_THRESHOLD = 3
TREMOR_BURST_DMG_PER_STACK = 8


def gain_tremor(status: dict, amount: int) -> int:
    status["tremor"] = status.get("tremor", 0) + amount
    return status["tremor"]


# --- 13. SINK (Chìm Đắm) — MỚI, GIẢ ĐỊNH: cùng dạng "tích lũy rồi bùng nổ" như Tremor
#     (đúng tinh thần Sinking status của Library of Ruina) nhưng ngưỡng thấp hơn, dmg
#     nặng hơn — thể hiện cảm giác "chìm nghỉm" dồn 1 phát chí mạng. ---
SINK_BURST_THRESHOLD = 3          # KHÔNG CÒN DÙNG (Sinking nay theo Potency/Count, xem sinking_hit)
SINK_BURST_DMG_PER_STACK = 12      # KHÔNG CÒN DÙNG


def gain_sink(status: dict, amount: int = 0, count: int | None = None) -> int:
    """Gây Sinking theo game gốc: `amount` = Potency, `count` = Count.
    count=None: chỉ cộng Potency; nếu chưa có Count thì đặt Count = 1 (Sinking không Count thì vô hiệu).
    count=N: cộng thẳng N Count (VD "+3 Sinking Count")."""
    amount, count = int(amount or 0), (None if count is None else int(count))
    if amount > 0:
        status["sink"] = status.get("sink", 0) + amount
        if count is None and status.get("sink_count", 0) <= 0:
            status["sink_count"] = 1
    if count:
        status["sink_count"] = status.get("sink_count", 0) + count
    return status.get("sink", 0)


def gain_sink_count(status: dict, count: int) -> int:
    gain_sink(status, 0, count)
    return status.get("sink_count", 0)


def sinking_hit(status: dict, hits: int = 1) -> tuple[int, int]:
    """Bị đánh `hits` lần: mỗi lần mất `sink` SP cố định rồi Count -1; hết Count thì Sinking tan.
    Trả (tổng SP mất, số lần Sinking kích hoạt). Không có Potency hoặc Count -> (0, 0).
    (Đơn vị không có Sanity: game gốc chịu Gloom thay vì SP — bot chưa mô phỏng.)"""
    lost = fired = 0
    for _ in range(max(0, int(hits))):
        pot, cnt = status.get("sink", 0), status.get("sink_count", 0)
        if pot <= 0 or cnt <= 0:
            break
        lost += pot
        fired += 1
        status["sink_count"] = cnt - 1
        if status["sink_count"] <= 0:
            status["sink"] = 0
    return lost, fired


# =================================================================
# TIỆN ÍCH — Xoá sạch DoT (dùng cho hiệu ứng "cleanse" của Cổ Vật/vật phẩm hồi phục,
# xem core/inventory.py::apply_artifact_effect() "cleanse_and_heal"/"full_restore_small")
# =================================================================
DOT_STATUS_KEYS = ("burn", "bleed", "poison", "rupture", "tremor", "sink", "sink_count")


def clear_all_dots(status: dict) -> dict[str, int]:
    """Đưa cả 6 stack DoT/burst (Burn/Bleed/Poison/Rupture/Tremor/Sink) về 0 — dùng cho
    hiệu ứng "thanh tẩy" của vật phẩm hồi phục (KHÔNG đụng tới buff/debuff khác như
    Power/Fragile/Freeze/Shin/Follow-Up/Mang, những hiệu ứng này không phải DoT).
    Trả về dict {key: lượng ĐÃ xoá} để nơi gọi build text log nếu cần (VD "đã thanh tẩy
    3 Chảy Máu, 2 Bỏng") — bỏ qua key nào đang = 0, không có gì để xoá."""
    cleared: dict[str, int] = {}
    for key in DOT_STATUS_KEYS:
        amount = status.get(key, 0)
        if amount:
            cleared[key] = amount
            status[key] = 0
    status.pop("tremor_scorch", None)  # Tremor đã sạch -> hết luôn Scorch.
    return cleared


def tick_all_dots(entity: dict, logs: list) -> None:
    """Gọi 1 LẦN DUY NHẤT mỗi đầu lượt của `entity` (player dict hoặc enemy dict, có key
    'hp'/'max_hp'/'name'/'status') — xử lý ĐỦ 6 hiệu ứng DoT/burst theo đúng thứ tự:
    Burn -> Bleed -> Poison -> Rupture -> Tremor (burst) -> Sink (burst). Tự động dừng
    ngay lập tức (không tick tiếp các hiệu ứng còn lại) nếu entity đã gục ngã giữa
    chừng — y hệt hành vi `_process_dot()` cũ, chỉ gộp thêm 4 hiệu ứng mới vào cùng 1
    chỗ để cogs/battle.py và core/dungeon_battle.py dùng chung, không viết trùng lặp.

    KHÔNG tự tick Fragile/Shin/Freeze — 3 hiệu ứng đó là buff/debuff theo LƯỢT (turn-
    based duration), không phải DoT, nên gọi riêng tick_fragile()/tick_shin()/
    tick_freeze() ở đúng điểm cuối lượt hiện có trong battle.py/dungeon_battle.py."""
    status = entity.get("status")
    if not status:
        return
    name = entity.get("name", "???")
    dot_mult = float(entity.get("dot_taken_mult", 1.0))   # Rien: 0.25 cho Rupture/Tremor/Sink (rien_state.DOT_TAKEN_MULT)

    def _alive() -> bool:
        return entity.get("hp", 0) > 0

    if not _alive():
        return

    if status.get("burn", 0) > 0:
        dmg = status["burn"]
        entity["hp"] = max(0, entity["hp"] - dmg)
        logs.append(f"🔥 **{name}** chịu **{dmg}** sát thương Thiêu Đốt!")
        status["burn"] = max(0, status["burn"] - 1)
        if not _alive():
            return

    if status.get("bleed", 0) > 0:
        dmg = 0 if entity.get("bleed_immune") else status["bleed"]   # Vergilius E.G.O: miễn sát thương Bleed
        entity["hp"] = max(0, entity["hp"] - dmg)
        logs.append(f"🩸 **{name}** mất **{dmg}** máu do Chảy Máu!")
        status["bleed"] = max(0, status["bleed"] - 1)
        if not _alive():
            return

    if status.get("poison", 0) > 0:
        dmg = status["poison"]
        entity["hp"] = max(0, entity["hp"] - dmg)
        logs.append(f"☠️ **{name}** chịu **{dmg}** sát thương Độc!")
        if POISON_DECAY_PER_TURN > 0:
            status["poison"] = max(0, status["poison"] - POISON_DECAY_PER_TURN)
        if not _alive():
            return

    if status.get("rupture", 0) > 0:
        max_hp = entity.get("max_hp", 0)
        effective_stacks = min(RUPTURE_CAP_STACKS, status["rupture"])
        dmg = max(1, math.floor(max_hp * RUPTURE_PERCENT_PER_STACK * effective_stacks * dot_mult))
        entity["hp"] = max(0, entity["hp"] - dmg)
        logs.append(f"💢 **{name}** chịu **{dmg}** sát thương Rách Da (Rupture)!")
        status["rupture"] = max(0, status["rupture"] - RUPTURE_DECAY_PER_TURN)
        if not _alive():
            return

    if status.get("tremor", 0) >= TREMOR_BURST_THRESHOLD:
        stacks = status["tremor"]
        dmg = max(1, math.floor(stacks * TREMOR_BURST_DMG_PER_STACK * dot_mult))
        entity["hp"] = max(0, entity["hp"] - dmg)
        logs.append(f"🌋 **{name}** trúng **{dmg}** sát thương bùng nổ từ Chấn Động (Tremor)!")
        # 🔥🌋 TREMOR - SCORCH (Rodion, Amplitude Conversion): nổ Tremor kèm Wrath Damage
        # = (Tremor Potency + Burn Potency) / 2 và mất 1 Burn Count — xem core/rodion.py::
        # tremor_burst(). Cờ tự gỡ sau khi nổ (Tremor về 0 -> hết Scorch).
        if status.get("tremor_scorch"):
            scorch = (stacks + status.get("burn", 0)) // 2
            if scorch > 0:
                entity["hp"] = max(0, entity["hp"] - scorch)
                logs.append(f"🔥🌋 **{name}** chịu thêm **{scorch}** sát thương Wrath từ Tremor - Scorch (Burn −1)!")
            status["burn"] = max(0, status.get("burn", 0) - 1)
        status["tremor"] = 0
        status.pop("tremor_scorch", None)
        if not _alive():
            return

    # Sinking KHÔNG còn bùng nổ cuối lượt: nó trừ SP mỗi lần bị đánh (sinking_hit(), gọi từ nơi tính đòn đánh).


# =================================================================
# 14. DEFENSE LEVEL — buff tăng hiệu quả Block (KHÔNG có trên board Trello gốc — MỚI,
# dựng khung cho hệ House of Spiders mở rộng, xem core/house_of_spiders.py). Đối xứng
# với debuff "block_debuff_stacks" đã có sẵn ở core/dungeon_battle.py::roll_block()
# (CONTEMPT_MANIFEST_BLOCK_REDUCTION, -%Block) — Defense Level là chiều NGƯỢC LẠI
# (+%Block), CỘNG DỒN VĨNH VIỄN (không có "turns" hết hạn — đúng tinh thần "Defense
# Level" là 1 CHỈ SỐ cố định trong Library of Ruina/Limbus Company gốc, không phải buff
# theo lượt như Fragile/Shin). Muốn gỡ chỉ có sửa trực tiếp status["defense_level"].
#
# ✅ ĐÃ WIRE — core/dungeon_battle.py::roll_block(), ngay sau khối xử lý
# block_debuff_stacks hiện có (đối xứng nhau, cùng 1 chỗ).
# =================================================================
DEFENSE_LEVEL_BLOCK_BONUS_PER_LEVEL = 0.15  # +15% Block mỗi Level.


def gain_defense_level(status: dict, amount: int = 1) -> int:
    """Cộng thẳng `amount` Level (KHÔNG trần — Defense Level gốc không có max cố định;
    id nào cần kẹp trần thì tự so sánh ở nơi gọi TRƯỚC khi gọi hàm này). Trả về Level
    hiện tại sau khi cộng."""
    status["defense_level"] = status.get("defense_level", 0) + amount
    return status["defense_level"]


def defense_level_block_multiplier(status: dict) -> float:
    """Hệ số nhân vào giá trị Block SẮP roll ra: `blk = round(blk *
    defense_level_block_multiplier(status))` — trả 1.0 (không đổi) nếu Level <= 0."""
    level = status.get("defense_level", 0)
    return 1.0 + level * DEFENSE_LEVEL_BLOCK_BONUS_PER_LEVEL if level > 0 else 1.0


# =================================================================
# 15. SHIELD — hấp thụ sát thương TRỰC TIẾP (KHÔNG có trên Trello gốc — MỚI, dựng khung
# House of Spiders). KHÁC HẲN Fragile/Shin (hệ số NHÂN vào dmg) — Shield là 1 KHO CỘNG
# DỒN, trừ TRỰC TIẾP vào dmg trước khi dmg đó chạm HP; hết Shield mới bắt đầu mất HP.
#
# ✅ ĐÃ WIRE VÀO CHIẾN ĐẤU THẬT (core/dungeon_battle.py) — consume_shield() được gọi ở
# cả 9 điểm trừ HP người chơi trong resolve_turn() (evade fail, stagger-miễn-nhiễm,
# stagger, bồi đòn lúc choáng, Đối Mặt/Đánh Đơn Phương, thua/thắng Clash Unbreakable,
# Tiansha đánh đồng đội, Ăn Mòn tự đánh trúng ngẫu nhiên). grant_shield_percent_hp()
# được gọi ở Turn Start loop cho MỌI entity có "shield_turn_start" qua
# core/house_of_spiders.py::HOS_DEATH_EFFECTS (hiện chưa id nào dùng type này, nhưng
# đường dây đã sẵn sàng — thêm 1 id mới với type "shield_turn_start" là chạy ngay).
# =================================================================
def grant_shield_percent_hp(entity: dict, percent: float) -> int:
    """Cộng thêm Shield = `percent` * Max HP của `entity` vào kho Shield hiện có (CỘNG
    DỒN, không ghi đè — gọi lặp lại nhiều lượt liên tiếp sẽ tích luỹ thêm, đúng tinh
    thần "Gain Shield... at every Turn Start"). Trả về Shield hiện tại sau khi cộng.
    Gọi ở Turn Start loop (core/dungeon_battle.py::resolve_turn())."""
    status = ensure_status(entity)
    max_hp = entity.get("max_hp", 0)
    gained = math.floor(max_hp * percent)
    status["shield"] = status.get("shield", 0) + gained
    return status["shield"]


def consume_shield(status: dict, dmg: int) -> int:
    """Trừ `dmg` vào kho Shield TRƯỚC — trả về phần dmg CÒN LẠI sau khi Shield đã chặn
    (0 nếu Shield đủ chặn hết). Tự trừ đúng lượng Shield đã dùng, không âm.

    📌 CÁCH WIRE khi có Identity thật cần Shield — gọi NGAY TRƯỚC dòng
    `hp = max(0, hp - dmg)` ở đúng điểm combat cần áp dụng:
        dmg = consume_shield(ensure_status(target), dmg)
        target["hp"] = max(0, target["hp"] - dmg)
    KHÔNG áp cho DoT (Burn/Bleed/...) trừ khi có yêu cầu riêng — Shield gốc Library of
    Ruina chỉ chặn dmg từ đòn Attack/Skill/Clash trực tiếp, không chặn DoT tick."""
    shield = status.get("shield", 0)
    if shield <= 0:
        return dmg
    absorbed = min(shield, dmg)
    status["shield"] = shield - absorbed
    return dmg - absorbed


# =================================================================
# 16. CRIT DMG UP — stack ĐỘC LẬP cộng thêm %dmg Chí Mạng (KHÔNG có trên Trello gốc —
# MỚI). KHÁC hệ Poise (models.py — gắn CỐ ĐỊNH theo cấu hình "poise" của 1 Identity
# trong egos.py, hiện chỉ Shi Faust VÀ Ryōshū sở hữu) — Crit DMG Up là 1 BUFF RỜI, BẤT
# KỲ entity nào cũng nhận được (không cần khai báo "poise" riêng) mà không cần tự có
# khả năng Crit từ trước; nó chỉ CÓ TÁC DỤNG vào đúng lần entity đó THẬT SỰ crit qua 1
# nguồn nào khác (Poise, hoặc nguồn khác sau này).
#
# ✅ ĐÃ WIRE VÀO NƠI ROLL CRIT THẬT — models.py::roll_poise_crit() gọi
# consume_crit_dmg_up() ngay cạnh SHIN_CRIT_DMG_BONUS, cộng thêm vào multiplier crit
# CỦA CHÍNH Identity đang roll (Ryōshū nhận stack qua
# core/house_of_spiders.py::apply_hos_ally_death() type="poise_dmg_up", VD Sinclair khi
# id thật được thêm vào IDENTITY_DB). An toàn 100% cho Identity Poise khác (Shi Faust)
# không có stack này — mặc định 0, không đổi gì.
# =================================================================
CRIT_DMG_UP_BONUS_PER_STACK = 0.10  # +10% dmg Crit / Stack — khớp quy mô SHIN_CRIT_DMG_BONUS.
CRIT_DMG_UP_MAX_STACKS = 5


def gain_crit_dmg_up(status: dict, amount: int = 1) -> int:
    status["crit_dmg_up"] = min(CRIT_DMG_UP_MAX_STACKS, status.get("crit_dmg_up", 0) + amount)
    return status["crit_dmg_up"]


def consume_crit_dmg_up(status: dict, crit_multiplier: float) -> float:
    """Cộng thêm `CRIT_DMG_UP_BONUS_PER_STACK * stack` vào 1 `crit_multiplier` ĐÃ roll
    trúng Crit (gọi ngay TRƯỚC khi nhân vào dmg — cùng chỗ SHIN_CRIT_DMG_BONUS được
    cộng ở models.py::roll_poise_crit(), 1 khi Ryōshū đã có đường crit riêng). KHÔNG tự
    trừ stack ở đây — Crit DMG Up áp dụng cho MỌI lần crit trong lúc còn hạn/còn stack,
    khác Power/Mang vốn tiêu hết ngay lần dùng đầu; nơi gọi tự quyết định có tiêu stack
    hay để nó là buff thường trực (VD cấp 1 lần từ House of Spiders, không mất theo
    lượt) tuỳ thiết kế thật của Skill cấp nó."""
    stack = status.get("crit_dmg_up", 0)
    return crit_multiplier + CRIT_DMG_UP_BONUS_PER_STACK * stack


# =================================================================
# 17. POWER UP / POWER DOWN / DAMAGE UP "NEXT TURN" (kit Rien) — KHÁC "power" ở mục 3
#     (mục 3 = +%dmg cho Skill KẾ TIẾP). Ở đây theo thẻ Limbus:
#       • Power Up   : Coin Power +1 / stack cho MỌI xu trong lượt hiệu lực.
#       • Power Down : Coin Power -1 / stack.
#       • Damage Up  : +10% sát thương gây ra / stack.
#     "Next turn": hiệu ứng xếp vào next_* trong lượt hiện tại, đầu lượt sau promote_next_turn()
#     chuyển sang pwr_up/pwr_down/dmg_up (ghi đè lượt trước) -> tự hết sau đúng 1 lượt.
# ✅ WIRE: battle.py/dungeon_battle.py::_process_dot() gọi promote_next_turn(); core/skill_effects.py::fire("on_use")
#    cộng coin_power_delta() vào Coin Power; damage_dealt_multiplier() nhân vào sát thương Skill gây ra.
# =================================================================
DAMAGE_UP_BONUS_PER_STACK = 0.10
NEXT_TURN_MAX_STACKS = 10
NEXT_TURN_STATUSES = {"power_up": "pwr_up", "power_down": "pwr_down", "damage_up": "dmg_up", "bind": "bind", "paralyze": "paralyze",
                      "fragile": "frag_pot", "haste": "haste"}


def queue_next_turn(status: dict, name: str, amount: int) -> int:
    """Xếp `amount` stack của `name` ("power_up"/"power_down"/"damage_up") cho lượt SAU. Trả về stack đã xếp."""
    key = "next_" + NEXT_TURN_STATUSES[name]
    status[key] = max(0, min(NEXT_TURN_MAX_STACKS, status.get(key, 0) + int(amount)))
    return status[key]


def promote_next_turn(status: dict) -> None:
    """Gọi 1 lần ĐẦU lượt của mỗi entity: next_* -> hiệu lực, next_* về 0 (hiệu ứng lượt trước tự hết)."""
    for active in NEXT_TURN_STATUSES.values():
        status[active] = status.get("next_" + active, 0)
        status["next_" + active] = 0
    status["dmg_down"] = 0   # Damage Down (Furioso thua Clash) chỉ kéo dài tới hết lượt đó


def coin_power_delta(status: dict) -> int:
    """Power Up - Power Down đang hiệu lực (cộng vào Coin Power)."""
    return int(status.get("pwr_up", 0)) - int(status.get("pwr_down", 0))


def damage_dealt_multiplier(status: dict) -> float:
    """Hệ số sát thương GÂY RA từ Damage Up (1.0 nếu không có)."""
    up = DAMAGE_UP_BONUS_PER_STACK * max(0, int(status.get("dmg_up", 0)))
    down = min(1.0, DAMAGE_DOWN_PER_STACK * max(0, int(status.get("dmg_down", 0))))   # wiki: -(X*10)% sát thương skill, tối đa 100%
    return max(0.0, 1.0 + min(1.0, up) - down)   # Damage Up cũng tối đa +100% (wiki: Max 100%)


DAMAGE_DOWN_PER_STACK = 0.10


def bind_speed_bonus(status: dict) -> int:
    """Bind: Speed -X trong lượt này (wiki Haste & Bind) = -1 Speed mỗi stack."""
    return -max(0, int(status.get("bind", 0)))


STAGGER_MOD_CAP = 30  # ⚠️ trần cộng dồn ±30 điểm % là số TỰ ĐẶT (Clash Win lặp lại sẽ không đẩy ngưỡng vô hạn)


def shift_stagger(status: dict, amount: int) -> int:
    """Cộng `amount` vào status["stagger_mod"] (âm = hạ ngưỡng). ⚠️ core/coinflip.py::check_stagger_thresholds()
    (ngưỡng 75/50/25% HP) đọc giá trị này — đã nối ở core/coinflip.py."""
    status["stagger_mod"] = max(-STAGGER_MOD_CAP, min(STAGGER_MOD_CAP, status.get("stagger_mod", 0) + int(amount)))
    return status["stagger_mod"]


if __name__ == "__main__":
    st = ensure_status({})
    queue_next_turn(st, "power_up", 2); queue_next_turn(st, "damage_up", 1)
    assert coin_power_delta(st) == 0 and damage_dealt_multiplier(st) == 1.0   # chưa hiệu lực trong lượt này
    promote_next_turn(st)
    assert coin_power_delta(st) == 2 and abs(damage_dealt_multiplier(st) - 1.1) < 1e-9
    promote_next_turn(st)                                                       # lượt sau nữa: tự hết
    assert coin_power_delta(st) == 0 and damage_dealt_multiplier(st) == 1.0
    queue_next_turn(st, "power_down", 3); promote_next_turn(st); assert coin_power_delta(st) == -3
    st2 = ensure_status({}); queue_next_turn(st2, "fragile", 3)
    assert fragile_multiplier(st2) == 1.0; promote_next_turn(st2); assert abs(fragile_multiplier(st2) - 1.3) < 1e-9
    promote_next_turn(st2); assert fragile_multiplier(st2) == 1.0                  # Fragile "next turn" chỉ kéo dài 1 lượt
    st2["dmg_down"] = 15; assert damage_dealt_multiplier(st2) == 0.0              # Damage Down tối đa -100%
    assert shift_stagger(st, -15) == -15 and shift_stagger(st, -40) == -30
    print("status_effects mục 17: đạt")