"""cogs/sword_autotrain.py — TỰ LUYỆN KIẾM mỗi buổi (lặp lại công thức tự luyện của CHÍNH người chơi).

Luật đã chốt:
  - Chỉ lặp `cs["last_self_effort"]` (core ghi khi tự luyện). KHÔNG dùng hướng chuẩn ẩn, KHÔNG như item timeskip.
  - Đi cùng đường với nút Kiếm Đạo và /lenh: swp.try_train (cooldown ngày thế giới) + sw_cog.settle_training
    (trừ Đói/Khát). Không có cooldown riêng -> không thể luyện nhanh hơn bấm tay.
  - Tự DỪNG + báo khi tới "cửa" cần người chơi: đổi Cấp (công thức cũ hết hiệu lực vì trụ cột đổi),
    ready_stage3 (chọn lưu phái), title_match_ready (Tranh Danh), Cấp 5 đủ XP.
  - Bỏ qua (không tắt) khi đang combat / có BabelRun ở kênh đã bật / cooldown / thiếu công thức.
Hiển thị: mỗi buổi phát đủ khung kể chuyện y như luyện tay (SỬA 1 tin nhắn, không spam), rồi gửi gif minh hoạ
  và tự xoá sau sp.TRAIN_IMAGE_SECONDS. Tốc độ = cooldown của core (như bấm tay), không còn chờ vòng 3 phút.
Bật/tắt:  !tuluyen_auto on|off [lap|chuan|phakhuon|bu_thanh|bi_ky] [trường phái]   (cũng là slash command)
  lap   (mặc định) = lặp công thức tự luyện lần trước của người chơi.
  chuan = luyện theo giáo án chuẩn MỌI CẤP: dùng ⭐ Gợi ý tối ưu của sword_plan (Cấp 3 xoay 1 trụ cột/buổi; Cấp 1/2/4/5 rải
          nguyên vectơ tối ưu theo thanh còn thiếu). Thiếu sword_plan -> luyện đúng hướng chuẩn của trường phái (standard_effort). Cấp 1~4 cần đang tự luyện.
  phakhuon = CHỈ Cấp 4 (Siêu Cấp) + tự luyện: rải công sức hơi lệch chuẩn để Phá Khuôn tích nhanh mà XP không tụt nhiều
             (bảng PHA_KHUON_EFFORT_S4 tối ưu để đủ XP + Phá Khuôn + QTT cùng lúc sớm nhất). Cấp khác -> dùng chuan.
  bi_ky    = CHỈ Cấp 6 (Thánh Cấp) + tự luyện: DỒN 100% công sức vào bí kỹ bắt buộc còn dang dở của luật đỉnh Thánh, bí kỹ tổng hợp
             trước (Thủy: Bác Đoạt Kiếm Giới -> trụ Tự Động Phản Kích + Quét Vật Thể), xong mới tới Lưu. Nhanh nhất cho bí kỹ đích,
             bí kỹ khác đứng yên cho tới lượt. Cấp khác -> dùng bu_thanh/chuan.
  bu_thanh = Cấp 5 (Vương Cấp) + tự luyện: nghiêng công sức về thanh ẨN còn thiếu cho Thử Thánh (🐺 Dã Tính, 🌐 Hợp Lưu),
             vẫn giữ phần lớn hướng chuẩn để XP/bí kỹ không tụt. Hai thanh đủ rồi thì nghiêng sang các BÍ KỸ còn thiếu cho luật Thử Thánh (giữ Dã Tính không tụt);
             luật bí kỹ đủ rồi thì về hướng chuẩn. Cấp khác -> dùng chuan.
             CẤP 6 (Thánh) cũng dùng `bu_thanh`: nghiêng công sức về các BÍ KỸ còn thiếu cho luật "đỉnh Thánh" (s6.PEAK_RULES),
             lệch tối đa BU_BI_KY_MAX_SHIFT để XP Cấp 6 không tụt nhiều (xem bu_bi_ky_effort).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Literal

import discord
from discord.ext import commands, tasks

from cogs import personal_skills as ps
from core import goll
from core import hunger
from core import sword_path as swp
try:                                   # ⭐ Gợi ý tối ưu mọi Cấp (thiếu thì dùng standard_effort bên dưới)
    from core import sword_plan
except ImportError:
    try:                               # sword_plan.py nằm ở gốc repo
        import sword_plan
    except ImportError:                # không tìm thấy: cog VẪN nạp, chỉ tắt chế độ `chuan` (không làm sập cả cog).
        sword_plan = None
        logging.getLogger(__name__).warning("[sword_autotrain] không import được sword_plan -> Cấp 3 'chuan' dùng hướng chuẩn mặc định")
from core.storage import save_state
from data import sword_path as sp
from data import sword_path_stage5 as s5
from data import sword_path_stage6 as s6
from data import sword_train_story as story

log = logging.getLogger(__name__)

GOLL_UNITS = {"dong": goll.DENOM_DONG, "bac": goll.DENOM_BAC, "vang": goll.DENOM_VANG, "bach_kim": goll.DENOM_BACH_KIM}
GOLL_GIVE_MAX_DONG = 10 ** 9      # trần mỗi lần cấp/trừ (chống gõ nhầm thừa số 0): 1.000.000 Bạch Kim.


TICK_SECONDS = 2          # vòng nền "nhặt" người chơi đã hết cooldown; cooldown thật (~8s) do core giữ.
COLOR_FALLBACK = 0x2E6F95


def pause_reason(res: dict, cs: dict | None = None) -> str | None:
    """Kết quả 1 buổi -> lý do phải DỪNG chờ người chơi (None = cứ luyện tiếp). Hàm thuần.
    cs: record trường phái LIVE (nếu có) — Cấp 6 kiểm luật bí kỹ trực tiếp trên đó, KHÔNG phụ thuộc cờ core trả về."""
    if res.get("graduated"):
        return "🎓 Đã tốt nghiệp Cấp 1 — sang Cấp 2 trụ cột đổi, cần bạn chọn lại cách luyện."
    if res.get("promoted_now"):
        return "🌟 Đã lên Cấp mới — trụ cột đổi, cần bạn chọn lại cách luyện."
    if res.get("ready_stage3"):
        return "🚪 Đủ điều kiện lên Cấp 3 — cần bạn tự chọn lưu phái (nút Kiếm Đạo)."
    if res.get("title_match_ready"):
        return "⚔️ Đủ tư cách Tranh Danh (Cấp 4 → 5) — cần bạn đấu thật."
    if res.get("saint_trial_ready"):
        return "⚔️ Đủ tư cách Thử Thánh (Cấp 5) — cần bạn quyết định, hạ KO một Vương đủ 3 lưu phái hoặc một Thánh."
    if res.get("stage") == 5 and res.get("progress", 0) >= res.get("required", float("inf")):
        # Đủ XP nhưng CHƯA đủ tư cách Thử Thánh: cứ luyện tiếp (bí kỹ / Dã Tính / Hợp Lưu vẫn tích) và chỉ dừng khi
        # saint_trial_ready (đã xử lý ở trên). Dừng sớm chỉ khi luyện thêm cũng vô ích: thiếu Thiên Phú, hoặc hết ghế Thánh.
        blockers = set(res.get("saint_blockers") or ())
        if "talent" in blockers:
            return "👑 Cấp 5 đã đủ XP, nhưng Thiên Phú chưa đủ để Thử Thánh — luyện thêm cũng không đổi được."
        if "seat" in blockers:
            return "👑 Cấp 5 đã đủ XP, nhưng lưu phái này đã hết ghế Thánh — cần có chỗ trống mới Thử Thánh được."
    if res.get("stage") == 6 and res.get("progress", 0) >= res.get("required", float("inf")):
        # CHỈ dừng khi luật "đỉnh Thánh" (s6.PEAK_RULES) THỰC SỰ đủ. Ưu tiên kiểm thẳng trên record; không có record thì
        # chỉ tin cờ core khi nó là False rõ ràng (thiếu cờ / None => cứ luyện tiếp, không dừng nhầm).
        if cs is not None:
            peak_ok = bool(s6.peak_rule_met(cs))
        else:
            peak_ok = res.get("stuck_at_peak_s6") is False
        if peak_ok:
            return "🌟 Cấp 6 đã đủ Thánh Đạo lẫn bí kỹ — không còn gì để tự luyện thêm ở cấp này."
    return None


def saint_bars_note(cs: dict) -> str | None:
    """Cấp 5: dòng ghi chú hai thanh ẩn Thử Thánh còn thiếu (🌐 Hợp Lưu, 🐺 Dã Tính). Đủ cả hai / không phải Cấp 5 -> None.
    Chỉ để HIỂN THỊ trong footer, không ảnh hưởng việc dừng/luyện. Hàm thuần."""
    if int(cs.get("stage") or 1) != 5:
        return None
    da = float(cs.get("da_tinh") if cs.get("da_tinh") is not None else s5.da_tinh_start(cs))
    hl = float(cs.get("hop_luu") or 0.0)
    parts = []
    if hl < s5.SAINT_MIN_HOP_LUU:
        parts.append(f"🌐 Hợp Lưu {hl:.0f}/{s5.SAINT_MIN_HOP_LUU:.0f}")
    if da < s5.SAINT_MIN_DA_TINH:
        parts.append(f"🐺 Dã Tính {da:.0f}/{s5.SAINT_MIN_DA_TINH:.0f}")
    return ("còn thiếu " + " · ".join(parts)) if parts else None


# Công thức Cấp 4 tối ưu cho "đủ cả 3 điều kiện Tranh Danh sớm nhất" (XP Cấp 4 + Phá Khuôn + QTT) khi tự luyện.
# Tính bằng mô phỏng tốc độ XP/Phá Khuôn/Lĩnh Ngộ QTT theo công thức hiện hành của data (độ khớp 0.8, Thiên Phú thường):
# lệch nhẹ khỏi hướng chuẩn về phía Vô Niệm/Khát Vọng -> ước tính giảm ~25-30% số buổi so với luyện đúng chuẩn.
# Đổi hằng số data (PHA_KHUON_*, QTT_*, DIRECTION_FLOOR...) thì nên tính lại bảng này.
PHA_KHUON_EFFORT_S4: dict[str, dict[str, float]] = {
    "kiem_than": {"toc_do": 0.21, "tu_luc": 0.27, "khat_vong": 0.15, "vo_niem": 0.17, "luu_phai": 0.20},
    "thuy_than": {"toc_do": 0.19, "tu_luc": 0.11, "khat_vong": 0.10, "vo_niem": 0.30, "luu_phai": 0.30},
    "bac_than":  {"toc_do": 0.17, "tu_luc": 0.17, "khat_vong": 0.20, "vo_niem": 0.26, "luu_phai": 0.20},
}


def pha_khuon_effort(cs: dict, talent: str | None = None, ck: str | None = None) -> dict | None:
    """Công sức tối ưu cho Cấp 4 (None nếu không phải Cấp 4). Ưu tiên sword_plan (tính theo Thiên Phú + thanh còn thiếu:
    XP, QTT, Phá Khuôn); thiếu sword_plan thì dùng bảng PHA_KHUON_EFFORT_S4 cố định."""
    if int(cs.get("stage") or 1) != 4:
        return None
    if sword_plan is not None:
        eff = sword_plan.next_effort(cs, talent or sp.DEFAULT_TALENT, ck)
        if eff:
            return swp.clean_effort(eff, 4, cs.get("school"))
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    table = PHA_KHUON_EFFORT_S4.get(school)
    return swp.clean_effort(table, 4, school) if table else None


BU_THANH_MAX_SHIFT = 0.60          # còn thiếu XP Cấp 5: tối đa 60% công sức lệch khỏi hướng chuẩn (giữ >= 40% để XP/bí kỹ vẫn lên)
BU_THANH_MAX_SHIFT_XP_FULL = 0.90  # XP Cấp 5 đã đầy: không cần giữ hướng chuẩn nữa, dồn mạnh hơn cho hai thanh còn thiếu
_BIG = 1e9


_INF = float("inf")
ART_FOCUS_GRID = 4            # lưới hướng nghiêng: bội của 1/4 trên 5 trụ cột Cấp 5 (70 hướng)
ART_FOCUS_MIN_GAIN = 0.01     # chỉ đổi khỏi hướng chuẩn nếu rút ngắn >= 1% số buổi tới đủ luật bí kỹ Thử Thánh


def _art_rule_time(cs: dict, school: str, talent: str | None, e5: dict[str, float]) -> float:
    """Ước lượng số buổi Cấp 5 (cùng công sức e5 mỗi buổi) tới khi ĐỦ luật bí kỹ Thử Thánh (s6.SAINT_ENTRY_RULES).
    Mọi bí kỹ tích SONG SONG (bí kỹ có `requires` chỉ bắt đầu khi tiên quyết xong) nên thời điểm chạm 100 của từng bí kỹ
    tính được gọn: bắt đầu + còn thiếu / tốc độ. Dùng đúng s6.art_gain, x ART_STAGE5_MULT, đổi khoá trụ 5 -> 6."""
    arts = s6.arts_for(school)
    tmp = {**cs, "arts6": dict(cs.get("arts6") or {})}
    s6.seed_arts(tmp)                                            # bí kỹ tặng sẵn (Lưu của Thủy Siêu hoàn hảo...)
    cur = tmp["arts6"]
    mapping = s6.S5_TO_S6_PILLARS.get(school, {})
    shares = {mapping[k]: v for k, v in e5.items() if k in mapping and v > 0}
    memo: dict[str, float] = {}

    def done_at(key: str, stack: tuple = ()) -> float:
        if key in memo:
            return memo[key]
        art = arts.get(key)
        if art is None or key in stack:
            return _INF
        have = float(cur.get(key, 0.0))
        if have >= s6.ART_MASTERY_MAX:
            memo[key] = 0.0
            return 0.0
        start = max((done_at(r, stack + (key,)) for r in art.get("requires", ())), default=0.0)
        g = s6.art_gain(art, talent, shares) * s6.ART_STAGE5_MULT
        memo[key] = _INF if g <= 1e-12 else start + (s6.ART_MASTERY_MAX - have) / g
        return memo[key]

    rule = s6.SAINT_ENTRY_RULES.get(school, {"min_count": 1, "must_have": (), "count_from": None})
    pool = sorted(done_at(k) for k in (rule.get("count_from") or arts) if k in arts)
    if len(pool) < rule["min_count"]:
        return _INF
    need = max([pool[rule["min_count"] - 1]] + [done_at(k) for k in rule["must_have"]])
    return need


def art_focus_effort(cs: dict, talent: str | None, school: str, ideal: dict[str, float], max_shift: float) -> dict | None:
    """Công sức Cấp 5 nghiêng về các bí kỹ còn thiếu cho luật Thử Thánh, khi Dã Tính + Hợp Lưu ĐÃ đủ.
    Thử e = (1-λ) x hướng_chuẩn + λ x v (v: lưới 70 hướng, λ <= max_shift), chọn e khiến luật bí kỹ đủ SỚM NHẤT,
    với điều kiện Dã Tính không tụt (nếu tụt thì thanh vừa đủ sẽ thiếu lại). None = luật đã đủ / hướng chuẩn đã gần tối ưu."""
    if s6.entry_rule_met(cs):
        return None
    base = _art_rule_time(cs, school, talent, ideal)
    keys = list(ideal)
    da = float(cs.get("da_tinh") if cs.get("da_tinh") is not None else s5.da_tinh_start(cs))
    n = ART_FOCUS_GRID

    def compositions(k: int, left: int):
        if k == 1:
            yield (left,)
            return
        for i in range(left + 1):
            for rest in compositions(k - 1, left - i):
                yield (i,) + rest

    best, best_key = None, None
    for comp in compositions(len(keys), n):
        for li in range(1, int(round(max_shift * 10)) + 1):
            lam = li / 10
            e = {k: (1 - lam) * ideal[k] + lam * c / n for k, c in zip(keys, comp)}
            if s5.da_tinh_after_session(da, mode="self", effort_shares=e, self_train=True) + 1e-9 < da:
                continue                                          # Dã Tính đang đủ mà tụt -> bỏ hướng này
            t = _art_rule_time(cs, school, talent, e)
            key = (round(t, 3), lam)
            if t < _INF and (best_key is None or key < best_key):
                best, best_key = e, key
    if best is None or (base < _INF and best_key[0] > base * (1 - ART_FOCUS_MIN_GAIN)):
        return None
    return best


BU_BI_KY_MAX_SHIFT = 0.30          # Cấp 6 còn thiếu XP: tối đa 30% công sức lệch khỏi hướng chuẩn (giữ XP Thánh Đạo không tụt nhiều)
BU_BI_KY_MAX_SHIFT_XP_FULL = 0.90  # Cấp 6 đã đủ XP: chỉ còn thiếu bí kỹ -> dồn mạnh


def _peak_rule_time(cs: dict, school: str, talent: str | None, e6: dict[str, float]) -> float:
    """Ước lượng số buổi Cấp 6 (cùng công sức e6 theo trụ cột Cấp 6 mỗi buổi) tới khi ĐỦ luật bí kỹ "đỉnh Thánh"
    (s6.PEAK_RULES). Giống _art_rule_time nhưng KHÔNG nhân ART_STAGE5_MULT và KHÔNG đổi khoá trụ (đã là trụ Cấp 6)."""
    arts = s6.arts_for(school)
    tmp = {**cs, "arts6": dict(cs.get("arts6") or {})}
    s6.seed_arts(tmp)
    cur = tmp["arts6"]
    shares = {k: v for k, v in e6.items() if v > 0}
    memo: dict[str, float] = {}

    def done_at(key: str, stack: tuple = ()) -> float:
        if key in memo:
            return memo[key]
        art = arts.get(key)
        if art is None or key in stack:
            return _INF
        have = float(cur.get(key, 0.0))
        if have >= s6.ART_MASTERY_MAX:
            memo[key] = 0.0
            return 0.0
        start = max((done_at(r, stack + (key,)) for r in art.get("requires", ())), default=0.0)
        g = s6.art_gain(art, talent, shares)
        memo[key] = _INF if g <= 1e-12 else start + (s6.ART_MASTERY_MAX - have) / g
        return memo[key]

    rule = s6.PEAK_RULES.get(school, {"min_count": 1, "must_have": ()})
    pool = sorted(done_at(k) for k in arts)
    if len(pool) < rule["min_count"]:
        return _INF
    return max([pool[rule["min_count"] - 1]] + [done_at(k) for k in rule["must_have"]])


def bu_bi_ky_effort(cs: dict, talent: str | None = None, ck: str | None = None) -> dict | None:
    """Công sức CẤP 6 nghiêng về các bí kỹ còn thiếu cho luật "đỉnh Thánh". Không phải Cấp 6 -> None.
    Luật đã đủ / không có hướng nào rút ngắn >= ART_FOCUS_MIN_GAIN -> đúng hướng chuẩn của lưu phái.
    Thử e = (1-λ) x hướng_chuẩn + λ x v (v: lưới 70 hướng), λ <= max_shift, chọn e khiến luật bí kỹ đủ SỚM NHẤT. Hàm thuần."""
    if int(cs.get("stage") or 1) != 6:
        return None
    school = cs.get("school") if cs.get("school") in s6.SCHOOL_IDEALS_S6 else sp.DEFAULT_SWORD_SCHOOL
    ideal = s6.SCHOOL_IDEALS_S6.get(school)
    if not ideal:
        return None
    base_effort = swp.clean_effort(ideal, 6, school)
    if s6.peak_rule_met(cs):
        return base_effort
    max_shift = BU_BI_KY_MAX_SHIFT_XP_FULL if s6.stage6_xp_full(cs) else BU_BI_KY_MAX_SHIFT
    base = _peak_rule_time(cs, school, talent, ideal)
    keys = list(ideal)
    n = ART_FOCUS_GRID

    def compositions(k: int, left: int):
        if k == 1:
            yield (left,)
            return
        for i in range(left + 1):
            for rest in compositions(k - 1, left - i):
                yield (i,) + rest

    best, best_key = None, None
    for comp in compositions(len(keys), n):
        for li in range(1, int(round(max_shift * 10)) + 1):
            lam = li / 10
            e = {k: (1 - lam) * ideal[k] + lam * c / n for k, c in zip(keys, comp)}
            t = _peak_rule_time(cs, school, talent, e)
            key = (round(t, 3), lam)                       # hoà -> ít lệch chuẩn hơn
            if t < _INF and (best_key is None or key < best_key):
                best, best_key = e, key
    if best is None or (base < _INF and best_key[0] > base * (1 - ART_FOCUS_MIN_GAIN)):
        return base_effort
    return swp.clean_effort(best, 6, school)


def focus_art_effort(cs: dict, talent: str | None = None, ck: str | None = None) -> dict | None:
    """Cấp 6: DỒN toàn bộ công sức vào bí kỹ BẮT BUỘC của luật đỉnh Thánh còn dang dở — ưu tiên bí kỹ tổng hợp
    (nhiều tiên quyết nhất, vd Thủy: Bác Đoạt Kiếm Giới) trước bí kỹ thường (Lưu). Bí kỹ đích chưa đủ tiên quyết thì
    luyện tiên quyết trước (vd Quét Vật Thể / Tự Động Phản Kích). Hết bí kỹ bắt buộc dang dở -> về bu_bi_ky_effort.
    Trụ nhận công sức = trụ có hệ số cao nhất trong công thức art_gain (trụ chính 1.0 + các trụ phụ), chia đều khi hoà.
    Không phải Cấp 6 -> None. Hàm thuần."""
    if int(cs.get("stage") or 1) != 6:
        return None
    school = cs.get("school") if cs.get("school") in s6.SCHOOL_IDEALS_S6 else sp.DEFAULT_SWORD_SCHOOL
    arts = s6.arts_for(school)
    tmp = {**cs, "arts6": dict(cs.get("arts6") or {})}
    s6.seed_arts(tmp)                                           # bí kỹ tặng sẵn từ cấp trước (Lưu của Thủy Siêu...)
    done = s6.mastered_arts(tmp)
    rule = s6.PEAK_RULES.get(school, {"min_count": 1, "must_have": ()})

    def pick(key: str, stack: tuple = ()) -> str | None:
        art = arts.get(key)
        if art is None or key in stack:
            return None
        for r in art.get("requires", ()):
            if r not in done:
                return pick(r, stack + (key,))
        return key

    todo = [k for k in rule.get("must_have", ()) if k in arts and k not in done]
    todo.sort(key=lambda k: -len(arts[k].get("requires", ())))   # bí kỹ tổng hợp trước
    target = next((t for t in (pick(k) for k in todo) if t), None)
    if target is None:
        return bu_bi_ky_effort(cs, talent, ck)
    art = arts[target]
    coef = {art["pillar"]: 1.0}
    for pk, w in (art.get("support") or {}).items():
        coef[pk] = max(coef.get(pk, 0.0), float(w))
    top = max(coef.values())
    keys = [k for k, v in coef.items() if abs(v - top) < 1e-9 and k in s6.SCHOOL_IDEALS_S6.get(school, {})]
    if not keys:
        return bu_bi_ky_effort(cs, talent, ck)
    return swp.clean_effort({k: 1.0 / len(keys) for k in keys}, 6, school)


def bu_thanh_effort(cs: dict, talent: str | None = None, ck: str | None = None) -> dict | None:
    """Công sức CẤP 5 nhằm bù thanh ẩn còn thiếu cho Thử Thánh (Dã Tính >= SAINT_MIN_DA_TINH, Hợp Lưu >= SAINT_MIN_HOP_LUU).
    Không phải Cấp 5 -> None. Hai thanh đủ rồi -> đúng hướng chuẩn. Thuật toán: thử mọi cách trộn
    effort = (1-λ) x hướng_chuẩn + λ x (a x hop_luu + (1-a) x da_tinh), chọn cách khiến thanh CHẬM NHẤT trong hai thanh còn thiếu
    đủ sớm nhất (dùng đúng công thức tăng của data/sword_path_stage5: hop_luu_gain / da_tinh_after_session). Hàm thuần, không đọc sword_plan."""
    if int(cs.get("stage") or 1) == 6:
        return bu_bi_ky_effort(cs, talent, ck)       # Cấp 6: nghiêng về bí kỹ "đỉnh Thánh" còn thiếu
    if int(cs.get("stage") or 1) != 5:
        return None
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    ideal = s5.SCHOOL_IDEALS_S5.get(school) or s5.SCHOOL_IDEALS_S5.get(sp.DEFAULT_SWORD_SCHOOL)
    if not ideal:
        return None
    talent = talent or sp.DEFAULT_TALENT
    da = float(cs.get("da_tinh") if cs.get("da_tinh") is not None else s5.da_tinh_start(cs))
    hl = float(cs.get("hop_luu") or 0.0)
    need_da = max(0.0, s5.SAINT_MIN_DA_TINH - da)
    need_hl = max(0.0, s5.SAINT_MIN_HOP_LUU - hl)
    xp_full = float(cs.get("xp", 0.0)) >= float(sp.STAGE5_XP_REQUIRED)
    max_shift = BU_THANH_MAX_SHIFT_XP_FULL if xp_full else BU_THANH_MAX_SHIFT
    if need_da <= 0 and need_hl <= 0:
        # Hai thanh đủ: nghiêng về bí kỹ còn thiếu cho luật Thử Thánh (nếu có hướng nhanh hơn rõ rệt), không thì hướng chuẩn.
        focus = art_focus_effort(cs, talent, school, ideal, max_shift)
        return swp.clean_effort(focus or ideal, 5, school)

    def time_to_fill(need: float, gain: float) -> float:
        if need <= 0:
            return 0.0
        return need / gain if gain > 1e-9 else _BIG - gain * 1e6      # gain <= 0: vô vọng, nhưng gain ít âm hơn vẫn tốt hơn

    best, best_key = None, None
    for li in range(0, int(round(max_shift * 20)) + 1):               # λ bước 0.05
        lam = li / 20
        for ai in range(0, 11):                                       # a bước 0.1: 0 = chỉ Dã Tính, 1 = chỉ Hợp Lưu
            a = ai / 10
            e = {k: (1 - lam) * v for k, v in ideal.items()}
            e["hop_luu"] = e.get("hop_luu", 0.0) + lam * a
            e["da_tinh"] = e.get("da_tinh", 0.0) + lam * (1 - a)
            g_hl = s5.hop_luu_gain(talent_key=talent, effort_shares=e)
            g_da = s5.da_tinh_after_session(0.0, mode="self", effort_shares=e, self_train=True)   # = tăng - suy giảm mỗi buổi
            key = (max(time_to_fill(need_da, g_da), time_to_fill(need_hl, g_hl)), lam)             # hoà -> ít lệch chuẩn hơn
            if best_key is None or key < best_key:
                best, best_key = e, key
    return swp.clean_effort(best, 5, school) if best else None


def standard_effort(cs: dict, ck: str) -> dict | None:
    """Giáo án chuẩn cho MỌI Cấp: mỗi buổi rải công sức ĐÚNG theo hướng lý tưởng của trường phái ở Cấp hiện tại
    (SCHOOL_IDEAL / _S2 / _S3 / _S4 / _S5 qua swp._stage_cfg). Hướng chuẩn khớp tuyệt đối nên tốc độ XP tối đa.
    Lưu ý Cấp 4~5: Phá Khuôn tích CHẬM NHẤT khi luyện đúng chuẩn (đổi lại XP nhanh nhất). None nếu không có dữ liệu."""
    stage = int(cs.get("stage") or 1)
    school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
    ideal = swp._stage_cfg(stage, school)["ideal"].get(ck)
    return swp.clean_effort(ideal, stage, school) if ideal else None


def hunger_block(h: float, t: float) -> str | None:
    """Đói/Khát hiện tại -> lý do NÊN NGHỈ (None = luyện được). Hàm thuần.
    Luyện tay không bị chặn (settle_training chỉ kẹp sàn 0), nhưng auto không được tự đẩy người chơi
    tới vùng nguy hiểm: chỉ luyện nếu SAU buổi tệ nhất vẫn còn >= CRITICAL_THRESHOLD."""
    need_h = hunger.CRITICAL_THRESHOLD + max(hunger.TRAIN_HUNGER_DRAIN.values())
    need_t = hunger.CRITICAL_THRESHOLD + max(hunger.TRAIN_THIRST_DRAIN.values())
    low = []
    if h < need_h:
        low.append(f"🍗 Đói còn {h:.0f}%")
    if t < need_t:
        low.append(f"💧 Khát còn {t:.0f}%")
    return " · ".join(low) or None


def enable_autotrain(bot, uid: int, ck: str, channel_id: int, style: str | None = None) -> tuple[bool, str]:
    """Bật tự luyện cho 1 trường phái (dùng chung cho lệnh !tuluyen_auto và nút Kiếm Đạo). Hàm đồng bộ, KHÔNG gửi tin.
    style None = tự chọn: 'chuan' nếu đang tự luyện (hoặc Cấp 5+), ngược lại 'lap'. Trả (ok, thông báo)."""
    from cogs import sword_path as sw_cog
    rec = swp.get_record(bot, uid, create=False)
    cs = ((rec or {}).get("classes") or {}).get(ck)
    if not cs:
        return False, "❌ Bạn chưa bắt đầu luyện trường phái này."
    stage = int(cs.get("stage") or 1)
    src = cs.get("source") or {"kind": "self"}
    if style is None:
        style = "chuan" if (src.get("kind") == "self" or stage >= 5) else "lap"
    if style == "phakhuon":
        if stage != 4:
            return False, "❌ Chế độ `phakhuon` chỉ dùng ở Cấp 4 (Siêu Cấp). Dùng `chuan` ở Cấp khác."
        if src.get("kind") != "self":
            return False, "❌ Đang học theo thầy/giáo án — `phakhuon` chỉ áp cho tự luyện. Chuyển sang tự luyện trước."
        if pha_khuon_effort(cs, rec.get("talent"), ck) is None:
            return False, "❌ Không có công thức Phá Khuôn cho lưu phái này. Dùng `chuan`."
    elif style == "bu_thanh":
        if stage not in (5, 6):
            return False, "❌ Chế độ `bu_thanh` chỉ dùng ở Cấp 5 (Vương Cấp) và Cấp 6 (Thánh Cấp). Dùng `chuan` ở Cấp khác."
        if bu_thanh_effort(cs, rec.get("talent"), ck) is None:
            return False, "❌ Không có công thức bù thanh cho lưu phái này. Dùng `chuan`."
    elif style == "bi_ky":
        if stage != 6:
            return False, "❌ Chế độ `bi_ky` chỉ dùng ở Cấp 6 (Thánh Cấp). Dùng `bu_thanh` hoặc `chuan` ở Cấp khác."
        if focus_art_effort(cs, rec.get("talent"), ck) is None:
            return False, "❌ Không có công thức dồn bí kỹ cho lưu phái này. Dùng `bu_thanh`."
    elif style == "chuan":
        if src.get("kind") != "self" and stage < 5:
            return False, "❌ Đang học theo thầy/giáo án — giáo án chuẩn chỉ áp cho tự luyện. Chuyển sang tự luyện trước."
    elif src.get("kind") == "self" or stage >= 5:
        if swp.clean_effort(cs.get("last_self_effort"), stage, cs.get("school")) is None:
            return False, ("❓ Chưa có công thức tự luyện hợp lệ ở Cấp này — hãy tự luyện tay một buổi "
                           "(nói rõ luyện phần nào) rồi bật lại.")
    # runs/gained/msg: bộ đếm cho tin nhắn trạng thái tự cập nhật (xem _show).
    cs["autotrain"] = {"channel": int(channel_id), "style": style, "runs": 0, "gained": 0.0, "msg": None}
    save_state(bot)
    bu_how = ("nghiêng về các bí kỹ còn thiếu cho đỉnh Thánh Cấp" if stage == 6
              else "nghiêng về điều kiện còn thiếu cho Thử Thánh (Dã Tính / Hợp Lưu / bí kỹ)")
    how = {"chuan": "theo giáo án chuẩn", "phakhuon": "theo công thức Phá Khuôn (lệch chuẩn nhẹ)",
           "bu_thanh": bu_how,
           "bi_ky": "dồn hết công sức vào bí kỹ bắt buộc còn dang dở (vd Bác Đoạt Kiếm Giới)"}.get(style, "lặp lại cách luyện lần trước của bạn")
    return True, (f"▶️ Bật tự luyện **{sw_cog._short_name(ck)}**: mỗi khi hết cooldown tôi luyện {how}. "
                  "Sẽ tự dừng và báo khi cần bạn quyết định (đổi Cấp, chọn lưu phái, Tranh Danh).")


def disable_autotrain(bot, uid: int, ck: str) -> bool:
    """Tắt tự luyện. True nếu trước đó đang bật."""
    rec = swp.get_record(bot, uid, create=False)
    cs = ((rec or {}).get("classes") or {}).get(ck)
    was_on = bool(cs and cs.get("autotrain"))
    if cs is not None:
        cs["autotrain"] = None
        save_state(bot)
    return was_on


class SwordAutoTrain(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._busy: set[tuple[int, str]] = set()      # (uid, class) đang chạy 1 buổi -> không chồng buổi
        self._tasks: set[asyncio.Task] = set()
        self._img: dict[tuple[int, str], discord.Message] = {}   # gif buổi trước, xoá trước khi gửi gif mới

    async def cog_load(self) -> None:
        self._loop.start()

    async def cog_unload(self) -> None:
        self._loop.cancel()
        for t in list(self._tasks):
            t.cancel()

    # ---- bật / tắt ------------------------------------------------------
    @commands.hybrid_command(name="tuluyen_auto", description="Bật/tắt tự luyện kiếm (lặp lại cách luyện lần trước của bạn)")
    async def tuluyen_auto(self, ctx: commands.Context, mode: str = "on", style: str = "lap", class_key: str | None = None):
        from cogs import sword_path as sw_cog
        uid, bot = ctx.author.id, self.bot
        rec = swp.get_record(bot, uid, create=False)
        if class_key is None and style.lower() not in ("lap", "lặp", "chuan", "chuẩn", "plan", "phakhuon", "phá_khuôn", "pk", "bu_thanh", "bù_thanh", "bu", "bi_ky", "bí_kỹ", "bac_doat", "bd"):
            class_key, style = style, "lap"      # `off katana` / `on longsword` (bỏ trống kiểu) -> đó là trường phái.
        ck = class_key or sw_cog._default_class(bot, uid)
        cs = ((rec or {}).get("classes") or {}).get(ck)
        if not cs:
            return await ctx.send("❌ Bạn chưa bắt đầu luyện trường phái này.")
        if mode.lower() in ("off", "tat", "tắt"):
            disable_autotrain(bot, uid, ck)
            return await ctx.send(f"⏹️ Đã tắt tự luyện **{sw_cog._short_name(ck)}**.")
        style = ("phakhuon" if style.lower() in ("phakhuon", "phá_khuôn", "pk")
                 else "bu_thanh" if style.lower() in ("bu_thanh", "bù_thanh", "bu")
                 else "bi_ky" if style.lower() in ("bi_ky", "bí_kỹ", "bac_doat", "bd")
                 else "chuan" if style.lower() in ("chuan", "chuẩn", "plan") else "lap")
        _ok, msg = enable_autotrain(bot, uid, ck, ctx.channel.id, style)
        await ctx.send(msg)

    # ---- 💰 [Admin] cấp/trừ Goll ---------------------------------------------
    @commands.hybrid_command(name="goll_give", description="[Admin] Cấp (hoặc trừ nếu số âm) Goll cho một người chơi")
    @discord.app_commands.describe(member="Người nhận", amount="Số lượng (âm = trừ)", unit="Mệnh giá của số lượng (mặc định Vàng/Goll)")
    @commands.guild_only()
    async def goll_give(self, ctx: commands.Context, member: discord.Member, amount: int,
                        unit: Literal["dong", "bac", "vang", "bach_kim"] = "vang"):
        if not (ctx.author.guild_permissions.administrator or await self.bot.is_owner(ctx.author)):
            return await ctx.send("❌ Chỉ Admin mới dùng được lệnh này.", ephemeral=True)
        if member.bot:
            return await ctx.send("❌ Không thể cấp Goll cho bot.", ephemeral=True)
        dong = int(amount) * GOLL_UNITS[unit]
        if dong == 0:
            return await ctx.send("❌ Số lượng phải khác 0.", ephemeral=True)
        if abs(dong) > GOLL_GIVE_MAX_DONG:
            return await ctx.send(f"❌ Tối đa mỗi lần: {goll.format_goll(GOLL_GIVE_MAX_DONG)}.", ephemeral=True)
        before = goll.get_goll(self.bot, member.id)
        after = goll.add_goll(self.bot, member.id, dong)     # kẹp sàn 0, không cho ví âm
        save_state(self.bot)
        applied = after - before
        verb = "cấp" if dong > 0 else "trừ"
        note = ""
        if dong < 0 and applied != dong:
            note = f"\n⚠️ Ví không đủ nên chỉ trừ được **{goll.format_goll(-applied)}** (ví về 0)."
        log.info("[goll_give] %s (%s) %s %s đồng cho %s (%s): %s -> %s", ctx.author, ctx.author.id, verb, dong, member, member.id, before, after)
        await ctx.send(f"💰 Đã {verb} **{goll.format_goll(abs(dong))}** {'cho' if dong > 0 else 'của'} {member.mention}.\n"
                       f"Số dư: {goll.format_goll(before)} → **{goll.format_goll(after)}**{note}",
                       allowed_mentions=discord.AllowedMentions.none())

    # ---- vòng nền -------------------------------------------------------
    @tasks.loop(seconds=TICK_SECONDS)
    async def _loop(self):
        store = swp._store(self.bot)
        for uid, rec in list(store.items()):
            for ck, cs in list((rec.get("classes") or {}).items()):
                if not cs.get("autotrain"):
                    continue
                key = (int(uid), ck)
                if key in self._busy:
                    continue
                if swp.cooldown_remaining(self.bot, key[0], ck) > 0:
                    continue
                self._busy.add(key)
                t = asyncio.create_task(self._session(key))
                self._tasks.add(t)
                t.add_done_callback(self._tasks.discard)

    @_loop.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()

    async def _session(self, key: tuple[int, str]) -> None:
        try:
            await self._run_one(*key)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("[sword_autotrain] lỗi khi tự luyện uid=%s class=%s", *key)
        finally:
            self._busy.discard(key)

    # ---- gửi / sửa tin --------------------------------------------------
    def _channel(self, auto: dict):
        return self.bot.get_channel(int(auto.get("channel") or 0))

    async def _notify(self, auto: dict, text: str) -> None:
        ch = self._channel(auto)
        if ch:
            try:
                await ch.send(text[:1900], allowed_mentions=discord.AllowedMentions(users=True))
            except discord.HTTPException:
                log.warning("[sword_autotrain] không gửi được thông báo", exc_info=True)

    async def _show(self, auto: dict, embed: discord.Embed) -> None:
        """SỬA tin khung luyện đang có (auto['msg']); bị xoá/không sửa được -> gửi tin mới và nhớ id."""
        ch = self._channel(auto)
        if not ch:
            return
        mid = auto.get("msg")
        if mid:
            try:
                await ch.get_partial_message(int(mid)).edit(content=None, embed=embed)
                return
            except discord.HTTPException:
                auto["msg"] = None
        try:
            m = await ch.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            auto["msg"] = m.id
        except discord.HTTPException:
            log.warning("[sword_autotrain] không gửi được khung luyện", exc_info=True)

    async def _play_story(self, auto: dict, frames: list[dict], footer: str | None) -> None:
        """Phát các khung như luyện tay: khung 1 hiện ngay, các khung sau sửa cùng tin, cách FRAME_DELAY_SECONDS."""
        from cogs import sword_path as sw_cog
        color = getattr(sw_cog, "COLOR_EQUIP", COLOR_FALLBACK)
        for i, f in enumerate(frames):
            if i:
                await asyncio.sleep(story.FRAME_DELAY_SECONDS)
            emb = discord.Embed(title=f["title"], description=f["description"], color=color)
            if i == len(frames) - 1 and footer:
                emb.set_footer(text=footer)
            await self._show(auto, emb)

    async def _send_image(self, key: tuple[int, str], auto: dict, settle: dict) -> None:
        """Gif minh hoạ như luyện tay: gửi link, tự xoá sau TRAIN_IMAGE_SECONDS. Luôn xoá gif buổi trước trước khi gửi gif mới."""
        prev = self._img.pop(key, None)
        if prev is not None:
            try:
                await prev.delete()
            except discord.HTTPException:
                pass
        img = settle.get("image")
        ch = self._channel(auto)
        if not img or not ch:
            return
        try:
            m = await ch.send(content=img.image.url, allowed_mentions=discord.AllowedMentions.none())
            await m.delete(delay=sp.TRAIN_IMAGE_SECONDS)
            self._img[key] = m
        except discord.HTTPException:
            pass

    # ---- 1 buổi ---------------------------------------------------------
    async def _run_one(self, uid: int, ck: str) -> bool:
        from cogs import sword_path as sw_cog
        bot = self.bot
        rec = swp.get_record(bot, uid, create=False) or {}
        cs = (rec.get("classes") or {}).get(ck) or {}
        auto = cs.get("autotrain")
        if not auto:
            return False
        if uid in ps._active_set(bot):                        # đang combat: bỏ qua lượt này.
            return False
        if ps._active_babel_run(bot, int(auto.get("channel") or 0)):   # Tháp ở kênh đã bật: bỏ qua.
            return False
        if swp.cooldown_remaining(bot, uid, ck) > 0:
            return False
        name = sw_cog._short_name(ck)

        # Đói/Khát: tạm nghỉ (KHÔNG tắt auto) tới khi người chơi ăn uống; báo đúng 1 lần mỗi đợt nghỉ.
        h_now, t_now = hunger.get_state(bot, uid)
        low = hunger_block(h_now, t_now)
        if low:
            if not auto.get("resting"):
                auto["resting"] = True
                auto["msg"] = None
                save_state(bot)
                await self._notify(auto, f"<@{uid}> ⏸️ Tự luyện **{name}** tạm nghỉ: {low}. "
                                         "Ăn uống xong tôi tự luyện tiếp.")
            return False
        if auto.get("resting"):
            auto["resting"] = False
            auto["msg"] = None                                # ăn xong: khung luyện mới nằm dưới thông báo nghỉ.

        stage = int(cs.get("stage") or 1)
        src = cs.get("source") or {"kind": "self"}
        effort = None
        if auto.get("style") == "phakhuon":
            effort = (await asyncio.to_thread(pha_khuon_effort, cs, rec.get("talent"), ck)) if src.get("kind") == "self" else None
            if effort is None:                                # lên Cấp 5 / đổi nguồn: công thức Cấp 4 hết hiệu lực -> dừng.
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện (Phá Khuôn) **{name}** đã dừng: chỉ áp dụng cho Cấp 4 + tự luyện. "
                                         "Hãy bật lại bằng `chuan` hoặc `lap`.")
                return False
        elif auto.get("style") == "bu_thanh":
            effort = await asyncio.to_thread(bu_thanh_effort, cs, rec.get("talent"), ck)
            if effort is None:                                # lên Cấp 7 / đổi Cấp: công thức hết hiệu lực -> dừng.
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện (bù thanh) **{name}** đã dừng: chỉ áp dụng cho Cấp 5-6. "
                                         "Hãy bật lại bằng `chuan` hoặc `lap`.")
                return False
        elif auto.get("style") == "bi_ky":
            effort = await asyncio.to_thread(focus_art_effort, cs, rec.get("talent"), ck)
            if effort is None:                                # lên Cấp 7 / đổi Cấp: công thức hết hiệu lực -> dừng.
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện (dồn bí kỹ) **{name}** đã dừng: chỉ áp dụng cho Cấp 6. "
                                         "Hãy bật lại bằng `bu_thanh`, `chuan` hoặc `lap`.")
                return False
        elif auto.get("style") == "chuan":
            if src.get("kind") != "self" and stage < 5:       # đang học theo thầy/giáo án: effort bị bỏ qua -> dừng, không luyện bừa.
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện (giáo án chuẩn) **{name}** đã dừng: "
                                         "đang học theo thầy/giáo án, không phải tự luyện. Hãy chọn lại cách luyện.")
                return False
            school = cs.get("school") or sp.DEFAULT_SWORD_SCHOOL
            if sword_plan is not None:
                # next_effort() gọi recommend*() (lưới ~1000 tổ hợp, lần đầu chậm; sau đó có cache) -> chạy thread.
                raw_eff = await asyncio.to_thread(sword_plan.next_effort, cs, rec.get("talent") or sp.DEFAULT_TALENT, ck)
                effort = swp.clean_effort(raw_eff, stage, school) if raw_eff else None
            if effort is None:                                # thiếu sword_plan / không tính được: luyện đúng hướng chuẩn.
                effort = standard_effort(cs, ck)
            if effort is None:
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện (giáo án chuẩn) **{name}** đã dừng: "
                                         "không tìm thấy hướng chuẩn cho trường phái này. Hãy tự luyện tay.")
                return False
        elif src.get("kind") == "self" or stage >= 5:
            effort = swp.clean_effort(cs.get("last_self_effort"), stage, cs.get("school"))
            if effort is None:                                # công thức hết hiệu lực -> dừng, không đoán.
                cs["autotrain"] = None
                save_state(bot)
                await self._notify(auto, f"⏹️ Tự luyện **{name}** đã dừng: chưa có công thức hợp lệ ở Cấp này. "
                                         "Hãy tự luyện tay một buổi rồi bật lại.")
                return False

        log_before = dict(cs.get(sw_cog._log_key(stage)) or {})   # story_frames cần để tính công sức vừa cộng
        mastery_before = sw_cog.snapshot_mastery(bot, uid, ck)
        res = swp.try_train(bot, uid, ck, effort=effort)
        if not res["ok"]:
            if res["reason"] == "cooldown":
                return False
            if res["reason"] == "not_enough_stamina":         # nghỉ chờ Thể Lực hồi, KHÔNG tắt tự luyện (báo 1 lần)
                if not auto.get("resting_stamina"):
                    auto["resting_stamina"] = True
                    save_state(bot)
                    await self._notify(auto, f"<@{uid}> ⏸️ Tự luyện **{name}** tạm nghỉ: không đủ Thể Lực "
                                             f"(cần {res.get('cost')}, còn {res.get('stamina_now')}). Hồi xong tôi tự luyện tiếp.")
                return False
            cs["autotrain"] = None                            # lý do khác (sai Cấp, thiếu điều kiện...): dừng.
            save_state(bot)
            await self._notify(auto, f"⏹️ Tự luyện **{name}** đã dừng: {sw_cog._REASON_TEXT.get(res['reason'], res['reason'])}")
            return False

        auto["resting_stamina"] = False
        settle = sw_cog.settle_training(bot, uid, ck, res, mastery_before)   # trừ Đói/Khát như luyện tay.
        auto["runs"] = int(auto.get("runs") or 0) + 1
        auto["gained"] = float(auto.get("gained") or 0.0) + float(res.get("gained") or 0.0)
        why = pause_reason(res, cs)
        if why:
            cs["autotrain"] = None
        save_state(bot)                                       # lưu TRƯỚC khi phát khung: lỗi hiển thị cũng không mất tiến độ.
        god_seated = res.get("god_seated") or None            # 👑 Thánh lên ngai ngay trong buổi tự luyện (ghế trống / lễ kế vị)

        try:
            frames = sw_cog.story_frames(bot, uid, ck, res, log_before, settle=settle, stage=stage)
        except Exception:
            log.exception("[sword_autotrain] không dựng được khung luyện uid=%s class=%s", uid, ck)
            frames = [{"title": f"🤖 {name} tự luyện",
                       "description": f"▲ +{res['gained']:.1f}"
                                      + (f" ({res.get('progress') or 0:.0f}/{res['required']:.0f})" if res.get("required") is not None else "")
                                      + "\n"
                                      f"{settle.get('costs_line') or ''}", "footer": None}]
        how = {"chuan": "giáo án chuẩn", "phakhuon": "công thức Phá Khuôn", "bu_thanh": "bù bí kỹ đỉnh Thánh" if stage == 6 else "bù thanh Thử Thánh", "bi_ky": "dồn bí kỹ"}.get(auto.get("style"), "lặp công thức")
        bars_note = None if why else saint_bars_note(cs)
        footer = None if why else (f"🤖 Tự luyện ({how}) · buổi {auto['runs']} (+{auto['gained']:.0f}) · "
                                   + (f"{bars_note} · " if bars_note else "")
                                   + f"tắt: !tuluyen_auto off {ck}")
        try:
            await self._play_story(auto, frames, footer)
        except discord.HTTPException:
            log.warning("[sword_autotrain] phát khung luyện lỗi", exc_info=True)

        if god_seated:
            try:
                from cogs import sword_path_god as god_ui     # import trễ: giống sw_cog, tránh vòng import
                text = god_ui.seated_text(god_seated)
                if text:
                    await self._notify(auto, text)
            except Exception:
                log.exception("[sword_autotrain] không báo được lễ lên ngai uid=%s", uid)

        # 🌟 Khai mở Bí Kỹ Tối Thượng (Cấp 5/6): khung luyện bị buổi sau ghi đè sau vài giây nên dòng "đã làm chủ"
        # trong khung dễ bị bỏ lỡ -> gửi thêm 1 tin RIÊNG có ping, KHÔNG bị ghi đè. Bí kỹ tặng sẵn (seed) không nằm
        # trong arts_mastered_now nên không báo.
        for art_name in res.get("arts_mastered_now") or ():
            await self._notify(auto, f"<@{uid}> 🌟 **Khai mở bí kỹ!** Qua **{auto['runs']}** buổi tự luyện **{name}**, "
                                     f"bạn đã làm chủ bí kỹ **{art_name}**.")

        if why:                                               # tới "cửa" cần người chơi: tin riêng có ping, khung kế tiếp nằm dưới.
            auto["msg"] = None
            await self._notify(auto, f"<@{uid}> ⏹️ Tự luyện **{name}** dừng sau **{auto['runs']}** buổi. {why}")
            return True
        save_state(bot)                                       # lưu id tin khung luyện (auto['msg']).
        await self._send_image(key=(uid, ck), auto=auto, settle=settle)
        return True


async def setup(bot: commands.Bot):
    await bot.add_cog(SwordAutoTrain(bot))