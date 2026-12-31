"""data/sin_affinity.py

Bảng "Sin Affinity" (Wrath/Lust/Sloth/Gluttony/Gloom/Pride/Envy) THEO TỪNG SKILL —
dùng cho cơ chế Sin Resonance (core/coinflip.py::sin_resonance_offense_level_bonus()):
nối Skill LIÊN TIẾP cùng 1 hệ Tội Lỗi từ 3 lần trở lên -> tăng Offense Level, gián
tiếp cộng Power Coin.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/sinners.py, data/identity_tiers.py.

===================================================================
NGUỒN — 2 NHÓM, PHÂN BIỆT RÕ (đúng chuẩn dự án: KHÔNG bịa số liệu giả làm như thật,
xem cách data/identity_tiers.py trích nguồn wiki.gg/prydwen.gg hoặc ghi rõ GIẢ ĐỊNH):
===================================================================
1. ✅ VERIFIED — id LÀ chính 1 E.G.O/Identity THẬT của Limbus Company, tra được Sin
   Affinity thật trên limbuscompany.wiki.gg / prydwen.gg:
       - "solemn lament"  -> E.G.O "Solemn Lament" (Yi Sang) = GLOOM Affinity HE E.G.O
         (wiki.gg: "Solemn Lament is a Gloom Affinity HE E.G.O for Yi Sang") — áp cho
         CẢ 2 Skill trong bot (E.G.O chỉ có 1 Affinity chung, không tách theo Skill).
       - "ardor blossom"  -> E.G.O "Ardor Blossom Star" (Faust) = WRATH Affinity HE
         E.G.O (wiki.gg: "Ardor Blossom Star is a Wrath Affinity HE E.G.O for Faust")
         — áp cho CẢ 2 Skill trong bot, cùng lý do trên.
       - "priest" -> "The Priest of La Manchaland" Gregor, 3 Affinity xác nhận qua
         prydwen.gg (Gluttony x3 / Pride x2 / Lust x1), khớp ĐÚNG tên Skill thật:
         Skill 1 "Sacrifice for the Family" = GLUTTONY, Skill 2 "Suffocating Guilt" =
         PRIDE. Skill 3 "The Unforgivable Sin" KHÔNG thấy ghi rõ nhãn Affinity trong
         kết quả tra cứu — suy luận theo loại trừ (Identity chỉ có đúng 3 Affinity,
         2 Skill đầu đã dùng Gluttony/Pride) = LUST, nhưng đây là SUY LUẬN chứ không
         phải trích trực tiếp — đánh dấu (suy luận) bên dưới.
       - "ryoshu blade" -> "Blade of the House of Spiders" Ryōshū, xác nhận qua
         prydwen.gg: Skill 1 "Tripleslash" = LUST, Skill 2 "Slay the Heavens - Tiansha"
         = WRATH. 5 Skill còn lại (Inevitable Termination, Tripleslash - Echoshear,
         Rend Space, Rend Space - Echoshear, Rend Space - String Connection) KHÔNG tra
         được nhãn cụ thể trong lần tra này — để trống (None), KHÔNG đoán bừa.

2. ⚠️ GIẢ ĐỊNH / CHƯA CÓ — id custom re-skin KHÔNG khớp tên Skill thật của Limbus
   Company (talisman, butler, contempt awe, heishou pack adept, shi faust) hoặc id
   khớp Identity thật nhưng KHÔNG tra đủ per-skill trong lần tra này (sancho — xác
   nhận được 3 Affinity CỦA CẢ Identity "The Manager of La Manchaland" Don Quixote là
   Sloth/Wrath/Lust qua wiki.gg, nhưng KHÔNG khớp được đúng Skill nào ứng với Affinity
   nào vì 2/3 tên Skill trong bot không trùng tên Skill thật đã tra được) -> để None
   (KHÔNG tính vào Sin Resonance) cho tới khi bạn xác nhận/bổ sung, GIỐNG hệt cách
   data/identity_tiers.py::get_identity_tier() trả None cho id chưa xếp hạng thay vì
   đoán bừa.
   3 id KHÔNG thuộc 12 Sinner (the black silence, the index nursefather - rien,
   angelica — xem data/sinners.py) CỐ Ý không có mặt trong bảng này, giống cách chúng
   bị loại khỏi IDENTITY_TO_SINNER.
"""

# (id_key, skill_name) -> sin_key (1 trong 7: "wrath","lust","sloth","gluttony","gloom",
# "pride","envy"). Skill KHÔNG có mặt ở đây -> get_sin_affinity() trả None (Sin
# Resonance không tính streak cho lượt đó, xem core/coinflip.py).
SKILL_SIN_AFFINITY: dict[tuple[str, str], str] = {
    # ✅ VERIFIED — Solemn Lament = Gloom Affinity HE E.G.O nguyên khối (wiki.gg).
    ("solemn lament", "Solemn Lament for the Living"): "gloom",
    ("solemn lament", "Goodbye Now, A Sorrow In You"): "gloom",

    # ✅ VERIFIED — Ardor Blossom Star = Wrath Affinity HE E.G.O nguyên khối (wiki.gg).
    ("ardor blossom", "E.G.O - A.B.S. Activation"): "wrath",
    ("ardor blossom", "Drawn by Flame"): "wrath",

    # ✅ VERIFIED per-skill — The Priest of La Manchaland Gregor (prydwen.gg).
    ("priest", "Sacrifice for the Family"): "gluttony",
    ("priest", "Suffocating Guilt"): "pride",
    ("priest", "The Unforgivable Sin"): "lust",  # (suy luận loại trừ, xem docstring)

    # ✅ VERIFIED per-skill (2/7) — Blade of the House of Spiders Ryōshū (prydwen.gg).
    ("ryoshu blade", "Tripleslash"): "lust",
    ("ryoshu blade", "Slay the Heavens - Tiansha"): "wrath",
    # "Inevitable Termination", "Tripleslash - Echoshear", "Rend Space",
    # "Rend Space - Echoshear", "Rend Space - String Connection" -> CHƯA tra được,
    # cố ý KHÔNG có mặt (None), xem docstring đầu file.

    # ✅ per-skill (icon Sin cạnh tên Skill, limbuscompany.wiki.gg) — Rodion (HoS Thumb Nursefather).
    ("the thumb nursefather - rodion", "Colpi di Taglio"): "pride",
    ("the thumb nursefather - rodion", "Sezionatura di Coniglio"): "lust",
    ("the thumb nursefather - rodion", "I'll Gladly Blast a Hole Through Ya"): "sloth",
    ("the thumb nursefather - rodion", "Sezionatura di Cervo"): "sloth",
    ("the thumb nursefather - rodion", "Sezionatura di Elefante"): "wrath",
    ("the thumb nursefather - rodion", "Disposal"): "wrath",

    # ⚠️ Mọi id/Skill khác (heishou pack adept, talisman, butler, contempt awe, sancho,
    # shi faust) CHƯA có data verified/khớp Skill thật -> cố ý để trống, KHÔNG đoán.
    # Thêm entry vào đây khi có nguồn thật (trích link wiki.gg/prydwen.gg trong comment,
    # giống các dòng ở trên) — get_sin_affinity() tự đọc, không cần sửa gì thêm.
}


# Vergilius: mọi Skill là Wrath (wiki)
from data import vergilius_kit
SKILL_SIN_AFFINITY.update({(vergilius_kit.KEY, n): "wrath" for n in vergilius_kit.SKILLS})


def get_sin_affinity(id_key: str, skill_name: str) -> str | None:
    """Sin Affinity THẬT của 1 Skill cụ thể, None nếu chưa có data verified (xem
    docstring đầu file) — nơi gọi (core/coinflip.py wiring ở Bước 2/3) tự coi None là
    "không tính vào Sin Resonance streak", KHÔNG coi là lỗi."""
    return SKILL_SIN_AFFINITY.get((id_key, skill_name))
