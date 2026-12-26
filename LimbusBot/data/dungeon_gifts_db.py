"""data/dungeon_gifts_db.py — E.G.O Gift của Dungeon (tên/tier/giá/keyword theo limbuscompany.wiki.gg, Mirror Dungeon).

Hiệu ứng là BẢN QUY ĐỔI theo cơ chế của bot, khai báo bằng cú pháp ngắn, core/dungeon_gift_engine.py đọc và chạy.
Mô tả tiếng Việt được SINH TỪ CHÍNH luật, nên chữ và tác dụng luôn khớp nhau.

    "<lúc>[?điều_kiện,...] <hiệu_ứng> <số>; ..."
    lúc:  floor (đầu Tầng) · turn (đầu lượt) · hit (đòn của bạn nhắm Quái) · kill (hạ Quái) · end (cuối lượt) · passive
    Thêm Gift mới = thêm 1 dòng _g(...).
"""

KEYWORDS = {
    "burn": "🔥 Burn", "bleed": "🩸 Bleed", "tremor": "🌋 Tremor", "rupture": "💢 Rupture", "sinking": "🌊 Sinking",
    "poise": "🎯 Poise", "charge": "⚡ Charge", "slash": "⚔️ Slash", "pierce": "🏹 Pierce", "blunt": "🔨 Blunt",
    "general": "🎁 Không hệ",
}
RARITY_ORDER = ["common", "rare", "epic", "legendary"]
TIER_ROMAN = {"common": "I", "rare": "II", "epic": "III", "legendary": "IV"}
RARITY_DISPLAY = {"common": "⚪ Bậc I · Common", "rare": "🟣 Bậc II · Rare",
                  "epic": "🟠 Bậc III · Epic", "legendary": "🌟 Bậc IV · Legendary"}

_WHEN = {"floor": "Đầu Tầng", "turn": "Đầu lượt", "hit": "Đánh Quái", "kill": "Hạ Quái", "end": "Cuối lượt", "passive": "Thường trực"}
_COND = {
    "slash": "đòn Slash", "pierce": "đòn Pierce", "blunt": "đòn Blunt", "coin1": "đòn 1 xu", "multicoin": "đòn ≥2 xu",
    "dmg12": "đòn ≥12 dmg", "boss": "Tầng Boss", "nonboss": "Tầng thường", "has_burn": "mục tiêu đang Burn",
    "has_bleed": "mục tiêu đang Bleed", "has_tremor": "mục tiêu đang Tremor", "has_rupture": "mục tiêu đang Rupture",
    "has_sink": "mục tiêu đang Sinking", "stag": "mục tiêu đang Choáng",
}
_STATUS = {"burn": "Burn", "bleed": "Bleed", "tremor": "Tremor", "rupture": "Rupture", "sink": "Sinking"}


def _effect_text(when: str, verb: str, n: int) -> str:
    who = "mục tiêu" if when == "hit" else "toàn bộ Quái"
    me = "bạn" if when in ("hit", "kill") else "cả đội"
    if verb in _STATUS:
        return f"gây {n} {_STATUS[verb]} lên {who}"
    if verb.startswith("spread_"):
        return f"rải {n} {_STATUS[verb[7:]]} ngẫu nhiên lên Quái"
    return {
        "bonus": f"+{n}% sát thương", "echo": f"thêm {n}% sát thương lên 1 Quái khác (1 lần/lượt)",
        "flat": f"gây {n} sát thương cố định lên {who}", "maxhp": f"{who} mất {n}% Max HP",
        "fragile": f"{who} dính Dễ Vỡ {n} lượt", "heal": f"{me} hồi {n}% Max HP",
        "heallow": f"người ít máu nhất hồi {n}% Max HP", "power": f"{me} +{n} Power",
        "dmgup": f"{me} +{n} Damage Up", "shield": f"{me} nhận Khiên {n}% Max HP",
        "poise": f"{me} +{n} Poise (5%/stack ra đòn +50% dmg)", "charge": f"{me} +{n} Charge (đủ 5 thì xả +30% dmg)",
        "sp": f"{me} hồi {n} SP", "haste": f"cả đội +{n} Speed", "slow": f"toàn bộ Quái -{n} Speed",
    }[verb]


DUNGEON_GIFTS: dict[str, dict] = {}
_TIER = {1: "common", 2: "rare", 3: "epic", 4: "legendary", 5: "legendary"}


def describe(rules) -> str:
    """Mô tả sinh từ luật (dùng cho cả bản đã nâng cấp)."""
    text = []
    for when, conds, verb, n in rules:
        label = _WHEN[when] + (f" ({', '.join(_COND[c] for c in conds)})" if conds else "")
        text.append(f"{label}: {_effect_text(when, verb, n)}")
    return ". ".join(text) + "."


def _g(key: str, name: str, keyword: str, tier: int, cost: int, spec: str) -> None:
    rules = []
    for part in spec.split(";"):
        head, verb, n = part.split()
        when, _, cond = head.partition("?")
        conds = tuple(c for c in cond.split(",") if c)
        rules.append((when, conds, verb, int(n)))
    DUNGEON_GIFTS[key] = {"name": name, "emoji": KEYWORDS[keyword].split()[0], "keyword": keyword,
                          "rarity": _TIER[tier], "cost": cost, "desc": describe(rules), "rules": rules}


# ---------------- 🔥 BURN ----------------
_g("ashes_to_ashes", "Ashes to Ashes", "burn", 1, 148, "floor burn 3")
_g("hellterflys_dream", "Hellterfly's Dream", "burn", 2, 198, "floor spread_burn 6; hit?has_burn spread_burn 2")
_g("fiery_down", "Fiery Down", "burn", 2, 203, "hit burn 2")
_g("pinpoint_logic_circuit", "Pinpoint Logic Circuit", "burn", 2, 204, "hit?multicoin burn 3")
_g("polarization", "Polarization", "burn", 1, 158, "hit?has_burn bonus 8")
_g("melted_paraffin", "Melted Paraffin", "burn", 1, 150, "hit?coin1 burn 2")
_g("burning_intellect", "Burning Intellect", "burn", 1, 141, "kill dmgup 2")
_g("charred_disk", "Charred Disk", "burn", 3, 248, "kill spread_burn 8; hit?has_burn bonus 10")
_g("glimpse_of_flames", "Glimpse of Flames", "burn", 4, 379, "end flat 4; end spread_burn 8")
_g("dust_to_dust", "Dust to Dust", "burn", 3, 231, "floor burn 6")
_g("ardent_flower", "Ardent Flower", "burn", 3, 246, "hit?has_burn bonus 25")
_g("stewpot", "Decamillennial Stewpot", "burn", 2, 208, "turn burn 1")
_g("hearthflame", "Decamillennial Hearthflame", "burn", 2, 201, "end?boss burn 2; end burn 1")
_g("soothe_the_dead", "Soothe the Dead", "burn", 4, 421, "turn burn 3; hit burn 2; hit?has_burn bonus 20")
# ---------------- 🩸 BLEED ----------------
_g("wound_clerid", "Nymph Wound Clerid", "bleed", 2, 202, "hit?has_bleed bleed 3")
_g("grimy_iron_stake", "Grimy Iron Stake", "bleed", 1, 147, "hit?coin1 bleed 3")
_g("arrested_hymn", "Arrested Hymn", "bleed", 1, 149, "floor bleed 2; floor haste 1")
_g("tangled_bundle", "Tangled Bundle", "bleed", 1, 159, "hit?has_bleed bonus 12")
_g("little_naughty_plushie", "Little and To-be-Naughty Plushie", "bleed", 2, 191, "hit?has_bleed bonus 18")
_g("layered_bandages", "Layered Bandages", "bleed", 1, 150, "end heallow 5")
_g("white_gossypium", "White Gossypium", "bleed", 2, 201, "hit?stag bleed 8")
_g("rusted_cutting_knife", "Rusted Cutting Knife", "bleed", 3, 244, "hit bleed 2")
_g("rusted_muzzle", "Rusted Muzzle", "bleed", 1, 164, "hit?dmg12 bleed 2; hit?slash bleed 1")
_g("red_stained_gossypium", "Red-stained Gossypium", "bleed", 4, 382, "floor bleed 8; hit?has_bleed bonus 15")
_g("smokes_and_wires", "Smokes and Wires", "bleed", 3, 261, "hit bleed 2; passive slow 1")
_g("respite", "Respite", "bleed", 3, 255, "hit?multicoin bleed 4")
_g("devotion", "Devotion", "bleed", 3, 259, "floor power 1")
_g("bloody_mist", "Bloody Mist", "bleed", 4, 418, "turn bleed 2; hit?has_bleed bonus 35")
# ---------------- 🌋 TREMOR ----------------
_g("green_spirit", "Green Spirit", "tremor", 1, 146, "hit spread_tremor 1")
_g("oscillating_bracelet", "Oscillating Bracelet", "tremor", 2, 208, "hit tremor 1")
_g("nixie_divergence", "Nixie Divergence", "tremor", 1, 145, "floor tremor 2")
_g("venomous_skin", "Venomous Skin", "tremor", 1, 147, "hit?multicoin tremor 1")
_g("melted_eyeball", "Melted Eyeball", "tremor", 3, 248, "hit?has_tremor fragile 2")
_g("blood_sweat_tears", "Blood, Sweat, and Tears", "tremor", 2, 200, "hit?stag bonus 20")
_g("clockwork_spring", "Clockwork Spring", "tremor", 3, 249, "hit?has_tremor bonus 20")
_g("bio_venom_vial", "Bio-venom Vial", "tremor", 3, 259, "kill spread_tremor 3")
_g("downpour", "Downpour", "tremor", 4, 381, "turn tremor 2; end tremor 1")
_g("reverberation", "Reverberation", "tremor", 2, 216, "passive slow 1; hit?has_tremor bonus 10")
_g("bell_of_truth", "Bell of Truth", "tremor", 3, 268, "hit?has_tremor fragile 1; turn spread_tremor 2")
_g("coupled_oscillation", "Coupled Oscillation", "tremor", 4, 419, "floor tremor 3; hit tremor 2; hit?has_tremor fragile 2")
# ---------------- 💢 RUPTURE ----------------
_g("talisman_bundle", "Talisman Bundle", "rupture", 1, 143, "hit?dmg12 rupture 1; hit?slash rupture 1")
_g("crown_of_roses", "Crown of Roses", "rupture", 1, 144, "turn spread_rupture 1")
_g("deathseeker", "Deathseeker", "rupture", 3, 271, "hit?has_rupture bonus 15; hit?has_rupture,coin1 bonus 25")
_g("barbed_lasso", "Barbed Lasso", "rupture", 2, 187, "end spread_rupture 2")
_g("standard_duty_battery", "Standard-duty Battery", "rupture", 3, 269, "hit rupture 1")
_g("thunderbranch", "Thunderbranch", "rupture", 3, 252, "hit?has_rupture rupture 2")
_g("thrill", "Thrill", "rupture", 4, 384, "turn rupture 2; hit?has_rupture bonus 10")
_g("bone_stake", "Bone Stake", "rupture", 1, 152, "hit?has_rupture bonus 8")
_g("ragged_umbrella", "Ragged Umbrella", "rupture", 2, 211, "hit?multicoin rupture 2")
_g("shard_of_apocalypse", "Shard of Apocalypse", "rupture", 2, 200, "floor rupture 3")
_g("smoking_gunpowder", "Smoking Gunpowder", "rupture", 2, 201, "passive haste 1; hit?has_rupture bonus 8")
_g("enrapturing_trance", "Enrapturing Trance", "rupture", 4, 416, "hit rupture 2; hit?has_rupture bonus 30")
# ---------------- 🌊 SINKING ----------------
_g("red_order", "Red Order", "sinking", 2, 188, "hit?has_sink dmgup 1")
_g("thorny_path", "Thorny Path", "sinking", 1, 160, "hit sink 2")
_g("midwinter_nightmare", "Midwinter Nightmare", "sinking", 3, 259, "hit sink 4")
_g("broken_compass", "Broken Compass", "sinking", 3, 263, "floor spread_sink 12")
_g("headless_portrait", "Headless Portrait", "sinking", 1, 151, "turn spread_sink 2")
_g("eldtree_snare", "Eldtree Snare", "sinking", 1, 145, "hit?has_sink bonus 8")
_g("skeletal_crumbs", "Skeletal Crumbs", "sinking", 2, 205, "hit?has_sink bonus 15")
_g("artistic_sense", "Artistic Sense", "sinking", 4, 373, "hit?has_sink bonus 40")
_g("melted_spring", "Melted Spring", "sinking", 2, 206, "passive slow 1; turn spread_sink 2")
_g("grandeur", "Grandeur", "sinking", 2, 215, "hit?has_sink sink 3")
_g("distant_star", "Distant Star", "sinking", 3, 257, "hit?has_sink sp 5; hit sink 2")
_g("black_sheet_music", "Black Sheet Music", "sinking", 4, 427, "hit sink 5; hit?has_sink bonus 30")
# ---------------- 🎯 POISE ----------------
_g("cigarette_holder", "Cigarette Holder", "poise", 2, 197, "turn poise 2")
_g("stone_tomb", "Stone Tomb", "poise", 2, 196, "kill poise 5")
_g("four_leaf_clover", "Four-leaf Clover", "poise", 3, 260, "hit poise 3")
_g("nebulizer", "Nebulizer", "poise", 2, 218, "floor poise 8")
_g("endorphin_kit", "Endorphin Kit", "poise", 3, 251, "turn poise 4")
_g("ornamental_horseshoe", "Ornamental Horseshoe", "poise", 1, 154, "turn poise 1")
_g("pendant_of_nostalgia", "Pendant of Nostalgia", "poise", 1, 145, "floor poise 5")
_g("devils_share", "Devil's Share", "poise", 1, 144, "floor poise 3; passive haste 1")
_g("emerald_elytra", "Emerald Elytra", "poise", 1, 160, "hit?coin1 poise 2")
_g("old_wooden_doll", "Old Wooden Doll", "poise", 2, 214, "hit?multicoin poise 2")
_g("clear_mirror_calm_water", "Clear Mirror, Calm Water", "poise", 4, 390, "turn poise 6; turn dmgup 1")
_g("finifugality", "Finifugality", "poise", 3, 243, "turn poise 2; turn dmgup 1")
_g("lucky_pouch", "Lucky Pouch", "poise", 4, 410, "turn poise 8; hit?multicoin bonus 20")
# ---------------- ⚡ CHARGE ----------------
_g("employee_card", "Employee Card", "charge", 2, 195, "turn charge 2")
_g("portable_battery_socket", "Portable Battery Socket", "charge", 2, 190, "hit charge 1")
_g("nightvision_goggles", "Nightvision Goggles", "charge", 2, 184, "floor charge 5")
_g("wrist_guards", "Wrist Guards", "charge", 1, 161, "turn charge 1; hit?dmg12 charge 1")
_g("curriculum_vitae", "Curriculum Vitae", "charge", 1, 155, "floor charge 3; passive haste 1")
_g("ups_system", "UPS System", "charge", 1, 156, "end charge 1")
_g("lightning_rod", "Lightning Rod", "charge", 3, 247, "floor charge 10; turn charge 1")
_g("charge_type_gloves", "Charge-type Gloves", "charge", 4, 394, "floor charge 10; turn charge 3; turn dmgup 1")
_g("material_interference_field", "Material Interference Force Field", "charge", 3, 262, "floor shield 25")
_g("patrolling_flashlight", "Patrolling Flashlight", "charge", 2, 210, "turn shield 4; turn charge 1")
_g("defibrillator", "Uncapped Defibrilator", "charge", 1, 147, "end heal 4")
_g("perpetual_motion", "T-1 Perpetual Motion Machine", "charge", 4, 406, "turn charge 4; turn shield 6; turn dmgup 1")
# ---------------- ⚔️ SLASH ----------------
_g("overused_whetstone", "Overused Whetstone", "slash", 1, 148, "hit?slash bonus 10")
_g("dreaming_electric_sheep", "Dreaming Electric Sheep", "slash", 2, 198, "kill?slash power 2")
_g("short_cane_sword", "Short Cane Sword", "slash", 2, 207, "hit?slash fragile 1")
_g("tailors_scissors", "Tailor's Scissors", "slash", 2, 199, "hit?slash,coin1 bonus 25")
_g("moment_of_sentencing", "Moment of Sentencing", "slash", 3, 256, "hit?slash bonus 22")
_g("broken_greatsword", "Broken Greatsword", "slash", 4, 420, "hit?slash bonus 30; floor power 2")
_g("sundered_memory", "Sundered Memory", "slash", 4, 400, "hit?slash bonus 35")
_g("cloudpattern_gourd", "Cloudpattern Gourd Bottle", "slash", 3, 264, "turn?boss power 1; hit?slash poise 2")
_g("scalpel", "Scalpel", "slash", 1, 155, "passive haste 1; hit?slash bonus 5")
_g("deceptive_accord", "Deceptive Accord", "slash", 1, 148, "hit?slash,multicoin bonus 10")
# ---------------- 🏹 PIERCE ----------------
_g("carpenters_nail", "Carpenter's Nail", "pierce", 1, 151, "hit?pierce bonus 10")
_g("sticky_muck", "Sticky Muck", "pierce", 1, 156, "hit?pierce fragile 1")
_g("gathering_skulls", "Gathering Skulls", "pierce", 2, 194, "kill?pierce power 2")
_g("once_a_blessing", "Once, A Blessing", "pierce", 2, 213, "hit?pierce dmgup 1; passive haste 1")
_g("keenbranch", "Keenbranch", "pierce", 3, 245, "hit?pierce bonus 20")
_g("punctured_memory", "Punctured Memory", "pierce", 4, 400, "hit?pierce bonus 35; passive haste 1")
_g("torn_bandolier", "Torn Bandolier", "pierce", 2, 190, "hit?pierce,multicoin bonus 15")
_g("high_tensility_shoes", "High-tensility Shoes", "pierce", 1, 148, "passive haste 2")
_g("plume_of_proof", "Plume of Proof", "pierce", 2, 203, "passive slow 1; hit?pierce bonus 8")
# ---------------- 🔨 BLUNT ----------------
_g("today_expression", "Today's Expression", "blunt", 2, 189, "kill?blunt power 2")
_g("burial_curse", "Burial Curse", "blunt", 1, 152, "hit?blunt dmgup 1; passive haste 1")
_g("compression_bandage", "Compression Bandage", "blunt", 2, 209, "hit?blunt flat 6")
_g("temporal_bridle", "Temporal Bridle", "blunt", 2, 212, "hit?blunt bonus 15")
_g("clasped_sculpture", "Clasped Sculpture", "blunt", 3, 258, "hit?blunt,multicoin bonus 25")
_g("crushed_memory", "Crushed Memory", "blunt", 4, 400, "hit?blunt bonus 35; hit?blunt fragile 1")
_g("lowest_star", "Lowest Star", "blunt", 2, 185, "hit?blunt spread_sink 2")
# ---------------- 🎁 CHUNG ----------------
_g("moth_perversion", "Ardor Blossom Moth Perversion", "general", 1, 157, "kill power 1")
_g("phlebotomy_pack", "Phlebotomy Pack", "general", 1, 142, "hit heal 4")
_g("prejudice", "Prejudice", "general", 1, 152, "floor heallow 15")
_g("voodoo_doll", "Voodoo Doll", "general", 1, 149, "turn flat 3")
_g("bloody_gadget", "Bloody Gadget", "general", 1, 163, "turn dmgup 1")
_g("blue_zippo_lighter", "Blue Zippo Lighter", "general", 1, 163, "turn power 1")
_g("eclipse_of_scarlet_moths", "Eclipse of Scarlet Moths", "general", 2, 220, "hit echo 50")
_g("grey_coat", "Grey Coat", "general", 2, 192, "hit?multicoin bonus 12; hit?multicoin heal 3")
_g("painkiller", "Painkiller", "general", 2, 183, "end heallow 6")
_g("homeward", "Homeward", "general", 2, 193, "floor heal 12")
_g("carmilla", "Carmilla", "general", 2, 217, "floor?nonboss maxhp 20")
_g("first_aid_kit", "First-aid Kit", "general", 3, 230, "floor heallow 25")
_g("phantom_pain", "Phantom Pain", "general", 3, 266, "hit?coin1 bonus 15")
_g("illusory_hunt", "Illusory Hunt", "general", 3, 264, "floor?boss dmgup 2; turn?boss dmgup 1")
_g("rusty_commemorative_coin", "Rusty Commemorative Coin", "general", 3, 270, "hit?coin1 power 1")
_g("special_contract", "Special Contract", "general", 3, 250, "hit?stag bonus 33; hit?stag fragile 2")
_g("grand_welcome", "Grand Welcome", "general", 3, 267, "kill power 2; floor power 1")
_g("sunshower", "Sunshower", "general", 3, 252, "floor power 2")
_g("faith", "Faith", "general", 4, 424, "hit sp 45")
_g("piece_of_relationship", "Piece of Relationship", "general", 4, 422, "floor power 3; floor heal 20")
_g("lunar_memory", "Lunar Memory", "general", 5, 600, "floor fragile 3; turn dmgup 1")
_g("ancient_effigy", "Ancient Effigy", "general", 4, 397, "passive haste 3")
_g("non_disclosure_agreement", "Non-disclosure Agreement", "general", 4, 395, "floor shield 40; turn dmgup 2")

# ---------------- ⚗️ NGUYÊN LIỆU & THÀNH PHẨM CHỈ FUSION MỚI CÓ ----------------
_g("millarca", "Millarca", "bleed", 2, 200, "hit?has_bleed heal 3")
_g("ruptured_blood_sac", "Ruptured Blood Sac", "bleed", 3, 259, "hit?has_bleed bonus 22")
_g("interlocked_cogs", "Interlocked Cogs", "tremor", 2, 200, "hit?multicoin tremor 2")
_g("thorny_rope_cuffs", "Thorny Rope Cuffs", "rupture", 2, 200, "turn spread_rupture 2")
_g("tangled_bones", "Tangled Bones", "sinking", 2, 200, "hit?has_sink sink 2")
_g("recollection", "Recollection of a Certain Day", "poise", 2, 200, "floor poise 6")
_g("octagonal_bolt", "T-1B Octagonal Bolt", "charge", 2, 200, "turn charge 1; end heal 3")
_g("secret_cookbook", "Secret Cookbook", "burn", 3, 260, "turn burn 2")
_g("purloined_flame", "Purloined Flame", "burn", 4, 400, "turn burn 3; hit?has_burn bonus 30")
_g("hemorrhagic_shock", "Hemorrhagic Shock", "bleed", 4, 405, "turn bleed 3; hit bleed 3")
_g("reminiscence", "Reminiscence", "poise", 3, 260, "turn poise 3; hit?multicoin bonus 15")

# Công thức (theo limbuscompany.tools/gift-fusion): thành phẩm -> nguyên liệu.
# Thành phẩm KHÔNG rơi ở Shop / thưởng Tầng / Room / Fusion ngẫu nhiên.
FUSION_RECIPES: dict[str, tuple] = {
    "secret_cookbook": ("melted_paraffin", "stewpot"),
    "soothe_the_dead": ("ashes_to_ashes", "dust_to_dust", "secret_cookbook"),
    "purloined_flame": ("charred_disk", "burning_intellect", "hearthflame"),
    "devotion": ("arrested_hymn", "millarca"),
    "bloody_mist": ("smokes_and_wires", "rusted_muzzle", "devotion"),
    "hemorrhagic_shock": ("grimy_iron_stake", "rusted_cutting_knife", "ruptured_blood_sac"),
    "coupled_oscillation": ("nixie_divergence", "bell_of_truth", "interlocked_cogs"),
    "enrapturing_trance": ("talisman_bundle", "standard_duty_battery", "thorny_rope_cuffs"),
    "black_sheet_music": ("midwinter_nightmare", "headless_portrait", "tangled_bones"),
    "reminiscence": ("pendant_of_nostalgia", "recollection"),
    "lucky_pouch": ("four_leaf_clover", "ornamental_horseshoe", "reminiscence"),
    "perpetual_motion": ("wrist_guards", "material_interference_field", "octagonal_bolt"),
    "lunar_memory": ("sundered_memory", "punctured_memory", "crushed_memory"),
}
for _key in FUSION_RECIPES:
    DUNGEON_GIFTS[_key]["fusion_only"] = True


def gifts_by_rarity(rarity: str) -> list[str]:
    return [k for k, v in DUNGEON_GIFTS.items() if v["rarity"] == rarity]
