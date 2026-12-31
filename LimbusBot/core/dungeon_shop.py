"""core/dungeon_shop.py — Cost (tiền chung của tổ đội trong 1 lượt Dungeon) và Shop trước Tầng Boss.

Không import discord. Mỗi giao dịch trả (ok, thông báo); thất bại thì không trừ Cost, không đổi gì.
"""
import random

from core import dungeon_gift_engine as gifts
from core.status_effects import ensure_status
from data.dungeon_gifts_db import DUNGEON_GIFTS, FUSION_RECIPES, KEYWORDS, RARITY_ORDER, TIER_ROMAN

# ---- Cost nhận được ----
FLOOR_BASE, FLOOR_PER_LEVEL, PER_ENEMY, BOSS_BONUS = 100, 10, 10, 200
# ---- Giá ----
HEAL_ONE_COST, HEAL_ONE_PCT = 80, 50
HEAL_TEAM_COST, HEAL_TEAM_PCT = 180, 30
SP_ONE_COST, SP_ONE = 60, 25
SP_TEAM_COST, SP_TEAM = 140, 20
# Đổi hàng: giá = gốc + bước * số lần đã đổi trong Shop này (2 kiểu dùng chung bộ đếm).
REFRESH_COST, REFRESH_KEYWORD_COST, REFRESH_STEP = 50, 90, 30
OFFER_COUNT = 6
# Fusion (điểm theo wiki): điểm mỗi nguyên liệu và mốc điểm để ra từng bậc.
FUSION_POINTS = {"common": 3, "rare": 6, "epic": 10, "legendary": 15}
FUSION_THRESHOLDS = (("legendary", 20), ("epic", 12), ("rare", 6), ("common", 0))
SWAP_COST = 100
REVIVE_COST, REVIVE_PCT = 250, 100


def award_floor(run, logs: list) -> int:
    """Gọi khi vừa dọn sạch 1 Tầng (run.floor vẫn là Tầng vừa xong)."""
    if getattr(run, "is_event_encounter", False) or getattr(run, "event_tag", None) == "day_gieng":
        return 0
    enemies = sum(1 for e in run.enemies.values() if not e.get("is_boss_part"))
    amount = FLOOR_BASE + FLOOR_PER_LEVEL * run.floor + PER_ENEMY * enemies
    if run.floor % 5 == 0:
        amount += BOSS_BONUS
    run.cost = getattr(run, "cost", 0) + amount
    logs.append(f"💰 Tổ đội nhận **{amount} Cost** (đang có {run.cost}).")
    return amount


def is_shop_floor(run) -> bool:
    """Shop mở khi Tầng sắp vào là Tầng Boss."""
    return (
        run.floor % 5 == 0
        and not getattr(run, "is_apoc_encounter", False)
        and not getattr(run, "is_event_encounter", False)
        and getattr(run, "event_tag", None) != "day_gieng"
    )


def _roll_offers(run, keyword: str | None = None) -> list:
    """keyword=None: 3 theo Pack, 1 không hệ, 2 bất kỳ. Có keyword: tất cả đúng hệ đó."""
    pool = gifts.droppable()
    if keyword:
        return gifts.pick([k for k in pool if DUNGEON_GIFTS[k]["keyword"] == keyword], OFFER_COUNT)
    offers = gifts.pick([k for k in pool if DUNGEON_GIFTS[k]["keyword"] == getattr(run, "gift_pack", None)], 3)
    offers += gifts.pick([k for k in pool if DUNGEON_GIFTS[k]["keyword"] == "general" and k not in offers], 1)
    offers += gifts.pick([k for k in pool if k not in offers], OFFER_COUNT - len(offers))
    return offers


def open_shop(run) -> dict:
    """Đang mở sẵn thì giữ nguyên hàng."""
    if getattr(run, "shop", None):
        return run.shop
    run.shop = {"floor": run.floor, "offers": _roll_offers(run), "roster_changed": False, "refreshes": 0}
    return run.shop


def refresh_price(run, by_keyword: bool = False) -> int:
    used = (getattr(run, "shop", None) or {}).get("refreshes", 0)
    return (REFRESH_KEYWORD_COST if by_keyword else REFRESH_COST) + REFRESH_STEP * used


def refresh(run, keyword: str | None = None):
    shop = getattr(run, "shop", None)
    if not shop or (keyword and keyword not in KEYWORDS):
        return False, "Không đổi hàng được."
    ok, why = _pay(run, refresh_price(run, bool(keyword)))
    if not ok:
        return ok, why
    shop["offers"] = _roll_offers(run, keyword)
    shop["refreshes"] = shop.get("refreshes", 0) + 1
    return True, f"🔄 Đã đổi toàn bộ hàng{' theo hệ ' + KEYWORDS[keyword] if keyword else ''}."


def close_shop(run) -> None:
    changed = (getattr(run, "shop", None) or {}).get("roster_changed")
    run.shop = None
    if changed:   # có người mới sống lại / đổi ID -> Quái chọn lại hành động
        run.generate_ai_actions()


def _pay(run, price: int):
    if getattr(run, "cost", 0) < price:
        return False, f"Không đủ Cost (cần {price}, đang có {getattr(run, 'cost', 0)})."
    run.cost -= price
    return True, ""


def buy_gift(run, key: str):
    shop = getattr(run, "shop", None)
    if not shop or key not in shop["offers"]:
        return False, "Món này không còn bán."
    ok, why = _pay(run, DUNGEON_GIFTS[key]["cost"])
    if not ok:
        return ok, why
    shop["offers"].remove(key)
    return True, f"Đã mua **{gifts.received_text(key, gifts.obtain_gift(run, key))}**."


# ---- Bán & Fusion. Mỗi món có mã "gift:<key>" hoặc "bottle:<bậc>:<số thứ tự>". ----
def inventory_items(run) -> list:
    items = [f"gift:{k}" for k in getattr(run, "team_gifts", []) if k in DUNGEON_GIFTS]
    for rarity in RARITY_ORDER:
        items += [f"bottle:{rarity}:{i}" for i in range(getattr(run, "bottles", {}).get(rarity, 0))]
    return items


def item_rarity(item: str) -> str:
    kind, value = item.split(":")[:2]
    return DUNGEON_GIFTS[value]["rarity"] if kind == "gift" else value


def item_name(run, item: str) -> str:
    kind, value = item.split(":")[:2]
    return gifts.gift_title(run, value) if kind == "gift" else gifts.bottle_name(value)


def item_desc(run, item: str) -> str:
    kind, value = item.split(":")[:2]
    if kind == "gift":
        return gifts.gift_desc(run, value)
    return "Không có tác dụng. Dùng để bán hoặc làm nguyên liệu Fusion."


def sell_price(item: str) -> int:
    kind, value = item.split(":")[:2]
    return DUNGEON_GIFTS[value]["cost"] // 2 if kind == "gift" else gifts.BOTTLE_VALUE[value]


def _consume(run, item: str) -> None:
    kind, value = item.split(":")[:2]
    if kind == "gift":
        gifts.remove_gift(run, value)
    else:
        run.bottles[value] -= 1


def sell(run, item: str):
    if item not in inventory_items(run):
        return False, "Bạn không còn món này."
    name, price = item_name(run, item), sell_price(item)
    _consume(run, item)
    run.cost = getattr(run, "cost", 0) + price
    return True, f"Đã bán **{name}** được {price} Cost."


def find_recipe(materials) -> str | None:
    if any(not m.startswith("gift:") for m in materials):
        return None
    used = sorted(m.split(":")[1] for m in materials)
    return next((result for result, need in FUSION_RECIPES.items() if sorted(need) == used), None)


def fusion_preview(run, materials, keyword: str | None = None) -> dict:
    """{"error"} nếu chưa ghép được, {"recipe"} nếu đúng công thức, còn lại {"rarity", "pool"}."""
    owned = inventory_items(run)
    materials = list(materials)
    if not 2 <= len(materials) <= 3 or len(set(materials)) != len(materials) or any(m not in owned for m in materials):
        return {"error": "Chọn 2 hoặc 3 món đang sở hữu."}
    recipe = find_recipe(materials)
    if recipe:
        return {"recipe": recipe}
    ranks = [RARITY_ORDER.index(item_rarity(m)) for m in materials]
    points = sum(FUSION_POINTS[item_rarity(m)] for m in materials)
    rarity = next(r for r, need in FUSION_THRESHOLDS if points >= need)
    if min(ranks) == len(RARITY_ORDER) - 1:
        rarity = RARITY_ORDER[-1]   # toàn Bậc IV: đổi ra 1 món Bậc IV khác
    elif RARITY_ORDER.index(rarity) <= max(ranks):
        return {"error": f"Chưa đủ điểm ({points}) để lên trên Bậc {TIER_ROMAN[RARITY_ORDER[max(ranks)]]}. Thêm hoặc đổi nguyên liệu."}
    if not keyword:
        return {"rarity": rarity, "points": points, "pool": None}
    have = set(getattr(run, "team_gifts", []))
    pool = [k for k in gifts.droppable() if k not in have
            and DUNGEON_GIFTS[k]["rarity"] == rarity and DUNGEON_GIFTS[k]["keyword"] == keyword]
    if not pool:
        return {"error": f"Không còn Gift {KEYWORDS[keyword]} Bậc {TIER_ROMAN[rarity]} nào chưa có. Chọn hệ khác."}
    return {"rarity": rarity, "points": points, "pool": pool}


def fuse(run, materials, keyword: str | None = None):
    """Miễn phí: mất nguyên liệu, nhận 1 Gift mới."""
    preview = fusion_preview(run, materials, keyword)
    if "error" in preview:
        return False, preview["error"]
    if "recipe" not in preview and preview["pool"] is None:
        return False, "Hãy chọn hệ cho thành phẩm."
    result = preview.get("recipe") or random.choice(preview["pool"])
    names = " + ".join(item_name(run, m) for m in materials)
    for m in materials:
        _consume(run, m)
    got = gifts.received_text(result, gifts.obtain_gift(run, result))
    d = DUNGEON_GIFTS[result]
    return True, f"⚗️ {names} → **{got}** (Bậc {TIER_ROMAN[d['rarity']]}): {d['desc']}"


def upgrade_price(run, key: str) -> int:
    return DUNGEON_GIFTS[key]["cost"] * (2 + gifts.gift_level(run, key)) // 4   # 50% rồi 75% giá gốc


def upgradable(run) -> list:
    return [k for k in getattr(run, "team_gifts", []) if DUNGEON_GIFTS.get(k, {}).get("rules")
            and gifts.gift_level(run, k) < gifts.MAX_GIFT_LEVEL]


def upgrade(run, key: str):
    if key not in upgradable(run):
        return False, "Gift này không nâng cấp được nữa."
    ok, why = _pay(run, upgrade_price(run, key))
    if not ok:
        return ok, why
    gifts.upgrade_gift(run, key)
    return True, f"Đã nâng cấp thành **{gifts.gift_title(run, key)}**."


def _living(run, uids=None) -> list:
    return [p for uid, p in run.players.items() if p["hp"] > 0 and (uids is None or uid in uids)]


def _heal_price(run, targets, price: int, pct: int):
    hurt = [p for p in targets if p["hp"] < p["max_hp"]]
    if not hurt:
        return False, "Không ai cần hồi máu."
    ok, why = _pay(run, price)
    if not ok:
        return ok, why
    for p in hurt:
        p["hp"] = min(p["max_hp"], p["hp"] + max(1, p["max_hp"] * pct // 100))
    return True, "❤️ " + ", ".join(f"{p['name']} {p['hp']}/{p['max_hp']} HP" for p in hurt)


def heal_one(run, uid):
    return _heal_price(run, _living(run, {uid}), HEAL_ONE_COST, HEAL_ONE_PCT)


def heal_team(run):
    return _heal_price(run, _living(run), HEAL_TEAM_COST, HEAL_TEAM_PCT)


def _sanity(run, targets, price: int, amount: int):
    low = [p for p in targets if p.get("corroded") or p.get("sanity", 0) < gifts.SANITY_MAX]
    if not low:
        return False, "Không ai cần hồi SP."
    ok, why = _pay(run, price)
    if not ok:
        return ok, why
    for p in low:
        p["sanity"] = min(gifts.SANITY_MAX, p.get("sanity", 0) + amount)
        p["corroded"] = False   # mua SP ở Shop = thanh tẩy Ăn Mòn
    return True, "🧠 " + ", ".join(f"{p['name']} {p['sanity']} SP" for p in low)


def sanity_one(run, uid):
    return _sanity(run, _living(run, {uid}), SP_ONE_COST, SP_ONE)


def sanity_team(run):
    return _sanity(run, _living(run), SP_TEAM_COST, SP_TEAM)


def _rebuild(run, uid, equip_key: str) -> dict:
    old = run.players[uid]
    new = run._build_player_entry({"id": uid, "name": old["name"], "equip_key": equip_key})
    ensure_status(new)
    run.players[uid] = new
    run.rien_player_sync()
    if getattr(run, "shop", None):
        run.shop["roster_changed"] = True
    return new


def revive(run, uid):
    p = run.players.get(uid)
    if p is None or p["hp"] > 0:
        return False, "Người này chưa gục."
    ok, why = _pay(run, REVIVE_COST)
    if not ok:
        return ok, why
    new = _rebuild(run, uid, p["equip_key"])
    new["hp"] = max(1, new["max_hp"] * REVIVE_PCT // 100)
    return True, f"✨ **{new['name']}** sống lại với {new['hp']}/{new['max_hp']} HP."


def swap_identity(run, uid, equip_key: str):
    """Đổi ID trong lượt này, giữ % HP và SP. Người đã gục phải hồi sinh trước."""
    p = run.players.get(uid)
    if p is None or p["hp"] <= 0:
        return False, "Phải còn sống mới đổi ID được."
    if p["equip_key"] == equip_key:
        return False, "Bạn đang dùng đúng ID này. Hãy `/equip` ID khác rồi bấm lại."
    ok, why = _pay(run, SWAP_COST)
    if not ok:
        return ok, why
    ratio = min(1.0, p["hp"] / max(1, p["max_hp"]))
    new = _rebuild(run, uid, equip_key)
    new["hp"] = max(1, int(new["max_hp"] * ratio))
    new["sanity"] = p.get("sanity", 0)
    return True, f"🔁 **{new['name']}** đổi sang **{new['identity'].name}** ({new['hp']}/{new['max_hp']} HP)."
