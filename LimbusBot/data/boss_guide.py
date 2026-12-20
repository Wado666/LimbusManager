"""data/boss_guide.py

Cẩm nang Boss Id cho /guide (trang Boss Id) và /id_info (embed Hướng dẫn đánh).
"""
from __future__ import annotations

BOSS_ORDER: list[str] = [
    "shi faust",
    "ryoshu blade",
    "mortenax blade",
    "the thumb nursefather - rodion",
    "the index nursefather - rien",
    "the index proxy - don quixote",
    "in the name of love and hate - don quixote",
    "sword sharpened with tears - rodion",
]

GLOSSARY = (
    "• **Base / Coin Power**: Lực cơ bản và cộng thêm mỗi mặt Ngửa (Sanity cao tăng tỉ lệ Ngửa).\n"
    "• **Atk Weight**: Số ô/mục tiêu skill quét cùng lúc trong Dungeon.\n"
    "• **Unbreakable Coin**: Xu không vỡ kể cả khi thua Clash — luôn ưu tiên Guard/Evade hoặc hồi máu.\n"
    "• **Kháng (<1.0x / >1.0x)**: Dưới 1.0x kháng tốt, trên 1.0x là điểm yếu."
)

BOSS_GUIDES: dict[str, dict] = {
    "shi faust": {
        "title": "Hướng dẫn đối đầu: Shi Faust",
        "intro": "Sát thủ chuyển đổi giữa Cận Chiến (Slash/Poise) và Tầm Xa (Pierce/Cung Tiễn).",
        "short": "Đổi dạng Cận Chiến ↔ Tầm Xa; ưu tiên ép Clash khi Faust tụ mũi tên.",
        "fields": [
            ("Bộ kit cốt lõi", "Chuyển stance để mở khóa Bow's Glimmer / Glimmering Bow và dồn Poise crit."),
            ("Cách khắc chế", "Giữ Stagger/Bind sớm và tránh để Faust giữ lợi thế Speed ở dạng Tầm Xa."),
        ],
    },
    "ryoshu blade": {
        "title": "Hướng dẫn đối đầu: Ryōshū (Blade of the House of Spiders)",
        "intro": "Boss Slash/Burn-Bleed với chuỗi Tripleslash / Rend Space có Atk Weight cao.",
        "short": "Thức Tỉnh ↔ Ăn Mòn; skill Rend Space đánh lan tối đa 5 ô và cộng Burn/Bleed.",
        "fields": [
            ("Bộ kit cốt lõi", "Tích Poise để tăng Coin Power và bùng E.G.O Thức Tỉnh / Ăn Mòn."),
            ("Cách khắc chế", "Ưu tiên Clash chặn `Rend Space - String Connection` và dọn cộng dồn Burn/Bleed."),
        ],
    },
    "mortenax blade": {
        "title": "Hướng dẫn đối đầu: Mortenax Blade",
        "intro": "Boss Nihility hệ Hỏa sở hữu Nhục Thân Bất Hoại, Huyết Hỏa và trạng thái Blazing Flames.",
        "short": "Biến hình Blazing Flames, tích Karma & Huyết Hỏa gây sát thương Burn liên hoàn.",
        "fields": [
            ("Bộ kit cốt lõi", "Tích lũy Burn + Karma để kích hoạt form Hỏa Ngục ở ngưỡng HP thấp."),
            ("Cách khắc chế", "Dồn sát thương Burst hạ gục nhanh sau khi kích ngưỡng biến hình."),
        ],
    },
    "the thumb nursefather - rodion": {
        "title": "Hướng dẫn đối đầu: The Thumb Nursefather (Rodion)",
        "intro": "Boss trâu bò thiên Blunt + Đạn/Tremor & Burn của phe Ngón Cái.",
        "short": "Sát thương Blunt/Tremor nặng; mạnh ở Phase chuyển đạn và Counter.",
        "fields": [
            ("Bộ kit cốt lõi", "Cường hóa xu bằng Burn/Tremor và phản kích nặng tay."),
            ("Cách khắc chế", "Tận dụng đòn Pierce/Slash chuẩn để bào HP trước khi Rodion tích đủ Tremor."),
        ],
    },
    "the index nursefather - rien": {
        "title": "Hướng dẫn đối đầu: The Index Nursefather (Rien)",
        "intro": "Boss 2 Phase sở hữu Furioso-Replica / Furioso [Crescendo] (Atk Weight 7) & chuyển Vũ Khí.",
        "short": "2 Phase; Grace/Device chuyển vũ khí & Furioso đánh tuần tự 7 mục tiêu.",
        "fields": [
            ("Bộ kit cốt lõi", "Mỗi xu có thể bốc vũ khí ngẫu nhiên, cộng dồn Burn/Bleed/Bind và đánh 7 ô."),
            ("Cách khắc chế", "Chia team giữ Evade/Guard khi Rien tung Furioso và giữ Sanity dương để thắng Clash."),
        ],
    },
    "the index proxy - don quixote": {
        "title": "Hướng dẫn đối đầu: The Index Proxy (Don Quixote)",
        "intro": "Chiến binh Ngón Trỏ biến đổi giữa form Thường (Guard) và Effloresced (Clashable Counter).",
        "short": "Đổi form Effloresced để kích Compulsory Unlock phản công khi thắng Clash.",
        "fields": [
            ("Bộ kit cốt lõi", "Tích Chỉ Thị (Prescript) nâng Power cho kỹ năng kết liễu và Counter."),
            ("Cách khắc chế", "Tránh đánh vào Compulsory Unlock khi Don đang lợi thế Sanity/Speed."),
        ],
    },
    "in the name of love and hate - don quixote": {
        "title": "Hướng dẫn đối đầu: In the Name of Love & Hate (QoH Don)",
        "intro": "E.G.O Nữ Hoàng Thù Hận chuyển trạng thái Love ↔ Hate với Arcana Beam quét diện rộng.",
        "short": "Tích Magical Arcana / Hysteria tăng Atk Weight cho đòn Arcana Beam.",
        "fields": [
            ("Bộ kit cốt lõi", "Ở trạng thái Hate/Hysteria, đòn đánh đổi sang sát thương nặng kèm AOE."),
            ("Cách khắc chế", "Giữ nhịp Clash ổn định để ngăn QoH tích đầy Hysteria cùng lúc."),
        ],
    },
    "sword sharpened with tears - rodion": {
        "title": "Hướng dẫn đối đầu: The Sword Sharpened with Tears (Rodion)",
        "intro": "Lobotomy E.G.O chuyển hai dạng Blessing (Guard / Sinking) và Despair (Counter / Pierce).",
        "short": "Hai dạng Blessing ↔ Despair; tích Sinking cực nhanh với Knight's Faith / Weathered Pride.",
        "fields": [
            ("Bộ kit cốt lõi", "Blessing thiên phòng thủ & bào Sanity; Despair tung đòn Pierce/Counter bén."),
            ("Cách khắc chế", "Theo dõi dạng hiện tại của Rodion để né Counter khi ở dạng Despair."),
        ],
    },
}


def get_boss_guide(id_key: str | None) -> dict | None:
    if not id_key:
        return None
    return BOSS_GUIDES.get(id_key.strip().lower())


def overview_lines() -> list[tuple[str, str]]:
    lines = []
    for key in BOSS_ORDER:
        g = BOSS_GUIDES.get(key)
        if g:
            lines.append((f"• {key}", g["short"]))
    return lines
