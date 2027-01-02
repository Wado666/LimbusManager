"""cogs/day_gieng.py — Đợt 1 sự kiện cốt truyện THE WELL: BENEATH L CORP (L Corp v6 / thiết kế dungeon v2).

Gồm:
- !dg_forum #forum : [Admin/Owner] chọn kênh Forum mặc định cho THE WELL: BENEATH L CORP.
- !dg              : Mở Sảnh Chờ (ghim trên Forum nếu đã cấu hình) với nút Tham gia / Rời,
                     Chọn vai trò, chọn Bot/Người cầm Vergilius / Kali / Garion, Bắt đầu Cổng.
- !dg_cong         : Chạy Cổng Vergilius (3 câu hỏi mỗi câu 30s -> Đòn thử/Clash/Thuyết phục cuối).
- !dg_status       : Xem trạng thái lượt chạy (Niềm Tin, Gắn Kết, Thẻ Tên, Chìa Khóa, Cảnh Báo...).
"""
from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands

from config import CREATOR_ID
from core.day_gieng_run import (
    DayGiengRun,
    load_runs,
    save_runs,
    load_forum_channels,
    save_forum_channels,
)
from data import day_gieng_story as S
from data import day_gieng_chapters as C
from data import day_gieng_cinematic as CN
from core import day_gieng_cinema as cinema

LOG = logging.getLogger("limbus.day_gieng")


def _get_scene_image(scene_key: str) -> str | None:
    """Lấy URL ảnh/GIF riêng trong S.SCENE_IMAGES; nếu trống thì tự fallback về IDENTITY_DB."""
    raw = (S.SCENE_IMAGES.get(scene_key) or "").strip()
    if raw.startswith(("http://", "https://")):
        return raw
    try:
        from core.day_gieng_battle import BOT_KEY_MAP
        from data.identities import IDENTITY_DB
        db_key = BOT_KEY_MAP.get(scene_key, scene_key)
        if db_key == "garion":
            db_key = "arbiter - garion" if "arbiter - garion" in IDENTITY_DB else "garion"
        char = IDENTITY_DB.get(db_key)
        if char is not None:
            url = getattr(char, "image_url", None)
            if isinstance(url, str) and url.strip().startswith(("http://", "https://")):
                return url.strip()
    except Exception:
        pass
    return None


def _apply_img(embed: discord.Embed, scene_key: str) -> discord.Embed:
    url = _get_scene_image(scene_key)
    if url:
        embed.set_image(url=url)
    return embed


async def _play_beats(channel: discord.abc.Messageable, beats: list[tuple[str, str, int, str | None]],
                      delay: float = S.DRAMATIC_PAUSE_SECONDS) -> None:
    """Chạy chuỗi nhịp thoại có khoảng nghỉ (giống hồi ức Roland/Angelica)."""
    for idx, (title, desc, color, img_key) in enumerate(beats):
        emb = discord.Embed(title=title, description=desc, color=color)
        if img_key:
            _apply_img(emb, img_key)
        await channel.send(embed=emb)
        if idx < len(beats) - 1 and delay > 0:
            await asyncio.sleep(delay)


class _RememberedNameModal(discord.ui.Modal, title="Kể tên một người bạn chưa cứu được"):
    name_input = discord.ui.TextInput(
        label="Tên người đó",
        placeholder="Gõ một cái tên...",
        max_length=80,
        required=True,
    )

    def __init__(self, cog: "DayGiengCog", run: DayGiengRun):
        super().__init__(timeout=60)
        self.cog = cog
        self.run = run

    async def on_submit(self, interaction: discord.Interaction):
        if self.run.boss_room_thread_id:
            return await interaction.response.send_message(
                "⚔️ Trận **Vergilius** đang diễn ra! Hãy hoàn thành trận tại post **🎛️ L Corp · Điều khiển** trước khi đi tiếp.",
                ephemeral=True,
            )
        res = self.run.resolve_gate_persuasion("name", str(self.name_input.value))
        self.cog._persist()
        await interaction.response.send_message(content=f"-# Đã gõ tên: **{res.get('name', self.name_input.value)}**", ephemeral=True)
        if interaction.channel is None:
            return
        if res["passed"]:
            await cinema.send_rp_block(
                interaction.channel,
                (
                    f"*Bạn đã gõ: **{res['name']}***\n"
                    f"**Vergilius:** {res['reply']}\n"
                    f"{S.GATE_PASS_LINE}"
                ),
            )
            await interaction.channel.send(view=_ContinueView(self.cog, self.run, label="Bước vào Tầng 1"))
        else:
            await cinema.send_rp_block(interaction.channel, f"-# {res['reply']}")


class _GatePersuasionView(discord.ui.View):
    def __init__(self, cog: "DayGiengCog", run: DayGiengRun):
        super().__init__(timeout=60)
        self.cog = cog
        self.run = run
        self.done = False
        for opt in S.GATE_PERSUASION_OPTIONS:
            btn = discord.ui.Button(
                label=opt["label"][:80],
                style=discord.ButtonStyle.primary if opt["kind"] == "input" else discord.ButtonStyle.secondary,
            )
            btn.callback = self._make_cb(opt["key"])
            self.add_item(btn)

    def _make_cb(self, opt_key: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Chỉ thành viên trong đội mới chọn được.", ephemeral=True)
            if self.done:
                return await interaction.response.send_message("Đã chốt lựa chọn rồi.", ephemeral=True)
            if self.run.boss_room_thread_id:
                return await interaction.response.send_message(
                    "⚔️ Trận **Vergilius** đang diễn ra! Hãy hoàn thành trận tại post **🎛️ L Corp · Điều khiển** trước khi đi tiếp.",
                    ephemeral=True,
                )
            if opt_key == "name":
                self.done = True
                self.stop()
                return await interaction.response.send_modal(_RememberedNameModal(self.cog, self.run))
            self.done = True
            self.stop()
            res = self.run.resolve_gate_persuasion(opt_key)
            self.cog._persist()
            await interaction.response.defer()
            try:
                await interaction.message.delete()
            except Exception:
                pass
            if interaction.channel is None:
                return
            if res["passed"]:
                await cinema.send_rp_block(
                    interaction.channel,
                    (
                        f"*Cánh cửa mở ra.*\n"
                        f"**Vergilius:** {res['reply']}\n"
                        f"{S.GATE_PASS_LINE}"
                    ),
                )
                await interaction.channel.send(view=_ContinueView(self.cog, self.run, label="Bước vào Tầng 1"))
            else:
                await cinema.send_rp_block(
                    interaction.channel,
                    (
                        f"**Vergilius:** {res['reply']}\n"
                        f"-# Thất bại ở cổng. Đội có thể chuẩn bị lại và thử !dg_cong sau."
                    ),
                )

        return callback


class _GateQuestionView(discord.ui.View):
    def __init__(self, run: DayGiengRun, question: dict):
        super().__init__(timeout=S.GATE_QUESTION_TIMEOUT)
        self.run = run
        self.question = question
        self.votes: dict[int, str] = {}
        self.resolved_event = asyncio.Event()
        self.chosen_key: str | None = None
        for opt in question["options"]:
            btn = discord.ui.Button(label=opt["label"][:80], style=discord.ButtonStyle.primary)
            btn.callback = self._make_cb(opt["key"])
            self.add_item(btn)

    def _make_cb(self, opt_key: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Bạn không ở trong đội THE WELL: BENEATH L CORP.", ephemeral=True)
            self.votes[interaction.user.id] = opt_key
            await interaction.response.send_message(
                f"✅ Đã ghi nhận phiếu của bạn ({len(self.votes)}/{len(self.run.members)}).",
                ephemeral=True,
            )
            if len(self.votes) >= len(self.run.members):
                self.chosen_key = self.run.resolve_vote(self.votes, opt_key)
                self.resolved_event.set()
                self.stop()

        return callback

    async def on_timeout(self):
        if self.votes:
            self.chosen_key = self.run.resolve_vote(self.votes, None)  # type: ignore[arg-type]
        else:
            self.chosen_key = None
        self.resolved_event.set()


class _LobbyView(discord.ui.View):
    def __init__(self, cog: "DayGiengCog", run: DayGiengRun):
        super().__init__(timeout=3600)
        self.cog = cog
        self.run = run
        self._build()

    def _build(self):
        self.clear_items()
        btn_join = discord.ui.Button(label="Tham gia", style=discord.ButtonStyle.success, emoji="➕", row=0)
        btn_join.callback = self._join
        btn_leave = discord.ui.Button(label="Rời đội", style=discord.ButtonStyle.secondary, emoji="🚪", row=0)
        btn_leave.callback = self._leave
        btn_start = discord.ui.Button(label="Bắt đầu Cổng Vergilius", style=discord.ButtonStyle.danger, emoji="🔥", row=0)
        btn_start.callback = self._start_gate
        self.add_item(btn_join)
        self.add_item(btn_leave)
        self.add_item(btn_start)

        role_opts = [
            discord.SelectOption(label=r["label"], value=k, emoji=r["emoji"], description=r["desc"][:100])
            for k, r in S.TEAM_ROLES.items()
        ]
        sel_role = discord.ui.Select(placeholder="Chọn vai trò (không đổi chỉ số)", options=role_opts, row=1)
        sel_role.callback = self._pick_role(sel_role)
        self.add_item(sel_role)

        for slot_key, label, row in (("vergilius", "Vergilius", 2), ("kali", "Kali", 2), ("garion", "Garion", 2)):
            cur = self.run.controllers.get(slot_key)
            tag = "Bot" if cur is None else "Người"
            btn = discord.ui.Button(
                label=f"{label}: {tag}",
                style=discord.ButtonStyle.primary if cur is not None else discord.ButtonStyle.secondary,
                row=row,
            )
            btn.callback = self._toggle_controller(slot_key)
            self.add_item(btn)

    async def _redraw(self, interaction: discord.Interaction):
        self.cog._persist()
        self._build()
        await interaction.response.edit_message(embed=self.cog._lobby_embed(self.run), view=self)

    async def _join(self, interaction: discord.Interaction):
        added = self.run.join(interaction.user.id)
        if not added:
            return await interaction.response.send_message("Bạn đã ở trong đội rồi.", ephemeral=True)
        await self._redraw(interaction)

    async def _leave(self, interaction: discord.Interaction):
        removed = self.run.leave(interaction.user.id)
        if not removed:
            return await interaction.response.send_message("Đội trưởng không rời được hoặc bạn chưa tham gia.", ephemeral=True)
        await self._redraw(interaction)

    def _pick_role(self, sel: discord.ui.Select):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                self.run.join(interaction.user.id)
            self.run.set_role(interaction.user.id, sel.values[0])
            await self._redraw(interaction)

        return callback

    def _toggle_controller(self, slot_key: str):
        async def callback(interaction: discord.Interaction):
            if not self.cog._can_control_npc(interaction.user):
                return await interaction.response.send_message(
                    "❌ Chỉ **Owner**, **Admin**, hoặc người có role **Storyteller** mới nhận điều khiển NPC (Vergilius / Kali / Garion).",
                    ephemeral=True,
                )
            cur = self.run.controllers.get(slot_key)
            new_owner = None if cur == interaction.user.id else interaction.user.id
            ok, msg = self.run.set_controller(slot_key, new_owner)
            if not ok:
                return await interaction.response.send_message(f"❌ {msg}", ephemeral=True)
            await self._redraw(interaction)

        return callback

    async def _start_gate(self, interaction: discord.Interaction):
        if interaction.user.id != self.run.leader_id and interaction.user.id != CREATOR_ID:
            return await interaction.response.send_message("❌ Chỉ đội trưởng mới mở Cổng Vergilius.", ephemeral=True)
        await interaction.response.send_message("🚪 Đang mở **Cổng Vergilius**...", ephemeral=True)
        await self.cog.run_vergilius_gate(interaction.channel, self.run)


class DayGiengCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.runs: dict[int, DayGiengRun] = load_runs()
        self.forum_channels: dict[int, int] = load_forum_channels()
        for gid, r in self.runs.items():
            if r.forum_channel_id and gid not in self.forum_channels:
                self.forum_channels[gid] = int(r.forum_channel_id)

    def _persist(self) -> None:
        try:
            for gid, fid in self.forum_channels.items():
                if gid in self.runs:
                    self.runs[gid].forum_channel_id = fid
            save_runs(self.runs)
            save_forum_channels(self.forum_channels)
        except Exception:
            LOG.warning("Không lưu được data/day_gieng_state.json", exc_info=True)

    def _is_admin(self, member: discord.abc.User) -> bool:
        if member.id == CREATOR_ID:
            return True
        guild = getattr(member, "guild", None)
        if guild is not None and getattr(guild, "owner_id", None) == member.id:
            return True
        perms = getattr(member, "guild_permissions", None)
        return bool(perms and perms.administrator)

    def _can_control_npc(self, member: discord.abc.User) -> bool:
        """Owner / Admin / role Storyteller được phép điều khiển NPC cốt truyện (Vergilius/Kali/Garion/Elite)."""
        if self._is_admin(member):
            return True
        roles = getattr(member, "roles", None) or []
        return any("storyteller" in str(getattr(r, "name", "")).lower() for r in roles)

    def _lobby_embed(self, run: DayGiengRun) -> discord.Embed:
        members_lines = []
        for uid in run.members:
            rk = run.roles.get(uid)
            r_txt = f" — {S.TEAM_ROLES[rk]['emoji']} {S.TEAM_ROLES[rk]['label']}" if rk in S.TEAM_ROLES else ""
            crown = " 👑" if uid == run.leader_id else ""
            members_lines.append(f"• <@{uid}>{crown}{r_txt}")

        def _ctrl_str(k: str) -> str:
            cid = run.controllers.get(k)
            return "🤖 Bot" if cid is None else f"<@{cid}>"

        emb = discord.Embed(
            title=f"🕯️ {S.INTRO_TITLE} — Sảnh Chờ",
            description=f"{S.INTRO_VERSE}\n\n{run.status_summary()}",
            color=0x8E1E24,
        )
        _apply_img(emb, "intro")
        emb.add_field(
            name=f"Đội ({len(run.members)} người)",
            value="\n".join(members_lines) if members_lines else "*(Chưa có ai)*",
            inline=False,
        )
        emb.add_field(
            name="Điều khiển (Bot / Người)",
            value=(
                f"• **Vergilius:** {_ctrl_str('vergilius')} *(trong đội)*\n"
                f"• **Kali:** {_ctrl_str('kali')} *(trong đội)*\n"
                f"• **Garion:** {_ctrl_str('garion')} *(ngoài đội)*"
            ),
            inline=False,
        )
        return emb

    @commands.command(name="dg_forum", help="[Admin/Owner] Đặt kênh Forum mặc định cho sự kiện THE WELL: BENEATH L CORP.")
    @commands.guild_only()
    async def dg_forum(self, ctx: commands.Context, channel: discord.ForumChannel):
        if not self._is_admin(ctx.author):
            return await ctx.send("❌ Chỉ Admin hoặc Owner mới đặt được kênh Forum.", ephemeral=True)
        self.forum_channels[ctx.guild.id] = channel.id
        if ctx.guild.id in self.runs:
            self.runs[ctx.guild.id].forum_channel_id = channel.id
            self._persist()
        await ctx.send(f"✅ Đã đặt kênh Forum cho **THE WELL: BENEATH L CORP**: {channel.mention}")

    @commands.command(name="dg", aliases=["daygieng"], help="Mở Sảnh Chờ sự kiện cốt truyện THE WELL: BENEATH L CORP (bản 6).")
    @commands.guild_only()
    async def dg(self, ctx: commands.Context):
        gid = ctx.guild.id
        forum_id = self.forum_channels.get(gid)
        run = self.runs.get(gid)
        if run is None or run.phase in ("ended", "failed"):
            run = DayGiengRun(
                guild_id=gid,
                leader_id=ctx.author.id,
                lobby_channel_id=ctx.channel.id,
                forum_channel_id=forum_id,
            )
            self.runs[gid] = run
            self._persist()

        view = _LobbyView(self, run)
        emb = self._lobby_embed(run)

        if forum_id and not run.lobby_thread_id:
            forum = ctx.guild.get_channel(forum_id)
            if isinstance(forum, discord.ForumChannel):
                try:
                    created = await forum.create_thread(name="Sảnh Chờ — THE WELL: BENEATH L CORP", embed=emb, view=view)
                    thread = created.thread
                    run.lobby_thread_id = thread.id
                    try:
                        await created.message.pin()
                    except Exception:
                        pass
                    self._persist()
                    return await ctx.send(f"🕯️ Đã mở Sảnh Chờ trên Forum: {thread.mention}")
                except Exception:
                    LOG.warning("Không tạo được bài Forum cho THE WELL: BENEATH L CORP, fallback về kênh hiện tại", exc_info=True)

        await ctx.send(embed=emb, view=view)

    @commands.command(name="dg_status", help="Xem trạng thái lượt chạy THE WELL: BENEATH L CORP hiện tại.")
    @commands.guild_only()
    async def dg_status(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP nào. Gõ `!dg` để mở Sảnh Chờ.", ephemeral=True)
        await ctx.send(embed=self._lobby_embed(run))

    async def _delete_thread_safe(self, guild: discord.Guild, thread_id: int | None) -> bool:
        if not thread_id:
            return False
        thread = guild.get_channel_or_thread(thread_id)
        if thread is None:
            try:
                thread = await self.bot.fetch_channel(thread_id)
            except Exception:
                return False
        try:
            await thread.delete()
            return True
        except Exception:
            LOG.warning("Không xoá được post Forum THE WELL: BENEATH L CORP %s", thread_id, exc_info=True)
            return False

    async def move_to_location_post(
        self,
        guild: discord.Guild,
        run: DayGiengRun,
        title: str,
        fallback_channel: discord.abc.Messageable,
    ) -> discord.abc.Messageable:
        """Di chuyển sang địa điểm L Corp mới:
        - Nếu đã có post cốt truyện (khác Sảnh Chờ) -> ĐỔI TÊN post đó, giữ LOCK & GHIM (không spam tạo post mới).
        - Nếu chưa có -> tạo mới, LOCK & GHIM tin đầu tiên.
        """
        from core import day_gieng_bossroom as BR

        forum_id = run.forum_channel_id or self.forum_channels.get(guild.id)
        forum = guild.get_channel(forum_id) if forum_id else None
        if not isinstance(forum, discord.ForumChannel):
            return fallback_channel

        prev_thread_id = run.active_thread_id
        # Lưu backup trạng thái trước khi rời địa điểm cũ
        run.location_history.append({
            "title": title,
            "chapter_index": run.chapter_index,
            "floor": run.floor,
            "phase": run.phase,
        })
        if len(run.location_history) > 25:
            run.location_history = run.location_history[-25:]

        if prev_thread_id and prev_thread_id != run.lobby_thread_id:
            cur = guild.get_channel_or_thread(prev_thread_id)
            if cur is None:
                try:
                    cur = await self.bot.fetch_channel(prev_thread_id)
                except Exception:
                    cur = None
            if isinstance(cur, discord.Thread):
                try:
                    await cur.edit(name=title[:100])
                except Exception:
                    LOG.warning("Không đổi tên được post cốt truyện %s sang '%s'", prev_thread_id, title, exc_info=True)
                await BR.set_thread_locked(cur, True)
                await BR.pin_starter_message(cur, True)
                try:
                    await cur.send(
                        content=f"```ansi\n[HỆ THỐNG] Địa điểm hiện tại: {title}\n```\n-# Sảnh Chờ vẫn giữ nguyên để trò chuyện · Gõ `!dg_ve` để quay lại địa điểm trước."
                    )
                except Exception:
                    pass
                self._persist()
                return cur

        try:
            kwargs: dict[str, Any] = {
                "content": f"```ansi\n[HỆ THỐNG] Địa điểm hiện tại: {title}\n```\n-# Sảnh Chờ vẫn giữ nguyên để trò chuyện · Gõ `!dg_ve` để quay lại địa điểm trước.",
            }
            if forum.flags.require_tag and forum.available_tags:
                kwargs["applied_tags"] = forum.available_tags[:1]
            created = await forum.create_thread(name=title[:100], **kwargs)
            new_thread = created.thread
            run.active_thread_id = new_thread.id
            await BR.pin_starter_message(new_thread, True)
            await BR.set_thread_locked(new_thread, True)
            self._persist()
            return new_thread
        except Exception:
            LOG.warning("Không tạo được post địa điểm Forum '%s', fallback về kênh hiện tại", title, exc_info=True)
            return fallback_channel

    async def wipe_run_posts(self, guild: discord.Guild, run: DayGiengRun, reason: str) -> None:
        """Xoá toàn bộ post event (Boss Room, Highlight, Địa điểm L Corp, Sảnh Chờ) & buộc đi lại."""
        active_d = getattr(self.bot, "active_dungeons", {})
        for ch_id in (run.control_thread_id, run.active_thread_id, run.lobby_thread_id, run.lobby_channel_id):
            if not ch_id:
                continue
            cur = active_d.get(ch_id)
            if cur is not None and getattr(cur, "event_tag", None) == "day_gieng":
                active_d.pop(ch_id, None)

        origin = guild.get_channel(run.lobby_channel_id) if run.lobby_channel_id else None
        ids = [
            run.boss_room_thread_id,
            run.control_thread_id,
            run.highlight_thread_id,
            run.active_thread_id,
            run.lobby_thread_id,
        ]
        run.phase = "ended"
        run.ending = "Hết giờ Poll"
        self.runs.pop(guild.id, None)
        self._persist()

        seen: set[int] = set()
        for tid in ids:
            if tid and tid not in seen:
                seen.add(tid)
                await self._delete_thread_safe(guild, tid)

        if origin is not None:
            try:
                await origin.send(
                    f"⏰ **Lượt chạy THE WELL: BENEATH L CORP đã bị huỷ!**\n"
                    f"Lý do: {reason}\n"
                    f"Toàn bộ post đã được xoá — gõ **`!dg`** để bắt đầu lại từ đầu!"
                )
            except Exception:
                pass

    async def close_combat_posts(self, guild: discord.Guild, run: DayGiengRun) -> None:
        """Xoá sạch các post chiến đấu (Boss Room, Điều khiển, Highlight) sau khi trận kết thúc."""
        active_d = getattr(self.bot, "active_dungeons", {})
        for ch_id in (run.control_thread_id, run.boss_room_thread_id, run.highlight_thread_id):
            if ch_id:
                cur = active_d.get(ch_id)
                if cur is not None and getattr(cur, "event_tag", None) == "day_gieng":
                    active_d.pop(ch_id, None)

        ids = [run.boss_room_thread_id, run.control_thread_id, run.highlight_thread_id]
        run.boss_room_thread_id = None
        run.control_thread_id = None
        run.highlight_thread_id = None
        self._persist()

        seen: set[int] = set()
        for tid in ids:
            if tid and tid not in seen and tid != run.lobby_thread_id:
                seen.add(tid)
                await self._delete_thread_safe(guild, tid)

        # Ghim lại & giữ khoá post cốt truyện sau khi kết thúc giao chiến
        if run.active_thread_id and run.active_thread_id != run.lobby_thread_id:
            story_ch = guild.get_channel_or_thread(run.active_thread_id)
            if isinstance(story_ch, discord.Thread):
                from core import day_gieng_bossroom as BR
                await BR.pin_starter_message(story_ch, True)
                await BR.set_thread_locked(story_ch, True)

    async def advance_story_auto(
        self,
        guild: discord.Guild,
        run: DayGiengRun,
        fallback_channel: discord.abc.Messageable,
    ) -> None:
        """Cốt truyện TỰ DẪN người chơi sang cảnh / tầng tiếp theo (không cần gõ !dg_tiep)."""
        idx = run.chapter_index
        story_ch = (
            guild.get_channel_or_thread(run.active_thread_id)
            if run.active_thread_id else None
        ) or fallback_channel

        if idx == 0:
            await cinema.send_rp_block(
                story_ch,
                (
                    "```ansi\n[HỆ THỐNG] Tầng 1 · Sảnh tiếp tân\n```\n"
                    "*Sảnh tiếp tân sáng trắng. Một cô gái ngồi sau bàn với cuốn sổ chấm công dày cộp.*\n"
                    "*Trên cổ cô là chiếc bao thẻ trống. Tên cô viết nhỏ ở góc bìa cuốn sổ.*\n"
                    "-# Bấm nút bên dưới để gọi đúng tên cô."
                ),
            )
            mira_url = _get_scene_image("mira")
            if mira_url:
                await story_ch.send(content=mira_url)
            await story_ch.send(view=_MiraView(self, run))
            return

        if 1 <= idx <= len(C.CHAPTERS):
            await self._run_chapter_rp_flow(story_ch, run, C.CHAPTERS[idx - 1])
            return

        if idx == 10:
            name_echo = f"\n-# *Cái tên bạn đã gõ ở cổng hiện lên mặt nước: {run.remembered_name}*" if run.remembered_name else ""
            await cinema.send_rp_block(
                story_ch,
                (
                    "```ansi\n[HỆ THỐNG] Tầng 19 · Ban Kiến Trúc · “Giọng dưới đáy”\n```\n"
                    "-# **Mảnh 7 — Thứ còn lại.** Sàn là mặt nước. Một giọng nữ ấm đến mức ai cũng muốn ngồi xuống.\n"
                    "**Giọng dưới đáy:** “Mọi người mệt rồi. Để mình giữ hết cho. Chỉ cần đừng đi nữa.”"
                    f"{name_echo}"
                ),
            )
            f19_url = _get_scene_image("floor_19")
            if f19_url:
                await story_ch.send(content=f19_url)
            picked, _ = await cinema.run_poll(
                story_ch,
                prompt="Tầng 19 — Bạn sẽ ở lại hay đi tiếp?",
                options=[("stay", "Ở lại."), ("go", "Đi tiếp xuống Tầng 20")],
                allowed_voters=run.members,
                timeout=180.0,
                tag="floor_19",
            )
            if picked == "stay":
                res = run.finalize_ending("dream")
                self._persist()
                await cinema.send_rp_block(
                    story_ch,
                    f"```ansi\n[KẾT CỤC] {res['ending']}\n```\n*{res['desc']}*",
                )
                return
            run.chapter_index = 11
            run.floor = 20
            self._persist()
            await cinema.send_rp_block(story_ch, "*Đội đã hồi phục và bước xuống Tầng 20: Trọng Tài.*")
            await self._send_garion_scene(story_ch, run)
            return

        await self._send_garion_scene(story_ch, run)

    async def handle_event_battle_cleared(
        self,
        guild: discord.Guild,
        channel: discord.abc.Messageable,
        drun: Any,
        outcome: dict[str, Any],
    ) -> None:
        """Gọi tự động từ combat.py ngay khi tổ đội thắng 1 trận event THE WELL: BENEATH L CORP."""
        run = self.runs.get(guild.id)
        if run is None:
            return
        enemy = (getattr(drun, "enemies", {}) or {}).get(1, {})
        enemy_key = str(enemy.get("equip_key", "") or "").lower()
        enemy_name = str(enemy.get("name", "Mục tiêu"))

        # 1. Đóng toàn bộ post chiến đấu (Boss Room, Điều khiển, Highlight)
        await self.close_combat_posts(guild, run)

        # 2. Quay về post cốt truyện đang đứng (hoặc Sảnh Chờ)
        story_ch = (
            guild.get_channel_or_thread(run.active_thread_id)
            if run.active_thread_id else None
        ) or (
            guild.get_channel_or_thread(run.lobby_thread_id)
            if run.lobby_thread_id else None
        ) or channel

        humans = [p for p in getattr(drun, "players", {}).values() if not p.get("is_story_ally")]
        alive_h = sum(1 for p in humans if p.get("hp", 0) > 0)
        total_h = len(humans) or len(run.members) or 1

        from core import day_gieng_bossroom as BR
        await cinema.send_rp_block(
            story_ch,
            BR.format_boss_room_end(enemy_name, victory=True, alive_count=alive_h, total_count=total_h),
        )

        # 3. Cốt truyện tự dẫn tiếp tuỳ theo kẻ địch vừa bị đánh bại
        if run.phase == "gate" or "vergilius" in enemy_key:
            run.pass_gate()
            self._persist()
            await cinema.send_rp_block(
                story_ch,
                (
                    "*Vergilius thu kiếm lại. Ánh đỏ trong mắt ông lắng xuống.*\n"
                    f"{S.GATE_PASS_LINE}"
                ),
            )
            await asyncio.sleep(1.5)
            await self.advance_story_auto(guild, run, story_ch)
            return

        if 1 <= run.chapter_index <= len(C.CHAPTERS):
            ch = C.CHAPTERS[run.chapter_index - 1]
            await asyncio.sleep(1.2)
            await self._continue_chapter_after_battle(story_ch, run, ch)
            return

        if run.chapter_index >= 11:
            await self._send_garion_scene(story_ch, run)

    @commands.command(name="dg_ve", help="Quay lại địa điểm L Corp trước đó (xoá post hiện tại, mở lại post backup).")
    @commands.guild_only()
    async def dg_ve(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP.", ephemeral=True)
        if ctx.author.id != run.leader_id and not self._is_admin(ctx.author):
            return await ctx.send("❌ Chỉ đội trưởng hoặc Admin mới quay lại địa điểm cũ.", ephemeral=True)
        if len(run.location_history) < 2:
            return await ctx.send("⚠️ Chưa có địa điểm trước đó để quay lại.", ephemeral=True)

        # Bỏ hiện tại, khôi phục địa điểm liền trước
        run.location_history.pop()
        prev = run.location_history.pop()
        run.chapter_index = int(prev.get("chapter_index", run.chapter_index))
        run.floor = int(prev.get("floor", run.floor))
        run.phase = str(prev.get("phase", run.phase))
        prev_title = str(prev.get("title", f"Tầng {run.floor} — L Corp"))
        self._persist()

        target = await self.move_to_location_post(ctx.guild, run, prev_title, ctx.channel)
        if target.id != ctx.channel.id:
            await target.send(f"-# Đã quay lại **{prev_title}** từ bản backup.")
            lobby = ctx.guild.get_channel_or_thread(run.lobby_thread_id) if run.lobby_thread_id else None
            if lobby is not None:
                try:
                    await lobby.send(f"↩️ Đội đã quay lại: {target.mention}")
                except Exception:
                    pass
        else:
            await ctx.send(f"↩️ Đã khôi phục trạng thái về **{prev_title}**. Gõ `!dg_tiep` để tiếp tục.")

    @commands.command(name="dg_quit", aliases=["dg_huy", "dg_reset"], help="Huỷ / thoát lượt chạy THE WELL: BENEATH L CORP hiện tại và xoá bài Sảnh Chờ trên Forum.")
    @commands.guild_only()
    async def dg_quit(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            # Nếu không còn run active nhưng Admin/Owner gõ !dg_quit -> dọn sạch các post event mồ côi trên Forum
            if self._is_admin(ctx.author):
                forum_id = self.forum_channels.get(ctx.guild.id)
                forum = ctx.guild.get_channel(forum_id) if forum_id else None
                prefixes = ("🔒 Boss Room", "✨ L Corp · Highlight", "🎛️ L Corp · Điều khiển", "Sảnh Chờ — THE WELL", "Cổng The Outskirts")
                deleted = 0
                if isinstance(forum, discord.ForumChannel):
                    for th in list(getattr(forum, "threads", ()) or ()):
                        if th.name.startswith(prefixes):
                            if await self._delete_thread_safe(ctx.guild, th.id):
                                deleted += 1
                if deleted > 0:
                    if isinstance(ctx.channel, discord.Thread) and ctx.channel.name.startswith(prefixes):
                        return
                    return await ctx.send(f"🧹 Đã dọn **{deleted}** post event còn sót lại trên Forum.")
            return await ctx.send("❌ Hiện không có lượt chạy THE WELL: BENEATH L CORP nào để huỷ.", ephemeral=True)
        if ctx.author.id != run.leader_id and not self._is_admin(ctx.author):
            return await ctx.send("❌ Chỉ đội trưởng hoặc Admin/Owner mới huỷ được lượt chạy.", ephemeral=True)
        # Dọn trận đánh event đang mở ở kênh hiện tại hoặc trong thread Sảnh Chờ / địa điểm (nếu có)
        active_d = getattr(self.bot, "active_dungeons", {})
        for ch_id in (ctx.channel.id, run.control_thread_id, run.active_thread_id, run.lobby_thread_id, run.lobby_channel_id):
            if not ch_id:
                continue
            cur = active_d.get(ch_id)
            if cur is not None and getattr(cur, "event_tag", None) == "day_gieng":
                active_d.pop(ch_id, None)

        thread_id = run.lobby_thread_id
        active_thread_id = run.active_thread_id
        control_thread_id = run.control_thread_id
        highlight_thread_id = run.highlight_thread_id
        boss_room_thread_id = run.boss_room_thread_id
        origin_channel_id = run.lobby_channel_id
        in_deleted_thread = bool(
            ctx.channel.id in (thread_id, active_thread_id, control_thread_id, highlight_thread_id, boss_room_thread_id)
        )

        run.phase = "ended"
        run.ending = "Đã huỷ"
        self.runs.pop(ctx.guild.id, None)
        self._persist()

        post_deleted = False
        for extra_id in (boss_room_thread_id, control_thread_id, highlight_thread_id, active_thread_id):
            if extra_id and extra_id != thread_id:
                await self._delete_thread_safe(ctx.guild, extra_id)
        if thread_id:
            post_deleted = await self._delete_thread_safe(ctx.guild, thread_id)

        msg = "🛑 Đã huỷ lượt chạy **THE WELL: BENEATH L CORP** hiện tại"
        if post_deleted:
            msg += " và đã **xoá bài Sảnh Chờ trên Forum**"
        elif thread_id:
            msg += " (không xoá được bài Forum — kiểm tra quyền `Manage Threads` của bot hoặc bài đã bị xoá)"
        msg += ". Gõ **`!dg`** bất cứ lúc nào để mở lượt mới!"

        if in_deleted_thread and post_deleted:
            origin = ctx.guild.get_channel(origin_channel_id) if origin_channel_id else None
            if origin is not None:
                try:
                    await origin.send(msg)
                except Exception:
                    pass
            return
        await ctx.send(msg)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Nhắc nhở nhẹ nếu người chơi chatbox tự do trong post giao diện điều khiển L Corp."""
        if message.author.bot or message.guild is None:
            return
        run = self.runs.get(message.guild.id)
        if run is None or not run.active_thread_id:
            return
        if message.channel.id != run.active_thread_id:
            return
        # Bỏ qua lệnh (! hoặc /) và Admin/Owner/Storyteller
        txt = (message.content or "").strip()
        if not txt or txt.startswith(("!", "/")):
            return
        if self._can_control_npc(message.author):
            return
        try:
            warn = await message.channel.send(
                content=(
                    f"⚠️ {message.author.mention} Đây là **post giao diện thao tác** (chỉ dùng lệnh & Poll). "
                    f"Vui lòng sang <#{run.lobby_thread_id}> để trò chuyện!" if run.lobby_thread_id
                    else f"⚠️ {message.author.mention} Đây là **post giao diện thao tác** (chỉ dùng lệnh & Poll). Vui lòng sang **Sảnh Chờ** để trò chuyện!"
                ),
                delete_after=8.0,
            )
            _ = warn
        except Exception:
            pass

    @commands.command(name="dg_luat", aliases=["dg_huongdan", "dg_rules"], help="Xem lại lưu ý & luật chơi đặc biệt của sự kiện.")
    @commands.guild_only()
    async def dg_luat(self, ctx: commands.Context):
        msg = await ctx.send(content=CN.PRE_GAME_NOTICE)
        try:
            await msg.add_reaction("✅")
        except Exception:
            pass

    @commands.command(name="dg_cong", help="Bắt đầu / thử lại Cổng Vergilius (THE WELL: BENEATH L CORP).")
    @commands.guild_only()
    async def dg_cong(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có Sảnh Chờ. Gõ `!dg` trước nhé.", ephemeral=True)
        if ctx.author.id != run.leader_id and not self._is_admin(ctx.author):
            return await ctx.send("❌ Chỉ đội trưởng hoặc Admin mới mở Cổng Vergilius.", ephemeral=True)
        await self.run_vergilius_gate(ctx.channel, run)

    async def run_vergilius_gate(self, channel: discord.abc.Messageable, run: DayGiengRun) -> None:
        run.start_gate()
        self._persist()

        guild = getattr(channel, "guild", None)
        if guild is not None:
            new_ch = await self.move_to_location_post(guild, run, "Cổng The Outskirts — Vergilius", channel)
            if new_ch.id != getattr(channel, "id", None):
                try:
                    await channel.send(f"🚪 Đã mở post địa điểm mới (Sảnh Chờ giữ nguyên để trò chuyện): {new_ch.mention}")
                except Exception:
                    pass
                channel = new_ch

        notice_msg = await channel.send(content=CN.PRE_GAME_NOTICE)
        try:
            await notice_msg.add_reaction("✅")
        except Exception:
            pass
        if guild is not None:
            from core import day_gieng_bossroom as BR
            await channel.send(content=BR.format_roster_list(guild, run.members, self.bot))
        await asyncio.sleep(2.5)
        await cinema.play_beats(channel, CN.GATE_BEATS)

        for q in S.GATE_QUESTIONS:
            async def _wipe_gate():
                if guild is not None:
                    await self.wipe_run_posts(guild, run, "Quá **3 phút** không ai bỏ phiếu tại Cổng Vergilius!")

            chosen_key, _counts = await cinema.run_poll(
                channel,
                prompt=q["title"],
                options=[(o["key"], o["label"]) for o in q["options"]],
                allowed_voters=run.members,
                timeout=180.0,
                tag=f"gate_{q['id']}",
                on_timeout_wipe=_wipe_gate,
            )
            if chosen_key is None:
                return
            res = run.answer_gate_question(chosen_key)
            self._persist()
            await cinema.send_rp_block(
                channel,
                (
                    f"-# Đã chọn: {res['label']} (Niềm Tin {res['delta']:+d} → {res['trust']})\n"
                    f"**Vergilius:** {res['reply']}"
                ),
            )

        branch = run.gate_branch()
        if branch == "survive_hit":
            await cinema.send_rp_block(
                channel,
                (
                    f"*Niềm Tin đạt {run.trust}. Vergilius hạ bớt sát khí nhưng vẫn rút kiếm — cánh cửa chỉ mở sau khi các ngươi thật sự đỡ đòn thử của ông.*\n"
                    f"**Vergilius:** “Bước lên đi. Cho ta xem các ngươi có trụ nổi không.”"
                ),
            )
            vg_msg = await channel.send(view=_GateFightOrPersuadeView(self, run, pass_after_trial=True))
            try:
                await vg_msg.pin()
            except Exception:
                pass
            return

        if branch == "clash":
            await cinema.send_rp_block(
                channel,
                (
                    f"*Niềm Tin: {run.trust}. Vergilius bước chắn trước cánh cửa sắt, tay đặt trên chuôi kiếm.*\n"
                    f"**Vergilius:** “Lời nói thì rẻ lắm. Hoặc các ngươi bước lên đấu thật với ta... hoặc cho ta một lý do để ta tin.”"
                ),
            )
            vg_msg = await channel.send(view=_GateFightOrPersuadeView(self, run, pass_after_trial=False))
            try:
                await vg_msg.pin()
            except Exception:
                pass
            return

        # branch == "persuasion"
        await cinema.send_rp_block(
            channel,
            (
                f"*Niềm Tin xuống thấp ({run.trust}). Cánh cửa không chịu mở.*\n"
                f"**Vergilius:** “Ngươi có gì để ta tin?”"
            ),
        )
        await channel.send(view=_GatePersuasionView(self, run))

    # ------------------------------------------------------------------
    # Đợt 2–4: Chạy liền mạch Tầng 1 → 9 Ban → Huyết Vụ → Tầng 19 → Tầng 20 → Hậu kết
    # ------------------------------------------------------------------
    @commands.command(name="dg_tiep", help="Chuyển sang cảnh / tầng tiếp theo của sự kiện THE WELL: BENEATH L CORP.")
    @commands.guild_only()
    async def dg_tiep(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP. Gõ `!dg` trước nhé.", ephemeral=True)
        if run.phase == "lobby" or run.phase == "gate":
            return await ctx.send("⚠️ Hãy vượt qua **Cổng Vergilius** trước (`!dg_cong`).", ephemeral=True)
        if run.phase == "ended":
            return await ctx.send(f"📖 Lượt chạy đã khép lại với kết cục: **{run.ending or 'Hoàn thành'}**. Gõ `!dg` để bắt đầu lượt mới.")

        idx = run.chapter_index
        if idx == 0:
            await cinema.send_rp_block(
                ctx.channel,
                (
                    f"```ansi\n[HỆ THỐNG] Tầng 1 · Sảnh tiếp tân\n```\n"
                    "*Sảnh tiếp tân sáng trắng. Một cô gái ngồi sau bàn với cuốn sổ chấm công dày cộp.*\n"
                    "*Trên cổ cô là chiếc bao thẻ trống. Tên cô viết nhỏ ở góc bìa cuốn sổ.*\n"
                    "-# Bấm nút bên dưới để gọi đúng tên cô."
                ),
            )
            mira_url = _get_scene_image("mira")
            if mira_url:
                await ctx.channel.send(content=mira_url)
            return await ctx.send(view=_MiraView(self, run))

        if 1 <= idx <= len(C.CHAPTERS):
            ch = C.CHAPTERS[idx - 1]
            return await self._run_chapter_rp_flow(ctx.channel, run, ch)

        if idx == 10:
            name_echo = f"\n-# *Cái tên bạn đã gõ ở cổng hiện lên mặt nước: {run.remembered_name}*" if run.remembered_name else ""
            await cinema.send_rp_block(
                ctx.channel,
                (
                    f"```ansi\n[HỆ THỐNG] Tầng 19 · Ban Kiến Trúc · “Giọng dưới đáy”\n```\n"
                    "-# **Mảnh 7 — Thứ còn lại.** Sàn là mặt nước. Một giọng nữ ấm đến mức ai cũng muốn ngồi xuống.\n"
                    "**Giọng dưới đáy:** “Mọi người mệt rồi. Để mình giữ hết cho. Chỉ cần đừng đi nữa.”"
                    f"{name_echo}"
                ),
            )
            f19_url = _get_scene_image("floor_19")
            if f19_url:
                await ctx.channel.send(content=f19_url)
            picked, _ = await cinema.run_poll(
                ctx.channel,
                prompt="Tầng 19 — Bạn sẽ ở lại hay đi tiếp?",
                options=[
                    ("stay", "Ở lại."),
                    ("go", "Đi tiếp xuống Tầng 20"),
                ],
                allowed_voters=run.members,
                timeout=45.0,
                tag="floor_19",
            )
            if picked == "stay":
                res = run.finalize_ending("dream")
                self._persist()
                await cinema.send_rp_block(
                    ctx.channel,
                    f"```ansi\n[KẾT CỤC] {res['ending']}\n```\n*{res['desc']}*",
                )
                return
            run.chapter_index = 11
            run.floor = 20
            self._persist()
            await cinema.send_rp_block(
                ctx.channel,
                "*Đội đã hồi phục và bước xuống Tầng 20: Trọng Tài.*",
            )
            return await self._send_garion_scene(ctx.channel, run)

        # idx >= 11: Tầng 20 Garion
        await self._send_garion_scene(ctx.channel, run)

    async def _run_chapter_rp_flow(self, channel: discord.abc.Messageable, run: DayGiengRun, ch: dict) -> None:
        """Chạy trọn một ban theo định dạng roleplay thuần chữ (không embed) + native Discord Poll."""
        guild = getattr(channel, "guild", None)
        if guild is not None:
            loc_title = f"Tầng {ch['floors']} · Ban {ch['ban']} — L Corp"
            new_ch = await self.move_to_location_post(guild, run, loc_title, channel)
            if new_ch.id != getattr(channel, "id", None):
                lobby = guild.get_channel_or_thread(run.lobby_thread_id) if run.lobby_thread_id else None
                if lobby is not None:
                    try:
                        await lobby.send(f"🚪 Tổ đội đã tiến vào: {new_ch.mention}")
                    except Exception:
                        pass
                channel = new_ch
        # 1. Mảnh ký ức (dạng -# thì thầm / ký ức)
        clean_frag = str(ch.get("fragment", "")).replace("**", "").strip()
        await cinema.send_rp_block(
            channel,
            (
                f"```ansi\n[HỆ THỐNG] Tầng {ch['floors']} · Ban {ch['ban']} · “{ch['title']}”\n```\n"
                f"-# {clean_frag}"
            ),
        )

        # 2. Poll chọn phòng trước Boss Room
        room_key, _ = await cinema.run_poll(
            channel,
            prompt=f"Ban {ch['ban']} — Chọn phòng trước khi vào Boss Room:",
            options=[(rc["key"], rc["label"]) for rc in C.ROOM_CHOICES],
            allowed_voters=run.members,
            timeout=35.0,
            tag=f"ch{ch['index']}_room",
        )
        room_key = room_key or C.ROOM_CHOICES[0]["key"]
        room_res = run.apply_room_choice(room_key)
        self._persist()
        await cinema.send_rp_block(
            channel,
            f"*Cả đội rẽ vào: **{room_res['label']}**.*\n-# {room_res['desc']}",
        )

        # 3. Sự kiện NPC phụ (nếu ban này có)
        npc_ev = ch.get("npc_event")
        if npc_ev == "lever_14" and "lever_14_done" not in run.flags:
            await cinema.send_rp_block(
                channel,
                (
                    "*Trước mặt đội là chiếc cần gạt buồng giam. Đèn cảnh báo nhấp nháy.*\n"
                    "-# (Lựa chọn này không thể dùng Phiếu làm lại.)\n"
                    "**Daniel:** “Mở ra thì Dị Thể tràn khắp nơi. Cô ta cũng sẽ bị giữ chân. Tôi có nên không?”"
                ),
            )
            opt_key, _ = await cinema.run_poll(
                channel,
                prompt="Tầng 14 — Cần gạt buồng giam:",
                options=[(o["key"], o["label"]) for o in C.LEVER_14_OPTIONS],
                allowed_voters=run.members,
                timeout=45.0,
                tag="lever_14",
            )
            opt_key = opt_key or C.LEVER_14_OPTIONS[0]["key"]
            lres = run.apply_lever_14(opt_key)
            self._persist()
            card_note = "\n-# Nhận Thẻ Tên: **Daniel**" if lres["gained_daniel"] else "\n-# Không nhận được Thẻ Tên Daniel."
            await cinema.send_rp_block(channel, f"*{lres['reply']}*{card_note}")

        elif npc_ev == "ong_ta" and "ong_ta_done" not in run.flags:
            await cinema.send_rp_block(
                channel,
                (
                    "*Một ông thợ điện đứng cạnh bảng cầu chì, tay dính đầy bụi.*\n"
                    "**Ông Tạ:** “Đừng hứa cứu tôi. Tôi nghe nhiều rồi. Phụ tôi giữ cái thang là được.”"
                ),
            )
            await self._run_npc_poll(channel, run, "Tầng 5 — Ông Tạ:", C.ONG_TA_OPTIONS, "ong_ta_done", timeout=45.0)

        elif npc_ev == "call_8" and "call_8_done" not in run.flags:
            await cinema.send_rp_block(
                channel,
                (
                    "*Một ống nghe lủng lẳng giữa hành lang. Cô gái tóc cam vừa đọc tọa độ vừa khóc.*\n"
                    "**Vergilius:** “Đây là chỗ đầu tiên. Nhìn cho kỹ xem tay mình định làm gì.”"
                ),
            )
            await self._run_npc_poll(channel, run, "Tầng 8 — Cuộc gọi:", C.CALL_8_OPTIONS, "call_8_done", timeout=30.0)

        elif npc_ev == "tea_18" and "tea_18_done" not in run.flags:
            await cinema.send_rp_block(
                channel,
                "*Một ấm trà đang sôi, một sợi dây ròng rọc thả xuống giếng, và một chiếc tách rót sẵn cho bạn.*",
            )
            await self._run_npc_poll(channel, run, "Tầng 18 — Tách trà:", C.TEA_18_OPTIONS, "tea_18_done", timeout=30.0)

        # 4. Elite xuất hiện — dẫn chuyện RP + Poll thuyết phục
        elite_img = _get_scene_image(ch["elite_key"])
        # 4. Cổng chiến đấu thật (DungeonRun — hỗ trợ 1 ID hoặc nhiều ID)
        await cinema.send_rp_block(
            channel,
            (
                f"```ansi\n[BOSS ROOM] {ch['elite_name']}\n```\n"
                f"*Bóng dáng **{ch['elite_name']}** chặn trước cửa Boss Room.*\n"
                "-# Bấm **Vào trận** để mở DungeonRun thật (1 ID hoặc nhiều ID) — đánh xong bấm **Đã đánh xong / Tiếp tục**."
            ),
        )
        elite_img = _get_scene_image(ch["elite_key"])
        if elite_img:
            await channel.send(content=elite_img)
        gate_msg = await channel.send(view=_BattleGateView(self, run, ch))
        try:
            await gate_msg.pin()
        except Exception:
            pass
        return gate_msg

    async def _continue_chapter_after_battle(self, channel: discord.abc.Messageable, run: DayGiengRun, ch: dict) -> None:
        """Sau khi xong trận Boss Room → chạy thuyết phục Elite (Poll) & Trạm Nghỉ (Poll)."""
        await cinema.send_rp_block(
            channel,
            f"**{ch['elite_name']}:** {ch['elite_prompt']}",
        )
        elite_key, _ = await cinema.run_poll(
            channel,
            prompt=f"{ch['elite_name']} — Chọn câu trả lời:",
            options=[(o["key"], o["label"]) for o in ch["elite_options"]],
            allowed_voters=run.members,
            timeout=45.0,
            tag=f"ch{ch['index']}_elite",
        )
        elite_key = elite_key or ch["elite_options"][0]["key"]
        eres = run.apply_elite_choice(ch["index"], elite_key)
        self._persist()
        if eres.get("correct"):
            card_line = f"\n-# Nhận Thẻ Tên: **{eres['gained_card']}**" if eres.get("gained_card") else ""
            await cinema.send_rp_block(
                channel,
                (
                    f"**{ch['elite_name']}:** {eres['reply']}\n"
                    f"*({eres['recruited']} đồng ý đi cùng.)*{card_line}"
                ),
            )
        else:
            await cinema.send_rp_block(
                channel,
                (
                    f"**{ch['elite_name']}:** {eres['reply']}\n"
                    f"-# Chọn sai — không nhận được Thẻ Tên hay đồng đội."
                ),
            )

        # 5. Trạm Nghỉ — dẫn chuyện RP + Poll
        await cinema.send_rp_block(
            channel,
            (
                f"```ansi\n[TRẠM NGHỈ] {ch['rest_title']}\n```\n"
                f"*{ch['rest_body']}*"
            ),
        )
        rest_key, _ = await cinema.run_poll(
            channel,
            prompt=f"{ch['rest_title']} — Chọn hành động:",
            options=[(o["key"], o["label"]) for o in ch["rest_options"]],
            allowed_voters=run.members,
            timeout=40.0,
            tag=f"ch{ch['index']}_rest",
        )
        picked_opt = next((o for o in ch["rest_options"] if o["key"] == rest_key), ch["rest_options"][0])
        if picked_opt.get("modal"):
            return await channel.send(
                content="-# *Bấm nút bên dưới để viết câu của riêng bạn ở Trạm Nghỉ 9:*",
                view=_RestView(self, run, ch),
            )
        rres = run.apply_rest_choice(ch["index"], picked_opt["key"])
        self._persist()
        key_txt = f" · Nhận Chìa Khóa: **{rres['gained_key']}** ({rres['all_keys']}/9)" if rres.get("gained_key") else ""

        # Roll Hành lang Huyết Vụ sau các ban 5, 6, 7, 8
        roll_after = {5: 11, 6: 13, 7: 15, 8: 17}.get(ch["index"])
        if roll_after and run.roll_kali_corridor(roll_after):
            self._persist()
            await cinema.send_rp_block(channel, f"-# Gắn Kết: {rres['bond']}/9{key_txt}")
            await cinema.play_beats(channel, CN.KALI_CORRIDOR_BEATS)
            kali_img = _get_scene_image("kali")
            if kali_img:
                await channel.send(content=kali_img)
            await cinema.send_rp_block(channel, "*Cô không ngẩng lên.*")
            k_choice, _ = await cinema.run_poll(
                channel,
                prompt="Chọn cách thuyết phục Huyết Vụ:",
                options=[
                    ("cards", "Đặt Thẻ Tên xuống sàn."),
                    ("clash", "Clash một đòn để chứng minh"),
                    ("vergilius", "Nhờ Vergilius lên tiếng"),
                ],
                allowed_voters=run.members,
                timeout=45.0,
                tag="kali_corridor",
            )
            k_res = run.resolve_kali_corridor(k_choice or "vergilius")
            self._persist()
            await cinema.send_rp_block(
                channel,
                f"**Kali:** {k_res['reply']}",
            )
            guild = getattr(channel, "guild", None)
            if guild is not None:
                await asyncio.sleep(1.5)
                await self.advance_story_auto(guild, run, channel)
            return

        await cinema.send_rp_block(
            channel,
            f"-# Hoàn thành Ban {ch['ban']} · Gắn Kết: {rres['bond']}/9{key_txt}",
        )
        if ch["index"] == 4:
            await cinema.play_beats(channel, CN.GARION_TRANSITION_BEATS)
        guild = getattr(channel, "guild", None)
        if guild is not None:
            await asyncio.sleep(1.5)
            await self.advance_story_auto(guild, run, channel)

    async def _run_npc_poll(
        self,
        channel: discord.abc.Messageable,
        run: DayGiengRun,
        prompt: str,
        options: list[dict],
        done_flag: str,
        *,
        timeout: float = 35.0,
    ) -> None:
        opt_key, _ = await cinema.run_poll(
            channel,
            prompt=prompt,
            options=[(o["key"], o["label"]) for o in options],
            allowed_voters=run.members,
            timeout=timeout,
            tag=done_flag,
        )
        picked = next((o for o in options if o["key"] == opt_key), options[0])
        if picked.get("alert"):
            run.add_alert(int(picked["alert"]))
        if picked.get("flag"):
            run.flags.add(str(picked["flag"]))
        run.flags.add(done_flag)
        self._persist()
        await cinema.send_rp_block(channel, f"*{picked['reply']}*")

    @commands.command(name="dg_garion", help="Mở thẳng cảnh Tầng 20 (Garion) nếu muốn kiểm thử nhanh.")
    @commands.guild_only()
    async def dg_garion(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy. Gõ `!dg` trước nhé.", ephemeral=True)
        if not self._is_admin(ctx.author) and ctx.author.id != run.leader_id:
            return await ctx.send("❌ Chỉ đội trưởng hoặc Admin mới dùng lệnh này.", ephemeral=True)
        run.chapter_index = 11
        run.floor = 20
        self._persist()
        await self._send_garion_scene(ctx.channel, run)

    @commands.command(name="dg_doi", help="Chọn tối đa 2 Elite ra sân (Vergilius & Kali không chiếm suất).")
    @commands.guild_only()
    async def dg_doi(self, ctx: commands.Context):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP. Gõ `!dg` trước nhé.", ephemeral=True)
        if not run.recruited_elites:
            return await ctx.send("Chưa có Elite nào đi cùng. Hãy thuyết phục Elite ở các ban trước.", ephemeral=True)
        names = {e["key"]: e["name"] for e in S.ELITES}
        active_txt = ", ".join(names.get(k, k) for k in run.active_elites) or "*(Chưa chọn)*"
        emb = discord.Embed(
            title="👥 Chọn tối đa 2 Elite ra sân",
            description=(
                f"Đang ra sân: **{active_txt}**\n"
                "*(Vergilius & Kali không chiếm 2 suất này.)*"
            ),
            color=0x3498DB,
        )
        await ctx.send(embed=emb, view=_ActiveElitesView(self, run))

    @commands.command(name="dg_lamlai", help="Dùng Phiếu làm lại (chỉ Boss Room / Trạm Nghỉ trước tầng 19; không gồm cần gạt tầng 14).")
    @commands.guild_only()
    async def dg_lamlai(self, ctx: commands.Context, scene: str = "boss_room"):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP. Gõ `!dg` trước nhé.", ephemeral=True)
        if ctx.author.id != run.leader_id and not self._is_admin(ctx.author):
            return await ctx.send("❌ Chỉ đội trưởng hoặc Admin mới dùng Phiếu làm lại.", ephemeral=True)
        scene_key = scene.strip().lower()
        if not run.can_use_redo(scene_key):
            return await ctx.send(
                "❌ Không dùng được Phiếu làm lại (chỉ dùng **1 lần** cho `boss_room` / `rest_stop` trước tầng 19; **không** gồm `lever_14`).",
                ephemeral=True,
            )
        run.consume_redo(scene_key)
        self._persist()
        await ctx.send(f"🔄 Đã dùng **Phiếu làm lại** (còn `{run.redo_ticket}`). Đội có thể gõ `!dg_tiep` để chọn lại ban hiện tại.")

    @commands.command(name="dg_boss", help="Chiếu phân cảnh điện ảnh Boss Room 5 hồi (1..9). Bỏ trống = ban hiện tại.")
    @commands.guild_only()
    async def dg_boss(self, ctx: commands.Context, ban: int = 0):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP. Gõ `!dg` trước nhé.", ephemeral=True)
        idx = ban if 1 <= ban <= 9 else (run.chapter_index if 1 <= run.chapter_index <= 9 else 1)
        await cinema.run_boss_room_cinematic(
            ctx.channel, idx, run, persuaded=True, on_alert_change=self._persist
        )

    async def launch_event_battle(
        self,
        guild: discord.Guild,
        channel: discord.abc.Messageable,
        run: DayGiengRun,
        enemy_key: str,
    ) -> tuple[bool, str]:
        """Khởi tạo trận DungeonRun thật (1 ID hoặc nhiều ID) cho event THE WELL: BENEATH L CORP."""
        # Khoá chống bấm đúp cùng lúc gây tạo trùng post Điều khiển / Highlight / Boss Room
        locks = getattr(self, "_battle_launch_locks", None)
        if locks is None:
            locks = {}
            self._battle_launch_locks = locks
        lock = locks.setdefault(guild.id, asyncio.Lock())
        async with lock:
            return await self._launch_event_battle_locked(guild, channel, run, enemy_key)

    async def _launch_event_battle_locked(
        self,
        guild: discord.Guild,
        channel: discord.abc.Messageable,
        run: DayGiengRun,
        enemy_key: str,
    ) -> tuple[bool, str]:
        equips = getattr(self.bot, "player_equips", {})
        players_info = []
        for uid in run.members:
            eq = equips.get(uid)
            if not eq:
                continue
            member = guild.get_member(uid)
            players_info.append({
                "id": uid,
                "name": member.display_name if member else str(uid),
                "equip_key": eq,
            })
        if not players_info:
            return False, "❌ Chưa thành viên nào `/equip` Identity để vào trận!"

        from core.day_gieng_battle import create_event_dungeon_run, build_story_allies
        # Không đưa Vergilius làm đồng minh khi đang đánh chính Vergilius ở Cổng
        allies = [] if enemy_key == "vergilius" else build_story_allies(run)
        try:
            drun = create_event_dungeon_run(
                players_info,
                enemy_key,
                alert_level=run.alert,
                bot=self.bot,
                story_allies=allies,
                story_floor=run.floor or 1,
            )
        except KeyError:
            return False, f"❌ Không tìm thấy enemy `{enemy_key}`."

        if not hasattr(self.bot, "active_dungeons"):
            self.bot.active_dungeons = {}

        # Mở post 🎛️ L Corp · Điều khiển RIÊNG để thao tác !slots / !skill / !attack / !ego
        forum_id = run.forum_channel_id or self.forum_channels.get(guild.id)
        forum = guild.get_channel(forum_id) if forum_id else None
        control_target: discord.abc.Messageable = channel
        control_mention = ""
        if isinstance(forum, discord.ForumChannel):
            # Quét dọn các post Điều khiển / Highlight cũ bị trùng trước khi mở trận (gồm cả active_threads của guild)
            seen_ids: set[int] = set()
            all_threads = list(getattr(forum, "threads", ()) or ())
            try:
                for th in await guild.active_threads():
                    if getattr(th, "parent_id", None) == forum.id:
                        all_threads.append(th)
            except Exception:
                pass
            for th in all_threads:
                if th.id in seen_ids:
                    continue
                seen_ids.add(th.id)
                if th.name.startswith("🎛️ L Corp · Điều khiển") and th.id != run.control_thread_id:
                    await self._delete_thread_safe(guild, th.id)
                elif th.name.startswith("✨ L Corp · Highlight") and th.id != run.highlight_thread_id:
                    await self._delete_thread_safe(guild, th.id)

            ctrl_thread = guild.get_channel_or_thread(run.control_thread_id) if run.control_thread_id else None
            if ctrl_thread is None:
                try:
                    guide = discord.Embed(
                        title="🎛️ Giao diện điều khiển — THE WELL: BENEATH L CORP",
                        description=(
                            "Dùng post này để **nối dây & ra lệnh chiến đấu** (tách riêng khỏi post cốt truyện & Boss Room):\n"
                            "• `!slots` — xem Ô, nối dây, chọn chiêu cho đội / nhiều ID\n"
                            "• `!skill <tên>` / `!attack` / `!block` / `!evade` / `!ego`\n"
                            "• `!nham` / `!check` / `!chon` / `!doihinh` / `/result`"
                        ),
                        color=0x8E44AD,
                    )
                    c_kwargs: dict[str, Any] = {"embed": guide}
                    if forum.flags.require_tag and forum.available_tags:
                        c_kwargs["applied_tags"] = forum.available_tags[:1]
                    created_ctrl = await forum.create_thread(name="🎛️ L Corp · Điều khiển", **c_kwargs)
                    ctrl_thread = created_ctrl.thread
                    run.control_thread_id = ctrl_thread.id
                    try:
                        await created_ctrl.message.pin()
                    except Exception:
                        pass
                    self._persist()
                except Exception:
                    LOG.warning("Không tạo được post Điều khiển cho event L Corp", exc_info=True)
                    ctrl_thread = None
            if ctrl_thread is not None:
                control_target = ctrl_thread
                control_mention = f"\n🎛️ **Điều khiển (`!slots` / `!skill` / `!attack`):** {ctrl_thread.mention}"

        # Gắn DungeonRun vào post Điều khiển riêng (không ghi đè post cốt truyện)
        self.bot.active_dungeons[getattr(control_target, "id", channel.id)] = drun

        # Gắn post ✨ Highlight trên Forum (giống mode nhiều ID) để chiếu cảnh Highlight & kết quả Turn
        highlight_mention = ""
        if isinstance(forum, discord.ForumChannel):
            hl_thread = guild.get_channel_or_thread(run.highlight_thread_id) if run.highlight_thread_id else None
            if hl_thread is None:
                try:
                    kwargs: dict[str, Any] = {
                        "content": f"✨ Highlight và kết quả từng Turn của **THE WELL: BENEATH L CORP**.\nRa lệnh (`!slots` / `!skill` / `!attack`) tại {getattr(control_target, 'mention', 'post Điều khiển')}."
                    }
                    if forum.flags.require_tag and forum.available_tags:
                        kwargs["applied_tags"] = forum.available_tags[:1]
                    created_hl = await forum.create_thread(name="✨ L Corp · Highlight", **kwargs)
                    hl_thread = created_hl.thread
                    run.highlight_thread_id = hl_thread.id
                    from core import day_gieng_bossroom as BR
                    await BR.set_thread_locked(hl_thread, True)
                    self._persist()
                except Exception:
                    LOG.warning("Không tạo được post Highlight cho event L Corp", exc_info=True)
                    hl_thread = None
            if hl_thread is not None:
                drun.multi_forum_id = forum.id
                drun.multi_control_id = getattr(control_target, "id", None)
                drun.multi_highlight_id = hl_thread.id
                drun.multi_posts = [hl_thread.id]
                highlight_mention = f"\n✨ **Highlight:** {hl_thread.mention}"

        enemy = drun.enemies[1]
        note = " *(chỉ số tạm)*" if enemy.get("is_temporary_profile") else ""
        hp_display = "???" if enemy.get("display_stats_masked") else f"{enemy['hp']}/{enemy['max_hp']}"
        src_note = " · 🔗 Dị Thể từ L Corp cũ" if enemy.get("is_lcorp_abno") else ""

        # Mở post 🔒 Boss Room bị khoá (chỉ đọc) để hiển thị kết quả trận chiến & cây máu
        # Quét xoá MỌI post Boss Room cũ bị trùng trên Forum trước khi tạo đúng 1 post mới
        boss_room_mention = ""
        if isinstance(forum, discord.ForumChannel):
            from core import day_gieng_bossroom as BR
            if run.boss_room_thread_id:
                await self._delete_thread_safe(guild, run.boss_room_thread_id)
                run.boss_room_thread_id = None
            for th in list(getattr(forum, "threads", ()) or ()):
                if th.name.startswith("🔒 Boss Room"):
                    await self._delete_thread_safe(guild, th.id)
            # Bỏ ghim post cốt truyện để tập trung ghim post Boss Room khi đang đánh
            if run.active_thread_id and run.active_thread_id != run.lobby_thread_id:
                st_ch = guild.get_channel_or_thread(run.active_thread_id)
                if isinstance(st_ch, discord.Thread):
                    await BR.pin_starter_message(st_ch, False)
                    await BR.set_thread_locked(st_ch, True)
            br_intro = (
                f"{BR.get_floor_ambience(run.floor or 1)}\n"
                f"**{enemy['name']}** xuất hiện! HP: **`{hp_display}`**\n"
                + (f"Đồng minh cốt truyện: " + ", ".join(f"**{a['name']}**" for a in allies) if allies else "")
            )
            br_thread = await BR.create_locked_boss_room(
                forum, enemy["name"], getattr(control_target, "mention", "post Điều khiển"), br_intro
            )
            if br_thread is not None:
                run.boss_room_thread_id = br_thread.id
                self._persist()
                boss_room_mention = f"\n🔒 **Boss Room (chỉ đọc):** {br_thread.mention}"

        # Seed snapshot HP ngay khi mở trận để Turn 1 trở đi luôn báo cáo chính xác sát thương gây/nhận
        drun._dg_prev_player_hp = {u: max(0, int(p.get("hp", 0))) for u, p in (getattr(drun, "players", {}) or {}).items()}
        drun._dg_prev_enemy_hp = {e: max(0, int(en.get("hp", 0))) for e, en in (getattr(drun, "enemies", {}) or {}).items()}

        ally_line = ""
        if allies:
            ally_names = ", ".join(f"**{a['name']}**" for a in allies)
            ally_line = f"\n🤝 **Đồng minh cốt truyện (tự nối dây & gánh sát thương):** {ally_names}"
        emb = discord.Embed(
            title=f"⚔️ Vào Trận: {enemy['name']}",
            description=(
                f"HP: **`{hp_display}`** · Cảnh Báo: **`{run.alert}/5`**{note}{src_note}\n"
                f"Đội ra sân: **{len(players_info)}** người · Cờ: `event_tag=day_gieng`{ally_line}{control_mention}{highlight_mention}{boss_room_mention}\n\n"
                "**Gõ lệnh tại post `🎛️ L Corp · Điều khiển`:** `!slots`, `!skill`, `!attack`, `!block`, `!evade`, `!ego`, `/result`.\n"
                "-# Sảnh Chờ = chat · Post địa điểm = truyện & Poll · Điều khiển = `!slots` · Highlight = chiếu chiêu · Boss Room = chỉ đọc."
            ),
            color=0xC0392B,
        )
        await control_target.send(embed=emb)
        if getattr(control_target, "id", None) != getattr(channel, "id", None):
            await channel.send(
                content=f"⚔️ Đã mở trận **{enemy['name']}**! Sang {getattr(control_target, 'mention', 'post Điều khiển')} để gõ `!slots` / `!skill` / `!attack`!"
            )
        return True, enemy["name"]

    @commands.command(name="dg_lcorp", help="Xem liên kết dữ liệu giữa event và chế độ L Corp cũ (Dị Thường & nhân viên).")
    @commands.guild_only()
    async def dg_lcorp(self, ctx: commands.Context):
        from core.day_gieng_battle import list_lcorp_event_abnormalities
        abnos = list_lcorp_event_abnormalities(self.bot)
        emps = getattr(self.bot, "lcorp_employees", None) or {}
        emp_count = len(emps) if isinstance(emps, (dict, list)) else 0
        if abnos:
            preview = ", ".join(f"`{getattr(a, 'name', 'Dị Thể')}`" for a in abnos[:12])
            if len(abnos) > 12:
                preview += f" *(+{len(abnos) - 12} con khác)*"
        else:
            preview = "*(Chưa có Dị Thường nào trong sổ quản thúc L Corp — sẽ fallback sang quái sự kiện.)*"
        emb = discord.Embed(
            title="🔗 Liên kết chế độ L Corp cũ — THE WELL: BENEATH L CORP",
            description=(
                f"• **Dị Thường quản thúc (đã lọc bỏ Garion):** `{len(abnos)}`\n"
                f"• **Nhân viên L Corp hiện có:** `{emp_count}`\n"
                f"• **Danh sách mẫu:** {preview}\n\n"
                "Gõ **`!dg_danh abno`** (hoặc bấm nút **Đấu Dị Thể L Corp** trong phòng) để triệu hồi thẳng Dị Thường từ L Corp cũ!\n"
                "-# Vergilius, Kali & Garion luôn che `???` khi làm địch; khi vào đội, Vergilius & Kali dùng HP/chỉ số đồng minh riêng."
            ),
            color=0x34495E,
        )
        await ctx.send(embed=emb)

    @commands.command(name="dg_danh", help="Mở trận đánh thật (DungeonRun) cho Boss/Elite của tầng THE WELL: BENEATH L CORP hiện tại.")
    @commands.guild_only()
    async def dg_danh(self, ctx: commands.Context, enemy_override: str = ""):
        run = self.runs.get(ctx.guild.id)
        if run is None:
            return await ctx.send("❌ Chưa có lượt chạy THE WELL: BENEATH L CORP. Gõ `!dg` trước nhé.", ephemeral=True)
        if ctx.author.id != run.leader_id and not self._is_admin(ctx.author):
            return await ctx.send("❌ Chỉ đội trưởng hoặc Admin mới mở trận.", ephemeral=True)

        if enemy_override.strip():
            enemy_key = enemy_override.strip().lower()
        elif run.chapter_index >= 11:
            enemy_key = "garion"
        elif 1 <= run.chapter_index <= len(C.CHAPTERS):
            enemy_key = C.CHAPTERS[run.chapter_index - 1]["elite_key"]
        else:
            return await ctx.send("⚠️ Tầng hiện tại chưa có trận Boss. Gõ `!dg_tiep` hoặc truyền tên enemy (vd: `!dg_danh lantern_don`).", ephemeral=True)

        ok, msg = await self.launch_event_battle(ctx.guild, ctx.channel, run, enemy_key)
        if not ok:
            await ctx.send(msg, ephemeral=True)

    async def _send_garion_scene(self, channel: discord.abc.Messageable, run: DayGiengRun) -> None:
        await cinema.play_beats(channel, CN.FLOOR20_OPEN_BEATS)
        branch = run.garion_branch()
        ctrl = run.controllers.get("garion")
        ctrl_txt = "Bot" if ctrl is None else f"<@{ctrl}>"
        garion_img = _get_scene_image("garion")
        if garion_img:
            await channel.send(content=garion_img)
        if branch == "A":
            stages = "\n".join(f"-# Lượt {a}–{b} · {name} — {desc}" for a, b, name, desc in C.GARION_BRANCH_A_STAGES)
            await cinema.send_rp_block(
                channel,
                (
                    f"```ansi\n[HỆ THỐNG] Tầng 20 · Trọng Tài · Nhánh A: Đêm không có Huyết Vụ\n```\n"
                    f"-# Garion · Arbiter of The Head · Điều khiển: {ctrl_txt}\n"
                    "**Vergilius:** “Mười lượt. Ta mua cho các người mười lượt. Đừng phí vào việc nhìn lưng ta.”\n"
                    f"{stages}\n"
                    "-# Kết thúc lượt 10: Vergilius ném Cành Vàng ra sau để đội rút lui và giữ lại Thẻ Tên."
                ),
            )
            return await channel.send(view=_FinishBranchAView(self, run))

        await cinema.send_rp_block(
            channel,
            (
                f"```ansi\n[HỆ THỐNG] Tầng 20 · Trọng Tài · Nhánh B: Huyết Vụ (Pha 1)\n```\n"
                f"-# Garion · Arbiter of The Head · Điều khiển: {ctrl_txt}\n"
                "*Kali đánh chính diện. Người chơi phá Lock & Chain để kéo Garion xuống 35% HP.*\n"
                "-# Khi trận đánh thật (!dg_danh) kéo Garion ≤ 35% HP, Pha 2 tự kích hoạt — hoặc bấm nút bên dưới để chuyển pha."
            ),
        )
        await channel.send(view=_GarionPhase2TriggerView(self, run))


class _MiraModal(discord.ui.Modal, title="Gọi tên cô thư ký ca đêm"):
    name_input = discord.ui.TextInput(label="Tên cô thư ký", placeholder="Nhìn kỹ bìa cuốn sổ...", max_length=40, required=True)

    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=60)
        self.cog = cog
        self.run = run

    async def on_submit(self, interaction: discord.Interaction):
        res = self.run.meet_mira(str(self.name_input.value))
        self.cog._persist()
        await interaction.response.send_message(content=f"-# Đã gọi tên: **{self.name_input.value}**", ephemeral=True)
        if interaction.channel is None:
            return
        if res["ok"]:
            await cinema.send_rp_block(
                interaction.channel,
                f"*{res['reply']}*",
            )
            if interaction.guild is not None:
                await asyncio.sleep(1.5)
                await self.cog.advance_story_auto(interaction.guild, self.run, interaction.channel)
        else:
            await cinema.send_rp_block(
                interaction.channel,
                f"-# {res['reply']}",
            )


class _MiraView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run

    @discord.ui.button(label="Gọi tên cô thư ký", style=discord.ButtonStyle.primary, emoji="📓")
    async def call_name(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        await interaction.response.send_modal(_MiraModal(self.cog, self.run))


class _RoomView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun, ch: dict):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.ch = ch
        self.done = False
        for rc in C.ROOM_CHOICES:
            btn = discord.ui.Button(label=rc["label"][:80], style=discord.ButtonStyle.secondary)
            btn.callback = self._cb(rc["key"])
            self.add_item(btn)

    def _cb(self, room_key: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
            if self.done:
                return
            self.done = True
            self.stop()
            res = self.run.apply_room_choice(room_key)
            self.cog._persist()
            if self.ch.get("npc_event") == "lever_14" and "lever_14_done" not in self.run.flags:
                emb = discord.Embed(
                    title="⚠️ Tầng 14: Cần gạt buồng giam (KHÔNG dùng Phiếu làm lại)",
                    description=(
                        f"Phòng trước: **{res['label']}** ({res['desc']})\n\n"
                        "**Daniel:** “Mở ra thì Dị Thể tràn khắp nơi. Cô ta cũng sẽ bị giữ chân. Tôi có nên không?”"
                    ),
                    color=0xD35400,
                )
                _apply_img(emb, "lever_14")
                return await interaction.response.edit_message(embed=emb, view=_Lever14View(self.cog, self.run, self.ch))
            npc_ev = self.ch.get("npc_event")
            if npc_ev == "ong_ta" and "ong_ta_done" not in self.run.flags:
                emb = discord.Embed(
                    title="🔧 Tầng 5: Ông Tạ (Thợ điện)",
                    description=(
                        f"Phòng trước: **{res['label']}** ({res['desc']})\n\n"
                        "**Ông Tạ:** “Đừng hứa cứu tôi. Tôi nghe nhiều rồi. Phụ tôi giữ cái thang là được.”"
                    ),
                    color=0x7F8C8D,
                )
                _apply_img(emb, "ong_ta")
                return await interaction.response.edit_message(
                    embed=emb,
                    view=_NpcEventView(self.cog, self.run, self.ch, C.ONG_TA_OPTIONS, "ong_ta_done", timeout=60.0),
                )
            if npc_ev == "call_8" and "call_8_done" not in self.run.flags:
                emb = discord.Embed(
                    title="📞 Tầng 8: Cuộc gọi (30 giây)",
                    description=(
                        f"Phòng trước: **{res['label']}** ({res['desc']})\n\n"
                        "Một ống nghe lủng lẳng. Cô gái tóc cam vừa đọc tọa độ vừa khóc.\n"
                        "**Vergilius:** “Đây là chỗ đầu tiên. Nhìn cho kỹ xem tay mình định làm gì.”"
                    ),
                    color=0xC0392B,
                )
                _apply_img(emb, "call_8")
                return await interaction.response.edit_message(
                    embed=emb,
                    view=_NpcEventView(self.cog, self.run, self.ch, C.CALL_8_OPTIONS, "call_8_done", timeout=30.0),
                )
            if npc_ev == "tea_18" and "tea_18_done" not in self.run.flags:
                emb = discord.Embed(
                    title="🍵 Tầng 18: Tách trà (30 giây)",
                    description=(
                        f"Phòng trước: **{res['label']}** ({res['desc']})\n\n"
                        "Một ấm trà đang sôi, một sợi dây ròng rọc thả xuống giếng, và một chiếc tách rót sẵn cho bạn."
                    ),
                    color=0x8E44AD,
                )
                _apply_img(emb, "tea_18")
                return await interaction.response.edit_message(
                    embed=emb,
                    view=_NpcEventView(self.cog, self.run, self.ch, C.TEA_18_OPTIONS, "tea_18_done", timeout=30.0),
                )
            emb = discord.Embed(
                title=f"⚔️ Elite: {self.ch['elite_name']}",
                description=f"Phòng trước: **{res['label']}** ({res['desc']})\n\n{self.ch['elite_prompt']}",
                color=0x9B59B6,
            )
            _apply_img(emb, self.ch["elite_key"])
            await interaction.response.edit_message(embed=emb, view=_EliteView(self.cog, self.run, self.ch))

        return callback


class _NpcEventView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun, ch: dict, options: list[dict], done_flag: str, timeout: float = 30.0):
        super().__init__(timeout=timeout)
        self.cog = cog
        self.run = run
        self.ch = ch
        self.done_flag = done_flag
        self.done = False
        for opt in options:
            btn = discord.ui.Button(label=opt["label"][:80], style=discord.ButtonStyle.primary)
            btn.callback = self._cb(opt)
            self.add_item(btn)

    def _cb(self, opt: dict):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
            if self.done:
                return
            self.done = True
            self.stop()
            if opt.get("alert"):
                self.run.add_alert(int(opt["alert"]))
            if opt.get("flag"):
                self.run.flags.add(str(opt["flag"]))
            self.run.flags.add(self.done_flag)
            self.cog._persist()
            emb = discord.Embed(
                title=f"⚔️ Elite: {self.ch['elite_name']}",
                description=f"**Kết quả:** {opt['reply']}\n\n{self.ch['elite_prompt']}",
                color=0x9B59B6,
            )
            _apply_img(emb, self.ch["elite_key"])
            await interaction.response.edit_message(embed=emb, view=_EliteView(self.cog, self.run, self.ch))

        return callback


class _ActiveElitesView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=180)
        self.cog = cog
        self.run = run
        names = {e["key"]: e["name"] for e in S.ELITES}
        opts = [
            discord.SelectOption(
                label=names.get(k, k)[:100],
                value=k,
                default=k in run.active_elites,
            )
            for k in sorted(run.recruited_elites)
        ]
        sel = discord.ui.Select(
            placeholder="Chọn tối đa 2 Elite ra sân",
            min_values=1,
            max_values=min(S.MAX_ACTIVE_ELITES, len(opts)),
            options=opts,
        )

        async def on_pick(interaction: discord.Interaction):
            if interaction.user.id != run.leader_id and interaction.user.id != CREATOR_ID:
                return await interaction.response.send_message("❌ Chỉ đội trưởng mới đổi đội hình Elite.", ephemeral=True)
            chosen = run.set_active_elites(list(sel.values))
            cog._persist()
            txt = ", ".join(names.get(k, k) for k in chosen)
            await interaction.response.edit_message(
                content=f"✅ Đã chọn Elite ra sân (**{len(chosen)}/2**): **{txt}**",
                embed=None,
                view=None,
            )

        sel.callback = on_pick
        self.add_item(sel)


class _Lever14View(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun, ch: dict):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.ch = ch
        self.done = False
        for opt in C.LEVER_14_OPTIONS:
            btn = discord.ui.Button(label=opt["label"][:80], style=discord.ButtonStyle.danger if opt["key"] == "open" else discord.ButtonStyle.primary)
            btn.callback = self._cb(opt["key"])
            self.add_item(btn)

    def _cb(self, opt_key: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
            if self.done:
                return
            self.done = True
            self.stop()
            res = self.run.apply_lever_14(opt_key)
            self.cog._persist()
            note = " (Nhận Thẻ Tên **Daniel**!)" if res["gained_daniel"] else " (Không nhận thẻ Daniel)"
            emb = discord.Embed(
                title=f"⚔️ Elite: {self.ch['elite_name']}",
                description=f"**Kết quả cần gạt:** {res['reply']}{note}\n\n{self.ch['elite_prompt']}",
                color=0x9B59B6,
            )
            await interaction.response.edit_message(embed=emb, view=_EliteView(self.cog, self.run, self.ch))

        return callback


class _EliteView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun, ch: dict):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.ch = ch
        self.done = False
        for opt in ch["elite_options"]:
            btn = discord.ui.Button(label=opt["label"][:80], style=discord.ButtonStyle.primary)
            btn.callback = self._cb(opt["key"])
            self.add_item(btn)

    def _cb(self, opt_key: str):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
            if self.done:
                return
            self.done = True
            self.stop()
            res = self.run.apply_elite_choice(self.ch["index"], opt_key)
            self.cog._persist()
            card_txt = f"\n🪪 Nhận Thẻ Tên: **{res['gained_card']}**" if res.get("gained_card") else ""
            if res.get("correct"):
                header = f"✅ **{res['recruited']}** đồng ý đi cùng!{card_txt}"
            else:
                header = "❌ Chọn sai — **không** nhận Thẻ Tên hay đồng đội."
            emb = discord.Embed(
                title=self.ch["rest_title"],
                description=f"{header}\n> {res['reply']}\n\n{self.ch['rest_body']}",
                color=0x2ECC71 if res.get("correct") else 0xE67E22,
            )
            await interaction.response.edit_message(embed=emb, view=_RestView(self.cog, self.run, self.ch))

        return callback


class _RestLineModal(discord.ui.Modal, title="Trạm Nghỉ 9: Câu của bạn"):
    line_input = discord.ui.TextInput(label="Bạn xuống tiếp vì cái gì?", max_length=200, required=True)

    def __init__(self, cog: DayGiengCog, run: DayGiengRun, ch: dict):
        super().__init__(timeout=120)
        self.cog = cog
        self.run = run
        self.ch = ch

    async def on_submit(self, interaction: discord.Interaction):
        res = self.run.apply_rest_choice(self.ch["index"], "write_line", user_id=interaction.user.id, typed_line=str(self.line_input.value))
        self.cog._persist()
        key_txt = f"\n🔑 Nhận Chìa Khóa: **{res['gained_key']}** ({res['all_keys']}/9)" if res.get("gained_key") else "\n*(Chờ đủ mọi thành viên gõ câu của mình)*"
        await interaction.response.send_message(f"✍️ Đã lưu câu của {interaction.user.mention}.{key_txt}\nGõ **`!dg_tiep`** để xuống **Tầng 19**.")


class _RestView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun, ch: dict):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.ch = ch
        self.done = False
        for opt in ch["rest_options"]:
            btn = discord.ui.Button(label=opt["label"][:80], style=discord.ButtonStyle.success)
            btn.callback = self._cb(opt)
            self.add_item(btn)

    def _cb(self, opt: dict):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id not in self.run.members:
                return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
            if opt.get("modal"):
                return await interaction.response.send_modal(_RestLineModal(self.cog, self.run, self.ch))
            if self.done:
                return
            self.done = True
            self.stop()
            res = self.run.apply_rest_choice(self.ch["index"], opt["key"])
            self.cog._persist()
            key_txt = f"\n🔑 Nhận Chìa Khóa: **{res['gained_key']}** ({res['all_keys']}/9)" if res.get("gained_key") else ""
            # Roll Hành lang Huyết Vụ sau tầng 11, 13, 15, 17 (tương ứng sau ban 6, 7, 8)
            roll_after = {5: 11, 6: 13, 7: 15, 8: 17}.get(self.ch["index"])
            if roll_after and self.run.roll_kali_corridor(roll_after):
                self.cog._persist()
                await interaction.response.edit_message(content=f"✅ Hoàn thành Ban {self.ch['ban']} — Gắn Kết: **{res['bond']}/9**{key_txt}", embed=None, view=None)
                if interaction.channel is not None:
                    await cinema.play_beats(interaction.channel, CN.KALI_CORRIDOR_BEATS)
                    emb = discord.Embed(
                        title="🩸 Chọn cách thuyết phục Huyết Vụ",
                        description="Cô không ngẩng lên. Bạn chọn:",
                        color=0xC0392B,
                    )
                    _apply_img(emb, "kali")
                    await interaction.channel.send(embed=emb, view=_KaliView(self.cog, self.run))
                return
            emb = discord.Embed(
                title=f"✅ Hoàn thành Ban {self.ch['ban']}",
                description=f"Gắn Kết: **{res['bond']}/9**{key_txt}\n\n{self.run.status_summary()}\n\nGõ **`!dg_tiep`** để sang ban tiếp theo (hoặc **`!dg_boss {self.ch['index']}`** để xem lại phân cảnh Boss Room 5 hồi).",
                color=0x2ECC71,
            )
            await interaction.response.edit_message(embed=emb, view=None)
            if self.ch["index"] == 4 and interaction.channel is not None:
                await cinema.play_beats(interaction.channel, CN.GARION_TRANSITION_BEATS)

        return callback


class _KaliView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.done = False

    async def _finish(self, interaction: discord.Interaction, choice: str):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        if self.done:
            return
        res = self.run.resolve_kali_corridor(choice)
        if res["recruited"]:
            self.done = True
            self.stop()
        self.cog._persist()
        emb = discord.Embed(
            title="🩸 Huyết Vụ" + (" — ĐÃ NHẬP ĐỘI!" if res["recruited"] else ""),
            description=res["reply"] + "\n\nGõ **`!dg_tiep`** để tiếp tục hành trình.",
            color=0x2ECC71 if res["recruited"] else 0xE67E22,
        )
        await interaction.response.edit_message(embed=emb, view=None if res["recruited"] else self)

    @discord.ui.button(label="Đặt Thẻ Tên xuống sàn.", style=discord.ButtonStyle.success)
    async def by_cards(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finish(interaction, "cards")

    @discord.ui.button(label="Clash một đòn để chứng minh", style=discord.ButtonStyle.primary)
    async def by_clash(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finish(interaction, "clash")

    @discord.ui.button(label="Nhờ Vergilius lên tiếng", style=discord.ButtonStyle.secondary)
    async def by_verg(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finish(interaction, "vergilius")


class _Floor19View(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=60)
        self.cog = cog
        self.run = run
        self.done = False

    @discord.ui.button(label="Ở lại.", style=discord.ButtonStyle.secondary)
    async def stay(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.done:
            return
        self.done = True
        self.stop()
        res = self.run.finalize_ending("dream")
        self.cog._persist()
        emb = discord.Embed(title=f"🌙 Kết cục: {res['ending']}", description=res["desc"], color=0x5D6D7E)
        _apply_img(emb, "ending_dream")
        await interaction.response.edit_message(embed=emb, view=None)

    @discord.ui.button(label="Đi tiếp xuống Tầng 20", style=discord.ButtonStyle.danger)
    async def go(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.done:
            return
        self.done = True
        self.stop()
        self.run.chapter_index = 11
        self.run.floor = 20
        self.cog._persist()
        await interaction.response.edit_message(content="Đội đã hồi phục và bước xuống **Tầng 20: Trọng Tài**.", embed=None, view=None)
        await self.cog._send_garion_scene(interaction.channel, self.run)


class _GarionPhase2TriggerView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=600)
        self.cog = cog
        self.run = run
        self.done = False

    @discord.ui.button(label="Pha 2: 35% HP · 10 cột trụ", style=discord.ButtonStyle.danger, emoji="🏛️")
    async def trigger_p2(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.run.leader_id and not self.cog._is_admin(interaction.user):
            return await interaction.response.send_message("❌ Chỉ đội trưởng hoặc Admin mới chuyển pha.", ephemeral=True)
        if self.done:
            return
        self.done = True
        self.stop()
        await interaction.response.defer()
        try:
            await interaction.message.delete()
        except Exception:
            pass
        channel = interaction.channel
        if channel is None:
            return

        from core import day_gieng_garion as G
        pr = G.compute_pillar_resolution(self.run.recruited_elites, len(self.run.members))
        quotes_txt = "\n".join(f"-# {q}" for q in pr["quotes"]) if pr["quotes"] else "-# (Không có Elite đi cùng — đội gánh trọn 10 cột!)"
        p_img = _get_scene_image("pillars_10")
        if p_img:
            await channel.send(content=p_img)
        await cinema.send_rp_block(
            channel,
            (
                "```ansi\n[HỆ THỐNG] Pha 2 · Mười cột trụ · Mốc 35% HP\n```\n"
                "*Garion bật cười, lần đầu đứng hẳn dậy. Mười cột trụ xuyên qua cả mười ban. Vergilius bị ghim xuống.*\n"
                f"{quotes_txt}\n"
                f"-# Elite chặn cột: {pr['elite_blocked']}/10 · Cột đội chịu thay: {pr['player_absorbed']}\n"
                "*Kali đã mất một mắt. Cô quay lưng về phía các bạn.*\n"
                "**Kali:** “Này. Nói thật đi, các người từ sau này đến đúng không? Sau hôm nay… tụi nó có ổn không?”"
            ),
        )

        # Native Discord Poll cho đối thoại Kali
        k_choice, _ = await cinema.run_poll(
            channel,
            prompt="Trả lời Kali:",
            options=[
                ("fine", "Ổn cả."),
                ("remember", "Không. Nhưng có người còn nhớ."),
                ("stop", "Đừng đánh nữa."),
                ("cards", "Đọc lên các Thẻ Tên."),
            ],
            allowed_voters=self.run.members,
            timeout=45.0,
            tag="kali_dialogue",
        )
        k_choice = k_choice or "remember"
        answered_remembered = k_choice in ("remember", "cards")
        cards_read = k_choice == "cards"
        lead_map = {
            "fine": "**Kali:** “Nói dối dở quá.”\n-# Không có hiệu ứng.",
            "remember": "**Kali:** “Vậy đủ rồi.”\n-# +Power cho đòn cuối!",
            "stop": "*Cô mỉm cười và vẫn bước lên.*",
            "cards": f"*Bạn đọc lên {len(self.run.cards)} Thẻ Tên.*\n-# Mỗi tên thêm 1 lớp Manifest cho Mimicry!",
        }
        cards_for_manifest = len(self.run.cards) if cards_read else 0
        ms = G.compute_mimicry_strike(
            cards_for_manifest,
            answered_remembered=answered_remembered,
            bond=self.run.bond,
            pillar_absorbed=pr["player_absorbed"],
        )
        m_img = _get_scene_image("mimicry_final")
        if m_img:
            await channel.send(content=m_img)
        detail = "\n".join(f"-# {ln}" for ln in ms["lines"])
        await cinema.send_rp_block(
            channel,
            (
                f"{lead_map[k_choice]}\n"
                "```ansi\n[HỆ THỐNG] Pha 3 · Đòn Mimicry cuối\n```\n"
                f"{detail}\n"
                f"*{ms['narration']}*"
            ),
        )

        # Native Discord Poll cho Lựa Chọn Cuối
        final_key, _ = await cinema.run_poll(
            channel,
            prompt="Lựa chọn cuối — Đừng nhắm mắt:",
            options=[(o["key"], o["label"]) for o in C.FINAL_CHOICES],
            allowed_voters=self.run.members,
            timeout=60.0,
            tag="final_choice",
        )
        final_key = final_key or "stay_watch"
        if final_key == "stay_watch":
            await cinema.send_rp_block(channel, "-# *Bấm nút bên dưới để gọi tên ở dòng thứ mười một.*")
            return await channel.send(view=_TrueEndingButtonView(self.cog, self.run))

        res = self.run.finalize_ending(final_key)
        self.cog._persist()
        await cinema.send_rp_block(
            channel,
            f"```ansi\n[KẾT CỤC] {res['ending']}\n```\n*{res['desc']}*",
        )


class _TrueEndingButtonView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=180)
        self.cog = cog
        self.run = run

    @discord.ui.button(label="Gọi tên dòng thứ mười một", style=discord.ButtonStyle.success, emoji="📓")
    async def open_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        await interaction.response.send_modal(_TrueEndingModal(self.cog, self.run))


class _KaliDialogueView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun, pillar_absorbed: int):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.pillar_absorbed = pillar_absorbed
        self.answered_remembered = False
        self.cards_read = False
        self.done = False

    async def _run_phase3(self, interaction: discord.Interaction, lead_line: str):
        if self.done:
            return
        self.done = True
        self.stop()
        from core import day_gieng_garion as G
        cards_for_manifest = len(self.run.cards) if self.cards_read else 0
        ms = G.compute_mimicry_strike(
            cards_for_manifest,
            answered_remembered=self.answered_remembered,
            bond=self.run.bond,
            pillar_absorbed=self.pillar_absorbed,
        )
        detail = "\n".join(ms["lines"])
        emb = discord.Embed(
            title="⚔️ Pha 3: Đòn Mimicry cuối",
            description=(
                f"{lead_line}\n\n"
                f"{detail}\n\n"
                f"{ms['narration']}\n\n"
                "**Lựa chọn cuối — Đừng nhắm mắt:**"
            ),
            color=0x992D22,
        )
        _apply_img(emb, "mimicry_final")
        await interaction.response.edit_message(embed=emb, view=_FinalChoiceView(self.cog, self.run))

    @discord.ui.button(label="Ổn cả.", style=discord.ButtonStyle.secondary, row=0)
    async def opt_fine(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._run_phase3(interaction, "**Kali:** “Nói dối dở quá.” *(Không có hiệu ứng)*")

    @discord.ui.button(label="Không. Nhưng có người còn nhớ.", style=discord.ButtonStyle.success, row=0)
    async def opt_rem(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.answered_remembered = True
        await self._run_phase3(interaction, "**Kali:** “Vậy đủ rồi.” *(+Power cho đòn cuối!)*")

    @discord.ui.button(label="Đừng đánh nữa.", style=discord.ButtonStyle.secondary, row=1)
    async def opt_stop(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._run_phase3(interaction, "Cô mỉm cười và vẫn bước lên.")

    @discord.ui.button(label="Đọc lên các Thẻ Tên.", style=discord.ButtonStyle.primary, row=1)
    async def opt_cards(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.cards_read = True
        self.answered_remembered = True
        await self._run_phase3(
            interaction,
            f"Bạn đọc lên **{len(self.run.cards)} Thẻ Tên** — mỗi tên thêm **1 lớp Manifest** cho Mimicry!",
        )


class _FinishBranchAView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run

    @discord.ui.button(label="Kết thúc lượt 10 (Rút lui giữ Thẻ Tên)", style=discord.ButtonStyle.primary)
    async def finish(self, interaction: discord.Interaction, button: discord.ui.Button):
        res = self.run.finalize_ending("walk_away")
        self.cog._persist()
        await interaction.response.defer()
        try:
            await interaction.message.delete()
        except Exception:
            pass
        if interaction.channel is not None:
            await cinema.send_rp_block(
                interaction.channel,
                (
                    f"```ansi\n[KẾT CỤC] {res['ending']}\n```\n"
                    f"*Đội rút lui thành công ở lượt 10, giữ lại {len(self.run.cards)}/10 Thẻ Tên.*\n"
                    f"*{res['desc']}*"
                ),
            )


class _TrueEndingModal(discord.ui.Modal, title="Hậu kết: Dòng thứ mười một"):
    mira_input = discord.ui.TextInput(label="Dòng thứ mười một còn trống. Gọi tên cô ấy:", max_length=40, required=True)

    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=120)
        self.cog = cog
        self.run = run

    async def on_submit(self, interaction: discord.Interaction):
        res = self.run.finalize_ending("stay_watch", mira_typed_name=str(self.mira_input.value))
        self.cog._persist()
        await interaction.response.send_message(content=f"-# Đã viết tên: **{self.mira_input.value}**", ephemeral=True)
        if interaction.channel is None:
            return
        end_img = _get_scene_image("ending_true" if res["true_ending"] else "mira")
        if end_img:
            await interaction.channel.send(content=end_img)
        tag = "KẾT CỤC THẬT" if res["true_ending"] else "KẾT CỤC"
        await cinema.send_rp_block(
            interaction.channel,
            (
                f"```ansi\n[{tag}] {res['ending']}\n```\n"
                f"*{res['desc']}*\n"
                f"-# {len(self.run.cards)}/10 Thẻ Tên · {len(self.run.all_keys)}/9 Chìa Khóa · Gắn Kết {self.run.bond}/9"
            ),
        )
        await cinema.play_floor20_finale(interaction.channel, true_ending=bool(res["true_ending"]))


class _FinalChoiceView(discord.ui.View):
    def __init__(self, cog: DayGiengCog, run: DayGiengRun):
        super().__init__(timeout=300)
        self.cog = cog
        self.run = run
        self.done = False
        for opt in C.FINAL_CHOICES:
            btn = discord.ui.Button(
                label=opt["label"][:80],
                style=discord.ButtonStyle.danger if opt["key"] == "stop_a" else (discord.ButtonStyle.success if opt["key"] == "stay_watch" else discord.ButtonStyle.secondary),
            )
            btn.callback = self._cb(opt["key"])
            self.add_item(btn)

    def _cb(self, choice_key: str):
        async def callback(interaction: discord.Interaction):
            if choice_key == "stay_watch":
                return await interaction.response.send_modal(_TrueEndingModal(self.cog, self.run))
            if self.done:
                return
            self.done = True
            self.stop()
            res = self.run.finalize_ending(choice_key)
            self.cog._persist()
            emb = discord.Embed(title=f"📖 Kết cục: {res['ending']}", description=res["desc"], color=0x7B241C)
            await interaction.response.edit_message(embed=emb, view=None)

        return callback


class _BattleGateView(discord.ui.View):
    """Cổng chiến đấu thật tích hợp trực tiếp vào mỗi Ban trước khi thuyết phục Elite & vào Trạm Nghỉ."""

    def __init__(self, cog: "DayGiengCog", run: DayGiengRun, ch: dict):
        super().__init__(timeout=900)
        self.cog = cog
        self.run = run
        self.ch = ch
        self.done = False
        self.started = False
        self.finish_battle.disabled = True

    @discord.ui.button(label="Đấu Dị Thể L Corp", style=discord.ButtonStyle.secondary, emoji="☣️")
    async def start_abno_battle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        if interaction.guild is None or interaction.channel is None:
            return
        await interaction.response.defer(ephemeral=True)
        ok, msg = await self.cog.launch_event_battle(interaction.guild, interaction.channel, self.run, "abno")
        if not ok:
            return await interaction.followup.send(msg, ephemeral=True)
        self.started = True
        self.start_abno_battle.disabled = True
        self.start_battle.disabled = True
        self.finish_battle.disabled = True  # Khoá nút xanh khi đang đánh — thắng trận tự dẫn tiếp
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass
        await interaction.followup.send(f"☣️ Đã gọi Dị Thể **{msg}** từ sổ quản thúc L Corp cũ! Đánh xong cốt truyện sẽ **tự động tiếp tục**.", ephemeral=True)

    @discord.ui.button(label="Vào trận (DungeonRun)", style=discord.ButtonStyle.danger, emoji="⚔️")
    async def start_battle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        if interaction.guild is None or interaction.channel is None:
            return
        await interaction.response.defer(ephemeral=True)
        ok, msg = await self.cog.launch_event_battle(interaction.guild, interaction.channel, self.run, self.ch["elite_key"])
        if not ok:
            return await interaction.followup.send(msg, ephemeral=True)
        self.started = True
        self.start_abno_battle.disabled = True
        self.start_battle.disabled = True
        self.finish_battle.disabled = True  # Khoá nút xanh khi đang đánh — thắng trận tự dẫn tiếp
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass
        await interaction.followup.send(f"⚔️ Đã mở trận **{msg}**! Đánh xong cốt truyện sẽ **tự động tiếp tục**.", ephemeral=True)

    @discord.ui.button(label="Đã đánh xong / Tiếp tục", style=discord.ButtonStyle.success, emoji="✅")
    async def finish_battle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        if self.done:
            return
        if not self.started:
            return await interaction.response.send_message("⚠️ Hãy vào đánh 1 trong 2 thử thách trước!", ephemeral=True)
        # Nếu trận thật đang chạy và boss còn sống thì nhắc đánh xong trước
        if interaction.channel is not None:
            active = getattr(self.cog.bot, "active_dungeons", {}).get(interaction.channel.id)
            if active is not None and getattr(active, "event_tag", None) == "day_gieng":
                enemy = getattr(active, "enemies", {}).get(1)
                if enemy and enemy.get("hp", 0) > 0:
                    return await interaction.response.send_message(
                        f"⚠️ Boss **{enemy['name']}** vẫn còn **`{enemy['hp']}/{enemy['max_hp']}` HP**! Đánh hạ trước hoặc dùng `!dg_quit` để reset.",
                        ephemeral=True,
                    )
        self.done = True
        self.stop()
        await interaction.response.defer()
        # Tổng kết sinh tử & xoá post 🔒 Boss Room (dù thắng hay thua)
        if interaction.guild is not None and interaction.channel is not None:
            from core import day_gieng_bossroom as BR
            active = getattr(self.cog.bot, "active_dungeons", {}).get(interaction.channel.id)
            total_humans = len(self.run.members)
            alive_humans = total_humans
            if active is not None:
                humans = [p for p in getattr(active, "players", {}).values() if not p.get("is_story_ally")]
                if humans:
                    total_humans = len(humans)
                    alive_humans = sum(1 for p in humans if p.get("hp", 0) > 0)
            await cinema.send_rp_block(
                interaction.channel,
                BR.format_boss_room_end(
                    self.ch["elite_name"],
                    victory=(alive_humans > 0),
                    alive_count=alive_humans,
                    total_count=total_humans,
                ),
            )
            if self.run.boss_room_thread_id:
                await self.cog._delete_thread_safe(interaction.guild, self.run.boss_room_thread_id)
                self.run.boss_room_thread_id = None
                self.cog._persist()
        try:
            await interaction.message.unpin()
        except Exception:
            pass
        try:
            await interaction.message.delete()
        except Exception:
            pass
        if interaction.channel is not None:
            await self.cog._continue_chapter_after_battle(interaction.channel, self.run, self.ch)


class _GateFightOrPersuadeView(discord.ui.View):
    """Cho phép đội đấu thật với Vergilius (DungeonRun) ở Cổng trước khi qua Tầng 1."""

    def __init__(self, cog: "DayGiengCog", run: DayGiengRun, *, pass_after_trial: bool = False):
        super().__init__(timeout=600)
        self.cog = cog
        self.run = run
        self.pass_after_trial = pass_after_trial
        self.fought = False
        self._btn_pass: discord.ui.Button | None = None

        if pass_after_trial:
            btn_pass = discord.ui.Button(
                label="Đã trụ qua / Bước vào Tầng 1",
                style=discord.ButtonStyle.success,
                emoji="✅",
                disabled=True,
            )
            btn_pass.callback = self._pass_trial
            self._btn_pass = btn_pass
            self.add_item(btn_pass)
        else:
            btn_pers = discord.ui.Button(label="Thuyết phục Vergilius", style=discord.ButtonStyle.primary, emoji="🗣️")
            btn_pers.callback = self._persuade
            self.add_item(btn_pers)

    @discord.ui.button(label="Đấu thật với Vergilius (DungeonRun)", style=discord.ButtonStyle.danger, emoji="⚔️")
    async def fight_verg(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Chỉ thành viên trong đội mới vào trận.", ephemeral=True)
        if interaction.guild is None or interaction.channel is None:
            return
        await interaction.response.defer(ephemeral=True)
        ok, msg = await self.cog.launch_event_battle(interaction.guild, interaction.channel, self.run, "vergilius")
        if not ok:
            return await interaction.followup.send(msg, ephemeral=True)
        self.fought = True
        for child in self.children:
            child.disabled = True
        # Khoá TOÀN BỘ nút (kể cả Thuyết phục / Bước qua) khi trận Vergilius đã mở
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass
        await interaction.followup.send(
            f"⚔️ Đã mở trận thử thách với **{msg}** (`HP: ???`)! Thắng trận, cốt truyện sẽ **tự động đóng phòng & dẫn vào Tầng 1**.",
            ephemeral=True,
        )

    async def _pass_trial(self, interaction: discord.Interaction):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Chỉ thành viên trong đội mới chọn được.", ephemeral=True)
        if not self.fought:
            return await interaction.response.send_message(
                "⚠️ Hãy bấm **⚔️ Đấu thật với Vergilius (DungeonRun)** để đỡ đòn thử trước khi bước qua cổng!",
                ephemeral=True,
            )
        self.run.pass_gate()
        self.cog._persist()
        await interaction.response.defer()
        try:
            await interaction.message.delete()
        except Exception:
            pass
        if interaction.channel is not None:
            await cinema.send_rp_block(interaction.channel, f"{S.GATE_PASS_LINE}")
            await interaction.channel.send(view=_ContinueView(self.cog, self.run, label="Bước vào Tầng 1"))

    async def _persuade(self, interaction: discord.Interaction):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Chỉ thành viên trong đội mới chọn được.", ephemeral=True)
        if self.fought or self.run.boss_room_thread_id:
            return await interaction.response.send_message(
                "⚔️ Trận **Vergilius** đang diễn ra! Hãy hoàn thành trận tại post **🎛️ L Corp · Điều khiển** trước.",
                ephemeral=True,
            )
        await interaction.response.defer()
        try:
            await interaction.message.delete()
        except Exception:
            pass
        if interaction.channel is not None:
            await interaction.channel.send(view=_GatePersuasionView(self.cog, self.run))


class _ContinueView(discord.ui.View):
    """Nút bấm nhanh để đi tiếp cảnh/ban kế tiếp mà không cần nhớ gõ lệnh."""

    def __init__(self, cog: "DayGiengCog", run: DayGiengRun, *, label: str = "Tiếp tục", boss_ban: int | None = None):
        super().__init__(timeout=600)
        self.cog = cog
        self.run = run
        self.boss_ban = boss_ban
        self.done = False

        btn_next = discord.ui.Button(label=label[:80], style=discord.ButtonStyle.success, emoji="▶️")
        btn_next.callback = self._go_next
        self.add_item(btn_next)

        if boss_ban is not None:
            btn_boss = discord.ui.Button(label=f"Xem 5 hồi Boss Room {boss_ban}", style=discord.ButtonStyle.primary, emoji="🎬")
            btn_boss.callback = self._watch_boss
            self.add_item(btn_boss)

    async def _go_next(self, interaction: discord.Interaction):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        if self.done:
            return
        self.done = True
        self.stop()
        await interaction.response.defer()
        try:
            await interaction.message.delete()
        except Exception:
            pass
        if interaction.channel is None:
            return
        idx = self.run.chapter_index
        if idx == 0:
            await cinema.send_rp_block(
                interaction.channel,
                (
                    "```ansi\n[HỆ THỐNG] Tầng 1 · Sảnh tiếp tân\n```\n"
                    "*Sảnh tiếp tân sáng trắng. Một cô gái ngồi sau bàn với cuốn sổ chấm công dày cộp.*\n"
                    "*Trên cổ cô là chiếc bao thẻ trống. Tên cô viết nhỏ ở góc bìa cuốn sổ.*\n"
                    "-# Bấm nút bên dưới để gọi đúng tên cô."
                ),
            )
            mira_url = _get_scene_image("mira")
            if mira_url:
                await interaction.channel.send(content=mira_url)
            return await interaction.channel.send(view=_MiraView(self.cog, self.run))
        if 1 <= idx <= len(C.CHAPTERS):
            return await self.cog._run_chapter_rp_flow(interaction.channel, self.run, C.CHAPTERS[idx - 1])
        if idx == 10:
            name_echo = f"\n-# *Cái tên bạn đã gõ ở cổng hiện lên mặt nước: {self.run.remembered_name}*" if self.run.remembered_name else ""
            await cinema.send_rp_block(
                interaction.channel,
                (
                    "```ansi\n[HỆ THỐNG] Tầng 19 · Ban Kiến Trúc · “Giọng dưới đáy”\n```\n"
                    "-# **Mảnh 7 — Thứ còn lại.** Sàn là mặt nước. Một giọng nữ ấm đến mức ai cũng muốn ngồi xuống.\n"
                    "**Giọng dưới đáy:** “Mọi người mệt rồi. Để mình giữ hết cho. Chỉ cần đừng đi nữa.”"
                    f"{name_echo}"
                ),
            )
            f19_url = _get_scene_image("floor_19")
            if f19_url:
                await interaction.channel.send(content=f19_url)
            picked, _ = await cinema.run_poll(
                interaction.channel,
                prompt="Tầng 19 — Bạn sẽ ở lại hay đi tiếp?",
                options=[
                    ("stay", "Ở lại."),
                    ("go", "Đi tiếp xuống Tầng 20"),
                ],
                allowed_voters=self.run.members,
                timeout=45.0,
                tag="floor_19",
            )
            if picked == "stay":
                res = self.run.finalize_ending("dream")
                self.cog._persist()
                return await cinema.send_rp_block(
                    interaction.channel,
                    f"```ansi\n[KẾT CỤC] {res['ending']}\n```\n*{res['desc']}*",
                )
            self.run.chapter_index = 11
            self.run.floor = 20
            self.cog._persist()
            await cinema.send_rp_block(interaction.channel, "*Đội đã hồi phục và bước xuống Tầng 20: Trọng Tài.*")
            return await self.cog._send_garion_scene(interaction.channel, self.run)
        await self.cog._send_garion_scene(interaction.channel, self.run)

    async def _watch_boss(self, interaction: discord.Interaction):
        if interaction.user.id not in self.run.members:
            return await interaction.response.send_message("❌ Bạn không ở trong đội.", ephemeral=True)
        await interaction.response.send_message(content=f"-# Đang chiếu 5 hồi Boss Room {self.boss_ban}...", ephemeral=True)
        if interaction.channel is not None and self.boss_ban is not None:
            await cinema.run_boss_room_cinematic(
                interaction.channel, self.boss_ban, self.run, persuaded=True, on_alert_change=self.cog._persist
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(DayGiengCog(bot))
