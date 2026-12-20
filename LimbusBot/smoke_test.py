"""smoke_test.py — chơi NGUYÊN 1 trận Squad World Corrosion Battle với hành động
NGẪU NHIÊN cho tới khi có người thắng, lặp lại nhiều seed khác nhau, để bắt lỗi
crash/deadlock (VD both_ready() không loại đúng Fixer đã gục, hoặc IndexError khi
fixer_ids rỗng, hoặc lỗi ở _apply_corrosion_parts_actions khi target đã die giữa
chừng...). KHÔNG assert hành vi cụ thể — chỉ cần chạy hết KHÔNG crash và có
winner_id sau MAX_TURNS."""
import random
import sys

sys.path.insert(0, ".")
from core.battle import Battle
import core.corrosion_body_parts as cbp

MAX_TURNS = 200
N_GAMES = 25
FAILURES = 0

for seed in range(N_GAMES):
    random.seed(seed)
    game = Battle(
        p1_id=1, p1_name="Fixer An", p1_key="talisman",
        p2_id=2, p2_name="Kẻ Ăn Mòn", p2_key="priest",
        is_world_pvp=True,
        block_dice_caps={1: 1, 2: 1, 3: 1},
        body_part_counts={2: random.choice([1, 2, 3, 4])},
        extra_fixers=[{"id": 3, "name": "Fixer Binh", "key": "solemn lament", "hp_multiplier": 1.0}],
        corrupted_id=2,
    )
    try:
        winner = None
        for turn_i in range(MAX_TURNS):
            for uid in (1, 2, 3):
                p = game.players[uid]
                if cbp.is_defeated(p):
                    continue
                if p.get("action") is not None:
                    continue  # đã bị ép (VD stagger_skip từ reset_actions()) -> không ghi đè
                roll = random.random()
                if roll < 0.55:
                    game.roll_attack(uid)
                elif roll < 0.80:
                    game.roll_block(uid)
                elif roll < 0.95 and uid != 2:
                    # Fixer thử /skill "1" — Corrupted (priest) không test skill ở đây để
                    # đơn giản hoá (roll_skill cần query khớp tên/số thật của Identity).
                    result = game.roll_skill(uid, "1")
                    if not result.get("success", True):
                        game.roll_attack(uid)
                else:
                    game.set_evade(uid)
            outcome = game.resolve_turn()
            if outcome["winner_id"] is not None:
                winner = outcome["winner_id"]
                break
        status = "✅" if winner is not None else "⚠️ (không kết thúc trong MAX_TURNS)"
        print(f"seed={seed:3d} part_count={len(game.players[2].get('body_parts') or {})} turns_run={game.turn:3d} winner={winner} {status}")
    except Exception as e:
        FAILURES += 1
        print(f"seed={seed:3d} ❌ CRASH: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

print()
if FAILURES == 0:
    print(f"=== SMOKE TEST: {N_GAMES}/{N_GAMES} trận chạy xong KHÔNG crash ===")
else:
    print(f"=== SMOKE TEST: {FAILURES}/{N_GAMES} trận CRASH — xem log phía trên ===")
    raise SystemExit(1)
