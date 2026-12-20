"""core/corrosion_body_parts.py

Hệ "Phần Thân" cho THỰC THỂ ĂN MÒN (người chơi thật) trong World Corrosion Battle
(core/battle.py, world_corrosion_mode=True) — MIRROR tinh thần core/boss_parts.py
(Boss AI trong Dungeon/Đợt Tràn) nhưng áp dụng cho 1 NGƯỜI CHƠI đang tự điều khiển lượt
của chính mình, KHÔNG phải AI. Xem thảo luận thiết kế đã chốt với Admin.

📐 QUY TẮC (đã chốt với Admin):
    1. CHỈ bên ĐANG is_corrupted=True (bot.corrosion_states, xem core/corrosion_cult.py)
       mới có Phần Thân — Fixer tấn công (dù Grade/Cấp cao tới đâu) KHÔNG có Phần Thân
       của riêng họ, chỉ có 1 khối HP chính như bình thường.
    2. Số Phần Thân = PART_COUNT_BY_TIER theo Cấp Ăn Mòn hiện tại của CHÍNH người đó
       (core/corrosion_tiers.py::part_count_for_entity()) — Cấp càng cao càng nhiều
       Phần Thân. Chưa từng đạt Grade nào (tier=None) -> KHÔNG có Phần Thân (0).
    3. Chiêu Thức của MỖI Phần Thân LẤY THẲNG từ danh sách Skill THẬT trong
       identity.skill_list của Identity người đó đang equip lúc vào trận — random chọn,
       CHO PHÉP lặp nếu Identity không đủ Skill riêng cho từng phần (mirror quy tắc 8 ở
       core/boss_parts.py). Đây CHỈ là NHÃN hiển thị (tên Skill được gắn cho Phần Thân
       đó) — KHÔNG có AI riêng tự ra đòn, xem quy tắc 6.
    4. HP Phần Thân CẮT THẲNG từ Max HP thân chính (mirror quy tắc 3, boss_parts.py):
       tổng HP chia cho các Phần Thân bị trừ khỏi Max HP người đó, KHÔNG PHẢI HP cộng
       thêm — an toàn ở mức MAX_TOTAL_CARVE_PERCENT (70%), thân chính LUÔN còn tối
       thiểu 30% Max HP gốc làm "lõi", không bao giờ bị cắt sạch.
    5. ⚠️ BẢN CẬP NHẬT "1 POOL CHUNG" (đã chốt với Admin): "HP thân chính" mà người
       chơi/Admin nhìn thấy giờ KHÔNG CÒN là 1 con số độc lập, tách biệt hoàn toàn khỏi
       Phần Thân như bản cũ — nó LUÔN được TÍNH LẠI bằng player["hp"] (phần lõi, con số
       này KHÔNG đổi tên/đổi ý nghĩa, vẫn là chỗ mọi nguồn sát thương "chung chung"
       không nhắm Phần Thân cụ thể trừ vào — Burn/Bleed/tự đánh trúng mình khi Ăn Mòn
       lệch mục tiêu/... vẫn trừ thẳng vào đây y hệt bản cũ, KHÔNG SỬA GÌ) CỘNG tổng HP
       còn lại của TẤT CẢ Phần Thân đang sống — xem total_hp()/total_max_hp() bên dưới.
       Vì vậy: đánh trúng 1 Phần Thân (làm nó mất máu hoặc bị hạ hẳn) VẪN trừ đúng vào
       pool HP riêng của Phần Thân đó y như bản cũ (apply_damage() không đổi cách trừ),
       nhưng vì "HP thân chính hiển thị" giờ LUÔN là total_hp() = lõi + tổng Phần Thân,
       đòn đó NGAY LẬP TỨC kéo tụt theo cả con số hiển thị đó — không còn 2 pool "không
       liên quan gì nhau" như bản cũ nữa. Trận kết thúc khi total_hp() về 0 (tức là cả
       lõi LẪN toàn bộ Phần Thân đều đã cạn cùng lúc), xem is_defeated() — KHÔNG PHẢI
       chỉ riêng player["hp"] (lõi) về 0 như bản cũ.
    6. ⚠️ KHÁC HẲN core/boss_parts.py (điểm khác biệt CỐT LÕI đã chốt): người chơi sở
       hữu Phần Thân vẫn HOÀN TOÀN tự điều khiển lượt của chính mình như bình thường
       (không phải AI). Phần Thân ở đây CHỈ đóng vai trò 1 LỚP HP PHỤ mà ĐỐI THỦ có thể
       chọn để nhắm vào khi tấn công — bản thân Phần Thân KHÔNG tự ra đòn, KHÔNG có
       cooldown Skill riêng, KHÔNG có AI. `skill_name`/`skill_dice`/... trên mỗi Phần
       Thân chỉ để HIỂN THỊ ("mảng cơ thể nào đang bị nhắm"), không ảnh hưởng gameplay.
    7. KHÔNG chọn Phần Thân cụ thể khi tấn công (target_part=None), hoặc chọn 1 Phần
       Thân đã bị hạ/không tồn tại -> mặc định TỰ ĐỘNG rơi về nhắm thẳng THÂN CHÍNH
       (im lặng, không báo lỗi) — giữ nguyên hành vi hiện tại cho bất kỳ ai không đụng
       gì tới module này.

⚠️ Module CHỈ LÀ LOGIC THUẦN (không import discord), theo đúng quy ước "pure Python"
của core/boss_parts.py, core/coin_types.py, core/corrosion_tiers.py — dùng được từ CẢ
core/battle.py lẫn cogs/combat.py mà không gây import vòng.

🎯 COIN HIT 90% (bản vá đồng bộ): trước bản này, Đánh Thường/Skill/Block của Phần Thân
Ăn Mòn CỘNG THẲNG random.randint() theo số Dice, LUÔN "trúng" 100% mỗi Dice — không
đồng bộ với core/boss_parts.py (Phần Thân Boss, ĐÃ áp Coin Hit từ trước) lẫn thân chính
(core/battle.py::roll_block()/roll_skill()/roll_ego(), CŨNG áp Coin Hit cho World
Corrosion Battle) khiến Phần Thân Ăn Mòn ổn định/mạnh hơn bất thường so với phần còn lại
của chính nó. Từ bản này: roll_part_ai_action() dùng roll_coin_hits() (core/coin_types.py)
cho CẢ 3 nhánh Skill/Attack/Block — MỖI Dice có 10% khả năng Trượt hẳn (0 dmg cho Dice
đó) trước khi cộng tổng, y hệt cách boss_parts.py::roll_part_ai_action() đã làm.
"""
import random

from core.coin_types import roll_coin_hits

# Số Phần Thân TỐI THIỂU khi build_body_parts() được gọi với part_count > 0 — an toàn
# phòng trường hợp part_count truyền vào nhỏ hơn mức này (không nên xảy ra với
# PART_COUNT_BY_TIER hiện tại, tất cả đều >= 2, nhưng vẫn chặn để không bao giờ tạo ra
# đúng 1 Phần Thân "trơ trọi").
MIN_PARTS = 2

# Trần % HP TỐI ĐA được phép "cắt" khỏi thân chính để chia cho các Phần Thân (mirror quy
# tắc 3, core/boss_parts.py::MAX_TOTAL_CARVE_PERCENT) — thấp hơn Boss (85%) vì đây là 1
# người chơi thật cần giữ đủ HP chính để không bị hạ quá dễ chỉ vì có nhiều Phần Thân.
MAX_TOTAL_CARVE_PERCENT = 0.70

# Tên hiển thị cho từng Phần Thân — random chọn KHÔNG lặp cho tới khi hết danh sách rồi
# mới vòng lại (xem build_body_parts()), giống cảm giác "Tay/Chân/Thân/Đầu" của Boss.
PART_NAMES = ["Cánh Tay Trái", "Cánh Tay Phải", "Chân Trái", "Chân Phải", "Thân", "Đầu"]


def build_body_parts(player: dict, identity, part_count: int) -> None:
    """Gắn `player["body_parts"] = {part_id: {...}}` cho 1 player dict trong
    core/battle.py::Battle.players — gọi ĐÚNG 1 LẦN ngay lúc khởi tạo trận
    (Battle.__init__) cho bên đang is_corrupted=True (Cog tự tính `part_count` qua
    core/corrosion_tiers.py::part_count_for_entity() rồi truyền vào). SỬA TRỰC TIẾP
    player["hp"]/player["max_hp"] (trừ đi đúng tổng HP đã "cắt", có áp trần
    MAX_TOTAL_CARVE_PERCENT — xem quy tắc 4, docstring đầu file).

    Không làm gì (no-op, KHÔNG gắn "body_parts") nếu `part_count` <= 0 (chưa xếp Cấp
    nào) hoặc Identity không có Skill nào trong skill_list (không có gì để gắn nhãn cho
    Phần Thân) — has_parts() sẽ trả False, mọi chỗ gọi khác tự fallback về hành vi cũ."""
    if part_count <= 0 or not identity.skill_list:
        return

    count = max(MIN_PARTS, part_count)

    names = list(PART_NAMES)
    random.shuffle(names)
    chosen_names = [names[i % len(names)] for i in range(count)]

    skills = list(identity.skill_list)
    random.shuffle(skills)
    # Đủ Skill riêng cho từng phần thì không lặp; thiếu thì tái dùng vòng lại (mirror
    # quy tắc 8, core/boss_parts.py — CHO PHÉP nhiều Phần Thân dùng chung 1 tên Skill).
    part_skills = [skills[i % len(skills)] for i in range(count)]

    original_max_hp = player["max_hp"]
    per_part_percent = MAX_TOTAL_CARVE_PERCENT / count

    body_parts: dict[int, dict] = {}
    carved_total_hp = 0
    for i in range(count):
        hp = max(1, int(original_max_hp * per_part_percent))
        carved_total_hp += hp
        sk = part_skills[i]
        body_parts[i + 1] = {
            "part_key": f"part_{i + 1}",
            "name": chosen_names[i],
            "hp": hp,
            "max_hp": hp,
            "skill_name": sk.name,
            "skill_dice": sk.dice,
            "skill_dmg_min": sk.dmg_min,
            "skill_dmg_max": sk.dmg_max,
            # 🤖 AI Phần Thân (roll_part_ai_action() bên dưới) — CD riêng cho Chiêu Thức
            # của TỪNG Phần Thân, KHÔNG dùng chung CD với Skill của lõi (người chơi vẫn
            # tự bấm /skill cho lõi như bình thường, độc lập hoàn toàn với AI này).
            "skill_cd_left": 0,
            # 🛡️ Giá trị Block ĐÃ ROLL cho lượt hiện tại (None = không Block lượt này) —
            # roll ĐÚNG 1 LẦN/lượt (roll_part_ai_action), dùng CHUNG cho MỌI đòn Skill/EGO
            # của MỌI Fixer nhắm trúng phần này trong lượt đó (không roll lại theo từng
            # đòn, không bị trừ dần) — xem resolve_part_defense(). Bị reset về None ở đầu
            # mỗi lượt mới qua clear_part_round_blocks().
            "block_value": None,
        }

    # Trừ thẳng tổng HP đã "cắt" khỏi thân chính — LUÔN còn lại ít nhất
    # (1 - MAX_TOTAL_CARVE_PERCENT) = 30% Max HP gốc, không bao giờ về 0 (quy tắc 4).
    remaining_max_hp = max(1, original_max_hp - carved_total_hp)
    player["max_hp"] = remaining_max_hp
    player["hp"] = remaining_max_hp
    player["body_parts"] = body_parts


def has_parts(player: dict) -> bool:
    """True nếu `player` (1 entry trong Battle.players) đang mang Phần Thân — dùng để
    quyết định có route sát thương qua apply_damage() hay đi thẳng player["hp"] như cũ."""
    return bool(player.get("body_parts"))


def part_alive(player: dict, part_id: int) -> bool:
    part = (player.get("body_parts") or {}).get(part_id)
    return bool(part) and part["hp"] > 0


def resolve_target_part(player: dict, requested_part_id: int | None) -> int | None:
    """Trả về part_id HỢP LỆ để nhắm vào, hoặc None nếu nên nhắm thẳng thân chính —
    KHÔNG chọn gì, chọn phần không tồn tại, hoặc phần đã bị hạ đều tự fallback về thân
    chính, KHÔNG báo lỗi (xem quy tắc 7, docstring đầu file)."""
    if requested_part_id is None:
        return None
    if part_alive(player, requested_part_id):
        return requested_part_id
    return None


def apply_damage(player: dict, dmg: int, target_part_id: int | None = None,
                  is_skill_type: bool = False) -> dict:
    """Trừ `dmg` vào ĐÚNG chỗ: Phần Thân (nếu `target_part_id` hợp lệ & còn sống) hoặc
    thân chính (mặc định/fallback). Trả về:
        {"hit": "part" | "main", "part_name": str | None, "part_destroyed": bool,
         "blocked": bool, "damage_dealt": int}
    — nơi gọi (core/battle.py) dùng để build thêm 1 dòng log khi trúng Phần Thân.

    `is_skill_type`: True nếu đòn tới là Skill/EGO (CÓ thể bị Block), False nếu là Đánh
    Thường (KHÔNG BAO GIỜ bị Block chặn — giữ đúng luật hiện có "Block chỉ đỡ Skill,
    KHÔNG chặn Attack cơ bản", xem guide.py mục 5). Mặc định False để tương thích ngược
    100% với mọi lời gọi apply_damage() CŨ (VD battle.py hiện tại đang gọi đúng 3 tham
    số đầu, chưa biết về Block Phần Thân) — hành vi y hệt bản trước khi có tham số này.

    Khi trúng Phần Thân ĐANG Block (part["block_value"] is not None) VÀ `is_skill_type`
    True -> đi qua resolve_part_defense() để so Block vs dmg (xem hàm đó): Block thắng
    -> damage_dealt = 0 (chặn hoàn toàn, KHÔNG trừ HP); Block thua -> damage_dealt = dmg
    NGUYÊN VẸN (True Damage — KHÁC lõi, KHÔNG nhân x2/không Stagger cho riêng Phần Thân,
    xem quy tắc đã chốt). Đánh Thường hoặc Phần Thân không Block lượt này -> damage_dealt
    = dmg thẳng, y hệt hành vi cũ."""
    part_id = resolve_target_part(player, target_part_id)
    if part_id is not None:
        part = player["body_parts"][part_id]
        defense = resolve_part_defense(part, dmg, is_skill_type)
        dealt = defense["damage"]
        part["hp"] = max(0, part["hp"] - dealt)
        return {
            "hit": "part", "part_name": part["name"], "part_destroyed": part["hp"] <= 0,
            "blocked": defense["blocked"], "damage_dealt": dealt,
        }
    player["hp"] = max(0, player["hp"] - dmg)
    return {"hit": "main", "part_name": None, "part_destroyed": False,
            "blocked": False, "damage_dealt": dmg}


def resolve_part_defense(part: dict, incoming_dmg: int, is_skill_type: bool) -> dict:
    """So Block ĐÃ ROLL của `part` (part["block_value"], None nếu lượt này AI không chọn
    Block) với 1 đòn tới `incoming_dmg`. Trả về {"blocked": bool, "damage": int}.

    Đánh Thường (`is_skill_type` False) LUÔN xuyên qua Block, KHÔNG so kèo gì cả — giữ
    đúng luật "Block chỉ đỡ Skill" hiện có của lõi (guide.py mục 5), áp dụng y hệt cho
    Phần Thân.

    Skill/EGO (`is_skill_type` True) VÀ Phần Thân đang Block lượt này:
        - block_value >= incoming_dmg -> chặn HOÀN TOÀN (damage = 0). Không có khái
          niệm "đỡ được 1 phần" — giống hệt cách lõi ĐỠ THÀNH CÔNG (xem battle.py
          resolve_turn(), block_val >= dmg).
        - block_value < incoming_dmg -> ĐỠ TRƯỢT -> True Damage: damage = incoming_dmg
          NGUYÊN VẸN, KHÔNG nhân x2 (khác Stagger của lõi) và KHÔNG gây Choáng riêng
          cho Phần Thân đó — Phần Thân không có khái niệm Stagger cá nhân (quy tắc đã
          chốt: Stagger toàn cục do ngưỡng HP tổng quyết định, xử lý ở battle.py, không
          phải do 1 lần đỡ trượt của riêng 1 Phần Thân)."""
    if is_skill_type and part.get("block_value") is not None:
        block_value = part["block_value"]
        if block_value >= incoming_dmg:
            return {"blocked": True, "damage": 0}
        return {"blocked": False, "damage": incoming_dmg}
    return {"blocked": False, "damage": incoming_dmg}


def clear_part_round_blocks(player: dict) -> None:
    """Reset `block_value` về None cho MỌI Phần Thân còn khai báo — gọi ở ĐẦU mỗi lượt
    mới (core/battle.py), TRƯỚC khi roll_part_ai_action() chạy lại cho lượt đó. Bắt buộc
    phải reset thủ công vì block_value CỐ Ý sống sót suốt lượt (dùng chung cho mọi đòn
    tới trong lượt, xem docstring resolve_part_defense()) — không tự hết hạn nếu không
    có bước dọn dẹp này, Phần Thân sẽ bị kẹt ở trạng thái Block mãi mãi. An toàn gọi cho
    player KHÔNG có Phần Thân (no-op)."""
    for part in (player.get("body_parts") or {}).values():
        part["block_value"] = None


def pick_lowest_hp_target(targets: list[dict]) -> dict | None:
    """Chọn 1 mục tiêu (dict Fixer, cần key "hp") để Phần Thân AI nhắm tới: ưu tiên HP
    THẤP NHẤT trong danh sách `targets` (đã lọc sẵn CHỈ còn Fixer đang sống — hàm này
    KHÔNG tự lọc hp > 0, nơi gọi phải tự đảm bảo). Nhiều Fixer cùng bằng HP thấp nhất ->
    random.choice trong nhóm đó (không luôn chọn đúng 1 người cố định gây cảm giác máy
    móc). Trả về None nếu `targets` rỗng — nơi gọi (roll_part_ai_action) tự fallback
    sang hành động khác (KHÔNG raise lỗi), khớp quy tắc 7 "không có gì hợp lệ để nhắm
    thì rơi về mặc định, im lặng không báo lỗi" đã áp dụng xuyên suốt module này."""
    if not targets:
        return None
    lowest_hp = min(t["hp"] for t in targets)
    candidates = [t for t in targets if t["hp"] == lowest_hp]
    return random.choice(candidates)


def is_self_preservation_mode(player: dict, low_hp_threshold_percent: float) -> bool:
    """True nếu tổng HP hiện tại (total_hp(), lõi + mọi Phần Thân còn sống) đã tụt xuống
    bằng hoặc dưới `low_hp_threshold_percent` (0.0-1.0) của total_max_hp() -> AI Phần
    Thân chuyển sang bộ trọng số PART_ACTION_WEIGHTS_LOW_HP (ưu tiên Block, gần như bỏ
    Attack/Skill) thay vì PART_ACTION_WEIGHTS_NORMAL.

    ⚠️ `low_hp_threshold_percent` CỐ Ý là tham số, KHÔNG hardcode trong module này — theo
    đúng chốt thiết kế "dùng chung đúng ngưỡng Stagger toàn cục", mà ngưỡng đó hiện vẫn
    đang chờ chốt số cụ thể bên core/battle.py (nơi implement Stagger toàn cục cho lõi +
    Phần Thân). Khi ngưỡng đó chốt xong, nơi gọi (battle.py) chỉ cần truyền đúng số đó
    vào đây, KHÔNG cần sửa gì trong corrosion_body_parts.py."""
    total_max = total_max_hp(player)
    if total_max <= 0:
        return False
    return (total_hp(player) / total_max) <= low_hp_threshold_percent


# Trọng số chọn hành động của AI Phần Thân mỗi lượt (roll_part_ai_action) — CỘNG DỒN lại
# phải bằng 1.0. "skill" chỉ THỰC SỰ được chọn nếu đang hết CD (skill_cd_left <= 0); còn
# hết CD thì trọng số "skill" bị gộp thẳng vào "attack" trước khi roll (xem
# roll_part_ai_action()), KHÔNG rơi vào "block" — giữ đúng tinh thần "Phần Thân bình
# thường vẫn chủ động tấn công là chính, Block chỉ là lựa chọn phụ/nền".
PART_ACTION_WEIGHTS_NORMAL: dict[str, float] = {"attack": 0.50, "skill": 0.40, "block": 0.10}

# Dưới ngưỡng self-preservation (HP tổng dị thường xuống thấp) -> AI Phần Thân đảo hẳn
# ưu tiên sang tự vệ, gần như bỏ luôn Chiêu Thức để dồn vào Block cứu mạng.
PART_ACTION_WEIGHTS_LOW_HP: dict[str, float] = {"attack": 0.10, "skill": 0.20, "block": 0.70}


def roll_part_ai_action(part: dict, targets: list[dict], atk_min: int, atk_max: int,
                         block_dice_cap: int, def_min: int, def_max: int,
                         low_hp_mode: bool) -> dict | None:
    """Roll 1 hành động AI cho ĐÚNG 1 Phần Thân trong ĐÚNG 1 lượt — mirror tinh thần
    boss_parts.py::roll_part_ai_action() nhưng thêm lựa chọn "block" (Phần Thân người
    chơi CÓ Block, khác Phần Thân Boss chỉ biết đánh — xem quy tắc đã chốt) và target
    ưu tiên HP thấp nhất thay vì luôn nhắm cố định 1 đối thủ.

    Tham số `atk_min`/`atk_max`: dải sát thương Đánh Thường của CHÍNH lõi (Phần Thân
    không có ATK riêng trong data/identities.py, dùng chung với lõi — giống cách
    boss_parts.py nhận atk_min/atk_max từ thân chính). Đánh Thường CHỈ roll ĐÚNG 1 LẦN
    (KHÔNG nhân theo Dice) — khớp đúng core/battle.py::roll_attack() (chỉ Skill mới có
    khái niệm nhiều Dice). `block_dice_cap`/`def_min`/`def_max`: y hệt số Dice Block +
    dải DEF của lõi (core/battle.py::roll_block, self.block_dice_caps[user_id] theo
    Cấp) — Phần Thân Block CÙNG SỐ Dice với lõi, đã chốt thiết kế "block dice giống bản
    chính". `low_hp_mode`: kết quả is_self_preservation_mode() gọi trước đó bên
    battle.py.

    Trả về action dict, 1 trong 3 dạng:
        {"type": "attack", "target_id": ..., "value": dmg}
        {"type": "skill", "target_id": ..., "value": dmg, "skill_name": str}
        {"type": "block", "value": block_val}   (không có target — Block không nhắm ai)
    Trả về None nếu Phần Thân đã bị hạ (part["hp"] <= 0, không nên bị gọi nhưng vẫn tự
    chặn an toàn) HOẶC không có target hợp lệ nào cho attack/skill (auto rơi về "block"
    làm phương án cuối, để Phần Thân không "đứng im" hoàn toàn 1 lượt).

    Tự trừ skill_cd_left ngay tại đây (bất kể lượt này ra hành động gì) — KHÔNG cần
    thêm chỗ tick cooldown riêng nào khác, mirror đúng cách boss_parts.py làm."""
    if part.get("hp", 0) <= 0:
        return None

    alive_targets = [t for t in targets if t.get("hp", 0) > 0]
    weights = dict(PART_ACTION_WEIGHTS_LOW_HP if low_hp_mode else PART_ACTION_WEIGHTS_NORMAL)

    can_use_skill = part.get("skill_cd_left", 0) <= 0
    if not can_use_skill:
        # Hết lượt dùng Skill (đang CD) -> gộp trọng số "skill" vào "attack", KHÔNG rơi
        # vào "block" (xem docstring PART_ACTION_WEIGHTS_NORMAL).
        weights["attack"] += weights.pop("skill")

    if not alive_targets:
        # Không còn Fixer nào sống để nhắm -> attack/skill vô nghĩa, rơi thẳng về block
        # làm phương án cuối thay vì "đứng im" (không có target thì Block vẫn luôn hợp
        # lệ vì Block không cần nhắm ai).
        action_type = "block"
    else:
        action_type = random.choices(list(weights.keys()), weights=list(weights.values()), k=1)[0]

    if part.get("skill_cd_left", 0) > 0:
        part["skill_cd_left"] -= 1

    if action_type == "block":
        block_val = sum(random.randint(def_min, def_max) for _hit in roll_coin_hits(max(1, block_dice_cap)) if _hit)  # 🎯 Coin Hit 90%.
        part["block_value"] = block_val
        return {"type": "block", "value": block_val}

    target = pick_lowest_hp_target(alive_targets)
    if target is None:
        # An toàn 2 lớp: lẽ ra đã lọc ở nhánh alive_targets rỗng phía trên, nhưng giữ
        # fallback này phòng targets truyền vào thiếu key "hp" hoặc dữ liệu lạ.
        block_val = sum(random.randint(def_min, def_max) for _hit in roll_coin_hits(max(1, block_dice_cap)) if _hit)  # 🎯 Coin Hit 90%.
        part["block_value"] = block_val
        return {"type": "block", "value": block_val}

    if action_type == "skill":
        dice = part.get("skill_dice", 1)
        dmg_min = part.get("skill_dmg_min", atk_min)
        dmg_max = part.get("skill_dmg_max", atk_max)
        dmg = sum(random.randint(dmg_min, dmg_max) for _hit in roll_coin_hits(dice) if _hit)  # 🎯 Coin Hit 90%.
        part["skill_cd_left"] = PART_SKILL_CD
        return {"type": "skill", "target_id": target.get("id"), "value": dmg,
                "skill_name": part.get("skill_name", "???")}

    # 🎯 Coin Hit 90% — ĐỒNG BỘ với Đánh Thường của Phần Thân Boss (core/boss_parts.py)
    # và thân chính Quái/Boss thường (core/dungeon_battle.py::generate_ai_actions()):
    # Phần Thân không có field "dice" riêng cho Đánh Thường (chỉ Skill mới có
    # skill_dice) nên coi như 1 Dice (part.get("dice", 1)) — vẫn có 10% khả năng Trượt
    # hẳn (0 dmg) thay vì chắc trúng 100% như trước.
    dmg = sum(random.randint(atk_min, atk_max) for _hit in roll_coin_hits(part.get("dice", 1)) if _hit)
    return {"type": "attack", "target_id": target.get("id"), "value": dmg}


# CD (số lượt) của Chiêu Thức riêng 1 Phần Thân sau khi dùng — mirror
# boss_parts.py::PART_SKILL_USE_CHANCE nhưng đổi mô hình sang CD cứng (đã chốt thiết kế
# "corrosion true cũng được, skill giới hạn cd thôi" — không dùng % roll riêng như Boss,
# CD tự nhiên đã giới hạn tần suất dùng Skill mà không cần thêm lớp xác suất chồng lên).
PART_SKILL_CD = 2


def total_hp(player: dict) -> int:
    """HP "thân chính" THẬT SỰ dùng để hiển thị và xét thua cuộc (xem quy tắc 5,
    docstring đầu file) = player["hp"] (lõi — KHÔNG đổi ý nghĩa, vẫn là chỗ mọi nguồn
    sát thương không nhắm Phần Thân cụ thể trừ vào, y hệt bản cũ) CỘNG tổng HP còn lại
    của TẤT CẢ Phần Thân đang sống. An toàn cho player KHÔNG có Phần Thân (has_parts()
    False) — lúc đó chỉ đơn giản trả về player["hp"] như trước giờ, không cần nơi gọi
    tự check has_parts() trước khi dùng hàm này."""
    parts = player.get("body_parts") or {}
    return max(0, player.get("hp", 0)) + sum(max(0, p["hp"]) for p in parts.values())


def total_max_hp(player: dict) -> int:
    """Max HP "thân chính" THẬT SỰ (lõi + tổng Max HP mọi Phần Thân, kể cả đã bị hạ) —
    dùng làm mẫu số cho thanh HP/is_defeated(). An toàn cho player KHÔNG có Phần Thân,
    trả thẳng player["max_hp"] như trước giờ."""
    parts = player.get("body_parts") or {}
    return max(0, player.get("max_hp", 0)) + sum(max(0, p["max_hp"]) for p in parts.values())


def is_defeated(player: dict) -> bool:
    """True nếu player đã THỰC SỰ gục ngã — dùng THAY cho `player["hp"] <= 0` ở bất kỳ
    đâu xét điều kiện thắng/thua (VD core/battle.py::resolve_turn() xác định
    outcome["winner_id"]) khi player CÓ THỂ đang mang Phần Thân: chỉ tính là gục khi cả
    lõi LẪN toàn bộ Phần Thân đều đã cạn (total_hp() <= 0), KHÔNG PHẢI chỉ riêng lõi về
    0 (quy tắc 5, docstring đầu file). Với player KHÔNG có Phần Thân, hành vi giống hệt
    `player["hp"] <= 0` cũ (an toàn dùng thay thế ở MỌI nơi, không cần check has_parts()
    trước)."""
    return total_hp(player) <= 0


def parts_status_lines(player: dict) -> list[str]:
    """Danh sách dòng hiển thị HP từng Phần Thân (kể cả đã hạ, đánh dấu 💀) — dùng cho
    embed trạng thái World Corrosion Battle (cogs/combat.py). [] nếu không có Phần Thân.

    Phần Thân đang Block lượt này (part["block_value"] is not None — do AI vừa roll qua
    core/battle.py::_roll_corrosion_parts_ai(), xem quy tắc "1 roll/lượt, dùng chung cho
    mọi đòn tới") -> thêm 🛡️ + giá trị Block ngay sau HP, để người chơi biết Phần Thân
    nào đang thủ TRƯỚC khi lượt được giải quyết — KHÔNG đổi gì cho Phần Thân không Block
    (giữ nguyên định dạng dòng cũ)."""
    parts = player.get("body_parts") or {}
    lines = []
    for pid, part in parts.items():
        alive = part["hp"] > 0
        icon = "🦾" if alive else "💀"
        line = f"{icon} `{pid}.` {part['name']} ({part['skill_name']}): **{part['hp']}/{part['max_hp']}** HP"
        if alive and part.get("block_value") is not None:
            line += f" · 🛡️ Đang Block ({part['block_value']})"
        lines.append(line)
    return lines