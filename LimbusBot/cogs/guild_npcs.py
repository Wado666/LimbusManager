"""cogs/guild_npcs.py

NPC nhập vai (AI THẬT qua Gemini API, xem core/npc_ai.py) cho 5 khu vực Hội Mạo Hiểm
Giả + Chương Dạo Đầu tuyến tính "Kẻ Đứng Dưới Chân Tháp" (data/guild_npcs.py) trước khi
người chơi chính thức bước vào Tháp Zenith thật (cogs/babel_party.py).

CÁCH HOẠT ĐỘNG:
    1. [Admin] `/npc_bind <npc>` — gõ NGAY TRONG kênh/Thread muốn gắn (VD Thread "🍺
       Quán Rượu" của Hội) để gắn NPC đó vào đúng kênh này (RIÊNG THEO SERVER).
    2. Từ đó, AI NGƯỜI CHƠI gõ BẤT KỲ tin nhắn thường (không phải lệnh) nào trong kênh
       đã bind sẽ được NPC tương ứng trả lời — nhập vai bằng AI thật theo đúng cảm tính/
       thái độ của câu vừa gõ, KHÔNG phải random 1 dòng có sẵn (trừ khi API lỗi/chưa
       cấu hình key, lúc đó rơi về `fallback_lines`).
    3. Engine (core/npc_engine.py) tự theo dõi thiện cảm + BEATS cốt truyện của TỪNG
       người chơi (global, không theo server) — khi 1 beat được engine công nhận đã
       xong (AI phát đúng tag VÀ đủ điều kiện thật), bot tự thông báo + dẫn dắt sang
       bước kế tiếp, không cần lệnh thủ công nào từ người chơi.

Tách RIÊNG file, KHÔNG đụng cogs/guild_hall.py — nạp qua main.py::setup_hook() (đã
thêm "cogs.guild_npcs" vào danh sách), theo ĐÚNG quy ước cogs/guild_hall.py.
"""
import asyncio
import random

import discord
from discord import app_commands
from discord.ext import commands, tasks

from core import npc_ai
from core import npc_actions
from core import npc_engine as npce
from core import npc_permissions
from core import npc_player_context as npc_ctx
from core import guild_rank as grk
from core.storage import save_state
from data.guild_npcs import EMOTIONS, EMOTION_KEYS, FINAL_FLAG, NPCS
from data.guild_ranks import rank_display

COLOR_ADMIN_INFO = 0x5865F2


def _npc_choices() -> list[app_commands.Choice[str]]:
    return [
        app_commands.Choice(name=f"{npc['name']} ({npc['place']})", value=key)
        for key, npc in NPCS.items()
    ]


class GuildNPCsCog(commands.Cog):
    """NPC nhập vai AI thật cho Hội Mạo Hiểm Giả + Chương Dạo Đầu Tháp Zenith."""

    def __init__(self, bot):
        self.bot = bot
        self.ambient_task.start()

    def cog_unload(self):
        self.ambient_task.cancel()

    # ---------------------------------------------------------------
    # Lõi tương tác — BẤT KỲ tin nhắn thường nào trong 1 kênh đã /npc_bind đều được
    # NPC tương ứng trả lời. KHÔNG xử lý tin nhắn bắt đầu bằng prefix lệnh (để !move,
    # !vitri... của cogs/guild_hall.py hoạt động bình thường trong CÙNG kênh này).
    # ---------------------------------------------------------------
    @commands.Cog.listener("on_message")
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return
        content = message.content.strip()
        if not content:
            return
        prefix = self.bot.command_prefix
        if isinstance(prefix, str) and content.startswith(prefix):
            return
        if content.startswith("/"):
            return

        npc_key = npce.npc_key_for_channel(self.bot, message.guild.id, message.channel.id)
        if npc_key is None:
            return
        npc = NPCS.get(npc_key)
        if npc is None:
            return

        # Câu chính xác là 1 lệnh XEM (VD "vị trí", "xem nhiễm ma lực") -> nhường cho
        # cogs/prompt_control.py chạy thẳng lệnh, NPC không trả lời (cũng không tốn cooldown/API).
        pc_cog = self.bot.get_cog("PromptControlCog")
        if pc_cog is not None and pc_cog.npc_channel_fast_command(message.author.id, content):
            return
        # Thread Sân Tập: câu là lệnh chiến đấu (tên skill / động từ hành động) -> prompt_control chạy, NPC im.
        if pc_cog is not None and pc_cog.takes_npc_channel_message(message):
            return

        remaining = npce.check_and_set_cooldown(self.bot, message.author.id)
        if remaining > 0:
            # Chống spam gọi API dồn dập — chỉ thả 1 reaction ⏳ thay vì gửi thêm tin
            # nhắn (tránh dội thêm rác vào kênh roleplay lúc người chơi gõ liên tiếp).
            try:
                await message.add_reaction("⏳")
            except discord.HTTPException:
                pass
            return

        user_id = message.author.id
        beat = npce.current_beat(self.bot, user_id)
        is_current_beat = beat is not None and beat["npc"] == npc_key
        secrets = npce.unlocked_secrets(self.bot, user_id, npc_key)
        # 🆕 Tự dọn câu "đã cấp/nộp nhiệm vụ" SAI SỰ THẬT còn sót trong history (do bug cũ):
        # nếu người chơi KHÔNG giữ nhiệm vụ nào mà lời NPC cũ nói như đã cấp -> ghi đè
        # thẳng trong state để AI khỏi đọc lại rồi tin ("không cần cấp lại thêm").
        try:
            if {"accept_quest", "submit_quest"} & set(npc_actions.permissions_for(npc_key)):
                from core import guild_quests as _gq
                if _gq.active_quest_info(self.bot, message.author.id) is None:
                    stored = npce.get_player_state(self.bot, message.author.id)["history"].get(npc_key, [])
                    for entry in stored:
                        if entry.get("role") == "npc" and not entry.get("verified") and npc_actions._QUEST_CLAIMS_DONE_RE.search(
                            npc_actions._normalize_vi(str(entry.get("content", "")))
                        ):
                            entry["content"] = "(NPC chưa cấp nhiệm vụ nào cho người chơi — hệ thống chưa ghi nhận gì.)"
        except Exception:
            pass
        history = npce.get_history(self.bot, user_id, npc_key)
        player_name = message.author.display_name
        activity = npce.current_activity(self.bot, npc_key)

        # 🆕 Hạng Mạo Hiểm Giả hiện tại (core/guild_rank.py) — để NPC (VD Mary Gold ở
        # Quầy Tiếp Tân) TỰ BIẾT hạng của người chơi thay vì phải hỏi lại mỗi lần, dù
        # data này đã có sẵn qua `!hmh_the` từ trước. None nếu người chơi chưa
        # `!hmh_dangky` — khi đó AI vẫn hỏi lại như cũ, đúng ý (thật sự chưa có hạng).
        player_rank_info = None
        rank = grk.get_rank(self.bot, user_id)
        if rank is not None:
            progress = grk.get_progress(self.bot, user_id) or {}
            player_rank_info = (
                f"{rank_display(rank)}, tổng {progress.get('total_quest_success', 0)} "
                "nhiệm vụ đã hoàn thành"
            )

        # 🆕 TOÀN BỘ data cá nhân lâu dài khác (tiền, kho đồ, trang bị, gacha, level,
        # đói/khát, thương tổn, thông thạo kỹ năng...) — xem core/npc_player_context.py
        # để biết chính xác field nào được gom + vì sao field nào KHÔNG được gom.
        player_data_dump = npc_ctx.build_player_data_dump(self.bot, user_id)

        # 🆕 BXH Tầng Zenith TOÀN HỘI (dữ liệu THẬT, quét bot.babel_progress của MỌI
        # user_id — KHÁC HẲN player_data_dump ở trên chỉ lọc theo 1 user_id) — SỬA BUG
        # (thread ảnh chụp "Mary Gold nhận vơ tầng 60 làm kỷ lục Hội, rồi tin sái cổ
        # khi bị bảo 'Fretia lên tầng 61'"): trước đây NPC không có cách nào biết thật
        # sự ai đang giữ kỷ lục, nên hoặc bịa hoặc (sau bản vá đầu) phải né tránh hoàn
        # toàn câu hỏi hợp lệ. Giờ truyền số liệu thật này vào để AI trả lời đúng thay
        # vì đoán. Xem docstring core/npc_player_context.py::build_babel_leaderboard_facts().
        # 🔧 SỬA BUG (thread "Groq HTTP 413 — Request too large, TPM Limit 8000"): 2
        # khối full-guild dưới đây (Babel + Hạng) CHỈ được build khi câu chat lượt này
        # thật sự nhắc tới chủ đề BXH/kỷ lục/hạng (xem docstring
        # core/npc_player_context.py::mentions_leaderboard_topic()) — trước bản vá này
        # cả 2 hàm bị gọi ở MỌI lượt chat, cộng dồn với player_data_dump (tới 6000 ký
        # tự) đẩy request vượt trần TPM 8000 của Groq, gây 413 hàng loạt trên cả 5 key.
        wants_leaderboard = npc_ctx.mentions_leaderboard_topic(content)

        babel_leaderboard = npc_ctx.build_babel_leaderboard_facts(self.bot) if wants_leaderboard else ""

        # 🆕 BXH Hạng Mạo Hiểm Giả TOÀN HỘI (dữ liệu THẬT, quét bot.guild_rank_state của
        # MỌI user_id đã /hmh_dangky) — Y HỆT lý do/cách dùng babel_leaderboard ngay
        # trên, chỉ khác chủ đề. Xem docstring core/npc_player_context.py::
        # build_rank_leaderboard_facts().
        rank_leaderboard = npc_ctx.build_rank_leaderboard_facts(self.bot) if wants_leaderboard else ""

        # 🆕 Trí nhớ DÀI HẠN đã có sẵn với ĐÚNG NPC này (core/npc_engine.py, persist
        # qua restart — KHÁC "history" ở trên là ngữ cảnh vài lượt gần nhất rồi rớt).
        memories = npce.get_memories(self.bot, user_id, npc_key)

        # 🆕 Bậc quan hệ HIỆN TẠI (affinity + số lượng memories, xem
        # core/npc_engine.py::relationship_tier()) — CHỈ ảnh hưởng văn phong AI chọn.
        tier = npce.relationship_tier(self.bot, user_id, npc_key)

        # 🆕 Nhận diện + THỰC THI THẬT "nộp/nhận nhiệm vụ" NGAY TẠI ĐÂY — TRƯỚC khi hỏi
        # AI, ĐỘC LẬP với việc AI có set field "action" hay không (xem docstring
        # core/npc_actions.py::detect_manual_quest_intent()). Đây là điểm mấu chốt sửa
        # bug "AI kể đã nộp/nhận nhưng hệ thống thật KHÔNG chạy": việc THAY ĐỔI STATE
        # giờ không còn phụ thuộc 1 model AI rẻ tiền có "chịu" đề xuất hay không nữa —
        # nếu tin nhắn khớp ý định rõ ràng, hệ thống tự bấm máy luôn, AI chỉ còn việc
        # tường thuật ĐÚNG kết quả đã xảy ra (ép qua system_fact bên dưới).
        manual_action = npc_actions.detect_manual_quest_intent(self.bot, user_id, npc_key, content)
        manual_outcome = None
        system_fact = None
        if manual_action is not None:
            manual_outcome = npc_actions.apply_npc_action(self.bot, user_id, npc_key, manual_action)
            system_fact = npc_actions.describe_system_fact(manual_action, manual_outcome)

        try:
            async with message.channel.typing():
                loop = asyncio.get_running_loop()
                result = await loop.run_in_executor(
                    None,
                    npc_ai.generate_npc_reply,
                    npc, beat, is_current_beat, secrets, player_name, history, content, activity,
                    player_rank_info, player_data_dump, memories, tier, npc_key, system_fact,
                    babel_leaderboard, rank_leaderboard,
                )
        except discord.HTTPException:
            result = None

        if result is None:
            result = self._fallback_result(npc)
            # 🆕 API AI lỗi/chưa cấu hình NHƯNG hệ thống ĐÃ THẬT SỰ nộp/nhận nhiệm vụ ở
            # trên rồi (manual_outcome không phải None) — TUYỆT ĐỐI không được để lời
            # fallback chung chung ("đang bận"...) làm người chơi tưởng chưa có gì xảy
            # ra, trong khi state ĐÃ đổi thật. Ghi đè thẳng message bằng system_fact (dữ
            # kiện thật), bỏ qua văn phong nhập vai cho lượt này — thà kém tự nhiên còn
            # hơn nói sai sự thật.
            if system_fact:
                result["message"] = system_fact

        # 🆕 Áp action NPC đề xuất NGAY ở đây (TRƯỚC khi lưu lời thoại vào history) để phát
        # hiện lời thoại LỆCH với kết quả thật — VD Torren nói "đã trừ 2000 Goll" trong khi
        # hệ thống từ chối (thiếu Goll/sai key) hoặc AI quên set "action". AI CHỈ đề xuất,
        # apply_npc_action() mới THẬT SỰ kiểm tra quyền hạn/cooldown/tham số rồi quyết
        # định có sửa state hay không. .get() an toàn vì _fallback_result() KHÔNG có "action".
        if manual_outcome is not None:
            # "nộp/nhận nhiệm vụ" đã được xử lý THẬT ở đầu hàm — DÙNG LẠI kết quả đó,
            # KHÔNG gọi apply_npc_action() lần 2.
            action_outcome = manual_outcome
        else:
            action_outcome = npc_actions.apply_npc_action(
                self.bot, user_id, npc_key, result.get("action")
            )
            if not action_outcome["ok"] and action_outcome["reason"] not in ("no_action", "invalid_shape"):
                # NPC VỪA THỬ đề xuất 1 hành động nhưng bị chặn — KHÔNG báo trong kênh
                # (tránh lộ cơ chế "phá" prompt), chỉ log console cho Admin theo dõi.
                print(
                    f"[guild_npcs] Action bị từ chối — user={user_id} npc={npc_key} "
                    f"type={action_outcome['action_type']} reason={action_outcome['reason']}"
                )

            # 🆕 Giao dịch mua/bán: lời thoại lệch kết quả thật -> gọi lại AI với sự thật
            # hệ thống (chỉ tốn thêm 1 lượt API khi PHÁT HIỆN lệch, ĐA SỐ lượt không tốn).
            trade_fact = (
                npc_actions.trade_mismatch_fact(npc_key, result, action_outcome)
                or npc_actions.quest_mismatch_fact(self.bot, user_id, npc_key, result, action_outcome)
            )
            if trade_fact:
                retry = None
                try:
                    async with message.channel.typing():
                        retry = await asyncio.get_running_loop().run_in_executor(
                            None,
                            npc_ai.generate_npc_reply,
                            npc, beat, is_current_beat, secrets, player_name, history, content, activity,
                            player_rank_info, player_data_dump, memories, tier, npc_key, trade_fact,
                            babel_leaderboard, rank_leaderboard,
                        )
                except discord.HTTPException:
                    retry = None
                if retry:
                    result["message"] = retry["message"]
                    result["emotion"] = retry.get("emotion", result.get("emotion"))
                else:
                    result["message"] = trade_fact  # API lỗi: thà kém tự nhiên còn hơn nói sai.

        npce.push_history(self.bot, user_id, npc_key, "user", content)
        npce.push_history(self.bot, user_id, npc_key, "npc", result["message"])
        # 🆕 Lượt vừa THẬT SỰ nhận/nộp/huỷ nhiệm vụ (action_outcome ok) -> đánh dấu lời NPC
        # là "verified" để bộ dọn history ở đầu hàm KHÔNG ghi đè nhầm ở lượt sau (lúc đó
        # người chơi đã không còn giữ nhiệm vụ nào nên câu đúng sự thật trông như "nói dối").
        try:
            if action_outcome.get("ok") and action_outcome.get("action_type") in npc_actions._QUEST_TYPES:
                npce.get_player_state(self.bot, user_id)["history"][npc_key][-1]["verified"] = True
        except Exception:
            pass
        npce.add_affinity(self.bot, user_id, npc_key, result["affinity_delta"])

        # 🆕 Trí nhớ DÀI HẠN — AI (qua core/npc_ai.py) tự quyết định lượt này có gì
        # đáng nhớ lâu dài không (None ở ĐA SỐ lượt). .get() an toàn vì
        # _fallback_result() (API lỗi/chưa cấu hình) KHÔNG có field này.
        new_memory = result.get("new_memory")
        if new_memory:
            npce.add_memory(self.bot, user_id, npc_key, new_memory)

        completed_beat = None
        if is_current_beat:
            npce.record_beat_turn(self.bot, user_id, beat["key"])
            if result.get("tag") == beat["tag"] and npce.try_complete_beat(self.bot, user_id, beat):
                completed_beat = beat

        # 🆕 Beat ĐỘNG (core/npc_engine.py::check_dynamic_beats()) — kiểm tra SAU khi
        # affinity/memories của lượt này đã cập nhật xong, ĐỘC LẬP với beat tuyến tính
        # ở trên (1 người có thể vừa xong 1 beat tuyến tính VỪA chốt 1 beat động ở
        # đúng cùng 1 lượt). AI KHÔNG hề tham gia quyết định — chỉ Admin (định nghĩa) +
        # engine (khớp điều kiện) mới chốt.
        completed_dynamic_beats = npce.check_dynamic_beats(self.bot, user_id, npc_key)

        try:
            save_state(self.bot)
        except Exception:
            pass

        embed = self._build_npc_embed(npc_key, npc, result)
        try:
            await message.reply(embed=embed, mention_author=False)
        except discord.HTTPException:
            try:
                await message.channel.send(embed=embed)
            except discord.HTTPException:
                pass

        if completed_beat is not None:
            await self._announce_beat_complete(message.channel, completed_beat)

        for dyn_beat in completed_dynamic_beats:
            if dyn_beat.get("announce"):
                try:
                    await message.channel.send(dyn_beat["announce"])
                except discord.HTTPException:
                    pass

        # 🆕 Thông báo NGẮN khi 1 action THẬT SỰ được thực thi (ok=True) — CHỈ báo khi
        # thành công, đúng tinh thần KHÔNG lộ cơ chế lúc bị từ chối (xem log console ở
        # trên thay vì báo trong kênh).
        if action_outcome["ok"] and action_outcome.get("detail"):
            try:
                await message.channel.send(f"🧾 *{npc['name']}: {action_outcome['detail']}.*")
            except discord.HTTPException:
                pass

    def _fallback_result(self, npc: dict) -> dict:
        """API AI chưa cấu hình / lỗi mạng / lỗi parse — rơi về 1 dòng có sẵn trong
        data/guild_npcs.py thay vì im lặng hoặc crash."""
        lines = npc.get("fallback_lines", {}).get("neutral") or ["*im lặng một lúc, có vẻ đang bận.*"]
        return {
            "message": random.choice(lines),
            "emotion": "neutral",
            "affinity_delta": 0,
            "tag": None,
        }

    def _build_npc_embed(self, npc_key: str, npc: dict, result: dict) -> discord.Embed:
        embed = discord.Embed(description=result["message"], color=npc["color"])
        avatar_url = npce.resolve_avatar_url(self.bot, npc_key)
        embed.set_author(name=f"{npc['name']} — {npc['title']}", icon_url=avatar_url)
        portrait_url = npce.resolve_portrait_url(self.bot, npc_key, result["emotion"])
        if portrait_url:
            embed.set_image(url=portrait_url)
        label, emoji = EMOTIONS.get(result["emotion"], EMOTIONS["neutral"])
        embed.set_footer(text=f"{emoji} {label} · {npc['place']}")
        return embed

    async def _announce_beat_complete(self, channel: discord.abc.Messageable, beat: dict) -> None:
        lines = [f"✅ **{beat['title']}** — {beat['done_line']}"]
        if beat["sets_flag"] == FINAL_FLAG:
            lines.append(
                "\n🗼 **Chương Dạo Đầu đã khép lại!** Mở kênh Forum "
                "**🗡️ Tháp-Zenith-Đại-Mê-Cung-Babel**, vào đúng Post **Sảnh Chính** rồi "
                "gõ `/babel_enter` để chính thức bước vào Tháp Zenith."
            )
        try:
            await channel.send("\n".join(lines))
        except discord.HTTPException:
            pass

    # ---------------------------------------------------------------
    # Tường thuật nền — thỉnh thoảng tự thả 1 dòng NPC đang làm gì trong kênh đã bind,
    # KỂ CẢ khi không ai nói chuyện, để kênh có cảm giác NPC là người thật đang sống ở
    # đó (thay vì "đứng gác 1 ô" chỉ phản hồi khi được gọi). Chạy mỗi 2 phút nhưng MỖI
    # kênh tự có cooldown riêng ~4-10 phút (core/npc_engine.py::should_send_ambient),
    # nên tần suất gửi thật sự thưa hơn nhiều so với chu kỳ của task.
    # ---------------------------------------------------------------
    @tasks.loop(minutes=2)
    async def ambient_task(self):
        for bindings in list(self.bot.npc_channel_bindings.values()):
            for npc_key, channel_id in list(bindings.items()):
                if not npce.should_send_ambient(self.bot, channel_id):
                    continue
                npc = NPCS.get(npc_key)
                activity = npce.current_activity(self.bot, npc_key)
                if npc is None or not activity:
                    continue
                channel = self.bot.get_channel(channel_id)
                if channel is None:
                    continue
                try:
                    await channel.send(f"*{npc['name']} {activity}.*")
                except discord.HTTPException:
                    pass

    @ambient_task.before_loop
    async def _before_ambient_task(self):
        await self.bot.wait_until_ready()

    # ---------------------------------------------------------------
    # [Admin] Bind/unbind kênh <-> NPC.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="npc_bind",
        description="[Admin] Gắn NPC vào kênh/Thread HIỆN TẠI — gõ ngay trong kênh muốn gắn.",
    )
    @app_commands.describe(npc="NPC muốn gắn vào kênh này")
    @app_commands.choices(npc=_npc_choices())
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def npc_bind(self, ctx: commands.Context, npc: str):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return

        existing_key = npce.npc_key_for_channel(self.bot, ctx.guild.id, ctx.channel.id)
        npce.bind_npc(self.bot, ctx.guild.id, npc, ctx.channel.id)
        try:
            save_state(self.bot)
        except Exception:
            pass

        npc_data = NPCS[npc]
        note = ""
        if existing_key and existing_key != npc:
            note = f" (thay cho **{NPCS[existing_key]['name']}** trước đó)"
        await ctx.send(
            f"✅ Đã gắn **{npc_data['name']} — {npc_data['title']}** vào {ctx.channel.mention}{note}. "
            "Từ giờ mọi tin nhắn thường trong kênh này sẽ được NPC nhập vai trả lời."
        )

    @commands.command(
        name="npc_unbind",
        description="[Admin] Gỡ NPC đang gắn ở kênh/Thread HIỆN TẠI.",
    )
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def npc_unbind(self, ctx: commands.Context):
        npc_key = npce.npc_key_for_channel(self.bot, ctx.guild.id, ctx.channel.id)
        if npc_key is None:
            await ctx.send("❌ Kênh này chưa gắn NPC nào.")
            return
        npce.unbind_npc(self.bot, ctx.guild.id, npc_key)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Đã gỡ **{NPCS[npc_key]['name']}** khỏi {ctx.channel.mention}.")

    @commands.command(
        name="npc_list_bindings",
        description="Xem NPC nào đang gắn ở kênh nào trong server này.",
    )
    @commands.guild_only()
    async def npc_list_bindings(self, ctx: commands.Context):
        bindings = npce.all_bindings(self.bot, ctx.guild.id)
        embed = discord.Embed(title="🗣️ NPC đang gắn kênh", color=COLOR_ADMIN_INFO)
        if not bindings:
            embed.description = "_(chưa gắn NPC nào — dùng `/npc_bind` trong từng kênh)_"
        else:
            lines = []
            for npc_key, channel_id in bindings.items():
                npc = NPCS.get(npc_key)
                name = npc["name"] if npc else npc_key
                lines.append(f"**{name}** — <#{channel_id}>")
            embed.description = "\n".join(lines)
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # [Admin] Ghi đè ảnh (avatar/portrait theo biểu cảm) — KHÔNG cần sửa code/restart.
    # ---------------------------------------------------------------
    # ⚠️ 3 lệnh ảnh dưới đây CỐ TÌNH là prefix-only (commands.command, KHÔNG phải
    # hybrid_command) — KHÔNG đăng ký thành slash command, để đỡ tốn quota trong giới
    # hạn ~100 slash command/app của Discord. Admin gõ bằng prefix, VD:
    # `!npc_set_image selene happy https://...`. Cách khác (không cần lệnh gì cả): sửa
    # thẳng list `portraits[emotion]` trong data/guild_npcs.py rồi restart bot.
    @commands.command(
        name="npc_set_image",
        help="[Admin, prefix-only] !npc_set_image <npc> <avatar|biểu_cảm> [url]\n"
             "Avatar: đặt/ghi đè (để trống url để xoá). Biểu cảm: THÊM 1 ảnh vào list "
             "(gọi nhiều lần = nhiều ảnh); để trống url để xoá TOÀN BỘ override biểu cảm đó.",
    )
    @commands.has_permissions(administrator=True)
    async def npc_set_image(self, ctx: commands.Context, npc: str, target: str, url: str = ""):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return

        url = url.strip() or None
        if url is not None and not (url.startswith("http://") or url.startswith("https://")):
            await ctx.send("❌ `url` phải bắt đầu bằng `http://` hoặc `https://` (hoặc để trống để xoá).")
            return
        if target not in EMOTIONS and target != "avatar":
            await ctx.send(f"❌ `target` không hợp lệ — chọn `avatar` hoặc 1 trong: {', '.join(EMOTION_KEYS)}")
            return

        if target == "avatar":
            npce.set_avatar_override(self.bot, npc, url)
            try:
                save_state(self.bot)
            except Exception:
                pass
            verb = "Đã xoá override" if url is None else "Đã cập nhật"
            await ctx.send(f"✅ {verb} **Avatar** của **{NPCS[npc]['name']}**" + (f" -> {url}" if url else "."))
            return

        label = f"Biểu cảm {EMOTIONS[target][0]} {EMOTIONS[target][1]}"
        if url is None:
            npce.clear_portrait_overrides(self.bot, npc, target)
            try:
                save_state(self.bot)
            except Exception:
                pass
            await ctx.send(
                f"✅ Đã xoá TOÀN BỘ override **{label}** của **{NPCS[npc]['name']}** "
                "— rơi về list ảnh gốc trong data/guild_npcs.py."
            )
            return

        count = npce.add_portrait_override(self.bot, npc, target, url)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"✅ Đã THÊM 1 ảnh vào **{label}** của **{NPCS[npc]['name']}** -> {url}\n"
            f"_(hiện có {count} ảnh override cho biểu cảm này — bot sẽ chọn ngẫu nhiên mỗi lần trả lời)_"
        )

    @commands.command(
        name="npc_remove_image",
        help="[Admin, prefix-only] !npc_remove_image <npc> <biểu_cảm> <url> — gỡ ĐÚNG 1 "
             "ảnh khỏi override của 1 biểu cảm (lỡ thêm nhầm qua !npc_set_image).",
    )
    @commands.has_permissions(administrator=True)
    async def npc_remove_image(self, ctx: commands.Context, npc: str, emotion: str, url: str):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return
        if emotion not in EMOTIONS:
            await ctx.send(f"❌ `emotion` không hợp lệ — chọn 1 trong: {', '.join(EMOTION_KEYS)}")
            return

        removed = npce.remove_portrait_override(self.bot, npc, emotion, url.strip())
        if not removed:
            await ctx.send(
                "❌ Không tìm thấy đúng url này trong override của biểu cảm đó — dùng "
                "`!npc_image_status` để xem đang override những gì, hoặc đây là ảnh trong "
                "data/guild_npcs.py (phải sửa thẳng file, không gỡ được qua lệnh này)."
            )
            return

        try:
            save_state(self.bot)
        except Exception:
            pass
        label = f"{EMOTIONS[emotion][0]} {EMOTIONS[emotion][1]}"
        await ctx.send(f"✅ Đã gỡ 1 ảnh khỏi override **{label}** của **{NPCS[npc]['name']}**.")

    @commands.command(
        name="npc_image_status",
        help="[Admin, prefix-only] !npc_image_status — xem NPC nào còn thiếu ảnh, và "
             "biểu cảm nào chỉ có 1 ảnh (dễ lặp).",
    )
    @commands.has_permissions(administrator=True)
    async def npc_image_status(self, ctx: commands.Context):
        embed = discord.Embed(title="🖼️ Trạng thái ảnh NPC", color=COLOR_ADMIN_INFO)
        for npc_key in NPCS:
            status = npce.image_fill_status(self.bot, npc_key)
            avatar_note = "✅" if status["has_avatar"] else "❌ chưa có"
            missing = status["missing_emotions"]
            total_images = sum(status["portrait_counts"].values())
            missing_note = (
                f"✅ đủ cả 11 biểu cảm (tổng {total_images} ảnh)" if not missing
                else f"❌ thiếu {len(missing)}: {', '.join(missing)} (tổng {total_images} ảnh)"
            )
            thin = [e for e, n in status["portrait_counts"].items() if n == 1]
            value = f"Avatar: {avatar_note}\nBiểu cảm: {missing_note}"
            if thin:
                value += f"\n⚠️ Chỉ 1 ảnh (dễ lặp): {', '.join(thin)}"
            embed.add_field(name=status["npc_name"], value=value, inline=False)
        embed.set_footer(text="Thêm ảnh bằng !npc_set_image (gọi nhiều lần/biểu cảm), hoặc sửa thẳng data/guild_npcs.py.")
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # Xem tiến trình Chương Dạo Đầu — người chơi tự xem hoặc Admin xem hộ người khác.
    # ---------------------------------------------------------------
    @commands.command(
        name="npc_progress",
        description="Xem tiến trình Chương Dạo Đầu Tháp Zenith (mục tiêu hiện tại + thiện cảm từng NPC).",
    )
    @app_commands.describe(member="Xem tiến trình của người khác (mặc định: chính bạn)")
    async def npc_progress(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        who = "Bạn" if target.id == ctx.author.id else target.mention

        embed = discord.Embed(
            title=f"📜 Chương Dạo Đầu — Tiến Trình của {target.display_name}",
            color=COLOR_ADMIN_INFO,
        )

        if npce.is_prologue_complete(self.bot, target.id):
            embed.description = f"🗼 {who} đã hoàn thành Chương Dạo Đầu — có thể `/babel_enter` bất cứ lúc nào."
        else:
            beat = npce.current_beat(self.bot, target.id)
            if beat is None:
                embed.description = "_(chưa bắt đầu — hãy nói chuyện với Selene ở Đại Sảnh)_"
            else:
                npc = NPCS.get(beat["npc"], {})
                embed.add_field(
                    name=f"🎯 Mục tiêu hiện tại — {beat['title']}",
                    value=f"{beat['objective']}\n_(gặp **{npc.get('name', beat['npc'])}** ở {npc.get('place', '?')})_",
                    inline=False,
                )
                turns = npce.get_beat_turns(self.bot, target.id, beat["key"])
                embed.add_field(
                    name="💬 Số lượt đã trò chuyện ở bước này",
                    value=f"{turns} (cần tối thiểu {beat.get('min_turns', 1)})",
                    inline=True,
                )

        affinity_lines = []
        for npc_key, npc in NPCS.items():
            aff = npce.get_affinity(self.bot, target.id, npc_key)
            if aff != 0:
                affinity_lines.append(f"**{npc['name']}**: {aff:+d}")
        embed.add_field(
            name="💗 Thiện cảm",
            value="\n".join(affinity_lines) if affinity_lines else "_(chưa có thiện cảm đặc biệt với ai)_",
            inline=False,
        )
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # 🆕 [Admin] Quản lý BEAT ĐỘNG — mốc quan hệ PHỤ tự chốt khi đủ affinity + có trí
    # nhớ chứa từ khoá, KHÔNG cần sửa code/redeploy (xem docstring add_dynamic_beat()
    # ở core/npc_engine.py để hiểu rõ khác biệt với BEATS tuyến tính cũ).
    # ---------------------------------------------------------------
    @commands.command(
        name="npc_dynamic_beat_add",
        description="[Admin] Thêm 1 beat động: tự chốt khi đủ thiện cảm + (tuỳ chọn) có trí nhớ chứa từ khoá.",
    )
    @app_commands.describe(
        npc="NPC gắn beat động này vào",
        key="Định danh DUY NHẤT trong phạm vi NPC này (VD 'em_ut') — dùng lại để xoá/tra cứu sau này",
        keyword="Từ khoá cần xuất hiện trong ÍT NHẤT 1 trí nhớ dài hạn đã ghi (để trống nếu không cần)",
        min_affinity="Thiện cảm tối thiểu cần có (mặc định 0)",
        min_memories="Số trí nhớ dài hạn tối thiểu đã tích luỹ với NPC này (mặc định 0)",
        announce="Dòng thông báo gửi vào kênh khi VỪA chốt xong (để trống = lặng lẽ, không thông báo)",
    )
    @app_commands.choices(npc=_npc_choices())
    @commands.has_permissions(administrator=True)
    async def npc_dynamic_beat_add(self, ctx: commands.Context, npc: str, key: str,
                                    keyword: str = "", min_affinity: int = 0,
                                    min_memories: int = 0, announce: str = ""):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return
        added = npce.add_dynamic_beat(
            self.bot, npc, key, keyword=keyword,
            min_affinity=min_affinity, min_memories=min_memories, announce=announce,
        )
        if not added:
            await ctx.send(
                f"❌ Beat động `{key}` đã tồn tại sẵn cho **{NPCS[npc]['name']}** — dùng "
                "`!npc_dynamic_beat_remove` trước nếu muốn sửa lại điều kiện."
            )
            return
        try:
            save_state(self.bot)
        except Exception:
            pass
        cond_lines = [f"thiện cảm ≥ {min_affinity}"]
        if min_memories:
            cond_lines.append(f"≥ {min_memories} trí nhớ")
        if keyword.strip():
            cond_lines.append(f"có trí nhớ chứa \"{keyword.strip()}\"")
        await ctx.send(
            f"✅ Đã thêm beat động `{key}` cho **{NPCS[npc]['name']}** — điều kiện: "
            + " VÀ ".join(cond_lines)
            + (f"\nThông báo khi chốt: \"{announce.strip()}\"" if announce.strip() else "\n_(không thông báo khi chốt, chỉ âm thầm ghi nhận)_")
        )

    @commands.command(
        name="npc_dynamic_beat_remove",
        description="[Admin] Xoá 1 định nghĩa beat động khỏi 1 NPC (KHÔNG ảnh hưởng người đã chốt xong trước đó).",
    )
    @app_commands.describe(npc="NPC đang gắn beat động cần xoá", key="Định danh beat động cần xoá")
    @app_commands.choices(npc=_npc_choices())
    @commands.has_permissions(administrator=True)
    async def npc_dynamic_beat_remove(self, ctx: commands.Context, npc: str, key: str):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return
        removed = npce.remove_dynamic_beat(self.bot, npc, key)
        if not removed:
            await ctx.send(f"❌ Không tìm thấy beat động `{key}` ở **{NPCS[npc]['name']}**.")
            return
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"✅ Đã xoá beat động `{key}` khỏi **{NPCS[npc]['name']}** — người chơi ĐÃ chốt "
            "xong trước đó KHÔNG bị ảnh hưởng gì (cờ đã set vẫn giữ nguyên)."
        )

    @commands.command(
        name="npc_dynamic_beat_list",
        description="Xem các beat động đang gắn cho 1 NPC.",
    )
    @app_commands.describe(npc="NPC muốn xem")
    @app_commands.choices(npc=_npc_choices())
    async def npc_dynamic_beat_list(self, ctx: commands.Context, npc: str):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return
        defs = npce.list_dynamic_beats(self.bot, npc)
        embed = discord.Embed(title=f"🎭 Beat động — {NPCS[npc]['name']}", color=COLOR_ADMIN_INFO)
        if not defs:
            embed.description = "_(chưa có beat động nào — dùng `!npc_dynamic_beat_add`)_"
        else:
            lines = []
            for d in defs:
                cond = [f"thiện cảm ≥ {d['min_affinity']}"]
                if d["min_memories"]:
                    cond.append(f"≥ {d['min_memories']} trí nhớ")
                if d["keyword"]:
                    cond.append(f"có trí nhớ chứa \"{d['keyword']}\"")
                lines.append(f"`{d['key']}` — " + " VÀ ".join(cond))
            embed.description = "\n".join(lines)
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # 🆕 Xem quyền hạn hành động THẬT của từng NPC (core/npc_permissions.py) — giúp
    # Admin kiểm tra nhanh NPC nào đang được tự ý tặng tiền/vật phẩm/chữa Thương Tổn gì
    # mà KHÔNG cần mở thẳng code.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="npc_permissions",
        description="Xem quyền hạn hành động THẬT (tặng tiền/vật phẩm/chữa thương...) của 1 NPC.",
    )
    @app_commands.describe(npc="NPC muốn xem quyền hạn")
    @app_commands.choices(npc=_npc_choices())
    async def npc_permissions_cmd(self, ctx: commands.Context, npc: str):
        if npc not in NPCS:
            valid = ", ".join(f"`{k}`" for k in NPCS)
            await ctx.send(f"❌ NPC `{npc}` không tồn tại — chọn 1 trong: {valid}")
            return
        text = npc_permissions.describe_permissions_for_prompt(npc)
        embed = discord.Embed(
            title=f"🔑 Quyền hạn — {NPCS[npc]['name']} ({NPCS[npc]['title']})",
            description=text or "_(NPC này KHÔNG có quyền hành động nào — chỉ nhập vai/dẫn chuyện.)_",
            color=COLOR_ADMIN_INFO,
        )
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # [Admin] Reset tiến trình Chương Dạo Đầu của 1 người.
    # ---------------------------------------------------------------
    @commands.command(
        name="npc_reset",
        description="[Admin] Xoá trắng tiến trình Chương Dạo Đầu (thiện cảm/cờ/lịch sử/trí nhớ) của 1 người.",
    )
    @app_commands.describe(member="Người cần reset")
    @commands.has_permissions(administrator=True)
    async def npc_reset(self, ctx: commands.Context, member: discord.Member):
        # ⚠️ reset_player() trả state về _default_player_state() TRỌN VẸN, nghĩa là
        # 🆕 mọi trí nhớ dài hạn (core/npc_engine.py::get_memories()) của người này với
        # MỌI NPC cũng mất theo luôn — đúng ý "bắt đầu lại từ đầu", không phải bug.
        npce.reset_player(self.bot, member.id)
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(f"✅ Đã xoá trắng tiến trình Chương Dạo Đầu của {member.mention} — họ sẽ bắt đầu lại từ đầu với Selene.")

    # ---------------------------------------------------------------
    # Xử lý lỗi chung.
    # ---------------------------------------------------------------
    @npc_bind.error
    @npc_unbind.error
    @npc_set_image.error
    @npc_remove_image.error
    @npc_image_status.error
    @npc_dynamic_beat_add.error
    @npc_dynamic_beat_remove.error
    @npc_reset.error
    async def _on_admin_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** mới dùng được lệnh này.", ephemeral=True)
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send("❌ Lệnh này chỉ dùng được trong server.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(GuildNPCsCog(bot))
