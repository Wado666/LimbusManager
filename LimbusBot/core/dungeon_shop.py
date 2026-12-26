"""core/dungeon_shop.py — Cost (tiền chung của tổ đội trong 1 lượt Dungeon) và Shop trước Tầng Boss.

Không import discord. Mỗi giao dịch trả (ok, thông báo); thất bại thì không trừ Cost, không đổi gì.
"""
import random

from core import dungeon_gift_engine as gifts
from core.status_effects import ensure_status
from data.dungeon_gifts_db import DUNGEON_GIFTS, RARITY_ORDER

# ---- Cost nhận được ----
FLOOR_BASE, FLOOR_PER_LEVEL, PER_ENEMY, BOSS_BONUS = 100, 10, 10, 200
# ---- Giá ----
HEAL_ONE_COST, HEAL_ONE_PCT = 80, 50
HEAL_TEAM_COST, HEAL_TEAM_PCT = 180, 30
SP_ONE_COST, SP_ONE = 60, 25
SP_TEAM_COST, SP_TEAM = 140, 20
FUSION_COST = 100
SWAP_COST = 100
REVIVE_COST, REVIVE_PCT = 250, 100


def award_floor(run, logs: list) -> int:
    """Gọi khi vừa dọn sạch 1 Tầng (run.floor vẫn là Tầng vừa xong)."""
    enemies = sum(1 for e in run.enemies.values() if not e.get("is_boss_part"))
    amount = FLOOR_BASE + FLOOR_PER_LEVEL * run.floor + PER_ENEMY * enemies
    if run.floor % 5 == 0:
        amount += BOSS_BONUS
    run.cost = getattr(run, "cost", 0) + amount
    logs.append(f"💰 Tổ đội nhận **{amount} Cost** (đang có {run.cost}).")
    return amount


def is_shop_floor(run) -> bool:
    """Shop mở khi Tầng sắp vào là Tầng Boss."""
    return run.floor % 5 == 0 and not getattr(run, "is_apoc_encounter", False)


def _pick(pool: list, count: int) -> list:
    pool, picked = list(pool), []
    while pool and len(picked) < count:
        k = random.choices(pool, weights=[gifts.RARITY_WEIGHTS[DUNGEON_GIFTS[x]["rarity"]] for x in pool], k=1)[0]
        pool.remove(k)
        picked.append(k)
    return picked


def open_shop(run) -> dict:
    """6 món: 3 theo Pack, 2 bất kỳ, 1 không hệ. Đang mở sẵn thì giữ nguyên hàng."""
    if getattr(run, "shop", None):
        return run.shop
    left = [k for k in DUNGEON_GIFTS if k not in getattr(run, "team_gifts", [])]
    offers = _pick([k for k in left if DUNGEON_GIFTS[k]["keyword"] == getattr(run, "gift_pack", None)], 3)
    offers += _pick([k for k in left if DUNGEON_GIFTS[k]["keyword"] == "general" and k not in offers], 1)
    offers += _pick([k for k in left if k not in offers], 6 - len(offers))
    run.shop = {"floor": run.floor, "offers": offers, "roster_changed": False}
    return run.shop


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
    if not shop or key not in shop["offers"] or gifts.has_gift(run, key):
        return False, "Món này không còn bán."
    ok, why = _pay(run, DUNGEON_GIFTS[key]["cost"])
    if not ok:
        return ok, why
    shop["offers"].remove(key)
    gifts.add_specific_gift(run, key)
    return True, f"Đã mua **{DUNGEON_GIFTS[key]['name']}**."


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


def fuse(run, first: str, second: str):
    """2 Gift -> 1 Gift cao hơn 1 bậc (tối đa Legendary). Cùng hệ thì ra đúng hệ, khác hệ thì 1 trong 2."""
    owned = getattr(run, "team_gifts", [])
    if first == second or any(k not in owned or k not in DUNGEON_GIFTS for k in (first, second)):
        return False, "Cần 2 Gift khác nhau đang sở hữu."
    ranks = [RARITY_ORDER.index(DUNGEON_GIFTS[k]["rarity"]) for k in (first, second)]
    if min(ranks) == len(RARITY_ORDER) - 1:
        return False, "Hai Gift Legendary không fusion được."
    rarity = RARITY_ORDER[min(max(ranks) + 1, len(RARITY_ORDER) - 1)]
    keywords = {DUNGEON_GIFTS[k]["keyword"] for k in (first, second)}
    pool = [k for k in DUNGEON_GIFTS if k not in owned and DUNGEON_GIFTS[k]["rarity"] == rarity]
    pool = [k for k in pool if DUNGEON_GIFTS[k]["keyword"] in keywords] or pool
    if not pool:
        return False, "Không còn Gift nào ở bậc này."
    ok, why = _pay(run, FUSION_COST)
    if not ok:
        return ok, why
    result = random.choice(pool)
    gifts.remove_gift(run, first)
    gifts.remove_gift(run, second)
    gifts.add_specific_gift(run, result)
    return True, f"⚗️ {DUNGEON_GIFTS[first]['name']} + {DUNGEON_GIFTS[second]['name']} → **{DUNGEON_GIFTS[result]['name']}**."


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
