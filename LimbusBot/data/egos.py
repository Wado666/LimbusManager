"""Database chứa thông tin các kỹ năng E.G.O.

--- QUY TẮC BALANCE (đã chỉnh lại theo yêu cầu) ---
1) EGO TUYỆT KỸ (Burst — Effloresce/Distort/'sử dụng'...): sát thương trung bình LUÔN
   cao hơn rõ rệt (~1.5x-2x) so với Skill mạnh nhất mà chính ID đó sở hữu. Đây là đòn
   đánh đổi Sanity + rủi ro Ăn Mòn, nên phải thật sự cảm giác là "tuyệt kỹ".
2) EGO TRẠNG THÁI (Manifest): KHÔNG dùng chung 1 cơ chế Counter chay như cũ nữa.
   Mỗi ID có "manifest_passive" (hiệu ứng tự động khi bị tấn công lúc đang Manifest)
   VÀ "manifest_skill" (1 Skill ẩn mới, chỉ dùng được qua lệnh /skill trong lúc đang
   Manifest) riêng biệt, bám theo tính cách của từng ID.
"""
import data.assets as assets

EGO_DB = {
    # =========================================================
    # EGO TUYỆT KỸ (BURST) — đã buff để luôn mạnh hơn Skill mạnh nhất của chính ID
    # =========================================================
    "sancho": {
        # Skill mạnh nhất của Sancho: "I Shall Impale" 4 Dice, 15-35 DMG (~100 dmg TB)
        # -> EGO giờ ~180 dmg TB (đòn đâm xuyên 1 phát to, đúng chất "Huyết Nguyệt")
        "name": "Huyết Nguyệt", "cost": 20, "min": 150, "max": 210, "dice": 1, "type": "Effloresce",
        "desc": "Khao khát nguyên thủy trỗi dậy, nhuộm đỏ chiến trường bằng đòn đâm xuyên thấu sinh mạng.",
        "image_url": assets.EGO_SANCHO,
        "skill_images": {
            "Let All Blossom Free": assets.ID_SANCHO_SKILL1,
            "Laughters Will Subside": assets.ID_SANCHO_SKILL2,
            "I Shall Impale": assets.ID_SANCHO_SKILL3,
        },

        # =========================================================
        # HARDBLOOD (Nội Tại) — thay cho cơ chế EGO Trạng Thái kiểu Manifest cũ.
        # Theo đúng tinh thần bản gốc trên wiki Limbus Company: đây là 1 STACK tích lũy
        # (không phải "kích hoạt 1 lần rồi hết"), tăng dần theo hành động trong trận,
        # KHÔNG tốn HP để kích hoạt, KHÔNG có giới hạn số lượt tồn tại — chỉ tụt xuống
        # nếu Sancho ngừng hành động, và không cần dùng lệnh /awaken riêng nào cả.
        #   - Hardblood I   (0-9)   : mặc định, chưa mở khóa gì thêm.
        #   - Hardblood II  (10-19) : mở khóa bản NÂNG CẤP của Skill 1 & 2 (Whip / Split Apart),
        #                             cộng thêm dmg.
        #   - Hardblood III (20-30) : Skill 3 (I Shall Impale) cũng được nâng cấp thành
        #                             "Ascendant Sancho Hardblood Arts - La Sangre", dmg cộng thêm
        #                             tăng gấp đôi so với Hardblood II cho cả 3 Skill.
        # Tụt bậc (revert) tự động nếu Stack rơi xuống dưới ngưỡng — không cứng nhắc kiểu "hết hạn".
        # =========================================================
        "hardblood": {
            "max_stack": 30,
            "tier2_threshold": 10,
            "tier3_threshold": 20,
            "gain_per_action": 5,   # +5 Hardblood mỗi khi Sancho ra đòn (attack/clash/skill/focus/ego)
            "decay_per_turn": 3,    # -3 Hardblood mỗi lượt Sancho KHÔNG ra đòn tấn công nào
            # Bản đồ: Skill gốc -> biến thể Hardblood (tên/dmg bonus/ảnh riêng)
            "variants": {
                "Let All Blossom Free": {
                    "name": "Variant Sancho Hardblood Arts 8 - Split Apart",
                    "dmg_bonus_tier2": 10,
                    "dmg_bonus_tier3": 20,
                    "image_url": assets.ID_SANCHO_SKILL2_HARDBLOOD,
                },
                "Laughters Will Subside": {
                    "name": "Variant Sancho Hardblood Arts 15 - Buildup to Finale",
                    "dmg_bonus_tier2": 8,
                    "dmg_bonus_tier3": 16,
                    "image_url": assets.ID_SANCHO_SKILL1_HARDBLOOD,
                },
                "I Shall Impale": {
                    "name": "Ascendant Sancho Hardblood Arts - La Sangre",
                    "dmg_bonus_tier2": 15,
                    "dmg_bonus_tier3": 30,
                    "image_url": assets.ID_SANCHO_SKILL3_HARDBLOOD,
                },
            }
        }
    },
    "ardor blossom": {
        # Skill mạnh nhất: "E.G.O - A.B.S. Activation" 4 Dice, 23-29 DMG (~104 dmg TB)
        # -> EGO giờ ~187.5 dmg TB (bùng cháy 1 phát to)
        "name": "Hỏa Thiêu Đồng Dã", "cost": 25, "min": 160, "max": 2150, "dice": 1, "type": "sử dụng",
        "desc": "Cánh hoa rực lửa nở rộ từ đống tro tàn, thiêu rụi kẻ thù trong ngọn lửa vĩnh cửu.",
        "image_url": assets.EGO_ARDOR_BLOSSOM_STAR,
        # Ảnh riêng dùng khi tung /ego lúc Sanity ĐANG DƯƠNG (chưa Ăn Mòn) — nếu không set,
        # sẽ fallback về "image_url" ở trên cho cả 2 trường hợp.
        "image_url_normal": assets.EGO_ARDOR_BLOSSOM_STAR_NORMAL,

        # --- TRẠNG THÁI ĂN MÒN (Corrosion) riêng của Ardor Blossom ---
        # Kích hoạt khi dùng /ego lúc Sanity đang âm. Thay toàn bộ hình ảnh (idle/attack/evade/block)
        # và thay Skill hiển thị trong các embed liên quan bằng "Ardor Blossom Star" (không dùng Skill cũ).
        "corrosion_name": "Ardor Blossom Star",
        "corrosion_max_hp": 500,  # CHỈ riêng Ardor Blossom lên 500 Max HP khi Ăn Mòn — các ID khác giữ Max HP gốc
        "corrosion_skill_text": (
            "**Ardor Blossom Star** — ⚔️ ?? (??+2) Atk Weight | 🔥 Sức Mạnh 10 (+5)\n"
            "**[Trước Khi Đánh]** Uy lực +1 mỗi 10 (🔥 Bỏng trên toàn bộ mục tiêu + 🔥 Bỏng trên bản thân) (tối đa 2)\n"
            "**[Kết Thúc Đòn]** Nhận 10 🔥 Bỏng và +1 Số Đếm Bỏng\n"
            "**[Kết Thúc Đòn]** Nếu Bỏng bản thân ≥15, nhận 1 **Wrath DMG Up** vào lượt sau (1 lần/lượt)\n"
            "Ⓘ **[Khi Trúng Đòn]** Gây 1 🔥 Bỏng | Gây Bỏng = (Wrath Reson. / 2) (tối đa 3, làm tròn xuống)\n"
            "Ⓘ Ⓘ **[Khi Trúng Đòn]** Gây Số Đếm Bỏng = (Wrath Reson. / 3) (tối đa 2, làm tròn xuống)\n"
            "**[Kết Thúc Đòn Coin Hiện Tại]** Nếu Bỏng bản thân ≥15, gây 1 🔥 Bỏng lên bản thân + 1 Ember lên toàn bộ mục tiêu (1 lần/lượt)"
        ),
        "corrosion_sprites": {
            "idle_anim": assets.ID_ARDOR_CORROSION_IDLE_ANIM,   # Dùng khi vừa biến đổi (thông báo Ăn Mòn)
            "idle_sprite": assets.ID_ARDOR_CORROSION_SPRITE,    # Dùng cho lệnh /id (kiểm tra trạng thái)
            "attack": assets.ID_ARDOR_CORROSION_ATK,
            "evade": assets.ID_ARDOR_CORROSION_EVD,
            "block": assets.ID_ARDOR_CORROSION_BLK,
            "focus": assets.ID_ARDOR_CORROSION_FOCUS,           # Dùng khi Ăn Mòn mà tung /focus
        },

        # --- SKILL RIÊNG (lúc CHƯA Ăn Mòn) — ảnh hiển thị theo TÊN skill gốc của Identity ---
        # Dùng cho core/battle.py & core/dungeon_battle.py khi hiển thị embed /result cho 1 Skill
        # thường (không phải Skill Ăn Mòn). Không tìm thấy tên trong đây -> fallback về ảnh Attack.
        "skill_images": {
            "E.G.O - A.B.S. Activation": assets.ID_ARDOR_SKILL1,
            "Drawn by Flame": assets.ID_ARDOR_SKILL2,
        },

        # --- SKILL ĂN MÒN THẬT (dùng qua /skill khi đang Ăn Mòn) ---
        # Thay thế HOÀN TOÀN skill_list gốc của Ardor Blossom. Kích hoạt cơ chế Bỏng + Wrath
        # Resonance riêng (xem core/models.py -> resolve_ardor_blossom_star). Không có hồi chiêu
        # (cooldown=0) vì đây là skill DUY NHẤT còn lại của nhân vật lúc này — cần dùng được mỗi
        # lượt để tích Bỏng/Wrath, đúng tinh thần "càng đánh càng điên loạn" của trạng thái Ăn Mòn.
        "corrosion_skill": {
            "name": "Ardor Blossom Star",
            "dice": 1,
            "dmg_min": 450,
            "dmg_max": 6000,
            "cooldown": 0,
            "image_url": assets.EGO_ARDOR_BLOSSOM_STAR_SKILL,
        }
    },
    "solemn lament": {
        # Skill mạnh nhất: "Goodbye Now, A Sorrow In You" 6 Dice, 1-75 DMG (~228 dmg TB)
        # -> EGO giờ ~360 dmg TB, vẫn giữ chất "mưa đạn" 6 Dice nhưng mỗi viên nặng hơn hẳn
        "name": "Điệu Đưa Tang", "cost": 30, "min": 35, "max": 85, "dice": 6, "type": "sử dụng",
        "desc": "Điệp khúc tiếc thương vang lên, xả cơn mưa đạn để tiễn đưa những linh hồn tội lỗi.",
        "image_url": assets.EGO_SOLEMN_LAMENT,
        "skill_images": {
            "Solemn Lament for the Living": assets.ID_SOLEMN_SKILL1,
            "Goodbye Now, A Sorrow In You": assets.ID_SOLEMN_SKILL2,
        }
    },
    "talisman": {
        # Skill mạnh nhất: "Rupturing Talisman" 1 Dice, 16-25 DMG (~20.5 dmg TB)
        # -> EGO giờ ~52.5 dmg TB (~2.5x)
        "name": "Bùa Chú Cấm Kỵ", "cost": 15, "min": 35, "max": 70, "dice": 1, "type": "sử dụng",
        "desc": "Dán lá bùa nguyền rủa lên mục tiêu, kích nổ sát thương từ những oán hận bị phong ấn.",
        "image_url": assets.EGO_TALISMAN,
        "skill_images": {
            "Magnify Wound": assets.ID_TALISMAN_SKILL1,
            "Rupturing Talisman": assets.ID_TALISMAN_SKILL2,
        }
    },
    "priest": {
        # Skill mạnh nhất: "The Unforgivable Sin" 4 Dice, 28-30 DMG (~116 dmg TB)
        # -> EGO giờ ~210 dmg TB (phán xét 1 phát to)
        "name": "Thánh Giá Phán Xét", "cost": 20, "min": 180, "max": 240, "dice": 1, "type": "Distort",
        "desc": "Triệu hồi quyền năng từ đức tin méo mó, giáng đòn phán xét nặng nề lên những kẻ ngoại đạo.",
        "image_url": assets.EGO_PRIEST,

        # --- SKILL RIÊNG (lúc dùng /skill bình thường, Giai đoạn 1 — "Bloodied Hand" mặc định) ---
        "skill_images": {
            "Sacrifice for the Family": assets.ID_PRIEST_BASE_SKILL1,
            "Suffocating Guilt": assets.ID_PRIEST_BASE_SKILL2,
            "The Unforgivable Sin": assets.ID_PRIEST_BASE_SKILL3,
        },

        # =========================================================
        # BLOODIED HAND (Ngưỡng Máu) — Nội Tại theo dõi % HP còn lại của Priest, KHÔNG cần lệnh
        # riêng, tự động chuyển/đảo giai đoạn theo đúng tinh thần bản gốc trên wiki Limbus Company
        # (mục "Bloodied Hand" của [The Priest of La Manchaland] Gregor):
        #   - Bloodied Hand   (mặc định, HP > 50%)
        #   - Bloodied Hand II  (HP <= 50%) : +5 DMG cho Skill thường.
        #   - Bloodied Hand III (HP <= 20%) : +10 DMG cho Skill thường, đổi toàn bộ ảnh (đại diện +
        #     Skill), và mỗi Skill thường TRÚNG ĐÍCH còn gây thêm Rách Da (Rupture) + Chảy Máu.
        # LƯU Ý: Đây là bản QUY ĐỔI theo tinh thần cơ chế gốc (vốn dùng hệ Stack tích lũy qua Bloodfeast),
        # chuyển sang kích hoạt bằng NGƯỠNG MÁU cho phù hợp engine dice đơn giản của bot.
        # =========================================================
        "bloodied_hand": {
            "tier2_hp_percent": 50,
            "tier3_hp_percent": 20,
            "tier2_name": "Bloodied Hand II",
            "tier3_name": "Bloodied Hand III",
            "tier2_dmg_bonus": 5,
            "tier3_dmg_bonus": 10,
            "tier2_idle_image": assets.ID_PRIEST_II_IDLE,
            "tier3_idle_image": assets.ID_PRIEST_III_IDLE,
            # Giai đoạn II chưa có bộ Skill animation riêng theo wiki gốc -> giữ nguyên ảnh Giai đoạn 1.
            "tier3_skill_images": {
                "Sacrifice for the Family": assets.ID_PRIEST_III_SKILL1_FULL,
                "Suffocating Guilt": assets.ID_PRIEST_III_SKILL2_FULL,
                "The Unforgivable Sin": assets.ID_PRIEST_SKILL3,
            },
            "tier2_skills_text": (
                "**Sacrifice for the Family:** 1 Dice, 7-18 DMG, 2 CD (+5 nhờ Bloodied Hand II)\n"
                "**Suffocating Guilt:** 2 Dice, 10-20 DMG, 3 CD (+5 nhờ Bloodied Hand II)\n"
                "**The Unforgivable Sin:** 4 Dice, 28-30 DMG, 5 CD (+5 nhờ Bloodied Hand II)"
            ),
            "tier3_skills_text": (
                "**Sacrifice for the Family:** 1 Dice, 7-18 DMG, 2 CD (+10 nhờ Bloodied Hand III)\n"
                "**Suffocating Guilt:** 2 Dice, 10-20 DMG, 3 CD (+10 nhờ Bloodied Hand III)\n"
                "**The Unforgivable Sin:** 4 Dice, 28-30 DMG, 5 CD (+10 nhờ Bloodied Hand III)\n"
                "☣️ *Skill thường trúng đích còn gây thêm Rách Da (Rupture) + Chảy Máu lên mục tiêu.*"
            ),
            "tier3_rupture_bleed_on_hit": True,
        },
    },
    # =========================================================
    # Ryōshū (Blade of the House of Spiders) — id FREE, dùng cơ chế Tuyệt Kỹ (Burst)
    # thường (giống Ardor Blossom/Priest), KHÔNG phải Manifest.
    #
    # E.G.O "Great Trichiliocosm" — số THẬT từ https://limbus.eldritchtools.com/egos/20409:
    #   Thức Tỉnh: Clash 7-22, Damage 44.76-196.26 (làm tròn 45-196), cost 10.
    #   Ăn Mòn:    Clash 9-18, Damage 83.28-154.02 (làm tròn 83-154), cost 30.
    #   Engine bot chỉ có 1 field "cost" chung cho cả EGO (không tách riêng theo Sanity
    #   dương/âm như game gốc) -> lấy 20 (trung bình 2 mốc) làm cost dùng chung.
    #
    # ⚠️ GIẢN LƯỢC KIẾN TRÚC (bot mô hình 1 team = nhiều Discord user, mỗi người 1
    # Identity — không có roster nội bộ nhiều Identity/Trait "The House of Spiders" như
    # game gốc). Xem đầy đủ bảng SỐ THẬT -> GIẢN LƯỢC trong lịch sử conversation
    # (ryoshu_hos_full_patch_v6.py) — tóm tắt:
    #   - Entanglement (羅生)       : giữ lại, BỎ phần "cap tăng theo ally House of
    #     Spiders trên sân" (không có hệ Trait) — chỉ tăng cap qua Skill cuối.
    #   - String Severance          : giữ bản GIẢN LƯỢC — 1 buff CHUNG khi CÓ đồng đội
    #     chết cùng DungeonRun (không phân biệt ai chết), xem
    #     core/dungeon_battle.py (hook "RYŌSHŪ (HoS): buff giản lược khi CÓ đồng đội chết").
    #   - Bladetrail [Afterimage], Phantom Trace, Afterimage Reverberation: hàm engine
    #     đã có ở core/models.py nhưng CHƯA wire vào battle.py/dungeon_battle.py (xem
    #     ghi chú "CHƯA WIRE" tại từng hàm) — cần chọn đúng điểm chèn trong nhánh xử lý
    #     Attack/Skill để không đụng luồng dmg chung của mọi Identity khác.
    #   - Auto Skill Slot, Spacetime Afterimage Collapse (auto-trigger), Dihui Star
    #     passive (auto-free-skill cuối lượt), Somatic Frisson: BỎ HẲN — cần hook
    #     auto-chèn-skill/auto-trigger cuối lượt không có sẵn trong engine, rủi ro cao
    #     nếu chèn thêm 1 lớp tương tự chỉ cho riêng 1 id.
    # =========================================================
    "ryoshu blade": {
        "name": "Great Trichiliocosm",
        "cost": 20, "min": 45, "max": 1960, "dice": 3, "type": "sử dụng",
        "desc": "Vô số sợi tơ không-thời-gian hội tụ thành một nhát chém xuyên thấu vạn kiếp.",
        "image_url": assets.EGO_RYOSHU_BLADE,  # ⚠️ đang trống — điền ở data/assets.py

        # --- SKILL RIÊNG (lúc dùng /skill bình thường) — ảnh CHỪA TRỐNG, điền ở assets.py
        # ⚠️ MỚI (bản vá "7 Skill đầy đủ"): 3 Skill mới (Slay the Heavens - Tiansha,
        # Tripleslash - Echoshear, Rend Space - Echoshear) TẠM DÙNG CHUNG ảnh của Skill
        # gốc cùng nhóm (Tripleslash/Rend Space) — nếu bạn có ảnh riêng, thêm asset mới
        # ở data/assets.py rồi trỏ lại đây, KHÔNG bắt buộc phải sửa gì khác. ---
        "skill_images": {
            "Tripleslash": assets.ID_RYOSHU_BLADE_SKILL1,
            # ☯️ CẬP NHẬT (nội tại Saikai [再会]): "Slay the Heavens - Tiansha" giờ CHỈ
            # kích hoạt tự động qua Saikai (không còn dùng tay), nên đổi sang ảnh RIÊNG
            # ID_RYOSHU_BLADE_SAIKAI_TIANSHA (đang trống, điền ở data/assets.py) thay vì
            # dùng chung ảnh Tripleslash như trước — bất kỳ nơi nào tra ảnh Skill này qua
            # get_skill_image() (VD /help, /id) đều tự động lấy đúng ảnh mới.
            "Slay the Heavens - Tiansha": assets.ID_RYOSHU_BLADE_SAIKAI_TIANSHA,
            "Inevitable Termination": assets.ID_RYOSHU_BLADE_SKILL2,
            "Tripleslash - Echoshear": assets.ID_RYOSHU_BLADE_SKILL1,
            "Rend Space": assets.ID_RYOSHU_BLADE_SKILL3,
            "Rend Space - Echoshear": assets.ID_RYOSHU_BLADE_SKILL3,
            "Rend Space - String Connection": assets.ID_RYOSHU_BLADE_SKILL4,
        },

        # --- SKILL ĂN MÒN (kích hoạt khi /ego lúc Sanity âm) — số thật "Ăn Mòn" của
        # Great Trichiliocosm (xem docstring trên), [Before Attack] tiêu Poise DƯ quá
        # 20 (tối đa 20 điểm), mỗi điểm hồi 1% Max HP + dmg Skill này +1% — xem
        # core/models.py::apply_corrosion_poise_overflow() (CHƯA WIRE, xem ghi chú tại đó).
        "corrosion_skill": {
            "name": "Great Trichiliocosm (Ăn Mòn)",
            "dice": 3, "dmg_min": 83, "dmg_max": 2000, "cooldown": 0,
            "image_url": assets.EGO_RYOSHU_BLADE_CORROSION,  # ⚠️ đang trống (tuỳ chọn)
            "corrosion_poise_overflow": {
                "threshold": 20,
                "max_consume": 20,
                "heal_percent_per_point": 0.01,
                "dmg_percent_per_point": 0.01,
            },
        },

        # --- POISE — dùng ĐÚNG engine crit-stack có sẵn (core/models.py::roll_poise_crit,
        # tự động wire qua battle.py/dungeon_battle.py, KHÔNG cần sửa thêm gì). Game gốc:
        # mỗi Coin "6+ Poise -> Coin Power +1"; quy đổi gần đúng crit_chance_per_stack=5%
        # (khớp "X*5%" thật), max_stack nới lên 30 (mặc định 10) để Afterimage
        # Reverberation (dư >20 Poise) có đất hoạt động.
        "poise": {
            "max_stack": 30,
            # ⚠️ FIX: trước là 1, TRÙNG đúng decay_per_turn (1) bên dưới -> nếu chỉ ra
            # 1 đòn/lượt (trường hợp bình thường nhất), gain_poise() cộng +1 lúc dùng
            # /attack rồi decay_poise_turn_end() trừ -1 ngay cuối lượt đó -> Poise luôn
            # tự về 0, KHÔNG BAO GIỜ hiện được ở UI (điều kiện hiển thị yêu cầu
            # poise > 0) dù đã đánh liên tục — xem đúng cảnh báo "bug cũ: gain=1,
            # decay=1 -> Poise luôn về 0 mỗi cuối lượt" đã ghi ở khối "poise" của
            # Shi Faust ngay phía trên (đã fix gain=2 ở đó nhưng quên áp dụng cho
            # Ryōshū Blade) -> nâng lên 2 để khớp đúng comment gốc, Poise thực sự
            # tăng RÒNG qua nhiều lượt liên tiếp thay vì cộng-trừ triệt tiêu ngay lập tức.
            "gain_per_action": 2,
            # 🎯 THEO COIN THẬT SỰ TRÚNG (mới) — số Poise THẬT của game gốc theo ĐÚNG
            # từng Coin (verified limbusdeck.com, khớp "3rd coin is where the magic
            # happens, earning Ryoshu Poise" — thegameslayer.com), KHÔNG còn cộng phẳng
            # "gain_per_action" mỗi lần dùng bất kể trúng/trượt bao nhiêu Coin nữa —
            # xem core/models.py::gain_poise(). CHỈ khai báo cho "Tripleslash" (Skill 3
            # Dice DUY NHẤT đã xác nhận được số liệu per-coin thật):
            #   Coin 1 [On Hit] +1 Poise, Coin 2 [On Hit] +2 Poise, Coin 3 [On Hit] +2
            #   Poise (Coin 3 còn [On Hit] Bladetrail — đã wire riêng ở battle.py/
            #   dungeon_battle.py, không liên quan Poise).
            # "Inevitable Termination"/"Rend Space"/"Rend Space - String Connection" và
            # Attack/Focus/EGO CHƯA có số liệu per-coin xác nhận -> tự fallback về
            # "gain_per_action" ở trên (KHÔNG đoán bừa số liệu chưa xác nhận) — thêm
            # entry mới vào dict này khi có đủ số liệu thật cho Skill đó.
            "gain_per_coin_by_skill": {
                "Tripleslash": [1, 2, 2],
                # ⚠️ MỚI — "Tripleslash - Echoshear" chỉ có 2 Coin (khác bản gốc 3 Coin),
                # KHÔNG có số liệu per-coin thật xác nhận riêng cho biến thể này -> tạm
                # dùng [2, 2] (giữ nguyên 2 Coin sau cùng của bản gốc, bỏ Coin 1 "+1" vì
                # ít Coin hơn) — sửa lại nếu sau này có số liệu chính xác hơn.
                "Tripleslash - Echoshear": [2, 2],
            },
            "crit_chance_per_stack": 0.05,
            "crit_chance_cap": 0.8,
            "crit_dmg_multiplier": 1.8,
            "ego_dmg_bonus_per_stack": 10,
            "decay_per_turn": 1,
            # Passive "Afterimage Reverberation" thật — +1% dmg Crit / điểm Poise DƯ
            # quá 20 (trần +10%) — đọc qua core/models.py::get_afterimage_reverberation_multiplier()
            # (CHƯA WIRE vào nơi tính dmg Crit thật, xem ghi chú tại hàm đó).
            "reverberation_threshold": 20,
            "reverberation_bonus_per_point": 0.01,
            "reverberation_bonus_cap": 0.10,
        },

        # --- ENTANGLEMENT (羅生 giản lược) — xem core/models.py::get_entanglement_config
        # và các hàm gain_entanglement()/raise_entanglement_cap()/entanglement_dmg_bonus().
        # ✅ gain_entanglement() ĐÃ wire — nhưng KHÔNG phải "mỗi lần ra đòn trúng đích" như
        # ghi chú cũ ở đây từng nói (đã sửa), mà qua hook "đồng đội chết cùng DungeonRun"
        # (core/dungeon_battle.py, khối "RYŌSHŪ (HoS): buff giản lược...") — khớp tinh
        # thần thật hơn (Entanglement/String Severance thật gắn liền với "HoS ally chết",
        # không phải "ra đòn"). raise_entanglement_cap() giờ ĐÃ wire ở đúng lúc trúng
        # "Rend Space - String Connection" (Skill cuối) — xem battle.py/dungeon_battle.py,
        # khối "🕸️ RYŌSHŪ" trong roll_skill().
        "entanglement": {
            "base_cap": 4,        # trần khởi điểm — khớp thật (Entanglement max 4 mặc định)
            "max_cap": 9,         # trần TỐI ĐA sau khi nâng qua Skill cuối — khớp thật
            "severance_cap": 4,   # String Severance trần 4 stack = -30% dmg nhận (xem
                                   # core/dungeon_battle.py hook ally-death + note String Severance)
            "dmg_percent_per_stack": 0.05,  # +5% dmg / Entanglement (Skill "Rend Space")
        },

        # --- ENTANGLED LIFE [羅生] — xem core/models.py::get_entangled_life_config() +
        # gain_entangled_life()/consume_entangled_life_multiplier() cho công thức đầy đủ
        # và lý do trần 30% thấp hơn hẳn số thật 198%/248% (độ dài trận khác biệt quá lớn
        # giữa bot và game gốc). Wire ở roll_ego() (Thức Tỉnh) VÀ nhánh Skill Ăn Mòn
        # "Great Trichiliocosm (Ăn Mòn)" trong roll_skill() (CẢ 2 đều là "dùng EGO thật",
        # khớp thật "Attack End"/"Coin Start" của EGO, không riêng gì Thức Tỉnh).
        "entangled_life": {
            "gain_per_use": 33,             # khớp thật "[Attack End] Gain 33 Entangled Life"
            "dmg_percent_per_5_stack": 0.01,  # khớp thật "+1% dmg / 5 stack tiêu"
            "dmg_bonus_cap": 0.30,          # GIẢN LƯỢC — xem giải thích ở core/models.py
        },
    },
    "shi faust": {
        # id FREE, không có Ăn Mòn/Manifest riêng — dùng cơ chế Tuyệt Kỹ (Burst) thường,
        # giống Ardor Blossom/Solemn Lament/Talisman.
        # Skill mạnh nhất (theo số liệu lấy từ ảnh thẻ, xem note trong identities.py):
        # "Cleave" 3 Dice, 4-8 DMG (~18 dmg TB) -> EGO đặt ~1.7x = ~30 dmg TB.
        # ⚠️ cost/min/max/dice là ƯỚC LƯỢNG (ảnh không cho số EGO) — sửa lại nếu có số thật.
        "name": "Shi Faust: Đoạn Trường Chích", "cost": 20, "min": 300, "max": 600, "dice": 1, "type": "sử dụng",
        "desc": "Lưỡi cung tẩm độc rung lên một nhịp cuối, xuyên thấu đối phương bằng toàn bộ Poise tích lũy.",
        "image_url": assets.EGO_SHIFAUST,
        # Ảnh THỰC SỰ hiển thị mỗi lần dùng /ego (id này không có Ăn Mòn nên is_corrosion
        # luôn False -> luôn dùng nhánh image_url_normal, xem core/battle.py).
        "image_url_normal": assets.EGO_SHIFAUST_NORMAL,
        "skill_images": {
            "Cleave": assets.ID_SHIFAUST_SKILL1,
            "Positioning Maneuver": assets.ID_SHIFAUST_SKILL2,
            "Glimmering Bow": assets.ID_SHIFAUST_SKILL3,
            # "Bow's Glimmer [閃弓]" CHỈ dùng được khi đang ở Dạng Tầm Xa — thay thế
            # "Glimmering Bow" ở đúng vị trí Skill 3 (xem data/identities.py: ranged_skills).
            # ⚠️ Key PHẢI khớp NGUYÊN VĂN tên skill (kể cả hậu tố "[閃弓]") vì
            # get_skill_image() (core/models.py) tra cứu bằng exact match, không so
            # khớp gần đúng — thiếu hậu tố này khiến ảnh KHÔNG BAO GIỜ hiện ra.
            "Bow's Glimmer [閃弓]": assets.ID_SHIFAUST_SKILL3_2,
        },
        # Cơ chế Poise (xem core/models.py: has_poise/gain_poise/roll_poise_crit/
        # consume_poise_for_ego) — CHỈ tích khi player["ranged_form"]=True (Dạng Tầm
        # Xa, "requires_ranged_form" bên dưới), giống hệt cách "Ready to Loose" của Shi
        # Faust thật hoạt động trong game gốc.
        #
        # ⚙️ "Tích Stack Nổ Crit": mỗi đòn Attack/Skill/Focus ở Tầm Xa TRƯỚC HẾT roll %
        # "Nổ" theo Stack HIỆN CÓ (crit_chance_per_stack/Stack, kẹp trần
        # crit_chance_cap — KHÔNG BAO GIỜ chắc nổ 100%), Nổ thành công nhân dmg đòn đó
        # lên crit_dmg_multiplier RỒI reset Stack về 0 ("tích lại từ đầu"); Nổ thất bại
        # thì dmg/Stack giữ nguyên. SAU ĐÓ mới +Poise cho chính đòn vừa ra (trần
        # max_stack). Poise tự giảm 1 mỗi CUỐI LƯỢT dù có hành động hay không (giống
        # Poise Count gốc Limbus Company).
        #
        # `/ego` KHÔNG đụng tới thiết kế trên — vẫn XẢ HẾT Poise đang có thành
        # +10 dmg/Stack CHẮC CHẮN (không phải roll may rủi) cộng dồn cho Đoạn Trường
        # Chích rồi reset về 0, khớp mô tả "toàn bộ Poise tích lũy" ở trên.
        "poise": {
            "max_stack": 10,
            "requires_ranged_form": True,
            # gain_per_action (2) > decay_per_turn (1) — khớp đúng cách Poise vận hành
            # trong game gốc: Poise Count TRỪ 1 mỗi cuối lượt BẤT KỂ có hành động hay
            # không (KHÔNG đổi phần này), nhưng phần lớn Id sở hữu Poise gốc CỘNG nhiều
            # hơn 1 mỗi lần kích hoạt Skill, nên Poise vẫn tăng RÒNG qua nhiều lượt liên
            # tiếp thay vì cộng-trừ triệt tiêu lẫn nhau ngay lập tức (bug cũ: gain=1,
            # decay=1 -> Poise luôn về 0 mỗi cuối lượt nếu chỉ ra 1 đòn/lượt).
            "gain_per_action": 2,
            "crit_chance_per_stack": 0.08,   # +8%/Stack, trần 10 Stack = đúng 80%.
            "crit_chance_cap": 0.8,
            "crit_dmg_multiplier": 1.8,
            "ego_dmg_bonus_per_stack": 10,
            "decay_per_turn": 1,
        },
        # Ảnh hiện lúc rớt trúng Shi Faust ở nhánh "Lệch" (off-rate Gold) của Gacha —
        # cogs/gacha.py (chưa có trong repo được cung cấp) đọc qua
        # core/models.py::get_gacha_reveal_image("shi faust").
        "gacha_offrate_teaser_image": assets.ID_SHIFAUST_GACHA_OFFRATE_TEASER,
    },

    # =========================================================
    # EGO TRẠNG THÁI (MANIFEST) — mỗi ID 1 cơ chế riêng + 1 Skill ẩn riêng
    # =========================================================
    "butler": {
        "name": "Bữa Tiệc Máu", "cost": 20, "min": 35, "max": 70, "dice": 1, "type": "Manifest",
        "desc": "Phong thái phục vụ hoàn hảo, dọn dẹp 'rác rưởi' bằng những nhát chém thanh lịch mà chết chóc.",
        "image_url": assets.EGO_BUTLER,
        # Passive: mỗi lần Counter thành công, hồi máu = 50% sát thương Counter vừa gây ra.
        "manifest_passive": "Mỗi lần Counter, **hồi lại 50%** sát thương vừa gây ra thành HP (dự tiệc trên máu kẻ địch).",
        "manifest_effect": "lifesteal",
        "manifest_skill": {"name": "Dọn Dẹp Rác Rưởi", "dice": 2, "dmg_min": 30, "dmg_max": 45, "cooldown": 2},
        "skill_images": {
            "Knocking": assets.ID_BUTLER_SKILL1,
            "As Mistress Commands": assets.ID_BUTLER_SKILL2,
        }
    },
    "heishou pack mao branch adept - faust": {
        "name": "Trảm Phong Tật Ảnh", "cost": 20, "min": 45, "max": 80, "dice": 1, "type": "Manifest",
        "desc": "Thân ảnh hòa vào cơn gió, vung kiếm với tốc độ cực hạn trảm đứt mọi chướng ngại.",
        "image_url": assets.EGO_HEISHOU,
        # Passive: 70% NÉ HOÀN TOÀN đòn Attack/Clash thường (không Counter, không mất máu).
        # Nếu bị đánh bằng Skill/EGO (đòn không né được) thì Counter với +50% sát thương.
        "manifest_passive": "**70%** né hoàn toàn đòn Attack/Clash thường; nếu bị đánh bằng Skill/EGO thì phản đòn với **+50%** sát thương.",
        "manifest_effect": "phantom_evade",
        "manifest_skill": {"name": "Nhất Trảm Đoạn Phong", "dice": 1, "dmg_min": 50, "dmg_max": 65, "cooldown": 2},
        "skill_images": {
            "Blinkstep": assets.ID_HEISHOU_SKILL1,
        }
    },
    "contempt awe": {
        "name": "Cái Nhìn Khinh Miệt", "cost": 30, "min": 50, "max": 100, "dice": 1, "type": "Manifest",
        "desc": "Ánh nhìn trịch thượng từ trên cao, toát ra luồng uy áp tuyệt đối nghiền nát ý chí kẻ thù.",
        "image_url": assets.EGO_CONTEMPT_AWE,

        # --- SKILL RIÊNG (lúc dùng /skill bình thường, CHƯA Manifest) ---
        "skill_images": {
            "Be Awed": assets.ID_CONTEMPT_SKILL1,
            "Cascading Gaze of Awe Underneath Contempt": assets.ID_CONTEMPT_SKILL2,
        },
        # Passive: mỗi lần Counter sẽ áp "Nghiền Ý Chí" lên đối thủ — giảm 30% hiệu quả lần Block kế tiếp của họ.
        "manifest_passive": "Mỗi lần Counter sẽ **Nghiền Ý Chí** đối thủ: giảm **30%** hiệu quả lần Block kế tiếp của họ.",
        "manifest_effect": "willpower_crush",
        # Skill ẩn này còn tự áp Nghiền Ý Chí lên mục tiêu ngay khi dùng (effect=block_crush).
        "manifest_skill": {"name": "Ánh Nhìn Nghiền Nát", "dice": 1, "dmg_min": 55, "dmg_max": 70, "cooldown": 3, "effect": "block_crush"}
    },

    # =========================================================
    # BOSS ID — The Black Silence (Roland / Angelica, Library of Ruina)
    # type="Distort" (KHÔNG phải "manifest") -> dùng cơ chế TUYỆT KỸ (Burst) + ĂN MÒN
    # (Distortion) bình thường qua /ego khi Sanity âm, GIỐNG Ardor Blossom nhưng:
    #   - corrosion_max_hp = 999 (Max HP tăng vọt sau khi biến hình thành công)
    #   - corrosion_skills (SỐ NHIỀU, field MỚI) = 14 Skill Distortion, chọn dùng qua
    #     /skill bằng tên hoặc số thứ tự (1-14), KHÁC với Ardor Blossom chỉ có 1 Skill.
    #
    # ⚠️ CÁC SỐ SAU ĐÂY LÀ ƯỚC LƯỢNG — cần bạn soát lại:
    #   - "cost"/"min"/"max"/"dice" của EGO Tuyệt Kỹ BÌNH THƯỜNG (lúc CHƯA Distortion):
    #     bạn chưa cho số cụ thể, mình tạm đặt ~1.5x Skill mạnh nhất (Furioso 200 dmg TB).
    #   - Sát thương 14 Skill Distortion = tổng các xúc xắc TẤN CÔNG (bỏ qua Block/Evade
    #     vì engine không hỗ trợ) trên từng thẻ bài trong ảnh gốc, NHÂN 10 theo yêu cầu.
    #     Một số thẻ bị cắt ảnh (Dark Bond, Ashen Bond, Unstable Bond, Vigilant Stand,
    #     Rage, Sorrow, Conflict, Agony) nên độ chính xác thấp hơn — nói mình nếu cần sửa.
    #   - Cooldown 14 Skill Distortion: ảnh gốc không có khái niệm CD (chỉ có Light Cost),
    #     mình gán tạm 2 lượt cho tất cả để tránh spam liên tục.
    # =========================================================
    "the black silence": {
        "name": "The Black Silence: Distortion",
        "cost": 25, "min": 280, "max": 3800, "dice": 1, "type": "Distort",
        "desc": "Ý thức bị nghiền nát bởi tiếng vọng Bóng Tối Câm Lặng, nhường chỗ cho một sự tồn tại không còn là con người.",
        # Ảnh EGO lúc Sanity CÒN DƯƠNG (chưa Distortion) -> tạm dùng ảnh Attack gốc.
        "image_url_normal": assets.ID_BLACKSILENCE_ATK,
        # Ảnh hiện NGAY lúc EGO kích hoạt lúc Sanity ÂM (khoảnh khắc biến hình).
        "image_url": assets.EGO_BLACKSILENCE_DISTORT_ANIM,

        "skill_images": {
            "Crystal Atelier": assets.ID_BLACKSILENCE_SKILL_CRYSTAL_ATELIER,
            "Ranga Workshop": assets.ID_BLACKSILENCE_SKILL_RANGA_WORKSHOP,
            "Allas Workshop": assets.ID_BLACKSILENCE_SKILL_ALLAS_WORKSHOP,
            "Atelier Logic": assets.ID_BLACKSILENCE_SKILL_ATELIER_LOGIC,
            "Wheels Industry": assets.ID_BLACKSILENCE_SKILL_WHEELS_INDUSTRY,
            "Durandal": assets.ID_BLACKSILENCE_SKILL_DURANDAL,
            # 2 Skill MỚI (2026-07-27) thêm vào bộ Skill thường Phase 1 — xem
            # data/identities.py -> "the black silence".
            "Old Boys Workshop": assets.ID_BLACKSILENCE_SKILL_OLD_BOYS_WORKSHOP,
            "Mook Workshop": assets.ID_BLACKSILENCE_SKILL_MOOK_WORKSHOP,
            # Bọc thành TUPLE (thay vì list) -> core/models.py::get_skill_image() sẽ
            # LUÂN CHUYỂN TUẦN TỰ đi lần lượt hết 5 ảnh (2 ảnh card gốc + 3 GIF mới
            # thêm) theo ĐÚNG thứ tự khai báo trong assets.py, KHÔNG random như các
            # Skill khác của Black Silence (list thường vẫn random như cũ).
            "Furioso": tuple(assets.ID_BLACKSILENCE_SKILL_FURIOSO),
        },

        # --- TRẠNG THÁI ĐÃ BIẾN HÌNH (Distortion) ---
        "corrosion_name": "The Black Silence: Distortion",
        "corrosion_max_hp": 6666,
        "corrosion_sprites": {
            # Hiện NGAY khoảnh khắc biến hình thành công ("The Black Silence đang suy nghĩ...")
            "idle_anim": assets.ID_BLACKSILENCE_DISTORT_SPRITE,
            # Sprite CHÍNH THỨC từ sau đó trở đi — dùng cho /id (Id sau khi Ăn Mòn EGO).
            "idle_sprite": assets.ID_BLACKSILENCE_DISTORT_SPRITE,
            # Chưa có ảnh riêng cho attack/evade/block lúc Distortion -> tạm dùng chung sprite trên.
            "attack": assets.ID_BLACKSILENCE_DISTORT_SPRITE,
            "evade": assets.ID_BLACKSILENCE_DISTORT_SPRITE,
            "block": assets.ID_BLACKSILENCE_DISTORT_SPRITE,
        },
        "corrosion_skill_text": (
            "**Combo: Zelkova Workshop:** 3 Dice, 60-2600 DMG, 2 CD\n"
            "**Combo: Allas Workshop:** 2 Dice, 80-2600 DMG, 2 CD\n"
            "**Combo: Atelier Logic:** 1 Dice, 70-2100 DMG, 2 CD\n"
            "**Frenzy:** 3 Dice, 130-1600 DMG, 2 CD\n"
            "**Fury:** 3 Dice, 40-1700 DMG, 2 CD\n"
            "**Waltz In Black:** 3 Dice, 180-2100 DMG, 2 CD\n"
            "**Dark Bond:** 3 Dice, 120-1500 DMG, 2 CD\n"
            "**Ashen Bond:** 2 Dice, 120-1700 DMG, 2 CD\n"
            "**Unstable Bond:** 3 Dice, 90-1500 DMG, 2 CD\n"
            "**Vigilant Stand:** 4 Dice, 90-1500 DMG, 2 CD\n"
            "**Rage:** 4 Dice, 180-900 DMG, 2 CD\n"
            "**Sorrow:** 3 Dice, 150-1360 DMG, 2 CD\n"
            "**Void:** 3 Dice, 150-1300 DMG, 2 CD\n"
            "**Scream:** 2 Dice, 240-1800 DMG, 2 CD\n"
            "**Conflict:** 4 Dice, 100-950 DMG, 2 CD\n"
            "**Agony:** 2 Dice, 40-1500 DMG, 2 CD"
        ),
        "corrosion_skills": [
            {"name": "Combo: Zelkova Workshop", "dice": 3, "dmg_min": 60, "dmg_max": 2600, "cooldown": 2},
            {"name": "Combo: Allas Workshop", "dice": 2, "dmg_min": 80, "dmg_max": 2600, "cooldown": 2},
            {"name": "Combo: Atelier Logic", "dice": 1, "dmg_min": 70, "dmg_max": 2100, "cooldown": 2},
            {"name": "Frenzy", "dice": 3, "dmg_min": 130, "dmg_max": 1600, "cooldown": 2},
            {"name": "Fury", "dice": 3, "dmg_min": 40, "dmg_max": 1700, "cooldown": 2},
            {"name": "Waltz In Black", "dice": 3, "dmg_min": 180, "dmg_max": 2100, "cooldown": 2},
            {"name": "Dark Bond", "dice": 3, "dmg_min": 120, "dmg_max": 1600, "cooldown": 2},
            {"name": "Ashen Bond", "dice": 2, "dmg_min": 120, "dmg_max": 1700, "cooldown": 2},
            {"name": "Unstable Bond", "dice": 3, "dmg_min": 90, "dmg_max": 1500, "cooldown": 2},
            {"name": "Rage", "dice": 4, "dmg_min": 180, "dmg_max": 900, "cooldown": 2},
            {"name": "Sorrow", "dice": 3, "dmg_min": 150, "dmg_max": 1360, "cooldown": 2},
            {"name": "Void", "dice": 3, "dmg_min": 150, "dmg_max": 1300, "cooldown": 2},
            {"name": "Scream", "dice": 2, "dmg_min": 240, "dmg_max": 1800, "cooldown": 2},
            {"name": "Conflict", "dice": 4, "dmg_min": 100, "dmg_max": 950, "cooldown": 2},
            {"name": "Agony", "dice": 2, "dmg_min": 40, "dmg_max": 1500, "cooldown": 2},
        ],
        "corrosion_skill_images": {
            "Combo: Zelkova Workshop": assets.ID_BLACKSILENCE_SKILL_COMBO_ZELKOVA_WORKSHOP,
            "Combo: Allas Workshop": assets.ID_BLACKSILENCE_SKILL_COMBO_ALLAS_WORKSHOP,
            "Combo: Atelier Logic": assets.ID_BLACKSILENCE_SKILL_COMBO_ATELIER_LOGIC,
            "Frenzy": assets.ID_BLACKSILENCE_SKILL_FRENZY,
            "Fury": assets.ID_BLACKSILENCE_SKILL_FURY,
            "Waltz In Black": assets.ID_BLACKSILENCE_SKILL_WALTZ_IN_BLACK,
            "Dark Bond": assets.ID_BLACKSILENCE_SKILL_DARK_BOND,
            "Ashen Bond": assets.ID_BLACKSILENCE_SKILL_ASHEN_BOND,
            "Unstable Bond": assets.ID_BLACKSILENCE_SKILL_UNSTABLE_BOND,
            "Vigilant Stand": assets.ID_BLACKSILENCE_SKILL_VIGILANT_STAND,
            "Rage": assets.ID_BLACKSILENCE_SKILL_RAGE,
            "Sorrow": assets.ID_BLACKSILENCE_SKILL_SORROW,
            "Void": assets.ID_BLACKSILENCE_SKILL_VOID,
            "Scream": assets.ID_BLACKSILENCE_SKILL_SCREAM,
            "Conflict": assets.ID_BLACKSILENCE_SKILL_CONFLICT,
            "Agony": assets.ID_BLACKSILENCE_SKILL_AGONY,
        },

        # =========================================================
        # COMBO PAGES với Angelica (BETA) — cơ chế Library of Ruina thật: "Combat
        # Start: nếu cùng nhắm 1 mục tiêu với Angelica, toàn bộ xúc xắc Tấn Công
        # trên trang này dồn sang trang của cô ấy". Bot KHÔNG có hệ trang bài/dồn
        # xúc xắc thật -> quy đổi đơn giản thành: khi CẢ HAI cùng dùng đúng cặp
        # Skill "gốc" (Angelica) + "Combo: gốc" (Black Silence) NHẮM CHUNG 1 quái
        # trong CÙNG 1 lượt, cộng thêm 1 stack hiệu ứng trạng thái tương ứng lên
        # mục tiêu đó (xem core/dungeon_battle.py::_apply_angelica_blacksilence_combo).
        # Sát thương của cả hai Skill VẪN tính riêng như bình thường — bot CHƯA mô
        # phỏng "dồn xúc xắc" thật, chỉ cộng thêm hiệu ứng phụ khi combo khớp.
        # =========================================================
        "combo_pairs": {
            "Combo: Zelkova Workshop": {
                "partner_skill": "Zelkova Workshop",
                "effect": "stagger_resist",
                "effect_desc": "Hồi Kháng Choáng (Stagger Resist) cho cả team",
            },
            "Combo: Allas Workshop": {
                "partner_skill": "Allas Workshop",
                "effect": "feeble",
                "effect_desc": "Suy Nhược (Feeble)",
            },
            "Combo: Atelier Logic": {
                "partner_skill": "Atelier Logic",
                "effect": "bind_paralysis",
                "effect_desc": "Trói Buộc (Bind) + Tê Liệt (Paralysis)",
            },
        },
    },
    "the index nursefather - rien": {
        "name": "Nghị Định Của The Index", 
        "cost": 25, "min": 60, "max": 130, "dice": 1, "type": "sử dụng",
        "desc": "Thực thi bản án tử hình tuyệt đối theo ý chí và sự dẫn dắt của The Index.",
        "image_url": assets.EGO_RIEN,
        "skill_images": {
            # (fixed 2026-07-17, lần 5) Đã ĐỔI TÊN Skill 1 Phase 1 của identity này (xem
            # data/identities.py) từ "Lay the Blade on its Side" -> "With Tempered Secret,
            # Cut the Form" để khớp với ảnh card THẬT đang có sẵn bên dưới, thay vì để
            # trống/mất ảnh. Từ giờ key "With Tempered Secret, Cut the Form" phục vụ
            # CHUNG cho cả Skill 1 Phase 1 lẫn Skill 3 Phase 2 (2 skill khác phase, tra
            # cứu qua find_skill() không đụng độ vì mỗi phase chỉ tìm trong skill_list
            # riêng của phase đó).
            "Stab the Silence's Heart": assets.ID_RIEN_SKILL2,
            "Destroy the Sound": assets.ID_RIEN_SKILL3,
            "Furioso-Replica": assets.ID_RIEN_SKILL4,
            "Destroy the Sound, Crush Flat the Thought": assets.ID_RIEN_P2_SKILL1,
            "Stab the Heart of Silence, Penetrate the Memory": assets.ID_RIEN_P2_SKILL2,
            "With Tempered Secret, Cut the Form": assets.ID_RIEN_P2_SKILL3,
            "Furioso [Crescendo]": assets.ID_RIEN_P2_SKILL4,
            "Furioso [Lacrimosa-Crescendo]": assets.ID_RIEN_P2_SKILL5,
        }
    },

    # =========================================================
    # ANGELICA (Library of Ruina) — BETA. KHÔNG dùng cơ chế Manifest/Distort có sẵn
    # nguyên bản — EGO của cô rẽ 3 NHÁNH tùy (trạng thái Mặt Nạ, Sanity), TẤT CẢ đều
    # qua lệnh `/ego` (KHÔNG dùng `/awaken`):
    #   1) CHƯA đeo Mặt Nạ + Sanity ≥0  -> "Đeo Mặt Nạ": 0 dmg, KHÔNG cooldown, tồn
    #      tại VĨNH VIỄN tới khi tự gỡ (không tự hết theo lượt như Manifest thường).
    #      Mở khoá thêm Skill ẩn "Durandal" (qua /skill) + Max HP tăng lên 999.
    #   2) CHƯA đeo Mặt Nạ + Sanity <0   -> Tung "Waltz in White": Burst 4 Dice,
    #      28-48 DMG x1.5 (Ăn Mòn) = ~40.5-72 dmg TB mỗi viên, 2 CD, random mục
    #      tiêu, KHÔNG khoá vĩnh viễn (corroded LUÔN False cho Angelica — cô không
    #      có "corrosion_skill/corrosion_skills" nào để chuyển hẳn sang, khác Ardor
    #      Blossom/Black Silence) -> dùng lại được bình thường ở các lượt sau.
    #   3) ĐANG đeo Mặt Nạ (bất kỳ Sanity) -> "Gỡ Mặt Nạ": 0 dmg, 2 CD, mất
    #      Durandal, Max HP về lại gốc (350).
    # Toàn bộ 3 nhánh này được xử lý RIÊNG trong core/battle.py::_roll_ego_angelica()
    # và core/dungeon_battle.py::_roll_ego_angelica() (special-case theo identity_key/
    # equip_key == "angelica", cùng phong cách với các đoạn hardcode riêng cho Rien/
    # Butler/Heishou đã có sẵn trong 2 file đó) — KHÔNG tái sử dụng field
    # "type": "manifest" (STATE_EGO_TYPES) vì nhánh (2) cần vẫn hoạt động qua /ego.
    #
    # "manifest_skill"/"manifest_passive" bên dưới được TÁI SỬ DỤNG thuần làm NGUỒN
    # DỮ LIỆU hiển thị (get_manifest_skill()/get_manifest_skill_effect() ở
    # core/models.py) cho Skill ẩn "Durandal" lúc đang đeo Mặt Nạ — Angelica dùng cờ
    # RIÊNG player["masked"] (KHÔNG dùng player["ego_awakened"]) để tránh bị dính
    # cơ chế tự động COUNTER mọi đòn tấn công của hệ Manifest gốc (Butler/Heishou/
    # Contempt AWE) — cô không có passive kiểu counter đó.
    #
    # Passive "Soulmates" (buff hành động phụ chu kỳ 3-2 lượt) và "Grief-Stricken"
    # (debuff khi mất "the black silence" cùng team ngoài chu kỳ Soul Link) + cơ chế
    # "Kéo Tỉnh" (2 nấc, chỉ khi Black Silence cùng team đang Ăn Mòn) CHỈ có ý nghĩa
    # trong Dungeon (cần đồng đội) -> cài đặt trong core/dungeon_battle.py, KHÔNG áp
    # dụng ở PvP 1vs1 (core/battle.py) vì không có khái niệm "cùng team" ở đó.
    # =========================================================
    "angelica": {
        "name": "Waltz in White",
        "cost": 20, "min": 280, "max": 1580, "dice": 4, "type": "Distort",
        "desc": (
            "Một điệu Waltz câm lặng giữa lý trí và cơn điên — Angelica xoay tròn giữa việc "
            "khoác lên chiếc Mặt Nạ để trấn an chính mình, hay buông thả theo bản năng hủy diệt."
        ),
        "image_url": assets.EGO_ANGELICA_WALTZ_IN_WHITE,
        "image_url_normal": assets.ID_ANGELICA_MASKED_IDLE,

        "skill_images": {
            "Ashen Bond": assets.ID_ANGELICA_SKILL_ASHEN_BOND,
            "Unstable Bond": assets.ID_ANGELICA_SKILL_UNSTABLE_BOND,
            "Zelkova Workshop": assets.ID_ANGELICA_SKILL_ZELKOVA_WORKSHOP,
            "Allas Workshop": assets.ID_ANGELICA_SKILL_ALLAS_WORKSHOP,
            "Atelier Logic": assets.ID_ANGELICA_SKILL_ATELIER_LOGIC,
            "Wheels Industry": assets.ID_ANGELICA_SKILL_WHEELS_INDUSTRY,
            "Vigilant Stand": assets.ID_ANGELICA_SKILL_VIGILANT_STAND,
        },

        "manifest_skill": {
            "name": "Durandal", "dice": 4, "dmg_min": 32, "dmg_max": 940, "cooldown": 5,
        },
        "manifest_passive": "Đang **Đeo Mặt Nạ** — Max HP tăng vọt lên **6666**.",

        # --- BỘ SKILL PHỤ chỉ dùng được lúc ĐANG Đeo Mặt Nạ (player["masked"] == True) —
        # xem core/models.py::get_masked_extra_skills(). KHÁC với "manifest_skill" (đơn, CHỈ 1
        # skill ẩn "Durandal"): field này hỗ trợ NHIỀU skill cùng lúc, y hệt cơ chế
        # "corrosion_skills" (số nhiều) của The Black Silence — dùng qua `/skill` bằng tên
        # hoặc số thứ tự, nối tiếp NGAY SAU Durandal (skill_list gốc 7 + Durandal = số 8,
        # 3 Combo = số 9/10/11, Crystal Atelier/Furioso bên dưới = số 12/13).
        #
        # Cố tình COPY Y HỆT tên + chỉ số 3 Skill "Combo: X" của Black Silence (xem
        # EGO_DB["the black silence"]["corrosion_skills"] phía trên) theo đúng yêu cầu "giống
        # Roland" — đây là bộ Combat Page CHUNG giữa Angelica và Roland trong game gốc, nên
        # việc dùng chung tên + chỉ số + ảnh là ĐÚNG tinh thần gốc, không phải trùng lặp nhầm.
        # LƯU Ý: đây là skill RIÊNG của Angelica (không liên quan cơ chế combo_pairs/
        # get_combo_partner() bên dưới của Black Silence — 2 hệ thống độc lập nhau, xem thêm
        # ghi chú trong core/dungeon_battle.py::_apply_angelica_blacksilence_combo()).
        #
        # "Crystal Atelier" và "Furioso" mở khoá CÙNG lúc Đeo Mặt Nạ theo ĐÚNG cơ chế
        # Durandal ở trên (unlock khi masked=True, khoá lại khi Gỡ Mặt Nạ) — số liệu lấy
        # NGUYÊN từ 2 Skill cùng tên của "the black silence" (data/identities.py: Crystal
        # Atelier 1 Dice 15-25 DMG 2 CD, Furioso 1 Dice 200-200 DMG 0 CD), chỉ nhân DMG lên
        # (Crystal Atelier x10 -> 150-250, Furioso x2 -> 400-400), giữ nguyên Dice/Cooldown.
        "masked_extra_skills": [
            {"name": "Combo: Zelkova Workshop", "dice": 3, "dmg_min": 60, "dmg_max": 2600, "cooldown": 2},
            {"name": "Combo: Allas Workshop", "dice": 2, "dmg_min": 80, "dmg_max": 2600, "cooldown": 2},
            {"name": "Combo: Atelier Logic", "dice": 1, "dmg_min": 70, "dmg_max": 2100, "cooldown": 2},
            {"name": "Crystal Atelier", "dice": 2, "dmg_min": 150, "dmg_max": 1500, "cooldown": 2},
            {"name": "Furioso", "dice": 1, "dmg_min": 5000, "dmg_max": 5000, "cooldown": 2},
        ],

        "skill_images_masked": {
            "Durandal": assets.ID_ANGELICA_SKILL_DURANDAL,
            # Dùng ĐÚNG ảnh "Roland's Combo Pages" (assets.ID_ANGELICA_SKILL_COMBO_*) — cùng
            # 1 art gốc mà Black Silence dùng cho 3 Skill "Combo: X" của chính mình (xem
            # ID_BLACKSILENCE_SKILL_COMBO_* trong data/assets.py), KHÔNG phải ảnh đặt tạm.
            "Combo: Zelkova Workshop": assets.ID_ANGELICA_SKILL_COMBO_ZELKOVA_WORKSHOP,
            "Combo: Allas Workshop": assets.ID_ANGELICA_SKILL_COMBO_ALLAS_WORKSHOP,
            "Combo: Atelier Logic": assets.ID_ANGELICA_SKILL_COMBO_ATELIER_LOGIC,
            # Ảnh RIÊNG của Angelica cho 2 skill mới — KHÁC ảnh mà Black Silence dùng cho
            # skill cùng tên (ID_BLACKSILENCE_SKILL_CRYSTAL_ATELIER / _FURIOSO).
            "Crystal Atelier": assets.ID_ANGELICA_SKILL_CRYSTAL_ATELIER,
            "Furioso": assets.ID_ANGELICA_SKILL_FURIOSO,
        },


        # Chuỗi 2 embed hiện lúc BƯỚC VÀO trạng thái Đeo Mặt Nạ (nhánh Sanity>=0, /ego) —
        # xem cogs/combat.py::ego(). Gỡ Mặt Nạ (chiều ngược lại) KHÔNG hiện lại chuỗi này.
        "mask_transition_images": [
            assets.ID_ANGELICA_MASK_TRANSITION_1,
            assets.ID_ANGELICA_MASK_TRANSITION_2,
        ],

        "mask_max_hp": 6666,

        # =========================================================
        # TRẠNG THÁI "PHÒNG THỦ TUYỆT ĐỐI" (Tank Lockdown) — kích hoạt VĨNH VIỄN (tới hết
        # trận) ngay khi HP Angelica rớt <= tank_lockdown_hp_percent (25%) LẦN ĐẦU TIÊN.
        # Xem core/battle.py::_check_angelica_tank_lockdown() và
        # core/dungeon_battle.py::_apply_angelica_tank_lockdown() để biết cơ chế đầy đủ:
        #   - Khoá TOÀN BỘ hành động chủ động (attack/focus/clash/skill/ego/evade) — CHỈ
        #     còn dùng được /block để tank, vẫn có thể bị Stagger bình thường. Bản thân
        #     Angelica KHÔNG BAO GIỜ tự gây thêm damage nữa sau mốc này.
        #   - RÚT VŨ KHÍ + TRIỆU HỒI SKILL CHỈ XẢY RA Ở DUNGEON, VÀ CHỈ KHI The Black
        #     Silence còn sống trong CÙNG team: mỗi lượt (resolve_turn), Angelica rút 1
        #     vũ khí NGẪU NHIÊN trong danh sách bên dưới từ "găng tay đen tuyền" của mình
        #     rồi TRAO cho The Black Silence. Vũ khí nào ứng với NHIỀU hơn 1 Skill (field
        #     "skills" là list) -> random tiếp 1 TRONG SỐ các Skill đó, rồi CHÍNH The
        #     Black Silence thi triển NGAY Skill được chọn với 0 CD (bỏ qua hoàn toàn
        #     skill_cooldowns hiện tại của Black Silence) — xem
        #     core/models.py::roll_angelica_weapon_pull(). Nếu Angelica đi PvP 1vs1 (luôn
        #     không có đồng đội) hoặc đi Dungeon mà không có Black Silence cùng team,
        #     Angelica chỉ đứng phòng thủ thuần, KHÔNG có vũ khí/damage bonus nào cả.
        #
        # Ánh xạ Vũ Khí -> (các) Skill do NGƯỜI DÙNG CHỐT TRỰC TIẾP (2026-07-27, sau khi
        # xem card thật của Old Boys Workshop/Ranga Workshop) — KHÔNG còn là suy đoán:
        #   Hammer                 -> Old Boys Workshop
        #   Mace and Axe           -> Zelkova Workshop / Combo: Zelkova Workshop
        #   Dagger                 -> Ranga Workshop
        #   Gauntlets and Revolver -> Atelier Logic / Ranga Workshop / Combo: Atelier Logic
        #   Lance                  -> Allas Workshop / Combo: Allas Workshop
        #   Longsword              -> Durandal
        #   Greatsword             -> Wheels Industry
        #   Dual Blade             -> Crystal Atelier
        #   Shotgun                -> Atelier Logic / Combo: Atelier Logic
        # (Furioso KHÔNG nằm trong bất kỳ vũ khí nào theo yêu cầu — không dùng ở đây.)
        #
        # Nguồn số liệu từng Skill:
        #   - Ranga Workshop/Allas Workshop/Atelier Logic/Wheels Industry/Durandal/Crystal
        #     Atelier: giữ NGUYÊN số liệu đã có sẵn ở data/identities.py (Skill thường của
        #     "the black silence") — KHÔNG đổi để tránh 1 Skill hiện 2 chỉ số khác nhau ở
        #     2 chỗ trong bot (/help vs lúc rút vũ khí).
        #   - Zelkova Workshop: giữ NGUYÊN số liệu Skill riêng của chính Angelica ở
        #     data/identities.py (3 Dice, 140-240 DMG, 2 CD).
        #   - Combo: Zelkova Workshop/Combo: Allas Workshop/Combo: Atelier Logic: giữ
        #     NGUYÊN số liệu "corrosion_skills" của "the black silence" phía trên (tầng
        #     Distortion — dmg rất cao, 60-1600/80-1600/70-1100) — CHỈ mượn số liệu hiển
        #     thị, không liên quan trạng thái Ăn Mòn thật của "the black silence".
        #   - Old Boys Workshop: SKILL MỚI, lấy thẳng từ card thật người dùng gửi (chỉ tính
        #     xúc xắc TẤN CÔNG, bỏ qua xúc xắc Block/hiệu ứng hồi Stagger Resist vì engine
        #     bot không mô phỏng Block trên Skill của AI/hành động tự động) -> 1 Dice, 4-8
        #     DMG. ⚠️ Ảnh Skill (skill_image) hiện ĐANG RỖNG — xem TODO ở
        #     data/assets.py::ID_BLACKSILENCE_SKILL_OLD_BOYS_WORKSHOP, cần link CDN thật.
        # =========================================================
        "tank_lockdown_hp_percent": 0.25,
        "tank_lockdown_weapons": [
            {"weapon": "Hammer", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_HAMMER,
             "skills": [
                 {"skill_name": "Old Boys Workshop", "dice": 1, "dmg_min": 400, "dmg_max": 2600,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_OLD_BOYS_WORKSHOP},
             ]},
            {"weapon": "Mace and Axe", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_MACE_AXE,
             "skills": [
                 {"skill_name": "Zelkova Workshop", "dice": 3, "dmg_min": 140, "dmg_max": 950,
                  "skill_image": assets.ID_ANGELICA_SKILL_ZELKOVA_WORKSHOP},
                 {"skill_name": "Combo: Zelkova Workshop", "dice": 3, "dmg_min": 60, "dmg_max": 2600,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_COMBO_ZELKOVA_WORKSHOP},
             ]},
            {"weapon": "Dagger", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_DAGGER,
             "skills": [
                 {"skill_name": "Ranga Workshop", "dice": 3, "dmg_min": 30, "dmg_max": 950,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_RANGA_WORKSHOP},
             ]},
            {"weapon": "Gauntlets and Revolver", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_GAUNTLETS_REVOLVER,
             "skills": [
                 {"skill_name": "Atelier Logic", "dice": 1, "dmg_min": 300, "dmg_max": 1900,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_ATELIER_LOGIC},
                 {"skill_name": "Ranga Workshop", "dice": 3, "dmg_min": 30, "dmg_max": 900,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_RANGA_WORKSHOP},
                 {"skill_name": "Combo: Atelier Logic", "dice": 1, "dmg_min": 70, "dmg_max": 2100,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_COMBO_ATELIER_LOGIC},
             ]},
            {"weapon": "Lance", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_LANCE,
             "skills": [
                 {"skill_name": "Allas Workshop", "dice": 1, "dmg_min": 150, "dmg_max": 1750,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_ALLAS_WORKSHOP},
                 {"skill_name": "Combo: Allas Workshop", "dice": 2, "dmg_min": 80, "dmg_max": 2600,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_COMBO_ALLAS_WORKSHOP},
             ]},
            {"weapon": "Longsword", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_LONGSWORD,
             "skills": [
                 {"skill_name": "Durandal", "dice": 4, "dmg_min": 100, "dmg_max": 950,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_DURANDAL},
             ]},
            {"weapon": "Greatsword", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_GREATSWORD,
             "skills": [
                 {"skill_name": "Wheels Industry", "dice": 1, "dmg_min": 3000, "dmg_max": 3000,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_WHEELS_INDUSTRY},
             ]},
            {"weapon": "Dual Blade", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_DUAL_BLADE,
             "skills": [
                 {"skill_name": "Crystal Atelier", "dice": 1, "dmg_min": 150, "dmg_max": 2100,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_CRYSTAL_ATELIER},
             ]},
            {"weapon": "Shotgun", "weapon_image": assets.ID_BLACKSILENCE_WEAPON_SHOTGUN,
             "skills": [
                 {"skill_name": "Atelier Logic", "dice": 1, "dmg_min": 300, "dmg_max": 1900,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_ATELIER_LOGIC},
                 {"skill_name": "Combo: Atelier Logic", "dice": 1, "dmg_min": 70, "dmg_max": 2100,
                  "skill_image": assets.ID_BLACKSILENCE_SKILL_COMBO_ATELIER_LOGIC},
             ]},
        ],

        "angelica_passive_soulmates": (
            "**Soulmates** *(chỉ khi cùng team Dungeon với The Black Silence)* — Mỗi 3 lượt, cả "
            "hai cùng nhận 1 hành động phụ MIỄN PHÍ (Attack/Skill không tốn lượt) trong 3 lượt kế "
            "tiếp, rồi nghỉ 2 lượt trước khi lặp lại chu kỳ 3-2."
        ),
        "angelica_passive_grief_stricken": (
            "**Grief-Stricken** — Nếu The Black Silence cùng team gục ngã NGOÀI lúc chu kỳ Soul "
            "Link đang active, Angelica nhận 3 stack Bind + Paralysis + Fragile, đồng thời được "
            "mượn thêm 2 Skill của Roland (Durandal + Wheels Industry) tới hết trận."
        ),
        "angelica_kill_pull": (
            "**Kéo Tỉnh** *(2 nấc, chỉ khi The Black Silence cùng team đang Ăn Mòn)* — Angelica có "
            "thể dùng 1 hành động phụ để cố gắng kéo tỉnh đồng đội: lần 1 không gây sát thương, giữ "
            "nguyên Sanity; lần 2 không gây sát thương nhưng ép Sanity của Black Silence về 0."
        ),
    },

    # =========================================================
    # RODION (The House of Spiders: The Thumb Nursefather) — KHÔNG có E.G.O trong dữ liệu
    # nguồn -> entry này chỉ chứa ảnh Skill + Poise. "ego_disabled": True là cờ TỰ ĐẶT để
    # nơi gọi /ego (cogs/combat.py) chặn lệnh cho id này — xem core/rodion.py cho mọi cơ chế
    # riêng khác (Eye of Precognition, Acceleration Round, Overheat, Game Target, Disposal...).
    # Ảnh Skill = icon Skill trên limbuscompany.wiki.gg (URL ghép từ tên file thật trên trang).
    # =========================================================
    "the thumb nursefather - rodion": {
        "ego_disabled": True,
        "skill_images": {
            "Colpi di Taglio": "https://cdn.discordapp.com/attachments/1517544848918450191/1558425551373340752/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_1-1.gif?ex=6acb6465&is=6aca12e5&hm=1669d7f5b18ed63e03c984ce4cc244670ef50c06a29abf45c14248e6f0c04ee6&",
            "Sezionatura di Coniglio": "https://cdn.discordapp.com/attachments/1517544848918450191/1558429471655329802/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_1-2.gif?ex=6acb680c&is=6aca168c&hm=75eafd9c0d3b0033ab2cd3ac61a3de80f8f0f4e2dfe0baf4ac369c3c984afaa5&",
            "I'll Gladly Blast a Hole Through Ya": "https://cdn.discordapp.com/attachments/1517544848918450191/1558488275465797742/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_2-1.gif?ex=6acb9ed0&is=6aca4d50&hm=72c63fb0c72cb8c7292dc22b7ed6f64462b2b11bec9e825acd8a1ea2ff78a99b&",
            "Sezionatura di Cervo": "https://cdn.discordapp.com/attachments/1517544848918450191/1558494625474547834/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_2-2.gif?ex=6acba4ba&is=6aca533a&hm=d4a51533a5ce4b3d5a29a61fd1c2e2dcd9358e4d5b56d548455b50e99b59abc6&",
            "Sezionatura di Elefante": "https://cdn.discordapp.com/attachments/1517544848918450191/1558499208988860547/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_3-1.gif?ex=6acba8fe&is=6aca577e&hm=9227b9dc3f99a3d01c331c10d522b2851751703f050232ca19f5eec629d2eb66&",
            "Disposal": "https://cdn.discordapp.com/attachments/1517544848918450191/1558501819234386031/The_House_of_Spiders_The_Thumb_Nursefather_Rodion_Skill_3-2a.gif?ex=6acbab6d&is=6aca59ed&hm=da85e53970f2a59dc0886a3ec36142b4985b55cdafa4fdcfaf1d39960152e265&",
        },
        # Poise dùng engine crit-stack có sẵn (như Ryōshū). Cervo: "[On Use] +4 Poise Count" và
        # Coin 1 "[On Hit] Gain 5 Poise" -> khai theo từng Coin.
        "poise": {
            "max_stack": 30,
            "gain_per_action": 2,
            "gain_per_coin_by_skill": {"Sezionatura di Cervo": [5, 0, 0]},
            "crit_chance_per_stack": 0.05,
            "crit_chance_cap": 0.8,
            "crit_dmg_multiplier": 1.8,
            "ego_dmg_bonus_per_stack": 0,
            "decay_per_turn": 1,
        },
    },

    # =========================================================
    # MORTENAX BLADE — 2 EGO (Fornax Ex Corpore = biến hình, Tenax Per Ignem = AOE
    # chia dmg khi ĐANG biến hình). Engine hiện tại (STATE_EGO_TYPES ở core/models.py)
    # chỉ hỗ trợ sẵn "Burst" (1 EGO/lệnh /ego) hoặc "Manifest" (1 EGO trạng thái/lệnh
    # /awaken) — KHÔNG có sẵn khái niệm "2 EGO Burst khác nhau tuỳ trạng thái". Angelica
    # (EGO_DB["angelica"] ở trên) từng cần y hệt kiểu rẽ nhánh này, xử lý bằng
    # special-case theo identity_key trong core/battle.py::_roll_ego_angelica() +
    # core/dungeon_battle.py::_roll_ego_angelica() — Mortenax Blade cần 1 hàm
    # _roll_ego_mortenax() tương tự (xem MORTENAX_PHASE2_TODO.md). Field "phase2_ego"/
    # "activation_requirement"/"hp_cost"/"max_targets" bên dưới là field TỰ ĐẶT, CHƯA
    # được core/models.py đọc — chỉ có tác dụng SAU khi code Phase 2 xong.
    # =========================================================
    "mortenax blade": {
        # --- EGO 1: Fornax Ex Corpore (điều kiện: Sanity = -45 VÀ HP < 250) ---
        "name": "Fornax Ex Corpore",
        "cost": 0,
        "min": 0, "max": 0, "dice": 0, "type": "Distort",
        "desc": (
            "Trở thành Mortenax Blade \"Blazing Flames\" — tăng giới hạn HP lên 4444 "
            "(không hồi, chỉ nhận thêm 2445 HP ảo), nhận 50% miễn thương. Khi HP về 0 sẽ "
            "thoát dạng, hồi 199 HP cố định, Sanity về 0."
        ),
        "image_url": "https://static2.klipy.com/ii/4493325008d34b7bf8cd6813cd5c1619/ba/72/AyBPAUWtXxUeD1svSi.gif",
        "activation_requirement": {"sanity_exact": -45, "hp_below": 250},
        # ⚠️ Dict PHẲNG gộp chung skill của CẢ Phase 1 lẫn Phase 2 (giống convention của
        # Rien ở "the index nursefather - rien" bên trên) — get_skill_image() tra thẳng
        # theo tên Skill, không quan tâm skill đó thuộc phase nào, nên KHÔNG tách riêng
        # 2 dict con cho 2 phase. Trước bản sửa này chỉ có 2/5 Skill (thiếu hẳn 3 Skill
        # Phase 1 gốc) — thiếu entry nào thì get_skill_image() trả về "" và tự fallback
        # về ảnh Attack chung (attack_image_url/phase2_image_urls["attack"]), không
        # crash, nhưng sẽ không có ảnh riêng cho từng chiêu như các id khác đang có.
        "skill_images": {
            # --- Phase 1 (Mortenax Blade gốc, xem data/identities.py::skills) ---
            "Flame Charge": "https://static2.klipy.com/ii/4493325008d34b7bf8cd6813cd5c1619/40/25/NkYzJfbrZb2kLsP5P3.gif",
            "Sword Dance": "https://media.discordapp.net/attachments/1537520675550535872/1540422799167070218/hsr-mortenax-blade-best-teams.png?ex=6a912646&is=6a8fd4c6&hm=cfbeac9cec9bdac8ba54359deb0cdd7e0443cd26598cb9bf3d7699c286e60690&format=webp&quality=lossless&width=768&height=431&",
            "Blood Feast": "https://media.discordapp.net/attachments/1537520675550535872/1540423063508885634/1b8ea1ec4405bdc0b69db51c04c6133e.png?ex=6a912686&is=6a8fd506&hm=da8be54d0eef0503b30de0fe2a0ec7cceca3692db62f5e062a1716e71288a61e&=&format=webp&quality=lossless&width=512&height=336",
            # --- Phase 2 (Blazing Flames, xem data/identities.py::phase2_skills) ---
            # ⚠️ TẠM: link gif riêng cho Skill này từng là 1 URL TRANG klipy.com (không
            # phải link ảnh/gif thật) -> Discord không hiện được, gây vỡ ảnh cả embed
            # kết quả lượt (xem bug report). Trỏ TẠM về đúng ảnh EGO chính của Mortenax
            # Blade (khớp identities.py::phase2_image_urls["transition"]) cho tới khi
            # có link gif thật riêng cho Skill này.
            "A Rain of Blades Seals Fate": "https://static2.klipy.com/ii/a8ada81afc59159ea5c8927feffa2e31/eb/d8/OK9Ay7IrUKEigYvD.gif",
            "FACE ME": "https://cdn.discordapp.com/attachments/1537520675550535872/1540423971747659806/0306cf52d0e2066e54272ec6e994477f.png?ex=6a91275e&is=6a8fd5de&hm=38198fa868126836dda7f4d332864bab7a95197d8960213689f9066e708536a2&",
        },

        # --- EGO 2: Tenax Per Ignem (CHỈ dùng được KHI ĐANG Blazing Flames) ---
        "phase2_ego": {
            "name": "Tenax Per Ignem",
            "cost": 0,
            "min": 10000, "max": 10000, "dice": 1, "type": "Distort",
            "desc": "Dồn toàn bộ ngọn lửa còn sót lại, chia đều sát thương cho tối đa 5 mục tiêu trên sân.",
            "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1543365869420417106/blade-hsr-honkai-star-rail.gif?ex=6a949af9&is=6a934979&hm=810ca532bf5990eb745449c0a3dc6ba11123c950413497b03e7ebc0c4ad1494d&",
            "hp_cost": 50,
            "cooldown": 5,
            "max_targets": 5,
            "requires_transformed": True,
        },

        # --- Nội tại (hiển thị /help, /id — logic thật chưa wire, xem TODO) ---
        "passive_text": (
            "🔥 **Huyết Hỏa** — mỗi 1 HP mất đi = +1 tầng Huyết Hỏa. Có thể dùng Huyết Hỏa "
            "thay HP khi cast Skill; ở dạng Mortenax Blade nếu ăn sát thương chí tử sẽ tiêu "
            "Huyết Hỏa như 1 thanh máu số 2, giữ HP ở mức 1.\n"
            "🛡️ **Nhục Thân Bất Hoại** — mỗi 5% HP đã mất = +2.5% miễn thương, tối đa 40%. "
            "Không thể `/block`, dùng được MỌI Skill kể cả khi Sanity ở mức -45.\n"
            "⚔️ **Karma** — +1 tầng mỗi lần dính sát thương (nếu bị nhiều mục tiêu đánh cùng "
            "lượt thì +1 tầng CHO MỖI mục tiêu). Skill 4 tốn 7 tầng Karma để kích hoạt bị "
            "động riêng.\n"
            "🔀 **Infinite Fury** *(chỉ khi đang Blazing Flames)* — sát thương mục tiêu khác "
            "(không phải bản thân/đồng minh) nhận vào +30%; 50% tỉ lệ đòn nhắm đồng minh nhảy "
            "sang nhắm bản thân."
        ),
    },
}

# 💗 Đăng ký E.G.O Awakening (Phase 1) + Corrosion (Phase 2) cho QoH Don từ data/qoh_don_kit.py
try:
    from data import qoh_don_kit as _qoh_kit
    if _qoh_kit.QOH_KEY not in EGO_DB:
        _qoh_aw = _qoh_kit.EGO["awaken"]
        _qoh_co = _qoh_kit.EGO["corrosion"]
        EGO_DB[_qoh_kit.QOH_KEY] = {
            "name": _qoh_aw["name"],
            "cost": _qoh_kit.EGO_COST,
            "min": _qoh_aw["base"],
            "max": _qoh_aw["base"] + _qoh_aw["coin"] * len(_qoh_aw["coins"]),
            "dice": len(_qoh_aw["coins"]),
            "type": "sử dụng",
            "desc": _qoh_kit.EGO_QUOTES.get("awaken", ""),
            "image_url_normal": _qoh_kit.IMG.get("ego_awaken_idle") or "",
            "image_url": _qoh_kit.IMG.get("ego_awaken") or _qoh_kit.IMG.get("ego_awaken_idle") or "",
            "corrosion_name": _qoh_co["name"],
            "corrosion_skill_text": _qoh_kit.EGO_QUOTES.get("corrosion", ""),
            "corrosion_skill": {
                "name": _qoh_co["name"],
                "dice": len(_qoh_co["coins"]),
                "dmg_min": _qoh_co["base"] + _qoh_co["coin"] * len(_qoh_co["coins"]),
                "dmg_max": _qoh_co["base"],
                "cooldown": _qoh_kit.EGO_COOLDOWN,
                "image_url": _qoh_kit.IMG.get("ego_corrosion") or _qoh_kit.IMG.get("ego_corrosion_idle") or "",
                "idle_image_url": _qoh_kit.IMG.get("ego_corrosion_idle") or "",
            },
            "skill_images": {
                _qoh_kit.NAMES["1-1"]: _qoh_kit.IMG.get("plus_skill1") or "",
                _qoh_kit.NAMES["2-1"]: _qoh_kit.IMG.get("plus_skill2") or "",
                _qoh_kit.NAMES["3-1"]: _qoh_kit.IMG.get("plus_skill3") or "",
                _qoh_kit.NAMES["1-2"]: _qoh_kit.IMG.get("minus_skill1") or "",
                _qoh_kit.NAMES["2-2"]: _qoh_kit.IMG.get("minus_skill2") or "",
                _qoh_kit.NAMES["3-2"]: _qoh_kit.IMG.get("minus_skill3") or "",
            },
        }
except Exception as _exc:
    print(f"[egos] Bỏ qua QoH Don: {_exc}")

# 🗡️ Đăng ký KoD / Sword Rodion (chưa có E.G.O riêng, giữ ảnh thẻ skill từ data/sword_rodion_kit.py)
try:
    from data import sword_rodion_kit as _sword_kit
    if _sword_kit.SWORD_KEY not in EGO_DB:
        EGO_DB[_sword_kit.SWORD_KEY] = {
            "ego_disabled": True,
            "skill_images": {
                _sword_kit.NAMES["1-1"]: _sword_kit.IMG.get("blessing_skill1") or "",
                _sword_kit.NAMES["2-1"]: _sword_kit.IMG.get("blessing_skill2") or "",
                _sword_kit.NAMES["3-1"]: _sword_kit.IMG.get("blessing_skill3") or "",
                _sword_kit.NAMES["D1"]: _sword_kit.IMG.get("blessing_defense") or "",
                _sword_kit.NAMES["1-2"]: _sword_kit.IMG.get("despair_skill1") or "",
                _sword_kit.NAMES["2-2"]: _sword_kit.IMG.get("despair_skill2") or "",
                _sword_kit.NAMES["3-2"]: _sword_kit.IMG.get("despair_skill3") or "",
                _sword_kit.NAMES["D2"]: _sword_kit.IMG.get("despair_defense") or "",
            },
        }
except Exception as _exc:
    print(f"[egos] Bỏ qua KoD Rodion: {_exc}")