"""cogs/lcorp.py

Cog Discord wiring core/lcorp.py + core/lcorp_ranks.py — toàn bộ lệnh `/lcorp_*`, cộng
2 mảng MỚI theo đúng yêu cầu "breach lan tỏa ra kênh thật khi và chỉ khi L Corp không
khống chế được":

    1. 🧵 THREAD PHÒNG QUẢN THÚC — mỗi hồ sơ Dị Thường có ĐÚNG 1 Thread riêng (tạo dưới
       config.LCORP_CONTAINMENT_PARENT_CHANNEL_ID), toàn bộ UI chiết xuất/thông tin
       (`/lcorp_info`) đăng NGAY TRONG Thread đó — xem ensure_containment_thread().
    2. 🌫️ 3 TẦNG LEO THANG BREACH (xem khối hằng số ở đầu core/lcorp.py) — task nền
       `breach_escalation_loop` (mirror ĐÚNG cogs/apocalypse.py::spawn_watch_loop) quét
       định kỳ, gọi core.lcorp.escalate_breach() cho từng Dị Thường đang Breach:
           Tầng 1 (giam trong Thread) -> Tầng 2 (tràn kênh CHÍNH tổ chức, ai cũng thấy)
           -> Tầng 3 (lan tiếp sang các kênh KHÁC trong pool Admin tự đăng ký).
       Đẩy lùi lại bằng `/lcorp_engage` (roll phản công tại chỗ, dập ĐÚNG 1 kênh) hoặc
       `/lcorp_recapture` (đóng hồ sơ hẳn, chỉ dùng được khi không còn kênh phụ nào).

Mọi thao tác động tới 1 Dị Thường cụ thể (xem, giao việc, thu hoạch, đàn áp, tái quản
thúc) đều đi qua `_require_clearance()` — chặn theo Cấp Bậc Nhân Viên
(core/lcorp_ranks.py) TRƯỚC KHI chạm vào core/lcorp.py, đúng yêu cầu "chỉ role phân cấp
đúng bậc mới dùng được lệnh/xem được thông tin Dị Thường".
"""
import random
import re

import discord
from discord.ext import commands, tasks
from discord import app_commands

import config
from core.storage import save_state
from core.corrosion_tiers import tier_display, containment_display
from core import lcorp_ranks as ranks
from core import lcorp as lcorp_core

BREACH_LOOP_INTERVAL_SECONDS = 180  # 3 phút/lần quét — đủ nhanh để leo thang có cảm giác
                                     # "thật", đủ chậm để không spam kênh liên tục.


def _parse_channel_mentions(ctx: commands.Context, text: str) -> list[discord.abc.GuildChannel]:
    """Y hệt cogs/apocalypse.py::_parse_channel_mentions() — bóc tag `#kênh` để add/remove
    NHIỀU kênh trong 1 lệnh, tránh giới hạn dropdown channel-picker của Discord client."""
    seen_ids: set[int] = set()
    result: list[discord.abc.GuildChannel] = []
    for cid_str in re.findall(r"<#(\d+)>", text):
        cid = int(cid_str)
        if cid in seen_ids:
            continue
        seen_ids.add(cid)
        channel = ctx.guild.get_channel(cid) if ctx.guild else None
        if isinstance(channel, discord.TextChannel):
            result.append(channel)
    return result


class LCorpCog(commands.Cog):
    """Cog chứa toàn bộ lệnh /lcorp_* + task nền leo thang Breach ra kênh thật."""

    def __init__(self, bot):
        self.bot = bot
        if not hasattr(bot, "lcorp_spread_channels"):
            bot.lcorp_spread_channels = {}  # {guild_id: [channel_id, ...]} — pool kênh
            # THẬT SỰ có thể bị Dị Thường lan vào ở Tầng 3, xem /lcorp_add_spread_channel.
        self.breach_escalation_loop.start()

    def cog_unload(self):
        self.breach_escalation_loop.cancel()

    # =================================================================
    # Cấp Bậc — helper dùng chung cho MỌI lệnh động tới 1 Dị Thường cụ thể
    # =================================================================
    async def _require_clearance(self, ctx: commands.Context, ab, extra_msg: str = "") -> bool:
        """True nếu `ctx.author` đủ Cấp xem/thao tác `ab` — tự gửi lỗi phù hợp (chưa
        cấu hình Cấp Bậc / chưa phải nhân viên / thiếu Cấp) và trả False nếu không đủ
        điều kiện, để lệnh gọi `return` ngay."""
        guild_id = ctx.guild.id if ctx.guild else None
        if not ranks.rank_configured(bot=self.bot, guild_id=guild_id):
            await ctx.send(
                "⚠️ Server chưa cấu hình Cấp Bậc Nhân Viên L Corp — dùng "
                "`/server_setup_roles` để bot tự tạo (hoặc `/server_role_set` nếu đã có "
                "role sẵn), hoặc báo Admin cấu hình `LCORP_RANK_*_ROLE_ID` trong `.env` "
                "làm fallback toàn cục trước khi dùng lệnh `/lcorp_*`."
            )
            return False
        if not ranks.is_lcorp_employee(ctx.author, bot=self.bot):
            await ctx.send("❌ Bạn KHÔNG phải nhân viên L Corp (chưa có role Cấp Bậc nào).")
            return False
        if not ranks.has_clearance(ctx.author, ab.containment, bot=self.bot):
            required = ranks.min_rank_for_containment(ab.containment)
            await ctx.send(
                f"❌ Cấp hiện tại của bạn ({ranks.display_name(ranks.member_rank(ctx.author, bot=self.bot))}) "
                f"KHÔNG đủ để {extra_msg or 'thao tác hồ sơ này'} — cần tối thiểu "
                f"**{ranks.RANK_DISPLAY_NAMES.get(required, required)}**."
            )
            return False
        return True

    def _rank_gap(self, member, ab) -> int:
        """(Cấp hiện có của `member`) - (Cấp tối thiểu yêu cầu cho Nhãn Quản Thúc của
        `ab`) — dùng cho các roll đàn áp/phản công (suppress/engage) ở core/lcorp.py.
        Tra role RIÊNG theo server của `member` trước (bot=self.bot), fallback `.env`."""
        required = ranks.min_rank_for_containment(ab.containment)
        return ranks.rank_level(ranks.member_rank(member, bot=self.bot)) - ranks.rank_level(required)

    async def _get_abnormality_or_warn(self, ctx: commands.Context, abnormality_id: int):
        ab = lcorp_core.get_abnormality(self.bot, abnormality_id)
        if ab is None:
            await ctx.send(f"❌ Không tìm thấy hồ sơ Dị Thường `#{abnormality_id}` trong sổ L Corp.")
        return ab

    # =================================================================
    # 🧵 Thread Phòng Quản Thúc — 1 hồ sơ = 1 Thread riêng dưới
    # config.LCORP_CONTAINMENT_PARENT_CHANNEL_ID.
    # =================================================================
    async def ensure_containment_thread(self, ab) -> discord.Thread | None:
        """Trả về Thread Phòng Quản Thúc của `ab`, TỰ TẠO nếu chưa có (và
        config.LCORP_CONTAINMENT_PARENT_CHANNEL_ID đã được cấu hình). Trả None nếu chưa
        cấu hình kênh cha, hoặc Thread cũ đã bị xoá VÀ không tạo lại được (thiếu quyền,
        kênh cha không tồn tại...) — KHÔNG làm crash lệnh gọi, chỉ báo thiếu Thread."""
        if ab.containment_thread_id:
            existing = self.bot.get_channel(ab.containment_thread_id)
            if existing is None:
                try:
                    existing = await self.bot.fetch_channel(ab.containment_thread_id)
                except discord.HTTPException:
                    existing = None
            if isinstance(existing, discord.Thread):
                return existing
            # Thread cũ không còn -> rơi xuống tạo mới bên dưới.

        if not config.LCORP_CONTAINMENT_PARENT_CHANNEL_ID:
            return None
        parent = self.bot.get_channel(config.LCORP_CONTAINMENT_PARENT_CHANNEL_ID)
        if not isinstance(parent, discord.TextChannel):
            return None

        tier_str = tier_display(ab.tier)
        try:
            thread = await parent.create_thread(
                name=f"🔒 #{ab.abnormality_id} {ab.display_name} (Cấp {tier_str})"[:100],
                type=discord.ChannelType.private_thread,
                reason="L Corp — tạo Phòng Quản Thúc riêng cho hồ sơ Dị Thường mới bắt giữ.",
            )
        except discord.HTTPException:
            return None

        lcorp_core.set_containment_thread(self.bot, ab.abnormality_id, thread.id)
        try:
            await thread.send(embed=self._build_info_embed(ab))
        except discord.HTTPException:
            pass
        try:
            save_state(self.bot)
        except Exception:
            pass
        return thread

    async def _restore_thread_name(self, ab) -> None:
        """Đổi Thread về tên bình thường (bỏ tiền tố cảnh báo) sau khi recapture."""
        if not ab.containment_thread_id:
            return
        thread = self.bot.get_channel(ab.containment_thread_id)
        if isinstance(thread, discord.Thread):
            tier_str = tier_display(ab.tier)
            try:
                await thread.edit(
                    name=f"🔒 #{ab.abnormality_id} {ab.display_name} (Cấp {tier_str})"[:100],
                    archived=False, locked=False,
                )
            except discord.HTTPException:
                pass

    # =================================================================
    # Hiển thị — embed dùng chung cho /lcorp_info VÀ Thread khởi tạo
    # =================================================================
    def _build_info_embed(self, ab) -> discord.Embed:
        tier_str = tier_display(ab.tier)
        containment_str = containment_display(ab.containment)
        color = config.COLOR_LCORP_BREACH if ab.breached else config.COLOR_LCORP
        embed = discord.Embed(
            title=f"🗂️ Hồ Sơ #{ab.abnormality_id} — {ab.display_name}",
            description=(
                f"**Cấp:** {tier_str}　**Nhãn Quản Thúc:** {containment_str}\n"
                f"**Bắt giữ lúc:** {ab.captured_at[:16].replace('T', ' ')} UTC"
            ),
            color=color,
        )
        embed.add_field(name="🛡️ Ổn Định", value=lcorp_core.stability_bar(ab), inline=False)
        embed.add_field(
            name="⚗️ Enkephalin",
            value=(
                f"Chờ thu: **{lcorp_core.preview_pending_enke(ab)}**\n"
                f"PE-Box: **{ab.pe_box}/{lcorp_core.pe_box_threshold(ab.tier)}**\n"
                f"Đã sinh trọn đời: {ab.total_enke_generated}"
            ),
        )
        embed.add_field(name="👷 Nhân Sự", value=lcorp_core.worker_roster_text(ab), inline=False)
        if ab.source_user_id is not None:
            if ab.captive_locked:
                captive_value = (
                    f"🔒 Đang bị giam — Ý Chí Phản Kháng: {lcorp_core.captive_resolve_bar(ab)}\n"
                    f"*(Nạn nhân <@{ab.source_user_id}> chỉ chat được trong Thread này, dùng "
                    f"`/lcorp_break_free` tại đây để tự vùng vẫy thoát.)*"
                )
            else:
                captive_value = f"🔓 Đã thoát ngục — <@{ab.source_user_id}> chat lại bình thường."
            embed.add_field(name="🧍 Nạn Nhân Thật", value=captive_value, inline=False)
        if ab.breach_count:
            embed.set_footer(text=f"Từng Vượt Ngục {ab.breach_count} lần.")
        return embed

    # =================================================================
    # Lệnh — xem
    # =================================================================
    @commands.hybrid_command(name="lcorp_rank", description="Xem Cấp Bậc Nhân Viên L Corp hiện tại của bạn.")
    async def lcorp_rank(self, ctx: commands.Context):
        rank = ranks.member_rank(ctx.author, bot=self.bot)
        await ctx.send(f"🎫 Cấp Bậc hiện tại: {ranks.display_name(rank)}")

    @commands.hybrid_command(name="lcorp_list", description="Danh sách Dị Thường đang được L Corp quản thúc.")
    async def lcorp_list(self, ctx: commands.Context):
        if not ranks.is_lcorp_employee(ctx.author, bot=self.bot):
            await ctx.send("❌ Bạn KHÔNG phải nhân viên L Corp (chưa có role Cấp Bậc nào).")
            return
        items = lcorp_core.list_abnormalities(self.bot)
        if not items:
            await ctx.send("📭 Sổ L Corp hiện chưa quản thúc Dị Thường nào.")
            return
        lines = [
            lcorp_core.abnormality_summary_line(
                ab, viewer_has_clearance=ranks.has_clearance(ctx.author, ab.containment, bot=self.bot)
            )
            for ab in items
        ]
        embed = discord.Embed(title="🗂️ Sổ Quản Thúc L Corp", description="\n".join(lines), color=config.COLOR_LCORP)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="lcorp_info", description="Xem chi tiết 1 hồ sơ Dị Thường (mở lại/tạo Thread Phòng Quản Thúc nếu cần).")
    @app_commands.describe(abnormality_id="Số ID hồ sơ (xem qua /lcorp_list)")
    async def lcorp_info(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        if not await self._require_clearance(ctx, ab, "xem hồ sơ này"):
            return
        await ctx.send(embed=self._build_info_embed(ab))
        thread = await self.ensure_containment_thread(ab)
        if thread is not None and thread.id != getattr(ctx.channel, "id", None):
            await ctx.send(f"🧵 Phòng Quản Thúc riêng của hồ sơ này: {thread.mention}")

    # =================================================================
    # Lệnh — nhân sự / thu hoạch / đàn áp
    # =================================================================
    @commands.hybrid_command(name="lcorp_assign", description="Nhận việc quản thúc 1 Dị Thường vào 1 trong 4 nhóm Công Việc.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ", work_type="instinct / insight / attachment / repression")
    @app_commands.choices(work_type=[app_commands.Choice(name=n, value=k) for k, n in lcorp_core.WORK_DISPLAY_NAMES.items()])
    async def lcorp_assign(self, ctx: commands.Context, abnormality_id: int, work_type: str):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        if not await self._require_clearance(ctx, ab, "nhận việc quản thúc hồ sơ này"):
            return
        ok, reason, _ = lcorp_core.assign_worker(self.bot, abnormality_id, work_type, ctx.author.id)
        if not ok:
            await ctx.send(f"❌ {reason}")
            return
        save_state(self.bot)
        await ctx.send(f"✅ Đã nhận việc **{lcorp_core.WORK_DISPLAY_NAMES[work_type]}** cho hồ sơ #{abnormality_id}.")

    @commands.hybrid_command(name="lcorp_unassign", description="Rút khỏi công việc quản thúc 1 Dị Thường.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ")
    async def lcorp_unassign(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        removed, just_breached = lcorp_core.unassign_worker(self.bot, abnormality_id, ctx.author.id)
        if not removed:
            await ctx.send("⚠️ Bạn hiện không đứng tên nhóm Công Việc nào của hồ sơ này.")
            return
        save_state(self.bot)
        await ctx.send(f"✅ Đã rút khỏi hồ sơ #{abnormality_id}.")
        if just_breached:
            await self._handle_just_breached(ab)

    @commands.hybrid_command(name="lcorp_collect", description="Thu hoạch Enkephalin đang chờ của 1 Dị Thường bạn đang quản thúc.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ")
    async def lcorp_collect(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        result = lcorp_core.collect_enkephalin(self.bot, abnormality_id, ctx.author.id)
        if result is None:
            await ctx.send("❌ Bạn không phải nhân viên đang được gán của hồ sơ này.")
            return
        save_state(self.bot)
        if result["breached"]:
            await ctx.send(f"🚨 Hồ sơ #{abnormality_id} đang Vượt Ngục — không thu hoạch được lúc này.")
            return
        lines = [f"⚗️ Thu được **{result['gained']}** EnkE.",
                 f"📦 PE-Box: {result['pe_box']}/{result['pe_box_threshold']}"]
        if result["forge_count"]:
            lines.append(f"✨ Đã tự ĐÚC {result['forge_count']} lần -> nhận {result['forge_reward']} Lunacy.")
        await ctx.send("\n".join(lines))

    @commands.hybrid_command(name="lcorp_suppress", description="[Nhân viên đang gán] Chủ động roll đàn áp để hồi Ổn Định sớm.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ")
    async def lcorp_suppress(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        gap = self._rank_gap(ctx.author, ab)
        result = lcorp_core.suppress_containment(self.bot, abnormality_id, ctx.author.id, gap)
        if result is None:
            await ctx.send("❌ Bạn không phải nhân viên đang được gán của hồ sơ này (hoặc hồ sơ đang Breach — dùng `/lcorp_recapture`).")
            return
        save_state(self.bot)
        if result["just_breached"]:
            msg = f"💥 Đàn áp thất bại nặng — hồ sơ #{abnormality_id} vừa VƯỢT NGỤC!"
            if result.get("panic"):
                p = result["panic"]
                msg += f"\n{p['name']} *(Cấp {p['level']})* — {p['flavor']}"
            await ctx.send(msg)
            await self._handle_just_breached(ab)
            return
        verb = "✅ Thành công" if result["success"] else "❌ Thất bại"
        await ctx.send(f"{verb} — Ổn Định hồ sơ #{abnormality_id}: {lcorp_core.stability_bar(ab)}")

    # =================================================================
    # Lệnh — Breach: recapture (đóng hồ sơ) & engage (dập từng kênh)
    # =================================================================
    @commands.hybrid_command(name="lcorp_recapture", description="Tái quản thúc 1 Dị Thường đang Breach — CHỈ dùng được khi đã dập sạch mọi kênh phụ.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ")
    async def lcorp_recapture(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        if not ab.breached:
            await ctx.send("⚠️ Hồ sơ này hiện KHÔNG Breach.")
            return
        if not await self._require_clearance(ctx, ab, "tái quản thúc hồ sơ này"):
            return
        if ab.breach_stage >= lcorp_core.BREACH_STAGE_SPREAD and ab.spread_channel_ids:
            mentions = ", ".join(f"<#{cid}>" for cid in ab.spread_channel_ids)
            await ctx.send(
                f"❌ Vẫn còn **{len(ab.spread_channel_ids)}** kênh phụ đang bị lan ({mentions}) — "
                f"dùng `/lcorp_engage` để dập TỪNG kênh (kể cả kênh chính) trước khi tái quản thúc."
            )
            return
        if ab.breach_stage == lcorp_core.BREACH_STAGE_MAIN_CHANNEL:
            await ctx.send(
                "❌ Dị Thường vẫn đang tràn ở kênh CHÍNH tổ chức — dùng `/lcorp_engage` "
                "ngay tại đó để đẩy lùi về Phòng Quản Thúc trước khi tái quản thúc hẳn."
            )
            return

        # Đăng thông báo "đã khống chế" ở Thread TRƯỚC khi mất dữ liệu breach_stage.
        thread = self.bot.get_channel(ab.containment_thread_id) if ab.containment_thread_id else None
        lcorp_core.attempt_recapture(self.bot, abnormality_id, ctx.author.id)  # mutates `ab` in place
        save_state(self.bot)
        await ctx.send(f"✅ Đã tái quản thúc hồ sơ #{abnormality_id}. Ổn Định: {lcorp_core.stability_bar(ab)}")
        if isinstance(thread, discord.Thread):
            try:
                await thread.send("🔒 Đã tái quản thúc thành công — Phòng Quản Thúc trở lại bình thường.")
            except discord.HTTPException:
                pass
        await self._restore_thread_name(ab)

    @commands.hybrid_command(name="lcorp_engage", description="Phản công NGAY TẠI kênh này nếu đang bị Dị Thường tràn vào, để dập đúng kênh đó.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ")
    async def lcorp_engage(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        if not await self._require_clearance(ctx, ab, "phản công hồ sơ này"):
            return

        is_main = ctx.channel.id == config.LCORP_BREACH_ALERT_CHANNEL_ID

        # ⚔️ Dị Thường nguồn Đợt Tràn Ô Nhiễm (có id_key thật, xem
        # core/lcorp.py::engage_uses_real_battle()) -> dựng 1 trận Dungeon THẬT để
        # đánh, KHÔNG roll % tĩnh nữa — xem _engage_with_real_battle() bên dưới. Dị
        # Thường nguồn "id tràn" người chơi thật vẫn giữ NGUYÊN đường roll % cũ.
        if lcorp_core.engage_uses_real_battle(ab):
            await self._engage_with_real_battle(ctx, ab, is_main)
            return

        gap = self._rank_gap(ctx.author, ab)
        result = lcorp_core.attempt_engage(self.bot, abnormality_id, gap, ctx.channel.id, is_main)
        if result is None:
            await ctx.send("⚠️ Dị Thường này không (còn) tràn vào kênh này — không có gì để phản công tại đây.")
            return
        save_state(self.bot)

        if not result["success"]:
            await ctx.send(f"❌ Phản công thất bại — {ab.display_name} vẫn đang hoành hành ở đây!")
            return
        if result["back_to_room"]:
            await ctx.send(
                f"✅ Đẩy lùi thành công! **{ab.display_name}** đã bị dồn ngược trở lại Phòng Quản "
                f"Thúc — dùng `/lcorp_recapture` để chính thức đóng hồ sơ Breach."
            )
            await self._restore_thread_name(ab)
        else:
            await ctx.send(f"✅ Đã dập sạch **{ab.display_name}** tại kênh này. Vẫn còn ảnh hưởng ở nơi khác.")

    async def _engage_with_real_battle(self, ctx: commands.Context, ab, is_main: bool) -> None:
        """Nhánh THẬT của `/lcorp_engage` cho Dị Thường nguồn Đợt Tràn — dựng 1
        DungeonRun y hệt core/apoc_idle.py::_auto_engage_random_victim() (
        build_dungeon_enemies() + DungeonRun), gắn `run.lcorp_engage_ctx` để
        core/lcorp_engage_link.py (hook sẵn trong
        core/dungeon_voice.py::TrackedActiveDungeons.__delitem__) TỰ áp kết quả lên
        Breach ngay khi trận kết thúc, dù thắng/thua/surrender qua nhánh nào —
        KHÔNG cần sửa gì thêm ở cogs/combat.py hay cogs/apocalypse.py."""
        valid_target = is_main or (ctx.channel.id in ab.spread_channel_ids)
        if not ab.breached or ab.breach_stage < 2 or not valid_target:
            await ctx.send("⚠️ Dị Thường này không (còn) tràn vào kênh này — không có gì để phản công tại đây.")
            return

        if ctx.channel.id in self.bot.active_dungeons:
            await ctx.send("⚠️ Kênh này đang có 1 trận khác diễn ra — đợi trận đó kết thúc rồi thử lại.")
            return

        equip_key = self.bot.player_equips.get(ctx.author.id)
        if equip_key is None:
            await ctx.send("❌ Bạn cần `/equip` 1 Id trước khi trực tiếp đối đầu Dị Thường này.")
            return

        from core.economy import is_hardcore_hp_locked
        if is_hardcore_hp_locked(self.bot, ctx.author.id):
            await ctx.send("❌ Sinh Mệnh Tuần của bạn đã cạn — không thể tham chiến lúc này.")
            return

        # Import trễ core.apoc_mobs/core.dungeon_battle/cogs.dungeon — mirror ĐÚNG cách
        # core/apoc_idle.py::_auto_engage_random_victim() đã làm, tránh phụ thuộc vòng
        # lúc main.py nạp cogs.lcorp TRƯỚC khi cogs.dungeon được load.
        from core.apoc_mobs import ChannelMob, build_dungeon_enemies
        from core.dungeon_battle import DungeonRun
        from cogs.dungeon import create_enemy_embeds, build_boss_target_view

        is_boss = lcorp_core.abnormality_is_boss(ab)
        mob = ChannelMob(ab.display_name, is_boss, ab.id_key)
        custom_enemies = build_dungeon_enemies([mob])

        party_info = [{"id": ctx.author.id, "name": ctx.author.display_name, "equip_key": equip_key}]
        run = DungeonRun(party_info, custom_enemies=custom_enemies)
        run.lcorp_engage_ctx = {
            "abnormality_id": ab.abnormality_id,
            "channel_id": ctx.channel.id,
            "is_main_channel": is_main,
        }

        self.bot.active_dungeons[ctx.channel.id] = run
        save_state(self.bot)

        embed_start = discord.Embed(
            title="⚔️ Trực Tiếp Đối Đầu!",
            description=(
                f"Bạn lao thẳng vào **{ab.display_name}** ngay tại đây — dùng `/attack`, "
                f"`/block`, `/evade`, `/skill`... như 1 trận Dungeon bình thường. Thắng sẽ "
                f"TỰ ĐỘNG đẩy lùi Breach ở đúng kênh này, thua/đầu hàng thì Dị Thường vẫn "
                f"tiếp tục hoành hành."
            ),
            color=0x8B0000,
        )
        try:
            enemy_embeds = create_enemy_embeds(run)
            all_embeds = [embed_start] + enemy_embeds
            target_view = build_boss_target_view(run)
            for i in range(0, len(all_embeds), 10):
                chunk = all_embeds[i:i + 10]
                is_last = i + 10 >= len(all_embeds)
                if is_last and target_view is not None:
                    await ctx.send(embeds=chunk, view=target_view)
                else:
                    await ctx.send(embeds=chunk)
        except discord.HTTPException as e:
            print(f"[lcorp_engage] Dựng trận thành công nhưng gửi embed thất bại: {e}")

    # =================================================================
    # 🌫️ Pool kênh phụ Tầng 3 — Admin đăng ký (mirror /apoc_add_channel)
    # =================================================================
    @commands.hybrid_command(name="lcorp_add_spread_channel", description="[ADMIN] Thêm 1 hoặc nhiều kênh vào pool CÓ THỂ bị Breach lan vào ở Tầng 3.")
    @app_commands.describe(channels="Tag (#kênh) nhiều kênh liền nhau, hoặc bỏ trống = kênh đang gõ lệnh")
    @commands.has_permissions(administrator=True)
    async def lcorp_add_spread_channel(self, ctx: commands.Context, *, channels: str = ""):
        targets = _parse_channel_mentions(ctx, channels) or [ctx.channel]
        pool = self.bot.lcorp_spread_channels.setdefault(ctx.guild.id, [])
        added, already = [], []
        for target in targets:
            if target.id in pool:
                already.append(target)
                continue
            pool.append(target.id)
            added.append(target)
        save_state(self.bot)
        lines = []
        if added:
            lines.append("✅ Đã thêm: " + ", ".join(t.mention for t in added))
        if already:
            lines.append("⚠️ Đã có sẵn (bỏ qua): " + ", ".join(t.mention for t in already))
        lines.append(f"📊 Pool hiện có **{len(pool)}** kênh.")
        await ctx.send("\n".join(lines))

    @commands.hybrid_command(name="lcorp_remove_spread_channel", description="[ADMIN] Gỡ 1 hoặc nhiều kênh khỏi pool Breach Tầng 3.")
    @app_commands.describe(channels="Tag (#kênh) nhiều kênh liền nhau, hoặc bỏ trống = kênh đang gõ lệnh")
    @commands.has_permissions(administrator=True)
    async def lcorp_remove_spread_channel(self, ctx: commands.Context, *, channels: str = ""):
        targets = _parse_channel_mentions(ctx, channels) or [ctx.channel]
        pool = self.bot.lcorp_spread_channels.get(ctx.guild.id, [])
        removed = [t for t in targets if t.id in pool]
        for t in removed:
            pool.remove(t.id)
        save_state(self.bot)
        await ctx.send("✅ Đã gỡ: " + (", ".join(t.mention for t in removed) if removed else "_(không có gì trùng)_"))

    @commands.hybrid_command(name="lcorp_admin_breach", description="[ADMIN] Ép 1 hồ sơ Breach ngay lập tức, dùng để test leo thang.")
    @app_commands.describe(abnormality_id="Số ID hồ sơ")
    @commands.has_permissions(administrator=True)
    async def lcorp_admin_breach(self, ctx: commands.Context, abnormality_id: int):
        ab = await self._get_abnormality_or_warn(ctx, abnormality_id)
        if ab is None:
            return
        if ab.breached:
            await ctx.send("⚠️ Hồ sơ này đã đang Breach từ trước.")
            return
        ab.stability = 0.0
        lcorp_core._mark_breached(ab)  # test-only, cố ý dùng thẳng hàm nội bộ
        save_state(self.bot)
        await ctx.send(f"🚨 Đã ép hồ sơ #{abnormality_id} Vượt Ngục (Tầng 1 — trong Thread).")
        await self._handle_just_breached(ab)

    # =================================================================
    # Xử lý lúc VỪA Breach (Tầng 1) — tạo/mở Thread, hoặc bỏ qua thẳng lên Tầng 2 nếu
    # server chưa cấu hình kênh cha Thread.
    # =================================================================
    async def _handle_just_breached(self, ab) -> None:
        if not config.LCORP_CONTAINMENT_PARENT_CHANNEL_ID:
            # Không có "phòng" nào để giam -> coi như phá ngay ra kênh chính, KHÔNG chờ
            # escalate_breach() tự leo thang Tầng 1->2 (đúng ghi chú ở config.py).
            ab.breach_stage = lcorp_core.BREACH_STAGE_MAIN_CHANNEL
            main_channel = self.bot.get_channel(config.LCORP_BREACH_ALERT_CHANNEL_ID) if config.LCORP_BREACH_ALERT_CHANNEL_ID else None
            await self._announce_main_channel_breach(ab, main_channel)
            return

        thread = await self.ensure_containment_thread(ab)
        if thread is not None:
            try:
                await thread.send(
                    f"🚨 **VƯỢT NGỤC!** {ab.display_name} vừa thoát khỏi tầm kiểm soát trong chính "
                    f"Phòng Quản Thúc này. Nhân viên đủ Cấp dùng `/lcorp_recapture #{ab.abnormality_id}` "
                    f"NGAY tại đây trước khi nó phá cửa ra ngoài."
                )
            except discord.HTTPException:
                pass
        # Cảnh báo nhẹ ở kênh chính (không phải Breach thật, chỉ tin nhắn — Tầng vẫn là 1).
        main_channel = self.bot.get_channel(config.LCORP_BREACH_ALERT_CHANNEL_ID) if config.LCORP_BREACH_ALERT_CHANNEL_ID else None
        if main_channel is not None:
            ping = f"<@&{config.LCORP_BREACH_ALERT_ROLE_ID}> " if config.LCORP_BREACH_ALERT_ROLE_ID else ""
            thread_ref = thread.mention if thread is not None else "_(chưa có Thread)_"
            try:
                await main_channel.send(
                    f"{ping}⚠️ Hồ sơ #{ab.abnormality_id} **{ab.display_name}** vừa Vượt Ngục, "
                    f"hiện còn giam trong {thread_ref}."
                )
            except discord.HTTPException:
                pass

    async def _announce_main_channel_breach(self, ab, main_channel) -> None:
        if main_channel is None:
            return
        ping = f"<@&{config.LCORP_BREACH_ALERT_ROLE_ID}> " if config.LCORP_BREACH_ALERT_ROLE_ID else ""
        embed = discord.Embed(
            title="🔴 DỊ THƯỜNG ĐÃ TRÀN RA KHỎI PHÒNG QUẢN THÚC!",
            description=(
                f"**{ab.display_name}** (`#{ab.abnormality_id}`, Cấp {tier_display(ab.tier)}) đang "
                f"hoành hành NGAY TẠI KÊNH NÀY. Nhân viên đủ Cấp dùng "
                f"`/lcorp_engage {ab.abnormality_id}` ngay tại đây để đẩy lùi, hoặc "
                f"`/lcorp_recapture {ab.abnormality_id}` nếu đã dập sạch."
            ),
            color=config.COLOR_LCORP_BREACH,
        )
        try:
            await main_channel.send(content=ping or None, embed=embed)
        except discord.HTTPException:
            pass

    async def _announce_spread(self, ab, channel) -> None:
        if channel is None:
            return
        embed = discord.Embed(
            title="☠️ ĐÃ LAN TỚI KÊNH NÀY",
            description=(
                f"**{ab.display_name}** (`#{ab.abnormality_id}`) vừa vỡ khỏi kênh chính tổ chức, "
                f"lan cả sang đây. Dùng `/lcorp_engage {ab.abnormality_id}` ngay tại kênh này để dập."
            ),
            color=config.COLOR_LCORP_BREACH,
        )
        try:
            await channel.send(embed=embed)
        except discord.HTTPException:
            pass

    # =================================================================
    # 🌫️ TASK NỀN — leo thang Breach định kỳ (mirror apocalypse.py::spawn_watch_loop)
    # =================================================================
    @tasks.loop(seconds=BREACH_LOOP_INTERVAL_SECONDS)
    async def breach_escalation_loop(self):
        # 🩹 Self-healing: hồ sơ NÀO chưa có Thread Phòng Quản Thúc (VD lúc bắt giữ,
        # cogs/combat.py gọi ensure_containment_thread() nhưng LCorpCog lúc đó CHƯA nạp
        # xong — get_cog() trả None) thì tự tạo bù ở đây, mỗi lượt quét — không cần đợi
        # ai gõ `/lcorp_info` mới có Thread. Chỉ áp dụng cho hồ sơ CHƯA Breach (hồ sơ
        # đang Breach đã tự lo Thread riêng qua _handle_just_breached()).
        for ab in list(lcorp_core.list_abnormalities(self.bot)):
            if not ab.breached and not ab.containment_thread_id:
                await self.ensure_containment_thread(ab)

        main_channel = (
            self.bot.get_channel(config.LCORP_BREACH_ALERT_CHANNEL_ID)
            if config.LCORP_BREACH_ALERT_CHANNEL_ID else None
        )
        guild_id = main_channel.guild.id if main_channel is not None else None
        changed = False

        for ab in list(lcorp_core.list_abnormalities(self.bot)):
            if not ab.breached:
                continue
            result = lcorp_core.escalate_breach(ab)
            if result is None:
                continue
            changed = True

            if result == "main_channel":
                await self._announce_main_channel_breach(ab, main_channel)
                continue

            # "spread_start" / "spread_new" -> chọn 1 kênh MỚI từ pool Admin đã đăng ký,
            # loại trừ kênh đã bị lan rồi + kênh chính. Pool rỗng/hết kênh mới -> im lặng
            # bỏ qua (Dị Thường coi như "kẹt" ở đúng số kênh đã lan được, KHÔNG báo lỗi).
            if guild_id is None:
                continue
            pool = self.bot.lcorp_spread_channels.get(guild_id, [])
            candidates = [
                cid for cid in pool
                if cid not in ab.spread_channel_ids and cid != config.LCORP_BREACH_ALERT_CHANNEL_ID
            ]
            if not candidates:
                continue
            chosen_id = random.choice(candidates)
            lcorp_core.add_spread_channel(ab, chosen_id)
            await self._announce_spread(ab, self.bot.get_channel(chosen_id))

        if changed:
            try:
                save_state(self.bot)
            except Exception:
                pass

    @breach_escalation_loop.before_loop
    async def _before_breach_loop(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(LCorpCog(bot))