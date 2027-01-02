"""data/atk_weight.py

Atk Weight (dãy ô vàng trên thẻ skill) THEO TÊN SKILL. Mặc định 1.

Theo limbuscompany.wiki.gg/wiki/Attack_Weight: Atk Weight là số "ô" skill có thể đánh trúng cùng lúc
(nhiều kẻ địch/bộ phận). Mỗi ô mục tiêu hấp thụ Atk Weight bằng Slot Weight của nó (đa số = 1, boss có thể
cao hơn) và ưu tiên ô chưa bị ai nhắm. Mỗi mục tiêu chỉ nhận sát thương 1 lần dù hấp thụ bao nhiêu.

Chỉ Dungeon dùng (PvP luôn 1 mục tiêu). Khoá theo TÊN nên skill trùng tên giữa 2 identity dùng chung 1 số.

⚠️ Số dưới đây lấy từ wiki.gg (Ryōshū Blade) ở lượt trước, chưa đối chiếu lại ảnh thẻ — sai thì sửa tại đây.

HAI KIỂU ĐÁNH NHIỀU MỤC TIÊU (ATK_MODE) — gõ theo tên skill, mặc định "burst":
  • "burst"      — đánh CẢ ĐỐNG MỘT LÚC: chỉ 1 "nhịp" (beat) gồm mọi mục tiêu; tung xu 1 lần, sát thương hiện
                  song song trên từng mục tiêu, cuối cùng cộng dồn thành 1 dòng TOTAL.
  • "sequential" — đánh TỪNG ĐỨA MỘT như Furioso-Replica: mỗi mục tiêu là 1 nhịp riêng, theo thứ tự
                  mục tiêu chính → các mục tiêu phụ; bộ đếm xu dùng lại (Reuse) và TOTAL chạy cộng dồn qua từng nhịp.
Quy tắc chung cho cả hai: chỉ mục tiêu CHÍNH được Clash, mục tiêu phụ bị đánh một chiều.

Engine chỉ cần gọi `plan_weight_beats(...)` rồi lặp qua từng beat — không cần tự rẽ nhánh theo kiểu.
"""
from __future__ import annotations

MODE_BURST = "burst"
MODE_SEQUENTIAL = "sequential"

ATK_WEIGHT: dict[str, int] = {
    # --- ryoshu blade ---
    "Tripleslash": 1,
    "Tripleslash - Echoshear": 1,
    "Rend Space": 1,
    "Rend Space - Echoshear": 3,
    "Rend Space - String Connection": 5,
    # --- contempt awe --- (Prydwen: Skill 4 = 3; Be Awed = 1)
    "Cascading Gaze of Awe Underneath Contempt": 3,
    # --- the index nursefather - rien --- (Prydwen: Furioso-Replica = 7)
    "Furioso-Replica": 7,
    # Rien Phase 1: 11 skill thường chỉ có 1 ô vuông trên wiki (Rien/Enemy) = Atk Weight 1 -> để mặc định, không khai báo.
    # CHƯA đối chiếu wiki (trang bị cắt trước Furioso/Phase 2): giữ 7 theo Replica.
    "Furioso [Crescendo]": 7, "Furioso [Lacrimosa-Crescendo]": 7,
    # Đã đối chiếu = 1 (để mặc định): Solemn Lament (Celebration/Solemn Lament for the Living/Goodbye Now),
    # Heishou Mao Branch (Blinkstep, It Shall be Done., Traceless...), Talisman (Magnify Wound, Rupturing Talisman),
    # Butler (Knocking, As Mistress Commands), Shi Faust (Cleave, Positioning Maneuver, Glimmering Bow, Bow's Glimmer),
    # Rien Skill 1-3 (số cũ, nay đã sửa = 5 theo wiki). CHƯA tra được: Ardor Blossom, Priest, Sancho, Furioso [Crescendo] (Rien Phase 2).
}

# Kiểu đánh theo TÊN skill. Không khai báo = "burst" (đánh cả đống một lúc, giống hành vi cũ).
# Mới xác nhận từ video: Furioso-Replica đánh từng đứa. Các skill nhiều weight khác (Rend Space, Cascading Gaze...)
# CHƯA xác nhận nên để mặc định burst — sửa tại đây khi biết skill nào đánh tuần tự.
ATK_MODE: dict[str, str] = {
    "Furioso-Replica": MODE_SEQUENTIAL,
    "Furioso [Crescendo]": MODE_SEQUENTIAL,  # cùng dòng Furioso (Unfocused Volley, Reuse 7 lần) — suy theo Replica, chưa xem video
    "Furioso [Lacrimosa-Crescendo]": MODE_SEQUENTIAL,
}

# Thưởng sát thương cho mỗi Atk Weight DƯ so với số mục tiêu thật (VD +50%): wiki.gg trang Attack Weight
# KHÔNG nói gì về hiệu ứng này nên để trống — thêm {"Tên Skill": 0.5} khi có nguồn xác nhận.
EXCESS_WEIGHT_BONUS: dict[str, float] = {}


# Atk Weight CỘNG THÊM theo lúc chạy (VD QoH 3-2 tiêu Magical Arcana/Hysteria ở [Before Attack]). Nơi gọi tự đặt/xoá.
RUNTIME_BONUS: dict[str, int] = {}


def get_atk_weight(skill_name: str | None) -> int:
    return max(1, int(ATK_WEIGHT.get(skill_name or "", 1)) + int(RUNTIME_BONUS.get(skill_name or "", 0)))


def get_atk_mode(skill_name: str | None) -> str:
    """"burst" (cả đống một lúc) hoặc "sequential" (từng đứa một). Skill Atk Weight 1 thì kiểu nào cũng như nhau."""
    return ATK_MODE.get(skill_name or "", MODE_BURST)


def weight_squares(weight: int, cap: int = 10) -> str:
    """Dãy ô vàng để hiện trên thẻ skill: tới `cap` ô thì vẽ đủ, hơn nữa gộp thành 🟨×N. Weight 1 -> '' (ẩn)."""
    w = max(1, int(weight))
    if w <= 1:
        return ""
    return "🟨" * w if w <= cap else f"🟨×{w}"


def excess_weight_multiplier(skill_name: str | None, targets_hit: int, slot_weight_used: int | None = None) -> float:
    """1 + bonus x (Atk Weight - trọng lượng đã hấp thụ). Không có bonus khai báo -> 1.0."""
    bonus = EXCESS_WEIGHT_BONUS.get(skill_name or "", 0.0)
    if not bonus:
        return 1.0
    used = slot_weight_used if slot_weight_used is not None else max(1, targets_hit)
    return 1.0 + bonus * max(0, get_atk_weight(skill_name) - used)


def pick_weight_targets(weight: int, primary: dict | None, candidates: list[tuple], taken_ids=()) -> list:
    """Chọn thêm mục tiêu cho skill có `weight`. `primary`: dict mục tiêu chính (đã hấp thụ slot_weight
    của nó), `candidates`: [(eid, enemy_dict)] còn sống, KHÔNG gồm mục tiêu chính. Ưu tiên ô chưa bị nhắm
    (`taken_ids`). Trả list (eid, enemy) theo thứ tự đánh."""
    remaining = weight - max(1, int((primary or {}).get("slot_weight", 1)))
    ordered = sorted(candidates, key=lambda t: t[0] in taken_ids)  # sort ổn định: ô chưa bị nhắm lên trước
    out = []
    for eid, e in ordered:
        if remaining <= 0:
            break
        out.append((eid, e))
        remaining -= max(1, int(e.get("slot_weight", 1)))
    return out


def plan_weight_beats(skill_name: str | None, primary_eid, primary: dict | None,
                      candidates: list[tuple], taken_ids=()) -> list[list[tuple]]:
    """Lập kế hoạch đánh: trả list các "nhịp" (beat), mỗi nhịp là list (eid, enemy) được xử lý CÙNG LÚC.

    • burst:      [[chính, phụ1, phụ2, ...]]            — 1 nhịp duy nhất, mọi sát thương hiện song song.
    • sequential: [[chính], [phụ1], [phụ2], ...]        — mỗi mục tiêu 1 nhịp, đúng thứ tự đánh.
    Mục tiêu chính luôn đứng đầu nhịp đầu tiên và là mục tiêu DUY NHẤT được Clash; mọi mục tiêu còn lại đánh một chiều.
    Atk Weight 1 -> [[chính]]. `candidates` không gồm mục tiêu chính (giống pick_weight_targets)."""
    primary_entry = (primary_eid, primary or {})
    extra = pick_weight_targets(get_atk_weight(skill_name), primary, candidates, taken_ids)
    if get_atk_mode(skill_name) == MODE_SEQUENTIAL:
        return [[primary_entry]] + [[t] for t in extra]
    return [[primary_entry] + list(extra)]


# Garion
from data import garion_kit
ATK_WEIGHT.update(garion_kit.atk_weight_entries())
from data import vergilius_kit
ATK_WEIGHT.update(vergilius_kit.atk_weight_entries())


if __name__ == "__main__":
    es = [(1, {"slot_weight": 1}), (2, {"slot_weight": 1}), (3, {"slot_weight": 2}), (4, {})]
    assert get_atk_weight("Rend Space - String Connection") == 5 and get_atk_weight("x") == 1
    assert [e for e, _ in pick_weight_targets(1, {}, es)] == []
    assert [e for e, _ in pick_weight_targets(3, {}, es, taken_ids={1})] == [2, 3]  # ô chưa nhắm trước; ô 3 hấp thụ 2
    assert [e for e, _ in pick_weight_targets(5, {"slot_weight": 1}, es)] == [1, 2, 3]
    assert excess_weight_multiplier("Rend Space - Echoshear", 1) == 1.0
    # kiểu đánh
    assert get_atk_mode("Furioso-Replica") == MODE_SEQUENTIAL and get_atk_mode("Rend Space - Echoshear") == MODE_BURST
    seq = plan_weight_beats("Furioso-Replica", 0, {"slot_weight": 1}, es)
    assert [[e for e, _ in b] for b in seq] == [[0], [1], [2], [3], [4]]    # 7 weight: chính 1 + ô1 + ô2 + ô3 (2) + ô4 (1) = 6, còn dư 1
    burst = plan_weight_beats("Rend Space - Echoshear", 0, {"slot_weight": 1}, es)
    assert [[e for e, _ in b] for b in burst] == [[0, 1, 2]]                  # 3 weight: chính 1 + ô1 + ô2
    assert [[e for e, _ in b] for b in plan_weight_beats("Tripleslash", 0, {}, es)] == [[0]]
    assert weight_squares(1) == "" and weight_squares(7) == "🟨" * 7 and weight_squares(12) == "🟨×12"
    print("atk_weight: đạt")

# Kali
from data import kali_kit
ATK_WEIGHT.update(kali_kit.atk_weight_entries())
