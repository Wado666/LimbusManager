"""core/babel_tower.py

Engine PvE "Đại Mê Cung Babel — Tháp Thiên Đường Zenith" — 1000 tầng, dùng LẠI:
    - core/field_position.py  (toạ độ x/y/z thật, tốc độ di chuyển, khoảng cách 3D)
    - core/personal_skill_duel.py (đánh trực tiếp vào % trần Sinh Mệnh Tuần, Block/
      Evade/Focus/Khiên/Golem/Ướt Sũng/Đóng Băng — KHÔNG Clash)
    - data/babel_floors.py    (data quái/tầng/vùng)

KHÔNG đụng gì tới core/battle.py / core/dungeon_battle.py / core/action_slots.py (hệ
Id cũ) — đây là 1 hệ PvE hoàn toàn riêng cho Đấu Ma Pháp, theo đúng yêu cầu "cơ chế
này hoàn toàn khác Dungeon của Id".

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước toàn dự án
(core/action_slots.py, core/hunger.py, core/personal_skill_duel.py). CHƯA wiring vào
1 Cog thật (`cogs/babel_tower.py` chưa viết) — xem BABEL_TOWER_DESIGN.md mục "Việc
CẦN LÀM TIẾP". Test được riêng qua `python core/babel_tower.py` (demo cuối file).

===================================================================
TẠI SAO QUÁI KHÔNG CÓ "Sinh Mệnh Tuần" THẬT:
===================================================================
Sinh Mệnh Tuần (core/economy.py) là tài nguyên THẬT của người chơi, persist xuyên
tuần — Quái KHÔNG được phép đọc/ghi vào hệ đó (tránh việc lỡ tay tạo "user ảo" làm
bẩn save_state.json). Quái dùng HP RIÊNG, THUẦN EPHEMERAL (chỉ sống trong 1 lượt leo
tháp `BabelRun`, không persist qua restart) — xem `MobInstance`.

Chiều "quái đánh người" thì NGƯỢC LẠI: phải trừ THẬT vào Sinh Mệnh Tuần người chơi
(đúng yêu cầu "quyền lợi người chơi ưu tiên hàng đầu, quái trâu hơn/mạnh hơn thật"),
nên module này tái dùng state Block/Evade/Khiên/Golem/Ướt Sũng/Đóng Băng CỦA CHÍNH
core/personal_skill_duel.py (cùng 1 người chơi, cùng 1 bộ trạng thái phòng thủ dù đang
đấu người hay đấu quái Babel — KHÔNG tách riêng 2 bộ state phòng thủ cho 2 ngữ cảnh).

✅ ĐÃ WIRING (trước đây 3 hàm dưới của core/personal_skill_duel.py là PRIVATE, bản này
từng tự triển khai lại 1 bản RÚT GỌN ngay trong resolve_monster_hit_on_player() — xem
BABEL_TOWER_DESIGN.md mục "Việc CẦN LÀM TIẾP" #1, MỤC NÀY ĐÃ XONG):
    _consume_shield_amount()  -> duel.consume_shield_amount()  — ĐÃ dùng ở
        resolve_monster_hit_on_player() thay cho việc tự đọc/ghi thẳng
        bot.duel_shield_state.
    _golem_redirect()         -> duel.golem_redirect()  — public rồi nhưng CHƯA gọi ở
        đây (đòn quái Babel vẫn KHÔNG đi qua Golem, xem docstring
        resolve_monster_hit_on_player() để biết lý do — nhiều quái cùng lúc tấn công
        chưa rõ hành vi Golem đúng nên cố tình chưa bật).
    _add_soaked_stack()       -> ĐÃ WIRING theo hướng KHÁC: quái Babel dùng bản
        MIRROR riêng add_mob_soaked_stack()/set_mob_frozen()/consume_mob_frozen() (lưu
        thẳng lên `mob` dict, xem khối "🌊 ƯỚT SŨNG / ĐÓNG BĂNG CỦA QUÁI" bên dưới)
        thay vì gọi thẳng duel.add_soaked_stack() (dict đó keyed theo discord user_id
        thật — mob_id dạng "m1"/"m2" của quái bị TÁI SỬ DỤNG giữa các tầng/kênh khác
        nhau nên tra chung dễ đụng độ). Cùng hằng số thật (duel.SOAKED_MAX_STACKS/
        SOAKED_DAMAGE_PER_STACK), chỉ khác nơi lưu state.
"""
import random
import time

from core import economy
from core import vitals_warning  # 🩸 debuff thể trạng (Sinh Mệnh Tuần thấp -> khó né hơn)
from core import user_level
from core.field_position import (
    ChannelMap, TerrainZone, DEPTH_LAND, distance_3d, new_field_state,
)
from core import personal_skill_duel as duel
from core import equipment as eq  # 🎒 Trang Bị — không gây vòng lặp, xem ghi chú ở personal_skill_duel.py
from data.babel_floors import (
    get_region_for_floor, is_final_boss_floor, is_region_boss_floor,
    is_floor_guardian_floor, is_mid_boss_floor,
)

# ---------------------------------------------------------------
# Hằng số tầm đánh / tốc độ tiến sát — chỉnh trực tiếp ở đây, KHÔNG cần sửa gì bên
# core/field_position.py (module đó không biết gì về Babel Tower).
# ---------------------------------------------------------------
MELEE_RANGE = 1.0          # bước — quái cận chiến CHỈ đánh được khi khoảng cách <= mức này.
RANGED_RANGE = 11.0        # bước — quái tầm xa đánh được từ xa, không cần tiến sát để ra đòn.
                            # 🆕 NÂNG từ 6.0 -> 11.0 (KHÔNG dừng ở 10.0) — khoảng cách THẬT
                            # (distance_3d()) là số THỰC, không phải số nguyên, nên đứng ở "ô thứ 10"
                            # vẫn có thể đo ra 10.1~10.9 tuỳ vị trí lẻ trong ô — nếu chỉ đặt 10.0, so
                            # sánh "<= RANGED_RANGE" sẽ LOẠI OAN những vị trí 10.x đó dù người chơi
                            # cảm giác vẫn đang đứng trong ô tầm 10. Đặt hẳn 11.0 để trọn vẹn CẢ ô thứ
                            # 11 (mọi khoảng cách tới ngay dưới 12.0) đều tính "trong tầm" — chỉ từ
                            # ĐÚNG 12.0 trở lên (bước hẳn sang ô thứ 12) mới ngoài tầm.
AGGRO_SIGHT_RANGE = 11.0   # bước — bước vào tầm này (dù chưa đánh gì) là quái TỰ aggro.

IDLE_ADVANCE_SECONDS = 120.0     # 2 phút thật không hành động nhắm đúng quái -> nó tiến 1 nhịp.
MELEE_ADVANCE_STEPS = 3          # quái cận chiến tiến bao nhiêu bước / nhịp timeout.
FLYING_ADVANCE_MULT = 5.0        # quái bay tiến NHANH GẤP ĐÔI cận chiến / nhịp, bỏ qua địa hình.
RANGED_ADVANCE_STEPS = 1         # quái tầm xa vẫn nhích lại gần (chống kite vô hạn), chậm hơn.

# Chênh lệch power_level quái vs Level người chơi để kích hoạt one-shot (mục 2.3 design doc).
ONESHOT_GAP_MOB = 15       # quái mạnh hơn NGƯỜI CHƠI >= mức này -> đòn quái one-shot người.
ONESHOT_GAP_PLAYER = 20    # người chơi mạnh hơn QUÁI >= mức này -> đòn người one-shot quái thường (KHÔNG áp dụng boss).

MOVEMENT_MELEE = "melee"
MOVEMENT_FLYING = "flying"
MOVEMENT_RANGED = "ranged"


# =================================================================
# 🧟 QUÁI — state THUẦN EPHEMERAL, sống trong 1 BabelRun.
# =================================================================
def mob_power_level_at_floor(floor: int) -> int:
    """Power level nội suy TUYẾN TÍNH theo vị trí `floor` trong Vùng chứa nó — quái ở
    tầng đầu Vùng yếu ngang mốc thấp của power_level_range, tầng cuối Vùng ngang mốc
    cao. Trả về 1 (an toàn) nếu floor không thuộc Vùng nào (không nên xảy ra với data
    hợp lệ)."""
    region = get_region_for_floor(floor)
    if region is None:
        return 1
    lo_f, hi_f = region["floor_range"]
    lo_p, hi_p = region["power_level_range"]
    if hi_f == lo_f:
        return lo_p
    ratio = (floor - lo_f) / (hi_f - lo_f)
    return round(lo_p + ratio * (hi_p - lo_p))


# =================================================================
# ⚖️ CÂN BẰNG SỐ TUYỆT ĐỐI (MỚI) — người chơi đánh quái bằng SÁT THƯƠNG GỐC, không còn
# tính theo % máu tối đa của quái; máu quái là SỐ TUYỆT ĐỐI, tăng theo tầng.
# ⚠️ Các hằng số dưới là ĐIỂM CHỈNH DUY NHẤT — số hiện tại là ƯỚC LƯỢNG (chưa có bảng
# `dmg_base`/TIER_CONFIG thật để hiệu chuẩn), chỉnh ở đây, không cần sửa nơi khác.
# =================================================================
PLAYER_BASE_DAMAGE_UNIT = 1000   # đòn có base_percent=0.12 -> ~120 sát thương gốc (trước vũ khí).
# 🃏 MỐC CHUẨN = ALICE (tầng 50 LUÔN là Alice, không có boss thường nào ở tầng đó):
# Alice = 13,869 HP = hệ số 2.2 (ALICE_HP_PERCENT_OF_CAP) × HP nền tại tầng 50
# -> HP nền tầng 50 = 13,869 / 2.2 ≈ 6,304. Mọi tầng khác co giãn theo power_level so với mốc này.
ANCHOR_FLOOR = 50
ANCHOR_BASE_HP = 6304.0
MOB_BASE_HP_EXPONENT = 1.0       # HP nền ∝ power_level^EXP (1.0 = tuyến tính theo power_level).


def mob_base_hp_at_floor(floor: int) -> float:
    """HP nền tuyệt đối tại `floor`, neo vào Alice ở ANCHOR_FLOOR:
    ANCHOR_BASE_HP × (power_level(floor) / power_level(ANCHOR_FLOOR))^EXPONENT.
    Quái nhân thêm `hp_percent_of_cap` của template (nay là HỆ SỐ ĐỘ TRÂU tương đối)."""
    pl = max(1, mob_power_level_at_floor(floor))
    pl_anchor = max(1, mob_power_level_at_floor(ANCHOR_FLOOR))
    return ANCHOR_BASE_HP * ((pl / pl_anchor) ** MOB_BASE_HP_EXPONENT)


def spawn_mob(mob_key: str, template: dict, floor: int, position: tuple[int, int, int],
              player_cap_reference: int) -> dict:
    """Dựng 1 `MobInstance` (dict) từ 1 entry trong data/babel_floors.py — `mob_key` là
    key trong REGION_*_MOBS/REGION_*_MIDBOSS/..., `player_cap_reference` là trần Sinh
    Mệnh Tuần TRUNG BÌNH tham chiếu (VD trần của 1 người chơi Level = power_level của
    quái, hoặc trần của người dẫn đầu team — nơi gọi tự quyết định) dùng để quy đổi
    `hp_percent_of_cap` sang số HP tuyệt đối THẬT cho riêng lần leo này (xem docstring
    đầu file — quái KHÔNG persist, quy đổi lại mỗi lần spawn là an toàn)."""
    # 🃏 HP TUYỆT ĐỐI (VD Alice = 13,869 đúng số game gốc, core/babel_boss_alice.py) — template nào
    # khai "hp_absolute" thì dùng THẲNG số đó, KHÔNG quy theo trần tổ đội. Lý do: vũ khí người
    # chơi gây dmg TUYỆT ĐỐI (data/weapons.py), nên boss cần HP cùng thang. Quái thường không
    # khai field này -> vẫn quy theo % trần như cũ, hành vi y hệt.
    hp_absolute = template.get("hp_absolute")
    if hp_absolute:
        max_hp = max(1, round(hp_absolute))
    else:
        # `player_cap_reference` giữ lại cho tương thích chữ ký, KHÔNG còn dùng để tính HP.
        max_hp = max(1, round(template["hp_percent_of_cap"] * mob_base_hp_at_floor(floor)))
    now = time.time()
    return {
        "mob_key": mob_key,
        "name": template["name"],
        # ⚠️ MỚI — hạ tầng sẵn sàng cho ảnh quái thật (VD thumbnail /babel_status),
        # KHÔNG có tác dụng gì cho tới khi data/babel_floors.py thật sự khai báo
        # "image_url" cho 1 template nào đó (HIỆN CHƯA template nào có — mọi entry đều
        # chỉ có tên+emoji, xem docstring data/babel_floors.py). template.get() trả về
        # None an toàn cho MỌI mob hiện có, cogs/babel_party.py tự bỏ qua nếu None.
        "image_url": template.get("image_url"),
        "movement": template["movement"],
        "power_level": mob_power_level_at_floor(floor),
        # atk_percent: quái thường (% trần Sinh Mệnh Tuần người bị đánh). Template dùng ATK
        # TUYỆT ĐỐI (VD Alice = 567) có thể bỏ hẳn field này -> mặc định 0.0.
        "atk_percent": template.get("atk_percent", 0.0),
        # ⚔️ ATK TUYỆT ĐỐI (MỚI, VD Alice = 567 base) — nếu template khai, resolve_monster_hit_on_player()
        # /mob_self_attack() dùng THẲNG số này làm sát thương gốc thay vì atk_percent * trần.
        # Mob thường không khai -> None -> hành vi % cũ y hệt.
        "atk_absolute": template.get("atk_absolute"),
        "is_boss": template.get("is_boss", False),
        "is_final_boss": template.get("is_final_boss", False),
        # 🗡️ Boss real-time (VD Alice, core/babel_boss_alice.py) — BẮT BUỘC copy 3 field
        # này qua đây, KHÔNG được để chúng "rơi rụng". TRƯỚC BẢN SỬA NÀY: spawn_mob()
        # tự dựng 1 dict HOÀN TOÀN MỚI (không mirror nguyên `template`), nên dù
        # build_alice_template() có gắn "is_realtime_boss": True, MobInstance thật nằm
        # trong run.mobs vẫn KHÔNG có field đó -> cogs/babel_party.py::
        # babel_realtime_boss.is_realtime_mob(mob) luôn trả False, encounter KHÔNG BAO
        # GIỜ khởi động dù data + wiring Cog đều đúng — BUG ĐÃ SỬA Ở ĐÂY.
        # "evasion_chance" (Trait 2 "Time Phase" của Alice, 0.20) dùng ở
        # resolve_player_hit_on_mob() bên dưới — mob thường không khai báo field này
        # trong template -> mặc định 0.0, hành vi CŨ y hệt (luôn trúng 100%).
        "is_realtime_boss": template.get("is_realtime_boss", False),
        "realtime_profile_key": template.get("realtime_profile_key"),
        "evasion_chance": template.get("evasion_chance", 0.0),
        # 🛡️ DEF (MỚI, VD Alice = 249, core/babel_boss_alice.py) — % giảm sát thương
        # người chơi gây ra, dùng ở resolve_player_hit_on_mob() bên dưới. Mob thường
        # không khai "def_mitigation_percent" trong template -> mặc định 0.0, hành vi
        # CŨ y hệt (không giảm gì). Copy y hệt cách "evasion_chance" đã làm ở trên.
        "def_absolute": template.get("def_absolute", 0),
        "def_mitigation_percent": template.get("def_mitigation_percent", 0.0),
        # 🌹 MỚI (Briar Rose, core/babel_boss_briar_rose.py) — boss ĐỨNG YÊN tuyệt đối,
        # core/babel_realtime_boss.py dùng field này để KHÔNG cho chạy nhánh tiếp
        # cận/đánh thường tầm gần kiểu Alice. Mob không khai -> mặc định False, hành
        # vi CŨ y hệt (KHÔNG có mob nào trước đây khai field này).
        "is_stationary": template.get("is_stationary", False),
        # 🌵 MỚI (Trait "Thorns" của Briar Rose) — % sát thương phản NGƯỢC lại người
        # vừa đánh trúng mob này, áp dụng ở resolve_player_hit_on_mob() bên dưới. Mob
        # không khai -> mặc định 0.0, hành vi CŨ y hệt (không phản đòn gì).
        "reflect_percent": template.get("reflect_percent", 0.0),
        "hp": max_hp,
        "max_hp": max_hp,
        "x": position[0], "y": position[1], "z": position[2],
        "aggro_ids": [],          # danh sách user_id đang bị quái để ý (đã đánh nó / đã vào AGGRO_SIGHT_RANGE).
        "last_action_at": now,    # epoch giây — reset mỗi khi CÓ người tấn công/kỹ năng nhắm đúng quái này.
        "current_target_id": None,
        # 🌊 Ướt Sũng/Đóng Băng CỦA RIÊNG quái — KHÔNG dùng chung
        # bot.duel_soaked_stacks/bot.duel_frozen_state của core/personal_skill_duel.py
        # (2 dict đó keyed theo discord user_id thật; quái Babel là dict ephemeral,
        # mob_id dạng "m1"/"m2" bị TÁI SỬ DỤNG giữa các tầng/kênh khác nhau nên tra
        # chung dễ đụng độ) — lưu THẲNG lên chính dict này, xem
        # mob_soaked_stacks()/add_mob_soaked_stack()/set_mob_frozen() bên dưới.
        "soaked_stacks": 0,
        "frozen": False,
        # 🌙 Mê Hoặc (Quyến Rũ) lên QUÁI — user_id người đang điều khiển quái này (None = tự do).
        # Lưu thẳng trên dict nên tự persist theo BabelRun.to_dict()/from_dict(). Xem khối
        # "MÊ HOẶC LÊN QUÁI" bên dưới mob_self_attack().
        "charmed_by": None,
    }


def is_mob_alive(mob: dict) -> bool:
    return mob["hp"] > 0


# =================================================================
# 🎯 AGGRO — quái tự để ý người chơi khi họ vào tầm nhìn HOẶC đã từng bị đánh.
# =================================================================
def maybe_aggro(mob: dict, players_field: dict[int, dict]) -> list[int]:
    """Quét toàn bộ `players_field` (user_id -> field_state của core/field_position.py)
    -> thêm vào `mob["aggro_ids"]` bất kỳ ai đang trong AGGRO_SIGHT_RANGE mà CHƯA có
    trong danh sách. Trả về danh sách user_id VỪA MỚI bị aggro lượt này (rỗng nếu
    không ai mới) — nơi gọi (Cog) dùng để báo "⚠️ X bị Y để ý!"."""
    newly_aggroed = []
    mob_pos = {"x": mob["x"], "y": mob["y"], "z": mob["z"]}
    for uid, fs in players_field.items():
        if uid in mob["aggro_ids"]:
            continue
        if distance_3d(mob_pos, fs) <= AGGRO_SIGHT_RANGE:
            mob["aggro_ids"].append(uid)
            newly_aggroed.append(uid)
    return newly_aggroed


def register_player_action(mob: dict, player_id: int) -> None:
    """Gọi NGAY khi `player_id` vừa tấn công/dùng kỹ năng nhắm ĐÚNG `mob` này (dù
    trúng/né đều tính) — reset đồng hồ tiến sát VÀ đảm bảo mob đã aggro đúng người đó
    (tấn công 1 quái ngoài tầm nhìn vẫn hợp lệ, VD dùng skill tầm xa)."""
    mob["last_action_at"] = time.time()
    if player_id not in mob["aggro_ids"]:
        mob["aggro_ids"].append(player_id)
    mob["current_target_id"] = player_id


# =================================================================
# 🚶 TIẾN SÁT — gọi ĐỊNH KỲ (VD mỗi khi Cog xử lý 1 hành động bất kỳ trong tầng, hoặc
# qua 1 task loop nhẹ tương tự cogs/lcorp_captive.py::captive_watch_loop, KHÔNG bắt
# buộc phải là task loop — advance_idle_mobs() tự tính theo epoch thật, gọi trễ vẫn ra
# đúng kết quả, giống hệt core/hunger.py::_apply_decay()).
# =================================================================
def _closest_living_player(mob: dict, players_field: dict[int, dict]) -> tuple[int, float] | None:
    """(user_id, khoảng_cách) của người CÒN SỐNG (có mặt trong players_field — nơi gọi
    tự lọc bỏ người đã rời tầng/gục hẳn TRƯỚC khi truyền vào) gần `mob` nhất trong số
    `mob["aggro_ids"]`. None nếu không còn ai trong aggro_ids còn ở lại tầng."""
    mob_pos = {"x": mob["x"], "y": mob["y"], "z": mob["z"]}
    candidates = [(uid, distance_3d(mob_pos, players_field[uid]))
                  for uid in mob["aggro_ids"] if uid in players_field]
    if not candidates:
        return None
    return min(candidates, key=lambda c: c[1])


def _advance_steps_for(mob: dict) -> int:
    if mob["movement"] == MOVEMENT_FLYING:
        return round(MELEE_ADVANCE_STEPS * FLYING_ADVANCE_MULT)
    if mob["movement"] == MOVEMENT_RANGED:
        return RANGED_ADVANCE_STEPS
    return MELEE_ADVANCE_STEPS


def advance_idle_mobs(mobs: list[dict], players_field: dict[int, dict]) -> list[dict]:
    """Gọi cho TOÀN BỘ quái CÒN SỐNG trong 1 tầng, MỖI LẦN có bất kỳ hành động thật
    nào xảy ra trong tầng (đủ để bắt kịp mốc 2 phút mà không cần task loop riêng biệt
    — giống triết lý core/hunger.py: tự bù đắp thời gian trôi qua tại lần đọc kế tiếp,
    KHÔNG "khựng" nếu gọi thưa). Quái không có ai trong `aggro_ids` (chưa từng bị chú
    ý) -> bỏ qua, KHÔNG tự tiến vô cớ.

    Trả về list[dict] các event `{"mob_key", "mob_name", "target_id", "steps",
    "new_distance"}` — 1 entry cho MỖI quái vừa tiến (rỗng nếu không quái nào đủ
    IDLE_ADVANCE_SECONDS). Quái bay bỏ qua địa hình -> module này (không dùng
    ChannelMap.resolve_move()) tự di chuyển thẳng theo đường ngắn nhất tới mục tiêu,
    KHÔNG cần kiểm tra Nước Sâu — quái cận chiến/tầm xa vẫn coi là đi trên đất, an
    toàn vì Babel Tower map (data/babel_floors.py mở rộng sau) mặc định không có Nước
    Sâu chắn hết lối, chỉ dùng terrain cho hiệu ứng phụ (hazard/roleplay)."""
    events = []
    now = time.time()
    for mob in mobs:
        # ⚠️ Boss real-time (VD Alice, is_realtime_boss=True — core/babel_boss_alice.py)
        # TỰ quản lý toạ độ + tiếp cận riêng qua core/babel_realtime_boss.py::
        # _approach_and_basic_attack() (Task nền chạy theo giây thật). Hàm này bị gọi
        # từ /babel_status (babel_tower.py::tick_run()) BẤT KỲ lúc nào người chơi xem
        # trạng thái — nếu không loại trừ ở đây, cả 2 engine sẽ CÙNG dịch mob["x"]/["y"]
        # theo 2 thuật toán khác nhau, làm lệch đúng ô mà telegraph Vorpal Blade
        # (Air Slash/Melee) đang đánh dấu, dù không gây sát thương trùng (tick_run()
        # không tự đánh, chỉ tiến vị trí).
        if (mob.get("is_realtime_boss") or not is_mob_alive(mob) or not mob["aggro_ids"]
                or mob.get("charmed_by") is not None):   # 🌙 quái bị Mê Hoặc không tự tiến sát người chơi.
            continue
        elapsed = now - mob["last_action_at"]
        if elapsed < IDLE_ADVANCE_SECONDS:
            continue

        target = _closest_living_player(mob, players_field)
        if target is None:
            continue
        target_id, dist_before = target
        target_fs = players_field[target_id]

        steps = _advance_steps_for(mob)
        # Quái tầm xa ĐÃ trong RANGED_RANGE thì không cần nhích thêm (đỡ tốn "bước ảo"
        # vô nghĩa) — CHỈ áp dụng riêng nhánh ranged, melee/flying luôn cố tiến hết mức.
        if mob["movement"] == MOVEMENT_RANGED and dist_before <= RANGED_RANGE:
            mob["last_action_at"] = now  # vẫn reset đồng hồ, coi như "đã hành động" (giữ vị trí bắn tỉa).
            continue

        dx = target_fs["x"] - mob["x"]
        dy = target_fs["y"] - mob["y"]
        dz = target_fs["z"] - mob["z"]
        remaining = (dx * dx + dy * dy + dz * dz) ** 0.5
        move_dist = min(steps, max(0.0, remaining - MELEE_RANGE * 0.5))
        if remaining > 0 and move_dist > 0:
            ratio = move_dist / remaining
            mob["x"] += dx * ratio
            mob["y"] += dy * ratio
            mob["z"] += dz * ratio

        mob["last_action_at"] = now
        new_distance = distance_3d({"x": mob["x"], "y": mob["y"], "z": mob["z"]}, target_fs)
        events.append({
            "mob_key": mob["mob_key"], "mob_name": mob["name"],
            "target_id": target_id, "steps": steps, "new_distance": round(new_distance, 1),
        })
    return events


def mob_can_attack(mob: dict, target_field_state: dict) -> bool:
    """True nếu `mob` đủ tầm để ra đòn NGAY BÂY GIỜ vào `target_field_state` — quái
    cận chiến/bay cần <= MELEE_RANGE (Kề Sát), quái tầm xa cần <= RANGED_RANGE."""
    d = distance_3d({"x": mob["x"], "y": mob["y"], "z": mob["z"]}, target_field_state)
    if mob["movement"] == MOVEMENT_RANGED:
        return d <= RANGED_RANGE
    return d <= MELEE_RANGE


def skill_effective_range(skill_data: dict | None) -> float:
    """Tầm đánh THẬT của 1 Kỹ Năng Cá Nhân (data/personal_skills.py, field mới
    "range": "melee" | "ranged") khi thi triển lên 1 quái Babel Tower — "ranged" dùng
    ĐÚNG RANGED_RANGE (ngang tầm quái bắn xa), MỌI trường hợp khác (field thiếu, giá
    trị lạ, hoặc `skill_data` là None — VD Đánh Thường tay không) mặc định về
    MELEE_RANGE — AN TOÀN, giữ NGUYÊN hành vi cận chiến cũ cho tới khi 1 Skill được
    gắn thủ công "range": "ranged" trong data/personal_skills.py."""
    if skill_data is not None and skill_data.get("range") == "ranged":
        return RANGED_RANGE
    return MELEE_RANGE


def player_can_hit_mob(skill_data: dict | None, mob: dict, player_field_state: dict) -> bool:
    """True nếu người chơi ĐANG ĐỦ TẦM để thi triển `skill_data` lên `mob` — tầm xét
    theo ĐÚNG Skill người chơi đang dùng (skill_effective_range()), KHÔNG PHẢI theo
    kiểu di chuyển của quái.

    ⚠️ CỐ Ý tách hẳn khỏi mob_can_attack() dù cùng đo distance_3d() — 2 hàm trả lời 2
    câu hỏi NGƯỢC CHIỀU nhau (quái có đánh trúng người không / người có đánh trúng
    quái không). Bug cũ (cogs/personal_skills.py::kynang(), nhánh Skill Chiến Đấu đơn
    mục tiêu + Quyến Rũ nhắm quái) từng TÁI DÙNG NHẦM mob_can_attack(mob, player_state)
    để xét tầm đánh CỦA NGƯỜI CHƠI — hệ quả: 1 Skill tầm xa như "Thủy Ma Pháp, Vương
    Cấp: Phượng Hoàng Băng" vẫn bị ép phải đứng cách quái <= MELEE_RANGE y hệt Đánh
    Thường, vì hàm cũ đọc `mob["movement"]` (kiểu di chuyển CỦA QUÁI) thay vì tầm THẬT
    của Skill đang thi triển."""
    d = distance_3d({"x": mob["x"], "y": mob["y"], "z": mob["z"]}, player_field_state)
    return d <= skill_effective_range(skill_data)


# =================================================================
# ⚔️ SÁT THƯƠNG — chiều QUÁI -> NGƯỜI (trừ thật Sinh Mệnh Tuần), tôn trọng Block/
# Evade/Khiên/Ướt Sũng/Đóng Băng CỦA CHÍNH core/personal_skill_duel.py (1 bộ trạng
# thái phòng thủ DÙNG CHUNG dù đấu người hay đấu quái Babel — xem docstring đầu file).
# =================================================================
DAMAGE_VARIANCE = 0.15   # +/-15%, khớp core/personal_skill_duel.py::DAMAGE_VARIANCE.
BLOCK_DAMAGE_REDUCTION = 0.5


# =================================================================
# 🌊 ƯỚT SŨNG / ĐÓNG BĂNG CỦA QUÁI — bản MIRROR của
# core/personal_skill_duel.py::add_soaked_stack()/set_frozen()/consume_frozen(),
# nhưng lưu THẲNG lên `mob` dict thay vì bot.duel_soaked_stacks/bot.duel_frozen_state
# (xem ghi chú ở spawn_mob()). Dùng ĐÚNG hằng số thật của duel
# (duel.SOAKED_MAX_STACKS/SOAKED_DAMAGE_PER_STACK) để 2 chiều người<->quái LUÔN cùng 1
# công thức, không lệch cân bằng.
# =================================================================
def mob_soaked_stacks(mob: dict) -> int:
    """CHỈ ĐỌC — số stack Ướt Sũng hiện có của `mob`, 0 nếu chưa từng bị dính."""
    return mob.get("soaked_stacks", 0)


def add_mob_soaked_stack(mob: dict, count: int = 1) -> tuple[int, bool]:
    """Cộng thêm `count` stack Ướt Sũng cho `mob` — hành vi Y HỆT
    duel._add_soaked_stack()/duel.add_soaked_stack(): đạt đủ duel.SOAKED_MAX_STACKS ->
    tự "vỡ", reset về 0 VÀ tự Đóng Băng ngay. Trả về (stack_hiện_có_SAU_khi_cộng — LUÔN
    0 nếu vừa vỡ, "vừa_vỡ_thành_Đóng_Băng": bool)."""
    new_stacks = min(duel.SOAKED_MAX_STACKS, mob.get("soaked_stacks", 0) + max(1, count))
    if new_stacks >= duel.SOAKED_MAX_STACKS:
        mob["soaked_stacks"] = 0
        mob["frozen"] = True
        return 0, True
    mob["soaked_stacks"] = new_stacks
    return new_stacks, False


def set_mob_frozen(mob: dict) -> None:
    """Gắn cờ Đóng Băng cho `mob` — khoá ĐÚNG 1 lượt PHẢN CÔNG kế tiếp của nó (xem
    mobs_counter_attack() bên dưới, tự gọi consume_mob_frozen())."""
    mob["frozen"] = True


def is_mob_frozen(mob: dict) -> bool:
    """CHỈ ĐỌC (không tiêu thụ) — dùng để hiển thị trạng thái (VD /babel_status)."""
    return mob.get("frozen", False)


def consume_mob_frozen(mob: dict) -> bool:
    """Lấy VÀ XOÁ cờ Đóng Băng của `mob` — gọi ĐÚNG 1 LẦN ngay đầu mỗi lần mob này
    được xét phản công (mobs_counter_attack()). Trả về True nếu VỪA tiêu thụ (lượt
    phản công này bị mất, lượt SAU quái đánh bình thường trở lại)."""
    frozen = mob.get("frozen", False)
    mob["frozen"] = False
    return frozen


def apply_water_hit_effects_to_mob(mob: dict, effects: list[dict],
                                    rng: "random.Random | None" = None) -> dict:
    """Gọi 1 LẦN cho MỖI đòn (hoặc mỗi hit trong multi_hit) của 1 Skill hệ Thuỷ VỪA
    trúng (mob còn sống lúc gọi) `mob` trong Babel Tower — mirror ĐÚNG phần Ướt Sũng/
    Đóng Băng của core/personal_skill_duel.py::_apply_damage_special_effects(), chỉ
    khác ở chỗ lưu state NGAY TRÊN `mob` dict (xem ghi chú spawn_mob()) thay vì tra
    theo discord user_id thật — quái Babel không có user_id.

    Đọc trong `effects` (skill_data["special_effects"]):
        - "bonus_soaked_stack" (value=X) -> cộng THÊM X stack (tổng 1+X) thay vì
          chuẩn 1.
        - "guaranteed_freeze" -> Đóng Băng NGAY 100%, không roll.
        - "bonus_freeze_chance" (chance=X) -> roll X% ĐỘC LẬP cho đòn này.

    Trả về {"soaked_stacks_after": int, "just_frozen": bool} — "just_frozen" True nếu
    Đóng Băng VỪA kích hoạt ở đòn này (vỡ trần Ướt Sũng, guaranteed, hoặc roll trúng
    bonus_freeze_chance)."""
    r = rng or random
    bonus_soaked_eff = next((e for e in effects if e["type"] == "bonus_soaked_stack"), None)
    extra_stacks = int(bonus_soaked_eff.get("value", 0)) if bonus_soaked_eff else 0
    freeze_guaranteed = any(e["type"] == "guaranteed_freeze" for e in effects)
    freeze_chance_eff = next((e for e in effects if e["type"] == "bonus_freeze_chance"), None)

    stacks_after, shattered = add_mob_soaked_stack(mob, count=1 + extra_stacks)
    just_frozen = shattered
    if not just_frozen and freeze_guaranteed:
        set_mob_frozen(mob)
        just_frozen = True
    elif not just_frozen and freeze_chance_eff and r.random() < freeze_chance_eff.get("chance", 0.0):
        set_mob_frozen(mob)
        just_frozen = True

    return {"soaked_stacks_after": stacks_after, "just_frozen": just_frozen}


def compute_gap_multiplier(mob_power_level: int, player_level: int, mob_is_boss: bool) -> str:
    """Trả về "oneshot_player" | "oneshot_mob" | "normal" theo chênh lệch power_level
    quái vs Level người chơi (xem BABEL_TOWER_DESIGN.md mục 2.3). Boss KHÔNG BAO GIỜ
    trả "oneshot_mob" (miễn nhiễm bị one-shot chiều người chơi), vẫn có thể trả
    "oneshot_player" nếu đủ chênh lệch (boss trâu hơn CHIỀU NGƯỢC LẠI vẫn áp dụng)."""
    gap = mob_power_level - player_level
    if gap >= ONESHOT_GAP_MOB:
        return "oneshot_player"
    if (not mob_is_boss) and gap <= -ONESHOT_GAP_PLAYER:
        return "oneshot_mob"
    return "normal"


COUNTER_DAMAGE_SCALE = 1.0       # ĐIỂM CHỈNH: nhân thêm cho phần phản đòn theo thang "đòn người chơi".
COUNTER_MOB_HP_SCALE = 1.0       # ĐIỂM CHỈNH: phần phản đòn theo % MÁU quái (để tầng cao vẫn có tác dụng).
COUNTER_MAX_HP_FRACTION = 0.15   # TRẦN 1 lần phản đòn = 15% máu tối đa quái (không cho cheese boss).
COUNTER_IGNORES_DEF = True       # Phản đòn = phản lại lực của CHÍNH quái -> bỏ qua DEF (Alice ~20%, Briar Rose tới ~42% khi đủ Vine Barrier).


def mob_counter_damage(mob: dict, damage_taken: int, player_cap: int, counter_value: float) -> int:
    """Sát thương PHẢN ĐÒN của người chơi lên `mob`, sau khi bị trúng `damage_taken` (Sinh Mệnh Tuần).

    Sinh Mệnh Tuần người chơi và máu quái Tháp KHÁC thang (quái: số tuyệt đối tăng theo tầng, xem
    mob_base_hp_at_floor()), nên KHÔNG nhân thẳng `damage_taken * value` như PvP. Gọi p = damage/cap
    (kẹp 0..1) là "đòn nhận mạnh cỡ nào so với người chơi". Phản đòn = MAX của 2 thang:
      1. Thang đòn người chơi: p × PLAYER_BASE_DAMAGE_UNIT × value × COUNTER_DAMAGE_SCALE — đủ ý nghĩa ở
         các tầng thấp, nơi máu quái nhỏ (đúng quy ước base_percent ở resolve_player_hit_on_mob()).
      2. Thang máu quái: p × value × mob["max_hp"] × COUNTER_MOB_HP_SCALE — TỰ LỚN THEO TẦNG cùng máu quái,
         để ở tầng cao phản đòn vẫn cắt được một phần đáng kể thay vì chỉ vài chục dame.
    Kẹp trần COUNTER_MAX_HP_FRACTION × max_hp cho 1 lần (tránh boss bị phản chết trong vài lượt). DEF của
    quái (`def_mitigation_percent`) CHỈ giảm khi COUNTER_IGNORES_DEF=False (mặc định True: phản đòn bỏ qua DEF).
    KHÔNG áp né tự nhiên: phản đòn là phản xạ tức thì,
    không phải đòn nhắm."""
    if damage_taken <= 0 or player_cap <= 0 or counter_value <= 0:
        return 0
    p = min(1.0, damage_taken / player_cap)
    by_player_scale = p * PLAYER_BASE_DAMAGE_UNIT * counter_value * COUNTER_DAMAGE_SCALE
    max_hp = float(mob.get("max_hp", 0) or 0)
    by_mob_hp = p * counter_value * max_hp * COUNTER_MOB_HP_SCALE
    dmg = max(by_player_scale, by_mob_hp)
    if max_hp > 0:
        dmg = min(dmg, max_hp * COUNTER_MAX_HP_FRACTION)
    dmg = round(dmg)
    if dmg <= 0:
        return 0
    if not COUNTER_IGNORES_DEF:
        def_mit = mob.get("def_mitigation_percent", 0.0)
        if def_mit > 0:
            dmg = max(1, round(dmg * (1 - def_mit)))
    return dmg


def resolve_monster_hit_on_player(bot, mob: dict, player_id: int, player_level: int,
                                   rng: "random.Random | None" = None,
                                   damage_multiplier: float = 1.0) -> dict:
    """1 đòn tấn công THẬT của `mob` nhắm `player_id` — trừ thẳng Sinh Mệnh Tuần qua
    economy.admin_remove_hardcore_hp(), tôn trọng ĐẦY ĐỦ Block/Evade/Khiên/Ướt Sũng/
    Đóng Băng hiện có của `player_id` (tái dùng state public của
    core/personal_skill_duel.py — xem docstring đầu file về 3 hàm PRIVATE chưa có
    wrapper: Khiên/Golem/Ướt Sũng ở đây là BẢN RÚT GỌN, không đọc Golem — quái Babel
    KHÔNG bị Golem tank hộ, CHỈ Khiên có tác dụng, vì Golem
    (core/personal_skill_duel.py::summon_golem) vốn thiết kế cho ngữ cảnh PvP 1-vs-1,
    chưa rõ hành vi đúng khi có NHIỀU quái cùng lúc tấn công — để dành quyết định này
    cho lúc wiring Cog thật).

    Sát thương gốc: nếu `mob["atk_absolute"]` có (VD Alice 567) -> dùng THẲNG số tuyệt đối đó;
    ngược lại `mob["atk_percent"] * trần` như cũ. `damage_multiplier` nhân lên sát thương gốc
    (mặc định 1.0 = Đánh Thường; Skill truyền hệ số riêng, VD Vorpal Blade = 3.66).

    Trả về dict cùng hình dạng với `_resolve_incoming()` để Cog build embed y hệt:
        {"damage", "evaded", "blocked", "hp_before", "hp_after", "target_cap",
         "shield_absorbed", "oneshot": bool, "counter_damage": int, "mob_hp_after_counter": int}
    "counter_damage" > 0 khi người chơi đang gài Phản Đòn (duel.arm_counter) và đòn này gây dame thật:
    số đó ĐÃ trừ vào mob["hp"] — nơi gọi (Cog) cần hiện embed và tự xử lý nếu quái chết vì phản đòn.
    """
    r = rng or random
    cap = economy.hardcore_hp_cap(bot, player_id)
    hp_before = economy.get_hardcore_hp(bot, player_id)

    gap_result = compute_gap_multiplier(mob["power_level"], player_level, mob["is_boss"])

    evaded = False
    blocked = False
    shield_absorbed = 0

    if duel.consume_guaranteed_evade(bot, player_id):
        evaded = True
        rolled = 0.0
        duel.consume_defense(bot, player_id)
    else:
        atk_abs = mob.get("atk_absolute")
        base_dmg = float(atk_abs) if atk_abs else mob["atk_percent"] * cap
        rolled = base_dmg * damage_multiplier
        if gap_result == "oneshot_player":
            rolled = hp_before + cap  # thừa đủ để hạ về 0 dù Khiên có hấp thụ bớt.
        else:
            rolled *= (1 + r.uniform(-DAMAGE_VARIANCE, DAMAGE_VARIANCE))
            soaked = duel.get_soaked_stacks(bot, player_id)
            if soaked > 0:
                rolled *= (1 + soaked * duel.SOAKED_DAMAGE_PER_STACK)

        defense = duel.consume_defense(bot, player_id)
        if defense is not None and rolled > 0:
            if defense["kind"] == "evade":
                blind = duel.consume_blind(bot, player_id)
                effective_chance = max(
                    0.0, duel.EVADE_DODGE_CHANCE - blind - vitals_warning.evade_penalty(bot, player_id)
                )
                # 🌀 MPKK (Kiếm Thuật Trung Cấp): tốc độ ×MPKK_SPEED_MULT khi đã thức tỉnh + cầm kiếm
                # + đủ mana. Chỉ ĐỌC (không trừ mana — mana trừ ở mỗi đòn đánh). Kẹp trần 100%.
                try:
                    effective_chance = min(1.0, effective_chance * eq.mpkk_speed_multiplier(bot, player_id))
                except Exception:
                    pass
                if r.random() < effective_chance:
                    evaded = True
                    rolled = 0.0
            elif defense["kind"] == "block":
                blocked = True
                rolled *= (1 - BLOCK_DAMAGE_REDUCTION)

    if rolled > 0:
        rolled, shield_absorbed = duel.consume_shield_amount(bot, player_id, rolled)

    # 🎒 ÁO GIÁP + KHIÊN (món đồ đang đeo) của người chơi — lớp giảm dame CUỐI CÙNG,
    # y hệt vị trí đã gắn ở core/personal_skill_duel.py::_resolve_incoming(), để leo
    # Tháp và PvP chịu đòn giống nhau.
    # ⚠️ Đòn one-shot (gap_result == "oneshot_player") CỐ Ý vẫn đi qua đây: Giáp/Khiên
    # có thể cứu được 1 mạng nếu chặn trúng — nhưng `rolled` đã được thổi lên
    # (hp_before + cap) nên kể cả giảm 80% vẫn thường đủ hạ về 0, đúng tinh thần
    # "chênh lệch sức mạnh quá lớn thì trang bị cũng khó cứu".
    gear_mit = eq.mitigate_incoming_damage(bot, player_id, max(0, round(rolled)), r)
    rolled = gear_mit["final_damage"]

    damage = max(0, round(rolled))
    if damage > 0:
        economy.admin_remove_hardcore_hp(bot, player_id, damage)
    hp_after = economy.get_hardcore_hp(bot, player_id)

    # 🔁 PHẢN ĐÒN (Counter Attack / Thủy Thần Lưu counter_stance) — y hệt chiều người<->người ở
    # core/personal_skill_duel.py::_resolve_incoming(): CHỈ tiêu thụ thế phản khi đòn quái thật sự
    # gây dame > 0 (né/chặn hết/Khiên nuốt hết thì thế phản vẫn còn cho lần bị trúng kế tiếp).
    # Quy đổi sang thang của Tháp qua mob_counter_damage(): lấy MAX giữa thang đòn người chơi (tầng thấp) và
    # thang % máu quái (tầng cao), kẹp trần 15% máu/lần; mặc định bỏ qua DEF (COUNTER_IGNORES_DEF), né tự nhiên không áp.
    counter_damage = 0
    if damage > 0:
        counter_value = duel.consume_counter(bot, player_id)
        # Đòn one-shot hạ người chơi về 0: không còn ai để phản (thế phản vẫn bị tiêu thụ).
        if counter_value > 0 and gap_result != "oneshot_player":
            counter_damage = mob_counter_damage(mob, damage, cap, counter_value)
            if counter_damage > 0:
                mob["hp"] = max(0, mob["hp"] - counter_damage)

    return {
        "damage": damage, "evaded": evaded, "blocked": blocked,
        "hp_before": hp_before, "hp_after": hp_after, "target_cap": cap,
        "shield_absorbed": shield_absorbed, "oneshot": gap_result == "oneshot_player",
        "counter_damage": counter_damage, "mob_hp_after_counter": mob["hp"],
        "gear_armor_reduced": gear_mit["armor_reduced"],
        "gear_shield_reduced": gear_mit["shield_reduced"],
        "gear_blocked": gear_mit["blocked"],
    }


# ---------------------------------------------------------------------------
# 🌹 SÁT THƯƠNG ĐỊA HÌNH (core/field_position.py::TerrainZone — gai Briar Rose,
# Sương Uế, hoặc hazard tương lai) — CỐ Ý tách RIÊNG khỏi resolve_monster_hit_on_player()
# ở trên: đây KHÔNG phải đòn của quái (không có "mob" tấn công) nên KHÔNG đi qua
# Block/Evade/Khiên/Giáp (địa hình không né/chặn được bằng phòng thủ chiến đấu —
# đúng tinh thần "bước vào là dính chắc chắn" của bản mô tả gốc). Nơi gọi
# (cogs/personal_skills.py::move_cmd(), nhánh BabelRun) tự kiểm
# ChannelMap.hazard_damage_percent_at()/hazard_instant_death_at() rồi gọi 1 trong 2
# hàm dưới đây SAU khi fp.resolve_move() đã cập nhật vị trí xong.
# ---------------------------------------------------------------------------
def apply_terrain_hazard_damage(bot, player_id: int, damage_percent_of_cap: float) -> dict:
    """1 tick sát thương địa hình THUẦN (đứng trong zone gai thường/Sương Uế mỗi lần
    `!move` dừng lại trong zone) — trừ THẲNG `damage_percent_of_cap` (% trần Sinh Mệnh
    Tuần, xem TerrainZone.damage_percent_per_turn) qua economy.admin_remove_hardcore_hp(),
    KHÔNG qua Block/Evade/Khiên/Giáp. Trả cùng 4 field cốt lõi với
    resolve_monster_hit_on_player() để Cog build embed nhất quán:
        {"damage", "hp_before", "hp_after", "target_cap"}"""
    cap = economy.hardcore_hp_cap(bot, player_id)
    hp_before = economy.get_hardcore_hp(bot, player_id)
    damage = max(0, round(damage_percent_of_cap * cap))
    if damage > 0:
        economy.admin_remove_hardcore_hp(bot, player_id, damage)
    hp_after = economy.get_hardcore_hp(bot, player_id)
    return {"damage": damage, "hp_before": hp_before, "hp_after": hp_after, "target_cap": cap}


def apply_terrain_instant_death(bot, player_id: int) -> dict:
    """Bước vào ô `TerrainZone.instant_death=True` (bụi gai rậm rạp) — hạ THẲNG Sinh
    Mệnh Tuần về 0 (trừ `hp_before + cap`, thừa đủ dù có Khiên/Giáp — mirror ĐÚNG cách
    resolve_monster_hit_on_player() xử lý `gap_result == "oneshot_player"`), KHÔNG qua
    bất kỳ lớp phòng thủ nào — đây là bẫy chết chắc, không phải 1 đòn có thể mitigate.
    Cùng hình dạng trả về với apply_terrain_hazard_damage() ở trên."""
    cap = economy.hardcore_hp_cap(bot, player_id)
    hp_before = economy.get_hardcore_hp(bot, player_id)
    damage = hp_before + cap
    economy.admin_remove_hardcore_hp(bot, player_id, damage)
    hp_after = economy.get_hardcore_hp(bot, player_id)
    return {"damage": damage, "hp_before": hp_before, "hp_after": hp_after, "target_cap": cap}


def mobs_counter_attack(bot, run: "BabelRun", player_id: int, player_level: int,
                         rng: "random.Random | None" = None) -> list[dict]:
    """Gọi NGAY SAU 1 đòn tấn công/kỹ năng THẬT của `player_id` trong `run` (bất kể
    trúng/né/hạ gục quái hay không) — cho MỌI quái CÒN SỐNG hiện `mob_can_attack()`
    đúng vị trí THẬT của `player_id` (`run.players_field`) tự động phản công NGAY,
    mỗi quái đủ tầm đúng 1 đòn/lần gọi (không phải "1 đòn/quái/turn thật" kiểu
    Action Slots — Babel không dùng core/action_slots.py, quái phản công MỖI LẦN
    người chơi ra đòn, đúng tinh thần "đứng gần quái là ăn đòn liên tục" ở
    BABEL_TOWER_DESIGN.md).

    KHÔNG tự gọi cho quái đã hạ gục TRONG CHÍNH đòn vừa rồi — nơi gọi (Cog) cần tự
    lọc `is_mob_alive(mob)` SAU khi trừ HP quái nếu muốn né trường hợp "vừa hạ gục
    liền bị nó phản đòn từ cõi chết" (thực ra hàm này đã tự kiểm is_mob_alive() bên
    dưới nên an toàn dù gọi ngay sau khi mob vừa rớt hp về 0 trong cùng lượt).

    Trả về list[dict], mỗi phần tử:
        {"mob_id": str, "mob_name": str, "result": dict}
    — "result" có hình dạng y hệt resolve_monster_hit_on_player() (Cog build embed
    y hệt cách build cho 1 đòn quái PvE đơn lẻ). Rỗng nếu `player_id` không có
    field_state trong `run.players_field` (không nên xảy ra) hoặc không quái nào
    đủ tầm ngay lúc gọi."""
    player_state = run.players_field.get(player_id)
    if player_state is None:
        return []
    events: list[dict] = []
    for mob_id, mob in run.mobs.items():
        if not is_mob_alive(mob):
            continue
        if mob.get("charmed_by") is not None:
            continue  # 🌙 quái đang bị Mê Hoặc chỉ nghe lệnh người điều khiển, không phản công ai.
        if not mob_can_attack(mob, player_state):
            continue
        # ❄️ Đóng Băng CỦA CHÍNH quái (dính đủ trần Ướt Sũng, hoặc bị Skill Thuỷ ép
        # Đóng Băng) — mất ĐÚNG 1 lượt phản công này, y hệt cách consume_frozen() chặn
        # 1 lượt tấn công của người chơi. "result": None -> nơi gọi (Cog) tự nhận diện
        # qua "frozen": True, KHÔNG được đọc result["..."] cho entry này.
        if consume_mob_frozen(mob):
            events.append({"mob_id": mob_id, "mob_name": mob["name"], "result": None, "frozen": True})
            continue
        result = resolve_monster_hit_on_player(bot, mob, player_id, player_level, rng)
        events.append({"mob_id": mob_id, "mob_name": mob["name"], "result": result, "frozen": False})
    return events


def resolve_player_hit_on_mob(mob: dict, base_percent: float, player_level: int,
                               rng: "random.Random | None" = None,
                               pierce_block: bool = False,
                               bot=None, attacker_id: "int | None" = None,
                               skill_data: dict | None = None,
                               true_damage: bool = False) -> dict:
    """1 đòn tấn công/kỹ năng THẬT của người chơi nhắm `mob` — trừ HP EPHEMERAL của
    quái (KHÔNG đụng economy). `base_percent` là % SỨC MẠNH đòn đó tính theo ĐÚNG công
    thức Đấu Ma Pháp (TIER_CONFIG["power"] của core/personal_skill_duel.py, đã cộng
    Thông Thạo/Focus nếu có — Cog tự tính XONG rồi mới truyền base_percent vào đây,
    module này KHÔNG tự đọc Mana/Thông Thạo của người chơi).

    🆕 `base_percent` NHÂN VỚI PLAYER_BASE_DAMAGE_UNIT (sát thương gốc tuyệt đối), KHÔNG còn
    nhân với `mob["max_hp"]` — máu quái là số tuyệt đối tăng theo tầng (mob_base_hp_at_floor()).

    LUÔN gọi `register_player_action()` cho quái này TRƯỚC khi return — mọi đòn tấn
    công dù trúng/né đều tính là "đã hành động", đúng quy ước mục 2.2 design doc.

    🎭 NÉ TỰ NHIÊN (`mob["evasion_chance"]`, VD Trait 2 "Time Phase" của Alice = 0.20,
    xem core/babel_boss_alice.py) — roll NGAY ĐẦU HÀM, trước cả kiểm tra oneshot: nếu
    né được, trả về ngay {"evaded": True, "damage": 0, ...}, KHÔNG trừ HP quái, KHÔNG
    proc Trường Phái/vũ khí gì cả (đòn coi như trượt hoàn toàn, không có gì để tác
    dụng lên). Mob không khai báo "evasion_chance" (mọi mob thường) -> mặc định 0.0,
    hành vi CŨ y hệt (không bao giờ né).

    🛡️ DEF (`mob["def_mitigation_percent"]`, MỚI, VD Alice = 249 DEF tuyệt đối ->
    ~19.9% giảm dmg, xem core/babel_boss_alice.py) — áp SAU CÙNG, sau khi đã cộng đủ
    % dmg gốc + Ướt Sũng + vũ khí + proc Trường Phái, ngay TRƯỚC khi trừ HP quái:
    `damage = round(damage * (1 - def_mitigation_percent))`, sàn tối thiểu 1 nếu đòn
    gốc > 0 (DEF không bao giờ đưa 1 đòn trúng về 0 — Alice vẫn phải chết được, chỉ
    "lì đòn" hơn). KHÔNG áp cho nhánh oneshot phía trên (power gap không liên quan
    DEF) hay nhánh né (đòn né không có damage để giảm). Mob không khai
    "def_mitigation_percent" (mọi mob thường) -> mặc định 0.0, hành vi CŨ y hệt
    (không giảm gì).

    💥 SÁT THƯƠNG CHUẨN (`true_damage=True`, MỚI) — bỏ qua HOÀN TOÀN bước DEF ở trên
    (`def_mitigation_percent`): đòn trừ đủ số sát thương đã tính (dmg gốc + Ướt Sũng + vũ
    khí + proc), không bị giảm %. Nơi gọi tự quyết đòn nào là "chuẩn" (hiện chỉ Katana Skill
    10 khi cầm Starforged Katana, xem data/weapon_skills.py::skill_deals_true_damage()).
    ⚠️ KHÔNG đổi gì ở nhánh Né tự nhiên (`evasion_chance`) — sát thương chuẩn nói về phần
    GIẢM sát thương, không phải khả năng trúng. Mặc định False -> hành vi CŨ y hệt."""
    r = rng or random
    evasion_chance = mob.get("evasion_chance", 0.0)
    if evasion_chance > 0 and r.random() < evasion_chance:
        return {
            "evaded": True, "damage": 0, "oneshot": False, "mob_hp_after": mob["hp"],
            "weapon_name": None, "weapon_crit": False, "weapon_multiplier": 1.0,
            "weapon_flat_bonus": 0, "atk_proc": None,
        }
    if compute_gap_multiplier(mob["power_level"], player_level, mob["is_boss"]) == "oneshot_mob":
        mob["hp"] = 0
        # 🔧 SỬA HIỂN THỊ (thread "dmg base +3542 mà skill ra 2086"): nhánh one-shot trước đây
        # trả THẲNG mob["max_hp"] làm "damage" — không hề tính sát thương thật của người chơi,
        # nên embed luôn hiện đúng số máu quái (2086) dù đòn mạnh gấp nhiều lần. Giờ TÍNH
        # thật (cùng công thức nhánh thường, chỉ để hiển thị, KHÔNG đổi kết quả one-shot —
        # quái vẫn chết, hp vẫn = 0) rồi trả max(max_hp, sát thương thật). Dùng Random riêng
        # để không xê dịch rng của đòn; lỗi gì cũng rơi về max_hp như cũ.
        shown = mob["max_hp"]
        try:
            _r2 = random.Random()
            _real = base_percent * PLAYER_BASE_DAMAGE_UNIT * (1 + _r2.uniform(-DAMAGE_VARIANCE, DAMAGE_VARIANCE))
            if bot is not None and attacker_id is not None:
                _real, _ = eq.apply_weapon_bonus(bot, attacker_id, _real, _r2, skill_data=skill_data)
            shown = max(shown, max(0, round(_real)))
        except Exception:
            pass
        return {"evaded": False, "damage": shown, "oneshot": True, "mob_hp_after": 0}

    # 🗡️ PROC TRƯỜNG PHÁI (MỚI) — xem data/weapons.py::ATK_PROC_EFFECTS. CHỈ áp cho
    # Đánh Thường (skill_data is None, đúng phạm vi PvP/Ma Nộm — !kynang lên quái
    # KHÔNG proc gì thêm ở đây). Quái KHÔNG có Thủ/Né/Mù/DoT như người chơi:
    #   - "stun_action" -> TÁI DÙNG set_mob_frozen() có sẵn (mob thật sự "hành động"
    #     qua phản công, nên mất 1 lượt phản công kế tiếp là tương đương hợp lý).
    #   - "dot"/"blind_debuff"/"pierce_block" -> quy đổi thành chip damage nhỏ (quái
    #     không có gì trong 3 thứ đó để phát huy tác dụng thật).
    #   - "chip_damage"/"execute_low_hp" -> áp ĐÚNG bản chất, không cần quy đổi.
    atk_proc_name = None
    pending_proc = None
    if bot is not None and attacker_id is not None and skill_data is None:
        proc = eq.roll_atk_proc(bot, attacker_id, r)
        if proc is not None:
            ptype = proc["type"]
            if ptype == "execute_low_hp":
                if mob["max_hp"] > 0 and (mob["hp"] / mob["max_hp"]) <= proc.get("threshold", 0.3):
                    base_percent *= (1 + proc.get("bonus", 0.0))
                    atk_proc_name = "execute_low_hp"
            else:
                atk_proc_name = ptype
                pending_proc = proc

    rolled = base_percent * PLAYER_BASE_DAMAGE_UNIT   # sát thương GỐC, KHÔNG phụ thuộc HP quái.
    rolled *= (1 + r.uniform(-DAMAGE_VARIANCE, DAMAGE_VARIANCE))
    # 🌊 Ướt Sũng CỦA CHÍNH quái — đối xứng ĐÚNG với chiều quái đánh người ở
    # resolve_monster_hit_on_player() (soaked của NGƯỜI làm đòn quái tới mạnh hơn) —
    # ở đây soaked của QUÁI làm đòn người chơi tới mạnh hơn, cùng 1 công thức
    # duel.SOAKED_DAMAGE_PER_STACK.
    soaked = mob_soaked_stacks(mob)
    if soaked > 0:
        rolled *= (1 + soaked * duel.SOAKED_DAMAGE_PER_STACK)

    # 🎒 VŨ KHÍ đang trang bị của người chơi — dmg cố định CỘNG THẲNG, CÙNG công thức
    # + luật chặn Phép/Kiếm Kỹ với Đấu Ma Pháp (core/equipment.py::apply_weapon_bonus()),
    # nên leo Tháp và PvP không lệch nhau. ⚠️ `bot`/`attacker_id` là THAM SỐ TUỲ CHỌN
    # (mặc định None) — mọi lời gọi CŨ (chỉ truyền mob/base_percent/player_level) vẫn
    # chạy y hệt bản trước, KHÔNG áp vũ khí, không lỗi. Cog truyền thêm 2 tham số này
    # thì mới có tác dụng.
    # `skill_data` — Cog truyền None khi đây là đòn Đánh Thường lên quái (MỌI vũ khí
    # đều cộng), hoặc truyền ĐÚNG dict Skill Thuỷ đang thi triển (PERSONAL_SKILLS[...])
    # khi đây là !kynang lên quái, để áp ĐÚNG luật chặn Phép/Kiếm Kỹ y hệt PvP/Ma Nộm
    # (core/duel_dummy.py). Cog CHƯA wire tham số này (mặc định None) vẫn AN TOÀN
    # 100%, chỉ là Skill Phép lên quái tạm thời vẫn được vũ khí thường cộng dmg như
    # đòn Đánh Thường cho tới khi Cog cập nhật truyền `skill_data` vào đây.
    weapon_info = None
    if bot is not None and attacker_id is not None:
        rolled, weapon_info = eq.apply_weapon_bonus(bot, attacker_id, rolled, r, skill_data=skill_data)

    damage = max(0, round(rolled))

    if pending_proc is not None and damage > 0:
        ptype = pending_proc["type"]
        if ptype == "stun_action":
            set_mob_frozen(mob)
        elif ptype == "chip_damage":
            damage += max(1, round(PLAYER_BASE_DAMAGE_UNIT * pending_proc.get("percent", 0.01)))
        else:  # "dot" / "blind_debuff" / "pierce_block" — quái không có gì để phát
            # huy 3 loại này thật, quy đổi thành 1 khoản chip damage nhỏ tương đương.
            from data.weapons import ATK_PROC_FALLBACK_CHIP_PERCENT
            damage += max(1, round(PLAYER_BASE_DAMAGE_UNIT * ATK_PROC_FALLBACK_CHIP_PERCENT))

    # 🛡️ DEF (MỚI) — giảm % sau cùng, sàn tối thiểu 1 nếu đòn gốc từng > 0 (xem
    # docstring hàm này mục "DEF").
    def_mitigation = mob.get("def_mitigation_percent", 0.0)
    if def_mitigation > 0 and damage > 0 and not true_damage:   # 💥 chuẩn: bỏ qua DEF.
        damage = max(1, round(damage * (1 - def_mitigation)))

    mob["hp"] = max(0, mob["hp"] - damage)

    # 🌵 MỚI — Trait "Thorns" (Briar Rose, core/babel_boss_briar_rose.py::THORNS_REFLECT_PERCENT)
    # và BẤT KỲ mob nào tương lai khai "reflect_percent" — phản NGƯỢC lại 1 phần sát
    # thương VỪA gây ra cho CHÍNH người vừa đánh trúng, trừ THẲNG vào Sinh Mệnh Tuần
    # (economy), KHÔNG qua Khiên/Giáp của họ (đúng tinh thần "gai đâm ngược lại", một
    # đòn phản trực tiếp chứ không phải 1 đòn tấn công thường bị mitigate lại lần 2).
    # CHỈ áp khi có `bot`+`attacker_id` thật (Cog tự truyền, xem docstring hàm này) —
    # lời gọi CŨ không truyền 2 tham số này (VD Ma Nộm nội bộ nào đó nếu có) vẫn AN
    # TOÀN 100%, không phản đòn, không lỗi.
    reflect_percent = mob.get("reflect_percent", 0.0)
    reflected_damage = 0
    if reflect_percent > 0 and damage > 0 and bot is not None and attacker_id is not None:
        reflected_damage = max(1, round(damage * reflect_percent))
        economy.admin_remove_hardcore_hp(bot, attacker_id, reflected_damage)

    # 🌊 Thủy Thần Lưu: Đánh Thường (skill_data is None) tự gài thế phản nền; skill vũ khí gài ở core/weapon_skills.py.
    counter_armed = 0.0
    if bot is not None and attacker_id is not None and skill_data is None:
        counter_armed = duel._arm_school_counter(bot, attacker_id, "attack")

    return {
        "evaded": False, "damage": damage, "oneshot": False, "mob_hp_after": mob["hp"],
        "counter_armed": counter_armed,
        "weapon_name": weapon_info["weapon_name"] if weapon_info else None,
        "weapon_crit": weapon_info["crit"] if weapon_info else False,
        "weapon_multiplier": weapon_info["multiplier"] if weapon_info else 1.0,
        "weapon_flat_bonus": weapon_info["flat_bonus"] if weapon_info else 0,
        "atk_proc": atk_proc_name,
        "def_mitigation_percent": 0.0 if true_damage else def_mitigation,
        "reflected_damage": reflected_damage,
        "true_damage": bool(true_damage),
    }


def mob_self_attack(mob: dict, rng: "random.Random | None" = None,
                    damage_mult: float = 1.0) -> dict:
    """1 đòn CHÍNH `mob` tự đánh vào bản thân nó — dùng cho hiệu ứng Quyến Rũ (Charm)
    khi nạn nhân là 1 quái Babel Tower. Quái (trừ vài loại roleplay hiếm như "Yêu Tinh
    Pháp Sư" mà bot HIỆN CHƯA có field riêng để phân biệt "biết phép hay không") không
    sở hữu Ma Pháp/Kỹ Năng thật để tự hại mình như người chơi -> bị ép quay ĐÚNG chỉ
    số Đánh Thường/ATK gốc của chính nó (`atk_percent`, CÙNG công thức nó dùng để đánh
    người — xem resolve_monster_hit_on_player()) vào CHÍNH nó, "cap" tham chiếu =
    `mob["max_hp"]` của chính nó thay vì trần Sinh Mệnh Tuần người chơi.

    KHÔNG áp Block/Evade/Khiên/Ướt Sũng/Đóng Băng (quái không có state phòng thủ đó
    trước 1 đòn bị ÉP, và tự đóng băng chính mình ngay lúc đang bị mê hoặc là vô lý),
    KHÔNG dùng compute_gap_multiplier() (one-shot chỉ có ý nghĩa khi so sánh sức mạnh
    với 1 BÊN KHÁC — ở đây mob tự đánh chính mình, không có "bên khác" nào để so).
    Trừ THẲNG vào `mob["hp"]`, kẹp sàn 0.

    `damage_mult` (mặc định 1.0 — lời gọi cũ không truyền vẫn y nguyên): hệ số nhân lên
    sát thương gốc. Cog Quyến Rũ truyền duel.CHARM_CONTROL_DAMAGE_BONUS_MULT để quái bị ép
    tự đánh MẠNH NGANG người chơi bị Mê Hoặc (execute_charm_command() cũng nhân hằng số này).

    Trả về {"damage": int, "mob_hp_after": int}."""
    r = rng or random
    # ATK TUYỆT ĐỐI (VD Alice 567) cùng thang với HP tuyệt đối của mob -> dùng thẳng, không nhân max_hp.
    atk_abs = mob.get("atk_absolute")
    rolled = float(atk_abs) if atk_abs else mob["atk_percent"] * mob["max_hp"]
    rolled *= (1 + r.uniform(-DAMAGE_VARIANCE, DAMAGE_VARIANCE))
    rolled *= damage_mult
    damage = max(0, round(rolled))
    mob["hp"] = max(0, mob["hp"] - damage)
    return {"damage": damage, "mob_hp_after": mob["hp"]}


# =================================================================
# 🌙 MÊ HOẶC LÊN QUÁI — mirror trạng thái Mê Hoặc của người chơi
# (core/personal_skill_duel.py::apply_charm()/execute_charm_command()).
#
# - Cast Quyến Rũ lên quái đang /babel_target -> apply_mob_charm(): gắn
#   mob["charmed_by"] = controller_id. KHÔNG gây sát thương lúc cast, KHÔNG tự hết theo
#   lượt; chỉ mất khi người điều khiển giải (clear_mob_charm), quái chết, hoặc hết lượt leo.
# - Quái bị mê KHÔNG phản công, KHÔNG tự tiến sát người chơi (xem mobs_counter_attack()/
#   advance_idle_mobs()). Người điều khiển ra lệnh qua chat thường (cog on_message).
# - Quái không có Ma Pháp/Skill -> mỗi lệnh = 1 đòn Đánh Thường/ATK gốc của nó
#   (mob_charm_strike()), nhân CHARM_CONTROL_DAMAGE_BONUS_MULT do cog truyền vào.
# - Boss (is_boss/is_final_boss/is_realtime_boss) KHÁNG Mê Hoặc: boss real-time có engine
#   riêng (core/babel_realtime_boss.py) nên không thể điều khiển ở đây.
# =================================================================
def mob_resists_charm(mob: dict) -> bool:
    return bool(mob.get("is_boss") or mob.get("is_final_boss") or mob.get("is_realtime_boss"))


def is_mob_charmed(mob: dict) -> bool:
    return mob.get("charmed_by") is not None


def get_mob_charm_controller(mob: dict) -> "int | None":
    return mob.get("charmed_by")


def apply_mob_charm(mob: dict, controller_id: int) -> None:
    """Gắn/GHI ĐÈ người điều khiển quái (giống apply_charm() của người chơi)."""
    mob["charmed_by"] = controller_id


def clear_mob_charm(mob: dict) -> None:
    mob["charmed_by"] = None


def charmed_mobs_of(run: "BabelRun", controller_id: int) -> list[tuple[str, dict]]:
    """[(mob_id, mob)] quái CÒN SỐNG đang bị `controller_id` điều khiển trong `run`."""
    return [
        (mid, m) for mid, m in run.mobs.items()
        if m.get("charmed_by") == controller_id and is_mob_alive(m)
    ]


def pick_charm_attack_target(run: "BabelRun", controller_id: int, charmed_mob_id: str,
                             rng: "random.Random | None" = None) -> "tuple[str, dict] | None":
    """Chọn quái để quái bị mê `charmed_mob_id` tấn công: ưu tiên quái `controller_id` đang
    /babel_target (nếu còn sống, không phải chính nó, không phải quái đồng minh cũng bị mê
    bởi người này); không có thì chọn NGẪU NHIÊN 1 quái sống khác. None nếu hết quái."""
    r = rng or random

    def _valid(mid: str, m: dict) -> bool:
        return mid != charmed_mob_id and is_mob_alive(m) and m.get("charmed_by") != controller_id

    picked = get_player_target_mob(run, controller_id)
    if picked is not None and _valid(*picked):
        return picked
    candidates = [(mid, m) for mid, m in run.mobs.items() if _valid(mid, m)]
    if not candidates:
        # AOE Nguyệt Vu Nữ có thể mê HẾT quái -> không còn quái "tự do" nào để đánh. Khi đó
        # cho các quái bị mê đánh lẫn nhau (bất kỳ quái sống khác), thay vì báo hết mục tiêu.
        candidates = [(mid, m) for mid, m in run.mobs.items()
                      if mid != charmed_mob_id and is_mob_alive(m)]
    return r.choice(candidates) if candidates else None


def charm_all_mobs(run: "BabelRun", controller_id: int, exclude_mob_id: "str | None" = None
                   ) -> tuple[list[tuple[str, dict]], list[tuple[str, dict]]]:
    """AOE Mê Hoặc (Nguyệt Vu Nữ): gắn Mê Hoặc lên MỌI quái CÒN SỐNG trong `run` (không giới hạn
    khoảng cách, giống AOE Mê Hoặc lên người chơi lấy cả map). Boss kháng -> bỏ qua.
    `exclude_mob_id` — quái chính đã được xử lý riêng, không tính lại.
    Trả (newly_charmed, resisted) — mỗi phần tử (mob_id, mob). Quái đã nghe lệnh người này
    từ trước không nằm trong newly_charmed."""
    newly, resisted = [], []
    for mid, m in run.mobs.items():
        if mid == exclude_mob_id or not is_mob_alive(m):
            continue
        if mob_resists_charm(m):
            resisted.append((mid, m))
            continue
        if get_mob_charm_controller(m) == controller_id:
            continue
        apply_mob_charm(m, controller_id)
        newly.append((mid, m))
    return newly, resisted


def mob_charm_strike(mob: dict, target_mob: dict, rng: "random.Random | None" = None,
                     damage_mult: float = 1.0) -> dict:
    """Quái bị mê `mob` bị ép đánh `target_mob` (có thể là chính nó = tự đánh) bằng đòn
    Đánh Thường/ATK gốc của nó, cùng công thức mob_self_attack(). Áp DEF % của mục tiêu nếu
    có. Trừ THẲNG vào hp mục tiêu, kẹp sàn 0. Trả {"damage", "target_hp_after", "is_self"}."""
    r = rng or random
    atk_abs = mob.get("atk_absolute")
    rolled = float(atk_abs) if atk_abs else mob["atk_percent"] * mob["max_hp"]
    rolled *= (1 + r.uniform(-DAMAGE_VARIANCE, DAMAGE_VARIANCE))
    rolled *= damage_mult
    damage = max(0, round(rolled))
    mitigation = target_mob.get("def_mitigation_percent", 0.0)
    if mitigation > 0 and damage > 0 and target_mob is not mob:
        damage = max(1, round(damage * (1 - mitigation)))
    target_mob["hp"] = max(0, target_mob["hp"] - damage)
    return {"damage": damage, "target_hp_after": target_mob["hp"], "is_self": target_mob is mob}


# =================================================================
# 🏛️ BABELRUN — vùng chứa 1 lượt leo tháp: tổ đội + bản đồ tầng + quái + vị trí từng
# người. THUẦN EPHEMERAL (sống trong bộ nhớ, KHÔNG persist qua core/storage.py — chỉ
# `highest_floor_cleared` ở mục "TIẾN TRÌNH LEO THÁP" bên dưới mới persist), 1 entry/
# kênh Discord — Cog (cogs/babel_party.py) tự lưu registry
# `bot.active_babel_runs[channel_id] = BabelRun(...)`, giống HỆT quy ước
# `bot.active_dungeons` của core/dungeon_battle.py + cogs/dungeon.py.
# =================================================================
BABEL_MAP_SIZE = 24              # bước — bản đồ vuông riêng cho MỖI lượt leo (KHÔNG
                                  # dùng chung ChannelMap của data/channel_maps.py, vì
                                  # đó là bản đồ Đấu Ma Pháp open-world, còn đây là 1
                                  # đấu trường riêng biệt/lượt leo — xem docstring đầu file).
NORMAL_ENCOUNTER_MOB_RANGE = (2, 4)   # số quái/tầng cho mốc KHÔNG phải boss/mid-boss.
_PLAYER_ORIGIN = (2, 2, 0)             # góc Tây-Nam bản đồ — cả team spawn quanh đây.
_BOSS_POSITION = (BABEL_MAP_SIZE - 3, BABEL_MAP_SIZE - 3, 0)  # góc đối diện — 1 boss/mốc.
_MOB_SPAWN_MIN_DIST = 12.0   # quái thường spawn CÁCH origin người chơi >= mức này —
_MOB_SPAWN_MAX_DIST = 18.0   # ngoài AGGRO_SIGHT_RANGE (10), buộc team phải chủ động
                              # tiến vào mới bị để ý, đúng tinh thần "khoảng cách thật".


class BabelRun:
    """1 lượt leo tháp đang diễn ra ở 1 kênh. `mobs` là dict[mob_id_cục_bộ, MobInstance]
    (mob_id dạng "m1", "m2"... CHỈ để tra nhanh/hiển thị số thứ tự ở /babel_status,
    /babel_target — KHÔNG phải mob_key trong data/babel_floors.py, 1 mob_key CÓ THỂ
    xuất hiện nhiều lần trong `mob_entries` nếu sau này mở rộng random trùng loại).
    `players` là dict[user_id, dict] lưu {"name", "target_mob_id"} — vị trí THẬT nằm
    RIÊNG ở `players_field` (dict[user_id, field_state] của core/field_position.py) để
    dùng thẳng được với mọi hàm distance_3d()/resolve_move() sẵn có, không phải bọc lại."""

    def __init__(self, floor: int, chan_map: ChannelMap, mobs: dict[str, dict],
                 party: list[dict], players_field: dict[int, dict]):
        self.floor = floor
        self.chan_map = chan_map
        self.mobs = mobs
        self.players: dict[int, dict] = {
            p["id"]: {"name": p["name"], "target_mob_id": None} for p in party
        }
        self.players_field = players_field
        self.started_at = time.time()

    def alive_mob_ids(self) -> list[str]:
        return [mid for mid, m in self.mobs.items() if is_mob_alive(m)]

    def is_cleared(self) -> bool:
        return not self.alive_mob_ids()

    def remove_player(self, user_id: int) -> None:
        """Rút 1 người khỏi lượt leo (`/babel_leave`, hoặc rời server/hết Sinh Mệnh
        Tuần) — xoá khỏi CẢ `players` LẪN `players_field` LẪN mọi `aggro_ids` quái đang
        để ý người đó, tránh quái tiếp tục "nhắm" 1 người không còn ở đây."""
        self.players.pop(user_id, None)
        self.players_field.pop(user_id, None)
        for mob in self.mobs.values():
            if user_id in mob["aggro_ids"]:
                mob["aggro_ids"].remove(user_id)
            if mob.get("current_target_id") == user_id:
                mob["current_target_id"] = None

    # =================================================================
    # 💾 PERSIST qua core/storage.py — lượt leo ĐANG DỞ DANG (đăng ký ở
    # bot.active_babel_runs, cogs/babel_party.py) TRƯỚC BẢN NÀY KHÔNG được lưu, nên
    # mỗi lần bot restart giữa lúc đang đánh 1 tầng là mất trắng tầng đang đánh dở
    # (phải /babel_start lại). Mốc tầng CAO NHẤT đã dọn sạch (bot.babel_progress, xem
    # get_highest_floor_cleared()/mark_floor_cleared()) là 1 state KHÁC, ĐÃ được lưu từ
    # trước — 2 khái niệm KHÔNG liên quan: mất `to_dict()` này chỉ mất đúng TRẬN đang
    # đánh dở, KHÔNG mất mốc tầng cao nhất đã lưu (đó là lý do "leo tới đâu, sau khi
    # dọn sạch, không bao giờ mất" nhưng "đánh dở 1 tầng mà restart giữa chừng thì mất
    # y hệt cách active_dungeons TỪNG bị trước khi core/dungeon_battle.py::DungeonRun
    # được thêm to_dict()/from_dict() — mirror ĐÚNG pattern đó ở đây).
    #
    # `chan_map` KHÔNG được lưu — nó hoàn toàn deterministic từ `floor` (3 dòng
    # ChannelMap(...) y hệt ở build_encounter(), không có zones/gates gì đặc biệt cho
    # Tháp Zenith), nên from_dict() tự dựng lại thay vì serialize cả object.
    # =================================================================
    def to_dict(self) -> dict:
        return {
            "floor": self.floor,
            "mobs": self.mobs,  # dict[str, dict] — đã JSON-safe sẵn (str/int/float/bool/list[int]/None).
            "players": {str(uid): p for uid, p in self.players.items()},
            "players_field": {str(uid): dict(fs) for uid, fs in self.players_field.items()},
            "started_at": self.started_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BabelRun":
        """Tái tạo 1 BabelRun ĐANG DỞ DANG — KHÔNG đi qua __init__() (vốn luôn tự spawn
        quái/party MỚI), tự dựng qua __new__() rồi gán lại đúng state đã lưu, giống hệt
        cách core/dungeon_battle.py::DungeonRun.from_dict() đang làm. Có thể raise nếu
        `data` thiếu "floor" — core/storage.py::load_state() tự bắt lỗi riêng cho TỪNG
        kênh, không để 1 phiên hỏng làm mất dữ liệu khác."""
        run = cls.__new__(cls)
        run.floor = data["floor"]
        run.mobs = data.get("mobs", {})
        # 🔧 Dựng lại gai/tường dây leo cho lượt leo Briar Rose đã lưu — trước đây map dựng lại
        # KHÔNG có zones nên sau restart bot mất sạch gai lẫn tường.
        _is_briar = any(
            isinstance(m, dict) and m.get("mob_key") == "briar_rose_grimlight"
            for m in run.mobs.values()
        )
        run.chan_map = ChannelMap(
            map_key=f"babel_floor_{run.floor}",
            display_name=f"🗼 Tầng {run.floor} — Tháp Thiên Đường Zenith",
            width=BABEL_MAP_SIZE, height=BABEL_MAP_SIZE,
            zones=_briar_rose_thorn_zones() if _is_briar else [],
        )
        run.players = {int(uid): p for uid, p in data.get("players", {}).items()}
        run.players_field = {int(uid): fs for uid, fs in data.get("players_field", {}).items()}
        run.started_at = data.get("started_at", time.time())
        return run


def _floor_encounter_pool(floor: int, region: dict) -> tuple[list[tuple[str, dict]], bool]:
    """Trả (list[(mob_key, template)] sẽ spawn cho `floor`, is_single_boss: bool) —
    is_single_boss=True cho final boss/boss vùng/boss giữ tầng/mid-boss (LUÔN đúng 1
    quái, spawn ở góc xa — xem _BOSS_POSITION), False cho mốc thường (2-4 quái, spawn
    rải rác NGOÀI tầm nhìn — xem NORMAL_ENCOUNTER_MOB_RANGE)."""
    if is_final_boss_floor(floor):
        return [("demon_lord_erin", region["final_boss"])], True
    if is_region_boss_floor(floor):
        pool = region.get("region_boss_pool") or {}
        return ([(k, pool[k]) for k in pool][:1] if pool else []), True
    if is_floor_guardian_floor(floor):
        pool = region.get("floor_guardians") or {}
        return ([(k, pool[k]) for k in pool][:1] if pool else []), True
    if is_mid_boss_floor(floor):
        pool = region.get("mid_bosses") or {}
        return ([(k, pool[k]) for k in pool][:1] if pool else []), True
    return [], False


def _pick_boss_entry(pool: dict, r: "random.Random") -> tuple[str, dict] | None:
    if not pool:
        return None
    key = r.choice(list(pool.keys()))
    return key, pool[key]


def _random_scatter_position(r: "random.Random", origin: tuple[int, int, int],
                              min_dist: float, max_dist: float, map_size: int) -> tuple[int, int, int]:
    """1 vị trí ngẫu nhiên trong bản đồ vuông `map_size`, cách `origin` trong khoảng
    [min_dist, max_dist] — thử tối đa 30 lần, KHÔNG tìm được thì rơi về góc xa nhất bản
    đồ (an toàn, không bao giờ raise/kẹt vòng lặp)."""
    for _ in range(30):
        x = r.randint(0, map_size - 1)
        y = r.randint(0, map_size - 1)
        d = ((x - origin[0]) ** 2 + (y - origin[1]) ** 2) ** 0.5
        if min_dist <= d <= max_dist:
            return (x, y, 0)
    return (map_size - 1, map_size - 1, 0)


# ---------------------------------------------------------------------------
# 🌹 MÊ CUNG GAI — Briar Rose (Tầng 100, Vùng I). Bản đồ Babel 24x24 (BABEL_MAP_SIZE),
# team spawn góc Tây-Nam (_PLAYER_ORIGIN = (2, 2)), boss đứng ở _BOSS_POSITION = (21, 21)
# giữa "khoảng trống phủ ánh sáng" 4x4 (x/y 20..23) góc Đông-Bắc.
#
# Boss này CHỈ đứng yên cast skill — độ khó nằm ở ĐỊA HÌNH. Cả bản đồ là 1 mê cung:
#   t  🥀 Gai thường  — vào được nhưng đau: THORN_DAMAGE_PERCENT_PER_TURN mỗi lượt + độc + khoá đánh.
#   s  🥀 Gai GIẢ — VẼ y hệt gai thường nhưng an toàn (không độc/khoá đánh/mất máu). Đây là lối sống
#      ẩn xuyên qua các bụi gai thường; người chơi phải tự dò, bản đồ KHÔNG đánh dấu.
#   #  🌿 Tường dây leo — hình vẽ là tường, nhưng CƠ CHẾ giống gai rậm: chạm vào là CHẾT NGAY
#      (KHÔNG chặn bước chân, không cản tầm đánh/kỹ năng).
#   X  🥀 Gai rậm rạp — BƯỚC VÀO LÀ CHẾT NGAY (lấp kín các phòng cụt & cả vùng quanh boss).
#   .  đất trống.
# Mê cung là 8x8 phòng (mỗi phòng 2x2, hành lang rộng 2 ô, tường dày 1 ô). Có ĐÚNG 1 đường
# từ spawn tới boss mà không dính gai rậm (~95 ô) VÀ không dính độc: khi đường sống băng qua bụi
# gai thường thì các ô của nó là gai GIẢ ('s') — nhìn giống hệt gai thường trên ảnh, đi vào không
# sao, còn ô gai thật ngay bên cạnh vẫn gây độc. Người chơi tự dò lối an toàn trong bụi gai.
# Khối phòng phía Đông-Bắc gần như bị lấp kín bằng gai rậm rạp (đường sống chỉ là 1 lối hẹp).
#
# ✏️ MUỐN SỬA BỐ CỤC: chỉ sửa _BR_LAYOUT bên dưới (hàng đầu là y=23, hàng cuối là y=0; mỗi
# ký tự là 1 ô, cột trái là x=0). Nếu sửa xong mà mất đường tới boss, verify_briar_rose_layout()
# sẽ ghi warning ngay lúc bot khởi động. Đổi độ đau của gai: THORN_DAMAGE_PERCENT_PER_TURN.
# ---------------------------------------------------------------------------
THORN_DAMAGE_PERCENT_PER_TURN = 0.04   # ⚠️ ước lượng — 4% Max HP/lượt đứng trong gai thường.

_BR_LAYOUT = (
    "####################....",  # y=23
    ".....ttt#XXXXX.XX.XX....",  # y=22
    ".....sss#XXXXX.XX.XX....",  # y=21
    "..####ts#..#..#XX#X#....",  # y=20
    ".....#ts#...XXXXX.XX#st#",  # y=19
    ".....#ts#...XXXXX.XX#st#",  # y=18
    "###..#ts####..#XX#..#st#",  # y=17
    ".....#tss..#XX.XXXXX#st#",  # y=16
    ".....#.....#XX.XXXXX#st#",  # y=15
    "..#######..####..#..#st#",  # y=14
    "...tt.tt#.....#XX.XX#..#",  # y=13
    "...tt.tt#.....#XX.XX#..#",  # y=12
    "..####..####..#######..#",  # y=11
    ".....#tt#XX...#........#",  # y=10
    ".....#tt#XX...#........#",  # y=9
    "###..#..####..#..####..#",  # y=8
    "..#..#...tt#..#.....#XX#",  # y=7
    ".........tt#..#.....#XX#",  # y=6
    ".......##..#..#..#..####",  # y=5
    "........#tt#..#XX#..ttt#",  # y=4
    "........#tt#..#XX#..sst#",  # y=3
    ".......##..#..#######st#",  # y=2
    "...........#.....ssssst#",  # y=1
    "...........#.....tttttt#",  # y=0
)


def _br_layout_rects(ch: str) -> list[tuple[int, int, int, int]]:
    """Gộp các ô ký tự `ch` của _BR_LAYOUT thành ít hình chữ nhật (x0, x1, y0, y1) INCLUSIVE
    nhất có thể (gộp theo hàng ngang rồi dán dọc) — mỗi hình = 1 TerrainZone."""
    n = len(_BR_LAYOUT)
    rects: list[tuple[int, int, int, int]] = []
    open_runs: dict[tuple[int, int], int] = {}      # (x0, x1) -> y bắt đầu của cột đang dán
    for y in range(n):
        row = _BR_LAYOUT[n - 1 - y]
        runs: set[tuple[int, int]] = set()
        x = 0
        while x < len(row):
            if row[x] == ch:
                x0 = x
                while x + 1 < len(row) and row[x + 1] == ch:
                    x += 1
                runs.add((x0, x))
            x += 1
        for key in [k for k in open_runs if k not in runs]:
            rects.append((key[0], key[1], open_runs.pop(key), y - 1))
        for key in runs:
            open_runs.setdefault(key, y)
    for (x0, x1), y0 in open_runs.items():
        rects.append((x0, x1, y0, n - 1))
    return rects


_BR_VINE_WALLS = tuple(_br_layout_rects("#"))
_BR_THORN_NORMAL = tuple(_br_layout_rects("t"))
_BR_THORN_DENSE = tuple(_br_layout_rects("X"))
_BR_THORN_FAKE = tuple(_br_layout_rects("s"))   # vẽ như gai thường, thực tế an toàn.


def verify_briar_rose_layout() -> dict:
    """Kiểm _BR_LAYOUT: BFS 4 hướng từ ô spawn tới ô boss chỉ qua ô '.' và gai giả 's' —
    tức KHÔNG qua tường/gai rậm/gai thường thật (đường sống phải hoàn toàn vô hại).
    Trả {"ok", "path_len", "thorn_steps", "dense_cells", "problems": [...]}."""
    problems: list[str] = []
    n = BABEL_MAP_SIZE
    if len(_BR_LAYOUT) != n or any(len(r) != n for r in _BR_LAYOUT):
        return {"ok": False, "path_len": None, "thorn_steps": None, "dense_cells": None,
                "problems": [f"_BR_LAYOUT phải đúng {n}x{n}"]}

    def cell(x: int, y: int) -> str:
        return _BR_LAYOUT[n - 1 - y][x]

    for x in range(0, 7):
        for y in range(0, 7):
            if cell(x, y) != ".":
                problems.append(f"ô spawn ({x},{y}) phải trống")
    for x in range(n - 4, n):
        for y in range(n - 4, n):
            if cell(x, y) != ".":
                problems.append(f"ô boss ({x},{y}) phải trống")
    start = (_PLAYER_ORIGIN[0], _PLAYER_ORIGIN[1])
    prev = {start: None}
    queue = [start]
    goal = None
    while queue:
        cur = queue.pop(0)
        if cur[0] >= n - 4 and cur[1] >= n - 4:
            goal = cur
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cur[0] + dx, cur[1] + dy
            if 0 <= nx < n and 0 <= ny < n and (nx, ny) not in prev and cell(nx, ny) in ".s":
                prev[(nx, ny)] = cur
                queue.append((nx, ny))
    path_len = thorn_steps = None
    if goal is None:
        problems.append("KHÔNG còn đường an toàn từ spawn tới boss (chỉ đi qua ô '.' và gai giả 's')")
    else:
        path = []
        c = goal
        while c is not None:
            path.append(c)
            c = prev[c]
        path_len = len(path) - 1
        thorn_steps = sum(1 for (x, y) in path if cell(x, y) == "s")   # số ô gai GIẢ trên đường sống
    return {"ok": not problems, "path_len": path_len, "thorn_steps": thorn_steps,
            "dense_cells": sum(r.count("X") for r in _BR_LAYOUT), "problems": problems}


_br_check = verify_briar_rose_layout()
if not _br_check["ok"]:
    import logging as _logging
    _logging.getLogger(__name__).warning("⚠️ Mê cung Briar Rose HỎNG: %s", _br_check["problems"])


def _briar_rose_thorn_zones() -> list["TerrainZone"]:
    wall = dict(depth=DEPTH_LAND, instant_death=True, vine_wall=True, label="🌿 Dây Leo")
    normal = dict(depth=DEPTH_LAND, damage_percent_per_turn=THORN_DAMAGE_PERCENT_PER_TURN,
                  poison=True, blocks_attack=True, label="🥀 Gai Briar Rose")
    dense = dict(depth=DEPTH_LAND, instant_death=True, label="🥀 Gai Rậm Rạp")
    # 🥀 Gai giả: KHÔNG có label (label sẽ lộ ô an toàn qua !vitri), không poison/damage/khoá đánh.
    fake = dict(depth=DEPTH_LAND, thorn_look=True)
    zones = []
    for kw, rects in ((wall, _BR_VINE_WALLS), (normal, _BR_THORN_NORMAL), (dense, _BR_THORN_DENSE), (fake, _BR_THORN_FAKE)):
        for x0, x1, y0, y1 in rects:
            zones.append(TerrainZone(x_range=(x0, x1), y_range=(y0, y1), **kw))
    return zones


def create_babel_run(bot, floor: int, party: list[dict],
                      rng: "random.Random | None" = None) -> "BabelRun | None":
    """Dựng 1 `BabelRun` MỚI cho `floor` — `party` là list[{"id", "name"}] (ĐÚNG hình
    dạng `party_info` mà cogs/dungeon.py::dungeon() đã build cho DungeonRun, tái dùng
    được luôn ở Cog mới). Trả None nếu `floor` không thuộc Vùng nào (data lỗi) hoặc
    pool quái của mốc đó rỗng (data thiếu, không nên xảy ra với babel_floors.py hợp lệ).

    `player_cap_reference` quy đổi HP quái (spawn_mob()) = TRUNG BÌNH trần Sinh Mệnh
    Tuần CẢ ĐỘI ngay lúc vào — cố định cho SUỐT lượt leo (không đổi giữa chừng dù ai đó
    tăng Level), khớp đúng docstring spawn_mob()."""
    region = get_region_for_floor(floor)
    if region is None or not party:
        return None
    r = rng or random

    # 🃏 GHI ĐÈ BOSS THEO ĐÚNG TẦNG — 2 NGUỒN override, CHECK TRƯỚC
    # _floor_encounter_pool()/is_mid_boss_floor()/is_region_boss_floor() để boss
    # real-time LUÔN LUÔN spawn đúng floor đó, KHÔNG bị random lẫn với pool thường
    # của Vùng:
    #   - "mid_boss_floor_overrides" (data/babel_floors.py, Vùng I tầng 50 = Alice).
    #   - "region_boss_floor_overrides" (MỚI — Vùng I tầng 100 = Briar Rose; tầng
    #     200 vẫn random Ogre/Gargoyle qua "region_boss_pool" như cũ, KHÔNG đụng gì
    #     — override chỉ khớp ĐÚNG floor có khai trong dict này).
    # Value luôn là 1 CHUỖI mob_key — template THẬT tra qua module boss tương ứng
    # (import TRỄ, tránh core/babel_tower.py phải kéo MỌI module boss cụ thể vào
    # top-level chỉ vì vài nhánh hiếm khi dùng tới).
    override_key = (region.get("mid_boss_floor_overrides") or {}).get(floor)
    if override_key is not None:
        from core.babel_boss_alice import get_realtime_mob_template
    else:
        override_key = (region.get("region_boss_floor_overrides") or {}).get(floor)
        if override_key is not None:
            from core.babel_boss_briar_rose import get_realtime_mob_template

    if override_key is not None:
        override_template = get_realtime_mob_template(override_key)
        entries = [(override_key, override_template)] if override_template is not None else []
        is_single_boss = True
        if not entries:
            return None
    else:
        entries, is_single_boss = _floor_encounter_pool(floor, region)
    if override_key is not None:
        pass  # đã chốt entries ở nhánh override phía trên — KHÔNG cho khối re-roll
              # bên dưới (dành cho pool đa lựa chọn) đè mất Alice bằng 1 mid-boss random khác.
    elif is_single_boss and not is_final_boss_floor(floor):
        # _floor_encounter_pool() chỉ trả phần tử ĐẦU TIÊN cố định của pool cho 3 loại
        # boss vùng/giữ tầng/mid-boss (final boss thì KHÔNG có pool, đã đúng sẵn) — cần
        # RANDOM THẬT trong pool đa lựa chọn, không lấy cố định 1 con -> roll lại ở đây.
        if is_region_boss_floor(floor):
            picked = _pick_boss_entry(region.get("region_boss_pool") or {}, r)
        elif is_floor_guardian_floor(floor):
            picked = _pick_boss_entry(region.get("floor_guardians") or {}, r)
        else:
            picked = _pick_boss_entry(region.get("mid_bosses") or {}, r)
        entries = [picked] if picked else []
    elif not is_single_boss:
        pool = region.get("mobs") or {}
        keys = list(pool.keys())
        count = min(len(keys), r.randint(*NORMAL_ENCOUNTER_MOB_RANGE))
        chosen = r.sample(keys, count) if keys else []
        entries = [(k, pool[k]) for k in chosen]

    if not entries:
        return None

    cap_values = [economy.hardcore_hp_cap(bot, p["id"]) for p in party]
    player_cap_reference = round(sum(cap_values) / len(cap_values)) if cap_values else 100

    chan_map = ChannelMap(
        map_key=f"babel_floor_{floor}",
        display_name=f"🗼 Tầng {floor} — Tháp Thiên Đường Zenith",
        width=BABEL_MAP_SIZE, height=BABEL_MAP_SIZE,
        # 🌹 GAI TĨNH Briar Rose — CHỈ áp dụng đúng tầng override_key == mob key của
        # cô ta ("briar_rose_grimlight"), KHÔNG đụng zones của mọi tầng khác (mặc định
        # rỗng như trước bản sửa này, xem _briar_rose_thorn_zones() bên dưới).
        zones=_briar_rose_thorn_zones() if override_key == "briar_rose_grimlight" else [],
    )

    players_field: dict[int, dict] = {}
    for i, p in enumerate(party):
        spawn = (_PLAYER_ORIGIN[0] + (i % 3), _PLAYER_ORIGIN[1] + (i // 3), 0)
        players_field[p["id"]] = new_field_state(spawn)

    mobs: dict[str, dict] = {}
    for idx, (mob_key, template) in enumerate(entries):
        position = _BOSS_POSITION if is_single_boss else _random_scatter_position(
            r, _PLAYER_ORIGIN, _MOB_SPAWN_MIN_DIST, _MOB_SPAWN_MAX_DIST, BABEL_MAP_SIZE,
        )
        mobs[f"m{idx + 1}"] = spawn_mob(mob_key, template, floor, position, player_cap_reference)

    return BabelRun(floor=floor, chan_map=chan_map, mobs=mobs, party=party, players_field=players_field)


def tick_run(run: "BabelRun") -> dict:
    """Gọi ở ĐẦU mỗi lần Cog xử lý 1 hành động THẬT trong `run` (attack/kynang/move/
    status — bất kỳ tương tác nào chạm tới lượt leo) — quét aggro cho MỌI quái còn
    sống (maybe_aggro()) + cho quái đứng yên quá IDLE_ADVANCE_SECONDS tự tiến sát
    (advance_idle_mobs()). Đủ để bắt kịp mốc 2 phút mà KHÔNG cần task loop riêng, giống
    triết lý core/hunger.py — gọi thưa vẫn ra đúng kết quả tại lần gọi kế tiếp.

    Trả về {"aggro_events": [...], "advance_events": [...]} — Cog tự quyết định có báo
    tin gì ra kênh hay không (rỗng nếu không có gì mới)."""
    alive = [m for m in run.mobs.values() if is_mob_alive(m)]
    aggro_events = []
    for mob in alive:
        newly = maybe_aggro(mob, run.players_field)
        if newly:
            aggro_events.append({"mob_key": mob["mob_key"], "mob_name": mob["name"], "target_ids": newly})
    advance_events = advance_idle_mobs(alive, run.players_field)
    return {"aggro_events": aggro_events, "advance_events": advance_events}


def set_player_target(run: "BabelRun", player_id: int, mob_id: str) -> bool:
    """Đặt `mob_id` (key trong `run.mobs`, VD "m1") làm mục tiêu ngắm hiện tại của
    `player_id` — dùng cho `/babel_target` VÀ để lệnh `/attack`/`/kynang` (bản patch
    sau, xem ghi chú ở cogs/babel_party.py) biết đánh đúng quái nào khi người chơi
    đang ở trong 1 BabelRun. Trả False (KHÔNG đổi gì) nếu `mob_id` không tồn tại hoặc
    quái đó đã chết — True nếu đặt thành công."""
    mob = run.mobs.get(mob_id)
    if mob is None or not is_mob_alive(mob) or player_id not in run.players:
        return False
    run.players[player_id]["target_mob_id"] = mob_id
    return True


def get_player_target_mob(run: "BabelRun", player_id: int) -> tuple[str, dict] | None:
    """(mob_id, mob dict) người chơi ĐANG ngắm — None nếu chưa từng `/babel_target`,
    hoặc quái đã ngắm vừa chết (KHÔNG tự đoán quái khác thay thế, để người chơi chủ
    động chọn lại, tránh lỡ tay đánh nhầm quái không định đánh)."""
    info = run.players.get(player_id)
    if info is None:
        return None
    mob_id = info.get("target_mob_id")
    if mob_id is None:
        return None
    mob = run.mobs.get(mob_id)
    if mob is None or not is_mob_alive(mob):
        return None
    return mob_id, mob


# =================================================================
# 🗼 TIẾN TRÌNH LEO THÁP — mốc tầng đã dọn, persist qua core/storage.py (state mới,
# xem BABEL_TOWER_DESIGN.md mục "Việc CẦN LÀM TIẾP" #4).
# =================================================================
def _get_progress_raw(bot, user_id: int) -> dict:
    if not hasattr(bot, "babel_progress"):
        bot.babel_progress = {}
    return bot.babel_progress.setdefault(user_id, {"highest_floor_cleared": 0})


def get_highest_floor_cleared(bot, user_id: int) -> int:
    return _get_progress_raw(bot, user_id)["highest_floor_cleared"]


def mark_floor_cleared(bot, user_id: int, floor: int) -> int:
    """Ghi nhận `floor` vừa dọn sạch — chỉ NÂNG mốc, không bao giờ lùi (dọn lại 1 tầng
    thấp hơn mốc cũ không hạ tiến trình). Trả về mốc cao nhất SAU khi cập nhật."""
    progress = _get_progress_raw(bot, user_id)
    progress["highest_floor_cleared"] = max(progress["highest_floor_cleared"], floor)
    return progress["highest_floor_cleared"]


def next_floor_to_enter(bot, user_id: int) -> int:
    """Tầng tiếp theo người chơi nên vào nếu bấm 'Tiếp Tục' — mốc đã dọn + 1, tối
    thiểu là 1 (người chơi hoàn toàn mới). Nếu đang có Khôi Phục Tiến Trình chưa hoàn
    tất (xem mục bên dưới) thì trả về TẦNG ĐƯỢC KHÔI PHỤC (VD 50) thay vì mốc thật."""
    active = get_active_restore_floor(bot, user_id)
    if active is not None:
        return active
    return get_highest_floor_cleared(bot, user_id) + 1


# =================================================================
# 🕰️ KHÔI PHỤC TIẾN TRÌNH TẦNG — item bán trong shop (giá cao), cho phép ĐÁNH LẠI 1 tầng đã
# vượt (VD tầng 50 — Alice) mà KHÔNG làm mất tiến trình hiện tại.
#
#   - Mốc `highest_floor_cleared` KHÔNG BAO GIỜ đổi vì item này (mark_floor_cleared() chỉ
#     nâng, không hạ) — bạn ở tầng 71 thì vẫn là tầng 71.
#   - Dùng item -> `restore_floor` = 50: `/babel_enter` (không chỉ định tầng) đưa bạn vào
#     tầng 50; các thứ khác (rơi đồ/nguyên liệu/tiến độ nhiệm vụ boss) chạy y hệt 1 lần dọn
#     bình thường ở cogs/babel_party.py.
#   - Dọn xong tầng đó -> `restore_floor` = None, next_floor_to_enter() lại trả về 71.
#   - Chết/Toàn diệt giữa chừng KHÔNG mất item: `restore_floor` giữ nguyên tới khi dọn được.
#
# Dữ liệu lưu CHUNG trong bot.babel_progress[user_id] (state đã persist qua core/storage.py):
#   "restore_floor": int | None
# ⚠️ `.get()` với mặc định để hồ sơ CŨ (chỉ có highest_floor_cleared) vẫn chạy bình thường.
#
# 🆕 BÁN QUA KHO VẬT TƯ — item Khôi Phục giờ mua/bán qua data/guild_supplies.py +
# core/guild_supplies.py (`/guildhall_mua` để mua, `/dung kho_vat_tu <item_key>` để
# dùng — cogs/babel_restore.py chỉ còn lệnh xem trạng thái, KHÔNG còn lệnh mua/dùng
# riêng). SỐ LƯỢNG đang có giờ nằm trong Túi Đồ (core/inventory.py, namespace
# `potion:<item_key>`), KHÔNG còn đếm ở "restore_tokens" trong bot.babel_progress nữa
# — `get_restore_tokens()`/`add_restore_tokens()`/`use_restore_token()` bên dưới GIỮ
# LẠI nguyên trạng chỉ để tương thích ngược (không còn chỗ nào gọi tới sau bản này),
# đường DÙNG chính giờ là `activate_restore_floor()` (gọi từ core/guild_supplies.py::
# use_supply_item()).
#
# 🆕 THỜI ĐIỂM TRỪ ITEM — activate_restore_floor() KHÔNG đụng gì tới Túi Đồ (module
# này PURE, không import inventory). core/guild_supplies.py::use_supply_item() giờ
# cũng KHÔNG còn trừ vật tư trước khi gọi hàm này nữa — vật tư CHỈ thật sự bị trừ SAU
# KHI người chơi DỌN SẠCH đúng tầng đang khôi phục, qua
# core/guild_supplies.py::consume_restore_item_on_floor_clear() (gọi từ
# cogs/babel_party.py ngay sau complete_restore() bên dưới trả True). Nghĩa là kích
# hoạt thất bại/Toàn Diệt/bỏ dở giữa chừng đều không mất gì vì chưa hề đụng tới Túi Đồ.
# =================================================================
RESTORE_FLOORS: dict[int, dict] = {
    # "price" ở đây giờ chỉ là CHÚ THÍCH/lịch sử — giá THẬT nằm ở
    # data/guild_supplies.py::GUILD_SUPPLIES["babel_restore_floor_50"]["price"]. Đổi
    # giá thì sửa bên guild_supplies (và sửa cả đây cho khỏi lệch nếu muốn tra nhanh).
    50: {"name": "🕰️ Đồng Hồ Quả Quýt Thỏ Trắng", "price": 1000},
    # 🆕 Tầng 100 (Briar Rose) — CÔNG DỤNG Y HỆT bản Tầng 50 ở trên (đánh lại Tầng 100
    # đã vượt mà không mất tiến trình hiện tại), chỉ khác tầng + giá. Entry THẬT sự cần
    # dùng được vẫn phải khai thêm bên data/guild_supplies.py::GUILD_SUPPLIES với key
    # "babel_restore_floor_100" (giá 2000, xem ghi chú ở đó) — thiếu bên đó thì
    # cogs/babel_restore.py::babel_restore() sẽ tự báo "⚠️ Tầng 100: Chưa có item
    # tương ứng trong Kho Vật Tư" (không sập lệnh, chỉ báo thiếu cấu hình).
    100: {"name": "🕰️ Đồng Hồ Quả Quýt Hoa Hồng", "price": 2000},
}


def get_restore_tokens(bot, user_id: int, floor: int) -> int:
    return _get_progress_raw(bot, user_id).get("restore_tokens", {}).get(str(floor), 0)


def add_restore_tokens(bot, user_id: int, floor: int, qty: int = 1) -> int:
    """Cộng `qty` item Khôi Phục cho `floor` — trả về số lượng MỚI."""
    progress = _get_progress_raw(bot, user_id)
    tokens = progress.setdefault("restore_tokens", {})
    tokens[str(floor)] = tokens.get(str(floor), 0) + qty
    return tokens[str(floor)]


def get_active_restore_floor(bot, user_id: int) -> "int | None":
    return _get_progress_raw(bot, user_id).get("restore_floor")


def use_restore_token(bot, user_id: int, floor: int) -> dict:
    """Dùng 1 item Khôi Phục cho `floor`. Trả về:
        {"ok": False, "reason": "invalid_floor"}                  — tầng không có item này.
        {"ok": False, "reason": "already_active", "floor": int}   — đang có 1 khôi phục chưa dọn.
        {"ok": False, "reason": "not_cleared_yet", "highest": int} — chưa vượt tầng đó (không cần).
        {"ok": False, "reason": "no_token"}                        — không có item.
        {"ok": True, "floor": int, "resume_floor": int}            — resume_floor = tầng sẽ quay về sau khi dọn xong."""
    if floor not in RESTORE_FLOORS:
        return {"ok": False, "reason": "invalid_floor"}
    progress = _get_progress_raw(bot, user_id)
    active = progress.get("restore_floor")
    if active is not None:
        return {"ok": False, "reason": "already_active", "floor": active}
    highest = progress["highest_floor_cleared"]
    if highest < floor:
        return {"ok": False, "reason": "not_cleared_yet", "highest": highest}
    tokens = progress.get("restore_tokens", {})
    if tokens.get(str(floor), 0) < 1:
        return {"ok": False, "reason": "no_token"}
    tokens[str(floor)] -= 1
    progress["restore_floor"] = floor
    return {"ok": True, "floor": floor, "resume_floor": highest + 1}


def activate_restore_floor(bot, user_id: int, floor: int) -> dict:
    """🆕 Đường KÍCH HOẠT chính (thay use_restore_token() cho luồng Kho Vật Tư) — gọi
    từ core/guild_supplies.py::use_supply_item(). KHÔNG đụng tới "restore_tokens" (hệ
    đếm CŨ, nay đã thay bằng Túi Đồ) và cũng KHÔNG đụng gì tới Túi Đồ — chỉ kiểm tra +
    set "restore_floor". 🆕 core/guild_supplies.py giờ KHÔNG trừ vật tư trước khi gọi
    hàm này nữa (trước đây có trừ rồi hoàn lại nếu fail) — vật tư chỉ thật sự bị trừ
    SAU khi dọn sạch tầng thành công (xem consume_restore_item_on_floor_clear()), nên
    hàm này trả ok=False cũng không cần lo hoàn lại gì.

    Trả về:
        {"ok": False, "reason": "invalid_floor"}                  — tầng không có item này.
        {"ok": False, "reason": "already_active", "floor": int}   — đang có 1 khôi phục chưa dọn.
        {"ok": False, "reason": "not_cleared_yet", "highest": int} — chưa vượt tầng đó (không cần).
        {"ok": True, "floor": int, "resume_floor": int}            — resume_floor = tầng sẽ quay về sau khi dọn xong."""
    if floor not in RESTORE_FLOORS:
        return {"ok": False, "reason": "invalid_floor"}
    progress = _get_progress_raw(bot, user_id)
    active = progress.get("restore_floor")
    if active is not None:
        return {"ok": False, "reason": "already_active", "floor": active}
    highest = progress["highest_floor_cleared"]
    if highest < floor:
        return {"ok": False, "reason": "not_cleared_yet", "highest": highest}
    progress["restore_floor"] = floor
    return {"ok": True, "floor": floor, "resume_floor": highest + 1}


def complete_restore(bot, user_id: int, floor: int) -> bool:
    """Gọi khi `user_id` vừa DỌN SẠCH `floor` — nếu đó đúng là tầng đang được khôi phục thì
    kết thúc khôi phục (tiến trình quay về mốc thật). Trả True nếu vừa kết thúc."""
    progress = _get_progress_raw(bot, user_id)
    if progress.get("restore_floor") == floor:
        progress["restore_floor"] = None
        return True
    return False


def check_floor_access(bot, user_id: int, floor: int) -> "str | None":
    """None nếu `user_id` ĐƯỢC vào `floor`; ngược lại trả 1 câu lý do. CHỈ áp cho các tầng
    có trong RESTORE_FLOORS (VD 50) — mọi tầng khác giữ NGUYÊN hành vi cũ (không chặn).
    Được vào khi: đúng tầng tiếp theo chưa dọn của bạn, HOẶC đang khôi phục đúng tầng này."""
    item = RESTORE_FLOORS.get(floor)
    if item is None:
        return None
    if get_active_restore_floor(bot, user_id) == floor:
        return None
    frontier = get_highest_floor_cleared(bot, user_id) + 1
    if floor == frontier:
        return None
    if floor < frontier:
        return (f"đã vượt Tầng {floor} rồi — muốn đánh lại cần dùng {item['name']} "
                "(mua ở Kho Vật Tư `/guildhall_mua`, dùng bằng `/dung`).")
    return f"chưa mở khoá Tầng {floor} — bạn mới tới Tầng {frontier}."


if __name__ == "__main__":
    # Demo tối giản: 1 quái cận chiến đứng yên 130s "giả lập" (ép last_action_at lùi
    # về quá khứ) trong lúc người chơi đứng cách 10 bước -> phải tự tiến 2 bước.
    mob = spawn_mob("goblin", {
        "name": "👺 Goblin (Yêu Tinh)", "movement": "melee",
        "hp_percent_of_cap": 0.35, "atk_percent": 0.05,
    }, floor=5, position=(10, 0, 0), player_cap_reference=100)
    mob["last_action_at"] -= IDLE_ADVANCE_SECONDS + 1
    mob["aggro_ids"] = [999]

    players_field = {999: new_field_state((0, 0, 0))}
    print("Trước:", mob["x"], mob["y"])
    events = advance_idle_mobs([mob], players_field)
    print("Sự kiện:", events)
    print("Sau:", mob["x"], mob["y"])