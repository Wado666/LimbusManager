"""core/inventory.py

Kho Đồ (Inventory) Cổ Vật — lưu TRỰC TIẾP trên bot (bot.player_inventory: dict[user_id,
dict[item_key, số_lượng]]), giống HỆT pattern bot.player_currency/bot.player_shards ở
core/economy.py (nạp/lưu sẵn ở core/storage.py, các Cog KHÔNG cần tự quản lý vòng đời).

Cổ Vật nhặt được từ Room Sự Kiện Dungeon (core/dungeon_rooms.py::_pick_artifact()) được
CỘNG THẲNG vào đây (persist qua save_state.json, SỐNG SÓT qua nhiều lần Dungeon khác
nhau — khác với E.G.O Gift thật của core/dungeon_gift_engine.py chỉ sống trong 1
DungeonRun) — người chơi xem lại bằng `/inventory`, dùng bằng `/use_item`.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/economy.py,
core/status_effects.py. Cog (cogs/dungeon.py) tự lo build embed/lệnh.

📦 HIỆU ỨNG (`effect["type"]` trong data/artifacts.py) — vì đây là đồ CŨ KỸ nên hiệu
ứng CỐ Ý nhỏ, chỉ áp dụng lên "player" (dict combat state của 1 Id trong DungeonRun):
    - "currency"           : cộng thẳng tiền tệ (dùng được NGOÀI Dungeon).
    - "heal_hp_percent"     : hồi `value` * max_hp (kẹp trần ở max_hp).
    - "heal_sanity"         : cộng thẳng `value` Tinh Thần (kẹp biên -45..45).
    - "gain_power"          : cộng `value` stack Power (core/status_effects.py::gain_power()).
    - "cleanse_and_heal"    : xoá sạch 6 DoT (Burn/Bleed/Poison/Rupture/Tremor/Sink) +
                              hồi thêm `heal_hp_percent` * max_hp.
    - "full_restore_small"  : gộp cleanse + hồi cả HP (`heal_hp_percent`) lẫn Sanity
                              (`heal_sanity`) — dùng cho tier legendary.
Mọi hiệu ứng đụng tới HP/Sanity/status ĐỀU CẦN 1 `player` dict thật (đang trong
DungeonRun) — `usable_outside_dungeon=False` trong data/artifacts.py đánh dấu đúng
những item này, use_item() tự chặn và HOÀN LẠI item nếu gọi thiếu `player`.
"""
from core import status_effects as se
from core import economy
from data.artifacts import get_artifact, artifact_display_name

# Kẹp biên Sanity GIỐNG HỆT core/dungeon_rooms.py / core/dungeon_battle.py (-45..45) —
# lặp lại hằng số thay vì import chéo dungeon_rooms.py (module đó pure-logic riêng,
# tránh phụ thuộc vòng không cần thiết).
SANITY_MIN, SANITY_MAX = -45, 45

# ⚠️ NAMESPACE CHIA SẺ VỚI cogs/tavern.py: bot.player_inventory là CHUNG 1 dict cho CẢ
# Cổ Vật Dungeon (data/artifacts.py, key thường VD "rusty_coin") LẪN món ăn/uống Quán Xá
# (data/shops.py, key có tiền tố "food:<shop_key>:<item_key>" — xem cogs/tavern.py::
# _food_key()). Hằng số này TỪNG bị định nghĩa RIÊNG ở cogs/tavern.py (trùng lặp) —
# chuyển về đây để LÀ NGUỒN DUY NHẤT, tránh lệch nhau giữa 2 nơi lọc theo tiền tố (đã xảy
# ra thật: cogs/dungeon.py::/inventory KHÔNG hề biết tiền tố này, hiển thị nhầm mọi món ăn/
# uống thành "❓ Cổ Vật đã ngừng hỗ trợ" — xem is_food_key()/get_artifact_inventory() bên
# dưới, dùng để sửa đúng chỗ đó).
FOOD_KEY_PREFIX = "food:"

# ⚠️ NAMESPACE THỨ 3, CHUNG DICT — E.G.O Gift đã MUA (qua `/lcorp_ego_gift_buy`,
# cogs/lcorp_ego_gift.py) nhưng CHƯA "dùng" vào 1 trận nào, lưu key dạng
# "ego_gift:<gift_key>" (gift_key tra thẳng được trong data/dungeon_gifts_db.py::
# DUNGEON_GIFTS). KHÁC HẲN Cổ Vật (data/artifacts.py) — Gift KHÔNG có `effect` áp lên 1
# `player` dict qua use_item() bên dưới, mà được CỘNG THẲNG vào `run.team_gifts` của 1
# DungeonRun đang sống (xem core/dungeon_gift_engine.py::has_gift()) —
# cogs/lcorp_ego_gift.py tự lo phần "dùng" đó, module này chỉ lo namespace + CRUD kho đồ,
# giống hệt FOOD_KEY_PREFIX ở trên.
EGO_GIFT_KEY_PREFIX = "ego_gift:"

# ⚠️ NAMESPACE THỨ 4, CHUNG DICT — Nguyên Liệu Quái Vật (data/monster_materials.py),
# rơi từ hoàn thành Nhiệm Vụ Hội Mạo Hiểm Giả (hạng Vàng/Bạch Kim, core/guild_quests.py)
# LẪN từ dọn sạch 1 tầng Tháp Zenith (core/babel_tower.py, MỚI — xem
# core/monster_materials.py::roll_babel_material_drop()), lưu key dạng
# "material:<material_key>" (material_key tra thẳng được trong data/monster_materials.py
# ::MONSTER_MATERIALS). TRƯỚC BẢN NÀY, Nguyên Liệu Quái Vật lưu ở 1 dict RIÊNG hẳn
# (bot.guild_materials, core/monster_materials.py) — bản này HỢP NHẤT vào chung
# bot.player_inventory để chỉ còn ĐÚNG 1 kho đồ duy nhất trong bot (Cổ Vật + món ăn/
# uống + E.G.O Gift + Nguyên Liệu), dễ bảo trì hơn hẳn 2 dict rời rạc. Nguyên Liệu VẪN
# xem/bán qua lệnh RIÊNG (`!nguyen_lieu`/`!nguyen_lieu_ban`, cogs/guild_hall.py) —
# KHÔNG hiện trong `/inventory` (Cổ Vật) hay `/tui_do_an` (món ăn), đúng tinh thần "1
# kho lưu trữ chung, nhiều lệnh xem theo từng loại" mà 3 namespace kia đã áp dụng.
MATERIAL_KEY_PREFIX = "material:"

# ⚠️ NAMESPACE THỨ 5, CHUNG DICT — Vật Tư dạng "item" mua từ Kho Lưu Trữ Vũ Khí/Vật Tư
# (data/guild_supplies.py, hiệu ứng {"type": "item"} — Bình Hồi Phục/Bình Ma Lực...),
# lưu key dạng "potion:<item_key>" (item_key tra thẳng được trong
# data/guild_supplies.py::GUILD_SUPPLIES). Dùng SAU khi mua (KHÔNG áp ngay lúc mua như
# 4 món hồi Đói/Khát gốc của Kho Vật Tư) qua ĐÚNG lệnh CHUNG `/dung kho_vat_tu
# <item_key>` (cogs/tavern.py, xem data/guild_supplies.py::SUPPLY_DEPOT_SHOP_KEY) —
# tái dùng 1 lệnh /dung cho cả món ăn/uống Quán Xá LẪN vật tư Kho Vật Tư, thay vì đẻ
# thêm 1 lệnh riêng chỉ khác nhau ở nguồn dữ liệu.
POTION_KEY_PREFIX = "potion:"

# ⚠️ NAMESPACE THỨ 6, CHUNG DICT — Vật phẩm "tự do" do NPC tự ý tặng/bán qua
# core/npc_actions.py (VD Mira: Mẫu Khoáng Vụn, Bột Thử Kim Loại; Bram: Bánh Mì
# Nướng, Rượu Nhẹ Quán Bram) — KHÔNG tra cứu qua bất kỳ catalog nào (data/artifacts.py,
# data/shops.py, data/monster_materials.py, data/guild_supplies.py), tên là chuỗi TỰ DO
# do bạn tự đặt trong core/npc_permissions.py::NPC_PERMISSION_OVERRIDES — lưu key dạng
# "npc_item:<tên>" để KHÔNG lẫn vào `/inventory` (Cổ Vật) hiển thị sai thành "❓ Cổ Vật
# đã ngừng hỗ trợ" (item không tra được qua get_artifact()), đúng tinh thần 5 namespace
# kia đã áp dụng.
NPC_ITEM_KEY_PREFIX = "npc_item:"


def is_food_key(item_key: str) -> bool:
    """True nếu `item_key` thuộc namespace món ăn/uống Quán Xá (tiền tố FOOD_KEY_PREFIX),
    KHÔNG phải Cổ Vật Dungeon thật — dùng để bất kỳ nơi nào duyệt qua toàn bộ
    bot.player_inventory (VD `/inventory`) tự lọc bỏ, không hiển thị nhầm là Cổ Vật."""
    return item_key.startswith(FOOD_KEY_PREFIX)


def is_ego_gift_key(item_key: str) -> bool:
    """True nếu `item_key` thuộc namespace E.G.O Gift đã mua (tiền tố EGO_GIFT_KEY_PREFIX)
    — dùng để `/inventory` (Cổ Vật) LẪN `/tui_do_an` (món ăn/uống) tự lọc bỏ, không hiển
    thị nhầm Gift thành 1 trong 2 loại kia. Xem cogs/lcorp_ego_gift.py để biết nơi thêm/
    bớt/dùng key này."""
    return item_key.startswith(EGO_GIFT_KEY_PREFIX)


def is_material_key(item_key: str) -> bool:
    """True nếu `item_key` thuộc namespace Nguyên Liệu Quái Vật (tiền tố
    MATERIAL_KEY_PREFIX) — dùng để `/inventory` (Cổ Vật) LẪN `/tui_do_an` (món ăn/uống)
    tự lọc bỏ, không hiển thị nhầm Nguyên Liệu thành 1 trong 2 loại kia."""
    return item_key.startswith(MATERIAL_KEY_PREFIX)


def material_item_key(material_key: str) -> str:
    """Key namespace lưu trong Kho Đồ chung cho 1 Nguyên Liệu, VD 'material:tinh_the_hu_vo'."""
    return f"{MATERIAL_KEY_PREFIX}{material_key}"


def parse_material_key(item_key: str) -> str | None:
    """Ngược lại material_item_key() — trả về đúng material_key gốc (tra được trong
    MONSTER_MATERIALS), None nếu `item_key` không đúng định dạng Nguyên Liệu."""
    if not is_material_key(item_key):
        return None
    return item_key[len(MATERIAL_KEY_PREFIX):]


def get_material_inventory(bot, user_id: int) -> dict:
    """Giống get_inventory() nhưng CHỈ GIỮ Nguyên Liệu Quái Vật (is_material_key()),
    trả về dict {material_key gốc (đã bỏ tiền tố): số_lượng} — dùng ở
    core/monster_materials.py cho `!nguyen_lieu`/`!nguyen_lieu_ban`."""
    raw = _get_inventory(bot, user_id)
    return {
        parse_material_key(k): v
        for k, v in raw.items()
        if is_material_key(k) and v > 0
    }


def is_potion_key(item_key: str) -> bool:
    """True nếu `item_key` thuộc namespace Vật Tư Kho Lưu Trữ (tiền tố
    POTION_KEY_PREFIX) — dùng để `/inventory` (Cổ Vật) LẪN `/tui_do_an` (món ăn/uống)
    tự lọc bỏ, không hiển thị nhầm thành 1 trong các loại kia."""
    return item_key.startswith(POTION_KEY_PREFIX)


def potion_item_key(supply_key: str) -> str:
    """Key namespace lưu trong Kho Đồ chung cho 1 Vật Tư dạng "item", VD
    'potion:health_potion'."""
    return f"{POTION_KEY_PREFIX}{supply_key}"


def parse_potion_key(item_key: str) -> str | None:
    """Ngược lại potion_item_key() — trả về đúng supply_key gốc (tra được trong
    data/guild_supplies.py::GUILD_SUPPLIES), None nếu `item_key` không đúng định dạng
    Vật Tư (VD lỡ là key Cổ Vật/món ăn/nguyên liệu thường, không có tiền tố)."""
    if not is_potion_key(item_key):
        return None
    return item_key[len(POTION_KEY_PREFIX):]


def get_potion_inventory(bot, user_id: int) -> dict:
    """Giống get_material_inventory() nhưng CHỈ GIỮ Vật Tư Kho Lưu Trữ
    (is_potion_key()), trả về dict {supply_key gốc (đã bỏ tiền tố): số_lượng} — dùng ở
    cogs/tavern.py::/dung để biết số lượng hiện có trước khi dùng."""
    raw = _get_inventory(bot, user_id)
    return {
        parse_potion_key(k): v
        for k, v in raw.items()
        if is_potion_key(k) and v > 0
    }


def ego_gift_item_key(gift_key: str) -> str:
    """Key namespace lưu trong Kho Đồ chung cho 1 E.G.O Gift, VD 'ego_gift:faith'."""
    return f"{EGO_GIFT_KEY_PREFIX}{gift_key}"


def parse_ego_gift_key(item_key: str) -> str | None:
    """Ngược lại ego_gift_item_key() — trả về đúng gift_key gốc (tra được trong
    DUNGEON_GIFTS), None nếu `item_key` không đúng định dạng Gift (VD lỡ là key Cổ Vật/
    món ăn thường, không có tiền tố)."""
    if not is_ego_gift_key(item_key):
        return None
    return item_key[len(EGO_GIFT_KEY_PREFIX):]


def get_ego_gift_inventory(bot, user_id: int) -> dict:
    """Giống get_inventory() nhưng CHỈ GIỮ E.G.O Gift (is_ego_gift_key()), trả về dict
    {gift_key gốc (đã bỏ tiền tố): số_lượng} — dùng ở cogs/lcorp_ego_gift.py cho
    `/lcorp_ego_gift_inventory`, `/lcorp_ego_gift_use`, `/lcorp_ego_gift_give`."""
    raw = _get_inventory(bot, user_id)
    return {
        parse_ego_gift_key(k): v
        for k, v in raw.items()
        if is_ego_gift_key(k) and v > 0
    }


def is_npc_item_key(item_key: str) -> bool:
    """True nếu `item_key` thuộc namespace vật phẩm tự do do NPC tặng/bán (tiền tố
    NPC_ITEM_KEY_PREFIX) — dùng để `/inventory` (Cổ Vật) LẪN các namespace khác tự lọc
    bỏ, không hiển thị nhầm thành 1 trong các loại kia."""
    return item_key.startswith(NPC_ITEM_KEY_PREFIX)


def npc_item_key(name: str) -> str:
    """Key namespace lưu trong Kho Đồ chung cho 1 vật phẩm tự do NPC tặng/bán qua
    core/npc_actions.py, VD 'npc_item:Bánh Mì Nướng'."""
    return f"{NPC_ITEM_KEY_PREFIX}{name}"


def parse_npc_item_key(item_key: str) -> str | None:
    """Ngược lại npc_item_key() — trả về đúng tên gốc (đúng chuỗi khai trong
    core/npc_permissions.py), None nếu `item_key` không đúng định dạng namespace này."""
    if not is_npc_item_key(item_key):
        return None
    return item_key[len(NPC_ITEM_KEY_PREFIX):]


def get_npc_item_inventory(bot, user_id: int) -> dict:
    """Giống get_material_inventory() nhưng CHỈ GIỮ vật phẩm tự do do NPC tặng/bán
    (is_npc_item_key()), trả về dict {tên gốc (đã bỏ tiền tố): số_lượng}."""
    raw = _get_inventory(bot, user_id)
    return {
        parse_npc_item_key(k): v
        for k, v in raw.items()
        if is_npc_item_key(k) and v > 0
    }


# =================================================================
# KHO ĐỒ THÔ — dict[user_id, dict[item_key, count]]
# =================================================================
def _get_inventory(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_inventory"):
        bot.player_inventory = {}
    if user_id not in bot.player_inventory:
        bot.player_inventory[user_id] = {}
    return bot.player_inventory[user_id]


def get_inventory(bot, user_id: int) -> dict:
    """Bản sao dict {item_key: số_lượng} của 1 người chơi — KHÔNG bao gồm item số
    lượng 0 (add_item/remove_item tự dọn key về 0 khi hết). TOÀN BỘ namespace chung
    (Cổ Vật LẪN món ăn/uống Quán Xá, xem FOOD_KEY_PREFIX ở trên) — nơi gọi tự lọc theo
    nhu cầu riêng (cogs/tavern.py::tui_do_an() lọc GIỮ food key, cogs/dungeon.py::
    /inventory nên dùng get_artifact_inventory() bên dưới thay vì hàm này để tự động
    LOẠI food key)."""
    return dict(_get_inventory(bot, user_id))


def get_artifact_inventory(bot, user_id: int) -> dict:
    """Giống get_inventory() nhưng LOẠI SẠCH món ăn/uống Quán Xá (is_food_key()), E.G.O
    Gift đã mua (is_ego_gift_key()), Nguyên Liệu Quái Vật (is_material_key()), Vật Tư
    Kho Lưu Trữ (is_potion_key()) VÀ vật phẩm tự do NPC tặng/bán (is_npc_item_key(),
    MỚI) — dùng cho bất kỳ nơi nào chỉ muốn xem đúng Cổ Vật Dungeon thật (VD
    `/inventory` ở cogs/dungeon.py), tránh hiển thị nhầm 5 loại kia thành '❓ Cổ Vật đã
    ngừng hỗ trợ' chỉ vì key của chúng không khớp DUNGEON_ARTIFACTS."""
    return {
        k: v for k, v in _get_inventory(bot, user_id).items()
        if not is_food_key(k) and not is_ego_gift_key(k) and not is_material_key(k)
        and not is_potion_key(k) and not is_npc_item_key(k)
    }


def get_item_count(bot, user_id: int, item_key: str) -> int:
    return _get_inventory(bot, user_id).get(item_key, 0)


def add_item(bot, user_id: int, item_key: str, qty: int = 1) -> int:
    """Cộng `qty` Cổ Vật vào Kho Đồ, trả về số lượng MỚI sau khi cộng."""
    inv = _get_inventory(bot, user_id)
    inv[item_key] = inv.get(item_key, 0) + qty
    return inv[item_key]


def remove_item(bot, user_id: int, item_key: str, qty: int = 1) -> bool:
    """Trừ `qty` Cổ Vật NẾU đủ. Trả về True nếu trừ thành công, False nếu không đủ
    (không đủ thì KHÔNG trừ gì cả). Tự xoá hẳn key khỏi dict khi về 0 (giữ Kho Đồ gọn,
    không hiện dòng '0 cái' ở /inventory)."""
    inv = _get_inventory(bot, user_id)
    if inv.get(item_key, 0) < qty:
        return False
    inv[item_key] -= qty
    if inv[item_key] <= 0:
        del inv[item_key]
    return True


# =================================================================
# SỬ DỤNG CỔ VẬT — trừ item + áp hiệu ứng thật
# =================================================================
def _heal_hp_percent(player: dict, percent: float) -> int:
    before = player["hp"]
    heal = max(1, int(player["max_hp"] * percent))
    player["hp"] = min(player["max_hp"], before + heal)
    return player["hp"] - before


def _add_sanity(player: dict, delta: int) -> int:
    player["sanity"] = max(SANITY_MIN, min(SANITY_MAX, player.get("sanity", 0) + delta))
    return player["sanity"]


def apply_artifact_effect(item: dict, bot, user_id: int, player: dict | None) -> str:
    """Áp hiệu ứng THẬT của 1 Cổ Vật (data đã lấy qua get_artifact()) — trả về 1 dòng
    text mô tả kết quả. KHÔNG tự trừ item khỏi Kho Đồ (use_item() bên dưới lo việc đó
    TRƯỚC khi gọi hàm này, để không trừ nhầm khi hiệu ứng lỡ áp dụng thất bại)."""
    effect = item["effect"]
    kind = effect["type"]

    if kind == "currency":
        currency = effect["currency"]
        amount = effect["value"]
        new_balance = economy.add_currency(bot, user_id, currency, amount)
        label = "Lunacy" if currency == "idea" else "Vé Quay"
        return f"Bạn nấu chảy **{item['name']}**, đổi được **+{amount} {label}** (số dư: {new_balance})."

    if kind == "heal_hp_percent":
        healed = _heal_hp_percent(player, effect["value"])
        return f"Dùng **{item['name']}** — hồi lại **{healed} HP** (còn {player['hp']}/{player['max_hp']})."

    if kind == "heal_sanity":
        new_sanity = _add_sanity(player, effect["value"])
        return f"Dùng **{item['name']}** — Tinh Thần nhích lên (+{effect['value']}, hiện tại: {new_sanity})."

    if kind == "gain_power":
        status = se.ensure_status(player)
        new_power = se.gain_power(status, effect["value"])
        return f"Dùng **{item['name']}** — tích thêm **{effect['value']} stack Power** (hiện tại: {new_power})."

    if kind == "cleanse_and_heal":
        status = se.ensure_status(player)
        cleared = se.clear_all_dots(status)
        healed = _heal_hp_percent(player, effect.get("heal_hp_percent", 0))
        cleared_text = ", ".join(f"{v} {k}" for k, v in cleared.items()) if cleared else "không có gì để thanh tẩy"
        return (f"Dùng **{item['name']}** — thanh tẩy ({cleared_text}) và hồi **{healed} HP** "
                f"(còn {player['hp']}/{player['max_hp']}).")

    if kind == "full_restore_small":
        status = se.ensure_status(player)
        cleared = se.clear_all_dots(status)
        healed = _heal_hp_percent(player, effect.get("heal_hp_percent", 0))
        new_sanity = _add_sanity(player, effect.get("heal_sanity", 0))
        cleared_text = ", ".join(f"{v} {k}" for k, v in cleared.items()) if cleared else "không có gì để thanh tẩy"
        return (f"Dùng **{item['name']}** — thanh tẩy ({cleared_text}), hồi **{healed} HP** "
                f"(còn {player['hp']}/{player['max_hp']}) và Tinh Thần -> **{new_sanity}**.")

    return f"Dùng **{item['name']}** — nhưng chẳng có gì xảy ra (hiệu ứng chưa được cấu hình đúng)."


def use_item(bot, user_id: int, item_key: str, player: dict | None) -> dict:
    """Dùng 1 Cổ Vật trong Kho Đồ. `player` LÀ dict combat state (`run.players[uid]`)
    nếu đang trong 1 DungeonRun, hoặc None nếu không (VD gọi lệnh ngoài trận).

    Trả về {"success": bool, "text": str}:
        - success=False, KHÔNG trừ item: không sở hữu đủ / item không tồn tại trong DB.
        - success=False, KHÔNG trừ item: item cần `player` (usable_outside_dungeon=False)
          nhưng gọi lúc không ở trong Dungeon.
        - success=True: đã trừ item VÀ áp hiệu ứng xong, "text" là log kết quả.
    """
    item = get_artifact(item_key)
    if item is None:
        return {"success": False, "text": f"❌ Không tìm thấy Cổ Vật `{item_key}` trong dữ liệu."}

    if get_item_count(bot, user_id, item_key) <= 0:
        return {"success": False, "text": f"❌ Bạn không có **{artifact_display_name(item_key)}** nào trong Kho Đồ."}

    if not item.get("usable_outside_dungeon", False) and player is None:
        return {
            "success": False,
            "text": f"❌ **{item['name']}** chỉ dùng được khi đang ở trong Dungeon (cần HP/Tinh Thần của Id để tác dụng).",
        }

    # Trừ item TRƯỚC khi áp hiệu ứng — mọi effect ở apply_artifact_effect() đều là hàm
    # thuần không thể "raise" giữa chừng (chỉ đọc/ghi dict), nên an toàn để trừ trước.
    remove_item(bot, user_id, item_key, 1)
    text = apply_artifact_effect(item, bot, user_id, player)
    return {"success": True, "text": text}
