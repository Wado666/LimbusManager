"""data/day_gieng_chapters.py

Toàn bộ dữ liệu cốt truyện THE WELL: BENEATH L CORP (Đợt 2–4: Tầng 1–20, 9 Elite, 9 Trạm Nghỉ,
Hành lang Huyết Vụ, Garion 3 pha và các kết cục). Thuần dữ liệu, không import discord.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# Phòng chọn trước Boss Room (3 lựa chọn mỗi ban)
# ---------------------------------------------------------------------------
ROOM_CHOICES: list[dict] = [
    {
        "key": "combat",
        "label": "Giao chiến — Dị Thể của event",
        "desc": "Thắng: hồi 15% SP cho đội.",
        "effect": "sp_15",
    },
    {
        "key": "incident",
        "label": "Sự cố",
        "desc": "+2 Power đòn đầu ở Boss Room, nhận 3 Bleed.",
        "effect": "pw2_bleed3",
    },
    {
        "key": "rest_short",
        "label": "Nghỉ ngắn",
        "desc": "Hồi 30% HP hoặc gỡ debuff.",
        "effect": "hp30_cleanse",
    },
]

# ---------------------------------------------------------------------------
# 9 Ban (Tầng 2–18) — mỗi ban: Mảnh ký ức, Elite (chọn đúng mới có thẻ), Trạm Nghỉ
# ---------------------------------------------------------------------------
CHAPTERS: list[dict] = [
    {
        "index": 1,
        "floors": "2",
        "floor_num": 2,
        "ban": "Điều Khiển",
        "title": "Ngày đầu đi làm",
        "fragment": "**Mảnh 1 — Giấc mơ.** Carmen đứng giữa phòng còn thơm mùi sơn. “Ngoài kia không ai khóc nữa, vì khóc không đổi được gì. Em muốn họ khóc lại được.” A không nói gì, chỉ ghi chép.",
        "elite_key": "lantern_don",
        "elite_name": "Lantern Don Quixote",
        "elite_prompt": "“Người hùng trong truyện luôn bước lên trước, phải không? Nàng đã bước lên. Vậy cớ sao không có trang sau?”",
        "elite_options": [
            {"key": "brave", "label": "Cô ấy dũng cảm, thế là đúng.", "correct": False, "reply": "Đèn phụt tắt. “Đúng ư? Thế thì người kế tiếp cũng phải bước lên!” Đánh tiếp."},
            {"key": "fool", "label": "Cô ấy thật dại.", "correct": False, "reply": "Don quay lưng và tan vào bóng tối."},
            {"key": "help", "label": "Cô ấy muốn giúp. Không cần kết thúc đẹp mới đáng được kể lại.", "correct": True, "reply": "“Vậy hiệp sĩ này sẽ soi đường. Cho đến trang cuối, dù trang ấy viết gì.”"},
        ],
        "card": "Elijah",
        "card_quote": "“Nếu em chờ, người khác sẽ phải thử. Em chỉ muốn lần này có ích trước khi kịp sợ.”",
        "rest_title": "Trạm Nghỉ 1: Tên trong sổ",
        "rest_body": "Don Đèn hỏi: “Người đã tiêm thuốc ấy, cô ta có được ghi vào sổ không?” Mira lật ngược mấy trang. Có. Không có giờ về.",
        "rest_options": [
            {"key": "read_name", "label": "Vậy ta đọc tên cô ấy lên.", "bond": 1, "grants_key": True},
            {"key": "move_on", "label": "Đi tiếp thôi, không còn giờ.", "bond": 0, "grants_key": False},
            {"key": "scribe_both", "label": "[Người Ghi Nhớ] Tôi sẽ nhớ cả tên cậu.", "bond": 1, "grants_key": True, "role": "scribe"},
        ],
        "key_name": "Đọc Tên",
    },
    {
        "index": 2,
        "floors": "3-4",
        "floor_num": 4,
        "ban": "Thông Tin",
        "title": "Sạch chưa",
        "fragment": "**Mảnh 2 — Cái giá đầu tiên.** Thí nghiệm Cogito trên người bắt đầu. Chữ “tình nguyện” còn chữ “biến chứng” bị gạch đi viết lại.",
        "elite_key": "red_sheet_sinclair",
        "elite_name": "Red Sheet Sinclair (Talisman)",
        "elite_prompt": "“Đừng lại gần. Lần trước tôi cũng tưởng là người nhà. Trên tay tôi… có gì?”",
        "elite_options": [
            {"key": "nothing", "label": "Không có gì cả.", "correct": False, "reply": "“Nói dối.” Đánh tiếp."},
            {"key": "shaking", "label": "Tôi không thấy thứ cậu thấy. Tôi thấy tay cậu đang run.", "correct": True, "reply": "“Nếu tôi nhìn nhầm… hãy gọi tên tôi. Đừng chỉ đỡ đòn.”"},
            {"key": "rip", "label": "Xé bùa.", "correct": False, "reply": "Cả đội dính Hoảng Loạn, đánh lại!", "penalty": "panic"},
        ],
        "card": "Gabriel",
        "card_quote": "“Tối qua mọi người vẫn hỏi tôi ăn gì. Sao họ hỏi được câu đó?”",
        "rest_title": "Trạm Nghỉ 2: Cái gì là thật",
        "rest_body": "Sinclair: “Lỡ sự thật là thứ tôi không muốn thấy thì sao?” Don Đèn vặn đèn nhỏ xuống: “Thì ta nhìn cùng.”",
        "rest_options": [
            {"key": "sit", "label": "Cùng ngồi xuống.", "bond": 1, "grants_key": True},
            {"key": "tough", "label": "Bảo Sinclair phải mạnh mẽ lên.", "bond": 0, "grants_key": False},
            {"key": "asker_breakfast", "label": "[Người Hỏi] Cậu muốn bọn tôi làm gì khi cậu nhìn nhầm?", "bond": 1, "grants_key": True, "role": "asker"},
        ],
        "key_name": "Bữa Sáng",
    },
    {
        "index": 3,
        "floors": "5-6",
        "floor_num": 6,
        "ban": "An Toàn",
        "title": "Ly cuối",
        "fragment": "**Mảnh 3 — Người gục ngã.** Sau cái chết trong phòng thí nghiệm, Carmen tìm cách ra đi. A tìm thấy cô khi đã quá muộn. Giovanni uống từ đêm đó.",
        "npc_event": "ong_ta",
        "elite_key": "sloshing_ishmael",
        "elite_name": "Sloshing Ishmael",
        "elite_prompt": "“Tỉnh thì phải nhớ. Uống đi, rồi chẳng ai phải cầm lái nữa.”",
        "elite_options": [
            {"key": "drink", "label": "Uống (buff Tê Liệt Đau, mất Thẻ Tên tầng này)", "correct": False, "reply": "Bạn nhận buff Tê Liệt Đau nhưng đánh mất Thẻ Tên.", "penalty": "lose_card"},
            {"key": "pour", "label": "Đổ ly.", "correct": False, "reply": "Cô nổi giận, thêm một pha đánh."},
            {"key": "toast", "label": "Một ly cho người đã đi. Rồi đứng dậy.", "correct": True, "reply": "“…Một ly. Ai say ở lại, tôi đá dậy.”"},
        ],
        "card": "Giovanni",
        "card_quote": "“Anh ấy bảo cô ấy có thể trở về. Tôi không hỏi ‘chắc không’.”",
        "rest_title": "Trạm Nghỉ 3: Người cầm lái",
        "rest_body": "Ông Tạ đẩy một bát mì về phía Ishmael: “Ăn đi đã. Say với đói thì quyết cái gì cũng dở.”",
        "rest_options": [
            {"key": "let_decide", "label": "Để Sinclair tự quyết khi tỉnh.", "bond": 1, "grants_key": True},
            {"key": "leave_behind", "label": "Đồng ý để cậu lại.", "bond": 0, "grants_key": False},
            {"key": "front_side", "label": "[Người Đi Đầu] Cô đi cạnh cậu ấy. Cô nhìn đường giỏi nhất.", "bond": 1, "grants_key": True, "role": "front"},
        ],
        "key_name": "Người Canh",
    },
    {
        "index": 4,
        "floors": "7-8",
        "floor_num": 8,
        "ban": "Đào Tạo",
        "title": "Cuộc gọi",
        "fragment": "**Mảnh 4 — Cái gàu.** Phần còn sống của Carmen được đặt vào bể chứa để sinh ra Cogito. Michelle gọi The Head vì không chịu nổi việc vẫn yêu những người làm ra chuyện đó.",
        "npc_event": "call_8",
        "elite_key": "regret_faust",
        "elite_name": "Regret Faust",
        "elite_prompt": "“Faust biết nhiều thứ. Phép tính sai. Vậy một lòng tốt giết hết mọi người thì gọi là gì?”",
        "elite_options": [
            {"key": "traitor", "label": "Phản bội.", "correct": False, "reply": "Cô gật đầu như đã chờ đáp án đó, rồi tan."},
            {"key": "not_fault", "label": "Không phải lỗi của cô.", "correct": False, "reply": "“Faust không cần được nói dối.” Đánh tiếp."},
            {"key": "wrong", "label": "Cô đã sai. Cái sai đó không phải toàn bộ con người cô.", "correct": True, "reply": "“Hiếm khi Faust không có câu trả lời. Faust sẽ đi theo đến khi tìm được.”"},
        ],
        "card": "Michelle",
        "card_quote": "“Xin đến nhanh. Tôi chỉ cần chuyện này dừng lại.”",
        "rest_title": "Trạm Nghỉ 4: Phép tính",
        "rest_body": "Faust Hối Tiếc lần đầu dùng chữ “tôi” thay cho “Faust”: “Tôi không biết dừng.”",
        "rest_options": [
            {"key": "clean_table", "label": "Lau bàn cùng cô.", "bond": 1, "grants_key": True},
            {"key": "calc_more", "label": "Tính giúp thêm một phương án.", "bond": 0, "grants_key": False},
            {"key": "sit_quiet", "label": "Im lặng ngồi cạnh.", "bond": 1, "grants_key": True},
        ],
        "key_name": "Biết Dừng",
    },
    {
        "index": 5,
        "floors": "9-10",
        "floor_num": 10,
        "ban": "Trung Tâm",
        "title": "Hai chiếc ghế nhỏ",
        "fragment": "**Mảnh 5 — Lý do còn lại.** Với Lisa và Enoch, phòng thí nghiệm là nơi đầu tiên có cơm ấm và người chờ về.",
        "elite_key": "love_hate_don",
        "elite_name": "In the Name of Love and Hate Don Quixote",
        "elite_prompt": "“Người lớn nào đến đây cũng quỳ xuống cho ngang tầm mắt chúng tôi rồi hứa. Các người cũng hứa chứ?”",
        "elite_options": [
            {"key": "promise", "label": "Hứa.", "correct": False, "reply": "Cô cười, rồi đánh mạnh hơn. “Ai cũng nói thế!”"},
            {"key": "cant_promise", "label": "Tôi không hứa được. Nhưng bây giờ tôi đang ở đây.", "correct": True, "reply": "Vergilius nói khẽ: “Câu trả lời khá hơn câu của ta năm đó.”"},
            {"key": "silent", "label": "Im lặng.", "correct": False, "reply": "“Đừng tin người lớn. Kể cả ta.” Cô tan đi."},
        ],
        "card": "Lisa & Enoch",
        "card_quote": "Lisa: “Chị Carmen đâu rồi?” · Enoch: “Vậy mình vẽ thêm đi.”",
        "rest_title": "Trạm Nghỉ 5: Hai hiệp sĩ",
        "rest_body": "Hai người Don ngồi tô nốt bức tranh sáp bỏ dở. Vergilius ném vào một cây sáp đỏ.",
        "rest_options": [
            {"key": "color", "label": "Cùng tô.", "bond": 1, "grants_key": True},
            {"key": "hurry", "label": "Giục cả đội đi.", "bond": 0, "grants_key": False},
            {"key": "ask_verg", "label": "[Người Hỏi/Ghi Nhớ] Hỏi Vergilius về chiếc ghế / hối hận.", "bond": 1, "grants_key": True, "flag": "asked_vergilius"},
        ],
        "key_name": "Nét Sáp Đỏ",
    },
    {
        "index": 6,
        "floors": "11-12",
        "floor_num": 12,
        "ban": "Kỷ Luật",
        "title": "Chiếc ghế trống",
        "fragment": "Trên ghế vắt một chiếc áo khoác còn ấm, trong túi là chiếc thẻ tên chưa cháy.",
        "elite_key": "sword_rodion",
        "elite_name": "The Sword Sharpened with Tears Rodion",
        "elite_prompt": "“Chị ấy bảo tôi giữ chỗ. Tôi giữ. Nghe quen không?”",
        "elite_options": [
            {"key": "stay", "label": "Ở lại bảo vệ chúng tôi.", "correct": False, "reply": "“Lại một lý do để đứng yên à?” Đánh tiếp."},
            {"key": "abandoned", "label": "Cô ấy bỏ các người rồi.", "correct": False, "reply": "Cô cuồng nộ!"},
            {"key": "find_her", "label": "Đi tìm chị ấy với chúng tôi.", "correct": True, "reply": "Tỉ lệ gặp Kali +5%!", "flag": "rodion_boost"},
        ],
        "card": "Kali",
        "card_quote": "“Tôi được thuê để canh cửa. Không ai thuê tôi nhớ sinh nhật tụi nhỏ. Vậy mà tôi nhớ.”",
        "rest_title": "Trạm Nghỉ 6: Bữa cơm",
        "rest_body": "Rodion: “Lúc giữ cái ghế đó, tôi quên là ghế để cho người ta ngồi.”",
        "rest_options": [
            {"key": "pull_chair", "label": "Kéo thêm một ghế trống cho Kali.", "bond": 1, "grants_key": True, "flag": "chair_for_kali"},
            {"key": "save_food", "label": "Cất đồ ăn để dành", "bond": 0, "grants_key": False},
        ],
        "key_name": "Chiếc Ghế",
    },
    {
        "index": 7,
        "floors": "13-14",
        "floor_num": 14,
        "ban": "Phúc Lợi",
        "title": "Câu giờ",
        "fragment": "**Mảnh 6 — Người đến đập cửa.** Daniel bị ép mở buồng giam để giữ chân Trọng Tài và Móng Vuốt.",
        "npc_event": "lever_14",
        "elite_key": "magic_bullet_outis",
        "elite_name": "Magic Bullet Outis",
        "elite_prompt": "“Một mạng đổi một con đường sạch. Sĩ quan giỏi gọi đó là giá rẻ. Chịu không?”",
        "elite_options": [
            {"key": "accept", "label": "Chịu.", "correct": False, "reply": "Một người ngã ngay. Outis không đi cùng."},
            {"key": "refuse", "label": "Từ chối và Clash thắng viên đạn thứ bảy.", "correct": True, "reply": "Outis gật đầu rồi nhập đội.", "no_auto_card": True},
        ],
        "card": None,  # Thẻ Daniel CHỈ phát ở cần gạt tầng 14!
        "card_quote": "Daniel: “Tôi giỏi giữ sổ sách và giờ giấc. Không ai dạy tôi cộng mạng người này để trừ mạng người kia.”",
        "rest_title": "Trạm Nghỉ 7: Rạn nứt",
        "rest_body": "Outis: “Ta đang đi xem người chết theo lịch. Vậy cái đội này tồn tại để làm gì?”",
        "rest_options": [
            {"key": "witness", "label": "Ta đi để làm chứng.", "bond": 1, "grants_key": True},
            {"key": "bough", "label": "Ta đi để lấy Cành Vàng.", "bond": 0, "grants_key": False},
            {"key": "together", "label": "Tôi cũng không biết, nhưng tôi không muốn đi thiếu ai.", "bond": 1, "grants_key": True},
        ],
        "key_name": "Không Bỏ Đội",
    },
    {
        "index": 8,
        "floors": "15-16",
        "floor_num": 16,
        "ban": "Ghi Chép",
        "title": "Tang lễ đến sớm",
        "fragment": "Mười chiếc quan tài mở nắp. Số em ghi mười một người ca này.",
        "elite_key": "solemn_lament_yi_sang",
        "elite_name": "Solemn Lament Yi Sang",
        "elite_prompt": "“Khóc trước cho người chưa khuất, phải chăng là thất lễ?”",
        "elite_options": [
            {"key": "still_alive", "label": "Phải, họ còn sống.", "correct": False, "reply": "Bướm trắng phủ kín, cả đội tăng Sinking."},
            {"key": "later_forbidden", "label": "Không, nếu sau này sẽ chẳng ai được phép khóc cho họ.", "correct": True, "reply": "Yi Sang gật đầu, lặng lẽ nhập đội."},
            {"key": "close_lid", "label": "Đóng nắp quan tài.", "correct": False, "reply": "Mở phòng ẩn, nhưng Yi Sang bỏ đi."},
        ],
        "card": "Benjamin",
        "card_quote": "“Tôi theo cậu ấy vì tin cậu ấy. Đến lúc ngừng tin được thì tôi đã không còn biết đi đâu khác.”",
        "rest_title": "Trạm Nghỉ 8: Dòng thứ mười một",
        "rest_body": "Yi Sang nhận ra Mira trước mọi người, nhưng không nói.",
        "rest_options": [
            {"key": "ask_yisang", "label": "Hỏi Yi Sang anh thấy gì", "bond": 0, "grants_key": False},
            {"key": "learn_count", "label": "Nhờ Mira dạy cả đội cách ghi sổ.", "bond": 1, "grants_key": True},
        ],
        "key_name": "Đếm Chậm",
    },
    {
        "index": 9,
        "floors": "17-18",
        "floor_num": 18,
        "ban": "Chiết Xuất",
        "title": "Cái giếng chưa có người canh",
        "fragment": "Căn phòng này đáng lẽ thuộc về Binah, mà Binah thì chưa tồn tại. Chỉ có một ấm trà đang sôi và một chiếc tách rót cho bạn.",
        "npc_event": "tea_18",
        "elite_key": "ardor_blossom_faust",
        "elite_name": "Ardor Blossom Star Faust",
        "elite_prompt": "“Một ngôi sao cháy hết thì còn lại gì? Đừng trả lời để an ủi Faust.”",
        "elite_options": [
            {"key": "ash", "label": "Tro.", "correct": False, "reply": "“Câu trả lời lười.” Đánh tiếp."},
            {"key": "light", "label": "Ánh sáng vẫn đang trên đường đến một người chưa sinh ra.", "correct": True, "reply": "Faust im lặng rồi đứng vào hàng ngũ."},
        ],
        "card": "Garion",
        "card_quote": "“Ai cũng hỏi ta tha hay không. Chưa ai hỏi ta có nhìn thấy họ không.”",
        "rest_title": "Trạm Nghỉ 9: Đêm cuối",
        "rest_body": "Trước khi xuống đáy, Dante đặt đồng hồ giữa bàn. Đến lượt người chơi, mỗi người tự gõ một câu (lưu lại tới tầng 19).",
        "rest_options": [
            {"key": "write_line", "label": "Tự gõ câu của mình.", "bond": 1, "grants_key": True, "modal": True},
        ],
        "key_name": "Đầu Bên Kia",
    },
]

# ---------------------------------------------------------------------------
# Sự kiện đặc biệt: Cần gạt tầng 14 (KHÔNG dùng phiếu làm lại!)
# ---------------------------------------------------------------------------
LEVER_14_OPTIONS: list[dict] = [
    {"key": "hold", "label": "Giữ tay anh lại.", "grants_daniel": False, "alert": 0, "reply": "Garion cười qua loa: “Tiếc thật.” Anh vẫn kéo cần. Một người bị Lock 1 Skill."},
    {"key": "open", "label": "Mở đi.", "grants_daniel": False, "alert": 1, "reply": "Dị Thể tràn ra, Cảnh Báo +1. Không nhận thẻ."},
    {"key": "choose", "label": "Anh tự chọn. Chúng tôi sẽ không bảo là mình chưa thấy gì.", "grants_daniel": True, "alert": 0, "reply": "“Cảm ơn. Vậy là có người biết.” Nhận Thẻ Tên **Daniel**!"},
]

# Sự kiện NPC tầng 5 (Ông Tạ), tầng 8 (Cuộc gọi 30s), tầng 18 (Tách trà 30s)
ONG_TA_OPTIONS: list[dict] = [
    {"key": "keep_ladder", "label": "Giữ cái thang giúp ông", "flag": "ong_ta", "reply": "Ông Tạ đi cùng và đánh dấu sẵn phòng nào là bẫy."},
    {"key": "skip", "label": "Bỏ qua, đi thẳng", "flag": None, "reply": "Ông khẽ gật đầu rồi quay lại quấn băng keo."},
]

CALL_8_OPTIONS: list[dict] = [
    {"key": "hang_up", "label": "Cúp máy.", "alert": 1, "flag": None, "reply": "Máy lại nằm trên tay cô, cuộc gọi tiếp tục từ chữ đang dở. **Cảnh Báo +1**."},
    {"key": "listen", "label": "Nghe đến hết.", "alert": 0, "flag": "heard_garion_call", "reply": "Ở đầu kia có tiếng đặt tách xuống đĩa: *“Cảm ơn. Cô làm tốt lắm.”* Đội biết Garion đang đến."},
    {"key": "say_dont", "label": "Nói vào máy: “Đừng.”", "alert": 0, "flag": None, "reply": "Đầu dây im rất lâu. *“Cô ấy đã nói rồi. Muộn mất rồi.”*"},
]

TEA_18_OPTIONS: list[dict] = [
    {"key": "drink", "label": "Uống.", "alert": 0, "flag": "drank_tea", "reply": "Đội nhận **Run Rẩy** nhưng thấy trước một đòn của Garion."},
    {"key": "smash", "label": "Đập vỡ tách trà.", "alert": 1, "flag": "smashed_tea", "reply": "Đội tăng công, nhưng Garion: *“Thô lỗ.”* Cô vào trận với đòn mở màn mạnh hơn (**Cảnh Báo +1**)."},
    {"key": "ignore", "label": "Không đụng.", "alert": 0, "flag": "refused_tea", "reply": "Trà nguội. Đôi khi từ chối một vị khách là đủ."},
]

# Tỷ lệ roll Hành lang Huyết Vụ (Kali) sau tầng 11, 13, 15, 17
KALI_ROLL_CHANCES: dict[int, float] = {11: 0.05, 13: 0.10, 15: 0.15, 17: 0.25}

# Các chặng Nhánh A tầng 20 (10 turn)
GARION_BRANCH_A_STAGES = [
    (1, 3, "Fairy & Lock", "Skill của đội bị khóa dần."),
    (4, 6, "Chain & Executioners", "Từng Elite bị kéo khỏi trận, để lại một câu."),
    (7, 9, "Shockwave & Pillar", "Vergilius đỡ thay. Ánh đỏ trong mắt ông yếu dần."),
    (10, 10, "Pillar of the Arbiter", "Vergilius quỳ một gối, ném Cành Vàng ra sau: “Chạy. Lần sau đi tìm cô ta.”"),
]

# 3 kết cục cuối sau Pha 3 nhánh B
FINAL_CHOICES: list[dict] = [
    {"key": "stop_a", "label": "Ngăn A lại.", "ending": "Không Còn Ngày Mai", "desc": "Ký ức vỡ: không Binah, không L Corp, mọi Thẻ Tên trắng trở lại."},
    {"key": "walk_away", "label": "Quay đi.", "ending": "Người Đứng Xem", "desc": "Cửa đóng sau lưng. Hoàn thành event."},
    {"key": "stay_watch", "label": "Ở lại nhìn đến cùng.", "ending": "check_true", "desc": "“Ta tìm gương mặt đó khắp nơi… và các ngươi không cười, cũng không quay đi.”"},
]
