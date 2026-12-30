"""data/day_gieng_cinematic.py

Kịch bản điện ảnh THE WELL: BENEATH L CORP — Bản 7 (khớp Thiết kế dungeon v3).
Thiết kế theo đúng phong cách diễn xuất từng nhịp (beat-by-beat) trên Discord:
- [HỆ THỐNG] dạng chữ máy gõ / SYSTEM:LOADING
- [VIDEO] / [ẢNH] / [GIF] kèm phụ đề/mô tả (tự gắn URL khi điền vào MEDIA_SLOTS)
- Khung Boss Room 5 hồi: Cửa mở -> Giao chiến -> Lặn vào ký ức -> Vỡ -> Tiễn biệt
- Hồi 5 dùng 5 nút GIỐNG HỆT NHAU (custom_id khác nhau) đúng chất Discord cinema.
"""
from __future__ import annotations

from typing import Any

# Tốc độ nhịp mặc định (giây) — có thể chỉnh nhanh/chậm toàn cục tại đây
BEAT_DELAY = 2.2
LONG_PAUSE = 5.0

# ---------------------------------------------------------------------------
# Danh sách media cần chuẩn bị (mục 7 Thiết kế v3).
# Dán link https://... trực tiếp (ưu tiên Discord CDN). Để trống "" thì bot đăng
# mô tả + phụ đề kiểu điện ảnh thay thế.
# ---------------------------------------------------------------------------
MEDIA_SLOTS: dict[str, str] = {
    "gate_video": "",           # [VIDEO · 20s] Đôi giày đen chặn ống kính. Phụ đề: "Đến đây thôi."
    "gate_eyes": "",            # [ẢNH] Cận cảnh đôi mắt đỏ mở ra.
    "boss1_open": "",           # [VIDEO · 15s] Đốm đèn lắc lư soi chiếc ghế trống.
    "boss1_end": "",            # [VIDEO · 25s] Trang giấy hóa đom đóm bay ngược lên trần.
    "boss2_img": "",            # [ẢNH] Đồng đội bị bôi đen mặt qua mắt Sinclair.
    "boss2_end": "",            # [VIDEO · 20s] Gabriel ngồi ghế trống, đẩy bát cơm.
    "boss3_gif": "",            # [GIF] Khung hình nghiêng, vỏ lon lăn tới chân.
    "boss3_end": "",            # [VIDEO · 20s] Năm chiếc ly úp xuống từng cái.
    "boss4_end": "",            # [VIDEO · 25s] Bàn tay đặt ống nghe xuống.
    "boss5_img": "",            # [ẢNH] Tường dán kín tranh sáp.
    "boss5_end": "",            # [VIDEO · 30s] Đèn tắt, hai cây sáp lăn khỏi bàn.
    "boss6_open": "",           # [VIDEO · 15s] Áo khoác đỏ trên ghế, đại kiếm cắm sàn.
    "boss6_end": "",            # [VIDEO · 20s] Hành lang đỏ, bóng người không quay đầu.
    "boss7_open": "",           # [VIDEO · 15s] Tách trà lanh canh, bàn tay đặt lên cần gạt.
    "boss7_end": "",            # [VIDEO · 20s] Vỏ đạn thứ bảy rơi xuống.
    "kali_open": "",            # [VIDEO · 20s] Vải lau kiếm, dừng ở mái tóc đỏ.
    "boss8_open": "",           # [VIDEO · 25s] Bướm trắng đậu kín màn hình.
    "boss8_end": "",            # [VIDEO · 30s] Mười nắp quan tài khép lại, nắp 11 để ngỏ.
    "boss9_open": "",           # [VIDEO · 20s] Ròng rọc tự quay, gàu kéo ngôi sao đang tàn.
    "boss9_end": "",            # [VIDEO · 25s] Trắng dần thành đen, hộp máy đỏ nhấp nháy.
    "f20_open": "",             # [VIDEO · 40s] Tiếng rót trà, ánh vàng hắt lên găng/sổ.
    "f20_cups": "",             # [ẢNH] Số tách trà trên bàn đúng bằng số người chơi.
    "f20_kali_death": "",       # [VIDEO · 45s] Tắt âm thanh, tiếng tách vỡ, giọng Kali.
    "f20_scalpel": "",          # [VIDEO · 20s] Dao mổ phản chiếu gương mặt A.
    "ending_shift": "",         # [VIDEO · 60s] Đèn các ban tắt từ trên xuống.
    "ending_book": "",          # [VIDEO · 30s] Cuốn sổ khép. Phụ đề: "Chúc mọi người tan ca vui vẻ."
}

# ---------------------------------------------------------------------------
# Phân cảnh mở màn — Cổng Vergilius (bản 7)
# ---------------------------------------------------------------------------
GATE_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "───────────── SYSTEM:LOADING ─────────────", "wait": 1.6},
    {"kind": "system", "text": "Người chơi đã đến Vùng Ngoại Ô.  ·  Phòng ???", "wait": 1.8},
    {
        "kind": "media", "slot": "gate_video", "label": "VIDEO · 20 giây",
        "text": "*Im lặng. Cát bay qua một cánh cửa đứng trơ trọi. Máy quay tiến chậm. Một đôi giày đen bước vào khung hình, chặn ống kính.*\nPhụ đề: **“Đến đây thôi.”**",
        "wait": 2.5,
    },
    {"kind": "text", "text": "**Dante:** ?????", "wait": 1.8},
    {
        "kind": "media", "slot": "gate_eyes", "label": "ẢNH",
        "text": "*Cận cảnh đôi mắt đỏ mở ra. Không chữ.*",
        "wait": 4.0,
    },
    {
        "kind": "box",
        "text": "Color Fixer Huyết Dạ Vergilius\nHP: ???   ATK: ???   DEF: ???   Tốc độ: ???",
        "wait": 2.2,
    },
    {
        "kind": "text",
        "text": (
            "**Vergilius:** “Quay về.”\n\n"
            "**Vergilius:** “Sau cánh cửa này là một ngày đã kết thúc. "
            "Ai bước vào cũng nghĩ mình sẽ sửa được một chỗ. Một cái tên. Một đứa trẻ. "
            "Rồi họ đứng đó sửa mãi, cho đến khi trở thành một phần của ngày hôm ấy.”\n\n"
            "**Vergilius:** “Ta không hỏi các ngươi mạnh đến đâu. "
            "L Corp nuốt người mạnh cũng nhanh như người yếu. Ta hỏi các ngươi mang theo cái gì vào trong.”"
        ),
        "wait": 1.5,
    },
]

# Hồi chuyển sau Ban 4 (trước tầng 9)
GARION_TRANSITION_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "CẢNH BÁO · Tín hiệu nội bộ bị chiếm quyền.", "wait": 1.8},
    {
        "kind": "text",
        "text": (
            "*Toàn bộ đèn chuyển đỏ. Loa đang chào nhân viên mới thì tiếng nhiễu cắt ngang. "
            "Một giọng phụ nữ thong thả chiếm lấy sóng.*\n\n"
            "**Garion:** “Ta có một cuốn sổ. Trong đó ghi ai ở đây, họ sẽ chạy hướng nào, "
            "và họ làm vẻ mặt gì lúc hiểu ra là không còn hướng nào.”\n"
            "**Garion:** “Các ngươi không có trong sổ.”"
        ),
        "wait": 2.8,
    },
    {
        "kind": "text",
        "text": "*Tiếng rót trà.*\n**Garion:** “Tốt. Đã lâu rồi ta mới không biết trước một gương mặt. Cứ đi tiếp đi. Đừng làm ta thất vọng bằng cách chết sớm.”",
        "wait": 2.4,
    },
    {
        "kind": "system",
        "text": "Trên bàn của Mira xuất hiện những tách trà còn bốc khói — đúng bằng số người trong đội.",
        "wait": 1.5,
    },
]

# Hành lang Huyết Vụ
KALI_CORRIDOR_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "...", "wait": 1.5},
    {"kind": "system", "text": "Tầng này không có trong bản vẽ.", "wait": 2.0},
    {
        "kind": "media", "slot": "kali_open", "label": "VIDEO · 20 giây",
        "text": "*Không nhạc. Tiếng vải lau lưỡi kiếm. Ống kính lướt qua xác Dị Thể rồi dừng ở mái tóc đỏ.*",
        "wait": 2.6,
    },
    {"kind": "text", "text": "**Dante:** ?????!", "wait": 1.6},
    {
        "kind": "text",
        "text": (
            "*Vergilius đưa tay chặn cả đội lại. Lần đầu tiên ông đi chậm.*\n\n"
            "Hành lang chất đầy xác Dị Thể. Cuối đường, một người phụ nữ ngồi dựa tường, lau thanh đại kiếm đỏ. Cô không ngẩng lên.\n\n"
            "**Kali:** “Giết xong chúng sống lại. Sống lại thì giết tiếp. Cứu được một người thì ngày mai họ chết kiểu khác. "
            "Tôi làm việc này đủ lâu rồi. Tôi nghỉ.”"
        ),
        "wait": 1.5,
    },
]

# Phân cảnh mở Tầng 20
FLOOR20_OPEN_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "Phòng 20 · Không còn tầng nào bên dưới.", "wait": 2.0},
    {
        "kind": "media", "slot": "f20_open", "label": "VIDEO · 40 giây",
        "text": "*Đen. Tiếng rót trà, rất lâu. Ánh vàng hắt lên từ mặt bàn: đôi găng, vạt áo, cuốn sổ. Cô lật đến trang trắng và mỉm cười. Gương mặt chỉ lộ ở giây cuối.*",
        "wait": 3.0,
    },
    {"kind": "text", "text": "*Dante gõ kim loạn xạ rồi im bặt. Đồng hồ đứng.*", "wait": 1.8},
    {
        "kind": "media", "slot": "f20_cups", "label": "ẢNH",
        "text": "*Số tách trà trên bàn bằng đúng số người chơi. Có ghi tên từng người dưới đế tách.*",
        "wait": 2.4,
    },
    {
        "kind": "box",
        "text": "Garion · Arbiter of The Head\nHP: ???   ATK: ???   DEF: ???   Tốc độ: ???",
        "wait": 2.2,
    },
    {
        "kind": "text",
        "text": (
            "**Garion:** “Ta đã đi qua rất nhiều nơi trước khi chúng thành đất trống. "
            "Sao, trời, bình minh, ta nhìn mà không thấy gì. Chỉ có gương mặt người ta lúc sắp mất hết là cho ta biết có thứ gọi là sống.”\n\n"
            "**Garion:** “Vậy cho ta xem. Các ngươi đã đi hai mươi tầng, nhặt tên người chết. "
            "Các ngươi làm vẻ mặt gì khi biết là vô ích?”"
        ),
        "wait": 1.8,
    },
]

# Hậu kết Giờ tan ca (bản 7)
SHIFT_END_BEATS: list[dict[str, Any]] = [
    {
        "kind": "media", "slot": "ending_shift", "label": "VIDEO · 60 giây",
        "text": "*Đèn các ban tắt từ trên xuống, mỗi ban lóe một hình: trang truyện, bát cơm, chiếc ly, ống nghe, cây sáp, chiếc ghế, vỏ đạn, nắp quan tài, cái gàu. Còn sáng duy nhất bàn tiếp tân.*",
        "wait": 3.0,
    },
    {
        "kind": "text",
        "text": "*Mira nhìn tấm thẻ vừa hiện chữ.*\n**Mira:** “À. Ra là em cũng không về được.”\n*Cô tự gạch tên mình, ngay ngắn, rồi đẩy cuốn sổ sang cho các bạn.*\n**Mira:** “Vậy mọi người giữ giúp em nhé.”",
        "wait": 2.2,
    },
]

SHIFT_END_OUTRO_BEATS: list[dict[str, Any]] = [
    {
        "kind": "media", "slot": "ending_book", "label": "VIDEO · 30 giây",
        "text": "*Cuốn sổ khép.*\nPhụ đề: **“Chúc mọi người tan ca vui vẻ.”**",
        "wait": 2.8,
    },
    {"kind": "system", "text": "BẠN CÓ MUỐN LƯU SỐ KHÔNG?", "wait": 2.2},
    {"kind": "text", "text": "# END.", "wait": 0.5},
]

# ---------------------------------------------------------------------------
# 9 Boss Room 5 hồi (khớp bản 7 & thiết kế v3)
# ---------------------------------------------------------------------------
BOSS_SCENES: dict[int, dict[str, Any]] = {
    1: {
        "title": "Trang chưa viết",
        "room": "Phòng 2",
        "act1": [
            {"kind": "system", "text": "Phòng 2 · Người chơi đã tiến vào phòng BOSS.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss1_open", "label": "VIDEO · 15 giây",
                "text": "*Hành lang tối. Một đốm đèn lắc lư tiến lại, chỉ soi vào chiếc ghế trống. Tiếng loa chào nhân viên mới chậm dần rồi tắt.*",
                "wait": 2.5,
            },
        ],
        "act3_kind": "order_pages",
        "act3_prompt": (
            "Đèn lật ra một cuốn truyện cháy dở: ký ức ngày đầu của **Elijah**, ba trang bị xáo trộn:\n"
            "`1.` “Hôm nay chị Carmen nhớ tên mình.”\n"
            "`2.` “Ống tiêm lạnh hơn mình tưởng.”\n"
            "`3.` “Nếu mình không về, ai đó đọc giúp đoạn này nhé.”\n\n"
            "**Xếp đúng thứ tự:**"
        ),
        "act3_options": ["1-2-3", "2-1-3", "3-1-2"],
        "act3_answer": "1-2-3",
        "act4_prompt": (
            "Trang cuối trắng. Don cầm bút, tay run.\n"
            "**Don Đèn:** “Ta không biết viết đoạn kết cho một người đã không chờ được.”"
        ),
        "act4_options": [
            ("wrote", "Viết là nàng đã sống.", "Đèn sáng dịu xuống."),
            ("blank", "Để trống.", "Trang giấy khẽ lay trong im lặng."),
            ("name", "Viết tên nàng.", "✨ **Đèn sáng rực cả phòng.**"),
        ],
        "farewell_label": "Ngủ ngon, Elijah",
        "act5_media": {
            "slot": "boss1_end", "label": "VIDEO · 25 giây",
            "text": "*Trang giấy hóa thành đom đóm bay ngược lên trần.*\nPhụ đề: **“Có người đọc rồi.”**",
        },
    },
    2: {
        "title": "Sạch chưa",
        "room": "Phòng 4",
        "act1": [
            {"kind": "system", "text": "Phòng 4 · CẢNH BÁO: tín hiệu nhận thức không ổn định.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss2_img", "label": "ẢNH",
                "text": "*Cả đội nhìn qua mắt Sinclair: đồng đội nào cũng bị bôi đen mặt.*",
                "wait": 2.4,
            },
            {"kind": "text", "text": "**Dante:** Cậu ấy đang nhìn chúng ta… hay nhìn cái gì?", "wait": 1.8},
        ],
        "act3_kind": "sinclair_truth",
        "act3_rounds": [
            ("Vòng 1/3 — Cái nào là thật?", ["tiếng gọi “Em trai”", "mùi sơn tường", "một bát cơm nguội"], "một bát cơm nguội"),
            ("Vòng 2/3 — Cái nào là thật?", ["chiếc ghế đang cười", "chiếc ghế trầy một chân", "chiếc ghế chảy máu"], "chiếc ghế trầy một chân"),
            ("Vòng 3/3 — Cái nào là thật?", ["khuôn mặt cười", "khuôn mặt đang sợ", "khuôn mặt trống rỗng"], "khuôn mặt đang sợ"),
        ],
        "act4_prompt": (
            "Bùa trên mắt cậu bắt đầu rách. Cậu giữ nó lại bằng hai tay.\n"
            "**Sinclair:** “Tháo ra rồi mà các người không còn ở đó thì sao?”\n\n"
            "Bấm nút để **gõ một món bạn ăn sáng nay**."
        ),
        "farewell_label": "Cậu không phải một mình",
        "act5_media": {
            "slot": "boss2_end", "label": "VIDEO · 20 giây",
            "text": "*Gabriel ngồi vào ghế trống, đẩy bát cơm về phía ống kính rồi mờ dần.*\nPhụ đề: **“Hôm nay ăn gì?”**",
        },
    },
    3: {
        "title": "Ly cuối",
        "room": "Phòng 6",
        "act1": [
            {"kind": "system", "text": "Phòng 6 · Nồng độ cồn trong không khí: vượt ngưỡng.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss3_gif", "label": "GIF",
                "text": "*Khung hình nghiêng qua nghiêng lại. Một vỏ lon lăn đến chân người chơi.*",
                "wait": 2.2,
            },
        ],
        "act3_kind": "ishmael_cups",
        "act3_prompt": "Trên quầy có năm chiếc ly. Ly của **Giovanni** là ly **chưa ai chạm vào**. Sau ba lần đảo vị trí, hãy chọn chiếc ly đúng:",
        "act4_prompt": (
            "Đáy ly có giọng Giovanni: *“Cô ấy sẽ về, đúng không?”*\n"
            "Ishmael bịt tai: “Đừng để tôi trả lời câu đó. Đừng bắt tôi tỉnh.”"
        ),
        "act4_options": [
            ("lie1", "Cô ấy sẽ về.", "*Lời nói dối làm ly tự rót đầy.*"),
            ("truth", "Tôi không biết.", "*Chỉ sự thật làm ly cạn đi.*"),
            ("lie2", "Uống tiếp đi.", "*Lời nói dối làm ly tự rót đầy.*"),
        ],
        "farewell_label": "Hết ly này thôi nhé",
        "act5_media": {
            "slot": "boss3_end", "label": "VIDEO · 20 giây",
            "text": "*Năm chiếc ly úp xuống từng cái. Cái cuối cùng là của Giovanni. Không có nhạc, chỉ tiếng thủy tinh chạm gỗ.*",
        },
    },
    4: {
        "title": "Người cầm ống nghe",
        "room": "Phòng 8",
        "act1": [
            {"kind": "system", "text": "Phòng 8 · Đang có cuộc gọi đến.", "wait": 1.8},
            {"kind": "system", "text": "🔊 [ÂM THANH · 10s] Chuông điện thoại. Không hình. Đổ chuông cho tới khi có người bấm “Nghe”.", "wait": 1.5},
        ],
        "act3_kind": "regret_eliminate",
        "act3_prompt": "Faust bày bốn phương án lên bàn. Chọn sai sẽ bị **gạch đi** khỏi màn hình:",
        "act3_options": [
            ("A", "A: Không gọi.", "→ *Thêm người thử Cogito.*"),
            ("B", "B: Gọi sớm hơn.", "→ *Thêm người chưa kịp chạy.*"),
            ("C", "C: Gọi người khác.", "→ *Không có ai khác.*"),
            ("D", "D: Đặt bút xuống.", "→ **Chỉ D đi tiếp.**"),
        ],
        "act4_prompt": "**Faust:** “Nếu không có đáp án đúng, thì hôm đó Faust… tôi… đã phải làm gì?”",
        "farewell_label": "Chị gác máy được rồi",
        "act5_media": {
            "slot": "boss4_end", "label": "VIDEO · 25 giây",
            "text": "*Bàn tay đặt ống nghe xuống. Tiếng tút dài tắt hẳn.*\nPhụ đề, chữ tay của Michelle: **“Em xin lỗi vì vẫn thương mọi người.”**",
        },
    },
    5: {
        "title": "Bức tranh tô dở",
        "room": "Phòng 10",
        "act1": [
            {"kind": "system", "text": "Phòng 10 · Chào mừng đến phòng trẻ em.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss5_img", "label": "ẢNH",
                "text": "*Tường dán kín tranh sáp. Vergilius quay lưng lại ở ngưỡng cửa.*",
                "wait": 2.4,
            },
        ],
        "act3_kind": "crayon_paint",
        "act3_steps": [
            ("Bức 1/3 — Tóc chị cao đến trần:", ["Đỏ", "Xanh", "Vàng"], "Đỏ"),
            ("Bức 2/3 — Áo chú hay ghi chép:", ["Trắng (không tô)", "Đen", "Đỏ"], "Trắng (không tô)"),
            ("Bức 3/3 — Một người ngồi sau bàn, trước mặt là cuốn sổ. **Đây là ai?**", ["Mira", "Carmen", "Không nhớ"], None),
        ],
        "act4_prompt": (
            "Loa gọi giờ đi ngủ. Don đứng chắn trước hai chiếc giường.\n"
            "**Don:** “Đừng cho chúng nó ngủ! Ngủ là đến ngày mai!”"
        ),
        "act4_options": [
            ("wake", "Đánh thức tụi nhỏ.", "Hai đứa trẻ giật mình ôm lấy nhau."),
            ("story", "Kể chuyện cho tụi nhỏ.", "Đoạn cuối êm hoàn toàn."),
        ],
        "farewell_label": "Ngủ đi, mai vẽ tiếp",
        "act5_media": {
            "slot": "boss5_end", "label": "VIDEO · 30 giây",
            "text": "*Đèn phòng tắt từng ngọn. Hai cây sáp lăn khỏi bàn. Đoạn cuối im hoàn toàn.*",
        },
    },
    6: {
        "title": "Giữ chỗ",
        "room": "Phòng 12",
        "act1": [
            {"kind": "system", "text": "Phòng 12 · Nhân sự trực: VẮNG MẶT.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss6_open", "label": "VIDEO · 15 giây",
                "text": "*Áo khoác đỏ vắt trên ghế. Đại kiếm cắm xuống sàn chắn ngang.*",
                "wait": 2.5,
            },
        ],
        "act3_kind": "tapes",
        "act3_prompt": "Đội nghe năm cuộn băng Kali để lại. **Trả cuộn nào cho Rodion?**",
        "act3_options": ["Canh cửa", "Chê cà phê", "Hỏi sinh nhật tụi nhỏ", "Chửi một người", "Chỉ có tiếng thở"],
        "act3_answer": "Hỏi sinh nhật tụi nhỏ",
        "act4_prompt": "**Rodion:** “Nếu chị ấy không quay lại thì tôi giữ cái ghế này cho ai?”",
        "act4_options": [
            ("you", "Cho cậu.", "Cô nhìn cả đội, rồi rút kiếm lên khỏi sàn."),
            ("stop", "Đừng giữ nữa.", "Cô nhìn cả đội, rồi rút kiếm lên khỏi sàn."),
            ("tired", "Cho ai đang mỏi.", "✨ Cô nhìn cả đội, rồi rút kiếm lên khỏi sàn."),
        ],
        "farewell_label": "Chúng tôi sẽ trả tận tay",
        "act5_media": {
            "slot": "boss6_end", "label": "VIDEO · 20 giây",
            "text": "*Cửa mở ra hành lang đỏ. Xa tít, một bóng người không quay đầu.*",
        },
    },
    7: {
        "title": "Viên thứ bảy",
        "room": "Phòng 14",
        "act1": [
            {"kind": "system", "text": "Phòng 14 · Phong tỏa. Cần gạt đang mở khóa.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss7_open", "label": "VIDEO · 15 giây",
                "text": "*Tiếng tách trà lanh canh. Một bàn tay đặt lên cần gạt. Cắt. Một tiếng lên đạn.*",
                "wait": 2.5,
            },
        ],
        "act3_kind": "seventh_bullet",
        "act3_prompt": "Outis đặt sáu vỏ đạn lên bàn, mỗi vỏ khắc một người cô đã đổi lấy đường đi.\n**Viên thứ bảy khắc tên ai?**",
        "act3_options": ["Người chơi", "Kẻ địch", "Chính cô"],
        "act4_prompt": "Nòng súng quay về phía đội.\n**Outis:** “Chọn một người. Sĩ quan giỏi luôn chọn được.”\nBấm **“Đứng cạnh”** để không ai phải đứng một mình.",
        "farewell_label": "Đội hình chưa giải tán",
        "act5_media": {
            "slot": "boss7_end", "label": "VIDEO · 20 giây",
            "text": "*Vỏ đạn thứ bảy rơi, còn nguyên thuốc súng. Outis không nhìn ai, nhét nó vào túi.*",
        },
    },
    8: {
        "title": "Mười chiếc quan tài",
        "room": "Phòng 16",
        "act1": [
            {"kind": "system", "text": "Phòng 16 · Giờ hệ thống: âm 00:00.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss8_open", "label": "VIDEO · 25 giây",
                "text": "*Bướm trắng đậu kín màn hình rồi bay đi, lộ ra hàng quan tài.*",
                "wait": 2.6,
            },
        ],
        "act3_kind": "coffins",
        "act3_prompt": "Đặt đúng tên lên nắp quan tài đang mở:",
        "act4_prompt": "**Yi Sang:** “Tôi khóc trước, vì sợ đến lúc ấy chẳng còn ai được khóc. Vậy các vị… có khóc cùng chăng?”",
        "farewell_label": "Chúng tôi còn nhớ",
        "act5_media": {
            "slot": "boss8_end", "label": "VIDEO · 30 giây",
            "text": "*Mười nắp quan tài khép lại nhẹ nhàng. Nắp thứ mười một để ngỏ.*",
        },
    },
    9: {
        "title": "Ánh sáng đến muộn",
        "room": "Phòng 18",
        "act1": [
            {"kind": "system", "text": "Phòng 18 · Vị trí người canh giếng: CHƯA CÓ.", "wait": 1.8},
            {
                "kind": "media", "slot": "boss9_open", "label": "VIDEO · 20 giây",
                "text": "*Ròng rọc tự quay. Gàu kéo lên, trong gàu là một vì sao đang tàn.*",
                "wait": 2.5,
            },
        ],
        "act3_kind": "well_messages",
        "act3_prompt": "Bấm nút để **thả một lời nhắn xuống giếng** gửi cho người chưa sinh ra. Bot im lặng rồi vọng lại theo thứ tự ngược!",
        "act4_prompt": "**Faust:** “Người đó đọc được thì Faust đã tắt rồi.”",
        "act4_options": [
            ("dont", "Vậy đừng cháy.", "Vì sao khẽ run lên."),
            ("shine", "Vậy cứ sáng.", "✨ **Cô bùng lên một lần, cả màn hình trắng xóa.**"),
            ("no_one", "Không ai đọc đâu.", "Ánh sáng lặng đi."),
        ],
        "farewell_label": "Ánh sáng tới nơi rồi",
        "act5_media": {
            "slot": "boss9_end", "label": "VIDEO · 25 giây",
            "text": "*Trắng dần thành đen. Một chiếc hộp máy đỏ ở rất xa nhấp nháy một lần.*",
        },
    },
}
