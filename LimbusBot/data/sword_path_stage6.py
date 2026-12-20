"""data/sword_path_stage6.py — CẤP 6 "KIẾM THUẬT THÁNH CẤP" (Hình Thái Thánh Giả / "Kiếm Thánh")

PURE PYTHON (không import discord/config). Hằng số XP của Cấp 6 nằm ở data/sword_path.py (STAGE6_*, có
fallback ở đây). File này chứa: điều kiện Thử Thánh, trụ cột RIÊNG TỪNG LƯU PHÁI, Bí Kỹ Tối Thượng (kèm ảnh),
hiệu ứng chiến đấu, Tuyệt Kỹ Thánh Cấp cho vũ khí, hệ danh hiệu tự đặt, và các hàm thuần để core gọi.

===================================================================
QUY LUẬT CỦA CẤP 6 (rút ra từ nguyên mẫu — nhân vật chỉ minh hoạ quy luật, KHÔNG thêm nhân vật)
===================================================================
1. Thánh Cấp là hàng quái vật chạm ngưỡng thần: thể chất lẫn kỹ thuật đạt độ hoàn hảo, phát huy TOÀN BỘ tinh hoa
   của lưu phái mình theo. SIÊU HIẾM: mỗi lưu phái chưa tới 5 người (SAINT_SEATS_PER_SCHOOL = 4).
2. KHÔNG CÒN GIÁO TRÌNH: từ Vương trở lên không giáo án/thầy/sư đồ nào đưa nổi bạn lên Thánh. Chỉ TỰ LUYỆN
   (STAGE6_FORCE_SELF_TRAINING), nhưng mỗi buổi tự luyện của một Kiếm Vương cho hệ số RẤT CAO
   (STAGE5_SELF_TRAIN_XP_MULT cho đoạn Cấp 5 -> 6, STAGE6_BASE_XP_PER_SESSION cho Cấp 6).
3. MỖI LƯU PHÁI LÊN THÁNH MỘT KIỂU KHÁC NHAU (trụ cột + bí kỹ riêng, xem PILLARS_S6 / SAINT_ARTS):
     Kiếm Thần: KHÔNG học thêm chiêu. Nâng Quang Tử Kiếm lên không sơ hở, Quang Tử Phản thành bản năng; tối ưu
                MPKK để chịu phản lực khi bộc phát tốc độ ánh sáng; nhãn lực + thần trí; biến thể riêng.
     Thủy Thần: Ngũ Bí Kỹ (Lưu / Khiêu Khích / Cảm Nhận Ma Lực-Sát Khí / Nhận Diện Vật Thể Di Động / Tự Động Phản
                Kích) + bí kỹ thứ 6 Bác Đoạt Kiếm Giới (ghép hai bí kỹ khó nhất). Thủy Thánh điển hình chỉ lĩnh
                ngộ ~3/6 và được nhắm sẵn cho ghế Thần.
     Bắc Thần : thực dụng tổng lực: Phản Trọng Lực Kiếm, Kiếm Phổ Quang, Ẩn Mình Bóng Tối, Tứ Chi Độc Lập,
                Nối Cơ & Mượn Lực; ứng biến mọi vũ khí/địa hình, đấu một mình chống nhiều người.
4. THỬ THÁNH: lên Thánh = (đủ Vương Đạo + Dã Tính + Hợp Lưu + Thiên Phú Thiên Tài trở lên: lấy từ s5.saint_trial_blockers)
   + ĐIỀU KIỆN BÍ KỸ RIÊNG TỪNG LƯU PHÁI (SAINT_ENTRY_RULES: Kiếm Thần cần Quang Tử Kiếm; Thủy Thần cần 3/5 Ngũ Bí Kỹ;
   Bắc Thần cần 3/5 bí kỹ; bí kỹ tích từ CẤP 5 bằng tự luyện) + tự tay hạ (KO, tay đôi PvP thật) một Vương "giống y hệt mình ở mọi lưu phái" (đã học đủ 3 lưu phái) hoặc một Thánh.
   Còn phải còn ghế trống của lưu phái.
5. DANH VỊ KHÔNG PHẢI SỨC MẠNH: người đủ sức Thánh vẫn có thể TỪ CHỐI danh hiệu (saint_title_declined) — sức mạnh
   vẫn là Thánh, chỉ là không hiện/không nhận hư danh.
6. DANH HIỆU: Hồn Thư hiện "<Môn phái> Kiếm Thánh" (vd "Thủy Thần Lưu Kiếm Thánh"), TRỘI HƠN Kiếm Siêu/Kiếm Vương. Từ Cấp 5
   người chơi còn tự đặt DANH HIỆU RIÊNG hiện TRÊN dòng Chức Nghiệp: <từ khoá> + <Thủy/Thủy Vương/Thủy Thánh...> + <tên>.

===================================================================
DỮ LIỆU LƯU THÊM (cần vá core/storage.py::_load_sword_class + bản ghi người chơi — xem patch kèm theo)
===================================================================
record["classes"][class_key] thêm:
    "log6"                  : {pillar_cấp_6 của lưu phái: công sức}
    "arts6"                 : {art_key: 0..100}                 — độ lĩnh ngộ từng Bí Kỹ Tối Thượng
    "arts6_signs_seen"      : list[str]                         — id dấu hiệu đã hiện ("art:mốc")
    "saint_path"            : "saint_trial" | None
    "saint_trial_wins"      : list[int]                         — user_id đối thủ đã hạ trong Thử Thánh
    "saint_trial_lost_at"   : float | None
    "saint_title_declined"  : bool
record[người chơi] thêm:
    "sword_title"           : {"keyword": str, "name": str} | None
    "title_keywords_found"  : list[str]                         — khoá TITLE_KEYWORDS loại "found" đã lục được
Khi lên Cấp 6: stage=6, xp=0, log..log5 giữ nguyên, log6 rỗng, da_tinh/hop_luu GIỮ NGUYÊN (core thôi tụt Dã Tính).

===================================================================
CÁCH core/sword_path.py DÙNG
===================================================================
  Cấp 5 (đoạn lên Thánh): xp_gain *= s6.STAGE5_SELF_TRAIN_XP_MULT (nguồn luôn là self); mỗi buổi gọi thêm
      s6.add_art_progress(cs, school, talent, effort_shares_S5)   # tự đổi khoá trụ Cấp 5 -> Cấp 6, tích chậm hơn x0.5
      và seed_arts(cs) một lần khi lên Cấp 5 (Thủy Siêu hoàn hảo Lưu -> bí kỹ 'luu' có sẵn).
  Mỗi buổi Cấp 6 (nguồn LUÔN self; effort_shares theo s6.pillars_for(school); ideal = s6.ideal_for(school)):
      gain  = s6.STAGE6_BASE_XP_PER_SESSION x training_multiplier(ideal) ...
      res   = s6.add_art_progress(cs, school_key, talent_key, effort_shares)  # {"gains":..,"mastered":[..]}
      signs = s6.new_art_signs(cs)                                            # -> story frame (và append cs["arts6_signs_seen"])
  Thử Thánh (đấu tay đôi PvP thật, KO):
      s6.record_saint_trial_win(winner_cs, loser_id, loser_cs, winner_talent=..., ko=True)
      s6.record_saint_trial_loss(loser_cs, time.time())            # chỉ khi loser chưa là Thánh
      if s6.can_saint_promote(winner_cs, talent, saints_in_school): s6.apply_saint_promotion(winner_cs)
  Chiến đấu: s6.saint_combat_modifiers(cs) CỘNG THÊM vào stage3 + s5.king_combat_modifiers (is_king đã True với Cấp 6).
  Hồn Thư: dòng Chức Nghiệp = s4.hon_thu_title(school, s6.shown_stage(cs)); dòng Danh Hiệu (trên Chức Nghiệp) =
           s6.compose_custom_title(rec.get("sword_title"), school, stage, ...).
  Skill vũ khí: cuối data/weapon_skills.py gọi s6.build_saint_weapon_skills(WEAPON_SKILLS, WEAPON_CLASSES);
           gate thêm: skill["art_req"] phải nằm trong s6.mastered_arts(cs).
"""
from __future__ import annotations

import re
import unicodedata

from data import sword_path as sp
from data import sword_path_stage3 as s3
from data import sword_path_stage4 as s4
from data import sword_path_stage5 as s5

STAGE = 6

# ===================================================================
# ⚙️ XP / TỰ LUYỆN (hệ số CAO vì đã là Kiếm Vương). Nguồn chỉnh duy nhất: data/sword_path.py (nếu có STAGE6_*).
# ===================================================================
STAGE6_XP_REQUIRED = float(getattr(sp, "STAGE6_XP_REQUIRED", 19800.0))        # = 2 x Cấp 5; ~1980 buổi ở tốc độ gốc
STAGE6_BASE_XP_PER_SESSION = float(getattr(sp, "STAGE6_BASE_XP_PER_SESSION", 10.0))   # Cấp 3/4/5 = 3.0
STAGE6_MASTERY_EXP_PER_SESSION = int(getattr(sp, "STAGE6_MASTERY_EXP_PER_SESSION", 42))  # Cấp 5 = 36
STAGE5_SELF_TRAIN_XP_MULT = 3.0   # nhân XP/buổi Cấp 5 (3.0 -> 9.0): con đường duy nhất lên Thánh là tự luyện hệ số cao
STAGE6_TEACHERS: dict[str, dict] = {}
STAGE6_TEACHER_KEYS: list[str] = []
STAGE6_FORCE_SELF_TRAINING = True   # core: Cấp 5/6 bỏ qua source npc/player, luôn tự luyện (như s5.STAGE5_FORCE_SELF_TRAINING)

# ===================================================================
# 🏷️ DANH HIỆU CHÍNH THỨC (Hồn Thư) + TÊN GỌI TẮT THEO CẤP
# ===================================================================
SAINT_TITLE = "Kiếm Thánh"
SCHOOL_TITLES_S6: dict[str, str] = {"kiem_than": "Kiếm Thánh", "thuy_than": "Thủy Thánh", "bac_than": "Bắc Thánh"}
_LEVEL_TITLES: dict[int, dict[str, str]] = {4: s4.SCHOOL_TITLES, 5: s5.SCHOOL_TITLES_S5, 6: SCHOOL_TITLES_S6}


def school_level_title(school_key: str | None, stage: int) -> str | None:
    """'Thủy Siêu' / 'Thủy Vương' / 'Thủy Thánh' theo cấp (dùng cấp gần nhất <= stage). Dưới Cấp 4 -> None."""
    known = [s for s in _LEVEL_TITLES if s <= stage]
    if not known:
        return None
    table = _LEVEL_TITLES[max(known)]
    return table.get(school_key or "") or next(iter(table.values()))


# ===================================================================
# 🧱 TRỤ CỘT CẤP 6 — MỖI LƯU PHÁI MỘT BỘ RIÊNG (5 trụ/lưu phái, hướng đúng tổng = 1, ẨN)
# ===================================================================
PILLARS_S6: dict[str, dict[str, dict[str, str]]] = {
    "kiem_than": {
        "toi_uu_mpkk":   {"name": "Tối Ưu MPKK",        "hint": "biến thân thể thành cỗ máy chịu nổi phản lực khi bộc phát tốc độ ánh sáng"},
        "nhan_luc":      {"name": "Nhãn Lực & Thần Trí", "hint": "nhìn thấu chuyển động của kẻ cũng dùng nhát chém nhanh như ánh sáng"},
        "quang_tu_kiem": {"name": "Quang Tử Kiếm",      "hint": "mài một nhát chém tới độ không còn sơ hở"},
        "quang_tu_phan": {"name": "Quang Tử Phản",      "hint": "chặt đứt đòn địch trước khi nó đạt tốc độ tối đa — thành bản năng"},
        "bien_the":      {"name": "Biến Thể Riêng",     "hint": "pha thể thuật, cắn xé, bộ pháp hoang dại vào kiếm — dấu ấn của chính mình"},
    },
    "thuy_than": {
        "luu":               {"name": "Lưu",                        "hint": "hoà nhịp vào quỹ đạo đòn địch, mượn quán tính của nó để gạt đi"},
        "khieu_khich":       {"name": "Khiêu Khích",                "hint": "dùng tư thế, nhịp kiếm và sát khí ép địch mất kiên nhẫn mà lao vào bẫy"},
        "cam_nhan":          {"name": "Cảm Nhận Ma Lực / Sát Khí",  "hint": "đọc dòng chảy đấu khí và ma pháp, đỡ được cả đòn từ điểm mù"},
        "quet_vat_the":      {"name": "Nhận Diện Vật Thể Di Động",  "hint": "biến vùng quanh mình thành vùng quét: thứ gì động là bị phát hiện"},
        "tu_dong_phan_kich": {"name": "Tự Động Phản Kích",          "hint": "để thân thể tự phản đòn đa hướng, nhanh hơn cả ý nghĩ"},
    },
    "bac_than": {
        "mpkk_day":  {"name": "Mật Độ MPKK",          "hint": "dồn ma lực dày đặc tới mức trọng lượng thôi còn ý nghĩa"},
        "tri_ao":    {"name": "Thủ Đoạn & Ảo Ảnh",    "hint": "hỏa mù, lưu ảnh, giả chết, nuốt tiếng động — thắng bằng mọi giá"},
        "tu_chi":    {"name": "Tứ Chi Độc Lập",       "hint": "tay chân mỗi bộ phận một việc, không phân tâm"},
        "noi_co":    {"name": "Nối Cơ & Mượn Lực",    "hint": "nắn xương nối cơ ngay giữa trận, vết thương chí mạng cũng không dừng được kiếm"},
        "ung_bien":  {"name": "Ứng Biến & Đám Đông",  "hint": "đọc địa hình, biến kẻ địch thành lá chắn của nhau, một mình chống nhiều người"},
    },
}
SCHOOL_IDEALS_S6: dict[str, dict[str, float]] = {
    "kiem_than": {"toi_uu_mpkk": 0.20, "nhan_luc": 0.20, "quang_tu_kiem": 0.30, "quang_tu_phan": 0.20, "bien_the": 0.10},
    "thuy_than": {"luu": 0.25, "khieu_khich": 0.15, "cam_nhan": 0.20, "quet_vat_the": 0.20, "tu_dong_phan_kich": 0.20},
    "bac_than":  {"mpkk_day": 0.20, "tri_ao": 0.25, "tu_chi": 0.20, "noi_co": 0.15, "ung_bien": 0.20},
}
MEAN_PILLAR_SHARE = 0.2   # 5 trụ/lưu phái


def pillars_for(school_key: str | None) -> dict[str, dict[str, str]]:
    return PILLARS_S6.get(school_key or "", PILLARS_S6[sp.DEFAULT_SWORD_SCHOOL])


def pillar_keys_for(school_key: str | None) -> list[str]:
    return list(pillars_for(school_key))


def ideal_for(school_key: str | None) -> dict[str, float]:
    return SCHOOL_IDEALS_S6.get(school_key or "", SCHOOL_IDEALS_S6[sp.DEFAULT_SWORD_SCHOOL])


# ===================================================================
# 🌟 BÍ KỸ TỐI THƯỢNG (SAINT_ARTS) — mỗi lưu phái một bộ; lĩnh ngộ 0..100 bằng tự luyện
#   pillar   : trụ cột chính nuôi bí kỹ;  support: {trụ khác: trọng số} cũng góp phần
#   requires : bí kỹ tiên quyết phải đạt 100 mới bắt đầu tích;  gain_mult: độ khó (<1 = khó)
#   effects  : cộng thêm khi lĩnh ngộ (nhân mastery/100); khoá khớp stage3_combat_modifiers
#   flags    : cờ cho core chiến đấu đọc khi bí kỹ ĐÃ đạt 100
#   seed     : (field trong cs, ngưỡng) -> tặng sẵn 100 nếu đã đạt từ cấp trước (Lưu của Thủy Siêu)
#   image_url: ĐỂ TRỐNG "" — dán tay sau (không bịa link); dùng art_image_url()
# ===================================================================
SAINT_ARTS: dict[str, dict[str, dict]] = {
    "kiem_than": {
        "vo_am_thai_dao": {
            "name": "Vô Âm Thái Đao", "en": "Longsword of Silence",
            "description": "Chém nhanh tới mức không còn tiếng động — phiên bản thấp hơn của Quang Tử Kiếm, bậc thang bắt buộc.",
            "pillar": "quang_tu_kiem", "support": {"toi_uu_mpkk": 0.3}, "requires": (),
            "effects": {"speed_mult": 0.03}, "flags": ("silent_slash",), "image_url": "",
        },
        "quang_tu_kiem": {
            "name": "Quang Tử Kiếm", "en": "Longsword of Light",
            "description": "Tốc độ chém vượt âm thanh, tiệm cận ánh sáng. Ở Thánh Cấp phải đạt độ hoàn hảo không sơ hở.",
            "pillar": "quang_tu_kiem", "support": {"toi_uu_mpkk": 0.5}, "requires": ("vo_am_thai_dao",),
            "effects": {"damage_mult": 0.10, "speed_mult": 0.05}, "flags": ("light_slash_flawless",), "image_url": "",
        },
        "quang_tu_phan": {
            "name": "Quang Tử Phản", "en": "Light Reversal",
            "description": "Chặt gãy tay địch trước khi đòn của họ đạt tốc độ tối đa — bài toán sinh tồn của mọi Kiếm Thần Lưu.",
            "pillar": "quang_tu_phan", "support": {"nhan_luc": 0.5}, "requires": (),
            "effects": {"counter_mult": 0.15, "speed_mult": 0.03}, "flags": ("pre_empt_counter",), "image_url": "",
        },
    },
    "thuy_than": {
        "luu": {
            "name": "Lưu", "en": "Flow",
            "description": "Bí kỹ gốc rễ: hoà nhịp vào quỹ đạo đòn địch, gạt chệch hướng rồi phản đòn chí mạng.",
            "pillar": "luu", "support": {}, "requires": (),
            "seed": ("luu_mastery", 100.0),
            "effects": {"counter_mult": 0.05}, "flags": ("flow",), "image_url": "",
        },
        "khieu_khich": {
            "name": "Khiêu Khích", "en": "Provocation",
            "description": "Điều khiển tâm lý bằng tư thế, nhịp kiếm và sát khí, ép địch lao vào bẫy phản công.",
            "pillar": "khieu_khich", "support": {}, "requires": (),
            "effects": {"counter_mult": 0.05}, "flags": ("provoke",), "image_url": "",
        },
        "cam_nhan": {
            "name": "Cảm Nhận Ma Lực / Sát Khí", "en": "Mana & Killing Intent Sense",
            "description": "Đọc dòng chảy đấu khí và ma pháp; đỡ hoặc chệch hướng cả ma pháp tốc độ cao lẫn đòn đánh lén từ điểm mù.",
            "pillar": "cam_nhan", "support": {}, "requires": (),
            "effects": {"speed_mult": 0.03}, "flags": ("sense_aura", "anti_blindside"), "image_url": "",
        },
        "quet_vat_the": {
            "name": "Nhận Diện Vật Thể Di Động", "en": "Moving Object Detection",
            "description": "Biến vùng quanh kiếm sĩ thành vùng quét nhạy cảm: sinh vật, vũ khí, ma pháp nào bước vào đều bị phát hiện.",
            "pillar": "quet_vat_the", "support": {"cam_nhan": 0.3}, "requires": (), "gain_mult": 0.7,
            "effects": {"speed_mult": 0.03}, "flags": ("scan_zone",), "image_url": "",
        },
        "tu_dong_phan_kich": {
            "name": "Tự Động Phản Kích Tuyệt Đối", "en": "Absolute Auto-Counter",
            "description": "Cơ thể tự xuất đòn phản công đa hướng với tốc độ không thể né. Kết hợp với vùng quét sẽ thành tuyệt kỹ thứ sáu.",
            "pillar": "tu_dong_phan_kich", "support": {"luu": 0.3}, "requires": (), "gain_mult": 0.7,
            "effects": {"counter_mult": 0.15}, "flags": ("auto_counter",), "image_url": "",
        },
        "bac_doat_kiem_gioi": {
            "name": "Bác Đoạt Kiếm Giới", "en": "Deprivation Sword Kingdom",
            "description": "Bí kỹ thứ sáu: vùng quét + tự động phản kích. Thứ gì bước vào tầm đều bị chém trả từ bốn phương tám hướng.",
            "pillar": "tu_dong_phan_kich", "support": {"quet_vat_the": 1.0}, "requires": ("quet_vat_the", "tu_dong_phan_kich"),
            "gain_mult": 0.5,
            "effects": {"counter_mult": 0.30}, "flags": ("deprivation_kingdom", "auto_counter_omni"), "image_url": "",
        },
    },
    "bac_than": {
        "phan_trong_luc": {
            "name": "Phản Trọng Lực Kiếm", "en": "Anti-Gravity Sword",
            "description": "Đảo ngược hoặc giảm trọng lực lên người và vũ khí: đại kiếm nhẹ như lá, quỹ đạo tấn công trái mọi quy luật vật lý.",
            "pillar": "mpkk_day", "support": {"ung_bien": 0.3}, "requires": (), "gain_mult": 0.8,
            "effects": {"speed_mult": 0.05, "stamina_cost_mult": -0.03}, "flags": ("anti_gravity", "aerial_move"), "image_url": "",
        },
        "kiem_pho_quang": {
            "name": "Kiếm Phổ Quang", "en": "Fluorescent Coat",
            "description": "Trang phục đổi màu theo ánh sáng kết hợp bộ pháp tạo lưu ảnh quang học: địch thấy một chỗ, người đã ở chỗ khác.",
            "pillar": "tri_ao", "support": {}, "requires": (),
            "effects": {"speed_mult": 0.04}, "flags": ("afterimage",), "image_url": "",
        },
        "an_minh_bong_toi": {
            "name": "Ẩn Mình Trong Bóng Tối", "en": "Shadow Concealment",
            "description": "Triệt tiêu đấu khí và tiếng động trong bóng tối, hoá thành bóng ma để ám sát — thứ Kiếm Thần/Thủy Thần ghét vì không thể đọc.",
            "pillar": "tri_ao", "support": {"ung_bien": 0.3}, "requires": (),
            "effects": {"damage_mult": 0.04}, "flags": ("suppress_aura", "ambush"), "image_url": "",
        },
        "tu_chi_doc_lap": {
            "name": "Tứ Chi Độc Lập", "en": "Independent Limbs Control",
            "description": "Tay chân mỗi bộ phận một mục đích cùng lúc: đấu kiếm, móc ám khí, giữ thăng bằng, đá cát — như đấu với 2-3 người.",
            "pillar": "tu_chi", "support": {}, "requires": (),
            "effects": {"combo_mult": 0.10}, "flags": ("independent_limbs",), "image_url": "",
        },
        "noi_co_muon_luc": {
            "name": "Thuật Nối Cơ và Mượn Lực", "en": "Flesh & Bone Realignment",
            "description": "Cưỡng ép khớp xương vào lại, thắt chặt thớ cơ ngay giữa trận; dùng chính cánh tay gãy để tung đòn phản bất ngờ.",
            "pillar": "noi_co", "support": {"mpkk_day": 0.3}, "requires": (),
            "effects": {"stamina_cost_mult": -0.05}, "flags": ("ignore_broken_limb", "realign_bone"), "image_url": "",
        },
    },
}

ART_MASTERY_MAX = 100.0
ART_BASE_PER_SESSION = 0.03          # ~2000 buổi tập trung 3 trụ để chạm 100 (Bình Thường); Quái Kiệt ~1000
ART_TALENT_EXPONENT = 0.6
# ---- ĐIỀU KIỆN BÍ KỸ ĐỂ ĐƯỢC THỬ THÁNH (mỗi lưu phái một kiểu; bí kỹ tích từ Cấp 5) ----
#   count_from: chỉ đếm các bí kỹ trong tập này;  min_count: số bí kỹ tối thiểu;  must_have: bắt buộc có
SAINT_ENTRY_RULES: dict[str, dict] = {
    # Kiếm Thần: không cần nhiều chiêu — phải nâng Quang Tử Kiếm (kéo theo Vô Âm Thái Đao) tới hoàn hảo.
    "kiem_than": {"min_count": 2, "must_have": ("vo_am_thai_dao", "quang_tu_kiem"), "count_from": None},
    # Thủy Thần: luật môn phái — nắm ít nhất 3/5 Ngũ Bí Kỹ (Bác Đoạt Kiếm Giới là bí kỹ thứ 6, KHÔNG tính để vào).
    "thuy_than": {"min_count": 3, "must_have": ("luu",),
                  "count_from": ("luu", "khieu_khich", "cam_nhan", "quet_vat_the", "tu_dong_phan_kich")},
    # Bắc Thần: thực dụng, không có bí kỹ bắt buộc — chỉ cần làm chủ đủ nhiều thủ đoạn (3/5).
    "bac_than":  {"min_count": 3, "must_have": (), "count_from": None},
}
# Cấp 5 chưa là Thánh nên tích bí kỹ chậm hơn (nhân vào art_gain). Khoá trụ Cấp 5 -> trụ Cấp 6 cùng lưu phái (1-1).
ART_STAGE5_MULT = 0.5
S5_TO_S6_PILLARS: dict[str, dict[str, str]] = {
    "kiem_than": {"tuyet_ky": "quang_tu_kiem", "sinh_tu": "quang_tu_phan", "da_tinh": "toi_uu_mpkk",
                  "ung_bien": "nhan_luc", "hop_luu": "bien_the"},
    "thuy_than": {"tuyet_ky": "luu", "ung_bien": "khieu_khich", "hop_luu": "cam_nhan",
                  "da_tinh": "quet_vat_the", "sinh_tu": "tu_dong_phan_kich"},
    "bac_than":  {"tuyet_ky": "mpkk_day", "hop_luu": "tri_ao", "da_tinh": "tu_chi",
                  "sinh_tu": "noi_co", "ung_bien": "ung_bien"},
}
# Tối thiểu để là "đỉnh Thánh Cấp" (⚙️ tiền đề Cấp 7 — bản nháp; Thủy: Isolte ~3/6, luật Ngũ Bí Kỹ 3/5).
PEAK_RULES: dict[str, dict] = {
    "kiem_than": {"min_count": 3, "must_have": ("quang_tu_kiem", "quang_tu_phan")},          # thêm Quang Tử Phản bản năng
    "thuy_than": {"min_count": 4, "must_have": ("luu", "bac_doat_kiem_gioi")},               # hợp nhất vùng quét + phản kích
    "bac_than":  {"min_count": 5, "must_have": ()},                                          # đủ cả 5 thủ đoạn
}
ART_SIGNS: list[tuple[int, str]] = [
    (40, "Có những khoảnh khắc {name} tự đến với bạn — rồi lặng đi, như chờ bạn đủ tư cách."),
    (80, "{name} không còn là thứ bạn nghĩ tới. Nó là thứ thân thể bạn đã quyết định, trước cả khi bạn biết."),
]
ART_MASTERED_TEXT = "Bạn chợt nhận ra mình đã không còn học {name} nữa — bạn đã là {name}."


def arts_for(school_key: str | None) -> dict[str, dict]:
    return SAINT_ARTS.get(school_key or "", SAINT_ARTS[sp.DEFAULT_SWORD_SCHOOL])


def art_image_url(art: dict | None) -> str | None:
    """Ảnh của bí kỹ nếu đã dán; trống -> None (caller tự rơi về ảnh lưu phái/vũ khí)."""
    return (art or {}).get("image_url") or None


def _talent_mult(talent_key: str | None) -> float:
    return sp.TALENTS.get(talent_key or sp.DEFAULT_TALENT, sp.TALENTS[sp.DEFAULT_TALENT])["mult"]


def _norm_shares(effort_shares: dict[str, float] | None) -> dict[str, float] | None:
    total = sum(v for v in (effort_shares or {}).values() if v and v > 0)
    if total <= 0:
        return None
    return {k: v / total for k, v in effort_shares.items() if v and v > 0}


def art_gain(art: dict, talent_key: str | None, effort_shares: dict[str, float] | None = None) -> float:
    """Lĩnh ngộ bí kỹ cộng thêm sau 1 buổi (rải đều 5 trụ -> hệ số 1; dồn vào trụ của bí kỹ -> nhanh hơn)."""
    sh = _norm_shares(effort_shares)
    if sh is None:
        factor = 1.0
    else:
        share = sh.get(art["pillar"], 0.0) + sum(w * sh.get(p, 0.0) for p, w in (art.get("support") or {}).items())
        factor = share / MEAN_PILLAR_SHARE
    return ART_BASE_PER_SESSION * _talent_mult(talent_key) ** ART_TALENT_EXPONENT * factor * float(art.get("gain_mult", 1.0))


def seed_arts(cs: dict) -> None:
    """Tặng sẵn bí kỹ đã đạt từ cấp trước (Thủy Siêu đã hoàn hảo Lưu -> bí kỹ 'luu' = 100)."""
    arts = cs.setdefault("arts6", {})
    for key, art in arts_for(cs.get("school")).items():
        seed = art.get("seed")
        if seed and float(cs.get(seed[0], 0.0)) >= seed[1]:
            arts[key] = ART_MASTERY_MAX


def add_art_progress(cs: dict, school_key: str | None, talent_key: str | None,
                     effort_shares: dict[str, float] | None = None) -> dict:
    """Cộng lĩnh ngộ cho mọi bí kỹ của lưu phái đang theo (bỏ qua bí kỹ đã 100 hoặc chưa đủ tiên quyết).
    Trả {'gains': {key: +x}, 'mastered': [key vừa chạm 100]}."""
    arts = cs.setdefault("arts6", {})
    gains: dict[str, float] = {}
    mastered: list[str] = []
    mult = 1.0
    if int(cs.get("stage", 0)) == 5:      # đang là Vương: đổi khoá trụ Cấp 5 -> Cấp 6 và tích chậm hơn
        mapping = S5_TO_S6_PILLARS.get(school_key or "", {})
        effort_shares = {mapping[k]: v for k, v in (effort_shares or {}).items() if k in mapping} or None
        mult = ART_STAGE5_MULT
    for key, art in arts_for(school_key).items():
        cur = float(arts.get(key, 0.0))
        if cur >= ART_MASTERY_MAX:
            continue
        if not all(float(arts.get(r, 0.0)) >= ART_MASTERY_MAX for r in art.get("requires", ())):
            continue
        new = min(ART_MASTERY_MAX, cur + art_gain(art, talent_key, effort_shares) * mult)
        arts[key] = new
        gains[key] = new - cur
        if new >= ART_MASTERY_MAX:
            mastered.append(key)
    return {"gains": gains, "mastered": mastered}


def mastered_arts(cs: dict | None) -> set[str]:
    return {k for k, v in ((cs or {}).get("arts6") or {}).items() if float(v) >= ART_MASTERY_MAX}


def new_art_signs(cs: dict) -> list[tuple[str, str]]:
    """[(id 'art:mốc', câu)] mới vượt mốc; caller append id vào cs['arts6_signs_seen']. Chạm 100 -> id 'art:100'."""
    seen = set(cs.get("arts6_signs_seen") or ())
    out: list[tuple[str, str]] = []
    for key, art in arts_for(cs.get("school")).items():
        val = float((cs.get("arts6") or {}).get(key, 0.0))
        for mark, text in ART_SIGNS:
            sid = f"{key}:{mark}"
            if val >= mark and sid not in seen and val < ART_MASTERY_MAX:
                out.append((sid, text.format(name=art["name"])))
        sid = f"{key}:100"
        if val >= ART_MASTERY_MAX and sid not in seen and not art.get("seed"):
            out.append((sid, ART_MASTERED_TEXT.format(name=art["name"])))
    return out


def active_flags(cs: dict | None) -> set[str]:
    """Cờ chiến đấu của các bí kỹ ĐÃ đạt 100 (core đọc: 'auto_counter', 'anti_gravity', ...). Chưa Cấp 6 -> rỗng."""
    if not cs or int(cs.get("stage", 0)) < STAGE:
        return set()
    done = mastered_arts(cs)
    return {f for k, a in arts_for(cs.get("school")).items() if k in done for f in a.get("flags", ())}


def entry_rule_met(cs: dict) -> bool:
    """Đủ bí kỹ theo luật lên Thánh RIÊNG của lưu phái hiện tại (SAINT_ENTRY_RULES)."""
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    rule = SAINT_ENTRY_RULES.get(school, {"min_count": 1, "must_have": (), "count_from": None})
    pool = set(rule.get("count_from") or arts_for(school))
    done = mastered_arts(cs) & pool
    return len(done) >= rule["min_count"] and set(rule["must_have"]) <= mastered_arts(cs)


def peak_rule_met(cs: dict) -> bool:
    rule = PEAK_RULES.get(cs.get("school") or sp.DEFAULT_SWORD_SCHOOL, {"min_count": 1, "must_have": ()})
    done = mastered_arts(cs) & set(arts_for(cs.get("school")))
    return len(done) >= rule["min_count"] and set(rule["must_have"]) <= done


# ===================================================================
# ⚔️ THỬ THÁNH — đường lên Thánh DUY NHẤT (kẻ thắng có tất cả, như Tranh Danh nhưng khắt khe hơn)
# ===================================================================
SAINT_SEATS_PER_SCHOOL: int | None = 4        # "mỗi lưu phái chưa tới 5 người". None = không giới hạn
SAINT_TRIAL_WINS_REQUIRED = 1
SAINT_TRIAL_KO_ONLY = True                    # đầu hàng KHÔNG tính
SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS = 60.0   # nặng hơn Tranh Danh (30)
SAINT_TRIAL_OPPONENT_MIN_STAGE = s5.SAINT_DUEL_OPPONENT_MIN_STAGE   # 5
# ⚠️ Chống thông đồng / tài khoản phụ: chỉ tính đối thủ KHÁC NHAU (user_id), core chỉ gọi khi đấu tay đôi PvP thật.


def stage5_xp_full(cs: dict) -> bool:
    return s5.stage5_xp_full(cs)


def stage6_xp_full(cs: dict) -> bool:
    return float(cs.get("xp", 0.0)) >= STAGE6_XP_REQUIRED


def is_saint(cs: dict | None) -> bool:
    return bool(cs) and int(cs.get("stage", 0)) >= STAGE


def saint_seat_available(current_saints_in_school: int) -> bool:
    return SAINT_SEATS_PER_SCHOOL is None or current_saints_in_school < SAINT_SEATS_PER_SCHOOL


def saint_trial_blockers(cs: dict, talent_key: str | None, saints_in_school: int | None = None) -> list[str]:
    """Điều kiện CÒN THIẾU: 'stage' | 'xp' | 'da_tinh' | 'hop_luu' | 'talent' | 'arts' | 'seat'. Rỗng = đủ tư cách thách đấu.
    (Chỉ để core dựng gợi ý mơ hồ — KHÔNG hiện số.)"""
    out = list(s5.saint_trial_blockers(cs, talent_key))
    if not out and not entry_rule_met(cs):
        out.append("arts")
    if not out and saints_in_school is not None and not saint_seat_available(saints_in_school):
        out.append("seat")
    return out


def is_saint_candidate(cs: dict | None, talent_key: str | None, saints_in_school: int | None = None) -> bool:
    return bool(cs) and not saint_trial_blockers(cs, talent_key, saints_in_school)


def is_valid_saint_trial_opponent(cs: dict | None) -> bool:
    """Một Thánh, hoặc một Vương đã học ĐỦ mọi lưu phái ('giống y hệt mình ở mọi lưu phái')."""
    if not cs:
        return False
    stage = int(cs.get("stage", 0))
    if stage >= STAGE:
        return True
    if stage < SAINT_TRIAL_OPPONENT_MIN_STAGE:
        return False
    return (not s5.SAINT_OPPONENT_MUST_KNOW_ALL_SCHOOLS) or set(sp.SWORD_SCHOOL_KEYS) <= s5.known_schools(cs)


def can_challenge_saint(cs: dict, talent_key: str | None, now: float, saints_in_school: int | None = None,
                        cooldown: float = SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS) -> bool:
    if not is_saint_candidate(cs, talent_key, saints_in_school):
        return False
    lost = cs.get("saint_trial_lost_at")
    return lost is None or (now - float(lost)) >= cooldown


def record_saint_trial_win(winner_cs: dict, loser_id: int, loser_cs: dict | None, *,
                           winner_talent: str | None, ko: bool = True) -> bool:
    """Ghi 1 trận Thử Thánh thắng. True nếu vừa ghi thêm. Winner phải đủ tư cách (bỏ qua ghế); loser phải là
    Vương đủ lưu phái / Thánh, CHƯA được tính; chỉ KO thật."""
    if SAINT_TRIAL_KO_ONLY and not ko:
        return False
    if not is_saint_candidate(winner_cs, winner_talent) or not is_valid_saint_trial_opponent(loser_cs):
        return False
    wins = winner_cs.setdefault("saint_trial_wins", [])
    if loser_id in wins:
        return False
    wins.append(loser_id)
    return True


def record_saint_trial_loss(cs: dict, now: float) -> None:
    """Người thua (ứng viên) bị cooldown. Thánh đương nhiệm thua thì KHÔNG mất gì."""
    if not is_saint(cs):
        cs["saint_trial_lost_at"] = float(now)


def can_saint_promote(cs: dict, talent_key: str | None, saints_in_school: int | None = None) -> bool:
    return (is_saint_candidate(cs, talent_key, saints_in_school)
            and len(set(cs.get("saint_trial_wins") or ())) >= SAINT_TRIAL_WINS_REQUIRED)


def apply_saint_promotion(cs: dict) -> None:
    """stage=6, xp=0, log6 rỗng, seed bí kỹ. KHÔNG đụng log cũ / da_tinh / hop_luu / qtt_awakened."""
    cs["stage"] = 6
    cs["xp"] = 0.0
    cs.setdefault("log6", {})
    cs["saint_path"] = "saint_trial"
    cs["saint_trial_lost_at"] = None
    seed_arts(cs)   # bí kỹ đã tích từ Cấp 5 được GIỮ NGUYÊN


def is_stuck_at_peak_s6(cs: dict) -> bool:
    """Đủ Thánh Đạo (XP) nhưng chưa đủ bí kỹ = 'đỉnh Thánh Cấp' (tiền đề Cấp 7, ⚙️ bản nháp)."""
    return cs.get("stage") == STAGE and stage6_xp_full(cs) and not peak_rule_met(cs)


def saint_peak_ready(cs: dict) -> bool:
    return cs.get("stage") == STAGE and stage6_xp_full(cs) and peak_rule_met(cs)


# ===================================================================
# 🙈 TỪ CHỐI DANH HIỆU (đủ sức Thánh nhưng chê hư danh)
# ===================================================================
def shown_stage(cs: dict | None) -> int:
    """Cấp dùng để HIỂN THỊ danh hiệu: Thánh đã từ chối danh hiệu -> hiện như Cấp 5. Sức mạnh KHÔNG đổi."""
    stage = int((cs or {}).get("stage", 1))
    return 5 if stage >= STAGE and (cs or {}).get("saint_title_declined") else stage


def set_title_declined(cs: dict, declined: bool = True) -> bool:
    if not is_saint(cs):
        return False
    cs["saint_title_declined"] = bool(declined)
    return True


# ===================================================================
# ⚡ HIỆU ỨNG THÁNH CẤP TRONG CHIẾN ĐẤU (CỘNG THÊM lên stage3 + s5.king_combat_modifiers; khoá khớp core)
# ===================================================================
SAINT_BASE_TRAITS: dict[str, float] = {"damage_mult": 0.06, "speed_mult": 0.06}
SCHOOL_TRAITS_S6: dict[str, dict[str, float]] = {     # đạt tối đa khi XP Cấp 6 đầy; mỗi lưu phái chỉ cộng đúng thứ nguyên tác gắn với nó
    "kiem_than": {"damage_mult": 0.08, "speed_mult": 0.06},
    "thuy_than": {"speed_mult": 0.06, "counter_mult": 0.30},    # core nhớ kẹp s3.COUNTER_MULT_MAX / COUNTER_VALUE_MAX
    "bac_than":  {"stamina_cost_mult": -0.10, "combo_mult": 0.08},
}
# Gợi ý cho core (không bắt buộc): Tối Ưu MPKK của Kiếm Thánh giảm hao mana của MPKK/QTT.
SAINT_MPKK_DRAIN_MULT = 0.7


def _merge(dst: dict[str, float], src: dict[str, float], scale: float = 1.0) -> None:
    for k, v in src.items():
        dst[k] = dst.get(k, 0.0) + v * scale


def saint_combat_modifiers(cs: dict | None) -> dict[str, float]:
    """Chưa Cấp 6 -> {}. Gồm SAINT_BASE_TRAITS + đặc trưng lưu phái x tiến độ Thánh Đạo + hiệu ứng từng bí kỹ x lĩnh ngộ."""
    if not is_saint(cs):
        return {}
    mods: dict[str, float] = {}
    _merge(mods, SAINT_BASE_TRAITS)
    progress = max(0.0, min(1.0, float(cs.get("xp", 0.0)) / STAGE6_XP_REQUIRED)) if STAGE6_XP_REQUIRED > 0 else 1.0
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    _merge(mods, SCHOOL_TRAITS_S6.get(school, {}), progress)
    arts = cs.get("arts6") or {}
    for key, art in arts_for(school).items():
        _merge(mods, art.get("effects", {}), max(0.0, min(1.0, float(arts.get(key, 0.0)) / ART_MASTERY_MAX)))
    return mods


# ===================================================================
# 🗡️ TUYỆT KỸ THÁNH CẤP CỦA VŨ KHÍ (2 skill/lưu phái/trường phái vũ khí = 30 skill). Cắm vào WEAPON_SKILLS.
#   Mỗi skill đòi: stage_req=6, school_req (đúng lưu phái), art_req (bí kỹ phải đã đạt 100 — core gate).
#   Chỉ dùng special_effects engine đã xử lý: multi_hit, pierce_block, ignore_evade, execute_low_hp, dot,
#   blind_debuff, stun_action, counter_stance.
# ===================================================================
SAINT_SKILL_MASTERY_REQ = 30
SAINT_TIER_LABEL = "Tuyệt Kỹ Thánh Cấp"
SAINT_SKILLS: dict[str, list[dict]] = {
    "kiem_than": [
        {"art": "quang_tu_kiem", "name": "Quang Tử Kiếm", "dmg_mult": 1.45, "stamina": 75, "ignore_range": True,
         "flavor": "Một nhát chém nhanh hơn ánh sáng, không sơ hở — chưa kịp thấy kiếm thì đã bị chém.",
         "effects": [{"type": "pierce_block"}, {"type": "ignore_evade"},
                     {"type": "execute_low_hp", "threshold": 0.4, "bonus": 0.75}]},
        {"art": "quang_tu_phan", "name": "Quang Tử Phản", "dmg_mult": 1.15, "stamina": 60, "ignore_range": False,
         "flavor": "Chặt gãy đòn địch trước khi nó đạt tốc độ tối đa; kẻ tấn công kế tiếp tự nhận lại nhát chém.",
         "effects": [{"type": "pierce_block"}, {"type": "stun_action", "turns": 1},
                     {"type": "counter_stance", "value": 0.7}]},
    ],
    "thuy_than": [
        {"art": "tu_dong_phan_kich", "name": "Tự Động Phản Kích Tuyệt Đối", "dmg_mult": 1.00, "stamina": 55, "ignore_range": False,
         "flavor": "Thân thể tự phản đòn nhanh hơn ý nghĩ: kẻ ra tay trước là kẻ nhận đòn trước.",
         "effects": [{"type": "pierce_block"}, {"type": "blind_debuff", "value": 0.35},
                     {"type": "stun_action", "turns": 1}, {"type": "counter_stance", "value": 0.75}]},
        {"art": "bac_doat_kiem_gioi", "name": "Bác Đoạt Kiếm Giới", "dmg_mult": 1.30, "stamina": 70, "ignore_range": False,
         "flavor": "Vùng quét khép lại: mọi thứ chuyển động bước vào tầm đều bị chém trả từ bốn phương tám hướng.",
         "effects": [{"type": "multi_hit", "hit_count": 4}, {"type": "ignore_evade"}, {"type": "pierce_block"},
                     {"type": "counter_stance", "value": 0.8}]},
    ],
    "bac_than": [
        {"art": "phan_trong_luc", "name": "Phản Trọng Lực Kiếm", "dmg_mult": 1.30, "stamina": 70, "ignore_range": False,
         "flavor": "Nhẹ như lá, đổi hướng giữa không trung trái mọi quy luật — đối thủ mất phương hướng trước khi mất máu.",
         "effects": [{"type": "multi_hit", "hit_count": 5}, {"type": "ignore_evade"},
                     {"type": "blind_debuff", "value": 0.35}]},
        {"art": "kiem_pho_quang", "name": "Kiếm Phổ Quang", "dmg_mult": 1.20, "stamina": 65, "ignore_range": False,
         "flavor": "Lưu ảnh quang học đánh lừa mắt: địch chém vào bóng, còn thật thì đã ở sau lưng.",
         "effects": [{"type": "ignore_evade"}, {"type": "blind_debuff", "value": 0.5}, {"type": "dot", "ticks": 4},
                     {"type": "execute_low_hp", "threshold": 0.4, "bonus": 0.6}]},
    ],
}


def build_saint_weapon_skills(weapon_skills: dict[str, list[dict]], weapon_classes: dict[str, dict]) -> None:
    """Thêm Tuyệt Kỹ Thánh Cấp vào WEAPON_SKILLS (idempotent). Gọi MỘT LẦN ngay sau _build_advanced_school_skills()
    ở data/weapon_skills.py (trước khi dựng WEAPON_SKILLS_BY_KEY)."""
    for class_key in sp.SWORD_PATH_CLASSES:
        class_skills = weapon_skills.get(class_key)
        if not class_skills:
            continue
        ref_dmg = float(class_skills[9]["dmg_base"] if len(class_skills) >= 10 else class_skills[-1]["dmg_base"])
        class_label = weapon_classes[class_key]["display_name"].split(" (")[0]
        existing = {sk["key"] for sk in class_skills}
        for school_key, specs in SAINT_SKILLS.items():
            school_name = sp.SWORD_SCHOOLS[school_key]["name"]
            for n, spec in enumerate(specs, start=1):
                key = f"{school_key}_{class_key}_thanh_{n}"
                if key in existing:
                    continue
                skill = {
                    "key": key,
                    "name": f"{class_label} · {school_name} - {spec['name']}",
                    "description": (f"{SAINT_TIER_LABEL} của {school_name}: {spec['flavor']} "
                                   f"(Cần Kiếm Thuật Thánh Cấp theo {school_name}, đã lĩnh ngộ bí kỹ {spec['name']} "
                                   f"và Thông Thạo vũ khí Lv.{SAINT_SKILL_MASTERY_REQ}.)"),
                    "weapon_class": class_key,
                    "school_req": school_key,
                    "art_req": spec["art"],
                    "mastery_level_req": SAINT_SKILL_MASTERY_REQ,
                    "stamina_cost": spec["stamina"],
                    "dmg_base": round(ref_dmg * spec["dmg_mult"], 3),
                    "target_mode": "single",
                    "special_effects": [dict(e) for e in spec["effects"]],
                    "stage_req": STAGE,
                    "image_url": art_image_url(arts_for(school_key).get(spec["art"])) or "",
                }
                if spec.get("ignore_range"):
                    skill["range"] = "ranged"
                    skill["ignore_range"] = True
                class_skills.append(skill)


# ===================================================================
# 🏅 ĐẶC QUYỀN XÃ HỘI (cờ data — hệ khác tự đọc)
# ===================================================================
STAGE_QUALIFICATIONS: dict[int, tuple[str, ...]] = {
    6: ("sword_saint_title", "title_declinable", "god_successor_candidate"),
}

# ===================================================================
# 🏷️ DANH HIỆU TỰ ĐẶT (từ Cấp 5) — "<từ khoá> <Thủy / Thủy Vương / Thủy Thánh> <tên>" -> "Cuồng Thủy Vương Ren"
#   Hiện TRÊN dòng Chức Nghiệp trong Hồn Thư. Từ khoá: chọn trong TITLE_KEYWORDS (đã mở khoá) HOẶC tự gõ.
#   Phần cấp (Vương/Thánh) lấy theo cấp ĐANG HIỂN THỊ của lưu phái, người chơi KHÔNG sửa được -> không giả cấp.
# ===================================================================
CUSTOM_TITLE_MIN_STAGE = 5
TITLE_KEYWORD_MAX_LEN = 12
TITLE_NAME_MAX_LEN = 16
# unlock: "default" = ai cũng có | "found" = phải lục được (title_keywords_found) | ("da_tinh"|"hop_luu", ngưỡng)
TITLE_KEYWORDS: dict[str, dict] = {
    "phong":   {"text": "Phong",   "unlock": "default"},
    "han":     {"text": "Hàn",     "unlock": "default"},
    "liet":    {"text": "Liệt",    "unlock": "default"},
    "tinh":    {"text": "Tinh",    "unlock": "default"},
    "tuyet":   {"text": "Tuyệt",   "unlock": "default"},
    "cuong":   {"text": "Cuồng",   "unlock": ("da_tinh", 70.0)},
    "huyet":   {"text": "Huyết",   "unlock": "found"},
    "ma":      {"text": "Ma",      "unlock": "found"},
    "anh":     {"text": "Ảnh",     "unlock": "found"},
    "ngao":    {"text": "Ngạo",    "unlock": "found"},
    "vo_song": {"text": "Vô Song", "unlock": "found"},
    "bat_bai": {"text": "Bất Bại", "unlock": "found"},
    "doc_co":  {"text": "Độc Cô",  "unlock": "found"},
}
# Từ tự gõ KHÔNG được chứa từ cấp bậc/lưu phái (chống giả danh Thánh/Vương/Thần hay "Thủy Thủy Vương"). ⚙️ thêm từ cấm tuỳ server.
RESERVED_TITLE_WORDS: frozenset[str] = frozenset({
    "thần", "thánh", "vương", "đế", "siêu", "kiếm", "thủy", "bắc", "lưu", "phái", "admin", "mod", "owner", "bot",
})
_WORDS_RE = re.compile(r"^[^\W_]+(?: [^\W_]+)*$", re.UNICODE)


def _clean_text(text: str | None) -> str:
    return " ".join(unicodedata.normalize("NFC", text or "").split())


def sanitize_title_keyword(text: str | None, allow_empty: bool = False) -> tuple[str | None, str | None]:
    """(từ khoá đã chuẩn hoá, None) hoặc (None, lý do). Tối đa 2 từ, chỉ chữ, không chứa từ cấm.
    allow_empty=True: để trống là hợp lệ -> trả ("", None) = không dùng từ khoá (danh hiệu gốc 'Thủy Vương <tên>')."""
    t = _clean_text(text)
    if not t:
        return ("", None) if allow_empty else (None, "Từ khoá không được để trống.")
    if len(t) > TITLE_KEYWORD_MAX_LEN:
        return None, f"Từ khoá tối đa {TITLE_KEYWORD_MAX_LEN} ký tự."
    words = t.split(" ")
    if len(words) > 2 or not all(w.isalpha() for w in words):
        return None, "Từ khoá chỉ gồm 1-2 từ, chỉ chứa chữ cái."
    if any(w.lower() in RESERVED_TITLE_WORDS for w in words):
        return None, "Từ khoá không được trùng từ cấp bậc/lưu phái."
    return " ".join(w[:1].upper() + w[1:].lower() for w in words), None


def sanitize_title_name(text: str | None) -> tuple[str | None, str | None]:
    t = _clean_text(text)
    if not t:
        return None, "Tên không được để trống."
    if len(t) > TITLE_NAME_MAX_LEN:
        return None, f"Tên tối đa {TITLE_NAME_MAX_LEN} ký tự."
    if not _WORDS_RE.match(t):
        return None, "Tên chỉ gồm chữ và số, không ký tự đặc biệt."
    return t, None


def keyword_unlocked(kw_key: str, cs: dict | None, found: list[str] | None) -> bool:
    kw = TITLE_KEYWORDS.get(kw_key)
    if not kw:
        return False
    rule = kw["unlock"]
    if rule == "default":
        return True
    if rule == "found":
        return kw_key in set(found or ())
    stat, need = rule
    return float((cs or {}).get(stat, 0.0)) >= need


def unlocked_keywords(cs: dict | None, found: list[str] | None) -> dict[str, str]:
    return {k: v["text"] for k, v in TITLE_KEYWORDS.items() if keyword_unlocked(k, cs, found)}


def can_set_custom_title(cs: dict | None) -> bool:
    return bool(cs) and int(cs.get("stage", 0)) >= CUSTOM_TITLE_MIN_STAGE


def build_custom_title(school_key: str | None, stage: int, keyword: str, name: str) -> str | None:
    """'Cuồng Thủy Vương Ren'. Dưới Cấp 5 -> None."""
    if stage < CUSTOM_TITLE_MIN_STAGE:
        return None
    level = school_level_title(school_key, stage)
    return " ".join(p for p in (keyword, level, name) if p) if level else None


def compose_custom_title(saved: dict | None, school_key: str | None, stage: int) -> str | None:
    """Dòng 'Danh Hiệu' cho Hồn Thư từ rec['sword_title'] ({'keyword','name'}). Truyền stage = shown_stage(cs)."""
    if not saved:
        return None
    return build_custom_title(school_key, stage, saved.get("keyword", ""), saved.get("name", ""))


def default_title(school_key: str | None, stage: int) -> str | None:
    """Danh hiệu GỐC tính từ dữ liệu: 'Thủy Vương' / 'Thủy Thánh'... (None nếu dưới Cấp 4). Không lưu, luôn tính lại."""
    return school_level_title(school_key, stage)


def set_sword_title(rec: dict, cs: dict | None, keyword: str | None, name: str | None) -> tuple[bool, str | None]:
    """Đặt danh hiệu tự đặt vào rec['sword_title']. Từ khoá có thể để trống (-> 'Thủy Vương Ren').
    Trả (True, None) hoặc (False, lý do). Chưa đủ Cấp 5 -> từ chối."""
    if not can_set_custom_title(cs):
        return False, f"Cần đạt Cấp {CUSTOM_TITLE_MIN_STAGE} (Kiếm Vương) trở lên."
    kw, err = sanitize_title_keyword(keyword, allow_empty=True)
    if err:
        return False, err
    nm, err = sanitize_title_name(name)
    if err:
        return False, err
    rec["sword_title"] = {"keyword": kw or "", "name": nm}
    return True, None


def clear_title_keyword(rec: dict) -> bool:
    """Gỡ riêng từ khoá, GIỮ tên: 'Cuồng Thủy Vương Ren' -> 'Thủy Vương Ren'. False nếu chưa có danh hiệu."""
    saved = rec.get("sword_title")
    if not saved:
        return False
    saved["keyword"] = ""
    return True


def clear_custom_title(rec: dict) -> bool:
    """Gỡ HẲN danh hiệu tự đặt (sword_title=None). Hồn Thư tự quay về dòng Chức Nghiệp gốc ('<Môn phái> Kiếm Vương')."""
    had = bool(rec.get("sword_title"))
    rec["sword_title"] = None
    return had
