"""core/house_of_spiders.py

"The House of Spiders" (HoS) — synergy giữa Ryōshū (Blade of the House of Spiders,
RYOSHU_BLADE_KEY) và Rien (The Index Nursefather, RIEN_KEY) khi CẢ HAI cùng có mặt
trong 1 đội hình Dungeon thật (core/dungeon_battle.py::DungeonRun.players) — 2 cơ chế
rút ra từ Saikai [再会] (bảng kỹ năng gốc người dùng cung cấp), GIẢN LƯỢC để khớp cấu
trúc "1 player = 1 Identity" của bot (KHÔNG có Loadout đa Identity như game gốc, xem
docstring core/models.py khối RYŌSHŪ để biết các giản lược tương tự đã áp dụng trước
đây — module này tiếp nối ĐÚNG tinh thần đó).

⚠️ CHỈ có tác dụng trong Dungeon (core/dungeon_battle.py) — PvP core/battle.py luôn
CHỈ 1 đối 1, không có khái niệm "đồng đội" nên module này KHÔNG được gọi ở đó.

===================================================================
1. 🩸 CHUYỂN SÁT THƯƠNG (redirect_incoming_damage)
===================================================================
"If any of The House of Spiders allied Identities are on the field, transfer HP damage
taken to The House of Spiders Identity that has the lowest current HP percentage" — đây
là passive CỦA RIÊNG Ryōshū (Saikai chỉ thuộc về cô, Rien KHÔNG có passive này). Giản
lược: khi CHÍNH Ryōshū sắp nhận sát thương THẬT (từ đòn quái/Clash — KHÔNG áp cho tự
gây/DoT/hồi máu), NẾU có ít nhất 1 đồng đội HoS khác (Rien) CÒN SỐNG trong CÙNG
DungeonRun, sát thương đó chuyển sang ĐÚNG 1 thành viên HoS đang có % HP HIỆN TẠI THẤP
NHẤT (có thể CHÍNH Ryōshū, nếu cô đang ít máu nhất trong nhóm).

===================================================================
2. 🕸️ HIỆU ỨNG KHI ĐỒNG ĐỘI HoS TỬ TRẬN (apply_hos_ally_death / hos_dmg_multiplier)
===================================================================
Bản gốc liệt kê buff RIÊNG cho Ryōshū tuỳ theo THÀNH VIÊN HoS nào vừa chết — bot hiện
chỉ có đúng 1 đồng đội HoS khả dĩ ngoài Ryōshū (Rien), nên chỉ hiện thực đúng nhánh đó:
    "The House of Spiders: The Index Nursefather Yi Sang: On Base Attack Skill Use,
    convert the final Coin into Unbreakable Coin. Deal +10% damage with Base Attack
    Skills' Unbreakable Coins"
Giản lược thành +10% dmg VĨNH VIỄN cho CẢ Đánh Thường (roll_attack) LẪN Skill
(roll_skill) của Ryōshū, thay vì "hoá Coin cuối thành Unbreakable" — bot không tách
riêng khái niệm "Base Attack Skill" khỏi Skill thường, và "Unbreakable Coin" trong bot
đã mang 1 ý nghĩa cơ chế KHÁC HẲN (xem core/coin_types.py: thua Clash vẫn thi triển,
Power mỗi Coin ép về 1) — quy đổi thẳng sang +10% dmg áp DÙNG CHUNG cho cả 2 loại đòn
là lựa chọn cân bằng gần nhất, giữ đúng CON SỐ +10% thật của bản gốc.
"""
from core.models import RYOSHU_BLADE_KEY
from core.rodion import RODION_KEY
from core.status_effects import ensure_status, gain_defense_level, gain_crit_dmg_up

RIEN_KEY = "the index nursefather - rien"

RIEN_DEATH_DMG_BONUS = 0.10  # +10% dmg Attack/Skill cho Ryoshu sau khi Rien tu tran.

# =================================================================
# BANG HIEU UNG KHI 1 THANH VIEN HoS CHET - DATA-DRIVEN (thay cho hard-code rieng
# Rien truoc day). Anh mau "Saikai" liet ke 6 dong bonus theo TUNG costume HoS cu the
# (Rien, Don Quixote, Ishmael, Hong Lu, Faust, Sinclair) - bot hien CHI co 2 thanh vien
# HoS that trong IDENTITY_DB (Ryoshu + Rien), nen CHI RIEN_KEY co entry that ben duoi.
# 5 costume con lai CHUA ton tai trong data/identities.py (nguoi dung du dinh them
# sau) -> CHUA khai bao, nhung khung dispatch (apply_hos_ally_death() ben duoi) da
# data-driven san.
#
# THEM 1 ID MOI SAU NAY - CHI CAN 2 BUOC, KHONG sua gi o core/dungeon_battle.py:
#   1. Them Identity that vao data/identities.py (+ data/egos.py neu co Skill/E.G.O
#      rieng), lay dung id_key that cua no.
#   2. Them 1 dong vao HOS_DEATH_EFFECTS ben duoi: {id_key: {"type": ..., "value": ...}}.
#
# "type" ho tro (xem apply_hos_ally_death() de biet cach tung loai duoc ap dung):
#   - "atk_skill_dmg_bonus" : +X% dmg Attack/Skill VINH VIEN (Rien - da co, da wire).
#   - "defense_level"       : +X Defense Level VINH VIEN (core/status_effects.py muc 14
#                              - DA co he nen, wire ngay duoc, VD dung cho Ishmael/Don
#                              Quixote trong anh mau).
#   - "shield_turn_start"   : +X%MaxHP Shield MOI Turn Start (muc 15 - he nen pure-logic
#                              da co, nhung CHUA wire vao combat that, xem docstring
#                              grant_shield_percent_hp()/consume_shield() o do truoc khi
#                              dung type nay, VD dung cho Faust trong anh mau).
#   - "poise_dmg_up"        : CHUA DUNG DUOC - Ryoshu hien khong so huu Poise/Crit rieng
#                              (muc 16 status_effects.py), can chot nguon crit cho co
#                              truoc (VD dung cho Sinclair/Hong Lu trong anh mau).
# Loai "type" la/chua ho tro van AN TOAN - apply_hos_ally_death() set co "da xu ly"
# (khong hoi lai moi luot) nhung KHONG ap gi ca, khong crash.
HOS_DEATH_EFFECTS: dict[str, dict] = {
    RIEN_KEY: {"type": "atk_skill_dmg_bonus", "value": RIEN_DEATH_DMG_BONUS},
    # Saikai [再会] - The Thumb: Rodion tử trận -> Ryōshū +1 Entanglement, Defense Skill Coin Power +1,
    # Base Attack +10% dmg lên mục tiêu có Shield (xem nhánh "thumb_saikai" bên dưới).
    RODION_KEY: {"type": "thumb_saikai", "value": 1},
    # TODO - dien id_key THAT (sau khi da them vao IDENTITY_DB) cho 5 costume con lai,
    # VD (chi la goi y ten, SUA cho khop id_key that ban dat):
    # "the index proxy - don quixote": {"type": "defense_level", "value": 2},
    # "the middle apprentice - ishmael": {"type": "defense_level", "value": 2},
    # "the ring nursefather - hong lu": {"type": "poise_dmg_up", "value": 1},  # cho he nen Poise
    # "the ring apprentice - faust": {"type": "shield_turn_start", "value": 0.10},
    # "the pinky apprentice - sinclair": {"type": "poise_dmg_up", "value": 1},  # cho he nen Poise
}

# Thanh vien HoS = chinh Ryoshu + moi id_key da khai trong HOS_DEATH_EFFECTS - TU DONG
# mo rong khi ban them entry moi o tren, khong can sua dong nay.
HOS_MEMBER_KEYS = frozenset({RYOSHU_BLADE_KEY, *HOS_DEATH_EFFECTS.keys()})


def is_hos_member(equip_key: str | None) -> bool:
    """True nếu `equip_key` là 1 trong 2 thành viên HoS hiện có trong bot (Ryōshū/Rien)."""
    return equip_key in HOS_MEMBER_KEYS


def _hp_percent(player: dict) -> float:
    max_hp = player.get("max_hp") or 1
    return max(0, player.get("hp", 0)) / max_hp


def find_lowest_hp_hos_ally(run, key_field: str = "equip_key"):
    """Trả về (uid, player) của thành viên HoS CÒN SỐNG có % HP THẤP NHẤT trong
    `run.players` — None nếu không ai còn sống mang id HoS nào. Hoà % HP -> giữ
    thứ tự duyệt dict (ổn định, không quan trọng ai thắng khi bằng nhau)."""
    candidates = [
        (uid, p) for uid, p in run.players.items()
        if p.get("hp", 0) > 0 and is_hos_member(p.get(key_field))
    ]
    if not candidates:
        return None
    return min(candidates, key=lambda item: _hp_percent(item[1]))


def redirect_incoming_damage(run, target_uid: int, target_player: dict, key_field: str = "equip_key"):
    """Gọi NGAY TRƯỚC khi trừ HP `target_player` do 1 đòn tấn công/Clash thật gây ra —
    AN TOÀN để gọi VÔ ĐIỀU KIỆN tại mọi điểm trừ HP người chơi trong resolve_turn()
    (tự no-op, trả nguyên `(target_uid, target_player)`, cho MỌI trường hợp không đủ
    điều kiện):
        - `target_player` không phải chính Ryōshū (id khác KHÔNG có passive này).
        - Không có đồng đội HoS nào khác (Rien) CÒN SỐNG trong CÙNG `run`.

    Nếu đủ điều kiện -> trả về (uid, player) của thành viên HoS đang có % HP THẤP NHẤT
    (tìm qua find_lowest_hp_hos_ally() — CÓ THỂ CHÍNH `target_player` gốc, nếu cô đang
    là người ít máu nhất) để nơi gọi trừ HP vào đó THAY VÌ mục tiêu ban đầu."""
    if target_player.get(key_field) != RYOSHU_BLADE_KEY:
        return target_uid, target_player

    other_hos_alive = any(
        uid != target_uid and p.get("hp", 0) > 0 and is_hos_member(p.get(key_field))
        for uid, p in run.players.items()
    )
    if not other_hos_alive:
        return target_uid, target_player

    result = find_lowest_hp_hos_ally(run, key_field)
    if result is None:
        return target_uid, target_player
    return result


def apply_hos_ally_death(player: dict, dead_equip_key: str) -> bool:
    """Goi cho MOI player CON SONG (bat ky id nao - ham tu loc) moi khi 1 dong doi HoS
    vua tu tran trong CUNG luot - CHI co tac dung neu `player` chinh la Ryoshu VA
    `dead_equip_key` co mat trong HOS_DEATH_EFFECTS (data-driven, xem bang o dau file -
    hien chi RIEN_KEY co entry that, nhung ham nay KHONG con hard-code rieng Rien nua,
    them 1 id moi vao bang la du, khong can sua ham nay).

    Moi id_key chet CHI ap dung buff DUNG 1 LAN (co rieng theo tung id_key, luu o
    player["hos_death_effect_applied:<id_key>"]) - dung cho ca truong hop tuong lai co
    NHIEU thanh vien HoS chet trong cung 1 tran (moi nguoi cap buff RIENG, khong ghi de
    len nhau). Tra ve True neu VUA kich hoat lan dau (de noi goi biet ma log ra), False
    neu no-op (khong phai Ryoshu, id chet khong co trong bang, hoac da kich hoat tu
    truoc)."""
    if player.get("equip_key") != RYOSHU_BLADE_KEY:
        return False
    effect = HOS_DEATH_EFFECTS.get(dead_equip_key)
    if effect is None:
        return False

    flag_key = f"hos_death_effect_applied:{dead_equip_key}"
    if player.get(flag_key):
        return False
    player[flag_key] = True

    kind = effect.get("type")
    value = effect.get("value", 0)

    if kind == "atk_skill_dmg_bonus":
        player["hos_atk_skill_dmg_bonus"] = player.get("hos_atk_skill_dmg_bonus", 0.0) + value
    elif kind == "defense_level":
        gain_defense_level(ensure_status(player), int(value))
    elif kind == "shield_turn_start":
        player["hos_shield_turn_start_percent"] = player.get("hos_shield_turn_start_percent", 0.0) + value
    elif kind == "poise_dmg_up":
        # Ryoshu DA co duong crit rieng qua Poise (data/egos.py::EGO_DB["ryoshu blade"]
        # ["poise"], wire san o core/models.py::roll_poise_crit()) -> cap thang stack
        # Crit DMG Up (core/status_effects.py, muc 16), tu dong cong them vao multiplier
        # moi lan Poise "No" (roll_poise_crit() da goi consume_crit_dmg_up() san, KHONG
        # can sua gi them o day/dungeon_battle.py). `value` la SO STACK cap 1 LAN duy
        # nhat luc dong doi HoS tu tran (VD Sinclair value=1), KHONG phai %dmg truc tiep.
        gain_crit_dmg_up(ensure_status(player), int(value))
    elif kind == "thumb_saikai":
        # Defense Skill Coin Power +1 va +10% dmg Base Attack len muc tieu co Shield: luu thanh co,
        # noi tinh dmg doc qua hos_defense_coin_power_bonus()/hos_shield_dmg_multiplier() ben duoi.
        player["hos_defense_coin_power_bonus"] = player.get("hos_defense_coin_power_bonus", 0) + 1
        player["hos_shield_dmg_bonus"] = player.get("hos_shield_dmg_bonus", 0.0) + 0.10
        # +Entanglement: chua cong thang vi gain_entanglement() nam o core/models.py -> dat co cho
        # engine cong (xem hos_entanglement_pending ben duoi) thay vi doan chu ky ham.
        player["hos_entanglement_pending"] = player.get("hos_entanglement_pending", 0) + int(value)
    # Bat ky "type" la/chua ho tro nao khac -> co da set True o tren (khong hoi lai moi
    # luot nua) nhung KHONG ap gi ca - an toan, khong crash, cho tan khi he nen tuong ung
    # duoc chot xong.

    return True


def hos_dmg_multiplier(player: dict) -> float:
    """He so nhan dmg them cho Danh Thuong/Skill cua Ryoshu, cong don tu MOI nguon
    "atk_skill_dmg_bonus" da kich hoat qua apply_hos_ally_death() (co the tu nhieu id
    HoS chet khac nhau cong lai, khong chi rieng Rien nua) - tra ve 1.0 (trung tinh, an
    toan cho MOI id khac/chua co buff) neu chua kich hoat gi."""
    return 1.0 + player.get("hos_atk_skill_dmg_bonus", 0.0)


def hos_shield_turn_start_percent(player: dict) -> float:
    """%MaxHP Shield can cap cho `player` moi Turn Start, cong don tu moi nguon
    "shield_turn_start" da kich hoat (VD Faust trong anh mau, mot khi id do ton tai
    that va duoc khai vao HOS_DEATH_EFFECTS) - tra ve 0.0 (khong cap gi) neu chua co
    nguon nao. Noi goi (core/dungeon_battle.py, Turn Start loop) tu quyet dinh co goi
    core/status_effects.py::grant_shield_percent_hp() hay khong dua tren gia tri nay -
    xem canh bao "CHUA WIRE VAO CHIEN DAU THAT" o docstring consume_shield()."""
    return player.get("hos_shield_turn_start_percent", 0.0)


def hos_shield_dmg_multiplier(player: dict, target_has_shield: bool) -> float:
    """He so nhan dmg Base Attack Skill cua Ryoshu khi muc tieu CO Shield (Saikai - The Thumb,
    +10% moi lan Rodion tu tran). 1.0 neu chua kich hoat hoac muc tieu khong co Shield."""
    return 1.0 + player.get("hos_shield_dmg_bonus", 0.0) if target_has_shield else 1.0


def hos_defense_coin_power_bonus(player: dict) -> int:
    """Coin Power cong them cho Defense Skill cua Ryoshu (Saikai - The Thumb)."""
    return player.get("hos_defense_coin_power_bonus", 0)


def pop_hos_entanglement_pending(player: dict) -> int:
    """Lay (va xoa) so Entanglement dang cho cong cho Ryoshu sau khi Rodion tu tran —
    noi goi cong qua gain_entanglement() cua core/models.py roi moi bo qua."""
    return player.pop("hos_entanglement_pending", 0)
