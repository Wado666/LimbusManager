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
import re
import time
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


def parse_duration(raw: str | None) -> int | None:
    """Chuyển chuỗi thời gian (vd: 30s, 10m, 2h, 1d, 0) thành số giây. Trả None nếu không hợp lệ."""
    if raw is None:
        return None
    s = str(raw).strip().lower()
    if not s:
        return None
    if s in ("0", "off", "none", "vothoi", "vothoihan", "inf", "forever"):
        return 0
    m = re.fullmatch(r"(\d+)\s*(s|sec|giay|m|p|min|phut|h|g|hr|gio|d|day|ngay)?", s)
    if not m:
        return None
    val = int(m.group(1))
    unit = (m.group(2) or "m").lower()
    if unit in ("s", "sec", "giay"):
        return val
    if unit in ("m", "p", "min", "phut"):
        return val * 60
    if unit in ("h", "g", "hr", "gio"):
        return val * 3600
    if unit in ("d", "day", "ngay"):
        return val * 86400
    return val * 60


def format_duration(seconds: int | float | None) -> str:
    if not seconds or seconds <= 0:
        return "vô thời hạn"
    sec = int(round(seconds))
    d, rem = divmod(sec, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    parts = []
    if d:
        parts.append(f"{d} ngày")
    if h:
        parts.append(f"{h} giờ")
    if m:
        parts.append(f"{m} phút")
    if s and not d:
        parts.append(f"{s} giây")
    return " ".join(parts) or "0 giây"


def get_guild_state(guild_id: int) -> dict[str, Any]:
    data = _load_all()
    st = data.get(str(guild_id))
    if not isinstance(st, dict):
        return {"enabled": False, "role_id": None, "backups": {}, "release_at": {}, "default_duration_sec": 0}
    st.setdefault("enabled", False)
    st.setdefault("role_id", None)
    st.setdefault("default_duration_sec", 0)
    if not isinstance(st.get("backups"), dict):
        st["backups"] = {}
    if not isinstance(st.get("release_at"), dict):
        st["release_at"] = {}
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


async def enable_mode(guild: discord.Guild, *, default_duration_sec: int | None = None) -> tuple[discord.Role, bool]:
    """Bật chế độ RP Tù Nhân cho guild & tự tạo role 'Tù Nhân'."""
    data = _load_all()
    st = get_guild_state(guild.id)
    role, created = await _ensure_role(guild, st)
    st["enabled"] = True
    st["role_id"] = role.id
    if default_duration_sec is not None:
        st["default_duration_sec"] = max(0, int(default_duration_sec))
    data[str(guild.id)] = st
    _save_all(data)
    return role, created


def set_default_duration(guild_id: int, duration_sec: int) -> None:
    data = _load_all()
    st = get_guild_state(guild_id)
    st["default_duration_sec"] = max(0, int(duration_sec))
    data[str(guild_id)] = st
    _save_all(data)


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


async def capture_member(
    guild: discord.Guild,
    member: discord.Member,
    *,
    duration_sec: int | None = None,
) -> str | None:
    """Bắt giữ 1 thành viên: lưu backup role cũ, gỡ mọi role gỡ được, gắn role 'Tù Nhân' và hẹn giờ thả (nếu có)."""
    if member.bot:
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
        r for r in member.roles
        if not r.is_default()
        and not r.managed
        and r.id != prisoner_role.id
        and (bot_top is None or r < bot_top)
    ]

    backups: dict[str, list[int]] = st.setdefault("backups", {})
    release_map: dict[str, float] = st.setdefault("release_at", {})
    uid_key = str(member.id)
    if uid_key not in backups:
        backups[uid_key] = [r.id for r in removable]

    eff_dur = int(st.get("default_duration_sec", 0) or 0) if duration_sec is None else max(0, int(duration_sec))
    if eff_dur > 0:
        release_ts = time.time() + eff_dur
        release_map[uid_key] = release_ts
    else:
        release_map.pop(uid_key, None)

    data[str(guild.id)] = st
    _save_all(data)

    removed_count = 0
    if removable:
        try:
            await member.remove_roles(*removable, reason="RP Tù Nhân — tạm gỡ role cũ")
            removed_count = len(removable)
        except Exception:
            LOG.warning("Không gỡ được role của %s", member.id, exc_info=True)

    try:
        if prisoner_role not in member.roles:
            await member.add_roles(prisoner_role, reason="RP Tù Nhân — bắt giữ")
    except Exception:
        LOG.warning("Không gán được role '%s' cho %s", ROLE_NAME, member.id, exc_info=True)
        return f"⚠️ Không thể gán role **{ROLE_NAME}** cho {member.mention} (kiểm tra quyền `Manage Roles` và vị trí role của bot)."

    time_txt = f" · Tự thả sau **{format_duration(eff_dur)}**" if eff_dur > 0 else " · **Vô thời hạn**"
    return (
        f"⛓️ Đã gắn role **{ROLE_NAME}** cho {member.mention}"
        + (f" và tạm gỡ **{removed_count}** role" if removed_count else "")
        + f"{time_txt}."
    )


def _extract_inline_duration(ctx: Any) -> int | None:
    """Bắt thời hạn gắn kèm ngay cuối lệnh RP (vd: !attack @ten 15m, !ego @ten 2h, !skill Silence @ten 30s).
    Bắt buộc có đơn vị (s/m/p/h/g/d) để không nhầm với số thứ tự skill như `!skill 1 @ten`.
    """
    msg = getattr(ctx, "message", None)
    content = (getattr(msg, "content", None) or "").strip()
    if not content:
        return None
    parts = content.split()
    if len(parts) < 2:
        return None
    last = parts[-1].strip().lower()
    if not re.fullmatch(r"\d+(s|sec|giay|m|p|min|phut|h|g|hr|gio|d|day|ngay)", last):
        return None
    return parse_duration(last)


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
    inline_dur = _extract_inline_duration(ctx)
    return await capture_member(guild, target_member, duration_sec=inline_dur)


def pop_expired_prisoners(now_ts: float | None = None) -> list[tuple[int, int]]:
    """Trả danh sách (guild_id, user_id) đã hết hạn tù để background task tự động thả."""
    now = time.time() if now_ts is None else float(now_ts)
    data = _load_all()
    due: list[tuple[int, int]] = []
    for gid_str, st in data.items():
        if not isinstance(st, dict):
            continue
        rmap = st.get("release_at") or {}
        for uid_str, ts in list(rmap.items()):
            try:
                if float(ts) <= now:
                    due.append((int(gid_str), int(uid_str)))
            except Exception:
                continue
    return due


async def release_member(guild: discord.Guild, member: discord.Member) -> tuple[bool, str]:
    """Thả 1 người tù: gỡ role 'Tù Nhân', khôi phục toàn bộ role cũ đã backup và xoá khỏi danh sách."""
    data = _load_all()
    st = get_guild_state(guild.id)
    role_id = st.get("role_id")
    backups: dict[str, list[int]] = st.get("backups") or {}
    uid_key = str(member.id)

    prisoner_role = guild.get_role(int(role_id)) if role_id else discord.utils.get(guild.roles, name=ROLE_NAME)
    has_role = prisoner_role is not None and prisoner_role in member.roles
    rids = backups.pop(uid_key, None)
    had_timer = (st.setdefault("release_at", {})).pop(uid_key, None) is not None

    if rids is None and not has_role and not had_timer:
        return False, f"⚠️ {member.mention} hiện không phải **{ROLE_NAME}**."

    me = guild.me
    bot_top = me.top_role if me is not None else None
    restored_count = 0

    if rids:
        to_add = []
        for rid in rids:
            r = guild.get_role(int(rid))
            if r is None or r.is_default() or r.managed:
                continue
            if prisoner_role is not None and r.id == prisoner_role.id:
                continue
            if bot_top is not None and r >= bot_top:
                continue
            if r not in member.roles:
                to_add.append(r)
        if to_add:
            try:
                await member.add_roles(*to_add, reason="Thả tù RP — khôi phục role cũ")
                restored_count = len(to_add)
            except Exception:
                LOG.warning("Không khôi phục được role cho %s", member.id, exc_info=True)

    if prisoner_role is not None and prisoner_role in member.roles:
        try:
            await member.remove_roles(prisoner_role, reason="Thả tù RP")
        except Exception:
            LOG.warning("Không gỡ được role '%s' khỏi %s", ROLE_NAME, member.id, exc_info=True)

    data[str(guild.id)] = st
    _save_all(data)
    return True, (
        f"🕊️ Đã thả {member.mention} — gỡ role **{ROLE_NAME}**"
        + (f" và khôi phục **{restored_count}** role cũ." if restored_count else ".")
    )

