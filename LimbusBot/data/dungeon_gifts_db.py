"""data/dungeon_gifts_db.py

Database E.G.O Gift dùng cho Dungeon — bản MỞ RỘNG, đối chiếu trực tiếp với
https://limbuscompany.wiki.gg/wiki/List_of_E.G.O_Gifts (mục "General E.G.O
Gifts", Mirror Dungeon — trang có 150+ gift, mục Themed/EXTREME/Cursed nằm
phía sau CHƯA lấy được do vượt giới hạn 1 lần fetch, xem ghi chú cuối file).

⚠️ VẪN LÀ BẢN QUY ĐỔI, KHÔNG PHẢI PORT 1:1: game gốc dùng hệ Affinity (7 tội)
+ Coin Power/Clash Power/Charge/Poise/SP — bot KHÔNG có các hệ này, chỉ có
status_effects.py (Burn/Bleed/Poison/Rupture/Tremor/Sink/Power/Heal/Fragile/
Follow-Up) + HP/MaxHP/Hardblood + damage_types.py (Slash/Pierce/Blunt — hệ
NÀY bot đã có sẵn nên nhóm gift "hệ vũ khí" bên dưới quy đổi khá sát bản gốc).

⚠️⚠️ QUAN TRỌNG — core/dungeon_gift_engine.py::GIFT_HOOKS CHƯA ĐƯỢC CẬP NHẬT
THEO FILE NÀY (file đó chưa được upload trong phiên làm việc, mình không có
để sửa cùng lúc). Toàn bộ gift_key bên dưới là MỚI/ĐÃ ĐỔI so với bản cũ — nếu
GIFT_HOOKS chưa viết hook khớp key thì Gift chỉ hiện tên/mô tả, KHÔNG có tác
dụng thật trong trận. Upload core/dungeon_gift_engine.py (và core/status_
effects.py để biết đúng API áp effect) ở lượt sau để mình viết GIFT_HOOKS
khớp danh sách này.

Cấu trúc mỗi entry:
    key: {
        "name": tên hiển thị (giữ ĐÚNG tên gốc tiếng Anh, khớp wiki),
        "emoji": icon ngắn cho embed,
        "rarity": "common" | "rare" | "epic" | "legendary",
        "cost": chi phí hiển thị THẬT theo wiki (tham khảo, KHÔNG trừ tiền),
        "desc": mô tả ngắn (tiếng Việt, đã quy đổi engine hiện có của bot),
    }
"""

DUNGEON_GIFTS: dict[str, dict] = {
    # =============================================================
    # COMMON (Tier I gốc, cost ~140-165)
    # =============================================================
    "moth_perversion": {
        "name": "🦋 Ardor Blossom Moth Perversion", "emoji": "🦋", "rarity": "common", "cost": 157,
        "desc": "Hạ gục 1 Quái bằng Skill, người vừa hạ gục +1 stack Power ở đầu lượt kế tiếp.",
    },
    "ashes_to_ashes": {
        "name": "🔥 Ashes to Ashes", "emoji": "🔥", "rarity": "common", "cost": 148,
        "desc": "Đầu trận: nếu MỌI Quái đều đang dính Thiêu Đốt (Burn), cộng thêm 2 Burn cho tất cả.",
    },
    "phlebotomy_pack": {
        "name": "🩹 Phlebotomy Pack", "emoji": "🩹", "rarity": "common", "cost": 142,
        "desc": "Đánh trúng Quái bằng Skill, hồi 12.5% lượng HP đã mất (tối đa 1 lần/người/lượt).",
    },
    "talisman_bundle": {
        "name": "🎗️ Talisman Bundle", "emoji": "🎗️", "rarity": "common", "cost": 143,
        "desc": "Gây ≥12 sát thương bằng Skill lên Quái, cộng 2 Rách Da (Rupture); nếu là Skill hệ Chém (Slash), cộng 4 Rupture thay vào.",
    },
    "green_spirit": {
        "name": "🐸 Green Spirit", "emoji": "🐸", "rarity": "common", "cost": 146,
        "desc": "Đánh trúng Quái CHƯA Choáng bằng Skill, rải ngẫu nhiên tổng 4 Chấn Động (Tremor) lên toàn bộ Quái.",
    },
    "crown_of_roses": {
        "name": "🌹 Crown of Roses", "emoji": "🌹", "rarity": "common", "cost": 144,
        "desc": "Đầu lượt, cộng 4 Rách Da (Rupture) lên 1 Quái ngẫu nhiên.",
    },
    "prejudice": {
        "name": "🕸️ Prejudice", "emoji": "🕸️", "rarity": "common", "cost": 152,
        "desc": "Đầu trận, người ít HP nhất trong đội hồi ngay 15% Max HP.",
    },
    "voodoo_doll": {
        "name": "🪆 Voodoo Doll", "emoji": "🪆", "rarity": "common", "cost": 149,
        "desc": "Đầu lượt, gây 3 sát thương cố định lên toàn bộ Quái; Quái nào ≤33% HP còn bị giảm nhẹ ATK trong lượt đó.",
    },
    "bloody_gadget": {
        "name": "🎲 Bloody Gadget", "emoji": "🎲", "rarity": "common", "cost": 163,
        "desc": "Đầu lượt, +Tăng Sát Thương cho 1 người ngẫu nhiên trong đội (ưu tiên người có Skill gây Bleed).",
    },
    "blue_zippo_lighter": {
        "name": "🔥 Blue Zippo Lighter", "emoji": "🔥", "rarity": "common", "cost": 163,
        "desc": "Đầu lượt, cả đội +1 stack Power.",
    },
    "sticky_muck": {
        "name": "🟢 Sticky Muck", "emoji": "🟢", "rarity": "common", "cost": 156,
        "desc": "Trúng Skill hệ Đâm (Pierce) lên Quái, gây 2 Giảm Phòng Thủ tạm thời.",
    },
    "layered_bandages": {
        "name": "🩹 Layered Bandages", "emoji": "🩹", "rarity": "common", "cost": 150,
        "desc": "Cuối lượt, người ít HP nhất trong số đang dính Chảy Máu (Bleed) hồi 5% Max HP.",
    },
    "arrested_hymn": {
        "name": "🩸 Arrested Hymn", "emoji": "🩸", "rarity": "common", "cost": 149,
        "desc": "Đầu trận, nếu toàn bộ Quái đều dính Chảy Máu (Bleed), cả đội +tốc lượt sau.",
    },
    "tangled_bundle": {
        "name": "🩸 Tangled Bundle", "emoji": "🩸", "rarity": "common", "cost": 159,
        "desc": "Người nhanh nhất đội gây Skill trúng Quái đang dính Bleed, +12.5% sát thương.",
    },
    "eldtree_snare": {
        "name": "🌫️ Eldtree Snare", "emoji": "🌫️", "rarity": "common", "cost": 145,
        "desc": "Skill gây Chìm Đắm (Sink) lên Quái, +5% sát thương thêm (Skill ít Coin +10% thay vào).",
    },
    "overused_whetstone": {
        "name": "⚔️ Overused Whetstone", "emoji": "⚔️", "rarity": "common", "cost": 148,
        "desc": "Skill hệ Chém (Slash) +Power theo số Skill Chém đang sở hữu (tối đa +3).",
    },
    "carpenters_nail": {
        "name": "🔩 Carpenter's Nail", "emoji": "🔩", "rarity": "common", "cost": 151,
        "desc": "Sở hữu từ 2 Skill hệ Đâm (Pierce) trở lên, đầu lượt +Tăng Sát Thương Pierce.",
    },
    "burial_curse": {
        "name": "⚰️ Burial Curse", "emoji": "⚰️", "rarity": "common", "cost": 152,
        "desc": "Thắng Clash bằng Skill hệ Đập (Blunt), +tốc lượt sau (tối đa 2 lần); không gây được dmg nào trong lượt thì +tốc lớn hơn thay vào.",
    },
    # =============================================================
    # RARE (Tier II gốc, cost ~180-220)
    # =============================================================
    "wound_clerid": {
        "name": "🩸 Nymph Wound Clerid", "emoji": "🩸", "rarity": "rare", "cost": 202,
        "desc": "Đánh trúng Quái bằng Skill gây Chảy Máu (Bleed), cộng thêm 4 Bleed.",
    },
    "eclipse_of_scarlet_moths": {
        "name": "🌑 Eclipse of Scarlet Moths", "emoji": "🌑", "rarity": "rare", "cost": 220,
        "desc": "Lần đầu gây sát thương bằng Skill trong lượt, gây thêm 50% lượng sát thương đó (cố định) lên 1 Quái khác.",
    },
    "melted_eyeball": {
        "name": "👁️ Melted Eyeball", "emoji": "👁️", "rarity": "rare", "cost": 248,
        "desc": "Quái vừa bị Choáng do Chấn Động (Tremor) dính thêm Dễ Vỡ (Fragile) 2 lượt.",
    },
    "white_gossypium": {
        "name": "🌾 White Gossypium", "emoji": "🌾", "rarity": "rare", "cost": 201,
        "desc": "Đầu lượt: gột Choáng toàn bộ Quái đang Choáng, rồi gây Chảy Máu (Bleed) lớn lên chúng (theo đúng cấp Choáng vừa gột).",
    },
    "grimy_iron_stake": {
        "name": "🗡️ Grimy Iron Stake", "emoji": "🗡️", "rarity": "rare", "cost": 147,
        "desc": "Trúng đòn Skill 1-Coin: cộng 1 Chảy Máu (Bleed); nếu Quái đã dính Bleed từ trước, cộng 3 Bleed thay vào.",
    },
    "oscillating_bracelet": {
        "name": "⚙️ Oscillating Bracelet", "emoji": "⚙️", "rarity": "rare", "cost": 208,
        "desc": "Đánh trúng Quái bằng Skill, cộng 1 Chấn Động (Tremor) áp dụng lượt sau (Skill hệ Phẫn Nộ cộng 2 thay vào).",
    },
    "red_order": {
        "name": "🩸 Red Order", "emoji": "🩸", "rarity": "rare", "cost": 188,
        "desc": "Gây Chìm Đắm (Sink) bằng Skill lên Quái, người gây +1 stack Power ở lượt sau (tối đa +3).",
    },
    "barbed_lasso": {
        "name": "🪢 Barbed Lasso", "emoji": "🪢", "rarity": "rare", "cost": 187,
        "desc": "Cuối lượt, gây Rách Da (Rupture) lên toàn bộ Quái bằng đúng chỉ số Speed hiện tại của chúng.",
    },
    "fiery_down": {
        "name": "🔥 Fiery Down", "emoji": "🔥", "rarity": "rare", "cost": 203,
        "desc": "Trúng Skill gây Burn, cộng thêm 3 Burn; nếu Quái đã có ≥20 Burn, nhân đôi lượng Burn hiện có.",
    },
    "today_expression": {
        "name": "🥊 Today's Expression", "emoji": "🥊", "rarity": "rare", "cost": 189,
        "desc": "Hạ gục Quái bằng Skill, người đó +Power trong 2 lượt kế tiếp.",
    },
    "little_naughty_plushie": {
        "name": "🌹 Little and To-be-Naughty Plushie", "emoji": "🌹", "rarity": "rare", "cost": 191,
        "desc": "+10% sát thương lên Quái đang dính Bleed; -20% sát thương nhận từ Quái đang dính Bleed.",
    },
    "painkiller": {
        "name": "💊 Painkiller", "emoji": "💊", "rarity": "rare", "cost": 183,
        "desc": "Đồng đội vừa gượng dậy sau Choáng hồi 12.5% Max HP và giảm nhẹ sát thương nhận trong lượt đó.",
    },
    "special_contract": {
        "name": "📜 Special Contract", "emoji": "📜", "rarity": "rare", "cost": 250,
        "desc": "Quái bị Choáng do sát thương Skill nhận thêm dmg cố định = 33% Max HP và dính Dễ Vỡ (Fragile) 2 lượt (1 lần/trận).",
    },
    "once_a_blessing": {
        "name": "🏹 Once, A Blessing", "emoji": "🏹", "rarity": "rare", "cost": 213,
        "desc": "Trúng Skill hệ Đâm (Pierce), +tốc và +sát thương Pierce lượt sau; hạ gục Quái bằng Skill đó thì +tốc thêm 1 lần nữa.",
    },
    "compression_bandage": {
        "name": "🩹 Compression Bandage", "emoji": "🩹", "rarity": "rare", "cost": 209,
        "desc": "Trúng Skill hệ Đập (Blunt), gây thêm 3 sát thương cố định (nếu Skill đó cũng hồi máu thì hồi thêm 3 HP).",
    },
    "temporal_bridle": {
        "name": "⏳ Temporal Bridle", "emoji": "⏳", "rarity": "rare", "cost": 212,
        "desc": "Đầu lượt, người sở hữu Skill hệ Đập (Blunt) +Power (người có ≥2 Skill Đập +Power lớn hơn).",
    },
    # =============================================================
    # EPIC (Tier III/IV gốc, cost ~230-420)
    # =============================================================
    "glimpse_of_flames": {
        "name": "🔥 Glimpse of Flames", "emoji": "🔥", "rarity": "epic", "cost": 379,
        "desc": "Cuối lượt, tiêu nửa Thiêu Đốt (Burn) hiện có trên 1 Quái để gây thêm sát thương cố định (Burn × số tiêu, tối đa tiêu 5).",
    },
    "faith": {
        "name": "🙏 Faith", "emoji": "🙏", "rarity": "epic", "cost": 424,
        "desc": "Dùng Skill Plus Coin trúng đích, đầu lượt sau hồi Full Sanity (trừ khi đang Ăn Mòn).",
    },
    "grand_welcome": {
        "name": "👑 Grand Welcome", "emoji": "👑", "rarity": "epic", "cost": 267,
        "desc": "Mỗi khi 1 Quái chết, cả đội +2 stack Power.",
    },
    "devotion": {
        "name": "🩸 Devotion", "emoji": "🩸", "rarity": "epic", "cost": 259,
        "desc": "Nếu cả đội có từ 5 người trở lên sở hữu Skill gây Chảy Máu, toàn đội gây Bleed gấp đôi qua Skill trong suốt trận.",
    },
    "broken_compass": {
        "name": "🧭 Broken Compass", "emoji": "🧭", "rarity": "epic", "cost": 263,
        "desc": "Đầu mỗi Wave, rải ngẫu nhiên Chìm Đắm (Sink) lên toàn bộ Quái (lượng tăng theo số Quái).",
    },
    "carmilla": {
        "name": "🌹 Carmilla", "emoji": "🌹", "rarity": "epic", "cost": 217,
        "desc": "Đầu trận (không tính Boss), toàn bộ Quái mất ngay 20% Max HP hiện có làm sát thương cố định.",
    },
    "illusory_hunt": {
        "name": "🎯 Illusory Hunt", "emoji": "🎯", "rarity": "epic", "cost": 264,
        "desc": "Đầu trận Boss (Tầng chia hết 5), cả đội +Tăng Sát Thương trong lượt đầu tiên.",
    },
    "homeward": {
        "name": "🏠 Homeward", "emoji": "🏠", "rarity": "epic", "cost": 193,
        "desc": "Đầu trận, cả đội tham chiến hồi ngay 12% Max HP.",
    },
    "rusty_commemorative_coin": {
        "name": "🪙 Rusty Commemorative Coin", "emoji": "🪙", "rarity": "epic", "cost": 270,
        "desc": "Nếu đòn Skill 1-Coin đầu tiên trong trận không hạ được Quái, dùng lại Skill đó thêm 1 lần; hạ Quái bằng Skill 1-Coin thì +Power lượt sau.",
    },
    "blood_sweat_tears": {
        "name": "🩸 Blood, Sweat, and Tears", "emoji": "🩸", "rarity": "epic", "cost": 200,
        "desc": "Skill gây thêm +10% sát thương lên Quái đang Choáng; nếu Skill đó gây Tremor thì +20% sát thương thay vào.",
    },
    "grey_coat": {
        "name": "🧥 Grey Coat", "emoji": "🧥", "rarity": "epic", "cost": 192,
        "desc": "Skill mạnh (từ 2 Dice trở lên) +20% sát thương và hồi máu = 20% sát thương vừa gây ra.",
    },
    "charred_disk": {
        "name": "💽 Charred Disk", "emoji": "💽", "rarity": "epic", "cost": 248,
        "desc": "Quái mang Burn chết, nửa Burn còn lại chuyển sang Quái ít Burn nhất; Quái đang Burn bị giảm ATK đầu lượt.",
    },
    "deathseeker": {
        "name": "💀 Deathseeker", "emoji": "💀", "rarity": "epic", "cost": 271,
        "desc": "Skill gây Rách Da (Rupture) +15% sát thương; nếu là Skill 1-Coin, +40% sát thương thay vào.",
    },
    "keenbranch": {
        "name": "🏹 Keenbranch", "emoji": "🏹", "rarity": "epic", "cost": 245,
        "desc": "Skill hệ Đâm (Pierce) thắng Clash +20% sát thương, đánh đơn phương +10% sát thương.",
    },
    "clasped_sculpture": {
        "name": "🔨 Clasped Sculpture", "emoji": "🔨", "rarity": "epic", "cost": 258,
        "desc": "Sau khi thắng Clash bằng Skill hệ Đập (Blunt), càng nhiều Coin còn dư càng +thêm sát thương (tối đa +40%).",
    },
    # =============================================================
    # LEGENDARY (Tier IV/V gốc, cost 370-600)
    # =============================================================
    "lunar_memory": {
        "name": "🌙 Lunar Memory", "emoji": "🌙", "rarity": "legendary", "cost": 600,
        "desc": "Toàn bộ kháng sát thương của Quái đổi về mức yếu nhất trong 2 lượt đầu trận — Quái nhận gấp đôi (x2) sát thương suốt 2 lượt đó.",
    },
    "piece_of_relationship": {
        "name": "📜 Piece of Relationship", "emoji": "📜", "rarity": "legendary", "cost": 422,
        "desc": "Nhặt được: cả đội nhận ngay 1 đợt buff lớn tương đương +5 cấp sức mạnh (Power + hồi máu đáng kể).",
    },
    "artistic_sense": {
        "name": "🎨 Artistic Sense", "emoji": "🎨", "rarity": "legendary", "cost": 373,
        "desc": "+35% sát thương lên Quái đang chịu hiệu ứng suy yếu do Chìm Đắm (Sink) gây ra.",
    },
    "non_disclosure_agreement": {
        "name": "🤐 Non-disclosure Agreement", "emoji": "🤐", "rarity": "legendary", "cost": 395,
        "desc": "Đầu lượt, 1 người ngẫu nhiên +10% sát thương và Khiên 49% Max HP; mỗi lần trúng Skill lại +10% dmg (tối đa +40%). Nếu người đó bị đánh trúng, buff chuyển sang 1 người khác ở lượt sau.",
    },
    "broken_greatsword": {
        "name": "⚔️ Broken Greatsword", "emoji": "⚔️", "rarity": "legendary", "cost": 420,
        "desc": "Toàn bộ Skill hệ Chém (Slash) +Power lớn; đầu trận, cả đội +Power theo số người đang dùng Skill hệ Chém (tối đa +3).",
    },
    "punctured_memory": {
        "name": "🏹 Punctured Memory", "emoji": "🏹", "rarity": "legendary", "cost": 400,
        "desc": "Toàn bộ Skill hệ Đâm (Pierce) +Power và +sát thương lớn; thắng Clash bằng Pierce, nếu nhanh hơn Quái thì +thêm sát thương theo chênh lệch tốc (tối đa +35%).",
    },
    "crushed_memory": {
        "name": "🔨 Crushed Memory", "emoji": "🔨", "rarity": "legendary", "cost": 400,
        "desc": "Toàn bộ Skill hệ Đập (Blunt) +Power và +sát thương lớn; thắng Clash bằng Blunt, sát thương tăng thêm theo số Coin còn dư.",
    },
}


def gifts_by_rarity(rarity: str) -> list[str]:
    """Danh sách gift_key thuộc đúng 1 rarity — dùng cho Roll Dice random theo tier."""
    return [k for k, v in DUNGEON_GIFTS.items() if v["rarity"] == rarity]


RARITY_ORDER = ["common", "rare", "epic", "legendary"]
RARITY_DISPLAY = {
    "common": "⚪ Common", "rare": "🟣 Rare", "epic": "🟠 Epic", "legendary": "🌟 Legendary",
}

# ---------------------------------------------------------------
# ⚠️ CHƯA LẤY ĐƯỢC: mục "Themed E.G.O Gifts", "EXTREME E.G.O Gifts",
# "Cursed E.G.O Gifts" trên cùng trang wiki (nằm sau bảng "General" 150+
# dòng, vượt giới hạn nội dung 1 lần fetch của công cụ). Muốn bổ sung 3 mục
# này, cần fetch riêng — báo lại ở lượt sau để mình lấy tiếp.
#
# ⚠️ CHƯA CÓ LOGIC THẬT: core/dungeon_gift_engine.py::GIFT_HOOKS chưa được
# viết khớp các key trên — file data này CHỈ LÀ HIỂN THỊ cho tới khi hook
# tương ứng được viết (cần upload core/dungeon_gift_engine.py +
# core/status_effects.py để mình viết đúng API).
# ---------------------------------------------------------------