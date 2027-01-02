"""Game engine cho chế độ Dungeon (PvE / Co-op). KHÔNG import discord vào đây."""
import logging
import random
import time

from data.identities import IDENTITY_DB
import data.assets as assets
from core.models import (
    get_max_hp, parse_range, get_atk_range, get_ego_skill, get_evade_chance, is_state_ego,
    identity_atk_level, identity_def_level,
    get_manifest_skill, get_manifest_skill_effect, get_corrosion_sprites,
    get_corrosion_skill, get_corrosion_skills, resolve_ardor_blossom_star,
    should_apply_flat_burn, apply_flat_burn,
    get_corrosion_skill_image, get_corrosion_skill_image_for, get_skill_image, get_corrosion_max_hp,
    has_hardblood, gain_hardblood, decay_hardblood, get_hardblood_variant, get_hardblood_stage,
    has_poise, gain_poise, roll_poise_crit, consume_poise_for_ego, decay_poise_turn_end,
    has_bloodied_hand, get_bloodied_hand_stage, get_bloodied_hand_dmg_bonus,
    get_bloodied_hand_skill_image, bloodied_hand_inflicts_rupture_bleed, apply_bloodied_hand_rupture_bleed,
    has_corrosion_status, get_mask_max_hp, get_masked_skill_image, get_combo_partner,
    get_masked_extra_skills, apply_angelica_unmask, apply_angelica_remask,
    get_angelica_tank_lockdown_hp_percent, roll_angelica_weapon_pull,
    Skill,
    # 🕸️ RYŌSHŪ (Blade of the House of Spiders) — 8 điểm wiring, xem từng khối comment
    # "🕸️ RYŌSHŪ —" rải trong file này để biết wiring tại đâu:
    #   1. entanglement_dmg_bonus()               -> nhân vào dmg Skill "Rend Space".
    #   2. get_bladetrail_dmg_multiplier()/inflict_bladetrail() -> debuff mục tiêu qua
    #      Skill "Tripleslash", nhân vào dmg Slash BẤT KỲ ai gây lên mục tiêu đó.
    #   3. apply_phantom_trace()/consume_phantom_trace() -> gắn qua Skill "Inevitable
    #      Termination", tiêu thụ ở Đánh Thường (roll_attack) kế tiếp.
    #   4. get_afterimage_reverberation_multiplier() -> nhân vào dmg ngay khi
    #      roll_poise_crit() trả về True (Poise Crit vừa nổ).
    #   5. apply_corrosion_poise_overflow() -> gọi ở nhánh Skill Ăn Mòn
    #      ("Great Trichiliocosm (Ăn Mòn)") của "ryoshu blade".
    #   6. raise_entanglement_cap() -> gọi khi "Rend Space - String Connection" (Skill
    #      cuối) trúng đích — hàm này TỪNG tồn tại từ trước nhưng KHÔNG BAO GIỜ được
    #      gọi ở bất kỳ đâu cả (đã kiểm tra lại toàn bộ file cũ), nay đã wire.
    #   7. gain_entangled_life()/consume_entangled_life_multiplier() -> gọi trong
    #      roll_ego() (Thức Tỉnh) VÀ nhánh Skill Ăn Mòn (cùng chỗ #5). 2 hàm này CHƯA
    #      TỪNG tồn tại trong core/models.py trước bản này (dù
    #      ryoshu_hos_full_patch_v6.py từng đánh dấu ✅ "làm được") — viết mới, số THẬT
    #      lấy từ eldritchtools.com/egos/20409.
    #   8. Shin (心) — apply_shin() giờ gọi TRỰC TIẾP ngay trong roll_skill() (khối "🕸️
    #      RYŌSHŪ") lúc DÙNG "Rend Space - String Connection", KHÔNG còn wire qua
    #      data/status_kit.py (RYOSHU_BLADE_KIT) nữa — bản cũ chỉ kích hoạt khi Skill
    #      TRÚNG ĐÍCH (sai điều kiện "dùng là có" của game gốc). +10% dmg Crit khi Shin
    #      active nằm ở core/models.py::roll_poise_crit(); -20% dmg nhận (giản lược,
    #      mọi nguồn) nằm ở core/status_effects.py::incoming_damage_multiplier().
    # (String Severance — giảm dmg NHẬN VÀO — wire riêng ở resolve_turn(), xem khối
    # "player_frag" bên dưới, KHÔNG cần thêm import ở đây vì chỉ đọc thẳng
    # player["string_severance"] đã có sẵn.)
    entanglement_dmg_bonus, raise_entanglement_cap,
    inflict_bladetrail, get_bladetrail_dmg_multiplier,
    gain_dsb, reset_dsb_turn_gain,  # 🗡️ DSB (Dihui Star's Blade) — TRÊN player, KHÁC Bladetrail.
    apply_phantom_trace, consume_phantom_trace, PHANTOM_TRACE_DMG_BONUS,
    get_afterimage_reverberation_multiplier,
    apply_corrosion_poise_overflow,
    gain_entangled_life, consume_entangled_life_multiplier,
    # 🕸️ RYŌSHŪ — ngưỡng DSB (Dihui Star's Blade, TRÊN player — KHÁC stack Bladetrail
    # nằm trên Quái) để tự động kích hoạt "Rend Space - String Connection" cuối lượt,
    # mirror core/battle.py (PvP). Nguồn DUY NHẤT của con số này là core/models.py —
    # xem _maybe_ryoshu_dihui_auto_trigger().
    RYOSHU_DIHUI_TRIGGER_THRESHOLD,
)
# 🕊️ Araya (Bù Nhìn) — id ảo tự động đi kèm Ryōshū, xem docstring đầu core/araya.py.
from core.araya import spawn_araya, gain_dsb_with_araya, maybe_shatter_araya
# 🩸🔥 Mortenax Blade — toàn bộ cơ chế Huyết Hỏa/Karma/Nhục Thân Bất Hoại/Blazing
# Flames/Infinite Fury nằm ở core/mortenax.py (pure Python, xem docstring đầu file đó).
from core import mortenax
from core import rodion  # 🕷️ Rodion (HoS Thumb Nursefather) — xem core/rodion.py
from core.models import get_poise_config as _rod_poise_cfg, POISE_MAX as _ROD_POISE_MAX
from core.models import get_speed_percent  # 🕷️ Rodion — Support Passive (đồng minh Speed cao nhất)
from core.mortenax import MORTENAX_KEY
# 🕸️🕷️ House of Spiders (Ryōshū + Rien) — synergy 2 điểm, xem docstring đầu
# core/house_of_spiders.py:
#   1. redirect_incoming_damage() -> gọi tại MỌI điểm trừ HP người chơi do đòn quái/
#      Clash thật trong resolve_turn() (7 điểm, xem từng khối "🕸️🕷️ HoS —").
#   2. apply_hos_ally_death()/hos_dmg_multiplier() -> gọi trong roll_attack()/
#      roll_skill() (áp dụng buff) và ngay cạnh khối buff Ryōshū hiện có trong
#      resolve_turn() (khối "newly_dead_players" -> cấp buff khi Rien vừa chết).
from core.house_of_spiders import (
    RIEN_KEY as HOS_RIEN_KEY, redirect_incoming_damage as hos_redirect_damage,
    apply_hos_ally_death as hos_apply_ally_death, hos_dmg_multiplier,
    hos_shield_dmg_multiplier, pop_hos_entanglement_pending,
    is_hos_member as hos_is_member, hos_shield_turn_start_percent,
)
# ☣️🧊 Status Effects engine (core/status_effects.py) + bảng gán theo Identity
# (data/status_kit.py) — xem battle.py (đã wire trước) để biết mẫu tích hợp. Dungeon
# dùng CHUNG engine này để không viết trùng lặp, chỉ khác chỗ gọi vì Dungeon có nhiều
# quái cùng lúc (self.enemies là dict theo index) thay vì đúng 1 đối thủ như PvP.
from core.status_effects import promote_next_turn, damage_dealt_multiplier, bind_speed_bonus, queue_next_turn, apply_fragile  # ⏭️ Power Up/Down, Damage Up "lượt sau" (mục 17)
from core.status_effects import (
    ensure_status, tick_all_dots, incoming_damage_multiplier, roll_with_shin, is_shin_active,
    is_stunned_by_freeze, tick_freeze, tick_fragile, tick_shin,
    apply_freeze, apply_fragile, apply_shin, gain_power, consume_power_bonus,
    gain_heal_stack, trigger_heal, grant_follow_up, has_follow_up, consume_follow_up,
    gain_bleed, gain_burn, gain_poison, gain_rupture, gain_tremor, gain_sink, gain_mang, sinking_hit,
    consume_mang_crit, defense_level_block_multiplier, grant_shield_percent_hp,
    consume_shield,
)
from data.status_kit import get_skill_effects, get_kit, get_follow_up_consumer
# --- The Black Silence: Hồi Ức + 4 Phase "Image of the Bygone(s)" ---
# Kích hoạt khi Angelica (player, cùng team Dungeon) tử vong VÀ có đồng đội đang
# equip "the black silence" còn sống -> ép người đó vào FLASHBACK_DISTORTED_EGO,
# rồi lần lượt rơi qua PHASE_ORDER khi bygone_phase hiện tại về 0 HP (xem
# _check_phase_transition, resolve_turn, _find_skill, roll_skill bên dưới).
from data.black_silence_bygone_phases import (
    FLASHBACK_DISTORTED_EGO, get_flashback_skill_list,
    PHASE_ORDER, PHASES, get_unlocked_skills, get_unlocked_execute_skills,
    next_phase, resolve_execute_skill_use, execute_damage_against,
    resolve_learn_clash_copy, learn_clash_win_effect,
    PULSATION_CHAIN_COOLDOWN,
)
# 🪙 Coin Type (Normal/Unbreakable/Counter/Follow-Up/Lucky/AOE) — xem core/coin_types.py.
# Mirror ĐÚNG những gì đã wiring ở battle.py (PvP): Lucky (roll_skill), Unbreakable (thua
# Clash vẫn xuyên 50% dmg), Counter (huỷ đòn Skill/EGO đối phương) và AOE — CẢ 2 vế: nửa
# Unclashable (chặn không cho vào cặp Clash, mirror battle.py) LẪN nửa "nhắm trúng TOÀN
# BỘ mục tiêu" (MỚI — xem _apply_aoe_splash() trong resolve_turn(), phần riêng của
# Dungeon vì PvP chỉ có 1 đối thủ nên không cần multi-target). Follow-Up Coin (MỚI) gate
# ngay trong roll_skill(), mirror battle.py: is_follow_up_coin()==True mà chưa có cờ
# has_follow_up() -> chặn dùng Skill, không chỉ mất bonus dmg như trước.
# ⚔️🎲 CLASH ENGINE v2 (core/clash_engine.py + core/clash_bridge.py) — mirror core/battle.py.
import core.clash_bridge as clash_bridge
from core import mao_faust_state
from core import npc_profile
from core import garion_state
from data import garion_kit
from core import kali_state
from data import kali_kit
from core import vergilius_state
from data import vergilius_kit
from core.models import get_def_range
from data.defense_skills import get_guard_skill, get_evade_skill, is_counter  # Guard/Evade/Counter thật theo thẻ
from core.clash_engine import flip_coins, attack_coins as _engine_attack_coins, level_damage_modifier as _level_dmg_mod, level_clash_bonus as _level_clash_bonus
from core.skill_effects import fire as _fire_skill_effects  # 📜 hiệu ứng skill kiểu thẻ Limbus
from data.skill_effects import get_skill_effects as get_card_skill_effects  # tên riêng: không đè data.status_kit.get_skill_effects
from data import rien_kit  # 🕷️ kit Rien theo wiki (Final Power Clash Win, Fortuna, Indulgence, Unlock)
import core.rien_state as rien_state
from data import don_kit  # 🌸 Don Quixote [Index Proxy]
import core.don_state as don_state
from data import qoh_don_kit  # 💗 Lobotomy E.G.O::In the Name of Love and Hate Don Quixote (QoH)
import core.qoh_state as qoh_state
from data import sword_rodion_kit  # 🗡️ Lobotomy E.G.O::The Sword Sharpened with Tears Rodion (Blessing / Despair)
import core.sword_rodion_state as sword_state
from data import atk_weight as _atk_weight_mod
from core.damage_types import roll_coin_weapon as _roll_coin_weapon, weapon_match_bonus as _weapon_match_bonus, get_resist_multiplier_for_type as _resist_for_type, get_damage_type_for_action as _dmg_type_for_action
from core.skill_effects_text import describe_effects as _describe_effects  # 📜 mô tả hiệu ứng cho /nham
from data.atk_weight import (  # ⚖️ Atk Weight: skill đánh nhiều mục tiêu (burst = cả đống một lúc, sequential = từng đứa)
    get_atk_weight, get_atk_mode, plan_weight_beats, weight_squares, MODE_SEQUENTIAL,
)
from core.coin_types import (
    roll_lucky_damage_multi, resolve_clash_loss_damage_multi, is_unclashable_multi,
    coin_types_badge, any_is_counter, counter_cancels_action_multi, any_is_follow_up,
    any_is_aoe, normalize_coin_types, roll_coin_hits,
)
# 🎲 CLASH ROUND-BY-ROUND + STAGGER THRESHOLD + TEAM SPLIT SCENE (core/coinflip.py) —
# BƯỚC 3 (XONG): wiring resolve_clash() vào ĐÚNG 1 điểm Clash chính (player vs enemy
# trực tiếp, khối "is_clashing" trong resolve_turn()) THAY cho so `base_dmg > e_dmg` cũ.
# ⚠️ CHỈ đổi PHẦN XÁC ĐỊNH THẮNG/THUA — công thức tính SÁT THƯƠNG (`clash_win_dmg`/
# `clash_lose_dmg`, Fragile/Kháng/Unbreakable...) GIỮ NGUYÊN 100% như cũ, vì
# resolve_clash() cố ý KHÔNG tự bịa công thức dmg (xem docstring hàm đó) — chỉ đổi
# NGUỒN quyết định ai thắng, từ so 1 lần (tổng dmg đã roll) sang round-by-round Coin
# thật (Sanity mỗi bên). check_stagger_thresholds() được gắn thêm NGAY SAU mỗi điểm
# trừ HP trong khối Clash này -> xuyên mốc 75/50/25% Max HP = Choáng 1 Lượt (Freeze) +
# -15 Sanity riêng, xem ghi chú tại chỗ gọi. Rà lại: KHÔNG còn điểm Clash nào khác cần
# wiring trong file này — mọi Clash player-vs-enemy khác (kể cả Learn copy Clash của
# The Black Silence) đều tự đi qua ĐÚNG khối "is_clashing" này, e_act được đánh dấu
# "cancelled" sau khi giải xong nên vòng lặp enemy-vs-player không xử lý trùng.
# core/battle.py (PvP/World Corrosion) đã wiring riêng ở Bước 4 (mirror y hệt).
#
# BƯỚC 5 (XONG): roll_team_split_scene() quyết định có TÁCH "cảnh 1v1" (1 embed riêng/
# actor, action_log_groups) hay GỘP CHUNG vào 1 embed "Kết Quả Lượt" — Solo 100%, Team
# 25% (TEAM_CLASH_SPLIT_SCENE_CHANCE) — xem chỗ gọi ở cuối resolve_turn(), ngay trước
# khi build "action_log_groups"/"preamble_logs" trả về cho cogs/combat.py.
from core.coinflip import (
    resolve_clash, check_stagger_thresholds, roll_team_split_scene, clash_winner_power,
    clash_rounds_text, sin_resonance_bonus_for_action,
    # 🎯 XEM TRƯỚC (preview_player_power()/enemy_intel() bên dưới, dùng cho lệnh
    # `/nham`+`/check` ở cogs/combat.py) — 3 hàm THUẦN (KHÔNG mutate gì) tái dùng lại
    # ĐÚNG công thức Power/Coin thật của sin_resonance_bonus_for_action() nhưng KHÔNG
    # gọi thẳng hàm đó (nó TỰ GHI player["last_sin_key"]/"last_sin_streak" như tác dụng
    # phụ — không được phép dùng ở 1 lệnh chỉ "xem trước", chưa thật sự hành động).
    sin_streak_after_use, sin_resonance_power_bonus,
    sanity_level_multiplier,
    # 🏷️ Nhãn mức độ chênh lệch Clash (Cân Bằng/Bất Lợi/Áp Đảo...) — gắn thẳng vào
    # dòng log "THẮNG/THUA CLASH Coin" của Block-vs-Skill Coin Clash bên dưới (2
    # nhánh: quái Block đòn người chơi, VÀ người chơi Block đòn quái), y hệt cách
    # embed round-by-round (cogs/combat.py) đã hiện — không chỉ hiện khi thắng.
    clash_status_line,
    # ⭐ Offense Level Diff (core/user_level.py, Level RIÊNG THEO USER) — mirror ĐÚNG
    # wiring đã làm ở core/battle.py (PvP): Level cao hơn đối phương >= 3 -> +1
    # Power/Coin. CHỈ áp dụng cho bên NGƯỜI CHƠI (Quái không có khái niệm Level riêng
    # theo user) — xem 3 điểm gọi resolve_clash() bên dưới.
    offense_level_power_bonus,
)
# ⚔️ Damage Type (Slash/Pierce/Blunt — xem core/damage_types.py) — damage_badge_for_action()
# chèn emoji đúng loại sát thương vào log; get_resist_multiplier_for_action() (MỚI) tra
# ĐÚNG hệ số Kháng theo damage_type thật của action đó. ⚠️ TRƯỚC bản này, Dungeon/Apoc
# hoàn toàn KHÔNG áp dụng Kháng Sát Thương nào (battle.py PvP có get_resist_multiplier()
# cũ, còn dungeon_battle.py thì bỏ trắng) — từ bản này wiring theo ĐÚNG damage_type
# (không phải trung bình cộng 3 dòng như bản battle.py cũ đã sửa) cho CẢ 2 chiều
# (Player -> Quái, Quái -> Player), xem DungeonRun._resist_mult() bên dưới.
from core.damage_types import (
    damage_badge_for_action, get_resist_multiplier_for_action,
    # 🕸️ RYŌSHŪ — Bladetrail chỉ cộng thêm dmg cho đòn Slash (xem wiring ở enemy_frag
    # trong resolve_turn()), cần biết ĐÚNG damage_type thật của action đang gây dmg.
    get_damage_type_for_action, DAMAGE_SLASH,
)
# 🎁 E.G.O Gift Engine (data/dungeon_gifts_db.py) — 3 hook Combat Start/Turn Start/Turn
# End, xem docstring core/dungeon_gift_engine.py. Không gây import vòng (module đó chỉ
# import data.dungeon_gifts_db + core.status_effects).
from core import dungeon_gift_engine
from core import dungeon_shop
from core import action_slots
from core import multi_id  # 👥 chế độ Dungeon nhiều ID
from core import slot_phase  # Ô + Speed của Quái, luật chênh tốc -> một chiều


def _rien_shin_flag(ent) -> bool:
    """True nếu `ent` là Rien đã có Shin (心) = đã cởi mặt nạ -> embed dùng bộ clip Sizzling Wound."""
    try:
        return bool(ent) and ent.get("equip_key") == rien_kit.RIEN_KEY and rien_state.has_shin(ent)
    except Exception:
        return False


def _don_hurt_flag(ent):
    """URL ảnh 'nhận sát thương' của Don theo FORM (thường / Effloresced); không phải Don hoặc chưa điền URL -> None."""
    try:
        if ent and ent.get("equip_key") == don_kit.DON_KEY:
            return don_state.image_for(ent, "hurt") or None
        if ent and ent.get("equip_key") == qoh_don_kit.QOH_KEY:   # 💗 QoH: ảnh hurt theo dạng Plus/Minus
            return qoh_state.image_for(ent, "hurt") or None
        if ent and ent.get("equip_key") == sword_rodion_kit.SWORD_KEY:   # 🗡️ Rodion: ảnh hurt theo dạng Blessing/Despair
            return sword_state.image_for(ent, "hurt") or None
    except Exception:
        pass
    return None


EGO_AWAKEN_DURATION = 5
EGO_AWAKEN_HP_COST_PERCENT = 0.30
EGO_CORROSION_MULTIPLIER = 1.5
EGO_BURST_COOLDOWN = 2
FOCUS_STRIKE_COOLDOWN = 2

# Bảng xác suất GỘP CHUNG áp dụng CHO TỪNG ĐÒN attack/focus/clash (dùng chung
# roll_attack()) khi người chơi ĐANG Ăn Mòn (player["corroded"] = True, đã kích hoạt qua
# /ego trước đó): 70% bình thường / 15% Lệch Mục Tiêu (đánh trúng 1 đồng đội SỐNG ngẫu
# nhiên, KHÔNG BAO GIỜ trúng CHÍNH MÌNH) / 15% Proc EGO (tự động kích hoạt hiệu ứng + sát
# thương y hệt /ego thủ công, nhắm ngẫu nhiên 1 mục tiêu bất kỳ còn sống trên sân — đồng
# đội hoặc quái, KHÔNG BAO GIỜ trúng CHÍNH MÌNH). Đây THUẦN là xác suất may rủi mỗi lần ra
# đòn trong lúc đang Ăn Mòn — KHÔNG có hồi chiêu (cooldown) riêng, khác hoàn toàn với
# cooldown 2 lượt của /ego thủ công (EGO_BURST_COOLDOWN) vốn chỉ áp dụng khi người chơi TỰ
# BẤM /ego.
# KHÁC với lúc kích hoạt Ăn Mòn lần đầu qua /ego (xem roll_ego() — lúc đó luôn random
# 100% giữa đồng đội + quái, không dùng bảng xác suất này).
CORROSION_ACTION_MISFIRE_CHANCE = 0.15
CORROSION_ACTION_EGO_PROC_CHANCE = 0.15

# Bảng xác suất RIÊNG cho Skill lúc ĐANG Ăn Mòn: 60% bình thường / 40% Lệch Mục Tiêu —
# trúng 1 đồng đội SỐNG khác (KHÔNG bao giờ tự trúng chính mình) HOẶC 1 Quái SỐNG bất
# kỳ. Skill lệch KHÔNG bao giờ triệu hồi EGO — sát thương vẫn nguyên là sát thương của
# chính Skill đang dùng, chỉ đổi mục tiêu.
CORROSION_SKILL_MISFIRE_CHANCE = 0.40

# ---------------------------------------------------------------
# Hằng số riêng cho từng EGO Trạng Thái (Manifest)
# ---------------------------------------------------------------
BUTLER_MANIFEST_LIFESTEAL = 0.5
HEISHOU_MANIFEST_EVADE_CHANCE = 0.7
HEISHOU_MANIFEST_COUNTER_BONUS = 1.5
CONTEMPT_MANIFEST_BLOCK_REDUCTION = 0.3

# ---------------------------------------------------------------
# ANGELICA (BETA) — xem ghi chú đầy đủ trong core/battle.py (bản PvP) và
# data/egos.py -> EGO_DB["angelica"]. Các hằng số Soulmates/Kéo Tỉnh/Grief-Stricken
# dưới đây CHỈ có ý nghĩa trong Dungeon (cần đồng đội "the black silence").
# ⚠️ Đây là bản QUY ĐỔI ĐƠN GIẢN HÓA cho lần beta đầu tiên — engine hiện KHÔNG có hệ
# Bind/Paralysis/Fragile hay "hành động phụ miễn phí không tốn lượt" thật sự, nên 2
# passive Soulmates/Grief-Stricken được quy đổi sang cơ chế TƯƠNG ĐƯƠNG gần nhất đã
# có sẵn (dmg bonus / khoá lượt bằng stagger_turns) thay vì implement 1 hệ status
# effect hoàn toàn mới — cần bạn test rồi phản hồi lại nếu muốn đổi cách quy đổi.
# ---------------------------------------------------------------
ANGELICA_KEY = "angelica"
BLACK_SILENCE_KEY = "the black silence"
# Ryōshū (Blade of the House of Spiders) — miễn khoá Skill vì Hoảng Loạn (Sanity <= -20).
# Xem ghi chú đầy đủ ở core/battle.py::RYOSHU_BLADE_KEY — cùng lý do, wire vào
# roll_skill() ở dưới theo pattern angelica_masked, patch v6 chưa từng được wire thật.
RYOSHU_BLADE_KEY = "ryoshu blade"

# ---------------------------------------------------------------
# 🕸️ RYŌSHŪ — DIHUI STAR'S BLADE (Thanh Kiếm Sao Dihui) & Shin (心) AUTO-TRIGGER
# Mirror ĐÚNG cơ chế đã vá ở core/battle.py (PvP, xem khối "DIHUI STAR'S BLADE" ở đó để
# biết đầy đủ lý do/nguồn) — SỬA LẠI cách kích hoạt "Rend Space - String Connection"
# (S3-3): KHÔNG còn tự do dùng tay, mà tự động bắn MIỄN PHÍ cuối lượt khi 1 Quái đang
# mang đủ RYOSHU_DIHUI_TRIGGER_THRESHOLD stack Bladetrail [Afterimage] (đã có sẵn hệ
# này, xem inflict_bladetrail() ở trên) — "Rend Space" (S3-2) chỉ mở khoá tay được ĐÚNG
# 1 lượt kế tiếp sau khi auto-trigger vừa xảy ra. Khác PvP ở chỗ Dungeon có NHIỀU Quái
# cùng lúc (self.enemies) — Bladetrail được tick RIÊNG theo từng Quái (đã gắn qua
# "Tripleslash"), nên _maybe_ryoshu_dihui_auto_trigger() bên dưới LẶP QUA TỪNG Quái còn
# sống, tự bắn 1 phát riêng vào ĐÚNG Quái nào đủ ngưỡng (có thể trúng nhiều Quái/lượt
# nếu nhiều Quái cùng đủ 50 stack) — không giới hạn 1 mục tiêu duy nhất như PvP 1vs1.
# "Xoá thanh Stagger đầu tiên" cũng GIẢN LƯỢC y hệt PvP: lần auto-trigger ĐẦU TIÊN trong
# trận, Ryōshū nhận miễn nhiễm Stagger vĩnh viễn (player["ryoshu_stagger_immune"]).
# ---------------------------------------------------------------
RYOSHU_S3_2_NAME = "Rend Space"                       # "S3-2" theo nguồn — mở khoá tạm thời.
RYOSHU_S3_3_NAME = "Rend Space - String Connection"   # "S3-3" theo nguồn — LUÔN auto-only.
# RYOSHU_DIHUI_TRIGGER_THRESHOLD import từ core.models (nguồn DUY NHẤT, xem ghi chú ở đó).
# ⚠️ MỚI (bản vá "7 Skill đầy đủ") — mirror ĐÚNG core/battle.py, xem docstring đầy đủ ở
# data/identities.py::IDENTITY_DB["ryoshu blade"].
RYOSHU_S1_2_TIANSHA_NAME = "Slay the Heavens - Tiansha"
RYOSHU_S2_2_ECHOSHEAR_NAME = "Tripleslash - Echoshear"
RYOSHU_S3_2B_ECHOSHEAR_NAME = "Rend Space - Echoshear"
# 2 Skill "Echoshear" cần String Severance (player["string_severance"], ĐÃ CÓ SẴN ở
# Dungeon — +1 stack/đồng đội tử trận, xem khối "newly_dead_players" ở resolve_turn())
# >= 1 mới dùng được.
RYOSHU_ECHOSHEAR_NAMES = (RYOSHU_S2_2_ECHOSHEAR_NAME, RYOSHU_S3_2B_ECHOSHEAR_NAME)
# 🕸️ RYŌSHŪ — "Slay the Heavens - Tiansha": gốc là 1 Unopposed Attack CỐ Ý nhắm 1 đồng
# minh The House of Spiders (KHÔNG phải "mất kiểm soát" ngẫu nhiên như Ăn Mòn) — bot TÁI
# DÙNG đúng đường trừ HP "player -> player" đã có sẵn cho nhánh Ăn Mòn lệch mục tiêu (xem
# _roll_corrosion_skill_outcome() + khối "target_id in self.players" trong resolve_turn()),
# nhưng KHÔNG cần đang Ăn Mòn — chỉ cần còn ÍT NHẤT 1 đồng đội HoS khác đang sống. 50% mỗi
# lần dùng Skill này SẼ đánh trúng 1 đồng đội HoS ngẫu nhiên (loại trừ chính Ryōshū) THAY
# VÌ quái đã chọn; nếu không còn đồng đội HoS nào khác sống, tự động đánh mục tiêu đã chọn
# như bình thường (không có ai để "hy sinh"). Xem cờ "is_tiansha_strike" trong
# player["action"] + nhánh log riêng ở resolve_turn() (KHÔNG dùng chung message "MẤT KIỂM
# SOÁT" của Ăn Mòn).
#
# ⚠️ 2 GIỚI HẠN THẬT theo nguồn gốc kỹ năng (xác nhận qua cộng đồng — xem thảo luận kênh
# dev, KHÔNG phải suy đoán):
#   1. CHỈ nhắm được đồng đội thuộc nhóm danh tính "The House of Spiders" (hiện bot chỉ
#      có đúng Rien — RIEN_KEY, ngoài chính Ryōshū) — KHÔNG phải "1 đồng đội ngẫu nhiên
#      bất kỳ" như trước đây. Hết đồng đội HoS còn sống -> Tiansha ngừng hẳn khả năng lệch
#      mục tiêu, tự động đánh Quái như bình thường (KHÔNG rơi về đánh đồng đội thường khác)
#      — xem lọc `hos_is_member()` ở ally_pool bên dưới.
#   2. Mỗi LƯỢT (Turn) chỉ được phép GIẾT tối đa 1 người qua Tiansha, dù nhiều Ryōshū cùng
#      `/evade` trong cùng 1 lượt kích hoạt nhiều lần — đòn Tiansha THỨ 2 trở đi trong cùng
#      lượt mà lẽ ra gây tử vong sẽ bị KẸP lại, chỉ còn đủ trừ HP về 1 (không giết được nữa)
#      — xem biến đếm `tiansha_kills_this_turn` trong _maybe_ryoshu_saikai_evade_trigger().
RYOSHU_TIANSHA_ALLY_CHANCE = 0.5

ANGELICA_MASK_COOLDOWN = 2
ANGELICA_WALTZ_COOLDOWN = 2
ANGELICA_WALTZ_MULTIPLIER = 1.5

SOULMATES_ACTIVE_TURNS = 3     # 3 lượt đang trong chu kỳ (dmg bonus)
SOULMATES_REST_TURNS = 2       # 2 lượt nghỉ giữa 2 chu kỳ
SOULMATES_CYCLE_LENGTH = SOULMATES_ACTIVE_TURNS + SOULMATES_REST_TURNS
SOULMATES_DMG_BONUS_PERCENT = 0.20   # Quy đổi "hành động phụ miễn phí" -> +20% dmg lúc active

GRIEF_STRICKEN_STAGGER_TURNS = 3     # Quy đổi "3 stack Bind/Paralysis/Fragile" -> khoá 3 lượt

# 💥 Ngưỡng Stagger TOÀN CỤC cho Boss có Phần Thân (core/boss_parts.py, mirror
# CORROSION_GLOBAL_STAGGER_THRESHOLD_PERCENT ở core/battle.py — World Corrosion Battle)
# — khi total_hp()/total_max_hp() (lõi + Phần Thân) của 1 THÂN CHÍNH tụt XUỐNG BẰNG
# hoặc DƯỚI ngưỡng này LẦN ĐẦU TIÊN, kích hoạt 1 SỰ KIỆN 1 LẦN DUY NHẤT
# (entity["global_stagger_triggered"]):
#   1. Choáng CẢ thân chính lẫn TOÀN BỘ Phần Thân của nó trong ĐÚNG 1 lượt.
#   2. TỪ ĐÓ VỀ SAU (vĩnh viễn trong trận) — Block của thân chính KHÔNG còn chặn được
#      nữa, mọi đòn trúng đều tính THẲNG True Damage (bỏ qua so kèo block_val >= dmg).
# ⚠️ CỐ Ý dùng field riêng (entity["global_stagger_stun_turns"]) thay vì tái dùng hệ
# Freeze sẵn có (apply_freeze/tick_freeze, core/status_effects.py) — Freeze áp DỮA
# LƯỢT (mid resolve_turn()) rồi bị tick NGAY ở CUỐI CHÍNH lượt đó (xem vòng lặp tick
# fragile/shin/freeze cuối resolve_turn()), khiến 1 lượt Freeze "turns=1" bị tiêu mất
# NGAY trong lượt áp dụng, không thực sự khoá được lượt kế tiếp như tên gọi. Field
# riêng này tự kiểm soát ĐÚNG thời điểm gate + trừ (đều ở ĐẦU resolve_turn(), xem 2 chỗ
# gọi trong hàm đó) — không phụ thuộc/không sửa gì cơ chế Freeze hiện có.
BOSS_GLOBAL_STAGGER_THRESHOLD_PERCENT = 0.5

# =================================================================
# 👑 "THE BLACK SILENCE" — CLASH KHÔNG BỊ TRỪNG PHẠT BỞI SANITY ÂM LÚC ĂN MÒN
# =================================================================
# Trước bản vá này, EGO Ăn Mòn của Black Silence phải Unclashable HOÀN TOÀN (né Clash,
# xem `clash_eligible` trong resolve_turn()) vì heads_chance_from_sanity() (core/
# coinflip.py) bóp tỉ lệ Ngửa xuống gần sàn 5% đúng lúc Sanity ÂM kích hoạt nó — dẫn
# tới thua/hoà Clash gần như chắc chắn dù dmg đã x1.5. Cách vá đó giải quyết được vấn
# đề nhưng đổi lại Black Silence KHÔNG BAO GIỜ thật sự "Clash" được lúc Ăn Mòn (chỉ có
# Đánh Đơn Phương), và Skill Ăn Mòn (không phải EGO) vẫn bị bỏ sót, chịu nguyên bất lợi.
#
# ⚔️ CÁCH VÁ MỚI: thay vì né Clash, PHẢN CHIẾU (mirror) Sanity ÂM thành DƯƠNG cùng độ
# lớn CHỈ khi tính tỉ lệ Ngửa cho ĐÚNG lúc Black Silence tung EGO/Skill Ăn Mòn — Sanity
# càng âm (càng mất kiểm soát), tỉ lệ Ngửa/thắng Clash càng CAO, đúng tinh thần boss
# "The Black Silence" gốc trong Library of Ruina: cơn điên loạn/Ăn Mòn của hắn LÀ sức
# mạnh, không phải điểm yếu khiến hắn yếu thế hơn khi Clash. Nhờ vậy KHÔNG cần
# Unclashable riêng nữa — Black Silence Ăn Mòn giờ tung chiêu VÀ Clash bình thường như
# mọi id khác, chỉ khác ở chỗ nó mạnh hơn hẳn lúc Clash thay vì yếu hơn.
#
# CHỈ áp dụng cho ĐÚNG action đang thi triển là is_corrosion (EGO Ăn Mòn) hoặc
# is_corrosion_skill (Skill Ăn Mòn) CỦA CHÍNH Black Silence, và CHỈ khi Sanity thật sự
# đang âm — Attack/Clash/Skill THƯỜNG (kể cả lúc corroded=True nhưng dùng đòn không
# phải Ăn Mòn) và mọi id khác vẫn dùng Sanity thật 100%, không ảnh hưởng gì tới cân
# bằng Coinflip chung.
def _clash_sanity(entity: dict, act: dict) -> int:
    """Sanity DÙNG RIÊNG để giải Clash (resolve_clash) cho 1 bên — xem khối comment
    ngay phía trên để biết lý do/phạm vi ngoại lệ Black Silence."""
    sanity = entity.get("sanity", 0)
    is_black_silence_corrosion = (
        entity.get("equip_key") == BLACK_SILENCE_KEY
        and (act.get("is_corrosion") or act.get("is_corrosion_skill"))
    )
    if is_black_silence_corrosion and sanity < 0:
        return -sanity
    return sanity


# ⚔️ Giống Limbus: skill/đòn của người chơi gặp đòn của Quái đang NHẮM CHÍNH MÌNH thì luôn Clash
# (trước đây chỉ Clash khi 1 bên bấm !clash, còn lại rơi về "ĐỐI MẶT" = đánh đơn phương cả 2 chiều).
# Muốn thêm loại nào Clash thì thêm vào CLASH_TYPES.
CLASH_TYPES = ("clash", "skill", "ego")  # Attack/Focus KHÔNG Clash; chỉ Clash/Skill/EGO mới ghép cặp

# Hoảng Loạn (Sanity <= -20) khoá lệnh Skill: ĐANG TẮT theo yêu cầu (Sanity âm vẫn dùng Skill được; Cooldown vẫn áp dụng).
# Đổi thành True để bật lại luật khoá cũ.
PANIC_LOCKS_SKILLS = False


# =====================================================================
# 👑 BOSS ID + SCALE POWER THEO TẦNG (Dungeon thường) — chỉnh số ở đây.
# =====================================================================
# Mọi id thuộc nhóm Boss Id (trừ Roland = "the black silence" và "angelica") CHỈ xuất hiện làm Boss ở Tầng chia hết cho 5,
# KHÔNG còn làm quái thường. Rien là Boss Id đặc biệt: trọng số thấp hơn (hiếm hơn) nhưng thưởng nhiều hơn.
RIEN_BOSS_KEY = "the index nursefather - rien"
BOSS_ID_WEIGHTS: dict = {
    "shi faust": 1.0,
    "ryoshu blade": 1.0,
    "mortenax blade": 1.0,
    "the thumb nursefather - rodion": 1.0,
    "the index proxy - don quixote": 1.0,
    qoh_don_kit.QOH_KEY: 1.0,
    sword_rodion_kit.SWORD_KEY: 1.0,
    RIEN_BOSS_KEY: 0.35,        # hiếm: ~5% mỗi Tầng Boss (0.35 / 7.35)
}
BOSS_ID_EXCLUDED_KEYS = ("the black silence", "angelica", "garion", "arbiter - garion", "vergilius", "color fixer - kali")   # Roland + Angelica + Garion + Vergilius + Kali: không bao giờ xuất hiện trong Dungeon
BOSS_ID_MAX_BASE_HP = 1000  # HP gốc (chưa nhân) từ mức này trở lên = Boss Id chưa remake -> không vào Dungeon
RIEN_BOSS_LUNACY = 2000     # thưởng thêm khi hạ Rien (mỗi người còn sống)
RIEN_BOSS_TICKETS = 10      # số Vé Quay khi hạ Rien (thay cho roll_boss_ticket_reward(); vẫn tính vào trần 3 lần/tuần)

# Scale Power của quái/Boss theo mốc 5 Tầng (tier = Tầng // 5):
#   Power Delta cộng vào Base Power + Coin Power của mọi skill/E.G.O quái; Damage Mult nhân vào sát thương quái gây ra.
ENEMY_SCALE_PW_START = -3      # Tầng 1-4: Base/Coin Power quái thấp hơn thẻ gốc 3 -> yếu hơn người chơi rất nhiều
ENEMY_SCALE_PW_MAX = 8         # trần Power Delta
ENEMY_SCALE_DMG_START = 0.55   # Tầng 1-4: quái chỉ gây 55% sát thương
ENEMY_SCALE_DMG_PER_TIER = 0.09
ENEMY_SCALE_DMG_MAX = 2.0
BOSS_ID_PW_BONUS = 1           # Boss Id mạnh hơn quái cùng Tầng 1 Power
# Tỉ lệ quái/Boss tung E.G.O mỗi hành động (khi E.G.O hết hồi): tăng theo tier.
ENEMY_EGO_CHANCE_START = 0.15
ENEMY_EGO_CHANCE_PER_TIER = 0.03
ENEMY_EGO_CHANCE_MAX = 0.45
ENEMY_EGO_BOSS_BONUS = 0.10
ENEMY_EGO_TYPES = ("sử dụng", "Effloresce", "Awakening")   # loại E.G.O có sát thương (Manifest/Distort cần cơ chế riêng -> quái chưa dùng)


MULTI_SAVED = ("multi_owner", "multi_owner_name", "multi_growth", "multi_forum_id", "multi_post_floor",
               "multi_control_id", "multi_highlight_id", "multi_result_message")


class DungeonRun:
    def __init__(self, players_info: list[dict], custom_enemies: dict | None = None,
                 offense_levels: dict | None = None, multi_owner: int | None = None,
                 is_event_encounter: bool = False, event_tag: str | None = None):
        """`custom_enemies` (tuỳ chọn) — dict đúng cấu trúc `self.enemies` (xem
        _spawn_enemies() bên dưới), dùng khi 1 phiên Dungeon KHÔNG sinh quái random
        Tầng 1 như bình thường mà "vào trận" với 1 danh sách quái CÓ SẴN — hiện CHỈ dùng
        cho Đợt Tràn Ô Nhiễm (`/apoc_engage`, xem cogs/apocalypse.py::apoc_engage() +
        core/apoc_mobs.py::build_dungeon_enemies()), để quái thoát ra thật đứng ngoài
        kênh vẫn dùng được NGUYÊN engine Dungeon (Skill/EGO/phản đòn/hình phạt Hardcore),
        thay vì 1 hệ đánh nhau tự chế riêng. Khi có `custom_enemies`,
        self.is_apoc_encounter=True — resolve_turn() sẽ KHÔNG tự sinh "Tầng kế tiếp" khi
        dọn sạch xong (xem nhánh `if cleared:` bên dưới), vì Đợt Tràn không có khái niệm
        Tầng vô tận như Dungeon thật."""
        # 👥 Chế độ NHIỀU ID (core/multi_id.py): mỗi ID là 1 entry players, theo thứ tự chọn.
        self.multi_owner = multi_owner
        self.multi_growth = 0
        self.multi_active = None
        self.players = {}
        for p in players_info:
            self.players[p["id"]] = self._build_player_entry(p)

        # ⭐ Level RIÊNG THEO USER (core/user_level.py) — mirror ĐÚNG pattern
        # self.offense_levels của core/battle.py: DungeonRun không giữ tham chiếu
        # `bot` nên Cog (cogs/combat.py) phải tự tra Level TRƯỚC rồi truyền vào đây.
        # {uid: level} — thiếu uid nào thì offense_level_power_bonus() tự fallback
        # Level 1 (xem 3 điểm gọi resolve_clash() bên dưới), an toàn 100% nếu không
        # truyền gì (hành vi y hệt trước khi có tham số này).
        self.offense_levels = offense_levels or {}

        self.floor = 1
        self.turn = 1
        # =================================================================
        # 🎰 Ô HÀNH ĐỘNG (Action Slots) — CHECKPOINT 8 (Dungeon).
        #
        # KHÁC Squad Mode (core/battle.py, 2 nhóm: Fixer team + corrupted solo) —
        # Dungeon chỉ có ĐÚNG 1 "nhóm Ô": toàn bộ self.players (Fixer đội thật). Quái
        # (self.enemies) KHÔNG dùng Ô — AI quái vẫn hành động ĐÚNG 1 lần/turn thật như
        # cũ (generate_ai_actions(), roll lại mỗi khi turn tăng), KHÔNG scale theo số Ô
        # người chơi (đúng yêu cầu: chỉ team NGƯỜI CHƠI mới tăng Ô, quái không đổi).
        #
        # Team N người: Turn 1 mỗi Fixer 1 Ô (tổng N); từ Turn 2, +1 Ô/turn RANDOM THẬT
        # cho 1 Fixer CÒN SỐNG bất kỳ (core/action_slots.py) — cộng dồn tới trần 12
        # CHUNG cho cả team. Solo (1 Fixer) tự động rơi về ĐÚNG công thức Solo vì nhóm
        # chỉ có 1 ứng viên, y hệt cách 1v1 PvP dùng chung API (core/battle.py).
        #
        # self.slot_state          : state action_slots.py CHUNG cho toàn team.
        # self.slots_used[uid]     : số Ô ĐÃ DÙNG trong turn HIỆN TẠI của ĐÚNG uid đó.
        # self.slot_rounds_resolved: số "vòng Ô" đã resolve trong turn hiện tại — dùng
        #   để combat.py biết truyền is_first_slot_round vào resolve_turn().
        # =================================================================
        self.slots_enabled = True
        self.slot_state: dict = action_slots.advance_slots(None, self.turn, list(self.players.keys()))
        if multi_owner:
            self.slot_state = multi_id.slot_state(list(self.players), list(self.players), 0)
        self.slots_used: dict = {uid: 0 for uid in self.players}
        self.slot_rounds_resolved: int = 0
        # 🎰 uid VỪA được ngẫu nhiên thưởng thêm 1 Ô ở lần advance_slots_for_new_turn()
        # gần nhất — rỗng ở Turn 1 (mọi Fixer nhận đều, không có "người thắng"). Danh
        # sách chỉ có TỐI ĐA 1 phần tử ở Dungeon (chỉ 1 nhóm Ô chung cho cả team, khác
        # Squad Mode của core/battle.py có thể có nhiều nhóm) — vẫn dùng list cho đồng
        # bộ API với Battle.last_slot_bonus_uids, combat.py xử lý chung 1 hàm cho cả 2.
        self.last_slot_bonus_uids: list = []
        self.enemies = {}
        self.exit_votes = set()
        # 👁️👹 COIN TRIGGER EVENTS (Shin/Mang) — bể chờ TẠM cho lượt hiện tại, y hệt
        # core/battle.py::Battle.coin_trigger_events (xem docstring ở đó) — gom lại ngay
        # tại chỗ roll_attack()/roll_skill()/generate_ai_actions() (người chơi LẪN quái
        # đều dùng chung 1 bể), resolve_turn() đọc hết ra + dọn sạch mỗi lượt.
        self.coin_trigger_events: list[dict] = []
        # Quái bị Admin `/kill` (hoặc `/kill kill_all`) ép hạ TRỰC TIẾP (hp=0) NGOÀI
        # dòng resolve_turn() bình thường — cogs/combat.py::kill() tự thêm eid vào đây
        # NGAY TRƯỚC khi gán hp=0. LÝ DO cần riêng: resolve_turn() bên dưới xác định
        # "vừa chết đúng lượt này" (newly_dead_enemies) bằng cách so hp_before (chụp ở
        # ĐẦU resolve_turn()) với hp hiện tại — nhưng Admin `/kill` luôn chạy TRƯỚC khi
        # resolve_turn() được gọi (qua _check_and_auto_result() -> ctx.invoke(result)),
        # nên lúc resolve_turn() chụp hp_before thì quái ĐÃ ở 0 HP sẵn rồi -> hp_before
        # không còn > 0 -> quái không bao giờ lọt vào newly_dead_enemies, khiến Fixer
        # Selection (fixer_record_kill) và Fixer Office Quest KHÔNG được cộng tiến độ dù
        # quái đã thực sự bị hạ. Set này là "cầu nối" để resolve_turn() vẫn nhận diện
        # đúng những quái đó là "vừa chết", TỰ ĐỘNG reset rỗng sau mỗi lần resolve_turn()
        # tiêu thụ xong (xem cuối resolve_turn()).
        self.admin_forced_kills = set()
        # Kéo Tỉnh (BETA) — số lần Angelica ĐÃ dùng hành động kéo tỉnh lên "the black
        # silence" cùng team đang Ăn Mòn, trong LẦN Ăn Mòn hiện tại (reset về 0 mỗi khi
        # Black Silence rời trạng thái Ăn Mòn/hồi sinh, xem attempt_angelica_kill_pull()).
        self.angelica_kill_pull_stage = 0
        self.is_event_encounter = bool(is_event_encounter)
        self.event_tag = event_tag
        self.is_apoc_encounter = (custom_enemies is not None) and not self.is_event_encounter
        if custom_enemies is not None:
            self.enemies = custom_enemies
        else:
            self._spawn_enemies()
        # 🎁 Gift Engine — Combat Start (Tầng 1 / trận Apoc đầu tiên). Không có `logs`
        # nào để trả ra ở __init__ (không ai đọc log lúc khởi tạo), nên bỏ qua kết quả
        # trả về — hiệu ứng đầu Tầng 1 (VD Bình Máu Cổ, Golden Bough) chỉ thật sự có ý
        # nghĩa khi run.team_gifts đã có Gift từ trước lúc tạo DungeonRun (hiếm, nhưng
        # an toàn để gọi luôn cho nhất quán với nhánh "if cleared:" bên dưới).
        dungeon_gift_engine.on_combat_start(self)
        self.generate_ai_actions()

        # ⏱️ Đợt Tràn Ô Nhiễm — "Đồng Hồ Im Lặng" của CẢ ĐỘI (khác last_active/is_afk ở
        # trên vốn theo dõi RIÊNG từng người) — xem core/apoc_idle.py. Đo thời gian
        # KHÔNG AI trong đội gõ bất kỳ lệnh chiến đấu nào (attack/skill/block/evade/
        # clash/focus/ego/awaken/result, xem cogs/combat.py -> mọi nơi có dòng
        # `last_active = time.time()`) — im lặng đủ 60s -> ping 1 người ngẫu nhiên còn
        # chưa ra lệnh, đủ thêm 60s nữa (120s tổng) -> AI tự động ra đòn hộ để quái/boss
        # không đứng chờ vô thời hạn. CHỈ thực sự được core/apoc_idle.py đọc/dùng khi
        # self.is_apoc_encounter=True (Dungeon thường /dungeon không bật tính năng này),
        # nhưng khởi tạo sẵn ở đây cho MỌI DungeonRun để khỏi cần if riêng.
        self.apoc_idle_window_start = time.time()
        self.apoc_last_seen_activity = time.time()
        self.apoc_idle_ping_sent = False
        # 🔇 True ngay sau lần AI ép-đánh ĐẦU TIÊN của 1 đợt AFK (xem core/apoc_idle.py) —
        # trong lúc True, các lượt idle kế tiếp CHỈ lặng lẽ để AI tiếp tục đánh hộ, KHÔNG
        # ping lại thêm lần nào nữa (chỉ ping đúng 1 lần/đợt AFK). Tự tắt về False ngay
        # khi có người chơi THẬT sự hành động trở lại.
        self.apoc_idle_ai_takeover = False

    def _build_player_entry(self, p: dict) -> dict:
        """Dựng 1 entry `self.players[uid]` đầy đủ từ `p` ({"id", "name", "equip_key"})
        — RÚT RA từ vòng lặp __init__() gốc (giữ NGUYÊN mọi field/giá trị mặc định),
        tách riêng để dùng lại được ở replace_player() (Fixer khác nhảy vào thay thế 1
        người đang AFK giữa trận, xem docstring hàm đó) mà KHÔNG lặp code."""
        if not hasattr(self, "players"):
            self.players = {}
        id_data = p.get("identity_override") or IDENTITY_DB[p["equip_key"]]
        player_entry = {
            "name": p["name"],
            "equip_key": p["equip_key"],
            "identity": id_data,
            "hp": get_max_hp(id_data),
            "max_hp": get_max_hp(id_data),
            "sanity": 0,
            "phase": 1,
            "sub_phase": 1,
            "dice": 1,
            "status": {"burn": 0, "bleed": 0, "tremor": 0},
            "action": None,
            "skill_cooldowns": {},
            "focus_cooldown": 0,
            "clash_cooldown": 0,
            "ego_awakened": False,
            "ego_turns_remaining": 0,
            "ego_cooldown": 0,
            "block_debuff_stacks": 0,
            "corroded": False,
            "hardblood": 0,
            "last_active": time.time(),
            "is_afk": False,
            "is_story_ally": bool(p.get("is_story_ally", False)),
            "npc_readonly": bool(p.get("npc_readonly", False)),
            "taunt_priority": bool(p.get("taunt_priority", False)),
            # Dạng Tầm Xa/Cận Chiến — HIỆN chỉ Shi Faust dùng, toggle qua !id//id.
            "ranged_form": False,
            # Đang Đeo Mặt Nạ — HIỆN chỉ Angelica dùng (BETA, xem
            # _roll_ego_angelica()). Cờ RIÊNG, KHÔNG dùng chung "ego_awakened".
            "masked": False,
            # Đã từng Đeo Mặt Nạ lần nào trong trận này chưa — CHỈ lần Đeo Mặt Nạ ĐẦU
            # TIÊN trong cả trận mới được hồi Full HP lên trần mới (999). Những lần
            # Đeo Mặt Nạ SAU (đã từng Gỡ ra rồi Đeo lại) KHÔNG hồi máu nữa — chỉ nới
            # trần Max HP, giữ nguyên HP hiện tại — tránh bật/tắt Mặt Nạ liên tục farm
            # hồi máu vô hạn (xem _roll_ego_angelica()).
            "angelica_mask_first_used": False,
            # Grief-Stricken (BETA) — HIỆN chỉ Angelica: True sau khi "the black
            # silence" cùng team gục ngã NGOÀI lúc chu kỳ Soulmates đang active.
            "grief_stricken": False,
            # "Phòng Thủ Tuyệt Đối" (Tank Lockdown) — HIỆN chỉ Angelica, xem
            # data/egos.py -> "tank_lockdown_hp_percent"/"tank_lockdown_weapons" và
            # _apply_angelica_tank_lockdown() bên dưới. Một khi True, KHÔNG BAO GIỜ
            # tắt lại (khoá tới hết trận).
            "angelica_tank_lockdown": False,
            # Đã phát Hồi Ức The Black Silence khi Angelica tử vong (hp<=0)
            # hay chưa — xem resolve_turn() (dùng "newly_dead_players" bên
            # dưới) và data/black_silence_flashback.py. Cờ MỘT LẦN/trận,
            # độc lập hoàn toàn với "angelica_tank_lockdown" ở trên.
            "angelica_death_flashback_played": False,
            # Trạng thái "Hồi Ức" của The Black Silence — None (chưa kích hoạt) ->
            # "flashback_distorted" (399 HP, bước 0) -> "pulsation" -> "aspiration"
            # -> "fervent_beats" -> "learn" (PHASE_ORDER) -> None + hp thật về 0 khi
            # Learn bị hạ (gục hẳn). CHỈ có ý nghĩa với equip_key == "the black
            # silence" — mọi identity khác luôn giữ None cả trận.
            # Xem data/black_silence_bygone_phases.py.
            "bygone_phase": None,
            # Đòn Attack/Skill/Clash/Focus GẦN NHẤT của 1 quái/boss đã nhắm trúng
            # (hoặc thử nhắm) người chơi này trong lượt vừa rồi — dùng cho Skill
            # "Learn" (Phase cuối cùng) copy dice để đọ Clash. Dạng
            # {"name": str, "dmg_min": int, "dmg_max": int, "dice": int}. Ghi chú:
            # engine hiện chỉ lưu lại DMG THẬT đã roll (không phải dmg_min/dmg_max
            # gốc của quái), nên bản copy này là XẤP XỈ (dmg_min=dmg_max=dmg vừa
            # roll), không phải bản sao dải Dice y hệt 100%.
            "last_enemy_action": None,
        }
        spawn_araya(player_entry, key_field="equip_key")
        return player_entry

    def replace_player(self, old_uid: int, new_player: dict) -> dict | None:
        """☣️ CHỈ dùng cho Đợt Tràn Ô Nhiễm (`/apoc_takeover`, xem cogs/apocalypse.py) —
        1 Fixer khác (`new_player`, dạng {"id", "name", "equip_key"}) nhảy vào THAY THẾ
        HOÀN TOÀN 1 người chơi `old_uid` đang AFK trong CHÍNH trận này. Người mới vào
        được dựng entry HOÀN TOÀN MỚI (Full HP/Sanity/Cooldown về 0, y hệt vừa
        `/apoc_engage` lần đầu — KHÔNG kế thừa HP/trạng thái dở dang của `old_uid`),
        quái/Boss và tiến độ trận (floor/turn/enemies HP...) giữ NGUYÊN không đổi gì —
        đúng tinh thần "thế chỗ đánh tiếp", không phải "hồi sinh hộ".

        Trả về entry CŨ của `old_uid` (để Cog lấy `["name"]` hiển thị thông báo) nếu
        thay thế thành công, hoặc None nếu `old_uid` không tồn tại trong self.players
        (Cog PHẢI tự kiểm tra `old_uid in run.players` trước khi gọi nếu muốn phân biệt
        rõ lý do thất bại, hàm này chỉ đơn giản trả None để không crash).

        Không tự đụng gì tới self.exit_votes của người MỚI (chưa từng bỏ phiếu) nhưng
        XOÁ phiếu `/quit` cũ (nếu có) của `old_uid` — họ không còn trong trận nữa nên
        phiếu cũ không còn ý nghĩa, giữ lại sẽ tính sai số phiếu cần để thoát.

        🐛 FIX (27/08/2026): trước bản vá này, hàm KHÔNG đụng gì tới self.slot_state/
        self.slots_used — new_uid CHƯA từng xuất hiện trong self.slot_state nên
        action_slots.slots_for_member() mặc định trả về 0 Ô cho họ NGAY TỪ ĐẦU. Hệ
        quả: slots_remaining(new_uid) luôn <= 0 dù chưa hề hành động lượt nào ->
        combat.py gate chặn MỌI lệnh tấn công với thông báo sai "Bạn đã chọn hành
        động rồi!" (_slot_gate_message()), TRONG KHI all_players_ready() lại coi
        "hết Ô" tương đương "đã nộp action" -> any_submitted vẫn False (họ chưa
        thật sự nộp gì) -> /result báo NGƯỢC LẠI "Bạn chưa chọn hành động!" — 2
        thông báo mâu thuẫn nhau y hệt bug đã gặp thực tế. Sửa: CHUYỂN GIAO nguyên
        số Ô hiện có của old_uid sang new_uid (giữ đúng "ngân sách Ô chung của cả
        team", KHÔNG reset), fallback 1 Ô nếu old_uid vì lý do gì đó cũng chưa có
        trong slot_state (an toàn dự phòng, không nên xảy ra vì __init__ luôn khởi
        Ô cho MỌI uid trong self.players ngay từ đầu)."""
        old_entry = self.players.pop(old_uid, None)
        if old_entry is None:
            return None
        self.exit_votes.discard(old_uid)
        new_uid = new_player["id"]
        self.players[new_uid] = self._build_player_entry(new_player)

        # 🎰 FIX — mirror ĐÚNG cách advance_slots_for_new_turn()/reinit_slots_for_new_floor()
        # thao tác trực tiếp self.slot_state/self.slots_used, no-op an toàn nếu
        # self.slots_enabled=False (cơ chế Ô đang tắt, không có gì để chuyển giao).
        if self.slots_enabled:
            old_slots = self.slot_state.pop(old_uid, None)
            self.slot_state[new_uid] = old_slots if old_slots is not None else 1
            self.slots_used.pop(old_uid, None)
            self.slots_used[new_uid] = 0

        return old_entry

    # ---------------------------------------------------------------
    # 💾 PERSISTENCE — lưu/nạp 1 phiên DungeonRun đang dở dang xuống save_state.json
    # (core/storage.py), để trận Dungeon/Đợt Tràn KHÔNG bị mất trắng mỗi khi bot
    # restart. Duy nhất 1 giá trị KHÔNG lưu thẳng được bằng json.dump() trong toàn bộ
    # self.players/self.enemies là "identity" (1 object Identity thật từ IDENTITY_DB,
    # không phải dict/số/chuỗi thuần) — mọi field còn lại trong 2 dict này (hp, sanity,
    # status, action, cooldown, cờ Ăn Mòn/Hardblood/Bloodied Hand/Manifest, bygone_phase
    # của The Black Silence...) đều là kiểu JSON-safe thuần nên copy thẳng được, KHÔNG
    # cần liệt kê tay từng field — kể cả field nào sau này thêm mới cũng tự động được
    # lưu/nạp đúng mà không cần sửa 2 hàm này. "identity" bị bỏ khi lưu, rồi TÁI TẠO lại
    # từ đúng "equip_key" đã lưu kèm (LUÔN có mặt ở cả players lẫn enemies, xem __init__
    # ở trên / _spawn_enemies() / core/apoc_mobs.py::build_dungeon_enemies()) ngay khi
    # nạp lại — không lưu trùng lặp dữ liệu Identity (vốn cố định trong
    # data/identities.py, không đổi giữa các lần chạy bot).
    # ---------------------------------------------------------------
    def to_dict(self) -> dict:
        """Bản JSON-safe của _to_dict_raw(): set/tuple/kiểu lạ trong dict người chơi/quái (VD _used_slots) không làm hỏng cả file save."""
        def _safe(o):
            if isinstance(o, dict):
                return {(k if isinstance(k, (str, int, float, bool)) or k is None else str(k)): _safe(v) for k, v in o.items()}
            if isinstance(o, (set, frozenset)):
                try:
                    return sorted(_safe(x) for x in o)
                except TypeError:
                    return [_safe(x) for x in o]
            if isinstance(o, (list, tuple)):
                return [_safe(x) for x in o]
            if o is None or isinstance(o, (str, int, float, bool)):
                return o
            return None
        return _safe(self._to_dict_raw())

    def _to_dict_raw(self) -> dict:
        return {
            "players": {
                str(uid): {k: v for k, v in p.items() if k != "identity"}
                for uid, p in self.players.items()
            },
            "enemies": {
                str(eid): {k: v for k, v in e.items() if k != "identity"}
                for eid, e in self.enemies.items()
            },
            "floor": self.floor,
            "turn": self.turn,
            "exit_votes": list(self.exit_votes),
            "admin_forced_kills": list(self.admin_forced_kills),
            "angelica_kill_pull_stage": self.angelica_kill_pull_stage,
            "is_apoc_encounter": self.is_apoc_encounter,
            "is_event_encounter": getattr(self, "is_event_encounter", False),
            "event_tag": getattr(self, "event_tag", None),
            # apoc_is_boss_wave KHÔNG được set trong __init__ — chỉ gán TỪ NGOÀI ngay sau
            # khi khởi tạo, riêng cho phiên Đợt Tràn (xem cogs/apocalypse.py::
            # apoc_engage(), core/apoc_idle.py::_auto_engage_random_victim()) -> getattr()
            # để không lỗi với phiên Dungeon thường (không có attribute này).
            "apoc_is_boss_wave": getattr(self, "apoc_is_boss_wave", False),
            "apoc_idle_window_start": self.apoc_idle_window_start,
            "apoc_last_seen_activity": self.apoc_last_seen_activity,
            "apoc_idle_ping_sent": self.apoc_idle_ping_sent,
            # apoc_idle_ping_sent_at CHỈ được core/apoc_idle.py::mark_encounter_pinged()
            # set khi ĐÃ từng ping ít nhất 1 lần -> getattr() mặc định None cho phiên
            # chưa từng ping tới lúc lưu.
            "apoc_idle_ping_sent_at": getattr(self, "apoc_idle_ping_sent_at", None),
            "apoc_idle_ai_takeover": self.apoc_idle_ai_takeover,
            # 🐛 FIX (không liên quan Gift Engine): coin_trigger_events CHƯA từng được lưu
            # ở đây trước bản này — self.coin_trigger_events LUÔN được dọn rỗng cuối mỗi
            # resolve_turn() (xem dòng ~2839) nên hầu như luôn là [] lúc save_state chạy,
            # nhưng vẫn lưu tường minh cho đúng, tránh phụ thuộc ngầm vào thời điểm save.
            "coin_trigger_events": self.coin_trigger_events,
            # 🎁 team_gifts (E.G.O Gift đã ban cho cả đội, xem core/dungeon_gift_engine.py)
            # — PHẢI lưu, nếu không Gift đã kiếm được sẽ MẤT SẠCH mỗi khi bot restart giữa
            # trận Dungeon (from_dict() dựng lại run KHÔNG qua __init__ nên không tự có
            # field này). gift_state (snapshot tạm — alive_enemy_ids, staggered_last_seen,
            # cờ "đã dùng 1 lần"...) CỐ Ý KHÔNG lưu: mọi field trong đó đều tự tính lại
            # đúng ngay ở on_combat_start()/on_turn_start() kế tiếp, lưu thêm chỉ tổ cồng
            # kềnh mà không cần thiết.
            "team_gifts": getattr(self, "team_gifts", []),
            "gift_pack": getattr(self, "gift_pack", None),
            "gift_levels": getattr(self, "gift_levels", {}),
            "cost": getattr(self, "cost", 0),
            "bottles": getattr(self, "bottles", {}),
            "shop": getattr(self, "shop", None),
            **{k: getattr(self, k, None) for k in MULTI_SAVED},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DungeonRun":
        """Tái tạo lại 1 DungeonRun ĐANG DỞ DANG từ dữ liệu đã lưu (core/storage.py::
        load_state()) — KHÔNG đi qua __init__() bình thường (vốn luôn tự sinh đội/quái
        MỚI từ đầu), mà tự dựng object rỗng qua __new__() rồi gán thẳng lại đúng toàn bộ
        trạng thái đã lưu, kể cả "identity" (tái tạo từ "equip_key" qua IDENTITY_DB, xem
        ghi chú ở to_dict()). Có thể raise KeyError nếu "equip_key" đã lưu không còn tồn
        tại trong IDENTITY_DB hiện tại (VD id bị xoá khỏi game giữa 2 lần chạy bot) —
        core/storage.py::load_state() tự bắt lỗi này riêng cho TỪNG kênh, không để 1
        phiên hỏng làm mất luôn toàn bộ dữ liệu khác."""
        run = cls.__new__(cls)

        run.players = {}
        for uid_str, p in data.get("players", {}).items():
            p = dict(p)  # copy — không sửa trực tiếp dict trong `data` truyền vào
            p["identity"] = IDENTITY_DB[p["equip_key"]]
            run.players[int(uid_str)] = p

        run.enemies = {}
        for eid_str, e in data.get("enemies", {}).items():
            e = dict(e)
            e["identity"] = IDENTITY_DB[e["equip_key"]]
            run.enemies[int(eid_str)] = e

        run.floor = data.get("floor", 1)
        run.turn = data.get("turn", 1)
        run.exit_votes = set(data.get("exit_votes", []))
        run.admin_forced_kills = set(data.get("admin_forced_kills", []))
        run.angelica_kill_pull_stage = data.get("angelica_kill_pull_stage", 0)
        run.is_apoc_encounter = data.get("is_apoc_encounter", False)
        run.is_event_encounter = data.get("is_event_encounter", False)
        run.event_tag = data.get("event_tag")
        run.apoc_is_boss_wave = data.get("apoc_is_boss_wave", False)
        run.apoc_idle_window_start = data.get("apoc_idle_window_start", time.time())
        run.apoc_last_seen_activity = data.get("apoc_last_seen_activity", time.time())
        run.apoc_idle_ping_sent = data.get("apoc_idle_ping_sent", False)
        run.apoc_idle_ping_sent_at = data.get("apoc_idle_ping_sent_at")
        run.apoc_idle_ai_takeover = data.get("apoc_idle_ai_takeover", False)
        # 🐛 FIX: coin_trigger_events phải được khôi phục (mặc định [] nếu save cũ chưa
        # có field này, VD data lưu TRƯỚC bản fix to_dict() ở trên) — thiếu dòng này khiến
        # MỌI phiên Dungeon được restore qua from_dict() (bot restart giữa trận) crash
        # ngay ở resolve_turn() đầu tiên với AttributeError, vì __new__() không tự chạy
        # __init__() nên không có field nào tự khởi tạo cả.
        run.coin_trigger_events = data.get("coin_trigger_events", [])
        # 🎁 team_gifts — khôi phục Gift đã ban cho cả đội (xem core/dungeon_gift_engine.py
        # + ghi chú tương ứng ở to_dict()). Mặc định [] cho save cũ chưa có field này.
        run.team_gifts = data.get("team_gifts", [])
        run.gift_pack = data.get("gift_pack")
        run.gift_levels = data.get("gift_levels", {})
        run.cost = data.get("cost", 0)
        run.bottles = data.get("bottles", {})
        run.shop = data.get("shop")
        run.offense_levels = {}

        # 🎰 FIX (28/08/2026): giống hệt bug coin_trigger_events/team_gifts ở trên —
        # action_slots.py (slots_enabled/slot_state/slots_used/slot_rounds_resolved/
        # last_slot_bonus_uids) được __init__() khởi tạo nhưng KHÔNG được to_dict() lưu
        # (runtime-only, xem ghi chú "self.slot_state" ở __init__ + to_dict()), VÀ
        # from_dict() trước bản vá này KHÔNG hề gán lại 5 field đó — MỌI phiên Dungeon/
        # Đợt Tràn được khôi phục qua from_dict() (bot restart giữa trận) crash NGAY ở
        # lệnh hành động đầu tiên (/attack, /skill...) với
        # AttributeError: 'DungeonRun' object has no attribute 'slots_enabled', vì
        # __new__() không tự chạy __init__(). Khởi tạo lại y hệt Turn 1 mới (mirror
        # reinit_slots_for_new_floor()) — an toàn vì bản thân dữ liệu Ô vốn KHÔNG được
        # lưu nên không có trạng thái "đúng" nào khác để khôi phục; mỗi người chơi được
        # cấp lại đúng 1 Ô như vừa bắt đầu Turn hiện tại (turn giữ nguyên từ save, chỉ Ô
        # reset — vô hại, KHÔNG đụng gì tới HP/cooldown/status đã khôi phục ở trên).
        run.slots_enabled = True
        run.slot_state = action_slots.advance_slots(None, run.turn, list(run.players.keys()))
        run.slots_used = {uid: 0 for uid in run.players}
        run.slot_rounds_resolved = 0
        run.last_slot_bonus_uids = []
        for key in MULTI_SAVED:
            if data.get(key) is not None:
                setattr(run, key, data[key])
        run.multi_growth = data.get("multi_growth") or 0
        if multi_id.is_multi(run):
            run.slot_state = multi_id.slot_state(list(run.players), multi_id.living(run), run.multi_growth)
        return run

    BOSS_SUB2_HP = 0.35    # BOSS Rien vào Phase 2-2 sớm hơn người chơi (25%) vì nhiều HP hơn -> kịp dùng Furioso [Lacrimosa-Crescendo]
    RIEN_PHASE_HP = 0.55   # wiki: Rien ngừng nhận sát thương ở 55% HP rồi sang Phase 2 cuối lượt

    def _hp_floor(self, entity) -> int:
        """Sàn HP: Rien Phase 1 không xuống dưới 55% Max HP (cho tới khi đổi phase cuối lượt). Entity khác -> 0."""
        if (entity.get("equip_key") or entity.get("identity_key")) == rien_kit.RIEN_KEY \
                and not entity.get("is_boss_part") and entity.get("max_hp"):
            if entity.get("phase", 1) == 1:
                return int(entity["max_hp"] * self.RIEN_PHASE_HP)
            if not entity.get("finale_done") and not self._is_player_rien(entity):   # chỉ BOSS Rien (Ryōshū ảo); Rien người chơi chết bình thường
                return max(1, int(entity["max_hp"] * 0.01))   # wiki: 1% HP -> lượt kết thúc, cảnh Forest for the Flames
        return npc_profile.apply_immortal_floor(entity, kali_state.hp_floor(entity))

    def _check_phase_transition(self, entity, logs):
        """Hàm helper kiểm tra chuyển Phase 2 của Rien khi máu về 0 (hồi phục Full HP) và từ Phase 2-1 sang Phase 2-2 khi máu <= 25%."""
        key = entity.get("identity_key") or entity.get("equip_key")
        if key == "the index nursefather - rien":
            _floor = int(entity["max_hp"] * self.RIEN_PHASE_HP)
            if entity.get("phase", 1) == 1 and entity["hp"] <= _floor:
                entity["hp"] = _floor   # DOT/nguồn khác lỡ trừ sâu hơn thì đưa về đúng 55%; HP giữ nguyên sang Phase 2
                entity["sanity"] = 0
                _st = entity.setdefault("status", {})
                for _k in ("burn", "bleed", "tremor", "rupture", "sink", "sink_count", "sinking", "fragile", "power_up", "power_down",
                           "damage_up", "damage_down", "bind", "paralyze", "freeze_turns"):
                    if _k in _st:
                        _st[_k] = 0   # wiki: đổi phase xóa mọi hiệu ứng trừ hiệu ứng riêng của Rien (Shield/Stagger/Shin giữ)
                entity["phase"] = 2
                entity["sub_phase"] = 1
                rien_state.enter_phase2(entity)   # Fortuna = 10, đếm lượt Indulgence lại từ 0
                entity.setdefault("status", {})["rien_shin"] = True   # wiki: đổi phase -> nếu chưa có Shin (心) - Rien thì nhận ngay
                self.coin_trigger_events.append({"kind": "shin", "name": entity["name"], "image_url": rien_kit.RIEN_SHIN_URL or None,
                    "title": "👁️ Shin (心) - Rien",
                    "description": f"**{entity['name']}** nhận **Shin (心) - Rien** khi bước vào Phase 2."})
                logs.append(f"🔥 **{entity['name']}** ngừng nhận sát thương ở 55% HP... vết thương rực sáng (Sizzling Wound)! Hắn tháo mặt nạ và tiến vào Phase 2 với {entity['hp']}/{entity['max_hp']} HP!")
                return entity["identity"].phase2_image_urls.get("transition")
            elif entity.get("phase", 1) == 2 and not entity.get("finale_done") and not self._is_player_rien(entity) and entity["hp"] <= max(1, int(entity["max_hp"] * 0.01)):
                # 🌲 Cảnh cuối (wiki): 1% HP -> lượt kết thúc, Ryōshū Clash Furioso [Lacrimosa-Crescendo] bằng Forest for the Flames -> cutscene -> thắng.
                # BẢN RÚT GỌN: không có Clash tương tác, chỉ cảnh kịch bản rồi Rien gục (HP về 0 -> bot báo thắng như thường).
                entity["finale_done"] = True
                entity["sub_phase"] = 2
                entity["hp"] = 0
                logs.append(f"🌲 **{entity['name']}** còn 1% HP — lượt kết thúc. Hắn tung **Furioso [Lacrimosa-Crescendo]**, Ryōshū đáp lại bằng **Forest for the Flames**...")
                logs.append("🎬 Hai đòn va vào nhau — rồi mọi thứ lặng đi. *\"You cannot cut this off, sweetheart...\"* Rien gục xuống.")
                self.coin_trigger_events.append({"kind": "shin", "name": entity["name"], "image_url": rien_kit.RIEN_FINALE_URL or None,
                    "title": "🌲 Forest for the Flames",
                    "description": f"**{entity['name']}** còn 1% HP. Furioso [Lacrimosa-Crescendo] đối đầu Forest for the Flames của Ryōshū — rồi cảnh cuối khép lại."})
                return entity["identity"].phase2_image_urls.get("transition")
            elif entity.get("phase", 1) == 2 and entity.get("sub_phase", 1) == 1 and entity["hp"] <= entity["max_hp"] * (0.25 if self._is_player_rien(entity) else self.BOSS_SUB2_HP):
                entity["sub_phase"] = 2   # wiki: dưới 25% HP -> Furioso [Crescendo] thành [Lacrimosa-Crescendo]; HP giữ nguyên, không hồi
                logs.append(f"🔥 **{entity['name']}** xuống dưới 25% HP ({entity['hp']}/{entity['max_hp']}) — hắn dùng đến đòn mạnh nhất, tiến vào Phase 2-2!")
                # SỬA (2026-07-17): đồng bộ với core/battle.py — trước đây trả nhầm "idle_sub2"
                # (ảnh persistent của embed trạng thái "Phase 2-2") cho ảnh embed "Kết Quả" của
                # khoảnh khắc vừa chuyển pha. Đổi về "transition" (dùng chung GIF biến hình với
                # bước Phase 1 -> Phase 2, do không có asset "transition" riêng cho bước này).
                return entity["identity"].phase2_image_urls.get("transition")
            return None

        # --- THE BLACK SILENCE: HỒI ỨC -> 4 PHASE "IMAGE OF THE BYGONE(S)" ---
        # entity["bygone_phase"] đã được set "flashback_distorted" ở resolve_turn ngay
        # sau khi Angelica cùng team tử vong (xem đoạn "ANGELICA: HỒI ỨC..." bên dưới).
        # Hàm này CHỈ xử lý các bước chuyển TIẾP THEO (0->1->2->3->4->gục hẳn); bước 0
        # (kích hoạt flashback_distorted) được set ở nơi khác vì cần biết Angelica vừa
        # chết, không đơn thuần chỉ dựa vào HP <= 0 của chính entity này.
        if key == BLACK_SILENCE_KEY and entity.get("hp", 1) <= 0:
            bygone_phase = entity.get("bygone_phase")
            if bygone_phase == "flashback_distorted":
                new_phase = next_phase(None)  # -> "pulsation"
                entity["bygone_phase"] = new_phase
                entity["hp"] = PHASES[new_phase]["max_hp"]
                entity["max_hp"] = PHASES[new_phase]["max_hp"]
                logs.append(
                    f"🌌 **{entity['name']}** hạ gục dạng Hồi Ức Ăn Mòn... nhưng bản chất "
                    f"thật sự vừa lộ diện: **{PHASES[new_phase]['display_name']}** "
                    f"({entity['max_hp']} HP)!\n{PHASES[new_phase]['note']}"
                )
                return PHASES[new_phase]["image_url"]
            if bygone_phase in PHASE_ORDER:
                upcoming = next_phase(bygone_phase)
                if upcoming is not None:
                    entity["bygone_phase"] = upcoming
                    entity["hp"] = PHASES[upcoming]["max_hp"]
                    entity["max_hp"] = PHASES[upcoming]["max_hp"]
                    logs.append(
                        f"🌌 **{entity['name']}** bước sang Phase kế tiếp: "
                        f"**{PHASES[upcoming]['display_name']}** ({entity['max_hp']} HP)!"
                        f"\n{PHASES[upcoming]['note']}"
                    )
                    return PHASES[upcoming]["image_url"]
                # upcoming is None -> vừa hạ Phase "learn" (Phase cuối) -> gục hẳn thật sự,
                # KHÔNG hồi máu nữa, để hp<=0 tự nhiên báo trận thắng/entity chết bình thường.
                logs.append(f"☠️ **{entity['name']}** gục ngã hoàn toàn — Hồi Ức đã khép lại.")
        return None

    def _roll_random_action_for(self, uid: int) -> None:
        """Tự roll 1 hành động ngẫu nhiên (Attack/Block/Evade/Clash, + Skill nếu đang ở
        Đợt Tràn Ô Nhiễm — xem nhánh "skill" bên dưới) hộ CHÍNH XÁC 1 người chơi `uid` —
        logic RÚT RA từ apply_afk_ai() (giữ nguyên hành vi cũ), tách riêng thành hàm
        dùng lại được cho core/apoc_idle.py (ép AI ra đòn khi cả đội im lặng quá lâu ở
        Đợt Tràn Ô Nhiễm, xem apoc_idle_window_start ở __init__) mà KHÔNG cần đụng gì
        tới cờ is_afk (is_afk vẫn giữ đúng ý nghĩa "im lặng >5 phút" của riêng nó, không
        lẫn với cơ chế Đồng Hồ Im Lặng của Đợt Tràn). Không làm gì nếu `uid` không tồn
        tại, đã chết, hoặc đã có action rồi (an toàn để gọi lặp).

        ☣️ AI DÙNG SKILL — CHỈ áp dụng khi self.is_apoc_encounter=True (Dungeon thường
        `/dungeon` giữ NGUYÊN hành vi cũ, không có Skill trong pool random, để không đổi
        trải nghiệm AFK Dungeon quen thuộc). Bỏ qua Skill nếu đang ở bygone_phase (The
        Black Silence — skill list lúc đó không khớp identity.skill_list gốc, quá đặc
        thù để random an toàn qua đường này). AI chỉ random trong các Skill 1..N của
        skill_list GỐC (bỏ qua slot Manifest/Combo phụ của Ego Awaken/Đeo Mặt Nạ — vẫn
        random được Skill gốc bình thường dù đang Manifest/Đeo Mặt Nạ, chỉ là không tự
        chọn slot phụ đó, để không phải tính offset phức tạp). Nếu roll trúng "skill"
        nhưng roll_skill() thất bại (đang hết Cooldown, Hoảng Loạn sâu, mục tiêu vừa
        chết...) thì tự rơi về Attack ngay bên dưới, KHÔNG bỏ trống lượt."""
        p = self.players.get(uid)
        if p is None or p["hp"] <= 0 or p["action"] is not None:
            return

        alive_enemies = [eid for eid, e in self.enemies.items() if e["hp"] > 0]
        is_smart_ally = bool(
            p.get("is_story_ally")
            or (self.is_event_encounter and (vergilius_state.is_vergilius(p) or kali_state.is_kali(p)))
        )

        # 🧠 AI thông minh cho đồng minh cốt truyện (đặc biệt Vergilius / Kali):
        # ưu tiên Skill mạnh nhất đang sẵn sàng (kể cả phase2/E.G.O), không phí lượt Block/Evade.
        if is_smart_ally and alive_enemies and not p.get("bygone_phase"):
            ident = p["identity"]
            if vergilius_state.is_vergilius(p) and vergilius_state.state(p)["ego"]:
                _src_list = getattr(ident, "phase2_skill_list", None) or ident.skill_list
            elif kali_state.in_ego(p):
                _src_list = getattr(ident, "phase2_skill_list", None) or ident.skill_list
            else:
                _src_list = ident.skill_list
            _cds = p.get("skill_cooldowns") or {}
            _ready = [
                sk for sk in (_src_list or [])
                if not getattr(sk, "is_corrosion", False)
                and int(getattr(sk, "dice", 0) or 0) >= 1
                and int(getattr(sk, "dmg_max", 0) or 0) > 0
                and int(_cds.get(sk.name, 0) or 0) <= 0
            ]
            # Ưu tiên kết liễu địch còn ít máu % (trừ boss part nếu còn thân chính)
            _main_enemies = [eid for eid in alive_enemies if not self.enemies[eid].get("is_boss_part")] or alive_enemies
            target_id = min(
                _main_enemies,
                key=lambda eid: self.enemies[eid]["hp"] / max(1, self.enemies[eid].get("max_hp", self.enemies[eid]["hp"])),
            )
            if _ready:
                if vergilius_state.is_vergilius(p):
                    _best = vergilius_state.pick_best_skill(p, _ready)
                elif kali_state.is_kali(p):
                    _best = kali_state.pick_best_skill(p, _ready)
                else:
                    _best = max(
                        _ready,
                        key=lambda sk: (
                            int(getattr(sk, "cooldown", 0) or 0),
                            int(getattr(sk, "dmg_max", 0) or 0) * max(1, int(getattr(sk, "dice", 1) or 1)),
                        ),
                    )
                if _best is not None:
                    skill_result = self.roll_skill(uid, _best.name, target_id, allow_story_ally=True)
                    if skill_result.get("ok"):
                        return
            # Hết skill sẵn sàng: vẫn chủ động Clash/Attack thay vì Block/Evade ngẫu nhiên.
            choice = "clash" if p.get("clash_cooldown", 0) == 0 else "attack"
            atk_min, atk_max = get_atk_range(p["identity"], ranged=p.get("ranged_form", False))
            dmg = sum(roll_with_shin(ensure_status(p), atk_min, atk_max) for _hit in roll_coin_hits(p.get("dice", 1)) if _hit)
            p["action"] = {"type": choice, "value": dmg, "target_id": target_id}
            if choice == "clash":
                p["clash_cooldown"] = 2
            return

        choices = ["attack", "attack", "block", "evade"]
        if p.get("clash_cooldown", 0) == 0:
            choices.extend(["clash", "clash"])

        skill_list = p["identity"].skill_list
        if self.is_apoc_encounter and not p.get("bygone_phase") and skill_list:
            choices.append("skill")

        choice = random.choice(choices)

        target_id = random.choice(alive_enemies) if alive_enemies else 1

        if choice == "skill":
            skill_result = self.roll_skill(uid, str(random.randint(1, len(skill_list))), target_id)
            if skill_result.get("ok"):
                return  # roll_skill() đã tự set p["action"] đầy đủ — không cần làm gì thêm.
            choice = "attack"  # Skill thất bại (cooldown/Hoảng Loạn/mục tiêu chết) -> rơi về Attack.

        if choice in ["attack", "clash"]:
            atk_min, atk_max = get_atk_range(p["identity"], ranged=p.get("ranged_form", False))
            dmg = sum(roll_with_shin(ensure_status(p), atk_min, atk_max) for _hit in roll_coin_hits(p.get("dice", 1)) if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
            p["action"] = {"type": choice, "value": dmg, "target_id": target_id}
            if choice == "clash":
                p["clash_cooldown"] = 2
        elif choice == "block":
            def_min, def_max = parse_range(p["identity"].df)
            blk = sum(roll_with_shin(ensure_status(p), def_min, def_max) for _hit in roll_coin_hits(p.get("dice", 1)) if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
            if p.get("block_debuff_stacks", 0) > 0:
                blk = max(0, int(blk * (1 - CONTEMPT_MANIFEST_BLOCK_REDUCTION)))
                p["block_debuff_stacks"] -= 1
            p["action"] = {"type": "block", "value": blk}
        else:
            p["action"] = {"type": "evade", "value": None}

    def apply_afk_ai(self) -> list:
        if multi_id.is_multi(self) or getattr(self, "event_tag", None) == "day_gieng" or getattr(self, "is_event_encounter", False):
            return []
        current_time = time.time()
        logs = []
        for uid, p in self.players.items():
            if p["hp"] <= 0: continue
            if not p.get("is_afk") and current_time - p.get("last_active", current_time) >= 300:
                p["is_afk"] = True
                logs.append({"type": "afk_warning", "uid": uid, "name": p["name"]})

            if p.get("is_afk"):
                self._roll_random_action_for(uid)
        return logs

    def pending_alive_player_ids(self) -> list[int]:
        """Danh sách uid những người chơi CÒN SỐNG nhưng CHƯA ra lệnh (action=None) ở
        lượt hiện tại — bỏ qua đồng minh cốt truyện (is_story_ally) vì NPC tự nối dây/đánh."""
        return [
            uid for uid, p in self.players.items()
            if p["hp"] > 0 and p["action"] is None and not p.get("is_story_ally")
        ]

    def apply_story_ally_ai(self) -> list[int]:
        """Tự chọn chiêu, nối dây & GÁN HẾT Ô (slots_used + slot_queue) cho mọi đồng minh cốt truyện."""
        acted: list[int] = []
        for uid, p in self.players.items():
            if not p.get("is_story_ally") or p["hp"] <= 0:
                continue
            try:
                rem = max(0, self.slots_remaining(uid))
                if rem == 0 and p["action"] is not None:
                    continue
                if rem == 0:
                    self._roll_random_action_for(uid)
                    acted.append(uid)
                    continue
                for _ in range(rem):
                    self._roll_random_action_for(uid)
                    self.use_slot(uid)
                acted.append(uid)
            except Exception:
                pass
        return acted

    def story_ally_defeat_state(self) -> str | None:
        """Kiểm tra điều kiện thua sự kiện (Canto 9): chết hết NPC đồng minh hoặc chết hết người chơi."""
        allies = [p for p in self.players.values() if p.get("is_story_ally")]
        humans = [p for p in self.players.values() if not p.get("is_story_ally")]
        if allies and all(p["hp"] <= 0 for p in allies):
            return "allies_fallen"
        if humans and all(p["hp"] <= 0 for p in humans):
            return "players_fallen"
        return None

    def alive_player_ids(self) -> list[int]:
        """Danh sách uid những người chơi CÒN SỐNG (bất kể đã ra lệnh hay chưa)."""
        return [uid for uid, p in self.players.items() if p["hp"] > 0]

    def force_ai_action_for(self, uid: int) -> None:
        """Ép AI roll hành động hộ NGAY 1 người chơi `uid` (dùng ở core/apoc_idle.py khi
        Đồng Hồ Im Lặng của Đợt Tràn chạm mốc 120s) — điền action y hệt apply_afk_ai()
        vẫn làm cho người đang AFK thật.

        🔁 (Đã sửa) CŨNG bật cờ is_afk=True cho `uid` ngay sau khi AI đánh hộ — trước bản
        sửa này, hàm CHỦ Ý không đụng is_afk, khiến người vừa bị AI đánh hộ qua Đồng Hồ
        Im Lặng KHÔNG được `/apoc_takeover` (cogs/apocalypse.py, chỉ nhận diện qua
        is_afk=True) coi là "đang AFK" để cho người khác thay thế — dù về bản chất họ
        đang y hệt trạng thái đó. Từ nay is_afk=True được set NGAY, để:
            1. `/apoc_takeover` nhận diện và cho phép thay thế đúng những người này.
            2. Các lệnh combat thủ công (`/attack`, `/skill`...) tự chặn họ luôn (đã có
               sẵn check is_afk ở đầu mỗi lệnh, xem cogs/combat.py) — tránh vừa bị AI
               đánh hộ vừa lỡ tay gõ lệnh đè lên action AI vừa roll.
        ⚠️ core/apoc_idle.py::_force_resolve() PHẢI tự gửi kèm nút "Quay lại trận đấu"
        (RejoinView, xem cogs/combat.py) cho từng người vừa bị set is_afk ở đây — không
        có tự động nào khác gỡ is_afk ngoài nút đó (giống hệt cách AFK 300s thường hoạt
        động), nếu thiếu bước gửi nút thì người chơi sẽ bị khoá lệnh cho tới khi có ai
        `/apoc_takeover` thay họ, không tự quay lại được."""
        p = self.players.get(uid)
        already_had_action = p is not None and p.get("action") is not None
        self._roll_random_action_for(uid)
        if p is not None and p["hp"] > 0 and not already_had_action:
            p["is_afk"] = True

    def _enemy_scale(self, is_boss: bool = False) -> tuple:
        """(Power Delta, Damage Mult) của quái/Boss ở Tầng hiện tại — tier = Tầng // 5 (xem hằng số ENEMY_SCALE_* đầu file)."""
        tier = max(0, int(self.floor) // 5)
        pw = min(ENEMY_SCALE_PW_MAX, ENEMY_SCALE_PW_START + tier) + (BOSS_ID_PW_BONUS if is_boss else 0)
        dm = min(ENEMY_SCALE_DMG_MAX, ENEMY_SCALE_DMG_START + ENEMY_SCALE_DMG_PER_TIER * tier)
        return pw, round(dm, 3)

    def _apply_enemy_pw(self, enemy: dict, prof) -> None:
        """Cộng Power Delta (Scale theo Tầng) vào Base Power + Coin Power của profile quái. Coin Power >= 0 không bị kéo xuống dưới 0."""
        pw = int((enemy or {}).get("pw_delta", 0) or 0)
        if not pw:
            return
        prof.base_power = max(0, int(prof.base_power) + pw)
        prof.coin_power = max(0, int(prof.coin_power) + pw) if prof.coin_power >= 0 else int(prof.coin_power)

    def _enemy_ego_chance(self, enemy: dict) -> float:
        tier = max(0, int(self.floor) // 5)
        c = ENEMY_EGO_CHANCE_START + ENEMY_EGO_CHANCE_PER_TIER * tier + (ENEMY_EGO_BOSS_BONUS if enemy.get("is_boss_id") else 0.0)
        return min(ENEMY_EGO_CHANCE_MAX + (ENEMY_EGO_BOSS_BONUS if enemy.get("is_boss_id") else 0.0), c)

    def _spawn_enemies(self):
        self.enemies.clear()
        is_boss_floor = (self.floor % 5 == 0)

        # --- CODE THÊM MỚI ---
        # Danh sách id CHỈ xuất hiện làm BOSS ở Tầng chia hết cho 5, KHÔNG BAO GIỜ rơi vào Tầng
        # thường. Dùng CHUNG cho "the index nursefather - rien" (Rien chỉ xuất hiện làm Boss,
        # cơ chế 2 Phase) và "shi faust" (CHUYỂN HẲN thành Boss-only theo yêu cầu, không còn
        # xuất hiện như quái thường ở Tầng không chia hết cho 5).
        #
        # ⚠️ "the black silence" và "ryoshu blade" ĐÃ BỊ LOẠI KHỎI BOSS_ONLY_KEYS (trước đây có
        # mặt ở đây) — theo yêu cầu MỚI: cả 2 vẫn là id GIỚI HẠN (Limited, xem
        # cogs/identity.py::RESTRICTED_IDENTITY_KEYS — chỉ /equip được nếu đã roll trúng qua
        # đúng banner Rate-Up của nó, hoặc Owner/Admin/`/grant_beta`), nhưng KHÔNG còn xuất hiện
        # ở Dungeon dưới BẤT KỲ hình thức nào — không làm quái thường, cũng không làm Boss. 2 id
        # này giờ nằm hẳn trong DUNGEON_EXCLUDED_KEYS bên dưới, y hệt "angelica".
        # 👑 Boss Id (xem BOSS_ID_WEIGHTS đầu file): CHỈ làm Boss ở Tầng chia hết cho 5, KHÔNG làm quái thường. Roland + Angelica bị loại hẳn.
        BOSS_ONLY_KEYS = [k for k in BOSS_ID_WEIGHTS if k in IDENTITY_DB and get_max_hp(IDENTITY_DB[k]) < BOSS_ID_MAX_BASE_HP]
        DUNGEON_EXCLUDED_KEYS = [k for k in BOSS_ID_WEIGHTS if k in IDENTITY_DB] + [k for k in BOSS_ID_EXCLUDED_KEYS if k in IDENTITY_DB]
        all_keys = [k for k in IDENTITY_DB.keys() if k not in DUNGEON_EXCLUDED_KEYS]
        # ---------------------

        available_pool = list(all_keys)
        random.shuffle(available_pool)

        if is_boss_floor:
            # KHÔNG còn fallback về `available_pool.pop()` (1 id "free"/thường) nữa — nếu
            # BOSS_ONLY_KEYS rỗng vì lý do gì đó (VD lỡ xoá cả 2 định nghĩa Identity khỏi
            # IDENTITY_DB), thà lỗi ngay tại đây còn hơn âm thầm cho 1 id thường lên làm Boss.
            boss_key = random.choices(BOSS_ONLY_KEYS, weights=[BOSS_ID_WEIGHTS[k] for k in BOSS_ONLY_KEYS], k=1)[0]
            self.last_boss_key = boss_key
            _bpw, _bdm = self._enemy_scale(is_boss=True)
            boss_id = IDENTITY_DB[boss_key]
            base_hp = get_max_hp(boss_id)
            boss_hp = base_hp * 8  # ⚠️ ĐÃ GIẢM (từ x18) theo yêu cầu — khớp core/apoc_mobs.py::BOSS_HP_MULT
            
            self.enemies[1] = {
                "name": f"💀 BOSS {boss_id.name}",
                "identity": boss_id,
                "equip_key": boss_key,
                "hp": boss_hp,
                "max_hp": boss_hp,
                "sanity": 0,
                "phase": 1,
                "sub_phase": 1,
                "dice": 2, 
                "status": {"burn": 0, "bleed": 0, "tremor": 0}, 
                "action": None,
                "target_id": None,
                "clash_cooldown": 0,
                "block_debuff_stacks": 0,
                "is_boss_id": True, "pw_delta": _bpw, "dmg_mult": _bdm,   # 📈 Scale Power theo Tầng
                # Quái trong Dungeon KHÔNG bị ràng buộc lựa chọn của người chơi -> có thể
                # tự do đổi Dạng mỗi lượt (xem generate_ai_actions), khởi tạo mặc định Cận Chiến.
                "ranged_form": False,
            }

            # 🦾 PHẦN THÂN (Body Parts) — VD "Cánh Tay Trái"/"Cánh Tay Phải" — áp dụng
            # cho TẤT CẢ Boss có khai báo trong core/boss_parts.py::BOSS_BODY_PARTS.
            # Đánh số tiếp NGAY SAU thân chính (thân chính LUÔN eid=1 ở nhánh Dungeon
            # thường -> Phần Thân bắt đầu từ eid=2). Mỗi Phần Thân có HP RIÊNG, target
            # trực tiếp qua đúng số Quái (VD `/skill 1 2`), tự hành động riêng mỗi lượt
            # (xem generate_ai_actions()) — hạ hết Phần Thân KHÔNG kết thúc trận, chỉ
            # thân chính (eid=1) chết mới dọn sạch Tầng (xem resolve_turn()).
            from core.boss_parts import build_part_entries
            self.enemies.update(build_part_entries(boss_key, self.enemies[1], main_id=1, start_id=2))
        else:
            num_enemies = min(self.floor, 12)
            _mpw, _mdm = self._enemy_scale(is_boss=False)
            for i in range(1, num_enemies + 1):
                if not available_pool:
                    available_pool = list(all_keys)
                    random.shuffle(available_pool)
                    
                ai_key = available_pool.pop()
                ai_id = IDENTITY_DB[ai_key]
                base_hp = get_max_hp(ai_id)
                dungeon_hp = int(base_hp * random.uniform(2.5, 3))  # ⚠️ ĐÃ GIẢM (từ x3-4, số lẻ nên dùng uniform thay randint) — khớp core/apoc_mobs.py::MOB_HP_MULT_MIN/MAX
                
                self.enemies[i] = {
                    "name": f"AI {ai_id.name} ({i})",
                    "identity": ai_id,
                    "equip_key": ai_key,
                    "hp": dungeon_hp,
                    "max_hp": dungeon_hp,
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
                    "pw_delta": _mpw, "dmg_mult": _mdm,   # 📈 Scale Power theo Tầng
                }

    def _roll_corrosion_action_outcome(self, user_id: int, target_id: int) -> dict:
        """Bảng xác suất GỘP CHUNG (CORROSION_ACTION_MISFIRE_CHANCE +
        CORROSION_ACTION_EGO_PROC_CHANCE) cho attack/focus/clash lúc ĐANG Ăn Mòn. Trả về
        {"outcome": "normal"|"misfire"|"ego_proc", "target_id": target_id_cuối_cùng}."""
        player = self.players[user_id]

        # FLASHBACK_DISTORTED_EGO (The Black Silence, Hồi Ức) — MỌI hành động luôn
        # 100% ngẫu nhiên (kể cả đồng đội), KHÔNG proc EGO, bất kể corroded thật hay
        # không (xem data/black_silence_bygone_phases.py -> force_random_target_all_actions).
        if player.get("bygone_phase") == "flashback_distorted":
            pool = (
                [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
                + [eid for eid, e in self.enemies.items() if e["hp"] > 0]
            )
            return {"outcome": "misfire", "target_id": random.choice(pool) if pool else target_id}

        if not player.get("corroded"):
            return {"outcome": "normal", "target_id": target_id}

        roll = random.random()
        if roll < CORROSION_ACTION_MISFIRE_CHANCE:
            pool = [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
            return {"outcome": "misfire", "target_id": random.choice(pool) if pool else target_id}

        if roll < CORROSION_ACTION_MISFIRE_CHANCE + CORROSION_ACTION_EGO_PROC_CHANCE:
            ego_type = get_ego_skill(player["equip_key"]).get("type", "sử dụng")
            if not is_state_ego(ego_type):
                pool = (
                    [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
                    + [eid for eid, e in self.enemies.items() if e["hp"] > 0]
                )
                if pool:
                    return {"outcome": "ego_proc", "target_id": random.choice(pool)}
            # ID sở hữu E.G.O dạng Trạng Thái (Manifest) không có sát thương Burst để proc
            # -> hạ cấp xuống coi như Lệch Mục Tiêu bình thường thay vì không làm gì cả.
            pool = [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
            return {"outcome": "misfire", "target_id": random.choice(pool) if pool else target_id}

        return {"outcome": "normal", "target_id": target_id}

    def _build_corrosion_ego_proc_action(self, user_id: int, target_id: int) -> dict:
        """Dựng action EGO Ăn Mòn TỰ ĐỘNG proc ra từ attack/focus/clash — dùng ĐÚNG công
        thức sát thương + hệ số Ăn Mòn (x1.5, EGO_CORROSION_MULTIPLIER) như roll_ego() lúc
        kích hoạt lần đầu, nhưng KHÔNG tốn Sanity, KHÔNG cộng ego_cooldown — đây là hên xui
        của 1 đòn thường, không phải người chơi chủ động bấm /ego."""
        player = self.players[user_id]
        ego = get_ego_skill(player["equip_key"])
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

    def _roll_corrosion_skill_outcome(self, user_id: int, target_id: int) -> tuple[int, bool]:
        """Bảng xác suất RIÊNG (CORROSION_SKILL_MISFIRE_CHANCE) cho Skill lúc ĐANG Ăn
        Mòn — 40% Lệch Mục Tiêu trúng 1 đồng đội SỐNG khác HOẶC 1 Quái SỐNG bất kỳ (KHÔNG
        bao giờ tự trúng chính mình, KHÔNG triệu hồi EGO). Trả về (target_id_cuối_cùng,
        có_lệch_hay_không)."""
        player = self.players[user_id]
        if player.get("bygone_phase") == "flashback_distorted":
            pool = (
                [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
                + [eid for eid, e in self.enemies.items() if e["hp"] > 0]
            )
            return (random.choice(pool), True) if pool else (target_id, False)
        if not player.get("corroded"):
            return target_id, False
        if random.random() < CORROSION_SKILL_MISFIRE_CHANCE:
            pool = (
                [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
                + [eid for eid, e in self.enemies.items() if e["hp"] > 0]
            )
            if pool:
                return random.choice(pool), True
        return target_id, False

    def _record_coin_trigger(self, entity: dict, action_label: str, shin_active: bool, mang_crit: bool, dmg: int, poise_crit: bool = False) -> None:
        """Bản Dungeon của core/battle.py::Battle._record_coin_trigger() — dùng CHUNG cho
        CẢ player dict LẪN enemy dict (2 loại entry đều có sẵn "name"/"identity", xem
        _build_player_entry()/core/apoc_mobs.py::build_dungeon_enemies()), nên nhận thẳng
        `entity` thay vì tự tra self.players/self.enemies theo id. `image_url` LUÔN lấy
        entity["identity"].image_url (ảnh EGO/idle chính) — xem docstring bản gốc ở
        battle.py để biết lý do không dùng ảnh Skill/Attack riêng. `poise_crit` — xem
        core/models.py::roll_poise_crit() — chỉ AI quái không bao giờ đúng True (quái
        không sở hữu Poise), tham số vẫn nhận chung để dùng lại y hệt battle.py."""
        if not (shin_active or mang_crit or poise_crit):
            return
        name = entity.get("name", "???")
        identity = entity["identity"]
        image_url = identity.image_url
        if self._is_player_don(entity):   # 🌸 Don: Shin ghi đè idle (cả idle thường lẫn Effloresced)
            image_url = don_state.image_for(entity, "idle") or image_url
        if self._is_player_qoh(entity):   # 💗 QoH: idle theo dạng
            image_url = qoh_state.image_for(entity, "idle") or image_url
        if self._is_player_sword(entity):   # 🗡️ Rodion: idle theo dạng
            image_url = sword_state.image_for(entity, "idle") or image_url
        # ⚠️ RIÊNG event "shin" dùng identity.shin_image_url (KHÔNG dùng biến
        # image_url ở trên) — mirror ĐÚNG core/battle.py::_record_coin_trigger(), cho
        # phép 1 Identity (hiện tại "ryoshu blade") có ảnh RIÊNG cho khoảnh khắc Shin,
        # khác ảnh EGO/idle dùng chung cho Mang/Poise. Fallback tự động về image_url
        # (identity.shin_image_url) cho mọi Identity/Quái chưa khai báo — không đổi gì
        # với hành vi hiện có của các entity khác.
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

    def roll_attack(self, user_id: int, target_id: int = 1):
        player = self.players.get(user_id)
        if target_id not in self.enemies or self.enemies[target_id]["hp"] <= 0: return "invalid_target"
        atk_min, atk_max = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
        p_status = ensure_status(player)
        shin_active = is_shin_active(p_status)  # 👁️ Chụp lại TRƯỚC khi roll.
        # 🪙 Xu NGỬA/SẤP theo Sanity (thay Coin Hit 90%); Shin = toàn ngửa. Sát thương theo engine v2.
        _n_atk = max(1, int(player.get("dice", 1) or 1))
        _atk_flips = [True] * _n_atk if shin_active else flip_coins(_n_atk, player.get("sanity", 0))
        _atk_prof = clash_bridge.make_profile("Đánh Thường", _n_atk, atk_min, atk_max)
        dmg = _engine_attack_coins(
            _atk_prof, [(i, t, False) for i, t in enumerate(_atk_prof.coin_types)], 0, flips=_atk_flips,
        )["total_damage"]
        raw_atk = max(1, dmg)  # mốc suy buff_mult
        dmg, poise_crit = roll_poise_crit(player, player["equip_key"], dmg)  # 🏹 Poise: % Nổ theo Stack HIỆN CÓ.
        # 🕸️ RYŌSHŪ — Afterimage Reverberation: Poise Crit VỪA nổ (poise_crit=True) ->
        # nhân thêm dmg Crit theo Poise DƯ quá ngưỡng (trả 1.0 an toàn, không đổi gì,
        # cho mọi id khác không khai báo field "reverberation_*" trong egos.py).
        if poise_crit:
            dmg = int(round(dmg * get_afterimage_reverberation_multiplier(player, player["equip_key"])))
        # 🕸️ RYŌSHŪ — Phantom Trace: Đánh Thường trúng ĐÚNG mục tiêu đang mang cờ
        # Phantom Trace (do Skill "Inevitable Termination" gắn từ lượt trước, xem
        # roll_skill() bên dưới) -> +5% dmg, xoá cờ ngay sau khi tiêu thụ. Chỉ tiêu
        # thụ khi CHÍNH Ryōshū ra đòn (cờ là buff riêng của cô, không lan cho đồng đội
        # khác lỡ cùng nhắm trúng mục tiêu này).
        if player["equip_key"] == "ryoshu blade":
            target_status_pt = ensure_status(self.enemies[target_id])
            if consume_phantom_trace(target_status_pt):
                dmg = int(round(dmg * (1 + PHANTOM_TRACE_DMG_BONUS)))
            # 🕸️ RYŌSHŪ — Afterimage Reverberation, VẾ 2 (trước đây thiếu): wiki "On Crit
            # using Base Attack Skills, inflict 1 Bladetrail [Afterimage]" — Đánh Thường
            # (roll_attack) LÀ "Base Attack Skill" trong kiến trúc đơn giản hoá của bot
            # (xem docstring khối Bladetrail ở core/models.py). Poise Crit VỪA nổ
            # (poise_crit=True, roll ở trên) -> +1 stack Bladetrail lên ĐÚNG Quái đang
            # nhắm (target_id), ĐỘC LẬP với vế "Tripleslash gắn +10 stack" ở roll_skill()
            # (2 nguồn cộng dồn bình thường, không loại trừ nhau).
            if poise_crit:
                inflict_bladetrail(target_status_pt, amount=1)
                # +1 DSB (Dihui Star's Blade) TRÊN CHÍNH player — tài nguyên RIÊNG, KHÁC
                # stack Bladetrail vừa gắn lên Quái (xem khối "DIHUI STAR'S BLADE" đầu file).
                gain_dsb_with_araya(player, 1)
            # 🕸️🕷️ HOUSE OF SPIDERS — buff +10% dmg VĨNH VIỄN sau khi Rien (đồng đội
            # HoS) tử trận cùng đội hình (xem core/house_of_spiders.py::
            # apply_hos_ally_death(), gán ở khối "newly_dead_players" bên dưới). Trả
            # 1.0 an toàn nếu chưa kích hoạt.
            dmg = int(round(dmg * hos_dmg_multiplier(player)))
        dmg, mang_crit = consume_mang_crit(p_status, dmg)  # 望 Mang: x2 dmg, tiêu 1 stack nếu có.
        self._record_coin_trigger(player, "tấn công", shin_active, mang_crit, dmg, poise_crit)
        outcome = self._roll_corrosion_action_outcome(user_id, target_id)
        if outcome["outcome"] == "ego_proc":
            player["action"] = self._build_corrosion_ego_proc_action(user_id, outcome["target_id"])
        else:
            player["action"] = {
                "type": "attack", "value": dmg, "target_id": outcome["target_id"],
                "friendly_fire": outcome["outcome"] == "misfire",
                "mang_crit": mang_crit,
                "dmg_min": atk_min, "dmg_max": atk_max, "dice": _n_atk,
                "buff_mult": (dmg / raw_atk) if dmg > 0 else 0.0,
            }
        gain_hardblood(player, player["equip_key"])
        gain_poise(player, player["equip_key"])
        return dmg

    def roll_focus_strike(self, user_id: int, target_id: int = 1):
        player = self.players.get(user_id)
        if target_id not in self.enemies or self.enemies[target_id]["hp"] <= 0:
            return {"ok": False, "invalid_target": True}

        cd_remaining = player.get("focus_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "cooldown_remaining": cd_remaining}

        dmg = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))[1]
        dmg, poise_crit = roll_poise_crit(player, player["equip_key"], dmg)  # 🏹 Poise: % Nổ theo Stack HIỆN CÓ.
        # 🕸️ RYŌSHŪ — Afterimage Reverberation (xem ghi chú ở roll_attack()).
        if poise_crit:
            dmg = int(round(dmg * get_afterimage_reverberation_multiplier(player, player["equip_key"])))
        self._record_coin_trigger(player, "Đòn Tụ Lực", False, False, dmg, poise_crit)
        outcome = self._roll_corrosion_action_outcome(user_id, target_id)
        if outcome["outcome"] == "ego_proc":
            player["action"] = self._build_corrosion_ego_proc_action(user_id, outcome["target_id"])
        else:
            player["action"] = {
                "type": "attack", "value": dmg, "variant": "focus", "target_id": outcome["target_id"],
                "friendly_fire": outcome["outcome"] == "misfire",
            }
        player["focus_cooldown"] = FOCUS_STRIKE_COOLDOWN
        gain_hardblood(player, player["equip_key"])
        gain_poise(player, player["equip_key"])
        return {"ok": True, "damage": dmg, "poise_crit": poise_crit}

    def roll_block(self, user_id: int):
        player = self.players.get(user_id)
        if mortenax.cannot_block(player, key_field="equip_key"):
            # 🩸 Mortenax Blade — "Nhục Thân Bất Hoại": KHÔNG THỂ Block. Mirror ĐÚNG lớp
            # an toàn dự phòng của core/battle.py::roll_block() (nếu Cog lỡ quên tự
            # chặn TRƯỚC khi gọi hàm này) — trả về canh gác -1 (KHÔNG BAO GIỜ là Block
            # value thật, luôn >= 0), KHÔNG set player["action"] gì cả để lượt của họ
            # coi như CHƯA hành động, không tiêu Dice/lượt cho 1 hành động không hợp lệ.
            return -1
        def_min, def_max = parse_range(player["identity"].df)
        blk = sum(roll_with_shin(ensure_status(player), def_min, def_max) for _hit in roll_coin_hits(player["dice"]) if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
        if player.get("block_debuff_stacks", 0) > 0:
            blk = max(0, int(blk * (1 - CONTEMPT_MANIFEST_BLOCK_REDUCTION)))
            player["block_debuff_stacks"] -= 1
        # 🕸️ Defense Level (core/status_effects.py mục 14, House of Spiders mở rộng) —
        # +%Block CỘNG DỒN VĨNH VIỄN, đối xứng với block_debuff_stacks ngay ở trên. No-op
        # (nhân 1.0) cho MỌI player chưa từng có nguồn cấp Defense Level nào.
        blk = int(round(blk * defense_level_block_multiplier(ensure_status(player))))
        if player.get("equip_key") == rodion.RODION_KEY:
            # 🕷️ Defense "Fuck Off!": [On Use] (-4 Eye, Final Power) CHỈ chạy khi có quái thật sự
            # nhắm vào Rodion (xem _rodion_activate_defense()). Bấm /block mà không ai đánh -> không tốn gì.
            rodion.init_rodion_state(player)
            player["rodion_def_pending"] = "block"
            player["rodion_def_activated"] = False
            blk = int(round(blk * rodion.overheat_block_multiplier(player)))
        player["def_target"] = None   # cog (/block <số quái>) gán sau khi roll xong; None = đỡ mọi quái
        player["action"] = {"type": "block", "value": blk}
        return blk

    def preview_player_power(self, user_id: int, action_type: str, skill_query: str | None = None) -> dict:
        """[XEM TRƯỚC — KHÔNG ROLL, KHÔNG TIÊU LƯỢT] Ước lượng khoảng Power Clash (core/
        coinflip.py — Power roll [0, Level], KHÁC HẲN sát thương HP thật atk_min-atk_max)
        mà `user_id` CÓ THỂ đạt được nếu dùng `action_type` NGAY LƯỢT NÀY — dùng cho lệnh
        `/nham` (xem trước Clash TRƯỚC KHI đánh thật, cogs/combat.py). CHỈ ĐỌC dữ liệu
        hiện có (dice, sanity, ATK/DEF Level, Sin Resonance streak) — KHÔNG gọi
        roll_coin() thật, KHÔNG set player["action"], KHÔNG ghi player["last_sin_key"]/
        "last_sin_streak".

        `action_type` — 1 trong "attack"/"focus"/"clash"/"block"/"skill":
            - attack/focus/clash/skill: dùng ATK Level THẬT của Identity (core/models.py::
              identity_atk_level()) — Power Clash LUÔN theo ATK Level của Identity, KHÔNG
              phải khoảng sát thương riêng của Skill (2 khái niệm độc lập — xem
              docstring roll_coin()). Focus tuy sát thương THẬT cố định (= ATK tối đa)
              nhưng NẾU bị Clash vẫn dùng chung ATK Level/dice gốc như Attack.
            - block: dùng DEF Level THẬT (identity_def_level()) thay ATK Level.
              Dice vẫn lấy từ player["dice"]/skill.dice như cũ.

        Trả về {"ok": True, "dice", "level", "base_level", "sanity_multiplier",
        "sin_bonus_preview", "power_min", "power_max", "power_expected", "skill_name",
        "atk_min"/"atk_max" (hoặc "def_min"/"def_max" nếu action_type=="block")}.
        {"ok": False, "reason": "not_in_battle"|"missing_skill_query"|
        "skill_not_found"|"invalid_action_type"} nếu không hợp lệ."""
        player = self.players.get(user_id)
        if player is None:
            return {"ok": False, "reason": "not_in_battle"}

        skill_name = None
        is_block = action_type == "block"

        if action_type == "skill":
            if not skill_query:
                return {"ok": False, "reason": "missing_skill_query"}
            skill = self._find_skill(player, skill_query)
            if skill is None:
                return {"ok": False, "reason": "skill_not_found"}
            dice = skill.dice
            range_min, range_max = skill.dmg_min, skill.dmg_max
            skill_name = skill.name
            id_key_for_sin = player.get("equip_key")
        elif action_type in ("attack", "focus", "clash"):
            dice = player["dice"]
            range_min, range_max = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
            id_key_for_sin = player.get("equip_key")
        elif is_block:
            dice = player["dice"]
            range_min, range_max = parse_range(player["identity"].df)
            id_key_for_sin = None  # Block không có Sin Affinity (chỉ Skill mới có).
        else:
            return {"ok": False, "reason": "invalid_action_type"}

        # 🩸 Sin Resonance — PEEK-ONLY, xem docstring hàm này ở trên để biết vì sao
        # KHÔNG gọi thẳng sin_resonance_bonus_for_action().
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

    # 🎲 WIN RATE THẬT: mô phỏng CẢ Clash bằng chính clash_bridge.run_clash (engine thật, nhiều vòng, vỡ xu từng vòng).
    # Dùng RNG riêng (seed cố định rồi khôi phục state) -> số ổn định giữa các lần bấm, và KHÔNG làm lệch RNG của trận thật.
    # Chưa mô phỏng: Sinking/SP đổi GIỮA các vòng (run_clash giữ Sanity cố định cả Clash) và [On Hit] từng xu.
    FORECAST_MC_RUNS = 300   # 0 = tắt (chỉ còn xác suất vòng đầu)

    def _mc_full_clash(self, prof_a, prof_b, san_a, san_b, bonus_a, runs=None) -> dict:
        import copy as _cp
        import random as _rnd
        runs = int(self.FORECAST_MC_RUNS if runs is None else runs)
        if runs <= 0:
            return {}
        st = _rnd.getstate()
        w = l = d = 0
        left_a = left_b = 0
        try:
            _rnd.seed(0xC1A5)
            for _ in range(runs):
                cr = clash_bridge.run_clash(_cp.deepcopy(prof_a), _cp.deepcopy(prof_b), san_a, san_b,
                                            power_bonus_a=bonus_a, power_bonus_b=0)
                win = cr.get("winner")
                if win == "a":
                    w += 1
                elif win == "b":
                    l += 1
                else:
                    d += 1
                left_a += int(cr.get("remaining_a", 0) or 0)
                left_b += int(cr.get("remaining_b", 0) or 0)
        finally:
            _rnd.setstate(st)
        n = float(runs)
        return {"p_clash_win": w / n, "p_clash_lose": l / n, "p_clash_draw": d / n,
                "exp_left_a": left_a / n, "exp_left_b": left_b / n, "mc_runs": runs}

    def preview_clash_forecast(self, user_id: int, action_type: str, skill_query: str | None = None,
                               target_id: int = 1, my_slot: int | None = None, mc_runs: int | None = None) -> dict:
        """/nham Dungeon theo engine v2: xác suất thắng VÒNG TUNG XU ĐẦU của Clash với Quái `target_id`,
        khoảng Power, khoảng sát thương, kèm [On Use] của skill (chế độ CHỈ TÍNH — chạy trên bản sao, không
        đổi Poise/status thật). Phía Quái dùng ĐÚNG skill Quái đã chọn lượt này (Base/Coin Power là dữ liệu thẻ
        công khai; KHÔNG lộ kết quả ngửa/sấp đã tung). Quái chọn Evade -> không Clash được."""
        import copy
        player = self.players.get(user_id)
        enemy = self.enemies.get(target_id)
        if player is None:
            return {"ok": False, "reason": "not_in_battle"}
        if enemy is None or enemy.get("hp", 0) <= 0:
            return {"ok": False, "reason": "invalid_target"}
        e_act = enemy.get("action") or {}
        _pair = None
        try:
            _pair = self.slot_pair_info(user_id, target_id, my_slot)   # my_slot=None -> Ô kế tiếp (như /nham)
            if _pair and enemy.get("slot_actions"):
                e_act = enemy["slot_actions"][_pair["enemy_slot"]] or e_act
        except Exception:
            _pair = None
        if e_act.get("type") == "evade":
            return {"ok": True, "no_clash": True, "slot_pair": _pair, "enemy_name": enemy.get("name", "???"), "enemy_action": "evade"}

        def _snap(d):
            out = {}
            for k, v in d.items():
                try:
                    out[k] = copy.deepcopy(v) if isinstance(v, (dict, list, set)) else v
                except Exception:
                    out[k] = v
            return out

        effect_logs: list[str] = []
        my_effect_lines: list[str] = []
        bonus = 0
        if action_type == "skill":
            if not skill_query:
                return {"ok": False, "reason": "missing_skill_query"}
            skill = self._find_skill(player, skill_query)
            if skill is None:
                return {"ok": False, "reason": "skill_not_found"}
            mine = clash_bridge.make_profile(skill.name, skill.dice, skill.dmg_min, skill.dmg_max,
                                             getattr(skill, "coin_types", None))
            self._rien_apply_phase(player, skill.name, mine)   # Rien Phase 1: Base/Coin/xu thật theo phase + Unlock
            fx = self._rien_fx(player, skill.name, get_card_skill_effects(player.get("identity_key") or player.get("equip_key"), skill.name))
            my_effect_lines = _describe_effects(fx)
            if self._is_player_qoh(player):   # 💗 QoH: chạy [On Use] (tiêu Count/Hysteria -> Base/Coin/Clash Power) trên BẢN SAO — không đổi trạng thái thật
                try:
                    _qm = qoh_state.use_skill(_snap(player), skill.name)
                    mine.base_power += _qm["base_power"]
                    mine.coin_power += _qm["coin_power"]
                    mine.clash_power_bonus += _qm["clash_power"]
                    effect_logs += list(_qm["logs"])
                except Exception:
                    pass
            if self._is_player_sword(player):   # 🗡️ Rodion: [On Use] trên BẢN SAO + số theo Sinking của mục tiêu
                try:
                    _sm = sword_state.use_skill(_snap(player), skill.name)
                    _sk = sword_rodion_kit.sink_mods(skill.name, int(ensure_status(enemy).get("sink", 0)))
                    mine.base_power += _sm["base_power"]
                    mine.coin_power += _sm["coin_power"] + _sk["coin_power"]
                    mine.clash_power_bonus += _sm["clash_power"] + _sm["final_power"] + _sk["final_power"]
                    effect_logs += list(_sm["logs"])
                except Exception:
                    pass
            if fx:
                try:
                    mods = _fire_skill_effects("on_use", {"user": _snap(player), "target": _snap(enemy),
                                                          "skill_name": skill.name}, fx)
                    mine.base_power += mods.base_power
                    mine.coin_power += mods.coin_power
                    mine.clash_power_bonus += mods.final_power
                    effect_logs += list(mods.logs or [])
                except Exception:
                    pass
            from data.sin_affinity import get_sin_affinity
            cur = get_sin_affinity(player.get("equip_key"), skill.name)
            bonus = sin_resonance_power_bonus(sin_streak_after_use(
                player.get("last_sin_key"), player.get("last_sin_streak", 0), cur))
            bonus += self._rien_level_clash_power(player, {"skill_name": skill.name}, enemy)   # 🕷️ Rien: Level -> Power Clash
        elif action_type in ("block", "evade"):   # 🛡️💨 Defense CLASH: Guard/Counter/Evade THẬT theo thẻ (data/defense_skills.py); QoH/Don chạy [On Use] trên BẢN SAO
            _dd = self._guard_skill_for(player) if action_type == "block" else dict(get_evade_skill(player.get("equip_key")))
            if _dd:
                mine = clash_bridge.defense_profile(_dd)
                try:
                    self._don_defense_hook(_snap(player), _dd, mine, effect_logs)
                except Exception:
                    pass
                my_effect_lines = [f"{'🛡️' if action_type == 'block' else '💨'} {_dd.get('name', action_type)}"
                                   + (" — Counter: thắng Clash thì đánh trả" if is_counter(_dd) else "")]
                defense_info = {"defense_name": _dd.get("name", action_type), "counter": is_counter(_dd)}
            else:   # identity chưa có thẻ Guard -> khoảng DEF như cũ
                lo, hi = parse_range(player["identity"].df)
                mine = clash_bridge.make_profile("Block", player.get("dice", 1), lo, hi)
                defense_info = {"defense_name": "Block", "counter": False}
            bonus = offense_level_power_bonus(self.offense_levels.get(user_id, 1), 1)
        elif action_type == "ego":   # 🌟 E.G.O: Power thật theo thẻ, tính trên BẢN SAO (không trừ SP/cooldown)
            if player.get("ego_cooldown", 0) > 0:
                return {"ok": False, "reason": "cooldown", "cooldown_remaining": player.get("ego_cooldown", 0)}
            if player.get("equip_key") in (ANGELICA_KEY, MORTENAX_KEY):
                return {"ok": False, "reason": "ego_unsupported"}
            bonus = offense_level_power_bonus(self.offense_levels.get(user_id, 1), 1)
            if self._is_player_qoh(player):
                _corr = player["sanity"] < 0
                _allies = [q for i, q in self.players.items() if i != user_id and q["hp"] > 0]
                try:
                    pv = qoh_state.ego_preview(player, _corr, target_id, enemy, _allies, envy=self._qoh_envy_reson(user_id))
                except Exception:
                    return {"ok": False, "reason": "ego_preview_failed"}
                _U = clash_bridge.COIN_UNBREAKABLE
                mine = clash_bridge.SkillProfile(
                    name=pv["name"], base_power=int(pv["base"]), coin_power=int(pv["coin"]), coin_types=[_U, _U], damage_type="blunt",
                    offense_level=qoh_don_kit.ego_offense_level(_corr),
                    cracked_base_penalty=int(pv.get("cracked_pen", 0)), cracked_base_penalty_cap=int(pv.get("cracked_pen_cap", 0)))
                _alive = sorted(i for i, q in self.enemies.items() if q["hp"] > 0)
                _w = max(1, int(pv.get("atk_weight", 1)))
                _pool = len(_alive) + (len(_allies) if _corr else 0)
                _hits = min(_w, _pool)
                _exp = _hits * (len(_alive) / _pool) if _pool else 0.0
                ego_info = {"corrosion": _corr, "ego_per_target": int(pv["damage"]), "ego_weight": _w, "ego_hits": round(_exp, 1),
                            "random_targets": _corr,
                            "ego_targets": ([target_id] + [i for i in _alive if i != target_id][:max(0, _w - 1)]) if not _corr else [target_id]}
                my_effect_lines = list(pv.get("logs") or [])[:6]
            else:
                _eg = get_ego_skill(player.get("equip_key"))
                if not _eg or player.get("corroded"):
                    return {"ok": False, "reason": "ego_unsupported"}
                mine = clash_bridge.make_profile(_eg.get("name", "E.G.O"), _eg["dice"], _eg["min"], _eg["max"])
                _corr = player["sanity"] < 0
                ego_info = {"corrosion": _corr, "ego_per_target": None, "ego_weight": 1, "ego_hits": 1.0, "random_targets": False,
                            "ego_targets": [target_id], "ego_mult": (EGO_CORROSION_MULTIPLIER if _corr else 1.0)}
        elif action_type in ("attack", "focus", "clash"):
            lo, hi = get_atk_range(player["identity"], ranged=player.get("ranged_form", False))
            mine = clash_bridge.make_profile("Đánh Thường", player.get("dice", 1), lo, hi)
        else:
            return {"ok": False, "reason": "invalid_action_type"}

        enemy_effect_lines: list[str] = []
        if e_act.get("enemy_skill") and e_act.get("skill_name"):
            theirs = clash_bridge.make_profile(e_act["skill_name"], e_act.get("dice") or 1, e_act.get("dmg_min", 0),
                                               e_act.get("dmg_max", 0), e_act.get("coin_types"))
            self._rien_apply_phase(enemy, e_act["skill_name"], theirs)
            enemy_label = e_act["skill_name"]
            enemy_effect_lines = _describe_effects(self._rien_fx(enemy, e_act["skill_name"], get_card_skill_effects(enemy.get("equip_key"), e_act["skill_name"])))
        elif e_act.get("type") == "block":
            lo, hi = parse_range(enemy["identity"].df)
            theirs = clash_bridge.make_profile("Block", enemy.get("dice", 1), lo, hi)
            enemy_label = "Block"
        else:
            lo, hi = get_atk_range(enemy["identity"], ranged=enemy.get("ranged_form", False))
            theirs = clash_bridge.make_profile("Đánh Thường", enemy.get("dice", 1), lo, hi)
            enemy_label = "Đánh Thường"
        if e_act.get("type") != "block":
            if e_act.get("ego_power"):
                theirs.base_power, theirs.coin_power = e_act["ego_power"]
            self._apply_enemy_pw(enemy, theirs)   # 📈 Scale Power của quái theo Tầng (dự báo khớp lúc đánh thật)
        f = clash_bridge.forecast_between(
            mine, theirs, player.get("sanity", 0), enemy.get("sanity", 0), power_bonus_a=max(0, bonus))
        # 🎯 Chỉ có % thắng Clash khi hai Ô THẬT SỰ Clash. Đường NHAM / một chiều (no_mutual, speed) thì đòn trúng thẳng -> không có Win Rate.
        _verdict = (_pair or {}).get("verdict", "clash")
        if _verdict == "no_mutual" and _pair:
            # 🛡️ CHẶN HỘ: Ô của bạn NHẮM ĐÍCH DANH Ô Quái đang đánh Ô khác và NHANH HƠN HẲN -> đòn bị kéo sang Clash với Ô bạn (slot_phase.can_intercept).
            _aim = (player.get("slot_aims") or {}).get(_pair.get("my_slot"))
            if (_aim and _aim[0] == target_id and _aim[1] == _pair.get("enemy_slot")
                    and self._is_off_action({"type": _pair.get("enemy_action")})
                    and slot_phase.can_intercept(_pair.get("my_speed"), _pair.get("enemy_speed"))):
                _verdict = "intercept"
        _clashes = _verdict in ("clash", "intercept")
        _mc: dict = {"pair_verdict": _verdict, "one_sided": not _clashes}
        if _clashes:
            try:
                _mc.update(self._mc_full_clash(mine, theirs, player.get("sanity", 0), enemy.get("sanity", 0), max(0, bonus), mc_runs))
            except Exception:
                pass
        extra: dict = {"my_kind": action_type}
        if action_type in ("block", "evade"):   # Defense không gây sát thương, trừ Counter thắng Clash thì đánh trả
            extra.update(defense_info)
            if not defense_info["counter"]:
                f = {**f, "damage_a": (0, 0)}
        elif action_type == "ego":
            extra.update(ego_info)
            if ego_info.get("ego_per_target") is not None:   # QoH: số THẬT từ qoh_state (đã nhân buff) x số mục tiêu Quái kỳ vọng
                _tot = int(round(ego_info["ego_per_target"] * ego_info["ego_hits"]))
                f = {**f, "damage_a": (_tot, _tot)}
            elif ego_info.get("ego_mult", 1.0) != 1.0:
                _lo, _hi = f["damage_a"]
                f = {**f, "damage_a": (int(_lo * ego_info["ego_mult"]), int(_hi * ego_info["ego_mult"]))}
        return {**extra, "ok": True, "no_clash": False, "slot_pair": _pair, "my_effect_lines": my_effect_lines, "enemy_effect_lines": enemy_effect_lines, "enemy_name": enemy.get("name", "???"), "enemy_skill": enemy_label,
                "my_name": mine.name, "my_coins": mine.n_coins, "opp_coins": theirs.n_coins,
                "sin_bonus": max(0, bonus), "effect_logs": effect_logs, **f, **_mc}

    # =================================================================
    # 🎲 KHOẢNG ƯỚC LƯỢNG "HẸP" — co quanh số THẬT đã roll sẵn (KHÔNG lộ số chính xác)
    # =================================================================
    @staticmethod
    def _fuzzed_roll_range(true_value: int, floor: int, cap: int,
                            spread_ratio: float = 0.22, min_width: int = 4) -> tuple[int, int]:
        """Co 1 khoảng "ước lượng" HẸP quanh `true_value` (số ĐÃ roll sẵn thật, KHÔNG
        hiển thị trực tiếp) — dùng cho enemy_intel() (`/check`) để khoảng hiển thị ĐỔI
        MỚI mỗi lượt theo đúng con số quái đã roll, thay vì đứng yên 1 khoảng chung tĩnh
        theo Identity (atk_min-atk_max gốc) suốt cả trận.

        `floor`/`cap` = biên TUYỆT ĐỐI hợp lý (0 và dice*range_max) — khoảng trả về
        LUÔN nằm trong biên này, không bao giờ vượt ra ngoài dù `true_value` cực đại/
        cực tiểu. `min_width` đảm bảo khoảng không co lại còn đúng 1 điểm (dễ vô tình lộ
        số thật) — nới rộng thêm nếu `spread_ratio` của `true_value` quá nhỏ (VD
        true_value = 0 hoặc 1).

        Trả về (lo, hi) — LUÔN lo <= hi, cả 2 số nguyên."""
        half = max(round(true_value * spread_ratio), min_width // 2)
        lo = max(floor, true_value - half)
        hi = min(cap, true_value + half)
        if lo > hi:
            lo, hi = floor, cap
        return lo, hi

    def enemy_intel(self, target_id: int) -> dict:
        """[XEM TRƯỚC — KHÔNG LỘ SỐ ĐÃ ROLL] Thông tin công khai của quái `target_id`
        cho lệnh `/check` (cogs/combat.py). Quái ĐÃ roll sẵn hành động của lượt này
        ngay từ generate_ai_actions() (gọi ở __init__ VÀ cuối resolve_turn() cho lượt
        kế tiếp — xem docstring 2 chỗ đó), nên `enemy["action"]` lúc gọi hàm này LUÔN
        đã có sẵn (trừ quái vừa chết) — hàm này CHỈ trả LOẠI hành động (attack/clash/
        block/evade, hoặc tên Chiêu Thức riêng nếu là Phần Thân Boss), TUYỆT ĐỐI KHÔNG
        trả `action["value"]` (dmg/block THẬT đã roll) — nhưng KHÁC bản trước, khoảng
        ATK/DEF hiển thị (atk_min/atk_max, def_min/def_max) giờ là 1 khoảng HẸP co
        quanh ĐÚNG con số thật đó (_fuzzed_roll_range() ở trên) — ĐỔI MỚI mỗi lượt theo
        sát đúng RNG đã roll, thay vì đứng yên = khoảng chung tĩnh của cả Identity suốt
        trận. Chỉ khoảng KHỚP ĐÚNG loại hành động lượt này (attack/clash → ATK; block →
        DEF) mới được co hẹp kiểu này — khoảng CÒN LẠI (KHÔNG liên quan gì tới lượt này,
        VD DEF lúc quái đang Đánh Thường) vẫn giữ nguyên khoảng CHUNG tĩnh của Identity,
        vì không có số thật nào được roll cho nó ở lượt này để mà co quanh.

        Trả về {"ok": False, "reason": "invalid_target"} nếu `target_id` không tồn tại
        hoặc đã chết (hp <= 0)."""
        enemy = self.enemies.get(target_id)
        if enemy is None or enemy.get("hp", 0) <= 0:
            return {"ok": False, "reason": "invalid_target"}

        action = enemy.get("action") or {}
        action_type = action.get("type") or "chưa xác định"
        action_value = action.get("value")  # số THẬT đã roll (dmg/block) — KHÔNG trả ra ngoài.
        dice = enemy.get("dice", 1)

        try:
            atk_min, atk_max = get_atk_range(enemy["identity"], ranged=enemy.get("ranged_form", False))
        except Exception:
            atk_min, atk_max = 0, 0
        try:
            def_min, def_max = parse_range(enemy["identity"].df)
        except Exception:
            def_min, def_max = 0, 0

        # Mặc định = khoảng CHUNG tĩnh của Identity (mỗi Xu trúng) — dùng khi hành động
        # lượt này KHÔNG khớp loại (VD đang hỏi DEF lúc quái Đánh Thường), hoặc khi
        # action_value là None (evade, hoặc quái chưa kịp roll — an toàn dự phòng).
        display_atk_min, display_atk_max = atk_min, atk_max
        display_def_min, display_def_max = def_min, def_max

        if action_value is not None and action_type in ("attack", "clash"):
            # Số THẬT là TỔNG dồn qua nhiều Xu (roll_coin_hits() — có thể trượt 1 phần),
            # nên biên hợp lý là 0..dice*atk_max (KHÔNG phải atk_min-atk_max/1 Xu).
            display_atk_min, display_atk_max = self._fuzzed_roll_range(
                action_value, 0, dice * atk_max,
            )
        elif action_value is not None and action_type == "block":
            display_def_min, display_def_max = self._fuzzed_roll_range(
                action_value, 0, dice * def_max,
            )

        result = {
            "ok": True,
            "name": enemy.get("name", "???"),
            "action_type": action_type,
            "dice": dice,
            "atk_min": display_atk_min, "atk_max": display_atk_max,
            "def_min": display_def_min, "def_max": display_def_max,
            # 🎲 ATK/DEF Level THẬT (KHÔNG fuzz) — dùng để tính khoảng roll Power Clash
            # dự kiến của quái ở /nham (core/coinflip.py::roll_coin() — Level = đỉnh
            # khoảng ATK/DEF gốc, khác hẳn atk_min/atk_max hiển thị ở trên vốn có thể đã
            # bị co hẹp quanh số thật đã roll cho lượt này).
            "atk_level": atk_max, "def_level": def_max,
            "hp": enemy.get("hp", 0), "max_hp": enemy.get("max_hp", 0),
            "sanity": enemy.get("sanity", 0),
            "clash_cooldown": enemy.get("clash_cooldown", 0),
            "is_boss_part": bool(enemy.get("is_boss_part")),
        }

        # 🦾 Phần Thân Boss dùng Chiêu Thức riêng (part_skill, core/boss_parts.py) thay
        # vì Skill thường — nếu ĐÚNG lượt này nó roll ra "type": "skill", hiện thêm
        # KHOẢNG Dice/DMG của Chiêu Thức đó, CŨNG co hẹp quanh số thật đã roll giống
        # nhánh attack/clash ở trên (vẫn KHÔNG lộ dmg thật).
        if result["is_boss_part"] and action_type == "skill":
            part_skill = enemy.get("part_skill") or {}
            skill_dice = part_skill.get("skill_dice", dice)
            skill_dmg_min = part_skill.get("skill_dmg_min", atk_min)
            skill_dmg_max = part_skill.get("skill_dmg_max", atk_max)
            result["skill_name"] = action.get("skill_name") or part_skill.get("skill_name", "???")
            result["skill_dice"] = skill_dice
            if action_value is not None:
                result["skill_dmg_min"], result["skill_dmg_max"] = self._fuzzed_roll_range(
                    action_value, 0, skill_dice * skill_dmg_max,
                )
            else:
                result["skill_dmg_min"], result["skill_dmg_max"] = skill_dmg_min, skill_dmg_max

        return result

    def set_evade(self, user_id: int):
        player = self.players[user_id]
        if mortenax.cannot_evade(player, key_field="equip_key"):
            # 🩸 Mortenax Blade — "Nhục Thân Bất Hoại": KHÔNG THỂ Evade, mirror ĐÚNG lớp
            # an toàn dự phòng vừa thêm ở roll_block() ngay trên (nếu Cog lỡ quên tự
            # chặn TRƯỚC). KHÔNG set player["action"] gì cả -> lượt CHƯA hành động,
            # không tiêu lượt cho 1 hành động không hợp lệ.
            return
        player["action"] = {"type": "evade", "value": None}
        player["def_target"] = None   # cog (/evade <số quái>) gán sau; None = né mọi quái
        if player.get("equip_key") == rodion.RODION_KEY:
            # 🕷️ Defense 2 "Precognition": chốt Power theo Eye, +3 Poise (1 lần/lượt), Skill End -2 Eye.
            # (CHỈ chốt khi bị nhắm — xem _rodion_activate_defense()).
            player["rodion_def_pending"] = "evade"
            player["rodion_def_activated"] = False

    def _attack_image(self, user_id: int, is_focus: bool = False):
        player = self.players[user_id]
        if player.get("corroded"):
            sprites = get_corrosion_sprites(player["equip_key"])
            if is_focus and sprites and sprites.get("focus"): return sprites["focus"]
            if sprites and sprites.get("attack"): return sprites["attack"]

        if self._is_player_don(player):   # 🌸 Don: Attack/Focus theo form (Effloresced có ảnh riêng); Shin chỉ ghi đè idle
            _u = don_state.image_for(player, "focus" if is_focus else "attack") or don_state.image_for(player, "attack")
            if _u:
                return _u
        if self._is_player_qoh(player):   # 💗 QoH: Attack/Focus theo dạng Plus/Minus
            _u = qoh_state.image_for(player, "focus" if is_focus else "attack") or qoh_state.image_for(player, "attack")
            if _u:
                return _u
        if self._is_player_sword(player):   # 🗡️ Rodion: Attack/Focus theo dạng Blessing/Despair (Moving Sprite)
            _u = sword_state.image_for(player, "focus" if is_focus else "attack") or sword_state.image_for(player, "attack")
            if _u:
                return _u

        # 🌀☣️ RYŌSHŪ (HoS) — Attack/Focus/Clash dùng CHUNG 1 ảnh mới sau khi /ego (xem
        # roll_ego() nơi 2 cờ này được set) — Ăn Mòn LUÔN ưu tiên đè lên Thức Tỉnh.
        if player["equip_key"] == RYOSHU_BLADE_KEY:
            if player.get("ryoshu_corroded_visual"):
                return assets.ID_RYOSHU_BLADE_CORROSION_ATK
            if player.get("ryoshu_awakened"):
                return assets.ID_RYOSHU_BLADE_AWAKENED_ATK

        if player.get("phase", 1) == 2 and player["equip_key"] == "the index nursefather - rien":
            # Khớp fix đã áp dụng ở core/battle.py: ưu tiên ảnh "focus" riêng (nếu có)
            # khi is_focus=True, KHÔNG luôn trả về "attack" như trước — nếu không thì
            # /focus lúc Phase 2 trong Dungeon vẫn hiện nhầm ảnh tấn công thường.
            urls = player["identity"].phase2_image_urls
            if is_focus and urls.get("focus"):
                return urls["focus"]
            return urls.get("attack")

        # 🔥 MORTENAX BLADE — "Blazing Flames" (mortenax.is_transformed(), bật qua
        # /ego "Fornax Ex Corpore") — mirror ĐÚNG cách Rien đổi ảnh ở Phase 2 phía
        # trên, chỉ khác điều kiện kích hoạt (cờ mortenax_transformed thay vì
        # player["phase"]==2) VÀ key_field="equip_key" (xem CẢNH BÁO ở
        # core/mortenax.py::is_transformed() — thiếu key_field này khiến hàm luôn
        # trả False trong Dungeon, dù đã /ego biến hình thật). Ưu tiên "focus" nếu
        # có khi is_focus, fallback "attack" nếu thiếu.
        if player["equip_key"] == MORTENAX_KEY and mortenax.is_transformed(player, key_field="equip_key"):
            urls = player["identity"].phase2_image_urls
            if is_focus and urls.get("focus"):
                return urls["focus"]
            if urls.get("attack"):
                return urls["attack"]

        if player.get("ranged_form") and player["identity"].has_ranged_form:
            identity = player["identity"]
            return identity.ranged_secondary_attack_image_url if is_focus else identity.ranged_attack_image_url

        if player["equip_key"] == ANGELICA_KEY and player.get("masked"):
            # Luc Deo Mat Na: Attack/Clash random qua lai giua DUNG 2 anh masked rieng
            # (KHONG con gop chung voi ID_ANGELICA_ATK/ID_ANGELICA_FOCUS ban thuong nhu
            # truoc), Focus dung 1 anh masked rieng khac, khong random.
            if is_focus:
                return assets.ID_ANGELICA_FOCUS_MASKED
            return random.choice([assets.ID_ANGELICA_ATK_MASKED_1, assets.ID_ANGELICA_ATK_MASKED_2])

        return player["identity"].secondary_attack_image_url if is_focus else player["identity"].attack_image_url

    def _skill_image(self, user_id: int, action: dict):
        player = self.players[user_id]
        key = player["equip_key"]
        # 🎞️ Rien: clip hoạt ảnh skill (data/assets.py) THAY ảnh thẻ; ô clip trống -> rơi về ảnh thẻ cũ bên dưới.
        if key == rien_kit.RIEN_KEY:
            _clip = rien_kit.skill_anim_url(action.get("skill_name", ""), _rien_shin_flag(player))
            if _clip:
                return _clip
        # 💗 QoH: ảnh thẻ skill theo dạng Regular/Reversed (data/qoh_don_kit.py::IMG skill*); ô trống -> rơi về ảnh Attack theo dạng.
        if self._is_player_qoh(player):
            _u = qoh_state.skill_image(player, action.get("skill_name", ""))
            if _u:
                return _u
        if self._is_player_sword(player):   # 🗡️ Rodion: ảnh thẻ skill theo dạng; trống -> rơi về ảnh Attack theo dạng
            _u = sword_state.skill_image(player, action.get("skill_name", ""))
            if _u:
                return _u
        if kali_state.is_kali(player):
            _u = kali_state.skill_image(player, action.get("skill_name", ""))
            if _u:
                return _u
        # 🌸 Don: ảnh/clip thẻ skill (data/don_kit.py::SKILL_IMG); ô trống -> rơi về ảnh Attack theo form bên dưới.
        if key == don_kit.DON_KEY:
            _u = don_kit.skill_image(action.get("skill_name", ""))
            if _u:
                return _u
        # --- THE BLACK SILENCE: HỒI ỨC + 4 PHASE "IMAGE OF THE BYGONE(S)" ---
        # Skill 1-10 (Chí Tử/Learn) KHÔNG nằm trong EGO_DB (data/egos.py) như mọi Skill
        # thường/Distortion khác -> get_skill_image() bên dưới luôn trả None cho chúng, khiến
        # action_image ÂM THẦM rơi về ảnh Attack chung chung thay vì đúng ảnh thẻ bài gốc. Ảnh
        # thật đã được gắn sẵn vào Skill object qua _dict_skill_to_engine() (skill.image_url) —
        # chỉ cần đọc lại đúng field đó trước khi thử get_skill_image().
        if player.get("bygone_phase") in PHASE_ORDER or player.get("bygone_phase") == "flashback_distorted":
            img = action.get("skill_image_url")
            if img: return img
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
        if mao_faust_state.is_mao(player):
            img = mao_faust_state.effective_skill_image(player, action.get("skill_name", ""))
            if img: return img
        img = get_skill_image(key, action.get("skill_name", ""))
        if img: return img
        return self._attack_image(user_id)

    def _evade_image(self, user_id: int):
        player = self.players[user_id]
        if player.get("corroded"):
            sprites = get_corrosion_sprites(player["equip_key"])
            if sprites and sprites.get("evade"): return sprites["evade"]

        # 🌀☣️ RYŌSHŪ (HoS) — CHỈ bản Ăn Mòn đổi ảnh Evade (Thức Tỉnh thường giữ nguyên
        # ảnh gốc theo yêu cầu).
        if player["equip_key"] == RYOSHU_BLADE_KEY and player.get("ryoshu_corroded_visual"):
            return assets.ID_RYOSHU_BLADE_CORROSION_EVD

        if self._is_player_don(player):   # 🌸 Don
            _u = don_state.image_for(player, "evade")
            if _u:
                return _u
        if self._is_player_qoh(player):   # 💗 QoH
            _u = qoh_state.image_for(player, "evade")
            if _u:
                return _u
        if self._is_player_sword(player):   # 🗡️ Rodion
            _u = sword_state.image_for(player, "evade")
            if _u:
                return _u

        if player.get("phase", 1) == 2 and player["equip_key"] == "the index nursefather - rien":
            return player["identity"].phase2_image_urls.get("evade")

        if player.get("ranged_form") and player["identity"].has_ranged_form:
            return player["identity"].ranged_evade_image_url

        if player["equip_key"] == ANGELICA_KEY and player.get("masked"):
            return assets.ID_ANGELICA_EVD_MASKED

        return player["identity"].evade_image_url

    def _block_image(self, user_id: int):
        player = self.players[user_id]
        if player.get("corroded"):
            sprites = get_corrosion_sprites(player["equip_key"])
            if sprites and sprites.get("block"): return sprites["block"]

        # 🌀☣️ RYŌSHŪ (HoS) — CHỈ bản Ăn Mòn đổi ảnh Block (Thức Tỉnh thường giữ nguyên
        # ảnh gốc theo yêu cầu).
        if player["equip_key"] == RYOSHU_BLADE_KEY and player.get("ryoshu_corroded_visual"):
            return assets.ID_RYOSHU_BLADE_CORROSION_BLK

        if self._is_player_don(player):   # 🌸 Don: clip Defense của form (don_kit.SKILL_IMG) > sprite Guard theo form
            _u = don_kit.skill_image(don_kit.defense_for(don_state.form(player)).get("name")) or don_state.image_for(player, "block")
            if _u:
                return _u
        if self._is_player_qoh(player):   # 💗 QoH: Rapid Chant
            _u = qoh_state.image_for(player, "block")
            if _u:
                return _u
        if self._is_player_sword(player):   # 🗡️ Rodion: ảnh thẻ Defense của dạng > sprite Guard
            _u = sword_state.skill_image(player, sword_state.defense_for(player).get("name", "")) or sword_state.image_for(player, "block")
            if _u:
                return _u

        if player.get("phase", 1) == 2 and player["equip_key"] == "the index nursefather - rien":
            return player["identity"].phase2_image_urls.get("block")

        if player.get("ranged_form") and player["identity"].has_ranged_form:
            return player["identity"].ranged_block_image_url

        if player["equip_key"] == ANGELICA_KEY and player.get("masked"):
            return assets.ID_ANGELICA_BLK_MASKED

        return player["identity"].block_image_url

    def _dict_skill_to_engine(self, d: dict) -> Skill:
        """Bọc 1 skill dict thuần (data/black_silence_bygone_phases.py) thành 1
        Skill object thật (core/models.py) để tương thích với toàn bộ code hiện có
        đang truy cập bằng attribute (skill.dmg_min, skill.name...). Gắn thêm các cờ
        RIÊNG của bygone-phase (execute/copy_clash/image_url) làm attribute động —
        KHÔNG sửa chữ ký __init__ gốc của Skill để tránh ảnh hưởng mọi Identity khác."""
        sk = Skill(
            name=d["name"], dice=d["dice"], dmg_min=d["dmg_min"], dmg_max=d["dmg_max"],
            cooldown=d.get("cooldown", 0),
        )
        sk.execute = d.get("execute", False)
        sk.copy_clash = d.get("copy_clash", False)
        sk.image_url = d.get("image_url", "")
        return sk

    def _match_skill_query(self, skills: list, query: str):
        """Tìm 1 Skill trong `skills` theo số thứ tự hoặc tên — logic dùng chung cho
        bygone-phase skill list (FLASHBACK_DISTORTED_EGO/PHASES), tách ra từ phần cuối
        _find_skill() để không lặp code."""
        if query.isdigit():
            idx = int(query) - 1
            if 0 <= idx < len(skills):
                return skills[idx]
            return None
        return next((sk for sk in skills if sk.name.lower() == query), None) \
            or next((sk for sk in skills if query in sk.name.lower()), None)

    def _rodion_weaklings_begin(self, logs) -> None:
        """🕷️ Support Passive "Weaklings, Not Worth Shit": gỡ Offense Level Up lượt trước, kích hoạt phần
        được cấp ở lượt trước (2 Offense Level Up "ở lượt sau"). Gọi TRƯỚC vòng tick DOT của lượt."""
        if not getattr(self, "_oup_copied", False):
            self.offense_levels = dict(self.offense_levels)   # tránh rò buff vào dict Cog dùng chung
            self._oup_copied = True
        for pid, p in self.players.items():
            n = p.pop("rodion_oup_active", 0)
            if n:
                self.offense_levels[pid] = self.offense_levels.get(pid, 1) - n
        for pid, p in self.players.items():
            n = p.pop("rodion_oup_next", 0)
            if n and p["hp"] > 0:
                self.offense_levels[pid] = self.offense_levels.get(pid, 1) + n
                p["rodion_oup_active"] = n
                logs.append(f"🕷️ **{p['name']}** nhận **{n} Offense Level Up** (Weaklings, Not Worth Shit)!")

    def _rodion_weaklings_burst(self, enemy, tremor_before: int, logs) -> None:
        """Gọi sau khi tick DOT của 1 quái: nếu Tremor vừa nổ (Burst) và quái đó là mục tiêu của đồng minh
        Speed cao nhất (trừ Rodion) thì cấp 2 Offense Level Up lượt sau. ⚠️ Bot không ghi ai gây Tremor,
        nên "kích hoạt Tremor Burst" quy ước = quái bị chính đồng minh đó nhắm đánh trong lượt."""
        from core.status_effects import TREMOR_BURST_THRESHOLD
        if tremor_before < TREMOR_BURST_THRESHOLD or ensure_status(enemy).get("tremor", 0) != 0:
            return
        eid = next((u for u, e in self.enemies.items() if e is enemy), None)
        rods = [p for p in self.players.values() if p.get("equip_key") == rodion.RODION_KEY and p["hp"] > 0]
        if eid is None or not rods:
            return
        allies = {pid: get_speed_percent(p["identity"]) for pid, p in self.players.items()
                  if p["hp"] > 0 and p.get("equip_key") != rodion.RODION_KEY}
        holder_id = rodion.weaklings_holder(allies)
        if holder_id is None:
            return
        holder = self.players[holder_id]
        if (holder.get("action") or {}).get("target_id") != eid:
            return
        n = rodion.weaklings_on_burst(rods[0])
        if n:
            holder["rodion_oup_next"] = holder.get("rodion_oup_next", 0) + n
            logs.append(f"🌋 **{holder['name']}** kích hoạt Tremor Burst lên **{enemy['name']}** — sẽ nhận {n} Offense Level Up lượt sau.")

    def _def_covers(self, player, eid) -> bool:
        """Block/Evade (MỌI id) có thể NHẮM 1 quái (`!block 2`, `!evade 2`) như attack/clash/skill:
        chỉ đối đầu với đòn của ĐÚNG quái đã nhắm (def_target). Quái khác đánh vào mình thì coi như
        Unopposed (không Clash/né). Chưa nhắm ai (def_target None) -> đỡ/né mọi quái như cũ."""
        t = player.get("def_target")
        return t is None or t == eid

    def _rodion_activate_defense(self, player, kind: str, enemy) -> None:
        """🕷️ Rodion — chạy [On Use] của Defense "Fuck Off!" (kind="block") / "Precognition"
        (kind="evade") ĐÚNG 1 LẦN cho mỗi lần bấm, vào lúc quái đầu tiên thật sự nhắm vào Rodion.
        Không ai nhắm -> không bao giờ được gọi -> không tốn Eye/Poise, Acceleration không nạp lại."""
        if player.get("equip_key") != rodion.RODION_KEY:
            return
        if player.get("rodion_def_pending") != kind or player.get("rodion_def_activated"):
            return
        player["rodion_def_activated"] = True
        if kind == "block":
            _rst = ensure_status(enemy)
            _fo = rodion.fuck_off_use(player, rodion.read_status_amount(_rst, "burn"),
                                      rodion.read_status_amount(_rst, "tremor"))
            # Final Power đã được lưu ở player["rodion_fo_final_power"] -> _rodion_fo_power() cộng vào Clash.
        else:
            _pc = rodion.precog_use(player)
            rodion.add_poise(player, _pc["poise"], _rod_poise_cfg(player["equip_key"]).get("max_stack", _ROD_POISE_MAX))

    def _rodion_fo_power(self, player) -> int:
        """🕷️ Rodion — Final Power của Defense "Fuck Off!" (cộng vào Power Clash của Block)."""
        if player.get("equip_key") == rodion.RODION_KEY and rodion.is_fuck_off_active(player):
            return player.get("rodion_fo_final_power", 0)
        return 0

    def _rodion_precog_counter(self, rod, enemy, logs) -> None:
        """🕷️ Rodion — né sạch đòn: phản đòn bằng sát thương RIÊNG của Precognition (1 lần/lượt),
        dice/dmg trong core/rodion.py (PRECOG_*), KHÔNG theo ATK."""
        if rod["hp"] <= 0 or enemy["hp"] <= 0 or not rodion.precog_counter_ready(rod):
            return
        est = ensure_status(enemy)
        rolls = rodion.precog_counter_rolls()
        dmg = round(sum(rolls) * incoming_damage_multiplier(est)
                    * self._resist_mult(rod, {"type": "skill", "skill_name": "Precognition"}, enemy["identity"]))
        enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - dmg)
        logs.append(f"🐇 **{rod['name']}** — Precognition phản đòn {len(rolls)} Coin lên **{enemy['name']}**, gây **{dmg}** sát thương!")

    def _rodion_clash_power(self, player, act) -> int:
        """🕷️ Rodion — Coin Power cộng thêm cho Clash (đã tính lúc dùng Skill, xem roll_skill())."""
        if player.get("equip_key") == rodion.RODION_KEY and act and act.get("type") == "skill":
            return player.get("rodion_cp_pending", 0)
        return 0

    # 🕷️ Rien — wiki boss cho Power thô thấp (2/+2) vì bù bằng Offense Level cao (79-85). Clash cộng +1 Power mỗi 3 Level
    # cao hơn đối thủ (clash_engine.level_clash_bonus). Trần để khỏi quá tay: chỉnh RIEN_LEVEL_CLASH_CAP (0 = tắt).
    RIEN_LEVEL_CLASH_CAP = 6

    def _rien_level_clash_power(self, rien, act, opponent) -> int:
        """Power Clash cộng thêm cho Rien (người chơi hoặc quái) theo chênh Offense Level skill đang dùng vs ATK Level đối thủ."""
        if self.RIEN_LEVEL_CLASH_CAP and act and self._is_sword_skill(rien, act.get("skill_name")):   # 🗡️ Rodion: Offense Level 65+X, +1 mỗi Piercing Sword
            try:
                opp = identity_atk_level(opponent["identity"], ranged=opponent.get("ranged_form", False))
                _ol = int(sword_rodion_kit.offense_level(act["skill_name"])) + sword_state.offense_level_bonus(rien)
                return max(0, min(self.RIEN_LEVEL_CLASH_CAP, _level_clash_bonus(_ol, int(opp))))
            except Exception:
                return 0
        if self.RIEN_LEVEL_CLASH_CAP and act and self._is_qoh_skill(rien, act.get("skill_name")):   # 💗 QoH: Offense Level 65+X
            try:
                opp = identity_atk_level(opponent["identity"], ranged=opponent.get("ranged_form", False))
                return max(0, min(self.RIEN_LEVEL_CLASH_CAP, _level_clash_bonus(int(qoh_don_kit.offense_level(act["skill_name"])), int(opp))))
            except Exception:
                return 0
        if self.RIEN_LEVEL_CLASH_CAP and act and self._is_don_skill(rien, act.get("skill_name")):
            try:
                ol = don_kit.offense_level(act["skill_name"]) + don_state.offense_level_bonus(rien)
                opp = identity_atk_level(opponent["identity"], ranged=opponent.get("ranged_form", False))
                return max(0, min(self.RIEN_LEVEL_CLASH_CAP, _level_clash_bonus(int(ol), int(opp))))
            except Exception:
                return 0
        if not self.RIEN_LEVEL_CLASH_CAP or rien.get("equip_key") != rien_kit.RIEN_KEY or not act:
            return 0
        name = act.get("skill_name")
        if not name or name not in rien_kit.all_names():
            return 0
        try:
            ol = (rien_kit.offense_level(name, rien_kit.phase_of(rien), rien_state.unlock_stage(rien))
                  + rien_state.offense_level_mod(rien))
            opp = identity_atk_level(opponent["identity"], ranged=opponent.get("ranged_form", False))
            return max(0, min(self.RIEN_LEVEL_CLASH_CAP, _level_clash_bonus(int(ol), int(opp))))
        except Exception:
            logging.exception("Rien level clash bonus lỗi (skill=%s)", name)
            return 0

    def _find_skill(self, player, query: str):
        query = query.strip().lower()

        # --- THE BLACK SILENCE: HỒI ỨC + 4 PHASE "IMAGE OF THE BYGONE(S)" ---
        # Đè lên MỌI skill list khác (kể cả "corroded" bình thường bên dưới) — 1 khi
        # đã bygone_phase, skill list CHỈ có thể là 1 trong 2 nguồn dưới đây.
        bygone_phase = player.get("bygone_phase")
        if bygone_phase == "flashback_distorted":
            skills = [self._dict_skill_to_engine(d) for d in get_flashback_skill_list()]
            return self._match_skill_query(skills, query)
        if bygone_phase in PHASE_ORDER:
            skills = [self._dict_skill_to_engine(d) for d in get_unlocked_skills(bygone_phase)]
            return self._match_skill_query(skills, query)

        if player.get("corroded"):
            corrosion_skills = get_corrosion_skills(player["equip_key"])
            if len(corrosion_skills) == 1:
                return corrosion_skills[0]
            if len(corrosion_skills) > 1:
                combined = player["identity"].skill_list + corrosion_skills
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
        if player.get("equip_key") == "the index nursefather - rien" and player.get("phase", 1) == 2:
            # SỬA BUG: attribute cũ "phase2_skills"/"phase2_sub2_skills" không tồn tại trên
            # Identity (models.py) -> AttributeError crash trận đấu ngay khi Rien vào Phase 2
            # và có người gọi /skill. Tên đúng là phase2_skill_list / phase2_sub2_skill_list.
            skill_list = player["identity"].phase2_sub2_skill_list if player.get("sub_phase", 1) == 2 else player["identity"].phase2_skill_list
        # ✅ #4 — Mortenax Blade "Blazing Flames" (mortenax.is_transformed()) mở khoá bộ
        # Skill Phase 2 ("A Rain of Blades Seals Fate"/"FACE ME") qua /skill, mirror
        # ĐÚNG cách Rien route ở nhánh trên — Mortenax chỉ có 1 Phase biến hình (không
        # có sub_phase 2-2).
        elif vergilius_state.is_vergilius(player) and vergilius_state.state(player)["ego"]:
            skill_list = player["identity"].phase2_skill_list   # 🩸 Vergilius: chỉ 4 Skill E.G.O
        elif self._is_player_don(player) and don_state.form(player) == "effloresced":
            skill_list = player["identity"].phase2_skill_list   # 🌸 Don: form Effloresced = Skill x-2
        elif kali_state.in_ego(player):
            skill_list = player["identity"].phase2_skill_list   # 🩸 Kali: E.G.O Manifested
        elif self._is_player_sword(player):   # 🗡️ Rodion: SP>=0 (Blessing) -> skill_list (Plus-Coin), SP<0 (Despair) -> phase2_skill_list (Minus-Coin); chốt ở Turn Start
            skill_list = (player["identity"].phase2_skill_list if sword_state.form(player) == "despair"
                          else player["identity"].skill_list)
        elif self._is_player_qoh(player):   # 💗 QoH: SP>=0 -> bộ Plus-Coin (skill_list), SP<0 -> bộ Minus-Coin (phase2_skill_list), chốt ở Turn Start
            skill_list = (player["identity"].phase2_skill_list if qoh_state.form(player) == "minus"
                          else player["identity"].skill_list)
        elif player.get("equip_key") == MORTENAX_KEY and mortenax.is_transformed(player, key_field="equip_key"):
            skill_list = player["identity"].phase2_skill_list
        elif player.get("ranged_form") and player["identity"].has_ranged_form:
            # Shi Faust ở Dạng Tầm Xa -> Skill 3 là "Bow's Glimmer" thay vì "Glimmering Bow".
            skill_list = player["identity"].ranged_skill_list
        else:
            skill_list = player["identity"].skill_list

        if self._is_player_don(player):
            # 🌸 Don: theo bộ kit (data/don_kit.py) Defense (Fabric / Compulsory Unlock) là skill PHÒNG THỦ dùng qua /block /evade
            # (don_kit.defense_for), KHÔNG phải skill tấn công đánh số — parse_skills() nhặt cả dòng Defense trong chữ skill, nên lọc ra ở đây.
            skill_list = [_sk for _sk in skill_list if _sk.name in don_kit.SKILLS]
        if self._is_player_qoh(player):   # 💗 QoH: Rapid Chant là Defense (/block), không phải skill đánh số
            skill_list = [_sk for _sk in skill_list if _sk.name in qoh_don_kit.SKILLS]
        if self._is_player_sword(player):   # 🗡️ Rodion: Defense 1/2 dùng qua /block, không phải skill đánh số
            skill_list = [_sk for _sk in skill_list if _sk.name in sword_rodion_kit.SKILLS]

        if player.get("ego_awakened") or player.get("masked"):
            m_skill = get_manifest_skill(player["equip_key"])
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
                extra_skills = get_masked_extra_skills(player["equip_key"])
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
            if 0 <= idx < len(skill_list):
                return skill_list[idx]
            return None

        return next((sk for sk in skill_list if sk.name.lower() == query), None) \
            or next((sk for sk in skill_list if query in sk.name.lower()), None)

    def roll_skill(self, user_id: int, query: str, target_id: int = 1, *, allow_story_ally: bool = False):
        player = self.players.get(user_id)
        if player and player.get("npc_readonly") and not allow_story_ally:
            return {"ok": False, "reason": "story_ally_locked", "skill": None}
        if garion_state.is_locked(player):
            return {"ok": False, "reason": "garion_locked", "skill": None}
        bygone_phase = player.get("bygone_phase") if player else None
        skill = self._find_skill(player, query)
        is_corrosion_skill = getattr(skill, "is_corrosion", False) if skill else False

        if skill is None:
            return {"ok": False, "reason": "not_found", "skill": None}

        # 🕸️ RYŌSHŪ — khoá lựa chọn TAY cho "Rend Space" (S3-2) / "Rend Space - String
        # Connection" (S3-3), mirror ĐÚNG core/battle.py::roll_skill() (xem khối "DIHUI
        # STAR'S BLADE" ở đầu file). S3-3 LUÔN auto-only (không có cửa nào gõ tay được);
        # S3-2 CHỈ mở khoá đúng 1 lượt ngay sau khi _maybe_ryoshu_dihui_auto_trigger()
        # vừa kích hoạt (player["ryoshu_rend_unlocked"]).
        if player["equip_key"] == RYOSHU_BLADE_KEY:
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
            # Severance >= 1 (xem RYOSHU_ECHOSHEAR_NAMES phía trên).
            if skill.name in RYOSHU_ECHOSHEAR_NAMES and player.get("string_severance", 0) <= 0:
                return {"ok": False, "reason": "ryoshu_needs_severance", "skill": skill}

        # 🕷️ RODION (HoS Thumb Nursefather) — xem core/rodion.py. "Disposal" chỉ dùng được khi đã
        # lên Dashboard (sau Overheat hoặc khi giết Game Target); "Sezionatura di Cervo" chỉ khi hết
        # Acceleration Round, và khi hết Round mà chọn "I'll Gladly Blast a Hole Through Ya" thì tự
        # chuyển thành Cervo (Turn Start: "activate as Sezionatura di Cervo").
        if player["equip_key"] == rodion.RODION_KEY:
            rodion.init_rodion_state(player)
            if skill.name == rodion.SKILL_GLADLY and rodion.must_use_cervo(player):
                skill = self._find_skill(player, rodion.SKILL_CERVO) or skill
            if skill.name == rodion.SKILL_DISPOSAL and not player.get("rodion_disposal_ready"):
                return {"ok": False, "reason": "rodion_locked", "skill": skill}
            if skill.name == rodion.SKILL_CERVO and not rodion.must_use_cervo(player):
                return {"ok": False, "reason": "rodion_locked", "skill": skill}

        # 🕷️ Rien NGƯỜI CHƠI — Furioso (skill mạnh) chỉ dùng được khi tích đủ 9 Procuration [Hermes]; mỗi skill tấn công
        # khác nhau dùng được +1 Hermes (xem rien_state.note_player_skill).
        if self._is_player_rien(player) and not rien_state.player_skill_gate(player, skill.name):
            return {"ok": False, "reason": "rien_needs_hermes", "skill": skill,
                    "hermes": rien_state.state(player)["hermes"]}

        # Bỏ qua check Hoảng Loạn nếu người chơi đang trong trạng thái Ăn Mòn (corroded)
        # HOẶC đang ở bất kỳ bygone_phase nào (flashback_distorted / 4 Phase "Image of
        # the Bygone(s)" của The Black Silence) — Sanity vẫn bị khấu trừ/theo dõi bình
        # thường ở những nơi khác trong engine, chỉ riêng ngưỡng ≤ -20 này KHÔNG được
        # phép khoá /skill trong các Phase đó nữa (trước đây "bygone_phase" đã được lấy
        # ra ở trên nhưng chưa từng được dùng tới trong điều kiện chặn bên dưới).
        # Angelica ĐEO MẶT NẠ (masked=True, vào qua nhánh "mask" của /ego) cũng được miễn
        # check Hoảng Loạn tương tự — lúc đã Đeo Mặt Nạ, Sanity càng âm càng đúng chất
        # "mất kiểm soát" của cô, không nên bị khoá Skill vì chính thứ khiến cô mạnh lên.
        # Gỡ Mặt Nạ ra (masked=False) thì quay lại bị khoá Skill bình thường như mọi id
        # khác. /ego của Angelica KHÔNG bao giờ bị chặn bởi Sanity (xem _roll_ego_angelica).
        angelica_masked = player["equip_key"] == ANGELICA_KEY and player.get("masked")
        # Ryōshū (Blade of the House of Spiders) — miễn khoá "panic" hoàn toàn, không cần
        # điều kiện phụ nào khác (xem RYOSHU_BLADE_KEY phía trên).
        ryoshu_immune = player["equip_key"] == RYOSHU_BLADE_KEY
        # 🩸🔥 Mortenax Blade — miễn khoá "panic" hoàn toàn (xem core/mortenax.py::
        # bypasses_sanity_skill_lock()), key_field="equip_key" cho ĐÚNG engine Dungeon —
        # vẫn bị Cooldown chặn bình thường, CHỈ riêng ngưỡng Sanity <= -20 được bỏ.
        mortenax_immune = mortenax.bypasses_sanity_skill_lock(player, key_field="equip_key")
        if (
            PANIC_LOCKS_SKILLS
            and player["sanity"] <= -20
            and not is_corrosion_skill
            and not player.get("corroded")
            and bygone_phase is None
            and not angelica_masked
            and not ryoshu_immune
            and not mortenax_immune
        ):
            return {"ok": False, "reason": "panic"}

        if target_id not in self.enemies or self.enemies[target_id]["hp"] <= 0:
            return {"ok": False, "reason": "invalid_target"}

        cd_remaining = player["skill_cooldowns"].get(skill.name, 0)
        # 🩸🔥 Mortenax Blade — CHỦ ĐỘNG bỏ qua Cooldown Skill4 bằng 20 Huyết Hỏa, mirror
        # ĐÚNG battle.py::roll_skill(). ⚠️ BUGFIX: can_bypass_skill4_cooldown_with_bloodfire()/
        # spend_bloodfire_to_bypass_skill4_cooldown() (core/mortenax.py) TỪNG được viết
        # sẵn nhưng KHÔNG hề được gọi ở đâu trong CẢ 2 engine (dead code) — cơ chế "20
        # Huyết Hỏa dùng ngay dù đang Cooldown" hiển thị đúng ở `/id` nhưng KHÔNG BAO
        # GIỜ hoạt động thật. Chỉ CHECK (read-only) ở đây; khoản trừ THẬT được dời
        # xuống ngay TRƯỚC gate chi phí HP của Skill4 bên dưới — xem giải thích chi
        # tiết ở battle.py::roll_skill() (mirror y hệt lý do thứ tự).
        mortenax_skill4_bypass_eligible = (
            cd_remaining > 0 and player["equip_key"] == MORTENAX_KEY
            and skill.name == mortenax.SKILL4_NAME
            and mortenax.can_bypass_skill4_cooldown_with_bloodfire(player)
        )
        if cd_remaining > 0 and not mortenax_skill4_bypass_eligible:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        # ➡️ Follow-Up Coin — GATE ngay tại đây, TRƯỚC khi roll dmg, mirror CHÍNH XÁC vị
        # trí đã wiring ở battle.py::roll_skill() (sau check target/cooldown, trước dmg).
        # coin_types lấy sẵn ở đây (list, per-Dice), tái dùng cho Lucky Coin phía dưới,
        # không getattr() lại lần 2. skill_status cũng lấy sớm luôn ở đây (ensure_status
        # idempotent — trả về ĐÚNG 1 dict duy nhất cho `player`, gọi lại nhiều lần không
        # tạo state mới) để dùng chung cho cả gate này LẪN đoạn roll dmg Shin ngay bên dưới.
        coin_types = getattr(skill, "coin_types", None) or ["normal"] * skill.dice
        # 🕷️ Rodion — Sezionatura di Cervo khi Overheat: mọi Coin -> Unbreakable (Final Power +2 ở khối Rodion bên dưới).
        if (player["equip_key"] == rodion.RODION_KEY and skill.name == rodion.SKILL_CERVO
                and rodion.cervo_overheat_bonus(player)["all_unbreakable"]):
            coin_types = ["unbreakable"] * len(coin_types)
        skill_status = ensure_status(player)
        if any_is_follow_up(coin_types) and not has_follow_up(skill_status):
            return {"ok": False, "reason": "needs_follow_up", "skill": skill}

        # 🩸🔥 Mortenax Blade — Flame Charge/Skill4 tốn thêm HP (ưu tiên trừ Huyết Hỏa
        # trước) để thi triển — GATE Ở ĐÂY, NGAY SAU Follow-Up (gate cuối cùng còn có
        # thể fail trong hàm này), mirror ĐÚNG battle.py::roll_skill() để KHÔNG lỡ trừ
        # Huyết Hỏa/HP oan nếu 1 gate phía sau fail (mirror bug #2 đã vá ở EGO2). Chỉ
        # thật sự trừ vào player["hp"] ở khối commit cuối hàm (cùng chỗ skill_cooldowns
        # được commit) — biến `mortenax_hp_spend` giữ tuple (hp_to_deduct, bloodfire_used).
        # 🩸🔥 Mortenax Blade — commit THẬT SỰ khoản 20 Huyết Hỏa bypass (nếu đủ điều
        # kiện, xem mortenax_skill4_bypass_eligible ở gate Cooldown phía trên), mirror
        # ĐÚNG battle.py::roll_skill() — đặt NGAY TRƯỚC gate chi phí HP của Skill4 để 2
        # khoản trừ trên CÙNG kho Huyết Hỏa diễn ra đúng thứ tự.
        mortenax_skill4_bypassed = False
        if mortenax_skill4_bypass_eligible:
            if not mortenax.spend_bloodfire_to_bypass_skill4_cooldown(player):
                return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}
            mortenax_skill4_bypassed = True

        mortenax_hp_spend = None
        if player["equip_key"] == MORTENAX_KEY:
            mortenax_cost = mortenax.skill_hp_cost(skill.name)
            if mortenax_cost is not None:
                mortenax_hp_spend = mortenax.spend_bloodfire_for_skill_cost(player, mortenax_cost)
                if mortenax_hp_spend is None:
                    return {"ok": False, "reason": "not_enough_hp", "skill": skill}

        skill_shin_active = is_shin_active(skill_status)  # 👁️ Chụp lại TRƯỚC khi roll.

        # --- SKILL "LEARN" (Phase cuối The Black Silence) — copy dice đòn địch vừa dùng ---
        learn_copy = None
        # 🎯 GIỮ LẠI `skill_hits` (list[bool] theo ĐÚNG index Coin của lần roll dmg THẬT
        # SỰ vừa thực hiện) — dùng lại ở gain_poise() bên dưới để cộng Poise ĐÚNG theo
        # Coin thật sự Trúng (VD Ryōshū "Tripleslash": [1,2,2]/Coin), KHÔNG roll lại.
        if getattr(skill, "copy_clash", False):
            learn_copy = resolve_learn_clash_copy(player.get("last_enemy_action"))
            skill_hits = roll_coin_hits(learn_copy["dice"])
            dmg = sum(roll_with_shin(skill_status, learn_copy["dmg_min"], learn_copy["dmg_max"]) for _hit in skill_hits if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
            raw_skill_total = max(1, dmg)
            _act_min, _act_max = learn_copy["dmg_min"], learn_copy["dmg_max"]
            # 🪙 Skill "Learn" ROLL theo ĐÚNG số Dice đã copy từ đòn địch (learn_copy["dice"]),
            # có thể khác skill.dice gốc — re-normalize coin_types về ĐÚNG số Dice thật sự
            # được roll lần này (đệm/cắt qua normalize_coin_types(), giữ Coin đặc biệt ở
            # đuôi list), để Lucky/Unbreakable tính đúng theo số Coin THẬT đang dùng.
            coin_types = normalize_coin_types(coin_types, dice=learn_copy["dice"])
        else:
            # 🪙 Xu NGỬA/SẤP theo Sanity (thay Coin Hit 90%); Shin = toàn ngửa — mirror core/battle.py.
            skill_hits = [True] * skill.dice if is_shin_active(skill_status) else flip_coins(skill.dice, player.get("sanity", 0))
            _skill_prof = clash_bridge.make_profile(skill.name, skill.dice, skill.dmg_min, skill.dmg_max, coin_types)
            self._rien_apply_phase(player, skill.name, _skill_prof)
            dmg = _engine_attack_coins(
                _skill_prof, [(i, t, False) for i, t in enumerate(_skill_prof.coin_types)], 0, flips=skill_hits,
            )["total_damage"]
            raw_skill_total = max(1, dmg)
            _act_min, _act_max = skill.dmg_min, skill.dmg_max
        dmg = consume_power_bonus(skill_status, dmg)  # ⚡ Power: +10%/stack cho Skill KẾ TIẾP, tự reset về 0.
        dmg = round(dmg * damage_dealt_multiplier(skill_status))  # 🔺 Damage Up (lượt này)
        dmg, follow_up_triggered = self._apply_follow_up_bonus(player["equip_key"], skill.name, skill_status, dmg)  # 🔓 Follow-Up.
        dmg, poise_crit = roll_poise_crit(player, player["equip_key"], dmg)  # 🏹 Poise: % Nổ theo Stack HIỆN CÓ.
        # 🕸️ RYŌSHŪ — Afterimage Reverberation (xem ghi chú ở roll_attack()).
        if poise_crit:
            dmg = int(round(dmg * get_afterimage_reverberation_multiplier(player, player["equip_key"])))
        dmg, mang_crit = consume_mang_crit(skill_status, dmg)  # 望 Mang: x2 dmg, tiêu 1 stack nếu có.

        # 🩸🔥 Mortenax Blade — Flame Charge x3 dmg (bù rút HP để thi triển, xem
        # FLAME_CHARGE_DMG_MULTIPLIER) NHÂN vào dmg dice đã roll xong, TRƯỚC các bonus
        # flat/% id-riêng bên dưới (Ardor/Ryōshū...), mirror ĐÚNG battle.py::roll_skill().
        # "FACE ME" LUÔN ép dmg=0 — Skill khiêu khích thuần Karma, KHÔNG gây sát thương
        # thật dù data/identities.py đã khai 0-0 DMG sẵn (ép cứng ở đây để an toàn 100%
        # trước mọi bonus dmg flat/% khác có thể cộng thêm phía sau).
        if player["equip_key"] == MORTENAX_KEY:
            if skill.name == mortenax.FLAME_CHARGE_NAME:
                dmg *= mortenax.FLAME_CHARGE_DMG_MULTIPLIER
            elif skill.name == mortenax.FACE_ME_NAME:
                dmg = 0

        # Skill dùng lúc ĐANG Ăn Mòn (player["corroded"]) có 40% xác suất bị "mất kiểm
        # soát" lệch mục tiêu, đánh trúng 1 đồng đội SỐNG khác HOẶC 1 Quái SỐNG bất kỳ
        # THAY VÌ mục tiêu đã chọn — bảng xác suất RIÊNG cho Skill, không triệu hồi EGO
        # (xem _roll_corrosion_skill_outcome()). ĐẶT TRƯỚC khối Chí Tử bên dưới để
        # target_is_boss/fixed_dmg luôn tính trên ĐÚNG mục tiêu CUỐI CÙNG (phòng khi
        # "corroded" lại bật cùng lúc với bygone_phase trong tương lai).
        target_id, friendly_fire = self._roll_corrosion_skill_outcome(user_id, target_id)

        # 🕸️ RYŌSHŪ — "Slay the Heavens - Tiansha" KHÔNG còn dùng tay được qua /skill
        # (đã bị chặn cứng ngay đầu hàm này, dòng "ryoshu_locked" — Skill CHỈ tự động
        # kích hoạt qua Saikai, xem _maybe_ryoshu_saikai_evade_trigger()) — vì vậy nhánh
        # roll ally_pool CŨ ở đây (từ thời còn dùng tay được) đã là dead code, ĐÃ XOÁ.
        # `is_tiansha_strike` giữ nguyên default False (dùng ở player["action"] bên dưới,
        # đọc lại tại resolve_turn()) — Skill dùng tay không bao giờ là đòn Tiansha lệch
        # mục tiêu nữa nên luôn False ở đây.
        is_tiansha_strike = False

        # --- CHÍ TỬ (EXECUTE) + CHUỖI ĐỘT TỬ — chỉ Skill 1-9 "Image of the Bygone(s)" ---
        # (execute=True). Đè thẳng lên `dmg` để đoạn code có sẵn bên dưới
        # (player["hp"]/enemy["hp"] -= dmg ở resolve_turn) tự trừ đúng HIỆU ỨNG thật mà
        # không cần sửa thêm chỗ nào khác: đột tử thật (mob) = dmg = HP hiện tại của mob
        # (trừ xong về đúng 0); lên Boss = dmg CỐ ĐỊNH 50% Max HP.
        execute_result = None
        if getattr(skill, "execute", False) and target_id in self.enemies:
            target_is_boss = (self.floor % 5 == 0) and target_id == 1
            unlocked_skills = get_unlocked_execute_skills(bygone_phase) if bygone_phase in PHASE_ORDER else []
            execute_result = resolve_execute_skill_use(skill.name, unlocked_skills, target_is_boss)
            # ⚠️ Riêng Pulsation: khi chuỗi Chí Tử TRÚNG, khoá CẢ 3 Skill 5 CD (thay vì
            # EXECUTE_CHAIN_COOLDOWN=2 mặc định dùng chung cho Aspiration/Fervent Beats) —
            # theo yêu cầu riêng cho Phase này. Trượt Chí Tử (60%) KHÔNG bị ảnh hưởng —
            # cooldown_all=0 lúc đó (nhánh "executed" ở dưới không chạy), 3 Skill vẫn giữ
            # nguyên 0 CD như khai báo gốc trong data/black_silence_bygone_phases.py.
            if execute_result["executed"] and bygone_phase == "pulsation":
                execute_result["cooldown_all"] = PULSATION_CHAIN_COOLDOWN
            # Gắn thêm tên mục tiêu + target_is_boss NGAY TẠI ĐÂY (khi self.enemies[target_id]
            # còn chắc chắn đúng mục tiêu) để resolve_turn()/Cog build log + embed "Chí Tử" mà
            # không cần dò lại target_id (có thể đổi mục tiêu ở resolve_turn nếu quái gốc chết
            # trước khi lượt được resolve) — 2 field thuần hiển thị, KHÔNG ảnh hưởng RNG.
            # LƯU Ý: sát thương THẬT của "chain_hits" (đột tử quái khác / dmg thường
            # dồn thêm lên Boss) KHÔNG được áp dụng ở đây — phải đợi tới resolve_turn()
            # (xử lý NGAY SAU khi hp_before được chụp) để những quái bị Chuỗi Đột Tử
            # giết vẫn được tính là "vừa chết ĐÚNG lượt này" (newly_dead_enemies) thay
            # vì đã chết từ trước lúc resolve_turn() kịp chụp hp_before.
            execute_result["target_name"] = self.enemies[target_id]["name"]
            execute_result["target_is_boss"] = target_is_boss
            if execute_result["executed"]:
                fixed_dmg = execute_damage_against(target_is_boss, self.enemies[target_id]["max_hp"])
                dmg = self.enemies[target_id]["hp"] if fixed_dmg is None else fixed_dmg
                if execute_result["cooldown_all"]:
                    for s in unlocked_skills:
                        player["skill_cooldowns"][s["name"]] = execute_result["cooldown_all"]
                # Trượt (60%) -> KHÔNG làm gì, giữ nguyên 0 CD (mặc định của mọi skill
                # Bygone — cooldown khai báo sẵn = 0 trong data/black_silence_bygone_phases.py).

        ardor_result = None
        if is_corrosion_skill and player["equip_key"] == "ardor blossom" and target_id in self.enemies:
            target_status = ensure_status(self.enemies[target_id])
            ardor_result = resolve_ardor_blossom_star(player, target_status)
            dmg += ardor_result["dmg_bonus"]

        # =========================================================
        # 🕸️ RYŌSHŪ (Blade of the House of Spiders) — 6 wiring gắn NGAY TẠI ĐÂY (cùng
        # vị trí "id cụ thể xử lý riêng trên dmg", mirror hệt khối Ardor Blossom Star
        # ngay phía trên) — target_id đã CHỐT (sau corrosion outcome).
        # =========================================================
        ryoshu_poise_overflow = None
        if player["equip_key"] == "ryoshu blade":
            # 1) Entanglement — +5%/stack dmg CHO ĐÚNG Skill "Rend Space" (khớp field
            #    "dmg_percent_per_stack" khai báo ở egos.py::EGO_DB["ryoshu blade"]
            #    ["entanglement"], entanglement_dmg_bonus() trả 1.0 nếu không sở hữu).
            # ⚠️ MỚI — "Rend Space - Echoshear" (nâng cấp CÙNG SLOT) hưởng ĐÚNG hiệu ứng
            # Entanglement bonus như "Rend Space" gốc.
            if skill.name in (RYOSHU_S3_2_NAME, RYOSHU_S3_2B_ECHOSHEAR_NAME):
                dmg = int(round(dmg * entanglement_dmg_bonus(player, player["equip_key"])))

            # 🕸️🕷️ HOUSE OF SPIDERS — buff +10% dmg VĨNH VIỄN cho MỌI Skill sau khi
            # Rien (đồng đội HoS) tử trận cùng đội hình (xem core/house_of_spiders.py::
            # apply_hos_ally_death()). Trả 1.0 an toàn nếu chưa kích hoạt.
            dmg = int(round(dmg * hos_dmg_multiplier(player)))
            # 🕷️ Saikai - The Thumb: +10% dmg lên mục tiêu có Shield (sau khi Rodion tử trận).
            if target_id in self.enemies:
                dmg = int(round(dmg * hos_shield_dmg_multiplier(
                    player, rodion.read_status_amount(ensure_status(self.enemies[target_id]), "shield") > 0)))

            # 5) Entanglement cap + 7) Shin (心) — ⚠️ SỬA LẠI (mirror core/battle.py):
            #    "Rend Space - String Connection" (S3-3) giờ KHÔNG CÒN dùng tay được nữa
            #    (roll_skill() đã chặn ngay từ đầu với reason "ryoshu_locked" — xem khối
            #    "DIHUI STAR'S BLADE" ở đầu file), nên raise_entanglement_cap()/
            #    apply_shin() KHÔNG còn nằm ở đây (nhánh cũ "if skill.name ==
            #    'Rend Space - String Connection'" giờ không bao giờ chạy tới) — 2 hàm
            #    đó đã dời hẳn sang _maybe_ryoshu_dihui_auto_trigger(), gọi ĐÚNG lúc S3-3
            #    tự động kích hoạt cuối lượt, permanent=True -> Shin vĩnh viễn tới hết trận.

            if target_id in self.enemies:
                target_status_ryoshu = ensure_status(self.enemies[target_id])
                # 2) Bladetrail [Afterimage] — "Tripleslash" trúng đích -> gắn debuff
                #    +1%dmg Slash nhận/10 stack lên mục tiêu (trần 100 stack). Việc NHÂN
                #    hệ số này vào dmg thật (cho BẤT KỲ ai gây Slash lên mục tiêu, không
                #    riêng Ryōshū) được wire ở resolve_turn() — xem khối "enemy_frag".
                # ⚠️ MỚI — "Tripleslash - Echoshear" (nâng cấp CÙNG SLOT) hưởng ĐÚNG hiệu
                # ứng Bladetrail + DSB như "Tripleslash" gốc.
                if skill.name in ("Tripleslash", RYOSHU_S2_2_ECHOSHEAR_NAME):
                    inflict_bladetrail(target_status_ryoshu, amount=10)
                    # +10 DSB TRÊN CHÍNH player — tài nguyên RIÊNG, KHÁC stack Bladetrail
                    # vừa gắn lên Quái ở dòng trên (xem khối "DIHUI STAR'S BLADE" đầu file).
                    gain_dsb_with_araya(player, 10)
                # 3) Phantom Trace — "Inevitable Termination" trúng đích -> gắn cờ,
                #    tiêu thụ ở ĐÒN THƯỜNG (roll_attack) kế tiếp của chính Ryōshū.
                if skill.name == "Inevitable Termination":
                    apply_phantom_trace(target_status_ryoshu)

            # 4) Poise Overflow + 6) Entangled Life — CHỈ áp dụng cho Skill Ăn Mòn thật
            #    "Great Trichiliocosm (Ăn Mòn)" (is_corrosion_skill=True khi
            #    player["corroded"] và đang dùng skill Ăn Mòn). Entangled Life TIÊU
            #    trước (nhân dmg gốc, giống "[Coin Start]" thật diễn ra trước
            #    "[Before Attack]" của Poise Overflow), rồi mới TÍCH stack mới cho lần
            #    dùng EGO/Skill Ăn Mòn KẾ TIẾP (khớp thật "[Attack End] Gain 33
            #    Entangled Life"). 2 hàm gain_entangled_life()/
            #    consume_entangled_life_multiplier() CHƯA TỪNG tồn tại trước bản này.
            #    apply_corrosion_poise_overflow() tiêu Poise DƯ quá ngưỡng, tự hồi HP +
            #    cộng thêm dmg% NGAY TRONG hàm (tự trừ player["poise"] và cộng thẳng
            #    player["hp"], KHÔNG cần code thêm ở đây để hồi máu).
            if is_corrosion_skill:
                dmg = int(round(dmg * consume_entangled_life_multiplier(player, player["equip_key"])))
                gain_entangled_life(player, player["equip_key"])
                consumed, heal, dmg_mult = apply_corrosion_poise_overflow(player, player["equip_key"])
                if consumed > 0:
                    dmg = int(round(dmg * dmg_mult))
                    ryoshu_poise_overflow = {"consumed": consumed, "heal": heal}

        hardblood_variant = get_hardblood_variant(player["equip_key"], skill.name, player.get("hardblood", 0))
        display_skill_name = skill.name
        hardblood_image_url = ""
        if hardblood_variant:
            dmg += hardblood_variant["dmg_bonus"]
            display_skill_name = hardblood_variant["name"]
            hardblood_image_url = hardblood_variant["image_url"]

        bloodied_hand_stage = get_bloodied_hand_stage(player["equip_key"], player["hp"], player["max_hp"])
        bloodied_hand_image_url = ""
        if has_bloodied_hand(player["equip_key"]) and bloodied_hand_stage > 1:
            dmg += get_bloodied_hand_dmg_bonus(player["equip_key"], bloodied_hand_stage)
            bloodied_hand_image_url = get_bloodied_hand_skill_image(player["equip_key"], bloodied_hand_stage, skill.name)

        # 🍀 Lucky Coin — MỖI Coin Lucky trong Skill tự roll ĐỘC LẬP 5%, mỗi lần trúng
        # nhân dồn thêm x5 (SAU khi mọi bonus khác — Shin/Power/Follow-Up/Poise/Mang/
        # Hardblood/Bloodied Hand/Ardor/Chí Tử — đã cộng dồn hết vào `dmg`, khớp CHÍNH
        # XÁC vị trí đã wiring ở battle.py::roll_skill()).
        # (coin_types đã lấy sẵn/chuẩn hoá ở trên, tái dùng luôn.)
        dmg, lucky_triggered = roll_lucky_damage_multi(dmg, coin_types)

        # ⚠️ Nếu Skill này vừa Chí Tử (execute_result["executed"]), `dmg` ở trên đã bị ĐÈ
        # THẲNG thành sát thương cố định (xem khối "CHÍ TỬ" phía trên) — không còn phản
        # ánh đúng con số Shin roll ra nữa. Trigger Shin trong trường hợp hiếm này vẫn cứ
        # hiện (Shin THẬT SỰ có active lúc roll), chỉ là số dmg đi kèm là dmg Chí Tử cuối
        # cùng chứ không phải dmg gốc — chấp nhận được vì đây là cơ chế Boss-only hiếm gặp.
        self._record_coin_trigger(player, display_skill_name, skill_shin_active, mang_crit, dmg, poise_crit)

        _buff_mult = (dmg / raw_skill_total) if dmg > 0 else 0.0
        player["action"] = {
            "type": "skill", "value": dmg, "skill_name": display_skill_name, "target_id": target_id,
            "dmg_min": _act_min, "dmg_max": _act_max, "buff_mult": _buff_mult,
            "is_corrosion_skill": is_corrosion_skill,
            "friendly_fire": friendly_fire,
            # 🕸️ RYŌSHŪ — True CHỈ khi "Slay the Heavens - Tiansha" vừa lệch sang đồng
            # đội (xem RYOSHU_TIANSHA_ALLY_CHANCE) — dùng ở resolve_turn() để hiện đúng
            # message "Unopposed Attack cố ý" thay vì "MẤT KIỂM SOÁT" (Ăn Mòn).
            "is_tiansha_strike": is_tiansha_strike,
            "hardblood_image_url": hardblood_image_url,
            "bloodied_hand_stage": bloodied_hand_stage,
            "bloodied_hand_image_url": bloodied_hand_image_url,
            # Bygone-phase (The Black Silence) — None với mọi Skill khác.
            "execute_result": execute_result,
            "learn_copy": learn_copy,
            # Ảnh thẻ bài gốc của Skill 1-10 (xem _dict_skill_to_engine) — "" (falsy) với
            # mọi Skill thường khác, để _skill_image() tự rơi về get_skill_image() như cũ.
            "skill_image_url": getattr(skill, "image_url", ""),
            "mang_crit": mang_crit,
            "poise_crit": poise_crit,
            "follow_up_triggered": follow_up_triggered,
            "coin_types": coin_types,
            # 🛡️ Số Coin (Dice) THẬT SỰ được roll cho đòn này — lấy từ learn_copy nếu
            # đang dùng Skill "Learn" (copy dice đối thủ), ngược lại là skill.dice bình
            # thường. `coin_types` ở trên đã re-normalize khớp đúng số Coin này. Dùng ở
            # resolve_clash_loss_damage_multi() khi thua Clash: MỖI Coin Unbreakable
            # ép Power về 1 (khớp cơ chế thật), KHÔNG còn tính theo % của `value` cũ.
            "dice": (learn_copy["dice"] if learn_copy is not None else skill.dice),
            "lucky_triggered": lucky_triggered,
            # 🕸️ RYŌSHŪ — None với mọi Skill khác/id khác, xem khối wiring phía trên.
            "ryoshu_poise_overflow": ryoshu_poise_overflow,
        }
        if skill.cooldown > 0 and not mortenax_skill4_bypassed:
            player["skill_cooldowns"][skill.name] = skill.cooldown
        if self._is_don_skill(player, skill.name) and isinstance(player.get("action"), dict):
            player["action"]["_don_marked"] = don_state.consume_mark(player, skill.name)   # 🌸 Mark theo ô Dashboard của lần dùng này
        if self._is_sword_skill(player, skill.name) and isinstance(player.get("action"), dict):
            self._sword_on_use(player, skill.name)   # 🗡️ [On Use]: tiêu Deep Tears, trừ SP, Power Up/Damage Up/Clash Power Up
        if self._is_qoh_skill(player, skill.name) and isinstance(player.get("action"), dict):
            self._qoh_on_use(player, skill.name)   # 💗 [On Use]: tiêu/cộng Love/Hate Count, Hysteria, trừ SP
        elif isinstance(player.get("action"), dict):
            self._qoh_support_hook(player)   # 💗 Support Passive của QoH (đồng đội dùng skill đánh)
        if self._is_player_rien(player):   # 🕷️ Rien người chơi: +1 Procuration [Hermes] / dùng Furioso thì về 0
            rien_state.note_player_skill(player, skill.name)

        # Learn thắng Clash + trúng đòn -> đổi CD hiện tại của đòn địch vừa copy. Quái
        # trong engine CHỈ có đúng 1 khái niệm "Cooldown" thật là clash_cooldown (Attack
        # thường không hồi chiêu gì cả) -> nếu Learn copy từ 1 đòn Clash của quái, đổi
        # thẳng clash_cooldown của nó thành số random 0-9; copy từ Attack thường thì bỏ
        # qua phần đổi CD (không có gì để đổi), Learn vẫn gây dmg/đọ Clash bình thường.
        last_action = player.get("last_enemy_action")
        if (learn_copy is not None and dmg > 0 and target_id in self.enemies
                and last_action and last_action.get("action_type") == "clash"):
            self.enemies[target_id]["clash_cooldown"] = learn_clash_win_effect()
        # 🕷️ RODION — hệ số dmg + tiêu Acceleration Round (xem core/rodion.py). Đặt TRƯỚC
        # gain_poise() để Poise của Skill này tính trên cùng 1 lần dùng.
        if player["equip_key"] == rodion.RODION_KEY and skill.name in rodion.BASE_SKILLS and target_id in self.enemies:
            rodion.begin_skill(player, skill.name)
            _rod_target = self.enemies[target_id]
            player["rodion_last_target"] = target_id  # Game Target lượt sau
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
                _rod_poise = rodion.spend_acceleration_round(player, 2)[1]   # Coin 1 + Coin 2 mỗi Coin tiêu 1 Round
            elif skill.name == rodion.SKILL_ELEFANTE:
                rodion.lose_eye(player, 10)                       # [Before Attack] mất tới 10 Eye (1 lần/lượt)
                _rod_poise = rodion.elefante_plan(player)["poise"]
            elif skill.name == rodion.SKILL_DISPOSAL:
                _rod_mult *= rodion.disposal_dmg_multiplier(_rod_target)
                _rod_plan = rodion.disposal_plan(player)
                _rod_mult *= _rod_plan["dmg_mult"]
                _rod_poise = _rod_plan["poise"]
                player["rodion_disposal_ready"] = False           # dùng xong -> rời Dashboard
            rodion.add_poise(player, _rod_poise, _rod_poise_cfg(player["equip_key"]).get("max_stack", _ROD_POISE_MAX))
            dmg = int(round(dmg * _rod_mult))
        gain_hardblood(player, player["equip_key"])
        gain_poise(player, player["equip_key"], skill_name=skill.name, hits=skill_hits)  # 🎯 Poise theo Coin thật sự trúng (nếu id có khai báo).

        # 🩸🔥 Mortenax Blade — COMMIT chi phí HP đã gate ở trên (Huyết Hỏa/HP thật) +
        # tự cộng Karma cho 2 Skill Phase 2 gõ tay ("A Rain of Blades Seals Fate"/
        # "FACE ME") — ĐẶT SAU MỌI GATE có thể return sớm trong hàm này (không còn
        # nhánh nào phía sau có thể fail nữa), mirror ĐÚNG vị trí commit ở battle.py.
        if mortenax_hp_spend is not None:
            player["hp"] -= mortenax_hp_spend[0]
            # 🩸 HP THẬT SỰ mất để trả phí Skill (Flame Charge/Skill4) cũng phải tính
            # vào Huyết Hỏa, ĐÚNG spec "mỗi hp đã mất sẽ tăng thêm 1 tầng Huyết Hỏa" —
            # mirror ĐÚNG bản vá ở battle.py::roll_skill(). Phần đã trả bằng Huyết Hỏa
            # (mortenax_hp_spend[1]) KHÔNG tính, vì đó không phải "mất máu" thật.
            mortenax.add_bloodfire(player, mortenax_hp_spend[0], key_field="equip_key")
        if player["equip_key"] == MORTENAX_KEY:
            if skill.name == mortenax.SKILL4_NAME:
                mortenax.gain_karma_on_skill4_use(player, key_field="equip_key")
            elif skill.name == mortenax.FACE_ME_NAME:
                mortenax.activate_face_me(player, key_field="equip_key")
            elif skill.name == mortenax.FLAME_CHARGE_NAME:
                mortenax.gain_karma_on_flame_charge_use(player, key_field="equip_key")
                # 🩸 BUGFIX (28/08/2026): mirror ĐÚNG bản vá ở core/battle.py::roll_skill()
                # — thiếu gọi drain_flame_charge_sanity(), khiến Flame Charge trong Dungeon
                # KHÔNG hề trừ 10 Tinh Thần theo spec dù UI vẫn hiển thị đúng số hiện có.
                mortenax.drain_flame_charge_sanity(player, key_field="equip_key")
            elif skill.name == mortenax.BLOOD_FEAST_NAME:
                mortenax.apply_blood_feast_effect(player, dmg, key_field="equip_key")

        # 🕸️ RYŌSHŪ — vừa dùng ĐÚNG lượt "Rend Space" (S3-2) mở khoá tạm thời -> tiêu
        # ngay cơ hội này, khoá lại bình thường (mirror ĐÚNG core/battle.py::roll_skill()).
        if player["equip_key"] == RYOSHU_BLADE_KEY and skill.name == RYOSHU_S3_2_NAME:
            player["ryoshu_rend_unlocked"] = False

        if player.get("ego_awakened") and get_manifest_skill_effect(player["equip_key"]) == "block_crush":
            m_skill = get_manifest_skill(player["equip_key"])
            if m_skill is not None and skill.name == m_skill.name and target_id in self.enemies:
                self.enemies[target_id]["block_debuff_stacks"] = self.enemies[target_id].get("block_debuff_stacks", 0) + 1

        return {
            "ok": True, "skill": skill, "damage": dmg, "ardor": ardor_result,
            "hardblood_variant": hardblood_variant, "display_skill_name": display_skill_name,
            "bloodied_hand_stage": bloodied_hand_stage,
            "bloodied_hand_dmg_bonus": get_bloodied_hand_dmg_bonus(player["equip_key"], bloodied_hand_stage),
            "friendly_fire": friendly_fire,
            "target_id": target_id,
            "poise_crit": poise_crit,
            "execute_result": execute_result,
            "learn_copy": learn_copy,
            "follow_up_triggered": follow_up_triggered,
            "coin_types": coin_types,
            "lucky_triggered": lucky_triggered,
            "ryoshu_poise_overflow": ryoshu_poise_overflow,
        }

    def _resolve_manifest_counter(self, defender_id, attacker: dict, incoming_type, logs) -> dict:
        defender = self.players[defender_id]
        key = defender["equip_key"]
        d_name, a_name = defender["name"], attacker["name"]

        if key == "heishou pack mao branch adept - faust":
            if incoming_type in ("attack", "clash") and random.random() < HEISHOU_MANIFEST_EVADE_CHANCE:
                logs.append(f"💨 **{d_name}** đang Manifest **Trảm Phong Tật Ảnh**, lướt gió né trọn vẹn đòn của **{a_name}**!")
                return {"dodged": True, "counter_dmg": 0, "image_url": defender["identity"].evade_image_url}
            base = sum(random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False))) for _hit in roll_coin_hits(defender.get("dice", 1)) if _hit)  # 🎯 Coin Hit 90%.
            counter_dmg = int(base * HEISHOU_MANIFEST_COUNTER_BONUS)
            logs.append(f"🌌 **{d_name}** dùng tốc độ cực hạn phản kích **{a_name}**, gây **{counter_dmg}** sát thương!")
            return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

        if key == "butler":
            counter_dmg = sum(random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False))) for _hit in roll_coin_hits(defender.get("dice", 1)) if _hit)  # 🎯 Coin Hit 90%.
            heal = round(counter_dmg * BUTLER_MANIFEST_LIFESTEAL)
            defender["hp"] = min(defender["max_hp"], defender["hp"] + heal)
            logs.append(f"🌌 **{d_name}** Manifest **Bữa Tiệc Máu**, phản **{counter_dmg}** sát thương lên **{a_name}** và hồi lại **{heal}** HP!")
            return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

        if key == "contempt awe":
            counter_dmg = sum(random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False))) for _hit in roll_coin_hits(defender.get("dice", 1)) if _hit)  # 🎯 Coin Hit 90%.
            attacker["block_debuff_stacks"] = attacker.get("block_debuff_stacks", 0) + 1
            logs.append(f"🌌 **{d_name}** Manifest **Cái Nhìn Khinh Miệt**, phản **{counter_dmg}** sát thương và NGHIỀN Ý CHÍ **{a_name}** (Block kế tiếp giảm 30%)!")
            return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

        counter_dmg = sum(random.randint(*get_atk_range(defender["identity"], ranged=defender.get("ranged_form", False))) for _hit in roll_coin_hits(defender.get("dice", 1)) if _hit)  # 🎯 Coin Hit 90%.
        logs.append(f"🌌 **{d_name}** đang Manifest E.G.O, tự động COUNTER đòn của **{a_name}** và phản lại **{counter_dmg}** sát thương!")
        return {"dodged": False, "counter_dmg": counter_dmg, "image_url": defender["identity"].block_image_url}

    def get_ego_type(self, user_id: int) -> str:
        key = self.players[user_id]["equip_key"]
        return get_ego_skill(key).get("type", "sử dụng")

    def set_ego_awaken(self, user_id: int) -> dict:
        player = self.players[user_id]
        if player["ego_turns_remaining"] > 0:
            player["action"] = {"type": "ego_awaken", "value": None}
            return {"activated": False, "already_active": True, "not_enough_hp": False,
                    "turns_remaining": player["ego_turns_remaining"], "hp_cost": 0}

        hp_cost = max(1, round(player["max_hp"] * EGO_AWAKEN_HP_COST_PERCENT))
        if player["hp"] <= hp_cost:
            return {"activated": False, "already_active": False, "not_enough_hp": True,
                    "turns_remaining": 0, "hp_cost": hp_cost}

        player["hp"] -= hp_cost
        player["ego_awakened"] = True
        player["ego_turns_remaining"] = EGO_AWAKEN_DURATION
        player["action"] = {"type": "ego_awaken", "value": None}
        return {"activated": True, "already_active": False, "not_enough_hp": False,
                "turns_remaining": EGO_AWAKEN_DURATION, "hp_cost": hp_cost}

    def roll_ego(self, user_id: int, target_id: int = 1):
        player = self.players[user_id]

        if player["equip_key"] == ANGELICA_KEY:
            return self._roll_ego_angelica(user_id)

        if player["equip_key"] == MORTENAX_KEY:
            # 🩸🔥 Mortenax Blade — KHÔNG dùng logic Sanity<0 mặc định bên dưới: EGO 1
            # "Fornax Ex Corpore" (biến hình) có điều kiện CỨNG riêng (Sanity==-45 và
            # hp<250), EGO 2 "Tenax Per Ignem" chỉ dùng được khi ĐANG biến hình. Xem
            # core/mortenax.py + _roll_ego_mortenax() bên dưới.
            return self._roll_ego_mortenax(user_id, target_id)

        if self._is_player_qoh(player):   # 💗 QoH: E.G.O 2 dạng (Awakening / Corrosion), xem _roll_ego_qoh()
            return self._roll_ego_qoh(user_id, target_id)

        if player.get("corroded"):
            return {"ok": False, "reason": "corroded"}

        cd_remaining = player.get("ego_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        ego = get_ego_skill(player["equip_key"])
        
        is_corrosion = player["sanity"] < 0
        player["sanity"] = max(-45, player["sanity"] - ego["cost"])
        player["ego_cooldown"] = EGO_BURST_COOLDOWN
        
        dmg = sum(random.randint(ego["min"], ego["max"]) for _hit in roll_coin_hits(ego["dice"]) if _hit)  # 🎯 Coin Hit 90%.
        
        if is_corrosion:
            dmg = int(dmg * EGO_CORROSION_MULTIPLIER)
            new_max_hp = get_corrosion_max_hp(player["equip_key"], player["max_hp"])
            hp_gain = new_max_hp - player["max_hp"]
            player["max_hp"] = new_max_hp
            player["hp"] = min(new_max_hp, player["hp"] + hp_gain)
            # ⚠️ FIX: bản cũ set player["corroded"]=True VÔ ĐIỀU KIỆN mỗi khi is_corrosion=True,
            # khiến CẢ NHỮNG Identity KHÔNG có Skill Ăn Mòn riêng (VD Shi Faust — egos.py không
            # khai báo "corrosion_skill"/"corrosion_skills") cũng bị khoá /ego VĨNH VIỄN oan, dù
            # không có Skill Ăn Mòn nào để chuyển sang thay thế. Đã thêm đúng điều kiện
            # has_corrosion_status() giống hệt core/battle.py (PvP) để đồng bộ 2 bản: CHỈ khoá
            # vĩnh viễn nếu Identity thực sự sở hữu Skill Ăn Mòn riêng (VD Ardor Blossom, The
            # Black Silence); các id khác (Shi Faust, Solemn Lament, Talisman, Priest, Sancho,
            # Rien...) vẫn dùng lại được /ego bình thường ở lượt sau dù Sanity đang âm.
            # ⚠️ RYŌSHŪ (Blade of the House of Spiders) — CỐ Ý LOẠI TRỪ khỏi khoá vĩnh viễn dù
            # egos.py có khai báo "corrosion_skill" cho id này (Great Trichiliocosm (Ăn Mòn)) —
            # theo yêu cầu, Ryōshū HoS vẫn nhận trọn bonus dmg x1.5 + HP Ăn Mòn mỗi lần dùng
            # /ego lúc Sanity âm, nhưng KHÔNG bao giờ bị khoá /ego vĩnh viễn (vẫn dùng lại được
            # /ego bình thường ở lượt sau trong Dungeon, giống Solemn Lament/Talisman/Priest/
            # Sancho/Rien) — đồng bộ đúng thay đổi tương ứng ở core/battle.py (PvP).
            if has_corrosion_status(player["equip_key"]) and player["equip_key"] != RYOSHU_BLADE_KEY:
                player["corroded"] = True

            # 🌀☣️ RYŌSHŪ (HoS) — cờ RIÊNG cho phần HIỂN THỊ (Idle/Attack/Focus/Clash/
            # Evade/Block đổi hẳn sang bộ ảnh Ăn Mòn — xem _attack_image()/_evade_image()/
            # _block_image() bên dưới + data/assets.py), ĐỘC LẬP với player["corroded"]
            # (Ryōshū bị loại trừ khỏi cờ đó ngay phía trên) — MỘT KHI ĐÃ BẬT thì KHÔNG
            # BAO GIỜ tắt lại (kể cả Sanity sau đó hồi dương), đồng bộ core/battle.py.
            if player["equip_key"] == RYOSHU_BLADE_KEY:
                player["ryoshu_corroded_visual"] = True
            # KHÔI PHỤC lại bản cũ: lúc kích hoạt Ăn Mòn (mất kiểm soát), mục tiêu random
            # ĐỀU giữa TOÀN BỘ đồng đội còn sống (trừ chính người dùng /ego) LẪN quái còn
            # sống — đúng 1/(số đồng đội sống + số quái sống), không loại đồng đội ra nữa.
            possible_targets = (
                [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
                + [eid for eid, e in self.enemies.items() if e["hp"] > 0]
            )
            if possible_targets: target_id = random.choice(possible_targets)
        elif player["equip_key"] == RYOSHU_BLADE_KEY:
            # 🌀 Thức Tỉnh bình thường (Sanity >= 0 lúc dùng /ego) — đổi Idle + Attack/
            # Focus/Clash sang bộ ảnh Thức Tỉnh, giữ tới hết trận (trừ khi sau đó Ăn Mòn
            # ghi đè ở nhánh trên) — Evade/Block KHÔNG đổi theo yêu cầu.
            player["ryoshu_awakened"] = True

        # 🕸️ RYŌSHŪ — Entangled Life [羅生]: TIÊU SẠCH stack tích luỹ từ lần dùng /ego
        # TRƯỚC ĐÓ để nhân thêm dmg% cho phát EGO NÀY (nhân dmg gốc — TRƯỚC khi cộng
        # Poise bonus phẳng ngay dưới đây, giống thứ tự "[Coin Start]" thật diễn ra
        # trước phần dmg phẳng), rồi TÍCH stack MỚI (33) cho lần dùng /ego KẾ TIẾP —
        # khớp thật "[Attack End] Gain 33 Entangled Life". No-op cho mọi Identity khác.
        dmg = int(round(dmg * consume_entangled_life_multiplier(player, player["equip_key"])))
        gain_entangled_life(player, player["equip_key"])

        # Poise (Shi Faust): XẢ HẾT toàn bộ Poise đang có thành dmg bonus cho EGO, cộng
        # SAU khi đã nhân hệ số Ăn Mòn (nếu có) — khoản dmg từ Poise LUÔN cộng phẳng,
        # không bị nhân thêm lần nữa.
        poise_bonus = consume_poise_for_ego(player, player["equip_key"])
        dmg += poise_bonus

        # ⚠️ FIX ảnh EGO Ăn Mòn của Ryōshū — xem giải thích đầy đủ ở battle.py::roll_ego()
        # (cùng bug, cùng fix): "image_url" top-level của Ryōshū LÀ ảnh Thức Tỉnh/bình
        # thường, ảnh Ăn Mòn thật nằm lồng trong ego["corrosion_skill"]["image_url"] —
        # KHÁC quy ước Ardor Blossom/Black Silence (image_url top-level = ảnh Ăn Mòn).
        if is_corrosion and player["equip_key"] == RYOSHU_BLADE_KEY:
            ego_display_image = get_corrosion_skill_image(player["equip_key"]) or ego.get("image_url")
        else:
            ego_display_image = ego.get("image_url") if is_corrosion else ego.get("image_url_normal", ego.get("image_url"))

        player["action"] = {
            "type": "ego", 
            "value": dmg, 
            "ego_name": ego["name"], 
            "target_id": target_id, 
            "is_corrosion": is_corrosion,
            "ego_type": ego.get("type", "sử dụng"),
            "ego_image_url": ego_display_image,
            # 🎲 FIX — action "ego" trước đây KHÔNG lưu "dice" (khác "skill" luôn có
            # skill.dice, xem chỗ khác trong hàm này), khiến clash_dice_a/b ở khối
            # is_clashing fallback SAI về dice cơ bản của Identity thay vì đúng
            # ego["dice"] thật (VD Black Silence Distortion chỉ 1 Dice thật). Giờ EGO
            # Ăn Mòn (is_corrosion) đã Unclashable nên field này không còn ảnh hưởng
            # tới nhánh đó, nhưng EGO Thức Tỉnh bình thường (Sanity >= 0) vẫn Clash
            # được như cũ — cần đúng số Dice thật để so công bằng.
            "dice": ego.get("dice", 1),
        }
        gain_hardblood(player, player["equip_key"])

        return {
            "ok": True, 
            "damage": dmg, 
            "is_corrosion": is_corrosion, 
            "target": target_id, 
            "ego_name": ego["name"],
            "ego_type": ego.get("type", "sử dụng"),
            "poise_bonus": poise_bonus,
            "ego_dice": ego.get("dice", 1),
            "ego_min": ego.get("min", 0),
            "ego_max": ego.get("max", 0),
            "ego_desc": ego.get("desc", ""),
            "char_name": player["identity"].name,
            "image_url": ego_display_image
        }

    def _roll_ego_angelica(self, user_id: int) -> dict:
        """/ego của Angelica trong Dungeon (BETA) — cùng logic 3 nhánh với bản PvP
        (core/battle.py::_roll_ego_angelica), khác biệt DUY NHẤT: khi tung Waltz in
        White (nhánh Sanity < 0), mục tiêu random giữa TOÀN BỘ đồng đội sống khác +
        quái sống, TÁI SỬ DỤNG đúng logic random target đã có sẵn ở nhánh is_corrosion
        chung phía trên (roll_ego()), thay vì luôn nhắm đúng 1 đối thủ như PvP."""
        player = self.players[user_id]
        ego = get_ego_skill(ANGELICA_KEY)

        if player.get("masked"):
            # --- NHÁNH 3: Gỡ Mặt Nạ (bất kỳ Sanity) ---
            cd_remaining = player.get("ego_cooldown", 0)
            if cd_remaining > 0:
                return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

            base_max_hp = get_max_hp(player["identity"])
            player["masked"] = False
            # Model 'lớp đệm' (overshield) — xem core/models.py::apply_angelica_unmask().
            # Phần HP vượt base_max_hp lúc đang đeo Mặt Nạ được lưu lại làm đệm cho lần
            # Đeo Mặt Nạ TIẾP THEO, thay vì mất trắng hay bị ép về % nào đó.
            apply_angelica_unmask(player, base_max_hp)
            player["ego_cooldown"] = ANGELICA_MASK_COOLDOWN
            player["action"] = {
                "type": "ego", "value": 0, "ego_name": "Gỡ Mặt Nạ", "target_id": None,
                "is_corrosion": False, "ego_type": ego.get("type", "Distort"),
                "ego_image_url": player["identity"].image_url,
            }
            return {
                "ok": True, "damage": 0, "angelica_branch": "unmask", "target": None,
                "ego_name": "Gỡ Mặt Nạ", "is_corrosion": False,
                "char_name": player["identity"].name,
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
                # Những lần Đeo Mặt Nạ SAU (đã từng Gỡ ra rồi Đeo lại) -> khôi phục lại
                # ĐÚNG lớp đệm đã lưu ở lần Gỡ Mặt Nạ gần nhất — xem
                # core/models.py::apply_angelica_remask(). Không hứng thêm đòn nào ở
                # giữa 2 lần Gỡ/Đeo thì HP sẽ về ĐÚNG con số đã có lúc ego lần trước,
                # không đứng yên ở mức thấp như trước đây, cũng không lời máu qua %.
                apply_angelica_remask(player, new_max_hp)
            player["action"] = {
                "type": "ego", "value": 0, "ego_name": "Đeo Mặt Nạ", "target_id": None,
                "is_corrosion": False, "ego_type": ego.get("type", "Distort"),
                "ego_image_url": ego.get("image_url_normal", ego.get("image_url")),
            }
            return {
                "ok": True, "damage": 0, "angelica_branch": "mask", "target": None,
                "ego_name": "Đeo Mặt Nạ", "is_corrosion": False,
                "char_name": player["identity"].name,
                "image_url": ego.get("image_url_normal", ego.get("image_url")),
            }

        # --- NHÁNH 2: Waltz in White (Sanity < 0, chưa đeo Mặt Nạ) ---
        cd_remaining = player.get("ego_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        player["sanity"] = max(-45, player["sanity"] - ego["cost"])
        player["ego_cooldown"] = ANGELICA_WALTZ_COOLDOWN
        dmg = sum(random.randint(ego["min"], ego["max"]) for _hit in roll_coin_hits(ego["dice"]) if _hit)  # 🎯 Coin Hit 90%.
        dmg = int(dmg * ANGELICA_WALTZ_MULTIPLIER)

        # Random mục tiêu giữa đồng đội sống khác + quái sống (KHÔNG bao giờ tự trúng
        # chính Angelica) — tái dùng đúng công thức random target của nhánh is_corrosion
        # chung ở roll_ego() phía trên.
        possible_targets = (
            [pid for pid, p in self.players.items() if pid != user_id and p["hp"] > 0]
            + [eid for eid, e in self.enemies.items() if e["hp"] > 0]
        )
        target_id = random.choice(possible_targets) if possible_targets else None

        player["action"] = {
            "type": "ego", "value": dmg, "ego_name": ego["name"], "target_id": target_id,
            "is_corrosion": True, "ego_type": ego.get("type", "Distort"),
            "ego_image_url": ego.get("image_url"),
        }
        gain_hardblood(player, player["equip_key"])
        return {
            "ok": True, "damage": dmg, "angelica_branch": "waltz", "target": target_id,
            "is_corrosion": True, "ego_name": ego["name"], "ego_type": ego.get("type", "Distort"),
            "char_name": player["identity"].name, "image_url": ego.get("image_url"),
        }

    def _apply_angelica_blacksilence_combo(self, logs) -> None:
        """Combo Page Angelica <-> The Black Silence (BETA, xem data/egos.py ->
        EGO_DB["the black silence"]["combo_pairs"]): nếu CẢ HAI cùng là đồng đội
        SỐNG trong team này, Black Silence đang Ăn Mòn (corroded) và dùng đúng 1
        Skill "Combo: X" NHẮM CHUNG 1 quái với Skill gốc "X" mà Angelica vừa dùng
        TRONG CÙNG LƯỢT NÀY -> cộng 1 stack hiệu ứng trạng thái tương ứng lên quái
        đó (feeble / bind+paralysis / stagger_resist — xem get_combo_partner()).

        ⚠️ Gọi hàm này TRƯỚC khi action của lượt bị xoá về None ở cuối resolve_turn().
        Sát thương của cả hai Skill đã được tính bình thường ở phần trên — hàm này
        CHỈ cộng thêm hiệu ứng phụ, không đụng vào dmg đã gây."""
        angelica = next((p for p in self.players.values() if p.get("equip_key") == "angelica" and p["hp"] > 0), None)
        black_silence = next((p for p in self.players.values() if p.get("equip_key") == "the black silence" and p["hp"] > 0), None)
        if angelica is None or black_silence is None:
            return

        bs_action = black_silence.get("action")
        ang_action = angelica.get("action")
        if not bs_action or bs_action.get("type") != "skill":
            return
        if not ang_action or ang_action.get("type") != "skill":
            return

        combo = get_combo_partner(black_silence["equip_key"], bs_action.get("skill_name", ""))
        if not combo:
            return
        if ang_action.get("skill_name") != combo.get("partner_skill"):
            return

        target_id = bs_action.get("target_id")
        if target_id is None or target_id != ang_action.get("target_id"):
            return
        if target_id not in self.enemies or self.enemies[target_id]["hp"] <= 0:
            return

        effect = combo.get("effect", "")
        target_status = ensure_status(self.enemies[target_id])
        if effect == "feeble":
            target_status["feeble"] = target_status.get("feeble", 0) + 1
        elif effect == "bind_paralysis":
            target_status["bind"] = target_status.get("bind", 0) + 1
            target_status["paralysis"] = target_status.get("paralysis", 0) + 1
        elif effect == "stagger_resist":
            # KHÔNG có hệ Stagger Resist thật trong engine -> quy đổi thành hồi nhẹ
            # HP cho cả Angelica lẫn Black Silence để phần nào giữ đúng tinh thần
            # "phòng thủ team" của Combo này, thay vì bỏ hiệu ứng hoàn toàn.
            for p in (angelica, black_silence):
                p["hp"] = min(p["max_hp"], p["hp"] + 15)

        logs.append(
            f"🎭 **COMBO PAGE!** **{angelica['name']}** và **{black_silence['name']}** cùng nhắm "
            f"**{self.enemies[target_id]['name']}** — kích hoạt **{combo.get('effect_desc', 'Combo')}**!"
        )

    def is_tank_locked(self, user_id) -> bool:
        """True nếu player này đang ở trạng thái 'Phòng Thủ Tuyệt Đối' (HIỆN chỉ
        Angelica) — cogs/combat.py dùng để CHẶN /attack, /focus, /clash, /skill,
        /ego, /evade và chỉ cho phép /block."""
        return self.players[user_id].get("angelica_tank_lockdown", False)

    def _find_alive_black_silence_ally(self, uid) -> tuple[dict | None, int | None]:
        """Tìm The Black Silence CÒN SỐNG, khác uid, trong CÙNG team Dungeon —
        dùng chung cho cả điều kiện kích hoạt lockdown lẫn cơ chế rút vũ khí bên
        dưới, tránh lặp code 2 lần."""
        for bs_uid, p in self.players.items():
            if bs_uid != uid and p.get("equip_key") == "the black silence" and p["hp"] > 0:
                return p, bs_uid
        return None, None

    def _apply_angelica_tank_lockdown(self, logs) -> list:
        """Kiểm tra kích hoạt 'Phòng Thủ Tuyệt Đối' (HP <= tank_lockdown_hp_percent, xem
        data/egos.py) — kích hoạt VĨNH VIỄN tới hết Dungeon Run, KHÔNG tự tắt lại kể cả
        khi hồi máu lên lại trên ngưỡng. Một khi kích hoạt, Angelica CHỈ còn dùng được
        `/block` — bà KHÔNG BAO GIỜ tự mình rút vũ khí/thi triển Skill nữa (đã hết khả
        năng chủ động hành động).

        ⚠️ BẮT BUỘC PHẢI CÓ THE BLACK SILENCE CÒN SỐNG TRONG CÙNG TEAM MỚI KÍCH HOẠT
        (yêu cầu team-up thật sự): tự khoá bản thân về chỉ-còn-`/block` mà không có ai
        để trao vũ khí thì chỉ tự làm mình vô dụng, không đổi lại được gì — nên nếu
        Angelica rớt xuống ngưỡng nhưng đi solo/không có Black Silence sống cùng team,
        cô vẫn tiếp tục hành động bình thường (không lockdown), y hệt trường hợp PvP
        1vs1 (xem core/battle.py::_check_angelica_tank_lockdown(), nơi không bao giờ
        có Black Silence đồng đội nên hoàn toàn không có cơ chế này).
        Khi đủ điều kiện: Angelica TRAO vũ khí (rút ngẫu nhiên từ găng tay đen tuyền)
        cho The Black Silence — CHÍNH BLACK SILENCE mới là người thi triển Skill tương
        ứng (0 CD, bỏ qua skill_cooldowns hiện tại của Black Silence), nhắm vào Quái
        CÒN SỐNG có số thứ tự NHỎ NHẤT (đúng quy ước 'dồn sát thương vào Quái 1' của
        Dungeon). Trả về list dict mô tả từng lần rút vũ khí (Cog dùng để build embed
        riêng), rỗng nếu không có gì."""
        pulls = []
        alive_enemy_ids = sorted(eid for eid, e in self.enemies.items() if e["hp"] > 0)
        target_eid = alive_enemy_ids[0] if alive_enemy_ids else None

        for uid, player in self.players.items():
            if player["hp"] <= 0:
                continue
            key = player["equip_key"]

            if not player.get("angelica_tank_lockdown"):
                threshold = get_angelica_tank_lockdown_hp_percent(key)
                if threshold and player["max_hp"] > 0 and player["hp"] / player["max_hp"] <= threshold:
                    # Chỉ khoá nếu có Black Silence còn sống cùng team — không thì
                    # "phòng thủ tuyệt đối" chẳng để làm gì, cứ để Angelica đánh tiếp.
                    ally_check, _ = self._find_alive_black_silence_ally(uid)
                    if ally_check is not None:
                        player["angelica_tank_lockdown"] = True
                        logs.append(
                            f"🖤 **{player['name']}** gục xuống {int(threshold * 100)}% HP — lý trí lùi lại, "
                            f"bản năng sinh tồn tiếp quản! Cô rơi vào trạng thái **PHÒNG THỦ TUYỆT ĐỐI**: "
                            f"KHÔNG THỂ Tấn Công/Skill/EGO/Né Đòn nữa, CHỈ còn `/block` (vẫn có thể bị "
                            f"Stagger)."
                        )

            if not player.get("angelica_tank_lockdown") or target_eid is None:
                continue

            # Tìm lại The Black Silence còn sống cùng team để trao vũ khí — nếu Black
            # Silence đã chết SAU khi lockdown kích hoạt, Angelica vẫn giữ nguyên trạng
            # thái khoá (VĨNH VIỄN, đúng docstring) nhưng KHÔNG rút vũ khí lượt này nữa.
            black_silence, black_silence_uid = self._find_alive_black_silence_ally(uid)
            if black_silence is None:
                continue

            target = self.enemies[target_eid]
            if target["hp"] <= 0:
                continue

            pull = roll_angelica_weapon_pull(key)
            if pull is None:
                continue
            dmg = sum(random.randint(pull["dmg_min"], pull["dmg_max"]) for _hit in roll_coin_hits(pull["dice"]) if _hit)  # 🎯 Coin Hit 90%.
            dmg = round(
                dmg * incoming_damage_multiplier(ensure_status(target))
                * self._resist_mult(black_silence, {"type": "skill", "skill_name": pull["skill_name"]}, target["identity"])
            )  # 💔 Fragile + ⚔️ Kháng (theo damage_type thật của ĐÚNG Skill vừa được trao — Black Silence là người thi triển, không phải Angelica)
            target["hp"] = max(self._hp_floor(target), target["hp"] - dmg)
            logs.append(
                f"🖤 **{player['name']}** rút ra **{pull['weapon']}** từ găng tay đen tuyền, trao lại cho "
                f"**{black_silence['name']}** — {black_silence['name']} lập tức thi triển Skill "
                f"**{pull['skill_name']}** (0 CD)! Gây **{dmg}** sát thương lên **{target['name']}** "
                f"(Quái {target_eid})!"
            )
            pulls.append({
                "weapon": pull["weapon"], "weapon_image": pull.get("weapon_image"),
                "skill_name": pull["skill_name"], "skill_image": pull.get("skill_image"),
                "damage": dmg,
                # "user_id" = người TRAO vũ khí (Angelica), "actor_id" = người THI TRIỂN
                # thật sự (The Black Silence) — cog dùng actor_id để hiện đúng tên diễn
                # viên gây damage, user_id chỉ để biết trạng thái lockdown thuộc về ai.
                "user_id": uid, "actor_id": black_silence_uid, "actor_name": black_silence["name"],
                "source_name": player["name"], "target_enemy_id": target_eid,
            })
        return pulls

    def _mark_damage(self, name) -> None:
        """Ghi tổng HP quái tại ranh giới giữa 2 người ra đòn (name=None: mốc kết thúc)."""
        total = sum(max(0, e["hp"]) for e in self.enemies.values())
        self.__dict__.setdefault("_damage_marks", []).append((name, total))

    def _segment_damage(self) -> dict:
        marks, self._damage_marks = self.__dict__.get("_damage_marks", []), []
        out: dict = {}
        for (name, before), (_, after) in zip(marks, marks[1:]):
            if name is not None and before > after:
                out[name] = out.get(name, 0) + before - after
        return out

    def all_players_ready(self) -> bool:
        # 🎰 CHECKPOINT 8 — sẵn sàng resolve 1 "vòng Ô" ngay khi MỌI Fixer CÒN SỐNG đã
        # HOẶC nộp action cho vòng này, HOẶC đã dùng hết Ô của họ trong turn (không còn
        # gì để nộp thêm) — mirror ĐÚNG both_ready() nhánh Squad Mode (core/battle.py).
        # `any_submitted` đảm bảo KHÔNG bao giờ True lúc CHƯA ai gõ gì. Trước khi
        # cogs/combat.py được wiring gọi use_slot() cho PvE (bước KẾ TIẾP, CHƯA làm ở
        # Checkpoint 8), slots_remaining() không bao giờ tự về 0 -> điều kiện "hết Ô"
        # không bao giờ đúng -> hành vi giữ NGUYÊN 100% như bản gốc (chỉ True khi TẤT
        # CẢ đã nộp action, y hệt trước).
        living_ids = [uid for uid, p in self.players.items() if p["hp"] > 0]
        if not living_ids:
            return False
        if getattr(self, "_batch_rounds", None) or not self.slots_enabled:
            # Đang chạy chuỗi vòng (hoặc Ô tắt): như cũ — chỉ cần có action ở vòng hiện tại.
            all_done = all(
                self.players[uid]["action"] is not None or self.slots_remaining(uid) <= 0
                for uid in living_ids
            )
            any_submitted = any(self.players[uid]["action"] is not None for uid in living_ids)
            return all_done and any_submitted
        # 🎰 HAI PHA: phải GÁN HẾT Ô của turn (hoặc !endturn) rồi chuỗi Clash của các Ô mới chạy.
        def _done(uid):
            pl = self.players[uid]
            act = pl.get("action")
            if self.slots_remaining(uid) <= 0:
                return True
            if act is not None and (pl.get("is_afk") or act.get("type") in ("stagger_skip", "frozen")):
                return True
            return False
        any_submitted = any(self.players[uid].get("slot_queue") or self.players[uid]["action"] is not None
                            for uid in living_ids)
        return all(_done(uid) for uid in living_ids) and any_submitted

    # --- 🎰 HAI PHA: gán hết Ô -> chạy chuỗi vòng Ô (combat.py::_run_pve_batch) ---
    def begin_batch(self) -> int:
        self.last_speed_order = self.order_slots_by_speed()
        n = max([len(p.get("slot_queue") or []) for p in self.players.values() if p["hp"] > 0] + [1])
        self._batch_rounds = n
        return n

    def order_slots_by_speed(self) -> list:
        """Đổi chỗ các Ô ĐÃ GÁN của mỗi người: Speed cao ra trước, bằng Speed thì Ô số nhỏ trước.
        Đổi luôn Speed, mục tiêu nhắm và Ô mà Quái đang nhắm vào, nên Clash/chặn hộ giữ nguyên cặp.
        Trả [(speed, tên, Ô gốc)] xếp theo thứ tự ra đòn."""
        report, done = [], set()
        for uid, p in self.players.items():
            queue = p.get("slot_queue") or []
            if p["hp"] <= 0 or not queue:
                continue
            speeds = [self._player_slot_speed(p, k) for k in range(len(queue))]
            order = sorted(range(len(queue)), key=lambda k: (-speeds[k], k))
            new_of = {old: new for new, old in enumerate(order)}
            p["slot_queue"] = [queue[k] for k in order]
            p["slot_speeds"][:len(queue)] = [speeds[k] for k in order]
            p["slot_aims"] = {new_of.get(k, k): v for k, v in (p.get("slot_aims") or {}).items()}
            for e in self.enemies.values():
                for a in list(e.get("slot_actions") or []) + [e.get("action")]:
                    if a and id(a) not in done and a.get("target_id") == uid and a.get("target_slot") in new_of:
                        a["target_slot"] = new_of[a["target_slot"]]
                        done.add(id(a))
            report += [(speeds[k], p["name"], k) for k in order]
        report.sort(key=lambda t: (-t[0], t[2]))
        return report

    def end_batch(self) -> None:
        self._batch_rounds = None

    def batch_load_round(self, k: int) -> None:
        """Nạp hành động Ô thứ k của từng người vào player["action"] để resolve_turn() chạy vòng k."""
        for p in self.players.values():
            q = p.get("slot_queue") or []
            if p["hp"] <= 0:
                p["action"] = None
            elif q:
                p["action"] = q[k] if k < len(q) else None
            elif k > 0:
                p["action"] = None  # AFK/Choáng không có hàng đợi: chỉ dùng action hiện có ở vòng 0

    def end_slots(self, uid) -> None:
        """!endturn: bỏ phần Ô chưa dùng của turn này (coi như đã gán xong)."""
        if uid in self.players:
            self.slots_used[uid] = self.slots_total(uid)

    # =================================================================
    # 🎰 CHECKPOINT 8 — Ô Hành Động (bookkeeping thuần, CHƯA wiring vào cogs/combat.py
    # PvE — đó là bước kế tiếp). API mirror ĐÚNG core/battle.py (Checkpoint 5b/5c/6),
    # chỉ khác Dungeon có ĐÚNG 1 nhóm Ô (toàn bộ self.players) thay vì nhiều nhóm.
    # =================================================================
    def slots_total(self, uid) -> int:
        """Tổng số Ô Hành Động của `uid` trong turn HIỆN TẠI — luôn 1 nếu
        self.slots_enabled=False (an toàn dự phòng, hiện luôn True) hoặc `uid` không
        thuộc self.players (không nên xảy ra)."""
        if not self.slots_enabled or uid not in self.players:
            return 1
        return action_slots.slots_for_member(self.slot_state, uid)

    def slots_remaining(self, uid) -> int:
        """Số Ô CÒN LẠI của `uid` trong turn hiện tại — Cog dùng để chặn lệnh khi về 0."""
        return self.slots_total(uid) - self.slots_used.get(uid, 0)

    def use_slot(self, uid) -> None:
        """Gọi 1 LẦN mỗi khi `uid` VỪA gõ thành công 1 lệnh hành động — KHÔNG tự kiểm
        tra còn Ô hay không, Cog phải tự gọi slots_remaining() trước để chặn TRƯỚC KHI
        gọi hàm này."""
        self.slots_used[uid] = self.slots_used.get(uid, 0) + 1
        _pl = self.players.get(uid)
        if _pl is not None and _pl.get("action") is not None:  # 🎰 hai pha: lệnh chỉ GHI vào hàng đợi Ô
            _pl.setdefault("slot_queue", []).append(_pl["action"])

    def clear_slot_round_action(self, uid) -> None:
        """Xoá `action` của `uid` về None GIỮA 2 vòng Ô trong CÙNG 1 turn thật — KHÔNG
        đụng cooldown/DoT/stagger (những thứ đó CHỈ xử lý ở khối is_final_slot_round
        trong resolve_turn(), xem Checkpoint 3). Cog gọi hàm này NGAY SAU khi 1 vòng Ô
        vừa resolve xong nhưng CHƯA phải vòng cuối turn."""
        p = self.players.get(uid)
        if p is None:
            return
        if p.get("action") is not None and p["action"].get("type") == "stagger_skip":
            return
        p["action"] = None

    def advance_slots_for_new_turn(self) -> None:
        """Gọi NGAY SAU `self.turn += 1` (is_final_slot_round=True) — tính lại Ô cho
        turn MỚI + reset slots_used về 0. No-op nếu self.slots_enabled=False. Chỉ Fixer
        CÒN SỐNG (hp>0) mới được tính vào diện random nhận Ô mới, giống ĐÚNG cách
        Squad Mode loại Fixer đã gục (core/battle.py::_slot_group_living_ids())."""
        self.rien_player_sync()   # 🕷️ Rien người chơi: [Turn Start] + Target của lượt mới
        if not self.slots_enabled:
            return
        living = [uid for uid, p in self.players.items() if p["hp"] > 0]
        if multi_id.is_multi(self):
            before = self.slot_state
            self.multi_growth += 1
            self.slot_state = multi_id.slot_state(list(self.players), living, self.multi_growth)
            self.last_slot_bonus_uids = [u for u in living if self.slot_state[u] > before.get(u, 1)]
            self.multi_active = None
        else:
            self.slot_state, winner = action_slots.advance_slots_with_winner(self.slot_state, self.turn, living)
            self.last_slot_bonus_uids = [winner] if winner is not None else []
        for uid in self.players:
            self.slots_used[uid] = 0
            self.players[uid]["slot_speeds"] = []
            self.players[uid]["slot_aims"] = {}
            self.players[uid]["slot_queue"] = []
        self.slot_rounds_resolved = 0

    def reinit_slots_for_new_floor(self) -> None:
        """Gọi NGAY SAU `self.turn = 1` lúc Tầng vừa được dọn sạch (xem nhánh
        `if cleared:` cuối resolve_turn()) — Ô của NGƯỜI CHƠI được GIỮ NGUYÊN số đã tích (không về 1 Ô nữa;
        VD đang 3 Ô thì Tầng mới vẫn 3 Ô, rồi tiếp tục +1/turn tới trần 12). Chỉ reset phần dùng trong turn
        (đã dùng/Speed/nhắm/hàng đợi). Quái KHÔNG ảnh hưởng: Ô quái tính theo self.turn (đã về 1) nên tự reset.
        Người chưa có trong state được cấp tối thiểu 1 Ô. No-op nếu slots_enabled=False."""
        if not self.slots_enabled:
            return
        self.slot_state = dict(self.slot_state or {})
        for _uid in self.players:
            if self.slot_state.get(_uid, 0) < 1:
                self.slot_state[_uid] = 1
        if multi_id.is_multi(self):
            self.slot_state = multi_id.slot_state(list(self.players), multi_id.living(self), self.multi_growth)
            self.multi_active = None
        self.slots_used = {uid: 0 for uid in self.players}
        for _p in self.players.values():
            _p["slot_speeds"] = []
            _p["slot_aims"] = {}
            _p["slot_queue"] = []
        self.slot_rounds_resolved = 0
        self.last_slot_bonus_uids = []  # Tầng mới = Turn 1 lại, không có "người thắng" để báo.

    def is_first_slot_round_pending(self) -> bool:
        """True nếu CHƯA có vòng Ô nào resolve trong turn hiện tại — dùng để combat.py
        truyền is_first_slot_round vào resolve_turn(). Luôn True nếu slots_enabled=False."""
        if not self.slots_enabled:
            return True
        return self.slot_rounds_resolved == 0

    def next_action_is_one_sided(self, uid) -> bool:
        """True nếu hành động KẾ TIẾP của `uid` (nếu gõ ngay bây giờ) sẽ tự động resolve
        thành Đánh Đơn Phương — vì Quái/AI trong Dungeon LUÔN chỉ đánh đúng 1 lần/turn
        thật (ở ĐÚNG vòng Ô ĐẦU TIÊN, xem is_first_slot_round trong resolve_turn()),
        KHÔNG tăng Ô theo người chơi. Nghĩa là bất kỳ vòng Ô nào SAU vòng đầu tiên (đã
        có ÍT NHẤT 1 vòng resolve trong turn này) đều chắc chắn One-Sided cho mọi hành
        động tấn công còn lại — Quái không còn action nào mới để "đấu" lại nữa.

        An toàn False nếu: slots_enabled=False, hoặc CHÍNH `uid` cũng đã hết Ô (không
        có "kế tiếp" nào để cảnh báo)."""
        if not self.slots_enabled:
            return False
        if self.slots_remaining(uid) <= 0:
            return False
        _r = self.slot_rounds_resolved
        if any(e["hp"] > 0 and e.get("slot_actions") is not None and _r < len(e["slot_actions"])
               for e in self.enemies.values()):
            return False  # Quái còn Ô ở vòng này -> có thể Clash (tuỳ nhắm + chênh tốc).
        return self.slot_rounds_resolved > 0

    def is_final_slot_round_pending(self) -> bool:
        """True nếu SAU KHI vòng Ô hiện tại (sắp resolve NGAY BÂY GIỜ) xong, KHÔNG còn
        Fixer CÒN SỐNG nào còn Ô — nghĩa là turn thật thực sự kết thúc ở vòng này. Luôn
        True nếu slots_enabled=False. Gọi hàm này TRƯỚC khi resolve_turn() (slots_used
        đã phản ánh đúng lượt VỪA gõ, vì use_slot() được gọi lúc submit, trước cả
        all_players_ready())."""
        if not self.slots_enabled:
            return True
        if getattr(self, "_batch_rounds", None):
            return self.slot_rounds_resolved >= self._batch_rounds - 1
        return all(
            self.slots_remaining(uid) <= 0
            for uid, p in self.players.items() if p["hp"] > 0
        )

    def mark_slot_round_resolved(self) -> None:
        """Gọi NGAY SAU khi 1 vòng Ô vừa resolve_turn() xong (bất kể final hay không)
        — tăng bộ đếm vòng đã resolve trong turn hiện tại. No-op an toàn nếu
        slots_enabled=False (bộ đếm không được đọc ở nhánh đó)."""
        self.slot_rounds_resolved += 1

    def _enemy_skill_pool(self, enemy: dict, ignore_cd: bool = False) -> list:
        """Skill TẤN CÔNG thật của Quái (theo thẻ Identity, data/identities.py) — thay cho Đánh Thường.
        Theo Dạng (Shi Faust tầm xa) và Phase (Rien/Mortenax) giống _find_skill() của người chơi; bỏ skill
        Ăn Mòn/thuần hiệu ứng (không có xu) và skill đang hồi chiêu."""
        ident = enemy["identity"]
        key = enemy.get("equip_key")
        if key == "the index nursefather - rien" and enemy.get("phase", 1) == 2:
            lst = ident.phase2_sub2_skill_list if enemy.get("sub_phase", 1) == 2 else ident.phase2_skill_list
        elif key in (qoh_don_kit.QOH_KEY, sword_rodion_kit.SWORD_KEY) and not enemy.get("is_boss_part"):
            # 💗🗡️ QoH / Sword Rodion (Boss Id): SP >= 0 -> bộ Plus/Blessing (skill_list), SP < 0 -> bộ Minus/Despair (phase2_skill_list).
            # Dạng chốt ở đầu lượt (_enemy_form_sync) giống người chơi; chưa chốt (gọi ngoài lượt) thì đọc SP hiện tại.
            _minus = (enemy.get("form") == "minus") if enemy.get("form") else int(enemy.get("sanity", 0)) < 0
            lst = (getattr(ident, "phase2_skill_list", None) or ident.skill_list) if _minus else ident.skill_list
            _kit_skills = qoh_don_kit.SKILLS if key == qoh_don_kit.QOH_KEY else sword_rodion_kit.SKILLS
            lst = [sk for sk in (lst or []) if sk.name in _kit_skills]   # bỏ Defense (Rapid Chant / Knight's Faith / Weathered Pride)
        elif vergilius_state.is_vergilius(enemy) and vergilius_state.state(enemy)["ego"]:
            lst = ident.phase2_skill_list
        elif kali_state.in_ego(enemy):
            lst = ident.phase2_skill_list
        elif enemy.get("ranged_form") and getattr(ident, "has_ranged_form", False):
            lst = ident.ranged_skill_list
        else:
            lst = ident.skill_list
        cds = enemy.setdefault("skill_cooldowns", {})
        return [sk for sk in (lst or [])
                if not getattr(sk, "is_corrosion", False) and int(sk.dice or 0) >= 1
                and int(sk.dmg_max or 0) > 0 and (ignore_cd or cds.get(sk.name, 0) <= 0)]

    def _enemy_form_sync(self, enemy: dict) -> None:
        """Đầu lượt: chốt dạng của Boss QoH (plus/minus) / Sword Rodion (blessing->plus, despair->minus) theo SP hiện tại và ghi log khi đổi dạng."""
        key = enemy.get("equip_key")
        if key not in (qoh_don_kit.QOH_KEY, sword_rodion_kit.SWORD_KEY) or enemy.get("is_boss_part"):
            return
        new = "minus" if int(enemy.get("sanity", 0)) < 0 else "plus"
        old = enemy.get("form")
        enemy["form"] = new
        if old is not None and old != new:
            if key == qoh_don_kit.QOH_KEY:
                txt = ("✨ Here Comes Magical Girl! (dùng Skill Plus-Coin)" if new == "plus"
                       else "🌑 Regressive Transformation - Reversed (dùng Skill Minus-Coin)")
            else:
                txt = ("🗡️ Blessing — trở lại Skill Plus-Coin" if new == "plus"
                       else "🗡️ Despair — chuyển sang Skill Minus-Coin")
            self._pending_logs = getattr(self, "_pending_logs", []) + [f"**{enemy['name']}**: {txt}"]

    def _roll_enemy_skill_action(self, enemy: dict, choice: str, target_id: int, sk_override=None) -> dict | None:
        """Ra đòn bằng 1 SKILL của Quái: xu ngửa/sấp theo Sanity (Shin ép toàn ngửa), Base/Coin Power thật
        (data/skill_power.py). Giữ type attack/clash để mọi nhánh resolve cũ chạy y nguyên; thêm skill_name,
        dice, dmg_min/max, coin_types, enemy_skill để Clash v2 dựng profile + hiệu ứng skill. None = không có skill."""
        is_rien = enemy.get("equip_key") == rien_kit.RIEN_KEY
        if is_rien:
            # 🕷️ Rien theo rotation trong wiki (rien_state.pick_skill): None = hết lượt (sau Furioso "End this turn").
            _name = rien_state.pick_skill(enemy)
            if _name is None:
                return {"type": "cancelled", "value": 0, "target_id": target_id, "rien_end_turn": True}
            _all = self._enemy_skill_pool(enemy, ignore_cd=True)
            _canon = rien_kit.ALIASES.get(_name, _name)
            sk = next((x for x in _all if x.name in (_name, _canon)), None)
            if sk is None:
                sk = random.choice(_all) if _all else None
            if sk is None:
                return None
        elif sk_override is None and garion_state.is_garion(enemy):
            _name = garion_state.pick_skill(enemy)
            _all = self._enemy_skill_pool(enemy, ignore_cd=True)
            sk = next((x for x in _all if x.name == _name), None) or (random.choice(_all) if _all else None)
            if sk is None:
                return None
        elif sk_override is not None:   # 🌲 E.G.O của Ryōshū AI (xem _roll_enemy_ego_action)
            sk = sk_override
        elif vergilius_state.is_vergilius(enemy):
            pool = self._enemy_skill_pool(enemy)
            if not pool:
                return None
            sk = vergilius_state.pick_best_skill(enemy, pool)
        elif kali_state.is_kali(enemy):
            pool = self._enemy_skill_pool(enemy)
            if not pool:
                return None
            sk = kali_state.pick_best_skill(enemy, pool)
        else:
            pool = self._enemy_skill_pool(enemy)
            if not pool:
                return None
            # 🧠 Elite / Dị Thể / Boss trong event hoặc Dungeon: 65% chọn skill mạnh nhất đang sẵn sàng,
            # 35% chọn ngẫu nhiên skill khác để tạo nhịp thở và không spam tuyệt kỹ liên tục.
            if len(pool) > 1 and (self.is_event_encounter or enemy.get("is_boss_id") or enemy.get("abno_key")):
                if random.random() < 0.65:
                    sk = max(
                        pool,
                        key=lambda s: (
                            int(getattr(s, "cooldown", 0) or 0),
                            int(getattr(s, "dmg_max", 0) or 0) * max(1, int(getattr(s, "dice", 1) or 1)),
                        ),
                    )
                else:
                    sk = random.choice(pool)
            else:
                sk = random.choice(pool)
        n = max(1, int(sk.dice))
        coin_types = getattr(sk, "coin_types", None)
        prof = clash_bridge.make_profile(sk.name, n, sk.dmg_min, sk.dmg_max, coin_types)
        if getattr(sk, "ego_power", None):   # E.G.O: Base/Coin Power thật của thẻ Clash (không quy đổi từ khoảng sát thương)
            prof.base_power, prof.coin_power = sk.ego_power
        if is_rien:   # Phase 1 dùng số Phase 1 + xu theo Unlock (SKILL_POWER chỉ có số Phase 2)
            self._rien_apply_phase(enemy, sk.name, prof)
            coin_types = ["unbreakable" if t == clash_bridge.COIN_UNBREAKABLE else "normal" for t in prof.coin_types]
        _tgt_p = self.players.get(target_id) or {}
        _is_prescript_target = is_rien and rien_state.state(enemy).get("target") == target_id
        _rsk = (rien_kit.effective_skill(sk.name, rien_kit.phase_of(enemy), rien_state.unlock_stage(enemy))
                if (is_rien and sk.name in rien_kit.all_names()) else None)
        _unopposed_bonus = bool(_rsk and _rsk.get("only_ryoshu_clash") and not self._is_ryoshu(_tgt_p))
        if _is_prescript_target:   # Will of the Prescript: mọi xu thành Unbreakable khi đánh Prescript's Target
            prof.coin_types = [clash_bridge.COIN_UNBREAKABLE] * len(prof.coin_types)
            coin_types = ["unbreakable"] * len(prof.coin_types)
        if _unopposed_bonus:       # Remember This: không ai Clash được -> Coin Power +2
            prof.coin_power += 2
        self._apply_enemy_pw(enemy, prof)   # 📈 Scale Power của quái theo Tầng
        garion_state.adjust_profile(enemy, sk.name, prof)
        kali_state.adjust_profile(enemy, sk.name, prof)
        status = ensure_status(enemy)
        shin_active = is_shin_active(status)
        specs = [(i, t, False) for i, t in enumerate(prof.coin_types)]
        _flips = None
        if _rsk and _rsk.get("reuse_coin"):   # Furioso: xu 2 dùng lại tối đa 7 lần => 9 lần tung khi đánh một chiều
            specs = clash_bridge.expand_reuse(specs, _rsk["reuse_coin"])
        if shin_active:
            _flips = [True] * len(specs)
        atk = clash_bridge.attack_coins(prof, specs, enemy.get("sanity", 0), flips=_flips)
        _mult = damage_dealt_multiplier(status) * float(enemy.get("dmg_mult", 1.0) or 1.0)
        if is_rien:
            _mult *= rien_state.grace_damage_mult(enemy, _is_prescript_target)
            _mult *= rien_state.shin_damage_mult(enemy, _tgt_p.get("sanity", 0))   # Shin: +1% mỗi 2 SP chênh (tối đa 30%)
            if _unopposed_bonus:
                _mult *= 1.5
        dmg, mang_crit = consume_mang_crit(status, round(int(atk["total_damage"]) * _mult))  # 🔺 Damage Up của Quái
        self._record_coin_trigger(enemy, "Đụng Độ" if choice == "clash" else "tấn công", shin_active, mang_crit, dmg)
        if getattr(sk, "cooldown", 0):
            enemy.setdefault("skill_cooldowns", {})[sk.name] = int(sk.cooldown)
        _act = {"type": choice, "value": dmg, "target_id": target_id, "mang_crit": mang_crit,
                "skill_name": sk.name, "dice": n, "dmg_min": sk.dmg_min, "dmg_max": sk.dmg_max,
                "coin_types": coin_types, "enemy_skill": True}
        if sk_override is not None:
            _act["is_ego"] = True
            _act["ego_name"] = sk.name
            if getattr(sk, "ego_power", None):
                _act["ego_power"] = tuple(sk.ego_power)   # _clash_profile đọc lại để Clash đúng Base/Coin Power của E.G.O
        if is_rien:
            _act["_prescript_target"] = _is_prescript_target
            rien_state.note_aim(enemy, _is_prescript_target)   # đếm đòn ([Device] II) + đã nhắm Prescript's Target ([Device] I/II/Warning)
        return _act

    def _roll_enemy_ego_action(self, enemy: dict, target_id: int) -> dict | None:
        """🌟 Quái/Boss tung E.G.O (mọi id có mục trong EGO_DB với loại có sát thương — ENEMY_EGO_TYPES). Hành động giữ type "clash"
        để mọi nhánh resolve cũ chạy y nguyên, thêm is_ego/ego_name/ego_power để Clash đúng Base/Coin Power của thẻ E.G.O
        (Base 7 / Coin +5; Boss Id 9 / +6). Rien dùng rotation riêng nên không tung E.G.O ở đây."""
        key = enemy.get("equip_key") or ""
        if key == rien_kit.RIEN_KEY or enemy.get("is_boss_part"):
            return None
        try:
            from data.egos import EGO_DB
        except Exception:
            return None
        ego = EGO_DB.get(key)
        if not ego or ego.get("type") not in ENEMY_EGO_TYPES or int(ego.get("dice", 0) or 0) < 1:
            return None
        from types import SimpleNamespace
        sk = SimpleNamespace(name=ego.get("name", "E.G.O"), dice=max(1, min(4, int(ego.get("dice", 3) or 3))), dmg_min=int(ego.get("min", 1)),
                             dmg_max=int(ego.get("max", 1)), cooldown=0, coin_types=None, is_corrosion=False,
                             ego_power=((9, 6) if enemy.get("is_boss_id") else (7, 5)))
        return self._roll_enemy_skill_action(enemy, "clash", target_id, sk_override=sk)

    def generate_ai_actions(self):
        """Quái có Ô Hành Động (core/slot_phase.py): thường tối đa 3, Boss 4-7, Phần Thân 1. Mỗi Ô roll 1 hành động
        riêng (nhắm riêng) + 1 Speed riêng, lưu ở enemy["slot_actions"] / enemy["slot_speeds"]. enemy["action"]
        luôn = Ô 1 (giữ tương thích preview/các chỗ cũ); resolve_turn() đổi sang Ô k ở vòng Ô thứ k."""
        self._generate_ai_single_action()
        living = {eid: e for eid, e in self.enemies.items() if e["hp"] > 0}
        is_boss_floor = (self.floor % 5 == 0)
        caps = {}
        for eid, e in living.items():
            e["slot_actions"] = [e.get("action")]
            caps[eid] = slot_phase.enemy_slots_for_turn(self.turn, slot_phase.enemy_slot_cap(
                e.get("equip_key"), is_boss=(is_boss_floor and eid == 1), is_boss_part=bool(e.get("is_boss_part"))))
        for k in range(1, max(caps.values(), default=1)):
            only = {eid for eid, c in caps.items() if c > k}
            if not only:
                break
            self._generate_ai_single_action(extra_slot=True, only=only)
            for eid in only:
                living[eid]["slot_actions"].append(living[eid].get("action"))
        for eid, e in living.items():
            e["action"] = e["slot_actions"][0]
            _bonus = bind_speed_bonus(ensure_status(e)) - dungeon_gift_engine.enemy_speed_penalty(self)
            if e.get("equip_key") == rien_kit.RIEN_KEY and rien_state.state(e)["furioso_turn"]:
                _bonus += 25   # lượt Furioso: Min & Max Speed +25
            e["slot_speeds"] = slot_phase.roll_slot_speeds(len(e["slot_actions"]), e.get("equip_key"), e.get("identity"), bonus=_bonus)
        for e in self.enemies.values():
            if e["hp"] <= 0:
                e["slot_actions"], e["slot_speeds"] = [], []

    # ------------------------------------------------------------------
    # 🎯 NHẮM THEO Ô — mỗi Ô của bạn nhắm 1 Ô cụ thể của Quái (và ngược lại). Xem core/slot_phase.py.
    # ------------------------------------------------------------------
    @staticmethod
    def _is_off_action(a) -> bool:
        return bool(a) and a.get("type") in ("attack", "skill", "clash", "ego")

    def _slot_aggro(self, pid) -> list[float]:
        """Aggro từng Ô của `pid` (mặc định 1 mỗi Ô). Hiện chỉ Rodion Sword đổi được (Protecting/Piercing Sword)."""
        n = max(1, self.slots_total(pid))
        p = self.players.get(pid)
        if p is not None and self._is_player_sword(p):
            synced = sword_state.state(p).get("_stamp") == (self.floor, self.turn)
            return sword_state.aggro_slots(p, n, synced)
        return [1.0] * n

    def ensure_slot_targets(self) -> None:
        """Gán `target_slot` (Ô của NGƯỜI CHƠI bị nhắm) cho từng Ô tấn công của Quái. Gán LƯỜI (khi cần xem/resolve)
        vì lúc generate_ai_actions() số Ô của turn mới có thể chưa được cập nhật. Rải đều các Ô của cùng 1 người."""
        pools: dict = {}
        for e in self.enemies.values():
            if e["hp"] <= 0:
                continue
            for a in (e.get("slot_actions") or []):
                if not self._is_off_action(a) or a.get("target_slot") is not None:
                    continue
                pid = a.get("target_id")
                if pid not in self.players:
                    continue
                n = max(1, self.slots_total(pid))
                w = self._slot_aggro(pid)
                if len(set(w)) > 1:   # 🎯 Aggro: có Ô nặng/nhẹ hơn -> bốc CÓ TRỌNG SỐ từng đòn (không dùng túi xoay vòng, kẻo Aggro bị chia đều)
                    a["target_slot"] = random.choices(range(n), weights=w)[0] if sum(w) > 0 else random.randrange(n)
                    continue
                pool = pools.setdefault(pid, [])
                if not pool:
                    pool.extend(random.sample(range(n), n))
                a["target_slot"] = pool.pop()

    def set_slot_aim(self, uid, eid: int, enemy_slot=None, my_slot=None) -> bool:
        """Ô `my_slot` (0-based; None = Ô kế tiếp sắp dùng) nhắm Quái `eid`, Ô `enemy_slot` (0-based; None = tự ghép
        Ô đang nhắm ngược lại). Trả False nếu không hợp lệ."""
        p, e = self.players.get(uid), self.enemies.get(eid)
        if p is None or e is None or e["hp"] <= 0:
            return False
        k = self.slots_used.get(uid, 0) if my_slot is None else int(my_slot)
        if k >= self.slots_total(uid) or k < 0:
            return False
        if k < self.slots_used.get(uid, 0):  # Ô đã gán: chỉ đổi Ô Quái đang nhắm, không đổi sang Quái khác
            q = p.get("slot_queue") or []
            if k >= len(q) or q[k].get("target_id") != eid:
                return False
        n = len(e.get("slot_actions") or [])
        if enemy_slot is not None:
            if n <= 0:
                return False
            enemy_slot = max(0, min(n - 1, int(enemy_slot)))
        p.setdefault("slot_aims", {})[k] = (int(eid), enemy_slot)
        return True

    def next_slot_aim(self, uid):
        """(eid, enemy_slot|None) mà Ô kế tiếp của `uid` đã được nhắm trước bằng !aim; None nếu chưa/Quái đã chết."""
        p = self.players.get(uid)
        aim = ((p or {}).get("slot_aims") or {}).get(self.slots_used.get(uid, 0))
        if aim and self.enemies.get(aim[0], {}).get("hp", 0) > 0:
            return aim
        return None

    def _plan_enemy_slot(self, eid: int, e: dict, r: int, used, preview: bool = False):
        """Ô nào của Quái `eid` ra đòn ở vòng Ô `r` -> (ô, loại ghép, [pid nhắm Quái này]). Loại: "aim" | "mutual" | "free" |
        "enemy_intercept" | None. `preview=True` đọc hàng đợi/nhắm (xem trước, chưa có action), False đọc action đang resolve.
        CHẶN HỘ: một Ô KHÁC của bạn (vòng sau) đã nhắm rõ Ô Quái này VÀ nhanh hơn nó thì Ô đó được GIỮ CHỖ (reserved),
        vòng này không bị Ô khác dùng mất -> tới vòng của Ô chặn mới ra đòn và bị kéo sang Clash với nó."""
        sa = e.get("slot_actions") or []
        es_speeds = e.get("slot_speeds") or []
        cands = []
        for pid, pl in self.players.items():
            if pl["hp"] <= 0:
                continue
            if preview:
                q = pl.get("slot_queue") or []
                qa = q[r] if r < len(q) else None
                aim = (pl.get("slot_aims") or {}).get(r)
                hit = bool((qa and qa.get("target_id") == eid) or (aim and aim[0] == eid))
            else:
                a = pl.get("action")
                hit = bool(a and a.get("target_id") == eid)
            if hit:
                cands.append((-self._player_slot_speed(pl, r), pid))
        cands.sort()
        aimed, mutual = [], []
        for _, pid in cands:
            aim = (self.players[pid].get("slot_aims") or {}).get(r)
            if aim and aim[0] == eid and aim[1] is not None:
                aimed.append(aim[1])
            for j, a in enumerate(sa):
                if a and a.get("target_id") == pid and a.get("target_slot") == r:
                    mutual.append(j)
        reserved = set()
        for pid, pl in self.players.items():
            if pl["hp"] <= 0:
                continue
            for r2 in range(r + 1, self.slots_total(pid)):
                aim2 = (pl.get("slot_aims") or {}).get(r2)
                if not (aim2 and aim2[0] == eid and aim2[1] is not None):
                    continue
                if not preview:
                    q2 = pl.get("slot_queue") or []
                    if r2 >= len(q2) or q2[r2].get("target_id") != eid:
                        continue
                if slot_phase.can_intercept(self._player_slot_speed(pl, r2), self._enemy_slot_speed(e, aim2[1])):
                    reserved.add(aim2[1])
        # 🐛 FIX — Ô Quái đang NHẮM NGƯỢC lại một Ô SAU của người chơi (đối tác Clash của vòng sau) cũng phải được GIỮ CHỖ.
        # Trước đây chỉ giữ chỗ khi Ô sau nhanh hơn hẳn (chặn hộ) nên Clash thường bị vòng sớm "ăn mất": Ô tự ghép ở vòng 1
        # nhặt đúng Ô Quái này (bước "Ô chưa dùng nhỏ nhất"), đánh một chiều, rồi tới vòng của Ô kia thì Ô Quái đã dùng -> mất Clash.
        for pid, pl in self.players.items():
            if pl["hp"] <= 0:
                continue
            q2 = pl.get("slot_queue") or []
            for r2 in range(r + 1, self.slots_total(pid)):
                qa2 = q2[r2] if r2 < len(q2) else None
                aim2 = (pl.get("slot_aims") or {}).get(r2)
                if qa2 is not None:
                    will_hit = qa2.get("target_id") == eid
                else:
                    will_hit = bool(preview and aim2 and aim2[0] == eid)
                if not will_hit:
                    continue
                for j, a in enumerate(sa):
                    if a and a.get("target_id") == pid and a.get("target_slot") == r2:
                        reserved.add(j)
        my_speed = -cands[0][0] if cands else None
        j, kind = slot_phase.choose_enemy_slot(len(sa), used, aimed, mutual, reserved,
                                               my_speed=my_speed, enemy_speeds=es_speeds)
        return j, kind, [pid for _, pid in cands]

    def _pick_enemy_slot(self, eid: int, e: dict, r: int):
        used = e.setdefault("_used_slots", set())
        return self._plan_enemy_slot(eid, e, r, used)[0]

    def _apply_slot_intercept(self, eid: int, e: dict, j: int, r: int, kind, logs: list) -> None:
        """Lúc resolve, sau khi Ô Quái `j` đã được chọn cho vòng `r`:
        - CHẶN HỘ: Ô r của người chơi nhắm Ô j, Ô j đang nhắm Ô KHÁC (của họ hoặc đồng đội), Ô r nhanh hơn -> kéo đòn đó sang
          Clash với Ô r (target_id/target_slot đổi thành Ô r), Ô kia không bị đánh nữa.
        - Quái chặn ngược (kind == "enemy_intercept"): chỉ ghi log, Ô j đã đang nhắm Ô r nên Clash thường."""
        sa = e.get("slot_actions") or []
        act = sa[j] if 0 <= j < len(sa) else None
        if not act or not self._is_off_action(act):
            return
        if kind == "enemy_intercept":
            logs.append(f"⛔ Ô {j + 1} của **{e['name']}** nhanh hơn, giành Clash với Ô {r + 1} — đòn Ô {r + 1} định đánh Ô khác bị chặn!")
            return
        if kind != "aim":
            return
        order = sorted(self.players.items(), key=lambda kv: -self._player_slot_speed(kv[1], r))
        for pid, pl in order:
            aim = (pl.get("slot_aims") or {}).get(r)
            a = pl.get("action")
            if pl["hp"] <= 0 or not (aim and aim[0] == eid and aim[1] == j and a and a.get("target_id") == eid):
                continue
            if act.get("target_id") == pid and act.get("target_slot") == r:
                return
            if not slot_phase.can_intercept(self._player_slot_speed(pl, r), self._enemy_slot_speed(e, j)):
                return
            old_t, old_s = act.get("target_id"), act.get("target_slot")
            who = "Ô " + str((old_s or 0) + 1) if old_t == pid else f"{self.players[old_t]['name']} Ô {(old_s or 0) + 1}" if old_t in self.players else "đồng đội"
            act["target_id"], act["target_slot"] = pid, r
            logs.append(f"🛡️ Ô {r + 1} của **{pl['name']}** (⚡{self._player_slot_speed(pl, r)}) CHẶN HỘ {who}: "
                        f"đòn của Ô {j + 1} (⚡{self._enemy_slot_speed(e, j)}) **{e['name']}** bị kéo sang Clash với Ô {r + 1}!")
            return

    def _find_attackers(self, uid, my_slot: int) -> list:
        """[(speed, eid, ô_quái)] mọi Ô Quái đang nhắm ĐÚNG Ô `my_slot` của `uid`, nhanh nhất trước."""
        self.ensure_slot_targets()
        out = []
        for eid, e in self.enemies.items():
            if e["hp"] <= 0:
                continue
            for j, a in enumerate(e.get("slot_actions") or []):
                if self._is_off_action(a) and a.get("target_id") == uid and a.get("target_slot") == my_slot:
                    out.append((self._enemy_slot_speed(e, j) or 0, eid, j))
        out.sort(key=lambda t: (-t[0], t[1], t[2]))
        return out

    def apply_aim_clauses(self, uid, clauses: list) -> tuple[list, list]:
        """Áp các mệnh đề từ slot_phase.parse_aim_spec(). Trả (dòng_thành_công, dòng_lỗi)."""
        p = self.players.get(uid)
        if p is None:
            return [], ["Bạn không ở trong trận."]
        ok, err = [], []
        total, used = self.slots_total(uid), self.slots_used.get(uid, 0)
        aims = p.setdefault("slot_aims", {})

        def first_free():
            return next((k for k in range(used, total) if k not in aims), None)

        for c in clauses:
            op = c["op"]
            if op == "clear":
                ks = c["mine"] if c.get("mine") is not None else list(aims)
                gone = [k for k in ks if aims.pop(k, None) is not None]
                ok.append(f"🧹 Bỏ nhắm Ô {', '.join(str(k + 1) for k in gone)}." if gone else "🧹 Không có Ô nào đang nhắm.")
            elif op == "auto":
                n = 0
                for k in range(used, total):
                    if k in aims:
                        continue
                    att = self._find_attackers(uid, k)
                    if att and self.set_slot_aim(uid, att[0][1], att[0][2], k):
                        n += 1
                        ok.append(f"↩️ Ô {k + 1} nhắm trả Q{att[0][1]}.Ô{att[0][2] + 1} (⚡{att[0][0]}).")
                if not n:
                    err.append("auto: không có Ô trống nào đang bị Quái nhắm.")
            elif op in ("aim", "cover"):
                ks = c.get("mine")
                if ks is None:
                    k0 = first_free()
                    if k0 is None:
                        err.append("Không còn Ô trống để nhắm."); continue
                    ks = [k0]
                if op == "cover":
                    m = c["of"]
                    if m < 0 or m >= total:
                        err.append(f"Ô {m + 1} không tồn tại (bạn có {total} Ô)."); continue
                    att = self._find_attackers(uid, m)
                    if not att:
                        err.append(f"Không có Ô Quái nào đang nhắm Ô {m + 1} của bạn để chặn."); continue
                    spd, eid, es = att[0]
                else:
                    eid, es = c["eid"], c.get("es")
                    spd = None
                for k in ks:
                    if not self.set_slot_aim(uid, eid, es, k):
                        err.append(f"Ô {k + 1}: không nhắm được Q{eid}" + (f".Ô{es + 1}" if es is not None else "") + " (Ô đã dùng/không tồn tại, hoặc Quái đã gục).")
                        continue
                    line = f"🎯 Ô {k + 1} ➜ Q{eid}" + (f".Ô{es + 1}" if es is not None else " (tự ghép)")
                    if es is not None:
                        sp_k, sp_e = self._player_slot_speed(p, k), self._enemy_slot_speed(self.enemies[eid], es)
                        tgt = (self.enemies[eid].get("slot_actions") or [{}])[es] or {}
                        if tgt.get("target_id") == uid and tgt.get("target_slot") == k:
                            line += " · ⚔️ Clash"
                        elif tgt.get("target_id") is not None and self._is_off_action(tgt):
                            if slot_phase.can_intercept(sp_k, sp_e):
                                line += f" · 🛡️ CHẶN HỘ (⚡{sp_k} > ⚡{sp_e})"
                            else:
                                line += f" · ⚠️ chậm hơn (⚡{sp_k} ≤ ⚡{sp_e}) nên KHÔNG chặn được, đánh một chiều"
                    ok.append(line)
        return ok, err

    def slot_pair_info(self, uid, eid: int, my_slot=None, enemy_slot=None) -> dict | None:
        """Cặp (Ô của bạn, Ô của Quái) sẽ ra sao: Speed hai bên, Ô Quái đang nhắm Ô nào, Clash hay một chiều."""
        p, e = self.players.get(uid), self.enemies.get(eid)
        if p is None or e is None or not e.get("slot_actions"):
            return None
        self.ensure_slot_targets()
        k = self.slots_used.get(uid, 0) if my_slot is None else my_slot
        if enemy_slot is None:
            aim = (p.get("slot_aims") or {}).get(k)
            if aim and aim[0] == eid:
                enemy_slot = aim[1]
        sa = e["slot_actions"]
        if enemy_slot is None:  # tự ghép: Ô đang nhắm ngược lại Ô k của bạn, không có thì Ô 1
            enemy_slot = next((j for j, a in enumerate(sa) if a and a.get("target_id") == uid and a.get("target_slot") == k), 0)
        enemy_slot = max(0, min(len(sa) - 1, enemy_slot))
        act = sa[enemy_slot] or {}
        tgt_me = act.get("target_id") == uid
        sp_p, sp_e = self._player_slot_speed(p, k), self._enemy_slot_speed(e, enemy_slot)
        code, why = slot_phase.pair_verdict(k, act.get("target_slot"), sp_p, sp_e, tgt_me)
        return {"my_slot": k, "enemy_slot": enemy_slot, "my_speed": sp_p, "enemy_speed": sp_e, "verdict": code,
                "why": why, "enemy_action": act.get("type"), "enemy_target_slot": act.get("target_slot")}

    def slot_overview(self, uid) -> dict:
        """Cả Ô của bạn LẪN Ô của mọi Quái (Speed, loại hành động công khai, đang nhắm ai/Ô nào). KHÔNG lộ dmg/xu.
        Có thêm quan hệ ĐA CHIỀU: mỗi Ô Quái có `claimed_by` (Ô của bạn nhắm nó), `ally_claims` (đồng đội nhắm nó),
        `pair` = {"k", "kind": clash | intercept | enemy_intercept} khi Ô của bạn ghép được với nó; mỗi Ô của bạn có `pair`
        ngược lại ({"eid","slot","kind","orig"/"displaced"}) hoặc {"kind": "free", ...} khi chỉ đánh một chiều."""
        self.ensure_slot_targets()
        self.rien_player_sync()
        p = self.players.get(uid)
        if p is None:
            return {"mine": [], "enemies": []}
        total, used = self.slots_total(uid), self.slots_used.get(uid, 0)
        aims = p.get("slot_aims") or {}
        mine = []
        for k in range(total):
            aim = aims.get(k)
            _q = p.get("slot_queue") or []
            _qa = _q[k] if k < len(_q) else None
            _plan = (_qa.get("skill_name") or _qa.get("ego_name") or _qa.get("type")) if _qa else None
            mine.append({"slot": k, "speed": self._player_slot_speed(p, k), "used": k < used, "plan": _plan, "plan_kind": (_qa.get("type") if _qa else None),
                         "aim_enemy": aim[0] if aim else None, "aim_slot": aim[1] if aim else None, "pair": None})
        enemies = []
        # 📜 Prescript's Target: Rien (kẻ địch) nào đang chọn ai làm Target — dùng đánh dấu ở bảng Ô.
        _pt_by = {}   # eid của Rien -> pid Target
        for _eid, _e in self.enemies.items():
            if _e.get("equip_key") == rien_kit.RIEN_KEY and not _e.get("is_boss_part") and _e["hp"] > 0:
                _t = rien_state.state(_e).get("target")
                if _t is not None:
                    _pt_by[_eid] = _t
        live = {eid: e for eid, e in self.enemies.items() if e["hp"] > 0 and e.get("slot_actions")}
        rows = {}
        for eid, e in live.items():
            sl = []
            for j, a in enumerate(e["slot_actions"]):
                a = a or {}
                tid, ts = a.get("target_id"), a.get("target_slot")
                claimed = [k for k in range(total) if aims.get(k) and aims[k][0] == eid and aims[k][1] == j]
                allies = [(pl["name"], k) for pid, pl in self.players.items() if pid != uid and pl["hp"] > 0
                          for k, am in (pl.get("slot_aims") or {}).items() if am and am[0] == eid and am[1] == j]
                sl.append({"slot": j, "speed": self._enemy_slot_speed(e, j), "type": a.get("type"),
                           "target_name": (self.players[tid]["name"] if tid in self.players else None),
                           "target_slot": ts, "target_is_me": tid == uid, "clash_with": None, "pair": None,
                           "claimed_by": claimed, "ally_claims": allies})
            rows[eid] = sl
        # Mô phỏng từng vòng Ô bằng ĐÚNG hàm ghép của engine (_plan_enemy_slot) để bảng xem trước khớp lúc resolve.
        used_by = {eid: set() for eid in live}
        _rounds = max([self.slots_total(pid) for pid in self.players] + [0])
        for r in sorted(range(_rounds), key=lambda k: (-self._player_slot_speed(p, k), k) if k < total else (0, k)):
            for eid, e in live.items():
                j, kind, cands = self._plan_enemy_slot(eid, e, r, used_by[eid], preview=True)
                if j is None:
                    continue
                used_by[eid].add(j)
                if uid not in cands or r >= total:
                    continue
                act = e["slot_actions"][j] or {}
                on_me = act.get("target_id") == uid and act.get("target_slot") == r
                sp_me, sp_e = mine[r]["speed"], self._enemy_slot_speed(e, j)
                if kind == "enemy_intercept":
                    pk = "enemy_intercept"
                    aj = aims.get(r)
                    extra = {"displaced": aj[1] if aj else None}
                elif on_me:
                    pk, extra = "clash", {}
                elif kind == "aim" and self._is_off_action(act) and slot_phase.can_intercept(sp_me, sp_e):
                    pk = "intercept"
                    ot = act.get("target_id")
                    extra = {"orig": (self.players[ot]["name"] if ot in self.players else None, act.get("target_slot"),
                                      ot == uid)}
                else:
                    pk, extra = "free", {}
                rows[eid][j]["pair"] = {"k": r, "kind": pk, **extra}
                if pk != "free":
                    rows[eid][j]["clash_with"] = r
                mine[r]["pair"] = {"eid": eid, "slot": j, "kind": pk, "speed": sp_e, **extra}
        # Tương thích cũ: Ô Quái nhắm Ô k của bạn mà Ô k CHƯA nhắm/xếp gì -> sẽ tự ghép Clash.
        for eid, sl in rows.items():
            for x in sl:
                k = x["target_slot"]
                if x["target_is_me"] and k is not None and k < len(mine) and x["pair"] is None and not x["claimed_by"] \
                        and mine[k]["pair"] is None and mine[k]["aim_enemy"] is None and self._is_off_action({"type": x["type"]}):
                    x["clash_with"] = k
                    x["pair"] = {"k": k, "kind": "clash", "pending": True}
        _pres_by = {}   # eid Quái -> ["Rien", "Don"]: người chơi Rien/Don nào đang lấy Quái này làm Prescript's Target
        for _pp in self.players.values():
            if _pp.get("hp", 0) <= 0:
                continue
            if self._is_player_don(_pp):
                _pt_tag, _pt_eid = "Don", don_state.state(_pp).get("target")
            elif self._is_player_rien(_pp):
                _pt_tag, _pt_eid = "Rien", rien_state.state(_pp).get("target")
            else:
                continue
            if _pt_eid is not None:
                _pres_by.setdefault(_pt_eid, []).append(_pt_tag)
        for eid, e in live.items():
            _ptid = _pt_by.get(eid)
            enemies.append({"id": eid, "name": e.get("name", "???"), "slots": rows[eid], "prescript_by": _pres_by.get(eid, []),
                            "prescript_target": (self.players[_ptid]["name"] if _ptid in self.players else None),
                            "prescript_target_id": _ptid,
                            "flower": eid in ({rien_state.state(_p).get("target") for _p in self.players.values()
                                               if self._is_player_rien(_p) and _p.get("hp", 0) > 0}
                                              | {don_state.state(_p).get("target") for _p in self.players.values()
                                                 if self._is_player_don(_p) and _p.get("hp", 0) > 0})})
        mine.sort(key=lambda s: (-s["speed"], s["slot"]))
        for q in enemies:
            q["slots"] = sorted(q["slots"], key=lambda x: (-(x["speed"] or 0), x["slot"]))
        return {"mine": mine, "enemies": enemies, "prescript_on_me": [eid for eid, t in _pt_by.items() if t == uid]}

    def _player_slot_speed(self, p: dict, r: int) -> int:
        """Speed của Ô thứ r (0-based) của người chơi — tung lười lúc cần, reset mỗi turn."""
        sp = p.setdefault("slot_speeds", [])
        while len(sp) <= r:
            sp.extend(slot_phase.roll_slot_speeds(1, p.get("equip_key"), p.get("identity"), bonus=bind_speed_bonus(ensure_status(p)) + (don_state.speed_bonus(p) if self._is_player_don(p) else 0) + dungeon_gift_engine.speed_bonus(self) + mao_faust_state.speed_bonus(p) + vergilius_state.speed_bonus(p)))
        return sp[r]

    def _enemy_slot_speed(self, e: dict, r: int):
        sp = e.get("slot_speeds") or []
        return sp[r] if r < len(sp) else None

    def _generate_ai_single_action(self, extra_slot: bool = False, only=None):
        living_players = [pid for pid, p in self.players.items() if p["hp"] > 0]
        if not living_players: return 
        
        available_targets = list(living_players)
        random.shuffle(available_targets)

        # 🩸👁️ Mortenax Blade — "FACE ME" (Skill Phase 2, khiêu khích) ép TOÀN BỘ AI
        # Quái/Boss lượt này PHẢI nhắm vào ĐÚNG người đang bật cờ mortenax_face_me_active
        # (xem core/mortenax.py::activate_face_me()), bất kể pool random ở trên — chỉ
        # cần người đó CÒN SỐNG. Nếu có NHIỀU Mortenax Blade cùng bật cờ (hiếm, nhiều
        # người chơi cùng đội hình dùng chung id) -> lấy người ĐẦU TIÊN gặp trong
        # self.players (thứ tự dict, ổn định), không cố gộp/chia đều nhiều taunt.
        taunt_uid = next(
            (uid for uid, p in self.players.items()
             if p["hp"] > 0 and p.get("mortenax_face_me_active")),
            None,
        )

        for eid, enemy in self.enemies.items():
            if enemy["hp"] <= 0:
                enemy["action"] = None
                continue
                
            if only is not None and eid not in only:
                continue
            if not extra_slot:  # Cooldown chỉ giảm 1 lần/turn, không giảm lại ở các Ô phụ.
              if enemy.get("clash_cooldown", 0) > 0:
                enemy["clash_cooldown"] -= 1
              if enemy.get("ego_cooldown", 0) > 0:
                enemy["ego_cooldown"] -= 1
              _cds = enemy.get("skill_cooldowns")
              if _cds:
                for _n in list(_cds):
                    _cds[_n] = max(0, _cds[_n] - 1)
              self._enemy_form_sync(enemy)   # 💗🗡️ chốt dạng Plus/Minus theo SP (Boss QoH / Sword Rodion)

            if taunt_uid is not None:
                # Khiêu khích ép nhắm — KHÔNG tiêu tốn/xáo trộn available_targets (để
                # còn nguyên cho lượt sau nếu cờ "FACE ME" đã tắt).
                target_id = taunt_uid
            elif (story_tanks := [u for u in living_players if self.players.get(u, {}).get("taunt_priority")]) and random.random() < 0.70:
                # 🤝 Đồng minh cốt truyện (Canto 9) ưu tiên đứng trước gánh sát thương
                target_id = random.choice(story_tanks)
            else:
                _aw = [sum(self._slot_aggro(u)) / max(1, self.slots_total(u)) for u in living_players]   # 🎯 Aggro TB mỗi Ô của từng người
                if len(set(_aw)) > 1 and sum(_aw) > 0:
                    target_id = random.choices(list(living_players), weights=_aw)[0]   # có người Aggro khác 1 -> bốc có trọng số mỗi Ô tấn công
                else:
                    if not available_targets:
                        available_targets = list(living_players)
                        random.shuffle(available_targets)
                    target_id = available_targets.pop()
            if enemy.get("equip_key") == rien_kit.RIEN_KEY and not enemy.get("is_boss_part"):
                # 🕷️ Rien: Prescript's Target + rotation. Chạy begin_turn ở Ô đầu tiên (stamp chống tính 2 lần).
                if not extra_slot:
                    for _l in rien_state.begin_turn(enemy, (self.floor, self.turn), self.players, self._is_ryoshu):
                        self._pending_logs = getattr(self, "_pending_logs", []) + [_l]
                    if rien_state.state(enemy).get("furioso_turn"):   # 🖤 Procuration [Hermes] 9/9 -> sắp tung Furioso: embed aura đen (đi đường embed Shin)
                        _fur = rien_state.POWERFUL.get(rien_state.stage(enemy), "Furioso")
                        self.coin_trigger_events.append({"kind": "shin", "name": enemy["name"], "image_url": rien_kit.RIEN_AURA_URL or None,
                            "title": "🖤 Procuration [Hermes] 9/9 — Furioso!",
                            "description": f"**{enemy['name']}** tích đủ **9 Procuration [Hermes]**. Aura đen bao phủ — hắn tung **{_fur}**."})
                _pt = rien_state.choose_target(enemy, self.players, self._is_ryoshu)
                if _pt is not None:
                    target_id = _pt
            enemy["target_id"] = target_id

            # 🦾 Phần Thân (Cánh Tay Trái/Phải...) tự roll hành động RIÊNG, KHÔNG dùng
            # chung pool attack/block/evade/clash của quái thường — Phần Thân chỉ biết
            # tấn công (Đánh Thường xen kẽ Chiêu Thức riêng), xem core/boss_parts.py.
            if enemy.get("is_boss_part"):
                from core.boss_parts import roll_part_ai_action
                atk_min, atk_max = get_atk_range(enemy["identity"], ranged=False)
                enemy["action"] = roll_part_ai_action(enemy, target_id, atk_min, atk_max)
                continue

            # Quái Shi Faust được "tuỳ ý" đổi Dạng Tầm Xa/Cận Chiến mỗi lượt (không bị ràng
            # buộc như người chơi phải tự bấm nút !id//id) — random 50/50 mỗi lượt để tạo
            # cảm giác AI linh hoạt đổi lối đánh, KHÔNG ảnh hưởng gì tới các id khác.
            if enemy.get("equip_key") == "shi faust":
                enemy["ranged_form"] = random.random() < 0.5

            choices = ["attack", "attack", "attack", "block", "evade"]
            if enemy.get("clash_cooldown", 0) == 0:
                choices.extend(["clash", "clash"])
                
            choice = random.choice(choices)
            if enemy.get("equip_key") == rien_kit.RIEN_KEY:
                choice = random.choice(["attack", "clash"])   # Rien chỉ dùng skill tấn công (wiki: rotation cố định)
            elif vergilius_state.is_vergilius(enemy) or kali_state.is_kali(enemy):
                # 🧠 Vergilius / Kali bên địch luôn chủ động Clash/Attack bằng skill mạnh nhất, không phí lượt Block/Evade.
                # Vẫn tôn trọng taunt_priority của đồng minh cốt truyện để người chơi có cửa sống.
                choice = "clash" if enemy.get("clash_cooldown", 0) == 0 else "attack"
                if living_players and not (self.players.get(target_id) or {}).get("taunt_priority"):
                    # 50% ép mục tiêu yếu máu nhất, 50% chia đều để không tunnel-vision 1 người chết ngay.
                    if random.random() < 0.50:
                        target_id = min(
                            living_players,
                            key=lambda pid: self.players[pid]["hp"] / max(1, self.players[pid].get("max_hp", self.players[pid]["hp"])),
                        )
                        enemy["target_id"] = target_id
            elif self.is_event_encounter or enemy.get("is_boss_id") or enemy.get("abno_key"):
                # 🧠 Elite / Dị Thể / Boss: đánh chủ động hơn (~80% attack/clash, ~20% block/evade làm cửa phản công),
                # 40% ép mục tiêu dưới 50% HP (khi không có taunt_priority), vẫn xoay vòng CD bình thường để thắng được.
                _roll = random.random()
                if _roll < 0.20:
                    choice = random.choice(["block", "evade"])
                else:
                    choice = "clash" if (enemy.get("clash_cooldown", 0) == 0 and _roll < 0.65) else "attack"
                if living_players and not (self.players.get(target_id) or {}).get("taunt_priority") and random.random() < 0.40:
                    _weak = [
                        pid for pid in living_players
                        if self.players[pid]["hp"] < self.players[pid].get("max_hp", self.players[pid]["hp"]) * 0.50
                    ]
                    if _weak:
                        target_id = random.choice(_weak)
                        enemy["target_id"] = target_id

            # 🌲 Ryōshū AI + có Rien NGƯỜI CHƠI trên sân: có thể tung E.G.O nhắm Rien (cách DUY NHẤT Clash Crescendo/Lacrimosa).
            if choice in ["attack", "clash"] and self._is_ryoshu(enemy) and enemy.get("ego_cooldown", 0) == 0:
                _riens = [pid for pid in living_players if self._is_player_rien(self.players[pid])]
                if _riens and random.random() < 0.5:
                    _rt = random.choice(_riens)
                    _ego_act = self._roll_enemy_ego_action(enemy, _rt)
                    if _ego_act is not None:
                        enemy["target_id"] = _rt
                        enemy["action"] = _ego_act
                        enemy["ego_cooldown"] = 3
                        enemy["clash_cooldown"] = 2
                        continue
            # 🌟 Quái/Boss Id tung E.G.O (tỉ lệ tăng dần theo mốc 5 Tầng) — song song với skill thường.
            if (choice in ["attack", "clash"] and enemy.get("ego_cooldown", 0) == 0 and enemy.get("equip_key") != rien_kit.RIEN_KEY
                    and random.random() < self._enemy_ego_chance(enemy)):
                _ego_act = self._roll_enemy_ego_action(enemy, target_id)
                if _ego_act is not None:
                    enemy["action"] = _ego_act
                    enemy["ego_cooldown"] = 3
                    enemy["clash_cooldown"] = 2
                    continue
            if choice in ["attack", "clash"]:
                _skill_act = self._roll_enemy_skill_action(enemy, choice, target_id)
                if _skill_act is not None:  # ⚔️ Quái dùng SKILL thật thay vì Đánh Thường
                    enemy["action"] = _skill_act
                    if choice == "clash":
                        enemy["clash_cooldown"] = 2
                    continue
                atk_min, atk_max = get_atk_range(enemy["identity"], ranged=enemy.get("ranged_form", False))
                enemy_status = ensure_status(enemy)
                enemy_shin_active = is_shin_active(enemy_status)  # 👁️ Chụp lại TRƯỚC khi roll.
                dmg = sum(roll_with_shin(enemy_status, atk_min, atk_max) for _hit in roll_coin_hits(enemy["dice"]) if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
                dmg, mang_crit = consume_mang_crit(enemy_status, dmg)  # 望 Mang: x2 dmg, tiêu 1 stack nếu có (VD Rien).
                self._record_coin_trigger(enemy, "Đụng Độ" if choice == "clash" else "tấn công", enemy_shin_active, mang_crit, dmg)
                enemy["action"] = {"type": choice, "value": dmg, "target_id": target_id, "mang_crit": mang_crit}
                if choice == "clash":
                    enemy["clash_cooldown"] = 2
            elif choice == "block": 
                def_min, def_max = parse_range(enemy["identity"].df)
                blk = sum(roll_with_shin(ensure_status(enemy), def_min, def_max) for _hit in roll_coin_hits(enemy["dice"]) if _hit)  # 👁️ Shin. 🎯 Coin Hit 90%.
                if enemy.get("block_debuff_stacks", 0) > 0:
                    blk = max(0, int(blk * (1 - CONTEMPT_MANIFEST_BLOCK_REDUCTION)))
                    enemy["block_debuff_stacks"] -= 1
                enemy["action"] = {"type": "block", "value": blk}
            else: 
                enemy["action"] = {"type": "evade", "value": None}

    def _passive_sanity_recovery(self, entity, logs):
        if entity["sanity"] < 0:
            entity["sanity"] = min(0, entity["sanity"] + 10)
            logs.append(f"🧠 **{entity['name']}** tĩnh tâm lại, hồi phục 10 Tinh thần.")

    def _add_active_sanity(self, entity):
        if entity["sanity"] >= 0: entity["sanity"] = min(45, entity["sanity"] + 5)

    def _lose_sanity(self, entity, amount: int):
        if self._is_player_sword(entity):   # 🗡️ Rodion: Whispers of the Betrayed Knight — bị đánh SP xuống -45 thì giữ -44 (1 lần/Encounter)
            sword_state.damage_sp(entity, amount)
            return
        entity["sanity"] = max(-45, entity["sanity"] - amount)

    def _mortenax_infinite_fury_redirect(self, target_id, player):
        """"Infinite Fury" (core/mortenax.py) — gọi NGAY SAU hos_redirect_damage() ở
        MỌI điểm 1 Quái/Boss sắp trừ HP thật của `player` (đúng thứ tự đã ghi ở
        docstring mortenax.py, mục 6). Nếu có 1 Mortenax Blade KHÁC `target_id`, còn
        sống, đang Blazing Flames trong CÙNG đội hình (`self.players`) -> 50% đổi mục
        tiêu đòn này sang CHÍNH Mortenax Blade đó (mọi thành viên Dungeon khác đều tính
        là "đồng đội" của Mortenax — Dungeon không có phe địch trong nội bộ đội).

        Trả về (uid, player) MỚI để nơi gọi dùng tiếp y hệt cách hos_redirect_damage()
        đã làm — an toàn 100% (trả nguyên `target_id, player`) nếu không có Mortenax
        Blade nào đủ điều kiện, hoặc nếu roll trượt 50%."""
        for uid, p in self.players.items():
            if uid == target_id or p.get("hp", 0) <= 0:
                continue
            if not mortenax.is_mortenax(p, key_field="equip_key"):
                continue
            if mortenax.maybe_redirect_infinite_fury(player, p, target_is_ally=True):
                return uid, p
        return target_id, player

    def _maybe_bloodied_hand_effect(self, attacker_equip_key, action, target_entity, attacker_name, logs):
        if action.get("type") != "skill" or action.get("is_corrosion_skill"):
            return
        stage = action.get("bloodied_hand_stage", 1)
        if not bloodied_hand_inflicts_rupture_bleed(attacker_equip_key, stage):
            return
        if target_entity["hp"] <= 0:
            return
        target_status = ensure_status(target_entity)
        apply_bloodied_hand_rupture_bleed(target_status)
        logs.append(f"☣️ **{target_entity['name']}** bị **Rách Da (Rupture) + Chảy Máu** bởi Bloodied Hand III của **{attacker_name}**!")

    def _maybe_burn(self, attacker_identity, action, target_entity, attacker_name, logs):
        if not should_apply_flat_burn(attacker_identity, action["type"], action.get("is_corrosion", False)):
            return
        if target_entity["hp"] <= 0:
            return
        target_status = ensure_status(target_entity)
        apply_flat_burn(target_status)
        logs.append(f"🔥 **{target_entity['name']}** bị nhiễm **Thiêu Đốt** bởi đòn đánh của **{attacker_name}**!")

    # -----------------------------------------------------------------------
    # ☣️ STATUS KIT — bản Dungeon của core/battle.py::_apply_status_kit_effect(). Khác
    # PvP ở chỗ "target"/"owner" không cố định là 1 đối thủ duy nhất — nhận thẳng
    # `attacker_entity`/`target_entity` (dict, có thể là player HOẶC enemy) làm tham số
    # thay vì user_id, để dùng được cho CẢ 2 chiều (người đánh quái, quái đánh người).
    # -----------------------------------------------------------------------
    def _apply_status_kit_effect(self, effect: dict, attacker_entity: dict, target_entity: dict, logs) -> None:
        kind = effect.get("effect")
        chance = effect.get("chance")
        if chance is not None and random.random() >= chance:
            return  # Kit có "chance" (VD Boss The Black Silence/Rien) — không trúng lần này.

        target_side = effect.get("target", "enemy")
        # "ally_highest_hp" (VD Angelica) cần biết cả team — nếu attacker là player, tìm
        # đồng đội SỐNG có HP cao nhất (kể cả chính attacker); nếu không tìm được ai
        # (solo, hoặc attacker là quái không có "team đồng minh" thật) -> rơi về chính
        # attacker, giống PvP.
        if target_side == "self":
            owner = attacker_entity
        elif target_side == "ally_highest_hp":
            owner = self._highest_hp_ally(attacker_entity) or attacker_entity
        else:
            owner = target_entity
        if owner is None or owner.get("hp", 0) <= 0:
            return
        status = ensure_status(owner)
        name = owner.get("name", "???")

        if kind == "bleed":
            amt = effect.get("amount", 1)
            # 🎁 E.G.O Gift "Devotion" — nhân đôi lượng Bleed do CHÍNH NGƯỜI CHƠI gây ra
            # qua Skill/on_attack (KHÔNG áp dụng khi Quái gây Bleed lên người chơi) — xem
            # docstring dungeon_gift_engine.py::devotion_bleed_multiplier() để biết lý do
            # đây là ngoại lệ DUY NHẤT engine Gift được phép chạm thẳng vào 1 nhánh status.
            if attacker_entity in self.players.values():
                amt *= dungeon_gift_engine.devotion_bleed_multiplier(self)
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
            gain_sink(status, amt, effect.get("count"))
            logs.append(f"🌊 **{name}** nhận **{amt}** Sinking" + (f" + {effect['count']} Count" if effect.get("count") else "") + "!")
        elif kind == "sink_count":
            amt = effect.get("amount", 1)
            gain_sink(status, 0, amt)
            logs.append(f"🌊 **{name}** nhận thêm **{amt}** Sinking Count!")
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
            # (x2 dmg) ở đúng lượt roll_attack()/roll_skill()/generate_ai_actions() KẾ
            # TIẾP của chính chủ stack (xem consume_mang_crit() gọi trong các hàm đó).
            amt = effect.get("amount", 1)
            gain_mang(status, amt)
            logs.append(f"👹 **{name}** tích **{amt}** Mang (望) — đòn tới sẽ Chí Mạng (x2 dmg)!")
        elif kind == "bind":
            # ⛓️ Bind (Trói) — MỚI, hiện chỉ RYOSHU_BLADE_KIT::on_ego dùng ("Great
            # Trichiliocosm" Coin I [On Hit] Inflict 1 Bind lượt kế tiếp, xem
            # data/status_kit.py). Chỉ cộng dồn stack để hiển thị/log, giống cách
            # "bind_paralysis" của Combo Angelica/Black Silence đã làm ở trên — engine
            # KHÔNG có cơ chế khoá hành động riêng theo Bind, không tự chế thêm.
            amt = effect.get("amount", 1)
            status["bind"] = status.get("bind", 0) + amt
            logs.append(f"⛓️ **{name}** bị **Trói (Bind)** thêm **{amt}**!")

    def _apply_follow_up_bonus(self, id_key: str, skill_name: str, status: dict, dmg: int) -> tuple[int, bool]:
        """🔓 Follow-Up — bản Dungeon của core/battle.py::_apply_follow_up_bonus(). Áp
        NGAY lúc tính dmg gốc của Skill (trước khi biết trúng đích hay không), dựa theo
        "follow_up_consumer" khai báo ở data/status_kit.py (nếu id_key có khai báo và
        `skill_name` trùng đúng skill_name đó, VÀ status đang has_follow_up())."""
        consumer = get_follow_up_consumer(id_key)
        if consumer is None or consumer.get("skill_name") != skill_name:
            return dmg, False
        if not has_follow_up(status):
            return dmg, False
        bonus_percent = consumer.get("bonus_percent", 0.3)
        dmg = dmg + round(dmg * bonus_percent)
        consume_follow_up(status)
        return dmg, True

    def _highest_hp_ally(self, attacker_entity: dict) -> dict | None:
        """Tìm đồng đội (kể cả chính attacker) SỐNG có HP cao nhất trong CÙNG PHE với
        attacker_entity — dùng cho hiệu ứng 'target': 'ally_highest_hp' (VD Angelica).
        Phe Player: so trong self.players.values(). Phe Enemy: so trong
        self.enemies.values(). Trả None nếu không xác định được phe (an toàn, nơi gọi tự
        rơi về chính attacker_entity)."""
        if any(p is attacker_entity for p in self.players.values()):
            pool = [p for p in self.players.values() if p.get("hp", 0) > 0]
        elif any(e is attacker_entity for e in self.enemies.values()):
            pool = [e for e in self.enemies.values() if e.get("hp", 0) > 0]
        else:
            return None
        if not pool:
            return None
        return max(pool, key=lambda e: e.get("hp", 0))

    def _maybe_status_kit_on_skill(self, attacker_entity: dict, target_entity: dict, action: dict, logs) -> None:
        """Gọi khi 1 Skill THƯỜNG (không phải Skill Ăn Mòn/Distortion) vừa TRÚNG ĐÍCH —
        `attacker_entity` là player HOẶC enemy dict, đều có key 'identity_key'/'equip_key'
        tuỳ loại, nên thử cả 2."""
        if action.get("type") != "skill" or action.get("is_corrosion_skill"):
            return
        id_key = attacker_entity.get("identity_key") or attacker_entity.get("equip_key")
        if not id_key:
            return
        skill_name = action.get("skill_name")
        if id_key == rodion.RODION_KEY and target_entity.get("hp", 0) > 0:
            _sh = rodion.shin_on_base_skill_hit(attacker_entity, skill_name)  # 💢 Shin - Disgrace
            if _sh:
                _sst = ensure_status(target_entity)
                gain_burn(_sst, _sh["burn"]); gain_tremor(_sst, _sh["tremor"])
                logs.append(f"💢 **Shin - Disgrace** — **{target_entity.get('name', '???')}** nhận thêm {_sh['burn']} Bỏng + {_sh['tremor']} Chấn Động!")
        if action.get("follow_up_triggered"):
            name = attacker_entity.get("name", "???")
            logs.append(f"🔓 **{name}** tiêu Follow-Up — **{skill_name}** đánh mạnh hơn hẳn bình thường!")
        effects = list(get_skill_effects(id_key, skill_name)) if skill_name else []
        effects += list(get_kit(id_key).get("on_skill_hit") or [])
        for eff in effects:
            self._apply_status_kit_effect(eff, attacker_entity, target_entity, logs)
        if id_key == rodion.RODION_KEY and target_entity.get("hp", 0) > 0 \
                and rodion.amplitude_on_skill_hit(skill_name, ensure_status(target_entity)):
            logs.append(f"🔥🌋 **Amplitude Conversion** — Tremor của **{target_entity.get('name', '???')}** hoá thành **Tremor - Scorch** (nổ sẽ kèm sát thương Wrath)!")

    def _maybe_status_kit_on_ego(self, attacker_entity: dict, target_entity: dict, action: dict, logs) -> None:
        """Gọi khi 1 đòn E.G.O của attacker_entity vừa TRÚNG ĐÍCH — hiện chỉ Rien
        (on_ego trong data/status_kit.py) khai báo, Id khác no-op."""
        if action.get("type") != "ego":
            return
        id_key = attacker_entity.get("identity_key") or attacker_entity.get("equip_key")
        if not id_key:
            return
        for eff in get_kit(id_key).get("on_ego") or []:
            self._apply_status_kit_effect(eff, attacker_entity, target_entity, logs)

    def _maybe_status_kit_on_attack(self, attacker_entity: dict, target_entity: dict, action: dict, logs) -> None:
        """☣️ Bản Dungeon của core/battle.py::_maybe_status_kit_on_attack() — Đòn Đánh
        Thường của MỌI Identity đã map "on_attack" trong data/status_kit.py giờ tự động
        áp 1 hiệu ứng nhẹ khi TRÚNG ĐÍCH — dùng ĐƯỢC cho CẢ Player LẪN Quái (Quái trong
        Dungeon/Đợt Tràn Ô Nhiễm vốn đã roll random 1 Identity thật trong IDENTITY_DB
        qua core/apoc_mobs.py/core/dungeon_battle.py::_spawn_enemies(), tự thừa hưởng kit
        y hệt Identity đó không cần code riêng). Ardor Blossom CỐ Ý không khai báo
        "on_attack" (đã có can_burn/_maybe_burn() riêng, xem comment ở hàm đó) để tránh
        áp Bỏng 2 lần trên cùng 1 đòn.

        ⚔️ "Đánh Thường" gồm ĐỦ 3 dạng: `/attack` (type=="attack"), Đòn Tụ Lực `/focus`
        (vẫn giữ type=="attack", chỉ thêm variant="focus") — VÀ `/clash` (type=="clash")
        khi Clash đó dùng ĐÚNG đòn tấn công gốc (/clash không nhận skill_name, luôn roll
        theo ATK gốc). Skill THẮNG Clash (action["type"] vẫn giữ "skill") đã được
        _maybe_status_kit_on_skill() xử lý riêng, KHÔNG đi qua đây — 2 nhánh loại trừ lẫn
        nhau nên không có rủi ro áp hiệu ứng 2 lần cho cùng 1 đòn.

        `attacker_entity` là player HOẶC enemy dict — đều có key 'identity_key'/
        'equip_key' tuỳ loại, nên thử cả 2 (giống _maybe_status_kit_on_skill/on_ego)."""
        if action.get("type") not in ("attack", "clash") or action.get("is_corrosion"):
            return
        id_key = attacker_entity.get("identity_key") or attacker_entity.get("equip_key")
        if not id_key:
            return
        for eff in get_kit(id_key).get("on_attack") or []:
            self._apply_status_kit_effect(eff, attacker_entity, target_entity, logs)

    def _process_dot(self, entity, logs):
        # ⚙️ Gộp Burn/Bleed (hành vi CŨ) với 4 DoT/burst MỚI (Poison/Rupture/Tremor/Sink)
        # qua đúng 1 hàm dùng chung với core/battle.py — xem
        # core/status_effects.py::tick_all_dots(). ensure_status() đảm bảo entity["status"]
        # (dù chỉ mới có 3 key cũ hay đã persist từ save_state.json) luôn đủ 13 key trước
        # khi tick, không lỗi KeyError với 4 hiệu ứng mới.
        mao_faust_state.new_turn(entity)
        logs.extend(garion_state.new_turn(entity))
        promote_next_turn(ensure_status(entity))  # đầu lượt: hiệu ứng "lượt sau" thành hiệu lực
        ensure_status(entity)
        rien_state.tick_weapon_debuffs(entity["status"])   # Fragility theo loại / Defense Level Down do vũ khí Rien gây: hết hạn đầu lượt
        if entity.get("equip_key") == rien_kit.RIEN_KEY:
            entity["dot_taken_mult"] = rien_state.dot_taken_mult(entity)   # Phase 1: -50%, Phase 2 (the Father [Imitation]): -75% Tremor/Rupture/Sink
            if not entity.get("is_boss_part"):   # [Turn Start] Karmic, Sizzling Wound, Shin (SAU promote_next_turn nên áp thẳng vào lượt này)
                logs.extend(rien_state.turn_start_effects(entity, (self.floor, self.turn)))
        if entity.get("equip_key") == don_kit.DON_KEY and self._is_player_don(entity):
            logs.extend(don_state.turn_start_effects(entity, (self.floor, self.turn)))   # 🌸 Karmic -> Defense Down/Fragile/Clash Power Down
        tick_all_dots(entity, logs)
        entity["hp"] = max(self._hp_floor(entity), entity.get("hp", 0)) if self._hp_floor(entity) else entity.get("hp", 0)   # Rien P1: DOT cũng không xuống dưới 55%

    def force_bygone_flashback_phase(self, user_id: int) -> dict:
        """[ADMIN/OWNER] Ép NGAY 1 người chơi đang equip "the black silence" vào Phase
        FLASHBACK_DISTORTED_EGO (399 HP/6 Skill, đánh loạn xạ — "Phase 0" ngay SAU chuỗi
        Hồi Ức Angelica tử vong), BỎ QUA hoàn toàn việc phải chờ Angelica thật sự chết
        + phát xong chuỗi 7 Hồi Ức (~6-7 phút, xem data/black_silence_flashback.py) —
        dùng để Admin/Owner test nhanh 4 Phase "Image of the Bygone(s)" tiếp theo mà
        không cần dựng lại kịch bản đầy đủ mỗi lần.

        Set ĐÚNG các field mà nhánh trigger thật (resolve_turn(), ngay dưới đoạn
        "ANGELICA: HỒI ỨC THE BLACK SILENCE KHI TỬ VONG") gán, để phần còn lại của
        engine (roll_skill()/_check_phase_transition()/...) không phân biệt được đây là
        trigger thật hay bị Admin ép — CHỈ khác đúng 1 điểm: KHÔNG bật cờ
        "angelica_death_flashback_played" (không liên quan Angelica, không cần chặn lặp
        chuỗi Hồi Ức thật nếu Angelica có chết SAU lệnh này).

        Trả về dict {"ok": bool, "reason": str | None, "player": dict | None} — Cog tự
        gửi embed (dùng _build_flashback_distorted_embed()) nếu "ok" == True."""
        player = self.players.get(user_id)
        if player is None:
            return {"ok": False, "reason": "not_in_run", "player": None}
        if player["equip_key"] != BLACK_SILENCE_KEY:
            return {"ok": False, "reason": "wrong_identity", "player": None}
        if player["hp"] <= 0:
            return {"ok": False, "reason": "dead", "player": None}
        if player.get("bygone_phase") is not None:
            return {"ok": False, "reason": "already_bygone", "player": None}

        player["bygone_phase"] = "flashback_distorted"
        player["hp"] = FLASHBACK_DISTORTED_EGO["max_hp"]
        player["max_hp"] = FLASHBACK_DISTORTED_EGO["max_hp"]
        player["corroded"] = False
        return {"ok": True, "reason": None, "player": player}

    def _qoh_envy_reson(self, user_id: int) -> int:
        """🔗 Envy Reson. (wiki: số skill CÙNG hệ Envy được xếp trong lượt, gồm cả chính skill đang dùng). = 1 (chính E.G.O, hệ Envy)
        + mọi skill/Defense hệ Envy mà phe mình ĐÃ xếp trong lượt này (hàng đợi Ô + hành động hiện có). Skill QoH lấy hệ từ
        data/qoh_don_kit.py; skill đồng đội tra data/sin_affinity.py (chưa khai báo -> không tính). ⚠️ Chỉ đếm skill xếp TRƯỚC khi bấm /ego."""
        try:
            from data.sin_affinity import get_sin_affinity
        except Exception:
            get_sin_affinity = lambda *_a: None
        n = 1
        for pid, pl in self.players.items():
            if pl.get("hp", 0) <= 0:
                continue
            acts = list(pl.get("slot_queue") or [])
            cur = pl.get("action")
            if cur is not None and not any(a is cur for a in acts):
                acts.append(cur)
            for a in acts:
                t, sin = a.get("type"), None
                if t == "skill":
                    nm = a.get("skill_name")
                    sin = qoh_don_kit.ALL[nm].get("sin") if (self._is_player_qoh(pl) and nm in qoh_don_kit.ALL) else get_sin_affinity(pl.get("equip_key"), nm)
                elif t == "block" and self._is_player_qoh(pl):
                    sin = qoh_don_kit.ALL[qoh_don_kit.NAMES["D"]].get("sin")
                if sin == "envy":
                    n += 1
        return n

    def _roll_ego_qoh(self, user_id: int, target_id: int = 1) -> dict:
        """💗 QoH /ego: Awakening (SP>=0 lúc dùng) hoặc Corrosion (SP<0). Tính qua qoh_state.ego_use() (Before Attack -> 2 xu Unbreakable
        -> Attack End), rồi rải sát thương theo Atk Weight: Awakening chỉ đánh Quái; Corrosion (Indiscriminate, Targets randomly) bốc
        ngẫu nhiên cả Quái lẫn đồng đội. Sát thương THẬT áp ở resolve_turn() qua action["qoh_ego_hits"]. Tốn 30 SP, cooldown như /ego thường.
        ⚠️ /ego chỉ ghi hành động + số XEM TRƯỚC; Charge/Rupture/Sinking/Chant/hồi HP chạy THẬT ở resolve_turn() qua _qoh_ego_finalize(); Envy Reson. tính từ _qoh_envy_reson(); Magical Girl's Chant áp thật (qoh_state.apply_chant). Main target là Quái thì Clash ở resolve_turn()."""
        player = self.players[user_id]
        cd = player.get("ego_cooldown", 0)
        if cd > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd}
        alive_enemies = [eid for eid, e in self.enemies.items() if e["hp"] > 0]
        if not alive_enemies:
            return {"ok": False, "reason": "no_target"}
        corrosion = player["sanity"] < 0
        player["sanity"] = max(qoh_don_kit.SP_MIN, player["sanity"] - qoh_don_kit.EGO_COST)
        player["ego_cooldown"] = EGO_BURST_COOLDOWN
        allies = {pid: p for pid, p in self.players.items() if pid != user_id and p["hp"] > 0}
        pool = [("enemy", eid) for eid in alive_enemies] + ([("player", pid) for pid in allies] if corrosion else [])
        main = random.choice(pool) if corrosion else ("enemy", target_id if target_id in alive_enemies else alive_enemies[0])
        main_ent = self.enemies[main[1]] if main[0] == "enemy" else None
        envy = self._qoh_envy_reson(user_id)   # chỉ để XEM TRƯỚC; số thật tính lại ở resolve_turn() (đã đủ skill xếp)
        pv = qoh_state.ego_preview(player, corrosion, main[1] if main[0] == "enemy" else None, main_ent, list(allies.values()), envy=envy)
        key = qoh_don_kit.ego_key(corrosion)
        img = qoh_don_kit.IMG.get("ego_" + key) or qoh_don_kit.IMG.get("profile") or None
        name = pv["name"]
        player["action"] = {
            "type": "ego", "value": pv["damage"], "ego_name": name,
            "target_id": main[1] if main[0] == "enemy" else alive_enemies[0], "is_corrosion": corrosion,
            "dice": 2, "ego_type": "sử dụng", "ego_image_url": img,
            "qoh_ego_pending": True, "qoh_ego_main": main,
            "qoh_ego_hits": [(main[0], main[1], pv["damage"])], "qoh_ego_logs": [f"🔗 Envy Reson. {envy} (xem trước)"] + pv["logs"],
            "qoh_ego_res": {"dmg_mult": pv["dmg_mult"], "base": pv["base"], "coin": pv["coin"],
                            "cracked_pen": pv.get("cracked_pen", 0), "cracked_pen_cap": pv.get("cracked_pen_cap", 0)},
        }
        return {
            "ok": True, "damage": pv["damage"], "is_corrosion": corrosion, "target": player["action"]["target_id"],
            "ego_name": name, "ego_type": "sử dụng", "poise_bonus": 0, "ego_dice": 2, "ego_min": 0, "ego_max": pv["damage"],
            "ego_desc": qoh_don_kit.EGO_QUOTES[key] + "\n\n[Xem trước — hiệu ứng thật chạy lúc chốt lượt, Envy Reson. tính theo mọi skill đã xếp]\n" + "\n".join(pv["logs"]),
            "char_name": player["identity"].name, "image_url": img,
        }

    def _qoh_ego_finalize(self, pid: int, p: dict, act: dict, logs: list) -> None:
        """Chạy THẬT E.G.O QoH ở lúc chốt lượt: Envy Reson. đếm mọi skill đã xếp (kể cả xếp SAU khi bấm /ego), rồi chọn mục tiêu theo Atk Weight."""
        if not act.get("qoh_ego_pending"):
            return
        act["qoh_ego_pending"] = False
        corrosion = bool(act.get("is_corrosion"))
        alive_enemies = [eid for eid, e in self.enemies.items() if e["hp"] > 0]
        if not alive_enemies:
            act["qoh_ego_hits"] = []
            logs.append(f"💗 **{p['name']}** dùng E.G.O nhưng không còn Quái nào sống.")
            return
        allies = {i: q for i, q in self.players.items() if i != pid and q["hp"] > 0}
        pool = [("enemy", e) for e in alive_enemies] + ([("player", i) for i in allies] if corrosion else [])
        main = act.get("qoh_ego_main") or ("enemy", alive_enemies[0])
        if main not in pool:   # mục tiêu chính đã chết giữa chừng -> bốc lại
            main = random.choice(pool) if corrosion else ("enemy", alive_enemies[0])
        main_ent = self.enemies[main[1]] if main[0] == "enemy" else None
        envy = self._qoh_envy_reson(pid)
        res = qoh_state.ego_use(p, corrosion, main[1] if main[0] == "enemy" else None, main_ent, list(allies.values()), envy=envy)
        others = [t for t in pool if t != main]
        random.shuffle(others)
        picked = [main] + others[:max(0, res["atk_weight"] - 1)]
        act["qoh_ego_hits"] = [(k, i, res["damage"]) for k, i in picked]
        act["value"] = res["damage"]
        act["target_id"] = main[1] if main[0] == "enemy" else alive_enemies[0]
        act["qoh_ego_logs"] = [f"🔗 Envy Reson. {envy}"] + res["logs"]
        act["qoh_ego_res"] = {"dmg_mult": res["dmg_mult"], "base": res["base"], "coin": res["coin"],
                              "cracked_pen": res.get("cracked_pen", 0), "cracked_pen_cap": res.get("cracked_pen_cap", 0)}

    @staticmethod
    def _qoh_ego_attack_profile(prof, cr: dict):
        """Pha đánh một chiều sau Clash: Base Power đã trừ theo số xu nứt (Corrosion -12/xu, tối đa -24), xu nứt/xu sống đều dùng Base mới."""
        import dataclasses
        pen = int(getattr(prof, "cracked_base_penalty", 0) or 0)
        if not pen:
            return prof
        n = sum(1 for sl in (cr.get("slots") or {}).get("a", []) if sl.get("state") == "cracked")
        cut = pen * n
        cap = int(getattr(prof, "cracked_base_penalty_cap", 0) or 0)
        if cap:
            cut = min(cut, cap)
        return dataclasses.replace(prof, base_power=prof.base_power - cut, cracked_base_penalty=0, cracked_base_penalty_cap=0)

    def _qoh_ego_clash_ally(self, pid: int, p: dict, act: dict, ally_id: int, logs: list, clash_scenes: list) -> bool:
        """⚔️ E.G.O Corrosion (Indiscriminate) bốc trúng ĐỒNG ĐỘI làm mục tiêu chính: Clash với Defense (Guard/Evade) của người đó nếu họ đang thủ.
        Đồng đội thắng/hòa -> không bị đánh. QoH thắng -> đánh như thường. Không thủ -> trả False (đánh một chiều)."""
        ally = self.players.get(ally_id)
        if ally is None or ally.get("hp", 0) <= 0 or ally is p:
            return False
        a_act = ally.get("action")
        if not a_act or a_act.get("type") not in ("block", "evade"):
            return False
        meta = act.get("qoh_ego_res") or {}
        name = act.get("ego_name", "E.G.O")
        U = clash_bridge.COIN_UNBREAKABLE
        prof_a = clash_bridge.SkillProfile(name=name, base_power=int(meta.get("base", 0)), coin_power=int(meta.get("coin", 0)),
                                           coin_types=[U, U], damage_type="blunt",
                                           offense_level=qoh_don_kit.ego_offense_level(True),
                                           cracked_base_penalty=int(meta.get("cracked_pen", 0)),
                                           cracked_base_penalty_cap=int(meta.get("cracked_pen_cap", 0)))
        act["dice"], act["coin_types"], act["buff_mult"] = 2, ["unbreakable", "unbreakable"], float(meta.get("dmg_mult", 1.0))
        if a_act["type"] == "evade":
            d = dict(get_evade_skill(ally.get("equip_key")))
        else:
            d = self._guard_skill_for(ally)
        if d:
            prof_b = clash_bridge.defense_profile(d)
        else:
            lo, hi = get_def_range(ally["identity"])
            prof_b = clash_bridge.make_profile("Block", ally.get("dice", 1), lo, hi)
        bonus_a = offense_level_power_bonus(self.offense_levels.get(pid, 1), 1)
        bonus_b = offense_level_power_bonus(self.offense_levels.get(ally_id, 1), 1)
        logs.append(f"⚔️ **CLASH!** E.G.O **{name}** của **{p['name']}** (Indiscriminate) va chạm với phòng thủ của **{ally['name']}**!")
        cr = clash_bridge.run_clash(prof_a, prof_b, _clash_sanity(p, act), _clash_sanity(ally, a_act), power_bonus_a=bonus_a, power_bonus_b=bonus_b)
        rt = clash_bridge.rounds_text(cr, p["name"], ally["name"])
        if rt:
            logs.append(f"🎲 **Va Chạm Coin (E.G.O vs {a_act['type']}):** {rt}")
        if cr["winner"] == "a":
            dmg = self._clash_attack(p, act, ally, self._qoh_ego_attack_profile(prof_a, cr), cr, "a", is_winner=True)
            tid, tp = hos_redirect_damage(self, ally_id, ally)
            dmg = consume_shield(ensure_status(tp), dmg)
            tp["hp"] = mortenax.apply_player_hit(tp, dmg, key_field="equip_key")
            logs.append(f"💗 **{p['name']}** thắng Clash, E.G.O trúng **{tp['name']}**, gây **{dmg}** sát thương!")
            if tp["hp"] <= 0:
                logs.append(f"💀 **{tp['name']}** gục ngã!")
        elif cr["winner"] == "b":
            logs.append(f"🛡️ **{ally['name']}** thắng Clash, đỡ trọn E.G.O của **{p['name']}**!")
        else:
            logs.append("⚖️ HÒA CLASH! E.G.O và phòng thủ triệt tiêu lẫn nhau!")
        return True

    def _qoh_ego_clash(self, pid: int, p: dict, act: dict, r: int, is_first_slot_round: bool, logs: list, clash_scenes: list) -> bool:
        """⚔️ Clash cho mục tiêu CHÍNH của E.G.O QoH (2 xu Unbreakable, Base/Coin theo dạng: Awakening 16/+5, Corrosion 31/-12).
        Trả True nếu mục tiêu chính đã được giải xong ở đây (nơi gọi bỏ qua hit đầu). Chỉ Clash khi mục tiêu chính là QUÁI đang nhắm
        đúng người này bằng đòn tấn công, không chênh tốc quá cao; ngược lại trả False (đánh một chiều như cũ). Mục tiêu phụ luôn một chiều.
        ⚠️ Khi Clash, sát thương mục tiêu chính do engine tung xu lại (Power theo thẻ) nên có thể khác số xem trước lúc gõ /ego.
        Base Power -12 mỗi xu nứt (tối đa -24) của Corrosion và Offense Level thẻ (68/70) đã nối vào profile Clash."""
        hits = act.get("qoh_ego_hits") or []
        if not hits:
            return False
        if hits[0][0] == "player":
            return self._qoh_ego_clash_ally(pid, p, act, hits[0][1], logs, clash_scenes)
        eid = hits[0][1]
        enemy = self.enemies.get(eid)
        if enemy is None or enemy["hp"] <= 0:
            return False
        e_act = (enemy["action"] if (is_first_slot_round or enemy.get("slot_actions") is not None) else {}) or {}
        if not (e_act and self._is_off_action(e_act) and e_act.get("target_id") == pid):
            return False
        if e_act.get("target_slot") is not None and e_act.get("target_slot") != r:
            return False
        if is_unclashable_multi(e_act.get("coin_types")):
            return False
        if not slot_phase.speed_allows_clash(self._player_slot_speed(p, r), self._enemy_slot_speed(enemy, enemy.get("_active_slot", r))):
            return False
        meta = act.get("qoh_ego_res") or {}
        name = act.get("ego_name", "E.G.O")
        U = clash_bridge.COIN_UNBREAKABLE
        prof_a = clash_bridge.SkillProfile(name=name, base_power=int(meta.get("base", 0)), coin_power=int(meta.get("coin", 0)),
                                           coin_types=[U, U], damage_type="blunt",
                                           offense_level=qoh_don_kit.ego_offense_level(bool(act.get("is_corrosion"))),
                                           cracked_base_penalty=int(meta.get("cracked_pen", 0)),
                                           cracked_base_penalty_cap=int(meta.get("cracked_pen_cap", 0)))
        act["dice"] = 2
        act["coin_types"] = ["unbreakable", "unbreakable"]
        act["buff_mult"] = float(meta.get("dmg_mult", 1.0))
        e_act.update(_opp_act=act, _opp_key=p.get("equip_key"), _opp_ryoshu=False)
        dice_b = e_act.get("dice") or enemy.get("dice", 1)
        prof_b = self._clash_profile(enemy, e_act, dice_b, target=p)
        bonus_a = offense_level_power_bonus(self.offense_levels.get(pid, 1), 1)
        logs.append(f"⚔️ **CLASH!** E.G.O **{name}** của **{p['name']}** va chạm với **{enemy['name']}**!")
        cr = clash_bridge.run_clash(prof_a, prof_b, _clash_sanity(p, act), _clash_sanity(enemy, e_act), power_bonus_a=bonus_a, power_bonus_b=0)
        dmg_a = dmg_b = 0
        if cr["winner"] in ("a", "b"):
            dmg_a = self._clash_attack(p, act, enemy, self._qoh_ego_attack_profile(prof_a, cr), cr, "a", is_winner=(cr["winner"] == "a"))
            dmg_b = self._clash_attack(enemy, e_act, p, prof_b, cr, "b", is_winner=(cr["winner"] == "b"))
        _img = lambda ent: getattr(ent["identity"], "clash_image_url", None) or ent["identity"].image_url
        clash_scenes.append({
            "actor_a_name": p["name"], "actor_b_name": enemy["name"],
            # Clash (vòng giữ ảnh cũ) -> embed IDLE riêng -> embed tung lại xu (ảnh E.G.O)
            "actor_a_image": self._don_idle(p, _img(p)), "actor_b_image": _img(enemy),
            "idle_embed_a": {"image_url": qoh_don_kit.ego_idle_image(bool(act.get("is_corrosion"))) or self._don_idle(p, _img(p)), "title": f"💗 {name}", "description": f"**{p['name']}** tụ lực…"},
            "final_image_a": qoh_don_kit.ego_attack_image(bool(act.get("is_corrosion"))) or None,
            "ego_quote": qoh_don_kit.ego_quote_payload(bool(act.get("is_corrosion"))),   # 💬 thoại hiện sau idle (combat.py)
            "action_name": f"**E.G.O: {name}**", "dice_a": 2, "dice_b": dice_b,
            "rounds": cr["rounds"], "winner": cr["winner"], "remaining_a": cr["remaining_a"], "remaining_b": cr["remaining_b"],
            "actor_a_hp": p.get("hp", 0), "actor_a_max_hp": p.get("max_hp", 0), "actor_a_sanity": p.get("sanity", 0),
            "actor_a_status": dict(ensure_status(p)), "actor_a_id_key": p.get("equip_key"), "rien_shin_a": False, "hurt_image_a": _don_hurt_flag(p),
            "actor_b_hp": enemy.get("hp", 0), "actor_b_max_hp": enemy.get("max_hp", 0), "actor_b_sanity": enemy.get("sanity", 0),
            "actor_b_status": dict(ensure_status(enemy)), "actor_b_id_key": enemy.get("equip_key"), "rien_shin_b": _rien_shin_flag(enemy), "hurt_image_b": _don_hurt_flag(enemy),
            "actor_a_dmg_roll": act.get("value", 0), "actor_b_dmg_roll": e_act.get("value", 0),
            "engine": "v2", "clash_count": cr["clash_count"], "cancelled": cr["cancelled"], "slots": cr["slots"],
            "profile_a": cr["profile_a"], "profile_b": cr["profile_b"], "attacks": dict(cr.get("attacks", {})),
            "effects": {"a": list(act.get("effect_logs") or []), "b": list(e_act.get("effect_logs") or [])},
        })
        if cr["winner"] == "a":
            logs.append(f"🏆 **{p['name']}** THẮNG CLASH bằng E.G.O **{name}**! Gây **{dmg_a}** sát thương lên **{enemy['name']}**!")
            enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - dmg_a)
            self._lose_sanity(enemy, 15)
            self._add_active_sanity(p)
            e_act["type"] = "cancelled"
            if dmg_b > 0:   # xu Unbreakable của bên thua vẫn đánh ra
                tid, tp = hos_redirect_damage(self, pid, p)
                dmg_b = consume_shield(ensure_status(tp), dmg_b)
                tp["hp"] = mortenax.apply_player_hit(tp, dmg_b, key_field="equip_key")
                logs.append(f"🛡️ **Unbreakable Coin!** Dù thua Clash, **{enemy['name']}** vẫn gây **{dmg_b}** sát thương bằng xu nứt.")
        elif cr["winner"] == "b":
            logs.append(f"💀 **{p['name']}** THUA CLASH! E.G.O bị quật ngược, nhận **{dmg_b}** sát thương!")
            tid, tp = hos_redirect_damage(self, pid, p)
            dmg_b = consume_shield(ensure_status(tp), dmg_b)
            tp["hp"] = mortenax.apply_player_hit(tp, dmg_b, key_field="equip_key")
            self._lose_sanity(p, 10)
            self._add_active_sanity(enemy)
            e_act["type"] = "cancelled"
            if dmg_a > 0:   # xu Unbreakable nứt của E.G.O vẫn đánh ra (Power cố định 1)
                enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - dmg_a)
                logs.append(f"🛡️ **Unbreakable Coin!** Dù thua Clash, E.G.O vẫn gây **{dmg_a}** sát thương lên **{enemy['name']}** bằng xu nứt.")
        else:
            logs.append("⚖️ HÒA CLASH! E.G.O và đòn của Quái triệt tiêu lẫn nhau!")
            e_act["type"] = "cancelled"
        if enemy["hp"] <= 0:
            logs.append(f"💀 **{enemy['name']}** gục ngã!")
        return True

    def _roll_ego_mortenax(self, user_id: int, target_id: int = 1) -> dict:
        """Mirror ĐÚNG core/battle.py::_roll_ego_mortenax() — 2 nhánh biến hình/EGO2,
        chỉ khác Dungeon có target_id (số thứ tự Quái) thay vì opponent_id() cố định.

        EGO2 "Tenax Per Ignem" ở đây CHỈ set action["mortenax_split_aoe"]=True + danh
        sách "mortenax_aoe_targets" (toàn bộ Quái còn sống) — sát thương THẬT (chia
        đều, trừ HP từng Quái) được resolve_turn() xử lý riêng ở khối action["type"]==
        "ego" (xem nhánh rẽ `if action.get("mortenax_split_aoe")` đã thêm ở đó)."""
        player = self.players[user_id]

        if not mortenax.is_transformed(player, key_field="equip_key"):
            if not mortenax.can_transform_awaken(player, key_field="equip_key"):
                return {"ok": False, "reason": "conditions_not_met"}
            mortenax.apply_transform(player)
            player["action"] = {"type": "ego_transform", "value": 0, "target_id": target_id}
            return {
                "ok": True, "transformed": True, "damage": 0,
                "ego_name": "Fornax Ex Corpore", "char_name": player["identity"].name,
                # 🔥 Ảnh "vừa biến hình" — mirror ĐÚNG core/battle.py::_roll_ego_mortenax(),
                # cogs/combat.py::ego() đọc thẳng result["image_url"] để set ảnh embed /ego
                # (xem data/identities.py::phase2_image_urls["transition"]).
                "image_url": player["identity"].phase2_image_urls.get("transition"),
            }

        cd_remaining = player.get("mortenax_ego2_cooldown", 0)
        if cd_remaining > 0:
            return {"ok": False, "reason": "cooldown", "cooldown_remaining": cd_remaining}

        spend_result = mortenax.spend_bloodfire_for_skill_cost(player, mortenax.EGO2_HP_COST)
        if spend_result is None:
            # ⚠️ Đã vá: hàm trên KHÔNG trừ gì cả (kể cả Huyết Hỏa) nếu không đủ trả.
            return {"ok": False, "reason": "not_enough_hp"}
        hp_to_deduct, bloodfire_used = spend_result
        player["hp"] -= hp_to_deduct
        # 🩸 HP thật mất để trả phí EGO2 cũng tính vào Huyết Hỏa — mirror ĐÚNG bản vá ở
        # battle.py::roll_ego() (nhánh Mortenax Blade).
        mortenax.add_bloodfire(player, hp_to_deduct, key_field="equip_key")
        player["mortenax_ego2_cooldown"] = mortenax.EGO2_COOLDOWN

        alive_enemy_ids = [eid for eid, e in self.enemies.items() if e["hp"] > 0]
        per_target_dmg = mortenax.split_ego2_damage(len(alive_enemy_ids))
        # 🎨 BUGFIX — trước đây "phase2_ego" (data/egos.py::EGO_DB["mortenax blade"])
        # có field "image_url" riêng cho Tenax Per Ignem, nhưng KHÔNG hề được đọc ở
        # ĐÂU CẢ trong toàn bộ resolve_turn()/embed /ego — dù người dùng có sửa link
        # thành ảnh thật thì vẫn KHÔNG BAO GIỜ hiển thị. Tra thẳng ở đây rồi nhét vào
        # cả (1) dict trả về (để cogs/combat.py::ego() set ảnh embed "Kích hoạt EGO"
        # ngay lúc gõ lệnh, giống hệt cách nhánh "vừa biến hình" ở trên đã làm) VÀ
        # (2) player["action"] (để nhánh mortenax_split_aoe ở resolve_turn() dùng làm
        # ảnh actor_group_images thay vì tái dùng ảnh Attack chung chung).
        ego2_image_url = get_ego_skill(player["equip_key"]).get("phase2_ego", {}).get("image_url")
        player["action"] = {
            "type": "ego", "value": per_target_dmg, "ego_name": "Tenax Per Ignem",
            "target_id": target_id, "mortenax_split_aoe": True,
            "mortenax_aoe_targets": alive_enemy_ids,
            "is_corrosion": False, "dice": 1, "ego_image_url": ego2_image_url,
        }
        return {
            "ok": True, "transformed": False, "damage": per_target_dmg,
            "num_targets": len(alive_enemy_ids), "bloodfire_used": bloodfire_used,
            "ego_name": "Tenax Per Ignem", "char_name": player["identity"].name,
            "image_url": ego2_image_url,
        }

    def _clash_profile(self, owner: dict, act: dict, dice: int, target: dict | None = None):
        """SkillProfile cho 1 action. Có dmg_min/dmg_max (Attack/Skill của người chơi) -> dùng
        khoảng đó; không có (Quái, EGO...) -> `value` chia đều cho số xu (Coin Power 0), tức
        sát thương giữ nguyên như đã roll."""
        n = max(1, int(dice or 1))
        name = act.get("skill_name") or act.get("ego_name") or "Đòn đánh"
        if act.get("dmg_min") is not None:
            lo, hi = act["dmg_min"], act["dmg_max"]
        else:
            lo = hi = max(1, int(act.get("value", 0) // n))
        prof = clash_bridge.make_profile(name, n, lo, hi, act.get("coin_types"))
        # 📜 [On Use] (data/skill_effects.py) — chỉ người chơi dùng Skill (Quái không có identity_key).
        if target is not None and (act.get("type") == "skill" or act.get("enemy_skill")):
            fx = self._rien_fx(owner, act.get("skill_name") or "", get_card_skill_effects(owner.get("identity_key") or owner.get("equip_key"), act.get("skill_name") or ""))
            if fx:
                mods = _fire_skill_effects(
                    "on_use", {"user": owner, "target": target, "skill_name": act.get("skill_name")}, fx)
                prof.base_power += mods.base_power
                prof.coin_power += mods.coin_power
                prof.clash_power_bonus += mods.final_power
                if mods.logs:
                    act.setdefault("effect_logs", []).extend(mods.logs)
        if target is not None and not act.get("enemy_skill") and self._is_player_rien(owner):
            self.rien_player_sync()
            _eid = self._enemy_id_of(target)
            act["_prescript_target"] = _eid is not None and rien_state.state(owner).get("target") == _eid   # Will of the Prescript
        self._rien_adjust_profile(owner, act, prof)
        if target is not None and self._is_don_skill(owner, act.get("skill_name")):
            if not act.get("enemy_skill"):
                self.rien_player_sync()
                _eid = self._enemy_id_of(target)
                act["_prescript_target"] = _eid is not None and don_state.state(owner).get("target") == _eid
            self._don_adjust_profile(owner, act, prof, target)
        if target is not None and self._is_qoh_skill(owner, act.get("skill_name")):
            self._qoh_adjust_profile(owner, act, prof, target)
        if target is not None and act.get("type") == "skill" and not act.get("enemy_skill") and "_mao" not in act:
            mao_faust_state.adjust_profile(owner, act, prof, target, *owner.get("_mao_speeds", (0, 0)))
        if act.get("type") == "skill" and garion_state.is_garion(owner):
            garion_state.adjust_profile(owner, act.get("skill_name"), prof)
        if act.get("type") == "skill" or act.get("enemy_skill"):
            kali_state.adjust_profile(owner, act.get("skill_name"), prof)
        if act.get("type") == "skill" or act.get("enemy_skill"):
            vergilius_state.adjust_profile(owner, act, prof, target)
        if act.get("type") in ("attack", "clash", "skill", "ego"):
            vergilius_state.adjust_incoming(target, prof)   # The Red Gaze: cả đòn thường lẫn Skill
        if target is not None and self._is_sword_skill(owner, act.get("skill_name")):
            self._sword_adjust_profile(owner, act, prof, target)
        if target is not None and not act.get("enemy_skill") and act.get("type") == "skill":
            self._sword_support_adjust(owner, act, prof)   # 🗡️ Support Passive của Rodion (đồng đội, Minus Coin Skill): +1 Final Power
        if target is not None and not act.get("enemy_skill") and qoh_state.chant_stacks(owner) > 0 and self._chant_charge_skill(owner, act):
            _fp, _ = qoh_state.chant_skill_bonus(owner, True)   # Magical Girl's Chant: Final Power +1 (+10% sát thương ở _clash_attack)
            prof.clash_power_bonus += _fp
            if not act.get("_chant_logged"):
                act["_chant_logged"] = True
                act.setdefault("effect_logs", []).append(f"[Magical Girl's Chant] Final Power +{_fp}, +{qoh_state.CHANT_DMG:.0%} sát thương")
        if act.get("ego_power"):   # E.G.O của quái: Base/Coin Power thật của thẻ Clash (không quy đổi từ khoảng sát thương)
            prof.base_power, prof.coin_power = act["ego_power"]
        if owner.get("pw_delta") and (act.get("enemy_skill") or act.get("type") in ("attack", "skill", "clash", "ego")):
            self._apply_enemy_pw(owner, prof)   # 📈 Scale Power của quái theo Tầng
        prof.paralyzed = max(0, int(ensure_status(owner).get("paralyze", 0)))   # Paralyze: Power của X xu đầu = 0 (wiki)
        npc_profile.apply_clash_profile(owner, prof, is_defense=act.get("type") in ("block", "evade"))
        return prof

    @staticmethod
    def _is_ryoshu(entity: dict) -> bool:
        n = str(getattr(entity.get("identity"), "name", "") or "").lower()
        return "ryōshū" in n or "ryoshu" in n or "ryōshu" in n

    # ---------- 🕷️ Rien do NGƯỜI CHƠI cầm: Prescript's Target = một QUÁI ----------
    def _is_player_rien(self, e) -> bool:
        return e is not None and any(e is p for p in self.players.values()) \
            and (e.get("equip_key") or e.get("identity_key")) == rien_kit.RIEN_KEY

    # ---------- 🌸 Don Quixote [The Index Proxy - Effloresced E.G.O::Procuration] do NGƯỜI CHƠI cầm ----------
    def _is_player_don(self, e) -> bool:
        return e is not None and any(e is p for p in self.players.values()) \
            and (e.get("equip_key") or e.get("identity_key")) == don_kit.DON_KEY

    def _clash_round_img(self, p, default):
        """Ảnh ở các embed VÒNG Clash của bên người chơi: QoH -> ảnh ATTACK theo dạng Plus/Minus; id khác như _don_idle (Don idle...)."""
        if self._is_player_qoh(p):
            return qoh_state.image_for(p, "attack") or self._don_idle(p, default)
        return self._don_idle(p, default)

    def _qoh_skill_final_img(self, p, act, action_image):
        """Ảnh embed KẾT QUẢ (tung lại xu) của QoH khi dùng skill: ảnh thẻ Skill (qoh_state.skill_image; trống -> action_image đã rơi về Attack). Id khác -> None (giữ logic cũ)."""
        if self._is_player_qoh(p) and (act or {}).get("type") == "skill":
            return action_image or None
        return None

    def _don_idle(self, e, default):
        """Ảnh idle của Don theo trạng thái (Shin > Effloresced > thường); không phải Don / chưa điền URL -> `default`."""
        if vergilius_state.is_vergilius(e):
            return vergilius_state.image_for(e, "idle") or default
        if kali_state.is_kali(e):
            return kali_state.image_for(e, "idle") or default
        if self._is_player_don(e):
            return don_state.image_for(e, "idle") or default
        if self._is_player_qoh(e):   # 💗 QoH
            return qoh_state.image_for(e, "idle") or default
        return default

    def _don_image_events(self, p: dict, eff_before: bool, shin_before: bool) -> None:
        """Cutscene mở còng khi VÀO Effloresced + ảnh Shin khi vừa nhận Shin (心) - Procuration (URL: data/don_kit.py::IMG)."""
        s = don_state.state(p)
        if s["effloresced"] and not eff_before:
            self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "image_url": don_kit.IMG["transition"] or None,
                "title": "🌸 Effloresced E.G.O::Procuration",
                "description": f"**{p['name']}** mở còng, tháo hai tay — bước vào **Effloresced E.G.O::Procuration**!"})
        if s["shin"] and not shin_before:
            self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "image_url": don_kit.IMG["shin"] or None,
                "title": "👁️ Shin (心) - Procuration",
                "description": f"**{p['name']}** đạt Unlock III — nhận **Shin (心) - Procuration**!"})

    def _is_don_skill(self, e, name) -> bool:
        return bool(name) and name in don_kit.ALL and self._is_player_don(e)

    def _guard_skill_for(self, player: dict):
        if self._is_player_sword(player):
            return sword_state.defense_for(player)   # 🗡️ Blessing: The Knight's Faith (Guard) / Despair: Weathered Pride (Counter)
        if self._is_player_qoh(player):
            return qoh_don_kit.defense_for(qoh_state.form(player))   # 💗 Rapid Chant [Clashable Guard]
        if self._is_player_don(player):
            return don_kit.defense_for(don_state.form(player))   # Guard (thường) / Compulsory Unlock Counter (Effloresced)
        return get_guard_skill(player.get("equip_key"))

    def _kali_player_sync(self) -> list[str]:
        out = []
        for p in [*self.players.values(), *self.enemies.values()]:
            if not kali_state.is_kali(p) or p.get("hp", 0) <= 0:
                continue
            logs, events = kali_state.begin_turn(p, (self.floor, self.turn))
            out += logs
            for ev in events:
                img, title = (("shin", "👁️ Shin (心) - The Red Mist") if ev == "shin"
                              else ("transition", "🩸 E.G.O Manifested: The Red Mist"))
                self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "title": title,
                                                 "image_url": kali_kit.IMG[img] or None,
                                                 "description": f"**{p['name']}** — {title}"})
        return out

    def _vergilius_player_sync(self) -> list[str]:
        out = []
        for side in (self.players, self.enemies):
            allies = list(side.values())
            for p in allies:
                if not vergilius_state.is_vergilius(p) or p.get("hp", 0) <= 0:
                    continue
                logs, events = vergilius_state.begin_turn(p, (self.floor, self.turn), allies)
                out += logs
                for ev in events:
                    img, title = (("shin", "👁️ Shin (心) - The Red Gaze") if ev == "shin"
                                  else ("transition", "🩸 Effloresced E.G.O::Lavacrum Sanguinis"))
                    self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "title": title,
                                                     "image_url": vergilius_kit.IMG[img] or None,
                                                     "description": f"**{p['name']}** — {title}"})
        return out

    def _don_player_sync(self) -> list[str]:
        out = []
        for p in self.players.values():
            if not self._is_player_don(p) or p.get("hp", 0) <= 0:
                continue
            st = ensure_status(p)
            _at = (p.get("action") or {}).get("type")
            disabled = bool(_at in ("stagger_skip", "staggered", "frozen")            # đang Stagger / bị khoá lượt
                            or (PANIC_LOCKS_SKILLS and p.get("sanity", 0) <= -20)      # Panic (cùng ngưỡng khoá skill của bot)
                            or p.get("corroded"))                                      # E.G.O Corrosion
            _eff0, _shin0 = don_state.state(p)["effloresced"], don_state.state(p)["shin"]
            bt = don_state.begin_turn(p, (self.floor, self.turn), self.enemies, disabled=disabled)
            self._don_image_events(p, _eff0, _shin0)   # 🎬 cutscene Effloresced / ảnh Shin
            out += bt
            don_state.choose_enemy_target(p, self.enemies)
            if bt and not disabled:
                _tgt = don_state.state(p).get("target")
                _tn = self.enemies[_tgt]["name"] if (_tgt is not None and _tgt in self.enemies) else None
                self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "image_url": don_kit.IMG.get("prescript") or getattr(rien_kit, "RIEN_PRESCRIPT_URL", "") or None,
                    "title": "📜 Prescript", "description": don_state.device_directive(p, _tn, f"Q{_tgt}" if _tgt is not None else None)})
        return out

    def _don_adjust_profile(self, owner: dict, act: dict, prof, target: dict) -> None:
        """Skill của Don: số Unlock, Mark (Final/Coin Power), Poise+Sinking, Unbreakable khi đánh Prescript's Target (Will of the Prescript không có -> chỉ 3-1 Unlock II)."""
        name = act.get("skill_name")
        self._rien_apply_phase(owner, name, prof)
        u = don_state.unlock_stage(owner)
        marked = bool(act["_don_marked"]) if "_don_marked" in act else don_state.is_marked(owner, name)
        md = don_kit.skill_mods(name, u, marked, int(owner.get("poise", 0)), int(ensure_status(target).get("sink", 0)))
        act["_don_marked"], act["_don_mods"] = marked, md
        lg = act.setdefault("effect_logs", [])
        if md["coin_power_on"]:   # Coin Power RIÊNG từng xu (3-2 xu 4: +1 mỗi Unlock, tối đa 3): engine đọc SkillProfile.coin_power_extra
            prof.coin_power_extra = {c - 1: n for c, n in md["coin_power_on"].items() if n}
            lg.append("[Coin] " + ", ".join(f"Xu {c} Coin Power +{n}" for c, n in md["coin_power_on"].items() if n))
        if md["final_power"]:
            prof.clash_power_bonus += md["final_power"]
            lg.append(f"[Skill] Final Power +{md['final_power']}")
        if md["coin_power"]:
            prof.coin_power += md["coin_power"]
            lg.append(f"[Skill] Coin Power +{md['coin_power']}")
        if marked:
            lg.append("🔷 Mark of the Prescript")

    def _don_defense_hook(self, player: dict, d: dict, prof, logs: list) -> None:
        npc_profile.apply_clash_profile(player, prof, is_defense=True)
        if mao_faust_state.is_mao(player):   # 🗡️ It Shall be Done. (Clashable Counter): +5 TSB, Strider [Mao] 3, Base Power theo Speed
            mao_faust_state.on_defense(player, d, prof, logs)
            if mao_faust_state.take_aura_triggered(player):
                self.coin_trigger_events.append({
                    "kind": "shin", "name": player["name"],
                    "image_url": mao_faust_state.aura_image_url(player) or player["identity"].image_url,
                    "action_label": "Tianjiu Star's Blade", "dmg": 0,
                    "title": "🌪️ Tianjiu Star's Blade — Trạng Thái Gió Lốc!",
                    "description": f"**{player['name']}** đã tích **{mao_faust_state.state(player)['tsb']}/20 Tianjiu Star's Blade** — Skill 3 nâng cấp thành **Cloudsplitting Manifestation**!",
                })
            return
        if self._is_player_sword(player):   # 🗡️ Defense 1/2: Coin Power theo Protecting / Final Power theo Piercing, Shield, +5 Deep Tears, xu Unbreakable
            m = sword_state.use_skill(player, d["name"])
            prof.base_power += m["base_power"]
            prof.coin_power += m["coin_power"]
            prof.clash_power_bonus += m["clash_power"] + m["final_power"]
            prof.coin_types = clash_bridge.engine_coin_types(list(sword_rodion_kit.ALL[d["name"]]["coins"]), len(prof.coin_types) or 1)
            if m["shield_pct"] > 0 and player.get("_sword_shield_turn") != (self.floor, self.turn):
                player["_sword_shield_turn"] = (self.floor, self.turn)
                g = grant_shield_percent_hp(player, m["shield_pct"])
                logs.append(f"🛡️ {d['name']}: nhận Shield {m['shield_pct']:.1%} Max HP (tổng {g})")
            logs.extend(m["logs"])
            return
        if self._is_player_qoh(player):   # 💗 Rapid Chant: Hysteria +Base Power, +4 Love/Hate Count (2 lần/lượt), 1 xu Unbreakable
            m = qoh_state.use_skill(player, d["name"])
            prof.base_power += m["base_power"]
            prof.coin_power += m["coin_power"]
            prof.clash_power_bonus += m["clash_power"]
            prof.coin_types = clash_bridge.engine_coin_types(list(qoh_don_kit.ALL[d["name"]]["coins"]), len(prof.coin_types) or 1)
            logs.extend(m["logs"])
            return
        if not self._is_player_don(player):
            return
        md = don_kit.skill_mods(d["name"], don_state.unlock_stage(player))
        prof.clash_power_bonus += md["final_power"]
        prof.coin_power += 0
        player["_don_defense"] = d["name"]
        if not player.get("_don_shield_turn") == (self.floor, self.turn) and d["name"] == don_kit.NAMES["D1"]:
            player["_don_shield_turn"] = (self.floor, self.turn)
            pct = don_state.defense_shield(player) / max(1, player.get("max_hp", 1))
            if pct > 0:
                g = grant_shield_percent_hp(player, pct)
                logs.append(f"🛡️ {d['name']}: nhận Shield {pct:.1%} Max HP (tổng {g})")

    def _don_clear_embed(self, p: dict, enemy: dict, eid) -> None:
        s = don_state.state(p)
        if s.get("_clear_shown"):
            return
        s["_clear_shown"] = True
        self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "image_url": don_kit.IMG.get("prescript_clear") or getattr(rien_kit, "RIEN_PRESCRIPT_CLEAR_URL", "") or None,
            "title": "📜 Undertake Prescript — Clear",
            "description": f"✅ **{p['name']}** hoàn thành [Device] {don_state.ROMAN[s['device']]} lên **{enemy.get('name')}** (Q{eid}) — Clear!"})

    def _don_player_hit(self, p: dict, enemy: dict, act: dict, dmg: int, logs: list | None = None) -> int:
        """Đòn một chiều/Stagger của Don (không qua _clash_attack): bonus %, Device, Target."""
        name = act.get("skill_name")
        eid = self._enemy_id_of(enemy)
        on_t = eid is not None and don_state.state(p).get("target") == eid
        is_sk = self._is_don_skill(p, name)
        marked = bool(act.get("_don_marked")) if "_don_marked" in act else (is_sk and don_state.is_marked(p, name))
        if not act.get("_aim_noted"):
            act["_aim_noted"] = True
            don_state.note_aim(p, on_t, marked=marked)
        if is_sk and not act.get("_don_dmg_applied"):
            act["_don_dmg_applied"] = True
            dmg = round(dmg * (1.0 + don_state.damage_bonus(p, name, marked)))
        if dmg > 0:
            slot = don_kit.ALL[name]["slot"] if is_sk else None
            don_state.note_hit(p, eid, enemy.get("hp", 0) - dmg <= 0, marked=marked, ego=(act.get("type") == "ego"), slot=slot)
            if don_state.device_executed(p) and don_state.state(p).get("hit_target"):
                self._don_clear_embed(p, enemy, eid)
            if is_sk:
                don_state.heal_on_base_hit(p, name, eid, use_id=id(act))
                don_state.attack_end(p, name)
        return dmg

    # ---------- 💗 Lobotomy E.G.O::In the Name of Love and Hate Don Quixote (QoH) do NGƯỜI CHƠI cầm ----------
    def _is_player_qoh(self, e) -> bool:
        return e is not None and any(e is p for p in self.players.values()) \
            and (e.get("equip_key") or e.get("identity_key")) == qoh_don_kit.QOH_KEY

    def _is_qoh_skill(self, e, name) -> bool:
        return bool(name) and name in qoh_don_kit.ALL and self._is_player_qoh(e)

    def _qoh_player_sync(self) -> list[str]:
        """Đầu lượt: Encounter Start (1 lần) + Turn Start (chốt dạng Plus/Minus theo SP, Mark lượt trước có hiệu lực)."""
        out = []
        stamp = (self.floor, self.turn)
        for p in self.players.values():
            if not self._is_player_qoh(p) or p.get("hp", 0) <= 0:
                continue
            s = qoh_state.state(p)
            if s.get("_stamp") == stamp:
                continue
            s["_stamp"] = stamp
            s["_used"] = []
            out += qoh_state.encounter_start(p)
            out += qoh_state.turn_start(p)
            for _n in qoh_don_kit.SKILLS:
                _atk_weight_mod.RUNTIME_BONUS.pop(_n, None)   # Atk Weight cộng thêm của 3-2 chỉ có hiệu lực trong lượt dùng
        return out

    def _qoh_turn_end(self, logs: list) -> None:
        """Cuối lượt: Count -1, Hysteria ±1, Arcana snap SP, hồi SP của 3-2."""
        for p in self.players.values():   # [Turn End] Magical Girl's Chant -1 (đồng đội nào cũng có thể mang)
            if qoh_state.chant_turn_end(p):
                logs.append(f"💗 Magical Girl's Chant của **{p.get('name', '?')}** đã hết")
        for p in self.players.values():
            if not self._is_player_qoh(p) or p.get("hp", 0) <= 0:
                continue
            s = qoh_state.state(p)
            logs.extend(qoh_state.turn_end(p, s.pop("_used", [])))
            s["_used"] = []
            logs.append("💗 " + qoh_state.badge(p))

    def _qoh_on_use(self, player: dict, name: str) -> None:
        m = qoh_state.use_skill(player, name)
        act = player["action"]
        act["_qoh_mods"] = m
        act.setdefault("effect_logs", []).extend(m["logs"])
        qoh_state.state(player).setdefault("_used", []).append(name)

    def _qoh_adjust_profile(self, owner: dict, act: dict, prof, target: dict) -> None:
        """Base/Coin/Clash Power từ [On Use] (Count tiêu để cộng, Hysteria...). Base/Coin gốc (kể cả Coin Power ÂM) lấy từ SKILL_POWER."""
        m = act.get("_qoh_mods")
        if not m:
            return
        prof.base_power += m["base_power"]
        prof.coin_power += m["coin_power"]
        prof.clash_power_bonus += m["clash_power"]

    def _qoh_plan_weight(self, p: dict, act: dict) -> None:
        """Ước Atk Weight cộng thêm của skill QoH để chia mục tiêu (không đổi trạng thái; [Before Attack] mới thật sự tiêu Arcana)."""
        name = act.get("skill_name")
        s = qoh_state.state(p)
        extra = int((act.get("_qoh_mods") or {}).get("atk_weight", 0))
        if name == qoh_don_kit.NAMES["3-2"]:
            extra += min(qoh_don_kit.ARCANA_MAX, s["arcana"]) + (1 if s.get("hyst_used", 0) >= qoh_don_kit.HYST_MAX else 0)
        _atk_weight_mod.RUNTIME_BONUS[name] = extra

    def _chant_charge_skill(self, owner: dict, act: dict) -> bool:
        """Skill tấn công này có nhận/tiêu Charge Count không (để Magical Girl's Chant cộng Final Power +1, +10% sát thương)."""
        if not act or not (act.get("type") == "skill" or act.get("enemy_skill")):
            return False
        if act.get("_chant_charge"):
            return True
        fx = get_card_skill_effects(owner.get("identity_key") or owner.get("equip_key"), act.get("skill_name") or "")
        return any(e.get("do") in ("gain_charge", "consume_charge") for e in (fx or []))

    def _qoh_support_hook(self, user: dict) -> None:
        """Support Passive Magical Power Charging Support: đồng đội dùng Base Attack Skill (qoh_state.support_on_base_skill)."""
        sup = next((q for q in self.players.values() if self._is_player_qoh(q) and q.get("hp", 0) > 0), None)
        if sup is None or user is sup:
            return
        uid = next((pid for pid, q in self.players.items() if q is user), None)
        allies = {pid: q for pid, q in self.players.items() if q.get("hp", 0) > 0 and q is not sup}
        lg = qoh_state.support_on_base_skill(sup, uid, allies)
        if lg and isinstance(user.get("action"), dict):
            user["action"].setdefault("effect_logs", []).extend(lg)
            user["action"]["_chant_charge"] = True   # vừa nhận Charge Count từ Support Passive -> Chant có hiệu lực

    def _qoh_before_attack(self, dealer: dict, act: dict, target: dict, res: dict, side: str, profile) -> float:
        """[Before Attack] + cộng dồn % sát thương. Trả hệ số nhân (1 + tổng %)."""
        if act.get("_qoh_ba_done"):
            return act["_qoh_dyn"]
        name = act.get("skill_name")
        m0 = act.get("_qoh_mods") or {}
        cracked = sum(1 for s in ((res or {}).get("slots") or {}).get(side, []) if s.get("state") == "cracked")
        single = sum(1 for v in self.enemies.values() if v.get("hp", 0) > 0) <= 1
        ba = qoh_state.before_attack(dealer, name, single, cracked)
        profile.base_power += ba["base_power"]
        _atk_weight_mod.RUNTIME_BONUS[name] = int(m0.get("atk_weight", 0)) + int(ba["atk_weight"])
        bonus = (float(m0.get("dmg", 0.0)) + float(ba["dmg"]) + qoh_state.passive_bonus(dealer)
                 + qoh_state.mark_bonus(dealer, self._enemy_id_of(target)))
        act["_qoh_sub_mult"] = float(m0.get("sub_target_mult", 1.0))
        act.setdefault("effect_logs", []).extend(ba["logs"])
        act["_qoh_ba_done"], act["_qoh_dyn"] = True, 1.0 + bonus
        return 1.0 + bonus

    # ---------- 🗡️ Lobotomy E.G.O::The Sword Sharpened with Tears Rodion (Sword) do NGƯỜI CHƠI cầm ----------
    def _is_player_sword(self, e) -> bool:
        return e is not None and any(e is p for p in self.players.values()) \
            and (e.get("equip_key") or e.get("identity_key")) == sword_rodion_kit.SWORD_KEY

    def _is_sword_skill(self, e, name) -> bool:
        return bool(name) and name in sword_rodion_kit.ALL and self._is_player_sword(e)

    def _sword_player_sync(self) -> list[str]:
        """Đầu lượt: [Turn Start] đúng 1 lần/lượt (chốt dạng Blessing/Despair theo SP, cấp Sword, Tear-sharpened +Deep Tears, [Combat Start] của passive)."""
        out = []
        stamp = (self.floor, self.turn)
        for p in self.players.values():
            if not self._is_player_sword(p) or p.get("hp", 0) <= 0:
                continue
            s = sword_state.state(p)
            if s.get("_stamp") == stamp:
                continue
            s["_stamp"] = stamp
            out += sword_state.turn_start(p)
        return out

    def _mao_turn_end(self, logs: list) -> None:
        for p in self.players.values():
            if mao_faust_state.is_mao(p) and p.get("hp", 0) > 0:
                logs.append("🗡️ " + mao_faust_state.badge(p))

    def _sword_turn_end(self, logs: list) -> None:
        """Cuối lượt: Tear-sharpened mất SP / nổ -> reset + hồi 30 SP, Defense +1 Tear-sharpened, Sword hết hạn."""
        for p in self.players.values():
            if not self._is_player_sword(p) or p.get("hp", 0) <= 0:
                continue
            logs.extend(sword_state.turn_end(p, panic_or_corrosion=bool(p.get("sanity", 0) <= -20)))   # Panic = ngưỡng -20 của bot
            logs.append("🗡️ " + sword_state.badge(p))

    def _sword_on_use(self, player: dict, name: str) -> None:
        m = sword_state.use_skill(player, name)
        act = player["action"]
        act["_sword_mods"] = m
        act.setdefault("effect_logs", []).extend(m["logs"])

    def _sword_adjust_profile(self, owner: dict, act: dict, prof, target: dict) -> None:
        """Base/Coin/Clash/Final Power từ [On Use] + số phụ thuộc Sinking của mục tiêu (Coin Power +1 nếu 6+ / Final Power +1 mỗi 3)."""
        m = act.get("_sword_mods")
        if not m:
            return
        prof.base_power += m["base_power"]
        prof.coin_power += m["coin_power"]
        prof.clash_power_bonus += m["clash_power"] + m["final_power"]
        sm = sword_rodion_kit.sink_mods(act.get("skill_name"), int(ensure_status(target).get("sink", 0)))
        prof.coin_power += sm["coin_power"]
        prof.clash_power_bonus += sm["final_power"]
        if sm["coin_power"] or sm["final_power"]:
            act.setdefault("effect_logs", []).append(f"[On Use] Sinking mục tiêu: Coin Power {sm['coin_power']:+d}, Final Power {sm['final_power']:+d}")

    def _sword_before_attack(self, dealer: dict, act: dict, target: dict, profile) -> float:
        """[Before Attack] (Piercing Sword -> Sinking, Tear-sharpened nổ) + cộng dồn % sát thương. Trả hệ số nhân (1 + tổng %)."""
        if act.get("_sword_ba_done"):
            return act["_sword_dyn"]
        name = act.get("skill_name")
        m0 = act.get("_sword_mods") or {}
        passive = sword_state.passive_bonus(dealer) if name in sword_rodion_kit.SKILLS else 0.0   # tính TRƯỚC khi Tear-sharpened nổ (số stack lúc bắt đầu đòn); không áp cho Counter
        ba = sword_state.before_attack(dealer, name, target, len(profile.coin_types) or 1, per_coin=True)   # +50% nổ gán đúng XU CUỐI qua coin_hook
        act["_sword_burst"], act["_sword_had_tear"] = float(ba["burst_dmg"]), bool(ba["had_tear"])
        bonus = float(m0.get("dmg", 0.0)) + float(ba["dmg"]) + passive
        act.setdefault("effect_logs", []).extend(ba["logs"])
        act["_sword_ba_done"], act["_sword_dyn"] = True, 1.0 + bonus
        return 1.0 + bonus

    def _sinking_on_hit(self, target: dict, atk: dict, act: dict) -> None:
        """Sinking (Potency X, Count Y): MỖI LẦN bị đánh (mỗi xu gây sát thương) mất X SP cố định, Count -1; hết Count thì tan.
        Xấp xỉ: tính sau khi cả đòn xong, nên Sinking vừa gây bởi chính xu đầu của đòn này cũng kích hoạt ở các xu sau (đúng game) —
        nhưng xu gây ra nó cũng bị tính (game gốc thì không)."""
        hits = sum(1 for c in atk.get("coins", []) if c.get("damage", 0) > 0)
        if hits <= 0 or target is None:
            return
        lost, fired = sinking_hit(ensure_status(target), hits)
        if lost:
            old = int(target.get("sanity", 0))
            self._lose_sanity(target, lost)
            act.setdefault("effect_logs", []).append(
                f"🌊 [Sinking] {target.get('name', 'Mục tiêu')} bị đánh {fired} lần: mất {old - int(target.get('sanity', 0))} SP "
                f"(Count còn {ensure_status(target).get('sink_count', 0)})")

    def _sword_support_for(self, owner: dict, prof) -> dict:
        """Support Passive "For All Those Who Despair…" của Rodion: chỉ áp lên đồng đội Deploy sớm nhất còn sống (không phải Rodion),
        chỉ cho Minus Coin Skill (Coin Power < 0). SP Rodion <=-15: +1 Final Power; <=-30: thêm +15% sát thương."""
        none = {"final_power": 0, "dmg": 0.0}
        if owner is None or self._is_player_sword(owner):
            return none
        sup = next((q for q in self.players.values() if self._is_player_sword(q) and q.get("hp", 0) > 0), None)
        if sup is None:
            return none
        first = next((q for q in self.players.values() if q.get("hp", 0) > 0 and q is not sup), None)
        if first is not owner or int(getattr(prof, "coin_power", 0)) >= 0:
            return none
        return sword_rodion_kit.support_bonus(sword_state.sp(sup))

    def _sword_support_adjust(self, owner: dict, act: dict, prof) -> None:
        b = self._sword_support_for(owner, prof)
        if b["final_power"]:
            prof.clash_power_bonus += b["final_power"]
            if not act.get("_sw_sup_logged"):
                act["_sw_sup_logged"] = True
                dm = f", +{b['dmg']:.0%} sát thương" if b["dmg"] else ""
                act.setdefault("effect_logs", []).append(f"[Support Passive · Rodion] Final Power +{b['final_power']}{dm}")

    def _furioso_ryoshu_gate(self, skill_name, opp, opp_act) -> bool:
        """True = đòn KHÔNG được ghép Clash. `only_ryoshu_ego_clash` (Furioso [Crescendo] / [Lacrimosa-Crescendo]): chỉ Ryōshū dùng E.G.O.
        `only_ryoshu_clash` (Remember This, Sweetheart?): chỉ Ryōshū. Furioso-Replica không có cờ nào nên Clash như thường."""
        if not skill_name or skill_name not in rien_kit.all_names():
            return False
        _sk = rien_kit.skill(skill_name)
        if _sk.get("only_ryoshu_ego_clash"):   # Crescendo / Lacrimosa-Crescendo: chỉ E.G.O của Ryōshū
            return not (self._is_ryoshu(opp or {}) and ((opp_act or {}).get("type") == "ego" or (opp_act or {}).get("is_ego")))
        if _sk.get("only_ryoshu_clash"):       # Remember This, Sweetheart?: chỉ Ryōshū (mọi hành động)
            return not self._is_ryoshu(opp or {})
        return False

    def _enemy_id_of(self, target):
        return next((k for k, v in self.enemies.items() if v is target), None)

    def rien_player_sync(self) -> list[str]:
        """Mỗi Rien người chơi còn sống: [Turn Start] đúng 1 lần/lượt (stamp tầng+lượt) và luôn giữ Target hợp lệ
        (quái chết -> chọn lại). Gọi lười ở nhiều nơi nên idempotent. Trả log (cũng cất vào _pending_logs)."""
        out = []
        for p in self.players.values():
            if not self._is_player_rien(p) or p.get("hp", 0) <= 0:
                continue
            _bt = rien_state.begin_turn_player(p, (self.floor, self.turn), self.enemies)
            out += _bt
            rien_state.choose_enemy_target(p, self.enemies)
            if _bt:   # 📜 [Turn Start] mới của lượt này -> embed Prescript riêng (đường embed Shin như aura Hermes), 1 lần/lượt
                _tgt = rien_state.state(p).get("target")
                _tn = self.enemies[_tgt]["name"] if (_tgt is not None and _tgt in self.enemies) else None
                _tl = rien_state.target_line(p, self.enemies, tag_q=True) or "📜 Chưa có Prescript's Target."
                _dr = rien_state.device_directive(p, _tn, f"Q{_tgt}" if _tgt is not None else None)
                self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "image_url": getattr(rien_kit, "RIEN_PRESCRIPT_URL", "") or None,
                                                 "title": "📜 Prescript", "description": _tl + "\n\n" + _dr})
            self._rien_player_aura(p)   # 🖤 sang turn mới đang 9/9 -> aura đen
        out += self._don_player_sync()
        out += self._vergilius_player_sync()
        out += self._kali_player_sync()
        out += self._qoh_player_sync()
        out += self._sword_player_sync()
        if out:
            self._pending_logs = getattr(self, "_pending_logs", []) + out
        return out

    def _rien_player_aura(self, p: dict) -> None:
        """Rien NGƯỜI CHƠI: sang turn MỚI mà đang đủ 9 Procuration [Hermes] (rien_state.begin_turn_player bật furioso_turn)
        -> bắn embed aura đen (đường embed Shin, như boss) đúng 1 lần mỗi turn. Đạt 9 giữa turn thì CHƯA hiện, chờ turn sau."""
        if not self._is_player_rien(p):
            return
        s = rien_state.state(p)
        if not s.get("furioso_turn") or s.get("aura_stamp") == s.get("stamp"):
            return
        s["aura_stamp"] = s.get("stamp")
        _fur = rien_state.POWERFUL.get(rien_state.stage(p), "Furioso")
        self.coin_trigger_events.append({"kind": "shin", "name": p["name"], "image_url": rien_kit.RIEN_AURA_URL or None,
            "title": "🖤 Procuration [Hermes] 9/9 — Furioso!",
            "description": f"**{p['name']}** tích đủ **9 Procuration [Hermes]**. Aura đen bao phủ — có thể tung **{_fur}**."})

    def set_rien_target(self, uid, eid: int) -> tuple[bool, str]:
        """!prescript: Rien tự khắc Prescript lên quái `eid`. Chỉ trước khi gán Ô nào trong lượt (tránh đổi Target sau khi đã đánh)."""
        p = self.players.get(uid)
        if not self._is_player_rien(p):
            return False, "Chỉ Rien mới khắc Prescript được."
        self.rien_player_sync()
        if self.slots_used.get(uid, 0) > 0:
            return False, "Bạn đã ra đòn trong lượt này — Prescript's Target chỉ đổi được trước khi gán Ô."
        if not rien_state.set_enemy_target(p, self.enemies, eid):
            return False, f"Quái {eid} không tồn tại hoặc đã hạ."
        return True, f"📜 Đã khắc Prescript lên **{self.enemies[eid]['name']}** (Q{eid}) — xu đánh nó thành Unbreakable."

    def _rien_player_hit(self, p: dict, enemy: dict, act: dict, dmg: int, logs: list | None = None) -> int:
        """Đòn của Rien người chơi lên quái: đếm nhắm/trúng Target (Device) và nhân Grace of the Prescript. Rien khác -> dmg nguyên."""
        if self._is_player_don(p):
            return self._don_player_hit(p, enemy, act, dmg, logs)
        if not self._is_player_rien(p):
            return dmg
        eid = self._enemy_id_of(enemy)
        on_t = eid is not None and rien_state.state(p).get("target") == eid
        if not act.get("_aim_noted"):
            act["_aim_noted"] = True
            rien_state.note_aim(p, on_t)
        m = rien_state.grace_damage_mult(p, on_t)
        if m != 1.0:
            dmg = round(dmg * m)
            if logs is not None:
                logs.append(f"🕊️ Grace of the Prescript {rien_state.state(p)['grace']}: sát thương x{m:.3g}")
        if dmg > 0:
            rien_state.note_hit(p, eid, enemy.get("hp", 0) - dmg <= 0)
            if rien_state.take_clear(p):   # chỉ hiện khi Prescript [Device] của lượt này THẬT SỰ hoàn thành
                self._prescript_clear_embed(p, enemy, eid)
        return dmg

    def _prescript_clear_embed(self, p: dict, enemy: dict, eid) -> None:
        """📜 Clear: bắn embed đúng lúc Prescript [Device] của lượt HOÀN THÀNH (rien_state.take_clear(), 1 lần/lượt) — I/II: trúng Target,
        II: hoặc 4+ đòn, III: dùng đòn mạnh, IV: hạ Target. Trúng Target mà Device chưa đạt thì KHÔNG hiện.
        Block/Evade hết sát thương thì không tới đây."""
        self.coin_trigger_events.append({
            "kind": "shin", "name": p["name"], "image_url": getattr(rien_kit, "RIEN_PRESCRIPT_CLEAR_URL", "") or None,
            "title": "📜 Undertake Prescript — Clear",
            "description": f"✅ **{p['name']}** hoàn thành — {rien_state.clear_text(p, enemy.get('name'), f'Q{eid}')} — Clear!"})

    def _rien_turn_end(self, logs: list) -> None:
        """🕷️ Cuối lượt của Rien: Undertake Prescript (Grace/Fortuna/SP), Clash Power Up cho Target, hậu quả đòn mạnh.
        Chạy cho Rien là quái (Target = người chơi) VÀ Rien do người chơi cầm (Target = quái)."""
        for e in list(self.enemies.values()) + list(self.players.values()):
            _pl = self._is_player_rien(e)
            if e.get("hp", 0) <= 0 or (e.get("equip_key") or e.get("identity_key")) != rien_kit.RIEN_KEY or e.get("is_boss_part"):
                continue
            if not _pl and any(e is p for p in self.players.values()):
                continue
            _targets = self.enemies if _pl else self.players
            tgt = rien_state.state(e).get("target")
            _loss = rien_state.state(e).pop("pending_sp_loss", 0)
            if _loss:
                self._lose_sanity(e, _loss)
                logs.append(f"🕷️ [Attack End] Rien sinh Mang nên mất {_loss} SP (còn {e['sanity']})")
            out = rien_state.end_turn(e)
            logs.extend(out["logs"])
            if out.get("shin_gained"):   # Oracle Device: dùng đòn mạnh lần đầu -> nhận Shin (心) - Rien
                ensure_status(e)["rien_shin"] = True
                self.coin_trigger_events.append({"kind": "shin", "name": e["name"], "image_url": rien_kit.RIEN_SHIN_URL or None,
                    "title": "👁️ Shin (心) - Rien",
                    "description": f"**{e['name']}** nhận **Shin (心) - Rien** sau đòn mạnh đầu tiên."})
            if out.get("heal_sp"):
                e["sanity"] = min(45, e.get("sanity", 0) + out["heal_sp"])
            if out["target_power_up"] and tgt in _targets:
                queue_next_turn(ensure_status(_targets[tgt]), "power_up", out["target_power_up"])
            if out["fragile"]:
                queue_next_turn(ensure_status(e), "fragile", out["fragile"])   # wiki: 2 Fragile next turn (+20% sát thương nhận, 1 lượt)
                queue_next_turn(ensure_status(e), "power_down", out["power_down"])

    def _rien_turn_end_don(self, logs: list) -> None:
        """🌸 Cuối lượt của Don người chơi: Combat End (hồi SP theo Unlock) -> Turn End (Prescript, Grace, Unlock, Defense)."""
        alive_enemy = any(v.get("hp", 0) > 0 for v in self.enemies.values())
        for p in self.players.values():
            if not self._is_player_don(p) or p.get("hp", 0) <= 0:
                continue
            if not alive_enemy:
                don_state.note_all_dead(p)   # [Device] IV
            h = don_state.combat_end(p)
            if h:
                logs.append(f"🌸 [Combat End] Unlock {don_state.unlock_stage(p)}: hồi {h} SP")
            _eff0, _shin0 = don_state.state(p)["effloresced"], don_state.state(p)["shin"]
            out = don_state.end_turn(p, defense_used=p.pop("_don_defense", None))
            self._don_image_events(p, _eff0, _shin0)   # 🎬 cutscene Effloresced (vào ở Turn End khi nhận Unlock I)
            logs.extend(out["logs"])

    LEVEL_DAMAGE_ENABLED = True   # tắt (False) nếu cân bằng lại: bỏ chênh Offense/Defense Level khỏi sát thương

    def _level_damage_mod(self, dealer: dict, act: dict, target: dict) -> float:
        """Static modifier theo wiki: (Offense Level - Defense Level) / (|chênh| + 25). Offense Level = Level của skill Rien
        (rien_kit.offense_level) hoặc ATK Level của Identity; Defense Level = 88 với Rien (wiki), còn lại DEF Level của Identity.
        Lỗi/thiếu dữ liệu -> 0 (không đổi sát thương)."""
        if not self.LEVEL_DAMAGE_ENABLED:
            return 0.0
        try:
            if dealer.get("equip_key") == rien_kit.RIEN_KEY and act.get("skill_name") in rien_kit.all_names():
                ol = (rien_kit.offense_level(act["skill_name"], rien_kit.phase_of(dealer), rien_state.unlock_stage(dealer))
                      + rien_state.offense_level_mod(dealer))   # Mask/Sizzling -5, Offense Level Up từ Bastard Sword
            elif self._is_sword_skill(dealer, act.get("skill_name")):
                ol = sword_rodion_kit.offense_level(act["skill_name"]) + sword_state.offense_level_bonus(dealer)   # 🗡️ Rodion: 65+X, +1 mỗi Piercing Sword
            elif self._is_qoh_skill(dealer, act.get("skill_name")):
                ol = qoh_don_kit.offense_level(act["skill_name"])   # 💗 QoH: 65+X theo thẻ
            elif self._is_don_skill(dealer, act.get("skill_name")):
                ol = don_kit.offense_level(act["skill_name"]) + don_state.offense_level_bonus(dealer)   # Grace: +1 mỗi 3 Stack
            else:
                ol = identity_atk_level(dealer["identity"], ranged=dealer.get("ranged_form", False))
            dl = (rien_state.defense_level(target) if target.get("equip_key") == rien_kit.RIEN_KEY
                  else identity_def_level(target["identity"]) - int(ensure_status(target).get("def_lvl_down", 0))
                  + (don_state.defense_level_bonus(target) if self._is_player_don(target) else 0)
                  + (sword_state.defense_level_bonus(target) if self._is_player_sword(target) else 0))   # Rapier / Don Unlock +1..3: Defense Level Down; Rodion: +1 mỗi Protecting Sword
            return float(_level_dmg_mod(int(ol), int(dl)))
        except Exception:
            return 0.0

    def _flush_weight_logs(self, logs: list) -> None:
        pend = getattr(self, "_wt_pending_logs", None)
        if pend:
            logs.extend(pend)
            pend.clear()

    def _apply_weight_legacy(self, p: dict, splash_act: dict, plan: dict, logs: list) -> None:
        """Đường CŨ: mục tiêu phụ ăn số roll sẵn (act["value"]). Chỉ dùng cho AOE Coin và khi đòn chính không đi qua engine tung xu."""
        plan["done"] = True
        splash_skill_name, _vol_k, _vol_per = splash_act.get("skill_name", "Skill"), plan.get("vol_k"), plan.get("vol_per")
        _splash_tag, _sequential, splash_value = plan["tag"], plan["sequential"], plan["value"]
        _splash_beats = plan["beats"]
        if _vol_k:
            _nm = lambda _i: (self.enemies.get(_i) or {}).get("name", str(_i))
            splash_act.setdefault("effect_logs", []).append("🎯 Unfocused Volley: " + " · ".join(f"{_nm(_i)} {_k} xu" for _i, _k in _vol_k.items()))
        _splash_total = 0
        for _bi, _beat in enumerate(_splash_beats, 1):
            _parts, _dead = [], []
            for eid, splash_enemy in _beat:
                if splash_enemy["hp"] <= 0:
                    continue
                splash_frag = incoming_damage_multiplier(ensure_status(splash_enemy))
                splash_resist = self._resist_mult(p, splash_act, splash_enemy["identity"])
                _sv = splash_value if _vol_k is None else _vol_per * _vol_k.get(eid, 0)
                splash_dmg = round(_sv * splash_frag * splash_resist * mortenax.infinite_fury_squad_multiplier(self.players)
                                   * float((splash_act.get("_qoh_mods") or {}).get("sub_target_mult", 1.0))   # 💗 QoH 2-2/3-2: -50% lên mục tiêu phụ
                                   * (rien_state.unopposed_taken_mult(splash_enemy) if splash_enemy.get("equip_key") == rien_kit.RIEN_KEY else 1.0))
                splash_enemy["hp"] = max(self._hp_floor(splash_enemy), splash_enemy["hp"] - splash_dmg)
                _splash_total += splash_dmg
                _parts.append(f"**{splash_enemy['name']}** **{splash_dmg}**" + (f" ({_vol_k[eid]} xu)" if _vol_k else ""))
                if splash_enemy["hp"] <= 0:
                    _dead.append(splash_enemy["name"])
            if not _parts:
                continue
            if _sequential:
                logs.append(f"💥 **{_splash_tag}** nhịp {_bi}/{len(_splash_beats)}: **{splash_skill_name}** của **{p['name']}** "
                            f"chém {' · '.join(_parts)} — TOTAL **{_splash_total}**")
            else:
                logs.append(f"💥 **{_splash_tag}** **{splash_skill_name}** của **{p['name']}** quét cùng lúc: "
                            f"{' · '.join(_parts)} — TOTAL **{_splash_total}**")
            for _n in _dead:
                logs.append(f"💀 **{_n}** gục ngã vì sát thương lan!")

    def _apply_weight_coins(self, dealer: dict, act: dict, target: dict, atk: dict, plan: dict, is_winner: bool, type_mult: float,
                            fx=None, fx_ctx=None, picks=None, is_rien: bool = False, furioso=None) -> None:
        """⚖️ Atk Weight bằng XU THẬT (cùng lần tung với mục tiêu chính: vũ khí/crit từng xu).
        • Volley (Furioso): xu thứ n thuộc mục tiêu vol_assign[n]; mỗi mục tiêu ăn tổng sát thương CÁC XU CỦA NÓ.
        • AoE tiêu chuẩn: mọi mục tiêu phụ ăn đủ 100% các xu.
        Thua Clash: chỉ còn các xu Unbreakable đã nứt (Coin Power cố định 1) nên atk đã nhỏ sẵn -> mục tiêu phụ cũng nhận phần giảm đó.
        Sát thương xu đã gồm kháng/Fragile của mục tiêu CHÍNH nên mục tiêu phụ nhân tỉ lệ (kháng THEO VŨ KHÍ TỪNG XU + Fragile của nó
        / của mục tiêu chính). Hiệu ứng [On Hit]/[Heads Hit]/[On Kill] của skill và On Hit của vũ khí Rien chạy lên mục tiêu phụ cho
        ĐÚNG các xu của nó."""
        coins, main_id = atk.get("coins", []), plan["primary"]
        assign = plan.get("vol_assign")
        is_pl = plan.get("pool") == "players"   # Rien là boss đánh người chơi: mục tiêu phụ là người chơi
        _pool = self.players if is_pl else self.enemies
        _nm = lambda i: (_pool.get(i) or {}).get("name", str(i))
        sec_ids = [eid for beat in plan["beats"] for eid, _e in beat]
        owned = {}                       # eid -> [(vị trí xu, xu)]
        for n, c in enumerate(coins):
            if assign:
                eid = assign[n] if n < len(assign) else main_id
                c["target_id"], c["target_name"] = eid, _nm(eid)
                owned.setdefault(eid, []).append((n, c))
            else:
                for eid in sec_ids:
                    owned.setdefault(eid, []).append((n, c))
        if assign:
            main_dmg = sum(c.get("damage", 0) for _n, c in owned.get(main_id, []))
            atk["total_damage"] = main_dmg   # mục tiêu chính chỉ ăn các xu của nó
        else:
            main_dmg = atk.get("total_damage", 0)
        rs_main_act = max(0.05, 1 + clash_bridge.resist_modifier(type_mult))
        fr_main = max(0.05, incoming_damage_multiplier(ensure_status(target)))
        tag, seq = plan["tag"], plan["sequential"]
        name, skn = dealer.get("name", "?"), act.get("skill_name", "Skill")
        main_k = len(owned.get(main_id, [])) if assign else len(coins)
        main_part = f"**{target.get('name', '?')}** **{main_dmg}**" + (f" ({main_k} xu)" if assign else "")
        rows, total, out, eff = [(target.get("name", "?"), main_dmg, main_k)], main_dmg, [], []
        for bi, beat in enumerate(plan["beats"], 1):
            sec, dead = [], []
            for eid, e in beat:
                ecoins = owned.get(eid, [])
                if e["hp"] <= 0 or not ecoins:
                    if assign:   # mục tiêu đã gục: xu của nó không gây gì -> TOTAL trong embed không tính
                        for _n, c in ecoins:
                            c["dmg_shown"] = 0
                    continue
                fr_e = incoming_damage_multiplier(ensure_status(e))   # tính TRƯỚC khi [On Hit] đổi trạng thái
                rs_e_act = 1 + clash_bridge.resist_modifier(self._resist_mult(dealer, act, e["identity"]))
                raw = 0.0
                _cd = []   # sát thương từng xu lên mục tiêu phụ (để embed hiện TOTAL chạy đúng như video)
                for _n, c in ecoins:
                    wt = c.get("damage_type")
                    if wt:   # kháng theo VŨ KHÍ của từng xu (Rien)
                        rm = max(0.05, 1 + clash_bridge.resist_modifier(_resist_for_type(target["identity"], wt)))
                        rs = max(0.0, 1 + clash_bridge.resist_modifier(_resist_for_type(e["identity"], wt)))
                    else:
                        rm, rs = rs_main_act, max(0.0, rs_e_act)
                    _v = c.get("damage", 0) * (rs / rm) * (fr_e / fr_main)
                    raw += _v
                    _cd.append(_v)
                unop = rien_state.unopposed_taken_mult(e) if (not is_pl and e.get("equip_key") == rien_kit.RIEN_KEY) else 1.0
                unop *= float(act.get("_qoh_sub_mult", 1.0))   # 💗 QoH 1-2/2-2/3-2: -50% sát thương lên mục tiêu phụ
                dmg = max(1, round(raw * unop))
                if assign:   # Volley: mỗi xu thuộc đúng 1 mục tiêu -> ghi số hiển thị, dồn phần làm tròn vào xu cuối để tổng khớp `dmg`
                    _sh = [round(_v * unop) for _v in _cd]
                    if _sh:
                        _sh[-1] += dmg - sum(_sh)
                    for (_n, c), _s in zip(ecoins, _sh):
                        c["dmg_shown"] = max(0, _s)
                if is_pl:   # 🕸️ Shield + Stagger/SP như đòn thường lên người chơi
                    dmg = consume_shield(ensure_status(e), dmg)
                    e["hp"] = mortenax.apply_player_hit(e, dmg, key_field="equip_key")
                    self._lose_sanity(e, 10)
                else:
                    e["hp"] = max(self._hp_floor(e), e["hp"] - dmg)
                total += dmg
                rows.append((e["name"], dmg, len(ecoins)))
                if furioso and is_winner:   # [Clash Win] Furioso: Bleed + Bind + Fragile lượt sau lên MỌI mục tiêu bị trúng
                    _bl, _bi, _fr = furioso["win"]
                    _es = ensure_status(e)
                    _es["bleed"] = _es.get("bleed", 0) + _bl
                    queue_next_turn(_es, "bind", _bi)
                    queue_next_turn(_es, "fragile", _fr)
                    eff.append(f"↳ {e['name']}: [Clash Win] +{_bl} Bleed, {_bi} Bind, {_fr} Fragile lượt sau")
                sec.append(f"**{e['name']}** **{dmg}**" + (f" ({len(ecoins)} xu)" if assign else ""))
                # 🎯 Hiệu ứng theo xu lên mục tiêu phụ: [On Hit]/[Heads Hit] của skill + On Hit vũ khí Rien
                for _n, c in ecoins:
                    if fx:
                        _cc = {**(fx_ctx or {}), "target": e, "coin": c["coin_index"] + 1}
                        _m = _fire_skill_effects("on_hit", _cc, fx)
                        if c.get("heads"):
                            _m.merge(_fire_skill_effects("heads_hit", _cc, fx))
                        _xl = [f"↳ {e['name']}: {_l}" for _l in _m.logs]
                        eff += _xl
                        c.setdefault("hit_fx", []).extend(_xl)
                    if is_rien and picks and _n < len(picks):
                        _xl = [f"↳ {e['name']}: {_l}" for _l in rien_state.apply_weapon_hit(dealer, e, picks[_n], bool(c.get("fixed_power")))]
                        eff += _xl
                        c.setdefault("hit_fx", []).extend(_xl)
                if e["hp"] <= 0:
                    dead.append(e["name"])
                    if fx:
                        eff += [f"↳ {e['name']}: {_l}" for _l in _fire_skill_effects("on_kill", {**(fx_ctx or {}), "target": e, "coin": None}, fx).logs]
            if not sec:
                continue
            parts = ([main_part] if (bi == 1 or not seq) else []) + sec
            if seq:
                out.append(f"💥 **{tag}** nhịp {bi}/{len(plan['beats'])}: **{skn}** của **{name}** chém {' · '.join(parts)} — TOTAL **{total}**")
            else:
                out.append(f"💥 **{tag}** **{skn}** của **{name}** quét cùng lúc: {' · '.join(parts)} — TOTAL **{total}**")
            out += [f"💀 **{n}** gục ngã vì sát thương lan!" for n in dead]
        if len(rows) > 1:
            atk["weight"] = {"rows": rows, "total": total, "main": main_dmg}   # combat.py: dòng TỔNG theo từng mục tiêu
        el = act.setdefault("effect_logs", [])
        if assign:
            el.append("🎯 Unfocused Volley: " + " · ".join(f"{_nm(i)} {len(v)} xu" for i, v in owned.items()))
        if len(eff) > 8:
            eff = eff[:8] + [f"↳ … (+{len(eff) - 8} hiệu ứng lên mục tiêu phụ nữa)"]
        el.extend(eff)
        if not hasattr(self, "_wt_pending_logs"):
            self._wt_pending_logs = []
        self._wt_pending_logs.extend(out)

    def _rien_boss_plan(self, e: dict, act: dict, target: dict) -> dict:
        """Kế hoạch Atk Weight + Unfocused Volley cho Furioso của Rien là BOSS (mục tiêu = người chơi): xu 1 vào mục tiêu chính,
        các xu còn lại bốc ngẫu nhiên giữa các ô Atk Weight chọn được. Sát thương mỗi người tính từ chính các xu của họ (_apply_weight_coins)."""
        name = act.get("skill_name")
        primary = next(pid for pid, pl in self.players.items() if pl is target)
        cands = [(pid, pl) for pid, pl in self.players.items() if pid != primary and pl["hp"] > 0]
        beats = plan_weight_beats(name, primary, {"slot_weight": 1}, cands)
        beats = [[t for t in b if t[0] != primary] for b in beats]
        beats = [b for b in beats if b]
        n = max(1, rien_kit.total_tosses(name))
        pool = [primary] + [t[0] for b in beats for t in b]
        assign = [primary if i == 0 else random.choice(pool) for i in range(n)]
        k = {}
        for pid in assign:
            k[pid] = k.get(pid, 0) + 1
        beats = [[t for t in b if k.get(t[0])] for b in beats]
        beats = [b for b in beats if b]
        weight = get_atk_weight(name)
        return {"beats": beats, "tag": f"Atk Weight {weight} {weight_squares(weight)}".strip() + "!",
                "sequential": get_atk_mode(name) == MODE_SEQUENTIAL, "value": act.get("value", 0), "vol_k": k, "vol_per": None,
                "vol_assign": assign, "primary": primary, "done": False, "pool": "players"}

    def _engine_hit_wanted(self, p: dict, act: dict) -> bool:
        """Đòn KHÔNG Clash có tung lại xu thật qua engine không. NAY: MỌI skill (người chơi lẫn quái/Boss/E.G.O của quái) đều có —
        đánh một chiều không phải 'trúng luôn số roll sẵn' mà giống hệt phần đánh của bên thắng Clash: tung lại từng xu theo Sanity,
        tính [On Use] + [On Hit]/[Heads Hit]/[On Kill] (Sinking, Burn, Poise...). Chỉ khác là không có vòng Clash và không có [Clash Win]/[Clash Lose]."""
        return act.get("type") == "skill" or bool(act.get("enemy_skill"))

    def _queue_hit_scene(self, dealer: dict, act: dict, target: dict, res: dict) -> None:
        """Đòn một chiều có engine -> 1 'scene' không vòng Clash (hit_only) để combat.py dựng embed từng xu (vũ khí/On Hit)."""
        atk = (res.get("attacks") or {}).get("a")
        if not atk or not any(c.get("hit_fx") or c.get("weapon_key") for c in atk.get("coins", [])):
            return
        img = lambda ent: (getattr(ent.get("identity"), "clash_image_url", None) or getattr(ent.get("identity"), "image_url", None)) if ent.get("identity") else None
        if not hasattr(self, "_pending_hit_scenes"):
            self._pending_hit_scenes = []
        self._pending_hit_scenes.append({
            "engine": "v2", "hit_only": True, "rounds": [], "winner": "a", "attacks": {"a": atk},
            "actor_a_name": dealer.get("name", "?"), "actor_b_name": target.get("name", "?"),
            "actor_a_image": img(dealer), "actor_b_image": img(target),
            "action_name": act.get("skill_name", "Skill"), "profile_a": {"name": act.get("skill_name", "Skill")},
            "effects": {"a": list(act.get("effect_logs") or [])},
        })

    def _drain_hit_scenes(self) -> list:
        out = list(getattr(self, "_pending_hit_scenes", []) or [])
        self._pending_hit_scenes = []
        return out

    def _engine_free_hit(self, p: dict, act: dict, enemy: dict):
        """Đòn KHÔNG Clash (bypass Block / bồi lúc Stagger / xuyên Counter / đánh lén) của skill Atk Weight > 1 hoặc Furioso của Rien:
        tung xu qua engine như Clash để Atk Weight chia bằng xu thật. None = không phải skill đó (nơi gọi dùng công thức cũ)."""
        if not self._engine_hit_wanted(p, act):   # skill Rien / Atk Weight > 1 / có [On Hit] (Rien người chơi LẪN boss)
            return None
        prof = self._clash_profile(p, act, act.get("dice") or p.get("dice", 1), target=enemy)
        res = {"slots": {"a": [{"state": "alive", "coin_type": _t} for _t in prof.coin_types], "b": []}, "clash_count": 0, "rounds": []}
        dmg = self._clash_attack(p, act, enemy, prof, res, "a", is_winner=True, one_way=True)
        self._queue_hit_scene(p, act, enemy, res)
        _fc = (res.get("attacks", {}).get("a") or {}).get("coins", [])
        if _fc:
            act["_free_row"] = (" ".join(f"{'🔴' if _c.get('heads') else '🟤'}{_c.get('damage', 0)}"
                                         + (f"→{_c['target_name']}" if _c.get("target_name") else "") for _c in _fc))
        # Đã tung lại xu thật -> dùng đúng kết quả đó, KỂ CẢ 0 sát thương (không rơi về số roll sẵn). None chỉ khi đòn không có sát thương gốc.
        return dmg if act.get("value", 0) > 0 else None

    def _rien_furioso_spread(self, e: dict, act: dict, logs: list) -> None:
        """🕷️ Furioso (Atk Weight 7, Unfocused Volley): sau khi mục tiêu CHÍNH đã xử lý xong (Clash/một chiều),
        phần weight còn lại đánh lan sang người chơi khác, MỘT CHIỀU (chỉ mục tiêu chính được Clash), theo kiểu đánh
        của skill (data/atk_weight.py: sequential = từng người một, TOTAL cộng dồn). Thắng Clash -> [Clash Win]
        Attack End: Bleed + Bind + Fragile lượt sau lên MỌI mục tiêu bị trúng (wiki: "all targets this unit hit").
        Thua -> chỉ gây sát thương, không có Bleed/Bind/Fragile. Chỉ dành cho skill Rien có `furioso`."""
        name = act.get("skill_name")
        if (e.get("equip_key") != rien_kit.RIEN_KEY or name not in rien_kit.all_names() or act.get("_spread_done")
                or not rien_kit.skill(name).get("furioso") or act.get("value", 0) <= 0):
            return
        act["_spread_done"] = True
        fz = rien_kit.skill(name)["furioso"]
        primary = act.get("target_id")
        cands = [(pid, p) for pid, p in self.players.items() if pid != primary and p["hp"] > 0]
        beats = plan_weight_beats(name, primary, {"slot_weight": 1}, cands)
        beats = [[t for t in b if t[0] != primary] for b in beats]
        beats = [b for b in beats if b]
        if not beats:
            return
        won = not rien_state.state(e).get("lost_clash")
        sequential = get_atk_mode(name) == MODE_SEQUENTIAL
        weight = get_atk_weight(name)
        tag = f"Atk Weight {weight} {weight_squares(weight)}".strip() + "!"
        total = 0
        for bi, beat in enumerate(beats, 1):
            parts = []
            for pid, pl in beat:
                if pl["hp"] <= 0:
                    continue
                mult = incoming_damage_multiplier(ensure_status(pl)) * self._resist_mult(e, act, pl["identity"]) * (act.get("buff_mult") or 1.0)
                mult *= 1.0 + self._level_damage_mod(e, act, pl)   # chênh Offense/Defense Level
                dmg = consume_shield(ensure_status(pl), round(act["value"] * mult))
                pl["hp"] = mortenax.apply_player_hit(pl, dmg, key_field="equip_key")
                self._lose_sanity(pl, 10)
                total += dmg
                extra = ""
                if won:
                    bl, bi_, fr = fz["win"]
                    ps = ensure_status(pl)
                    ps["bleed"] = ps.get("bleed", 0) + bl
                    queue_next_turn(ps, "bind", bi_)
                    queue_next_turn(ps, "fragile", fr)
                    extra = f" (+{bl} Bleed, {bi_} Bind, {fr} Fragile)"
                parts.append(f"**{pl['name']}** **{dmg}**{extra}")
            if not parts:
                continue
            if sequential:
                logs.append(f"💥 **{tag}** nhịp {bi}/{len(beats)}: **{name}** của **{e['name']}** chém {' · '.join(parts)} — TOTAL **{total}**")
            else:
                logs.append(f"💥 **{tag}** **{name}** của **{e['name']}** quét cùng lúc: {' · '.join(parts)} — TOTAL **{total}**")
        act["_spread_total"] = total   # để embed Clash cộng gộp với mục tiêu chính

    @staticmethod
    def _is_rien_skill(entity: dict, name: str | None) -> bool:
        return ((entity.get("equip_key") or entity.get("identity_key")) == rien_kit.RIEN_KEY
                and not entity.get("is_boss_part") and (name or "") in rien_kit.all_names())

    def _rien_apply_phase(self, entity: dict, name: str, prof):
        if self._is_don_skill(entity, name):   # 🌸 Don: Base/Coin/loại xu theo Unlock (3-1 từ Unlock II = Unbreakable)
            ov = don_kit.profile_override(name, don_state.unlock_stage(entity))
            if ov:
                prof.base_power, prof.coin_power = ov[0], ov[1]
                prof.coin_types = clash_bridge.engine_coin_types(ov[2], len(prof.coin_types) or len(ov[2]))
            return prof
        """🕷️ Rien Phase 1: đè Base/Coin Power và loại xu của `prof` bằng số Phase 1 theo bậc Unlock (SKILL_POWER khoá theo tên
        nên chỉ có số Phase 2). Phase 2 / entity khác / skill không phải của Rien -> không đổi gì."""
        if not self._is_rien_skill(entity, name) or rien_kit.phase_of(entity) != 1:
            return prof
        ov = rien_kit.profile_override(name, 1, rien_state.unlock_stage(entity))
        if ov:
            prof.base_power, prof.coin_power = ov[0], ov[1]
            prof.coin_types = clash_bridge.engine_coin_types(ov[2], len(prof.coin_types) or len(ov[2]))
        return prof

    def _rien_fx(self, entity: dict, name: str, default):
        """Hiệu ứng skill của Rien Phase 1 (Poise/Sinking từng xu, [Clash Win] chỉ ở Unlock III); còn lại giữ `default`."""
        if vergilius_state.is_vergilius(entity) and name in vergilius_kit.SKILLS:
            return vergilius_kit.effects_for_engine(name)
        if self._is_qoh_skill(entity, name):   # 💗 QoH: Rupture/Sinking [On Hit] theo thẻ wiki (data/qoh_don_kit.py)
            return qoh_don_kit.skill_effects_for_engine(name)
        if self._is_don_skill(entity, name):   # 🌸 Don: [On Use]/[On Hit]/[On Crit] theo thẻ wiki (data/don_kit.py)
            return don_state.adjust_fx(entity, name, don_kit.skill_effects_for_engine(name, don_state.unlock_stage(entity)))   # Faith/Shin: +Poise Base Skill
        if self._is_rien_skill(entity, name):
            fx = (rien_kit.skill_effects_for_engine(name, 1, rien_state.unlock_stage(entity))
                  if rien_kit.phase_of(entity) == 1 else default)
            return rien_state.adjust_fx(entity, fx)   # Shin: +Poise; Indulgence: +Sinking
        return default

    def _rien_adjust_profile(self, owner: dict, act: dict, prof) -> None:
        """🕷️ Hiệu ứng [On Use]/passive của skill Rien chưa có ở bảng skill_effects: Unlock (Carve), Furioso
        (Clash Power + Final Power + sát thương, giảm theo Fortuna) và Indulgence in Prescripts (xu Unbreakable,
        Coin Power +2 / +50% sát thương khi có lợi thế loại). Không đụng gì với Identity khác."""
        if (owner.get("identity_key") or owner.get("equip_key")) != rien_kit.RIEN_KEY:
            return
        name = act.get("skill_name")
        if name not in rien_kit.all_names():
            return
        self._rien_apply_phase(owner, name, prof)
        sk = rien_kit.effective_skill(name, rien_kit.phase_of(owner), rien_state.unlock_stage(owner))
        logs = act.setdefault("effect_logs", [])
        fp = rien_state.carve_final_power(sk, owner)   # Final Power +1 mỗi Unlock stage (Phase 1: 6 skill nền tối đa 2; Carve Phase 2: tối đa 3)
        if fp:
            prof.clash_power_bonus += fp
            logs.append(f"[Unlock {rien_state.unlock_stage(owner)}] Final Power +{fp}")
        if sk.get("furioso"):
            cp = rien_state.furioso_clash_power(owner, sk["furioso"]["clash_power"], sk["furioso"].get("fortuna_step", 20))
            prof.clash_power_bonus += cp
            logs.append(f"[On Use] Clash Power +{cp} (Fortuna {rien_state.fortuna(owner)})")
            if owner.get("sanity", 0) >= 0:
                prof.clash_power_bonus += sk["furioso"]["mang_final_power"]
                act["buff_mult"] = (act.get("buff_mult") or 1.0) * (1.0 + sk["furioso"]["mang_damage"])
                logs.append(f"[On Use] Mang: Final Power +{sk['furioso']['mang_final_power']}, +{sk['furioso']['mang_damage']:.0%} sát thương")
                if not act.get("_mang_sp_set"):   # [Attack End] mất SP vì đã sinh Mang — trừ ở cuối lượt (_rien_turn_end), chỉ 1 lần/đòn
                    act["_mang_sp_set"] = True
                    _rs = rien_state.state(owner)
                    _rs["pending_sp_loss"] = _rs.get("pending_sp_loss", 0) + int(sk["furioso"].get("mang_sp_loss", 0))
        if act.get("_prescript_target"):   # Will of the Prescript: mọi xu Unbreakable khi đánh Prescript's Target
            prof.coin_types = [clash_bridge.COIN_UNBREAKABLE] * len(prof.coin_types)
        if rien_state.indulgence_active(owner, sk):
            prof.coin_types = [clash_bridge.COIN_UNBREAKABLE] * len(prof.coin_types)
            opp = act.get("_opp_act")
            opp_type = _dmg_type_for_action(act.get("_opp_key"), opp) if opp else None
            if rien_state.indulgence_advantage(sk, opp_type, bool(act.get("_opp_ryoshu"))):
                prof.coin_power += rien_state.INDULGENCE_COIN_POWER
                act["buff_mult"] = (act.get("buff_mult") or 1.0) * (1.0 + rien_state.INDULGENCE_DAMAGE)
                logs.append("[Indulgence] Mọi xu Unbreakable, Coin Power +2, +50% sát thương")
            else:
                logs.append("[Indulgence] Mọi xu Unbreakable")
            act["_indulgence"] = True

    def _counter_strike(self, dealer: dict, target: dict, target_is_player: bool, target_id, res: dict,
                        side: str, prof, name: str, logs: list) -> int:
        """🔁 Phòng thủ có "counter": True THẮNG Clash -> đánh trả bằng các xu còn sống (engine v2)."""
        act = {"type": "skill", "skill_name": name, "value": 1}
        dmg = self._clash_attack(dealer, act, target, prof, res, side, is_winner=True)
        if dmg <= 0:
            return 0
        logs.append(f"⚔️ **{dealer['name']}** phản đòn bằng {name}, gây **{dmg}** sát thương lên **{target['name']}**!")
        if target_is_player:
            _tid, _tp = hos_redirect_damage(self, target_id, target)
            dmg = consume_shield(ensure_status(_tp), dmg)  # 🕸️ Shield (HoS)
            _tp["hp"] = mortenax.apply_player_hit(_tp, dmg, key_field="equip_key")
        else:
            target["hp"] = max(self._hp_floor(target), target["hp"] - dmg)
        return dmg

    def _clash_attack(self, dealer: dict, act: dict, target: dict, profile, res: dict, side: str,
                      *, is_winner: bool, extra_mult: float = 1.0, one_way: bool = False) -> int:
        """`one_way=True`: đòn KHÔNG Clash (đánh một chiều) — vẫn tung lại TOÀN BỘ xu + chạy [On Use]/[On Hit]/[Heads Hit]/[On Kill],
        nhưng KHÔNG kích [Clash Win]/[Clash Lose] (không có Clash nào xảy ra).
        Sát thương SAU Clash của `side` (xem core/battle.py::_clash_attack_one()): static =
        kháng (cộng, theo wiki) + 3%/vòng Clash; dynamic = buff_mult x Fragile x extra_mult.
        Trả tổng sát thương (đã gồm Fragile/Kháng); chi tiết từng xu lưu vào res["attacks"]."""
        if act.get("value", 0) <= 0:
            return 0
        _npc_fd = npc_profile.fixed_damage(dealer)
        if _npc_fd is not None:
            return _npc_fd
        type_mult = self._resist_mult(dealer, act, target["identity"])
        static = (clash_bridge.resist_modifier(type_mult) + res.get("clash_count", 0) * clash_bridge.CLASH_COUNT_DAMAGE_STEP
                  + self._level_damage_mod(dealer, act, target))   # + chênh Offense/Defense Level (wiki Damage Formula)
        buff = act.get("buff_mult")
        dyn = (1.0 if buff is None else float(buff)) * extra_mult * incoming_damage_multiplier(ensure_status(target))
        dyn *= float(dealer.get("dmg_mult", 1.0) or 1.0)   # 📈 Scale Power của quái theo Tầng (chỉ quái Dungeon có field này)
        if self._is_player_sword(target):   # 🗡️ Blessing: nhận -(SP/2)% sát thương từ đòn tấn công (max 20%)
            dyn *= sword_state.damage_taken_mult(target)
        if qoh_state.chant_stacks(dealer) > 0 and self._chant_charge_skill(dealer, act):
            dyn *= 1.0 + qoh_state.chant_skill_bonus(dealer, True)[1]   # Magical Girl's Chant: +10% sát thương
        # 📜 [Clash Win]/[Clash Lose] trước khi đánh; [On Hit]/[Heads Hit] theo từng xu sau khi đánh.
        fx = (get_card_skill_effects(dealer.get("identity_key") or dealer.get("equip_key"), act.get("skill_name") or "")
              if (act.get("type") == "skill" or act.get("enemy_skill")) else [])
        fx_ctx = {"user": dealer, "target": target, "skill_name": act.get("skill_name")}
        if target.get("equip_key") == rien_kit.RIEN_KEY and not target.get("is_boss_part") and fx:
            # Rien's Mask / Sizzling Wound: nhận thêm sát thương từ skill gây Burn/Bleed (cả hai: mức cao hơn)
            dyn *= rien_state.burn_bleed_taken_mult(
                target, any(e.get("do") == "inflict_status" and e.get("status") == "burn" for e in fx),
                any(e.get("do") == "inflict_status" and e.get("status") == "bleed" for e in fx))
        is_rien = (dealer.get("identity_key") or dealer.get("equip_key")) == rien_kit.RIEN_KEY and act.get("skill_name") in rien_kit.all_names()
        rsk = (rien_kit.effective_skill(act["skill_name"], rien_kit.phase_of(dealer), rien_state.unlock_stage(dealer))
               if is_rien else None)
        if is_rien and rien_kit.phase_of(dealer) == 1 and (act.get("type") == "skill" or act.get("enemy_skill")):
            fx = rien_kit.skill_effects_for_engine(act["skill_name"], 1, rien_state.unlock_stage(dealer))   # số Phase 1 + [Clash Win] chỉ ở Unlock III
        if vergilius_state.is_vergilius(dealer) and act.get("skill_name") in vergilius_kit.SKILLS:
            fx = vergilius_kit.effects_for_engine(act["skill_name"])
            dyn *= vergilius_state.damage_mult(dealer, act, target)
        if kali_state.is_kali(dealer) and act.get("skill_name") in kali_kit.SKILLS:
            dyn *= kali_state.damage_mult(dealer)
        _pl_rien = self._is_player_rien(dealer)
        _don_name = act.get("skill_name")
        _pl_don = self._is_don_skill(dealer, _don_name) and (act.get("type") == "skill" or act.get("enemy_skill"))
        _don_md = None
        if _pl_don:   # 🌸 Don Quixote: số theo Unlock + Mark + Beeper/Shin
            fx = don_state.adjust_fx(dealer, _don_name, don_kit.skill_effects_for_engine(_don_name, don_state.unlock_stage(dealer)))
            _eid = self._enemy_id_of(target)
            _on_t = _eid is not None and don_state.state(dealer).get("target") == _eid
            _marked = bool(act.get("_don_marked")) if "_don_marked" in act else don_state.is_marked(dealer, _don_name)
            if not act.get("_aim_noted"):
                act["_aim_noted"] = True
                don_state.note_aim(dealer, _on_t, marked=_marked)
            act["_don_marked"], act["_don_dmg_applied"] = _marked, True
            dyn *= 1.0 + don_state.damage_bonus(dealer, _don_name, _marked)
            _don_md = act.get("_don_mods") or don_kit.skill_mods(
                _don_name, don_state.unlock_stage(dealer), _marked, int(dealer.get("poise", 0)),
                int(ensure_status(target).get("sink", 0)))
        _pl_qoh = self._is_qoh_skill(dealer, _don_name) and (act.get("type") == "skill" or act.get("enemy_skill"))
        if _pl_qoh:   # 💗 QoH: +% sát thương (skill/passive/Mark of Villainy), [Before Attack] của 3-2, Rupture/Sinking [On Hit]
            fx = qoh_don_kit.skill_effects_for_engine(_don_name)
            dyn *= self._qoh_before_attack(dealer, act, target, res, side, profile)
        _pl_sw = self._is_sword_skill(dealer, _don_name) and (act.get("type") == "skill" or act.get("enemy_skill"))
        if _pl_sw:   # 🗡️ Rodion: +% sát thương (Damage Up/Deep Tears/Tear-sharpened/Despair), Piercing Sword -> Sinking, Sinking [On Hit]
            fx = sword_rodion_kit.skill_effects_for_engine(_don_name, sword_state.state(dealer))
            dyn *= self._sword_before_attack(dealer, act, target, profile)
        dyn *= mao_faust_state.damage_mult(dealer, act, target)
        if not act.get("enemy_skill") and act.get("type") == "skill":
            dyn *= 1.0 + self._sword_support_for(dealer, profile)["dmg"]   # 🗡️ Support Passive: SP<=-30 -> +15% sát thương
        if (is_rien and rsk.get("furioso") and not _pl_rien and "_wt_plan" not in act and not act.get("_spread_done")
                and any(_pp is target for _pp in self.players.values())):
            act["_wt_plan"] = self._rien_boss_plan(dealer, act, target)   # 🕷️ Furioso của Rien là boss: chia 9 xu cho người chơi
        if _pl_rien:   # Grace of the Prescript (Rien người chơi): +% lên Target, đủ 9 Grace: mọi mục tiêu
            _eid = self._enemy_id_of(target)
            _on_t = _eid is not None and rien_state.state(dealer).get("target") == _eid
            dyn *= rien_state.grace_damage_mult(dealer, _on_t)
            if not act.get("_aim_noted"):
                act["_aim_noted"] = True
                rien_state.note_aim(dealer, _on_t)
        if is_rien:
            if self._is_player_rien(dealer) and rsk.get("only_ryoshu_clash") and not self._is_ryoshu(target):
                profile.coin_power += 2   # Remember This của Rien NGƯỜI CHƠI: không ai Clash được -> Coin Power +2, +50% sát thương (như boss)
                dyn *= 1.5
                act.setdefault("effect_logs", []).append("[Remember This] Không ai Clash được: Coin Power +2, +50% sát thương")
            fx = rien_state.adjust_fx(dealer, fx)   # Shin +Poise, Indulgence +Sinking
            dyn *= rien_state.shin_damage_mult(dealer, target.get("sanity", 0))   # Shin: +1% mỗi 2 SP chênh (tối đa 30%)
            # Fortuna cao làm mất [Clash Win] (wiki: mốc 75 / 150 tuỳ skill).
            fx = [e for e in fx if not (e.get("when") == "clash_win" and not rien_state.clash_win_active(dealer, e.get("fortuna_off")))]
            if is_winner and not one_way and rsk.get("clash_win") and rsk["clash_win"]["do"] == "final_power" \
                    and rien_state.clash_win_active(dealer, rsk["clash_win"].get("fortuna_off")):
                profile.base_power += rsk["clash_win"]["amount"]   # Final Power +3 (With Tempered Secret) -> cộng vào mọi xu đánh ra
                act.setdefault("effect_logs", []).append(f"[Clash Win] Final Power +{rsk['clash_win']['amount']}")
            if not is_winner:
                rien_state.note_clash_lost(dealer, act["skill_name"])
            if not is_winner and (rsk.get("only_ryoshu_clash") or (act.get("_indulgence") and rien_state.indulgence_lose_penalty(
                    rsk, _dmg_type_for_action(act.get("_opp_key"), act.get("_opp_act")) if act.get("_opp_act") else None,
                    bool(act.get("_opp_ryoshu"))))):
                profile.coin_power -= rien_state.INDULGENCE_COIN_POWER
                dyn *= (1.0 - rien_state.INDULGENCE_DAMAGE)
                fx = [e for e in fx if not (e.get("do") == "inflict_status" and e.get("status") in ("sink", "sink_count", "sinking"))]
                act["no_stagger"] = True
                act.setdefault("effect_logs", []).append("[Indulgence] Thua Clash: Coin Power -2, -50% sát thương, không gây Stagger/Sinking")
        if is_rien and not is_winner and rsk.get("furioso"):
            fx = [e for e in fx if not (e.get("do") == "inflict_status" and e.get("status") in ("sink", "sink_count", "sinking"))]
        _cw_logs = []   # dòng [Clash Win]/[Clash Lose] -> embed riêng (atk["clash_fx"])
        if fx and not one_way:
            _m = _fire_skill_effects("clash_win" if is_winner else "clash_lose", fx_ctx, fx)
            _cw_logs += _m.logs
            if _m.final_power and is_winner:
                profile.base_power += _m.final_power   # [Clash Win] Final Power (trước đây bị bỏ vì Clash đã xong)
            act.setdefault("effect_logs", []).extend(_m.logs)
        # 🎲 Vũ khí THEO TỪNG XU của Rien (Fortuna cao -> vũ khí cùng loại ít xuất hiện hơn).
        coin_hook, _picks = None, []
        if is_rien:   # Oracle Device [Caduceus]: mỗi xu 1 trong 9 vũ khí (Furioso: đủ 9 loại khác nhau)
            coin_hook = self._rien_weapon_hook(dealer, rsk, target, res, side, type_mult, _picks)
        # 💥 Crit THEO TỪNG XU của Rien (wiki Poise: tỉ lệ = Poise x 5%, từ 20 Poise là 100%; Crit +20% sát thương).
        # Chỉ áp cho Rien — các id khác vẫn dùng Poise Crit theo cả đòn (core/models.py::roll_poise_crit).
        # ⚠️ Chưa trừ Poise Count khi Crit (bot chỉ có 1 số Poise, không tách Potency/Count).
        _crit_p = min(1.0, float(dealer.get("poise", 0)) * 0.05) if (is_rien or _pl_don) else 0.0
        if _pl_don and _don_md is not None:   # 🌸 xu 2/4 +%/Unlock và Crit +%: qua coin_hook (static theo xu)
            _cp_d = _crit_p
            def coin_hook(_idx, _md=_don_md, _cp=_cp_d):
                d = {}
                st = _md["coin_dmg"].get(_idx + 1, 0.0)
                if random.random() < _cp:
                    st += 0.20 + _md["crit_dmg"]
                    d["crit"] = True
                if st:
                    d["static"] = st
                return d
            _crit_p = 0.0
        _sw_reuse = None
        if _pl_sw:   # 🗡️ Rodion: +50% Tear-sharpened nổ ở XU CUỐI, Arcana Pierce xu 3 +20%, Arcana: Tear and Pierce Reuse xu 3
            _swb, _swt = float(act.get("_sword_burst", 0.0)), bool(act.get("_sword_had_tear"))
            _swn, _swdone = len(profile.coin_types) or 1, [False]
            _sw_reuse = sword_state.reuse_for(dealer, _don_name, bool(_swb)) if _don_name in sword_rodion_kit.SKILLS else None
            if _sw_reuse:
                act.setdefault("effect_logs", []).append("[Tear and Pierce] Tiêu Tear-sharpened ở xu 3: Reuse xu 3 một lần")
            def coin_hook(_idx, _inner=coin_hook):
                d = dict((_inner(_idx) if _inner else None) or {})
                _b = 0.0
                if _swb and _idx + 1 == _swn and not _swdone[0]:   # lần tung đầu của xu cuối (bản Reuse không nhận lại)
                    _swdone[0] = True
                    _b += _swb
                if _don_name in sword_rodion_kit.SKILLS:
                    _b += sword_state.coin_bonus(dealer, _don_name, _idx + 1, bool(_swb), _swt)
                if _b:
                    d["dynamic"] = d.get("dynamic", 0.0) + _b
                return d
        if _crit_p > 0:
            _inner_hook = coin_hook
            def coin_hook(_idx, _inner=_inner_hook, _cp=_crit_p):
                d = dict((_inner(_idx) if _inner else None) or {})
                if not d.get("crit") and random.random() < _cp:
                    d["static"] = d.get("static", 0.0) + 0.20
                    d["crit"] = True
                return d
        if act.get("_mao"):
            def coin_hook(_idx, _inner=coin_hook):
                d = dict((_inner(_idx) if _inner else None) or {})
                _b = mao_faust_state.coin_bonus(act, _idx + 1)
                if _b:
                    d["dynamic"] = d.get("dynamic", 0.0) + _b
                return d
        atk = clash_bridge.engine_attack(
            profile, res, side, _clash_sanity(dealer, act),
            is_winner=is_winner, static=static, dynamic=dyn - 1.0, coin_hook=coin_hook,
            reuse=(_sw_reuse or mao_faust_state.reuse_for(act) or (rsk.get("reuse_coin") if rsk else None)),   # [On Hit] Reuse this Coin (Furioso: xu 2, tối đa 7 lần; Rodion: xu 3 một lần)
        )
        if is_rien and atk:
            _wl = []
            _wp = act.get("_wt_plan") or {}
            _own, _main_id = _wp.get("vol_assign"), _wp.get("primary")
            for _i, (_c, _pk) in enumerate(zip(atk.get("coins", []), _picks)):   # [On Hit without Cracking] của vũ khí từng xu
                _c["weapon_key"] = _pk
                if _own and _i < len(_own) and _own[_i] != _main_id:
                    continue   # xu này rơi vào mục tiêu phụ (Volley): vũ khí tác dụng lên nó ở _apply_weight_coins
                _one = rien_state.apply_weapon_hit(dealer, target, _pk, bool(_c.get("fixed_power")))
                _c.setdefault("hit_fx", []).extend(_one)
                _wl += _one
            if len(_wl) > 4:
                _wl = _wl[:4] + [f"🗡️ … (+{len(_wl) - 4} hiệu ứng vũ khí nữa)"]
            if _picks:
                act.setdefault("effect_logs", []).append("🗡️ Vũ khí: " + ", ".join(rien_kit.WEAPON_NAMES[k] for k in _picks[:9]))
            act.setdefault("effect_logs", []).extend(_wl)
            _tot_w = atk.get("total_damage", 0)
            if _tot_w > 0 and not _pl_rien:
                rien_state.note_hit(dealer, act.get("target_id"), target.get("hp", 0) - _tot_w <= 0)   # xác nhận trúng/hạ Prescript's Target
        if _pl_don and atk and atk.get("total_damage", 0) > 0:   # 🌸 Don: trúng/hạ Target, hồi SP, [Attack End]
            _eid3 = self._enemy_id_of(target)
            _lg = act.setdefault("effect_logs", [])
            if don_state.note_hit(dealer, _eid3, target.get("hp", 0) - atk["total_damage"] <= 0,
                                  marked=bool(act.get("_don_marked")), slot=don_kit.ALL[_don_name]["slot"]):
                if don_state.device_executed(dealer):
                    self._don_clear_embed(dealer, target, _eid3)
            _h = don_state.heal_on_base_hit(dealer, _don_name, _eid3, use_id=id(act))
            if _h:
                _lg.append(f"[On Hit] Base Skill trúng Prescript's Target: hồi {_h} SP")
            _l = don_state.attack_end(dealer, _don_name)
            if _l:
                _lg.append(f"[Attack End] Mất {_l} SP")
        if _pl_qoh and atk:   # 💗 QoH: [On Hit] +Love/Hate Count / Mark of Villainy theo từng xu, rồi [Attack End]
            _eidq, _lgq = self._enemy_id_of(target), act.setdefault("effect_logs", [])
            for _c in atk.get("coins", []):
                _hl = qoh_state.on_hit(dealer, _don_name, _c["coin_index"] + 1, _eidq)
                if _hl:
                    _c.setdefault("hit_fx", []).extend(_hl)
                    _lgq.extend(_hl)
            _lgq.extend(qoh_state.attack_end(dealer, _don_name))
        if _pl_sw and atk:   # 🗡️ Rodion: [On Hit] +Deep Tears / Sinking Count (Despair xu đầu), rồi [Attack End]
            _lgs = act.setdefault("effect_logs", [])
            for _c in atk.get("coins", []):
                _hl = sword_state.on_hit(dealer, _don_name, _c["coin_index"] + 1, target)
                if _hl:
                    _c.setdefault("hit_fx", []).extend(_hl)
                    _lgs.extend(_hl)
            _lgs.extend(sword_state.attack_end(dealer, _don_name, target.get("hp", 0) - atk.get("total_damage", 0) <= 0))
        if _pl_rien and atk and atk.get("total_damage", 0) > 0:   # Rien người chơi: trúng/hạ Prescript's Target (quái)
            _eid2 = self._enemy_id_of(target)
            rien_state.note_hit(dealer, _eid2, target.get("hp", 0) - atk["total_damage"] <= 0)
            if rien_state.take_clear(dealer):   # chỉ hiện khi Prescript [Device] của lượt này THẬT SỰ hoàn thành
                self._prescript_clear_embed(dealer, target, _eid2)
        if atk and act.get("_mao"):
            act.setdefault("effect_logs", []).extend(mao_faust_state.after_attack(dealer, act, target, atk.get("coins", [])))
        if atk and (kali_state.is_kali(dealer) or kali_state.is_kali(target)):
            _foes = self.enemies if any(x is target for x in self.enemies.values()) else self.players
            act.setdefault("effect_logs", []).extend(kali_state.after_attack(
                dealer, act, target, atk.get("coins", []), atk.get("total_damage", 0), list(_foes.values()), one_way,
                allies=list((self.players if _foes is self.enemies else self.enemies).values())))
            if (kali_state.is_kali(dealer) and act.get("skill_name") in kali_kit.PROTOCOL
                    and not act.get("_kali_cut")):
                act["_kali_cut"] = True
                self.coin_trigger_events.append({
                    "kind": "shin", "name": dealer["name"], "image_url": kali_kit.IMG["protocol"] or None,
                    "title": "🛡️ Protocol: Courage to Defend",
                    "description": f"**{dealer['name']}** — Q.E.D. Proof complete… Protocol 'Courage to Defend' activated."})
        if atk and act.get("type") == "skill":
            act.setdefault("effect_logs", []).extend(garion_state.after_attack(dealer, act, target, atk.get("coins", [])))
            act.setdefault("effect_logs", []).extend(
                vergilius_state.after_attack(dealer, act, target, atk.get("coins", []), atk.get("total_damage", 0)))
            if vergilius_state.is_vergilius(dealer):
                _vg_img = vergilius_state.skill_image_for_mang(dealer, act)
                if _vg_img:
                    act["image_url"] = _vg_img
                    atk["image_url"] = _vg_img
            if mao_faust_state.take_aura_triggered(dealer):
                self.coin_trigger_events.append({
                    "kind": "shin", "name": dealer["name"],
                    "image_url": mao_faust_state.aura_image_url(dealer) or dealer["identity"].image_url,
                    "action_label": "Tianjiu Star's Blade", "dmg": 0,
                    "title": "🌪️ Tianjiu Star's Blade — Trạng Thái Gió Lốc!",
                    "description": f"**{dealer['name']}** đã tích **{mao_faust_state.state(dealer)['tsb']}/20 Tianjiu Star's Blade** — Skill 3 nâng cấp thành **Cloudsplitting Manifestation**!",
                })
        if fx and atk:
            _wp2 = act.get("_wt_plan") or {}
            _own2, _main2 = _wp2.get("vol_assign"), _wp2.get("primary")
            for _i, _c in enumerate(atk.get("coins", [])):
                if _own2 and _i < len(_own2) and _own2[_i] != _main2:
                    continue   # xu của mục tiêu phụ (Volley): [On Hit] chạy lên nó ở _apply_weight_coins
                _cctx = {**fx_ctx, "coin": _c["coin_index"] + 1}
                _m = _fire_skill_effects("on_hit", _cctx, fx)
                if _c.get("heads"):
                    _m.merge(_fire_skill_effects("heads_hit", _cctx, fx))
                _c.setdefault("hit_fx", []).extend(_m.logs)
                act.setdefault("effect_logs", []).extend(_m.logs)
        # 📜 [On Crit] (Poise Crit của skill), [On Kill] (đòn này đủ hạ mục tiêu), [Skill End] (xong cả skill).
        if fx and atk:
            _tot = atk.get("total_damage", 0)
            _fin = {**fx_ctx, "coin": None}
            _logs = list(_fire_skill_effects("on_crit", _fin, fx).logs) if act.get("poise_crit") else []
            if _tot > 0 and target.get("hp", 0) - _tot <= 0:
                _logs += _fire_skill_effects("on_kill", _fin, fx).logs
            _logs += _fire_skill_effects("skill_end", _fin, fx).logs
            act.setdefault("effect_logs", []).extend(_logs)
        # 🕷️ Furioso [Clash Win]/[Clash Lose] (wiki): thắng -> Bleed/Bind/Fragile lên mục tiêu; thua -> Damage Down + Paralyze
        # cho Rien, đòn không gây Stagger/Sinking.
        _fx_n0 = len(act.get("effect_logs") or [])
        if is_rien and rsk.get("furioso") and not one_way:
            _fz = rsk["furioso"]
            if is_winner:
                _bl, _bi, _fr = _fz["win"]
                _ts = ensure_status(target)
                _ts["bleed"] = _ts.get("bleed", 0) + _bl
                queue_next_turn(_ts, "bind", _bi)
                queue_next_turn(_ts, "fragile", _fr)
                if _fz.get("win_poise"):   # [Clash Win] Gain Poise + Poise Count (bot cộng chung 1 số)
                    dealer["poise"] = min(rien_state.POISE_CAP, dealer.get("poise", 0) + _fz["win_poise"])
                    act.setdefault("effect_logs", []).append(f"[Clash Win] +{_fz['win_poise']} Poise (gồm Count)")
                act.setdefault("effect_logs", []).append(f"[Clash Win] Attack End: {_bl} Bleed, {_bi} Bind, {_fr} Fragile lượt sau lên {target.get('name', 'mục tiêu')}")
            else:
                _dd, _pa = _fz["lose"]
                _ds = ensure_status(dealer)
                _ds["dmg_down"] = _ds.get("dmg_down", 0) + _dd
                _ds["paralyze"] = _ds.get("paralyze", 0) + _pa
                profile.paralyzed = max(profile.paralyzed, _pa)   # xu còn lại của chính đòn này cũng bị Paralyze ngay
                act["no_stagger"] = True
                act.setdefault("effect_logs", []).append(f"[Clash Lose] +{_dd} Damage Down, +{_pa} Paralyze; không gây Stagger/Sinking")
        if atk is not None:
            atk["clash_fx"] = _cw_logs + list((act.get("effect_logs") or [])[_fx_n0:])   # embed riêng "Clash Win/Lose"
        if res.get("rounds"):   # 🗡️ Rodion [Clash End]: Blessing +2 Sinking / Despair +1 Sinking Count lên đối thủ (1 lần/lượt)
            for _who, _opp in ((dealer, target), (target, dealer)):
                if self._is_player_sword(_who):
                    _n = sword_state.clash_end_sink(_who)
                    if _n:
                        _os, _bl = ensure_status(_opp), sword_state.form(_who) == "blessing"
                        gain_sink(_os, _n, None) if _bl else gain_sink(_os, 0, _n)   # Blessing: +Sinking (Potency); Despair: +Sinking Count
                        act.setdefault("effect_logs", []).append(f"[Clash End] {_who.get('name', 'Rodion')} gây {_n} Sinking{'' if _bl else ' Count'} lên {_opp.get('name', 'đối thủ')}")
        if atk and atk.get("total_damage", 0) > 0 and self._is_player_sword(target):   # 🗡️ Blessing: bị đánh -> 2 Sinking lên kẻ tấn công (1 lần/lượt)
            _n = sword_state.hit_taken_sink(target)
            if _n:
                gain_sink(ensure_status(dealer), _n)
                act.setdefault("effect_logs", []).append(f"[Blessing] {target.get('name', 'Rodion')} bị đánh: gây {_n} Sinking lên {dealer.get('name', 'kẻ tấn công')}")
        if atk and atk.get("coins"):
            self._sinking_on_hit(target, atk, act)   # 🌊 Sinking: mỗi lần bị đánh mất SP cố định = Potency, Count -1
        res.setdefault("attacks", {})[side] = atk
        _wtp = act.get("_wt_plan")
        if atk and _wtp and not _wtp.get("done"):   # ⚖️ Atk Weight: chia sát thương theo XU THẬT (mục tiêu phụ ăn từ chính lần tung này)
            _wtp["done"] = True
            self._apply_weight_coins(dealer, act, target, atk, _wtp, is_winner, type_mult, fx=fx, fx_ctx=fx_ctx, picks=_picks, is_rien=is_rien,
                                     furioso=(rsk.get("furioso") if (is_rien and rsk) else None))
        elif atk and act.get("_vol_share") is not None and not _wtp:   # đường cũ (không có kế hoạch xu)
            atk["total_damage"] = round(atk["total_damage"] * act["_vol_share"])
        return atk["total_damage"] if atk else 0

    def _rien_weapon_hook(self, dealer: dict, rsk: dict, target: dict, res: dict, side: str, type_mult: float, picks: list):
        """🗡️ coin_hook cho Oracle Device [Caduceus]: mỗi xu bốc 1 vũ khí (ghi vào `picks` theo đúng thứ tự xu).
        • Skill thường: loại vũ khí bốc theo trọng số (cùng Attack Type hay xuất hiện hơn), rồi 1 trong 3 vũ khí của loại đó.
        • Furioso: 9 lần tung = 9 vũ khí khác nhau. Remember This: bốc đều cả 9, không cộng/trừ theo loại.
        Mỗi xu: sát thương cộng theo vũ khí (+5%...+30%), Fragility theo loại của mục tiêu, kháng theo loại vũ khí,
        Scythe chắc chắn Crit nếu xu chưa nứt."""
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
                    d["static"] += 0.20   # Crit +20% sát thương (cùng quy ước Crit theo xu của Rien)
                    d["crit"] = True
            return d
        return hook

    def _resist_mult(self, dealer: dict, action: dict | None, target_identity, ranged: bool | None = None) -> float:
        """Hệ số Kháng Sát Thương ĐÚNG THEO damage_type thật của `action` (Slash/
        Pierce/Blunt) mà `dealer` (player HOẶC enemy — cả 2 dict đều có "equip_key")
        đang dùng, tra lên `target_identity` (core/damage_types.py::
        get_resist_multiplier_for_action()) — mirror ĐÚNG core/battle.py::
        _apply_resist_to_damage() (PvP), viết thành helper riêng ở đây (thay vì 1
        method áp thẳng lên HP như bên PvP) vì Dungeon thường NHÂN hệ số này CHUNG với
        incoming_damage_multiplier() (gộp Fragile + Shin, xem core/status_effects.py)
        thành 1 multiplier duy nhất (VD `enemy_frag`/`player_frag`)
        rồi dùng lại cho NHIỀU điểm trừ HP khác nhau trong CÙNG 1 action (Clash/Stagger/
        Evade-fail/Counter/One-sided), thay vì gọi lặp lại ở từng điểm.

        `action=None` (VD Manifest Counter — dùng đòn Đánh Thường, chưa dựng action
        dict riêng) coi như {"type": "attack"}. `ranged=None` tự lấy
        dealer.get("ranged_form", False)."""
        if ranged is None:
            ranged = dealer.get("ranged_form", False)
        dealer_key = dealer.get("identity_key") or dealer.get("equip_key")
        act = action if action is not None else {"type": "attack"}
        if act.get("enemy_skill") and act.get("skill_name"):  # skill của Quái: tra đúng loại sát thương của skill
            act = {"type": "skill", "skill_name": act["skill_name"]}
        return get_resist_multiplier_for_action(target_identity, dealer_key, act, ranged=ranged)

    def _maybe_ryoshu_dihui_auto_trigger(self, logs: list) -> list[dict]:
        """🕸️ RYŌSHŪ — gọi 1 LẦN Ở CUỐI resolve_turn() (sau khi đã trừ HP theo hành động
        thường của lượt này) — mirror ĐÚNG core/battle.py::_maybe_ryoshu_dihui_auto_trigger(),
        xem khối "DIHUI STAR'S BLADE" ở đầu file để biết đầy đủ cơ chế.

        Trả về list[dict] các event VỪA kích hoạt lượt này (rỗng nếu không ai đủ điều
        kiện) — mỗi dict mang sẵn "image_url" (tra qua get_skill_image(), ĐÚNG ảnh thẻ
        bài "Rend Space - String Connection" khai báo ở data/egos.py::skill_images) để
        resolve_turn() gắn vào outcome["ryoshu_dihui_events"], rồi cogs/combat.py build
        thành 1 embed riêng — TRƯỚC bản vá này hàm chỉ append 1 dòng log text nên đòn
        miễn phí này KHÔNG BAO GIỜ có ảnh kèm theo dù data/egos.py đã khai báo sẵn.

        ⚠️ SỬA LẠI (bản trước SAI): DSB (Dihui Star's Blade) là tài nguyên tích luỹ TRÊN
        CHÍNH player (player["ryoshu_dsb_stacks"]), KHÔNG PHẢI stack Bladetrail đang nằm
        TRÊN từng Quái — nên ngưỡng kích hoạt PHẢI xét theo player, CHỈ bắn ĐÚNG 1 phát/
        lượt (không còn lặp bắn nhiều phát theo số Quái đủ ngưỡng như bản cũ, vì "đủ
        ngưỡng" giờ là thuộc tính của player chứ không phải từng Quái riêng lẻ). Ngưỡng
        50 CHỈ cần đạt 1 LẦN DUY NHẤT (player["ryoshu_dihui_awakened"]) — sau đó tự bắn
        LẶP LẠI mỗi cuối lượt cho tới hết trận, không cần đủ lại 50.

        Mục tiêu: Quái còn sống đang mang NHIỀU stack Bladetrail nhất (ưu tiên đúng
        tinh thần "đâm xuyên vệt kiếm cô vừa để lại") — hoà giữa nhiều Quái cùng mức thì
        lấy Quái xuất hiện trước trong self.enemies. Không còn Quái nào sống -> bỏ qua
        lượt bắn này (KHÔNG mất cờ awakened/DSB, chỉ đơn giản chưa có mục tiêu)."""
        events: list[dict] = []
        for uid, player in list(self.players.items()):
            if player.get("equip_key") != RYOSHU_BLADE_KEY or player["hp"] <= 0:
                continue

            dsb_stacks = player.get("ryoshu_dsb_stacks", 0)
            already_awakened = player.get("ryoshu_dihui_awakened", False)
            if not already_awakened and dsb_stacks < RYOSHU_DIHUI_TRIGGER_THRESHOLD:
                continue
            just_awakened = not already_awakened
            if just_awakened:
                player["ryoshu_dihui_awakened"] = True

            alive_enemies = [(eid, e) for eid, e in self.enemies.items() if e["hp"] > 0]
            if not alive_enemies:
                continue  # Không có mục tiêu lượt này — awakened/DSB vẫn giữ nguyên.
            eid, enemy = max(alive_enemies, key=lambda item: ensure_status(item[1]).get("bladetrail", 0))

            identity = player["identity"]
            s3_3 = next((sk for sk in identity.skill_list if sk.name == RYOSHU_S3_3_NAME), None)
            if s3_3 is None:
                continue

            own_status = ensure_status(player)
            action = {"type": "skill", "skill_name": s3_3.name}
            enemy_status = ensure_status(enemy)
            enemy_bladetrail = enemy_status.get("bladetrail", 0)

            hits = roll_coin_hits(s3_3.dice)
            raw_dmg = sum(roll_with_shin(own_status, s3_3.dmg_min, s3_3.dmg_max) for _hit in hits if _hit)
            # Unclashable + True Damage (không kích hoạt Block của Quái) -> chỉ qua
            # ĐÚNG 1 lớp Kháng Sát Thương (_resist_mult(), KHÔNG có incoming_damage_
            # multiplier/Fragile — mirror y hệt core/battle.py::_apply_resist_to_
            # damage(), True Damage cố ý bỏ qua Fragile) + hệ số Bladetrail của ĐÚNG
            # Quái mục tiêu (nếu đòn là Slash — mirror khối "enemy_frag" ở resolve_turn()).
            mult = self._resist_mult(player, action, enemy["identity"])
            if enemy_bladetrail > 0 and get_damage_type_for_action(
                player.get("equip_key"), action, ranged=player.get("ranged_form", False)
            ) == DAMAGE_SLASH:
                mult *= get_bladetrail_dmg_multiplier(enemy_status)
            mult *= mortenax.infinite_fury_squad_multiplier(self.players)  # 🔥 Infinite Fury
            dmg = max(0, round(raw_dmg * mult))
            enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - dmg)

            raise_entanglement_cap(player, player["equip_key"])
            apply_shin(own_status, permanent=True)
            player["ryoshu_rend_unlocked"] = True  # Mở khoá "Rend Space" (S3-2) đúng 1 lượt kế tiếp.

            stagger_immune_first_time = not player.get("ryoshu_stagger_immune_granted", False)
            if stagger_immune_first_time:
                player["ryoshu_stagger_immune_granted"] = True
                player["ryoshu_stagger_immune"] = True  # Giản lược "xoá thanh Stagger đầu tiên".

            trigger_reason = (
                f"đã tích đủ **{dsb_stacks} Dihui Star's Blade**" if just_awakened
                else "đang **Thức Tỉnh** (Dihui Star's Blade)"
            )
            logs.append(
                f"🕸️ **{player['name']}** {trigger_reason} — tự động tung **{s3_3.name}** "
                f"(miễn phí, Unclashable) vào **{enemy['name']}**, gây **{dmg}** sát thương!"
                + (" Nhận **Shin (心)** vĩnh viễn"
                   + (", **miễn nhiễm Stagger** (lần đầu)" if stagger_immune_first_time else "")
                   + f", mở khoá **{RYOSHU_S3_2_NAME}** lượt kế tiếp." if just_awakened
                   else f" Mở khoá **{RYOSHU_S3_2_NAME}** lượt kế tiếp.")
            )

            # 🖼️ Ảnh thẻ bài riêng của "Rend Space - String Connection" (data/egos.py::
            # skill_images) — xem docstring hàm này/cogs/combat.py::_build_ryoshu_dihui_embeds().
            events.append({
                "actor_name": player["name"],
                "target_name": enemy["name"],
                "skill_name": s3_3.name,
                "dmg": dmg,
                "just_awakened": just_awakened,
                "image_url": get_skill_image(player.get("equip_key"), s3_3.name),
            })

        return events

    def _maybe_ryoshu_saikai_evade_trigger(self, evade_uids: set, logs: list) -> list[dict]:
        """☯️ RYŌSHŪ — nội tại **Saikai [再会]** — mirror ĐÚNG kiểu auto-trigger của
        _maybe_ryoshu_dihui_auto_trigger() ngay phía trên, mirror ĐÚNG core/battle.py::
        _maybe_ryoshu_saikai_evade_trigger(), chỉ khác Dungeon CÓ đồng đội thật nên tái
        dùng ĐÚNG cơ chế lệch mục tiêu RYOSHU_TIANSHA_ALLY_CHANCE (xem docstring hằng số
        đó ở đầu file) — vốn trước đây chỉ áp dụng khi dùng Tiansha TAY, giờ áp dụng
        NGUYÊN VẸN cho đòn Saikai tự động này (Tiansha không còn dùng tay được nữa).

        Điều kiện kích hoạt: player vừa CHỌN `/evade` làm hành động của lượt này — DÙ
        NÉ THÀNH CÔNG HAY THẤT BẠI đều tính (evade_uids do resolve_turn() chụp lại NGAY
        ĐẦU hàm). Gọi 1 LẦN Ở CUỐI resolve_turn(), CÙNG VỊ TRÍ với
        _maybe_ryoshu_dihui_auto_trigger() (sau damage thường của lượt, TRƯỚC khi
        player["action"] bị xoá về None và TRƯỚC khi xét newly_dead_players — để 1 đồng
        đội lỡ bị Saikai "hy sinh" cũng được tính vào String Severance ĐÚNG lượt này).

        Mục tiêu MẶC ĐỊNH: Quái #1 (mirror quy ước "bỏ trống nhắm Quái 1" của mọi Skill
        Dungeon khác) — nếu Quái #1 đã gục thì lấy Quái SỐNG đầu tiên còn lại trong
        self.enemies; không còn Quái nào sống thì bỏ qua lượt kích hoạt này (KHÔNG mất
        gì, chỉ đơn giản chưa có ai để đánh). RYOSHU_TIANSHA_ALLY_CHANCE (50%) vẫn có cơ
        hội lệch sang 1 đồng đội HoS SỐNG ngẫu nhiên (loại trừ chính Ryōshū, CHỈ tính
        đồng đội thuộc nhóm danh tính HoS — hos_is_member(), hiện tại là Rien) THAY VÌ
        Quái đã chọn, đúng tinh thần "Unopposed Attack cố ý" gốc của Skill — KHÔNG còn
        nhắm được đồng đội thường (không thuộc HoS) như bản trước; hết đồng đội HoS còn
        sống thì Tiansha chỉ còn đánh Quái, không có "hy sinh" nào để lệch vào.

        ☠️ GIỚI HẠN 1 GIẾT/LƯỢT: `tiansha_kills_this_turn` đếm dồn qua suốt vòng lặp
        `evade_uids` bên dưới (tức tính chung cho CẢ LƯỢT, không phải riêng từng Ryōshū)
        — đòn Tiansha ĐẦU TIÊN gây tử vong trong lượt được phép giết bình thường; TỪ ĐÒN
        THỨ 2 trở đi mà cũng đủ sát thương giết chết mục tiêu sẽ bị kẹp lại, chỉ trừ HP
        đối phương về còn đúng 1 (không chết) — đúng tinh thần "không thể quét sạch cả
        đội hình ngay lập tức" của kỹ năng gốc.

        ⚠️ TỪ BẢN VÁ NÀY: "Slay the Heavens - Tiansha" KHÔNG còn dùng TAY được nữa qua
        `/skill` (roll_skill() chặn ngay từ đầu với reason "ryoshu_locked", giống S3-3)
        — CHỈ kích hoạt được qua đúng con đường Saikai này.

        Trả về list[dict] các event VỪA kích hoạt lượt này — mỗi dict mang "image_url"
        (assets.ID_RYOSHU_BLADE_SAIKAI_TIANSHA, ẢNH RIÊNG cho đòn Saikai, KHÁC ảnh
        Tripleslash dùng chung của Tiansha lúc còn dùng tay được) + "is_tiansha_strike"
        (True nếu lượt này lệch sang đồng đội) + "kill_capped" (True nếu đòn này ĐÁNG LẼ
        giết chết mục tiêu nhưng bị kẹp lại do đã dùng hết suất giết/lượt) để
        resolve_turn() gắn vào outcome["ryoshu_saikai_events"], cogs/combat.py tự build
        embed riêng."""
        events: list[dict] = []
        tiansha_kills_this_turn = 0  # ☠️ đếm CHUNG cho cả lượt — xem docstring ở trên.
        for uid in evade_uids:
            player = self.players.get(uid)
            if player is None or player.get("equip_key") != RYOSHU_BLADE_KEY or player["hp"] <= 0:
                continue

            identity = player["identity"]
            tiansha = next((sk for sk in identity.skill_list if sk.name == RYOSHU_S1_2_TIANSHA_NAME), None)
            if tiansha is None:
                continue

            # 🎯 Chọn mục tiêu MẶC ĐỊNH (Quái 1, hoặc Quái sống đầu tiên nếu Quái 1 đã
            # gục) TRƯỚC, rồi mới roll cơ hội lệch sang đồng đội — mirror ĐÚNG thứ tự
            # target_id -> _roll_corrosion_skill_outcome() -> ally-chance ở roll_skill().
            target_id = None
            if self.enemies.get(1, {}).get("hp", 0) > 0:
                target_id = 1
            else:
                target_id = next((eid for eid, e in self.enemies.items() if e["hp"] > 0), None)

            is_tiansha_strike = False
            # 🕸️ CHỈ đồng đội thuộc nhóm danh tính The House of Spiders (hos_is_member())
            # mới hợp lệ làm mục tiêu lệch — KHÔNG còn là "bất kỳ đồng đội nào" như trước.
            ally_pool = [
                pid for pid, p in self.players.items()
                if pid != uid and p["hp"] > 0 and hos_is_member(p.get("equip_key"))
            ]
            if ally_pool and random.random() < RYOSHU_TIANSHA_ALLY_CHANCE:
                target_id = random.choice(ally_pool)
                is_tiansha_strike = True

            if target_id is None:
                continue  # Không còn Quái nào sống VÀ không lệch được sang đồng đội HoS -> bỏ qua.

            own_status = ensure_status(player)
            hits = roll_coin_hits(tiansha.dice)
            raw_dmg = sum(roll_with_shin(own_status, tiansha.dmg_min, tiansha.dmg_max) for _hit in hits if _hit)
            action = {"type": "skill", "skill_name": tiansha.name}
            kill_capped = False

            if is_tiansha_strike or target_id in self.players:
                # Đánh trúng 1 đồng đội — dùng ĐÚNG đường trừ HP "player -> player" đã
                # có sẵn (mirror docstring RYOSHU_TIANSHA_ALLY_CHANCE ở đầu file): chỉ
                # qua kháng cự của Identity đồng đội đó, KHÔNG có Block/Clash liên quan.
                target_player = self.players[target_id]
                mult = self._resist_mult(player, action, target_player["identity"])
                dmg = max(0, round(raw_dmg * mult))
                # ☠️ Giới hạn 1 giết/lượt — nếu đòn này ĐỦ giết mục tiêu (dmg >= HP hiện
                # có) NHƯNG lượt này đã dùng hết suất giết (tiansha_kills_this_turn >= 1),
                # kẹp dmg lại để mục tiêu còn đúng 1 HP thay vì gục hẳn. Đòn giết HỢP LỆ
                # đầu tiên trong lượt thì tính vào suất, cho gục bình thường.
                if dmg >= target_player["hp"]:
                    if tiansha_kills_this_turn >= 1:
                        dmg = max(self._hp_floor(target_player), target_player["hp"] - 1)
                        kill_capped = True
                    else:
                        tiansha_kills_this_turn += 1
                dmg = consume_shield(ensure_status(target_player), dmg)  # 🕸️ Shield (HoS)
                target_player["hp"] = mortenax.apply_player_hit(target_player, dmg, key_field="equip_key")
                target_name = target_player["name"]
            else:
                enemy = self.enemies[target_id]
                enemy_status = ensure_status(enemy)
                enemy_bladetrail = enemy_status.get("bladetrail", 0)
                mult = self._resist_mult(player, action, enemy["identity"])
                if enemy_bladetrail > 0 and get_damage_type_for_action(
                    player.get("equip_key"), action, ranged=player.get("ranged_form", False)
                ) == DAMAGE_SLASH:
                    mult *= get_bladetrail_dmg_multiplier(enemy_status)
                mult *= mortenax.infinite_fury_squad_multiplier(self.players)  # 🔥 Infinite Fury
                dmg = max(0, round(raw_dmg * mult))
                enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - dmg)
                target_name = enemy["name"]

            if is_tiansha_strike:
                cap_note = (
                    " *(đã hết suất giết/lượt — mục tiêu chỉ còn lại 1 HP, không gục hẳn)*"
                    if kill_capped else ""
                )
                logs.append(
                    f"☯️🗡️ **Saikai [再会]** — **{player['name']}** vừa dùng `/evade` tự động "
                    f"kích hoạt nội tại, tung **{tiansha.name}** — nhưng LỆCH mục tiêu, CỐ Ý "
                    f"chém thẳng vào đồng đội HoS **{target_name}**, gây **{dmg}** sát thương "
                    f"(Unopposed Attack cố ý, không phải mất kiểm soát){cap_note}!"
                )
            else:
                logs.append(
                    f"☯️ **Saikai [再会]** — **{player['name']}** vừa dùng `/evade` tự động "
                    f"kích hoạt nội tại, tung **{tiansha.name}** (miễn phí, Unclashable) vào "
                    f"**{target_name}**, gây **{dmg}** sát thương!"
                )
            events.append({
                "actor_name": player["name"],
                "target_name": target_name,
                "skill_name": tiansha.name,
                "dmg": dmg,
                "is_tiansha_strike": is_tiansha_strike,
                "kill_capped": kill_capped,
                "image_url": assets.ID_RYOSHU_BLADE_SAIKAI_TIANSHA,
            })

        return events

    def resolve_turn(self, is_final_slot_round: bool = True, is_first_slot_round: bool = True):
        self._damage_marks = []
        # ⚡ GIAI ĐOẠN 2 - CHECKPOINT 3: gate CÁC KHỐI "chỉ chạy 1 lần/turn thật" bằng
        # 2 tham số is_first_slot_round / is_final_slot_round (cả 2 mặc định True) —
        # KHI cả 2 đều True (mọi call site HIỆN TẠI đang gọi resolve_turn() không kèm
        # tham số nào) hành vi 100% GIỐNG HỆT bản trước Checkpoint 3, KHÔNG đổi gì cả.
        # Việc thật sự gọi resolve_turn() nhiều lần/turn (kèm is_first/is_final=False ở
        # giữa) là việc của Checkpoint 4+ (core/action_slots.py + cogs/combat.py) —
        # module này CHỈ chuẩn bị sẵn điểm gate, CHƯA tự thay đổi hành vi khi được gọi
        # với is_first=False/is_final=False.
        #
        # 📋 Danh sách khối đã gate (xem review Checkpoint 2, đã xác nhận):
        #   ĐẦU TURN (is_first_slot_round) — dungeon_gift_engine.on_turn_start(),
        #     _passive_sanity_recovery(), _process_dot() (DoT), Shield Turn Start (HoS),
        #     Freeze stun check, Global Stagger countdown.
        #   CUỐI TURN (is_final_slot_round) — reset p["action"]=None, giảm mọi cooldown,
        #     ego_turns_remaining, decay_hardblood/poise/dsb, tick_fragile/shin/freeze,
        #     dungeon_gift_engine.on_turn_end(), self.turn += 1.
        #   ⚠️ NGOẠI LỆ CỐ Ý KHÔNG GATE — Saikai (Ryōshū, giữ HP=1 khi vừa gục, dòng
        #     ~4214 bản gốc): đây là buff "1 lần/Encounter" (không phải 1 lần/turn), tự
        #     bảo vệ bằng cờ ryoshu_death_shield_used — ĐỂ CHẠY MỌI SLOT (không gate)
        #     để Ryōshū chết ở slot ĐẦU turn vẫn được cứu ngay, không phải chờ tới slot
        #     cuối mới được xét.
        #   🐛 FIX (mới thêm, gate theo is_first_slot_round) — Quái RA ĐÒN thật (vòng
        #     lặp "for eid, e in self.enemies.items(): ... act = e['action']") + coi
        #     action Quái là "còn sống" cho Clash/Mutual (`e_act = enemy["action"]`) —
        #     TRƯỚC ĐÂY 2 chỗ này chạy ở MỌI vòng Ô (không gate), khiến 1 action Quái đã
        #     lưu (từ generate_ai_actions() cuối turn trước) bị lặp lại NHIỀU LẦN trong
        #     turn có >1 vòng Ô (nhiều người chơi/nhiều Ô), trái với đúng thiết kế "Quái
        #     luôn đánh đúng 1 lần/Turn" (xem next_action_is_one_sided()). Nay CHỈ chạy
        #     ở vòng Ô đầu tiên; từ vòng 2 trở đi Quái coi như không có action (mọi đòn
        #     tấn công nó đều tự động Đánh Đơn Phương, khớp docstring next_action_is_one_sided()).
        #   🐛 FIX — tham số `is_final_slot_round` truyền vào CÓ THỂ bị hàm này tự ÉP
        #     lên True giữa chừng (xem khối "_floor_about_to_clear" ngay trước khối
        #     "CUỐI TURN" bên dưới) nếu Tầng bị dọn sạch NGAY TRONG vòng Ô này dù nơi
        #     gọi truyền vào False — outcome["is_final_slot_round"] LUÔN phản ánh giá
        #     trị THẬT đã dùng, nơi gọi (cogs/combat.py) PHẢI đọc lại field này thay vì
        #     tiếp tục dùng biến đã tính TRƯỚC khi gọi hàm.
        logs = list(getattr(self, "_pending_logs", []))
        self._pending_logs = []
        image_url = None
        # ⚔️🎲 CLASH ROUND-BY-ROUND UI — mỗi lần resolve_clash() được gọi bên dưới (khối
        # `is_clashing`), append 1 "scene" dict ĐẦY ĐỦ round-by-round + ảnh 2 bên vào đây
        # -> trả ra ngoài qua outcome["clash_scenes"] để cogs/combat.py tự build embed
        # "quy trình so Coin" (giống UI thật Limbus Company: từng vòng Coin ai ăn ai),
        # gửi TRƯỚC embed kết quả cuối (action_log_groups/"Kết Quả Lượt") — xem
        # cogs/combat.py::_build_clash_round_embeds(). Module này PURE PYTHON (không
        # import discord) nên chỉ đóng gói dữ liệu thô (tên/ảnh/rounds), KHÔNG tự dựng
        # discord.Embed ở đây.
        clash_scenes: list[dict] = []
        # 📋 BƯỚC 6 — chụp NGAY số Lượt SẮP resolve (self.turn còn nguyên giá trị lúc
        # người chơi bấm lệnh) TRƯỚC khi `self.turn += 1` chạy ở cuối hàm (~dòng 3553)
        # hoặc bị reset về 1 lúc dọn Tầng mới — dùng để build footer "Lượt N" cho từng
        # embed action_log_groups bên dưới, tránh hiện nhầm số Lượt KẾ TIẾP.
        resolved_turn_number = self.turn
        # 📋 TÁCH EMBED 1v1 — đánh dấu ranh giới log của TỪNG actor (player/quái) VỪA
        # hành động lượt này, dạng (tên, vị_trí_bắt_đầu_trong_logs) — KHÔNG đụng gì tới
        # cấu trúc `logs` (vẫn là list[str] phẳng như cũ, mọi log.append() hiện có giữ
        # nguyên 100%, không cần sửa ~100 chỗ append rải rác khắp resolve_turn()).
        # Đặt marker NGAY ĐẦU mỗi vòng lặp hành động chính (player loop + enemy loop bên
        # dưới, sau khi đã lọc "còn sống + có action" — không tạo marker rỗng cho người
        # AFK/đã chết) -> ở CUỐI hàm, cắt `logs[start:end]` theo từng marker để dựng
        # outcome["action_log_groups"] (mỗi actor 1 embed riêng, cogs/combat.py tự build)
        # + outcome["preamble_logs"] (phần log KHÔNG thuộc actor nào — DOT đầu lượt, AOE
        # splash, Freeze/Choáng toàn cục... — vẫn giữ trong 1 embed tổng quan như cũ).
        action_boundaries: list[tuple[str, int]] = []
        # 🎨 BƯỚC 6 (FIX) — ảnh THẬT theo ĐÚNG loại hành động của TỪNG actor (tên ->
        # image_url), chụp NGAY TẠI ĐÚNG thời điểm loại hành động được xác định (attack/
        # skill/ego/block), TRƯỚC khi biết thắng/thua Clash — dùng để _group_visuals()
        # (BƯỚC 6, cuối resolve_turn()) build embed action_log_groups với ĐÚNG ảnh
        # attack/skill/block thay vì chỉ đoán nhị phân Clash-hay-không như bản trước
        # (khiến Skill/Block bị hiện nhầm ảnh Attack/Clash chung chung). Enemy KHÔNG có
        # Skill (chỉ Attack/Clash, xem docstring đầu file) nên chỉ cần attack_image.
        actor_group_images: dict[str, str] = {}
        # 🍗💧 Đói/Khát (core/hunger.py) — chụp NGAY TẠI ĐÂY danh sách uid nào VỪA
        # submit 1 hành động TỐN XÚC XẮC thật sự (attack/skill/clash/ego — KHÔNG tính
        # block/evade/awaken thuần phòng thủ) TRƯỚC KHI action bị xoá về None ở cuối
        # hàm này — cogs/combat.py đọc "acted_player_ids" ở dict trả về để cộng thêm hao
        # mòn Đói/Khát ĐÚNG người vừa thực sự ra đòn lượt này (Dungeon/Đợt Tràn, phân
        # biệt is_apoc_encounter ở tầng Cog để áp mức hao mòn cao hơn cho Boss/Apoc).
        _hunger_offensive_types = ("attack", "skill", "clash", "ego")
        acted_player_ids = {
            pid for pid, p in self.players.items()
            if p.get("action") and p["action"].get("type") in _hunger_offensive_types
        }
        # ☯️ RYŌSHŪ — Saikai [再会]: chụp NGAY TẠI ĐÂY (TRƯỚC KHI action bị xoá về None
        # ở cuối hàm) danh sách pid nào vừa CHỌN `/evade` làm hành động của lượt này —
        # DÙ NÉ THÀNH CÔNG HAY THẤT BẠI đều tính. Xem _maybe_ryoshu_saikai_evade_trigger().
        ryoshu_evade_uids = {
            pid for pid, p in self.players.items()
            if p.get("action") and p["action"].get("type") == "evade"
        }
        # Kéo Tỉnh (BETA, xem data/egos.py -> "angelica_kill_pull") — các sự kiện
        # Black Silence corroded misfire trúng đồng đội TRONG LƯỢT NÀY, chỉ phát sinh
        # nếu Angelica cũng đang sống trong CÙNG team (xem block xử lý friendly-fire
        # bên dưới). Trả về trong outcome["angelica_kill_pull_events"] để Cog build
        # thêm embed cảnh cáo/tát tỉnh.
        angelica_kill_pull_events = []
        # Mỗi lần dùng 1 Skill Chí Tử (đòn GỐC) + từng Skill bị kéo theo Chuỗi Đột Tử
        # -> 1 event RIÊNG ở đây (actor/skill/image_url/target/dmg/is_kill), để
        # cogs/combat.py build MỖI SỰ KIỆN thành 1 embed "Dùng Skill" riêng kèm đúng
        # ảnh thẻ bài của CHÍNH Skill đó (xem data/black_silence_bygone_phases.py ->
        # "image_url"), thay vì chỉ có 1 dòng log gộp chung như trước.
        execute_chain_events = []
        # Ghi lại HP TRƯỚC lượt này của mọi entity (còn sống lẫn đã chết từ trước) để
        # cuối hàm so sánh, xác định entity nào VỪA rớt xuống 0 HP ĐÚNG lượt này -> chỉ
        # những entity đó mới được phép hiện dòng tường thuật "chết" (narrate_hp_state)
        # ở tầng Cog. Nếu không có bước này, Cog sẽ lặp lại dòng chết mỗi lượt cho MỌI
        # entity đã chết từ trước, kể cả không hề bị đánh gì thêm ở lượt hiện tại.
        hp_before = {("player", pid): p["hp"] for pid, p in self.players.items()}
        # 🦾 Entity nào là THÂN CHÍNH sở hữu Phần Thân (Boss body parts) thì "HP trước
        # lượt" phải chụp theo total_hp() (lõi + tổng Phần Thân còn sống) THAY vì raw
        # e["hp"] thuần — khớp bản "1 pool chung" (core/boss_parts.py, quy tắc 6): dù
        # người chơi chỉ đánh trúng lõi (Quái số 1) trực tiếp, main_entry["hp"] có thể
        # rớt về 0 trong khi Phần Thân vẫn còn sống -> KHÔNG được coi là "vừa chết" nếu
        # total vẫn > 0. Phần Thân/quái thường (không sở hữu Phần Thân nào) vẫn dùng raw
        # hp như cũ, không đổi hành vi.
        from core.boss_parts import is_boss_part as _bp_is_part, total_hp as _bp_total_hp
        hp_before.update({
            ("enemy", eid): (e["hp"] if _bp_is_part(e) else _bp_total_hp(eid, self.enemies))
            for eid, e in self.enemies.items()
        })
        # ⚡ CHECKPOINT 3 — TOÀN BỘ khối "ĐẦU TURN" bên dưới chỉ chạy khi is_first_slot_round
        # (mặc định True -> hành vi y hệt trước Checkpoint 3). Xem danh sách đã gate ở
        # docstring đầu resolve_turn().
        if is_first_slot_round:
            # 🎁 Gift Engine — Turn Start (VD Golden Bough xoá sạch DOT trước khi tick, Chuông
            # Báo Tử quét Quái vừa tụt dưới 20% HP) — PHẢI chạy TRƯỚC vòng tick DOT ngay dưới.
            dungeon_gift_engine.on_turn_start(self, logs)
            self._rodion_weaklings_begin(logs)

            for entity in list(self.players.values()) + list(self.enemies.values()):
                if entity["hp"] > 0:
                    used_ego_this_turn = entity.get("action") and entity["action"].get("type") == "ego"
                    if not used_ego_this_turn:
                        self._passive_sanity_recovery(entity, logs)
                    _trem_before = ensure_status(entity).get("tremor", 0)
                    self._process_dot(entity, logs)
                    self._rodion_weaklings_burst(entity, _trem_before, logs)
                    # 🕸️ Shield Turn Start (House of Spiders mở rộng, core/status_effects.py
                    # mục 15) — no-op cho MỌI entity chưa có nguồn "shield_turn_start" nào
                    # (hos_shield_turn_start_percent() trả 0.0 mặc định). Kho Shield sinh ra
                    # ở đây ĐÃ được tiêu thụ thật ở cả 9 điểm trừ HP người chơi bên dưới
                    # (evade fail, stagger, staggered followup, Đối Mặt/Đánh Đơn Phương, thua/
                    # thắng Clash Unbreakable, Tiansha đánh đồng đội, Ăn Mòn tự đánh trúng
                    # ngẫu nhiên — xem `consume_shield(ensure_status(...))` ở từng khối).
                    shield_pct = hos_shield_turn_start_percent(entity)
                    if shield_pct > 0:
                        grant_shield_percent_hp(entity, shield_pct)
                    # 🕷️ Rodion — Turn Start (Overheat +10 Eye, Shin - Disgrace, Game Target nếu Disposal sẵn sàng).
                    if entity.get("equip_key") == rodion.RODION_KEY:
                        logs.extend(rodion.turn_start(entity, {u: e for u, e in self.enemies.items() if e["hp"] > 0}))
                        if entity.get("rodion_shin_active"):  # 💢 ảnh embed lúc Shin - Disgrace vừa kích hoạt
                            self.coin_trigger_events.append({
                                "kind": "shin", "name": entity["name"],
                                "image_url": entity["identity"].shin_image_url or entity["identity"].image_url,
                                "action_label": "Shin - Disgrace", "dmg": 0,
                                "title": "💢 Shin (心) - Disgrace Kích Hoạt!",
                                "description": f"**{entity['name']}** nổi giận — Speed +1, Base Skill gây thêm Bỏng + Chấn Động, +dmg theo Poise trong lượt này!",
                            })

            # ❄️ Freeze (Đóng Băng) — "Bị Stun 1 Turn Nếu Dính Freeze" (Trello). Gate NGAY
            # TẠI ĐIỂM GIẢI QUYẾT (không đổi chữ ký roll_attack()/roll_block()/roll_skill()
            # đang được cogs/dungeon.py và cogs/combat.py (nhánh Apoc Engage) đọc trực tiếp)
            # — entity bị Đóng Băng coi như KHÔNG có action, bỏ lỡ trắng lượt (kể cả Chuỗi
            # Đột Tử/Execute nếu action đó vô tình là Skill Chí Tử — hợp lý vì Freeze chặn
            # MỌI hành động, không riêng gì tấn công).
            for entity in list(self.players.values()) + list(self.enemies.values()):
                if entity["hp"] <= 0 or not entity.get("action"):
                    continue
                if is_stunned_by_freeze(ensure_status(entity)):
                    logs.append(f"❄️ **{entity['name']}** đang bị **Đóng Băng (Freeze)** — không thể hành động lượt này!")
                    entity["action"] = {"type": "frozen", "value": 0}

            # 💥 Gate Choáng Toàn Cục (BOSS_GLOBAL_STAGGER_THRESHOLD_PERCENT, xem hằng số đầu
            # file) — CHỈ áp dụng cho self.enemies (thân chính CÓ Phần Thân + Phần Thân của
            # nó), KHÔNG áp dụng cho self.players. Gate + TRỪ NGAY tại đây (KHÔNG dùng vòng
            # tick fragile/shin/freeze cuối hàm) để đảm bảo Choáng ĐÚNG 1 lượt trọn vẹn —
            # xem giải thích đầy đủ ở docstring hằng số.
            for enemy in self.enemies.values():
                if enemy.get("global_stagger_stun_turns", 0) <= 0:
                    continue
                enemy["global_stagger_stun_turns"] -= 1
                if enemy["hp"] > 0 and enemy.get("action"):
                    logs.append(f"💥 **{enemy['name']}** đang CHOÁNG TOÀN THÂN — bỏ lỡ lượt hành động!")
                    enemy["action"] = {"type": "frozen", "value": 0}

        # 🎰 Ô CỦA QUÁI: vòng Ô thứ _r dùng hành động của Ô thứ _r của từng Quái (Ô k của mình đối đầu Ô k của Quái).
        _r = 0 if is_first_slot_round else self.slot_rounds_resolved
        self.ensure_slot_targets()
        for _eid, _e in self.enemies.items():
            _sa = _e.get("slot_actions")
            if _sa is None:
                continue  # Quái dựng ngoài generate_ai_actions() -> giữ luật cũ (1 hành động/turn).
            if _r == 0:
                _e["_skip_slots"] = bool(_e.get("action") and _e["action"].get("type") in ("frozen", "stagger_skip"))
                _e["_used_slots"] = set()
            if _e["hp"] > 0 and not _e.get("_skip_slots"):
                # 🎯 Ô Quái ra đòn vòng này = Ô người chơi NHẮM (theo Speed) / Ô đang nhắm ngược lại Ô này của bạn.
                _es, _kind, _ = self._plan_enemy_slot(_eid, _e, _r, _e["_used_slots"])
                if _es is None:
                    _e["action"] = None
                else:
                    _e["_used_slots"].add(_es)
                    _e["_active_slot"] = _es
                    _e["action"] = _sa[_es]
                    self._apply_slot_intercept(_eid, _e, _es, _r, _kind, logs)   # 🛡️ chặn hộ / ⛔ Quái chặn ngược
            elif _r > 0:
                _e["action"] = None

        is_offensive = lambda act: act and act["type"] in ("attack", "skill", "clash", "ego")

        # 💥 AOE Coin — nửa vế "nhắm trúng TOÀN BỘ mục tiêu" (nửa vế "Unclashable" đã
        # wiring riêng ở clash_eligible bên dưới, dùng is_unclashable_multi()). Chạy 1
        # PRE-PASS RIÊNG ở đây, TRƯỚC vòng lặp resolve chính — cố tình KHÔNG lồng vào bên
        # trong vòng lặp chính (quá nhiều nhánh Block/Clash/Stagger/Mutual đan xen, lồng
        # thêm AOE vào đó dễ đánh trùng/lệch state) — mục tiêu CHÍNH (act["target_id"])
        # vẫn đi qua ĐÚNG vòng lặp bên dưới để tính Clash/Block/Stagger như bình thường
        # (KHÔNG bị splash đánh trùng lần 2 ở đây, xem điều kiện `eid == primary_target_id`
        # loại trừ bên dưới); CHỈ những Quái CÒN LẠI mới ăn splash dmg = ĐÚNG số dmg đã
        # roll xong của Skill đó (act["value"], đã cộng đủ Shin/Power/Follow-Up/Poise/
        # Mang/Hardblood/Bloodied Hand/Lucky — xem roll_skill()), KHÔNG đi qua Block/
        # Clash/Stagger của quái phụ (quái phụ không hề submit action nhắm lại Skill này
        # để mà Clash/Block cho đúng — splash là "quét sạch", không phải 1 trận đấu tay
        # đôi riêng) — chỉ áp Fragile multiplier RIÊNG của từng quái phụ cho nhất quán với
        # cách dmg thường tính (mirror `enemy_frag` trong vòng lặp chính). Kết quả trừ HP
        # ở đây tự động được `hp_before`/`newly_dead_enemies` ở CUỐI resolve_turn() bắt
        # đúng (hp_before đã chụp Ở TRÊN, trước pre-pass này), không cần code thêm gì cho
        # phần thưởng/escaped_count/Fixer Quest — dùng lại đúng cơ chế diff có sẵn.
        # CHỈ CẦN 1 Coin AOE trong Skill là cả Skill splash toàn bộ (any_is_aoe()).
        for pid, p in self.players.items():
            if p["hp"] <= 0 or not p.get("action"):
                continue
            splash_act = p["action"]
            if splash_act.get("type") != "skill":
                continue
            # ⚖️ Atk Weight (data/atk_weight.py): skill weight > 1 đánh thêm (weight - slot_weight mục tiêu chính)
            # ô khác, ưu tiên quái chưa bị ai nhắm. AOE Coin vẫn quét TOÀN BỘ như cũ.
            splash_skill_name = splash_act.get("skill_name", "Skill")
            _is_aoe = any_is_aoe(splash_act.get("coin_types"))
            if self._is_qoh_skill(p, splash_skill_name):
                self._qoh_plan_weight(p, splash_act)   # 💗 3-2: +Atk Weight theo Magical Arcana/Hysteria sẽ tiêu ở [Before Attack]
            _weight = get_atk_weight(splash_skill_name)
            if not _is_aoe and _weight <= 1:
                continue
            primary_target_id = splash_act.get("target_id")
            splash_value = splash_act.get("value", 0)
            if splash_value <= 0:
                continue
            _others = [(eid, e) for eid, e in self.enemies.items() if eid != primary_target_id and e["hp"] > 0]
            _sequential = False
            if _is_aoe:
                _splash_beats, _splash_tag = [_others], "AOE Coin!"
            else:
                _taken = {o["action"].get("target_id") for o in self.players.values()
                          if o is not p and o.get("hp", 0) > 0 and o.get("action")}
                # Mục tiêu chính đi qua vòng resolve chính (Clash/Block...) nên bị loại khỏi các nhịp lan ở đây.
                _beats = plan_weight_beats(splash_skill_name, primary_target_id, self.enemies.get(primary_target_id), _others, _taken)
                _splash_beats = [[t for t in beat if t[0] != primary_target_id] for beat in _beats]
                _splash_beats = [beat for beat in _splash_beats if beat]
                _sequential = get_atk_mode(splash_skill_name) == MODE_SEQUENTIAL
                _splash_tag = f"Atk Weight {_weight} {weight_squares(_weight)}".strip() + "!"
            # 🕷️ Furioso của Rien người chơi (Unfocused Volley): 9 lượt tung, MỖI XU đánh 1 mục tiêu ngẫu nhiên trong các ô Atk Weight
            # chọn được (xu 1 luôn vào mục tiêu chính để còn Clash). Pre-pass chỉ GÁN xu -> mục tiêu; sát thương mỗi mục tiêu
            # tính từ CHÍNH các xu của nó ngay khi engine tung xu (_clash_attack -> _apply_weight_coins).
            _vol_k, _vol_assign, _vol_per = None, None, None
            if (not _is_aoe and splash_skill_name in rien_kit.all_names()
                    and rien_kit.skill(splash_skill_name).get("furioso") and self._is_player_rien(p)):
                _vol_targets = [primary_target_id] + [_t[0] for _b in _splash_beats for _t in _b]
                _vol_n = max(1, rien_kit.total_tosses(splash_skill_name))
                _vol_per = splash_value / _vol_n
                _vol_k, _vol_assign = {}, []
                for _ci in range(_vol_n):
                    _pick = primary_target_id if _ci == 0 else random.choice(_vol_targets)
                    _vol_assign.append(_pick)
                    _vol_k[_pick] = _vol_k.get(_pick, 0) + 1
                splash_act["value"] = max(1, round(_vol_per * _vol_k.get(primary_target_id, 0)))   # phần của mục tiêu chính (đường cũ không có xu)
                splash_act["_vol_k_main"], splash_act["_vol_n"] = _vol_k.get(primary_target_id, 0), _vol_n
                splash_act["_vol_share"] = _vol_k.get(primary_target_id, 0) / _vol_n
                _splash_beats = [[_t for _t in _b if _vol_k.get(_t[0])] for _b in _splash_beats]
                _splash_beats = [_b for _b in _splash_beats if _b]
            _plan = {"beats": _splash_beats, "tag": _splash_tag, "sequential": _sequential, "value": splash_value,
                     "vol_k": _vol_k, "vol_per": _vol_per, "vol_assign": _vol_assign, "primary": primary_target_id, "done": False}
            if _is_aoe:
                self._apply_weight_legacy(p, splash_act, _plan, logs)   # AOE Coin: quét như cũ
            else:
                splash_act["_wt_plan"] = _plan   # Atk Weight: áp bằng xu thật khi engine tung; không tung được thì rơi về số roll sẵn (hậu xử lý)


        _turn_order = sorted(self.players.items(), key=lambda kv: -self._player_slot_speed(kv[1], _r)) if self.slots_enabled else list(self.players.items())
        for pid, p in _turn_order:
            if p["hp"] <= 0 or not p["action"]: continue
            self._flush_weight_logs(logs)   # dòng Atk Weight của người trước thuộc đúng đoạn log của họ
            action_boundaries.append((p["name"], len(logs)))
            self._mark_damage(p["name"])
            act = p["action"]
            
            if act.get("type") == "admin_skip": continue
            
            if not is_offensive(act):
                _rt = self.enemies.get(p.get("def_target"))
                _rt_txt = f" nhắm **{_rt['name']}**" if _rt else ""
                if act["type"] == "block":
                    if p.get("equip_key") == rodion.RODION_KEY:
                        logs.append(f"🔫 **{p['name']}** dùng **Fuck Off!** (Defense 1){_rt_txt}.")
                    else:
                        logs.append(f"🛡️ **{p['name']}** đang thủ thế{_rt_txt}.")
                    actor_group_images[p["name"]] = self._block_image(pid)  # 🎨 BƯỚC 6 (FIX)
                elif act["type"] == "evade":
                    if p.get("equip_key") == rodion.RODION_KEY:
                        logs.append(f"💨 **{p['name']}** dùng **Precognition** (Defense 2){_rt_txt}.")
                        actor_group_images[p["name"]] = self._evade_image(pid)  # ảnh Evade (trước đây rơi về ảnh Attack)
                    elif _rt:
                        logs.append(f"💨 **{p['name']}** chuẩn bị né{_rt_txt}.")
                        actor_group_images[p["name"]] = self._evade_image(pid)
                continue

            target_id = act.get("target_id")
            base_dmg = act["value"]

            # 💗 QoH E.G.O: sát thương rải theo Atk Weight (Quái + đồng đội nếu Corrosion) — resolve THẲNG rồi `continue`.
            if act.get("qoh_ego_pending"):
                self._qoh_ego_finalize(pid, p, act, logs)
            if act.get("qoh_ego_hits"):
                _ego_skip_main = self._qoh_ego_clash(pid, p, act, _r, is_first_slot_round, logs, clash_scenes)   # ⚔️ mục tiêu chính là Quái -> Clash
                _ego_hit_lines = []   # dòng kết quả cho cutscene đánh một chiều
                for _hi, (_k, _tid, _d) in enumerate(act["qoh_ego_hits"]):
                    if _hi == 0 and _ego_skip_main:
                        continue   # mục tiêu chính đã giải xong qua Clash
                    victim = (self.enemies if _k == "enemy" else self.players).get(_tid)
                    if victim is None or victim["hp"] <= 0:
                        continue
                    _m = incoming_damage_multiplier(ensure_status(victim))
                    if _k == "enemy":
                        _m *= self._resist_mult(p, act, victim["identity"])
                    dmg = round(_d * _m)
                    victim["hp"] = max(self._hp_floor(victim) if _k == "enemy" else 0, victim["hp"] - dmg)
                    _tag = "[ĂN MÒN] " if act.get("is_corrosion") else ""
                    logs.append(f"💗 **{p['name']}** dùng **{_tag}{act.get('ego_name')}**, trúng **{victim['name']}**, gây **{dmg}** sát thương!")
                    _ego_hit_lines.append(f"💥 **{victim['name']}** nhận **{dmg}** sát thương!")
                    if victim["hp"] <= 0:
                        logs.append(f"💀 **{victim['name']}** gục ngã!")
                if _ego_hit_lines and not _ego_skip_main:   # 🎬 đánh MỘT CHIỀU (không Clash): idle -> thoại -> ảnh E.G.O (đã Clash thì cutscene nằm trong scene Clash)
                    _corr = bool(act.get("is_corrosion"))
                    clash_scenes.append({
                        "engine": "v2", "ego_cast": True, "rounds": [], "winner": "a",
                        "actor_a_name": p["name"], "actor_b_name": "",
                        "idle_embed_a": {"image_url": qoh_don_kit.ego_idle_image(_corr) or self._don_idle(p, getattr(p["identity"], "clash_image_url", None) or p["identity"].image_url),
                                         "title": f"💗 {act.get('ego_name', 'E.G.O')}", "description": f"**{p['name']}** tụ lực…"},
                        "final_image_a": qoh_don_kit.ego_attack_image(_corr) or None,
                        "ego_quote": qoh_don_kit.ego_quote_payload(_corr),
                        "action_name": f"💗 E.G.O: {act.get('ego_name', '')}", "ego_lines": _ego_hit_lines,
                    })
                logs.extend("  ↳ " + _l for _l in act.get("qoh_ego_logs", []))
                actor_group_images[p["name"]] = act.get("ego_image_url") or self._attack_image(pid, False)
                continue

            # 🩸🔥 Mortenax Blade — EGO2 "Tenax Per Ignem": AOE kiểu CHIA (KHÁC AOE
            # thường của core/coin_types.py, vốn full dmg mọi mục tiêu) — resolve THẲNG
            # ở đây (per_target_dmg đã tính sẵn ở _roll_ego_mortenax(), qua
            # mortenax.split_ego2_damage()) rồi `continue`, KHÔNG chạy tiếp code EGO
            # thường bên dưới (code đó chỉ nhắm đúng 1 target_id).
            if act.get("mortenax_split_aoe"):
                any_hit = False
                for eid in act.get("mortenax_aoe_targets", []):
                    enemy = self.enemies.get(eid)
                    if enemy is None or enemy["hp"] <= 0:
                        continue
                    any_hit = True
                    dmg = round(
                        base_dmg * incoming_damage_multiplier(ensure_status(enemy))
                        * self._resist_mult(p, act, enemy["identity"])
                        * mortenax.infinite_fury_squad_multiplier(self.players)  # 🔥 Infinite Fury
                    )
                    enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - dmg)
                    logs.append(f"🔥 **{p['name']}** dùng **Tenax Per Ignem**, thiêu đốt **{enemy['name']}**, gây **{dmg}** sát thương!")
                    if enemy["hp"] <= 0:
                        logs.append(f"💀 **{enemy['name']}** gục ngã vì Tenax Per Ignem!")
                if not any_hit:
                    logs.append(f"🔥 **{p['name']}** dùng **Tenax Per Ignem** nhưng không còn mục tiêu nào sống để thiêu đốt.")
                # 🎨 BUGFIX — ưu tiên ảnh riêng của Tenax Per Ignem (act["ego_image_url"],
                # gán ở _roll_ego_mortenax() ngay lúc /ego) nếu có; fallback về ảnh Attack
                # Blazing Flames chung (hành vi cũ) nếu chưa có/rỗng.
                actor_group_images[p["name"]] = act.get("ego_image_url") or self._attack_image(pid, False)
                continue

            is_focus = act.get("variant") == "focus"
            _dmg_badge = damage_badge_for_action(p["equip_key"], act, ranged=p.get("ranged_form", False))
            act_name = (
                f"**[ĂN MÒN] {act.get('ego_name')}** {_dmg_badge}" if act.get("is_corrosion")
                else f"**E.G.O: {act.get('ego_name')}** {_dmg_badge}" if act["type"] == "ego"
                else f"**Đòn Tụ Lực** {_dmg_badge}" if is_focus
                else "**Clash**" if act["type"] == "clash"
                else f"**{act.get('skill_name', 'đòn đánh')}** {_dmg_badge}"
            )
            attack_count = 1   # (đã bỏ luật tự chế "Sanity 45 -> 2 đòn liên tiếp" — không có trong Limbus)

            # --- THE BLACK SILENCE: HỒI ỨC — Chí Tử (Execute) + Learn ---
            # Chỉ Skill 1-10 "Image of the Bygone(s)" mới có execute_result/learn_copy (None
            # với mọi Skill khác) — xem data/black_silence_bygone_phases.py + roll_skill() ở
            # trên. Damage (execute = đột tử/50% Max HP; Learn = dải Dice đã copy) đã được
            # tính SẴN vào `base_dmg`/act["value"] từ lúc /skill được gọi -> các nhánh log
            # "gây X sát thương" bên dưới TỰ ĐỘNG hiện đúng số liệu Chí Tử/Learn rồi, khối này
            # CHỈ thêm 1 dòng tường thuật RIÊNG cho roll Chí Tử/nguồn Learn, không tính lại dmg.
            execute_result = act.get("execute_result")
            if execute_result and execute_result.get("executed"):
                chain_hits = execute_result.get("chain_hits", [])
                target_is_boss = execute_result.get("target_is_boss")
                boss_note = " (Boss chỉ nhận **50% Max HP**, chuỗi còn lại KHÔNG đột tử)" if target_is_boss else " — **ĐỘT TỬ NGAY LẬP TỨC**"

                # Event cho đòn GỐC (Skill vừa gõ /skill) — LUÔN là hit đầu tiên trong
                # execute_chain_events của lượt này. base_dmg đã được tính sẵn ở
                # roll_skill() (50% Max HP cố định nếu lên Boss, HOẶC = HP hiện tại của
                # quái nếu đột tử thật — tức "instant_kill" luôn khớp với "not target_is_boss").
                execute_chain_events.append({
                    "actor_name": p["name"],
                    "skill_name": act.get("skill_name"),
                    "image_url": act.get("skill_image_url") or "",
                    "target_name": execute_result.get("target_name"),
                    "dmg": base_dmg,
                    "instant_kill": not target_is_boss,
                    "target_is_boss": target_is_boss,
                    "is_chain_hit": False,
                })

                # --- Áp dụng SÁT THƯƠNG THẬT của Chuỗi Đột Tử (không còn là hiệu ứng
                # tường thuật suông) — chạy NGAY SAU khi hp_before đã được chụp ở đầu
                # resolve_turn(), để mọi quái bị chuỗi giết vẫn được coi là "vừa chết
                # ĐÚNG lượt này" (newly_dead_enemies) như quái chết vì đòn thường. ---
                chain_result_parts = []
                if target_is_boss:
                    # Lên Boss: mỗi Skill còn lại KHÔNG đột tử, nhưng vẫn gây sát thương
                    # THƯỜNG (theo đúng dải Dice riêng của chính Skill đó) dồn thêm lên
                    # đúng Boss vừa bị Chí Tử — vẫn CÙNG 1 lượt, CÙNG 1 mục tiêu.
                    for hit in chain_hits:
                        sk = hit.get("skill")
                        if not sk or target_id not in self.enemies or self.enemies[target_id]["hp"] <= 0:
                            continue
                        chain_dmg = sum(random.randint(sk["dmg_min"], sk["dmg_max"]) for _hit in roll_coin_hits(sk.get("dice", 1)) if _hit)  # 🎯 Coin Hit 90%.
                        chain_dmg = round(chain_dmg * incoming_damage_multiplier(ensure_status(self.enemies[target_id])))  # 💔 Fragile
                        self.enemies[target_id]["hp"] = max(self._hp_floor(self.enemies[target_id]), self.enemies[target_id]["hp"] - chain_dmg)
                        chain_result_parts.append(f"`{hit['name']}` (+**{chain_dmg}** dmg thường)")
                        execute_chain_events.append({
                            "actor_name": p["name"],
                            "skill_name": hit["name"],
                            "image_url": sk.get("image_url", ""),
                            "target_name": self.enemies[target_id]["name"],
                            "dmg": chain_dmg,
                            "instant_kill": False,
                            "target_is_boss": True,
                            "is_chain_hit": True,
                        })
                else:
                    # Lên quái thường: MỖI Skill còn lại trong chuỗi đột tử NGAY 1 quái
                    # SỐNG KHÁC trên sân (không tính lại đúng mục tiêu gốc vừa bị đột tử
                    # ở trên, và không đột tử trùng 1 quái 2 lần) — dừng sớm nếu hết quái
                    # sống để "kéo theo".
                    already_hit = {target_id}
                    for hit in chain_hits:
                        alive_others = [
                            eid for eid, e in self.enemies.items()
                            if e["hp"] > 0 and eid not in already_hit
                        ]
                        if not alive_others:
                            break
                        chain_target_id = random.choice(alive_others)
                        already_hit.add(chain_target_id)
                        killed_hp = self.enemies[chain_target_id]["hp"]
                        self.enemies[chain_target_id]["hp"] = 0
                        chain_result_parts.append(f"`{hit['name']}` đột tử **{self.enemies[chain_target_id]['name']}**")
                        execute_chain_events.append({
                            "actor_name": p["name"],
                            "skill_name": hit["name"],
                            "image_url": (hit.get("skill") or {}).get("image_url", ""),
                            "target_name": self.enemies[chain_target_id]["name"],
                            "dmg": killed_hp,
                            "instant_kill": True,
                            "target_is_boss": False,
                            "is_chain_hit": True,
                        })

                if chain_result_parts:
                    chain_txt = f" Kéo theo **Chuỗi Đột Tử**: {', '.join(chain_result_parts)}!"
                elif chain_hits:
                    # Có Skill kéo theo trên lý thuyết nhưng không còn quái sống nào khác
                    # để nhắm tới (chỉ xảy ra ở nhánh quái thường).
                    chain_txt = " (Không còn quái sống nào khác để Chuỗi Đột Tử kéo theo.)"
                else:
                    chain_txt = ""

                logs.append(
                    f"☠️ **CHÍ TỬ!** **{p['name']}** dùng {act_name} kích hoạt Chí Tử lên "
                    f"**{execute_result.get('target_name', 'mục tiêu')}**{boss_note}.{chain_txt} "
                    f"Toàn bộ Skill Chí Tử đã mở khoá khoá **{execute_result['cooldown_all']}** CD."
                )

            learn_copy = act.get("learn_copy")
            if learn_copy and learn_copy.get("copied_from"):
                logs.append(
                    f"🎓 **Learn** sao chép dải Dice từ đòn **{learn_copy['copied_from']}** gần nhất "
                    f"({learn_copy['dice']} Dice, {learn_copy['dmg_min']}-{learn_copy['dmg_max']} DMG) để đọ Clash!"
                )

            action_image = self._attack_image(pid, is_focus)
            if act["type"] == "ego":
                ego_type = act.get('ego_type', 'sử dụng')
                if act.get("is_ego_proc"):
                    logs.append(f"💥 **[ĂN MÒN] PROC E.G.O!** **{p['name']}** đột nhiên mất kiểm soát và TỰ ĐỘNG kích hoạt **{act.get('ego_name', 'EGO')}**!")
                elif not act.get("is_corrosion"):
                    logs.append(f"🌟 **{p['name']}** đã {ego_type} E.G.O!")
                if act.get("ego_image_url"):
                    action_image = act["ego_image_url"]
            elif act["type"] == "skill":
                action_image = self._skill_image(pid, act)
            # 🎨 BƯỚC 6 (FIX) — chốt NGAY tại đây ảnh THẬT của hành động p vừa dùng
            # (attack/skill/ego, đã tính đủ mask/corrosion/ranged/phase2 qua 3 hàm
            # _attack_image()/_skill_image()/ego_image_url ở trên) — chốt TRƯỚC khi
            # biết thắng/thua Clash, vì group action_log_groups của CHÍNH p luôn phải
            # hiện ĐÚNG PHONG THÁI p đang thi triển, bất kể sau đó Clash/Block thắng
            # hay thua (Clash win/loss chỉ đổi SỐ LIỆU, không đổi việc p đang dùng
            # Skill/Attack/EGO gì). Không override cho actor khác (enemy) ở đây.
            actor_group_images[p["name"]] = action_image

            # target_id có thể là 1 đồng đội SỐNG (hoặc CHÍNH người dùng) nếu: (a) vừa
            # kích hoạt Ăn Mòn qua /ego và random trúng đồng đội (xem roll_ego()), (b)
            # attack/focus/clash bị "mất kiểm soát" lệch mục tiêu hoặc Proc EGO (xem
            # _roll_corrosion_action_outcome()), hoặc (c) Skill Ăn Mòn bị lệch mục tiêu
            # (xem _roll_corrosion_skill_outcome()).
            if target_id in self.players:
                target_player = self.players[target_id]
                if target_player["hp"] > 0:
                    is_self_hit = target_id == pid
                    blocked_by_angelica = False
                    self_target_dmg = round(
                        base_dmg * incoming_damage_multiplier(ensure_status(target_player))
                        * self._resist_mult(p, act, target_player["identity"])
                    )  # 💔 Fragile + ⚔️ Kháng: sát thương lệch mục tiêu vẫn tính đủ theo damage_type thật của đòn.
                    is_tiansha_strike = act.get("is_tiansha_strike", False)
                    if is_tiansha_strike:
                        # 🕸️ RYŌSHŪ — "Slay the Heavens - Tiansha" KHÔNG PHẢI Ăn Mòn mất
                        # kiểm soát, mà là Unopposed Attack CỐ Ý nhắm đồng minh (xem
                        # RYOSHU_TIANSHA_ALLY_CHANCE) — dùng message riêng, không lẫn với
                        # "MẤT KIỂM SOÁT" của Ăn Mòn để người chơi hiểu đúng lý do.
                        logs.append(
                            f"🗡️ **[TIANSHA] UNOPPOSED ATTACK!** **{p['name']}** dùng **Slay the "
                            f"Heavens - Tiansha** CỐ Ý chém thẳng vào đồng đội **{target_player['name']}** "
                            f"— đòn không thể chống đỡ, gây **{self_target_dmg}** sát thương!"
                        )
                    elif is_self_hit:
                        verb = "tự nã thẳng E.G.O vào" if act["type"] == "ego" else f"tự vung {act_name} trúng"
                        logs.append(f"🩸 **[ĂN MÒN] MẤT KIỂM SOÁT!** **{p['name']}** {verb} CHÍNH MÌNH, gây **{self_target_dmg}** sát thương!")
                    else:
                        verb = "nã thẳng E.G.O vào" if act["type"] == "ego" else f"vung {act_name} trúng"

                        # --- Kéo Tỉnh (BETA) — CHỈ khi chính "the black silence" đang Ăn
                        # Mòn vừa trúng đồng đội (KHÔNG áp dụng cho id khác) VÀ Angelica
                        # đang sống CÙNG team. Từ bản cập nhật này, CẢ 2 NẤC đều CHẶN
                        # ĐỨT hoàn toàn sát thương của đòn này (không chỉ riêng nấc 2 mới
                        # đổi trạng thái như trước) — đòn Ăn Mòn KHÔNG bao giờ gây damage
                        # thật lên đồng đội (kể cả chính Angelica) khi cô còn sống trong
                        # team, chỉ khác nhau ở việc nấc 2 mới dứt hẳn Ăn Mòn.
                        angelica = None
                        if p["equip_key"] == BLACK_SILENCE_KEY and p.get("corroded"):
                            angelica = next(
                                (pl for pl in self.players.values()
                                 if pl.get("equip_key") == ANGELICA_KEY and pl["hp"] > 0), None
                            )

                        if angelica is not None:
                            blocked_by_angelica = True
                            self.angelica_kill_pull_stage += 1
                            logs.append(
                                f"🩸 **[ĂN MÒN] MẤT KIỂM SOÁT!** **{p['name']}** {verb} đồng đội "
                                f"**{target_player['name']}**, nhưng **{angelica['name']}** đã CHẶN ĐỨNG đòn — "
                                f"KHÔNG có sát thương nào xảy ra!"
                            )
                            if self.angelica_kill_pull_stage >= 2:
                                p["sanity"] = 0
                                p["corroded"] = False
                                self.angelica_kill_pull_stage = 0
                                # FIX: khi kích hoạt Ăn Mòn, max_hp đã bị đẩy vọt lên theo
                                # corrosion_max_hp (VD 999 với The Black Silence — xem
                                # roll_ego() nhánh is_corrosion). Trước bản fix này, thoát Ăn
                                # Mòn qua Kéo Tỉnh KHÔNG trả max_hp về gốc (base_max_hp lấy từ
                                # chính identity.hp, giống hệt cách Angelica tự trả max_hp lúc
                                # Gỡ Mặt Nạ ở _roll_ego_angelica()) -> /id vẫn hiện HP gốc kiểu
                                # 999 dù đã hết Ăn Mòn. Đồng thời kẹp HP hiện tại xuống theo
                                # max_hp mới (tránh case HP > max_hp sau khi giảm trần).
                                base_max_hp = get_max_hp(p["identity"])
                                p["max_hp"] = base_max_hp
                                p["hp"] = min(p["hp"], base_max_hp)
                                logs.append(
                                    f"👋 **{angelica['name']}** tát mạnh vào mặt **{p['name']}** — "
                                    f"\"Tỉnh chưa?!\" Cơn Ăn Mòn tan biến, Tinh Thần trở lại **0**, Max HP trở về **{base_max_hp}**."
                                )
                                angelica_kill_pull_events.append({
                                    "stage": 2, "bs_name": p["name"], "angelica_name": angelica["name"],
                                })
                            else:
                                logs.append(
                                    f"⚠️ **{angelica['name']}** hoảng hốt nhìn **{p['name']}** mất kiểm soát — "
                                    f"\"Roland, đừng để Distort mất luôn ý chí của anh đấy!\""
                                )
                                angelica_kill_pull_events.append({
                                    "stage": 1, "bs_name": p["name"], "angelica_name": angelica["name"],
                                })
                        else:
                            logs.append(f"🩸 **[ĂN MÒN] MẤT KIỂM SOÁT!** **{p['name']}** {verb} đồng đội **{target_player['name']}** gây **{self_target_dmg}** sát thương!")

                    if not blocked_by_angelica:
                        # 🕸️🕷️ HoS — nếu mục tiêu THẬT là Ryōshū, có thể bị chuyển sang
                        # đồng đội HoS (Rien) đang ít máu nhất, xem core/house_of_spiders.py.
                        target_id, target_player = hos_redirect_damage(self, target_id, target_player)
                        self_target_dmg = consume_shield(ensure_status(target_player), self_target_dmg)  # 🕸️ Shield (HoS)
                        target_player["hp"] = mortenax.apply_player_hit(target_player, self_target_dmg, key_field="equip_key")
                        self._lose_sanity(target_player, 15)
                    if image_url is None: image_url = action_image
                    if target_player["hp"] <= 0:
                        logs.append(f"💀 **{target_player['name']}** đã tự kết liễu chính mình!" if is_self_hit else f"💀 **{target_player['name']}** đã chết dưới tay đồng đội!")
                continue

            alive_enemy_ids = [eid for eid, e in self.enemies.items() if e["hp"] > 0]
            if target_id not in alive_enemy_ids:
                if not alive_enemy_ids: continue 
                target_id = random.choice(alive_enemy_ids)
                logs.append(f"🔄 Địch cũ đã chết, **{p['name']}** chuyển mục tiêu sang **{self.enemies[target_id]['name']}**!")
            
            enemy = self.enemies[target_id]
            # 💔 Fragile (+10% dmg nhận) × ⚔️ Kháng (theo ĐÚNG damage_type thật của `act`,
            # xem _resist_mult()) — gộp chung thành 1 multiplier DUY NHẤT, tái dùng cho
            # MỌI điểm trừ HP của `enemy` do CHÍNH action `act` này gây ra bên dưới
            # (Clash thắng, Evade thất bại, Stagger, bồi đòn lúc Staggered,
            # xuyên Counter bằng Unbreakable, Đánh Đơn Phương/Đối Mặt) — KHÔNG đổi
            # base_dmg dùng để so thắng/thua Clash (chỉ số roll gốc mới công bằng để so).
            enemy_frag = incoming_damage_multiplier(ensure_status(enemy)) * self._resist_mult(p, act, enemy["identity"])
            enemy_frag *= 1.0 + self._level_damage_mod(p, act, enemy)   # chênh Offense/Defense Level cho đòn một chiều (đòn Clash đã tính trong _clash_attack)
            # 🔥 Infinite Fury (core/mortenax.py) — nếu có Mortenax Blade đang Blazing
            # Flames còn sống trong đội hình, +30% dmg NHẬN VÀO cho MỌI Quái, áp dụng
            # cho ĐÒN của BẤT KỲ ai trong đội (aura toàn đội, không riêng gì Mortenax) —
            # nhân THẲNG vào `enemy_frag`, tái dùng cho mọi nhánh trừ HP `enemy` bên
            # dưới (Clash thắng/Hit2, Evade thất bại, Stagger, bồi đòn Staggered, xuyên
            # Counter, Đánh Đơn Phương/Đối Mặt), giống hệt cách Fragile/Bladetrail/Kháng
            # đã gộp chung ở trên.
            enemy_frag *= mortenax.infinite_fury_squad_multiplier(self.players)
            # 🕸️ RYŌSHŪ — Bladetrail [Afterimage]: `enemy` đang mang debuff (gắn bởi
            # Skill "Tripleslash", xem roll_skill()) -> +1%dmg Slash NHẬN VÀO/10 stack
            # (trần +10%), áp dụng cho ĐÒN SLASH của BẤT KỲ ai gây lên nó (không riêng
            # Ryōshū) — nhân THẲNG vào `enemy_frag` (điểm chèn DUY NHẤT, tái dùng cho
            # mọi nhánh trừ HP `enemy` bên dưới, giống hệt cách Fragile/Kháng đã làm ở
            # trên) thay vì đổi signature `_resist_mult()` (rủi ro cao, hàm đó dùng ở
            # rất nhiều nơi khác trong file).
            enemy_bladetrail_status = ensure_status(enemy)
            if enemy_bladetrail_status.get("bladetrail", 0) > 0 and get_damage_type_for_action(
                p.get("equip_key"), act, ranged=p.get("ranged_form", False)
            ) == DAMAGE_SLASH:
                enemy_frag *= get_bladetrail_dmg_multiplier(enemy_bladetrail_status)
            # 🐛 FIX — QUÁI CHỈ ĐÁNH ĐÚNG 1 LẦN/TURN, Ở VÒNG Ô ĐẦU TIÊN (khớp docstring
            # next_action_is_one_sided(): "bất kỳ vòng Ô nào SAU vòng đầu tiên đều chắc
            # chắn One-Sided... Quái không còn action nào mới để 'đấu' lại nữa"). TRƯỚC
            # ĐÂY `e_act` luôn đọc thẳng `enemy["action"]` bất kể vòng Ô nào — action đó
            # CHỈ được set 1 lần bởi generate_ai_actions() ở CUỐI turn (is_final_slot_round)
            # và KHÔNG hề bị xoá/reset giữa các vòng Ô như player["action"] (Cog có gọi
            # clear_slot_round_action() cho player, nhưng KHÔNG có gì tương đương cho
            # enemy) — khiến action Quái (VD "attack" nhắm A) vẫn còn "sống" và bị coi là
            # Clash/Mutual hợp lệ ở MỌI vòng Ô sau đó trong CÙNG 1 turn, dù đáng lẽ phải
            # luôn là Đánh Đơn Phương. Từ vòng Ô thứ 2 trở đi (is_first_slot_round=False),
            # coi Quái như KHÔNG có action nào (sentinel `{}` thay vì None để không crash
            # `e_act.get("coin_types")` không có guard `e_act and` ở dòng dưới — mọi
            # chỗ khác đều tự short-circuit an toàn vì `{}` falsy).
            e_act = (enemy["action"] if (is_first_slot_round or enemy.get("slot_actions") is not None) else {}) or {}
            # 🎯 Ô của Quái nhắm Ô KHÁC của bạn -> không đối đầu với Ô này: bạn đánh một chiều, đòn đó của Quái
            # vẫn ra ở nhánh Quái (và coi như bạn KHÔNG đỡ/né được nó, xem p_act bên dưới).
            if (e_act and self._is_off_action(e_act) and e_act.get("target_id") == pid
                    and e_act.get("target_slot") is not None and e_act.get("target_slot") != _r):
                logs.append(f"↔️ Ô {_r + 1} của **{p['name']}** đánh Ô {enemy.get('_active_slot', 0) + 1} của **{enemy['name']}**, "
                            f"nhưng Ô đó nhắm Ô {e_act['target_slot'] + 1} của bạn — không đối đầu, đánh một chiều!")
                e_act = {}
            
            # 💥 AOE Coin = Unclashable — Skill loại này KHÔNG được ghép cặp vào Clash dù
            # 1 trong 2 bên submit "clash" (khớp CHÍNH XÁC điều kiện `clash_eligible` đã
            # wiring ở battle.py::resolve_turn() cho PvP), tự rơi về nhánh "Đánh Đơn
            # Phương" bên dưới. Enemy KHÔNG bao giờ dùng Skill (chỉ Attack/Clash — xem
            # docstring /guide_dungeon) nên e_act.get("coin_types") luôn None/["normal"]
            # trong thực tế, nhưng vẫn check cho đủ 2 chiều để không lệch pattern PvP.
            _only_ryo = (e_act.get("skill_name") in rien_kit.all_names()
                         and rien_kit.skill(e_act["skill_name"]).get("only_ryoshu_clash") and not self._is_ryoshu(p))
            _only_ryo = (_only_ryo
                         or self._furioso_ryoshu_gate(e_act.get("skill_name"), p, act)          # boss Rien -> người chơi
                         or (self._is_player_rien(p) and self._furioso_ryoshu_gate(act.get("skill_name"), enemy, e_act)))   # Rien người chơi -> quái
            clash_eligible = (
                not _only_ryo
                and not is_unclashable_multi(act.get("coin_types")) and not is_unclashable_multi(e_act.get("coin_types"))
                # 👑 "the black silence" KHÔNG còn cần ngoại lệ Unclashable riêng cho
                # EGO Ăn Mòn nữa — xem khối "_clash_sanity()" phía đầu file: Sanity âm
                # lúc Ăn Mòn giờ được PHẢN CHIẾU thành dương khi giải Clash (dùng ở
                # resolve_clash() bên dưới), nên nó Clash bình thường như mọi id khác
                # thay vì phải né Clash hoàn toàn như bản vá cũ.
            )
            _would_clash = (
                is_offensive(e_act) 
                and e_act.get("target_id") == pid 
                and (act.get("type") in CLASH_TYPES or e_act.get("type") in CLASH_TYPES)
                and clash_eligible
            )
            # ⚡ Speed từng Ô: chênh quá cao thì Ô chậm không đỡ/đối đầu được -> cả hai đòn thành một chiều.
            _spd_p = self._player_slot_speed(p, _r)
            _spd_e = self._enemy_slot_speed(enemy, enemy.get("_active_slot", _r))
            p["_mao_speeds"] = (_spd_p, _spd_e or 0)
            _spd_ok = slot_phase.speed_allows_clash(_spd_p, _spd_e)
            is_clashing = _would_clash and _spd_ok
            if _would_clash and not _spd_ok:
                logs.append(f"💨 Chênh tốc quá cao (Ô{_r + 1} ⚡**{p['name']}** {_spd_p} vs Ô{enemy.get('_active_slot', 0) + 1} ⚡**{enemy['name']}** {_spd_e}) — "
                            f"không thể Clash, hai đòn đánh một chiều!")

            if is_clashing:
                e_dmg = e_act["value"]
                logs.append(f"⚔️ **CLASH!** **{p['name']}** ({base_dmg}) va chạm với **{enemy['name']}** ({e_dmg})!")
                if act.get("lucky_triggered"):
                    logs.append(f"🍀 **LUCKY!** **{p['name']}** trúng Lucky Coin, sát thương x5!")

                # 🎲 BƯỚC 3 — thắng/thua Clash giờ giải THẬT theo round-by-round Coin
                # (core/coinflip.py::resolve_clash()) thay vì so tổng dmg đã roll 1 lần
                # (`base_dmg`/`e_dmg` cũ). `base_dmg`/`e_dmg` VẪN dùng nguyên để tính
                # SÁT THƯƠNG bên dưới (Fragile/Kháng/Unbreakable không đổi gì) — chỉ có
                # NGUỒN xác định ai thắng là đổi. Số Coin (dice) lấy từ chính action nếu
                # có (Skill/EGO), rơi về dice cơ bản của Identity nếu là Attack/Clash
                # thường (2 loại action này không tự mang field "dice" riêng).
                # 🔥 Sin Resonance — nối 3 Skill cùng hệ Tội Lỗi liên tiếp trở lên (theo
                # data/sin_affinity.py) -> +1 Power/Coin cho bên vừa dùng Skill đó (Quái
                # KHÔNG bao giờ dùng Skill, xem docstring đầu file, nên power_bonus_b
                # trong thực tế luôn 0 — vẫn gọi qua để tự reset streak của enemy nếu
                # cần, an toàn 100%).
                # ✅ Offense Level Diff — GIỜ ĐÃ CÓ DATA THẬT (core/user_level.py, mirror
                # ĐÚNG wiring của core/battle.py) — CHỈ áp cho `p` (người chơi), Quái
                # KHÔNG có Level riêng theo user nên fallback Level 1 cố định cho phía
                # `enemy` (offense_level_power_bonus() tự trả 0 nếu chênh lệch < 3).
                clash_dice_a = act.get("dice") or p.get("dice", 1)
                clash_dice_b = e_act.get("dice") or enemy.get("dice", 1)
                p_offense_level = self.offense_levels.get(pid, 1)
                if p.get("equip_key") == rodion.RODION_KEY:
                    p_offense_level += rodion.offense_level_mod(p)  # 🕷️ Overheat: Offense Level +3
                power_bonus_a = (
                    sin_resonance_bonus_for_action(p, p.get("equip_key"), act.get("type"), act.get("skill_name"))
                    + offense_level_power_bonus(p_offense_level, 1)
                    + self._rodion_clash_power(p, act)
                    + self._rien_level_clash_power(p, act, enemy)
                )
                power_bonus_b = (sin_resonance_bonus_for_action(enemy, enemy.get("equip_key"), e_act.get("type"), e_act.get("skill_name"))
                                 + self._rien_level_clash_power(enemy, e_act, p))
                # 👑 _clash_sanity() thay vì Sanity thô — CHỈ đổi khác cho ĐÚNG lúc
                # Black Silence tung EGO/Skill Ăn Mòn với Sanity âm (phản chiếu thành
                # dương), mọi trường hợp khác trả về y hệt player["sanity"]/
                # enemy["sanity"] cũ, xem khối comment đầu file.
                # 🔁 Clash VÒNG LẶP (clash_engine) — mỗi vòng cả 2 bên tung lại toàn bộ xu còn
                # sống, bên thấp hơn vỡ 1 xu. Level ATK cũ không còn quyết định Power.
                prof_a = self._clash_profile(p, act, clash_dice_a, target=enemy)
                e_act.update(_opp_act=act, _opp_key=p.get("equip_key"), _opp_ryoshu=self._is_ryoshu(p))
                prof_b = self._clash_profile(enemy, e_act, clash_dice_b, target=p)
                clash_result = clash_bridge.run_clash(
                    prof_a, prof_b, _clash_sanity(p, act), _clash_sanity(enemy, e_act),
                    power_bonus_a=power_bonus_a, power_bonus_b=power_bonus_b,
                )

                # ⚔️🎲 Lưu lại TOÀN BỘ round-by-round (clash_result["rounds"], vốn trước
                # đây bị tính ra rồi vứt bỏ — chỉ đọc "winner" cuối cùng) + tên/ảnh 2 bên
                # để cogs/combat.py dựng embed "quy trình so Coin" (UI kiểu Limbus Company
                # thật), gửi TRƯỚC embed kết quả cuối. Ảnh ưu tiên clash_image_url (tư thế
                # Clash riêng nếu Identity có khai báo), fallback image_url/idle nếu không.
                clash_scenes.append({
                    "actor_a_name": p["name"],
                    "actor_b_name": enemy["name"],
                    "actor_a_image": self._clash_round_img(p, getattr(p["identity"], "clash_image_url", None) or p["identity"].image_url),
                    "final_image_a": self._qoh_skill_final_img(p, act, action_image),   # 💗 QoH: vòng = ảnh Attack, kết quả = ảnh Skill
                    "actor_b_image": getattr(enemy["identity"], "clash_image_url", None) or enemy["identity"].image_url,
                    "action_name": act_name,
                    "dice_a": clash_dice_a,
                    "dice_b": clash_dice_b,
                    "rounds": clash_result["rounds"],
                    "winner": clash_result["winner"],
                    "remaining_a": clash_result["remaining_a"],
                    "remaining_b": clash_result["remaining_b"],
                    # 📊 SNAPSHOT HP/Sanity/Status NGAY LÚC BƯỚC VÀO CLASH (TRƯỚC khi sát
                    # thương Clash này được tính/trừ) — dùng dict(...) để COPY status,
                    # KHÔNG giữ reference, xem giải thích đầy đủ ở core/battle.py cùng
                    # đoạn (mirror y hệt, chỉ khác "equip_key" thay vì "identity_key").
                    "actor_a_hp": p.get("hp", 0),
                    "actor_a_max_hp": p.get("max_hp", 0),
                    "actor_a_sanity": p.get("sanity", 0),
                    "actor_a_status": dict(ensure_status(p)),
                    "actor_a_id_key": p.get("equip_key"), "rien_shin_a": _rien_shin_flag(p), "hurt_image_a": _don_hurt_flag(p),
                    "actor_b_hp": enemy.get("hp", 0),
                    "actor_b_max_hp": enemy.get("max_hp", 0),
                    "actor_b_sanity": enemy.get("sanity", 0),
                    "actor_b_status": dict(ensure_status(enemy)),
                    "actor_b_id_key": enemy.get("equip_key"), "rien_shin_b": _rien_shin_flag(enemy), "hurt_image_b": _don_hurt_flag(enemy),
                    # 🎲 Số sát thương THẬT đã roll (base_dmg/e_dmg, KHÁC "Power" Xu ở
                    # trên) — cả 2 bên ở nhánh này LUÔN đang tấn công (is_clashing chỉ
                    # kích hoạt khi e_act là hành động tấn công), nên dùng chung nhãn ATK
                    # mặc định, không cần label riêng như nhánh Block-vs-Skill (battle.py).
                    "actor_a_dmg_roll": base_dmg,
                    "actor_b_dmg_roll": e_dmg,
                    # ⚔️ Dữ liệu cho UI v2 (combat.py::_build_clash_round_embeds_v2).
                    "engine": "v2",
                    "clash_count": clash_result["clash_count"],
                    "cancelled": clash_result["cancelled"],
                    "slots": clash_result["slots"],
                    "profile_a": clash_result["profile_a"],
                    "profile_b": clash_result["profile_b"],
                    "attacks": {},
                })

                # 🕷️ RODION — Clash: -1 Eye mỗi Clash; thắng Clash mất (số Coin còn lại) Eye để
                # +dmg; thua Clash vs Attack Skill -> kích hoạt "Precognition" (1 lần/lượt, -5 Eye).
                # Mirror core/battle.py. (Chỉ điểm Clash chính player-vs-enemy ở đây.)
                rod_mult_a = 1.0  # hệ số Rodion khi thắng Clash (trước đây nhân thẳng base_dmg)
                if p.get("equip_key") == rodion.RODION_KEY:
                    rodion.on_clash(p)
                    _rem_a = clash_result.get("remaining_a", 0)
                    _rem_a = _rem_a if isinstance(_rem_a, int) else len(_rem_a or [])
                    if clash_result["winner"] == "a" and act.get("type") == "skill":
                        rod_mult_a = rodion.on_clash_win(p, act.get("skill_name"), _rem_a)
                    elif clash_result["winner"] == "b" and e_act.get("type") in ("attack", "skill", "ego") \
                            and rodion.on_attacked(p, "clash_lose"):
                        logs.append(f"👁️ **{p['name']}** kích hoạt Skill **Precognition** (thua Clash, -5 Eye).")

                # 🎲 Bên thắng TUNG LẠI xu còn sống như đòn thật; bên thua chỉ còn xu Unbreakable
                # đã nứt (Coin Power cố định 1). Hoà/huỷ -> không ai gây dmg.
                _cw = clash_result["winner"]
                dmg_a_clash = dmg_b_clash = 0
                if _cw in ("a", "b"):
                    dmg_a_clash = self._clash_attack(p, act, enemy, prof_a, clash_result, "a",
                                                     is_winner=(_cw == "a"), extra_mult=rod_mult_a)
                    dmg_b_clash = self._clash_attack(enemy, e_act, p, prof_b, clash_result, "b",
                                                     is_winner=(_cw == "b"))
                clash_scenes[-1]["attacks"] = dict(clash_result.get("attacks", {}))
                clash_scenes[-1]["effects"] = {"a": list(act.get("effect_logs") or []), "b": list(e_act.get("effect_logs") or [])}
                if clash_result["winner"] == "a":
                    clash_win_dmg = dmg_a_clash  # đã gồm Fragile + Kháng (engine v2)
                    logs.append(f"🏆 **{p['name']}** THẮNG CLASH bằng {act_name}! Gây **{clash_win_dmg}** sát thương!")
                    enemy_hp_before = enemy["hp"]
                    enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - clash_win_dmg)
                    # 💫 Stagger Threshold 75/50/25% Max HP — mỗi mốc nổ ĐÚNG 1 lần/trận
                    # (core/coinflip.py::check_stagger_thresholds()). Hiệu ứng THẬT (đã
                    # chốt): xuyên qua 1 mốc = bị STAGGER — tái dùng ĐÚNG hệ Freeze sẵn
                    # có (core/status_effects.py::apply_freeze(), 1 lượt mặc định) để
                    # Choáng 1 Lượt, CỘNG THÊM -15 Sanity riêng cho hiệu ứng Stagger này
                    # (KHÔNG gộp với dòng self._lose_sanity(enemy, 15) ngay dưới — đó là
                    # -15 Sanity THƯỜNG mỗi lần thua Clash, độc lập, cộng dồn bình thường
                    # nếu cả 2 cùng xảy ra 1 lượt). Xuyên NHIỀU mốc cùng lúc (đòn chí
                    # mạng) vẫn chỉ Choáng 1 Lượt (Freeze không cộng dồn thời lượng, xem
                    # docstring apply_freeze()), nhưng Sanity trừ theo TỪNG mốc.
                    _enemy_max_hp = enemy.get("max_hp", 0)
                    for _threshold in check_stagger_thresholds(enemy, enemy_hp_before, enemy["hp"], _enemy_max_hp):
                        logs.append(f"💫 **STAGGER!** **{enemy['name']}** vừa tụt xuống dưới **{round(_threshold * 100)}%** HP — bị Choáng 1 Lượt!")
                        clash_scenes[-1].setdefault("stagger", []).append((enemy["name"], round(_threshold * 100)))   # banner STAGGER trên embed Clash
                        apply_freeze(ensure_status(enemy))
                        self._lose_sanity(enemy, 15)
                    self._lose_sanity(enemy, 15)
                    self._add_active_sanity(p)
                    e_act["type"] = "cancelled" 
                    if image_url is None: image_url = action_image
                    self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                    self._maybe_status_kit_on_attack(p, enemy, act, logs)
                    self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                    self._maybe_status_kit_on_skill(p, enemy, act, logs)
                    self._maybe_status_kit_on_ego(p, enemy, act, logs)
                    # 🛡️ Unbreakable Coin — bên THUA (enemy) vẫn thi triển đòn của nó,
                    # Power mỗi Coin Unbreakable ép về 1 (khớp cơ chế thật, xem
                    # core/coin_types.py::resolve_clash_loss_damage_multi()). Enemy thực
                    # tế không có Skill mang Unbreakable nên nhánh này gần như luôn = 0,
                    # giữ lại cho đúng tính đối xứng với battle.py và phòng khi engine đổi sau.
                    enemy_loser_dmg = dmg_b_clash
                    if enemy_loser_dmg > 0:
                        enemy_loser_final = enemy_loser_dmg
                        logs.append(f"🛡️ **Unbreakable Coin!** Dù thua Clash, **{enemy['name']}** vẫn thi triển đòn bằng xu nứt (Coin Power cố định 1), gây thêm **{enemy_loser_final}** sát thương lên **{p['name']}**.")
                        # 🕸️🕷️ HoS — chỉ chuyển mục tiêu NHẬN HP damage (KHÔNG đổi ai
                        # được coi là "vừa thua Clash" cho các hiệu ứng khác bên dưới).
                        _hos_uid1, _hos_p1 = hos_redirect_damage(self, pid, p)
                        enemy_loser_final = consume_shield(ensure_status(_hos_p1), enemy_loser_final)  # 🕸️ Shield (HoS)
                        _hos_p1_hp_before = _hos_p1["hp"]
                        _hos_p1["hp"] = mortenax.apply_player_hit(_hos_p1, enemy_loser_final, key_field="equip_key")
                        if not e_act.get("no_stagger"):   # Indulgence/Remember/Furioso thua Clash: "cannot Stagger the target"
                            for _threshold in check_stagger_thresholds(_hos_p1, _hos_p1_hp_before, _hos_p1["hp"], _hos_p1.get("max_hp", 0)):
                                logs.append(f"💫 **STAGGER!** **{_hos_p1['name']}** vừa tụt xuống dưới **{round(_threshold * 100)}%** HP — bị Choáng 1 Lượt!")
                                apply_freeze(ensure_status(_hos_p1))
                                self._lose_sanity(_hos_p1, 15)
                elif clash_result["winner"] == "b":
                    clash_lose_dmg = dmg_b_clash  # 💔 Fragile + ⚔️ Kháng đã gồm trong engine v2
                    logs.append(f"💀 **{p['name']}** THUA CLASH! Bị quật ngược lại và nhận **{clash_lose_dmg}** sát thương!")
                    _hos_uid2, _hos_p2 = hos_redirect_damage(self, pid, p)
                    clash_lose_dmg = consume_shield(ensure_status(_hos_p2), clash_lose_dmg)  # 🕸️ Shield (HoS)
                    _hos_p2_hp_before = _hos_p2["hp"]
                    _hos_p2["hp"] = mortenax.apply_player_hit(_hos_p2, clash_lose_dmg, key_field="equip_key")
                    # 💫 Stagger Threshold — xem ghi chú ở nhánh THẮNG CLASH phía trên,
                    # áp cho ĐÚNG player thật sự nhận dmg (có thể bị HoS redirect sang
                    # đồng đội khác, `_hos_p2` chứ không phải `p`). Cũng tái dùng Freeze
                    # (Choáng 1 Lượt) + -15 Sanity RIÊNG cho Stagger, cộng dồn bình
                    # thường với dòng self._lose_sanity(p, 10) thua-Clash-thường ngay dưới.
                    for _threshold in check_stagger_thresholds(_hos_p2, _hos_p2_hp_before, _hos_p2["hp"], _hos_p2.get("max_hp", 0)):
                        logs.append(f"💫 **STAGGER!** **{_hos_p2['name']}** vừa tụt xuống dưới **{round(_threshold * 100)}%** HP — bị Choáng 1 Lượt!")
                        if _hos_p2.get("equip_key") == rodion.RODION_KEY and rodion.on_staggered(_hos_p2):
                            logs.append(f"🕷️ **{_hos_p2['name']}** hồi phục ngay khỏi Stagger lần đầu (Rodion)!")
                            continue
                        apply_freeze(ensure_status(_hos_p2))
                        self._lose_sanity(_hos_p2, 15)
                    self._lose_sanity(p, 10)
                    self._add_active_sanity(enemy)
                    e_act["type"] = "cancelled"
                    
                    # Cập nhật ảnh enemy Phase 2 nếu đang đánh Clash thua
                    self._maybe_burn(enemy["identity"], e_act, p, enemy["name"], logs)
                    self._maybe_status_kit_on_attack(enemy, p, e_act, logs)
                    self._maybe_status_kit_on_skill(enemy, p, e_act, logs)
                    self._maybe_status_kit_on_ego(enemy, p, e_act, logs)
                    # 🛡️ Unbreakable Coin — bên THUA (p) vẫn thi triển đòn của mình,
                    # Power mỗi Coin Unbreakable ép về 1 (khớp cơ chế thật, xem
                    # core/coin_types.py::resolve_clash_loss_damage_multi()).
                    player_loser_dmg = dmg_a_clash
                    if player_loser_dmg > 0:
                        player_loser_final = player_loser_dmg  # đã gồm Fragile + Kháng
                        logs.append(f"🛡️ **Unbreakable Coin!** Dù thua Clash, **{p['name']}** vẫn thi triển {act_name} bằng xu nứt (Coin Power cố định 1), gây thêm **{player_loser_final}** sát thương lên **{enemy['name']}**.")
                        enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - player_loser_final)
                    break 
                else:
                    # clash_result["winner"] == "draw" — cả 2 cùng hết Coin cùng vòng
                    # cuối (xem docstring resolve_clash()), khớp đúng ý gốc "nếu bằng
                    # clash thì đấu lại" — engine hiện tại chưa có cơ chế "đấu lại tự
                    # động trong lượt", nên vẫn coi là huỷ cả 2 đòn như hành vi cũ.
                    logs.append(f"⚖️ HÒA CLASH! Đòn của cả hai triệt tiêu lẫn nhau!")
                    e_act["type"] = "cancelled"
                    break

                    
            else:
                for hit in range(attack_count):
                    if enemy["hp"] <= 0: break
                    
                    if e_act and e_act.get("type") == "evade":
                        # 💨 Evade = CLASH (engine v2): thắng -> né hết (không gây sát thương, trừ khi có counter);
                        # thua -> như thua Clash thường, người chơi tung lại các xu còn sống.
                        _evd_def = get_evade_skill(enemy.get("equip_key"))
                        _evd_atk_dice = act.get("dice") or p.get("dice", 1)
                        _evd_pw_a = (
                            sin_resonance_bonus_for_action(p, p.get("equip_key"), act.get("type"), act.get("skill_name"))
                            + offense_level_power_bonus(self.offense_levels.get(pid, 1), 1)
                            + self._rodion_clash_power(p, act)
                            + self._rien_level_clash_power(p, act, enemy)
                        )
                        _evd_pw_b = sin_resonance_bonus_for_action(enemy, enemy.get("equip_key"), e_act.get("type"), e_act.get("skill_name"))
                        _evd_prof_a = self._clash_profile(p, act, _evd_atk_dice, target=enemy)
                        _evd_prof_b = clash_bridge.defense_profile(_evd_def)
                        evd_clash = clash_bridge.run_clash(
                            _evd_prof_a, _evd_prof_b, _clash_sanity(p, act), _clash_sanity(enemy, e_act),
                            power_bonus_a=_evd_pw_a, power_bonus_b=_evd_pw_b,
                        )
                        _evd_status = clash_status_line(evd_clash["total_power_b"], evd_clash["total_power_a"])
                        _evd_txt = clash_bridge.rounds_text(evd_clash, p["name"], enemy["name"])
                        if _evd_txt:
                            logs.append(f"🎲 **Va Chạm Coin (Né):** {_evd_txt}")
                        evade_fail_dmg = 0
                        if evd_clash["winner"] == "a":
                            evade_fail_dmg = self._clash_attack(p, act, enemy, _evd_prof_a, evd_clash, "a", is_winner=True)
                        enemy_evade_img = (enemy["identity"].phase2_image_urls.get("evade") if enemy.get("phase", 1) == 2 and enemy.get("equip_key") == "the index nursefather - rien" else enemy["identity"].ranged_evade_image_url if enemy.get("ranged_form") and enemy["identity"].has_ranged_form else enemy["identity"].evade_image_url)
                        clash_scenes.append({
                            "actor_a_name": p["name"], "actor_b_name": enemy["name"],
                            "actor_a_image": self._clash_round_img(p, getattr(p["identity"], "clash_image_url", None) or p["identity"].image_url),
                            "final_image_a": self._qoh_skill_final_img(p, act, action_image),   # 💗 QoH: vòng = ảnh Attack, kết quả = ảnh Skill
                            "actor_b_image": enemy_evade_img,
                            "action_name": "Evade", "dice_a": _evd_atk_dice, "dice_b": _evd_prof_b.n_coins,
                            "rounds": evd_clash["rounds"], "winner": evd_clash["winner"],
                            "remaining_a": evd_clash["remaining_a"], "remaining_b": evd_clash["remaining_b"],
                            "actor_a_hp": p.get("hp", 0), "actor_a_max_hp": p.get("max_hp", 0),
                            "actor_a_sanity": p.get("sanity", 0), "actor_a_status": dict(ensure_status(p)),
                            "actor_a_id_key": p.get("equip_key"), "rien_shin_a": _rien_shin_flag(p), "hurt_image_a": _don_hurt_flag(p),
                            "actor_b_hp": enemy.get("hp", 0), "actor_b_max_hp": enemy.get("max_hp", 0),
                            "actor_b_sanity": enemy.get("sanity", 0), "actor_b_status": dict(ensure_status(enemy)),
                            "actor_b_id_key": enemy.get("equip_key"), "rien_shin_b": _rien_shin_flag(enemy), "hurt_image_b": _don_hurt_flag(enemy),
                            "actor_a_dmg_roll": evade_fail_dmg or base_dmg, "actor_a_dmg_roll_label": "🎲 Sát Thương",
                            "actor_b_dmg_roll": 0, "actor_b_dmg_roll_label": "💨 Né",
                            "engine": "v2", "clash_count": evd_clash["clash_count"], "cancelled": evd_clash["cancelled"],
                            "slots": evd_clash["slots"], "profile_a": evd_clash["profile_a"], "profile_b": evd_clash["profile_b"],
                            "attacks": dict(evd_clash.get("attacks", {})),
                            "effects": {"a": list(act.get("effect_logs") or []), "b": []},
                        })
                        if evd_clash["winner"] == "b":
                            logs.append(f"💨 **{enemy['name']}** né thành công đòn đánh từ **{p['name']}** (thắng Clash, còn dư {evd_clash['remaining_b']} Coin) — {_evd_status}!")
                            self._lose_sanity(p, 5)
                            self._add_active_sanity(enemy)
                            if image_url is None: image_url = enemy_evade_img
                            if is_counter(_evd_def):
                                self._counter_strike(enemy, p, True, pid, evd_clash, "b", _evd_prof_b, _evd_def["name"], logs)
                        elif evd_clash["winner"] == "draw":
                            logs.append(f"⚖️ **{enemy['name']}** HOÀ Clash khi né đòn của **{p['name']}** — cả 2 cùng vỡ sạch Coin, không ai mất máu!")
                            if image_url is None: image_url = enemy_evade_img
                        else:
                            logs.append(f"🎯 **TRÚNG ĐÍCH!** **{p['name']}** dùng {act_name} trúng **{enemy['name']}** sau khi thắng Clash với đòn né ({_evd_status}), gây **{evade_fail_dmg}** sát thương.")
                            enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - evade_fail_dmg)
                            self._add_active_sanity(p)
                            if image_url is None: image_url = action_image
                            self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                            self._maybe_status_kit_on_attack(p, enemy, act, logs)
                            self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                            self._maybe_status_kit_on_skill(p, enemy, act, logs)
                            self._maybe_status_kit_on_ego(p, enemy, act, logs)
                        break  # Evade chỉ Clash 1 lần
                    elif e_act and e_act.get("type") == "block":
                        # 💥 Đã chạm ngưỡng Choáng Toàn Cục (BOSS_GLOBAL_STAGGER_THRESHOLD_PERCENT)
                        # -> Block của quái này KHÔNG còn tác dụng nữa, bất kể e_act["value"]
                        # bao nhiêu -> luôn True Damage NGUYÊN VẸN (KHÔNG nhân x2 — x2 là hình
                        # phạt riêng của "đỡ trượt" phía trên ngưỡng, dưới ngưỡng không còn khái
                        # niệm "đỡ" để mà trượt nữa).
                        if enemy.get("global_stagger_triggered", False):
                            bypass_dmg = self._engine_free_hit(p, act, enemy)
                            if bypass_dmg is None:
                                bypass_dmg = round(base_dmg * enemy_frag)  # 💔 Fragile
                            logs.append(f"💥 **{enemy['name']}** đã CHOÁNG TOÀN THÂN, Block mất tác dụng — dính trọn **{bypass_dmg}** True Damage!")
                            enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - bypass_dmg)
                            self._add_active_sanity(p)
                            if image_url is None: image_url = action_image
                            self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                            self._maybe_status_kit_on_attack(p, enemy, act, logs)
                            self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                            self._maybe_status_kit_on_skill(p, enemy, act, logs)
                            self._maybe_status_kit_on_ego(p, enemy, act, logs)
                        else:
                            # 🎲 Block vs Skill/Clash/EGO nhắm THẲNG vào quái đang thủ —
                            # giải THẬT theo round-by-round Coin (core/coinflip.py::
                            # resolve_clash()), THAY cho so 1 số `e_act["value"] >=
                            # base_dmg` cũ. Dice = số Coin đã roll ở roll_block()/action
                            # gốc (Skill/EGO mang field "dice" riêng, Attack/Clash thường
                            # rơi về đúng player["dice"]/enemy["dice"]).
                            atk_dice = act.get("dice") or p.get("dice", 1)
                            def_dice = enemy.get("dice", 1)
                            # 🔥 Sin Resonance — bên tấn công (p) nhận bonus nếu vừa nối
                            # đủ streak Skill cùng hệ; enemy KHÔNG dùng Skill (docstring
                            # đầu file) nên power_bonus_b luôn 0 trong thực tế.
                            # ✅ Offense Level Diff — mirror ĐÚNG điểm gọi resolve_clash()
                            # đầu tiên phía trên (CHỈ áp cho p, enemy fallback Level 1).
                            power_bonus_a = (
                                sin_resonance_bonus_for_action(p, p.get("equip_key"), act.get("type"), act.get("skill_name"))
                                + offense_level_power_bonus(self.offense_levels.get(pid, 1), 1)
                                + self._rodion_clash_power(p, act)
                                + self._rien_level_clash_power(p, act, enemy)
                            )
                            power_bonus_b = (sin_resonance_bonus_for_action(enemy, enemy.get("equip_key"), e_act.get("type"), e_act.get("skill_name"))
                                 + self._rien_level_clash_power(enemy, e_act, p))
                            # 🔁 Engine v2 (vòng lặp) — [On Use] của data/skill_effects.py đã chạy trong
                            # _clash_profile(); Block của quái = Base Power (value chia đều số xu, Coin Power 0).
                            prof_a = self._clash_profile(p, act, atk_dice, target=enemy)
                            e_act.update(_opp_act=act, _opp_key=p.get("equip_key"), _opp_ryoshu=self._is_ryoshu(p))
                            prof_b = self._clash_profile(enemy, e_act, def_dice, target=p)
                            block_clash = clash_bridge.run_clash(
                                prof_a, prof_b, _clash_sanity(p, act), _clash_sanity(enemy, e_act),
                                power_bonus_a=power_bonus_a, power_bonus_b=power_bonus_b,
                            )
                            # ⚔️ Coin Power CỦA p (bên tấn công) — đây MỚI là con số THẬT
                            # gây sát thương nếu p thắng Clash phá Block (nhánh "else" bên
                            # dưới: stagger = coin_dmg_a * 2 * enemy_frag), KHÔNG PHẢI
                            # base_dmg (ATK dice roll) — 2 số ĐỘC LẬP nhau hoàn toàn, roll
                            # ATK không hề được dùng ở nhánh phá Block. Tính trước ở đây để
                            # hiển thị ĐÚNG số sẽ gây dmg ngay trong embed round-by-round
                            # (xem clash_scenes.append() bên dưới), tránh hiểu lầm "ATK
                            # roll 0 mà vẫn mất nửa máu = bug" (đã có người chơi report).
                            # Engine v2: sát thương THẬT từng xu của p khi phá Block (đã gồm Kháng + Fragile
                            # + [On Hit]/[Heads Hit] của skill); Stagger = số này x2 (luật nhà giữ nguyên).
                            coin_dmg_a = 0
                            if block_clash["winner"] == "a":
                                coin_dmg_a = self._clash_attack(p, act, enemy, prof_a, block_clash, "a", is_winner=True)
                            if p.get("equip_key") == rodion.RODION_KEY:
                                # 🕷️ RODION — Block-vs-Skill: -1 Eye/Clash; thắng thì +dmg theo Eye mất.
                                rodion.on_clash(p)
                                if block_clash["winner"] == "a" and act.get("type") == "skill":
                                    coin_dmg_a = int(round(coin_dmg_a * rodion.on_clash_win(
                                        p, act.get("skill_name"), block_clash["remaining_a"])))
                            _rounds_txt = clash_bridge.rounds_text(block_clash, p["name"], enemy["name"])
                            if _rounds_txt:
                                logs.append(f"🎲 **Va Chạm Coin (Block):** {_rounds_txt}")

                            # ⚔️🎲 Lưu data đầy đủ cho embed "quy trình so Coin" chi tiết
                            # (cogs/combat.py::_build_clash_round_embeds()) — TRƯỚC ĐÂY
                            # nhánh Block ở Dungeon KHÔNG hề gọi clash_scenes.append(),
                            # nên dù thắng hay thua đều CHỈ hiện đúng 1 dòng log phẳng,
                            # KHÔNG có embed round-by-round + nhãn mức độ như bên PvP
                            # (core/battle.py). Từ bản này, mirror ĐÚNG cấu trúc dict của
                            # battle.py để bật lại đầy đủ, cho CẢ 2 chiều thắng/thua.
                            clash_scenes.append({
                                "actor_a_name": p["name"],
                                "actor_b_name": enemy["name"],
                                "actor_a_image": self._clash_round_img(p, getattr(p["identity"], "clash_image_url", None) or p["identity"].image_url),
                                "final_image_a": self._qoh_skill_final_img(p, act, action_image),   # 💗 QoH: vòng = ảnh Attack, kết quả = ảnh Skill
                                "actor_b_image": enemy["identity"].block_image_url,
                                "action_name": "Block",
                                "dice_a": atk_dice,
                                "dice_b": def_dice,
                                "rounds": block_clash["rounds"],
                                "winner": block_clash["winner"],
                                "remaining_a": block_clash["remaining_a"],
                                "remaining_b": block_clash["remaining_b"],
                                "actor_a_hp": p.get("hp", 0),
                                "actor_a_max_hp": p.get("max_hp", 0),
                                "actor_a_sanity": p.get("sanity", 0),
                                "actor_a_status": dict(ensure_status(p)),
                                "actor_a_id_key": p.get("equip_key"), "rien_shin_a": _rien_shin_flag(p), "hurt_image_a": _don_hurt_flag(p),
                                "actor_b_hp": enemy.get("hp", 0),
                                "actor_b_max_hp": enemy.get("max_hp", 0),
                                "actor_b_sanity": enemy.get("sanity", 0),
                                "actor_b_status": dict(ensure_status(enemy)),
                                "actor_b_id_key": enemy.get("equip_key"), "rien_shin_b": _rien_shin_flag(enemy), "hurt_image_b": _don_hurt_flag(enemy),
                                # ⚠️ Chỉ hiện base_dmg (ATK roll) khi p KHÔNG thắng Clash —
                                # lúc đó số này đúng là chưa dùng tới gì cả (thua/hoà =
                                # không ai mất máu, hoặc info tham khảo). Khi p THẮNG
                                # (phá Block, winner=="a") -> đổi sang hiện coin_dmg_a,
                                # đúng con số sẽ nhân đôi thành Stagger dmg thật, xem
                                # ghi chú ở chỗ tính coin_dmg_a phía trên.
                                "actor_a_dmg_roll": coin_dmg_a if block_clash["winner"] == "a" else base_dmg,
                                "actor_a_dmg_roll_label": (
                                    "⚔️ Coin Power (Stagger = số này x2)"
                                    if block_clash["winner"] == "a"
                                    else "🎲 Sát Thương (ATK) đã roll"
                                ),
                                "actor_b_dmg_roll": e_act.get("value", 0),
                                "actor_b_dmg_roll_label": "🛡️ Phòng Thủ (DEF) đã roll",
                                # ⚔️ UI v2 (combat.py::_build_clash_round_embeds_v2)
                                "engine": "v2",
                                "clash_count": block_clash["clash_count"],
                                "cancelled": block_clash["cancelled"],
                                "slots": block_clash["slots"],
                                "profile_a": block_clash["profile_a"],
                                "profile_b": block_clash["profile_b"],
                                "attacks": dict(block_clash.get("attacks", {})),
                                "effects": {"a": list(act.get("effect_logs") or []), "b": []},
                            })

                            # 🏷️ Nhãn mức độ chênh lệch Power TỪ GÓC NHÌN của enemy (bên
                            # đang Block) — dùng CHUNG cho cả 3 nhánh thắng/hoà/thua bên
                            # dưới, y hệt cách embed round-by-round vừa bật lại ở trên:
                            # thắng chỉ ra Cân Bằng..Áp Đảo, THUA có thể ra bất kỳ mốc
                            # nào (kể cả Rất Bất Lợi), không còn hiện suông không rõ mức
                            # độ chênh lệch bao nhiêu.
                            _block_status_line = clash_status_line(
                                block_clash["total_power_b"], block_clash["total_power_a"]
                            )
                            if block_clash["winner"] == "b":
                                logs.append(f"🛡️ **{enemy['name']}** thủ thành công {act_name} của **{p['name']}** (THẮNG CLASH Coin, còn dư {block_clash['remaining_b']} Coin) — {_block_status_line}!")
                                self._lose_sanity(p, 5)
                                enemy_block_img = (enemy["identity"].phase2_image_urls.get("block") if enemy.get("phase", 1) == 2 and enemy.get("equip_key") == "the index nursefather - rien" else enemy["identity"].ranged_block_image_url if enemy.get("ranged_form") and enemy["identity"].has_ranged_form else enemy["identity"].block_image_url)
                                if image_url is None: image_url = enemy_block_img
                            elif block_clash["winner"] == "draw":
                                logs.append(f"⚖️ **{enemy['name']}** HÒA CLASH Coin với **{p['name']}** — cả 2 cùng vỡ sạch Coin, không ai mất máu!")
                                if image_url is None: image_url = action_image
                            else:
                                stagger = round(coin_dmg_a * 2)  # Stagger x2; coin_dmg_a đã gồm Fragile (engine v2) nên không nhân enemy_frag lần nữa.
                                logs.append(f"💫 **{enemy['name']}** THUA CLASH Coin ({_block_status_line}), vỡ phòng thủ! Bị STAGGER nhận **{stagger}** sát thương (Coin Power x2)!")
                                enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - stagger)
                                self._lose_sanity(enemy, 15)
                                e_act["type"] = "staggered"
                                if image_url is None: image_url = action_image
                                self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                                self._maybe_status_kit_on_attack(p, enemy, act, logs)
                                self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                                self._maybe_status_kit_on_skill(p, enemy, act, logs)
                                self._maybe_status_kit_on_ego(p, enemy, act, logs)
                    elif e_act and e_act.get("type") == "staggered":
                        staggered_followup_dmg = self._engine_free_hit(p, act, enemy)
                        if staggered_followup_dmg is None:
                            staggered_followup_dmg = round(base_dmg * enemy_frag)  # 💔 Fragile
                        staggered_followup_dmg = self._rien_player_hit(p, enemy, act, staggered_followup_dmg, logs)   # 🕷️ Rien: Grace + Device
                        logs.append(f"⚠️ **{p['name']}** bồi thêm đòn trúng **{enemy['name']}** đang choáng, gây **{staggered_followup_dmg}** sát thương!")
                        enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - staggered_followup_dmg)
                        self._add_active_sanity(p)
                        if image_url is None: image_url = action_image
                        self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                        self._maybe_status_kit_on_attack(p, enemy, act, logs)
                        self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                        self._maybe_status_kit_on_skill(p, enemy, act, logs)
                        self._maybe_status_kit_on_ego(p, enemy, act, logs)
                    elif e_act and e_act.get("type") == "skill" and any_is_counter(e_act.get("coin_types")) and act["type"] in ("skill", "ego"):
                        # 🔁 Counter Coin — mirror battle.py: quái ĐANG dùng 1 "Skill" mang
                        # Counter Coin VÀ p đang tấn công bằng Skill/EGO -> huỷ đòn của p
                        # (trừ khi p mang Unbreakable). Trong THỰC TẾ nhánh này gần như
                        # LUÔN chết (dead code) vì AI Quái CHỈ dùng Đánh thường/Clash, KHÔNG
                        # BAO GIỜ dùng Skill (xem docstring /guide_dungeon) — giữ lại đúng
                        # 2 chiều để không lệch pattern PvP, và tự động có tác dụng ngay nếu
                        # sau này quái được gán Skill mang Counter Coin.
                        if counter_cancels_action_multi(act.get("coin_types")):
                            logs.append(f"🔁 **Counter Coin!** **{enemy['name']}** phản đòn, HUỶ BỎ hoàn toàn {act_name} của **{p['name']}**!")
                            if image_url is None: image_url = action_image
                        else:
                            unbreakable_dmg = self._engine_free_hit(p, act, enemy)
                            if unbreakable_dmg is None:
                                unbreakable_dmg = round(base_dmg * enemy_frag)  # 💔 Fragile
                            logs.append(f"🛡️ **Unbreakable Coin!** **{p['name']}** dùng {act_name} xuyên qua Counter của **{enemy['name']}**, vẫn gây **{unbreakable_dmg}** sát thương.")
                            enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - unbreakable_dmg)
                            self._add_active_sanity(p)
                            if image_url is None: image_url = action_image
                            self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                            self._maybe_status_kit_on_attack(p, enemy, act, logs)
                            self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                            self._maybe_status_kit_on_skill(p, enemy, act, logs)
                            self._maybe_status_kit_on_ego(p, enemy, act, logs)
                    else:
                        is_mutual = (e_act and e_act.get("type") in ("attack", "clash") and e_act.get("target_id") == pid)
                        _unop = rien_state.unopposed_taken_mult(enemy) if enemy.get("equip_key") == rien_kit.RIEN_KEY else 1.0   # 🕷️ Rien, the Father [Imitation]
                        mutual_onesided_dmg = round(base_dmg * enemy_frag * _unop)  # 💔 Fragile
                        # 🕷️ Furioso (Rien người chơi) đánh KHÔNG Clash: vẫn tung đủ 9 xu qua engine như khi Clash
                        # (vũ khí/crit từng xu, Atk Weight, Unfocused Volley), chỉ không có đối thủ để chọi.
                        if self._engine_hit_wanted(p, act):   # skill Rien / Furioso (Volley) / AoE Atk Weight / có [On Hit]: tung xu thật
                            _fprof = self._clash_profile(p, act, act.get("dice") or p.get("dice", 1), target=enemy)
                            _fres = {"slots": {"a": [{"state": "alive", "coin_type": _t} for _t in _fprof.coin_types], "b": []},
                                     "clash_count": 0, "rounds": []}
                            _fdmg = self._clash_attack(p, act, enemy, _fprof, _fres, "a", is_winner=True, one_way=True)
                            self._queue_hit_scene(p, act, enemy, _fres)
                            if act.get("value", 0) > 0:   # đã tung lại xu: dùng kết quả đó kể cả 0 sát thương
                                _fc = (_fres.get("attacks", {}).get("a") or {}).get("coins", [])
                                _row = " ".join(f"{'🔴' if _c.get('heads') else '🟤'}{_c.get('damage', 0)}" + (f"→Q{_c['target_id']}" if _c.get('target_id') is not None else "") for _c in _fc)
                                _k, _n = act.get("_vol_k_main"), act.get("_vol_n")
                                _share = f" — mục tiêu này nhận {_k}/{_n} xu" if (_k is not None and _n) else ""
                                logs.append(f"🎲 **{p['name']}** tung {len(_fc)} xu (không Clash{(', Atk Weight ' + str(get_atk_weight(act.get('skill_name')))) if get_atk_weight(act.get('skill_name')) > 1 else ''}): {_row}{_share}")
                                mutual_onesided_dmg = round(_fdmg * _unop)   # Fragile/kháng đã nằm trong _clash_attack
                        mutual_onesided_dmg = self._rien_player_hit(p, enemy, act, mutual_onesided_dmg, logs)   # 🕷️ Rien: Grace + Device
                        if _unop < 1.0:
                            logs.append(f"🕷️ **{enemy['name']}** chịu Unopposed Attack: sát thương nhận −{round((1 - _unop) * 100)}%.")
                        if is_mutual:
                            logs.append(f"💥 **ĐỐI MẶT!** **{p['name']}** dùng {act_name} chém trúng **{enemy['name']}** gây **{mutual_onesided_dmg}** sát thương.")
                        else:
                            logs.append(f"🎯 **ĐÁNH LÉN (ONE-SIDED)!** **{p['name']}** dùng {act_name} trúng **{enemy['name']}** gây **{mutual_onesided_dmg}** sát thương.")
                            
                        enemy["hp"] = max(self._hp_floor(enemy), enemy["hp"] - mutual_onesided_dmg)
                        self._add_active_sanity(p)
                        if image_url is None: image_url = action_image
                        self._maybe_burn(p["identity"], act, enemy, p["name"], logs)
                        self._maybe_status_kit_on_attack(p, enemy, act, logs)
                        self._maybe_bloodied_hand_effect(p["equip_key"], act, enemy, p["name"], logs)
                        self._maybe_status_kit_on_skill(p, enemy, act, logs)
                        self._maybe_status_kit_on_ego(p, enemy, act, logs)

        self._flush_weight_logs(logs)
        for _wpid, _wpp in self.players.items():   # Atk Weight mà đòn chính KHÔNG đi qua engine tung xu: rơi về số roll sẵn, chỉ khi mục tiêu chính thật sự mất máu
            _wa = _wpp.get("action") or {}
            _wp = _wa.get("_wt_plan")
            if _wp and not _wp.get("done"):
                _wp["done"] = True
                _wm = _wp["primary"]
                if _wm in self.enemies and self.enemies[_wm]["hp"] < hp_before.get(("enemy", _wm), 0):
                    self._apply_weight_legacy(_wpp, _wa, _wp, logs)

        # 🐛 FIX — cùng lý do với `e_act` ở trên: Quái CHỈ được RA ĐÒN thật (trừ HP người
        # chơi) đúng 1 lần/turn, ở vòng Ô đầu tiên. Nếu không gate `is_first_slot_round`
        # ở đây, action đã lưu của Quái (VD "attack" gây 40 dmg) sẽ bị lặp lại NGUYÊN
        # VẸN — trừ thêm HP người chơi — ở MỌI vòng Ô còn lại trong CÙNG 1 turn thật (mỗi
        # lần có người dùng lệnh /attack, /skill... kích hoạt thêm 1 vòng resolve_turn()),
        # dù Quái không hề "đánh" thêm gì mới. Đây chính là nguyên nhân hành động preview
        # ở "Kẻ Địch (Lượt Tiếp Theo)" bị lệch khỏi diễn biến thật khi turn có từ 2 vòng Ô
        # trở lên (nhiều người chơi/nhiều Ô).
        # 🎰 Ô quái còn dư (quái nhiều Ô hơn số vòng Ô của người chơi) ra đòn NỐT ở vòng cuối: đánh một chiều
        # (người chơi đã dùng hết Ô nên không còn hành động nào để đối đầu/đỡ).
        _extra_enemy_passes = 0
        if is_final_slot_round:
            _extra_enemy_passes = max([len(_e.get("slot_actions") or []) - len(_e.get("_used_slots") or ())
                                       for _e in self.enemies.values()
                                       if _e["hp"] > 0 and _e.get("slot_actions") is not None] + [0])
        _saved_player_actions = None
        for _slot_pass in range(1 + _extra_enemy_passes):
            if _slot_pass == 1:
                _saved_player_actions = {_pid: _pl.get("action") for _pid, _pl in self.players.items()}
                for _pl in self.players.values():
                    _pl["action"] = None
            if _slot_pass >= 1:
                for _e in self.enemies.values():
                    _sa = _e.get("slot_actions") or []
                    _left = [_j for _j in range(len(_sa)) if _j not in (_e.get("_used_slots") or ())]
                    if _e["hp"] > 0 and not _e.get("_skip_slots") and _left:
                        _k = _left[0]
                        _e.setdefault("_used_slots", set()).add(_k)
                        _e["_active_slot"] = _k
                        _e["action"] = _sa[_k]
                    else:
                        _e["action"] = None
            for eid, e in self.enemies.items():
                if e["hp"] <= 0 or not e["action"] or not (is_first_slot_round or e.get("slot_actions") is not None): continue
                action_boundaries.append((e["name"], len(logs)))
                self._mark_damage(e["name"])
                act = e["action"]
            
                if is_offensive(act) and act["type"] != "cancelled":
                    alive_players = [pid for pid, p in self.players.items() if p["hp"] > 0]
                    enemy_attack_img = e["identity"].phase2_image_urls.get("attack") if e.get("phase", 1) == 2 and e.get("equip_key") == "the index nursefather - rien" else e["identity"].attack_image_url
                    # 🎨 BƯỚC 6 (FIX) — Quái CHỈ dùng Attack/Clash (không có Skill riêng, xem
                    # docstring đầu file "Quái không xài Skill!") nên ảnh THẬT của nhóm
                    # action_log_groups của CHÍNH quái này luôn là enemy_attack_img.
                    actor_group_images[e["name"]] = enemy_attack_img

                    if not alive_players: break
                        
                    target_id = act.get("target_id")
                    if target_id not in alive_players:
                        target_id = random.choice(alive_players)
                        act["target_id"] = target_id
                    
                    player = self.players[target_id]
                    p_act = player["action"]
                    if (p_act and act.get("target_slot") is not None and act.get("target_slot") != _r and _slot_pass == 0):
                        p_act = None  # Ô vòng này của bạn không phải Ô bị nhắm -> không đỡ/né/đối mặt được đòn này
                    dmg = act["value"]
                    # 💔 Fragile × ⚔️ Kháng (theo ĐÚNG damage_type thật của `act` — quái chỉ
                    # dùng Attack/Clash nên luôn tra atk_damage_type của chính Identity đó,
                    # xem _resist_mult()) — gộp chung, tái dùng cho MỌI điểm trừ HP của
                    # `player` do CHÍNH action `act` này gây ra bên dưới (Evade thất bại,
                    # Stagger, bồi đòn lúc Staggered, Đánh Đơn Phương/Đối Mặt) — KHÔNG đổi
                    # `dmg` dùng để so Block.
                    player_frag = incoming_damage_multiplier(ensure_status(player)) * self._resist_mult(e, act, player["identity"])
                    player_frag *= 1.0 + self._level_damage_mod(e, act, player)   # chênh Offense/Defense Level cho đòn một chiều
                    # 🕸️ RYŌSHŪ — String Severance: -7.5% dmg NHẬN VÀO / stack (trần 4 stack
                    # = -30%, khớp số thật "giảm 30% nếu hạ hết Nursefather" — xem stack đã
                    # được cộng ở khối "RYŌSHŪ (Blade of the House of Spiders)" trong
                    # resolve_turn(), phần newly_dead_players). Buff RIÊNG của chính Ryōshū,
                    # KHÔNG lan sang đồng đội equip id khác — nhân THẲNG vào `player_frag`
                    # (điểm chèn DUY NHẤT, tái dùng cho mọi nhánh trừ HP `player` bên dưới)
                    # thay vì đổi signature `_resist_mult()` (rủi ro cao, hàm đó dùng ở rất
                    # nhiều nơi khác trong file).
                    if player["equip_key"] == "ryoshu blade" and player.get("string_severance", 0) > 0:
                        player_frag *= max(0.0, 1 - player["string_severance"] * 0.075)
                    # ⚔️ Quái chỉ dùng Đánh Thường/Clash (không có Skill riêng, xem docstring
                    # đầu file) -> luôn tra theo atk_damage_type của chính Identity đó.
                    _e_dmg_badge = damage_badge_for_action(e.get("equip_key"), act, ranged=e.get("ranged_form", False))

                    # Ghi lại đòn (thử) nhắm gần nhất vào người chơi này — dùng cho Skill
                    # "Learn" (Phase cuối The Black Silence, xem roll_skill()::copy_clash).
                    # Copy ĐÚNG dải Dice THẬT của quái (get_atk_range + số Dice), KHÔNG phải
                    # con số dmg đã roll xong — quái trong engine không dùng Skill (chỉ
                    # Attack/Clash theo ATK stat), nên "Skill" duy nhất có dải Dice để copy
                    # chính là dải ATK gốc của nó.
                    if act.get("type") in ("attack", "clash"):
                        atk_min, atk_max = get_atk_range(e["identity"], ranged=e.get("ranged_form", False))
                        player["last_enemy_action"] = {
                            "name": f"{e['identity'].name} ({act['type']})",
                            "dmg_min": atk_min, "dmg_max": atk_max, "dice": e.get("dice", 1),
                            "action_type": act["type"],
                        }

                    if player["ego_awakened"]:
                        manifest_result = self._resolve_manifest_counter(target_id, e, act["type"], logs)
                        if not manifest_result["dodged"]:
                            counter_dmg = round(
                                manifest_result["counter_dmg"] * incoming_damage_multiplier(ensure_status(e))
                                * self._resist_mult(player, {"type": "attack"}, e["identity"])
                                * mortenax.infinite_fury_squad_multiplier(self.players)  # 🔥 Infinite Fury
                            )  # 💔 Fragile + ⚔️ Kháng (Manifest Counter luôn dùng đòn Đánh Thường của defender)
                            e["hp"] = max(self._hp_floor(e), e["hp"] - counter_dmg)
                        if image_url is None: image_url = manifest_result["image_url"]
                    elif p_act and p_act.get("type") == "evade" and self._def_covers(player, eid):
                        # 💨 Evade = CLASH (engine v2). Thắng: né hết (counter thì đánh trả); thua: như thua Clash thường.
                        self._rodion_activate_defense(player, "evade", e)  # 🕷️ [On Use] Precognition (nếu là Rodion)
                        _is_rod = player.get("equip_key") == rodion.RODION_KEY
                        _evd_def = dict(get_evade_skill(player.get("equip_key")))
                        if _is_rod:
                            _evd_def["coins"] = max(int(_evd_def.get("coins", 1)), rodion.PRECOG_DICE)
                        _evd_atk_dice = act.get("dice") or e.get("dice", 1)
                        _evd_pw_a = sin_resonance_bonus_for_action(e, e.get("equip_key"), act.get("type"), act.get("skill_name"))
                        _evd_pw_b = (
                            sin_resonance_bonus_for_action(player, player.get("equip_key"), p_act.get("type"), p_act.get("skill_name"))
                            + offense_level_power_bonus(self.offense_levels.get(target_id, 1), 1)
                            + (player.get("rodion_precog_power", 0) if _is_rod else 0)
                        )
                        _evd_prof_a = self._clash_profile(e, act, _evd_atk_dice, target=player)
                        _evd_prof_b = clash_bridge.defense_profile(_evd_def)
                        evd_clash = clash_bridge.run_clash(
                            _evd_prof_a, _evd_prof_b, _clash_sanity(e, act), _clash_sanity(player, p_act),
                            power_bonus_a=_evd_pw_a, power_bonus_b=_evd_pw_b,
                        )
                        _evd_status = clash_status_line(evd_clash["total_power_b"], evd_clash["total_power_a"])
                        _evd_txt = clash_bridge.rounds_text(evd_clash, e["name"], player["name"])
                        if _evd_txt:
                            logs.append(f"🎲 **Va Chạm Coin (Né):** {_evd_txt}")
                        evade_fail_p_dmg = 0
                        if evd_clash["winner"] == "a":
                            evade_fail_p_dmg = self._clash_attack(e, act, player, _evd_prof_a, evd_clash, "a", is_winner=True)
                        clash_scenes.append({
                            "actor_a_name": e["name"], "actor_b_name": player["name"],
                            "actor_a_image": getattr(e["identity"], "clash_image_url", None) or e["identity"].image_url,
                            "actor_b_image": self._evade_image(target_id),
                            "action_name": "Evade", "dice_a": _evd_atk_dice, "dice_b": _evd_prof_b.n_coins,
                            "rounds": evd_clash["rounds"], "winner": evd_clash["winner"],
                            "remaining_a": evd_clash["remaining_a"], "remaining_b": evd_clash["remaining_b"],
                            "actor_a_hp": e.get("hp", 0), "actor_a_max_hp": e.get("max_hp", 0),
                            "actor_a_sanity": e.get("sanity", 0), "actor_a_status": dict(ensure_status(e)),
                            "actor_a_id_key": e.get("equip_key"), "rien_shin_a": _rien_shin_flag(e), "hurt_image_a": _don_hurt_flag(e),
                            "actor_b_hp": player.get("hp", 0), "actor_b_max_hp": player.get("max_hp", 0),
                            "actor_b_sanity": player.get("sanity", 0), "actor_b_status": dict(ensure_status(player)),
                            "actor_b_id_key": player.get("equip_key"), "rien_shin_b": _rien_shin_flag(player), "hurt_image_b": _don_hurt_flag(player),
                            "actor_a_dmg_roll": evade_fail_p_dmg or dmg, "actor_a_dmg_roll_label": "🎲 Sát Thương",
                            "actor_b_dmg_roll": 0, "actor_b_dmg_roll_label": "💨 Né",
                            "engine": "v2", "clash_count": evd_clash["clash_count"], "cancelled": evd_clash["cancelled"],
                            "slots": evd_clash["slots"], "profile_a": evd_clash["profile_a"], "profile_b": evd_clash["profile_b"],
                            "attacks": dict(evd_clash.get("attacks", {})),
                            "effects": {"a": list(act.get("effect_logs") or []), "b": []},
                        })
                        if evd_clash["winner"] == "draw":
                            logs.append(f"⚖️ **{player['name']}** HÒA Clash khi né đòn của **{e['name']}** — cả 2 cùng vỡ sạch Coin, không ai mất máu!")
                            if image_url is None: image_url = self._evade_image(target_id)
                        elif evd_clash["winner"] == "b":
                            logs.append(f"💨 **{player['name']}** né thành công đòn từ **{e['name']}** (thắng Clash, còn dư {evd_clash['remaining_b']} Coin) — {_evd_status}!")
                            self._add_active_sanity(player)
                            if image_url is None: image_url = self._evade_image(target_id)
                            if _is_rod:
                                _rw = rodion.precog_on_evade(player)
                                if _rw["poise"] or _rw["sp"]:
                                    rodion.add_poise(player, _rw["poise"], _rod_poise_cfg(player["equip_key"]).get("max_stack", _ROD_POISE_MAX))
                                    player["sanity"] = min(45, player["sanity"] + _rw["sp"])
                                    logs.append(f"👁️ **{player['name']}** — Precognition: +{_rw['poise']} Poise, +{_rw['sp']} SP.")
                                self._rodion_precog_counter(player, e, logs)
                            if is_counter(_evd_def):
                                self._counter_strike(player, e, False, eid, evd_clash, "b", _evd_prof_b, _evd_def["name"], logs)
                        else:
                            logs.append(f"⚠️ **TRÚNG ĐÍCH!** NÉ THẤT BẠI (THUA CLASH Coin — {_evd_status}) **{e['name']}** cắn trúng **{player['name']}** {_e_dmg_badge} gây **{evade_fail_p_dmg}** sát thương!")
                            target_id, player = hos_redirect_damage(self, target_id, player)
                            target_id, player = self._mortenax_infinite_fury_redirect(target_id, player)
                            evade_fail_p_dmg = consume_shield(ensure_status(player), evade_fail_p_dmg)  # 🕸️ Shield (HoS)
                            player["hp"] = mortenax.apply_player_hit(player, evade_fail_p_dmg, key_field="equip_key")
                            self._lose_sanity(player, 10)
                            if image_url is None: image_url = enemy_attack_img
                            self._maybe_burn(e["identity"], act, player, e["name"], logs)
                            self._maybe_status_kit_on_attack(e, player, act, logs)
                            self._maybe_status_kit_on_skill(e, player, act, logs)
                            self._maybe_status_kit_on_ego(e, player, act, logs)
                    elif p_act and p_act.get("type") == "block" and self._def_covers(player, eid):
                        # 🛡️ Block/Guard/Counter = CLASH (engine v2) với đòn của quái.
                        atk_dice = act.get("dice") or e.get("dice", 1)
                        def_dice = player.get("dice", 1)
                        self._rodion_activate_defense(player, "block", e)  # 🕷️ [On Use] Fuck Off! (nếu là Rodion)
                        if player.get("equip_key") == rodion.RODION_KEY and rodion.is_fuck_off_active(player):
                            def_dice = max(def_dice, rodion.FO_COINS)  # "Fuck Off!" có 2 Coin
                        power_bonus_a = sin_resonance_bonus_for_action(e, e.get("equip_key"), act.get("type"), act.get("skill_name"))
                        power_bonus_b = (
                            sin_resonance_bonus_for_action(player, player.get("equip_key"), p_act.get("type"), p_act.get("skill_name"))
                            + offense_level_power_bonus(self.offense_levels.get(target_id, 1), 1)
                            + self._rodion_fo_power(player)
                        )
                        _blk_def = self._guard_skill_for(player)  # Guard/Counter thật; thiếu -> khoảng DEF (Don: theo form)
                        if _blk_def:
                            _blk_prof_b = clash_bridge.defense_profile(_blk_def)
                            self._don_defense_hook(player, _blk_def, _blk_prof_b, logs)
                        else:
                            _blk_lo, _blk_hi = get_def_range(player["identity"])
                            _blk_prof_b = clash_bridge.make_profile("Block", def_dice, _blk_lo, _blk_hi)
                        _blk_prof_a = self._clash_profile(e, act, atk_dice, target=player)
                        block_clash = clash_bridge.run_clash(
                            _blk_prof_a, _blk_prof_b, _clash_sanity(e, act), _clash_sanity(player, p_act),
                            power_bonus_a=power_bonus_a, power_bonus_b=power_bonus_b,
                        )
                        # Sát thương THẬT từng xu của quái nếu nó thắng Clash (đã gồm Kháng + Fragile).
                        coin_dmg_a = 0
                        if block_clash["winner"] == "a":
                            coin_dmg_a = self._clash_attack(e, act, player, _blk_prof_a, block_clash, "a", is_winner=True)
                        if player.get("equip_key") == rodion.RODION_KEY:
                            # 🕷️ RODION — Block-vs-Attack: -1 Eye/Clash; thắng với Fuck Off! thì phản đòn.
                            rodion.on_clash(player)
                            if block_clash["winner"] == "b" and rodion.is_fuck_off_active(player):
                                _fo_w = rodion.fuck_off_on_win()
                                _est = ensure_status(e)
                                gain_burn(_est, _fo_w["burn"]); gain_tremor(_est, _fo_w["tremor"])
                                logs.append(f"🔫 **Fuck Off!** — **{e['name']}** nhận {_fo_w['burn']} Bỏng + {_fo_w['tremor']} Chấn Động!")
                                _fo_rolls = rodion.fuck_off_counter_rolls(block_clash["remaining_b"])
                                _fo_dmg = round(sum(_fo_rolls) * incoming_damage_multiplier(_est)
                                                * self._resist_mult(player, {"type": "skill", "skill_name": "Fuck Off!"}, e["identity"]))
                                e["hp"] = max(self._hp_floor(e), e["hp"] - _fo_dmg)
                                logs.append(f"🔫 **Fuck Off!** phản đòn {len(_fo_rolls)} Coin, gây **{_fo_dmg}** sát thương lên **{e['name']}**!")
                            elif block_clash["winner"] == "a" and rodion.on_attacked(player, "clash_lose"):
                                logs.append(f"👁️ **{player['name']}** kích hoạt Skill **Precognition** (thua Clash, -5 Eye).")
                        _rounds_txt = clash_bridge.rounds_text(block_clash, e["name"], player["name"])
                        if _rounds_txt:
                            logs.append(f"🎲 **Va Chạm Coin (Block):** {_rounds_txt}")
                        clash_scenes.append({
                            "actor_a_name": e["name"], "actor_b_name": player["name"],
                            "actor_a_image": getattr(e["identity"], "clash_image_url", None) or e["identity"].image_url,
                            "actor_b_image": player["identity"].block_image_url,
                            "action_name": "Block", "dice_a": atk_dice, "dice_b": def_dice,
                            "rounds": block_clash["rounds"], "winner": block_clash["winner"],
                            "remaining_a": block_clash["remaining_a"], "remaining_b": block_clash["remaining_b"],
                            "actor_a_hp": e.get("hp", 0), "actor_a_max_hp": e.get("max_hp", 0),
                            "actor_a_sanity": e.get("sanity", 0), "actor_a_status": dict(ensure_status(e)),
                            "actor_a_id_key": e.get("equip_key"), "rien_shin_a": _rien_shin_flag(e), "hurt_image_a": _don_hurt_flag(e),
                            "actor_b_hp": player.get("hp", 0), "actor_b_max_hp": player.get("max_hp", 0),
                            "actor_b_sanity": player.get("sanity", 0), "actor_b_status": dict(ensure_status(player)),
                            "actor_b_id_key": player.get("equip_key"), "rien_shin_b": _rien_shin_flag(player), "hurt_image_b": _don_hurt_flag(player),
                            "actor_a_dmg_roll": coin_dmg_a if block_clash["winner"] == "a" else dmg,
                            "actor_a_dmg_roll_label": (
                                "⚔️ Coin Power (Stagger = số này x2)" if block_clash["winner"] == "a" else "🎲 Sát Thương (ATK) đã roll"
                            ),
                            "actor_b_dmg_roll": p_act.get("value", 0), "actor_b_dmg_roll_label": "🛡️ Phòng Thủ (DEF) đã roll",
                            "engine": "v2", "clash_count": block_clash["clash_count"], "cancelled": block_clash["cancelled"],
                            "slots": block_clash["slots"], "profile_a": block_clash["profile_a"], "profile_b": block_clash["profile_b"],
                            "attacks": dict(block_clash.get("attacks", {})),
                            "effects": {"a": list(act.get("effect_logs") or []), "b": []},
                        })
                        _block_status_line = clash_status_line(block_clash["total_power_b"], block_clash["total_power_a"])
                        if block_clash["winner"] == "b":
                            logs.append(f"🛡️ **{player['name']}** thủ thành công đòn của **{e['name']}** (THẮNG CLASH Coin, còn dư {block_clash['remaining_b']} Coin) — {_block_status_line}!")
                            if image_url is None: image_url = self._block_image(target_id)
                            if is_counter(_blk_def):
                                self._counter_strike(player, e, False, eid, block_clash, "b", _blk_prof_b, _blk_def["name"], logs)
                        elif block_clash["winner"] == "draw":
                            logs.append(f"⚖️ **{player['name']}** HÒA CLASH Coin với **{e['name']}** — cả 2 cùng vỡ sạch Coin, không ai mất máu!")
                            if image_url is None: image_url = self._block_image(target_id)
                        elif player.get("ryoshu_stagger_immune"):
                            immune_dmg = coin_dmg_a  # đã gồm Fragile + Kháng (engine v2)
                            logs.append(f"🕸️ **{player['name']}** ĐỠ TRƯỢT (thua Clash Coin, {_block_status_line}) nhưng MIỄN NHIỄM STAGGER — chỉ nhận **{immune_dmg}** sát thương (theo Coin Power), không bị choáng!")
                            target_id, player = hos_redirect_damage(self, target_id, player)
                            target_id, player = self._mortenax_infinite_fury_redirect(target_id, player)
                            immune_dmg = consume_shield(ensure_status(player), immune_dmg)  # 🕸️ Shield (HoS)
                            player["hp"] = mortenax.apply_player_hit(player, immune_dmg, key_field="equip_key")
                            self._lose_sanity(player, 10)
                            if image_url is None: image_url = enemy_attack_img
                            self._maybe_burn(e["identity"], act, player, e["name"], logs)
                            self._maybe_status_kit_on_attack(e, player, act, logs)
                            self._maybe_status_kit_on_skill(e, player, act, logs)
                            self._maybe_status_kit_on_ego(e, player, act, logs)
                        else:
                            stagger = round(coin_dmg_a * 2)  # Stagger x2 (luật nhà giữ nguyên); coin_dmg_a đã gồm Fragile.
                            logs.append(f"💫 **{player['name']}** THUA CLASH Coin ({_block_status_line}), vỡ phòng thủ! Bị STAGGER nhận **{stagger}** sát thương (Coin Power x2)!")
                            target_id, player = hos_redirect_damage(self, target_id, player)
                            target_id, player = self._mortenax_infinite_fury_redirect(target_id, player)
                            stagger = consume_shield(ensure_status(player), stagger)  # 🕸️ Shield (HoS)
                            player["hp"] = mortenax.apply_player_hit(player, stagger, key_field="equip_key")
                            self._lose_sanity(player, 15)
                            p_act["type"] = "staggered"
                            if image_url is None: image_url = enemy_attack_img
                            self._maybe_burn(e["identity"], act, player, e["name"], logs)
                            self._maybe_status_kit_on_attack(e, player, act, logs)
                            self._maybe_status_kit_on_skill(e, player, act, logs)
                            self._maybe_status_kit_on_ego(e, player, act, logs)
                    elif p_act and p_act.get("type") == "staggered":
                        staggered_followup_p_dmg = self._engine_free_hit(e, act, player)
                        if staggered_followup_p_dmg is None:
                            staggered_followup_p_dmg = round(dmg * player_frag)  # 💔 Fragile
                        elif act.get("_free_row"):
                            logs.append(f"🎲 **{e['name']}** tung xu (không Clash): {act.pop('_free_row')}")
                        logs.append(f"⚠️ **{e['name']}** bồi thêm đòn trúng **{player['name']}** {_e_dmg_badge} đang choáng, gây **{staggered_followup_p_dmg}** sát thương!")
                        # 🕸️🕷️ HoS — xem ghi chú ở nhánh evade phía trên.
                        target_id, player = hos_redirect_damage(self, target_id, player)
                        # 🔥 Infinite Fury — xem core/mortenax.py, gọi SAU HoS redirect.
                        target_id, player = self._mortenax_infinite_fury_redirect(target_id, player)
                        staggered_followup_p_dmg = consume_shield(ensure_status(player), staggered_followup_p_dmg)  # 🕸️ Shield (HoS)
                        player["hp"] = mortenax.apply_player_hit(player, staggered_followup_p_dmg, key_field="equip_key")
                        self._lose_sanity(player, 10)
                        if image_url is None: image_url = enemy_attack_img
                        self._maybe_burn(e["identity"], act, player, e["name"], logs)
                        self._maybe_status_kit_on_attack(e, player, act, logs)
                        self._maybe_status_kit_on_skill(e, player, act, logs)
                        self._maybe_status_kit_on_ego(e, player, act, logs)
                    else:
                        is_mutual = (p_act and p_act.get("type") in ("attack", "skill", "clash", "ego") and p_act.get("target_id") == eid)
                        mutual_onesided_p_dmg = self._engine_free_hit(e, act, player)
                        if mutual_onesided_p_dmg is None:
                            mutual_onesided_p_dmg = round(dmg * player_frag)  # 💔 Fragile
                        elif act.get("_free_row"):
                            logs.append(f"🎲 **{e['name']}** tung xu (không Clash): {act.pop('_free_row')}")
                        if player.get("equip_key") == rodion.RODION_KEY and rodion.on_attacked(player, "unopposed"):
                            logs.append(f"👁️ **{player['name']}** kích hoạt Skill **Precognition** (bị đánh Unopposed, -3 Eye).")
                        if is_mutual:
                            logs.append(f"💥 **ĐỐI MẶT!** **{e['name']}** cắn trúng **{player['name']}** {_e_dmg_badge} gây **{mutual_onesided_p_dmg}** sát thương!")
                        else:
                            logs.append(f"⚠️ **ĐÁNH LÉN (ONE-SIDED)!** **{e['name']}** đánh trúng **{player['name']}** {_e_dmg_badge} gây **{mutual_onesided_p_dmg}** sát thương!")
                        
                        # 🕸️🕷️ HoS — xem ghi chú ở nhánh evade phía trên.
                        target_id, player = hos_redirect_damage(self, target_id, player)
                        # 🔥 Infinite Fury — xem core/mortenax.py, gọi SAU HoS redirect.
                        target_id, player = self._mortenax_infinite_fury_redirect(target_id, player)
                        mutual_onesided_p_dmg = consume_shield(ensure_status(player), mutual_onesided_p_dmg)  # 🕸️ Shield (HoS)
                        player["hp"] = mortenax.apply_player_hit(player, mutual_onesided_p_dmg, key_field="equip_key")
                        self._lose_sanity(player, 10)
                        if image_url is None: image_url = enemy_attack_img
                        self._maybe_burn(e["identity"], act, player, e["name"], logs)
                        self._maybe_status_kit_on_attack(e, player, act, logs)
                        self._maybe_status_kit_on_skill(e, player, act, logs)
                        self._maybe_status_kit_on_ego(e, player, act, logs)

                # 🕷️ Atk Weight của Furioso (boss): đã chia theo XU THẬT trong _clash_attack. Đường số-roll-sẵn cũ chỉ còn khi đòn chính
                # không đi qua engine tung xu NHƯNG người chơi bị nhắm thật sự mất máu (không còn lan khi bị né/đỡ thắng).
                _bt = act.get("target_id")
                if act.get("_wt_plan") is None and _bt in self.players and self.players[_bt]["hp"] < hp_before.get(("player", _bt), 0):
                    self._rien_furioso_spread(e, act, logs)
                self._flush_weight_logs(logs)
                if act.get("_spread_total"):   # gắn tổng phần lan vào scene Clash của chính skill này -> embed hiện TOTAL gộp
                    for _sc in reversed(clash_scenes):
                        if act.get("skill_name") in ((_sc.get("profile_a") or {}).get("name"), (_sc.get("profile_b") or {}).get("name")):
                            _sc["spread_total"] = act["_spread_total"]
                            break

        if _saved_player_actions is not None:
            for _pid, _act in _saved_player_actions.items():
                self.players[_pid]["action"] = _act
        # --- KIỂM TRA CHUYỂN PHASE ---
        # Ghi lại ĐÚNG những entity nào vừa chuyển Phase trong lượt này (không phải
        # entity nào đang ở Phase 2 sẵn từ trước) -> cog dùng để tự động gửi kèm 1
        # embed trạng thái Phase mới (giống /id) ngay sau embed "Kết Quả Lượt", thay vì
        # chỉ đổi ảnh trong embed kết quả rồi im lặng như trước.
        phase_transitions = []
        for pid, p in self.players.items():
            trans_img = self._check_phase_transition(p, logs)
            if trans_img:
                image_url = trans_img
                phase_transitions.append({"id": pid, "is_player": True})
        for eid, e in self.enemies.items():
            trans_img = self._check_phase_transition(e, logs)
            if trans_img:
                image_url = trans_img
                phase_transitions.append({"id": eid, "is_player": False})

        self._apply_angelica_blacksilence_combo(logs)

        # Angelica: kích hoạt "Phòng Thủ Tuyệt Đối" (HP <= 25%) + rút vũ khí tự động —
        # xem _apply_angelica_tank_lockdown() ở trên. Đặt SAU combo/phase-transition
        # nhưng TRƯỚC vòng lặp reset action/cooldown để dmg lượt này được tính vào
        # newly_dead_enemies bên dưới như bình thường.
        angelica_weapon_pulls = self._apply_angelica_tank_lockdown(logs)

        # 💥 Check ngưỡng Choáng Toàn Cục (BOSS_GLOBAL_STAGGER_THRESHOLD_PERCENT) — chạy
        # SAU KHI mọi sát thương của lượt này (kể cả Phần Thân) đã áp dụng thật vào HP,
        # TRƯỚC vòng tick fragile/shin/freeze bên dưới. CHỈ xét THÂN CHÍNH thật sự đang
        # sở hữu Phần Thân (is_boss_part False + có ít nhất 1 Phần Thân với parent_id
        # trỏ về nó) — Boss/quái KHÔNG có Phần Thân bỏ qua hoàn toàn, không ảnh hưởng gì.
        # Kích hoạt ĐÚNG 1 LẦN/thân chính (entity["global_stagger_triggered"]).
        from core.boss_parts import is_boss_part as _bp_is_part3, total_hp as _bp_total_hp3, total_max_hp as _bp_total_max_hp3
        for main_id, main_entry in self.enemies.items():
            if _bp_is_part3(main_entry) or main_entry.get("global_stagger_triggered", False):
                continue
            sibling_parts = [
                o for o in self.enemies.values()
                if _bp_is_part3(o) and o.get("parent_id") == main_id
            ]
            if not sibling_parts:
                continue
            max_total = _bp_total_max_hp3(main_id, self.enemies)
            if max_total <= 0:
                continue
            if _bp_total_hp3(main_id, self.enemies) / max_total > BOSS_GLOBAL_STAGGER_THRESHOLD_PERCENT:
                continue
            main_entry["global_stagger_triggered"] = True
            main_entry["global_stagger_stun_turns"] = max(main_entry.get("global_stagger_stun_turns", 0), 1)
            for part in sibling_parts:
                if part.get("hp", 0) > 0:
                    part["global_stagger_stun_turns"] = max(part.get("global_stagger_stun_turns", 0), 1)
            logs.append(
                f"⚠️ **{main_entry['name']}** đã tụt xuống dưới "
                f"{int(BOSS_GLOBAL_STAGGER_THRESHOLD_PERCENT * 100)}% Tổng HP! "
                f"CHOÁNG TOÀN THÂN (cả Lõi lẫn Phần Thân) trong 1 lượt — Block của Lõi từ "
                f"giờ KHÔNG còn chặn được nữa!"
            )

        # 🕸️ RYŌSHŪ — auto-trigger Dihui Star's Blade (Shin) NGAY SAU khi damage thường
        # của lượt đã trừ xong (kể cả Stagger toàn cục Boss ở trên), TRƯỚC khi action bị
        # xoá về None và TRƯỚC khi xét newly_dead/cleared bên dưới — để đòn miễn phí này
        # (nếu đủ điều kiện) cũng được tính vào kết quả thắng/thua của ĐÚNG lượt này,
        # mirror ĐÚNG vị trí gọi ở core/battle.py::resolve_turn(). Xem
        # _maybe_ryoshu_dihui_auto_trigger().
        ryoshu_dihui_events = self._maybe_ryoshu_dihui_auto_trigger(logs)

        # ☯️ RYŌSHŪ — Saikai [再会]: auto-trigger "Slay the Heavens - Tiansha" cho bất kỳ
        # ai vừa dùng `/evade` lượt này (ryoshu_evade_uids chụp ở đầu hàm) — cùng vị trí
        # với Dihui Star's Blade ngay phía trên, TRƯỚC newly_dead_players bên dưới (để 1
        # đồng đội lỡ bị lệch trúng và chết cũng được tính String Severance ĐÚNG lượt này).
        ryoshu_saikai_events = self._maybe_ryoshu_saikai_evade_trigger(ryoshu_evade_uids, logs)

        # 🕊️ Araya (Bù Nhìn) — kiểm tra "vỡ" (máu giấy, xem core/araya.py) cho MỌI
        # player còn đang mang Araya sống — an toàn no-op cho player không có Araya.
        araya_events = []
        for player in self.players.values():
            evt = maybe_shatter_araya(player, key_field="equip_key")
            if evt is not None:
                araya_events.append(evt)

        # 🩸🔥 Mortenax Blade — auto-trigger đòn phụ MIỄN PHÍ "A Rain of Blades Seals
        # Fate" khi Karma đủ tầng (core/mortenax.py::maybe_trigger_karma_free_skill()),
        # KHÔNG đụng skill_cooldown chính của Skill 4. Cùng vị trí với các auto-trigger
        # khác ở trên (sau damage thường, trước newly_dead_players bên dưới).
        mortenax_karma_events = []
        for uid, player in list(self.players.items()):
            if player["hp"] <= 0 or not mortenax.is_mortenax(player, key_field="equip_key"):
                continue
            trigger = mortenax.maybe_trigger_karma_free_skill(player, key_field="equip_key")
            if trigger is None:
                continue
            alive_targets = [(eid, e) for eid, e in self.enemies.items() if e["hp"] > 0]
            if not alive_targets:
                continue  # không có mục tiêu -> bỏ lượt bắn, Karma/Huyết Hỏa đã trừ không hoàn lại.
            target_eid, target_enemy = alive_targets[0]  # mặc định Quái 1.
            raw_dmg = mortenax.roll_skill4_damage()
            dmg = round(raw_dmg * self._resist_mult(
                player, {"type": "skill", "skill_name": "A Rain of Blades Seals Fate"}, target_enemy["identity"]
            ) * mortenax.infinite_fury_squad_multiplier(self.players))  # 🔥 Infinite Fury
            target_enemy["hp"] = max(self._hp_floor(target_enemy), target_enemy["hp"] - dmg)
            # 🎨 BUGFIX — đòn bồi Karma MIỄN PHÍ này TRƯỚC ĐÂY không set `image_url`,
            # nên embed luôn hiển thị nhầm ảnh của hành động CHÍNH đã claim image_url
            # trước đó trong turn (thay vì đúng ảnh Skill "A Rain of Blades Seals
            # Fate"/ảnh Blazing Flames) — tra đúng ảnh Skill giống hệt cách 1 lượt
            # /skill thường làm (self._skill_image()).
            # ⚠️ SỬA LẠI: TRƯỚC ĐÂY ghi đè thẳng (không check `image_url` đang có gì),
            # nên nếu lượt này còn có sự kiện khác quan trọng hơn (VD ảnh Toàn Diệt/
            # Thắng Trận, đã claim image_url TRƯỚC vòng lặp Karma này ở trên) thì ảnh đó
            # bị đè mất bởi đòn bồi Karma — chỉ là 1 dòng log nhỏ giữa hàng chục sự kiện
            # khác của lượt. Giờ dùng ĐÚNG quy ước "if image_url is None" như MỌI action
            # khác trong resolve_turn() — đòn bồi Karma chỉ được claim ảnh embed cuối
            # turn NẾU chưa có gì khác claim trước, không còn ưu tiên đặc biệt nữa.
            skill4_image = self._skill_image(uid, {"skill_name": "A Rain of Blades Seals Fate"})
            if skill4_image and image_url is None:
                image_url = skill4_image
            logs.append(
                f"🩸 **{player['name']}** — Karma đủ {trigger['karma_before']} tầng (Bị Động, MIỄN PHÍ, "
                f"không tốn Huyết Hỏa), tự động bồi thêm 1 phát **A Rain of Blades Seals Fate**, "
                f"gây **{dmg}** sát thương cho **{target_enemy['name']}**! (Karma còn lại: {trigger['karma_after']})"
            )
            if target_enemy["hp"] <= 0:
                logs.append(f"💀 **{target_enemy['name']}** gục ngã vì đòn bồi Karma!")
            mortenax_karma_events.append({
                "uid": uid, "target_id": target_eid, "damage": dmg, "image_url": skill4_image,
                # 🎨 Thêm actor_name/target_name/karma_before/karma_after để event dict TỰ
                # ĐỦ DATA build 1 embed riêng (cogs/combat.py::_build_mortenax_karma_embeds())
                # mà KHÔNG cần tra lại self.players/self.enemies — giữ đúng tinh thần
                # "self-contained event" như araya_events (core/araya.py). Cần embed riêng
                # vì `image_url` chính của outcome theo kiểu "ai claim trước thắng" (xem ghi
                # chú BUGFIX ở trên) — Karma thường KHÔNG claim được ảnh chính do có hành
                # động khác xảy ra trước nó trong CÙNG lượt, nên cần 1 nơi khác để LUÔN hiện
                # đúng ảnh Skill 4 bất kể thứ tự claim ảnh chính.
                "actor_name": player["name"], "target_name": target_enemy["name"],
                "karma_before": trigger["karma_before"], "karma_after": trigger["karma_after"],
            })

        # 🩸👁️ Mortenax Blade — hết lượt thì tắt cờ "FACE ME" (mortenax_face_me_active),
        # KHÔNG được để cờ này sống sang lượt sau (nếu không MỌI đòn bị đánh từ đó về
        # sau sẽ vĩnh viễn cộng thêm +1 Karma/nguồn, xem core/mortenax.py::gain_karma()).
        # An toàn gọi VÔ ĐIỀU KIỆN cho MỌI player, no-op nếu không phải Mortenax Blade.
        for player in self.players.values():
            mortenax.clear_face_me_flag(player)

        # 🎁 E.G.O Gift — đọc player["action"] (Skill vừa dùng, target, damage_type...)
        # NGAY TRƯỚC khi bị xoá về None ở vòng lặp dưới đây (xem docstring
        # core/dungeon_gift_engine.py, hook #3 on_pre_action_reset).
        dungeon_gift_engine.on_pre_action_reset(self, logs)

        # ⚡ CHECKPOINT 3 — Saikai KHÔNG gate theo is_final_slot_round (chạy MỌI slot,
        # xem lý do ở docstring đầu resolve_turn()) — đặt TRƯỚC khối cuối-turn để bắt
        # được ngay ở slot đầu nếu Ryōshū vừa gục ngay slot đó.
        for _p in self.players.values():
            if (_p.get("equip_key") == RYOSHU_BLADE_KEY and _p["hp"] <= 0
                    and not _p.get("ryoshu_death_shield_used")):
                _p["hp"] = 1
                _p["ryoshu_death_shield_used"] = True
                logs.append(
                    f"☯️ **Saikai [再会]** — **{_p['name']}** đáng lẽ đã gục ngã, nhưng "
                    f"sợi chỉ số mệnh còn vương lại — HP giữ nguyên ở **1**! *(Chỉ có tác "
                    f"dụng ĐÚNG 1 lần/Encounter — đã dùng hết cho trận này.)*"
                )

        # 🐛 FIX (BUG THẬT — báo lỗi Ô Hành Động kết thúc "Lượt" sớm): Tầng có thể bị
        # dọn sạch (toàn bộ Quái HP<=0) NGAY TRONG 1 vòng Ô CHƯA PHẢI vòng cuối turn
        # (is_final_slot_round=False, VD 1 Fixer có nhiều Ô hạ nốt Quái cuối trong khi
        # đồng đội khác VẪN CÒN Ô chưa dùng của turn này). Khối "if cleared:" ở CUỐI
        # hàm (self.floor += 1; self.turn = 1; reinit_slots_for_new_floor();
        # _spawn_enemies(); generate_ai_actions()) chạy VÔ ĐIỀU KIỆN, KHÔNG gate theo
        # is_final_slot_round — nếu để nguyên is_final_slot_round=False, khối "CUỐI
        # TURN" ngay bên dưới (reset action, giảm cooldown, self.turn += 1,
        # advance_slots_for_new_turn()...) bị BỎ QUA, nhưng Tầng vẫn bị dọn + Ô vẫn bị
        # reset về 1/người cho Tầng mới NGAY LẬP TỨC -> Ô CHƯA DÙNG của đồng đội (VD
        # vừa /block, được báo "còn 1 Ô, có thể tiếp tục ra lệnh") bị ÂM THẦM MẤT
        # TRẮNG, KHÔNG có cơ hội dùng nốt, và tiêu đề "Kết Quả Lượt N" hiển thị SAI số
        # (cogs/combat.py tính label DỰA theo is_final_round đã chốt TỪ TRƯỚC — vẫn
        # False — nên KHÔNG trừ 1, trong khi game.turn thật đã bị nhánh "cleared" ép
        # thẳng về 1 rồi).
        #
        # FIX: tính SỚM ở đây xem vòng Ô SẮP resolve này có dọn sạch Tầng hay không
        # (dùng ĐÚNG cùng logic boss-part-aware sẽ dùng lại ở khối "cleared" phía
        # dưới — enemies đã nhận đủ sát thương của vòng này từ trước, không còn thay
        # đổi HP nữa tính tới đây) — nếu có, ép is_final_slot_round=True cho phần còn
        # lại của hàm: khối "CUỐI TURN" chạy đủ (reset action/cooldown MỌI người, tăng
        # self.turn/advance_slots_for_new_turn() cho ĐÚNG rồi mới bị nhánh "cleared"
        # ghi đè về Tầng mới ngay sau đó — vô hại, chỉ dư 1 bước tính toán bỏ đi ngay),
        # và outcome["is_final_slot_round"] trả về ĐÚNG cho cogs/combat.py dùng để lên
        # nhãn "Kết Quả Lượt" và quyết định có clear_slot_round_action() hay không.
        if any(e.get("is_boss_part") for e in self.enemies.values()):
            from core.boss_parts import all_cleared as _early_boss_parts_all_cleared
            _floor_about_to_clear = _early_boss_parts_all_cleared(self.enemies)
        else:
            _floor_about_to_clear = bool(self.enemies) and all(
                e["hp"] <= 0 for e in self.enemies.values()
            )
        if _floor_about_to_clear and not is_final_slot_round:
            logs.append(
                "🚩 Toàn bộ Quái đã gục trước khi mọi người dùng hết Ô Hành Động — "
                "turn kết thúc SỚM ngay tại đây, Ô chưa dùng của turn này (nếu có) sẽ "
                "không mang sang được Tầng mới."
            )
            is_final_slot_round = True

        # ⚡ CHECKPOINT 3 — TOÀN BỘ khối "CUỐI TURN" bên dưới chỉ chạy khi
        # is_final_slot_round (mặc định True -> hành vi y hệt trước Checkpoint 3).
        if is_final_slot_round:
            for p in self.players.values():
                p["action"] = None
                if p.get("clash_cooldown", 0) > 0: p["clash_cooldown"] -= 1
                if p.get("focus_cooldown", 0) > 0: p["focus_cooldown"] -= 1
                if p.get("ego_cooldown", 0) > 0: p["ego_cooldown"] -= 1
                if p.get("mortenax_ego2_cooldown", 0) > 0: p["mortenax_ego2_cooldown"] -= 1
                for sk in list(p["skill_cooldowns"].keys()):
                    if p["skill_cooldowns"][sk] > 0: p["skill_cooldowns"][sk] -= 1
                if p.get("ego_turns_remaining", 0) > 0:
                    p["ego_turns_remaining"] -= 1
                    if p["ego_turns_remaining"] == 0: p["ego_awakened"] = False
                decay_hardblood(p, p["equip_key"])
                decay_poise_turn_end(p, p["equip_key"])
                if p.get("equip_key") == rodion.RODION_KEY:
                    logs.extend(rodion.turn_end(p))  # 🕷️ Rodion — Reload / Disposal lên Dashboard sau Overheat.
                reset_dsb_turn_gain(p)  # 🗡️ DSB — reset bộ đếm "trong lượt", KHÔNG đụng tổng Stack.
                # ⏳ Fragile/Shin/Freeze giảm dần theo LƯỢT (không phải DoT nên không nằm
                # trong tick_all_dots()/_process_dot() ở đầu lượt) — tick ở đây, cùng chỗ
                # với các cooldown khác của player.
                p_status = ensure_status(p)
                tick_fragile(p_status)
                tick_shin(p_status)
                tick_freeze(p_status)

            for e in self.enemies.values():
                # ⚠️ KHÔNG reset e["action"]/clash_cooldown ở đây — generate_ai_actions() đã tự
                # lo phần đó ở đầu chu kỳ AI kế tiếp (xem dòng ~1479-1485); làm lại ở đây sẽ
                # trừ clash_cooldown quái 2 LẦN/lượt, phá cân bằng hồi chiêu Clash của quái.
                # Module này CHỈ thêm việc tick 3 hiệu ứng buff/debuff theo lượt mới.
                e_status = ensure_status(e)
                tick_fragile(e_status)
                tick_shin(e_status)
                tick_freeze(e_status)

            # 🎁 Gift Engine — Turn End (VD Mặt Nạ Bất Tử đỡ mạng, hạ Quái xong +Power, Chìa
            # Khoá Bạc hồi Full HP khi hạ Boss...) — chạy SAU khi mọi sát thương/tick buff của
            # lượt đã áp dụng xong, TRƯỚC self.turn += 1 (đúng thứ tự docstring dungeon_gift_engine.py).
            self._rien_turn_end(logs)
            self._rien_turn_end_don(logs)
            self._qoh_turn_end(logs)
            self._sword_turn_end(logs)
            self._mao_turn_end(logs)
            logs.extend(vergilius_state.turn_end(self.players, self.enemies))
            logs.extend(garion_state.status_lines(self.enemies, self.players))
            logs.extend(kali_state.end_turn(self.players, self.enemies))
            if getattr(self, "event_tag", None) == "day_gieng":
                from core import day_gieng_garion
                logs.extend(day_gieng_garion.check_battle_phase2_trigger(self))
            dungeon_gift_engine.on_turn_end(self, logs)

            self.turn += 1
            self.advance_slots_for_new_turn()  # 🎰 CHECKPOINT 8 — tính Ô mới cho turn kế tiếp.
            self.apply_story_ally_ai()  # 🤝 Đồng minh cốt truyện (Canto 9) tự nối dây & chọn chiêu
        defeat_reason = self.story_ally_defeat_state()
        if defeat_reason == "allies_fallen":
            logs.append("💔 **Toàn bộ đồng minh cốt truyện đã ngã xuống! Trận đấu thất bại.**")
            wiped = True
        elif defeat_reason == "players_fallen":
            logs.append("💀 **Toàn bộ thành viên đội đã gục ngã! Trận đấu thất bại.**")
            wiped = True
        else:
            wiped = all(p["hp"] <= 0 for p in self.players.values())
        # 🦾 Có Phần Thân (Boss body parts, xem core/boss_parts.py) trộn lẫn trong
        # self.enemies -> hạ hết Phần Thân KHÔNG được tính là "dọn sạch", CHỈ thân
        # chính chết mới tính -> dùng all_cleared() thay vì all(hp<=0) cũ. Không có
        # Phần Thân nào (Tầng thường/Boss không khai báo Body Parts) -> giữ nguyên hành
        # vi cũ hệt trước đây.
        self._mark_damage(None)   # chốt HP quái TRƯỚC khi có thể sang Tầng mới
        if any(e.get("is_boss_part") for e in self.enemies.values()):
            from core.boss_parts import all_cleared as _boss_parts_all_cleared
            cleared = _boss_parts_all_cleared(self.enemies)
        else:
            cleared = all(e["hp"] <= 0 for e in self.enemies.values())

        # Entity nào TRƯỚC lượt này còn > 0 HP, mà giờ đã <= 0 -> vừa chết ĐÚNG lượt
        # này. Dùng để Cog chỉ cho phép dòng tường thuật "chết" (narrate_hp_state) hiện
        # ra ĐÚNG 1 LẦN tại thời điểm chết, không lặp lại ở các lượt sau đó.
        newly_dead_players = {
            pid for pid, p in self.players.items()
            if p["hp"] <= 0 and hp_before.get(("player", pid), 0) > 0
        }
        # 🦾 Cùng lý do ở hp_before phía trên: thân chính sở hữu Phần Thân phải xét chết
        # theo total_hp() (lõi + Phần Thân còn sống), KHÔNG PHẢI raw e["hp"] thuần —
        # nếu không, chỉ cần dồn sát thương thẳng vào lõi là bot sẽ báo "chết" sớm dù
        # Phần Thân vẫn đang sống nguyên, sai với quy tắc "1 pool chung".
        newly_dead_enemies = {
            eid for eid, e in self.enemies.items()
            if (e["hp"] if _bp_is_part(e) else _bp_total_hp(eid, self.enemies)) <= 0 and (
                hp_before.get(("enemy", eid), 0) > 0
                # Quái bị Admin `/kill` ép hạ TRƯỚC lúc resolve_turn() này chạy — hp_before
                # ở trên đã bị "đi trước" nên không tự phát hiện được, phải bù bằng
                # admin_forced_kills (xem __init__ + cogs/combat.py::kill()) để Fixer
                # Selection/Fixer Office Quest vẫn được cộng tiến độ đúng như quái chết
                # bình thường.
                or eid in self.admin_forced_kills
            )
        }
        # Đã tiêu thụ xong lượt này -> xoá để không tính lặp lại ở các lượt SAU đó (VD
        # quái vẫn nằm ở 0 HP chờ dọn tầng, resolve_turn() có thể được gọi thêm nhiều lần).
        self.admin_forced_kills = set()
        # 🦾 Phần Thân (Cánh Tay Trái/Phải...) chết KHÔNG tính là "1 quái đã hạ" — chỉ
        # là 1 vùng thân của CÙNG 1 Boss, không phải quái độc lập -> KHÔNG cộng tiến độ
        # Fixer Trial/Quest Office, KHÔNG trừ escaped_count (xem core/boss_parts.py).
        from core.boss_parts import filter_out_parts
        newly_dead_enemies = filter_out_parts(newly_dead_enemies, self.enemies)
        # 🕷️ RODION — [On Kill] Disposal: Rodion hạ Game Target -> Reload + thêm Disposal lên Dashboard lượt sau.
        for _kid in newly_dead_enemies:
            for _kp in self.players.values():
                if (_kp.get("equip_key") == rodion.RODION_KEY and _kp["hp"] > 0
                        and _kp.get("rodion_last_target") == _kid
                        and rodion.on_kill(_kp, self.enemies[_kid], False)):
                    logs.append(f"🎯 **{_kp['name']}** hạ **Game Target** — Reload, **Disposal** lên Dashboard lượt sau!")
        # Tầng chia hết 5 -> Boss (LUÔN LÀ eid=1, xem _spawn_enemies()) -> bất kỳ ai trong
        # newly_dead_enemies ở lượt này đều là Boss vừa hạ, KHÔNG phải quái thường. Tính
        # NGAY TẠI ĐÂY (self.floor CHƯA bị tăng — việc đó chỉ xảy ra ở khối "cleared" bên
        # dưới) để core/fixer.py (qua cogs/combat.py) biết chính xác hạ được Boss hay quái
        # thường mà KHÔNG cần người chơi tự báo cáo (`/fixer_trial_report` cũ).
        # ☣️ Đợt Tràn Ô Nhiễm (is_apoc_encounter=True) KHÔNG có khái niệm Tầng -> floor
        # LUÔN giữ nguyên 1 suốt trận, công thức "floor % 5 == 0" ở trên sẽ SAI hoàn
        # toàn (luôn False dù đang đánh 1 đợt Boss thoát ra) -> dùng apoc_is_boss_wave
        # (gán 1 lần lúc apoc_engage(), cả bể chờ 1 kênh LUÔN cùng loại quái/Boss, xem
        # cogs/apocalypse.py::_spread_spawn_to_channels()) làm nguồn sự thật thay thế.
        if self.is_apoc_encounter:
            newly_dead_enemies_is_boss = getattr(self, "apoc_is_boss_wave", False)
        else:
            newly_dead_enemies_is_boss = (self.floor % 5 == 0)

        # --- ANGELICA: HỒI ỨC THE BLACK SILENCE KHI TỬ VONG (HP <= 0) ---
        # Tận dụng luôn "newly_dead_players" vừa tính ở trên (pid nào VỪA chết
        # ĐÚNG lượt này) — chỉ cần lọc đúng Angelica trong đó. Cờ
        # "angelica_death_flashback_played" đảm bảo KHÔNG lặp lại nếu (hiếm khi)
        # có cơ chế hồi sinh nào đó khiến Angelica chết lại lần 2 trong cùng 1
        # trận. Cog đọc outcome["angelica_death_flashback"] để phát chuỗi embed
        # "Hồi Ức" (xem data/black_silence_flashback.py), hoàn toàn KHÔNG liên
        # quan tới Tank Lockdown (ngưỡng 25%) hay Grief-Stricken (khi Black
        # Silence chết) ở trên.
        #
        # ⚠️ FIX: TRƯỚC ĐÂY cờ này bật ngay khi Angelica chết, BẤT KỂ team có
        # Roland (equip "the black silence") hay không -> cutscene phát cả khi
        # đi chung team với người khác không liên quan. Đây là ký ức RIÊNG của
        # Roland, nên CHỈ kích hoạt khi CÓ đồng đội equip "the black silence"
        # CÒN SỐNG trong CÙNG team lúc Angelica tử vong — dùng lại
        # _find_alive_black_silence_ally() (đã có sẵn, dùng chung cho Tank
        # Lockdown/rút vũ khí) để không lặp code kiểm tra 2 lần. Cờ
        # "angelica_death_flashback_played" VẪN được set True dù có Roland hay
        # không, để tránh dò lại nhiều lần nếu Angelica "chết lại" lần 2 trong
        # cùng 1 trận (hiếm, nhưng giữ đúng ý nghĩa gốc "chỉ tính 1 lần chết").
        angelica_death_flashback = False
        for pid in newly_dead_players:
            p = self.players[pid]
            if p["equip_key"] == ANGELICA_KEY and not p.get("angelica_death_flashback_played"):
                p["angelica_death_flashback_played"] = True
                black_silence_ally, _ = self._find_alive_black_silence_ally(pid)
                if black_silence_ally is not None:
                    angelica_death_flashback = True

        # Ngay sau Hồi Ức: đồng đội đang equip "the black silence" (nếu còn sống, và
        # CHƯA từng ở bygone_phase nào — chỉ kích hoạt ĐÚNG 1 LẦN/trận, y hệt cờ
        # angelica_death_flashback_played ở trên) bị ép tái Ăn Mòn thành
        # FLASHBACK_DISTORTED_EGO (399 HP, 6 skill, đánh loạn xạ) — xem
        # data/black_silence_bygone_phases.py. Nếu CÓ nhiều đồng đội cùng equip
        # "the black silence" trong 1 team (hiếm, nhưng lý thuyết có thể), CẢ HAI đều bị
        # ép — không giới hạn chỉ 1 người, vì mỗi Identity là 1 thực thể riêng biệt.
        if angelica_death_flashback:
            for p in self.players.values():
                if p["equip_key"] == BLACK_SILENCE_KEY and p["hp"] > 0 and p.get("bygone_phase") is None:
                    p["bygone_phase"] = "flashback_distorted"
                    p["hp"] = FLASHBACK_DISTORTED_EGO["max_hp"]
                    p["max_hp"] = FLASHBACK_DISTORTED_EGO["max_hp"]
                    # Đè "corroded" thường (nếu đang có) — trạng thái này KHÔNG phải Ăn
                    # Mòn thật (is_true_corrosion=False trong data), không khoá /ego vĩnh
                    # viễn theo nghĩa thông thường, nên tắt cờ corroded cũ để tránh xung
                    # đột với _find_skill()/_roll_corrosion_skill_outcome() ở nhánh corroded.
                    p["corroded"] = False
                    logs.append(
                        f"☠️ **{p['name']}** ({FLASHBACK_DISTORTED_EGO['name']}) lập tức tái "
                        f"Ăn Mòn ngay sau Hồi Ức — {p['max_hp']} HP, đánh ngẫu nhiên bất kỳ ai "
                        f"trên sân, kể cả đồng đội!\n{FLASHBACK_DISTORTED_EGO['note']}"
                    )

        # --- RYŌSHŪ (Blade of the House of Spiders): buff GIẢN LƯỢC khi CÓ đồng đội
        # chết cùng DungeonRun này ("String Severance" + tăng "Entanglement"). Tận
        # dụng lại "newly_dead_players" đã tính ở trên (KHÔNG tạo biến trung gian
        # mới) — đặt NGAY CẠNH khối "ANGELICA: HỒI ỨC..." theo đúng pattern đã có sẵn
        # trong file, TRƯỚC "cleared_floor = None".
        #
        # ⚠️ GIẢN LƯỢC: game gốc chỉ tính đồng đội thuộc Trait "The House of Spiders"
        # — bot KHÔNG có hệ Trait/multi-Identity-per-user nên áp dụng cho BẤT KỲ đồng
        # đội nào (kể cả quái/Boss KHÔNG tính, chỉ tính self.players) chết cùng lượt
        # trong CÙNG DungeonRun. Buff DUY NHẤT (không có bảng buff khác nhau theo
        # từng id chết như bản gốc):
        #     +1 Entanglement/người chết (trần theo entanglement_cap hiện tại)
        #     +1 "string_severance" stack/người chết (giảm dmg NHẬN VÀO -7.5%/stack,
        #        trần severance_cap, mặc định 4 stack = -30%, khớp số thật "giảm 30%
        #        nếu hạ hết Nursefather").
        # Chưa tự chết (p["hp"] <= 0) hoặc không sở hữu Entanglement (id khác) -> bỏ qua.
        if newly_dead_players:
            from core.models import (
                has_entanglement, gain_entanglement, get_entanglement_config,
            )
            num_deaths_this_turn = len(newly_dead_players)
            for p in self.players.values():
                if p["hp"] <= 0 or not has_entanglement(p["equip_key"]):
                    continue
                gain_entanglement(p, p["equip_key"], amount=num_deaths_this_turn)
                cap = get_entanglement_config(p["equip_key"]).get("severance_cap", 4)
                p["string_severance"] = min(
                    cap, p.get("string_severance", 0) + num_deaths_this_turn
                )
                logs.append(
                    f"🕸️ **{p['name']}** cảm nhận sợi tơ vừa đứt — "
                    f"Entanglement {p['entanglement']}/{p.get('entanglement_cap', 4)}, "
                    f"String Severance {p['string_severance']}/{cap} "
                    f"(-{p['string_severance'] * 7.5:.1f}% sát thương nhận vào)."
                )
            # ✅ ĐÃ WIRE: p["string_severance"] (0-4 stack) giờ TRỪ THẲNG vào sát thương
            # THẬT player nhận — xem khối "player_frag" ở phần trên của resolve_turn()
            # (nhân thêm hệ số `1 - string_severance * 0.075` ngay tại điểm chèn DUY
            # NHẤT, KHÔNG đổi signature `_resist_mult()` để tránh rủi ro rà lại mọi nơi
            # gọi hàm đó).

            # 🕸️🕷️ HOUSE OF SPIDERS (riêng, KHÁC khối "giản lược áp dụng mọi đồng đội"
            # ở trên) — CHỈ khi ĐÚNG Rien (RIEN_KEY) vừa chết, cấp buff +10% dmg vĩnh
            # viễn cho Ryōshū CÒN SỐNG trong cùng đội hình (xem core/house_of_spiders.py
            # ::apply_hos_ally_death() — 1.10 áp vào roll_attack()/roll_skill() ở trên).
            for _dead_pid in newly_dead_players:
                if self.players[_dead_pid]["equip_key"] == rodion.RODION_KEY:
                    for _p in self.players.values():
                        if _p["hp"] <= 0:
                            continue
                        if hos_apply_ally_death(_p, rodion.RODION_KEY):
                            # +1 Entanglement đã được khối "Entanglement/người chết" phía trên cộng rồi
                            # (mọi đồng đội tử trận) -> chỉ xoá cờ chờ, KHÔNG cộng lần 2.
                            _ent = pop_hos_entanglement_pending(_p)
                            logs.append(
                                f"🕸️🕷️ **{_p['name']}** — Saikai [再会] - The Thumb: Rodion đã gục ngã. "
                                f"+{_ent} Entanglement, Defense Coin Power +1, +10% sát thương Base Skill lên mục tiêu có Shield."
                            )
                    continue
                if self.players[_dead_pid]["equip_key"] != HOS_RIEN_KEY:
                    continue
                for _p in self.players.values():
                    if _p["hp"] <= 0:
                        continue
                    if hos_apply_ally_death(_p, HOS_RIEN_KEY):
                        logs.append(
                            f"🕸️🕷️ **{_p['name']}** cảm nhận Rien vừa gục ngã — Coin cuối "
                            f"Đánh Thường/Skill hoá Unbreakable, **+10% sát thương** vĩnh viễn "
                            f"cho cả 2 loại đòn từ giờ trở đi."
                        )

        cleared_floor = None
        boss_floor_cleared = False
        apoc_cleared = False
        if cleared:
            cleared_floor = self.floor
            boss_floor_cleared = (self.floor % 5 == 0) and not self.is_apoc_encounter
            if self.is_apoc_encounter:
                # Dọn sạch quái/Boss thoát ra là XONG trận — KHÔNG sinh "Tầng kế tiếp"
                # như Dungeon thật (Đợt Tràn không có Tầng vô tận). cogs/combat.py tự
                # kết thúc trận (xoá khỏi bot.active_dungeons) khi thấy apoc_cleared=True.
                apoc_cleared = True
            else:
                dungeon_shop.award_floor(self, logs)
                self.floor += 1
                self.exit_votes.clear()
                self._spawn_enemies()
                self.turn = 1
                self.reinit_slots_for_new_floor()  # 🎰 CHECKPOINT 8 — Ô về lại Turn 1 cho Tầng mới.
                # 🎁 Gift Engine — Combat Start cho Tầng MỚI (VD Bình Máu Cổ hồi 15% HP,
                # Cối Xay Gió Cũ +3 Power, Golden Bough bật lại 2 lượt miễn DOT). Ghi log
                # vào đúng `logs` của lượt vừa dọn sạch, để hiệu ứng đầu Tầng hiện luôn
                # trong outcome["logs"] của lượt chuyển Tầng thay vì bị mất tăm.
                dungeon_gift_engine.on_combat_start(self, logs)
                self.generate_ai_actions()
        elif not wiped and is_final_slot_round:
            # ⚠️ FIX — TRƯỚC ĐÂY nhánh này chạy VÔ ĐIỀU KIỆN mỗi lần resolve_turn(), kể
            # cả ở 1 vòng Ô CHƯA phải cuối turn (is_final_slot_round=False) — nghĩa là
            # Quái bị roll lại action MỚI ngay sau MỖI hành động lẻ của người chơi trong
            # cùng 1 turn thật, trái với đúng thiết kế đã ghi ở __init__ ("generate_ai_
            # actions(), roll lại mỗi khi turn tăng, KHÔNG scale theo số Ô"). Hệ quả:
            # (1) action Quái/AI đổi liên tục dù turn thật CHƯA kết thúc, phá vỡ quy tắc
            # "Quái luôn đánh đúng 1 lần/turn" (nay Quái có thể vô tình "đánh" thêm nếu
            # roll lại action mới coi như đòn chưa dùng); (2) kết hợp với dòng title
            # "Kết Quả Lượt {game.turn - 1}" ở cogs/combat.py (sai turn khi chưa phải
            # vòng cuối), gây cảm giác turn đã "kết thúc ngay" dù người chơi vẫn còn Ô.
            # Giờ CHỈ roll lại khi is_final_slot_round=True, y hệt điều kiện đang gate
            # toàn bộ khối "CUỐI TURN" (cooldown/DoT/turn += 1) phía trên.
            self.generate_ai_actions()

        # 👁️👹 Đọc hết bể chờ Coin Trigger (Shin/Mang) đã gom được từ roll_attack()/
        # roll_skill()/generate_ai_actions() ở lượt này (xem _record_coin_trigger()),
        # tách riêng theo "kind" cho cogs/combat.py build 2 loại embed khác nhau — rồi
        # DỌN SẠCH ngay, không để lọt sang lượt kế tiếp.
        shin_triggers = [e for e in self.coin_trigger_events if e["kind"] == "shin"]
        mang_triggers = [e for e in self.coin_trigger_events if e["kind"] == "mang"]
        # 🏹 Poise "Nổ" (crit-stack, xem core/models.py::roll_poise_crit()) — cùng bể
        # coin_trigger_events, tách riêng "kind" y hệt Shin/Mang phía trên.
        poise_triggers = [e for e in self.coin_trigger_events if e["kind"] == "poise"]
        self.coin_trigger_events = []

        # 📋 TÁCH EMBED 1v1 — cắt `logs` theo action_boundaries đã ghi ở trên. Nhóm nào
        # rỗng (actor có action nhưng không sinh log gì, VD admin_skip) bị bỏ qua, không
        # tạo embed trống. Phần log TRƯỚC marker đầu tiên (DOT/Freeze/AOE splash/Gift
        # Turn Start — không thuộc actor cụ thể nào) rơi vào "preamble_logs".
        #
        # 🎲 BƯỚC 5 — việc TÁCH này giờ đi qua roll_team_split_scene() (core/coinflip.py)
        # thay vì LUÔN tách bất kể Solo/Team như trước (đây CHÍNH là "cảnh 1v1" mà Abram
        # mô tả — 1 embed riêng / actor, đủ round-by-round, thay vì gộp chung 1 turn):
        #   - Solo (đúng 1 player trong self.players — "đủ 12 ô mở khoá") -> LUÔN tách
        #     (100%, roll_team_split_scene() tự trả True không roll gì).
        #   - Team (2+ player) -> chỉ tách 25% (TEAM_CLASH_SPLIT_SCENE_CHANCE), 75% còn
        #     lại GỘP CHUNG mọi actor vào đúng 1 "preamble_logs" duy nhất (đi thẳng vào
        #     embed "Kết Quả Lượt" chung, giống hệt hành vi TRƯỚC KHI có tính năng tách
        #     embed 1v1 — action_log_groups rỗng, cogs/combat.py tự fallback đúng, xem
        #     docstring _build_action_log_embeds()).
        is_solo_run = len(self.players) == 1 or multi_id.is_multi(self)
        should_split_scene = roll_team_split_scene(is_solo_run)

        # 🎨 BƯỚC 6 — ảnh/màu/thumbnail/footer cho TỪNG embed action_log_groups (trước đây
        # chỉ có title+description trơn, xem docstring _build_action_log_embeds() ở
        # cogs/combat.py). Tra THEO TÊN entity (self.players/self.enemies CÒN NGUYÊN ở
        # đây, chưa bị dọn) thay vì luồn thêm state mới xuyên suốt toàn bộ vòng lặp
        # resolve chính (hàm resolve_turn() vốn đã rất dài/nhiều nhánh — tra lại 1 lần ở
        # ĐÂY an toàn hơn nhiều so với sửa hàng chục điểm append log rải rác phía trên).
        # Trùng tên (hiếm, VD 2 Quái cùng loại) -> lấy identity của entity CÒN SỐNG đầu
        # tiên khớp tên, đủ dùng cho mục đích hiển thị (không ảnh hưởng số liệu thật).
        _name_to_identity: dict = {}  # tên entity -> Identity object (không import type
                                       # Identity riêng chỉ để annotate, tránh Pylance
                                       # báo "not defined" vì core/models.py chưa export
                                       # thẳng class này trong khối import ở đầu file).
        for _p in self.players.values():
            _name_to_identity.setdefault(_p["name"], _p["identity"])
        for _e in self.enemies.values():
            _name_to_identity.setdefault(_e["name"], _e["identity"])

        # Màu riêng theo kết quả Clash — đọc thẳng text log (marker cố định, xem các
        # dòng logs.append() ở khối `is_clashing` phía trên: "🏆 ... THẮNG CLASH",
        # "💀 ... THUA CLASH", "⚖️ HÒA CLASH!") thay vì phải thêm field mới đi kèm mỗi
        # dict action — cách này KHÔNG rủi ro lệch state, chỉ đọc lại đúng những gì đã
        # hiện cho người chơi thấy.
        DEFAULT_ACTION_LOG_COLOR = 0x2C2F33  # xám trung tính — khớp ACTION_LOG_COLOR (cogs/combat.py)
        CLASH_WIN_COLOR = 0xF1C40F     # 🏆 vàng — thắng Clash
        CLASH_LOSE_COLOR = 0x992D22    # 💀 đỏ sẫm — thua Clash
        CLASH_DRAW_COLOR = 0x5DADE2    # ⚖️ xanh dương lạnh — hoà Clash
        STAGGER_COLOR = 0xE67E22       # 💫 cam — có Stagger nhưng nhánh trên không khớp thắng/thua rõ

        def _group_visuals(actor_name: str, group_lines: list[str]) -> dict:
            identity = _name_to_identity.get(actor_name)
            text = "\n".join(group_lines)
            is_clash = "CLASH" in text
            color = DEFAULT_ACTION_LOG_COLOR
            if "THẮNG CLASH" in text:
                color = CLASH_WIN_COLOR
            elif "THUA CLASH" in text:
                color = CLASH_LOSE_COLOR
            elif "HÒA CLASH" in text:
                color = CLASH_DRAW_COLOR
            elif "STAGGER" in text:
                color = STAGGER_COLOR

            thumbnail_url = identity.image_url if identity is not None else None
            for _dp in self.players.values():   # 🌸 Don: ảnh idle theo form/Shin
                if _dp.get("name") == actor_name and self._is_player_don(_dp):
                    thumbnail_url = don_state.image_for(_dp, "idle") or thumbnail_url
                if _dp.get("name") == actor_name and self._is_player_qoh(_dp):   # 💗 QoH
                    thumbnail_url = qoh_state.image_for(_dp, "idle") or thumbnail_url
            # 🎨 BƯỚC 6 (FIX) — ƯU TIÊN ảnh THẬT đã chụp đúng lúc actor xác định loại
            # hành động (actor_group_images: attack_image/skill_image/ego_image/
            # block_image, xem 3 điểm gán ở trên) THAY VÌ đoán nhị phân Clash/Attack
            # như bản trước (khiến Skill/Block bị hiện nhầm ảnh Attack/Clash chung
            # chung). Chỉ rơi về identity.clash_image_url/attack_image_url (hành vi
            # CŨ) khi actor này KHÔNG có trong actor_group_images (VD dữ liệu cũ/
            # nhánh hiếm chưa kịp chụp — an toàn dự phòng, không crash).
            main_image = actor_group_images.get(actor_name)
            if main_image is None and identity is not None:
                main_image = identity.clash_image_url if is_clash else identity.attack_image_url

            footer_text = f"Lượt {resolved_turn_number} · {actor_name}"
            if is_clash:
                footer_text = f"⚔️ Clash · Lượt {resolved_turn_number} · {actor_name}"

            return {
                "color": color,
                "thumbnail_url": thumbnail_url,
                "image_url": main_image,
                "footer_text": footer_text,
            }

        action_log_groups: list[dict] = []
        if should_split_scene:
            _slices = []
            for i, (actor_name, start) in enumerate(action_boundaries):
                end = action_boundaries[i + 1][1] if i + 1 < len(action_boundaries) else len(logs)
                _slices.append([actor_name, list(logs[start:end])])
            # 🕷️ Rodion — dòng phản đòn của Fuck Off!/Precognition (sát thương, Poise/SP, Burn/Tremor)
            # do engine ghi vào nhóm của quái đang đánh -> chuyển sang embed của CHÍNH Rodion.
            _rod_names = {p["name"] for p in self.players.values() if p.get("equip_key") == rodion.RODION_KEY}
            _rod_markers = ("Fuck Off!** phản đòn", "Fuck Off!** — ", "Precognition phản đòn", "Precognition: +")
            for _rn in _rod_names:
                _dest = next((sl for sl in _slices if sl[0] == _rn), None)
                if _dest is None:
                    continue
                for _sl in _slices:
                    if _sl is _dest or _sl[0] in _rod_names:
                        continue
                    _keep, _moved = [], []
                    for _ln in _sl[1]:
                        if any(m in _ln for m in _rod_markers) and (_rn in _ln or "Fuck Off!" in _ln):
                            _moved.append(_ln)
                        else:
                            _keep.append(_ln)
                    if _moved:
                        _sl[1] = _keep
                        _dest[1].extend(_moved)
            for actor_name, group_lines in _slices:
                if group_lines:
                    action_log_groups.append({
                        "actor_name": actor_name,
                        "lines": group_lines,
                        **_group_visuals(actor_name, group_lines),
                    })
            preamble_logs = logs[:action_boundaries[0][1]] if action_boundaries else list(logs)
        else:
            preamble_logs = list(logs)

        return {
            "segment_damage": self._segment_damage(),
            "logs": logs, "cleared": cleared, "wiped": wiped, "image_url": image_url,
            # 🐛 FIX — giá trị is_final_slot_round THẬT SỰ đã dùng để resolve vòng này,
            # CÓ THỂ khác tham số nơi gọi truyền vào (bị ép True sớm ở trên nếu Tầng bị
            # dọn sạch giữa 1 vòng Ô chưa phải vòng cuối turn) — cogs/combat.py PHẢI
            # đọc field này thay vì tiếp tục dùng biến `is_final_round` đã tính TỪ
            # TRƯỚC (is_final_slot_round_pending(), tính trước khi biết Tầng có bị dọn
            # sạch hay không) để lên đúng nhãn "Kết Quả Lượt" và quyết định có
            # clear_slot_round_action() cho vòng kế tiếp hay không.
            "is_final_slot_round": is_final_slot_round,
            # 📋 Xem ghi chú action_boundaries ở đầu resolve_turn() — dùng để
            # cogs/combat.py build "1 embed riêng / actor" thay vì gộp hết vào 1 embed
            # to (đề xuất tách embed 1v1, KHÔNG thay thế "logs" ở trên — logs vẫn giữ
            # nguyên đầy đủ, phòng khi nơi khác còn đọc trực tiếp).
            "action_log_groups": action_log_groups,
            "preamble_logs": preamble_logs,
            # ⚔️🎲 Round-by-round Clash THẬT (mỗi lần lật Coin, ai ăn ai) — xem khối
            # comment ở đầu resolve_turn() + nơi append (khối `is_clashing`).
            "clash_scenes": clash_scenes + self._drain_hit_scenes(),
            "ryoshu_dihui_events": ryoshu_dihui_events,
            "ryoshu_saikai_events": ryoshu_saikai_events,
            "araya_events": araya_events,
            "mortenax_karma_events": mortenax_karma_events,
            "shin_triggers": shin_triggers, "mang_triggers": mang_triggers,
            "poise_triggers": poise_triggers,
            "cleared_floor": cleared_floor, "boss_floor_cleared": boss_floor_cleared, "boss_key": getattr(self, "last_boss_key", None),
            # ☣️ True nếu đây là 1 phiên `/apoc_engage` (is_apoc_encounter) VÀ vừa dọn
            # sạch xong toàn bộ quái/Boss thoát ra — cogs/combat.py dùng cờ này để tách
            # nhánh xử lý (kết thúc trận thay vì "tiến vào Tầng kế tiếp", bỏ qua thưởng
            # Vượt Tầng/Vé Boss vốn chỉ dành cho Dungeon thật).
            "apoc_cleared": apoc_cleared,
            "phase_transitions": phase_transitions,
            "newly_dead_players": newly_dead_players,
            "newly_dead_enemies": newly_dead_enemies,
            # True nếu quái/Boss vừa chết trong "newly_dead_enemies" ở TRÊN là Boss (Tầng
            # chia hết 5, chỉ có eid=1) — dùng để tự động ghi nhận Chứng Chỉ Fixer
            # (core/fixer.py::record_kill(is_boss=...)) và Quest Office (core/world_event.py)
            # NGAY khi quái chết thật trong Dungeon, không cần `/fixer_trial_report` /
            # `/fixer_quest_report` tự khai nữa (2 lệnh đó đã bị xoá — xem cogs/apocalypse.py).
            "newly_dead_enemies_is_boss": newly_dead_enemies_is_boss,
            "angelica_kill_pull_events": angelica_kill_pull_events,
            # ⚠️ SỬA BUG: "angelica_weapon_pulls" đã được tính ở trên
            # (_apply_angelica_tank_lockdown()) nhưng TRƯỚC ĐÂY chưa từng được
            # đưa vào dict trả về -> cogs/combat.py::outcome.get("angelica_weapon_pulls", [])
            # luôn nhận về [] mặc định, khiến embed "Trao Vũ Khí!" KHÔNG BAO GIỜ
            # hiện ra trong Dungeon dù cơ chế rút vũ khí đã chạy đúng phía dưới.
            "angelica_weapon_pulls": angelica_weapon_pulls,
            "angelica_death_flashback": angelica_death_flashback,
            # Chí Tử/Chuỗi Đột Tử (The Black Silence, "Image of the Bygone(s)") — 1 event
            # / Skill đã thi triển (đòn gốc + từng đòn kéo theo chuỗi), dùng để
            # cogs/combat.py build embed "Dùng Skill" riêng kèm ảnh thẻ bài cho từng đòn.
            "execute_chain_events": execute_chain_events,
            # 🍗💧 Đói/Khát — xem chú thích ở đầu resolve_turn(). cogs/combat.py đọc key
            # này để cộng hao mòn cho ĐÚNG những pid vừa thực sự ra đòn lượt này.
            "acted_player_ids": acted_player_ids,
        }