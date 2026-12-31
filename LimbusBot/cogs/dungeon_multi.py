"""cogs/dungeon_multi.py — Dungeon chế độ NHIỀU ID.

!dkenh add|remove|list #forum   (Admin) chọn kênh Forum dùng cho chế độ này
!chon <số>                      đổi ID đang thao tác
!doihinh                        xem đội đang chiến

Mỗi trận chỉ mở 2 bài Forum, dùng suốt các Tầng:
  🎛️ Điều khiển (ghim trong Forum): gõ !slots / !nham / !check, chọn Pack, Gift, Room, Shop.
  ✨ Highlight: cảnh highlight và kết quả Turn (tin kết quả mới nhất được ghim trong bài).
Mỗi Turn, mỗi ID đánh trong bài tạm của nó (đủ cảnh tung xu như Dungeon thường), đánh xong thì xoá;
1 ID đánh mạnh nhất được chiếu ở bài Highlight. Đánh Boss thì ID nào cũng là highlight.
"""
import asyncio
import io
import json
import logging
import os

import discord
from discord.ext import commands

from core import multi_id, user_level, dungeon_gift_ui
from core.economy import is_hardcore_hp_locked
from core.dungeon_battle import DungeonRun
from data.identities import IDENTITY_DB
from data.sinners import ALL_SINNERS, sinner_display_name

LOG = logging.getLogger("limbus.multi")
CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "multi_dungeon.json")

FLURRY_AT_ONCE = 4        # số bài tạm mở cùng lúc
FLURRY_PAUSE = 1.0        # giây giữa 2 nhịp đánh dồn dập
HIGHLIGHT_PAUSE = 1.4     # giây giữa 2 embed highlight
LINGER = 4.0              # giây giữ bài tạm trước khi xoá
OTHER = "_other"          # nhóm "ID ngoài Sinner" trong bảng chọn


def _load_config() -> dict:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        LOG.exception("Không đọc được %s", CONFIG_PATH)
        return {}


def _save_config(data: dict) -> None:
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, CONFIG_PATH)


def split_embed(embed: discord.Embed) -> list:
    """Chia embed quá khổ (đội 12 ID dễ vượt trần 6000 ký tự của Discord)."""
    if len(embed) <= 5800 and len(embed.description or "") <= 4000 and len(embed.fields) <= 25:
        return [embed]
    desc = embed.description or ""
    out = []
    while True:
        cut = desc[:4000]
        if len(desc) > 4000 and "\n" in cut:
            cut = cut[:cut.rfind("\n")]
        out.append(discord.Embed(title=embed.title if not out else None, description=cut or None, color=embed.color))
        desc = desc[len(cut):].lstrip("\n")
        if not desc:
            break
    for field in embed.fields:
        cur = out[-1]
        if len(cur) + len(field.name) + len(field.value) > 5500 or len(cur.fields) >= 25:
            cur = discord.Embed(color=embed.color)
            out.append(cur)
        cur.add_field(name=field.name, value=field.value, inline=field.inline)
    if embed.image.url:
        out[-1].set_image(url=embed.image.url)
    return out


# =====================================================================
# Chọn chế độ + chọn đội
# =====================================================================
class ModeView(discord.ui.View):
    def __init__(self, cog, ctx, start_normal):
        super().__init__(timeout=120)
        self.cog, self.ctx, self.start_normal = cog, ctx, start_normal
        self.used = False

    async def interaction_check(self, interaction):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("❌ Bảng này không dành cho bạn!", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Thường (1 ID)", emoji="⚔️", style=discord.ButtonStyle.primary)
    async def normal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.used:
            return
        self.used = True
        self.stop()
        await interaction.response.edit_message(content="⚔️ Chế độ **Thường**.", view=None)
        await self.start_normal()

    @discord.ui.button(label="Nhiều ID", emoji="👥", style=discord.ButtonStyle.success)
    async def multi(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.used:
            return
        problem = self.cog.cannot_start(self.ctx)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        self.used = True
        self.stop()
        view = TeamView(self.cog, self.ctx)
        await interaction.response.defer()
        embed, files = await view.payload()
        await interaction.edit_original_response(content=None, embed=embed, view=view, attachments=files)


class TeamView(discord.ui.View):
    """Chọn đội: mỗi Sinner 1 ID, ID ngoài Sinner vào ô ➕. Thứ tự chọn = thứ tự ra trận."""

    def __init__(self, cog, ctx):
        super().__init__(timeout=600)
        self.cog, self.ctx = cog, ctx
        self.picks: list[str] = []
        self.group = ALL_SINNERS[0]
        self.started = False
        self.arts: dict = {}   # ảnh thẻ Uptie III/IV đã bốc cho lần chọn đội này
        self.owned = cog.owned_ids(ctx.author)
        self._build()

    async def interaction_check(self, interaction):
        if interaction.user.id != self.ctx.author.id:
            await interaction.response.send_message("❌ Bảng này không dành cho bạn!", ephemeral=True)
            return False
        return True

    def _group_keys(self, group) -> list:
        want = None if group == OTHER else group
        return [k for k in self.owned if multi_id.sinner_of(k) == want]

    def _tag(self, key) -> str:
        return f"✅ **SELECTED #{self.picks.index(key) + 1}**\n{IDENTITY_DB[key].name}"

    def embed(self) -> discord.Embed:
        e = discord.Embed(
            title=f"👥 Chọn đội — {len(self.picks)}/{multi_id.MAX_UNITS} ID",
            description="Chọn Sinner ở menu trên, chọn ID ở menu dưới. **#1 là ID đứng đầu** (lên tối đa 3 Ô, "
                        "ID khác tối đa 2, tổng 12; đủ 12 ID thì mỗi ID 1 Ô).",
            color=0x8E44AD)
        for sinner in ALL_SINNERS:
            chosen = next((k for k in self.picks if multi_id.sinner_of(k) == sinner), None)
            count = len(self._group_keys(sinner))
            value = self._tag(chosen) if chosen else (f"— ({count} ID)" if count else "— (chưa có ID)")
            e.add_field(name=sinner_display_name(sinner), value=value, inline=True)
        extras = [k for k in self.picks if multi_id.sinner_of(k) is None]
        for key in extras:
            e.add_field(name="Ngoài Sinner", value=self._tag(key), inline=True)
        if len(extras) < len(self._group_keys(OTHER)) and len(self.picks) < multi_id.MAX_UNITS:
            e.add_field(name="➕", value="Thêm ID ngoài Sinner", inline=True)
        if self.picks:
            lead = IDENTITY_DB[self.picks[0]]
            if lead.image_url:
                e.set_thumbnail(url=lead.image_url)
        return e

    def _build(self):
        self.clear_items()
        groups = [discord.SelectOption(label=sinner_display_name(s), value=s, default=s == self.group,
                                       description=f"{len(self._group_keys(s))} ID") for s in ALL_SINNERS]
        groups.append(discord.SelectOption(label="➕ ID ngoài Sinner", value=OTHER, default=self.group == OTHER,
                                           description=f"{len(self._group_keys(OTHER))} ID"))
        first = discord.ui.Select(placeholder="Chọn Sinner", options=groups, row=0)

        async def pick_group(interaction, select=first):
            self.group = select.values[0]
            await self._redraw(interaction)

        first.callback = pick_group
        self.add_item(first)

        keys = self._group_keys(self.group)[:25]
        if keys:
            options = []
            for k in keys:
                mark = f"✅ #{self.picks.index(k) + 1} · " if k in self.picks else ""
                options.append(discord.SelectOption(label=(mark + IDENTITY_DB[k].name)[:100], value=k,
                                                    description="Chọn lại để bỏ" if k in self.picks else None))
            second = discord.ui.Select(placeholder="Chọn ID (chọn lại ID đã chọn để bỏ)", options=options, row=1)

            async def pick_id(interaction, select=second):
                self.toggle(select.values[0])
                await self._redraw(interaction)

            second.callback = pick_id
            self.add_item(second)

        for label, style, handler, disabled in (
                ("▶ Bắt đầu", discord.ButtonStyle.success, self.start, not self.picks),
                ("🗑 Xoá hết", discord.ButtonStyle.secondary, self.clear_picks, not self.picks),
                ("✖ Huỷ", discord.ButtonStyle.danger, self.cancel, False)):
            button = discord.ui.Button(label=label, style=style, row=2, disabled=disabled)
            button.callback = handler
            self.add_item(button)

    def toggle(self, key: str):
        if key in self.picks:
            self.picks.remove(key)
            return
        sinner = multi_id.sinner_of(key)
        if sinner:   # đổi ID của cùng Sinner: giữ nguyên vị trí
            for i, old in enumerate(self.picks):
                if multi_id.sinner_of(old) == sinner:
                    self.picks[i] = key
                    return
            if sum(1 for k in self.picks if multi_id.sinner_of(k)) >= multi_id.MAX_SINNER_PICKS:
                return
        if len(self.picks) < multi_id.MAX_UNITS:
            self.picks.append(key)

    async def payload(self):
        """(embed, [ảnh lưới thẻ]). Vẽ ảnh lỗi (thiếu Pillow...) thì trả bảng chữ như cũ."""
        try:
            from core import team_image
            picks, owned = list(self.picks), self.owned
            browsing = None if self.group == OTHER else self.group
            portraits = await team_image.load_portraits(picks, self.cog.bot, self.arts)
            data, fname = await asyncio.to_thread(team_image.render_media, picks, owned, portraits, browsing, self.arts)
        except Exception:
            LOG.exception("Vẽ ảnh chọn đội lỗi")
            return self.embed(), []
        embed = self.embed()
        embed.clear_fields()
        embed.set_thumbnail(url=None)
        embed.set_image(url=f"attachment://{fname}")
        return embed, [discord.File(io.BytesIO(data), filename=fname)]

    async def _redraw(self, interaction):
        self._build()
        await interaction.response.defer()   # tải ảnh có thể quá 3 giây
        embed, files = await self.payload()
        await interaction.edit_original_response(embed=embed, view=self, attachments=files)

    async def clear_picks(self, interaction):
        self.picks.clear()
        await self._redraw(interaction)

    async def cancel(self, interaction):
        self.stop()
        await interaction.response.edit_message(content="Đã huỷ.", embed=None, view=None, attachments=[])

    async def start(self, interaction):
        if self.started or not self.picks:
            return await interaction.response.defer()
        problem = self.cog.cannot_start(self.ctx)
        if problem:
            return await interaction.response.send_message(problem, ephemeral=True)
        self.started = True
        await interaction.response.edit_message(content="⏳ Đang mở hầm ngục...", view=None)
        try:
            thread = await self.cog.start_run(self.ctx, list(self.picks))
        except discord.HTTPException as exc:
            LOG.exception("Không mở được bài Forum")
            self.started = False
            return await interaction.edit_original_response(
                content=f"❌ Không tạo được bài Forum: {exc}. Bot cần quyền Tạo Bài, Gửi Tin Trong Chủ Đề, "
                        "Quản Lý Chủ Đề, Quản Lý Tin Nhắn.", view=self)
        self.stop()
        await interaction.edit_original_response(content=f"✅ Vào trận ở {thread.mention}")


class UnitSelectView(discord.ui.View):
    def __init__(self, run):
        super().__init__(timeout=600)
        self.run = run
        options = []
        for n, (uid, p) in enumerate(run.players.items(), 1):
            options.append(discord.SelectOption(
                label=p["name"][:100], value=str(n),
                description=f"HP {max(0, p['hp'])}/{p['max_hp']} · còn {run.slots_remaining(uid)} Ô"))
        self.select = discord.ui.Select(placeholder="Đổi ID đang thao tác", options=options[:25])
        self.select.callback = self.pick
        self.add_item(self.select)

    async def pick(self, interaction):
        if interaction.user.id != self.run.multi_owner:
            return await interaction.response.send_message("❌ Không phải đội của bạn!", ephemeral=True)
        uid = list(self.run.players)[int(self.select.values[0]) - 1]
        if self.run.players[uid]["hp"] <= 0:
            return await interaction.response.send_message("❌ ID này đã gục.", ephemeral=True)
        self.run.multi_active = uid
        await interaction.response.send_message(f"🎯 Đang thao tác: **{self.run.players[uid]['name']}**")


# =====================================================================
# Cog
# =====================================================================
class DungeonMultiCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.multi_floor_hook = self.floor_hook

    # ---------- cấu hình kênh ----------
    @commands.group(name="dkenh", invoke_without_command=True,
                    help="[ADMIN] Kênh Forum cho Dungeon nhiều ID: !dkenh add|remove|list #forum")
    @commands.guild_only()
    async def dkenh(self, ctx: commands.Context):
        await ctx.send("Dùng: `!dkenh add #forum`, `!dkenh remove #forum`, `!dkenh list`.")

    @dkenh.command(name="add")
    @commands.has_permissions(administrator=True)
    async def dkenh_add(self, ctx: commands.Context, channel: discord.abc.GuildChannel):
        if not isinstance(channel, discord.ForumChannel):
            return await ctx.send("❌ Chế độ này chơi theo bài đăng, hãy chọn một kênh **Forum**.")
        perms = channel.permissions_for(ctx.guild.me)
        missing = [name for name, ok in (
            ("Xem kênh", perms.view_channel), ("Tạo bài", perms.send_messages),
            ("Gửi tin trong chủ đề", perms.send_messages_in_threads), ("Quản lý chủ đề", perms.manage_threads),
            ("Quản lý tin nhắn (ghim)", perms.manage_messages), ("Gắn file", perms.attach_files),
            ("Nhúng liên kết", perms.embed_links)) if not ok]
        data = _load_config()
        ids = data.setdefault(str(ctx.guild.id), [])
        if channel.id not in ids:
            ids.append(channel.id)
            _save_config(data)
        warn = f"\n⚠️ Bot đang thiếu quyền ở kênh này: {', '.join(missing)}." if missing else ""
        await ctx.send(f"✅ Đã thêm {channel.mention} cho Dungeon nhiều ID.{warn}")

    @dkenh.command(name="remove")
    @commands.has_permissions(administrator=True)
    async def dkenh_remove(self, ctx: commands.Context, channel: discord.abc.GuildChannel):
        data = _load_config()
        ids = data.get(str(ctx.guild.id), [])
        if channel.id not in ids:
            return await ctx.send("❌ Kênh này chưa được thêm.")
        ids.remove(channel.id)
        _save_config(data)
        await ctx.send(f"✅ Đã bỏ {channel.mention}.")

    @dkenh.command(name="list")
    async def dkenh_list(self, ctx: commands.Context):
        ids = _load_config().get(str(ctx.guild.id), [])
        await ctx.send("Kênh Dungeon nhiều ID: " + (", ".join(f"<#{i}>" for i in ids) or "chưa có."))

    # ---------- lệnh trong trận ----------
    def _own_run(self, ctx):
        run = self.bot.active_dungeons.get(ctx.channel.id)
        if run is None or not multi_id.is_multi(run) or run.multi_owner != ctx.author.id:
            return None
        return run

    @commands.command(name="chon", help="Dungeon nhiều ID: đổi ID đang thao tác (!chon 3)")
    async def chon(self, ctx: commands.Context, number: int):
        run = self._own_run(ctx)
        if run is None:
            return await ctx.send("❌ Chỉ dùng trong bài Điều khiển của đội bạn.")
        uids = list(run.players)
        if not 1 <= number <= len(uids) or run.players[uids[number - 1]]["hp"] <= 0:
            return await ctx.send("❌ Số không hợp lệ hoặc ID đã gục.")
        run.multi_active = uids[number - 1]
        note = "" if multi_id.needs_input(run, run.multi_active) else " (ID này đã hết Ô)"
        await ctx.send(f"🎯 Đang thao tác: **{run.players[run.multi_active]['name']}**{note}")

    @commands.command(name="doihinh", help="Dungeon nhiều ID: xem đội và đổi ID đang thao tác")
    async def doihinh(self, ctx: commands.Context):
        run = self._own_run(ctx)
        if run is None:
            return await ctx.send("❌ Chỉ dùng trong bài Điều khiển của đội bạn.")
        await ctx.send(embed=self.roster_embed(run), view=UnitSelectView(run))

    def roster_embed(self, run) -> discord.Embed:
        current = multi_id.current_unit(run)
        lines = []
        for uid, p in run.players.items():
            if p["hp"] <= 0:
                lines.append(f"💀 {p['name']}")
                continue
            total = run.slots_total(uid)
            mark = "➡️" if uid == current else "▫️"
            lines.append(f"{mark} **{p['name']}** · HP {p['hp']}/{p['max_hp']} · SP {p.get('sanity', 0)}"
                         f" · Ô {total - run.slots_remaining(uid)}/{total}")
        return discord.Embed(title=f"Đội hình · Tầng {run.floor} · Turn {run.turn}",
                             description="\n".join(lines)[:4000], color=0x8E44AD)

    # ---------- bắt đầu ----------
    def owned_ids(self, member) -> list:
        """ID người này được phép dùng — đúng luật /equip (ID giới hạn phải tự roll / được cấp)."""
        from cogs.identity import RESTRICTED_IDENTITY_KEYS
        identity_cog = self.bot.get_cog("IdentityCog") or self.bot.get_cog("Identity")
        owned = []
        for key in IDENTITY_DB:
            if key in RESTRICTED_IDENTITY_KEYS:
                if identity_cog is None or not identity_cog._has_restricted_access(key, member):
                    continue
            owned.append(key)
        return owned

    def forums(self, guild) -> list:
        found = [guild.get_channel(i) for i in _load_config().get(str(guild.id), [])]
        return [c for c in found if isinstance(c, discord.ForumChannel)]

    def cannot_start(self, ctx) -> str | None:
        if ctx.guild is None:
            return "❌ Chế độ này chỉ chơi trong server."
        if not self.forums(ctx.guild):
            return "❌ Chưa có kênh Forum cho chế độ này. Admin gõ `!dkenh add #forum` trước."
        if is_hardcore_hp_locked(self.bot, ctx.author.id):
            return "☠️ Bạn đã cạn **Sinh Mệnh Tuần**, sang tuần sau mới vào Dungeon được."
        for channel_id, run in self.bot.active_dungeons.items():
            if getattr(run, "multi_owner", None) == ctx.author.id:
                return f"❌ Bạn đang có trận nhiều ID ở <#{channel_id}>. Vào đó gõ `!quit` nếu muốn bỏ."
        return None

    async def start_run(self, ctx, keys: list):
        owner = ctx.author.id
        party = [{"id": multi_id.unit_id(owner, i), "name": f"{i + 1}·{IDENTITY_DB[k].name}", "equip_key": k}
                 for i, k in enumerate(keys)]
        level = user_level.get_level(self.bot, owner)
        run = DungeonRun(party, offense_levels={p["id"]: level for p in party}, multi_owner=owner)
        run.multi_owner_name = ctx.author.display_name

        # Forum chỉ ghim được 1 bài -> ưu tiên Forum đang ít trận nhất.
        busy = [r.multi_forum_id for r in self.bot.active_dungeons.values() if multi_id.is_multi(r)]
        forum = min(self.forums(ctx.guild), key=lambda f: busy.count(f.id))
        run.multi_forum_id = forum.id
        thread = await self._open_floor_posts(run, forum)
        self.bot.active_dungeons[thread.id] = run

        thread_ctx = await self._thread_ctx(thread, ctx.author)
        run.interlude = True

        async def _open_floor():
            run.interlude = False
            from core.dungeon_rooms_ui import send_floor_room_lobby
            await send_floor_room_lobby(thread_ctx, self.bot, thread.id, run)

        await dungeon_gift_ui.send_pack_choice(thread_ctx, run, _open_floor)
        return thread

    async def _thread_ctx(self, thread, member):
        message = await thread.send(f"👥 {member.mention} đội đã sẵn sàng.")
        ctx = await self.bot.get_context(message)
        ctx.author = member
        return ctx

    async def _create_post(self, forum, name: str, **kwargs):
        if forum.flags.require_tag and forum.available_tags:
            kwargs["applied_tags"] = forum.available_tags[:1]
        created = await forum.create_thread(name=name[:100], **kwargs)
        return created.thread

    async def _open_floor_posts(self, run, forum):
        who = run.multi_owner_name
        guide = discord.Embed(
            title="🎛️ Cách chiến đấu",
            description=(
                "`!slots` xem Ô, nối dây, bấm **Win Rate / Damage** cho ID đang thao tác.\n"
                "`!nham <attack|skill|clash|focus|block> <quái> [skill]` ra lệnh cho ID đang thao tác.\n"
                "`!check <hành động> <quái>` xem tỉ lệ thắng và sát thương trước.\n"
                "Hết Ô của ID này thì tự chuyển sang ID kế. `!chon <số>` đổi ID, `!doihinh` xem cả đội, "
                "`!pslots` xem Ô cả đội.\n"
                "`!endturn` bỏ Ô còn lại của ID đang thao tác. Gán xong mọi ID thì Turn tự chạy."),
            color=0x8E44AD)
        control = await self._create_post(forum, f"🎛️ {who} · Điều khiển", embeds=[guide])
        highlight = await self._create_post(
            forum, f"✨ {who} · Highlight",
            content=f"Highlight và kết quả từng Turn. Ra lệnh ở {control.mention}.")
        await control.send(embed=self.roster_embed(run), content=f"✨ Highlight: {highlight.mention}")
        try:
            await control.edit(pinned=True)
        except discord.HTTPException:
            LOG.info("Forum %s đã có bài ghim khác, bỏ qua ghim", forum.id)
        run.multi_post_floor = run.floor
        run.multi_control_id = control.id
        run.multi_highlight_id = highlight.id
        run.multi_result_message = None
        run.multi_posts = getattr(run, "multi_posts", []) + [control.id, highlight.id]   # để !quit xoá hết
        return control

    async def _get_thread(self, thread_id):
        if not thread_id:
            return None
        channel = self.bot.get_channel(thread_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(thread_id)
            except discord.HTTPException:
                return None
        return channel

    async def close_posts(self, run, archive: bool = True):
        for thread_id, is_control in ((run.multi_control_id, True), (run.multi_highlight_id, False)):
            thread = await self._get_thread(thread_id)
            if thread is None:
                continue
            try:
                if is_control:
                    await thread.edit(pinned=False)
                if archive:
                    await thread.edit(archived=True, locked=True)
            except discord.HTTPException:
                LOG.info("Không đóng được bài %s", thread_id)

    async def delete_posts(self, run):
        """Bỏ trận: xoá mọi bài Forum của trận (cả các Tầng trước)."""
        run.multi_closed = True
        ids = set(getattr(run, "multi_posts", [])) | {run.multi_control_id, run.multi_highlight_id}
        current = run.multi_control_id   # xoá bài đang gõ lệnh sau cùng
        for thread_id in sorted((i for i in ids if i), key=lambda i: i == current):
            thread = await self._get_thread(thread_id)
            if thread is None:
                continue
            try:
                await thread.delete()
            except discord.NotFound:
                pass
            except discord.HTTPException:
                LOG.warning("Không xoá được bài %s (bot cần quyền Quản Lý Chủ Đề)", thread_id)

    async def floor_hook(self, destination, channel_id: int, run):
        """send_floor_room_lobby() gọi: sang Tầng mới vẫn dùng đúng 2 bài cũ, chỉ chen 1 vạch ngăn."""
        if getattr(run, "multi_post_floor", None) == run.floor:
            return destination, channel_id
        run.multi_post_floor = run.floor
        for thread_id in (run.multi_control_id, run.multi_highlight_id):
            thread = await self._get_thread(thread_id)
            if thread is not None:
                try:
                    await thread.send(f"## 🏰 Tầng {run.floor}")
                except discord.HTTPException:
                    LOG.info("Không gửi được vạch Tầng vào bài %s", thread_id)
        return destination, channel_id

    # =================================================================
    # Trình chiếu kết quả
    # =================================================================
    def collect(self, run, extra_lists, outcome):
        """Gom cảnh của 1 vòng Ô vào bộ đệm của Turn, chia theo ID."""
        buf = getattr(run, "_multi_buf", None)
        if buf is None:
            buf = run._multi_buf = {"units": {}, "enemy": [], "extra": [], "preamble": [], "other_dmg": 0,
                                    "staggered": set()}
        names = {p["name"]: uid for uid, p in run.players.items()}
        # Đánh Boss: ghi lại ngay, vì dọn sạch Tầng thì run.enemies đã là quái Tầng mới.
        if outcome.get("boss_floor_cleared") or (
                not outcome.get("cleared") and any(e.get("is_boss_id") for e in run.enemies.values())):
            buf["boss"] = True

        def unit(uid):
            return buf["units"].setdefault(uid, {"items": [], "dmg": 0})

        # Trong 1 vòng Ô: cảnh tung xu / Clash trước, rồi mới tới embed hành động (như Dungeon thường).
        poses = {g.get("actor_name"): g.get("image_url") for g in outcome.get("action_log_groups", [])}
        for scene in outcome.get("clash_scenes", []):
            scene = {**scene, "all_coins": True, "pose_images": poses}
            uid = names.get(scene.get("actor_a_name"), names.get(scene.get("actor_b_name")))
            if uid is not None:
                unit(uid)["items"].append(("scene", scene))
            for name, _pct in scene.get("stagger", []) or []:
                buf["staggered"].add(name)
        for group in outcome.get("action_log_groups", []):
            uid = names.get(group.get("actor_name"))
            if uid is None:
                buf["enemy"].append(group)
            else:
                unit(uid)["items"].append(("group", group))
        for name, damage in outcome.get("segment_damage", {}).items():
            if name in names:
                unit(names[name])["dmg"] += damage
            else:
                buf["other_dmg"] += damage
        for group in extra_lists[2:]:   # 0 = cảnh Clash, 1 = log hành động (đã tự dựng theo ID ở trên)
            for embed in group:   # embed sự kiện (Araya, Karma, Shin...) về đúng bài của ID gây ra
                uid = self._owner_of_embed(embed, names)
                if uid is None:
                    buf["extra"].append(embed)
                else:
                    unit(uid)["items"].append(("embed", embed))
        return buf

    async def handle_result(self, combat, ctx, embed, extra_lists, outcome, game, view) -> None:
        buf = self.collect(game, extra_lists, outcome or {})
        outcome = outcome or {}
        final = outcome.get("is_final_slot_round", True) or outcome.get("cleared") or outcome.get("wiped")
        if not final:
            buf["preamble"].extend(outcome.get("preamble_logs") or [])
            return
        game._multi_buf = None
        was_interlude = getattr(game, "interlude", False)
        game.interlude = True   # khoá lệnh đánh trong lúc đang chiếu
        try:
            if buf["preamble"]:
                embed.description = ("\n".join(buf["preamble"]) + "\n" + (embed.description or "")).strip()
            await self.present(combat, ctx, embed, buf, outcome, game, view)
        except Exception:
            LOG.exception("Trình chiếu Turn lỗi")
            for part in split_embed(embed):
                await ctx.send(embed=part)
        finally:
            game.interlude = was_interlude

    @staticmethod
    def _owner_of_embed(embed, names: dict):
        """uid của ID được nhắc tới đầu tiên trong embed; None = không của riêng ai (vd. Boss chuyển Phase)."""
        text = "\n".join([embed.title or "", embed.description or "", embed.footer.text or "", embed.author.name or ""]
                         + [f"{f.name}\n{f.value}" for f in embed.fields])
        found = [(text.find(name), uid) for name, uid in names.items() if name in text]
        if not found:
            return None
        # "Trao Vũ Khí": người cho đứng trước, người dùng đòn đứng sau
        return (max if "Trao Vũ Khí" in text else min)(found, key=lambda x: x[0])[1]

    def plan(self, game, buf, outcome):
        """[(ID đánh ở bài tạm, ID highlight)]. Quái thường: 1 highlight là ID gây nhiều sát thương nhất,
        mọi ID còn lại đánh ở bài tạm. Đánh Boss: ID nào cũng là highlight."""
        order = [u for u in game.players if u in buf["units"]]
        if not order:
            return []
        if buf.get("boss"):   # nhiều đánh 1: không có bài tạm, đòn mạnh nhất vẫn chốt Turn
            return [([], u) for u in sorted(order, key=lambda u: buf["units"][u]["dmg"])]
        star = max(order, key=lambda u: buf["units"][u]["dmg"])
        return [([u for u in order if u != star], star)]

    async def present(self, combat, ctx, embed, buf, outcome, game, view):
        forum = self.bot.get_channel(game.multi_forum_id)
        highlight = await self._get_thread(game.multi_highlight_id)
        if highlight is None:
            highlight = ctx
        title = (embed.title or "").replace("Kết Quả Lượt", "").strip()
        if outcome.get("cleared"):
            title = "cuối Tầng"
            embed.title = "Kết Quả Lượt cuối Tầng"

        for flurry, star in self.plan(game, buf, outcome):
            for i in range(0, len(flurry), FLURRY_AT_ONCE):
                await self._flurry(combat, forum, game, buf, flurry[i:i + FLURRY_AT_ONCE], title)
            await self._highlight(combat, highlight, game, buf, star)

        parts = split_embed(embed)
        first = await highlight.send(embed=parts[0])
        for part in parts[1:]:
            await highlight.send(embed=part)
        enemy_embeds = self._log_embeds(buf["enemy"])
        for extra in enemy_embeds + buf["extra"]:
            await self._send_item(combat, highlight, extra)
            await asyncio.sleep(0.5)

        total = sum(u["dmg"] for u in buf["units"].values()) + buf["other_dmg"]
        ranking = sorted(buf["units"].items(), key=lambda kv: -kv[1]["dmg"])
        lines = [f"**{game.players[u]['name']}**: {d['dmg']}" for u, d in ranking if u in game.players]
        if buf["other_dmg"]:
            lines.append(f"Phản đòn / hiệu ứng khác: {buf['other_dmg']}")
        summary = discord.Embed(title=f"📊 Lượt {title} — tổng {total} sát thương",
                                description="\n".join(lines)[:4000] or "Không gây sát thương.", color=0xF1C40F)
        pinned = await highlight.send(embed=summary)
        try:
            if game.multi_result_message:
                old = highlight.get_partial_message(game.multi_result_message)
                await old.unpin()
            await pinned.pin()
            game.multi_result_message = pinned.id
        except (discord.HTTPException, AttributeError):
            pass

        short = discord.Embed(title=f"Lượt {title} xong — {total} sát thương",
                              description=f"[Xem kết quả]({getattr(first, 'jump_url', '')})", color=0xF1C40F)
        alive = [f"Q{eid} **{e['name']}** {e['hp']}/{e['max_hp']}" for eid, e in game.enemies.items() if e["hp"] > 0]
        if alive and not outcome.get("cleared"):
            short.add_field(name="👹 Quái còn lại", value="\n".join(alive)[:1024], inline=False)
        for field in embed.fields:
            if field.name.startswith("✅") or field.name.startswith("❌"):
                short.add_field(name=field.name, value=field.value, inline=False)
        kwargs = {"view": view} if view is not None else {}
        await ctx.send(embed=short, **kwargs)
        if not outcome.get("cleared") and not outcome.get("wiped"):
            game.multi_active = None
            await ctx.send(embed=self.roster_embed(game))
        if getattr(game, "event_tag", None) == "day_gieng":
            try:
                from core import day_gieng_bossroom as BR
                await BR.post_boss_room_turn_update(self.bot, game, buf, outcome)
                await BR.maybe_trigger_midfight_poll(self.bot, ctx, game, outcome)
            except Exception:
                LOG.warning("Không cập nhật được Boss Room cho event day_gieng", exc_info=True)
        if outcome.get("wiped"):
            await self.close_posts(game, archive=False)

    def _log_embeds(self, groups):
        from cogs.combat import _build_action_log_embeds
        embeds = _build_action_log_embeds(groups)
        for e in embeds:
            if e.description and len(e.description) > 4000:
                e.description = e.description[:3990] + "…"
        return embeds

    def _scene_embeds(self, scene):
        from cogs.combat import _build_clash_round_embeds
        try:
            return _build_clash_round_embeds([scene])
        except Exception:
            LOG.exception("Dựng cảnh Clash lỗi")
            return []

    async def _send_item(self, combat, target, item):
        from cogs.combat import _QuoteEmbed
        try:
            if isinstance(item, _QuoteEmbed):
                await combat._play_ego_quote(target, item)
            else:
                await target.send(embed=item)
        except discord.HTTPException:
            LOG.exception("Gửi cảnh lỗi")

    def _unit_items(self, data) -> list:
        """Toàn bộ embed của 1 ID theo thứ tự: On Use, từng xu, Clash, hành động."""
        items = []
        for kind, obj in data["items"]:
            if kind == "embed":
                items.append(obj)
            else:
                items.extend(self._scene_embeds(obj) if kind == "scene" else self._log_embeds([obj]))
        return items

    async def _flurry(self, combat, forum, game, buf, uids, title):
        """Nhiều ID cùng lao vào: mỗi ID 1 bài tạm, ra đòn xen kẽ, tổng sát thương rồi xoá."""
        posts = []
        try:
            for uid in uids:
                data, name = buf["units"][uid], game.players[uid]["name"]
                items = self._unit_items(data)
                if forum is None or getattr(game, "multi_closed", False):
                    break
                try:
                    thread = await self._create_post(forum, f"⚔️ {name} · Lượt {title}",
                                                     content=f"**{name}** lao vào!")
                except discord.HTTPException:
                    LOG.exception("Không tạo được bài tạm cho %s", name)
                    continue
                game.multi_posts = getattr(game, "multi_posts", []) + [thread.id]
                posts.append((thread, uid, items))
            for step in range(max((len(items) for _, _, items in posts), default=0)):
                for thread, _, items in posts:
                    if step < len(items):
                        await self._send_item(combat, thread, items[step])
                await asyncio.sleep(FLURRY_PAUSE)
            for thread, uid, _ in posts:
                try:
                    await thread.send(f"💥 **{game.players[uid]['name']}** gây tổng **{buf['units'][uid]['dmg']}** sát thương.")
                except discord.HTTPException:
                    pass
            if posts:
                await asyncio.sleep(LINGER)
        finally:
            for thread, _, _ in posts:
                try:
                    await thread.delete()
                except discord.HTTPException:
                    try:
                        await thread.edit(archived=True, locked=True)
                    except discord.HTTPException:
                        LOG.warning("Không xoá được bài tạm %s", thread.id)

    async def _highlight(self, combat, target, game, buf, uid):
        data, name = buf["units"][uid], game.players[uid]["name"]
        try:   # chỉ 1 dòng chữ: ảnh trong bài phải là đúng ảnh của cảnh đánh, như khi đi Solo
            await target.send(f"## ✨ HIGHLIGHT — {name}")
        except discord.HTTPException:
            LOG.exception("Gửi tiêu đề highlight lỗi")
        items = self._unit_items(data)
        for item in items:
            await asyncio.sleep(HIGHLIGHT_PAUSE)
            await self._send_item(combat, target, item)
        try:
            await target.send(f"💥 **{name}** gây tổng **{data['dmg']}** sát thương.")
        except discord.HTTPException:
            LOG.exception("Gửi tổng sát thương lỗi")


async def setup(bot):
    await bot.add_cog(DungeonMultiCog(bot))
