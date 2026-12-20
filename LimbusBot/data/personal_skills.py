"""data/personal_skills.py

Database "Kỹ Năng Cá Nhân" (Personal Skills) — trích từ toàn bộ nội dung chính truyện
người dùng cung cấp (transcript hội thoại với Gemini rà soát các Arc). Đây là KHUNG
DỮ LIỆU cho cogs/personal_skills.py (/kynang, /kynang_list, /kynang_give, /kynang_take)
— dự trù liên kết Hồn Thư (core/soul_book.py, lệnh /hon_thu) trong tương lai.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/sinners.py, data/identity_tiers.py.

===================================================================
FIELD "tier" — 8 BẬC, GHI TƯỜNG MINH (KHÔNG còn đoán qua từ khoá):
===================================================================
Trước bản cập nhật này, core/personal_skill_duel.py::infer_skill_tier() tự ĐOÁN bậc
của 1 Skill bằng cách quét cụm từ ("vương cấp", "cấp vương"...) trong "name"/
"activation"/"effect" — cách này đã sai NHIỀU LẦN (4 skill lọt tier do thứ tự từ khoá
ngược "cấp <bậc>" bị bỏ sót ở bản đầu; sau đó phát hiện thêm ÍT NHẤT 2 case khớp NHẦM
1 cụm không liên quan tới tier của chính nó — VD "spirit_magic_seal" chứa chữ "Tinh
Linh thượng cấp" mô tả THỨ NÓ CHẶN chứ không phải sức mạnh bản thân nó).

Từ bản này, MỌI entry trong PERSONAL_SKILLS đều có field "tier" ghi THẲNG, soát thủ
công theo quy mô/uy lực thật của "activation"+"effect" (không chỉ dò từ khoá) — 8 bậc,
THẤP -> CAO: "so_cap" -> "trung_cap" -> "sieu_cap" -> "cao_cap" (Thượng/Cao Cấp) ->
"vuong_cap" -> "thanh_cap" -> "ban_than_cap" -> "than_cap". Xem
core/personal_skill_duel.py::TIER_CONFIG để biết mana_cost/power/exp của từng bậc.

Vài quyết định đáng chú ý (không suy được thuần từ chữ trong "name"):
    - "divine_armor", "sun_magic_regeneration", "spirit_magic_seal" — không hề ghi chữ
      "Thần Cấp" nào trong tên, nhưng bản chất mượn NGUYÊN Thần Tính/phép của 1 vị Thần
      thật (Nữ Thần Noah / Hải Thần) -> xếp "ban_than_cap" (Bán Thần Cấp), không phải
      Thánh Cấp dù đây là bậc cao nhất KHÔNG viện tới sức mạnh Thần thật.
    - "spirit_arm" ([Cánh Tay Tinh Linh], hệ "spirit", roleplay thuần không mana thật)
      -> "ban_than_cap" — coi là 1 ma pháp Bán Thần Cấp độc lập. CHỈ áp dụng cho ĐÚNG
      skill gốc này; 7 Skill Thuỷ dùng nó làm cơ chế kích hoạt ("azure_sky_dragon_
      spirit_arm", "frost_house_spirit_arm" = "vuong_cap"; "ice_barrier_undine_spirit_
      arm", "water_jet_cutter_undine", "mist_form_undine", "comet_rain_undine",
      "flowing_water_step_undine" = "thanh_cap") GIỮ NGUYÊN bậc như tên đã ghi — hệ
      Thuỷ có mana_cost/dmg THẬT qua core/personal_skill_duel.py::cast_skill(), không
      tự ý đổi để tránh lệch cân bằng.
    - "space_teleport_makoto" ([Di Chuyển Không Gian], dịch chuyển "qua đại dương/lục
      địa", phối hợp kỹ thuật do Nữ Thần Ira truyền dạy) — không ghi chữ tier nào, xếp
      "than_cap" (Thần Cấp) theo yêu cầu.
    - 5 Skill mặc định Thần Cấp/Bán Thần Cấp (đã tự ghi rõ trong "name", không cần suy
      luận gì thêm): "divine_space_time_magic", "divine_teleport",
      "cocytus_world_hell_ira", "time_freeze_ira" (than_cap) và
      "sleeping_blizzard_undine" (ban_than_cap).

Thêm Skill MỚI sau này: LUÔN ghi field "tier" tường minh (1 trong 8 key ở trên) ngay
lúc thêm — core/personal_skill_duel.py::get_skill_tier() sẽ raise KeyError rõ ràng nếu
lỡ quên, thay vì âm thầm suy nhầm qua từ khoá như cơ chế cũ.

===================================================================
8 NHÓM PHÂN LOẠI (category) — theo ĐÚNG yêu cầu phân biệt của người dùng:
===================================================================
    title          👑 Danh Hiệu / Chức Nghiệp — không phải 1 "chiêu" cụ thể, mà là
                      một thân phận/nghề nghiệp cấp cho hàng loạt năng lực đi kèm
                      (VD "Đại Ma Đạo", "Quang Dũng Giả", "Thánh Hiệp Sĩ").
    physical       💪 Sức Mạnh Thuần Túy / Thể Thuật — không có yếu tố ma pháp/kiếm,
                      thuần phản xạ/thể chất (VD Phi Thân, Lựu Công Kích, Thiện Xạ).
    swordsmanship  ⚔️ Kiếm Thuật thuần — dùng kiếm nhưng KHÔNG pha ma pháp nguyên tố
                      (VD Ma Kiếm Kỹ của Jean — kỹ thuật, không gắn nguyên tố cụ thể).
    magic          🔮 Ma Pháp — thuần phép thuật, không cận chiến/kiếm đi kèm.
    hybrid         🌀 Mix Ma Pháp + Thể Thuật/Kiếm — vũ khí được ma pháp hoá hoặc dùng
                      cận chiến kết hợp nguyên tố (VD Thuỷ Long Trảo, Băng Kiếm).
    innate         ✨ Kỹ Năng Cố Hữu — KHÔNG thuộc thế giới fantasy (hệ thống game,
                      "cheat" chuyển sinh: RPG Player, Số Mạng Còn Lại, Minh Mẫn...).
    support        🧰 Kỹ Năng Thường / Bổ Trợ — không tấn công, không hẳn "ma pháp"
                      (Ẩn Mật, Né Tránh, Mana Thị, Đồng Bộ Hoá...).
    divine         🕊️ Ma Pháp Của Thần — do/thuộc về các vị Nữ Thần/Thần Cấp ban tặng
                      hoặc chỉ Thần mới thi triển được (Thần Giáp, Phục Sinh...).

16 NGUYÊN TỐ (field "elements": list[str]) — CHỈ áp dụng cho magic/hybrid/divine, []
(rỗng) cho các nhóm khác: water, fire, wood, earth, wind, lightning, light, holy, dark,
moon, sun, fate, space, spirit, sacrifice, transformation.

    ⚠️ TỪ BẢN CẬP NHẬT NÀY: "elements" là 1 LIST (trước đây field "element" chỉ là 1
    chuỗi đơn hoặc None) — CHO PHÉP 1 skill thuộc THẬT SỰ nhiều hệ cùng lúc, nếu cả
    effect LẪN cách kích hoạt của nó thực sự gắn liền với >1 nguyên tố (KHÔNG phải chỉ
    "nhắc tên" 1 hệ khác trong mô tả cho màu mè). Toàn bộ entry hiện có đã được chuyển
    tự động: "element": None -> "elements": [], "element": "x" -> "elements": ["x"] —
    KHÔNG entry nào bị đổi Ý NGHĨA, chỉ đổi KIỂU DỮ LIỆU.

    ⚠️ QUY TẮC GỘP (giữ nguyên như trước, VẪN áp dụng — đây là gộp 2 khái niệm THÀNH 1
    hệ, KHÁC với "elements" nhiều phần tử ở trên là 1 skill thuộc NHIỀU hệ riêng biệt
    cùng lúc — 2 cơ chế khác nhau, xem ví dụ Thánh Quang bên dưới để phân biệt rõ):
        - "ice" (Băng) và "water" (Thuỷ) là CÙNG 1 hệ, vì về bản chất là CÙNG 1 chất
          (H2O, Băng chỉ là Thuỷ đóng băng) — KHÔNG tách riêng element "ice", mọi skill
          Băng dùng CHUNG "elements": ["water"].
        - "charm" (Quyến Rũ) và "curse" (Nguyền Rủa) đều thuộc "moon" (Nguyệt Ma
          Pháp) — cùng lý do, CHUNG CHẤT/CHUNG NGUỒN GỐC, không phải 2 hệ riêng —
          "elements": ["moon"].
        - "light" (Quang) và "holy" (Thánh) là 2 hệ HOÀN TOÀN KHÁC NHAU về BẢN CHẤT
          (không cùng 1 chất/nguồn như 2 case trên) — "light" là 1 hệ nguyên tố thuần
          (ngang hàng Thuỷ/Hoả/Phong/Thổ, VD Sakurai Ryousuke "Quang Dũng Giả"); "holy"
          là 1 khái niệm/CẤP phép thuật thiêng liêng riêng biệt (VD Thánh Nữ Anna,
          thường gắn Thần Tính). KHÔNG GỘP thành 1 hệ chung — nhưng nếu 1 skill CỤ THỂ
          nào đó thật sự vận dụng CẢ HAI (effect/kích hoạt cần cả ánh sáng nguyên tố
          LẪN sức mạnh thiêng liêng, VD 1 chiêu "Thánh Quang Trảm" giả định) thì ghi
          "elements": ["holy", "light"] — đây chính là multi-hệ THẬT, khác hẳn việc gộp.

    ✅ TIÊU CHÍ multi-hệ (tránh lạm dụng — hầu hết skill vẫn nên chỉ 1 phần tử): CHỈ
    liệt kê >1 element khi cả "activation" LẪN "effect" đều thật sự cần tới TỪNG hệ đó
    để giải thích được cơ chế (VD skill Hoả/Phong ở UNNAMED_ABILITIES — "Lốc xoáy lửa
    phối hợp Hoả/Phong Tinh Linh Ngữ" — dùng CẢ 2 Tinh Linh để tạo hiệu ứng, hợp lệ để
    ghi "elements": ["fire", "wind"] nếu muốn nâng cấp thành multi-hệ thật thay vì chỉ
    nhắc "Phong" trong mô tả như hiện tại). Nếu 1 hệ chỉ xuất hiện thoáng qua trong lời
    văn nhưng effect/damage/mechanic thật KHÔNG phụ thuộc vào nó — GIỮ 1 phần tử, không
    thêm hệ phụ chỉ để "cho đủ ý".

    Element mới thêm sau này SỬA VÀO ELEMENT_DISPLAY_NAMES bên dưới, và tuân đúng quy
    tắc gộp/multi-hệ ở trên.

⚠️ GHI CHÚ QUAN TRỌNG: Một số năng lực xuất hiện trong nguồn KHÔNG có tên riêng đặt
trong ngoặc vuông (bá khí phản đòn của Olga, hơi lửa của Zagan, chấn động dậm chân của
Goliath, cú chặn thiên thạch của Leviathan, cơn lốc lửa của Ma Vương Cain, 2 phép hỗ
trợ của Emily...) — CỐ Ý KHÔNG nhét chung vào PERSONAL_SKILLS (thay vì tự bịa 1 cái
tên trong ngoặc cho chúng), vì /kynang cần gõ ĐÚNG tên hiển thị để match qua
get_skill_by_name() — 1 cái tên bịa sẽ khiến người chơi tưởng nhầm đó là tên CHÍNH
THỨC trong nguồn. Xem UNNAMED_ABILITIES bên dưới PERSONAL_SKILLS — vẫn LƯU LẠI đầy đủ
(không mất dữ liệu), chỉ khác cấu trúc: không có "name" trong ngoặc để gõ lệnh, có
`description` mô tả thay thế, và CHƯA dùng được qua `/kynang` cho tới khi được đặt tên
thật (cập nhật sau, giống tinh thần "chưa có nguồn thì để trống" của data/sin_affinity.py).

⚠️ `image_url` CỐ Ý để rỗng "" cho TOÀN BỘ entry — điền link thật sau khi có ảnh minh
hoạ, cogs/personal_skills.py::_skill_embed() chỉ set_image() khi có giá trị.

⚠️ `effect` (dùng thật trong tương lai khi wire vào Hồn Thư/combat) VÀ `cach_kich_hoat`
CHƯA gắn logic gì — đây thuần là 2 dòng TEXT mô tả (activation, effect) hiện trong
embed /kynang, giống hệt cách data/artifacts.py từng chỉ là text trước khi có `effect`
dict thật. Cơ chế NHẬN Kỹ Năng (roll/quest/thăng cấp...) sẽ được thiết kế sau — hiện
CHỈ có /kynang_give, /kynang_take (Owner/Admin) để cấp/thu hồi tạm test.

⚠️ `combat: bool` (BẮT BUỘC cho MỌI entry, thêm ở bản cập nhật này) — suy ra TRỰC TIẾP
từ nội dung `effect` của từng Kỹ Năng, phân biệt 2 nhóm THEO ĐÚNG YÊU CẦU: Kỹ Năng
CHIẾN ĐẤU (gây sát thương/khống chế lên 1 đối phương cụ thể — VD "Băng Châm", "Hoả
Cầu", "Thuỷ Lưu") so với Kỹ Năng HỖ TRỢ/PHI CHIẾN ĐẤU (di chuyển, ẩn nấp, do thám, hồi
phục, buff đồng đội, dịch chuyển, biến hình... — VD "Thuỷ Diện Bộ Hành", "Sương Mù",
"Thuỷ Hồi Phục") — xem get_skill_by_name()/is_combat_skill() cuối file và
cogs/personal_skills.py::kynang() để biết 2 luồng cast KHÁC NHAU dựa vào field này:
    - combat=True  -> `/kynang` bắt buộc `target`, hiện đủ 3 embed (Kích Hoạt/Hiệu Ứng/
      Trúng Đích kèm "???" sát thương + Sinh Mệnh Tuần của target).
    - combat=False -> `target` optional (dùng khi Kỹ Năng hỗ trợ CẦN áp lên 1 người cụ
      thể, VD hồi phục/đồng bộ — bỏ trống thì tự hiểu là thi triển lên CHÍNH mình), chỉ
      2 embed (Kích Hoạt/Hiệu Ứng), KHÔNG có embed Trúng Đích/sát thương/HP.
Thêm Kỹ Năng MỚI sau này PHẢI gắn field `"combat"` — thiếu thì is_combat_skill() mặc
định True (an toàn) để không crash, nhưng NÊN gắn tường minh để đúng ý đồ thiết kế.
"""

# ---------------------------------------------------------------
# 8 nhóm phân loại — thứ tự hiển thị ở /kynang_list
# ---------------------------------------------------------------
CATEGORY_ORDER = [
    "title", "innate", "physical", "swordsmanship", "hybrid", "magic", "support", "divine",
]

CATEGORY_DISPLAY_NAMES: dict[str, str] = {
    "title": "👑 Chức Nghiệp",
    "physical": "💪 Sức Mạnh Thuần Túy",
    "swordsmanship": "⚔️ Kiếm Thuật",
    "hybrid": "🌀 Ma Pháp Kiếm Kỹ",
    "magic": "🔮 Ma Pháp",
    "innate": "✨ Kỹ Năng Cố Hữu",
    "support": "🧰 Kỹ Năng Thường",
    "divine": "🕊️ Thần Quyền",
}

ELEMENT_DISPLAY_NAMES: dict[str, str] = {
    "water": "💧 Thuỷ Ma Pháp",   # gộp CHUNG với Băng — xem docstring đầu file.
    "fire": "🔥 Hoả Ma Pháp",
    "wood": "🌳 Mộc Ma Pháp",
    "earth": "⛰️ Thổ Ma Pháp",
    "wind": "🌬️ Phong Ma Pháp",
    "lightning": "⚡ Lôi Ma Pháp",
    "light": "✨ Quang Ma Pháp",          # Quang Ma Pháp — hệ nguyên tố THUẦN, ngang hàng Thuỷ/
                                    # Hoả/Phong/Thổ (VD Sakurai Ryousuke "Quang Dũng
                                    # Giả"), TÁCH RIÊNG khỏi "holy" bên dưới.
    "holy": "🕊️ Thánh Ma Pháp",           # Thánh Cấp Ma Pháp — khái niệm HOÀN TOÀN KHÁC Quang
                                    # Ma Pháp (không phải hệ nguyên tố, mà là 1 CẤP/LOẠI
                                    # phép thuật thiêng liêng riêng, thường gắn Thần
                                    # Tính/Thánh Nữ) — xem docstring đầu file.
    "dark": "🌑 Ám Ma Pháp",
    "moon": "🌙 Nguyệt Ma Pháp",           # gộp CHUNG với Quyến Rũ + Nguyền Rủa — xem docstring.
    "sun": "☀️ Thái Dương Ma Pháp",
    "fate": "🔮 Vận Mệnh Ma Pháp",
    "space": "🌀 Không Gian Thuật",
    "spirit": "🧚 Tinh Linh Thuật",
    "sacrifice": "🩸 Thuật Hiến Tế",
    "transformation": "🔄 Thuật Biến Hình",
}

# ---------------------------------------------------------------
# 🌀 VÒNG TRÒN MA PHÁP — ảnh hiện ở EMBED ĐẦU TIÊN lúc /kynang "cast" 1 Kỹ Năng (trước
# khi hiện ảnh chính của phép) — 1 ảnh CHUNG cho MỌI skill cùng Nguyên Tố, KHÁC với
# `image_url` (ảnh RIÊNG của từng skill, hiện ở embed thứ 2). CỐ Ý để rỗng "" cho TOÀN
# BỘ entry, giống `image_url` — điền link thật sau khi có ảnh, get_circle_image() bên
# dưới tự rơi về DEFAULT_CIRCLE_IMAGE nếu rỗng/thiếu, /kynang KHÔNG bị chặn vì thiếu ảnh.
# ---------------------------------------------------------------
ELEMENT_CIRCLE_IMAGES: dict[str, str] = {
    "water": "https://cdn.discordapp.com/attachments/1517544848918450191/1544118152718454814/image_2026-09-01_055325891.png?ex=6a975797&is=6a960617&hm=c1c3ccf2ef39b99aec241191135628be0c456e0cdc97095c53e383c87fe01bae&",
    "fire": "https://media.discordapp.net/attachments/1517544848918450191/1544117802934472805/image_2026-09-01_055115962.png?ex=6a975744&is=6a9605c4&hm=9a4a42312a9b41470a5050311ce23570b11da346dcbf1683df5de0dbf3b128db&=&format=webp&quality=lossless",
    "wood": "https://media.discordapp.net/attachments/1517544848918450191/1544125830127550545/image_2026-09-01_062313318.png?ex=6a975ebe&is=6a960d3e&hm=43aca807b637faa041f420c2af43c5d848272afebc719bfe874b2c2a79654846&=&format=webp&quality=lossless",
    "earth": "https://cdn.discordapp.com/attachments/1517544848918450191/1544131857514496000/ChatGPT_Image_Sep_1_2026_06_48_14_AM.png?ex=6a97645b&is=6a9612db&hm=2a8a953de63b47bf80775f88e406784c6f5675779e1c0982d578bd3492f88c2d&",
    "wind": "https://cdn.discordapp.com/attachments/1517544848918450191/1544121547676065862/image_2026-09-01_060714289-removebg-preview.png?ex=6a975ac1&is=6a960941&hm=614dc037768bd9d07fc261b4089618090e264d26f5796e2bc93f74297b54984b&",
    "lightning": "https://cdn.discordapp.com/attachments/1517544848918450191/1544118830479966258/image_2026-09-01_055615864-Picsart-BackgroundRemover.png?ex=6a975839&is=6a9606b9&hm=a64256f717f4d50aef75913a39ece02ae0537353919cb8e252224d13d107d6a8&",
    "light": "https://cdn.discordapp.com/attachments/1517544848918450191/1544135205957279885/image_2026-09-01_070007155.png?ex=6a976779&is=6a9615f9&hm=8ca15980eb1e959908b1a79a5b29bcc5210ce2301740401db8b7c631c12b692c&",
    "holy": "https://cdn.discordapp.com/attachments/1517544848918450191/1544139252030382191/ChatGPT_Image_Sep_1_2026_07_17_42_AM.png?ex=6a976b3e&is=6a9619be&hm=55e93a369036419908d27cc2b5698d19ec83db931d81c5d0a563345b18afb9aa&",
    "dark": "https://cdn.discordapp.com/attachments/1517544848918450191/1544146267209470115/image_2026-09-01_074526591_preview_rev_1.png?ex=6a9771c6&is=6a962046&hm=5dd4e08e3a463d3143d34bd4502eec3960d231a7070d632b7ce02b4fca61ebf3&",
    "moon": "https://cdn.discordapp.com/attachments/1517544848918450191/1544149626972667954/image_2026-09-01_075612716.png?ex=6a9774e7&is=6a962367&hm=c123214caa4cc3fcac8aab71df9c8d62eee5b9d8c4615fce1dacea110a3dd64a&",
    "sun": "https://cdn.discordapp.com/attachments/1517544848918450191/1544153123130707978/image_2026-09-01_081241802-removebg-preview.png?ex=6a977829&is=6a9626a9&hm=edbaad3036d8e85b93b697fcf0bd5df17777024a927b97a7dcf06949744a3b06&",
    "fate": "https://cdn.discordapp.com/attachments/1517544848918450191/1544151848355631134/image_2026-09-01_080739732-removebg-preview.png?ex=6a9776f9&is=6a962579&hm=6991fc57cf578645030f2c842ee118c7a78011ec4c6adef30a931c403e00d237&",
    "space": "",
    "spirit": "https://media.discordapp.net/attachments/1517544848918450191/1544156754978545674/image_2026-09-01_082549004_preview_rev_1.png?ex=6a977b8b&is=6a962a0b&hm=a5b3b07674b2d54843c471394087761eed18ee749f51e9bc87319f347f90a843&=&format=webp&quality=lossless",
    "sacrifice": "",
    "transformation": "",
}

# Dùng khi skill KHÔNG có element nào (title/physical/swordsmanship/innate/support,
# "elements": []) HOẶC element đó chưa kịp điền ảnh riêng trong ELEMENT_CIRCLE_IMAGES.
DEFAULT_CIRCLE_IMAGE = ""


def get_circle_image(element: str | None) -> str:
    """Ảnh vòng tròn ma pháp ứng với ĐÚNG 1 Nguyên Tố cụ thể (KHÔNG phải 1 skill) — trả
    '' (rỗng) nếu element None hoặc chưa có ảnh. Giữ lại nguyên chữ ký cũ (nhận 1
    element đơn) để dùng làm building-block cho get_circle_images() bên dưới, và để
    bất kỳ chỗ nào khác lỡ còn gọi trực tiếp với 1 element cụ thể vẫn chạy đúng."""
    if element is None:
        return DEFAULT_CIRCLE_IMAGE
    return ELEMENT_CIRCLE_IMAGES.get(element) or DEFAULT_CIRCLE_IMAGE


def get_circle_images(elements: list[str] | None) -> list[str]:
    """Ảnh vòng tròn ma pháp cho 1 SKILL (có thể multi-hệ) — trả về list ảnh THẬT đã
    lọc rỗng, giữ ĐÚNG thứ tự khai báo trong `elements` (không tự sắp xếp lại), KHÔNG
    loại trùng (nếu 2 hệ trùng ảnh thật thì cứ hiện 2 lần, hiếm khi xảy ra với data
    thật). Trả về [] (không phải [DEFAULT_CIRCLE_IMAGE]) nếu `elements` rỗng/None hoặc
    không hệ nào có ảnh — nơi gọi (cogs/personal_skills.py) tự quyết định hiện gì khi
    danh sách rỗng (VD chỉ hiện ảnh chính `image_url`, bỏ qua bước vòng tròn)."""
    if not elements:
        return []
    return [img for e in elements if (img := get_circle_image(e))]


def elements_display(elements: list[str] | None, sep: str = " + ") -> str:
    """Chuỗi hiển thị ĐẦY ĐỦ các hệ của 1 skill, nối bằng `sep` — VD multi-hệ
    ["holy", "light"] -> '🕊️ Thánh Ma Pháp + ✨ Quang Ma Pháp'. Trả về '' nếu rỗng/None
    (nơi gọi tự quyết định ẩn dòng "Hệ:" khi skill không thuộc hệ nào, giống cách
    image_url rỗng thì không set_image())."""
    if not elements:
        return ""
    return sep.join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in elements)


def has_element(data: dict, element: str) -> bool:
    """True nếu skill `data` có mang ĐÚNG `element` này trong danh sách hệ của nó (an
    toàn với entry cũ lỡ thiếu hẳn field "elements" — coi như rỗng, trả False chứ
    không crash). Dùng thay cho so sánh `== "water"` cũ (giờ SAI vì field là list) ở
    bất kỳ đâu cần kiểm tra 1 skill có thuộc 1 hệ cụ thể hay không, kể cả khi skill đó
    còn thuộc thêm hệ khác nữa (multi-hệ) — VD has_element(data, "water") vẫn True cho
    1 skill "elements": ["water", "moon"]."""
    return element in (data.get("elements") or [])


# ---------------------------------------------------------------
# DATABASE — key ASCII (snake_case, ổn định — KHÔNG đổi sau khi phát hành, xem quy ước
# item key ở data/artifacts.py) -> data.
# ---------------------------------------------------------------
PERSONAL_SKILLS: dict[str, dict] = {

    # =============================================================
    # TAKATSUKI MAKOTO
    # =============================================================
    "rpg_player": {
        "name": "Người Chơi RPG",
        "tier": "so_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt liên tục khi Makoto chuyển sinh sang dị giới.",
        "effect": "Biến đổi góc nhìn thế giới thành giao diện trò chơi nhập vai, tự hiện hộp thoại lựa chọn và cấu trúc bản đồ hầm ngục.",
        "image_url": "",
    },
    "clear_mind": {
        "name": "Minh Mẫn",
        "tier": "trung_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt chủ động bằng tinh thần, có thể điều chỉnh lên mốc 99% hoặc 100%.",
        "effect": "Giữ tâm trí bình tĩnh tuyệt đối, triệt tiêu sợ hãi/hoảng loạn; ở mức 100% cho phép tập trung cao độ để thi triển ma pháp phức tạp/đồng bộ Thần Linh.",
        "image_url": "",
    },
    "multi_ending_activation": {
        "name": "Kích Hoạt Đa Ending",
        "tier": "so_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự mở khoá/hiện thêm chữ trong Sách Linh Hồn khi đức tin với Nữ Thần Noah càng sâu sắc.",
        "effect": "Gia tăng các khả năng và mở ra nhiều hướng tương lai/kết cục (Ending) khác nhau.",
        "image_url": "",
    },
    "stealth": {
        "name": "Ẩn Mật",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động kích hoạt khi bò hoặc di chuyển chậm rãi.",
        "effect": "Xoá bỏ hoàn toàn sự hiện diện, tiếng động và hơi thở; chia sẻ được cho người khác khi nắm tay.",
        "image_url": "",
    },
    "evasion": {
        "name": "Né Tránh",
        "tier": "so_cap",
        "owners": [],
        "category": "physical", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt theo phản xạ khi bị tấn công cận chiến.",
        "effect": "Cơ thể tự động né các đòn đánh hiểm hóc trong gang tấc.",
        "image_url": "",
    },
    "escape": {
        "name": "Đào Tẩu",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động kích hoạt qua hộp lựa chọn của hệ thống RPG Player.",
        "effect": "Nhanh chóng thoát khỏi phạm vi chiến đấu và sự truy đuổi của quái vật.",
        "image_url": "",
    },
    "danger_sense": {
        "name": "Nguy Hiểm Cảm Tri",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Nội tại, tự động quét môi trường xung quanh.",
        "effect": "Cảnh báo lớn trong tâm trí khi có mối đe doạ ẩn nấp cận kề.",
        "image_url": "",
    },
    "night_vision": {
        "name": "Tầm nhìn đêm",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt khi bước vào môi trường thiếu ánh sáng.",
        "effect": "Nhìn rõ địa hình/vật thể trong bóng tối hoặc dưới nước sâu.",
        "image_url": "",
    },
    "far_sight": {
        "name": "Thiên Lý Nhãn",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động kích hoạt bằng cách nheo mắt tập trung tầm nhìn.",
        "effect": "Phóng to tầm nhìn để quan sát mục tiêu ở khoảng cách rất xa.",
        "image_url": "",
    },
    "sharpshooter": {
        "name": "Thiện Xạ",
        "tier": "trung_cap",
        "owners": [],
        "category": "physical", "elements": [],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.08,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "ignore_evade"},  # "chắc chắn trúng đích, bách phát bách trúng" — Evade không né được.
            ],
        "activation": "Chủ động kích hoạt khi ném một vật thể.",
        "effect": "Vật thể được ném đi chắc chắn trúng đích, bách phát bách trúng.",
        "image_url": "",
    },
    "water_walking": {
        "name": "Thủy Ma Pháp: Thủy Diện Bộ Hành",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "movement_buff"},
            ],
        "activation": "Dùng Thuỷ Ma Pháp lên lòng bàn chân khi tiếp xúc mặt nước.",
        "effect": "Đi đứng/di chuyển tự do trên mặt nước hoặc đầm lầy, chia sẻ được cho người khác.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544169120587579452/content.png?ex=6a97870f&is=6a96358f&hm=9aa359a5c4536970d3f5d97ffc9720780bba49b12df9800c7a4958779aa3972b&",
    },
    "fog": {
        "name": "Sương Mù",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "evade_buff_self"},
            ],
        # ⚠️ Đã GHI ĐÈ activation/effect theo bản mô tả mới nhất người dùng cung cấp
        # (trùng tên [Sương Mù] — không tạo entry trùng lặp, xem docstring đầu file).
        "activation": "Tự thi triển.",
        "effect": "Khuếch tán nước thành một vùng sương mù che khuất tầm nhìn của kẻ địch, tạo khoảng trống để ẩn nấp hoặc tẩu thoát.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544410637239590982/content.png?ex=6a9867fd&is=6a97167d&hm=109e2b817bc1ec3c1d1c52d81e4453f0bf2f62cffaf68206be6e542ec455876b&",
    },
    "water_current": {
        "name": "Thủy Ma Pháp: Thuỷ Lưu",
        "tier": "trung_cap", "ready": True, "path_locked": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.07,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "prison_lock", "turns": 1},
            ],
        "activation": "Điều khiển dòng nước bằng cử chỉ tay.",
        "effect": "Thao túng dòng nước mạnh, tạo lốc xoáy giam giữ hoặc hấp thụ lực rơi/dìm mục tiêu.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544415066521075812/content.png?ex=6a986c1d&is=6a971a9d&hm=a7203129f69e01c6805f57200f7d61a87adc96477db1fea10243247693d18f9e&",
    },
    "underwater_breathing": {
        "name": "Thủy Ma Pháp: Thuỷ Tức",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "utility_none"},
            ],
        "activation": "Thi triển ma pháp hỗ trợ lên bản thân hoặc chia sẻ qua nắm tay.",
        "effect": "Duy trì hô hấp bình thường dưới nước sâu.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544425274060447915/content.png?ex=6a98759f&is=6a97241f&hm=d8b7c4096bfb3b5b7f17452ff50668d50683a342888868dd29f8502e3f765cd6&",
    },
    "water_current_arrow": {
        "name": "Thủy Ma Pháp: Thuỷ Lưu Tiễn",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "movement_buff", "mode": "dash"},
            ],
        "activation": "Tạo phản lực nước đẩy về phía sau.",
        "effect": "Tăng tốc độ di chuyển cực nhanh.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544428950137217064/content.png?ex=6a98790b&is=6a97278b&hm=aba71c274ed2118c53f94b592a6ad931e3db1dc0586150430cbecbd26386e24b&",
    },
    "water_dragon_claw": {
        "name": "Thủy Ma Pháp: Thuỷ Long Trảo",
        "tier": "trung_cap",
        "owners": [],
        "category": "hybrid", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.09,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "melee",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block"},
            ],
        "activation": "Ma Pháp Kiếm Kỹ — chuyển hoá mana nước vào lưỡi kiếm/dao găm rồi vung chém.",
        "effect": "Tạo móng vuốt rồng nước để chặt hạ quái vật.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544429895663489164/content.png?ex=6a9879ed&is=6a97286d&hm=69f9a44e43726f9a990b56e86c7270dde57de554086219b19c60374b3ff2949d&",
    },
    "yamata_no_orochi": {
        "name": "Thủy Ma Pháp, Vương Cấp: Bát Kỳ Đại Xà",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.19,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "prison_lock", "turns": 1},
                {"type": "multi_hit", "hit_count": 8},
            ],
        "activation": "Triệu hồi bằng Thuỷ Ma Pháp Vương cấp (Cần Tinh Linh Ma Pháp hỗ trợ nếu thiếu ma lực).",
        "effect": "Rắn nước 8 đầu khổng lồ cuốn và ném kẻ thù ra khỏi hầm ngục.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1544433691416207380/content.png?ex=6a992636&is=6a97d4b6&hm=0827b37c63e284ef1a45befb51c9ae7cf2bfc45f190c695c64b0ccd15bea5107&=&format=webp&quality=lossless&width=768&height=513",
    },
    "infinite_ice_blades": {
        "name": "Vô Hạn Trảm",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.2,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "pierce_block"},
                {"type": "multi_hit", "hit_count": 6},
            ],
        "activation": "Mượn lượng lớn mana tinh linh, thi triển ở tốc độ nhanh nhất.",
        "effect": "Hàng ngàn lưỡi dao băng bao phủ bầu trời trút xuống mục tiêu.",
        "image_url": "",
    },
    "eternal_death_blizzard": {
        "name": "Bão Tuyết Chết Chóc Vĩnh Hằng",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.3,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "guaranteed_freeze"},
                {"type": "dot", "ticks": 4},
            ],
        # ⚠️ Đã GHI ĐÈ activation/effect theo bản mô tả mới nhất người dùng cung cấp
        # (Thánh cấp, Đồng bộ Undine — trùng tên, không tạo entry trùng lặp).
        "activation": "Đồng bộ (Sync) với Thủy Đại Tinh Linh Undine (Dia).",
        "effect": "Tạo ra một trận cuồng phong tuyết vĩnh cửu hạ nhiệt độ vùng chiến sự xuống mức âm tuyệt đối, tước đi sự sống và đóng băng mọi sinh vật.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544737881057398835/content.png?ex=6a9998c2&is=6a984742&hm=e6277a4c05bc707cf10b145e693f3b9c41808e1d8a1bfb3863b733242083e4c3&",
    },
    "ice_world": {
        "name": "Thế Giới Băng Tuyết",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "guaranteed_freeze"},
            ],
        "activation": "Yêu cầu các Thuỷ Tinh Linh bằng Tinh Linh Ngữ.",
        "effect": "Đóng băng tức thì các quái vật tiếp cận xung quanh.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544739061145665626/content.png?ex=6a9999dc&is=6a98485c&hm=8cd01780f87ecd680b1151ab454eed6ad505625229c9ba6f54cbeb0f743f8917&",
    },
    "frost_seal_saint": {
        "name": "Thuỷ Ma Pháp, Thánh Cấp: Kết Giới Băng Giá",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.3,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "stun_action", "turns": 1},
                {"type": "ignore_evade"},
            ],
        "activation": "Sử dụng mana của Thuỷ Đại Tinh Linh Undine.",
        "effect": "Đóng băng và cô lập mục tiêu mạnh bên trong kết giới.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544748030216114236/content.png?ex=6a99a236&is=6a9850b6&hm=d31982ea02a9d87918e2a2cfc9deec9c9f8bf881952c8dd71832fe02f1014af2&",
    },
    "great_water_creation": {
        "name": "Đại Ma Pháp Tạo Nước",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "self_shield", "value": 0.2},
            ],
        "activation": "Giải phóng toàn bộ mana phối hợp Tinh Linh ở mức tối đa.",
        "effect": "Triệu hồi khối lượng nước khổng lồ biến đổi hình dạng, vượt cả chiều cao lâu đài.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544748845177634886/content.png?ex=6a99a2f8&is=6a985178&hm=f57b3782a3b77f95f41d2e3202cf8f5530473f751b2ee3e79dca329a67245514&",
    },
    "synchronization": {
        "name": "Đồng Bộ Hóa",
        "tier": "trung_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tiếp xúc vật lý (nắm tay/chạm) vào 1 Pháp sư khác.",
        "effect": "Can thiệp mana giữa hai bên, mượn tạm kỹ năng/thuộc tính của người được đồng bộ.",
        "image_url": "",
    },
    "mind_accelerate": {
        "name": "Gia Tốc Tâm Trí",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển chủ động bằng tinh thần (nhánh Vận Mệnh Ma Pháp: Sơ Cấp).",
        "effect": "Kéo dài thời gian nhận thức, suy nghĩ/hành động ở tốc độ tối đa trong khoảnh khắc hiểm nghèo.",
        "image_url": "",
    },
    "spirit_arm": {
        "name": "Cánh Tay Tinh Linh",
        "tier": "ban_than_cap",
        "owners": [],
        "category": "hybrid", "elements": ["spirit"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt phối hợp ngay sau Gia Tốc Tâm Trí.",
        "effect": "Dùng cánh tay năng lượng Tinh Linh để ném/định hướng ma pháp tốc độ cực nhanh.",
        "image_url": "",
    },
    "sacrifice_technique": {
        "name": "Hiến Tế",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["sacrifice"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Dâng tế linh hồn (hoặc chính tuổi thọ bản thân) qua Thần Khí con dao găm.",
        "effect": "Đổi lấy sức mạnh tinh thần/mana khổng lồ để triệu Tinh Linh cổ đại hoặc kích hoạt cấm thuật huỷ diệt.",
        "image_url": "",
    },
    "moon_magic_charm": {
        "name": "Nguyệt Ma Pháp: Quyến Rũ",
        "tier": "so_cap", "ready": True,
        "owners": [],
        "category": "magic", "elements": ["moon"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "range": "ranged",  # Quyến Rũ = mị lực/ánh mắt, KHÔNG cần chạm vật lý -> ranged (dùng ở babel_charm_mob_mode).
        "activation": "z.",
        "effect": "Kháng hoặc tạo mị lực hấp dẫn tinh thần.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544752829493678210/content.png?ex=6a99a6ae&is=6a98552e&hm=cfb6566601f4a56ba3a13724d14d440f6cc9bb34c1876e8ad517ab705fb89aef&", # đây là url image riêng cho takatsuki makoto, không phải nguyệt vu nữ
    },
    "transformation_makoto": {
        "name": "Biến Đổi",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["transformation"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển chủ động.",
        "effect": "Thay đổi ngoại hình sang các chủng tộc khác.",
        "image_url": "",
    },
    "divine_space_time_magic": {
        "name": "Thời Không Thần Cấp Ma Pháp",
        "tier": "than_cap",
        "owners": [],
        "category": "divine", "elements": ["space"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển ở cấp Thần.",
        "effect": "Thao túng thời không, khiến cả Ma Vương phải khiếp sợ.",
        "image_url": "",
    },
    "water_heal": {
        "name": "Thuỷ Hồi Phục",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "ally",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "heal", "value": 0.08},
            ],
        "activation": "Thuỷ Ma Pháp Trung Cấp, cần có Thuỷ Tinh Linh trong môi trường.",
        "effect": "Chữa vết thương, phục hồi thể lực cho mục tiêu bất tỉnh/bị thương.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544758112878075914/content.png?ex=6a99ab9a&is=6a985a1a&hm=d2a4af963810a6e607403ed09d458436e974c3b8ad8ebdb4b05bfdeb4678ad63&",
    },
    "divine_armor": {
        "name": "Thần Giáp",
        "tier": "ban_than_cap",
        "owners": [],
        "category": "divine", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tiêu tốn tuổi thọ để đổi lấy ma pháp tối cao của Nữ Thần Noah.",
        "effect": "Đệm bảo vệ vô hình cực mạnh, chặn mọi đòn vật lý/ma pháp.",
        "image_url": "",
    },
    "water_slash_armament": {
        "name": "Thuỷ Tinh Linh Vũ Trang: Thuỷ Trảm Kích",
        "tier": "cao_cap",
        "owners": [],
        "category": "hybrid", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block"},
            ],
        "activation": "Kết hợp Tinh Linh Ma Pháp với dao găm để phóng ma kiếm.",
        "effect": "Lưỡi kiếm nước khổng lồ chém thẳng mục tiêu tốc độ cao.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544760065876295710/content.png?ex=6a99ad6b&is=6a985beb&hm=e83319353c045d12cf6a77edf9ffe62fd406e65644f34eeae91e131948faad9d&",
    },
    "location_sense": {
        "name": "Định Vị",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động qua hệ thống Người Chơi RPG khi di chuyển.",
        "effect": "Xác định phương hướng chính xác, không sợ lạc.",
        "image_url": "",
    },
    "ice_needle": {
        "name": "Thủy Ma Pháp: Băng Châm",
        "tier": "trung_cap", "ready": True, "path_locked": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.075,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "blind_debuff", "value": 0.3},
            ],
        "activation": "Bắn tia ma pháp Thuỷ/Băng về phía trước.",
        "effect": "Kim băng sắc nhọn đâm điểm yếu (VD mắt), gây mù và sát thương.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1544403599222644776/content.png?ex=6a98616f&is=6a970fef&hm=75ed3e8ac937ca9dae4066631c0cb8cdba85a233e74622ae495ec879faaa3814&=&format=webp&quality=lossless&width=725&height=1024",
    },
    "ice_floor": {
        "name": "Thủy Ma Pháp: Băng Sàng",
        "tier": "so_cap", "ready": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.04,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "blind_debuff", "value": 0.15},
            ],
        "activation": "Thi triển ma pháp đóng băng trực tiếp xuống bề mặt.",
        "effect": "Đóng băng mặt sàn quanh chân đối thủ, gây trơn trượt/ngã.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1544408204505514106/content.png?ex=6a9865b9&is=6a971439&hm=4909a823cd65e449ffb218353328ee0159c8a37afa9ef3ddd36ff7c9551b597b&=&format=webp&quality=lossless&width=723&height=1024",
    },
    "blizzard_makoto": {
        "name": "Bão Tuyết",
        "tier": "trung_cap", "ready": True, "path_locked": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.08,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "blind_debuff", "value": 0.2},
                {"type": "dot", "ticks": 3},
            ],
        "activation": "Thi triển vô niệm, mượn mana nguyên tố băng/nước xung quanh.",
        "effect": "Bão tuyết dữ dội che tầm nhìn, giảm tốc và gây hỗn loạn hàng ngũ địch.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1544727371066638336/content.png?ex=6a998ef8&is=6a983d78&hm=f63f2feef737ad86d521739cf426afd11db961d87b5e6d04b975f4a6b155adc4&=&format=webp&quality=lossless&width=683&height=1024",
    },
    "ice_block": {
        "name": "Thủy Cầu",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.085,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "bonus_soaked_stack", "value": 1},
                {"type": "multi_hit", "hit_count": 3},
            ],
        "activation": "Chỉ tay thẳng vào mục tiêu, giải phóng mana Thuỷ.",
        "effect": "Bắn liên tiếp nhiều khối nước khổng lồ gây sát thương va chạm.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1544733201023369286/content.png?ex=6a999466&is=6a9842e6&hm=d4e27d896afa4feb13cf876ccadb058f0fb26fa8cafabd5afa160e78782690e9&",
    },
    "space_teleport_makoto": {
        "name": "Di Chuyển Không Gian",
        "tier": "than_cap",
        "owners": [],
        "category": "magic", "elements": ["fate"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Phối hợp Thời Không Tinh Linh theo kỹ thuật Vận Mệnh Phép Màu do Ira truyền dạy.",
        "effect": "Vặn vẹo không gian, dịch chuyển tức thời qua đại dương/lục địa.",
        "image_url": "",
    },

    # =============================================================
    # SASAKI AYA (SA-SAN)
    # =============================================================
    "action_game_player": {
        "name": "Người Chơi Game Hành Động",
        "tier": "so_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kỹ năng hệ thống nền tảng, tự động duy trì.",
        "effect": "Biến đổi năng lực thể chất/chiến đấu theo cơ chế game hành động.",
        "image_url": "",
    },
    "dash": {
        "name": "Phi Thân",
        "tier": "so_cap",
        "owners": [],
        "category": "physical", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt chủ động khi bắt đầu chạy.",
        "effect": "Tốc độ chạy thông thường tăng gấp 3 lần.",
        "image_url": "",
    },
    "heavy_strike": {
        "name": "Lựu Công Kích",
        "tier": "trung_cap",
        "owners": [],
        "category": "physical", "elements": [],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.08,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "melee",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block"},  # "phá huỷ phòng thủ vật lý" — Block không chặn được.
            ],
        "activation": "Chủ động tung đòn đánh cận chiến tích lực.",
        "effect": "Đòn đánh tích lực mạnh bạo phá huỷ phòng thủ vật lý.",
        "image_url": "",
    },
    "double_jump": {
        "name": "Nhảy Giữa Không Trung",
        "tier": "so_cap",
        "owners": [],
        "category": "physical", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thực hiện động tác nhảy khi đang lơ lửng trên không.",
        "effect": "Bật nhảy thêm 1 lần mà không cần điểm tựa mặt đất.",
        "image_url": "",
    },
    "remaining_lives": {
        "name": "Số Mạng Còn Lại",
        "tier": "cao_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt từ Lv 30 trở lên khi dính đòn tử thương.",
        "effect": "Tiêu 1 mạng dự phòng để tự động hồi sinh ngay lập tức tại chỗ.",
        "image_url": "",
    },
    "invincible_moment": {
        "name": "Thời Khắc Bất Bại",
        "tier": "cao_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt trong các trận chiến sinh tử lớn.",
        "effect": "Trạng thái bất tử tạm thời trong chiến đấu.",
        "image_url": "",
    },

    # =============================================================
    # LUCY WALKER
    # =============================================================
    "great_mage": {
        "name": "Đại Ma Đạo",
        "tier": "trung_cap",
        "owners": [],
        "category": "title", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kỹ năng độc nhất bẩm sinh của dòng máu Elf cao quý.",
        "effect": "Dung lượng mana khổng lồ, tiếp cận được cả 4 thuộc tính Hoả/Thuỷ/Mộc/Thổ.",
        "image_url": "",
    },
    "fire_king_magic": {
        "name": "Hoả Ma Pháp, Vương Cấp",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team" — "sức huỷ diệt diện rộng".
        "dmg_base": 0.19,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "activation": "Thi triển vô niệm.",
        "effect": "Phép thuật lửa tối cao, sức huỷ diệt diện rộng.",
        "image_url": "",
    },
    "meteor_comet_fall": {
        "name": "Thiên Thạch",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team" — "tiêu diệt mục tiêu diện rộng".
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "activation": "Giơ trượng lên và niệm chú vô niệm.",
        "effect": "Tảng đá cháy nổ tung, tiêu diệt mục tiêu diện rộng.",
        "image_url": "",
    },
    "elementalist": {
        "name": "Tinh Linh Sứ",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": ["spirit"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kết nối với môi trường.",
        "effect": "Kết nối mana với các Tinh Linh tự nhiên.",
        "image_url": "",
    },
    "grand_flare": {
        "name": "Đại Phát Hoả Diệm",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team" — "thiêu rụi diện rộng".
        "dmg_base": 0.175,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "activation": "Thi triển Hoả Ma Pháp cấp cao bằng gậy trượng.",
        "effect": "Vụ nổ lửa khổng lồ, hoả lực cực đại thiêu rụi diện rộng.",
        "image_url": "",
    },
    "fireball": {
        "name": "Hoả Cầu",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.045,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Niệm chú hoặc vô niệm cấp thấp.",
        "effect": "Bắn ra quả cầu lửa tấn công mục tiêu.",
        "image_url": "",
    },
    "fire_phoenix": {
        "name": "Hoả Phượng Hoàng",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.20,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Phối hợp niệm chú ma pháp cấp Vương.",
        "effect": "Triệu phượng hoàng lửa khổng lồ lao vào địch, hỏa lực đủ hạ 1 con rồng.",
        "image_url": "",
    },
    "meteor_shower_multi": {
        "name": "Đa Nguyên Tố Ma Pháp: Mưa Sao Băng",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team" — "trên diện rộng".
        "dmg_base": 0.19,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "activation": "Phối hợp mana Hoả và Thổ trên diện rộng cùng sự trợ giúp Tinh Linh.",
        "effect": "Gây sụp đổ công trình kiên cố, phá huỷ hang ổ/tổ quái vật trên không.",
        "image_url": "",
    },

    # =============================================================
    # FUJIWARA (FUJI-YAN)
    # =============================================================
    "appraisal_super": {
        "name": "Thẩm Định: Siêu Cấp",
        "tier": "sieu_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động tập trung ánh nhìn vào 1 mục tiêu/vật thể.",
        "effect": "Nhìn thấu toàn bộ thông tin, chỉ số, giá trị kinh tế, ngụy trang/phong ấn cổ xưa.",
        "image_url": "",
    },
    "storage_magic_super": {
        "name": "Lưu Trữ Ma Pháp: Siêu Cấp",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": ["space"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động mở không gian lưu trữ bằng ma pháp.",
        "effect": "Kho chứa ảo ẩn danh, dung tích vô hạn.",
        "image_url": "",
    },
    "galge_player": {
        "name": "Người Chơi Galge",
        "tier": "so_cap",
        "owners": [],
        "category": "innate", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt khi giao tiếp với nhân vật khác.",
        "effect": "Hiện điểm thiện cảm, trạng thái tinh thần, gợi ý lựa chọn hội thoại tối ưu.",
        "image_url": "",
    },

    # =============================================================
    # SAKURAI RYOSUKE
    # =============================================================
    "light_hero": {
        "name": "Quang Dũng Giả",
        "tier": "cao_cap",
        "owners": [],
        "category": "title", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kỹ năng độc nhất cấp Anh Hùng, tự động duy trì.",
        "effect": "Hấp thụ ánh sáng mặt trời làm cốt lõi, cường hoá thể chất/phản xạ/kiếm thuật.",
        "image_url": "",
    },
    "golden_sacred_aura": {
        "name": "Hoàng Kim Thánh Bá Khí",
        "tier": "cao_cap",
        "owners": [],
        "category": "hybrid", "elements": ["holy"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Cầm thánh kiếm bằng 2 tay, tập trung năng lượng.",
        "effect": "Bao phủ lưỡi kiếm bằng bá khí ánh sáng hoàng kim, gia tăng tối đa sức tấn công.",
        "image_url": "",
    },
    "cross_light_slash": {
        "name": "Quang Kiếm: Thập Quang Toả Trảm",
        "tier": "cao_cap",
        "owners": [],
        "category": "hybrid", "elements": ["light"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Vung mạnh thánh kiếm đã tích bá khí.",
        "effect": "Tia năng lượng ánh sáng chém hình chữ thập, đủ sức cắt đôi mục tiêu khổng lồ.",
        "image_url": "",
    },

    # =============================================================
    # YOKOYAMA SAKI
    # =============================================================
    "holy_knight": {
        "name": "Thánh Hiệp Sĩ",
        "tier": "trung_cap",
        "owners": [],
        "category": "title", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động vận khí tạo hào quang bao phủ cơ thể.",
        "effect": "Miễn nhiễm hoàn toàn đòn đánh từ quái vật yếu.",
        "image_url": "",
    },
    "mana_sight": {
        "name": "Thấu Thị Mana",
        "tier": "so_cap",
        "owners": [],
        "category": "support", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt bằng ánh mắt.",
        "effect": "Nhìn dòng chảy mana của thế giới, phát hiện quái vật ẩn nấp/sát thủ cải trang.",
        "image_url": "",
    },

    # =============================================================
    # FURIAE (NGUYỆT VU NỮ)
    # =============================================================
    "saint_miracle": {
        "name": "Phép Lạ Của Thánh Nữ",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt khi chăm sóc hoặc ban phước cho sinh vật sống lâu/ma vật.",
        "effect": "Khơi dậy tiềm năng ẩn sâu, rút ngắn thời gian học Nhân Ngữ.",
        "image_url": "",
    },
    "grudge_curse": {
        "name": "Quả Báo Nguyền",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["moon"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt khi có kẻ tấn công/gây tổn hại thể xác lên Nguyệt Vu Nữ.",
        "effect": "Phản sát thương lên chính kẻ tấn công (giết Nguyệt Vu Nữ cũng chịu cái chết tương tự — vô hiệu trước Thần tính cấp cao).",
        "image_url": "",
    },

    # =============================================================
    # KITAYAMA
    # =============================================================
    "dragon_knight_upper": {
        "name": "Long Hiệp Sĩ: Thượng Cấp",
        "tier": "cao_cap",
        "owners": [],
        "category": "swordsmanship", "elements": [],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.172,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "melee",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Chủ động thi triển khi giao chiến bằng kiếm.",
        "effect": "Chưa mô tả chi tiết riêng — đi kèm bộ năng lực Hiệp Sĩ Rồng cấp cao.",
        "image_url": "",
    },
    "spear_envoy_upper": {
        "name": "Thương Sứ: Thượng Cấp",
        "tier": "cao_cap",
        "owners": [],
        "category": "swordsmanship", "elements": [],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "melee",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Chủ động thi triển khi giao chiến bằng thương.",
        "effect": "Chưa mô tả chi tiết riêng — đi kèm bộ năng lực sử dụng Thương cấp cao.",
        "image_url": "",
    },
    "vi_da_thien": {
        "name": "Vi Đà Thiên",
        "tier": "so_cap",
        "owners": [],
        "category": "physical", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động kích hoạt khi chạy.",
        "effect": "Gia tăng tốc độ chạy lên mức cực đại.",
        "image_url": "",
    },

    # =============================================================
    # HOÀNG TỬ LEONARD
    # =============================================================
    "ice_snow_hero": {
        "name": "Băng Tuyết Dũng Giả",
        "tier": "cao_cap",
        "owners": [],
        "category": "title", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kỹ năng Anh Hùng ban tặng.",
        "effect": "Ban tặng ma pháp thuộc tính Băng Tuyết.",
        "image_url": "",
    },
    "water_dragon_summon_super": {
        "name": "Thuỷ Ma Pháp, Siêu Cấp: Thuỷ Long",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.11,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "bonus_soaked_stack", "value": 1},
            ],
        "activation": "Thi triển Thuỷ Ma Pháp Siêu Cấp.",
        "effect": "Triệu hồi rồng nước khổng lồ tuần tra chiến trường.",
        "image_url": "",
    },
    "ice_sword": {
        "name": "Băng Kiếm",
        "tier": "cao_cap",
        "owners": [],
        "category": "hybrid", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "self_buff_next_attack", "value": 0.4},
            ],
        "activation": "Vung thanh kiếm sáng xanh của Vương Tộc.",
        "effect": "Cường hoá lưỡi kiếm ma thuật băng giá lớn gấp 10 lần bình thường.",
        "image_url": "",
    },

    # =============================================================
    # ĐẠI HIỀN GIẢ MOMO
    # =============================================================
    "wordless_chant_high": {
        "name": "Vô Niệm Ma Pháp: Siêu Cấp",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển ma pháp không cần thời gian niệm chú.",
        "effect": "Rút ngắn thời gian thi triển mọi phép thuật xuống gần như tức thì.",
        "image_url": "",
    },
    "teleport_momo": {
        "name": "Dịch Chuyển Tức Thời",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["space"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển ma pháp dịch chuyển không gian.",
        "effect": "Dịch chuyển không gian ở khoảng cách ngắn.",
        "image_url": "",
    },
    "vampire_transformation": {
        "name": "Biến Đổi",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["transformation"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Năng lực Ma Cà Rồng, chủ động kích hoạt.",
        "effect": "Hoá thân thành dạng sương mù hoặc loài dơi để chạy trốn đối thủ mạnh.",
        "image_url": "",
    },

    # =============================================================
    # BẠCH LONG MEL
    # =============================================================
    "wood_magic": {
        "name": "Mộc Ma Pháp",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["wood"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển chủ động.",
        "effect": "Tạo lập nhanh công trình kiến trúc bằng gỗ.",
        "image_url": "",
    },
    "earth_magic": {
        "name": "Thổ Ma Pháp",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["earth"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển chủ động.",
        "effect": "Thao túng đất đá trong lòng đất.",
        "image_url": "",
    },
    "food_prep_magic": {
        "name": "Ma Pháp Chuẩn Bị Thức Ăn",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển trực tiếp lên nông sản.",
        "effect": "Chuyển hoá trực tiếp nông sản (lúa mì) thành thực phẩm hoàn chỉnh (bánh mì).",
        "image_url": "",
    },

    # =============================================================
    # THÁI DƯƠNG DŨNG GIẢ ALEXANDER
    # =============================================================
    "sun_magic_regeneration": {
        "name": "Thái Dương Ma Pháp: Tái Sinh",
        "tier": "ban_than_cap",
        "owners": [],
        "category": "divine", "elements": ["sun"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kích hoạt khi cơ thể bị tổn thương nặng.",
        "effect": "Phục hồi/tái tạo ngay lập tức bộ phận cơ thể bị chặt đứt nhờ Thần Tính bao phủ.",
        "image_url": "",
    },

    # =============================================================
    # PHÙ THUỶ TAI HOẠ NEVIA
    # =============================================================
    "dark_black_hands": {
        "name": "Ám Ma Pháp: Hắc Thủ Tàn Ảnh",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["dark"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.175,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Kích hoạt qua quyền trượng đen.",
        "effect": "Triệu vô số bàn tay đen mọc từ trượng để nghiền nát quang kiếm thuộc tính Thánh.",
        "image_url": "",
    },
    "dark_black_birds": {
        "name": "Ám Ma Pháp: Hắc Tử Điểu",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["dark"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.19,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "multi_hit", "hit_count": 4},  # "đàn chim... tấn công dồn dập".
            ],
        "activation": "Thở dài kích hoạt ma pháp Bóng Tối cấp Vương.",
        "effect": "Triệu đàn chim bóng tối khổng lồ quy mô Vương Cấp tấn công dồn dập.",
        "image_url": "",
    },
    "soul_summoning": {
        "name": "Chiêu Hồn Thuật",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["moon"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Nghi thức chiêu hồn.",
        "effect": "Triệu hồi các Ma Vương cổ xưa.",
        "image_url": "",
    },
    "forbidden_charm": {
        "name": "Quyến Rũ Cấm Thuật",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["moon"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển cấm thuật.",
        "effect": "Áp đặt mị lực, kiểm soát hoàn toàn hành vi mục tiêu.",
        "image_url": "",
    },

    # =============================================================
    # MA VƯƠNG BIFRONS (BẤT TỬ VƯƠNG)
    # =============================================================
    "teleport_scythe_wave": {
        "name": "Dịch Chuyển Tức Thời kết hợp Ma Kiếm Pháp",
        "tier": "cao_cap",
        "owners": [],
        "category": "hybrid", "elements": ["space"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Sử dụng ma pháp dịch chuyển kết hợp chém lưỡi hái đen.",
        "effect": "Đánh bay làn sóng mana khoét thủng sàn, tấn công từ khoảng cách hơn 10 mét.",
        "image_url": "",
    },
    "self_resurrection": {
        "name": "Tái Sinh Thuật",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tự động/chủ động sau khi tử vong.",
        "effect": "Phép thuật tự phục sinh cơ thể (từng bị vô hiệu bởi Sanh Cống Thuật của Makoto).",
        "image_url": "",
    },

    # =============================================================
    # NỮ THẦN VẬN MỆNH IRA
    # =============================================================
    "fate_miracle_resonance": {
        "name": "Vận Mệnh Phép Màu Ma Pháp: Cộng Hưởng",
        "tier": "trung_cap",
        "owners": [],
        "category": "divine", "elements": ["fate"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Đặt bàn tay lên má đối phương và niệm chú.",
        "effect": "Phát hiện, liên kết nguồn năng lượng chứa Thần Tính trong cơ thể con người.",
        "image_url": "",
    },
    "fate_magic_lifespan": {
        "name": "Vận Mệnh Ma Pháp: Tăng Tuổi Thọ",
        "tier": "thanh_cap",
        "owners": [],
        "category": "divine", "elements": ["fate"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Ôm chặt mục tiêu từ phía sau, truyền thần lực.",
        "effect": "Gia tăng tuổi thọ còn lại cho mục tiêu (tối đa 1.000 năm, giới hạn 100 năm với người thường).",
        "image_url": "",
    },
    "divine_teleport": {
        "name": "Thần Cấp Dịch Chuyển Tức Thời",
        "tier": "than_cap",
        "owners": [],
        "category": "divine", "elements": ["space"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Búng tay nhẹ nhàng.",
        "effect": "Dịch chuyển mục tiêu từ Nhân Giới sang Thần Giới, mượt tới mức không có cảm giác di chuyển.",
        "image_url": "",
    },

    # =============================================================
    # THÁI DƯƠNG NỮ THẦN ALTHENA
    # =============================================================
    "victory_march": {
        "name": "Hành Khúc Chiến Thắng",
        "tier": "thanh_cap",
        "owners": [],
        "category": "divine", "elements": ["sun"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kỹ năng cấp Thánh Nữ, kích hoạt khi đồng bộ với người có dòng máu phù hợp.",
        "effect": "Tăng cường mạnh mẽ toàn bộ chỉ số chiến đấu/mana cho Thuỷ Đại Tinh Linh đồng minh.",
        "image_url": "",
    },

    # =============================================================
    # TỔ ĐỘI MẠO HIỂM GIẢ MAKKAREN (EMILY & JEAN)
    # =============================================================
    "heal_emily": {
        "name": "Hồi Phục Thuật",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển phép thuật hỗ trợ bằng tay.",
        "effect": "Chữa trị vết thương vật lý, phục hồi trạng thái cho đồng đội.",
        "image_url": "",
    },
    "sword_skill_jean": {
        "name": "Ma Kiếm Kỹ",
        "tier": "trung_cap",
        "owners": [],
        "category": "swordsmanship", "elements": [],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.08,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "melee",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},  # "đòn kết liễu quái vật".
            ],
        "activation": "Sử dụng thanh ma kiếm cận chiến.",
        "effect": "Kỹ thuật kiếm để tung đòn kết liễu quái vật.",
        "image_url": "",
    },

    # =============================================================
    # THÁNH NỮ ANNA
    # =============================================================
    "resurrection": {
        "name": "Phục Sinh",
        "tier": "thanh_cap",
        "owners": [],
        "category": "divine", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển Quang Thánh Cấp Ma Pháp tối cao.",
        "effect": "Hồi sinh người chết ngay lập tức tại chỗ.",
        "image_url": "",
    },
    "saint_song": {
        "name": "Tiếng Hát Thánh Nữ",
        "tier": "thanh_cap",
        "owners": [],
        "category": "divine", "elements": ["holy"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Chủ động cất tiếng hát truyền cảm hứng trên chiến trường.",
        "effect": "Cường hoá toàn diện chỉ số đồng minh và chữa lành hàng ngàn người trong chốc lát.",
        "image_url": "",
    },

    # =============================================================
    # GERALT VALENTINE (LÔI DŨNG GIẢ)
    # =============================================================
    "lightning_hero": {
        "name": "Lôi Dũng Giả",
        "tier": "cao_cap",
        "owners": [],
        "category": "title", "elements": [],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Kỹ năng độc nhất, tự động duy trì.",
        "effect": "Tăng tốc độ phản xạ, mang lại kiếm kỹ thuộc tính Lôi.",
        "image_url": "",
    },
    "sun_magic_thunder": {
        "name": "Thái Dương Ma Pháp: Sấm Sét",
        "tier": "sieu_cap",
        "owners": [],
        "category": "divine", "elements": ["sun"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.12,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "activation": "Thi triển Siêu Cấp Ma Pháp vô niệm.",
        "effect": "Triệu viên đạn sấm sét khổng lồ giáng xuống, phá huỷ cấu trúc phòng thủ quy mô lớn.",
        "image_url": "",
    },
    "sun_magic_lightning_sword": {
        "name": "Thái Dương Ma Pháp: Lôi Kiếm",
        "tier": "cao_cap",
        "owners": [],
        "category": "hybrid", "elements": ["lightning"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Ma Kiếm Kỹ truyền lôi điện vào vũ khí.",
        "effect": "Vũ khí tỏa sáng vàng kim, uy lực sánh ngang 1 thanh Ma Kiếm thực sự.",
        "image_url": "",
    },

    # =============================================================
    # HỒNG LIÊN PHÙ THUỶ ROSALIE
    # =============================================================
    "teleport_rosalie": {
        "name": "Dịch Chuyển Tức Thời (Ma Pháp Dịch Chuyển Thứ 18)",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["space"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Thi triển ma pháp dịch chuyển thứ 18 của bản thân.",
        "effect": "Dịch chuyển tức thời bản thân/đồng đội qua khoảng cách không gian.",
        "image_url": "",
    },

    # =============================================================
    # JANET VALENTINE
    # =============================================================
    "lightning_spear": {
        "name": "Lôi Thương",
        "tier": "trung_cap", "ready": True, "path_locked": True,
        "owners": [],
        "category": "magic", "elements": ["lightning"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.075,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block"},  # "đâm xuyên kẻ địch".
            ],
        "activation": "Sử dụng Lôi Ma Pháp tụ lực phóng đi.",
        "effect": "Mũi lao tia sét tốc độ cực nhanh đâm xuyên kẻ địch.",
        "image_url": "",
    },

    # =============================================================
    # THÂN QUYẾN MA VƯƠNG SETEKH
    # =============================================================
    "petrification_eye": {
        "name": "Hoá Đá Nhãn",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["moon"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Đôi mắt đỏ tươi tỏa sáng và nhìn trực tiếp vào mục tiêu.",
        "effect": "Biến sinh vật nhìn vào mắt thành tượng đá ngay lập tức (vô hiệu trước Minh Mẫn/Thần Giáp).",
        "image_url": "",
    },

    # =============================================================
    # NỮ VƯƠNG HARPY / SIREN
    # =============================================================
    "siren_song": {
        "name": "Bài Hát Siren",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["moon"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Phát giọng hát cám dỗ hoặc ma pháp ảo ảnh từ xa.",
        "effect": "Kiểm soát lý trí, thao túng hành vi (vô hiệu trước người có kỹ năng định tâm cao như Minh Mẫn).",
        "image_url": "",
    },

    # =============================================================
    # HẢI THẦN NEPTUS
    # =============================================================
    "spirit_magic_seal": {
        "name": "Kết Giới Vô Hiệu Hóa Tinh Linh Ma Pháp",
        "tier": "ban_than_cap",
        "owners": [],
        "category": "divine", "elements": ["spirit"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Do Hải Thần thiết lập bao phủ khu vực thần điện dưới đáy biển.",
        "effect": "Vô hiệu hoá toàn bộ Tinh Linh Ma Pháp, ngăn Tinh Linh thượng cấp tiếp cận.",
        "image_url": "",
    },

    # =============================================================
    # (CHƯA RÕ TÊN NHÂN VẬT) — bộ kỹ năng Thuỷ/Băng Ma Pháp mở rộng, đồng bộ (Sync)
    # với Vu Nữ Sofia / Hoàng tử Leonard / Thủy Đại Tinh Linh Undine (Dia), điều khiển
    # bằng Cánh Tay Tinh Linh (xem "spirit_arm" ở trên), và 2 chiêu Thần Cấp mượn Thần
    # tính Nữ Thần Ira. "owners" để trống — điền tên nhân vật thật khi có.
    # ⚠️ 2 skill trùng tên với entry đã có từ trước ([Sương Mù], [Bão Tuyết Chết Chóc
    # Vĩnh Hằng]) đã được GHI ĐÈ ngay tại entry gốc ("fog"/"eternal_death_blizzard" ở
    # trên) thay vì lặp lại ở đây — xem ghi chú tại 2 entry đó.
    # =============================================================
    "water_prison_king": {
        "name": "Thủy Ma Pháp Vương cấp: Đại Thủy Ngục",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "stun_action", "turns": 1},
            ],
        "activation": "Đồng bộ (Sync) với Thủy Đại Tinh Linh Undine (Dia) hoặc dùng Tinh linh ma pháp.",
        "effect": "Tạo ra một ngục tù bằng nước cô đặc với kích thước khổng lồ, giam giữ, làm ngạt và hoàn toàn vô hiệu hóa hành động của mục tiêu bên trong.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546346578120409133/content.png?ex=6a9f72f9&is=6a9e2179&hm=1e981db37424021c7dd17d6e0020f149d6476340695a8b2652149bb7c5b714b8&=&format=webp&quality=lossless",
    },
    "ice_arrow": {
        "name": "Thủy Ma Pháp: Băng Tiễn",
        "tier": "so_cap", "ready": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.045,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "multi_hit", "hit_count": 2},
            ],
        "activation": "Tự thi triển.",
        "effect": "Ngưng tụ nước thành những mũi tên bằng băng sắc nhọn bắn về phía mục tiêu để gây sát thương cơ bản.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546347101837861004/content.png?ex=6a9f7376&is=6a9e21f6&hm=c6ad178181d1e675b8c015f72c72722d709746f58fe550ad152b977794aca374&=&format=webp&quality=lossless&width=768&height=513",
    },
    "water_magic_cold": {
        "name": "Thủy Ma Pháp: Lạnh Giá",
        "tier": "so_cap", "ready": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.045,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "bonus_freeze_chance", "chance": 0.1},
            ],
        "activation": "Tự thi triển.",
        "effect": "Hạ nhiệt độ của nước hoặc vùng không khí xung quanh xuống mức đóng băng nhằm làm chậm, gây tê cóng đối thủ.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546347977281380373/content.png?ex=6a9f7447&is=6a9e22c7&hm=65fa8eaf65002408e77ca32a088875ddbc4b667b1ee4abfaee3d1c56e947df65&",
    },
    "water_flow_manipulation": {
        "name": "Thủy Ma Pháp: Thao Túng Dòng Chảy",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "utility_none"},
            ],
        "activation": "Tự thi triển (Sử dụng kỹ thuật điều khiển ma lực vi mô).",
        "effect": "Thay đổi hướng đi, hình dáng và áp lực của các nguồn nước có sẵn trong môi trường một cách cực kỳ chuẩn xác.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546349307379191938/content.png?ex=6a9f7584&is=6a9e2404&hm=f6588bd3440e59850806a09473024a53a3a8fd9e2b15bee6a461021b86dc5eb3&=&format=webp&quality=lossless&width=768&height=513",
    },
    "ice_blade_edge": {
        "name": "Thủy Ma Pháp: Lưỡi Băng",
        "tier": "so_cap", "ready": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.05,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "bonus_soaked_stack", "value": 1},
            ],
        "activation": "Tự thi triển.",
        "effect": "Tạo ra các lưỡi dao bằng băng mỏng nhưng rất sắc bén phục vụ cho việc cắt, chém ở cự ly gần hoặc tầm trung.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546350123704127568/content.png?ex=6a9f7647&is=6a9e24c7&hm=f18fc99c084c00c0126e505001f333c76e5a7d2393932208ace92f8ce1e31a4c&=&format=webp&quality=lossless",
    },
    "water_evaporation": {
        "name": "Bay Hơi",
        "tier": "so_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "cleanse_debuff"},
            ],
        "activation": "Tự thi triển.",
        "effect": "Ép nước bốc hơi nhanh chóng thành hơi nước dày đặc, thường dùng để triệt tiêu các ma pháp hệ Hỏa cấp thấp.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546351224138375288/content.png?ex=6a9f774d&is=6a9e25cd&hm=2775cec8aed88b01d65c0a834715196770f8fbaa5df807518dbb6a9028dc689e&=&format=webp&quality=lossless&width=768&height=513",
    },
    "water_dragon_fury_super": {
        "name": "Thủy Ma Pháp, Siêu Cấp: Thuỷ Long Cuồng Nộ",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.13,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "pierce_block"},
            ],
        "activation": "Sử dụng ma pháp Tinh linh.",
        "effect": "Gọi ra một con rồng nước khổng lồ hung tợn với sức càn quét lớn, dùng áp lực nước cực đại để nghiền nát phòng tuyến kẻ địch.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546352457242771496/content.png?ex=6a9f7873&is=6a9e26f3&hm=bfa88213fd5079c37f0366f20684cd116372df1375defbfc7ee8797ae623df17&",
    },
    "water_dragon_flying_giant": {
        "name": "Thủy Ma Pháp, Siêu cấp: Rồng Bay Khổng Lồ",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.12,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "bonus_soaked_stack", "value": 1},
            ],
        "activation": "Sử dụng ma pháp Tinh linh.",
        "effect": "Tạo hình nước thành thực thể rồng khổng lồ có khả năng di chuyển linh hoạt trên không trung và tấn công diện rộng.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546353101693263872/content.png?ex=6a9f790d&is=6a9e278d&hm=4194173666424dd944d7c3108ee761e5491c6806b743d8de51a516b17127ae8b&=&format=webp&quality=lossless&width=768&height=513",
    },
    "beast_dance_great_whale": {
        "name": "Thủy Ma Pháp (Thượng Cấp): Điệu Nhảy của Muôn Thú (Đại Kình Ngư)",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "blind_debuff", "value": 0.15},
            ],
        "activation": "Tự thi triển hoặc kết hợp Tinh linh ma pháp (Dựa trên kỹ thuật Thao Túng Dòng Chảy).",
        "effect": "Biến đổi nước thành hình dáng các loài động vật từ nhỏ đến lớn (như đàn thú nhỏ hay thực thể cá khổng lồ) chuyển động sinh động. Dùng để giải trí, làm xao nhãng hoặc làm phương tiện di chuyển trên nước.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546354286739329115/content.png?ex=6a9f7a27&is=6a9e28a7&hm=aa1ef516f0b22efd760abb87117dc2c50bcae5df73e6f9522d69606a21a5baa0&",
    },
    "twin_ice_dragon_dance_sofia": {
        "name": "Thủy Ma Pháp, Thượng Cấp: Nhảy nào, Băng Song long đối",
        "tier": "cao_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.175,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "guaranteed_freeze"},
                {"type": "multi_hit", "hit_count": 2},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Thủy Vu Nữ Sofia.",
        "effect": "Triệu hồi hai con rồng bằng băng vĩnh cửu phối hợp uốn lượn, tấn công dồn dập nhằm nghiền nát và đóng băng mục tiêu.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546357968101183628/content.png?ex=6a9f7d95&is=6a9e2c15&hm=8cbe63e0574d1beb75901b4ced5029d3abe958ebb655b9e5c69a5c53be070929&",
    },
    "ice_phoenix_sofia": {
        "name": "Thủy Ma Pháp, Vương Cấp: Phượng Hoàng Băng",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.24,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "guaranteed_freeze"},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Thủy Vu Nữ Sofia.",
        "effect": "Kiến tạo một đại sinh vật phượng hoàng làm bằng băng với luồng hàn khí tuyệt đối, mang sức mạnh đóng băng và hủy diệt cực cao.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1544470017154879518/image.png?ex=6a989f4a&is=6a974dca&hm=0265784488f6a7bf1852ebb92127c23249032b09aad02dfc0707afb075dbb0fc&=&format=webp&quality=lossless&width=701&height=1024",
    },
    "ice_prison_sofia": {
        "name": "Thủy Ma Pháp, Vương Cấp: Băng Ngục",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.16,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "stun_action", "turns": 1},
                {"type": "ignore_evade"},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Vu Nữ Sofia.",
        "effect": "Đóng băng mục tiêu ngay lập tức vào một khối băng kiên cố để phong tỏa hoàn toàn cử động (sát thương thấp nhưng khống chế tuyệt đối).",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546360147071467570/content.png?ex=6a9f7f9d&is=6a9e2e1d&hm=f7f8f90303cda84b5c4268a9651999a132ba299eddf5ba96a313d3c86af94b38&=&format=webp&quality=lossless&width=768&height=513",
    },
    "deep_sea_abyss": {
        "name": "Thủy Ma Pháp, Vương cấp: Biển Sâu Thăm Thẳm",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.18,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "blind_debuff", "value": 0.4},
            ],
        "activation": "Sử dụng ma pháp Tinh linh.",
        "effect": "Mô phỏng áp lực và môi trường nghẹt thở vùng biển sâu, nhấn chìm kẻ địch trong phạm vi và khiến chúng mất khả năng kháng cự.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546362026547220630/content.png?ex=6a9f815d&is=6a9e2fdd&hm=e61005dbf58254f709e095d5f8deac92c20094b11efa43efd71d364608ef20ce&",
    },
    "thousand_meter_depth": {
        "name": "Thủy Ma Pháp, Vương cấp: Độ Sâu Ngàn Mét",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.22,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block"},
                {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
            ],
        "activation": "Sử dụng ma pháp Tinh linh.",
        "effect": "Gia tăng áp suất nước lên mức nghẹt thở tương đương độ sâu 1000 mét dưới đáy biển, ép nát các cấu trúc vật lý của mục tiêu.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546365253741191199/content.png?ex=6a9f845e&is=6a9e32de&hm=d557d59144f57564ae352347244767eaa895ef2e9a6257b438536b2026dae9ee&=&format=webp&quality=lossless&width=960&height=1024",
    },
    "ice_dragon_swarm_sofia": {
        "name": "Thủy Ma Pháp, Siêu cấp: Băng Long Quần",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.125,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "guaranteed_freeze"},
                {"type": "multi_hit", "hit_count": 5},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Vu Nữ Sofia.",
        "effect": "Gọi ra cả một đàn rồng bằng băng lao thẳng vào quân địch, vừa gây sát thương va chạm vừa lan tỏa hiệu ứng đóng băng diện rộng.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546366486954647572/content.png?ex=6a9f8584&is=6a9e3404&hm=47c848d9968878668e98591bfbf68962eb6fdeaec09c572ef420793b92bc46be&",
    },
    "ice_wall_leonard": {
        "name": "Thủy Ma Pháp, Trung cấp: Tường Băng",
        "tier": "trung_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "self_shield", "value": 0.15},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Hoàng tử Leonard.",
        "effect": "Dựng lên một bức màng chắn bằng băng kiên cố chắn phía trước để phòng thủ trước các đòn tấn công vật lý hoặc ma pháp hệ khác.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546368034879316009/content.png?ex=6a9f86f5&is=6a9e3575&hm=87724f34ebbef218713a799b1b97eb5bceae1103b13c7534e08d7c26aa5c9f44&=&format=webp&quality=lossless&width=768&height=513",
    },
    "ice_spear_leonard": {
        "name": "Thủy Ma Pháp, Trung cấp: Giáo Băng",
        "tier": "trung_cap", "ready": True, "path_locked": True,
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.09,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block"},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Hoàng tử Leonard.",
        "effect": "Tạo ra ngọn giáo băng lớn có độ cứng cao, bắn đi với lực xuyên thấu mạnh để đâm thủng giáp kẻ địch.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546368814285983764/content.png?ex=6a9f87af&is=6a9e362f&hm=14db7968fde792c51c036f224f1e9e6df69e426260700511a0db77b050032aa3&=&format=webp&quality=lossless&width=768&height=513",
    },
    "ice_golem_undine": {
        "name": "Thủy Ma Pháp, Thánh cấp: Người Băng Khổng Lồ",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "summon_golem", "hp_percent_of_cap": 10.0, "atk_dmg_base": 0.14, "control_chance": 0.25},
            ],
        "activation": "Đồng bộ (Sync) với Thủy Đại Tinh Linh Undine (Dia).",
        "effect": "Tạo ra một hộ vệ khổng lồ (Golem) bằng băng có sức mạnh thể chất dũng mãnh và khả năng phòng ngự toàn diện ở cấp độ thảm họa.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546369580639985734/content.png?ex=6a9f8866&is=6a9e36e6&hm=0391b158cc627ad31600451c5a8c57a751d0e9a4e9482d65907a14bf7781a082&",
    },
    "water_prison_undine": {
        "name": "Thủy Ma Pháp, Vương cấp: Thuỷ Ngục",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.17,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "stun_action", "turns": 1},
            ],
        "activation": "Đồng bộ (Sync) với Thủy Đại Tinh Linh Undine (Dia).",
        "effect": "Giam cầm mục tiêu bên trong một bong bóng nước nén cực kỳ chắc chắn, cắt đứt hoàn toàn sự tiếp xúc với bên ngoài.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546372436004700202/content.png?ex=6a9f8b0e&is=6a9e398e&hm=615b29c7f5fe718fcb06f10bc3506ea1977c6b8600d17891dd97728f8173fe15&",
    },
    "hundred_ice_arrows_sofia": {
        "name": "Thủy Ma Pháp, Siêu cấp: Trăm Mũi Tên Băng",
        "tier": "sieu_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.12,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "bonus_freeze_chance", "chance": 0.12},
                {"type": "multi_hit", "hit_count": 6},
            ],
        "activation": "Đồng bộ (Sync) ma lực với Vu Nữ Sofia.",
        "effect": "Khởi tạo một trận mưa gồm hàng trăm mũi tên băng nhọn hoắt dội xuống liên tục từ trên không trung để quét sạch kẻ địch diện rộng.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546373667603349544/content.png?ex=6a9f8c34&is=6a9e3ab4&hm=f3a959cab5495003183428b13db504d7813b43e7e0660bacc43ccec09bdfd709&=&format=webp&quality=lossless&width=768&height=513",
    },
    "azure_sky_dragon_spirit_arm": {
        "name": "Thủy Ma Pháp, Vương cấp: Thanh Thiên Long",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "movement_buff", "multiplier": 2},
            ],
        "activation": "Thao túng ma pháp bằng Cánh Tay Tinh Linh.",
        "effect": "Tạo ra một con rồng nước mang sắc xanh trong vắt của bầu trời, có thể bay lượn với tốc độ cực nhanh và quỹ đạo linh hoạt nhờ cánh tay tinh linh điều phối.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546380010695164065/content.png?ex=6a9f921c&is=6a9e409c&hm=a1dab6c00baf32a64cae896e7f75bac33bbce65285267040a7c457d7f55f39e5&=&format=webp&quality=lossless&width=479&height=512",
    },
    "frost_house_spirit_arm": {
        "name": "Thủy Ma Pháp, Vương cấp: Ngôi Nhà Băng Giá",
        "tier": "vuong_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "ally",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "ally_shield", "value": 0.3},
            ],
        "activation": "Thao túng ma pháp bằng Cánh Tay Tinh Linh.",
        "effect": "Kiến tạo một công trình kiên cố hoàn toàn bằng băng bao bọc lấy đồng minh để phòng thủ tuyệt đối trước các đòn đánh hạng nặng.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546381960136495134/content.png?ex=6a9f93ed&is=6a9e426d&hm=7013ecc24238a564964716fd3e4907161091089f5273b3ded1fac943692f393c&",
    },
    "ice_barrier_undine_spirit_arm": {
        "name": "Thủy Ma Pháp, Thánh Cấp: Băng Kết Giới",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "team",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "team_shield", "value": 0.35},
                {"type": "counter_freeze", "chance": 0.3},
            ],
        "activation": "Đồng bộ với Undine kết hợp điều khiển bằng Cánh Tay Tinh Linh.",
        "effect": "Triển khai một màng chắn đóng băng tuyệt đối trên phạm vi cực rộng, bẻ gãy và đóng băng mọi đòn tấn công xâm nhập từ bên ngoài.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546383945623539742/content.png?ex=6a9f95c7&is=6a9e4447&hm=7414cd91309dff45e7a645c804dafb47c2e720cac618d248c5d6cf0b473e1a76&",
    },
    "water_jet_cutter_undine": {
        "name": "Thủy Ma Pháp, Thánh cấp: Thủy Phản Lực",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "single",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.31,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "range": "ranged",  # "melee" (<=MELEE_RANGE) | "ranged" (<=RANGED_RANGE) — tầm THẬT dùng ở Babel Tower (core/babel_tower.py::player_can_hit_mob()), phân loại theo chữ "activation"/"effect" ở trên.
        "special_effects": [
                {"type": "pierce_block", "absolute": True},
            ],
        "activation": "Đồng bộ với Undine kết hợp điều khiển bằng Cánh Tay Tinh Linh.",
        "effect": "Nén dòng nước với áp suất cực cao rồi bắn ra thành một tia nước phản lực siêu mảnh, có khả năng cắt đôi các vật liệu siêu cứng như Adamantine.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546385580093349919/content.png?ex=6a9f974c&is=6a9e45cc&hm=23eda0d4a435ef729639c09349b8e10a56b1486c5023c2808f2578cbfa628025&",
    },
    "mist_form_undine": {
        "name": "Thủy Ma Pháp, Thánh cấp: Hóa Sương Mù",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "guaranteed_evade"},
            ],
        "activation": "Đồng bộ với Undine kết hợp điều khiển bằng Cánh Tay Tinh Linh.",
        "effect": "Đồng hóa bản thân hoặc một vùng không gian lớn thành sương mù tinh linh, khiến mọi đòn tấn công vật lý đi xuyên qua mà không gây sát thương.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546386438894125096/content.png?ex=6a9f9819&is=6a9e4699&hm=623da92570ec36f05433518cf6e5bc6c55ea09897d417e57f3d922c950fb8d65&",
    },
    "comet_rain_undine": {
        "name": "Thủy Ma Pháp, Thánh cấp: Mưa Sao Chổi",
        "tier": "thanh_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.28,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "guaranteed_freeze"},
                {"type": "multi_hit", "hit_count": 5},
            ],
        "activation": "Đồng bộ với Undine kết hợp điều khiển bằng Cánh Tay Tinh Linh.",
        "effect": "Triệu hồi hàng loạt khối băng khổng lồ dội xuống từ tầng khí quyển như thiên thạch, san phẳng và đóng băng toàn bộ bề mặt chiến trường.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546388102652624936/content.png?ex=6a9f99a6&is=6a9e4826&hm=5761d65c1fb6857cf8325a593311f180342c1e5c0a36c91d8fa158505e6cb31f&",
    },
    "flowing_water_step_undine": {
        "name": "Thủy Ma Pháp, Thánh cấp: Hành Vân Lưu Thủy",
        "tier": "thanh_cap",
        "owners": [],
        "category": "hybrid", "elements": ["water"],
        "combat": False,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "self",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": None,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "evade_buff_self"},
                {"type": "counter_attack", "value": 0.5},
            ],
        "activation": "Đồng bộ với Undine kết hợp điều khiển bằng Cánh Tay Tinh Linh.",
        "effect": "Bộ pháp chiến đấu tối cao, giúp cơ thể uyển chuyển, mượt mà như nước chảy mây trôi để hóa giải hoàn toàn lực tác động và liên tục phản công.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546389308158771220/content.png?ex=6a9f9ac5&is=6a9e4945&hm=abf2908de4681f798a5e59139b60b9292c2dcf9d3b846d9328062fc9fdafd534&",
    },
    "cocytus_world_hell_ira": {
        "name": "Thủy Ma Pháp, Thần Cấp: Địa Ngục Thế Giới Cocytus",
        "tier": "than_cap",
        "owners": [],
        "category": "divine", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.47,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "stun_action", "turns": 1},
                {"type": "dot", "ticks": 5},
                {"type": "ignore_range"},
            ],
        "activation": "Tiêu hao thuộc tính Thần tính (Divinity) mượn từ Nữ thần Vận Mệnh Ira.",
        "effect": "Biến đổi toàn bộ khu vực hoặc thế giới thành địa ngục băng giá Cocytus, đóng băng tất cả ma lực, không gian và các khái niệm thông thường.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546391558654529556/content.png?ex=6a9f9cde&is=6a9e4b5e&hm=4540aab792611e9c24b3a3a029d4ae59a99bc6e7edd2a2ee16b9bfa5e143a1c6&",
    },
    "time_freeze_ira": {
        "name": "Thủy Mệnh Ma Pháp, Thần Cấp: Ngưng Đọng Thời Gian",
        "tier": "than_cap",
        "owners": [],
        "category": "divine", "elements": ["fate"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "activation": "Tiêu hao thuộc tính Thần tính (Divinity) mượn từ Nữ thần Vận Mệnh Ira.",
        "effect": "Sự kết hợp tối thượng giữa Thủy và Vận Mệnh Ma Pháp để đóng băng dòng chảy của thời gian, khiến mọi sinh vật và vật chất đứng yên tuyệt đối.",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1546393456258322502/content.png?ex=6a9f9ea2&is=6a9e4d22&hm=3b78ed88f42c770c4d9e2bce68dd976d4f148c94850901ffb6ea6850caff75f3&",
    },
    "sleeping_blizzard_undine": {
        "name": "Thủy Mệnh Ma Pháp, Bán Thần Cấp: Bão Tuyết Mê Ngủ",
        "tier": "ban_than_cap",
        "owners": [],
        "category": "magic", "elements": ["water"],
        "combat": True,  # True = chiến đấu (cần target, hiện Trúng Đích), False = hỗ trợ/phi chiến đấu
        "target_mode": "aoe",  # "single" | "aoe" | "self" | "ally" | "team"
        "dmg_base": 0.35,  # % trần HP mục tiêu, độc lập theo skill (None = không gây dmg trực tiếp)
        "special_effects": [
                {"type": "stun_action", "turns": 1},
                {"type": "dot", "ticks": 3},
            ],
        "activation": "Đồng bộ (Sync) với Thủy Đại Tinh Linh Undine (Dia).",
        "effect": "Trận bão tuyết mang ma pháp trạng thái cực mạnh, ép tất cả sinh vật trong vùng ảnh hưởng rơi vào giấc ngủ vĩnh hằng cùng lúc với quá trình đóng băng cơ thể.",
        "image_url": "https://media.discordapp.net/attachments/1517544848918450191/1546394409984200784/content.png?ex=6a9f9f85&is=6a9e4e05&hm=51f5d274f36697a779553c513608eb1c95dc2049cd3aa11680b367e874f1ce20&=&format=webp&quality=lossless",
    },
    # ---- 🔮 Ma Thuật Sơ Cấp: Phong Đao + Thạch Đạn — định nghĩa NGAY trong data nguyên tố (trước nằm ở data/magic_path.py).
    # path_locked: không tự cấp theo Nguyên Tố, chỉ mở khi luyện tới mốc niệm được (core/magic_path.py::grant_skill).
    "wind_blade_basic": {
        "name": "Phong Ma Pháp Sơ Cấp: Phong Đao", "tier": "so_cap", "owners": [],
        "category": "magic", "elements": ["wind"], "combat": True,
        "target_mode": "single", "dmg_base": 0.04, "range": "ranged",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "activation": "Niệm chú ngắn hoặc vô niệm cấp thấp.",
        "effect": "Hai lưỡi gió mỏng liên tiếp cứa vào mục tiêu.",
        "image_url": "", "path_locked": True,
    },
    "earth_bullet_basic": {
        "name": "Thổ Ma Pháp Sơ Cấp: Thạch Đạn", "tier": "so_cap", "owners": [],
        "category": "magic", "elements": ["earth"], "combat": True,
        "target_mode": "single", "dmg_base": 0.05, "range": "ranged",
        "special_effects": [],
        "activation": "Niệm chú ngắn hoặc vô niệm cấp thấp.",
        "effect": "Nặn một viên đá từ đất rồi bắn thẳng vào mục tiêu.",
        "image_url": "", "path_locked": True,
    },
}


# ---------------------------------------------------------------
# NĂNG LỰC KHÔNG CÓ TÊN RIÊNG — xem GHI CHÚ QUAN TRỌNG ở docstring đầu file.
# KHÔNG có "name" trong ngoặc vuông để gõ /kynang — chỉ có `description` (mô tả thay
# thế cho tên), CHƯA dùng được qua /kynang cho tới khi được đặt tên thật. Giữ nguyên
# `category`/`element`/`activation`/`effect`/`owners`/`image_url` giống PERSONAL_SKILLS
# để khi có tên thật chỉ cần CẮT nguyên block sang PERSONAL_SKILLS (thêm "name" + đổi
# key sang snake_case), KHÔNG cần viết lại data.
# ---------------------------------------------------------------
UNNAMED_ABILITIES: list[dict] = [
    {
        "description": "Luồng bá khí màu cam bao bọc cơ thể",
        "owners": [],
        "category": "hybrid", "elements": [],
        "activation": "Tự động toả ra bao phủ cơ thể khi lâm trận.",
        "effect": "Phản đòn và vô hiệu hoá hoàn toàn các đòn tấn công vật lý cận chiến.",
        "image_url": "",
    },
    {
        "description": "Chùm tia lửa khổng lồ từ miệng",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "activation": "Há miệng phun thẳng chùm tia lửa.",
        "effect": "Quy mô sát thương vượt trên cả Vương Cấp Ma Pháp.",
        "image_url": "",
    },
    {
        "description": "Đòn giậm chân gây địa chấn",
        "owners": [],
        "category": "physical", "elements": [],
        "activation": "Giậm chân xuống đất bằng toàn bộ trọng lượng cơ thể khổng lồ.",
        "effect": "Tạo chấn động và trận động đất lớn làm lật nhào mặt đất xung quanh.",
        "image_url": "",
    },
    {
        "description": "Chặn Thiên Thạch (Rơi Mặt Trăng) bằng thân mình",
        "owners": [],
        "category": "physical", "elements": [],
        "activation": "Lao thẳng người lên không trung, dùng phần đầu/khuôn mặt khổng lồ đón đỡ.",
        "effect": "Chặn đứng hoàn toàn đòn kéo mặt trăng rơi xuống hành tinh, bảo vệ lục địa khỏi huỷ diệt.",
        "image_url": "",
    },
    {
        "description": "Lốc xoáy lửa phối hợp Hoả/Phong Tinh Linh Ngữ",
        "owners": [],
        "category": "magic", "elements": ["fire"],
        "activation": "Hét lớn bằng Tinh Linh Ngữ ra lệnh cho Hoả Tinh Linh và Phong Tinh Linh phối hợp.",
        "effect": "Cơn lốc xoáy bằng lửa khổng lồ bao quanh, thổi bay/thiêu rụi mọi ma pháp cản trở tầm nhìn xung quanh.",
        "image_url": "",
    },
    {
        "description": "Phép bảo vệ phòng thủ vật lý",
        "owners": [],
        "category": "magic", "elements": [],
        "activation": "Thi triển hỗ trợ lên đồng đội.",
        "effect": "Tạo lớp bảo vệ giúp giảm/chặn sát thương vật lý cho người được ban phép.",
        "image_url": "",
    },
    {
        "description": "Phép hỗ trợ tăng cường tấn công & sức mạnh ma thuật",
        "owners": [],
        "category": "magic", "elements": [],
        "activation": "Thi triển hỗ trợ (buff) lên đồng đội.",
        "effect": "Tăng cường khả năng tấn công và sức mạnh ma thuật cho đồng đội.",
        "image_url": "",
    },
]


def get_skill_by_name(name: str) -> tuple[str, dict] | None:
    """Tra 1 Kỹ Năng theo ĐÚNG tên hiển thị (khớp chính xác, KHÔNG phân biệt hoa/thường,
    tự bỏ khoảng trắng thừa hai đầu) — trả về (key, data), None nếu không khớp."""
    target = name.strip().lower()
    for key, data in PERSONAL_SKILLS.items():
        if data["name"].strip().lower() == target:
            return key, data
    return None


def skills_by_category(category: str) -> list[tuple[str, dict]]:
    """Toàn bộ Kỹ Năng thuộc 1 category, sắp theo tên hiển thị — dùng ở /kynang_list."""
    entries = [(k, v) for k, v in PERSONAL_SKILLS.items() if v["category"] == category]
    return sorted(entries, key=lambda item: item[1]["name"])


def is_combat_skill(data: dict) -> bool:
    """True nếu Kỹ Năng này THI TRIỂN LÊN 1 mục tiêu mang tính chiến đấu (gây sát
    thương/khống chế đối phương) — cần `target` bắt buộc và hiện đủ 3 embed (Kích
    Hoạt/Hiệu Ứng/Trúng Đích) ở `/kynang`, xem cogs/personal_skills.py::kynang().

    False = Kỹ Năng hỗ trợ/phi chiến đấu (di chuyển, ẩn nấp, hồi phục, buff, do
    thám, biến hình, dịch chuyển...) — KHÔNG có khái niệm "gây sát thương lên mục
    tiêu", `target` optional, chỉ hiện 2 embed (Kích Hoạt/Hiệu Ứng), KHÔNG có embed
    Trúng Đích/thanh Sinh Mệnh Tuần.

    Đọc thẳng field `"combat"` đã gắn cho MỌI entry trong PERSONAL_SKILLS (xem từng
    entry) — mặc định True (an toàn, coi là combat) nếu entry NÀO đó lỡ thiếu field
    này (không nên xảy ra với data hợp lệ, nhưng tránh crash /kynang nếu quên gắn
    lúc thêm skill mới)."""
    return bool(data.get("combat", True))


# ===================================================================
# 🔮 MA THUẬT SƠ CẤP (Con Đường Ma Thuật) — nạp 5 Skill mới: Thủy Đạn, Phong Đao, Thạch Đạn, Trị Liệu Sơ Cấp,
# Giải Độc Sơ Cấp. (Hoả Cầu dùng entry "fireball" có sẵn ở trên.)
#   - Cờ "path_locked": True (khai báo trong data/magic_path.py::S1_PERSONAL_SKILLS) -> cogs/personal_skills.py
#     KHÔNG tự cấp theo Nguyên Tố; chỉ mở khi luyện tới mốc niệm được (core/magic_path.py::grant_skill).
#   - setdefault: không bao giờ ghi đè entry cùng key đã có. data/magic_path.py chỉ import data.sword_path nên
#     KHÔNG vòng import. Đặt CUỐI file để mọi hàm tra PERSONAL_SKILLS (tra động lúc gọi) đều thấy skill mới.
# ===================================================================
from data import magic_path as _mp   # noqa: E402

for _k, _v in _mp.S1_PERSONAL_SKILLS.items():
    PERSONAL_SKILLS.setdefault(_k, _v)

# 🔮 Skill Sơ Cấp mang cờ "ready": True (đã có logic) trong PERSONAL_SKILLS -> tự thêm vào danh sách phép luyện (S1_SPELLS).
# Skill KHÔNG có cờ thì không hiện ở trang luyện. Xem data/magic_path.py::register_ready_spells.
_mp.register_ready_spells(PERSONAL_SKILLS)


# ===================================================================
# ✨ MA THUẬT TRUNG CẤP (Cấp 2) — nạp 4 Skill tấn công mới: Hoả Pháo, Thủy Pháo, Phong Nhận, Nham Đạn Pháo (mỗi nguyên tố
# đã có của Cấp 1 một phép, đồng bộ ELEMENT_DISPLAY_NAMES). Trị Liệu/Giải Độc Trung Cấp KHÔNG có entry mới: giữ nguyên
# "basic_healing"/"basic_detox", chỉ nâng khả năng qua data/magic_path.py::support_caps / skill_view.
#   - path_locked: không tự cấp theo Nguyên Tố; chỉ mở khi luyện tới mốc niệm được (core/magic_path.py::grant_skill).
#   - Skill "trung_cap" magic có cờ "ready": True tự vào danh sách luyện Cấp 2 (register_ready_spells2), y như Cấp 1.
# ===================================================================
for _k, _v in _mp.S2_PERSONAL_SKILLS.items():
    PERSONAL_SKILLS.setdefault(_k, _v)

_mp.register_ready_spells2(PERSONAL_SKILLS)
