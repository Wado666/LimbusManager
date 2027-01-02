"""Database các Nhân vật (Identity). Chỉ chứa dữ liệu, không có logic Discord."""
from core.models import Identity
import data.assets as assets

IDENTITY_DB = {
    "solemn lament": Identity(
        name="Solemn Lament",
        hp="135",
        atk="1-8",
        df="10-24",
        speed="15% extra turn",
        resists="Slash: 1.1x\nPierce: 0.8x\nBlunt: 1.3x",
        skills="**Solemn Lament for the Living:** 1 Dice, 1-20 DMG, 2 CD\n**Goodbye Now, A Sorrow In You:** 6 Dice, 1-75 DMG, 5 CD",
        image_url=assets.ID_SOLEMN_IDLE,
        attack_image_url=assets.ID_SOLEMN_ATK,
        evade_image_url=assets.ID_SOLEMN_EVD
    ),
    "ardor blossom": Identity(
        name="Ardor Blossom",
        hp="120",
        atk="3-7",
        df="15-25",
        speed="15% extra turn",
        resists="Slash: 0.9x\nPierce: 1.3x\nBlunt: 0.9x",
        skills="**E.G.O - A.B.S. Activation:** 4 Dice, 23-29 DMG, 3 CD\n**Drawn by Flame:** 1 Dice, 24-50 DMG, 10 CD",
        image_url=assets.ID_ARDOR_IDLE,
        attack_image_url=assets.ID_ARDOR_ATK,
        evade_image_url=assets.ID_ARDOR_EVD,
        can_burn=True  # Attack/Focus/EGO Tuyệt Kỹ (Sanity bình thường) trúng đòn -> áp 1 Bỏng cố định
    ),
    "heishou pack mao branch adept - faust": Identity(
        name="Heishou Pack Mao Branch Adept - Faust",
        hp="190",
        atk="22-32",
        df="40-55",
        speed="30% extra turn",
        resists="Slash: 0.5x\nPierce: 1.0x\nBlunt: 2.0x",
        skills="**Blinkstep:** 2 Dice, 3-11 DMG, 0 CD\n**Clearing the Path, My Lord.:** 2 Dice, 4-16 DMG, 0 CD\n**Traceless to Sight and Sound Alike.:** 3 Dice, 5-17 DMG, 0 CD\n**It Shall be Done.:** 2 Dice, 5-13 DMG, 0 CD",
        image_url=assets.ID_HEISHOU_IDLE,
        attack_image_url=assets.ID_HEISHOU_ATK,
        evade_image_url=assets.ID_HEISHOU_EVD
    ),
    "talisman": Identity(
        name="Talisman",
        hp="155",
        atk="6-8",
        df="12-23",
        speed="15% extra turn",
        resists="Slash: 1.1x\nPierce: 1.3x\nBlunt: 0.8x",
        skills="**Magnify Wound:** 1 Dice, 10-18 DMG, 1 CD\n**Rupturing Talisman:** 1 Dice, 16-25 DMG, 3 CD",
        image_url=assets.ID_TALISMAN_IDLE,
        attack_image_url=assets.ID_TALISMAN_ATK,
        evade_image_url=assets.ID_TALISMAN_EVD
    ),
    "butler": Identity(
        name="Butler",
        hp="101",
        atk="4-11",
        df="5-29",
        speed="10% extra turn",
        resists="Slash: 1.2x\nPierce: 0.6x\nBlunt: 1.0x",
        skills="**Knocking:** 2 Dice, 2-20 DMG, 1 CD\n**As Mistress Commands:** 2 Dice, 40-45 DMG, 4 CD",
        image_url=assets.ID_BUTLER_IDLE,
        attack_image_url=assets.ID_BUTLER_ATK,
        evade_image_url=assets.ID_BUTLER_EVD,
        block_image_url=assets.ID_BUTLER_BLK
    ),
    "contempt awe": Identity(
        name="Contempt AWE",
        hp="111",
        atk="5-10",
        df="10-30",
        speed="10% extra turn",
        resists="Slash: 0.9x\nPierce: 0.7x\nBlunt: 1.3x",
        skills="**Be Awed:** 2 Dice, 16-18 DMG, 2 CD\n**Cascading Gaze of Awe Underneath Contempt:** 5 Dice, 26-59 DMG, 7 CD",
        image_url=assets.ID_CONTEMPT_IDLE,
        attack_image_url=assets.ID_CONTEMPT_ATK,
        evade_image_url=assets.ID_CONTEMPT_EVD
    ),
    # =========================================================
    # Ryōshū (Blade of the House of Spiders) — BOSS GIỚI HẠN (từ bản cập nhật này) —
    # xem cogs/identity.py::RESTRICTED_IDENTITY_KEYS, data/identity_tiers.py (xếp WAW,
    # ngang Black Silence/Rien/Angelica/Shi Faust) + data/gacha_banners.py (loại khỏi
    # pool "Lệch"/Standard) + core/apoc_mobs.py & core/dungeon_battle.py::BOSS_ONLY_KEYS
    # (chỉ xuất hiện làm Boss Thoát Ra/Boss Dungeon, KHÔNG BAO GIỜ rơi vào pool quái/id
    # thường nữa). CHỈ Owner/Admin `/equip` được (hoặc `/grant_beta`) cho tới khi có
    # banner Rate-Up riêng — số liệu THẬT từ 2 nguồn:
    #   https://limbuscompany.wiki.gg/wiki/Blade_of_the_House_of_Spiders_Ry%C5%8Dsh%C5%AB
    #   https://www.prydwen.gg/limbus-company/identities/blade-of-the-house-of-spiders-ryoshu
    # HP 248, DEF 62 (quy đổi khoảng "55-70" theo convention df của bot), Speed 4-7
    # (bot chỉ có field "extra turn %", quy ước tạm "20% extra turn"), Resist Slash
    # Ineff.(0.5x) / Pierce Fatal(2.0x) / Blunt Normal(1.0x).
    # ⚠️ CẬP NHẬT (bản vá "7 Skill đầy đủ"): trước đây bot CHỈ giữ 4/7 Skill (bỏ "Slay
    # the Heavens - Tiansha", "Tripleslash - Echoshear", "Rend Space - Echoshear"). Từ
    # bản vá này bot giữ ĐỦ 7/7, sắp đúng thứ tự Skill 1→3 của game gốc. 3 Skill mới
    # được mô phỏng GIẢN LƯỢC (không phải port 1:1 công thức Coin thật, engine bot
    # không có đủ độ chi tiết per-Coin để làm điều đó — xem chi tiết từng skill bên
    # dưới + core/battle.py & core/dungeon_battle.py, khối "🕸️ RYŌSHŪ"):
    #
    #   • "Slay the Heavens - Tiansha" (S1-2): gốc là 1 Unopposed Attack CỐ Ý nhắm 1
    #     đồng minh The House of Spiders — bot TÁI DÙNG đúng đường trừ HP "player ->
    #     player" ĐÃ CÓ SẴN từ trước cho nhánh Ăn Mòn lệch mục tiêu (core/dungeon_battle.py
    #     ::_roll_corrosion_skill_outcome() + khối "target_id in self.players" trong
    #     resolve_turn()) — chỉ Dungeon (có đồng đội thật) mới có rủi ro này, KHÔNG cần
    #     đang Ăn Mòn: mỗi lần dùng Skill, RYOSHU_TIANSHA_ALLY_CHANCE (mặc định 50%) sẽ
    #     đánh trúng 1 đồng đội SỐNG ngẫu nhiên (loại trừ chính Ryōshū) THAY VÌ quái đã
    #     chọn — có message log RIÊNG ("🗡️ [TIANSHA] UNOPPOSED ATTACK!", KHÔNG lẫn với
    #     "MẤT KIỂM SOÁT" của Ăn Mòn) để người chơi hiểu đây là cơ chế cố ý của Skill,
    #     không phải bug. PvP (battle.py, không có đồng đội) LUÔN đánh thẳng đối thủ như
    #     bình thường — chưa wire phần ally-target ở battle.py vì PvP 1vs1 không có đồng
    #     đội nào để nhắm tới.
    #     ⚠️ CẬP NHẬT (nội tại Saikai [再会]): "Slay the Heavens - Tiansha" KHÔNG CÒN
    #     dùng TAY được qua `/skill` nữa (roll_skill() chặn với reason "ryoshu_locked",
    #     giống S3-3) — CHỈ tự động kích hoạt MIỄN PHÍ mỗi lần Ryōshū dùng `/evade` (dù
    #     né thành công hay thất bại đều tính), xem core/battle.py/core/dungeon_battle.py
    #     ::_maybe_ryoshu_saikai_evade_trigger() + core/models.py::get_ryoshu_passive_text().
    #     Skill vẫn giữ nguyên trong skill_list bên dưới (để 2 hàm trên tra ra dice/dmg),
    #     chỉ là con đường dùng tay đã bị khoá vĩnh viễn.
    #   • "Tripleslash - Echoshear" (S2-2) & "Rend Space - Echoshear" (S3-2): 2 biến thể
    #     nâng cấp CẦN String Severance — bot ĐÃ CÓ SẴN đúng cơ chế String Severance
    #     (player["string_severance"], 0-4 stack, +1/đồng đội tử trận trong Dungeon,
    #     xem core/dungeon_battle.py::resolve_turn() khối "newly_dead_players" +
    #     core/ui_helpers.py::string_severance_badge()) — 2 Skill này giờ TÁI DÙNG
    #     ĐÚNG stack đó làm điều kiện mở khoá (String Severance >= 1) thay vì thêm 1
    #     thanh số liệu MỚI trùng lặp. Vì String Severance CHỈ tồn tại trong Dungeon
    #     (PvP không có "đồng đội" nên luôn = 0), 2 Skill Echoshear này CHỈ dùng được
    #     trong Dungeon/World Corrosion (mirror ĐÚNG tinh thần gốc "sức mạnh trỗi dậy
    #     sau khi mất đồng đội") — ở PvP chúng bị khoá vĩnh viễn (reason
    #     "ryoshu_needs_severance", xem roll_skill()).
    #   Xem docstring đầu data/egos.py::EGO_DB["ryoshu blade"] để biết đầy đủ phần giản
    #   lược cơ chế còn lại (Entanglement, Poise, Bladetrail, Dihui Star's Blade...).
    # ⚠️ Ảnh (image_url/attack/evade/block/focus/clash) hiện ĐANG TRỐNG — xem
    # data/assets.py, khối "RYŌSHŪ (Blade of the House of Spiders)" để điền sau.
    # =========================================================
    "ryoshu blade": Identity(
        name="Ryōshū (Blade of the House of Spiders)",
        hp="2480",
        atk="60-110",
        df="75-200",
        speed="20% extra turn",
        resists="Slash: 0.5x\nPierce: 2.0x\nBlunt: 1.0x",
        skills=(
            "**Tripleslash:** 3 Dice, 62-1020 DMG, 1 CD\n"
            "**Slay the Heavens - Tiansha:** 1 Dice, 260-2600 DMG, 3 CD\n"
            "**Inevitable Termination:** 1 Dice, 64-1040 DMG, 1 CD\n"
            "**Tripleslash - Echoshear:** 2 Dice, 63-1050 DMG, 1 CD\n"
            "**Rend Space:** 1 Dice, 74-1510 DMG, 1 CD\n"
            "**Rend Space - Echoshear:** 2 Dice, 76-1750 DMG, 1 CD\n"
            "**Rend Space - String Connection:** 2 Dice, 78-1920 DMG, 1 CD"
        ),
        image_url=assets.ID_RYOSHU_BLADE_IDLE,
        attack_image_url=assets.ID_RYOSHU_BLADE_ATK,
        evade_image_url=assets.ID_RYOSHU_BLADE_EVD,
        block_image_url=assets.ID_RYOSHU_BLADE_BLK,
        secondary_attack_image_url=assets.ID_RYOSHU_BLADE_FOCUS,
        clash_image_url=assets.ID_RYOSHU_BLADE_CLASH,
        shin_image_url=assets.ID_RYOSHU_BLADE_SHIN,  # ⚠️ MỚI — ảnh riêng lúc Shin (心)
                                                       # active, xem data/assets.py.
        shin_status_image_url=assets.ID_RYOSHU_BLADE_SHIN_STATUS,  # ⚠️ MỚI — ảnh
                              # riêng cho /id LÚC Shin (心) đang active (KHÁC ảnh
                              # trigger shin_image_url ở trên), xem data/assets.py.
    ),
    # =========================================================
    # RODION (The House of Spiders: The Thumb Nursefather) — Season 7, 3-Star (2026.06.25).
    # ID GIVE-ONLY, tính là Boss Id (WAW, xem data/identity_tiers.py) nhưng KHÔNG xuất hiện
    # trong Dungeon/Đợt Tràn (xem DUNGEON_EXCLUDED_KEYS ở core/dungeon_battle.py). Cơ chế riêng
    # (Eye of Precognition, Acceleration Round, Overheat, Game Target, Disposal, La Spada...)
    # nằm ở core/rodion.py. Số liệu gốc wiki.gg: HP 263, DEF 65, Speed 4~7, Slash Ineff 0.5x /
    # Pierce Normal 1x / Blunt Fatal 2x, Stagger 60%. HP/DEF nhân theo mặt bằng Ryōshū.
    # ⚠️ DMG min = Atk Weight thật trên thẻ; DMG max = số cân bằng tự đặt theo thang Ryōshū.
    # Dice = số Coin trên thẻ. Ảnh attack/evade/block/focus/clash CHƯA có -> tự fallback về
    # image_url (điền sau).
    # =========================================================
    "the thumb nursefather - rodion": Identity(
        name="The House of Spiders: The Thumb Nursefather Rodion",
        hp="2630",
        atk="55-100",
        df="70-200",
        speed="20% extra turn",
        resists="Slash: 0.5x\nPierce: 1.0x\nBlunt: 2.0x",
        skills=(
            "**Colpi di Taglio:** 2 Dice, 67-1000 DMG, 1 CD\n"
            "**Sezionatura di Coniglio:** 2 Dice, 67-1200 DMG, 2 CD\n"
            "**I'll Gladly Blast a Hole Through Ya:** 3 Dice, 68-1500 DMG, 2 CD\n"
            "**Sezionatura di Cervo:** 3 Dice, 68-1700 DMG, 2 CD\n"
            "**Sezionatura di Elefante:** 4 Dice, 69-2000 DMG, 3 CD\n"
            "**Disposal:** 5 Dice, 70-2600 DMG, 0 CD"
        ),
        image_url="https://limbuscompany.wiki.gg/images/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Idle_Animation.gif",
        attack_image_url=assets.ID_RODION_ATK,
        evade_image_url=assets.ID_RODION_EVD,
        block_image_url=assets.ID_RODION_BLK,
        secondary_attack_image_url=assets.ID_RODION_FOCUS,
        clash_image_url=assets.ID_RODION_CLASH,
        shin_image_url=assets.ID_RODION_SHIN,
        shin_status_image_url=assets.ID_RODION_SHIN_STATUS,
    ),
    "priest": Identity(
        name="Priest",
        hp="175",
        atk="4-6",
        df="20-40",
        speed="5% extra turn",
        resists="Slash: 0.9x\nPierce: 0.9x\nBlunt: 0.9x",
        skills="**Sacrifice for the Family:** 1 Dice, 7-18 DMG, 2 CD\n**Suffocating Guilt:** 2 Dice, 10-20 DMG, 3 CD\n**The Unforgivable Sin:** 4 Dice, 28-30 DMG, 5 CD",
        image_url=assets.ID_PRIEST_IDLE,
        attack_image_url=assets.ID_PRIEST_ATK,
        evade_image_url=assets.ID_PRIEST_EVD
    ),
    "sancho": Identity(
        name="Sancho",
        hp="100",
        atk="8-12",
        df="12-20",
        speed="10% extra turn",
        resists="Slash: 0.8x\nPierce: 1.2x\nBlunt: 1.2x",
        skills="**Let All Blossom Free:** 2 Dice, 18-20 DMG, 1 CD\n**Laughters Will Subside:** 1 Dice, 3-16 DMG, 1 CD\n**I Shall Impale:** 4 Dice, 15-35 DMG, 3 CD",
        image_url=assets.ID_SANCHO_IDLE,
        attack_image_url=assets.ID_SANCHO_ATK,
        secondary_attack_image_url=assets.ID_SANCHO_SEC_ATK,
        evade_image_url=assets.ID_SANCHO_EVD,
        block_image_url=assets.ID_SANCHO_BLK
    ),
    # ---------------------------------------------------------------
    # BOSS ID — The Black Silence (Roland / Angelica, Library of Ruina)
    # HP gốc trên thẻ boss là 1200 — theo yêu cầu, bản DÙNG ĐỂ /equip này đổi
    # xuống 400 để cân bằng khi chơi PvP/Dungeon như 1 Danh Tính bình thường.
    # 7 Skill dưới đây là Skill THƯỜNG (chưa Distortion). Sau khi biến hình
    # (Sanity âm + dùng /ego) mở khoá thêm 14 Skill Distortion riêng — xem
    # data/egos.py -> EGO_DB["the black silence"]["corrosion_skills"].
    # Lưu ý: 2 Skill "Wheels Industry" và "Furioso" trong ảnh gốc ghi "0 Dice"
    # (nghĩa là trúng chắc chắn không cần roll trong game gốc) — engine bot
    # hiện bắt buộc tối thiểu 1 Dice để có thể gây sát thương, nên đã đổi
    # thành 1 Dice (giá trị DMG giữ nguyên vì min=max nên không đổi kỳ vọng).
    # ---------------------------------------------------------------
    "the black silence": Identity(
        name="The Black Silence",
        hp="2000",
        atk="75-150",
        df="60-125",
        speed="5% stun chance",
        resists="Slash: 0.7x\nPierce: 0.7x\nBlunt: 0.7x",
        skills=(
            "**Crystal Atelier:** 1 Dice, 150-2500 DMG, 2 CD\n"
            "**Ranga Workshop:** 3 Dice, 300-1100 DMG, 3 CD\n"
            "**Allas Workshop:** 1 Dice, 150-2500 DMG, 2 CD\n"
            "**Atelier Logic:** 1 Dice, 300-3000 DMG, 3 CD\n"
            "**Wheels Industry:** 1 Dice, 3000-3000 DMG, 4 CD\n"
            "**Durandal:** 4 Dice, 100-900 DMG, 3 CD\n"
            "**Furioso:** 1 Dice, 5000-5000 DMG, 5 CD\n"
            "**Old Boys Workshop:** 1 Dice, 40-2800 DMG, 2 CD\n"
            "**Mook Workshop:** 1 Dice, 80-2500 DMG, 2 CD"
        ),
        image_url=assets.ID_BLACKSILENCE_IDLE,
        attack_image_url=assets.ID_BLACKSILENCE_ATK,
        evade_image_url=assets.ID_BLACKSILENCE_EVD,
    ),
    "the index nursefather - rien": Identity(
        name="The Index Nursefather - Rien",
        hp="435",
        atk="10-20",
        df="44-88",
        speed="15% extra turn",
        resists="Slash: 1.2x\nPierce: 0.9x\nBlunt: 0.9x",
        # NOTE (fixed 2026-07-17, lần 5): Skill 1 Phase 1 vốn tên "Lay the Blade on its Side"
        # nhưng KHÔNG có ảnh card riêng thật (asset ID_RIEN_SKILL1 bị gán nhầm dùng chung
        # ảnh với Phase 2 Skill 3 — xem note trong egos.py/assets.py). Đã đổi tên Skill 1
        # thành "With Tempered Secret, Cut the Form" để khớp ĐÚNG với ảnh card thật đang
        # có sẵn (egos.py::skill_images["With Tempered Secret, Cut the Form"]).
        # NOTE (fixed 2026-07-17, lần 7): Ảnh card thật hiện rõ "3 (icon) +3" ngay dưới
        # Atk Weight = Base Power 3, bonus +3 mỗi xu -> mỗi xu dao động 3-6 sát thương.
        # Với 4 xu (đã xác nhận ở note lần 6): dải DMG = 4x3=12 (min) tới 4x6=24 (max).
        # Đã sửa từ "4-16 DMG" (số cũ không có căn cứ từ ảnh) thành "12-24 DMG" cho khớp
        # đúng số liệu thật trên card. CD (1) giữ nguyên vì ảnh không có thông tin hồi chiêu.
        skills=(
            "**With Tempered Secret, Cut the Form:** 4 Dice, 12-24 DMG, 1 CD\n"
            "**Stab the Silence's Heart:** 4 Dice, 12-24 DMG, 3 CD\n"
            "**Destroy the Sound:** 4 Dice, 12-24 DMG, 3 CD\n"
            "**Furioso-Replica:** 5 Dice, 20-40 DMG, 2 CD"
        ),
        phase2_skills=(
            "**Destroy the Sound, Crush Flat the Thought:** 4 Dice, 15-30 DMG, 2 CD\n"
            "**Stab the Heart of Silence, Penetrate the Memory:** 4 Dice, 15-30 DMG, 2 CD\n"
            "**With Tempered Secret, Cut the Form:** 4 Dice, 15-30 DMG, 2 CD\n"
            "**Furioso [Crescendo]:** 5 Dice, 25-50 DMG, 2 CD\n"
            "**Furioso [Lacrimosa-Crescendo]:** 5 Dice, 30-60 DMG, 2 CD"
        ),
        phase2_image_urls={
            "transition": assets.ID_RIEN_PHASE2_TRANSITION,
            "transition_sub2": assets.ID_RIEN_PHASE2_2_TRANSITION,
            "idle": assets.ID_RIEN_P2_IDLE,
            "attack": assets.ID_RIEN_P2_ATK,
            "evade": assets.ID_RIEN_P2_EVD,
            "block": assets.ID_RIEN_P2_BLK,
            "focus": assets.ID_RIEN_P2_FOCUS,
            "idle_sub2": assets.ID_RIEN_P2_2_IDLE,
        },
        image_url=assets.ID_RIEN_IDLE,
        attack_image_url=assets.ID_RIEN_ATK,
        secondary_attack_image_url=assets.ID_RIEN_FOCUS,
        evade_image_url=assets.ID_RIEN_EVD,
        block_image_url=assets.ID_RIEN_BLK
    ),
    # ---------------------------------------------------------------
    # SHI FAUST — Shi Assoc. East Section 3 (costume của Faust), id FREE — không nằm
    # trong RESTRICTED_IDENTITY_KEYS (cogs/identity.py) nên AI CŨNG /equip được ngay,
    # không cần roll Gacha trước (giống Ardor Blossom / Heishou Pack Adept).
    #
    # ⚠️ SỐ LIỆU LẤY TỪ ẢNH THẺ NHÂN VẬT NGƯỜI DÙNG GỬI + CHỈ SỐ NGƯỜI DÙNG CHO SẴN:
    #   - HP/ATK/Speed/DF: dùng ĐÚNG số người dùng cho ("hp 229, atk 3-7, speed 15%, def
    #     59-65") — ảnh gốc chỉ hiện DEF dạng 1 số cố định (59, Uptie IV) chứ không phải
    #     dải số như format DF của bot, nên "59-65" là số bạn tự chốt để khớp định dạng.
    #   - Resists: ảnh ghi theo thứ tự cột "Normal x1 / Ineff. x0.5 / Fatal x2" — quy đổi
    #     sang đúng thứ tự Slash/Pierce/Blunt chuẩn của bot (giống mọi id khác).
    #   - Skill Dice = đúng số "Amt." trên thẻ (x3/x2/x1). DMG min-max LẤY THẲNG 2 số
    #     "Base Power" và "Base Power + Coin Power" hiện trên thẻ (VD Cleave: 4 và +4 ->
    #     4-8 DMG) theo đúng yêu cầu "không cần quan tâm công thức" — KHÔNG tự nhân thêm
    #     theo số xu như công thức thật của Limbus Company.
    #   - Cooldown (CD): ảnh KHÔNG hiện thông tin hồi chiêu -> tự đặt tạm 1/2/3 CD tăng
    #     dần theo Skill 1/2/3 (theo mặt bằng chung các id khác trong bot). Sửa lại nếu
    #     bạn có số CD thật khác.
    # ---------------------------------------------------------------
    # ---------------------------------------------------------------
    # DẠNG TẦM XA (Ready to Loose) của Shi Faust — chuyển đổi qua nút bấm ở !id / /id
    # (mặc định luôn vào trận ở Cận Chiến, xem cogs/identity.py -> ShiFaustFormView).
    # Chỉ ATK đổi (30-40, số người dùng cho trực tiếp), HP/DF/Speed/Resists GIỮ NGUYÊN.
    # Skill 1 "Cleave" + Skill 2 "Positioning Maneuver" GIỮ NGUYÊN y hệt Cận Chiến; CHỈ
    # Skill 3 đổi từ "Glimmering Bow" sang "Bow's Glimmer [閃弓]" — số liệu lấy thẳng từ
    # ảnh thẻ skill (Base Power 4, Coin Power +4 -> 4-8 DMG; "Amt. x0" trên thẻ = quy ước
    # giống 2 Skill "0 Dice" của The Black Silence, engine bot đổi thành 1 Dice tối thiểu
    # để vẫn gây được sát thương — xem note tương tự trong entry "the black silence" phía
    # trên), CD giữ nguyên 3 để không đổi nhịp hồi chiêu so với bản Cận Chiến.
    # ---------------------------------------------------------------
    "shi faust": Identity(
        name="Shi Faust",
        hp="229",
        atk="30-40",
        df="59-65",
        speed="15% extra turn",
        resists="Slash: 1x\nPierce: 0.5x\nBlunt: 2x",
        skills=(
            "**Cleave:** 3 Dice, 40-80 DMG, 1 CD\n"
            "**Positioning Maneuver:** 2 Dice, 40-80 DMG, 1 CD\n"
            "**Glimmering Bow:** 1 Dice, 40-70 DMG, 1 CD"
        ),
        image_url=assets.ID_SHIFAUST_IDLE,
        attack_image_url=assets.ID_SHIFAUST_ATK,
        evade_image_url=assets.ID_SHIFAUST_EVD,
        block_image_url=assets.ID_SHIFAUST_BLK,
        ranged_atk="5-10",
        ranged_skills=(
            "**Cleave:** 3 Dice, 40-80 DMG, 1 CD\n"
            "**Positioning Maneuver:** 2 Dice, 40-80 DMG, 1 CD\n"
            "**Bow's Glimmer [閃弓]:** 1 Dice, 40-80 DMG, 1 CD"
        ),
        ranged_image_urls={
            "idle": assets.ID_SHIFAUST_RANGED_IDLE,
            "attack": assets.ID_SHIFAUST_RANGED_ATK,
            "focus": assets.ID_SHIFAUST_RANGED_FOCUS,
            "evade": assets.ID_SHIFAUST_RANGED_EVD,
            "block": assets.ID_SHIFAUST_RANGED_BLK,
        },
    ),
    # ---------------------------------------------------------------
    # ANGELICA (Library of Ruina) — BETA. KHÔNG nằm trong data/sinners.py (không
    # phải 1 trong 12 Sinner, giống "the black silence"/"the index nursefather -
    # rien") và KHÔNG có mặt trong bất kỳ banner Gacha nào (data/gacha_banners.py)
    # cho tới khi banner riêng "Target Extraction: Angelica" mở chính thức — xem
    # cogs/identity.py::RESTRICTED_IDENTITY_KEYS, id này CHỈ Owner/Admin equip
    # được trong lúc beta test.
    #
    # Stat quy đổi từ card thật (Resist "Ineffective" cả 6 ô -> giảm đều 40% mọi
    # loại sát thương/Stagger, engine không có hệ Stagger resist riêng nên chỉ áp
    # dụng cho DMG). Speed 2-4 trên card gốc thấp hơn hẳn mặt bằng chung ("extra
    # turn") -> quy đổi thành mô tả phòng thủ thuần, không cộng % lượt phụ nào.
    # ---------------------------------------------------------------
    "angelica": Identity(
        name="Angelica",
        hp="2000",
        atk="75-100",
        df="70-200",
        speed="Chậm, thiên phòng thủ (Speed gốc 2-4, không có lượt phụ)",
        resists="Slash: 0.6x\nPierce: 0.6x\nBlunt: 0.6x",
        skills=(
            "**Ashen Bond:** 2 Dice, 100-1800 DMG, 1 CD\n"
            "**Unstable Bond:** 1 Dice, 120-2000 DMG, 1 CD\n"
            "**Zelkova Workshop:** 5 Dice, 240-940 DMG, 2 CD (Trúng đích: Gây 3 Chảy Máu lượt sau; "
            "gây thêm 5 Sát Thương Choáng lên mục tiêu)\n"
            "**Allas Workshop:** 3 Dice, 140-1240 DMG, 2 CD (Bắt đầu Clash: giảm Power toàn bộ xúc xắc "
            "mục tiêu -2; Trúng đích: cho đồng minh máu cao nhất +1 Sức Mạnh / +2 Giáp lượt sau)\n"
            "**Atelier Logic:** 2 Dice, 120-2000 DMG, 2 CD (Trúng đích: Gây 1 Trói Buộc + 1 Tê Liệt lượt sau)\n"
            "**Wheels Industry:** 1 Dice, 3000-3000 DMG, 3 CD\n"
            "**Vigilant Stand:** 3 Dice, 120-1200 DMG, 2 CD"
        ),
        image_url=assets.ID_ANGELICA_IDLE,
        # Attack/Focus/Clash đều tự RANDOM giữa 2 ảnh Attack sẵn có (ID_ANGELICA_ATK,
        # ID_ANGELICA_FOCUS) mỗi lần đọc — xem core/models.py::_pick_image()/Identity
        # (attack_image_url & secondary_attack_image_url là @property random khi truyền
        # list[str]). Attack và Clash CÙNG dùng attack_image_url (core/battle.py::_attack_image
        # gộp chung 2 action này khi is_focus=False); Focus dùng secondary_attack_image_url
        # riêng — cả 2 field trỏ chung 1 pool nên cả 3 hành động đều đổi qua đổi lại độc lập
        # nhau giữa đúng 2 ảnh này. CHỈ áp dụng khi CHƯA Đeo Mặt Nạ — lúc ĐANG Đeo Mặt Nạ,
        # Attack/Clash/Focus/Block/Evade đều bị override sang bộ ảnh masked riêng
        # (ID_ANGELICA_ATK_MASKED_1/_2, ID_ANGELICA_FOCUS_MASKED, ID_ANGELICA_BLK_MASKED,
        # ID_ANGELICA_EVD_MASKED — xem core/battle.py/core/dungeon_battle.py).
        attack_image_url=[assets.ID_ANGELICA_ATK, assets.ID_ANGELICA_FOCUS],
        secondary_attack_image_url=[assets.ID_ANGELICA_ATK, assets.ID_ANGELICA_FOCUS],
        evade_image_url=assets.ID_ANGELICA_EVD,
        block_image_url=assets.ID_ANGELICA_BLK,
    ),

    # =========================================================
    # MORTENAX BLADE — OC re-skin theo nhân vật Honkai: Star Rail (Path Nihility,
    # hệ Fire, dùng kiếm/lưỡi kiếm -> mọi đòn Slash, xem data/damage_kit.py). Nhân vật
    # KHÔNG THỂ Block LẪN Evade (df để 0-0, engine tự chặn CẢ 2 lệnh — xem
    # core/mortenax.py::cannot_block()/cannot_evade(), enforced ở cogs/combat.py),
    # dùng được MỌI Skill kể cả Sanity ở mức -45 (Nhục Thân Bất Hoại, Huyết Hỏa,
    # Karma, Infinite Fury, biến hình "Blazing Flames"... đã wire đầy đủ ở
    # core/mortenax.py + battle.py/dungeon_battle.py).
    #
    # ✅ #4/#5 — "Flame Charge" giờ CÓ cơ chế thật: dmg khai bên dưới (200-200) là mức
    # roll GỐC (TRƯỚC nhân), engine (core/mortenax.py::skill_hp_cost()/
    # FLAME_CHARGE_DMG_MULTIPLIER, wiring ở battle.py/dungeon_battle.py::roll_skill())
    # TỰ rút thêm 200 HP (ưu tiên Huyết Hỏa; BẢN SỬA 27/08/2026: 25 -> 200) VÀ nhân x3
    # dmg ngay khi thi triển -> ra đúng 600-600 sát thương thật cuối cùng. CÙNG lúc còn
    # trừ thêm 10 Tinh Thần (core/mortenax.py::FLAME_CHARGE_SANITY_DRAIN, kẹp sàn -45)
    # — ĐỘC LẬP với chi phí HP, xem drain_flame_charge_sanity(). KHÔNG còn là
    # placeholder tĩnh — đổi số ở đây (dmg gốc) sẽ tự động đổi theo đúng tỉ lệ x3 khi
    # cast, không cần sửa gì thêm ở core/mortenax.py trừ khi muốn đổi HẲN hệ số
    # nhân/chi phí HP/Tinh Thần.
    # ⚠️ Ảnh: mọi field ảnh đang để "TODO_IMAGE_URL" — thay bằng assets.ID_MORTENAX_...
    # thật (khai trong data/assets.py) trước khi bot chạy thật.
    # =========================================================
    "mortenax blade": Identity(
        name="Mortenax Blade",
        hp="1999",
        atk="55-90",
        df="0-0",  # "Nhân vật không thể block" — /block VÀ /evade đã bị khoá hẳn ở tầng
                   # engine (core/mortenax.py::cannot_block()/cannot_evade()), 0-0 chỉ
                   # còn là giá trị placeholder vô hại (không roll tới được nữa).
        speed="Chậm",
        resists="Slash: 0.8x\nPierce: 0.8x\nBlunt: 0.8x",
        skills=(
            # ⚠️ "200-200 DMG" là mức roll GỐC (TRƯỚC nhân) — SKILL_PATTERN (models.py) chỉ
            # parse ĐÚNG format "N Dice, X-Y DMG, Z CD", chèn thêm chữ giữa "DMG" và "CD"
            # sẽ làm parse_skills() bỏ qua HẲN dòng này (im lặng, không crash — nhưng
            # Flame Charge sẽ biến mất khỏi skill_list). Giải thích "x3 dmg thật" + "-10
            # Tinh Thần" đã ghi ở comment phía trên Identity này, KHÔNG nhét vào chuỗi skills.
            "**Flame Charge:** 1 Dice, 200-200 DMG, 0 CD\n"
            "**Sword Dance:** 3 Dice, 100-500 DMG, 3 CD\n"
            "**Blood Feast:** 2 Dice, 200-2500 DMG, 10 CD"
        ),
        image_url="https://cdn.discordapp.com/attachments/1517544848918450191/1542418179299475476/image.png?ex=6a91285e&is=6a8fd6de&hm=6624a93963b793abb6305a3791894d763c128322c1dc1afb0d1c0dc99871f47d&",
        attack_image_url="https://cdn.discordapp.com/attachments/1517544848918450191/1542418454080921630/image.png?ex=6a9128a0&is=6a8fd720&hm=29b990dce1b412f346c0c4d44d8dab8a78b891d62330b11743349eeeea5dd037&",
        secondary_attack_image_url="https://cdn.discordapp.com/attachments/1517544848918450191/1542427165918892132/1d02bb3eb116aa7ac14f67102aac2ae7.png?ex=6a9130bd&is=6a8fdf3d&hm=7b9da2fbf33f4a1fd6cfa3572d3c62deabb192ea2e1c60b06e0731e98750be07&",  # ảnh dùng khi tung "Đòn Tụ Lực" (/focus)
        clash_image_url="https://cdn.phototourl.com/free/2026-08-29-e610d4de-fe88-4a50-8f9f-26583bb23988.png",             # ảnh dùng khi thắng Clash (/clash)
        # ⚠️ KHÔNG khai evade_image_url/block_image_url — Mortenax Blade "Nhục Thân Bất
        # Hoại" bị khoá HẲN /block LẪN /evade (xem core/mortenax.py::cannot_block()/
        # cannot_evade(), enforced ở cogs/combat.py) nên 2 ảnh này KHÔNG BAO GIỜ được
        # hiển thị — cố ý để trống thay vì "TODO_IMAGE_URL" chết, tự fallback về
        # image_url chính (xem models.py::Identity.evade_image_url/block_image_url).

        # --- Bộ Skill Phase 2 (mở khoá sau khi dùng EGO "Fornax Ex Corpore" để biến
        # thành Mortenax Blade "Blazing Flames") — dùng field phase2_skills có sẵn
        # trong core/models.py (giống cơ chế biến hình của Angelica/Rien). "FACE ME"
        # không gây sát thương thật (0-0 DMG placeholder) — Phase 2 phải tự chặn roll
        # dmg thật cho Skill này và thay bằng hiệu ứng khiêu khích + Karma riêng.
        phase2_skills=(
            "**A Rain of Blades Seals Fate:** 3 Dice, 399-599 DMG, 3 CD\n"
            "**FACE ME:** 1 Dice, 0-0 DMG, 0 CD"
        ),
        # ⚠️ Key ĐÚNG quy ước dùng chung với Rien (xem entry "the index nursefather -
        # rien" ở trên) — "idle" (dùng ở /id + embed trạng thái), "attack"/"focus"
        # (dùng ở _attack_image() lúc /attack, /clash, /focus), "transition" (dùng
        # NGAY khoảnh khắc vừa biến hình, hiện trong embed /ego — xem
        # core/battle.py::_roll_ego_mortenax() / core/dungeon_battle.py cùng tên).
        # KHÔNG dùng "image_url"/"attack_image_url" như bản trước (2 tên đó không
        # khớp bất kỳ chỗ đọc nào ở battle.py/dungeon_battle.py/identity.py, nên dù
        # điền ảnh thật vào cũng không bao giờ hiển thị được).
        phase2_image_urls={
            "transition": "https://static2.klipy.com/ii/4493325008d34b7bf8cd6813cd5c1619/ba/72/AyBPAUWtXxUeD1svSi.gif",  # ảnh lúc VỪA biến hình "Blazing Flames" (embed /ego)
            "idle": "https://cdn.discordapp.com/attachments/1517544848918450191/1542427925767528509/image.png?ex=6a913172&is=6a8fdff2&hm=54195fe0686e3ebd4cc4c221ea6f6b4ee65304e2abff043e9085682882ad4db9&",        # ảnh trạng thái persistent — /id, embed trạng thái
            "attack": "https://cdn.discordapp.com/attachments/1517544848918450191/1542418454080921630/image.png?ex=6a9128a0&is=6a8fd720&hm=29b990dce1b412f346c0c4d44d8dab8a78b891d62330b11743349eeeea5dd037&",      # ảnh /attack, /clash lúc đang Blazing Flames
            "focus": "https://cdn.discordapp.com/attachments/1517544848918450191/1542427165918892132/1d02bb3eb116aa7ac14f67102aac2ae7.png?ex=6a9130bd&is=6a8fdf3d&hm=7b9da2fbf33f4a1fd6cfa3572d3c62deabb192ea2e1c60b06e0731e98750be07&",       # ảnh /focus (Đòn Tụ Lực) lúc đang Blazing Flames
            # ⚠️ Không khai "evade"/"block" ở Phase 2 — cùng lý do phase 1 ở trên,
            # Blazing Flames vẫn là Mortenax Blade nên vẫn bị khoá /block VÀ /evade
            # y hệt (cannot_block()/cannot_evade() không quan tâm transformed hay
            # không, luôn chặn tuyệt đối).
        },
    ),
}

# 💗 Đăng ký QoH Don từ data/qoh_don_kit.py (một nguồn dữ liệu duy nhất)
try:
    from data import qoh_don_kit as _qoh_kit
    if _qoh_kit.QOH_KEY not in IDENTITY_DB:
        IDENTITY_DB[_qoh_kit.QOH_KEY] = Identity(
            name="Lobotomy E.G.O::In the Name of Love and Hate Don Quixote",
            hp=str(_qoh_kit.HP),
            atk=_qoh_kit.atk_range_text(),
            df=str(_qoh_kit.DEFENSE_LEVEL),
            resists=_qoh_kit.RESISTS_TEXT,
            skills=_qoh_kit.identity_skills_text("plus"),
            phase2_skills=_qoh_kit.identity_skills_text("minus"),
            speed=f"{_qoh_kit.SPEED[0]}~{_qoh_kit.SPEED[1]}",
            image_url=_qoh_kit.IMG.get("plus_idle") or "",
            attack_image_url=_qoh_kit.IMG.get("plus_attack") or "",
            secondary_attack_image_url=_qoh_kit.IMG.get("plus_focus") or "",
            evade_image_url=_qoh_kit.IMG.get("plus_evade") or "",
            block_image_url=_qoh_kit.IMG.get("plus_block") or "",
            phase2_image_urls={
                "idle": _qoh_kit.IMG.get("minus_idle") or "",
                "attack": _qoh_kit.IMG.get("minus_attack") or "",
                "focus": _qoh_kit.IMG.get("minus_focus") or "",
                "evade": _qoh_kit.IMG.get("minus_evade") or "",
                "block": _qoh_kit.IMG.get("minus_block") or "",
                "transition": _qoh_kit.IMG.get("transition") or "",
            },
        )
except Exception as _exc:
    print(f"[identities] Bỏ qua QoH Don: {_exc}")

# 🗡️ Đăng ký KoD / Sword Rodion từ data/sword_rodion_kit.py (một nguồn dữ liệu duy nhất)
try:
    from data import sword_rodion_kit as _sword_kit
    if _sword_kit.SWORD_KEY not in IDENTITY_DB:
        IDENTITY_DB[_sword_kit.SWORD_KEY] = Identity(
            name="Lobotomy E.G.O::The Sword Sharpened with Tears Rodion",
            hp=str(_sword_kit.HP),
            atk=_sword_kit.atk_range_text(),
            df=str(_sword_kit.DEFENSE_LEVEL),
            resists=_sword_kit.RESISTS_TEXT,
            skills=_sword_kit.identity_skills_text("blessing"),
            phase2_skills=_sword_kit.identity_skills_text("despair"),
            speed=f"{_sword_kit.SPEED[0]}~{_sword_kit.SPEED[1]}",
            image_url=_sword_kit.IMG.get("blessing_idle") or "",
            attack_image_url=_sword_kit.IMG.get("blessing_attack") or "",
            secondary_attack_image_url=_sword_kit.IMG.get("blessing_focus") or "",
            evade_image_url=_sword_kit.IMG.get("blessing_evade") or "",
            block_image_url=_sword_kit.IMG.get("blessing_block") or "",
            phase2_image_urls={
                "idle": _sword_kit.IMG.get("despair_idle") or "",
                "attack": _sword_kit.IMG.get("despair_attack") or "",
                "focus": _sword_kit.IMG.get("despair_focus") or "",
                "evade": _sword_kit.IMG.get("despair_evade") or "",
                "block": _sword_kit.IMG.get("despair_block") or "",
                "transition": _sword_kit.IMG.get("transition") or "",
            },
        )
except Exception as _exc:
    print(f"[identities] Bỏ qua KoD Rodion: {_exc}")

# 🌸 Đăng ký Don Index từ data/don_kit.py (HP / Defense Level / kháng theo wiki, cấp 65)
try:
    from data import don_kit as _don_kit
    if _don_kit.DON_KEY not in IDENTITY_DB:
        _don_s11 = _don_kit.ALL[_don_kit.NAMES["1-1"]]
        IDENTITY_DB[_don_kit.DON_KEY] = Identity(
            name="The Index Proxy - Effloresced E.G.O::Procuration Don Quixote",
            hp="231",
            atk=f"{_don_s11['base']}-{_don_s11['base'] + _don_s11['coin'] * _don_kit.n_coins(_don_kit.NAMES['1-1'])}",
            df="67",
            resists="Slash: 0.5x\nPierce: 2.0x\nBlunt: 1.0x",
            skills=_don_kit.identity_skills_text("base"),
            phase2_skills=_don_kit.identity_skills_text("effloresced"),
            speed="3~6",
            image_url=_don_kit.image("idle"),
            attack_image_url=_don_kit.image("attack"),
            secondary_attack_image_url=_don_kit.image("focus") or _don_kit.image("attack"),
            evade_image_url=_don_kit.image("evade"),
            block_image_url=_don_kit.image("block"),
            phase2_image_urls={k: _don_kit.image(k, "effloresced") for k in ("idle", "attack", "focus", "evade", "block")}
            | {"transition": _don_kit.IMG.get("transition") or ""},
        )
except Exception as _exc:
    print(f"[identities] Bỏ qua Don Index: {_exc}")

# 🪙 Gán Coin Type (Normal/Unbreakable/Counter/Follow-Up/Lucky/AOE — xem
# core/coin_types.py) lên từng Skill vừa parse ở trên, theo bản DRAFT trong
# data/coin_kit.py. Đặt Ở CUỐI file, SAU khi IDENTITY_DB đã build xong toàn bộ —
# apply_coin_kit() chỉ gán field skill.coin_types (list, per-Dice), KHÔNG tự đổi hành vi chiến đấu (xem
# docstring apply_coin_kit()); an toàn để import dù core/battle.py/core/dungeon_battle.py
# chưa đọc field này.
from data.coin_kit import apply_coin_kit  # import cuối file để tránh phá thứ tự định nghĩa IDENTITY_DB ở trên

apply_coin_kit(IDENTITY_DB)

# ⚔️ Gán Damage Type (Slash/Pierce/Blunt — xem core/damage_types.py) lên từng Skill +
# atk_damage_type/ranged_atk_damage_type của từng Identity, theo data/damage_kit.py —
# CÙNG chỗ, NGAY SAU apply_coin_kit() ở trên (thứ tự giữa 2 lệnh này không quan trọng,
# 2 field coin_type/damage_type độc lập nhau). Cũng chỉ gán DỮ LIỆU thuần, không tự đổi
# hành vi chiến đấu.
from data.damage_kit import apply_damage_kit

apply_damage_kit(IDENTITY_DB)

# Vergilius (storyteller, chỉ Owner/Admin) — Skill = data/vergilius_kit.py, dạng E.G.O nằm ở phase2_skills
from data import vergilius_kit
IDENTITY_DB[vergilius_kit.KEY] = Identity(
    name=vergilius_kit.NAME, hp=vergilius_kit.HP, atk=vergilius_kit.ATK, df=vergilius_kit.DEF,
    speed=vergilius_kit.SPEED_TEXT, resists=vergilius_kit.RESISTS, skills=vergilius_kit.skills_text(),
    phase2_skills=vergilius_kit.skills_text(ego=True),
    image_url=vergilius_kit.image("idle"), attack_image_url=vergilius_kit.image("attack"),
    evade_image_url=vergilius_kit.image("evade"), block_image_url=vergilius_kit.image("block"),
    phase2_image_urls={k: vergilius_kit.image(k, True) for k in ("idle", "attack", "evade", "block")},
)

for _sk in getattr(IDENTITY_DB[vergilius_kit.KEY], "phase2_skill_list", ()) or ():   # xu E.G.O = Unbreakable
    _sk.coin_types = ["unbreakable"] * _sk.dice

# Garion (storyteller, chỉ Owner/Admin)
from data import garion_kit
IDENTITY_DB[garion_kit.KEY] = Identity(
    name=garion_kit.NAME, hp=garion_kit.HP, atk=garion_kit.ATK, df=garion_kit.DEF,
    speed=garion_kit.SPEED_TEXT, resists=garion_kit.RESISTS, skills=garion_kit.skills_text(),
    image_url=garion_kit.IMAGE_URL, attack_image_url=garion_kit.ATTACK_IMAGE_URL,
    evade_image_url=garion_kit.EVADE_IMAGE_URL,
)

# Color Fixer: Kali - The Red Mist
from data import kali_kit
IDENTITY_DB[kali_kit.KEY] = Identity(
    name=kali_kit.NAME, hp=kali_kit.HP, atk=kali_kit.ATK, df=kali_kit.DEF,
    speed=kali_kit.SPEED_TEXT, resists=kali_kit.RESISTS, skills=kali_kit.skills_text(),
    phase2_skills=kali_kit.skills_text(ego=True), phase2_image_urls=dict(kali_kit.EGO_IMG),
    image_url=kali_kit.IMG["idle"], attack_image_url=kali_kit.IMG["attack"],
    evade_image_url=kali_kit.IMG["evade"], block_image_url=kali_kit.IMG["block"],
)
for _sk in list(getattr(IDENTITY_DB[kali_kit.KEY], "skill_list", ()) or ()) + list(getattr(IDENTITY_DB[kali_kit.KEY], "phase2_skill_list", ()) or ()):
    if _sk.name in kali_kit.SKILLS:
        _sk.damage_type = kali_kit.SKILLS[_sk.name][5]