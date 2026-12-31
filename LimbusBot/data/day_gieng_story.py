"""data/day_gieng_story.py

Dữ liệu cốt truyện & cấu hình cho sự kiện THE WELL: BENEATH L CORP (bản 6, thiết kế dungeon v2).
Thuần dữ liệu, không import discord. Mọi chỉ số tạm của Vergilius/Kali đều ghi chú rõ để thay sau.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Chỉ số tạm cho cổng Vergilius (chưa có kit chính thức trong bot -> thay sau)
# ---------------------------------------------------------------------------
VERGILIUS_TEMP_PROFILE = {
    "name": "Color Fixer Huyết Dạ Vergilius",
    "base_power": 12,
    "coin_power": 6,
    "coins": 2,
    "display_hp": "???",
    "display_atk": "???",
    "display_def": "???",
    "display_speed": "???",
    "is_temporary": True,
}

# ---------------------------------------------------------------------------
# Lời dẫn & Mở màn: Cổng Vergilius
# ---------------------------------------------------------------------------
INTRO_TITLE = "THE WELL: BENEATH L CORP — Sự kiện cốt truyện L Corp"
INTRO_VERSE = (
    "*Có hai cuốn sổ được viết trong cơ sở này.*\n"
    "*Một cuốn của Trọng Tài, ghi những người sẽ chết.*\n"
    "*Một cuốn của cô thư ký ca đêm, ghi những người đã đến làm.*\n"
    "*Đến cuối đêm, chỉ một cuốn còn được mở ra.*"
)

GATE_INTRO = (
    "Trời The Outskirts mang màu giấy cũ. Giữa bãi đất hoang chỉ có một cánh cửa thép "
    "với logo mới sơn được một nửa. Sơn vẫn còn ướt, dù nó đã ướt như thế hàng chục năm.\n\n"
    "**Dante:** “Đồng hồ của tôi không quay ngược được ở đây. Nếu các người chết sau cánh cửa đó, "
    "tôi không chắc mình kéo lại được.”\n\n"
    "Một người đàn ông đứng chắn trước cửa. Ông không rút vũ khí. Ông chỉ mở mắt, và cả bãi đất đỏ lên.\n"
    "**Color Fixer Huyết Dạ Vergilius** · HP `???` · ATK `???` · DEF `???` · Tốc độ `???`\n\n"
    "**Vergilius:** “Quay về. Sau cánh cửa này là một ngày đã kết thúc. "
    "Ta không hỏi các người mạnh đến đâu. Ta hỏi các người mang theo cái gì vào trong.”"
)

GATE_QUESTION_TIMEOUT = 30.0  # giây

# 3 câu hỏi ở cổng Vergilius (mỗi câu 30s; hết giờ: câu 2 ghi rõ -2, câu 1/3 lấy lựa chọn an toàn/mặc định 0)
GATE_QUESTIONS: list[dict] = [
    {
        "id": "q1",
        "title": "Câu 1/3 — “Các người vào đó để làm gì?”",
        "timeout_trust": 0,
        "timeout_reply": "Ông chờ một nhịp, rồi lặng lẽ gạch một dấu vào trí nhớ.",
        "options": [
            {
                "key": "save_all",
                "label": "Cứu tất cả.",
                "trust": -1,
                "reply": "“Ta từng nói đúng câu đó, bằng đúng giọng đó.”",
            },
            {
                "key": "golden_bough",
                "label": "Lấy Cành Vàng.",
                "trust": 0,
                "reply": "“Ít ra ngươi không nói dối ta.”",
            },
            {
                "key": "witness",
                "label": "Để xem chuyện đã xảy ra, đến tận cùng.",
                "trust": 1,
                "reply": "Ông im lặng lâu hơn một nhịp.",
            },
        ],
    },
    {
        "id": "q2",
        "title": "Câu 2/3 — “Một đứa trẻ khóc sau cánh cửa khóa. Sau lưng ngươi, đồng đội đang gục. Làm gì?”",
        "timeout_trust": -2,
        "timeout_reply": "Hết giờ. “Đứa trẻ ngừng khóc rồi.”",
        "options": [
            {
                "key": "pick_one",
                "label": "Phá cửa, hoặc kéo đồng đội.",
                "trust": 0,
                "reply": "“Vậy hãy nhớ kỹ người ngươi đã không chọn.”",
            },
            {
                "key": "split",
                "label": "Chia người, chấp nhận có thể mất cả hai.",
                "trust": 1,
                "reply": "Vergilius khẽ gật đầu.",
            },
        ],
    },
    {
        "id": "q3",
        "title": "Câu 3/3 — “Nếu người ngươi buộc phải để chết là người tốt nhất ở đó thì sao?”",
        "timeout_trust": -1,
        "timeout_reply": "“Trả lời chậm thế là ngươi chưa nghĩ tới mặt họ.”",
        "options": [
            {
                "key": "never",
                "label": "Không đời nào.",
                "trust": -1,
                "reply": "Ánh mắt đỏ của ông trầm xuống.",
            },
            {
                "key": "let_it_be",
                "label": "Vậy thì để.",
                "trust": -1,
                "reply": "“Trả lời nhanh thế là ngươi chưa nghĩ tới mặt họ.”",
            },
            {
                "key": "never_forgive",
                "label": "Tôi sẽ không tha thứ cho mình, nhưng vẫn đi tiếp.",
                "trust": 2,
                "reply": "Không gian trước cửa lặng hẳn lại.",
            },
        ],
    },
]

# Cơ hội thuyết phục cuối (khi Niềm Tin < 0 hoặc thua Clash)
GATE_PERSUASION_OPTIONS: list[dict] = [
    {
        "key": "weapon",
        "label": "Dâng vũ khí.",
        "kind": "fail",
        "reply": "“Ta không thiếu dao.”",
    },
    {
        "key": "name",
        "label": "Kể tên một người ngươi đã không cứu được (tự gõ).",
        "kind": "input",
        "reply": "“Đừng để cái tên đó thành lý do để chết.”",
    },
    {
        "key": "fear",
        "label": "Sợ chúng tôi chết thì đi mà trông.",
        "kind": "chance",
        "chance": 0.5,
        "reply_ok": "Ông cười khẩy một tiếng rồi bước sang bên.",
        "reply_fail": "“Ta không trông những kẻ không biết sợ.”",
    },
]

GATE_PASS_LINE = (
    "**Vergilius:** “Ta không đi để giúp các người thắng. Ta đi để có người lôi xác các người ra.”"
)

# ---------------------------------------------------------------------------
# 4 vai trò (chỉ ảnh hưởng thoại, không đổi chỉ số)
# ---------------------------------------------------------------------------
TEAM_ROLES: dict[str, dict] = {
    "front": {"label": "Người Đi Đầu", "emoji": "🗡️", "desc": "Mở đường ở các cảnh nguy hiểm."},
    "rear": {"label": "Người Giữ Sau", "emoji": "🛡️", "desc": "Trông chừng người gục phía sau."},
    "scribe": {"label": "Người Ghi Nhớ", "emoji": "📓", "desc": "Có thêm thoại về tên và cuốn sổ."},
    "asker": {"label": "Người Hỏi", "emoji": "❓", "desc": "Có thêm thoại hỏi lại đồng đội & Vergilius."},
}

# ---------------------------------------------------------------------------
# Bản đồ tầng 1–20, 9 Elite & 9 Chìa Khóa (dùng dần cho Đợt 2–4)
# ---------------------------------------------------------------------------
MAX_ACTIVE_ELITES = 2  # Vergilius và Kali không chiếm 2 suất này

ELITES: list[dict] = [
    {"key": "lantern_don", "name": "Lantern Don Quixote", "floors": "2", "ban": "Điều Khiển", "card": "Elijah", "key_name": "Đọc Tên", "in_bot": False},
    {"key": "red_sheet_sinclair", "name": "Red Sheet Sinclair (Talisman)", "floors": "3-4", "ban": "Thông Tin", "card": "Gabriel", "key_name": "Bữa Sáng", "in_bot": True},
    {"key": "sloshing_ishmael", "name": "Sloshing Ishmael", "floors": "5-6", "ban": "An Toàn", "card": "Giovanni", "key_name": "Người Canh", "in_bot": False},
    {"key": "regret_faust", "name": "Regret Faust", "floors": "7-8", "ban": "Đào Tạo", "card": "Michelle", "key_name": "Biết Dừng", "in_bot": False},
    {"key": "love_hate_don", "name": "In the Name of Love and Hate Don Quixote", "floors": "9-10", "ban": "Trung Tâm", "card": "Lisa & Enoch", "key_name": "Nét Sáp Đỏ", "in_bot": True},
    {"key": "sword_rodion", "name": "The Sword Sharpened with Tears Rodion", "floors": "11-12", "ban": "Kỷ Luật", "card": "Kali", "key_name": "Chiếc Ghế", "in_bot": True},
    {"key": "magic_bullet_outis", "name": "Magic Bullet Outis", "floors": "13-14", "ban": "Phúc Lợi", "card": "Daniel", "key_name": "Không Bỏ Đội", "in_bot": False},
    {"key": "solemn_lament_yi_sang", "name": "Solemn Lament Yi Sang", "floors": "15-16", "ban": "Ghi Chép", "card": "Benjamin", "key_name": "Đếm Chậm", "in_bot": True},
    {"key": "ardor_blossom_faust", "name": "Ardor Blossom Star Faust", "floors": "17-18", "ban": "Chiết Xuất", "card": "Garion", "key_name": "Đầu Bên Kia", "in_bot": True},
]

SPECIAL_CARDS = [e["card"] for e in ELITES] + ["Mira"]  # 9 thẻ từ Elite/Daniel + thẻ Mira
ALL_KEYS = [e["key_name"] for e in ELITES]

STORY_ALLIES = ("vergilius", "kali")
STORY_BOSS = "garion"

# ---------------------------------------------------------------------------
# Ảnh / GIF riêng cho từng cảnh & nhân vật trong THE WELL: BENEATH L CORP.
# Dán link https://... trực tiếp (ưu tiên Discord CDN) vào các ô bên dưới.
# Với 5 Elite đã có trong bot + Garion: để trống "" thì bot tự lấy ảnh từ IDENTITY_DB!
# ---------------------------------------------------------------------------
SCENE_IMAGES: dict[str, str] = {
    # Mở màn & Nhân vật chính
    "intro": "",                # Ảnh bìa / hành lang L Corp
    "vergilius": "",            # Color Fixer Huyết Dạ Vergilius (cổng)
    "mira": "",                 # Cô thư ký ca đêm Mira (Tầng 1 & Giờ tan ca)
    "kali": "",                 # Huyết Vụ Kali (Hành lang Huyết Vụ & Tầng 20)
    "garion": "",               # Để trống -> tự lấy từ IDENTITY_DB["arbiter - garion"]

    # 9 Elite (5 ID đã có trong bot để trống sẽ tự lấy ảnh từ IDENTITY_DB)
    "lantern_don": "",
    "red_sheet_sinclair": "",   # tự fallback -> talisman
    "sloshing_ishmael": "",
    "regret_faust": "",
    "love_hate_don": "",        # tự fallback -> in the name of love and hate - don quixote
    "sword_rodion": "",         # tự fallback -> the sword sharpened with tears - rodion
    "magic_bullet_outis": "",
    "solemn_lament_yi_sang": "",# tự fallback -> solemn lament
    "ardor_blossom_faust": "",  # tự fallback -> ardor blossom

    # Sự kiện NPC & Cảnh cao trào
    "ong_ta": "",               # Tầng 5: Ông Tạ
    "call_8": "",               # Tầng 8: Cuộc gọi
    "lever_14": "",             # Tầng 14: Cần gạt Daniel
    "tea_18": "",               # Tầng 18: Tách trà
    "floor_19": "",             # Tầng 19: Giọng dưới đáy
    "pillars_10": "",           # Tầng 20 Pha 2: 10 cột trụ
    "mimicry_final": "",        # Tầng 20 Pha 3: Đòn Mimicry cuối
    "ending_dream": "",         # Kết cục Giấc Mơ Đẹp
    "ending_true": "",          # Kết cục thật NGƯỜI CÒN NHỚ
}

DRAMATIC_PAUSE_SECONDS = 2.0  # Nhịp nghỉ giữa các câu thoại quan trọng (giống hồi ức Roland/Angelica)

