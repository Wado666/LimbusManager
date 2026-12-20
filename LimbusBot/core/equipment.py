"""core/equipment.py

Hệ "Trang Bị" (Equipment) — Vũ Khí (data/weapons.py, 18 trường phái x 4 Cấp Bậc), Áo
Giáp (data/armor.py) và Phụ Kiện/Khiên (data/accessories.py). Sở hữu (đã nhặt/mua)
lưu CHUNG `bot.player_inventory` qua core/inventory.py (namespace MỚI "gear:<item_key>",
xem GEAR_KEY_PREFIX bên dưới) — ĐÚNG tinh thần "1 Kho Đồ duy nhất" đã áp dụng cho
Nguyên Liệu Quái Vật (core/monster_materials.py). ĐANG trang bị (equip) là 1 STATE
RIÊNG (`bot.player_equipment`) TRỎ VÀO item đã sở hữu — trang bị KHÔNG rút khỏi Kho Đồ
(tủ đồ ảo, mặc vào/cởi ra thoải mái, chỉ cần đã sở hữu ÍT NHẤT 1 cái).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/monster_materials.py,
core/duel_dummy.py. cogs/soul_book_equipment.py tự lo build embed/nút bấm.

===================================================================
5 SLOT TRANG BỊ:
===================================================================
    "weapon"       — 1 vũ khí, TAY CHÍNH (data/weapons.py).
    "weapon_2"     — 🆕 vũ khí TAY PHỤ (SONG VŨ KHÍ) — MỌI trường phái trong 18 lớp đều cầm
                     được (kể cả 2 tay/phép), miễn tay chính đã có vũ khí. Cộng dồn dmg với tay
                     chính (xem compute_weapon_attack_bonus()). Cầm 2 vũ khí CÙNG LỚP mở khoá
                     thêm 10 Skill Song Vũ Khí của lớp đó (data/weapon_skills.py::
                     DUAL_WEAPON_SKILLS, xem dual_skill_gate()). Dùng CHUNG tay với Khiên:
                     có vũ khí phụ thì KHÔNG đeo được Khiên (và ngược lại, đeo cái này tự gỡ Khiên).
    "armor"        — 1 áo giáp (data/armor.py).
    "accessory_1"  — 1 phụ kiện (data/accessories.py::ACCESSORIES).
    "accessory_2"  — 1 phụ kiện KHÁC (có thể trùng archetype với accessory_1 để cộng dồn).
    "shield"       — 1 khiên (data/accessories.py::SHIELDS) — CHỈ trang bị được nếu vũ
                     khí đang cầm ở slot "weapon" thuộc lớp "one_handed": True.

===================================================================
📈 THÔNG THẠO (mirror ĐÚNG công thức core/personal_skill_duel.py — PROF_XP_BASE/
PROF_XP_STEP/PROF_LEVEL_CAP/PROF_DAMAGE_BONUS_PER_LEVEL):
===================================================================
    - 15 lớp KHÔNG PHẢI magic (melee/ranged/hybrid) — Thông Thạo RIÊNG từng lớp,
      lưu `bot.player_weapon_mastery[user_id][class_key]`, TỰ CỘNG EXP mỗi lần dùng
      đòn tấn công có trang bị ĐÚNG lớp đó (gọi gain_weapon_mastery_exp() từ Cog SAU
      MỖI lần !atk/!kynang/đánh Ma Nộm THÀNH CÔNG — xem hướng dẫn wiring cuối file).
    - 3 lớp "magic" (staff/wand/grimoire) — KHÔNG cày XP riêng. Độ Thông Thạo = Level
      Thông Thạo Skill Cá Nhân CAO NHẤT trong số các Skill user đang sở hữu XP có mang
      ít nhất 1 "elements" (data/personal_skills.py::has_element(), tra qua
      core/personal_skill_duel.py::bot.player_skill_proficiency) — ĐÚNG yêu cầu "độ
      thông thạo của chúng phải qua khả năng thông thạo ma pháp của chủ nhân", không
      tách riêng 1 track luyện tay cầm gậy/đũa phép.

===================================================================
⚔️ CÔNG THỨC SÁT THƯƠNG (compute_weapon_attack_bonus() / apply_weapon_bonus()):
===================================================================
    ⚠️ Mô hình HIỆN TẠI là NHÂN (multiplier), KHÔNG PHẢI cộng thẳng như bản thiết kế
    đầu — xem khối chú thích dài ngay trên compute_weapon_attack_bonus() để biết lý do
    đổi (cộng thẳng khiến vũ khí áp đảo đòn gốc ~200 lần) và ví dụ số cụ thể.

    phần_thưởng = damage * WEAPON_DAMAGE_TO_PERCENT * hệ_số_thông_thạo
                  (* 2 nếu crit) * (1 + tổng bonus_damage_percent từ 2 Phụ Kiện / 100)
    multiplier  = 1.0 + phần_thưởng   -> NHÂN vào dmg !atk/!kynang/!tap đã roll sẵn.

    Nơi gọi nên dùng apply_weapon_bonus() (gộp 1 dòng) thay vì tự nhân tay.

===================================================================
🔌 ĐÃ WIRE VÀO COMBAT THẬT (không còn là "tủ đồ ảo"):
===================================================================
    - core/personal_skill_duel.py::_resolve_incoming()  — vũ khí nhân dmg người đánh,
      Giáp/Khiên giảm dmg người bị đánh, + tự cộng EXP Thông Thạo vũ khí.
    - core/personal_skill_duel.py::can_cast_skill()     — Vòng Ma Lực giảm Mana.
    - core/babel_tower.py::resolve_player_hit_on_mob()  — vũ khí nhân dmg lên quái.
    - core/babel_tower.py::resolve_mob_hit_on_player()  — Giáp/Khiên giảm dmg quái.
    - core/duel_dummy.py                                — cả !atk lẫn !kynang lên Ma Nộm.
"""
import random

from core import inventory
from core import goll
from core import user_level  # 🔒 kiểm tra Level yêu cầu — user_level.py không import ngược (chỉ dùng `time`).
from data.weapons import (
    WEAPON_CLASSES, WEAPONS, get_weapon, CLASS_CRIT_PERCENT,
    get_atk_proc_effect, ATK_PROC_FALLBACK_CHIP_PERCENT,
)
from data.armor import ARMORS, get_armor
from data.accessories import ACCESSORIES, SHIELDS, get_accessory, get_shield, get_gear_generic

# ---------------------------------------------------------------
# 🎒 NAMESPACE THỨ 6 của bot.player_inventory (xem core/inventory.py) — Trang Bị SỞ
# HỮU (đã nhặt/mua), key dạng "gear:<item_key>" (item_key tra được trong WEAPONS,
# ARMORS, ACCESSORIES, HOẶC SHIELDS tuỳ tiền tố item_key).
# ---------------------------------------------------------------
GEAR_KEY_PREFIX = "gear:"


def is_gear_key(item_key: str) -> bool:
    return item_key.startswith(GEAR_KEY_PREFIX)


def gear_item_key(raw_key: str) -> str:
    return f"{GEAR_KEY_PREFIX}{raw_key}"


def parse_gear_key(item_key: str) -> str | None:
    if not is_gear_key(item_key):
        return None
    return item_key[len(GEAR_KEY_PREFIX):]


def _lookup_any(raw_key: str) -> tuple[str, dict] | tuple[None, None]:
    """Tra `raw_key` (KHÔNG có tiền tố 'gear:') qua CẢ 4 database — trả về
    ("weapon"|"armor"|"accessory"|"shield", data) hoặc (None, None) nếu không tồn tại
    ở bất kỳ đâu (item cũ đã bị xoá khỏi data/ sau 1 bản cập nhật)."""
    if raw_key in WEAPONS:
        return "weapon", WEAPONS[raw_key]
    if raw_key in ARMORS:
        return "armor", ARMORS[raw_key]
    if raw_key in ACCESSORIES:
        return "accessory", ACCESSORIES[raw_key]
    if raw_key in SHIELDS:
        return "shield", SHIELDS[raw_key]
    return None, None


def gear_level_req(raw_key: str) -> int:
    """Level tối thiểu để TRANG BỊ `raw_key` (vũ khí/giáp/phụ kiện/khiên đều có field
    "level_req", xem data/weapons.py::TIER_LEVEL_REQ — 3 file data dùng CHUNG 1 thang).
    Trả 1 nếu key lạ hoặc item cũ chưa có field này (an toàn: KHÔNG khoá nhầm)."""
    _kind, item = _lookup_any(raw_key)
    if item is None:
        return 1
    return item.get("level_req", 1)


def meets_level_req(bot, user_id: int, raw_key: str) -> tuple[bool, int, int]:
    """(đủ_Level, level_hiện_tại, level_cần) — dùng để kiểm TRƯỚC ở Cog (hiện 🔒 trong
    danh sách) mà không phải gọi equip() rồi bắt lỗi."""
    need = gear_level_req(raw_key)
    have = user_level.get_level(bot, user_id)
    return have >= need, have, need


def get_owned_gear(bot, user_id: int) -> dict[str, dict]:
    """{raw_key: {"kind","data","count"}} — toàn bộ Trang Bị user ĐANG SỞ HỮU (số
    lượng > 0), tra CHÉO qua cả 4 database. Item lạ (đã ngừng hỗ trợ) bị BỎ QUA (không
    hiện, không lỗi) — giữ Kho Đồ hiển thị luôn sạch."""
    raw = inventory.get_inventory(bot, user_id)
    result: dict[str, dict] = {}
    for key, count in raw.items():
        if count <= 0 or not is_gear_key(key):
            continue
        raw_key = parse_gear_key(key)
        kind, data = _lookup_any(raw_key)
        if kind is None:
            continue
        result[raw_key] = {"kind": kind, "data": data, "count": count}
    return result


def get_owned_gear_by_kind(bot, user_id: int, kind: str) -> dict[str, dict]:
    """Lọc get_owned_gear() theo ĐÚNG 1 "kind" ('weapon'|'armor'|'accessory'|'shield')
    — dùng để build từng trang Kho Đồ RIÊNG trong UI Trang Bị (VD bấm '🗡️ Vũ Khí' chỉ
    hiện Vũ Khí đang có, không lẫn Giáp/Phụ Kiện)."""
    return {k: v for k, v in get_owned_gear(bot, user_id).items() if v["kind"] == kind}


def own_count(bot, user_id: int, raw_key: str) -> int:
    return inventory.get_item_count(bot, user_id, gear_item_key(raw_key))


def add_gear(bot, user_id: int, raw_key: str, qty: int = 1) -> int:
    """Cộng thẳng `qty` Trang Bị (raw_key, VD 'longsword_khoi_sinh') vào Kho Đồ — dùng
    khi rơi từ quái (roll_equipment_drop()) hoặc Admin cấp tay. Trả về số lượng MỚI."""
    return inventory.add_item(bot, user_id, gear_item_key(raw_key), qty)


# ===================================================================
# 🛒 MUA / 🪙 BÁN — Kho Vật Tư Hội Mạo Hiểm Giả (chỉ item có shop_price, xem
# data/weapons.py::shop_weapon_keys() và tương tự cho armor/accessories).
# ===================================================================
def buy_gear(bot, user_id: int, raw_key: str) -> dict:
    """Mua 1 Trang Bị — trả về:
        {"ok": False, "reason": "invalid_item"}
        {"ok": False, "reason": "not_for_sale"} — item TỒN TẠI nhưng shop_price=None
            (Tinh Anh/Huyền Thoại — CHỈ rơi từ quái, xem docstring data/weapons.py).
        {"ok": False, "reason": "insufficient_goll", "price": int, "balance": int}
        {"ok": False, "reason": "level_too_low", "level_have": int, "level_need": int,
         "item_name": str} — CHẶN NGAY Ở KHÂU MUA (khác với đồ RƠI từ quái, vốn vẫn
            cho giữ trong Kho Đồ chờ đủ Level): mua rồi mà chưa dùng được là mất
            Goll oan, nên thà không cho mua.
        {"ok": True, "item": dict, "price": int, "owned_now": int}
    """
    kind, item = _lookup_any(raw_key)
    if kind is None:
        return {"ok": False, "reason": "invalid_item"}
    price = item.get("shop_price")
    if price is None:
        return {"ok": False, "reason": "not_for_sale"}
    ok_level, have_level, need_level = meets_level_req(bot, user_id, raw_key)
    if not ok_level:
        return {
            "ok": False, "reason": "level_too_low",
            "level_have": have_level, "level_need": need_level,
            "item_name": item["name"],
        }
    balance = goll.get_goll(bot, user_id)
    if balance < price:
        return {"ok": False, "reason": "insufficient_goll", "price": price, "balance": balance}
    goll.add_goll(bot, user_id, -price)
    owned_now = add_gear(bot, user_id, raw_key, 1)
    return {"ok": True, "item": item, "price": price, "owned_now": owned_now}


SELL_BACK_RATIO = 0.4  # bán lại được 40% giá mua — tránh vòng lặp mua-bán ăn chênh lệch vô hạn.


def sell_gear(bot, user_id: int, raw_key: str, qty: int = 1) -> dict:
    """Bán lại Trang Bị lấy Goll (SELL_BACK_RATIO giá mua nếu có shop_price, HOẶC 1
    mức giá "phế liệu" cố định GENERIC_SCRAP_PRICE cho item drop-only Tinh Anh/Huyền
    Thoại — không cho bán 0 Goll dù không có giá niêm yết). Đang TRANG BỊ vẫn bán được
    (tự KHÔNG unequip hộ — Cog nên tự kiểm tra is_equipped() trước, tránh bán nhầm đồ
    đang mặc mà không cảnh báo)."""
    kind, item = _lookup_any(raw_key)
    if kind is None or qty <= 0:
        return {"ok": False, "reason": "invalid_item"}
    have = own_count(bot, user_id, raw_key)
    if have < qty:
        return {"ok": False, "reason": "insufficient", "have": have}

    price = item.get("shop_price")
    unit_price = round(price * SELL_BACK_RATIO) if price else GENERIC_SCRAP_PRICE.get(item.get("tier", "khoi_sinh"), 20)
    total = max(1, unit_price) * qty

    inventory.remove_item(bot, user_id, gear_item_key(raw_key), qty)
    goll.add_goll(bot, user_id, total)
    return {"ok": True, "item": item, "qty": qty, "total_goll": total}


GENERIC_SCRAP_PRICE = {"khoi_sinh": 20, "tinh_luyen": 90, "tinh_anh": 220, "huyen_thoai": 500}


# ===================================================================
# 🎲 RƠI TỪ QUÁI — gọi từ core/dungeon_battle.py/core/apoc_mobs.py mỗi khi hạ gục 1
# quái (mirror core/monster_materials.py::roll_babel_material_drop()).
# ===================================================================
DROP_CHANCE_BY_MOB_KIND = {
    "normal": 0.12,   # quái thường Dungeon/Apoc — 12%/quái.
    "boss": 0.55,     # mid-boss/Boss Giữ Tầng/Boss Vùng/Boss Cuối — 55%/lượt hạ gục.
}


def roll_equipment_drop(mob_kind: str = "normal", rng: "random.Random | None" = None) -> str | None:
    """Roll 1 lần rơi Trang Bị (vũ khí/giáp/phụ kiện/khiên TRỘN CHUNG 1 bảng, random
    đều theo `drop_weight` của Cấp Bậc rồi random đều trong toàn bộ item CÙNG Cấp Bậc
    đó) — trả về raw_key nếu trúng, None nếu KHÔNG trúng tỉ lệ (xem
    DROP_CHANCE_BY_MOB_KIND) hoặc `mob_kind` lạ."""
    r = rng or random
    chance = DROP_CHANCE_BY_MOB_KIND.get(mob_kind)
    if chance is None or r.random() >= chance:
        return None

    all_pools = {**WEAPONS, **ARMORS, **ACCESSORIES, **SHIELDS}
    weights = [item["drop_weight"] for item in all_pools.values()]
    keys = list(all_pools.keys())
    return r.choices(keys, weights=weights, k=1)[0]


# ===================================================================
# 🧷 TRANG BỊ ĐANG MẶC — bot.player_equipment[user_id] =
# {"weapon": raw_key|None, "armor": raw_key|None, "accessory_1": raw_key|None,
#  "accessory_2": raw_key|None, "shield": raw_key|None}
# ===================================================================
EQUIPMENT_SLOTS = ["weapon", "weapon_2", "armor", "accessory_1", "accessory_2", "shield"]

# ⚔️ Hệ số dmg của vũ khí TAY PHỤ so với dmg gốc của nó — 1.0 = cộng đủ (2 thanh cùng hạng
# => xấp xỉ x2 dmg). Muốn nerf song kiếm chỉ cần hạ số này (VD 0.7).
OFFHAND_DAMAGE_MULT = 1.0
# Hệ số riêng khi vũ khí TAY PHỤ là loại 2 tay (one_handed=False) — mặc định 1.0 (không phạt).
# Muốn "cầm 2 món to" yếu hơn song kiếm nhẹ thì hạ số này (VD 0.7).
OFFHAND_TWOHANDED_DAMAGE_MULT = 1.0


def offhand_damage_mult(item: dict | None) -> float:
    """Hệ số dmg áp cho vũ khí TAY PHỤ `item` (dict của data/weapons.py::get_weapon())."""
    if item is None:
        return 0.0
    one_handed = WEAPON_CLASSES.get(item["class_key"], {}).get("one_handed", False)
    return OFFHAND_DAMAGE_MULT if one_handed else OFFHAND_TWOHANDED_DAMAGE_MULT


def _is_one_handed_weapon_key(raw_key: str | None) -> bool:
    item = get_weapon(raw_key) if raw_key else None
    return bool(item and WEAPON_CLASSES.get(item["class_key"], {}).get("one_handed", False))


def _equipped_raw(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_equipment"):
        bot.player_equipment = {}
    if user_id not in bot.player_equipment:
        bot.player_equipment[user_id] = {slot: None for slot in EQUIPMENT_SLOTS}
    state = bot.player_equipment[user_id]
    for slot in EQUIPMENT_SLOTS:  # backfill an toàn nếu save_state.json cũ thiếu slot mới.
        state.setdefault(slot, None)
    return state


def get_equipped(bot, user_id: int) -> dict:
    return dict(_equipped_raw(bot, user_id))


def is_equipped(bot, user_id: int, raw_key: str) -> bool:
    return raw_key in _equipped_raw(bot, user_id).values()


def _slot_for_kind(kind: str) -> str | None:
    """Slot MẶC ĐỊNH cho 1 "kind" — 'accessory' trả về None vì cần biết slot trống nào
    (accessory_1/accessory_2), xử lý riêng ở equip()."""
    return {"weapon": "weapon", "armor": "armor", "shield": "shield"}.get(kind)


def equip(bot, user_id: int, raw_key: str, accessory_slot: str | None = None,
          weapon_slot: str | None = None) -> dict:
    """Trang bị 1 item ĐÃ SỞ HỮU (own_count > 0) — trả về:
        {"ok": False, "reason": "invalid_item"}
        {"ok": False, "reason": "not_owned"}
        {"ok": False, "reason": "level_too_low", "level_have": int, "level_need": int,
         "item_name": str} — CHƯA đủ Level (xem gear_level_req()).
        {"ok": False, "reason": "accessory_slot_required"} — kind="accessory" nhưng
            KHÔNG truyền `accessory_slot` ("accessory_1"|"accessory_2").
        {"ok": False, "reason": "shield_needs_one_handed_weapon", "weapon_name": str|None}
            — kind="shield" nhưng slot "weapon" hiện đang trống HOẶC đang cầm vũ khí
            2 tay (one_handed=False).
        {"ok": False, "reason": "offhand_needs_main_weapon"} — 🆕 weapon_slot="weapon_2"
            nhưng tay chính đang TRỐNG (cần có vũ khí tay chính trước).
            (Reason cũ "offhand_needs_one_handed_pair" KHÔNG còn được trả — song vũ khí giờ
            mở cho cả 18 trường phái, kể cả vũ khí 2 tay/phép.)
        {"ok": False, "reason": "already_in_other_hand"} — 🆕 món này đang nằm ở tay kia
            (chỉ có 1 bản; muốn cầm 2 tay cần sở hữu 2 bản).
        {"ok": False, "reason": "shield_blocked_by_offhand"} — 🆕 đang cầm vũ khí tay phụ
            nên không đeo được Khiên.
        {"ok": True, "slot": str, "raw_key": str, "replaced": str|None,
         "auto_unequipped_shield": str|None, "auto_unequipped_offhand": str|None}
    `weapon_slot` — 🆕 CHỈ áp dụng cho kind="weapon": "weapon" (mặc định) hoặc "weapon_2".
    """
    kind, item = _lookup_any(raw_key)
    if kind is None:
        return {"ok": False, "reason": "invalid_item"}
    if own_count(bot, user_id, raw_key) <= 0:
        return {"ok": False, "reason": "not_owned"}

    # 🔒 LEVEL — mirror cơ chế "item level" thật của SwordBurst 2: sở hữu được KHÔNG
    # có nghĩa là dùng được ngay (VD nhặt trúng đồ Huyền Thoại từ quái ở Level 3).
    # Món vẫn nằm nguyên trong Kho Đồ, trang bị lại được ngay khi đủ Level.
    ok_level, have_level, need_level = meets_level_req(bot, user_id, raw_key)
    if not ok_level:
        return {
            "ok": False, "reason": "level_too_low",
            "level_have": have_level, "level_need": need_level,
            "item_name": item["name"],
        }

    state = _equipped_raw(bot, user_id)

    if kind == "accessory":
        if accessory_slot not in ("accessory_1", "accessory_2"):
            return {"ok": False, "reason": "accessory_slot_required"}
        slot = accessory_slot
    elif kind == "shield":
        if state.get("weapon_2"):
            return {"ok": False, "reason": "shield_blocked_by_offhand"}
        weapon_raw = state.get("weapon")
        weapon_item = get_weapon(weapon_raw) if weapon_raw else None
        weapon_class_key = weapon_item["class_key"] if weapon_item else None
        one_handed = WEAPON_CLASSES.get(weapon_class_key, {}).get("one_handed", False) if weapon_class_key else False
        if not weapon_raw or not one_handed:
            return {
                "ok": False, "reason": "shield_needs_one_handed_weapon",
                "weapon_name": weapon_item["name"] if weapon_item else None,
            }
        slot = "shield"
    elif kind == "weapon" and weapon_slot == "weapon_2":
        # 🗡️🗡️ SONG VŨ KHÍ — tay phụ: mọi trường phái đều được, chỉ cần tay chính đã có vũ khí.
        if not state.get("weapon"):
            return {"ok": False, "reason": "offhand_needs_main_weapon"}
        if state.get("weapon") == raw_key and own_count(bot, user_id, raw_key) < 2:
            return {"ok": False, "reason": "already_in_other_hand"}
        slot = "weapon_2"
    else:
        slot = _slot_for_kind(kind)
        if kind == "weapon" and state.get("weapon_2") == raw_key and own_count(bot, user_id, raw_key) < 2:
            return {"ok": False, "reason": "already_in_other_hand"}

    replaced = state.get(slot)

    # Đổi VŨ KHÍ sang lớp 2 tay trong khi đang đeo Khiên -> tự gỡ Khiên (KHÔNG cho tồn
    # tại trạng thái vô lý "2 tay cầm vũ khí to + khiên"), giữ Khiên NGUYÊN trong Kho Đồ
    # (chỉ gỡ khỏi slot, không mất item).
    auto_unequipped_shield = None
    auto_unequipped_offhand = None
    if kind == "weapon":
        new_one_handed = WEAPON_CLASSES.get(item["class_key"], {}).get("one_handed", False)
        if not new_one_handed and state.get("shield"):
            auto_unequipped_shield = state["shield"]
            state["shield"] = None
        # (Song vũ khí mở cho cả 18 lớp -> đổi tay chính sang vũ khí 2 tay KHÔNG còn tự gỡ
        # tay phụ nữa.)
        # Vũ khí phụ chiếm tay còn lại -> gỡ Khiên (dùng chung tay).
        if slot == "weapon_2" and state.get("shield"):
            auto_unequipped_shield = state["shield"]
            state["shield"] = None

    state[slot] = raw_key
    return {
        "ok": True, "slot": slot, "raw_key": raw_key, "replaced": replaced,
        "auto_unequipped_shield": auto_unequipped_shield,
        "auto_unequipped_offhand": auto_unequipped_offhand,
    }


def unequip(bot, user_id: int, slot: str) -> str | None:
    """Cởi 1 slot — trả về raw_key VỪA cởi (None nếu slot đó vốn đang trống, hoặc
    `slot` không hợp lệ)."""
    if slot not in EQUIPMENT_SLOTS:
        return None
    state = _equipped_raw(bot, user_id)
    removed = state.get(slot)
    state[slot] = None
    # 🗡️🗡️ Cởi TAY CHÍNH khi còn vũ khí tay phụ -> tay phụ tự lên làm tay chính (không để
    # kẹt trạng thái "chỉ có tay phụ", vốn không có tác dụng gì).
    if slot == "weapon" and state.get("weapon_2"):
        state["weapon"] = state["weapon_2"]
        state["weapon_2"] = None
    return removed


# ===================================================================
# 📈 THÔNG THẠO VŨ KHÍ (15 lớp không-magic) — mirror ĐÚNG hằng số
# core/personal_skill_duel.py (PROF_XP_BASE=20, PROF_XP_STEP=8, PROF_LEVEL_CAP=50,
# PROF_DAMAGE_BONUS_PER_LEVEL=0.02) để tăng Level đều tay/cùng cảm giác với Thông
# Thạo Skill Cá Nhân.
# ===================================================================
MASTERY_XP_BASE = 20
MASTERY_XP_STEP = 8
MASTERY_LEVEL_CAP = 50
MASTERY_DAMAGE_BONUS_PER_LEVEL = 0.02


def _mastery_xp_to_next(level: int) -> int:
    return MASTERY_XP_BASE + max(0, level - 1) * MASTERY_XP_STEP


def _mastery_raw(bot, user_id: int, class_key: str) -> dict:
    if not hasattr(bot, "player_weapon_mastery"):
        bot.player_weapon_mastery = {}
    per_user = bot.player_weapon_mastery.setdefault(user_id, {})
    if class_key not in per_user:
        per_user[class_key] = {"level": 1, "exp": 0}
    return per_user[class_key]


def get_weapon_mastery(bot, user_id: int, class_key: str) -> dict:
    """{"level","exp"} — dùng cho 15 lớp KHÔNG "magic". Với 3 lớp magic (staff/wand/
    grimoire) dùng magic_mastery_level() bên dưới thay vì hàm này."""
    return dict(_mastery_raw(bot, user_id, class_key))


def gain_weapon_mastery_exp(bot, user_id: int, class_key: str, amount: int) -> dict:
    """Cộng EXP Thông Thạo cho ĐÚNG 1 trường phái KHÔNG-magic — no-op (trả state hiện
    tại, không đổi gì) nếu `class_key` thuộc lớp "magic" (magic dùng
    magic_mastery_level(), KHÔNG cày XP riêng, xem docstring đầu file) hoặc
    `class_key` lạ. Trả về {"level","leveled_up","levels_gained","exp"}."""
    cls = WEAPON_CLASSES.get(class_key)
    if cls is None or cls.get("magic"):
        state = _mastery_raw(bot, user_id, class_key) if cls else {"level": 1, "exp": 0}
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "exp": state["exp"]}

    state = _mastery_raw(bot, user_id, class_key)
    if amount <= 0:
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "exp": state["exp"]}

    # 🗡️ Con Đường Kiếm Sĩ (core/sword_path.py): Thiên Phú x Giáo Án x Thầy nhân vào EXP
    # Thông Thạo của kiếm phái. Import TRỄ (sword_path cũng import trễ equipment). Làm tròn
    # NGẪU NHIÊN để EXP giữ kiểu int mà kỳ vọng vẫn đúng (0.7x không bị làm tròn thành 1x).
    from core import sword_path as _sword_path
    _mult = _sword_path.training_multiplier(bot, user_id, class_key)
    if _mult != 1.0:
        _scaled = amount * _mult
        amount = int(_scaled) + (1 if random.random() < (_scaled - int(_scaled)) else 0)

    state["exp"] += amount
    levels_gained = 0
    while state["level"] < MASTERY_LEVEL_CAP and state["exp"] >= _mastery_xp_to_next(state["level"]):
        state["exp"] -= _mastery_xp_to_next(state["level"])
        state["level"] += 1
        levels_gained += 1
    if state["level"] >= MASTERY_LEVEL_CAP:
        state["exp"] = 0

    return {
        "level": state["level"], "leveled_up": levels_gained > 0,
        "levels_gained": levels_gained, "exp": state["exp"],
    }


def mastery_damage_multiplier(level: int) -> float:
    return 1.0 + max(0, level - 1) * MASTERY_DAMAGE_BONUS_PER_LEVEL


def magic_mastery_level(bot, user_id: int) -> int:
    """Độ Thông Thạo Ma Pháp CỦA CHỦ NHÂN — Level Thông Thạo Skill Cá Nhân CAO NHẤT
    trong số các Skill user đang có XP (bot.player_skill_proficiency,
    core/personal_skill_duel.py) mà data/personal_skills.py đánh dấu có ÍT NHẤT 1
    "elements" (has_element() với BẤT KỲ hệ nào — dùng vòng lặp thủ công thay vì gọi
    has_element() cho từng hệ cụ thể, vì hàm này không quan tâm hệ NÀO, chỉ quan tâm
    "có phải Skill phép hay không"). Trả về 1 (mức sàn, tương đương "chưa luyện gì")
    nếu user chưa từng cast Skill phép nào."""
    from data.personal_skills import PERSONAL_SKILLS

    prof_all = getattr(bot, "player_skill_proficiency", {}).get(user_id, {})
    best = 1
    for skill_key, state in prof_all.items():
        skill_data = PERSONAL_SKILLS.get(skill_key)
        if skill_data is None or not skill_data.get("elements"):
            continue
        best = max(best, state.get("level", 1))
    return best


def _mastery_level_for_class(bot, user_id: int, class_key: str) -> int:
    cls = WEAPON_CLASSES.get(class_key)
    if cls is None:
        return 1
    if cls.get("magic"):
        return magic_mastery_level(bot, user_id)
    return get_weapon_mastery(bot, user_id, class_key)["level"]


# ===================================================================
# 💍 TỔNG BONUS TỪ PHỤ KIỆN ĐANG ĐEO (2 slot accessory_1/accessory_2, CỘNG DỒN nếu
# đeo trùng archetype).
# ===================================================================
def accessory_bonus_totals(bot, user_id: int) -> dict:
    """{"bonus_damage_percent": float, "crit_bonus_percent": float,
    "mana_cost_reduction_percent": float} — cộng dồn từ accessory_1 + accessory_2
    đang đeo (0 nếu trống/chưa đeo gì)."""
    state = _equipped_raw(bot, user_id)
    total = {"bonus_damage_percent": 0.0, "crit_bonus_percent": 0.0, "mana_cost_reduction_percent": 0.0}
    for slot in ("accessory_1", "accessory_2"):
        raw_key = state.get(slot)
        if not raw_key:
            continue
        item = get_accessory(raw_key)
        if item is None:
            continue
        total["bonus_damage_percent"] += item.get("bonus_damage_percent", 0)
        total["crit_bonus_percent"] += item.get("crit_bonus_percent", 0)
        total["mana_cost_reduction_percent"] += item.get("mana_cost_reduction_percent", 0)
    return total


def equipment_mana_discount(bot, user_id: int) -> float:
    """Tỉ lệ (0.0-1.0) giảm Mana tốn THÊM từ Vòng Ma Lực đang đeo — CỘNG DỒN (không
    nhân) với proficiency_mana_discount() của core/personal_skill_duel.py ở nơi gọi,
    tự kẹp trần 0.6 tổng (an toàn, tránh 2 nguồn giảm cộng lại vượt quá 60% Mana)."""
    return min(0.6, accessory_bonus_totals(bot, user_id)["mana_cost_reduction_percent"] / 100.0)


# ===================================================================
# ⚔️ SÁT THƯƠNG VŨ KHÍ — DMG CỐ ĐỊNH (flat), CỘNG THẲNG vào sát thương !atk/!kynang/
# !tap ĐÃ ROLL SẴN (thay cho mô hình NHÂN % cũ) — ĐÚNG yêu cầu "item có dmg base cố
# định + dồn vào atk/tap ban đầu", mirror tinh thần cột "damage" (Base Attack Power)
# của bảng data thật swordburst2.fandom.com/wiki/Item_Database.
#
# ⚠️ CHẶN THEO TRƯỜNG PHÁI (`skill_data`, xem WEAPON_CLASSES["magic"] ở data/weapons.py):
#   - `skill_data is None`  -> ĐÂY LÀ ĐÒN ĐÁNH THƯỜNG (!atk/!tap/Ma Nộm) — MỌI vũ khí,
#     kể cả 3 lớp phép (staff/wand/grimoire), ĐỀU cộng dmg cố định. Đánh Thường là nơi
#     Vũ Khí phát huy chủ lực nhất, đúng yêu cầu "chủ yếu ảnh hưởng đến đánh thường".
#   - `skill_data` có giá trị (đang thi triển 1 Kỹ Năng Cá Nhân, !kynang) -> tra
#     `skill_data.get("elements")`:
#       * Skill KHÔNG có "elements" (Skill "kiếm kỹ/kiếm thuật" thuần, không mang
#         thiên hướng ma pháp — hiện CHƯA có Skill nào thuộc nhóm này trong
#         data/personal_skills.py, 100% Skill hiện có đều "water", nhưng hệ đã sẵn
#         sàng data-driven cho lúc thêm Skill kiếm kỹ sau này) -> vũ khí KHÔNG PHÉP
#         (melee/ranged/hybrid) VẪN cộng dmg cố định bình thường; vũ khí PHÉP thì
#         KHÔNG (staff/wand/grimoire không có ý nghĩa "vung kiếm" cho 1 chiêu kiếm
#         thuật thuần).
#       * Skill CÓ "elements" (Skill Phép, hiện = mọi Skill Thuỷ) -> CHỈ vũ khí PHÉP
#         (staff/wand/grimoire) mới cộng dmg cố định; vũ khí thường (kiếm/cung/búa...)
#         KHÔNG hỗ trợ được 1 chiêu phép thuật, trả flat_bonus = 0.
#
# CÔNG THỨC (giữ NGUYÊN cách tính Thông Thạo/crit/Phụ Kiện của mô hình cũ, chỉ đổi
# NHÂN -> CỘNG cho phần cốt lõi):
#     flat = damage * hệ_số_thông_thạo
#     NẾU crit (CLASS_CRIT_PERCENT + Bùa Chí Mạng) -> flat *= 2   (CHỈ nhân đôi riêng
#         phần dmg vũ khí, KHÔNG đụng tới phần sát thương gốc đã roll của !atk/!kynang)
#     flat *= (1 + tổng bonus_damage_percent từ 2 Phụ Kiện / 100)
#     dmg_mới = round(dmg_đã_roll) + round(flat)                  <- CỘNG THẲNG
#
# Muốn đổi độ mạnh TỔNG THỂ: chỉnh trực tiếp cột "damage" trong data/weapons.py (giờ
# LÀ chính con số cộng thẳng, không qua hệ số quy đổi % nào nữa).
# ===================================================================
def _skill_is_magic(skill_data: dict | None) -> bool:
    """True nếu `skill_data` mang thiên hướng Ma Pháp (có "elements", VD Skill Thuỷ) —
    False cho Skill "kiếm kỹ/kiếm thuật" (KHÔNG "elements") HOẶC `skill_data` rỗng."""
    return bool(skill_data and skill_data.get("elements"))


def dual_wield_class(bot, user_id: int) -> str | None:
    """class_key nếu `user_id` đang cầm 2 vũ khí ĐÚNG CÙNG LỚP (tay chính + tay phụ), ngược lại
    None (chỉ 1 vũ khí, hoặc 2 vũ khí khác lớp). Điều kiện mở khoá Skill Song Vũ Khí."""
    state = _equipped_raw(bot, user_id)
    main = get_weapon(state["weapon"]) if state.get("weapon") else None
    off = get_weapon(state["weapon_2"]) if state.get("weapon_2") else None
    if main is None or off is None or main["class_key"] != off["class_key"]:
        return None
    return main["class_key"]


def dual_skill_gate(bot, user_id: int, skill: dict) -> dict | None:
    """Kiểm tra điều kiện cầm 2 vũ khí của 1 Skill Vũ Khí. Trả None nếu ĐƯỢC dùng (skill 1 tay
    hoặc đã cầm đúng 2 vũ khí cùng lớp), hoặc {"ok": False, "reason": "dual_wield_required",
    "class_key": str} — nơi thi triển (core/weapon_skills.py::prepare_weapon_skill()) gọi
    hàm này TRƯỚC khi trừ Thể Lực và trả nguyên dict lỗi cho Cog báo người chơi."""
    if not skill.get("dual_wield"):
        return None
    if dual_wield_class(bot, user_id) == skill["weapon_class"]:
        return None
    return {"ok": False, "reason": "dual_wield_required", "class_key": skill["weapon_class"]}


def compute_weapon_attack_bonus(bot, user_id: int, rng: "random.Random | None" = None,
                                 skill_data: dict | None = None) -> dict:
    """Gọi SAU KHI !atk/!kynang/!tap (hoặc đánh Ma Nộm) đã roll xong sát thương GỐC
    của chính nó — trả về DMG CỐ ĐỊNH (flat_bonus) do vũ khí đang trang bị mang lại
    (xem công thức + luật chặn theo trường phái ở khối chú thích ngay trên). Trả về:
        {"flat_bonus": 0, "crit": False, "weapon_name": None, "class_key": None,
         "mastery_level": 1, "multiplier": 1.0}
    NẾU slot "weapon" đang TRỐNG, HOẶC bị CHẶN do lệch trường phái Phép/Kiếm Kỹ —
    `flat_bonus` = 0 nghĩa là KHÔNG cộng gì, an toàn 100% để gọi VÔ ĐIỀU KIỆN ở mọi
    đòn tấn công, kể cả user chưa từng vào Hồn Thư trang bị gì.

    `skill_data` — truyền None cho Đánh Thường (!atk/!tap/Ma Nộm !atk), truyền
    ĐÚNG dict Skill (PERSONAL_SKILLS[skill_key]) khi đang thi triển !kynang — xem
    luật chặn ở khối chú thích trên. `multiplier` (LUÔN 1.0 trong mô hình mới) được
    giữ lại CHỈ để các đoạn hiển thị embed cũ còn tham chiếu field này không bị lỗi
    KeyError — KHÔNG mang ý nghĩa tính toán nào nữa, dùng `flat_bonus` thay thế.

    `crit` ở đây là crit CỦA VŨ KHÍ (CLASS_CRIT_PERCENT + Bùa Chí Mạng), HOÀN TOÀN
    ĐỘC LẬP với mọi cơ chế crit/Poise sẵn có của core/models.py — nó chỉ nhân đôi
    ĐÚNG phần dmg cố định của vũ khí, KHÔNG đụng sát thương gốc đã roll."""
    r = rng or random
    empty = {
        "flat_bonus": 0, "crit": False, "weapon_name": None,
        "class_key": None, "mastery_level": 1, "multiplier": 1.0,
        "dual_wield": False, "offhand_name": None, "offhand_flat": 0,
    }
    state = _equipped_raw(bot, user_id)
    weapon_raw = state.get("weapon")
    if not weapon_raw:
        return empty

    item = get_weapon(weapon_raw)
    if item is None:
        return empty

    class_key = item["class_key"]
    is_magic_weapon = bool(WEAPON_CLASSES.get(class_key, {}).get("magic"))

    # 🔒 CHẶN THEO TRƯỜNG PHÁI — xem khối chú thích đầu mục để biết đầy đủ 2 nhánh.
    if skill_data is not None:
        if _skill_is_magic(skill_data) and not is_magic_weapon:
            return empty  # vũ khí thường không hỗ trợ Skill Phép.
        if not _skill_is_magic(skill_data) and is_magic_weapon:
            return empty  # vũ khí phép không hỗ trợ Skill kiếm kỹ thuần.
        # 🆕 Skill Song Vũ Khí mà KHÔNG đang cầm 2 vũ khí cùng lớp -> không cộng dmg vũ khí.
        # (Lưới an toàn — nơi thi triển nên chặn hẳn bằng dual_skill_gate() TRƯỚC khi trừ Thể Lực.)
        if skill_data.get("dual_wield") and dual_wield_class(bot, user_id) != class_key:
            return empty

    mastery_level = _mastery_level_for_class(bot, user_id, class_key)
    mastery_mult = mastery_damage_multiplier(mastery_level)

    acc_bonus = accessory_bonus_totals(bot, user_id)
    crit_percent = min(100, CLASS_CRIT_PERCENT.get(class_key, 0) + acc_bonus["crit_bonus_percent"])
    crit = r.uniform(0, 100) < crit_percent

    flat = item["damage"] * mastery_mult

    # 🗡️🗡️ SONG KIẾM — cộng dmg vũ khí TAY PHỤ (thông thạo theo ĐÚNG lớp của nó, hệ số
    # OFFHAND_DAMAGE_MULT). Áp cùng luật chặn Phép/Kiếm Kỹ như tay chính: nếu tay phụ
    # không hợp với Skill đang dùng thì tay phụ đơn giản KHÔNG cộng (tay chính vẫn tính).
    offhand_flat = 0.0
    offhand_name = None
    offhand_raw = state.get("weapon_2")
    offhand_item = get_weapon(offhand_raw) if offhand_raw else None
    if offhand_item is not None:
        off_class = offhand_item["class_key"]
        off_magic = bool(WEAPON_CLASSES.get(off_class, {}).get("magic"))
        blocked = skill_data is not None and (_skill_is_magic(skill_data) != off_magic)
        if not blocked:
            off_mastery = mastery_damage_multiplier(_mastery_level_for_class(bot, user_id, off_class))
            offhand_flat = offhand_item["damage"] * off_mastery * offhand_damage_mult(offhand_item)
            offhand_name = offhand_item["name"]
    flat += offhand_flat

    if crit:
        flat *= 2
    flat *= (1 + acc_bonus["bonus_damage_percent"] / 100.0)

    return {
        "flat_bonus": max(0, round(flat)),
        "crit": crit,
        "weapon_name": item["name"],
        "class_key": class_key,
        "mastery_level": mastery_level,
        "multiplier": 1.0,  # xem docstring — không còn ý nghĩa tính toán, chỉ giữ chỗ.
        "dual_wield": offhand_name is not None,
        "offhand_name": offhand_name,
        "offhand_flat": round(offhand_flat),
    }


# ===================================================================
# 🗡️ PROC TRƯỜNG PHÁI CHO ĐÁNH THƯỜNG (!atk) — xem docstring đầy đủ ở
# data/weapons.py::ATK_PROC_EFFECTS. Hàm dưới đây CHỈ ROLL (không tự áp lên mục
# tiêu) — 3 nơi gọi (core/personal_skill_duel.py::do_attack(),
# core/duel_dummy.py::resolve_attack_on_dummy(), core/babel_tower.py::
# resolve_player_hit_on_mob()) tự quyết định cách áp phù hợp với state mục tiêu
# đang có (người chơi thật / Ma Nộm / quái).
# ===================================================================
def roll_atk_proc(bot, user_id: int, rng: "random.Random | None" = None) -> dict | None:
    """Roll xem đòn Đánh Thường của `user_id` có kích hoạt proc trường phái hay
    không — dựa theo vũ khí ĐANG TRANG BỊ (data/weapons.py::ATK_PROC_EFFECTS).

    Trả None nếu: KHÔNG trang bị vũ khí, item_key lỗi, hoặc KHÔNG trúng roll %
    (an toàn 100% để gọi VÔ ĐIỀU KIỆN ở mọi đòn Đánh Thường).

    "execute_low_hp" LUÔN trả về nguyên effect dict (KHÔNG roll %, vì bản chất nó
    không có "chance" — chỉ có tác dụng NẾU %HP mục tiêu đủ thấp) — nơi gọi tự đọc
    "threshold"/"bonus" rồi tự quyết định áp hay bỏ qua theo HP THẬT của mục tiêu
    (module này không biết gì về mục tiêu, chỉ biết vũ khí của `user_id`)."""
    r = rng or random
    state = _equipped_raw(bot, user_id)
    weapon_raw = state.get("weapon")
    if not weapon_raw:
        return None
    item = get_weapon(weapon_raw)
    if item is None:
        return None
    effect = get_atk_proc_effect(item["class_key"])
    if effect is None:
        return None
    if effect["type"] == "execute_low_hp":
        return effect
    if r.random() < effect.get("chance", 0.0):
        return effect
    return None


def _apply_mpkk(bot, user_id: int, class_key: str | None) -> dict:
    """MPKK cho 1 đòn: trả {"active", "damage_mult", "speed_mult", "mana_spent"}. Trừ mana THẬT
    (user_level.spend_mana) mỗi đòn khi active; không đủ mana -> không kích hoạt, đòn vẫn đánh bình thường."""
    off = {"active": False, "damage_mult": 1.0, "speed_mult": 1.0, "mana_spent": 0}
    if not class_key:
        return off
    from core import sword_path as swp   # import trễ chống vòng
    if not swp.mpkk_awakened(bot, user_id, class_key):
        return off
    now, cap = user_level.get_mana(bot, user_id)
    st = swp.mpkk_state(bot, user_id, class_key, now, cap)
    if not st["active"]:
        return off
    cost = st["drain_per_turn"]
    ok, _left = user_level.spend_mana(bot, user_id, cost)
    if not ok:
        return off
    swp.record_mpkk_combat_use(bot, user_id, class_key)
    return {"active": True, "damage_mult": st["damage_mult"], "speed_mult": st["speed_mult"],
            "mana_spent": round(cost)}


def _qtt_for_hit(bot, user_id: int, class_key: str | None, consume: bool) -> dict:
    """Quang Tốc Trảm cho 1 đòn (Cấp 4 + đã thức tỉnh): {"active","damage_mult","ignore_range","block_pierce",
    "drain","mana_spent"}. consume=True trừ mana THẬT (QTT_MANA_DRAIN_PCT x trần) — thiếu mana thì không kích hoạt."""
    off = {"active": False, "damage_mult": 1.0, "ignore_range": False, "block_pierce": 0.0,
           "drain": 0.0, "mana_spent": 0}
    if not class_key:
        return off
    from core import sword_path as swp   # import trễ chống vòng
    now, cap = user_level.get_mana(bot, user_id)
    st = swp.qtt_state(bot, user_id, class_key, now, cap)
    if not st["active"]:
        return off
    spent = 0
    if consume:
        ok, _left = user_level.spend_mana(bot, user_id, st["drain"])
        if not ok:
            return off
        spent = round(st["drain"])
    return {**st, "mana_spent": spent}


def sword_path_attack_modifiers(bot, user_id: int, class_key: str | None,
                                skill_data: dict | None = None, consume_mana: bool = True,
                                mpkk_override: dict | None = None) -> dict:
    """Hệ số sát thương GỘP của Con Đường Kiếm Sĩ cho 1 HÀNH ĐỘNG tấn công: MPKK (Cấp 2+) x
    sát thương Thượng Cấp (Cấp 3) x combo (chỉ khi skill có multi_hit).

    Điểm dùng CHUNG cho apply_weapon_bonus() (Tháp/Ma Nộm) và core/personal_skill_duel.py (PvP) để
    không lệch nhau. consume_mana=True: trừ mana THẬT 1 lần + ghi cờ mpkk_combat_used (qua
    _apply_mpkk). `mpkk_override`: truyền kết quả MPKK đã tính ở đòn ĐẦU để các đòn phụ multi_hit
    dùng lại, KHÔNG trừ mana lần nữa.
    Trả {"multiplier": float, "mpkk": dict, "school_mods": dict}."""
    neutral_school = {"damage_mult": 1.0, "speed_mult": 1.0, "combo_mult": 1.0, "stamina_cost_mult": 1.0}
    off = {"active": False, "damage_mult": 1.0, "speed_mult": 1.0, "mana_spent": 0}
    if not class_key:
        return {"multiplier": 1.0, "mpkk": off, "school_mods": neutral_school}
    from core import sword_path as swp   # import trễ chống vòng
    if mpkk_override is not None:
        mpkk = mpkk_override
    elif consume_mana:
        mpkk = _apply_mpkk(bot, user_id, class_key)
    else:
        mpkk = dict(off)
        if swp.mpkk_awakened(bot, user_id, class_key):
            now, cap = user_level.get_mana(bot, user_id)
            st = swp.mpkk_state(bot, user_id, class_key, now, cap)
            if st["active"]:
                mpkk = {"active": True, "damage_mult": st["damage_mult"],
                        "speed_mult": st["speed_mult"], "mana_spent": 0}
    mult = mpkk["damage_mult"] if mpkk["active"] else 1.0
    # ⚡ Quang Tốc Trảm (Cấp 4): chồng lên MPKK. Kết quả gắn vào mpkk["qtt"] để mpkk_override của multi_hit
    # dùng lại (KHÔNG trừ mana lần nữa) và để nơi gọi đọc ignore_range / block_pierce.
    if "qtt" not in mpkk:
        mpkk = dict(mpkk)
        mpkk["qtt"] = _qtt_for_hit(bot, user_id, class_key, consume=consume_mana)
    if mpkk["qtt"]["active"]:
        mult *= mpkk["qtt"]["damage_mult"]
    school_mods = swp.stage3_combat_modifiers(bot, user_id, class_key)
    mult *= school_mods["damage_mult"]
    if skill_data and any(e.get("type") == "multi_hit" for e in (skill_data.get("special_effects") or [])):
        mult *= school_mods["combo_mult"]
    return {"multiplier": mult, "mpkk": mpkk, "school_mods": school_mods}


def mpkk_speed_multiplier(bot, user_id: int) -> float:
    """Hệ số tốc độ MPKK của vũ khí đang cầm, CHỈ ĐỌC (KHÔNG trừ mana) — để Babel nhân vào tỉ lệ né
    (EVADE_DODGE_CHANCE). 1.0 nếu chưa thức tỉnh / mana dưới ngưỡng / không cầm kiếm thuộc Con Đường."""
    item = get_weapon(_equipped_raw(bot, user_id).get("weapon") or "")
    if item is None:
        return 1.0
    from core import sword_path as swp
    now, cap = user_level.get_mana(bot, user_id)
    mpkk_speed = swp.mpkk_state(bot, user_id, item["class_key"], now, cap)["speed_mult"]
    return mpkk_speed * swp.stage3_combat_modifiers(bot, user_id, item["class_key"])["speed_mult"]


def multi_hit_flat_share(skill_data: dict | None) -> float:
    """Tỉ lệ dmg cố định của vũ khí mà MỖI đòn nhỏ của skill multi_hit được cộng = 1 / hit_count.
    Skill đơn đòn / Đánh Thường -> 1.0. Skill multi_hit chia base_percent thành N đòn nhỏ, nên flat vũ khí
    cũng phải chia N: nếu không, tổng flat = N x vũ khí (skill 10 hit + vũ khí 2800 ra ~28,000)."""
    for e in ((skill_data or {}).get("special_effects") or []):
        if e.get("type") == "multi_hit":
            return 1.0 / max(1, int(e.get("hit_count", 1) or 1))
    return 1.0


def apply_weapon_bonus(bot, user_id: int, damage: float,
                       rng: "random.Random | None" = None,
                       skill_data: dict | None = None,
                       mpkk_override: dict | None = None) -> tuple[int, dict]:
    """Tiện ích GỘP 1 dòng cho nơi gọi — CỘNG THẲNG dmg cố định của vũ khí vào `damage`
    (đã roll xong), trả về `(damage_mới_đã_làm_tròn, info_dict_của_compute_weapon_attack_bonus)`.

    Đây là điểm gọi DUY NHẤT nên dùng ở core/personal_skill_duel.py,
    core/babel_tower.py, core/duel_dummy.py — để 3 nơi không tự cộng tay mỗi nơi 1
    kiểu (dễ lệch). An toàn khi `damage` <= 0 (dmg cố định của vũ khí vẫn CỘNG vào,
    vì đây là 1 nguồn sát thương riêng biệt, không phụ thuộc đòn gốc có roll ra gì
    hay không — chỉ kẹp sàn 0 ở kết quả CUỐI).

    `skill_data` — truyền THẲNG xuống compute_weapon_attack_bonus() để áp luật chặn
    theo trường phái Phép/Kiếm Kỹ (xem docstring hàm đó) — mặc định None (Đánh
    Thường, không chặn gì, MỌI vũ khí đều cộng được)."""
    info = compute_weapon_attack_bonus(bot, user_id, rng, skill_data=skill_data)

    # 🌀 Ma Pháp Kiếm Kỹ: nhân PHẦN SÁT THƯƠNG GỐC (trước khi cộng dmg cố định của vũ khí).
    # Chỉ khi vũ khí đang cầm được chấp nhận cho đòn này (compute_* trả class_key=None nếu bị chặn)
    # và trường phái thuộc Con Đường Kiếm Sĩ. Mỗi đòn trừ MPKK_MANA_DRAIN_PCT x trần mana.
    # `mpkk_override`: vòng multi_hit truyền info["mpkk"] của đòn ĐẦU vào các đòn sau -> mana MPKK/QTT chỉ trừ 1 lần.
    sword = sword_path_attack_modifiers(bot, user_id, info.get("class_key"), skill_data,
                                        mpkk_override=mpkk_override)
    info["mpkk"] = sword["mpkk"]
    damage *= sword["multiplier"]
    info["sword_school_modifiers"] = sword["school_mods"]
    # Con Đường Kiếm Sĩ khuếch đại cả dmg cố định của vũ khí (kể cả tay phụ của Song Kiếm):
    # MPKK (Cấp 2) x Quang Tốc Trảm (Cấp 4) x damage_mult lưu phái (Cấp 3) x combo_mult (nếu multi_hit).
    # sword["multiplier"] đã gộp đủ các hệ số này -> phần gốc và phần vũ khí luôn dùng CHUNG 1 hệ số,
    # không còn lệch (trước đây school_mods chỉ nhân dmg gốc nên Cấp 3 gần như vô tác dụng).
    flat_mult = sword["multiplier"]
    # Skill multi_hit: mỗi đòn nhỏ chỉ mang 1/hit_count dmg cố định vũ khí (xem multi_hit_flat_share).
    flat_mult *= multi_hit_flat_share(skill_data)
    new_damage = max(0, round(damage) + round(info["flat_bonus"] * flat_mult))

    # 🩸 DEBUFF THỂ TRẠNG (core/vitals_warning.py) — Sinh Mệnh Tuần thấp -> đòn yếu đi.
    # Đặt ĐÚNG ở điểm gọi DUY NHẤT này (docstring phía trên) để phủ luôn PvP, Ma Nộm và
    # Tháp Zenith mà không phải sửa từng nơi. Import trễ, tránh vòng phụ thuộc
    # (vitals_warning -> economy -> user_level; equipment cũng import user_level).
    from core import vitals_warning
    vitals_mult = vitals_warning.damage_multiplier(bot, user_id)
    if vitals_mult < 1.0:
        new_damage = max(0, round(new_damage * vitals_mult))
    info["vitals_damage_mult"] = vitals_mult
    return new_damage, info


# ===================================================================
# 🛡️ GIẢM SÁT THƯƠNG NHẬN VÀO — Áo Giáp (% cố định) + Khiên (% cơ hội chặn 1 đòn,
# giảm mạnh khi chặn trúng).
# ===================================================================
def mitigate_incoming_damage(bot, user_id: int, damage: int, rng: "random.Random | None" = None) -> dict:
    """Gọi NGAY TRƯỚC KHI trừ HP thật của `user_id` do 1 đòn tấn công/quái gây ra —
    trả về {"final_damage": int, "blocked": bool, "armor_reduced": int,
    "shield_reduced": int} — an toàn 100% (final_damage == damage, không giảm gì) nếu
    KHÔNG trang bị Giáp/Khiên nào."""
    r = rng or random
    if damage <= 0:
        return {"final_damage": damage, "blocked": False, "armor_reduced": 0, "shield_reduced": 0}

    state = _equipped_raw(bot, user_id)
    remaining = float(damage)

    armor_reduced = 0
    armor_raw = state.get("armor")
    if armor_raw:
        armor_item = get_armor(armor_raw)
        if armor_item is not None:
            cut = remaining * (armor_item["damage_reduction_percent"] / 100.0)
            armor_reduced = round(cut)
            remaining -= cut

    blocked = False
    shield_reduced = 0
    shield_raw = state.get("shield")
    if shield_raw:
        shield_item = get_shield(shield_raw)
        if shield_item is not None and r.uniform(0, 100) < shield_item["block_chance_percent"]:
            blocked = True
            cut = remaining * (shield_item["block_reduction_percent"] / 100.0)
            shield_reduced = round(cut)
            remaining -= cut

    final_damage = max(0, round(remaining))
    return {
        "final_damage": final_damage, "blocked": blocked,
        "armor_reduced": armor_reduced, "shield_reduced": shield_reduced,
    }