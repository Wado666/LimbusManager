"""core/babel_boss_alice.py

Data-driven PROFILE cho mid-boss ĐẶC BIỆT "Alice" (Tầng 50, Vùng I — Ngoại Vi,
data/babel_floors.py) — mid-boss DUY NHẤT hiện có chạy engine REAL-TIME
(core/babel_realtime_boss.py), khác hẳn mọi quái/boss khác của Tháp Zenith (vốn
THUẦN turn-based, chỉ tick khi có 1 lệnh thật được gõ, xem core/babel_tower.py).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước toàn dự án
(core/babel_tower.py, core/action_slots.py). URL ảnh/embed do cogs/babel_party.py
(hoặc 1 Cog xử lý real-time riêng) tự đọc từ ALICE_ASSETS bên dưới.

===================================================================
NGUỒN SỐ LIỆU — game gốc Grimlight (ảnh người dùng cung cấp), Level 70 / Skill Lv5:
===================================================================
    HP 13,869 / ATK 567 / DEF 249
    Active "Vorpal Blade" — CD 30s (gốc), 3 hit, MỖI hit = 366.02% True DMG (bỏ
        qua DEF, tính trên ATK CỦA CHÍNH ALICE), nếu mục tiêu < 20% HP -> Execute.
    Passive "Lost in Wonder" — mỗi 3 hit (đòn CHÍNH ALICE tung ra, không phải hit
        nhận vào), hồi máu ĐỒNG MINH 43.92% ATK + hồi 5 Energy. Bot KHÔNG có khái
        niệm "đồng minh"/Energy cho quái Babel -> passive gần như luôn no-op (đúng
        yêu cầu gốc "tạm bỏ qua nếu không có đồng minh"), CHỈ giữ field đếm hit để
        sẵn sàng cho tương lai nếu Tháp Zenith sau này cho quái thường đứng cạnh
        boss thật (xem apply_lost_in_wonder_tick() bên dưới — hiện luôn trả None).
    Trait 1 "Fire Affinity" — +5% ATK cho đồng minh Hỏa cùng trường (KHÔNG áp dụng,
        cùng lý do "không có đồng minh" — giữ hằng số để tương lai dùng).
    Trait 2 "Time Phase" — né tự nhiên 20% (ÁP DỤNG THẬT — xem ALICE_EVASION_CHANCE,
        cộng dồn vào công thức resolve_player_hit_on_mob() qua wiring riêng ở Cog).

===================================================================
QUY ĐỔI SANG BOT:
===================================================================
    HP  = 13,869 TUYỆT ĐỐI (ALICE_HP_ABSOLUTE) — ĐÚNG số game gốc, KHÔNG còn quy theo % trần
          Sinh Mệnh Tuần nữa. Lý do: sát thương VŨ KHÍ của người chơi là số TUYỆT ĐỐI cộng
          thẳng (data/weapons.py: 21/180/900/2800 ...), nên HP theo % trần (~220 cho tổ đội
          trần 100) bị 1 phát Tinh Anh/Huyền Thoại hạ ngay; 13,869 mới cùng thang với vũ khí.
          (spawn_mob() core/babel_tower.py đọc template["hp_absolute"]; ALICE_HP_PERCENT_OF_CAP
          chỉ còn là phương án dự phòng nếu bạn xoá hp_absolute.)
    ATK 567 — DÙNG SỐ TUYỆT ĐỐI làm sát thương GỐC cho MỌI đòn của Alice (Đánh Thường lẫn
          Skill): sát thương = 567 × (1 + ALICE_ATK_BONUS_PERCENT) × hệ số đòn (Đánh Thường
          ×1.0, mỗi hit Vorpal Blade ×VORPAL_BLADE_MULT), rồi qua variance/Block/Evade/Khiên/
          Giáp của người bị đánh như mọi quái khác (core/babel_tower.py::
          resolve_monster_hit_on_player(), đọc mob["atk_absolute"]). Không còn quy theo %
          trần Sinh Mệnh Tuần (ALICE_ATK_PERCENT đã bỏ). ⚠️ 567 tuyệt đối là số lớn so với
          trần Sinh Mệnh Tuần của người chơi -> 1 đòn thường đã rất đau, 1 hit Vorpal Blade
          (~2,075) gần như chắc chắn hạ 1 phát; chỉnh cân bằng qua ALICE_ATK_BONUS_PERCENT
          (âm để giảm) hoặc VORPAL_BLADE_MULT nếu cần.
    DEF 249 — MỚI (chốt với người dùng sau bản sửa hiển thị đầu tiên): Quái Babel trước đây
          KHÔNG có cơ chế DEF nào cả (mọi mob nhận nguyên 100% sát thương người chơi tính ra).
          Alice giờ là quái Babel ĐẦU TIÊN có DEF thật — quy đổi DEF tuyệt đối 249 sang 1 %
          GIẢM sát thương người chơi gây ra cho Alice, dùng công thức DEF/(DEF+K) tiêu chuẩn
          (K=ALICE_DEF_MITIGATION_FORMULA_K=1000, xem alice_def_mitigation_percent() bên dưới)
          — ⚠️ ASSUMPTION MỚI, bot KHÔNG có số liệu công thức DEF thật của Grimlight để quy đổi
          chính xác, K=1000 chọn sao cho DEF=249 ra ~19.9% giảm dmg: đủ để Alice "lì đòn" hơn
          quái thường nhưng KHÔNG vô hiệu hoá combat — người chơi vẫn PHẢI né Vorpal Blade
          (oneshot) thay vì đứng tank cứng ăn damage giảm. Áp dụng ở
          core/babel_tower.py::resolve_player_hit_on_mob() qua field "def_mitigation_percent"
          generic trên MobInstance (mob thường không khai field này -> mặc định 0.0, KHÔNG đổi
          hành vi cũ của bất kỳ quái nào khác). Sàn tối thiểu 1 dmg nếu đòn gốc > 0 (DEF không
          bao giờ đưa 1 đòn trúng về 0, tránh Alice miễn nhiễm hoàn toàn).
    Phần % còn lại (ASSUMPTION đã chốt với người dùng: mid-boss ĐẶC BIỆT):
    hp_percent_of_cap = 2.2   (chỉ là dự phòng, xem trên)
    VORPAL_BLADE_MULT  = 3.66 (≈ 366.02% / 100%, tỉ lệ THẬT so với đòn ATK gốc của
                                chính Alice trong game — nhân lên ATK tuyệt đối ra
                                sát thương MỖI HIT của Vorpal Blade: 567 × 3.66 ≈ 2,075
                                — 3 hit liên tiếp, mỗi hit tính riêng (giống mọi đòn
                                khác của core/babel_tower.py), xem
                                vorpal_blade_hit_damage() bên dưới).
    VORPAL_BLADE_EXECUTE_THRESHOLD = 0.20  (mục tiêu <20% trần HIỆN TẠI -> Execute:
                                hit đó đưa thẳng Sinh Mệnh Tuần về 0, KHÔNG roll dmg
                                thường nữa — xem is_execute_ready() bên dưới).
"""

ALICE_MOB_KEY = "alice_grimlight"
ALICE_NAME = "🃏 Alice (Wonderland)"
ALICE_FLOOR = 50
ALICE_REGION_KEY = "outer_rim"  # Vùng I — Ngoại Vi (Tầng 1-200), khớp data/babel_floors.py

# 📖 Mô tả cảnh bước vào Tầng 50 (nguyên văn ý người dùng cung cấp) — dùng cho embed
# #1 (floor_intro_embed) ở send_encounter_intro(), core/babel_realtime_boss.py.
ALICE_FLOOR_INTRO_TEXT = (
    "Một không gian rộng lớn hiện ra trước mắt bạn — dưới đất là các ô bàn của một "
    "trận cờ vua, xen giữa những lá bài Joker rải rác, kèm theo vệt máu dẫn một mạch "
    "đến phía đằng xa. Một cô gái đứng đó, trước mặt bạn..."
)

# ---------------------------------------------------------------
# ⚔️ STAT — quy đổi hệ % (xem docstring đầu file).
# ---------------------------------------------------------------
ALICE_HP_ABSOLUTE = 13869          # HP TUYỆT ĐỐI — đúng số game gốc Grimlight (Lv70/Skill Lv5).
ALICE_HP_PERCENT_OF_CAP = 2.2      # DỰ PHÒNG — chỉ dùng nếu template không có "hp_absolute".
ALICE_ATK_ABSOLUTE = 567           # ATK GỐC TUYỆT ĐỐI (game gốc Lv70) — base cho MỌI đòn của Alice
                                     # (Đánh Thường ×1.0, Vorpal Blade ×VORPAL_BLADE_MULT).
ALICE_ATK_BONUS_PERCENT = 0.0      # Bonus ATK cộng thêm lên base (0.10 = +10%, âm = giảm) — mặc
                                     # định 0 = đúng 567. Dùng để tinh chỉnh cân bằng/buff sau này.
ALICE_MOVEMENT = "melee"  # Trường Kiếm — class cận chiến thật.

# ---------------------------------------------------------------
# 🛡️ DEF 249 — MỚI, xem docstring đầu file mục "DEF 249" để biết lý do/ASSUMPTION công thức.
# ---------------------------------------------------------------
ALICE_DEF_ABSOLUTE = 249            # DEF TUYỆT ĐỐI — đúng số game gốc, CHỈ dùng để quy đổi
                                      # ra % giảm dmg bên dưới + hiển thị ở info card.
ALICE_DEF_MITIGATION_FORMULA_K = 1000.0  # Hằng số K công thức DEF/(DEF+K) — ASSUMPTION,
                                           # chọn để DEF=249 ra ~19.9% giảm dmg (xem docstring).

# ---------------------------------------------------------------
# 🗡️ VORPAL BLADE — 2 dạng Ranged (Air Slash x3) / Melee (chém áp sát x3).
# ---------------------------------------------------------------
VORPAL_BLADE_MULT = 3.66
VORPAL_BLADE_HITS = 3
VORPAL_BLADE_EXECUTE_THRESHOLD = 0.20   # % trần HIỆN TẠI, dưới mức này -> Execute.
VORPAL_BLADE_CD_ACTIONS = 5            # hồi chiêu sau 10 HÀNH ĐỘNG của người chơi
                                          # (move/attack/kynang/... bất kỳ) — ĐÃ quy
                                          # đổi từ 30s gốc sang turn-based theo đúng
                                          # thoả thuận với người dùng, KHÔNG dùng
                                          # đồng hồ thật cho phần CD này (chỉ 2 pha
                                          # telegraph bên dưới mới dùng giây thật).

# Air Slash (Ranged): 3 đòn TUẦN TỰ, mỗi đòn "bay" qua nhiều ô toạ độ, delay 2s
# thật/ô di chuyển trước khi tới đích — người chơi phải RỜI Ô đang bị đánh dấu
# trong lúc đếm giờ để né.
AIR_SLASH_TRAVEL_SECONDS = 7.0      # giây thật / lần "tick" embed di chuyển của Air Slash.
AIR_SLASH_HIT_DELAY_SECONDS = 7.0   # giây thật TỪ LÚC tung đòn tới lúc đòn "chạm" ô đích.

# Melee (dịch chuyển cận chiến): cảnh báo "cảm nhận nguy hiểm" 5s thật — không rời
# xa Alice quá MELEE_WARNING_SAFE_DISTANCE ô trong 5s đó -> ăn đủ 3 hit.
MELEE_WARNING_SECONDS = 6.0
MELEE_WARNING_SAFE_DISTANCE = 2.0   # bước — phải cách xa vị trí báo động >= mức này.

# ---------------------------------------------------------------
# 🏃 TIẾP CẬN + ĐÁNH THƯỜNG (core/babel_realtime_boss.py::_approach_and_basic_attack,
# nhịp KHI KHÔNG có telegraph Vorpal Blade nào đang bay) — Alice là mid-boss TẦM XA,
# không nên bị ép áp sát MELEE_RANGE=1 ô như quái cận chiến thường của
# core/babel_tower.py mới đánh thường được; đặt NGANG BẰNG RANGED_RANGE=11 ô (giá trị
# "11" của quái tầm xa/người chơi bên core/babel_tower.py — KHÔNG import trực tiếp
# bt ở đây để tránh vòng lặp import với core/babel_realtime_boss.py, chỉ chép số).
# _approach_and_basic_attack() đọc field này qua getattr(profile, ...), fallback về
# bt.MELEE_RANGE cũ nếu 1 profile real-time khác sau này KHÔNG khai báo field này.
# ---------------------------------------------------------------
ALICE_BASIC_ATTACK_RANGE = 1.0     # ô — khớp core/babel_tower.py::RANGED_RANGE.

# ---------------------------------------------------------------
# 🗡️ DROP VŨ KHÍ CAO CẤP — Tinh Anh (Rare) / Huyền Thoại (Legendary) CHỈ rơi từ quái,
# KHÔNG bán ở shop trang bị (WEAPON_TIERS[...]["shop_price"] = None, data/weapons.py).
# Roll khi tổ đội DỌN SẠCH tầng Alice (cogs/babel_party.py::_roll_boss_gear_drops()),
# ĐỘC LẬP cho TỪNG người còn trong tổ đội lúc đó, MỖI dòng roll RIÊNG (1 người có thể
# trúng nhiều dòng cùng lúc). Trúng dòng nào -> rơi ĐÚNG 1 món ngẫu nhiên đều trong
# (class_key, tier) đó, hoặc trong `items` nếu khai báo (danh sách item_key cụ thể).
#   class_key : khoá trường phái trong data/weapons.py::WEAPON_CLASSES
#   tier      : "tinh_anh" | "huyen_thoai"
#   chance    : xác suất 0.0-1.0 cho RIÊNG dòng này, MỖI người
#   items     : (tuỳ chọn) giới hạn pool — VD ["katana_huyen_thoai_03", ...]
# ⚠️ Số dưới là mức KHỞI ĐIỂM đề xuất, chỉnh tự do — nền tham chiếu: rơi thường (mọi quái)
# Tinh Anh ~10% / Huyền Thoại ~2% CHIA cho 18 trường phái, nên mỗi dòng dưới đã cao hơn hẳn.
# ---------------------------------------------------------------
ALICE_GEAR_DROPS: list[dict] = [
    {"class_key": "longsword", "tier": "tinh_anh",    "chance": 0.15},
    {"class_key": "katana",    "tier": "tinh_anh",    "chance": 0.15},
    {"class_key": "longsword", "tier": "huyen_thoai", "chance": 0.03},
    {"class_key": "katana",    "tier": "huyen_thoai", "chance": 0.03},
]

# Nhịp "1 hành động" của Alice khi rảnh (approach/talk/check Vorpal Blade CD) —
# hiện DÙNG CHUNG core/babel_realtime_boss.py::ALICE_IDLE_ACTION_INTERVAL_SECONDS
# (6.0s, hardcode cấp ENGINE vì mọi nhánh idle — nói chuyện/tiếp cận/check CD — tick
# CÙNG 1 mốc next_idle_action_at, tách riêng nhịp approach cần refactor engine).
# ⚠️ Muốn ĐỔI riêng số giây "nó tiến tới" (approach) mà KHÔNG đụng nhịp nói
# chuyện/Vorpal Blade: sửa trực tiếp hằng số đó, giá trị hiện tại 6.0s/bước — hoặc
# cho tôi biết muốn tăng/giảm bao nhiêu để tôi tách riêng field theo profile này.

# ---------------------------------------------------------------
# 🎭 TRAIT 2 "Time Phase" — 20% evasion THẬT, áp dụng cho MỌI đòn người chơi nhắm
# vào Alice (Đánh Thường/Skill/Vorpal Blade phản đòn nếu có) — Cog gọi hàm này
# TRƯỚC khi gọi resolve_player_hit_on_mob() của core/babel_tower.py, roll trước 1
# bước: né được thì bỏ qua thẳng, KHÔNG gọi hàm resolve gốc.
# ---------------------------------------------------------------
ALICE_EVASION_CHANCE = 0.20

# Trait 1 "Fire Affinity" (+5% ATK đồng minh Hỏa cùng trường) — GIỮ HẰNG SỐ, KHÔNG
# wiring thật (không có khái niệm đồng minh cho quái Babel) — xem docstring đầu file.
ALICE_FIRE_ALLY_ATK_BONUS = 0.05

# Passive "Lost in Wonder" — GIỮ HẰNG SỐ, KHÔNG wiring thật cùng lý do.
ALICE_PASSIVE_HEAL_ALLY_ATK_PERCENT = 0.4392
ALICE_PASSIVE_HIT_TRIGGER = 3
ALICE_PASSIVE_ENERGY_GAIN = 5

# ---------------------------------------------------------------
# 💬 THOẠI — random khi tới lượt "nói chuyện" (xem core/babel_realtime_boss.py).
# ---------------------------------------------------------------
ALICE_TALK_LINES: list[str] = [
    "Going out? Not meeting any of your other heroes, I hope?",
    "In the fairy tale books I used to read, they were full of impossibilities. "
    "And now look! I'm in a story of my own!",
    "Just hold on a second! I'll follow you as far as I can!",
]
ALICE_TALK_CHANCE = 0.175  # ~15-20%, xem docstring đầu file — random mỗi lượt Alice hành động.

# ---------------------------------------------------------------
# 🖼️ ASSETS — toàn bộ URL ảnh/embed theo TỪNG trạng thái (người dùng cung cấp).
# ⚠️ 3 field đầu (`floor_intro_embed`, `info_card`, `idle`) ĐÃ SỬA LẠI đúng thứ tự
# 3 embed người dùng mô tả khi bước vào Tầng 50 (xem send_encounter_intro() ở
# core/babel_realtime_boss.py):
#     1. Mô tả cảnh bước vào tầng (bàn cờ vua, lá bài Joker, vệt máu...) kèm
#        `floor_intro_embed` (ảnh Reddit) — GỬI 1 LẦN lúc Post Tầng vừa tạo.
#     2. "Bảng thông tin mid boss" (stat/skill, giống ảnh chụp người dùng cung cấp)
#        kèm `info_card` (ảnh static.wikia) — gửi NGAY SAU embed #1.
#     3. 2 embed CÒN LẠI (tên+stats+`idle`, và map tọa độ+`map_embed`) — `idle` là
#        URL người chơi TỰ THÊM sau (chưa có lúc soạn module này, giống hệt
#        `move_embed`) — để None, Cog tự bỏ qua set_image nếu None (KHÔNG lỗi, xem
#        quy ước data/armor.py::ARMOR_ITEM_IMAGE_OVERRIDES). `idle` cũng là ảnh
#        đại diện quái trên map/status (build_alice_template()["image_url"]) — tới
#        khi có URL thật, Alice tạm KHÔNG hiện thumbnail ở /babel_status (an toàn,
#        không lỗi, các nơi đọc image_url đều tự kiểm `.get("image_url")`).
#
# 🩹 BẢN TRƯỚC gán NGƯỢC: "info_card" = ảnh Reddit, "idle" = ảnh static.wikia — SAI
# so với đúng thứ tự người dùng mô tả (ảnh static.wikia thuộc bảng thông tin mid
# boss = embed #2, ảnh Reddit thuộc mô tả bước vào tầng = embed #1, "idle" chưa hề
# được cung cấp URL nào). Đã sửa lại đúng ở bản này.
# ---------------------------------------------------------------
ALICE_ASSETS: dict[str, str | None] = {
    "floor_intro_embed": "https://external-preview.redd.it/alice-by-%F0%9D%91%B3%F0%9D%91%B0%F0%9D%91%A8%F0%9D%91%BB%F0%9D%91%AC-grimlight-v0-EOR4JWpQS-UbGOle4l3-ptJ4dvqADn-vt_cfzLz9vYw.jpg?width=640&crop=smart&auto=webp&s=67a9679b280a152d353e094f27a2cc4021d6af2c",
    "info_card": "https://static.wikia.nocookie.net/grimlight/images/8/82/Alice.png/revision/latest?cb=20220809210213",
    "idle": "https://cdn.discordapp.com/attachments/1517544848918450191/1550486736411557898/alice_idle.gif?ex=6aae82cc&is=6aad314c&hm=a0ba5df2d0445372eb116f75c7f0bb62a1ab431d24a8a7b60f1a9ed64346987c&",  # người chơi tự thêm sau — xem ghi chú ở trên.
    "map_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6371.gif?updated=1770332497",
    "move_embed": "https://cdn.discordapp.com/attachments/1517544848918450191/1550486898689048637/Mobile_-_Grimlight_-_A_Tale_of_Dreams_-_Alice_-_Chibi_-_Move.gif?ex=6aae82f3&is=6aad3173&hm=e0c41d9b1e52d14787d073223fa99550f66c7b93eb28df41adbb5aa9c528690b&",  # người chơi tự thêm sau.
    "atk_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6365.gif?updated=1770332472",
    "hit_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6370.gif?updated=1770332492",
    "death_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6368.gif?updated=1770332485",
    "air_slash_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6380.gif?updated=1770332533",
    "melee_chem_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6379.gif?updated=1770332529",
    "passive_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6379.gif?updated=1770332529",
    "stun_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6373.gif?updated=1770332502",
    "thinking_embed": "https://www.spriters-resource.com/media/gifs/6/516713-6373.gif?updated=1770332502",
}


# ---------------------------------------------------------------
# 📇 REGISTRY tra theo mob_key STRING — dùng bởi core/babel_tower.py khi đọc
# data/babel_floors.py::BABEL_REGIONS[...]["mid_boss_floor_overrides"] (chỉ lưu
# đúng 1 chuỗi key, KHÔNG lưu template thật ở tầng data — xem docstring ở đó).
# Boss real-time MỚI sau này (nếu có) chỉ cần thêm 1 dòng vào dict này, KHÔNG cần
# sửa core/babel_tower.py.
# ---------------------------------------------------------------
def get_realtime_mob_template(mob_key: str) -> dict | None:
    """Trả về template TƯƠNG THÍCH spawn_mob() cho `mob_key`, None nếu key lạ."""
    builders = {ALICE_MOB_KEY: build_alice_template}
    builder = builders.get(mob_key)
    return builder() if builder is not None else None


def build_alice_template() -> dict:
    """1 'template' TƯƠNG THÍCH data/babel_floors.py (đủ field core/babel_tower.py::
    spawn_mob() cần) — dùng để Alice spawn ra đúng 1 MobInstance chuẩn (HP/ATK/vị
    trí/is_mob_alive()/resolve_player_hit_on_mob() core cũ dùng lại được 100%,
    /babel_status hiện đúng thanh máu), CHỈ khác ở chỗ AI tấn công/telegraph được
    ĐIỀU KHIỂN RIÊNG bởi core/babel_realtime_boss.py thay vì
    core/babel_tower.py::mob_self_attack()/advance_idle_mobs() mặc định."""
    return {
        "name": ALICE_NAME,
        "image_url": ALICE_ASSETS["idle"],
        "movement": ALICE_MOVEMENT,
        "hp_absolute": ALICE_HP_ABSOLUTE,
        "hp_percent_of_cap": ALICE_HP_PERCENT_OF_CAP,
        "atk_absolute": alice_effective_atk(),  # ATK tuyệt đối (567 + bonus) — engine dùng thẳng, không nhân trần.
        "is_boss": True,
        "is_final_boss": False,
        # Đánh dấu riêng để cogs/babel_party.py biết ĐÂY LÀ Alice (rẽ nhánh sang
        # engine real-time) — field lạ, core/babel_tower.py::spawn_mob() bỏ qua vì
        # nó chỉ đọc đúng các key mình cần, KHÔNG raise lỗi field thừa.
        "is_realtime_boss": True,
        "realtime_profile_key": ALICE_MOB_KEY,
        # 🎭 Trait 2 "Time Phase" — né tự nhiên 20% MỌI đòn người chơi nhắm vào Alice,
        # đọc trực tiếp bởi core/babel_tower.py::resolve_player_hit_on_mob() (field
        # "evasion_chance", generic — mob thường không khai field này = mặc định 0.0,
        # không né). ⚠️ CẦN core/babel_tower.py::spawn_mob() copy field này từ
        # template vào MobInstance thật (đã sửa — trước đó spawn_mob() dựng dict MỚI,
        # bỏ rơi field lạ, evasion sẽ luôn = 0 dù khai ở đây).
        "evasion_chance": ALICE_EVASION_CHANCE,
        # 🛡️ DEF 249 (MỚI) — % giảm sát thương người chơi gây cho Alice, đọc trực tiếp
        # bởi core/babel_tower.py::resolve_player_hit_on_mob() qua field
        # "def_mitigation_percent" generic (mob thường không khai field này -> mặc
        # định 0.0, KHÔNG né/giảm gì — hành vi cũ y hệt). ⚠️ CẦN
        # core/babel_tower.py::spawn_mob() copy field này từ template vào MobInstance
        # thật, giống hệt cách "evasion_chance" đã được sửa trước đó (xem
        # docstring spawn_mob()) — nếu không copy, DEF sẽ luôn = 0 dù khai ở đây.
        "def_absolute": ALICE_DEF_ABSOLUTE,
        "def_mitigation_percent": alice_def_mitigation_percent(),
    }


def alice_def_mitigation_percent() -> float:
    """% GIẢM sát thương người chơi gây cho Alice, quy đổi từ DEF TUYỆT ĐỐI (249)
    qua công thức DEF/(DEF+K) — xem docstring đầu file mục "DEF 249" (ASSUMPTION
    công thức, K=ALICE_DEF_MITIGATION_FORMULA_K). Trả về 1 số 0.0-1.0 (VD 0.199 =
    giảm 19.9%), dùng THẲNG làm `mob["def_mitigation_percent"]`."""
    return ALICE_DEF_ABSOLUTE / (ALICE_DEF_ABSOLUTE + ALICE_DEF_MITIGATION_FORMULA_K)


def alice_effective_atk() -> float:
    """ATK thật của Alice = ALICE_ATK_ABSOLUTE × (1 + ALICE_ATK_BONUS_PERCENT). Mặc định = 567."""
    return ALICE_ATK_ABSOLUTE * (1.0 + ALICE_ATK_BONUS_PERCENT)


def vorpal_blade_hit_damage() -> float:
    """Sát thương GỐC (trước variance/Block/Khiên/Giáp) của MỖI hit Vorpal Blade =
    ATK hiệu dụng × VORPAL_BLADE_MULT (≈ 567 × 3.66 ≈ 2,075). Engine không gọi hàm này —
    nó truyền `damage_multiplier=VORPAL_BLADE_MULT` vào resolve_monster_hit_on_player();
    hàm này chỉ để hiển thị/debug/cân bằng."""
    return alice_effective_atk() * VORPAL_BLADE_MULT


def is_execute_ready(target_hp_percent_of_cap: float) -> bool:
    """True nếu mục tiêu đang có % Sinh Mệnh Tuần (so với TRẦN, 0.0-1.0+) THẤP HƠN
    ngưỡng Execute — Vorpal Blade sẽ đưa thẳng về 0 thay vì roll dmg thường."""
    return target_hp_percent_of_cap < VORPAL_BLADE_EXECUTE_THRESHOLD


def apply_lost_in_wonder_tick(hits_landed_total: int) -> dict | None:
    """Gọi mỗi khi Alice VỪA tung trúng 1 hit (Đánh Thường/Vorpal Blade) — trả về
    1 dict mô tả hiệu ứng NẾU đủ mốc ALICE_PASSIVE_HIT_TRIGGER (hiện KHÔNG áp dụng
    gì thật, chỉ trả metadata để Cog build embed 'passive_embed' cho có không khí,
    KHÔNG cộng máu/Energy thật cho bất kỳ ai — Tháp Zenith không có khái niệm đồng
    minh của quái/Energy). Trả None nếu chưa đủ mốc."""
    if hits_landed_total <= 0 or hits_landed_total % ALICE_PASSIVE_HIT_TRIGGER != 0:
        return None
    return {
        "flavor": "Lost in Wonder — không có đồng minh nào ở đây để hồi máu, hiệu ứng trôi qua vô ích.",
        "would_have_healed_percent": ALICE_PASSIVE_HEAL_ALLY_ATK_PERCENT,
        "would_have_gained_energy": ALICE_PASSIVE_ENERGY_GAIN,
    }