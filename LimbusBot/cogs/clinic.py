"""cogs/clinic.py

Cog "Phòng Khám" — điều trị Sinh Mệnh Tuần (Hardcore HP, core/economy.py) qua
core/clinic.py, mirror ĐÚNG kiến trúc cogs/tavern.py (Quán Xá):
    1. `!treat <clinic_key> <@bệnh_nhân>` — CHỈ role Bác Sĩ/Y Tá ĐÚNG của phòng khám đó
       (config.py::CLINIC_DOCTOR_ROLE_IDS/CLINIC_NURSE_ROLE_IDS, hoặc Admin/Owner bot)
       mới dùng được. Mức độ chấn thương (Nguy Kịch/Nặng/Trung Bình/Nhẹ) + thủ thuật cần
       dùng được TỰ ĐỘNG suy ra từ Sinh Mệnh Tuần HIỆN TẠI của bệnh nhân (xem
       core/clinic.py) — Bác Sĩ/Y Tá KHÔNG tự chọn mức, không có menu như `!give` bên
       Quán Xá.
       ⚕️ Y TÁ (MỚI) — chỉ xử lý được ca KHÔNG cần phẫu thuật (Trung Bình/Nhẹ,
       tier["requires_surgery"] == False, xem core/clinic.py::SEVERITY_TIERS) — ca Nguy
       Kịch/Đã Cạn/Chấn Thương Nặng (đều cần phẫu thuật) bị chặn lại, báo cần gọi Bác Sĩ
       — đúng tinh thần "giúp việc vặt/chữa ngoài da, chưa đủ trình phẫu thuật".
       Admin/Bác Sĩ ĐÚNG phòng khám đó thì xử lý được MỌI mức, không bị giới hạn này.
       ⚠️ Cố tình CHỈ prefix `!` (không đăng ký Slash) — giống hệt `!give`, để khớp
       phong cách roleplay-lệnh-quán/phòng-khám hiện có.
    2. Lệnh công khai (hybrid, `!` lẫn `/`): `!clinics`/`/clinics` (danh sách phòng
       khám, hiện cả role Bác Sĩ lẫn Y Tá), `!med_status`/`/med_status` (xem Sinh Mệnh
       Tuần + mức độ hiện tại, của chính mình HOẶC người khác — AI cũng xem được, KHÔNG
       giới hạn chỉ Admin).

⚠️ CƯỜI ĐỠ SPAM 50/50: sau MỖI lần `!treat` (thành công lẫn thất bại) lên 1 bệnh nhân,
bệnh nhân đó bị khoá "vừa mới điều trị" trong TREAT_COOLDOWN_SECONDS — tránh 1 Bác Sĩ
(hoặc nhiều Bác Sĩ khác nhau) spam `!treat` liên tục để "reroll" cho tới khi trúng 50%
Đại Phẫu. Cooldown lưu THUẦN trong bộ nhớ Cog (`self._last_treated`, KHÔNG lưu ra đĩa)
— mất khi bot restart là CHỦ Ý (khung thời gian ngắn, không đáng lưu, giống
`bot.active_battles`).
"""
import time

import discord
from discord.ext import commands
from discord import app_commands

import config
from core import clinic
from core.economy import hardcore_hp_display, get_hardcore_hp, hardcore_hp_cap

from data.clinics import CLINICS, CLINIC_KEYS, get_clinic, clinic_display_name

# Khoảng cách TỐI THIỂU giữa 2 lần `!treat` LÊN CÙNG 1 bệnh nhân (giây) — xem docstring
# đầu file. Không phân biệt phòng khám/Bác Sĩ/Y Tá nào — cooldown gắn theo BỆNH NHÂN.
TREAT_COOLDOWN_SECONDS = 10 * 60  # 10 phút, khớp STARVATION_GRACE_SECONDS (core/economy.py) cho dễ nhớ.

# Màu embed riêng theo kết quả — dùng lại tinh thần COLOR_TAVERN (config.py) nhưng tách
# theo mức độ nguy hiểm của tier vừa roll, KHÔNG dùng 1 màu cố định như Quán Xá vì đây
# là hệ thống có RỦI RO CHẾT thật (Nguy Kịch/Đã Cạn), cần phân biệt rõ bằng màu ngay từ
# cái nhìn đầu tiên (đặc biệt trên mobile, embed color là thứ thấy TRƯỚC khi đọc chữ).
COLOR_TREAT_SUCCESS = 0x2ECC71   # Xanh lá — thành công (mọi tier).
COLOR_TREAT_DEATH = 0x8B0000     # Đỏ thẫm — thất bại RỚT VỀ 0 (Đại Phẫu Nguy Kịch fail).
COLOR_TREAT_NEUTRAL = config.COLOR_TAVERN  # Cam — thông báo trung tính (đã khoẻ mạnh, đang cooldown...).


class ClinicCog(commands.Cog):
    """Cog Phòng Khám — điều trị Sinh Mệnh Tuần theo mức độ chấn thương."""

    def __init__(self, bot):
        self.bot = bot
        self._last_treated: dict[int, float] = {}  # {patient_id: epoch_giây lần !treat gần nhất}

    # =================================================================
    # 🔒 Helper quyền hạn — mirror ĐÚNG TavernCog._is_admin()/_can_manage_shop(), MỞ
    # RỘNG thêm 1 nấc "nurse" (Y Tá, chỉ xử lý ca không cần phẫu thuật).
    # =================================================================
    @staticmethod
    def _is_admin(ctx: commands.Context) -> bool:
        return isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator

    @staticmethod
    def _has_role(ctx: commands.Context, role_id: int) -> bool:
        if not role_id:
            return False
        return isinstance(ctx.author, discord.Member) and any(r.id == role_id for r in ctx.author.roles)

    @staticmethod
    def _role_id(ctx: commands.Context, category: str, clinic_key: str) -> int:
        """ID role Discord THẬT cho `category` ("clinic_doctor"/"clinic_nurse") +
        `clinic_key` — tra ĐÚNG role RIÊNG của server (`ctx.guild`) trước, đăng ký qua
        `/server_setup_roles`/`/server_role_set` (xem core/guild_config.py, 2 category
        này ĐÃ có sẵn trong ROLE_CATALOG), fallback `.env` toàn cục
        (config.CLINIC_DOCTOR_ROLE_IDS/CLINIC_NURSE_ROLE_IDS) nếu server chưa cấu hình
        gì — mirror ĐÚNG cách core/map_gates.py/core/lcorp_ranks.py đã làm."""
        if ctx.guild is not None:
            from core import guild_config as gcfg
            role_id = gcfg.get_role_id(ctx.bot, ctx.guild.id, category, clinic_key)
            if role_id:
                return role_id
        env_map = config.CLINIC_DOCTOR_ROLE_IDS if category == "clinic_doctor" else config.CLINIC_NURSE_ROLE_IDS
        return env_map.get(clinic_key, 0)

    @classmethod
    def _staff_level(cls, ctx: commands.Context, clinic_key: str) -> str | None:
        """Cấp bậc CAO NHẤT `ctx.author` đang có cho ĐÚNG phòng khám `clinic_key`:
        "admin" (Admin server, qua MỌI mức) > "doctor" (Bác Sĩ đúng phòng khám, qua MỌI
        mức) > "nurse" (Y Tá đúng phòng khám, CHỈ mức không cần phẫu thuật) > None (không
        đủ quyền gì cả). Role Bác Sĩ/Y Tá của phòng khám KHÁC KHÔNG dùng chéo được — mỗi
        phòng khám tách biệt hoàn toàn, giống hệt Quán Xá."""
        if cls._is_admin(ctx):
            return "admin"
        if cls._has_role(ctx, cls._role_id(ctx, "clinic_doctor", clinic_key)):
            return "doctor"
        if cls._has_role(ctx, cls._role_id(ctx, "clinic_nurse", clinic_key)):
            return "nurse"
        return None

    def _cooldown_remaining(self, patient_id: int) -> int:
        """Số giây CÒN LẠI trước khi bệnh nhân này điều trị tiếp được, 0 nếu đã hết
        cooldown/chưa từng được điều trị."""
        last = self._last_treated.get(patient_id)
        if last is None:
            return 0
        remaining = TREAT_COOLDOWN_SECONDS - (time.time() - last)
        return max(0, round(remaining))

    # =================================================================
    # ⚕️ LỆNH BÁC SĨ/Y TÁ — chỉ prefix `!`, KHÔNG đăng ký Slash (giống hệt `!give`)
    # =================================================================
    @commands.command(
        name="treat",
        help=(
            "[Bác Sĩ/Y Tá] Điều trị Sinh Mệnh Tuần cho 1 bệnh nhân — mức độ (Nguy Kịch/"
            "Nặng/Trung Bình/Nhẹ) TỰ ĐỘNG suy theo Sinh Mệnh Tuần hiện tại của họ, "
            "KHÔNG tự chọn được. Y Tá CHỈ xử lý được ca không cần phẫu thuật. "
            "Cú pháp: !treat <phòng_khám> <@bệnh_nhân>"
        ),
    )
    async def treat(self, ctx: commands.Context, clinic_key: str, member: discord.Member):
        clinic_data = get_clinic(clinic_key)
        if clinic_data is None:
            valid = ", ".join(f"`{k}`" for k in CLINIC_KEYS) or "_(chưa có phòng khám nào)_"
            return await ctx.send(f"❌ Không tìm thấy phòng khám `{clinic_key}`. Các phòng khám hiện có: {valid}")

        level = self._staff_level(ctx, clinic_key)
        if level is None:
            doctor_role_id = self._role_id(ctx, "clinic_doctor", clinic_key)
            nurse_role_id = self._role_id(ctx, "clinic_nurse", clinic_key)
            if not doctor_role_id and not nurse_role_id:
                return await ctx.send(
                    f"❌ Phòng khám **{clinic_display_name(clinic_key)}** CHƯA được cấu hình role Bác Sĩ/Y Tá "
                    "cho server này — dùng `/server_setup_roles` để bot tự tạo (hoặc "
                    "`/server_role_set` nếu đã có role sẵn), hoặc điền "
                    f"`CLINIC_DOCTOR_{clinic_key.upper()}_ROLE_ID`/"
                    f"`CLINIC_NURSE_{clinic_key.upper()}_ROLE_ID` trong `.env` làm fallback toàn cục."
                )
            return await ctx.send(
                f"❌ Chỉ **Bác Sĩ/Y Tá {clinic_display_name(clinic_key)}** (hoặc Admin) mới dùng được lệnh này!"
            )

        cooldown = self._cooldown_remaining(member.id)
        if cooldown > 0:
            minutes, seconds = divmod(cooldown, 60)
            return await ctx.send(
                f"⏳ **{member.display_name}** vừa được điều trị gần đây — cần nghỉ ngơi thêm "
                f"**{minutes}p{seconds:02d}s** nữa trước khi can thiệp tiếp (tránh dồn dập lên 1 người)."
            )

        # ⚕️ Y Tá bị chặn ở ca cần phẫu thuật — "nhòm" tier TRƯỚC khi thật sự điều trị
        # (KHÔNG tốn lượt Bác Sĩ, KHÔNG dính cooldown) để báo đúng lý do, thay vì để
        # attempt_treatment() chạy xong rồi mới biết Y Tá không đủ trình.
        hp_before_peek = get_hardcore_hp(self.bot, member.id)
        # ⚠️ TRUYỀN ĐÚNG trần THẬT của member (theo Level, core/economy.py::
        # hardcore_hp_cap()) — get_severity_tier() giờ tính % trần thay vì ngưỡng HP
        # tuyệt đối cố định, thiếu `cap` này sẽ tính SAI mức độ cho người Level > 1.
        tier_peek = clinic.get_severity_tier(hp_before_peek, hardcore_hp_cap(self.bot, member.id))
        if level == "nurse" and tier_peek["key"] != "healthy" and tier_peek["requires_surgery"]:
            return await ctx.send(
                f"❌ **{member.display_name}** đang ở mức **{tier_peek['label']}** — cần **"
                f"{tier_peek['procedure_name']}** (phẫu thuật), VƯỢT khả năng Y Tá. Nhờ đúng "
                f"**Bác Sĩ {clinic_display_name(clinic_key)}** (hoặc Admin) can thiệp."
            )

        result = clinic.attempt_treatment(self.bot, member.id)

        if not result["ok"]:
            # Hiện chỉ có 1 lý do "ok=False": bệnh nhân đang khoẻ mạnh (đầy Sinh Mệnh
            # Tuần) — KHÔNG tính vào cooldown (không hề điều trị gì cả).
            embed = discord.Embed(
                title="💪 Không Cần Điều Trị",
                description=(
                    f"**{member.display_name}** đang **{hardcore_hp_display(self.bot, member.id)}** — "
                    "khoẻ mạnh hoàn toàn, không có gì để can thiệp."
                ),
                color=COLOR_TREAT_NEUTRAL,
            )
            return await ctx.send(embed=embed)

        self._last_treated[member.id] = time.time()
        tier = result["tier"]

        embed = self._build_treat_embed(ctx, clinic_data, clinic_key, member, result)
        await ctx.send(embed=embed)

    def _build_treat_embed(self, ctx, clinic_data: dict, clinic_key: str, member: discord.Member, result: dict) -> discord.Embed:
        tier = result["tier"]
        success = result["success"]
        hp_before, hp_after = result["hp_before"], result["hp_after"]

        if success:
            title = f"✅ {tier['procedure_name']} Thành Công!"
            desc = (
                f"**{ctx.author.display_name}** ({clinic_data['display_name']}) vừa thực hiện "
                f"**{tier['procedure_name']}** cho {member.mention} — mức độ lúc vào: {tier['label']}.\n"
                f"Sinh Mệnh Tuần: `{hp_before}` → `{hp_after}`"
            )
            color = COLOR_TREAT_SUCCESS
        elif tier.get("fail_to_zero"):
            title = f"💀 {tier['procedure_name']} THẤT BẠI — Không Qua Khỏi!"
            desc = (
                f"**{ctx.author.display_name}** ({clinic_data['display_name']}) đã cố hết sức với "
                f"**{tier['procedure_name']}** cho {member.mention} ({tier['label']}), nhưng ca mổ "
                f"KHÔNG THÀNH — Sinh Mệnh Tuần rớt thẳng về **0**.\n"
                f"Sinh Mệnh Tuần: `{hp_before}` → `{hp_after}`\n"
                "⚠️ Gần như toàn bộ lệnh của bot sẽ bị khoá cho tới khi sang tuần sau, y hệt cạn "
                "Sinh Mệnh Tuần vì tử trận Dungeon."
            )
            color = COLOR_TREAT_DEATH
        else:
            # Chỉ tier "zero" (đã ở 0 từ trước) rơi vào đây — thất bại nhưng không đổi gì.
            title = f"⚠️ {tier['procedure_name']} Chưa Thành Công"
            desc = (
                f"**{ctx.author.display_name}** ({clinic_data['display_name']}) đã cố **{tier['procedure_name']}** "
                f"cho {member.mention}, nhưng chưa đủ để kéo họ tỉnh lại lần này — Sinh Mệnh Tuần vẫn ở **0**.\n"
                "Có thể thử lại sau khi hết thời gian nghỉ."
            )
            color = COLOR_TREAT_NEUTRAL

        embed = discord.Embed(title=title, description=desc, color=color)
        if tier["requires_surgery"]:
            chance_pct = round(tier["success_chance"] * 100)
            embed.set_footer(text=f"🔪 Thủ thuật cần phẫu thuật — tỉ lệ thành công {chance_pct}%.")
        return embed

    # =================================================================
    # 📖 CÔNG KHAI — hybrid (`!` lẫn `/`), mirror ĐÚNG /shops và /hunger_thirst
    # =================================================================
    @commands.hybrid_command(name="clinics", description="Xem danh sách toàn bộ phòng khám hiện có.")
    async def clinics_list(self, ctx: commands.Context):
        if not CLINICS:
            return await ctx.send("❌ Hiện chưa có phòng khám nào được cấu hình.")

        embed = discord.Embed(
            title="🏥 Danh Sách Phòng Khám",
            description=(
                "Bác Sĩ dùng `!treat <key_phòng_khám> @bệnh_nhân` để điều trị mọi mức.\n"
                "Y Tá dùng lệnh tương tự nhưng CHỈ xử lý được ca không cần phẫu thuật."
            ),
            color=config.COLOR_TAVERN,
        )
        for key in CLINIC_KEYS:
            data = CLINICS[key]
            doctor_role_id = self._role_id(ctx, "clinic_doctor", key)
            nurse_role_id = self._role_id(ctx, "clinic_nurse", key)
            doctor_text = f"<@&{doctor_role_id}>" if doctor_role_id else "_(chưa cấu hình role Bác Sĩ)_"
            nurse_text = f"<@&{nurse_role_id}>" if nurse_role_id else "_(chưa cấu hình role Y Tá)_"
            value = f"Key: `{key}`\nBác Sĩ: {doctor_text}\nY Tá: {nurse_text}"
            if data.get("description"):
                value = f"{data['description']}\n{value}"
            embed.add_field(name=data["display_name"], value=value, inline=False)
        await ctx.send(embed=embed)

    @commands.hybrid_command(
        name="med_status",
        description="Xem Sinh Mệnh Tuần + mức độ chấn thương hiện tại của bạn hoặc người khác.",
    )
    @app_commands.describe(member="Xem người khác — bỏ trống để xem của chính bạn")
    async def med_status(self, ctx: commands.Context, member: discord.Member = None):
        # ⚠️ Trước đây chỉ Admin mới xem được người khác — BỎ giới hạn này theo yêu cầu:
        # AI cũng xem được tình trạng y tế của bất kỳ ai, không cần quyền Admin.
        target = member or ctx.author

        hp = get_hardcore_hp(self.bot, target.id)
        # ⚠️ Cùng lý do như ở treat() — truyền đúng trần THẬT theo Level, không dùng
        # ngưỡng tuyệt đối cố định nữa (xem core/clinic.py::get_severity_tier()).
        tier = clinic.get_severity_tier(hp, hardcore_hp_cap(self.bot, target.id))

        color = COLOR_TREAT_NEUTRAL
        if tier["key"] in ("zero", "critical"):
            color = COLOR_TREAT_DEATH
        elif tier["key"] == "healthy":
            color = COLOR_TREAT_SUCCESS

        embed = discord.Embed(
            title=f"⚕️ Tình Trạng Y Tế — {target.display_name}",
            description=(
                f"Sinh Mệnh Tuần: **{hardcore_hp_display(self.bot, target.id)}**\n"
                f"Mức độ: {tier['label']}"
            ),
            color=color,
        )
        if tier["key"] != "healthy":
            chance_pct = round(tier["success_chance"] * 100)
            embed.add_field(
                name="🩺 Cần Can Thiệp",
                value=(
                    f"**{tier['procedure_name']}** — tỉ lệ thành công **{chance_pct}%**."
                    + (" *(cần phẫu thuật — Y Tá không xử lý được, cần Bác Sĩ)*" if tier["requires_surgery"] else " *(Y Tá xử lý được)*")
                ),
                inline=False,
            )
            cooldown = self._cooldown_remaining(target.id)
            if cooldown > 0:
                minutes, seconds = divmod(cooldown, 60)
                embed.set_footer(text=f"⏳ Đang trong thời gian nghỉ, còn {minutes}p{seconds:02d}s trước khi điều trị tiếp được.")
            else:
                embed.set_footer(text="💡 Nhờ Bác Sĩ/Y Tá 1 phòng khám bất kỳ dùng !treat để can thiệp.")
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(ClinicCog(bot))