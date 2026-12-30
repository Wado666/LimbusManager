"""Game engine cho trận đấu 1vs1. KHÔNG import discord — chỉ xử lý state + logic thuần."""
import random
import time

from core import action_slots

from data.identities import IDENTITY_DB
import data.assets as assets
from core.models import (
    get_max_hp, get_atk_range, get_def_range, get_speed_percent,
    identity_atk_level, identity_def_level,
    get_ego_skill, is_state_ego, get_manifest_skill, get_manifest_skill_effect,
    get_corrosion_sprites, get_corrosion_skill, get_corrosion_skills, has_corrosion_status, resolve_ardor_blossom_star,
    should_apply_flat_burn, apply_flat_burn,
    get_corrosion_skill_image, get_corrosion_skill_image_for, get_skill_image, get_corrosion_max_hp,
    has_hardblood, gain_hardblood, decay_hardblood, get_hardblood_variant, get_hardblood_stage,
    has_poise, gain_poise, roll_poise_crit, consume_poise_for_ego, decay_poise_turn_end,
    has_bloodied_hand, get_bloodied_hand_stage, get_bloodied_hand_dmg_bonus,
    get_bloodied_hand_skill_image, bloodied_hand_inflicts_rupture_bleed, apply_bloodied_hand_rupture_bleed,
    get_evade_chance, get_mask_max_hp, get_masked_skill_image, get_masked_extra_skills,
    get_angelica_tank_lockdown_hp_percent, apply_angelica_unmask, apply_angelica_remask,
    # 🕸️ RYŌSHŪ (Blade of the House of Spiders) — mirror ĐÚNG 7/8 điểm wiring đã làm ở
    # core/dungeon_battle.py (xem khối comment "🕸️ RYŌSHŪ —" ở đó để đối chiếu từng chỗ):
    #   1. entanglement_dmg_bonus()   -> nhân vào dmg Skill "Rend Space".
    #   2. get_bladetrail_dmg_multiplier()/inflict_bladetrail() -> debuff qua Skill
    #      "Tripleslash", nhân vào dmg Slash bất kỳ ai gây lên mục tiêu (wire ở
    #      _apply_resist_to_damage(), điểm chèn DUY NHẤT dùng chung mọi nhánh dmg 1vs1).
    #   3. apply_phantom_trace()/consume_phantom_trace() -> gắn qua Skill "Inevitable
    #      Termination", tiêu thụ ở Đánh Thường (roll_attack) kế tiếp.
    #   4. get_afterimage_reverberation_multiplier() -> nhân vào dmg ngay khi
    #      roll_poise_crit() trả về True (roll_attack/roll_focus_strike/roll_skill).
    #   5. apply_corrosion_poise_overflow() -> gọi ở nhánh Skill Ăn Mòn ("Great
    #      Trichiliocosm (Ăn Mòn)") của "ryoshu blade".
    #   6. raise_entanglement_cap() -> gọi khi trúng "Rend Space - String Connection"
    #      (Skill cuối) — TRƯỚC BẢN NÀY hàm này tồn tại nhưng KHÔNG BAO GIỜ được gọi ở
    #      đâu cả (đã kiểm tra lại toàn bộ battle.py/dungeon_battle.py cũ), nay đã wire.
    #   7. gain_entangled_life()/consume_entangled_life_multiplier() -> gọi trong
    #      roll_ego() (Thức Tỉnh) VÀ nhánh Skill Ăn Mòn (cùng chỗ #5) — Entangled Life là
    #      cơ chế thuộc CHÍNH món EGO "Great Trichiliocosm", không riêng gì Thức Tỉnh.
    #      TRƯỚC BẢN NÀY 2 hàm này còn CHƯA TỒN TẠI trong core/models.py (dù
    #      ryoshu_hos_full_patch_v6.py từng đánh dấu ✅ "làm được").
    # Shin (心) — apply_shin() giờ gọi TRỰC TIẾP ngay trong roll_skill() (khối "🕸️
    # RYŌSHŪ") lúc DÙNG "Rend Space - String Connection", KHÔNG còn wire qua
    # data/status_kit.py (RYOSHU_BLADE_KIT) nữa — bản cũ chỉ kích hoạt khi Skill TRÚNG
    # ĐÍCH (sai điều kiện "dùng là có" của game gốc, xem status_kit.py để biết chi
    # tiết lịch sử). +10% dmg Crit khi Shin active nằm ở core/models.py::roll_poise_crit();
    # -20% dmg nhận (giản lược, mọi nguồn) nằm ở
    # core/status_effects.py::incoming_damage_multiplier().
    # KHÔNG wire "String Severance"/gain_entanglement theo đồng đội chết (khác với
    # core/dungeon_battle.py) — PvP 1vs1 KHÔNG có khái niệm "đồng đội", chỉ đúng 1 đối
    # thủ duy nhất, nên buff đó không có "đồng đội" nào để mất mà kích hoạt. Entanglement
    # STACK của Ryōshū trong PvP vì vậy LUÔN ở mức 0 (entanglement_dmg_bonus() trả 1.0,
    # không đổi gì) — đúng bản chất cơ chế gốc chỉ có ý nghĩa khi đấu theo đội/Trait đồng
    # minh. TRẦN (entanglement_cap) vẫn nới được qua điểm #6 dù stack không bao giờ tăng
    # được tới đó trong PvP — vô hại, chỉ là số không có ý nghĩa thực tế ở chế độ này.
    entanglement_dmg_bonus, raise_entanglement_cap,
    inflict_bladetrail, get_bladetrail_dmg_multiplier,
    gain_dsb, reset_dsb_turn_gain,  # 🗡️ DSB (Dihui Star's Blade) — TRÊN player, KHÁC Bladetrail.
    apply_phantom_trace, consume_phantom_trace, PHANTOM_TRACE_DMG_BONUS,
    get_afterimage_reverberation_multiplier,
    apply_corrosion_poise_overflow,
    gain_entangled_life, consume_entangled_life_multiplier,
    RYOSHU_DIHUI_TRIGGER_THRESHOLD,
)
# 🕊️ Araya (Bù Nhìn) — id ảo tự động đi kèm Ryōshū, xem docstring đầu core/araya.py.
from core.araya import spawn_araya, gain_dsb_with_araya, maybe_shatter_araya
# 🩸🔥 Mortenax Blade — toàn bộ cơ chế Huyết Hỏa/Karma/Nhục Thân Bất Hoại/Blazing
# Flames/Infinite Fury nằm ở core/mortenax.py (pure Python, xem docstring đầu file đó).
from core import mortenax
from core.mortenax import MORTENAX_KEY
from core import rodion  # 🕷️ Rodion (HoS Thumb Nursefather) — xem core/rodion.py
from core.models import get_poise_config as _rod_poise_cfg, POISE_MAX as _ROD_POISE_MAX
from config import CREATOR_ID
# ☣️🧊 Status Effects engine (core/status_effects.py) + bảng gán theo Identity
# (data/status_kit.py) — xem docstring 2 file đó để biết đầy đủ 13 hiệu ứng. Wiring vào
# battle.py CHỦ Ý giữ nguyên mọi cơ chế cũ (Hardblood/Bloodied Hand/Manifest/Ăn Mòn...),
# chỉ CHÈN THÊM ở các điểm nối rõ ràng (xem từng chỗ gọi bên dưới), không đổi hành vi cũ.
from core.status_effects import promote_next_turn, damage_dealt_multiplier  # ⏭️ Power Up/Down, Damage Up "lượt sau" (mục 17)
from core.status_effects import (
    ensure_status, tick_all_dots, incoming_damage_multiplier, roll_with_shin, is_shin_active,
    is_stunned_by_freeze, tick_freeze, tick_fragile, tick_shin,
    apply_freeze, apply_fragile, apply_shin, gain_power, consume_power_bonus,
    gain_heal_stack, trigger_heal, grant_follow_up, has_follow_up, consume_follow_up,
    gain_bleed, gain_burn, gain_poison, gain_rupture, gain_tremor, gain_sink, gain_mang,
    consume_mang_crit, SHIN_HASTE_EXTRA_TURN_PERCENT, queue_next_turn,
)
from data.status_kit import get_skill_effects, get_kit, get_follow_up_consumer
# 🪙 Coin Type (Normal/Unbreakable/Counter/Follow-Up/Lucky/AOE) — xem core/coin_types.py.
# Counter Coin wiring: bên phòng thủ dùng 1 Skill mang Counter Coin — nếu bên tấn công
# ĐANG dùng Skill/EGO (is_skill_type), đòn đó bị HUỶ hoàn toàn (trừ khi mang Unbreakable
# Coin — Unbreakable xuyên qua cả Counter), còn sát thương của chính Skill Counter đó vẫn
# tính bình thường ở lượt xử lý riêng của người dùng nó (không cần code thêm cho chiều
# đó). Counter CHỈ có ý nghĩa khi bị nhắm bởi Skill/EGO — Attack thường không kích hoạt
# hiệu ứng huỷ (đi thẳng vào nhánh full-damage như trước).
# ➡️ Follow-Up Coin wiring (MỚI): trước đây "follow_up" chỉ là 1 nhãn hiển thị ở /help,
# KHÔNG có ràng buộc gameplay nào — Skill vẫn dùng được bình thường dù has_follow_up()
# đang False. Từ bản này, roll_skill() GATE thẳng ngay đầu (giống hệt cách "panic"/
# "cooldown"/"not_enough_dice" đã gate) — is_follow_up_coin(coin_type) == True mà
# has_follow_up(status) == False -> chặn dùng Skill đó luôn (reason="needs_follow_up"),
# ĐÚNG với mô tả "Chỉ dùng được khi đang có hiệu ứng [Follow-Up]" ở core/coin_types.py.
# Sau khi qua được gate này, _apply_follow_up_bonus() phía dưới vẫn chạy như cũ để cộng
# bonus dmg + tiêu cờ Follow-Up — 2 cơ chế không đè lên nhau, chỉ khác chỗ: trước đây
# has_follow_up()==False chỉ mất bonus dmg, giờ mất bonus dmg VÀ không dùng được luôn.
# ⚔️🎲 CLASH ENGINE v2 (core/clash_engine.py + core/clash_bridge.py) — Clash theo VÒNG LẶP,
# xu NGỬA/SẤP theo Sanity, sát thương TỪNG XU. Xem docstring 2 module đó.
import core.clash_bridge as clash_bridge
from core.clash_engine import level_damage_modifier as _level_dmg_mod   # (Off - Def) / (|chênh| + 25), wiki Damage Formula
from core.clash_engine import flip_coins, attack_coins as _engine_attack_coins
from core.damage_types import roll_coin_weapon as _roll_coin_weapon, weapon_match_bonus as _weapon_match_bonus, get_resist_multiplier_for_type as _resist_for_type
from data.defense_skills import get_guard_skill, get_evade_skill, is_counter  # Guard/Evade/Counter thật theo thẻ
from core.skill_effects_text import describe_effects as _describe_effects  # 📜 mô tả hiệu ứng cho /nham
from core import slot_phase as _slot_phase  # ⚡ Speed: chênh tốc quá cao -> Clash thành một chiều
from core.skill_effects import fire as _fire_skill_effects  # 📜 hiệu ứng skill kiểu thẻ Limbus
from data import rien_kit  # 🕷️ kit Rien theo wiki
import core.rien_state as rien_state
from data.skill_effects import get_skill_effects as get_card_skill_effects, get_weapon_roulette  # tên riêng: tránh đè get_skill_effects của data.status_kit
from core.coin_types import (
    roll_lucky_damage_multi, resolve_clash_loss_damage_multi, is_unclashable_multi,
    coin_types_badge, any_is_counter, counter_cancels_action_multi, any_is_follow_up,
    roll_coin_hits,
)
# ⚔️ Damage Type (Slash/Pierce/Blunt — xem core/damage_types.py) — damage_badge_for_action()
# chèn emoji đúng loại sát thương vào log kết quả đòn đánh; get_resist_multiplier_for_action()
# (MỚI) tra ĐÚNG hệ số Kháng theo damage_type thật của action đó (thay cho
# get_resist_multiplier() cũ vốn lấy trung bình cộng cả 3 dòng Slash/Pierce/Blunt bất
# kể đòn đó là loại gì) — xem _apply_resist_to_damage() bên dưới.
from core.damage_types import (
    damage_badge_for_action, get_resist_multiplier_for_action,
    get_damage_type_for_action, DAMAGE_SLASH,  # 🕸️ RYŌSHŪ — Bladetrail cần biết ĐÚNG
    # damage_type thật (chỉ nhân hệ số cho đòn Slash) — xem _apply_resist_to_damage().
)
# 🦾 Phần Thân cho THỰC THỂ ĂN MÒN (World Corrosion Battle) — xem
# core/corrosion_body_parts.py để biết đầy đủ quy tắc. Pure Python, không gây import
# vòng (giống cách core/boss_parts.py được core/dungeon_battle.py import).
import core.corrosion_body_parts as corrosion_body_parts
# 🎲 BƯỚC 4 — mirror ĐÚNG wiring đã làm ở core/dungeon_battle.py (Bước 3): thắng/thua
# Clash giờ giải THẬT theo round-by-round Coin (resolve_clash()) thay vì so v1 > v2 một
# lần như cũ, và Stagger Threshold 75/50/25% Max HP (check_stagger_thresholds()) được
# gắn thêm ngay sau điểm trừ HP trong khối Clash — xem chi tiết tại khối "BƯỚC 4" trong
# resolve_turn() bên dưới. ⚠️ File này KHÔNG có hệ Sanity gắn vào combat (Sanity chỉ tồn
# tại làm field tĩnh phục vụ _evade_chance()/chi phí EGO — xem _sanity_disabled(),
# KHÔNG có helper _lose_sanity() nào như dungeon_battle.py) nên -15 Sanity của hiệu ứng
# Stagger được cộng THẲNG vào player["sanity"] (mirror ĐÚNG cách 2 chỗ set_ego_awaken()/
# roll_ego() trong file này tự làm, dòng "player['sanity'] = max(-45, ...)"), không gọi
# qua 1 helper method không tồn tại.
from core.coinflip import (
    resolve_clash, check_stagger_thresholds, clash_winner_power, clash_rounds_text,
    sin_resonance_bonus_for_action, offense_level_power_bonus,
    # 🎯 /nham (cogs/combat.py) mở rộng sang PvP/World Corrosion Battle — dùng lại
    # ĐÚNG 3 hàm mà core/dungeon_battle.py::preview_player_power() đã dùng cho
    # Dungeon, xem preview_player_power() bên dưới (mirror công thức, chỉ khác
    # nguồn "dice" — PvP không có kho player["dice"] như Dungeon).
    sanity_level_multiplier, sin_streak_after_use, sin_resonance_power_bonus,
    # 🏷️ Nhãn mức độ chênh lệch Clash (Cân Bằng/Bất Lợi/Áp Đảo...) — gắn thẳng vào
    # dòng log "ĐỠ THÀNH CÔNG"/"ĐỠ TRƯỢT" của Block-vs-Skill Coin Clash bên dưới,
    # y hệt cách embed round-by-round (cogs/combat.py) đã hiện, KHÔNG chỉ hiện khi
    # thắng mà cả khi thua (gọi theo góc nhìn của ĐÚNG bên đang được mô tả — bên
    # thua có thể ra bất kỳ mốc nào, kể cả Rất Bất Lợi, xem docstring hàm đó).
    clash_status_line,
)

DICE_FINISHER_DAMAGE = 999
STAGGER_MULTIPLIER = 2
# 🛡️ Luật khi Block THUA Clash Coin (nhánh Block-vs-Skill):
#   "game"  -> theo game: trừ Final Power của Guard vào sát thương (tối thiểu 1), KHÔNG x2, KHÔNG choáng.
#   "house" -> luật nhà cũ: Stagger x2 + choáng 1 lượt.
BLOCK_BREAK_RULE = "game"
STAGGER_STUN_TURNS = 1
# 💥 Ngưỡng Stagger TOÀN CỤC cho THỰC THỂ ĂN MÒN có Phần Thân (World Corrosion Battle,
# xem core/corrosion_body_parts.py) — khi total_hp()/total_max_hp() (lõi + Phần Thân)
# tụt XUỐNG BẰNG hoặc DƯỚI ngưỡng này LẦN ĐẦU TIÊN trong trận, kích hoạt 1 SỰ KIỆN 1
# LẦN DUY NHẤT (player["global_stagger_triggered"], xem _new_player()):
#   1. Choáng CẢ lõi lẫn TOÀN BỘ Phần Thân trong STAGGER_STUN_TURNS lượt (tái dùng đúng
#      field/cơ chế "stagger_turns" có sẵn — KHÔNG có field Choáng riêng cho sự kiện
#      này, xem đoạn set stagger_turns cuối resolve_turn()).
#   2. TỪ ĐÓ VỀ SAU (vĩnh viễn trong trận, không tự tắt lại dù HP hồi lên) — Block của
#      lõi KHÔNG còn chặn được Skill/EGO nữa, mọi đòn Skill/EGO trúng lõi đều tính
#      THẲNG True Damage (bỏ qua hoàn toàn so kèo block_val >= dmg), xem nhánh
#      opp_action["type"] == "block" trong resolve_turn().
# Đây CHÍNH LÀ ngưỡng dùng chung cho self-preservation của AI Phần Thân
# (corrosion_body_parts.is_self_preservation_mode()) — 1 số duy nhất, không tách riêng.
CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT = 0.5
BUTLER_BLOCK_STREAK_NEEDED = 2
FOCUS_STRIKE_COOLDOWN = 2
EGO_AWAKEN_DURATION = 5
EGO_AWAKEN_HP_COST_PERCENT = 0.30
EGO_CORROSION_MULTIPLIER = 1.5
EGO_BURST_COOLDOWN = 2

# ---------------------------------------------------------------
# 🎲 DICE — nguyên liệu để dùng Skill (KHÔNG nhầm với self.dice_count/self.max_dice ở
# dưới — đó là cơ chế Xúc Sắc Tối Thượng RIÊNG chỉ dành cho CREATOR_ID, xem
# _apply_dice_finisher()). Mỗi người chơi có 1 kho Dice RIÊNG (player["skill_dice"]),
# TRẦN tối đa SKILL_DICE_MAX — dùng /skill sẽ TIÊU đúng skill.dice viên (số Dice của
# ĐÚNG Skill đó, y hệt số hiện trong /help "X Dice, min-max DMG, Y CD"), không đủ Dice
# thì không dùng được Skill đó (xem roll_skill()). Mỗi lần dùng /attack, /block, /evade,
# /focus (đòn Tụ Lực) HOẶC /clash (Đụng Độ — CHỦ Ý dùng chung roll_attack(), xem
# cogs/combat.py::clash(), nên tự động hồi Dice y hệt /attack, KHÔNG cần gọi riêng) đều
# HỒI random 1-2 viên (SKILL_DICE_GAIN_MIN/MAX, xem _gain_skill_dice()) — KHÔNG hồi khi
# dùng /skill hay /ego (2 hành động đang TIÊU Dice/Sanity, không phải nguồn hồi). Bắt
# đầu trận đã ĐẦY Dice (không cần đợi vài lượt mới dùng được Skill đầu tiên).
# ---------------------------------------------------------------
SKILL_DICE_MAX = 6
SKILL_DICE_GAIN_MIN = 1
SKILL_DICE_GAIN_MAX = 2

# Bảng xác suất GỘP CHUNG áp dụng CHO TỪNG ĐÒN attack/focus/clash khi người chơi ĐANG
# Ăn Mòn (player["corroded"] = True): 70% bình thường / 15% Lệch Mục Tiêu / 15% Proc
# EGO. PvP 1vs1 KHÔNG có đồng đội thật — "Lệch Mục Tiêu" nghĩa là tự đánh trúng CHÍNH
# MÌNH, còn "Proc EGO" random giữa CHÍNH MÌNH và đối thủ (chỉ có đúng 2 người trên
# sân). Thuần là xác suất may rủi mỗi đòn, KHÔNG có hồi chiêu riêng — khác hoàn toàn
# với cooldown 2 lượt của /ego thủ công (EGO_BURST_COOLDOWN).
CORROSION_ACTION_MISFIRE_CHANCE = 0.15
CORROSION_ACTION_EGO_PROC_CHANCE = 0.15

# ---------------------------------------------------------------
# ☣️ WORLD CORROSION BATTLE — trận đấu giữa 1 thực thể Ăn Mòn (Tín Đồ đã đầy thanh Ăn
# Mòn, xem core/corrosion_cult.py) và người khác (Ăn Mòn hoặc bình thường đều được),
# khởi tạo qua Battle(..., world_corrosion_mode=True). Dùng LẠI TOÀN BỘ engine PvP 1vs1
# gốc (equip, Skill, các pha nội tại Hardblood/Bloodied Hand/Manifest...), CHỈ đổi quy
# tắc dưới đây so với PvP thường:
#   1. BỎ hẳn cơ chế Lượt Tốc Độ (self.bonus_turn_queue KHÔNG BAO GIỜ được cộng thêm gì
#      — xem gate world_corrosion_mode trong _roll_speed_bonus_turns()) — CHỦ Ý CHỈ áp
#      dụng khi world_corrosion_mode=True (thật sự có Ăn Mòn tham chiến), KHÔNG áp dụng
#      cho World PvP thường (Fixer vs Fixer, xem is_world_pvp bên dưới).
#
# 🆚 WORLD PVP (is_world_pvp) — CỜ RIÊNG, TÁCH KHỎI world_corrosion_mode kể từ bản cập
# nhật này: mọi trận khởi tạo qua cogs/combat.py::_try_start_world_pvp() (tấn công trực
# tiếp @mention ai đó NGOÀI Dungeon, không qua `/fight`) đều LUÔN có is_world_pvp=True,
# BẤT KỂ có ai đang Ăn Mòn hay không — cho phép CẢ Fixer-vs-Fixer (không ai Ăn Mòn) LẪN
# Ăn Mòn-vs-Ăn Mòn (cả 2 đều Ăn Mòn, world_corrosion_mode CŨNG True vì OR của 2 True) đều
# dùng CHUNG 1 cơ chế Block dưới đây:
#   2. Block LUÔN roll CỐ ĐỊNH số dice DEF cộng dồn theo `block_dice_caps` (thay vì
#      roll_block() gốc chỉ 1 viên) — để tránh bị Stagger khi đối phương dùng Skill,
#      xem roll_block() bên dưới. Gate theo is_world_pvp (KHÔNG còn gate theo
#      world_corrosion_mode nữa) — is_world_pvp = is_world_pvp OR world_corrosion_mode
#      (xem __init__), nên mọi trận World Corrosion Battle CŨ vẫn giữ nguyên hành vi
#      không đổi gì, chỉ MỞ RỘNG thêm cho Fixer-vs-Fixer thường.
# ⚠️ Dice cap KHÔNG BAO GIỜ là 1 số CHUNG cho cả trận — mỗi bên có 1 mức RIÊNG, tính ĐỘC
# LẬP theo ĐÚNG Cấp/Grade của CHÍNH bên đó (KHÔNG phụ thuộc gì tới Grade/Cấp của đối
# phương, và KHÔNG phụ thuộc gì tới việc bên đó có đang Ăn Mòn hay không — người CHƯA
# Ăn Mòn vẫn roll Dice Block theo ĐÚNG Grade Fixer/Color Fixer của chính họ). Cog
# (cogs/combat.py::_try_start_world_pvp()) tự tính 2 số này qua
# core/corrosion_tiers.py::block_dice_cap_for_entity() — gọi 1 lần cho mỗi user_id — rồi
# truyền vào Battle(..., block_dice_caps={p1_id: ..., p2_id: ...}):
#     Chưa có Grade nào -> 1 · Cấp Zayin (Grade 9-8) -> 5 · Cấp Teth (Grade 7-6) -> 10
#     Cấp He (Grade 5-4) -> 15 · Cấp Waw (Grade 3-1) -> 20 · Cấp Aleph (Color Fixer) -> 25
# battle.py file này CHỦ Ý KHÔNG tự import core/corrosion_tiers.py (giữ battle.py thuần
# engine, không biết gì về hệ Fixer Grade) — chỉ nhận số đã tính sẵn qua tham số.
# ⚠️ world_corrosion_mode KHÁC HẲN player["corroded"] (cờ trạng thái "Ăn Mòn của
# CHÍNH Identity đang trang bị" khi Sanity < 0 lúc dùng /ego — 1 cơ chế combat riêng,
# xem _roll_corrosion_action_outcome()) — 2 khái niệm "Ăn Mòn" độc lập, không liên quan.
# ---------------------------------------------------------------
# Dice Block MẶC ĐỊNH khi world_corrosion_mode=True nhưng Cog KHÔNG truyền
# block_dice_caps riêng cho 1 (hoặc cả 2) bên (VD gọi Battle() thủ công/test) — khớp
# DICE_CAP_NO_GRADE ("chưa có Grade nào") trong core/corrosion_tiers.py. Giữ tên hằng
# số cũ để không phá code cũ còn import trực tiếp WORLD_CORROSION_BLOCK_DICE ở nơi khác.
WORLD_CORROSION_BLOCK_DICE = 1

# ---------------------------------------------------------------
# Hằng số riêng cho từng EGO Trạng Thái (Manifest) — mỗi ID 1 cơ chế khác nhau
# ---------------------------------------------------------------
BUTLER_MANIFEST_LIFESTEAL = 0.5           
HEISHOU_MANIFEST_EVADE_CHANCE = 0.7       
HEISHOU_MANIFEST_COUNTER_BONUS = 1.5      
CONTEMPT_MANIFEST_BLOCK_REDUCTION = 0.3   

# ---------------------------------------------------------------
# ANGELICA (BETA) — EGO rẽ 3 nhánh (Đeo Mặt Nạ / Waltz in White / Gỡ Mặt Nạ), tất cả
# qua /ego. Xem ghi chú đầy đủ trong data/egos.py -> EGO_DB["angelica"] và
# _roll_ego_angelica() bên dưới. Dùng field RIÊNG player["masked"] (KHÔNG dùng
# "ego_awakened") để không dính cơ chế tự động Counter của hệ Manifest gốc.
# ---------------------------------------------------------------
ANGELICA_KEY = "angelica"
ANGELICA_MASK_COOLDOWN = 2      # CD khi Gỡ Mặt Nạ (Đeo Mặt Nạ thì KHÔNG có cooldown)
ANGELICA_WALTZ_COOLDOWN = 2     # CD của Waltz in White (Sanity < 0, chưa đeo Mặt Nạ)
ANGELICA_WALTZ_MULTIPLIER = 1.5

# ---------------------------------------------------------------
# RYŌSHŪ (Blade of the House of Spiders) — miễn khoá Skill vì Hoảng Loạn (Sanity <= -20).
# Ý đồ này đã có sẵn trong bản nháp "ryoshu_hos_full_patch_v6.py" (key
# "ignore_sanity_skill_lock" trong egos.py) nhưng CHƯA BAO GIỜ được wire vào engine thật
# — chỗ chặn panic bên dưới trước đây không hề đọc flag đó. Fix: wire THẲNG vào roll_skill()
# theo ĐÚNG pattern đã dùng cho Angelica Đeo Mặt Nạ (angelica_masked) — Skill của Ryōshū
# vẫn tôn trọng Cooldown bình thường như mọi id khác, CHỈ riêng ngưỡng "panic" là được bỏ.
# ---------------------------------------------------------------
RYOSHU_BLADE_KEY = "ryoshu blade"

# ---------------------------------------------------------------
# THE BLACK SILENCE (Roland) — id limited/boss. BLACK_SILENCE_KEY dùng để giới hạn
# đúng 1 ngoại lệ Unclashable cho EGO Ăn Mòn của RIÊNG id này (xem clash_eligible ở
# resolve_turn()) — mirror ĐÚNG BLACK_SILENCE_KEY đã có sẵn ở core/dungeon_battle.py.
# ---------------------------------------------------------------
BLACK_SILENCE_KEY = "the black silence"

# ---------------------------------------------------------------
# 🕸️ RYŌSHŪ — DIHUI STAR'S BLADE (Thanh Kiếm Sao Dihui) & Shin (心) AUTO-TRIGGER
#
# ⚠️ SỬA LẠI CƠ CHẾ SHIN (bản trước SAI 2 LẦN): Shin KHÔNG đến từ việc người chơi tự gõ
# tay `/skill 4` ("Rend Space - String Connection") — verified qua Prydwen.gg +
# limbuscompany.wiki.gg: "Rend Space - String Connection" (S3-3) là 1 chiêu TỰ ĐỘNG,
# KHÔNG thể chủ động dùng qua lệnh. LẦN SỬA TRƯỚC còn nhầm thêm 1 chỗ: "Dihui Star's
# Blade" (DSB) và "Bladetrail [Afterimage]" là 2 THỨ KHÁC NHAU (không phải cùng 1
# stack) — Bladetrail là debuff GẮN LÊN ĐỐI THỦ (max 100, tăng dmg Slash đối thủ nhận);
# DSB là tài nguyên tích luỹ TRÊN CHÍNH Ryōshū (max 70, +tối đa 25/lượt), theo wiki là
# TỔNG CỘNG DỒN số lượng Bladetrail cô đã GÂY RA — không nằm trên Quái, không mất khi
# đổi mục tiêu/Tầng/mục tiêu chết. Cơ chế thật ĐÃ SỬA ĐÚNG:
#   1. Ryōshū tích DSB (player["ryoshu_dsb_stacks"], core/models.py::gain_dsb()) mỗi
#      lần gây Bladetrail lên BẤT KỲ AI (Tripleslash trúng đích +10, Poise Crit +1) —
#      ĐỘC LẬP với stack Bladetrail thật đang nằm trên đối thủ.
#   2. Đủ RYOSHU_DIHUI_TRIGGER_THRESHOLD (50) DSB LẦN ĐẦU TIÊN -> CUỐI LƯỢT tự động bắn
#      MIỄN PHÍ "Rend Space - String Connection" (S3-3): không tốn Dice/Cooldown,
#      Unclashable, KHÔNG kích hoạt Block/Counter của đối thủ (True Damage thẳng vào
#      HP) — xem _maybe_ryoshu_dihui_auto_trigger() bên dưới. Set cờ VĨNH VIỄN
#      player["ryoshu_dihui_awakened"]=True — TỪ ĐÓ VỀ SAU, mỗi cuối lượt CHỈ CẦN tra
#      cờ này (KHÔNG cần đủ lại 50) là tự bắn LẶP LẠI cho tới hết trận — KHÔNG trừ/reset
#      DSB sau mỗi lần bắn (khớp "for the rest of the fight" trong guide gốc).
#   3. Đòn này TỰ áp Shin vĩnh viễn (apply_shin(permanent=True)) + nới trần
#      Entanglement (raise_entanglement_cap()) — y hệt hiệu ứng cũ, chỉ đổi ĐIỀU KIỆN
#      kích hoạt (từ "tự gõ lệnh" sang "auto cuối lượt khi đủ DSB").
#   4. "Mở khoá S3-2" (Skill "Rend Space") cho ĐÚNG 1 lượt kế tiếp — TRƯỚC bản vá này
#      "Rend Space"/"Rend Space - String Connection" (Skill 3+4 trong /skill) tự do
#      dùng tay bất cứ lúc nào (SAI) — nay CẢ HAI bị khoá khỏi lựa chọn tay:
#      "Rend Space - String Connection" LUÔN LUÔN auto-only; "Rend Space" CHỈ dùng tay
#      được đúng 1 lượt ngay sau khi auto-trigger vừa xảy ra (player["ryoshu_rend_
#      unlocked"]) — xem roll_skill().
#   5. "Xoá thanh Stagger đầu tiên" (nguồn thật) — bot KHÔNG có hệ thanh Stagger dạng
#      bar tồn tại xuyên lượt (Stagger ở bot chỉ là hiệu ứng tức thời khi phá Block —
#      xem STAGGER_MULTIPLIER phía trên), nên GIẢN LƯỢC thành: LẦN auto-trigger ĐẦU
#      TIÊN trong trận, Ryōshū nhận MIỄN NHIỄM STAGGER VĨNH VIỄN (player["ryoshu_
#      stagger_immune"] = True, chỉ 1 lần/trận, đúng tinh thần "Once per Encounter"
#      của nguồn thật) — xem 2 nhánh "ĐỠ TRƯỢT và bị STAGGER" trong resolve_turn().
# ---------------------------------------------------------------
RYOSHU_S3_2_NAME = "Rend Space"                       # "S3-2" theo nguồn — mở khoá tạm thời.
RYOSHU_S3_3_NAME = "Rend Space - String Connection"   # "S3-3" theo nguồn — LUÔN auto-only.
# ⚠️ MỚI (bản vá "7 Skill đầy đủ") — 3 Skill trước đây bị bot lược bỏ, nay thêm lại,
# xem docstring đầy đủ ở data/identities.py::IDENTITY_DB["ryoshu blade"].
RYOSHU_S1_2_TIANSHA_NAME = "Slay the Heavens - Tiansha"
RYOSHU_S2_2_ECHOSHEAR_NAME = "Tripleslash - Echoshear"
RYOSHU_S3_2B_ECHOSHEAR_NAME = "Rend Space - Echoshear"
# 2 Skill "Echoshear" (nâng cấp của Tripleslash/Rend Space) CẦN String Severance
# (player["string_severance"], xem core/dungeon_battle.py) >= 1 mới dùng được — tái
# dùng NGUYÊN stack đã có sẵn (gán khi mất đồng đội trong Dungeon), KHÔNG thêm thanh
# số liệu mới. PvP KHÔNG có "đồng đội" nên string_severance luôn = 0 -> 2 Skill này
# LUÔN khoá ở PvP, chỉ dùng được trong Dungeon/World Corrosion.
RYOSHU_ECHOSHEAR_NAMES = (RYOSHU_S2_2_ECHOSHEAR_NAME, RYOSHU_S3_2B_ECHOSHEAR_NAME)
# RYOSHU_DIHUI_TRIGGER_THRESHOLD import từ core.models (nguồn DUY NHẤT, xem ghi chú ở đó).


# ⚔️ Giống Limbus: Skill/EGO/Clash gặp đòn nhắm vào mình thì Clash, không cần bấm !clash. Attack/Focus thì không.
# Muốn thêm loại nào Clash thì thêm vào CLASH_TYPES.
CLASH_TYPES = ("clash", "skill", "ego")  # Attack/Focus KHÔNG Clash; chỉ Clash/Skill/EGO mới ghép cặp

# Hoảng Loạn (Sanity <= -20) khoá lệnh Skill: ĐANG TẮT theo yêu cầu (Sanity âm vẫn dùng Skill được; Cooldown vẫn áp dụng).
# Đổi thành True để bật lại luật khoá cũ.
PANIC_LOCKS_SKILLS = False


class Battle:
    def __init__(self, p1_id, p1_name, p1_key, p2_id, p2_name, p2_key, world_corrosion_mode: bool = False,
                 is_world_pvp: bool = False,
                 block_dice_cap: int = WORLD_CORROSION_BLOCK_DICE,
                 block_dice_caps: dict | None = None,
                 hp_multipliers: dict | None = None,
                 body_part_counts: dict | None = None,
                 sanity_disabled: dict | None = None,
                 extra_fixers: list[dict] | None = None,
                 corrupted_id=None,
                 offense_levels: dict | None = None):
        # 🆙 Level RIÊNG THEO USER (core/user_level.py, KHÔNG gắn theo Identity — xem
        # docstring module đó) — Cog PHẢI tự tra user_level.get_level(bot, uid) cho
        # p1_id/p2_id TRƯỚC khi dựng Battle() rồi truyền vào đây
        # (`offense_levels={p1_id: ..., p2_id: ...}`), giống HỆT pattern
        # `block_dice_caps`/`hp_multipliers` ở trên — Battle KHÔNG giữ tham chiếu
        # `bot` nên không tự tra được, phải nhận sẵn qua tham số này. Thiếu key nào ->
        # fallback Level 1 (core/user_level.py::LEVEL_START), KHÔNG bonus bất thường
        # cho bên thiếu data.
        self.offense_levels = offense_levels or {}
        # ❤️‍🔥 Hệ số nhân MAX HP RIÊNG cho TỪNG user_id (Cog truyền
        # `hp_multipliers={p1_id: ..., p2_id: ...}`, mỗi giá trị đã tính theo Cấp Ăn Mòn
        # CỦA CHÍNH người đó qua core/corrosion_tiers.py::hp_multiplier_for_entity() —
        # CHỈ > 1.0 nếu người đó thật sự đang Ăn Mòn, xem docstring hàm đó). Không truyền
        # `hp_multipliers` (VD gọi Battle() thủ công/PvP thường/Dungeon, hoặc test cũ)
        # -> fallback 1.0 cho cả 2 người (max_hp giữ nguyên, KHÔNG đổi hành vi cũ).
        hp_multipliers = hp_multipliers or {}
        p1_hp_mult = hp_multipliers.get(p1_id, 1.0)
        p2_hp_mult = hp_multipliers.get(p2_id, 1.0)
        self.players = {
            p1_id: self._new_player(p1_name, p1_key, hp_multiplier=p1_hp_mult),
            p2_id: self._new_player(p2_name, p2_key, hp_multiplier=p2_hp_mult),
        }

        # 👥 SQUAD MODE (World Corrosion Battle nhiều Fixer) — Cog truyền thêm
        # `extra_fixers=[{"id":..., "name":..., "key":..., "hp_multiplier": 1.0}, ...]`
        # (Fixer thứ 3 trở lên, p1/p2 vẫn luôn là 2 người đầu tiên như cũ) VÀ
        # `corrupted_id=` (uid PHẢI trùng p1_id hoặc p2_id — bên đang là thực thể Ăn
        # Mòn thật của trận này). CHỈ bật self.is_squad_mode khi CẢ HAI điều kiện đúng:
        # có ít nhất 1 Fixer phụ, VÀ corrupted_id hợp lệ — thiếu 1 trong 2 thì coi như
        # KHÔNG truyền gì (is_squad_mode=False), mọi hành vi giữ nguyên 100% như bản
        # 1vs1 cũ (/fight, World PvP, World Corrosion Battle 1 Fixer đều KHÔNG đụng tới
        # nhánh này). Build Fixer phụ NGAY SAU p1/p2 nhưng TRƯỚC block Phần Thân bên
        # dưới, để build_body_parts() (nếu corrupted_id trùng 1 trong các uid) tính max_hp
        # đúng thời điểm mọi Fixer phụ đã có mặt trong self.players.
        self.extra_fixer_ids: list = []
        for f in (extra_fixers or []):
            fid = f["id"]
            mult = hp_multipliers.get(fid, f.get("hp_multiplier", 1.0))
            self.players[fid] = self._new_player(f["name"], f["key"], hp_multiplier=mult)
            self.extra_fixer_ids.append(fid)

        self.corrupted_id = corrupted_id if corrupted_id in self.players else None
        self.is_squad_mode = bool(self.extra_fixer_ids) and self.corrupted_id is not None
        self.fixer_ids = [uid for uid in self.players if uid != self.corrupted_id] if self.is_squad_mode else []
        # 🎯 Fixer nào thực thể Ăn Mòn (self.corrupted_id) đang CHỦ ĐỘNG nhắm tới lượt
        # này — Cog set qua roll_attack/roll_skill/roll_ego/roll_focus_strike(target_id=...)
        # của CHÍNH corrupted_id (xem opponent_id() bên dưới đọc lại dict này). Fixer
        # KHÔNG cần override gì — luôn tự resolve về corrupted_id qua opponent_id().
        self.squad_target_overrides: dict = {}

        # 🦾 PHẦN THÂN (World Corrosion Battle) — Cog truyền `body_part_counts=
        # {p1_id: ..., p2_id: ...}`, mỗi giá trị đã tính theo Cấp Ăn Mòn CỦA CHÍNH người
        # đó qua core/corrosion_tiers.py::part_count_for_entity() (CHỈ > 0 nếu người đó
        # thật sự đang is_corrupted=True, xem docstring hàm đó) — build NGAY SAU khi
        # max_hp đã được nhân hp_multiplier ở trên (build_body_parts() cắt % HP dựa trên
        # ĐÚNG max_hp cuối cùng của người đó, y hệt thứ tự áp dụng ở
        # core/apoc_mobs.py::build_dungeon_enemies() -> core/boss_parts.py). Không truyền
        # `body_part_counts` (VD gọi Battle() thủ công/PvP thường/test cũ) -> KHÔNG ai có
        # Phần Thân, hành vi giữ nguyên 100% như trước bản cập nhật này.
        body_part_counts = body_part_counts or {}
        for uid in (p1_id, p2_id):
            count = body_part_counts.get(uid, 0)
            if count > 0:
                corrosion_body_parts.build_body_parts(self.players[uid], self.players[uid]["identity"], count)

        # ☣️ BỎ SANITY — Cog truyền `sanity_disabled={p1_id: bool, p2_id: bool}` (đúng
        # is_corrupted CỦA CHÍNH người đó — core/corrosion_cult.py — TÁCH BIỆT hoàn toàn
        # với player["corroded"] trong-trận, xem docstring "world_corrosion_mode KHÁC
        # HẲN player['corroded']" phía trên). CHỈ những uid có giá trị True mới bị BỎ các
        # gate dựa trên Sanity (EGO/Distortion trigger, khoá Skill "Hoảng Loạn", Evade) —
        # xem _sanity_disabled()/_evade_chance() + các điểm gọi trong roll_ego()/
        # roll_skill()/resolve_turn(). Không truyền (VD PvP thường/Dungeon/test cũ) ->
        # set rỗng, KHÔNG ai bị tắt Sanity, hành vi giữ nguyên 100% như trước.
        sanity_disabled = sanity_disabled or {}
        self.sanity_disabled_uids = {uid for uid in (p1_id, p2_id) if sanity_disabled.get(uid)}

        self.turn = 1
        self.creator_id = CREATOR_ID if CREATOR_ID in (p1_id, p2_id) else None
        self.dice_count = 0
        self.max_dice = 20
        self.dice_finisher_used = False

        # 👁️👹 COIN TRIGGER EVENTS (Shin/Mang) — bể chờ TẠM cho lượt hiện tại, gom lại
        # ngay tại chỗ roll_attack()/use_skill() (đúng lúc Shin đang active roll ra MAX
        # hoặc Mang tiêu 1 stack để x2 dmg), rồi resolve_turn() đọc ra hết + gán vào
        # outcome["shin_triggers"]/outcome["mang_triggers"] cho cogs/combat.py build
        # thành embed RIÊNG (kiểu "coin flip reveal" của Limbus Company) — KHÁC với field
        # trạng thái thụ động (chỉ hiện số stack/lượt còn lại, không hiện đúng khoảnh khắc
        # kích hoạt). Xem _record_coin_trigger(). Luôn dọn sạch (xem resolve_turn()) sau
        # mỗi lần đọc để không rò rỉ event của lượt cũ sang lượt sau.
        self.coin_trigger_events: list[dict] = []

        # ☣️ Xem khối docstring WORLD CORROSION BATTLE phía trên khai báo
        # WORLD_CORROSION_BLOCK_DICE — bật cờ này khi 1 bên là thực thể Ăn Mòn
        # (core/corrosion_cult.py::CorrosionState.is_corrupted=True) đang tấn công
        # trong World PvP, KHÔNG dùng cho /fight thách đấu thường.
        self.world_corrosion_mode = world_corrosion_mode
        # 🆚 WORLD PVP — gate RIÊNG cho cơ chế Dice Block cộng dồn (xem roll_block()),
        # TÁCH KHỎI world_corrosion_mode kể từ bản cập nhật này. True nếu Cog truyền
        # is_world_pvp=True (mọi trận qua _try_start_world_pvp(), kể cả Fixer-vs-Fixer
        # KHÔNG ai Ăn Mòn) HOẶC world_corrosion_mode=True (giữ nguyên hành vi CŨ của
        # World Corrosion Battle thật, không bị ảnh hưởng gì bởi thay đổi này).
        self.is_world_pvp = is_world_pvp or world_corrosion_mode
        # Số Dice Block tối đa dùng trong roll_block() khi self.is_world_pvp=True —
        # RIÊNG cho TỪNG user_id (Cog truyền `block_dice_caps={p1_id: ..., p2_id: ...}`,
        # mỗi giá trị đã tính theo Grade/Cấp CỦA CHÍNH người đó qua
        # core/corrosion_tiers.py::block_dice_cap_for_entity() — 2 bên KHÔNG còn ảnh
        # hưởng dice lẫn nhau). Không truyền `block_dice_caps` (VD gọi Battle() thủ
        # công/test cũ) -> fallback dùng CHUNG `block_dice_cap` (tham số cũ, tương thích
        # ngược) cho cả 2 người. Vô nghĩa khi is_world_pvp=False (PvP/Dungeon thường
        # luôn roll_block() 1 viên, KHÔNG đọc field này).
        fallback_cap = max(1, block_dice_cap)
        if block_dice_caps is not None:
            self.block_dice_caps = {
                p1_id: max(1, block_dice_caps.get(p1_id, fallback_cap)),
                p2_id: max(1, block_dice_caps.get(p2_id, fallback_cap)),
            }
        else:
            self.block_dice_caps = {p1_id: fallback_cap, p2_id: fallback_cap}

        self.butler_id = next((uid for uid, p in self.players.items() if p["identity_key"] == "butler"), None)

        # ⚡ LƯỢT TỐC ĐỘ (Speed) — theo tiêu chí đã thống nhất: mỗi Turn thường, TỪNG
        # người chơi ĐỘC LẬP roll % Tốc Độ của CHÍNH mình (get_speed_percent(identity),
        # VD speed "15% extra turn" -> 15%) để có thêm 1 Lượt EXTRA (hành động đơn
        # phương, đối thủ không kịp phản ứng) — xem _roll_speed_bonus_turns() (gọi mỗi
        # khi 1 Turn thường vừa resolve xong) và _resolve_bonus_turn(). Đây là 1 HÀNG
        # ĐỢI (self.bonus_turn_queue, list[user_id]) thay vì 1 slot DUY NHẤT như bản cũ,
        # để xử lý đúng trường hợp CẢ HAI cùng trúng roll trong cùng 1 Turn (không ai bị
        # "nuốt mất" lượt của người kia) — mỗi entry được xử lý lần lượt (FIFO) trước khi
        # Turn thường tiếp theo được phép resolve.
        # Quy tắc 1 (giữ nguyên từ bản cũ): BỎ hẳn cơ chế Lượt Tốc Độ trong World
        # Corrosion Battle — xem world_corrosion_mode gate trong _roll_speed_bonus_turns().
        self.bonus_turn_queue: list = []

        # =================================================================
        # 🎰 Ô HÀNH ĐỘNG (Action Slots) — CHECKPOINT 5b (1v1) + CHECKPOINT 6 (Squad Mode).
        #
        # Chia người chơi thành các "NHÓM Ô" (self.slot_groups: list[list[uid]]), mỗi
        # nhóm dùng CHUNG 1 state core/action_slots.py (team thật — Ô mới mỗi turn rơi
        # NGẪU NHIÊN vào 1 thành viên CÒN SỐNG bất kỳ trong nhóm, KHÔNG chia đều):
        #   - 1v1 THƯỜNG (self.is_squad_mode=False): 2 nhóm, MỖI nhóm đúng 1 người (p1
        #     riêng, p2 riêng) -> mỗi bên áp ĐÚNG công thức Solo của action_slots.py
        #     (Turn 1 = 1 Ô, +1 Ô/turn ngẫu nhiên tới trần 12) — vì nhóm chỉ có 1 ứng
        #     viên nên "random" luôn trúng đúng người đó, chỉ là bộ đếm tăng dần.
        #   - SQUAD MODE (World Corrosion Battle nhiều Fixer): 2 nhóm —
        #       nhóm 0 = self.fixer_ids (TEAM THẬT, N người — Turn 1 mỗi Fixer 1 Ô, từ
        #       Turn 2 +1 Ô/turn random cho 1 Fixer CÒN SỐNG bất kỳ, cộng dồn tới trần
        #       12 CHUNG cho cả team — ĐÚNG mô tả "team 2 người turn 1 = 2 hành động,
        #       turn 2 random +1 cho 1 người, turn 3 +1 cho người còn lại...").
        #       nhóm 1 = [self.corrupted_id] (team 1 người — công thức Solo y hệt 1v1,
        #       PvP tuy 1 người vẫn phải tăng tới trần 12 theo đúng yêu cầu đã chốt).
        #
        # self.slot_group_state[group_index] : state action_slots.py CHUNG cho cả nhóm.
        # self.slots_used[uid]               : số Ô ĐÃ DÙNG trong turn HIỆN TẠI của
        #                                       ĐÚNG uid đó (KHÔNG chia sẻ giữa các
        #                                       thành viên cùng nhóm — mỗi Fixer tự tiêu
        #                                       Ô của MÌNH khi họ dùng, dù Ô đó có thể đã
        #                                       được "cấp" ngẫu nhiên nhiều hơn cho 1
        #                                       người khác trong cùng team).
        # =================================================================
        self.slots_enabled = True
        if self.is_squad_mode:
            self.slot_groups: list = [list(self.fixer_ids), [self.corrupted_id]]
        else:
            self.slot_groups = [[uid] for uid in self.players]
        self.slot_group_state: dict = {}
        self.slots_used: dict = {}
        # 🎰 Danh sách uid VỪA được ngẫu nhiên thưởng thêm 1 Ô ở lần advance_slots_for_
        # new_turn() gần nhất (rỗng ở Turn 1 — mọi người nhận đều, không có "người
        # thắng") — combat.py đọc field này NGAY SAU khi resolve_turn() (is_final_
        # slot_round=True) để công bố công khai ai vừa trúng Ô mới cho turn kế tiếp.
        self.last_slot_bonus_uids: list = []
        # 🎰 CHECKPOINT 5c: số "vòng Ô" ĐÃ resolve trong turn HIỆN TẠI — reset về 0 mỗi
        # khi advance_slots_for_new_turn() sinh Ô mới cho turn kế tiếp. Dùng để combat.py
        # biết truyền is_first_slot_round=True cho ĐÚNG vòng đầu tiên (xem
        # is_first_slot_round_pending() bên dưới) — KHÔNG liên quan gì tới slots_used
        # (số Ô đã DÙNG).
        self.slot_rounds_resolved: int = 0
        for gi, members in enumerate(self.slot_groups):
            self.slot_group_state[gi] = action_slots.advance_slots(None, self.turn, members)
            for uid in members:
                self.slots_used[uid] = 0

    def _slot_group_index(self, uid) -> int | None:
        """Chỉ số nhóm Ô chứa `uid` — None nếu `uid` lạ (không nên xảy ra với player
        hợp lệ, an toàn dự phòng)."""
        for gi, members in enumerate(self.slot_groups):
            if uid in members:
                return gi
        return None

    def _slot_group_living_ids(self, group_index: int) -> list:
        """Danh sách uid CÒN SỐNG trong 1 nhóm — dùng khi tính Ô MỚI mỗi turn
        (advance_slots_for_new_turn()), để Ô KHÔNG random trúng người đã gục. Chỉ nhóm
        Fixer của Squad Mode (nhóm 0) mới có khái niệm "gục giữa trận" thật (Phần Thân,
        corrosion_body_parts.is_defeated()) — 1v1 thường và nhóm corrupted_id (Squad)
        LUÔN coi mọi thành viên "còn sống" theo nghĩa Ô, vì trận kết thúc ngay khi 1
        trong 2 phía đó gục (không còn resolve_turn() nào nữa để advance tới)."""
        members = self.slot_groups[group_index]
        if self.is_squad_mode and group_index == 0:
            return [uid for uid in members if not corrosion_body_parts.is_defeated(self.players[uid])]
        return list(members)

    def slots_total(self, uid) -> int:
        """Tổng số Ô Hành Động của `uid` trong turn HIỆN TẠI — luôn 1 nếu
        self.slots_enabled=False (an toàn dự phòng, hiện luôn True) hoặc `uid` không
        thuộc nhóm Ô nào (không nên xảy ra), an toàn cho mọi code gọi hàm này mà không
        cần tự kiểm tra squad trước."""
        if not self.slots_enabled:
            return 1
        gi = self._slot_group_index(uid)
        if gi is None:
            return 1
        return action_slots.slots_for_member(self.slot_group_state.get(gi, {}), uid)

    def slots_remaining(self, uid) -> int:
        """Số Ô CÒN LẠI của `uid` trong turn hiện tại — Cog dùng để chặn lệnh khi về 0."""
        return self.slots_total(uid) - self.slots_used.get(uid, 0)

    def use_slot(self, uid) -> None:
        """Gọi 1 LẦN mỗi khi `uid` VỪA gõ thành công 1 lệnh hành động (attack/skill/
        clash/focus) — KHÔNG tự kiểm tra còn Ô hay không, Cog phải tự gọi
        slots_remaining() trước để chặn TRƯỚC KHI gọi hàm này."""
        self.slots_used[uid] = self.slots_used.get(uid, 0) + 1

    def clear_slot_round_action(self, uid) -> None:
        """Xoá `action` của `uid` về None GIỮA 2 vòng Ô trong CÙNG 1 turn thật — KHÔNG
        đụng cooldown/DoT/stagger (những thứ đó CHỈ xử lý ở reset_actions(), vốn chỉ
        chạy lúc is_final_slot_round=True). Cog gọi hàm này NGAY SAU khi 1 vòng Ô vừa
        resolve xong nhưng CHƯA phải vòng cuối turn (còn ít nhất 1 bên còn Ô), để
        both_ready() nhận được input hành động MỚI cho vòng kế tiếp thay vì kẹt mãi ở
        action cũ. An toàn no-op nếu `uid` đang bị stagger_skip (action đã bị
        reset_actions() ép "stagger_skip" từ turn trước — trường hợp này KHÔNG nên xảy
        ra giữa vòng vì reset_actions() chỉ chạy ở is_final_slot_round, nhưng vẫn tự vệ
        không ghi đè nếu lỡ có)."""
        p = self.players.get(uid)
        if p is None:
            return
        if p.get("action") is not None and p["action"].get("type") == "stagger_skip":
            return
        p["action"] = None

    def advance_slots_for_new_turn(self) -> None:
        """Gọi NGAY SAU `self.turn += 1` (is_final_slot_round=True) — tính lại Ô cho
        turn MỚI + reset slots_used về 0, cho TỪNG nhóm Ô (xem _slot_group_living_ids()
        để biết ai được tính là "còn sống" trong mỗi nhóm). No-op nếu
        self.slots_enabled=False."""
        if not self.slots_enabled:
            return
        self.last_slot_bonus_uids = []
        for gi, members in enumerate(self.slot_groups):
            living = self._slot_group_living_ids(gi)
            prev = self.slot_group_state.get(gi)
            self.slot_group_state[gi], winner = action_slots.advance_slots_with_winner(prev, self.turn, living)
            if winner is not None:
                self.last_slot_bonus_uids.append(winner)
            for uid in members:
                self.slots_used[uid] = 0
        self.slot_rounds_resolved = 0

    def next_action_is_one_sided(self, uid) -> bool:
        """True nếu hành động KẾ TIẾP của `uid` (nếu gõ ngay bây giờ) sẽ tự động resolve
        thành Đánh Đơn Phương (One-Sided) — tức đối thủ trực tiếp của họ
        (opponent_id(uid)) đã dùng HẾT sạch Ô Hành Động của turn này (slots_remaining
        <= 0), không còn khả năng nộp thêm action nào để "đấu" lại trong turn thật hiện
        tại. Dùng để combat.py cảnh báo TRƯỚC khi họ hành động, thay vì chỉ biết SAU khi
        đòn đã resolve.

        An toàn False (không cảnh báo gì) nếu: slots_enabled=False, CHÍNH `uid` cũng đã
        hết Ô (không có "kế tiếp" nào để cảnh báo), hoặc không xác định được đối thủ
        (`opponent_id()` trả None — không nên xảy ra với 1 trận đang chạy hợp lệ)."""
        if not self.slots_enabled:
            return False
        if self.slots_remaining(uid) <= 0:
            return False
        opp_id = self.opponent_id(uid)
        if opp_id is None:
            return False
        return self.slots_remaining(opp_id) <= 0

    # =================================================================
    # 🎯 XEN KẼ Ô (Alternating Slots) — theo yêu cầu người dùng: PvP 1vs1 thường VÀ
    # World Corrosion Battle SOLO (đúng 1 Fixer) phải hành động XEN KẼ từng Ô với đối
    # thủ — dùng xong 1 Ô là PHẢI đợi đối thủ cũng dùng đúng 1 Ô của HỌ (hoặc đối thủ
    # đã hết sạch Ô, lúc đó rơi về đúng cơ chế One-Sided sẵn có, KHÔNG cần đợi nữa) rồi
    # mới được dùng Ô kế tiếp của mình. World Corrosion Battle NHIỀU Fixer (Squad Mode
    # thật) và Dungeon/Đợt Ô Nhiễm (core/dungeon_battle.py, KHÔNG dùng class Battle
    # này) GIỮ NGUYÊN hành vi cũ — không bị ép xen kẽ, 1 người vẫn có thể gõ liên tiếp
    # nhiều lệnh dùng hết Ô của mình như trước.
    #
    # Cơ chế: chỉ cần chặn KHÔNG cho 1 người nộp Ô MỚI trong lúc HỌ đang có sẵn 1
    # `action` CHƯA được resolve_turn() dọn sạch (tức vòng Ô trước của CHÍNH họ chưa
    # kết thúc) — hoàn toàn KHÔNG cần đụng gì tới both_ready()/resolve_turn()/
    # action_slots.py, vì cơ chế "1 vòng Ô chỉ resolve khi cả 2 bên cùng có action (hoặc
    # 1 bên hết Ô)" đã có sẵn — chỉ thiếu đúng 1 gate ở phía NỘP lệnh để chặn 1 bên nộp
    # dồn nhiều Ô liên tiếp trước khi bên kia kịp nộp Ô tương ứng.
    # =================================================================
    def _is_alternating_scope(self) -> bool:
        """True nếu trận này thuộc phạm vi áp dụng luật Xen Kẽ Ô — PvP 1vs1 thường
        (is_squad_mode=False), HOẶC World Corrosion Battle SOLO (Squad Mode nhưng
        self.fixer_ids chỉ có ĐÚNG 1 người). World Corrosion Battle nhiều Fixer (Squad
        Mode thật) trả về False — GIỮ NGUYÊN hành vi cũ theo đúng yêu cầu."""
        if not self.is_squad_mode:
            return True
        return len(self.fixer_ids) == 1

    def must_wait_for_opponent_action(self, uid) -> bool:
        """True nếu `uid` KHÔNG được phép nộp thêm 1 hành động tốn Ô MỚI ngay bây giờ —
        vì họ ĐANG có sẵn 1 `action` của chính mình CHƯA được resolve_turn() dọn sạch
        (nghĩa là vòng Ô vừa rồi của CHÍNH họ chưa kết thúc), VÀ đối thủ trực tiếp
        (opponent_id()) VẪN CÒN Ô để tự hành động — nếu đối thủ đã dùng hết sạch Ô của
        turn này, hành động tiếp theo của `uid` tự động tính One-Sided như thiết kế cũ
        (xem next_action_is_one_sided()), KHÔNG cần đợi nữa, hàm này trả False.

        An toàn False (không chặn gì) nếu: slots_enabled=False, KHÔNG thuộc phạm vi
        _is_alternating_scope() (World Corrosion nhiều Fixer, hoặc `game` không phải
        Battle), `uid` chưa có action nào đang chờ (được nộp bình thường), hoặc không
        xác định được đối thủ."""
        if not self.slots_enabled or not self._is_alternating_scope():
            return False
        player = self.players.get(uid)
        if player is None or player.get("action") is None:
            return False
        opp_id = self.opponent_id(uid)
        if opp_id is None:
            return False
        if self.slots_remaining(opp_id) <= 0:
            return False  # Đối thủ đã hết Ô -> One-Sided vẫn áp dụng như cũ, không chặn.
        return True

    # =================================================================
    # 🎰 CHECKPOINT 5c — cầu nối cho cogs/combat.py: mỗi lần 1 người gõ lệnh hành động
    # (attack/skill/clash/focus) xong, Cog gọi both_ready() để biết CÓ nên resolve 1
    # "vòng Ô" ngay bây giờ không, rồi dùng 3 hàm dưới đây để biết truyền tham số gì
    # vào resolve_turn() và dọn dẹp sau khi resolve xong.
    # =================================================================
    def is_first_slot_round_pending(self) -> bool:
        """True nếu CHƯA có vòng Ô nào resolve trong turn hiện tại — dùng để combat.py
        truyền is_first_slot_round vào resolve_turn(). Luôn True nếu slots_enabled=False
        (Squad Mode/cơ chế Ô chưa bật — hành vi cũ, mỗi lệnh = trọn 1 turn)."""
        if not self.slots_enabled:
            return True
        return self.slot_rounds_resolved == 0

    def is_final_slot_round_pending(self) -> bool:
        """True nếu SAU KHI vòng Ô hiện tại (sắp resolve NGAY BÂY GIỜ) xong, CẢ 2 bên
        sẽ không còn Ô nào — nghĩa là turn thật thực sự kết thúc ở vòng này. Luôn True
        nếu slots_enabled=False. Gọi hàm này TRƯỚC khi resolve_turn() (slots_used của
        cả 2 bên đã phản ánh đúng lượt VỪA gõ, vì use_slot() được gọi lúc submit, trước
        cả both_ready())."""
        if not self.slots_enabled:
            return True
        return all(self.slots_remaining(uid) <= 0 for uid in self.players)

    def mark_slot_round_resolved(self) -> None:
        """Gọi NGAY SAU khi 1 vòng Ô vừa resolve_turn() xong (bất kể final hay không)
        — tăng bộ đếm vòng đã resolve trong turn hiện tại. No-op an toàn nếu
        slots_enabled=False (bộ đếm không được đọc ở nhánh đó)."""
        self.slot_rounds_resolved += 1

    def apply_pending_clash_cooldowns(self) -> None:
        """Gọi NGAY TRƯỚC resolve_turn() cho vòng Ô sắp xử lý — với MỌI action đang
        gắn cờ chờ `action["pending_clash_cooldown"]` (do cogs/combat.py::clash() gắn
        thay vì set cooldown thẳng ngay lúc gõ lệnh, vì lúc đó CHƯA biết vòng này có bị
        ép thành One-Sided hay không), quyết định thật:
            - Vòng này One-Sided (ĐÚNG đối thủ của uid đó — qua opponent_id(), CHỨ
              KHÔNG PHẢI "mọi người khác" — KHÔNG nộp action nào vòng này, đã hết Ô)
              -> KHÔNG set clash_cooldown, coi như 1 đòn thường (đúng yêu cầu: One-Sided
              không tính "đã chủ động Clash"). Dùng opponent_id() thay vì duyệt hết
              self.players để ĐÚNG cho CẢ Squad Mode (N Fixer — "đối thủ" của 1 Fixer
              CHỈ là self.corrupted_id, KHÔNG PHẢI các Fixer đồng đội khác).
            - Ngược lại (đối thủ CÓ nộp action) -> set clash_cooldown = 2 như gốc.
        An toàn no-op cho action không mang cờ này (đa số action khác)."""
        for uid in list(self.players.keys()):
            p = self.players.get(uid)
            action = p.get("action") if p else None
            if not action or not action.pop("pending_clash_cooldown", False):
                continue
            opp_id = self.opponent_id(uid)
            opp_player = self.players.get(opp_id) if opp_id is not None else None
            one_sided = opp_player is None or opp_player.get("action") is None
            if not one_sided:
                p["clash_cooldown"] = 2

    @staticmethod
    def _new_player(name, id_key, hp_multiplier: float = 1.0):
        identity = IDENTITY_DB[id_key]
        # ❤️‍🔥 Nhân MAX HP GỐC của Identity theo hp_multiplier (mặc định 1.0 = không
        # đổi gì — PvP/Dungeon thường luôn rơi vào nhánh này). Sàn 1 để phòng trường hợp
        # hp_multiplier <= 0 do truyền nhầm, không để 1 người vào trận với 0 HP sẵn.
        base_max_hp = get_max_hp(identity)
        scaled_max_hp = max(1, round(base_max_hp * hp_multiplier))
        player = {
            "name": name,
            "identity_key": id_key,
            "identity": identity,
            "hp": scaled_max_hp,
            "max_hp": scaled_max_hp,
            "sanity": 0,
            "phase": 1,
            "sub_phase": 1,
            "action": None,
            "skill_cooldowns": {},
            "clash_cooldown": 0,
            "stagger_turns": 0,
            # 💥 Cờ 1-LẦN-DUY-NHẤT cho sự kiện Stagger toàn cục (xem
            # CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT) — chỉ có ý nghĩa với player
            # ĐANG có Phần Thân (corrosion_body_parts.has_parts()), an toàn mặc định
            # False cho mọi player khác (không tự kích hoạt gì nếu không có Phần Thân).
            "global_stagger_triggered": False,
            # 🕸️ RYŌSHŪ — Dihui Star's Blade auto-trigger, xem _maybe_ryoshu_dihui_auto_
            # trigger(). Vô hại/không dùng tới với mọi id khác — chỉ đọc khi
            # identity_key == RYOSHU_BLADE_KEY.
            "ryoshu_rend_unlocked": False,          # "Rend Space" (S3-2) mở khoá tạm 1 lượt.
            "ryoshu_stagger_immune": False,         # Miễn nhiễm Stagger — giản lược "xoá thanh Stagger đầu tiên".
            "ryoshu_stagger_immune_granted": False, # Cờ 1-LẦN-DUY-NHẤT/trận (Once per Encounter).
            "butler_block_streak": 0,
            "block_charges": 0,
            "ego_awakened": False,
            "ego_turns_remaining": 0,
            "ego_cooldown": 0,
            "focus_cooldown": 0,
            "block_debuff_stacks": 0,
            # 🎲 Kho Dice CỦA RIÊNG người chơi này — nguyên liệu dùng /skill (xem
            # SKILL_DICE_MAX/roll_attack()/roll_skill()). Bắt đầu trận ở mức TỐI ĐA.
            "skill_dice": SKILL_DICE_MAX,
            "corroded": False,
            "status": {"burn": 0, "bleed": 0, "tremor": 0},
            "hardblood": 0,
            "last_active": time.time(),
            "is_afk": False,
            # Dạng Tầm Xa/Cận Chiến — HIỆN chỉ Shi Faust dùng, toggle qua nút bấm ở
            # !id/ /id (xem cogs/identity.py). Mặc định luôn False (Cận Chiến).
            "ranged_form": False,
            # Đang Đeo Mặt Nạ — HIỆN chỉ Angelica dùng (xem _roll_ego_angelica()).
            # KHÔNG dùng chung "ego_awakened" (field đó gắn với cơ chế Counter tự
            # động của hệ Manifest gốc — Butler/Heishou/Contempt AWE).
            "masked": False,
            # Đã từng Đeo Mặt Nạ lần nào trong trận này chưa — CHỈ lần Đeo Mặt Nạ ĐẦU
            # TIÊN trong cả trận mới được hồi Full HP lên trần mới (999), y hệt hiệu ứng
            # "trỗi dậy" gốc của EGO. Những lần Đeo Mặt Nạ SAU (đã từng Gỡ ra rồi Đeo lại)
            # sẽ KHÔNG hồi máu nữa — chỉ nới trần Max HP, giữ nguyên HP hiện tại — để
            # tránh bật/tắt Mặt Nạ liên tục farm hồi máu vô hạn (xem _roll_ego_angelica()).
            "angelica_mask_first_used": False,
            # "Phòng Thủ Tuyệt Đối" (Tank Lockdown) — HIỆN chỉ Angelica dùng, xem
            # data/egos.py -> "tank_lockdown_hp_percent"/"tank_lockdown_weapons" và
            # _check_angelica_tank_lockdown()/_apply_angelica_weapon_pull() bên dưới.
            # Một khi True, KHÔNG BAO GIỜ tắt lại (khoá tới hết trận).
            "angelica_tank_lockdown": False,
            # Đã phát Hồi Ức The Black Silence khi Angelica tử vong (hp<=0) hay
            # chưa — HIỆN chỉ Angelica dùng, xem _check_angelica_death_flashback()
            # và data/black_silence_flashback.py. Cờ MỘT LẦN DUY NHẤT/trận, độc
            # lập hoàn toàn với "angelica_tank_lockdown" ở trên.
            "angelica_death_flashback_played": False,
        }
        spawn_araya(player, key_field="identity_key")
        return player

    def _check_phase_transition(self, player_id, logs):
        p = self.players[player_id]
        key = p["identity_key"]
        if key == "the index nursefather - rien":
            if p["hp"] <= 0 and p.get("phase", 1) == 1:
                p["hp"] = p["max_hp"]
                p["phase"] = 2
                p["sub_phase"] = 1
                p["sanity"] = 0 
                _had_mask = rien_state.state(p).get("mask", False)
                rien_state.enter_phase2(p)   # Fortuna +10, Shin (心), Mặt Nạ -> Sizzling Wound, Device = Warning
                logs.append("☄️ Karmic Consequence chuyển thành [Fortuna] (+10)" + (", Rien's Mask hoá Sizzling Wound" if _had_mask else "")
                            + ", nhận **Shin (心) - Rien**.")
                logs.append(f"🔥 **{p['name']}** gục ngã... nhưng vết thương rực sáng (Sizzling Wound)! Hắn tháo mặt nạ và tiến vào Phase 2 với {p['max_hp']} HP!")
                return p["identity"].phase2_image_urls.get("transition")
            elif p["hp"] <= 0 and p.get("phase", 1) == 2 and p.get("sub_phase", 1) == 1:
                p["hp"] = p["max_hp"]
                p["sub_phase"] = 2
                logs.append(f"🔥 **{p['name']}** gục ngã lần nữa... nhưng ý chí The Index chưa cho phép hắn dừng lại! Hắn kích hoạt Indulgence in Prescripts, HỒI ĐẦY {p['max_hp']} HP và tiến vào Phase 2-2!")
                # SỬA (2026-07-17): trước đây trả nhầm "idle_sub2" (dáng đứng persistent, dùng
                # cho embed trạng thái "Phase 2-2" khi gõ /id) cho CẢ ảnh embed "Kết Quả" của
                # khoảnh khắc vừa gục ngã/chuyển pha -> gây lẫn 2 khái niệm ảnh khác nhau. Đổi
                # về đúng "transition" (dùng CHUNG GIF biến hình với bước Phase 1 -> Phase 2 ở
                # nhánh trên, do KHÔNG có asset "transition" riêng cho bước 2 -> 2-2) để khớp
                # đúng ngữ cảnh "vừa chuyển pha", KHÔNG phải "đang đứng yên ở Phase 2-2".
                return p["identity"].phase2_image_urls.get("transition")
        return None

    def apply_afk_ai(self) -> list:
        current_time = time.time()
        logs = []
        for uid, p in self.players.items():
            if p["hp"] <= 0:
                continue
            if not p.get("is_afk") and current_time - p.get("last_active", current_time) >= 300:
                p["is_afk"] = True
                logs.append({"type": "afk_warning", "uid": uid, "name": p["name"]})

            if p.get("is_afk"):
                if p["action"] is None and p["hp"] > 0:
                    choices = ["attack", "attack", "block", "evade"]
                    if p.get("clash_cooldown", 0) == 0:
                        choices.extend(["clash", "clash"])
                    choice = random.choice(choices)
                    
                    if choice in ["attack", "clash"]:
                        dmg = random.randint(*get_atk_range(p["identity"], ranged=p.get("ranged_form", False)))
                        p["action"] = {"type": choice, "value": dmg}
                        if choice == "clash":
                            p["clash_cooldown"] = 2
                    elif choice == "block":
                        blk = random.randint(*get_def_range(p["identity"]))
                        p["action"] = {"type": "block", "value": blk}
                    else:
                        p["action"] = {"type": "evade", "value": None}
                    self.add_dice()
        return logs

    def _attack_image(self, user_id, is_focus=False):
        player = self.players[user_id]
        if player.get("corroded"):
            sprites = get_corrosion_sprites(player["identity_key"])
            if sprites:
                if is_focus and sprites.get("focus"): return sprites["focus"]
                if sprites.get("attack"): return sprites["attack"]

        # 🌀☣️ RYŌSHŪ (HoS) — Attack/Focus/Clash dùng CHUNG 1 ảnh mới sau khi /ego (xem
        # roll_ego() nơi 2 cờ này được set) — Ăn Mòn LUÔN ưu tiên đè lên Thức Tỉnh.
        if player["identity_key"] == RYOSHU_BLADE_KEY:
            if player.get("ryoshu_corroded_visual"):
                return assets.ID_RYOSHU_BLADE_CORROSION_ATK
            if player.get("ryoshu_awakened"):
                return assets.ID_RYOSHU_BLADE_AWAKENED_ATK

        if player.get("phase", 1) == 2 and player["identity_key"] == "the index nursefather - rien":
            # Trước bản fix này, is_focus bị BỎ QUA hoàn toàn ở Phase 2 -> /focus lúc
            # Rien đã chuyển Phase 2 luôn hiện ảnh "attack" thường thay vì ảnh Tụ Lực
            # riêng. Giờ ưu tiên "focus" nếu có, fallback về "attack" nếu thiếu.
            urls = player["identity"].phase2_image_urls
            if is_focus and urls.get("focus"):
                return urls["focus"]
            return urls.get("attack")

        # 🔥 MORTENAX BLADE — "Blazing Flames" (mortenax.is_transformed(), bật qua /ego
        # "Fornax Ex Corpore") — mirror ĐÚNG cách Rien đổi ảnh ở Phase 2 phía trên, chỉ
        # khác điều kiện kích hoạt (cờ mortenax_transformed thay vì player["phase"]==2,
        # xem core/mortenax.py::is_transformed()). Ưu tiên "focus" nếu có khi is_focus,
        # fallback "attack" nếu thiếu — an toàn nếu Admin chưa kịp điền đủ 2 ảnh.
        if player["identity_key"] == MORTENAX_KEY and mortenax.is_transformed(player):
            urls = player["identity"].phase2_image_urls
            if is_focus and urls.get("focus"):
                return urls["focus"]
            if urls.get("attack"):
                return urls["attack"]

        if player.get("ranged_form") and player["identity"].has_ranged_form:
            identity = player["identity"]
            return identity.ranged_secondary_attack_image_url if is_focus else identity.ranged_attack_image_url

        if player["identity_key"] == ANGELICA_KEY and player.get("masked"):
            # Lúc Đeo Mặt Nạ: Attack/Clash random qua lại giữa ĐÚNG 2 ảnh masked riêng
            # (KHÔNG còn gộp chung với ID_ANGELICA_ATK/ID_ANGELICA_FOCUS bản thường như
            # trước), Focus dùng 1 ảnh masked riêng khác, không random.
            if is_focus:
                return assets.ID_ANGELICA_FOCUS_MASKED
            return random.choice([assets.ID_ANGELICA_ATK_MASKED_1, assets.ID_ANGELICA_ATK_MASKED_2])

        return player["identity"].secondary_attack_image_url if is_focus else player["identity"].attack_image_url

    def _skill_image(self, user_id, action):
        player = self.players[user_id]
        key = player["identity_key"]
        if action.get("is_corrosion_skill"):
            img = get_corrosion_skill_image_for(key, action.get("skill_name", ""))
            if img: return img
            img = get_corrosion_skill_image(key)
            if img: return img
        if action.get("hardblood_image_url"):
            return action["hardblood_image_url"]
        if action.get("bloodied_hand_image_url"):
            return action["bloodied_hand_image_url"]
        if player.get("masked"):
            img = get_masked_skill_image(key, action.get("skill_name", ""))
            if img: return img
        img = get_skill_image(key, action.get("skill_name", ""))
        if img: return img
        return self._attack_image(user_id)

    def _evade_image(self, user_id):
        player = self.players[user_id]
        if player.get("corroded"):
            sprites = get_corrosion_sprites(player["identity_key"])
            if sprites and sprites.get("evade"): return sprites["evade"]

        # 🌀☣️ RYŌSHŪ (HoS) — CHỈ bản Ăn Mòn đổi ảnh Evade (Thức Tỉnh thường giữ nguyên
        # ảnh gốc theo yêu cầu).
        if player["identity_key"] == RYOSHU_BLADE_KEY and player.get("ryoshu_corroded_visual"):
            return assets.ID_RYOSHU_BLADE_CORROSION_EVD

        if player.get("phase", 1) == 2 and player["identity_key"] == "the index nursefather - rien":
            return player["identity"].phase2_image_urls.get("evade")

        if player.get("ranged_form") and player["identity"].has_ranged_form:
            return player["identity"].ranged_evade_image_url

        if player["identity_key"] == ANGELICA_KEY and player.get("masked"):
            return assets.ID_ANGELICA_EVD_MASKED

        return player["identity"].evade_image_url

    def _block_image(self, user_id):
        player = self.players[user_id]
        if player.get("corroded"):
            sprites = get_corrosion_sprites(player["identity_key"])
            if sprites and sprites.get("block"): return sprites["block"]

        # 🌀☣️ RYŌSHŪ (HoS) — CHỈ bản Ăn Mòn đổi ảnh Block (Thức Tỉnh thường giữ nguyên
        # ảnh gốc theo yêu cầu).
        if player["identity_key"] == RYOSHU_BLADE_KEY and player.get("ryoshu_corroded_visual"):
            return assets.ID_RYOSHU_BLADE_CORROSION_BLK

        if player.get("phase", 1) == 2 and player["identity_key"] == "the index nursefather - rien":
            return player["identity"].phase2_image_urls.get("block")

        if player.get("ranged_form") and player["identity"].has_ranged_form:
            return player["identity"].ranged_block_image_url

        if player["identity_key"] == ANGELICA_KEY and player.get("masked"):
            return assets.ID_ANGELICA_BLK_MASKED

        return player["identity"].block_image_url

    def is_tank_locked(self, user_id) -> bool:
        """True nếu player này đang ở trạng thái 'Phòng Thủ Tuyệt Đối' (HIỆN chỉ
        Angelica) — cogs/combat.py dùng để CHẶN /attack, /focus, /clash, /skill,
        /ego, /evade và chỉ cho phép /block."""
        return self.players[user_id].get("angelica_tank_lockdown", False)

    def opponent_id(self, user_id):
        """1vs1 (self.is_squad_mode=False, mọi trận /fight, World PvP, World Corrosion
        1 Fixer): giữ NGUYÊN hành vi cũ 100% — trả về người còn lại trong self.players.

        Squad mode: Fixer LUÔN resolve về self.corrupted_id (chỉ có 1 thực thể Ăn Mòn
        để nhắm, không cần chọn). self.corrupted_id trả về Fixer đang bị NÓ chủ động
        nhắm (self.squad_target_overrides, do roll_attack/skill/ego/focus của chính nó
        set — xem __init__) nếu Fixer đó còn sống, hoặc tự rơi về Fixer CÒN SỐNG đầu
        tiên trong self.fixer_ids nếu chưa set/đã hết hạn/mục tiêu cũ đã gục — KHÔNG bao
        giờ trả về None miễn còn ít nhất 1 Fixer sống (nơi gọi vẫn nên tự kiểm tra None
        cho trường hợp cả đội đã gục, dù is_defeated() lẽ ra đã kết thúc trận trước đó)."""
        if self.is_squad_mode:
            if user_id != self.corrupted_id:
                return self.corrupted_id
            # 🩸👁️ Mortenax Blade — "FACE ME" (khiêu khích) ép thực thể Ăn Mòn PHẢI nhắm
            # vào ĐÚNG Fixer đang bật cờ mortenax_face_me_active (xem core/mortenax.py::
            # activate_face_me()), ƯU TIÊN CAO HƠN cả squad_target_overrides lẫn "HP thấp
            # nhất" bên dưới — chỉ cần Fixer đó còn sống. Nhiều Fixer cùng bật cờ (hiếm)
            # -> lấy người ĐẦU TIÊN gặp trong self.fixer_ids (thứ tự ổn định).
            taunt_id = next(
                (fid for fid in self.fixer_ids
                 if self.players[fid]["hp"] > 0 and self.players[fid].get("mortenax_face_me_active")),
                None,
            )
            if taunt_id is not None:
                return taunt_id
            override = self.squad_target_overrides.get(self.corrupted_id)
            if override is not None and override in self.fixer_ids and self.players[override]["hp"] > 0:
                return override
            # Chưa (hoặc không còn) override hợp lệ -> tự nhắm Fixer HP THẤP NHẤT còn
            # sống trong self.fixer_ids (mirror đúng cách Phần Thân AI chọn mục tiêu qua
            # corrosion_body_parts.pick_lowest_hp_target()) — combat.py KHÔNG cần dựng
            # thêm UI chọn mục tiêu riêng cho thực thể Ăn Mòn ở bản v1 này.
            alive = [
                {"id": fid, "hp": self.players[fid]["hp"]}
                for fid in self.fixer_ids if self.players[fid]["hp"] > 0
            ]
            picked = corrosion_body_parts.pick_lowest_hp_target(alive)
            if picked is not None:
                return picked["id"]
            return self.fixer_ids[0] if self.fixer_ids else None
        return next(uid for uid in self.players if uid != user_id)

    def _mortenax_infinite_fury_redirect_squad(self, attacker_id, target_id):
        """"Infinite Fury" (core/mortenax.py) cho Squad Battle (World Corrosion, N
        Fixer vs 1 thực thể Ăn Mòn) — mirror ĐÚNG core/dungeon_battle.py::
        _mortenax_infinite_fury_redirect(). CHỈ áp dụng khi `attacker_id` chính là
        self.corrupted_id (đòn đang nhắm 1 Fixer đồng đội, KHÔNG áp dụng chiều ngược
        lại — Fixer đánh Corrupted không cần "bảo vệ đồng đội"). Nếu có 1 Fixer KHÁC
        `target_id`, còn sống, đang mặc Mortenax Blade + Blazing Flames trong
        self.fixer_ids -> 50% đổi mục tiêu đòn này sang chính Mortenax Blade đó.

        An toàn 100% (trả nguyên `target_id`) nếu KHÔNG phải Squad Battle, `target_id`
        là None, hoặc không có Mortenax Blade nào đủ điều kiện/roll trượt 50%."""
        if not self.is_squad_mode or attacker_id != self.corrupted_id or target_id is None:
            return target_id
        target_player = self.players.get(target_id)
        if target_player is None:
            return target_id
        for fid in self.fixer_ids:
            if fid == target_id or self.players[fid]["hp"] <= 0:
                continue
            p = self.players[fid]
            if not mortenax.is_mortenax(p, key_field="identity_key"):
                continue
            if mortenax.maybe_redirect_infinite_fury(target_player, p, target_is_ally=True):
                return fid
        return target_id

    def opponents_of(self, user_id) -> list:
        """Danh sách TOÀN BỘ đối phương của `user_id` — 1vs1 luôn là list 1 phần tử
        (=[opponent_id(user_id)], tương thích ngược). Squad mode: Fixer chỉ có 1 đối
        phương (thực thể Ăn Mòn); thực thể Ăn Mòn có TOÀN BỘ Fixer còn sống trong
        self.fixer_ids làm đối phương — dùng ở cogs/combat.py để CHẶN 2 Fixer cùng
        Squad lỡ tay `/clash` nhắm nhau (không nằm trong danh sách đối phương của nhau)."""
        if self.is_squad_mode:
            if user_id == self.corrupted_id:
                return [fid for fid in self.fixer_ids if self.players[fid]["hp"] > 0]
            return [self.corrupted_id]
        return [self.opponent_id(user_id)]

    def _sanity_disabled(self, user_id) -> bool:
        """True nếu `user_id` là thực thể Ăn Mòn THẬT (World Corrosion, đã bỏ hẳn Sanity
        — xem self.sanity_disabled_uids, gán qua tham số `sanity_disabled` ở __init__).
        Dùng ở MỌI điểm gate theo Sanity (EGO/Distortion trigger, khoá Skill, Evade) để
        bỏ qua gate đó CHỈ CHO đúng người này — người khác (Fixer thường, kể cả đang
        "corroded" tạm thời giữa trận) không bị ảnh hưởng."""
        return user_id in self.sanity_disabled_uids

    def _evade_chance(self, user_id) -> float:
        """Tỉ lệ Né (Evade) CỦA `user_id` — CỐ ĐỊNH 50% nếu `_sanity_disabled(user_id)`
        (đã chốt thiết kế "evade cố định 50/50", KHÔNG còn dao động theo Sanity), ngược
        lại giữ nguyên get_evade_chance(sanity) như cũ (20%-80% theo Sanity thật)."""
        if self._sanity_disabled(user_id):
            return 0.5
        return get_evade_chance(self.players[user_id]["sanity"])

    def both_ready(self) -> bool:
        if self.bonus_turn_queue:
            return self.players[self.bonus_turn_queue[0]]["action"] is not None
        if self.is_squad_mode:
            # 🎰 CHECKPOINT 6 — sẵn sàng resolve 1 "vòng Ô" ngay khi MỌI người CÒN SỐNG
            # (không is_defeated()) đã HOẶC nộp action cho vòng này, HOẶC đã dùng hết Ô
            # của họ trong turn (không còn gì để nộp thêm). `any_submitted` đảm bảo
            # KHÔNG bao giờ True lúc CHƯA ai gõ gì. Khi combat.py CHƯA gọi use_slot()
            # cho Squad Mode (trước khi Checkpoint 7 wiring), slots_remaining() không
            # bao giờ tự về 0 -> điều kiện "hết Ô" không bao giờ đúng -> hành vi giữ
            # NGUYÊN 100% như bản gốc (chỉ True khi TẤT CẢ đã nộp action, y hệt trước).
            living_ids = [
                uid for uid, p in self.players.items()
                if not corrosion_body_parts.is_defeated(p)
            ]
            if not living_ids:
                return False
            all_done = all(
                self.players[uid]["action"] is not None or self.slots_remaining(uid) <= 0
                for uid in living_ids
            )
            any_submitted = any(self.players[uid]["action"] is not None for uid in living_ids)
            return all_done and any_submitted
        if self.slots_enabled:
            # 🎰 CHECKPOINT 5c — 1v1 CÓ Ô Hành Động: sẵn sàng resolve 1 "vòng" NGAY khi
            # (a) CẢ 2 đã nộp action cho vòng này, HOẶC (b) 1 bên đã nộp VÀ bên kia đã
            # dùng HẾT Ô của họ trong turn này (không còn gì để nộp thêm nữa -> vòng đó
            # tự động thành One-Sided cho bên vừa nộp, KHÔNG cần đợi). `any_submitted`
            # đảm bảo KHÔNG bao giờ True lúc CHƯA ai gõ gì (Turn 1 luôn cấp >=1 Ô mỗi
            # bên nên cả 2 luôn bắt đầu ở trạng thái "chưa xong").
            ids = list(self.players.keys())
            if len(ids) != 2:
                return all(p["action"] is not None for p in self.players.values())
            a, b = ids
            a_done = self.players[a]["action"] is not None or self.slots_remaining(a) <= 0
            b_done = self.players[b]["action"] is not None or self.slots_remaining(b) <= 0
            any_submitted = self.players[a]["action"] is not None or self.players[b]["action"] is not None
            return a_done and b_done and any_submitted
        return all(p["action"] is not None for p in self.players.values())

    def reset_actions(self):
        for uid, p in self.players.items():
            for skill_name in list(p["skill_cooldowns"].keys()):
                if p["skill_cooldowns"][skill_name] > 0: p["skill_cooldowns"][skill_name] -= 1
            if p["focus_cooldown"] > 0: p["focus_cooldown"] -= 1
            if p.get("clash_cooldown", 0) > 0: p["clash_cooldown"] -= 1
            if p.get("ego_cooldown", 0) > 0: p["ego_cooldown"] -= 1
            if p.get("mortenax_ego2_cooldown", 0) > 0: p["mortenax_ego2_cooldown"] -= 1
            if p["ego_turns_remaining"] > 0:
                p["ego_turns_remaining"] -= 1
                if p["ego_turns_remaining"] == 0: p["ego_awakened"] = False

            decay_hardblood(p, p["identity_key"])
            decay_poise_turn_end(p, p["identity_key"])
            if p.get("identity_key") == rodion.RODION_KEY:
                rodion.turn_end(p)  # 🕷️ Rodion — Reload / Disposal lên Dashboard sau Overheat.
            reset_dsb_turn_gain(p)  # 🗡️ DSB — reset bộ đếm "trong lượt", KHÔNG đụng tổng Stack.

            if p["stagger_turns"] > 0:
                p["stagger_turns"] -= 1
                p["action"] = {"type": "stagger_skip", "value": None}
            else:
                p["action"] = None

    def turn_label(self) -> str:
        if self.bonus_turn_queue: return f"⚡ Lượt Tốc Độ (còn {len(self.bonus_turn_queue)} người chờ)"
        return f"Turn {self.turn}"

    def is_action_blocked(self, user_id) -> bool:
        if self.bonus_turn_queue: return user_id != self.bonus_turn_queue[0]
        if self.creator_id is None or user_id == self.creator_id: return False
        return self.players[self.creator_id]["action"] is None

    def add_dice(self):
        if self.creator_id is not None and self.dice_count < self.max_dice: self.dice_count += 1

    def _apply_dice_finisher(self, outcome: dict):
        if self.creator_id is None or self.dice_finisher_used: return
        if self.dice_count < self.max_dice: return
        if outcome["winner_id"] is not None: return

        self.dice_finisher_used = True
        target_id = self.opponent_id(self.creator_id)
        creator_name, target_name = self.players[self.creator_id]["name"], self.players[target_id]["name"]
        self.players[target_id]["hp"] = max(0, self.players[target_id]["hp"] - DICE_FINISHER_DAMAGE)
        outcome["logs"].append(f"💀 **Xúc Sắc tối đa!** **{creator_name}** kết liễu **{target_name}** với **{DICE_FINISHER_DAMAGE}** DMG!")
        # is_defeated() thay vì hp<=0 thuần — nếu target đang mang Phần Thân còn sống,
        # đòn này chỉ vừa cạn phần LÕI, chưa chắc đã "chết" (xem quy tắc 5,
        # core/corrosion_body_parts.py).
        if corrosion_body_parts.is_defeated(self.players[target_id]): outcome["winner_id"] = self.creator_id

    def _roll_corrosion_action_outcome(self, user_id) -> dict:
        """Bảng xác suất GỘP CHUNG (CORROSION_ACTION_MISFIRE_CHANCE +
        CORROSION_ACTION_EGO_PROC_CHANCE) cho attack/focus/clash lúc ĐANG Ăn Mòn, áp
        dụng cho PvP 1vs1. Trả về {"outcome": "normal"|"misfire"|"ego_proc",
        "target_id": target_id_cuối_cùng}."""
        player = self.players[user_id]
        opp_id = self.opponent_id(user_id)
        if not player.get("corroded"):
            return {"outcome": "normal", "target_id": opp_id}

        roll = random.random()
        if roll < CORROSION_ACTION_MISFIRE_CHANCE:
            # Không có đồng đội thật trong PvP 1vs1 -> "lệch mục tiêu" nghĩa là tự
            # đánh trúng chính mình.
            return {"outcome": "misfire", "target_id": user_id}

        if roll < CORROSION_ACTION_MISFIRE_CHANCE + CORROSION_ACTION_EGO_PROC_CHANCE:
            ego_type = get_ego_skill(player["identity_key"]).get("type", "sử dụng")
            if not is_state_ego(ego_type):
                return {"outcome": "ego_proc", "target_id": random.choice([user_id, opp_id])}
            # ID sở hữu E.G.O dạng Trạng Thái (Manifest) không có sát thương Burst để
            # proc -> hạ cấp xuống Lệch Mục Tiêu (tự đánh trúng chính mình).
            return {"outcome": "misfire", "target_id": user_id}

        return {"outcome": "normal", "target_id": opp_id}

    def _build_corrosion_ego_proc_action(self, user_id, target_id) -> dict:
        """Dựng action EGO Ăn Mòn TỰ ĐỘNG proc ra từ attack/focus/clash — dùng ĐÚNG công
        thức sát thương + hệ số Ăn Mòn (x1.5, EGO_CORROSION_MULTIPLIER) như roll_ego()
        lúc kích hoạt lần đầu, nhưng KHÔNG tốn Sanity, KHÔNG cộng ego_cooldown — đây là
        hên xui của 1 đòn thường, không phải người chơi chủ động bấm /ego."""
        player = self.players[user_id]
        ego = get_ego_skill(player["identity_key"])
        dmg = sum(random.randint(ego["min"], ego["max"]) for _hit in roll_coin_hits(ego["dice"]) if _hit)  # 🎯 Coin Hit 90%.
        dmg = int(dmg * EGO_CORROSION_MULTIPLIER)
        return {
            "type": "ego",
            "value": dmg,
            "ego_name": ego["name"],
            "target_id": target_id,
            "is_corrosion": True,
            "is_ego_proc": True,
            "ego_type": ego.get("type", "sử dụng"),
            "ego_image_url": ego.get("image_url"),
        }

    def _deal_damage(self, uid: int, dmg: int, target_part: int | None = None, logs: list | None = None,
                      is_skill_type: bool = False, karma_sources: int = 1) -> None:
        """Trừ `dmg` vào ĐÚNG chỗ của self.players[uid] — Phần Thân (nếu người đó CÓ
        Phần Thân — core/corrosion_body_parts.py::has_parts() — VÀ `target_part` hợp lệ
        & còn sống) hoặc thân chính như cũ (mọi trận KHÔNG có Phần Thân đi thẳng nhánh
        này, hành vi giữ nguyên 100%). Tự thêm 1 dòng log vào `logs` (nếu có truyền) khi
        trúng Phần Thân — KHÔNG thêm gì khi trúng thân chính, log gốc do nơi gọi tự viết
        như trước, không đổi hành vi cũ.

        `is_skill_type`: True nếu đòn tới là Skill/EGO — CÓ thể bị Block của CHÍNH Phần
        Thân đó cản (nếu Phần Thân đang ở trạng thái Block lượt này, xem
        core/corrosion_body_parts.py::resolve_part_defense()). Mặc định False để tương
        thích ngược 100% với MỌI lời gọi _deal_damage() cũ chưa biết về Block Phần Thân
        (Đánh Thường không bao giờ bị Block cản, đúng luật hiện có).

        `karma_sources`: số NGUỒN sát thương KHÁC NHAU đã bị gộp chung vào `dmg` trước
        khi gọi hàm này — mặc định 1, ĐÚNG cho 1v1 PvP (`/fight`, luôn đúng 1 đối thủ =
        1 nguồn/lần gọi) và mọi lời gọi lẻ khác (đòn phụ Karma-trigger, Unbreakable
        Clash-loss...). Squad Battle (World Corrosion, N Fixer vs 1) CỘNG DỒN sát
        thương của NHIỀU Fixer khác nhau vào cùng 1 `damage_to_deal[opp_id]` TRƯỚC khi
        gọi _deal_damage() đúng 1 lần cho target đó (xem vòng lặp resolve turn Squad
        Mode) — nếu không truyền đúng số Fixer đã đánh trúng ở đây, Mortenax Blade làm
        Corrupted bị nhiều Fixer đồng thời đánh trúng trong 1 lượt sẽ chỉ tích +1 Karma
        thay vì +N, SAI với đúng tinh thần "1 nguồn sát thương = 1 Karma" áp dụng nhất
        quán ở Dungeon (core/mortenax.py::apply_player_hit())."""
        self._rien_note_damage(uid, dmg)   # Rien trúng/hạ đối thủ -> điều kiện Prescript: [Device]
        player = self.players[uid]
        if not corrosion_body_parts.has_parts(player):
            hp_before = player["hp"]
            hp_after_raw = hp_before - dmg
            hp_final, absorbed = mortenax.maybe_absorb_lethal(player, hp_before, hp_after_raw)
            player["hp"] = hp_final
            hp_lost = max(0, hp_before - player["hp"])
            mortenax.add_bloodfire(player, hp_lost)
            mortenax.gain_karma(player, karma_sources)  # Squad: +N theo số Fixer đã
            # gộp sát thương vào lượt trừ HP này; PvP/lời gọi lẻ khác: mặc định +1.
            if absorbed and logs is not None:
                if hp_final == mortenax.TRANSFORM_REVERT_HP and not player.get("mortenax_transformed"):
                    logs.append(f"🔥 **{player['name']}** thoát dạng Blazing Flames, hồi về **{hp_final} HP** cố định!")
                elif hp_final == 1:
                    logs.append(f"🩸 **Huyết Hỏa** của **{player['name']}** tiêu sạch để giữ mạng ở **1 HP**!")
            return
        result = corrosion_body_parts.apply_damage(player, dmg, target_part, is_skill_type=is_skill_type)
        if result["hit"] == "part" and logs is not None:
            if result["blocked"]:
                logs.append(f"🛡️ **{result['part_name']}** của **{player['name']}** ĐỠ THÀNH CÔNG, không nhận sát thương!")
            else:
                destroyed = " 💥 **PHẦN THÂN BỊ PHÁ HUỶ!**" if result["part_destroyed"] else ""
                logs.append(f"🦾 Đòn đánh trúng **{result['part_name']}** của **{player['name']}**, gây **{result['damage_dealt']}** sát thương!{destroyed}")

    def _roll_corrosion_parts_ai(self, p_ids: list, logs: list) -> list:
        """Roll hành động (Attack/Skill/Block) cho MỌI Phần Thân còn sống của MỌI player
        có Phần Thân (core/corrosion_body_parts.py::has_parts()) — gọi ĐÚNG 1 LẦN Ở ĐẦU
        resolve_turn(), TRƯỚC khi tính sát thương chính (Clash/Đánh Đơn Phương), để nếu
        AI chọn Block, block_value đã sẵn sàng kịp đỡ đòn Skill/EGO đối thủ nhắm vào
        Phần Thân đó NGAY TRONG lượt này (xem corrosion_body_parts.resolve_part_defense(),
        được _deal_damage() gọi ở phần xử lý sát thương chính bên dưới).

        Trả về list các tuple `(uid, opp_id, part, action)` CHỈ gồm action "attack"/
        "skill" (Block đã tự lưu block_value vào part, xử lý xong ngay tại đây, KHÔNG
        cần trả ra ngoài) — nơi gọi (resolve_turn()) dùng list này để
        _apply_corrosion_parts_actions() SAU KHI sát thương chính của lượt đã xử lý
        xong, coi như 1 "đợt tấn công phụ" riêng của Phần Thân.

        Chỉ hỗ trợ ĐÚNG 2 người (1v1, kiến trúc Battle hiện tại) — `targets` truyền cho
        roll_part_ai_action() luôn là list 1 phần tử (đối thủ duy nhất). Mở rộng lên
        nhiều Fixer/nhiều mục tiêu (Hội đồng) sẽ cần sửa lại chỗ này khi Battle hỗ trợ
        nhiều hơn 2 người tham chiến."""
        pending: list = []
        for uid in p_ids:
            player = self.players[uid]
            if not corrosion_body_parts.has_parts(player):
                continue
            opp_id = self.opponent_id(uid)

            corrosion_body_parts.clear_part_round_blocks(player)
            low_hp_mode = corrosion_body_parts.is_self_preservation_mode(
                player, CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT
            )
            atk_min, atk_max = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
            def_min, def_max = get_def_range(player["identity"])
            block_dice_cap = self.block_dice_caps.get(uid, 1)
            # 👥 Squad mode: Phần Thân của thực thể Ăn Mòn cân nhắc TOÀN BỘ Fixer còn
            # sống (roll_part_ai_action() tự chọn HP thấp nhất trong danh sách này qua
            # pick_lowest_hp_target()) thay vì chỉ 1 đối thủ cố định — 1vs1 giữ nguyên
            # behavior cũ (list đúng 1 phần tử).
            if self.is_squad_mode and uid == self.corrupted_id:
                targets = [
                    {"id": fid, "hp": corrosion_body_parts.total_hp(self.players[fid])}
                    for fid in self.fixer_ids if self.players[fid]["hp"] > 0
                ]
            else:
                targets = [{"id": opp_id, "hp": corrosion_body_parts.total_hp(self.players[opp_id])}]

            for part in player["body_parts"].values():
                if part["hp"] <= 0:
                    continue
                action = corrosion_body_parts.roll_part_ai_action(
                    part, targets, atk_min, atk_max, block_dice_cap, def_min, def_max, low_hp_mode
                )
                if action is None:
                    continue
                if action["type"] == "block":
                    logs.append(f"🛡️ **{part['name']}** của **{player['name']}** vào thế phòng thủ (Block {action['value']}).")
                else:
                    pending.append((uid, opp_id, part, action))
        return pending

    def _apply_corrosion_parts_actions(self, pending: list, logs: list) -> None:
        """Áp dụng thật các đòn Attack/Skill do AI Phần Thân tự tung ra (kết quả
        _roll_corrosion_parts_ai()) — 1 ĐỢT TẤN CÔNG PHỤ, tách biệt hoàn toàn với sát
        thương chính của lượt (core-vs-core), gọi SAU KHI sát thương chính đã xử lý
        xong. Đòn của Phần Thân VẪN tôn trọng Né (Evade)/Block CỦA CHÍNH đối thủ đang bị
        nhắm (đã chốt thiết kế "vẫn tôn trọng Evade/Block của Fixer") — dùng lại ĐÚNG
        `opponent["action"]` của lượt này (cùng 1 lựa chọn Evade/Block/Attack.. họ đã
        chọn cho core, KHÔNG có lựa chọn riêng để né/đỡ riêng từng Phần Thân).

        ⚠️ ĐƠN GIẢN HOÁ có chủ đích so với sát thương chính (bản V1, có thể mở rộng
        sau): KHÔNG áp dụng Counter Coin/Manifest Counter/Stagger x2/Burn/Bloodied Hand/
        status_kit hooks cho đòn của Phần Thân — Phần Thân không mang Coin Type, và các
        hiệu ứng đó gắn với đúng 1 lần dùng Skill THẬT của người chơi, không hợp để lặp
        lại cho 1 "bản sao nhãn" Skill mà Phần Thân mượn tên. Đòn Phần Thân CHỈ tính:
        Kháng Sát Thương (Slash/Pierce/Blunt) + Fragile + Né/Block thô của đối thủ."""
        for uid, opp_id, part, action in pending:
            if part["hp"] <= 0:
                continue  # Phần Thân này lỡ bị hạ bởi sát thương chính (đợt trước) trong CHÍNH lượt này.
            # 👥 Squad mode: action["target_id"] (do roll_part_ai_action() chọn qua
            # pick_lowest_hp_target() trong TOÀN BỘ Fixer còn sống) mới là mục tiêu THẬT
            # — opp_id (từ _roll_corrosion_parts_ai(), chỉ để fallback) có thể KHÁC Fixer
            # thật sự bị nhắm. 1vs1 luôn trùng nhau (chỉ 1 đối thủ), hành vi không đổi.
            opp_id = action.get("target_id", opp_id)
            player, opponent = self.players[uid], self.players[opp_id]
            if opponent["hp"] <= 0 or corrosion_body_parts.is_defeated(opponent):
                continue

            is_skill_type = action["type"] == "skill"
            resist_action = (
                {"type": "skill", "skill_name": action.get("skill_name", "")}
                if is_skill_type else {"type": "attack"}
            )
            dmg = self._apply_resist_to_damage(uid, opp_id, action["value"], resist_action)
            dmg = round(dmg * incoming_damage_multiplier(ensure_status(opponent)))

            part_label = f"**{part['name']}** của **{player['name']}**"
            skill_label = f" dùng **{action['skill_name']}**" if is_skill_type else " tấn công"
            opp_action = opponent.get("action") or {"type": "attack"}

            if opp_action["type"] == "evade":
                if random.random() < self._evade_chance(opp_id):
                    logs.append(f"💨 **{opponent['name']}** đã né thành công đòn của {part_label}!")
                    continue
                logs.append(f"🦾 {part_label}{skill_label} trúng **{opponent['name']}**, gây **{dmg}** sát thương.")
                self._deal_damage(opp_id, dmg, action.get("target_part"), logs, is_skill_type=is_skill_type)
            elif opp_action["type"] == "block" and is_skill_type:
                block_val = opp_action.get("value", 0)
                block_bypassed = (
                    corrosion_body_parts.has_parts(opponent)
                    and opponent.get("global_stagger_triggered", False)
                )
                if not block_bypassed and block_val >= dmg:
                    logs.append(f"🛡️ **{opponent['name']}** đã ĐỠ THÀNH CÔNG đòn của {part_label} (Block {block_val} >= {dmg})!")
                else:
                    logs.append(f"🦾 {part_label}{skill_label} xuyên qua Block, gây **{dmg}** sát thương cho **{opponent['name']}**.")
                    self._deal_damage(opp_id, dmg, action.get("target_part"), logs, is_skill_type=is_skill_type)
            else:
                # Đối thủ chọn Attack/Skill/EGO/Clash/Focus (không phải Evade, hoặc Block
                # nhưng đòn tới là Đánh Thường — không có gì cản, xem luật "Block chỉ đỡ
                # Skill") -> Phần Thân trúng thẳng, không có gì để so kèo thêm.
                logs.append(f"🦾 {part_label}{skill_label} trúng **{opponent['name']}**, gây **{dmg}** sát thương.")
                self._deal_damage(opp_id, dmg, action.get("target_part"), logs, is_skill_type=is_skill_type)

    def _apply_resist_to_damage(self, dealer_id, target_id, dmg: int, action: dict | None = None) -> int:
        """Nhân `dmg` sắp gây lên `target_id` với hệ số Kháng Sát Thương ĐÚNG THEO
        damage_type THẬT của đòn `dealer_id` đang dùng (Slash/Pierce/Blunt — xem
        core/damage_types.py::get_resist_multiplier_for_action(), tra thẳng dòng
        resist tương ứng của target_id thay vì lấy trung bình cộng cả 3 dòng như
        get_resist_multiplier() cũ). `action` là action dict của CHÍNH `dealer_id`
        (act1/act2/action["type"]=="skill"/"ego"/...) — bỏ trống (None) coi như 1 đòn
        Đánh Thường (VD Manifest Counter, chưa dựng action dict riêng). Dùng ở MỌI
        điểm gây sát thương trực tiếp giữa 2 người chơi (Attack/Skill/EGO thường,
        Clash, Stagger, Lượt Tốc Độ) — KHÔNG áp dụng cho DoT (Bỏng/Chảy Máu, coi là
        dây dưa/rỉ máu chứ không phải 1 "đòn tấn công" trực diện) hay Xúc Sắc Tối
        Thượng (DICE_FINISHER_DAMAGE, cố ý là đòn kết liễu không thể kháng)."""
        if dmg <= 0:
            return dmg
        dealer = self.players[dealer_id]
        target = self.players[target_id]
        target_identity = target["identity"]
        act = action if action is not None else {"type": "attack"}
        mult = get_resist_multiplier_for_action(
            target_identity, dealer["identity_key"], act, ranged=dealer.get("ranged_form", False)
        )
        # 📐 Wiki Damage Formula: kháng KHÔNG nhân thẳng mà cộng vào static modifier —
        # >=1: +(x-1); <1: +(x-1)/2 (Slash 0.8x chỉ giảm 10%); <0: -0.5.
        mult = 1 + clash_bridge.resist_modifier(mult)
        # 🕸️ RYŌSHŪ — Bladetrail [Afterimage]: `target` đang mang debuff (gắn bởi Skill
        # "Tripleslash", xem roll_skill()) -> +1%dmg Slash NHẬN VÀO/10 stack (trần +10%),
        # áp dụng cho ĐÒN SLASH của BẤT KỲ ai gây lên nó (không riêng Ryōshū) — nhân
        # THẲNG vào `mult` NGAY TẠI ĐÂY, điểm chèn DUY NHẤT dùng chung cho MỌI nhánh trừ
        # HP giữa 2 người chơi trong file này (Attack/Skill/EGO thường, Clash, Stagger,
        # Lượt Tốc Độ — xem docstring hàm), thay vì rải rác nhân thêm ở từng chỗ gọi.
        target_status_bt = ensure_status(target)
        if target_status_bt.get("bladetrail", 0) > 0 and get_damage_type_for_action(
            dealer.get("identity_key"), act, ranged=dealer.get("ranged_form", False)
        ) == DAMAGE_SLASH:
            mult *= get_bladetrail_dmg_multiplier(target_status_bt)
        result = max(0, round(dmg * mult))
        # 🩸 Mortenax Blade — Nhục Thân Bất Hoại + Blazing Flames, SAU Kháng/Bladetrail,
        # TRƯỚC khi trừ HP thật. No-op cho mọi id khác (apply_incoming_reduction() tự
        # kiểm tra is_mortenax()).
        result = mortenax.apply_incoming_reduction(target, result)
        return result

    # =================================================================
    # ⚔️🎲 CLASH ENGINE v2 — helper nối vào core/clash_engine.py
    # =================================================================
    def _clash_profile(self, uid, act: dict, *, is_block: bool = False, dice: int | None = None):
        """SkillProfile cho 1 action. Skill/Attack mang sẵn dmg_min/dmg_max (roll_skill/
        roll_attack ghi vào action); Block lấy khoảng DEF; EGO/khác không có khoảng -> coi
        `value` là sát thương cố định chia đều cho số xu (Coin Power 0)."""
        player = self.players[uid]
        name = act.get("skill_name") or act.get("ego_name") or ("Block" if is_block else "Đòn đánh")
        dtype = "slash"
        try:
            dtype = get_damage_type_for_action(player.get("identity_key"), act, ranged=player.get("ranged_form", False)) or "slash"
        except Exception:
            pass
        if is_block:
            lo, hi = get_def_range(player["identity"])
            n = dice or 1
            _g = get_guard_skill(player.get("identity_key"))  # Guard thật (VD Talisman 8/+8, 1 xu)
            if _g:
                name, n = _g["name"], _g["coins"]
                lo, hi = _g["base"], _g["base"] + _g["coin"] * _g["coins"]
        elif act.get("dmg_min") is not None:
            lo, hi = act["dmg_min"], act["dmg_max"]
            n = dice or act.get("dice") or 1
        elif act.get("type") in ("attack", "clash"):
            lo, hi = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
            n = dice or 1
        else:
            n = dice or act.get("dice") or 1
            per = max(1, int(act.get("value", 0) // max(1, n)))
            lo = hi = per
        prof = clash_bridge.make_profile(name, n, lo, hi, act.get("coin_types"), damage_type=str(dtype))
        if not is_block and act.get("type") == "skill":
            self._apply_skill_effects(uid, act, prof)
        from core import npc_profile as _npcp
        _npcp.apply_clash_profile(player, prof, is_defense=is_block)
        return prof

    def _apply_skill_effects(self, uid, act: dict, prof) -> None:
        """[On Use] của data/skill_effects.py: cộng Coin/Base/Final Power vào profile Clash và
        áp Poise/status. Chỉ chạy 1 lần/skill (_clash_profile chỉ gọi khi resolve thật)."""
        player = self.players[uid]
        self._rien_adjust_profile(uid, act, prof)
        effects = self._rien_fx(player, act.get("skill_name"),
                                get_card_skill_effects(player.get("identity_key"), act.get("skill_name") or ""))
        if not effects:
            return
        target = self.players[self.opponent_id(uid)]
        mods = _fire_skill_effects(
            "on_use", {"user": player, "target": target, "skill_name": act.get("skill_name")}, effects)
        prof.base_power += mods.base_power
        prof.coin_power += mods.coin_power
        prof.clash_power_bonus += mods.final_power
        if mods.logs:
            act.setdefault("effect_logs", []).extend(mods.logs)

    def _rien_ryoshu_gate(self, act: dict, owner: dict, opp: dict, opp_act: dict) -> bool:
        """True = đòn của Rien KHÔNG được ghép Clash: Furioso [Crescendo]/[Lacrimosa-Crescendo] (`only_ryoshu_ego_clash`) chỉ Clash được
        bởi E.G.O của Ryōshū; Remember This (`only_ryoshu_clash`) chỉ Ryōshū. Furioso-Replica không bị chặn."""
        name = (act or {}).get("skill_name")
        if owner.get("identity_key") != rien_kit.RIEN_KEY or name not in rien_kit.all_names():
            return False
        sk = rien_kit.skill(name)
        if sk.get("only_ryoshu_ego_clash"):
            return not (self._is_ryoshu(opp) and (opp_act or {}).get("type") == "ego")
        if sk.get("only_ryoshu_clash"):
            return not self._is_ryoshu(opp)
        return False

    @staticmethod
    def _is_ryoshu(p: dict) -> bool:
        n = str(getattr(p.get("identity"), "name", "") or "").lower()
        return "ryōshū" in n or "ryoshu" in n

    @staticmethod
    def _rien_p1(player: dict, name) -> bool:
        """Người chơi là Rien đang ở Phase 1 và `name` là skill của Rien (bảng số Phase 1 + Unlock áp dụng)."""
        return (player.get("identity_key") == rien_kit.RIEN_KEY and (name or "") in rien_kit.all_names()
                and rien_kit.phase_of(player) == 1)

    def _rien_apply_phase(self, player: dict, name, prof):
        """🕷️ Phase 1: đè Base/Coin Power + loại xu của `prof` bằng số Phase 1 theo bậc Unlock (SKILL_POWER khoá theo tên
        nên chỉ có số Phase 2). Phase 2 / id khác -> không đổi. Mirror dungeon_battle._rien_apply_phase."""
        if self._rien_p1(player, name):
            ov = rien_kit.profile_override(name, 1, rien_state.unlock_stage(player))
            if ov:
                prof.base_power, prof.coin_power = ov[0], ov[1]
                prof.coin_types = clash_bridge.engine_coin_types(ov[2], len(prof.coin_types) or len(ov[2]))
        return prof

    def _rien_fx(self, player: dict, name, default):
        """Hiệu ứng skill Rien Phase 1 (Poise/Sinking từng xu, [Clash Win] chỉ ở Unlock III); còn lại giữ `default`."""
        if player.get("identity_key") == rien_kit.RIEN_KEY and (name or "") in rien_kit.all_names():
            fx = (rien_kit.skill_effects_for_engine(name, 1, rien_state.unlock_stage(player))
                  if rien_kit.phase_of(player) == 1 else default)
            return rien_state.adjust_fx(player, fx)   # Shin: +Poise; Indulgence: +Sinking
        return default

    def _rien_adjust_profile(self, uid, act: dict, prof) -> None:
        """🕷️ Mirror dungeon_battle._rien_adjust_profile: số Phase 1 theo Unlock, Final Power Unlock, Furioso, Indulgence (đối thủ = người chơi kia)."""
        owner = self.players[uid]
        if owner.get("identity_key") != rien_kit.RIEN_KEY or act.get("skill_name") not in rien_kit.all_names():
            return
        self._rien_apply_phase(owner, act["skill_name"], prof)
        sk = rien_kit.effective_skill(act["skill_name"], rien_kit.phase_of(owner), rien_state.unlock_stage(owner))
        logs = act.setdefault("effect_logs", [])
        opp = self.players[self.opponent_id(uid)]
        fp = rien_state.carve_final_power(sk, owner)
        if fp:
            prof.clash_power_bonus += fp
            logs.append(f"[Unlock {rien_state.unlock_stage(owner)}] Final Power +{fp}")
        if sk.get("furioso"):
            cp = rien_state.furioso_clash_power(owner, sk["furioso"]["clash_power"], sk["furioso"].get("fortuna_step", 20))
            prof.clash_power_bonus += cp
            logs.append(f"[On Use] Clash Power +{cp} (Fortuna {rien_state.fortuna(owner)})")
            rien_state.state(owner)["powerful_used"] = True   # đòn mạnh: Device III, Shin sau lần đầu, Fragile/Power Down cuối lượt
            if owner.get("sanity", 0) >= 0:
                prof.clash_power_bonus += sk["furioso"]["mang_final_power"]
                act["buff_mult"] = (act.get("buff_mult") or 1.0) * (1.0 + sk["furioso"]["mang_damage"])
                if not act.get("_mang_sp_set"):   # [Attack End] mất SP vì đã sinh Mang — trừ ở cuối lượt, chỉ 1 lần/đòn
                    act["_mang_sp_set"] = True
                    _rs = rien_state.state(owner)
                    _rs["pending_sp_loss"] = _rs.get("pending_sp_loss", 0) + int(sk["furioso"].get("mang_sp_loss", 0))
        if rien_state.indulgence_active(owner, sk):
            prof.coin_types = [clash_bridge.COIN_UNBREAKABLE] * len(prof.coin_types)
            opp_act = opp.get("action") or {}
            opp_type = get_damage_type_for_action(opp.get("identity_key"), opp_act) if opp_act else None
            if rien_state.indulgence_advantage(sk, opp_type, self._is_ryoshu(opp)):
                prof.coin_power += rien_state.INDULGENCE_COIN_POWER
                act["buff_mult"] = (act.get("buff_mult") or 1.0) * (1.0 + rien_state.INDULGENCE_DAMAGE)
                logs.append("[Indulgence] Mọi xu Unbreakable, Coin Power +2, +50% sát thương")
            act["_indulgence"], act["_opp_type"], act["_opp_ryoshu"] = True, opp_type, self._is_ryoshu(opp)

    @staticmethod
    def _snapshot_for_preview(d: dict) -> dict:
        """Bản sao đủ sâu của dict người chơi (dict/list con được copy) để chạy thử hiệu ứng
        mà KHÔNG làm đổi Poise/status thật. Object khác (identity...) dùng chung vì không bị sửa."""
        import copy
        out = {}
        for k, v in d.items():
            try:
                out[k] = copy.deepcopy(v) if isinstance(v, (dict, list, set)) else v
            except Exception:
                out[k] = v
        return out

    def _preview_on_use(self, uid, skill_name: str, prof) -> list[str]:
        """[On Use] ở chế độ CHỈ TÍNH cho /nham: chạy fire() trên bản sao rồi cộng Base/Coin/Final
        Power vào `prof`. Không đụng người chơi thật nên /nham không làm tăng Poise/status.
        Trả danh sách log hiệu ứng (để hiển thị)."""
        player = self.players.get(uid)
        opp_id = self.opponent_id(uid)
        target = self.players.get(opp_id) if opp_id is not None else None
        if player is None or target is None:
            return []
        effects = self._rien_fx(player, skill_name, get_card_skill_effects(player.get("identity_key"), skill_name or ""))
        if not effects:
            return []
        try:
            mods = _fire_skill_effects(
                "on_use",
                {"user": self._snapshot_for_preview(player), "target": self._snapshot_for_preview(target),
                 "skill_name": skill_name},
                effects)
        except Exception:
            return []
        prof.base_power += mods.base_power
        prof.coin_power += mods.coin_power
        prof.clash_power_bonus += mods.final_power
        return list(mods.logs or [])

    def _clash_attack_one(self, dealer_id, target_id, act, profile, res, side, *, is_winner, extra_mult=1.0, unopposed=False):
        """Pha đánh một chiều của `side` sau Clash -> {"attack": {...}|None, "total": int}.
        static = kháng loại sát thương (cộng, theo wiki) + 3%/vòng Clash; dynamic = buff đã gộp
        (buff_mult) x Fragile x Bladetrail x `extra_mult` (VD Rodion). Mortenax giảm sát thương
        áp lên TỔNG, sau cùng."""
        dealer, target = self.players[dealer_id], self.players[target_id]
        if act.get("value", 0) <= 0 and act.get("type") in ("skill", "ego"):
            return {"attack": None, "total": 0}  # Skill thuần hiệu ứng (VD Flame Charge Karma) không gây dmg.
        type_mult = get_resist_multiplier_for_action(
            target["identity"], dealer["identity_key"], act, ranged=dealer.get("ranged_form", False))
        static = (clash_bridge.resist_modifier(type_mult) + res.get("clash_count", 0) * clash_bridge.CLASH_COUNT_DAMAGE_STEP
                  + self._rien_level_mod(dealer, target, act))   # chênh Offense/Defense Level (chỉ khi Rien tham gia)
        dyn = float(act.get("buff_mult", 1.0) or 0.0) if act.get("buff_mult") is not None else 1.0
        dyn *= extra_mult * incoming_damage_multiplier(ensure_status(target))
        t_status = ensure_status(target)
        if t_status.get("bladetrail", 0) > 0 and get_damage_type_for_action(
                dealer.get("identity_key"), act, ranged=dealer.get("ranged_form", False)) == DAMAGE_SLASH:
            dyn *= get_bladetrail_dmg_multiplier(t_status)
        # 📜 Hiệu ứng skill (data/skill_effects.py): [Clash Win]/[Clash Lose] trước khi đánh.
        fx = get_card_skill_effects(dealer.get("identity_key"), act.get("skill_name") or "") if act.get("type") == "skill" else []
        fx_ctx = {"user": dealer, "target": target, "skill_name": act.get("skill_name")}
        if target.get("identity_key") == rien_kit.RIEN_KEY:
            if fx:   # Rien's Mask / Sizzling Wound: nhận thêm sát thương từ skill gây Burn/Bleed (cả hai: mức cao hơn)
                dyn *= rien_state.burn_bleed_taken_mult(
                    target, any(e.get("do") == "inflict_status" and e.get("status") == "burn" for e in fx),
                    any(e.get("do") == "inflict_status" and e.get("status") == "bleed" for e in fx))
            if self._is_ryoshu(dealer):   # Panic Type [Imitation of a Father]: nhận thêm sát thương từ Ryōshū (Low Morale +10%, Panic +20%)
                _tsp = target.get("sanity", 0)
                dyn *= 1.20 if _tsp <= -20 else (1.10 if _tsp < 0 else 1.0)
        _is_rien = dealer.get("identity_key") == rien_kit.RIEN_KEY and act.get("skill_name") in rien_kit.all_names()
        _rsk = (rien_kit.effective_skill(act["skill_name"], rien_kit.phase_of(dealer), rien_state.unlock_stage(dealer))
                if _is_rien else None)
        if _is_rien and rien_kit.phase_of(dealer) == 1 and act.get("type") == "skill":
            fx = rien_kit.skill_effects_for_engine(act["skill_name"], 1, rien_state.unlock_stage(dealer))   # số Phase 1 + [Clash Win] chỉ ở Unlock III
        if _is_rien:
            fx = rien_state.adjust_fx(dealer, fx)   # Shin +Poise, Indulgence +Sinking
            dyn *= rien_state.shin_damage_mult(dealer, target.get("sanity", 0))   # Shin: +1% mỗi 2 SP chênh (tối đa 30%)
            dyn *= rien_state.grace_damage_mult(dealer, True)   # Grace of the Prescript: +2.5%/5% mỗi stack lên Target (đối thủ), 9 Grace: +30%/50%
            fx = [e for e in fx if not (e.get("when") == "clash_win" and not rien_state.clash_win_active(dealer, e.get("fortuna_off")))]
            _cw = _rsk.get("clash_win")
            if is_winner and not unopposed and _cw and _cw["do"] == "final_power" and rien_state.clash_win_active(dealer, _cw.get("fortuna_off")):
                profile.base_power += _cw["amount"]
                act.setdefault("effect_logs", []).append(f"[Clash Win] Final Power +{_cw['amount']}")
            if not is_winner and (_rsk.get("only_ryoshu_clash") or _rsk.get("furioso") or (act.get("_indulgence") and rien_state.indulgence_lose_penalty(
                    _rsk, act.get("_opp_type"), bool(act.get("_opp_ryoshu"))))):
                rien_state.note_clash_lost(dealer, act["skill_name"])
                if not _rsk.get("furioso"):
                    profile.coin_power -= rien_state.INDULGENCE_COIN_POWER
                    dyn *= (1.0 - rien_state.INDULGENCE_DAMAGE)
                fx = [e for e in fx if not (e.get("do") == "inflict_status" and e.get("status") in ("sink", "sinking"))]
        if fx and not unopposed:
            _m = _fire_skill_effects("clash_win" if is_winner else "clash_lose", fx_ctx, fx)
            if _m.final_power and is_winner:
                profile.base_power += _m.final_power
            act.setdefault("effect_logs", []).extend(_m.logs)
        # 🎲 Vũ khí THEO TỪNG XU (data/skill_effects.py::WEAPON_ROULETTE): mỗi xu bốc 1 vũ khí, khớp Attack Type
        # skill -> +match, lệch -> +mismatch; kháng cự tra theo vũ khí của xu (thay phần kháng chung của skill).
        coin_hook = None
        roul = get_weapon_roulette(dealer.get("identity_key"), act.get("skill_name") or "") if act.get("type") == "skill" else None
        _picks = []
        if _is_rien:   # Oracle Device [Caduceus]: mỗi xu 1 trong 9 vũ khí (Furioso: đủ 9 loại khác nhau) — thay roulette cũ
            roul = None
            coin_hook = self._rien_weapon_hook(dealer, _rsk, target, res, side, type_mult, _picks)
        if roul:
            _skill_type = get_damage_type_for_action(
                dealer.get("identity_key"), act, ranged=dealer.get("ranged_form", False))
            _base_res = clash_bridge.resist_modifier(type_mult)

            def coin_hook(_idx, _roul=roul, _skill_type=_skill_type, _base_res=_base_res):
                weapon = _roll_coin_weapon(_roul.get("weights", {}))
                res_mod = clash_bridge.resist_modifier(_resist_for_type(target["identity"], weapon))
                return {"damage_type": weapon,
                        "static": res_mod - _base_res,
                        "dynamic": _weapon_match_bonus(weapon, _skill_type, _roul.get("match", 0.4), _roul.get("mismatch", -0.2))}
        atk = clash_bridge.engine_attack(
            profile, res, side, dealer.get("sanity", 0),
            is_winner=is_winner, static=static, dynamic=dyn - 1.0, coin_hook=coin_hook,
            reuse=(_rsk.get("reuse_coin") if _rsk else None),   # [On Hit] Reuse this Coin (Furioso: xu 2, tối đa 7 lần = 9 vũ khí)
        )
        if _is_rien and _rsk.get("furioso") and not unopposed:
            self._rien_furioso_clash_fx(dealer, target, act, _rsk, is_winner)
        if atk is None:
            return {"attack": None, "total": 0}
        if _is_rien and _picks:   # [On Hit without Cracking] của vũ khí từng xu
            _wl = []
            for _c, _pk in zip(atk.get("coins", []), _picks):
                _wl += rien_state.apply_weapon_hit(dealer, target, _pk, bool(_c.get("fixed_power")))
            if len(_wl) > 4:
                _wl = _wl[:4] + [f"🗡️ … (+{len(_wl) - 4} hiệu ứng vũ khí nữa)"]
            act.setdefault("effect_logs", []).append("🗡️ Vũ khí: " + ", ".join(rien_kit.WEAPON_NAMES[k] for k in _picks[:9]))
            act["effect_logs"].extend(_wl)
        # 📜 [On Hit] (mọi xu đánh ra) và [Heads Hit] (chỉ xu ngửa), theo từng xu, đúng thứ tự.
        if fx:
            for _c in atk.get("coins", []):
                _cctx = {**fx_ctx, "coin": _c["coin_index"] + 1,
                         "coin_cracked": bool(_c.get("fixed_power")), "coin_heads": bool(_c.get("heads"))}
                _m = _fire_skill_effects("on_hit", _cctx, fx)
                if _c.get("heads"):
                    _m.merge(_fire_skill_effects("heads_hit", _cctx, fx))
                act.setdefault("effect_logs", []).extend(_m.logs)
        total = mortenax.apply_incoming_reduction(target, atk["total_damage"])
        atk["total_damage"] = total
        # 📜 [On Crit] (Poise Crit của skill này), [On Kill] (đòn này đủ hạ mục tiêu), [Skill End] (xong cả skill).
        if fx:
            _fin = {**fx_ctx, "coin": None}
            _m = _fire_skill_effects("on_crit", _fin, fx) if act.get("poise_crit") else None
            _logs = list(_m.logs) if _m else []
            if total > 0 and target.get("hp", 0) - total <= 0:
                _logs += _fire_skill_effects("on_kill", _fin, fx).logs
            _logs += _fire_skill_effects("skill_end", _fin, fx).logs
            act.setdefault("effect_logs", []).extend(_logs)
        return {"attack": atk, "total": total}

    def _clash_resolve_damage(self, id_a, id_b, act_a, act_b, prof_a, prof_b, res, mult_a=1.0, mult_b=1.0) -> dict:
        """Sát thương SAU Clash cho cả 2 bên: bên thắng tung lại xu còn sống (+ xu nứt),
        bên thua chỉ đánh bằng xu Unbreakable nứt. Hoà/huỷ -> không ai đánh."""
        out = {"a": {"attack": None, "total": 0}, "b": {"attack": None, "total": 0}}
        w = res.get("winner")
        if w not in ("a", "b"):
            return out
        ids = {"a": id_a, "b": id_b}
        acts = {"a": act_a, "b": act_b}
        profs = {"a": prof_a, "b": prof_b}
        mults = {"a": mult_a, "b": mult_b}
        for side in ("a", "b"):
            other = "b" if side == "a" else "a"
            out[side] = self._clash_attack_one(
                ids[side], ids[other], acts[side], profs[side], res, side,
                is_winner=(side == w), extra_mult=mults[side])
        return out

    def _gain_skill_dice(self, player: dict) -> None:
        """Hồi random SKILL_DICE_GAIN_MIN-MAX viên Dice cho `player`, không vượt trần
        SKILL_DICE_MAX — gọi ở CUỐI mọi hành động "phòng thủ/né/chuẩn bị" hợp lệ
        (Attack, Block, Evade, Focus) theo yêu cầu mở rộng (KHÔNG áp dụng cho Skill/EGO,
        2 hành động ĐANG TIÊU Dice chứ không phải nguồn hồi Dice)."""
        player["skill_dice"] = min(
            SKILL_DICE_MAX, player.get("skill_dice", 0) + random.randint(SKILL_DICE_GAIN_MIN, SKILL_DICE_GAIN_MAX)
        )

    def _record_coin_trigger(self, user_id, action_label: str, shin_active: bool, mang_crit: bool, dmg: int, poise_crit: bool = False) -> None:
        """Gọi NGAY SAU khi 1 đòn tấn công (Attack/Skill) đã roll xong dmg cuối — nếu Shin
        đang active lúc roll (`shin_active`, đọc TRƯỚC khi gọi roll_with_shin() vì bản
        thân hàm đó không tự báo lại có đang active hay không), Mang vừa tiêu 1 stack để
        x2 dmg (`mang_crit`, đã có sẵn từ consume_mang_crit()), và/hoặc Poise vừa "Nổ"
        (`poise_crit`, đã có sẵn từ roll_poise_crit()), đẩy 1 event/loại (có thể nhiều
        hơn 1 nếu CÙNG trúng 1 đòn) vào self.coin_trigger_events — resolve_turn() sẽ đọc
        hết ra ở cuối lượt. Không làm gì nếu cả 3 đều không kích hoạt.

        `image_url` LUÔN lấy player["identity"].image_url (ảnh EGO/idle chính của Id đang
        mặc — đúng quy ước "ảnh EGO chính" đã dùng ở data/gacha_reveal.py), KHÔNG lấy ảnh
        Skill/Attack riêng — vì đây là embed tôn vinh khoảnh khắc Coin kích hoạt của
        NGƯỜI đó, không phải minh hoạ cho đòn đánh.

        ⚠️ RIÊNG event "shin" dùng `identity.shin_image_url` (KHÔNG dùng chung biến
        `image_url` ở trên) — cho phép 1 Identity (hiện tại "ryoshu blade") có ảnh
        RIÊNG cho khoảnh khắc Shin, khác ảnh EGO/idle thường dùng cho Mang/Poise. Với
        mọi Identity KHÔNG khai báo shin_image_url, @property đó tự fallback về
        image_url (xem core/models.py::Identity.shin_image_url) — event "shin" của họ
        hiện ra giống hệt hành vi cũ, không đổi gì."""
        if not (shin_active or mang_crit or poise_crit):
            return
        name = self.players[user_id]["name"]
        identity = self.players[user_id]["identity"]
        image_url = identity.image_url
        if shin_active:
            self.coin_trigger_events.append({
                "kind": "shin", "name": name, "image_url": identity.shin_image_url,
                "action_label": action_label, "dmg": dmg,
            })
        if mang_crit:
            self.coin_trigger_events.append({
                "kind": "mang", "name": name, "image_url": image_url,
                "action_label": action_label, "dmg": dmg,
            })
        if poise_crit:
            self.coin_trigger_events.append({
                "kind": "poise", "name": name, "image_url": image_url,
                "action_label": action_label, "dmg": dmg,
            })

    def roll_attack(self, user_id, target_part: int | None = None) -> int:
        player = self.players[user_id]
        atk_min, atk_max = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
        status = ensure_status(player)
        shin_active = is_shin_active(status)  # 👁️ Chụp lại TRƯỚC khi roll — roll_with_shin() không tự báo.
        dmg = roll_with_shin(status, atk_min, atk_max)  # 👁️ Shin: luôn roll MAX nếu đang active.
        raw_atk = max(1, dmg)  # mốc suy buff_mult (xem roll_skill()).
        dmg, poise_crit = roll_poise_crit(player, player["identity_key"], dmg)  # 🏹 Poise: % Nổ theo Stack HIỆN CÓ.
        # 🕸️ RYŌSHŪ — Afterimage Reverberation: Poise Crit VỪA nổ (poise_crit=True) ->
        # nhân thêm dmg Crit theo Poise DƯ quá ngưỡng (trả 1.0 an toàn, không đổi gì,
        # cho mọi id khác không khai báo field "reverberation_*" trong egos.py).
        if poise_crit:
            dmg = int(round(dmg * get_afterimage_reverberation_multiplier(player, player["identity_key"])))
        # 🕸️ RYŌSHŪ — Phantom Trace: Đánh Thường trúng ĐÚNG đối thủ đang mang cờ Phantom
        # Trace (do Skill "Inevitable Termination" gắn từ lượt trước, xem roll_skill()
        # bên dưới) -> +5% dmg, xoá cờ ngay sau khi tiêu thụ. Chỉ tiêu thụ khi CHÍNH
        # Ryōshū ra đòn (cờ là buff riêng của cô). 1vs1 nên đối thủ LUÔN là
        # opponent_id(user_id) — không cần dò target_id như bản Dungeon nhiều quái.
        if player["identity_key"] == "ryoshu blade":
            opp_id_pt = self.opponent_id(user_id)
            if opp_id_pt is not None:
                opp_status_pt = ensure_status(self.players[opp_id_pt])
                if consume_phantom_trace(opp_status_pt):
                    dmg = int(round(dmg * (1 + PHANTOM_TRACE_DMG_BONUS)))
                # 🕸️ RYŌSHŪ — Afterimage Reverberation, VẾ 2 (trước đây thiếu): wiki
                # "On Crit using Base Attack Skills, inflict 1 Bladetrail [Afterimage]"
                # — Đánh Thường (roll_attack) LÀ "Base Attack Skill" trong kiến trúc
                # đơn giản hoá của bot (xem docstring khối Bladetrail ở core/models.py).
                # Poise Crit VỪA nổ (poise_crit=True, roll ở trên) -> +1 stack Bladetrail
                # lên đối thủ, ĐỘC LẬP với vế "Tripleslash gắn +10 stack" ở roll_skill()
                # (2 nguồn cộng dồn bình thường, không loại trừ nhau). ĐỒNG THỜI +1 DSB
                # (Dihui Star's Blade) TRÊN CHÍNH player — tài nguyên RIÊNG, KHÁC stack
                # Bladetrail vừa gắn lên đối thủ (xem khối "DIHUI STAR'S BLADE" đầu file).
                if poise_crit:
                    inflict_bladetrail(opp_status_pt, amount=1)
                    gain_dsb_with_araya(player, 1)
        dmg, mang_crit = consume_mang_crit(status, dmg)  # 望 Mang: x2 dmg, tiêu 1 stack nếu có.
        self._record_coin_trigger(user_id, "tấn công", shin_active, mang_crit, dmg, poise_crit)
        outcome = self._roll_corrosion_action_outcome(user_id)
        if outcome["outcome"] == "ego_proc":
            player["action"] = self._build_corrosion_ego_proc_action(user_id, outcome["target_id"])
        else:
            player["action"] = {
                "type": "attack", "value": dmg, "target_id": outcome["target_id"],
                "dmg_min": atk_min, "dmg_max": atk_max, "buff_mult": (dmg / raw_atk) if dmg > 0 else 0.0,
                "friendly_fire": outcome["outcome"] == "misfire",
                "mang_crit": mang_crit,
                # 🦾 Phần Thân đối phương đang muốn nhắm (World Corrosion Battle, xem
                # core/corrosion_body_parts.py) — None nếu không chọn/đối phương không
                # có Phần Thân/lệch mục tiêu (misfire tự xử lý riêng, không đọc field
                # này) -> resolve_turn() tự fallback về thân chính (quy tắc 7).
                "target_part": target_part,
            }
        self.add_dice()
        gain_hardblood(player, player["identity_key"])
        gain_poise(player, player["identity_key"])
        # 🎲 Dice — mỗi lần /attack hồi 1-2 viên Dice (nguyên liệu dùng /skill), không
        # vượt trần SKILL_DICE_MAX. Xem docstring hằng số SKILL_DICE_* đầu file.
        self._gain_skill_dice(player)
        return dmg

    def roll_block(self, user_id) -> int:
        player = self.players[user_id]
        if mortenax.cannot_block(player):
            # 🩸 Mortenax Blade — "Nhục Thân Bất Hoại": KHÔNG THỂ Block. Lớp an toàn dự
            # phòng nếu Cog (cogs/combat.py) lỡ quên tự chặn TRƯỚC khi gọi hàm này —
            # trả về canh gác -1 (KHÔNG BAO GIỜ là Block value thật, luôn >= 0), KHÔNG
            # set player["action"] gì cả để nơi gọi biết roll thất bại và không tiêu
            # Dice/lượt của người chơi cho 1 hành động không hợp lệ.
            return -1
        if self.is_world_pvp:
            # Quy tắc 2: World PvP (World Corrosion Battle LẪN Fixer-vs-Fixer thường) ->
            # LUÔN cộng dồn ĐÚNG số dice DEF riêng của CHÍNH user_id này
            # (self.block_dice_caps[user_id], 1-5-10-15-20-25 tuỳ Grade/Cấp CỦA CHÍNH họ,
            # xem core/corrosion_tiers.py — KHÔNG phụ thuộc Grade/Cấp của đối phương, và
            # KHÔNG phụ thuộc gì việc bên đó có đang Ăn Mòn hay không) thay vì roll 1 viên
            # như PvP thường, để Block đủ lớn né được Stagger khi đối phương tung Skill.
            own_cap = self.block_dice_caps.get(user_id, 1)
            def_min, def_max = get_def_range(player["identity"])
            status = ensure_status(player)
            block_val = sum(roll_with_shin(status, def_min, def_max) for _hit in roll_coin_hits(own_cap) if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
        else:
            def_min, def_max = get_def_range(player["identity"])
            block_val = roll_with_shin(ensure_status(player), def_min, def_max)  # 👁️ Shin: luôn roll MAX nếu đang active.
        if player.get("block_debuff_stacks", 0) > 0:
            block_val = max(0, int(block_val * (1 - CONTEMPT_MANIFEST_BLOCK_REDUCTION)))
            player["block_debuff_stacks"] -= 1
        if player.get("identity_key") == rodion.RODION_KEY:
            # 🕷️ Defense "Fuck Off!" (xem core/rodion.py): [On Use] (-4 Eye, Final Power) CHỈ chạy khi
            # có đối thủ thật sự nhắm vào Rodion (xem _rodion_activate_defense()); Overheat -> Block x0.55.
            rodion.init_rodion_state(player)
            player["rodion_def_pending"] = "block"
            player["rodion_def_activated"] = False
            block_val = int(round(block_val * rodion.overheat_block_multiplier(player)))
        player["action"] = {"type": "block", "value": block_val}
        self.add_dice()
        self._gain_skill_dice(player)
        return block_val

    def set_evade(self, user_id):
        player = self.players[user_id]
        if mortenax.cannot_evade(player):
            # 🩸 Mortenax Blade — "Nhục Thân Bất Hoại": KHÔNG THỂ Evade, mirror ĐÚNG lớp
            # an toàn dự phòng của roll_block() ở trên (nếu Cog lỡ quên tự chặn TRƯỚC).
            # KHÔNG set player["action"] gì cả -> lượt của họ coi như CHƯA hành động,
            # KHÔNG tiêu Dice/lượt cho 1 hành động không hợp lệ.
            return
        player["action"] = {"type": "evade", "value": None}
        if player.get("identity_key") == rodion.RODION_KEY:
            # 🕷️ Defense 2 "Precognition": chốt Power theo Eye, +3 Poise (1 lần/lượt), Skill End -2 Eye.
            # (CHỈ chốt khi bị nhắm — xem _rodion_activate_defense()).
            player["rodion_def_pending"] = "evade"
            player["rodion_def_activated"] = False
        self.add_dice()
        self._gain_skill_dice(player)

    def set_ego_awaken(self, user_id) -> dict:
        player = self.players[user_id]
        if player["ego_turns_remaining"] > 0:
            player["action"] = {"type": "ego_awaken", "value": None}
            self.add_dice()
            return {"activated": False, "already_active": True, "not_enough_hp": False, "turns_remaining": player["ego_turns_remaining"], "hp_cost": 0}

        hp_cost = max(1, round(player["max_hp"] * EGO_AWAKEN_HP_COST_PERCENT))
        if player["hp"] <= hp_cost:
            return {"activated": False, "already_active": False, "not_enough_hp": True, "turns_remaining": 0, "hp_cost": hp_cost}

        player["hp"] -= hp_cost
        player["ego_awakened"] = True
        player["ego_turns_remaining"] = EGO_AWAKEN_DURATION
        player["action"] = {"type": "ego_awaken", "value": None}
        self.add_dice()
        return {"activated": True, "already_active": False, "not_enough_hp": False, "turns_remaining": EGO_AWAKEN_DURATION, "hp_cost": hp_cost}

    def roll_focus_strike(self, user_id, target_part: int | None = None) -> dict:
        player = self.players[user_id]
        cd_remaining = player["focus_cooldown"]
        if cd_remaining > 0: return {"ok": False, "cooldown_remaining": cd_remaining}

        dmg = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))[1]
        dmg, poise_crit = roll_poise_crit(player, player["identity_key"], dmg)  # 🏹 Poise: % Nổ theo Stack HIỆN CÓ.
        # 🕸️ RYŌSHŪ — Afterimage Reverberation (xem ghi chú ở roll_attack()).
        if poise_crit:
            dmg = int(round(dmg * get_afterimage_reverberation_multiplier(player, player["identity_key"])))
        self._record_coin_trigger(user_id, "Đòn Tụ Lực", False, False, dmg, poise_crit)
        outcome = self._roll_corrosion_action_outcome(user_id)
        if outcome["outcome"] == "ego_proc":
            player["action"] = self._build_corrosion_ego_proc_action(user_id, outcome["target_id"])
        else:
            player["action"] = {
                "type": "attack", "value": dmg, "variant": "focus", "target_id": outcome["target_id"],
                "friendly_fire": outcome["outcome"] == "misfire",
                "target_part": target_part,  # 🦾 xem ghi chú ở roll_attack()
            }
        player["focus_cooldown"] = FOCUS_STRIKE_COOLDOWN
        self.add_dice()
        gain_hardblood(player, player["identity_key"])
        gain_poise(player, player["identity_key"])
        self._gain_skill_dice(player)
        return {"ok": True, "damage": dmg, "poise_crit": poise_crit}

    def get_ego_type(self, user_id) -> str:
        key = self.players[user_id]["identity_key"]
        return get_ego_skill(key).get("type", "sử dụng")

    def roll_ego(self, user_id, target_part: int | None = None) -> dict:
        player = self.players[user_id]

        if player["identity_key"] == ANGELICA_KEY:
            # ⚠️ Angelica dùng nhánh EGO riêng (_roll_ego_angelica, 3 nhánh Mặt Nạ) —
            # CHƯA wiring target_part vào đó (nằm ngoài phạm vi đã chốt, luôn nhắm thân
            # chính đối phương như cũ dù đối phương có Phần Thân hay không).
            return self._roll_ego_angelica(user_id)

        if player["identity_key"] == MORTENAX_KEY:
            # 🩸🔥 Mortenax Blade — KHÔNG dùng logic Sanity<0 mặc định bên dưới: EGO 1
            # "Fornax Ex Corpore" (biến hình) có điều kiện CỨNG riêng (Sanity==-45 và
            # hp<250), EGO 2 "Tenax Per Ignem" chỉ dùng được khi ĐANG biến hình. Xem
            # core/mortenax.py + _roll_ego_mortenax() bên dưới.
            return self._roll_ego_mortenax(user_id)

        if player.get("corroded"):
            return {"ok": False, "reason": "corroded"}

        cd_remaining = player.get("ego_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        ego = get_ego_skill(player["identity_key"])

        # ☣️ BỎ SANITY cho thực thể Ăn Mòn THẬT (World Corrosion Battle, self.sanity_disabled_uids
        # — xem __init__ + _sanity_disabled()) — is_corrosion LUÔN True cho họ, KHÔNG còn phụ
        # thuộc player["sanity"] < 0 nữa ("coi như luôn ở trạng thái đã biến hình", đã chốt thiết
        # kế). Người CHƯA thuộc diện này (Fixer thường, kể cả đang "corroded" tạm thời qua cơ chế
        # Sanity-crash-giữa-trận riêng — xem docstring "world_corrosion_mode KHÁC HẲN
        # player['corroded']" đầu file) vẫn giữ nguyên xét theo sanity < 0 như cũ, KHÔNG đổi gì.
        is_corrosion = self._sanity_disabled(user_id) or player["sanity"] < 0
        player["sanity"] = max(-45, player["sanity"] - ego["cost"])
        player["ego_cooldown"] = EGO_BURST_COOLDOWN

        dmg = sum(random.randint(ego["min"], ego["max"]) for _hit in roll_coin_hits(ego["dice"]) if _hit)  # 🎯 Coin Hit 90%.
        if is_corrosion:
            dmg = int(dmg * EGO_CORROSION_MULTIPLIER)
            new_max_hp = get_corrosion_max_hp(player["identity_key"], player["max_hp"])
            hp_gain = new_max_hp - player["max_hp"]
            player["max_hp"] = new_max_hp
            player["hp"] = min(new_max_hp, player["hp"] + hp_gain)
            # CHỈ khoá /ego VĨNH VIỄN (corroded=True) nếu Identity thực sự có Skill Ăn Mòn riêng
            # để thay thế (VD Ardor Blossom, The Black Silence — xem has_corrosion_status()).
            # Các Identity KHÁC (Solemn Lament, Talisman, Priest, Sancho, Rien...) không có Skill
            # Ăn Mòn nào để chuyển sang -> vẫn được dùng lại /ego ở lượt sau dù Sanity đang âm,
            # chỉ đơn giản là mỗi lần dùng lúc Sanity âm đều nhận bonus x1.5 sát thương như nhau.
            # ⚠️ RYŌSHŪ (Blade of the House of Spiders) — CỐ Ý LOẠI TRỪ khỏi khoá vĩnh viễn dù
            # egos.py có khai báo "corrosion_skill" cho id này (Great Trichiliocosm (Ăn Mòn)) —
            # theo yêu cầu, Ryōshū HoS vẫn nhận trọn bonus dmg x1.5 + HP Ăn Mòn mỗi lần dùng
            # /ego lúc Sanity âm, nhưng KHÔNG bao giờ bị khoá /ego vĩnh viễn (vẫn dùng lại được
            # /ego bình thường ở lượt sau, giống Solemn Lament/Talisman/Priest/Sancho/Rien).
            if has_corrosion_status(player["identity_key"]) and player["identity_key"] != RYOSHU_BLADE_KEY:
                player["corroded"] = True

            # 🌀☣️ RYŌSHŪ (HoS) — cờ RIÊNG cho phần HIỂN THỊ (Idle/Attack/Focus/Clash/
            # Evade/Block đổi hẳn sang bộ ảnh Ăn Mòn, xem _attack_image()/_evade_image()/
            # _block_image() bên dưới + data/assets.py) — ĐỘC LẬP với player["corroded"]
            # (Ryōshū bị loại trừ khỏi cờ đó ngay phía trên) nên cần 1 cờ khác, MỘT KHI
            # ĐÃ BẬT thì KHÔNG BAO GIỜ tắt lại (kể cả Sanity sau đó hồi dương) — đúng yêu
            # cầu "Ăn Mòn vĩnh viễn, không thể quay lại hình dạng ban đầu".
            if player["identity_key"] == RYOSHU_BLADE_KEY:
                player["ryoshu_corroded_visual"] = True
        elif player["identity_key"] == RYOSHU_BLADE_KEY:
            # 🌀 Thức Tỉnh bình thường (dùng /ego lúc Sanity >= 0) — đổi Idle + Attack/
            # Focus/Clash sang bộ ảnh Thức Tỉnh, giữ nguyên tới hết trận (trừ khi sau đó
            # Ăn Mòn ghi đè ở nhánh trên) — Evade/Block KHÔNG đổi theo yêu cầu.
            player["ryoshu_awakened"] = True

        # 🕸️ RYŌSHŪ — Entangled Life [羅生]: TIÊU SẠCH stack tích luỹ từ lần dùng /ego
        # TRƯỚC ĐÓ để nhân thêm dmg% cho phát EGO NÀY (nhân dmg gốc — TRƯỚC khi cộng
        # Poise bonus phẳng ngay dưới đây, giống thứ tự "[Coin Start]" thật diễn ra
        # trước phần dmg phẳng), rồi TÍCH stack MỚI (33) cho lần dùng /ego KẾ TIẾP —
        # khớp thật "[Attack End] Gain 33 Entangled Life". No-op cho mọi Identity khác
        # (get_entangled_life_config() trả {} nếu id không sở hữu cơ chế này).
        dmg = int(round(dmg * consume_entangled_life_multiplier(player, player["identity_key"])))
        gain_entangled_life(player, player["identity_key"])

        # Poise (Shi Faust): XẢ HẾT toàn bộ Poise đang có thành dmg bonus cho EGO, cộng
        # SAU khi đã nhân hệ số Ăn Mòn (nếu có) — khoản dmg từ Poise LUÔN cộng phẳng,
        # không bị nhân thêm lần nữa.
        poise_bonus = consume_poise_for_ego(player, player["identity_key"])
        dmg += poise_bonus

        # ⚠️ FIX ảnh EGO Ăn Mòn của Ryōshū (Blade of the House of Spiders) — id này KHÔNG
        # theo quy ước "image_url top-level = ảnh Ăn Mòn" mà Ardor Blossom/Black Silence
        # đang dùng (xem data/egos.py: 2 id đó có "image_url" top-level LÀ ảnh Ăn Mòn,
        # "image_url_normal" LÀ ảnh thường). Ryōshū NGƯỢC LẠI: "image_url" top-level LÀ
        # ảnh Thức Tỉnh/bình thường (EGO_RYOSHU_BLADE), còn ảnh Ăn Mòn thật (EGO_RYOSHU_
        # BLADE_CORROSION) nằm LỒNG trong ego["corrosion_skill"]["image_url"] — dòng cũ
        # `ego.get("image_url")` khi is_corrosion=True nên LUÔN trả nhầm về ảnh chưa Ăn
        # Mòn cho riêng id này. Tra qua get_corrosion_skill_image() (đã có sẵn, đọc đúng
        # field lồng đó) TRƯỚC cho Ryōshū, fallback ego["image_url"] nếu lỡ rỗng — KHÔNG
        # đổi hành vi của Ardor Blossom/Black Silence (vẫn đi nhánh else như cũ).
        if is_corrosion and player["identity_key"] == RYOSHU_BLADE_KEY:
            ego_display_image = get_corrosion_skill_image(player["identity_key"]) or ego.get("image_url")
        else:
            ego_display_image = ego.get("image_url") if is_corrosion else ego.get("image_url_normal", ego.get("image_url"))

        opp_id = self.opponent_id(user_id)
        player["action"] = {
            "type": "ego",
            "value": dmg,
            "ego_name": ego["name"],
            "target_id": opp_id,
            "is_corrosion": is_corrosion,
            "ego_type": ego.get("type", "sử dụng"),
            "ego_image_url": ego_display_image,
            "target_part": target_part,  # 🦾 xem ghi chú ở roll_attack()
            # 🎲 FIX — mirror core/dungeon_battle.py::roll_ego(): action "ego" trước
            # đây thiếu "dice", khiến EGO Thức Tỉnh (is_corrosion=False, vẫn Clash
            # được bình thường) fallback SAI về dice cơ bản Identity thay vì đúng
            # ego["dice"] thật khi tính Clash round-by-round.
            "dice": ego.get("dice", 1),
        }
        self.add_dice()
        gain_hardblood(player, player["identity_key"])

        return {
            "ok": True,
            "damage": dmg,
            "is_corrosion": is_corrosion,
            "poise_bonus": poise_bonus,
            "ego_name": ego["name"],
            "ego_type": ego.get("type", "sử dụng"),
            "ego_dice": ego.get("dice", 1),
            "ego_min": ego.get("min", 0),
            "ego_max": ego.get("max", 0),
            "ego_desc": ego.get("desc", ""),
            "char_name": player["identity"].name,
            "image_url": ego_display_image,
        }

    def _roll_ego_angelica(self, user_id) -> dict:
        """/ego của Angelica (BETA) — rẽ 3 nhánh tùy trạng thái Mặt Nạ + Sanity, xem
        ghi chú đầy đủ trong data/egos.py -> EGO_DB["angelica"]. KHÔNG đi qua nhánh
        "corroded"/is_state_ego chung — Angelica không bao giờ bị khoá /ego vĩnh viễn."""
        player = self.players[user_id]
        ego = get_ego_skill(ANGELICA_KEY)
        opp_id = self.opponent_id(user_id)

        if player.get("masked"):
            # --- NHÁNH 3: Gỡ Mặt Nạ (bất kỳ Sanity) ---
            cd_remaining = player.get("ego_cooldown", 0)
            if cd_remaining > 0:
                return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

            base_max_hp = get_max_hp(player["identity"])
            player["masked"] = False
            # Model 'lớp đệm' (overshield) — xem core/models.py::apply_angelica_unmask()
            # và giải thích đầy đủ ở bản Dungeon (core/dungeon_battle.py).
            apply_angelica_unmask(player, base_max_hp)
            player["ego_cooldown"] = ANGELICA_MASK_COOLDOWN
            player["action"] = {
                "type": "ego", "value": 0, "ego_name": "Gỡ Mặt Nạ", "target_id": None,
                "is_corrosion": False, "ego_type": ego.get("type", "Distort"),
                "ego_image_url": player["identity"].image_url,
            }
            self.add_dice()
            return {
                "ok": True, "damage": 0, "angelica_branch": "unmask",
                "ego_name": "Gỡ Mặt Nạ", "char_name": player["identity"].name,
                "image_url": player["identity"].image_url,
            }

        if player["sanity"] >= 0:
            # --- NHÁNH 1: Đeo Mặt Nạ — 0 dmg, KHÔNG cooldown, vĩnh viễn tới khi tự gỡ ---
            player["masked"] = True
            new_max_hp = get_mask_max_hp(ANGELICA_KEY, player["max_hp"])
            if not player.get("angelica_mask_first_used"):
                # Lần Đeo Mặt Nạ ĐẦU TIÊN trong trận -> hồi Full HP lên trần mới (999),
                # đúng hiệu ứng "trỗi dậy" gốc của EGO. Chỉ xảy ra ĐÚNG 1 LẦN/trận.
                player["angelica_mask_first_used"] = True
                player["max_hp"] = new_max_hp
                player["hp"] = new_max_hp
            else:
                # Những lần Đeo Mặt Nạ SAU -> khôi phục lại ĐÚNG lớp đệm đã lưu ở lần
                # Gỡ Mặt Nạ gần nhất — xem core/models.py::apply_angelica_remask() và
                # giải thích đầy đủ ở bản Dungeon (core/dungeon_battle.py).
                apply_angelica_remask(player, new_max_hp)
            player["action"] = {
                "type": "ego", "value": 0, "ego_name": "Đeo Mặt Nạ", "target_id": None,
                "is_corrosion": False, "ego_type": ego.get("type", "Distort"),
                "ego_image_url": ego.get("image_url_normal", ego.get("image_url")),
            }
            self.add_dice()
            return {
                "ok": True, "damage": 0, "angelica_branch": "mask",
                "ego_name": "Đeo Mặt Nạ", "char_name": player["identity"].name,
                "image_url": ego.get("image_url_normal", ego.get("image_url")),
            }

        # --- NHÁNH 2: Waltz in White (Sanity < 0, chưa đeo Mặt Nạ) — Burst thường, có CD ---
        cd_remaining = player.get("ego_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        player["sanity"] = max(-45, player["sanity"] - ego["cost"])
        player["ego_cooldown"] = ANGELICA_WALTZ_COOLDOWN
        dmg = sum(random.randint(ego["min"], ego["max"]) for _hit in roll_coin_hits(ego["dice"]) if _hit)  # 🎯 Coin Hit 90%.
        dmg = int(dmg * ANGELICA_WALTZ_MULTIPLIER)

        player["action"] = {
            "type": "ego", "value": dmg, "ego_name": ego["name"], "target_id": opp_id,
            "is_corrosion": True, "ego_type": ego.get("type", "Distort"),
            "ego_image_url": ego.get("image_url"),
        }
        self.add_dice()
        gain_hardblood(player, player["identity_key"])
        return {
            "ok": True, "damage": dmg, "angelica_branch": "waltz",
            "is_corrosion": True, "ego_name": ego["name"], "ego_type": ego.get("type", "Distort"),
            "char_name": player["identity"].name, "image_url": ego.get("image_url"),
        }

    def _roll_ego_mortenax(self, user_id) -> dict:
        """EGO của Mortenax Blade — 2 nhánh, KHÔNG dùng logic Sanity<0 mặc định:
            - Chưa biến hình: chỉ "Fornax Ex Corpore" (biến hình), điều kiện CỨNG qua
              mortenax.can_transform_awaken() (Sanity==-45 và hp<250).
            - Đang biến hình: chỉ "Tenax Per Ignem" (chia dmg tối đa 5 mục tiêu, PvP
              chỉ có 1 đối thủ nên luôn full EGO2_TOTAL_DAMAGE, không chia)."""
        player = self.players[user_id]
        opp_id = self.opponent_id(user_id)

        if not mortenax.is_transformed(player):
            if not mortenax.can_transform_awaken(player):
                return {"ok": False, "reason": "conditions_not_met"}
            mortenax.apply_transform(player)
            player["action"] = {"type": "ego_transform", "value": 0, "target_id": opp_id}
            self.add_dice()
            return {
                "ok": True, "transformed": True, "damage": 0,
                "ego_name": "Fornax Ex Corpore", "char_name": player["identity"].name,
                # 🔥 Ảnh "vừa biến hình" — cogs/combat.py::ego() đọc thẳng result["image_url"]
                # để set ảnh embed /ego (KHÔNG cần cờ riêng, mọi nhánh /ego khác cũng đi qua
                # đúng field này) — xem data/identities.py::phase2_image_urls["transition"].
                "image_url": player["identity"].phase2_image_urls.get("transition"),
            }

        cd_remaining = player.get("mortenax_ego2_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        spend_result = mortenax.spend_bloodfire_for_skill_cost(player, mortenax.EGO2_HP_COST)
        if spend_result is None:
            # ⚠️ ĐÃ VÁ: không đủ trả (kể cả dùng hết Huyết Hỏa) -> hàm trên KHÔNG trừ
            # gì cả (kể cả Huyết Hỏa), an toàn trả lỗi ngay, không mất tài nguyên oan.
            return {"ok": False, "reason": "not_enough_hp"}
        hp_to_deduct, bloodfire_used = spend_result
        player["hp"] -= hp_to_deduct
        # 🩸 HP thật mất để trả phí EGO2 cũng tính vào Huyết Hỏa — xem ghi chú tương tự
        # ở khối commit chi phí Skill (Flame Charge/Skill4) phía roll_skill().
        mortenax.add_bloodfire(player, hp_to_deduct)
        player["mortenax_ego2_cooldown"] = mortenax.EGO2_COOLDOWN

        # PvP chỉ 1 đối thủ -> num_targets=1 -> full dmg, không chia (xem docstring
        # mortenax.split_ego2_damage()).
        dmg = mortenax.split_ego2_damage(1)
        # 🎨 BUGFIX — mirror ĐÚNG core/dungeon_battle.py::_roll_ego_mortenax(): trước
        # đây "phase2_ego" (data/egos.py::EGO_DB["mortenax blade"]) có field "image_url"
        # riêng cho Tenax Per Ignem nhưng KHÔNG hề được đọc ở đâu cả — dù sửa link
        # thành ảnh thật vẫn không bao giờ hiển thị (cả embed "Kích hoạt EGO" lẫn
        # embed /result). Tra thẳng rồi gán vào action["ego_image_url"] — nhánh có sẵn
        # ở resolve_turn() (`if action["type"] == "ego" and action.get("ego_image_url")`)
        # đã tự đọc field này, không cần sửa gì thêm ở resolve_turn().
        ego2_image_url = get_ego_skill(player["identity_key"]).get("phase2_ego", {}).get("image_url")
        player["action"] = {
            "type": "ego", "value": dmg, "ego_name": "Tenax Per Ignem",
            "target_id": opp_id, "is_corrosion": False, "ego_type": "sử dụng",
            "target_part": None, "dice": 1, "ego_image_url": ego2_image_url,
        }
        self.add_dice()
        return {
            "ok": True, "transformed": False, "damage": dmg, "bloodfire_used": bloodfire_used,
            "ego_name": "Tenax Per Ignem", "char_name": player["identity"].name,
            "image_url": ego2_image_url,
        }

    def _resolve_manifest_counter(self, defender_id, attacker_id, incoming_type, logs) -> dict:
        defender = self.players[defender_id]
        attacker = self.players[attacker_id]
        key = defender["identity_key"]
        d_name, a_name = defender["name"], attacker["name"]

        if key == "heishou pack mao branch adept - faust":
            if incoming_type in ("attack", "clash") and random.random() < HEISHOU_MANIFEST_EVADE_CHANCE:
                logs.append(f"💨 **{d_name}** đang Manifest **Trảm Phong Tật Ảnh**, lướt gió né trọn vẹn đòn của **{a_name}**!")
                return {"dodged": True, "counter_dmg": 0, "image_url": defender["identity"].evade_image_url}
            base = random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False)))
            counter_dmg = self._apply_resist_to_damage(defender_id, attacker_id, int(base * HEISHOU_MANIFEST_COUNTER_BONUS))
            logs.append(f"🌌 **{d_name}** dùng tốc độ cực hạn phản kích **{a_name}**, gây **{counter_dmg}** sát thương!")
            return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

        if key == "butler":
            raw_dmg = random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False)))
            counter_dmg = self._apply_resist_to_damage(defender_id, attacker_id, raw_dmg)
            # Hồi máu (lifesteal) tính theo sát thương THẬT SỰ đã gây (sau Kháng) — Butler
            # không nên hồi nhiều hơn lượng máu đối thủ thực sự mất.
            heal = round(counter_dmg * BUTLER_MANIFEST_LIFESTEAL)
            defender["hp"] = min(defender["max_hp"], defender["hp"] + heal)
            logs.append(f"🌌 **{d_name}** Manifest **Bữa Tiệc Máu**, phản **{counter_dmg}** sát thương lên **{a_name}** và hồi lại **{heal}** HP!")
            return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

        if key == "contempt awe":
            raw_dmg = random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False)))
            counter_dmg = self._apply_resist_to_damage(defender_id, attacker_id, raw_dmg)
            attacker["block_debuff_stacks"] = attacker.get("block_debuff_stacks", 0) + 1
            logs.append(f"🌌 **{d_name}** Manifest **Cái Nhìn Khinh Miệt**, phản **{counter_dmg}** sát thương và NGHIỀN Ý CHÍ **{a_name}** (Block kế tiếp giảm 30%)!")
            return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

        raw_dmg = random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False)))
        counter_dmg = self._apply_resist_to_damage(defender_id, attacker_id, raw_dmg)
        logs.append(f"🌌 **{d_name}** đang kích hoạt E.G.O, COUNTER đòn của **{a_name}** và phản lại **{counter_dmg}** sát thương!")
        return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

    def find_skill(self, user_id, query: str):
        player = self.players[user_id]
        identity = player["identity"]
        query = query.strip().lower()

        if player.get("corroded"):
            corrosion_skills = get_corrosion_skills(player["identity_key"])
            if len(corrosion_skills) == 1:
                return corrosion_skills[0]
            if len(corrosion_skills) > 1:
                combined = identity.skill_list + corrosion_skills
                if query.isdigit():
                    idx = int(query) - 1
                    if 0 <= idx < len(combined):
                        return combined[idx]
                    return None
                for sk in combined:
                    if sk.name.lower() == query or query in sk.name.lower():
                        return sk
                return None

        # --- KIỂM TRA SKILL RIEN PHASE 2 ---
        if player["identity_key"] == "the index nursefather - rien" and player.get("phase", 1) == 2:
            # SỬA BUG: tên attribute đúng là phase2_skill_list / phase2_sub2_skill_list (models.py)
            skill_list = identity.phase2_sub2_skill_list if player.get("sub_phase", 1) == 2 else identity.phase2_skill_list
        # ✅ #4 — Mortenax Blade "Blazing Flames" (mortenax.is_transformed()) mở khoá
        # bộ Skill Phase 2 ("A Rain of Blades Seals Fate"/"FACE ME") qua /skill, mirror
        # ĐÚNG cách Rien route sang phase2_skill_list ở nhánh trên — KHÁC Rien ở chỗ
        # Mortenax chỉ có 1 Phase biến hình (không có sub_phase 2-2).
        elif mortenax.is_mortenax(player, key_field="identity_key") and mortenax.is_transformed(player):
            skill_list = identity.phase2_skill_list
        elif player.get("ranged_form") and identity.has_ranged_form:
            # Shi Faust ở Dạng Tầm Xa -> Skill 3 là "Bow's Glimmer" thay vì "Glimmering Bow".
            skill_list = identity.ranged_skill_list
        else:
            skill_list = identity.skill_list

        if player.get("ego_awakened") or player.get("masked"):
            m_skill = get_manifest_skill(player["identity_key"])
            if m_skill is not None:
                if query == m_skill.name.lower() or query in m_skill.name.lower():
                    return m_skill
                if query.isdigit() and int(query) == len(skill_list) + 1:
                    return m_skill

            # Skill PHỤ chỉ mở khoá lúc ĐANG Đeo Mặt Nạ (HIỆN CHỈ Angelica — 3 skill
            # "Combo: X" giống Roland, xem data/egos.py -> "masked_extra_skills"). Đánh số
            # NỐI TIẾP ngay sau skill_list gốc + Durandal (nếu có) -> VD Angelica: skill_list
            # 7 skill (1-7) + Durandal (8) + 3 Combo (9, 10, 11).
            if player.get("masked"):
                extra_skills = get_masked_extra_skills(player["identity_key"])
                if extra_skills:
                    base_offset = len(skill_list) + (1 if m_skill is not None else 0)
                    if query.isdigit():
                        idx = int(query) - 1 - base_offset
                        if 0 <= idx < len(extra_skills):
                            return extra_skills[idx]
                    else:
                        for sk in extra_skills:
                            if sk.name.lower() == query or query in sk.name.lower():
                                return sk

        if query.isdigit():
            idx = int(query) - 1
            if 0 <= idx < len(skill_list): return skill_list[idx]
            return None
        for sk in skill_list:
            if sk.name.lower() == query or query in sk.name.lower(): return sk
        return None

    # =================================================================
    # 🎯 /nham (cogs/combat.py) — xem trước khoảng Power Clash dự kiến của MÌNH,
    # KHÔNG roll/KHÔNG tiêu lượt. Mirror 1:1 công thức của
    # core/dungeon_battle.py::DungeonRun.preview_player_power() (đọc docstring hàm
    # đó để biết chi tiết từng field trả về) — CHỈ khác đúng 1 chỗ: nguồn "dice".
    # Dungeon có 1 kho player["dice"] tích luỹ riêng (roll_coin_hits(player["dice"])
    # nhiều Coin/lượt); PvP KHÔNG có khái niệm đó — attack/focus/clash LUÔN đúng 1
    # Coin (khớp "dice": 1 mặc định mà resolve_turn() dùng khi tính Clash thật, xem
    # comment "clash_dice_1 = act1.get('dice') or 1" ở resolve_turn()), Skill vẫn
    # dùng skill.dice như cũ, Block dùng self.block_dice_caps (World PvP) hoặc 1
    # (PvP thường) — khớp ĐÚNG roll_block() ở trên.
    # =================================================================
    def preview_player_power(self, user_id: int, action_type: str, skill_query: str | None = None) -> dict:
        player = self.players.get(user_id)
        if player is None:
            return {"ok": False, "reason": "not_in_battle"}

        skill_name = None
        is_block = action_type == "block"

        if action_type == "skill":
            if not skill_query:
                return {"ok": False, "reason": "missing_skill_query"}
            skill = self.find_skill(user_id, skill_query)
            if skill is None:
                return {"ok": False, "reason": "skill_not_found"}
            dice = skill.dice
            range_min, range_max = skill.dmg_min, skill.dmg_max
            skill_name = skill.name
            id_key_for_sin = player.get("identity_key")
        elif action_type in ("attack", "focus", "clash"):
            dice = 1  # xem ghi chú đầu khối — Đánh Thường/Focus/Clash PvP luôn 1 Coin.
            range_min, range_max = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
            id_key_for_sin = player.get("identity_key")
        elif is_block:
            dice = self.block_dice_caps.get(user_id, 1) if self.is_world_pvp else 1
            range_min, range_max = get_def_range(player["identity"])
            id_key_for_sin = None  # Block không có Sin Affinity (chỉ Skill mới có).
        else:
            return {"ok": False, "reason": "invalid_action_type"}

        # 🩸 Sin Resonance — PEEK-ONLY, xem docstring hàm gốc ở dungeon_battle.py.
        from data.sin_affinity import get_sin_affinity
        current_sin_key = (
            get_sin_affinity(id_key_for_sin, skill_name)
            if (action_type == "skill" and id_key_for_sin and skill_name) else None
        )
        preview_streak = sin_streak_after_use(
            player.get("last_sin_key"), player.get("last_sin_streak", 0), current_sin_key,
        )
        sin_bonus_preview = sin_resonance_power_bonus(preview_streak)

        sanity = player.get("sanity", 0)
        mult = sanity_level_multiplier(sanity)
        base_level = (
            identity_def_level(player["identity"]) if is_block
            else identity_atk_level(player["identity"], ranged=player.get("ranged_form", False))
        )
        effective_level = max(0, round(base_level * mult) + max(0, sin_bonus_preview))

        result = {
            "ok": True,
            "dice": dice,
            "level": effective_level,
            "base_level": base_level,
            "sanity_multiplier": round(mult, 2),
            "sin_bonus_preview": sin_bonus_preview,
            "power_min": 0,
            "power_max": dice * effective_level,
            "power_expected": round(dice * effective_level / 2, 1),
            "skill_name": skill_name,
        }
        if is_block:
            result["def_min"], result["def_max"] = range_min, range_max
        else:
            result["atk_min"], result["atk_max"] = range_min, range_max
        return result

    def preview_clash_forecast(self, user_id: int, action_type: str, skill_query: str | None = None) -> dict:
        """/nham PvP theo engine v2: XÁC SUẤT thắng vòng tung xu ĐẦU của Clash (Hopeless ->
        Dominating, wiki Battles), khoảng Power và khoảng sát thương một chiều. Đối thủ luôn
        suy theo Đánh Thường (ATK, 1 xu/block_dice_caps) vì KHÔNG được hé lộ hành động của họ."""
        player = self.players.get(user_id)
        opp_id = self.opponent_id(user_id)
        opp = self.players.get(opp_id) if opp_id is not None else None
        if player is None or opp is None:
            return {"ok": False, "reason": "not_in_battle"}
        effect_logs: list[str] = []
        my_effect_lines: list[str] = []
        if action_type == "skill":
            skill = self.find_skill(user_id, skill_query or "")
            if skill is None:
                return {"ok": False, "reason": "skill_not_found"}
            mine = clash_bridge.make_profile(
                skill.name, skill.dice, skill.dmg_min, skill.dmg_max, getattr(skill, "coin_types", None))
            self._rien_apply_phase(player, skill.name, mine)  # Rien Phase 1: số Phase 1 theo Unlock
            effect_logs = self._preview_on_use(user_id, skill.name, mine)  # [On Use] chỉ tính, không áp status
            my_effect_lines = _describe_effects(self._rien_fx(
                player, skill.name, get_card_skill_effects(player.get("identity_key"), skill.name)))
            from data.sin_affinity import get_sin_affinity
            cur = get_sin_affinity(player.get("identity_key"), skill.name)
            bonus = sin_resonance_power_bonus(sin_streak_after_use(
                player.get("last_sin_key"), player.get("last_sin_streak", 0), cur))
        elif action_type == "block":
            n = self.block_dice_caps.get(user_id, 1) if self.is_world_pvp else 1
            lo, hi = get_def_range(player["identity"])
            bname = "Block"
            _g = get_guard_skill(player.get("identity_key"))  # cùng luật với _clash_profile
            if _g:
                bname, n = _g["name"], _g["coins"]
                lo, hi = _g["base"], _g["base"] + _g["coin"] * _g["coins"]
            mine, bonus = clash_bridge.make_profile(bname, n, lo, hi), 0
        else:
            lo, hi = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
            mine, bonus = clash_bridge.make_profile("Đánh Thường", 1, lo, hi), 0
        olo, ohi = get_atk_range(opp["identity"], ranged=opp.get("ranged_form", False))
        theirs = clash_bridge.make_profile(
            "Đối thủ", self.block_dice_caps.get(opp_id, 1) if self.is_world_pvp else 1, olo, ohi)
        f = clash_bridge.forecast_between(
            mine, theirs, player.get("sanity", 0), opp.get("sanity", 0), power_bonus_a=max(0, bonus))
        return {"ok": True, "opp_name": opp.get("name", "???"), "my_name": mine.name,
                "my_coins": mine.n_coins, "opp_coins": theirs.n_coins, "sin_bonus": max(0, bonus),
                "effect_logs": effect_logs, "my_effect_lines": my_effect_lines, **f}

    # =================================================================
    # 🔍 /check (cogs/combat.py) ở PvP/World Corrosion Battle — CHỈ trả chỉ số
    # TĨNH/công khai của Identity đối thủ (khoảng ATK/DEF chung, ATK/DEF Level, HP,
    # Sanity, Clash cooldown). ⚠️ KHÁC HẲN DungeonRun.enemy_intel() (core/
    # dungeon_battle.py): Quái là AI đã roll SẴN hành động của lượt (biết trước,
    # "trinh sát" chỉ hé lộ 1 phần con số có sẵn) — còn ở đây đối thủ là 1 NGƯỜI
    # CHƠI THẬT đang tự chọn hành động ĐỘC LẬP CÙNG lượt, nên hàm này TUYỆT ĐỐI
    # KHÔNG được trả action_type/giá trị họ vừa/sắp chọn (dù có đọc được từ
    # player["action"]) — hé lộ nước đi thật của đối thủ sẽ phá vỡ tính công bằng
    # "đoán bài" vốn là cốt lõi của PvP. Vì vậy KHÔNG có field "action_type" hay bất
    # kỳ khoảng "ước lượng lượt này" (fuzzed quanh số đã roll) nào như /check Dungeon
    # — chỉ đúng khoảng CHUNG tĩnh theo Identity.
    # =================================================================
    def opponent_intel(self, user_id: int) -> dict:
        opp_id = self.opponent_id(user_id)
        opponent = self.players.get(opp_id) if opp_id is not None else None
        if opponent is None:
            return {"ok": False, "reason": "invalid_opponent"}

        atk_min, atk_max = get_atk_range(opponent["identity"], ranged=opponent.get("ranged_form", False))
        def_min, def_max = get_def_range(opponent["identity"])

        return {
            "ok": True,
            "name": opponent.get("name", "???"),
            # 🎲 Dice hiển thị = số Coin họ CÓ THỂ tung cho Đánh Thường/Clash/Focus
            # (1 PvP thường, hoặc block_dice_caps World PvP — dùng chung cho cả
            # ATK lẫn DEF hiển thị, vì bot không tách 2 kho Coin riêng ở PvP).
            "dice": self.block_dice_caps.get(opp_id, 1) if self.is_world_pvp else 1,
            "atk_min": atk_min, "atk_max": atk_max,
            "def_min": def_min, "def_max": def_max,
            "atk_level": identity_atk_level(opponent["identity"], ranged=opponent.get("ranged_form", False)),
            "def_level": identity_def_level(opponent["identity"]),
            "hp": opponent.get("hp", 0), "max_hp": opponent.get("max_hp", 0),
            "sanity": opponent.get("sanity", 0),
            "clash_cooldown": opponent.get("clash_cooldown", 0),
        }

    def roll_skill(self, user_id, query: str, target_part: int | None = None) -> dict:
        skill = self.find_skill(user_id, query)
        if skill is None: return {"ok": False, "reason": "not_found", "skill": None}

        player = self.players[user_id]

        # 🕸️ RYŌSHŪ — khoá lựa chọn TAY cho "Rend Space" (S3-2) / "Rend Space - String
        # Connection" (S3-3), xem khối "DIHUI STAR'S BLADE" phía trên. S3-3 LUÔN auto-only
        # (không có cửa nào gõ tay được); S3-2 CHỈ mở khoá đúng 1 lượt ngay sau khi
        # _maybe_ryoshu_dihui_auto_trigger() vừa kích hoạt (player["ryoshu_rend_unlocked"]).
        if player.get("identity_key") == RYOSHU_BLADE_KEY and skill is not None:
            # ☯️ Saikai [再会] — "Slay the Heavens - Tiansha" (S1-2) KHÔNG CÒN dùng tay
            # được qua /skill nữa, mirror ĐÚNG cách khoá S3-3 ngay bên dưới — từ bản vá
            # Saikai, Skill này CHỈ tự động kích hoạt qua nội tại Saikai (mỗi lần dùng
            # `/evade`, xem _maybe_ryoshu_saikai_evade_trigger()).
            if skill.name == RYOSHU_S1_2_TIANSHA_NAME:
                return {"ok": False, "reason": "ryoshu_locked", "skill": skill}
            if skill.name == RYOSHU_S3_3_NAME:
                return {"ok": False, "reason": "ryoshu_locked", "skill": skill}
            if skill.name == RYOSHU_S3_2_NAME and not player.get("ryoshu_rend_unlocked"):
                return {"ok": False, "reason": "ryoshu_locked", "skill": skill}
            # 🕸️ MỚI — "Tripleslash - Echoshear"/"Rend Space - Echoshear" cần String
            # Severance >= 1 (xem RYOSHU_ECHOSHEAR_NAMES phía trên). PvP không có đồng
            # đội nên stack này luôn 0 -> 2 Skill này thực tế chỉ dùng được ở Dungeon.
            if skill.name in RYOSHU_ECHOSHEAR_NAMES and player.get("string_severance", 0) <= 0:
                return {"ok": False, "reason": "ryoshu_needs_severance", "skill": skill}

        # 🕷️ RODION (HoS Thumb Nursefather) — mirror core/dungeon_battle.py::roll_skill(). PvP
        # dùng khoá `identity_key`. "Disposal" chỉ dùng được khi đã lên Dashboard; "Sezionatura
        # di Cervo" chỉ khi hết Acceleration Round; hết Round mà chọn "I'll Gladly..." thì tự
        # chuyển thành Cervo.
        if player["identity_key"] == rodion.RODION_KEY:
            rodion.init_rodion_state(player)
            if skill.name == rodion.SKILL_GLADLY and rodion.must_use_cervo(player):
                skill = self.find_skill(user_id, rodion.SKILL_CERVO) or skill
            if skill.name == rodion.SKILL_DISPOSAL and not player.get("rodion_disposal_ready"):
                return {"ok": False, "reason": "rodion_locked", "skill": skill}
            if skill.name == rodion.SKILL_CERVO and not rodion.must_use_cervo(player):
                return {"ok": False, "reason": "rodion_locked", "skill": skill}

        is_corrosion_skill = getattr(skill, "is_corrosion", False) if skill else False
        # Angelica ĐEO MẶT NẠ (masked=True, nhánh "mask" của /ego) được miễn check Hoảng
        # Loạn — Sanity càng âm lúc Đeo Mặt Nạ càng đúng chất "mất kiểm soát" của cô, không
        # nên bị khoá Skill vì chính thứ khiến cô mạnh lên. Gỡ Mặt Nạ (masked=False) thì
        # quay lại bị khoá Skill bình thường như mọi id khác. /ego của Angelica KHÔNG bao
        # giờ bị chặn bởi Sanity dù đang Đeo Mặt Nạ hay không (xem _roll_ego_angelica()).
        angelica_masked = player["identity_key"] == ANGELICA_KEY and player.get("masked")
        # Ryōshū (Blade of the House of Spiders) — miễn khoá "panic" hoàn toàn, xem ghi
        # chú ở RYOSHU_BLADE_KEY phía trên. Không cần thêm điều kiện phụ (masked, corroded,
        # ...) — miễn trừ này áp dụng bất kể trạng thái nào khác, đúng ý đồ gốc của patch v6.
        ryoshu_immune = player["identity_key"] == RYOSHU_BLADE_KEY
        # 🩸🔥 Mortenax Blade — miễn khoá "panic" hoàn toàn (xem core/mortenax.py::
        # bypasses_sanity_skill_lock()) — vẫn bị Cooldown chặn bình thường như mọi id
        # khác, CHỈ riêng ngưỡng Sanity <= -20 là được bỏ, giống ryoshu_immune ở trên.
        mortenax_immune = mortenax.bypasses_sanity_skill_lock(player)
        # ☣️ BỎ SANITY cho thực thể Ăn Mòn THẬT (self.sanity_disabled_uids) — KHÔNG còn
        # bị khoá Skill vì "Hoảng Loạn" (sanity <= -20) nữa, CHỈ còn giới hạn bởi Cooldown
        # (đã chốt thiết kế "corrosion true cũng được, skill giới hạn cd thôi"). Người
        # KHÁC (Fixer thường) vẫn giữ nguyên luật cũ, không đổi gì.
        if (
            PANIC_LOCKS_SKILLS and player["sanity"] <= -20 and not is_corrosion_skill and not player.get("corroded")
            and not angelica_masked and not self._sanity_disabled(user_id) and not ryoshu_immune
            and not mortenax_immune
        ):
            return {"ok": False, "reason": "panic"}
        
        cd_remaining = player["skill_cooldowns"].get(skill.name, 0)
        # 🩸🔥 Mortenax Blade — CHỦ ĐỘNG bỏ qua Cooldown Skill4 bằng 20 Huyết Hỏa (xem
        # core/mortenax.py::can_bypass_skill4_cooldown_with_bloodfire()/
        # spend_bloodfire_to_bypass_skill4_cooldown()). ⚠️ BUGFIX: 2 hàm này TỪNG được
        # viết sẵn từ trước nhưng KHÔNG hề được gọi ở BẤT KỲ đâu trong engine (dead
        # code) — cơ chế "20 Huyết Hỏa dùng ngay dù đang Cooldown" hiển thị đúng ở
        # `/id` (mortenax.status_lines()) nhưng KHÔNG BAO GIỜ hoạt động thật. Chỉ CHECK
        # (read-only) ở đây để quyết định có cho qua gate Cooldown hay không — việc
        # THẬT SỰ trừ 20 Huyết Hỏa được dời xuống ngay TRƯỚC gate chi phí HP của Skill4
        # (mortenax_hp_spend bên dưới), để nếu Skill4 tự nó cũng cần Huyết Hỏa cho chi
        # phí HP thì 2 khoản trừ diễn ra ĐÚNG THỨ TỰ trên CÙNG 1 kho Huyết Hỏa, tránh
        # "đủ 20 lúc kiểm tra nhưng hết sạch khi tới lượt trừ".
        mortenax_skill4_bypass_eligible = (
            cd_remaining > 0 and player["identity_key"] == MORTENAX_KEY
            and skill.name == mortenax.SKILL4_NAME
            and mortenax.can_bypass_skill4_cooldown_with_bloodfire(player)
        )
        if cd_remaining > 0 and not mortenax_skill4_bypass_eligible:
            return {"ok": False, "reason": "cooldown", "skill": skill, "cooldown_remaining": cd_remaining}

        # 🎲 Dice — Skill.dice (số hiện trong /help "X Dice, min-max DMG, Y CD") vừa là
        # SỐ LƯỢT ROLL sát thương (như cũ), vừa là CHI PHÍ Dice phải trả để dùng Skill
        # này (xem SKILL_DICE_MAX/roll_attack() — Dice chỉ hồi qua /attack). Không đủ
        # Dice -> chặn dùng Skill, KHÔNG trừ gì cả.
        dice_cost = skill.dice
        current_dice = player.get("skill_dice", 0)
        if current_dice < dice_cost:
            return {
                "ok": False, "reason": "not_enough_dice", "skill": skill,
                "dice_required": dice_cost, "dice_current": current_dice,
            }

        skill_status = ensure_status(player)

        # ➡️ Follow-Up Coin — GATE ngay tại đây, TRƯỚC khi roll bất kỳ dmg nào, cùng vị
        # trí với check "panic"/"cooldown"/"not_enough_dice" ở trên — Skill mang Follow-Up
        # Coin (xem coin_types gán trong data/coin_kit.py) chỉ dùng được khi status ĐANG
        # có cờ Follow-Up (has_follow_up()), nếu không trả về reason="needs_follow_up" để
        # Cog báo lỗi, KHÔNG trừ Dice/Cooldown gì cả (an toàn để người chơi thử lại ngay
        # khi có Follow-Up). CHỈ CẦN 1 Coin trong Skill mang Follow-Up là cả Skill bị gate
        # (any_is_follow_up() — xem quy tắc gộp ở core/coin_types.py). coin_types lấy ở
        # đây rồi tái dùng luôn cho Lucky Coin bên dưới, không cần getattr() lại lần 2.
        coin_types = getattr(skill, "coin_types", None) or ["normal"] * skill.dice
        # 🕷️ Rodion — Sezionatura di Cervo khi Overheat: mọi Coin -> Unbreakable (Final Power +2 ở khối Rodion bên dưới).
        if (player["identity_key"] == rodion.RODION_KEY and skill.name == rodion.SKILL_CERVO
                and rodion.cervo_overheat_bonus(player)["all_unbreakable"]):
            coin_types = ["unbreakable"] * len(coin_types)
        if any_is_follow_up(coin_types) and not has_follow_up(skill_status):
            return {"ok": False, "reason": "needs_follow_up", "skill": skill}

        # 🩸🔥 Mortenax Blade — Flame Charge/Skill4 tốn thêm HP (ưu tiên trừ Huyết Hỏa
        # trước) để thi triển — GATE Ở ĐÂY, NGAY SAU Follow-Up (gate cuối cùng còn có
        # thể fail trong hàm này), để KHÔNG lỡ trừ Huyết Hỏa/HP oan nếu 1 gate phía sau
        # fail (mirror ĐÚNG bug #2 đã vá ở EGO2 — xem spend_bloodfire_for_skill_cost()).
        # Chỉ thật sự trừ HP vào player["hp"] ở khối commit cuối hàm (cùng chỗ
        # skill_cooldowns/skill_dice được commit) — biến `mortenax_hp_spend` giữ tuple
        # (hp_to_deduct, bloodfire_used) để dùng ở đó.
        # 🩸🔥 Mortenax Blade — commit THẬT SỰ khoản 20 Huyết Hỏa bypass (nếu đủ điều
        # kiện, xem mortenax_skill4_bypass_eligible ở gate Cooldown phía trên) — ĐẶT
        # NGAY TRƯỚC gate chi phí HP của Skill4 bên dưới (mortenax_hp_spend), để nếu
        # Skill4 CŨNG cần Huyết Hỏa cho chi phí HP của chính nó (skill_hp_cost), 2
        # khoản trừ luôn diễn ra ĐÚNG THỨ TỰ trên CÙNG kho Huyết Hỏa. `mortenax_skill4_bypassed`
        # dùng ở khối commit skill_cooldowns cuối hàm để KHÔNG đặt lại CD sau lần dùng
        # này (đúng spec "CD không bị Reset").
        mortenax_skill4_bypassed = False
        if mortenax_skill4_bypass_eligible:
            if not mortenax.spend_bloodfire_to_bypass_skill4_cooldown(player):
                # Cực hiếm (không có await nào ở giữa nên gần như không thể xảy ra) —
                # phòng hờ tuyệt đối, chặn lại y hệt lỗi Cooldown gốc, KHÔNG trừ gì.
                return {"ok": False, "reason": "cooldown", "skill": skill, "cooldown_remaining": cd_remaining}
            mortenax_skill4_bypassed = True

        mortenax_hp_spend = None
        if player["identity_key"] == MORTENAX_KEY:
            mortenax_cost = mortenax.skill_hp_cost(skill.name)
            if mortenax_cost is not None:
                mortenax_hp_spend = mortenax.spend_bloodfire_for_skill_cost(player, mortenax_cost)
                if mortenax_hp_spend is None:
                    return {"ok": False, "reason": "not_enough_hp", "skill": skill}

        skill_shin_active = is_shin_active(skill_status)  # 👁️ Chụp lại TRƯỚC khi roll.
        # 🎯 GIỮ LẠI `skill_hits` (list[bool] theo ĐÚNG index Coin) — dùng lại ở
        # gain_poise() bên dưới để cộng Poise ĐÚNG theo Coin thật sự Trúng (VD Ryōshū
        # "Tripleslash": [1,2,2]/Coin), KHÔNG roll lại (roll lại sẽ ra kết quả Trúng/
        # Trượt KHÁC lần roll dmg thật, làm Poise không khớp Coin nào đã thật sự gây
        # sát thương).
        # 🪙 Xu NGỬA/SẤP theo Sanity (P ngửa = 50% + SP) thay cho "Coin Hit 90%" cũ; Shin = toàn ngửa.
        # Sát thương gốc = Base Power + Coin Power x số ngửa (cộng dồn), xem clash_engine.attack_coins().
        skill_hits = [True] * skill.dice if skill_shin_active else flip_coins(skill.dice, player.get("sanity", 0))
        _skill_prof = clash_bridge.make_profile(skill.name, skill.dice, skill.dmg_min, skill.dmg_max, coin_types)
        self._rien_apply_phase(player, skill.name, _skill_prof)   # Rien Phase 1: số Phase 1 theo Unlock
        dmg = _engine_attack_coins(
            _skill_prof, [(i, t, False) for i, t in enumerate(_skill_prof.coin_types)], 0, flips=skill_hits,
        )["total_damage"]
        raw_skill_total = max(1, dmg)  # mốc để suy ra buff_mult (Power/Poise/Shin/... gộp lại) bên dưới.
        dmg = consume_power_bonus(skill_status, dmg)  # ⚡ Power: +10%/stack cho Skill KẾ TIẾP, tự reset về 0.
        dmg = round(dmg * damage_dealt_multiplier(skill_status))  # 🔺 Damage Up (lượt này)
        dmg, follow_up_triggered = self._apply_follow_up_bonus(player["identity_key"], skill.name, skill_status, dmg)  # 🔓 Follow-Up.
        dmg, poise_crit = roll_poise_crit(player, player["identity_key"], dmg)  # 🏹 Poise: % Nổ theo Stack HIỆN CÓ.
        # 🕸️ RYŌSHŪ — Afterimage Reverberation (xem ghi chú ở roll_attack()).
        if poise_crit:
            dmg = int(round(dmg * get_afterimage_reverberation_multiplier(player, player["identity_key"])))
        dmg, mang_crit = consume_mang_crit(skill_status, dmg)  # 望 Mang: x2 dmg, tiêu 1 stack nếu có.

        # 🩸🔥 Mortenax Blade — Flame Charge x3 dmg (bù cho việc rút HP để thi triển,
        # xem FLAME_CHARGE_DMG_MULTIPLIER) NHÂN vào dmg dice đã roll xong, TRƯỚC các
        # bonus flat cộng thêm bên dưới (Hardblood/Bloodied Hand — Mortenax không sở
        # hữu 2 kit đó nên không ảnh hưởng gì, chỉ để đúng vị trí "nhân trước, cộng
        # sau" nhất quán với Ardor/Ryōshū ngay phía dưới). "FACE ME" ngược lại LUÔN ép
        # dmg=0 — đây là Skill khiêu khích thuần Karma, KHÔNG gây sát thương thật dù
        # data/identities.py đã khai 0-0 DMG sẵn (ép cứng ở đây để an toàn 100% trước
        # mọi bonus dmg flat/% có thể cộng thêm từ nơi khác).
        if player["identity_key"] == MORTENAX_KEY:
            if skill.name == mortenax.FLAME_CHARGE_NAME:
                dmg *= mortenax.FLAME_CHARGE_DMG_MULTIPLIER
            elif skill.name == mortenax.FACE_ME_NAME:
                dmg = 0

        ardor_result = None
        if getattr(skill, "is_corrosion", False) and player["identity_key"] == "ardor blossom":
            opp_id = self.opponent_id(user_id)
            opp_status = ensure_status(self.players[opp_id])
            ardor_result = resolve_ardor_blossom_star(player, opp_status)
            dmg += ardor_result["dmg_bonus"]

        # =========================================================
        # 🕸️ RYŌSHŪ (Blade of the House of Spiders) — 6 wiring còn lại gắn NGAY TẠI
        # ĐÂY (cùng vị trí "id cụ thể xử lý riêng trên dmg", mirror hệt khối Ardor
        # Blossom Star ngay phía trên) — 1vs1 nên đối thủ LUÔN là opponent_id(user_id).
        # =========================================================
        ryoshu_poise_overflow = None
        if player["identity_key"] == "ryoshu blade":
            # 1) Entanglement — +5%/stack dmg CHO ĐÚNG Skill "Rend Space" (trả 1.0 nếu
            #    entanglement=0, LUÔN đúng trong PvP vì không có "đồng đội" nào để mất —
            #    xem ghi chú ở khối import đầu file).
            # ⚠️ MỚI — "Rend Space - Echoshear" (biến thể nâng cấp CÙNG SLOT) hưởng
            # ĐÚNG hiệu ứng Entanglement bonus như "Rend Space" gốc.
            if skill.name in (RYOSHU_S3_2_NAME, RYOSHU_S3_2B_ECHOSHEAR_NAME):
                dmg = int(round(dmg * entanglement_dmg_bonus(player, player["identity_key"])))

            opp_id_ryoshu = self.opponent_id(user_id)
            if opp_id_ryoshu is not None:
                opp_status_ryoshu = ensure_status(self.players[opp_id_ryoshu])
                # 2) Bladetrail [Afterimage] — "Tripleslash" trúng đích -> gắn debuff
                #    +1%dmg Slash nhận/10 stack lên đối thủ (trần 100 stack). NHÂN hệ số
                #    này vào dmg thật (cho BẤT KỲ ai gây Slash lên mục tiêu, không riêng
                #    Ryōshū) được wire ở _apply_resist_to_damage() — điểm chèn DUY NHẤT
                #    dùng chung mọi nhánh trừ HP trong file này.
                # ⚠️ MỚI — "Tripleslash - Echoshear" (biến thể nâng cấp CÙNG SLOT) hưởng
                #    ĐÚNG hiệu ứng Bladetrail + DSB như "Tripleslash" gốc.
                if skill.name in ("Tripleslash", RYOSHU_S2_2_ECHOSHEAR_NAME):
                    inflict_bladetrail(opp_status_ryoshu, amount=10)
                    # +10 DSB TRÊN CHÍNH player — tài nguyên RIÊNG, KHÁC stack Bladetrail
                    # vừa gắn lên đối thủ ở dòng trên (xem khối "DIHUI STAR'S BLADE" đầu file).
                    gain_dsb_with_araya(player, 10)
                # 3) Phantom Trace — "Inevitable Termination" trúng đích -> gắn cờ, tiêu
                #    thụ ở ĐÒN THƯỜNG (roll_attack) kế tiếp của chính Ryōshū.
                if skill.name == "Inevitable Termination":
                    apply_phantom_trace(opp_status_ryoshu)

            # 5) Entanglement cap + 7) Shin (心) — ⚠️ ĐÃ CHUYỂN HẲN sang auto-trigger cuối
            #    lượt (xem _maybe_ryoshu_dihui_auto_trigger() + khối "DIHUI STAR'S BLADE"
            #    ở đầu file) — "Rend Space - String Connection" (S3-3) giờ KHÔNG còn dùng
            #    tay được nữa (roll_skill() chặn ngay từ đầu với reason "ryoshu_locked"),
            #    nên nhánh "if skill.name == ..." ở đây sẽ KHÔNG BAO GIỜ chạy tới — giữ lại
            #    raise_entanglement_cap()/apply_shin() thật ở _maybe_ryoshu_dihui_auto_trigger()
            #    thay vì ở đây (chỗ cũ, đã lỗi thời — xem lịch sử SỬA ở comment gốc bị thay).

            # 4) Poise Overflow + 6) Entangled Life — CHỈ áp dụng cho Skill Ăn Mòn thật
            #    "Great Trichiliocosm (Ăn Mòn)" (is_corrosion=True khi player["corroded"]
            #    và đang dùng skill Ăn Mòn). Entangled Life TIÊU trước (nhân dmg gốc,
            #    giống "[Coin Start]" thật diễn ra trước "[Before Attack]" của Poise
            #    Overflow), rồi mới TÍCH stack mới cho lần dùng EGO/Skill Ăn Mòn KẾ TIẾP
            #    (khớp thật "[Attack End] Gain 33 Entangled Life").
            if getattr(skill, "is_corrosion", False):
                dmg = int(round(dmg * consume_entangled_life_multiplier(player, player["identity_key"])))
                gain_entangled_life(player, player["identity_key"])
                consumed, heal, dmg_mult = apply_corrosion_poise_overflow(player, player["identity_key"])
                if consumed > 0:
                    dmg = int(round(dmg * dmg_mult))
                    ryoshu_poise_overflow = {"consumed": consumed, "heal": heal}

        # 🕷️ RODION — hệ số dmg + tiêu Acceleration Round (mirror dungeon_battle.py). Đặt TRƯỚC
        # gain_poise() để Poise của Skill này tính trên cùng 1 lần dùng.
        if player["identity_key"] == rodion.RODION_KEY and skill.name in rodion.BASE_SKILLS:
            _rod_opp_id = self.opponent_id(user_id)
            if _rod_opp_id is not None and _rod_opp_id in self.players:
                rodion.begin_skill(player, skill.name)
                _rod_target = self.players[_rod_opp_id]
                player["rodion_last_target"] = _rod_opp_id  # Game Target lượt sau
                _rod_status = ensure_status(_rod_target)
                _rod_mods = rodion.la_spada_modifiers(
                    player, skill.name,
                    rodion.read_status_amount(_rod_status, "burn"),
                    rodion.read_status_amount(_rod_status, "shield") > 0,
                )
                _rod_mult = _rod_mods["dmg_mult"] * rodion.game_target_multiplier(skill.name, _rod_target)
                _rod_mult *= rodion.shin_dmg_multiplier(player)  # 💢 Shin - Disgrace: +3% dmg / 3 Poise (tối đa 15%)
                # Coin Power chờ cho Clash: La Spada (Skill 3 còn Round) + theo Burn/Tremor/Game Target.
                # Tính TRƯỚC khi tiêu Round (La Spada đọc số Round hiện có).
                player["rodion_cp_pending"] = _rod_mods["coin_power"] + rodion.dots_coin_power(
                    skill.name,
                    rodion.read_status_amount(_rod_status, "burn"),
                    rodion.read_status_amount(_rod_status, "tremor"),
                    rodion.has_game_target(_rod_target),
                )
                if skill.name == rodion.SKILL_CERVO:
                    player["rodion_cp_pending"] += rodion.cervo_overheat_bonus(player)["final_power"]  # Overheat: Final Power +2
                _rod_poise = 0
                if skill.name == rodion.SKILL_GLADLY:
                    _rod_poise = rodion.spend_acceleration_round(player, 2)[1]
                elif skill.name == rodion.SKILL_ELEFANTE:
                    rodion.lose_eye(player, 10)
                    _rod_poise = rodion.elefante_plan(player)["poise"]
                elif skill.name == rodion.SKILL_DISPOSAL:
                    _rod_mult *= rodion.disposal_dmg_multiplier(_rod_target)
                    _rod_plan = rodion.disposal_plan(player)
                    _rod_mult *= _rod_plan["dmg_mult"]
                    _rod_poise = _rod_plan["poise"]
                    player["rodion_disposal_ready"] = False
                rodion.add_poise(player, _rod_poise, _rod_poise_cfg(player["identity_key"]).get("max_stack", _ROD_POISE_MAX))
                dmg = int(round(dmg * _rod_mult))

        hardblood_variant = get_hardblood_variant(player["identity_key"], skill.name, player.get("hardblood", 0))
        display_skill_name = skill.name
        hardblood_image_url = ""
        if hardblood_variant:
            dmg += hardblood_variant["dmg_bonus"]
            display_skill_name = hardblood_variant["name"]
            hardblood_image_url = hardblood_variant["image_url"]

        bloodied_hand_stage = get_bloodied_hand_stage(player["identity_key"], player["hp"], player["max_hp"])
        bloodied_hand_image_url = ""
        if has_bloodied_hand(player["identity_key"]) and bloodied_hand_stage > 1:
            dmg += get_bloodied_hand_dmg_bonus(player["identity_key"], bloodied_hand_stage)
            bloodied_hand_image_url = get_bloodied_hand_skill_image(player["identity_key"], bloodied_hand_stage, skill.name)

        # 🍀 Lucky Coin — MỖI Coin Lucky trong Skill tự roll ĐỘC LẬP 5%, mỗi lần trúng
        # nhân dồn thêm x5 (SAU khi mọi bonus khác — Shin/Power/Follow-Up/Poise/Mang/
        # Hardblood/Bloodied Hand — đã cộng dồn hết vào `dmg`, để x5 áp lên đúng con số
        # cuối cùng, không bị bonus cộng sau đè lên).
        # (coin_types đã lấy sẵn ở gate Follow-Up phía trên, tái dùng luôn — không getattr lại.)
        dmg, lucky_triggered = roll_lucky_damage_multi(dmg, coin_types)

        self._record_coin_trigger(user_id, display_skill_name, skill_shin_active, mang_crit, dmg, poise_crit)

        # buff_mult = tổng hệ số buff đã nhân/cộng vào dmg so với mốc gốc -> dùng làm "dynamic
        # modifier" khi bên THẮNG Clash tung lại xu (xem _clash_resolve_damage()). dmg<=0 -> 0.
        _buff_mult = (dmg / raw_skill_total) if dmg > 0 else 0.0
        player["action"] = {
            "type": "skill", "value": dmg, "skill_name": display_skill_name,
            "dmg_min": skill.dmg_min, "dmg_max": skill.dmg_max, "buff_mult": _buff_mult,
            "is_corrosion_skill": getattr(skill, "is_corrosion", False),
            "hardblood_image_url": hardblood_image_url,
            "bloodied_hand_stage": bloodied_hand_stage,
            "bloodied_hand_image_url": bloodied_hand_image_url,
            "mang_crit": mang_crit,
            "poise_crit": poise_crit,
            "follow_up_triggered": follow_up_triggered,
            "coin_types": coin_types,
            # 🛡️ Số Coin (Dice) của CHÍNH Skill này — dùng ở resolve_clash_loss_damage_multi()
            # khi thua Clash: MỖI Coin Unbreakable trong `coin_types` ép Power về 1 (khớp
            # cơ chế thật Limbus Company), KHÔNG còn tính theo % của `value` (dmg đã roll).
            "dice": dice_cost,
            "lucky_triggered": lucky_triggered,
            "target_part": target_part,  # 🦾 xem ghi chú ở roll_attack()
            # 🕸️ RYŌSHŪ — None với mọi Skill khác/id khác, xem khối wiring phía trên.
            "ryoshu_poise_overflow": ryoshu_poise_overflow,
        }
        if skill.cooldown > 0 and not mortenax_skill4_bypassed:
            player["skill_cooldowns"][skill.name] = skill.cooldown
        player["skill_dice"] = current_dice - dice_cost
        self.add_dice()
        gain_hardblood(player, player["identity_key"])
        gain_poise(player, player["identity_key"], skill_name=skill.name, hits=skill_hits)  # 🎯 Poise theo Coin thật sự trúng (nếu id có khai báo).

        # 🩸🔥 Mortenax Blade — COMMIT chi phí HP đã gate ở trên (Huyết Hỏa/HP thật) +
        # tự cộng Karma cho 2 Skill Phase 2 gõ tay ("A Rain of Blades Seals Fate"/
        # "FACE ME") — ĐẶT SAU MỌI GATE có thể return sớm trong hàm này, khớp đúng vị
        # trí commit skill_dice/skill_cooldowns ngay phía trên (không còn nhánh nào
        # phía sau có thể fail nữa, an toàn để trừ HP thật ở đây).
        if mortenax_hp_spend is not None:
            player["hp"] -= mortenax_hp_spend[0]
            # 🩸 HP THẬT SỰ mất để trả phí Skill (Flame Charge/Skill4) cũng phải tính
            # vào Huyết Hỏa, ĐÚNG spec "mỗi hp đã mất sẽ tăng thêm 1 tầng Huyết Hỏa" —
            # KHÔNG phân biệt mất HP vì bị đánh hay vì tự trả phí Skill. Phần đã trả
            # bằng Huyết Hỏa (mortenax_hp_spend[1]) KHÔNG tính, vì đó không phải "mất
            # máu" thật. Trước bản vá này, HP tự trừ để dùng Skill "bốc hơi", không
            # sinh Huyết Hỏa nào cả — chỉ đòn từ quái/đối thủ (qua _deal_damage()) mới
            # tính, gây lệch với spec.
            mortenax.add_bloodfire(player, mortenax_hp_spend[0])
        if player["identity_key"] == MORTENAX_KEY:
            if skill.name == mortenax.SKILL4_NAME:
                mortenax.gain_karma_on_skill4_use(player, key_field="identity_key")
            elif skill.name == mortenax.FACE_ME_NAME:
                mortenax.activate_face_me(player)
            elif skill.name == mortenax.FLAME_CHARGE_NAME:
                mortenax.gain_karma_on_flame_charge_use(player)
                # 🩸 BUGFIX (28/08/2026): thiếu gọi drain_flame_charge_sanity() — Flame
                # Charge ĐÚNG spec phải trừ thêm 10 Tinh Thần mỗi lần dùng (ĐỘC LẬP với
                # chi phí HP/Huyết Hỏa ở trên), nhưng nhánh này TRƯỚC ĐÂY chỉ gọi
                # gain_karma_on_flame_charge_use() — Tinh Thần không hề bị trừ dù UI vẫn
                # hiển thị đúng số hiện có (player["sanity"] chỉ đơn giản chưa bị sửa).
                mortenax.drain_flame_charge_sanity(player)
            elif skill.name == mortenax.BLOOD_FEAST_NAME:
                mortenax.apply_blood_feast_effect(player, dmg)

        # 🕸️ RYŌSHŪ — vừa dùng ĐÚNG lượt "Rend Space" (S3-2) mở khoá tạm thời -> tiêu
        # ngay cơ hội này, khoá lại bình thường (đúng ý "mở khoá 1 lượt" của nguồn thật).
        if player["identity_key"] == RYOSHU_BLADE_KEY and skill.name == RYOSHU_S3_2_NAME:
            player["ryoshu_rend_unlocked"] = False

        if player.get("ego_awakened") and get_manifest_skill_effect(player["identity_key"]) == "block_crush":
            m_skill = get_manifest_skill(player["identity_key"])
            if m_skill is not None and skill.name == m_skill.name:
                opp_id = self.opponent_id(user_id)
                self.players[opp_id]["block_debuff_stacks"] = self.players[opp_id].get("block_debuff_stacks", 0) + 1

        return {
            "ok": True, "skill": skill, "damage": dmg, "ardor": ardor_result,
            "hardblood_variant": hardblood_variant, "display_skill_name": display_skill_name,
            "bloodied_hand_stage": bloodied_hand_stage,
            "bloodied_hand_dmg_bonus": get_bloodied_hand_dmg_bonus(player["identity_key"], bloodied_hand_stage),
            "poise_crit": poise_crit,
            "coin_types": coin_types,
            "lucky_triggered": lucky_triggered,
            "mang_crit": mang_crit,
            "follow_up_triggered": follow_up_triggered,
            "ryoshu_poise_overflow": ryoshu_poise_overflow,
        }

    def _maybe_bloodied_hand_effect(self, attacker_id, target_id, action, logs):
        if action.get("type") != "skill" or action.get("is_corrosion_skill"):
            return
        attacker = self.players[attacker_id]
        stage = action.get("bloodied_hand_stage", 1)
        if not bloodied_hand_inflicts_rupture_bleed(attacker["identity_key"], stage):
            return
        target = self.players[target_id]
        if target["hp"] <= 0:
            return
        target_status = ensure_status(target)
        apply_bloodied_hand_rupture_bleed(target_status)
        logs.append(f"☣️ **{target['name']}** bị **Rách Da (Rupture) + Chảy Máu** bởi Bloodied Hand III của **{attacker['name']}**!")

    def _maybe_burn(self, attacker_id, target_id, action, logs):
        attacker = self.players[attacker_id]
        if not should_apply_flat_burn(attacker["identity"], action["type"], action.get("is_corrosion", False)):
            return
        target = self.players[target_id]
        if target["hp"] <= 0:
            return
        target_status = ensure_status(target)
        apply_flat_burn(target_status)
        logs.append(f"🔥 **{target['name']}** bị nhiễm **Thiêu Đốt** bởi đòn đánh của **{attacker['name']}**!")

    def _rodion_activate_defense(self, rod_id, atk_id, kind: str) -> None:
        """🕷️ Rodion — chạy [On Use] của "Fuck Off!" (kind="block") / "Precognition" (kind="evade")
        ĐÚNG 1 LẦN mỗi lần bấm, khi đối thủ thật sự nhắm vào Rodion. Không ai đánh -> không tốn gì."""
        player = self.players[rod_id]
        if player.get("identity_key") != rodion.RODION_KEY:
            return
        if player.get("rodion_def_pending") != kind or player.get("rodion_def_activated"):
            return
        player["rodion_def_activated"] = True
        if kind == "block":
            _st = ensure_status(self.players[atk_id])
            rodion.fuck_off_use(player, rodion.read_status_amount(_st, "burn"),
                                rodion.read_status_amount(_st, "tremor"))
        else:
            _pc = rodion.precog_use(player)
            rodion.add_poise(player, _pc["poise"], _rod_poise_cfg(player["identity_key"]).get("max_stack", _ROD_POISE_MAX))

    def _rodion_fo_power(self, player) -> int:
        """🕷️ Rodion — Final Power của Defense "Fuck Off!" (cộng vào Power Clash của Block)."""
        if player.get("identity_key") == rodion.RODION_KEY and rodion.is_fuck_off_active(player):
            return player.get("rodion_fo_final_power", 0)
        return 0

    def _rodion_precog_counter(self, rod_id, atk_id, logs) -> None:
        """🕷️ Rodion — né sạch Skill: phản đòn bằng sát thương RIÊNG của Precognition (1 lần/lượt)."""
        rod, atk = self.players[rod_id], self.players[atk_id]
        if rod["hp"] <= 0 or atk["hp"] <= 0 or not rodion.precog_counter_ready(rod):
            return
        rolls = rodion.precog_counter_rolls()
        act = {"type": "skill", "skill_name": "Precognition", "dice": len(rolls)}
        dmg = self._apply_resist_to_damage(rod_id, atk_id, sum(rolls), act)
        dmg = round(dmg * incoming_damage_multiplier(ensure_status(atk)))
        logs.append(f"🐇 **{rod['name']}** — Precognition phản đòn {len(rolls)} Coin lên **{atk['name']}**, gây **{dmg}** sát thương!")
        self._deal_damage(atk_id, dmg, None, logs, is_skill_type=True)

    def _rodion_clash_power(self, player, act) -> int:
        """🕷️ Rodion — Coin Power cộng thêm cho Clash (đã tính lúc dùng Skill, xem roll_skill())."""
        if player.get("identity_key") == rodion.RODION_KEY and act and act.get("type") == "skill":
            return player.get("rodion_cp_pending", 0)
        return 0

    def _rodion_turn_start(self, uid, logs) -> None:
        """🕷️ Rodion — Turn Start (Overheat +10 Eye, Shin - Disgrace, Game Target nếu Disposal
        sẵn sàng). Mirror core/dungeon_battle.py. `enemies` = các đối phương còn sống."""
        p = self.players.get(uid)
        if not p or p.get("identity_key") != rodion.RODION_KEY or p["hp"] <= 0:
            return
        enemies = {}
        for oid in self.opponents_of(uid):
            if oid in self.players and self.players[oid]["hp"] > 0:
                enemies[oid] = self.players[oid]
        logs.extend(rodion.turn_start(p, enemies))
        if p.get("rodion_shin_active"):  # 💢 ảnh embed lúc Shin - Disgrace vừa kích hoạt (cogs/combat.py đọc evt["title"]/["description"])
            self.coin_trigger_events.append({
                "kind": "shin", "name": p["name"],
                "image_url": p["identity"].shin_image_url or p["identity"].image_url,
                "action_label": "Shin - Disgrace", "dmg": 0,
                "title": "💢 Shin (心) - Disgrace Kích Hoạt!",
                "description": f"**{p['name']}** nổi giận — Speed +1, Base Skill gây thêm Bỏng + Chấn Động, +dmg theo Poise trong lượt này!",
            })

    def _process_dot(self, player, logs):
        # ⚙️ Từ bản wiring status_effects.py: gộp Burn/Bleed (hành vi CŨ, không đổi công
        # thức) với 4 DoT/burst MỚI (Poison/Rupture/Tremor/Sink) qua đúng 1 hàm dùng
        # chung với core/dungeon_battle.py — xem core/status_effects.py::tick_all_dots().
        promote_next_turn(ensure_status(player))  # đầu lượt: hiệu ứng "lượt sau" thành hiệu lực
        rien_state.tick_weapon_debuffs(ensure_status(player))   # Fragility theo loại / Defense Level Down do vũ khí Rien: hết hạn đầu lượt
        if player.get("identity_key") == rien_kit.RIEN_KEY:
            self._rien_turn_start(player, logs)
        tick_all_dots(player, logs)

    def _rien_turn_start(self, player: dict, logs: list) -> None:
        """🕷️ [Turn Start] của Rien trong PvP (mirror rien_state.begin_turn, bỏ phần boss: Procuration/Furioso tự động).
        Prescript's Target = đối thủ duy nhất. Device I-IV theo Unlock (Phase 2: Warning). Karmic/Shin/Sizzling qua
        turn_start_effects, rồi hiệu ứng Panic [Imitation of a Father]."""
        s = rien_state.state(player)
        s["turn_no"] += 1
        s.update(executed=False, powerful_used=False, furioso_turn=False, lost_clash=False, ind_lost=[], remember_lost=False,
                 hit_target=False, aimed=False, attack_count=0, target_killed=False, wp_uses={})
        player["dot_taken_mult"] = rien_state.dot_taken_mult(player)   # Phase 1: -50%, Phase 2: -75% Tremor/Rupture/Sink
        if s["pending_karmic"]:
            rien_state.add_fortuna(player, s["pending_karmic"])
            logs.append(f"🕷️ Unlock: nhận {s['pending_karmic']} Karmic Consequence")
            s["pending_karmic"] = 0
        if player.get("phase", 1) == 2:
            logs.extend(rien_state.turn_start(player))   # Indulgence mỗi 2 lượt từ sau khi đổi Phase 2
        uid = next((k for k, v in self.players.items() if v is player), None)
        try:
            s["target"] = self.opponent_id(uid) if uid is not None else None
        except Exception:
            s["target"] = None
        s["device"] = 0 if player.get("phase", 1) == 2 else min(4, 1 + s["unlock"])
        _tn = (self.players.get(s["target"]) or {}).get("name") if s.get("target") is not None else None
        logs.append(rien_state.device_directive(player, _tn))
        if player.get("phase", 1) != 2:
            prot = 0
        if player.get("phase", 1) == 2:
            prot = max(0, min(s["grace"], rien_state.GRACE_MAX) - rien_state.fortuna(player) // 20)
            if prot:
                st = ensure_status(player)
                st["shield"] = st.get("shield", 0) + prot
                logs.append(f"🛡️ Grace of the Prescript {s['grace']}: +{prot} Protection")
        logs.extend(rien_state.turn_start_effects(player, self.turn))   # Karmic, Sizzling Wound, Shin
        # 😵 Panic Type [Imitation of a Father]: Low Morale (SP < 0) 5 Burn + 5 Bleed; Panic (SP <= -20) 5 Burn +3 Count, 5 Bleed +3 Count
        sp = player.get("sanity", 0)
        if sp < 0:
            n = 8 if sp <= -20 else 5
            st = ensure_status(player)
            st["burn"] = st.get("burn", 0) + n
            st["bleed"] = st.get("bleed", 0) + n
            logs.append(f"😵 {'Panic' if sp <= -20 else 'Low Morale'} [Imitation of a Father]: +{n} Burn, +{n} Bleed")

    def _rien_turn_end(self, p_ids, logs: list) -> None:
        """🕷️ Cuối lượt của Rien trong PvP: Undertake Prescript (hồi SP/Grace hoặc Karmic), hậu quả Furioso, Shin sau đòn mạnh,
        Unlock theo HP/lượt, [Attack End] mất SP vì Mang, Panic Recovery (SP về 0 nếu đang Panic)."""
        for uid in p_ids:
            e = self.players[uid]
            if e.get("identity_key") != rien_kit.RIEN_KEY or e.get("hp", 0) <= 0:
                continue
            _rs = rien_state.state(e)
            _loss = _rs.pop("pending_sp_loss", 0)
            if _loss:
                e["sanity"] = max(-45, e.get("sanity", 0) - _loss)
                logs.append(f"🕷️ [Attack End] Rien sinh Mang nên mất {_loss} SP (còn {e['sanity']})")
            tgt = _rs.get("target")
            _was_panic = e.get("sanity", 0) <= -20   # Panic Recovery xét theo trạng thái lúc bắt đầu Turn End
            out = rien_state.end_turn(e)
            logs.extend(out["logs"])
            if out.get("shin_gained"):
                self.coin_trigger_events.append({"kind": "shin", "name": e["name"], "image_url": rien_kit.RIEN_SHIN_URL or None,
                    "title": "👁️ Shin (心) - Rien",
                    "description": f"**{e['name']}** nhận **Shin (心) - Rien** sau đòn mạnh đầu tiên."})
            if out.get("heal_sp"):
                e["sanity"] = min(45, e.get("sanity", 0) + out["heal_sp"])
            if out["target_power_up"] and tgt in self.players:
                queue_next_turn(ensure_status(self.players[tgt]), "power_up", out["target_power_up"])
            if out["fragile"]:
                queue_next_turn(ensure_status(e), "fragile", out["fragile"])
                queue_next_turn(ensure_status(e), "power_down", out["power_down"])
            if _was_panic:   # Panic Recovery: Turn End, đang Panic -> SP về 0 (sau cả hồi SP của Undertake Prescript/Unlock)
                e["sanity"] = 0
                logs.append("💠 Panic Recovery: Rien thoát Panic, SP về 0")

    def _rien_level_mod(self, dealer: dict, target: dict, act: dict) -> float:
        """Static modifier (Offense Level - Defense Level) / (|chênh| + 25). CHỈ khi Rien là bên đánh hoặc bên bị đánh.
        Rien đánh: Level skill (rien_kit.offense_level, theo Unlock) + Mask/Sizzling -5 + Offense Level Up. Rien bị đánh:
        Defense Level 88 (+Unlock Phase 1, -5 Mask/Sizzling, -Karmic//10). Bên kia dùng ATK/DEF Level của Identity.
        Lỗi/thiếu dữ liệu -> 0."""
        try:
            d_rien = dealer.get("identity_key") == rien_kit.RIEN_KEY
            t_rien = target.get("identity_key") == rien_kit.RIEN_KEY
            if not (d_rien or t_rien):
                return 0.0
            name = act.get("skill_name")
            if d_rien and name in rien_kit.all_names():
                ol = rien_kit.offense_level(name, rien_kit.phase_of(dealer), rien_state.unlock_stage(dealer))
            else:
                ol = identity_atk_level(dealer["identity"], ranged=dealer.get("ranged_form", False))
            if d_rien:
                ol += rien_state.offense_level_mod(dealer)
            if t_rien:
                dl = rien_state.defense_level(target)
            else:
                dl = identity_def_level(target["identity"]) - int(ensure_status(target).get("def_lvl_down", 0))
            return float(_level_dmg_mod(int(ol), int(dl)))
        except Exception:
            return 0.0

    def _rien_unopposed_damage(self, uid, opp_id, action: dict, dmg: int) -> int:
        """Đòn MỘT CHIỀU của Rien: tung xu thật (vũ khí từng xu, Shin, Grace, Level, [On Use]/[On Hit]) thay cho sát thương
        tính sẵn. Remember This: Coin Power +2 và +50% sát thương khi không bị Clash. Rien bị đánh một chiều: -50% (P1) / -75% (P2)."""
        att, tgt = self.players[uid], self.players[opp_id]
        if att.get("identity_key") == rien_kit.RIEN_KEY and action.get("type") == "skill" \
                and action.get("skill_name") in rien_kit.all_names() and action.get("value", 0) > 0:
            try:
                prof = self._clash_profile(uid, action)
                rsk = rien_kit.effective_skill(action["skill_name"], rien_kit.phase_of(att), rien_state.unlock_stage(att))
                if rsk.get("only_ryoshu_clash"):
                    prof.coin_power += rien_state.INDULGENCE_COIN_POWER
                    action["buff_mult"] = (action.get("buff_mult") or 1.0) * (1.0 + rien_state.INDULGENCE_DAMAGE)
                    action.setdefault("effect_logs", []).append("[Unopposed] Coin Power +2, +50% sát thương")
                res = {"slots": {"a": [{"state": "alive", "coin_type": t} for t in prof.coin_types], "b": []}, "clash_count": 0}
                out = self._clash_attack_one(uid, opp_id, action, prof, res, "a", is_winner=True, unopposed=True)
                if out["attack"] is not None:
                    dmg = out["total"]
            except Exception:
                pass   # lỗi bất ngờ -> giữ sát thương tính sẵn
        if tgt.get("identity_key") == rien_kit.RIEN_KEY:
            dmg = round(dmg * rien_state.unopposed_taken_mult(tgt))
        return int(dmg)

    def _rien_furioso_clash_fx(self, dealer: dict, target: dict, act: dict, rsk: dict, is_winner: bool) -> None:
        """🕷️ Furioso [Clash Win]/[Clash Lose] (wiki): thắng -> Bleed/Bind/Fragile lượt sau lên mục tiêu (+Poise); thua -> Damage Down +
        Paralyze cho Rien. Thua: đòn không Stagger/Sinking (nhánh bên thua không check Stagger)."""
        # 🕷️ Furioso [Clash Win]/[Clash Lose] (wiki): thắng -> Bleed/Bind/Fragile lượt sau lên mục tiêu (+Poise);
        # thua -> Damage Down + Paralyze cho Rien. Thua: đòn không Stagger/Sinking (loser branch không check Stagger).
        _fz = rsk["furioso"]
        if is_winner:
            _bl, _bi, _fr = _fz["win"]
            _ts = ensure_status(target)
            _ts["bleed"] = _ts.get("bleed", 0) + _bl
            queue_next_turn(_ts, "bind", _bi)
            queue_next_turn(_ts, "fragile", _fr)
            if _fz.get("win_poise"):
                dealer["poise"] = min(rien_state.POISE_CAP, dealer.get("poise", 0) + _fz["win_poise"])
                act.setdefault("effect_logs", []).append(f"[Clash Win] +{_fz['win_poise']} Poise (gồm Count)")
            act.setdefault("effect_logs", []).append(f"[Clash Win] Attack End: {_bl} Bleed, {_bi} Bind, {_fr} Fragile lượt sau lên {target.get('name', 'mục tiêu')}")
        else:
            _dd, _pa = _fz["lose"]
            _ds = ensure_status(dealer)
            _ds["dmg_down"] = _ds.get("dmg_down", 0) + _dd
            _ds["paralyze"] = _ds.get("paralyze", 0) + _pa
            act["no_stagger"] = True
            act.setdefault("effect_logs", []).append(f"[Clash Lose] +{_dd} Damage Down, +{_pa} Paralyze; không gây Stagger/Sinking")

    def _rien_note_damage(self, target_uid, dmg) -> None:
        """Rien vừa gây sát thương lên đối thủ -> đếm cho Prescript: [Device] (trúng / hạ Prescript's Target, số đòn)."""
        if dmg <= 0 or getattr(self, "is_squad_mode", False):
            return
        try:
            atk_id = self.opponent_id(target_uid)
        except Exception:
            return
        atk = self.players.get(atk_id)
        if not atk or atk_id == target_uid or atk.get("identity_key") != rien_kit.RIEN_KEY:
            return
        rien_state.note_aim(atk, True)
        rien_state.note_hit(atk, target_uid, self.players[target_uid].get("hp", 0) - dmg <= 0)

    def _rien_weapon_hook(self, dealer: dict, rsk: dict, target: dict, res: dict, side: str, type_mult: float, picks: list):
        """🗡️ coin_hook cho Oracle Device [Caduceus] (mirror dungeon_battle._rien_weapon_hook): mỗi xu bốc 1 trong 9 vũ khí
        (ghi vào `picks`). Skill thường: loại bốc theo trọng số (Fortuna cao -> ít cùng loại), Furioso: đủ 9 vũ khí khác nhau,
        Remember This: bốc đều. Sát thương cộng theo vũ khí, Fragility theo loại, kháng theo loại vũ khí, Scythe chắc chắn Crit."""
        phase = 2 if rien_kit.phase_of(dealer) == 2 else 1
        fur = rien_kit.furioso_weapon_order() if rsk.get("furioso") else None
        weights = None
        if not fur and rsk["weapon"] != (0, 0):
            weights = rien_kit.weapon_weights(rsk["type"], rien_state.fortuna(dealer), uniform=bool(rsk.get("uniform_weapons")))
        base_res = clash_bridge.resist_modifier(type_mult)
        tstat = ensure_status(target)
        n = [0]

        def hook(idx):
            if fur:
                key = fur[n[0] % len(fur)]
            elif weights is not None:
                key = rien_kit.pick_weapon(_roll_coin_weapon(weights))
            else:
                key = rien_kit.pick_weapon(None)
            n[0] += 1
            picks.append(key)
            wtype = rien_kit.WEAPON_TYPE[key]
            wfx = rien_kit.weapon_fx(key, phase)
            res_mod = clash_bridge.resist_modifier(_resist_for_type(target["identity"], wtype))
            dyn = wfx.get("dmg", 0.0) + 0.10 * min(10, int(tstat.get("frag_" + wtype, 0)))
            if weights is not None:
                dyn += _weapon_match_bonus(wtype, rsk["type"], rsk["weapon"][0], rsk["weapon"][1])
            d = {"damage_type": wtype, "static": res_mod - base_res, "dynamic": dyn}
            if wfx.get("crit"):
                try:
                    cracked = res["slots"][side][idx]["state"] == "cracked"
                except Exception:
                    cracked = False
                if not cracked:
                    d["static"] += 0.20
                    d["crit"] = True
            return d
        return hook

    # -----------------------------------------------------------------------
    # ☣️ STATUS KIT — áp hiệu ứng đặc biệt (data/status_kit.py) khi 1 Skill/EGO của 1
    # trong 12 Identity đã map TRÚNG ĐÍCH. Gọi cạnh _maybe_burn()/
    # _maybe_bloodied_hand_effect() ở mọi điểm giải quyết sát thương trong resolve_turn.
    # -----------------------------------------------------------------------
    def _apply_status_kit_effect(self, effect: dict, attacker_id, target_id, logs) -> None:
        kind = effect.get("effect")
        chance = effect.get("chance")
        if chance is not None and random.random() >= chance:
            return  # Kit có "chance" (VD Boss The Black Silence/Rien) — không trúng lần này.

        target_side = effect.get("target", "enemy")
        # PvP 1vs1 không có đồng đội thật -> "self"/"ally_highest_hp" đều quy về CHÍNH
        # người dùng Skill (xem ghi chú confidence:low ở ANGELICA_KIT/data/status_kit.py).
        owner_id = attacker_id if target_side in ("self", "ally_highest_hp") else target_id
        owner = self.players[owner_id]
        if owner["hp"] <= 0:
            return
        status = ensure_status(owner)
        name = owner["name"]

        if kind == "bleed":
            amt = effect.get("amount", 1)
            gain_bleed(status, amt)
            logs.append(f"🩸 **{name}** bị nhiễm thêm **{amt}** Chảy Máu!")
        elif kind == "burn":
            amt = effect.get("amount", 1)
            gain_burn(status, amt)
            logs.append(f"🔥 **{name}** bị nhiễm thêm **{amt}** Thiêu Đốt!")
        elif kind == "poison":
            amt = effect.get("amount", 1)
            gain_poison(status, amt)
            logs.append(f"☠️ **{name}** bị nhiễm thêm **{amt}** Độc!")
        elif kind == "rupture":
            amt = effect.get("amount", 1)
            gain_rupture(status, amt)
            logs.append(f"💢 **{name}** bị nhiễm thêm **{amt}** Rách Da (Rupture)!")
        elif kind == "tremor":
            amt = effect.get("amount", 1)
            gain_tremor(status, amt)
            logs.append(f"🌋 **{name}** tích thêm **{amt}** Chấn Động (Tremor)!")
        elif kind == "sink":
            amt = effect.get("amount", 1)
            gain_sink(status, amt)
            logs.append(f"🌊 **{name}** tích thêm **{amt}** Chìm Đắm (Sink)!")
        elif kind == "fragile":
            turns = effect.get("turns", 3)
            apply_fragile(status, turns)
            logs.append(f"💔 **{name}** trở nên **Dễ Vỡ (Fragile)** trong {turns} lượt (+10% dmg nhận từ Attack/Skill)!")
        elif kind == "freeze":
            turns = effect.get("turns", 1)
            apply_freeze(status, turns)
            logs.append(f"❄️ **{name}** bị **Đóng Băng (Freeze)** — mất {turns} lượt hành động kế tiếp!")
        elif kind == "power":
            stacks = effect.get("stacks", 1)
            gain_power(status, stacks)
            logs.append(f"⚡ **{name}** tích thêm **{stacks}** Sức Mạnh (Power) cho Skill kế tiếp!")
        elif kind == "heal":
            stacks = effect.get("stacks", 1)
            gain_heal_stack(status, stacks)
            healed = trigger_heal(status, owner)
            if healed > 0:
                logs.append(f"💚 **{name}** hồi lại **{healed}** HP nhờ Hiệu Ứng Hồi Phục!")
        elif kind == "follow_up":
            grant_follow_up(status)
            logs.append(f"🔓 **{name}** vừa mở khoá 1 **Skill Follow-Up**!")
        elif kind == "shin":
            turns = effect.get("turns", 3)
            apply_shin(status, turns)
            logs.append(f"👁️ **{name}** kích hoạt **Shin (心)** — luôn roll giá trị TỐI ĐA khi Attack/Block/Skill trong {turns} lượt!")
        elif kind == "mang":
            # 望 Mang: cộng stack (điều kiện kích hoạt do từng kit tự khai báo, hiện chỉ
            # RIEN_KIT::on_ego bật dòng này — xem data/status_kit.py). Stack được TIÊU THỤ
            # (x2 dmg) ở đúng lượt roll_attack()/use_skill() KẾ TIẾP của chính chủ stack
            # (xem consume_mang_crit() gọi trong 2 hàm đó), không phải ở đây.
            amt = effect.get("amount", 1)
            gain_mang(status, amt)
            logs.append(f"👹 **{name}** tích **{amt}** Mang (望) — đòn tới sẽ Chí Mạng (x2 dmg)!")
        elif kind == "bind":
            # ⛓️ Bind (Trói) — MỚI, hiện chỉ RYOSHU_BLADE_KIT::on_ego dùng ("Great
            # Trichiliocosm" Coin I [On Hit] Inflict 1 Bind lượt kế tiếp, xem
            # data/status_kit.py). Engine KHÔNG có cơ chế "khoá hành động theo Bind"
            # riêng (chỉ cộng dồn stack để hiển thị/log, giống cách "bind_paralysis" của
            # Combo Angelica/Black Silence đã làm ở core/dungeon_battle.py trước đây) —
            # không tự chế thêm hiệu ứng khoá lượt nào chưa có căn cứ.
            amt = effect.get("amount", 1)
            status["bind"] = status.get("bind", 0) + amt
            logs.append(f"⛓️ **{name}** bị **Trói (Bind)** thêm **{amt}**!")

    def _apply_follow_up_bonus(self, id_key: str, skill_name: str, status: dict, dmg: int) -> tuple[int, bool]:
        """🔓 Follow-Up — Skill THỰC SỰ tiêu thụ cờ Follow-Up (nếu Identity có khai báo
        "follow_up_consumer" trong data/status_kit.py, xem docstring QUY ƯỚC đầu file
        đó). Khác các effect khác trong "skills" (chỉ áp SAU khi trúng đích), bonus này
        áp NGAY lúc tính dmg gốc của Skill (trước khi biết có trúng đích hay không) —
        đúng bản chất "Skill mạnh hơn ngay khi tung ra nhờ đã tích đủ Follow-Up", không
        phải hiệu ứng gây thêm SAU khi đánh trúng. Trả (dmg_đã_cộng_bonus, đã_kích_hoạt)."""
        consumer = get_follow_up_consumer(id_key)
        if consumer is None or consumer.get("skill_name") != skill_name:
            return dmg, False
        if not has_follow_up(status):
            return dmg, False
        bonus_percent = consumer.get("bonus_percent", 0.3)
        dmg = dmg + round(dmg * bonus_percent)
        consume_follow_up(status)
        return dmg, True

    def _maybe_status_kit_on_skill(self, attacker_id, target_id, action, logs) -> None:
        """Gọi khi 1 Skill THƯỜNG (không phải Skill Ăn Mòn/Distortion — 2 hệ này đã có cơ
        chế riêng qua Ardor Blossom/Corrosion) của attacker_id vừa TRÚNG ĐÍCH."""
        if action.get("type") != "skill" or action.get("is_corrosion_skill"):
            return
        attacker = self.players[attacker_id]
        id_key = attacker["identity_key"]
        skill_name = action.get("skill_name")
        if id_key == rodion.RODION_KEY and self.players[target_id]["hp"] > 0:
            _sh = rodion.shin_on_base_skill_hit(attacker, skill_name)  # 💢 Shin - Disgrace
            if _sh:
                _sst = ensure_status(self.players[target_id])
                gain_burn(_sst, _sh["burn"]); gain_tremor(_sst, _sh["tremor"])
                logs.append(f"💢 **Shin - Disgrace** — **{self.players[target_id]['name']}** nhận thêm {_sh['burn']} Bỏng + {_sh['tremor']} Chấn Động!")
        if action.get("follow_up_triggered"):
            logs.append(f"🔓 **{attacker['name']}** tiêu Follow-Up — **{skill_name}** đánh mạnh hơn hẳn bình thường!")
        effects = list(get_skill_effects(id_key, skill_name)) if skill_name else []
        # Boss dạng "áp theo cấp hành động" (Black Silence/Rien) khai báo qua
        # "on_skill_hit" thay vì theo tên Skill cụ thể — gộp thêm vào đây.
        effects += list(get_kit(id_key).get("on_skill_hit") or [])
        for eff in effects:
            self._apply_status_kit_effect(eff, attacker_id, target_id, logs)
        if id_key == rodion.RODION_KEY and self.players[target_id]["hp"] > 0 \
                and rodion.amplitude_on_skill_hit(skill_name, ensure_status(self.players[target_id])):
            logs.append(f"🔥🌋 **Amplitude Conversion** — Tremor của **{self.players[target_id]['name']}** hoá thành **Tremor - Scorch** (nổ sẽ kèm sát thương Wrath)!")

    def _maybe_status_kit_on_ego(self, attacker_id, target_id, action, logs) -> None:
        """Gọi khi 1 đòn E.G.O (Tuyệt Kỹ) của attacker_id vừa TRÚNG ĐÍCH — hiện chỉ Rien
        (on_ego trong data/status_kit.py) sử dụng, các Id khác không khai báo nên no-op."""
        if action.get("type") != "ego":
            return
        attacker = self.players[attacker_id]
        for eff in get_kit(attacker["identity_key"]).get("on_ego") or []:
            self._apply_status_kit_effect(eff, attacker_id, target_id, logs)

    def _maybe_status_kit_on_attack(self, attacker_id, target_id, action, logs) -> None:
        """☣️ Đòn Đánh Thường CỦA MỌI Identity đã map trong data/status_kit.py (qua key
        "on_attack") giờ tự động áp 1 hiệu ứng nhẹ khi TRÚNG ĐÍCH — đúng tinh thần Ardor
        Blossom vốn đã làm việc này riêng cho Thiêu Đốt qua can_burn (xem _maybe_burn()
        ở trên, KHÔNG đổi/trùng lặp gì với cơ chế đó). Ardor Blossom CỐ Ý không khai báo
        "on_attack" (ARDOR_BLOSSOM_KIT["skills"] rỗng) để tránh áp Bỏng 2 lần trên cùng 1
        đòn.

        ⚔️ "Đánh Thường" ở đây gồm ĐỦ 3 dạng: `/attack` (type=="attack"), Đòn Tụ Lực
        `/focus` (VẪN giữ type=="attack", chỉ thêm variant="focus") — VÀ `/clash`
        (type=="clash") khi Clash đó dùng ĐÚNG đòn tấn công gốc (KHÔNG phải Skill —
        /clash không nhận skill_name, luôn roll theo ATK gốc, xem is_clash()/
        is_offensive() ở resolve_turn()). Skill THẮNG Clash (act["type"] vẫn giữ
        "skill") đã được _maybe_status_kit_on_skill() xử lý riêng, KHÔNG đi qua đây —
        2 nhánh loại trừ lẫn nhau nên không có rủi ro áp hiệu ứng 2 lần cho cùng 1 đòn.

        Hiệu ứng ở "on_attack" LUÔN nhẹ hơn hẳn Skill thật của cùng Identity (thường chỉ
        1 stack cố định, không "chance" ngẫu nhiên như Boss) — xem comment từng entry ở
        data/status_kit.py để biết vì sao chọn đúng loại hiệu ứng đó cho từng Id."""
        if action.get("type") not in ("attack", "clash") or action.get("is_corrosion"):
            return
        attacker = self.players[attacker_id]
        for eff in get_kit(attacker["identity_key"]).get("on_attack") or []:
            self._apply_status_kit_effect(eff, attacker_id, target_id, logs)

    def _register_butler_block(self, defender_id, logs):
        if defender_id != self.butler_id: return
        p = self.players[defender_id]
        p["butler_block_streak"] += 1
        if p["butler_block_streak"] >= BUTLER_BLOCK_STREAK_NEEDED:
            p["butler_block_streak"] = 0
            target_id = self.opponent_id(defender_id)
            self.players[target_id]["block_charges"] += 1
            logs.append(f"🌀 Nhờ nội tại, **{self.players[target_id]['name']}** nhận thêm **1 Block Nội Tại**!")

    def _apply_corrosion_self_hit(self, uid, action, logs) -> bool:
        """Nếu action (attack/focus/clash/ego) của uid có target_id lệch trúng CHÍNH
        NGƯỜI DÙNG (do Ăn Mòn Lệch Mục Tiêu/Proc EGO — xem _roll_corrosion_action_outcome()),
        áp sát thương ngay lập tức, KHÔNG QUA Block/Evade/Clash của đối thủ (giống hệt
        cách Dungeon xử lý khi trúng đồng đội), rồi trả về True để nơi gọi vô hiệu hoá
        hành động gốc. Trả về False nếu action này không phải self-hit."""
        if action.get("target_id") != uid:
            return False
        p = self.players[uid]
        dmg = action["value"]
        is_ego = action["type"] == "ego"
        act_label = f"E.G.O: {action.get('ego_name', 'EGO')}" if is_ego else (action.get("skill_name") or "đòn đánh")
        if is_ego and action.get("is_ego_proc"):
            logs.append(f"💥 **[ĂN MÒN] PROC E.G.O!** **{p['name']}** đột nhiên mất kiểm soát và TỰ ĐỘNG kích hoạt **{action.get('ego_name', 'EGO')}**!")
        logs.append(f"🩸 **[ĂN MÒN] MẤT KIỂM SOÁT!** **{p['name']}** tự vung **{act_label}** trúng CHÍNH MÌNH, gây **{dmg}** sát thương!")
        p["hp"] = max(0, p["hp"] - dmg)
        if p["hp"] <= 0:
            logs.append(f"💀 **{p['name']}** đã tự kết liễu chính mình!")
        return True

    def _check_angelica_tank_lockdown(self, uid, logs) -> bool:
        """Kiểm tra kích hoạt 'Phòng Thủ Tuyệt Đối' (xem data/egos.py ->
        'tank_lockdown_hp_percent') khi HP player rớt <= ngưỡng LẦN ĐẦU TIÊN trong
        trận. Một khi kích hoạt, khoá VĨNH VIỄN tới hết trận (KHÔNG tự tắt lại kể cả
        khi hồi máu lên lại trên ngưỡng) — CHỈ còn dùng được /block, vẫn có thể bị
        Stagger bình thường. Trả về True ĐÚNG 1 LẦN ở lượt vừa kích hoạt (để cog gửi
        kèm dòng log/embed riêng), False nếu không có gì thay đổi.

        ⚠️ KHÁC với core/dungeon_battle.py: PvP luôn là 1vs1, KHÔNG có khái niệm
        đồng đội -> KHÔNG có The Black Silence nào đứng cạnh để "thi triển thay"
        Angelica cả. Vì vậy trong PvP, trạng thái này CHỈ là phòng thủ thuần tuý
        (block-only), KHÔNG kèm theo bất kỳ đòn tự động gây sát thương nào — xem
        core/dungeon_battle.py::_apply_angelica_tank_lockdown() để biết bản Dungeon
        (yêu cầu The Black Silence còn sống trong CÙNG team mới có vũ khí + damage)."""
        player = self.players[uid]
        if player.get("angelica_tank_lockdown") or player["hp"] <= 0:
            return False
        threshold = get_angelica_tank_lockdown_hp_percent(player["identity_key"])
        if not threshold or player["max_hp"] <= 0:
            return False
        if player["hp"] / player["max_hp"] > threshold:
            return False
        player["angelica_tank_lockdown"] = True
        logs.append(
            f"🖤 **{player['name']}** gục xuống {int(threshold * 100)}% HP — lý trí lùi lại, bản năng "
            f"sinh tồn tiếp quản! Cô rơi vào trạng thái **PHÒNG THỦ TUYỆT ĐỐI**: KHÔNG THỂ Tấn Công/"
            f"Skill/EGO/Né Đòn nữa, CHỈ còn `/block` để gồng đỡ (vẫn có thể bị Stagger). Găng tay đen "
            f"tuyền của cô run lên như muốn rút vũ khí ra — nhưng không có ai bên cạnh để thi triển "
            f"thay cô cả, cô đành gồng mình cầm cự một mình."
        )
        return True

    def _has_black_silence_ally(self, dying_uid) -> bool:
        """True nếu có ĐỒNG ĐỘI (KHÔNG PHẢI đối thủ) đang equip "the black silence"
        (Roland) CÙNG PHE với `dying_uid` — Hồi Ức chỉ nên phát khi Roland thực sự
        "đi cùng" Angelica, không phải chỉ tình cờ CŨNG dùng Id đó ở phe đối diện.

        ⚠️ PvP HIỆN TẠI LUÔN LÀ 1vs1: self.players chỉ gồm ĐÚNG 2 người, và
        opponent_id() luôn trả về ĐỐI THỦ — KHÔNG BAO GIỜ là đồng đội. Vì vậy CHƯA
        có khái niệm "cùng phe" nào để kiểm tra, nên hàm này LUÔN trả về False ở
        bản 1vs1 hiện tại (Roland chỉ có thể là đối thủ của Angelica, không thể là
        đồng đội) — khớp đúng yêu cầu "chỉ kích hoạt khi Roland ĐI CÙNG Angelica".
        Khi PvP được nâng cấp lên multi-player theo phe (team-based, xem TODO ở
        cogs/combat.py), THAY THÂN HÀM NÀY bằng logic xác định đúng "cùng phe" thật
        sự (VD dựa theo 1 field team_id sẽ được thêm vào self.players lúc đó) —
        TUYỆT ĐỐI KHÔNG được coi opponent_id() là đồng đội."""
        return False

    def _check_angelica_death_flashback(self) -> bool:
        """Trả về True ĐÚNG 1 LẦN ở lượt Angelica TỬ VONG (hp <= 0) lần đầu tiên
        trong trận, VÀ CHỈ khi có đồng đội equip "the black silence" (Roland) CÙNG
        PHE (xem _has_black_silence_ally()) — cogs/combat.py dùng cờ này
        (outcome["angelica_death_flashback"]) để phát 1 chuỗi embed/tin nhắn "Hồi
        Ức" của The Black Silence (xem data/black_silence_flashback.py), KHÔNG liên
        quan gì tới Tank Lockdown (cơ chế đó chạy ở ngưỡng HP <=25%, cái này chạy ở
        đúng lúc HP chạm 0).

        ⚠️ FIX: TRƯỚC ĐÂY hàm này trả True bất kể đối thủ là ai — Hồi Ức của Roland
        lại phát dù Angelica đấu với 1 người chẳng liên quan gì tới Roland. PvP hiện
        là 1vs1 nên Roland KHÔNG THỂ là đồng đội (chỉ có thể là đối thủ) -> với bản
        hiện tại, hàm này thực chất sẽ KHÔNG BAO GIỜ kích hoạt Hồi Ức trong PvP cho
        tới khi tính năng multi-player theo phe được thêm vào (xem docstring
        _has_black_silence_ally()).

        Dùng field riêng "angelica_death_flashback_played" (không dùng chung với
        "angelica_tank_lockdown") để không bị đụng nhau nếu sau này bật lại Tank
        Lockdown cho PvP — 2 cờ này độc lập hoàn toàn với nhau. Cờ này VẪN được set
        True dù có Roland cùng phe hay không, để tránh dò lại nhiều lần nếu Angelica
        "chết lại" lần 2 trong cùng 1 trận (giữ đúng ý nghĩa gốc "chỉ tính 1 lần chết")."""
        for uid, player in self.players.items():
            if player["identity_key"] != "angelica":
                continue
            if player.get("angelica_death_flashback_played"):
                continue
            if player["hp"] > 0:
                continue
            player["angelica_death_flashback_played"] = True
            if self._has_black_silence_ally(uid):
                return True
        return False

    def _roll_speed_bonus_turns(self):
        """Gọi ĐÚNG 1 LẦN ngay sau khi 1 Turn THƯỜNG vừa resolve xong (KHÔNG gọi sau
        Lượt Tốc Độ, để tránh chuỗi lượt phụ tự nối đuôi nhau vô hạn) — TỪNG người chơi
        CÒN SỐNG (hp > 0) ĐỘC LẬP roll get_speed_percent(identity)% cơ hội nhận thêm 1
        Lượt EXTRA, đẩy vào self.bonus_turn_queue nếu trúng. Quy tắc 1: BỎ hẳn cơ chế
        này khi world_corrosion_mode=True (World Corrosion Battle không có Lượt Tốc Độ).

        👁️ Shin (心) - Haste: nếu người chơi đang Shin active, cộng thêm
        +SHIN_HASTE_EXTRA_TURN_PERCENT (10 điểm %, quy đổi từ "+2 Haste" thật của
        Ryōshū — 1 điểm Speed = 5%/turn, xem core/status_effects.py) vào tỉ lệ % này
        TRƯỚC KHI roll. ⚠️ Đây là dạng Haste DUY NHẤT bot hỗ trợ được — Dungeon
        (core/dungeon_battle.py) không có cơ chế Lượt Tốc Độ tương đương nên Haste của
        Shin không có tác dụng gì ở đó."""
        if self.world_corrosion_mode:
            return
        for uid, p in self.players.items():
            if p["hp"] <= 0:
                continue
            chance_percent = get_speed_percent(p["identity"])
            if is_shin_active(ensure_status(p)):
                chance_percent += SHIN_HASTE_EXTRA_TURN_PERCENT
            if p.get("identity_key") == rodion.RODION_KEY:
                chance_percent += rodion.shin_speed_bonus_percent(p)  # 💢 Rodion Shin - Disgrace: Speed +1
            chance = chance_percent / 100
            if chance > 0 and random.random() < chance:
                self.bonus_turn_queue.append(uid)

    def _maybe_ryoshu_dihui_auto_trigger(self, logs: list) -> list[dict]:
        """🕸️ RYŌSHŪ — gọi 1 LẦN Ở CUỐI resolve_turn() (sau khi đã trừ HP theo hành động
        thường của lượt này) — xem khối "DIHUI STAR'S BLADE" ở đầu file để biết đầy đủ
        cơ chế. Chỉ áp dụng PvP 1vs1 (is_squad_mode=False, luôn đúng 1 đối thủ qua
        opponent_id()) — Squad Battle (N Fixer vs 1 thực thể) không có khái niệm "đối
        thủ duy nhất" phù hợp, để dành cho core/dungeon_battle.py xử lý riêng.

        Trả về list[dict] các event VỪA kích hoạt lượt này (rỗng nếu không ai đủ điều
        kiện) — mỗi dict mang sẵn "image_url" (tra qua get_skill_image(), ĐÚNG ảnh thẻ
        bài "Rend Space - String Connection" khai báo ở data/egos.py::skill_images) để
        resolve_turn() gắn vào outcome["ryoshu_dihui_events"], rồi cogs/combat.py build
        thành 1 embed riêng (giống hệt cơ chế shin_triggers/mang_triggers/poise_triggers
        ở _record_coin_trigger()) — TRƯỚC bản vá này hàm chỉ append 1 dòng log text, nên
        đòn miễn phí này KHÔNG BAO GIỜ có ảnh kèm theo dù data/egos.py đã khai báo sẵn."""
        events: list[dict] = []
        if self.is_squad_mode:
            return events
        for uid, player in list(self.players.items()):
            if player.get("identity_key") != RYOSHU_BLADE_KEY:
                continue
            if corrosion_body_parts.is_defeated(player):
                continue
            opp_id = self.opponent_id(uid)
            if opp_id is None:
                continue
            opponent = self.players[opp_id]
            if corrosion_body_parts.is_defeated(opponent):
                continue

            # 🗡️ DSB (Dihui Star's Blade) — tài nguyên RIÊNG tích luỹ trên CHÍNH player,
            # KHÁC HẲN stack Bladetrail đang nằm trên đối thủ (xem khối "DIHUI STAR'S
            # BLADE" đầu file). Ngưỡng CHỈ cần đạt 1 LẦN DUY NHẤT (player["ryoshu_
            # dihui_awakened"]) — sau khi đã "Thức Tỉnh", auto-trigger lặp lại MỖI CUỐI
            # LƯỢT cho tới hết trận mà KHÔNG cần kiểm tra lại ngưỡng 50 (không trừ/reset
            # DSB sau mỗi lần bắn, khớp "for the rest of the fight" của guide gốc).
            dsb_stacks = player.get("ryoshu_dsb_stacks", 0)
            already_awakened = player.get("ryoshu_dihui_awakened", False)
            if not already_awakened and dsb_stacks < RYOSHU_DIHUI_TRIGGER_THRESHOLD:
                continue
            just_awakened = not already_awakened  # True CHỈ đúng lần kích hoạt ĐẦU TIÊN.
            if just_awakened:
                player["ryoshu_dihui_awakened"] = True

            identity = self.players[uid]["identity"]
            s3_3 = next((sk for sk in identity.skill_list if sk.name == RYOSHU_S3_3_NAME), None)
            if s3_3 is None:
                continue

            own_status = ensure_status(player)
            hits = roll_coin_hits(s3_3.dice)
            raw_dmg = sum(roll_with_shin(own_status, s3_3.dmg_min, s3_3.dmg_max) for _hit in hits if _hit)
            # Unclashable + không kích hoạt Block/Counter đối thủ (nguồn thật) -> True
            # Damage thẳng vào HP, chỉ qua đúng 1 lớp Kháng Sát Thương + Bladetrail
            # (_apply_resist_to_damage(), KHÔNG so với Block/Clash của opp_id).
            dmg = self._apply_resist_to_damage(uid, opp_id, raw_dmg, {"type": "skill", "skill_name": s3_3.name})
            self._deal_damage(opp_id, dmg, None, logs)

            raise_entanglement_cap(player, player["identity_key"])
            apply_shin(own_status, permanent=True)
            player["ryoshu_rend_unlocked"] = True  # Mở khoá "Rend Space" (S3-2) đúng 1 lượt kế tiếp.

            stagger_immune_first_time = not player.get("ryoshu_stagger_immune_granted", False)
            if stagger_immune_first_time:
                player["ryoshu_stagger_immune_granted"] = True
                player["ryoshu_stagger_immune"] = True  # Giản lược "xoá thanh Stagger đầu tiên" — xem docstring.

            trigger_reason = (
                f"đã tích đủ **{dsb_stacks} Dihui Star's Blade**" if just_awakened
                else "đang **Thức Tỉnh** (Dihui Star's Blade)"
            )
            logs.append(
                f"🕸️ **{player['name']}** {trigger_reason} — "
                f"tự động tung **{s3_3.name}** (miễn phí, Unclashable) vào **{opponent['name']}**, "
                f"gây **{dmg}** sát thương!"
                + (" Nhận **Shin (心)** vĩnh viễn"
                   + (", **miễn nhiễm Stagger** (lần đầu)" if stagger_immune_first_time else "")
                   + f", mở khoá **{RYOSHU_S3_2_NAME}** lượt kế tiếp." if just_awakened
                   else f" Mở khoá **{RYOSHU_S3_2_NAME}** lượt kế tiếp.")
            )

            # 🖼️ Ảnh thẻ bài riêng của "Rend Space - String Connection" (data/egos.py::
            # skill_images) — TRƯỚC bản vá này không nơi nào tra ảnh cho đòn auto-trigger
            # này cả, nên embed /result không bao giờ hiện đúng ảnh của nó (xem
            # cogs/combat.py::_build_ryoshu_dihui_embeds()).
            events.append({
                "actor_name": player["name"],
                "target_name": opponent["name"],
                "skill_name": s3_3.name,
                "dmg": dmg,
                "just_awakened": just_awakened,
                "image_url": get_skill_image(player["identity_key"], s3_3.name),
            })

        return events

    def _maybe_ryoshu_saikai_evade_trigger(self, evade_uids: set, logs: list) -> list[dict]:
        """☯️ RYŌSHŪ — nội tại **Saikai [再会]** — mirror ĐÚNG kiểu auto-trigger của
        _maybe_ryoshu_dihui_auto_trigger() ngay phía trên (gọi 1 LẦN Ở CUỐI resolve_turn(),
        TRƯỚC khi player["action"] bị xoá về None), chỉ khác điều kiện kích hoạt và Skill
        tung ra:
            - Điều kiện: player vừa CHỌN `/evade` làm hành động của lượt này — DÙ NÉ
              THÀNH CÔNG HAY THẤT BẠI đều tính (evade_uids do resolve_turn() chụp lại
              NGAY ĐẦU hàm, trước khi bất kỳ nhánh nào xử lý xong action của lượt).
            - Skill tung ra: "Slay the Heavens - Tiansha" (S1-2), Unclashable + True
              Damage (chỉ qua _apply_resist_to_damage(), không so Block/Clash đối thủ),
              KHÔNG trừ Dice/Cooldown (đây là đòn Saikai tự động, không phải người chơi
              chủ động dùng Skill) — MIỄN PHÍ hoàn toàn.

        ⚠️ TỪ BẢN VÁ NÀY: "Slay the Heavens - Tiansha" KHÔNG còn dùng TAY được nữa qua
        `/skill` (roll_skill() chặn ngay từ đầu với reason "ryoshu_locked", giống S3-3)
        — CHỈ kích hoạt được qua đúng con đường Saikai này.

        PvP 1vs1 (is_squad_mode=False) LUÔN đánh thẳng đối thủ duy nhất qua
        opponent_id() — Squad Battle (is_squad_mode=True, N Fixer vs 1 thực thể) bỏ qua
        ở đây (mirror y hệt Dihui phía trên), để dành cho core/dungeon_battle.py xử lý
        riêng (nơi có khái niệm "đồng đội" thật để Saikai có cơ hội lệch mục tiêu, đúng
        tinh thần "Unopposed Attack cố ý" gốc của Skill này).

        Trả về list[dict] các event VỪA kích hoạt lượt này (rỗng nếu không ai đủ điều
        kiện) — mỗi dict mang sẵn "image_url" (assets.ID_RYOSHU_BLADE_SAIKAI_TIANSHA,
        ẢNH RIÊNG cho đòn Saikai, KHÁC ảnh Tripleslash dùng chung của Tiansha lúc còn
        dùng tay được) để resolve_turn() gắn vào outcome["ryoshu_saikai_events"] —
        cogs/combat.py tự build embed riêng, giống cách outcome["ryoshu_dihui_events"]
        đã làm ở _build_ryoshu_dihui_embeds()."""
        events: list[dict] = []
        if self.is_squad_mode:
            return events
        for uid in evade_uids:
            player = self.players.get(uid)
            if player is None or player.get("identity_key") != RYOSHU_BLADE_KEY:
                continue
            if corrosion_body_parts.is_defeated(player):
                continue
            opp_id = self.opponent_id(uid)
            if opp_id is None:
                continue
            opponent = self.players[opp_id]
            if corrosion_body_parts.is_defeated(opponent):
                continue

            identity = player["identity"]
            tiansha = next((sk for sk in identity.skill_list if sk.name == RYOSHU_S1_2_TIANSHA_NAME), None)
            if tiansha is None:
                continue

            own_status = ensure_status(player)
            hits = roll_coin_hits(tiansha.dice)
            raw_dmg = sum(roll_with_shin(own_status, tiansha.dmg_min, tiansha.dmg_max) for _hit in hits if _hit)
            dmg = self._apply_resist_to_damage(uid, opp_id, raw_dmg, {"type": "skill", "skill_name": tiansha.name})
            self._deal_damage(opp_id, dmg, None, logs)

            logs.append(
                f"☯️ **Saikai [再会]** — **{player['name']}** vừa dùng `/evade` tự động "
                f"kích hoạt nội tại, tung **{tiansha.name}** (miễn phí, Unclashable) vào "
                f"**{opponent['name']}**, gây **{dmg}** sát thương!"
            )
            events.append({
                "actor_name": player["name"],
                "target_name": opponent["name"],
                "skill_name": tiansha.name,
                "dmg": dmg,
                "image_url": assets.ID_RYOSHU_BLADE_SAIKAI_TIANSHA,
            })

        return events

    def resolve_turn(self, is_final_slot_round: bool = True, is_first_slot_round: bool = True) -> dict:
        # ⚡ GIAI ĐOẠN 2 - CHECKPOINT 3: 2 tham số is_first_slot_round/is_final_slot_round
        # (cả 2 mặc định True) — truyền THẲNG xuống _resolve_squad_turn()/
        # _resolve_normal_turn() (2 hàm này tự gate khối "1 lần/turn thật" bên trong,
        # xem docstring từng hàm). _resolve_bonus_turn() KHÔNG nhận 2 tham số này —
        # Lượt Tốc Độ vốn đã là "thêm 1 hành động phụ trong CÙNG 1 turn", không tick
        # DoT/cooldown/turn++ (xem docstring hàm đó), nên không có gì để gate cả.
        # Mọi call site HIỆN TẠI (không truyền tham số) -> cả 2 mặc định True -> hành
        # vi 100% giống hệt bản trước Checkpoint 3.
        # 🍗💧 Đói/Khát (core/hunger.py) — chụp lại NGAY TẠI ĐÂY danh sách uid nào VỪA
        # submit 1 hành động TỐN XÚC XẮC thật sự (attack/skill/clash/ego — KHÔNG tính
        # block/evade/ego_awaken thuần phòng thủ) TRƯỚC KHI action bị các nhánh
        # _resolve_squad_turn()/_resolve_bonus_turn()/_resolve_normal_turn() bên dưới xử
        # lý xong rồi xoá về None — cogs/combat.py đọc "acted_player_ids" ở outcome trả
        # về để cộng thêm hao mòn Đói/Khát ĐÚNG người vừa thực sự ra đòn lượt này (người
        # chỉ Block/Evade/AFK không bị tính). Đặt ở ĐẦU hàm, KHÔNG phân biệt 3 nhánh bên
        # dưới vì cả 3 đều dùng chung self.players[uid]["action"] (xem docstring
        # is_squad_mode: "self.players[fid]" là dict CHUNG cho mọi mode).
        _hunger_offensive_types = ("attack", "skill", "clash", "ego")
        acted_player_ids = {
            uid for uid, p in self.players.items()
            if p.get("action") and p["action"].get("type") in _hunger_offensive_types
        }

        # ☯️ RYŌSHŪ — Saikai [再会]: chụp NGAY TẠI ĐÂY (TRƯỚC KHI action bị các nhánh
        # bên dưới xử lý xong rồi xoá về None) danh sách uid nào vừa CHỌN `/evade` làm
        # hành động của lượt này — DÙ NÉ THÀNH CÔNG HAY THẤT BẠI đều tính (Saikai không
        # quan tâm kết quả né, chỉ quan tâm HÀNH ĐỘNG được chọn). Xem
        # _maybe_ryoshu_saikai_evade_trigger().
        ryoshu_evade_uids = {
            uid for uid, p in self.players.items()
            if p.get("action") and p["action"].get("type") == "evade"
        }

        if self.is_squad_mode:
            # 👥 Squad Battle (N Fixer vs 1 thực thể Ăn Mòn) — luồng xử lý HOÀN TOÀN
            # riêng (_resolve_squad_turn()), KHÔNG đụng gì tới _resolve_normal_turn()/
            # _resolve_bonus_turn() (giữ 1vs1 nguyên vẹn). CHỦ Ý bỏ hẳn Lượt Tốc Độ
            # (bonus_turn_queue) cho Squad — quy tắc "BỎ hẳn cơ chế Lượt Tốc Độ trong
            # World Corrosion Battle" áp dụng y hệt, đơn giản hoá bản v1.
            outcome = self._resolve_squad_turn(is_first_slot_round, is_final_slot_round)
        elif self.bonus_turn_queue:
            outcome = self._resolve_bonus_turn()
        else:
            outcome = self._resolve_normal_turn(is_first_slot_round, is_final_slot_round)
            self._roll_speed_bonus_turns()

        # 🕸️ RYŌSHŪ — auto-trigger Dihui Star's Blade (Shin) NGAY SAU khi damage thường
        # của lượt đã trừ xong, TRƯỚC khi xét thắng/thua bên dưới — để đòn miễn phí này
        # (nếu đủ điều kiện) cũng được tính vào kết quả thắng/thua của ĐÚNG lượt này,
        # không phải đợi sang lượt sau mới ghi nhận. Xem _maybe_ryoshu_dihui_auto_trigger().
        outcome["ryoshu_dihui_events"] = self._maybe_ryoshu_dihui_auto_trigger(outcome["logs"])

        # ☯️ RYŌSHŪ — Saikai [再会]: auto-trigger "Slay the Heavens - Tiansha" cho bất kỳ
        # ai vừa dùng `/evade` lượt này (xem ryoshu_evade_uids chụp ở đầu hàm) — cùng vị
        # trí với Dihui Star's Blade ngay phía trên (sau damage thường, trước xét thắng/thua).
        outcome["ryoshu_saikai_events"] = self._maybe_ryoshu_saikai_evade_trigger(ryoshu_evade_uids, outcome["logs"])

        # 🕊️ Araya (Bù Nhìn) — kiểm tra "vỡ" (máu giấy, xem core/araya.py) cho MỌI
        # player còn đang mang Araya sống — an toàn no-op cho player không có Araya.
        araya_events = []
        for player in self.players.values():
            evt = maybe_shatter_araya(player, key_field="identity_key")
            if evt is not None:
                araya_events.append(evt)
        outcome["araya_events"] = araya_events

        # 🩸🔥 Mortenax Blade — auto-trigger đòn phụ MIỄN PHÍ "A Rain of Blades Seals
        # Fate" khi Karma đủ tầng (xem core/mortenax.py::maybe_trigger_karma_free_skill()),
        # KHÔNG đụng skill_cooldown chính của Skill 4. Cùng vị trí với các auto-trigger
        # khác ở trên (sau damage thường, trước xét thắng/thua).
        mortenax_events = []
        for uid, player in list(self.players.items()):
            if player["hp"] <= 0 or not mortenax.is_mortenax(player):
                continue
            trigger = mortenax.maybe_trigger_karma_free_skill(player, key_field="identity_key")
            if trigger is None:
                continue
            opp_id = self.opponent_id(uid)
            opponent = self.players[opp_id]
            if opponent["hp"] <= 0:
                continue
            raw_dmg = mortenax.roll_skill4_damage()
            dmg = self._apply_resist_to_damage(
                uid, opp_id, raw_dmg, {"type": "skill", "skill_name": "A Rain of Blades Seals Fate"}
            )
            self._deal_damage(opp_id, dmg, logs=outcome["logs"])
            outcome["logs"].append(
                f"🩸 **{player['name']}** — Karma đủ {trigger['karma_before']} tầng (Bị Động, MIỄN PHÍ, "
                f"không tốn Huyết Hỏa), tự động bồi thêm 1 phát **A Rain of Blades Seals Fate**, "
                f"gây **{dmg}** sát thương cho **{opponent['name']}**! (Karma còn lại: {trigger['karma_after']})"
            )
            mortenax_events.append({
                "uid": uid, "target_id": opp_id, "damage": dmg,
                "actor_name": player["name"], "target_name": opponent["name"],
                "karma_before": trigger["karma_before"], "karma_after": trigger["karma_after"],
                # 🎨 BUGFIX — trước đây dict này KHÔNG mang theo "image_url" dù `trigger`
                # (core/mortenax.py::maybe_trigger_karma_free_skill()) đã tự tra sẵn ảnh
                # Skill "A Rain of Blades Seals Fate" qua get_skill_image() — khiến
                # cogs/combat.py không có gì để build embed riêng kèm ảnh cho đòn bồi
                # Karma này (mirror ĐÚNG lỗi tương tự đã vá ở core/dungeon_battle.py, xem
                # ghi chú BUGFIX ở đó). Cùng lúc thêm actor_name/target_name/karma_before/
                # karma_after để event dict TỰ ĐỦ DATA build embed (cogs/combat.py::
                # _build_mortenax_karma_embeds()) mà KHÔNG cần tra lại self.players — giữ
                # đúng tinh thần "self-contained event" như araya_events.
                "image_url": trigger.get("image_url"),
            })
        outcome["mortenax_karma_events"] = mortenax_events

        # 🩸👁️ Mortenax Blade — hết lượt thì tắt cờ "FACE ME" (mortenax_face_me_active),
        # KHÔNG được để cờ này sống sang lượt sau (nếu không MỌI đòn bị đánh từ đó về
        # sau sẽ vĩnh viễn cộng thêm +1 Karma/nguồn, xem core/mortenax.py::gain_karma()).
        # An toàn gọi VÔ ĐIỀU KIỆN cho MỌI player, no-op nếu không phải Mortenax Blade.
        for player in self.players.values():
            mortenax.clear_face_me_flag(player)

        # --- KIỂM TRA CHUYỂN PHASE SAU KHI TÍNH DAMAGE ---
        # Ghi lại uid nào VỪA chuyển Phase trong lượt này (không phải đang sẵn ở Phase 2
        # từ trước) -> cog dùng để tự động gửi kèm 1 embed trạng thái Phase mới (giống
        # /id), y hệt cơ chế đã áp dụng cho Dungeon (core/dungeon_battle.py).
        phase_transitions = []
        for uid in self.players:
            trans_img = self._check_phase_transition(uid, outcome["logs"])
            if trans_img:
                outcome["image_url"] = trans_img
                phase_transitions.append(uid)
        outcome["phase_transitions"] = phase_transitions
                
        self._apply_dice_finisher(outcome)

        # --- ANGELICA: PHÒNG THỦ TUYỆT ĐỐI — TẠM TẮT Ở PVP (2026-07-27) ---
        # ⚠️ TẠM THỜI VÔ HIỆU HOÁ việc KÍCH HOẠT cơ chế này trong PvP 1vs1: ở đây
        # /block KHÔNG chặn được Attack thường (chỉ Butler mới có block_charges),
        # và resist 0.6x quảng cáo trong /help chưa được áp dụng vào damage calc
        # thật (resists chỉ là text hiển thị) -> một khi khoá, Angelica chỉ còn
        # cách "gồng" cho tới chết trước đối thủ biết spam Attack thường, PvP lại
        # mới có 1vs1 (chưa có nhiều người chơi/đối trọng nào cho cơ chế xả lực
        # kiểu combo-support như bên Dungeon) nên coi như gần bằng tự thua.
        # Giữ NGUYÊN _check_angelica_tank_lockdown()/is_tank_locked() (không xoá)
        # để bật lại dễ dàng sau này (chỉ cần bỏ comment 3 dòng cũ bên dưới) khi
        # đã có giải pháp cân bằng hợp lý hơn cho PvP (VD: cho phép né/gồng một
        # phần, hoặc áp đúng resist 40% như comment gốc ở data/egos.py).
        #
        # angelica_lockdown_triggered = [
        #     uid for uid in self.players if self._check_angelica_tank_lockdown(uid, outcome["logs"])
        # ]
        outcome["angelica_lockdown_triggered"] = []
        outcome["angelica_weapon_pulls"] = []

        # --- ANGELICA: HỒI ỨC THE BLACK SILENCE KHI TỬ VONG (HP <= 0) ---
        # Khác Tank Lockdown (ngưỡng 25%, tạm tắt PvP ở trên) — cái này CHẠY
        # BÌNH THƯỜNG ở cả PvP lẫn Dungeon (narrative/cutscene thuần hiển thị,
        # không ảnh hưởng cân bằng chiến đấu), NHƯNG CHỈ kích hoạt khi Roland
        # (equip "the black silence") THỰC SỰ đi CÙNG PHE với Angelica lúc cô
        # ấy tử vong — xem _check_angelica_death_flashback()/
        # _has_black_silence_ally(). Xem cogs/combat.py để biết nơi cờ này
        # được đọc và phát chuỗi embed "Hồi Ức" thực sự.
        outcome["angelica_death_flashback"] = self._check_angelica_death_flashback()

        # ⚠️ Dùng corrosion_body_parts.is_defeated() THAY cho player["hp"] <= 0 thuần —
        # nếu player đang mang Phần Thân (World Corrosion Battle), player["hp"] chỉ còn
        # là phần LÕI; is_defeated() tự cộng thêm HP còn lại của mọi Phần Thân trước khi
        # xét thua, đúng tinh thần "1 pool chung" (xem core/corrosion_body_parts.py, quy
        # tắc 5). Player không có Phần Thân thì is_defeated() tương đương hệt
        # player["hp"] <= 0 như cũ, không đổi hành vi.
        if self.is_squad_mode:
            # Thắng/thua Squad KHÔNG phải "hễ 1 người gục là xong" — chỉ kết thúc khi
            # thực thể Ăn Mòn gục (Squad thắng, đại diện winner_id = 1 Fixer bất kỳ còn
            # trong self.fixer_ids) HOẶC TOÀN BỘ Fixer đều đã gục (Ăn Mòn thắng). Còn
            # Fixer nào sống + thực thể Ăn Mòn còn sống -> trận tiếp tục (None), kể cả
            # khi 1-vài Fixer (không phải tất cả) đã gục.
            if corrosion_body_parts.is_defeated(self.players[self.corrupted_id]):
                outcome["winner_id"] = next(iter(self.fixer_ids), None)
            elif all(corrosion_body_parts.is_defeated(self.players[fid]) for fid in self.fixer_ids):
                outcome["winner_id"] = self.corrupted_id
            else:
                outcome["winner_id"] = None
        else:
            outcome["winner_id"] = next(
                (self.opponent_id(uid) for uid in self.players if corrosion_body_parts.is_defeated(self.players[uid])),
                None,
            )

        # 👁️👹 Đọc hết bể chờ Coin Trigger (Shin/Mang) đã gom được từ roll_attack()/
        # use_skill() ở lượt này (xem _record_coin_trigger()), tách riêng theo "kind" cho
        # cogs/combat.py build 2 loại embed khác nhau — rồi DỌN SẠCH ngay, không để lọt
        # sang lượt kế tiếp (VD lượt sau không ai roll trúng Shin/Mang thì phải rỗng).
        outcome["shin_triggers"] = [e for e in self.coin_trigger_events if e["kind"] == "shin"]
        outcome["mang_triggers"] = [e for e in self.coin_trigger_events if e["kind"] == "mang"]
        # 🏹 Poise "Nổ" (crit-stack, xem core/models.py::roll_poise_crit()) — cùng bể
        # coin_trigger_events, tách riêng "kind" y hệt Shin/Mang phía trên.
        outcome["poise_triggers"] = [e for e in self.coin_trigger_events if e["kind"] == "poise"]
        self.coin_trigger_events = []

        # 🍗💧 Đói/Khát — xem chú thích ở đầu resolve_turn(). cogs/combat.py đọc key này
        # để cộng hao mòn cho ĐÚNG những uid vừa thực sự ra đòn lượt này.
        outcome["acted_player_ids"] = acted_player_ids

        return outcome

    def _resolve_bonus_turn(self) -> dict:
        uid = self.bonus_turn_queue[0]
        opp_id = self.opponent_id(uid)
        action = self.players[uid]["action"]
        name, opp_name = self.players[uid]["name"], self.players[opp_id]["name"]
        logs = []
        image_url = None

        if is_stunned_by_freeze(ensure_status(self.players[uid])):
            logs.append(f"❄️ **{name}** đang bị **Đóng Băng (Freeze)** — bỏ lỡ luôn cả Lượt Tốc Độ!")
            self.bonus_turn_queue.pop(0)
            self.players[uid]["action"] = None
            return {"logs": logs, "winner_id": None, "image_url": None}

        if action["type"] in ("attack", "skill", "clash", "ego") and self._apply_corrosion_self_hit(uid, action, logs):
            pass
        elif action["type"] in ("attack", "skill", "clash", "ego"):
            dmg = action["value"]
            is_focus = action.get("variant") == "focus"
            if action["type"] == "ego" and action.get("ego_image_url"):
                image_url = action["ego_image_url"]
            elif action["type"] == "skill":
                image_url = self._skill_image(uid, action)
            else:
                image_url = self._attack_image(uid, is_focus)
            _dmg_badge = damage_badge_for_action(
                self.players[uid]["identity_key"], action, ranged=self.players[uid].get("ranged_form", False)
            )
            if action["type"] == "skill":
                action_desc = f"dùng **{action.get('skill_name', 'đòn đánh')}** {_dmg_badge}"
            elif action["type"] == "ego":
                action_desc = f"dùng **E.G.O: {action.get('ego_name', 'EGO')}** {_dmg_badge}" + (" [ĂN MÒN]" if action.get("is_corrosion") else "")
            else:
                action_desc = f"tấn công trực tiếp {_dmg_badge}"
            if action["type"] == "ego" and action.get("is_ego_proc"):
                logs.append(f"💥 **[ĂN MÒN] PROC E.G.O!** **{name}** đột nhiên mất kiểm soát và TỰ ĐỘNG kích hoạt **{action.get('ego_name', 'EGO')}**!")
            dmg = self._apply_resist_to_damage(uid, opp_id, dmg, action)
            dmg = round(dmg * incoming_damage_multiplier(ensure_status(self.players[opp_id])))  # 💔 Fragile: +10% dmg nhận từ Attack/Skill.
            logs.append(f"⚡ **{name}** dùng Lượt Tốc Độ, {action_desc} gây **{dmg}** DMG (đối thủ không kịp phản ứng)!")
            self.players[opp_id]["hp"] = max(0, self.players[opp_id]["hp"] - dmg)
            self._maybe_burn(uid, opp_id, action, logs)
            self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
            self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
            self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
            self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
        else:
            logs.append(f"⚡ **{name}** dùng Lượt Tốc Độ nhưng bỏ lỡ cơ hội tấn công!")

        self.bonus_turn_queue.pop(0)
        self.players[uid]["action"] = None
        return {"logs": logs, "winner_id": None, "image_url": image_url}

    def _resolve_squad_turn(self, is_first_slot_round: bool = True, is_final_slot_round: bool = True) -> dict:
        """⚡ CHECKPOINT 3: 2 tham số is_first_slot_round/is_final_slot_round (mặc định
        True) gate khối "1 lần/turn thật" — ĐẦU turn (DoT, Freeze stun-check) chỉ chạy
        khi is_first_slot_round; CUỐI turn (tick Fragile/Shin/Freeze, reset_actions(),
        self.turn += 1) chỉ chạy khi is_final_slot_round. Ngưỡng Stagger toàn cục
        (global_stagger_triggered) CỐ Ý KHÔNG gate — đây là sự kiện "1 lần/trận" tự
        bảo vệ bằng cờ riêng, cần bắt được NGAY khi HP vừa tụt qua ngưỡng ở BẤT KỲ
        slot nào, không đợi tới slot cuối (mirror đúng lý do Saikai KHÔNG gate ở
        core/dungeon_battle.py::resolve_turn()).

        Xử lý 1 lượt Squad Battle (self.is_squad_mode=True, N Fixer vs 1 thực thể Ăn
        Mòn) — bản SAO ĐỘC LẬP của nhánh "Đánh Đơn Phương" trong _resolve_normal_turn()
        (KHÔNG sửa/gọi lẫn hàm đó, để 1vs1 tuyệt đối không bị ảnh hưởng), mở rộng lặp từ
        đúng 2 người sang TOÀN BỘ người còn sống trong self.players, dùng chung
        opponent_id() (đã squad-aware — xem opponent_id()).

        ⚠️ ĐƠN GIẢN HOÁ có chủ đích (bản v1, đã chốt thiết kế):
        - KHÔNG có Clash — mọi hành động tấn công đều đi thẳng qua Đánh Đơn Phương, kể
          cả khi action["type"]=="clash" (combat.py PHẢI chặn 2 Fixer cùng Squad
          `/clash` nhau ở tầng Cog qua opponents_of() trước khi action lọt tới đây; nếu
          lỡ có action "clash" nào lọt qua, is_offensive() vẫn coi nó là tấn công bình
          thường và xử lý một chiều, không có cơ chế so kèo Clash cho Squad).
        - KHÔNG có Lượt Tốc Độ (bonus_turn_queue) — xem resolve_turn().
        - KHÔNG áp dụng Angelica Tank Lockdown/Dice Finisher riêng theo Squad — các bước
          đó vẫn chạy sau khi hàm này trả về (trong resolve_turn()) nhưng dựa trên điều
          kiện riêng của chúng, không đặc thù hoá cho Squad ở bản v1 này.
        - Người đã gục (is_defeated()) bị loại khỏi TOÀN BỘ vòng lặp của lượt — không
          tick DoT, không thể là mục tiêu, không tự đánh."""
        p_ids = [uid for uid in self.players if not corrosion_body_parts.is_defeated(self.players[uid])]
        logs: list = []
        image_url = None

        if is_first_slot_round:
            for uid in p_ids:
                self._process_dot(self.players[uid], logs)
                self._rodion_turn_start(uid, logs)  # 🕷️ Rodion

            for uid in p_ids:
                player = self.players[uid]
                action = player["action"] or {"type": "attack", "value": 0}
                if (action["type"] != "self_hit_resolved" and action["type"] != "frozen"
                        and player["hp"] > 0 and is_stunned_by_freeze(ensure_status(player))):
                    logs.append(f"❄️ **{player['name']}** đang bị **Đóng Băng (Freeze)** — không thể hành động lượt này!")
                    player["action"] = {"type": "frozen", "value": 0}

        for uid in p_ids:
            action = self.players[uid]["action"] or {"type": "attack", "value": 0}
            if self._apply_corrosion_self_hit(uid, action, logs):
                self.players[uid]["action"] = {"type": "self_hit_resolved", "value": 0}

        corrosion_parts_pending = self._roll_corrosion_parts_ai(p_ids, logs)

        is_offensive = lambda a: a["type"] in ("attack", "skill", "clash", "ego")

        for uid in p_ids:
            action = self.players[uid]["action"] or {}
            if action.get("type") == "ego" and action.get("is_ego_proc"):
                logs.append(
                    f"💥 **[ĂN MÒN] PROC E.G.O!** **{self.players[uid]['name']}** đột nhiên mất "
                    f"kiểm soát và TỰ ĐỘNG kích hoạt **{action.get('ego_name', 'EGO')}**!"
                )

        damage_to_deal = {uid: 0 for uid in p_ids}
        damage_target_part = {uid: None for uid in p_ids}
        damage_is_skill = {uid: False for uid in p_ids}
        # 🩸 Karma (core/mortenax.py) — Squad Mode gộp sát thương của NHIỀU Fixer khác
        # nhau vào CÙNG 1 damage_to_deal[opp_id] rồi mới gọi _deal_damage() đúng 1 lần
        # cho target đó (vòng lặp cuối bên dưới) — đếm riêng SỐ LƯỢT bị cộng dồn ở đây
        # (= số Fixer khác nhau đã đánh trúng opp_id trong lượt này) để truyền đúng
        # karma_sources cho _deal_damage(), tránh Mortenax Blade làm Corrupted bị nhiều
        # Fixer đánh cùng lượt chỉ tích +1 Karma thay vì +N.
        damage_sources = {uid: 0 for uid in p_ids}

        for uid in p_ids:
            action = self.players[uid]["action"]
            if not action or not is_offensive(action):
                continue

            opp_id = self.opponent_id(uid)
            if opp_id is None or opp_id not in self.players or opp_id not in p_ids:
                continue
            # 🔥 Infinite Fury (core/mortenax.py) — nếu Corrupted đang nhắm 1 Fixer
            # đồng đội, 50% đổi mục tiêu sang Mortenax Blade đang Blazing Flames
            # (nếu có, còn sống trong squad) — gọi TRƯỚC khi tính `dmg` để mọi log/
            # damage_to_deal bên dưới đều dùng ĐÚNG mục tiêu đã đổi.
            opp_id = self._mortenax_infinite_fury_redirect_squad(uid, opp_id)
            opp_action = self.players[opp_id]["action"] or {"type": "attack"}
            dmg = self._apply_resist_to_damage(uid, opp_id, action["value"], action)
            dmg = round(dmg * incoming_damage_multiplier(ensure_status(self.players[opp_id])))
            # 🔥 Infinite Fury — +30% dmg NHẬN VÀO cho Corrupted (KHÔNG phải bản thân/
            # đồng đội của Mortenax Blade) khi có 1 Mortenax Blade đang Blazing Flames
            # còn sống trong squad — áp dụng cho ĐÒN của BẤT KỲ Fixer nào, không riêng
            # gì đòn của chính Mortenax Blade (aura toàn đội).
            if self.is_squad_mode and opp_id == self.corrupted_id:
                dmg = round(dmg * mortenax.infinite_fury_squad_multiplier(self.players, key_field="identity_key"))
            name, opp_name = self.players[uid]["name"], self.players[opp_id]["name"]
            if action.get("lucky_triggered"):
                logs.append(f"🍀 **LUCKY!** **{name}** trúng Lucky Coin, sát thương x5!")

            is_ego = action["type"] == "ego"
            is_skill = action["type"] == "skill"
            is_skill_type = is_skill or is_ego
            is_focus = action.get("variant") == "focus"

            _dmg_badge = damage_badge_for_action(
                self.players[uid]["identity_key"], action, ranged=self.players[uid].get("ranged_form", False)
            )
            if is_ego:
                action_desc = f"dùng **E.G.O: {action.get('ego_name', 'EGO')}** {_dmg_badge}" + (" [ĂN MÒN]" if action.get("is_corrosion") else "")
            elif is_skill:
                action_desc = f"dùng **{action.get('skill_name', 'đòn đánh')}** {_dmg_badge}"
            elif is_focus:
                action_desc = f"tung **Đòn Tụ Lực** {_dmg_badge}"
            else:
                action_desc = f"tấn công {_dmg_badge}"

            if is_ego and action.get("ego_image_url"):
                attacker_image = action["ego_image_url"]
            elif is_skill:
                attacker_image = self._skill_image(uid, action)
            else:
                attacker_image = self._attack_image(uid, is_focus)

            if opp_action["type"] == "evade":
                if random.random() < self._evade_chance(opp_id):
                    logs.append(f"💨 **{opp_name}** đã né thành công đòn của **{name}**!")
                    if image_url is None: image_url = self._evade_image(opp_id)
                else:
                    logs.append(f"🎯 **{name}** {action_desc} trúng đích, gây **{dmg}** sát thương.")
                    damage_to_deal[opp_id] += dmg
                    damage_sources[opp_id] += 1
                    damage_target_part[opp_id] = action.get("target_part")
                    damage_is_skill[opp_id] = is_skill_type
                    if image_url is None: image_url = attacker_image
                    self._maybe_burn(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                    self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_ego(uid, opp_id, action, logs)

            elif opp_action["type"] == "block":
                block_val = opp_action.get("value", 0)
                block_bypassed = (
                    corrosion_body_parts.has_parts(self.players[opp_id])
                    and self.players[opp_id].get("global_stagger_triggered", False)
                )
                if is_skill_type:
                    if block_bypassed:
                        logs.append(f"💥 **{opp_name}** đã CHOÁNG TOÀN THÂN, Block mất tác dụng — dính trọn **{dmg}** True Damage!")
                        damage_to_deal[opp_id] += dmg
                        damage_sources[opp_id] += 1
                        damage_target_part[opp_id] = action.get("target_part")
                        damage_is_skill[opp_id] = is_skill_type
                        if image_url is None: image_url = attacker_image
                        self._maybe_burn(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                        self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                    elif block_val >= dmg:
                        logs.append(f"🛡️ **{opp_name}** đã ĐỠ THÀNH CÔNG đòn của **{name}** (Block {block_val} >= {dmg})!")
                        self._register_butler_block(opp_id, logs)
                        if image_url is None: image_url = self._block_image(opp_id)
                    # 🕸️ RYŌSHŪ — miễn nhiễm Stagger (đã tự "xoá thanh Stagger đầu tiên"
                    # qua Dihui Star's Blade, xem _maybe_ryoshu_dihui_auto_trigger()): đỡ
                    # trượt vẫn nhận dmg gốc như bình thường, nhưng KHÔNG x2 / KHÔNG bị
                    # Choáng.
                    elif self.players[opp_id].get("ryoshu_stagger_immune"):
                        logs.append(f"🕸️ **{opp_name}** ĐỠ TRƯỢT nhưng MIỄN NHIỄM STAGGER — chỉ nhận **{dmg}** sát thương, không bị choáng!")
                        damage_to_deal[opp_id] += dmg
                        damage_sources[opp_id] += 1
                        damage_target_part[opp_id] = action.get("target_part")
                        damage_is_skill[opp_id] = is_skill_type
                        if image_url is None: image_url = attacker_image
                        self._maybe_burn(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                        self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                    else:
                        stagger_dmg = dmg * 2
                        logs.append(f"💫 **{opp_name}** ĐỠ TRƯỢT và bị **STAGGER**! Nhận **{stagger_dmg}** sát thương (x2) và choáng!")
                        damage_to_deal[opp_id] += stagger_dmg
                        damage_sources[opp_id] += 1
                        damage_target_part[opp_id] = action.get("target_part")
                        damage_is_skill[opp_id] = is_skill_type
                        self.players[opp_id]["stagger_turns"] = 1
                        if image_url is None: image_url = attacker_image
                        self._maybe_burn(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                        self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                else:
                    effective = opp_id == self.butler_id or self.players[opp_id]["block_charges"] > 0
                    if effective:
                        if self.players[opp_id]["block_charges"] > 0: self.players[opp_id]["block_charges"] -= 1
                        logs.append(f"🛡️ **{opp_name}** đã CHẶN ĐƯỢC đòn thường của **{name}** nhờ Nội tại!")
                        self._register_butler_block(opp_id, logs)
                        if image_url is None: image_url = self._block_image(opp_id)
                    else:
                        logs.append(f"🎯 **{name}** {action_desc} xuyên qua lớp block, gây **{dmg}** sát thương.")
                        damage_to_deal[opp_id] += dmg
                        damage_sources[opp_id] += 1
                        damage_target_part[opp_id] = action.get("target_part")
                        damage_is_skill[opp_id] = is_skill_type
                        if image_url is None: image_url = attacker_image
                        self._maybe_burn(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                        self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
            elif opp_action["type"] == "skill" and any_is_counter(opp_action.get("coin_types")) and is_skill_type:
                if counter_cancels_action_multi(action.get("coin_types")):
                    logs.append(f"🔁 **Counter Coin!** **{opp_name}** phản đòn, HUỶ BỎ hoàn toàn {action_desc} của **{name}**!")
                    if image_url is None: image_url = self._block_image(opp_id)
                else:
                    logs.append(f"🛡️ **Unbreakable Coin!** **{name}** {action_desc} xuyên qua Counter của **{opp_name}**, vẫn gây **{dmg}** sát thương.")
                    damage_to_deal[opp_id] += dmg
                    damage_sources[opp_id] += 1
                    damage_target_part[opp_id] = action.get("target_part")
                    damage_is_skill[opp_id] = is_skill_type
                    if image_url is None: image_url = attacker_image
                    self._maybe_burn(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                    self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
            else:
                logs.append(f"🎯 **{name}** {action_desc}, chém thẳng vào **{opp_name}** gây **{dmg}** sát thương.")
                damage_to_deal[opp_id] += dmg
                damage_sources[opp_id] += 1
                damage_target_part[opp_id] = action.get("target_part")
                damage_is_skill[opp_id] = is_skill_type
                if image_url is None: image_url = attacker_image
                self._maybe_burn(uid, opp_id, action, logs)
                self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                self._maybe_status_kit_on_ego(uid, opp_id, action, logs)

        for uid, dmg in damage_to_deal.items():
            if dmg <= 0:
                continue
            self._deal_damage(
                uid, dmg, damage_target_part.get(uid), logs, is_skill_type=damage_is_skill.get(uid, False),
                karma_sources=max(1, damage_sources.get(uid, 1)),
            )

        self._apply_corrosion_parts_actions(corrosion_parts_pending, logs)

        for uid in p_ids:
            player = self.players[uid]
            if player.get("global_stagger_triggered", False):
                continue
            if not corrosion_body_parts.has_parts(player):
                continue
            if corrosion_body_parts.is_self_preservation_mode(player, CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT):
                player["global_stagger_triggered"] = True
                player["stagger_turns"] = max(player.get("stagger_turns", 0), STAGGER_STUN_TURNS)
                logs.append(
                    f"⚠️ **{player['name']}** đã tụt xuống dưới "
                    f"{int(CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT * 100)}% Tổng HP! "
                    f"CHOÁNG TOÀN THÂN (cả Lõi lẫn Phần Thân) trong {STAGGER_STUN_TURNS} lượt "
                    f"— Block của Lõi từ giờ KHÔNG còn chặn được Skill/EGO nữa!"
                )

        if is_final_slot_round:
            self._rien_turn_end(p_ids, logs)   # 🕷️ Rien: Undertake Prescript, Shin, Unlock, Panic Recovery
            for uid in p_ids:
                st = ensure_status(self.players[uid])
                tick_fragile(st)
                tick_shin(st)
                tick_freeze(st)

            self.reset_actions()
            self.turn += 1

        return {"logs": logs, "winner_id": None, "image_url": image_url}

    def _resolve_normal_turn(self, is_first_slot_round: bool = True, is_final_slot_round: bool = True) -> dict:
        # ⚡ CHECKPOINT 3: cùng quy tắc gate như _resolve_squad_turn() — xem docstring
        # ở đó. Ngưỡng Stagger toàn cục (global_stagger_triggered, dưới cuối hàm) CỐ Ý
        # KHÔNG gate, cùng lý do.
        p_ids = list(self.players.keys())
        p1_id, p2_id = p_ids[0], p_ids[1]
        p1 = self.players[p1_id]
        p2 = self.players[p2_id]
        act1 = p1["action"]
        act2 = p2["action"]
        
        logs = []
        image_url = None
        # ⚔️🎲 CLASH ROUND-BY-ROUND UI (mirror ĐÚNG core/dungeon_battle.py::resolve_turn())
        # — mỗi lần resolve_clash() được gọi bên dưới (Clash-vs-Clash LẪN Block-vs-Skill)
        # append 1 "scene" dict đầy đủ round-by-round + ảnh 2 bên vào đây, trả ra ngoài
        # qua outcome["clash_scenes"] để cogs/combat.py tự build embed "quy trình so
        # Coin" (xem cogs/combat.py::_build_clash_round_embeds()). Module này PURE PYTHON
        # (không import discord) nên chỉ đóng gói dữ liệu thô.
        clash_scenes: list[dict] = []

        if is_first_slot_round:
            self._process_dot(p1, logs)
            self._process_dot(p2, logs)
            self._rodion_turn_start(p1_id, logs)  # 🕷️ Rodion
            self._rodion_turn_start(p2_id, logs)

            # ❄️ Freeze (Đóng Băng) — "Bị Stun 1 Turn Nếu Dính Freeze" (Trello). Gate NGAY
            # TẠI ĐIỂM GIẢI QUYẾT (không phải lúc submit lệnh) để KHÔNG phải đổi chữ ký trả
            # về của roll_attack()/roll_block()/roll_skill() (int/dict đang được cogs/combat.py
            # đọc trực tiếp) — người bị Đóng Băng coi như action rỗng, không tấn công/phòng
            # thủ được, và KHÔNG tự đánh trúng chính mình dù đang Ăn Mòn Lệch Mục Tiêu.
            if act1["type"] != "self_hit_resolved" and act1["type"] != "frozen" and p1["hp"] > 0 and is_stunned_by_freeze(ensure_status(p1)):
                logs.append(f"❄️ **{p1['name']}** đang bị **Đóng Băng (Freeze)** — không thể hành động lượt này!")
                act1 = {"type": "frozen", "value": 0}
                p1["action"] = act1
            if act2["type"] != "self_hit_resolved" and act2["type"] != "frozen" and p2["hp"] > 0 and is_stunned_by_freeze(ensure_status(p2)):
                logs.append(f"❄️ **{p2['name']}** đang bị **Đóng Băng (Freeze)** — không thể hành động lượt này!")
                act2 = {"type": "frozen", "value": 0}
                p2["action"] = act2

        # Ăn Mòn Lệch Mục Tiêu / Proc EGO có thể khiến 1 bên tự đánh trúng CHÍNH MÌNH
        # (xem _roll_corrosion_action_outcome()) — xử lý ngay, KHÔNG QUA Block/Evade/
        # Clash, rồi vô hiệu hoá action gốc để không bị tính thêm lần nữa bên dưới.
        if self._apply_corrosion_self_hit(p1_id, act1, logs):
            act1 = {"type": "self_hit_resolved", "value": 0}
            p1["action"] = act1
        if self._apply_corrosion_self_hit(p2_id, act2, logs):
            act2 = {"type": "self_hit_resolved", "value": 0}
            p2["action"] = act2

        # 🤖 AI Phần Thân (World Corrosion Battle, core/corrosion_body_parts.py) — roll
        # NGAY TỪ ĐÂY, TRƯỚC khi tính sát thương chính bên dưới, để nếu 1 Phần Thân chọn
        # Block, block_value đã sẵn sàng kịp đỡ đòn Skill/EGO của đối thủ nhắm trúng NÓ
        # trong CHÍNH lượt này. Action Attack/Skill của Phần Thân được LƯU LẠI
        # (`corrosion_parts_pending`), áp dụng THẬT thành sát thương ở CUỐI hàm — SAU
        # khi sát thương chính (Clash/Đánh Đơn Phương) đã xử lý xong, như 1 đợt tấn công
        # phụ riêng biệt (xem _apply_corrosion_parts_actions()). No-op hoàn toàn cho mọi
        # trận KHÔNG có Phần Thân (PvP/Dungeon thường) — has_parts() False bỏ qua ngay.
        corrosion_parts_pending = self._roll_corrosion_parts_ai(p_ids, logs)

        is_offensive = lambda a: a["type"] in ("attack", "skill", "clash", "ego")
        is_clash = lambda a: a["type"] == "clash"

        # Nếu Proc EGO trúng THẲNG đối thủ (không phải self-hit — trường hợp đó đã được
        # xử lý riêng ở trên), báo ngay 1 dòng riêng biệt trước khi tính sát thương.
        if act1.get("type") == "ego" and act1.get("is_ego_proc"):
            logs.append(f"💥 **[ĂN MÒN] PROC E.G.O!** **{p1['name']}** đột nhiên mất kiểm soát và TỰ ĐỘNG kích hoạt **{act1.get('ego_name', 'EGO')}**!")
        if act2.get("type") == "ego" and act2.get("is_ego_proc"):
            logs.append(f"💥 **[ĂN MÒN] PROC E.G.O!** **{p2['name']}** đột nhiên mất kiểm soát và TỰ ĐỘNG kích hoạt **{act2.get('ego_name', 'EGO')}**!")

        # 💥 AOE Coin = Unclashable — Skill loại này KHÔNG được ghép cặp vào Clash dù
        # 1 trong 2 bên submit "clash", tự rơi về nhánh "Đánh Đơn Phương" bên dưới.
        clash_eligible = (
            not is_unclashable_multi(act1.get("coin_types")) and not is_unclashable_multi(act2.get("coin_types"))
            and not self._rien_ryoshu_gate(act1, p1, p2, act2) and not self._rien_ryoshu_gate(act2, p2, p1, act1)
            # 👑 CHỈ giới hạn cho "the black silence" — mirror ĐÚNG lý do đã wiring ở
            # core/dungeon_battle.py (xem comment ở đó). Mọi id Ăn Mòn khác vẫn Clash
            # bình thường như cũ.
            and not (act1.get("is_corrosion") and p1.get("identity_key") == BLACK_SILENCE_KEY)
            and not (act2.get("is_corrosion") and p2.get("identity_key") == BLACK_SILENCE_KEY)
        )
        # ⚡ SPEED (PvP): mỗi bên tung 1 Speed cho đòn này; chênh >= SPEED_ONE_SIDED_GAP thì không Clash được,
        # hai đòn đều đánh một chiều (như Limbus). Chỉ tung khi hai bên thật sự sắp Clash.
        if (clash_eligible and is_offensive(act1) and is_offensive(act2)
                and (act1["type"] in CLASH_TYPES or act2["type"] in CLASH_TYPES)):
            _spd1 = _slot_phase.roll_slot_speeds(1, p1.get("identity_key"), p1.get("identity"))[0]
            _spd2 = _slot_phase.roll_slot_speeds(1, p2.get("identity_key"), p2.get("identity"))[0]
            if not _slot_phase.speed_allows_clash(_spd1, _spd2):
                clash_eligible = False
                logs.append(f"💨 **Chênh tốc quá cao!** ⚡{_spd1} ({p1['name']}) vs ⚡{_spd2} ({p2['name']}) — không Clash được, hai đòn đánh một chiều.")

        if is_offensive(act1) and is_offensive(act2) and (act1["type"] in CLASH_TYPES or act2["type"] in CLASH_TYPES) and clash_eligible and not p1["ego_awakened"] and not p2["ego_awakened"]:
            v1, v2 = act1["value"], act2["value"]
            logs.append(f"⚔️ **CLASH XẢY RA!** **{p1['name']}** ({v1}) 💥 **{p2['name']}** ({v2})")
            if act1.get("lucky_triggered"):
                logs.append(f"🍀 **LUCKY!** **{p1['name']}** trúng Lucky Coin, sát thương x5!")
            if act2.get("lucky_triggered"):
                logs.append(f"🍀 **LUCKY!** **{p2['name']}** trúng Lucky Coin, sát thương x5!")

            # 🎲 BƯỚC 4 — thắng/thua Clash giờ giải THẬT theo round-by-round Coin
            # (core/coinflip.py::resolve_clash()), mirror ĐÚNG wiring đã làm ở
            # core/dungeon_battle.py (Bước 3). v1/v2 VẪN giữ nguyên để tính SÁT THƯƠNG
            # bên dưới (Kháng/Fragile/Unbreakable không đổi gì) — chỉ đổi NGUỒN xác
            # định ai thắng. Số Coin (dice) lấy từ action nếu có (Skill/EGO mang sẵn
            # field "dice"), rơi về 1 nếu là Attack/Clash thường (2 loại action này
            # không tự mang field "dice" riêng trong file này — khớp ĐÚNG "dice": 1
            # mặc định mà core/dungeon_battle.py gán cho Đánh Thường/Clash).
            # 🔥 Sin Resonance — nối 3 Skill cùng hệ Tội Lỗi liên tiếp trở lên (theo
            # data/sin_affinity.py, hiện chỉ verify được vài Skill) -> +1 Power/Coin cho
            # ĐÚNG bên vừa dùng Skill đó (core/coinflip.py::sin_resonance_bonus_for_action(),
            # tự đọc/ghi p1["last_sin_key"]/p1["last_sin_streak"] và tương tự cho p2).
            # ✅ Offense Level Diff — GIỜ ĐÃ CÓ DATA THẬT: core/user_level.py, hệ Level
            # RIÊNG THEO USER (KHÔNG gắn theo Identity, KHÁC ATK/DEF Level ở dưới —
            # xem docstring core/user_level.py). Level cao hơn đối phương >= 3 (xem
            # OFFENSE_LEVEL_DIFF_THRESHOLD, core/coinflip.py) -> +1 Power/Coin. Đọc từ
            # self.offense_levels (Cog truyền sẵn lúc dựng Battle(), xem __init__).
            offense_level_1 = self.offense_levels.get(p1_id, 1)
            offense_level_2 = self.offense_levels.get(p2_id, 1)
            # 🕷️ Rodion — Overheat: Offense Level +3.
            if p1.get("identity_key") == rodion.RODION_KEY:
                offense_level_1 += rodion.offense_level_mod(p1)
            if p2.get("identity_key") == rodion.RODION_KEY:
                offense_level_2 += rodion.offense_level_mod(p2)
            if p1.get("identity_key") == rien_kit.RIEN_KEY:
                offense_level_1 += rien_state.offense_level_mod(p1)   # Mask/Sizzling -5, Offense Level Up từ vũ khí
            if p2.get("identity_key") == rien_kit.RIEN_KEY:
                offense_level_2 += rien_state.offense_level_mod(p2)
            clash_dice_1 = act1.get("dice") or 1
            clash_dice_2 = act2.get("dice") or 1
            power_bonus_1 = (
                sin_resonance_bonus_for_action(p1, p1.get("identity_key"), act1.get("type"), act1.get("skill_name"))
                + offense_level_power_bonus(offense_level_1, offense_level_2)
                + self._rodion_clash_power(p1, act1)
            )
            power_bonus_2 = (
                sin_resonance_bonus_for_action(p2, p2.get("identity_key"), act2.get("type"), act2.get("skill_name"))
                + offense_level_power_bonus(offense_level_2, offense_level_1)
                + self._rodion_clash_power(p2, act2)
            )
            # 🎲 Level = ATK Level THẬT của mỗi bên (core/models.py::identity_atk_level())
            # — cả 2 đang tấn công/Clash nhau nên đều dùng ATK Level, không phải DEF.
            clash_level_1 = identity_atk_level(p1["identity"], ranged=p1.get("ranged_form", False))
            clash_level_2 = identity_atk_level(p2["identity"], ranged=p2.get("ranged_form", False))
            # 🔁 Clash VÒNG LẶP (clash_engine): mỗi vòng cả 2 bên tung lại toàn bộ xu còn sống,
            # bên thấp hơn vỡ 1 xu. Level ATK cũ KHÔNG còn quyết định Power (Power = Base + Coin x ngửa).
            prof_1 = self._clash_profile(p1_id, act1, dice=clash_dice_1)
            prof_2 = self._clash_profile(p2_id, act2, dice=clash_dice_2)
            clash_result = clash_bridge.run_clash(
                prof_1, prof_2, p1.get("sanity", 0), p2.get("sanity", 0),
                power_bonus_a=power_bonus_1, power_bonus_b=power_bonus_2,
            )

            # ⚔️🎲 Lưu lại TOÀN BỘ round-by-round + tên/ảnh 2 bên cho embed "quy trình so
            # Coin" (mirror ĐÚNG dungeon_battle.py) — trước đây clash_result["rounds"]
            # tính ra rồi vứt bỏ, chỉ đọc "winner" cuối cùng.
            clash_scenes.append({
                "actor_a_name": p1["name"],
                "actor_b_name": p2["name"],
                "actor_a_image": getattr(p1["identity"], "clash_image_url", None) or p1["identity"].image_url,
                "actor_b_image": getattr(p2["identity"], "clash_image_url", None) or p2["identity"].image_url,
                "action_name": "Clash",
                "dice_a": clash_dice_1,
                "dice_b": clash_dice_2,
                "rounds": clash_result["rounds"],
                "winner": clash_result["winner"],
                "remaining_a": clash_result["remaining_a"],
                "remaining_b": clash_result["remaining_b"],
                # 📊 SNAPSHOT HP/Sanity/Status NGAY LÚC BƯỚC VÀO CLASH (TRƯỚC khi sát
                # thương Clash này được tính/trừ) — dùng dict(...) để COPY status, KHÔNG
                # giữ reference, vì _build_clash_round_embeds() (cogs/combat.py) chỉ
                # build embed SAU KHI resolve_turn() chạy xong toàn bộ lượt (kể cả phần
                # trừ HP/status ngay dưới đây) — giữ reference sẽ vô tình hiện lại trạng
                # thái SAU trận thay vì "lúc vào Clash" như ảnh UI gốc Limbus Company.
                "actor_a_hp": p1.get("hp", 0),
                "actor_a_max_hp": p1.get("max_hp", 0),
                "actor_a_sanity": p1.get("sanity", 0),
                "actor_a_status": dict(ensure_status(p1)),
                "actor_a_id_key": p1.get("identity_key"),
                "actor_b_hp": p2.get("hp", 0),
                "actor_b_max_hp": p2.get("max_hp", 0),
                "actor_b_sanity": p2.get("sanity", 0),
                "actor_b_status": dict(ensure_status(p2)),
                "actor_b_id_key": p2.get("identity_key"),
                # 🎲 SỐ SÁT THƯƠNG THẬT ĐÃ ROLL (v1/v2, KHÁC HẲN "Power" Xu ở trên) —
                # đây CHÍNH LÀ con số từng nằm trong khoảng ATK/DEF mà `/nham` ước lượng
                # TRƯỚC lượt này (VD khoảng `23-45` -> roll ra đúng `31`). Số này KHÔNG
                # quyết định ai thắng/thua/hoà Clash (đó là việc của Power ở trên) — chỉ
                # dùng để tính lượng HP bị trừ SAU KHI Power đã chốt ai thắng.
                "actor_a_dmg_roll": v1,
                "actor_b_dmg_roll": v2,
                # ⚔️ Dữ liệu cho UI v2 (combat.py::_build_clash_round_embeds_v2).
                "engine": "v2",
                "clash_count": clash_result["clash_count"],
                "cancelled": clash_result["cancelled"],
                "slots": clash_result["slots"],
                "profile_a": clash_result["profile_a"],
                "profile_b": clash_result["profile_b"],
                "attacks": {},  # điền sau khi tính sát thương (bên dưới)
            })

            # 🕷️ RODION — Clash: -1 Eye mỗi Clash; thắng Clash mất (số Coin còn lại) Eye để +dmg;
            # thua Clash vs Attack Skill -> kích hoạt "Precognition" (1 lần/lượt, -5 Eye).
            for _rp, _rpid in ((p1, p1_id), (p2, p2_id)):
                if _rp.get("identity_key") == rodion.RODION_KEY:
                    rodion.on_clash(_rp)
            rod_mult_1 = rod_mult_2 = 1.0  # hệ số Rodion khi thắng Clash (trước đây nhân thẳng v1/v2)
            _rem_a, _rem_b = clash_result.get("remaining_a", 0), clash_result.get("remaining_b", 0)
            _rem_a = _rem_a if isinstance(_rem_a, int) else len(_rem_a or [])
            _rem_b = _rem_b if isinstance(_rem_b, int) else len(_rem_b or [])
            if clash_result["winner"] == "a":
                if p1.get("identity_key") == rodion.RODION_KEY and act1.get("type") == "skill":
                    rod_mult_1 = rodion.on_clash_win(p1, act1.get("skill_name"), _rem_a)
                if p2.get("identity_key") == rodion.RODION_KEY and act1.get("type") in ("attack", "skill", "ego") \
                        and rodion.on_attacked(p2, "clash_lose"):
                    logs.append(f"👁️ **{p2['name']}** kích hoạt Skill **Precognition** (thua Clash, -5 Eye).")
            elif clash_result["winner"] == "b":
                if p2.get("identity_key") == rodion.RODION_KEY and act2.get("type") == "skill":
                    rod_mult_2 = rodion.on_clash_win(p2, act2.get("skill_name"), _rem_b)
                if p1.get("identity_key") == rodion.RODION_KEY and act2.get("type") in ("attack", "skill", "ego") \
                        and rodion.on_attacked(p1, "clash_lose"):
                    logs.append(f"👁️ **{p1['name']}** kích hoạt Skill **Precognition** (thua Clash, -5 Eye).")

            # 🎲 Bên thắng TUNG LẠI xu còn sống như đòn thật (sát thương từng xu); bên thua chỉ
            # còn xu Unbreakable đã nứt (Coin Power cố định 1). Hoà/huỷ -> không ai gây dmg.
            clash_hit = self._clash_resolve_damage(
                p1_id, p2_id, act1, act2, prof_1, prof_2, clash_result, rod_mult_1, rod_mult_2)
            clash_scenes[-1]["attacks"] = {"a": clash_hit["a"]["attack"], "b": clash_hit["b"]["attack"]}
            clash_scenes[-1]["effects"] = {"a": list(act1.get("effect_logs") or []), "b": list(act2.get("effect_logs") or [])}
            if clash_result["winner"] == "a":
                # Kháng Sát Thương áp dụng lên SÁT THƯƠNG THẬT SẼ NHẬN (v1 dùng để tính
                # dmg gốc — chỉ số roll thô; Kháng chỉ can thiệp vào lượng HP bị trừ thật sự).
                final_dmg = clash_hit["a"]["total"]  # đã gồm kháng/Fragile/Mortenax (engine v2)
                _clash_badge = damage_badge_for_action(p1["identity_key"], act1, ranged=p1.get("ranged_form", False))
                logs.append(f"🏆 **{p1['name']}** THẮNG CLASH! Đập nát đòn của đối phương {_clash_badge} và gây **{final_dmg}** sát thương.")
                p2_hp_before = p2["hp"]
                self._deal_damage(p2_id, final_dmg, act1.get("target_part"), logs, is_skill_type=act1["type"] in ("skill", "ego"))
                # 💫 Stagger Threshold 75/50/25% Max HP — mỗi mốc nổ ĐÚNG 1 lần/trận
                # (core/coinflip.py::check_stagger_thresholds()), mirror ĐÚNG hiệu ứng
                # đã chốt ở core/dungeon_battle.py: xuyên qua 1 mốc = Choáng 1 Lượt
                # (apply_freeze()) + -15 Sanity RIÊNG cho Stagger (cộng thẳng vào field,
                # xem ghi chú import đầu file — không có helper _lose_sanity() ở đây).
                for _threshold in check_stagger_thresholds(p2, p2_hp_before, p2["hp"], p2.get("max_hp", 0)):
                    logs.append(f"💫 **STAGGER!** **{p2['name']}** vừa tụt xuống dưới **{round(_threshold * 100)}%** HP — bị Choáng 1 Lượt!")
                    if p2.get("identity_key") == rodion.RODION_KEY and rodion.on_staggered(p2):
                        logs.append(f"🕷️ **{p2['name']}** hồi phục ngay khỏi Stagger lần đầu (Rodion)!")
                        continue
                    apply_freeze(ensure_status(p2))
                    p2["sanity"] = max(-45, p2["sanity"] - 15)
                image_url = self._skill_image(p1_id, act1) if act1["type"] == "skill" else self._attack_image(p1_id)
                self._maybe_burn(p1_id, p2_id, act1, logs)
                self._maybe_status_kit_on_attack(p1_id, p2_id, act1, logs)
                self._maybe_bloodied_hand_effect(p1_id, p2_id, act1, logs)
                self._maybe_status_kit_on_skill(p1_id, p2_id, act1, logs)
                self._maybe_status_kit_on_ego(p1_id, p2_id, act1, logs)
                # 🛡️ Unbreakable Coin — bên THUA (p2) vẫn thi triển đòn của mình. Khớp
                # cơ chế thật Limbus Company: Power của MỖI Coin Unbreakable bị ép cứng
                # về 1 (Coin không Unbreakable trong CÙNG Skill vẫn đóng góp 0) — xem
                # resolve_clash_loss_damage_multi().
                loser_dmg = clash_hit["b"]["total"]
                if loser_dmg > 0:
                    loser_final = loser_dmg
                    logs.append(f"🛡️ **Unbreakable Coin!** Dù thua Clash, **{p2['name']}** vẫn thi triển đòn bằng xu nứt (Coin Power cố định 1), gây thêm **{loser_final}** sát thương lên **{p1['name']}**.")
                    self._deal_damage(p1_id, loser_final, act2.get("target_part"), logs, is_skill_type=act2["type"] in ("skill", "ego"))
            elif clash_result["winner"] == "b":
                final_dmg = clash_hit["b"]["total"]
                _clash_badge = damage_badge_for_action(p2["identity_key"], act2, ranged=p2.get("ranged_form", False))
                logs.append(f"🏆 **{p2['name']}** THẮNG CLASH! Đập nát đòn của đối phương {_clash_badge} và gây **{final_dmg}** sát thương.")
                p1_hp_before = p1["hp"]
                self._deal_damage(p1_id, final_dmg, act2.get("target_part"), logs, is_skill_type=act2["type"] in ("skill", "ego"))
                for _threshold in check_stagger_thresholds(p1, p1_hp_before, p1["hp"], p1.get("max_hp", 0)):
                    logs.append(f"💫 **STAGGER!** **{p1['name']}** vừa tụt xuống dưới **{round(_threshold * 100)}%** HP — bị Choáng 1 Lượt!")
                    if p1.get("identity_key") == rodion.RODION_KEY and rodion.on_staggered(p1):
                        logs.append(f"🕷️ **{p1['name']}** hồi phục ngay khỏi Stagger lần đầu (Rodion)!")
                        continue
                    apply_freeze(ensure_status(p1))
                    p1["sanity"] = max(-45, p1["sanity"] - 15)
                image_url = self._skill_image(p2_id, act2) if act2["type"] == "skill" else self._attack_image(p2_id)
                self._maybe_burn(p2_id, p1_id, act2, logs)
                self._maybe_status_kit_on_attack(p2_id, p1_id, act2, logs)
                self._maybe_bloodied_hand_effect(p2_id, p1_id, act2, logs)
                self._maybe_status_kit_on_skill(p2_id, p1_id, act2, logs)
                self._maybe_status_kit_on_ego(p2_id, p1_id, act2, logs)
                # 🛡️ Unbreakable Coin — bên THUA (p1) vẫn thi triển đòn, Power mỗi Coin
                # Unbreakable ép về 1 (khớp cơ chế thật, xem resolve_clash_loss_damage_multi()).
                loser_dmg = clash_hit["a"]["total"]
                if loser_dmg > 0:
                    loser_final = loser_dmg
                    logs.append(f"🛡️ **Unbreakable Coin!** Dù thua Clash, **{p1['name']}** vẫn thi triển đòn bằng xu nứt (Coin Power cố định 1), gây thêm **{loser_final}** sát thương lên **{p2['name']}**.")
                    self._deal_damage(p2_id, loser_final, act1.get("target_part"), logs, is_skill_type=act1["type"] in ("skill", "ego"))
            else:
                # clash_result["winner"] == "draw" — cả 2 cùng hết Coin cùng vòng cuối
                # (mirror dungeon_battle.py) — hành vi cũ giữ nguyên: huỷ cả 2 đòn.
                logs.append("⚖️ **HÒA CLASH!** Hai luồng sức mạnh va chạm và triệt tiêu lẫn nhau! Không ai mất máu.")

        else:
            damage_to_deal = {uid: 0 for uid in p_ids}
            # 🦾 Phần Thân được nhắm ứng với đợt sát thương SẼ trừ vào damage_to_deal[uid]
            # — 1v1 nên mỗi opp_id chỉ nhận sát thương từ ĐÚNG 1 action (của người kia)
            # mỗi lượt, an toàn để gán 1-1 ngay tại nơi damage_to_deal[opp_id] += dmg xảy
            # ra (xem từng nhánh bên dưới) rồi đọc lại khi áp dụng thật ở cuối vòng lặp.
            damage_target_part = {uid: None for uid in p_ids}
            # 🦾 Song song damage_target_part — Skill/EGO (True) vs Đánh Thường (False)
            # của ĐÚNG action gây ra đợt sát thương này, đọc lại ở cuối vòng lặp khi áp
            # dụng thật (_deal_damage(is_skill_type=...)) để Phần Thân biết có nên so
            # Block hay không (Đánh Thường luôn xuyên Block, xem resolve_part_defense()).
            damage_is_skill = {uid: False for uid in p_ids}
            for uid in p_ids:
                action = self.players[uid]["action"]
                if not is_offensive(action): continue

                opp_id = self.opponent_id(uid)
                opp_action = self.players[opp_id]["action"]
                # Kháng Sát Thương của opp_id (người NHẬN đòn) áp dụng NGAY tại đây —
                # mọi log/tính toán Stagger (x2) bên dưới đều dùng `dmg` đã qua Kháng.
                dmg = self._apply_resist_to_damage(uid, opp_id, action["value"], action)
                dmg = round(dmg * incoming_damage_multiplier(ensure_status(self.players[opp_id])))  # 💔 Fragile: +10% dmg nhận từ Attack/Skill.
                name, opp_name = self.players[uid]["name"], self.players[opp_id]["name"]
                if action.get("lucky_triggered"):
                    logs.append(f"🍀 **LUCKY!** **{name}** trúng Lucky Coin, sát thương x5!")
                
                is_ego = action["type"] == "ego"
                is_skill = action["type"] == "skill"
                is_skill_type = is_skill or is_ego
                is_focus = action.get("variant") == "focus"

                _dmg_badge = damage_badge_for_action(
                    self.players[uid]["identity_key"], action, ranged=self.players[uid].get("ranged_form", False)
                )
                if is_ego:
                    action_desc = f"dùng **E.G.O: {action.get('ego_name', 'EGO')}** {_dmg_badge}" + (" [ĂN MÒN]" if action.get("is_corrosion") else "")
                elif is_skill:
                    action_desc = f"dùng **{action.get('skill_name', 'đòn đánh')}** {_dmg_badge}"
                elif is_focus:
                    action_desc = f"tung **Đòn Tụ Lực** {_dmg_badge}"
                else:
                    action_desc = f"tấn công {_dmg_badge}"

                if is_ego and action.get("ego_image_url"):
                    attacker_image = action["ego_image_url"]
                elif is_skill:
                    attacker_image = self._skill_image(uid, action)
                else:
                    attacker_image = self._attack_image(uid, is_focus)

                if self.players[opp_id]["ego_awakened"]:
                    manifest_result = self._resolve_manifest_counter(opp_id, uid, action["type"], logs)
                    if not manifest_result["dodged"]:
                        damage_to_deal[uid] += manifest_result["counter_dmg"]
                    if image_url is None: image_url = manifest_result["image_url"]
                    continue

                if opp_action["type"] == "evade":
                    # 💨 Evade = CLASH (Evade skill vs đòn tấn công), dùng engine v2 như Guard/Block.
                    # Thắng: né hết, không ai mất máu (trừ khi skill né có "counter": True -> đánh trả).
                    # Thua: như thua Clash thường — bên tấn công tung lại các xu còn sống.
                    self._rodion_activate_defense(opp_id, uid, "evade")  # 🕷️ [On Use] Precognition
                    _evd_def = get_evade_skill(self.players[opp_id].get("identity_key"))
                    _evd_pw_a = sin_resonance_bonus_for_action(
                        self.players[uid], self.players[uid].get("identity_key"),
                        action.get("type"), action.get("skill_name"),
                    ) + self._rodion_clash_power(self.players[uid], action)
                    _evd_pw_b = (rodion.precog_power_bonus(self.players[opp_id]) if hasattr(rodion, "precog_power_bonus")
                                 else self.players[opp_id].get("rodion_precog_power", 0)) \
                        if self.players[opp_id].get("identity_key") == rodion.RODION_KEY else 0
                    _evd_atk_prof = self._clash_profile(uid, action)
                    _evd_prof = clash_bridge.defense_profile(_evd_def)
                    evd_clash = clash_bridge.run_clash(
                        _evd_atk_prof, _evd_prof,
                        self.players[uid].get("sanity", 0), self.players[opp_id].get("sanity", 0),
                        power_bonus_a=_evd_pw_a, power_bonus_b=_evd_pw_b,
                    )
                    _evd_status = clash_status_line(evd_clash["total_power_b"], evd_clash["total_power_a"])
                    _evd_rounds_txt = clash_bridge.rounds_text(evd_clash, name, opp_name)
                    if _evd_rounds_txt:
                        logs.append(f"🎲 **Va Chạm Coin (Né):** {_evd_rounds_txt}")
                    _evd_hit = {"a": {"attack": None, "total": 0}, "b": {"attack": None, "total": 0}}
                    if evd_clash["winner"] == "a":
                        _evd_hit["a"] = self._clash_attack_one(uid, opp_id, action, _evd_atk_prof, evd_clash, "a", is_winner=True)
                    elif evd_clash["winner"] == "b" and is_counter(_evd_def):
                        _evd_counter_act = {"type": "skill", "skill_name": _evd_def["name"], "value": 1}
                        _evd_hit["b"] = self._clash_attack_one(opp_id, uid, _evd_counter_act, _evd_prof, evd_clash, "b", is_winner=True)
                    clash_scenes.append({
                        "actor_a_name": name, "actor_b_name": opp_name,
                        "actor_a_image": (getattr(self.players[uid]["identity"], "clash_image_url", None)
                                          or self.players[uid]["identity"].image_url),
                        "actor_b_image": self._evade_image(opp_id),
                        "action_name": "Evade",
                        "dice_a": action.get("dice") or 1, "dice_b": _evd_prof.n_coins,
                        "rounds": evd_clash["rounds"], "engine": "v2",
                        "clash_count": evd_clash["clash_count"], "cancelled": evd_clash["cancelled"],
                        "slots": evd_clash["slots"], "profile_a": evd_clash["profile_a"], "profile_b": evd_clash["profile_b"],
                        "winner": evd_clash["winner"],
                        "remaining_a": evd_clash["remaining_a"], "remaining_b": evd_clash["remaining_b"],
                        "actor_a_hp": self.players[uid].get("hp", 0), "actor_a_max_hp": self.players[uid].get("max_hp", 0),
                        "actor_a_sanity": self.players[uid].get("sanity", 0),
                        "actor_a_status": dict(ensure_status(self.players[uid])),
                        "actor_a_id_key": self.players[uid].get("identity_key"),
                        "actor_b_hp": self.players[opp_id].get("hp", 0), "actor_b_max_hp": self.players[opp_id].get("max_hp", 0),
                        "actor_b_sanity": self.players[opp_id].get("sanity", 0),
                        "actor_b_status": dict(ensure_status(self.players[opp_id])),
                        "actor_b_id_key": self.players[opp_id].get("identity_key"),
                        "actor_a_dmg_roll": _evd_hit["a"]["total"] or dmg, "actor_a_dmg_roll_label": "🎲 Sát Thương",
                        "actor_b_dmg_roll": _evd_hit["b"]["total"], "actor_b_dmg_roll_label": "💨 Né",
                        "attacks": {"a": _evd_hit["a"]["attack"], "b": _evd_hit["b"]["attack"]},
                        "effects": {"a": list(action.get("effect_logs") or []), "b": []},
                    })
                    if evd_clash["winner"] == "b":
                        logs.append(f"💨 **{opp_name}** đã né thành công đòn của **{name}** (thắng Clash, còn dư {evd_clash['remaining_b']} Coin) — {_evd_status}!")
                        # 📜 [On Evade] của skill Né (data/skill_effects.py, khoá theo tên skill Né).
                        _evd_fx = get_card_skill_effects(self.players[opp_id].get("identity_key"), _evd_def.get("name") or "")
                        if _evd_fx:
                            for _l in _fire_skill_effects("on_evade", {"user": self.players[opp_id], "target": self.players[uid],
                                                                      "skill_name": _evd_def.get("name")}, _evd_fx).logs:
                                logs.append(f"📜 {_l}")
                        if image_url is None: image_url = self._evade_image(opp_id)
                        if self.players[opp_id].get("identity_key") == rodion.RODION_KEY:
                            _rw = rodion.precog_on_evade(self.players[opp_id])
                            if _rw["poise"] or _rw["sp"]:
                                rodion.add_poise(self.players[opp_id], _rw["poise"],
                                                 _rod_poise_cfg(self.players[opp_id]["identity_key"]).get("max_stack", _ROD_POISE_MAX))
                                self.players[opp_id]["sanity"] = min(45, self.players[opp_id]["sanity"] + _rw["sp"])
                                logs.append(f"👁️ **{opp_name}** — Precognition: +{_rw['poise']} Poise, +{_rw['sp']} SP.")
                            if is_skill_type:
                                self._rodion_precog_counter(opp_id, uid, logs)
                        if _evd_hit["b"]["total"] > 0:
                            logs.append(f"⚔️ **{opp_name}** phản đòn bằng {_evd_def['name']}, gây **{_evd_hit['b']['total']}** sát thương lên **{name}**!")
                            self._deal_damage(uid, _evd_hit["b"]["total"], None, logs, is_skill_type=True)
                    elif evd_clash["winner"] == "draw":
                        logs.append(f"⚖️ **{opp_name}** HOÀ Clash khi né đòn của **{name}** — cả 2 cùng vỡ sạch Coin, không ai mất máu!")
                        if image_url is None: image_url = self._evade_image(opp_id)
                    else:
                        dmg = _evd_hit["a"]["total"]
                        logs.append(f"🎯 **{name}** {action_desc} trúng đích sau khi thắng Clash với đòn né ({_evd_status}), gây **{dmg}** sát thương.")
                        damage_to_deal[opp_id] += dmg
                        damage_target_part[opp_id] = action.get("target_part")
                        damage_is_skill[opp_id] = is_skill_type
                        if image_url is None: image_url = attacker_image
                        self._maybe_burn(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                        self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                elif opp_action["type"] == "block":
                    block_val = opp_action["value"]
                    # 💥 Ngưỡng Stagger toàn cục đã kích hoạt (xem
                    # CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT) -> Block của opp_id
                    # KHÔNG còn tác dụng với Skill/EGO nữa, bất kể block_val bao nhiêu —
                    # luôn True Damage NGUYÊN VẸN (KHÔNG nhân x2 — x2 là hình phạt riêng
                    # của "đỡ trượt" phía trên ngưỡng, dưới ngưỡng không còn khái niệm
                    # "đỡ" để mà trượt nữa).
                    block_bypassed = (
                        corrosion_body_parts.has_parts(self.players[opp_id])
                        and self.players[opp_id].get("global_stagger_triggered", False)
                    )
                    if is_skill_type:
                        if block_bypassed:
                            logs.append(f"💥 **{opp_name}** đã CHOÁNG TOÀN THÂN, Block mất tác dụng — dính trọn **{dmg}** True Damage!")
                            damage_to_deal[opp_id] += dmg
                            damage_target_part[opp_id] = action.get("target_part")
                            damage_is_skill[opp_id] = is_skill_type
                            if image_url is None: image_url = attacker_image
                            self._maybe_burn(uid, opp_id, action, logs)
                            self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                            self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                            self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                            self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                        else:
                            # 🎲 Block vs Skill/Clash/EGO nhắm THẲNG vào mình (KHÔNG phải
                            # One-Sided Attack, KHÔNG phải Clash-vs-Clash ở nhánh trên) —
                            # giải THẬT theo round-by-round Coin (core/coinflip.py::
                            # resolve_clash()), y hệt Clash-vs-Clash, THAY cho so 1 số
                            # `block_val >= dmg` cũ. Dice của Block = đúng số Coin đã
                            # roll ở roll_block() (World PvP: block_dice_caps riêng của
                            # opp_id; PvP thường: 1 Coin).
                            atk_dice = action.get("dice") or 1
                            def_dice = self.block_dice_caps.get(opp_id, 1) if self.is_world_pvp else 1
                            self._rodion_activate_defense(opp_id, uid, "block")  # 🕷️ [On Use] Fuck Off! (trước khi tính power/dice)
                            # 🔥 Sin Resonance — bên tấn công (uid) nhận bonus nếu vừa nối
                            # đủ streak Skill cùng hệ; bên đỡ (opp_id) đang Block (KHÔNG
                            # phải Skill) nên tự bị RESET streak về 0 qua chính lệnh gọi
                            # này (xem docstring sin_resonance_bonus_for_action()).
                            power_bonus_atk = sin_resonance_bonus_for_action(
                                self.players[uid], self.players[uid].get("identity_key"),
                                action.get("type"), action.get("skill_name"),
                            ) + self._rodion_clash_power(self.players[uid], action)
                            power_bonus_def = sin_resonance_bonus_for_action(
                                self.players[opp_id], self.players[opp_id].get("identity_key"),
                                opp_action.get("type"), opp_action.get("skill_name"),
                            ) + self._rodion_fo_power(self.players[opp_id])
                            if self.players[opp_id].get("identity_key") == rodion.RODION_KEY and rodion.is_fuck_off_active(self.players[opp_id]):
                                def_dice = max(def_dice, rodion.FO_COINS)  # "Fuck Off!" có 2 Coin
                            _blk_atk_prof = self._clash_profile(uid, action)
                            _blk_prof = self._clash_profile(opp_id, opp_action, is_block=True, dice=def_dice)
                            block_clash = clash_bridge.run_clash(
                                _blk_atk_prof,
                                _blk_prof,
                                self.players[uid].get("sanity", 0),
                                self.players[opp_id].get("sanity", 0),
                                power_bonus_a=power_bonus_atk, power_bonus_b=power_bonus_def,
                            )
                            # ⚔️ Coin Power CỦA uid (bên tấn công) — con số THẬT dùng để
                            # tính Stagger nếu uid thắng Clash phá Block (xem nhánh "else"
                            # bên dưới: coin_dmg = clash_winner_power(...) rồi *2), KHÔNG
                            # PHẢI `dmg` (ATK dice roll) — 2 số ĐỘC LẬP nhau, roll ATK
                            # không hề dùng ở nhánh phá Block. Tính trước để hiển thị ĐÚNG
                            # số (trước resist/multiplier, chỉ để tham khảo trong embed)
                            # thay vì `dmg` gây hiểu lầm "ATK roll 0 mà vẫn mất nửa máu =
                            # bug" (đã có người chơi report ở bản Dungeon tương ứng).
                            coin_dmg_a_preview = clash_winner_power(block_clash, "a")
                            # 🕷️ RODION — Block-vs-Skill: -1 Eye/Clash; thắng thì +dmg theo Eye mất;
                            # "Fuck Off!" thắng -> kẻ tấn công nhận 2 Burn + 2 Tremor; thua -> Precognition.
                            _rod_ids = [(uid, "atk"), (opp_id, "def")]
                            for _rid, _role in _rod_ids:
                                if self.players[_rid].get("identity_key") == rodion.RODION_KEY:
                                    rodion.on_clash(self.players[_rid])
                            if block_clash["winner"] == "a":
                                if self.players[uid].get("identity_key") == rodion.RODION_KEY and action.get("type") == "skill":
                                    coin_dmg_a_preview = int(round(coin_dmg_a_preview * rodion.on_clash_win(
                                        self.players[uid], action.get("skill_name"), block_clash["remaining_a"])))
                                if self.players[opp_id].get("identity_key") == rodion.RODION_KEY and rodion.on_attacked(self.players[opp_id], "clash_lose"):
                                    logs.append(f"👁️ **{opp_name}** kích hoạt Skill **Precognition** (thua Clash, -5 Eye).")
                            elif block_clash["winner"] == "b" and self.players[opp_id].get("identity_key") == rodion.RODION_KEY \
                                    and rodion.is_fuck_off_active(self.players[opp_id]):
                                _fo_w = rodion.fuck_off_on_win()
                                _ast = ensure_status(self.players[uid])
                                gain_burn(_ast, _fo_w["burn"]); gain_tremor(_ast, _fo_w["tremor"])
                                logs.append(f"🔫 **Fuck Off!** — **{name}** nhận {_fo_w['burn']} Bỏng + {_fo_w['tremor']} Chấn Động!")
                                _fo_rolls = rodion.fuck_off_counter_rolls(block_clash["remaining_b"])
                                _fo_act = {"type": "skill", "skill_name": "Fuck Off!", "dice": len(_fo_rolls)}
                                _fo_dmg = self._apply_resist_to_damage(opp_id, uid, sum(_fo_rolls), _fo_act)
                                _fo_dmg = round(_fo_dmg * incoming_damage_multiplier(_ast))
                                logs.append(f"🔫 **Fuck Off!** phản đòn {len(_fo_rolls)} Coin, gây **{_fo_dmg}** sát thương lên **{name}**!")
                                self._deal_damage(uid, _fo_dmg, None, logs, is_skill_type=True)
                            _rounds_txt = clash_bridge.rounds_text(block_clash, name, opp_name)
                            if _rounds_txt:
                                logs.append(f"🎲 **Va Chạm Coin (Block):** {_rounds_txt}")
                            # ⚔️🎲 Cùng data đầy đủ cho embed "quy trình so Coin" (bổ sung
                            # BÊN CẠNH dòng text tóm tắt ở trên, KHÔNG thay thế — dòng text
                            # vẫn nằm trong embed "Kết Quả" chính như cũ).
                            clash_scenes.append({
                                "actor_a_name": name,
                                "actor_b_name": opp_name,
                                "actor_a_image": (
                                    getattr(self.players[uid]["identity"], "clash_image_url", None)
                                    or self.players[uid]["identity"].image_url
                                ),
                                "actor_b_image": self.players[opp_id]["identity"].block_image_url,
                                "action_name": "Block",
                                "dice_a": atk_dice,
                                "dice_b": def_dice,
                                "rounds": block_clash["rounds"],
                                "engine": "v2",
                                "clash_count": block_clash["clash_count"],
                                "cancelled": block_clash["cancelled"],
                                "slots": block_clash["slots"],
                                "profile_a": block_clash["profile_a"],
                                "profile_b": block_clash["profile_b"],
                                "winner": block_clash["winner"],
                                "remaining_a": block_clash["remaining_a"],
                                "remaining_b": block_clash["remaining_b"],
                                # 📊 SNAPSHOT HP/Sanity/Status lúc vào Clash — xem giải
                                # thích đầy đủ ở nhánh Clash-vs-Clash phía trên file này.
                                "actor_a_hp": self.players[uid].get("hp", 0),
                                "actor_a_max_hp": self.players[uid].get("max_hp", 0),
                                "actor_a_sanity": self.players[uid].get("sanity", 0),
                                "actor_a_status": dict(ensure_status(self.players[uid])),
                                "actor_a_id_key": self.players[uid].get("identity_key"),
                                "actor_b_hp": self.players[opp_id].get("hp", 0),
                                "actor_b_max_hp": self.players[opp_id].get("max_hp", 0),
                                "actor_b_sanity": self.players[opp_id].get("sanity", 0),
                                "actor_b_status": dict(ensure_status(self.players[opp_id])),
                                "actor_b_id_key": self.players[opp_id].get("identity_key"),
                                # 🎲 Số ĐÃ ROLL thật — actor_a (uid) đang TẤN CÔNG (ATK,
                                # biến `dmg`), actor_b (opp_id) đang PHÒNG THỦ (DEF, biến
                                # `block_val`) — KHÁC nhánh Clash-vs-Clash (cả 2 đều ATK)
                                # nên gắn nhãn riêng để embed hiện đúng "ATK" / "DEF".
                                # ⚠️ Chỉ hiện dmg (ATK roll) khi uid KHÔNG thắng Clash —
                                # lúc đó số này chưa dùng tới gì cả. Khi uid THẮNG (phá
                                # Block, winner=="a") -> đổi sang hiện coin_dmg_a_preview,
                                # đúng con số (trước resist/multiplier) sẽ nhân đôi thành
                                # Stagger dmg thật, xem ghi chú phía trên.
                                "actor_a_dmg_roll": coin_dmg_a_preview if block_clash["winner"] == "a" else dmg,
                                "actor_a_dmg_roll_label": (
                                    "⚔️ Coin Power (Stagger ~ số này x2)"
                                    if block_clash["winner"] == "a"
                                    else "🎲 Sát Thương (ATK) đã roll"
                                ),
                                "actor_b_dmg_roll": block_val,
                                "actor_b_dmg_roll_label": "🛡️ Phòng Thủ (DEF) đã roll",
                            })

                            # 🏷️ Nhãn mức độ chênh lệch Power TỪ GÓC NHÌN của opp_id (bên
                            # đang Block) — dùng CHUNG cho cả 3 nhánh thắng/hoà/thua bên
                            # dưới, y hệt cách embed round-by-round (cogs/combat.py) đã
                            # hiện: thắng chỉ ra Cân Bằng..Áp Đảo, còn THUA thì có thể ra
                            # BẤT KỲ mốc nào (kể cả Rất Bất Lợi) — không còn hiện suông
                            # "ĐỠ TRƯỢT" mà không rõ chênh lệch bao nhiêu.
                            _block_status_line = clash_status_line(
                                block_clash["total_power_b"], block_clash["total_power_a"]
                            )
                            if block_clash["winner"] == "b":
                                logs.append(f"🛡️ **{opp_name}** đã ĐỠ THÀNH CÔNG đòn của **{name}** (thắng Clash Coin, còn dư {block_clash['remaining_b']} Coin) — {_block_status_line}!")
                                self._register_butler_block(opp_id, logs)
                                if image_url is None: image_url = self._block_image(opp_id)
                                # 🔁 Counter: Guard có "counter": True (VD Sancho) thắng Clash -> đánh trả bằng xu còn sống.
                                _blk_def = get_guard_skill(self.players[opp_id].get("identity_key"))
                                if is_counter(_blk_def):
                                    _cnt_act = {"type": "skill", "skill_name": _blk_def["name"], "value": 1}
                                    _cnt = self._clash_attack_one(opp_id, uid, _cnt_act, _blk_prof, block_clash, "b", is_winner=True)
                                    if _cnt["total"] > 0:
                                        logs.append(f"⚔️ **{opp_name}** phản đòn bằng {_blk_def['name']}, gây **{_cnt['total']}** sát thương lên **{name}**!")
                                        self._deal_damage(uid, _cnt["total"], None, logs, is_skill_type=True)
                            elif block_clash["winner"] == "draw":
                                logs.append(f"⚖️ **{opp_name}** ĐỠ HOÀ Coin với **{name}** — cả 2 cùng vỡ sạch Coin, không ai mất máu!")
                                if image_url is None: image_url = self._block_image(opp_id)
                            else:
                                # Block thua sạch Coin — sát thương THẬT = tổng Coin
                                # Power của bên thắng (attacker) qua các vòng, KHÔNG
                                # phải nguyên `dmg` đã roll tổng từ đầu.
                                coin_dmg = coin_dmg_a_preview
                                if BLOCK_BREAK_RULE == "game":
                                    coin_dmg = max(1, coin_dmg - int(block_clash.get("total_power_b", 0) or 0))
                                coin_dmg = self._apply_resist_to_damage(uid, opp_id, coin_dmg, action)
                                coin_dmg = round(coin_dmg * incoming_damage_multiplier(ensure_status(self.players[opp_id])))
                                # 🕸️ RYŌSHŪ — miễn nhiễm Stagger (xem nhánh song song phía trên).
                                if self.players[opp_id].get("ryoshu_stagger_immune"):
                                    logs.append(f"🕸️ **{opp_name}** ĐỠ TRƯỢT (thua Clash Coin, {_block_status_line}) nhưng MIỄN NHIỄM STAGGER — chỉ nhận **{coin_dmg}** sát thương (theo Coin Power), không bị choáng!")
                                    damage_to_deal[opp_id] += coin_dmg
                                elif BLOCK_BREAK_RULE == "game":
                                    logs.append(f"🛡️ **{opp_name}** ĐỠ TRƯỢT (thua Clash Coin, {_block_status_line}) — Guard giảm {int(block_clash.get('total_power_b', 0) or 0)} sát thương, nhận **{coin_dmg}**!")
                                    damage_to_deal[opp_id] += coin_dmg
                                else:
                                    coin_dmg *= 2  # 💫 Stagger x2, tính TRÊN Coin Power (không phải dmg gốc).
                                    logs.append(f"💫 **{opp_name}** ĐỠ TRƯỢT (thua Clash Coin, {_block_status_line}) và bị **STAGGER**! Nhận **{coin_dmg}** sát thương (Coin Power x2) và choáng!")
                                    damage_to_deal[opp_id] += coin_dmg
                                    self.players[opp_id]["stagger_turns"] = 1
                                damage_target_part[opp_id] = action.get("target_part")
                                damage_is_skill[opp_id] = is_skill_type
                                if image_url is None: image_url = attacker_image
                                self._maybe_burn(uid, opp_id, action, logs)
                                self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                                self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                                self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                                self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                    else:
                        effective = opp_id == self.butler_id or self.players[opp_id]["block_charges"] > 0
                        if effective:
                            if self.players[opp_id]["block_charges"] > 0: self.players[opp_id]["block_charges"] -= 1
                            logs.append(f"🛡️ **{opp_name}** đã CHẶN ĐƯỢC đòn thường của **{name}** nhờ Nội tại!")
                            self._register_butler_block(opp_id, logs)
                            if image_url is None: image_url = self._block_image(opp_id)
                        else:
                            logs.append(f"🎯 **{name}** {action_desc} xuyên qua lớp block, gây **{dmg}** sát thương.")
                            damage_to_deal[opp_id] += dmg
                            damage_target_part[opp_id] = action.get("target_part")
                            damage_is_skill[opp_id] = is_skill_type
                            if image_url is None: image_url = attacker_image
                            self._maybe_burn(uid, opp_id, action, logs)
                            self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                            self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                            self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                            self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                elif opp_action["type"] == "skill" and any_is_counter(opp_action.get("coin_types")) and is_skill_type:
                    # 🔁 Counter Coin — opp_id vừa dùng 1 Skill mang Counter Coin, VÀ uid
                    # đang tấn công bằng chính Skill/EGO (is_skill_type) -> đúng điều kiện
                    # kích hoạt ("Khi Dùng Counter Với Skill Người Chơi Khác"). Sát thương
                    # của opp_id (Counter) tự tính bình thường ở lượt xử lý riêng của
                    # opp_id bên dưới vòng lặp (không cần thêm gì ở đây) — phần này CHỈ lo
                    # việc huỷ đòn của uid lên opp_id.
                    if counter_cancels_action_multi(action.get("coin_types")):
                        logs.append(f"🔁 **Counter Coin!** **{opp_name}** phản đòn, HUỶ BỎ hoàn toàn {action_desc} của **{name}**!")
                        if image_url is None: image_url = self._block_image(opp_id)
                    else:
                        logs.append(f"🛡️ **Unbreakable Coin!** **{name}** {action_desc} xuyên qua Counter của **{opp_name}**, vẫn gây **{dmg}** sát thương.")
                        damage_to_deal[opp_id] += dmg
                        damage_target_part[opp_id] = action.get("target_part")
                        damage_is_skill[opp_id] = is_skill_type
                        if image_url is None: image_url = attacker_image
                        self._maybe_burn(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                        self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                        self._maybe_status_kit_on_ego(uid, opp_id, action, logs)
                else:
                    dmg = self._rien_unopposed_damage(uid, opp_id, action, dmg)   # 🕷️ vũ khí/Shin/Grace/Level cho đòn một chiều của Rien; Rien bị đánh: -50%/-75%
                    logs.append(f"🎯 **{name}** {action_desc}, chém thẳng vào **{opp_name}** gây **{dmg}** sát thương.")
                    if self.players[opp_id].get("identity_key") == rodion.RODION_KEY and rodion.on_attacked(self.players[opp_id], "unopposed"):
                        logs.append(f"👁️ **{opp_name}** kích hoạt Skill **Precognition** (bị đánh Unopposed, -3 Eye).")
                    damage_to_deal[opp_id] += dmg
                    damage_target_part[opp_id] = action.get("target_part")
                    damage_is_skill[opp_id] = is_skill_type
                    if image_url is None: image_url = attacker_image
                    self._maybe_burn(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_attack(uid, opp_id, action, logs)
                    self._maybe_bloodied_hand_effect(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_skill(uid, opp_id, action, logs)
                    self._maybe_status_kit_on_ego(uid, opp_id, action, logs)

            for uid, dmg in damage_to_deal.items():
                if dmg <= 0:
                    continue
                self._deal_damage(uid, dmg, damage_target_part.get(uid), logs, is_skill_type=damage_is_skill.get(uid, False))

        # 🤖 Áp dụng THẬT các đòn Attack/Skill do AI Phần Thân roll ở đầu hàm (xem
        # corrosion_parts_pending phía trên) — 1 đợt tấn công phụ, SAU KHI sát thương
        # chính (Clash/Đánh Đơn Phương) của lượt đã xử lý xong. rỗng (no-op) cho mọi
        # trận không có Phần Thân.
        self._apply_corrosion_parts_actions(corrosion_parts_pending, logs)

        # 💥 Check ngưỡng Stagger toàn cục (CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT)
        # SAU KHI mọi sát thương của lượt này (Clash LẪN Đánh Đơn Phương ở trên) đã áp
        # dụng thật vào HP — CHỈ kích hoạt ĐÚNG 1 LẦN/trận (player["global_stagger_triggered"]),
        # CHỈ cho player ĐANG có Phần Thân (has_parts() False -> bỏ qua hoàn toàn, không
        # ảnh hưởng PvP/Dungeon thường). Đặt SAU nhánh if/else Clash-vs-Đánh-Đơn-Phương
        # (không lồng bên trong) để bắt được CẢ 2 nguồn sát thương như nhau.
        for uid in p_ids:
            player = self.players[uid]
            if player.get("global_stagger_triggered", False):
                continue
            if not corrosion_body_parts.has_parts(player):
                continue
            if corrosion_body_parts.is_self_preservation_mode(player, CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT):
                player["global_stagger_triggered"] = True
                player["stagger_turns"] = max(player.get("stagger_turns", 0), STAGGER_STUN_TURNS)
                logs.append(
                    f"⚠️ **{player['name']}** đã tụt xuống dưới "
                    f"{int(CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT * 100)}% Tổng HP! "
                    f"CHOÁNG TOÀN THÂN (cả Lõi lẫn Phần Thân) trong {STAGGER_STUN_TURNS} lượt "
                    f"— Block của Lõi từ giờ KHÔNG còn chặn được Skill/EGO nữa!"
                )

        # ⏳ Giảm dần thời lượng 3 buff/debuff theo LƯỢT (Fragile/Shin/Freeze) — KHÔNG
        # phải DoT nên không nằm trong tick_all_dots()/_process_dot(), tick riêng ở cuối
        # mỗi lượt thường (không tick ở Lượt Tốc Độ — đó là 1 lượt "phụ" trong cùng 1
        # lượt chính, tick 2 lần/lượt sẽ làm hiệu ứng hết quá nhanh).
        if is_final_slot_round:
            self._rien_turn_end(p_ids, logs)   # 🕷️ Rien: Undertake Prescript, Shin, Unlock, Panic Recovery
            for uid in p_ids:
                st = ensure_status(self.players[uid])
                tick_fragile(st)
                tick_shin(st)
                tick_freeze(st)

            self.reset_actions()
            self.turn += 1
            self.advance_slots_for_new_turn()  # 🎰 Ô Hành Động — no-op nếu squad mode.

        return {"logs": logs, "winner_id": None, "image_url": image_url, "clash_scenes": clash_scenes}