"""core/map_gates.py

"Giấy Thông Hành" (Map Passport) — chặn Cổng (Gate, core/field_position.py) dẫn VÀO 1
số map trong data/channel_maps.py::MAP_GATE_REQUIRED_ROLES nếu người bước qua KHÔNG
giữ ÍT NHẤT 1 role passport hợp lệ cho map đó (quan hệ OR — đủ 1 là được, không cần
đủ hết).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/lcorp_ranks.py:
`member` chỉ cần là 1 object có thuộc tính `.roles` (list các object có `.id`), Cog
truyền vào discord.Member thật khi gọi.

🕳️ "vat_the_an_mon" (giấy thông hành của Vực Thẳm) là NGOẠI LỆ DUY NHẤT — tra THẲNG
config.CORRUPTED_ROLE_ID (role bot TỰ ĐỘNG gán khi 1 người đang Ăn Mòn thật trong
combat, xem config.py) thay vì 1 entry trong config.MAP_PASSPORT_ROLE_IDS, để dùng
CHUNG đúng 1 role, không tạo thêm 1 role trùng lặp ý nghĩa.

===================================================================
CÁCH DÙNG (nơi gọi — Cog xử lý `!move`/tương đương, đứng sau bước resolve_move()
core/field_position.py trả về vị trí mới đã rơi trúng 1 Gate, TRƯỚC khi gọi
apply_gate_teleport()):

    gate = chan_map.gate_at(new_x, new_y, new_z)
    if gate is not None:
        if not map_gates.has_map_passport(ctx.author, gate.target_map_key):
            await ctx.send(
                f"🔒 Cổng dẫn tới **{...display_name...}** yêu cầu giấy thông hành: "
                f"{map_gates.passport_display_line(gate.target_map_key)}."
            )
            # KHÔNG gọi apply_gate_teleport() — người chơi đứng nguyên tại ô vừa bước
            # tới (NGAY TRƯỚC cổng), vẫn ở map cũ, không bị "kẹt cứng" hay mất lượt đi.
        else:
            apply_gate_teleport(field_state, gate)
===================================================================
"""
import config
from data.channel_maps import gate_required_roles

# Passport KHÔNG tra qua config.MAP_PASSPORT_ROLE_IDS mà trỏ thẳng
# config.CORRUPTED_ROLE_ID — xem docstring đầu file.
VAT_THE_AN_MON_KEY = "vat_the_an_mon"

# Tên hiển thị đẹp (kèm emoji) cho từng role KEY — dùng khi báo lỗi "cần giấy thông
# hành X" ở cổng. Role KEY lạ (không nên xảy ra với data hợp lệ) tự fallback về chính
# chuỗi key ở passport_display_line() bên dưới.
PASSPORT_ROLE_DISPLAY_NAMES: dict[str, str] = {
    "vat_the_an_mon": "☣️ Vật Thể Ăn Mòn",
    "nha_nghien_cuu": "🔬 Nhà Nghiên Cứu",
    "truong_nghien_cuu": "🔬 Trưởng Nghiên Cứu",
    "dao_phu": "🪓 Đao Phủ",
    "quan_nguc": "🔑 Quản Ngục",
    "tu_nhan": "⛓️ Tù Nhân",
    "hiep_si": "🛡️ Hiệp Sĩ",
    "truong_hiep_si": "🛡️ Trưởng Hiệp Sĩ",
    "quoc_vuong": "👑 Quốc Vương",
    "truong_lu_doan_phap_su_hoang_gia": "🪄 Trưởng Lữ Đoàn Pháp Sư Hoàng Gia",
    "phap_su_hoang_gia": "🪄 Pháp Sư Hoàng Gia",
}


def _role_id_for_key(role_key: str, bot=None, guild_id: int | None = None) -> int:
    """ID role Discord THẬT ứng với 1 role KEY passport — 0 nếu key lạ hoặc CHƯA cấu
    hình (an toàn, không crash, chỉ coi như "chưa ai qua được bằng role này").

    `bot`/`guild_id` — TÙY CHỌN (mới thêm, xem core/guild_config.py): truyền cả 2 để tra
    ĐÚNG role RIÊNG của server đó trước, fallback `.env` toàn cục nếu chưa có override.
    Không truyền (mặc định) -> hành vi CŨ, chỉ tra `.env`."""
    if bot is not None and guild_id is not None:
        from core import guild_config as gcfg
        if role_key == VAT_THE_AN_MON_KEY:
            return gcfg.get_role_id(bot, guild_id, "corrupted")
        return gcfg.get_role_id(bot, guild_id, "map_passport", role_key)
    if role_key == VAT_THE_AN_MON_KEY:
        return config.CORRUPTED_ROLE_ID
    return config.MAP_PASSPORT_ROLE_IDS.get(role_key, 0)


def is_gate_restricted(map_key: str) -> bool:
    """True nếu `map_key` có ÍT NHẤT 1 yêu cầu giấy thông hành (có mặt trong
    data/channel_maps.py::MAP_GATE_REQUIRED_ROLES)."""
    return bool(gate_required_roles(map_key))


QUOC_VUONG_KEY = "quoc_vuong"


def _is_quoc_vuong(member, bot=None) -> bool:
    guild_id = getattr(getattr(member, "guild", None), "id", None)
    role_id = _role_id_for_key(QUOC_VUONG_KEY, bot=bot, guild_id=guild_id)
    if not role_id:
        return False
    return role_id in {r.id for r in member.roles}


def has_map_passport(member, map_key: str, bot=None) -> bool:
    """True nếu `map_key` KHÔNG giới hạn gì (không có mặt trong
    MAP_GATE_REQUIRED_ROLES), HOẶC `member` đang giữ ÍT NHẤT 1 trong các role passport
    hợp lệ cho map đó.

    `bot` — TÙY CHỌN (mới thêm, xem core/guild_config.py): truyền vào để tra ĐÚNG role
    RIÊNG của server `member.guild`, fallback `.env` toàn cục nếu chưa có override.
    Không truyền (mặc định) -> hành vi CŨ, chỉ tra `.env`.

    👑 NGOẠI LỆ: Quốc Vương (người đứng đầu) LUÔN qua được MỌI cổng, kể cả những map
    KHÔNG liệt "quoc_vuong" trong danh sách yêu cầu của nó (VD Vực Thẳm chỉ liệt "Vật
    Thể Ăn Mòn") — không cần map đó có tên role "quoc_vuong" trong
    MAP_GATE_REQUIRED_ROLES, quyền này áp dụng CHUNG cho TOÀN BỘ cổng."""
    if _is_quoc_vuong(member, bot=bot):
        return True
    required = gate_required_roles(map_key)
    if not required:
        return True
    guild_id = getattr(getattr(member, "guild", None), "id", None)
    member_role_ids = {r.id for r in member.roles}
    for key in required:
        role_id = _role_id_for_key(key, bot=bot, guild_id=guild_id)
        if role_id and role_id in member_role_ids:
            return True
    return False


def passport_display_line(map_key: str) -> str:
    """Chuỗi liệt kê các giấy thông hành HỢP LỆ (nối bằng "hoặc") cho `map_key` — dùng
    để báo lỗi khi chặn cổng. Rỗng ("") nếu map không giới hạn gì — nơi gọi chỉ nên
    hiển thị dòng này sau khi đã tự kiểm `is_gate_restricted()`/`has_map_passport()`
    trả về False."""
    required = gate_required_roles(map_key)
    labels = [PASSPORT_ROLE_DISPLAY_NAMES.get(k, k) for k in required]
    return " hoặc ".join(labels)