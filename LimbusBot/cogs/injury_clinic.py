"""cogs/injury_clinic.py

Phần "Phòng Khám" của hệ Tình Trạng Thương Tổn DOT (core/injury_status.py +
data/injury_status.py — CHỈ Đấu Ma Pháp, không đụng hệ Identity):

    !treat_injury <phòng_khám> <thủ_thuật> @bệnh_nhân
        Bác Sĩ/Y Tá chữa dứt điểm 1 loại thương tổn bằng ĐÚNG thủ thuật của nó
        (7 thủ thuật, xem data/injury_status.py::TREATMENTS). CHẠY SONG SONG với `!treat`
        (core/clinic.py, hồi %HP theo severity tier) — thủ thuật ở đây CHỈ dừng DOT,
        KHÔNG hồi máu; muốn hồi máu vẫn dùng `!treat`.
    !injuries [@người]
        Xem thương tổn đang hoạt động — ai xem cũng được (Bác Sĩ cần đọc hồ sơ để chẩn
        đoán). Hiện luôn mã `thủ_thuật` cần dùng.
    Vòng nền injury_tick_loop (60s)
        Chốt tick DOT cho MỌI người đang có thương tổn, kể cả người không gõ lệnh nào —
        nếu không, người bị Chảy Máu chỉ mất máu khi tình cờ có ai đọc hồ sơ của họ. Tử
        vong vì DOT được thông báo qua core/hardcore_roles.py::announce_hardcore_death();
        role "Đã Chết" do main.py::hardcore_dead_role_sync_loop() (90s) tự đồng bộ như
        mọi nguyên nhân chết khác.

Tách RIÊNG file, KHÔNG đụng cogs/clinic.py — load qua main.py::setup_hook() (thêm
"cogs.injury_clinic" vào danh sách nạp). Lệnh dùng prefix thuần (commands.command) để
không chiếm slash slot.

⚠️ QUYỀN HẠN — tái tạo theo mô tả ở config.py (cogs/clinic.py không có trong tay lúc
viết file này): Admin server luôn được; Bác Sĩ = role gcfg "clinic_doctor" của ĐÚNG phòng
khám; Y Tá = role "clinic_nurse" của ĐÚNG phòng khám và CHỈ dùng được thủ thuật có
`requires_doctor=False`. Nếu cogs/clinic.py::_staff_level() có thêm luật nào khác (VD Owner
Bot, cấm tự chữa cho mình), đổi `_staff_level()`/`treat_injury()` bên dưới cho khớp.
"""
import logging
import time

import discord
from discord.ext import commands, tasks

from core import economy, injury_status
from core import guild_config as gcfg
from core.hardcore_roles import announce_hardcore_death
from core import world_chronicle as _chronicle
from core.storage import save_state
from data.clinics import get_clinic, clinic_display_name, CLINIC_KEYS
from data.injury_status import (
    INJURY_TYPES, TREATMENTS, SEVERITY_DISPLAY, SEVERITY_ORDER, get_severity_profile, get_treatment,
    injury_display_name, treatment_key_for_injury,
)

log = logging.getLogger(__name__)

TICK_LOOP_SECONDS = 60


def _fmt_wait(seconds: float) -> str:
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds}s"
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}p{secs:02d}s" if secs else f"{minutes} phút"


def _death_reason(injury_keys: list[str]) -> str:
    names = ", ".join(injury_display_name(k) for k in injury_keys) or "thương tổn"
    return f"Tử vong vì thương tổn không được cứu chữa kịp thời: {names}."


class InjuryClinicCog(commands.Cog):
    """Cog chứa !treat_injury, !injuries và vòng tick DOT nền."""

    def __init__(self, bot):
        self.bot = bot
        self.injury_tick_loop.start()

    def cog_unload(self):
        self.injury_tick_loop.cancel()

    # ---------------------------------------------------------------
    # Quyền hạn
    # ---------------------------------------------------------------
    def _staff_level(self, member: discord.Member, clinic_key: str) -> str | None:
        """"admin" | "doctor" | "nurse" | None — xem docstring đầu file."""
        if member.guild_permissions.administrator:
            return "admin"
        role_ids = {r.id for r in member.roles}
        doctor_id = gcfg.get_role_id(self.bot, member.guild.id, "clinic_doctor", clinic_key)
        if doctor_id and doctor_id in role_ids:
            return "doctor"
        nurse_id = gcfg.get_role_id(self.bot, member.guild.id, "clinic_nurse", clinic_key)
        if nurse_id and nurse_id in role_ids:
            return "nurse"
        return None

    # ---------------------------------------------------------------
    # Chốt tick còn nợ cho 1 người + xử lý nếu họ VỪA chết vì DOT ngay lúc đọc.
    # ---------------------------------------------------------------
    async def _settle(self, member: discord.abc.User) -> tuple[dict, int]:
        hp_before = economy.get_hardcore_hp(self.bot, member.id)
        injuries = injury_status.get_active_injuries(self.bot, member.id)
        hp_after = economy.get_hardcore_hp(self.bot, member.id)

        if hp_after <= 0 < hp_before:
            keys = list(injuries.keys())
            injury_status.clear_injuries(self.bot, member.id)
            injuries = {}
            try:
                _chronicle.record_death_cause(self.bot, member.id, "injury", _death_reason(keys))
                await announce_hardcore_death(self.bot, member, _death_reason(keys), hp_before, hp_after)
            except Exception:
                log.exception("announce_hardcore_death lỗi (settle)")
            try:
                save_state(self.bot)
            except Exception:
                log.exception("save_state lỗi (settle)")
        return injuries, hp_after

    # ---------------------------------------------------------------
    # !injuries — xem hồ sơ thương tổn
    # ---------------------------------------------------------------
    @commands.command(
        name="injuries",
        aliases=["thuong_ton"],
        help="Xem thương tổn DOT (chảy máu, bỏng, nhiễm trùng...) đang hoạt động. Cú pháp: !injuries [@người]",
    )
    @commands.guild_only()
    async def injuries(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        injuries, hp = await self._settle(target)
        cap = economy.hardcore_hp_cap(self.bot, target.id)

        embed = discord.Embed(
            title=f"🩺 Hồ Sơ Thương Tổn — {target.display_name}",
            color=discord.Color.dark_red() if injuries else discord.Color.green(),
        )
        embed.set_thumbnail(url=target.display_avatar.url)

        if hp <= 0:
            embed.description = "💀 Sinh Mệnh Tuần đã **cạn** — Bác Sĩ không cứu được người đã chết."
            await ctx.send(embed=embed)
            return
        if not injuries:
            embed.description = "✅ Không có thương tổn DOT nào đang hoạt động."
            await ctx.send(embed=embed)
            return

        now = time.time()
        for key, entry in injuries.items():
            info = INJURY_TYPES.get(key)
            if info is None:
                continue
            severity = entry.get("severity", "mild")
            profile = get_severity_profile(key, severity)
            interval = max(1, profile["tick_interval_seconds"])
            dmg = max(1, round(profile["damage_percent_per_tick"] / 100 * cap))
            wait = entry.get("last_tick", now) + interval - now

            treatment_key = treatment_key_for_injury(key)
            treatment = get_treatment(treatment_key or "")
            who = "Bác Sĩ" if treatment and treatment["requires_doctor"] else "Y Tá hoặc Bác Sĩ"

            lines = [
                f"{SEVERITY_DISPLAY.get(severity, severity)} — bào **{dmg} HP** mỗi {_fmt_wait(interval)} "
                f"(lần kế tiếp sau ~{_fmt_wait(wait)})",
            ]
            death = profile.get("instant_death_chance_per_tick", 0.0)
            if death > 0:
                lines.append(f"☠️ Nguy cơ **tử vong tức thì** {round(death * 100)}% mỗi lần bào!")
            if info.get("can_clot") and profile.get("clot_chance_per_tick", 0.0) > 0:
                lines.append(f"🍃 Có thể tự cầm máu ({round(profile['clot_chance_per_tick'] * 100)}%/lần bào) — đừng trông chờ.")
            esc_key = info.get("escalates_to")
            esc_after = info.get("escalate_after_ticks")
            esc_min = info.get("escalate_min_severity")
            esc_ok = esc_min is None or SEVERITY_ORDER.index(severity) >= SEVERITY_ORDER.index(esc_min)
            if esc_key and esc_after and esc_ok and not entry.get("escalated"):
                left = max(0, esc_after - entry.get("ticks_survived", 0))
                lines.append(f"⚠️ Bỏ mặc thêm **{left}** lần bào nữa sẽ biến thành {injury_display_name(esc_key)}.")
            step = (info.get("severity_progression") or {}).get(severity)
            if step:
                to_sev, after = step
                left_step = max(0, after - entry.get("ticks_survived", 0))
                warn = f"📈 Bỏ mặc thêm **{left_step}** lần bào nữa bệnh sẽ nặng lên mức {SEVERITY_DISPLAY.get(to_sev, to_sev)}"
                if injury_status.is_incurable(key, to_sev):
                    warn += " — ma lực **bắt đầu kết tinh, hết thuốc chữa**"
                lines.append(warn + ".")
            if injury_status.is_incurable(key, severity):
                # ☠️ Bệnh nan y (Ma Thạch từ mức Vừa "bắt đầu kết tinh", Hoá Đá) — Bác Sĩ bó tay.
                lines.append(
                    "☠️ **BỆNH NAN Y** — ma lực đã kết tinh, không thủ thuật nào ở phòng khám chữa nổi nữa. "
                    "Chỉ ma thuật giải độc **Thần cấp** mới cứu được."
                )
            elif treatment:
                lines.append(f"🩺 Cần: {treatment['display_name']} — `{treatment_key}` ({who})")
                prog_cfg = treatment.get("progressive")
                if prog_cfg:
                    lines.append(
                        f"🧪 Liệu trình: **{round(entry.get('cure_progress', 0))}/{prog_cfg['target']}** "
                        f"— mỗi buổi cách nhau ≥ {_fmt_wait(prog_cfg['cooldown_seconds'])}, cần nhiều buổi."
                    )

            embed.add_field(name=injury_display_name(key), value="\n".join(lines), inline=False)

        embed.set_footer(text="Bác Sĩ/Y Tá dùng: !treat_injury <phòng_khám> <thủ_thuật> @bệnh_nhân · Thủ thuật chỉ dừng DOT, không hồi máu (dùng !treat).")
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # !treat_injury — Bác Sĩ/Y Tá chữa dứt điểm
    # ---------------------------------------------------------------
    @commands.command(
        name="treat_injury",
        help=(
            "[Bác Sĩ/Y Tá] Chữa dứt điểm 1 thương tổn DOT bằng đúng thủ thuật của nó (KHÔNG hồi máu — "
            "dùng !treat để hồi). Cú pháp: !treat_injury <phòng_khám> <thủ_thuật> @bệnh_nhân"
        ),
    )
    @commands.guild_only()
    async def treat_injury(self, ctx: commands.Context, clinic_key: str, treatment_key: str, patient: discord.Member):
        clinic = get_clinic(clinic_key)
        if clinic is None:
            valid = ", ".join(f"`{k}`" for k in CLINIC_KEYS)
            await ctx.send(f"❌ Phòng khám `{clinic_key}` không tồn tại — chọn 1 trong: {valid}")
            return

        level = self._staff_level(ctx.author, clinic_key)
        if level is None:
            await ctx.send(f"❌ Bạn không phải Bác Sĩ/Y Tá của **{clinic_display_name(clinic_key)}**.")
            return

        treatment = get_treatment(treatment_key)
        if treatment is None:
            valid = ", ".join(f"`{k}`" for k in TREATMENTS)
            await ctx.send(f"❌ Thủ thuật `{treatment_key}` không tồn tại — chọn 1 trong: {valid}")
            return

        if treatment["requires_doctor"] and level == "nurse":
            await ctx.send(
                f"❌ **{treatment['display_name']}** là thủ thuật cấp cứu — chỉ **Bác Sĩ** (hoặc Admin) "
                "làm được, Y Tá chỉ xử lý được ca chăm sóc thường quy."
            )
            return

        if patient.bot:
            await ctx.send("❌ Không chữa cho bot được.")
            return
        if patient.id == ctx.author.id and level != "admin":
            await ctx.send("❌ Không tự chữa cho chính mình được — nhờ đồng nghiệp.")
            return

        # Chốt tick còn nợ TRƯỚC khi chữa — bệnh nhân có thể đã chết dần lúc chưa ai đọc hồ sơ.
        injuries, hp = await self._settle(patient)
        if hp <= 0:
            await ctx.send(f"💀 {patient.mention} đã cạn Sinh Mệnh Tuần — Bác Sĩ không cứu được người đã chết.")
            return

        result = injury_status.treat_injury(self.bot, patient.id, treatment_key)
        if not result["ok"]:
            if injuries:
                hints = ", ".join(
                    f"{injury_display_name(k)} → `{treatment_key_for_injury(k)}`" for k in injuries
                )
                await ctx.send(
                    f"⚠️ {patient.mention} không có thương tổn nào hợp với **{treatment['display_name']}**.\n"
                    f"Đang có: {hints}"
                )
            else:
                await ctx.send(f"✅ {patient.mention} không có thương tổn DOT nào để chữa.")
            return

        try:
            save_state(self.bot)
        except Exception:
            log.exception("save_state lỗi (treat_injury)")

        cured, failed = result["cured"], result["failed"]
        progressed, cooldown = result.get("progressed", []), result.get("cooldown", [])
        incurable = result.get("incurable", [])
        embed = discord.Embed(
            title=f"🩺 {treatment['display_name']} — {clinic['display_name']}",
            description=f"{ctx.author.mention} thực hiện thủ thuật cho {patient.mention}.",
            color=discord.Color.green() if cured and not failed and not incurable else (
                discord.Color.orange() if cured else discord.Color.red()
            ),
        )
        if incurable:
            embed.add_field(
                name="☠️ Bệnh nan y — Bác Sĩ bó tay",
                value="\n".join(f"{injury_display_name(k)} ({SEVERITY_DISPLAY.get(s, s)})" for k, s in incurable)
                + "\n*Ma lực đã kết tinh — thủ thuật thường vô dụng, không tốn lượt. "
                "Chỉ ma thuật giải độc **Thần cấp** mới cứu được.*",
                inline=False,
            )
        if cured:
            embed.add_field(
                name="✅ Đã chữa dứt điểm",
                value="\n".join(f"{injury_display_name(k)} ({SEVERITY_DISPLAY.get(s, s)})" for k, s in cured),
                inline=False,
            )
        if failed:
            embed.add_field(
                name="❌ Chưa dứt được",
                value="\n".join(f"{injury_display_name(k)} ({SEVERITY_DISPLAY.get(s, s)})" for k, s in failed)
                + "\n*Vẫn tiếp tục bào máu — thử lại thủ thuật.*",
                inline=False,
            )
        if progressed:
            embed.add_field(
                name="🧪 Liệu trình tiến triển",
                value="\n".join(
                    f"{injury_display_name(p['injury_key'])}: +{p['gained']} → **{p['progress']}/{p['target']}**"
                    for p in progressed
                ) + "\n*Bệnh này KHÔNG khỏi trong 1 buổi — cần nhiều buổi liên tục, bỏ bê lâu tiến độ sẽ tụt.*",
                inline=False,
            )
        if cooldown:
            embed.add_field(
                name="⏳ Chưa tới buổi kế tiếp",
                value="\n".join(
                    f"{injury_display_name(c['injury_key'])}: còn ~{_fmt_wait(c['remaining'])}" for c in cooldown
                ),
                inline=False,
            )
        remaining = injury_status.get_active_injuries(self.bot, patient.id)
        if remaining:
            embed.add_field(
                name="🩸 Còn thương tổn",
                value=", ".join(injury_display_name(k) for k in remaining),
                inline=False,
            )
        embed.set_footer(text="Thủ thuật chỉ dừng DOT, KHÔNG hồi Sinh Mệnh Tuần — dùng !treat để hồi máu.")
        await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # Vòng tick DOT nền
    # ---------------------------------------------------------------
    @tasks.loop(seconds=TICK_LOOP_SECONDS)
    async def injury_tick_loop(self):
        try:
            result = injury_status.tick_all_injuries(self.bot)
        except Exception:
            log.exception("injury_tick_loop: tick_all_injuries lỗi")
            return

        for death in result["deaths"]:
            user = self.bot.get_user(death["user_id"])
            if user is None:
                continue
            try:
                _chronicle.record_death_cause(self.bot, user.id, "injury", _death_reason(death["injury_keys"]))
                await announce_hardcore_death(
                    self.bot, user, _death_reason(death["injury_keys"]),
                    death["hp_before"], death["hp_after"],
                )
            except Exception:
                log.exception("injury_tick_loop: announce_hardcore_death lỗi")

        if result["changed"]:
            try:
                save_state(self.bot)
            except Exception:
                log.exception("injury_tick_loop: save_state lỗi")

    @injury_tick_loop.before_loop
    async def _before_injury_tick_loop(self):
        await self.bot.wait_until_ready()

    # ---------------------------------------------------------------
    @treat_injury.error
    async def _on_treat_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingRequiredArgument):
            clinics = ", ".join(f"`{k}`" for k in CLINIC_KEYS)
            procs = "\n".join(
                f"• `{k}` — {t['display_name']}{' *(chỉ Bác Sĩ)*' if t['requires_doctor'] else ''}"
                for k, t in TREATMENTS.items()
            )
            await ctx.send(
                "❌ Cú pháp: `!treat_injury <phòng_khám> <thủ_thuật> @bệnh_nhân`\n"
                f"Phòng khám: {clinics}\nThủ thuật:\n{procs}"
            )
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.")
            return
        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send("❌ Lệnh này chỉ dùng được trong server.")
            return
        raise error

    @injuries.error
    async def _on_injuries_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.")
            return
        if isinstance(error, commands.NoPrivateMessage):
            await ctx.send("❌ Lệnh này chỉ dùng được trong server.")
            return
        raise error


async def setup(bot):
    await bot.add_cog(InjuryClinicCog(bot))
