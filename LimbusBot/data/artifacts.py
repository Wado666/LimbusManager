"""data/artifacts.py

Database "Cổ Vật" (Artifacts) nhặt được từ các Room Sự Kiện trong Dungeon
(core/dungeon_rooms.py) — KHÁC HẲN với E.G.O Gift thật (data/dungeon_gifts_db.py +
core/dungeon_gift_engine.py, buff CẢ ĐỘI, chỉ rơi từ 2 Sự Kiện "phần thưởng lớn").

⚠️ TỪ BẢN CẬP NHẬT NÀY: mỗi Cổ Vật giờ có `effect` THẬT (trước đây chỉ là 1 chuỗi
text hiển thị, không lưu/không dùng được gì — xem lịch sử conversation). Vì đây là
đồ CŨ KỸ nhặt được ("Đồng Xu Rỉ Sét", "Hộp Enkephalin Cũ"...), hiệu ứng CỐ Ý để NHỎ,
không cạnh tranh với E.G.O Gift thật hay phần thưởng Vượt Tầng/Boss.

Tier càng cao (common -> rare -> legendary) hiệu ứng càng mạnh hơn 1 chút, nhưng
LUÔN thấp hơn hẳn E.G.O Gift thật — đúng tinh thần "chỉ là tàn dư/đồ cũ", không phải
phần thưởng chính của Dungeon.

Cấu trúc 1 Cổ Vật:
    {
        "name": str            — tên hiển thị kèm emoji (dùng trong log Room + /inventory).
        "tier": str            — "common" | "rare" | "legendary" (dùng để lọc theo DUNGEON_ARTIFACTS_BY_TIER).
        "description": str     — mô tả ngắn, hiện ở /inventory và lúc dùng /use_item.
        "usable_outside_dungeon": bool — True nếu dùng được ngoài trận (VD đổi tiền);
                                   False thì /use_item CHỈ dùng được khi đang ở trong 1
                                   DungeonRun (cần HP/Sanity/status của Id để áp hiệu ứng).
        "effect": dict         — xem core/inventory.py::apply_artifact_effect() để biết
                                   từng "type" xử lý ra sao.
    }

Item key (VD "rusty_coin") là ID CỐ ĐỊNH dùng để lưu trong bot.player_inventory
(core/inventory.py) — KHÔNG đổi tên key sau khi đã phát hành, vì inventory người chơi
đã lưu trong save_state.json trỏ thẳng theo key này (đổi key = mất/lệch item cũ).
Muốn đổi TÊN HIỂN THỊ thì sửa "name", key vẫn giữ nguyên.
"""

DUNGEON_ARTIFACTS: dict[str, dict] = {
    # =================================================================
    # COMMON — rơi từ "Hầm Trú Ẩn Của Người Sống Sót" (Lục Soát)
    # =================================================================
    "old_enkephalin_box": {
        "name": "📦 Hộp Enkephalin Cũ",
        "tier": "common",
        "description": "Hộp đựng Enkephalin đã cạn gần hết, chỉ còn đủ để trấn an tinh thần đôi chút.",
        "usable_outside_dungeon": False,
        "effect": {"type": "heal_sanity", "value": 10},
    },
    "rusty_coin": {
        "name": "🪙 Đồng Xu Rỉ Sét",
        "tier": "common",
        "description": "Đồng Lunacy cũ, gỉ sét gần hết nhưng vẫn đổi lấy được chút ít.",
        "usable_outside_dungeon": True,
        "effect": {"type": "currency", "currency": "idea", "value": 150},
    },
    "lcb_bandage": {
        "name": "🩹 Băng Cứu Thương LCB",
        "tier": "common",
        "description": "Băng gạc cũ của L Corp, hiệu quả đã giảm nhiều nhưng vẫn cầm máu tạm được.",
        "usable_outside_dungeon": False,
        "effect": {"type": "heal_hp_percent", "value": 0.08},
    },

    # =================================================================
    # RARE — rơi từ "Quý Cô Maria của Tháp Đồng Hồ Astra" (đổi 20% HP)
    # =================================================================
    "faded_gossypium": {
        "name": "🩸 Tàn Dư E.G.O: Bloodred Gossypium (Đã Suy Yếu)",
        "tier": "rare",
        "description": "Mảnh vải thấm máu đã khô cứng, chỉ còn sót lại chút năng lực xoa dịu vết thương.",
        "usable_outside_dungeon": False,
        "effect": {"type": "cleanse_and_heal", "heal_hp_percent": 0.15},
    },
    "faded_melty_eyeball": {
        "name": "🎭 Tàn Dư E.G.O: Melty Eyeball (Đã Suy Yếu)",
        "tier": "rare",
        "description": "Con mắt thuỷ tinh đã đục màu, thi thoảng vẫn loé lên chút Sức Mạnh cũ.",
        "usable_outside_dungeon": False,
        "effect": {"type": "gain_power", "value": 2},
    },

    # =================================================================
    # LEGENDARY — rơi từ "Rương Khoá Kép" (chỉ khi KHÔNG cấp được E.G.O Gift thật)
    # =================================================================
    "wilted_golden_bough": {
        "name": "✨ Golden Bough Đã Héo (Cành Vàng Cũ)",
        "tier": "legendary",
        "description": "Cành cây từng vàng óng nay đã héo úa, nhưng vẫn còn giữ lại chút phép màu cuối cùng.",
        "usable_outside_dungeon": False,
        "effect": {"type": "full_restore_small", "heal_hp_percent": 0.55, "heal_sanity": 45},
    },
    "cooled_ardor_blossom": {
        "name": "🔥 Tàn Dư E.G.O: Ardor Blossom Star (Đã Nguội)",
        "tier": "legendary",
        "description": "Từng là ngọn lửa rực rỡ, giờ chỉ còn than nguội — vẫn đủ hun đúc thêm chút Sức Mạnh.",
        "usable_outside_dungeon": False,
        "effect": {"type": "gain_power", "value": 3},
    },
}

# Gom theo tier để _pick_artifact() (core/dungeon_rooms.py) roll ngẫu nhiên trong đúng
# nhóm — tính ĐỘNG từ DUNGEON_ARTIFACTS ở trên (thêm/bớt item chỉ cần sửa dict trên,
# KHÔNG cần sửa gì ở đây).
DUNGEON_ARTIFACTS_BY_TIER: dict[str, list[str]] = {
    "common": [k for k, v in DUNGEON_ARTIFACTS.items() if v["tier"] == "common"],
    "rare": [k for k, v in DUNGEON_ARTIFACTS.items() if v["tier"] == "rare"],
    "legendary": [k for k, v in DUNGEON_ARTIFACTS.items() if v["tier"] == "legendary"],
}


def get_artifact(item_key: str) -> dict | None:
    """Trả về data 1 Cổ Vật theo key, None nếu key lạ/không tồn tại (VD item cũ đã bị
    xoá khỏi DUNGEON_ARTIFACTS sau 1 bản cập nhật — inventory người chơi vẫn còn key cũ
    trong save_state.json)."""
    return DUNGEON_ARTIFACTS.get(item_key)


def artifact_display_name(item_key: str) -> str:
    """Tên hiển thị an toàn — trả về chính `item_key` (kèm dấu ❓) nếu key lạ, thay vì
    raise lỗi khi build embed /inventory cho item đã bị xoá khỏi DB."""
    item = get_artifact(item_key)
    return item["name"] if item is not None else f"❓ {item_key} (Cổ Vật đã ngừng hỗ trợ)"