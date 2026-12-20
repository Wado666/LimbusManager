"""core/boss_parts.py

Hệ "Phần Thân" (Body Parts) cho Boss Dungeon (Tầng chia hết 5, `self.enemies[1]`,
xem core/dungeon_battle.py::_spawn_enemies()) VÀ Boss thoát ra từ Đợt Tràn Ô Nhiễm
(core/apoc_mobs.py::build_dungeon_enemies()) — mô phỏng kiểu "Left Arm / Right Arm"
tự hành động RIÊNG mỗi lượt, có HP RIÊNG, người chơi target trực tiếp qua đúng SỐ QUÁI
(VD `/skill 1 2` = dùng Skill 1, nhắm Phần Thân số 2) — Y HỆT cách target quái thường
trong Dungeon, KHÔNG cần thêm nút bấm/UI riêng (embed trạng thái quái đã tự động liệt
kê MỌI entry trong `self.enemies`, xem cogs/combat.py).

📐 QUY TẮC (đã chốt với Admin — bản cập nhật RANDOM ANATOMY):
    1. Mỗi Boss có 1 "pool giải phẫu" ĐẦY ĐỦ khai báo trong BOSS_BODY_ANATOMY bên dưới
       — tối đa 6 phần: Tay Trái, Tay Phải, Chân Trái, Chân Phải, Thân, Đầu (Boss nào
       không hợp lore có chân/tay đầy đủ, VD thực thể bay như Rien, thì pool của Boss đó
       tự nhiên ít phần hơn, KHÔNG ép đủ 6).
    2. MỖI LẦN Boss đó spawn (Dungeon lẫn Đợt Tràn), bot RANDOM chọn ra 1 TẬP CON trong
       pool giải phẫu của Boss đó — tối thiểu MIN_BODY_PARTS_PER_SPAWN phần, tối đa cả
       pool — xem roll_body_parts_for_spawn(). Lần spawn này có thể thiếu Chân, lần sau
       lại đủ cả 6, hoàn toàn ngẫu nhiên ĐỘC LẬP giữa các lần, không cố định như bản cũ.
    3. ⚠️ HP KHÔNG CÒN LÀ POOL CỘNG THÊM — tổng % HP của các Phần Thân được random ra
       lần này sẽ bị TRỪ THẲNG vào Max HP của thân chính (xem build_part_entries()):
       Boss gốc 1000 HP, random ra Tay Trái (15%) + Đầu (20%) -> Tay Trái = 150 HP,
       Đầu = 200 HP, thân chính CHỈ CÒN 650 HP (KHÔNG giữ nguyên 1000 như bản cũ nữa).
       Nói cách khác: HP CHÍNH của Boss được CHIA RA cho từng phần cơ thể (đầu, thân,
       tay, chân...), không phải mỗi phần có 1 kho máu riêng cộng thêm vào HP gốc.
       An toàn: tổng % bị cắt được giới hạn tối đa MAX_TOTAL_CARVE_PERCENT (85%) — nếu
       random ra nhiều phần khiến tổng % vượt mức này, TỰ ĐỘNG co đều (scale) lại tỉ lệ
       giữa các phần đã chọn để tổng đúng bằng 85%, đảm bảo thân chính LUÔN còn tối
       thiểu 15% HP làm "lõi" — không bao giờ bị cắt sạch (tránh việc thân chính "chết"
       ngay khi vẫn còn Phần Thân sống, phá luật ở quy tắc 5).
    4. Mỗi Phần Thân có HP RIÊNG, TÁCH BIỆT hoàn toàn khỏi HP thân chính SAU KHI đã
       cắt — đánh Phần Thân KHÔNG trừ HP thân chính và ngược lại (phần này giữ nguyên
       không đổi so với bản cũ, chỉ khác ở CHỖ LẤY HP ra từ đâu — quy tắc 3).
    5. Hạ hết 1 Phần Thân (HP về 0) -> Phần Thân đó NGỪNG HÀNH ĐỘNG (tự động, vì
       generate_ai_actions()/roll_attack() hiện có đã sẵn logic bỏ qua/chặn entry
       hp<=0, không cần code thêm) — THÂN CHÍNH (đúng nghĩa "thân chính LÀ ĐÚNG 1 entry
       trong `enemies`") VẪN đứng đó và tiếp tục hành động.
    6. ⚠️ BẢN CẬP NHẬT "1 POOL CHUNG" (đã chốt với Admin, mirror quy tắc 5 ở
       core/corrosion_body_parts.py): "HP thân chính" mà người chơi nhìn thấy KHÔNG CÒN
       là con số hp<=0 thuần của riêng entry thân chính nữa — nó LUÔN = total_hp() =
       main_entry["hp"] (lõi, con số này KHÔNG đổi ý nghĩa, mọi đòn nhắm THẲNG thân
       chính vẫn trừ vào đây y hệt bản cũ) CỘNG tổng HP còn lại của TẤT CẢ Phần Thân
       thuộc thân chính đó đang sống. Đánh trúng 1 Phần Thân VẪN trừ đúng vào pool HP
       riêng của phần đó (không đổi cách trừ), nhưng vì HP thân chính hiển thị giờ là
       TỔNG cộng lại, đòn đó NGAY LẬP TỨC kéo tụt theo — không còn 2 pool tách biệt
       "không liên quan gì nhau" như bản cũ. Trận CHỈ thực sự kết thúc ("dọn sạch
       Tầng"/"dọn sạch Đợt Tràn") khi total_hp() của thân chính về 0 (tức cả lõi LẪN
       toàn bộ Phần Thân đều đã cạn) — xem all_cleared()/main_body_alive() bên dưới,
       dùng THAY cho `all(e["hp"] <= 0 for e in enemies.values())` cũ.
    7. Phần Thân chết KHÔNG tính là "1 quái đã hạ" (không cộng tiến độ Fixer Trial/
       Quest Office, không trừ escaped_count) — xem filter_out_parts().
    8. 🪙 SKILL DÙNG CHUNG ĐƯỢC PHÉP: khác bản cũ ("mỗi Phần Thân 1 Chiêu Thức THẬT
       riêng, không được lặp"), giờ CHO PHÉP nhiều Phần Thân của CÙNG 1 Boss dùng
       CHUNG 1 Skill thật (VD cả 2 Chân đều dùng chung "Crystal Atelier") khi Boss đó
       không đủ Skill riêng cho đủ 6 phần trong pool giải phẫu — mỗi entry Phần Thân
       vẫn tự theo dõi cooldown RIÊNG của chính nó (skill_cd_left độc lập từng entry,
       KHÔNG dùng chung cooldown dù trùng tên Skill).
    9. ⏳ Tỉ lệ Phần Thân TỰ RA Chiêu Thức riêng mỗi lượt đã GIẢM từ 35% xuống còn
       PART_SKILL_USE_CHANCE = 15% (xem roll_part_ai_action()) — Phần Thân giờ dùng
       Đánh Thường nhiều hơn, đỡ dồn dập Skill liên tục.
   10. Boss (bên PvE) -> Phần Thân do AI TỰ ROLL hành động mỗi lượt (xem
       roll_part_ai_action(), gọi từ generate_ai_actions()). Thực thể Ăn Mòn (World
       Corrosion Battle, core/battle.py) là chuyện KHÁC — do người chơi tự điều khiển,
       AI chỉ thay khi AFK — CHƯA nằm trong phạm vi module này (module này chỉ phục vụ
       PvE Dungeon/Đợt Tràn, nơi bên "Boss" luôn do AI cầm 100%).

⚠️ Module này CHỈ LÀ LOGIC THUẦN (không import discord), theo đúng quy ước "pure
Python" của core/coin_types.py, core/corrosion_tiers.py, core/damage_types.py — dùng
được từ CẢ 2 nơi (core/dungeon_battle.py, core/apoc_mobs.py) mà không gây import vòng.
"""
import random

from core.coin_types import roll_coin_hits

# id_key (IDENTITY_DB) -> list "pool giải phẫu" ĐẦY ĐỦ của Boss đó (KHÔNG phải danh
# sách sẽ spawn ra hết mỗi lần — mỗi lần spawn chỉ random RA 1 TẬP CON, xem
# roll_body_parts_for_spawn()). Mỗi phần:
#   part_key    : slug ngắn, không hiển thị, chỉ để debug/log
#   name        : tên hiển thị (nối sau tên Boss, VD "The Black Silence — Cánh Tay Trái")
#   hp_percent  : % Max HP GỐC của thân chính (TRƯỚC KHI cắt) dùng làm Max HP RIÊNG cho
#                 phần này — bị TRỪ THẲNG khỏi HP còn lại của thân chính (xem quy tắc 3
#                 ở docstring đầu file), KHÔNG PHẢI HP cộng thêm.
#   skill_*     : "Chiêu Thức" riêng của Phần Thân — LẤY THẲNG tên + số liệu 1 Skill
#                 THẬT đã có sẵn của chính Boss đó trong data/identities.py (giữ đúng
#                 flavor, không bịa số mới) — CHO PHÉP trùng skill_name giữa nhiều phần
#                 nếu Boss không đủ Skill riêng (xem quy tắc 8).
BOSS_BODY_ANATOMY: dict[str, list[dict]] = {
    # 🦾🦿🗣️ Black Silence — đủ Skill dư (9 Skill thường trong data/identities.py, trừ
    # "Wheels Industry"/"Furioso" giữ độc quyền cho thân chính, xem lý do cuối mục này)
    # nên pool giải phẫu đủ cả 6 phần, gần như không cần lặp Skill (chỉ 2 Chân lặp
    # chung "Crystal Atelier" vì đã dùng hết Skill mạnh còn lại cho Tay/Đầu).
    "the black silence": [
        {"part_key": "left_arm", "name": "Cánh Tay Trái", "hp_percent": 0.20,
         "skill_name": "Ranga Workshop", "skill_dice": 3, "skill_dmg_min": 30, "skill_dmg_max": 70, "skill_cd": 3},
        {"part_key": "right_arm", "name": "Cánh Tay Phải", "hp_percent": 0.20,
         "skill_name": "Durandal", "skill_dice": 4, "skill_dmg_min": 10, "skill_dmg_max": 200, "skill_cd": 3},
        {"part_key": "left_leg", "name": "Chân Trái", "hp_percent": 0.15,
         "skill_name": "Crystal Atelier", "skill_dice": 1, "skill_dmg_min": 15, "skill_dmg_max": 250, "skill_cd": 2},
        {"part_key": "right_leg", "name": "Chân Phải", "hp_percent": 0.15,
         "skill_name": "Crystal Atelier", "skill_dice": 1, "skill_dmg_min": 15, "skill_dmg_max": 250, "skill_cd": 2},
        {"part_key": "torso", "name": "Thân", "hp_percent": 0.30,
         "skill_name": "Atelier Logic", "skill_dice": 1, "skill_dmg_min": 30, "skill_dmg_max": 400, "skill_cd": 3},
        {"part_key": "head", "name": "Đầu", "hp_percent": 0.10,
         "skill_name": "Atelier Logic", "skill_dice": 1, "skill_dmg_min": 30, "skill_dmg_max": 400, "skill_cd": 3},
    ],
    # 🦋🗣️ Rien — thực thể bay/lơ lửng, KHÔNG có Chân (gắn Chân không hợp hình tượng,
    # xem lore gốc), pool chỉ gồm 2 Cánh + Thân + Đầu. Chỉ có 2 Skill "thường" chưa dùng
    # riêng cho Cánh -> Thân/Đầu buộc phải TÁI DÙNG lại skill của Cánh (quy tắc 8),
    # "Furioso-Replica" vẫn giữ độc quyền cho thân chính (khớp bản cũ).
    "the index nursefather - rien": [
        {"part_key": "left_wing", "name": "Cánh Trái", "hp_percent": 0.20,
         "skill_name": "Stab the Silence's Heart", "skill_dice": 4, "skill_dmg_min": 12, "skill_dmg_max": 24, "skill_cd": 3},
        {"part_key": "right_wing", "name": "Cánh Phải", "hp_percent": 0.20,
         "skill_name": "Destroy the Sound", "skill_dice": 4, "skill_dmg_min": 12, "skill_dmg_max": 24, "skill_cd": 3},
        {"part_key": "torso", "name": "Thân", "hp_percent": 0.30,
         "skill_name": "With Tempered Secret, Cut the Form", "skill_dice": 4, "skill_dmg_min": 12, "skill_dmg_max": 24, "skill_cd": 1},
        {"part_key": "head", "name": "Đầu", "hp_percent": 0.10,
         "skill_name": "With Tempered Secret, Cut the Form", "skill_dice": 4, "skill_dmg_min": 12, "skill_dmg_max": 24, "skill_cd": 1},
    ],
    # 🦾🗣️ Shi Faust — chỉ có ĐÚNG 3 Skill thường ("Positioning Maneuver"/"Cleave"/
    # "Glimmering Bow", đã dùng hết cho 2 Tay + Đầu ở bản cũ) — 2 Chân + Thân TÁI DÙNG
    # lại đúng 3 Skill đó (quy tắc 8) để vẫn có đủ pool 6 phần thay vì bị giới hạn ở 3.
    "shi faust": [
        {"part_key": "left_arm", "name": "Cánh Tay Trái", "hp_percent": 0.20,
         "skill_name": "Positioning Maneuver", "skill_dice": 2, "skill_dmg_min": 40, "skill_dmg_max": 80, "skill_cd": 1},
        {"part_key": "right_arm", "name": "Cánh Tay Phải", "hp_percent": 0.20,
         "skill_name": "Cleave", "skill_dice": 3, "skill_dmg_min": 40, "skill_dmg_max": 80, "skill_cd": 1},
        {"part_key": "left_leg", "name": "Chân Trái", "hp_percent": 0.15,
         "skill_name": "Positioning Maneuver", "skill_dice": 2, "skill_dmg_min": 40, "skill_dmg_max": 80, "skill_cd": 1},
        {"part_key": "right_leg", "name": "Chân Phải", "hp_percent": 0.15,
         "skill_name": "Cleave", "skill_dice": 3, "skill_dmg_min": 40, "skill_dmg_max": 80, "skill_cd": 1},
        {"part_key": "torso", "name": "Thân", "hp_percent": 0.30,
         "skill_name": "Glimmering Bow", "skill_dice": 1, "skill_dmg_min": 40, "skill_dmg_max": 70, "skill_cd": 1},
        {"part_key": "head", "name": "Đầu", "hp_percent": 0.10,
         "skill_name": "Glimmering Bow", "skill_dice": 1, "skill_dmg_min": 40, "skill_dmg_max": 70, "skill_cd": 1},
    ],
}

# Tên biến CŨ — giữ alias để KHÔNG phá bất kỳ chỗ nào khác lỡ còn import trực tiếp
# theo tên cũ "BOSS_BODY_PARTS" (trước bản cập nhật random anatomy).
BOSS_BODY_PARTS = BOSS_BODY_ANATOMY

# ⚠️ Toàn bộ hp_percent/skill_cd trong BOSS_BODY_ANATOMY là ƯỚC LƯỢNG BAN ĐẦU
# (ASSUMPTION) — chỉnh trực tiếp nếu thấy Phần Thân quá trâu/quá yếu so với thân
# chính, không cần sửa logic file này.

# Số Phần Thân TỐI THIỂU được random ra mỗi lần Boss spawn (kể cả khi pool giải phẫu
# của Boss đó dư sức random nhiều hơn) — luôn có ÍT NHẤT ngần này phần, không bao giờ
# random ra 0 hay 1 (đúng yêu cầu "luôn có 2-3 chi trở lên").
MIN_BODY_PARTS_PER_SPAWN = 2

# Trần % HP TỐI ĐA được phép "cắt" khỏi thân chính để chia cho các Phần Thân được
# random ra trong 1 lần spawn (xem quy tắc 3 ở docstring đầu file) — đảm bảo thân chính
# LUÔN còn lại tối thiểu (1 - mức này) = 15% Max HP gốc làm "lõi", không bao giờ bị cắt
# sạch dù random trúng full pool 6 phần với tổng hp_percent khai báo vượt mức này.
MAX_TOTAL_CARVE_PERCENT = 0.85

# Tỉ lệ 1 Phần Thân TỰ RA Chiêu Thức riêng thay vì Đánh Thường mỗi lượt (xem
# roll_part_ai_action()) — GIẢM từ 0.35 (bản cũ) xuống 0.15.
PART_SKILL_USE_CHANCE = 0.15


def has_body_parts(id_key: str | None) -> bool:
    """True nếu `id_key` có khai báo pool giải phẫu trong BOSS_BODY_ANATOMY — Cog/
    DungeonRun dùng để quyết định có gọi build_part_entries() hay không."""
    return bool(id_key) and id_key in BOSS_BODY_ANATOMY


def roll_body_parts_for_spawn(boss_key: str) -> list[dict]:
    """RANDOM chọn ra 1 tập con Phần Thân từ pool giải phẫu ĐẦY ĐỦ của `boss_key` —
    gọi MỖI LẦN Boss đó spawn (KHÔNG cache lại giữa các lần, đúng tinh thần "lần này
    thiếu Chân, lần sau đủ cả 6" đã thống nhất). Số lượng random trong khoảng
    [MIN_BODY_PARTS_PER_SPAWN, độ dài pool đầy đủ] — Boss nào pool gốc đã ít hơn
    MIN_BODY_PARTS_PER_SPAWN (không xảy ra với data hiện tại, tất cả đều >= 4 phần)
    thì tự động lấy nguyên cả pool, không lỗi.

    Trả về [] nếu boss_key không có trong BOSS_BODY_ANATOMY (Boss không có Phần Thân)."""
    pool = BOSS_BODY_ANATOMY.get(boss_key)
    if not pool:
        return []
    min_count = min(MIN_BODY_PARTS_PER_SPAWN, len(pool))
    count = random.randint(min_count, len(pool))
    return random.sample(pool, count)


def build_part_entries(boss_key: str, main_entry: dict, main_id: int, start_id: int) -> dict[int, dict]:
    """Tạo dict {eid: entry} cho TỪNG Phần Thân ĐƯỢC RANDOM RA (xem
    roll_body_parts_for_spawn()) của `boss_key` — gọi NGAY SAU khi tạo xong entry thân
    chính (`main_entry`, lúc này main_entry["hp"]/["max_hp"] vẫn đang là 100% HP gốc
    của Boss), rồi gộp thẳng (`.update()`) vào dict enemies đang xây (self.enemies ở
    core/dungeon_battle.py, hoặc dict `enemies` đang build ở
    core/apoc_mobs.py::build_dungeon_enemies()). `main_id` = eid CỦA thân chính (Dungeon
    thường LUÔN là 1; Đợt Tràn có thể có NHIỀU Boss cùng lúc nên main_id thay đổi theo
    từng con). `start_id` = eid TRỐNG đầu tiên để bắt đầu đánh số Phần Thân (Cog tự tính
    max(enemies)+1, tăng dần qua từng Boss nếu build nhiều con liền).

    ⚠️ TÁC DỤNG PHỤ QUAN TRỌNG: hàm này SẼA SỬA TRỰC TIẾP main_entry["hp"]/["max_hp"]
    (trừ đi đúng tổng HP đã chia cho các Phần Thân vừa random ra, có áp trần
    MAX_TOTAL_CARVE_PERCENT — xem quy tắc 3, docstring đầu file) — nơi gọi KHÔNG cần tự
    làm việc này, chỉ cần gọi hàm SAU KHI main_entry đã có đủ hp/max_hp ban đầu.

    Mỗi entry Phần Thân dùng CHUNG schema với quái/Boss thường (hp, max_hp, identity,
    equip_key, sanity, phase, sub_phase, dice, status, action, target_id,
    clash_cooldown, block_debuff_stacks, ranged_form) để toàn bộ code sát thương/kháng
    cự/target hiện có (roll_attack, roll_skill, resolve_turn...) hoạt động NGAY, không
    cần viết nhánh riêng — CHỈ thêm 4 field mới để đánh dấu + roll Chiêu Thức riêng:
        is_boss_part : True      -> phân biệt với thân chính/quái thường
        parent_id    : = main_id -> Phần Thân này thuộc thân chính nào
        part_skill   : dict cấu hình Chiêu Thức riêng (xem roll_part_ai_action())
        skill_cd_left: số lượt còn lại trước khi Chiêu Thức riêng hồi chiêu xong

    Trả về {} (rỗng, không lỗi, KHÔNG đụng gì tới main_entry) nếu random ra 0 phần (chỉ
    xảy ra khi `boss_key` không có trong BOSS_BODY_ANATOMY) — nơi gọi có thể `.update()`
    thẳng kết quả mà không cần tự check has_body_parts() trước."""
    parts = roll_body_parts_for_spawn(boss_key)
    if not parts:
        return {}

    # HP GỐC của thân chính TRƯỚC KHI cắt — dùng làm cơ sở % cho MỌI phần (kể cả sau
    # khi main_entry["max_hp"] bị sửa lại phía dưới), để hp_percent luôn tính đúng theo
    # đúng 1 mốc cố định duy nhất, không bị lệch dần nếu lỡ gọi hàm này nhiều lần (không
    # nên xảy ra, nhưng an toàn vẫn hơn).
    original_max_hp = main_entry["max_hp"]

    # Áp trần MAX_TOTAL_CARVE_PERCENT — nếu tổng % các phần random ra vượt mức này, co
    # đều (scale) lại theo đúng tỉ lệ tương đối giữa các phần, để tổng đúng bằng trần.
    raw_total_percent = sum(p["hp_percent"] for p in parts)
    if raw_total_percent > MAX_TOTAL_CARVE_PERCENT:
        scale = MAX_TOTAL_CARVE_PERCENT / raw_total_percent
    else:
        scale = 1.0

    entries: dict[int, dict] = {}
    carved_total_hp = 0
    for i, part in enumerate(parts):
        effective_percent = part["hp_percent"] * scale
        hp = max(1, int(original_max_hp * effective_percent))
        carved_total_hp += hp
        eid = start_id + i
        entries[eid] = {
            # ⚠️ KHÔNG lặp lại tên đầy đủ của thân chính ("Boss Thoát Ra #1 (Shi
            # Faust)...") trước mỗi Phần Thân nữa — 6 dòng cùng lặp lại y hệt 1 cái tên
            # dài gây rối, và về bản chất đây KHÔNG phải "tên riêng" của Phần Thân, chỉ
            # là 1 mảng cơ thể của thân chính. Dùng nhãn chung "Phần Thân" thay thế (đã
            # chốt với Admin) — nơi cần biết thân chính nào sở hữu phần này thì tra qua
            # `parent_id` (đã có sẵn ở entry bên dưới), không cần nhét vào chuỗi `name`.
            "name": f"🦾 Phần Thân — {part['name']}",
            "identity": main_entry["identity"],
            "equip_key": main_entry["equip_key"],
            "hp": hp,
            "max_hp": hp,
            "sanity": 0,
            "phase": 1,
            "sub_phase": 1,
            "dice": 1,
            "status": {"burn": 0, "bleed": 0, "tremor": 0},
            "action": None,
            "target_id": None,
            "clash_cooldown": 0,
            "block_debuff_stacks": 0,
            "ranged_form": False,
            "is_boss_part": True,
            "parent_id": main_id,
            "part_skill": part,
            "skill_cd_left": 0,
        }

    # Trừ thẳng tổng HP đã "cắt" cho các Phần Thân khỏi thân chính — thân chính LUÔN
    # còn lại ít nhất (1 - MAX_TOTAL_CARVE_PERCENT) = 15% Max HP gốc, không bao giờ về 0.
    remaining_max_hp = max(1, original_max_hp - carved_total_hp)
    main_entry["max_hp"] = remaining_max_hp
    main_entry["hp"] = remaining_max_hp

    return entries


def is_boss_part(entry: dict) -> bool:
    return bool(entry.get("is_boss_part"))


def total_hp(main_id: int, enemies: dict) -> int:
    """HP "thân chính" THẬT SỰ dùng để hiển thị và xét dọn sạch Tầng/Đợt Tràn (xem quy
    tắc 6, docstring đầu file) = main_entry["hp"] (lõi — KHÔNG đổi ý nghĩa, đòn nhắm
    thẳng thân chính vẫn trừ vào đây như cũ) CỘNG tổng HP còn lại của TẤT CẢ Phần Thân
    có `parent_id == main_id` đang sống. Trả về 0 nếu `main_id` không tồn tại trong
    `enemies` (đã bị dọn khỏi dict). An toàn cho Boss KHÔNG có Phần Thân — lúc đó không
    entry nào khớp parent_id, trả thẳng main_entry["hp"] như trước giờ."""
    main_entry = enemies.get(main_id)
    if main_entry is None:
        return 0
    parts_hp = sum(
        max(0, e.get("hp", 0)) for e in enemies.values()
        if is_boss_part(e) and e.get("parent_id") == main_id
    )
    return max(0, main_entry.get("hp", 0)) + parts_hp


def total_max_hp(main_id: int, enemies: dict) -> int:
    """Max HP "thân chính" THẬT SỰ (lõi + tổng Max HP mọi Phần Thân, kể cả đã bị hạ) —
    dùng làm mẫu số cho thanh HP. Trả về 0 nếu `main_id` không tồn tại."""
    main_entry = enemies.get(main_id)
    if main_entry is None:
        return 0
    parts_max_hp = sum(
        max(0, e.get("max_hp", 0)) for e in enemies.values()
        if is_boss_part(e) and e.get("parent_id") == main_id
    )
    return max(0, main_entry.get("max_hp", 0)) + parts_max_hp


def is_main_defeated(main_id: int, enemies: dict) -> bool:
    """True nếu thân chính `main_id` đã THỰC SỰ gục — cả lõi LẪN toàn bộ Phần Thân của
    nó đều đã cạn (total_hp() <= 0), KHÔNG PHẢI chỉ riêng lõi về 0 (quy tắc 6, docstring
    đầu file)."""
    return total_hp(main_id, enemies) <= 0


def boss_target_buttons_needed(enemies: dict) -> bool:
    """True nếu `enemies` hiện có ÍT NHẤT 1 thân chính CÒN SỐNG mang pool giải phẫu
    (tra BOSS_BODY_ANATOMY qua has_body_parts(equip_key)) — dùng để quyết định có gắn
    kèm BossPartTargetView (cogs/dungeon.py) vào embed trạng thái Dungeon/Đợt Tràn hay
    không. Quái/Boss KHÔNG có Phần Thân vẫn chọn mục tiêu bằng cách gõ số Quái như cũ,
    KHÔNG cần (và không hiện) nút bấm — chỉ đúng những trận có Boss thuộc
    BOSS_BODY_ANATOMY mới có thêm UI này, đúng phạm vi đã thống nhất (chỉ thay cách chọn
    target cho riêng Boss, cơ chế đánh/ lệnh giữ nguyên)."""
    for e in enemies.values():
        if is_boss_part(e):
            continue
        if e.get("hp", 0) <= 0:
            continue
        if has_body_parts(e.get("equip_key")):
            return True
    return False


def roll_part_ai_action(entry: dict, target_id: int, atk_min: int, atk_max: int) -> dict:
    """Roll 1 hành động AI cho ĐÚNG 1 entry Phần Thân — gọi từ
    core/dungeon_battle.py::generate_ai_actions() THAY cho nhánh choices
    attack/block/evade/clash thường (Phần Thân KHÔNG Block/Evade/Clash, CHỈ tấn công —
    đúng tinh thần "cánh tay chỉ biết đánh").

    ƯU TIÊN dùng Chiêu Thức riêng (part_skill, xem BOSS_BODY_ANATOMY) nếu đã hết hồi
    chiêu (skill_cd_left <= 0) — PART_SKILL_USE_CHANCE (15%)/lượt để không spam liên
    tục 1 chiêu, xen kẽ với Đánh Thường (dùng atk_min/atk_max của CHÍNH thân chính,
    truyền vào từ generate_ai_actions() vì Phần Thân không có ATK riêng trong
    data/identities.py) — GIỐNG đúng cảm giác 2 dòng hành động độc lập ('Left Arm:
    Using Thirst for Blood' / 'Right Arm: Attacking') như ảnh mẫu.

    🎯 Coin Hit 90% — ĐỒNG BỘ với thân chính Boss/Quái thường (core/coin_types.py::
    roll_coin_hits(), xem generate_ai_actions()): CẢ 2 nhánh (Đánh Thường lẫn Chiêu
    Thức riêng) đều roll qua roll_coin_hits() trước khi cộng dmg — MỖI Dice có 10%
    khả năng Trượt hẳn (0 dmg cho Dice đó), KHÔNG còn chắc trúng 100% như trước (bản
    trước Phần Thân bị bỏ sót, mạnh hơn thân chính Boss ở khoản độ ổn định).

    Tự trừ skill_cd_left ngay tại đây (bất kể ra Chiêu Thức hay Đánh Thường lượt này) —
    KHÔNG cần thêm chỗ tick cooldown riêng nào khác."""
    part_skill = entry.get("part_skill") or {}
    can_use_skill = bool(part_skill) and entry.get("skill_cd_left", 0) <= 0

    if can_use_skill and random.random() < PART_SKILL_USE_CHANCE:
        dice = part_skill.get("skill_dice", 1)
        dmg_min = part_skill.get("skill_dmg_min", atk_min)
        dmg_max = part_skill.get("skill_dmg_max", atk_max)
        dmg = sum(random.randint(dmg_min, dmg_max) for _hit in roll_coin_hits(dice) if _hit)  # 🎯 Coin Hit 90% — ĐỒNG BỘ với Đánh Thường/Skill của Quái thường & thân chính Boss (trước đây bỏ sót, Phần Thân luôn trúng 100%).
        entry["skill_cd_left"] = part_skill.get("skill_cd", 2)
        action = {
            "type": "skill", "value": dmg,
            "skill_name": part_skill.get("skill_name", "???"),
            "target_id": target_id,
        }
    else:
        dmg = sum(random.randint(atk_min, atk_max) for _hit in roll_coin_hits(entry.get("dice", 1)) if _hit)  # 🎯 Coin Hit 90% — ĐỒNG BỘ, xem ghi chú nhánh skill ở trên.
        action = {"type": "attack", "value": dmg, "target_id": target_id}

    if entry.get("skill_cd_left", 0) > 0:
        entry["skill_cd_left"] -= 1
    return action


def main_body_alive(enemies: dict) -> bool:
    """True nếu CÒN ÍT NHẤT 1 thân chính (entry KHÔNG có is_boss_part) mà total_hp()
    của nó > 0 — tức lõi CỘNG mọi Phần Thân của nó CHƯA cạn hết cùng lúc (quy tắc 6,
    docstring đầu file — bản "1 pool chung", THAY cho check hp<=0 thuần của riêng lõi
    trước đây). Dùng THAY cho `all(e["hp"] <= 0 for e in enemies.values())` khi
    Tầng/Đợt Tràn đang có Phần Thân trộn lẫn trong `enemies`."""
    mains = [(eid, e) for eid, e in enemies.items() if not is_boss_part(e)]
    if not mains:
        return False
    return any(total_hp(eid, enemies) > 0 for eid, _ in mains)


def all_cleared(enemies: dict) -> bool:
    """Điều kiện 'dọn sạch Tầng/Đợt Tràn' khi có Phần Thân trộn lẫn — CHỈ cần thân
    chính chết, Phần Thân còn sống hay đã bị hạ đều KHÔNG ảnh hưởng."""
    return not main_body_alive(enemies)


def filter_out_parts(eids: set[int], enemies: dict) -> set[int]:
    """Lọc bỏ eid của Phần Thân khỏi 1 tập hợp (VD newly_dead_enemies ở
    core/dungeon_battle.py::resolve_turn()) — Phần Thân chết KHÔNG tính là '1 quái đã
    hạ' cho Fixer Trial/Quest Office/escaped_count, vì bản chất chỉ là 1 vùng thân của
    CÙNG 1 Boss, không phải quái độc lập (xem quy tắc 7, docstring đầu file)."""
    return {eid for eid in eids if not is_boss_part(enemies.get(eid, {}))}