"""Kho lưu trữ toàn bộ các URL ảnh (Assets) của bot."""

# ==========================================
# 1. DUNGEON ASSETS
# ==========================================
URL_DUNGEON_ENTRY = "https://cdn.discordapp.com/attachments/1360112307962904720/1425365643183525951/dungeon_entry.png?ex=6a475333&is=6a4601b3&hm=1805fe62983ea1f7b64fcaa9e48783638446285c29439a92d6ed27c723b960a7&"

DUNGEON_FLOORS = {
    1: "https://cdn.discordapp.com/attachments/1360112307962904720/1425846251030843423/Leviathan_Dungeon_floor1.png?ex=6a47188d&is=6a45c70d&hm=06a5a13d05d7e3a23718be3335284d2db424ff8843d0ed6d7ccff5a9d87632f5&",
    2: "https://cdn.discordapp.com/attachments/1360112307962904720/1425366585211883550/Leviathan_Dungeon_floor2.png?ex=6a475413&is=6a460293&hm=946817f83803b96abf9d8ef536a893fa72127fba31e92e47d87bf4fb977d6aad&",
    3: "https://cdn.discordapp.com/attachments/1374385379192344747/1425359775385911390/Leviathan_Dungeon_floor3.png?ex=6a474dbc&is=6a45fc3c&hm=aacc478b921ad35cf6ff1b8d50ad09a00df844333966667cda3ee1163c06fea6&",
    4: "https://cdn.discordapp.com/attachments/1374385379192344747/1425360277561544734/Leviathan_Dungeon_floor4.png?ex=6a474e34&is=6a45fcb4&hm=4a62c65c6c28d86a280dff7a93c05614d9a80d048a25a46544bf274d4dcbc778&",
    5: "https://cdn.discordapp.com/attachments/1374385379192344747/1425360469589491763/Leviathan_Dungeon_floor5.png?ex=6a474e61&is=6a45fce1&hm=1d043426b32e2e69be83051ed5abca466db6dc6dc77329415698ce22ef555c80&"
}

# Thư mục chứa TOÀN BỘ file mp3 nhạc chờ (kho nhạc chung) — bot sẽ RANDOM chọn 1 bài
# bất kỳ trong thư mục này mỗi khi vào Tầng mới / bắt đầu Dungeon, KHÔNG phân biệt
# đang ở Tầng số mấy. Cứ bỏ thêm file .mp3 vào thư mục là tự động được random tới,
# không cần khai báo tên file ở đâu khác. Bot tự đọc độ dài từng bài để đồng bộ
# thanh loading, không cần gõ tay số giây.
DUNGEON_MUSIC_FOLDER = "assets/music"

# Thời gian chờ MẶC ĐỊNH (giây) khi thư mục nhạc rỗng/không tồn tại, hoặc file mp3
# random trúng không đọc được — cố định 60 giây (1 phút).
DUNGEON_DEFAULT_LOADING_SECONDS = 60

# ==========================================
# 2. IDENTITY ASSETS (Idle, Attack, Evade, Block)
# ==========================================
# Solemn Lament
ID_SOLEMN_IDLE   = "https://cdn.discordapp.com/attachments/1360112307505467421/1423673104533553212/solemn_idle.gif?ex=6a4670e6&is=6a451f66&hm=d2152303f01a95f80550ebcf3bb300c6b4227a6abfcc4fa7c39fe5b568ada5a9&"
ID_SOLEMN_ATK    = "https://cdn.discordapp.com/attachments/1374385379192344747/1423688432944676957/solemn_attack.gif?ex=6a4727ed&is=6a45d66d&hm=31707baf70cbf40e7c6a2ee5bc216ea1bfb06d50b4666d15c05dbf30944b8064&"
ID_SOLEMN_EVD    = "https://cdn.discordapp.com/attachments/1374385379192344747/1423688924919894287/solemn_evade.png?ex=6a4879e2&is=6a472862&hm=a081c53ce023b5d596207dc97f3d6bdfb6f152f1b17ad2369e43e1c9b4878245&"

# Ardor Blossom
ID_ARDOR_IDLE    = "https://cdn.discordapp.com/attachments/1360112307505467421/1423685967054639205/adour_idle.gif?ex=6a4725a1&is=6a45d421&hm=648924309a96d0a88809a1d8bd56c5eb4e0d536b1c8376ceec5848ad8a3be5fa&"
ID_ARDOR_ATK     = "https://cdn.discordapp.com/attachments/1360112307505467421/1423686156427595949/adour_attack.gif?ex=6a4725ce&is=6a45d44e&hm=405df4ecb527164f1d856d8c27638e1e01fc051686aaa82700753391c5d958fe&"
ID_ARDOR_EVD     = "https://cdn.discordapp.com/attachments/1360112307962904720/1423694114892943420/adour_attack.gif?ex=6a472d37&is=6a45dbb7&hm=6c2c97dbd84c31289f17440b458307520784b7fef2002932da443920a5b138d9&"

# Ardor Blossom — Trạng Thái ĂN MÒN (Corrosion): "Ardor Blossom Star"
# NOTE (fixed 2026-07-17): các link cũ trỏ vào path PHẲNG (vd "/images/Ardor_Blossom_Star_Faust_Idle_Sprite.png")
# không tồn tại trên wiki.gg (MediaWiki chỉ phục vụ ảnh qua path /images/thumb/<file>/<width>px-<file>?<hash>).
# Đã tra lại đúng tên file thật (có tiền tố "LCE_E.G.O_") qua Category:Faust_Identity_Battle_Sprites.
EGO_ARDOR_BLOSSOM_STAR       = "https://limbuscompany.wiki.gg/images/thumb/E.G.O_Ardor_Blossom_Star_Faust_Teaser.png/1280px-E.G.O_Ardor_Blossom_Star_Faust_Teaser.png?c14cb5"
ID_ARDOR_CORROSION_IDLE_ANIM = "https://limbuscompany.wiki.gg/images/thumb/Corrosion_Ardor_Blossom_Star_Faust_Idle_Animation.gif/800px-Corrosion_Ardor_Blossom_Star_Faust_Idle_Animation.gif?1b816b"
ID_ARDOR_CORROSION_SPRITE    = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Idle_Sprite.png/300px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Idle_Sprite.png?4e006b"
ID_ARDOR_CORROSION_ATK       = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Hurt_Sprite.png/280px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Hurt_Sprite.png?325d40"
ID_ARDOR_CORROSION_EVD       = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Moving_Sprite.png/395px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Moving_Sprite.png?97d986"
# "Clashing_Sprite" không tồn tại trong game gốc — ảnh Block/Guard đúng tên là "Guard_Sprite".
ID_ARDOR_CORROSION_BLK       = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Guard_Sprite.png/321px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Guard_Sprite.png?bfa87b"
# Ảnh dùng khi đang Ăn Mòn mà tung đòn Tụ Lực (/focus) — dùng sprite "Wings" (tư thế đặc biệt riêng)
ID_ARDOR_CORROSION_FOCUS     = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Wings_Moving_Sprite.png/558px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Wings_Moving_Sprite.png?2f9d45"
# Ảnh riêng khi dùng Skill Ăn Mòn thật qua /skill (Ardor Blossom Star) — dùng chung idle animation Corrosion
EGO_ARDOR_BLOSSOM_STAR_SKILL = "https://limbuscompany.wiki.gg/images/thumb/Corrosion_Ardor_Blossom_Star_Faust_Idle_Animation.gif/500px-Corrosion_Ardor_Blossom_Star_Faust_Idle_Animation.gif?1b816b"
# Ảnh riêng cho Skill 1 "E.G.O - A.B.S. Activation" (lúc CHƯA Ăn Mòn) của Ardor Blossom
ID_ARDOR_ABS_ACTIVATION_SKILL = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_1.gif/455px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_1.gif?ec358c"

# Heishou Pack Adept
ID_HEISHOU_IDLE  = "https://cdn.discordapp.com/attachments/1360112307505467421/1423680489297809469/mao_idle.gif?ex=6a472087&is=6a45cf07&hm=303ec366e68849564fc5e2eb9f58a59537142e78f7a3fb8c88baca337649669e&"
ID_HEISHOU_ATK   = "https://cdn.discordapp.com/attachments/1360112307505467421/1423681930687287367/mao_attack.gif?ex=6a4721df&is=6a45d05f&hm=830eb22ae1d77d4419862578c836dbb763660e9f3b586fe58342973cfa939478&"
ID_HEISHOU_EVD   = "https://cdn.discordapp.com/attachments/1360112307505467421/1423681608086458523/mao_evade.png?ex=6a472192&is=6a45d012&hm=d39fc0d5c385f68fdc4ba5f82feb923d27e3fa6442301f708b119f88092af7c0&"

# Talisman
ID_TALISMAN_IDLE = "https://cdn.discordapp.com/attachments/1360112307962904720/1423691614991155210/talisman_idle.gif?ex=6a472ae3&is=6a45d963&hm=6eae8fb23d5e4f07641ef07fae86db9c6685bc09aa79ec59e299bc01a7b6af78&"
ID_TALISMAN_ATK  = "https://cdn.discordapp.com/attachments/1360112307962904720/1423693712692875446/talisman_attack.gif?ex=6a472cd8&is=6a45db58&hm=d681ee3f2e5d323db53807ae4642401123f31bfbd6763bb66782e301a3cff03a&"
ID_TALISMAN_EVD  = "https://cdn.discordapp.com/attachments/1360112307962904720/1423693898277982323/talisman_attack.gif?ex=6a472d04&is=6a45db84&hm=6c0da787df0b1f94b20cfe06d549e3309c4e0b296d0ee6a6e49f1e6f32315870&"

# Butler
ID_BUTLER_IDLE   = "https://cdn.discordapp.com/attachments/1360112307962904720/1423697778386800792/butler_idle.gif?ex=6a4730a1&is=6a45df21&hm=6f553c790ff50c6c07f85987b59d2c302573743b84bb5183a998f87ac9e4e9f7&"
ID_BUTLER_ATK    = "https://cdn.discordapp.com/attachments/1360112307962904720/1423699557711351820/butler_attack.gif?ex=6a473249&is=6a45e0c9&hm=55745b3bcf2d3d0a40422f1012daac5fdacc8c384bc24da5a8a22b5d376c67a2&"
ID_BUTLER_EVD    = "https://media.discordapp.net/attachments/1360112307962904720/1423705818443808899/butler_evade.png?ex=6a47381e&is=6a45e69e&hm=e8fc802c4a890bddc054b1d66a32a0fc796fa193140b1189b63bb268c83dde29&=&format=webp&quality=lossless&width=310&height=550"
ID_BUTLER_BLK    = ID_BUTLER_EVD  # Dùng chung với Evade

# Contempt AWE
ID_CONTEMPT_IDLE = "https://cdn.discordapp.com/attachments/1360112307962904720/1423704414408937472/contempt_idle.gif?ex=6a4736cf&is=6a45e54f&hm=bb8b4bf9bc059ac6d591d63e08dab9477b033e15e2dbcd1acf9686d49b2e932f&"
ID_CONTEMPT_ATK  = "https://cdn.discordapp.com/attachments/1360112307962904720/1423705332353335326/contempt_attack.png?ex=6a4737aa&is=6a45e62a&hm=765f96b39c229ade0992656497c5aecb6b5f485c949319f52d3590e89932d2e8&"
ID_CONTEMPT_EVD  = "https://cdn.discordapp.com/attachments/1360112307962904720/1423705544870330460/contempt_evade.png?ex=6a4737dd&is=6a45e65d&hm=d7ee496bad907d045a61e106cf2a43c9cbd41e2d3e68fbd7c528f8703f93c963&"

# Priest
ID_PRIEST_IDLE   = "https://cdn.discordapp.com/attachments/1360112307962904720/1423706124519084032/priest_idle.gif?ex=6a473867&is=6a45e6e7&hm=ce428039d866c50d131291d2e5b1d431e6fc1f487bbd78aecc51b3d65e09f331&"
ID_PRIEST_ATK    = "https://media.discordapp.net/attachments/1360112307962904720/1423706919943536864/priest_attack.png?ex=6a473924&is=6a45e7a4&hm=2d26558454add29ad25251f22eb78405cc13e242f85ccdbddb258332c39c915a&=&format=webp&quality=lossless&width=636&height=613"
ID_PRIEST_EVD    = "https://cdn.discordapp.com/attachments/1360112307962904720/1423707142313082960/priest_evade.png?ex=6a473959&is=6a45e7d9&hm=f2990f85d28bf0f6c29d6dae14c376ac4bf4da5c4e3840eefe9ef2acbee35597&"

# Priest — Bộ ảnh SKILL GỐC (Giai đoạn 1: "Bloodied Hand" mặc định) lấy từ wiki gốc
# (Category:Gregor Battle Animations). Trước đây help/egos lỡ dùng nhầm ảnh bản "III" cho cả
# giai đoạn 1 — nay tách riêng đúng theo từng giai đoạn.
ID_PRIEST_BASE_SKILL1 = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_Skill_1.gif"
ID_PRIEST_BASE_SKILL2 = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_Skill_2.gif"
ID_PRIEST_BASE_SKILL3 = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_Skill_3.gif"

# Priest — Giai đoạn 2: "Bloodied Hand II" (HP <= 50%). Wiki gốc không có bộ Skill riêng cho
# giai đoạn này (chỉ đổi ảnh đại diện/Idle) — Skill hiển thị vẫn dùng bộ ảnh gốc ở trên.
ID_PRIEST_II_IDLE = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_II_Idle_Animation.gif"

# Priest — Giai đoạn 3: "Bloodied Hand III" (HP <= 20%) — đổi cả ảnh đại diện lẫn toàn bộ
# animation Skill (tay nhuốm máu, đeo mặt nạ The Priest, gậy mọc roi da máu đông cứng).
ID_PRIEST_III_IDLE   = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_III_Idle_Animation.gif"
ID_PRIEST_III_SKILL1_FULL = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_III_Skill_1.gif"
ID_PRIEST_III_SKILL2_FULL = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_III_Skill_2.gif"

# Sancho
ID_SANCHO_IDLE   = "https://cdn.discordapp.com/attachments/1360112307505467421/1424311661077991495/sancho_idle.gif?ex=6a47721a&is=6a46209a&hm=d80fd9a1a7f2ce4de3fa5f433a93d7b967503dd550cb7d1d0f4b03a45f7675f2&"
ID_SANCHO_ATK    = "https://cdn.discordapp.com/attachments/1374385379192344747/1425359440026013777/sancho_attack.png?ex=6a489eec&is=6a474d6c&hm=e97bc3e0648310a61a4d8f08fc487dd54241c4a7264eee29ffab69234f8dda7c&"
ID_SANCHO_SEC_ATK= "https://cdn.discordapp.com/attachments/1373996577856688228/1376213417035305040/about-a-certain-2nd-kindred-and-a-hunter-of-books-discussion-v0-klthfbe2uqwd1.png?ex=6a4725df&is=6a45d45f&hm=dadb1c46287c1ebeb1ab15219f1f4485f1f197eca1a7abd967062b7a8c098b58&"
ID_SANCHO_EVD    = "https://cdn.discordapp.com/attachments/1373996577856688228/1376204695739043930/Sancho_1.png?ex=6a471dc0&is=6a45cc40&hm=7eab35a27012f5dd22e85e1d72f7c9e167d7c564549fb9421b0d51c082281a73&"
ID_SANCHO_BLK    = "https://cdn.discordapp.com/attachments/1360112307505467421/1424311721979416576/sancho_aura.png?ex=6a477228&is=6a4620a8&hm=0e73bd434ebb0873328993c95736f7968efa856139c5cff7d99f10fd44113ea3&"

# ==========================================
# 3. E.G.O ASSETS
# ==========================================
EGO_SANCHO       = "https://limbuscompany.wiki.gg/images/The_Manager_of_La_Manchaland_Don_Quixote_Full_Uptied.png?1e93cb"
# ĐÃ ĐỔI theo yêu cầu (link Tenor gốc là link TRANG xem, không phải ảnh trực tiếp ->
# đã lấy đúng link CDN media1.tenor.com thật để nhúng được vào embed Discord).
EGO_HEISHOU      = "https://media1.tenor.com/m/qthcksQ2oTIAAAAd/faust-limbus-company.gif"
EGO_BUTLER       = "https://limbuscompany.wiki.gg/images/Wuthering_Heights_Chief_Butler_Outis_Full_Uptied.png?395c45"

# EGO: Solemn Lament
EGO_SOLEMN_LAMENT = "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Full_Uptied.png?741d31"

# EGO: Talisman
EGO_TALISMAN     = "https://limbuscompany.wiki.gg/images/Lobotomy_E.G.O_Red_Sheet_Sinclair_Full_Uptied.png?31f3cd"

# EGO: Priest
EGO_PRIEST                = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_Full_Uptied.png?3e8cb6"
ID_PRIEST_SKILL1           = "https://limbuscompany.wiki.gg/images/The_Priest_of_La_Manchaland_Gregor_III_Skill_1.gif"
ID_PRIEST_SKILL3           = "https://limbuscompany.wiki.gg/images/thumb/The_Priest_of_La_Manchaland_Gregor_III_Skill_3.gif/1920px-The_Priest_of_La_Manchaland_Gregor_III_Skill_3.gif?d92418"

# EGO: Contempt AWE
EGO_CONTEMPT_AWE           = "https://limbuscompany.wiki.gg/images/N_Corp._E.G.O_Contempt%2C_Awe_Ry%C5%8Dsh%C5%AB_Full_Uptied.png?e7736e"
ID_CONTEMPT_SKILL1         = "https://limbuscompany.wiki.gg/images/thumb/N_Corp._E.G.O_Contempt%2C_Awe_Ry%C5%8Dsh%C5%AB_Skill_2.gif/1920px-N_Corp._E.G.O_Contempt%2C_Awe_Ry%C5%8Dsh%C5%AB_Skill_2.gif?8dcd0c"
ID_CONTEMPT_SKILL2         = "https://limbuscompany.wiki.gg/images/thumb/N_Corp._E.G.O_Contempt%2C_Awe_Ry%C5%8Dsh%C5%AB_Skill_3.gif/1920px-N_Corp._E.G.O_Contempt%2C_Awe_Ry%C5%8Dsh%C5%AB_Skill_3.gif?da7650"

# Skill ảnh riêng (lúc dùng /skill thường): Solemn Lament
ID_SOLEMN_SKILL1 = "https://limbuscompany.wiki.gg/images/thumb/Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Skill_2.gif/645px-Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Skill_2.gif?e9537c"
ID_SOLEMN_SKILL2 = "https://limbuscompany.wiki.gg/images/thumb/Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Skill_3.gif/525px-Lobotomy_E.G.O_Solemn_Lament_Yi_Sang_Skill_3.gif?bb93a1"

# Skill ảnh riêng: Ardor Blossom + ảnh EGO riêng lúc Sanity DƯƠNG (chưa Ăn Mòn)
ID_ARDOR_SKILL1 = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_2.gif/1375px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_2.gif?b48f04"
ID_ARDOR_SKILL2 = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_3.gif/727px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Skill_3.gif?5550fe"
# CHƯA xác minh được link "Full Uptied" của Ardor Blossom qua tra cứu category — TODO: cần
# tra riêng trang Identity (không nằm trong Category:Faust_Battle_Animations). Tạm giữ ảnh Idle
# animation dạng thumb hợp lệ để KHÔNG bị 404 thay vì flat-link chắc chắn hỏng như cũ.
EGO_ARDOR_BLOSSOM_STAR_NORMAL = "https://limbuscompany.wiki.gg/images/thumb/LCE_E.G.O_Ardor_Blossom_Star_Faust_Idle_Animation.gif/275px-LCE_E.G.O_Ardor_Blossom_Star_Faust_Idle_Animation.gif?f459bf"

# Skill ảnh riêng: Heishou Pack Adept
ID_HEISHOU_SKILL1 = "https://limbuscompany.wiki.gg/images/thumb/Heishou_Pack_-_Mao_Branch_Adept_Faust_Skill_1.gif/1920px-Heishou_Pack_-_Mao_Branch_Adept_Faust_Skill_1.gif?55ad6d"

# Skill ảnh riêng: Talisman
ID_TALISMAN_SKILL1 = "https://limbuscompany.wiki.gg/images/thumb/Lobotomy_E.G.O_Red_Sheet_Sinclair_Skill_1.gif/795px-Lobotomy_E.G.O_Red_Sheet_Sinclair_Skill_1.gif?be152b"
ID_TALISMAN_SKILL2 = "https://limbuscompany.wiki.gg/images/thumb/Lobotomy_E.G.O_Red_Sheet_Sinclair_Skill_3.gif/855px-Lobotomy_E.G.O_Red_Sheet_Sinclair_Skill_3.gif?530275"

# Skill ảnh riêng: Butler
ID_BUTLER_SKILL1 = "https://limbuscompany.wiki.gg/images/thumb/Wuthering_Heights_Chief_Butler_Outis_Skill_1.gif/120px-Wuthering_Heights_Chief_Butler_Outis_Skill_1.gif?fe9517"
ID_BUTLER_SKILL2 = "https://limbuscompany.wiki.gg/images/Wuthering_Heights_Chief_Butler_Outis_Skill_3.gif"

# Skill ảnh riêng: Sancho
ID_SANCHO_SKILL1 = "https://limbuscompany.wiki.gg/images/The_Manager_of_La_Manchaland_Don_Quixote_Skill_2.gif"
ID_SANCHO_SKILL2 = "https://limbuscompany.wiki.gg/images/The_Manager_of_La_Manchaland_Don_Quixote_Skill_1.gif"
ID_SANCHO_SKILL3 = "https://limbuscompany.wiki.gg/images/Sancho_La_Aventura_Ha_Terminado.gif"

# --- Ảnh riêng cho biến thể HARDBLOOD (nội tại tích lũy 0->10->20->30 của Sancho) ---
# Tên file lấy đúng theo Category:Don Quixote Battle Animations trên wiki gốc:
# "...Skill 1 Enhanced.gif" / "...Skill 2 Enhanced.gif" / "...Skill Clashable Counter Enchanced.gif"
# (chữ "Enchanced" đúng là lỗi chính tả CỦA WIKI GỐC, không phải lỗi gõ ở đây — giữ nguyên).
ID_SANCHO_SKILL1_HARDBLOOD = "https://limbuscompany.wiki.gg/images/The_Manager_of_La_Manchaland_Don_Quixote_Skill_1_Enhanced.gif"
ID_SANCHO_SKILL2_HARDBLOOD = "https://limbuscompany.wiki.gg/images/The_Manager_of_La_Manchaland_Don_Quixote_Skill_2_Enhanced.gif"
ID_SANCHO_SKILL3_HARDBLOOD = "https://limbuscompany.wiki.gg/images/The_Manager_of_La_Manchaland_Don_Quixote_Skill_Clashable_Counter_Enchanced.gif"
# ---------------------------------------------------------------
# GACHA FX — copy đoạn này vào cuối data/assets.py (hoặc import riêng và
# gộp vào module assets nếu bạn không muốn 1 file assets.py quá dài).
#
# Đặt 13 file ảnh trong thư mục data/gacha_fx/ (đã đóng gói kèm theo) — dùng
# LOCAL PATH thay vì URL Discord CDN, vì link CDN có tham số ex=/is=/hm= sẽ
# HẾT HẠN sau một thời gian (giống cảnh báo TODO đã có sẵn trong
# data/gacha_banners.py của bạn). Ảnh sẽ được gửi qua discord.File +
# embed.set_image(url="attachment://<tên_file>") ở core/gacha_reveal.py /
# cogs/gacha.py, KHÔNG cần link public.
# ---------------------------------------------------------------
import os

GACHA_FX_DIR = os.path.join("data", "gacha_fx")

GACHA_FX_01_3TIM = os.path.join(GACHA_FX_DIR, "01_x10_3tim.png")
GACHA_FX_02_2TIM_1VANG = os.path.join(GACHA_FX_DIR, "02_x10_2tim_1vang.png")
GACHA_FX_03_2TIM = os.path.join(GACHA_FX_DIR, "03_x10_2tim.png")
GACHA_FX_04_1VANG_2TIM = os.path.join(GACHA_FX_DIR, "04_x10_1vang_2tim.png")
GACHA_FX_05_4TIM = os.path.join(GACHA_FX_DIR, "05_x10_4tim.png")
GACHA_FX_06_1VANG_2TIM_B = os.path.join(GACHA_FX_DIR, "06_x10_1vang_2tim_b.png")
GACHA_FX_07_1VANG_1VANGLUA = os.path.join(GACHA_FX_DIR, "07_x10_1vang_1vanglua.png")
GACHA_FX_08_CLICK1 = os.path.join(GACHA_FX_DIR, "08_x10_2tim_click1.png")
GACHA_FX_09_1TIM_THANH_1VANG = os.path.join(GACHA_FX_DIR, "09_x10_1tim_thanh_1vang.png")
GACHA_FX_10_X1_KHONG_RA_GI = os.path.join(GACHA_FX_DIR, "10_x1_khong_ra_gi.png")
GACHA_FX_11_X1_NO_VANG = os.path.join(GACHA_FX_DIR, "11_x1_no_vang.png")
GACHA_FX_12_X1_NO_TIM = os.path.join(GACHA_FX_DIR, "12_x1_no_tim.png")
GACHA_FX_13_3VANG_1TIM = os.path.join(GACHA_FX_DIR, "13_x10_3vang_1tim.png")
# ==========================================
# 4. BOSS IDENTITY: THE BLACK SILENCE (Roland / Angelica — Library of Ruina)
# ==========================================
# Ảnh Danh Tính gốc (lúc CHƯA biến hình / Distortion)
ID_BLACKSILENCE_IDLE = "https://media.discordapp.net/attachments/1360112307962904720/1424616668100825128/roland_idle.png?ex=6a55bd29&is=6a546ba9&hm=78238e9ff77c6ac183bae708b40abef2f300ac0a6b37230d15276b50c0b21f14&=&format=webp&quality=lossless&width=640&height=640"
ID_BLACKSILENCE_ATK  = "https://media.discordapp.net/attachments/1360112307962904720/1424616727492427858/roland_attack.png?ex=6a55bd37&is=6a546bb7&hm=12fbf8bcf418d41e6dacb7cef935e94ae4cf4deddd540c367c6378d90b79f7f6&=&format=webp&quality=lossless&width=1280&height=640"
ID_BLACKSILENCE_EVD  = "https://libraryofruina.wiki.gg/images/thumb/BossBlackSilenceP6EnemySprite.png/328px-BossBlackSilenceP6EnemySprite.png?da7cd4"

# --- Ảnh riêng cho từng Skill THƯỜNG (lúc chưa Distortion) — hỗ trợ NHIỀU ảnh/skill,
# core/models.py -> get_skill_image() sẽ tự random 1 ảnh trong list mỗi lần hiển thị.
ID_BLACKSILENCE_SKILL_CRYSTAL_ATELIER = "https://static.wikia.nocookie.net/library-of-ruina/images/5/54/CardCrystalAtelierArt.png/revision/latest?cb=20210510043841"
ID_BLACKSILENCE_SKILL_RANGA_WORKSHOP = "https://static.wikia.nocookie.net/library-of-ruina/images/d/db/CardRangaWorkshopArt.png/revision/latest?cb=20210510044336"
ID_BLACKSILENCE_SKILL_ALLAS_WORKSHOP = [
    "https://static.wikia.nocookie.net/library-of-ruina/images/c/cc/VigilantStand_Roland%27sComboPages.png/revision/latest?cb=20210510152414",
    "https://static.wikia.nocookie.net/library-of-ruina/images/2/23/Angelica_AllasWorkshop-AtelierLogic.png/revision/latest?cb=20210510134852",
    "https://static.wikia.nocookie.net/library-of-ruina/images/4/45/AllasWorkshop.png/revision/latest?cb=20250411011234",
]
ID_BLACKSILENCE_SKILL_ATELIER_LOGIC = [
    "https://static.wikia.nocookie.net/library-of-ruina/images/c/cc/VigilantStand_Roland%27sComboPages.png/revision/latest?cb=20210510152414",
    "https://static.wikia.nocookie.net/library-of-ruina/images/2/23/Angelica_AllasWorkshop-AtelierLogic.png/revision/latest?cb=20210510134852",
    "https://static.wikia.nocookie.net/library-of-ruina/images/0/08/CardAtelierLogicArt.png/revision/latest?cb=20210510044050",
]
ID_BLACKSILENCE_SKILL_WHEELS_INDUSTRY = [
    "https://static.wikia.nocookie.net/library-of-ruina/images/a/a0/Angelica_WheelsIndustry.png/revision/latest?cb=20210510152328",
    "https://static.wikia.nocookie.net/library-of-ruina/images/6/6d/CardWheelsIndustryArt.png/revision/latest?cb=20210510044406",
]
ID_BLACKSILENCE_SKILL_DURANDAL = "https://static.wikia.nocookie.net/library-of-ruina/images/a/af/CardDurandalArt.png/revision/latest?cb=20210510043252"
ID_BLACKSILENCE_SKILL_FURIOSO = [
    "https://static.wikia.nocookie.net/library-of-ruina/images/3/34/Furioso_Fury_Scream.png/revision/latest?cb=20210510144140",
    "https://static.wikia.nocookie.net/library-of-ruina/images/d/db/CardFuriosoArt.png/revision/latest?cb=20210510044204",
    # 3 GIF thêm theo yêu cầu — LUÂN CHUYỂN tuần tự (không random) mỗi lần dùng Skill
    # "Furioso" của The Black Silence, xem models.py::CyclingImages/get_skill_image().
    # (2 link Tenor gốc là link TRANG xem, không phải link ảnh trực tiếp -> đã lấy đúng
    # link CDN media1.tenor.com thật để nhúng được vào embed Discord.)
    "https://media1.tenor.com/m/PdTmNreJ-W0AAAAd/roland-furioso.gif",
    "https://media1.tenor.com/m/kzfw6WBDZRsAAAAd/roland-furioso-roland.gif",
    "https://static2.klipy.com/ii/4e7bea9f7a3371424e6c16ebc93252fe/b7/6c/ReUwSqjffwi11.gif",
]

# --- Distortion (Ăn Mòn / "biến hình") — sprite chính ---
# (a) Hiện NGAY lúc vừa biến hình thành công ("The Black Silence đang suy nghĩ...")
EGO_BLACKSILENCE_DISTORT_ANIM = "https://static.wikia.nocookie.net/library-of-ruina/images/c/cf/BossBlackSilenceP5EnemySprite.png/revision/latest?cb=20210415123249"
# (b) Sprite CHÍNH THỨC từ sau khi biến hình trở đi (dùng cho /id, và fallback attack/evade/block)
ID_BLACKSILENCE_DISTORT_SPRITE = "https://static.wikia.nocookie.net/library-of-ruina/images/0/0b/BossBlackSilenceP4EnemySprite.png/revision/latest?cb=20210415123240"

# --- Ảnh riêng cho từng Skill DISTORTION (14 skill mới sau biến hình) ---
ID_BLACKSILENCE_SKILL_ZELKOVA_WORKSHOP = [
    "https://static.wikia.nocookie.net/library-of-ruina/images/c/cc/VigilantStand_Roland%27sComboPages.png/revision/latest?cb=20210510152414",
    "https://static.wikia.nocookie.net/library-of-ruina/images/5/5f/Angelica_ZelkovaWorkshop.png/revision/latest?cb=20210511075558",
]
ID_BLACKSILENCE_SKILL_FRENZY = "https://static.wikia.nocookie.net/library-of-ruina/images/8/8a/Frenzy_Rage_Sorrow_Void.png/revision/latest?cb=20210510144120"
ID_BLACKSILENCE_SKILL_FURY = "https://static.wikia.nocookie.net/library-of-ruina/images/8/8a/Frenzy_Rage_Sorrow_Void.png/revision/latest?cb=20210510144120"
ID_BLACKSILENCE_SKILL_WALTZ_IN_BLACK = "https://static.wikia.nocookie.net/library-of-ruina/images/a/ac/WaltzInBlack-White.png/revision/latest?cb=20210510152532"
ID_BLACKSILENCE_SKILL_DARK_BOND = "https://static.wikia.nocookie.net/library-of-ruina/images/2/22/DarkBond.png/revision/latest?cb=20210510134958"
ID_BLACKSILENCE_SKILL_ASHEN_BOND = "https://static.wikia.nocookie.net/library-of-ruina/images/1/10/AshenBond.png/revision/latest?cb=20210510134911"
ID_BLACKSILENCE_SKILL_UNSTABLE_BOND = "https://static.wikia.nocookie.net/library-of-ruina/images/3/33/UnstableBond.png/revision/latest?cb=20210510152548"
ID_BLACKSILENCE_SKILL_VIGILANT_STAND = "https://static.wikia.nocookie.net/library-of-ruina/images/c/cc/VigilantStand_Roland%27sComboPages.png/revision/latest?cb=20210510152414"
ID_BLACKSILENCE_SKILL_RAGE = "https://static.wikia.nocookie.net/library-of-ruina/images/8/8a/Frenzy_Rage_Sorrow_Void.png/revision/latest?cb=20210510144120"
ID_BLACKSILENCE_SKILL_SORROW = "https://static.wikia.nocookie.net/library-of-ruina/images/8/8a/Frenzy_Rage_Sorrow_Void.png/revision/latest?cb=20210510144120"
ID_BLACKSILENCE_SKILL_VOID = "https://static.wikia.nocookie.net/library-of-ruina/images/8/8a/Frenzy_Rage_Sorrow_Void.png/revision/latest?cb=20210510144120"
ID_BLACKSILENCE_SKILL_SCREAM = "https://static.wikia.nocookie.net/library-of-ruina/images/3/34/Furioso_Fury_Scream.png/revision/latest?cb=20210510144140"
ID_BLACKSILENCE_SKILL_CONFLICT = "https://static.wikia.nocookie.net/library-of-ruina/images/b/be/Agony.png/revision/latest?cb=20210510134612"
ID_BLACKSILENCE_SKILL_AGONY = "https://static.wikia.nocookie.net/library-of-ruina/images/b/be/Agony.png/revision/latest?cb=20210510134612"

# ==========================================
# 4b. ANGELICA (Library of Ruina) — BETA, CHƯA gắn banner Gacha (xem
# data/gacha_banners.py, banner riêng còn ~8 ngày). Đồng đội/cặp đôi cốt truyện với
# "the black silence" (Roland) -> dùng chung 1 số ảnh card Distortion (Zelkova/
# Allas/Atelier Logic/Wheels Industry/Vigilant Stand/Ashen Bond/Unstable Bond) vì
# đây đúng là các Combat Page CHUNG giữa 2 nhân vật trên wiki gốc.
# ⚠️ TODO: idle/attack/evade/mask dưới đây đang TẠM mượn sprite của "the black
# silence" để không vỡ embed trong lúc beta test — CẦN thay bằng ảnh/GIF thật của
# Angelica trước khi mở banner chính thức.
# ==========================================
ID_ANGELICA_IDLE = "https://libraryofruina.wiki.gg/images/AngelicaEnemySprite.png"
ID_ANGELICA_ATK = "https://media.discordapp.net/attachments/1517544848918450191/1529675343403941989/image_2026-07-22_120315200-removebg-preview.png?ex=6a62ccad&is=6a617b2d&hm=d0335e577d3a1ab64c60600a1a806b6876abfa4ecf202634ebc62af33a7a4f77&=&format=webp&quality=lossless&width=603&height=648"
# "Attack Masked" (2 biến thể) — CHỈ dùng khi Angelica ĐANG Đeo Mặt Nạ (masked=True) và
# hành động là Attack/Clash (KHÔNG áp dụng cho Focus, xem ID_ANGELICA_FOCUS_MASKED riêng
# bên dưới) — xem core/battle.py::_attack_image() / core/dungeon_battle.py (special-case
# identity_key/equip_key == "angelica"). 2 ảnh này RANDOM qua lại với nhau mỗi lượt Attack/
# Clash lúc Đeo Mặt Nạ để cả 2 đều xuất hiện, KHÔNG còn gộp chung với ID_ANGELICA_ATK/
# ID_ANGELICA_FOCUS (bản thường, chưa đeo Mặt Nạ) như trước nữa. Bình thường (chưa đeo Mặt
# Nạ) vẫn dùng pool riêng [ID_ANGELICA_ATK, ID_ANGELICA_FOCUS] như cũ.
ID_ANGELICA_ATK_MASKED_1 = "https://media.discordapp.net/attachments/1517544848918450191/1529778044716449902/content.png?ex=6a632c53&is=6a61dad3&hm=791f18135b1eef340eab51726862c4821d94889c5f663549e350ac8890b54e6a&=&format=webp&quality=lossless&width=1320&height=880"
ID_ANGELICA_ATK_MASKED_2 = "https://media.discordapp.net/attachments/1517544848918450191/1529780536384688199/content.png?ex=6a632ea5&is=6a61dd25&hm=d9f43d0d32159be9df31f6642b8e6be346350f65f8323e9f5a07616d321913b7&=&format=webp&quality=lossless&width=673&height=1010"
ID_ANGELICA_FOCUS = "https://media.discordapp.net/attachments/1517544848918450191/1529675387037290728/image_2026-07-22_121011721-jukebox-bg-removed.png?ex=6a62ccb8&is=6a617b38&hm=3d53161e429d27e2d7b10d31ac2d08e8493a2ba6db10a7ede213497875868916&=&format=webp&quality=lossless&width=1173&height=1010"
# Ảnh riêng cho Focus lúc ĐANG Đeo Mặt Nạ — KHÁC với ID_ANGELICA_FOCUS (bản thường, chưa
# đeo Mặt Nạ). Chỉ 1 ảnh duy nhất (không random như cặp ATK_MASKED ở trên).
ID_ANGELICA_FOCUS_MASKED = "https://media.discordapp.net/attachments/1517544848918450191/1529787884083609640/image_2026-07-23_164844585_preview_rev_1.png?ex=6a63357d&is=6a61e3fd&hm=cf4bf42a6aefdcc1719de650ecf2dafd60471576f7c0ff3366cd6d04fc7156e5&=&format=webp&quality=lossless&width=419&height=598"
ID_ANGELICA_EVD = "https://media.discordapp.net/attachments/1517544848918450191/1529675472336715966/image_2026-07-22_121621748-removebg-preview.png?ex=6a62cccc&is=6a617b4c&hm=dd56f55856f6c9f1e2eb1892bf6f7aac52a75be3dcc857b5fcfe4cb8765152b9&=&format=webp&quality=lossless&width=618&height=631"
ID_ANGELICA_BLK = ID_ANGELICA_EVD  # Chung 1 ảnh cho Block + Evade (người dùng chỉ gửi 1 ảnh cho cả 2)
# Ảnh riêng cho Block/Evade lúc ĐANG Đeo Mặt Nạ — KHÁC với ID_ANGELICA_BLK/ID_ANGELICA_EVD
# (bản thường, chưa đeo Mặt Nạ). Người dùng gửi 2 ảnh RIÊNG BIỆT cho Block và Evade lần
# này (không dùng chung 1 ảnh như bản thường ở trên).
ID_ANGELICA_BLK_MASKED = "https://media.discordapp.net/attachments/1517544848918450191/1529784110833471579/RFNkAAAABklEQVQDAJc03akuC18hAAAAAElFTkSuQmCC.png?ex=6a6331fa&is=6a61e07a&hm=2cfc90c604dc152694bb144a4427b6fe850c816a197bcfc6bd86a82d23f77139&=&format=webp&quality=lossless&width=516&height=703"
ID_ANGELICA_EVD_MASKED = "https://media.discordapp.net/attachments/1517544848918450191/1529785125582278706/image_2026-07-23_163916413_preview_rev_1.png?ex=6a6332eb&is=6a61e16b&hm=1611fdac4ddbee96fc04dffa2e3ebd7beaf8badd6a1bf07cebd118afb693aa17&=&format=webp&quality=lossless&width=334&height=578"

# Ảnh embed TỰ ĐỘNG hiện khi HP Angelica < 25% — HIỆN CHỈ LƯU SẴN asset, CHƯA gắn vào
# bất kỳ logic nào (không có hook trigger nào đọc field này ở battle.py/dungeon_battle.py
# hay cogs/ hiện tại) — chờ bạn xác nhận cơ chế cụ thể trước khi tôi code phần trigger.
# LƯU Ý: cùng 1 file ảnh này ĐANG được tái sử dụng làm embed BƯỚC 1 của chuỗi biến đổi lúc
# Đeo Mặt Nạ (xem ID_ANGELICA_MASK_TRANSITION_1 bên dưới) theo đúng yêu cầu gốc.
ID_ANGELICA_LOW_HP_WARNING = "https://media.discordapp.net/attachments/1517544848918450191/1529676485764321471/image_2026-07-22_181116315-removebg-preview.png?ex=6a62cdbe&is=6a617c3e&hm=fce1b7469df392d958cb2c8c361d002c3d65492fe53d7490792f4538d503c04e&=&format=webp&quality=lossless&width=721&height=540"

# --- Chuỗi 2 embed hiện KHI Đeo Mặt Nạ (nhánh Sanity>=0, /ego), TRƯỚC khi hiện embed
# thông số mới (HP 999...) — xem cogs/combat.py::ego() (block "angelica_branch"=="mask").
# Nếu Gỡ Mặt Nạ (đi ngược lại) -> KHÔNG hiện lại chuỗi này, chỉ trả về ảnh idle GỐC
# (ID_ANGELICA_IDLE) như bình thường. ---
ID_ANGELICA_MASK_TRANSITION_1 = ID_ANGELICA_LOW_HP_WARNING
ID_ANGELICA_MASK_TRANSITION_2 = "https://cdn.discordapp.com/attachments/1517544848918450191/1529688874727772273/mizu5-mizuki.gif?ex=6a62d947&is=6a6187c7&hm=ccb3a13fa2968ecefeb41710702d5cae587acee333c346964bdf9de3638c336d&"

# Ảnh idle MỚI, thay thế HOÀN TOÀN cho ID_ANGELICA_IDLE trong lúc ĐANG đeo Mặt Nạ (hiện ở
# /id và embed thông số mới ngay sau chuỗi biến đổi) — Gỡ Mặt Nạ thì quay lại dùng đúng
# ID_ANGELICA_IDLE gốc, KHÔNG dùng ảnh này nữa.
ID_ANGELICA_MASKED_IDLE = "https://cdn.discordapp.com/attachments/1517544848918450191/1529689623595319537/the-black-silence-by-nishikujic-and-some-extra-stuff-by-me-v0-bcuwtuwd5mr91_1_-removebg-preview.png?ex=6a62d9fa&is=6a61887a&hm=94bfeb46d70fbe61e1e21fe8828879bd556fa60fb1297967618dedcc65ff0e66&"

# --- Ảnh 7 Skill thường + Durandal — link thật từ wiki Library of Ruina (Angelica) ---
ID_ANGELICA_SKILL_ASHEN_BOND = "https://static.wikia.nocookie.net/library-of-ruina/images/1/10/AshenBond.png/revision/latest?cb=20210510134911"
ID_ANGELICA_SKILL_UNSTABLE_BOND = "https://static.wikia.nocookie.net/library-of-ruina/images/3/33/UnstableBond.png/revision/latest?cb=20210510152548"
ID_ANGELICA_SKILL_ZELKOVA_WORKSHOP = "https://static.wikia.nocookie.net/library-of-ruina/images/5/5f/Angelica_ZelkovaWorkshop.png/revision/latest?cb=20210511075558"
# Allas Workshop và Atelier Logic dùng CHUNG 1 ảnh card thật (đúng như link người dùng gửi).
ID_ANGELICA_SKILL_ALLAS_WORKSHOP = "https://static.wikia.nocookie.net/library-of-ruina/images/2/23/Angelica_AllasWorkshop-AtelierLogic.png/revision/latest?cb=20210510134852"
ID_ANGELICA_SKILL_ATELIER_LOGIC = ID_ANGELICA_SKILL_ALLAS_WORKSHOP
ID_ANGELICA_SKILL_WHEELS_INDUSTRY = "https://static.wikia.nocookie.net/library-of-ruina/images/a/a0/Angelica_WheelsIndustry.png/revision/latest?cb=20210510152328"
# Vigilant Stand dùng chung ảnh "Roland's Combo Pages" (đúng link người dùng gửi).
ID_ANGELICA_SKILL_VIGILANT_STAND = "https://static.wikia.nocookie.net/library-of-ruina/images/c/cc/VigilantStand_Roland%27sComboPages.png/revision/latest?cb=20210510152414"
ID_ANGELICA_SKILL_DURANDAL = "https://cdn.discordapp.com/attachments/1517544848918450191/1529686199466201289/ChatGPT_Image_Jul_23_2026_10_06_17_AM.png?ex=6a62d6ca&is=6a61854a&hm=62f0f31d5c8a22d6576ce3a2379baf2494ef1316127135b569ccf8ad87510c4d&"

# --- 2 Skill PHỤ mới, mở khoá lúc Đeo Mặt Nạ giống Durandal (xem
# data/egos.py -> EGO_DB["angelica"]["masked_extra_skills"]) — số liệu lấy từ ĐÚNG 2 Skill
# cùng tên của The Black Silence (data/identities.py) rồi nhân DMG lên (Crystal Atelier x10,
# Furioso x2), ảnh RIÊNG của Angelica (KHÁC ảnh Black Silence dùng cho skill cùng tên). ---
ID_ANGELICA_SKILL_CRYSTAL_ATELIER = "https://media.discordapp.net/attachments/1517544848918450191/1529770440220741743/content.png?ex=6a63253e&is=6a61d3be&hm=ec60143fc179decadb4a0af61d9ee5c4312035c69a18cf76cf68e57d40d71784&=&format=webp&quality=lossless&width=1260&height=950"
ID_ANGELICA_SKILL_FURIOSO = "https://cdn.discordapp.com/attachments/1517544848918450191/1529761041515282523/content.png?ex=6a631c7d&is=6a61cafd&hm=b27e73f04be461c6af91c80daf5764e6ac054e24acf2c86537ba96f7c090b839&"

# --- 3 skill "Combo: X" của Black Silence (khung tím) — CÙNG 1 ảnh "Roland's Combo Pages"
# theo đúng link người dùng gửi cho cả 3. ---
ID_BLACKSILENCE_SKILL_COMBO_ZELKOVA_WORKSHOP = ID_ANGELICA_SKILL_VIGILANT_STAND
ID_BLACKSILENCE_SKILL_COMBO_ALLAS_WORKSHOP = ID_ANGELICA_SKILL_VIGILANT_STAND
ID_BLACKSILENCE_SKILL_COMBO_ATELIER_LOGIC = ID_ANGELICA_SKILL_VIGILANT_STAND

# --- 3 skill "Combo: X" CỦA CHÍNH ANGELICA (mở khoá lúc Đeo Mặt Nạ — xem
# data/egos.py -> EGO_DB["angelica"]["masked_extra_skills"]) — GIỐNG HỆT bộ Combo của
# Roland/Black Silence phía trên (cùng tên, cùng chỉ số), dùng ĐÚNG cùng 1 ảnh "Roland's
# Combo Pages" vì đây là Combat Page CHUNG giữa 2 nhân vật trên wiki gốc (không phải ảnh
# lỗi/đặt tạm — cả 2 bên đều hiển thị đúng art gốc này khi dùng Combo Page).
ID_ANGELICA_SKILL_COMBO_ZELKOVA_WORKSHOP = ID_ANGELICA_SKILL_VIGILANT_STAND
ID_ANGELICA_SKILL_COMBO_ALLAS_WORKSHOP = ID_ANGELICA_SKILL_VIGILANT_STAND
ID_ANGELICA_SKILL_COMBO_ATELIER_LOGIC = ID_ANGELICA_SKILL_VIGILANT_STAND

# --- EGO "Waltz in White" (nhánh Sanity âm) ---
EGO_ANGELICA_WALTZ_IN_WHITE = "https://i.pinimg.com/736x/a8/3e/6a/a83e6afe492db133d74a3577dce805e2.jpg"

# --- Kéo Tỉnh (BETA, 2 nấc) — xem core/dungeon_battle.py::resolve_turn() (hook trong
# nhánh friendly-fire của Black Silence) + cogs/combat.py (build embed). Lần 1 = cảnh
# cáo (không đổi gì), Lần 2 = "tát tỉnh" (ép Sanity về 0, thoát Ăn Mòn). ---
ANGELICA_KILL_PULL_WARNING = "https://libraryofruina.wiki.gg/images/Angelica_Fritter.png?825314"
ANGELICA_KILL_PULL_SLAP = "https://i.ytimg.com/vi/fhSVYNag-Oo/sddefault.jpg"

# --- Ảnh embed mừng khi Angelica + The Black Silence CÙNG team vượt qua 1 Tầng Dungeon
# — xem cogs/combat.py (nhánh outcome["cleared"] của lệnh /result, PvE). ---
ANGELICA_BLACKSILENCE_FLOOR_CLEAR = "https://i.pinimg.com/736x/3b/47/86/3b4786c291dc7f1d1fe705d2b6f2d60e.jpg"

# --- Ảnh embed mừng khi Angelica vượt Tầng Dungeon / thắng PvP mà KHÔNG có The Black
# Silence cùng team (đi Dungeon một mình HOẶC đi cùng đồng đội khác không có Black
# Silence, và mọi trận PvP thắng vì PvP vốn không có khái niệm "team") — xem
# cogs/combat.py (nhánh outcome["cleared"] PvE và nhánh outcome["winner_id"] PvP của
# lệnh /result). Phân biệt với ANGELICA_BLACKSILENCE_FLOOR_CLEAR ở trên (CHỈ dùng khi
# CÓ Black Silence cùng team). ---
ANGELICA_SOLO_VICTORY = "https://media.discordapp.net/attachments/1517544848918450191/1529749631477616711/D3NyhRAsdWOQFTV-8_jMG83zPSGdVLs32i4SU1jwr68I0b3M8lgRe7hAw5-e-JJ3bk8zQsdCSu043AgWToQcoW5hxaPvx8EefxH06-GIz9V26x94l27Z5XKZE1IlAcM3yO5hWjndyH5P0nZWamImbw.png?ex=6a6311dd&is=6a61c05d&hm=a08559439ecf53f1dfd37208cd0d7dc6b68628ac7e7ca89dbceebce048a2307f&=&format=webp&quality=lossless&width=688&height=386"

# --- Ảnh reveal riêng khi Gacha (x1) trúng ĐÚNG Angelica (Rate-Up của banner
# "limbus_rateup") — xem core/gacha_reveal.py::pick_x1_result_image(), override ảnh
# Gold chung (GACHA_FX_11_X1_NO_VANG) khi id_key trúng là "angelica". ---
GACHA_REVEAL_ANGELICA = "https://i.pinimg.com/736x/a8/3e/6a/a83e6afe492db133d74a3577dce805e2.jpg"

# ==========================================
# 5. THE INDEX NURSEFATHER - RIEN
# ==========================================
# NOTE (fixed 2026-07-17): "ID_RIEN_IDLE" cũ bị lỗi 2 lần cộng dồn — (1) thiếu dấu "_" giữa
# "-" và "Rien" trong tên file (tên thật trên wiki có "_-_Rien", không phải "_-Rien"), và
# (2) dùng path PHẲNG "/images/<file>" thay vì path thumb "/images/thumb/<file>/<w>px-<file>?<hash>"
# mà wiki.gg thực sự phục vụ — xác minh qua Category:Canto_IX_Battle_Animations.
## NOTE (fixed 2026-07-17, lần 2): Đã re-host toàn bộ ảnh Rien Phase 1 lên Discord CDN vì
## wiki.gg chặn request tự động (bot detection) — Discord không tự nhúng ảnh preview được
## dù link wiki mở bằng trình duyệt thật vẫn xem được bình thường. Link Discord CDN dưới đây
## sẽ HẾT HẠN theo tham số ex=/is=/hm= (Discord tự ký lại link theo phiên) — nếu ảnh không
## hiện nữa sau một thời gian, đăng lại file gốc (đã lưu offline) vào kênh Discord và lấy
## "Copy Link" mới, KHÔNG dán lại link wiki.gg.
ID_RIEN_IDLE   = "https://cdn.discordapp.com/attachments/1517544848918450191/1527417283935473754/The_Index_Nursefather_-_Rien_Idle_Animation.gif?ex=6a5a95b2&is=6a594432&hm=006b4acf1cca4211bd210aa2369874b57c43f60a3c11a72befba2d707716202c&"
# Attack/Block/Focus Phase 1 vẫn dùng chung ảnh Idle (chưa có sprite riêng cho từng động tác).
# NOTE (fixed 2026-07-17, lần 4): ATK/BLK/FOCUS trước đây bị gán NHẦM 3 lần cùng 1 link
# với IDLE (đều là "...Idle_Animation.gif") — tức 3 hành động này hiện y hệt ảnh idle,
# không có pose riêng. Đã thay bằng đúng sprite riêng từ limbuscompany.wiki.gg.
ID_RIEN_ATK    = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Moving_Sprite.png"
ID_RIEN_BLK    = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Guard_Sprite.png"
ID_RIEN_FOCUS  = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Evade_Sprite.png"
ID_RIEN_EVD    = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Hurt_Sprite.png"

EGO_RIEN       = "https://static2.klipy.com/ii/4493325008d34b7bf8cd6813cd5c1619/9b/64/n5heaGpdRHENFstlJeS.gif"


# PHASE 2 RIEN ASSETS
# NOTE (fixed 2026-07-17, lần 3): link cũ trỏ NHẦM vào cùng file với ID_RIEN_P2_SKILL5 (card
# skill "Furioso [Lacrimosa-Crescendo]") -> mỗi lần Rien chuyển Phase 2, bot hiện lộn ra card
# skill thay vì ảnh "khoảnh khắc tháo mặt nạ/biến hình" thật sự. Đã đổi sang GIF riêng (cùng
# host klipy.com đang dùng ổn định cho EGO_RIEN, không bị chặn bot như wiki.gg).
ID_RIEN_PHASE2_TRANSITION = "https://static2.klipy.com/ii/4493325008d34b7bf8cd6813cd5c1619/36/80/5yctaxNdP6GgVHRm.gif"
# Chuyển Phase 2 -> Phase 2-2 (Indulgence in Prescripts) — dùng CHUNG URL với GIF biến hình
# Phase 1 -> Phase 2 ở trên (theo yêu cầu, chưa có asset riêng), nhưng tách thành constant
# riêng để sau này chỉ cần đổi 1 dòng nếu có ảnh/GIF riêng cho bước 2 -> 2-2.
ID_RIEN_PHASE2_2_TRANSITION = ID_RIEN_PHASE2_TRANSITION
# NOTE (fixed 2026-07-17, lần 5): link Discord CDN cũ (?ex=/is=/hm=) là link CHỮ KÝ CÓ HẠN
# -> đây chính là lý do ảnh "Rien — Phase 2" không hiện trong embed /result (hết hạn sau khi
# gắn cứng vào code, KHÔNG tự làm mới được). Đổi sang đúng URL wiki.gg ổn định của file này
# (cùng convention với ID_RIEN_P2_ATK/EVD/BLK bên dưới, vốn đã dùng wiki.gg thành công) —
# KHÔNG còn dùng Discord CDN attachment link cho asset này nữa.
ID_RIEN_P2_IDLE = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Maskless_Idle_Animation.gif"
# NOTE (fixed 2026-07-17, lần 4): ATK/EVD/BLK Phase 2 (Maskless) trước đây bị gán NHẦM
# cùng 1 link với IDLE Maskless — đã thay bằng đúng sprite "Maskless" riêng từ
# limbuscompany.wiki.gg (file tồn tại thật, xem Category:Canto_IX_Battle_Sprites).
ID_RIEN_P2_ATK = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Maskless_Moving_Sprite.png"
ID_RIEN_P2_EVD = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Maskless_Hurt_Sprite.png"
ID_RIEN_P2_BLK = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Maskless_Guard_Sprite.png"
# FOCUS Phase 2 — trước đây KHÔNG hề tồn tại (phase2_image_urls thiếu hẳn key "focus",
# battle.py._attack_image() luôn fallback về ATK Phase 2 khi dùng /focus lúc đang Phase 2).
ID_RIEN_P2_FOCUS = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Maskless_Evade_Sprite.png"
# NOTE (fixed 2026-07-17, lần 7): bản fix lần 6 KẾT LUẬN SAI rằng URL dưới đây không tồn tại
# (chỉ vì nó không nằm trong category "Canto IX Battle Animations" trên wiki.gg — category đó
# CHỈ liệt kê file .gif, còn đây là .png nên dĩ nhiên không xuất hiện ở đó, không có nghĩa là
# file không tồn tại). Đã xác nhận qua ảnh thực tế người dùng gửi: URL gốc RENDER ĐƯỢC bình
# thường -> trả về đúng URL ban đầu, bỏ lần fallback nhầm về ID_RIEN_P2_IDLE.
ID_RIEN_P2_2_IDLE = "https://limbuscompany.wiki.gg/images/The_Index_Nursefather_-_Rien_Indulgence_in_Prescripts_Idle.png"


# Furioso (Rien) — cả 3 biến thể (Phase 1 "Furioso-Replica", Phase 2 "Furioso
# [Crescendo]" và "Furioso [Lacrimosa-Crescendo]") dùng CHUNG 1 GIF Furioso do
# người dùng cung cấp — KHÔNG áp dụng cho Furioso của Black Silence
# (ID_BLACKSILENCE_SKILL_FURIOSO ở trên giữ nguyên, không đụng tới).
ID_RIEN_FURIOSO_GIF = "https://static2.klipy.com/ii/4493325008d34b7bf8cd6813cd5c1619/38/fb/80kfOPuULQ8BJFIcDlJh.gif"

ID_RIEN_SKILL2 = "https://preview.redd.it/while-i-am-comparing-nursefather-yi-sang-to-rien-i-found-v0-7eyfkldwd95h1.png?width=551&format=png&auto=webp&s=63f792f4ef4066dc4164a6e0d6b2ab2d61596fab"
ID_RIEN_SKILL3 = "https://preview.redd.it/while-i-am-comparing-nursefather-yi-sang-to-rien-i-found-v0-0l2fh9krc95h1.png?width=685&format=png&auto=webp&s=56b6e3192be82ae961041bcfbcdb48c95854bac1"
ID_RIEN_SKILL4 = ID_RIEN_FURIOSO_GIF
ID_RIEN_P2_SKILL1 = "https://preview.redd.it/while-i-am-comparing-nursefather-yi-sang-to-rien-i-found-v0-0l2fh9krc95h1.png?width=685&format=png&auto=webp&s=56b6e3192be82ae961041bcfbcdb48c95854bac1"
ID_RIEN_P2_SKILL2 = "https://preview.redd.it/while-i-am-comparing-nursefather-yi-sang-to-rien-i-found-v0-7eyfkldwd95h1.png?width=551&format=png&auto=webp&s=63f792f4ef4066dc4164a6e0d6b2ab2d61596fab"
ID_RIEN_P2_SKILL3 = "https://preview.redd.it/while-i-am-comparing-nursefather-yi-sang-to-rien-i-found-v0-7fl28tu1e95h1.png?width=492&format=png&auto=webp&s=1adce21d9e06c46f922d1b5e10875ab79f787078"
ID_RIEN_P2_SKILL4 = ID_RIEN_FURIOSO_GIF
ID_RIEN_P2_SKILL5 = ID_RIEN_FURIOSO_GIF

# 🎞️ CLIP HOẠT ẢNH SKILL của Rien (limbuscompany.wiki.gg > Skill Animations) — 2 bộ RIÊNG, mỗi bộ Skill 1 | 2 | 3 | 3-2:
#   MASK     = Wound-casing Mask (CHƯA Shin: còn đeo mặt nạ / Phase 1)
#   SIZZLING = Sizzling Wound   (ĐÃ Shin: đã cởi mặt nạ / Phase 2)
# Cấp skill theo số xu: 2 xu = Skill 1, 3 xu = Skill 2, 4 xu = Skill 3, họ Furioso (9 xu) = Skill 3-2.
# Điền URL GIF/WebP/ảnh vào giữa cặp "" (Discord không phát .webm/.mp4). Ô để "" = rơi về ảnh thẻ skill cũ ở trên.
# Dùng làm ẢNH CHÍNH của skill (thay ảnh thẻ) và ảnh trong embed On Use — xem data/rien_kit.py::skill_anim_url().
ID_RIEN_ANIM_MASK_1 = "https://cdn.discordapp.com/attachments/1517544848918450191/1573840169042452510/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_1a.gif?ex=6b3245a0&is=6b30f420&hm=e08af5b4c30dbca7301c6c2dac1e270aa514f5cd74092f7a9936c75a64daacd1&"
ID_RIEN_ANIM_MASK_2 = "https://cdn.discordapp.com/attachments/1517544848918450191/1573840204874125422/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_2a.gif?ex=6b3245a9&is=6b30f429&hm=330e8e29b5a3ef3e0e4ad4dbf49f2dd4858f06dbc89a1c56958f0ddc64066a5d&"
ID_RIEN_ANIM_MASK_3 = "https://cdn.discordapp.com/attachments/1517544848918450191/1573840246200737812/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_3-1a.gif?ex=6b3245b3&is=6b30f433&hm=e3e0f1bf0405a05aebeda1490fbcbbc018b26b830ef3b65c24852661b85390d3&"
ID_RIEN_ANIM_MASK_3_2 = ""
ID_RIEN_ANIM_SIZZLING_1 = "https://cdn.discordapp.com/attachments/1517544848918450191/1573842007150035055/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_1b.gif?ex=6b324757&is=6b30f5d7&hm=8381503a82aef3f0b4ef6690bc2acbbc0cc0ddfc8b1b22fc94d84237924593c5&"
ID_RIEN_ANIM_SIZZLING_2 = "https://cdn.discordapp.com/attachments/1517544848918450191/1573842048086442107/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_2b.gif?ex=6b324760&is=6b30f5e0&hm=f67bfb60f9aeb54c76c21c037ff8975a42796c8c457c0d095e9e4519335d1c00&"
ID_RIEN_ANIM_SIZZLING_3 = "https://cdn.discordapp.com/attachments/1517544848918450191/1573842087944921148/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_3-1b.gif?ex=6b32476a&is=6b30f5ea&hm=8f34bfb2394a6e18b183493ae30288b712d339196b13bc59a7f920d8b2eae349&"
ID_RIEN_ANIM_SIZZLING_3_2 = ""
ID_RIEN_SKILL_ANIM_MASK = {"1": ID_RIEN_ANIM_MASK_1, "2": ID_RIEN_ANIM_MASK_2, "3": ID_RIEN_ANIM_MASK_3, "3-2": ID_RIEN_ANIM_MASK_3_2}
ID_RIEN_SKILL_ANIM_SIZZLING = {"1": ID_RIEN_ANIM_SIZZLING_1, "2": ID_RIEN_ANIM_SIZZLING_2, "3": ID_RIEN_ANIM_SIZZLING_3, "3-2": ID_RIEN_ANIM_SIZZLING_3_2}

# 🎞️ CLIP RIÊNG cho từng skill Furioso (ưu tiên hơn clip chung "3-2" ở trên). Ô để "" = rơi về clip 3-2 chung của bộ tương ứng.
#   Furioso-Replica (Phase 1) | Furioso [Crescendo] | Furioso [Lacrimosa-Crescendo] — mỗi skill có bản MASK (chưa Shin) và SIZZLING (đã Shin).
ID_RIEN_ANIM_REPLICA_MASK = ""
ID_RIEN_ANIM_REPLICA_SIZZLING = ""
ID_RIEN_ANIM_CRESCENDO_MASK = ""
ID_RIEN_ANIM_CRESCENDO_SIZZLING = ""
ID_RIEN_ANIM_LACRIMOSA_MASK = ""
ID_RIEN_ANIM_LACRIMOSA_SIZZLING = ""
ID_RIEN_SKILL_ANIM_BY_NAME = {
    "Furioso-Replica": {"mask": ID_RIEN_ANIM_REPLICA_MASK, "sizzling": ID_RIEN_ANIM_REPLICA_SIZZLING},
    "Furioso [Crescendo]": {"mask": ID_RIEN_ANIM_CRESCENDO_MASK, "sizzling": ID_RIEN_ANIM_CRESCENDO_SIZZLING},
    "Furioso [Lacrimosa-Crescendo]": {"mask": ID_RIEN_ANIM_LACRIMOSA_MASK, "sizzling": ID_RIEN_ANIM_LACRIMOSA_SIZZLING},
}

# ==========================================
# 6. SHI FAUST (Shi Assoc. East Section 3 — Faust costume, id FREE, không giới hạn)
# ==========================================
ID_SHIFAUST_IDLE = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Idle_Animation.gif"
ID_SHIFAUST_ATK  = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Moving_Sprite.png"
ID_SHIFAUST_EVD  = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Evade_Sprite.png"
ID_SHIFAUST_BLK  = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Guard_Sprite.png"

ID_SHIFAUST_SKILL1 = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Skill_1.gif"   # Cleave
ID_SHIFAUST_SKILL2 = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Skill_2.gif"   # Positioning Maneuver
ID_SHIFAUST_SKILL3 = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Skill_3.gif"   # Glimmering Bow [弓閃]

# ---------------------------------------------------------------
# Shi Faust — DẠNG TẦM XA (Ready to Loose) — bộ sprite riêng dùng khi người chơi bấm nút
# chuyển dạng ở !id / /id (xem cogs/identity.py -> ShiFaustFormView). Dạng Cận Chiến
# (mặc định) vẫn dùng trọn bộ ID_SHIFAUST_* phía trên, KHÔNG đổi gì.
# ---------------------------------------------------------------
ID_SHIFAUST_RANGED_IDLE = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Ready_to_Loose_Idle_Animation.gif"
ID_SHIFAUST_RANGED_ATK = "https://limbuscompany.wiki.gg/images/thumb/Shi_Assoc._East_Section_3_Faust_Ready_to_Loose_Idle_Sprite.png/800px-Shi_Assoc._East_Section_3_Faust_Ready_to_Loose_Idle_Sprite.png?1f8dc5"
# Ảnh Tụ Lực (focus) tầm xa dùng CHUNG đúng 1 link với ảnh Tấn Công tầm xa (theo yêu cầu).
ID_SHIFAUST_RANGED_FOCUS = ID_SHIFAUST_RANGED_ATK
ID_SHIFAUST_RANGED_EVD = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Hurt_Sprite.png"
ID_SHIFAUST_RANGED_BLK = "https://limbuscompany.wiki.gg/images/Shi_Assoc.East_Section_3_Faust_Guard_Sprite-_Ready_to_Loose.png"

# Skill 3-2 "Bow's Glimmer [閃弓]" — THAY THẾ Skill 3 "Glimmering Bow" khi đang ở dạng Tầm
# Xa (xem data/identities.py -> IDENTITY_DB["shi faust"].ranged_skills).
ID_SHIFAUST_SKILL3_2 = "https://limbuscompany.wiki.gg/images/thumb/Shi_Assoc._East_Section_3_Faust_Skill_4.gif/800px-Shi_Assoc._East_Section_3_Faust_Skill_4.gif?6e34fe"

# Ảnh Teaser dùng khi Shi Faust rớt trúng ở nhánh "Lệch" (off-rate Gold) của Gacha — HIỆN
# CHƯA có cogs/gacha.py trong repo được cung cấp nên chưa tự nối được vào đúng chỗ hiển thị
# reveal thật; xem get_gacha_reveal_image() trong core/models.py để cogs/gacha.py gọi khi
# bạn upload file đó cho tôi.
ID_SHIFAUST_GACHA_OFFRATE_TEASER = "https://limbuscompany.wiki.gg/images/thumb/ID_Shi_Assoc._East_Faust_Teaser.jpg/1280px-ID_Shi_Assoc._East_Faust_Teaser.jpg?ab8bb7"

# EGO: Shi Faust — 2 ảnh dùng CHUNG cho EGO Tuyệt Kỹ (không có cơ chế Ăn Mòn/Distortion
# riêng nên "image_url_normal" luôn là ảnh THỰC SỰ hiển thị mỗi lần dùng /ego, xem
# data/egos.py -> EGO_DB["shi faust"] + core/battle.py dòng resolve ego_display_image).
EGO_SHIFAUST = "https://limbuscompany.wiki.gg/images/Shi_Assoc._East_Section_3_Faust_Full_Uptied.png?3cdcd6"
# Link Tenor gốc là link TRANG xem, không phải ảnh trực tiếp -> đã lấy đúng link CDN
# media1.tenor.com thật để nhúng được vào embed Discord.
EGO_SHIFAUST_NORMAL = "https://cdn.discordapp.com/attachments/1517544848918450191/1527907979901276240/shi_faust_ego.gif?ex=6a5c5eb1&is=6a5b0d31&hm=fd37f11447cca7cec8120deada1212b39931248bb555064a0c03616391193166&"
# ---------------------------------------------------------------
# ANGELICA — TRẠNG THÁI "PHÒNG THỦ TUYỆT ĐỐI" (Tank Lockdown, HP <= 25%) — Găng Tay
# Đen Tuyền rút vũ khí ngẫu nhiên của The Black Silence để triệu hồi Skill tương ứng.
# Xem data/egos.py -> EGO_DB["angelica"]["tank_lockdown_weapons"] và
# core/battle.py/core/dungeon_battle.py -> cơ chế kích hoạt + rút vũ khí.
# Ảnh gốc từ Library of Ruina Wiki (libraryofruina.wiki.gg), đúng bộ 9 vũ khí xuất
# hiện quanh Roland ở Phase 4 màn Reception "The Black Silence".
# ---------------------------------------------------------------
ID_BLACKSILENCE_WEAPON_HAMMER = "https://libraryofruina.wiki.gg/images/Black_Silence_Hammer.png"
ID_BLACKSILENCE_WEAPON_MACE_AXE = "https://libraryofruina.wiki.gg/images/Black_Silence_Mace_and_Axe.png"
ID_BLACKSILENCE_WEAPON_DAGGER = "https://libraryofruina.wiki.gg/images/Black_Silence_Dagger.png"
ID_BLACKSILENCE_WEAPON_GAUNTLETS_REVOLVER = "https://libraryofruina.wiki.gg/images/Black_Silence_Gauntlets_and_Revolver.png"
ID_BLACKSILENCE_WEAPON_LANCE = "https://libraryofruina.wiki.gg/images/Black_Silence_Lance.png"
ID_BLACKSILENCE_WEAPON_LONGSWORD = "https://libraryofruina.wiki.gg/images/Black_Silence_Longsword.png"
ID_BLACKSILENCE_WEAPON_DUAL_BLADE = "https://libraryofruina.wiki.gg/images/Black_Silence_Dual_Blade_2.png"
ID_BLACKSILENCE_WEAPON_GREATSWORD = "https://libraryofruina.wiki.gg/images/Black_Silence_Greatsword.png"
ID_BLACKSILENCE_WEAPON_SHOTGUN = "https://libraryofruina.wiki.gg/images/Black_Silence_Shotgun.png"

# Old Boys Workshop / Mook Workshop — 2 Skill MỚI thêm vào bộ Skill thường (Phase 1)
# của "the black silence" (xem data/identities.py), ảnh lấy từ Library of Ruina Wiki
# (static.wikia.nocookie.net, đúng ảnh card gốc do người dùng cung cấp trực tiếp).
ID_BLACKSILENCE_SKILL_OLD_BOYS_WORKSHOP = "https://static.wikia.nocookie.net/library-of-ruina/images/0/01/CardOldBoysWorkshopArt.png/revision/latest?cb=20210510044314"
ID_BLACKSILENCE_SKILL_MOOK_WORKSHOP = "https://static.wikia.nocookie.net/library-of-ruina/images/0/04/CardMookWorkshopArt.png/revision/latest?cb=20210510044229"

# ===========================================================================
# RYŌSHŪ (Blade of the House of Spiders) — id_key: "ryoshu blade"
# ===========================================================================
# ⚠️ TOÀN BỘ CONSTANT DƯỚI ĐÂY ĐANG ĐỂ TRỐNG ("") CÓ CHỦ ĐÍCH — đây là các Ô CHỪA SẴN
# theo yêu cầu, chưa gán link ảnh thật. Bot sẽ KHÔNG lỗi khi field ảnh là "" (mọi
# @property ảnh ở core/models.py::Identity đều fallback về image_url/attack_image_url
# nếu gặp chuỗi rỗng/None — xem _pick_image()), NHƯNG /equip "ryoshu blade" sẽ không
# hiện được ảnh nào cho tới khi bạn điền link thật vào đây. Nguồn tham khảo để lấy
# ảnh + số liệu thật:
#   - https://limbuscompany.wiki.gg/wiki/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB
#   - https://www.prydwen.gg/limbus-company/identities/blade-of-the-house-of-spiders-ryoshu
#   - https://limbus.eldritchtools.com/egos/20409 (E.G.O "Great Trichiliocosm")
# Điền link xong KHÔNG cần sửa gì thêm ở data/identities.py hay data/egos.py — 2 file
# đó đã trỏ THẲNG vào đúng các tên biến bên dưới.
# ---------------------------------------------------------------------------
# --- Ảnh Identity chính (dùng ở /equip, /id, /result) ---
ID_RYOSHU_BLADE_IDLE = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Idle_Animation.gif"    # Ảnh/GIF Idle — hiện lúc /equip, /id
ID_RYOSHU_BLADE_ATK = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Skill_2.gif"     # GIF lúc tấn công (Attack/Skill trúng đích) — /result
ID_RYOSHU_BLADE_EVD = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Evade_Sprite.png"     # Ảnh lúc NÉ THÀNH CÔNG (/evade) — /result
ID_RYOSHU_BLADE_BLK = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Guard_Sprite.png"     # Ảnh lúc Block/Counter — /result
ID_RYOSHU_BLADE_FOCUS = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Hurt_Sprite.png"   # Ảnh lúc dùng Đòn Tụ Lực (/focus) — /result
ID_RYOSHU_BLADE_CLASH = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Hurt_Sprite.png"   # Ảnh lúc thắng/thua 1 pha Clash (/clash) — field mới,
                              # xem core/models.py::Identity.clash_image_url (CHƯA
                              # được engine hiển thị đọc tới, xem ghi chú tại đó).
ID_RYOSHU_BLADE_SHIN = "https://media.discordapp.net/attachments/1517544848918450191/1539530620928008223/ryoshu_shin.gif?ex=6a86a71f&is=6a85559f&hm=c862c3a7a98c3d05def1a0e2a49bec4138c11a2273fad5a1ba81af1d28ff8adb&="    # Ảnh RIÊNG lúc Shin (心) VỪA TRIGGER, hiện
                              # trong embed "kind": "shin" (core/battle.py +
                              # core/dungeon_battle.py::_record_coin_trigger(), ĐÃ
                              # wire đọc field này qua identity.shin_image_url — xem
                              # core/models.py::Identity.shin_image_url). Để trống ""
                              # là AN TOÀN: tự fallback về ID_RYOSHU_BLADE_IDLE (ảnh
                              # EGO/idle chính) cho tới khi bạn điền link thật.
                              # ⚠️ KHÁC với ID_RYOSHU_BLADE_SHIN_STATUS bên dưới — cái
                              # này CHỈ hiện đúng 1 lần lúc VỪA kích hoạt (khoảnh khắc
                              # trigger), KHÔNG phải ảnh idle lúc /id tra trạng thái.
ID_RYOSHU_BLADE_SHIN_STATUS = "https://media.discordapp.net/attachments/1517544848918450191/1540303974593331200/ryoshu_shin_status.gif?ex=6a89775d&is=6a8825dd&hm=119070f2de8ce664f4cfaa49c50404d9cee70da55adf7ff0be42cb1e740e6fc3&="  # ⚠️ MỚI — Ảnh dùng khi gõ `/id` LÚC Shin (心)
                              # đang ở trạng thái active (VĨNH VIỄN sau khi trigger,
                              # xem core/status_effects.py::is_shin_active()) — KHÁC
                              # ID_RYOSHU_BLADE_SHIN ở trên (chỉ dùng cho embed lúc
                              # VỪA trigger trong combat log, không phải /id). Chỉ áp
                              # dụng khi CHƯA Ăn Mòn/CHƯA Thức Tỉnh (2 trạng thái đó đã
                              # có ảnh idle riêng của chính nó — xem
                              # cogs/identity.py::build_id_embed()).

# --- Ảnh riêng từng Skill thường (dùng qua EGO_DB["ryoshu blade"]["skill_images"],
# xem core/models.py::get_skill_image()) — 4 Skill giữ lại trong bot (bỏ S2 "Slay the
# Heavens" và S6 "Echoshear", xem data/egos.py để biết lý do) ---
ID_RYOSHU_BLADE_SKILL1 = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Skill_1.gif"  # "Tripleslash"
ID_RYOSHU_BLADE_SKILL2 = "https://limbuscompany.wiki.gg/images/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB_Skill_2_-_2.gif"  # "Inevitable Termination"
ID_RYOSHU_BLADE_SKILL3 = "https://cdn.discordapp.com/attachments/1517544848918450191/1542075540012400680/v6JcS2HAiuxTCIRnj.gif?ex=6a8fe943&is=6a8e97c3&hm=6e53a3edf64bd8cce385692f2f4f72713c0aefbf1d57f78e34345dd90edbde53&"  # "Rend Space"
ID_RYOSHU_BLADE_SKILL4 = "https://cdn.discordapp.com/attachments/1536991600377602098/1539295187321487441/ryoshu-limbus-company_2.gif?ex=6a86749b&is=6a85231b&hm=cb6b2bf2f1b7055fb7aecf16f72c935a1ae0e305626ba7cb24e159993097674d&"  # "Rend Space - String Connection"

# 🕸️☯️ SAIKAI [再会] — ảnh RIÊNG cho đòn "Slay the Heavens - Tiansha" tự động kích hoạt
# qua nội tại Saikai (dùng `/evade`, dù né thành công hay thất bại đều tính — xem khối
# "SAIKAI" ở core/battle.py + core/dungeon_battle.py). ⚠️ ĐANG TRỐNG — KHÁC HẲN
# ID_RYOSHU_BLADE_SKILL1 (ảnh dùng chung cho Tripleslash ở data/egos.py::skill_images):
# từ bản vá Saikai, "Slay the Heavens - Tiansha" KHÔNG còn dùng tay được nữa (chỉ kích
# hoạt qua Saikai), nên nó xứng đáng có 1 ảnh/GIF riêng thay vì mượn ảnh Tripleslash.
# Điền link ảnh/GIF thật vào đây khi có.
ID_RYOSHU_BLADE_SAIKAI_TIANSHA = "https://cdn.discordapp.com/attachments/1517544848918450191/1541830847290806303/ryoshu_sakai.gif?ex=6a8f055f&is=6a8db3df&hm=5edeccd5c32049737d2572c6cfe4931cc26460987107be5dcf18f408c77bd9ac&"

# --- Ảnh E.G.O Tuyệt Kỹ "Great Trichiliocosm" (dùng ở EGO_DB["ryoshu blade"]["image_url"]) ---
EGO_RYOSHU_BLADE = "https://cdn.discordapp.com/attachments/1517544848918450191/1539541847771193397/great_ultimate.gif?ex=6a86b193&is=6a856013&hm=75a702d7290f9978af4387e6a97246770bdded8342a205b379a23c46bfc65d7c&"        # Ảnh/GIF lúc dùng /ego (cả lúc Thức Tỉnh lẫn Ăn Mòn dùng chung,
                              # trừ khi bạn muốn tách riêng — xem EGO_RYOSHU_BLADE_CORROSION).
EGO_RYOSHU_BLADE_CORROSION = "https://cdn.discordapp.com/attachments/1517544848918450191/1539541651985539112/great_ultimate_2.gif?ex=6a86b165&is=6a855fe5&hm=ef570bd1ea61e1ab086979a595f05a220189e65a3249aaa7f7e17a25c89f6d6e&"  # (tuỳ chọn) Ảnh riêng lúc Ăn Mòn — để trống thì dùng
                              # chung EGO_RYOSHU_BLADE ở data/egos.py.

# ---------------------------------------------------------------------------
# 🌀☣️ RYŌSHŪ (HoS) — ẢNH "HÌNH DẠNG" SAU KHI DÙNG /ego THÀNH CÔNG (khác EGO_RYOSHU_
# BLADE/EGO_RYOSHU_BLADE_CORROSION ở trên — 2 hằng số đó CHỈ dùng cho ĐÚNG 1 khung hình
# lúc tung đòn EGO; 4 hằng số dưới đây thay THẲNG cho ID_RYOSHU_BLADE_IDLE/ATK/EVD/BLK ở
# TOÀN BỘ ảnh Idle/Attack/Focus/Clash (và Evade/Block riêng cho bản Ăn Mòn) từ lúc kích
# hoạt CHO TỚI HẾT TRẬN — xem core/battle.py + core/dungeon_battle.py:
# player["ryoshu_awakened"] / player["ryoshu_corroded_visual"], set trong roll_ego() và
# đọc trong _attack_image()/_evade_image()/_block_image()).
#
#   1. Thức Tỉnh bình thường (dùng /ego lúc Sanity >= 0) -> đổi Idle + Attack/Focus/
#      Clash, Evade/Block GIỮ NGUYÊN ảnh gốc (ID_RYOSHU_BLADE_EVD/ID_RYOSHU_BLADE_BLK).
#   2. Ăn Mòn (dùng /ego lúc Sanity ÂM — Ryōshū KHÔNG bị khoá /ego vĩnh viễn như các Id
#      khác, xem RYOSHU_BLADE_KEY loại trừ ở battle.py/dungeon_battle.py::roll_ego())
#      -> đổi CẢ Idle, Attack/Focus/Clash, Evade LẪN Block, tồn tại VĨNH VIỄN kể từ lúc
#      kích hoạt (không tự trở lại bộ ảnh Thức Tỉnh/gốc nữa dù Sanity sau đó hồi dương).
#      Ăn Mòn LUÔN ưu tiên đè lên Thức Tỉnh nếu người chơi có cả 2 cờ cùng lúc.
# ---------------------------------------------------------------------------
ID_RYOSHU_BLADE_AWAKENED_IDLE = "https://limbuscompany.wiki.gg/images/Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Idle_Sprite.png"
ID_RYOSHU_BLADE_AWAKENED_ATK = "https://limbuscompany.wiki.gg/images/thumb/Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Awakening_Attack.gif/1920px-Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Awakening_Attack.gif?34880"

ID_RYOSHU_BLADE_CORROSION_IDLE = "https://limbuscompany.wiki.gg/images/Corrosion_Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Idle_Animation.gif"
ID_RYOSHU_BLADE_CORROSION_ATK = "https://limbuscompany.wiki.gg/images/thumb/Corrosion_Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Attack.gif/1920px-Corrosion_Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Attack.gif?3bfc7c"
ID_RYOSHU_BLADE_CORROSION_EVD = "https://limbuscompany.wiki.gg/images/Corrosion_Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Hurt_Sprite.png"
ID_RYOSHU_BLADE_CORROSION_BLK = "https://limbuscompany.wiki.gg/images/Corrosion_Great_Trichiliocosm_%E4%B8%89%E5%8D%83%E5%A4%A7%E4%B8%96%E7%95%8C_Ry%C5%8Dsh%C5%AB_Moving_Sprite.png"

# ==========================================
# 👻 EASTER EGG — "GHOST" (bóng ma xuất hiện random phía sau 1 con quái)
# ==========================================
# Ý tưởng: mỗi khi danh sách embed Quái/Boss được hiển thị (Tầng Dungeon, Đợt Ô Nhiễm,
# Apoc Idle/World Event), chèn thêm 1 embed CHỈ có ảnh (không tiêu đề/mô tả) ngay SAU
# embed của 1 con quái được chọn NGẪU NHIÊN trong danh sách — tạo cảm giác "ghost nấp
# sau lưng nó". Xem cogs/dungeon.py::create_enemy_embeds() + insert_ghost_easter_egg().
#
# ⚠️ GIỜ CÓ 3 ẢNH/GIF "ghost" khác nhau — mỗi lần easter egg kích hoạt (dungeon.py::
# insert_ghost_easter_egg() LẪN nhánh EGO Ăn Mòn ở combat.py) sẽ RANDOM chọn 1 trong 3
# cái này ra dùng, KHÔNG cố định 1 ảnh mỗi lần nữa — xem get_random_ghost_url()
# ngay bên dưới, 2 nơi gọi đã được sửa để dùng hàm này thay vì đọc thẳng biến.
# Để trống (chuỗi "") 1 hoặc nhiều phần tử vẫn AN TOÀN — get_random_ghost_url() tự
# lọc bỏ phần tử rỗng trước khi random, trả về None (bỏ qua easter egg) nếu CẢ 3 đều trống.
GHOST_IMAGE_URLS = [
    "https://cdn.discordapp.com/attachments/1517544848918450191/1539576050034409512/ghost_2.gif?ex=6a86d16e&is=6a857fee&hm=d9a34898969f74bfd63699ae17b9573405ae082f7846e4db0b18a2b3e056bd12&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1539576535227433160/ghost_1.gif?ex=6a86d1e1&is=6a858061&hm=0f19c19c0d4aa8449b82c9e422154a5016443274c6140e32cafad1028e4d5164&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1539577234019582052/ghost_3.gif?ex=6a86d288&is=6a858108&hm=9570036b6671063aa77c6c52423ed5e517e56ba463a03e582e56170fcf9434aa&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1540303538461081660/ghost_4.gif?ex=6a8976f5&is=6a882575&hm=a518519a053c82f94baba62911d83b318b22a26c26435b04922813b5a8f80721&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1541831639812939926/ghost_5.gif?ex=6a8f061c&is=6a8db49c&hm=549478dc62442f56d97a257f0db86cfb53e554d792a6260c620d228eb36b552e&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1541831788060475522/ghost_6.gif?ex=6a8f0640&is=6a8db4c0&hm=1e317e7b8d8ae278bf0e8125398aca1a780130b0bdb719ad7028ef2d80a8620a&",
    "https://cdn.discordapp.com/attachments/1517544848918450191/1541834900070465568/ghost_8.gif?ex=6a8f0926&is=6a8db7a6&hm=3a2f8e2519197212e476ac6ba1b30445f77f27a508c07d1a29153c4b6af64407&",
]


def get_random_ghost_url() -> str | None:
    """Random 1 URL "ghost" hợp lệ (không rỗng) trong GHOST_IMAGE_URLS — trả về
    None nếu CẢ 3 phần tử đều đang để trống (chưa điền ảnh thật), để 2 nơi gọi
    (dungeon.py::insert_ghost_easter_egg(), combat.py nhánh EGO Ăn Mòn) tự bỏ qua
    easter egg an toàn giống hệt hành vi cũ của GHOST_IMAGE_URL rỗng."""
    import random
    valid_urls = [u for u in GHOST_IMAGE_URLS if u]
    return random.choice(valid_urls) if valid_urls else None


# ==========================================
# RODION — The House of Spiders: The Thumb Nursefather Rodion (id give-only)
# ⚠️ CHƯA XÁC MINH: 5 link dưới ghép theo ĐÚNG quy ước đặt tên file của Ryōshū Blade ở trên
# (Skill_2.gif / Evade_Sprite.png / Guard_Sprite.png / Hurt_Sprite.png) — hãy mở từng link trên
# trình duyệt, link nào báo "File not found" thì thay bằng link thật lấy từ trang wiki của Rodion.
# (image_url / ảnh Idle KHÔNG nằm ở đây — vẫn khai thẳng trong data/identities.py.)
# ==========================================
ID_RODION_ATK = "https://limbuscompany.wiki.gg/images/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_3.gif"            # Ảnh lúc tấn công (Attack/Skill trúng đích)
ID_RODION_EVD = "https://cdn.discordapp.com/attachments/1517544848918450191/1558504909752770620/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Defense_1a.gif?ex=6acbae4e&is=6aca5cce&hm=03f55afb7b3b351f74a582e121d982fcad9d74447c84c8ebcfd2d208e159b36e&"        # Ảnh lúc NÉ THÀNH CÔNG (/evade)
ID_RODION_BLK = "https://cdn.discordapp.com/attachments/1517544848918450191/1558507313512583238/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Defense_1b.gif?ex=6acbb08b&is=6aca5f0b&hm=0e4dbbb91be4f64fed90d1f866ec37e4cd7d40632ad03cd4e3c7d2b662447883&"        # Ảnh lúc Block/Counter
ID_RODION_FOCUS = "https://limbuscompany.wiki.gg/images/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Guard_Sprite.png"       # Ảnh lúc dùng Đòn Tụ Lực (/focus)       # Ảnh lúc dùng Đòn Tụ Lực (/focus)
ID_RODION_SHIN = "https://media.discordapp.net/attachments/1517544848918450191/1558509887288377414/Video_Project_106.gif?ex=6acbb2f0&is=6aca6170&hm=62b4612d40d88ce68768d0b77198848a753717fc320b08ff2acc0a46457e7c6f&="          # Ảnh embed lúc Shin - Disgrace VỪA kích hoạt (combat log). Để "" = tự dùng ảnh Idle.
ID_RODION_SHIN_STATUS = "https://media.discordapp.net/attachments/1517544848918450191/1558509887288377414/Video_Project_106.gif?ex=6acbb2f0&is=6aca6170&hm=62b4612d40d88ce68768d0b77198848a753717fc320b08ff2acc0a46457e7c6f&="   # Ảnh /id khi Shin - Disgrace đang bật. Để "" = tự dùng ảnh Idle.
ID_RODION_CLASH = "https://limbuscompany.wiki.gg/images/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Evade_Sprite.png"        # Ảnh lúc thắng/thua 1 pha Clash (/clash)
