"""data/babel_floors.py

Database "Đại Mê Cung Babel — Tháp Thiên Đường Zenith" — 1000 tầng, chia 3 Vùng, dùng
cho hệ PvE MỚI của Đấu Ma Pháp (core/babel_tower.py). KHÔNG liên quan gì tới
data/identities.py / data/identity_tiers.py (hệ Id cũ) — Quái ở đây là NPC AI thuần,
không phải Identity /equip được.

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/identity_tiers.py, data/sinners.py.

===================================================================
CẤU TRÚC 1 QUÁI (`MobTemplate`, xem dict mẫu bên dưới):
===================================================================
    "name"          : str  — tên hiển thị kèm emoji.
    "movement"      : "melee" | "flying" | "ranged" — xem core/babel_tower.py để biết
                       tác động tới tốc độ tiến sát + tầm đánh.
    "power_level"   : int  — mốc "Level tương đương" của quái, dùng để so với Level
                       người chơi trong công thức one-shot 2 chiều (xem
                       core/babel_tower.py::compute_gap_multiplier()). CÀNG CAO tầng
                       trong 1 Vùng, power_level CÀNG TĂNG (nội suy tuyến tính theo
                       floor_range của Vùng, KHÔNG cố định 1 số cho cả Vùng — xem
                       mob_power_level_at_floor()).
    "hp_percent_of_cap" : float — HP quái tính THEO % trần Sinh Mệnh Tuần TRUNG BÌNH
                       của người chơi CÙNG power_level (quy đổi tương đối, không phải
                       số HP tuyệt đối cố định — để công thức one-shot có ý nghĩa nhất
                       quán ở mọi mốc Level).
    "atk_percent"   : float — % trần Sinh Mệnh Tuần người chơi bị trừ mỗi đòn trúng
                       ĐỦ 100% (trước one-shot/roll biến thiên) — NGANG tinh thần
                       TIER_CONFIG["power"] của core/personal_skill_duel.py.
    "is_boss"       : bool — Mid-Boss/Boss Vùng/Boss cuối, ảnh hưởng one-shot chiều
                       người chơi (xem BABEL_TOWER_DESIGN.md mục 2.3).
    "image_url"     : str (TUỲ CHỌN) — link ảnh thumbnail cho /babel_status,
                       /babel_enter (xem core/babel_tower.py::spawn_mob() +
                       cogs/babel_party.py::_pick_thumbnail_mob()). Bỏ trống (không
                       khai field này) -> KHÔNG hiện thumbnail, an toàn, KHÔNG lỗi gì.

⚠️ NGUỒN ẢNH — MỌI "image_url" hiện có trong file này (chỉ gắn cho nhóm is_boss=True:
mid-boss/floor-guardian/boss-vùng/boss-cuối, theo đúng phạm vi đã thống nhất) đều lấy
từ https://game-icons.net, giấy phép **CC BY 3.0** (creativecommons.org/licenses/by/3.0)
— ĐƯỢC PHÉP dùng tự do (thương mại lẫn phi thương mại) NHƯNG BẮT BUỘC ghi công tác giả
gốc (Lorc / Delapouite / Caro Asercion — xem tên tác giả ngay trong URL, dạng
".../1x1/<author>/<icon-slug>.png") ở đâu đó công khai (VD `/help`, `/credits`, hoặc
README dự án) — CHƯA có nơi nào trong bot làm việc này, cần bổ sung riêng, KHÔNG nằm
trong phạm vi sửa của file data này. KHÔNG tự ý đổi "image_url" sang ảnh từ nguồn khác
(fanart, Pinterest, ảnh từ game thật...) mà không kiểm tra lại bản quyền — xem lịch sử
comment ở data/gacha_banners.py về rủi ro link hotlink hết hạn/không rõ nguồn.

🆕 BẢN CẬP NHẬT NÀY — MOB THƯỜNG (không phải is_boss) GIỜ CŨNG ĐÃ CÓ "image_url" (22
con, trải cả 3 Vùng), cùng nguồn game-icons.net/CC BY 3.0 như nhóm Boss. Vài lưu ý:
    - "gargoyle" (mob Vùng II) TÁI DÙNG đúng ảnh của "gargoyle_titan" (mid-boss Vùng I)
      — game-icons.net CHỈ có đúng 1 icon Gargoyle duy nhất trên toàn site (đã tra kỹ,
      không có bản 2), không có lựa chọn nào khác để tách riêng.
    - "kobold" (Vùng I) — mob này trong bot là "Khuyển Nhân" (dạng người-chó), nhưng
      game-icons.net KHÔNG có icon nào kiểu "người đầu chó" — dùng tạm icon Troglodyte
      (người hang động/bò sát nhỏ) làm ảnh GẦN ĐÚNG NHẤT, không phải khớp 1-1.
    - "obsidian_golem" (Vùng III) dùng icon Ice Golem (hình dạng Golem chung, không
      đúng màu đen/obsidian) — cũng là GẦN ĐÚNG, giống tinh thần Chimera/Beholder ở
      nhóm Boss đã ghi chú trước đó.
    - "dungeon_ant_swarm"/"dungeon_spider_swarm" dùng icon 1 con Kiến/Nhện (không vẽ
      được cảnh "cả bầy" bằng 1 icon tĩnh) — chấp nhận được vì đây chỉ là thumbnail đại
      diện, không phải minh hoạ chính xác số lượng.
    Mọi icon khác trong nhóm mob thường khớp tương đối sát tên/loại quái.

===================================================================
TẦM ĐÁNH & TỐC ĐỘ TIẾN SÁT theo `movement` — hằng số THẬT nằm ở core/babel_tower.py
(MELEE_RANGE, RANGED_RANGE, FLYING_ADVANCE_MULT...), ở đây chỉ gắn NHÃN cho từng Quái.
"""

# =================================================================
# VÙNG I — Ngoại Vi / Sơ Cấp (Tầng 1-200)
# =================================================================
REGION_1_MOBS: dict[str, dict] = {
    "slime": {"name": "🟢 Slime (Chất Nhầy)", "movement": "melee", "hp_percent_of_cap": 0.30, "atk_percent": 0.04,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/slime.png"},
    "goblin": {"name": "👺 Goblin (Yêu Tinh)", "movement": "melee", "hp_percent_of_cap": 0.35, "atk_percent": 0.05,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/caro-asercion/goblin.png"},
    "kobold": {"name": "🐾 Kobold (Khuyển Nhân)", "movement": "melee", "hp_percent_of_cap": 0.35, "atk_percent": 0.05,
        # Gần đúng nhất — game-icons.net không có icon "người đầu chó", xem docstring đầu file.
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/troglodyte.png"},
    "giant_rat": {"name": "🐀 Chuột Khổng Lồ", "movement": "melee", "hp_percent_of_cap": 0.30, "atk_percent": 0.04,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/rat.png"},
    "poison_spider": {"name": "🕷️ Nhện Độc", "movement": "ranged", "hp_percent_of_cap": 0.28, "atk_percent": 0.06,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/angular-spider.png"},
    "skeleton": {"name": "💀 Bộ Xương (Skeleton)", "movement": "melee", "hp_percent_of_cap": 0.40, "atk_percent": 0.05,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/skoll/skeleton.png"},
    "dungeon_ant_swarm": {"name": "🐜 Bầy Kiến Hầm Ngục", "movement": "melee", "hp_percent_of_cap": 0.20, "atk_percent": 0.03,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/ants.png"},
    "dungeon_spider_swarm": {"name": "🕸️ Bầy Nhện Hầm Ngục", "movement": "ranged", "hp_percent_of_cap": 0.20, "atk_percent": 0.03,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/masked-spider.png"},
    "gray_wolf": {"name": "🐺 Sói Xám", "movement": "melee", "hp_percent_of_cap": 0.38, "atk_percent": 0.06,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/wolf-head.png"},
    "mutant_bear": {"name": "🐻 Gấu Đột Biến", "movement": "melee", "hp_percent_of_cap": 0.55, "atk_percent": 0.08,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/bear-head.png"},
}

REGION_1_MIDBOSS: dict[str, dict] = {
    "goblin_shaman": {"name": "🔮 Goblin Shaman / Chieftain", "movement": "ranged", "hp_percent_of_cap": 1.4, "atk_percent": 0.12, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/goblin-head.png"},
    "spider_queen": {"name": "🕸️👑 Spider Queen (Nhện Chúa)", "movement": "ranged", "hp_percent_of_cap": 1.6, "atk_percent": 0.13, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/spider-eye.png"},
    "orc_warrior": {"name": "🪓 Orc Warrior", "movement": "melee", "hp_percent_of_cap": 1.8, "atk_percent": 0.14, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/orc-head.png"},
}

REGION_1_BOSS: dict[str, dict] = {
    "ogre": {"name": "👹 Ogre (Chằn Tinh)", "movement": "melee", "hp_percent_of_cap": 3.5, "atk_percent": 0.22, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/ogre.png"},
    "gargoyle_titan": {"name": "🗿 Gargoyle Khổng Lồ", "movement": "flying", "hp_percent_of_cap": 3.2, "atk_percent": 0.20, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/gargoyle.png"},
}

# =================================================================
# VÙNG II — Trung Tầng / Di Tích Cổ (Tầng 201-600)
# =================================================================
REGION_2_MOBS: dict[str, dict] = {
    "orc": {"name": "🪓 Orc", "movement": "melee", "hp_percent_of_cap": 0.45, "atk_percent": 0.07,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/brute.png"},
    "lizardman": {"name": "🦎 Lizardman (Thằn Lằn Nhân)", "movement": "melee", "hp_percent_of_cap": 0.42, "atk_percent": 0.07,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/lizardman.png"},
    "gargoyle": {"name": "🗿 Gargoyle", "movement": "flying", "hp_percent_of_cap": 0.45, "atk_percent": 0.07,
        # Tái dùng ảnh gargoyle_titan — game-icons.net chỉ có đúng 1 icon Gargoyle, xem docstring đầu file.
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/gargoyle.png"},
    "stone_golem": {"name": "🪨 Golem Đá", "movement": "melee", "hp_percent_of_cap": 0.75, "atk_percent": 0.08,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/golem-head.png"},
    "zombie": {"name": "🧟 Zombie", "movement": "melee", "hp_percent_of_cap": 0.50, "atk_percent": 0.06,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/dead-head.png"},
    "wraith": {"name": "👻 Ghost / Wraith (U Linh)", "movement": "flying", "hp_percent_of_cap": 0.40, "atk_percent": 0.08,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/ghost.png"},
    "mimic": {"name": "📦 Mimic (Rương Bẫy Giả)", "movement": "melee", "hp_percent_of_cap": 0.55, "atk_percent": 0.10,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/mimic-chest.png"},
}

REGION_2_MIDBOSS: dict[str, dict] = {
    "minotaur": {"name": "🐂 Minotaur (Nhân Ngưu Giữ Mê Cung)", "movement": "melee", "hp_percent_of_cap": 1.9, "atk_percent": 0.15, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/minotaur.png"},
    "undead_knight": {"name": "⚔️ Undead Knight (Kỵ Sĩ Vong Hồn)", "movement": "melee", "hp_percent_of_cap": 2.0, "atk_percent": 0.16, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/shambling-zombie.png"},
    "lich_apprentice": {"name": "📖 Lich Tập Sự", "movement": "ranged", "hp_percent_of_cap": 1.7, "atk_percent": 0.17, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/mummy-head.png"},
    "chort": {"name": "😈 Chort", "movement": "melee", "hp_percent_of_cap": 1.8, "atk_percent": 0.15, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/devil-mask.png"},
}

REGION_2_FLOOR_GUARDIANS: dict[str, dict] = {
    "orc_king": {"name": "👑 Orc King", "movement": "melee", "hp_percent_of_cap": 2.6, "atk_percent": 0.18, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/oni.png"},
    "lich_guardian": {"name": "💀📖 Lich (Giữ Tầng)", "movement": "ranged", "hp_percent_of_cap": 2.4, "atk_percent": 0.19, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/evil-book.png"},
    "giant_golem": {"name": "🪨👑 Golem Khổng Lồ", "movement": "melee", "hp_percent_of_cap": 3.0, "atk_percent": 0.17, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/rock-golem.png"},
}

REGION_2_BOSS: dict[str, dict] = {
    "chimera": {"name": "🐉 Chimera (Quái Vật Ba Đầu)", "movement": "melee", "hp_percent_of_cap": 4.5, "atk_percent": 0.26, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/double-dragon.png"},
    "hydra": {"name": "🐍 Hydra (Rắn Nhiều Đầu)", "movement": "melee", "hp_percent_of_cap": 4.8, "atk_percent": 0.24, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/hydra.png"},
    "death_knight": {"name": "⚔️💀 Death Knight (Kỵ Sĩ Tử Vong)", "movement": "melee", "hp_percent_of_cap": 4.6, "atk_percent": 0.27, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/horned-skull.png"},
}

# =================================================================
# VÙNG III — Tầng Sâu / Vương Quốc Quỷ Tộc (Tầng 601-1000)
# =================================================================
REGION_3_MOBS: dict[str, dict] = {
    "obsidian_golem": {"name": "⚫ Golem Hắc Thạch", "movement": "melee", "hp_percent_of_cap": 0.85, "atk_percent": 0.10,
        # Gần đúng — không có icon Golem màu obsidian riêng, xem docstring đầu file.
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/ice-golem.png"},
    "giant_ma_thu": {"name": "🦍 Cự Nhân (Ma Thú Cấp Cao)", "movement": "melee", "hp_percent_of_cap": 1.1, "atk_percent": 0.13,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/giant.png"},
    "dungeon_hound": {"name": "🐕‍🦺 Thú Săn Hầm Ngục", "movement": "melee", "hp_percent_of_cap": 0.70, "atk_percent": 0.11,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/hound.png"},
    "demon": {"name": "😈 Ác Quỷ (Demon)", "movement": "ranged", "hp_percent_of_cap": 0.80, "atk_percent": 0.13,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/imp.png"},
    "vampire": {"name": "🧛 Quỷ Hút Máu (Vampire)", "movement": "flying", "hp_percent_of_cap": 0.75, "atk_percent": 0.12,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/vampire-dracula.png"},
}

REGION_3_MIDBOSS: dict[str, dict] = {
    "beholder": {"name": "👁️ Beholder (Nhãn Quỷ)", "movement": "ranged", "hp_percent_of_cap": 2.2, "atk_percent": 0.20, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/cyclops.png"},
    "succubus": {"name": "💋 Succubus / Incubus (Mị Quỷ)", "movement": "flying", "hp_percent_of_cap": 2.0, "atk_percent": 0.19, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/harpy.png"},
    "sphinx": {"name": "🦁 Nhân Sư (Sphinx)", "movement": "melee", "hp_percent_of_cap": 2.4, "atk_percent": 0.21, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/delapouite/greek-sphinx.png"},
}

REGION_3_BOSS: dict[str, dict] = {
    "lich_lord": {"name": "💀👑 Lich (Pháp Sư Bất Tử)", "movement": "ranged", "hp_percent_of_cap": 5.5, "atk_percent": 0.30, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/grim-reaper.png"},
    "ancient_dragon": {"name": "🐲 Ancient Dragon (Cự Long)", "movement": "flying", "hp_percent_of_cap": 6.5, "atk_percent": 0.32, "is_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/lorc/dragon-head.png"},
}

# Boss cuối cùng — tầng 1000, DUY NHẤT, không nằm trong pool random của Vùng III.
FINAL_BOSS: dict[str, dict] = {
    "demon_lord_erin": {
        "name": "👑😈 Chúa Tể Quỷ Erin (Demon Lord)",
        "movement": "melee",   # đánh giáp lá cà nhưng có "special_ranged_burst", xem
                                 # core/babel_tower.py::MOB_SPECIAL_RANGED_ALLOWLIST.
        "hp_percent_of_cap": 12.0,
        "atk_percent": 0.40,
        "is_boss": True,
        "is_final_boss": True,
        "image_url": "https://game-icons.net/icons/ffffff/transparent/1x1/caro-asercion/tarot-15-the-devil.png",
    },
}

# =================================================================
# ĐỊNH NGHĨA VÙNG — floor_range INCLUSIVE, dùng bởi
# core/babel_tower.py::get_region_for_floor()/mob_power_level_at_floor().
# =================================================================
BABEL_REGIONS: list[dict] = [
    {
        "key": "outer_rim",
        "display_name": "🌫️ Vùng I — Ngoại Vi (Hang Động Ẩm Ướt)",
        "floor_range": (1, 200),
        "power_level_range": (1, 40),     # nội suy tuyến tính theo floor trong vùng.
        "mobs": REGION_1_MOBS,
        "mid_bosses": REGION_1_MIDBOSS,
        "region_boss_pool": REGION_1_BOSS,
        "mid_boss_interval": 50,          # tầng 50, 150 (KHÔNG trùng floor_guardian/region_boss).
        # 🃏 GHI ĐÈ mid-boss THEO ĐÚNG TẦNG — tầng 50 LUÔN LUÔN là Alice (KHÔNG random
        # trong REGION_1_MIDBOSS như tầng 150), khớp yêu cầu gốc "bước vào tầng 50".
        # value là 1 CHUỖI mob_key TRA qua core/babel_boss_alice.py (module PURE
        # PYTHON độc lập giữ số liệu/asset THẬT của boss real-time) — file data này
        # CỐ Ý không import core/babel_boss_alice.py trực tiếp (giữ đúng chiều phụ
        # thuộc "core import data", KHÔNG NGƯỢC LẠI) — core/babel_tower.py::
        # _floor_encounter_pool() là nơi tra cứu template thật từ key này, xem
        # docstring core/babel_boss_alice.py::REALTIME_MOB_TEMPLATES.
        "mid_boss_floor_overrides": {50: "alice_grimlight"},
        "region_boss_interval": 100,      # tầng 100, 200.
        # 🌹 GHI ĐÈ Boss Vùng THEO ĐÚNG TẦNG — tầng 100 LUÔN LUÔN là Briar Rose
        # (KHÔNG random trong "region_boss_pool" như tầng 200) — đã xác nhận: tầng
        # 200 vẫn random Ogre/Gargoyle như cũ (region_boss_pool KHÔNG đổi gì, mirror
        # đúng tinh thần "mid_boss_floor_overrides" ở trên cho Alice/tầng 50). Value
        # là 1 CHUỖI mob_key tra qua core/babel_boss_briar_rose.py, xem
        # core/babel_tower.py::create_babel_run().
        "region_boss_floor_overrides": {100: "briar_rose_grimlight"},
    },
    {
        "key": "ancient_ruins",
        "display_name": "🏛️ Vùng II — Trung Tầng (Di Tích Cổ)",
        "floor_range": (201, 600),
        "power_level_range": (40, 120),
        "mobs": REGION_2_MOBS,
        "mid_bosses": REGION_2_MIDBOSS,
        "floor_guardians": REGION_2_FLOOR_GUARDIANS,
        "region_boss_pool": REGION_2_BOSS,
        "mid_boss_interval": 50,
        "floor_guardian_interval": 100,   # Boss Giữ Tầng — khác Boss Vùng, chặn lối mỗi 100 tầng lẻ trong vùng.
        "region_boss_interval": 200,      # tầng 400, 600 (2 lần trong Vùng II, vùng dài hơn).
    },
    {
        "key": "demon_realm",
        "display_name": "🔥 Vùng III — Tầng Sâu (Vương Quốc Quỷ Tộc)",
        "floor_range": (601, 1000),
        "power_level_range": (120, 220),
        "mobs": REGION_3_MOBS,
        "mid_bosses": REGION_3_MIDBOSS,
        "region_boss_pool": REGION_3_BOSS,
        "mid_boss_interval": 50,
        "region_boss_interval": 100,
        "final_boss_floor": 1000,
        "final_boss": FINAL_BOSS["demon_lord_erin"],
    },
]


def get_region_for_floor(floor: int) -> dict | None:
    """Vùng chứa `floor`, None nếu floor ngoài 1-1000 (không nên xảy ra với data hợp lệ)."""
    for region in BABEL_REGIONS:
        lo, hi = region["floor_range"]
        if lo <= floor <= hi:
            return region
    return None


def is_final_boss_floor(floor: int) -> bool:
    region = get_region_for_floor(floor)
    return region is not None and region.get("final_boss_floor") == floor


def is_region_boss_floor(floor: int) -> bool:
    region = get_region_for_floor(floor)
    if region is None or is_final_boss_floor(floor):
        return False
    lo, _ = region["floor_range"]
    interval = region.get("region_boss_interval")
    return bool(interval) and (floor - lo + 1) % interval == 0


def is_floor_guardian_floor(floor: int) -> bool:
    region = get_region_for_floor(floor)
    if region is None or "floor_guardians" not in region:
        return False
    lo, _ = region["floor_range"]
    interval = region.get("floor_guardian_interval")
    return bool(interval) and (floor - lo + 1) % interval == 0 and not is_region_boss_floor(floor)


def is_mid_boss_floor(floor: int) -> bool:
    region = get_region_for_floor(floor)
    if region is None:
        return False
    if is_region_boss_floor(floor) or is_floor_guardian_floor(floor) or is_final_boss_floor(floor):
        return False
    lo, _ = region["floor_range"]
    interval = region.get("mid_boss_interval")
    return bool(interval) and (floor - lo + 1) % interval == 0