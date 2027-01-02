"""core/slot_phase.py

Ô Hành Động CỦA QUÁI + SPEED TỪNG Ô + luật "chênh tốc quá cao -> một chiều". Thuần Python (không import
discord/battle), test riêng được: `python core/slot_phase.py`.

SỐ Ô CỦA QUÁI (cùng công thức Solo của core/action_slots.py: Turn 1 = 1 Ô, +1 Ô mỗi Turn) nhưng TRẦN RIÊNG:
    - Quái thường (id đi dungeon): tối đa ENEMY_SLOT_CAP_NORMAL = 3 Ô.
    - Boss: BOSS_SLOT_CAP_BY_KEY[id_key], chưa khai báo -> BOSS_SLOT_CAP_DEFAULT (4). Boss có thể 4-7 Ô tuỳ id.
    - Phần Thân của Boss (Cánh Tay...): 1 Ô.

SPEED TỪNG Ô: mỗi Ô tung 1 số nguyên trong khoảng Speed của Identity MỖI TURN (Ô khác nhau của cùng 1 người
có thể có Speed khác nhau, như game thật). Khoảng Speed lấy theo thứ tự:
    SPEED_RANGE_BY_KEY[id_key]  ->  chuỗi identity.speed dạng "Speed gốc 2-4"  ->  DEFAULT_SPEED_RANGE.
⚠️ Identity hiện chỉ có chuỗi mô tả ("15% extra turn"), KHÔNG có Speed số — nên đa số id đang dùng
DEFAULT_SPEED_RANGE. Điền SPEED_RANGE_BY_KEY theo thẻ thật khi có.

NHẮM THEO Ô: mỗi hành động của Quái mang `target_id` (người) + `target_slot` (Ô của người đó, 0-based). Người chơi
nhắm Ô k của mình vào (Quái, Ô j của Quái) bằng `!aim` hoặc gõ `!skill X 2.3` (Quái 2, Ô 3). Hai Ô chỉ Clash khi
NHẮM NGƯỢC NHAU (Ô k của bạn -> Ô j của Quái VÀ Ô j đó -> Ô k của bạn) và Speed không chênh quá cao.

NHẮM ĐA CHIỀU (CHẶN HỘ): Ô k của bạn có thể nhắm đúng Ô Quái đang đánh một Ô KHÁC của bạn (hoặc đồng đội). Nếu Ô k NHANH
HƠN Ô Quái đó (Speed lớn hơn hẳn) thì Ô k "chặn hộ": đòn đó bị kéo sang Clash với Ô k, Ô kia không bị đánh. Chậm hơn hoặc
bằng -> không chặn được, Ô k đánh một chiều. NGƯỢC LẠI (ENEMY_INTERCEPT): Ô Quái đang nhắm Ô k mà nhanh hơn Ô k thì nó giành
Clash với Ô k, đòn Ô k định đánh sang Ô Quái khác bị chặn.

LUẬT CHÊNH TỐC: 2 Ô đang NHẮM NHAU (Clash) mà Speed chênh >= SPEED_ONE_SIDED_GAP thì KHÔNG Clash được: Ô nhanh
hơn đánh một chiều lên Ô chậm, và Ô chậm cũng đánh đòn của nó một chiều (không bên nào chặn bên nào).
"""
from __future__ import annotations

import random
import re

ENEMY_SLOT_CAP_NORMAL = 3
BOSS_SLOT_CAP_DEFAULT = 4
BOSS_SLOT_CAP_BY_KEY: dict[str, int] = {
    # Số Ô boss do MÌNH chia theo độ mạnh/độ "boss" của từng id (không phải số trên wiki — wiki không có số Ô boss
    # cho identity người chơi). Sửa tại đây nếu muốn khác. Id không khai báo -> BOSS_SLOT_CAP_DEFAULT (4).
    "the black silence": 7,
    "angelica": 6,
    "mortenax blade": 5,
    "ryoshu blade": 5,
    "the thumb nursefather - rodion": 5,
    "the index nursefather - rien": 5,
    "garion": 5,
    "vergilius": 3,
    "arbiter - garion": 5,
    "color fixer - kali": 5,
}
BOSS_SLOT_CAP_MAX = 7

DEFAULT_SPEED_RANGE = (2, 6)
SPEED_RANGE_BY_KEY: dict[str, tuple[int, int]] = {
    "in the name of love and hate - don quixote": (4, 7),   # 💗 QoH wiki Uptie IV 4~7
    "the index proxy - don quixote": (3, 6),   # wiki Uptie IV 3~6 (Faith +1 / Shin +2: cộng qua don_state.speed_bonus)
    # Speed (uptie tối đa) lấy từ limbuscompany.wiki.gg/wiki/List_of_Identities/Data
    "solemn lament": (3, 8),                 # Lobotomy E.G.O::Solemn Lament Yi Sang
    "ardor blossom": (3, 7),                 # LCE E.G.O::Ardor Blossom Star Faust
    "heishou pack mao branch adept - faust": (4, 7),            # Heishou Pack - Mao Branch Adept Faust
    "contempt awe": (4, 7),                  # N Corp. E.G.O::Contempt, Awe Ryōshū
    "sancho": (4, 7),                        # The Manager of La Manchaland Don Quixote
    "the sword sharpened with tears - rodion": (4, 7),   # 🗡️ Rodion Sword wiki Uptie IV 4~7 (= sword_rodion_kit.SPEED); thiếu dòng này thì rơi về DEFAULT (2, 6)
    "the index nursefather - rien": (1, 2),  # wiki Rien/Enemy: boss Speed 1~2 (KHÔNG phải thẻ Identity người chơi 3~8)
    "garion": (2, 7),
    "vergilius": (6, 8),
    "arbiter - garion": (2, 7),
    "color fixer - kali": (1, 7),
    "shi faust": (3, 7),                     # Shi Assoc. East Section 3 Faust
    # CHƯA tra được (bảng wiki bị cắt): talisman, butler, priest, ryoshu blade, the thumb nursefather - rodion
    # -> đang dùng DEFAULT_SPEED_RANGE. Điền khi có số.
}
# ⚠️ Wiki KHÔNG có luật "chênh tốc >= N thì Clash thành một chiều": hai Ô nhắm nhau thì luôn Clash được, Speed chỉ
# quyết định THỨ TỰ (nhanh trước) và việc Ô nhanh hơn có thể chặn/Clash đòn nhắm vào đồng đội. Nên mặc định TẮT
# (99). Muốn bật luật nhà thì đặt lại 3 (hoặc số bạn thích).
SPEED_ONE_SIDED_GAP = 99
# Ô Quái NHANH HƠN Ô của bạn đang nhắm Ô đó thì giành Clash, chặn đòn bạn định đánh sang Ô Quái khác (đối xứng với CHẶN HỘ).
# Đặt False nếu muốn "Ô bạn nhắm đâu là đánh đó".
ENEMY_INTERCEPT = True

_RANGE_RE = re.compile(r"(\d+)\s*-\s*(\d+)")


def enemy_slot_cap(id_key: str | None, *, is_boss: bool = False, is_boss_part: bool = False) -> int:
    if is_boss_part:
        return 1
    if is_boss:
        return max(1, min(BOSS_SLOT_CAP_MAX, int(BOSS_SLOT_CAP_BY_KEY.get(id_key or "", BOSS_SLOT_CAP_DEFAULT))))
    return ENEMY_SLOT_CAP_NORMAL


def enemy_slots_for_turn(turn: int, cap: int) -> int:
    """Turn 1 = 1 Ô, mỗi Turn +1, dừng ở `cap`."""
    return max(1, min(int(cap), int(turn)))


def speed_range(id_key: str | None, identity=None) -> tuple[int, int]:
    if id_key in SPEED_RANGE_BY_KEY:
        lo, hi = SPEED_RANGE_BY_KEY[id_key]
        return int(lo), int(max(lo, hi))
    m = _RANGE_RE.search(str(getattr(identity, "speed", "") or ""))
    if m and "extra turn" not in str(identity.speed):
        lo, hi = int(m.group(1)), int(m.group(2))
        return min(lo, hi), max(lo, hi)
    return DEFAULT_SPEED_RANGE


def roll_slot_speeds(n: int, id_key: str | None, identity=None, rng=None, bonus: int = 0) -> list[int]:
    """Speed của `n` Ô trong turn này (mỗi Ô tung riêng). `bonus` = Haste/Bind cộng vào mọi Ô, tối thiểu 1."""
    rng = rng or random
    lo, hi = speed_range(id_key, identity)
    speeds = [max(1, rng.randint(lo, hi) + bonus) for _ in range(max(0, n))]
    if speeds and id_key == "color fixer - kali":   # The Strongest: Ô chậm nhất lên tối đa
        speeds[speeds.index(min(speeds))] = max(1, hi + bonus)
    return speeds


def speed_allows_clash(speed_a: int | None, speed_b: int | None, gap: int = SPEED_ONE_SIDED_GAP) -> bool:
    """False nếu chênh tốc quá cao (>= gap) -> không Clash, cả hai đánh một chiều. Thiếu Speed -> cho Clash."""
    if speed_a is None or speed_b is None:
        return True
    return abs(int(speed_a) - int(speed_b)) < gap


def faster_side(speed_a: int, speed_b: int) -> str:
    return "a" if speed_a > speed_b else "b" if speed_b > speed_a else "tie"


# ---------------------------------------------------------------------------
# NHẮM THEO Ô (thuần logic)
# ---------------------------------------------------------------------------
_AIM_RE = re.compile(r"\s*(\d+)\s*(?:[.:/]\s*(\d+))?\s*$")


def parse_enemy_slot(text) -> tuple[int | None, int | None]:
    """"2" -> (2, None); "2.3" / "2:3" -> (2, 2)  (Quái 2, Ô 3 hiển thị 1-based -> Ô 0-based = 2). Sai -> (None, None)."""
    m = _AIM_RE.match(str(text))
    if not m:
        return None, None
    slot = int(m.group(2)) - 1 if m.group(2) else None
    return int(m.group(1)), (max(0, slot) if slot is not None else None)


def pick_enemy_slot(n_slots: int, used, aimed=(), mutual=(), reserved=()) -> int | None:
    """Ô nào của Quái ra đòn ở vòng này. Thứ tự: (1) Ô người chơi NHẮM rõ ràng (theo Speed), (2) Ô đang nhắm ngược lại
    Ô của bạn (tự ghép Clash), (3) Ô chưa dùng nhỏ nhất. `reserved` = Ô đã được MỘT Ô KHÁC của bạn nhắm rõ ràng (giữ chỗ
    cho Ô đó chặn/Clash) -> bước (2)/(3) bỏ qua. Nhiều Ô cùng nhắm 1 Ô Quái: Ô đến trước ăn Clash, Ô đến sau KHÔNG bị
    đẩy sang Ô khác mà trả None (đánh một chiều lên Quái, như dồn đòn trong game). None nếu hết Ô."""
    for j in aimed:
        if 0 <= j < n_slots and j not in used:
            return j
    for j in mutual:
        if 0 <= j < n_slots and j not in used and j not in reserved:
            return j
    if aimed:
        return None
    for j in range(n_slots):
        if j not in used and j not in reserved:
            return j
    return None


def can_intercept(speed_fast, speed_slow) -> bool:
    """Ô có Speed `speed_fast` chặn được Ô có Speed `speed_slow` khi nhanh HƠN HẲN (bằng nhau không chặn). Thiếu Speed -> không."""
    return speed_fast is not None and speed_slow is not None and speed_fast > speed_slow


def choose_enemy_slot(n_slots: int, used, aimed=(), mutual=(), reserved=(), my_speed=None, enemy_speeds=None,
                      enemy_intercept: bool | None = None) -> tuple[int | None, str | None]:
    """Như pick_enemy_slot nhưng trả thêm LOẠI ghép: "aim" (Ô bạn nhắm) | "mutual" (Ô đang nhắm ngược lại) | "free" |
    "enemy_intercept" (Ô Quái nhanh hơn giành Clash, bỏ Ô bạn nhắm) | None. Dùng chung cho engine và bảng xem trước
    để hai bên không lệch nhau."""
    if enemy_intercept is None:
        enemy_intercept = ENEMY_INTERCEPT
    j = pick_enemy_slot(n_slots, used, aimed, mutual, reserved)
    if j is None:
        return None, None
    if j in mutual and j in aimed:
        return j, "mutual"
    if j in aimed:
        if enemy_intercept and my_speed is not None and enemy_speeds:
            fast = [m for m in mutual if 0 <= m < n_slots and m not in used and m not in reserved and m != j
                    and m < len(enemy_speeds) and can_intercept(enemy_speeds[m], my_speed)]
            if fast:
                return max(fast, key=lambda m: (enemy_speeds[m], -m)), "enemy_intercept"
        return j, "aim"
    return j, ("mutual" if j in mutual else "free")


_COVER_WORDS = {"cover", "che", "chan", "chặn", "bao", "guard"}
_SLOT_ALL = {"all", "*", "tat", "tatca", "tất", "tất_cả", "het", "hết"}
_ENEMY_DOT_RE = re.compile(r"^q?(\d+)[.:/](\d+)$")
_ENEMY_RE = re.compile(r"^q?(\d+)(?:[.:/](\d+))?$")


def parse_slot_list(tok: str, n_slots: int):
    """"1" / "1,3" / "1-3" / "all" -> danh sách Ô 0-based (không trùng, giữ thứ tự). Sai cú pháp -> None."""
    t = str(tok).strip().lower()
    if t in _SLOT_ALL:
        return list(range(n_slots))
    out: list[int] = []
    for part in t.split(","):
        m = re.fullmatch(r"(\d+)-(\d+)", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            out += list(range(min(a, b) - 1, max(a, b)))
        elif part.isdigit():
            out.append(int(part) - 1)
        else:
            return None
    seen, res = set(), []
    for k in out:
        if k not in seen:
            seen.add(k); res.append(k)
    return res or None


def parse_aim_spec(text: str, n_slots: int):
    """Cú pháp !aim ĐA CHIỀU. Nhiều mệnh đề cách nhau bằng `|` hoặc `;`. Mỗi mệnh đề là MỘT trong:
      <Ô của bạn> <Quái>[.<Ô Quái>]      VD  1 2.3  ·  1,2 2.3 (2 Ô cùng nhắm)  ·  all 2  ·  1-3 4.1
      <Quái>.<Ô Quái> <Ô của bạn>        (NGƯỢC) VD  2.3 1,2 = Ô 1 và 2 của bạn cùng nhắm Q2.Ô3
      <Quái>.<Ô Quái>                    (NGƯỢC, tự chọn Ô trống đầu tiên của bạn)
      <Ô của bạn> cover <Ô được che>     CHẶN HỘ: Ô của bạn nhắm Ô Quái đang đánh Ô kia của bạn (nhanh nhất nếu có nhiều)
                                         VD  1 cover 3 · 1,2 chan 3 · 1 @3 · cover 3 (tự chọn Ô trống đầu tiên)
      auto                               mỗi Ô nhắm trả lại Ô Quái đang nhắm nó
      clear [<Ô của bạn>]                bỏ nhắm (bỏ trống = tất cả)
    Trả (danh_sách_mệnh_đề, danh_sách_lỗi). Mệnh đề: {"op": "aim", "mine": [k...]|None, "eid", "es"} |
    {"op": "auto"} | {"op": "clear", "mine": [k...]|None}."""
    clauses, errors = [], []
    raw = str(text or "").lower().replace("<-", " ").replace("->", " ").replace("=>", " ").replace(">", " ").replace("=", " ")
    for part in re.split(r"[|;]", raw):
        toks = part.split()
        if not toks:
            continue
        head = toks[0]
        if head in ("auto", "tudong", "tự_động"):
            clauses.append({"op": "auto"}); continue
        if head in ("clear", "xoa", "xóa", "huy", "hủy", "bo", "bỏ"):
            mine = parse_slot_list(toks[1], n_slots) if len(toks) > 1 else None
            if len(toks) > 1 and mine is None:
                errors.append(f"`{part.strip()}`: Ô cần bỏ nhắm không hợp lệ")
            else:
                clauses.append({"op": "clear", "mine": mine})
            continue
        if head in _COVER_WORDS or (len(toks) > 1 and (toks[1] in _COVER_WORDS or toks[1].startswith("@"))):
            if head in _COVER_WORDS:
                mine, rest = None, toks[1:]
            else:
                mine, rest = parse_slot_list(head, n_slots), toks[1:]
                if mine is None:
                    errors.append(f"`{part.strip()}`: Ô của bạn không hợp lệ"); continue
            rest = [t for t in rest if t not in _COVER_WORDS]
            tgt = rest[0].lstrip("@") if rest else ""
            if not tgt.isdigit() or int(tgt) < 1:
                errors.append(f"`{part.strip()}`: thiếu Ô cần che (VD `1 cover 3`)"); continue
            clauses.append({"op": "cover", "mine": mine, "of": int(tgt) - 1})
            continue
        if _ENEMY_DOT_RE.match(head):   # NGƯỢC: Quái.Ô trước
            m = _ENEMY_RE.match(head)
            mine = None
            if len(toks) > 1:
                mine = parse_slot_list(toks[1], n_slots)
                if mine is None:
                    errors.append(f"`{part.strip()}`: Ô của bạn không hợp lệ"); continue
            clauses.append({"op": "aim", "mine": mine, "eid": int(m.group(1)), "es": int(m.group(2)) - 1})
            continue
        if len(toks) < 2:
            errors.append(f"`{part.strip()}`: thiếu mục tiêu"); continue
        mine, m = parse_slot_list(head, n_slots), _ENEMY_RE.match(toks[1])
        if mine is None or m is None:
            errors.append(f"`{part.strip()}`: không hiểu cú pháp"); continue
        clauses.append({"op": "aim", "mine": mine, "eid": int(m.group(1)),
                        "es": (int(m.group(2)) - 1) if m.group(2) else None})
    return clauses, errors


def pair_verdict(my_slot: int, enemy_target_slot, my_speed, enemy_speed, enemy_targets_me: bool = True,
                 gap: int = SPEED_ONE_SIDED_GAP) -> tuple[str, str]:
    """Kết luận cặp (Ô của bạn, Ô của Quái). Trả (mã, giải thích tiếng Việt):
    "clash" | "no_mutual" (không nhắm ngược nhau) | "speed" (chênh tốc quá cao)."""
    if not enemy_targets_me or (enemy_target_slot is not None and enemy_target_slot != my_slot):
        who = f"Ô {enemy_target_slot + 1} của bạn" if enemy_target_slot is not None and enemy_targets_me else "người khác"
        return "no_mutual", f"Ô đó nhắm {who}, không nhắm Ô {my_slot + 1} -> hai đòn đánh một chiều"
    if not speed_allows_clash(my_speed, enemy_speed, gap):
        return "speed", f"chênh tốc ⚡{my_speed} vs ⚡{enemy_speed} (>= {gap}) -> hai đòn đánh một chiều"
    return "clash", f"nhắm nhau, ⚡{my_speed} vs ⚡{enemy_speed} -> CLASH"


def format_overview(ov: dict, focus_enemy: int | None = None) -> tuple[str, list[tuple[int, str]]]:
    """Từ DungeonRun.slot_overview() -> (text Ô của bạn, [(eid, text Ô của Quái)]). Cả hai bên đều hiện Speed,
    Ô đang nhắm Ô nào, và cặp nào sẽ Clash."""
    _t = {"attack": "Đánh", "clash": "Clash", "skill": "Skill", "ego": "EGO", "block": "Thủ", "evade": "Né",
          "focus": "Tụ Lực", "frozen": "Choáng", "stagger_skip": "Choáng"}
    mine = []
    if ov.get("prescript_on_me"):   # 📜 bạn đang là Prescript's Target của Rien nào
        _who = ", ".join(f"Q{i}" for i in ov["prescript_on_me"])
        mine.append(f"📜 **Bạn là Prescript's Target** của {_who} — xu của hắn đánh bạn thành Unbreakable")
    for s in ov.get("mine", []):
        aim = f"-> Q{s['aim_enemy']}" + (f".Ô{s['aim_slot'] + 1}" if s.get("aim_slot") is not None else " (tự ghép)") \
            if s.get("aim_enemy") else "-> chưa nhắm"
        flag = f"✅ {s['plan']}" if s.get("plan") else ("✅ đã gán" if s["used"] else "⏳ trống")
        mine.append(f"**Ô {s['slot'] + 1}** ⚡{s['speed']} · {flag} · {aim}")
    enemies = []
    for e in ov.get("enemies", []):
        if focus_enemy is not None and e["id"] != focus_enemy:
            continue
        rows = []
        if e.get("prescript_target"):
            rows.append(f"📜 Prescript's Target: **{e['prescript_target']}**")
        for s in e["slots"]:
            tgt = ""
            if s.get("target_name"):
                _pm = " 📜" if e.get("prescript_target") and s["target_name"] == e["prescript_target"] else ""
                tgt = f" -> {s['target_name']}{_pm}" + (f" Ô{s['target_slot'] + 1}" if s.get("target_slot") is not None else "")
            hit = f" ⚔️ Clash với Ô {s['clash_with'] + 1} của bạn" if s.get("clash_with") is not None else ""
            rows.append(f"**Ô {s['slot'] + 1}** ⚡{s['speed']} · {_t.get(s['type'], s['type'] or '?')}{tgt}{hit}")
        enemies.append((e["id"], f"{'💠 ' if e.get('flower') else ''}**Q{e['id']} {e['name']}**\n" + "\n".join(rows)))
    return "\n".join(mine) or "(không có Ô)", enemies


_TYPE_VN = {"attack": "Đánh", "clash": "Clash", "skill": "Skill", "ego": "EGO", "block": "Thủ", "evade": "Né",
            "focus": "Tụ Lực", "frozen": "Choáng", "stagger_skip": "Choáng"}


def _tv(t) -> str:
    return _TYPE_VN.get(t, t or "?")


def _sp(x) -> str:
    return f"⚡{x}" if x is not None else "⚡?"


def _mine_pair(ov: dict, s: dict) -> dict | None:
    """Cặp Ô của bạn đang ghép (kind: clash | intercept | enemy_intercept | free). Overview cũ (chỉ có clash_with) thì suy ra."""
    if s.get("pair") is not None:
        return s["pair"]
    k = s["slot"]
    for q in ov.get("enemies", []):
        for x in q["slots"]:
            if x.get("clash_with") == k:
                kind = "clash" if x.get("target_slot") in (k, None) else "intercept"
                return {"eid": q["id"], "slot": x["slot"], "kind": kind, "speed": x.get("speed"),
                        "orig": (x.get("target_name"), x.get("target_slot"), True)}
    return None


def aim_lines(ov: dict, s: dict, by_id: dict, my_name: str = "Bạn") -> list[str]:
    """Các dòng mô tả Ô `s` của bạn đang nhắm đi đâu và kết quả (Clash / CHẶN HỘ Ô khác / bị Quái chặn / một chiều)."""
    k, eid = s["slot"], s.get("aim_enemy")
    e = by_id.get(eid) if eid else None
    if eid and e is None:
        return [f"➜ Q{eid}: đã gục / không còn Ô — hãy nhắm lại"]
    if e is None:
        return ["➜ chưa nhắm — `!aim <Ô> <Quái>.<Ô Quái>`, `!aim <Ô> cover <Ô của bạn>` (chặn hộ) hoặc `!aim auto`"]
    pair = _mine_pair(ov, s)
    j = s.get("aim_slot")
    if j is None:   # tự ghép: Ô Quái đang nhắm ngược lại Ô này
        j = pair["slot"] if pair and pair.get("eid") == eid else next(
            (x["slot"] for x in e["slots"] if x.get("clash_with") == k), None)
    es = next((x for x in e["slots"] if x["slot"] == j), None) if j is not None else None
    if es is None:
        return [f"➜ **Q{eid} {e['name']}** · tự ghép Ô"]
    lines = [f"➜ **Q{eid} {e['name']}** · Ô {j + 1} {_sp(es['speed'])} ({_tv(es['type'])})"
             + ("" if s.get("aim_slot") is not None else " *(tự ghép)*")]
    tn, ts, cw = es.get("target_name"), es.get("target_slot"), es.get("clash_with")
    kind = pair["kind"] if pair and pair.get("eid") == eid else None
    if kind == "clash":
        lines.append("⚔️ **CLASH** — hai Ô nhắm ngược nhau" + (" *(chờ bạn gán Ô này)*" if pair.get("pending") else ""))
    elif kind == "intercept":
        orig = pair.get("orig") or (tn, ts, True)
        who = f"Ô {orig[1] + 1} của bạn" if orig[2] and orig[1] is not None else (
            f"{orig[0]} Ô {orig[1] + 1}" if orig[0] and orig[1] is not None else "đồng đội")
        lines.append(f"🛡️ **CHẶN HỘ {who}** — Ô {k + 1} {_sp(s['speed'])} nhanh hơn {_sp(es['speed'])}: đòn đó kéo sang "
                     f"Clash với Ô {k + 1}, {who} không bị đánh")
    elif kind == "enemy_intercept":
        lines.append(f"⛔ **BỊ CHẶN** — Ô {pair['slot'] + 1} của Quái {_sp(pair.get('speed'))} nhanh hơn {_sp(s['speed'])}, giành Clash "
                     f"với Ô {k + 1}; đòn bạn định đánh Ô {j + 1} không tới được")
    elif cw is not None:
        lines.append(f"↔️ **Một chiều** — Ô {cw + 1} của bạn đã Clash Ô đó trước, Ô {k + 1} đánh tự do lên Quái")
    elif tn:
        where = f" Ô {ts + 1}" if ts is not None else ""
        if tn == my_name and ts is not None and ts != k:
            lines.append(f"↔️ **Một chiều** — Ô đó đang nhắm Ô {ts + 1} của bạn, nhưng Ô {k + 1} {_sp(s['speed'])} KHÔNG nhanh hơn "
                         f"{_sp(es['speed'])} nên không chặn hộ được (Ô {ts + 1} vẫn bị đánh)")
        else:
            lines.append(f"↔️ **Một chiều** — Ô đó đang nhắm **{'bạn' if tn == my_name else tn}**{where}")
    else:
        lines.append("↔️ **Một chiều** — Ô đó chưa nhắm ai")
    return lines


def _link_lines(ov: dict, my_name: str) -> list[str]:
    """Danh sách cạnh của đồ thị nhắm, MỌI hướng: Ô bạn ⇄/⇒ Ô Quái, Ô Quái → Ô bạn / đồng đội."""
    out, seen = [], set()
    for s in ov.get("mine", []):
        pair = _mine_pair(ov, s)
        me = f"Ô{s['slot'] + 1} {_sp(s['speed'])}"
        if pair:
            q = f"Q{pair['eid']}.Ô{pair['slot'] + 1} {_sp(pair.get('speed'))}"
            seen.add((pair["eid"], pair["slot"]))
            kind = pair["kind"]
            if kind == "clash":
                out.append(f"`{me}` ⇄ `{q}` — CLASH")
            elif kind == "intercept":
                orig = pair.get("orig") or (None, None, True)
                tail = f"Ô{orig[1] + 1}" if orig[2] and orig[1] is not None else (f"{orig[0]} Ô{orig[1] + 1}" if orig[0] and orig[1] is not None else "đồng đội")
                out.append(f"`{me}` 🛡️⇒ `{q}` ⇒ {tail} — CHẶN HỘ {tail}")
            elif kind == "enemy_intercept":
                out.append(f"`{q}` ⛔⇒ `{me}` — Quái nhanh hơn, chặn Ô bạn định đánh")
            elif kind == "free":
                out.append(f"`{me}` → `{q}` — một chiều")
        elif s.get("aim_enemy"):
            out.append(f"`{me}` → Q{s['aim_enemy']}" + (f".Ô{s['aim_slot'] + 1}" if s.get("aim_slot") is not None else "") + " — nhắm")
    for q in ov.get("enemies", []):
        for x in q["slots"]:
            if (q["id"], x["slot"]) in seen or not x.get("target_name"):
                continue
            tgt = f"Ô{x['target_slot'] + 1}" if x.get("target_slot") is not None else "?"
            who = tgt if x.get("target_name") == my_name else f"{x['target_name']} {tgt}"
            out.append(f"`Q{q['id']}.Ô{x['slot'] + 1} {_sp(x['speed'])}` → `{who}` — Quái đánh " + ("bạn" if x.get("target_name") == my_name else "đồng đội"))
    return out


def format_aim_map(ov: dict, my_name: str = "Bạn", focus_enemy: int | None = None):
    """SƠ ĐỒ NHẮM ĐA CHIỀU cho nhiều Quái. Trả (header, mine, enemies):
      header  — chú giải + dòng Prescript;
      mine    — [(tên_field, text)]: mục đầu "🔀 Liên kết" liệt kê MỌI cạnh (bạn → Quái, Quái → bạn, Ô bạn chặn hộ Ô bạn),
                sau đó MỖI Ô CỦA BẠN: nhắm Quái/Ô nào, Clash/chặn hộ/bị chặn/một chiều, AI ĐANG NHẮM Ô ĐÓ;
      enemies — [(eid, tên_field, text)] MỖI QUÁI: từng Ô nhắm ai, Ô nào của bạn Clash / chặn hộ / dồn thêm."""
    by_id = {e["id"]: e for e in ov.get("enemies", [])}
    head = ["⚔️ **Clash** = hai Ô nhắm ngược nhau · 🛡️ **Chặn hộ** = Ô của bạn nhắm đúng Ô Quái đang đánh Ô KHÁC của bạn "
            "(hoặc đồng đội) và NHANH HƠN nó -> đòn đó kéo sang Clash với bạn · ⛔ **Bị chặn** = Ô Quái nhanh hơn giành Clash "
            "với Ô bạn · ↔️ Một chiều · 🎯 đang nhắm bạn · ➜ nhắm tới\n"
            "Cú pháp: `!aim 1 2.3` · `!aim 1 cover 3` (Ô 1 chặn hộ Ô 3) · `!aim 2.3 1` (ngược) · `!aim auto` · `!aim clear`"]
    if ov.get("prescript_on_me"):
        head.append("📜 **Bạn là Prescript's Target** của " + ", ".join(f"Q{i}" for i in ov["prescript_on_me"])
                    + " — xu của hắn đánh bạn thành Unbreakable")
    mine = []
    links = _link_lines(ov, my_name)
    if links:
        mine.append(("🔀 Liên kết hai chiều", "\n".join(links)))
    for s in ov.get("mine", []):
        k = s["slot"]
        flag = f"✅ {s['plan']}" if s.get("plan") else ("✅ đã gán" if s.get("used") else "⏳ trống")
        lines = aim_lines(ov, s, by_id, my_name)
        incoming = []   # mọi Ô Quái đang nhắm ĐÚNG Ô này của bạn
        for q in ov.get("enemies", []):
            for x in q["slots"]:
                if x.get("target_name") == my_name and x.get("target_slot") == k:
                    tag = f"Q{q['id']}.Ô{x['slot'] + 1} {_sp(x['speed'])} ({_tv(x['type'])})"
                    xp = x.get("pair")
                    cw = x.get("clash_with")
                    if xp and xp.get("kind") == "intercept" and xp.get("k") != k:
                        tag += f" 🛡️ Ô {xp['k'] + 1} chặn hộ"
                    elif xp is None and cw is not None and cw != k:
                        tag += f" 🛡️ Ô {cw + 1} chặn hộ"
                    elif xp and xp.get("kind") == "enemy_intercept":
                        tag += " ⛔ chặn Ô bạn khác"
                    incoming.append(tag)
        if incoming:
            lines.append("🎯 Đang bị nhắm bởi: " + " · ".join(incoming))
        covering = [o["slot"] + 1 for o in ov.get("mine", [])
                    if o["slot"] != k and (o.get("pair") or {}).get("kind") == "intercept"
                    and (o["pair"].get("orig") or (None, None, False))[2] and (o["pair"]["orig"][1] == k)]
        if covering:
            lines.append("🛡️ Được che bởi: " + ", ".join(f"Ô {c}" for c in covering))
        mine.append((f"🧍 Ô {k + 1} {_sp(s['speed'])} · {flag}", "\n".join(lines)))
    enemies = []
    for q in ov.get("enemies", []):
        if focus_enemy is not None and q["id"] != focus_enemy:
            continue
        rows = []
        if q.get("prescript_target"):
            rows.append(f"📜 Prescript's Target: **{q['prescript_target']}**")
        for x in q["slots"]:
            tn, ts, cw = x.get("target_name"), x.get("target_slot"), x.get("clash_with")
            xp = x.get("pair")
            if xp is None and cw is not None:
                xp = {"k": cw, "kind": "clash" if ts in (cw, None) or tn != my_name else "intercept"}
            tgt = "chưa nhắm"
            if tn:
                tgt = ("**bạn**" if tn == my_name else tn) + (f" Ô {ts + 1}" if ts is not None else "")
                if q.get("prescript_target") and tn == q["prescript_target"]:
                    tgt += " 📜"
            kind = xp["kind"] if xp else None
            if kind == "clash":
                mark = f" ⚔️ Clash ↔ Ô {xp['k'] + 1} của bạn"
            elif kind == "intercept":
                mark = f" 🛡️ Ô {xp['k'] + 1} của bạn CHẶN HỘ" + (f" (đòn nhắm Ô {ts + 1})" if ts is not None else "")
            elif kind == "enemy_intercept":
                mark = f" ⛔ nhanh hơn, giành Clash với Ô {xp['k'] + 1} của bạn"
            elif kind == "free":
                mark = f" ↔️ Ô {xp['k'] + 1} của bạn nhắm nhưng đánh một chiều"
            elif tn == my_name:
                mark = " 🎯 nhắm bạn (một chiều)"
            elif tn:
                mark = " ↔️ nhắm người khác"
            else:
                mark = ""
            extra = [c for c in (x.get("claimed_by") or []) if not xp or c != xp.get("k")]
            if extra:
                mark += " · dồn thêm: " + ", ".join(f"Ô {c + 1}" for c in extra) + " (đánh tự do)"
            if x.get("ally_claims"):
                mark += " · đồng đội nhắm: " + ", ".join(f"{n} Ô {c + 1}" for n, c in x["ally_claims"])
            rows.append(f"**Ô {x['slot'] + 1}** {_sp(x['speed'])} · {_tv(x['type'])} ➜ {tgt}{mark}")
        _by = (" 📜 " + " & ".join(q["prescript_by"])) if q.get("prescript_by") else ""   # Rien/Don nào đang nhắm Quái này
        enemies.append((q["id"], f"{'💠 ' if q.get('flower') else ''}👹 Q{q['id']} {q['name']}{_by}", "\n".join(rows) or "—"))
    return "\n".join(head), mine, enemies


if __name__ == "__main__":
    assert enemy_slots_for_turn(1, 3) == 1 and enemy_slots_for_turn(2, 3) == 2 and enemy_slots_for_turn(9, 3) == 3
    assert enemy_slot_cap("x") == 3 and enemy_slot_cap("x", is_boss=True) == 4
    assert enemy_slot_cap("x", is_boss_part=True) == 1 and enemy_slot_cap("x", is_boss=True, is_boss_part=True) == 1
    BOSS_SLOT_CAP_BY_KEY["big"] = 9
    assert enemy_slot_cap("big", is_boss=True) == 7  # kẹp theo trần 7
    class I: speed = "Chậm (Speed gốc 2-4, không có lượt phụ)"
    class J: speed = "15% extra turn"
    assert speed_range("zz", I) == (2, 4) and speed_range("zz", J) == DEFAULT_SPEED_RANGE
    sp = roll_slot_speeds(50, "zz", I)
    assert len(sp) == 50 and all(2 <= s <= 4 for s in sp)
    assert all(s >= 1 for s in roll_slot_speeds(20, "zz", I, bonus=-9))
    assert speed_allows_clash(5, 3, 3) and not speed_allows_clash(7, 3, 3) and not speed_allows_clash(3, 6, 3)
    assert speed_allows_clash(9, 1)  # mặc định tắt: chênh bao nhiêu vẫn Clash
    assert speed_allows_clash(None, 3, 3)
    assert faster_side(5, 3) == "a" and faster_side(3, 5) == "b" and faster_side(4, 4) == "tie"
    assert parse_enemy_slot("2") == (2, None) and parse_enemy_slot("2.3") == (2, 2) and parse_enemy_slot("4:1") == (4, 0)
    assert parse_enemy_slot("x") == (None, None) and parse_enemy_slot("2.") == (None, None)
    assert pick_enemy_slot(3, set(), aimed=[2], mutual=[1]) == 2          # ưu tiên Ô được nhắm
    assert pick_enemy_slot(3, {2}, aimed=[2], mutual=[1]) == 1            # Ô nhắm đã dùng -> Ô nhắm ngược
    assert pick_enemy_slot(3, {1, 2}, mutual=[1]) == 0 and pick_enemy_slot(2, {0, 1}) is None
    assert pair_verdict(0, 0, 4, 5)[0] == "clash" and pair_verdict(0, 1, 4, 5)[0] == "no_mutual"
    assert pair_verdict(0, 0, 7, 3, gap=3)[0] == "speed" and pair_verdict(0, 0, 7, 3)[0] == "clash" and pair_verdict(0, None, 4, 4, enemy_targets_me=False)[0] == "no_mutual"
    ov = {"mine": [{"slot": 0, "speed": 4, "used": False, "aim_enemy": 2, "aim_slot": 1}],
          "enemies": [{"id": 2, "name": "Quái", "slots": [{"slot": 1, "speed": 5, "type": "attack", "target_name": "Rien",
                       "target_slot": 0, "clash_with": 0}]}]}
    m, es = format_overview(ov)
    ov["prescript_on_me"] = [2]; ov["enemies"][0]["prescript_target"] = "Rien"; ov["enemies"][0]["flower"] = True
    m2, es2 = format_overview(ov)
    assert "Prescript's Target" in m2 and "📜 Prescript's Target: **Rien**" in es2[0][1] and "-> Rien 📜" in es2[0][1] and es2[0][1].startswith("💠 ")
    assert "Q2.Ô2" in m and "⚡4" in m and "Clash với Ô 1" in es[0][1]
    _ov = {"mine": [{"slot": 0, "speed": 4, "used": False, "plan": "Skill A", "aim_enemy": 2, "aim_slot": 0},
                    {"slot": 1, "speed": 5, "used": False, "aim_enemy": None, "aim_slot": None}],
           "enemies": [{"id": 2, "name": "Goon", "slots": [{"slot": 0, "speed": 6, "type": "attack", "target_name": "Tôi", "target_slot": 0, "clash_with": 0},
                                                         {"slot": 1, "speed": 3, "type": "skill", "target_name": "Bạn bè", "target_slot": 1, "clash_with": None}]}]}
    _h, _m, _e = format_aim_map(_ov, "Tôi")
    _m = [t for t in _m if not t[0].startswith("🔀")]
    assert "CLASH" in _m[0][1] and "chưa nhắm" in _m[1][1] and "Đang bị nhắm bởi" in _m[0][1] and "Bạn bè" in _e[0][2] and "Clash ↔ Ô 1" in _e[0][2]
    assert pick_enemy_slot(3, {2}, aimed=[2]) is None
    assert pick_enemy_slot(3, set(), mutual=[1, 0], reserved={1}) == 0
    assert pick_enemy_slot(3, set(), reserved={0}) == 1 and pick_enemy_slot(1, set(), reserved={0}) is None
    assert parse_slot_list("1,3", 4) == [0, 2] and parse_slot_list("2-4", 5) == [1, 2, 3] and parse_slot_list("all", 3) == [0, 1, 2] and parse_slot_list("x", 3) is None
    c, er = parse_aim_spec("1,2 2.3 | 3 4", 3)
    assert not er and c[0] == {"op": "aim", "mine": [0, 1], "eid": 2, "es": 2} and c[1] == {"op": "aim", "mine": [2], "eid": 4, "es": None}
    c, er = parse_aim_spec("2.3 -> 1,2", 3); assert c[0] == {"op": "aim", "mine": [0, 1], "eid": 2, "es": 2}
    c, er = parse_aim_spec("q2.3", 3); assert c[0] == {"op": "aim", "mine": None, "eid": 2, "es": 2}
    c, er = parse_aim_spec("auto; clear 2", 3); assert c == [{"op": "auto"}, {"op": "clear", "mine": [1]}]
    assert parse_aim_spec("abc", 3)[1] and parse_aim_spec("1", 3)[1]
    _ov2 = {"mine": [{"slot": 0, "speed": 4, "used": False, "plan": "A", "aim_enemy": None, "aim_slot": None},
                     {"slot": 1, "speed": 5, "used": False, "plan": "B", "aim_enemy": 2, "aim_slot": 0}],
            "enemies": [{"id": 2, "name": "Goon", "slots": [{"slot": 0, "speed": 6, "type": "attack", "target_name": "Tôi", "target_slot": 0,
                                                           "clash_with": 1, "claimed_by": [1]}]}]}
    _h, _m, _e = format_aim_map(_ov2, "Tôi")
    _m = [t for t in _m if not t[0].startswith("🔀")]
    assert "CHẶN" in _m[1][1] and "chặn hộ" in _m[0][1] and "CHẶN" in _e[0][2]
    # chặn hộ hai chiều
    assert can_intercept(6, 4) and not can_intercept(4, 4) and not can_intercept(None, 3)
    assert choose_enemy_slot(3, set(), aimed=[0], mutual=[1], my_speed=3, enemy_speeds=[2, 5, 1]) == (1, "enemy_intercept")
    assert choose_enemy_slot(3, set(), aimed=[0], mutual=[1], my_speed=6, enemy_speeds=[2, 5, 1]) == (0, "aim")
    assert choose_enemy_slot(3, set(), aimed=[0], mutual=[1], my_speed=3, enemy_speeds=[2, 5, 1], enemy_intercept=False) == (0, "aim")
    assert choose_enemy_slot(3, set(), aimed=[], mutual=[2], reserved={1}) == (2, "mutual")
    cc, er = parse_aim_spec("1 cover 3 | cover 2 | 1,2 @3", 3)
    assert not er and cc[0] == {"op": "cover", "mine": [0], "of": 2} and cc[1] == {"op": "cover", "mine": None, "of": 1} and cc[2]["mine"] == [0, 1]
    assert parse_aim_spec("1 cover", 3)[1]
    _ov3 = {"mine": [{"slot": 0, "speed": 6, "used": False, "plan": "A", "aim_enemy": 2, "aim_slot": 1,
                      "pair": {"eid": 2, "slot": 1, "kind": "intercept", "speed": 4, "orig": ("Tôi", 1, True)}},
                     {"slot": 1, "speed": 5, "used": False, "aim_enemy": None, "aim_slot": None, "pair": None},
                     {"slot": 2, "speed": 3, "used": False, "aim_enemy": 2, "aim_slot": 0,
                      "pair": {"eid": 2, "slot": 0, "kind": "enemy_intercept", "speed": 7, "displaced": 0}}],
            "enemies": [{"id": 2, "name": "Goon", "slots": [
                {"slot": 0, "speed": 7, "type": "attack", "target_name": "Tôi", "target_slot": 2, "target_is_me": True,
                 "clash_with": 2, "pair": {"k": 2, "kind": "enemy_intercept"}, "claimed_by": [2], "ally_claims": []},
                {"slot": 1, "speed": 4, "type": "attack", "target_name": "Tôi", "target_slot": 1, "target_is_me": True,
                 "clash_with": 0, "pair": {"k": 0, "kind": "intercept"}, "claimed_by": [0], "ally_claims": [("Bạn bè", 0)]}]}]}
    _h3, _m3, _e3 = format_aim_map(_ov3, "Tôi")
    _all = "\n".join(t for _, t in _m3) + "\n".join(t for _, _, t in _e3)
    assert _m3[0][0].startswith("🔀") and "CHẶN HỘ Ô2" in _m3[0][1] and "⛔" in _m3[0][1]
    assert "CHẶN HỘ Ô 2 của bạn" in _all and "BỊ CHẶN" in _all and "Được che bởi: Ô 1" in _all and "đồng đội nhắm: Bạn bè Ô 1" in _all
    print("slot_phase: đạt")