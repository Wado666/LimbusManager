"""cogs/magic_path.py — GIAO DIỆN "Ma Thuật" trong Hồn Thư (song song cogs/sword_path.py · Kiếm Đạo).

KHÔNG thêm lệnh nào: mở qua Hồn Thư (/hon_thu -> menu "Ma Thuật"), y như Trang Bị / Kiếm Đạo.
cogs/soul_book.py gọi open_magic_path(interaction, bot, owner, return_view=..., return_embed=...).

Trang gồm: chọn lớp vũ khí phép (trường phái) · chọn phép tập trung · chọn trụ cột công sức · Luyện Tập ·
Nguồn học (tự luyện / thầy / giáo án người chơi) · Đúc Kết Giáo Án · Tự Luyện (auto, xem cogs/magic_autotrain.py).
Không có chọn lưu phái: Ma Thuật Sơ Cấp không có lưu phái riêng.

CẤP 2 (Ma Thuật Trung Cấp): nút "Cấp 1/Cấp 2" chuyển trang. Cấp 2 mở khi lớp đang chọn đã s1_complete; hệ thống luyện
y hệt Cấp 1 (cùng 4 trụ cột, nguồn học, đúc kết giáo án). Trang Cấp 2 đọc rec["spells2"], cs["s2_xp"], cs["s2_complete"]
trực tiếp từ bản ghi; việc luyện gọi mpc.try_train(..., stage=2) — core cần hỗ trợ tham số này (xem ghi chú bàn giao).
"""
from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands

from config import COLOR_EQUIP
from core import goll
from core import magic_path as mpc
from core.storage import save_state
from data import magic_path as mp
from data import magic_train_story as story

log = logging.getLogger(__name__)

_REASON_TEXT = {
    "bad_class": "Lớp vũ khí này không thuộc Con Đường Ma Thuật.",
    "cooldown": "Bạn vừa luyện xong — hãy chờ một chút.",
    "not_enough_mana": "Không đủ Mana để luyện (mỗi buổi tốn một phần Mana tối đa) — đợi Mana hồi rồi luyện tiếp.",
    "no_effort": "Hãy chọn ít nhất 1 trụ cột để dồn công sức (tự luyện).",
    "not_started": "Bạn chưa bắt đầu luyện lớp này.",
    "switch_cooldown": "Mới đổi nguồn học chưa lâu — chờ thêm rồi hãy đổi.",
    "teacher_stage": "Thầy này chưa dạy nổi cấp đang luyện.",
    "switch_too_soon": "Cần luyện thêm vài buổi với nguồn hiện tại trước khi đổi.",
    "unknown_teacher": "Không tìm thấy thầy này.",
    "wrong_class": "Thầy này không thạo lớp vũ khí đang chọn.",
    "level_too_low": "Level của bạn chưa đủ để được thầy nhận.",
    "low_affinity": "Thiện cảm với người này chưa đủ.",
    "no_money": "Bạn không đủ Goll để đóng học phí.",
    "plan_unavailable": "Giáo án này không còn khả dụng (chưa đủ độ chín hoặc đã bị xoá).",
    "mentor_full": "Người này đã nhận đủ học trò.",
    "self_mentor": "Không thể học giáo án của chính mình.",
    "bad_kind": "Nguồn học không hợp lệ.",
    "s1_incomplete": "Cần hoàn tất Ma Thuật Sơ Cấp ở lớp này trước khi luyện Trung Cấp.",
    "spell_prereq": "Phép trung cấp này cần phép sơ cấp cùng hệ đã niệm được làm nền.",
}


# ------------------------------------------------------------------
# tiện ích hiển thị
# ------------------------------------------------------------------
def class_name(ck: str) -> str:
    try:
        from data.weapons import WEAPON_CLASSES
        return WEAPON_CLASSES[ck]["display_name"]
    except Exception:
        return ck


def short_name(ck: str) -> str:
    return class_name(ck)


def _bar(v: float, mx: float, width: int = 10) -> str:
    n = int(round(width * max(0.0, min(1.0, v / mx if mx else 0.0))))
    return "▰" * n + "▱" * (width - n)


def _source_label(cs: dict, stage: int = 1) -> str:
    src = mpc.source_of(cs, stage) or {"kind": "self"}
    if src.get("kind") == "npc":
        return f"🧑‍🏫 {mp.TEACHERS.get(src.get('key'), {}).get('name', 'Thầy')}"
    if src.get("kind") == "player":
        return f"📜 {(src.get('plan') or {}).get('name', 'Giáo án người chơi')}"
    return "🧍 Tự luyện"


def _stage2_embed_parts(bot, uid, rec, ck, cs):
    """(lines_class, lines_spell, milestones) cho trang Cấp 2 — đọc bản ghi; chỉ gọi core để biết phép nào bị khoá hệ."""
    lines = []
    for k in mp.MAGIC_PATH_CLASSES:
        c = rec["classes"].get(k) or {}
        mark = "▶️ " if k == ck else ""
        if not c.get("s1_complete"):
            lines.append(f"{mark}{class_name(k)} — 🔒 *cần hoàn tất Ma Thuật Sơ Cấp*")
            continue
        xp = float(c.get("s2_xp", 0.0))
        done = " ✅" if c.get("s2_complete") else ""
        lines.append(f"{mark}{class_name(k)} — {_bar(xp, mp.STAGE2_XP_REQUIRED)} {xp:.0f}/{mp.STAGE2_XP_REQUIRED:.0f}{done}")
    s1 = rec.get("spells") or {}
    s2 = rec.get("spells2") or {}
    sp_lines = []
    for k, s in mp.S2_SPELLS.items():
        v = float(s2.get(k, 0.0))
        if v < mp.SPELL2_CAST_AT and mpc._locked2(bot, uid, k):   # khác hệ nguyên tố đã thức tỉnh -> khoá cứng, không bắt buộc
            sp_lines.append(f"🚫 {s['emoji']} ~~{s['name']}~~ *(khác hệ nguyên tố của bạn)*")
            continue
        if not mp.s2_prereq_met(k, s1) and v < mp.SPELL2_CAST_AT:
            base = mp.S1_SPELLS.get(s.get("prereq"), {}).get("name", "phép nền")
            sp_lines.append(f"🔒 {s['emoji']} {s['name']} *(cần {base} ≥ {mp.SPELL_CAST_AT:.0f}%)*")
            continue
        tag = "✅" if v >= mp.SPELL2_MAX else ("🔓" if v >= mp.SPELL2_CAST_AT else "🔒")
        up = " ⬆️" if s.get("upgrade_of") else ""
        sp_lines.append(f"{tag} {s['emoji']} **{s['name']}**{up} {_bar(v, mp.SPELL2_MAX, 8)} {v:.0f}%")
    ms = []
    pr = rec.get("prodigy")
    ms.append("🌠 Thần Đồng: " + (f"**{mp.PRODIGY_TITLE_NAME}**" if pr else "*chưa*"))
    munen = any(float(v) >= mp.MUNEN_AT for v in s2.values())
    ms.append("🤫 Vô niệm: " + ("đã đạt" if munen else f"*chưa (cần một phép ≥ {mp.MUNEN_AT:.0f}%)*"))
    return lines, sp_lines, ms


def build_home_embed(bot, owner: discord.abc.User, ck: str, stage: int = 1) -> discord.Embed:
    uid = owner.id
    rec = mpc.get_record(bot, uid, create=True)
    cs = rec["classes"].get(ck)
    if stage >= 2:
        return _build_home_embed_s2(bot, owner, ck, rec, cs)
    st = mp.get_stage(1)
    emb = discord.Embed(title="🔮 Ma Thuật — Con Đường Pháp Sư", description=f"**{st['name']}** · {st['form_name']}\n{st['description']}",
                        color=COLOR_EQUIP)
    t = mp.TALENTS[rec["talent"]]
    style = mpc.sp.LEARNER_STYLES[rec["learner_style"]]
    emb.add_field(name="🌟 Thiên Phú Ma Thuật", value=f"**{t['name']}** — {t['description']}", inline=False)
    emb.add_field(name="🧠 Kiểu Học", value=f"**{style['name']}** — {style['description']}", inline=False)

    lines = []
    for k in mp.MAGIC_PATH_CLASSES:
        c = rec["classes"].get(k)
        mark = "▶️ " if k == ck else ""
        if c:
            done = " ✅" if c.get("s1_complete") else ""
            lines.append(f"{mark}{class_name(k)} — {_bar(c['xp'], mp.STAGE1_XP_REQUIRED)} {c['xp']:.0f}/{mp.STAGE1_XP_REQUIRED:.0f}{done}")
        else:
            lines.append(f"{mark}{class_name(k)} — *chưa luyện*")
    emb.add_field(name="🪜 Cấp 1 theo lớp vũ khí phép", value="\n".join(lines), inline=False)

    sp_lines = []
    for k, s in mp.S1_SPELLS.items():
        v = mpc.spell_progress(rec, k)
        if mpc.spell_locked(bot, uid, k):   # phép tấn công khác hệ nguyên tố đã thức tỉnh -> khoá cứng
            sp_lines.append(f"🚫 {s['emoji']} ~~{s['name']}~~ *(khác hệ nguyên tố của bạn)*")
            continue
        tag = "✅" if v >= mp.SPELL_MAX else ("🔓" if v >= mp.SPELL_CAST_AT else "🔒")
        sp_lines.append(f"{tag} {s['emoji']} **{s['name']}** {_bar(v, mp.SPELL_MAX, 8)} {v:.0f}%")
    emb.add_field(name=f"📖 Phép Sơ Cấp (cần niệm được {mp.S1_MIN_SPELLS_CAST})", value="\n".join(sp_lines), inline=False)

    ms = []
    fc = rec.get("first_cast")
    ms.append("✨ Phép đầu tiên: " + ("đã niệm được" if fc else "*chưa*"))
    g = rec.get("staff_gift")
    if g:
        ms.append("🪄 Gậy phép: đã nhận" + (" (lễ bù muộn)" if g.get("how") == "makeup" else ""))
    elif fc and rec.get("self_taught"):
        ms.append("🪄 Gậy phép: *chưa ai nhớ tới…*")
    elif fc:
        ms.append("🪄 Gậy phép: *chờ một người thầy chứng kiến*")
    else:
        ms.append("🪄 Gậy phép: *chưa tới lúc*")
    ms.append(f"🔮 Ma lực tối đa cộng thêm: **+{mpc.mana_bonus(bot, uid):.0f}**")
    emb.add_field(name="🎯 Cột Mốc", value="\n".join(ms), inline=False)

    if cs:
        info = mpc.analyze(bot, uid, ck)
        auto = cs.get("autotrain")
        body = [f"Nguồn học: **{_source_label(cs, 1)}**", f"Số buổi đã luyện: **{cs.get('sessions', 0)}**"]
        if auto:
            body.append(f"🤖 Tự luyện: **bật** ({auto.get('style')}) · {auto.get('runs', 0)} buổi")
        if info.get("verdict"):
            body.append(info["verdict"])
        if info.get("hint"):
            body.append(info["hint"])
        emb.add_field(name=f"📋 {class_name(ck)}", value="\n".join(body), inline=False)
    emb.set_footer(text="Gậy phép chỉ là dấu mốc — không có gậy bạn vẫn niệm được. Không có lưu phái riêng.")
    return emb


def _build_home_embed_s2(bot, owner, ck, rec, cs) -> discord.Embed:
    uid = owner.id
    st = mp.get_stage(2)
    emb = discord.Embed(title="🔥 Ma Thuật Trung Cấp — Con Đường Pháp Sư",
                        description=f"**{st['name']}** · {st['form_name']}\n{st['description']}", color=COLOR_EQUIP)
    t = mp.TALENTS[rec["talent"]]
    style = mpc.sp.LEARNER_STYLES[rec["learner_style"]]
    emb.add_field(name="🌟 Thiên Phú Ma Thuật", value=f"**{t['name']}** — {t['description']}", inline=False)
    emb.add_field(name="🧠 Kiểu Học", value=f"**{style['name']}** — {style['description']}", inline=False)
    cls_lines, sp_lines, ms = _stage2_embed_parts(bot, uid, rec, ck, cs)
    emb.add_field(name="🪜 Cấp 2 theo lớp vũ khí phép", value="\n".join(cls_lines), inline=False)
    emb.add_field(name=f"📖 Phép Trung Cấp (cần niệm được {mpc.s2_required_count(bot, uid, rec)})", value="\n".join(sp_lines), inline=False)
    ms.append(f"🔮 Ma lực tối đa cộng thêm: **+{mpc.mana_bonus(bot, uid):.0f}** (trần {mp.mana_bonus_cap(True):.0f})")
    emb.add_field(name="🎯 Cột Mốc", value="\n".join(ms), inline=False)
    if cs:
        body = [f"Nguồn học (riêng Cấp 2): **{_source_label(cs, 2)}**", f"Số buổi đã luyện: **{cs.get('s2_sessions', 0)}**"]
        emb.add_field(name=f"📋 {class_name(ck)}", value="\n".join(body), inline=False)
    hints = "\n".join(f"• **{mp.PILLARS[k]['name']}**: {h}" for k, h in mp.PILLAR_HINTS_S2.items())
    emb.add_field(name="💡 Trụ cột ở Cấp 2", value=hints[:1024], inline=False)
    emb.set_footer(text="⬆️ = nâng cấp phép sơ cấp có sẵn (cùng Skill, khả năng cao hơn). Trị Liệu Trung Cấp chữa được thương nặng mà không cần bác sĩ.")
    return emb


# ------------------------------------------------------------------
# Modal đúc kết giáo án
# ------------------------------------------------------------------
class PlanNameModal(discord.ui.Modal, title="📜 Đúc Kết Giáo Án Ma Thuật"):
    name_in = discord.ui.TextInput(label="Tên giáo án", max_length=40, required=False, placeholder="Giáo Án Ma Thuật")

    def __init__(self, view: "MagicPathHomeView"):
        super().__init__()
        self.home = view

    async def on_submit(self, interaction: discord.Interaction):
        plan = mpc.compile_plan(self.home.bot, self.home.owner.id, self.home.ck, str(self.name_in.value or "").strip() or None)
        if plan is None:
            return await interaction.response.send_message(
                f"❌ Cần luyện ít nhất **{mpc.sp.COMPILE_MIN_SESSIONS}** buổi ở lớp này mới đúc kết được giáo án.", ephemeral=True)
        save_state(self.home.bot)
        await interaction.response.send_message(
            f"📜 Đã đúc kết **{plan['name']}** (độ chín {plan['depth'] * 100:.0f}%). "
            f"Người khác có thể học theo nếu độ chín ≥ {mpc.sp.MENTOR_MIN_DEPTH * 100:.0f}%.", ephemeral=True)
        await self.home.refresh(interaction, via_followup=True)


# ------------------------------------------------------------------
# Chọn nguồn học (ephemeral)
# ------------------------------------------------------------------
class SourceView(discord.ui.View):
    def __init__(self, home: "MagicPathHomeView"):
        super().__init__(timeout=120)
        self.home = home
        bot, uid, ck = home.bot, home.owner.id, home.ck
        opts = [discord.SelectOption(label="Tự luyện", value="self:", emoji="🧍",
                                     description="Giáo án chính là lịch sử luyện thật của bạn")]
        for k, t in mp.TEACHERS.items():
            if ck not in t["classes"] or int(t.get("max_stage", 1)) < getattr(home, "stage", 1):
                continue
            gate = mpc.teacher_gate(bot, uid, k, ck, getattr(home, "stage", 1))
            _st = getattr(home, "stage", 1)
            _lv = max(int(t["min_level"]), int(mp.S2_TEACHER_MIN_LEVEL)) if _st >= 2 else int(t["min_level"])
            _fee = int(t["tuition"] * (mp.S2_TUITION_MULT if _st >= 2 else 1.0))
            desc = f"{_fee} Đồng · Lv{_lv} · {mpc.sp.TEACHING_MODES.get(t['mode'], '')}"[:100]
            opts.append(discord.SelectOption(label=t["name"][:100] + (" 🔒" if gate else ""), value=f"npc:{k}", emoji="🧑‍🏫",
                                             description=desc))
        for author, rec in list(mpc._store(bot).items()):
            plan = ((rec.get("classes") or {}).get(ck) or {}).get("written2" if getattr(home, "stage", 1) >= 2 else "written")
            if plan and int(author) != uid and float(plan.get("depth", 0)) >= mpc.sp.MENTOR_MIN_DEPTH and len(opts) < 25:
                u = bot.get_user(int(author))
                opts.append(discord.SelectOption(label=f"{plan.get('name', 'Giáo án')}"[:90], value=f"player:{author}", emoji="📜",
                                                 description=f"của {u.display_name if u else author} · chín {plan['depth'] * 100:.0f}%"[:100]))
        sel = discord.ui.Select(placeholder="Chọn nguồn học...", options=opts[:25])
        sel.callback = self.on_pick
        self.add_item(sel)

    async def on_pick(self, interaction: discord.Interaction):
        kind, _, key = interaction.data["values"][0].partition(":")
        res = mpc.set_source(self.home.bot, self.home.owner.id, self.home.ck, kind, key or None, stage=self.home.stage)
        if not res["ok"]:
            extra = f" (học phí {res['tuition']} Đồng)" if res.get("tuition") else ""
            if res["reason"] == "switch_cooldown":
                _w = int(res.get("seconds", 0)) + 1
                extra = f" — còn khoảng **{_w // 3600} giờ {(_w % 3600) // 60} phút {_w % 60} giây**" if _w >= 3600 else \
                        f" — còn khoảng **{_w // 60} phút {_w % 60} giây**"
            elif res["reason"] == "switch_too_soon":
                extra = f" — cần luyện thêm **{int(res.get('sessions', 0))}** buổi với nguồn hiện tại"
            return await interaction.response.edit_message(content=f"❌ {_REASON_TEXT.get(res['reason'], res['reason'])}{extra}", view=None)
        save_state(self.home.bot)
        paid = f" Đã đóng học phí **{goll.format_goll(res['tuition'])}**." if res.get("tuition") else ""
        await interaction.response.edit_message(content=f"✅ Đã đổi nguồn học.{paid}", view=None)
        await self.home.refresh(interaction, via_followup=True)


class AutoView(discord.ui.View):
    def __init__(self, home: "MagicPathHomeView"):
        super().__init__(timeout=120)
        self.home = home
        sel = discord.ui.Select(placeholder="Chọn kiểu tự luyện...", options=[
            discord.SelectOption(label="Lặp lại cách luyện lần trước", value="lap", emoji="🔁",
                                 description="Tự luyện: lặp công thức + phép tập trung gần nhất"),
            discord.SelectOption(label="Giáo án chuẩn", value="chuan", emoji="⭐",
                                 description="Rải công sức theo hướng chuẩn của lớp vũ khí"),
            discord.SelectOption(label="Dồn cho đủ phép", value="phep", emoji="📖",
                                 description="Nghiêng về Ngâm Xướng + Hình Dung tới khi đủ phép nền tảng"),
            discord.SelectOption(label="Tắt tự luyện", value="off", emoji="⏹️"),
        ])
        sel.callback = self.on_pick
        self.add_item(sel)

    async def on_pick(self, interaction: discord.Interaction):
        from cogs import magic_autotrain as auto
        val = interaction.data["values"][0]
        if val == "off":
            auto.disable_autotrain(self.home.bot, self.home.owner.id, self.home.ck)
            msg = f"⏹️ Đã tắt tự luyện **{short_name(self.home.ck)}**."
        else:
            _ok, msg = auto.enable_autotrain(self.home.bot, self.home.owner.id, self.home.ck, interaction.channel_id, val,
                                           focus=self.home.focus)
        await interaction.response.edit_message(content=msg, view=None)
        await self.home.refresh(interaction, via_followup=True)


# ------------------------------------------------------------------
# Trang chủ Ma Thuật
# ------------------------------------------------------------------
class MagicPathHomeView(discord.ui.View):
    def __init__(self, bot, owner, ck: str | None = None, return_view=None, return_embed=None):
        super().__init__(timeout=600)
        self.bot, self.owner = bot, owner
        self.return_view, self.return_embed = return_view, return_embed
        self.ck = ck if ck in mp.MAGIC_PATH_CLASSES else mpc.default_class(bot, owner.id)
        self.pillars: list[str] = []
        self.stage = self._default_stage()
        self.focus: str | None = None
        self.message: discord.Message | None = None
        self._busy = False
        self._build_selects()
        self.stage_btn.label = "Về Cấp 1" if self.stage >= 2 else "Sang Cấp 2"
        if return_view is None:
            self.back_btn.disabled = True

    def _default_stage(self) -> int:
        """Cấp 1 viên mãn -> mở thẳng trang Cấp 2; chưa thì ở Cấp 1."""
        cs = mpc.get_class(self.bot, self.owner.id, self.ck) or {}
        return 2 if cs.get("s1_complete") else 1

    # ---- dựng lại 3 dropdown (giữ lựa chọn hiện tại) ----
    def _build_selects(self):
        for item in list(self.children):
            if isinstance(item, discord.ui.Select):
                self.remove_item(item)
        cls = discord.ui.Select(placeholder="🔮 Lớp vũ khí phép (trường phái)", row=0, options=[
            discord.SelectOption(label=class_name(k)[:100], value=k, default=(k == self.ck)) for k in sorted(mp.MAGIC_PATH_CLASSES)])
        cls.callback = self.on_class
        spells = mp.S2_SPELLS if self.stage >= 2 else mp.S1_SPELLS
        if self.focus and self.focus not in spells:
            self.focus = None   # đổi cấp -> phép tập trung cũ không còn hợp lệ
        if self.stage < 2 and self.focus and mpc.spell_locked(self.bot, self.owner.id, self.focus):
            self.focus = None   # phép đã chọn bị khoá theo nguyên tố -> bỏ chọn
        foc = discord.ui.Select(placeholder="📖 Phép tập trung (bỏ trống = tự chọn)", row=1, min_values=0, max_values=1, options=[
            discord.SelectOption(label=s["name"], value=k, emoji=s["emoji"], default=(k == self.focus))
            for k, s in spells.items() if (self.stage >= 2 or not mpc.spell_locked(self.bot, self.owner.id, k))][:25])
        foc.callback = self.on_focus
        pil = discord.ui.Select(placeholder="💪 Trụ cột dồn công sức (chọn 1-4, chia đều)", row=2, min_values=0,
                                max_values=len(mp.PILLARS), options=[
            discord.SelectOption(label=p["name"], value=k, description=p["hint"][:100], default=(k in self.pillars))
            for k, p in mp.PILLARS.items()])
        pil.callback = self.on_pillars
        for it in (cls, foc, pil):
            self.add_item(it)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message("❌ Đây không phải trang Ma Thuật của bạn.", ephemeral=True)
            return False
        return True

    async def refresh(self, interaction: discord.Interaction, via_followup: bool = False):
        """via_followup=True: interaction đã được trả lời (modal/ephemeral) -> sửa thẳng tin nhắn Hồn Thư."""
        self._build_selects()
        self.stage_btn.label = "Về Cấp 1" if self.stage >= 2 else "Sang Cấp 2"
        emb = build_home_embed(self.bot, self.owner, self.ck, self.stage)
        try:
            if via_followup:
                if self.message is not None:
                    await self.message.edit(embed=emb, view=self)
            else:
                await interaction.response.edit_message(embed=emb, view=self)
        except discord.HTTPException:
            log.warning("[magic_path] không refresh được trang", exc_info=True)

    # ---- dropdown ----
    async def on_class(self, interaction: discord.Interaction):
        self.ck = interaction.data["values"][0]
        mpc.start_class(self.bot, self.owner.id, self.ck)
        self.stage = self._default_stage()   # lớp đã viên mãn Cấp 1 -> Cấp 2, chưa -> Cấp 1
        save_state(self.bot)
        await self.refresh(interaction)

    async def on_focus(self, interaction: discord.Interaction):
        vals = interaction.data.get("values") or []
        self.focus = vals[0] if vals else None
        # Đang tự luyện: đổi phép tập trung có hiệu lực ngay từ buổi tự luyện kế tiếp.
        _cs = mpc.get_class(self.bot, self.owner.id, self.ck)
        if _cs and _cs.get("autotrain"):
            _cs["autotrain"]["focus"] = self.focus
            save_state(self.bot)
        await self.refresh(interaction)

    async def on_pillars(self, interaction: discord.Interaction):
        self.pillars = list(interaction.data.get("values") or [])
        await self.refresh(interaction)

    # ---- nút ----
    @discord.ui.button(label="Luyện Tập", emoji="🔮", style=discord.ButtonStyle.success, row=3)
    async def train_btn(self, interaction: discord.Interaction, _b: discord.ui.Button):
        if self._busy:
            return await interaction.response.send_message("⏳ Buổi luyện trước còn đang diễn ra.", ephemeral=True)
        bot, uid, ck = self.bot, self.owner.id, self.ck
        mpc.start_class(bot, uid, ck)
        cs = mpc.get_class(bot, uid, ck)
        effort = mpc.clean_effort({k: 1.0 for k in self.pillars}) if self.pillars else None
        if (mpc.source_of(cs, self.stage) or {"kind": "self"}).get("kind", "self") == "self" and effort is None \
                and mpc.clean_effort(cs.get("last_self_effort")) is None:
            return await interaction.response.send_message(f"❌ {_REASON_TEXT['no_effort']}", ephemeral=True)
        if self.stage >= 2:
            if not cs.get("s1_complete"):
                return await interaction.response.send_message(f"❌ {_REASON_TEXT['s1_incomplete']}", ephemeral=True)
            res = mpc.try_train(bot, uid, ck, effort=effort, focus=self.focus, stage=2)
        else:
            res = mpc.try_train(bot, uid, ck, effort=effort, focus=self.focus)
        if not res["ok"]:
            return await interaction.response.send_message(f"❌ {_REASON_TEXT.get(res['reason'], res['reason'])}", ephemeral=True)
        save_state(bot)
        info = mpc.analyze(bot, uid, ck)
        frames = story.build_train_story(class_name=class_name(ck), res=res, verdict=info.get("verdict"), hint=info.get("hint"),
                                         stage=self.stage)
        self._busy = True
        try:
            await interaction.response.edit_message(embed=_frame_embed(frames[0]), view=None)
            for f in frames[1:]:
                await asyncio.sleep(story.FRAME_DELAY_SECONDS)
                await interaction.edit_original_response(embed=_frame_embed(f))
            await asyncio.sleep(story.FRAME_DELAY_SECONDS)
        except discord.HTTPException:
            log.warning("[magic_path] phát khung luyện lỗi", exc_info=True)
        finally:
            self._busy = False
        if self.stage < 2 and (mpc.get_class(bot, uid, ck) or {}).get("s1_complete"):
            self.stage = 2   # vừa viên mãn Cấp 1 -> chuyển trang sang Cấp 2
        self.stage_btn.label = "Về Cấp 1" if self.stage >= 2 else "Sang Cấp 2"
        self._build_selects()
        try:
            await interaction.edit_original_response(embed=build_home_embed(bot, self.owner, ck, self.stage), view=self)
        except discord.HTTPException:
            pass
        img = mp.pick_train_image((mpc.source_of(cs, self.stage) or {}).get("kind"), res.get("mode"))
        if img:
            try:
                m = await interaction.followup.send(content=img, wait=True)
                await m.delete(delay=mp.TRAIN_IMAGE_SECONDS)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="Nguồn Học", emoji="🧑‍🏫", style=discord.ButtonStyle.primary, row=3)
    async def source_btn(self, interaction: discord.Interaction, _b: discord.ui.Button):
        mpc.start_class(self.bot, self.owner.id, self.ck)
        self.message = interaction.message
        await interaction.response.send_message("Chọn nguồn học (đổi nguồn có ràng buộc & thời gian thích nghi):",
                                                view=SourceView(self), ephemeral=True)

    @discord.ui.button(label="Đúc Kết Giáo Án", emoji="📜", style=discord.ButtonStyle.secondary, row=3)
    async def plan_btn(self, interaction: discord.Interaction, _b: discord.ui.Button):
        self.message = interaction.message
        await interaction.response.send_modal(PlanNameModal(self))

    @discord.ui.button(label="Tự Luyện (Auto)", emoji="🤖", style=discord.ButtonStyle.secondary, row=3)
    async def auto_btn(self, interaction: discord.Interaction, _b: discord.ui.Button):
        mpc.start_class(self.bot, self.owner.id, self.ck)
        self.message = interaction.message
        await interaction.response.send_message("Chọn kiểu tự luyện:", view=AutoView(self), ephemeral=True)

    @discord.ui.button(label="Sang Cấp 2", emoji="🔥", style=discord.ButtonStyle.secondary, row=4)
    async def stage_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self._busy:
            return await interaction.response.send_message("⏳ Buổi luyện trước còn đang diễn ra.", ephemeral=True)
        mpc.start_class(self.bot, self.owner.id, self.ck)
        cs = mpc.get_class(self.bot, self.owner.id, self.ck) or {}
        if self.stage < 2 and not cs.get("s1_complete"):
            return await interaction.response.send_message(f"❌ {_REASON_TEXT['s1_incomplete']}", ephemeral=True)
        self.stage = 2 if self.stage < 2 else 1
        button.label = "Về Cấp 1" if self.stage >= 2 else "Sang Cấp 2"
        await self.refresh(interaction)

    @discord.ui.button(label="Quay Lại Hồn Thư", emoji="⬅️", style=discord.ButtonStyle.secondary, row=4)
    async def back_btn(self, interaction: discord.Interaction, _b: discord.ui.Button):
        await interaction.response.edit_message(embed=self.return_embed, view=self.return_view)


def _frame_embed(f: dict) -> discord.Embed:
    emb = discord.Embed(title=f["title"], description=f["description"], color=COLOR_EQUIP)
    if f.get("footer"):
        emb.set_footer(text=f["footer"])
    return emb


async def open_magic_path(interaction: discord.Interaction, bot, owner, return_view=None, return_embed=None):
    """Điểm vào từ Hồn Thư (cùng chữ ký open_sword_path)."""
    mpc.get_record(bot, owner.id, create=True)
    view = MagicPathHomeView(bot, owner, return_view=return_view, return_embed=return_embed)
    await interaction.response.edit_message(embed=build_home_embed(bot, owner, view.ck, view.stage), view=view)
    view.message = interaction.message


async def setup(bot: commands.Bot):
    """Cog rỗng: file này chỉ cung cấp giao diện cho Hồn Thư (không thêm lệnh). Nạp để import được từ soul_book."""
    pass