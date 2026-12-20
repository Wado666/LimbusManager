"""core/rodion.py   (đặt vào core/rodion.py)

"The House of Spiders: The Thumb Nursefather Rodion" (Season 7, 2026.06.25) — toàn bộ cơ
chế riêng của Rodion dưới dạng LOGIC THUẦN (không import discord, không import
core.models/battle/dungeon_battle -> không gây import vòng), cùng phong cách
core/house_of_spiders.py / core/mortenax.py: mọi trạng thái nằm trong chính dict `player`
(khoá bắt đầu bằng "rodion_"), nơi gọi tự lưu/đọc.

Nguồn số liệu: https://limbuscompany.wiki.gg/wiki/The_House_of_Spiders:_The_Thumb_Nursefather_Rodion
+ ảnh thẻ Skill người dùng gửi + đoạn passive người dùng dán. Chỗ nào wiki/ảnh KHÔNG nói rõ
đều ghi "⚠️ GIẢ ĐỊNH" ngay tại chỗ.

Bảng điểm gọi (hook) cần thêm vào battle.py / dungeon_battle.py: xem rodion_integration.md.
"""
RODION_KEY = "the thumb nursefather - rodion"
HEATHCLIFF_THUMB_KEY = "the thumb apprentice - heathcliff"  # ⚠️ chưa có trong IDENTITY_DB

# ---------------- Hằng số (số thật từ wiki) ----------------
EYE_START = 30                  # "gain 30 Eye of Precognition" lần đầu vào Encounter
EYE_MAX = 30
EYE_MAX_LOSS_PER_TURN = 10      # "Can lose up to 10 Stacks per turn"
EYE_DMG_PER_STACK = 0.05        # Clash Win: +5% dmg mỗi Stack mất
ACCEL_MAX = 10                  # Acceleration Round: Max Capacity 10
DEFENSE_RELOAD_TO = 5           # Defense "Fuck Off!": cuối lượt nếu <5 thì nạp lại lên 5
OVERHEAT_GAIN_PER_TURN = 10     # Overheat: Turn Start +10 Stack, đủ 30 thì về trạng thái Eye
OVERHEAT_OFFENSE_LEVEL = 3
OVERHEAT_DEFENSE_LEVEL = -3
PRECOG_LOSS_UNOPPOSED = 3       # bị Unopposed/Unbreakable -> mất 3 Eye
PRECOG_LOSS_CLASH_LOSE = 5      # thua Clash vs Attack Skill -> mất 5 Eye
ACCEL_FUTURE_CAP_PER_SKILL = 5  # "gain 1 Accelerating Future mỗi Clash (5 lần/Skill)"
POISE_PER_ACCEL_SPENT = 2       # Shame of Famiglia Bognatelli
GAME_TARGET_DMG_TAKEN = 0.15    # Game Target: +15% dmg nhận từ Base Skill của Rodion

SKILL_COLPI = "Colpi di Taglio"
SKILL_CONIGLIO = "Sezionatura di Coniglio"
SKILL_GLADLY = "I'll Gladly Blast a Hole Through Ya"
SKILL_CERVO = "Sezionatura di Cervo"
SKILL_ELEFANTE = "Sezionatura di Elefante"
SKILL_DISPOSAL = "Disposal"
BASE_SKILLS = frozenset({SKILL_COLPI, SKILL_CONIGLIO, SKILL_GLADLY, SKILL_CERVO,
                         SKILL_ELEFANTE, SKILL_DISPOSAL})
SKILL_3_NAMES = frozenset({SKILL_ELEFANTE, SKILL_DISPOSAL})
# Trần +dmg% từ Eye khi Clash Win, theo từng Skill (đọc từ ảnh thẻ: 10% / 15%)
EYE_DMG_CAP_BY_SKILL = {SKILL_COLPI: 0.10, SKILL_GLADLY: 0.15, SKILL_CERVO: 0.15}


def is_rodion(player: dict | None) -> bool:
    return bool(player) and player.get("equip_key") == RODION_KEY


# ---------------- Shin (心) - Disgrace ----------------
# Thẻ passive: "Min & Max Speed +1" / "Base Skills inflict +1 more Tremor and Burn Potency and Count" /
# "Deal +3% damage for every 3 Poise Potency on self (max 15%)".
SHIN_SPEED_PERCENT = 5          # +1 Speed = +5% cơ hội Lượt phụ (cùng quy đổi Shin Haste của Ryōshū, battle.py)
SHIN_STATUS_BONUS = 1           # +1 Burn & +1 Tremor mỗi lần Base Skill TRÚNG (bot chỉ có 1 số cho Potency+Count)
SHIN_POISE_STEP = 3             # mỗi 3 Poise...
SHIN_DMG_PER_STEP = 0.03        # ...+3% sát thương
SHIN_DMG_CAP = 0.15             # tối đa +15%


def is_shin_roll_active(player: dict | None) -> bool:
    """Shin có hiệu lực cho đòn đang ROLL lúc gõ lệnh? Lúc gõ lệnh turn_start của lượt này CHƯA chạy
    (nó chạy trong resolve_turn) nên Shin vừa được kích hoạt ở lượt trước còn nằm ở `rodion_shin_next`.
    Dùng cho hệ số sát thương (roll lúc gõ lệnh) và Speed. Hiệu ứng lúc TRÚNG đòn thì đọc thẳng
    `rodion_shin_active` (đã bật ở turn_start)."""
    return bool(player) and bool(player.get("rodion_shin_active") or player.get("rodion_shin_next"))


def shin_speed_bonus_percent(player: dict | None) -> int:
    return SHIN_SPEED_PERCENT if is_shin_roll_active(player) else 0


def shin_dmg_multiplier(player: dict) -> float:
    """+3% sát thương mỗi 3 Poise đang có (tối đa +15%). ⚠️ GIẢ ĐỊNH: bot chỉ có 1 kho Poise
    (player["poise"]) nên Potency/Count gộp chung — đọc theo kho đó."""
    if not is_shin_roll_active(player):
        return 1.0
    steps = max(0, int(player.get("poise", 0))) // SHIN_POISE_STEP
    return 1.0 + min(SHIN_DMG_CAP, steps * SHIN_DMG_PER_STEP)


def shin_on_base_skill_hit(player: dict, skill_name: str | None) -> dict:
    """Base Skill TRÚNG khi Shin đang active -> +1 Burn & +1 Tremor lên mục tiêu. {} nếu không áp dụng."""
    if player.get("rodion_shin_active") and skill_name in BASE_SKILLS:
        return {"burn": SHIN_STATUS_BONUS, "tremor": SHIN_STATUS_BONUS}
    return {}


# ---------------- Khởi tạo / đầu cuối lượt ----------------
def init_rodion_state(player: dict) -> None:
    """Gọi 1 lần khi Rodion vào Encounter (idempotent, dùng setdefault)."""
    player.setdefault("rodion_eye", EYE_START)
    player.setdefault("rodion_overheat", False)
    player.setdefault("rodion_accel", ACCEL_MAX)  # ⚠️ GIẢ ĐỊNH: bắt đầu đầy ammo (wiki không nói)
    player.setdefault("rodion_eye_lost_turn", 0)
    player.setdefault("rodion_precog_used", False)
    player.setdefault("rodion_shin_next", False)
    player.setdefault("rodion_shin_active", False)
    player.setdefault("rodion_stagger_recovered", False)
    player.setdefault("rodion_reloaded_once", False)
    player.setdefault("rodion_overheat_pending", False)   # vừa chuyển Overheat, xử lý ở Turn End
    player.setdefault("rodion_disposal_ready", False)     # Disposal đang "trên Dashboard"
    player.setdefault("rodion_accel_future", 0)           # ⚠️ wiki không nói tác dụng, chỉ đếm
    player.setdefault("rodion_af_skill", None)


def turn_start(player: dict, enemies: dict | None = None, last_attacked_uid=None) -> list[str]:
    """Gọi ở Turn Start của Rodion. `enemies`: {uid: dict có "hp"/"max_hp"} CÒN SỐNG, dùng để
    chọn Game Target nếu Disposal đang sẵn sàng. Trả về list dòng log."""
    init_rodion_state(player)
    log: list[str] = []
    player["rodion_af_skill"] = None

    # Shin (心) - Disgrace: hiệu ứng "lượt kế tiếp" -> bật lượt này
    player["rodion_shin_active"] = bool(player.get("rodion_shin_next"))
    player["rodion_shin_next"] = False
    if player["rodion_shin_active"]:
        log.append("💢 **Shin (心) - Disgrace** kích hoạt lượt này!")

    if player.get("rodion_overheat"):
        player["rodion_eye"] = min(EYE_MAX, player.get("rodion_eye", 0) + OVERHEAT_GAIN_PER_TURN)
        if player["rodion_eye"] >= EYE_MAX:
            player["rodion_overheat"] = False
            log.append("👁️ Overheat kết thúc — trở lại **Eye of Precognition** (30 Stack).")
        else:
            log.append(f"🔥 Overheat: Eye {player['rodion_eye']}/{EYE_MAX} (Offense +3, Defense -3).")

    # ⚠️ GIẢ ĐỊNH (wiki không nói thời hạn Game Target): xoá dấu cũ mỗi Turn Start để không dồn
    # lên nhiều mục tiêu qua các lượt; Disposal sẵn sàng thì đánh dấu lại bên dưới.
    if enemies:
        for _e in enemies.values():
            _e.pop("game_target", None)
    if player.get("rodion_disposal_ready") and enemies:
        if last_attacked_uid is None:
            last_attacked_uid = player.get("rodion_last_target")  # kẻ địch đánh gần nhất lượt trước
        target_uid = pick_game_target(enemies, last_attacked_uid)
        if target_uid is not None:
            apply_game_target(enemies[target_uid])
            log.append("🎯 **Game Target** được đánh dấu lên mục tiêu (Disposal sẵn sàng).")
    return log


def turn_end(player: dict) -> list[str]:
    """Gọi ở Turn End của Rodion."""
    log: list[str] = []
    player["rodion_cp_pending"] = 0   # Coin Power chờ cho Clash của lượt này đã dùng xong
    # Cờ/bộ đếm "mỗi lượt" reset Ở ĐÂY (không ở turn_start): /block /evade đặt chúng lúc gõ lệnh,
    # còn turn_start chạy trong resolve_turn, tức SAU khi người chơi đã gõ lệnh.
    if player.pop("rodion_fo_used", False):
        defense_turn_end(player)                       # "Fuck Off!" Turn End: nạp lại lên 5 Round
        log.append(f"🔫 Fuck Off! — Acceleration Round nạp lại (tối thiểu {DEFENSE_RELOAD_TO}).")
    player["rodion_weak_used"] = False
    player["rodion_eye_lost_turn"] = 0
    player["rodion_precog_used"] = False
    player["rodion_precog_counter_used"] = False
    player["rodion_precog_poise_used"] = False
    player["rodion_precog_evades"] = 0
    player["rodion_precog_power"] = 0
    player["rodion_fo_final_power"] = 0
    player["rodion_block_active"] = False
    player["rodion_def_pending"] = None      # /block /evade chưa bị nhắm thì hết lượt là bỏ, không tốn gì
    player["rodion_def_activated"] = False
    player["def_target"] = None
    player["rodion_shin_active"] = False   # Shin chỉ kéo dài đúng 1 lượt (turn_start lượt sau bật lại nếu còn rodion_shin_next)
    if player.get("rodion_overheat_pending"):
        player["rodion_overheat_pending"] = False
        if not player.get("rodion_reloaded_once"):       # "Reload (once per Encounter)"
            player["rodion_reloaded_once"] = True
            player["rodion_accel"] = ACCEL_MAX
            log.append("🔁 Reload — Acceleration Round đầy lại (10).")
        player["rodion_disposal_ready"] = True           # "Disposal" lên Dashboard lượt sau
    return log


def defense_turn_end(player: dict) -> None:
    """[Turn End] của Defense "Fuck Off!": nếu <5 Acceleration Round thì nạp lên 5 (1 lần/lượt)."""
    if player.get("rodion_accel", 0) < DEFENSE_RELOAD_TO:
        player["rodion_accel"] = DEFENSE_RELOAD_TO


# ---------------- Eye of Precognition ----------------
def lose_eye(player: dict, amount: int) -> int:
    """Mất Eye (kẹp trần 10/lượt). Về 0 -> chuyển Overheat + Shin - Disgrace lượt sau.
    Trả về số Stack thực sự mất. Đang Overheat thì không có gì để mất (trả 0)."""
    init_rodion_state(player)
    if player["rodion_overheat"] or amount <= 0:
        return 0
    room = EYE_MAX_LOSS_PER_TURN - player["rodion_eye_lost_turn"]
    lost = max(0, min(amount, room, player["rodion_eye"]))
    player["rodion_eye"] -= lost
    player["rodion_eye_lost_turn"] += lost
    if player["rodion_eye"] <= 0:
        player["rodion_eye"] = 0
        player["rodion_overheat"] = True
        player["rodion_overheat_pending"] = True
        player["rodion_shin_next"] = True                # "Eye drops to 0" -> Shin - Disgrace
    return lost


def begin_skill(player: dict, skill_name: str) -> None:
    """Gọi khi bắt đầu dùng 1 Skill (reset bộ đếm Accelerating Future theo Skill)."""
    init_rodion_state(player)
    player["rodion_af_skill"] = skill_name
    player["rodion_af_count"] = 0


def on_clash(player: dict) -> None:
    """Mỗi lần Clash (khi còn Eye): -1 Eye, +1 Accelerating Future (tối đa 5/Skill)."""
    init_rodion_state(player)
    if player["rodion_overheat"]:
        return
    lose_eye(player, 1)
    if player.get("rodion_af_count", 0) < ACCEL_FUTURE_CAP_PER_SKILL:
        player["rodion_af_count"] = player.get("rodion_af_count", 0) + 1
        player["rodion_accel_future"] += 1


def on_clash_win(player: dict, skill_name: str, remaining_coins: int) -> float:
    """[Clash Win] mất (số Coin còn lại) Eye, +5%/Stack mất (trần theo Skill).
    Trả về HỆ SỐ NHÂN dmg (>=1.0)."""
    cap = EYE_DMG_CAP_BY_SKILL.get(skill_name)
    lost = lose_eye(player, remaining_coins)
    if cap is None:
        return 1.0
    return 1.0 + min(cap, lost * EYE_DMG_PER_STACK)


def on_attacked(player: dict, kind: str) -> bool:
    """Bị đánh trúng. kind: "unopposed" | "unbreakable" | "clash_lose".
    True nếu kích hoạt Skill "Precognition" (1 lần/lượt, chỉ khi còn Eye, không Overheat).
    ⚠️ Wiki trang này KHÔNG cho chi tiết Skill "Precognition" -> hàm chỉ lo điều kiện + trừ
    Eye, hiệu ứng của chính Skill để nơi gọi quyết định."""
    init_rodion_state(player)
    if player["rodion_overheat"] or player["rodion_eye"] <= 0 or player["rodion_precog_used"]:
        return False
    player["rodion_precog_used"] = True
    lose_eye(player, PRECOG_LOSS_CLASH_LOSE if kind == "clash_lose" else PRECOG_LOSS_UNOPPOSED)
    return True


def offense_level_mod(player: dict) -> int:
    return OVERHEAT_OFFENSE_LEVEL if player.get("rodion_overheat") else 0


def defense_level_mod(player: dict) -> int:
    return OVERHEAT_DEFENSE_LEVEL if player.get("rodion_overheat") else 0


# ---------------- Support Passive "Weaklings, Not Worth Shit" (x3 Res) ----------------
WEAK_OFFENSE_UP = 2


def weaklings_holder(allies_speed: dict):
    """Đồng minh có Speed cao nhất (hoà -> người đứng đầu dict). allies_speed: {uid: speed}."""
    if not allies_speed:
        return None
    return max(allies_speed, key=lambda u: allies_speed[u])


def weaklings_on_burst(rodion_player: dict) -> int:
    """Đồng minh Speed cao nhất kích hoạt Tremor Burst lên kẻ địch -> 2 Offense Level Up ở lượt sau
    (1 lần/lượt, cờ lưu trên Rodion, reset ở turn_end). Trả về số Level cấp (0 nếu đã dùng)."""
    if rodion_player.get("rodion_weak_used"):
        return 0
    rodion_player["rodion_weak_used"] = True
    return WEAK_OFFENSE_UP


# ---------------- Defense "Fuck Off!" (/block) ----------------
FO_EYE_COST = 4
FO_FINAL_POWER_PER = 4
FO_FINAL_POWER_CAP = 2
FO_COINS = 2                       # Coin 1 + Coin 2: On Hit gây 1 Burn + 1 Tremor
# ===== ✏️ CHỈNH SKILL "Fuck Off!" (/block) Ở ĐÂY =====
# Skill riêng, KHÔNG phụ thuộc ATK của Identity: dice/dmg/cd tự định nghĩa.
FO_DICE = FO_COINS                 # số Coin (Dice) — cũng là số Coin khi Clash
FO_DMG_MIN = 4                   # sát thương/Coin tối thiểu (THANG x1: lấy theo Sezionatura di Coniglio 4-12; số do bot đặt)
FO_DMG_MAX = 12                  # sát thương/Coin tối đa — chỉnh theo ý bạn
FO_COOLDOWN = 0                    # 0 CD: dùng /block mỗi lượt đều được (bot không đặt hồi chiêu cho /block)
# ===== ✏️ CHỈNH SKILL "Precognition" (/evade) Ở ĐÂY — skill riêng, KHÔNG theo ATK =====
PRECOG_DICE = 2                    # số Coin phản đòn khi né sạch Skill
PRECOG_DMG_MIN = 4               # sát thương/Coin tối thiểu
PRECOG_DMG_MAX = 12              # sát thương/Coin tối đa
PRECOG_COOLDOWN = 0
OVERHEAT_BLOCK_MULT = 1.0 + OVERHEAT_DEFENSE_LEVEL * 0.15   # = 0.55 (khớp DEFENSE_LEVEL_BLOCK_BONUS_PER_LEVEL)


def overheat_block_multiplier(player: dict) -> float:
    """Overheat: Defense Level -3 -> -3 x 15% Block (status_effects chỉ có phần Level dương)."""
    return OVERHEAT_BLOCK_MULT if player.get("rodion_overheat") else 1.0


def fuck_off_use(player: dict, target_burn: int, target_tremor: int) -> dict:
    """[On Use] "Fuck Off!": mất 4 Eye; Final Power +1 mỗi 4 (Burn+Tremor) trên mục tiêu (tối đa +2).
    Eye mất TRƯỚC khi tính Final Power nhưng FP chỉ phụ thuộc Burn+Tremor nên không ảnh hưởng."""
    init_rodion_state(player)
    lost = lose_eye(player, FO_EYE_COST)
    fp = coin_power_from_dots(target_burn, target_tremor, FO_FINAL_POWER_PER, FO_FINAL_POWER_CAP)
    player["rodion_fo_used"] = True
    player["rodion_block_active"] = True
    player["rodion_fo_final_power"] = fp
    return {"eye_lost": lost, "final_power": fp}


def fuck_off_counter_rolls(remaining_coins: int) -> list[int]:
    """Block thắng Clash: mỗi Coin CÒN LẠI của Fuck Off! gây 1 lần sát thương ngẫu nhiên
    FO_DMG_MIN~FO_DMG_MAX (độc lập với ATK). Tối thiểu 1 Coin, tối đa FO_DICE."""
    import random
    n = max(1, min(FO_DICE, int(remaining_coins)))
    return [random.randint(FO_DMG_MIN, FO_DMG_MAX) for _ in range(n)]


def fuck_off_on_win() -> dict:
    """Block thắng Clash: Coin 1 + Coin 2 On Hit -> kẻ tấn công nhận 2 Burn + 2 Tremor."""
    return {"burn": FO_COINS, "tremor": FO_COINS}


def is_fuck_off_active(player: dict) -> bool:
    return bool(player.get("rodion_block_active"))


# ---------------- Defense 2 "Precognition" (/evade) ----------------
PRECOG_EVADE_CHANCE_PER_POWER = 0.02   # ⚠️ GIẢ ĐỊNH: bot né theo xác suất -> 1 Power = +2% tỉ lệ né
PRECOG_ON_USE_POISE = 3
PRECOG_ON_EVADE_POISE = 2
PRECOG_ON_EVADE_SP = 3
PRECOG_EVADE_REWARD_CAP = 2            # mỗi thứ tối đa 2 lần/lượt
PRECOG_SKILL_END_EYE = 2


def precog_power(eye: int) -> dict:
    """Coin Power +1 mỗi 2 Eye (tối đa 4); Base Power +1 mỗi 2 Eye vượt 10 (tối đa 4)."""
    eye = max(0, eye)
    coin = min(4, eye // 2)
    base = min(4, max(0, eye - 10) // 2)
    return {"coin_power": coin, "base_power": base, "total": coin + base}


def precog_use(player: dict) -> dict:
    """[On Use] /evade của Rodion: chốt Power theo Eye hiện có, +3 Poise (1 lần/lượt),
    rồi Skill End -2 Eye (⚠️ GIẢ ĐỊNH: trừ ngay lúc bấm, sau khi đã chốt Power).
    Trả về {"power", "poise"} — nơi gọi cộng Poise bằng add_poise() với max_stack của bot."""
    init_rodion_state(player)
    pw = precog_power(player["rodion_eye"])
    player["rodion_precog_power"] = pw["total"]
    poise = 0
    if not player.get("rodion_precog_poise_used"):
        player["rodion_precog_poise_used"] = True
        poise = PRECOG_ON_USE_POISE
    lose_eye(player, PRECOG_SKILL_END_EYE)
    return {"power": pw["total"], "poise": poise, "detail": pw}


def precog_evade_chance_bonus(player: dict) -> float:
    return player.get("rodion_precog_power", 0) * PRECOG_EVADE_CHANCE_PER_POWER


def precog_on_evade(player: dict) -> dict:
    """[On Evade] +2 Poise và +3 SP, mỗi thứ tối đa 2 lần/lượt. Trả về {"poise","sp"} thực nhận."""
    n = player.get("rodion_precog_evades", 0)
    if n >= PRECOG_EVADE_REWARD_CAP:
        return {"poise": 0, "sp": 0}
    player["rodion_precog_evades"] = n + 1
    return {"poise": PRECOG_ON_EVADE_POISE, "sp": PRECOG_ON_EVADE_SP}


def precog_counter_ready(player: dict) -> bool:
    """Né sạch Coin của 1 Skill -> phản "Sezionatura di Coniglio" như Unopposed Attack (1 lần/lượt)."""
    if player.get("rodion_precog_counter_used"):
        return False
    player["rodion_precog_counter_used"] = True
    return True


def precog_counter_rolls() -> list[int]:
    """Né sạch Skill -> phản đòn bằng sát thương RIÊNG của Precognition: PRECOG_DICE Coin,
    mỗi Coin roll PRECOG_DMG_MIN~PRECOG_DMG_MAX (độc lập ATK, không mượn Coniglio)."""
    import random
    return [random.randint(PRECOG_DMG_MIN, PRECOG_DMG_MAX) for _ in range(max(1, PRECOG_DICE))]


def cervo_overheat_bonus(player: dict) -> dict:
    """Sezionatura di Cervo [On Use] khi đang Overheat: Final Power +2, mọi Coin -> Unbreakable."""
    if player.get("rodion_overheat"):
        return {"final_power": 2, "all_unbreakable": True}
    return {"final_power": 0, "all_unbreakable": False}


def must_use_cervo(player: dict) -> bool:
    """Turn Start: hết Acceleration Round -> Skill 2 tự kích hoạt thành "Sezionatura di Cervo"."""
    return player.get("rodion_accel", 0) <= 0


# ---------------- Acceleration Round ----------------
def spend_acceleration_round(player: dict, n: int = 1) -> tuple[int, int]:
    """Tiêu n Round. Trả về (số_thực_tiêu, poise_nhận). Hết ammo VẪN KHÔNG huỷ đòn
    (Shame of Famiglia Bognatelli) — chỉ không nhận Poise cho phần thiếu."""
    have = player.get("rodion_accel", 0)
    spent = max(0, min(n, have))
    player["rodion_accel"] = have - spent
    return spent, spent * POISE_PER_ACCEL_SPENT


def add_poise(player: dict, amount: int, max_stack: int) -> int:
    """Cộng Poise từ Acceleration Round đã tiêu (passive "Shame of Famiglia Bognatelli": +2 mỗi Round).
    Bot chỉ có 1 kho Poise (player["poise"]) nên Poise Count gộp chung. `max_stack` do nơi gọi lấy từ
    core.models.get_poise_config(key) (rodion.py không import models để tránh import vòng)."""
    if amount > 0:
        player["poise"] = min(max_stack, player.get("poise", 0) + amount)
    return player.get("poise", 0)


def dots_coin_power(skill_name: str, burn: int, tremor: int, has_game_target: bool = False) -> int:
    """Coin/Final Power cộng thêm theo (Burn+Tremor) trên mục tiêu (+1 mỗi 6, tối đa 2; Coniglio
    mỗi 4 tối đa 2; Disposal mỗi 4 tối đa 5 và +1 nếu đánh Game Target)."""
    if skill_name == SKILL_DISPOSAL:
        return coin_power_from_dots(burn, tremor, 4, 5) + (1 if has_game_target else 0)
    if skill_name == SKILL_CONIGLIO:
        return coin_power_from_dots(burn, tremor, 4, 2)
    return coin_power_from_dots(burn, tremor, 6, 2)


def elefante_plan(player: dict) -> dict:
    """Sezionatura di Elefante: Coin 1-3 mỗi Coin tiêu 1 Round; Coin 4 lặp thêm 1 lần cho mỗi
    Round đã tiêu (tối đa 2). Gọi 1 lần lúc Skill trúng đích."""
    spent = poise = 0
    for _ in range(3):
        s, p = spend_acceleration_round(player, 1)
        spent += s
        poise += p
    return {"spent": spent, "poise": poise, "extra_bursts": min(2, spent)}


def disposal_plan(player: dict) -> dict:
    """Disposal Coin 5: tiêu tới 5 Round, +10% dmg mỗi Round (tối đa +50%), Tremor Burst lặp
    thêm min(spent, 3) lần."""
    spent, poise = spend_acceleration_round(player, 5)
    return {"spent": spent, "poise": poise,
            "dmg_mult": 1.0 + min(0.5, spent * 0.10), "extra_bursts": min(3, spent)}


# ---------------- Game Target / Disposal ----------------
def apply_game_target(target: dict) -> None:
    target["game_target"] = True


def has_game_target(target: dict) -> bool:
    return bool(target.get("game_target"))


def game_target_multiplier(skill_name: str, target: dict) -> float:
    """+15% dmg nhận từ Base Skill của Rodion khi mục tiêu đang bị Game Target."""
    if skill_name in BASE_SKILLS and has_game_target(target):
        return 1.0 + GAME_TARGET_DMG_TAKEN
    return 1.0


def pick_game_target(enemies: dict, last_attacked_uid=None):
    """Turn Start: ưu tiên kẻ địch Rodion đánh gần nhất lượt trước; không có thì kẻ HP thấp nhất."""
    alive = {u: e for u, e in enemies.items() if e.get("hp", 0) > 0}
    if not alive:
        return None
    if last_attacked_uid in alive:
        return last_attacked_uid
    return min(alive, key=lambda u: alive[u].get("hp", 0))


def disposal_dmg_multiplier(target: dict) -> float:
    """Disposal: +50% dmg nếu mục tiêu còn <=50% HP."""
    max_hp = target.get("max_hp") or 1
    return 1.5 if target.get("hp", 0) / max_hp <= 0.5 else 1.0


def on_kill(player: dict, target: dict, via_added_disposal: bool) -> bool:
    """[On Kill] Disposal: giết Game Target -> thêm Disposal lượt sau (trừ khi chính Disposal
    được thêm đó giết) + Reload (1 lần/lượt). Trả về True nếu vừa thêm Disposal."""
    if not has_game_target(target):
        return False
    player["rodion_accel"] = ACCEL_MAX
    if via_added_disposal:
        return False
    player["rodion_disposal_ready"] = True
    return True


# ---------------- La Spada di Palermo (passive) ----------------
def la_spada_modifiers(player: dict, skill_name: str, target_burn: int, target_has_shield: bool) -> dict:
    """Trả về {"dmg_mult": float, "coin_power": int}.
    - Skill 3 (Elefante/Disposal) có >=1 Acceleration Round: Coin Power +1 và +25% dmg.
    - Mọi Base Skill: +1% dmg mỗi 2 Burn trên mục tiêu (tối đa 15%); nếu mục tiêu có Shield
      thì +3% mỗi 2 Burn (tối đa 45%)."""
    mult, cp = 1.0, 0
    if skill_name in SKILL_3_NAMES and player.get("rodion_accel", 0) >= 1:
        mult *= 1.25
        cp += 1
    if skill_name in BASE_SKILLS:
        pairs = max(0, target_burn) // 2
        mult *= 1.0 + (min(0.45, pairs * 0.03) if target_has_shield else min(0.15, pairs * 0.01))
    return {"dmg_mult": mult, "coin_power": cp}


def coin_power_from_dots(burn: int, tremor: int, per: int, cap: int) -> int:
    """"+1 mỗi `per` (Burn+Tremor) trên mục tiêu (tối đa cap)". Skill 1/2/3: per=6,cap=2;
    Coniglio (Base Power): per=4,cap=2; Disposal (Final Power): per=4,cap=5."""
    return min(cap, (max(0, burn) + max(0, tremor)) // per)


def read_status_amount(status, name: str) -> int:
    """Doc an toan 1 hieu ung (VD "burn", "shield") tu dict status cua entity, chiu duoc ca dang
    so nguyen lan dict {"amount"/"potency"/"stacks": n}; sai dinh dang -> 0, khong bao gio raise.
    (core/status_effects.py khong nam trong bo file duoc cung cap nen khong chot cung 1 dang.)"""
    try:
        v = (status or {}).get(name, 0)
    except AttributeError:
        return 0
    if isinstance(v, dict):
        for k in ("amount", "potency", "stacks", "value"):
            if isinstance(v.get(k), (int, float)):
                return int(v[k])
        return 0
    return int(v) if isinstance(v, (int, float)) else 0


# ---------------- Tremor Burst / Amplitude Conversion / Scorch (thuần số học) ----------------
def tremor_burst(tremor_potency: int, tremor_count: int, scorch: bool = False,
                 burn_potency: int = 0, burn_count: int = 0) -> dict:
    """Tremor Burst: nâng Stagger Threshold thêm Tremor Potency, rồi Tremor Count -1.
    Nếu Tremor đã bị Amplitude Conversion thành Scorch: ĐỒNG THỜI nhận Wrath Damage =
    (Tremor Potency + Burn Potency) / 2 và mất 1 Burn Count."""
    out = {"stagger_raise": tremor_potency, "tremor_count": max(0, tremor_count - 1),
           "scorch_dmg": 0, "burn_count": burn_count}
    if scorch and tremor_potency > 0:
        out["scorch_dmg"] = (tremor_potency + burn_potency) // 2
        out["burn_count"] = max(0, burn_count - 1)
    return out


def amplitude_conversion(target_status: dict) -> None:
    """Đổi Tremor -> Tremor - Scorch (Potency/Count giữ nguyên). Chỉ gắn cờ."""
    target_status["tremor_scorch"] = True


# Skill có [On Hit] "Trigger Amplitude Conversion into Tremor - Scorch" (wiki): Cervo (Coin 3),
# Elefante (Coin 3), Disposal (Coin 4). Bot chỉ có 1 điểm "Skill trúng" nên gộp theo tên Skill.
AMPLITUDE_SKILLS = frozenset({SKILL_CERVO, SKILL_ELEFANTE, SKILL_DISPOSAL})


def amplitude_on_skill_hit(skill_name: str | None, target_status: dict) -> bool:
    """Skill trúng -> nếu mục tiêu đang có Tremor thì đổi thành Tremor - Scorch. True nếu vừa đổi."""
    if skill_name in AMPLITUDE_SKILLS and target_status.get("tremor", 0) > 0 \
            and not target_status.get("tremor_scorch"):
        amplitude_conversion(target_status)
        return True
    return False


# ---------------- Stagger / Shin / Saikai ----------------
def on_staggered(player: dict, forced: bool = False) -> bool:
    """Lần Stagger ĐẦU TIÊN trong Encounter (không tính Stagger cưỡng ép) -> hồi phục luôn.
    Mọi lần bị Stagger đều kích hoạt Shin - Disgrace lượt sau. True nếu được hồi phục."""
    init_rodion_state(player)
    player["rodion_shin_next"] = True
    if forced or player["rodion_stagger_recovered"]:
        return False
    player["rodion_stagger_recovered"] = True
    return True


def on_heathcliff_defeated(player: dict) -> None:
    """The Thumb Apprentice Heathcliff (đồng đội) tử trận -> Shin - Disgrace. (Nếu đã chết
    sẵn khi Rodion thay vào, gọi hàm này ngay Turn Start.)"""
    init_rodion_state(player)
    player["rodion_shin_next"] = True


def rodion_status_text(player: dict) -> str:
    """Dòng hiển thị ngắn cho /id và embed trạng thái."""
    if player.get("rodion_overheat"):
        eye = f"🔥 Overheat {player.get('rodion_eye', 0)}/{EYE_MAX}"
    else:
        eye = f"👁️ Eye {player.get('rodion_eye', EYE_START)}/{EYE_MAX}"
    shin = " | 💢 Shin-Disgrace" if is_shin_roll_active(player) else ""
    return f"{eye} | 🔫 Accel Round {player.get('rodion_accel', ACCEL_MAX)}/{ACCEL_MAX}{shin}"


def id_field_text(player: dict | None = None) -> str:
    """Nội dung field "Nội Tại" của Rodion cho /id (cogs/identity.py).
    Có `player` (đang trong trận) -> thêm dòng trạng thái thật; None -> chỉ phần mô tả tĩnh."""
    lines = [
        f"👁️ **Eye of Precognition** — vào trận có {EYE_START} Stack, mất tối đa {EYE_MAX_LOSS_PER_TURN}/lượt. "
        f"Về 0 -> **Overheat** (Offense +{OVERHEAT_OFFENSE_LEVEL}, Defense {OVERHEAT_DEFENSE_LEVEL}).",
        f"🔫 `/block` **Fuck Off!** — 2 Coin, mất {FO_EYE_COST} Eye khi bị nhắm; thắng Clash: kẻ tấn công nhận "
        f"{FO_COINS} Burn + {FO_COINS} Tremor.",
        f"💨 `/evade` **Precognition** — Power theo Eye, +{PRECOG_ON_USE_POISE} Poise; né thành công: "
        f"+{PRECOG_ON_EVADE_POISE} Poise, +{PRECOG_ON_EVADE_SP} SP và phản đòn Coniglio.",
        "ℹ️ Block/Evade chỉ tốn Eye khi thật sự có quái/đối thủ nhắm vào Rodion.",
    ]
    if player:
        lines.append(rodion_status_text(player))
    return "\n".join(lines)
