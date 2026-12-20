"""core/game_time.py

Đồng hồ SERVER — thời gian trong thế giới game trôi NHANH HƠN thời gian thật (ISO/real time):

        1 ngày thật  =  TIME_SCALE ngày server        (mặc định 4.5 — chỉnh tuỳ ý trong 4~5)

Dùng cho MỌI thứ được tính theo "ngày/tuần/năm" TRONG THẾ GIỚI (không phải nhịp gameplay
vài phút/vài giờ):
    - 🕰️ Tuổi Thọ Hồn Thư (core/user_level.py::lifespan_remaining_days()).
    - 🦠 Thời gian ủ bệnh Ma Thạch (core/cooking.py — nhiễm rồi ~2 tuần server mới phát bệnh).

⚠️ CỐ Ý KHÔNG áp cho các thanh/đồng hồ đã cân bằng theo GIỜ-PHÚT THẬT: Đói/Khát
(core/hunger.py), tick bào máu thương tổn (core/injury_status.py), hồi chiêu, nhiệm vụ Hội
Mạo Hiểm Giả, tuần ISO của Sinh Mệnh Tuần... — nhân 4.5 lên chúng sẽ phá cân bằng. Muốn
đổi thêm thứ nào sang giờ server thì chỉ cần dùng 2 hàm bên dưới, không cần sửa module này.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py.

===================================================================
TIME_SCALE_ANCHOR — tuỳ chọn, để KHÔNG "truy thu" thời gian đã trôi trước khi tính năng
này ra mắt:
===================================================================
    None (mặc định)  : thang thời gian áp cho TOÀN BỘ quãng đã trôi, kể cả trước khi cập
                       nhật (ai lập Hồn Thư từ trước sẽ bị tính nhanh 4.5 lần cho cả quãng
                       cũ — với server còn trẻ thì chênh lệch rất nhỏ).
    epoch (giây)     : quãng thời gian TRƯỚC mốc này vẫn tính 1:1, chỉ quãng SAU mốc mới
                       nhân TIME_SCALE. VD: TIME_SCALE_ANCHOR = 1790000000.0
"""
import time

TIME_SCALE = 4.5
TIME_SCALE_ANCHOR: float | None = None

SECONDS_PER_DAY = 86400.0
DAYS_PER_YEAR = 365

# 🎂 TUỔI CHÍNH THỨC khi Hồn Thư vừa lập (số NĂM). Tuổi hiển thị = SOUL_START_AGE_YEARS + thời gian
# đã trôi kể từ lúc lập Hồn Thư (ngày server + timeskip). Hồi sinh -> tuổi quay về đúng mốc này.
# CHỈ ảnh hưởng cách HIỂN THỊ tuổi (Hồn Thư, Biên Niên Sử) — KHÔNG đổi Tuổi Thọ
# (user_level.LIFESPAN_INITIAL_DAYS vẫn tính từ lúc lập Hồn Thư).
SOUL_START_AGE_YEARS = 16


def server_days_between(start_epoch: float, end_epoch: float | None = None) -> float:
    """Số NGÀY SERVER đã trôi từ `start_epoch` tới `end_epoch` (mặc định: ngay bây giờ) —
    0.0 nếu `end` không sau `start`. Có tính TIME_SCALE_ANCHOR (xem docstring đầu file)."""
    end = time.time() if end_epoch is None else end_epoch
    if end <= start_epoch:
        return 0.0
    anchor = TIME_SCALE_ANCHOR
    if anchor is None or start_epoch >= anchor:
        return (end - start_epoch) / SECONDS_PER_DAY * TIME_SCALE
    if end <= anchor:
        return (end - start_epoch) / SECONDS_PER_DAY
    before = (anchor - start_epoch) / SECONDS_PER_DAY
    after = (end - anchor) / SECONDS_PER_DAY * TIME_SCALE
    return before + after


def real_seconds_for_server_days(server_days: float) -> float:
    """Cần chờ bao nhiêu GIÂY THẬT (từ bây giờ) để trôi hết `server_days` ngày server —
    dùng để quy đổi ngược khi hiển thị/đặt lịch cho quãng thời gian TƯƠNG LAI."""
    return max(0.0, server_days) * SECONDS_PER_DAY / TIME_SCALE


def format_server_days(server_days: float) -> str:
    """'2 năm 40 ngày' / '13 ngày' — ngày server, làm tròn xuống, tối thiểu '0 ngày'."""
    total = max(0, int(server_days))
    years, days = divmod(total, DAYS_PER_YEAR)
    return f"{years} năm {days} ngày" if years else f"{days} ngày"
