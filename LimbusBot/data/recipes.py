"""data/recipes.py

Database "Công Thức Nấu Ăn" — biến Nguyên Liệu Quái Vật (data/monster_materials.py, kho
`material:<key>`) thành MÓN ĂN tự nấu, cất vào Túi Đồ dưới namespace quán ẢO
COOKING_SHOP_KEY (`food:che_bien:<recipe_key>`) — nhờ vậy `/dung`, `/dut`, `/tui_do_an`
(cogs/tavern.py) dùng CHUNG được như món quán thật, chỉ cần data/shops.py::get_item()
nhận ra shop_key này (xem đó).

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config). core/cooking.py lo logic.

===================================================================
🍲 ĐỔI LẠI RỦI RO — NHIỄM MA LỰC (Bệnh Ma Thạch, data/injury_status.py):
===================================================================
Nguyên liệu quái vật càng đậm ma lực (mana_concentration trong data/monster_materials.py)
thì món nấu ra càng dễ NHIỄM (xem cook_taint_chance()). Món nhiễm nhìn KHÔNG khác món
sạch — người ăn chỉ biết qua cảm giác "vị ma lực nồng bất thường". Đổi lại, món từ
nguyên liệu đậm ma lực hồi Mana đáng kể (`mana_restore_percent`).

Cấu trúc 1 công thức:
    {
        "name": str, "description": str,
        "ingredients": {material_key: số_lượng, ...},
        "yield": int            — số phần ăn ra cho MỖI lần nấu.
        "type": "food"|"drink"|"combo", "hunger": float, "thirst": float,
        "mana_restore_percent": float  — % TRẦN Mana hồi mỗi phần ăn (0 = không hồi).
    }
"""
from data.monster_materials import get_mana_concentration

COOKING_SHOP_KEY = "che_bien"
COOKING_SHOP_DISPLAY = "🍲 Món Tự Nấu"

RECIPES: dict[str, dict] = {
    "thit_nuong_mong_vuot": {
        "name": "🍖 Thịt Nướng Kiểu Thợ Săn",
        "description": "Móng vuốt quái nhỏ nướng trên than — dai, mặn, no lâu. Gần như không có ma lực.",
        "ingredients": {"mong_vuot_sac_ben": 2},
        "yield": 1, "type": "food", "hunger": 30, "thirst": 0,
        "mana_restore_percent": 0.0,
    },
    "canh_ham_loi_ma_thach": {
        "name": "🍲 Canh Hầm Lõi Ma Thạch",
        "description": "Lõi ma thạch vỡ hầm với móng vuốt — nước canh ánh xanh nhạt, ấm bụng và hơi tê đầu lưỡi.",
        "ingredients": {"loi_ma_thach_vo": 1, "mong_vuot_sac_ben": 1},
        "yield": 2, "type": "combo", "hunger": 30, "thirst": 25,
        "mana_restore_percent": 0.10,
    },
    "tra_vay_quai": {
        "name": "🍵 Trà Vảy Quái",
        "description": "Vảy quái không rõ nguồn gốc ngâm nước sôi — thanh mát, nhưng ai cũng dặn đừng uống nhiều.",
        "ingredients": {"vay_quai_khong_ro_nguon_goc": 1},
        "yield": 2, "type": "drink", "hunger": 10, "thirst": 40,
        "mana_restore_percent": 0.15,
    },
    "com_chien_vay_quai": {
        "name": "🍛 Cơm Chiên Vảy Quái",
        "description": "Vảy quái băm nhỏ chiên cùng móng vuốt — thơm nức, no bụng, ma lực khá đậm.",
        "ingredients": {"vay_quai_khong_ro_nguon_goc": 1, "mong_vuot_sac_ben": 1},
        "yield": 2, "type": "food", "hunger": 50, "thirst": 10,
        "mana_restore_percent": 0.12,
    },
    "com_tinh_the_hu_vo": {
        "name": "✨ Cơm Tinh Thể Hư Vô",
        "description": "Món đại bổ của giới thợ săn liều mạng — hồi Mana cực mạnh, và cực dễ nhiễm ma lực.",
        "ingredients": {"tinh_the_hu_vo": 1, "loi_ma_thach_vo": 1},
        "yield": 2, "type": "combo", "hunger": 60, "thirst": 40,
        "mana_restore_percent": 0.35,
    },
}

RECIPE_KEYS: list[str] = list(RECIPES.keys())

# ---------------------------------------------------------------
# ⚗️ NHIỄM MA LỰC — mọi hằng số cân bằng ở đây, chỉnh trực tiếp nếu thấy khắt/dễ.
# ---------------------------------------------------------------
TAINT_METER_MAX = 100.0            # đầy thanh -> phát Bệnh Ma Thạch.
TAINT_DECAY_PER_HOUR = 1.5         # thanh tích tụ tự tan dần theo giờ THẬT.
TAINT_MAX_OFFLINE_HOURS = 48.0

# Món NẤU: nhiễm ngay lúc nấu, chance mỗi phần = COOK_TAINT_BASE + nồng độ * PER_CONC.
COOK_TAINT_BASE = 0.03
COOK_TAINT_PER_CONC = 0.60
COOK_TAINT_MAX = 0.90
TAINTED_DISH_GAIN = 45.0           # điểm tích tụ mỗi phần ăn NHIỄM (trước hệ số thể trạng).

# Món QUÁN: tỉ lệ nhiễm CỐ ĐỊNH mỗi phần — ăn ngoài nhiều sẽ tích tụ dần.
SHOP_FOOD_TAINT_CHANCE = 0.12
SHOP_FOOD_TAINT_GAIN = 15.0

# ---------------------------------------------------------------
# 🦠 Ủ BỆNH — thanh tích tụ đầy KHÔNG phát bệnh ngay: nhiễm rồi phải qua thời gian ủ bệnh
# mới phát (theo Mushoku Tensei: Roxy phát bệnh sau ~2 tuần, tử vong sau 24 ngày kể từ lúc
# tiếp xúc mầm bệnh). Tính bằng NGÀY SERVER (core/game_time.py::TIME_SCALE, 1 ngày thật =
# 4.5 ngày server) — 14 ngày server ≈ 3.1 ngày thật.
# Cảnh báo trong lúc ủ bệnh = 2 state "taint_warn"/"taint_critical" (data/vitals_warnings.py).
# ---------------------------------------------------------------
INCUBATION_SERVER_DAYS = 14.0
INCUBATION_SILENT_UNTIL = 0.25     # 0-25% thời gian ủ: CHƯA có dấu hiệu gì (~3.5 ngày server).
INCUBATION_LATE_FROM = 0.70        # từ 70%: dấu hiệu rõ rệt hơn ("taint_critical").
INCUBATION_TAINT_LEVEL = 35.0      # mức thanh tích tụ còn lại ngay sau khi nhiễm (như trước đây).

# Hệ số thể trạng NHÂN vào điểm tích tụ — mang thai cao nhất, sau đó người đang bệnh/
# bị thương/yếu, cuối cùng là người khoẻ mạnh.
VULN_PREGNANT = 3.0
VULN_ILL = 1.75
VULN_HEALTHY = 1.0
ILL_HP_RATIO = 0.5                 # HP <= 50% trần cũng tính là "đang yếu".

# Chuột phá kho: giữ Nguyên Liệu lâu ngày -> chuột kéo tới làm nhiễm món ăn đang cất.
RAT_BASE_PER_HOUR = 0.02
RAT_PER_MATERIAL = 0.004
RAT_MATERIAL_CAP = 30
RAT_MAX_HOURS = 72


def get_recipe(recipe_key: str) -> dict | None:
    return RECIPES.get(recipe_key)


def mixture_concentration(ingredients: dict[str, int]) -> float:
    """Nồng độ ma lực TRUNG BÌNH (có trọng số theo số lượng) của 1 công thức, 0.0-1.0."""
    total = sum(ingredients.values())
    if total <= 0:
        return 0.0
    return sum(get_mana_concentration(k) * n for k, n in ingredients.items()) / total


def cook_taint_chance(concentration: float) -> float:
    return min(COOK_TAINT_MAX, COOK_TAINT_BASE + max(0.0, concentration) * COOK_TAINT_PER_CONC)


def dish_as_shop_item(recipe_key: str) -> dict | None:
    """Hình dạng y hệt 1 item của data/shops.py — để /dung, /dut, /tui_do_an dùng chung."""
    recipe = RECIPES.get(recipe_key)
    if recipe is None:
        return None
    return {
        "name": recipe["name"], "type": recipe["type"],
        "hunger": recipe["hunger"], "thirst": recipe["thirst"],
        "alcohol": False, "category": COOKING_SHOP_DISPLAY,
        "mana_restore_percent": recipe.get("mana_restore_percent", 0.0),
    }
