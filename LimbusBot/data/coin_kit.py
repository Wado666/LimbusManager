"""data/coin_kit.py

Ánh xạ (id_key -> {skill_name: coin_types}) cho hệ "Phân Loại Kỹ Năng" (Coin Type — xem
core/coin_types.py cho định nghĩa 6 loại: Normal/Unbreakable/Counter/Follow-Up/Lucky/
AOE). Cùng quy ước "confidence" như data/status_kit.py.

🪙 ĐÃ CHUYỂN SANG MULTI-COIN (PER-DICE): mỗi entry trong "skills" giờ là 1 LIST độ dài
ĐÚNG BẰNG số Dice thật của Skill đó (xem data/identities.py), KHÔNG còn 1 string chung
cho cả Skill — đúng cơ chế thật Limbus Company (1 Skill nhiều Dice có thể mang NHIỀU
Coin Type khác nhau cùng lúc). Skill nào TRƯỚC ĐÂY gán "toàn bộ Skill 1 loại" (VD
Unbreakable) mà KHÔNG có bằng chứng wiki cụ thể về Coin nào-là-Coin nào, mình áp dụng
quy ước: gán loại đặc biệt vào ĐÚNG 1 Coin CUỐI (Coin "quyết định"/nặng nhất của combo),
các Coin còn lại để Normal — giống case Zwei Ish thật trong game (đa số Coin thường,
chỉ 1 Coin "cắn lại"). Riêng "Ashen Bond" (Angelica) có bằng chứng wiki rõ ràng "cả 2
page CHỈ TOÀN dice Counter" -> gán TOÀN BỘ Coin là Counter, không theo quy ước 1-Coin-
cuối. Xem comment tại từng entry bên dưới để biết Coin nào theo quy ước, Coin nào có
căn cứ thật.

✅ WIRING (cập nhật): Unbreakable/Counter/Lucky/AOE(Unclashable) đã wiring từ trước ở
core/battle.py + core/dungeon_battle.py. 2 việc còn thiếu đã BỔ SUNG ở bản này:
  - AOE (nửa vế "nhắm trúng TOÀN BỘ mục tiêu"): wiring RIÊNG cho Dungeon qua 1 pre-pass
    đầu resolve_turn() (core/dungeon_battle.py) — Skill AOE giờ dội thêm ĐÚNG dmg đã roll
    lên MỌI Quái còn sống khác (splash, không qua Block/Clash của quái phụ). PvP không
    cần (chỉ 1 đối thủ).
  - Follow-Up: trước chỉ là nhãn hiển thị, giờ GATE thật trong roll_skill() (cả 2 file)
    — Skill mang Follow-Up Coin mà chưa có cờ has_follow_up() thì bị chặn dùng luôn,
    không chỉ mất bonus dmg như trước.
Hiện tại CẢ 6 Coin Type đều có tác dụng gameplay thật, không còn loại nào "chỉ là nhãn".

⚠️ ĐÃ ĐỐI CHIẾU VỚI WIKI THẬT (limbuscompany.wiki.gg) cho những id TRÙNG tên với 1
Identity/E.G.O CHÍNH THỨC trong game gốc — nhưng cần đọc kỹ điểm mấu chốt sau trước khi
tin tưởng "verified" = đúng y hệt game:

  1. Bản THÂN hệ "Coin Type" 6 loại (Normal/Unbreakable/Counter/Follow-Up/Lucky/AOE) LÀ
     HỆ PHÂN LOẠI TỰ CHẾ của board Trello "Phân Loại Kỹ Năng" (xem ảnh đính kèm), KHÔNG
     PHẢI thuật ngữ chính thức của Limbus Company. Game gốc CÓ "Unbreakable Coin" (đúng
     y hệt tên + cơ chế — coin không vỡ khi thua Clash, roll lại Power=1 khi thua) VÀ có
     khái niệm "Counter Skill"/"Follow-Up" — NHƯNG "Counter" trong game gốc là 1 loại
     LỆNH PHÒNG THỦ riêng (chọn thay Guard/Evade trước trận), KHÔNG PHẢI 1 "coin" gắn
     trên Skill tấn công như board Trello mô tả. "Lucky Coin" (5% x5 giá trị) KHÔNG tồn
     tại trong game gốc dưới bất kỳ hình thức nào — đây là cơ chế người tạo bot TỰ NGHĨ
     RA, không có gì để "khớp wiki". Vì vậy CHỈ Unbreakable Coin (và ở mức thấp hơn,
     Follow-Up) là có thể đối chiếu trực tiếp với wiki; Counter/Lucky/AOE trong file này
     vẫn là suy diễn theo flavor/board Trello, KHÔNG có "đáp án đúng" nào trên wiki để
     chép lại — mình đã cố gắng chọn theo tinh thần gần nhất (VD AOE cho 2 Skill "0 Dice,
     trúng chắc chắn" ăn khớp khá tốt với khái niệm chung "Uncounterable" của game).

  2. ⚠️ ĐÍNH CHÍNH LẦN 2 (quan trọng): "The Black Silence" và "Angelica" TRƯỚC ĐÂY bị
     đánh giá NHẦM là "tự chế 100%, không có wiki" — SAI. Cả hai là nhân vật THẬT của
     Library of Ruina (Roland/Angelica, cặp đôi cùng mang danh "Black Silence" qua 2 thế
     hệ), có hẳn trang Reception boss riêng trên libraryofruina.wiki.gg ghi rõ dice/hiệu
     ứng của TỪNG Combat Page — ĐÃ tra lại toàn bộ và sửa các gán sai ở mục "skills" của
     2 id này bên dưới (hầu hết gán "aoe"/"unbreakable"/"counter"/"lucky" cũ hoá ra chỉ
     đoán theo TÊN, không khớp cơ chế thật — trừ 1 phát hiện mới: "Ashen Bond" của
     Angelica xác nhận là page CHỈ TOÀN dice Counter thật, khớp Counter Coin).

     ⚠️ ĐÍNH CHÍNH LẦN 1: "The Index Nursefather - Rien" và "Shi Faust" TRƯỚC ĐÂY bị đánh
     giá NHẦM là tự chế — thực ra 2 id này dựa trên Identity THẬT trong game (Yi Sang
     "The House of Spiders: The Index Nursefather" và "Shi Assoc. East Section 3 Faust",
     chỉ đổi tên nhân vật/lore/số liệu cho khớp bot, không đổi tên Skill) — ĐÃ tra lại và
     cập nhật ở mục "skills" bên dưới, xem chi tiết ngay tại entry của từng id.

  3. Với các id THẬT trong Limbus Company (Solemn Lament Yi Sang, LCE Ardor Blossom Star
     Faust, Heishou Pack - Mao Branch Adept Faust, N Corp. Contempt/Awe Ryōshū...) — đã
     tra Category:Identities_with_Unbreakable_Coin trên limbuscompany.wiki.gg và xác nhận
     CẢ 4 id trên đều có mặt trong danh sách (nghĩa là chắc chắn có ÍT NHẤT 1 Skill mang
     Unbreakable Coin thật trong game) — nhưng KHÔNG có nguồn nào xác nhận CHÍNH XÁC skill
     nào trong 2-3 skill của mỗi id là skill đó (nhiều id thật có Skill 3-2 "Empowered"/
     Awakening riêng ngoài 3 Skill thường mà bot không có trong data). Mình chọn gán vào
     ĐÚNG Skill nặng nhất/tốn CD dài nhất trong bộ đang có ở bot (hợp lý nhất về mặt thiết
     kế) — đánh dấu "verified (category-match)" thay vì "verified" tuyệt đối, để bạn biết
     đây là suy luận có căn cứ thật chứ không phải đoán mò flavor như trước.

  4. Talisman (Sinclair "Red Sheet"), Butler (Outis "Wuthering Heights, Chief Butler"),
     Priest (Gregor "The Priest of La Manchaland"), Sancho (Don Quixote "The Manager of
     La Manchaland") — ĐÃ TRA KỸ TỪNG id (trang wiki riêng + category Defense Skill của
     từng id) và có kết quả DỨT KHOÁT, không còn "chưa rõ" nữa:
       - Talisman/Sinclair: Defense Skill thật là Guard. Skill "Rupturing Talisman" (khớp
         TÊN THẬT 100% với Skill 3 "Rupturing Talisman" ngoài game) chỉ là 1 Lust Skill
         thường, KHÔNG mang Lucky/Unbreakable gì cả.
       - Butler/Outis: có mặt trong Category:Identities_with_Evade_Skills (Defense Skill
         thật là EVADE, không phải Counter) — và KHÔNG có mặt trong Category:Identities_
         with_Unbreakable_Coin.
       - Priest/Gregor: Defense Skill thật tên "Faded Patience" — 1 Guard Skill. KHÔNG có
         mặt trong cả Category Unbreakable Coin lẫn Category Counter Skills.
       - Sancho/Don Quixote: Defense Skill thật tên "Laughters Will Subside" (khớp TÊN
         THẬT 100% với Defense Skill của bot) là 1 Guard Skill thường. ⚠️ NHƯNG Sancho
         KHÁC 3 id còn lại (Talisman/Butler/Priest) — Sancho THỰC SỰ CÓ MẶT trong
         Category:Identities_with_Unbreakable_Coin (wiki ghi "This Identity is the first
         to use Unbreakable Coin"), chỉ là Unbreakable Coin thật nằm ở Skill 3-1 nâng cấp
         "Ascendant Sancho Hardblood Arts - La Sangre" mà bot KHÔNG có trong skill_list
         (chỉ có 3 Skill gốc). Xem chi tiết đầy đủ ở comment ngay tại entry "sancho" bên
         dưới — đã đính chính bản trước ghi nhầm "không có mặt trong Category".
     Kết luận: Talisman/Butler/Priest KHÔNG có Unbreakable Coin lẫn Counter Skill thật
     trong game gốc -> đã XOÁ các gán "counter"/"unbreakable"/"lucky" cũ (chỉ là đoán
     flavor không có căn cứ), để Normal Coin. Riêng Sancho để Normal Coin vì LÝ DO KHÁC
     (Unbreakable Coin thật nằm trên 1 Skill bot chưa mô phỏng), không phải vì "không có
     Unbreakable Coin nào cả" như 3 id kia.

Follow-Up Coin CHỈ gán cho đúng 2 Skill đã có sẵn bằng chứng cơ học thật trong
data/status_kit.py (follow_up_consumer): "It Shall be Done." (Heishou Pack Adept) và
"Zelkova Workshop" (Angelica) — không suy đoán thêm Follow-Up cho Skill nào khác.

Skill nào KHÔNG xuất hiện trong dict của 1 id -> mặc định Normal Coin (Skill.coin_type
= "normal" ngay từ __init__), không cần khai báo thừa.
"""

COIN_KIT: dict[str, dict] = {

    # -----------------------------------------------------------
    # ✅ Solemn Lament Yi Sang có mặt trong Category:Identities_with_Unbreakable_Coin
    # (limbuscompany.wiki.gg) — xác nhận id này CÓ Unbreakable Coin thật trong game.
    # -----------------------------------------------------------
    "solemn lament": {
        "confidence": "verified (category-match, xem điểm 3 docstring đầu file)",
        "skills": {
            # 6 Dice/75 DMG/5 CD — ult nặng nhất kit. Quy ước 1-Coin-cuối (xem docstring đầu file).
            "Goodbye Now, A Sorrow In You": ["normal", "normal", "normal", "normal", "normal", "unbreakable"],
        },
    },

    # -----------------------------------------------------------
    # ✅ LCE E.G.O::Ardor Blossom Star Faust có mặt trong Category:Identities_with_
    # Unbreakable_Coin — xác nhận có Unbreakable Coin thật.
    # -----------------------------------------------------------
    "ardor blossom": {
        "confidence": "verified (category-match, xem điểm 3 docstring đầu file)",
        "skills": {
            "Drawn by Flame": ["unbreakable"],  # 1 Dice/24-50 DMG/10 CD — CD cực dài, đòn quyết định.
        },
    },

    # -----------------------------------------------------------
    # ✅ Heishou Pack - Mao Branch Adept Faust có mặt trong Category:Identities_with_
    # Unbreakable_Coin. Đổi "Traceless to Sight and Sound Alike." từ "counter" (đoán
    # flavor cũ, KHÔNG có căn cứ — wiki không ghi nhận Counter Skill nào ở id này) sang
    # "unbreakable" (Skill 3, CD dài nhất, nặng nhất — khớp category thật).
    # -----------------------------------------------------------
    "heishou pack mao branch adept - faust": {
        "confidence": "verified (category-match, xem điểm 3 docstring đầu file)",
        "skills": {
            "It Shall be Done.": ["follow_up"],  # 1 Dice. ✅ khớp follow_up_consumer trong status_kit.py.
            # 4 Dice/50 DMG/4 CD, Skill 3 CD dài nhất -> khớp category Unbreakable. Quy ước 1-Coin-cuối.
            "Traceless to Sight and Sound Alike.": ["normal", "normal", "normal", "unbreakable"],
        },
    },

    # -----------------------------------------------------------
    # ✅ ĐÃ SỬA theo wiki thật: Red Sheet Sinclair (Defense Skill = Guard) không có
    # Lucky/Unbreakable/Counter nào — "Rupturing Talisman" ngoài game chỉ là 1 Skill
    # Lust thường. Xoá gán "lucky" cũ (đoán flavor không căn cứ), để Normal Coin.
    # -----------------------------------------------------------
    "talisman": {
        "confidence": "verified (Defense Skill thật = Guard, không Unbreakable/Counter — xem điểm 4 docstring đầu file)",
        "skills": {},
    },

    # -----------------------------------------------------------
    # ✅ ĐÃ SỬA theo wiki thật: Wuthering Heights Chief Butler Outis nằm trong Category:
    # Identities_with_Evade_Skills (Defense Skill thật = EVADE, không phải Counter) và
    # KHÔNG có mặt trong Category:Identities_with_Unbreakable_Coin. Xoá cả 2 gán cũ
    # (Counter trên "Knocking", Unbreakable trên "As Mistress Commands"), để Normal Coin.
    # -----------------------------------------------------------
    "butler": {
        "confidence": "verified (Defense Skill thật = Evade, không Unbreakable/Counter — xem điểm 4 docstring đầu file)",
        "skills": {},
    },

    # -----------------------------------------------------------
    # ✅ N Corp. E.G.O::Contempt, Awe Ryōshū có mặt trong Category:Identities_with_
    # Unbreakable_Coin — xác nhận có Unbreakable Coin thật.
    # -----------------------------------------------------------
    "contempt awe": {
        "confidence": "verified (category-match, xem điểm 3 docstring đầu file)",
        "skills": {
            # 5 Dice/59 DMG/7 CD. Quy ước 1-Coin-cuối (xem docstring đầu file).
            "Cascading Gaze of Awe Underneath Contempt": ["normal", "normal", "normal", "normal", "unbreakable"],
        },
    },

    # -----------------------------------------------------------
    # ✅ ĐÃ SỬA theo wiki thật: "The Priest of La Manchaland" Gregor có Defense Skill
    # thật tên "Faded Patience" (1 Guard Skill) — KHÔNG có mặt trong Category Unbreakable
    # Coin lẫn Category Counter Skills. Xoá cả 2 gán cũ, để Normal Coin.
    # -----------------------------------------------------------
    "priest": {
        "confidence": "verified (Defense Skill thật = Guard 'Faded Patience', không Unbreakable/Counter — xem điểm 4)",
        "skills": {},
    },

    # -----------------------------------------------------------
    # ⚠️ ĐÍNH CHÍNH (bản trước ghi SAI, đã tự tra lại trực tiếp Category:Identities_
    # with_Unbreakable_Coin + trang chính "The Manager of La Manchaland Don Quixote"):
    # Sancho CÓ MẶT trong category đó — wiki ghi thẳng "This Identity is the first to
    # use Unbreakable Coin." Bản trước kết luận ngược (KHÔNG có) là sai.
    #
    # Unbreakable Coin thật nằm ở Skill 3-1 "Ascendant Sancho Hardblood Arts - La
    # Sangre" (bản NÂNG CẤP của Skill 3 gốc "I Shall Impale", mở khoá qua tích đủ
    # Hardblood) — bot HIỆN KHÔNG có biến thể nâng cấp này trong skill_list (chỉ có 3
    # Skill gốc). Defense Skill thật "Laughters Will Subside" vẫn đúng là Guard thường,
    # không liên quan Unbreakable.
    #
    # Kết luận: để Normal Coin cho 3 Skill hiện có VẪN hợp lý (vì Unbreakable Coin thật
    # nằm trên 1 Skill bot chưa mô phỏng), nhưng LÝ DO trước đây ("không có mặt trong
    # Category Unbreakable Coin") là SAI — sửa lại comment cho đúng sự thật, không đổi
    # gán skill (vẫn {} vì Skill mang Unbreakable thật sự không tồn tại trong bot).
    # -----------------------------------------------------------
    "sancho": {
        "confidence": "verified — Sancho CÓ Unbreakable Coin thật (Category xác nhận), nhưng nằm ở Skill 3-1 nâng cấp bot chưa có; 3 Skill hiện có (kể cả Defense Skill 'Laughters Will Subside' = Guard) đều Normal Coin đúng",
        "skills": {},
    },

    # -----------------------------------------------------------
    # ✅ ĐÍNH CHÍNH LẦN 2: "The Black Silence" KHÔNG hề tự chế — đây CHÍNH XÁC là Roland
    # (Black Silence), Library of Ruina, có hẳn trang riêng trên libraryofruina.wiki.gg
    # (mục Reception boss "The Black Silence") ghi rõ dice của TỪNG Combat Page thật.
    # Đã tra lại và PHẢI SỬA 4 gán cũ (toàn bộ đều là đoán flavor sai, không khớp cơ chế
    # thật):
    #   - Wheels Industry: wiki ghi rõ "(4 cost) 14~24 ... On Clash Win: Destroy
    #     opponent's next die ... 5~8" — ĐÂY LÀ 1 PAGE CÓ DICE THẬT, THAM GIA CLASH BÌNH
    #     THƯỜNG (thắng Clash thì phá xúc xắc kế tiếp của địch), HOÀN TOÀN KHÔNG PHẢI
    #     "0 Dice, trúng chắc chắn không cần roll/Unclashable" như dữ liệu card gốc bạn
    #     đưa ghi nhầm — xoá gán "aoe" sai, về Normal.
    #   - Furioso: wiki ghi "chỉ dùng được sau khi đã dùng hết 9 Combat Page khác, On
    #     Hit: gây 5 Chảy Máu" — đúng tinh thần "đòn kết liễu" nhưng KHÔNG có bằng chứng
    #     nào về Unclashable/AOE trong mô tả thật — xoá gán "aoe" sai, về Normal.
    #   - Durandal: wiki ghi "(2 cost) 5~9, On Hit: Gain 1 Strength" — chỉ là 1 page tấn
    #     công thường kèm buff Sức Mạnh cho lượt sau, KHÔNG có cơ chế nào liên quan tới
    #     "coin không vỡ khi thua Clash" (Unbreakable) — gán cũ chỉ dựa theo TÊN gợi
    #     "kiếm bất khả phá", không có căn cứ cơ chế thật — xoá, về Normal.
    #   - Old Boys Workshop: wiki ghi "(1 cost) 5~9/4~8, On Use: hồi 3 Light + rút 1
    #     page, On Hit: hồi 5 Stagger Resist" — không có gì liên quan Lucky (x5 sát
    #     thương ngẫu nhiên) — gán cũ chỉ đoán flavor theo dải DMG rộng của card gốc,
    #     không có căn cứ — xoá, về Normal.
    # Kết luận: theo ĐÚNG dice/hiệu ứng thật trên wiki, không Skill nào trong bộ 9 Skill
    # thường của Black Silence khớp rõ ràng với 1 trong 6 Coin Type của board Trello (bản
    # thân Library of Ruina dùng hệ "Dice" khác cơ chế "Coin" của Limbus Company, nên khó
    # ánh xạ 1-1) — để TOÀN BỘ về Normal Coin thay vì tiếp tục đoán flavor sai.
    # -----------------------------------------------------------
    "the black silence": {
        "confidence": "verified (dice/hiệu ứng thật từ libraryofruina.wiki.gg — không khớp Coin Type nào, để Normal)",
        "skills": {},
    },

    # -----------------------------------------------------------
    # ✅ ĐÃ SỬA: "the index nursefather - rien" dựa trên Identity THẬT "The House of
    # Spiders: The Index Nursefather Yi Sang" (chỉ đổi tên nhân vật/lore, không phải tự
    # chế như đánh giá sai trước đó). Wiki xác nhận Skill "Furioso-Replica" (khớp TÊN
    # THẬT 100% với Skill trong bot) có cơ chế thật gắn liền với "remaining Unbreakable
    # Coins" của chính Skill đó (Attack End: Gain Procuration [Hermes] = số Unbreakable
    # Coin còn lại của Skill này/2) -> đây là Unbreakable Coin THẬT, không phải AOE như
    # gán sai trước. "Furioso [Crescendo]"/"Furioso [Lacrimosa-Crescendo]" là 2 bản
    # Phase 2 do BOT TỰ ĐẶT (không có tên thật trên wiki) -> suy ra Unbreakable theo
    # cùng dòng Furioso-Replica cho nhất quán, nhưng đánh dấu draft riêng phần này.
    # "With Tempered Secret, Cut the Form" — KHÔNG tìm thấy bằng chứng Counter Skill nào
    # cho Index Yi Sang trên wiki (đoán "counter" cũ không có căn cứ) -> xoá, về Normal.
    # Toàn bộ kit thật của id này còn có 1 cơ chế passive phức tạp hơn nữa ("mỗi Base
    # Attack Skill tự chuyển đồng xu cuối thành Unbreakable" tuỳ Unlock Stage) mà hệ
    # coin_type cố định-theo-skill của bot KHÔNG mô phỏng được (đây là hiệu ứng động
    # theo stack, không phải nhãn cố định) — không cố gán thêm để tránh sai lệch.
    # -----------------------------------------------------------
    "the index nursefather - rien": {
        "confidence": "verified cho 'Furioso-Replica' (khớp tên thật + cơ chế Unbreakable Coin thật) — phần còn lại draft/normal",
        "skills": {
            # Cả 3 Skill đều 5 Dice. Quy ước 1-Coin-cuối (xem docstring đầu file) — passive
            # thật "Gain Procuration = số Unbreakable Coin còn lại / 2" là hiệu ứng ĐỘNG theo
            # stack mà bot không mô phỏng (xem docstring gốc dưới đây), số Coin Unbreakable cụ
            # thể ở đây chỉ là xấp xỉ 1-Coin cho nhất quán với các Skill Unbreakable khác.
            "Furioso-Replica": ["normal", "normal", "normal", "normal", "unbreakable"],
            "Furioso [Crescendo]": ["normal", "normal", "normal", "normal", "unbreakable"],  # Phase 2 tự đặt tên, suy theo cùng dòng Furioso-Replica.
            "Furioso [Lacrimosa-Crescendo]": ["normal", "normal", "normal", "normal", "unbreakable"],  # Phase 2 tự đặt tên, suy theo cùng dòng Furioso-Replica.
        },
    },

    # -----------------------------------------------------------
    # ✅ ĐÃ SỬA: "shi faust" dựa trên Identity THẬT "Shi Assoc. East Section 3 Faust".
    # Defense Skill thật là Guard ("Unfold Bowblade"), KHÔNG phải Counter. Cơ chế thật
    # (Ready to Loose -> tự chuyển 1 Base Attack Skill thành "Bow's Glimmer" lúc Combat
    # Start) không khớp Lucky/Counter/Unbreakable/AOE nào trong 6 loại của board Trello —
    # xoá 2 gán cũ (Positioning Maneuver: counter, Glimmering Bow/Bow's Glimmer: lucky),
    # để Normal Coin đúng như game gốc.
    # -----------------------------------------------------------
    "shi faust": {
        "confidence": "verified (Defense Skill thật = Guard, cơ chế thật không khớp Coin Type nào — xem điểm 4 docstring đầu file)",
        "skills": {},
    },

    # -----------------------------------------------------------
    # ✅ ĐÍNH CHÍNH LẦN 2: "Angelica" CŨNG KHÔNG tự chế — cô là nhân vật thật, Black
    # Silence ĐẦU TIÊN (trước cả Roland), có mặt CHUNG trang wiki Reception "The Black
    # Silence" (2 nhân vật cùng xuất hiện trong 1 trận cuối game) — nên toàn bộ Skill
    # "Workshop" chung tên với Roland (Zelkova/Allas/Atelier Logic/Wheels Industry) LÀ DO
    # CẢ HAI DÙNG CHUNG 1 BỘ VŨ KHÍ "Workshop" thật trong game, không phải trùng tên
    # ngẫu nhiên. Đã tra lại và SỬA 3 gán cũ:
    #   - Vigilant Stand: wiki ghi "(0 cost) 6~9 On Clash Win: Gain 1 Strength" — chỉ là
    #     buff Sức Mạnh khi thắng Clash, KHÔNG PHẢI dice Counter thật — gán "counter" cũ
    #     chỉ đoán theo TÊN ("đứng vững cảnh giác"), sai cơ chế — xoá, về Normal.
    #   - Wheels Industry: cùng lý do đã sửa ở "the black silence" — page thật có dice
    #     14~24/5~8 và tham gia Clash bình thường, không phải AOE/Unclashable — xoá.
    #   - Allas Workshop: wiki ghi "(2 cost) Start of Clash: giảm Power toàn bộ xúc xắc
    #     mục tiêu -2, ...5~9/5~8" — đây là debuff Power đối thủ, KHÔNG liên quan gì tới
    #     "vẫn thi triển dù thua Clash" (Unbreakable) — gán cũ suy diễn không có căn cứ —
    #     xoá, về Normal.
    # ✅ PHÁT HIỆN MỚI đáng chú ý: "Ashen Bond" (Skill Angelica dùng đầu MỖI Scene trong
    # trận thật) được xác nhận qua 2 nguồn (wiki + bài phân tích cơ chế Reverberation
    # Ensemble) là 1 page CHỈ TOÀN Dice Counter thật ("both pages with only counter
    # dice") — đây là bằng chứng CƠ CHẾ THẬT rõ ràng nhất tìm được cho tới giờ, khớp
    # THẲNG với định nghĩa Counter Coin của board Trello (dùng đúng lúc bị nhắm để huỷ +
    # phản đòn) — gán "counter" cho Ashen Bond, thay thế cho Vigilant Stand.
    # Follow-Up trên Zelkova Workshop giữ nguyên, đã CHỐT ở status_kit.py.
    # -----------------------------------------------------------
    "angelica": {
        "confidence": "verified (dice/hiệu ứng thật từ libraryofruina.wiki.gg — Ashen Bond = pure Counter dice; phần còn lại không khớp Coin Type nào)",
        "skills": {
            # 5 Dice. Quy ước 1-Coin-cuối (xem docstring đầu file). ✅ khớp follow_up_consumer trong status_kit.py.
            "Zelkova Workshop": ["normal", "normal", "normal", "normal", "follow_up"],
            # 2 Dice — KHÔNG theo quy ước 1-Coin-cuối: wiki + phân tích cơ chế xác nhận page
            # này CHỈ TOÀN dice Counter thật ("both pages with only counter dice"), nên CẢ 2
            # Coin đều Counter, không phải chỉ 1.
            "Ashen Bond": ["counter", "counter"],
        },
    },

    # -----------------------------------------------------------
    # ✅ MỚI THÊM: "ryoshu blade" (Blade of the House of Spiders Ryōshū) trước đây
    # KHÔNG có entry nào trong COIN_KIT — bị bỏ sót hoàn toàn. Prydwen review ghi rõ
    # "Rend Space" (Skill 5 Dice-danger nhất trước Skill cuối, 1 Dice/74-101 DMG/5 CD)
    # là "a single coiner that does AoE damage" -> đây là AOE THẬT có căn cứ nguồn
    # (không phải suy diễn flavor như đa số case AOE khác trong file này), gán "aoe"
    # cho đúng Coin duy nhất của Skill này để wiring AOE (core/dungeon_battle.py pre-pass,
    # xem docstring đầu file) có tác dụng thật trong Dungeon — trước bản sửa này, "Rend
    # Space" chỉ đánh trúng đúng 1 Quái đang nhắm dù mô tả gốc là splash toàn bộ.
    #
    # 3 Skill Unclashable thật khác của id này ("Slay the Heavens" — đã bị bot lược bỏ
    # hẳn, xem comment ở data/identities.py; "Inevitable Termination"; "Rend Space -
    # String Connection") KHÔNG được gán "aoe" ở đây dù cùng mang thuộc tính
    # Unclashable — vì hệ Coin Type 6-loại của bot gộp chung Unclashable+AOE làm 1 nhãn
    # duy nhất ("aoe"), trong khi 2 Skill còn lại đó KHÔNG splash nhiều mục tiêu như
    # "Rend Space" (chỉ đơn thuần né Clash) -> gán "aoe" cho chúng sẽ TỰ Ý cho chúng
    # splash sai, không có căn cứ. Đây là giới hạn kiến trúc đã biết, không sửa được ở
    # cấp coin_kit — chỉ "Rend Space" mới có bằng chứng AOE thật để gán.
    # -----------------------------------------------------------
    "ryoshu blade": {
        "confidence": "verified cho 'Rend Space' (Prydwen: 'a single coiner that does AoE damage') — 3 Skill Unclashable còn lại KHÔNG gán aoe, xem ghi chú trên",
        "skills": {
            # 1 Dice — Coin duy nhất của Skill này là "aoe" luôn (không có quy ước
            # 1-Coin-cuối vì chỉ có đúng 1 Coin).
            "Rend Space": ["aoe"],
            # ⚠️ MỚI (bản vá "7 Skill đầy đủ") — "Rend Space - Echoshear" là biến thể
            # nâng cấp CÙNG SLOT với "Rend Space" (cần String Severance, xem
            # data/identities.py) -> giữ ĐÚNG quy ước AOE ở Coin cuối cùng (1-Coin-cuối)
            # như "Rend Space" gốc, KHÔNG gán "aoe" cho Coin đầu (chưa có căn cứ Coin
            # đầu cũng splash). "Tripleslash - Echoshear"/"Slay the Heavens - Tiansha"
            # KHÔNG có entry ở đây -> mọi Coin của chúng mặc định Normal (an toàn,
            # không tự ý gán AOE/Unclashable mà chưa có căn cứ, giống lý do dev trước
            # đã cố ý KHÔNG gán "aoe" cho "Inevitable Termination"/"Rend Space - String
            # Connection" dù cùng Unclashable).
            "Rend Space - Echoshear": ["normal", "aoe"],
        },
    },

    # -----------------------------------------------------------
    # ✅ Rodion (HoS Thumb Nursefather) — "Disposal" là 5 Coin Unbreakable thật (icon Coin -
    # Unbreakable trên wiki.gg). "Sezionatura di Cervo" khi đang Overheat đổi MỌI Coin thành
    # Unbreakable (động, xử lý ở core/rodion.py::cervo_overheat_bonus(), không khai tĩnh ở đây).
    # "Sezionatura di Coniglio" Unclashable: KHÔNG gán "aoe" (cùng giới hạn kiến trúc đã ghi
    # ở entry "ryoshu blade" ngay trên).
    # -----------------------------------------------------------
    "the thumb nursefather - rodion": {
        "confidence": "verified (icon Unbreakable Coin trên thẻ Disposal, limbuscompany.wiki.gg)",
        "skills": {
            "Disposal": ["unbreakable", "unbreakable", "unbreakable", "unbreakable", "unbreakable"],
        },
    },
}


def get_coin_kit(id_key: str) -> dict:
    """Trả về dict kit Coin Type của 1 id_key, hoặc {} nếu chưa khai báo (mọi Skill của
    id đó coi như Normal Coin cả — không lỗi, không cần entry rỗng thừa trong COIN_KIT)."""
    return COIN_KIT.get(id_key, {})


def get_coin_types(id_key: str, skill_name: str) -> list[str]:
    """coin_types (list, 1 phần tử/Dice) của ĐÚNG 1 Skill (theo tên) thuộc 1 id_key —
    [] nếu id/Skill đó chưa được khai báo trong COIN_KIT (apply_coin_kit() bên dưới tự
    bỏ qua list rỗng, Skill giữ nguyên coin_types mặc định [normal]*dice từ __init__)."""
    return get_coin_kit(id_key).get("skills", {}).get(skill_name, [])


def apply_coin_kit(identity_db: dict) -> None:
    """Gán coin_types (list, per-Dice) thật lên TỪNG Skill trong IDENTITY_DB (mọi
    skill_list: bản Cận Chiến, ranged_skill_list, phase2_skill_list,
    phase2_sub2_skill_list) theo đúng COIN_KIT — gọi 1 LẦN DUY NHẤT ngay sau khi
    IDENTITY_DB được build xong (cuối data/identities.py). Đây là bước GÁN DỮ LIỆU
    thuần, KHÔNG tự đổi hành vi chiến đấu gì — core/battle.py & core/dungeon_battle.py
    phải tự đọc skill.coin_types ở đúng chỗ thì Coin Type mới thực sự có tác dụng trong
    trận. An toàn khi gọi lặp lại nhiều lần (idempotent), và bỏ qua êm những
    id_key/skill_name không khớp (không crash nếu COIN_KIT lỡ có tên gõ sai).

    Dùng normalize_coin_types() (core/coin_types.py) để tự đệm/cắt list đúng bằng
    skill.dice — an toàn kể cả khi COIN_KIT lỡ khai báo sai độ dài (VD sửa dice của
    Skill trong identities.py mà quên sửa coin_types tương ứng ở đây)."""
    from core.coin_types import normalize_coin_types  # import trễ, tránh vòng nếu core.coin_types sau này đổi.

    for id_key, identity in identity_db.items():
        kit = get_coin_kit(id_key).get("skills", {})
        if not kit:
            continue
        for skill_list_name in (
            "skill_list", "ranged_skill_list",
            "phase2_skill_list", "phase2_sub2_skill_list",
        ):
            skill_list = getattr(identity, skill_list_name, None) or []
            for skill in skill_list:
                if skill.name in kit:
                    skill.coin_types = normalize_coin_types(kit[skill.name], dice=skill.dice)