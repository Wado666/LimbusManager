"""core/guild_supplies.py

Logic THUẦN (KHÔNG import discord) cho Kho Lưu Trữ Vũ Khí/Vật Tư — mua 1 món trong
data/guild_supplies.py, trừ Goll (core/goll.py). 4 món ăn/uống gốc cộng thẳng Đói/Khát
(core/hunger.py) NGAY LÚC MUA, giống hệt cách core/clinic.py chỉ nối tới
core/economy.py.

🆕 BẢN NÀY — vật tư dạng "item" (Bình Hồi Phục/Bình Ma Lực, data/guild_supplies.py)
KHÔNG áp hiệu ứng ngay lúc mua — CẤT vào Túi Đồ (core/inventory.py, namespace
`potion:<item_key>`) qua buy_supply(), rồi dùng SAU bằng use_supply_item() (gọi từ
`/dung kho_vat_tu <item_key>`, cogs/tavern.py).

🆕 MUA SỐ LƯỢNG LỚN — buy_supply() giờ nhận thêm `qty` (mặc định 1, GIỮ NGUYÊN hành
vi cũ cho mọi chỗ gọi chưa truyền tham số này) — trừ thẳng `price * qty` Goll 1 LẦN,
áp/CẤT hiệu ứng đúng `qty` lần trong CÙNG 1 lệnh gọi, thay vì người chơi phải bấm
`/guildhall_mua` lặp lại nhiều lần cho cùng 1 món.

🆕 VẬT TƯ "babel_restore_floor" — dạng "item" ĐẶC BIỆT (Đồng Hồ Quả Quýt Thỏ Trắng),
dùng SAU qua use_supply_item() sẽ KÍCH HOẠT Khôi Phục Tiến Trình Tầng bên
core/babel_tower.py (activate_restore_floor()) thay vì hồi HP/Mana. KHÁC 2 kiểu hồi
HP/Mana ở CHỖ QUAN TRỌNG NHẤT: use_supply_item() KHÔNG trừ Túi Đồ khi kích hoạt — chỉ
kiểm tra + set trạng thái "đang khôi phục" bên babel_tower. Item CHỈ thật sự bị trừ
khi người chơi DỌN SẠCH đúng tầng đang khôi phục (qua consume_restore_item_on_floor_clear(),
gọi từ cogs/babel_party.py::babel_status() ngay sau babel_tower.complete_restore() trả
True). Nghĩa là: kích hoạt thất bại, Toàn Diệt, rời tháp, hay đơn giản là chưa dọn
xong tầng đó — item vẫn còn NGUYÊN trong Túi Đồ, dùng `/babel_enter` vào lại bất cứ
lúc nào mà không mất gì cho tới khi thật sự vượt qua được tầng đó. Cũng vì vậy chỉ cho
dùng qty=1 mỗi lần gọi (không phải hiệu ứng cộng dồn theo qty). Xem cogs/babel_restore.py
để biết luồng người chơi đầy đủ.

🆕 admin_add_supply_item() — Cấp THẲNG vật tư dạng "item" vào Túi Đồ 1 người, KHÔNG
đụng Goll (khác buy_supply()) — dùng cho lệnh Admin `!guildhall_cap_vat_tu`
(cogs/guild_hall.py) khi cần bù đền/thưởng sự kiện.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/guild_quests.py,
core/clinic.py. cogs/guild_hall.py tự lo build embed/lệnh + kiểm tra đứng đúng zone
"🔑 Kho Lưu Trữ Vũ Khí/Vật Tư" trước khi gọi buy_supply(); cogs/tavern.py tự lo
lệnh `/dung` gọi use_supply_item().
"""
from core import goll
from core import hunger
from core import inventory
from data.guild_supplies import get_supply, GUILD_SUPPLIES


def buy_supply(bot, user_id: int, item_key: str, qty: int = 1) -> dict:
    """Mua `qty` món CÙNG LOẠI trong 1 lần gọi (mặc định 1, giữ hành vi CŨ y hệt cho
    mọi chỗ gọi cũ chưa truyền qty) — trả về:
        {"ok": False, "reason": "invalid_item"} — item_key không tồn tại.
        {"ok": False, "reason": "invalid_qty"} — qty <= 0.
        {"ok": False, "reason": "insufficient_goll", "price": int (ĐƠN GIÁ 1 món,
         KHÔNG phải tổng), "total_price": int (= price * qty), "balance": int}
            — không đủ Goll, KHÔNG trừ gì cả.
        {"ok": True, "item": dict, "qty": int, "price": int (đơn giá), "total_price": int,
         "stored_item": bool, "stored_qty": int (CHỈ có khi stored_item=True, TỔNG số
         lượng đang có trong Túi Đồ SAU khi mua, không phải riêng lần mua này),
         "hunger_gain": int, "thirst_gain": int (TỔNG cộng dồn cho cả `qty` món),
         "hunger_after": int, "thirst_after": int, "balance_after": int}
            — đã trừ Goll. `stored_item=True` (vật tư dạng "item") nghĩa là hiệu ứng
            CHƯA áp — món đã CẤT vào Túi Đồ, dùng sau qua use_supply_item(). ngược lại
            (4 món ăn/uống gốc) hiệu ứng đã áp NGAY, CỘNG DỒN đúng `qty` lần
            (hunger_gain/thirst_gain > 0).

    Lưu ý: nhánh "item" (stored_item=True) áp dụng CHUNG cho mọi vật tư dạng item —
    kể cả "babel_restore_floor" (Đồng Hồ Quả Quýt Thỏ Trắng): mua bao nhiêu cũng chỉ
    CẤT vào Túi Đồ, không kích hoạt gì ở đây. Kích hoạt (và kiểm tra đang khôi phục
    dở/chưa vượt tầng) chỉ xảy ra ở use_supply_item() lúc DÙNG.
    """
    item = get_supply(item_key)
    if item is None:
        return {"ok": False, "reason": "invalid_item"}
    if qty <= 0:
        return {"ok": False, "reason": "invalid_qty"}

    price = item["price"]
    total_price = price * qty
    balance = goll.get_goll(bot, user_id)
    if balance < total_price:
        return {
            "ok": False, "reason": "insufficient_goll",
            "price": price, "total_price": total_price, "balance": balance,
        }

    goll.add_goll(bot, user_id, -total_price)
    effect = item["effect"]

    # 🆕 "item" — KHÔNG áp gì ngay, CẤT `qty` vào Túi Đồ để dùng sau qua use_supply_item()
    # (gọi từ /dung kho_vat_tu <item_key>, cogs/tavern.py). Áp dụng CHUNG cho Bình Hồi
    # Phục/Bình Ma Lực lẫn Đồng Hồ Quả Quýt Thỏ Trắng (babel_restore_floor) — buy_supply()
    # không cần biết use_effect bên trong là gì, chỉ CẤT đúng số lượng.
    if effect["type"] == "item":
        stored_qty = inventory.add_item(bot, user_id, inventory.potion_item_key(item_key), qty)
        hunger_now, thirst_now = hunger.get_state(bot, user_id)
        return {
            "ok": True,
            "item": item,
            "qty": qty,
            "price": price,
            "total_price": total_price,
            "stored_item": True,
            "stored_qty": stored_qty,
            "hunger_gain": 0,
            "thirst_gain": 0,
            "hunger_after": hunger_now,
            "thirst_after": thirst_now,
            "balance_after": goll.get_goll(bot, user_id),
        }

    hunger_gain = 0
    thirst_gain = 0
    if effect["type"] == "hunger":
        hunger_gain = effect["value"] * qty
    elif effect["type"] == "thirst":
        thirst_gain = effect["value"] * qty
    elif effect["type"] == "both":
        hunger_gain = effect["hunger"] * qty
        thirst_gain = effect["thirst"] * qty

    hunger_after = hunger.add_hunger(bot, user_id, hunger_gain) if hunger_gain else hunger.get_state(bot, user_id)[0]
    thirst_after = hunger.add_thirst(bot, user_id, thirst_gain) if thirst_gain else hunger.get_state(bot, user_id)[1]

    return {
        "ok": True,
        "item": item,
        "qty": qty,
        "price": price,
        "total_price": total_price,
        "stored_item": False,
        "hunger_gain": hunger_gain,
        "thirst_gain": thirst_gain,
        "hunger_after": hunger_after,
        "thirst_after": thirst_after,
        "balance_after": goll.get_goll(bot, user_id),
    }


def use_supply_item(bot, user_id: int, item_key: str, qty: int = 1) -> dict:
    """Dùng `qty` vật tư dạng "item" (Bình Hồi Phục/Bình Ma Lực/Đồng Hồ Quả Quýt Thỏ
    Trắng...) đang CẤT trong Túi Đồ (namespace inventory.potion_item_key()) — gọi từ
    `/dung kho_vat_tu <item_key>` (cogs/tavern.py, xem data/guild_supplies.py::
    SUPPLY_DEPOT_SHOP_KEY).

    3 loại use_effect được hỗ trợ:
      - "heal_hardcore_hp_percent" / "heal_mana_percent": trừ `qty` khỏi Túi Đồ TRƯỚC,
        rồi áp use_effect TUẦN TỰ `qty` lần (mỗi lần hồi đúng % TRẦN hiện tại của đúng
        lúc đó, KHÔNG cộng dồn % rồi tính 1 lần duy nhất — giống cách core/clinic.py
        tính % trên TRẦN chứ không phải % trên phần đang thiếu). Cho phép qty > 1.
      - "babel_restore_floor": CHỈ cho qty == 1 (kích hoạt 1 lần Khôi Phục, không phải
        hiệu ứng cộng dồn). 🆕 KHÔNG trừ Túi Đồ ở bước này nữa — chỉ kiểm tra còn đủ
        hàng rồi gọi core/babel_tower.py::activate_restore_floor(). Item chỉ thật sự
        bị trừ SAU NÀY, khi người chơi dọn sạch đúng tầng đang khôi phục (xem
        consume_restore_item_on_floor_clear() bên dưới) — kích hoạt thất bại (đang
        khôi phục dở/chưa vượt tầng đó), Toàn Diệt, hay bỏ dở giữa chừng đều KHÔNG
        đụng gì tới Túi Đồ nên không cần hoàn lại.

    Trả về:
        {"ok": False, "reason": "invalid_item"} — item_key không tồn tại, HOẶC tồn
            tại nhưng KHÔNG phải vật tư dạng "item" (VD lỡ gọi nhầm 1 trong 4 món hồi
            Đói/Khát gốc qua đường này), HOẶC `qty` <= 0.
        {"ok": False, "reason": "invalid_qty"} — riêng "babel_restore_floor" mà
            `qty` != 1 (KHÔNG trừ gì cả, chưa động tới Túi Đồ).
        {"ok": False, "reason": "insufficient", "have": int} — không đủ trong Túi Đồ.
    """
    item = get_supply(item_key)
    if item is None or item["effect"]["type"] != "item" or qty <= 0:
        return {"ok": False, "reason": "invalid_item"}

    use_effect = item["effect"]["use_effect"]
    kind = use_effect["type"]

    # 🆕 "babel_restore_floor" là hiệu ứng KÍCH HOẠT 1 lần (không phải hồi HP/Mana cộng
    # dồn theo qty) — chặn qty != 1 NGAY TỪ ĐẦU, trước khi đụng vào Túi Đồ.
    if kind == "babel_restore_floor" and qty != 1:
        return {"ok": False, "reason": "invalid_qty"}

    potion_key = inventory.potion_item_key(item_key)
    have = inventory.get_item_count(bot, user_id, potion_key)
    if have < qty:
        return {"ok": False, "reason": "insufficient", "have": have}

    if kind == "babel_restore_floor":
        # 🆕 KHÔNG trừ Túi Đồ ở đây — chỉ kích hoạt trạng thái "đang khôi phục" bên
        # babel_tower. Thất bại thì trả lỗi thẳng, không có gì để hoàn lại vì chưa hề
        # đụng tới Túi Đồ. Thành công thì item vẫn CÒN NGUYÊN cho tới khi dọn sạch
        # tầng đó (xem consume_restore_item_on_floor_clear()).
        from core import babel_tower
        floor = use_effect["floor"]
        result = babel_tower.activate_restore_floor(bot, user_id, floor)
        if not result["ok"]:
            return {
                "ok": False,
                "reason": result["reason"],
                **{k: v for k, v in result.items() if k not in ("ok", "reason")},
            }
        return {
            "ok": True,
            "item": item,
            "qty": qty,
            "kind": kind,
            "floor": result["floor"],
            "resume_floor": result["resume_floor"],
            "remaining": have,
        }

    if kind == "sword_path_timeskip_days":
        # Dùng TỪNG item một (mỗi item = `days` ngày) với pause_for_school=True: tới mốc đủ điều
        # kiện thăng Thượng Cấp thì DỪNG để người chơi tự chọn lưu phái trong Kiếm Đạo (không tự
        # gán lưu phái mặc định). Chỉ trừ số item THỰC SỰ dùng; item đang dùng dở vẫn tính là đã dùng.
        from core import sword_path
        per_item = int(use_effect.get("days", 0))
        if per_item < 1:
            return {"ok": False, "reason": "invalid_item"}
        used = 0
        total_days = 0
        last = None
        paused = False
        for _ in range(qty):
            result = sword_path.timeskip_training(bot, user_id, per_item, pause_for_school=True)
            if not result["ok"]:
                if used == 0:
                    return result
                break
            if result["days"] > 0:
                used += 1
                total_days += result["days"]
                last = result
            if result.get("paused_for_school"):
                paused = True
                break
        if used == 0:
            # Đã đủ điều kiện thăng cấp ngay từ đầu -> chưa trừ item nào, yêu cầu chọn lưu phái trước.
            return {"ok": False, "reason": "choose_school_first"}
        inventory.remove_item(bot, user_id, potion_key, used)
        return {"ok": True, "item": item, "qty": used, "kind": kind, **last,
                "days": total_days, "paused_for_school": paused,
                "remaining": inventory.get_item_count(bot, user_id, potion_key)}

    # Các loại còn lại (heal_hardcore_hp_percent/heal_mana_percent) tiêu hao Túi Đồ
    # NGAY lúc dùng — giữ nguyên hành vi cũ.
    inventory.remove_item(bot, user_id, potion_key, qty)

    if kind == "heal_hardcore_hp_percent":
        percent = use_effect["value"]
        from core import economy
        cap = economy.hardcore_hp_cap(bot, user_id)
        gained_total = 0
        for _ in range(qty):
            before = economy.get_hardcore_hp(bot, user_id)
            after = economy.admin_add_hardcore_hp(bot, user_id, max(1, round(percent * cap)))
            gained_total += after - before
        value_after = economy.get_hardcore_hp(bot, user_id)
        remaining = inventory.get_item_count(bot, user_id, potion_key)
        return {
            "ok": True,
            "item": item,
            "qty": qty,
            "kind": kind,
            "gained": gained_total,
            "value_after": value_after,
            "cap": cap,
            "remaining": remaining,
        }

    elif kind == "heal_mana_percent":
        percent = use_effect["value"]
        from core import user_level
        gained_total = 0
        value_after, cap = user_level.get_mana(bot, user_id)
        for _ in range(qty):
            before, cap = user_level.get_mana(bot, user_id)
            value_after, cap = user_level.admin_add_mana(bot, user_id, max(1, round(percent * cap)))
            gained_total += value_after - before
        remaining = inventory.get_item_count(bot, user_id, potion_key)
        return {
            "ok": True,
            "item": item,
            "qty": qty,
            "kind": kind,
            "gained": gained_total,
            "value_after": value_after,
            "cap": cap,
            "remaining": remaining,
        }

    else:
        # Loại use_effect lạ/chưa hỗ trợ — hoàn lại vật tư vừa trừ thay vì để nó
        # "bốc hơi" mà không có tác dụng gì.
        inventory.add_item(bot, user_id, potion_key, qty)
        return {"ok": False, "reason": "invalid_item"}


# =================================================================
# 🕰️ KHÔI PHỤC TIẾN TRÌNH TẦNG — helper dùng chung để tra + tiêu hao ĐÚNG lúc (chỉ khi
# dọn sạch tầng thành công, KHÔNG phải lúc kích hoạt — xem use_supply_item() ở trên).
# =================================================================
def find_restore_item_for_floor(floor: int):
    """Tìm entry trong GUILD_SUPPLIES ứng với vật tư Khôi Phục Tầng `floor` (effect
    dạng "item" + use_effect.type == "babel_restore_floor" + đúng floor) — trả
    (item_key, item) hoặc (None, None) nếu chưa khai báo trong shop (VD lỡ thêm floor
    bên babel_tower.RESTORE_FLOORS mà quên thêm entry GUILD_SUPPLIES tương ứng). Quét
    động thay vì hard-code item_key, dùng CHUNG bởi use_supply_item() (gián tiếp qua
    babel_tower), consume_restore_item_on_floor_clear() ngay dưới đây, và
    cogs/babel_restore.py (lệnh xem trạng thái) — tránh lặp lại cùng 1 đoạn quét ở
    nhiều nơi rồi lệch nhau."""
    for key, item in GUILD_SUPPLIES.items():
        effect = item.get("effect", {})
        if effect.get("type") != "item":
            continue
        use_effect = effect.get("use_effect", {})
        if use_effect.get("type") == "babel_restore_floor" and use_effect.get("floor") == floor:
            return key, item
    return None, None


def consume_restore_item_on_floor_clear(bot, user_id: int, floor: int) -> "str | None":
    """🆕 Gọi NGAY SAU khi core/babel_tower.py::complete_restore(bot, user_id, floor)
    trả True cho `user_id` (tức người này vừa DỌN SẠCH đúng tầng đang được Khôi Phục)
    — đây là lúc DUY NHẤT vật tư babel_restore_floor tương ứng thật sự bị trừ khỏi Túi
    Đồ. Trước đó (kích hoạt ở use_supply_item(), Toàn Diệt, bỏ dở giữa chừng...) item
    vẫn còn nguyên, xem docstring đầu file.

    Được gọi từ cogs/babel_party.py::babel_status() ngay trong nhánh `run.is_cleared()`
    cho từng thành viên có complete_restore() trả True.

    Trả về item_key vừa trừ, hoặc None nếu KHÔNG tìm thấy entry Kho Vật Tư khớp
    `floor` này (lỗi cấu hình — RESTORE_FLOORS có floor nhưng GUILD_SUPPLIES thiếu
    entry babel_restore_floor tương ứng; không trừ gì trong trường hợp này, tránh trừ
    nhầm/trừ hụt Túi Đồ vì không biết chắc item_key nào)."""
    item_key, item = find_restore_item_for_floor(floor)
    if item is None:
        return None
    inventory.remove_item(bot, user_id, inventory.potion_item_key(item_key), 1)
    return item_key


# =================================================================
# 🆕 [Admin] Cấp thẳng vật tư dạng "item" vào Túi Đồ 1 người, KHÔNG đụng Goll — dùng
# cho lệnh `!guildhall_cap_vat_tu` (cogs/guild_hall.py) khi cần bù đền/thưởng sự kiện,
# khác buy_supply() ở chỗ không trừ tiền và không nhét qua luồng mua bán bình thường.
# =================================================================
def admin_add_supply_item(bot, user_id: int, item_key: str, qty: int = 1) -> dict:
    """Cấp THẲNG `qty` vật tư dạng "item" (Bình Hồi Phục/Bình Ma Lực/Đồng Hồ Quả Quýt
    Thỏ Trắng...) vào Túi Đồ 1 người — KHÔNG trừ Goll. CHỈ áp dụng cho vật tư dạng
    "item" (effect.type == "item", tức loại có CẤT vào Túi Đồ) — 4 món ăn/uống gốc
    (hunger/thirst/both) áp hiệu ứng NGAY lúc mua, không có khái niệm "Túi Đồ" để cấp
    thẳng qua đây (muốn bù nhóm đó thì dùng core/hunger.py trực tiếp).

    Trả về:
        {"ok": False, "reason": "invalid_item"} — item_key không tồn tại.
        {"ok": False, "reason": "invalid_qty"} — qty <= 0.
        {"ok": False, "reason": "not_item_type"} — item tồn tại nhưng KHÔNG phải vật
            tư dạng "item" (VD lỡ gọi nhầm 1 trong 4 món ăn/uống gốc).
        {"ok": True, "item": dict, "qty": int, "stored_qty": int} — stored_qty = TỔNG
            số lượng đang có trong Túi Đồ SAU khi cấp, không phải riêng lần cấp này.
    """
    item = get_supply(item_key)
    if item is None:
        return {"ok": False, "reason": "invalid_item"}
    if qty <= 0:
        return {"ok": False, "reason": "invalid_qty"}
    if item["effect"].get("type") != "item":
        return {"ok": False, "reason": "not_item_type"}

    stored_qty = inventory.add_item(bot, user_id, inventory.potion_item_key(item_key), qty)
    return {"ok": True, "item": item, "qty": qty, "stored_qty": stored_qty}
