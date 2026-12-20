"""core/mortenax.py

Toàn bộ cơ chế RIÊNG của Mortenax Blade — id limited theo kit HSR (Path Nihility,
Fire, dùng kiếm -> mọi đòn = Slash, xem data/damage_kit.py patch riêng). Module PURE
PYTHON (KHÔNG import discord), theo ĐÚNG quy ước core/araya.py, core/house_of_spiders.py
— chỉ thao tác trên `player` dict (battle.py dùng field "identity_key",
dungeon_battle.py dùng "equip_key", nên MỌI hàm ở đây đều nhận `key_field` để dùng
chung cho cả 2 engine, giống house_of_spiders.py).

===================================================================
STATE lưu trên player dict (tất cả tự khởi tạo qua ensure_mortenax_state(), KHÔNG
cần Battle._new_player()/DungeonRun._build_player_entry() biết trước):
===================================================================
    player["mortenax_karma"]         int   — tầng Karma hiện có.
    player["mortenax_bloodfire"]     int   — tầng Huyết Hỏa hiện có (= tổng HP đã mất
                                              cộng dồn, KHÔNG tự giảm trừ khi bị tiêu).
    player["mortenax_transformed"]   bool  — đang ở dạng "Blazing Flames" hay không.
    player["mortenax_cannot_block"]  bool  — luôn True cho id này (cắm cờ để nơi khác
                                              (cogs/combat.py) tự chặn lệnh /block, xem
                                              cannot_block()).
    player["mortenax_face_me_active"] bool — CHỈ True trong ĐÚNG lượt vừa dùng Skill 5
                                              "FACE ME" — mỗi đòn bị trúng trong lượt
                                              này cộng THÊM +1 Karma (xem gain_karma()),
                                              PHẢI được nơi gọi tự clear_face_me_flag()
                                              ở cuối lượt (mirror Follow-Up 1-lượt).

===================================================================
⚠️ BẢN SỬA THEO SPEC MỚI (2 ảnh kỹ năng người dùng cung cấp) — các điểm đã CHỈNH:
===================================================================
    1. Sanity <= -20 (Hoảng Loạn) KHÔNG được khoá /skill của Mortenax Blade — xem
       bypasses_sanity_skill_lock() bên dưới, battle.py/dungeon_battle.py PHẢI tự gọi
       và bỏ qua gate Sanity mặc định nếu trả True (module này không tự sửa được gate
       đó vì nó nằm ở 2 file engine không có trong module này).
    2. Skill 1 "Flame Charge" giờ CÓ cộng Karma (+1, "Trà Hết Nhân Quả") mỗi lần dùng
       — xem gain_karma_on_flame_charge_use() + flame_charge_damage().
    2b. ⚠️ BẢN SỬA 27/08/2026: chi phí HP của "Flame Charge" đổi 25 -> 200
       (FLAME_CHARGE_HP_COST), VÀ giờ CÒN trừ thêm 10 Tinh Thần mỗi lần dùng
       (FLAME_CHARGE_SANITY_DRAIN, kẹp sàn -45) — xem drain_flame_charge_sanity().
       data/identities.py::IDENTITY_DB["mortenax blade"] dòng "Flame Charge" cũng đã
       đổi mức roll GỐC hiển thị 25-25 -> 200-200 để khớp (dmg thật vẫn = hp_lost x3,
       xem flame_charge_damage()).
    3. Skill 3 "Blood Feast" giờ CÓ hồi máu CỐ ĐỊNH 500 HP (KHÔNG phải %dmg gây ra
       nữa) + cộng 2 Karma — xem apply_blood_feast_effect() (dice roll 200-2500, đổi
       từ 100-1000, khai ở data/identities.py).
    4. Skill 4 "A Rain of Blades Seals Fate" — TÁCH RÕ 2 cơ chế trước đây bị gộp
       nhầm làm 1 (yêu cầu CẢ Karma LẪN Huyết Hỏa mới trigger):
           a. Passive tự động: CHỈ cần Karma >= 7 (KHÔNG cần Huyết Hỏa) — xem
              maybe_trigger_karma_free_skill() đã sửa lại.
           b. Chủ động bỏ qua Cooldown: CHỈ dùng được lúc ĐANG Blazing Flames (E.G.O,
              is_transformed()) — trả 20 Huyết Hỏa để dùng THÊM 1 lần "miễn phí" ngay
              dù đang trong CD, đồng hồ CD gốc KHÔNG bị ảnh hưởng gì (không reset,
              không rút ngắn/kéo dài, tiếp tục đếm bình thường). NGOÀI trạng thái
              Blazing Flames, cơ chế này KHÔNG dùng được dù đủ 20 Huyết Hỏa — Skill 4
              phải chờ hết CD như 1 Skill thường. Xem
              can_bypass_skill4_cooldown_with_bloodfire() / spend_bloodfire_to_bypass_skill4_cooldown().
              ⚠️ BẢN SỬA 30/08/2026: thêm điều kiện "CHỈ lúc E.G.O" — trước đó hàm
              can_bypass_...() chỉ xét đủ Huyết Hỏa mà không xét trạng thái biến hình,
              cho phép né CD bất cứ lúc nào, SAI so với spec đã chốt.
    5. Skill 5 "FACE ME" — KHÔNG còn tự cộng +1 Karma khi dùng (gain_karma_on_face_me_use()
       cũ đã bị xoá) — thay vào đó CẮM CỜ mortenax_face_me_active (activate_face_me())
       khiến MỌI đòn bị trúng trong ĐÚNG lượt đó cộng THÊM +1 Karma (xem gain_karma()),
       đúng nghĩa "khiêu khích, ăn đòn để đổi lấy Karma" thay vì tự thưởng cố định.
    6. HP base Mortenax Blade: 450 -> 1999 (data/identities.py::IDENTITY_DB["mortenax
       blade"].hp). HP trần lúc Blazing Flames: 999 -> 4444 (TRANSFORM_MAX_HP), lượng
       cộng thêm lúc biến hình theo đó cũng đổi 549 -> 2445 (TRANSFORM_HP_GAIN) để giữ
       ĐÚNG tỉ lệ "cộng thẳng, không hồi đầy" — xem hằng số bên dưới.

===================================================================
THỨ TỰ GỌI Ở NƠI TÍCH HỢP (xem chi tiết trong 2 file patch battle/dungeon_battle):
===================================================================
    1. Lúc roll_ego() — special-case identity_key/equip_key == MORTENAX_KEY GIỐNG HỆT
       cách Angelica được rẽ nhánh riêng (`if player["identity_key"] == ANGELICA_KEY:
       return self._roll_ego_angelica(...)`) — EGO 1 "Fornax Ex Corpore" kiểm tra điều
       kiện CỨNG qua can_transform_awaken(), EGO 2 "Tenax Per Ignem" CHỈ roll được khi
       is_transformed().
    2. Lúc tính sát thương SẮP trừ vào Mortenax Blade — gọi
       apply_incoming_reduction() SAU get_resist_multiplier_for_action()/Fragile, TRƯỚC
       khi trừ HP thật (điểm chèn: battle.py::_apply_resist_to_damage(), hoặc ngay sau
       dungeon_battle.py::_resist_mult() trả về, xem patch riêng).
    3. NGAY TRƯỚC KHI TRỪ HP THẬT (điểm _deal_damage()/tương đương ở dungeon_battle.py)
       — gọi maybe_absorb_lethal() để Huyết Hỏa/Blazing Flames có cơ hội chặn tử vong
       TRƯỚC khi HP thật sự về 0. Hàm này tự phân biệt 2 case (đang Blazing Flames hay
       không) theo đúng docstring bên dưới.
    4. SAU KHI ĐÃ TRỪ HP (dù có bị chặn tử vong hay không) — gọi add_bloodfire() với
       ĐÚNG số HP vừa mất thật (before - after) để tích Huyết Hỏa, RỒI gain_karma() với
       SỐ NGUỒN SÁT THƯƠNG khác nhau đã đánh trúng trong lượt này (PvP luôn 1, Dungeon
       đếm số Quái đã ra đòn trúng Mortenax Blade trong lượt).
    5. CUỐI resolve_turn() (giống _maybe_ryoshu_dihui_auto_trigger()) — gọi
       maybe_trigger_karma_free_skill() cho MỌI Mortenax Blade còn sống, TRẢ VỀ dict
       event nếu vừa kích hoạt để nơi gọi tự roll thêm 1 phát "A Rain of Blades Seals
       Fate" (dùng ĐÚNG damage_kit min/max của Skill 4, KHÔNG đụng ego_cooldown/
       skill_cooldown chính) rồi build embed riêng.
    6. Trước khi resolve dmg CỦA MỘT ĐÒN NHẮM VÀO ĐỒNG ĐỘI (Dungeon nhiều Fixer, hoặc
       World Corrosion Battle squad mode) — gọi maybe_redirect_infinite_fury() SAU KHI
       đã check House of Spiders redirect (nếu target là Ryōshū, HoS luôn ưu tiên trước
       — xem docstring house_of_spiders.py, module này KHÔNG tự biết gì về HoS, nơi gọi
       tự sắp thứ tự 2 lời gọi).
    7. ✅ #4 — find_skill()/_find_skill() (battle.py/dungeon_battle.py): khi
       is_transformed(player), route skill_list sang identity.phase2_skill_list (mirror
       ĐÚNG cách Rien route sang phase2_skill_list ở player["phase"]==2) để "A Rain of
       Blades Seals Fate"/"FACE ME" gõ tay được qua /skill. roll_skill() tự tra
       skill_hp_cost(skill.name) NGAY SAU gate Follow-Up (gate cuối cùng có thể fail) để
       trừ thêm HP (ưu tiên Huyết Hỏa) mà KHÔNG lỡ trừ oan nếu 1 gate sau đó fail (mirror
       bug #2 đã vá ở EGO2). "FACE ME" bị ép dmg=0 (khiêu khích, không gây sát thương
       thật) + activate_face_me() (KHÔNG còn tự cộng Karma khi dùng, xem điểm 5 ở khối
       "BẢN SỬA THEO SPEC MỚI" phía trên) — nhớ gọi clear_face_me_flag() ở CUỐI
       resolve_turn(); Skill4 gõ tay bình thường (trả CD như mọi Skill) + gọi
       gain_karma_on_skill4_use() SAU khi đã roll dmg xong; nếu người chơi muốn bỏ qua
       CD hiện tại thay vì chờ, roll_skill() tự gọi
       can_bypass_skill4_cooldown_with_bloodfire()/spend_bloodfire_to_bypass_skill4_cooldown()
       TRƯỚC khi chặn theo Cooldown, và KHÔNG đặt lại CD sau lần dùng đó (xem điểm 4b).
       Skill 1 "Flame Charge" gọi flame_charge_damage() + gain_karma_on_flame_charge_use()
       + drain_flame_charge_sanity() (BẢN SỬA 27/08/2026 — -10 Tinh Thần mỗi lần dùng,
       ĐỘC LẬP với việc tốn HP/Huyết Hỏa qua skill_hp_cost());
       Skill 3 "Blood Feast" gọi apply_blood_feast_effect() SAU khi roll dmg xong.
"""
import random

MORTENAX_KEY = "mortenax blade"

# ---------------------------------------------------------------
# "Nhục Thân Bất Hoại" — mỗi 5% HP đã mất -> +2.5% giảm thương, trần 40%.
# ---------------------------------------------------------------
NHUC_THAN_STEP_HP_PERCENT = 0.05
NHUC_THAN_STEP_REDUCTION = 0.025
NHUC_THAN_MAX_REDUCTION = 0.40

# ---------------------------------------------------------------
# Blazing Flames (biến hình) — +50% miễn thương, CỘNG THẲNG với Nhục Thân Bất Hoại,
# trần TỔNG 90% (đã xác nhận: cộng thẳng, không nhân (1-a)(1-b)).
# ---------------------------------------------------------------
BLAZING_FLAMES_REDUCTION = 0.50
TOTAL_DMG_REDUCTION_CAP = 0.90

# ⚠️ THANG x1 (chia 10 so voi ban cu): moi hang so HP/sat thuong ben duoi da chia 10 de khop HP boss moi (200).
# ---------------------------------------------------------------
# Transform "Blazing Flames" (EGO "Fornax Ex Corpore")
# ---------------------------------------------------------------
TRANSFORM_SANITY_REQUIRED = -45   # điều kiện CỨNG, KHÔNG dùng logic Sanity<0 mặc định.
TRANSFORM_HP_THRESHOLD = 25       # hp < 25 (thang x1, cu 250).
TRANSFORM_MAX_HP = 444            # ⚠️ SỬA THEO SPEC MỚI: 999 -> 4444 (HP base cũng đổi
                                   # 450 -> 1999 ở data/identities.py, xem ghi chú dưới).
TRANSFORM_HP_GAIN = 244           # = TRANSFORM_MAX_HP (4444) - HP base mới (1999), giữ
                                   # ĐÚNG tỉ lệ "cộng thẳng, KHÔNG hồi đầy" như bản cũ
                                   # (999 - 450 = 549 trước đây) — CỘNG THÊM chứ không
                                   # hồi lên thẳng max, đúng tinh thần "không hồi phục,
                                   # chỉ nhận thêm HP ảo" của spec.
TRANSFORM_REVERT_HP = 20          # HP cố định khi "chết" lúc đang biến hình.
TRANSFORM_REVERT_SANITY = 0

# ---------------------------------------------------------------
# "Infinite Fury" (CHỈ hoạt động khi đang Blazing Flames)
# ---------------------------------------------------------------
INFINITE_FURY_REDIRECT_CHANCE = 0.5
INFINITE_FURY_DMG_BONUS = 0.30    # +30% dmg NHẬN VÀO cho mục tiêu KHÔNG PHẢI bản thân/Mortenax.

# ---------------------------------------------------------------
# Karma -> auto-trigger đòn phụ MIỄN PHÍ của Skill 4 (Bị Động, xem spec) — CHỈ cần
# Karma >= 7, KHÔNG cần Huyết Hỏa (2 tài nguyên này ĐỘC LẬP nhau theo spec, xem khối
# "BẢN SỬA THEO SPEC MỚI" ở đầu file). Trừ ĐÚNG 7 (giữ phần dư) — đổi
# KARMA_TRIGGER_RESET_TO_ZERO = True nếu muốn reset hẳn về 0.
# ---------------------------------------------------------------
KARMA_FREE_SKILL_TRIGGER = 7
KARMA_TRIGGER_RESET_TO_ZERO = False  # False = trừ đúng 7, giữ phần dư.

# Huyết Hỏa để CHỦ ĐỘNG bỏ qua Cooldown hiện tại của Skill 4 (dùng ngay dù đang CD) —
# KHÁC HẲN passive Karma ở trên, và theo spec dùng đường này "CD sẽ không bị Reset"
# (xem can_bypass_skill4_cooldown_with_bloodfire()/spend_bloodfire_to_bypass_skill4_cooldown()).
SKILL4_BLOODFIRE_BYPASS_COST = 20

# Skill 4 "A Rain of Blades Seals Fate" — số liệu thật, dùng CHUNG cho cả đòn chính
# (qua roll_skill bình thường) LẪN đòn phụ miễn phí (maybe_trigger_karma_free_skill()).
SKILL4_DICE = 3
SKILL4_DMG_MIN = 40
SKILL4_DMG_MAX = 60
SKILL4_HP_COST = 2
SKILL4_COOLDOWN = 3

# EGO 2 "Tenax Per Ignem"
EGO2_TOTAL_DAMAGE = 1000
EGO2_MAX_TARGETS = 5
EGO2_HP_COST = 5
EGO2_COOLDOWN = 5

# Flame Charge (Skill 1) — rút 200 hp (BẢN SỬA 27/08/2026: 25 -> 200), x3 lên dmg,
# +1 Karma ("Trà Hết Nhân Quả") mỗi lần dùng, VÀ trừ thêm FLAME_CHARGE_SANITY_DRAIN
# (10) Tinh Thần mỗi lần dùng — 3 hiệu ứng ĐỘC LẬP nhau (HP/Huyết Hỏa qua
# skill_hp_cost(), Karma qua gain_karma_on_flame_charge_use(), Tinh Thần qua
# drain_flame_charge_sanity()), nơi gọi (battle.py/dungeon_battle.py) gọi CẢ 3.
FLAME_CHARGE_HP_COST = 20
FLAME_CHARGE_DMG_MULTIPLIER = 3
FLAME_CHARGE_SANITY_DRAIN = 10

# Blood Feast (Skill 3) — hồi CỐ ĐỊNH 500 HP (KHÔNG còn tính theo %dmg gây ra nữa,
# xem ghi chú BẢN SỬA THEO SPEC MỚI) + 2 Karma mỗi lần dùng.
BLOOD_FEAST_HEAL_FIXED = 50
BLOOD_FEAST_KARMA_GAIN = 2

# ---------------------------------------------------------------
# ✅ #4 — TÊN SKILL CHÍNH XÁC (khớp data/identities.py::IDENTITY_DB["mortenax blade"])
# dùng làm KHOÁ TRA CỨU thay vì rải chuỗi thô khắp battle.py/dungeon_battle.py —
# find_skill()/_find_skill() route sang identity.phase2_skill_list khi is_transformed()
# (mirror ĐÚNG cách Rien route sang phase2_skill_list ở player["phase"]==2), và
# roll_skill() tự tra skill_hp_cost(skill.name) để biết Skill nào cần trừ thêm HP
# (ưu tiên Huyết Hỏa) TRƯỚC khi thi triển — xem docstring skill_hp_cost() bên dưới.
# ---------------------------------------------------------------
FLAME_CHARGE_NAME = "Flame Charge"          # Skill 1 (Phase 1, luôn dùng được).
BLOOD_FEAST_NAME = "Blood Feast"             # Skill 3 (Phase 1, luôn dùng được).
SKILL4_NAME = "A Rain of Blades Seals Fate"  # Skill Phase 2 (phase2_skill_list[0]).
FACE_ME_NAME = "FACE ME"                     # Skill Phase 2 (phase2_skill_list[1]) — khiêu khích, KHÔNG gây dmg thật.

# Skill nào (theo tên) cần trừ thêm HP (ưu tiên Huyết Hỏa) để thi triển — dùng chung
# spend_bloodfire_for_skill_cost() y hệt EGO2, KHÔNG áp cho Sword Dance/Blood Feast
# (2 Skill Phase 1 còn lại) vì docstring/identities.py không ghi nhận chi phí HP nào
# cho chúng, chỉ tốn Dice/Cooldown bình thường như mọi Skill khác trong bot.
SKILL_HP_COST: dict[str, int] = {
    FLAME_CHARGE_NAME: FLAME_CHARGE_HP_COST,
    SKILL4_NAME: SKILL4_HP_COST,
}


def skill_hp_cost(skill_name: str) -> int | None:
    """Chi phí HP (ưu tiên trừ Huyết Hỏa trước, xem spend_bloodfire_for_skill_cost())
    để thi triển `skill_name`, None nếu Skill đó không tốn thêm HP nào ngoài Dice/CD
    bình thường. Nơi gọi (battle.py/dungeon_battle.py::roll_skill()) tự bỏ qua toàn bộ
    logic này nếu `player` không phải Mortenax Blade — 2 tên Skill ở trên không trùng
    với bất kỳ Skill nào của id khác nên an toàn để tra vô điều kiện, nhưng vẫn nên tự
    gate bằng is_mortenax() ở nơi gọi cho rõ ràng/nhất quán với các hàm khác trong
    module này."""
    return SKILL_HP_COST.get(skill_name)


# =================================================================
# STATE — khởi tạo/đọc
# =================================================================
def is_mortenax(player: dict, key_field: str = "identity_key") -> bool:
    """True nếu `player` đang mặc ĐÚNG Mortenax Blade. `key_field` khác nhau giữa 2
    engine (battle.py: "identity_key", dungeon_battle.py: "equip_key") — mirror ĐÚNG
    quy ước house_of_spiders.py::is_ryoshu()."""
    return player.get(key_field) == MORTENAX_KEY


def ensure_mortenax_state(player: dict) -> None:
    """Khởi tạo state Mortenax nếu chưa có — AN TOÀN gọi lặp lại (idempotent), gọi ở
    ĐẦU mọi hàm bên dưới nhận `player` để không cần Battle._new_player()/
    DungeonRun._build_player_entry() phải biết trước về module này."""
    player.setdefault("mortenax_karma", 0)
    player.setdefault("mortenax_bloodfire", 0)
    player.setdefault("mortenax_transformed", False)
    player.setdefault("mortenax_face_me_active", False)


def cannot_block(player: dict, key_field: str = "identity_key") -> bool:
    """True nếu `player` KHÔNG được phép dùng /block — Mortenax Blade "Nhục Thân Bất
    Hoại" ghi rõ không thể Block. Cog (cogs/combat.py) gọi hàm này TRƯỚC khi cho phép
    roll_block(), tự trả lỗi rõ ràng thay vì cho roll Block vô nghĩa (DEF 0-0)."""
    return is_mortenax(player, key_field)


def cannot_evade(player: dict, key_field: str = "identity_key") -> bool:
    """True nếu `player` KHÔNG được phép dùng /evade — Mortenax Blade CHỈ CÓ 2 lựa
    chọn phòng ngự thật (chịu đòn để tích Huyết Hỏa/Karma, hoặc dồn hết vào tấn công),
    KHÔNG có bước né đúng tinh thần "cứ lao thẳng vào giữa lằn đạn" của kit — mirror Y
    HỆT cannot_block() (cùng lý do thiết kế, cấm CẢ 2 lệnh phòng thủ chuẩn thay vì chỉ
    1). Cog (cogs/combat.py) gọi hàm này TRƯỚC khi cho phép set_evade(), tự trả lỗi rõ
    ràng thay vì cho né 1 lượt vô nghĩa."""
    return is_mortenax(player, key_field)


def bypasses_sanity_skill_lock(player: dict, key_field: str = "identity_key") -> bool:
    """True nếu `player` là Mortenax Blade — id này ĐƯỢC PHÉP dùng /skill kể cả khi
    Sanity đang ở mức Hoảng Loạn sâu (<= -20, kể cả đúng -45 lúc đủ điều kiện biến hình
    EGO "Fornax Ex Corpore") — id này không có khái niệm "mất kiểm soát vì Sanity",
    ngược lại Sanity càng âm càng gần lúc bung sức mạnh thật.

    ⚠️ TÍCH HỢP BẮT BUỘC: battle.py/dungeon_battle.py (nơi gate /skill theo Sanity <=
    -20, xem guide.py mục 3️⃣) PHẢI tự gọi hàm này TRƯỚC gate Sanity mặc định và bỏ qua
    gate đó nếu trả True — module này KHÔNG có quyền tự sửa gate nằm ở 2 file engine
    không có trong module này."""
    return is_mortenax(player, key_field)


# =================================================================
# "Nhục Thân Bất Hoại" + Blazing Flames — % giảm thương
# =================================================================
def _hp_lost_percent(player: dict) -> float:
    max_hp = player.get("max_hp") or 1
    lost = max(0, max_hp - player.get("hp", 0))
    return lost / max_hp


def nhuc_than_bat_hoai_reduction(player: dict) -> float:
    """% giảm thương từ Nhục Thân Bất Hoại — mỗi 5% HP đã mất => +2.5%, kẹp 40%."""
    steps = _hp_lost_percent(player) // NHUC_THAN_STEP_HP_PERCENT
    return min(NHUC_THAN_MAX_REDUCTION, steps * NHUC_THAN_STEP_REDUCTION)


def total_damage_reduction(player: dict) -> float:
    """Tổng % giảm thương CỘNG THẲNG (Nhục Thân Bất Hoại + 50% nếu đang Blazing
    Flames), kẹp trần TOTAL_DMG_REDUCTION_CAP (90%) — ĐÃ XÁC NHẬN cộng thẳng, không
    nhân (1-a)(1-b)."""
    reduction = nhuc_than_bat_hoai_reduction(player)
    if player.get("mortenax_transformed"):
        reduction += BLAZING_FLAMES_REDUCTION
    return min(TOTAL_DMG_REDUCTION_CAP, reduction)


def apply_incoming_reduction(player: dict, dmg: int, key_field: str = "identity_key") -> int:
    """Nhân `dmg` sắp trừ vào `player` với (1 - total_damage_reduction()) — gọi hàm
    này SAU khi đã tính xong Kháng Sát Thương (Slash/Pierce/Blunt)/Fragile, TRƯỚC khi
    trừ HP thật. No-op (trả nguyên dmg) nếu `player` không phải Mortenax Blade — AN
    TOÀN để gọi VÔ ĐIỀU KIỆN cho MỌI player ở điểm tính sát thương chung, không cần
    if is_mortenax() riêng ở nơi gọi (mirror phong cách gain_dsb_with_araya()).
    `key_field` — "identity_key" (battle.py, mặc định) hoặc "equip_key" (dungeon_battle.py)."""
    if dmg <= 0 or not is_mortenax(player, key_field):
        return dmg
    ensure_mortenax_state(player)
    return max(0, round(dmg * (1 - total_damage_reduction(player))))


# =================================================================
# Huyết Hỏa — tích theo HP mất, dùng thay HP khi cast skill, chặn tử vong 1 lần
# =================================================================
def add_bloodfire(player: dict, hp_lost: int, key_field: str = "identity_key") -> int:
    """Cộng thêm Huyết Hỏa = ĐÚNG số HP vừa mất thật (before - after, KHÔNG âm) — gọi
    NGAY SAU khi trừ HP xong (dù bị Huyết Hỏa/Blazing Flames chặn tử vong hay không,
    HP đã mất TRƯỚC lúc chặn vẫn tính). No-op nếu không phải Mortenax Blade hoặc
    hp_lost <= 0. Trả về tổng Huyết Hỏa MỚI. `key_field` — xem apply_incoming_reduction()."""
    if hp_lost <= 0 or not is_mortenax(player, key_field):
        return player.get("mortenax_bloodfire", 0)
    ensure_mortenax_state(player)
    player["mortenax_bloodfire"] += hp_lost
    return player["mortenax_bloodfire"]


def spend_bloodfire(player: dict, amount: int) -> bool:
    """Tiêu ĐÚNG `amount` Huyết Hỏa NẾU đủ — trả True/False, KHÔNG trừ gì nếu không
    đủ (mirror remove_item() core/inventory.py: tất cả-hoặc-không-gì)."""
    ensure_mortenax_state(player)
    if player["mortenax_bloodfire"] < amount:
        return False
    player["mortenax_bloodfire"] -= amount
    return True


def spend_bloodfire_for_skill_cost(player: dict, hp_cost: int) -> tuple[int, int] | None:
    """Dùng khi 1 Skill tốn HP để kích hoạt (VD Flame Charge -25hp, EGO2 -50hp) —
    Huyết Hỏa "có thể dùng THAY cho hp bị tiêu hao". Ưu tiên trừ Huyết Hỏa TRƯỚC (đúng
    tinh thần "Huyết Hỏa là tài nguyên phụ để đỡ cho HP thật"), phần CÒN THIẾU (nếu
    Huyết Hỏa không đủ bù hết) mới trừ thẳng vào HP.

    ⚠️ BẢN VÁ: hàm này giờ TỰ kiểm tra affordability (phần HP còn thiếu phải < HP hiện
    có, tức trả phí xong vẫn còn ít nhất 1 HP) TRƯỚC KHI trừ bất kỳ gì — trả về None và
    KHÔNG đụng gì tới player (kể cả Huyết Hỏa) nếu không đủ trả. Bản trước đây trừ
    Huyết Hỏa NGAY rồi mới để nơi gọi tự kiểm tra HP, khiến 1 lần bấm EGO2 thất bại vẫn
    mất oan Huyết Hỏa đã trừ — sửa lại thành tất-cả-hoặc-không-gì (mirror
    spend_bloodfire()/remove_item()).

    Trả về (hp_that_da_tru, bloodfire_da_dung) nếu đủ trả — nơi gọi tự áp hp_that_da_tru
    vào player["hp"] (KHÔNG tự trừ ở đây)."""
    ensure_mortenax_state(player)
    bloodfire_available = player["mortenax_bloodfire"]
    bloodfire_used = min(bloodfire_available, hp_cost)
    hp_to_deduct = hp_cost - bloodfire_used
    if hp_to_deduct >= player.get("hp", 0):
        return None  # Không đủ trả (kể cả dùng hết Huyết Hỏa) -> KHÔNG trừ gì cả.
    player["mortenax_bloodfire"] -= bloodfire_used
    return hp_to_deduct, bloodfire_used


def maybe_absorb_lethal(player: dict, hp_before: int, hp_after_raw: int, key_field: str = "identity_key") -> tuple[int, bool]:
    """Gọi NGAY TRƯỚC KHI GHI `player["hp"] = hp_after_raw` thật sự — `hp_after_raw`
    là HP sau khi trừ dmg NHƯNG CHƯA kẹp sàn 0 (có thể âm). Trả về (hp_final,
    absorbed: bool) để nơi gọi ghi thẳng `player["hp"] = hp_final`.
    `key_field` — xem apply_incoming_reduction().

    2 NHÁNH (No-op — trả nguyên hp_after_raw kẹp sàn 0, absorbed=False — nếu không
    phải Mortenax Blade hoặc hp_after_raw > 0, tức chưa tới lúc chết):
        1. ĐANG Blazing Flames: hp_after_raw <= 0 -> KHÔNG dùng Huyết Hỏa (transform tự
           có cơ chế riêng, xem docstring EGO Fornax Ex Corpore) -> trả về
           TRANSFORM_REVERT_HP (199), tự đặt lại player["mortenax_transformed"]=False
           và player["sanity"]=TRANSFORM_REVERT_SANITY (nơi gọi KHÔNG cần tự làm lại,
           hàm này set thẳng luôn vì đây là hệ quả BẮT BUỘC đi kèm, không tách rời
           được) — absorbed=True.
        2. KHÔNG Blazing Flames, hp_after_raw <= 0, CÒN Huyết Hỏa (> 0): tiêu SẠCH
           Huyết Hỏa như "thanh máu số 2", giữ HP ở mức 1 — absorbed=True. Hết Huyết
           Hỏa (0) thì KHÔNG chặn được nữa, trả về hp_after_raw kẹp sàn 0 (chết thật,
           absorbed=False)."""
    if not is_mortenax(player, key_field) or hp_after_raw > 0:
        return max(0, hp_after_raw), False
    ensure_mortenax_state(player)

    if player["mortenax_transformed"]:
        player["mortenax_transformed"] = False
        player["sanity"] = TRANSFORM_REVERT_SANITY
        return TRANSFORM_REVERT_HP, True

    if player["mortenax_bloodfire"] > 0:
        player["mortenax_bloodfire"] = 0
        return 1, True

    return 0, False


# =================================================================
# Karma
# =================================================================
def gain_karma(player: dict, sources: int = 1, key_field: str = "identity_key") -> int:
    """Cộng thêm Karma — `sources` = số NGUỒN sát thương KHÁC NHAU vừa đánh trúng
    `player` TRONG CÙNG 1 LƯỢT (PvP luôn 1 vì chỉ có 1 đối thủ; Dungeon = số Quái đã
    ra đòn trúng Mortenax Blade trong lượt đó — nơi gọi tự đếm, xem patch resolve_turn
    ở dungeon_battle.py). No-op nếu không phải Mortenax Blade. Trả về Karma MỚI.
    `key_field` — xem apply_incoming_reduction().

    ⚠️ Nếu Skill 5 "FACE ME" đang hiệu lực trong ĐÚNG lượt này
    (player["mortenax_face_me_active"], xem activate_face_me()) — MỖI nguồn đánh
    trúng cộng THÊM +1 Karma (tổng = sources * 2 thay vì sources * 1) — đúng spec
    "số tầng Karma nhận được từ mỗi đòn bị đánh tăng thêm 1"."""
    if sources <= 0 or not is_mortenax(player, key_field):
        return player.get("mortenax_karma", 0)
    ensure_mortenax_state(player)
    bonus_per_source = 1 if player.get("mortenax_face_me_active") else 0
    player["mortenax_karma"] += sources * (1 + bonus_per_source)
    return player["mortenax_karma"]


def gain_karma_on_skill4_use(player: dict, key_field: str = "identity_key") -> int:
    """+1 Karma mỗi lần TỰ MÌNH dùng Skill 4 "A Rain of Blades Seals Fate" (bất kể
    đòn chính — giờ gõ tay được qua /skill sau khi Blazing Flames, xem SKILL4_NAME +
    skill_hp_cost() — hay đòn phụ miễn phí) — TÁCH RIÊNG khỏi gain_karma() (vốn cho
    lượt BỊ đánh) vì đây là nguồn Karma từ HÀNH ĐỘNG CỦA CHÍNH MÌNH, không phải bị
    tấn công.

    ⚠️ BUGFIX: hàm này TRƯỚC ĐÂY không nhận `key_field`, luôn gọi is_mortenax(player)
    mặc định "identity_key" — ĐÚNG cho battle.py nhưng SAI cho dungeon_battle.py (dùng
    "equip_key"), khiến Karma từ việc tự dùng Skill 4 KHÔNG cộng được trong Dungeon.
    `key_field` — xem apply_incoming_reduction()."""
    if not is_mortenax(player, key_field):
        return player.get("mortenax_karma", 0)
    ensure_mortenax_state(player)
    player["mortenax_karma"] += 1
    return player["mortenax_karma"]


def activate_face_me(player: dict, key_field: str = "identity_key") -> bool:
    """Kích hoạt hiệu ứng của Skill 5 "FACE ME" (Phase 2) — ⚠️ THAY THẾ HOÀN TOÀN
    gain_karma_on_face_me_use() cũ (đã xoá): "FACE ME" KHÔNG tự cộng Karma khi dùng,
    mà CẮM CỜ player["mortenax_face_me_active"]=True cho ĐÚNG lượt này, khiến MỌI đòn
    bị trúng trong lượt cộng THÊM +1 Karma (xem gain_karma()) — đúng spec "số tầng
    Karma nhận được từ mỗi đòn bị đánh tăng thêm 1". Skill này KHÔNG gây sát thương
    thật (dmg=0-0 cố định trong data/identities.py, nơi gọi tự ép dmg=0 khi build kết
    quả, module này không đụng gì tới phần dmg).

    ⚠️ TÍCH HỢP: phần "khiêu khích toàn bộ mục tiêu khác tấn công mình" (ép AI Quái/
    đối thủ đổi mục tiêu về `player`) PHẢI được nơi gọi (battle.py/dungeon_battle.py,
    tầng chọn mục tiêu AI) tự đọc cờ này và ép hướng đòn — module này KHÔNG có quyền
    truy cập danh sách mục tiêu AI nên chỉ cắm cờ, không tự đổi target được.

    Trả False (no-op) nếu không phải Mortenax Blade."""
    if not is_mortenax(player, key_field):
        return False
    ensure_mortenax_state(player)
    player["mortenax_face_me_active"] = True
    return True


def clear_face_me_flag(player: dict) -> None:
    """Gọi ở CUỐI resolve_turn() (SAU khi mọi đòn trong lượt đã resolve xong, cùng
    chỗ gọi maybe_trigger_karma_free_skill()) — tắt hiệu ứng +1 Karma/đòn bị trúng của
    "FACE ME", CHỈ có tác dụng ĐÚNG 1 lượt đã dùng, KHÔNG kéo dài sang lượt kế tiếp.
    An toàn để gọi VÔ ĐIỀU KIỆN cho MỌI player (no-op nếu chưa từng bật/không phải
    Mortenax Blade)."""
    player["mortenax_face_me_active"] = False


def gain_karma_on_flame_charge_use(player: dict, key_field: str = "identity_key") -> int:
    """+1 Karma ("Trà Hết Nhân Quả") mỗi lần TỰ MÌNH dùng Skill 1 "Flame Charge" — gọi
    NGAY SAU khi đã tính xong dmg Flame Charge (xem flame_charge_damage()). No-op (trả
    nguyên Karma hiện có) nếu không phải Mortenax Blade. `key_field` — xem
    apply_incoming_reduction()."""
    if not is_mortenax(player, key_field):
        return player.get("mortenax_karma", 0)
    ensure_mortenax_state(player)
    player["mortenax_karma"] += 1
    return player["mortenax_karma"]


def drain_flame_charge_sanity(player: dict, key_field: str = "identity_key") -> int:
    """BẢN SỬA 27/08/2026 — trừ thẳng FLAME_CHARGE_SANITY_DRAIN (10) Tinh Thần mỗi lần
    TỰ MÌNH dùng Skill 1 "Flame Charge", kẹp sàn -45 (KHÔNG có trần trên vì đây luôn là
    trừ). Gọi CÙNG chỗ với gain_karma_on_flame_charge_use() (thứ tự không quan trọng,
    2 hàm không đụng chung field) — ĐỘC LẬP hoàn toàn với chi phí HP/Huyết Hỏa
    (skill_hp_cost()/spend_bloodfire_for_skill_cost()), KHÔNG dùng Huyết Hỏa để đỡ
    khoản Tinh Thần này (Huyết Hỏa chỉ thay được cho HP, không thay được Tinh Thần).

    No-op (trả nguyên Tinh Thần hiện có) nếu không phải Mortenax Blade. `key_field` —
    xem apply_incoming_reduction()."""
    if not is_mortenax(player, key_field):
        return player.get("sanity", 0)
    player["sanity"] = max(-45, player.get("sanity", 0) - FLAME_CHARGE_SANITY_DRAIN)
    return player["sanity"]


def flame_charge_damage(hp_lost: int) -> int:
    """Sát thương THÔ (chưa qua Kháng/giảm thương mục tiêu) của Skill 1 "Flame Charge"
    = ĐÚNG số HP vừa mất thật đợt này (`hp_lost`, before-after, ưu tiên trừ Huyết Hỏa
    trước qua spend_bloodfire_for_skill_cost() — nếu Huyết Hỏa đỡ hết FLAME_CHARGE_HP_COST
    thì hp_lost thật = 0, dmg Flame Charge = 0, đúng tinh thần "căn cứ vào HP MẤT đợt
    này") nhân FLAME_CHARGE_DMG_MULTIPLIER (x3)."""
    return max(0, hp_lost) * FLAME_CHARGE_DMG_MULTIPLIER


def apply_blood_feast_effect(player: dict, damage_dealt: int, key_field: str = "identity_key") -> dict:
    """Gọi NGAY SAU khi Skill 3 "Blood Feast" đã roll xong sát thương THẬT (đã qua
    Kháng/giảm thương của mục tiêu) — hồi CỐ ĐỊNH BLOOD_FEAST_HEAL_FIXED (500) HP
    (KHÔNG kẹp trần riêng nào ngoài max_hp hiện tại, KHÔNG còn tính theo %dmg gây ra
    như bản trước), đồng thời cộng thẳng BLOOD_FEAST_KARMA_GAIN (2) Karma — KHÔNG qua
    gain_karma() (đây là Karma từ hành động của chính mình, không phải bị đánh trúng,
    mirror gain_karma_on_skill4_use()). `key_field` — xem apply_incoming_reduction().

    `damage_dealt` CHỈ dùng làm điều kiện "đòn có thực sự trúng đích hay không" (VD 0
    nếu bị Clash thua/Block chặn hết) — KHÔNG còn ảnh hưởng gì tới lượng HP hồi (đã
    tách khỏi %dmg theo spec mới). No-op (trả {"healed": 0, "karma_gained": 0}) nếu
    không phải Mortenax Blade hoặc `damage_dealt` <= 0.

    Trả về {"healed": int, "karma_gained": int, "karma_after": int} — "healed" là số
    HP THẬT SỰ đã hồi (có thể thấp hơn BLOOD_FEAST_HEAL_FIXED nếu đã gần đầy máu)."""
    if not is_mortenax(player, key_field) or damage_dealt <= 0:
        return {"healed": 0, "karma_gained": 0}
    ensure_mortenax_state(player)
    max_hp = player.get("max_hp", 0) or 0
    hp_before = player.get("hp", 0)
    hp_after = min(max_hp, hp_before + BLOOD_FEAST_HEAL_FIXED) if max_hp else hp_before + BLOOD_FEAST_HEAL_FIXED
    player["hp"] = hp_after
    player["mortenax_karma"] += BLOOD_FEAST_KARMA_GAIN
    return {
        "healed": hp_after - hp_before,
        "karma_gained": BLOOD_FEAST_KARMA_GAIN,
        "karma_after": player["mortenax_karma"],
    }


def maybe_trigger_karma_free_skill(player: dict, key_field: str = "identity_key") -> dict | None:
    """Gọi 1 LẦN Ở CUỐI resolve_turn() cho MỌI Mortenax Blade còn sống (giống
    _maybe_ryoshu_dihui_auto_trigger()) — Bị Động của Skill 4: nếu Karma đã đạt
    KARMA_FREE_SKILL_TRIGGER (7), tự trừ Karma và trả về 1 dict báo hiệu để nơi gọi TỰ
    roll thêm 1 phát Skill 4 (dùng SKILL4_DICE/DMG_MIN/DMG_MAX ở trên) nhắm vào đối
    thủ hiện tại — KHÔNG đụng player["skill_cooldowns"][SKILL4_NAME] (đòn phụ này độc
    lập hoàn toàn với CD chính).

    ⚠️ SỬA THEO SPEC: nhánh này KHÔNG còn đòi hỏi Huyết Hỏa nữa — Bị Động (Karma) và
    chủ động bỏ qua CD bằng Huyết Hỏa (xem can_bypass_skill4_cooldown_with_bloodfire())
    là 2 CƠ CHẾ ĐỘC LẬP, KHÔNG cộng dồn điều kiện như bản trước.

    ⚠️ BUGFIX (28/08/2026): hàm này TRƯỚC ĐÂY không nhận `key_field`, luôn gọi
    is_mortenax(player) mặc định "identity_key" — ĐÚNG cho battle.py nhưng SAI cho
    dungeon_battle.py (dùng "equip_key"). Vì hàm KHÔNG có tham số để dungeon_battle.py
    truyền "equip_key" vào, is_mortenax(player) LUÔN trả False cho Mortenax Blade
    trong Dungeon (player.get("identity_key") không tồn tại trên player dict Dungeon)
    -> hàm LUÔN trả None dù Karma đã đủ 7 tầng, khiến "A Rain of Blades Seals Fate"
    KHÔNG BAO GIỜ tự bồi thêm trong Dungeon (chỉ hoạt động đúng ở PvP/World Corrosion
    Battle qua battle.py). Nơi gọi trong dungeon_battle.py PHẢI cập nhật lời gọi thành
    `mortenax.maybe_trigger_karma_free_skill(player, key_field="equip_key")` để vá lỗi
    này — battle.py giữ nguyên hành vi cũ vì mặc định vẫn là "identity_key".

    ⚠️ BẢN SỬA MỚI: Bị Động này giờ CÒN ĐÒI HỎI THÊM đang ở dạng Blazing Flames
    (is_transformed()) — "A Rain of Blades Seals Fate" vốn là Skill Phase 2, CHỈ mở
    khoá được sau khi dùng EGO "Fornax Ex Corpore" biến hình (xem find_skill()/
    _find_skill() route sang phase2_skill_list khi is_transformed()), nên Bị Động tự
    bồi thêm 1 phát của CHÍNH Skill đó cũng phải tuân theo ĐÚNG điều kiện mở khoá này
    — trước bản vá này, Bị Động có thể tự bắn ngay cả khi CHƯA từng biến hình (Karma
    tích đủ 7 tầng ngay từ Phase 1), tự dùng 1 Skill về mặt luật lẽ ra chưa mở khoá.
    Karma VẪN tích luỹ bình thường (KHÔNG giới hạn/KHÔNG mất) trong lúc chưa biến
    hình — chỉ riêng việc TỰ BẮN bị hoãn lại tới khi đã Blazing Flames, giữ nguyên
    y hệt số Karma đã tích được cho tới lúc đó (không reset/không phạt gì).

    Trả về None nếu chưa đủ Karma, chưa Blazing Flames, hoặc không phải Mortenax
    Blade. Trả về dict {"triggered": True, "karma_before": int, "karma_after": int,
    "skill_name": str, "image_url": str} nếu vừa kích hoạt — nơi gọi tự build log/embed.

    ⚠️ BUGFIX (bổ sung image_url): TRƯỚC bản vá này, dict trả về CHỈ có
    triggered/karma_before/karma_after — KHÔNG có "skill_name"/"image_url", khiến nơi
    build embed (battle.py/dungeon_battle.py + cogs/combat.py) không có gì để gọi
    embed.set_image() cho đòn bồi này (khác hẳn araya.py::maybe_shatter_araya() luôn
    trả kèm "image_url" ARAYA_IMAGE_URL) — đòn bồi CHỈ hiện được dòng text log, KHÔNG
    BAO GIỜ hiện ảnh dù data/egos.py::EGO_DB["mortenax blade"]["skill_images"]["A Rain
    of Blades Seals Fate"] đã có sẵn ảnh thật. Giờ tự tra ảnh qua
    core.models.get_skill_image(MORTENAX_KEY, SKILL4_NAME) NGAY TẠI ĐÂY (import trễ để
    tránh vòng lặp import, giống core/damage_types.py::get_damage_type_for_action()),
    để nơi gọi CHỈ CẦN đọc evt["image_url"] y hệt cách đã làm cho Araya, KHÔNG cần tự
    tra data/egos.py riêng cho case này."""
    if not is_mortenax(player, key_field):
        return None
    ensure_mortenax_state(player)
    if player["mortenax_karma"] < KARMA_FREE_SKILL_TRIGGER:
        return None
    if not is_transformed(player, key_field):
        return None  # Karma đủ nhưng CHƯA Blazing Flames -> giữ nguyên, chờ biến hình.

    karma_before = player["mortenax_karma"]
    if KARMA_TRIGGER_RESET_TO_ZERO:
        player["mortenax_karma"] = 0
    else:
        player["mortenax_karma"] -= KARMA_FREE_SKILL_TRIGGER

    from core.models import get_skill_image  # import trễ, xem ghi chú trên
    image_url = get_skill_image(MORTENAX_KEY, SKILL4_NAME)

    return {
        "triggered": True,
        "karma_before": karma_before,
        "karma_after": player["mortenax_karma"],
        "skill_name": SKILL4_NAME,
        "image_url": image_url,
    }


def can_bypass_skill4_cooldown_with_bloodfire(player: dict, key_field: str = "identity_key") -> bool:
    """True nếu ĐANG Blazing Flames (is_transformed() — trạng thái E.G.O, xem
    apply_transform()) VÀ đủ SKILL4_BLOODFIRE_BYPASS_COST (20) Huyết Hỏa, để CHỦ ĐỘNG
    dùng Skill 4 THÊM 1 LẦN "miễn phí" ngay lập tức dù đang trong Cooldown — nơi gọi
    (roll_skill() ở battle.py/dungeon_battle.py) tự hỏi/kiểm tra điều kiện này TRƯỚC
    khi chặn theo player["skill_cooldowns"][SKILL4_NAME] như 1 Skill bình thường.

    ⚠️ THEO SPEC MỚI: cơ chế này CHỈ dùng được lúc đang Blazing Flames (E.G.O) — NGOÀI
    trạng thái đó (chưa `/ego` biến hình), dù Huyết Hỏa có đủ 20 hay không, Skill 4
    vẫn phải chờ hết Cooldown như 1 Skill bình thường, KHÔNG có đường né nào cả. Trước
    bản sửa này hàm chỉ xét đủ Huyết Hỏa mà KHÔNG xét trạng thái biến hình — đã sửa
    lại đúng spec."""
    ensure_mortenax_state(player)
    if not is_transformed(player, key_field):
        return False
    return player.get("mortenax_bloodfire", 0) >= SKILL4_BLOODFIRE_BYPASS_COST


def spend_bloodfire_to_bypass_skill4_cooldown(player: dict) -> bool:
    """Trừ ĐÚNG SKILL4_BLOODFIRE_BYPASS_COST (20) Huyết Hỏa để dùng Skill 4 THÊM 1 LẦN
    "miễn phí" ngay dù đang trong Cooldown (chỉ gọi được SAU KHI
    can_bypass_skill4_cooldown_with_bloodfire() đã xác nhận True — nghĩa là ĐANG
    Blazing Flames/E.G.O, hàm này KHÔNG tự kiểm tra lại điều kiện đó, chỉ lo trừ Huyết
    Hỏa) — trả True nếu đủ trả (đã trừ), False nếu không đủ (KHÔNG trừ gì).

    ⚠️ THEO SPEC: đây là 1 đòn đánh CHEN NGANG, KHÔNG PHẢI reset Cooldown — đồng hồ CD
    gốc của Skill 4 (nếu đang đếm dở từ lần dùng CD-based trước đó) TIẾP TỤC CHẠY
    BÌNH THƯỜNG, hoàn toàn không bị ảnh hưởng bởi lần dùng free này. Nơi gọi KHÔNG
    được đặt player["skill_cooldowns"][SKILL4_NAME] = SKILL4_COOLDOWN (không bắt đầu
    1 CD mới) VÀ cũng KHÔNG được đụng vào giá trị CD hiện có (không rút ngắn/kéo dài
    CD đang đếm dở) — hoàn toàn tách biệt khỏi vòng đời Cooldown thật của Skill 4."""
    return spend_bloodfire(player, SKILL4_BLOODFIRE_BYPASS_COST)


def roll_skill4_damage() -> int:
    """Roll dmg thô Skill 4 (chưa qua Kháng/giảm thương) — dùng CHUNG cho đòn chính
    (qua roll_skill bình thường, nếu Skill 4 đã được khai trong data/identities.py thì
    KHÔNG cần gọi hàm này, engine tự roll theo skill_list) LẪN đòn phụ miễn phí
    (maybe_trigger_karma_free_skill() chỉ báo hiệu, KHÔNG tự roll dmg — nơi gọi ở
    battle.py/dungeon_battle.py gọi hàm này để lấy số dmg thô)."""
    return sum(random.randint(SKILL4_DMG_MIN, SKILL4_DMG_MAX) for _ in range(SKILL4_DICE))


# =================================================================
# Transform "Blazing Flames" (EGO 1 "Fornax Ex Corpore")
# =================================================================
def is_transformed(player: dict, key_field: str = "identity_key") -> bool:
    """`key_field` khác nhau giữa 2 engine (battle.py: "identity_key", dungeon_battle.py:
    "equip_key") — mirror ĐÚNG quy ước is_mortenax()/cannot_block()/cannot_evade() ở
    trên. ⚠️ SỬA LỖI: trước bản này hàm luôn gọi is_mortenax(player) KHÔNG truyền
    key_field -> ngầm định "identity_key" bất kể nơi gọi là engine nào. Vì player dict
    của Dungeon (core/dungeon_battle.py) chỉ có "equip_key" (không có "identity_key"),
    is_mortenax(player) ở đó LUÔN trả False -> is_transformed() LUÔN False trong
    Dungeon dù player["mortenax_transformed"] đang thật sự True (đã /ego biến hình) —
    khiến EGO2 "Tenax Per Ignem", route Skill Phase 2, VÀ ảnh Blazing Flames đều
    không bao giờ kích hoạt được trong Dungeon. dungeon_battle.py giờ PHẢI truyền
    key_field="equip_key" ở mọi lệnh gọi hàm này (xem các điểm gọi đã cập nhật)."""
    return is_mortenax(player, key_field) and player.get("mortenax_transformed", False)


def can_transform_awaken(player: dict, key_field: str = "identity_key") -> bool:
    """Điều kiện CỨNG để dùng EGO "Fornax Ex Corpore": Sanity == -45 VÀ hp < 250 —
    KHÔNG dùng logic "Sanity < 0 là đủ" mặc định của roll_ego(). Battle.py cần
    special-case y hệt Angelica (`if identity_key == MORTENAX_KEY: ...`) TRƯỚC khi
    chạm vào nhánh is_corrosion mặc định.

    `key_field` — xem CẢNH BÁO ở is_transformed() ngay phía trên: cùng lỗi y hệt
    (is_mortenax(player) không truyền key_field -> luôn False trong Dungeon) từng
    khiến Mortenax Blade KHÔNG BAO GIỜ biến hình được trong Dungeon (chỉ hoạt động
    đúng ở PvP) — dungeon_battle.py giờ PHẢI truyền key_field="equip_key"."""
    if not is_mortenax(player, key_field) or player.get("mortenax_transformed"):
        return False
    return player.get("sanity", 0) <= TRANSFORM_SANITY_REQUIRED and player.get("hp", 0) < TRANSFORM_HP_THRESHOLD


def apply_transform(player: dict) -> None:
    """Áp thẳng hiệu ứng biến hình — max_hp=999, CỘNG THÊM 549 hp (KHÔNG hồi đầy),
    set cờ mortenax_transformed=True. Gọi SAU KHI can_transform_awaken() đã True."""
    ensure_mortenax_state(player)
    player["max_hp"] = TRANSFORM_MAX_HP
    player["hp"] = min(TRANSFORM_MAX_HP, player.get("hp", 0) + TRANSFORM_HP_GAIN)
    player["mortenax_transformed"] = True


# =================================================================
# EGO 2 "Tenax Per Ignem" — chia đều dmg cho tối đa 5 mục tiêu
# =================================================================
def can_use_ego2(player: dict) -> bool:
    return is_transformed(player)


def split_ego2_damage(num_targets: int) -> int:
    """Sát thương MỖI mục tiêu khi dùng EGO2 — chia đều EGO2_TOTAL_DAMAGE cho
    min(EGO2_MAX_TARGETS, num_targets) mục tiêu thật đang sống. PvP (chỉ 1 đối thủ) ->
    num_targets=1 -> trả nguyên EGO2_TOTAL_DAMAGE (không chia gì cả, vì chỉ có 1 mục
    tiêu). num_targets <= 0 -> trả 0 (an toàn, không nên xảy ra với data hợp lệ)."""
    if num_targets <= 0:
        return 0
    return EGO2_TOTAL_DAMAGE // min(EGO2_MAX_TARGETS, num_targets)


# =================================================================
# "Infinite Fury" — CHỈ hoạt động khi đang Blazing Flames
# =================================================================
def maybe_redirect_infinite_fury(target_player: dict, mortenax_player: dict, target_is_ally: bool) -> bool:
    """Gọi SAU KHI đã check House of Spiders redirect (nếu có) — CHỈ áp dụng khi
    `mortenax_player` đang Blazing Flames VÀ đòn sắp tới đang nhắm vào 1 ĐỒNG ĐỘI của
    Mortenax Blade (`target_is_ally`, do nơi gọi tự xác định — Dungeon nhiều Fixer/
    World Corrosion squad mode). Roll 50% — True nghĩa là nơi gọi PHẢI đổi mục tiêu
    đòn đó sang chính `mortenax_player` thay vì `target_player` gốc."""
    if not is_transformed(mortenax_player) or not target_is_ally:
        return False
    return random.random() < INFINITE_FURY_REDIRECT_CHANCE


def infinite_fury_dmg_multiplier(mortenax_player: dict, target_is_self_or_ally: bool) -> float:
    """+30% dmg NHẬN VÀO cho mục tiêu KHÔNG PHẢI bản thân Mortenax Blade/đồng minh của
    nó, CHỈ khi đang Blazing Flames — trả 1.0 (trung tính) nếu không đủ điều kiện.
    `target_is_self_or_ally` do nơi gọi tự xác định (target chính là mortenax_player
    hoặc 1 đồng đội cùng phe với nó)."""
    if not is_transformed(mortenax_player) or target_is_self_or_ally:
        return 1.0
    return 1.0 + INFINITE_FURY_DMG_BONUS


def infinite_fury_squad_multiplier(players: dict, key_field: str = "equip_key") -> float:
    """Bản GỘP SẴN của infinite_fury_dmg_multiplier() cho Dungeon (nhiều Fixer) — thay
    vì mỗi điểm trừ HP Quái phải tự dò xem "có Mortenax Blade nào đang Blazing Flames
    trong đội hình không" rồi mới gọi infinite_fury_dmg_multiplier(), gộp thẳng thành 1
    lời gọi DUY NHẤT: quét toàn bộ `players` (dict[uid, player] của DungeonRun), CÒN
    SỐNG (hp > 0), tìm 1 Mortenax Blade đang Blazing Flames -> áp dụng +30% dmg NHẬN
    VÀO cho MỌI Quái/Boss (Quái không phải "bản thân/đồng minh" của Mortenax, nên luôn
    rơi vào nhánh target_is_self_or_ally=False) do BẤT KỲ thành viên nào trong đội gây
    ra — đúng tinh thần "Infinite Fury" là 1 aura toàn đội khi Mortenax nổi điên, không
    riêng gì đòn của chính Mortenax Blade.

    Trả 1.0 (trung tính, an toàn 100%) nếu không có Mortenax Blade nào đang Transformed
    còn sống trong `players` — nhân THẲNG vào multiplier sát thương SẮP gây lên Quái đã
    có sẵn (VD `enemy_frag`), giống hệt cách Fragile/Bladetrail đã làm ở
    core/dungeon_battle.py::resolve_turn()."""
    for p in players.values():
        if p.get("hp", 0) > 0 and is_mortenax(p, key_field) and is_transformed(p):
            return infinite_fury_dmg_multiplier(p, target_is_self_or_ally=False)
    return 1.0


# =================================================================
# WRAPPER TIỆN DỤNG — dùng cho core/dungeon_battle.py (KHÔNG có 1 hàm _deal_damage()
# trung tâm như battle.py, sát thương người chơi bị trừ TRỰC TIẾP tại ~8 điểm rải rác
# trong resolve_turn() dạng `player["hp"] = max(0, player["hp"] - X)`). Hàm này GỘP
# CẢ 4 bước (giảm thương -> chặn tử vong -> tích Huyết Hỏa -> tích Karma) thành 1 lời
# gọi DUY NHẤT, AN TOÀN 100% cho player KHÔNG phải Mortenax Blade (hành vi y hệt dòng
# gốc `max(0, player["hp"] - dmg)`, không đổi gì) — cho phép patch dungeon_battle.py
# bằng ĐÚNG 1 kiểu tìm/thay (xem mortenax_patch_dungeon_battle.md).
# =================================================================
def apply_player_hit(player: dict, dmg: int, key_field: str = "identity_key") -> int:
    """Thay THẲNG cho `player["hp"] = max(0, player["hp"] - dmg)` ở MỌI điểm
    dungeon_battle.py trừ HP người chơi do 1 Quái/Boss gây ra. Mỗi lời gọi = ĐÚNG 1
    nguồn sát thương (1 Quái) vừa đánh trúng trong lượt này -> gain_karma(player, 1)
    tự cộng dồn đúng theo SỐ LẦN hàm này được gọi trong 1 lượt (nhiều Quái cùng đánh
    trúng Dungeon -> tự nhiên gọi hàm này nhiều lần -> Karma cộng đúng số đó, KHÔNG
    cần đếm thủ công riêng). Trả về HP MỚI, gán thẳng vào player["hp"].

    ⚠️ `key_field` — dungeon_battle.py dùng "equip_key" (KHÔNG PHẢI "identity_key"
    mặc định của battle.py) để tra id đang mặc trên `player` dict — TẤT CẢ điểm gọi
    hàm này trong dungeon_battle.py PHẢI truyền key_field="equip_key", nếu không
    is_mortenax() bên trong sẽ luôn trả False (tra nhầm field không tồn tại trên
    player dict Dungeon) và toàn bộ Nhục Thân Bất Hoại/Huyết Hỏa/Karma-khi-bị-đánh sẽ
    lặng lẽ KHÔNG hoạt động trong Dungeon dù vẫn chạy đúng ở PvP."""
    if not is_mortenax(player, key_field):
        return max(0, player.get("hp", 0) - dmg)
    ensure_mortenax_state(player)
    dmg = apply_incoming_reduction(player, dmg, key_field)
    hp_before = player["hp"]
    hp_after_raw = hp_before - dmg
    hp_final, _absorbed = maybe_absorb_lethal(player, hp_before, hp_after_raw, key_field)
    hp_lost = max(0, hp_before - hp_final)
    add_bloodfire(player, hp_lost, key_field)
    gain_karma(player, 1, key_field)
    return hp_final

# =================================================================
# 🖥️ UI/UX — hiển thị 4 tầng số liệu ẩn (Huyết Hỏa, Karma, % giảm thương, Blazing
# Flames) ở `/id` (cogs/identity.py) — TRƯỚC bản vá này, module chỉ có logic thuần,
# KHÔNG hề có bất kỳ hàm build-text nào cho người chơi TỰ XEM lại 4 số liệu này (khác
# hẳn Hardblood/Bloodied Hand/Ryōshū đều có field riêng ở /id/help.py) — người chơi
# dùng Mortenax Blade hoàn toàn "mù" trước các cơ chế nội tại của chính id mình.
# =================================================================

# Ngưỡng để bắt đầu hiện dòng cảnh báo "sắp đủ Karma" — cách KARMA_FREE_SKILL_TRIGGER
# (7) đúng 2 tầng trở xuống thì cảnh báo, tránh cảnh báo quá sớm (VD Karma=1) gây
# nhiễu loạn, nhưng vẫn đủ sớm để người chơi biết mà chuẩn bị/né đòn nếu muốn giữ Karma.
KARMA_WARNING_THRESHOLD = KARMA_FREE_SKILL_TRIGGER - 2  # = 5


def status_lines(player: dict, key_field: str = "identity_key") -> str | None:
    """Build 1 khối text hiển thị ĐẦY ĐỦ 4 tầng số liệu ẩn của Mortenax Blade — dùng ở
    `/id` (cogs/identity.py), chèn thành 1 field riêng (VD add_field_chunked(embed,
    "🩸🔥 Nội Tại — Mortenax Blade", mortenax.status_lines(live_player, key_field=...))),
    GIỐNG HỆT cách Hardblood/Ryōshū đã có field riêng ở đó.

    Trả về None (KHÔNG phải chuỗi rỗng) nếu `player` không phải Mortenax Blade — nơi
    gọi tự bỏ qua field này (mirror get_ryoshu_passive_text() không tồn tại cho id
    khác, generic "trả None thì không hiện field" quen thuộc trong dự án).

    ⚠️ VỀ CẢNH BÁO "Karma đủ 7 nhưng thiếu Huyết Hỏa": KHÔNG áp dụng nữa — theo ĐÚNG
    spec hiện tại (xem khối "BẢN SỬA THEO SPEC MỚI" ở đầu file + maybe_trigger_karma_free_skill()),
    Bị Động (Karma >= 7 tự bắn Skill 4 miễn phí) và Chủ Động (20 Huyết Hỏa để bỏ qua CD)
    là 2 CƠ CHẾ ĐỘC LẬP HOÀN TOÀN — Karma KHÔNG BAO GIỜ "treo" chờ Huyết Hỏa, tự bắn
    ngay khi đạt 7 dù Huyết Hỏa đang là 0. Thay vào đó hàm này hiện 2 cảnh báo ĐÚNG với
    spec thật:
        1. Karma >= KARMA_WARNING_THRESHOLD (5): "sắp tự động bồi thêm 1 phát Skill 4
           MIỄN PHÍ" — đúng cơ chế Bị Động thật.
        2. Huyết Hỏa >= SKILL4_BLOODFIRE_BYPASS_COST (20): "đủ Huyết Hỏa để CHỦ ĐỘNG
           dùng Skill 4 ngay dù đang Cooldown" — đúng cơ chế Chủ Động thật."""
    if not is_mortenax(player, key_field):
        return None
    ensure_mortenax_state(player)

    bloodfire = player.get("mortenax_bloodfire", 0)
    karma = player.get("mortenax_karma", 0)
    reduction_percent = round(total_damage_reduction(player) * 100)
    transformed = is_transformed(player, key_field)

    lines = [
        f"🩸 **Huyết Hỏa:** {bloodfire}",
        f"⚖️ **Karma:** {karma}/{KARMA_FREE_SKILL_TRIGGER}",
        f"🛡️ **Giảm thương hiện tại:** {reduction_percent}% (Nhục Thân Bất Hoại"
        + (" + Blazing Flames" if transformed else "") + f", trần {int(TOTAL_DMG_REDUCTION_CAP * 100)}%)",
        f"🔥 **Blazing Flames:** {'Có' if transformed else 'Không'}",
    ]

    if karma >= KARMA_FREE_SKILL_TRIGGER:
        if transformed:
            lines.append(
                "🔺 **Karma đã đủ 7 tầng!** Sẽ tự động bồi thêm 1 phát **A Rain of Blades "
                "Seals Fate** MIỄN PHÍ (Bị Động, KHÔNG tốn Huyết Hỏa) vào cuối lượt kế tiếp."
            )
        else:
            # ⚠️ Karma đủ NHƯNG chưa Blazing Flames -> Bị Động CHƯA kích hoạt được (xem
            # maybe_trigger_karma_free_skill()) — Karma vẫn giữ nguyên, chờ tới lúc biến
            # hình chứ KHÔNG mất đi.
            lines.append(
                "🔺 **Karma đã đủ 7 tầng** nhưng CHƯA Blazing Flames — Skill 4 vẫn chưa mở "
                "khoá nên Bị Động chưa tự bắn được. Karma vẫn giữ nguyên, sẽ tự bồi thêm 1 "
                "phát MIỄN PHÍ ngay khi biến hình (`/ego` lúc Sanity=-45 và HP thấp)."
            )
    elif karma >= KARMA_WARNING_THRESHOLD:
        lines.append(
            f"🔺 Karma sắp đủ 7 tầng (còn thiếu {KARMA_FREE_SKILL_TRIGGER - karma}) — "
            "gần tới lúc tự động bồi thêm 1 phát Skill 4 MIỄN PHÍ (cần đang Blazing Flames)."
        )

    if transformed and bloodfire >= SKILL4_BLOODFIRE_BYPASS_COST:
        lines.append(
            f"⚡ Đang Blazing Flames + đủ **{SKILL4_BLOODFIRE_BYPASS_COST}** Huyết Hỏa — "
            "có thể CHỦ ĐỘNG bồi thêm 1 phát **A Rain of Blades Seals Fate** MIỄN PHÍ "
            "ngay dù đang Cooldown (CD gốc không bị ảnh hưởng, vẫn đếm tiếp bình thường)."
        )
    elif not transformed and bloodfire >= SKILL4_BLOODFIRE_BYPASS_COST:
        lines.append(
            f"🔒 Có **{SKILL4_BLOODFIRE_BYPASS_COST}+** Huyết Hỏa nhưng CHƯA Blazing "
            "Flames — cơ chế né Cooldown bằng Huyết Hỏa CHỈ dùng được lúc đang E.G.O, "
            "Skill 4 vẫn phải chờ hết Cooldown như bình thường."
        )

    return "\n".join(lines)


def static_help_text() -> str:
    """Mô tả TĨNH (KHÔNG cần số liệu trận thật) cho `/help` (cogs/help.py) — mirror
    đúng cách has_hardblood()/has_bloodied_hand()/has_ryoshu_kit() đều có 1 khối text
    giải thích cơ chế nội tại ở đó, giúp người chơi CHƯA VÀO TRẬN đã hiểu sơ bộ 4 tầng
    số liệu ẩn của Mortenax Blade trước khi tự xem số liệu SỐNG qua `/id`
    (status_lines() ở trên) — TRƯỚC bản vá này id KHÔNG có bất kỳ dòng nào ở /help."""
    return (
        f"🩸 **Nhục Thân Bất Hoại:** mỗi {int(NHUC_THAN_STEP_HP_PERCENT * 100)}% HP đã mất "
        f"=> +{NHUC_THAN_STEP_REDUCTION * 100:.1f}% giảm thương, trần {int(NHUC_THAN_MAX_REDUCTION * 100)}%.\n"
        f"🔥 **Blazing Flames** *(E.G.O Fornax Ex Corpore)* — Sanity = {TRANSFORM_SANITY_REQUIRED} "
        f"và HP < {TRANSFORM_HP_THRESHOLD}: biến hình, +{int(BLAZING_FLAMES_REDUCTION * 100)}% giảm thương "
        f"CỘNG THẲNG (trần tổng {int(TOTAL_DMG_REDUCTION_CAP * 100)}%), Max HP tăng lên {TRANSFORM_MAX_HP}, "
        f"mở khoá Skill 4/FACE ME, MIỄN khoá Skill vì Hoảng Loạn.\n"
        f"🩸 **Huyết Hỏa:** tích = ĐÚNG số HP mất mỗi lần (bị đánh LẪN tự trả phí Skill/EGO) — "
        f"dùng thay HP khi thi triển Flame Charge/Skill 4 chính, chặn tử vong 1 lần (tiêu sạch, giữ 1 HP).\n"
        f"⚖️ **Karma:** tích luỹ KHÔNG giới hạn ngay từ đầu trận; đủ {KARMA_FREE_SKILL_TRIGGER} tầng VÀ "
        f"ĐANG Blazing Flames => tự động bồi thêm 1 phát Skill 4 MIỄN PHÍ (Bị Động, không tốn Huyết Hỏa "
        f"— karma đủ trước khi biến hình thì GIỮ NGUYÊN, chờ tới lúc biến hình mới tự bắn) — ĐỘC LẬP với "
        f"việc trả {SKILL4_BLOODFIRE_BYPASS_COST} Huyết Hỏa để CHỦ ĐỘNG dùng Skill 4 ngay dù đang Cooldown "
        f"(chủ động vẫn cần đang Blazing Flames vì Skill 4 chỉ mở khoá lúc đó).\n"
        f"🎯 **FACE ME:** khiêu khích — ép toàn bộ Quái/Boss (Dungeon) hoặc thực thể Ăn Mòn (Squad) "
        f"nhắm đúng Mortenax Blade trong lượt đó, mỗi đòn bị trúng cộng THÊM +1 Karma.\n"
        f"👉 Dùng `/id` khi đang trong trận để xem SỐ LIỆU SỐNG (Huyết Hỏa/Karma/%giảm thương hiện tại)."
    )