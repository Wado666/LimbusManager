"""core/day_gieng_bossroom.py

Tiện ích trình bày & điều phối không khí #boss-room cho THE WELL: BENEATH L CORP:
- Cây máu trực quan cho Boss / Người chơi / Đồng minh cốt truyện.
- Danh sách người chơi đầu game (Tên · Máu · Kỹ Năng).
- Khoá / mở khoá post Forum (Boss Room chỉ đọc & khoá post điều khiển khi đang Poll).
- Xoá post Boss Room khi kết thúc trận (thắng hoặc thua).
- Thông báo tổng kết sinh tử: TRÒ CHƠI KẾT THÚC + Số người còn sống.
"""
from __future__ import annotations

import logging
from typing import Any

import discord

LOG = logging.getLogger("LimbusBot.day_gieng_bossroom")


def render_hp_bar(current: int, maximum: int, *, width: int = 10, masked: bool = False) -> str:
    """Vẽ thanh máu trực quan kiểu Boss Room."""
    if masked:
        return "`[??????????]` **??? HP**"
    maximum = max(1, int(maximum))
    current = max(0, min(int(current), maximum))
    filled = int(round((current / maximum) * width))
    empty = max(0, width - filled)
    pct = int(round((current / maximum) * 100))
    return f"{'🟩' * filled}{'⬛' * empty} `{current}/{maximum} HP` (**{pct}%**)"


def format_roster_list(guild: discord.Guild, members: list[int], bot: Any) -> str:
    """Dựng khối '# Danh Sách Người Chơi' ngay sau hướng dẫn đầu game."""
    equips = getattr(bot, "player_equips", {}) or {}
    from data.identities import IDENTITY_DB
    lines = ["# Danh Sách Người Chơi", "**Tên · Máu · Kỹ Năng**"]
    if not members:
        lines.append("*(Chưa có ai trong đội)*")
        return "\n".join(lines)
    for uid in members:
        member = guild.get_member(uid)
        mention = member.mention if member else f"<@{uid}>"
        eq_key = equips.get(uid)
        ident = IDENTITY_DB.get(eq_key) if eq_key else None
        if ident is not None:
            hp_txt = f"{ident.hp} HP"
            id_txt = f"{ident.name}"
        else:
            hp_txt = "??? HP"
            id_txt = "Chưa `/equip`"
        lines.append(f"• {mention} | ❤️ `{hp_txt}` | `{id_txt}`")
    lines.append("-# Đã sẵn sàng chưa? Mọi tương tác chiến đấu thực hiện tại post địa điểm L Corp.")
    return "\n".join(lines)


def format_damage_report(
    attacker: str,
    target: str,
    damage: int,
    hp_before: int,
    hp_after: int,
    max_hp: int,
    *,
    masked: bool = False,
    skill_name: str | None = None,
    staggered: bool = False,
    aoe_targets: int = 1,
) -> str:
    """Format báo cáo sát thương kịch tính kiểu Black Silence / Dongrang cho Boss Room."""
    sk = f" bằng **`{skill_name}`**" if skill_name else ""
    aoe = f" *(AoE · {aoe_targets} mục tiêu)*" if aoe_targets > 1 else ""
    lines = [
        f"⚔️ **{attacker}** tấn công **{target}**{sk}{aoe} — gây **`{damage}` sát thương**!",
    ]
    if masked:
        lines.append(f"HP **{target}:** {render_hp_bar(hp_after, max_hp, masked=True)}")
    else:
        lines.append(f"HP **{target}:** `{hp_before}` → `{hp_after}/{max_hp}`")
        lines.append(render_hp_bar(hp_after, max_hp))
    if staggered:
        lines.append("💥 **STAGGER! Mục tiêu tạm thời choáng váng — cơ hội phản công!**")
    return "\n".join(lines)


def format_drama_callout(kind: str, boss_name: str, detail: str = "") -> str:
    """Thông báo kịch tính: chuyển Phase, chuẩn bị tuyệt kỹ mạnh, Stagger, hoặc báo động."""
    if kind == "phase":
        return f"```ansi\n[CHUYỂN PHA] {boss_name}\n```\n**{boss_name}** thay đổi hình thái! {detail}".strip()
    if kind == "charge":
        return f"⚠️ **CẢNH BÁO!** **{boss_name}** đang tích lực cho một đòn đánh cực mạnh! {detail}".strip()
    if kind == "stagger":
        return f"💥 **{boss_name} đã bị Stagger / Bất động!** {detail}".strip()
    return f"**{boss_name}:** {detail}".strip()


def format_boss_room_end(
    boss_name: str,
    *,
    victory: bool,
    alive_count: int,
    total_count: int,
) -> str:
    """Tổng kết cuối trận Elite / Boss trong Boss Room."""
    header = "BOSS ĐÃ BỊ ĐÁNH BẠI" if victory else "TỔ ĐỘI ĐÃ GỤC NGÃ"
    return (
        f"```ansi\n[{header}] {boss_name}\n```\n"
        f"**TRÒ CHƠI KẾT THÚC**\n"
        f"**Số người còn sống:** `{alive_count}/{total_count}`"
    )


async def set_thread_locked(channel: Any, locked: bool) -> bool:
    """Khoá / mở khoá thread Forum (an toàn khi thiếu quyền hoặc không phải Thread)."""
    if not isinstance(channel, discord.Thread):
        return False
    try:
        if channel.locked != locked:
            await channel.edit(locked=locked)
        return True
    except Exception:
        LOG.warning("Không đổi được trạng thái lock của thread %s", getattr(channel, "id", "?"), exc_info=True)
        return False


async def create_locked_boss_room(
    forum: discord.ForumChannel,
    boss_name: str,
    control_mention: str,
    intro_text: str,
) -> discord.Thread | None:
    """Tạo post Boss Room riêng bị LOCK (chỉ đọc) để hiển thị kết quả trận chiến."""
    try:
        kwargs: dict[str, Any] = {
            "content": (
                f"```ansi\n[BOSS ROOM] {boss_name}\n```\n"
                f"{intro_text}\n"
                f"-# Post này **chỉ đọc** (bị khoá). Ra lệnh `!slots` / `!skill` / `!attack` tại {control_mention}."
            ),
        }
        if forum.flags.require_tag and forum.available_tags:
            kwargs["applied_tags"] = forum.available_tags[:1]
        created = await forum.create_thread(name=f"🔒 Boss Room · {boss_name}"[:100], **kwargs)
        thread = created.thread
        await set_thread_locked(thread, True)
        return thread
    except Exception:
        LOG.warning("Không tạo được post Boss Room cho %s", boss_name, exc_info=True)
        return None


async def post_boss_room_turn_update(bot: Any, drun: Any, buf: dict[str, Any] | None, outcome: dict[str, Any]) -> None:
    """Đẩy báo cáo sát thương, cây máu & cảnh báo kịch tính mỗi lượt vào post 🔒 Boss Room."""
    cog = bot.get_cog("DayGiengCog") if hasattr(bot, "get_cog") else None
    if cog is None:
        return
    # Tìm run theo guild hoặc theo active_thread_id / multi_control_id
    ctrl_id = getattr(drun, "multi_control_id", None)
    dg_run = None
    for r in getattr(cog, "runs", {}).values():
        if ctrl_id and (r.active_thread_id == ctrl_id or r.lobby_thread_id == ctrl_id):
            dg_run = r
            break
    if dg_run is None or not dg_run.boss_room_thread_id:
        return
    br_thread = bot.get_channel(dg_run.boss_room_thread_id)
    if br_thread is None:
        try:
            br_thread = await bot.fetch_channel(dg_run.boss_room_thread_id)
        except Exception:
            return

    lines: list[str] = [f"```ansi\n[TURN {getattr(drun, 'turn', '?')}] KẾT QUẢ GIAO CHIẾN\n```"]
    # Cập nhật cây máu Boss
    for eid, enemy in (getattr(drun, "enemies", {}) or {}).items():
        masked = bool(enemy.get("display_stats_masked"))
        hp = max(0, int(enemy.get("hp", 0)))
        max_hp = max(1, int(enemy.get("max_hp", 1)))
        st = enemy.get("status") or {}
        staggered = bool(enemy.get("staggered") or st.get("stun", 0) > 0)
        lines.append(f"👹 **{enemy['name']}** — {render_hp_bar(hp, max_hp, masked=masked)}")
        if staggered:
            lines.append("💥 **STAGGER! Kẻ địch tạm thời bất động — cơ hội dồn sát thương!**")
        elif not masked and max_hp > 0 and hp / max_hp <= 0.35 and hp > 0:
            lines.append(f"⚠️ **CẢNH BÁO!** **{enemy['name']}** bị dồn vào đường cùng — chuẩn bị tung chiêu cực mạnh!")

    # Tổng sát thương phe người chơi gây ra lượt này
    if isinstance(buf, dict):
        units = buf.get("units") or {}
        total = sum(d.get("dmg", 0) for d in units.values()) + int(buf.get("other_dmg", 0) or 0)
        if total > 0:
            top = sorted(units.items(), key=lambda kv: -kv[1].get("dmg", 0))[:3]
            who = ", ".join(
                f"**{drun.players[u]['name']}** (`{d['dmg']}`)"
                for u, d in top if u in drun.players and d.get("dmg", 0) > 0
            )
            lines.append(f"⚔️ Tổng sát thương gây ra: **`{total}`**" + (f" · {who}" if who else ""))

    # Cây máu người chơi & đồng minh cốt truyện
    lines.append("")
    for uid, p in (getattr(drun, "players", {}) or {}).items():
        hp = max(0, int(p.get("hp", 0)))
        mhp = max(1, int(p.get("max_hp", 1)))
        tag = "★" if p.get("is_story_ally") else "•"
        status_txt = "💀 *Gục ngã*" if hp <= 0 else render_hp_bar(hp, mhp, width=8)
        lines.append(f"{tag} **{p['name']}:** {status_txt}")

    # Nếu trận kết thúc -> chốt TRÒ CHƠI KẾT THÚC ngay trong Boss Room
    if outcome.get("cleared") or outcome.get("wiped"):
        humans = [p for p in drun.players.values() if not p.get("is_story_ally")]
        alive_h = sum(1 for p in humans if p.get("hp", 0) > 0)
        e0 = (drun.enemies or {}).get(1, {})
        lines.append("")
        lines.append(format_boss_room_end(
            e0.get("name", "Boss"),
            victory=bool(outcome.get("cleared") and not outcome.get("wiped")),
            alive_count=alive_h,
            total_count=len(humans) or 1,
        ))

    try:
        await br_thread.send(content="\n".join(lines)[:1950])
    except Exception:
        LOG.warning("Không gửi được cập nhật lượt vào Boss Room %s", dg_run.boss_room_thread_id, exc_info=True)


async def maybe_trigger_midfight_poll(bot: Any, control_channel: Any, drun: Any, outcome: dict[str, Any]) -> None:
    """Khi Boss lần đầu rơi xuống ≤ 50% HP, khoá post điều khiển và mở Poll lựa chọn sinh tử (3 phút)."""
    if outcome.get("cleared") or outcome.get("wiped"):
        return
    if getattr(drun, "bossroom_midpoll_done", False):
        return
    enemy = (getattr(drun, "enemies", {}) or {}).get(1)
    if not enemy:
        return
    hp = int(enemy.get("hp", 0))
    max_hp = max(1, int(enemy.get("max_hp", 1)))
    if hp <= 0 or (hp / max_hp) > 0.50:
        return

    drun.bossroom_midpoll_done = True
    from core import day_gieng_cinema as cinema

    cog = bot.get_cog("DayGiengCog") if hasattr(bot, "get_cog") else None
    dg_run = None
    if cog is not None:
        ctrl_id = getattr(drun, "multi_control_id", None) or getattr(control_channel, "id", None)
        for r in getattr(cog, "runs", {}).values():
            if ctrl_id and (r.active_thread_id == ctrl_id or r.lobby_thread_id == ctrl_id):
                dg_run = r
                break

    guild = getattr(control_channel, "guild", None)
    voters = dg_run.members if dg_run is not None else [
        uid for uid, p in drun.players.items() if not p.get("is_story_ally") and uid > 0
    ]

    async def _wipe_on_timeout():
        if cog is not None and dg_run is not None and guild is not None:
            await cog.wipe_run_posts(guild, dg_run, "Quá **3 phút** không ai bỏ phiếu quyết định sinh tử giữa trận!")

    await cinema.send_rp_block(
        control_channel,
        format_drama_callout("charge", enemy["name"], "Đội chỉ có **3 phút** để quyết định hướng hành động!"),
    )
    picked, _ = await cinema.run_poll(
        control_channel,
        prompt=f"{enemy['name']} đang đổi nhịp! Đội sẽ làm gì?",
        options=[
            ("push", "Dồn lực phản công! (+2 Power tạm thời)"),
            ("guard", "Củng cố đội hình & che đồng minh (+SP hồi)"),
            ("observe", "Quan sát sơ hở của địch (giảm nhẹ áp lực)"),
        ],
        allowed_voters=voters,
        timeout=180.0,
        tag="midfight_poll",
        lock_while_voting=True,
        on_timeout_wipe=_wipe_on_timeout,
    )
    if picked is None:
        return
    if picked == "push":
        for p in drun.players.values():
            if p.get("hp", 0) > 0:
                p["pw_delta"] = int(p.get("pw_delta", 0) or 0) + 2
        await cinema.send_rp_block(control_channel, "*Cả đội dồn toàn lực lao lên!* **(+2 Power)**")
    elif picked == "guard":
        for p in drun.players.values():
            if p.get("hp", 0) > 0:
                p["sanity"] = min(45, int(p.get("sanity", 0) or 0) + 10)
        await cinema.send_rp_block(control_channel, "*Tổ đội siết chặt hàng ngũ, tinh thần vững vàng trở lại!* **(+10 SP)**")
    else:
        enemy["pw_delta"] = int(enemy.get("pw_delta", 0) or 0) - 1
        await cinema.send_rp_block(control_channel, "*Đội đọc được nhịp thở của kẻ địch — áp lực giảm xuống!* **(-1 Power địch)**")

