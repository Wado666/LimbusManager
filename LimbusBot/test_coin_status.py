"""test_coin_status.py

Bộ test cho core/coin_types.py + core/status_effects.py — cả 2 module đều "pure
Python" (không import discord), nên test được HOÀN TOÀN ĐỘC LẬP với bot Discord thật:
không cần token, không cần server, không cần chạy main.py. Chỉ cần copy 2 file .py đó
+ file test này vào chung 1 project rồi chạy `pytest -v`.

Cách chạy:
    pip install pytest --break-system-packages   # nếu chưa có
    pytest test_coin_status.py -v

Mỗi hàm test_* độc lập, không phụ thuộc thứ tự chạy. RNG (random.random/randint) được
seed cố định ở đầu mỗi test cần tính ngẫu nhiên, để kết quả LẶP LẠI ĐƯỢC giữa các lần
chạy — không có test nào "lúc pass lúc fail" (flaky) vì may rủi.
"""
import random

import pytest

from core.coin_types import (
    normalize_coin_type, is_unbreakable, is_counter_coin, is_follow_up_coin,
    is_lucky_coin, is_aoe_coin, is_unclashable, roll_lucky_damage,
    resolve_clash_loss_damage, counter_cancels_action, coin_badge,
    COIN_NORMAL, COIN_UNBREAKABLE, COIN_COUNTER, COIN_FOLLOW_UP, COIN_LUCKY, COIN_AOE,
    UNBREAKABLE_CLASH_LOSS_FIXED_POWER,
)
from core import status_effects as se


# =================================================================
# COIN TYPES
# =================================================================

def test_normalize_coin_type_valid_and_invalid():
    assert normalize_coin_type("lucky") == COIN_LUCKY
    assert normalize_coin_type(None) == COIN_NORMAL          # thiếu -> Normal
    assert normalize_coin_type("gõ_sai_typo") == COIN_NORMAL  # giá trị lạ -> Normal, KHÔNG raise


def test_is_x_helpers_only_true_for_their_own_type():
    assert is_unbreakable(COIN_UNBREAKABLE) and not is_unbreakable(COIN_NORMAL)
    assert is_counter_coin(COIN_COUNTER) and not is_counter_coin(COIN_LUCKY)
    assert is_follow_up_coin(COIN_FOLLOW_UP) and not is_follow_up_coin(COIN_AOE)
    assert is_lucky_coin(COIN_LUCKY) and not is_lucky_coin(COIN_UNBREAKABLE)
    assert is_aoe_coin(COIN_AOE) and not is_aoe_coin(COIN_COUNTER)


def test_aoe_is_the_only_unclashable_type():
    for ct in (COIN_NORMAL, COIN_UNBREAKABLE, COIN_COUNTER, COIN_FOLLOW_UP, COIN_LUCKY):
        assert not is_unclashable(ct), f"{ct} không nên unclashable"
    assert is_unclashable(COIN_AOE)


def test_lucky_triggers_below_threshold_roll():
    # rng.random() < 0.05 (LUCKY_TRIGGER_CHANCE) -> nhân 5. Dùng random.Random
    # riêng (seedable) thay vì module random dùng chung, KHÔNG ảnh hưởng RNG toàn cục.
    rng_hit = random.Random()
    rng_hit.random = lambda: 0.04            # ép trúng Lucky
    value, triggered = roll_lucky_damage(100, COIN_LUCKY, rng=rng_hit)
    assert triggered is True
    assert value == 500

    rng_miss = random.Random()
    rng_miss.random = lambda: 0.5            # ép KHÔNG trúng
    value, triggered = roll_lucky_damage(100, COIN_LUCKY, rng=rng_miss)
    assert triggered is False
    assert value == 100


def test_lucky_damage_ignored_for_non_lucky_coin():
    rng = random.Random()
    rng.random = lambda: 0.0  # dù rng chắc chắn "trúng", coin không phải Lucky thì bỏ qua
    value, triggered = roll_lucky_damage(100, COIN_NORMAL, rng=rng)
    assert (value, triggered) == (100, False)


def test_unbreakable_clash_loss_uses_fixed_power_per_dice():
    """⚠️ Test ĐÚNG cơ chế thật của Limbus Company: thua Clash, Unbreakable Coin bị ép
    Power về 1 cho MỖI Dice — KHÔNG phải % của sát thương đã roll (bug bản cũ)."""
    assert resolve_clash_loss_damage(dice=3, loser_coin_type=COIN_UNBREAKABLE) == 3 * UNBREAKABLE_CLASH_LOSS_FIXED_POWER
    assert resolve_clash_loss_damage(dice=1, loser_coin_type=COIN_UNBREAKABLE) == 1
    assert resolve_clash_loss_damage(dice=0, loser_coin_type=COIN_UNBREAKABLE) == 0  # không âm


@pytest.mark.parametrize("coin_type", [COIN_NORMAL, COIN_COUNTER, COIN_FOLLOW_UP, COIN_LUCKY, COIN_AOE])
def test_non_unbreakable_clash_loss_is_always_zero(coin_type):
    assert resolve_clash_loss_damage(dice=5, loser_coin_type=coin_type) == 0


def test_counter_cancels_everything_except_unbreakable():
    assert counter_cancels_action(COIN_NORMAL) is True
    assert counter_cancels_action(COIN_LUCKY) is True
    assert counter_cancels_action(COIN_UNBREAKABLE) is False  # xuyên qua Counter


def test_coin_badge_has_emoji_and_name():
    badge = coin_badge(COIN_LUCKY)
    assert "🍀" in badge and "Lucky" in badge


# =================================================================
# STATUS EFFECTS
# =================================================================

def make_entity(hp=100, max_hp=100, name="Test"):
    return {"hp": hp, "max_hp": max_hp, "name": name, "status": se.ensure_status({})}


def test_ensure_status_fills_missing_keys_without_overwriting_existing():
    container = {"status": {"burn": 5, "bleed": 2, "tremor": 1}}  # dict cũ trước khi có module
    status = se.ensure_status(container)
    assert status["burn"] == 5 and status["bleed"] == 2 and status["tremor"] == 1  # giữ nguyên
    assert "poison" in status and status["poison"] == 0  # key mới được bổ sung


def test_freeze_stuns_for_exactly_its_duration_and_does_not_stack_longer():
    status = se.ensure_status({})
    se.apply_freeze(status, turns=1)
    assert se.is_stunned_by_freeze(status)
    se.apply_freeze(status, turns=1)  # dính lại lúc đang Freeze -> KHÔNG cộng dồn
    assert status["freeze_turns"] == 1
    just_ended = se.tick_freeze(status)
    assert just_ended is True
    assert not se.is_stunned_by_freeze(status)


def test_fragile_adds_flat_10_percent_damage_taken():
    status = se.ensure_status({})
    assert se.fragile_multiplier(status) == 1.0
    se.apply_fragile(status)
    assert se.fragile_multiplier(status) == 1.10
    assert round(100 * se.fragile_multiplier(status)) == 110


def test_power_caps_at_10_and_resets_after_one_consume():
    status = se.ensure_status({})
    for _ in range(15):
        se.gain_power(status)
    assert status["power"] == 10  # chặn trần POWER_MAX_STACKS
    dmg = se.consume_power_bonus(status, base_dmg=100)
    assert dmg == 200  # 100 + 100*10%*10 stacks
    assert status["power"] == 0
    assert se.consume_power_bonus(status, base_dmg=100) == 100  # hết stack -> không cộng nữa


def test_heal_scales_with_stacks_and_never_overheals_or_revives():
    status = se.ensure_status({})
    se.gain_heal_stack(status, amount=3)
    entity = {"hp": 50, "max_hp": 100}
    healed = se.trigger_heal(status, entity)
    assert healed == 30  # 100 * 10% * 3 stacks
    assert entity["hp"] == 80
    assert status["heal_stack"] == 0  # tiêu hết stack sau khi trigger

    # Overheal bị chặn ở max_hp
    se.gain_heal_stack(status, amount=5)
    se.trigger_heal(status, entity)
    assert entity["hp"] == 100

    # Không hồi máu người đã gục ngã (hp <= 0)
    dead = {"hp": 0, "max_hp": 100}
    se.gain_heal_stack(status, amount=5)
    assert se.trigger_heal(status, dead) == 0


def test_follow_up_flag_lifecycle():
    status = se.ensure_status({})
    assert not se.has_follow_up(status)
    se.grant_follow_up(status)
    assert se.has_follow_up(status)
    se.consume_follow_up(status)
    assert not se.has_follow_up(status)  # chỉ dùng được đúng 1 lần


def test_shin_forces_max_roll_then_expires():
    status = se.ensure_status({})
    se.apply_shin(status, turns=1)
    # Dù roll lặp lại nhiều lần, luôn ra đúng dmg_max trong lúc Shin còn hiệu lực.
    assert all(se.roll_with_shin(status, 1, 10) == 10 for _ in range(20))
    se.tick_shin(status)
    assert not se.is_shin_active(status)


def test_mang_consumes_one_stack_and_doubles_damage():
    status = se.ensure_status({})
    se.gain_mang(status, amount=2)
    dmg, crit = se.consume_mang_crit(status, dmg=50)
    assert (dmg, crit) == (100, True)
    assert status["mang"] == 1  # chỉ trừ đúng 1 stack, không phải hết sạch
    se.consume_mang_crit(status, dmg=50)
    dmg, crit = se.consume_mang_crit(status, dmg=50)  # hết stack
    assert (dmg, crit) == (50, False)


def test_tick_all_dots_applies_burn_then_bleed_and_stops_if_entity_dies():
    entity = make_entity(hp=3, max_hp=100)
    se.gain_burn(entity["status"], 2)
    se.gain_bleed(entity["status"], 50)  # đủ giết chết sau Burn
    logs = []
    se.tick_all_dots(entity, logs)
    assert entity["hp"] == 0             # Burn 2 trước (hp 3->1), Bleed 50 sau (hp 1->0, clamp 0)
    assert any("Thiêu Đốt" in l for l in logs)
    assert any("Chảy Máu" in l for l in logs)


def test_tremor_and_sink_only_burst_at_threshold_and_reset_after():
    entity = make_entity(hp=1000, max_hp=1000)
    se.gain_tremor(entity["status"], 2)  # chưa đủ ngưỡng (3)
    logs = []
    se.tick_all_dots(entity, logs)
    assert entity["hp"] == 1000  # chưa nổ
    assert entity["status"]["tremor"] == 2  # vẫn giữ nguyên stack, chờ đủ ngưỡng

    se.gain_tremor(entity["status"], 1)  # đủ 3 -> nổ
    logs = []
    se.tick_all_dots(entity, logs)
    assert entity["hp"] == 1000 - 3 * se.TREMOR_BURST_DMG_PER_STACK
    assert entity["status"]["tremor"] == 0  # reset về 0 sau khi nổ


def test_rupture_scales_with_percent_max_hp_and_caps_effective_stacks():
    entity = make_entity(hp=10_000, max_hp=10_000)
    se.gain_rupture(entity["status"], 999)  # cố tình vượt trần RUPTURE_MAX_STACKS
    assert entity["status"]["rupture"] == se.RUPTURE_MAX_STACKS
    logs = []
    se.tick_all_dots(entity, logs)
    expected_dmg = int(10_000 * se.RUPTURE_PERCENT_PER_STACK * se.RUPTURE_CAP_STACKS)  # chỉ tính tối đa 10 stack hiệu dụng
    assert entity["hp"] == 10_000 - expected_dmg


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
