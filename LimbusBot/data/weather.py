"""data/weather.py

Dữ liệu, bảng xác suất Markov, và văn phong bản tin cho hệ Thời Tiết (core/weather.py + cogs/weather.py).
"""
from __future__ import annotations

SLOT_NAMES: dict[int, str] = {
    6: "Buổi Sáng",
    12: "Buổi Trưa – Chiều",
    19: "Buổi Tối & Đêm",
}

BULLETIN_INTROS: dict[int, list[str]] = {
    6: [
        "☀️ Chào buổi sáng! Bản tin thời tiết khung 06:00 đã sẵn sàng.",
        "🌤️ Đài Khí Tượng Khách Sạn xin gửi dự báo cho buổi sáng hôm nay.",
    ],
    12: [
        "🌤️ Cập nhật bản tin khí tượng khung trưa – chiều (12:00).",
        "📡 Dự báo chuyển biến thời tiết cho nửa sau ban ngày.",
    ],
    19: [
        "🌙 Bản tin thời tiết ban đêm (19:00 → 06:00 sáng mai).",
        "✨ Đài Khí Tượng gửi dự báo thời tiết đêm nay trên toàn khu vực.",
    ],
}

WEATHER_CHANNEL_LABELS: dict[str, str] = {
    "outdoor": "Khu vực ngoài trời chung",
}
WEATHER_CHANNEL_OPTIONAL: set[str] = {"outdoor"}

RAINY_MONTHS: set[int] = {5, 6, 7, 8, 9, 10}
COLD_MONTHS: set[int] = {12, 1, 2}
DAY_ONLY: set[str] = {"nang_nhe", "nang_gat", "nang_mua", "cau_vong"}

WEATHER: dict[str, dict] = {
    "troi_quang": {
        "name": "Trời Quang",
        "emoji": "☀️",
        "emoji_night": "🌙",
        "color": 0xF5B041,
        "temp": (25, 31),
        "rain": (0, 10),
        "precip": "mưa",
        "lines": ["Bầu trời trong xanh, tầm nhìn thoáng đãng và gió nhẹ dễ chịu."],
        "lines_night": ["Trời đêm quang đãng, ánh trăng và sao hiện rõ trên nền trời."],
    },
    "nang_nhe": {
        "name": "Nắng Nhẹ",
        "emoji": "🌤️",
        "color": 0xF8C471,
        "temp": (26, 32),
        "rain": (5, 15),
        "precip": "mưa",
        "lines": ["Ánh nắng dịu trải nhẹ qua những tán cây, không khí ấm áp."],
    },
    "nang_gat": {
        "name": "Nắng Gắt",
        "emoji": "🔆",
        "color": 0xE67E22,
        "temp": (32, 38),
        "rain": (0, 10),
        "precip": "mưa",
        "lines": ["Nắng gắt đổ xuống mặt đường, hơi nóng bốc lên hừng hực."],
    },
    "nhieu_may": {
        "name": "Nhiều Mây",
        "emoji": "☁️",
        "emoji_night": "☁️",
        "color": 0x95A5A6,
        "temp": (23, 29),
        "rain": (15, 35),
        "precip": "mưa",
        "lines": ["Mây dày giăng kín bầu trời, ánh sáng dịu và gió thổi mát rượi."],
        "lines_night": ["Những tầng mây tối che khuất ánh trăng, gió đêm thổi rì rào."],
    },
    "am_u": {
        "name": "Âm U",
        "emoji": "🌫️",
        "color": 0x616A6B,
        "temp": (21, 27),
        "rain": (30, 55),
        "precip": "mưa",
        "lines": ["Không khí nặng nề dưới nền mây xám đặc, hơi ẩm dâng cao."],
    },
    "mua_phun": {
        "name": "Mưa Phùn",
        "emoji": "🌦️",
        "emoji_night": "🌧️",
        "color": 0x7FB3D5,
        "temp": (20, 25),
        "rain": (55, 75),
        "precip": "mưa",
        "lines": ["Mưa bụi lất phất giăng màn mỏng trên mái hiên và lối đi."],
    },
    "mua": {
        "name": "Mưa Rào",
        "emoji": "🌧️",
        "color": 0x3498DB,
        "temp": (21, 26),
        "rain": (75, 95),
        "precip": "mưa",
        "lines": ["Cơn mưa rào nặng hạt trút xuống đều đặn, tiếng mưa gõ vang mái tôn."],
    },
    "mua_dong": {
        "name": "Mưa Dông",
        "emoji": "⛈️",
        "color": 0x2471A3,
        "temp": (20, 25),
        "rain": (85, 100),
        "precip": "mưa dông",
        "lines": ["Mưa xối xả kèm gió giật mạnh và mây đen cuồn cuộn trên cao."],
    },
    "sam_set": {
        "name": "Sấm Sét",
        "emoji": "🌩️",
        "color": 0x5B2C6F,
        "temp": (20, 25),
        "rain": (80, 100),
        "precip": "dông sét",
        "lines": ["Tia chớp xé toạc bầu trời kèm tiếng sấm rền vang khắp khu vực."],
    },
    "bao": {
        "name": "Bão Lớn",
        "emoji": "🌪️",
        "color": 0x1B2631,
        "temp": (18, 24),
        "rain": (90, 100),
        "precip": "bão",
        "lines": ["Cuồng phong rít gào dữ dội, mưa quất ngang qua mọi ngả đường."],
    },
    "nang_mua": {
        "name": "Mưa Nắng Đan Xen",
        "emoji": "🌦️",
        "color": 0x5DADE2,
        "temp": (24, 30),
        "rain": (50, 70),
        "precip": "mưa",
        "lines": ["Ánh nắng vàng rọi xuyên qua làn mưa bất chợt giữa buổi."],
    },
    "sau_mua": {
        "name": "Sau Cơn Mưa",
        "emoji": "🫧",
        "color": 0x48C9B0,
        "temp": (22, 28),
        "rain": (15, 35),
        "precip": "mưa",
        "lines": ["Cơn mưa vừa dứt, không khí trong lành còn đọng lại những giọt nước trên lá."],
    },
    "cau_vong": {
        "name": "Cầu Vồng",
        "emoji": "🌈",
        "color": 0xA569BD,
        "temp": (24, 29),
        "rain": (5, 20),
        "precip": "mưa",
        "lines": ["Dải cầu vồng rực rỡ vắt ngang bầu trời vừa tạnh mưa."],
    },
    "tuyet": {
        "name": "Tuyết Rơi",
        "emoji": "❄️",
        "color": 0xD6EAF8,
        "temp": (-2, 4),
        "rain": (60, 85),
        "precip": "tuyết",
        "lines": ["Những bông tuyết trắng nhẹ nhàng rơi phủ lên mái nhà và mặt đất."],
    },
    "bao_tuyet": {
        "name": "Bão Tuyết",
        "emoji": "🌨️",
        "color": 0x85C1E9,
        "temp": (-8, 0),
        "rain": (80, 100),
        "precip": "bão tuyết",
        "lines": ["Gió buốt cuốn theo màn tuyết dày đặc, giá lạnh thấu xương."],
    },
}

INITIAL_WEIGHTS: dict[str, float] = {
    "troi_quang": 22,
    "nang_nhe": 20,
    "nang_gat": 10,
    "nhieu_may": 20,
    "am_u": 10,
    "mua_phun": 8,
    "mua": 8,
    "mua_dong": 3,
    "sam_set": 2,
    "bao": 1,
    "nang_mua": 4,
    "sau_mua": 4,
    "cau_vong": 1,
    "tuyet": 0.5,
    "bao_tuyet": 0.1,
}

TRANSITIONS: dict[str, dict[str, float]] = {
    "troi_quang": {"troi_quang": 35, "nang_nhe": 30, "nhieu_may": 20, "nang_gat": 10, "mua_phun": 5},
    "nang_nhe": {"nang_nhe": 30, "troi_quang": 25, "nang_gat": 15, "nhieu_may": 20, "nang_mua": 10},
    "nang_gat": {"nang_gat": 30, "nang_nhe": 25, "nhieu_may": 20, "mua_dong": 15, "troi_quang": 10},
    "nhieu_may": {"nhieu_may": 30, "am_u": 25, "mua_phun": 20, "nang_nhe": 15, "mua": 10},
    "am_u": {"am_u": 25, "mua_phun": 25, "mua": 25, "nhieu_may": 15, "mua_dong": 10},
    "mua_phun": {"mua_phun": 25, "mua": 25, "am_u": 20, "sau_mua": 20, "nang_mua": 10},
    "mua": {"mua": 25, "sau_mua": 25, "mua_dong": 20, "mua_phun": 15, "sam_set": 15},
    "mua_dong": {"mua_dong": 25, "sam_set": 25, "mua": 25, "bao": 10, "sau_mua": 15},
    "sam_set": {"sam_set": 20, "mua_dong": 30, "mua": 25, "bao": 10, "sau_mua": 15},
    "bao": {"bao": 20, "mua_dong": 35, "sam_set": 25, "mua": 15, "sau_mua": 5},
    "nang_mua": {"sau_mua": 35, "cau_vong": 25, "nang_nhe": 25, "mua": 15},
    "sau_mua": {"troi_quang": 35, "cau_vong": 25, "nhieu_may": 20, "nang_nhe": 20},
    "cau_vong": {"troi_quang": 50, "nang_nhe": 35, "nhieu_may": 15},
    "tuyet": {"tuyet": 45, "am_u": 25, "nhieu_may": 20, "bao_tuyet": 10},
    "bao_tuyet": {"tuyet": 50, "bao_tuyet": 25, "am_u": 25},
}

SEASON_MULT: dict[str, dict[str, float]] = {
    "rainy": {"mua": 2.0, "mua_dong": 2.2, "sam_set": 1.8, "mua_phun": 1.6, "bao": 1.8, "nang_gat": 0.5},
    "dry": {"troi_quang": 1.6, "nang_nhe": 1.5, "nang_gat": 1.4, "mua": 0.5, "mua_dong": 0.4, "bao": 0.2},
}

COLD_MULT: dict[str, float] = {
    "tuyet": 4.0,
    "bao_tuyet": 3.0,
    "nang_gat": 0.2,
    "mua_phun": 1.5,
}

WEATHER_GIFS: dict[str, list[str]] = {}
