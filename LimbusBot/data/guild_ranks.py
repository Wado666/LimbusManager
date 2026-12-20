"""data/guild_ranks.py

Database "Cấp Bậc Mạo Hiểm Giả" (Adventurer Rank) — 9 hạng, lấy ĐÚNG theo hệ thống
Rank-Up của thế giới Shinja Zero (ảnh mô tả người dùng cung cấp):

    1. Nhóm Khởi Đầu         : 🪨 Đá -> 🥉 Đồng
    2. Nhóm Thành Viên Chính Thức : ⚙️ Sắt/Thép -> 🥈 Bạc
    3. Nhóm Tinh Anh (cấp cao nhất TẠI chi nhánh địa phương) : 🥇 Vàng
    4. Nhóm Huyền Thoại (CHỈ xét duyệt tại Tổng Hội, Vương Đô) :
       💠 Bạch Kim -> 🔷 Mithril -> 🏆 Orichalcum/Anh Hùng -> 👑 Cứu Thế

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/guild_quests.py, data/guild_supplies.py, data/clinics.py. core/guild_rank.py (pure
logic, xét điều kiện thăng hạng thật) + cogs/guild_hall.py (lệnh + embed) tự lo phần
còn lại.

===================================================================
CÁCH THĂNG HẠNG (đã chốt theo 4 nhóm cơ chế trong ảnh — xem core/guild_rank.py để biết
CON SỐ ngưỡng thật áp dụng cho từng bước, TOÀN BỘ đều là ƯỚC LƯỢNG BAN ĐẦU/ASSUMPTION,
cùng tinh thần data/identity_tiers.py, chỉnh trực tiếp core/guild_rank.py để cân bằng
lại mà KHÔNG cần sửa gì ở đây):
===================================================================
    Đá -> Đồng -> Sắt/Thép     : Tích luỹ SỐ LƯỢNG nhiệm vụ hoàn thành thành công
                                  (bất kỳ hạng nào) — Tiếp Tân tự báo lên Trưởng Hội xét
                                  duyệt khi đạt đủ mốc, KHÔNG cần nhiệm vụ đặc biệt.
    Sắt/Thép -> Bạc            : Vượt qua NHIỆM VỤ ĐỘT PHÁ THỰC CHIẾN — phải hoàn
                                  thành thành công ÍT NHẤT 1 nhiệm vụ hạng 🟡 Vàng.
    Bạc -> Vàng                : Vượt qua NHIỆM VỤ ĐỘT PHÁ THỰC CHIẾN cấp cao hơn —
                                  phải hoàn thành thành công ÍT NHẤT 1 nhiệm vụ hạng
                                  ⚪✨ Bạch Kim. Vàng là TRẦN mà 1 chi nhánh địa phương
                                  được quyền tự xét duyệt.
    Vàng -> Bạch Kim -> Mithril -> Orichalcum/Anh Hùng
                                  : KỲ THI SÁT HẠCH CỦA TỔNG HỘI — mô phỏng bằng việc
                                  dọn sạch trọn vẹn TỪNG VÙNG của Tháp Zenith
                                  (core/babel_tower.py, data/babel_floors.py::
                                  BABEL_REGIONS): Vùng I Ngoại Vi (tầng 1-200) ->
                                  Bạch Kim, Vùng II Trung Tầng (201-600) -> Mithril,
                                  Vùng III Tầng Sâu (601-1000, VÙNG SÂU NHẤT hiện có)
                                  -> Orichalcum/Anh Hùng.
    Orichalcum/Anh Hùng -> Cứu Thế
                                  : KHÔNG có đường lên tự động — đây là "cấp bậc TỐI
                                  CAO trên danh nghĩa" (như Cứu Thế Abel), chỉ được
                                  phong bởi biến cố/thành tích đặc biệt (Đặc Cách Thăng
                                  Hạng Cấp Tốc, xem docstring core/guild_rank.py) —
                                  CHỈ Admin mới gán được qua lệnh riêng.
"""

RANK_ORDER: list[str] = [
    "da", "dong", "sat_thep", "bac", "vang", "bach_kim", "mithril", "orichalcum", "cuu_the_chu",
]

RANK_DISPLAY_NAMES: dict[str, str] = {
    "da": "🪨 Hạng Đá (Stone Rank)",
    "dong": "🥉 Hạng Đồng (Bronze Rank)",
    "sat_thep": "⚙️ Hạng Sắt/Thép (Iron/Steel Rank)",
    "bac": "🥈 Hạng Bạc (Silver Rank)",
    "vang": "🥇 Hạng Vàng (Gold Rank)",
    "bach_kim": "💠 Hạng Bạch Kim (Platinum Rank)",
    "mithril": "🔷 Hạng Mithril (Mithril Rank)",
    "orichalcum": "🏆 Hạng Orichalcum / Anh Hùng (Hero Rank)",
    "cuu_the_chu": "👑 Cấp Cứu Thế (Savior)",
}

# Tên nhóm hiển thị (xem docstring đầu file) — dùng để gom hạng khi build embed thẻ
# Mạo Hiểm Giả, KHÔNG ảnh hưởng logic thăng hạng.
RANK_GROUP: dict[str, str] = {
    "da": "1. Nhóm Khởi Đầu",
    "dong": "1. Nhóm Khởi Đầu",
    "sat_thep": "2. Nhóm Thành Viên Chính Thức",
    "bac": "2. Nhóm Thành Viên Chính Thức",
    "vang": "3. Nhóm Tinh Anh (cấp cao nhất tại chi nhánh)",
    "bach_kim": "4. Nhóm Huyền Thoại (chỉ Tổng Hội xét duyệt)",
    "mithril": "4. Nhóm Huyền Thoại (chỉ Tổng Hội xét duyệt)",
    "orichalcum": "4. Nhóm Huyền Thoại (chỉ Tổng Hội xét duyệt)",
    "cuu_the_chu": "4. Nhóm Huyền Thoại (chỉ Tổng Hội xét duyệt)",
}

# Flavor text — rút gọn lại từ đúng mô tả trong ảnh người dùng cung cấp.
RANK_FLAVOR: dict[str, str] = {
    "da": "Hạng thấp nhất dành cho tân thủ vừa đăng ký — chỉ số còn quá thấp để tự lập.",
    "dong": "Cấp độ tiếp theo khi đã tích luỹ được một chút kinh nghiệm thực chiến.",
    "sat_thep": "Cấp bậc dành cho mạo hiểm giả tầm trung, đủ khả năng tự lập chiến đấu.",
    "bac": "Cột mốc phân định giữa người yếu và người mạnh — bức tường rào cản của mạo hiểm giả.",
    "vang": "Thứ hạng CAO NHẤT mà 1 chi nhánh Hội địa phương có quyền xét duyệt và cấp chứng nhận.",
    "bach_kim": "Cấp độ của chuyên gia quái thú/thợ săn rồng hàng đầu — phải lên Tổng Hội để thi.",
    "mithril": "Dành cho mạo hiểm giả có sức mạnh tầm cỡ quốc gia, chuyên xử lý thảm hoạ diệt quốc.",
    "orichalcum": "Cấp bậc huyền thoại, xử lý các hiểm hoạ cấp lục địa.",
    "cuu_the_chu": "Cấp bậc TỐI CAO trên danh nghĩa — ví như cấp dành riêng cho Cứu Thế Abel.",
}


def rank_index(rank_key: str | None) -> int:
    """Vị trí của `rank_key` trong RANK_ORDER (0 = Đá, thấp nhất) — -1 nếu rank_key
    None/lạ (chưa đăng ký, hoặc dữ liệu hỏng), an toàn để so sánh (<mọi hạng thật)."""
    if rank_key is None:
        return -1
    try:
        return RANK_ORDER.index(rank_key)
    except ValueError:
        return -1


def next_rank(rank_key: str | None) -> str | None:
    """Hạng KẾ TIẾP ngay sau `rank_key`, None nếu đã ở hạng cao nhất (Cứu Thế) hoặc
    rank_key None/lạ."""
    idx = rank_index(rank_key)
    if idx < 0 or idx + 1 >= len(RANK_ORDER):
        return None
    return RANK_ORDER[idx + 1]


def rank_display(rank_key: str | None) -> str:
    if rank_key is None:
        return "_(Chưa đăng ký làm Mạo Hiểm Giả)_"
    return RANK_DISPLAY_NAMES.get(rank_key, rank_key)


def rank_group(rank_key: str | None) -> str:
    if rank_key is None:
        return "_(Chưa đăng ký)_"
    return RANK_GROUP.get(rank_key, "")


def rank_flavor(rank_key: str | None) -> str:
    if rank_key is None:
        return "Chưa đăng ký làm Mạo Hiểm Giả — ra Quầy Tiếp Tân để bắt đầu từ Hạng Đá."
    return RANK_FLAVOR.get(rank_key, "")