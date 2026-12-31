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
# Lưu ý & Luật chơi đặc biệt đầu game (kiểu #boss-room)
# ---------------------------------------------------------------------------
PRE_GAME_NOTICE: str = (
    "# MỘT SỐ LƯU Ý NHỎ TRƯỚC KHI BẮT ĐẦU\n"
    "• Chết trong phòng Boss sẽ **không mất** tài sản hay trang bị ngoài event.\n"
    "• Boss & một số nhân vật cốt truyện có thể do **Bot** hoặc **Owner / Admin / Storyteller** điều khiển.\n"
    "• **Đồng minh cốt truyện** sẽ **tự nối dây, tự chọn chiêu** và ưu tiên gánh sát thương — người chơi thường không thao tác trực tiếp lên họ.\n"
    "• **Sảnh Chờ** giữ nguyên để trò chuyện; mỗi địa điểm mới mở **1 post riêng**, kèm **1 post ✨ Highlight** để chiếu kết quả Turn (gõ `!dg_ve` để quay lại nơi trước).\n\n"
    "**LUẬT CHƠI ĐẶC BIỆT:**\n"
    "• **Không dùng E.G.O Gift** — các phòng trước Boss chỉ mang hiệu ứng **buff / debuff**.\n"
    "• Chỉ cần **còn sống 1 người** và hạ được Boss, cả đội sẽ hồi phục khi sang tầng tiếp theo.\n"
    "• Một số lựa chọn trong chuyến đi **không thể làm lại**. Hãy cân nhắc kỹ trước khi bỏ phiếu.\n\n"
    "**MỤC TIÊU:**\n"
    "• Đừng để toàn bộ **Đồng minh cốt truyện** hoặc toàn bộ **Tổ đội** ngã xuống.\n"
    "• Nếu toàn bộ đồng minh hoặc cả đội chạm **0 HP**, trò chơi sẽ **kết thúc**.\n"
    "-# Các bạn đã nghe rõ chưa? Thả ✅ nếu đã sẵn sàng bước vào."
)

# ---------------------------------------------------------------------------
# Phân cảnh mở màn — Cổng Vergilius (bản 7)
# ---------------------------------------------------------------------------
GATE_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "───────────── SYSTEM:LOADING ─────────────", "wait": 1.6},
    {"kind": "system", "text": "Vị trí: The Outskirts — ngoài bức tường The City  ·  Phòng ???", "wait": 2.0},
    {
        "kind": "media", "slot": "gate_video", "label": "VIDEO · 20 giây",
        "text": "*Gió khô thổi cát xám qua một cánh cửa sắt đứng trơ trọi giữa hoang mạc. Nơi The Head không coi là đất của con người. Máy quay tiến chậm. Một đôi giày đen bước vào khung hình, chặn đứng ống kính.*\nPhụ đề: **“Đến đây thôi.”**",
        "wait": 2.8,
    },
    {
        "kind": "text",
        "text": (
            "*Xa tít phía sau, bức tường The City lặng như một vệt mực chết.*\n"
            "-# Không có Người Quét Dọn nào ở đây. Chỉ có những thứ The City vứt đi — và những kẻ không còn nơi nào để quay về.\n"
            "*Dưới chân cánh cửa là nền bê tông vỡ nứt, còn vương mùi rỉ sét và đất ẩm của phòng thí nghiệm cũ.*\n"
            "**Dante:** *<...Cạch... cạch...>* ?????\n"
            "*Người đàn ông mặc áo khoác đen không vội rút kiếm. Ông đứng giữa khung cửa như thể đã chờ hàng chục năm.*"
        ),
        "wait": 1.8,
    },
    {
        "kind": "media", "slot": "gate_eyes", "label": "ẢNH",
        "text": "*Cận cảnh đôi mắt đỏ mở ra. Không chữ.*",
        "wait": 3.5,
    },
    {
        "kind": "box",
        "text": "Color Fixer Huyết Dạ Vergilius\nHP: ???   ATK: ???   DEF: ???   Tốc độ: ???",
        "wait": 2.2,
    },
    {
        "kind": "text",
        "text": (
            "**Vergilius:** “Quay về.”\n"
            "*Giọng ông trầm, không lớn, nhưng đủ làm tiếng gió ngoài hoang mạc tắt hẳn.*\n"
            "**Vergilius:** “Nơi này không nằm trên bản đồ của The City. Thứ gì bị The Head vứt ra ngoài tường thì đều có lý do.”\n"
            "**Vergilius:** “Và thứ ở dưới chân các ngươi... là tàn tích của một giấc mơ đã chết trước cả khi mặt trời kịp lên.”\n"
            "-# Ông nhìn lướt qua từng người trong đội — như đang đếm xem có bao nhiêu cái tên sẽ còn nguyên vẹn khi đi ra.\n"
            "**Vergilius:** “Sau cánh cửa này là một ngày đã kết thúc. Ai bước vào cũng nghĩ mình sẽ sửa được một chỗ.”\n"
            "**Vergilius:** “Một cái tên. Một đứa trẻ. Một lỗi lầm không ai chịu ký tên vào biên bản.”\n"
            "**Vergilius:** “Rồi họ đứng đó sửa mãi, cho đến khi trở thành một phần của ngày hôm ấy.”\n"
            "*Bàn tay bọc găng khẽ siết lại. Không khí trước cửa đặc quánh như mùi sắt.*\n"
            "**Vergilius:** “Ta không hỏi các ngươi mạnh đến đâu. L Corp nuốt người mạnh cũng nhanh như người yếu.”\n"
            "**Vergilius:** “Ta chỉ hỏi một điều. Các ngươi mang theo cái gì vào trong?”"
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
            "*Toàn bộ đèn hành lang chuyển sang đỏ thẫm.*\n"
            "*Loa đang phát lại đoạn băng chào mừng nhân viên mới... rồi bị một tiếng nhiễu mỏng cắt ngang như lưỡi dao.*\n"
            "-# Có mùi gì đó lẫn trong gió điều hòa. Mùi trà đen nóng... pha chút tanh lạnh của kim loại.\n"
            "*Một giọng phụ nữ chậm rãi, lịch sự đến rợn người, chiếm lấy mọi tần số.*\n"
            "**Garion:** “Ồ. Chào những vị khách đi lạc.”\n"
            "**Garion:** “Hai người bạn thân nhất của ta luôn là sự im lặng... và mùi kim loại của tách trà đen.”\n"
            "*Từ loa vang lên tiếng muỗng bạc khẽ gõ vào thành sứ — keng — nhẹ đến mức ai cũng nín thở.*\n"
            "**Garion:** “Ta có một cuốn sổ. Trong đó ghi ai thuộc về nơi này, họ sẽ chạy theo hướng nào khi hoảng loạn...”\n"
            "**Garion:** “...và họ làm vẻ mặt gì ngay khoảnh khắc hiểu ra là chẳng còn hướng nào cả.”\n"
            "*Im lặng vài giây.*\n"
            "**Garion:** “Các ngươi không có tên trong sổ.”\n"
            "**Garion:** “Thú vị thật. Đã bao lâu rồi ta mới không biết trước một gương mặt?”"
        ),
        "wait": 2.4,
    },
    {
        "kind": "text",
        "text": (
            "*Tiếng rót trà vang đều trong loa, không hề vội vã.*\n"
            "**Garion:** “Cứ đi xuống nữa đi. Giếng này sâu lắm — sâu đến mức đo đạc nó cũng chỉ là việc vô ích.”\n"
            "**Garion:** “Hãy cho ta xem các ngươi sẽ múc được gì từ đáy giếng đó lên.”\n"
            "**Garion:** “Đừng làm ta thất vọng bằng cách chết quá sớm.”\n"
            "-# Tiếng loa tắt phụt. Đèn trở lại trắng lạnh, nhưng mùi trà đen vẫn không tan."
        ),
        "wait": 2.2,
    },
    {
        "kind": "system",
        "text": "Trên bàn của Mira xuất hiện những tách trà còn bốc khói — đúng bằng số người trong đội.",
        "wait": 1.6,
    },
]

# Hành lang Huyết Vụ
KALI_CORRIDOR_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "...", "wait": 1.5},
    {"kind": "system", "text": "CẢNH BÁO · Tầng này không có trong bản vẽ.", "wait": 2.0},
    {
        "kind": "media", "slot": "kali_open", "label": "VIDEO · 20 giây",
        "text": "*Không nhạc. Chỉ có tiếng vải thô miết chậm trên lưỡi kiếm nặng. Ống kính lướt qua hàng xác Dị Thể vỡ nát rồi dừng lại ở mái tóc đỏ sẫm.*",
        "wait": 2.6,
    },
    {
        "kind": "text",
        "text": (
            "*Vergilius đưa tay chặn ngang cả đội. Lần đầu tiên kể từ khi bước qua cổng, bước chân ông chậm lại.*\n"
            "**Dante:** *<...Cái mùi sắt này...>* ?????!\n"
            "*Mặt sàn không còn thấy màu gạch. Chỉ là một vệt đỏ dài dẫn tới cuối hành lang.*\n"
            "*Một người phụ nữ ngồi tựa lưng vào tường thép, thanh đại kiếm đỏ đặt ngang đầu gối. Cô không ngẩng lên.*\n"
            "**Kali:** “Đừng bước lại gần quá. Tôi lười phải dọn thêm.”\n"
            "*Chiếc khăn trong tay cô đã sẫm màu đến mức không vắt ra nổi giọt nào nữa.*\n"
            "**Kali:** “Giết xong chúng sống lại. Sống lại thì giết tiếp.”\n"
            "**Kali:** “Cứu được một người hôm nay... thì ngày mai họ lại chết theo một kiểu khác. Đau hơn. Chậm hơn.”\n"
            "-# Cô khẽ thở ra một hơi rất dài, như người đã đứng gác qua một đêm không bao giờ chịu sáng.\n"
            "**Kali:** “Họ thuê tôi để canh cánh cửa này. Không ai thuê tôi nhớ sinh nhật lũ nhỏ. Vậy mà tôi vẫn nhớ.”\n"
            "**Kali:** “Tôi làm việc này đủ lâu rồi. Tôi nghỉ.”\n"
            "*Mắt cô khẽ ngước lên — không mang theo sát ý, chỉ còn sự mỏi mệt lạnh lẽo của một lưỡi kiếm đã chém quá nhiều lần.*\n"
            "**Kali:** “Vậy... những người mới tới. Các người còn lý do gì để bước xuống tầng dưới nữa?”"
        ),
        "wait": 1.6,
    },
]

# Phân cảnh mở Tầng 20
FLOOR20_OPEN_BEATS: list[dict[str, Any]] = [
    {"kind": "system", "text": "Phòng 20 · Không còn tầng nào bên dưới.", "wait": 2.0},
    {
        "kind": "media", "slot": "f20_open", "label": "VIDEO · 40 giây",
        "text": "*Màn hình đen đặc. Tiếng rót trà vang rất lâu, đều đặn như đồng hồ cát. Ánh vàng hắt lên từ mặt bàn: đôi găng đen, vạt áo choàng, và một cuốn sổ dày. Cô lật đến trang trắng cuối cùng rồi khẽ mỉm cười. Gương mặt chỉ lộ ra ở giây cuối.*",
        "wait": 3.0,
    },
    {
        "kind": "text",
        "text": (
            "*Dante gõ kim đồng hồ loạn xạ... rồi im bặt. Tiếng tích tắc đứng hẳn.*\n"
            "-# Không có cửa ra. Chỉ có ánh sáng vàng nhạt đổ xuống như bụi phấn từ trần nhà vỡ.\n"
            "-# Cả căn phòng nồng mùi trà đen và kim loại nguội."
        ),
        "wait": 1.8,
    },
    {
        "kind": "media", "slot": "f20_cups", "label": "ẢNH",
        "text": "*Số tách trà trên bàn bằng đúng số người chơi. Dưới đế mỗi tách đều khắc sẵn tên từng người.*",
        "wait": 2.6,
    },
    {
        "kind": "box",
        "text": "Garion · Arbiter of The Head\nHP: ???   ATK: ???   DEF: ???   Tốc độ: ???",
        "wait": 2.2,
    },
    {
        "kind": "text",
        "text": (
            "**Garion:** “Mời ngồi. Trà vẫn còn nóng.”\n"
            "*Cô đặt ấm sứ xuống đĩa. Không một giọt nào sóng ra ngoài.*\n"
            "**Garion:** “Đừng hỏi tên ta ở đây. ‘Binah’ vốn không phải tên của một con người.”\n"
            "-# “Đó là cái tên buồn của một nơi đầy những nấm mồ. Còn ta... chỉ là kẻ múc nước từ dưới giếng lên.”\n"
            "**Garion:** “Từ thuở nhỏ, ta đã nhìn qua bầu trời đầy sao, qua thứ ánh sáng chói lòa của bình minh... mà chẳng hề rung động.”\n"
            "**Garion:** “Thứ duy nhất từng khiến ta khát khao — là khoảnh khắc một nơi từng thuộc về ai đó hóa thành tro bụi.”\n"
            "**Garion:** “Và là nét mặt sống động trên gương mặt con người... ngay trước khi họ mất đi tất cả.”\n"
            "*Ánh mắt vàng lạnh lẽo dừng lại trên từng Thẻ Tên mà đội mang theo.*\n"
            "**Garion:** “Niềm tin luôn là thứ vũ khí ta yêu thích nhất. Nó để lại vết thương sâu lắm, phải không?”\n"
            "**Garion:** “Sớm thôi, Người Quét Dọn sẽ đến. Chỗ nào còn cặn bã, chúng luôn đến đúng giờ để dọn sạch.”\n"
            "**Garion:** “Vậy... hãy cho ta xem đi. Hai mươi tầng dưới lòng đất, nhặt về từng mảnh tên người chết...”\n"
            "**Garion:** “Các ngươi sẽ làm vẻ mặt gì khi nhận ra tất cả đều là vô ích?”"
        ),
        "wait": 1.8,
    },
]

# Hậu kết Giờ tan ca (bản 7)
SHIFT_END_BEATS: list[dict[str, Any]] = [
    {
        "kind": "media", "slot": "ending_shift", "label": "VIDEO · 60 giây",
        "text": "*Đèn các ban lần lượt tắt từ trên xuống dưới. Mỗi ban lóe lên một hình ảnh cuối cùng: trang truyện rách, bát cơm nóng, chiếc ly cạn, ống nghe bỏ ngỏ, cây sáp đỏ, chiếc ghế trống, vỏ đạn nguội, nắp quan tài khép hờ, cái gàu kéo nước. Chỉ còn lại ánh đèn bàn tiếp tân.*",
        "wait": 3.0,
    },
    {
        "kind": "text",
        "text": (
            "*Tiếng ròng rọc ngừng hẳn. Mùi kim loại trong tách trà đã tan, chỉ còn vị nước ấm bình thường.*\n"
            "*Mira cúi xuống nhìn tấm thẻ trống trên cổ mình — những nét mực mờ dần hiện ra thành tên cô.*\n"
            "**Mira:** “À...”\n"
            "**Mira:** “Ra là em cũng không về được.”\n"
            "*Cô không khóc. Cô chỉ mỉm cười thật khẽ, cầm bút gạch một đường ngay ngắn bên cạnh tên mình, không quên ghi thêm giờ tan ca.*\n"
            "*Rồi cô đẩy cuốn sổ chấm công sang phía các bạn.*\n"
            "**Mira:** “Vậy... mọi người giữ giúp em nhé.”"
        ),
        "wait": 2.4,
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
                "text": "*Hành lang tối. Một đốm đèn vàng lắc lư tiến lại, chỉ soi vừa đủ một chiếc ghế trống. Tiếng loa chào nhân viên mới chậm dần, méo đi, rồi tắt hẳn.*",
                "wait": 2.4,
            },
            {
                "kind": "text",
                "text": (
                    "*Mùi sơn mới và mùi thuốc sát trùng cũ trộn vào nhau.*\n"
                    "-# Có ai đó từng cười rất khẽ ở ngay đây — ngày đầu tiên đi làm, khi chưa ai biết cái giá của hai chữ “tình nguyện”.\n"
                    "**Don Đèn:** “Này! Người mới tới ơi! Trang truyện của hiệp sĩ ấy... có ai giữ hộ không?”\n"
                    "*Chiếc đèn lồng khẽ nghiêng. Bóng Don trải dài trên sàn như một cánh tay vươn hụt.*\n"
                    "**Dante:** *<...Cậu ấy không phải đang chặn đường. Cậu ấy đang đợi.>*\n"
                    "**Don Đèn:** “Ta đã đứng ở đây từ lúc mực còn ướt. Nếu các ngươi có đọc qua... đừng lật nhanh quá nhé.”"
                ),
                "wait": 1.6,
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
                "text": "*Cả đội nhìn qua mắt Sinclair: gương mặt từng đồng đội đều bị mực đen gạch kín.*",
                "wait": 2.4,
            },
            {
                "kind": "text",
                "text": (
                    "*Không khí đặc lại như màn hình nhiễu. Bức tường thở phập phồng theo từng nhịp tim.*\n"
                    "**Dante:** Cậu ấy đang nhìn chúng ta… hay nhìn một thứ khác đứng sau lưng chúng ta?\n"
                    "**Sinclair:** “Đừng cử động. Nếu tôi chớp mắt một lần nữa... các người cũng sẽ đổi mặt mất.”\n"
                    "-# Dưới sàn rơi một lá bùa nhàu nát. Chữ trên đó viết đi viết lại một câu: “Đừng tin thứ đang mỉm cười.”\n"
                    "**Sinclair:** “Hôm qua Gabriel còn hỏi tôi tối nay ăn gì. Sao chỉ qua một đêm... chẳng ai còn mặt mũi nữa?”"
                ),
                "wait": 1.6,
            },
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
                "text": "*Khung hình nghiêng qua nghiêng lại như mặt nước trong chai. Một vỏ lon rỗng lăn tới chạm mũi giày bạn.*",
                "wait": 2.2,
            },
            {
                "kind": "text",
                "text": (
                    "*Ánh đèn vàng quạch đổ xuống mặt quầy gỗ loang lổ. Ở đó xếp ngay ngắn năm chiếc ly.*\n"
                    "**Ishmael:** “Nói nhỏ thôi. Nếu nói to quá... tôi sẽ nhớ ra hôm nay là ngày nào mất.”\n"
                    "-# Không có nhạc nền. Chỉ có tiếng giọt nước nhỏ xuống đáy ly — tách... tách... — đều đặn đến phát điên.\n"
                    "**Ishmael:** “Giovanni nói chỉ cần quên một chút thôi, đủ để bước qua ca đêm. Tôi đã thử. Mà chẳng thấy nhẹ hơn tí nào.”\n"
                    "*Cô khẽ đẩy bàn tay run lên mặt quầy. Năm chiếc ly khẽ chạm nhau lanh canh.*"
                ),
                "wait": 1.6,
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
            {
                "kind": "text",
                "text": (
                    "*Giữa căn phòng trống chỉ có một chiếc bàn sắt và một ống nghe đang rung bần bật.*\n"
                    "*Faust đứng cạnh bàn, không hề chạm vào máy. Các ngón tay cô dính đầy phấn trắng từ bảng tính.*\n"
                    "**Faust:** “Ba mươi bảy phương án. Ba mươi bảy lần tính lại.”\n"
                    "-# Trên sàn là hàng trăm tờ giấy vò nát. Tờ nào cũng chỉ có một chữ ở góc dưới: “Hủy bỏ.”\n"
                    "**Faust:** “Faust biết chính xác ai sẽ khóc ở đầu dây bên kia. Và biết chính xác... chẳng có con đường nào sạch cả.”"
                ),
                "wait": 1.6,
            },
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
                "text": "*Bốn bức tường dán kín tranh vẽ bằng sáp màu. Vergilius dừng ở ngưỡng cửa, quay lưng lại không nhìn vào trong.*",
                "wait": 2.4,
            },
            {
                "kind": "text",
                "text": (
                    "*Căn phòng này ấm một cách kỳ lạ — ấm như có ai vừa ủ sẵn nồi cháo ở phòng bên cạnh.*\n"
                    "-# Trong góc phòng có hai chiếc ghế gỗ nhỏ kê sát nhau. Trên lưng ghế còn vết bút sáp đỏ nguệch ngoạc.\n"
                    "**Don:** “Người lớn hay hứa lắm... nhưng lần nào cũng quên mất giờ về.”\n"
                    "*Vergilius im lặng rất lâu. Vai ông khẽ chùng xuống — lần đầu tiên trông ông như một người già thật sự.*\n"
                    "**Vergilius:** “...Tụi nhỏ không cần thêm một lời hứa nữa đâu. Đi vào đi.”"
                ),
                "wait": 1.6,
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
                "text": "*Chiếc áo khoác đỏ vắt ngay ngắn trên lưng ghế. Thanh đại kiếm cắm sâu xuống sàn bê tông, chắn ngang lối đi.*",
                "wait": 2.5,
            },
            {
                "kind": "text",
                "text": (
                    "*Không có tiếng gầm. Chỉ có tiếng quạt thông gió cũ quay kẽo kẹt trên đầu.*\n"
                    "**Rodion:** “Đừng chạm vào cái ghế đó. Tôi lau sạch bụi sáng nay rồi.”\n"
                    "-# Trong túi áo khoác đỏ ló ra một góc thẻ tên chưa cháy — vẫn còn mùi cà phê nguội và khói thép.\n"
                    "**Rodion:** “Chị ấy bảo đi một lát rồi về. Ai mà ngờ... một lát ở đây dài đến thế.”\n"
                    "*Cô siết lấy chuôi kiếm, không nhìn xuống vết nứt dưới chân.*"
                ),
                "wait": 1.6,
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
                "text": "*Tiếng tách trà lanh canh vang qua loa. Một bàn tay run rẩy đặt lên cần gạt. Cắt. Một tiếng lên đạn khô khốc.*",
                "wait": 2.5,
            },
            {
                "kind": "text",
                "text": (
                    "*Mùi thuốc súng mới nồng gắt, lấn át cả mùi sắt rỉ của buồng giam.*\n"
                    "**Outis:** “Đứng yên tại chỗ. Mọi bước đi sai từ đây đều sẽ được tính bằng máu.”\n"
                    "*Trên bàn là sáu vỏ đạn đồng xếp thẳng tắp như danh sách điểm danh. Chỉ còn một chỗ trống cuối hàng.*\n"
                    "-# Ngoài hành lang xa xa, tiếng cười thong thả của Garion vọng lại như tiếng mưa gõ lên mái sắt.\n"
                    "**Outis:** “Một viên đạn cuối cùng. Ai cũng nghĩ mình sẽ không bao giờ phải ngắm vào người đứng cạnh mình.”"
                ),
                "wait": 1.6,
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
                "text": "*Hàng trăm cánh bướm trắng đậu kín khung hình rồi đồng loạt bay tán loạn, lộ ra một hàng quan tài đen lặng lẽ.*",
                "wait": 2.6,
            },
            {
                "kind": "text",
                "text": (
                    "*Không có mùi máu. Chỉ có mùi gỗ mới bào và hương hoa héo.*\n"
                    "**Yi Sang:** “Người sống hay đợi đến khi đóng nắp rồi mới chịu gọi tên. Tôi thì khác.”\n"
                    "-# Trên sàn là những chiếc hộp nhỏ buộc ruy-băng đen. Không có tấm nào ghi năm sinh — chỉ ghi ngày đi làm đầu tiên.\n"
                    "**Yi Sang:** “Tôi khóc trước... để đến lúc tất cả ngủ yên rồi, ít nhất còn có người nhớ là họ từng cười.”"
                ),
                "wait": 1.6,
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
                "text": "*Ròng rọc sắt tự quay kẽo kẹt trong bóng tối. Sợi dây ướt kéo chiếc gàu lên — bên trong là một vì sao nhỏ đang tàn dần.*",
                "wait": 2.5,
            },
            {
                "kind": "text",
                "text": (
                    "*Đứng ở mép giếng, có thể nghe thấy tiếng nước vọng lên từ rất sâu — như tiếng ai đó đang gọi tên mình nhưng bị bóp nghẹt.*\n"
                    "-# “Giếng sâu đến mức đo đạc nó cũng vô ích. Thứ chúng ta múc lên... chưa bao giờ là nước sạch.”\n"
                    "**Faust:** “Người ta thường gửi ánh sáng cho tương lai, vì tin rằng tương lai sẽ ấm hơn.”\n"
                    "*Ánh sáng vàng nhạt từ chiếc gàu soi rõ đôi mắt bình thản đến đau lòng của cô.*\n"
                    "**Faust:** “Faust chỉ thắc mắc... đến lúc ánh sáng này đi tới nơi, có ai còn đứng đó để nhận không.”"
                ),
                "wait": 1.6,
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
