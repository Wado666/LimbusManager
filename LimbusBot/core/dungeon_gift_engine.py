"""core/dungeon_gift_engine.py

Engine THUẦN PYTHON (không import discord) áp dụng cơ chế TOÀN BỘ E.G.O Gift khai báo
trong data/dungeon_gifts_db.py (đối chiếu https://limbuscompany.wiki.gg/wiki/List_of_E.G.O_Gifts)
lên 1 phiên `DungeonRun` (core/dungeon_battle.py).

⚠️ BẢN GHI CHÚ QUAN TRỌNG (đọc trước khi sửa/thêm Gift mới):
Bot KHÔNG có các hệ cơ chế gốc của Limbus Company/Library of Ruina: không có Affinity
(7 tội), không có Coin Power/Clash Power/Charge/Poise(SP)/tốc độ hành động (Speed) theo
kiểu "ai nhanh ra đòn trước". Dungeon của bot giải quyết action ĐỒNG THỜI mỗi lượt, không
có khái niệm "lượt của ai trước". Vì vậy MỌI gift bên dưới là BẢN QUY ĐỔI (không phải
port 1:1) — quy đổi theo bảng tương đương:
    - "Tăng Sát Thương / dmg tiếp theo"  -> gain_power() (đã wire sẵn vào roll Skill kế
      tiếp qua consume_power_bonus(), xem core/status_effects.py + battle.py)
    - "Giảm Phòng Thủ / Giáp"            -> block_debuff_stacks (đã wire sẵn, giảm giá trị
      Block lần kế của mục tiêu, xem dungeon_battle.py dòng ~530/839/1689)
    - "+X% sát thương nhận vào"          -> apply_fragile() (đã wire sẵn vào fragile_multiplier())
    - "+tốc / hành động trước"            -> KHÔNG có hệ tương đương thật -> quy đổi thành
      gain_power() (lợi thế combat gần nhất bot có) — ghi rõ "(quy đổi tốc→Power)" ở từng
      chỗ dùng để không ai nhầm là tốc độ thật.
    - "Khiên chắn sát thương"             -> KHÔNG có hệ Khiên thật (không có hook chặn dmg
      trước khi trừ HP mà không sửa resolve_turn()) -> quy đổi thành hồi máu ngay lập tức
      tương đương, ghi rõ ở từng chỗ dùng.

⚠️ GIỚI HẠN THIẾT KẾ (giữ nguyên từ bản gốc): module này CHỦ Ý chỉ có 4 điểm nối (hook)
trong dungeon_battle.py — KHÔNG đụng vào bất kỳ nhánh tính damage nào trong resolve_turn().
    1. on_combat_start(run, logs)  — đầu mỗi Tầng (__init__ lần đầu + mỗi lần spawn Tầng mới).
    2. on_turn_start(run, logs)    — đầu mỗi lượt, TRƯỚC khi tick DOT.
    3. on_pre_action_reset(run, logs) — CUỐI resolve_turn(), SAU khi mọi sát thương/Clash/
       Stagger của lượt đã áp dụng xong, nhưng TRƯỚC khi player["action"] bị set về None.
       Đây là hook MỚI (bản cập nhật này) — bắt buộc phải có để đọc được player["action"]
       (skill vừa dùng, target, damage_type, dice...) vì action bị xoá sạch trước khi hook
       on_turn_end cũ kịp chạy. Enemy["action"] KHÔNG bị xoá ở đây nên vẫn đọc được nếu cần.
    4. on_turn_end(run, logs)      — SAU khi player["action"] đã reset + mọi cooldown/tick
       buff-debuff theo lượt đã chạy, NGAY TRƯỚC self.turn += 1.

📦 PATCH dungeon_battle.py (chỉ thêm ĐÚNG 1 dòng mới so với bản cũ — 3 dòng còn lại đã có
sẵn từ trước, xem lại nếu bot của bạn chưa từng gắn bản cũ):
    1. Cuối `DungeonRun.__init__()` (sau khi self._spawn_enemies()/custom_enemies gán
       xong self.enemies lần đầu):                    dungeon_gift_engine.on_combat_start(self)
    2. Trong nhánh `if cleared: ... self._spawn_enemies()`:
                                                        dungeon_gift_engine.on_combat_start(self, logs)
    3. Trong resolve_turn(), NGAY TRƯỚC vòng lặp tick DOT đầu lượt:
                                                        dungeon_gift_engine.on_turn_start(self, logs)
    4. 🆕 Trong resolve_turn(), NGAY SAU khối "💥 Check ngưỡng Choáng Toàn Cục" (dòng cuối
       cùng của khối đó, log "CHOÁNG TOÀN THÂN...") và NGAY TRƯỚC dòng
       `for p in self.players.values(): p["action"] = None` (tức TRƯỚC vòng lặp reset
       action/cooldown của player):
                                                        dungeon_gift_engine.on_pre_action_reset(self, logs)
    5. Trong resolve_turn(), NGAY SAU vòng lặp tick Fragile/Shin/Freeze của self.enemies
       (ngay trước dòng `self.turn += 1`):             dungeon_gift_engine.on_turn_end(self, logs)

`run` (tham số mọi hàm dưới đây) là 1 instance `DungeonRun`. Engine chỉ đọc/ghi qua
`run.players`, `run.enemies`, `run.floor`, `run.turn`, và tự quản lý state riêng của Gift
trong `run.gift_state` (dict, khởi tạo lười qua `_state()`).

⚠️ ĐỘ CHÍNH XÁC "TRÚNG SKILL": vì resolve_turn() không tách riêng rạch ròi "sát thương đã
thật sự áp dụng SAU Block/Clash/Evade" ra 1 field cố định, engine coi 1 Skill "trúng đích"
là bất kỳ `player["action"]["type"] == "skill"` có `target_id` trỏ tới 1 Quái còn tồn tại
trong run.enemies tại thời điểm on_pre_action_reset — KHÔNG phân biệt được trường hợp đòn
đó bị Clash thua/Evade/Block chặn hoàn toàn (hiếm khi xảy ra với Skill nhắm Quái AI, vì
Quái không né/thủ chủ động như PvP, chỉ có thể thua Clash). Đây là XẤP XỈ đã chấp nhận,
ghi rõ tại đây để không ai nhầm là chính xác 100%. `action["value"]` được dùng làm "lượng
sát thương của đòn" cho các ngưỡng dmg (VD "≥12 sát thương") — LÀ SỐ ĐÃ ROLL TRƯỚC MỌI
GIẢM TRỪ CỦA MỤC TIÊU (kháng/Fragile), không phải số cuối cùng trừ vào HP.
"""
import random

from data.dungeon_gifts_db import DUNGEON_GIFTS, gifts_by_rarity
from core.status_effects import (
    ensure_status, gain_burn, gain_bleed, gain_rupture, gain_tremor,
    gain_sink, gain_power, apply_fragile,
)
from core.damage_types import (
    DAMAGE_SLASH, DAMAGE_PIERCE, DAMAGE_BLUNT, normalize_damage_type,
    get_damage_type_for_action,
)

# Trọng số random khi Roll Dice ra 1 Gift ngẫu nhiên (không truyền rarity cụ thể) —
# common phổ biến nhất, legendary cực hiếm, khớp tinh thần bảng gốc Limbus.
RARITY_WEIGHTS: dict[str, int] = {"common": 55, "rare": 32, "epic": 11, "legendary": 2}

# Sanity tối đa (khớp guide.py: "-45 đến +45") — dùng cho gift "faith".
SANITY_MAX = 45


# ---------------------------------------------------------------
# STATE RIÊNG CỦA GIFT ENGINE — sống trong run.gift_state (lazy init).
# ---------------------------------------------------------------
def _state(run) -> dict:
    if not hasattr(run, "gift_state"):
        run.team_gifts = getattr(run, "team_gifts", [])
        run.gift_state = {}
    st = run.gift_state
    # setdefault từng key thay vì overwrite cả dict — an toàn khi save/load giữa chừng
    # (save_state.json có thể đã lưu gift_state cũ từ trước bản cập nhật này).
    st.setdefault("alive_enemy_ids", set())
    st.setdefault("alive_player_ids", set())
    st.setdefault("staggered_last_seen", set())          # Quái đang Choáng, check lần trước (melted_eyeball)
    st.setdefault("pending_power_next_turn", set())       # {uid,...} sẽ +Power ở on_turn_start kế tiếp
    st.setdefault("staggered_players_last_turn", set())   # {uid,...} vừa bị Stagger lượt trước (painkiller)
    st.setdefault("special_contract_used", False)         # 1 lần/trận
    st.setdefault("silver_key_used_floor", None)
    st.setdefault("rusty_coin_first_hit_done", False)     # rusty_commemorative_coin — 1 lần/trận
    st.setdefault("nda_carrier_uid", None)                # non_disclosure_agreement — người giữ buff
    st.setdefault("nda_stacks", 0)
    st.setdefault("nda_hp_snapshot", {})
    return st


def has_gift(run, gift_key: str) -> bool:
    return gift_key in getattr(run, "team_gifts", [])


# ---------------------------------------------------------------
# 🩸 DEVOTION — NGOẠI LỆ DUY NHẤT trong toàn bộ module này được phép chạm vào 1 nhánh
# STATUS APPLICATION (không phải nhánh tính sát thương) bên ngoài 4 hook chuẩn. Lý do:
# hiệu ứng thật của Devotion (limbuscompany.wiki.gg) là "Turn Start: Gift kích hoạt cho
# CẢ TRẬN khi có 5+ Identity sở hữu Skill gây Bleed; các Skill đó tăng Final Power/Coin
# Power khi gây Bleed" — bản chất là 1 HỆ SỐ NHÂN lên LƯỢNG BLEED ÁP LÊN MỤC TIÊU, không
# phải nhân lên sát thương trực tiếp, nên không có hook nào trong 4 hook chuẩn (đều chạy
# NGOÀI resolve_turn() hoặc SAU khi mọi status đã áp xong) có thể can thiệp đúng chỗ.
# Thay vì mở rộng "phạm vi được phép" của cả module, hàm dưới đây được gọi từ ĐÚNG 1 nơi
# duy nhất — dungeon_battle.py::_apply_status_kit_effect(), nhánh kind=="bleed", NGAY
# TRƯỚC lệnh gain_bleed() — xem PATCH ghi ở cuối docstring đầu file.
#
# ⚠️ QUY ĐỔI: DB (data/dungeon_gifts_db.py) mô tả Devotion là "gây Bleed gấp đôi qua
# Skill" (giản lược từ hiệu ứng thật, vốn phức tạp hơn — chỉ buff riêng 1 ally "nhanh
# nhất" + có phân biệt Plus/Minus Coin mà bot không có) — hàm này bám ĐÚNG mô tả DB:
# nhân đôi TOÀN BỘ lượng Bleed do Skill/on_attack của NGƯỜI CHƠI gây ra (không áp dụng
# cho Bleed do Quái gây lên người chơi), khi đã đạt điều kiện kích hoạt.
# ---------------------------------------------------------------
def devotion_bleed_multiplier(run) -> int:
    """Trả về 2 nếu Devotion đang active cho `run` (đã nhặt gift + đã đạt điều kiện
    5+ Identity trong team hiện tại sở hữu Skill/on_attack gây Bleed), ngược lại 1
    (không đổi gì — an toàn để LUÔN nhân thẳng `amt *= devotion_bleed_multiplier(run)`
    ở nơi gọi mà không cần if riêng).

    Điều kiện kích hoạt CHỈ được tính lại khi CHƯA active — một khi đã đủ 5 người, giữ
    active tới hết trận (khớp đúng "activates for the whole Encounter" của wiki), kể cả
    nếu sau đó có người đổi Id hoặc rời trận (Fixer khác nhảy vào thay AFK)."""
    if not has_gift(run, "devotion"):
        return 1
    state = _state(run)
    if not state.get("devotion_active"):
        from data.status_kit import STATUS_KIT
        bleed_ids: set[str] = set()
        for p in run.players.values():
            id_key = p.get("equip_key")
            if not id_key or id_key in bleed_ids:
                continue
            kit = STATUS_KIT.get(id_key)
            if not kit:
                continue
            has_bleed = any(
                eff.get("effect") == "bleed"
                for effects in kit.get("skills", {}).values()
                for eff in effects
            )
            if not has_bleed:
                has_bleed = any(
                    eff.get("effect") == "bleed"
                    for eff in kit.get("on_attack", [])
                )
            if has_bleed:
                bleed_ids.add(id_key)
        if len(bleed_ids) >= 5:
            state["devotion_active"] = True
    return 2 if state.get("devotion_active") else 1


def add_specific_gift(run, gift_key: str) -> bool:
    """Cấp THẲNG 1 Gift CỤ THỂ (KHÔNG random) cho CẢ ĐỘI — dùng bởi
    cogs/lcorp_ego_gift.py::`/lcorp_ego_gift_use` khi người chơi tự chọn 1 Gift đã MUA
    sẵn (nằm trong Kho Đồ riêng, xem core/inventory.py::EGO_GIFT_KEY_PREFIX) để kích
    hoạt vào ĐÚNG trận Dungeon/Apoc đang sống họ tham chiến.

    Trả về False (KHÔNG áp dụng gì, KHÔNG đụng run.team_gifts) nếu `gift_key` không tồn
    tại trong DUNGEON_GIFTS, HOẶC đội đã sở hữu sẵn Gift đó rồi (Gift KHÔNG trùng lặp
    trong 1 trận — giống hệt give_random_gift() bên dưới) — nơi gọi (Cog) tự quyết định
    có hoàn lại item vừa định tiêu hay không dựa theo giá trị trả về này.

    Tách riêng khỏi give_random_gift() để 2 nguồn cấp Gift (Roll Dice ngẫu nhiên từ Room
    Sự Kiện LẪN chọn tay từ Kho Đồ đã mua) DÙNG CHUNG đúng 1 logic áp dụng (append vào
    run.team_gifts + xử lý hiệu lực one-shot "piece_of_relationship"), tránh lệch nhau
    nếu sau này sửa 1 chỗ quên chỗ kia — give_random_gift() bên dưới giờ chỉ lo phần RNG
    rồi gọi thẳng hàm này."""
    if gift_key not in DUNGEON_GIFTS:
        return False
    if not hasattr(run, "team_gifts"):
        run.team_gifts = []
    if gift_key in run.team_gifts:
        return False
    run.team_gifts.append(gift_key)

    # Piece of Relationship - hieu luc "khi NHAN DUOC" (one-shot ngay luc nhan, KHONG
    # phai buff thuong truc) -> xu ly ngay tai day thay vi cho hook combat, vi Gift co
    # the duoc cap giua tran (Roll Dice o phong thuong, HOAC gio them ca tu kich hoat tu
    # Kho Do) chu khong chi dau Tang.
    if gift_key == "piece_of_relationship":
        for p in _alive_players(run):
            status = ensure_status(p)
            gain_power(status, 5)
            _heal_flat_percent(p, 0.20)
        run._pending_gift_logs = getattr(run, "_pending_gift_logs", [])
        run._pending_gift_logs.append(
            "\U0001F4DC **Piece of Relationship**: ca doi nhan ngay 1 dot buff lon (+5 Power, hoi 20% Max HP)!"
        )

    return True


def give_random_gift(run, rarity: str | None = None) -> str | None:
    """Roll 1 Gift ngẫu nhiên cho CẢ ĐỘI (dùng ở Roll Dice/phòng thưởng Dungeon).
    `rarity=None` -> random theo RARITY_WEIGHTS; chỉ định rarity -> random trong đúng
    tier đó. Trả về gift_key vừa cấp (None nếu hết Gift phù hợp hoặc đã có sẵn hết)."""
    if not hasattr(run, "team_gifts"):
        run.team_gifts = []
    if rarity is None:
        pool = list(RARITY_WEIGHTS.keys())
        weights = list(RARITY_WEIGHTS.values())
        rarity = random.choices(pool, weights=weights, k=1)[0]
    candidates = [k for k in gifts_by_rarity(rarity) if k not in run.team_gifts]
    if not candidates:
        return None
    picked = random.choice(candidates)
    add_specific_gift(run, picked)  # luon thanh cong - `picked` vua duoc loc chua co o tren.
    return picked


def _alive_players(run) -> list[dict]:
    return [p for p in run.players.values() if p.get("hp", 0) > 0]


def _alive_enemies(run) -> dict:
    return {eid: e for eid, e in run.enemies.items() if e.get("hp", 0) > 0}


def _heal_flat_percent(entity: dict, percent: float) -> int:
    """Hồi `percent` × Max HP (VD 0.15 = 15% Max HP)."""
    max_hp = entity.get("max_hp", 0)
    if max_hp <= 0 or entity.get("hp", 0) <= 0:
        return 0
    amount = max(0, int(max_hp * percent))
    before = entity["hp"]
    entity["hp"] = min(max_hp, entity["hp"] + amount)
    return entity["hp"] - before


def _heal_percent_missing(entity: dict, percent: float) -> int:
    """Hồi `percent` × (lượng HP ĐÃ MẤT) — khác _heal_flat_percent (hồi theo Max HP cố
    định) — dùng cho gift kiểu "hồi X% lượng HP đã mất" (VD phlebotomy_pack)."""
    max_hp = entity.get("max_hp", 0)
    hp = entity.get("hp", 0)
    if max_hp <= 0 or hp <= 0 or hp >= max_hp:
        return 0
    missing = max_hp - hp
    amount = max(0, int(missing * percent))
    before = hp
    entity["hp"] = min(max_hp, hp + amount)
    return entity["hp"] - before


def _lowest_hp_ratio_player(run) -> dict | None:
    alive = _alive_players(run)
    if not alive:
        return None
    return min(alive, key=lambda p: p["hp"] / max(1, p.get("max_hp", 1)))


def _flat_damage_enemy(e: dict, amount: int) -> int:
    if amount <= 0 or e.get("hp", 0) <= 0:
        return 0
    before = e["hp"]
    e["hp"] = max(0, e["hp"] - amount)
    return before - e["hp"]


def _count_skills_by_damage_type(identity, damage_type: str) -> int:
    """Đếm số Skill trong `identity.skill_list` mang ĐÚNG `damage_type` (Slash/Pierce/
    Blunt) — dùng cho gift kiểu "sở hữu từ N Skill hệ X" (carpenters_nail, overused_
    whetstone, temporal_bridle...)."""
    if identity is None or not getattr(identity, "skill_list", None):
        return 0
    count = 0
    for sk in identity.skill_list:
        dt = normalize_damage_type(getattr(sk, "damage_type", DAMAGE_SLASH))
        if dt == damage_type:
            count += 1
    return count


# =================================================================
# HOOK 1 — COMBAT START (đầu mỗi Tầng)
# =================================================================
def on_combat_start(run, logs: list | None = None) -> None:
    st = _state(run)
    logs = logs if logs is not None else []

    # Đẩy nốt log "khi nhặt Gift" (piece_of_relationship) nếu có, tích luỹ từ lúc
    # give_random_gift() được gọi giữa trận trước (Roll Dice) mà chưa có `logs` sẵn.
    pending = getattr(run, "_pending_gift_logs", None)
    if pending:
        logs.extend(pending)
        run._pending_gift_logs = []

    # Reset cờ chỉ có hiệu lực TRONG 1 Tầng (không phải cả trận).
    st["alive_enemy_ids"] = set(_alive_enemies(run).keys())
    st["alive_player_ids"] = {uid for uid, p in run.players.items() if p.get("hp", 0) > 0}
    st["staggered_last_seen"] = set()
    st["pending_power_next_turn"] = set()
    st["staggered_players_last_turn"] = set()
    is_boss_floor = (run.floor % 5 == 0) and not getattr(run, "is_apoc_encounter", False)

    # --- COMMON ---------------------------------------------------
    if has_gift(run, "ashes_to_ashes"):
        enemies = list(_alive_enemies(run).values())
        if enemies and all(ensure_status(e).get("burn", 0) > 0 for e in enemies):
            for e in enemies:
                gain_burn(ensure_status(e), 2)
            logs.append("🔥 **Ashes to Ashes**: toàn bộ Quái đã dính Bỏng, cộng thêm 2 Burn cho tất cả!")

    if has_gift(run, "prejudice"):
        lowest = _lowest_hp_ratio_player(run)
        if lowest is not None:
            healed = _heal_flat_percent(lowest, 0.15)
            if healed > 0:
                logs.append(f"🕸️ **Prejudice**: {lowest['name']} (ít HP nhất đội) hồi ngay {healed} HP!")

    if has_gift(run, "arrested_hymn"):
        enemies = list(_alive_enemies(run).values())
        if enemies and all(ensure_status(e).get("bleed", 0) > 0 for e in enemies):
            for p in _alive_players(run):
                gain_power(ensure_status(p), 1)
            logs.append("🩸 **Arrested Hymn**: toàn bộ Quái đang Chảy Máu, cả đội +1 Power (quy đổi tốc→Power)!")

    # --- EPIC -------------------------------------------------------
    if has_gift(run, "homeward"):
        healed_any = False
        for p in _alive_players(run):
            if _heal_flat_percent(p, 0.12) > 0:
                healed_any = True
        if healed_any:
            logs.append("🏠 **Homeward**: cả đội hồi ngay 12% Max HP đầu Tầng!")

    if has_gift(run, "carmilla") and not is_boss_floor:
        enemies = list(_alive_enemies(run).values())
        if enemies:
            for e in enemies:
                dmg = max(1, int(e.get("max_hp", 0) * 0.20))
                _flat_damage_enemy(e, dmg)
            logs.append("🌹 **Carmilla**: toàn bộ Quái (không phải Boss) mất ngay 20% Max HP hiện có!")

    if has_gift(run, "illusory_hunt") and is_boss_floor:
        for p in _alive_players(run):
            gain_power(ensure_status(p), 2)
        if _alive_players(run):
            logs.append("🎯 **Illusory Hunt**: đầu trận Boss, cả đội +2 Power lượt đầu tiên!")

    if has_gift(run, "broken_compass"):
        enemies = list(_alive_enemies(run).values())
        if enemies:
            total_sink = 4 + len(enemies)
            for _ in range(total_sink):
                target = random.choice(enemies)
                gain_sink(ensure_status(target), 1)
            logs.append(f"🧭 **Broken Compass**: rải tổng {total_sink} Sink ngẫu nhiên lên toàn bộ Quái!")

    # --- LEGENDARY ----------------------------------------------------
    if has_gift(run, "lunar_memory"):
        # ⚠️ QUY ĐỔI: bản gốc "đổi kháng về mức yếu nhất -> nhận x2 dmg 2 lượt" cần sửa
        # thẳng công thức tính kháng (_resist_mult trong dungeon_battle.py) — module này
        # không được phép đụng vào đó. Quy đổi thành Fragile 2 lượt (+10% dmg nhận từ
        # Attack/Skill, đã wire sẵn) — YẾU HƠN hiệu ứng gốc, ghi rõ để không nhầm là x2 thật.
        enemies = list(_alive_enemies(run).values())
        for e in enemies:
            apply_fragile(ensure_status(e), turns=2)
        if enemies:
            logs.append(
                "🌙 **Lunar Memory**: toàn bộ Quái dính Dễ Vỡ (Fragile) 2 lượt (quy đổi yếu hơn "
                "hiệu ứng x2 dmg gốc, do engine không sửa được công thức kháng cự trực tiếp)!"
            )

    for key, dmg_type, label in (
        ("broken_greatsword", DAMAGE_SLASH, "⚔️ **Broken Greatsword**"),
        ("punctured_memory", DAMAGE_PIERCE, "🏹 **Punctured Memory**"),
        ("crushed_memory", DAMAGE_BLUNT, "🔨 **Crushed Memory**"),
    ):
        if has_gift(run, key):
            count = sum(
                1 for p in _alive_players(run)
                if _count_skills_by_damage_type(p.get("identity"), dmg_type) > 0
            )
            bonus = min(3, count)
            if bonus > 0:
                for p in _alive_players(run):
                    gain_power(ensure_status(p), bonus)
                logs.append(f"{label}: cả đội +{bonus} Power đầu Tầng (theo số người dùng Skill hệ này)!")

    if has_gift(run, "non_disclosure_agreement"):
        st["nda_carrier_uid"] = None
        st["nda_stacks"] = 0

    _apply_dynamic_gift_rules(run, "on_combat_start", logs)


def _apply_dynamic_gift_rules(run, hook_name: str, logs: list) -> None:
    """Thực thi các Gift Rule được cấu hình trực quan hoặc biên dịch từ LimbusManager."""
    try:
        from core import synced_compiler
        rules = getattr(synced_compiler, "CUSTOM_GIFT_RULES", None) or {}
    except Exception:
        return
    if not rules:
        return

    for gift_key in getattr(run, "team_gifts", []):
        rule = rules.get(gift_key)
        if not isinstance(rule, dict) or rule.get("hook") != hook_name:
            continue
        action = str(rule.get("action") or "").strip().lower()
        amt = max(1, int(rule.get("amount", 1) or 1))
        meta = DUNGEON_GIFTS.get(gift_key, {})
        gift_title = meta.get("name", gift_key)
        custom_log = str(rule.get("log_message") or "").strip()

        if action == "power_all":
            players = _alive_players(run)
            for p in players:
                gain_power(ensure_status(p), amt)
            if players:
                logs.append(custom_log or f"{gift_title}: cả đội +{amt} Power!")
        elif action == "heal_all_pct":
            players = _alive_players(run)
            total_healed = sum(_heal_flat_percent(p, min(100, amt) / 100.0) for p in players)
            if total_healed > 0:
                logs.append(custom_log or f"{gift_title}: cả đội hồi {amt}% Max HP!")
        elif action == "burn_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                gain_burn(ensure_status(e), amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: toàn bộ Quái +{amt} Burn!")
        elif action == "bleed_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                gain_bleed(ensure_status(e), amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: toàn bộ Quái +{amt} Bleed!")
        elif action == "rupture_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                gain_rupture(ensure_status(e), amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: toàn bộ Quái +{amt} Rupture!")
        elif action == "tremor_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                gain_tremor(ensure_status(e), amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: toàn bộ Quái +{amt} Tremor!")
        elif action == "sink_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                gain_sink(ensure_status(e), amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: toàn bộ Quái +{amt} Sink!")
        elif action == "fragile_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                apply_fragile(ensure_status(e), turns=amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: toàn bộ Quái Dễ Vỡ {amt} lượt!")
        elif action == "flat_dmg_all_enemies":
            enemies = list(_alive_enemies(run).values())
            for e in enemies:
                _flat_damage_enemy(e, amt)
            if enemies:
                logs.append(custom_log or f"{gift_title}: gây {amt} sát thương cố định lên toàn bộ Quái!")


# =================================================================
# HOOK 2 — TURN START (TRƯỚC khi tick DOT mỗi lượt)
# =================================================================
def on_turn_start(run, logs: list) -> None:
    st = _state(run)

    # 🦋 Moth Perversion / 🥊 Today's Expression — người vừa hạ Quái bằng Skill lượt
    # trước nhận Power đầu lượt này (đánh dấu ở on_pre_action_reset lượt trước).
    if st["pending_power_next_turn"]:
        for uid in list(st["pending_power_next_turn"]):
            p = run.players.get(uid)
            if p is not None and p.get("hp", 0) > 0:
                gain_power(ensure_status(p), 1)
                logs.append(f"🦋 **Moth Perversion / Today's Expression**: {p['name']} +1 Power vì vừa hạ gục Quái!")
        st["pending_power_next_turn"] = set()

    # 💊 Painkiller — người vừa gượng dậy sau Choáng LƯỢT TRƯỚC hồi 12.5% Max HP đầu
    # lượt này (đánh dấu ở on_pre_action_reset lượt trước qua p["action"]["type"]=="staggered").
    if has_gift(run, "painkiller") and st["staggered_players_last_turn"]:
        for uid in list(st["staggered_players_last_turn"]):
            p = run.players.get(uid)
            if p is not None and p.get("hp", 0) > 0:
                healed = _heal_flat_percent(p, 0.125)
                if healed > 0:
                    logs.append(f"💊 **Painkiller**: {p['name']} gượng dậy sau Choáng, hồi {healed} HP!")
        st["staggered_players_last_turn"] = set()

    if has_gift(run, "crown_of_roses"):
        enemies = list(_alive_enemies(run).values())
        if enemies:
            target = random.choice(enemies)
            gain_rupture(ensure_status(target), 4)
            logs.append(f"🌹 **Crown of Roses**: {target['name']} +4 Rupture đầu lượt!")

    if has_gift(run, "voodoo_doll"):
        enemies = list(_alive_enemies(run).values())
        for e in enemies:
            dmg = _flat_damage_enemy(e, 3)
            if e.get("hp", 0) > 0 and e.get("max_hp", 0) > 0 and e["hp"] / e["max_hp"] <= 0.33:
                # Quy đổi "giảm nhẹ ATK" -> block_debuff_stacks (chỉ có tác dụng nếu Quái
                # đó có lượt Block, nhưng đây là quy đổi gần nhất bot có cho "suy yếu tạm").
                e["block_debuff_stacks"] = e.get("block_debuff_stacks", 0) + 1
        if enemies:
            logs.append("🪆 **Voodoo Doll**: toàn bộ Quái chịu 3 sát thương cố định đầu lượt!")

    if has_gift(run, "bloody_gadget"):
        candidates = _alive_players(run)
        if candidates:
            chosen = random.choice(candidates)
            gain_power(ensure_status(chosen), 1)
            logs.append(f"🎲 **Bloody Gadget**: {chosen['name']} +1 Power ngẫu nhiên đầu lượt!")

    if has_gift(run, "blue_zippo_lighter"):
        for p in _alive_players(run):
            gain_power(ensure_status(p), 1)
        if _alive_players(run):
            logs.append("🔥 **Blue Zippo Lighter**: cả đội +1 Power đầu lượt!")

    # 🩹 Carpenter's Nail — passive: sở hữu ≥2 Skill Pierce -> +Power Pierce đầu lượt.
    if has_gift(run, "carpenters_nail"):
        for p in _alive_players(run):
            if _count_skills_by_damage_type(p.get("identity"), DAMAGE_PIERCE) >= 2:
                gain_power(ensure_status(p), 1)
                logs.append(f"🔩 **Carpenter's Nail**: {p['name']} +1 Power (≥2 Skill Pierce)!")

    # ⏳ Temporal Bridle — passive: sở hữu Skill Blunt -> +Power (≥2 Skill Blunt +Power lớn hơn).
    if has_gift(run, "temporal_bridle"):
        for p in _alive_players(run):
            blunt_count = _count_skills_by_damage_type(p.get("identity"), DAMAGE_BLUNT)
            if blunt_count >= 2:
                gain_power(ensure_status(p), 2)
                logs.append(f"⏳ **Temporal Bridle**: {p['name']} +2 Power (≥2 Skill Blunt)!")
            elif blunt_count == 1:
                gain_power(ensure_status(p), 1)
                logs.append(f"⏳ **Temporal Bridle**: {p['name']} +1 Power (có Skill Blunt)!")

    # 🩸 White Gossypium — đầu lượt: gột Choáng toàn bộ Quái đang Choáng, gây Bleed lớn
    # theo đúng cấp Choáng vừa gột (dùng stagger_turns hiện có làm "cấp Choáng").
    if has_gift(run, "white_gossypium"):
        for e in _alive_enemies(run).values():
            lvl = e.get("stagger_turns", 0)
            if lvl > 0:
                e["stagger_turns"] = 0
                gain_bleed(ensure_status(e), lvl * 6)
                logs.append(f"🌾 **White Gossypium**: gột Choáng {e['name']}, gây {lvl * 6} Bleed!")

    _apply_dynamic_gift_rules(run, "on_turn_start", logs)


# =================================================================
# HOOK 3 — PRE ACTION RESET (SAU khi mọi sát thương/Clash/Stagger của lượt đã áp dụng
# xong, TRƯỚC khi player["action"] bị xoá) — nơi DUY NHẤT đọc được player["action"] để
# biết ai vừa dùng Skill gì, nhắm Quái nào, damage_type gì.
# =================================================================
def on_pre_action_reset(run, logs: list) -> None:
    st = _state(run)
    prev_alive_enemies = st.get("alive_enemy_ids", set())

    phlebotomy_used = set()  # tối đa 1 lần/người/lượt

    for uid, p in run.players.items():
        act = p.get("action")
        if p.get("hp", 0) <= 0 or not act:
            continue

        # 🎭 Painkiller — ghi nhận người VỪA bị Stagger lượt này (để hồi máu ở
        # on_turn_start lượt SAU).
        if act.get("type") == "staggered":
            st["staggered_players_last_turn"].add(uid)

        if act.get("type") != "skill":
            continue

        target_id = act.get("target_id")
        target = run.enemies.get(target_id)
        if target is None:
            continue  # Skill không nhắm Quái (VD friendly-fire lúc Ăn Mòn) -> Gift hệ "trúng Quái" bỏ qua.

        identity_key = p.get("equip_key")
        dmg_type = get_damage_type_for_action(identity_key, act)
        dmg_value = act.get("value", 0) or 0
        dice = act.get("dice", 1) or 1
        just_killed = (target_id in prev_alive_enemies) and target.get("hp", 0) <= 0
        target_was_staggered = target.get("stagger_turns", 0) > 0

        status_p = ensure_status(p)
        status_t = ensure_status(target)

        # --- COMMON ---------------------------------------------------
        if has_gift(run, "moth_perversion") and just_killed:
            st["pending_power_next_turn"].add(uid)
            logs.append(f"🦋 **Moth Perversion**: {p['name']} vừa hạ gục {target.get('name','Quái')} bằng Skill!")

        if has_gift(run, "phlebotomy_pack") and uid not in phlebotomy_used and target.get("hp", 0) >= 0:
            healed = _heal_percent_missing(p, 0.125)
            if healed > 0:
                phlebotomy_used.add(uid)
                logs.append(f"🩹 **Phlebotomy Pack**: {p['name']} hồi {healed} HP vì vừa trúng Skill!")

        if has_gift(run, "talisman_bundle") and dmg_value >= 12:
            add = 4 if dmg_type == DAMAGE_SLASH else 2
            gain_rupture(status_t, add)
            logs.append(f"🎗️ **Talisman Bundle**: {target['name']} +{add} Rupture (đòn ≥12 dmg)!")

        if has_gift(run, "green_spirit") and not target_was_staggered:
            enemies = list(_alive_enemies(run).values())
            if enemies:
                for _ in range(4):
                    t2 = random.choice(enemies)
                    gain_tremor(ensure_status(t2), 1)
                logs.append("🐸 **Green Spirit**: rải 4 Tremor ngẫu nhiên lên toàn bộ Quái!")

        if has_gift(run, "sticky_muck") and dmg_type == DAMAGE_PIERCE:
            target["block_debuff_stacks"] = target.get("block_debuff_stacks", 0) + 2
            logs.append(f"🟢 **Sticky Muck**: {target['name']} +2 Giảm Phòng Thủ (đòn Pierce)!")

        if has_gift(run, "tangled_bundle") and status_t.get("bleed", 0) > 0:
            bonus = max(1, round(dmg_value * 0.125))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🩸 **Tangled Bundle**: +{bonus} sát thương lên {target['name']} (đang Bleed)!")

        if has_gift(run, "eldtree_snare") and status_t.get("sink", 0) > 0:
            pct = 0.10 if dice <= 1 else 0.05
            bonus = max(1, round(dmg_value * pct))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🌫️ **Eldtree Snare**: +{bonus} sát thương lên {target['name']} (đang Sink)!")

        if has_gift(run, "overused_whetstone") and dmg_type == DAMAGE_SLASH:
            n = min(3, _count_skills_by_damage_type(p.get("identity"), DAMAGE_SLASH))
            if n > 0:
                gain_power(status_p, n)
                logs.append(f"⚔️ **Overused Whetstone**: {p['name']} +{n} Power (đòn Slash)!")

        if has_gift(run, "burial_curse") and dmg_type == DAMAGE_BLUNT:
            # ⚠️ Bản gốc yêu cầu "THẮNG CLASH bằng Blunt" — engine không phân biệt được
            # thắng/thua Clash tại đây (xem giới hạn ghi ở đầu file), nên áp dụng cho MỌI
            # đòn Blunt trúng đích (Attack/Clash/Skill đều tính). Quy đổi "+tốc lượt sau"
            # -> +Power (không có hệ tốc độ thật, xem docstring đầu file).
            gain_power(status_p, 1)
            logs.append(f"⚰️ **Burial Curse**: {p['name']} +1 Power (quy đổi tốc→Power, đòn Blunt trúng đích)!")

        # --- RARE -------------------------------------------------------
        if has_gift(run, "wound_clerid") and status_t.get("bleed", 0) > 0:
            gain_bleed(status_t, 4)
            logs.append(f"🩸 **Nymph Wound Clerid**: {target['name']} +4 Bleed!")

        if has_gift(run, "grimy_iron_stake") and dice == 1:
            add = 3 if status_t.get("bleed", 0) > 0 else 1
            gain_bleed(status_t, add)
            logs.append(f"🗡️ **Grimy Iron Stake**: {target['name']} +{add} Bleed (Skill 1-Coin)!")

        if has_gift(run, "oscillating_bracelet"):
            add = 2 if dmg_type == DAMAGE_PIERCE else 1  # "Skill hệ Phẫn Nộ" không có hệ tương đương -> quy đổi Pierce.
            gain_tremor(status_t, add)
            logs.append(f"⚙️ **Oscillating Bracelet**: {target['name']} +{add} Tremor!")

        if has_gift(run, "red_order") and status_t.get("sink", 0) > 0:
            if status_p.get("power", 0) < 3:
                gain_power(status_p, 1)
                logs.append(f"🩸 **Red Order**: {p['name']} +1 Power (đòn gây Sink)!")

        if has_gift(run, "fiery_down") and status_t.get("burn", 0) > 0:
            if status_t["burn"] >= 20:
                status_t["burn"] = min(60, status_t["burn"] * 2)
                logs.append(f"🔥 **Fiery Down**: {target['name']} Burn NHÂN ĐÔI (đã ≥20 stack)!")
            else:
                gain_burn(status_t, 3)
                logs.append(f"🔥 **Fiery Down**: {target['name']} +3 Burn!")

        if has_gift(run, "today_expression") and just_killed:
            st["pending_power_next_turn"].add(uid)
            logs.append(f"🥊 **Today's Expression**: {p['name']} +Power 2 lượt vì vừa hạ gục Quái!")

        if has_gift(run, "little_naughty_plushie") and status_t.get("bleed", 0) > 0:
            bonus = max(1, round(dmg_value * 0.10))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🌹 **Little and To-be-Naughty Plushie**: +{bonus} sát thương lên {target['name']} (đang Bleed)!")

        if has_gift(run, "once_a_blessing") and dmg_type == DAMAGE_PIERCE:
            gain_power(status_p, 1 if not just_killed else 2)
            logs.append(f"🏹 **Once, A Blessing**: {p['name']} +Power (đòn Pierce{'  + hạ gục' if just_killed else ''})!")

        if has_gift(run, "compression_bandage") and dmg_type == DAMAGE_BLUNT:
            _flat_damage_enemy(target, 3)
            logs.append(f"🩹 **Compression Bandage**: +3 sát thương cố định lên {target['name']}!")

        # --- EPIC -------------------------------------------------------
        if has_gift(run, "faith"):
            # ⚠️ QUY ĐỔI: bot không có khái niệm "Plus Coin" (hệ Coin riêng, khác hệ Coin
            # Type tự chế bot đang dùng) -> áp dụng cho MỌI Skill trúng đích.
            if not p.get("corroded", False):
                st.setdefault("faith_pending_uids", set()).add(uid)

        if has_gift(run, "blood_sweat_tears") and target_was_staggered:
            pct = 0.20 if status_t.get("tremor", 0) > 0 else 0.10
            bonus = max(1, round(dmg_value * pct))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🩸 **Blood, Sweat, and Tears**: +{bonus} sát thương lên {target['name']} (đang Choáng)!")

        if has_gift(run, "grey_coat") and dice >= 2:
            bonus = max(1, round(dmg_value * 0.20))
            _flat_damage_enemy(target, bonus)
            before_hp = p["hp"]
            p["hp"] = min(p.get("max_hp", p["hp"]), p["hp"] + max(1, round(bonus * 0.20)))
            logs.append(f"🧥 **Grey Coat**: +{bonus} sát thương lên {target['name']}, {p['name']} hồi {p['hp'] - before_hp} HP!")

        if has_gift(run, "deathseeker"):
            gained_rupture = status_t.get("rupture", 0) > 0
            if gained_rupture:
                pct = 0.40 if dice == 1 else 0.15
                bonus = max(1, round(dmg_value * pct))
                _flat_damage_enemy(target, bonus)
                logs.append(f"💀 **Deathseeker**: +{bonus} sát thương lên {target['name']} (đòn gây Rupture)!")

        if has_gift(run, "keenbranch") and dmg_type == DAMAGE_PIERCE:
            # Không phân biệt được thắng Clash hay đánh đơn phương -> áp mức thấp hơn
            # (10%, tương đương "đánh đơn phương") cho mọi trường hợp, an toàn hơn là
            # đoán nhầm 20%.
            bonus = max(1, round(dmg_value * 0.10))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🏹 **Keenbranch**: +{bonus} sát thương lên {target['name']} (đòn Pierce)!")

        if has_gift(run, "clasped_sculpture") and dmg_type == DAMAGE_BLUNT:
            bonus = max(1, round(dmg_value * 0.15))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🔨 **Clasped Sculpture**: +{bonus} sát thương lên {target['name']} (đòn Blunt)!")

        if has_gift(run, "rusty_commemorative_coin") and dice == 1:
            if not st["rusty_coin_first_hit_done"]:
                st["rusty_coin_first_hit_done"] = True
                if not just_killed:
                    p["skill_cooldowns"][act.get("skill_name", "")] = 0
                    logs.append(f"🪙 **Rusty Commemorative Coin**: Skill 1-Coin đầu tiên không hạ được Quái, hồi CD ngay để dùng lại!")
            if just_killed:
                gain_power(status_p, 1)
                logs.append(f"🪙 **Rusty Commemorative Coin**: {p['name']} +1 Power (hạ Quái bằng Skill 1-Coin)!")

        # --- LEGENDARY ----------------------------------------------------
        if has_gift(run, "artistic_sense") and status_t.get("sink", 0) > 0:
            bonus = max(1, round(dmg_value * 0.35))
            _flat_damage_enemy(target, bonus)
            logs.append(f"🎨 **Artistic Sense**: +{bonus} sát thương lên {target['name']} (đang chịu Sink)!")

        for key, dmg_t, label in (
            ("broken_greatsword", DAMAGE_SLASH, "⚔️ **Broken Greatsword**"),
            ("punctured_memory", DAMAGE_PIERCE, "🏹 **Punctured Memory**"),
            ("crushed_memory", DAMAGE_BLUNT, "🔨 **Crushed Memory**"),
        ):
            if has_gift(run, key) and dmg_type == dmg_t:
                gain_power(status_p, 2)
                logs.append(f"{label}: {p['name']} +2 Power (đòn cùng hệ)!")

        if has_gift(run, "non_disclosure_agreement") and uid == st.get("nda_carrier_uid"):
            if st["nda_stacks"] < 4:
                st["nda_stacks"] += 1
                gain_power(status_p, 1)
                logs.append(f"🤐 **Non-disclosure Agreement**: {p['name']} +1 Power (stack {st['nda_stacks']}/4)!")

    # 🍀 Eclipse of Scarlet Moths — lần đầu gây sát thương bằng Skill TRONG LƯỢT, gây
    # thêm 50% (cố định) lên 1 Quái KHÁC. Chạy SAU vòng lặp trên (đã thu thập đủ mọi
    # hit) để chọn đúng "lần đầu tiên" của lượt này, không phụ thuộc thứ tự dict.
    if has_gift(run, "eclipse_of_scarlet_moths"):
        first_hit = None
        for uid, p in run.players.items():
            act = p.get("action")
            if act and act.get("type") == "skill" and act.get("target_id") in run.enemies:
                first_hit = act
                break
        if first_hit is not None:
            others = [e for eid, e in _alive_enemies(run).items() if eid != first_hit.get("target_id")]
            if others:
                bonus_target = random.choice(others)
                bonus = max(1, round((first_hit.get("value", 0) or 0) * 0.5))
                _flat_damage_enemy(bonus_target, bonus)
                logs.append(f"🌑 **Eclipse of Scarlet Moths**: {bonus_target['name']} chịu thêm {bonus} sát thương!")

    # 📜 Special Contract — Quái vừa Choáng do sát thương Skill lượt này -> +33% Max HP
    # dmg cố định + Fragile 2 lượt, 1 lần/trận.
    if has_gift(run, "special_contract") and not st["special_contract_used"]:
        currently_staggered = {eid for eid, e in _alive_enemies(run).items() if e.get("stagger_turns", 0) > 0}
        just_now = currently_staggered - st.get("staggered_last_seen", set())
        for eid in just_now:
            target = run.enemies.get(eid)
            if target is None:
                continue
            bonus = max(1, int(target.get("max_hp", 0) * 0.33))
            _flat_damage_enemy(target, bonus)
            apply_fragile(ensure_status(target), turns=2)
            st["special_contract_used"] = True
            logs.append(f"📜 **Special Contract**: {target['name']} chịu thêm {bonus} sát thương + Dễ Vỡ 2 lượt!")
            break

    _apply_dynamic_gift_rules(run, "on_pre_action_reset", logs)


# =================================================================
# HOOK 4 — TURN END (SAU khi player["action"] đã reset, cooldown/tick buff-debuff đã
# chạy, NGAY TRƯỚC self.turn += 1)
# =================================================================
def on_turn_end(run, logs: list) -> None:
    st = _state(run)

    # ✨ Faith — hồi Full Sanity cho những người đã đánh dấu ở on_pre_action_reset.
    faith_pending = st.pop("faith_pending_uids", None)
    if faith_pending:
        for uid in faith_pending:
            p = run.players.get(uid)
            if p is not None and p.get("hp", 0) > 0 and not p.get("corroded", False):
                p["sanity"] = SANITY_MAX
                logs.append(f"🙏 **Faith**: {p['name']} hồi Full Sanity!")

    # 🍃 Melted Eyeball — Quái vừa RƠI VÀO Choáng lượt này -> Dễ Vỡ 2 lượt.
    if has_gift(run, "melted_eyeball"):
        currently_staggered = {
            eid for eid, e in _alive_enemies(run).items() if e.get("stagger_turns", 0) > 0
        }
        just_staggered = currently_staggered - st.get("staggered_last_seen", set())
        for eid in just_staggered:
            target = run.enemies.get(eid)
            if target is not None:
                apply_fragile(ensure_status(target), turns=2)
                logs.append(f"👁️ **Melted Eyeball**: {target['name']} vừa Choáng, dính Dễ Vỡ 2 lượt!")
        st["staggered_last_seen"] = currently_staggered
    else:
        st["staggered_last_seen"] = {
            eid for eid, e in _alive_enemies(run).items() if e.get("stagger_turns", 0) > 0
        }

    # 🩹 Layered Bandages — người ít HP nhất trong số đang Bleed hồi 5% Max HP.
    if has_gift(run, "layered_bandages"):
        bleeders = [p for p in _alive_players(run) if ensure_status(p).get("bleed", 0) > 0]
        if bleeders:
            lowest = min(bleeders, key=lambda p: p["hp"] / max(1, p.get("max_hp", 1)))
            healed = _heal_flat_percent(lowest, 0.05)
            if healed > 0:
                logs.append(f"🩹 **Layered Bandages**: {lowest['name']} (ít HP nhất, đang Bleed) hồi {healed} HP!")

    prev_alive = st.get("alive_enemy_ids", set())
    now_alive = set(_alive_enemies(run).keys())
    newly_dead_enemy_ids = prev_alive - now_alive
    st["alive_enemy_ids"] = now_alive

    if newly_dead_enemy_ids:
        # 👑 Grand Welcome — mỗi Quái chết, cả đội +2 Power.
        if has_gift(run, "grand_welcome"):
            for p in _alive_players(run):
                gain_power(ensure_status(p), 2 * len(newly_dead_enemy_ids))
            if _alive_players(run):
                logs.append(f"👑 **Grand Welcome**: cả đội +{2 * len(newly_dead_enemy_ids)} Power (Quái vừa chết)!")

        # 💽 Charred Disk — Quái mang Burn chết, nửa Burn còn lại lan sang Quái ít Burn nhất.
        if has_gift(run, "charred_disk"):
            alive_targets = list(_alive_enemies(run).values())
            if alive_targets:
                for eid in newly_dead_enemy_ids:
                    dead_e = run.enemies.get(eid)
                    if not dead_e:
                        continue
                    leftover_burn = ensure_status(dead_e).get("burn", 0)
                    if leftover_burn > 0:
                        lowest_burn_target = min(alive_targets, key=lambda e: ensure_status(e).get("burn", 0))
                        gain_burn(ensure_status(lowest_burn_target), leftover_burn // 2)
                        logs.append(f"💽 **Charred Disk**: Burn lan sang {lowest_burn_target['name']}!")

    # 🎨 (đã xử lý ở pre_action_reset) — không lặp lại ở đây.

    # 🔥 Glimpse of Flames — tiêu nửa Burn hiện có trên 1 Quái đang Burn (random, tối đa
    # tiêu 5 stack) để gây thêm sát thương cố định.
    if has_gift(run, "glimpse_of_flames"):
        burning = [e for e in _alive_enemies(run).values() if ensure_status(e).get("burn", 0) > 0]
        if burning:
            target = random.choice(burning)
            status_t = ensure_status(target)
            consumed = min(5, max(1, status_t["burn"] // 2))
            status_t["burn"] = max(0, status_t["burn"] - consumed)
            dmg = consumed * 4
            _flat_damage_enemy(target, dmg)
            logs.append(f"🔥 **Glimpse of Flames**: tiêu {consumed} Burn trên {target['name']}, gây thêm {dmg} sát thương!")

    # 🪢 Barbed Lasso — ⚠️ QUY ĐỔI: bản gốc gây Rupture = đúng Speed hiện tại của Quái,
    # bot không có chỉ số Speed -> dùng mức cố định 2 Rupture/Quái/lượt thay thế.
    if has_gift(run, "barbed_lasso"):
        enemies = list(_alive_enemies(run).values())
        for e in enemies:
            gain_rupture(ensure_status(e), 2)
        if enemies:
            logs.append("🪢 **Barbed Lasso**: toàn bộ Quái +2 Rupture cuối lượt (quy đổi, không có Speed thật)!")

    # 🩸 Devotion — ⚠️ CHƯA THỂ CÀI THẬT: yêu cầu nhân đôi Bleed do Skill gây ra ngay
    # tại thời điểm status_kit.py áp dụng Bleed (core combat), module Gift Engine này
    # KHÔNG được phép đụng vào đó (thiết kế an toàn ghi ở đầu file). Hiện Gift chỉ hiện
    # tên/mô tả, KHÔNG có tác dụng cơ chế thật — cần sửa trực tiếp status_kit.py hoặc mở
    # thêm 1 hook "on_bleed_applied" mới nếu muốn cài đúng.

    # 🤐 Non-disclosure Agreement — đầu lượt SAU chọn carrier mới nếu chưa có, hoặc nếu
    # carrier vừa bị đánh trúng (hp giảm) thì chuyển buff sang người khác + hồi máu thay
    # cho "Khiên 49% Max HP" (bot không có hệ Khiên chặn dmg thật, quy đổi thành hồi máu
    # ngay khi nhận buff — xem docstring đầu file).
    if has_gift(run, "non_disclosure_agreement"):
        carrier_uid = st.get("nda_carrier_uid")
        carrier = run.players.get(carrier_uid) if carrier_uid else None
        prev_hp = st.get("nda_hp_snapshot", {}).get(carrier_uid) if carrier_uid else None
        carrier_hit = carrier is not None and prev_hp is not None and carrier["hp"] < prev_hp

        if carrier is None or carrier.get("hp", 0) <= 0 or carrier_hit:
            candidates = _alive_players(run)
            if candidates:
                new_carrier = random.choice(candidates)
                st["nda_carrier_uid"] = uid_of = next(
                    (uid for uid, p in run.players.items() if p is new_carrier), None
                )
                st["nda_stacks"] = 0
                gain_power(ensure_status(new_carrier), 1)
                _heal_flat_percent(new_carrier, 0.49)  # quy đổi "Khiên 49% Max HP" -> hồi ngay
                logs.append(f"🤐 **Non-disclosure Agreement**: {new_carrier['name']} nhận buff mới (+Power, hồi 49% Max HP)!")

        st["nda_hp_snapshot"] = {uid: p["hp"] for uid, p in run.players.items() if p.get("hp", 0) > 0}

    _apply_dynamic_gift_rules(run, "on_turn_end", logs)

    # 🎡 (giữ tương thích ngược tên cũ nếu save_state.json cũ còn "wheel_of_fate" —
    # gift_key này KHÔNG còn tồn tại trong DUNGEON_GIFTS mới, has_gift() tự trả False,
    # không cần code riêng.)