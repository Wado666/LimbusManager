"""data/vitals_warnings.py

Database "Cảnh Báo Thể Trạng" — mỗi lần người chơi dùng 1 lệnh bot, nếu Sinh Mệnh Tuần
(Hardcore HP, core/economy.py), Đói/Khát (core/hunger.py), HOẶC thanh tích tụ/Bệnh Ma
Thạch (data/recipes.py + hệ nấu ăn) đang ở ngưỡng đáng lo, bot sẽ chèn 1 embed "debuff"
nhắc người chơi biết mình đang yếu/nhiễm thế nào.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/guild_supplies.py. core/vitals_warning.py (logic) +
cogs/vitals_warning.py (gửi embed) tự lo phần còn lại.

===================================================================
CÁCH THÊM ẢNH — điền URL vào list "images" của ĐÚNG trạng thái:
===================================================================
Mỗi trạng thái có kho ảnh RIÊNG (ảnh ngưỡng máu tử chỉ xoay vòng trong kho ngưỡng máu
tử, không lẫn sang trạng thái khác). Nhiều URL -> bot xoay vòng NGẪU NHIÊN kiểu "túi
bốc thăm" (dùng hết cả kho rồi mới xáo lại, không lặp liên tiếp 1 ảnh). List rỗng []
-> embed hiện KHÔNG có ảnh (không lỗi). Các state "ma_thach_*"/"taint_*" bên dưới CHƯA
có ảnh nào (list rỗng) — điền tay khi có, KHÔNG tự bịa link.
⚠️ Nên dùng link ổn định (không có tham số ex=/is=/hm= của CDN Discord vì sẽ hết hạn,
xem ghi chú ở data/gacha_banners.py).

===================================================================
"chance" — XÁC SUẤT hiện cảnh báo MỖI LẦN dùng lệnh (1.0 = lần nào cũng hiện):
===================================================================
Ngưỡng máu tử = 1.0 (hiện liên tục). Các ngưỡng nhẹ hơn thấp dần để không gây phiền.
"priority": số NHỎ hơn = nghiêm trọng hơn — nếu 1 lượt trúng nhiều cảnh báo cùng lúc
(VD vừa sắp chết vừa đói vừa nhiễm ma thạch), embed lấy tiêu đề/màu/ảnh của cảnh báo
priority thấp nhất, nhưng vẫn liệt kê đủ lời báo của các cảnh báo còn lại.

===================================================================
🩸➜🟣 BỆNH MA THẠCH — 2 NHÓM STATE MỚI:
===================================================================
1. "taint_*" — GIAI ĐOẠN Ủ BỆNH: đã bị nhiễm nhưng CHƯA phát bệnh. Đi theo ĐỒNG HỒ Ủ BỆNH
   (core/cooking.py::incubation_stage(), data/recipes.py::INCUBATION_*), tính bằng ngày
   SERVER (core/game_time.py — 1 ngày thật = 4.5 ngày server):
       0% -> 25% thời gian ủ  : im lặng, KHÔNG có cảnh báo nào (người chơi chưa biết gì).
       25% -> 70%             : "taint_warn"     — dấu hiệu nhẹ, mơ hồ (mệt mỏi, ù tai).
       70% -> 100%            : "taint_critical" — dấu hiệu rõ rệt, sắp phát bệnh.
   Key "combat" KHÔNG có (chưa ảnh hưởng gì thật, chỉ là dấu hiệu). Thanh tích tụ Ma Lực
   (0-100) KHÔNG còn tự sinh cảnh báo — nó chỉ là "liều lượng" dẫn tới nhiễm.
2. "ma_thach_*" — ĐÃ phát bệnh thật (severity trả về từ hệ nấu ăn/Bệnh Ma Thạch qua
   core/vitals_warning.py::_safe_disease_severity() — xem ghi chú ADAPTER ở đó): 4 mức
   Nhẹ/Vừa/Nặng/Hoá Đá, dùng CHUNG field "combat" như 3 mức HP để core/vitals_warning.py
   gộp chung 1 pipeline cộng dồn hiệu ứng duy nhất — chỉ khác Ở ĐÂY "combat" mang thêm
   2 khoá "mana_regen_mult"/"mana_cap_mult" (giảm hồi Mana + hạ trần Mana theo mức độ,
   core/user_level.py có thể đọc qua core/vitals_warning.py::mana_regen_multiplier()/
   mana_cap_multiplier() khi nào wiring vào combat thật) thay vì
   "damage_mult"/"evade_penalty"/"move_mult". Mức Hoá Đá còn có cờ rời "hp_drain": True
   — CHỈ để hiển thị dòng cảnh báo riêng (core/vitals_warning.py::combat_effect_text()),
   KHÔNG tự trừ máu gì ở module này (việc bào máu thật là của hệ Bệnh Ma Thạch đã có).
   Tên state CỐ Ý viết liền "mathach_..." (không có "_" giữa ma/thach) để khớp đúng
   cách cogs/vitals_warning.py tách "group" hiển thị RECOVERY_HINTS qua
   `key.split("_", 1)[0]` — "ma_thach_nhe" sẽ tách sai thành group "ma".
"""

# Ngưỡng % Sinh Mệnh Tuần (hp / trần theo Level, xem economy.hardcore_hp_cap()). Xét
# TỪ THẤP LÊN CAO — khớp ngưỡng đầu tiên là dừng. Muốn khắt khe/dễ thở hơn chỉ cần
# sửa số ở đây.
HP_TIER_THRESHOLDS: list[tuple[str, float]] = [
    ("hp_critical", 0.15),   # ≤ 15% — ngưỡng máu tử
    ("hp_severe", 0.30),     # ≤ 30% — trọng thương
    ("hp_wounded", 0.50),    # ≤ 50% — bị thương
]

# (Ngưỡng theo % thanh tích tụ Ma Lực trước đây — TAINT_METER_THRESHOLDS — đã bỏ: 2 state
# "taint_*" giờ đi theo giai đoạn Ủ BỆNH, xem data/recipes.py::INCUBATION_SILENT_UNTIL/
# INCUBATION_LATE_FROM để chỉnh mốc.)

# severity_key hệ Bệnh Ma Thạch trả về ("nhe"|"vua"|"nang"|"da") -> state_key bên
# dưới — dùng ở core/vitals_warning.py::current_states().
DISEASE_SEVERITY_TO_STATE: dict[str, str] = {
    "nhe": "mathach_nhe",
    "vua": "mathach_vua",
    "nang": "mathach_nang",
    "da": "mathach_da",
}

# severity CAO NHẤT đang hoạt động trong core/injury_status.py::get_active_injuries()
# ("mild"|"moderate"|"severe", data/injury_status.py::SEVERITY_ORDER) -> state_key bên
# dưới — CHỈ lấy severity NẶNG NHẤT nếu 1 người dính nhiều thương tổn cùng lúc (VD vừa
# Chảy Máu mild vừa Gãy Xương severe -> chỉ báo "injury_severe", KHÔNG hiện cả 2).
INJURY_SEVERITY_TO_STATE: dict[str, str] = {
    "mild": "injury_mild",
    "moderate": "injury_moderate",
    "severe": "injury_severe",
}

# Sàn/trần khi CỘNG DỒN nhiều trạng thái có hiệu ứng combat cùng lúc.
COMBAT_LIMITS: dict[str, float] = {
    "damage_mult_min": 0.30,     # sát thương gây ra không bao giờ thấp hơn 30% bình thường.
    "evade_penalty_max": 0.50,   # trừ tối đa 50 điểm % vào cơ hội né (EVADE_DODGE_CHANCE = 0.5).
    "move_mult_min": 0.20,       # di chuyển vẫn còn tối thiểu 1 bước (field_position đã kẹp max(1, ...)).
    "mana_regen_mult_min": 0.0,  # Hoá Đá có thể chặn ĐỨNG hồi Mana hoàn toàn (0%).
    "mana_cap_mult_min": 0.30,   # trần Mana không bao giờ bị hạ dưới 30% trần gốc.
}

VITALS_WARNINGS: dict[str, dict] = {
    # =================================================================
    # ❤️ SINH MỆNH TUẦN
    # =================================================================
    "hp_critical": {
        "priority": 0,
        "chance": 1.0,
        "title": "🩸 NGƯỠNG MÁU TỬ — Bạn Sắp Gục Ngã",
        "color": 0x8B0000,
        # ⚔️ Hiệu ứng THẬT trong Đấu Ma Pháp (PvP / Ma Nộm / Tháp Zenith) — xem
        # core/vitals_warning.py::combat_modifiers(). Áp DỤNG LIÊN TỤC khi đang ở
        # trạng thái này, KHÔNG phụ thuộc "chance" (chance chỉ quyết định tần suất hiện embed).
        "combat": {"damage_mult": 0.60, "evade_penalty": 0.25, "move_mult": 0.34},
        "lines": [
            "Từng bước chân nặng như đeo chì, mỗi lần nhấc chân là một lần thế giới quay cuồng.",
            "Hơi thở đứt quãng, mỗi nhịp hít vào đau buốt như có lưỡi dao cắm sâu trong lồng ngực.",
            "Cơn đau thấu xương chạy dọc từng đốt sống, máu vẫn rỉ ra không ngừng — bạn gần như không còn đứng vững.",
            "Tầm nhìn nhoè đi trong màu đỏ. Tai ù đặc, chỉ còn nghe tiếng tim đập yếu ớt của chính mình.",
            "Cơ thể không còn nghe lời nữa — chỉ cần thêm một cú nữa thôi là hết.",
            "[Mình... mình thật sự không muốn chết. Không phải ở một nơi như thế này...]",  # lời nhắn cuối cùng của người chơi trước khi gục.
        ],
        "images": [
            "https://animesher.com/orig/1/138/1383/13837/animesher.com_akame-ga-kill-tatsumi-gif-1383790.gif",
            "https://i.redd.it/which-death-made-you-cry-the-most-v0-8iex1l52r7kf1.jpg?width=1170&format=pjpg&auto=webp&s=3a74811a4dbf9455fe3e8faf26d72ea278556159",
            "https://i.pinimg.com/originals/c1/b8/86/c1b88623a32eaca18ecc65dc082ef6b9.gif",
            "https://i.pinimg.com/originals/ce/2b/8b/ce2b8bfecfed92bd68d4737f5a42d833.gif",
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTMec05nTerWyG83a3DdtP7CiRJK0SQ_TIXPnoWHBfF_r_ayW93bGHughQ&s=10",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551303816312262809/image.png?ex=6ab17bc3&is=6ab02a43&hm=96b3e6d4b3a106c1bddbd7e47ecaf94acb4a115a1fe2f729e8c12ac48db2dd4e&",
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSmXABlp31PYZGX7f5s8JSkN6pJWOlDO0_dvmHY9kfYT6ka0Otn4fDo2cM&s=10",
            "https://i.redd.it/i-imagined-a-crossover-thing-the-first-battle-against-v0-93yav8x3vgmf1.gif?width=640&auto=webp&s=771f584533f54278d663e502edd6dfe02e8846e9",
            "https://pbs.twimg.com/amplify_video_thumb/2091548451041693696/img/jKOcZ8jTgLMuo1Y6?format=webp&name=medium",
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQ7D0MyjPshDRGI6KJ4VPM8yNasanzKWtZcUD2SDbRWBJwXtG_oCEVLuSp-&s=10",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551570179220049970/72d38217-ba57-4bf6-ac3f-30f7ceed424b.png?ex=6ab273d5&is=6ab12255&hm=059f1cf43406a9ac608aaec512022106d311cb716cb04bd0d806f4dfced40df4&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551588252388163715/death_4.gif?ex=6ab284aa&is=6ab1332a&hm=1984d2dab72ade4916b891a82633fa10297a6868352febd6954423af7198413e&",
            "https://i.makeagif.com/media/4-28-2016/0AAer7.gif",
            "https://i.makeagif.com/media/9-12-2015/BBSTHk.gif",
            "https://31.media.tumblr.com/3ffd94c71b6381be0080e6bc19d9e3a8/tumblr_na4l8jl1Ml1r0ifk5o2_1280.gif",
            "https://i.makeagif.com/media/6-19-2021/nkSo7c.gif",
            "https://i.makeagif.com/media/3-19-2026/ch1Cj0.gif",
        ],
    },
    "hp_severe": {
        "priority": 2,
        "chance": 0.35,
        "title": "🩹 Trọng Thương",
        "color": 0xC0392B,
        "combat": {"damage_mult": 0.80, "evade_penalty": 0.10, "move_mult": 0.67},
        "lines": [
            "Vết thương rỉ máu, mỗi bước đi đều kéo theo một trận đau nhói.",
            "Bạn thở dốc, tay chân run nhẹ — cơ thể đang gào lên đòi được nghỉ ngơi.",
            "Băng bó tạm bợ đã thấm đỏ, bạn biết mình không thể cố thêm nhiều nữa.",
        ],
        "images": [
            "https://i.gifer.com/BzlH.gif",
        ],
    },
    "hp_wounded": {
        "priority": 4,
        "chance": 0.15,
        "title": "🤕 Bị Thương",
        "color": 0xE67E22,
        "combat": {"damage_mult": 0.92},
        "lines": [
            "Những vết bầm âm ỉ đau mỗi khi cử động mạnh.",
            "Bạn còn đi đứng được, nhưng cơ thể đã bắt đầu nặng nề hơn thường lệ.",
        ],
        "images": [
            "https://prodigits.co.uk/pthumbs/screensavers/down/anime/animeblood_tnh92hn9.gif",
        ],
    },

    # =================================================================
    # ☠️ TỬ VONG — Sinh Mệnh Tuần = 0. KHÔNG bao giờ tự phát từ current_states() (người đã
    # cạn máu bị main.py::global_hardcore_lock chặn lệnh TRƯỚC khi lệnh kịp chạy, nên
    # cog cảnh báo không có dịp hiện) — embed này do chính global_hardcore_lock gọi qua
    # cogs/vitals_warning.py::build_death_embed(), MỖI LẦN người đó thử dùng 1 lệnh bị khoá.
    # Kho ảnh xoay vòng riêng y hệt các trạng thái khác (pick_image("hp_dead")).
    # KHÔNG có "combat" — người đã gục không hành động được nữa.
    # =================================================================
    "hp_dead": {
        "priority": -1,
        "chance": 1.0,
        "title": "☠️ TỬ VONG — Bạn Đã Gục Ngã",
        "color": 0x1C1C1C,
        "lines": [
            "Thế giới tối sầm lại. Không còn đau, không còn lạnh — chỉ còn sự tĩnh lặng đến rợn người.",
            "Hơi thở cuối cùng tan vào không khí. Đôi tay buông thõng, không còn nhấc lên nổi nữa.",
            "Tiếng tim đập nhỏ dần rồi tắt hẳn. Bạn nằm đó, mắt mở trân trân nhìn lên khoảng không vô định.",
            "Máu đã thôi chảy. Mọi âm thanh xa dần, chỉ còn lại bóng tối lặng lẽ nuốt chửng bạn.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551327479543890121/tiktok_video.gif?ex=6ab191cd&is=6ab0404d&hm=92aac473b31f527576ed1609a17e18279bc8c3f6f2c69512bdc148dc277ff488&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551571209869594645/2fa95fad-b9fd-4b9c-9bb4-674c0969666d.png?ex=6ab274cb&is=6ab1234b&hm=3a434fc7f6b5082f37dca6cd4c3ecc427fbd2829bf8e67d786478d22eb3c92fd&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551571359388139621/image.png?ex=6ab274ee&is=6ab1236e&hm=e0f16958926733fba4ddf1ed9686c2fd29e45bb55ac7fd932e61e152ca80b935&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551571527038672998/image.png?ex=6ab27516&is=6ab12396&hm=6e1eb0d4c51f0e5878c88304ee691e42b7386133840d88edc8eba72d81ceb731&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551571883323818014/795808559_28271604752532780_1332912766942344475_n.png?ex=6ab2756b&is=6ab123eb&hm=dd6d6d40ff5d204e14c4ba12ec258fbf5195966336a5d31a8e5821e8482e9469&", 
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551572005659090994/image.png?ex=6ab27588&is=6ab12408&hm=c3cdab036a7f48880a3fc178ba03f728bfd5d579838428e20bc8bc728f7eb40d&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551572120083898439/image.png?ex=6ab275a4&is=6ab12424&hm=c02fb4972b8e827f93da3ae807982e5ea77b3f70291029593fbd31b3a5fa1633&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551572294533648454/image.png?ex=6ab275cd&is=6ab1244d&hm=47c34adef02671307708e46aa2a1a7ce21701eee4b6bcaae85055c4755ee6268&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551572411546337360/image.png?ex=6ab275e9&is=6ab12469&hm=ab3767b3f346c9c29d7a17d80f733f7ab06bb2ffb8d30f1229f2ab9d3ff19886&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551582066200813710/death_1.gif?ex=6ab27ee7&is=6ab12d67&hm=00c589f3ae9499b4fdc2d9b30707eecf1a22c5ae4af437cf72c4af0ad40a65f6&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551584588613025802/death_2.gif?ex=6ab28140&is=6ab12fc0&hm=e82b8e62dc7badbdb78b45d7d4a206fd18b3571b4833a829bf5d8bdfe7aa546e&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551572598565904477/image.png?ex=6ab27616&is=6ab12496&hm=dbff890032f33a2a0eeda441012d16cee65c7837d63dd160934edbd0c4b72c04&",
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551586477480349826/death_3.gif?ex=6ab28303&is=6ab13183&hm=360c17337e5241867390d460593718a789b3e220a9e1f6df7cb94a8c47364f6b&",
            "https://i.redd.it/1426b0y1q99b1.gif",
            "https://i.makeagif.com/media/9-22-2015/2Bgjim.gif",
            "https://images.steamusercontent.com/ugc/536258467528881214/E5AF0BC56A619A67E4B731F9895E15520A1398C5/?imw=5000&imh=5000&ima=fit&impolicy=Letterbox&imcolor=%23000000&letterbox=false",
            "https://images.steamusercontent.com/ugc/99476231542716162/73D651995677944843DD81AE3CBB84BA64DAB111/?imw=5000&imh=5000&ima=fit&impolicy=Letterbox&imcolor=%23000000&letterbox=false",
            "https://i.makeagif.com/media/10-17-2015/1SXe4_.gif",
            "https://i.pinimg.com/originals/93/4e/8b/934e8b67fc8024b66591329158e1ca0f.gif",
            "https://animesher.com/orig/0/82/822/8228/animesher.com_akame-ga-kill-sad-kurome-822864.gif",
            "https://i.makeagif.com/media/6-07-2016/jEpBZZ.gif",
            "https://i.makeagif.com/media/3-26-2016/EbfCjB.gif",
            "https://i.pinimg.com/originals/eb/40/b7/eb40b71c1fcbd9a5e6eab8c749365226.gif",
            "https://i.makeagif.com/media/4-01-2025/YrlSBl.gif",
        ],
    },

    # =================================================================
    # 🍗 ĐÓI  (ngưỡng theo core/hunger.py: CRITICAL_THRESHOLD / WARN_THRESHOLD)
    # =================================================================
    "hunger_critical": {
        "priority": 5,
        "chance": 0.5,
        "title": "😣 Đói Cồn Cào",
        "color": 0xD35400,
        "lines": [
            "Bụng đói cồn cào, quặn thắt từng cơn — bạn chẳng nghĩ được gì ngoài một bữa ăn.",
            "Cơn đói khiến tay chân bủn rủn, đầu óc lơ mơ, mỗi cử động đều tốn sức gấp đôi.",
            "Dạ dày trống rỗng như đang tự nuốt lấy chính mình.",
        ],
        "images": [
            "https://media.tenor.com/fNAQ5n0XKJ8AAAAM/one-piece-one-piece-sanji.gif",
            "https://media.tenor.com/gLXQn5UUo8UAAAAM/kanna-kamui-sad.gif",
            "https://media.tenor.com/HKmws44e1sUAAAAM/starving-alien.gif",
        ],
    },
    "hunger_warn": {
        "priority": 9,
        "chance": 0.15,
        "title": "😐 Hơi Đói",
        "color": 0xF1C40F,
        "lines": [
            "Bụng bắt đầu réo lên nho nhỏ — đến lúc tìm gì đó bỏ bụng rồi.",
            "Bạn thấy hơi hụt hơi, chắc do đã lâu chưa có gì vào bụng.",
        ],
        "images": [
            "https://media.tenor.com/wOyAFNRdg1IAAAAM/anime-miyakawa.gif",
            "https://media.tenor.com/iw5o7VV16rEAAAAM/hungry-panda.gif",
        ],
    },

    # =================================================================
    # 💧 KHÁT
    # =================================================================
    "thirst_critical": {
        "priority": 6,
        "chance": 0.5,
        "title": "🥵 Khát Cháy Cổ",
        "color": 0x2E86C1,
        "lines": [
            "Cổ họng khô rát như cát, mỗi lần nuốt nước bọt đều đau nhói.",
            "Môi nứt nẻ, lưỡi dính chặt vào vòm miệng — bạn khát đến mức choáng váng.",
            "Cơn khát thiêu đốt khiến mắt hoa lên, chỉ mong có một ngụm nước.",
        ],
        "images": [
            "https://media.tenor.com/nhtTOqP50-YAAAAM/heat-heat-wave.gif",
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTl9YYRY8wzpff6jqkRi889tOrXVJEcI8JXd6DUbF5bRA&s",
        ],
    },
    "thirst_warn": {
        "priority": 10,
        "chance": 0.15,
        "title": "😐 Hơi Khát",
        "color": 0x85C1E9,
        "lines": [
            "Cổ họng bắt đầu khô — một ngụm nước lúc này sẽ dễ chịu lắm.",
            "Bạn liếm môi, nhận ra mình đã lâu chưa uống gì.",
        ],
        "images": [
            "https://media.tenor.com/ZgNtd5VVQssAAAAM/spongebob-squarepants-spongebob.gif",
        ],
    },

    # =================================================================
    # 🟣 MA THẠCH — GIAI ĐOẠN Ủ BỆNH (đã nhiễm, chưa phát bệnh, không có "combat").
    # =================================================================
    "taint_warn": {
        "priority": 11,
        "chance": 0.15,
        "title": "😶‍🌫️ Mệt Mỏi Khó Hiểu",
        "color": 0x9B59B6,
        "lines": [
            "Dạo này bạn thấy người mệt hơn thường lệ, dù chẳng làm việc gì nặng nhọc.",
            "Thoáng chút ù tai, như có gì đó rất nhỏ vừa lách qua đầu óc rồi biến mất.",
            "Đầu lưỡi thỉnh thoảng lại tê tê một vị khó tả, chẳng rõ từ đâu ra.",
            "Bạn tự hỏi liệu món ăn hôm nọ có thật sự \"sạch\" như mình nghĩ.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551537627398799390/content.png?ex=6ab25584&is=6ab10404&hm=eb3e7bd99b68051f6607ae22ddcb921820e68619c63008d6feaa9cbad14f03a2&",
        ],
    },
    "taint_critical": {
        "priority": 8,
        "chance": 0.35,
        "title": "🟣 Ma Lực Rục Rịch Trong Người",
        "color": 0x8E44AD,
        "lines": [
            "Cơn ù tai rõ rệt hơn hẳn, thỉnh thoảng tầm nhìn ánh lên 1 quầng tím nhạt.",
            "Có gì đó đang tích tụ dưới da — không đau, nhưng có cảm giác rất lạ.",
            "Bạn cảm thấy mình trở nên chán ăn hơn mọi khi.",
            "Ngủ bao lâu cũng không hồi sức, hai chân bỗng nặng trĩu chỉ sau vài bước đi.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551541257958989905/content.png?ex=6ab258e6&is=6ab10766&hm=af22da5e461e4b97804f2c8c97098c799d38b7ae6edb63746371f6e2136bd2b7&",
        ],
    },

    # =================================================================
    # 🩸➜🟣 BỆNH MA THẠCH — ĐÃ PHÁT BỆNH THẬT, 4 mức, "combat" mang mana_regen_mult/
    # mana_cap_mult (xem docstring đầu file). Mức Hoá Đá còn có "hp_drain": True.
    # ⚠️ 2 số Mana ở đây CHỈ ĐỂ HIỂN THỊ (combat_effect_text()) và được ĐỒNG BỘ đúng với
    # data/injury_status.py::mana_effects_by_severity — hiệu ứng Mana THẬT do
    # core/injury_status.py::mana_modifiers() áp qua core/user_level.py. ĐỪNG wire thêm
    # mana_regen_multiplier()/mana_cap_multiplier() vào user_level, sẽ bị nhân đôi.
    # =================================================================
    "mathach_nhe": {
        "priority": 7,
        "chance": 0.5,
        "title": "🩶 Bệnh Ma Thạch — Mức Nhẹ",
        "color": 0xA569BD,
        "combat": {"mana_regen_mult": 0.50, "mana_cap_mult": 0.90},
        "lines": [
            "Từng mạch ma lực trong người hơi rối loạn — hồi Mana chậm hơn bình thường.",
            "Cơn mệt mỏi kéo dài không rõ lý do — ngủ bao lâu cũng không hồi sức.",
            "Thi thoảng một cơn tê nhẹ chạy dọc cánh tay, biến mất sau vài giây.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551561528648400977/BeautyPlus-OBJECT-REMOVER-1789991466721.jpg?ex=6ab26bc7&is=6ab11a47&hm=d4d668fa5429a445699ea3ab42a384dfdd2b59de428a8633b1ff5e6273c34231&",
        ],
    },
    "mathach_vua": {
        "priority": 3,
        "chance": 0.6,
        "title": "💜 Bệnh Ma Thạch — Mức Vừa",
        "color": 0x7D3C98,
        "combat": {"mana_regen_mult": 0.20, "mana_cap_mult": 0.75},
        "lines": [
            "Ma lực trong người đã bắt đầu kết tinh thành từng mảng nhỏ dưới da.",
            "Bạn cảm nhận rõ Mana rò rỉ ra ngoài mỗi khi cố tập trung.",
            "Cơn đau đầu choáng váng xuất hiện thường xuyên hơn, khiến bạn khó chịu.",
            "Bạn có cảm giác như không còn sức lực, và bất đầu ngất đi.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551533525876871218/ma_thach.gif?ex=6ab251b2&is=6ab10032&hm=7d76b89c7133536e19f84590a1da050cbadf0c3a42b6f041f70bf02ffaa060be&",
        ],
    },
    "mathach_nang": {
        "priority": 1,
        "chance": 0.8,
        "title": "🟪 Bệnh Ma Thạch — Mức NẶNG",
        "color": 0x4A235A,
        "combat": {"mana_regen_mult": 0.0, "mana_cap_mult": 0.50},
        "lines": [
            "Từng mảng da bắt đầu cứng lại thành tinh thể — Mana gần như không thể tự hồi.",
            "Từ hai bàn chân trở lên, da chuyển dần sang màu tím đục, khi chạm vào cứng như đá.",
            "Bác Sĩ nào khám cho bạn cũng chỉ lắc đầu — ma thuật thông thường vô dụng với thứ ma thạch đã kết tinh trong người bạn.",
            "Cơn đau âm ỉ lan khắp người mỗi khi ma lực trong bạn cố thoát ra ngoài.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551554526841151588/image.png?ex=6ab26541&is=6ab113c1&hm=8d7e8c2b701128b454c5673143bd7cb83f68c9869dcb85713843a7d5d74a3db1&",
        ],
    },
    "mathach_da": {
        "priority": -0.5,
        "chance": 1.0,
        "title": "🪨 HOÁ ĐÁ",
        "color": 0x1C1C1C,
        "combat": {"mana_regen_mult": 0.0, "mana_cap_mult": 0.30, "hp_drain": True},
        "lines": [
            "Từng đường ma lực cuối cùng đã kết tinh cứng — cơ thể bạn đang hoá thành đá.",
            "Ma thạch tím đã phủ quá nửa thân, và vẫn đang lan lên mỗi phút trôi qua.",
            "Máu chảy ra ngoài nhanh bất thường, như thể chính ma thạch đang gặm nhấm sự sống.",
            "Đây là bệnh nan y... không thủ thuật nào của Bác Sĩ còn cứu nổi, chỉ ma thuật giải độc Thần cấp mới chữa được. Và bạn gần như không còn thời gian.",
        ],
        "images": [
            "https://cdn.discordapp.com/attachments/1517544848918450191/1551564596622655498/ma_thach_1.gif?ex=6ab26ea2&is=6ab11d22&hm=0de065f4ec27a249414c333a76789846fb48168639277fa28dc7136b2dd4464e&",
        ],
    },

    # =================================================================
    # 🩸 TÌNH TRẠNG THƯƠNG TỔN (Đấu Ma Pháp, core/injury_status.py) — Chảy Máu/Gãy
    # Xương/... đang bào Sinh Mệnh Tuần theo giờ thật, SONG SONG với hệ Ma Thạch/Đói/
    # Khát. CHỈ báo state của thương tổn NẶNG NHẤT đang hoạt động (xem
    # INJURY_SEVERITY_TO_STATE ở trên) — không liệt kê tên từng thương tổn cụ thể ở
    # đây (tên/mô tả thật đọc qua core/injury_status.py::injuries_display_lines(),
    # cogs/vitals_warning.py tự chèn thêm field riêng khi state bắt đầu bằng "injury_").
    # KHÔNG có "combat" — DOT máu không ảnh hưởng trực tiếp damage/evade/move/mana.
    # =================================================================
    "injury_mild": {
        "priority": 7.5,
        "chance": 0.2,
        "title": "🩹 Vết Thương Đang Rỉ",
        "color": 0xD98880,
        "lines": [
            "Một vết thương nhỏ từ trận vừa rồi vẫn còn âm ỉ, chưa được xử lý dứt điểm.",
            "Không nghiêm trọng, nhưng cứ để vậy thì cũng không tự lành nhanh được.",
        ],
        "images": [],
    },
    "injury_moderate": {
        "priority": 3.5,
        "chance": 0.4,
        "title": "🩸 Thương Tổn Đang Nặng Dần",
        "color": 0xB03A2E,
        "lines": [
            "Vết thương từ trận đấu chưa được chữa đang bắt đầu trở nặng theo thời gian.",
            "Máu vẫn rỉ đều, mỗi phút trôi qua là một chút Sinh Mệnh Tuần mất thêm.",
        ],
        "images": [
            "https://i.makeagif.com/media/9-12-2015/tVefTW.gif",
            "https://i.makeagif.com/media/7-11-2015/MIuj5a.gif",
        ],
    },
    "injury_severe": {
        "priority": 1.5,
        "chance": 0.7,
        "title": "🩸 THƯƠNG TỔN NGHIÊM TRỌNG",
        "color": 0x641E16,
        "lines": [
            "Vết thương đã trở nặng đáng kể — nếu không được Bác Sĩ xử lý sớm, hậu quả sẽ khó lường.",
            "Máu chảy nhanh hơn hẳn, cơ thể đang mất Sinh Mệnh Tuần với tốc độ đáng lo.",
        ],
        "images": [
            "https://giffiles.alphacoders.com/148/148576.gif",
            "https://i.makeagif.com/media/9-12-2015/BBSTHk.gif",
            "https://i.makeagif.com/media/6-19-2021/nkSo7c.gif",
            "https://64.media.tumblr.com/06d3f713b62606109faaaf9210b5b688/tumblr_mtyu9w9DXg1r3z3s3o3_500.gifv",
            "https://i.makeagif.com/media/3-19-2026/ch1Cj0.gif",
        ],
    },
}

# Gợi ý cách hồi phục — hiện ở footer, theo nhóm trạng thái (tiền tố key, tách qua
# `key.split("_", 1)[0]` ở cogs/vitals_warning.py — "mathach_..." viết liền để tách
# đúng thành group "mathach", xem docstring đầu file).
RECOVERY_HINTS: dict[str, str] = {
    "hp": "💡 Tìm Bác Sĩ (!treat) hoặc dùng Bình Hồi Phục: /dung kho_vat_tu health_potion",
    "hunger": "💡 Ăn uống ở Quán Xá, hoặc mua Khẩu Phần ở Kho Vật Tư Hội Mạo Hiểm Giả.",
    "thirst": "💡 Uống nước ở Quán Xá, hoặc mua Bầu Nước Suối ở Kho Vật Tư Hội Mạo Hiểm Giả.",
    "taint": "💡 Đừng ăn thêm đồ lạ. Nếu các dấu hiệu nặng dần, chuẩn bị tìm Bác Sĩ (liệu trình `hut_ma_luc`) ngay khi phát bệnh.",
    "mathach": "💡 Chỉ chữa được khi còn mức Nhẹ: Bác Sĩ làm liệu trình `hut_ma_luc` đều đặn (bỏ bê quá 6 giờ tiến độ tụt lại). Từ khi ma lực bắt đầu kết tinh (mức Vừa) là bệnh nan y — chỉ giải độc Thần cấp cứu được.",
    "injury": "💡 Tìm Bác Sĩ Đấu Ma Pháp chữa đúng thủ thuật ứng với thương tổn — xem chi tiết ở `/id`.",
}

# Thông báo khoá + cách thoát, hiện ở field của embed tử vong (xem
# cogs/vitals_warning.py::build_death_embed()). Sửa ở đây nếu đổi luật khoá/hồi sinh.
# 2 phiên bản theo công tắc `!week_revive` (core/economy.py::weekly_revive_enabled()).
# Bác Sĩ KHÔNG cứu được người đã chết (core/clinic.py::attempt_treatment() reason="dead").
DEATH_NOTICE_REVIVE_ON: str = (
    "Sinh Mệnh Tuần của bạn đã **cạn**. Hầu hết lệnh của bot bị khoá.\n"
    "• Sang tuần ISO mới (**Thứ 2**) bạn sẽ được **hồi sinh tự động**.\n"
    "• Hoặc nhờ **Admin** hồi sinh sớm hơn.\n"
    "• Dùng `med_status` để xem chi tiết tình trạng của bạn."
)
DEATH_NOTICE_REVIVE_OFF: str = (
    "Sinh Mệnh Tuần của bạn đã **cạn**. Hầu hết lệnh của bot bị khoá.\n"
    "• Hồi sinh tự động theo tuần ISO đang **TẮT** — bạn sẽ ở lại trạng thái này cho tới "
    "khi **Admin** hồi sinh.\n"
    "• Bác Sĩ không cứu được người đã chết.\n"
    "• Dùng `med_status` để xem chi tiết tình trạng của bạn."
)
