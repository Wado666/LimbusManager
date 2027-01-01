"""core/rp_prisoner.py

Chế độ Roleplay "Tù Nhân" (chỉ Owner / Admin):
- Khi BẬT ở 1 server: tự tạo role "Tù Nhân" (hoặc dùng lại role cũ).
- Khi Owner/Admin dùng lệnh roleplay ngoài trận (!skill / !attack / !focus / !block / !ego / !slots)
  nhắm vào @mention: lưu backup các role hiện có của người đó, xoá mọi role có thể gỡ, rồi gán role "Tù Nhân".
- Khi TẮT ở 1 server: khôi phục lại các role đã lưu cho người bị bắt (best effort) và tự xoá role "Tù Nhân".
Lưu bền vững ở data/rp_prisoner_state.json.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import discord

from config import CREATOR_ID

LOG = logging.getLogger("LimbusBot.rp_prisoner")
STATE_PATH = Path("data") / "rp_prisoner_state.json"
ROLE_NAME = "Tù Nhân"
ROLE_COLOR = 0x4E5D6C


def is_owner_or_admin(user: Any) -> bool:
    if user is None:
        return False
    if getattr(user, "id", None) == CREATOR_ID:
        return True
    guild = getattr(user, "guild", None)
    if guild is not None and getattr(guild, "owner_id", None) == getattr(user, "id", None):
        return True
    perms = getattr(user, "guild_permissions", None)
    return bool(perms and perms.administrator)


def _load_all() -> dict[str, dict[str, Any]]:
    if not STATE_PATH.exists():
        return {}
    try:
        raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        LOG.warning("Không đọc được %s", STATE_PATH, exc_info=True)
        return {}


def _save_all(data: dict[str, dict[str, Any]]) -> None:
    os.makedirs(STATE_PATH.parent, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def get_guild_state(guild_id: int) -> dict[str, Any]:
    data = _load_all()
    st = data.get(str(guild_id))
    if not isinstance(st, dict):
        return {"enabled": False, "role_id": None, "backups": {}}
    st.setdefault("enabled", False)
    st.setdefault("role_id", None)
    if not isinstance(st.get("backups"), dict):
        st["backups"] = {}
    return st


def is_enabled(guild_id: int | None) -> bool:
    if not guild_id:
        return False
    return bool(get_guild_state(guild_id).get("enabled", False))


async def _ensure_role(guild: discord.Guild, st: dict[str, Any]) -> tuple[discord.Role, bool]:
    role_id = st.get("role_id")
    if role_id:
        existing = guild.get_role(int(role_id))
        if existing is not None:
            return existing, False
    by_name = discord.utils.get(guild.roles, name=ROLE_NAME)
    if by_name is not None:
        return by_name, False
    role = await guild.create_role(
        name=ROLE_NAME,
        color=discord.Color(ROLE_COLOR),
        reason="Bật chế độ RP Tù Nhân (Owner/Admin)",
    )
    return role, True


async def enable_mode(guild: discord.Guild) -> tuple[discord.Role, bool]:
    """Bật chế độ RP Tù Nhân cho guild & tự tạo role 'Tù Nhân'."""
    data = _load_all()
    st = get_guild_state(guild.id)
    role, created = await _ensure_role(guild, st)
    st["enabled"] = True
    st["role_id"] = role.id
    data[str(guild.id)] = st
    _save_all(data)
    return role, created


async def disable_mode(guild: discord.Guild) -> tuple[int, bool]:
    """Tắt chế độ RP Tù Nhân: khôi phục role đã backup & tự xoá role 'Tù Nhân'."""
    data = _load_all()
    st = get_guild_state(guild.id)
    role_id = st.get("role_id")
    backups: dict[str, list[int]] = st.get("backups") or {}

    me = guild.me
    bot_top = me.top_role if me is not None else None
    restored = 0

    for uid_str, rids in list(backups.items()):
        try:
            uid = int(uid_str)
        except Exception:
            continue
        member = guild.get_member(uid)
        if member is None:
            try:
                member = await guild.fetch_member(uid)
            except Exception:
                continue
        to_add = []
        for rid in rids:
            r = guild.get_role(int(rid))
            if r is None or r.is_default() or r.managed:
                continue
            if role_id and r.id == int(role_id):
                continue
            if bot_top is not None and r >= bot_top:
                continue
            if r not in member.roles:
                to_add.append(r)
        if to_add:
            try:
                await member.add_roles(*to_add, reason="Tắt chế độ RP Tù Nhân — khôi phục role cũ")
                restored += 1
            except Exception:
                LOG.warning("Không khôi phục được role cho user %s", uid, exc_info=True)

    deleted = False
    target_role = guild.get_role(int(role_id)) if role_id else discord.utils.get(guild.roles, name=ROLE_NAME)
    if target_role is not None:
        try:
            await target_role.delete(reason="Tắt chế độ RP Tù Nhân (Owner/Admin)")
            deleted = True
        except Exception:
            LOG.warning("Không xoá được role '%s' (%s)", ROLE_NAME, target_role.id, exc_info=True)

    data.pop(str(guild.id), None)
    _save_all(data)
    return restored, deleted


async def maybe_capture_on_rp(ctx: Any, target_member: Any) -> str | None:
    """Khi chế độ đang BẬT và Owner/Admin dùng skill RP lên @mention -> gỡ mọi role có thể gỡ & gắn role Tù Nhân."""
    guild = getattr(ctx, "guild", None)
    if guild is None or target_member is None:
        return None
    if not is_owner_or_admin(getattr(ctx, "author", None)):
        return None
    if not is_enabled(guild.id):
        return None
    if not isinstance(target_member, discord.Member):
        return None
    if target_member.bot:
        return None

    data = _load_all()
    st = get_guild_state(guild.id)
    try:
        prisoner_role, _ = await _ensure_role(guild, st)
        if st.get("role_id") != prisoner_role.id:
            st["role_id"] = prisoner_role.id
    except Exception:
        LOG.warning("Không tạo/tìm được role '%s'", ROLE_NAME, exc_info=True)
        return None

    me = guild.me
    bot_top = me.top_role if me is not None else None

    removable = [
        r for r in target_member.roles
        if not r.is_default()
        and not r.managed
        and r.id != prisoner_role.id
        and (bot_top is None or r < bot_top)
    ]

    backups: dict[str, list[int]] = st.setdefault("backups", {})
    uid_key = str(target_member.id)
    if uid_key not in backups:
        backups[uid_key] = [r.id for r in removable]
        data[str(guild.id)] = st
        _save_all(data)

    removed_count = 0
    if removable:
        try:
            await target_member.remove_roles(*removable, reason="RP Tù Nhân — tạm gỡ role cũ")
            removed_count = len(removable)
        except Exception:
            LOG.warning("Không gỡ được role của %s", target_member.id, exc_info=True)

    try:
        if prisoner_role not in target_member.roles:
            await target_member.add_roles(prisoner_role, reason="RP Tù Nhân — bắt giữ qua lệnh RP")
    except Exception:
        LOG.warning("Không gán được role '%s' cho %s", ROLE_NAME, target_member.id, exc_info=True)
        return f"⚠️ Không thể gán role **{ROLE_NAME}** cho {target_member.mention} (kiểm tra quyền `Manage Roles` và vị trí role của bot)."

    return (
        f"⛓️ Đã gắn role **{ROLE_NAME}** cho {target_member.mention}"
        + (f" và tạm gỡ **{removed_count}** role." if removed_count else ".")
    )
