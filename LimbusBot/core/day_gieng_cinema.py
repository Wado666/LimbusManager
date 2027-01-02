"""core/day_gieng_cinema.py

Bộ phát cảnh điện ảnh (Cinematic Beat Player) cho sự kiện THE WELL: BENEATH L CORP bản 7:
- Đăng từng nhịp tin nhắn thuần chữ / monospace kiểu #boss-room Discord cinema (không đóng khung embed cứng).
- [HỆ THỐNG] dạng code block / SYSTEM:LOADING.
- [VIDEO] / [ẢNH] / [GIF] tự chèn URL từ MEDIA_SLOTS (nếu đã điền) hoặc mô tả + phụ đề.
- Hồi 5 Tiễn biệt: 5 nút GIỐNG HỆT NHAU với custom_id riêng biệt (đúng thiết kế v3 mục 6).
- Đủ 9 câu đố Hồi 3 (Lặn vào ký ức) & khoảnh khắc cảm xúc Hồi 4 (Vỡ).
"""
from __future__ import annotations

import asyncio
import datetime
import random
import time
from typing import Any

import discord

from data import day_gieng_cinematic as CN


def _media_url(slot: str | None) -> str | None:
    if not slot:
        return None
    raw = (CN.MEDIA_SLOTS.get(slot) or "").strip()
    return raw if raw.startswith(("http://", "https://")) else None


async def send_media_beat(channel: discord.abc.Messageable, info: dict[str, Any]) -> discord.Message:
    label = info.get("label", "MEDIA")
    text = info.get("text", "")
    url = _media_url(info.get("slot"))
    if url:
        return await channel.send(content=f"**[{label}]**\n{text}\n{url}")
    return await channel.send(content=f"> 🎬 **[{label}]**\n> {text.replace(chr(10), chr(10) + '> ')}")


def _split_rp_chunks(text: str) -> list[str]:
    """Tách văn bản thành từng dòng thoại riêng, nhưng giữ nguyên khối code block ```...``` thành 1 tin nhắn."""
    chunks: list[str] = []
    in_fence = False
    fence_buf: list[str] = []
    for raw in str(text).splitlines():
        stripped = raw.strip()
        if stripped.startswith("```"):
            if in_fence:
                fence_buf.append(raw)
                chunks.append("\n".join(fence_buf))
                fence_buf = []
                in_fence = False
            else:
                in_fence = True
                fence_buf = [raw]
            continue
        if in_fence:
            fence_buf.append(raw)
        elif stripped:
            chunks.append(stripped)
    if fence_buf:
        chunks.append("\n".join(fence_buf))
    return chunks


async def _send_line_by_line(channel: discord.abc.Messageable, text: str, *, speed: float = 1.0, last_wait: float = 0.0) -> None:
    """Tách đoạn văn theo từng dòng không rỗng và gửi từng dòng một (code block giữ nguyên 1 khối)."""
    chunks = _split_rp_chunks(text)
    if not chunks:
        return
    for idx, chunk in enumerate(chunks):
        await channel.send(content=chunk)
        if idx < len(chunks) - 1:
            if chunk.startswith("```"):
                pause = 1.6 * speed
            else:
                pause = max(1.4, min(3.2, 0.9 + len(chunk) * 0.025)) * speed
        else:
            pause = last_wait
        if pause > 0:
            await asyncio.sleep(pause)


async def play_beats(channel: discord.abc.Messageable, beats: list[dict[str, Any]], *, speed: float = 1.0) -> None:
    """Phát chuỗi nhịp điện ảnh từng dòng một trên kênh/thread."""
    for b in beats:
        kind = b.get("kind", "text")
        text = b.get("text", "")
        wait_s = max(0.0, float(b.get("wait", CN.BEAT_DELAY)) * speed)
        if kind == "system":
            await channel.send(content=f"```ansi\n[HỆ THỐNG] {text}\n```")
            if wait_s > 0:
                await asyncio.sleep(wait_s)
        elif kind == "box":
            await channel.send(content=f"```\n{text}\n```")
            if wait_s > 0:
                await asyncio.sleep(wait_s)
        elif kind == "media":
            await send_media_beat(channel, b)
            if wait_s > 0:
                await asyncio.sleep(wait_s)
        else:
            await _send_line_by_line(channel, text, speed=speed, last_wait=wait_s)


class FarewellFiveButtonsView(discord.ui.View):
    """5 nút có CHÍNH XÁC cùng một dòng chữ, custom_id khác nhau (đúng thiết kế v3 mục 6)."""

    def __init__(self, label: str, tag: str, *, timeout: float = 45.0):
        super().__init__(timeout=timeout)
        self.label_text = label
        self.clicked_by: set[int] = set()
        self.done_event = asyncio.Event()
        for i in range(5):
            btn = discord.ui.Button(
                label=label[:80],
                style=discord.ButtonStyle.secondary,
                custom_id=f"dg_fw:{tag}:{i}",
                row=i // 3,
            )
            btn.callback = self._make_cb(i)
            self.add_item(btn)

    def _make_cb(self, idx: int):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id in self.clicked_by:
                return await interaction.response.send_message(f"“{self.label_text}”", ephemeral=True)
            self.clicked_by.add(interaction.user.id)
            await interaction.response.send_message(f"*{interaction.user.display_name}:* “{self.label_text}”")
            if len(self.clicked_by) >= 1:
                self.done_event.set()

        return callback

    async def on_timeout(self):
        self.done_event.set()


class PollView(discord.ui.View):
    """Poll bằng nút bấm: đếm phiếu thật theo user_id, hiển thị số phiếu trực tiếp.
    Chỉ thành viên trong allowed_voters (nếu có) mới được vote."""

    def __init__(
        self,
        options: list[tuple[str, str]],
        *,
        allowed_voters: set[int] | list[int] | None = None,
        timeout: float = 30.0,
        tag: str = "poll",
    ):
        super().__init__(timeout=timeout)
        self.options = options
        self.allowed_voters = set(allowed_voters) if allowed_voters else None
        self.tag = tag
        self.votes: dict[int, str] = {}
        self.done_event = asyncio.Event()
        self._build()

    def _counts(self) -> dict[str, int]:
        out = {k: 0 for k, _ in self.options}
        for v in self.votes.values():
            if v in out:
                out[v] += 1
        return out

    def _build(self):
        self.clear_items()
        counts = self._counts()
        for idx, (key, label) in enumerate(self.options):
            c = counts.get(key, 0)
            txt = f"{label[:68]} ({c})" if c > 0 else label[:80]
            btn = discord.ui.Button(
                label=txt,
                style=discord.ButtonStyle.primary,
                custom_id=f"dg_p:{self.tag}:{idx}:{key}"[:100],
            )
            btn.callback = self._make_cb(key)
            self.add_item(btn)

    def _make_cb(self, key: str):
        async def callback(interaction: discord.Interaction):
            if self.done_event.is_set():
                return await interaction.response.send_message("Poll đã đóng.", ephemeral=True)
            if self.allowed_voters is not None and interaction.user.id not in self.allowed_voters:
                return await interaction.response.send_message("❌ Chỉ thành viên trong đội mới được bình chọn.", ephemeral=True)
            self.votes[interaction.user.id] = key
            self._build()
            if self.allowed_voters is not None and len(self.votes) >= len(self.allowed_voters):
                self.done_event.set()
                self.stop()
                await interaction.response.edit_message(view=None)
            else:
                await interaction.response.edit_message(view=self)

        return callback

    def tally(self) -> tuple[str | None, list[str], dict[str, int]]:
        """Trả (winner_or_None, tied_keys, counts)."""
        counts = self._counts()
        if not self.votes:
            return None, [], counts
        top = max(counts.values())
        tied = [k for k, v in counts.items() if v == top]
        if len(tied) == 1:
            return tied[0], [], counts
        return None, tied, counts

    async def on_timeout(self):
        self.done_event.set()


async def send_rp_block(channel: discord.abc.Messageable, text: str, *, speed: float = 1.0, last_wait: float = 0.0) -> None:
    """Phát chuỗi thoại/dẫn chuyện kiểu roleplay từng dòng một (không dùng Embed)."""
    await _send_line_by_line(channel, text, speed=speed, last_wait=last_wait)


async def _run_native_poll_round(
    channel: discord.abc.Messageable,
    question: str,
    options: list[tuple[str, str]],
    *,
    embed: discord.Embed | None = None,
    allowed_voters: set[int] | list[int] | None = None,
    timeout: float = 30.0,
) -> tuple[str | None, list[str], dict[str, int]]:
    """Gửi Discord native Poll (Create Poll), chờ đủ phiếu hoặc hết giờ rồi tự đóng & kiểm phiếu."""
    clean_q = (question or "Bình chọn:")[:300]
    poll = discord.Poll(
        question=clean_q,
        duration=datetime.timedelta(hours=1),
        multiple=False,
    )
    keys: list[str] = []
    for key, label in options[:10]:
        text = str(label).strip()
        if len(text) > 55:
            text = text[:52] + "..."
        poll.add_answer(text=text or key[:55])
        keys.append(key)

    if embed is not None:
        await channel.send(embed=embed)
    msg = await channel.send(poll=poll)

    expected = len(set(allowed_voters)) if allowed_voters else 0
    deadline = time.monotonic() + max(timeout, 5.0)
    poll_interval = 2.0

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        await asyncio.sleep(min(poll_interval, remaining))
        try:
            msg = await channel.fetch_message(msg.id)
            p = msg.poll
            if p is None or p.is_finalised():
                break
            total = sum(getattr(a, "vote_count", 0) for a in p.answers)
            if expected > 0 and total >= expected:
                break
        except Exception:
            pass

    try:
        msg = await msg.end_poll()
    except Exception:
        try:
            msg = await channel.fetch_message(msg.id)
        except Exception:
            pass

    counts: dict[str, int] = {k: 0 for k in keys}
    p = getattr(msg, "poll", None)
    if p is not None:
        for idx, ans in enumerate(p.answers):
            if idx < len(keys):
                counts[keys[idx]] = int(getattr(ans, "vote_count", 0) or 0)

    total_votes = sum(counts.values())
    if total_votes == 0:
        return None, [], counts
    top = max(counts.values())
    tied = [k for k, v in counts.items() if v == top]
    if len(tied) == 1:
        return tied[0], [], counts
    return None, tied, counts


async def run_poll(
    channel: discord.abc.Messageable,
    prompt: str | None = None,
    options: list[tuple[str, str]] = (),
    *,
    embed: discord.Embed | None = None,
    allowed_voters: set[int] | list[int] | None = None,
    timeout: float = 180.0,
    tag: str = "poll",
    max_repoll: int = 3,
    lock_while_voting: bool = True,
    on_timeout_wipe: Any = None,
) -> tuple[str | None, dict[str, int]]:
    """Chạy Discord native Poll chọn phương án nhiều phiếu nhất.
    - Khoá thread điều khiển trong lúc chờ Poll chốt (trừ khi không phải Thread hoặc thiếu quyền).
    - Hoà phiếu -> tự động poll lại giữa các lựa chọn hoà.
    """
    from core import day_gieng_bossroom as BR

    locked_ctrl_thread = None
    unlocked_poll_thread = None
    dg_run_ref = None
    # 1) Khoá post 🎛️ Điều khiển trong lúc chờ Poll (gồm cả cờ dg_run._poll_active để chặn cả Admin gõ nhầm)
    # 2) Nếu post chứa Poll đang bị khoá (Boss Room / Cổng cốt truyện), tạm mở để vote rồi tự khoá lại ngay khi chốt
    if lock_while_voting:
        guild = getattr(channel, "guild", None)
        bot_ref = getattr(getattr(channel, "_state", None), "_get_client", lambda: None)()
        if isinstance(channel, discord.Thread) and getattr(channel, "locked", False):
            if await BR.set_thread_locked(channel, False):
                unlocked_poll_thread = channel
        if guild is not None and bot_ref is not None:
            cog = bot_ref.get_cog("DayGiengCog") if hasattr(bot_ref, "get_cog") else None
            dg_run = getattr(cog, "runs", {}).get(guild.id) if cog is not None else None
            dg_run_ref = dg_run
            if dg_run is not None:
                dg_run._poll_active = True
            ctrl_id = getattr(dg_run, "control_thread_id", None) if dg_run is not None else None
            if ctrl_id and ctrl_id != getattr(channel, "id", None):
                ctrl_ch = guild.get_channel_or_thread(ctrl_id)
                if ctrl_ch is None:
                    try:
                        ctrl_ch = await bot_ref.fetch_channel(ctrl_id)
                    except Exception:
                        ctrl_ch = None
                if isinstance(ctrl_ch, discord.Thread):
                    await BR.set_thread_locked(ctrl_ch, True)
                    locked_ctrl_thread = ctrl_ch

    try:
        current_opts = list(options)
        label_map = dict(options)
        round_no = 1
        use_native = hasattr(discord, "Poll")

        base_question = prompt or ""
        if not base_question and embed is not None:
            base_question = (embed.title or "").strip() or (embed.description or "").strip() or "Bình chọn:"
        base_question = base_question.replace("**", "").replace("*", "").strip()

        while True:
            if use_native and len(current_opts) <= 10:
                try:
                    winner, tied, counts = await _run_native_poll_round(
                        channel,
                        base_question,
                        current_opts,
                        embed=embed,
                        allowed_voters=allowed_voters,
                        timeout=timeout,
                    )
                except Exception:
                    use_native = False
                    continue
            else:
                cur_tag = f"{tag}r{round_no}"
                view = PollView(current_opts, allowed_voters=allowed_voters, timeout=timeout, tag=cur_tag)
                if embed is not None:
                    msg = await channel.send(embed=embed, view=view)
                else:
                    msg = await channel.send(content=prompt or "Bình chọn:", view=view)
                await view.done_event.wait()
                winner, tied, counts = view.tally()
                try:
                    await msg.edit(view=None)
                except Exception:
                    pass

            if winner is not None:
                return winner, counts
            if not tied:
                if on_timeout_wipe is not None:
                    try:
                        await on_timeout_wipe()
                    except Exception:
                        pass
                return None, counts
            if round_no >= max_repoll:
                await channel.send(content=f"⚖️ Hoà **{max_repoll}** lần liên tiếp — không chốt được phiếu, giữ lựa chọn an toàn mặc định.")
                return None, counts
            tied_names = " / ".join(f"**{label_map.get(k, k)}**" for k in tied)
            await channel.send(content=f"⚖️ **Hoà phiếu!** Đang **poll lại** (lần {round_no + 1}) giữa: {tied_names}")
            current_opts = [(k, label_map[k]) for k in tied]
            embed = None
            base_question = f"Poll lại (lần {round_no + 1}) — Chọn phương án:"
            prompt = f"**Poll lại — Chọn phương án:** ({tied_names})"
            round_no += 1
    finally:
        if dg_run_ref is not None:
            dg_run_ref._poll_active = False
        if unlocked_poll_thread is not None:
            await BR.set_thread_locked(unlocked_poll_thread, True)
        if locked_ctrl_thread is not None:
            await BR.set_thread_locked(locked_ctrl_thread, False)


class _SimpleChoiceView(discord.ui.View):
    def __init__(self, options: list[tuple[str, str]], *, timeout: float = 35.0):
        super().__init__(timeout=timeout)
        self.picked: str | None = None
        self.done_event = asyncio.Event()
        for idx, (key, label) in enumerate(options):
            btn = discord.ui.Button(
                label=label[:80],
                style=discord.ButtonStyle.primary,
                custom_id=f"dg_sc:{idx}:{key}"[:100],
            )
            btn.callback = self._make_cb(key)
            self.add_item(btn)

    def _make_cb(self, key: str):
        async def callback(interaction: discord.Interaction):
            if self.done_event.is_set():
                return await interaction.response.send_message("Đã chốt lựa chọn rồi.", ephemeral=True)
            self.picked = key
            self.done_event.set()
            self.stop()
            await interaction.response.edit_message(view=None)

        return callback

    async def on_timeout(self):
        self.done_event.set()


class _RegretEliminateView(discord.ui.View):
    """Tầng 8: chọn A/B/C sẽ bị gạch đi khỏi màn hình, chỉ D đi tiếp."""

    def __init__(self, options: list[tuple[str, str, str]], *, timeout: float = 60.0):
        super().__init__(timeout=timeout)
        self.options = options
        self.eliminated: set[str] = set()
        self.done_event = asyncio.Event()
        self._build()

    def _build(self):
        self.clear_items()
        for key, label, _res in self.options:
            gone = key in self.eliminated
            btn = discord.ui.Button(
                label=(f"✕ {label}" if gone else label)[:80],
                style=discord.ButtonStyle.danger if gone else (discord.ButtonStyle.success if key == "D" else discord.ButtonStyle.secondary),
                disabled=gone,
                custom_id=f"dg_regret:{key}",
            )
            btn.callback = self._make_cb(key)
            self.add_item(btn)

    def _make_cb(self, key: str):
        async def callback(interaction: discord.Interaction):
            if self.done_event.is_set():
                return
            res_txt = next(r for k, _, r in self.options if k == key)
            if key == "D":
                self.done_event.set()
                self.stop()
                return await interaction.response.edit_message(content=f"**D: Đặt bút xuống.** {res_txt}", view=None)
            self.eliminated.add(key)
            self._build()
            await interaction.response.edit_message(
                content=f"~~{key}~~ {res_txt}\n*(Chọn lại phương án còn lại…)*",
                view=self,
            )

        return callback

    async def on_timeout(self):
        self.done_event.set()


class _TextInputModal(discord.ui.Modal):
    def __init__(self, title: str, label: str, placeholder: str, out_list: list[str], done_event: asyncio.Event | None = None):
        super().__init__(title=title[:45], timeout=60)
        self.out_list = out_list
        self.done_event = done_event
        self.inp = discord.ui.TextInput(label=label[:45], placeholder=placeholder[:100], max_length=160, required=True)
        self.add_item(self.inp)

    async def on_submit(self, interaction: discord.Interaction):
        self.out_list.append(f"**{interaction.user.display_name}:** {self.inp.value}")
        await interaction.response.send_message("*(Đã ghi lại.)*", ephemeral=True)
        if self.done_event is not None:
            self.done_event.set()


class _ModalButtonView(discord.ui.View):
    def __init__(self, btn_label: str, modal_title: str, modal_label: str, placeholder: str, *, timeout: float = 30.0):
        super().__init__(timeout=timeout)
        self.entries: list[str] = []
        self.done_event = asyncio.Event()
        btn = discord.ui.Button(label=btn_label[:80], style=discord.ButtonStyle.primary)

        async def cb(interaction: discord.Interaction):
            await interaction.response.send_modal(
                _TextInputModal(modal_title, modal_label, placeholder, self.entries)
            )

        btn.callback = cb
        self.add_item(btn)

    async def on_timeout(self):
        self.done_event.set()


class _StandBesideView(discord.ui.View):
    """Tầng 14: 10 giây bấm 'Đứng cạnh'."""

    def __init__(self, *, timeout: float = 12.0):
        super().__init__(timeout=timeout)
        self.supporters: set[int] = set()
        self.done_event = asyncio.Event()
        btn = discord.ui.Button(label="Đứng cạnh", style=discord.ButtonStyle.success, emoji="🤝")

        async def cb(interaction: discord.Interaction):
            self.supporters.add(interaction.user.id)
            await interaction.response.send_message(f"*{interaction.user.display_name} bước lên đứng cạnh.*")

        btn.callback = cb
        self.add_item(btn)

    async def on_timeout(self):
        self.done_event.set()


class _ButterflyView(discord.ui.View):
    """Tầng 16: Chỉ một nút 'Có.'"""

    def __init__(self, *, timeout: float = 20.0):
        super().__init__(timeout=timeout)
        self.count = 0
        self.seen: set[int] = set()
        self.done_event = asyncio.Event()
        btn = discord.ui.Button(label="Có.", style=discord.ButtonStyle.secondary, emoji="🦋")

        async def cb(interaction: discord.Interaction):
            if interaction.user.id in self.seen:
                return await interaction.response.send_message("🦋", ephemeral=True)
            self.seen.add(interaction.user.id)
            self.count += 1
            await interaction.response.send_message(f"🦋 *Một cánh bướm trắng bay lên ({self.count}).*")

        btn.callback = cb
        self.add_item(btn)

    async def on_timeout(self):
        self.done_event.set()


async def run_boss_room_cinematic(
    channel: discord.abc.Messageable,
    chapter_idx: int,
    run: Any,
    *,
    persuaded: bool = True,
    on_alert_change=None,
) -> None:
    """Chạy đầy đủ khung Boss Room 5 hồi theo cốt truyện v7 (đúng phong cách #boss-room)."""
    sc = CN.BOSS_SCENES.get(chapter_idx)
    if not sc:
        return

    # HỒI 1 · Cửa mở
    await channel.send(content=f"# {sc['room']} · {sc['title']}\n**Hồi 1 · Cửa mở**")
    await play_beats(channel, sc["act1"])

    if not persuaded:
        await channel.send(content="*Đội chưa thuyết phục được Elite — bỏ qua hồi ký ức và tiễn biệt.*")
        return

    # HỒI 3 · Lặn vào ký ức (câu đố riêng từng phòng)
    await channel.send(content="### Hồi 3 · Lặn vào ký ức")
    kind = sc["act3_kind"]

    members = getattr(run, "members", None) or None

    if kind == "order_pages":
        picked, _ = await run_poll(channel, sc["act3_prompt"], [(o, o) for o in sc["act3_options"]], allowed_voters=members, timeout=45.0, tag="b1_p")
        if picked == sc["act3_answer"]:
            await channel.send(content="✅ **Đúng thứ tự!** Ngọn đèn bùng sáng ấm hơn.")
        else:
            run.add_alert(1)
            if on_alert_change:
                on_alert_change()
            await channel.send(content="❌ Đèn tối đi. **Cảnh Báo +1**. *Các trang tự xếp lại đúng: `1-2-3`.*")

    elif kind == "sinclair_truth":
        for ri, (q_title, opts, ans) in enumerate(sc["act3_rounds"]):
            picked, _ = await run_poll(channel, f"**{q_title}** *(20 giây)*", [(o, o) for o in opts], allowed_voters=members, timeout=20.0, tag=f"b2_r{ri}")
            if picked == ans:
                await channel.send(content=f"✓ Đúng: **{ans}**.")
            else:
                run.add_alert(1)
                if on_alert_change:
                    on_alert_change()
                await channel.send(content=f"⚠ Nhiễu nhận thức! **Cảnh Báo +1**. *(Đúng là: **{ans}**)*")

    elif kind == "ishmael_cups":
        correct = random.randint(1, 5)
        await channel.send(content=sc["act3_prompt"])
        await asyncio.sleep(1.2)
        shuffle_msg = await channel.send(content="🥃 🥃 🥃 🥃 🥃  *(Đang đảo lần 1...)*")
        for s in (2, 3):
            await asyncio.sleep(1.0)
            await shuffle_msg.edit(content=f"🥃 🥃 🥃 🥃 🥃  *(Đang đảo lần {s}...)*")
        picked, _ = await run_poll(channel, "**Chọn chiếc ly chưa ai chạm vào:**", [(str(i), f"Ly {i}") for i in range(1, 6)], allowed_voters=members, timeout=30.0, tag="b3_c")
        if picked == str(correct):
            await channel.send(content=f"✅ Chính là **Ly số {correct}** — ly của Giovanni.")
        else:
            await channel.send(content=f"…Đó là ly cạn. Ly của Giovanni là **Ly số {correct}**.")

    elif kind == "regret_eliminate":
        v = _RegretEliminateView(sc["act3_options"], timeout=60.0)
        await channel.send(content=sc["act3_prompt"], view=v)
        await v.done_event.wait()

    elif kind == "crayon_paint":
        for si, (q_title, opts, ans) in enumerate(sc["act3_steps"]):
            picked, _ = await run_poll(channel, f"**{q_title}** *(20 giây)*", [(o, o) for o in opts], allowed_voters=members, timeout=20.0, tag=f"b5_s{si}")
            if ans is None:
                await channel.send(content="*Bảng màu không có đáp án. Tranh vẫn nằm yên.*")
            elif picked == ans:
                await channel.send(content=f"🖍️ Tô đúng: **{ans}**.")
            else:
                await channel.send(content=f"🖍️ Đã tô: **{picked or 'trống'}**.")

    elif kind == "tapes":
        picked, _ = await run_poll(channel, sc["act3_prompt"], [(o, o) for o in sc["act3_options"]], allowed_voters=members, timeout=45.0, tag="b6_t")
        if picked == sc["act3_answer"]:
            await channel.send(content="📼 ✅ Chính là **cuộn hỏi sinh nhật tụi nhỏ**. Rodion im lặng rất lâu.")
        else:
            await channel.send(content="📼 *“Không phải cuộn này…”* Đúng là **cuộn hỏi sinh nhật tụi nhỏ**.")

    elif kind == "seventh_bullet":
        picked, _ = await run_poll(channel, sc["act3_prompt"], [(o, o) for o in sc["act3_options"]], allowed_voters=members, timeout=30.0, tag="b7_b")
        await channel.send(content=f"*Trên vỏ đạn thứ bảy mờ hiện dòng chữ: **{picked or 'không tên'}**.*")

    elif kind == "coffins":
        coffin_msg = await channel.send(content="```ansi\n[HỆ THỐNG] Số lượng quan tài: 10.\n```")
        await asyncio.sleep(1.5)
        await coffin_msg.edit(content="```ansi\n[HỆ THỐNG] Số lượng quan tài: 11.\n```")
        await asyncio.sleep(1.2)
        await coffin_msg.edit(content="```ansi\n[HỆ THỐNG] Số lượng quan tài: 10.\n```")
        await channel.send(content="*…Nắp thứ mười một nằm khuất ở cuối hàng, không khắc tên.*")

    elif kind == "well_messages":
        mv = _ModalButtonView("Thả lời nhắn xuống giếng", "Lời nhắn xuống giếng", "Gửi cho người chưa sinh ra", "Viết một câu...", timeout=25.0)
        await channel.send(content=sc["act3_prompt"], view=mv)
        await mv.done_event.wait()
        await channel.send(content="```ansi\n[HỆ THỐNG] ...Giếng im lặng.\n```")
        await asyncio.sleep(3.5)
        if mv.entries:
            echoed = "\n".join(reversed(mv.entries))
            await channel.send(content=f"*Vọng lại từ đáy giếng (theo thứ tự ngược):*\n{echoed}")
        else:
            await channel.send(content="*Vọng lại từ đáy giếng: chỉ có tiếng nước.*")

    # HỒI 4 · Vỡ
    await asyncio.sleep(1.5)
    await channel.send(content="### Hồi 4 · Vỡ")
    if chapter_idx == 2:
        mv = _ModalButtonView("Kể món ăn sáng nay", "Bữa sáng hôm nay", "Sáng nay bạn ăn gì?", "Bánh mì, phở, cơm...", timeout=25.0)
        await channel.send(content=sc["act4_prompt"], view=mv)
        await mv.done_event.wait()
        if mv.entries:
            await channel.send(content="Lá bùa cuối tự rơi:\n" + "\n".join(mv.entries))
        else:
            await channel.send(content="*Lá bùa cuối tự rơi trong im lặng.*")
    elif chapter_idx == 4:
        await channel.send(content=sc["act4_prompt"])
        await asyncio.sleep(4.0)
        v = _SimpleChoiceView([("sit", "Ngồi cạnh cô.")], timeout=30.0)
        await channel.send(content="*(Một nút duy nhất xuất hiện)*", view=v)
        await v.done_event.wait()
        await channel.send(content="*Bạn ngồi xuống bên cạnh cô. Không ai nói gì thêm.*")
    elif chapter_idx == 7:
        sv = _StandBesideView(timeout=12.0)
        await channel.send(content=sc["act4_prompt"], view=sv)
        await sv.done_event.wait()
        await channel.send(content=f"*{len(sv.supporters)} người đứng cạnh. Viên đạn thứ bảy không nổ.*")
    elif chapter_idx == 8:
        bv = _ButterflyView(timeout=15.0)
        await channel.send(content=sc["act4_prompt"], view=bv)
        await bv.done_event.wait()
        await channel.send(content=f"🦋 *{max(1, bv.count)} cánh bướm trắng bay qua màn hình.*")
    elif sc.get("act4_options"):
        opts = [(k, lbl) for k, lbl, _ in sc["act4_options"]]
        picked, _ = await run_poll(channel, sc["act4_prompt"], opts, allowed_voters=members, timeout=30.0, tag=f"b{chapter_idx}_a4")
        if picked:
            line = next(r for k, _, r in sc["act4_options"] if k == picked)
            await channel.send(content=line)

    # HỒI 5 · Tiễn biệt (5 nút giống hệt nhau)
    await asyncio.sleep(1.5)
    await channel.send(content="### Hồi 5 · Tiễn biệt")
    fw = FarewellFiveButtonsView(sc["farewell_label"], f"b{chapter_idx}", timeout=25.0)
    await channel.send(content="*Một khoảnh khắc im lặng…*", view=fw)
    await fw.done_event.wait()
    await asyncio.sleep(1.2)
    await send_media_beat(channel, sc["act5_media"])


async def play_floor20_finale(channel: discord.abc.Messageable, *, true_ending: bool = False) -> None:
    """Phân cảnh kết thúc điện ảnh: Cái chết Huyết Vụ → 5 nút giống nhau → Giờ tan ca → END."""
    await send_media_beat(channel, {
        "slot": "f20_kali_death", "label": "VIDEO · 45 giây",
        "text": "*Tắt hết âm thanh ở nhát chém. Sau đó là tiếng thở, tiếng tách vỡ, và giọng Kali rất nhỏ:*\n**“Cửa… còn đóng không?”**",
    })
    fw_kali = FarewellFiveButtonsView("Còn. Chị nghỉ đi.", "kali_end", timeout=30.0)
    await channel.send(content="*…*", view=fw_kali)
    await fw_kali.done_event.wait()
    await asyncio.sleep(3.0)

    await send_media_beat(channel, {
        "slot": "f20_scalpel", "label": "VIDEO · 20 giây",
        "text": "*Dao mổ phản chiếu gương mặt A. Anh quay đi. Ống kính chuyển sang người chơi.*",
    })
    if true_ending:
        await play_beats(channel, CN.SHIFT_END_BEATS)
        fw_mira = FarewellFiveButtonsView("Tạm biệt, Mira.", "mira_end", timeout=40.0)
        await channel.send(content="*Mira tự gạch tên mình…*", view=fw_mira)
        await fw_mira.done_event.wait()
        await play_beats(channel, CN.SHIFT_END_OUTRO_BEATS)
