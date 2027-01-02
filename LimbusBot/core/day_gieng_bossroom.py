"""core/day_gieng_bossroom.py

Tiện ích trình bày & điều phối không khí #boss-room cho THE WELL: BENEATH L CORP:
- Cây máu trực quan cho Boss / Người chơi / Đồng minh cốt truyện.
- Danh sách người chơi đầu game (Tên · Máu · Kỹ Năng).
- Khoá / mở khoá post Forum (Boss Room chỉ đọc & khoá post điều khiển khi đang Poll).
- Xoá post Boss Room khi kết thúc trận (thắng hoặc thua).
- Thông báo tổng kết sinh tử: TRÒ CHƠI KẾT THÚC + Số người còn sống.
"""
from __future__ import annotations

import logging
from typing import Any

import discord

LOG = logging.getLogger("LimbusBot.day_gieng_bossroom")


def render_hp_bar(current: int, maximum: int, *, width: int = 10, masked: bool = False) -> str:
    """Vẽ thanh máu trực quan kiểu Boss Room."""
    if masked:
        return "`[??????????]` **??? HP**"
    maximum = max(1, int(maximum))
    current = max(0, min(int(current), maximum))
    filled = int(round((current / maximum) * width))
    empty = max(0, width - filled)
    pct = int(round((current / maximum) * 100))
    return f"{'🟩' * filled}{'⬛' * empty} `{current}/{maximum} HP` (**{pct}%**)"


def format_roster_list(guild: discord.Guild, members: list[int], bot: Any) -> str:
    """Dựng khối '# Danh Sách Người Chơi' ngay sau hướng dẫn đầu game."""
    equips = getattr(bot, "player_equips", {}) or {}
    from data.identities import IDENTITY_DB
    lines = ["# Danh Sách Người Chơi", "**Tên · Máu · Kỹ Năng**"]
    if not members:
        lines.append("*(Chưa có ai trong đội)*")
        return "\n".join(lines)
    for uid in members:
        member = guild.get_member(uid)
        mention = member.mention if member else f"<@{uid}>"
        eq_key = equips.get(uid)
        ident = IDENTITY_DB.get(eq_key) if eq_key else None
        if ident is not None:
            hp_txt = f"{ident.hp} HP"
            id_txt = f"{ident.name}"
        else:
            hp_txt = "??? HP"
            id_txt = "Chưa `/equip`"
        lines.append(f"• {mention} | ❤️ `{hp_txt}` | `{id_txt}`")
    lines.append("-# Đã sẵn sàng chưa? Mọi tương tác chiến đấu thực hiện tại post địa điểm L Corp.")
    return "\n".join(lines)


def format_damage_report(
    attacker: str,
    target: str,
    damage: int,
    hp_before: int,
    hp_after: int,
    max_hp: int,
    *,
    masked: bool = False,
    skill_name: str | None = None,
    staggered: bool = False,
    aoe_targets: int = 1,
) -> str:
    """Format báo cáo sát thương kịch tính kiểu Black Silence / Dongrang cho Boss Room."""
    sk = f" bằng **`{skill_name}`**" if skill_name else ""
    aoe = f" *(AoE · {aoe_targets} mục tiêu)*" if aoe_targets > 1 else ""
    lines = [
        f"⚔️ **{attacker}** tấn công **{target}**{sk}{aoe} — gây **`{damage}` sát thương**!",
    ]
    if masked:
        lines.append(f"HP **{target}:** {render_hp_bar(hp_after, max_hp, masked=True)}")
    else:
        lines.append(f"HP **{target}:** `{hp_before}` → `{hp_after}/{max_hp}`")
        lines.append(render_hp_bar(hp_after, max_hp))
    if staggered:
        lines.append("💥 **STAGGER! Mục tiêu tạm thời choáng váng — cơ hội phản công!**")
    return "\n".join(lines)


def format_drama_callout(kind: str, boss_name: str, detail: str = "") -> str:
    """Thông báo kịch tính: chuyển Phase, chuẩn bị tuyệt kỹ mạnh, Stagger, hoặc báo động."""
    if kind == "phase":
        return f"```ansi\n[CHUYỂN PHA] {boss_name}\n```\n**{boss_name}** thay đổi hình thái! {detail}".strip()
    if kind == "charge":
        return f"⚠️ **CẢNH BÁO!** **{boss_name}** đang tích lực cho một đòn đánh cực mạnh! {detail}".strip()
    if kind == "stagger":
        return f"💥 **{boss_name} đã bị Stagger / Bất động!** {detail}".strip()
    return f"**{boss_name}:** {detail}".strip()


def format_boss_room_end(
    boss_name: str,
    *,
    victory: bool,
    alive_count: int,
    total_count: int,
) -> str:
    """Tổng kết cuối trận Elite / Boss trong Boss Room."""
    header = "BOSS ĐÃ BỊ ĐÁNH BẠI" if victory else "TỔ ĐỘI ĐÃ GỤC NGÃ"
    return (
        f"```ansi\n[{header}] {boss_name}\n```\n"
        f"**TRÒ CHƠI KẾT THÚC**\n"
        f"**Số người còn sống:** `{alive_count}/{total_count}`"
    )


async def set_thread_locked(channel: Any, locked: bool) -> bool:
    """Khoá / mở khoá thread Forum (an toàn khi thiếu quyền hoặc không phải Thread)."""
    if not isinstance(channel, discord.Thread):
        return False
    try:
        if channel.locked != locked:
            await channel.edit(locked=locked)
        return True
    except Exception:
        LOG.warning("Không đổi được trạng thái lock của thread %s", getattr(channel, "id", "?"), exc_info=True)
        return False


async def pin_starter_message(channel: Any, pinned: bool) -> bool:
    """Ghim / bỏ ghim tin nhắn đầu tiên của post Forum (an toàn khi thiếu quyền)."""
    if not isinstance(channel, discord.Thread):
        return False
    try:
        msg = channel.starter_message
        if msg is None:
            msg = await channel.fetch_message(channel.id)
        if msg is None:
            return False
        if pinned and not msg.pinned:
            await msg.pin()
        elif not pinned and msg.pinned:
            await msg.unpin()
        return True
    except Exception:
        return False


async def create_locked_boss_room(
    forum: discord.ForumChannel,
    boss_name: str,
    control_mention: str,
    intro_text: str,
) -> discord.Thread | None:
    """Tạo post Boss Room riêng bị LOCK (chỉ đọc) & GHIM tin đầu tiên."""
    try:
        kwargs: dict[str, Any] = {
            "content": (
                f"```ansi\n[BOSS ROOM] {boss_name}\n```\n"
                f"{intro_text}\n"
                f"-# Post này **chỉ đọc** (bị khoá). Ra lệnh `!slots` / `!skill` / `!attack` tại {control_mention}."
            ),
        }
        if forum.flags.require_tag and forum.available_tags:
            kwargs["applied_tags"] = forum.available_tags[:1]
        created = await forum.create_thread(name=f"🔒 Boss Room · {boss_name}"[:100], **kwargs)
        thread = created.thread
        try:
            await created.message.pin()
        except Exception:
            pass
        await set_thread_locked(thread, True)
        return thread
    except Exception:
        LOG.warning("Không tạo được post Boss Room cho %s", boss_name, exc_info=True)
        return None


# Không khí cốt truyện riêng cho từng tầng 1 -> 20 (hiển thị ngay trong Boss Room khi vào trận)
FLOOR_COMBAT_AMBIENCE: dict[int, str] = {
    1: "-# *Tầng 1 · Sảnh Tiếp Tân: Đèn trắng sáng lạnh. Cuốn sổ chấm công vẫn mở ở trang đầu tiên.*",
    2: "-# *Tầng 2 · Ban Điều Khiển: Mùi sơn mới chưa khô hẳn. Bóng đèn lồng lắc lư trước ghế trống.*",
    3: "-# *Tầng 3 · Ban Thông Tin: Tường dán chi chít giấy ghi chú bị gạch xoá tên người thử.*",
    4: "-# *Tầng 4 · Ban Thông Tin (Sâu): Không khí nhiễu như màn hình mất sóng. Chữ “tình nguyện” vẫn còn nguyên.*",
    5: "-# *Tầng 5 · Ban An Toàn: Tiếng búa gõ cầu chì vang vọng từ thang máy bảo trì.*",
    6: "-# *Tầng 6 · Ban An Toàn (Sâu): Mùi cồn nồng đặc. Những chiếc ly xếp thành hàng im lìm.*",
    7: "-# *Tầng 7 · Ban Đào Tạo: Bảng nội quy cũ nứt toác, dòng “Không được nhắm mắt” bị khoanh đỏ.*",
    8: "-# *Tầng 8 · Ban Đào Tạo (Sâu): Tiếng chuông điện thoại cũ vẫn đổ đều trong khoảng không.*",
    9: "-# *Tầng 9 · Ban Trung Tâm: Đèn đỏ phủ kín hành lang. Mùi trà đen thoảng nhẹ qua khe thông gió.*",
    10: "-# *Tầng 10 · Ban Trung Tâm (Sâu): Hai chiếc ghế gỗ nhỏ kê sát nhau. Vết sáp đỏ còn mới.*",
    11: "-# *Tầng 11 · Ban Kỷ Luật: Tiếng quạt gió rít đều trên trần bê tông nứt nẻ.*",
    12: "-# *Tầng 12 · Ban Kỷ Luật (Sâu): Áo khoác đỏ vắt trên ghế trống. Thanh đại kiếm chắn ngang cửa.*",
    13: "-# *Tầng 13 · Ban Phúc Lợi: Đèn cảnh báo nhấp nháy cạnh chiếc cần gạt chưa ai dám chạm.*",
    14: "-# *Tầng 14 · Ban Phúc Lợi (Sâu): Mùi thuốc súng mới đè lên mùi rỉ sắt của buồng giam.*",
    15: "-# *Tầng 15 · Ban Ghi Chép: Cánh bướm trắng lướt qua kẽ cửa trong ánh sáng mờ.*",
    16: "-# *Tầng 16 · Ban Ghi Chép (Sâu): Mười chiếc quan tài mở nắp. Con số trên bảng điểm danh là mười một.*",
    17: "-# *Tầng 17 · Ban Khai Thác: Sợi dây ròng rọc sắt kéo căng xuống khoảng tối không đáy.*",
    18: "-# *Tầng 18 · Ban Khai Thác (Sâu): Ấm trà đang sôi bên mép giếng. Một tách đã rót sẵn.*",
    19: "-# *Tầng 19 · Ban Kiến Trúc: Mặt sàn hoá thành nước phẳng lặng. Một giọng nữ gọi khẽ từ dưới sâu.*",
    20: "-# *Tầng 20 · Trọng Tài: Không còn tầng nào bên dưới. Ánh vàng đổ xuống từ cuốn sổ đang mở.*",
}


def get_floor_ambience(floor: int) -> str:
    return FLOOR_COMBAT_AMBIENCE.get(int(floor or 1), FLOOR_COMBAT_AMBIENCE[1])


# Thoại cốt truyện xen giữa trận đánh (mỗi mốc bắn 1 lần để tránh combat khô khan)
COMBAT_STORY_LINES: dict[str, dict[str, str]] = {
    "vergilius": {
        "open": "**Vergilius:** “Đứng vững đi. Nơi dưới chân các ngươi không khoan nhượng với kẻ run tay.”",
        "75": "**Vergilius:** “Khá đấy. Đã lâu rồi ta mới thấy có người không lùi trước ánh nhìn này.”",
        "50": "**Vergilius:** “Ta đã nói rồi — ta không đi để giúp các ngươi thắng. Ta đi để kiểm tra xem các ngươi có đủ sức lôi nhau ra không.”",
        "25": "*Hơi thở của Huyết Dạ lắng xuống. Thanh kiếm khẽ hạ thấp một tấc.*\n**Vergilius:** “...Đủ rồi. Đừng chết quá sớm ở bên trong.”",
        "stagger": "*Ánh đỏ trong mắt Vergilius khẽ chớp. Một sơ hở hiếm hoi.*\n**Vergilius:** “...Không tệ.”",
    },
    "kali": {
        "open": "**Kali:** “Đứng sau lưng tôi. Thứ trước mặt không phải loại các người quen đánh đâu.”",
        "75": "**Kali:** “Vẫn còn thở được à? Tốt. Cứ giữ nhịp đó.”",
        "50": "**Kali:** “Đừng nhìn xác dưới đất. Nhìn vào lưỡi kiếm của tôi.”",
        "25": "*Khăn lau kiếm đã đỏ thẫm, nhưng cô vẫn không lùi.*\n**Kali:** “...Chưa xong đâu.”",
        "stagger": "**Kali:** “Nhanh lên! Đánh vào đúng lúc này!”",
    },
    "garion": {
        "open": "**Garion:** “Mời thử đi. Cho ta xem hai mươi tầng dưới lòng đất đã dạy các ngươi điều gì.”",
        "75": "**Garion:** “Thú vị. Các ngươi chống trả lâu hơn những dòng ta từng đọc trong sổ.”",
        "50": "*Tiếng muỗng bạc khẽ chạm thành sứ.*\n**Garion:** “Đừng nhắm mắt. Gương mặt các ngươi lúc này... mới thật sự là con người.”",
        "25": "**Garion:** “Gần lắm rồi. Thêm một chút nữa... để ta xem kết cục không có trong sổ sẽ trông ra sao.”",
        "stagger": "*Cuốn sổ trên tay Garion khẽ lật trang bởi gió.*\n**Garion:** “...Ồ?”",
    },
    "lantern_don": {
        "open": "**Don Đèn:** “Hiệp sĩ đã đến! Đừng sợ bóng tối — hãy nhìn vào ngọn đèn của ta!”",
        "75": "**Don Đèn:** “Nàng đã bước lên trước... ta không thể đứng sau được!”",
        "50": "-# *Ngọn đèn rung nhẹ. Mùi sơn mới thoáng qua giữa tiếng va chạm.*",
        "25": "**Don Đèn:** “Trang cuối... vẫn chưa ai viết cả...”",
        "stagger": "*Đèn lồng chao đảo mạnh — ánh sáng rơi loang lổ trên nền gạch.*",
    },
    "talisman": {
        "open": "**Sinclair:** “Đừng... đừng lại gần! Tôi thấy chữ trên tay tôi đang nhúc nhích!”",
        "75": "**Sinclair:** “Các người... vẫn là đồng đội tôi, đúng không?”",
        "50": "-# *Một lá bùa đỏ rơi xuống đất. Chữ trên đó mờ dần.*",
        "25": "**Sinclair:** “Hãy gọi tên tôi... đừng chỉ đỡ đòn!”",
        "stagger": "*Lá bùa trên mắt cậu khẽ rách — bàn tay đang run dừng hẳn.*",
    },
    "sloshing_ishmael": {
        "open": "**Ishmael:** “Nói nhỏ thôi... đừng để tôi nhớ ra hôm nay là ngày nào.”",
        "75": "**Ishmael:** “Uống thêm một ngụm nữa... có lẽ sẽ hết đau.”",
        "50": "-# *Tiếng giọt nước rơi xuống đáy ly — tách... tách...*",
        "25": "**Ishmael:** “Tôi không muốn tỉnh lại... vì tỉnh rồi chỉ còn một chiếc ly trống.”",
        "stagger": "*Cô loạng choạng tựa vào quầy gỗ, vỏ lon lăn dài.*",
    },
    "regret_faust": {
        "open": "**Faust:** “Phương án thứ ba mươi tám: đứng chắn trước điện thoại.”",
        "75": "**Faust:** “Mọi con đường đều dẫn đến mất mát. Các người vẫn muốn đi sao?”",
        "50": "-# *Phấn trắng rơi lả tả khỏi đầu ngón tay cô.*",
        "25": "**Faust:** “Tôi... không biết phải đặt ống nghe xuống thế nào.”",
        "stagger": "*Tiếng chuông điện thoại đột ngột im bặt trong hai nhịp thở.*",
    },
    "in the name of love and hate - don quixote": {
        "open": "**Don:** “Các người lớn cũng đến để hứa rồi bỏ đi sao?!”",
        "75": "**Don:** “Nếu không ai giữ lời, vậy để ta làm kẻ xấu!”",
        "50": "-# *Hai cây sáp màu lăn khỏi góc phòng tối.*",
        "25": "**Don:** “Ta chỉ muốn... có người ở lại đến ngày mai thôi mà...”",
        "stagger": "*Cây trượng hạ xuống. Giọng cô khẽ lạc đi.*",
    },
    "the sword sharpened with tears - rodion": {
        "open": "**Rodion:** “Bước lùi đi. Chiếc ghế sau lưng tôi không phải dành cho người lạ.”",
        "75": "**Rodion:** “Chị ấy bảo tôi giữ chỗ. Tôi chưa bao giờ rời đi!”",
        "50": "-# *Mùi cà phê nguội phảng phất từ túi chiếc áo khoác đỏ.*",
        "25": "**Rodion:** “Nếu chị ấy không về... tôi cũng không biết mình đứng đây làm gì nữa.”",
        "stagger": "*Mũi đại kiếm cày xuống sàn bê tông toé lửa.*",
    },
    "magic_bullet_outis": {
        "open": "**Outis:** “Đứng vào đội hình! Ở đây không có chỗ cho sự thương hại.”",
        "75": "**Outis:** “Một mạng đổi một con đường sạch — đó là toán học của chiến trường.”",
        "50": "-# *Tiếng vỏ đạn đồng rơi keng xuống mặt bàn sắt.*",
        "25": "**Outis:** “...Viên thứ bảy. Ta chưa từng nghĩ mình sẽ chần chừ.”",
        "stagger": "*Nòng súng khẽ hạ xuống một góc nhỏ.*",
    },
    "solemn lament": {
        "open": "**Yi Sang:** “Bướm trắng đang đếm số người bước vào phòng.”",
        "75": "**Yi Sang:** “Chẳng ai muốn mở nắp quan tài sớm hơn giờ hẹn.”",
        "50": "-# *Cánh bướm trắng đậu nhẹ lên vai một người trong đội rồi tan đi.*",
        "25": "**Yi Sang:** “Nếu các vị còn nhớ... xin hãy khóc thay cho cả phần tôi.”",
        "stagger": "*Hàng quan tài khẽ rung lên trong im lặng.*",
    },
    "ardor blossom": {
        "open": "**Faust:** “Giếng này sâu lắm. Nhưng Faust sẽ kéo ánh sáng lên — dù chỉ một lần.”",
        "75": "**Faust:** “Sợi dây ròng rọc đang nóng dần lên. Đừng buông tay.”",
        "50": "-# *Từ đáy giếng vọng lên tiếng nước — như tiếng người gọi tên.*",
        "25": "**Faust:** “Nếu người ở tương lai đọc được... vậy là đủ rồi.”",
        "stagger": "*Ánh sáng vàng nhạt chớp tắt hai lần trước khi bùng lại.*",
    },
    "_default": {
        "open": "-# *Không khí trong cơ sở L Corp đột ngột nặng hẳn xuống. Kẻ địch đã nhận ra sự hiện diện của đội.*",
        "75": "-# *Đòn đánh đầu tiên đã để lại vết nứt. Nó bắt đầu phản kháng dữ dội hơn.*",
        "50": "-# *Áp lực tăng vọt — nhịp thở của cả đội đều nặng lại.*",
        "25": "-# *Chỉ còn một chút nữa thôi. Đừng lùi bước ngay lúc này.*",
        "stagger": "-# *Một khoảnh khắc sơ hở! Đây là cơ hội để cả đội dồn sát thương.*",
    },
}


def _pick_combat_line_key(enemy: dict[str, Any]) -> str:
    ek = str(enemy.get("equip_key", "") or "").lower()
    if ek in COMBAT_STORY_LINES:
        return ek
    name = str(enemy.get("name", "") or "").lower()
    for k in COMBAT_STORY_LINES:
        if k != "_default" and k in name:
            return k
    if "garion" in name or "arbiter" in name:
        return "garion"
    if "vergilius" in name:
        return "vergilius"
    if "kali" in name or "red mist" in name:
        return "kali"
    if "lantern" in name:
        return "lantern_don"
    if "sinclair" in name or "talisman" in name:
        return "talisman"
    if "ishmael" in name or "slosh" in name:
        return "sloshing_ishmael"
    if "regret" in name:
        return "regret_faust"
    if "outis" in name or "magic bullet" in name:
        return "magic_bullet_outis"
    if "yi sang" in name or "solemn" in name:
        return "solemn_lament"
    return "_default"


def pop_combat_story_lines(drun: Any) -> list[str]:
    """Lấy các câu thoại cốt truyện đúng mốc (mở màn / 75% / 50% / 25% / Stagger), mỗi mốc chỉ bắn 1 lần."""
    sent: set[str] = getattr(drun, "_dg_story_lines_sent", None)
    if sent is None:
        sent = set()
        drun._dg_story_lines_sent = sent

    enemy = (getattr(drun, "enemies", {}) or {}).get(1)
    if not enemy:
        return []
    key = _pick_combat_line_key(enemy)
    pack = COMBAT_STORY_LINES.get(key) or COMBAT_STORY_LINES["_default"]

    out: list[str] = []
    hp = max(0, int(enemy.get("hp", 0)))
    max_hp = max(1, int(enemy.get("max_hp", 1)))
    pct = hp / max_hp
    st = enemy.get("status") or {}
    staggered = bool(enemy.get("staggered") or st.get("stun", 0) > 0)

    def _emit(tag: str) -> None:
        if tag in sent:
            return
        line = pack.get(tag) or COMBAT_STORY_LINES["_default"].get(tag)
        if line:
            sent.add(tag)
            out.append(line)

    if getattr(drun, "turn", 1) <= 2:
        _emit("open")
    if staggered:
        _emit("stagger")
    if hp > 0:
        if pct <= 0.25:
            _emit("25")
        elif pct <= 0.50:
            _emit("50")
        elif pct <= 0.75:
            _emit("75")
    return out


async def post_boss_room_turn_update(
    bot: Any,
    drun: Any,
    buf: dict[str, Any] | None,
    outcome: dict[str, Any],
    control_channel: Any = None,
) -> None:
    """Đẩy báo cáo sát thương, cây máu & cảnh báo kịch tính mỗi lượt vào post 🔒 Boss Room."""
    cog = bot.get_cog("DayGiengCog") if hasattr(bot, "get_cog") else None
    if cog is None:
        return
    # Tìm run theo multi_control_id, fallback sang control_channel.id / drun.channel_id / guild.id
    ctrl_id = getattr(drun, "multi_control_id", None) or getattr(control_channel, "id", None) or getattr(drun, "channel_id", None)
    dg_run = None
    for r in getattr(cog, "runs", {}).values():
        if ctrl_id and (r.control_thread_id == ctrl_id or r.active_thread_id == ctrl_id or r.lobby_thread_id == ctrl_id or r.boss_room_thread_id == ctrl_id):
            dg_run = r
            break
    if dg_run is None and control_channel is not None and getattr(control_channel, "guild", None) is not None:
        dg_run = getattr(cog, "runs", {}).get(control_channel.guild.id)
    if dg_run is None or not dg_run.boss_room_thread_id:
        return
    br_thread = bot.get_channel(dg_run.boss_room_thread_id)
    if br_thread is None:
        try:
            br_thread = await bot.fetch_channel(dg_run.boss_room_thread_id)
        except Exception:
            return

    story_floor = int(getattr(dg_run, "floor", 0) or getattr(drun, "story_floor", 0) or 1)
    cur_turn = getattr(drun, "turn", "?")
    _sig = (
        cur_turn,
        tuple((u, max(0, int(p.get("hp", 0)))) for u, p in sorted((getattr(drun, "players", {}) or {}).items())),
        tuple((e, max(0, int(en.get("hp", 0)))) for e, en in sorted((getattr(drun, "enemies", {}) or {}).items())),
        bool(outcome.get("cleared")),
        bool(outcome.get("wiped")),
    )
    if _sig == getattr(drun, "_dg_br_last_sig", None) and not outcome.get("cleared") and not outcome.get("wiped"):
        return
    drun._dg_br_last_sig = _sig

    lines: list[str] = [f"```ansi\n[TẦNG {story_floor} · TURN {cur_turn}] KẾT QUẢ GIAO CHIẾN\n```"]
    if int(getattr(drun, "turn", 1) or 1) <= 2:
        lines.append(get_floor_ambience(story_floor))

    # Theo dõi HP lượt trước để báo cáo chính xác sát thương Boss gây ra & từng người nhận
    prev_p_hp: dict[int, int] = dict(getattr(drun, "_dg_prev_player_hp", {}) or {})
    prev_e_hp: dict[int, int] = dict(getattr(drun, "_dg_prev_enemy_hp", {}) or {})
    boss_main = (getattr(drun, "enemies", {}) or {}).get(1, {})
    boss_label = str(boss_main.get("name") or "Boss")

    dmg_taken_lines: list[str] = []
    total_boss_dmg = 0
    for uid, p in (getattr(drun, "players", {}) or {}).items():
        cur_hp = max(0, int(p.get("hp", 0)))
        if uid in prev_p_hp:
            lost = prev_p_hp[uid] - cur_hp
            if lost > 0:
                total_boss_dmg += lost
                dmg_taken_lines.append(
                    f"↳ **{p['name']}** nhận **`{lost}` sát thương** từ **{boss_label}** (`{prev_p_hp[uid]}` → `{cur_hp}`)"
                )
        prev_p_hp[uid] = cur_hp
    drun._dg_prev_player_hp = prev_p_hp

    # Cập nhật cây máu Boss
    for eid, enemy in (getattr(drun, "enemies", {}) or {}).items():
        masked = bool(enemy.get("display_stats_masked"))
        hp = max(0, int(enemy.get("hp", 0)))
        max_hp = max(1, int(enemy.get("max_hp", 1)))
        st = enemy.get("status") or {}
        staggered = bool(enemy.get("staggered") or st.get("stun", 0) > 0)
        lines.append(f"👹 **{enemy['name']}** — {render_hp_bar(hp, max_hp, masked=masked)}")
        if eid in prev_e_hp and not masked:
            e_lost = prev_e_hp[eid] - hp
            if e_lost > 0:
                lines.append(f"↳ **{enemy['name']}** mất **`{e_lost}` HP** (`{prev_e_hp[eid]}` → `{hp}`)")
        prev_e_hp[eid] = hp
        if staggered:
            lines.append("💥 **STAGGER! Kẻ địch tạm thời bất động — cơ hội dồn sát thương!**")
        elif not masked and max_hp > 0 and hp / max_hp <= 0.35 and hp > 0:
            lines.append(f"⚠️ **CẢNH BÁO!** **{enemy['name']}** bị dồn vào đường cùng — chuẩn bị tung chiêu cực mạnh!")

    # Tổng sát thương phe người chơi gây ra lượt này
    if isinstance(buf, dict):
        units = buf.get("units") or {}
        total = sum(d.get("dmg", 0) for d in units.values()) + int(buf.get("other_dmg", 0) or 0)
        if total > 0:
            top = sorted(units.items(), key=lambda kv: -kv[1].get("dmg", 0))[:3]
            who = ", ".join(
                f"**{drun.players[u]['name']}** (`{d['dmg']}`)"
                for u, d in top if u in drun.players and d.get("dmg", 0) > 0
            )
            lines.append(f"⚔️ Tổng sát thương gây ra: **`{total}`**" + (f" · {who}" if who else ""))

    drun._dg_prev_enemy_hp = prev_e_hp
    if total_boss_dmg > 0:
        lines.append("")
        lines.append(f"🩸 **{boss_label}** gây tổng **`{total_boss_dmg}` sát thương** trong lượt này:")
        lines.extend(dmg_taken_lines)

    # 👁️ Áp lực lên ID siêu trâu (max_hp >= 1000):
    # gây sát thương chuẩn theo % Max HP xuyên giáp DEF cao để Boss / Elite / Dị Thể không bị "gãi 3 sát thương".
    if not outcome.get("cleared") and not outcome.get("wiped"):
        e0_p = (getattr(drun, "enemies", {}) or {}).get(1, {})
        ek_p = str(e0_p.get("equip_key", "") or "").lower()
        en_p = str(e0_p.get("name", "") or "").lower()
        if int(e0_p.get("hp", 0)) > 0:
            if "vergilius" in ek_p or "vergilius" in en_p:
                pressure_pct, min_tdmg, p_title = 0.12, 120, "Áp lực Huyết Dạ"
            elif "kali" in ek_p or "red mist" in en_p:
                pressure_pct, min_tdmg, p_title = 0.10, 100, "Áp lực Huyết Vụ"
            elif "garion" in ek_p or "garion" in en_p:
                pressure_pct, min_tdmg, p_title = 0.10, 100, "Áp lực Trọng Tài"
            else:
                pressure_pct, min_tdmg, p_title = 0.06, 60, "Áp lực Xuyên Giáp"
            pressure_lines: list[str] = []
            for uid, p in (getattr(drun, "players", {}) or {}).items():
                pmhp = max(1, int(p.get("max_hp", 1)))
                php = int(p.get("hp", 0))
                if php > 0 and pmhp >= 1000:
                    tdmg = max(min_tdmg, int(round(pmhp * pressure_pct)))
                    new_hp = max(0, php - tdmg)
                    p["hp"] = new_hp
                    prev_p_hp[uid] = new_hp
                    pressure_lines.append(
                        f"↳ **{p['name']}** chịu **`{tdmg}` sát thương chuẩn** ({int(pressure_pct * 100)}% Max HP) từ {p_title} của **{e0_p.get('name', 'Boss')}** (`{php}` → `{new_hp}`)"
                    )
            if pressure_lines:
                lines.append("")
                lines.append(f"👁️ **{p_title} ({e0_p.get('name', 'Boss')}):**")
                lines.extend(pressure_lines)
                drun._dg_prev_player_hp = prev_p_hp

    # Cây máu người chơi & đồng minh cốt truyện
    lines.append("")
    for uid, p in (getattr(drun, "players", {}) or {}).items():
        hp = max(0, int(p.get("hp", 0)))
        mhp = max(1, int(p.get("max_hp", 1)))
        tag = "★" if p.get("is_story_ally") else "•"
        status_txt = "💀 *Gục ngã*" if hp <= 0 else render_hp_bar(hp, mhp, width=8)
        lines.append(f"{tag} **{p['name']}:** {status_txt}")

    # Thoại cốt truyện xen giữa trận đấu (tránh combat khô khan)
    story_lines = pop_combat_story_lines(drun)
    if story_lines:
        lines.append("")
        lines.extend(story_lines)

    # Nếu trận kết thúc -> chốt TRÒ CHƠI KẾT THÚC ngay trong Boss Room
    if outcome.get("cleared") or outcome.get("wiped"):
        humans = [p for p in drun.players.values() if not p.get("is_story_ally")]
        alive_h = sum(1 for p in humans if p.get("hp", 0) > 0)
        e0 = (drun.enemies or {}).get(1, {})
        lines.append("")
        lines.append(format_boss_room_end(
            e0.get("name", "Boss"),
            victory=bool(outcome.get("cleared") and not outcome.get("wiped")),
            alive_count=alive_h,
            total_count=len(humans) or 1,
        ))

    try:
        await br_thread.send(content="\n".join(lines)[:1950])
    except Exception:
        LOG.warning("Không gửi được cập nhật lượt vào Boss Room %s", dg_run.boss_room_thread_id, exc_info=True)

    # 👁️ Luật chung & điều kiện CLEAR cho tất cả ải:
    # - MỌI ải (Vergilius, Kali, Garion, Elite, Dị Thể): quá 20 lượt (turn > 20) -> giết sạch đội hình!
    # - Vergilius & Kali:
    #     * Trong 5 lượt đầu (turn <= 5): hạ dưới 50% HP -> CLEAR
    #     * Quá 5 lượt (6 <= turn <= 20): phải hạ dưới 30% HP -> CLEAR
    # - Garion Nhánh A: trụ đủ 10 lượt (turn >= 11) trong vòng 20 lượt -> CLEAR
    if not outcome.get("cleared") and not outcome.get("wiped") and not getattr(drun, "_dg_trial_done", False):
        e0 = (drun.enemies or {}).get(1, {})
        ek = str(e0.get("equip_key", "") or "").lower()
        en = str(e0.get("name", "") or "").lower()
        ename = str(e0.get("name", "Boss"))
        hp = int(e0.get("hp", 0))
        mhp = max(1, int(e0.get("max_hp", 1)))
        ratio = hp / mhp
        turn = int(getattr(drun, "turn", 1) or 1)
        humans = [p for p in drun.players.values() if not p.get("is_story_ally")]
        any_alive = any(p.get("hp", 0) > 0 for p in humans) if humans else True
        guild = getattr(br_thread, "guild", None)

        is_vg_gate = ("vergilius" in ek or "vergilius" in en)
        is_kali_trial = ("kali" in ek or "red mist" in en)
        is_garion_a = (dg_run.chapter_index >= 11) and ("garion" in ek or "garion" in en) and dg_run.garion_branch() == "A"

        if any_alive and guild is not None:
            if turn > 20:
                # ❌ Quá 20 lượt -> tận diệt toàn bộ đội hình (áp dụng cho TẤT CẢ ải)
                drun._dg_trial_done = True
                for p in drun.players.values():
                    p["hp"] = 0
                if is_vg_gate:
                    skill_wipe = "Funeral for a Dead Bloodfiend"
                    quote = "**Vergilius:** *“Đã quá 20 lượt. Với chừng đó thực lực... ta không thể để các ngươi bước xuống dưới.”*"
                elif is_kali_trial:
                    skill_wipe = "Greater Split: Horizontal [E.G.O]"
                    quote = "**Kali:** *“Quá 20 lượt rồi. Chừng đó thì không đi nổi đâu.”*"
                elif "garion" in ek or "garion" in en:
                    skill_wipe = "Pillar of the Arbiter"
                    quote = "**Garion:** *“Đủ rồi. Màn trình diễn đã quá hạn.”*"
                else:
                    skill_wipe = "Bộc Phát Toàn Diện"
                    quote = f"**{ename}** vượt quá giới hạn chịu đựng — áp lực nuốt chửng cả phòng!"
                exec_txt = (
                    f"```ansi\n[TẬN DIỆT · QUÁ 20 LƯỢT] {skill_wipe} — {ename}\n```\n"
                    f"{quote}\n"
                    f"🩸 **{ename}** tung **`{skill_wipe}`** — **quét sạch toàn bộ tổ đội (0 HP)!**"
                )
                try:
                    await br_thread.send(content=exec_txt)
                except Exception:
                    pass
                story_ch = guild.get_channel_or_thread(dg_run.active_thread_id) if dg_run.active_thread_id else None
                if story_ch is not None and story_ch.id != br_thread.id:
                    try:
                        await story_ch.send(content=exec_txt)
                    except Exception:
                        pass
                await cog.wipe_run_posts(
                    guild,
                    dg_run,
                    f"Trận đấu với **{ename}** vượt quá **20 lượt** — cả đội bị tận diệt bởi **`{skill_wipe}`**!",
                )
            elif (is_vg_gate or is_kali_trial) and ((turn <= 5 and ratio < 0.50) or (5 < turn <= 20 and ratio < 0.30)):
                drun._dg_trial_done = True
                await cog.handle_event_battle_cleared(guild, br_thread, drun, {"cleared": True, "trial_passed": True})
            elif is_garion_a and turn >= 11:
                drun._dg_trial_done = True
                await cog.handle_event_battle_cleared(guild, br_thread, drun, {"cleared": True, "trial_passed": True})




# Poll sinh tử giữa trận RIÊNG cho từng bộ kit / nhân vật (áp dụng cả 20 tầng)
MIDFIGHT_POLLS: dict[str, dict[str, Any]] = {
    "vergilius": {
        "prompt": "Vergilius bật Shin (心) - The Red Gaze! Ánh đỏ & hơi nóng Superthermogenesis phủ khắp cổng!",
        "options": [
            ("clash_head", "Chặn nhịp I Shall Open the Path (dồn lực clash)", {"pw_team": 2}, "*Vergilius khẽ gật đầu — Mang [望] dâng cao nhưng đòn đội vững hơn.* **(+2 Power đội)**"),
            ("cleanse_bleed", "Giữ bình tĩnh hạ Burn & Bleed trước E.G.O", {"sp_team": 12, "cleanse_team": True}, "*Cả đội dập tắt hơi nóng & cầm máu trước khi Lavacrum Sanguinis bùng nổ.* **(+12 SP, giảm Burn/Bleed)**"),
            ("name_it", "Nhắc tới lý do bước vào L Corp", {"pw_enemy": -2}, "*Lưỡi Gladius rực đỏ khựng lại một thoáng rất nhỏ.* **(-2 Power Vergilius)**"),
        ],
    },
    "kali": {
        "prompt": "Kali bật Shin (心) — E.G.O Manifested: The Red Mist! Greater Split: Horizontal sắp quét ngang!",
        "options": [
            ("match_pace", "Bám nhịp Onrush / Focus Spirit của cô", {"pw_team": 2}, "*“Tốt. Ít ra các người không chạy.”* **(+2 Power đội)**"),
            ("protocol_guard", "Chờ Protocol: Courage to Defend mở Shield", {"hp_pct_team": 0.15}, "*Lá chắn hiện ra giữa biển đỏ.* **(+15% HP đội)**"),
            ("endure_bleed", "Giữ nhịp thở né Bleed từ Greater Split", {"sp_team": 15, "cleanse_team": True}, "*Vai cô thả lỏng hơn đôi chút.* **(+15 SP, giảm Bleed)**"),
        ],
    },
    "garion": {
        "prompt": "Garion đặt ấm trà xuống. Những sợi Lock & Fairy bắt đầu khép lại quanh đội!",
        "options": [
            ("break_lock", "Dồn toàn lực chặt đứt sợi Lock trước!", {"pw_team": 2}, "*Những mắt xích rạn nứt dưới đòn đồng loạt.* **(+2 Power đội)**"),
            ("dont_blink", "Mở to mắt nhìn thẳng — không quay đi", {"sp_team": 18, "pw_enemy": -1}, "*Garion khẽ nhướng mày: “Khá lắm.”* **(+18 SP, -1 Power địch)**"),
            ("read_names", "Đọc to những Thẻ Tên đã nhặt được", {"hp_pct_team": 0.12, "pw_team": 1}, "*Mặt bàn trà rung lên khe khẽ.* **(+12% HP, +1 Power đội)**"),
        ],
    },
    "lantern_don": {
        "prompt": "Ngọn đèn của Don bùng sáng giữa hành lang tối — nó đang dụ đội bước vào bẫy!",
        "options": [
            ("cover_eyes", "Che mắt, đánh theo tiếng chân", {"pw_enemy": -2}, "*Don chưng hửng vì không ai bị ánh đèn hút lại.* **(-2 Power Don)**"),
            ("follow_light", "Gọi tên hiệp sĩ để giữ ánh đèn dịu xuống", {"sp_team": 14}, "*Ngọn đèn ngừng chao đảo, ấm trở lại.* **(+14 SP đội)**"),
            ("snuff_lure", "Phá tan bóng ảo trước ngọn đèn", {"pw_team": 2}, "*Lớp sương vàng vỡ tan!* **(+2 Power đội)**"),
        ],
    },
    "talisman": {
        "prompt": "Lá bùa trên tay Sinclair đỏ rực — cậu ta sắp không phân biệt được địch và ta!",
        "options": [
            ("call_name", "Gọi lớn tên Sinclair!", {"pw_enemy": -2, "sp_team": 8}, "*Tay cậu khựng lại giữa không trung.* **(-2 Power địch, +8 SP)**"),
            ("hold_talisman", "Giữ chặt cổ tay ngăn lá bùa bùng nổ", {"hp_pct_team": 0.15}, "*Vết bỏng dịu lại, cả đội giữ được máu.* **(+15% HP đội)**"),
            ("share_truth", "Chấp nhận nỗi sợ rồi xông lên", {"pw_team": 2}, "*Ánh mắt cậu tỉnh táo trở lại trong khoảnh khắc.* **(+2 Power đội)**"),
        ],
    },
    "sloshing_ishmael": {
        "prompt": "Chiếc thùng rỗng trên vai Ishmael rung lắc dữ dội — mùi cồn đặc quánh cả phòng!",
        "options": [
            ("ground_self", "Nín thở, đứng thấp tránh sóng nước", {"pw_enemy": -2}, "*Cơn sóng đổ sập sượt qua đầu cả đội.* **(-2 Power địch)**"),
            ("sober_voice", "Nói sự thật thay vì an ủi giả tạo", {"sp_team": 15}, "*Ishmael im bặt, thôi không bịt tai nữa.* **(+15 SP đội)**"),
            ("break_barrel", "Đánh vỡ thùng rỗng chặn nhịp hồi sức", {"pw_team": 2}, "*Gỗ mục văng tung toé trên quầy.* **(+2 Power đội)**"),
        ],
    },
    "regret_faust": {
        "prompt": "Tiếng chuông điện thoại trong phòng 8 reo chói tai — Faust chuẩn bị tung chiêu quá tải!",
        "options": [
            ("pick_phone", "Nhấc ống nghe lên ngắt nhịp tính toán", {"pw_enemy": -2}, "*Đường dây lặng đi đúng hai nhịp thở.* **(-2 Power địch)**"),
            ("stay_calm", "Giữ bình tĩnh bỏ qua tiếng nhiễu", {"sp_team": 14, "cleanse_team": True}, "*Đầu óc cả đội nhẹ hẳn.* **(+14 SP, gỡ debuff nhẹ)**"),
            ("break_board", "Đập tan bảng tính ba mươi bảy phương án", {"pw_team": 2}, "*Bụi phấn bay mù mịt!* **(+2 Power đội)**"),
        ],
    },
    "in the name of love and hate - don quixote": {
        "prompt": "Đôi mắt Don chuyển đỏ vì hận thù — cô chuẩn bị phóng tia sáng quét sạch phòng!",
        "options": [
            ("no_promise", "Không hứa suông — chỉ khẳng định đang ở đây", {"pw_enemy": -2, "sp_team": 10}, "*Tia sáng yếu đi rõ rệt.* **(-2 Power địch, +10 SP)**"),
            ("shield_chairs", "Đứng chắn trước hai chiếc ghế gỗ nhỏ", {"hp_pct_team": 0.18}, "*Đội vững vàng bảo vệ điều cô trân trọng.* **(+18% HP đội)**"),
            ("meet_gaze", "Đón lấy đòn đánh bằng tất cả thực lực", {"pw_team": 2}, "*Ánh thép va vào ánh sáng tóe lửa!* **(+2 Power đội)**"),
        ],
    },
    "the sword sharpened with tears - rodion": {
        "prompt": "Rodion siết thanh đại kiếm lạnh buốt — cô nhất quyết không nhường chiếc ghế trống!",
        "options": [
            ("side_step", "Tránh khỏi đường chém thẳng rồi phản công", {"pw_team": 2}, "*Khoảng trống mở ra ngay dưới sống kiếm!* **(+2 Power đội)**"),
            ("honor_coat", "Nhắc tới chiếc áo khoác đỏ trên ghế", {"pw_enemy": -2}, "*Bàn tay Rodion hơi chùng xuống.* **(-2 Power địch)**"),
            ("hold_line", "Lấy lại hơi thở sau loạt chém dồn dập", {"sp_team": 14}, "*Đội ổn định nhịp thở kịp thời.* **(+14 SP đội)**"),
        ],
    },
    "magic_bullet_outis": {
        "prompt": "Outis nạp viên đạn đồng thứ sáu — nòng súng bắt đầu lia qua cả đội hình!",
        "options": [
            ("spread_out", "Tản đội hình giảm thương vong lan", {"hp_pct_team": 0.15}, "*Viên đạn sượt qua vai thay vì xuyên thẳng.* **(+15% HP đội)**"),
            ("step_together", "Đứng cạnh nhau không bỏ lại ai", {"pw_enemy": -2, "sp_team": 10}, "*Outis khẽ khựng lại trước câu hỏi cũ.* **(-2 Power địch, +10 SP)**"),
            ("rush_muzzle", "Lao vào áp sát trước khi kịp bóp cò", {"pw_team": 2}, "*Đội khoá góc bắn hoàn hảo!* **(+2 Power đội)**"),
        ],
    },
    "solemn_lament": {
        "prompt": "Đàn bướm trắng phủ kín màn hình — tiếng súng đôi vang lên từ hàng quan tài!",
        "options": [
            ("listen_silence", "Lắng nghe tiếng bướm để đọc hướng đạn", {"pw_enemy": -2}, "*Loạt đạn thứ nhất trật khỏi đội hình.* **(-2 Power địch)**"),
            ("grieve_with", "Đặt tay lên ngực, không lẩn tránh nỗi buồn", {"sp_team": 16}, "*Nhịp tim cả đội chậm lại, rõ ràng hơn.* **(+16 SP đội)**"),
            ("shatter_coffins", "Đánh bật nắp quan tài để áp sát Yi Sang", {"pw_team": 2}, "*Bướm trắng tán loạn khắp căn phòng!* **(+2 Power đội)**"),
        ],
    },
    "ardor_blossom": {
        "prompt": "Chiếc gàu kéo ngôi sao bùng cháy — nhiệt độ quanh mép giếng tăng vọt!",
        "options": [
            ("hold_rope", "Nắm chặt sợi ròng rọc giữ ánh sáng lại", {"hp_pct_team": 0.15, "sp_team": 10}, "*Ánh lửa không thiêu đốt mà sưởi ấm cả đội.* **(+15% HP, +10 SP)**"),
            ("brace_heat", "Tản khỏi tâm vụ nổ hoa lửa", {"pw_enemy": -2}, "*Sóng nhiệt lướt qua phía trên.* **(-2 Power địch)**"),
            ("push_through", "Xuyên thẳng qua màn lửa tiến công!", {"pw_team": 2}, "*Đòn đánh xuyên phá ánh sao!* **(+2 Power đội)**"),
        ],
    },
    "_default": {
        "prompt": "Dị Thể L Corp quá tải buồng giam — tín hiệu cảnh báo nhấp nháy đỏ!",
        "options": [
            ("push", "Dồn lực trấn áp trước khi nó vỡ phong toả!", {"pw_team": 2}, "*Cả đội dồn toàn lực lao lên!* **(+2 Power đội)**"),
            ("guard", "Củng cố hàng ngũ & ổn định tinh thần", {"sp_team": 12}, "*Tinh thần đội vững vàng trở lại.* **(+12 SP đội)**"),
            ("observe", "Đọc nhịp công kích để giảm áp lực", {"pw_enemy": -1}, "*Áp lực từ Dị Thể hạ xuống.* **(-1 Power địch)**"),
        ],
    },
}


# Poll tăng dần theo máu Boss (75% -> 50% -> 25% -> 10%): máu càng thấp, poll càng nhiều & kịch tính hơn.
ESCALATING_MIDFIGHT_POLLS: dict[str, dict[str, dict[str, Any]]] = {
    "vergilius": {
        "hp75": {
            "prompt": "Vergilius siết chặt thanh Gladius — hơi nóng bắt đầu làm mờ không khí quanh cổng!",
            "options": [
                ("hold_stance", "Giữ vững đội hình đón nhịp công đầu", {"sp_team": 10}, "*Vergilius khẽ nheo mắt: “Không tệ.”* **(+10 SP đội)**"),
                ("test_edge", "Chủ động Clash thử lực lưỡi kiếm đỏ", {"pw_team": 1}, "*Tia lửa đỏ bắn tung toé!* **(+1 Power đội)**"),
                ("read_gaze", "Đọc ánh mắt The Red Gaze để giảm áp lực", {"pw_enemy": -1}, "*Nhịp chém chậm lại một nhịp.* **(-1 Power Vergilius)**"),
            ],
        },
        "hp25": {
            "prompt": "Máu rực quanh Vergilius — Lavacrum Sanguinis đang bùng nổ! Drown in Blood sắp quét cả đội!",
            "options": [
                ("brace_blood", "Dựng lá chắn tập trung giảm Bleed", {"hp_pct_team": 0.15, "cleanse_team": True}, "*Cả đội cắn răng đứng vững giữa cơn mưa máu.* **(+15% HP, giảm Bleed/Burn)**"),
                ("counter_mang", "Dồn toàn bộ tài nguyên cắt nhịp Mang!", {"pw_team": 3}, "*Một đòn phản công liều mạng xuyên qua biển đỏ!* **(+3 Power đội)**"),
                ("stand_tall", "Không ai được lùi bước trước The Red Gaze", {"sp_team": 20}, "*Ánh mắt ông khựng lại thoáng chốc.* **(+20 SP đội)**"),
            ],
        },
        "hp10": {
            "prompt": "⚠️ KHOẢNH KHẮC SINH TỬ — Funeral for a Dead Bloodfiend! Cả cổng L Corp rung chuyển dữ dội!",
            "options": [
                ("all_in", "Dồn toàn lực cho đòn cuối cùng!", {"pw_team": 4}, "*Không còn đường lui — tất cả vì một nhát chém!* **(+4 Power đội)**"),
                ("protect_all", "Đứng chắn bảo vệ đồng đội đến hơi thở cuối", {"hp_pct_team": 0.25, "sp_team": 15}, "*Mọi người kéo nhau đứng dậy lần nữa.* **(+25% HP, +15 SP)**"),
                ("remind_vow", "Gọi to lời hứa trước khi bước vào giếng", {"pw_enemy": -3}, "*Lưỡi kiếm đỏ hạ xuống chỉ nửa tấc.* **(-3 Power Vergilius)**"),
            ],
        },
    },
    "kali": {
        "hp75": {
            "prompt": "Kali xoay Mimicry trên vai — tiếng gió rít lên trước cơn bão chém!",
            "options": [
                ("brace_wind", "Hạ trọng tâm chống đòn chém đầu", {"sp_team": 10}, "*“Đứng cũng khá vững đấy.”* **(+10 SP đội)**"),
                ("push_clash", "Bước lên nhận đòn trực diện", {"pw_team": 1}, "*Khoé môi cô nhếch lên rất nhẹ.* **(+1 Power đội)**"),
                ("watch_stance", "Đọc hướng bước chân Onrush", {"pw_enemy": -1}, "*Cô hơi chững lại.* **(-1 Power Kali)**"),
            ],
        },
        "hp25": {
            "prompt": "E.G.O Manifested: The Red Mist rực sáng! Greater Split sắp xé đôi hành lang!",
            "options": [
                ("split_focus", "Tản đội hình né vùng quét chính", {"hp_pct_team": 0.15, "cleanse_team": True}, "*Đòn chém sượt qua vai cả đội!* **(+15% HP, giảm Bleed)**"),
                ("answer_mist", "Dồn toàn lực đáp trả Huyết Vụ", {"pw_team": 3}, "*Tia thép giao nhau vang dội!* **(+3 Power đội)**"),
                ("breathe", "Ổn định tinh thần giữ nhịp thở", {"sp_team": 20}, "*“Khá lắm, chưa bỏ chạy à.”* **(+20 SP đội)**"),
            ],
        },
        "hp10": {
            "prompt": "⚠️ KHOẢNH KHẮC SINH TỬ — Huyết Vụ đạt đỉnh điểm!",
            "options": [
                ("final_clash", "Đọ chiêu cuối cùng với The Red Mist!", {"pw_team": 4}, "*Cả hành lang lặng đi trong một giây.* **(+4 Power đội)**"),
                ("hold_line", "Dìu nhau trụ qua cơn sóng đỏ", {"hp_pct_team": 0.25}, "*Không ai gục thêm nữa.* **(+25% HP đội)**"),
                ("speak_truth", "Nhắc cô lý do cả đội đi tới tận đây", {"pw_enemy": -3}, "*Mũi kiếm khựng lại.* **(-3 Power Kali)**"),
            ],
        },
    },
    "garion": {
        "hp75": {
            "prompt": "Garion khẽ gõ ngón tay lên tách trà. Áp lực từ The Head tràn ngập tầng 20!",
            "options": [
                ("steady_mind", "Giữ đầu óc tỉnh táo trước uy áp", {"sp_team": 12}, "*“Tạm được.”* **(+12 SP đội)**"),
                ("test_chain", "Thử chặt một mắt xích Fairy", {"pw_team": 1}, "*Sợi xích kêu leng keng.* **(+1 Power đội)**"),
                ("watch_pour", "Quan sát động tác rót trà để né nhịp", {"pw_enemy": -1}, "*Ánh mắt Garion hơi dừng lại.* **(-1 Power Garion)**"),
            ],
        },
        "hp25": {
            "prompt": "Những sợi Lock & Pillar xiết chặt quanh sàn đấu — không gian gần như bị khoá cứng!",
            "options": [
                ("shatter_pillar", "Đánh vỡ cột Pillar trước khi khép lại!", {"pw_team": 3}, "*Mảnh đá văng tung toé!* **(+3 Power đội)**"),
                ("recover_breath", "Lấy lại hơi thở dưới áp lực Arbiter", {"hp_pct_team": 0.15, "sp_team": 15}, "*Đội gượng dậy kịp thời.* **(+15% HP, +15 SP)**"),
                ("refuse_kneel", "Không khuất phục trước The Head", {"pw_enemy": -2}, "*Tách trà nứt nhẹ.* **(-2 Power Garion)**"),
            ],
        },
        "hp10": {
            "prompt": "⚠️ KHOẢNH KHẮC SINH TỬ — Phán quyết cuối cùng của Arbiter of The Head!",
            "options": [
                ("break_fate", "Dồn tất cả phá vỡ xiềng xích!", {"pw_team": 4}, "*Đòn cuối xé rách màn tối!* **(+4 Power đội)**"),
                ("shield_team", "Che chắn cho đồng đội còn đứng vững", {"hp_pct_team": 0.25}, "*Đội giữ được mạng sống.* **(+25% HP đội)**"),
                ("invoke_names", "Gọi to mọi cái tên đã mang từ Tầng 1", {"pw_enemy": -3}, "*Đôi mắt Garion thoáng dao động.* **(-3 Power Garion)**"),
            ],
        },
    },
    "_default": {
        "hp75": {
            "prompt": "Kẻ địch bắt đầu nghiêm túc — áp lực quanh phòng tăng rõ rệt!",
            "options": [
                ("push", "Áp sát giữ nhịp tấn công!", {"pw_team": 1}, "*Cả đội giành lại thế chủ động!* **(+1 Power đội)**"),
                ("steady", "Giữ vững tinh thần đội hình", {"sp_team": 10}, "*Tinh thần cả đội ổn định hơn.* **(+10 SP đội)**"),
                ("read", "Đọc trước nhịp đánh tiếp theo", {"pw_enemy": -1}, "*Đối thủ mất đi sự chủ động.* **(-1 Power địch)**"),
            ],
        },
        "hp25": {
            "prompt": "Máu kẻ địch tụt sâu — nó điên cuồng giải phóng sức mạnh cuối!",
            "options": [
                ("burst", "Dồn sát thương kết liễu ngay!", {"pw_team": 3}, "*Cả đội tổng tấn công!* **(+3 Power đội)**"),
                ("heal", "Ổn định vết thương trước khi quá muộn", {"hp_pct_team": 0.15, "cleanse_team": True}, "*Cả đội kịp hồi sức.* **(+15% HP, giảm debuff)**"),
                ("disrupt", "Ngắt nhịp chiêu bộc phát", {"pw_enemy": -2}, "*Đòn bộc phát bị giảm lực rõ rệt!* **(-2 Power địch)**"),
            ],
        },
        "hp10": {
            "prompt": "⚠️ KHOẢNH KHẮC SINH TỬ — Đối thủ đã cận kề sụp đổ!",
            "options": [
                ("finish", "Toàn lực tung đòn quyết định!", {"pw_team": 4}, "*Một đòn duy nhất để kết thúc!* **(+4 Power đội)**"),
                ("survive", "Giữ mạng sống trước đòn hấp hối", {"hp_pct_team": 0.25, "sp_team": 15}, "*Mọi người cố gắng đứng vững.* **(+25% HP, +15 SP)**"),
                ("suppress", "Khoá chặt đòn phản kháng cuối cùng", {"pw_enemy": -3}, "*Sức công kích của nó tụt mạnh!* **(-3 Power địch)**"),
            ],
        },
    },
}


async def maybe_trigger_midfight_poll(bot: Any, control_channel: Any, drun: Any, outcome: dict[str, Any]) -> None:
    """Mở chuỗi Poll sinh tử tăng dần theo mốc HP Boss/Elite (75% -> 50% -> 25% -> 10%),
    tự khoá post điều khiển trong lúc bỏ phiếu (3 phút). Mỗi lượt chỉ mở tối đa 1 Poll."""
    if outcome.get("cleared") or outcome.get("wiped") or getattr(drun, "_dg_trial_done", False):
        return
    enemy = (getattr(drun, "enemies", {}) or {}).get(1)
    if not enemy:
        return
    hp = int(enemy.get("hp", 0))
    max_hp = max(1, int(enemy.get("max_hp", 1)))
    if hp <= 0:
        return
    ratio = hp / max_hp

    sent: set[str] = getattr(drun, "_dg_midpoll_sent_stages", None)
    if sent is None:
        sent = set()
        drun._dg_midpoll_sent_stages = sent

    thresholds = (("hp10", 0.10), ("hp25", 0.25), ("hp50", 0.50), ("hp75", 0.75))
    crossed = [(lbl, val) for lbl, val in thresholds if ratio <= val and lbl not in sent]
    if not crossed:
        return

    # Tìm dg_run TRƯỚC để chắc chắn Boss Room còn mở (tuyệt đối không bắn Poll sau khi đã đóng Boss Room)
    cog = bot.get_cog("DayGiengCog") if hasattr(bot, "get_cog") else None
    dg_run = None
    if cog is not None:
        ctrl_id = getattr(drun, "multi_control_id", None) or getattr(control_channel, "id", None)
        for r in getattr(cog, "runs", {}).values():
            if ctrl_id and (r.control_thread_id == ctrl_id or r.active_thread_id == ctrl_id or r.lobby_thread_id == ctrl_id):
                dg_run = r
                break

    guild = getattr(control_channel, "guild", None)
    if dg_run is None and cog is not None and guild is not None:
        dg_run = getattr(cog, "runs", {}).get(guild.id)
    if dg_run is not None and not dg_run.boss_room_thread_id:
        return

    # Chọn mốc kịch tính nhất đang vượt qua (ưu tiên thấp nhất) & đánh dấu các mốc cao hơn đã qua
    stage_lbl, _stage_val = crossed[0]
    for lbl, _val in crossed:
        sent.add(lbl)
    if stage_lbl == "hp50":
        drun.bossroom_midpoll_done = True

    from core import day_gieng_cinema as cinema

    voters = dg_run.members if dg_run is not None else [
        uid for uid, p in drun.players.items() if not p.get("is_story_ally") and uid > 0
    ]

    async def _wipe_on_timeout():
        if cog is not None and dg_run is not None and guild is not None:
            await cog.wipe_run_posts(guild, dg_run, "Quá **3 phút** không ai bỏ phiếu quyết định sinh tử giữa trận!")

    kit_key = _pick_combat_line_key(enemy)
    if stage_lbl == "hp50":
        poll_cfg = MIDFIGHT_POLLS.get(kit_key) or MIDFIGHT_POLLS["_default"]
    else:
        poll_cfg = (
            (ESCALATING_MIDFIGHT_POLLS.get(kit_key) or {}).get(stage_lbl)
            or ESCALATING_MIDFIGHT_POLLS["_default"][stage_lbl]
        )

    # Gửi Poll TRỰC TIẾP TRONG 🔒 Boss Room (run_poll tự tạm mở khoá để vote rồi khoá lại + khoá post Điều khiển)
    poll_channel = control_channel
    if dg_run is not None and guild is not None and dg_run.boss_room_thread_id:
        br_ch = guild.get_channel_or_thread(dg_run.boss_room_thread_id)
        if br_ch is not None:
            poll_channel = br_ch

    pct_txt = int(round(ratio * 100))
    await cinema.send_rp_block(
        poll_channel,
        format_drama_callout(
            "charge",
            enemy["name"],
            f"HP còn **{pct_txt}%** — Đội chỉ có **3 phút** để quyết định hướng hành động!",
        ),
    )
    picked, _ = await cinema.run_poll(
        poll_channel,
        prompt=poll_cfg["prompt"],
        options=[(k, lbl) for k, lbl, _eff, _rep in poll_cfg["options"]],
        allowed_voters=voters,
        timeout=180.0,
        tag=f"midfight_{kit_key}_{stage_lbl}",
        lock_while_voting=True,
        on_timeout_wipe=_wipe_on_timeout,
    )
    if picked is None:
        return
    chosen = next((row for row in poll_cfg["options"] if row[0] == picked), poll_cfg["options"][0])
    _k, _lbl, eff, reply = chosen

    action_logs: list[str] = []
    # Loại bỏ các tag buff/debuff cũ "(+2 Power đội)" khỏi lời thoại để phản ánh ĐÚNG nhân quả hành động thật
    import re as _re
    clean_reply = _re.sub(r"\s*\*\*\([+-]?\d+[^)]*\)\*\*", "", reply).strip()

    # Tên chiêu thật theo bộ kit Boss để thực thi đúng nhân quả trong cảnh
    _heavy_skills = {
        "vergilius": {"hp75": "Scorching Incision", "hp50": "I Shall Open the Path", "hp25": "Drown in Blood", "hp10": "Funeral for a Dead Bloodfiend"},
        "kali": {"hp75": "Upstanding Slash", "hp50": "Onrush", "hp25": "Greater Split: Vertical", "hp10": "Greater Split: Horizontal [E.G.O]"},
        "garion": {"hp75": "Fairy & Lock", "hp50": "Chain & Executioners", "hp25": "Pillar", "hp10": "Pillar of the Arbiter"},
    }
    boss_skill_name = (_heavy_skills.get(kit_key) or {}).get(stage_lbl) or "Đòn Trọng Kích"

    def _deal_boss_damage(pct: float, label: str) -> None:
        _tot = 0
        for p in drun.players.values():
            php = int(p.get("hp", 0))
            if php <= 0:
                continue
            pmhp = max(1, int(p.get("max_hp", 1)))
            raw = max(20, int(round(pmhp * pct)))
            st = p.setdefault("status", {})
            sh = int(st.get("shield", 0) or 0)
            if sh > 0:
                absorbed = min(sh, raw)
                st["shield"] = sh - absorbed
                raw -= absorbed
            new_php = max(0, php - raw)
            p["hp"] = new_php
            _tot += raw
            if raw > 0:
                action_logs.append(f"↳ **{p['name']}** chịu **`{raw}` HP** từ **`{label}`** (`{php}` → `{new_php}`)")
        if _tot == 0:
            action_logs.append(f"🛡️ Toàn đội đã **chặn trọn** **`{label}`** bằng lá chắn!")

    def _deal_team_damage(pct: float, label: str) -> None:
        _e_hp = int(enemy.get("hp", 0))
        _e_max = max(1, int(enemy.get("max_hp", 1)))
        if _e_hp <= 0:
            return
        _floor = 1 if enemy.get("immortal") else 0
        dmg = max(45, int(round(_e_max * pct)))
        new_ehp = max(_floor, _e_hp - dmg)
        enemy["hp"] = new_ehp
        action_logs.append(f"⚔️ **{label}** gây **`{dmg}` sát thương** lên **{enemy['name']}** (`{_e_hp}` → `{new_ehp}` HP)")

    # ⚔️ NHÂN QUẢ THẬT theo đúng hành động người chơi chọn (không buff/debuff chỉ số suông)
    if eff.get("pw_team"):
        # Người chơi chọn lao vào Clash / đánh trực diện -> hai bên ĐẤU CHIÊU THẬT
        intensity = max(1, int(eff["pw_team"]))
        team_pct = 0.05 if intensity == 1 else (0.08 if intensity == 2 else (0.11 if intensity == 3 else 0.15))
        boss_pct = 0.06 if intensity == 1 else (0.10 if intensity == 2 else (0.14 if intensity == 3 else 0.18))
        action_logs.append(f"💥 **GIAO CHIÊU:** Đội lao vào đối đầu trực diện với **`{boss_skill_name}`** của **{enemy['name']}**!")
        _deal_team_damage(team_pct, "Đòn hợp lực Clash")
        _deal_boss_damage(boss_pct, boss_skill_name)
    elif eff.get("pw_enemy"):
        # Người chơi chọn gọi tên / ngắt nhịp / làm khựng lại -> HỦY ĐÒN của Boss trong nhịp này
        enemy.setdefault("status", {})["stun"] = 1
        enemy["staggered"] = True
        enemy["action"] = {"type": "stagger_skip", "value": 0}
        action_logs.append(f"⏸️ **`{boss_skill_name}` BỊ NGẮT NHỊP!** **{enemy['name']}** khựng lại (**Stagger 1 lượt**), đòn đánh bị huỷ!")
    elif eff.get("cleanse_team") or eff.get("hp_pct_team"):
        # Người chơi chọn cầm máu / né đòn / che chắn -> chỉ xử lý đúng việc né, cầm máu, chắn đòn
        if eff.get("cleanse_team"):
            for p in drun.players.values():
                st = p.get("status")
                if isinstance(st, dict):
                    for dk in ("burn", "bleed", "tremor"):
                        if st.get(dk, 0) > 0:
                            st[dk] = max(0, int(st[dk]) - 5)
            action_logs.append("🩹 Cả đội **dập lửa & cầm máu** (gỡ mạnh **Burn / Bleed / Tremor**).")
        if eff.get("hp_pct_team"):
            pct = float(eff["hp_pct_team"])
            for p in drun.players.values():
                if p.get("hp", 0) > 0:
                    mhp = max(1, int(p.get("max_hp", 1)))
                    healed = int(round(mhp * pct))
                    p["hp"] = min(mhp, int(p["hp"]) + healed)
            action_logs.append(f"💚 Cả đội **chỉnh đốn lại vết thương** (+{int(round(pct * 100))}% HP).")
        # Boss vẫn tung đòn nhẹ sượt qua do đội lùi lại xử lý vết thương
        _deal_boss_damage(0.05, f"{boss_skill_name} (sượt qua)")
    else:
        # Người chơi chọn giữ thế thủ / chắn đòn -> dựng khiên đỡ trực tiếp đòn mạnh của Boss
        for p in drun.players.values():
            if p.get("hp", 0) > 0:
                st = p.setdefault("status", {})
                sh = max(30, int(round(max(1, int(p.get("max_hp", 1))) * 0.14)))
                st["shield"] = int(st.get("shield", 0) or 0) + sh
        action_logs.append(f"🛡️ Cả đội **dựng thế phòng thủ** đón trọn **`{boss_skill_name}`**!")
        _deal_boss_damage(0.12, boss_skill_name)

    # Đồng bộ lại snapshot HP để lượt sau báo cáo sát thương chính xác
    drun._dg_prev_player_hp = {u: max(0, int(p.get("hp", 0))) for u, p in (getattr(drun, "players", {}) or {}).items()}
    drun._dg_prev_enemy_hp = {e: max(0, int(en.get("hp", 0))) for e, en in (getattr(drun, "enemies", {}) or {}).items()}

    out_txt = clean_reply + ("\n" + "\n".join(action_logs) if action_logs else "")
    await cinema.send_rp_block(poll_channel, out_txt)
    if poll_channel is not control_channel:
        try:
            await control_channel.send(content=f"📊 Poll **{enemy['name']}** đã chốt tại {getattr(poll_channel, 'mention', 'Boss Room')} — đã mở khoá điều khiển!")
        except Exception:
            pass

