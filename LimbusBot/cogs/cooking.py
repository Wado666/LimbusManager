"""cogs/cooking.py

Lệnh NẤU ĂN từ Nguyên Liệu Quái Vật + theo dõi nhiễm ma lực (core/cooking.py):
    !cong_thuc                    — xem công thức + nguyên liệu bạn đang có.
    !che_bien <món> [số_lần]      — nấu (trừ nguyên liệu trong Kho, món cất vào Túi Đồ).
    !nhiem_ma_thach [@người]      — xem cảm giác ma lực tích tụ (chỉ mình / Admin xem người khác).
    !mang_thai on|off @người      — [Admin] bật/tắt cờ mang thai (tăng hệ số nhiễm ma lực).

Toàn bộ là lệnh PREFIX thuần (`commands.command`) — không chiếm slash slot (bot sát trần
100 slash command, xem core/monster_materials.py). Món nấu xong dùng /dung, /dut,
/tui_do_an (cogs/tavern.py) với shop_key `che_bien`.

Load qua main.py::setup_hook() (thêm "cogs.cooking"), theo đúng quy ước cogs/heal_all.py.
"""
import discord
from discord.ext import commands

import config
from core import cooking
from core import monster_materials as mm
from core.storage import save_state
from data import recipes as rdata
from data.monster_materials import material_display_name

MAX_COOK_QTY = 10

# Nhãn giai đoạn ủ bệnh — CHỈ Admin thấy (người chơi không được biết mình đang ủ bệnh).
_INCUBATION_STAGE_LABELS = {
    "silent": "im lặng (chưa có dấu hiệu)",
    "taint_warn": "dấu hiệu nhẹ",
    "taint_critical": "dấu hiệu rõ rệt",
    "onset_pending": "đủ giờ — sẽ phát bệnh ở lần đọc trạng thái kế tiếp",
}


def _ingredient_text(bot, user_id: int, ingredients: dict[str, int]) -> str:
    parts = []
    for mk, n in ingredients.items():
        have = mm.get_material_count(bot, user_id, mk)
        mark = "✅" if have >= n else "❌"
        parts.append(f"{mark} {material_display_name(mk)} x{n} *(có {have})*")
    return "\n".join(parts)


class CookingCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="cong_thuc", help="Xem công thức nấu ăn từ Nguyên Liệu Quái Vật. Cú pháp: !cong_thuc")
    async def cong_thuc(self, ctx: commands.Context):
        embed = discord.Embed(
            title="📜 Công Thức Nấu Ăn",
            description="Dùng Nguyên Liệu Quái Vật (`!nguyen_lieu`) để nấu. `!che_bien <món> [số_lần]`.",
            color=config.COLOR_TAVERN,
        )
        for key, recipe in rdata.RECIPES.items():
            conc = rdata.mixture_concentration(recipe["ingredients"])
            hint = "🟣 ma lực rất đậm" if conc >= 0.5 else ("🔵 ma lực khá đậm" if conc >= 0.25 else "⚪ ma lực nhạt")
            bits = []
            if recipe["hunger"]:
                bits.append(f"🍗 +{recipe['hunger']}")
            if recipe["thirst"]:
                bits.append(f"💧 +{recipe['thirst']}")
            if recipe.get("mana_restore_percent"):
                bits.append(f"🔷 +{round(recipe['mana_restore_percent'] * 100)}% Mana")
            embed.add_field(
                name=f"{recipe['name']} — `{key}` (ra {recipe['yield']} phần)",
                value=(
                    f"*{recipe['description']}*\n{_ingredient_text(self.bot, ctx.author.id, recipe['ingredients'])}\n"
                    f"{' · '.join(bits)} · {hint}"
                ),
                inline=False,
            )
        embed.set_footer(text="⚠️ Nguyên liệu càng đậm ma lực, món càng dễ nhiễm — ăn nhiễm tích tụ dần thành Bệnh Ma Thạch.")
        await ctx.send(embed=embed)

    @commands.command(name="che_bien", help="Nấu ăn từ Nguyên Liệu Quái Vật. Cú pháp: !che_bien <món> [số_lần]")
    async def che_bien(self, ctx: commands.Context, recipe_key: str, qty: int = 1):
        qty = max(1, min(MAX_COOK_QTY, qty))
        result = cooking.cook(self.bot, ctx.author.id, recipe_key, qty)

        if not result["ok"]:
            if result["reason"] == "invalid_recipe":
                keys = ", ".join(f"`{k}`" for k in rdata.RECIPE_KEYS)
                return await ctx.send(f"❌ Không có công thức `{recipe_key}` — chọn 1 trong: {keys}")
            if result["reason"] == "missing":
                lines = [
                    f"• {material_display_name(mk)}: cần **{need}**, có **{have}**"
                    for mk, (need, have) in result["missing"].items()
                ]
                return await ctx.send("❌ Thiếu nguyên liệu:\n" + "\n".join(lines))
            return await ctx.send("❌ Số lần nấu không hợp lệ.")

        try:
            save_state(self.bot)
        except Exception:
            pass

        recipe = result["recipe"]
        embed = discord.Embed(
            title="🍲 Nấu Xong",
            description=f"{ctx.author.mention} nấu **{recipe['name']}** x{qty} — được **{result['produced']}** phần, cất vào Túi Đồ.",
            color=config.COLOR_TAVERN,
        )
        # Món nhiễm KHÔNG được lộ — chỉ gợi ý mơ hồ theo độ đậm ma lực để người chơi tự cân nhắc.
        if result["concentration"] >= 0.5:
            embed.add_field(name="🟣 Ánh Tím", value="Nồi nấu toả ánh tím nhạt, mùi ma lực nồng hơn hẳn bình thường...", inline=False)
        elif result["concentration"] >= 0.25:
            embed.add_field(name="🔵 Ánh Xanh", value="Nước nấu ánh lên màu xanh nhạt khó tả.", inline=False)
        embed.add_field(name="💡 Dùng", value=f"`/dung {rdata.COOKING_SHOP_KEY} {recipe_key}` — hoặc `/dut` để đút cho người khác.", inline=False)
        await ctx.send(embed=embed)

    @commands.command(name="nhiem_ma_thach", help="Xem cảm giác ma lực tích tụ trong người. Cú pháp: !nhiem_ma_thach [@người]")
    async def nhiem_ma_thach(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        is_admin = isinstance(ctx.author, discord.Member) and ctx.author.guild_permissions.administrator
        if target.id != ctx.author.id and not is_admin:
            return await ctx.send("❌ Chỉ Admin mới xem được của người khác.")

        level = cooking.get_taint(self.bot, target.id)
        who = "Bạn" if target.id == ctx.author.id else target.mention
        preg = " 🤰 Đang mang thai — cơ thể nhạy với ma lực hơn hẳn." if cooking.is_pregnant(self.bot, target.id) else ""
        text = f"{who}: {cooking.taint_label(level)}{preg}"
        if is_admin:
            text += f"\n*(Admin) mức tích tụ: {round(level)}/100*"
            # 🦠 Ủ bệnh là trạng thái ẨN — chỉ Admin thấy (đọc thuần, không kích hoạt phát bệnh).
            info = cooking.incubation_info(self.bot, target.id)
            if info is not None:
                stage = _INCUBATION_STAGE_LABELS.get(info["stage"], info["stage"])
                text += (
                    f"\n*(Admin) 🦠 đang ủ bệnh: ngày server {info['days_elapsed']:.1f}/{info['days_total']:.0f} "
                    f"· {stage} · sẽ phát mức `{info['severity']}` sau ~{info['real_hours_left']:.1f} giờ thật*"
                )
        await ctx.send(text)

    @commands.command(name="mang_thai", help="[Admin] Bật/tắt cờ mang thai. Cú pháp: !mang_thai on|off @người")
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def mang_thai(self, ctx: commands.Context, state: str, member: discord.Member):
        key = state.strip().lower()
        if key in ("on", "bat", "bật", "1", "true", "yes"):
            cooking.set_pregnant(self.bot, member.id, True)
            msg = f"🤰 Đã **BẬT** cờ mang thai cho {member.mention} — nhạy với nhiễm ma lực nhất."
        elif key in ("off", "tat", "tắt", "0", "false", "no"):
            cooking.set_pregnant(self.bot, member.id, False)
            msg = f"✅ Đã **TẮT** cờ mang thai của {member.mention}."
        else:
            return await ctx.send("❌ Chỉ nhận `on` hoặc `off`. Ví dụ: `!mang_thai on @người`")
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(msg)

    @commands.command(
        name="giai_doc_than_cap",
        help=(
            "[Admin] Ma thuật giải độc THẦN cấp — chữa dứt Bệnh Ma Thạch mọi mức (kể cả Hoá Đá, bệnh nan y) "
            "và gỡ luôn ủ bệnh. Cú pháp: !giai_doc_than_cap @người"
        ),
    )
    @commands.has_permissions(administrator=True)
    @commands.guild_only()
    async def giai_doc_than_cap(self, ctx: commands.Context, member: discord.Member):
        cleared = cooking.divine_cure(self.bot, member.id)
        if not cleared:
            return await ctx.send(f"ℹ️ {member.mention} không mang Bệnh Ma Thạch nào (cũng không đang ủ bệnh) — không có gì để giải.")
        try:
            save_state(self.bot)
        except Exception:
            pass
        await ctx.send(
            f"✨ **Giải Độc Thần Cấp** — {ctx.author.mention} niệm chú lên {member.mention}: "
            f"ma thạch tan rã, đã gỡ sạch: {', '.join(cleared)}.\n"
            "*(Không hồi Sinh Mệnh Tuần — dùng `!treat`/`!heal_all` nếu cần; người đã chết cũng không cứu được.)*"
        )

    @mang_thai.error
    @giai_doc_than_cap.error
    async def _on_mang_thai_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            return await ctx.send("❌ Chỉ **Admin** mới dùng được lệnh này.")
        if isinstance(error, commands.MemberNotFound):
            return await ctx.send("❌ Không tìm thấy người này trong server.")
        raise error


async def setup(bot):
    await bot.add_cog(CookingCog(bot))
