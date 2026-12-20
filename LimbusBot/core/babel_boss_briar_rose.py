"""core/babel_boss_briar_rose.py

Data-driven PROFILE cho mid-boss ĐẶC BIỆT "Briar Rose" (Tầng 100, Vùng I —
Ngoại Vi, data/babel_floors.py) — mid-boss real-time THỨ HAI (sau Alice, Tầng 50,
core/babel_boss_alice.py), chạy CHUNG engine core/babel_realtime_boss.py.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước toàn dự án,
giống hệt core/babel_boss_alice.py. URL ảnh/embed do core/babel_realtime_boss.py
tự đọc từ BOSS_ASSETS bên dưới.

===================================================================
⚠️ QUAN TRỌNG — PHẠM VI FILE NÀY:
===================================================================
File này CHỈ là profile dữ liệu (stat/skill/asset/thoại), giống HỆT vai trò của
core/babel_boss_alice.py. Để Briar Rose thật sự hoạt động trong trận, CẦN sửa
thêm core/babel_realtime_boss.py (đăng ký vào BOSS_PROFILES + xử lý các cơ chế
MỚI mà Alice không có — xem mục "CẦN TÍCH HỢP ENGINE" ở cuối file này). Bản vá
core/babel_realtime_boss.py đi kèm (nếu có trong cùng đợt giao file) đã cố gắng
xử lý phần LỚN các cơ chế dưới, nhưng 2 phần sau đây KHÔNG thể tự nối dây chắc
chắn nếu thiếu code gốc của core/babel_tower.py, data/babel_floors.py,
core/field_position.py, core/field_map_render.py, cogs/babel_party.py (những
file này KHÔNG có trong bộ 2 file tham chiếu "F50 Alice" người dùng cung cấp):
    1. Địa hình gai (thorn patch / dense thorn patch) — đây là hazard TĨNH của
       BẢN ĐỒ tầng (không phải kỹ năng boss tung ra), cần hệ thống "ô địa hình"
       mà tôi không thấy trong core/babel_tower.py hiện có.
    2. Debuff -70% tốc độ di chuyển / -30% tốc độ đánh 10s lên NGƯỜI CHƠI khi
       trúng gai — cần biết chính xác nơi bot đọc "tốc độ di chuyển"/"tốc độ
       đánh" của người chơi (VD cooldown giữa 2 lệnh !babel_move/!attack) để áp
       hệ số làm chậm — không thấy hàm này trong 2 file tham chiếu.
Cả 2 mục trên tôi đã viết SẴN hàm tính toán thuần (pure function, không phụ
thuộc gì ngoài input số) để bất kỳ ai nối dây cũng chỉ cần gọi đúng hàm, KHÔNG
phải tự làm lại công thức — xem cuối file.

===================================================================
NGUỒN SỐ LIỆU — game gốc Grimlight (ảnh người dùng cung cấp), Level 70 / Skill Lv5:
===================================================================
    HP 15,890 / ATK 363 / DEF 385
    Active "Entangle" — CD gốc 25s, gây 219.6% SÁT THƯƠNG DỰA TRÊN DEF CỦA CHÍNH
        BRIAR ROSE (khác Alice — Vorpal Blade dựa trên ATK) trong 1 khu vực rộng,
        mục tiêu trúng đòn bị giảm 70% tốc độ di chuyển + giảm 30% tốc độ đánh
        trong 10 giây.
    Passive "Vine Barrier" — mỗi 2 lần ĐÁNH TRÚNG mục tiêu, tăng 29.28% DEF cho
        BẢN THÂN Briar Rose trong 20 giây (tối đa cộng dồn 3 lần = tối đa +87.84%
        DEF cùng lúc).
    Trait 1 "Thorns" — TỰ ĐỘNG, phản lại 20% sát thương NHẬN VÀO cho người vừa
        đánh trúng Briar Rose (ÁP DỤNG THẬT — khác Trait "Fire Affinity" của
        Alice vốn không có đồng minh để áp).
    Trait 2 "Rejuvenation" — TỰ ĐỘNG, hồi 2% Sinh Mệnh Tối Đa của CHÍNH Briar
        Rose mỗi 3 giây thật (ÁP DỤNG THẬT).

===================================================================
QUY ĐỔI SANG BOT (theo ĐÚNG mô tả cơ chế người dùng cung cấp, không phải suy
diễn tự do — phần nào là ASSUMPTION được ghi rõ ràng "ASSUMPTION" bên dưới):
===================================================================
    HP  = 15,890 TUYỆT ĐỐI (giống cách Alice quy đổi — cùng thang với vũ khí
          tuyệt đối của người chơi, xem docstring core/babel_boss_alice.py).
    ATK = 363 TUYỆT ĐỐI — dùng cho phần "dmg base ban đầu của Briar Rose" mà
          người dùng mô tả CỘNG THÊM vào sát thương của Entangle (xem
          entangle_hit_damage() bên dưới: tổng dmg = ATK gốc (đánh thường) +
          sát thương Entangle riêng, ĐÚNG câu người dùng: "nhận lượng dmg như
          trên ảnh skill KẾT HỢP VỚI dmg base ban đầu của briar rose").
    DEF = 385 TUYỆT ĐỐI — DÙNG 2 VAI TRÒ KHÁC NHAU, đừng nhầm lẫn:
          (a) Như Alice: quy đổi ra % GIẢM sát thương người chơi gây cho Briar
              Rose (công thức DEF/(DEF+K), K=1000 — GIỮ NGUYÊN hằng số K của
              Alice để nhất quán độ khó giữa 2 boss, xem
              briar_rose_def_mitigation_percent()).
          (b) MỚI — DEF còn là CĂN CỨ tính sát thương của Entangle: 219.6% DEF
              tuyệt đối (385 × 2.196 ≈ 845), ĐÚNG số trên ảnh skill người dùng
              chụp ("Deals 219.6% DEF DMG"), KHÔNG dùng ATK như Vorpal Blade
              của Alice — xem entangle_skill_only_damage().
    ASSUMPTION (đã CHỐT theo đúng lời người dùng, không tự suy diễn thêm):
        - CD Entangle: người dùng yêu cầu RÕ "cd sau 2 hành động liên tiếp của
          người chơi" (KHÔNG dùng 25s gốc trong ảnh) — quy đổi turn-based giống
          Alice (VORPAL_BLADE_CD_ACTIONS=5), ở đây = ENTANGLE_CD_ACTIONS = 2.
        - 2 kiểu cast: (1) "đường gai mọc xuyên đất" — CHẮC CHẮN xảy ra lúc Briar
          Rose vừa tỉnh (giống hệt cơ chế Air Slash của Alice: 1 đường thẳng từ
          vị trí boss xuyên qua người chơi, có bề ngang, phải RỜI KHỎI đường đó
          để né); (2) "vùng ô đỏ 1x1/2x2/3x3 random trên bản đồ" — khu vực gai
          trồi lên nhiều chỗ CÙNG LÚC, khác Air Slash ở chỗ KHÔNG phải 1 đường
          mà là NHIỀU khối vuông rời rạc — người chơi né bằng cách KHÔNG đứng
          trong bất kỳ khối nào lúc gai trồi lên. Cả 2 kiểu ĐỀU dùng chung công
          thức sát thương/debuff Entangle ở trên khi trúng.
        - Thời gian "bay tới" kiểu (1) — ĐÃ CHỐT = 7 giây (ROOT_SPIKE_HIT_DELAY_SECONDS,
          KHÔNG còn là ASSUMPTION mượn tạm của Alice — người dùng xác nhận giữ đúng
          số này). Thời gian cảnh báo kiểu (2) (SPIKE_FIELD_WARNING_SECONDS = 5s)
          VẪN là ASSUMPTION thuần tuý, chưa được xác nhận riêng.
        - Số lượng khối đỏ mỗi lần tung kiểu cast (2): ASSUMPTION 4-7 khối/lần
          (SPIKE_FIELD_ZONE_COUNT_RANGE), kích thước random đều trong {1x1, 2x2,
          3x3} (SPIKE_FIELD_ZONE_SIZES) — ĐÚNG 3 kích thước người dùng liệt kê.
        - Briar Rose ĐỨNG YÊN tuyệt đối (STATIONARY=True) — không tiến lại gần,
          không đánh thường tầm gần như Alice, ĐÚNG câu "Trong quá trình tương
          tác với người chơi, boss sẽ luôn đứng yên".
        - ⚠️ AGGRO_RANGE = 11 ô — CON SỐ NÀY KHÔNG CÒN QUYẾT ĐỊNH LÚC TỈNH DẬY NỮA
          (bản cập nhật SAU, theo yêu cầu mới của người dùng): thay vì quét bán kính
          mỗi giây, Briar Rose giờ tỉnh dậy NGAY khi người chơi có HÀNH ĐỘNG ĐẦU
          TIÊN trên Tầng 100 (bất kể đang đứng cách bao xa) — xem
          core/babel_realtime_boss.py::register_player_action()/_tick_stationary_boss().
          Giữ lại hằng số này làm dead constant (không xoá, tránh lỗi AttributeError
          ở bất kỳ chỗ nào lỡ còn đọc profile.AGGRO_RANGE) — KHÔNG dùng cho wake nữa.
        - Talk chance dùng lại 17.5% của Alice (TALK_CHANCE) — KHÔNG có số cụ
          thể nào khác được yêu cầu, ASSUMPTION giữ nguyên nhịp độ thoại.
"""

BOSS_MOB_KEY = "briar_rose_grimlight"
BOSS_NAME = "🌹 Briar Rose"
BOSS_FLOOR = 100
BOSS_REGION_KEY = "outer_rim"  # Vùng I — Ngoại Vi (Tầng 1-200, data/babel_floors.py)
                                 # ⚠️ Tầng 100 nằm trong khoảng này theo đúng quy ước
                                 # đã dùng cho Alice (Tầng 50) — CẦN người có
                                 # data/babel_floors.py xác nhận lại region_key thật
                                 # nếu Vùng I sau này bị chia lại phạm vi tầng khác đi.
BOSS_ELEMENT = "Mộc Nguyên Tố"   # chỉ để hiển thị/flavor — KHÔNG có hệ thống nguyên tố
                                  # thật cho quái Babel (giống "Fire Affinity" của Alice).
BOSS_CLASS_DISPLAY = "Không"    # "Class: Không" theo ảnh info card gốc — hiển thị thôi.

# ---------------------------------------------------------------
# 🎁 DROP TRANG BỊ CAO CẤP (Giáp + Phụ Kiện + Khiên) — mirror cơ chế đã có của
# babel_boss_alice.ALICE_GEAR_DROPS (đọc bởi cogs/babel_party.py::
# BOSS_GEAR_DROP_TABLES / _roll_boss_gear_drops()), NHƯNG thêm field "kind" mới
# ("armor"/"accessory"/"shield") để hàm đó biết tra database đúng loại thay vì mặc
# định data/weapons.py (weapon vẫn là default nếu thiếu "kind", nên
# bảng CŨ của Alice không cần sửa gì).
#   - "tier": dùng ĐÚNG tier-key chung 3 file data (xem docstring data/armor.py:
#     "3 file data dùng CHUNG 1 thang") — ở đây chỉ roll 2 tier CAO ("tinh_anh",
#     "huyen_thoai") vì đây là 2 tier KHÔNG bán ở shop trang bị (shop_price=None,
#     xem data/armor.py::ARMOR_TIERS), giống ĐÚNG lý do Alice chỉ rơi Vũ Khí ở 2
#     tier này (comment gốc "Tinh Anh/Huyền Thoại không bán ở shop trang bị nên
#     chỉ có thể có từ drop", cogs/babel_party.py).
#   - Không khai "items" cụ thể (khác vài dòng có thể có của Alice) — để
#     _roll_boss_gear_drops() tự lấy TOÀN BỘ item thật đúng tier đó qua
#     data.armor.armor_keys_by_tier(tier) / data.accessories.accessories_by_archetype()
#     (gộp mọi archetype phụ kiện) hoặc SHIELDS (khiên), roll đều trong pool khi trúng.
#   - "chance": ⚠️ ASSUMPTION THUẦN (CHƯA CÓ SỐ CHỐT từ người dùng cho Briar Rose,
#     khác các con số stat/skill ở trên đều lấy từ ảnh gốc) — tạm đặt THẤP hơn tier
#     dưới, ĐÚNG tinh thần "huyền thoại hiếm hơn tinh anh". Muốn cân lại độ hiếm ->
#     CHỈ cần sửa 6 số "chance" bên dưới, không đụng gì khác.
# ---------------------------------------------------------------
BRIAR_ROSE_GEAR_DROPS: list[dict] = [
    {"kind": "armor", "tier": "tinh_anh", "chance": 0.10},
    {"kind": "armor", "tier": "huyen_thoai", "chance": 0.03},
    {"kind": "accessory", "tier": "tinh_anh", "chance": 0.10},
    {"kind": "accessory", "tier": "huyen_thoai", "chance": 0.03},
    {"kind": "shield", "tier": "tinh_anh", "chance": 0.10},
    {"kind": "shield", "tier": "huyen_thoai", "chance": 0.03},
]

# 📖 Mô tả cảnh bước vào Tầng 100 (nguyên văn ý người dùng cung cấp) — dùng cho
# embed #1 (floor_intro_embed) ở send_encounter_intro(), core/babel_realtime_boss.py.
BOSS_FLOOR_INTRO_TEXT = (
    "Khi bạn bước vào tầng 100, một không gian rộng lớn hiện ra trước mắt bạn — "
    "các cành leo hoa hồng to lớn chằng chịt xen kín từng lối đi, gai của chúng "
    "gần như phủ khắp nơi và che khuất bóng tối. Tất cả các cành gần như hướng về "
    "một nơi, một khoảng trống duy nhất phủ đầy ánh sáng."
)

# ---------------------------------------------------------------
# ⚔️ STAT — xem mục "QUY ĐỔI SANG BOT" ở docstring đầu file.
# ---------------------------------------------------------------
BOSS_HP_ABSOLUTE = 15890
BOSS_ATK_ABSOLUTE = 363
BOSS_ATK_BONUS_PERCENT = 0.0        # dự phòng cân bằng sau này, mặc định 0 = đúng 363.
BOSS_DEF_ABSOLUTE = 385
BOSS_DEF_MITIGATION_FORMULA_K = 1000.0  # GIỮ NGUYÊN K của Alice để nhất quán độ khó.
BOSS_EVASION_CHANCE = 0.0            # không có trait né nào được mô tả cho Briar Rose.
BOSS_MOVEMENT = "stationary"         # "Class: Không" + luôn đứng yên khi giao tranh.
STATIONARY = True                    # cờ để engine biết KHÔNG được cho boss này di chuyển/
                                       # tiếp cận/đánh thường tầm gần kiểu Alice.
AGGRO_RANGE = 11.0                   # ⚠️ DEAD CONSTANT — KHÔNG còn quyết định lúc tỉnh
                                       # dậy (giờ tỉnh theo hành động đầu tiên, xem docstring
                                       # đầu file + core/babel_realtime_boss.py). Giữ lại chỉ
                                       # để tránh AttributeError nếu còn nơi nào đọc.

# ---------------------------------------------------------------
# 🗡️ ENTANGLE — active duy nhất, 2 KIỂU CAST (line / field), CÙNG công thức sát
# thương + debuff khi trúng.
# ---------------------------------------------------------------
ENTANGLE_ORIGINAL_CD_SECONDS = 25.0   # số GỐC trong game (chỉ để tham chiếu/hiển thị).
ENTANGLE_CD_ACTIONS = 2               # ⚠️ CD THẬT dùng trong bot — theo YÊU CẦU RÕ của
                                        # người dùng ("sau 2 hành động liên tiếp của người
                                        # chơi"), quy đổi turn-based giống
                                        # core/babel_boss_alice.py::VORPAL_BLADE_CD_ACTIONS
                                        # nhưng ngắn hơn nhiều (Alice = 5).
ENTANGLE_DEF_MULT = 2.196             # 219.6% DEF TUYỆT ĐỐI của CHÍNH Briar Rose (KHÔNG
                                        # phải ATK) — đúng số trên ảnh skill "Entangle".
ENTANGLE_MOV_DEBUFF_PERCENT = 0.70    # -70% tốc độ di chuyển khi trúng gai.
ENTANGLE_ATKSPD_DEBUFF_PERCENT = 0.30 # -30% tốc độ đánh khi trúng gai.
ENTANGLE_DEBUFF_DURATION_SECONDS = 10.0

CAST_KIND_LINE = "root_spike_line"    # kiểu (1) — CHẮC CHẮN xảy ra lúc vừa tỉnh, có thể
                                        # tung lại nhiều lần sau đó.
CAST_KIND_FIELD = "spike_field"       # kiểu (2) — nhiều khối vuông đỏ random trên bản đồ.

# Kiểu (1) — đường gai mọc xuyên đất đi tới người chơi, y hệt cơ chế Air Slash của
# Alice (1 đường Bresenham từ vị trí boss xuyên qua người chơi, có bề ngang, người
# chơi phải RỜI KHỎI TOÀN BỘ đường đó trước khi hết giờ để né).
ROOT_SPIKE_LINE_WIDTH = 3             # ASSUMPTION — mượn đúng bề ngang Air Slash (3 ô).
ROOT_SPIKE_HIT_DELAY_SECONDS = 7.0    # ASSUMPTION — mượn đúng số giây Air Slash của Alice
                                        # (KHÔNG có số cụ thể nào được yêu cầu cho Briar Rose).
ROOT_SPIKE_HITS = 1                   # 1 đòn/lần cast (khác Vorpal Blade Alice 3 hit/lần) —
                                        # ĐÚNG mô tả "tung MỘT đường gai", không phải combo.

# Kiểu (2) — nhiều khối vuông đỏ (1x1/2x2/3x3) random toạ độ, cảnh báo trước rồi
# gai trồi lên đồng loạt; người chơi né bằng cách KHÔNG đứng trong bất kỳ khối nào.
SPIKE_FIELD_ZONE_SIZES = (1, 2, 3)          # đúng 3 kích thước người dùng liệt kê.
SPIKE_FIELD_ZONE_COUNT_RANGE = (4, 7)       # ASSUMPTION — số khối random mỗi lần cast.
SPIKE_FIELD_WARNING_SECONDS = 7.0           # ASSUMPTION — thời gian cảnh báo trước khi
                                              # gai thật sự trồi lên gây sát thương.

# ---------------------------------------------------------------
# 🩹 PASSIVE "Vine Barrier" — mỗi 2 đòn ĐÁNH TRÚNG mục tiêu (không phải mỗi 2
# đòn NHẬN VÀO), tăng DEF của CHÍNH Briar Rose, cộng dồn tối đa 3 lần, mỗi lần
# hết hạn riêng sau 20s (KHÔNG refresh toàn bộ stack khi có stack mới — mượn
# đúng quy ước "mỗi 3 hit" đếm dồn của Alice::apply_lost_in_wonder_tick(), chỉ
# khác là ở đây có hiệu lực THẬT, không phải no-op).
# ---------------------------------------------------------------
VINE_BARRIER_HIT_TRIGGER = 2
VINE_BARRIER_DEF_BONUS_PERCENT = 0.2928
VINE_BARRIER_DURATION_SECONDS = 20.0
VINE_BARRIER_MAX_STACKS = 3

# ---------------------------------------------------------------
# 🌵 TRAIT 1 "Thorns" — TỰ ĐỘNG, phản 20% sát thương NHẬN VÀO cho người vừa
# đánh trúng Briar Rose. ÁP DỤNG THẬT (khác Fire Affinity của Alice) — nhưng
# CẦN được gọi ĐÚNG lúc người chơi gây damage lên mob này (xem
# thorns_reflect_damage() cuối file + ghi chú "CẦN TÍCH HỢP ENGINE").
# ---------------------------------------------------------------
THORNS_REFLECT_PERCENT = 0.20

# ---------------------------------------------------------------
# 🌱 TRAIT 2 "Rejuvenation" — TỰ ĐỘNG, hồi 2% Sinh Mệnh TỐI ĐA của CHÍNH Briar
# Rose mỗi 3 giây thật. ÁP DỤNG THẬT — cần engine tick định kỳ gọi
# rejuvenation_heal_amount() rồi cộng vào HP hiện tại của mob (không vượt quá
# max_hp), xem "CẦN TÍCH HỢP ENGINE".
# ---------------------------------------------------------------
REJUVENATION_HEAL_PERCENT_OF_MAX_HP = 0.02
REJUVENATION_INTERVAL_SECONDS = 3.0

# ---------------------------------------------------------------
# 🌹 THOẠI — random khi tới lượt "nói chuyện" (giống Alice), nguyên văn game gốc.
# ---------------------------------------------------------------
BOSS_TALK_LINES: list[str] = [
    "Who are you..? I suppose I can help you out... if it's not too much of a hassle.",
    "Every rose has its thorns.",
    "Another rose blooms...",
]
BOSS_TALK_TITLE = "🌹 Briar Rose"   # tên hiện trên embed thoại (engine đọc qua TALK_TITLE).
BOSS_TALK_COLOR = 0x8E1B1B          # đỏ sẫm hoa hồng, cùng tông embed Entangle.
BOSS_TALK_CHANCE = 0.175  # ASSUMPTION — mượn đúng nhịp độ thoại của Alice (giống ngữ
                            # cảnh random-talk của core/babel_boss_alice.py — bạn xác
                            # nhận dùng chung kiểu này, không phải gắn theo turn cố định).

# ---------------------------------------------------------------
# ☠️ ĐỊA HÌNH GAI (hazard TĨNH của bản đồ tầng, KHÔNG phải kỹ năng boss tung) —
# ⚠️ XEM CẢNH BÁO "CẦN TÍCH HỢP ENGINE" CUỐI FILE — chỉ có công thức thuần,
# CHƯA có chỗ đặt ô/hiển thị/tick thật vì không thấy hệ thống địa hình trong 2
# file tham chiếu.
# ---------------------------------------------------------------
HAZARD_THORN_HIT_DAMAGE_PERCENT_OF_MAX_HP = 0.05   # ASSUMPTION — sát thương tức thời
                                                      # khi BƯỚC VÀO ô gai thường.
HAZARD_THORN_POISON_PERCENT_OF_MAX_HP_PER_TICK = 0.03  # ASSUMPTION — độc mỗi tick.
HAZARD_THORN_POISON_TICK_SECONDS = 2.0
HAZARD_THORN_POISON_DURATION_SECONDS = 6.0
HAZARD_THORN_MOV_DEBUFF_PERCENT = 0.50             # ASSUMPTION — "giảm tốc độ di chuyển".
HAZARD_THORN_SILENCE_ATTACKS = True                 # "không thể ra đòn" trong lúc đứng
                                                      # trong ô gai thường.
HAZARD_DENSE_THORN_INSTAKILL = True                 # ô gai "cực kỳ rậm rạp" -> chết ngay.

# ---------------------------------------------------------------
# 🖼️ ASSETS — URL ảnh/embed theo TỪNG trạng thái (người dùng cung cấp).
# ⚠️ NHIỀU URL bên dưới là link CDN Discord có chữ ký hết hạn (query string
# `ex=...&is=...&hm=...`) — ĐÂY LÀ ĐẶC ĐIỂM CỦA MỌI LINK "cdn.discordapp.com/
# attachments/..." (không phải lỗi copy): link dạng này thường CHỈ còn hiệu lực
# trong một khoảng thời gian giới hạn rồi Discord sẽ từ chối phục vụ ảnh/gif đó
# (ảnh vỡ). Nếu sau này thấy embed không hiện ảnh, cần thay lại bằng link mới
# (re-upload/re-share) — KHÔNG phải lỗi ở file profile này.
# ---------------------------------------------------------------
BOSS_ASSETS: dict[str, str | None] = {
    # 1. Mô tả cảnh bước vào Tầng 100 (rừng gai hoa hồng) — gửi 1 lần lúc Post Tầng.
    "floor_intro_embed": "https://cdn.discordapp.com/attachments/1517544848918450191/1553726850419789874/image.png?ex=6aba4c63&is=6ab8fae3&hm=a60be1a83f9dc64c66dcc76bc650c03b99fee254b71a65f6178ce51b7008f244&",
    # 2. Bảng thông tin mid-boss (stat/skill) — gửi ngay sau embed #1.
    "info_card": "https://static.wikia.nocookie.net/grimlight/images/f/f0/BriarRose.png/revision/latest/scale-to-width-down/1000?cb=20220809205059",
    # 3. Ảnh đại diện quái trên map/status (idle) — CHƯA có URL riêng, để None
    #    giống quy ước "idle" của Alice (Cog tự bỏ qua set_image nếu None).
    "idle": "https://cdn.discordapp.com/attachments/1517544848918450191/1553753751771418794/Video_Project_105.gif?ex=6abb0e31&is=6ab9bcb1&hm=41eaacf69de9df38432773e95bbd37089f690d6b79e7d0ad8e11cb211413e5c7&",
    # Vùng nguy hiểm THẬT trên bản đồ (thorn patch thường) — dùng cho cảnh báo
    # trực quan nếu sau này có hệ thống địa hình (xem "CẦN TÍCH HỢP ENGINE").
    "hazard_thorn_embed": "https://i.makeagif.com/media/7-09-2021/aSKfCl.gif",
    # Vùng gai "cực kỳ rậm rạp" — chắc chắn chết nếu bước vào.
    "hazard_dense_thorn_embed": "https://i.makeagif.com/media/7-09-2021/aSKfCl.gif",
    # Mỗi lần Briar Rose tung Entangle (cả 2 kiểu cast) — embed kèm ảnh này.
    "entangle_cast_embed": "https://cdn.discordapp.com/attachments/1517544848918450191/1553753751771418794/Video_Project_105.gif?ex=6aba6571&is=6ab913f1&hm=10fbff1b12f36aa2cb09536a1a31af46107a42bff37f4b390a0785614157b6f3&",
    # Boss chết — "Các cành gai lần nữa bao phủ kín cơ thể Briar Rose" (ĐÚNG theo
    # yêu cầu người dùng, dùng LẠI cùng URL của floor_intro_embed).
    "death_embed": "https://cdn.discordapp.com/attachments/1517544848918450191/1553726850419789874/image.png?ex=6aba4c63&is=6ab8fae3&hm=a60be1a83f9dc64c66dcc76bc650c03b99fee254b71a65f6178ce51b7008f244&",
    # Người chơi tử vong (máu về 0 hoặc đột tử) — "bạn đã tử vong".
    "player_death_embed": "https://i.makeagif.com/media/7-09-2021/aSKfCl.gif",
    # Lúc "nói chuyện" (không chiến đấu) — CHƯA có ảnh riêng, dùng info_card tạm.
    "thinking_embed": "https://cdn.discordapp.com/attachments/1517544848918450191/1553753751771418794/Video_Project_105.gif?ex=6abb0e31&is=6ab9bcb1&hm=41eaacf69de9df38432773e95bbd37089f690d6b79e7d0ad8e11cb211413e5c7&",
    # Lúc Briar Rose VỪA TỈNH DẬY (người chơi đầu tiên vào AGGRO_RANGE) — gửi kèm
    # embed "⚠️ ... tỉnh dậy!" ở core/babel_realtime_boss.py::_announce_wake().
    "wake_embed": "https://media.discordapp.net/attachments/1517544848918450191/1553726655481249812/image.png?ex=6aba4c35&is=6ab8fab5&hm=a8e871f5fe7cb420117378b270b7431bb781df845ed573c76531eec16fcab96b&=&format=webp&quality=lossless&width=367&height=512",
}


# ---------------------------------------------------------------
# 📇 REGISTRY tra theo mob_key STRING — giống hệt quy ước Alice, để
# core/babel_realtime_boss.py::BOSS_PROFILES chỉ cần thêm 1 dòng đăng ký.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# 🔌 ALIAS TƯƠNG THÍCH ENGINE — core/babel_realtime_boss.py đọc CHUNG 1 "hợp đồng"
# tên thuộc tính qua `profile.X` cho MỌI boss real-time (ĐẶT TÊN THEO Alice từ lúc
# chỉ có 1 boss, nhưng bản thân cơ chế generic — module nào định nghĩa đủ các tên
# này đều chạy được, KHÔNG cần trùng tên module). Alias RIÊNG các tên mà engine gọi
# TRỰC TIẾP kiểu `profile.ALICE_*` (assets/thoại/mô tả tầng) — các hằng số/hàm CÒN
# LẠI (Entangle, Vine Barrier, Thorns, Rejuvenation, STATIONARY, AGGRO_RANGE...)
# engine gọi ĐÚNG tên gốc `profile.ENTANGLE_*`/`profile.vine_barrier_*`/... ở nhánh
# `_tick_stationary_boss()` riêng cho boss đứng yên, KHÔNG cần alias.
# ---------------------------------------------------------------
ALICE_ASSETS = BOSS_ASSETS
ALICE_TALK_LINES = BOSS_TALK_LINES
ALICE_TALK_CHANCE = BOSS_TALK_CHANCE
TALK_TITLE = BOSS_TALK_TITLE
TALK_COLOR = BOSS_TALK_COLOR
ALICE_FLOOR_INTRO_TEXT = BOSS_FLOOR_INTRO_TEXT


def get_realtime_mob_template(mob_key: str) -> dict | None:
    builders = {BOSS_MOB_KEY: build_briar_rose_template}
    builder = builders.get(mob_key)
    return builder() if builder is not None else None


def build_briar_rose_template() -> dict:
    """1 template TƯƠNG THÍCH spawn_mob() (core/babel_tower.py) — xem
    core/babel_boss_alice.py::build_alice_template() cho ĐÚNG các field mà
    spawn_mob() cần copy nguyên vẹn sang MobInstance thật (evasion_chance,
    def_mitigation_percent, is_realtime_boss, realtime_profile_key, ...)."""
    return {
        "name": BOSS_NAME,
        "image_url": BOSS_ASSETS["idle"],
        "movement": BOSS_MOVEMENT,
        "hp_absolute": BOSS_HP_ABSOLUTE,
        "atk_absolute": briar_rose_effective_atk(),
        "is_boss": True,
        "is_final_boss": False,
        "is_realtime_boss": True,
        "realtime_profile_key": BOSS_MOB_KEY,
        "evasion_chance": BOSS_EVASION_CHANCE,
        "def_absolute": BOSS_DEF_ABSOLUTE,
        "def_mitigation_percent": briar_rose_def_mitigation_percent(),
        # 🌵 cờ riêng — engine dùng để KHÔNG cho di chuyển/tiếp cận/đánh thường
        # tầm gần kiểu Alice (xem STATIONARY ở trên).
        "is_stationary": True,
    }


def briar_rose_def_mitigation_percent() -> float:
    """% GIẢM sát thương người chơi gây cho Briar Rose — công thức DEF/(DEF+K),
    K giống Alice để nhất quán độ khó (385 / (385+1000) ≈ 27.8%)."""
    return BOSS_DEF_ABSOLUTE / (BOSS_DEF_ABSOLUTE + BOSS_DEF_MITIGATION_FORMULA_K)


def briar_rose_effective_atk() -> float:
    return BOSS_ATK_ABSOLUTE * (1.0 + BOSS_ATK_BONUS_PERCENT)


def entangle_skill_only_damage(current_def_absolute: float | None = None) -> float:
    """Phần sát thương RIÊNG của Entangle = DEF tuyệt đối HIỆN TẠI (đã cộng Vine
    Barrier nếu có) × ENTANGLE_DEF_MULT. Truyền `current_def_absolute` nếu boss
    đang có stack Vine Barrier; mặc định dùng DEF gốc (385) nếu bỏ trống."""
    base_def = current_def_absolute if current_def_absolute is not None else BOSS_DEF_ABSOLUTE
    return base_def * ENTANGLE_DEF_MULT


def entangle_total_damage(current_def_absolute: float | None = None) -> float:
    """Tổng sát thương 1 lần trúng Entangle = ATK GỐC (đánh thường) + sát thương
    RIÊNG của Entangle — ĐÚNG câu người dùng: "nhận lượng dmg như trên ảnh skill
    kết hợp với dmg base ban đầu của briar rose". Đây là số GỐC trước
    variance/Khiên/Giáp của người bị đánh — nơi gọi vẫn nên đưa qua
    resolve_monster_hit_on_player() (core/babel_tower.py) như đòn bình thường,
    chỉ khác là DÙNG multiplier tương ứng để ra đúng tổng này thay vì công thức
    Vorpal Blade của Alice."""
    return briar_rose_effective_atk() + entangle_skill_only_damage(current_def_absolute)


def vine_barrier_current_def_absolute(active_stacks: int) -> float:
    """DEF tuyệt đối HIỆN TẠI của Briar Rose sau khi cộng `active_stacks` (0-3)
    lần Vine Barrier CÒN HIỆU LỰC — mỗi stack +29.28% DEF GỐC (cộng dồn tuyến
    tính trên nền DEF gốc, không nhân luỹ thừa)."""
    stacks = max(0, min(active_stacks, VINE_BARRIER_MAX_STACKS))
    return BOSS_DEF_ABSOLUTE * (1.0 + stacks * VINE_BARRIER_DEF_BONUS_PERCENT)


def apply_vine_barrier_tick(hits_landed_total: int) -> bool:
    """Gọi mỗi khi Briar Rose VỪA tung TRÚNG 1 hit lên người chơi — trả True nếu
    hit này đủ mốc (mỗi VINE_BARRIER_HIT_TRIGGER=2 hit) để CỘNG THÊM 1 stack MỚI
    (nơi gọi tự chịu trách nhiệm không vượt VINE_BARRIER_MAX_STACKS và tự đặt
    thời điểm hết hạn +VINE_BARRIER_DURATION_SECONDS cho stack đó)."""
    return hits_landed_total > 0 and hits_landed_total % VINE_BARRIER_HIT_TRIGGER == 0


def thorns_reflect_damage(damage_received_by_briar_rose: float) -> float:
    """Trait 1 "Thorns" — TỰ ĐỘNG: trả về lượng sát thương PHẢN LẠI cho người vừa
    đánh trúng Briar Rose = THORNS_REFLECT_PERCENT × sát thương họ VỪA gây ra.
    ⚠️ Hàm THUẦN — nơi gọi (điểm resolve_player_hit_on_mob() cho riêng mob này,
    core/babel_tower.py hoặc cogs xử lý !attack) phải tự cộng số trả về vào HP
    người chơi đó, hàm này KHÔNG tự trừ máu ai."""
    if damage_received_by_briar_rose <= 0:
        return 0.0
    return damage_received_by_briar_rose * THORNS_REFLECT_PERCENT


def rejuvenation_heal_amount(max_hp: int) -> int:
    """Trait 2 "Rejuvenation" — TỰ ĐỘNG: lượng HP hồi cho CHÍNH Briar Rose mỗi
    REJUVENATION_INTERVAL_SECONDS giây = 2% Sinh Mệnh TỐI ĐA, làm tròn xuống,
    tối thiểu 1 nếu max_hp > 0 (tránh hồi 0 vì làm tròn khi HP tối đa quá thấp)."""
    if max_hp <= 0:
        return 0
    amount = int(max_hp * REJUVENATION_HEAL_PERCENT_OF_MAX_HP)
    return max(amount, 1)


def hazard_thorn_hit_damage(max_hp: int) -> int:
    """☠️ ĐỊA HÌNH — sát thương tức thời khi BƯỚC VÀO 1 ô gai THƯỜNG (không phải
    ô gai rậm rạp chết ngay) = % Sinh Mệnh TỐI ĐA của NGƯỜI CHƠI (không phải của
    boss). Hàm THUẦN — xem "CẦN TÍCH HỢP ENGINE" cuối file profile này."""
    return max(int(max_hp * HAZARD_THORN_HIT_DAMAGE_PERCENT_OF_MAX_HP), 0)


def hazard_thorn_poison_tick_damage(max_hp: int) -> int:
    """☠️ ĐỊA HÌNH — sát thương ĐỘC mỗi tick (mỗi HAZARD_THORN_POISON_TICK_SECONDS
    giây, tổng cộng HAZARD_THORN_POISON_DURATION_SECONDS giây) sau khi trúng gai
    thường."""
    return max(int(max_hp * HAZARD_THORN_POISON_PERCENT_OF_MAX_HP_PER_TICK), 0)


def is_dense_thorn_lethal() -> bool:
    """☠️ Luôn True — bước vào ô gai "cực kỳ rậm rạp" là chết ngay, không roll số
    (ĐÚNG mô tả người dùng: "chắc chắn sẽ chết ngay tại chỗ")."""
    return HAZARD_DENSE_THORN_INSTAKILL


"""
===================================================================
✅ ĐÃ TÍCH HỢP ENGINE (bản vá core/babel_realtime_boss.py + core/babel_tower.py đi
kèm cùng đợt file này) — CẬP NHẬT so với ghi chú cũ ở trên, giữ lại để biết đã sửa gì:
===================================================================
1. ✅ Đăng ký — BOSS_PROFILES[briar_rose.BOSS_MOB_KEY] = briar_rose,
   core/babel_realtime_boss.py.

2. ✅ Nhánh "đứng yên" — `_tick_stationary_boss()` (core/babel_realtime_boss.py) xử
   lý RIÊNG hoàn toàn cho mọi profile có STATIONARY=True, tách khỏi toàn bộ code
   Vorpal Blade/Execute của Alice. Quét AGGRO_RANGE MỖI NHỊP THẬT (1 giây) cho tới
   khi có người vào tầm -> đánh dấu "awake" + BẮT BUỘC tung ngay CAST_KIND_LINE.

3. ✅ CAST_KIND_FIELD — phase mới PHASE_TELEGRAPH_FIELD hoàn toàn tách biệt,
   `_random_square_zones()` random đúng SPIKE_FIELD_ZONE_COUNT_RANGE khối kích
   thước SPIKE_FIELD_ZONE_SIZES, sau SPIKE_FIELD_WARNING_SECONDS giây quét TẤT CẢ
   người chơi đang đứng trong bất kỳ khối nào.

4. ✅ Sát thương Entangle — `_resolve_entangle_hit()` dùng ĐÚNG entangle_total_damage()
   (quy đổi thành damage_multiplier cho bt.resolve_monster_hit_on_player(), KHÔNG
   Execute, KHÔNG né theo Trait nào của Briar Rose vì boss này không có evasion).

5. ⚠️ CHƯA XONG HẲN — Debuff MOV/ATKSPD: `_resolve_entangle_hit()` đã LƯU ĐÚNG state
   (state["player_debuffs"][user_id] = {"mov_mult", "atkspd_mult", "expire_at"}) và
   có sẵn hàm đọc `babel_realtime_boss.get_player_speed_multipliers(bot, channel_id,
   user_id)`, NHƯNG CHƯA CÓ NƠI NÀO THẬT SỰ GỌI hàm đó để làm chậm lệnh của người
   chơi — bot hiện tại (theo TOÀN BỘ file đã nhận, kể cả đợt sau: babel_tower.py,
   babel_floors.py, babel_party.py, field_position.py, field_map_render.py) KHÔNG
   có cogs/personal_skills.py (nơi xử lý !babel_move/!attack thật) nên KHÔNG có cách
   nào biết CHÍNH XÁC đoạn tính cooldown giữa 2 lệnh của người chơi để nhân hệ số
   debuff vào — CẦN file đó mới nối nốt được bước cuối này.

6. ✅ Vine Barrier — state["vine_barrier_stacks"] (list epoch hết hạn, tối đa
   VINE_BARRIER_MAX_STACKS phần tử), `_apply_passive_ticks()` lọc hết hạn + tính lại
   `mob["def_absolute"]`/`mob["def_mitigation_percent"]` MỖI NHỊP.

7. ✅ Rejuvenation — `_apply_passive_ticks()`, mốc `state["next_rejuvenation_at"]`,
   chạy song song mọi phase (kể cả lúc telegraph), bắt đầu tính từ lúc "awake".

8. ✅ Thorns phản đòn — core/babel_tower.py::resolve_player_hit_on_mob() giờ đọc
   `mob["reflect_percent"]` (spawn_mob() copy từ template["reflect_percent"]), tự
   trừ thẳng vào Sinh Mệnh Tuần (economy) của người vừa đánh trúng NẾU Cog gọi hàm
   đó có truyền `bot=`/`attacker_id=` (tham số đã có sẵn từ trước, không phải thêm
   mới) — hành vi CŨ với mọi mob khác (reflect_percent mặc định 0.0) không đổi gì.

9. ❌ VẪN CHƯA LÀM ĐƯỢC — Địa hình gai tĩnh trên bản đồ (thorn patch/dense thorn):
   core/field_position.py CÓ sẵn hệ TerrainZone + ChannelMap.hazard_damage_percent_at()
   (dùng cho Sương Uế) NHƯNG chỉ hỗ trợ 1 con số "% Max HP/lượt" — KHÔNG có chỗ khai
   báo "chết ngay"/"giảm tốc độ"/"không thể ra đòn" như Briar Rose cần, và quan
   trọng hơn: file THẬT GÁN ChannelMap cho từng kênh/tầng là data/channel_maps.py —
   file này KHÔNG có trong TOÀN BỘ các đợt upload (chỉ babel_floors.py mô tả QUÁI,
   không mô tả BẢN ĐỒ). Không có file đó, tôi không biết Tầng 100 đang dùng map_key
   nào để thêm zone gai vào, nên KHÔNG thể tự đặt địa hình mà không đoán liều. Các
   hàm thuần hazard_thorn_hit_damage()/hazard_thorn_poison_tick_damage()/
   is_dense_thorn_lethal() vẫn giữ nguyên, sẵn sàng dùng ngay khi có
   data/channel_maps.py.

===================================================================
⚠️ 1 VẤN ĐỀ DỮ LIỆU CẦN BẠN QUYẾT ĐỊNH (KHÔNG tự sửa data/babel_floors.py vì sợ
đoán sai) — XEM data/babel_floors.py::BABEL_REGIONS[0] ("outer_rim", Vùng I):
===================================================================
    "mid_boss_interval": 50,          # mid-boss ở tầng 50, 100, 150, 200...
    "mid_boss_floor_overrides": {50: "alice_grimlight"},
    "region_boss_interval": 100,      # Boss VÙNG ở tầng 100, 200...
core/babel_tower.py::_floor_encounter_pool() kiểm tra `is_region_boss_floor(floor)`
TRƯỚC `is_mid_boss_floor(floor)` — nghĩa là Tầng 100 HIỆN TẠI đã được gán làm slot
"Boss Vùng I" (random trong region["region_boss_pool"]), KHÔNG PHẢI slot mid-boss.
Nếu tôi chỉ thêm `100: "briar_rose_grimlight"` vào "mid_boss_floor_overrides" như
đã làm với Alice ở tầng 50, dòng đó SẼ KHÔNG BAO GIỜ CHẠY (bị nhánh region-boss chặn
trước) — Briar Rose sẽ KHÔNG BAO GIỜ spawn ở Tầng 100 dù data đã khai đúng, không
báo lỗi gì cả (bug âm thầm nguy hiểm hơn cả không làm gì). Tôi CỐ Ý CHƯA đụng vào
data/babel_floors.py cho tới khi bạn chọn 1 trong 3 hướng:
    (a) Đổi "region_boss_interval" của Vùng I sang mốc KHÁC 100 (VD 200 — nhưng
        floor_range Vùng I chỉ tới 200 nên Boss Vùng chỉ còn đúng 1 lần ở tầng 200,
        khác thiết kế "region_boss ở 100 VÀ 200" ban đầu).
    (b) Coi Briar Rose CHÍNH LÀ Boss Vùng I (thay vì mid-boss) — thêm bà vào
        `region["region_boss_pool"]` thay vì `mid_bosses`/`mid_boss_floor_overrides`
        (region_boss_pool hiện random 1 trong nhiều entry, cần biết bạn muốn Briar
        Rose LUÔN LUÔN xuất hiện ở tầng 100 hay chỉ là 1 lựa chọn ngẫu nhiên trong
        pool đó).
    (c) Đổi tầng của Briar Rose sang 1 mốc mid-boss KHÔNG trùng region-boss (VD tầng
        150, đang trống — chỉ mid_bosses random, chưa có override cố định nào).
Nói cho tôi biết chọn hướng nào (hoặc số tầng khác nếu muốn), tôi sẽ sửa
data/babel_floors.py đúng 1-2 dòng theo hướng đó ngay.
"""
