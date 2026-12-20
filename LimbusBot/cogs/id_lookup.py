"""cogs/id_lookup.py

2 lệnh TRA CỨU THUẦN (không sửa state gì) — vá đúng khoảng trống mà `/equip`/`/id` hiện
có KHÔNG lấp được:
    - `/equip <tên id>` chỉ hiện stat SAU KHI đã trang bị xong, không "xem trước" được.
    - `/id` chỉ hiện trạng thái Id ĐANG trang bị, không tra được id khác.
    - `bot.player_collection` (id đã roll trúng/được `/id_give`) từ trước tới giờ CHỈ
      được đọc ngầm ở vài nơi (VD cogs/identity.py::_has_restricted_access() so sánh id
      đang equip) — CHƯA có lệnh nào cho người chơi tự XEM lại mình đang sở hữu id nào.

Tách RIÊNG file, KHÔNG đụng cogs/identity.py hiện có — load độc lập qua
main.py::setup_hook() (thêm "cogs.id_lookup" vào danh sách nạp), theo ĐÚNG quy ước
cogs/heal_all.py, cogs/id_give.py, cogs/mana_admin.py.

📘 Boss Id (data/boss_guide.py::BOSS_ORDER — Shi Faust, Ryōshū, Mortenax, Rodion, Don, QoH Don, Sword Rodion, Rien): `/id_info` hiện thêm
embed "Hướng dẫn đánh" (thuộc tính trong Dungeon, bộ kit, cơ chế riêng, cách đánh). Id thường chỉ hiện embed stat như cũ.

⚠️ CẢ 2 lệnh ĐỀU không giới hạn quyền, ai gõ cũng được — đây là tra cứu, không phải
hành động (không equip/không cấp/không sửa state), giống tinh thần cogs/lcorp_employee.py
(`/lcorp_employee @ai_đó` ai xem cũng được).

`RESTRICTED_IDENTITY_KEYS` import TỪ cogs/identity.py (nguồn duy nhất, KHÔNG định nghĩa
lại 1 danh sách trùng lặp dễ lệch nhau) — an toàn, không gây import vòng vì
cogs/identity.py không import ngược lại module này hay bất kỳ Cog nào khác.
"""
import difflib

import discord
from discord.ext import commands
from discord import app_commands

from data.identities import IDENTITY_DB
from data.sinners import get_sinner_for_identity, sinner_display_name
from data.identity_tiers import get_identity_tier
from config import COLOR_EQUIP
from core.damage_types import damage_badge
from core.ui_helpers import add_field_chunked, annotate_skills_with_coin_badges, annotate_resists_with_damage_badges
from cogs.identity import RESTRICTED_IDENTITY_KEYS
from data.boss_guide import get_boss_guide

# Hiển thị đẹp cho Cấp (data/identity_tiers.py: zayin~waw) — dùng lại đúng thứ tự
# core/corrosion_tiers.py::TIER_ORDER nhưng KHÔNG import module đó (chỉ cần map hiển
# thị, tránh kéo thêm dependency không cần thiết cho 1 module thuần tra cứu).
TIER_DISPLAY_NAMES: dict[str, str] = {
    "zayin": "Zayin", "teth": "Teth", "he": "He", "waw": "Waw", "aleph": "Aleph",
}


def _find_id_key(id_name: str) -> str | None:
    """Tra CHÍNH XÁC (không phân biệt hoa/thường) — trả về None nếu không khớp, để nơi
    gọi tự gợi ý id gần đúng qua difflib thay vì báo lỗi trơ."""
    id_name = id_name.lower()
    return id_name if id_name in IDENTITY_DB else None


def build_boss_guide_embed(id_key: str) -> discord.Embed | None:
    """Embed "Hướng dẫn đánh" cho Boss Id trong Dungeon (data/boss_guide.py). Id thường -> None."""
    g = get_boss_guide(id_key)
    if g is None:
        return None
    embed = discord.Embed(title=f"📘 {g['title']}", description=g["intro"], color=COLOR_EQUIP)
    for name, value in g["fields"]:
        embed.add_field(name=name, value=value, inline=False)
    embed.set_footer(text="Số liệu đọc trực tiếp từ dữ liệu bot · Xem tổng quan mọi Boss Id ở /guide → mục \"Boss Id\".")
    return embed


def _suggest_close_matches(id_name: str, limit: int = 3) -> list[str]:
    """Gợi ý TỐI ĐA `limit` id_key gần đúng nhất với `id_name` gõ sai/thiếu dấu — dùng
    difflib.get_close_matches() (thư viện chuẩn, không cần cài thêm), cutoff thấp
    (0.4) vì tên id thường dài/nhiều từ, gõ thiếu vài chữ vẫn nên gợi ý được."""
    return difflib.get_close_matches(id_name.lower(), IDENTITY_DB.keys(), n=limit, cutoff=0.4)


class IdLookupCog(commands.Cog):
    """Cog chứa 2 lệnh tra cứu: /id_info (tra 1 Id bất kỳ) và /collection (xem Bộ Sưu
    Tập Id đã sở hữu)."""

    def __init__(self, bot):
        self.bot = bot

    def _owns(self, user_id: int, id_key: str) -> bool:
        """True nếu user ĐÃ sở hữu id_key trong bot.player_collection (roll trúng Gacha
        hoặc được `/id_give`) — KHÔNG tính Owner/Admin/Beta Test riêng (những quyền đó
        thuộc cogs/identity.py::_has_restricted_access(), module này chỉ đọc thẳng
        player_collection cho đúng nghĩa "sở hữu thật", không lẫn quyền tạm thời)."""
        return id_key in getattr(self.bot, "player_collection", {}).get(user_id, set())

    # ---------------------------------------------------------------
    # id_info  ->  /id_info  — tra thông tin BẤT KỲ Id nào, KHÔNG cần trang bị.
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="id_info",
        description="Tra thông tin (HP/ATK/DEF/Skill) của BẤT KỲ Id nào, không cần trang bị trước.",
    )
    @app_commands.describe(id_name="Tên Id muốn tra (VD: butler, ardor blossom)")
    async def id_info(self, ctx: commands.Context, *, id_name: str):
        id_key = _find_id_key(id_name)
        if id_key is None:
            suggestions = _suggest_close_matches(id_name)
            hint = (
                "\n💡 Có phải bạn muốn tìm: " + ", ".join(f"`{k}`" for k in suggestions)
                if suggestions else ""
            )
            await ctx.send(f"❌ Không tìm thấy Id `{id_name}`.{hint}", ephemeral=True)
            return

        char = IDENTITY_DB[id_key]
        is_restricted = id_key in RESTRICTED_IDENTITY_KEYS
        owns_it = self._owns(ctx.author.id, id_key)

        title = f"🪪 Thông Tin Id — {char.name}"
        if is_restricted:
            title = f"👑 {title} (Boss Giới Hạn)"

        embed = discord.Embed(title=title, color=COLOR_EQUIP)
        embed.add_field(name="Máu (HP)", value=char.hp, inline=True)
        embed.add_field(name="Tấn Công", value=f"{char.atk} {damage_badge(char.atk_damage_type)}", inline=True)
        embed.add_field(name="Phòng Thủ", value=char.df, inline=True)
        embed.add_field(name="Tốc Độ", value=char.speed, inline=False)
        embed.add_field(name="Kháng Tính", value=annotate_resists_with_damage_badges(char.resists), inline=False)
        add_field_chunked(
            embed, "Kỹ Năng",
            annotate_skills_with_coin_badges(char.skills, getattr(char, "skill_list", None)),
        )

        sinner_key = get_sinner_for_identity(id_key)
        if sinner_key is not None:
            embed.add_field(name="🩸 Sinner", value=sinner_display_name(sinner_key), inline=True)

        tier = get_identity_tier(id_key)
        if tier is not None:
            embed.add_field(name="📊 Cấp (Zayin~Waw)", value=TIER_DISPLAY_NAMES.get(tier, tier.title()), inline=True)

        if is_restricted:
            access_line = (
                "🔓 Bạn **ĐÃ sở hữu** id này (roll trúng Gacha hoặc được cấp) — `/equip` dùng được ngay."
                if owns_it else
                "🔒 Bạn **CHƯA sở hữu** id này — chỉ Owner/Admin, người đã tự Roll trúng, hoặc người "
                "được `/grant_beta` mới `/equip` được."
            )
        else:
            access_line = "✅ Id thường — ai cũng `/equip` được, không cần sở hữu riêng."
        embed.add_field(name="🔑 Quyền Trang Bị", value=access_line, inline=False)

        embed.set_image(url=char.image_url)
        embed.set_footer(text=f"Dùng /equip {id_key} để trang bị (nếu đủ điều kiện) · /id_info dùng để xem trước, KHÔNG tự trang bị.")
        guide_embed = build_boss_guide_embed(id_key)   # 📘 Boss Id: thêm hướng dẫn đánh theo bộ kit trong Dungeon
        if guide_embed is not None:
            await ctx.send(embeds=[embed, guide_embed])
        else:
            await ctx.send(embed=embed)

    # ---------------------------------------------------------------
    # collection  ->  /collection  — xem Bộ Sưu Tập Id đã sở hữu (roll trúng/được cấp).
    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="collection",
        description="Xem Bộ Sưu Tập Id đã sở hữu (roll trúng Gacha hoặc được /id_give) của bạn hoặc người khác.",
    )
    @app_commands.describe(member="Xem Bộ Sưu Tập của người khác (để trống = xem của chính bạn)")
    async def collection(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author
        owned = getattr(self.bot, "player_collection", {}).get(target.id, set())

        who = "Bạn" if target.id == ctx.author.id else target.mention
        embed = discord.Embed(
            title=f"🎴 Bộ Sưu Tập Id — {target.display_name}",
            color=COLOR_EQUIP,
        )

        if not owned:
            embed.description = (
                f"📭 {who} hiện chưa sở hữu Id nào (roll trúng Gacha qua `/gacha`, hoặc được Owner/Admin "
                f"cấp qua `/id_give`) — id thường vẫn `/equip` được bình thường mà không cần sở hữu, "
                f"Bộ Sưu Tập ở đây chỉ tính riêng id đã CHÍNH THỨC roll trúng/được cấp."
            )
            await ctx.send(embed=embed)
            return

        # Sắp theo tên hiển thị cho dễ đọc, KHÔNG theo thứ tự key nội bộ.
        sorted_keys = sorted(owned, key=lambda k: IDENTITY_DB[k].name if k in IDENTITY_DB else k)
        lines = []
        for key in sorted_keys:
            char = IDENTITY_DB.get(key)
            name = char.name if char is not None else f"❓ {key} (id đã ngừng hỗ trợ)"
            badge = "👑 " if key in RESTRICTED_IDENTITY_KEYS else ""
            lines.append(f"{badge}**{name}** (`{key}`)")

        add_field_chunked(embed, f"📜 Đang sở hữu ({len(owned)}/{len(IDENTITY_DB)})", "\n".join(lines))
        embed.set_footer(text="👑 = Id Boss Giới Hạn · Dùng /id_info <tên id> để xem chi tiết stat/Skill.")
        await ctx.send(embed=embed)

    @id_info.error
    @collection.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(IdLookupCog(bot))