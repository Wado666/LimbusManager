"""cogs/sword_path_god.py — giao diện CẤP 7 "THẦN CẤP" (Ngai Vàng) cho trang 🗡️ Kiếm Đạo.

Cũng như cogs/sword_path.py: KHÔNG có lệnh, KHÔNG có Cog/setup(), KHÔNG nạp qua load_extension.
Chỉ chứa Embed + View + vài hàm thuần dựng chữ. cogs/sword_path.py import và gọi:
    god_fields(bot, summary)        -> các field thêm vào build_sword_embed (Cấp 6 trở lên)
    open_throne(interaction, home)  -> mở bảng Ngai Vàng từ nút "👑 Ngai Vàng" của SwordPathHomeView
    announce_duel_result(ch, bot, winner_id, res) -> báo công khai sau trận KO (gọi từ cog đấu)
    announce_text(res, winner_id)   -> thông báo khi record_duel_win trả god_promoted / god_deposed
    seated_text(seated)             -> thông báo cho kết quả fill_god_seats / step_down_god / declare_god_death
Logic thật nằm ở core/sword_path.py (god_status, list_god_seats, ...). File này chỉ là Discord I/O.
"""
from __future__ import annotations

import asyncio

import discord

from config import COLOR_EQUIP
from core import sword_path as swp
from core.storage import save_state
from data import sword_path as sp
from data import sword_path_stage7 as s7

_REASON_TEXT: dict[str, str] = {
    "not_god": "Bạn không đang ngồi trên ngai nào.",
    "no_abdication": "Lưu phái của bạn không có chuyện nhường ngôi.",
    "bad_reason": "Lý do không hợp lệ.",
    "no_successor_record": "Người này chưa bước vào Kiếm Đạo.",
    "cannot_designate": "Lưu phái của bạn không có lễ chỉ định kế vị.",
    "no_grantee": "Người được nhường chưa bước vào Kiếm Đạo.",
    "wrong_school": "Người này không phải Bắc Thánh nên không thể nhận danh hiệu Bắc Thần.",
    "not_approved_or_max": "Chưa đủ đồng thuận, hoặc số ghế Bắc Thần đã chạm trần.",
    "god_duel_cooldown": "Bạn vừa thất bại trong Tranh Danh Thần, cần đợi thêm.",
}

_BLOCKER_HINT: dict[str, str] = {
    "declined": "Bạn đang từ chối danh hiệu Thánh — ngai vàng không nhìn tới người chối bỏ chính mình.",
    "xp": "Con đường Thánh Cấp của bạn vẫn chưa chạm tới đỉnh.",
    "arts": "Những bí kỹ của lưu phái vẫn chưa thấm hẳn vào xương tuỷ.",
}


def _school_name(school: str | None) -> str:
    return s7.SCHOOL_TITLES_S7.get(school or "", school or "?")


def seat_label(school: str, ordinal: int | None) -> str:
    """'Bắc Thần Đệ Nhị' / 'Kiếm Thần'."""
    name = _school_name(school)
    if school in s7.ORDINAL_SCHOOLS and ordinal:
        return f"{name} {s7.ordinal_name(ordinal) or f'Đệ {ordinal}'}"
    return name


def _fmt_wait(sec: float) -> str:
    sec = max(0, int(sec))
    if sec >= 86400:
        return f"{sec // 86400} ngày {(sec % 86400) // 3600} giờ"
    if sec >= 3600:
        return f"{sec // 3600} giờ {(sec % 3600) // 60} phút"
    return f"{max(1, sec // 60)} phút"


def _reason(res: dict) -> str:
    return _REASON_TEXT.get(res.get("reason", ""), f"Không thực hiện được ({res.get('reason', 'lỗi')}).")


# ---------------------------------------------------------------- dựng chữ
def throne_embed(bot) -> discord.Embed:
    """Bảng Ngai Vàng: ai đang giữ ghế nào."""
    seats = swp.list_god_seats(bot)
    state = swp._god_state(bot)
    embed = discord.Embed(title="👑 Ngai Vàng", color=COLOR_EQUIP,
                          description="Những kẻ đứng trên đỉnh của từng lưu phái.")
    for school in sp.SWORD_SCHOOL_KEYS:
        cap = s7.seat_capacity(state, school)
        lines = [f"**{seat_label(school, s.get('ordinal'))}** — <@{s['user_id']}>" for s in seats.get(school, [])]
        empty = cap - len(lines)
        if empty > 0:
            lines += ["*(ghế trống)*"] * empty
        vac = (state.get("vacancies") or {}).get(school)
        if vac and not seats.get(school):
            lines.append("⏳ Ngai đang chờ người kế tục.")
        embed.add_field(name=f"🏯 {sp.SWORD_SCHOOLS[school]['name']}", value="\n".join(lines)[:1024] or "—", inline=False)
    return embed


def god_fields(bot, summary: dict | None) -> list[tuple[str, str, bool]]:
    """Field thêm cho build_sword_embed (chỉ Cấp 6 trở lên). Không bao giờ lộ số — chỉ gợi ý mơ hồ."""
    g = (summary or {}).get("god")
    if not g:
        return []
    school = g.get("school")
    if g.get("god"):
        label = seat_label(school, g.get("ordinal"))
        txt = f"Bạn đang ngồi trên ngai **{label}**."
        if g.get("can_designate"):
            txt += "\nBạn có thể chỉ định người kế vị hoặc thoái vị."
        if g.get("can_grant"):
            txt += "\nBạn có thể nhường danh hiệu cho một Bắc Thánh hoặc cùng các Bắc Thần khác mở thêm ghế."
        return [("👑 Ngai Vàng", txt, False)]
    lines: list[str] = []
    if g.get("candidate"):
        if g.get("can_title_match"):
            lines.append("Ngai vàng đã để mắt tới bạn. Hạ gục (KO) một vị thần cùng lưu phái để giành chỗ của họ.")
        else:
            lines.append("Bạn đã đủ tư cách. Ngai sẽ mở ra khi vị thần đương nhiệm qua đời hoặc thoái vị.")
        if g.get("seats_left"):
            lines.append("Ngai của lưu phái bạn hiện còn chỗ trống.")
    else:
        lines += [_BLOCKER_HINT[b] for b in g.get("blockers", []) if b in _BLOCKER_HINT]
    if g.get("cooldown"):
        lines.append(f"⏳ Bạn vừa bại trận Tranh Danh, còn khoảng **{_fmt_wait(g['cooldown'])}**.")
    if not lines:
        return []
    return [("👑 Con Đường Tới Ngai", "\n".join(lines)[:1024], False)]


def announce_text(res: dict | None, winner_id: int | None = None) -> str | None:
    """Từ kết quả record_duel_win (god_promoted / god_deposed). winner_id: id người thắng (caller đã biết)."""
    res = res or {}
    if not res.get("god_promoted"):
        return None
    school = res.get("god_school")
    who = f"<@{winner_id}>" if winner_id else "Một kiếm sĩ"
    text = f"👑 {who} đã giành ngai **{seat_label(school, res.get('god_ordinal'))}**!"
    if res.get("god_deposed"):
        text += f"\n<@{res['god_deposed']}> đã bị truất khỏi ngai."
    return text


def seated_text(seated: list[dict] | None) -> str | None:
    """Từ kết quả fill_god_seats (hoặc khoá 'seated' của step_down_god / declare_god_death)."""
    if not seated:
        return None
    lines = []
    for s in seated:
        how = {s7.PATH_CEREMONY: "qua lễ kế vị", s7.PATH_FIRST_SAINT: "với tư cách Kiếm Thánh đầu tiên"}.get(s.get("path"), "")
        lines.append(f"👑 <@{s['user_id']}> đã lên ngai **{seat_label(s['school'], s.get('ordinal'))}** {how}".strip())
    return "\n".join(lines)


# ---------------------------------------------------------------- view
class _GodView(discord.ui.View):
    def __init__(self, owner: discord.abc.User, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.owner = owner

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("Đây không phải bảng của bạn.", ephemeral=True)
            return False
        return True


class ThroneView(_GodView):
    def __init__(self, home, owner: discord.abc.User):
        super().__init__(owner)
        self.home = home
        self.bot = home.bot
        self.class_key = home.class_key
        self._sync()

    def _status(self) -> dict:
        return swp.god_status(self.bot, self.owner.id, self.class_key)

    def _sync(self):
        g = self._status()
        self.btn_challenge.disabled = not (g.get("candidate") and g.get("can_title_match")) or bool(g.get("cooldown"))
        self.btn_designate.disabled = not g.get("can_designate")
        self.btn_abdicate.disabled = not g.get("can_designate")
        self.btn_grant.disabled = not g.get("can_grant")
        self.btn_expand.disabled = not g.get("can_grant")

    async def _refresh(self, interaction: discord.Interaction, note: str | None = None):
        self._sync()
        embed = throne_embed(self.bot)
        if note:
            embed.add_field(name="📣 Vừa xong", value=note[:1000], inline=False)
        if interaction.response.is_done():
            await interaction.edit_original_response(embed=embed, view=self)
        else:
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Thách Đấu Thần", emoji="⚔️", style=discord.ButtonStyle.danger, row=0)
    async def btn_challenge(self, interaction: discord.Interaction, button: discord.ui.Button):
        opps = swp.list_god_opponents(self.bot, self.owner.id, self.class_key)
        if not opps:
            await interaction.response.send_message("Hiện không có vị thần nào bạn có thể thách đấu.", ephemeral=True)
            return
        lines = [f"• **{seat_label(o['school'], o.get('ordinal'))}** — <@{o['user_id']}>" for o in opps]
        lines.append("\nHãy giao đấu PvP với họ và **hạ gục (KO)** — đầu hàng không được tính. "
                     "Thần đương nhiệm không được từ chối trận Tranh Danh hợp lệ.")
        await interaction.response.send_message("\n".join(lines)[:1900], ephemeral=True)

    @discord.ui.button(label="Chỉ Định Kế Vị", emoji="📜", style=discord.ButtonStyle.primary, row=0)
    async def btn_designate(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Chọn người bạn muốn chỉ định kế vị:", ephemeral=True,
                                                view=_PickUserView(self, "designate"))

    @discord.ui.button(label="Nhường Danh Hiệu", emoji="🎁", style=discord.ButtonStyle.primary, row=0)
    async def btn_grant(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Chọn Bắc Thánh nhận danh hiệu (bạn vẫn giữ ghế):", ephemeral=True,
                                                view=_PickUserView(self, "grant"))

    @discord.ui.button(label="Mở Thêm Ghế", emoji="➕", style=discord.ButtonStyle.secondary, row=1)
    async def btn_expand(self, interaction: discord.Interaction, button: discord.ui.Button):
        north = [s["user_id"] for s in swp.list_god_seats(self.bot).get(s7.NORTH_SCHOOL, [])]
        if self.owner.id not in north:
            await interaction.response.send_message(f"❌ {_REASON_TEXT['not_god']}", ephemeral=True)
            return
        vote = _ExpandVote(self.bot, north, self.owner.id)
        await interaction.response.send_message(vote.prompt(), view=vote)
        vote.message = await interaction.original_response()
        if vote.approved >= set(north):    # chỉ có một Bắc Thần: tự đủ đồng thuận
            await vote.finish()

    @discord.ui.button(label="Thoái Vị", emoji="🕊️", style=discord.ButtonStyle.secondary, row=1)
    async def btn_abdicate(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Thoái vị là rời ngai vĩnh viễn. Bạn chắc chứ?", ephemeral=True,
                                                view=_ConfirmAbdicate(self))

    @discord.ui.button(label="Làm Mới", emoji="🔄", style=discord.ButtonStyle.secondary, row=1)
    async def btn_refresh(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._refresh(interaction)

    @discord.ui.button(label="Quay Lại", emoji="↩️", style=discord.ButtonStyle.secondary, row=2)
    async def btn_back(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.home.render(interaction)


class _PickUserView(_GodView):
    def __init__(self, throne: ThroneView, mode: str):
        super().__init__(throne.owner, timeout=120)
        self.throne, self.mode = throne, mode
        sel = discord.ui.UserSelect(placeholder="Chọn người chơi…", min_values=1, max_values=1)
        sel.callback = self._on_pick
        self.add_item(sel)

    async def _on_pick(self, interaction: discord.Interaction):
        target = self.children[0].values[0]
        bot, uid = self.throne.bot, self.throne.owner.id
        if target.id == uid or getattr(target, "bot", False):
            await interaction.response.edit_message(content="❌ Hãy chọn một người chơi khác.", view=None)
            return
        if self.mode == "designate":
            res = swp.designate_god_successor(bot, uid, target.id)
            msg = f"📜 Bạn đã chỉ định <@{target.id}> làm người kế vị." if res.get("ok") else f"❌ {_reason(res)}"
        else:
            res = swp.grant_north_title(bot, uid, target.id)
            msg = (f"🎁 <@{target.id}> đã trở thành **{seat_label(s7.NORTH_SCHOOL, res.get('ordinal'))}**."
                   if res.get("ok") else f"❌ {_reason(res)}")
        if res.get("ok"):
            save_state(bot)
        await interaction.response.edit_message(content=msg, view=None)
        if res.get("ok") and self.mode == "grant" and interaction.channel:
            await interaction.channel.send(f"👑 <@{uid}> đã nhường danh hiệu **{seat_label(s7.NORTH_SCHOOL, res.get('ordinal'))}** cho <@{target.id}>!")


class _ConfirmAbdicate(_GodView):
    def __init__(self, throne: ThroneView):
        super().__init__(throne.owner, timeout=60)
        self.throne = throne

    @discord.ui.button(label="Thoái Vị", emoji="🕊️", style=discord.ButtonStyle.danger)
    async def yes(self, interaction: discord.Interaction, button: discord.ui.Button):
        bot = self.throne.bot
        res = swp.step_down_god(bot, self.owner.id, "abdicate")
        if not res.get("ok"):
            await interaction.response.edit_message(content=f"❌ {_reason(res)}", view=None)
            return
        save_state(bot)
        await interaction.response.edit_message(content="🕊️ Bạn đã rời ngai.", view=None)
        text = f"🕊️ <@{self.owner.id}> đã thoái vị."
        extra = seated_text(res.get("seated"))
        if interaction.channel:
            await interaction.channel.send(text + (f"\n{extra}" if extra else ""))

    @discord.ui.button(label="Huỷ", style=discord.ButtonStyle.secondary)
    async def no(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Đã huỷ.", view=None)


class _ExpandVote(discord.ui.View):
    """Mở thêm ghế Bắc Thần: cần TẤT CẢ Bắc Thần đương nhiệm bấm Đồng Ý (người khởi xướng tính sẵn)."""

    def __init__(self, bot, north_ids: list[int], starter_id: int):
        super().__init__(timeout=600)
        self.bot, self.north, self.approved = bot, set(north_ids), {starter_id}
        self.message: discord.Message | None = None
        self._done = False

    def prompt(self) -> str:
        left = [f"<@{u}>" for u in self.north - self.approved]
        return ("➕ **Đề nghị mở thêm ghế Bắc Thần.** Cần mọi Bắc Thần đồng ý.\n"
                + (f"Đang chờ: {', '.join(left)}" if left else "Đã đủ đồng thuận."))

    async def finish(self):
        if self._done:
            return
        self._done = True
        res = swp.expand_north_seats(self.bot, list(self.approved))
        if res.get("ok"):
            save_state(self.bot)
            text = f"➕ Ghế Bắc Thần được mở thêm. Tổng số ghế: **{res['north_cap']}**."
        else:
            text = f"❌ {_reason(res)}"
        self.stop()
        if self.message:
            await self.message.edit(content=text, view=None)

    @discord.ui.button(label="Đồng Ý", emoji="✅", style=discord.ButtonStyle.success)
    async def agree(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in self.north:
            await interaction.response.send_message("Chỉ các Bắc Thần mới có quyền bỏ phiếu.", ephemeral=True)
            return
        self.approved.add(interaction.user.id)
        if self.approved >= self.north:
            await interaction.response.defer()
            await self.finish()
        else:
            await interaction.response.edit_message(content=self.prompt(), view=self)

    async def on_timeout(self):
        if self.message and not self._done:
            self._done = True
            try:
                await self.message.edit(content="⌛ Đề nghị mở thêm ghế đã hết hạn.", view=None)
            except discord.HTTPException:
                pass


async def open_throne(interaction: discord.Interaction, home) -> None:
    """Gọi từ nút '👑 Ngai Vàng' của SwordPathHomeView (home = view đó)."""
    view = ThroneView(home, home.owner)
    await interaction.response.edit_message(embed=throne_embed(home.bot), view=view)


async def announce_duel_result(channel, bot, winner_id: int, res: dict | None) -> None:
    """Báo công khai kết quả swp.record_duel_win / personal_skill_duel.record_duel_outcome sau một trận KO thật:
    khung phong Siêu / Vương / Thánh, ghế thần mới / bị truất, Thánh lên ngai, đặc cách đang chờ duyệt.
    Không tự save_state — caller save TRƯỚC khi gọi. Mọi lỗi hiển thị chỉ nuốt, không ảnh hưởng trận đấu."""
    if not res or channel is None:
        return
    try:
        from cogs import sword_path as sw_cog            # import trễ: tránh vòng import
        from data import sword_train_story as story
        frames: list[dict] = []
        if res.get("promoted") and res.get("promotion_path") == "duel_champion":
            frames += sw_cog._promotion_frames(bot, winner_id, res.get("class_key"))
        if res.get("king_promoted"):
            rec = swp.get_record(bot, winner_id, create=False) or {}
            ck = res.get("king_class_key")
            cs = (rec.get("classes") or {}).get(ck) or {}
            frames += story.build_king_promotion_story(school_key=cs.get("school"),
                                                       class_name=sw_cog._short_name(ck) if ck else None)
        if res.get("saint_promoted"):
            frames += sw_cog.saint_promotion_frames(bot, winner_id, res.get("saint_class_key"))

        lines: list[str] = []
        if res.get("newly_pending"):
            lines.append(f"⏳ <@{winner_id}> đã hạ đủ đối thủ — đang chờ một Kiếm Sĩ cấp cao nhất duyệt đặc cách.")
        god_text = announce_text(res, winner_id)
        if god_text:
            lines.append(god_text)
        seated = seated_text(res.get("god_seated"))
        if seated:
            lines.append(seated)
        if res.get("reason") == "god_duel_cooldown":
            lines.append(f"⏳ <@{winner_id}> vừa bại trận Tranh Danh Thần, chưa thể thách đấu thần lúc này.")

        mentions = discord.AllowedMentions(users=True)
        msg = None
        for i, f in enumerate(frames):
            embed = discord.Embed(title=f.get("title"), description=f.get("description"), color=COLOR_EQUIP)
            if msg is None:
                msg = await channel.send(content=f"<@{winner_id}>", embed=embed, allowed_mentions=mentions)
            else:
                await asyncio.sleep(2.0)
                await msg.edit(embed=embed)
        if lines:
            await channel.send("\n".join(lines)[:1900], allowed_mentions=mentions)
    except discord.HTTPException:
        pass
    except Exception:
        import logging
        logging.getLogger(__name__).exception("[sword_path_god] không báo được kết quả đấu uid=%s", winner_id)
