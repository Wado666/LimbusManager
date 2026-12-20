"""core/npc_permissions.py

Định nghĩa QUYỀN HẠN HÀNH ĐỘNG THẬT của TỪNG NPC (data/guild_npcs.py::NPCS) lên state
hệ thống — tặng/bán tiền/Goll/Mảnh Vỡ/vật phẩm/nguyên liệu, chữa Thương Tổn, nhận/nộp
nhiệm vụ Hội... — dựa theo ĐÚNG chức danh (`title`) của họ: Tiếp Tân khác Thủ Kho khác
Thương Nhân, KHÔNG NPC nào tự nhiên có quyền của NPC khác.

Module PURE DATA + vài hàm đọc thuần (giống data/guild_npcs.py) — KHÔNG import
discord/bot, KHÔNG sửa state gì cả. Đây CHỈ là "bảng phân quyền" tĩnh; nơi THẬT SỰ
kiểm tra + áp dụng lên `bot` là core/npc_actions.py.

===================================================================
TRIẾT LÝ — Y HỆT cách BEATS xử lý field "tag" (xem data/guild_npcs.py +
core/npc_engine.py::try_complete_beat()): AI (core/npc_ai.py) CHỈ được nhồi vào
system prompt đúng danh sách quyền NPC hiện có, và có thể trả thêm field "action" nếu
THẤY hợp lý qua hội thoại tự nhiên — nhưng AI KHÔNG BAO GIỜ là bên quyết định cuối
cùng. core/npc_actions.py mới là "engine" thật sự kiểm tra lại: đúng loại hành động
NPC này được cấp phép? tham số (item/số lượng/tiền) có nằm trong giới hạn? có đang bị
cooldown? Nếu AI "lỡ" đề xuất 1 hành động NPC không có quyền (dù người chơi năn nỉ/cố
lừa qua prompt injection), core/npc_actions.py ÂM THẦM từ chối — KHÔNG sửa state gì.
===================================================================

⚠️ AN TOÀN "OPT-IN": 1 npc_key CHƯA được khai báo trong NPC_PERMISSION_OVERRIDES bên
dưới coi như KHÔNG có quyền hành động nào cả (DEFAULT_PERMISSIONS rỗng) — 1 NPC hành
chính thuần tuý (VD Trưởng Phòng Cấp Phép) hoàn toàn có thể không cần quyền gì thêm
ngoài vai trò dẫn chuyện/cấp phép qua BEATS đã có sẵn, và điều đó là ĐÚNG, không phải
thiếu sót.

✏️ = chỗ BẠN nên chỉnh lại cho khớp game thật của bạn (tên item, số lượng, giá, cooldown)
— theo ĐÚNG quy ước ✏️ đã dùng trong data/guild_npcs.py.
"""
from __future__ import annotations

# ---------------------------------------------------------------
# Mọi loại hành động NPC CÓ THỂ được cấp quyền — dùng làm khoá trong
# NPC_PERMISSION_OVERRIDES, và core/npc_ai.py + core/npc_actions.py đều validate field
# "action"."type" AI trả về phải nằm trong danh sách này (typo/loại lạ -> bị từ chối).
#
# Thêm loại MỚI khi cần (VD "reduce_hunger" một khi bạn xác nhận đúng cấu trúc
# bot.player_hunger_thirst — hiện tại module KHÔNG đoán mò cấu trúc mà chưa thấy code
# thật, tránh sửa sai field): nhớ viết thêm handler tương ứng trong core/npc_actions.py.
# ---------------------------------------------------------------
ACTION_TYPES: tuple[str, ...] = (
    "give_currency",    # Tặng Ví tiền — params: {"amount": int}
    "give_goll",        # Tặng Goll — params: {"amount": int}
    "give_shards",      # Tặng Mảnh Vỡ (Shards) — params: {"amount": int}
    "give_item",        # Tặng vật phẩm vào Kho Đồ — params: {"item": str, "qty": int}
    "heal_injury",      # Gỡ hết Thương Tổn (DOT) đang mang — params: {} (không cần tham số)
    "accept_quest",     # 🆕 Nhận 1 nhiệm vụ MỚI từ Bảng Nhiệm Vụ — params: {"quest_key": str}
    "submit_quest",     # 🆕 Nộp nhiệm vụ ĐANG GIỮ (roll thành/bại + tính thưởng) — params: {} (không cần)
    "abandon_quest",    # 🆕 Huỷ ngang nhiệm vụ ĐANG GIỮ (không phạt, không tốn lượt/ngày) — params: {} (không cần)
    "sell_material",    # 🆕 Bán Nguyên Liệu Quái Vật lấy Goll (Kho Vật Tư) — params: {"material_key": str, "count": int}
    "sell_item",        # 🆕 Bán đồ CÓ GIÁ cố định lấy Goll — params: {"item": str, "qty": int}
    "buy_supply",       # 🆕 Bán (NPC bán ra = người chơi MUA) vật tư trong data/guild_supplies.py
                        #    qua đúng core/guild_supplies.py::buy_supply() — params: {"item_key": str, "qty": int}
)

_ACTION_LABELS: dict[str, str] = {
    "give_currency": "Tặng Ví tiền",
    "give_goll": "Tặng Goll",
    "give_shards": "Tặng Mảnh Vỡ",
    "give_item": "Tặng vật phẩm",
    "heal_injury": "Chữa/gỡ Thương Tổn",
    "accept_quest": "Nhận nhiệm vụ Hội",
    "submit_quest": "Nộp nhiệm vụ Hội",
    "abandon_quest": "Huỷ nhiệm vụ Hội",
    "sell_material": "Bán Nguyên Liệu (Kho Vật Tư)",
    "sell_item": "Bán đồ (thu tiền)",
    "buy_supply": "Bán vật tư Kho Vật Tư (người chơi mua)",
}

# Quyền MẶC ĐỊNH cho MỌI npc_key CHƯA khai báo riêng bên dưới — RỖNG (opt-in), an toàn
# theo hướng 1 NPC mới thêm vào data/guild_npcs.py sẽ KHÔNG vô tình thừa kế quyền tặng/
# bán/nhiệm vụ nào cả cho tới khi bạn tự thêm dòng tương ứng.
DEFAULT_PERMISSIONS: dict = {}

# ===================================================================
# 🆕 QUYỀN HẠN THEO TỪNG NPC THẬT trong data/guild_npcs.py — gắn đúng chức danh:
#   - selene (Tiếp Tân Hội)              -> hành chính, CỘNG THÊM giúp người chơi
#                                            nhận/nộp nhiệm vụ ngay tại Đại Sảnh (đúng
#                                            vai trò tiếp tân — đăng ký/hạng vẫn xử lý
#                                            qua BEATS + guild_rank riêng như cũ).
#   - torren (Trưởng Phòng Cấp Phép)     -> cấp phép qua BEATS + 🆕 đóng dấu phiếu mua/bán
#                                            Kho Vật Tư (mua vật tư, bán Nguyên Liệu Quái
#                                            Vật) — dùng đúng handler với Mira.
#   - kaela (Huấn Luyện Viên Sân Tập)    -> chữa/gỡ Thương Tổn sau buổi tập (đúng vai trò
#                                            huấn luyện thể lực).
#   - mira (Thẩm Định Viên & Thương Nhân)-> giao dịch thật: tặng/đổi tiền, Mảnh Vỡ, vật
#                                            phẩm (thẩm định) + phụ trách LUÔN Kho Vật Tư
#                                            (bán Nguyên Liệu Quái Vật lấy Goll — đúng
#                                            vai trò buôn bán/thẩm định gộp chung).
#   - bram (Chủ Quán Rượu)                -> ngoài tặng đồ ăn/thức uống cho khách quen,
#                                            giờ CÓ THÊM quyền bán đúng menu cố định lấy
#                                            Goll (quán rượu bán đồ ăn/uống là chuyện
#                                            đương nhiên), KHÔNG đụng tới Mảnh Vỡ/nguyên
#                                            liệu (không phải việc của quán).
#
# Muốn THÊM/BỚT quyền cho 1 NPC: sửa TRỰC TIẾP dict bên dưới, KHÔNG cần lệnh riêng —
# restart bot là áp dụng ngay (giống cách data/guild_npcs.py::NPCS hoạt động).
# ===================================================================
NPC_PERMISSION_OVERRIDES: dict[str, dict] = {
    "selene": {
        "accept_quest": {
            # cooldown_hours=0: KHÔNG cần cooldown riêng ở lớp này — core/guild_quests.py
            # ::accept_quest() TỰ chặn "already_active"/"daily_limit_reached" rồi, thêm
            # cooldown ở đây chỉ khoá oan người chơi muốn nhận nhiệm vụ MỚI ngay sau khi
            # vừa huỷ/nộp xong 1 nhiệm vụ khác.
            "cooldown_hours": 0,
        },
        "submit_quest": {
            # tương tự — core/guild_quests.py::complete_quest() TỰ chặn
            # "no_active"/"not_ready"/daily_limit rồi, không cần thêm lớp cooldown nào nữa.
            "cooldown_hours": 0,
        },
        "abandon_quest": {
            # 🆕 abandon_quest() không phạt gì, không tốn lượt daily_limit -> không cần cooldown.
            "cooldown_hours": 0,
        },
    },
    "kaela": {
        "heal_injury": {
            "cooldown_hours": 24,  # ✏️ chỉnh nếu 1 ngày là quá dày/quá thưa với nhịp game của bạn.
        },
    },
    "mira": {
        "give_currency": {
            "max_amount": 30,       # ✏️ số tiền tối đa Mira được tự ý tặng / lần (VD trả tiền thẩm định lỗi/mua lại đồ).
            "cooldown_hours": 24,
        },
        "give_shards": {
            "max_amount": 3,        # ✏️ Mảnh Vỡ tối đa / lần (thẩm định ra vật phẩm hiếm, quy đổi thành Mảnh Vỡ).
            "cooldown_hours": 24,
        },
        "give_item": {
            # Tên item Mira tự ý tặng khi thẩm định ra mẫu vật nhỏ/lẻ — đây là item TỰ
            # DO (lưu qua namespace "npc_item:" của core/inventory.py, KHÔNG tra cứu qua
            # catalog nào khác), nên chạy được ngay dù chưa chắc trùng tên với item
            # "chính thức" nào trong data/shops.py hay data/recipes.py của bạn.
            "items": {
                "Mẫu Khoáng Vụn": 2,
                "Bột Thử Kim Loại": 1,
            },
            "cooldown_hours": 24,
        },
        "sell_material": {
            # 🆕 Mira phụ trách Kho Vật Tư — bán Nguyên Liệu Quái Vật lấy Goll ngay qua
            # chat, dùng đúng giá trong data/monster_materials.py (KHÔNG tự đặt giá ở
            # đây). max_count là trần SỐ LƯỢNG/lần bán qua chat (không phải trần Goll) —
            # ✏️ chỉnh nếu muốn cho phép bán nhiều/ít hơn mỗi lượt.
            "max_count": 20,
            "cooldown_hours": 0,  # giao dịch công bằng theo giá thật, không phải quà free — không cần cooldown.
        },
        "buy_supply": {
            # 🆕 Mira cũng phụ trách CHIỀU NGƯỢC LẠI của Kho Vật Tư — bán ra (= người
            # chơi mua) BẤT KỲ vật tư nào trong data/guild_supplies.py::GUILD_SUPPLIES
            # ngay qua chat, KHÔNG cần whitelist "items" riêng như give_item/sell_item
            # (khác 2 quyền đó ở chỗ đây là TOÀN BỘ catalog THẬT có sẵn, không phải
            # item tự do bịa ra — core/guild_supplies.py::buy_supply() đã tự validate
            # item_key qua get_supply(), item lạ/typo tự động bị từ chối ở tầng đó).
            # max_qty là trần SỐ LƯỢNG/lần mua qua chat (không phải trần Goll) — ✏️
            # chỉnh nếu muốn cho phép mua nhiều/ít hơn mỗi lượt (kể cả vật tư ĐẮT như
            # "babel_restore_floor_50"/"babel_restore_floor_100" vẫn đi qua chung rule
            # này, không có giới hạn riêng theo giá).
            "max_qty": 10,
            "cooldown_hours": 0,  # giao dịch thật theo giá thật, không phải quà free — không cần cooldown.
        },
    },
    "bram": {
        "give_item": {
            # Đồ ăn/thức uống Bram tự ý MỜI (miễn phí, cử chỉ khách quen) — cùng quy ước
            # "item tự do" như trên, KHÔNG liên quan gì tới "sell_item" bên dưới (2 quyền
            # tách biệt: 1 cái là quà, 1 cái là bán).
            "items": {
                "Bánh Mì Nướng": 2,
                "Rượu Nhẹ Quán Bram": 1,
            },
            "cooldown_hours": 24,
        },
        "sell_item": {
            # 🆕 Menu BÁN thật của quán — mỗi tên item map sang {"price": giá/1 đơn vị
            # (Goll), "max_qty": số lượng tối đa/lần bán}. ✏️ chỉnh giá/số lượng theo
            # đúng kinh tế game của bạn.
            "items": {
                "Bánh Mì Nướng": {"price": 5, "max_qty": 5},
                "Rượu Nhẹ Quán Bram": {"price": 8, "max_qty": 3},
            },
            "cooldown_hours": 0,  # bán hàng thật thì không cần giới hạn giờ, chỉ giới hạn qty/lần qua max_qty.
        },
    },
    "torren": {
        # 🆕 Torren đóng dấu phiếu mua/bán Kho Vật Tư — cùng handler, cùng giá thật với
        # Mira (core/guild_supplies.py::buy_supply, core/monster_materials.py::
        # sell_material), KHÔNG tự đặt giá.
        "buy_supply": {
            "max_qty": 10,          # ✏️ trần số lượng / lần mua qua chat.
            "cooldown_hours": 0,
        },
        "sell_material": {
            "max_count": 200,       # ✏️ trần số lượng / lần bán (Mira đang để 20).
            "cooldown_hours": 0,
        },
    },
}


def permissions_for(npc_key: str) -> dict:
    """Trả về dict quyền hạn (action_type -> rule) của ĐÚNG npc_key này — {} nếu NPC
    chưa được cấp quyền gì (KHÔNG BAO GIỜ raise, an toàn gọi thẳng)."""
    return NPC_PERMISSION_OVERRIDES.get(npc_key, DEFAULT_PERMISSIONS)


def describe_permissions_for_prompt(npc_key: str) -> str | None:
    """Trả về đoạn text NGẮN mô tả quyền hạn NPC này đang có — dùng nhồi vào system
    prompt (core/npc_ai.py). None nếu NPC KHÔNG có quyền nào (ĐA SỐ NPC hành chính) —
    lúc đó core/npc_ai.py sẽ KHÔNG nhắc gì tới field "action" trong prompt cho gọn,
    AI luôn để "action": null."""
    perms = permissions_for(npc_key)
    if not perms:
        return None
    lines: list[str] = []
    for action_type, rule in perms.items():
        label = _ACTION_LABELS.get(action_type, action_type)
        # Gắn khoá THẬT vào prompt — nếu chỉ có nhãn tiếng Việt, model sẽ chép nhãn đó
        # vào field "type" (-> unknown_type ở core/npc_actions.py).
        label = f'{label} [type: "{action_type}"]'
        cooldown = rule.get("cooldown_hours")
        cooldown_note = f" (cách nhau ít nhất {cooldown} giờ / người chơi)" if cooldown else ""
        if action_type in ("give_currency", "give_goll", "give_shards"):
            lines.append(f"- {label}: TỐI ĐA {rule.get('max_amount', 0)} / lần{cooldown_note}.")
        elif action_type == "give_item":
            item_list = ", ".join(f"{name} (tối đa {qty})" for name, qty in rule.get("items", {}).items())
            lines.append(f"- {label}: CHỈ trong danh sách sau, không được tự bịa item khác — {item_list}{cooldown_note}.")
        elif action_type == "heal_injury":
            lines.append(f"- {label}{cooldown_note}.")
        elif action_type == "accept_quest":
            lines.append(
                f"- {label}: CHỈ khi người chơi nói rõ muốn NHẬN 1 nhiệm vụ cụ thể đang "
                f"có trên Bảng, trả về params {{\"quest_key\": \"<đúng quest_key thật, "
                f"KHÔNG tự bịa>\"}}.{cooldown_note}"
            )
        elif action_type == "submit_quest":
            lines.append(
                f"- {label}: khi người chơi muốn NỘP nhiệm vụ đang giữ, params rỗng "
                f"{{}}.{cooldown_note}"
            )
        elif action_type == "abandon_quest":
            lines.append(
                f"- {label}: khi người chơi nói rõ muốn HUỶ/BỎ nhiệm vụ đang giữ, params rỗng "
                f"{{}}. Huỷ KHÔNG bị phạt, KHÔNG tốn lượt/ngày, nhưng tiến độ dở dang (VD số "
                f"quái đã hạ) MẤT hết.{cooldown_note}"
            )
        elif action_type == "sell_material":
            lines.append(
                f"- {label}: khi người chơi muốn BÁN nguyên liệu quái vật họ đang có, "
                f"params {{\"material_key\": str, \"count\": int}} (tối đa "
                f"{rule.get('max_count', 0)}/lần).{cooldown_note}"
            )
        elif action_type == "sell_item":
            menu = ", ".join(
                f"{name} ({info['price']} Goll, tối đa {info['max_qty']})"
                for name, info in rule.get("items", {}).items()
            )
            lines.append(f"- {label}: CHỈ bán đúng menu sau — {menu}{cooldown_note}.")
        elif action_type == "buy_supply":
            lines.append(
                f"- {label}: khi người chơi muốn MUA 1 vật tư trong Kho Vật Tư (đọc "
                f"tên/giá/item_key thật từ khối DANH MỤC KHO VẬT TƯ bên dưới, KHÔNG tự bịa item_key "
                f"hay giá), params {{\"item_key\": \"<item_key thật, VD "
                f"'health_potion'>\", \"qty\": int}} (tối đa {rule.get('max_qty', 0)}/"
                f"lần).{cooldown_note}"
            )
        else:
            lines.append(f"- {label}{cooldown_note}.")
    return "\n".join(lines)
