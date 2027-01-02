"""Trạng thái và hiệu ứng của Kali - The Red Mist. Không import discord.

entity["kali"]: shin, turns, stamp, events (cutscene chờ phát), ego, done (đã bung E.G.O lần nào chưa), mist, stagger, down, dealt, fresh, retaliated, killed."""
import copy
import random

from data import kali_kit as K
from core.clash_bridge import COIN_UNBREAKABLE
from core.status_effects import ensure_status, queue_next_turn


def is_kali(e) -> bool:
    return bool(e) and (e.get("identity_key") or e.get("equip_key")) == K.KEY and not e.get("is_boss_part")


def state(e: dict) -> dict:
    return e.setdefault("kali", {"ego": False, "done": False, "mist": 0, "stagger": 0, "down": 0,
                                 "dealt": 0, "fresh": False, "retaliated": False, "killed": [],
                                 "shin": False, "turns": 0, "stamp": None, "events": []})


def in_ego(e) -> bool:
    return is_kali(e) and state(e)["ego"]


def pick_best_skill(e: dict, pool: list):
    """Chọn skill mạnh nhất còn sẵn sàng (ưu tiên Horizontal > Courage to Defend > CD > Weight > sát thương tối đa)."""
    if not pool:
        return None

    def _score(sk):
        name = getattr(sk, "name", "")
        d = K.SKILLS.get(name)
        is_horiz = 1 if name == K.HORIZONTAL else 0
        is_proto = 1 if name in K.PROTOCOL else 0
        if d:
            coins, base, coin, weight, cd, _t = d
            max_dmg = base + coin * coins
            return (is_horiz, is_proto, int(cd), int(weight), int(max_dmg))
        return (
            is_horiz,
            is_proto,
            int(getattr(sk, "cooldown", 0) or 0),
            1,
            int(getattr(sk, "dmg_max", 0) or 0) * max(1, int(getattr(sk, "dice", 1) or 1)),
        )

    return max(pool, key=_score)


def hp_floor(e: dict) -> int:
    """Wiki: HP không tụt dưới 50% cho tới khi E.G.O bung (1 lần)."""
    if not is_kali(e) or state(e)["done"] or not e.get("max_hp"):
        return 0
    return int(e["max_hp"] * K.EGO_HP)


def _base_identity(e: dict):
    from data.identities import IDENTITY_DB
    return IDENTITY_DB.get(K.KEY) or e.get("identity")


def apply_form(e: dict) -> None:
    """Bản sao Identity cho riêng entity này: đổi kháng và ảnh theo dạng, không đụng IDENTITY_DB."""
    base = _base_identity(e)
    if base is None:
        return
    if not state(e)["ego"]:
        url = K.IMG["shin_idle"]
        if state(e)["shin"] and url:
            ident = copy.copy(base)
            ident._image_url_raw = url
            e["identity"] = ident
        else:
            e["identity"] = base
        return
    ident = copy.copy(base)
    normal = random.choice(("Slash", "Pierce", "Blunt"))
    ident.resists = "\n".join(f"{t}: {'1.0' if t == normal else '0.5'}x" for t in ("Slash", "Pierce", "Blunt"))
    for kind, url in (getattr(base, "phase2_image_urls", None) or {}).items():
        if url:
            setattr(ident, "_image_url_raw" if kind == "idle" else f"_{kind}_image_url_raw", url)
    e["identity"] = ident


def _manifest(e: dict) -> str:
    s = state(e)
    _grant_shin(e)
    s.update(ego=True, done=True, fresh=True, stagger=0, down=0)
    s["events"].append("ego")
    apply_form(e)
    return f"🩸 **{e.get('name', 'Kali')}** — **E.G.O Manifested: The Red Mist**! Mở khoá Greater Split: Horizontal."


def _grant_shin(e: dict) -> str:
    s = state(e)
    if s["shin"]:
        return ""
    s["shin"] = True
    s["events"].append("shin")
    apply_form(e)
    return f"👁️ **{e.get('name', 'Kali')}** — **Shin (心) - The Red Mist**: +{K.SHIN_DMG:.0%} sát thương, Coin Power +{K.SHIN_COIN}"


def begin_turn(e: dict, stamp) -> tuple:
    """[Turn Start], 1 lần/lượt. Trả (log, cutscene chờ phát: "shin" / "ego")."""
    s, logs = state(e), []
    if s["stamp"] != stamp and e.get("hp", 0) > 0:
        s["stamp"] = stamp
        s["turns"] += 1
        ratio = e["hp"] / max(1, e.get("max_hp", e["hp"]))
        if (int(e.get("sanity", 0)) >= K.SHIN_SP or ratio <= K.SHIN_HP or s["turns"] >= K.SHIN_TURNS) and not s["shin"]:
            logs.append(_grant_shin(e))
    events, s["events"] = s["events"], []
    return logs, events


def image_for(e: dict, kind: str = "idle") -> str:
    s = state(e)
    if s["ego"]:
        return (getattr(e.get("identity"), "image_url", "") if kind == "idle" else K.EGO_IMG.get(kind)) or ""
    return (K.IMG["shin_idle"] if s["shin"] and kind == "idle" else "") or K.IMG.get(kind) or ""


def skill_image(e: dict, name: str) -> str:
    """Ảnh skill: skill_images nhập trên app > K.SKILL_IMG > "" (engine dùng ảnh Attack)."""
    try:
        from data.egos import EGO_DB
        url = ((EGO_DB.get(K.KEY) or {}).get("skill_images") or {}).get(name)
    except Exception:
        url = None
    return str(url or K.SKILL_IMG.get(name) or "").strip()


def damage_mult(e: dict) -> float:
    return 1.0 + K.SHIN_DMG if is_kali(e) and state(e)["shin"] else 1.0


def end_turn(players: dict, enemies: dict) -> list:
    logs = []
    for e in [*players.values(), *enemies.values()]:
        if not is_kali(e) or e.get("hp", 0) <= 0:
            continue
        s = state(e)
        if s["ego"]:
            if not s["fresh"] and s["dealt"] < K.DAMAGE_REQUIRED:
                s["stagger"] += K.STAGGER_STEP
                logs.append(f"💢 The Red Mist gây chưa đủ {K.DAMAGE_REQUIRED} sát thương: Stagger {min(100, s['stagger'])}/100")
            if s["stagger"] >= 100:
                s.update(ego=False, stagger=0, down=K.REGAIN_TURNS)
                apply_form(e)
                logs.append(f"😵 **{e.get('name', 'Kali')}** bị Stagger — mất E.G.O, hồi lại sau {K.REGAIN_TURNS} lượt")
            else:
                apply_form(e)   # kháng ngẫu nhiên mỗi lượt
        elif s["down"] > 0:
            s["down"] -= 1
            if s["down"] == 0:
                logs.append(_manifest(e))
                s["fresh"] = False
        elif not s["done"] and e["hp"] <= e.get("max_hp", e["hp"]) * K.EGO_HP:
            logs.append(_manifest(e))
        else:
            s["fresh"] = False
        if s["ego"]:
            normal = next((ln.split(":")[0] for ln in e["identity"].resists.splitlines() if "1.0x" in ln), "?")
            logs.append(f"🩸 Red Mist {s['mist']}/{K.MIST_CAP} · Kháng lượt sau: {normal} 1.0x, còn lại 0.5x")
        s.update(dealt=0, retaliated=False, fresh=False)
    return logs


def adjust_profile(e: dict, name, prof) -> None:
    if not is_kali(e) or name not in K.SKILLS:
        return
    prof.damage_type = K.SKILLS[name][5]
    s = state(e)
    if s["shin"]:
        prof.coin_power += K.SHIN_COIN
    if name.endswith(K.EGO_TAG):
        prof.coin_types = [COIN_UNBREAKABLE] * len(prof.coin_types)
    if s["ego"]:
        prof.base_power += K.EGO_BASE_POWER + K.MIST_POWER * s["mist"]


def _bleed(target: dict, n: int) -> None:
    st = ensure_status(target)
    st["bleed"] = st.get("bleed", 0) + n


def _cut_cooldowns(e: dict, used: str) -> None:
    cds = e.get("skill_cooldowns") or {}
    for k in cds:
        if k != used and cds[k] > 0:
            cds[k] -= 1


def _note_kill(dealer: dict, target: dict, logs: list) -> None:
    s = state(dealer)
    if not s["ego"] or id(target) in s["killed"]:
        return
    s["killed"].append(id(target))
    s["mist"] = min(K.MIST_CAP, s["mist"] + 1)
    logs.append(f"🩸 Red Mist +1 ({s['mist']}/{K.MIST_CAP})")


def _break_page(target: dict, turns: int, logs: list) -> None:
    """Phá 1 trang của mục tiêu = +CD một Skill ngẫu nhiên."""
    names = [sk.name for sk in (getattr(target.get("identity"), "skill_list", None) or [])]
    if not names:
        return
    lost = random.choice(names)
    cds = target.setdefault("skill_cooldowns", {})
    cds[lost] = cds.get(lost, 0) + turns
    logs.append(f"✂️ Phá trang **{lost}** của {target.get('name', '?')} (+{turns} CD)")


def after_attack(dealer: dict, act: dict, target: dict, coins: list, total: int,
                 foes: list, one_way: bool, allies: list = ()) -> list:
    """Gọi TRƯỚC khi engine trừ HP của target (target hp - total <= 0 = đòn này hạ)."""
    logs: list = []
    if is_kali(target) and target.get("hp", 0) > 0 and one_way and coins:   # Retaliate
        ts = state(target)
        if not ts["retaliated"]:
            ts["retaliated"] = True
            lo, hi, mult = K.RETALIATE
            dmg = int(random.randint(lo, hi) * mult)
            dealer["hp"] = max(1, dealer.get("hp", 1) - dmg)
            ts["dealt"] += dmg
            logs.append(f"⚔️ Retaliate: **{dealer.get('name', '?')}** nhận {dmg} sát thương Slash")
    name = act.get("skill_name")
    if not is_kali(dealer) or name not in K.SKILLS or not coins:
        return logs
    s, card, hits = state(dealer), K.base_name(name), len(coins)
    s["dealt"] += total
    killed = total > 0 and target.get("hp", 0) - total <= 0
    if card in (K.UPSTANDING, K.SPEAR, K.LEVEL) and total > 0:
        _cut_cooldowns(dealer, name)
        logs.append(f"♻️ {card}: các Skill khác -1 CD")
    ego_card = name.endswith(K.EGO_TAG)
    per_coin = K.EGO_BLEED_COIN.get(card, 0) if ego_card else (K.LEVEL_BLEED if card == K.LEVEL else 0)
    if per_coin:
        _bleed(target, per_coin * hits)
        logs.append(f"🩸 Bleed +{per_coin * hits}")
    first = not act.get("_kali_once")   # hiệu ứng "mỗi lần dùng skill", không nhân theo số mục tiêu
    act["_kali_once"] = True
    if name in K.PROTOCOL and first:
        status, n = K.PROTOCOL_DEBUFF[name]
        for foe in [f for f in foes if f.get("hp", 0) > 0][:K.SKILLS[name][3]]:
            queue_next_turn(ensure_status(foe), status, n)
        for a in allies:
            if a.get("hp", 0) > 0:
                st = ensure_status(a)
                st["shield"] = max(st.get("shield", 0), int(a.get("max_hp", a["hp"]) * K.PROTOCOL_SHIELD))
        logs.append(f"🛡️ Courage to Defend: {status.title()} +{n} lên địch, cả đội được Shield")
    if card == K.FOCUS and first:
        n = K.EGO_FOCUS_STRENGTH if ego_card else K.FOCUS_STRENGTH
        queue_next_turn(ensure_status(dealer), "power_up", n)
        logs.append(f"💪 Focus Spirit: Strength +{n} lượt sau")
    elif card == K.VERTICAL and first:
        _break_page(target, 2, logs)
        if ego_card:
            _bleed(target, K.VERTICAL_BLEED)
            logs.append(f"🩸 Bleed +{K.VERTICAL_BLEED}")
    elif name == K.HORIZONTAL and first:
        for foe in [f for f in foes if f.get("hp", 0) > 0][:7]:
            _bleed(foe, K.HORIZONTAL_BLEED)
            _break_page(foe, 1, logs)
        logs.append(f"🩸 Greater Split: Horizontal: Bleed +{K.HORIZONTAL_BLEED} lên mọi kẻ địch")
    if killed:
        _note_kill(dealer, target, logs)
        chain = K.ONRUSH_CHAIN[1 if ego_card else 0] if card == K.ONRUSH and first else 0
        hit = [target]
        for _ in range(chain):   # wiki: hạ mục tiêu thì dùng lại lên kẻ địch ngẫu nhiên
            others = [f for f in foes if f.get("hp", 0) > 0 and all(f is not h for h in hit)]
            if not others:
                break
            nxt = random.choice(others)
            hit.append(nxt)
            dies = nxt.get("hp", 0) - total <= 0
            if dies:
                _note_kill(dealer, nxt, logs)
            nxt["hp"] = max(hp_floor(nxt), nxt["hp"] - total)
            s["dealt"] += total
            logs.append(f"💨 Onrush lao tiếp: **{nxt.get('name', '?')}** nhận {total} sát thương")
            if not dies:
                break
    return logs


