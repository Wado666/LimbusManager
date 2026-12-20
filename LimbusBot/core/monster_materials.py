"""core/monster_materials.py

Logic THUẦN (KHÔNG import discord) cho Kho Nguyên Liệu Quái Vật — roll rơi khi hoàn
thành nhiệm vụ Hội Mạo Hiểm Giả (Vàng/Bạch Kim, xem core/guild_quests.py), HOẶC MỚI:
dọn sạch 1 tầng Tháp Zenith (core/babel_tower.py + cogs/babel_party.py) — và bán lấy
Goll tại Kho Vật Tư (🔑, khu Chức Năng & Quản Lý).

⚠️ CỐ Ý dùng LỆNH PREFIX THUẦN (`commands.command`, KHÔNG `hybrid_command`) ở
cogs/guild_hall.py cho tính năng này — bot đang gần/đã sát trần 100 slash command
toàn cục của Discord, nên tính năng phụ trợ/flavor này KHÔNG xứng đáng chiếm thêm
slash slot. Đúng tinh thần cogs/personal_skills.py (toàn bộ Đấu Ma Pháp: !atk/!move/...)
và cogs/guild_hall.py (!hmh_move/!hmh_vitri) đã áp dụng từ trước.

===================================================================
🆕 BẢN CẬP NHẬT NÀY — HỢP NHẤT KHO LƯU TRỮ vào chung `core/inventory.py`:
===================================================================
TRƯỚC ĐÂY module này tự quản lý 1 dict RIÊNG hẳn (`bot.guild_materials`) — TÁCH BIỆT
hoàn toàn với Cổ Vật Dungeon/món ăn uống/E.G.O Gift (đều dùng chung
`bot.player_inventory` qua `core/inventory.py`). Từ bản này, Nguyên Liệu Quái Vật
CŨNG chuyển vào `bot.player_inventory` (namespace `material:<key>`, xem
`core/inventory.py::MATERIAL_KEY_PREFIX`) — chỉ còn ĐÚNG 1 Kho Đồ duy nhất trong toàn
bộ bot, dễ bảo trì/backup hơn hẳn 2 dict rời rạc. TOÀN BỘ HÀM PUBLIC bên dưới GIỮ
NGUYÊN chữ ký (signature) y hệt bản cũ — `cogs/guild_hall.py::/nguyen_lieu`,
`/nguyen_lieu_ban` KHÔNG cần sửa gì cả, chỉ nơi LƯU đổi, không đổi CÁCH GỌI.

Nguyên Liệu VẪN xem/bán qua lệnh RIÊNG (`!nguyen_lieu`/`!nguyen_lieu_ban`) — KHÔNG
hiện trong `/inventory` (Cổ Vật) hay `/tui_do_an` (món ăn), đúng tinh thần "1 kho lưu
trữ chung, nhiều lệnh xem theo từng loại" mà 3 namespace kia (Cổ Vật/món ăn/E.G.O
Gift) đã áp dụng từ trước — xem `core/inventory.py::get_material_inventory()`.

🩹 MIGRATE DATA CŨ: `bot.guild_materials` (dict rời bản cũ) có thể VẪN còn dữ liệu thật
ở server nào đó đã chơi trước bản cập nhật này — `_migrate_legacy_materials()` bên
dưới TỰ ĐỘNG chuyển sạch dữ liệu cũ của 1 user_id sang kho mới NGAY LẦN ĐỌC/GHI ĐẦU
TIÊN sau khi cập nhật (idempotent, an toàn gọi lặp lại), KHÔNG cần Admin chạy lệnh gì
thủ công, KHÔNG mất bất kỳ số lượng nào đã có.

===================================================================
🗼 BABEL TOWER — roll_babel_material_drop() (MỚI):
===================================================================
Gọi từ `cogs/babel_party.py` mỗi khi 1 THÀNH VIÊN tổ đội dọn sạch xong 1 tầng Tháp
Zenith — ĐỘC LẬP theo TỪNG người (không phải 1 roll chung cho cả team, ai cũng có cơ
hội riêng) — xem `data/monster_materials.py::BABEL_TOWER_DROP_TABLE` để biết tỉ lệ/
pool theo từng Vùng + tầng thường/tầng Boss.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/guild_quests.py,
core/guild_supplies.py, core/inventory.py.
"""
import random

from core import inventory
from data.monster_materials import get_material, MATERIAL_DROP_TABLE, BABEL_TOWER_DROP_TABLE


def _migrate_legacy_materials(bot, user_id: int) -> None:
    """1-lần dọn dữ liệu CŨ (trước bản hợp nhất Kho Đồ) — nếu `user_id` còn entry
    trong `bot.guild_materials` (dict rời, phiên bản cũ), chuyển hết sang
    `bot.player_inventory` (namespace `material:`, core/inventory.py) rồi xoá sạch
    entry cũ, để mọi lần đọc sau chỉ còn ĐÚNG 1 nguồn sự thật DUY NHẤT. An toàn gọi
    lặp lại (idempotent) — user không còn entry cũ (hoặc chưa từng có, đa số trường
    hợp) thì no-op ngay, gần như không tốn chi phí."""
    legacy = getattr(bot, "guild_materials", None)
    if not legacy or user_id not in legacy:
        return
    old_wallet = legacy.pop(user_id)
    for material_key, count in old_wallet.items():
        if count > 0:
            inventory.add_item(bot, user_id, inventory.material_item_key(material_key), count)


def get_materials(bot, user_id: int) -> dict:
    """Bản sao dict {material_key: số_lượng} — KHÔNG bao gồm key số lượng 0 (add/remove
    tự dọn key về 0 khi hết)."""
    _migrate_legacy_materials(bot, user_id)
    return inventory.get_material_inventory(bot, user_id)


def get_material_count(bot, user_id: int, material_key: str) -> int:
    _migrate_legacy_materials(bot, user_id)
    return inventory.get_item_count(bot, user_id, inventory.material_item_key(material_key))


def add_material(bot, user_id: int, material_key: str, count: int = 1) -> int:
    """Cộng `count` nguyên liệu, trả về số lượng MỚI."""
    _migrate_legacy_materials(bot, user_id)
    return inventory.add_item(bot, user_id, inventory.material_item_key(material_key), count)


def remove_material(bot, user_id: int, material_key: str, count: int = 1) -> bool:
    """Trừ `count` NẾU đủ — trả về False (không trừ gì) nếu không đủ. Tự xoá key khỏi
    Kho Đồ chung khi về 0, giữ danh sách gọn."""
    _migrate_legacy_materials(bot, user_id)
    return inventory.remove_item(bot, user_id, inventory.material_item_key(material_key), count)


def roll_material_drop(tier: str) -> tuple[str, int] | None:
    """Roll 1 lần rơi nguyên liệu theo `tier` nhiệm vụ VỪA hoàn thành THÀNH CÔNG (xem
    core/guild_quests.py::complete_quest(), CHỈ gọi khi success=True) — trả về None
    nếu tier không có bảng rơi (Đồng/Bạc) HOẶC không trúng tỉ lệ rơi lần này.

    Trả về (material_key, count) nếu trúng."""
    table = MATERIAL_DROP_TABLE.get(tier)
    if table is None:
        return None
    if random.random() >= table["drop_chance"]:
        return None
    material_key = random.choice(table["pool"])
    count = random.randint(table["count_min"], table["count_max"])
    return material_key, count


def roll_babel_material_drop(region_key: str, is_boss_floor: bool) -> tuple[str, int] | None:
    """Roll 1 lần rơi nguyên liệu khi 1 THÀNH VIÊN tổ đội (gọi riêng cho từng người,
    KHÔNG phải 1 lần chung cho cả team) VỪA dọn sạch xong 1 tầng Tháp Zenith —
    `region_key` là key Vùng thật (data/babel_floors.py::BABEL_REGIONS, VD
    "outer_rim"/"ancient_ruins"/"demon_realm"), `is_boss_floor` True nếu tầng vừa dọn
    là mid-boss/Boss Giữ Tầng/Boss Vùng/Boss Cuối (xem core/babel_tower.py::
    is_mid_boss_floor()/is_floor_guardian_floor()/is_region_boss_floor()/
    is_final_boss_floor() — nơi gọi tự OR cả 4 hàm đó lại thành 1 bool).

    Trả về None nếu `region_key` lạ (không nên xảy ra với data hợp lệ) hoặc không
    trúng tỉ lệ rơi lần này — (material_key, count) nếu trúng, xem
    data/monster_materials.py::BABEL_TOWER_DROP_TABLE để biết tỉ lệ/pool cụ thể."""
    region_table = BABEL_TOWER_DROP_TABLE.get(region_key)
    if region_table is None:
        return None
    table = region_table["boss" if is_boss_floor else "normal"]
    if random.random() >= table["drop_chance"]:
        return None
    material_key = random.choice(table["pool"])
    count = random.randint(table["count_min"], table["count_max"])
    return material_key, count


def sell_material(bot, user_id: int, material_key: str, count: int) -> dict:
    """Bán `count` nguyên liệu lấy Goll — trả về:
        {"ok": False, "reason": "invalid_material"}
        {"ok": False, "reason": "invalid_count"} — count <= 0.
        {"ok": False, "reason": "insufficient", "have": int}
        {"ok": True, "material": dict, "material_key": str, "count": int, "total_price": int}
    KHÔNG tự cộng Goll — nơi gọi (Cog) tự gọi core/goll.py::add_goll(), giữ đúng ranh
    giới 1 module = 1 trách nhiệm (giống core/guild_supplies.py không tự đụng ví trong
    hàm bán, mà để Cog gọi add_goll() riêng — ở đây NGƯỢC hướng dòng tiền nhưng cùng
    nguyên tắc: module chỉ tính TOÁN, Cog mới THỰC THI thay đổi ví)."""
    if count <= 0:
        return {"ok": False, "reason": "invalid_count"}
    material = get_material(material_key)
    if material is None:
        return {"ok": False, "reason": "invalid_material"}
    have = get_material_count(bot, user_id, material_key)
    if have < count:
        return {"ok": False, "reason": "insufficient", "have": have}

    remove_material(bot, user_id, material_key, count)
    total_price = material["sell_price"] * count
    return {
        "ok": True,
        "material": material,
        "material_key": material_key,
        "count": count,
        "total_price": total_price,
    }