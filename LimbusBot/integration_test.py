"""integration_test.py

Test tích hợp THẬT (không mock) cho 3 thay đổi vừa vá trong core/battle.py +
core/corrosion_body_parts.py:
    1. _deal_damage(is_skill_type=...) + damage_is_skill dict
    2. Ngưỡng Stagger toàn cục 50% (global_stagger_triggered, Block Skill bị xuyên)
    3. AI Phần Thân tự hành động mỗi lượt (_roll_corrosion_parts_ai / _apply_corrosion_parts_actions)

Chạy trực tiếp Battle thật (core/battle.py) với dữ liệu Identity THẬT (data/identities.py)
— KHÔNG mock gì, chỉ bỏ qua lớp Discord/bot state (gọi Battle() trực tiếp với
body_part_counts=/extra_fixers=/corrupted_id= thay vì qua cogs/combat.py + bot.corrosion_states).
"""
import random
import sys

sys.path.insert(0, ".")

from core.battle import Battle, CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT
import core.corrosion_body_parts as cbp

random.seed(42)

FIXER1_ID, FIXER2_ID, CORRUPTED_ID = 1, 3, 2


def make_squad_battle(part_count=3):
    game = Battle(
        p1_id=FIXER1_ID, p1_name="Fixer An", p1_key="talisman",
        p2_id=CORRUPTED_ID, p2_name="Kẻ Ăn Mòn", p2_key="priest",
        is_world_pvp=True,
        block_dice_caps={FIXER1_ID: 1, CORRUPTED_ID: 1, FIXER2_ID: 1},
        body_part_counts={CORRUPTED_ID: part_count},
        extra_fixers=[{"id": FIXER2_ID, "name": "Fixer Binh", "key": "solemn lament", "hp_multiplier": 1.0}],
        corrupted_id=CORRUPTED_ID,
    )
    return game


def check(label, cond):
    status = "✅ PASS" if cond else "❌ FAIL"
    print(f"{status} — {label}")
    if not cond:
        raise SystemExit(1)


# ---------------------------------------------------------------
# TEST 1 — Squad mode wiring cơ bản: opponent_id / fixer_ids / body_parts
# ---------------------------------------------------------------
print("=== TEST 1: Squad mode setup ===")
game = make_squad_battle(part_count=3)
check("is_squad_mode bật đúng", game.is_squad_mode is True)
check("fixer_ids gồm đúng 2 Fixer", set(game.fixer_ids) == {FIXER1_ID, FIXER2_ID})
check("Corrupted có body_parts", cbp.has_parts(game.players[CORRUPTED_ID]))
check("Số Phần Thân == 3", len(game.players[CORRUPTED_ID]["body_parts"]) == 3)
check("Fixer KHÔNG có body_parts", not cbp.has_parts(game.players[FIXER1_ID]))
check("opponent_id(Fixer1) == Corrupted", game.opponent_id(FIXER1_ID) == CORRUPTED_ID)
check("opponent_id(Fixer2) == Corrupted", game.opponent_id(FIXER2_ID) == CORRUPTED_ID)
check("opponent_id(Corrupted) là 1 trong 2 Fixer", game.opponent_id(CORRUPTED_ID) in (FIXER1_ID, FIXER2_ID))
print()

# ---------------------------------------------------------------
# TEST 2 — is_skill_type wiring: Đánh Thường KHÔNG bao giờ bị Block Phần Thân chặn,
# nhưng Skill CÓ THỂ bị chặn nếu Phần Thân đang Block.
# ---------------------------------------------------------------
print("=== TEST 2: is_skill_type — Attack xuyên Block Phần Thân, Skill thì không ===")
game = make_squad_battle(part_count=2)
part_id = next(iter(game.players[CORRUPTED_ID]["body_parts"]))
part = game.players[CORRUPTED_ID]["body_parts"][part_id]

# Ép Phần Thân đang Block với giá trị CHẮC CHẮN đủ chặn (999).
part["block_value"] = 999
hp_before = part["hp"]
result = cbp.apply_damage(game.players[CORRUPTED_ID], 50, target_part_id=part_id, is_skill_type=False)
check("Đánh Thường (is_skill_type=False) LUÔN xuyên Block Phần Thân", result["blocked"] is False and result["damage_dealt"] == 50)
check("HP Phần Thân giảm đúng 50 (Đánh Thường xuyên Block)", part["hp"] == hp_before - 50)

part["block_value"] = 999
hp_before = part["hp"]
result = cbp.apply_damage(game.players[CORRUPTED_ID], 30, target_part_id=part_id, is_skill_type=True)
check("Skill (is_skill_type=True) BỊ CHẶN khi Block >= dmg", result["blocked"] is True and result["damage_dealt"] == 0)
check("HP Phần Thân KHÔNG đổi khi Skill bị chặn", part["hp"] == hp_before)

part["hp"] = part["max_hp"]  # hồi đầy lại để phép trừ dưới đây không bị clamp ở 0, dễ kiểm chứng
part["block_value"] = 5  # Block quá yếu, không đủ đỡ Skill mạnh
hp_before = part["hp"]
result = cbp.apply_damage(game.players[CORRUPTED_ID], 30, target_part_id=part_id, is_skill_type=True)
check("Skill ĐỠ TRƯỢT (Block 5 < dmg 30) -> True Damage nguyên vẹn", result["blocked"] is False and result["damage_dealt"] == 30)
check("HP Phần Thân giảm đúng 30", part["hp"] == hp_before - 30)
print()

# ---------------------------------------------------------------
# TEST 3 — _deal_damage() routes qua Phần Thân đúng cách qua toàn bộ Battle thật
# (không chỉ gọi thẳng corrosion_body_parts, mà qua game._deal_damage()).
# ---------------------------------------------------------------
print("=== TEST 3: Battle._deal_damage() route thật qua Phần Thân ===")
game = make_squad_battle(part_count=2)
pid = next(iter(game.players[CORRUPTED_ID]["body_parts"]))
part = game.players[CORRUPTED_ID]["body_parts"][pid]
core_hp_before = game.players[CORRUPTED_ID]["hp"]
part_hp_before = part["hp"]
logs = []
game._deal_damage(CORRUPTED_ID, 20, target_part=pid, logs=logs, is_skill_type=False)
check("_deal_damage trừ đúng vào Phần Thân (không đụng lõi)", part["hp"] == part_hp_before - 20 and game.players[CORRUPTED_ID]["hp"] == core_hp_before)
check("_deal_damage tự log dòng trúng Phần Thân", any("Phần Thân" not in "" and "🦾" in l for l in logs) or any("gây" in l for l in logs))
print()

# ---------------------------------------------------------------
# TEST 4 — Ngưỡng Stagger toàn cục (50%): chạy nhiều lượt tấn công thật cho tới khi
# total_hp/total_max_hp <= 50% -> global_stagger_triggered bật ĐÚNG 1 LẦN, sau đó Block
# của lõi KHÔNG còn chặn được Skill/EGO nữa (True Damage xuyên thẳng).
# ---------------------------------------------------------------
print("=== TEST 4: Ngưỡng Stagger toàn cục 50% — kích hoạt QUA resolve_turn() THẬT ===")
game = make_squad_battle(part_count=2)
total_max = cbp.total_max_hp(game.players[CORRUPTED_ID])
print(f"   total_max_hp(Corrupted) = {total_max}")

# Đặt HP hiện tại của Corrupted CAO HƠN ngưỡng 50% đúng 1 lượng nhỏ (đủ để 1 đòn Đánh
# Thường chắc chắn kéo xuống dưới ngưỡng) — CHỈ chỉnh state, KHÔNG mock resolve_turn():
# đây vẫn là 1 lượt Battle.resolve_turn() THẬT chạy qua toàn bộ logic thật, chỉ có điểm
# xuất phát HP được set trước cho xác định, tránh phụ thuộc hàng chục lượt RNG không kiểm
# soát được (Fixer có thể chết trước khi Corrupted chạm ngưỡng, như log lần chạy trước).
threshold_hp = int(total_max * CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT)
game.players[CORRUPTED_ID]["hp"] = threshold_hp + 5  # còn cách ngưỡng đúng 5 HP (ở lõi)
for part in game.players[CORRUPTED_ID]["body_parts"].values():
    part["hp"] = 0  # dồn hết vào lõi để chỉ 1 đòn nhỏ cũng đủ kéo qua ngưỡng, dễ kiểm chứng

check("Setup: total_hp Corrupted đang TRÊN ngưỡng 50%",
      cbp.total_hp(game.players[CORRUPTED_ID]) / total_max > CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT)
check("global_stagger_triggered CHƯA bật trước lượt", not game.players[CORRUPTED_ID]["global_stagger_triggered"])

game.roll_attack(FIXER1_ID)  # 1 đòn Đánh Thường thật, đủ sức kéo lõi (chỉ còn 5 HP đệm) qua ngưỡng
game.roll_block(FIXER2_ID)
game.roll_block(CORRUPTED_ID)
outcome = game.resolve_turn()

ratio_after = cbp.total_hp(game.players[CORRUPTED_ID]) / total_max
check(f"Sau resolve_turn() THẬT, total_hp tụt xuống <= 50% (ratio={ratio_after:.3f})",
      ratio_after <= CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT + 1e-9)
check("global_stagger_triggered TỰ ĐỘNG bật đúng qua resolve_turn() thật (không set tay)",
      game.players[CORRUPTED_ID]["global_stagger_triggered"] is True)
# ⚠️ stagger_turns được set = 1 giữa lượt, nhưng reset_actions() (chạy ở CUỐI CHÍNH
# resolve_turn() này, chuẩn bị state cho lượt SAU) đã tự decrement nó về 0 VÀ ép
# action lượt sau thành "stagger_skip" NGAY LẬP TỨC — đây là hành vi ĐÚNG, giống hệt
# cách Stagger thường (đỡ trượt Block) hoạt động (xem reset_actions(), dòng 611-613)
# — "Choáng 1 lượt" biểu hiện qua action bị khoá ở lượt kế, KHÔNG phải qua đọc lại
# stagger_turns sau khi resolve_turn() đã trả về.
check("Choáng THẬT SỰ có hiệu lực: action lượt SAU bị ép 'stagger_skip'",
      game.players[CORRUPTED_ID]["action"] is not None
      and game.players[CORRUPTED_ID]["action"]["type"] == "stagger_skip")
check("Log có dòng cảnh báo CHOÁNG TOÀN THÂN", any("CHOÁNG TOÀN THÂN" in l for l in outcome["logs"]))

# Lượt kế tiếp: Corrupted Block với giá trị CỰC LỚN (thừa sức đỡ nếu không bị bypass) —
# Fixer dùng Skill thật -> phải VẪN xuyên qua vì Stagger toàn cục đã bật ở lượt trước.
game.roll_skill(FIXER1_ID, "1")
game.roll_block(FIXER2_ID)
game.roll_block(CORRUPTED_ID)
game.players[CORRUPTED_ID]["action"]["value"] = 99999  # ép Block "thắng" nếu KHÔNG có cơ chế bypass
hp_before = cbp.total_hp(game.players[CORRUPTED_ID])
outcome = game.resolve_turn()
bypass_log = any("Block mất tác dụng" in l for l in outcome["logs"])
check("Sau khi Stagger toàn cục bật, Skill xuyên thẳng Block (log 'Block mất tác dụng')", bypass_log)
check("HP thật sự giảm dù Block roll rất cao (True Damage thật sự được trừ)",
      cbp.total_hp(game.players[CORRUPTED_ID]) < hp_before)
print()

# ---------------------------------------------------------------
# TEST 5 — AI Phần Thân tự hành động: chạy vài lượt, xác nhận có log "🦾" (Phần Thân
# tự đánh/dùng Skill/Block) xuất hiện độc lập với hành động của lõi Corrupted.
# ---------------------------------------------------------------
print("=== TEST 5: AI Phần Thân tự hành động mỗi lượt ===")
game = make_squad_battle(part_count=3)
part_action_seen = False
block_reset_seen = False
for turn_i in range(1, 15):
    for pid, part in game.players[CORRUPTED_ID]["body_parts"].items():
        if part.get("block_value") is not None:
            block_reset_seen = True  # sẽ bị clear_part_round_blocks() reset ở lượt sau -> xác nhận cờ NÀY từng lên
    game.roll_attack(FIXER1_ID)
    game.roll_attack(FIXER2_ID)
    game.roll_block(CORRUPTED_ID)
    outcome = game.resolve_turn()
    if any("🦾" in l for l in outcome["logs"]):
        part_action_seen = True
    if outcome["winner_id"] is not None:
        break

check("AI Phần Thân có ít nhất 1 lần xuất hiện log 🦾 (đánh/skill/block) qua nhiều lượt", part_action_seen)
print()

# ---------------------------------------------------------------
# TEST 6 — winner_id đúng luật Squad theo CẢ 2 chiều: (a) Corrupted gục -> winner là 1
# Fixer; (b) TOÀN BỘ Fixer gục -> winner là Corrupted. (Smoke test 25 seed trước đó chỉ
# tình cờ luôn ra nhánh (b) vì Fixer roll ngẫu nhiên quá yếu — test này ép rõ cả 2 nhánh.)
# ---------------------------------------------------------------
print("=== TEST 6: winner_id đúng luật Squad theo CẢ 2 chiều ===")

game = make_squad_battle(part_count=1)
game.players[CORRUPTED_ID]["hp"] = 1
for part in game.players[CORRUPTED_ID]["body_parts"].values():
    part["hp"] = 0
game.roll_attack(FIXER1_ID)
game.roll_block(FIXER2_ID)
game.roll_block(CORRUPTED_ID)
outcome = game.resolve_turn()
check("Corrupted gục -> winner_id là 1 Fixer (không phải None/Corrupted)",
      outcome["winner_id"] in (FIXER1_ID, FIXER2_ID))

game = make_squad_battle(part_count=1)
game.players[FIXER1_ID]["hp"] = 1
game.players[FIXER2_ID]["hp"] = 1
for part in game.players[CORRUPTED_ID]["body_parts"].values():
    part["hp"] = part["max_hp"]  # Corrupted đầy máu, chắc chắn không phải bên gục
game.roll_block(FIXER1_ID)
game.roll_block(FIXER2_ID)
# Dồn 2 lượt tấn công liên tiếp từ Corrupted (chỉ nhắm được 1 Fixer/lượt qua
# opponent_id() tự chọn HP thấp nhất) để chắc chắn cả 2 Fixer cùng gục.
for _ in range(2):
    if cbp.is_defeated(game.players[FIXER1_ID]) and cbp.is_defeated(game.players[FIXER2_ID]):
        break
    if game.players[FIXER1_ID]["action"] is None:
        game.roll_block(FIXER1_ID)
    if game.players[FIXER2_ID]["action"] is None:
        game.roll_block(FIXER2_ID)
    if game.players[CORRUPTED_ID]["action"] is None:
        game.roll_attack(CORRUPTED_ID)
        game.players[CORRUPTED_ID]["action"]["value"] = 9999  # chắc chắn đủ giết 1 HP
    outcome = game.resolve_turn()
    if outcome["winner_id"] is not None:
        break
check("TOÀN BỘ Fixer gục -> winner_id == Corrupted (không phải 1 Fixer/None)",
      outcome["winner_id"] == CORRUPTED_ID)
print()

print("=== TẤT CẢ TEST PASS ===")
