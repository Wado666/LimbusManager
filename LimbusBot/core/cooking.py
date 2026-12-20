"""core/cooking.py

Logic THUẦN (KHÔNG import discord) cho hệ NẤU ĂN + NHIỄM MA LỰC (Bệnh Ma Thạch).

===================================================================
LUỒNG TỔNG QUÁT
===================================================================
1. NẤU (cook()): dùng Nguyên Liệu Quái Vật trong Kho (core/monster_materials.py) theo công
   thức data/recipes.py -> món ăn cất vào Túi Đồ (`food:che_bien:<recipe_key>`, dùng chung
   /dung, /dut, /tui_do_an của cogs/tavern.py). Nguyên liệu càng đậm ma lực thì mỗi phần
   ăn ra càng dễ NHIỄM (đánh dấu ẨN — người chơi không thấy, chỉ ăn vào mới biết).
2. CHUỘT PHÁ KHO (tick_storage()): giữ Nguyên Liệu lâu ngày -> chuột kéo tới, làm nhiễm dần
   các món ăn đang cất. Tính lazily theo giờ thật (giống core/hunger.py), không cần task loop.
3. ĂN (on_eat()): mỗi phần ăn nhiễm (món nấu nhiễm, HOẶC món quán trúng tỉ lệ nhiễm CỐ
   ĐỊNH) cộng điểm vào thanh TÍCH TỤ MA LỰC của người ăn, nhân hệ số thể trạng (mang thai
   cao nhất > đang bệnh/yếu > khoẻ mạnh). Thanh đầy -> BỊ NHIỄM và bước vào giai đoạn Ủ BỆNH
   (bước 4) — chưa phát bệnh ngay. Đã bệnh mà ăn nhiễm tiếp -> bệnh nặng thêm.
   Thanh tự tan dần theo giờ thật — chỉ ăn ngoài/ăn nhiễm QUÁ NHIỀU trong thời gian ngắn mới
   đầy.
4. Ủ BỆNH (start_incubation()/tick_incubation()): nhiễm rồi đợi INCUBATION_SERVER_DAYS (14
   ngày SERVER, core/game_time.py — 1 ngày thật = 4.5 ngày server, ≈ 3.1 ngày thật) mới phát
   Bệnh Ma Thạch (data/injury_status.py::mana_petrification, mức độ chốt sẵn từ lúc nhiễm).
   Trong lúc ủ, người chơi KHÔNG được báo thẳng là mình bệnh — chỉ có dấu hiệu mơ hồ ở nửa
   sau (incubation_stage() -> state "taint_warn"/"taint_critical", data/vitals_warnings.py).
   Tính lazily theo giờ thật mỗi lần đọc, không cần task loop (giống core/hunger.py).

STATE trên `bot` (persist qua core/storage.py):
    bot.player_mana_taint     : dict[user_id, {"level": float, "updated_at": epoch}]
    bot.player_tainted_dishes : dict[user_id, dict[recipe_key, int]]  — số phần NHIỄM ẨN
    bot.player_pregnant       : set[user_id]                          — cờ do Admin bật/tắt
    bot.material_rat_checked  : dict[user_id, epoch]                  — mốc tính chuột phá kho
    bot.player_mana_incubation: dict[user_id, {"infected_at": epoch, "severity": str}]
                                                                      — đang ủ bệnh Ma Thạch
"""
import random
import time

from core import economy
from core import game_time
from core import hunger  # noqa: F401  (giữ để nơi khác import chung nếu cần)
from core import injury_status
from core import inventory
from core import monster_materials as mm
from core import user_level
from data import recipes as rdata
from data.recipes import COOKING_SHOP_KEY

INJURY_KEY = "mana_petrification"
CALCIFICATION_KEY = "mana_calcification"
_SEV = ["mild", "moderate", "severe"]

# severity injury_status ("mild"|"moderate"|"severe") -> key hệ vitals ("nhe"|"vua"|"nang"|"da").
_SEVERITY_TO_DISEASE = {"mild": "nhe", "moderate": "vua", "severe": "nang"}


# =================================================================
# STATE THÔ
# =================================================================
def _taint_wallet(bot) -> dict:
    if not hasattr(bot, "player_mana_taint"):
        bot.player_mana_taint = {}
    return bot.player_mana_taint


def _tainted_dishes(bot) -> dict:
    if not hasattr(bot, "player_tainted_dishes"):
        bot.player_tainted_dishes = {}
    return bot.player_tainted_dishes


def _pregnant_set(bot) -> set:
    if not hasattr(bot, "player_pregnant"):
        bot.player_pregnant = set()
    return bot.player_pregnant


def _rat_checked(bot) -> dict:
    if not hasattr(bot, "material_rat_checked"):
        bot.material_rat_checked = {}
    return bot.material_rat_checked


def _incubation(bot) -> dict:
    if not hasattr(bot, "player_mana_incubation"):
        bot.player_mana_incubation = {}
    return bot.player_mana_incubation


def dish_item_key(recipe_key: str) -> str:
    """Key trong Túi Đồ — ĐÚNG định dạng `food:<shop_key>:<item_key>` của cogs/tavern.py."""
    return f"{inventory.FOOD_KEY_PREFIX}{COOKING_SHOP_KEY}:{recipe_key}"


# =================================================================
# MANG THAI (cờ do Admin đặt — bot không có cơ chế mang thai riêng)
# =================================================================
def is_pregnant(bot, user_id: int) -> bool:
    return user_id in _pregnant_set(bot)


def set_pregnant(bot, user_id: int, value: bool) -> None:
    if value:
        _pregnant_set(bot).add(user_id)
    else:
        _pregnant_set(bot).discard(user_id)


# =================================================================
# THANH TÍCH TỤ MA LỰC
# =================================================================
def get_taint(bot, user_id: int) -> float:
    """Mức tích tụ HIỆN TẠI (0-100) — tự tan theo giờ thật đã trôi qua."""
    wallet = _taint_wallet(bot)
    state = wallet.get(user_id)
    if not state:
        return 0.0
    now = time.time()
    hours = min(rdata.TAINT_MAX_OFFLINE_HOURS, max(0.0, (now - state.get("updated_at", now)) / 3600.0))
    level = max(0.0, state.get("level", 0.0) - hours * rdata.TAINT_DECAY_PER_HOUR)
    if level <= 0:
        wallet.pop(user_id, None)
        return 0.0
    state["level"], state["updated_at"] = level, now
    return level


def set_taint(bot, user_id: int, level: float) -> float:
    level = max(0.0, min(rdata.TAINT_METER_MAX, level))
    if level <= 0:
        _taint_wallet(bot).pop(user_id, None)
    else:
        _taint_wallet(bot)[user_id] = {"level": level, "updated_at": time.time()}
    return level


def add_taint(bot, user_id: int, amount: float) -> float:
    return set_taint(bot, user_id, get_taint(bot, user_id) + amount)


def taint_label(level: float) -> str:
    """Nhãn MƠ HỒ (không lộ con số) — người chơi chỉ cảm nhận được, không đo chính xác."""
    if level < 15:
        return "🟢 Ổn định — không thấy gì bất thường."
    if level < 50:
        return "🟡 Ma lực trong người hơi tích tụ."
    if level < 75:
        return "🟠 Ma lực tích tụ đáng kể — nên tránh đồ ăn lạ."
    return "🔴 Ma lực dồn nén nặng nề — sắp phát bệnh!"


def vulnerability(bot, user_id: int) -> tuple[float, str]:
    """(hệ số nhân, nhãn) — mang thai CAO NHẤT, rồi người đang bệnh/bị thương/yếu, cuối là
    người khoẻ mạnh."""
    if is_pregnant(bot, user_id):
        return rdata.VULN_PREGNANT, "pregnant"
    ill = injury_status.has_any_injury(bot, user_id)
    if not ill:
        cap = economy.hardcore_hp_cap(bot, user_id)
        hp = economy.get_hardcore_hp(bot, user_id)
        ill = cap > 0 and (hp / cap) <= rdata.ILL_HP_RATIO
    return (rdata.VULN_ILL, "ill") if ill else (rdata.VULN_HEALTHY, "healthy")


# =================================================================
# Ủ BỆNH MA THẠCH — nhiễm rồi mới phát bệnh sau INCUBATION_SERVER_DAYS ngày server
# =================================================================
def start_incubation(bot, user_id: int, severity: str, now: float | None = None) -> None:
    """Đánh dấu `user_id` vừa BỊ NHIỄM — bắt đầu đếm thời gian ủ bệnh. `severity` (mức
    Bệnh Ma Thạch sẽ phát) được CHỐT NGAY LÚC NHIỄM (không roll lại lúc phát bệnh)."""
    if severity not in _SEV:
        severity = "mild"
    _incubation(bot)[user_id] = {"infected_at": now if now is not None else time.time(), "severity": severity}


def clear_incubation(bot, user_id: int) -> bool:
    """Gỡ ủ bệnh (Admin test / hồi phục kỳ diệu) — True nếu đang ủ và vừa gỡ."""
    return _incubation(bot).pop(user_id, None) is not None


def is_incubating(bot, user_id: int) -> bool:
    return user_id in _incubation(bot)


def incubation_progress(bot, user_id: int) -> float | None:
    """Tiến độ ủ bệnh 0.0-1.0+ (>= 1.0 = đã tới lúc phát bệnh) — None nếu KHÔNG đang ủ."""
    entry = _incubation(bot).get(user_id)
    if entry is None:
        return None
    elapsed = game_time.server_days_between(entry["infected_at"])
    return elapsed / rdata.INCUBATION_SERVER_DAYS


def incubation_stage(bot, user_id: int) -> str | None:
    """State cảnh báo tương ứng giai đoạn ủ bệnh HIỆN TẠI (key trong data/vitals_warnings.py):
        None              — không ủ bệnh, HOẶC còn ở giai đoạn im lặng (chưa có dấu hiệu gì).
        "taint_warn"      — dấu hiệu nhẹ, mơ hồ (mệt mỏi, ù tai...).
        "taint_critical"  — dấu hiệu rõ rệt, sắp phát bệnh.
    Chỉ ĐỌC — không kích hoạt phát bệnh (việc đó của tick_incubation())."""
    progress = incubation_progress(bot, user_id)
    if progress is None or progress < rdata.INCUBATION_SILENT_UNTIL:
        return None
    return "taint_critical" if progress >= rdata.INCUBATION_LATE_FROM else "taint_warn"


def tick_incubation(bot, user_id: int) -> str | None:
    """Nếu ủ bệnh ĐÃ ĐỦ thời gian -> PHÁT BỆNH: gắn Bệnh Ma Thạch (mức đã chốt lúc nhiễm), gỡ
    ủ bệnh, trả về severity vừa gắn. Trả None nếu không ủ hoặc chưa đủ giờ. An toàn gọi lặp
    (idempotent) — gọi mỗi lần đọc trạng thái (get_disease_severity())."""
    entry = _incubation(bot).get(user_id)
    if entry is None:
        return None
    progress = incubation_progress(bot, user_id)
    if progress is None or progress < 1.0:
        return None
    severity = entry.get("severity", "mild")
    _incubation(bot).pop(user_id, None)
    injury_status.apply_injury(bot, user_id, INJURY_KEY, severity)
    return severity


def incubation_info(bot, user_id: int) -> dict | None:
    """Thông tin cho ADMIN xem (chỉ đọc) — None nếu không ủ bệnh."""
    progress = incubation_progress(bot, user_id)
    if progress is None:
        return None
    entry = _incubation(bot)[user_id]
    total = rdata.INCUBATION_SERVER_DAYS
    days_left = max(0.0, total * (1.0 - progress))
    return {
        "days_elapsed": min(total, total * progress), "days_total": total,
        "real_hours_left": game_time.real_seconds_for_server_days(days_left) / 3600.0,
        "severity": entry.get("severity", "mild"),
        "stage": incubation_stage(bot, user_id) or ("onset_pending" if progress >= 1.0 else "silent"),
    }


def divine_cure(bot, user_id: int) -> list[str]:
    """MA THUẬT GIẢI ĐỘC THẦN CẤP — cách CHỮA DUY NHẤT cho Bệnh Ma Thạch giai đoạn cuối. Theo
    nguyên tác Mushoku Tensei: bệnh này chỉ chữa được bằng giải độc cấp Thần, mọi ma thuật
    trung/cao cấp (= thủ thuật Bác Sĩ, data/injury_status.py::hut_ma_luc) chỉ còn tác dụng
    khi bệnh MỚI ở mức Nhẹ. Từ mức Vừa ("bắt đầu kết tinh") trở đi — kể cả Hoá Đá — là BỆNH
    NAN Y, Bác Sĩ hoàn toàn bó tay (core/injury_status.py::treatment_incurable_for()).

    Gỡ SẠCH: ủ bệnh + Bệnh Ma Thạch (mọi mức) + Hoá Đá + thanh tích tụ về 0. KHÔNG hồi Sinh
    Mệnh Tuần, KHÔNG cứu được người đã chết (hp <= 0). Trả về danh sách thứ vừa gỡ, rỗng nếu
    người đó vốn khoẻ. Hiện chỉ Admin gọi (`!giai_doc_than_cap`, cogs/cooking.py) — sau này
    có nguồn Thần cấp khác (kỹ năng thần thánh, NPC Thánh quốc...) thì gọi thẳng hàm này."""
    cleared: list[str] = []
    if clear_incubation(bot, user_id):
        cleared.append("ủ bệnh")
    store = getattr(bot, "player_injuries", {}).get(user_id, {})
    for key, label in ((CALCIFICATION_KEY, "Hoá Đá Ma Thạch"), (INJURY_KEY, "Bệnh Ma Thạch")):
        if store.pop(key, None) is not None:
            cleared.append(label)
    if get_taint(bot, user_id) > 0:
        set_taint(bot, user_id, 0)
        cleared.append("ma lực tích tụ")
    return cleared


def get_disease_severity(bot, user_id: int) -> str | None:
    """Mức Bệnh Ma Thạch ĐÃ PHÁT của `user_id` theo key hệ cảnh báo thể trạng — "nhe"|"vua"|
    "nang"|"da"|None (khoẻ, hoặc mới chỉ đang ủ bệnh). ĐÂY LÀ HÀM core/vitals_warning.py::
    _safe_disease_severity() gọi. Đọc hàm này cũng là lúc ủ bệnh đủ giờ sẽ tự PHÁT BỆNH."""
    tick_incubation(bot, user_id)
    active = injury_status.get_active_injuries(bot, user_id)
    if CALCIFICATION_KEY in active:
        return "da"
    entry = active.get(INJURY_KEY)
    if entry is not None:
        return _SEVERITY_TO_DISEASE.get(entry.get("severity", "mild"), "nhe")
    return None


# =================================================================
# NẤU
# =================================================================
def _dish_stock(bot, user_id: int) -> dict[str, int]:
    """{recipe_key: số phần đang cất} — chỉ món tự nấu."""
    prefix = f"{inventory.FOOD_KEY_PREFIX}{COOKING_SHOP_KEY}:"
    return {
        key[len(prefix):]: n
        for key, n in inventory.get_inventory(bot, user_id).items()
        if key.startswith(prefix) and n > 0
    }


def cook(bot, user_id: int, recipe_key: str, qty: int = 1, rng: "random.Random | None" = None) -> dict:
    """Nấu `qty` lần công thức `recipe_key`. Trả về:
        {"ok": False, "reason": "invalid_recipe"|"invalid_qty"}
        {"ok": False, "reason": "missing", "missing": {material_key: (cần, có)}}
        {"ok": True, "recipe", "produced", "tainted", "concentration", "taint_chance", "stock"}
      (`tainted` chỉ để test/log — Cog KHÔNG được hiện cho người chơi, món nhiễm phải ẩn.)"""
    r = rng or random
    recipe = rdata.get_recipe(recipe_key)
    if recipe is None:
        return {"ok": False, "reason": "invalid_recipe"}
    if qty <= 0:
        return {"ok": False, "reason": "invalid_qty"}

    tick_storage(bot, user_id, r)  # chuột có thể phá kho TRƯỚC khi nấu.

    need = {mk: n * qty for mk, n in recipe["ingredients"].items()}
    missing = {}
    for mk, n in need.items():
        have = mm.get_material_count(bot, user_id, mk)
        if have < n:
            missing[mk] = (n, have)
    if missing:
        return {"ok": False, "reason": "missing", "missing": missing}

    for mk, n in need.items():
        mm.remove_material(bot, user_id, mk, n)

    conc = rdata.mixture_concentration(recipe["ingredients"])
    chance = rdata.cook_taint_chance(conc)
    produced = recipe["yield"] * qty
    tainted = sum(1 for _ in range(produced) if r.random() < chance)

    stock = inventory.add_item(bot, user_id, dish_item_key(recipe_key), produced)
    if tainted:
        per_user = _tainted_dishes(bot).setdefault(user_id, {})
        per_user[recipe_key] = per_user.get(recipe_key, 0) + tainted

    return {
        "ok": True, "recipe": recipe, "produced": produced, "tainted": tainted,
        "concentration": conc, "taint_chance": chance, "stock": stock,
    }


# =================================================================
# CHUỘT PHÁ KHO
# =================================================================
def tick_storage(bot, user_id: int, rng: "random.Random | None" = None) -> int:
    """Chốt phần giờ thật đã trôi qua kể từ lần kiểm tra trước: nếu người này đang giữ
    Nguyên Liệu trong Kho, mỗi giờ có xác suất chuột kéo tới làm nhiễm 1 phần món ăn đang
    cất. Trả về số phần vừa bị làm nhiễm. Gọi được LẶP LẠI an toàn (chỉ tính phần giờ
    nguyên chưa tính)."""
    r = rng or random
    now = time.time()
    checked = _rat_checked(bot)
    last = checked.get(user_id)
    total_materials = sum(mm.get_materials(bot, user_id).values())

    if last is None or total_materials <= 0:
        checked[user_id] = now  # chưa có kho / kho trống -> chưa có chuột, đồng hồ chạy lại từ giờ.
        return 0

    hours = (now - last) / 3600.0
    whole = int(min(hours, rdata.RAT_MAX_HOURS))
    if whole <= 0:
        return 0
    checked[user_id] = now if hours > rdata.RAT_MAX_HOURS else last + whole * 3600.0

    p = min(0.5, rdata.RAT_BASE_PER_HOUR + rdata.RAT_PER_MATERIAL * min(total_materials, rdata.RAT_MATERIAL_CAP))
    events = sum(1 for _ in range(whole) if r.random() < p)
    if events <= 0:
        return 0

    per_user = _tainted_dishes(bot).setdefault(user_id, {})
    stock = _dish_stock(bot, user_id)
    applied = 0
    for _ in range(events):
        clean = {rk: n - per_user.get(rk, 0) for rk, n in stock.items() if n - per_user.get(rk, 0) > 0}
        if not clean:
            break
        rk = r.choices(list(clean), weights=list(clean.values()))[0]
        per_user[rk] = per_user.get(rk, 0) + 1
        applied += 1
    return applied


# =================================================================
# ĂN
# =================================================================
def _bump(sev: str) -> str:
    return _SEV[min(len(_SEV) - 1, _SEV.index(sev) + 1)]


def on_eat(bot, eater_id: int, owner_id: int, shop_key: str, item_key: str, qty: int,
           stock_before: int, rng: "random.Random | None" = None) -> dict:
    """Gọi SAU khi Cog đã trừ món khỏi Túi Đồ `owner_id` và cộng Đói/Khát cho `eater_id`
    (2 người khác nhau khi /dut). `stock_before` = số phần `owner_id` đang có TRƯỚC khi trừ.

    Trả về event dict cho Cog hiển thị qua eat_event_fields(): {"tainted_units", "taint_gain",
    "taint_level", "vuln", "mana_restored", "infected", "escalated", "warn"}."""
    r = rng or random
    mult, vuln = vulnerability(bot, eater_id)
    ev = {
        "qty": qty, "is_cooked": shop_key == COOKING_SHOP_KEY, "tainted_units": 0,
        "taint_gain": 0.0, "taint_level": get_taint(bot, eater_id), "vuln": vuln,
        "mana_restored": 0, "infected": None, "escalated": None, "warn": None,
        "incubating": False,  # True = VỪA bị nhiễm, bắt đầu ủ bệnh (KHÔNG lộ là đã nhiễm).
    }
    gain = 0.0

    if shop_key == COOKING_SHOP_KEY:
        tick_storage(bot, owner_id, r)
        per_user = _tainted_dishes(bot).setdefault(owner_id, {})
        t = min(per_user.get(item_key, 0), stock_before)
        remaining, eaten_t = stock_before, 0
        for _ in range(min(qty, stock_before)):
            if remaining > 0 and r.random() < t / remaining:
                eaten_t += 1
                t -= 1
            remaining -= 1
        stock_after = max(0, stock_before - qty)
        left = min(t, stock_after)
        if left > 0:
            per_user[item_key] = left
        else:
            per_user.pop(item_key, None)
        ev["tainted_units"] = eaten_t
        gain = eaten_t * rdata.TAINTED_DISH_GAIN

        recipe = rdata.get_recipe(item_key)
        pct = (recipe or {}).get("mana_restore_percent", 0.0)
        if pct > 0:
            before, cap = user_level.get_mana(bot, eater_id)
            after, _cap = user_level.admin_add_mana(bot, eater_id, max(1, round(pct * qty * cap)))
            ev["mana_restored"] = max(0, after - before)
    else:
        contaminated = sum(1 for _ in range(qty) if r.random() < rdata.SHOP_FOOD_TAINT_CHANCE)
        ev["tainted_units"] = contaminated
        gain = contaminated * rdata.SHOP_FOOD_TAINT_GAIN

    gain *= mult
    ev["taint_gain"] = gain
    if gain <= 0:
        return ev

    before_level = get_taint(bot, eater_id)
    level = add_taint(bot, eater_id, gain)
    ev["taint_level"] = level
    for threshold in (50, 75):
        if before_level < threshold <= level < rdata.TAINT_METER_MAX:
            ev["warn"] = threshold

    if level >= rdata.TAINT_METER_MAX:
        active = injury_status.get_active_injuries(bot, eater_id)
        if CALCIFICATION_KEY in active:
            set_taint(bot, eater_id, 60)
        elif INJURY_KEY in active:
            new_sev = _bump(active[INJURY_KEY]["severity"])
            if new_sev != active[INJURY_KEY]["severity"]:
                injury_status.apply_injury(bot, eater_id, INJURY_KEY, new_sev)
                ev["escalated"] = new_sev
            set_taint(bot, eater_id, 60)
        elif is_incubating(bot, eater_id):
            # Đang ủ bệnh mà lại ăn nhiễm đầy thanh tiếp -> bệnh SẼ phát nặng hơn (thời gian ủ
            # KHÔNG đổi), người chơi vẫn không được báo gì.
            entry = _incubation(bot)[eater_id]
            entry["severity"] = _bump(entry.get("severity", "mild"))
            set_taint(bot, eater_id, 60)
        else:
            # ⚠️ Từ mức Vừa trở đi là BỆNH NAN Y (xem divine_cure()) — nên người mang thai (luôn
            # Vừa/Nặng) và ~40% người đang yếu/bệnh nhiễm là đã hết thuốc chữa ngay từ lúc phát.
            # Người khoẻ luôn khởi đầu ở mức Nhẹ (còn chữa được, tự nặng lên nếu bỏ mặc).
            if vuln == "pregnant":
                sev = "severe" if r.random() < 0.35 else "moderate"
            elif vuln == "ill":
                sev = "moderate" if r.random() < 0.40 else "mild"
            else:
                sev = "mild"
            start_incubation(bot, eater_id, sev)  # ⚠️ KHÔNG phát bệnh ngay — xem "4. Ủ BỆNH" ở docstring.
            ev["incubating"] = True
            set_taint(bot, eater_id, rdata.INCUBATION_TAINT_LEVEL)
        ev["taint_level"] = get_taint(bot, eater_id)
    return ev


def eat_event_fields(ev: dict | None, who: str = "") -> list[tuple[str, str]]:
    """[(tên_field, nội_dung)] để Cog nhét thẳng vào embed — rỗng nếu không có gì đáng nói.
    KHÔNG BAO GIỜ lộ số liệu chính xác (thanh tích tụ, phần nhiễm) — chỉ cảm giác."""
    if not ev:
        return []
    who_txt = f" ({who})" if who else ""
    fields: list[tuple[str, str]] = []
    if ev.get("mana_restored", 0) > 0:
        fields.append((f"🔷 Ma Lực{who_txt}", f"+{ev['mana_restored']} Mana"))
    if ev.get("is_cooked") and ev.get("tainted_units", 0) > 0:
        fields.append((f"😖 Vị Lạ{who_txt}", "Món này có vị ma lực nồng bất thường, cổ họng hơi rát và tê đầu lưỡi..."))
    if ev.get("incubating"):
        # Chỉ 1 thoáng khó chịu — CỐ Ý không nói "bệnh"/"nhiễm": ủ bệnh phải ẩn, người chơi chỉ
        # dần nhận ra qua các dấu hiệu ở giai đoạn muộn (state taint_warn/taint_critical).
        fields.append((
            f"😶‍🌫️ Rùng Mình{who_txt}",
            "Ma lực trong người dồn nén tới đỉnh rồi bỗng lắng xuống, như vừa nuốt trọn thứ gì đó "
            "không nên nuốt... Có lẽ chỉ là do bạn tưởng tượng.",
        ))
    elif ev.get("infected"):
        fields.append((
            f"💎 Bệnh Ma Thạch!{who_txt}",
            "Ma lực trong người dồn nén rồi kết tinh lại — cơ thể nặng trĩu, Mana chảy đi thấy rõ. "
            "Cần **Bác Sĩ** theo liệu trình `hut_ma_luc`, đừng bỏ mặc.",
        ))
    elif ev.get("escalated"):
        fields.append((f"💎 Bệnh Ma Thạch Nặng Thêm!{who_txt}", "Ăn thêm đồ nhiễm khiến bệnh trở nặng."))
    elif ev.get("warn"):
        fields.append((f"💎 Ma Lực Tích Tụ{who_txt}", taint_label(ev.get("taint_level", 0.0))))
    return fields
