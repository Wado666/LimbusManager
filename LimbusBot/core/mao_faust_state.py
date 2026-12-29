"""Cơ chế sâu của Mao Faust: Speed, Tianjiu Star's Blade, Cloudsplitting, Strider, Deathrite.
Không import discord. Speed theo Ô chỉ có ở Dungeon.

Giản lược so với game: "Rupture Count" không mô phỏng (riêng Deathrite [Haste] quy +1 Count thành +1 stack);
chưa có Assist Defense, Swiftfeet Protection, Support Passive."""
from data import mao_faust_kit as K
from core.status_effects import ensure_status, queue_next_turn


def is_mao(p: dict) -> bool:
    return (p.get("identity_key") or p.get("equip_key")) == K.KEY


def state(p: dict) -> dict:
    return p.setdefault("mao_state", {"tsb": 0, "strider": 0, "triggers": 0})


def badge(p: dict) -> str:
    """Dòng trạng thái gọn cho log trận."""
    s = state(p)
    cloud = " (Skill 3 → Cloudsplitting)" if s["tsb"] >= K.TSB_CLOUD else ""
    return (f"Tianjiu Star's Blade {s['tsb']}/{K.TSB_MAX}{cloud} · Strider {s['strider']}/{K.STRIDER_MAX}"
            f" · Haste {speed_bonus(p)}")


def _lookup_skill_image(label: str) -> str | None:
    """Tra URL ảnh/GIF theo tên trong EGO_DB[K.KEY]['skill_images'] hoặc synced/identities.json."""
    try:
        from data.egos import EGO_DB
        imgs = (EGO_DB.get(K.KEY) or {}).get("skill_images") or {}
        url = imgs.get(label)
        if isinstance(url, str) and url.strip():
            return url.strip()
        if isinstance(url, (list, tuple)):
            for item in url:
                if isinstance(item, str) and item.strip():
                    return item.strip()
    except Exception:
        pass
    try:
        import json
        from pathlib import Path
        id_json = Path(__file__).resolve().parent.parent / "data" / "synced" / "identities.json"
        if id_json.exists():
            data = json.loads(id_json.read_text(encoding="utf-8"))
            imgs = ((data.get(K.KEY) or {}).get("extra") or {}).get("skill_images") or {}
            url = imgs.get(label)
            if isinstance(url, str) and url.strip():
                return url.strip()
    except Exception:
        pass
    return None


def aura_image_url(p: dict) -> str | None:
    """Trả về GIF vòng xoay Tianjiu Star's Blade khi TSB >= 10."""
    if not is_mao(p):
        return None
    if state(p)["tsb"] >= K.TSB_CLOUD:
        return _lookup_skill_image("Tianjiu Star's Blade")
    return None


def effective_skill_image(p: dict, skill_name: str) -> str | None:
    """Trả về GIF skill (tự đổi S3 sang Cloudsplitting khi TSB >= 10)."""
    if not is_mao(p):
        return None
    if skill_name == K.S3 and state(p)["tsb"] >= K.TSB_CLOUD:
        return _lookup_skill_image(K.CLOUD) or _lookup_skill_image(K.S3)
    return _lookup_skill_image(skill_name)


def new_turn(p: dict) -> None:
    """Gọi ngay TRƯỚC promote_next_turn(): xử lý các hiệu ứng Turn End của lượt vừa xong."""
    p.pop("mao_decay", None)   # Mark of Decay hết ở Turn End
    if not is_mao(p):
        return
    s, st = state(p), ensure_status(p)
    if s["strider"] > 0:
        queue_next_turn(st, "haste", K.STRIDER_HASTE)
        s["strider"] -= 1
    if s["tsb"] >= K.TSB_CLOUD:
        queue_next_turn(st, "haste", 1)
    s["triggers"], s["s2_haste"] = 0, False


def take_aura_triggered(p: dict) -> bool:
    """Trả True đúng 1 lần khi Mao Faust vừa chạm mốc 10+ Tianjiu Star's Blade."""
    if not is_mao(p):
        return False
    return bool(state(p).pop("_aura_just_triggered", False))


def _mark_aura_if_crossed(s: dict, prev_tsb: int, logs: list) -> None:
    if prev_tsb < K.TSB_CLOUD <= s["tsb"]:
        s["_aura_just_triggered"] = True
        logs.append(f"🌪️ **Trạng thái Gió Lốc KÍCH HOẠT!** ({s['tsb']}/{K.TSB_MAX}) — Skill 3 → **{K.CLOUD}**")


def speed_bonus(p: dict) -> int:
    return int(ensure_status(p).get("haste", 0)) if is_mao(p) else 0


def adjust_profile(p: dict, act: dict, prof, target: dict, spd: int, tspd: int) -> None:
    """[Before Use]/[On Use]: chỉnh Base/Coin Power. Gọi 1 lần khi dựng profile của skill."""
    name = act.get("skill_name")
    if not is_mao(p) or name not in K.ALL:
        return
    s, st = state(p), ensure_status(p)
    diff = max(0, spd - tspd)
    rupture = ensure_status(target).get("rupture", 0)
    logs = act.setdefault("effect_logs", [])
    cloud = name == K.S3 and s["tsb"] >= K.TSB_CLOUD
    act["_mao"] = {"spd": spd, "diff": diff, "cloud": cloud}
    cp = bp = 0
    if name in (K.S1, K.S2) and diff >= 3:
        cp += 1
    if name == K.S3:
        cp += min(2, diff // 2)
        if cloud:
            cp += min(2, rupture // 10)
            logs.append(f"[Before Use] {K.CLOUD}")
            if spd >= K.FAST:
                p["poise"] = min(10, p.get("poise", 0) + 10)   # trần Poise của bot là 10
                logs.append("[On Use] +Poise")
        elif rupture >= 15:
            cp += 1
    if name == K.COUNTER:
        bp += min(2, diff // 2)
        prev_tsb = s["tsb"]
        s["tsb"] = min(K.TSB_MAX, s["tsb"] + 5)
        logs.append(f"[On Use] +5 Tianjiu Star's Blade ({s['tsb']}/{K.TSB_MAX})")
        _mark_aura_if_crossed(s, prev_tsb, logs)
    if name in (K.S3, K.COUNTER):
        s["strider"] = K.STRIDER_MAX
        logs.append(f"[On Use] Strider [Mao] {K.STRIDER_MAX}")
    if name == K.S2 and not s.get("s2_haste"):
        s["s2_haste"] = True
        queue_next_turn(st, "haste", 2)
        logs.append("[On Use] 2 Haste lượt sau")
    prof.coin_power += cp
    prof.base_power += bp
    if cp or bp:
        logs.append(f"[Speed/Rupture] Base {bp:+d}, Coin {cp:+d}")


def on_defense(p: dict, d: dict, prof, logs: list) -> None:
    """[On Use] khi Mao Faust dùng Block/Counter (It Shall be Done.) trong trận / !slots."""
    if not is_mao(p) or (d or {}).get("name") != K.COUNTER:
        return
    s = state(p)
    spd, tspd = p.get("_mao_speeds", (0, 0))
    diff = max(0, spd - tspd)
    bp = min(2, diff // 2)
    prof.base_power += bp
    prev_tsb = s["tsb"]
    s["tsb"] = min(K.TSB_MAX, s["tsb"] + 5)
    s["strider"] = K.STRIDER_MAX
    msg = f"🗡️ **{K.COUNTER}** — +5 Tianjiu Star's Blade ({s['tsb']}/{K.TSB_MAX}) · Strider [Mao] {K.STRIDER_MAX}"
    if bp:
        msg += f" · Base +{bp}"
    logs.append(msg)
    _mark_aura_if_crossed(s, prev_tsb, logs)


def damage_mult(p: dict, act: dict, target: dict) -> float:
    info = act.get("_mao")
    if not info:
        return 1.0
    name, diff = act.get("skill_name"), info["diff"]
    ts = ensure_status(target)
    bonus = min(0.10, 0.02 * diff)                       # passive Heishou Mutation
    if name == K.S2:
        bonus += min(0.50, diff * state(p)["tsb"] / 100)
        if target.get("mao_dr_haste", 0) or target.get("mao_dr_fissure", 0):
            bonus += 0.50
    if name == K.S3:
        bonus += min(0.50, diff * ts.get("rupture", 0) / 100)
    if target.get("mao_decay"):
        bonus += 0.10
    return 1.0 + bonus


def coin_bonus(act: dict, coin_no: int) -> float:
    """Xu 3 của Skill 3/Cloudsplitting: +30% khi 10+ Speed."""
    info = act.get("_mao")
    if info and act.get("skill_name") == K.S3 and coin_no == 3 and info["spd"] >= K.FAST:
        return 0.30
    return 0.0


def reuse_for(act: dict):
    info = act.get("_mao")
    if info and info["spd"] >= K.FAST:
        return K.REUSE.get(act.get("skill_name"))
    return None


def _gain_tsb(s: dict) -> None:
    if s["triggers"] < K.TSB_TRIGGERS_PER_TURN:
        s["triggers"] += 1
        s["tsb"] = min(K.TSB_MAX, s["tsb"] + 2)   # +1 đồng minh kích Deathrite, +1 vì là chính mình


def after_attack(p: dict, act: dict, target: dict, coins: list) -> list[str]:
    """[On Hit] theo từng xu: kích Deathrite, gắn Deathrite; [Attack End] tiêu TSB."""
    info = act.get("_mao")
    if not info:
        return []
    name, s, ts, logs = act.get("skill_name"), state(p), ensure_status(target), []
    prev_tsb = s["tsb"]
    seen = set()
    for c in coins:
        no = c["coin_index"] + 1
        reused, _ = no in seen, seen.add(no)
        for key in ("mao_dr_fissure", "mao_dr_haste"):
            if not target.get(key) or ts.get("rupture", 0) <= 0:
                continue
            if key == "mao_dr_haste" and info["spd"] < K.FAST:
                continue
            target[key] -= 1
            _gain_tsb(s)
            if key == "mao_dr_fissure":
                queue_next_turn(ts, "bind", 1)
            else:
                ts["rupture"] += 1
            if target[key] == 0:
                dmg = ts["rupture"]
                target["hp"] = max(1, target["hp"] - dmg)   # không kết liễu, tránh xuyên mốc đổi Phase của boss
                logs.append(f"☠️ Deathrite nổ: {dmg} sát thương")
                if key == "mao_dr_fissure":
                    target["mao_decay"] = True
        if name == K.S3:   # gắn mới (không cộng thêm nếu đang có)
            wants_haste = (no == 1) or (no == 3 and reused)
            if wants_haste and not target.get("mao_dr_haste"):
                target["mao_dr_haste"] = K.DEATHRITE_STACK
                logs.append("Gây Deathrite [Haste]")
            if info["cloud"] and wants_haste and not target.get("mao_dr_fissure"):
                target["mao_dr_fissure"] = K.DEATHRITE_STACK
                logs.append("Gây Deathrite [Fissure]")
    if info["cloud"] and not act.get("_mao_spent"):
        act["_mao_spent"] = True
        s["tsb"] = max(0, s["tsb"] - K.TSB_CLOUD)
        logs.append(f"🌬️ Tiêu **10 Tianjiu Star's Blade** ({s['tsb']}/{K.TSB_MAX}) sau {K.CLOUD}")
    elif prev_tsb < K.TSB_CLOUD <= s["tsb"]:
        logs.append(f"🌪️ **Trạng thái Gió Lốc KÍCH HOẠT!** ({s['tsb']}/{K.TSB_MAX}) — Skill 3 → **{K.CLOUD}**")
    logs.append("🗡️ " + badge(p))
    return logs
