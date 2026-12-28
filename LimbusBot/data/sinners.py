"""data/sinners.py

Ánh xạ mỗi Identity (id_key trong data/identities.py -> IDENTITY_DB) về ĐÚNG
Sinner (1 trong 12 Sinner gốc của Limbus Company) sở hữu E.G.O đó — dùng để gộp
Mảnh Vỡ (Shard) theo Sinner thay vì theo từng id/costume riêng lẻ.

Nhiều id có thể cùng chung 1 Sinner (VD "ardor blossom" và "heishou pack mao branch adept - faust"
đều là costume của Faust) -> Mảnh Vỡ của cả hai PHẢI dồn chung vào 1 ví Faust
duy nhất, KHÔNG tách riêng theo tên id.

Id nào KHÔNG có mặt trong IDENTITY_TO_SINNER (VD "the black silence" — Roland/
Angelica, Library of Ruina) nghĩa là KHÔNG thuộc dàn 12 Sinner -> không sinh
Mảnh Vỡ Sinner nào khi roll trúng.

Ánh xạ dưới đây lấy từ chính tên file ảnh E.G.O trong data/assets.py (mỗi
E.G.O trong game gốc chỉ thuộc về ĐÚNG 1 Sinner):
    - Solemn Lament            -> Yi Sang       (Solemn_Lament_Yi_Sang_Full_Uptied)
    - Ardor Blossom            -> Faust         (Ardor_Blossom_Star_Faust_Full_Uptied)
    - Heishou Pack Adept       -> Faust         (Heishou_Pack_-_Mao_Branch_Adept_Faust_Skill_1)
    - Shi Faust                -> Faust         (Shi_Assoc._East_Section_3_Faust_Idle_Animation)
    - Talisman                 -> Sinclair      (Red_Sheet_Sinclair_Full_Uptied)
    - Butler                   -> Outis         (Wuthering_Heights_Chief_Butler_Outis_Full_Uptied)
    - Contempt AWE             -> Ryōshū        (Contempt,_Awe_Ryōshū_Full_Uptied)
    - Priest                   -> Gregor        (The_Priest_of_La_Manchaland_Gregor_Full_Uptied)
    - Sancho                   -> Don Quixote   (The_Manager_of_La_Manchaland_Don_Quixote_Full_Uptied)
    - Ryōshū Blade (HoS)       -> Ryōshū        (verified qua limbuscompany.wiki.gg +
      prydwen.gg: "Blade of the House of Spiders Ryōshū" là 1 Identity gacha 3-Star
      THẬT của Limbus Company, Season 7, phát hành 14/5/2026, thuộc CHÍNH Sinner
      Ryōshū — KHÔNG PHẢI nhân vật/boss Library of Ruina như ghi chú cũ từng nhầm.
      Việc bot xếp nó "boss-tier" (WAW, hạn chế /equip) là QUYẾT ĐỊNH CÂN BẰNG riêng
      của bot vì độ mạnh (xem data/identity_tiers.py,
      cogs/identity.py::RESTRICTED_IDENTITY_KEYS) — KHÔNG liên quan gì tới Library of
      Ruina. 2 id THẬT SỰ thuộc Library of Ruina, ngoài 12 Sinner, là "the black
      silence" và "angelica".
"""

# 12 Sinner gốc của Limbus Company — dùng làm danh sách "chính thức" đầy đủ, kể
# cả Sinner nào CHƯA có id đại diện trong bot (Meursault, Hong Lu, Heathcliff,
# Ishmael, Rodion) -> sau này thêm id mới thuộc về họ chỉ cần bổ sung vào
# IDENTITY_TO_SINNER bên dưới, KHÔNG cần sửa danh sách này.
ALL_SINNERS = [
    "yi sang", "faust", "don quixote", "ryoshu", "meursault",
    "hong lu", "heathcliff", "ishmael", "rodion", "sinclair",
    "outis", "gregor",
]

# Tên hiển thị đẹp (giữ dấu gốc) cho từng sinner_key -> dùng khi build embed,
# KHÔNG dùng .title() trực tiếp vì sẽ ra sai chính tả với "Ryōshū".
SINNER_DISPLAY_NAMES: dict[str, str] = {
    "yi sang": "Yi Sang",
    "faust": "Faust",
    "don quixote": "Don Quixote",
    "ryoshu": "Ryōshū",
    "meursault": "Meursault",
    "hong lu": "Hong Lu",
    "heathcliff": "Heathcliff",
    "ishmael": "Ishmael",
    "rodion": "Rodion",
    "sinclair": "Sinclair",
    "outis": "Outis",
    "gregor": "Gregor",
}

# id_key (IDENTITY_DB) -> sinner_key (ALL_SINNERS). CHỈ khai báo id NÀO thực sự
# thuộc về 1 Sinner; id không thuộc 12 Sinner (boss, NPC ngoài Limbus Company...)
# thì KHÔNG xuất hiện ở đây -> get_sinner_for_identity() sẽ trả None cho id đó.
IDENTITY_TO_SINNER: dict[str, str] = {
    "solemn lament": "yi sang",
    "ardor blossom": "faust",
    "heishou pack mao branch adept - faust": "faust",
    "shi faust": "faust",
    "talisman": "sinclair",
    "butler": "outis",
    "contempt awe": "ryoshu",
    "priest": "gregor",
    "sancho": "don quixote",
    "the thumb nursefather - rodion": "rodion",  # Identity 3-Star THẬT của Sinner Rodion (Season 7)
    "ryoshu blade": "ryoshu",  # "Blade of the House of Spiders Ryōshū" — Identity gacha
    # THẬT của Sinner Ryōshū (Season 7, verified limbuscompany.wiki.gg + prydwen.gg),
    # KHÔNG PHẢI Library of Ruina — xem docstring đầu file. Trước bản sửa này bị BỎ SÓT
    # khỏi dict, khiến get_sinner_for_identity() trả None sai, và Mảnh Vỡ roll trúng id
    # này (nếu có qua banner sau này) sẽ không dồn đúng vào ví Ryōshū.
    # "the index nursefather - rien" và "the black silence" cố ý KHÔNG có mặt
    # vì không phải 1 trong 12 Sinner của Limbus Company.
}


def get_sinner_for_identity(id_key: str | None) -> str | None:
    """Trả về sinner_key sở hữu id_key, hoặc None nếu id_key không tồn tại/không
    thuộc Sinner nào (VD None, hoặc "the black silence")."""
    if id_key is None:
        return None
    return IDENTITY_TO_SINNER.get(id_key)


def sinner_display_name(sinner_key: str | None) -> str:
    """Tên hiển thị đẹp (giữ dấu) cho sinner_key. Fallback .title() nếu lỡ gặp
    sinner_key lạ chưa có trong SINNER_DISPLAY_NAMES (không nên xảy ra)."""
    if sinner_key is None:
        return "???"
    return SINNER_DISPLAY_NAMES.get(sinner_key, sinner_key.title())