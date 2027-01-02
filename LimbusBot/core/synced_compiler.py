"""core/synced_compiler.py

Bộ Compiler & Hot-Reloader riêng của LimbusBot (thuần Python, không import discord).
Tự động đọc bundle dữ liệu & logic đã biên dịch từ LimbusManager (`data/synced/*.json`),
kiểm tra tính toàn vẹn, dựng thành các đối tượng Python thật (`Identity`, `Skill`,
`EGO_DB`, `STATUS_KIT`, `WEAPONS`, `ARMORS`, `ACCESSORIES`, `SHIELDS`, `BANNERS`,
`GUILD_QUESTS`, `SHOPS`, `DUNGEON_GIFTS`, `RESTRICTED_IDENTITY_KEYS`) và nạp trực tiếp
vào các module đang chạy (in-place) khi khởi động cũng như khi hot-reload lúc bot đang online.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SYNCED_RESTRICTED_KEYS: set[str] = set()
CUSTOM_GIFT_RULES: dict[str, dict[str, Any]] = {}
_LAST_MANIFEST_SIGNATURE: tuple[int, str] | None = None


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def _parse_iso_dt(raw: Any) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _extract_image_value(url_or_list: Any, fallback: Any = None) -> Any:
    if isinstance(fallback, list) and fallback:
        return fallback
    if isinstance(url_or_list, list):
        return url_or_list
    if isinstance(url_or_list, str) and url_or_list.strip():
        return url_or_list.strip()
    return fallback


def _build_default_ego(id_key: str, identity_obj: Any) -> dict[str, Any]:
    """Biên dịch E.G.O dự phòng hợp lý nếu Identity mới chưa được khai báo E.G.O riêng."""
    best_avg = 40
    for sk in getattr(identity_obj, "skill_list", []) or []:
        avg = (getattr(sk, "dmg_min", 10) + getattr(sk, "dmg_max", 20)) * max(1, getattr(sk, "dice", 1)) // 2
        if avg > best_avg:
            best_avg = avg
    dmg_min = max(45, int(best_avg * 1.4))
    dmg_max = max(dmg_min + 20, int(best_avg * 2.0))
    return {
        "name": f"Tàn Dư E.G.O — {identity_obj.name}",
        "cost": 20,
        "min": dmg_min,
        "max": dmg_max,
        "dice": 1,
        "type": "sử dụng",
        "desc": f"Tuyệt kỹ E.G.O biên dịch tự động cho {identity_obj.name}.",
        "image_url": getattr(identity_obj, "_image_url_raw", None),
    }


def _apply_skill_metadata(identity_obj: Any, extra: dict[str, Any]) -> None:
    coin_map = extra.get("coin_types")
    if isinstance(coin_map, dict):
        from core.coin_types import normalize_coin_types
        for sk in getattr(identity_obj, "skill_list", []) or []:
            if sk.name in coin_map and isinstance(coin_map[sk.name], list):
                sk.coin_types = normalize_coin_types(coin_map[sk.name], sk.dice)

    dmg_map = extra.get("damage_types")
    if isinstance(dmg_map, dict):
        for sk in getattr(identity_obj, "skill_list", []) or []:
            if sk.name in dmg_map and isinstance(dmg_map[sk.name], str):
                sk.damage_type = dmg_map[sk.name].strip().lower()

    if isinstance(extra.get("atk_damage_type"), str) and extra["atk_damage_type"].strip():
        identity_obj.atk_damage_type = extra["atk_damage_type"].strip().lower()
    if isinstance(extra.get("ranged_atk_damage_type"), str) and extra["ranged_atk_damage_type"].strip():
        identity_obj.ranged_atk_damage_type = extra["ranged_atk_damage_type"].strip().lower()


def _apply_identities(synced_dir: Path, warnings: list[str]) -> tuple[int, list[str]]:
    payload = _read_json(synced_dir / "identities.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0, []

    from core.models import Identity
    import data.identities as id_mod
    import data.sinners as sinner_mod
    import data.identity_tiers as tier_mod
    import data.status_kit as status_mod
    import data.egos as ego_mod
    from core import npc_profile

    db = id_mod.IDENTITY_DB
    applied = 0
    restricted_keys: set[str] = set()
    active_keys: list[str] = []
    npc_profile.clear_all()

    for raw_key, item in payload.items():
        if not isinstance(item, dict):
            continue
        key = str(raw_key).strip().lower()
        if not key:
            continue
        active_keys.append(key)

        extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
        existing = db.get(key)

        name = str(item.get("name") or (existing.name if existing else key)).strip()
        hp = str(item.get("hp") or (existing.hp if existing else "120")).strip()
        atk = str(item.get("atk") or (existing.atk if existing else "5-15")).strip()
        df = str(item.get("df") or (existing.df if existing else "10-25")).strip()
        speed = str(item.get("speed") or (existing.speed if existing else "15% extra turn")).strip()
        resists = str(item.get("resists") or (existing.resists if existing else "Slash: 1.0x\nPierce: 1.0x\nBlunt: 1.0x"))
        skills = str(item.get("skills") or (existing.skills if existing else ""))
        can_burn = bool(item.get("can_burn", getattr(existing, "can_burn", False)))
        is_restricted = bool(item.get("is_restricted_boss", False))
        if is_restricted:
            restricted_keys.add(key)

        idle_img = _extract_image_value(item.get("image_url"), extra.get("idle_images") or (getattr(existing, "_image_url_raw", None)))
        atk_img = _extract_image_value(item.get("attack_image_url"), extra.get("attack_images") or (getattr(existing, "_attack_image_url_raw", None)))
        evd_img = _extract_image_value(item.get("evade_image_url"), extra.get("evade_images") or (getattr(existing, "_evade_image_url_raw", None)))
        blk_img = _extract_image_value(item.get("block_image_url"), extra.get("block_images") or (getattr(existing, "_block_image_url_raw", None)))

        compiled_id = Identity(
            name=name,
            hp=hp,
            atk=atk,
            df=df,
            speed=speed,
            resists=resists,
            skills=skills,
            image_url=idle_img or "",
            attack_image_url=atk_img,
            evade_image_url=evd_img,
            secondary_attack_image_url=extra.get("secondary_attack_image_url") or getattr(existing, "_secondary_attack_image_url_raw", None),
            block_image_url=blk_img,
            clash_image_url=extra.get("clash_image_url") or getattr(existing, "_clash_image_url_raw", None),
            shin_image_url=extra.get("shin_image_url") or getattr(existing, "_shin_image_url_raw", None),
            shin_status_image_url=extra.get("shin_status_image_url") or getattr(existing, "_shin_status_image_url_raw", None),
            can_burn=can_burn,
            phase2_skills=extra.get("phase2_skills") or getattr(existing, "phase2_skills_text", None),
            phase2_image_urls=extra.get("phase2_image_urls") or getattr(existing, "phase2_image_urls", None),
            phase2_sub2_skills=extra.get("phase2_sub2_skills") or getattr(existing, "phase2_sub2_skills_text", None),
            ranged_atk=extra.get("ranged_atk") or getattr(existing, "ranged_atk", None),
            ranged_skills=extra.get("ranged_skills") or getattr(existing, "ranged_skills_text", None),
            ranged_image_urls=extra.get("ranged_image_urls") or getattr(existing, "_ranged_image_urls", None),
        )
        # Preserve existing coin/damage tags from static modules before applying synced overrides
        if existing is not None:
            old_coins = {sk.name: getattr(sk, "coin_types", []) for sk in getattr(existing, "skill_list", [])}
            old_dmgs = {sk.name: getattr(sk, "damage_type", "slash") for sk in getattr(existing, "skill_list", [])}
            for sk in compiled_id.skill_list:
                if sk.name in old_coins and old_coins[sk.name]:
                    sk.coin_types = list(old_coins[sk.name])
                if sk.name in old_dmgs:
                    sk.damage_type = old_dmgs[sk.name]
            compiled_id.atk_damage_type = getattr(existing, "atk_damage_type", "slash")
            compiled_id.ranged_atk_damage_type = getattr(existing, "ranged_atk_damage_type", "slash")

        _apply_skill_metadata(compiled_id, extra)
        npc_cfg = extra.get("npc_profile")
        if isinstance(npc_cfg, dict) and npc_cfg:
            compiled_id.npc_profile = copy.deepcopy(npc_cfg)
            npc_profile.set_profile(key, npc_cfg)

        kit_imgs = extra.get("kit_images")
        if isinstance(kit_imgs, dict) and kit_imgs:
            p2_urls = dict(getattr(compiled_id, "phase2_image_urls", None) or {})
            for src_k, dst_k in (("eff_idle", "idle"), ("eff_attack", "attack"), ("eff_evade", "evade"), ("eff_block", "block"), ("eff_hurt", "hurt")):
                val = str(kit_imgs.get(src_k) or "").strip()
                if val:
                    p2_urls[dst_k] = val
            if p2_urls:
                compiled_id.phase2_image_urls = p2_urls
            if key == "vergilius":
                try:
                    from data import vergilius_kit as _vk
                    for img_k in ("shin", "transition", "eff_idle", "eff_attack", "eff_evade", "eff_block", "eff_hurt"):
                        val = str(kit_imgs.get(img_k) or "").strip()
                        if val:
                            _vk.IMG[img_k] = val
                    if item.get("image_url"):
                        _vk.IMG["idle"] = str(item["image_url"]).strip()
                    for base_k, field_k in (("attack", "attack_image_url"), ("evade", "evade_image_url"), ("block", "block_image_url")):
                        if item.get(field_k):
                            _vk.IMG[base_k] = str(item[field_k]).strip()
                except Exception:
                    pass
            elif key == "color fixer - kali":
                try:
                    from data import kali_kit as _kk
                    for img_k in ("shin", "transition"):
                        val = str(kit_imgs.get(img_k) or "").strip()
                        if val:
                            _kk.IMG[img_k] = val
                    for src_k, dst_k in (("eff_idle", "idle"), ("eff_attack", "attack"), ("eff_evade", "evade"), ("eff_block", "block")):
                        val = str(kit_imgs.get(src_k) or "").strip()
                        if val:
                            _kk.EGO_IMG[dst_k] = val
                    if item.get("image_url"):
                        _kk.IMG["idle"] = str(item["image_url"]).strip()
                    for base_k, field_k in (("attack", "attack_image_url"), ("evade", "evade_image_url"), ("block", "block_image_url")):
                        if item.get(field_k):
                            _kk.IMG[base_k] = str(item[field_k]).strip()
                except Exception:
                    pass
        db[key] = compiled_id

        sinner_key = item.get("sinner_key")
        if isinstance(sinner_key, str) and sinner_key.strip():
            sinner_mod.IDENTITY_TO_SINNER[key] = sinner_key.strip().lower()
        else:
            sinner_mod.IDENTITY_TO_SINNER.pop(key, None)

        tier = item.get("tier")
        if isinstance(tier, str) and tier.strip():
            tier_mod.IDENTITY_TIER[key] = tier.strip().lower()

        status_kit = extra.get("status_kit")
        if isinstance(status_kit, dict) and status_kit:
            status_mod.STATUS_KIT[key] = copy.deepcopy(status_kit)

        if key not in ego_mod.EGO_DB:
            ego_mod.EGO_DB[key] = _build_default_ego(key, compiled_id)

        skill_imgs = extra.get("skill_images")
        if isinstance(skill_imgs, dict) and skill_imgs:
            ego_entry = ego_mod.EGO_DB.setdefault(key, _build_default_ego(key, compiled_id))
            merged_imgs = dict(ego_entry.get("skill_images") or {})
            for sk_name, sk_url in skill_imgs.items():
                if sk_name and sk_url:
                    merged_imgs[str(sk_name)] = sk_url
            ego_entry["skill_images"] = merged_imgs

        if not compiled_id.skill_list:
            warnings.append(f"Identity '{key}' không có skill khớp cú pháp **Tên:** X Dice, A-B DMG, C CD.")

        applied += 1

    if "arbiter - garion" in active_keys and "garion" not in active_keys:
        db.pop("garion", None)

    SYNCED_RESTRICTED_KEYS.clear()
    SYNCED_RESTRICTED_KEYS.update(restricted_keys)
    _sync_restricted_cog_set(restricted_keys)
    return applied, active_keys


def _sync_restricted_cog_set(restricted_keys: set[str]) -> None:
    id_cog = sys.modules.get("cogs.identity")
    if id_cog is not None and hasattr(id_cog, "RESTRICTED_IDENTITY_KEYS"):
        target = id_cog.RESTRICTED_IDENTITY_KEYS
        if isinstance(target, set):
            target.update(restricted_keys)


def _apply_egos(synced_dir: Path) -> int:
    payload = _read_json(synced_dir / "egos.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0

    import data.egos as ego_mod
    applied = 0
    for raw_key, item in payload.items():
        if not isinstance(item, dict):
            continue
        key = str(raw_key).strip().lower()
        if not key:
            continue
        entry = copy.deepcopy(ego_mod.EGO_DB.get(key, {}))
        extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
        if extra:
            for ek, ev in extra.items():
                if ek == "skill_images" and isinstance(ev, dict):
                    merged_imgs = dict(entry.get("skill_images") or {})
                    for sk_name, sk_url in ev.items():
                        if sk_name and sk_url:
                            merged_imgs[str(sk_name)] = sk_url
                    entry["skill_images"] = merged_imgs
                else:
                    entry[ek] = ev

        entry["name"] = str(item.get("name") or entry.get("name") or key)
        entry["type"] = str(item.get("type") or entry.get("type") or "sử dụng")
        entry["cost"] = int(item.get("cost", entry.get("cost", 20)) or 0)
        entry["min"] = int(item.get("min", entry.get("min", 30)) or 0)
        entry["max"] = int(item.get("max", entry.get("max", 60)) or 0)
        entry["dice"] = max(1, int(item.get("dice", entry.get("dice", 1)) or 1))
        entry["desc"] = str(item.get("desc") or entry.get("desc") or "")
        if item.get("image_url"):
            entry["image_url"] = item["image_url"]
        if item.get("image_url_normal"):
            entry["image_url_normal"] = item["image_url_normal"]
        if item.get("corrosion_name"):
            entry["corrosion_name"] = item["corrosion_name"]
        if item.get("corrosion_max_hp") is not None:
            entry["corrosion_max_hp"] = int(item["corrosion_max_hp"])

        ego_mod.EGO_DB[key] = entry
        applied += 1
    return applied


def _apply_equipment(synced_dir: Path) -> int:
    payload = _read_json(synced_dir / "equipment.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0

    import data.weapons as w_mod
    import data.armor as a_mod
    import data.accessories as acc_mod

    applied = 0
    for key, item in payload.items():
        if not isinstance(item, dict):
            continue
        cat = str(item.get("category") or "Weapon").strip().lower()
        tier_key = str(item.get("tier") or "khoi_sinh").strip().lower()
        sub = str(item.get("sub_class") or "").strip().lower()
        name = str(item.get("name") or key).strip()
        p1 = float(item.get("primary_stat", 0) or 0)
        p2 = float(item.get("secondary_stat", 0) or 0)
        level_req = max(1, int(item.get("level_req", 1) or 1))
        shop_price = item.get("shop_price")
        sellable = bool(item.get("sellable", shop_price is not None))

        if cat == "weapon":
            if key in w_mod.WEAPONS:
                rec = w_mod.WEAPONS[key]
                rec["name"] = name
                rec["damage"] = int(round(p1))
                rec["crit_percent"] = int(round(p2)) if p2 > 0 else rec.get("crit_percent", 5)
                rec["level_req"] = level_req
                rec["shop_price"] = int(shop_price) if shop_price is not None else rec.get("shop_price")
                rec["sellable"] = sellable
            else:
                cls_key = sub if sub in w_mod.WEAPON_CLASSES else "longsword"
                cls_meta = w_mod.WEAPON_CLASSES[cls_key]
                tier_meta = w_mod.WEAPON_TIERS.get(tier_key, w_mod.WEAPON_TIERS["khoi_sinh"])
                w_mod.WEAPONS[key] = {
                    "name": name,
                    "kind": "weapon",
                    "class_key": cls_key,
                    "class_display": cls_meta["display_name"],
                    "school": cls_meta["school"],
                    "range": cls_meta["range"],
                    "magic": cls_meta["magic"],
                    "one_handed": cls_meta["one_handed"],
                    "tier": tier_key,
                    "tier_display": tier_meta["display_name"],
                    "damage": max(1, int(round(p1))),
                    "crit_percent": int(round(p2)) if p2 > 0 else w_mod.CLASS_CRIT_PERCENT.get(cls_key, 5),
                    "shop_price": int(shop_price) if shop_price is not None else None,
                    "sellable": sellable,
                    "drop_weight": tier_meta.get("drop_weight", 5),
                    "is_wiki_verified": False,
                    "level_req": level_req,
                    "image_url": None,
                }
        elif cat == "armor":
            if key in a_mod.ARMORS:
                rec = a_mod.ARMORS[key]
                rec["name"] = name
                rec["damage_reduction_percent"] = round(p1, 1)
                rec["level_req"] = level_req
                rec["shop_price"] = int(shop_price) if shop_price is not None else rec.get("shop_price")
                rec["sellable"] = sellable
            else:
                tier_meta = a_mod.ARMOR_TIERS.get(tier_key, a_mod.ARMOR_TIERS["khoi_sinh"])
                a_mod.ARMORS[key] = {
                    "name": name,
                    "kind": "armor",
                    "tier": tier_key,
                    "tier_display": tier_meta["display_name"],
                    "damage_reduction_percent": round(p1, 1),
                    "shop_price": int(shop_price) if shop_price is not None else None,
                    "sellable": sellable,
                    "drop_weight": tier_meta.get("drop_weight", 5),
                    "is_wiki_verified": False,
                    "level_req": level_req,
                    "image_url": "",
                }
        elif cat == "shield":
            if key in acc_mod.SHIELDS:
                rec = acc_mod.SHIELDS[key]
                rec["name"] = name
                rec["block_chance_percent"] = round(p1, 1)
                rec["block_reduction_percent"] = round(p2 if p2 > 0 else rec.get("block_reduction_percent", 35), 1)
                rec["level_req"] = level_req
                rec["shop_price"] = int(shop_price) if shop_price is not None else rec.get("shop_price")
                rec["sellable"] = sellable
            else:
                tier_meta = acc_mod.SHIELD_TIERS.get(tier_key, acc_mod.SHIELD_TIERS["khoi_sinh"])
                acc_mod.SHIELDS[key] = {
                    "name": name,
                    "kind": "shield",
                    "tier": tier_key,
                    "tier_display": tier_meta["display_name"],
                    "block_chance_percent": round(p1, 1),
                    "block_reduction_percent": round(p2 if p2 > 0 else tier_meta.get("base_block_reduction_percent", 35), 1),
                    "shop_price": int(shop_price) if shop_price is not None else None,
                    "sellable": sellable,
                    "drop_weight": tier_meta.get("drop_weight", 5),
                    "is_wiki_verified": False,
                    "level_req": level_req,
                    "image_url": "",
                }
        else:
            if key in acc_mod.ACCESSORIES:
                rec = acc_mod.ACCESSORIES[key]
                rec["name"] = name
                rec["level_req"] = level_req
                rec["shop_price"] = int(shop_price) if shop_price is not None else rec.get("shop_price")
                rec["sellable"] = sellable
            else:
                arch = sub if sub in acc_mod.ARCHETYPE_FIELD else "suc_manh"
                field = acc_mod.ARCHETYPE_FIELD[arch]
                tier_meta = acc_mod.ACCESSORY_TIERS.get(tier_key, acc_mod.ACCESSORY_TIERS["khoi_sinh"])
                acc_mod.ACCESSORIES[key] = {
                    "name": name,
                    "kind": "accessory",
                    "tier": tier_key,
                    "tier_display": tier_meta["display_name"],
                    "archetype": arch,
                    "archetype_label": acc_mod.ARCHETYPE_LABEL[arch],
                    "bonus_damage_percent": round(p1, 1) if field == "bonus_damage_percent" else 0.0,
                    "crit_bonus_percent": round(p1, 1) if field == "crit_bonus_percent" else 0.0,
                    "mana_cost_reduction_percent": round(p1, 1) if field == "mana_cost_reduction_percent" else 0.0,
                    "shop_price": int(shop_price) if shop_price is not None else None,
                    "sellable": sellable,
                    "drop_weight": tier_meta.get("drop_weight", 5),
                    "is_wiki_verified": False,
                    "level_req": level_req,
                    "image_url": "",
                }
        applied += 1
    return applied


def _apply_banners(synced_dir: Path) -> int:
    payload = _read_json(synced_dir / "banners.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0

    import data.gacha_banners as b_mod
    import data.identities as id_mod

    b_mod.LIMBUS_OFFRATE_POOL[:] = list(id_mod.IDENTITY_DB.keys())
    no_boss = [k for k in b_mod.LIMBUS_OFFRATE_POOL if k not in SYNCED_RESTRICTED_KEYS]
    if no_boss:
        b_mod.LIMBUS_OFFRATE_POOL_NO_BOSS[:] = no_boss

    applied = 0
    for key, item in payload.items():
        if not isinstance(item, dict):
            continue
        existing = copy.deepcopy(b_mod.BANNERS.get(key, {}))
        existing["source"] = str(item.get("source") or existing.get("source") or "Limbus Company")
        existing["title"] = str(item.get("title") or existing.get("title") or key)
        existing["description"] = str(item.get("description") or existing.get("description") or "")
        if item.get("banner_image"):
            existing["banner_image"] = item["banner_image"]
        existing["cost_per_pull"] = max(0, int(item.get("cost_per_pull", existing.get("cost_per_pull", 130)) or 0))
        existing["locked"] = bool(item.get("locked", existing.get("locked", False)))

        rate_up = item.get("rate_up")
        if isinstance(rate_up, list) and rate_up:
            existing["rate_up"] = [k for k in rate_up if k in id_mod.IDENTITY_DB] or list(rate_up)
        else:
            existing.setdefault("rate_up", [])

        off_rate = item.get("off_rate")
        if isinstance(off_rate, list) and off_rate:
            existing["off_rate"] = [k for k in off_rate if k in id_mod.IDENTITY_DB] or list(b_mod.LIMBUS_OFFRATE_POOL_NO_BOSS)
        elif not existing.get("off_rate"):
            existing["off_rate"] = list(b_mod.LIMBUS_OFFRATE_POOL_NO_BOSS)

        starts_at = _parse_iso_dt(item.get("starts_at"))
        ends_at = _parse_iso_dt(item.get("ends_at"))
        if starts_at is not None:
            existing["starts_at"] = starts_at
        if ends_at is not None:
            existing["ends_at"] = ends_at

        b_mod.BANNERS[key] = existing
        applied += 1
    return applied


def _apply_quests(synced_dir: Path) -> int:
    payload = _read_json(synced_dir / "quests.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0

    import data.guild_quests as q_mod
    applied = 0
    for key, item in payload.items():
        if not isinstance(item, dict):
            continue
        rec = copy.deepcopy(q_mod.GUILD_QUESTS.get(key, {}))
        rec["tier"] = str(item.get("tier") or rec.get("tier") or "dong")
        rec["title"] = str(item.get("title") or rec.get("title") or key)
        rec["description"] = str(item.get("description") or rec.get("description") or "")
        rec["type"] = str(item.get("type") or rec.get("type") or "wait")
        rec["duration_seconds"] = int(item.get("duration_seconds", rec.get("duration_seconds", 0)) or 0)
        rec["reward_min"] = int(item.get("reward_min", rec.get("reward_min", 10)) or 0)
        rec["reward_max"] = max(rec["reward_min"], int(item.get("reward_max", rec.get("reward_max", rec["reward_min"])) or 0))
        rec["success_chance"] = float(item.get("success_chance", rec.get("success_chance", 1.0)) or 1.0)
        if item.get("daily_limit") is not None:
            rec["daily_limit"] = int(item["daily_limit"])
        if item.get("material_key"):
            rec["material_key"] = str(item["material_key"])
        if item.get("required_count"):
            rec["required_count"] = int(item["required_count"])
        if item.get("required_kills"):
            rec["required_kills"] = int(item["required_kills"])
        q_mod.GUILD_QUESTS[key] = rec
        applied += 1
    q_mod.QUEST_KEYS[:] = list(q_mod.GUILD_QUESTS.keys())
    return applied


def _apply_shops(synced_dir: Path) -> int:
    payload = _read_json(synced_dir / "shops.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0

    import data.shops as s_mod
    applied = 0
    for shop_key, sdata in payload.items():
        if not isinstance(sdata, dict):
            continue
        existing = copy.deepcopy(s_mod.SHOPS.get(shop_key, {"categories": ["🎲 Tự Chọn"], "items": {}}))
        existing["display_name"] = str(sdata.get("display_name") or existing.get("display_name") or shop_key)
        items_dict = existing.setdefault("items", {})
        cats = list(existing.get("categories") or [])
        for item_key, idata in (sdata.get("items") or {}).items():
            if not isinstance(idata, dict):
                continue
            cat = str(idata.get("category") or "🎲 Tự Chọn")
            if cat not in cats:
                cats.append(cat)
            items_dict[item_key] = {
                "name": str(idata.get("name") or item_key),
                "type": str(idata.get("type") or "food"),
                "hunger": float(idata.get("hunger", 0) or 0),
                "thirst": float(idata.get("thirst", 0) or 0),
                "alcohol": bool(idata.get("alcohol", False)),
                "category": cat,
            }
        existing["categories"] = cats
        s_mod.SHOPS[shop_key] = existing
        applied += 1
    s_mod.SHOP_KEYS[:] = list(s_mod.SHOPS.keys())
    return applied


def _apply_dungeon_gifts(synced_dir: Path) -> int:
    payload = _read_json(synced_dir / "dungeon_gifts.json", {})
    if not isinstance(payload, dict) or not payload:
        return 0

    import data.dungeon_gifts_db as g_mod
    CUSTOM_GIFT_RULES.clear()
    applied = 0
    for key, item in payload.items():
        if not isinstance(item, dict):
            continue
        if g_mod.DUNGEON_GIFTS.get(key, {}).get("rules"):
            continue   # Gift có sẵn logic: KHÔNG để bản đồng bộ (chỉ có chữ) ghi đè làm mất tác dụng
        g_mod.DUNGEON_GIFTS[key] = {
            "keyword": "general",
            "rules": [],
            "name": str(item.get("name") or key),
            "emoji": str(item.get("emoji") or "🎁"),
            "rarity": str(item.get("rarity") or "common"),
            "cost": int(item.get("cost", 150) or 0),
            "desc": str(item.get("desc") or ""),
        }
        extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
        rule = extra.get("logic_rule")
        if isinstance(rule, dict) and rule.get("hook") and rule.get("action"):
            CUSTOM_GIFT_RULES[key] = copy.deepcopy(rule)
        applied += 1
    return applied


def _read_manifest_signature(synced_dir: Path) -> tuple[int, str] | None:
    manifest = synced_dir / "sync_manifest.json"
    if not manifest.exists():
        return None
    try:
        st = manifest.stat()
        data = _read_json(manifest, {})
        ts = str(data.get("synced_at_utc") or "")
        return (int(st.st_mtime_ns), ts)
    except Exception:
        return None


def compile_and_apply_all(bot_root: Path | str | None = None) -> dict[str, Any]:
    """Biên dịch và nạp toàn bộ dữ liệu/logic từ data/synced/*.json vào runtime Python."""
    global _LAST_MANIFEST_SIGNATURE
    root = Path(bot_root or Path(__file__).resolve().parent.parent).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    synced_dir = root / "data" / "synced"
    warnings: list[str] = []
    if not synced_dir.exists():
        return {"ok": True, "applied": False, "warnings": ["Chưa có data/synced — dùng dữ liệu .py gốc."]}

    id_count, _ = _apply_identities(synced_dir, warnings)
    ego_count = _apply_egos(synced_dir)
    eq_count = _apply_equipment(synced_dir)
    banner_count = _apply_banners(synced_dir)
    quest_count = _apply_quests(synced_dir)
    shop_count = _apply_shops(synced_dir)
    gift_count = _apply_dungeon_gifts(synced_dir)

    _LAST_MANIFEST_SIGNATURE = _read_manifest_signature(synced_dir)
    sig_file = synced_dir / ".reload_signal"
    if sig_file.exists():
        try:
            sig_file.unlink()
        except OSError:
            pass

    return {
        "ok": True,
        "applied": True,
        "identities": id_count,
        "egos": ego_count,
        "equipment": eq_count,
        "banners": banner_count,
        "quests": quest_count,
        "shops": shop_count,
        "gifts": gift_count,
        "warnings": warnings,
    }


def reload_if_changed(bot_root: Path | str | None = None) -> dict[str, Any] | None:
    """Kiểm tra nếu App vừa sync/biên dịch bản mới -> tự động hot-reload vào RAM của bot."""
    root = Path(bot_root or Path(__file__).resolve().parent.parent).resolve()
    synced_dir = root / "data" / "synced"
    if not synced_dir.exists():
        return None
    has_signal = (synced_dir / ".reload_signal").exists()
    sig = _read_manifest_signature(synced_dir)
    if has_signal or (sig is not None and sig != _LAST_MANIFEST_SIGNATURE):
        return compile_and_apply_all(root)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="LimbusBot Runtime Synced Data & Logic Compiler")
    parser.add_argument("--bot-root", default=".")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()

    res = compile_and_apply_all(args.bot_root)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
