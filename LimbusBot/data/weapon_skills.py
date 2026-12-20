"""data/weapon_skills.py

🆕 SKILL SONG VŨ KHÍ: mỗi trường phái có thêm 10 Skill "<class>_dual_NN" (DUAL_WEAPON_SKILLS,
cuối file phần dữ liệu) — chỉ dùng được khi cầm 2 vũ khí CÙNG LỚP, xem chú thích ở đó.

⚖️ BẢN CÂN BẰNG "dmg_base" v3 — HẠ THANG VỀ NGANG Skill Thuỷ (data/personal_skills.py).
Bản trước lấy Katana Skill 10 = 5.00 (500% máu tối đa mục tiêu) làm thang chuẩn, cao
gấp ~10 lần Skill Thuỷ mạnh nhất (Thánh Cấp, max 0.47) nên 1 đòn giết gần như mọi thứ
(overkill hiển thị hàng chục nghìn ở Tháp Babel). Bản này làm lại toàn bộ:

    dmg_base[i] = THANG_CHUẨN[i] * hệ_số_trường_phái

    THANG_CHUẨN (Katana / Thiết Trụ = 1.00x), 10 Skill:
        0.05 / 0.07 / 0.09 / 0.12 / 0.15 / 0.19 / 0.23 / 0.28 / 0.34 / 0.40
    - Skill 1 = 0.05 ngang Skill Thuỷ Sơ Cấp; Skill 10 = 0.40 dưới Thánh Cấp (0.47) vì
      Skill Vũ Khí còn được cộng dmg vũ khí đang cầm + hệ số Thông Thạo (+2%/Level).
    - Đường cong tăng đều (không còn nhảy vọt 0.30 -> 1.00 ở Skill 5 -> 6 như trước).
    hệ_số_trường_phái GIỮ NGUYÊN thứ bậc bản cũ = Skill10_bản_cũ / 5.00
    (Katana/Thiết Trụ 1.00, Đại Kiếm/Búa 0.95, Rìu/Lưỡi Hái 0.90, Trường Kiếm/Cung 0.85,
    Nỏ 0.825, Quạt/Quyền 0.80, Thương 0.75, Rapier/Đĩa 0.70, Sách Phép 0.675,
    Trượng 0.625, Đũa Phép 0.55, Đoản Kiếm 0.50).
    Muốn chỉnh riêng 1 trường phái: sửa dmg_base của trường phái đó, hoặc đổi CURVE.

Database "Skill Vũ Khí" (Weapon Mastery Skills) — mỗi trường phái Vũ Khí (18 lớp,
data/weapons.py::WEAPON_CLASSES) có ĐÚNG 10 Skill riêng, mở khoá THEO ĐỘ THÔNG THẠO
(core/equipment.py::get_weapon_mastery() / magic_mastery_level(), trần Level 50) của
ĐÚNG lớp vũ khí ĐANG TRANG BỊ — dùng qua CHUNG lệnh `/kynang` với Skill Cá Nhân
(data/personal_skills.py), xem core/weapon_skills.py::use_weapon_skill() để biết
luồng gọi/tích hợp — Cog tra `skill_key` ở data/personal_skills.py::PERSONAL_SKILLS
TRƯỚC, KHÔNG thấy mới tra tiếp WEAPON_SKILLS_BY_KEY ở đây.

⚠️ CHỈ LÀ DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/weapons.py, data/personal_skills.py.

===================================================================
⚔️ SÁT THƯƠNG — DÙNG CHUNG ĐÚNG 1 CÔNG THỨC VỚI /kynang THƯỜNG (KHÔNG viết công
thức mới), CỘNG 2 NGUỒN ĐỘC LẬP đúng như yêu cầu:
===================================================================
    1. "dmg_base" bên dưới — % TRẦN Sinh Mệnh Tuần mục tiêu, ĐÚNG cách
       core/personal_skill_duel.py::base_percent_for_skill() đã tính cho 49 Skill
       Thuỷ (nhân thêm hệ số theo mastery_level, PROF_DAMAGE_BONUS_PER_LEVEL) — đây
       là "dmg base ban đầu của skill đó".
    2. Vũ khí ĐANG TRANG BỊ — CỘNG THẲNG dmg cố định qua core/equipment.py::
       apply_weapon_bonus() (item["damage"] * hệ số Thông Thạo, nhân đôi nếu crit,
       cộng % Nhẫn Sát Thương) — ĐÃ tự động chạy vì use_weapon_skill() tái dùng
       ĐÚNG core/personal_skill_duel.py::_resolve_incoming() (hàm nội bộ vốn LUÔN
       gọi apply_weapon_bonus() cho MỌI đòn, kể cả Skill) — đây là "base dmg của vũ
       khí bạn equip".
Nói cách khác: Skill Vũ Khí = Skill Thuỷ bình thường về mặt CÔNG THỨC, chỉ khác
NGUỒN TÀI NGUYÊN (Stamina thay Mana, xem "stamina_cost") và ĐIỀU KIỆN MỞ KHOÁ
(Thông Thạo Vũ Khí thay vì "sở hữu Skill").

===================================================================
MỞ KHOÁ — 10 MỐC THÔNG THẠO CỐ ĐỊNH, DỒN SỚM (3/6/9/.../30) so với trần Level 50:
    [3, 6, 9, 12, 15, 18, 21, 24, 27, 30]
===================================================================

image_url — ĐỂ TRỐNG ("") THEO YÊU CẦU, dán tay sau — dùng skill_image_url() ở cuối
file để tự rơi về ảnh trường phái chung (data/weapons.py::WEAPON_CLASS_IMAGES) khi
chưa dán.

Cấu trúc 1 Skill — CỐ Ý cùng bộ field với data/personal_skills.py::PERSONAL_SKILLS
(dmg_base/target_mode/special_effects) ĐỂ TÁI DÙNG THẲNG được")
core/personal_skill_duel.py::_apply_damage_special_effects()/_resolve_incoming(),
CỘNG THÊM vài field RIÊNG cho Skill Vũ Khí:
    "key": str                   — ID cố định, VD "longsword_01".
    "name": str                   — tên hiển thị kèm emoji trường phái.
    "description": str            — mô tả ngắn.
    "weapon_class": str            — class_key BẮT BUỘC (data/weapons.py) — CHỈ dùng
                                    được khi đang trang bị ĐÚNG lớp này.
    "mastery_level_req": int      — Thông Thạo TỐI THIỂU của ĐÚNG lớp vũ khí này.
    "stamina_cost": int            — Thể Lực tiêu hao (core/stamina.py), THAY Mana.
    "dmg_base": float              — % trần Sinh Mệnh Tuần mục tiêu (như Skill Thuỷ).
    "target_mode": "single"        — CỐ ĐỊNH, Skill Vũ Khí chỉ nhắm 1 mục tiêu.
    "special_effects": []          — để trống, chỗ mở rộng sau (multi_hit, DoT...).
    "elements": list[str]          — CHỈ có ở 3 lớp "magic" (staff/wand/grimoire),
                                    non-empty để core/equipment.py::_skill_is_magic()
                                    nhận đúng là Skill Phép (khớp luật chặn Phép/Kiếm
                                    Kỹ đã có sẵn) — 15 lớp còn lại KHÔNG có field này.
    "image_url": str               — để trống "", dán tay sau.
"""

MASTERY_LEVEL_REQS: list[int] = [3, 6, 9, 12, 15, 18, 21, 24, 27, 30]

WEAPON_SKILLS: dict[str, list[dict]] = {}

WEAPON_SKILLS["longsword"] = [
    {
        "key": "longsword_01",
        "name": "🗡️ Trường Kiếm - Khởi Chiêu",
        "description": "Chiêu thức nhập môn — mở đầu bài luyện, đòn đánh dứt khoát hơn hẳn Đánh Thường. (Skill 1/10 của Trường Kiếm, cần Thông Thạo Lv.3.)",
        "weapon_class": "longsword",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.043,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "longsword_02",
        "name": "🗡️ Trường Kiếm - Liên Hoàn",
        "description": "Tung liên tiếp 2 nhịp chém đều tay, đúng bài bản kiếm thuật chính thống. (Skill 2/10 của Trường Kiếm, cần Thông Thạo Lv.6.)",
        "weapon_class": "longsword",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.06,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "longsword_03",
        "name": "🗡️ Trường Kiếm - Phá Thế",
        "description": "Đánh thẳng vào sơ hở của đối phương, xuyên qua thế phòng thủ đang gài. (Skill 3/10 của Trường Kiếm, cần Thông Thạo Lv.9.)",
        "weapon_class": "longsword",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.076,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "longsword_04",
        "name": "🗡️ Trường Kiếm - Cuồng Phong",
        "description": (
            "Vung hết sức, chuôi kiếm đập thẳng vào sơ hở khiến đối phương choáng "
            "váng, mất luôn lượt hành động kế tiếp. (Skill 4/10 của Trường Kiếm, cần "
            "Thông Thạo Lv.12.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.102,
        "target_mode": "single",
        "special_effects": [{"type": "stun_action", "turns": 1}],
        "image_url": "",
    },
    {
        "key": "longsword_05",
        "name": "🗡️ Trường Kiếm - Trảm Phách",
        "description": (
            "Một đòn dồn toàn lực, uy lực áp đảo — càng hiệu quả hơn khi đối phương "
            "đã kiệt sức, gần như là đòn kết liễu. (Skill 5/10 của Trường Kiếm, cần "
            "Thông Thạo Lv.15.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.128,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "longsword_06",
        "name": "🗡️ Trường Kiếm - Ám Ảnh",
        "description": (
            "Đòn đánh hiểm hóc, ánh kiếm loé lên làm chói mắt — đối phương ra đòn kế "
            "tiếp trong mù mờ, dễ trượt hơn hẳn. (Skill 6/10 của Trường Kiếm, cần "
            "Thông Thạo Lv.18.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.162,
        "target_mode": "single",
        "special_effects": [{"type": "blind_debuff", "value": 0.25}],
        "image_url": "",
    },
    {
        "key": "longsword_07",
        "name": "🗡️ Trường Kiếm - Huyết Chiến",
        "description": (
            "Bất chấp thương tích, lấy công làm thủ — 3 nhịp chém dồn dập, xuyên "
            "thẳng qua mọi thế phòng thủ. (Skill 7/10 của Trường Kiếm, cần Thông "
            "Thạo Lv.21.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.196,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "longsword_08",
        "name": "🗡️ Trường Kiếm - Diệt Thế",
        "description": (
            "Chiêu thức cao cấp, sát thương vượt xa các chiêu trước — đặc biệt tàn "
            "khốc với kẻ địch đã yếu máu. (Skill 8/10 của Trường Kiếm, cần Thông "
            "Thạo Lv.24.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.238,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.35, "bonus": 0.6}],
        "image_url": "",
    },
    {
        "key": "longsword_09",
        "name": "🗡️ Trường Kiếm - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — 4 nhịp chém liên hoàn, ra đòn dứt khoát tới mức "
            "né tránh trở nên vô nghĩa. (Skill 9/10 của Trường Kiếm, cần Thông Thạo "
            "Lv.27.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.289,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 4}, {"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "longsword_10",
        "name": "🗡️ Trường Kiếm - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 2 nhát chém xuyên thế thủ dồn "
            "dập, kết thúc bằng cú đập chuôi kiếm khiến đối phương choáng váng hoàn "
            "toàn. (Skill 10/10 của Trường Kiếm, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "longsword",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.34,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "pierce_block"},
            {"type": "stun_action", "turns": 1},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["greatsword"] = [
    {
        "key": "greatsword_01",
        "name": "⚔️ Đại Kiếm - Khởi Chiêu",
        "description": (
            "Chiêu thức nhập môn — dù chỉ mới luyện, một nhát chém 2 tay đã nặng hơn "
            "hẳn Đánh Thường thường thấy. (Skill 1/10 của Đại Kiếm, cần Thông Thạo "
            "Lv.3.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.048,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "greatsword_02",
        "name": "⚔️ Đại Kiếm - Liên Hoàn",
        "description": "Vung liên tiếp 2 nhát chém nặng nề, chậm nhưng đòn nào cũng dồn trọn sức nặng lưỡi kiếm. (Skill 2/10 của Đại Kiếm, cần Thông Thạo Lv.6.)",
        "weapon_class": "greatsword",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.067,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "greatsword_03",
        "name": "⚔️ Đại Kiếm - Phá Thế",
        "description": "Sức nặng 2 tay dồn vào 1 nhát chém đủ để đè bẹp mọi thế phòng thủ, khiên hay vũ khí chặn đều vô ích. (Skill 3/10 của Đại Kiếm, cần Thông Thạo Lv.9.)",
        "weapon_class": "greatsword",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.085,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "greatsword_04",
        "name": "⚔️ Đại Kiếm - Cuồng Phong",
        "description": (
            "Vung trọn vòng cung rộng bằng cả thân kiếm — chậm nhưng phủ kín mọi "
            "hướng né, đối phương gần như không có chỗ tránh. (Skill 4/10 của Đại "
            "Kiếm, cần Thông Thạo Lv.12.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.114,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "greatsword_05",
        "name": "⚔️ Đại Kiếm - Trảm Phách",
        "description": (
            "Đúng tên gọi — một nhát chém dồn toàn lực nhằm dứt điểm, đặc biệt tàn "
            "khốc với kẻ địch đã yếu máu. (Skill 5/10 của Đại Kiếm, cần Thông Thạo "
            "Lv.15.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.142,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.35, "bonus": 0.6}],
        "image_url": "",
    },
    {
        "key": "greatsword_06",
        "name": "⚔️ Đại Kiếm - Ám Ảnh",
        "description": (
            "Dù đỡ được mũi kiếm, chấn động từ sức nặng lưỡi thép vẫn xuyên qua, "
            "khiến đối phương choáng váng mất luôn lượt kế tiếp. (Skill 6/10 của Đại "
            "Kiếm, cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.18,
        "target_mode": "single",
        "special_effects": [{"type": "stun_action", "turns": 1}],
        "image_url": "",
    },
    {
        "key": "greatsword_07",
        "name": "⚔️ Đại Kiếm - Huyết Chiến",
        "description": (
            "Bất chấp thương tích, dồn cả thân người vào 1 nhát chém xuyên thủ — "
            "càng hiệu quả hơn nếu đối phương đã yếu máu. (Skill 7/10 của Đại Kiếm, "
            "cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.218,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "greatsword_08",
        "name": "⚔️ Đại Kiếm - Diệt Thế",
        "description": (
            "Chiêu thức cao cấp — vòng chém rộng không chỗ né, dứt điểm gọn gàng kẻ "
            "địch đã cạn sức. (Skill 8/10 của Đại Kiếm, cần Thông Thạo Lv.24.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.266,
        "target_mode": "single",
        "special_effects": [
            {"type": "ignore_evade"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "greatsword_09",
        "name": "⚔️ Đại Kiếm - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — 2 nhát chém nặng dồn dập, mỗi nhát đều đủ sức đè "
            "bẹp mọi thế thủ. (Skill 9/10 của Đại Kiếm, cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.323,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}, {"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "greatsword_10",
        "name": "⚔️ Đại Kiếm - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 2 nhát chém xuyên thủ dồn toàn "
            "lực, chấn động cuối cùng đủ sức quật ngã hoàn toàn đối phương. (Skill "
            "10/10 của Đại Kiếm, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "greatsword",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.38,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "pierce_block"},
            {"type": "stun_action", "turns": 1},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["katana"] = [
    {
        "key": "katana_01",
        "name": "🎌 Trường phái Katana: Nhất Thiểm",
        "description": (
            "Một nhát chém ngọt, dứt khoát như chém đôi trái cây — vết cắt mảnh nhưng "
            "sắc, rỉ máu ngay sau khi lưỡi kiếm đã thu về. (Skill 1/10 của Katana, cần "
            "Thông Thạo Lv.3.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.05,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "image_url": "https://i.pinimg.com/originals/07/c7/92/07c7921b7cc767c29b38bfbb85c3312f.gif",
    },
    {
        "key": "katana_02",
        "name": "🎌 Trường phái Katana: Song Thiểm",
        "description": "Hai nhịp chém liên tiếp nhanh tới mức mắt thường khó tách rời. (Skill 2/10 của Katana, cần Thông Thạo Lv.6.)",
        "weapon_class": "katana",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.07,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1550207156312350740/tumblr_ca6042e3716e04f7c34dc623cfa5d7b2_c0efee67_540.gif?ex=6aad7e6b&is=6aac2ceb&hm=adc424fd01d17074bbe90142ebd36456e99cb26542f255abd49cf59104753853&",
    },
    {
        "key": "katana_03",
        "name": "🎌 Trường phái Katana: Xuyên Tâm",
        "description": "Nhát chém xuyên thẳng qua thế thủ, không cho đối phương kịp gồng chặn. (Skill 3/10 của Katana, cần Thông Thạo Lv.9.)",
        "weapon_class": "katana",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.09,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "https://i.pinimg.com/originals/b9/37/e5/b937e5a034a4e005bd665746a7d1d4f9.gif",
    },
    {
        "key": "katana_04",
        "name": "🎌 Trường phái Katana: Viễn Trảm",
        "description": (
            "Lướt tới với tốc độ như gió cuốn, khoảng cách không còn là vấn đề — một "
            "vết chém tức thời rạch qua từ xa, rồi rỉ máu dần sau đó. (Skill 4/10 của "
            "Katana, cần Thông Thạo Lv.12, tầm XA.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.12,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "range": "ranged",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1550370770914381845/sword-sword-slash.gif?ex=6aae16cc&is=6aacc54c&hm=b2ba61c9a91ef28506ef64566f8a64a7f35030a168a68daf951d3ff2c376ca8b&",
    },
    {
        "key": "katana_05",
        "name": "🎌 Trường phái Katana: Đoạn Mạch",
        "description": "Một đòn dồn toàn lực, vết chém sâu và rỉ máu kéo dài hơn hẳn các chiêu trước. (Skill 5/10 của Katana, cần Thông Thạo Lv.15.)",
        "weapon_class": "katana",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.15,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 3}],
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1550910498189344768/GuQ8XU9L995oMVS8.gif?ex=6ab00d75&is=6aaebbf5&hm=0ebb3d85aa2b47de955321ffe231d87c032c2cd70085ef25572bb13ad5e317c4&",
    },
    {
        "key": "katana_06",
        "name": "🎌 Trường phái Katana: Huyễn Trảm",
        "description": (
            "Đòn đánh hiểm hóc, ra tay từ một góc không ai lường trước được — né được "
            "cũng vô ích. (Skill 6/10 của Katana, cần Thông Thạo Lv.18, tầm XA.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.19,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "range": "ranged",
        "image_url": "https://i.pinimg.com/originals/bd/ba/5d/bdba5dbb849c8553c686e3beab50d5bd.gif",
    },
    {
        "key": "katana_07",
        "name": "🎌 Trường phái Katana: Tam Liên Tàn",
        "description": (
            "Bất chấp thương tích, dồn liên tiếp 3 nhịp chém, mỗi vết cắt lại rỉ máu "
            "thêm — càng đánh lâu, đối phương càng mất máu nhanh. (Skill 7/10 của "
            "Katana, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.23,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "dot", "ticks": 3}],
        "image_url": "https://64.media.tumblr.com/71ca77c45aa4e5132a9eddc67e50c4f8/0d169a2fcb1665d5-89/s540x810/51b2deeb377ff84e2effb083850940a4deb21982.gif",
    },
    {
        "key": "katana_08",
        "name": "🎌 Trường phái Katana: Tất Nhiên Sát",
        "description": (
            "Chiêu thức cao cấp, lao tới từ khoảng cách xa và xuyên thẳng qua mọi thế "
            "thủ. (Skill 8/10 của Katana, cần Thông Thạo Lv.24, tầm XA.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.28,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "range": "ranged",
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1550863866844680192/tenor.gif?ex=6aafe207&is=6aae9087&hm=b51c9de60452b25baab0421291f7aafb15c5555f7c59ebd25c6a412d46dd988b&",
    },
    {
        "key": "katana_09",
        "name": "🎌 Trường phái Katana: Không Gian Trảm - Tàn",
        "description": (
            "Đỉnh cao thuần thục — 8 nhịp chém dồn dập, gần như không đối thủ nào né "
            "trọn vẹn. (Skill 9/10 của Katana, cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.34,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 8}, {"type": "ignore_evade"}],
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1551194743336345701/Blade_of_the_House_of_Spiders_Ryoshu_Skill_3-2e.gif?ex=6ab1162e&is=6aafc4ae&hm=9a7a5620c565b2381d474c7e30f3e16e2448b6e2a118082e6c019df5fd224821&",
    },
    {
        "key": "katana_10",
        "name": "🎌 Trường phái Katana: Nhục Trảm Cốt Đoạn",
        "description": (
            "Chiêu thức tối thượng của trường phái — lao tới tức thời BẤT CHẤP KHOẢNG "
            "CÁCH, 2 nhát chém xuyên thế thủ, để lại vết thương rỉ máu dữ dội kéo dài "
            "sau trận. Khi cầm Starforged Katana, cả 2 nhát biến thành SÁT THƯƠNG CHUẨN — "
            "ULTIMATE Katana duy nhất làm được. (Skill 10/10 của Katana, cần Thông Thạo "
            "Lv.30, không giới hạn tầm.)"
        ),
        "weapon_class": "katana",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.4,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "dot", "ticks": 4},
            {"type": "pierce_block"},
        ],
        "range": "ranged",
        # 🌌 ULTIMATE — bỏ qua HOÀN TOÀN kiểm tra khoảng cách (PvP lẫn Tháp Zenith).
        # Giữ "range": "ranged" để mọi nơi khác đọc field này (hiển thị nhãn tầm...) không vỡ;
        # chỉ core/personal_skills.py::skill_ignores_range() đọc cờ này để bỏ qua cửa tầm.
        "ignore_range": True,
        # 💥 SÁT THƯƠNG CHUẨN — chỉ thành thật khi ĐANG CẦM Starforged Katana (xem
        # skill_deals_true_damage() bên dưới). Skill Song Vũ Khí katana_dual_10 KHÔNG thừa
        # kế cờ này (_build_dual_skills() không sao chép field lạ).
        "true_damage": True,
        "image_url": "https://cdn.discordapp.com/attachments/1517544848918450191/1551264248997347408/tenor.gif?ex=6ab156ea&is=6ab0056a&hm=448f94690c3127270ae3ac5e25b286508e3627226866f400b02c2eabbf9ca5b5&",
    },
]

WEAPON_SKILLS["rapier"] = [
    {
        "key": "rapier_01",
        "name": "🤺 Kiếm Mảnh - Khởi Chiêu",
        "description": "Chiêu thức nhập môn — một mũi đâm nhanh, gọn, đúng chuẩn kiếm thuật. (Skill 1/10 của Kiếm Mảnh, cần Thông Thạo Lv.3.)",
        "weapon_class": "rapier",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.035,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "rapier_02",
        "name": "🤺 Kiếm Mảnh - Liên Hoàn",
        "description": "3 mũi đâm liên tiếp nhanh tới mức mắt thường khó dõi theo hết. (Skill 2/10 của Kiếm Mảnh, cần Thông Thạo Lv.6.)",
        "weapon_class": "rapier",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.049,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}],
        "image_url": "",
    },
    {
        "key": "rapier_03",
        "name": "🤺 Kiếm Mảnh - Phá Thế",
        "description": "Mũi kiếm mảnh luồn lách qua đúng khe hở của thế phòng thủ, xuyên thẳng vào trong. (Skill 3/10 của Kiếm Mảnh, cần Thông Thạo Lv.9.)",
        "weapon_class": "rapier",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.063,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "rapier_04",
        "name": "🤺 Kiếm Mảnh - Cuồng Phong",
        "description": (
            "Mũi đâm nhanh tới mức đối phương chưa kịp đọc hướng ra tay đã trúng đòn "
            "— né tránh gần như vô nghĩa. (Skill 4/10 của Kiếm Mảnh, cần Thông Thạo "
            "Lv.12.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.084,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "rapier_05",
        "name": "🤺 Kiếm Mảnh - Trảm Phách",
        "description": (
            "2 mũi lao thẳng (fleche) nhắm đúng điểm chí mạng — càng hiệu quả hơn "
            "khi đối phương đã yếu máu. (Skill 5/10 của Kiếm Mảnh, cần Thông Thạo "
            "Lv.15.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.105,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "rapier_06",
        "name": "🤺 Kiếm Mảnh - Ám Ảnh",
        "description": (
            "Một cú vẩy nhẹ mũi kiếm ngang mắt (feint kinh điển của kiếm thuật) "
            "khiến đối phương loá mắt, ra đòn kế tiếp trong mù mờ. (Skill 6/10 của "
            "Kiếm Mảnh, cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.133,
        "target_mode": "single",
        "special_effects": [{"type": "blind_debuff", "value": 0.25}],
        "image_url": "",
    },
    {
        "key": "rapier_07",
        "name": "🤺 Kiếm Mảnh - Huyết Chiến",
        "description": (
            "Bất chấp thương tích, tung ra loạt 4 mũi đâm dồn dập không ngừng nghỉ. "
            "(Skill 7/10 của Kiếm Mảnh, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.161,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 4}],
        "image_url": "",
    },
    {
        "key": "rapier_08",
        "name": "🤺 Kiếm Mảnh - Diệt Thế",
        "description": (
            "Chiêu thức cao cấp — mũi đâm nhanh không thể né, dứt điểm gọn gàng kẻ "
            "địch đã cạn sức. (Skill 8/10 của Kiếm Mảnh, cần Thông Thạo Lv.24.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.196,
        "target_mode": "single",
        "special_effects": [
            {"type": "ignore_evade"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "rapier_09",
        "name": "🤺 Kiếm Mảnh - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — 5 mũi đâm liên hoàn nhanh tới mức né tránh trở "
            "nên hoàn toàn vô nghĩa. (Skill 9/10 của Kiếm Mảnh, cần Thông Thạo "
            "Lv.27.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.238,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 5}, {"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "rapier_10",
        "name": "🤺 Kiếm Mảnh - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 3 mũi đâm nhanh không thể né, "
            "mũi cuối cùng nhắm thẳng điểm chí mạng để kết liễu. (Skill 10/10 của "
            "Kiếm Mảnh, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "rapier",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.28,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 3},
            {"type": "ignore_evade"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["spear"] = [
    {
        "key": "spear_01",
        "name": "🔱 Thương - Khởi Thích",
        "description": "Mũi thương đâm thẳng nhập môn — nét đâm dứt khoát hơn hẳn Đánh Thường. (Skill 1/10 của Thương, cần Thông Thạo Lv.3.)",
        "weapon_class": "spear",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.038,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "spear_02",
        "name": "🔱 Thương - Liên Hoàn Thích",
        "description": "Tận dụng tầm với dài, đâm liên tiếp 2 nhịp trước khi đối phương kịp áp sát. (Skill 2/10 của Thương, cần Thông Thạo Lv.6.)",
        "weapon_class": "spear",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.053,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "spear_03",
        "name": "🔱 Thương - Phá Thế",
        "description": "Mũi giáo xoáy thẳng vào sơ hở, xuyên qua thế phòng thủ đang gài. (Skill 3/10 của Thương, cần Thông Thạo Lv.9.)",
        "weapon_class": "spear",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.068,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "spear_04",
        "name": "🔱 Thương - Chấn Kích",
        "description": (
            "Dồn toàn lực vào 1 cú đâm thẳng, cán thương chấn động khiến đối phương "
            "mất đà, choáng váng mất luôn lượt hành động kế tiếp. (Skill 4/10 của "
            "Thương, cần Thông Thạo Lv.12.)"
        ),
        "weapon_class": "spear",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.09,
        "target_mode": "single",
        "special_effects": [{"type": "stun_action", "turns": 1}],
        "image_url": "",
    },
    {
        "key": "spear_05",
        "name": "🔱 Thương - Xuyên Tâm",
        "description": "Nhắm thẳng huyệt đạo, càng hiệu quả hơn khi đối phương đã kiệt sức — gần như là đòn kết liễu. (Skill 5/10 của Thương, cần Thông Thạo Lv.15.)",
        "weapon_class": "spear",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.112,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "spear_06",
        "name": "🔱 Thương - Ảo Ảnh Thích",
        "description": (
            "Mũi thương giả thật lẫn lộn trong tầm với, hướng ra đòn khó lường tới "
            "mức né tránh trở nên vô nghĩa. (Skill 6/10 của Thương, cần Thông Thạo "
            "Lv.18.)"
        ),
        "weapon_class": "spear",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.143,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "spear_07",
        "name": "🔱 Thương - Cuồng Loan Thương",
        "description": (
            "Múa thương thành 1 vòng xoáy, 3 nhịp đâm dồn dập xuyên thẳng qua mọi "
            "thế phòng thủ. (Skill 7/10 của Thương, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "spear",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.173,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 3},
            {"type": "pierce_block"},
        ],
        "image_url": "",
    },
    {
        "key": "spear_08",
        "name": "🔱 Thương - Diệt Thế",
        "description": (
            "Cú đâm chấn động dồn toàn lực, choáng váng đối phương ngay trước khi "
            "kết liễu — đặc biệt tàn khốc với kẻ địch đã yếu máu. (Skill 8/10 của "
            "Thương, cần Thông Thạo Lv.24.)"
        ),
        "weapon_class": "spear",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.21,
        "target_mode": "single",
        "special_effects": [
            {"type": "stun_action", "turns": 1},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "spear_09",
        "name": "🔱 Thương - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — 4 nhịp đâm liên hoàn tận dụng trọn vẹn tầm với, "
            "ra đòn dứt khoát tới mức né tránh trở nên vô nghĩa. (Skill 9/10 của "
            "Thương, cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "spear",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.255,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 4},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "spear_10",
        "name": "🔱 Thương - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 2 nhịp đâm xuyên thẳng thế "
            "thủ, cú cuối chấn động khiến đối phương mất luôn lượt kế tiếp. (Skill "
            "10/10 của Thương, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "spear",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.3,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "pierce_block"},
            {"type": "stun_action", "turns": 1},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["scythe"] = [
    {
        "key": "scythe_01",
        "name": "⚰️ Trường phái Lưỡi Hái: Nguyệt Luân",
        "description": "Chiêu thức nhập môn — một vòng lưỡi hái quét gọn, nặng hơn hẳn Đánh Thường. (Skill 1/10 của Lưỡi Hái, cần Thông Thạo Lv.3.)",
        "weapon_class": "scythe",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.045,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "https://i.makeagif.com/media/6-14-2015/HKKdTU.gif",
    },
    {
        "key": "scythe_02",
        "name": "⚰️ Trường phái Lưỡi Hái: Song Luân",
        "description": "2 vòng quét liên tiếp, cán dài xoay chuyển linh hoạt hơn vẻ ngoài cồng kềnh của nó. (Skill 2/10 của Lưỡi Hái, cần Thông Thạo Lv.6.)",
        "weapon_class": "scythe",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.063,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "https://i.pinimg.com/originals/9c/0b/a5/9c0ba5534925a4cb94d613e76319eebd.gif",
    },
    {
        "key": "scythe_03",
        "name": "⚰️ Trường phái Lưỡi Hái: Đoạt Liềm",
        "description": "Mũi lưỡi cong móc thẳng qua khe hở của thế phòng thủ, kéo sập mọi thứ chắn trước mặt. (Skill 3/10 của Lưỡi Hái, cần Thông Thạo Lv.9.)",
        "weapon_class": "scythe",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.081,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "https://i.pinimg.com/originals/af/82/87/af828718ff1e2ed3d1c24973e7029291.gif",
    },
    {
        "key": "scythe_04",
        "name": "⚰️ Trường phái Lưỡi Hái: Cầu Liềm",
        "description": (
            "Cán lưỡi hái móc vòng qua chân đối phương, quật ngã và giữ chặt tại "
            "chỗ — không còn đường lui. (Skill 4/10 của Lưỡi Hái, cần Thông Thạo "
            "Lv.12.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.108,
        "target_mode": "single",
        "special_effects": [{"type": "prison_lock", "turns": 1}],
        "image_url": "https://i.pinimg.com/originals/b0/14/e8/b014e8a6a1d5aafcd7a02f0b6ff7a781.gif",
    },
    {
        "key": "scythe_05",
        "name": "⚰️ Trường phái Lưỡi Hái: Đoạt Mệnh Liềm",
        "description": (
            "Đúng hình ảnh Tử Thần gặt hái — một nhát lưỡi hái dồn toàn lực, đặc "
            "biệt tàn khốc với sinh mạng đã sắp lụi tàn. (Skill 5/10 của Lưỡi Hái, "
            "cần Thông Thạo Lv.15.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.135,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.35, "bonus": 0.65}],
        "image_url": "https://i.pinimg.com/originals/94/87/31/948731f7460fbef218e5e765e129efd5.gif",
    },
    {
        "key": "scythe_06",
        "name": "⚰️ Trường phái Lưỡi Hái: Hoàn Liềm",
        "description": (
            "Vòng quét rộng theo cung tròn hoàn chỉnh — không hướng né nào thoát "
            "khỏi tầm lưỡi. (Skill 6/10 của Lưỡi Hái, cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.171,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "https://i.pinimg.com/originals/f5/77/ba/f577ba19bfe0b743341f4b14fd94ceb8.gif",
    },
    {
        "key": "scythe_07",
        "name": "⚰️ Trường phái Lưỡi Hái: Huyết Chiến",
        "description": (
            "Bất chấp thương tích, vung 2 nhát lưỡi hái nặng nề xuyên thẳng qua mọi "
            "thế phòng thủ. (Skill 7/10 của Lưỡi Hái, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.207,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "pierce_block"}],
        "image_url": "https://i.makeagif.com/media/10-11-2015/Ovb8-M.gif",
    },
    {
        "key": "scythe_08",
        "name": "⚰️ Trường phái Lưỡi Hái: Tứ Liềm Đồng Tử",
        "description": (
            "Chiêu thức cao cấp — cán lưỡi giữ chặt đối phương không cho chạy "
            "thoát, rồi gặt trọn sinh mạng đã cạn sức. (Skill 8/10 của Lưỡi Hái, "
            "cần Thông Thạo Lv.24.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.252,
        "target_mode": "single",
        "special_effects": [
            {"type": "prison_lock", "turns": 1},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "https://i.makeagif.com/media/5-30-2015/iAWSc5.gif",
    },
    {
        "key": "scythe_09",
        "name": "⚰️ Trường phái Lưỡi Hái: Luân Chuyển",
        "description": (
            "Đỉnh cao thuần thục — 2 vòng quét rộng dồn dập, không chỗ né cũng "
            "không thế thủ nào chịu nổi. (Skill 9/10 của Lưỡi Hái, cần Thông Thạo "
            "Lv.27.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.306,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 4},
            {"type": "ignore_evade"},
            {"type": "pierce_block"},
        ],
        "image_url": "https://media1.tenor.com/m/lAumLe0FQkoAAAAd/shinoa-fight.gif",
    },
    {
        "key": "scythe_10",
        "name": "⚰️ Trường phái Lưỡi Hái: Tử Thần Sát Liềm",
        "description": (
            "Chiêu thức tối thượng của trường phái — cán lưỡi giữ chặt đối phương "
            "tại chỗ, rồi 2 nhát chém cuối cùng gặt trọn sinh mạng, không khoan "
            "nhượng. (Skill 10/10 của Lưỡi Hái, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "scythe",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.36,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 5},
            {"type": "prison_lock", "turns": 1},
            {"type": "execute_low_hp", "threshold": 0.35, "bonus": 0.6},
        ],
        "image_url": "https://i.redd.it/5pnw68l1fdz81.gif",
    },
]

WEAPON_SKILLS["hammer"] = [
    {
        "key": "hammer_01",
        "name": "🔨 Búa Chiến - Khởi Kích",
        "description": "Vung búa nhập môn — đòn giáng nặng nề hơn hẳn Đánh Thường dù chưa cần kỹ thuật gì. (Skill 1/10 của Búa Chiến, cần Thông Thạo Lv.3.)",
        "weapon_class": "hammer",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.048,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "hammer_02",
        "name": "🔨 Búa Chiến - Trọng Kích",
        "description": "Đầu búa nặng giáng thẳng xuống, xuyên qua thế phòng thủ như không có gì cản — giáp dày mấy cũng phải oằn mình. (Skill 2/10 của Búa Chiến, cần Thông Thạo Lv.6.)",
        "weapon_class": "hammer",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.067,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "hammer_03",
        "name": "🔨 Búa Chiến - Chấn Địa",
        "description": (
            "Giáng búa xuống đất tạo chấn động lan rộng, đối phương mất thăng bằng "
            "và mất luôn lượt hành động kế tiếp. (Skill 3/10 của Búa Chiến, cần "
            "Thông Thạo Lv.9.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.085,
        "target_mode": "single",
        "special_effects": [{"type": "stun_action", "turns": 1}],
        "image_url": "",
    },
    {
        "key": "hammer_04",
        "name": "🔨 Búa Chiến - Toái Giáp",
        "description": (
            "Cú giáng trời giáng xuống xuyên thẳng thế thủ, lực chấn động khiến đối "
            "phương choáng váng ngay tại chỗ. (Skill 4/10 của Búa Chiến, cần Thông "
            "Thạo Lv.12.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.114,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "stun_action", "turns": 1},
        ],
        "image_url": "",
    },
    {
        "key": "hammer_05",
        "name": "🔨 Búa Chiến - Tuyệt Diệt",
        "description": "Dồn toàn thân lực vào 1 cú giáng, càng hiệu quả hơn khi đối phương đã kiệt sức — gần như là đòn kết liễu. (Skill 5/10 của Búa Chiến, cần Thông Thạo Lv.15.)",
        "weapon_class": "hammer",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.142,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "hammer_06",
        "name": "🔨 Búa Chiến - Cuồng Chuỳ",
        "description": (
            "Vung búa thành 1 vòng cung rộng, tốc độ và khối lượng khiến việc né "
            "tránh gần như vô nghĩa. (Skill 6/10 của Búa Chiến, cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.18,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "hammer_07",
        "name": "🔨 Búa Chiến - Huyết Chiến",
        "description": (
            "Bất chấp thương tích, giáng thẳng chấn động rồi dồn nốt phần lực còn "
            "lại vào đòn kết liễu. (Skill 7/10 của Búa Chiến, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.218,
        "target_mode": "single",
        "special_effects": [
            {"type": "stun_action", "turns": 1},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "hammer_08",
        "name": "🔨 Búa Chiến - Diệt Thế",
        "description": (
            "Cú giáng xuyên thẳng thế thủ, quá nhanh và quá nặng để né kịp — sát "
            "thương vượt xa các chiêu trước. (Skill 8/10 của Búa Chiến, cần Thông "
            "Thạo Lv.24.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.266,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "hammer_09",
        "name": "🔨 Búa Chiến - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — cú giáng chấn động xuyên thủng mọi thế thủ, né "
            "kiểu gì cũng vô nghĩa trước sức nặng này. (Skill 9/10 của Búa Chiến, "
            "cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.323,
        "target_mode": "single",
        "special_effects": [
            {"type": "stun_action", "turns": 1},
            {"type": "pierce_block"},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "hammer_10",
        "name": "🔨 Búa Chiến - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 1 cú giáng dồn toàn bộ Thông "
            "Thạo, chấn động khiến đối phương mất lượt, không cách nào né hay đỡ "
            "kịp, và tàn khốc gấp bội nếu họ đã yếu máu. (Skill 10/10 của Búa Chiến, "
            "cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "hammer",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.38,
        "target_mode": "single",
        "special_effects": [
            {"type": "stun_action", "turns": 1},
            {"type": "ignore_evade"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["axe"] = [
    {
        "key": "axe_01",
        "name": "🪓 Rìu Chiến - Khởi Phá",
        "description": "Chiêu thức nhập môn — 1 nhát chém dứt khoát, làm nóng cánh tay cầm rìu. (Skill 1/10 của Rìu Chiến, cần Thông Thạo Lv.3.)",
        "weapon_class": "axe",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.045,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "axe_02",
        "name": "🪓 Rìu Chiến - Song Phá",
        "description": "Vung rìu 2 nhịp liên tiếp, mỗi nhát đều mang trọn sức nặng lưỡi thép. (Skill 2/10 của Rìu Chiến, cần Thông Thạo Lv.6.)",
        "weapon_class": "axe",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.063,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "axe_03",
        "name": "🪓 Rìu Chiến - Phá Giáp",
        "description": "Bổ thẳng bằng toàn bộ trọng lượng lưỡi rìu, xuyên qua khiên/giáp như chẻ củi. (Skill 3/10 của Rìu Chiến, cần Thông Thạo Lv.9.)",
        "weapon_class": "axe",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.081,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "axe_04",
        "name": "🪓 Rìu Chiến - Huyết Phá",
        "description": "Nhát chém sâu và rộng hơn hẳn kiếm, để lại vết thương hở khiến máu chảy không ngừng. (Skill 4/10 của Rìu Chiến, cần Thông Thạo Lv.12.)",
        "weapon_class": "axe",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.108,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "image_url": "",
    },
    {
        "key": "axe_05",
        "name": "🪓 Rìu Chiến - Trảm Phách",
        "description": "Một nhát bổ dồn toàn lực nhắm đúng điểm chí mạng — càng hiệu quả hơn khi đối phương đã yếu máu. (Skill 5/10 của Rìu Chiến, cần Thông Thạo Lv.15.)",
        "weapon_class": "axe",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.135,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "axe_06",
        "name": "🪓 Rìu Chiến - Cuồng Phong Phá",
        "description": "Vung rìu theo vòng cung rộng, lực quán tính lớn tới mức né tránh gần như vô nghĩa. (Skill 6/10 của Rìu Chiến, cần Thông Thạo Lv.18.)",
        "weapon_class": "axe",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.171,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "axe_07",
        "name": "🪓 Rìu Chiến - Song Trảm",
        "description": "2 nhát bổ liên hoàn, mỗi vết chém đều toác rộng và rỉ máu kéo dài. (Skill 7/10 của Rìu Chiến, cần Thông Thạo Lv.21.)",
        "weapon_class": "axe",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.207,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}, {"type": "dot", "ticks": 3}],
        "image_url": "",
    },
    {
        "key": "axe_08",
        "name": "🪓 Rìu Chiến - Diệt Thế",
        "description": "Nhát bổ dồn toàn lực xuyên thẳng qua thế phòng thủ — càng mạnh hơn khi đối phương đã yếu máu. (Skill 8/10 của Rìu Chiến, cần Thông Thạo Lv.24.)",
        "weapon_class": "axe",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.252,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}, {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "axe_09",
        "name": "🪓 Rìu Chiến - Vô Song",
        "description": "3 nhát bổ liên hoàn, lực quán tính cực lớn khiến né tránh trở nên vô nghĩa. (Skill 9/10 của Rìu Chiến, cần Thông Thạo Lv.27.)",
        "weapon_class": "axe",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.306,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "axe_10",
        "name": "🪓 Rìu Chiến - Tối Thượng",
        "description": "Chiêu thức tối thượng của trường phái — nhát bổ xuyên giáp để lại vết thương sâu hoắm, không cách nào né tránh. (Skill 10/10 của Rìu Chiến, cần Thông Thạo Lv.30.)",
        "weapon_class": "axe",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.36,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 4}, {"type": "pierce_block"}, {"type": "ignore_evade"}],
        "image_url": "",
    },
]

WEAPON_SKILLS["dagger"] = [
    {
        "key": "dagger_01",
        "name": "🔪 Đoản Kiếm - Khởi Chiêu",
        "description": "Chiêu thức nhập môn — một nhát đâm ngắn, gọn, nhẹ nhưng đủ nhanh để bất ngờ. (Skill 1/10 của Đoản Kiếm, cần Thông Thạo Lv.3.)",
        "weapon_class": "dagger",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.025,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "dagger_02",
        "name": "🔪 Đoản Kiếm - Liên Hoàn",
        "description": "3 nhát đâm ngắn liên tiếp, mỗi nhát nhẹ nhưng dồn lại đủ đau. (Skill 2/10 của Đoản Kiếm, cần Thông Thạo Lv.6.)",
        "weapon_class": "dagger",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.035,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}],
        "image_url": "",
    },
    {
        "key": "dagger_03",
        "name": "🔪 Đoản Kiếm - Phá Thế",
        "description": "Lưỡi ngắn dễ luồn lách hơn hẳn kiếm dài — tìm đúng khe hở, xuyên thẳng qua thế thủ. (Skill 3/10 của Đoản Kiếm, cần Thông Thạo Lv.9.)",
        "weapon_class": "dagger",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.045,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "dagger_04",
        "name": "🔪 Đoản Kiếm - Cuồng Phong",
        "description": (
            "Một nhát cắt nhanh, lưỡi tẩm độc để lại vết thương âm ỉ rỉ máu và nhiễm "
            "độc sau đó. (Skill 4/10 của Đoản Kiếm, cần Thông Thạo Lv.12.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.06,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "image_url": "",
    },
    {
        "key": "dagger_05",
        "name": "🔪 Đoản Kiếm - Trảm Phách",
        "description": (
            "2 nhát đâm liên tiếp nhắm thẳng điểm chí mạng — càng hiệu quả hơn khi "
            "đối phương đã yếu máu. (Skill 5/10 của Đoản Kiếm, cần Thông Thạo Lv.15.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.075,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "execute_low_hp", "threshold": 0.35, "bonus": 0.6},
        ],
        "image_url": "",
    },
    {
        "key": "dagger_06",
        "name": "🔪 Đoản Kiếm - Ám Ảnh",
        "description": (
            "Vết cắt mảnh nhưng độc ngấm sâu, rỉ dần suốt nhiều nhịp sau đó — âm "
            "thầm và khó dứt. (Skill 6/10 của Đoản Kiếm, cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.095,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 3}],
        "image_url": "",
    },
    {
        "key": "dagger_07",
        "name": "🔪 Đoản Kiếm - Huyết Chiến",
        "description": (
            "Bất chấp thương tích, tung ra loạt 5 nhát đâm điên cuồng không ngừng "
            "nghỉ. (Skill 7/10 của Đoản Kiếm, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.115,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 5}],
        "image_url": "",
    },
    {
        "key": "dagger_08",
        "name": "🔪 Đoản Kiếm - Diệt Thế",
        "description": (
            "Chiêu thức cao cấp — lưỡi tẩm độc mạnh, nhiễm độc nặng rồi dứt điểm "
            "gọn gàng kẻ địch đã yếu máu. (Skill 8/10 của Đoản Kiếm, cần Thông Thạo "
            "Lv.24.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.14,
        "target_mode": "single",
        "special_effects": [
            {"type": "dot", "ticks": 2},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "dagger_09",
        "name": "🔪 Đoản Kiếm - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — 6 nhát đâm liên hoàn, nhanh nhất trong mọi trường "
            "phái, né tránh trở nên hoàn toàn vô nghĩa. (Skill 9/10 của Đoản Kiếm, "
            "cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.17,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 6}, {"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "dagger_10",
        "name": "🔪 Đoản Kiếm - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 3 nhát đâm tẩm độc dồn dập, "
            "khép lại bằng đòn kết liễu không khoan nhượng. (Skill 10/10 của Đoản "
            "Kiếm, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "dagger",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.2,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 3},
            {"type": "dot", "ticks": 4},
            {"type": "execute_low_hp", "threshold": 0.4, "bonus": 0.7},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["fan"] = [
    {
        "key": "fan_01",
        "name": "🪭 Quạt Chiến - Khởi Vũ",
        "description": "Xoè quạt múa nhập môn — nét vung nhẹ nhưng dứt khoát hơn hẳn Đánh Thường. (Skill 1/10 của Quạt Chiến, cần Thông Thạo Lv.3.)",
        "weapon_class": "fan",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.04,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "fan_02",
        "name": "🪭 Quạt Chiến - Liên Vũ",
        "description": "Xoè khép liên hồi, từng nhịp quạt phất tới tấp không cho đối phương kịp định thần. (Skill 2/10 của Quạt Chiến, cần Thông Thạo Lv.6.)",
        "weapon_class": "fan",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.056,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "fan_03",
        "name": "🪭 Quạt Chiến - Phá Thế",
        "description": "Mép quạt xẻ thẳng vào sơ hở, luồn qua thế phòng thủ đang gài như không có gì cản. (Skill 3/10 của Quạt Chiến, cần Thông Thạo Lv.9.)",
        "weapon_class": "fan",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.072,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "fan_04",
        "name": "🪭 Quạt Chiến - Loá Nhãn",
        "description": (
            "Xoè quạt hắt ánh sáng thẳng vào mắt đối phương giữa lúc giao đấu — thị "
            "tuyến bị chói loá, đòn kế tiếp của họ mất hẳn độ chuẩn xác. (Skill 4/10 "
            "của Quạt Chiến, cần Thông Thạo Lv.12.)"
        ),
        "weapon_class": "fan",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.096,
        "target_mode": "single",
        "special_effects": [{"type": "blind_debuff", "value": 0.2}],
        "image_url": "",
    },
    {
        "key": "fan_05",
        "name": "🪭 Quạt Chiến - Trảm Phách",
        "description": "Gập quạt dồn hết lực vào 1 điểm duy nhất, uy lực áp đảo. (Skill 5/10 của Quạt Chiến, cần Thông Thạo Lv.15.)",
        "weapon_class": "fan",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.12,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "fan_06",
        "name": "🪭 Quạt Chiến - Ảo Bộ",
        "description": (
            "Bước chân lướt theo hình quạt xoè, hướng ra đòn thật giả lẫn lộn — né "
            "kiểu gì cũng vô nghĩa trước bước chân này. (Skill 6/10 của Quạt Chiến, "
            "cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "fan",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.152,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "fan_07",
        "name": "🪭 Quạt Chiến - Huyết Vũ",
        "description": (
            "Múa quạt xoay tròn, 2 nhịp xẻ khép liên tiếp kèm ánh loé làm mờ mắt "
            "đối phương giữa chừng. (Skill 7/10 của Quạt Chiến, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "fan",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.184,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "blind_debuff", "value": 0.25},
        ],
        "image_url": "",
    },
    {
        "key": "fan_08",
        "name": "🪭 Quạt Chiến - Diệt Thế",
        "description": (
            "Mép quạt xuyên thẳng thế thủ, uy lực vượt xa các chiêu trước — đặc biệt "
            "tàn khốc với kẻ địch đã yếu máu. (Skill 8/10 của Quạt Chiến, cần Thông "
            "Thạo Lv.24.)"
        ),
        "weapon_class": "fan",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.224,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "fan_09",
        "name": "🪭 Quạt Chiến - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — 4 nhịp múa quạt xoay vòng khép mở liên hồi, "
            "hướng ra đòn ảo diệu tới mức né tránh trở nên vô nghĩa. (Skill 9/10 của "
            "Quạt Chiến, cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "fan",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.272,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 4},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "fan_10",
        "name": "🪭 Quạt Chiến - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — múa quạt xoay 2 nhịp, ánh loé "
            "làm mù mắt đối phương ngay giữa đòn, bước chân ảo diệu khiến mọi phản "
            "ứng đều chậm hơn 1 nhịp. (Skill 10/10 của Quạt Chiến, cần Thông Thạo "
            "Lv.30.)"
        ),
        "weapon_class": "fan",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.32,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "blind_debuff", "value": 0.3},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["disc"] = [
    {
        "key": "disc_01",
        "name": "💿 Phi Luân - Khởi Phóng",
        "description": "Phóng đĩa nhập môn — đường bay dứt khoát hơn hẳn Đánh Thường dù chưa cần kỹ thuật gì. (Skill 1/10 của Phi Luân, cần Thông Thạo Lv.3.)",
        "weapon_class": "disc",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.035,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "disc_02",
        "name": "💿 Phi Luân - Song Luân",
        "description": "Đĩa bay xẻ qua mục tiêu rồi vòng lại đúng quỹ đạo, chém trúng thêm lần nữa trên đường quay về. (Skill 2/10 của Phi Luân, cần Thông Thạo Lv.6.)",
        "weapon_class": "disc",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.049,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "disc_03",
        "name": "💿 Phi Luân - Phá Thế",
        "description": "Đĩa xoay tốc độ cao xuyên thẳng vào sơ hở, luồn qua thế phòng thủ đang gài. (Skill 3/10 của Phi Luân, cần Thông Thạo Lv.9.)",
        "weapon_class": "disc",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.063,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "disc_04",
        "name": "💿 Phi Luân - Huyết Luân",
        "description": (
            "Mép đĩa mài sắc lẹm rạch qua da thịt, vết cắt mỏng nhưng rỉ máu dai "
            "dẳng sau đó. (Skill 4/10 của Phi Luân, cần Thông Thạo Lv.12.)"
        ),
        "weapon_class": "disc",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.084,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "image_url": "",
    },
    {
        "key": "disc_05",
        "name": "💿 Phi Luân - Trảm Phách",
        "description": "Phóng hết lực vào 1 đường bay duy nhất, càng hiệu quả hơn khi đối phương đã kiệt sức — gần như là đòn kết liễu. (Skill 5/10 của Phi Luân, cần Thông Thạo Lv.15.)",
        "weapon_class": "disc",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.105,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "disc_06",
        "name": "💿 Phi Luân - Ảo Luân",
        "description": (
            "Đĩa bay theo quỹ đạo cong lắt léo, đổi hướng ngay trước khi chạm đích "
            "— né kiểu gì cũng vô nghĩa. (Skill 6/10 của Phi Luân, cần Thông Thạo "
            "Lv.18.)"
        ),
        "weapon_class": "disc",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.133,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "disc_07",
        "name": "💿 Phi Luân - Huyết Chiến",
        "description": (
            "Đĩa xoay lao tới rồi vòng về, mỗi lượt qua đều để lại vết cắt rỉ máu "
            "nặng hơn. (Skill 7/10 của Phi Luân, cần Thông Thạo Lv.21.)"
        ),
        "weapon_class": "disc",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.161,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "dot", "ticks": 3},
        ],
        "image_url": "",
    },
    {
        "key": "disc_08",
        "name": "💿 Phi Luân - Diệt Thế",
        "description": (
            "Đĩa xoay xuyên thẳng thế thủ, mép sắc để lại vết thương rỉ máu dai "
            "dẳng — sát thương vượt xa các chiêu trước. (Skill 8/10 của Phi Luân, "
            "cần Thông Thạo Lv.24.)"
        ),
        "weapon_class": "disc",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.196,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "dot", "ticks": 3},
        ],
        "image_url": "",
    },
    {
        "key": "disc_09",
        "name": "💿 Phi Luân - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — đĩa xoay lao đi rồi vòng về gấp 2 lần liên tiếp, "
            "quỹ đạo ảo diệu tới mức né tránh trở nên vô nghĩa. (Skill 9/10 của Phi "
            "Luân, cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "disc",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.238,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 3},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "disc_10",
        "name": "💿 Phi Luân - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — đĩa xoay lao đi rồi vòng về, "
            "mép sắc rạch sâu để lại vết thương rỉ máu nặng, xuyên thẳng qua mọi "
            "thế thủ. (Skill 10/10 của Phi Luân, cần Thông Thạo Lv.30.)"
        ),
        "weapon_class": "disc",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.28,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "dot", "ticks": 4},
            {"type": "pierce_block"},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["pillar"] = [
    {
        "key": "pillar_01",
        "name": "🗿 Thiết Trụ - Khởi Trụ",
        "description": "Vung cột thép nhập môn — sức nặng thuần tuý đã đủ giáng đòn dứt khoát hơn hẳn Đánh Thường. (Skill 1/10 của Thiết Trụ, cần Thông Thạo Lv.3.)",
        "weapon_class": "pillar",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.05,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "pillar_02",
        "name": "🗿 Thiết Trụ - Trọng Trụ",
        "description": "Cột thép nặng nề húc thẳng xuyên qua thế phòng thủ — giáp hay khiên đều vô dụng trước khối lượng này. (Skill 2/10 của Thiết Trụ, cần Thông Thạo Lv.6.)",
        "weapon_class": "pillar",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.07,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "pillar_03",
        "name": "🗿 Thiết Trụ - Mù Bụi",
        "description": (
            "Cột thép giáng xuống nền đất, mảnh vụn và bụi đá bắn tung mù mịt — "
            "tầm nhìn đối phương giảm hẳn cho đòn kế tiếp. (Skill 3/10 của Thiết "
            "Trụ, cần Thông Thạo Lv.9.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.09,
        "target_mode": "single",
        "special_effects": [{"type": "blind_debuff", "value": 0.2}],
        "image_url": "",
    },
    {
        "key": "pillar_04",
        "name": "🗿 Thiết Trụ - Trấn Áp",
        "description": (
            "Húc thẳng xuyên thế thủ rồi giáng tiếp xuống nền, bụi đá mù mịt che "
            "khuất tầm nhìn đối phương. (Skill 4/10 của Thiết Trụ, cần Thông Thạo "
            "Lv.12.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.12,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "blind_debuff", "value": 0.2},
        ],
        "image_url": "",
    },
    {
        "key": "pillar_05",
        "name": "🗿 Thiết Trụ - Tuyệt Diệt",
        "description": "Dồn toàn bộ khối lượng vào 1 cú giáng, càng hiệu quả hơn khi đối phương đã kiệt sức — gần như là đòn kết liễu. (Skill 5/10 của Thiết Trụ, cần Thông Thạo Lv.15.)",
        "weapon_class": "pillar",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.15,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "pillar_06",
        "name": "🗿 Thiết Trụ - Bất Động",
        "description": (
            "Khối lượng quá lớn để tránh né, đường đi quá chậm để cần phải giấu — "
            "cứ thế mà giáng thẳng, không cách nào lách khỏi. (Skill 6/10 của Thiết "
            "Trụ, cần Thông Thạo Lv.18.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.19,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "pillar_07",
        "name": "🗿 Thiết Trụ - Huyết Chiến",
        "description": (
            "Bất chấp thương tích, giáng cột thép tạo màn bụi mù mịt rồi dồn nốt "
            "lực còn lại vào đòn kết liễu. (Skill 7/10 của Thiết Trụ, cần Thông "
            "Thạo Lv.21.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.23,
        "target_mode": "single",
        "special_effects": [
            {"type": "blind_debuff", "value": 0.25},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
    {
        "key": "pillar_08",
        "name": "🗿 Thiết Trụ - Diệt Thế",
        "description": (
            "Húc xuyên thẳng thế thủ, quá nặng và quá chậm để giả vờ né được — sát "
            "thương vượt xa các chiêu trước. (Skill 8/10 của Thiết Trụ, cần Thông "
            "Thạo Lv.24.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.28,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "pillar_09",
        "name": "🗿 Thiết Trụ - Vô Song",
        "description": (
            "Đỉnh cao thuần thục — cột thép xuyên thẳng mọi thế thủ, kéo theo màn "
            "bụi mù mịt, né kiểu gì cũng vô nghĩa trước khối lượng này. (Skill 9/10 "
            "của Thiết Trụ, cần Thông Thạo Lv.27.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.34,
        "target_mode": "single",
        "special_effects": [
            {"type": "blind_debuff", "value": 0.25},
            {"type": "pierce_block"},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
    {
        "key": "pillar_10",
        "name": "🗿 Thiết Trụ - Tối Thượng",
        "description": (
            "Chiêu thức tối thượng của trường phái — 1 cú húc dồn toàn bộ khối "
            "lượng, xuyên thẳng mọi thế thủ, không cách nào né kịp, và tàn khốc "
            "gấp bội nếu đối phương đã yếu máu. (Skill 10/10 của Thiết Trụ, cần "
            "Thông Thạo Lv.30.)"
        ),
        "weapon_class": "pillar",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.4,
        "target_mode": "single",
        "special_effects": [
            {"type": "pierce_block"},
            {"type": "ignore_evade"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["fist"] = [
    {
        "key": "fist_01",
        "name": "👊 Quyền Trảo - Khởi Quyền",
        "description": "Chiêu thức nhập môn — 1 cú đấm thẳng dứt khoát, làm nóng bài quyền. (Skill 1/10 của Quyền Trảo, cần Thông Thạo Lv.3.)",
        "weapon_class": "fist",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.04,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "fist_02",
        "name": "👊 Quyền Trảo - Song Quyền",
        "description": "2 cú đấm liên hoàn trái-phải, tốc độ ra đòn nhanh hơn hẳn vũ khí cầm tay. (Skill 2/10 của Quyền Trảo, cần Thông Thạo Lv.6.)",
        "weapon_class": "fist",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.056,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "fist_03",
        "name": "👊 Quyền Trảo - Xuyên Giáp Quyền",
        "description": "Đấm thẳng vào huyệt đạo hở, lực đạo xuyên thẳng qua thế phòng thủ. (Skill 3/10 của Quyền Trảo, cần Thông Thạo Lv.9.)",
        "weapon_class": "fist",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.072,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "fist_04",
        "name": "👊 Quyền Trảo - Bộ Ảnh Quyền",
        "description": "Bộ pháp lướt nhanh tới mức đối phương không kịp đọc hướng né — ra đòn gần như bách phát bách trúng. (Skill 4/10 của Quyền Trảo, cần Thông Thạo Lv.12.)",
        "weapon_class": "fist",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.096,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "fist_05",
        "name": "👊 Quyền Trảo - Trảm Phách Quyền",
        "description": "1 cú đấm dồn toàn lực nhắm đúng điểm chí mạng — càng hiệu quả hơn khi đối phương đã yếu máu. (Skill 5/10 của Quyền Trảo, cần Thông Thạo Lv.15.)",
        "weapon_class": "fist",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.12,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "fist_06",
        "name": "👊 Quyền Trảo - Tam Liên Quyền",
        "description": "3 cú đấm liên hoàn không ngừng nghỉ, dồn dập từ nhiều góc độ. (Skill 6/10 của Quyền Trảo, cần Thông Thạo Lv.18.)",
        "weapon_class": "fist",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.152,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}],
        "image_url": "",
    },
    {
        "key": "fist_07",
        "name": "👊 Quyền Trảo - Cuồng Long Quyền",
        "description": "Chuỗi đấm xoáy liên tục, mỗi cú đều nhắm xuyên qua khe hở phòng thủ. (Skill 7/10 của Quyền Trảo, cần Thông Thạo Lv.21.)",
        "weapon_class": "fist",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.184,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "fist_08",
        "name": "👊 Quyền Trảo - Diệt Thế Quyền",
        "description": "Đấm dồn toàn lực, bước chân ảo diệu khiến né tránh trở nên vô nghĩa — càng mạnh hơn khi đối phương đã yếu máu. (Skill 8/10 của Quyền Trảo, cần Thông Thạo Lv.24.)",
        "weapon_class": "fist",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.224,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}, {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "fist_09",
        "name": "👊 Quyền Trảo - Vô Song Quyền",
        "description": "5 cú đấm dồn dập liên hoàn — đỉnh cao tốc độ ra đòn của cả trường phái. (Skill 9/10 của Quyền Trảo, cần Thông Thạo Lv.27.)",
        "weapon_class": "fist",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.272,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 5}],
        "image_url": "",
    },
    {
        "key": "fist_10",
        "name": "👊 Quyền Trảo - Tối Thượng Quyền",
        "description": "Chiêu thức tối thượng của trường phái — 4 cú đấm dồn toàn lực, bước chân ảo diệu khiến mọi né tránh đều vô nghĩa. (Skill 10/10 của Quyền Trảo, cần Thông Thạo Lv.30.)",
        "weapon_class": "fist",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.32,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 4}, {"type": "ignore_evade"}],
        "image_url": "",
    },
]

WEAPON_SKILLS["bow"] = [
    {
        "key": "bow_01",
        "name": "🏹 Cung - Khởi Tiễn",
        "description": "Chiêu thức nhập môn — 1 mũi tên bắn thẳng dứt khoát, mở đầu bài luyện. (Skill 1/10 của Cung, cần Thông Thạo Lv.3.)",
        "weapon_class": "bow",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.043,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "bow_02",
        "name": "🏹 Cung - Song Tiễn",
        "description": "Rút 2 mũi tên cùng lúc, bắn liên hoàn gần như đồng thời. (Skill 2/10 của Cung, cần Thông Thạo Lv.6.)",
        "weapon_class": "bow",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.06,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "bow_03",
        "name": "🏹 Cung - Xuyên Giáp Tiễn",
        "description": "Mũi tên đầu nhọn chuyên dụng, kéo căng hết cỡ để xuyên thẳng qua khiên/giáp. (Skill 3/10 của Cung, cần Thông Thạo Lv.9.)",
        "weapon_class": "bow",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.076,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "bow_04",
        "name": "🏹 Cung - Trói Tiễn",
        "description": "Mũi tên buộc dây thừng chắc, ghim chặt đối phương tại chỗ trong giây lát. (Skill 4/10 của Cung, cần Thông Thạo Lv.12.)",
        "weapon_class": "bow",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.102,
        "target_mode": "single",
        "special_effects": [{"type": "prison_lock", "turns": 1}],
        "image_url": "",
    },
    {
        "key": "bow_05",
        "name": "🏹 Cung - Tuyệt Mệnh Tiễn",
        "description": "Nhắm đúng điểm chí mạng, kéo căng hết sức trước khi buông dây — càng hiệu quả hơn khi đối phương đã yếu máu. (Skill 5/10 của Cung, cần Thông Thạo Lv.15.)",
        "weapon_class": "bow",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.128,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "bow_06",
        "name": "🏹 Cung - Ảo Ảnh Tiễn",
        "description": "Mũi tên bắn ra nhanh tới mức mắt thường không kịp đọc quỹ đạo — né tránh gần như vô nghĩa. (Skill 6/10 của Cung, cần Thông Thạo Lv.18.)",
        "weapon_class": "bow",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.162,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "bow_07",
        "name": "🏹 Cung - Tam Liên Tiễn",
        "description": "3 mũi tên xuyên giáp bắn liên hoàn cực nhanh, mỗi mũi đều đủ lực xuyên thủng thế thủ. (Skill 7/10 của Cung, cần Thông Thạo Lv.21.)",
        "weapon_class": "bow",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.196,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "bow_08",
        "name": "🏹 Cung - Diệt Thế",
        "description": "Mũi tên trói chặt đối phương tại chỗ rồi dồn thẳng vào điểm chí mạng — càng mạnh hơn khi đối phương đã yếu máu. (Skill 8/10 của Cung, cần Thông Thạo Lv.24.)",
        "weapon_class": "bow",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.238,
        "target_mode": "single",
        "special_effects": [{"type": "prison_lock", "turns": 1}, {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "bow_09",
        "name": "🏹 Cung - Vô Song",
        "description": "4 mũi tên dồn dập liên hoàn, tốc độ bắn tới mức né tránh trở nên vô nghĩa. (Skill 9/10 của Cung, cần Thông Thạo Lv.27.)",
        "weapon_class": "bow",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.289,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 4}, {"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "bow_10",
        "name": "🏹 Cung - Tối Thượng",
        "description": "Chiêu thức tối thượng của trường phái — 2 mũi tên trói chặt đối phương tại chỗ, tốc độ bắn khiến mọi né tránh đều vô nghĩa. (Skill 10/10 của Cung, cần Thông Thạo Lv.30.)",
        "weapon_class": "bow",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.34,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 2},
            {"type": "prison_lock", "turns": 1},
            {"type": "ignore_evade"},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["crossbow"] = [
    {
        "key": "crossbow_01",
        "name": "🎯 Nỏ - Khởi Nỏ",
        "description": "Chiêu thức nhập môn — 1 phát bắn dứt khoát, nạp lại chậm nhưng chắc tay. (Skill 1/10 của Nỏ, cần Thông Thạo Lv.3.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.041,
        "target_mode": "single",
        "special_effects": [],
        "image_url": "",
    },
    {
        "key": "crossbow_02",
        "name": "🎯 Nỏ - Song Nỏ",
        "description": "Lắp sẵn 2 mũi tên, bắn liền 2 phát nặng tay hơn hẳn cung thường. (Skill 2/10 của Nỏ, cần Thông Thạo Lv.6.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.058,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "image_url": "",
    },
    {
        "key": "crossbow_03",
        "name": "🎯 Nỏ - Xuyên Giáp Nỏ",
        "description": "Lực bắn cực mạnh từ dây cung căng hết cỡ, mũi tên xuyên thẳng qua khiên/giáp. (Skill 3/10 của Nỏ, cần Thông Thạo Lv.9.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.074,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "crossbow_04",
        "name": "🎯 Nỏ - Chấn Kích Nỏ",
        "description": "Lực va đập của mũi tên nặng đủ khiến đối phương choáng váng trong giây lát. (Skill 4/10 của Nỏ, cần Thông Thạo Lv.12.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.099,
        "target_mode": "single",
        "special_effects": [{"type": "stun_action", "turns": 1}],
        "image_url": "",
    },
    {
        "key": "crossbow_05",
        "name": "🎯 Nỏ - Tử Vong Chính Xác",
        "description": "Ngắm kỹ từng nhịp thở trước khi buông cò, nhắm thẳng điểm chí mạng — càng hiệu quả hơn khi đối phương đã yếu máu. (Skill 5/10 của Nỏ, cần Thông Thạo Lv.15.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.124,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "crossbow_06",
        "name": "🎯 Nỏ - Ảo Ảnh Nỏ",
        "description": "Tốc độ mũi tên nhanh tới mức đối phương chưa kịp phản ứng đã trúng đòn — né tránh gần như vô nghĩa. (Skill 6/10 của Nỏ, cần Thông Thạo Lv.18.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.157,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "crossbow_07",
        "name": "🎯 Nỏ - Xuyên Tâm Nỏ",
        "description": "Phát bắn xuyên thẳng qua thế thủ, nhắm đúng điểm chí mạng bên trong — càng hiệu quả hơn khi đối phương đã yếu máu. (Skill 7/10 của Nỏ, cần Thông Thạo Lv.21.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.19,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}, {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "image_url": "",
    },
    {
        "key": "crossbow_08",
        "name": "🎯 Nỏ - Trọng Chấn",
        "description": "Mũi tên nặng bắn xuyên giáp, lực va đập khiến đối phương choáng váng ngay tại chỗ. (Skill 8/10 của Nỏ, cần Thông Thạo Lv.24.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.231,
        "target_mode": "single",
        "special_effects": [{"type": "stun_action", "turns": 1}, {"type": "pierce_block"}],
        "image_url": "",
    },
    {
        "key": "crossbow_09",
        "name": "🎯 Nỏ - Vô Song",
        "description": "2 phát bắn liên hoàn cực nhanh, tốc độ tới mức né tránh trở nên vô nghĩa. (Skill 9/10 của Nỏ, cần Thông Thạo Lv.27.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.28,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}, {"type": "ignore_evade"}],
        "image_url": "",
    },
    {
        "key": "crossbow_10",
        "name": "🎯 Nỏ - Tối Thượng",
        "description": "Chiêu thức tối thượng của trường phái — phát bắn xuyên giáp gây chấn động mạnh, nhắm thẳng điểm chí mạng cuối cùng. (Skill 10/10 của Nỏ, cần Thông Thạo Lv.30.)",
        "weapon_class": "crossbow",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.33,
        "target_mode": "single",
        "special_effects": [
            {"type": "stun_action", "turns": 1},
            {"type": "pierce_block"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "image_url": "",
    },
]

WEAPON_SKILLS["staff"] = [
    {
        "key": "staff_01",
        "name": "🪄 Trượng Phép - Khởi Trượng",
        "description": "Chiêu thức nhập môn — 1 luồng ma lực phóng thẳng, chưa cần nhiều Thông Thạo. (Skill 1/10 của Trượng Phép, cần Thông Thạo Lv.3.)",
        "weapon_class": "staff",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.031,
        "target_mode": "single",
        "special_effects": [],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_02",
        "name": "🪄 Trượng Phép - Song Trượng",
        "description": "Gõ trượng 2 nhịp liên tiếp, mỗi nhịp bung ra 1 luồng ma lực riêng. (Skill 2/10 của Trượng Phép, cần Thông Thạo Lv.6.)",
        "weapon_class": "staff",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.044,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_03",
        "name": "🪄 Trượng Phép - Phá Giới Trượng",
        "description": "Luồng ma lực xuyên thẳng qua Kết Giới/Khiên phòng thủ, không gì cản được. (Skill 3/10 của Trượng Phép, cần Thông Thạo Lv.9.)",
        "weapon_class": "staff",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.056,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_04",
        "name": "🪄 Trượng Phép - Mê Hoặc Trượng",
        "description": "Đầu trượng bừng sáng hỗn loạn, ánh chói loà khiến đối phương mất phương hướng. (Skill 4/10 của Trượng Phép, cần Thông Thạo Lv.12.)",
        "weapon_class": "staff",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.075,
        "target_mode": "single",
        "special_effects": [{"type": "blind_debuff", "value": 0.2}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_05",
        "name": "🪄 Trượng Phép - Hắc Ám Chú",
        "description": "Gieo 1 lời nguyền hắc ám lên mục tiêu, âm thầm gặm nhấm sinh lực theo thời gian. (Skill 5/10 của Trượng Phép, cần Thông Thạo Lv.15.)",
        "weapon_class": "staff",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.094,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_06",
        "name": "🪄 Trượng Phép - Hư Không Bộ",
        "description": "Dịch chuyển tức thời qua không gian hỗn loạn, luồng ma lực xuất hiện ngay sát mục tiêu — né tránh vô nghĩa. (Skill 6/10 của Trượng Phép, cần Thông Thạo Lv.18.)",
        "weapon_class": "staff",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.119,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_07",
        "name": "🪄 Trượng Phép - Song Trùng Hỗn Loạn",
        "description": "2 luồng ma lực hỗn loạn phóng liên tiếp, cả 2 đều mang theo ánh sáng chói loà làm mất phương hướng. (Skill 7/10 của Trượng Phép, cần Thông Thạo Lv.21.)",
        "weapon_class": "staff",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.144,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}, {"type": "blind_debuff", "value": 0.25}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_08",
        "name": "🪄 Trượng Phép - Tử Chú Trượng",
        "description": "Lời nguyền chí mạng nhắm thẳng sinh mệnh mục tiêu — càng hiệu quả hơn khi đối phương đã yếu máu. (Skill 8/10 của Trượng Phép, cần Thông Thạo Lv.24.)",
        "weapon_class": "staff",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.175,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_09",
        "name": "🪄 Trượng Phép - Vô Song Hỗn Mang",
        "description": "Lời nguyền hắc ám gặm nhấm không ngừng, kết hợp bước dịch chuyển khiến mọi né tránh đều vô nghĩa. (Skill 9/10 của Trượng Phép, cần Thông Thạo Lv.27.)",
        "weapon_class": "staff",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.212,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 3}, {"type": "ignore_evade"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "staff_10",
        "name": "🪄 Trượng Phép - Hỗn Mang Chi Trượng",
        "description": "Chiêu thức tối thượng của trường phái — ma lực hỗn mang bung ra cùng lúc: ánh sáng chói loà, lời nguyền gặm nhấm, và luồng lực xuyên thẳng qua mọi Kết Giới. (Skill 10/10 của Trượng Phép, cần Thông Thạo Lv.30.)",
        "weapon_class": "staff",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.25,
        "target_mode": "single",
        "special_effects": [
            {"type": "blind_debuff", "value": 0.3},
            {"type": "dot", "ticks": 4},
            {"type": "pierce_block"},
        ],
        "elements": ["ma_phap"],
        "image_url": "",
    },
]

WEAPON_SKILLS["wand"] = [
    {
        "key": "wand_01",
        "name": "✨ Đũa Phép - Khởi Chú",
        "description": "Chiêu thức nhập môn — 1 tia phép ngắn, gọn, chưa cần nhiều Thông Thạo. (Skill 1/10 của Đũa Phép, cần Thông Thạo Lv.3.)",
        "weapon_class": "wand",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.028,
        "target_mode": "single",
        "special_effects": [],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_02",
        "name": "✨ Đũa Phép - Song Chú",
        "description": "Gõ đũa 2 nhịp liên tiếp, mỗi nhịp bật ra 1 tia phép nhỏ. (Skill 2/10 của Đũa Phép, cần Thông Thạo Lv.6.)",
        "weapon_class": "wand",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.039,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_03",
        "name": "✨ Đũa Phép - Xuyên Chú",
        "description": "Tia phép xuyên thẳng qua Kết Giới/Khiên phòng thủ, không gì cản được. (Skill 3/10 của Đũa Phép, cần Thông Thạo Lv.9.)",
        "weapon_class": "wand",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.05,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_04",
        "name": "✨ Đũa Phép - Phong Ấn Chú",
        "description": "Vẽ 1 vòng phép trói chặt mục tiêu ngay tại chỗ, không kịp phản ứng gì trong chớp mắt. (Skill 4/10 của Đũa Phép, cần Thông Thạo Lv.12.)",
        "weapon_class": "wand",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.066,
        "target_mode": "single",
        "special_effects": [{"type": "prison_lock", "turns": 1}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_05",
        "name": "✨ Đũa Phép - Tầm Sát Chú",
        "description": "Tia phép nhắm đúng điểm yếu của mục tiêu — càng hiệu quả khi đối phương đã cạn máu. (Skill 5/10 của Đũa Phép, cần Thông Thạo Lv.15.)",
        "weapon_class": "wand",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.083,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_06",
        "name": "✨ Đũa Phép - Tam Liên Chú",
        "description": "3 tia phép ngắn bắn liên tiếp — tốc độ dồn dập chính là vũ khí của Đũa Phép. (Skill 6/10 của Đũa Phép, cần Thông Thạo Lv.18.)",
        "weapon_class": "wand",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.105,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_07",
        "name": "✨ Đũa Phép - Ẩn Tung Chú",
        "description": "Tia phép xuất hiện ngay sát mục tiêu qua 1 khoảng không gian hỗn loạn — né tránh trở nên vô nghĩa. (Skill 7/10 của Đũa Phép, cần Thông Thạo Lv.21.)",
        "weapon_class": "wand",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.127,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_08",
        "name": "✨ Đũa Phép - Phong Toả Chú",
        "description": "Vòng phép trói chặt mục tiêu, đồng thời xuyên thẳng qua mọi Kết Giới/Khiên đang giăng ra. (Skill 8/10 của Đũa Phép, cần Thông Thạo Lv.24.)",
        "weapon_class": "wand",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.154,
        "target_mode": "single",
        "special_effects": [{"type": "prison_lock", "turns": 1}, {"type": "pierce_block"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_09",
        "name": "✨ Đũa Phép - Vô Song Chú",
        "description": "4 tia phép dồn dập liên tiếp, nhịp cuối luôn nhắm thẳng điểm yếu của mục tiêu đã suy yếu. (Skill 9/10 của Đũa Phép, cần Thông Thạo Lv.27.)",
        "weapon_class": "wand",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.187,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 4},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "wand_10",
        "name": "✨ Đũa Phép - Tối Thượng Chú",
        "description": "Chiêu thức tối thượng của trường phái — 3 tia phép dồn dập, kèm vòng phép trói chặt và bước dịch chuyển khiến né tránh vô nghĩa, tất cả bung ra cùng lúc. (Skill 10/10 của Đũa Phép, cần Thông Thạo Lv.30.)",
        "weapon_class": "wand",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.22,
        "target_mode": "single",
        "special_effects": [
            {"type": "multi_hit", "hit_count": 3},
            {"type": "prison_lock", "turns": 1},
            {"type": "ignore_evade"},
        ],
        "elements": ["ma_phap"],
        "image_url": "",
    },
]

WEAPON_SKILLS["grimoire"] = [
    {
        "key": "grimoire_01",
        "name": "📖 Sách Phép - Khởi Thư",
        "description": "Chiêu thức nhập môn — lật 1 trang sách, niệm ra 1 câu chú đơn giản. (Skill 1/10 của Sách Phép, cần Thông Thạo Lv.3.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 3,
        "stamina_cost": 10,
        "dmg_base": 0.034,
        "target_mode": "single",
        "special_effects": [],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_02",
        "name": "📖 Sách Phép - Song Thư",
        "description": "Lật liên tiếp 2 trang, mỗi trang niệm ra 1 câu chú riêng. (Skill 2/10 của Sách Phép, cần Thông Thạo Lv.6.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 6,
        "stamina_cost": 13,
        "dmg_base": 0.047,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 2}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_03",
        "name": "📖 Sách Phép - Xuyên Thư",
        "description": "Câu chú cổ xuyên thẳng qua Kết Giới/Khiên phòng thủ, tri thức cổ xưa không gì cản được. (Skill 3/10 của Sách Phép, cần Thông Thạo Lv.9.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 9,
        "stamina_cost": 16,
        "dmg_base": 0.061,
        "target_mode": "single",
        "special_effects": [{"type": "pierce_block"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_04",
        "name": "📖 Sách Phép - Nguyền Thư",
        "description": "Đọc 1 đoạn lời nguyền chép trong sách cổ, gieo vào mục tiêu — âm ỉ gặm nhấm sinh lực theo thời gian. (Skill 4/10 của Sách Phép, cần Thông Thạo Lv.12.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 12,
        "stamina_cost": 19,
        "dmg_base": 0.081,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 2}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_05",
        "name": "📖 Sách Phép - Tầm Sát Thư",
        "description": "Câu chú tra đúng trang sách ghi điểm yếu của mục tiêu — càng hiệu quả khi đối phương đã cạn máu. (Skill 5/10 của Sách Phép, cần Thông Thạo Lv.15.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 15,
        "stamina_cost": 23,
        "dmg_base": 0.101,
        "target_mode": "single",
        "special_effects": [{"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_06",
        "name": "📖 Sách Phép - Tam Thư Liên Chú",
        "description": "Lật liên tiếp 3 trang, 3 câu chú dồn dập nối tiếp nhau không ngừng. (Skill 6/10 của Sách Phép, cần Thông Thạo Lv.18.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 18,
        "stamina_cost": 27,
        "dmg_base": 0.128,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_07",
        "name": "📖 Sách Phép - Ẩn Thư Bộ",
        "description": "Trang sách tự lật qua 1 khoảng không gian hỗn loạn, câu chú xuất hiện ngay sát mục tiêu — né tránh vô nghĩa. (Skill 7/10 của Sách Phép, cần Thông Thạo Lv.21.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 21,
        "stamina_cost": 31,
        "dmg_base": 0.155,
        "target_mode": "single",
        "special_effects": [{"type": "ignore_evade"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_08",
        "name": "📖 Sách Phép - Cổ Thư Chi Nguyền",
        "description": "Lời nguyền chép từ trang sách cổ xưa nhất, ăn mòn sinh lực dai dẳng VÀ xuyên thẳng qua mọi Kết Giới. (Skill 8/10 của Sách Phép, cần Thông Thạo Lv.24.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 24,
        "stamina_cost": 36,
        "dmg_base": 0.189,
        "target_mode": "single",
        "special_effects": [{"type": "dot", "ticks": 3}, {"type": "pierce_block"}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_09",
        "name": "📖 Sách Phép - Vô Song Thư",
        "description": "3 câu chú dồn dập, mỗi câu đều gieo thêm 1 lớp lời nguyền gặm nhấm sinh lực. (Skill 9/10 của Sách Phép, cần Thông Thạo Lv.27.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 27,
        "stamina_cost": 41,
        "dmg_base": 0.23,
        "target_mode": "single",
        "special_effects": [{"type": "multi_hit", "hit_count": 3}, {"type": "dot", "ticks": 3}],
        "elements": ["ma_phap"],
        "image_url": "",
    },
    {
        "key": "grimoire_10",
        "name": "📖 Sách Phép - Tối Thượng Thư",
        "description": "Chiêu thức tối thượng của trường phái — mở trọn cuốn sách cổ, lời nguyền mạnh nhất ăn mòn sinh lực không ngừng, kèm bước dịch chuyển khiến né tránh vô nghĩa và câu chú luôn tìm đúng điểm yếu của mục tiêu đã suy yếu. (Skill 10/10 của Sách Phép, cần Thông Thạo Lv.30.)",
        "weapon_class": "grimoire",
        "mastery_level_req": 30,
        "stamina_cost": 47,
        "dmg_base": 0.27,
        "target_mode": "single",
        "special_effects": [
            {"type": "dot", "ticks": 5},
            {"type": "ignore_evade"},
            {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5},
        ],
        "elements": ["ma_phap"],
        "image_url": "",
    },
]

# =================================================================
# ⚔️⚔️ SKILL SONG VŨ KHÍ (DUAL-WIELD SKILLS) — 18 bộ x 10 Skill = 180 Skill
# =================================================================
# Mỗi trường phái có thêm 1 bộ 10 Skill RIÊNG, CHỈ dùng được khi đang cầm CÙNG LÚC 2 vũ khí
# ĐÚNG CÙNG LỚP (slot "weapon" + "weapon_2" của core/equipment.py — xem
# equipment.dual_wield_class()). Lưu TÁCH khỏi WEAPON_SKILLS (10 Skill 1 tay) để
# get_class_skills()/unlocked_skills()/next_locked_skill() CŨ vẫn trả ĐÚNG như trước;
# tra theo key/tên (get_skill_by_key(), get_skill_by_name()) thì thấy CẢ HAI bộ.
#
# Số liệu KHÔNG viết tay từng skill mà SINH TỪ Skill 1 tay cùng số thứ tự của chính
# trường phái đó, để cân bằng luôn bám theo bảng gốc — chỉnh 4 hằng số dưới là đổi được cả
# 180 skill cùng lúc:
#     dmg_base      = dmg_base 1 tay x DUAL_DMG_BASE_MULT
#     stamina_cost  = stamina 1 tay x DUAL_STAMINA_MULT
#     mastery_req   = DUAL_MASTERY_LEVEL_REQS[i]  (Thông Thạo của ĐÚNG lớp đó, trần Level 50)
#     special_effects = effect của skill 1 tay, NHƯNG luôn có multi_hit (2 vũ khí = tối
#         thiểu 2 nhịp): hit_count = 2 nếu chưa có, +1 nếu đã có (tối đa 6, trừ khi skill 1
#         tay đã cao hơn thì giữ nguyên), rồi bù effect "chữ ký" cho 3 skill cuối (xem
#         _dual_effects()).
# ⚠️ Dmg vũ khí đang cầm (CẢ 2 thanh, xem core/equipment.py::compute_weapon_attack_bonus())
# được cộng THẲNG vào MỖI hit — nên nhiều hit x 2 vũ khí là chỗ dmg tăng mạnh nhất. Muốn
# nerf: hạ DUAL_MAX_HITS hoặc DUAL_DMG_BASE_MULT.
DUAL_DMG_BASE_MULT = 1.2
DUAL_STAMINA_MULT = 1.5
DUAL_MASTERY_LEVEL_REQS: list[int] = [5, 9, 13, 17, 21, 25, 29, 33, 37, 40]
DUAL_MAX_HITS = 6

# {class_key: [(tên, mô tả ngắn) x 10]} — thứ tự = mạnh dần, khớp với Skill 1 tay cùng số.
_DUAL_THEMES: dict[str, list[tuple[str, str]]] = {
    "longsword": [
        ("Song Kiếm Khai Lộ", "Hai lưỡi kiếm cùng vung, mở đường bằng một nhát chéo hình chữ X."),
        ("Nhị Long Xuất Hải", "Hai thanh kiếm nối đuôi nhau như đôi rồng lao khỏi mặt nước."),
        ("Giao Phong Phá Trận", "Kiếm trái đỡ mở, kiếm phải xuyên thẳng vào kẽ hở thế trận."),
        ("Kiếm Vũ Chấn Thiên", "Xoay người đập cả hai lưỡi kiếm, dư chấn làm đối phương choáng váng."),
        ("Song Trảm Đoạn Mệnh", "Hai nhát cắt giao nhau đúng lúc mục tiêu yếu nhất."),
        ("Hắc Bạch Ảnh Kiếm", "Một kiếm sáng, một kiếm tối — kẻ địch không biết nhát nào là thật."),
        ("Huyết Vũ Song Kiếm", "Cơn mưa kiếm dồn dập từ hai phía, không kịp thở."),
        ("Thiên Địa Song Diệt", "Một nhát từ trời, một nhát từ đất, kẹp mục tiêu ở giữa."),
        ("Nhật Nguyệt Vô Song", "Hai vầng kiếm quang luân phiên toả sáng, không còn đường thoát."),
        ("Tinh Bạo Lưu", "Tung toàn bộ chuỗi chém liên hoàn bằng cả hai kiếm — chiêu tối thượng của song kiếm sĩ."),
    ],
    "greatsword": [
        ("Song Đại Khai Sơn", "Hai đại kiếm chém xuống cùng nhịp, như bổ đôi một ngọn núi."),
        ("Trọng Trảm Liên Hoàn", "Vung hai lưỡi kiếm nặng nề, mỗi nhát nối tiếp nhát trước."),
        ("Phá Giáp Song Nhận", "Sức nặng của cả hai lưỡi dồn vào một điểm, xuyên thủng giáp trụ."),
        ("Cuồng Phong Song Nhận", "Xoay tròn cả hai đại kiếm tạo cơn lốc không kẽ hở."),
        ("Đoạn Đầu Song Kiếm", "Hai lưỡi kiếm khổng lồ khép lại như đôi kéo hành hình."),
        ("Huyết Ảnh Trọng Kiếm", "Lưỡi kiếm quét qua để lại bóng đỏ kéo dài, mục tiêu choáng váng."),
        ("Thiên Băng Địa Liệt", "Đập hai đại kiếm xuống đất, mặt đất nứt toạc dưới chân kẻ địch."),
        ("Diệt Thế Song Trảm", "Một cú chém kép nhằm dứt điểm kẻ đã kiệt sức."),
        ("Vô Song Đại Kiếm Vũ", "Vũ điệu của hai thanh đại kiếm, mỗi vòng xoay là một đòn chí mạng."),
        ("Song Long Trảm Tối Thượng", "Hai luồng kiếm khí khổng lồ quấn nhau như song long, nghiền nát mọi thứ."),
    ],
    "katana": [
        ("Song Thiểm Nhất Nhịp", "Hai nhát rút đao chớp nhoáng trong cùng một nhịp thở."),
        ("Nhị Đao Lưu", "Trường phái hai đao — lưỡi này vừa dứt lưỡi kia đã tới."),
        ("Xuyên Tâm Song Đao", "Hai mũi đao đâm song song, xuyên qua mọi thế thủ."),
        ("Song Nguyệt Viễn Trảm", "Hai vầng trăng khuyết bay ra từ lưỡi đao, chém từ xa."),
        ("Đoạn Mạch Song Nhận", "Cắt đứt kinh mạch bằng hai đường đao đối xứng."),
        ("Huyễn Ảnh Nhị Đao", "Hai bóng đao chồng lên nhau, mắt thường không phân nổi thật giả."),
        ("Ngũ Liên Tàn", "Chuỗi chém liên hoàn bằng cả hai đao, vết thương rỉ máu không ngừng."),
        ("Tất Sát Song Đao", "Hai đường đao khoá chặt mọi hướng né, không còn lối lui."),
        ("Vạn Tàn Nhị Đao Lưu", "Loạt chém dày đặc đến mức chỉ còn thấy ánh thép."),
        ("Nhục Trảm Cốt Đoạn - Song Sinh", "Hai lưỡi đao xẻ thịt, đoạn xương, vết cắt đeo bám mục tiêu."),
    ],
    "rapier": [
        ("Song Thích Khởi Vũ", "Hai mũi kiếm mảnh mở màn bằng những nhát đâm nhanh như chớp."),
        ("Liên Châm Song Kiếm", "Mưa châm từ hai kiếm, đâm dồn dập không ngừng nghỉ."),
        ("Xuyên Giáp Song Châm", "Hai mũi đâm cùng một điểm, phá tan lớp phòng thủ."),
        ("Phong Châm Vô Ảnh", "Tốc độ đâm nhanh đến mức mục tiêu chẳng kịp né."),
        ("Song Xạ Tuyệt Mệnh", "Hai mũi kiếm nhắm thẳng chỗ hiểm của kẻ đang yếu thế."),
        ("Mù Loà Châm Vũ", "Ánh kiếm loá mắt làm đối phương mất phương hướng."),
        ("Vạn Châm Xuyên Tâm", "Loạt đâm liên hoàn từ hai kiếm, mũi nào cũng trúng đích."),
        ("Song Sát Vô Ảnh", "Không ai kịp nhìn thấy kiếm, chỉ thấy vết đâm hằn trên người."),
        ("Bách Châm Vô Song", "Trăm mũi đâm chỉ trong một hơi thở, kín đến mức không kẽ né."),
        ("Tối Thượng Song Châm Vũ", "Vũ điệu song kiếm mảnh hoàn hảo — mọi nhát đều đâm trúng yếu huyệt."),
    ],
    "spear": [
        ("Song Thương Khởi Thích", "Hai mũi thương đâm thẳng từ hai phía cùng lúc."),
        ("Liên Hoàn Song Thích", "Thương trái vừa rút, thương phải đã đâm tới."),
        ("Phá Thế Song Thương", "Hai cán thương gài chéo, xuyên qua mọi thế thủ."),
        ("Chấn Kích Song Thương", "Cú đập cán thương làm đối phương choáng váng."),
        ("Xuyên Tâm Song Thích", "Hai mũi thương ghim thẳng vào yếu điểm của kẻ đã kiệt sức."),
        ("Ảo Ảnh Song Thương", "Đầu thương nhoè thành nhiều bóng, không thể né."),
        ("Cuồng Loan Song Thương", "Xoay hai cây thương như bão táp, đâm xuyên mọi kẽ hở."),
        ("Diệt Thế Song Thương", "Cú đâm kép làm choáng kẻ địch rồi kết liễu kẻ suy yếu."),
        ("Vô Song Thương Vũ", "Mưa thương từ hai tay, đường đâm nào cũng không thể tránh."),
        ("Song Long Thương Tối Thượng", "Hai luồng thương ảnh cuồn cuộn như song long, xuyên thủng cả Kết Giới."),
    ],
    "scythe": [
        ("Song Nguyệt Luân", "Hai lưỡi hái vạch hai vầng trăng khuyết giao nhau."),
        ("Liên Hoàn Song Luân", "Vung hai lưỡi hái nối nhau như đôi cánh tử thần."),
        ("Phá Thế Song Hái", "Móc cong hai lưỡi hái vào thế thủ và xé toạc nó."),
        ("Cuồng Phong Tù Ngục", "Cơn lốc lưỡi hái quấn chặt mục tiêu, khoá cứng hành động."),
        ("Đoạt Hồn Song Hái", "Hai lưỡi hái khép lại như gặt đứt sinh lực kẻ sắp gục."),
        ("Ám Ảnh Song Liêm", "Bóng lưỡi hái lẩn khuất trong màn đêm, không thể né."),
        ("Huyết Nguyệt Song Liêm", "Cơn mưa vệt hái đỏ thẫm, nhát nào cũng xé giáp."),
        ("Diệt Thế Tù Hồn", "Hai lưỡi hái giam giữ và kết liễu linh hồn kẻ yếu thế."),
        ("Vô Song Tử Vũ", "Vũ điệu tử thần với hai lưỡi hái, không lối thoát."),
        ("Tối Thượng Song Liêm Tử Thần", "Hai lưỡi hái của thần chết cùng gặt, khoá chặt và kết liễu."),
    ],
    "hammer": [
        ("Song Chuỳ Khởi Kích", "Hai chiếc búa nện xuống cùng lúc, tiếng vang dội khắp nơi."),
        ("Trọng Kích Song Chuỳ", "Sức nặng kép dồn vào một điểm, xuyên qua giáp phòng ngự."),
        ("Chấn Địa Song Chuỳ", "Nện hai búa xuống đất, dư chấn làm mục tiêu choáng váng."),
        ("Toái Giáp Song Chuỳ", "Đập nát giáp trụ và làm mục tiêu quay cuồng."),
        ("Tuyệt Diệt Song Chuỳ", "Hai búa giáng xuống kẻ đã kiệt sức, không một cơ hội gượng dậy."),
        ("Cuồng Chuỳ Song Vũ", "Xoay hai chiếc búa như chong chóng, không thể né."),
        ("Huyết Chiến Song Chuỳ", "Nện dồn dập để đối phương choáng rồi kết liễu."),
        ("Diệt Thế Song Chuỳ", "Cú nện xuyên giáp, tránh không nổi."),
        ("Vô Song Lôi Chuỳ", "Mỗi cú nện là một tiếng sấm, choáng váng và phá giáp cùng lúc."),
        ("Tối Thượng Song Long Chuỳ", "Hai chiếc búa hợp lực nghiền nát cả người lẫn khiên."),
    ],
    "axe": [
        ("Song Phủ Khởi Phá", "Hai lưỡi rìu bổ xuống liên tiếp, mở màn bằng sức mạnh thô bạo."),
        ("Song Phá Liên Hoàn", "Bổ rìu này tiếp nhát rìu kia, nhịp điệu không ngừng."),
        ("Phá Giáp Song Phủ", "Hai lưỡi rìu bổ vào cùng một khe hở, chẻ đôi giáp trụ."),
        ("Huyết Phá Song Phủ", "Lưỡi rìu để lại vết chém sâu, máu chảy không ngừng."),
        ("Đoạn Đầu Song Phủ", "Hai lưỡi rìu khép lại như đôi thớt hành hình."),
        ("Cuồng Phong Song Phủ", "Quay tròn với hai lưỡi rìu, không kẽ nào né kịp."),
        ("Song Trảm Huyết Vụ", "Hai nhát bổ liền tay, vết chảy máu nối nhau."),
        ("Diệt Thế Song Phủ", "Xuyên giáp và kết liễu kẻ đã kiệt sức."),
        ("Vô Song Phủ Vũ", "Vũ điệu song phủ tàn bạo, chém liên hoàn không thể né tránh."),
        ("Tối Thượng Song Phủ Cuồng Huyết", "Cơn cuồng nộ của hai lưỡi rìu, chém xuyên giáp, xé toạc da thịt."),
    ],
    "dagger": [
        ("Song Đoản Khởi Chiêu", "Hai lưỡi dao ngắn lướt qua nhanh như gió."),
        ("Liên Hoàn Song Đoản", "Đâm chém dồn dập, hai con dao xoay tròn không nghỉ."),
        ("Phá Thế Song Đao", "Hai mũi dao ghim vào khe giáp, xuyên qua thế thủ."),
        ("Tiệt Mạch Song Đoản", "Rạch vào mạch máu, vết thương chảy mãi."),
        ("Tuyệt Sát Song Đoản", "Hai mũi dao nhắm thẳng chỗ hiểm của kẻ đã yếu."),
        ("Ám Ảnh Song Đao", "Ẩn trong bóng tối, rạch nhiều nhát làm mục tiêu mất máu dần."),
        ("Huyết Vũ Song Đao", "Mưa dao dày đặc, mỗi nhát nhanh hơn nhát trước."),
        ("Diệt Thế Song Đoản", "Vết cắt độc địa khoét sâu rồi kết liễu kẻ suy yếu."),
        ("Vô Song Dạ Vũ", "Bão dao đêm tối, hàng chục nhát chém không thể né."),
        ("Tối Thượng Song Đao Sát Thủ", "Chuỗi đâm rạch hoàn hảo của sát thủ song đao, kẻ địch cạn máu trong vài nhịp thở."),
    ],
    "fan": [
        ("Song Phiến Khởi Vũ", "Hai chiếc quạt xoè ra, mở đầu bằng điệu múa nhẹ nhàng."),
        ("Liên Vũ Song Phiến", "Quạt này khép, quạt kia mở, nhịp múa nối liền nhau."),
        ("Phá Thế Song Phiến", "Cạnh quạt sắc lướt qua, xuyên thủng thế phòng thủ."),
        ("Loá Nhãn Song Phiến", "Mặt quạt phản chiếu ánh sáng chói làm mục tiêu mờ mắt."),
        ("Tuyệt Vũ Song Phiến", "Điệu múa cuối cùng nhắm vào kẻ đã kiệt sức."),
        ("Ảo Bộ Song Phiến", "Bước chân và cánh quạt hoà làm một, không thể né."),
        ("Huyết Vũ Song Phiến", "Điệu múa dồn dập với ánh sáng làm loá mắt mục tiêu."),
        ("Diệt Thế Song Phiến", "Cạnh quạt xuyên giáp và kết liễu kẻ đã yếu."),
        ("Vô Song Vũ Điệu", "Vũ điệu của hai chiếc quạt uyển chuyển đến mức không thể né tránh."),
        ("Tối Thượng Song Phiến Loạn Vũ", "Cơn loạn vũ với hai chiếc quạt, xuyên giáp, loá mắt, không lối thoát."),
    ],
    "disc": [
        ("Song Luân Khởi Phóng", "Hai chiếc phi luân lao đi cùng lúc từ hai bên tay."),
        ("Song Luân Liên Hoàn", "Phi luân quay lại tay rồi lại lao đi, không ngừng nghỉ."),
        ("Phá Thế Song Luân", "Hai vòng bay cắt vào thế phòng thủ từ hai hướng."),
        ("Huyết Luân Song Xoay", "Mép luân sắc để lại vết cắt, mất máu dần."),
        ("Tuyệt Luân Song Xoay", "Hai vòng bay nhắm vào kẻ đã kiệt sức, không một cơ hội né."),
        ("Ảo Luân Song Xoay", "Quỹ đạo vòng bay uốn éo bất ngờ, không thể né."),
        ("Huyết Chiến Song Luân", "Bầy vòng bay cắt nối nhau, vết chảy máu chồng chất."),
        ("Diệt Thế Song Luân", "Xuyên giáp, để lại vết cắt độc địa."),
        ("Vô Song Luân Vũ", "Vòng bay tạo thành lưới thép bao quanh, không lối thoát."),
        ("Tối Thượng Song Luân Tinh Vân", "Hai vòng bay như tinh vân xoay tròn, xuyên giáp và cắt nát mục tiêu."),
    ],
    "pillar": [
        ("Song Trụ Khởi Trấn", "Hai cột sắt nện xuống, mở đầu bằng sức nặng áp đảo."),
        ("Trọng Trụ Song Kích", "Sức nặng kép xuyên thủng giáp phòng thủ."),
        ("Mù Bụi Song Trụ", "Đập nát nền đất, bụi mù che khuất tầm nhìn của mục tiêu."),
        ("Trấn Áp Song Trụ", "Nghiền nát thế thủ, bụi che mờ mắt kẻ địch."),
        ("Tuyệt Diệt Song Trụ", "Hai cột sắt giáng xuống kẻ đã kiệt sức."),
        ("Bất Động Song Trụ", "Uy lực áp đảo, đối phương không thể lách khỏi phạm vi."),
        ("Huyết Chiến Song Trụ", "Cát bụi mù mịt, một đòn nện kết liễu kẻ suy yếu."),
        ("Diệt Thế Song Trụ", "Cú nện xuyên giáp, không thể né tránh."),
        ("Vô Song Trụ Thiên", "Hai cột sắt như hai trụ chống trời đổ xuống, bụi mù xuyên giáp."),
        ("Tối Thượng Song Trụ Trấn Ngục", "Hai cột sắt giáng xuống như hai trụ trấn ngục, xuyên giáp, không lối thoát, kết liễu kẻ suy yếu."),
    ],
    "fist": [
        ("Song Quyền Khởi Thế", "Hai nắm đấm vung lên, mở màn bằng đòn đấm kép."),
        ("Song Quyền Liên Hoàn", "Đấm trái nối đấm phải, dồn dập không nghỉ."),
        ("Xuyên Giáp Song Quyền", "Dồn lực vào một điểm, đấm xuyên phòng ngự."),
        ("Bộ Ảnh Song Quyền", "Bước chân biến hoá, đòn đấm kép không thể né."),
        ("Trảm Phách Song Quyền", "Hai cú đấm dứt điểm kẻ đã kiệt sức."),
        ("Tam Liên Song Quyền", "Chuỗi ba loạt đấm nối nhau bằng cả hai nắm đấm."),
        ("Cuồng Long Song Quyền", "Đấm liên hoàn như rồng cuồng nộ, xuyên giáp trụ."),
        ("Diệt Thế Song Quyền", "Đòn đấm kép không thể né, kết liễu kẻ suy yếu."),
        ("Vô Song Quyền Vũ", "Mưa đấm dày đặc từ hai tay, đầy uy lực."),
        ("Tối Thượng Song Long Quyền", "Hai cú đấm rồng cuồng nộ, mưa quyền không thể né tránh."),
    ],
    "bow": [
        ("Song Cung Khởi Tiễn", "Hai cây cung cùng lên dây, mũi tên bay song song."),
        ("Song Tiễn Liên Hoàn", "Tên bắn nối nhau từ hai cung, mưa tên dày đặc."),
        ("Xuyên Giáp Song Tiễn", "Hai mũi tên xuyên cùng một điểm, phá thế phòng thủ."),
        ("Trói Tiễn Song Cung", "Mũi tên ghim chặt bóng mục tiêu, khoá cứng hành động."),
        ("Tuyệt Mệnh Song Tiễn", "Hai mũi tên nhắm thẳng chỗ hiểm của kẻ đã yếu."),
        ("Ảo Ảnh Song Tiễn", "Mũi tên vòng quanh chướng ngại vật, không thể né."),
        ("Tam Liên Song Tiễn", "Loạt tên liên tiếp xuyên qua Kết Giới."),
        ("Diệt Thế Song Cung", "Mũi tên ghim chặt và kết liễu kẻ suy yếu."),
        ("Vô Song Tiễn Vũ", "Cơn mưa tên trút xuống từ hai cung, không lối tránh."),
        ("Tối Thượng Song Cung Thiên Tiễn", "Hai cây cung cùng nhả tên như sao băng, trói chặt và xuyên thủng mục tiêu."),
    ],
    "crossbow": [
        ("Song Nỏ Khởi Xạ", "Hai cây nỏ bắn cùng lúc, tiếng bật dây vang lên đồng thời."),
        ("Song Nỏ Liên Xạ", "Lên dây nhanh, bắn dồn dập từ hai nỏ."),
        ("Xuyên Giáp Song Nỏ", "Hai mũi tên nỏ xuyên qua cùng một điểm, phá thế thủ."),
        ("Chấn Kích Song Nỏ", "Lực bắn mạnh làm mục tiêu choáng váng."),
        ("Chính Xác Tử Vong", "Hai mũi tên nhắm đúng chỗ hiểm của kẻ đã yếu."),
        ("Ảo Ảnh Song Nỏ", "Bắn từ hai góc, không thể né."),
        ("Xuyên Tâm Song Nỏ", "Mũi tên xuyên giáp, kết liễu kẻ đã yếu."),
        ("Trọng Chấn Song Nỏ", "Bắn kép làm choáng, xuyên phá giáp."),
        ("Vô Song Nỏ Vũ", "Bão tên nỏ từ hai bên, không thể né tránh."),
        ("Tối Thượng Song Nỏ Thiên Lôi", "Hai cây nỏ bắn ra tia sét, choáng váng, xuyên giáp, kết liễu kẻ suy yếu."),
    ],
    "staff": [
        ("Song Trượng Khởi Chú", "Hai cây trượng cùng phát sáng, phép thuật hội tụ thành một."),
        ("Song Trượng Cộng Hưởng", "Hai luồng phép cộng hưởng, bắn nối tiếp nhau."),
        ("Phá Giới Song Trượng", "Hai luồng phép xuyên qua Kết Giới phòng thủ."),
        ("Mê Hoặc Song Trượng", "Ánh sáng từ hai trượng làm mục tiêu mê muội."),
        ("Hắc Ám Song Chú", "Hai luồng ma lực hắc ám ăn mòn từ từ."),
        ("Hư Không Song Bộ", "Phép thuật tự tìm mục tiêu, không thể né."),
        ("Song Trùng Hỗn Loạn", "Hai cơn hỗn loạn chồng lên nhau, mục tiêu mê muội."),
        ("Tử Chú Song Trượng", "Lời chú kép nhắm thẳng chỗ yếu của kẻ đã kiệt sức."),
        ("Vô Song Hỗn Mang", "Hỗn mang bùng nổ, ăn mòn dần và không thể né."),
        ("Hỗn Mang Song Trượng Tối Thượng", "Hai cây trượng cùng triệu hồi hỗn mang, xuyên Kết Giới, làm mê muội và ăn mòn kẻ địch."),
    ],
    "wand": [
        ("Song Đũa Khởi Chú", "Hai chiếc đũa phép cùng vẫy, phép thuật bắn ra song song."),
        ("Song Chú Liên Hoàn", "Câu chú kép vang lên nối tiếp nhau."),
        ("Xuyên Chú Song Đũa", "Hai luồng chú xuyên qua Kết Giới phòng thủ."),
        ("Phong Ấn Song Chú", "Hai lớp phong ấn khoá chặt mục tiêu."),
        ("Tầm Sát Song Chú", "Hai câu chú tự tìm điểm yếu của kẻ đã kiệt sức."),
        ("Tam Liên Song Chú", "Chuỗi chú liên hoàn bắn từ hai đũa."),
        ("Ẩn Tung Song Chú", "Phép ẩn thân, chú ngữ không thể né."),
        ("Phong Toả Song Chú", "Khoá chặt và xuyên qua Kết Giới, không lối thoát."),
        ("Vô Song Chú Vũ", "Mưa chú ngữ từ hai chiếc đũa, kết liễu kẻ đã suy yếu."),
        ("Tối Thượng Song Chú Phong Ấn", "Hai chiếc đũa cùng niệm tối thượng chú, phong ấn và khoá chặt mọi né tránh."),
    ],
    "grimoire": [
        ("Song Thư Khởi Chú", "Hai cuốn sách cùng lật trang, câu chú đầu tiên vang lên."),
        ("Song Thư Liên Chú", "Hai cuốn sách thay phiên phát chú, không ngừng nghỉ."),
        ("Xuyên Thư Song Chú", "Trang sách xé rách Kết Giới, chú ngữ xuyên thấu."),
        ("Nguyền Thư Song Quyển", "Lời nguyền từ hai cuốn sách ăn mòn sinh lực dai dẳng."),
        ("Tầm Sát Song Thư", "Hai cuốn sách tự lật đến trang chú diệt kẻ yếu."),
        ("Tam Thư Liên Chú Kép", "Chuỗi chú ngữ liên hoàn từ hai cuốn sách."),
        ("Ẩn Thư Song Bộ", "Trang sách lật qua không gian, chú ngữ xuất hiện sát mục tiêu."),
        ("Cổ Thư Song Nguyền", "Lời nguyền kép ăn mòn dai dẳng, xuyên Kết Giới."),
        ("Vô Song Song Thư", "Hai cuốn sách cùng đọc chú, mỗi câu gieo thêm một lớp nguyền rủa."),
        ("Tối Thượng Song Thư Cấm Chú", "Mở cả hai cuốn cấm thư, lời nguyền mạnh nhất ăn mòn sinh lực, không thể né."),
    ],
}


def _dual_effect_text(effects: list[dict]) -> str:
    """1 dòng tóm tắt hiệu ứng thật của Skill để mô tả không bao giờ lệch với số liệu."""
    bits = []
    for e in effects:
        t = e.get("type")
        if t == "multi_hit":
            bits.append(f"{e['hit_count']} đòn liên tiếp")
        elif t == "pierce_block":
            bits.append("xuyên Kết Giới/Block")
        elif t == "ignore_evade":
            bits.append("không thể né")
        elif t == "execute_low_hp":
            bits.append(f"+{round(e['bonus'] * 100)}% dmg khi mục tiêu ≤{round(e['threshold'] * 100)}% máu")
        elif t == "dot":
            bits.append(f"sát thương theo thời gian ({e['ticks']} nhịp)")
        elif t == "stun_action":
            bits.append(f"choáng {e.get('turns', 1)} lượt")
        elif t == "blind_debuff":
            bits.append(f"gây mù ({round(e.get('value', 0) * 100)}%)")
        elif t == "prison_lock":
            bits.append(f"khoá hành động {e.get('turns', 1)} lượt")
    return " · ".join(bits)


def _dual_effects(single: dict, index: int) -> list[dict]:
    """Effect của Skill Song Vũ Khí thứ `index` (0-9) sinh từ Skill 1 tay cùng số: luôn có
    multi_hit (2 vũ khí = tối thiểu 2 nhịp) + bù effect "chữ ký" cho 3 skill cuối."""
    effects = [dict(e) for e in single.get("special_effects", [])]
    multi = next((e for e in effects if e["type"] == "multi_hit"), None)
    if multi is None:
        effects.insert(0, {"type": "multi_hit", "hit_count": 2})
    else:
        old = multi["hit_count"]
        multi["hit_count"] = max(old, min(DUAL_MAX_HITS, old + 1))
    have = {e["type"] for e in effects}
    if index == 7 and "pierce_block" not in have:
        effects.append({"type": "pierce_block"})
    elif index == 8 and "ignore_evade" not in have:
        effects.append({"type": "ignore_evade"})
    elif index == 9 and "execute_low_hp" not in have:
        effects.append({"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5})
    return effects


def _build_dual_skills() -> dict[str, list[dict]]:
    from data.weapons import WEAPON_CLASSES  # import trễ: tránh phụ thuộc vòng khi nạp module.

    result: dict[str, list[dict]] = {}
    for class_key, themes in _DUAL_THEMES.items():
        singles = WEAPON_SKILLS[class_key]
        display = WEAPON_CLASSES[class_key]["display_name"]
        emoji, rest = display.split(" ", 1)
        vi_noun = rest.split(" (")[0]
        skills = []
        for i, (theme_name, flavor) in enumerate(themes):
            single = singles[i]
            effects = _dual_effects(single, i)
            level_req = DUAL_MASTERY_LEVEL_REQS[i]
            skill = {
                "key": f"{class_key}_dual_{i + 1:02d}",
                "name": f"{emoji} Song {vi_noun} - {theme_name}",
                "description": (
                    f"{flavor} [{_dual_effect_text(effects)}] "
                    f"(Skill Song Vũ Khí {i + 1}/10 của {vi_noun}, cần cầm 2 vũ khí {vi_noun} "
                    f"+ Thông Thạo Lv.{level_req}.)"
                ),
                "weapon_class": class_key,
                "dual_wield": True,
                "mastery_level_req": level_req,
                "stamina_cost": round(single["stamina_cost"] * DUAL_STAMINA_MULT),
                "dmg_base": round(single["dmg_base"] * DUAL_DMG_BASE_MULT, 4),
                "target_mode": "single",
                "special_effects": effects,
                "image_url": "",
            }
            if single.get("elements"):
                skill["elements"] = list(single["elements"])
            skills.append(skill)
        result[class_key] = skills
    return result


DUAL_WEAPON_SKILLS: dict[str, list[dict]] = _build_dual_skills()

# =================================================================
# 🪜 YÊU CẦU CẤP KIẾM THUẬT (stage_req) — CHỈ áp cho 5 trường phái Con Đường Kiếm Sĩ
# (data/sword_path.py::SWORD_PATH_CLASSES). Ngoài Thông Thạo, skill còn cần Cấp Kiếm Thuật
# của ĐÚNG trường phái đó (record["classes"][class_key]["stage"]): 1 = Sơ Cấp, 2 = Trung Cấp.
#
# Skill KHÔNG có trong bảng = CHƯA PHÂN CẤP (không có field "stage_req", không bị chặn).
#   Skill 1 tay: 1-2 (Lv.3/6) -> Sơ Cấp | 3-7 (Lv.9..21) -> Trung Cấp | 8-10 (Lv.24/27/30) CHƯA phân cấp
#   Skill song kiếm: 1-5 (Lv.5..) -> Trung Cấp (song kiếm là kỹ thuật chuỗi) | 6-10 CHƯA phân cấp
# 🆕 Cấp 3 "Kiếm Thuật Thượng Cấp" ĐÃ có -> skill 1 tay 8-10 (Lv.24/27/30) và song kiếm 6-10 gắn Cấp 3.
#    Người đang ở Trung Cấp sẽ KHOÁ các skill này tới khi lên Thượng Cấp (muốn nới lại: xoá mục 8-10 / 6-10).
# 🆕 Cấp 4: Tam Liên Tàn (7) dời Trung Cấp -> Thượng Cấp; Tất Sát (8) Cấp 4; Không Gian Trảm Tàn (9) Cấp 5; Nhục Trảm (10) cuối.
# =================================================================
# 🆕 CẤP 4+ (Siêu Cấp) — theo nguyên mẫu: Thượng Cấp CHỈ mở Tam Liên Tàn (skill 7), Tất Sát (8) mở ở cấp cao hơn,
#    Không Gian Trảm Tàn (9) cao hơn nữa, Nhục Trảm Cốt Đoạn (10) là cấp cuối. Giá trị bên dưới là mặc định; ngay sau
#    đó _apply_stage_reqs() ghi đè 7-10 theo data/sword_path_stage4.py::SKILL_TIER_REQUIRED_STAGE (nguồn chỉnh duy nhất).
#    ⚠️ Cấp 5+ chưa implemented: Không Gian Trảm Tàn / Nhục Trảm Cốt Đoạn bị khoá với mọi người chơi kiếm tới khi có.
SINGLE_SKILL_STAGE_REQ: dict[int, int] = {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 2, 7: 3, 8: 4, 9: 5, 10: 7}
DUAL_SKILL_STAGE_REQ: dict[int, int] = {1: 2, 2: 2, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 4, 9: 5, 10: 7}
# Skill thứ i (7..10) thuộc bậc nào trong SKILL_TIER_REQUIRED_STAGE (song kiếm dùng cùng bậc).
SKILL_TIER_BY_INDEX: dict[int, str] = {7: "tam_lien_tan", 8: "tat_sat", 9: "khong_gian_tram_tan", 10: "nhuc_tram_cot_doan"}


def _apply_stage_reqs() -> None:
    from data.sword_path import SWORD_PATH_CLASSES  # import trễ: tránh phụ thuộc vòng khi nạp module.
    from data.sword_path_stage4 import SKILL_TIER_REQUIRED_STAGE

    for _idx, _tier in SKILL_TIER_BY_INDEX.items():
        _req = SKILL_TIER_REQUIRED_STAGE.get(_tier)
        if _req is not None:
            SINGLE_SKILL_STAGE_REQ[_idx] = _req
            DUAL_SKILL_STAGE_REQ[_idx] = _req

    for table, reqs in ((WEAPON_SKILLS, SINGLE_SKILL_STAGE_REQ), (DUAL_WEAPON_SKILLS, DUAL_SKILL_STAGE_REQ)):
        for class_key, skills in table.items():
            if class_key not in SWORD_PATH_CLASSES:
                continue
            for i, skill in enumerate(skills, start=1):
                if i in reqs:
                    skill["stage_req"] = reqs[i]


_apply_stage_reqs()


# =================================================================
# 🏫 TUYỆT KỸ LƯU PHÁI CẤP 3 (Thượng Cấp) — 5 trường phái x 3 lưu phái x 2 tầng = 30 skill.
#   Tầng 1 "Tuyệt Kỹ" (Lv.24) và tầng 2 "Bí Truyền" (Lv.30). Yêu cầu: Kiếm Thuật Thượng Cấp (stage_req=3)
#   VÀ đúng lưu phái đã chọn (school_req) — kiểm ở core/weapon_skills.py ("wrong_sword_school").
#   Mỗi skill dựng TỪ ĐẦU (không sao chép skill 10 — tránh thừa cờ true_damage/ignore_range của katana_10).
#   dmg_base = dmg_base skill 10 của trường phái x hệ số lưu phái/tầng -> giữ nguyên thứ bậc trường phái.
#   Chỉ dùng special_effects mà engine đã xử lý (multi_hit, pierce_block, ignore_evade, execute_low_hp,
#   dot, blind_debuff, stun_action, counter_stance). Đặc trưng theo nguyên tác:
#     Kiếm Thần — tốc độ + tấn công cực lực, kết liễu trong nháy mắt.
#     Thủy Thần — phòng thủ/phản đòn: hoá giải thế thủ, làm đối thủ chệch hướng, mất thăng bằng (ít tốn sức).
#                 Phản đòn THẬT qua "counter_stance" (core/personal_skill_duel.py): sau khi ra đòn vào thế phản, đòn
#                 gây dame đầu tiên nhắm vào mình bị phản lại value x dame cho kẻ tấn công (Tuyệt Kỹ 0.35, Bí Truyền 0.5).
#     Bắc Thần  — thực dụng, bất ngờ, dùng mọi thứ quanh mình: bỏ qua né, gây mù, chảy máu, dồn kẻ yếu máu.
# =================================================================
STAGE3_SKILL_MASTERY_REQS: tuple[int, int] = (24, 30)
STAGE3_SKILL_SCHOOLS: dict[str, dict] = {
    "kiem_than": {
        "dmg_mult": (1.05, 1.20), "stamina": (55, 65),
        "names": ("Kiếm Thần Trảm", "Kiếm Thần Tuyệt Thiểm"),
        "flavor": ("Một loạt nhát chém nhanh tới mức đối thủ chưa kịp dựng thế thủ thì đã trúng đòn.",
                   "Dồn toàn bộ tốc độ và ma lực vào chuỗi chém kết liễu — tấn công chính là phòng thủ tốt nhất."),
        "effects": (
            [{"type": "multi_hit", "hit_count": 3}, {"type": "pierce_block"}],
            [{"type": "multi_hit", "hit_count": 4}, {"type": "pierce_block"},
             {"type": "execute_low_hp", "threshold": 0.3, "bonus": 0.5}],
        ),
    },
    "thuy_than": {
        "dmg_mult": (0.95, 1.05), "stamina": (45, 55),
        "names": ("Thủy Thần Phản Lưu", "Thủy Thần Minh Kính"),
        "flavor": ("Mượn chính lực đánh của đối thủ để hoá giải thế thủ, làm họ chệch hướng và sẵn sàng phản đòn.",
                   "Lấy nhu thắng cương: đỡ trượt đòn của kẻ địch, khiến họ mất thăng bằng — đòn kế tiếp nhắm vào bạn sẽ bị phản ngược lại."),
        "effects": (
            [{"type": "pierce_block"}, {"type": "blind_debuff", "value": 0.25},
             {"type": "counter_stance", "value": 0.35}],
            [{"type": "pierce_block"}, {"type": "blind_debuff", "value": 0.30},
             {"type": "stun_action", "turns": 1},
             {"type": "counter_stance", "value": 0.5}],
        ),
    },
    "bac_than": {
        "dmg_mult": (1.00, 1.10), "stamina": (50, 60),
        "names": ("Bắc Thần Ứng Biến", "Bắc Thần Tuyệt Lộ"),
        "flavor": ("Hất cát, đá, bất cứ thứ gì trong tay — đòn đến từ hướng đối thủ không ngờ tới.",
                   "Không theo khuôn mẫu nào: bỏ qua mọi thế né, chảy máu kẻ địch và dồn tới khi hạ gục bằng mọi giá."),
        "effects": (
            [{"type": "ignore_evade"}, {"type": "blind_debuff", "value": 0.30}],
            [{"type": "ignore_evade"}, {"type": "blind_debuff", "value": 0.30},
             {"type": "dot", "ticks": 3},
             {"type": "execute_low_hp", "threshold": 0.35, "bonus": 0.5}],
        ),
    },
}
STAGE3_TIER_LABELS: tuple[str, str] = ("Tuyệt Kỹ", "Bí Truyền")


def _build_advanced_school_skills() -> None:
    """Thêm Tuyệt Kỹ Lưu Phái Cấp 3 vào WEAPON_SKILLS (idempotent: bỏ qua key đã có)."""
    from data.sword_path import SWORD_PATH_CLASSES, SWORD_SCHOOLS
    from data.weapons import WEAPON_CLASSES

    for class_key in SWORD_PATH_CLASSES:
        class_skills = WEAPON_SKILLS.get(class_key)
        if not class_skills:
            continue
        ref_dmg = float(class_skills[9]["dmg_base"] if len(class_skills) >= 10 else class_skills[-1]["dmg_base"])
        class_label = WEAPON_CLASSES[class_key]["display_name"].split(" (")[0]   # VD "🎌 Katana" — tên skill luôn khác nhau giữa các lớp
        existing = {sk["key"] for sk in class_skills}
        for school_key, school in SWORD_SCHOOLS.items():
            cfg = STAGE3_SKILL_SCHOOLS.get(school_key)
            if cfg is None:
                continue
            for tier in (0, 1):
                key = f"{school_key}_{class_key}_thuong_cap" if tier == 0 else f"{school_key}_{class_key}_bi_truyen"
                if key in existing:
                    continue
                mastery_req = STAGE3_SKILL_MASTERY_REQS[tier]
                WEAPON_SKILLS[class_key].append({
                    "key": key,
                    "name": f"{class_label} · {school['name']} - {cfg['names'][tier]}",
                    "description": (
                        f"{STAGE3_TIER_LABELS[tier]} của {school['name']}: {cfg['flavor'][tier]} "
                        f"(Cần Kiếm Thuật Thượng Cấp theo {school['name']} và Thông Thạo vũ khí Lv.{mastery_req}.)"
                    ),
                    "weapon_class": class_key,
                    "school_req": school_key,
                    "mastery_level_req": mastery_req,
                    "stamina_cost": cfg["stamina"][tier],
                    "dmg_base": round(ref_dmg * cfg["dmg_mult"][tier], 3),
                    "target_mode": "single",
                    "special_effects": [dict(effect) for effect in cfg["effects"][tier]],
                    "stage_req": 3,
                    "image_url": "",
                })


_build_advanced_school_skills()


def _build_saint_skills() -> None:
    """🆕 Cấp 6 (Thánh Cấp): 2 Tuyệt Kỹ Thánh Cấp/lưu phái/trường phái kiếm (xem data/sword_path_stage6.py)."""
    from data import sword_path_stage6 as s6   # import trễ: tránh phụ thuộc vòng khi nạp module.
    from data.weapons import WEAPON_CLASSES
    s6.build_saint_weapon_skills(WEAPON_SKILLS, WEAPON_CLASSES)


_build_saint_skills()


WEAPON_SKILL_CLASS_KEYS: list[str] = list(WEAPON_SKILLS.keys())

# Tra thẳng theo "key" (VD /kynang gõ đúng skill_key) — NGUỒN TRA CỨU CHÍNH mà
# core/weapon_skills.py::use_weapon_skill() và Cog dùng, KHÔNG cần biết trước class_key.
# 🆕 Gồm CẢ Skill Song Vũ Khí (DUAL_WEAPON_SKILLS) — key riêng "<class>_dual_NN" nên không
# đụng key 1 tay. Skill Song Vũ Khí mang "dual_wield": True — nơi thi triển PHẢI kiểm tra
# core/equipment.py::dual_skill_gate() (đang cầm 2 vũ khí cùng lớp) trước khi trừ Thể Lực.
WEAPON_SKILLS_BY_KEY: dict[str, dict] = {
    skill["key"]: skill
    for _skill_table in (WEAPON_SKILLS, DUAL_WEAPON_SKILLS)
    for _skills in _skill_table.values() for skill in _skills
}


def skill_deals_true_damage(skill: dict | None, weapon_item_key: str | None) -> bool:
    """💥 SÁT THƯƠNG CHUẨN = Skill có cờ "true_damage" (hiện CHỈ katana_10) VÀ người thi
    triển đang cầm món mở khoá được nó (hiện CHỈ Starforged Katana). Thiếu 1 trong 2 -> False.
    Hai điều kiện phải đồng thời đúng vì: chỉ cần Skill -> mọi Katana đều gây sát thương
    chuẩn; chỉ cần vũ khí -> mọi Skill Katana đều gây — cả hai đều sai yêu cầu "cây duy nhất"
    + "ultimate duy nhất". Truyền SKILL GỐC (WEAPON_SKILLS_BY_KEY), không phải skill_data_for_babel()."""
    from data.weapons import weapon_can_deal_true_damage  # import trễ: tránh phụ thuộc vòng.
    return bool(skill and skill.get("true_damage")) and weapon_can_deal_true_damage(weapon_item_key)


def get_class_skills(class_key: str) -> list[dict]:
    """Toàn bộ Skill (đã sắp mastery_level_req tăng dần) của 1 trường phái — 10 Skill gốc, riêng 5 trường
    phái Con Đường Kiếm Sĩ có thêm 6 Tuyệt Kỹ Lưu Phái Cấp 3 (2 tầng x 3 lưu phái) ở cuối. List rỗng nếu lạ."""
    return WEAPON_SKILLS.get(class_key, [])


def get_skill_by_key(skill_key: str) -> dict | None:
    """Tra 1 Skill Vũ Khí theo ĐÚNG key toàn cục — dùng ở /kynang (fallback SAU khi
    tra PERSONAL_SKILLS không thấy) và use_weapon_skill()."""
    return WEAPON_SKILLS_BY_KEY.get(skill_key)


def get_skill(class_key: str, skill_key: str) -> dict | None:
    """Tra 1 Skill, ĐỒNG THỜI xác nhận nó thuộc ĐÚNG `class_key` — None nếu sai lớp
    hoặc skill_key lạ (dùng khi ĐÃ biết trước lớp vũ khí, VD build danh sách theo
    lớp đang trang bị)."""
    skill = get_skill_by_key(skill_key)
    if skill is None or skill["weapon_class"] != class_key:
        return None
    return skill


def skill_stage_req(skill: dict | None) -> int:
    """Cấp Kiếm Thuật tối thiểu để dùng skill (mặc định 1 = không chặn thêm)."""
    return int((skill or {}).get("stage_req", 1))


def skill_lock_reason(skill: dict, mastery_level: int, stage: int | None = None,
                      arts: "set[str] | None" = None) -> str | None:
    """None nếu ĐƯỢC dùng; "mastery" nếu thiếu Thông Thạo; "stage" nếu thiếu Cấp Kiếm Thuật; "art" nếu thiếu Bí Kỹ
    Tối Thượng (Tuyệt Kỹ Thánh Cấp có skill["art_req"]). stage=None = bỏ qua điều kiện cấp (hành vi cũ / người chưa tham
    gia Con Đường Kiếm Sĩ). arts = tập khoá bí kỹ đã đạt 100 (core.sword_path.saint_arts_mastered); None = không kiểm
    bí kỹ (hành vi cũ — bên gọi cũ không bị đổi)."""
    if skill["mastery_level_req"] > mastery_level:
        return "mastery"
    if stage is not None and skill_stage_req(skill) > stage:
        return "stage"
    if arts is not None and skill.get("art_req") and skill["art_req"] not in arts:
        return "art"
    return None


def unlocked_skills(class_key: str, mastery_level: int, stage: int | None = None,
                    arts: "set[str] | None" = None) -> list[dict]:
    """Toàn bộ Skill của `class_key` mà `mastery_level` (và `stage`/`arts` nếu truyền) ĐÃ ĐỦ mở khoá."""
    return [s for s in get_class_skills(class_key) if skill_lock_reason(s, mastery_level, stage, arts) is None]


def next_locked_skill(class_key: str, mastery_level: int, stage: int | None = None,
                      arts: "set[str] | None" = None) -> dict | None:
    """Skill KẾ TIẾP chưa mở khoá (thiếu Thông Thạo, Cấp HOẶC Bí Kỹ) — None nếu đã mở hết."""
    locked = [s for s in get_class_skills(class_key) if skill_lock_reason(s, mastery_level, stage, arts)]
    return locked[0] if locked else None


def is_dual_skill(skill: dict | None) -> bool:
    """True nếu `skill` là Skill Song Vũ Khí (cần cầm 2 vũ khí cùng lớp)."""
    return bool(skill and skill.get("dual_wield"))


def get_dual_class_skills(class_key: str) -> list[dict]:
    """10 Skill Song Vũ Khí của 1 trường phái (mastery_level_req tăng dần) — rỗng nếu lạ."""
    return DUAL_WEAPON_SKILLS.get(class_key, [])


def unlocked_dual_skills(class_key: str, mastery_level: int, stage: int | None = None) -> list[dict]:
    return [s for s in get_dual_class_skills(class_key) if skill_lock_reason(s, mastery_level, stage) is None]


def next_locked_dual_skill(class_key: str, mastery_level: int, stage: int | None = None) -> dict | None:
    locked = [s for s in get_dual_class_skills(class_key) if skill_lock_reason(s, mastery_level, stage)]
    return locked[0] if locked else None


def skill_image_url(skill: dict) -> str | None:
    """Ảnh RIÊNG của Skill nếu đã dán, ngược lại rơi về ảnh trường phái chung
    (data/weapons.py::WEAPON_CLASS_IMAGES) — None nếu cả 2 đều trống."""
    if skill.get("image_url"):
        return skill["image_url"]
    from data.weapons import get_weapon_class_image
    return get_weapon_class_image(skill["weapon_class"])


# =================================================================
# 🔎 TRA THEO TÊN HIỂN THỊ — để `/kynang <tên>` (cogs/personal_skills.py) tra được
# Skill Vũ Khí y hệt cách nó đang tra Skill Cá Nhân qua
# data/personal_skills.py::get_skill_by_name().
# =================================================================
def _normalize_name(text: str) -> str:
    """Chuẩn hoá 1 chuỗi tên để so khớp DỄ TÍNH hơn get_skill_by_name() của
    data/personal_skills.py: bỏ hoa/thường, bỏ khoảng trắng thừa, VÀ bỏ mọi ký tự
    KHÔNG phải chữ/số (emoji đầu tên, dấu gạch nối, dấu cách) — nhờ vậy người chơi gõ
    `truong kiem khoi chieu`, `Trường Kiếm - Khởi Chiêu` hay dán nguyên cả emoji đều
    khớp về CÙNG 1 chuỗi. KHÔNG bỏ dấu tiếng Việt (gõ thiếu dấu vẫn phải gõ lại đúng
    dấu — giống hệt yêu cầu của Skill Cá Nhân)."""
    return "".join(ch for ch in text.strip().lower() if ch.isalnum())


_SKILLS_BY_NORMALIZED_NAME: dict[str, str] = {
    _normalize_name(skill["name"]): skill["key"]
    for _skill_table in (WEAPON_SKILLS, DUAL_WEAPON_SKILLS)
    for _skills in _skill_table.values() for skill in _skills
}


def get_skill_by_name(name: str) -> tuple[str, dict] | None:
    """Tra 1 Skill Vũ Khí theo TÊN HIỂN THỊ — trả về (skill_key, skill_data), None nếu
    không khớp. CÙNG CHỮ KÝ với data/personal_skills.py::get_skill_by_name() để Cog
    `/kynang` chỉ cần thêm đúng 1 dòng fallback, không phải viết luồng tra riêng."""
    key = _SKILLS_BY_NORMALIZED_NAME.get(_normalize_name(name))
    return (key, WEAPON_SKILLS_BY_KEY[key]) if key is not None else None