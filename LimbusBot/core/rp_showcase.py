"""core/rp_showcase.py

Chế độ Roleplay ngoài trận cho !attack, !focus, !block, !skill, !ego, !slots:
- Chạy được với @mention hoặc không có mục tiêu.
- Dùng chỉ số, hình ảnh/GIF, damage badge, NPC ??? masking, Defense/Skill/E.G.O thật của ID đang /equip.
- Chỉ dùng 1 embed duy nhất, tự chỉnh sửa mỗi 1 giây theo từng lần tung xu cho tới kết quả cuối.
- Tự động xoá tin nhắn sau 3 phút (180 giây) kể từ khi embed xuất hiện.
"""
from __future__ import annotations

import asyncio
import random
import time
from typing import Any

import discord

from core import clash_bridge, npc_profile, slot_phase
from core.damage_types import damage_badge
from core.models import (
    get_atk_range,
    get_def_range,
    get_ego_skill,
    get_skill_image,
)
from data.defense_skills import get_guard_skill, is_counter
from data.identities import IDENTITY_DB

AUTO_DELETE_SECONDS = 180.0        # 3 phút cho !attack / !focus / !block / !skill / !ego
SLOTS_AUTO_DELETE_SECONDS = 420.0  # 7 phút riêng cho !slots
EDIT_INTERVAL_SECONDS = 1.0        # 1 giây mỗi lần lật xu / đổi frame
SKILL_TRANSITION_SECONDS = 30.0    # 30 giây dừng ở kết quả mỗi Ô để GIF chạy hết trước khi chuyển Skill khác


def _fmt_coins(states: list[str]) -> str:
    return " ".join(states) if states else "—"


def _schedule_delete(message: discord.Message, delay: float = AUTO_DELETE_SECONDS) -> None:
    async def _deleter():
        await asyncio.sleep(delay)
        try:
            await message.delete()
        except Exception:
            pass

    try:
        asyncio.create_task(_deleter())
    except RuntimeError:
        pass


def _resolve_skill(char: Any, query: str):
    skills = list(getattr(char, "skill_list", None) or [])
    if not skills:
        return None
    q = (query or "").strip().lower()
    if not q:
        return skills[0]
    if q.isdigit():
        idx = int(q) - 1
        if 0 <= idx < len(skills):
            return skills[idx]
        return None
    return (
        next((s for s in skills if s.name.lower() == q), None)
        or next((s for s in skills if q in s.name.lower()), None)
    )


def _is_valid_url(url: Any) -> bool:
    return isinstance(url, str) and url.strip().startswith(("http://", "https://"))


def _pick_valid_url(*candidates: Any) -> str | None:
    for c in candidates:
        if _is_valid_url(c):
            return c.strip()
    return None


def _build_action_frames(
    *,
    actor_name: str,
    target_name: str | None,
    id_key: str,
    char: Any,
    action_title: str,
    prof: Any,
    dmg_badge_txt: str,
    image_url: str | None,
    color: int,
    extra_lines: list[str] | None = None,
    is_defense: bool = False,
    fixed_dmg_override: int | None = None,
    min_max_range: tuple[int, int] | None = None,
) -> list[discord.Embed]:
    hidden = npc_profile.is_hidden(id_key)
    npc_profile.apply_clash_profile({"equip_key": id_key}, prof, is_defense=is_defense)
    if fixed_dmg_override is None:
        fixed_dmg_override = npc_profile.fixed_damage(id_key) if not is_defense else None

    coin_types = list(getattr(prof, "coin_types", None) or ["normal"])
    base = int(getattr(prof, "base_power", 0))
    coin_pw = int(getattr(prof, "coin_power", 0))
    n = max(1, len(coin_types))

    # Tung xu thật (mặc định SP 0 -> 50% ngửa)
    flips = [random.random() < 0.5 for _ in range(n)]
    target_desc = f" lên **{target_name}**" if target_name else ""

    frames: list[discord.Embed] = []

    # Frame 0: Khởi động
    init_coins = ["⏳"] * n
    e0 = discord.Embed(
        title=f"🎭 {action_title}",
        description=(
            f"**{actor_name}** ({char.name}) chuẩn bị thi triển{target_desc}...\n\n"
            f"🪙 **Xu:** {_fmt_coins(init_coins)}\n"
            f"📊 **Power:** {'`???`' if hidden else f'Base `{base}` · Coin `{coin_pw:+d}`'} {dmg_badge_txt}"
        ),
        color=color,
    )
    if image_url:
        e0.set_image(url=image_url)
    frames.append(e0)

    # Frame 1..n: Lật từng xu mỗi 1 giây
    running_power = base
    running_dmg = 0
    step_logs: list[str] = []
    for i, is_heads in enumerate(flips):
        if is_heads:
            running_power += coin_pw
        coin_icon = "🟡" if is_heads else "⚫"
        coin_state = "Ngửa" if is_heads else "Sấp"
        is_unbrk = coin_types[i] == clash_bridge.COIN_UNBREAKABLE
        tag = " *(Unbreakable)*" if is_unbrk else ""

        if not is_defense:
            if fixed_dmg_override is not None:
                hit_val = fixed_dmg_override if i == n - 1 else 0
                running_dmg = fixed_dmg_override
            elif min_max_range is not None:
                lo, hi = min_max_range
                per_lo = max(1, lo // n)
                per_hi = max(per_lo, hi // n)
                hit_val = random.randint(per_lo, per_hi) if is_heads else max(1, per_lo // 2)
                running_dmg += hit_val
            else:
                hit_val = max(1, running_power)
                running_dmg += hit_val
            if hidden:
                step_logs.append(f"• Xu {i + 1}: {coin_icon} **{coin_state}**{tag} → `???`")
            else:
                step_logs.append(f"• Xu {i + 1}: {coin_icon} **{coin_state}**{tag} → Power **`{running_power}`** (đòn **`{hit_val}`**)")
        else:
            if hidden:
                step_logs.append(f"• Xu {i + 1}: {coin_icon} **{coin_state}**{tag} → `???`")
            else:
                step_logs.append(f"• Xu {i + 1}: {coin_icon} **{coin_state}**{tag} → Phòng thủ **`{running_power}`**")

        shown = [("🟡" if flips[j] else "⚫") if j <= i else "⏳" for j in range(n)]
        is_last = i == n - 1
        title_prefix = "🏁" if is_last else "🎲"
        e = discord.Embed(
            title=f"{title_prefix} {action_title}" + (f" — Xu {i + 1}/{n}" if not is_last else " — Kết Quả"),
            description=(
                f"**{actor_name}** ({char.name}) thi triển{target_desc}!\n\n"
                f"🪙 **Xu:** {_fmt_coins(shown)}\n"
                + "\n".join(step_logs)
            ),
            color=0x2ECC71 if is_last else color,
        )
        if is_last:
            if is_defense:
                val_txt = "`???`" if hidden else f"**`{running_power}`**"
                e.add_field(name="🛡️ Power Phòng Thủ", value=val_txt, inline=True)
            else:
                dmg_txt = "`???`" if hidden else f"**`{running_dmg}`** sát thương"
                e.add_field(name="💥 Tổng Sát Thương", value=dmg_txt, inline=True)
                pw_txt = "`???`" if hidden else f"**`{running_power}`**"
                e.add_field(name="⚔️ Power Cuối", value=pw_txt, inline=True)
            if extra_lines:
                e.add_field(name="✨ Hiệu Ứng / Chi Tiết", value="\n".join(extra_lines)[:1024], inline=False)
        if image_url:
            e.set_image(url=image_url)
        frames.append(e)

    return frames


async def _play_frames(
    ctx: Any,
    frames: list[discord.Embed] | list[list[discord.Embed]],
    delays: list[float] | None = None,
    delete_after: float = AUTO_DELETE_SECONDS,
) -> discord.Message | None:
    if not frames:
        return None
    first = frames[0]
    if isinstance(first, list):
        msg = await ctx.send(embeds=first)
    else:
        msg = await ctx.send(embed=first)
    _schedule_delete(msg, delete_after)
    for idx, frame in enumerate(frames[1:], start=1):
        wait_s = delays[idx] if (delays and idx < len(delays)) else EDIT_INTERVAL_SECONDS
        await asyncio.sleep(wait_s)
        try:
            if isinstance(frame, list):
                await msg.edit(embeds=frame)
            else:
                await msg.edit(embed=frame)
        except Exception:
            break
    return msg


async def run_rp_action(
    ctx: Any,
    *,
    action: str,
    id_key: str | None,
    target_member: discord.abc.User | None = None,
    skill_query: str = "",
) -> bool:
    """Chạy roleplay showcase cho attack / focus / block / skill / ego / slots.
    Trả True nếu đã gửi embed thành công."""
    if not id_key or id_key not in IDENTITY_DB:
        await ctx.send("❌ Bạn chưa `/equip` một Identity hợp lệ để roleplay!", ephemeral=True)
        return False

    char = IDENTITY_DB[id_key]
    actor_name = ctx.author.display_name
    target_name = getattr(target_member, "display_name", None) if target_member is not None else None
    hidden = npc_profile.is_hidden(id_key)

    # ⛓️ Chế độ RP Tù Nhân (chỉ khi Owner/Admin bật !rp_tunhan on và nhắm vào @mention)
    if target_member is not None:
        try:
            from core import rp_prisoner
            _pr_msg = await rp_prisoner.maybe_capture_on_rp(ctx, target_member)
            if _pr_msg:
                await ctx.send(content=_pr_msg)
        except Exception:
            pass

    if action == "slots":
        lo, hi = slot_phase.speed_range(id_key, char)
        cap = slot_phase.BOSS_SLOT_CAP_BY_KEY.get(id_key, 3)
        n_slots = max(1, min(int(cap), 5))
        speeds = [random.randint(lo, hi) for _ in range(n_slots)]
        title = f"🎰 Ô Hành Động (Slots) — {char.name}"
        target_desc = f" (hướng về **{target_name}**)" if target_name else ""
        idle_img = _pick_valid_url(getattr(char, "image_url", None))
        skills = list(getattr(char, "skill_list", None) or [])

        # Gán riêng 1 Skill (hoặc Attack) cho MỖI Ô hành động và dựng sẵn chuỗi frame tung xu cho từng Ô
        slot_plans: list[dict[str, Any]] = []
        for idx in range(n_slots):
            sk = random.choice(skills) if skills else None
            if sk is not None:
                p_dtype = getattr(sk, "damage_type", "slash")
                p_prof = clash_bridge.make_profile(
                    sk.name, sk.dice, sk.dmg_min, sk.dmg_max,
                    getattr(sk, "coin_types", None), damage_type=str(p_dtype),
                )
                p_name = sk.name
                p_title = f"Ô {idx + 1}/{n_slots} · Kỹ Năng — {sk.name}"
                p_badge = damage_badge(p_dtype)
                p_img = _pick_valid_url(
                    get_skill_image(id_key, sk.name),
                    getattr(char, "attack_image_url", None),
                    getattr(char, "image_url", None),
                )
                p_range = (sk.dmg_min, sk.dmg_max)
                p_extra = [
                    "• Chỉ số gốc: **`??? Dice, ??? DMG, ??? CD`**"
                    if hidden else
                    f"• Chỉ số gốc: **{sk.dice} Dice, {sk.dmg_min}-{sk.dmg_max} DMG, {sk.cooldown} CD**"
                ]
            else:
                lo_a, hi_a = get_atk_range(char)
                p_dtype = getattr(char, "atk_damage_type", "slash")
                p_prof = clash_bridge.make_profile("Attack", 1, lo_a, hi_a, damage_type=str(p_dtype))
                p_name = "Attack"
                p_title = f"Ô {idx + 1}/{n_slots} · Đòn Đánh Thường"
                p_badge = damage_badge(p_dtype)
                p_img = _pick_valid_url(getattr(char, "attack_image_url", None), getattr(char, "image_url", None))
                p_range = (lo_a, hi_a)
                p_extra = None

            c_frames = _build_action_frames(
                actor_name=actor_name, target_name=target_name, id_key=id_key, char=char,
                action_title=p_title, prof=p_prof, dmg_badge_txt=p_badge,
                image_url=p_img, color=0x9B59B6, extra_lines=p_extra, min_max_range=p_range,
            )
            # Trích tổng sát thương hiển thị trên embed Slots (nếu không ẩn ???)
            final_dmg_txt = "???"
            if not hidden and c_frames:
                for f in getattr(c_frames[-1], "fields", []) or []:
                    fname = f.name if hasattr(f, "name") else (f[0] if isinstance(f, tuple) else "")
                    fval = f.value if hasattr(f, "value") else (f[1] if isinstance(f, tuple) else "")
                    if "Tổng Sát Thương" in str(fname):
                        final_dmg_txt = str(fval)
                        break
            slot_plans.append({
                "idx": idx,
                "speed": speeds[idx],
                "skill_name": p_name,
                "frames": c_frames,
                "dmg_txt": final_dmg_txt,
            })

        def _make_slot_embed(active_idx: int | None, speed_revealed: int, done_count: int) -> discord.Embed:
            lines = []
            for sp in slot_plans:
                i = sp["idx"]
                if i >= speed_revealed:
                    lines.append(f"• **Ô {i + 1}:** ⏳ Đang tung tốc độ...")
                else:
                    spd_str = "`???`" if hidden else f"⚡ **`{sp['speed']}`**"
                    if i < done_count:
                        lines.append(f"✅ **Ô {i + 1}** ({spd_str}) — **{sp['skill_name']}** → {sp['dmg_txt']}")
                    elif active_idx == i:
                        lines.append(f"▶️ **Ô {i + 1}** ({spd_str}) — **{sp['skill_name']}** *(đang tung xu...)*")
                    else:
                        lines.append(f"• **Ô {i + 1}** ({spd_str}) — **{sp['skill_name']}**")
            is_all_done = done_count >= n_slots
            if is_all_done:
                st_title = f"{title} — Hoàn Tất ({n_slots}/{n_slots} Ô)"
                col = 0x2ECC71
            elif speed_revealed < n_slots:
                st_title = f"{title} — Đang tung tốc độ ({speed_revealed}/{n_slots})"
                col = 0x5865F2
            else:
                st_title = f"{title} — Đang thực thi ({done_count + 1}/{n_slots})"
                col = 0xF39C12
            e = discord.Embed(
                title=st_title,
                description=f"**{actor_name}** thực thi **{n_slots} Ô Hành Động**{target_desc}:\n\n" + "\n".join(lines),
                color=col,
            )
            if idle_img:
                e.set_image(url=idle_img)
            return e

        paired_frames: list[list[discord.Embed]] = []
        frame_delays: list[float] = []
        # Pha 1: tung tốc độ cho cả N Ô (1 embed)
        for rev in range(1, n_slots + 1):
            paired_frames.append([_make_slot_embed(None, rev, 0)])
            frame_delays.append(EDIT_INTERVAL_SECONDS)
        # Pha 2: lần lượt chạy từng Ô 1..N (2 embed: Slots + Tung xu của Ô hiện tại)
        for s_idx, sp in enumerate(slot_plans):
            for c_idx, c_frame in enumerate(sp["frames"]):
                done_now = s_idx + 1 if c_frame is sp["frames"][-1] else s_idx
                paired_frames.append([
                    _make_slot_embed(None if done_now > s_idx else s_idx, n_slots, done_now),
                    c_frame,
                ])
                # Dừng 30s trước khi chuyển sang Ô/Skill kế tiếp để GIF chạy hết
                is_first_of_next_skill = (s_idx > 0 and c_idx == 0)
                frame_delays.append(SKILL_TRANSITION_SECONDS if is_first_of_next_skill else EDIT_INTERVAL_SECONDS)

        await _play_frames(ctx, paired_frames, delays=frame_delays, delete_after=SLOTS_AUTO_DELETE_SECONDS)
        return True

    if action == "attack":
        lo, hi = get_atk_range(char)
        dtype = getattr(char, "atk_damage_type", "slash")
        prof = clash_bridge.make_profile("Attack", 1, lo, hi, damage_type=str(dtype))
        img = _pick_valid_url(getattr(char, "attack_image_url", None), getattr(char, "image_url", None))
        frames = _build_action_frames(
            actor_name=actor_name, target_name=target_name, id_key=id_key, char=char,
            action_title="Đòn Đánh Thường (Attack)", prof=prof,
            dmg_badge_txt=damage_badge(dtype), image_url=img, color=0xE74C3C,
            min_max_range=(lo, hi),
        )
        await _play_frames(ctx, frames)
        return True

    if action == "focus":
        lo, hi = get_atk_range(char)
        dtype = getattr(char, "atk_damage_type", "slash")
        prof = clash_bridge.make_profile("Focus", 1, hi, hi, damage_type=str(dtype))
        img = _pick_valid_url(
            getattr(char, "secondary_attack_image_url", None),
            getattr(char, "attack_image_url", None),
            getattr(char, "image_url", None),
        )
        frames = _build_action_frames(
            actor_name=actor_name, target_name=target_name, id_key=id_key, char=char,
            action_title="Đòn Tụ Lực (Focus)", prof=prof,
            dmg_badge_txt=damage_badge(dtype), image_url=img, color=0xE67E22,
            fixed_dmg_override=None if npc_profile.fixed_damage(id_key) is not None else hi,
        )
        await _play_frames(ctx, frames)
        return True

    if action == "block":
        guard = get_guard_skill(id_key)
        if guard:
            prof = clash_bridge.defense_profile(guard)
            g_name = guard.get("name", "Block")
            extra = [f"• Loại: **{'Clashable Counter' if is_counter(guard) else 'Guard'}**"]
        else:
            lo, hi = get_def_range(char)
            prof = clash_bridge.make_profile("Block", 1, lo, hi)
            g_name = "Block"
            extra = ["• Phòng thủ cơ bản theo chỉ số DEF"]
        img = _pick_valid_url(getattr(char, "block_image_url", None), getattr(char, "image_url", None))
        frames = _build_action_frames(
            actor_name=actor_name, target_name=target_name, id_key=id_key, char=char,
            action_title=f"Phòng Thủ — {g_name}", prof=prof,
            dmg_badge_txt="🛡️", image_url=img, color=0x3498DB,
            extra_lines=extra, is_defense=True,
        )
        await _play_frames(ctx, frames)
        return True

    if action == "skill":
        sk = _resolve_skill(char, skill_query)
        if sk is None:
            await ctx.send(f"❌ Không tìm thấy Skill `{skill_query}` trên **{char.name}**!", ephemeral=True)
            return False
        dtype = getattr(sk, "damage_type", "slash")
        c_types = getattr(sk, "coin_types", None)
        prof = clash_bridge.make_profile(sk.name, sk.dice, sk.dmg_min, sk.dmg_max, c_types, damage_type=str(dtype))
        img = _pick_valid_url(
            get_skill_image(id_key, sk.name),
            getattr(char, "attack_image_url", None),
            getattr(char, "image_url", None),
        )
        extra = []
        if not hidden:
            extra.append(f"• Chỉ số gốc: **{sk.dice} Dice, {sk.dmg_min}-{sk.dmg_max} DMG, {sk.cooldown} CD**")
        else:
            extra.append("• Chỉ số gốc: **`??? Dice, ??? DMG, ??? CD`**")
        frames = _build_action_frames(
            actor_name=actor_name, target_name=target_name, id_key=id_key, char=char,
            action_title=f"Kỹ Năng — {sk.name}", prof=prof,
            dmg_badge_txt=damage_badge(dtype), image_url=img, color=0x9B59B6,
            extra_lines=extra, min_max_range=(sk.dmg_min, sk.dmg_max),
        )
        await _play_frames(ctx, frames)
        return True

    if action == "ego":
        ego = get_ego_skill(id_key) or {}
        if not ego:
            await ctx.send(f"❌ **{char.name}** chưa có dữ liệu E.G.O để roleplay!", ephemeral=True)
            return False
        e_name = ego.get("name", "E.G.O")
        e_dice = max(1, int(ego.get("dice", 1) or 1))
        e_min = int(ego.get("min", 30) or 0)
        e_max = int(ego.get("max", 60) or 0)
        e_cost = int(ego.get("cost", 20) or 0)
        e_type = ego.get("type", "sử dụng")
        prof = clash_bridge.make_profile(e_name, e_dice, e_min, e_max)
        img = _pick_valid_url(ego.get("image_url"), getattr(char, "image_url", None))
        hide_ego = npc_profile.hide_ego(id_key)
        extra = [
            f"• Loại: **{e_type}**",
            f"• Chi phí: **{'???' if hide_ego else f'{e_cost}'}** SP/HP",
        ]
        if ego.get("desc"):
            extra.append(f"• *{str(ego['desc'])[:200]}*")
        frames = _build_action_frames(
            actor_name=actor_name, target_name=target_name, id_key=id_key, char=char,
            action_title=f"E.G.O — {e_name}", prof=prof,
            dmg_badge_txt="🌟", image_url=img, color=0xF1C40F,
            extra_lines=extra, min_max_range=(e_min, e_max),
        )
        await _play_frames(ctx, frames)
        return True

    return False
