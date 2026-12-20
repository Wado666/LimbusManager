"""core/npc_actions.py

State MÁY (KHÔNG gọi API/network, KHÔNG import discord — cùng quy ước core/npc_engine.py)
kiểm tra + THẬT SỰ thực thi (hoặc TỪ CHỐI) 1 "action" mà NPC vừa đề xuất qua
core/npc_ai.py (field "action" trong JSON trả về, xem docstring _JSON_FORMAT_HINT ở
đó).

===================================================================
TRIẾT LÝ — ĐÚNG tinh thần try_complete_beat() (core/npc_engine.py): AI CHỈ đề xuất,
đây mới là nơi QUYẾT ĐỊNH cuối cùng. KHÔNG BAO GIỜ tin thẳng những gì AI nói — luôn
kiểm tra lại quyền hạn (core/npc_permissions.py) + cooldown + giới hạn tham số TRƯỚC
khi thật sự sửa state trên `bot`. Nếu AI "lỡ" đề xuất 1 hành động ngoài quyền (dù người
chơi năn nỉ/cố lừa qua prompt injection trong câu chat), hàm apply_npc_action() ÂM THẦM
từ chối (trả "ok": False), KHÔNG sửa state gì — bên gọi (cogs/guild_npcs.py) tự quyết
định có báo gì cho người chơi hay không.
===================================================================

Bên gọi (cogs/guild_npcs.py) gọi apply_npc_action(bot, user_id, npc_key, action) NGAY
SAU khi nhận JSON từ npc_ai.generate_npc_reply() — độc lập, gọi trước/sau add_memory()/
try_complete_beat() đều được. LUÔN trả về 1 dict, KHÔNG BAO GIỜ raise.
"""
from __future__ import annotations

import re
import time
import unicodedata

from core.npc_permissions import ACTION_TYPES, _ACTION_LABELS, permissions_for
from core import guild_quests
from core import goll
from core import monster_materials
from core import inventory
from core import guild_supplies
from data import guild_quests as guild_quests_data

# ---------------------------------------------------------------
# Cooldown riêng theo (user_id, npc_key, action_type) — TẠM THỜI, KHÔNG persist (giống
# bot._npc_cooldowns ở core/npc_engine.py: mất khi bot restart chỉ có lợi cho người
# chơi — không phải lỗ hổng nghiêm trọng cần lo). Nếu sau này muốn cooldown sống sót
# qua restart, thêm field này vào core/storage.py::_serialize()/load_state() theo đúng
# khuôn các dict khác.
# ---------------------------------------------------------------
def _ensure_root(bot) -> None:
    if not hasattr(bot, "npc_action_cooldowns"):
        bot.npc_action_cooldowns = {}  # (user_id, npc_key, action_type) -> epoch giây lần gần nhất.


def _cooldown_key(user_id: int, npc_key: str, action_type: str) -> tuple:
    return (int(user_id), npc_key, action_type)


def _seconds_remaining(bot, user_id: int, npc_key: str, action_type: str, cooldown_hours: float) -> float:
    _ensure_root(bot)
    last = bot.npc_action_cooldowns.get(_cooldown_key(user_id, npc_key, action_type), 0.0)
    remaining = (last + cooldown_hours * 3600) - time.time()
    return max(0.0, remaining)


def _record_cooldown(bot, user_id: int, npc_key: str, action_type: str) -> None:
    _ensure_root(bot)
    bot.npc_action_cooldowns[_cooldown_key(user_id, npc_key, action_type)] = time.time()


# ---------------------------------------------------------------
# Handler THẬT sửa state — mỗi handler nhận (bot, user_id, params, rule), trả về
# (ok: bool, detail: str|None). CHỈ được gọi SAU KHI action_type đã xác nhận nằm trong
# quyền của npc_key + qua được cooldown — bản thân handler CHỈ validate đúng THAM SỐ
# (số lượng/tên item có hợp lệ/nằm trong giới hạn hay không).
# ---------------------------------------------------------------
def _handle_give_currency(bot, user_id: int, params: dict, rule: dict):
    try:
        amount = int(params.get("amount", 0))
    except (TypeError, ValueError):
        return False, None
    max_amount = int(rule.get("max_amount", 0))
    if amount <= 0 or amount > max_amount:
        return False, None
    if not hasattr(bot, "player_currency"):
        bot.player_currency = {}
    bot.player_currency[user_id] = bot.player_currency.get(user_id, 0) + amount
    return True, f"+{amount} tiền"


def _handle_give_goll(bot, user_id: int, params: dict, rule: dict):
    try:
        amount = int(params.get("amount", 0))
    except (TypeError, ValueError):
        return False, None
    max_amount = int(rule.get("max_amount", 0))
    if amount <= 0 or amount > max_amount:
        return False, None
    goll.add_goll(bot, user_id, amount)
    return True, f"+{amount} Goll"


def _handle_give_shards(bot, user_id: int, params: dict, rule: dict):
    try:
        amount = int(params.get("amount", 0))
    except (TypeError, ValueError):
        return False, None
    max_amount = int(rule.get("max_amount", 0))
    if amount <= 0 or amount > max_amount:
        return False, None
    if not hasattr(bot, "player_shards"):
        bot.player_shards = {}
    bot.player_shards[user_id] = bot.player_shards.get(user_id, 0) + amount
    return True, f"+{amount} Mảnh Vỡ"


def _handle_give_item(bot, user_id: int, params: dict, rule: dict):
    """Tặng 1 item TỰ DO (whitelist trong `rule["items"]`) — lưu qua đúng
    `core/inventory.py::add_item()` với key namespace `npc_item:<tên>` (thay vì ghi
    thẳng tay vào bot.player_inventory), để KHÔNG lẫn vào `/inventory` (Cổ Vật) hiển
    thị sai thành "❓ Cổ Vật đã ngừng hỗ trợ"."""
    item = params.get("item")
    try:
        qty = int(params.get("qty", 1))
    except (TypeError, ValueError):
        return False, None
    allowed_items = rule.get("items", {})
    if not isinstance(item, str) or item not in allowed_items:
        return False, None  # NPC KHÔNG được tự bịa item ngoài whitelist, dù AI "muốn" cỡ nào.
    max_qty = int(allowed_items[item])
    if qty <= 0 or qty > max_qty:
        return False, None
    inventory.add_item(bot, user_id, inventory.npc_item_key(item), qty)
    return True, f"+{qty}x {item}"


def _handle_heal_injury(bot, user_id: int, params: dict, rule: dict):
    if not hasattr(bot, "player_injuries"):
        bot.player_injuries = {}
    had = bool(bot.player_injuries.get(user_id))
    bot.player_injuries.pop(user_id, None)
    return True, ("đã chữa hết Thương Tổn" if had else "không có Thương Tổn nào để chữa")


def _format_duration_vi(seconds: float) -> str:
    """VD 3725 -> '1 giờ 2 phút' — dùng cho lời NPC nói khi nhiệm vụ "wait" chưa đủ
    giờ, để có SỐ THẬT thay vì nói chung chung "chưa đủ thời gian"."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if hours:
        parts.append(f"{hours} giờ")
    if minutes:
        parts.append(f"{minutes} phút")
    if not parts:
        parts.append(f"{max(secs, 1)} giây")
    return " ".join(parts)


def _resolve_quest_key(raw: str) -> str:
    """Model đôi khi điền TÊN nhiệm vụ (VD "Truy Tìm Cổ Vật Thất Lạc", có/không emoji/dấu)
    hoặc cả cụm '... [quest_key: xxx]' thay vì đúng quest_key. Quy đổi về key thật nếu
    khớp ĐÚNG 1 nhiệm vụ; không khớp thì trả nguyên (guild_quests.accept_quest() sẽ báo
    invalid_quest như cũ). KHÔNG BAO GIỜ raise."""
    raw = raw.strip()
    try:
        quests = guild_quests_data.GUILD_QUESTS
        if raw in quests:
            return raw
        m = re.search(r"quest_key\s*:\s*([A-Za-z0-9_\-]+)", raw)
        if m and m.group(1) in quests:
            return m.group(1)
        norm = _normalize_vi(_EMOJI_PREFIX_RE.sub("", re.sub(r"\s*\[.*$", "", raw))).strip()
        if not norm:
            return raw
        hits = [
            k for k, q in quests.items()
            if norm in (
                _normalize_vi(_EMOJI_PREFIX_RE.sub("", q.get("title", ""))).strip(),
                _normalize_vi(k.replace("_", " ")).strip(),
            )
        ]
        return hits[0] if len(hits) == 1 else raw
    except Exception:
        return raw


def _handle_accept_quest(bot, user_id: int, params: dict, rule: dict):
    """Nhận 1 nhiệm vụ MỚI từ Bảng — gọi thẳng core/guild_quests.py::accept_quest(),
    KHÔNG tự đoán/validate quest_key ở đây: hàm đó đã tự trả "invalid_quest" nếu
    quest_key lạ, "already_active" nếu đang ôm nhiệm vụ khác, "daily_limit_reached"
    nếu hết lượt/ngày — MỌI trường hợp không ok đều gộp chung về False/None ở tầng
    này, đúng quy ước "ok=False = âm thầm từ chối" của cả module."""
    quest_key = params.get("quest_key")
    if not isinstance(quest_key, str) or not quest_key.strip():
        return False, "không rõ bạn muốn nhận nhiệm vụ nào"
    quest_key = _resolve_quest_key(quest_key)
    result = guild_quests.accept_quest(bot, user_id, quest_key)
    if not result.get("ok"):
        # 🆕 Lộ NGUYÊN NHÂN thất bại (chỉ cho accept_quest/submit_quest — đây là trạng
        # thái game bình thường người chơi vốn đã thấy qua /guildhall_nhiemvu, KHÔNG
        # phải bí mật cần giấu như params give_currency/give_item — để NPC còn có gì
        # THẬT mà giải thích thay vì phải bịa hoặc im lặng khó hiểu). 3 reason THẬT của
        # core/guild_quests.py::accept_quest(): "invalid_quest"/"already_active"/
        # "daily_limit_reached" (đã verify đúng file gốc, KHÔNG còn là suy đoán).
        reason = result.get("reason")
        if reason == "daily_limit_reached":
            reset_in = result.get("reset_in_seconds")
            detail = "nhiệm vụ này đã hết lượt nhận trong hôm nay rồi"
            if isinstance(reset_in, (int, float)):
                detail += f" — còn khoảng {_format_duration_vi(reset_in)} nữa mới reset lượt mới"
        else:
            detail = {
                "invalid_quest": "nhiệm vụ đó không có trên Bảng Nhiệm Vụ",
                "already_active": "bạn đang giữ 1 nhiệm vụ khác rồi, phải nộp hoặc huỷ nhiệm vụ đó trước",
            }.get(reason, "chưa đủ điều kiện nhận nhiệm vụ này lúc này")
        return False, detail
    name = guild_quests_data.quest_display_title(quest_key)
    return True, f"đã nhận nhiệm vụ: {name}"


def _handle_abandon_quest(bot, user_id: int, params: dict, rule: dict):
    """Huỷ ngang nhiệm vụ ĐANG GIỮ — gọi thẳng core/guild_quests.py::abandon_quest()
    (KHÔNG phạt, KHÔNG tốn lượt daily_limit; tiến độ dở dang mất luôn). Không cần params."""
    info = guild_quests.active_quest_info(bot, user_id)
    if info is None:
        return False, "bạn hiện KHÔNG giữ nhiệm vụ nào để huỷ cả"
    name = guild_quests_data.quest_display_title(info.get("quest_key", ""))
    if not guild_quests.abandon_quest(bot, user_id):
        return False, "bạn hiện KHÔNG giữ nhiệm vụ nào để huỷ cả"
    return True, f"đã huỷ nhiệm vụ {name} (không bị phạt, không tốn lượt trong ngày; tiến độ dở dang nếu có đã mất)"


def _handle_submit_quest(bot, user_id: int, params: dict, rule: dict):
    """Nộp nhiệm vụ ĐANG GIỮ — gọi thẳng core/guild_quests.py::complete_quest() (tự
    roll thành/bại, tự xoá entry khỏi state, tự trừ nguyên liệu nếu type
    "fetch_material"), rồi THẬT SỰ cộng thưởng đúng như cogs/guild_hall.py vẫn làm:
    core/goll.py::add_goll() cho phần thưởng Goll + core/monster_materials.py::
    add_material() nếu có "material_drop" thêm. Không cần params (nộp đúng nhiệm vụ
    đang giữ, không cho chọn quest_key khác)."""
    result = guild_quests.complete_quest(bot, user_id)
    if not result.get("ok"):
        # 🆕 Y HỆT accept_quest ở trên — lộ lý do thật để NPC tường thuật đúng thay vì
        # im lặng hoặc bịa. 2 reason THẬT của core/guild_quests.py::complete_quest()
        # (đã verify đúng file gốc): "no_active" / "not_ready" (KHÔNG có
        # "daily_limit_reached" ở đây — giới hạn ngày chỉ chặn lúc NHẬN, xem
        # accept_quest ở trên; lúc NỘP chỉ còn 2 lý do này thôi).
        reason = result.get("reason")
        if reason == "not_ready":
            # "info" là dict THẬT trả về từ active_quest_info() — có số liệu cụ thể
            # theo ĐÚNG type nhiệm vụ đang giữ, dùng luôn cho lời NPC CHÍNH XÁC thay vì
            # nói chung chung "chưa đủ điều kiện".
            info = result.get("info") or {}
            qtype = info.get("type")
            if qtype == "wait":
                remaining = info.get("remaining_seconds", 0)
                detail = f"nhiệm vụ đang giữ CHƯA đủ thời gian — còn khoảng {_format_duration_vi(remaining)} nữa"
            elif qtype == "fetch_material":
                have = info.get("have", 0)
                required = info.get("required", 0)
                detail = f"chưa đủ nguyên liệu để nộp — hiện đang có {have}/{required}"
            elif qtype == "kill_count":
                progress = info.get("progress", 0)
                required = info.get("required_kills", 0)
                detail = f"chưa hạ đủ quái để nộp — hiện {progress}/{required}"
            else:
                detail = "nhiệm vụ đang giữ CHƯA đủ điều kiện để nộp"
        else:
            detail = "bạn hiện KHÔNG giữ nhiệm vụ nào để nộp cả"
        return False, detail

    reward = result.get("reward", 0)
    if reward:
        goll.add_goll(bot, user_id, reward)

    material_drop = result.get("material_drop")
    if material_drop:
        material_key, count = material_drop
        monster_materials.add_material(bot, user_id, material_key, count)

    name = guild_quests_data.quest_display_title(result.get("quest_key", ""))
    verdict = "THÀNH CÔNG" if result.get("success") else "thất bại"
    detail = f"đã nộp nhiệm vụ {name}: {verdict} (+{reward} Goll)"
    if material_drop:
        detail += f", +{material_drop[1]}x {material_drop[0]}"
    return True, detail


def _handle_sell_material(bot, user_id: int, params: dict, rule: dict):
    """Bán Nguyên Liệu Quái Vật lấy Goll — gọi thẳng
    core/monster_materials.py::sell_material() (tự tra giá thật theo catalog, tự kiểm
    tra đủ số lượng hay không), rồi cộng Goll qua core/goll.py::add_goll(), y hệt cách
    cogs/guild_hall.py::/nguyen_lieu_ban vẫn làm."""
    material_key = params.get("material_key")
    try:
        count = int(params.get("count", 0))
    except (TypeError, ValueError):
        return False, None
    if not isinstance(material_key, str) or not material_key.strip():
        return False, None
    max_count = rule.get("max_count")
    if count <= 0 or (max_count and count > int(max_count)):
        return False, None
    result = monster_materials.sell_material(bot, user_id, material_key.strip(), count)
    if not result.get("ok"):
        # 🆕 Lộ lý do thật (xem _REVEAL_FAILURE_DETAIL_TYPES) — đây là kho/ví của CHÍNH
        # người chơi, không phải thông tin nhạy cảm; để NPC không nói "đã bán" khi chưa.
        return False, {
            "invalid_material": "nguyên liệu đó không có trong danh mục thu mua",
            "invalid_count": "số lượng bán không hợp lệ",
            "insufficient": "người chơi không có đủ số nguyên liệu đó để bán",
        }.get(result.get("reason"), "giao dịch bán không thực hiện được")
    price = result["total_price"]
    goll.add_goll(bot, user_id, price)
    return True, f"đã bán {count}x {material_key}: +{price} Goll"


def _handle_sell_item(bot, user_id: int, params: dict, rule: dict):
    """Bán 1 item CÓ GIÁ cố định (menu whitelist trong `rule["items"]`) lấy Goll — trừ
    Goll người chơi (kiểm tra đủ tiền trước), cộng item qua đúng
    core/inventory.py::add_item() với namespace `npc_item:<tên>` (giống give_item, để
    không lẫn vào `/inventory` Cổ Vật)."""
    item = params.get("item")
    try:
        qty = int(params.get("qty", 1))
    except (TypeError, ValueError):
        return False, None
    allowed = rule.get("items", {})
    if not isinstance(item, str) or item not in allowed:
        return False, None  # NPC KHÔNG được tự bịa món ngoài menu.
    entry = allowed[item]
    max_qty = int(entry.get("max_qty", 1))
    price_each = int(entry.get("price", 0))
    if qty <= 0 or qty > max_qty:
        return False, None
    total_price = price_each * qty
    if not goll.can_afford(bot, user_id, total_price):
        return False, None  # người chơi không đủ Goll — âm thầm từ chối, không lộ giá qua lỗi.
    goll.add_goll(bot, user_id, -total_price)
    inventory.add_item(bot, user_id, inventory.npc_item_key(item), qty)
    return True, f"đã bán {qty}x {item}: -{total_price} Goll"


def _handle_buy_supply(bot, user_id: int, params: dict, rule: dict):
    """NPC BÁN (= người chơi MUA) 1 vật tư trong Kho Vật Tư — gọi thẳng
    core/guild_supplies.py::buy_supply() (tự tra `data/guild_supplies.py::GUILD_SUPPLIES`
    thật, tự trừ Goll, tự cất Túi Đồ nếu là vật tư dạng "item" hoặc áp thẳng Đói/Khát
    nếu là 1 trong 4 món ăn/uống gốc) — KHÔNG whitelist riêng `rule["items"]` như
    give_item/sell_item vì đây là TOÀN BỘ catalog THẬT có sẵn (item_key lạ/typo đã tự
    bị `buy_supply()` từ chối qua "invalid_item", không cần lọc lại ở đây)."""
    item_key = params.get("item_key")
    try:
        qty = int(params.get("qty", 1))
    except (TypeError, ValueError):
        return False, None
    if not isinstance(item_key, str) or not item_key.strip():
        return False, None
    max_qty = rule.get("max_qty")
    if qty <= 0 or (max_qty and qty > int(max_qty)):
        return False, None
    result = guild_supplies.buy_supply(bot, user_id, item_key.strip(), qty)
    if not result.get("ok"):
        return False, {
            "invalid_item": "vật tư đó không có trong Kho Vật Tư",
            "invalid_qty": "số lượng mua không hợp lệ",
            "insufficient_goll": "người chơi không đủ Goll để trả",
        }.get(result.get("reason"), "giao dịch mua không thực hiện được")
    name = result["item"]["name"]
    detail = f"đã mua {qty}x {name}: -{result['total_price']} Goll"
    if result.get("stored_item"):
        detail += " (đã cất vào Túi Đồ, dùng sau qua /dung)"
    return True, detail


# Action_type được phép lộ lý do thất bại thật ra ngoài (xem apply_npc_action) — CHỈ
# 2 quyền liên quan Bảng Nhiệm Vụ, nơi lý do là trạng thái game bình thường người chơi
# vốn đã tự xem được qua /guildhall_nhiemvu, không phải thông tin nhạy cảm.
_REVEAL_FAILURE_DETAIL_TYPES = {"accept_quest", "submit_quest", "abandon_quest", "buy_supply", "sell_material"}


_HANDLERS = {
    "give_currency": _handle_give_currency,
    "give_goll": _handle_give_goll,
    "give_shards": _handle_give_shards,
    "give_item": _handle_give_item,
    "heal_injury": _handle_heal_injury,
    "accept_quest": _handle_accept_quest,
    "submit_quest": _handle_submit_quest,
    "abandon_quest": _handle_abandon_quest,
    "sell_material": _handle_sell_material,
    "sell_item": _handle_sell_item,
    "buy_supply": _handle_buy_supply,
}


_LABEL_TO_KEY_CACHE: dict[str, str] | None = None
_TYPE_IN_BRACKET_RE = re.compile(r"\[?\s*type\s*:\s*[\"']?([a-z_]+)[\"']?\s*\]?", re.IGNORECASE)


def _resolve_action_type(raw: str) -> str:
    """Quy đổi 'type' AI trả về về khoá THẬT trong ACTION_TYPES. Model đôi khi chép nhãn
    tiếng Việt (VD "nhận nhiệm vụ Hội") hoặc cả cụm '... [type: "accept_quest"]' thay vì
    đúng khoá. Không khớp được thì trả nguyên chuỗi gốc (-> unknown_type như cũ)."""
    global _LABEL_TO_KEY_CACHE
    raw = raw.strip()
    if raw in ACTION_TYPES:
        return raw
    m = _TYPE_IN_BRACKET_RE.search(raw)
    if m and m.group(1).lower() in ACTION_TYPES:
        return m.group(1).lower()
    if _LABEL_TO_KEY_CACHE is None:
        cache: dict[str, str] = {}
        for src in (_ACTION_LABELS, _ACTION_LABELS_FALLBACK):
            for key, label in src.items():
                cache[_normalize_vi(label).strip()] = key
        _LABEL_TO_KEY_CACHE = cache
    norm = _normalize_vi(raw).strip()
    norm = re.sub(r"\s*\[.*$", "", norm).strip()
    return _LABEL_TO_KEY_CACHE.get(norm, raw)


def apply_npc_action(bot, user_id: int, npc_key: str, action: dict | None) -> dict:
    """Kiểm tra + THỰC THI (nếu hợp lệ) 1 action AI vừa đề xuất qua core/npc_ai.py.
    LUÔN trả về (KHÔNG BAO GIỜ raise):
        {"ok": bool, "action_type": str|None, "reason": str, "detail": str|None}

    "reason" khi ok=False:
        "no_action"       — action là None/rỗng (ĐA SỐ lượt chat bình thường).
        "invalid_shape"   — action không đúng dạng dict {"type", "params"}.
        "not_permitted"   — action_type hợp lệ nhưng npc_key này KHÔNG có quyền đó.
        "unknown_type"    — action_type lạ, không nằm trong ACTION_TYPES (AI bịa/lỗi parse).
        "cooldown"        — đúng quyền, nhưng đang bị cooldown (detail = số giây còn lại).
        "invalid_params"  — đúng quyền + hết cooldown, nhưng tham số (số lượng/tên item/
                             quest_key/material_key/điều kiện nộp.../đủ Goll hay không...)
                             sai/vượt giới hạn cho phép.
    "reason" khi ok=True luôn là "applied" (detail = mô tả ngắn đã tặng/chữa/nhận/nộp/bán gì).

    "ok"=False KHÔNG phải lỗi hệ thống — nghĩa là NPC KHÔNG được phép/chưa đủ điều kiện.
    Khuyến nghị bên gọi ÂM THẦM bỏ qua (không báo cho người chơi biết "NPC định tặng
    nhưng bị chặn", tránh lộ cơ chế "phá" prompt), chỉ log ra console nếu muốn Admin
    theo dõi lạm dụng."""
    if not action or not isinstance(action, dict):
        return {"ok": False, "action_type": None, "reason": "no_action", "detail": None}

    action_type = action.get("type")
    raw_params = action.get("params")
    params = raw_params if isinstance(raw_params, dict) else {}

    if not isinstance(action_type, str) or not action_type:
        return {"ok": False, "action_type": None, "reason": "invalid_shape", "detail": None}

    action_type = _resolve_action_type(action_type)
    if action_type not in ACTION_TYPES:
        return {"ok": False, "action_type": action_type, "reason": "unknown_type", "detail": None}

    perms = permissions_for(npc_key)
    if action_type not in perms:
        return {"ok": False, "action_type": action_type, "reason": "not_permitted", "detail": None}

    rule = perms[action_type]
    cooldown_hours = float(rule.get("cooldown_hours", 24))
    wait = _seconds_remaining(bot, user_id, npc_key, action_type, cooldown_hours)
    if wait > 0:
        return {"ok": False, "action_type": action_type, "reason": "cooldown", "detail": f"{wait:.0f}"}

    handler = _HANDLERS.get(action_type)
    if handler is None:  # phòng hờ: action_type nằm trong ACTION_TYPES nhưng thiếu handler (lỗi code, không phải lỗi AI).
        return {"ok": False, "action_type": action_type, "reason": "unknown_type", "detail": None}

    ok, detail = handler(bot, user_id, params, rule)
    if not ok:
        # Log CONSOLE cho Admin: lý do THẬT + params AI gửi (không lộ cho người chơi).
        print(
            f"[npc_actions] {action_type} bị từ chối (invalid_params) — user={user_id} "
            f"npc={npc_key} params={params!r} lý_do={detail!r}"
        )
        # 🆕 accept_quest/submit_quest: lộ NGUYÊN NHÂN thật (xem 2 handler ở trên) để
        # bên gọi có gì THẬT mà kể cho người chơi. Mọi action_type khác vẫn giấu (None)
        # — đúng tinh thần bảo mật gốc (không hé lộ ngưỡng/param bị chặn cho các
        # action nhạy cảm như give_currency/give_item, tránh lộ đường "dò" giới hạn).
        revealed_detail = detail if action_type in _REVEAL_FAILURE_DETAIL_TYPES else None
        return {"ok": False, "action_type": action_type, "reason": "invalid_params", "detail": revealed_detail}

    _record_cooldown(bot, user_id, npc_key, action_type)
    return {"ok": True, "action_type": action_type, "reason": "applied", "detail": detail}


# =====================================================================
# 🆕 NHẬN DIỆN Ý ĐỊNH "nhận/nộp nhiệm vụ" QUA REGEX — ĐỘC LẬP với AI.
# =====================================================================
# Lý do có khối này: trước đây "có nộp/nhận nhiệm vụ thật hay không" hoàn toàn phụ
# thuộc việc AI (core/npc_ai.py) có TỰ QUYẾT set field "action" trong JSON hay không.
# Model rẻ/nhỏ (Groq/Gemini free tier) KHÔNG đáng tin để làm "công tắc" duy nhất cho 1
# hành động thay đổi state thật — nó có thể quên set "action" dù người chơi hỏi thẳng
# ("tôi nộp được không?"), trong khi VẪN viết lời thoại như đã xong xuôi (đóng dấu, trao
# thưởng...) vì "message" và "action" là 2 field ĐỘC LẬP trong mắt model, không có gì ép
# chúng khớp nhau.
#
# Khối này CHỈ xử lý ĐÚNG 2 hành động đơn giản, có thể nhận diện chắc chắn bằng từ khoá
# tiếng Việt (không cần hiểu ngữ nghĩa sâu như AI): "nộp nhiệm vụ" (không cần tham số gì
# — luôn nhắm đúng nhiệm vụ ĐANG GIỮ) và "nhận nhiệm vụ X" (cần khớp ĐÚNG 1 tên nhiệm vụ
# thật trong data/guild_quests.py). Nếu khớp -> gọi THẲNG apply_npc_action() ngay LẬP
# TỨC, KHÔNG chờ AI quyết định gì cả -> đảm bảo là hành động SYSTEM THẬT, không phải chỉ
# nằm trong lời AI nói. Toàn bộ kiểm tra quyền hạn/cooldown/trạng thái nhiệm vụ vẫn đi
# qua ĐÚNG apply_npc_action() như cũ — khối này KHÔNG bypass bất kỳ lớp an toàn nào,
# chỉ thay AI làm việc "phát hiện người chơi có ý này hay không".
#
# An toàn: nếu npc_key không có quyền accept_quest/submit_quest (VD Torren, Kaela...)
# thì hàm trả về None ngay, KHÔNG có gì xảy ra — hành vi các NPC khác không đổi.
# =====================================================================

def _normalize_vi(text: str) -> str:
    """Chuẩn hoá tiếng Việt về chữ thường, bỏ dấu — để so khớp từ khoá không phụ thuộc
    người chơi có gõ đúng dấu hay không (VD "nop nhiem vu" vẫn khớp "nộp nhiệm vụ")."""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


# "nộp" là động từ khá đặc thù (ít khi dùng nghĩa khác trong hội thoại roleplay ở đây)
# -> chỉ cần khớp riêng nó, KHÔNG bắt buộc phải đi kèm chữ "nhiệm vụ" (VD người chơi
# chỉ nói "tôi nộp cái truy tìm cổ vật thất lạc được không" — không hề nhắc "nhiệm vụ"
# nhưng vẫn RÕ RÀNG là ý nộp nhiệm vụ, đúng ca lỗi thật đã gặp).
_SUBMIT_VERB_RE = re.compile(r"\bnop\b|\bhoan\s*thanh\b")
# "nhận"/"lấy" chung chung hơn nhiều (dễ trùng nghĩa khác: nhận quà, lấy đồ...) -> bắt
# buộc phải đi kèm rõ chữ "nhiệm vụ" mới coi là ý định nhận NHIỆM VỤ, tránh nhận nhầm.
_ACCEPT_VERB_RE = re.compile(r"\bnhan\b|\blay\b|\bdang\s*ky\b|\bcap\b|\bgiao\b|\bxin\b|\bcho\s*(toi|minh|tao|em|ta)\b")
# 🆕 Câu HỎI THÔNG TIN về nhiệm vụ (không phải yêu cầu nhận) -> KHÔNG tự nhận hộ.
_INFO_QUESTION_RE = re.compile(
    r"\bla\s*gi\b|\bnhu\s*the\s*nao\b|\bthe\s*nao\b|\bbao\s*nhieu\b|\bbao\s*lau\b"
    r"|\bphan\s*thuong\b|\byeu\s*cau\b|\bchi\s*tiet\b|\bthong\s*tin\b|\bkho\s*khong\b"
)
_QUEST_WORD_RE = re.compile(r"\bnhiem\s*vu\b")

# 🆕 Ý định HUỶ nhiệm vụ. Cố ý chọn cụm đặc trưng (không dùng "bo"/"dung" đứng 1 mình vì
# trùng nghĩa: bố/bò/bờ, dừng...) + bắt buộc kèm chữ "nhiệm vụ" hoặc tên 1 nhiệm vụ thật.
_ABANDON_VERB_RE = re.compile(
    r"\bhuy\b|\bhuy\s*bo\b|\bbo\s*(cai\s*|qua\s*)?(nhiem\s*vu|cuoc|luon)\b"
    r"|\bthoi\s*khong\s*lam\b|\bkhong\s*lam\s*nua\b|\bdung\s*lam\b|\bkhong\s*muon\s*lam\b"
)
# Câu HỎI/giả định về việc huỷ ("huỷ có bị phạt không", "nếu huỷ thì sao") -> KHÔNG tự huỷ hộ.
_ABANDON_QUESTION_RE = re.compile(
    r"\bphat\b|\bmat\s*(gi|luot|tien)\b|\bco\s*bi\b|\bco\s*sao\s*khong\b|\bneu\b"
    r"|\bthi\s*sao\b|\bduoc\s*khong\b|\bhuy\s*duoc\b|\bthe\s*nao\b|\bla\s*gi\b"
)

# Bỏ emoji + khoảng trắng thừa ở đầu title (VD "🏺 Truy Tìm Cổ Vật Thất Lạc" ->
# "truy tim co vat that lac") để so khớp substring với tin nhắn người chơi.
_EMOJI_PREFIX_RE = re.compile(r"^\W+")


def _quest_title_keys(quest_key: str, quest: dict) -> list[str]:
    """Chuẩn hoá + tách vài biến thể ngắn của title để tăng khả năng khớp (người chơi
    thường chỉ gõ 1 phần tên, không gõ đủ nguyên tựa đề dài)."""
    raw_title = _EMOJI_PREFIX_RE.sub("", quest.get("title", "")).strip()
    norm_title = _normalize_vi(raw_title)
    variants = {norm_title, _normalize_vi(quest_key.replace("_", " "))}
    return [v for v in variants if v]


def detect_manual_quest_intent(bot, user_id: int, npc_key: str, content: str) -> dict | None:
    """Quét THẲNG tin nhắn người chơi (KHÔNG qua AI) tìm ý định "nộp nhiệm vụ" hoặc
    "nhận nhiệm vụ <tên>" — trả về đúng dạng {"type": ..., "params": {...}} sẵn sàng
    đưa thẳng vào apply_npc_action(), hoặc None nếu không khớp gì / NPC này không có
    quyền accept_quest/submit_quest. KHÔNG BAO GIỜ raise."""
    try:
        perms = permissions_for(npc_key)
        if "accept_quest" not in perms and "submit_quest" not in perms and "abandon_quest" not in perms:
            return None

        norm_content = _normalize_vi(content)
        if not norm_content.strip():
            return None

        matched_keys = [
            quest_key
            for quest_key, quest in guild_quests_data.GUILD_QUESTS.items()
            if any(variant in norm_content for variant in _quest_title_keys(quest_key, quest))
        ]

        # 🆕 "huỷ" kiểm tra TRƯỚC "nộp"/"nhận" (câu "không muốn nhận nhiệm vụ này nữa, huỷ đi"
        # chứa cả động từ nhận lẫn huỷ -> ý chính là huỷ). Cần chữ "nhiệm vụ" hoặc tên 1
        # nhiệm vụ thật, và KHÔNG phải câu hỏi/giả định. Huỷ không cần biết quest_key nào —
        # luôn nhắm đúng nhiệm vụ ĐANG GIỮ.
        # ⚠️ "duoc khong" nằm trong _ABANDON_QUESTION_RE nên "huỷ được không?" được coi là hỏi
        # thông tin -> để AI trả lời; người chơi nói thẳng "huỷ giúp tôi" mới huỷ thật.
        if (
            "abandon_quest" in perms
            and _ABANDON_VERB_RE.search(norm_content)
            and (_QUEST_WORD_RE.search(norm_content) or matched_keys)
            and not _ABANDON_QUESTION_RE.search(norm_content)
        ):
            return {"type": "abandon_quest", "params": {}}

        # "nộp" ưu tiên kiểm tra trước "nhận": chỉ cần khớp động từ "nộp"/"hoàn thành",
        # CỘNG THÊM hoặc chữ "nhiệm vụ" hoặc tên 1 nhiệm vụ thật trong tin nhắn (để
        # tránh khớp nhầm câu "nộp" hoàn toàn không liên quan gì tới Bảng Nhiệm Vụ, VD
        # "nộp tiền", "nộp đơn"...). Nộp KHÔNG cần biết đúng quest_key nào — luôn nhắm
        # đúng nhiệm vụ ĐANG GIỮ (guild_quests.complete_quest() tự lo), nên dù khớp
        # nhiều/ít nhiệm vụ trong câu cũng không quan trọng.
        if "submit_quest" in perms and _SUBMIT_VERB_RE.search(norm_content):
            if _QUEST_WORD_RE.search(norm_content) or matched_keys:
                return {"type": "submit_quest", "params": {}}

        # "nhận" MƠ HỒ hơn nhiều -> bắt buộc phải có rõ chữ "nhiệm vụ" trong câu, VÀ
        # khớp ĐÚNG 1 nhiệm vụ thật (khớp 0 hoặc >1 thì bỏ qua, để AI tự hỏi lại người
        # chơi muốn nhận nhiệm vụ nào — TRÁNH đoán sai rồi tự ý nhận nhầm).
        # 🆕 SỬA BUG "AI nói đã cấp nhưng thật ra không cấp": trước đây BẮT BUỘC có chữ
        # "nhiệm vụ" + động từ nhan/lay. Người chơi nói "cấp cho tôi cái Truy Tìm Cổ Vật"
        # -> regex trượt -> hệ thống không chạy gì, AI tự bịa "đã ghi vào sổ". Giờ chỉ cần
        # khớp ĐÚNG 1 tên nhiệm vụ + động từ xin/nhận (rộng hơn) + không phải câu hỏi info.
        if (
            "accept_quest" in perms
            and _ACCEPT_VERB_RE.search(norm_content)
            and (_QUEST_WORD_RE.search(norm_content) or len(matched_keys) == 1)
            and not _INFO_QUESTION_RE.search(norm_content)
            and len(matched_keys) == 1
        ):
            return {"type": "accept_quest", "params": {"quest_key": matched_keys[0]}}

        return None
    except Exception:
        return None


def describe_system_fact(action: dict, outcome: dict) -> str:
    """Build 1 đoạn text tiếng Việt mô tả ĐÚNG những gì HỆ THỐNG vừa THẬT SỰ làm (hoặc
    từ chối làm) khi xử lý `action` qua apply_npc_action() -> `outcome` — dùng nhồi vào
    system prompt (core/npc_ai.py) làm "sự thật bắt buộc" để AI tường thuật lại đúng y,
    KHÔNG được tự bịa thêm/bớt. Gọi hàm này CHỈ sau khi action đã THẬT SỰ được áp dụng
    (không phải trước), để outcome phản ánh đúng state MỚI NHẤT."""
    action_type = action.get("type")
    label = _ACTION_LABELS_FALLBACK.get(action_type, action_type)
    if outcome.get("ok"):
        return f"Hệ thống VỪA THỰC SỰ xử lý xong '{label}': {outcome.get('detail') or 'thành công'}."
    detail = outcome.get("detail")
    if detail:
        return f"Hệ thống TỪ CHỐI '{label}' vì lý do: {detail}."
    return f"Hệ thống TỪ CHỐI '{label}' (chưa đủ điều kiện lúc này)."


_ACTION_LABELS_FALLBACK = {
    "accept_quest": "nhận nhiệm vụ",
    "submit_quest": "nộp nhiệm vụ",
    "abandon_quest": "huỷ nhiệm vụ",
    "buy_supply": "mua vật tư Kho Vật Tư",
    "sell_material": "bán nguyên liệu quái vật",
}


# =====================================================================
# 🆕 CHỐNG "NPC NÓI ĐÃ GIAO DỊCH NHƯNG HỆ THỐNG KHÔNG LÀM" (mua/bán).
# =====================================================================
# Với mua/bán, AI trả "message" + "action" CÙNG LÚC rồi apply_npc_action() mới chạy sau,
# nên có 2 ca lời thoại nói sai sự thật:
#   (1) AI đề xuất buy_supply/sell_material nhưng hệ thống TỪ CHỐI (thiếu Goll, sai key,
#       thiếu nguyên liệu...) — lời thoại đã lỡ nói "đã trừ Goll, đã vào kho".
#   (2) AI QUÊN set "action" nhưng vẫn diễn như đã xong ("Goll đã được trừ, còn lại ...").
# Hàm dưới trả về 1 system_fact để bên gọi (cogs/guild_npcs.py) gọi lại AI viết lại lời
# thoại đúng sự thật — CHỈ khi phát hiện lệch, nên ĐA SỐ lượt không tốn thêm API call.
_TRADE_TYPES = {"buy_supply", "sell_material"}

# So khớp trên text đã bỏ dấu (_normalize_vi) — cố ý chỉ chọn cụm đặc trưng của "đã trừ/
# đã chuyển" để hạn chế báo nhầm khi NPC chỉ nhắc chuyện cũ.
_CLAIMS_DONE_RE = re.compile(
    r"da\s*(duoc\s*)?tru\b|goll\s*con\s*lai|chuyen\s*vao\s*kho|da\s*thanh\s*toan"
    # 🆕 Chiều NPC THU MUA (người chơi BÁN, Goll được CỘNG): trước đây chỉ bắt câu kiểu "đã trừ",
    # nên "đã thu mua ... nhận được X Goll (cộng vào tài khoản)" lọt lưới dù action không chạy.
    r"|da\s*thu\s*mua|thu\s*mua\s*xong|cong\s*vao\s*(tai\s*khoan|vi)\b"
    r"|nhan\s*duoc\s*[\d.,\s]*goll"
)


def trade_mismatch_fact(npc_key: str, result: dict, outcome: dict) -> str | None:
    """Trả về system_fact (str) nếu lời thoại AI lệch với kết quả THẬT của giao dịch,
    ngược lại None. `result` là dict từ npc_ai.generate_npc_reply(), `outcome` là dict từ
    apply_npc_action(). KHÔNG BAO GIỜ raise."""
    try:
        if not (_TRADE_TYPES & set(permissions_for(npc_key))):
            return None
        if outcome.get("ok"):
            return None  # hành động (kể cả giao dịch) đã chạy THẬT — không lệch.

        proposed = result.get("action")
        ptype = proposed.get("type") if isinstance(proposed, dict) else None
        if ptype in _TRADE_TYPES:
            return (
                describe_system_fact(proposed, outcome)
                + " KHÔNG có Goll hay vật phẩm nào bị trừ/chuyển. Hãy nói đúng điều đó với "
                "người chơi, đừng diễn như đã giao dịch xong."
            )

        if _CLAIMS_DONE_RE.search(_normalize_vi(str(result.get("message") or ""))):
            return (
                "Hệ thống KHÔNG thực hiện giao dịch mua/bán nào ở lượt này — ví Goll và kho "
                "của người chơi giữ nguyên. Đừng diễn như đã trừ tiền/chuyển đồ; nếu người "
                "chơi muốn giao dịch, hãy hỏi lại rõ tên món và số lượng."
            )
        return None
    except Exception:
        return None


# =====================================================================
# 🆕 CHỐNG "NPC NÓI ĐÃ CẤP/NỘP NHIỆM VỤ NHƯNG HỆ THỐNG KHÔNG LÀM" (quest).
# =====================================================================
# Y HỆT trade_mismatch_fact() nhưng cho accept_quest/submit_quest. Trước đây khối này
# chỉ có cho mua/bán, nên Mary Gold vẫn nói dối được, và câu nói dối bị lưu vào history
# -> lượt sau AI đọc lại và tin là đã cấp thật ("không cần cấp lại thêm").
_QUEST_TYPES = {"accept_quest", "submit_quest", "abandon_quest"}
_QUEST_CLAIMS_DONE_RE = re.compile(
    r"da\s*(duoc\s*)?(cap|nhan|ghi|dong\s*dau|nop|giao)\b|ghi\s*lai\s*(vao|trong)|"
    r"trong\s*so\b|da\s*xong|hoan\s*tat\s*thu\s*tuc|khong\s*can\s*cap\s*lai"
)


# 🆕 Lời thoại nói như ĐÃ HUỶ nhiệm vụ. TÁCH RIÊNG khỏi _QUEST_CLAIMS_DONE_RE vì regex đó
# còn được cogs/guild_npcs.py dùng để dọn history (nếu gộp, câu huỷ ĐÚNG SỰ THẬT cũng
# bị ghi đè). Regex này CHỈ dùng trong quest_mismatch_fact(), khi outcome KHÔNG ok.
_QUEST_ABANDON_CLAIMS_RE = re.compile(r"da\s*(duoc\s*)?huy\b|huy\s*xong|da\s*bo\s*nhiem\s*vu")


def _quest_state_line(bot, user_id: int) -> str:
    try:
        info = guild_quests.active_quest_info(bot, user_id)
        if info is None:
            return "Người chơi hiện KHÔNG giữ nhiệm vụ nào."
        return (
            "Người chơi đang giữ nhiệm vụ: "
            f"{guild_quests_data.quest_display_title(info['quest_key'])}."
        )
    except Exception:
        return ""


def quest_mismatch_fact(bot, user_id: int, npc_key: str, result: dict, outcome: dict) -> str | None:
    """system_fact nếu lời thoại AI nói đã cấp/nộp nhiệm vụ mà hệ thống KHÔNG làm thật
    (hoặc đã từ chối). None nếu không lệch. KHÔNG BAO GIỜ raise."""
    try:
        if not (_QUEST_TYPES & set(permissions_for(npc_key))):
            return None
        if outcome.get("ok"):
            return None
        proposed = result.get("action")
        ptype = proposed.get("type") if isinstance(proposed, dict) else None
        state = _quest_state_line(bot, user_id)
        if ptype in _QUEST_TYPES:
            return (
                describe_system_fact(proposed, outcome) + " " + state
                + " Hãy nói đúng điều đó, đừng diễn như đã cấp/nộp xong."
            )
        norm_msg = _normalize_vi(str(result.get("message") or ""))
        if "abandon_quest" in set(permissions_for(npc_key)) and _QUEST_ABANDON_CLAIMS_RE.search(norm_msg):
            return (
                "Hệ thống KHÔNG huỷ nhiệm vụ nào ở lượt này. " + state
                + " Đừng diễn như đã huỷ xong; nếu người chơi muốn huỷ, hãy bảo họ nói rõ "
                "\"huỷ nhiệm vụ giúp tôi\"."
            )
        if _QUEST_CLAIMS_DONE_RE.search(norm_msg):
            return (
                "Hệ thống KHÔNG cấp hay nhận nộp nhiệm vụ nào ở lượt này. " + state
                + " Đừng diễn như đã ghi sổ/cấp xong. Nếu người chơi muốn nhận, hãy hỏi rõ tên "
                "nhiệm vụ, hoặc nhắc họ dùng lệnh /guildhall_nhan_nhiemvu."
            )
        return None
    except Exception:
        return None
