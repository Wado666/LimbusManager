"""core/action_slots.py

Hệ "Ô Hành Động" (Action Slots) — số LƯỢT HÀNH ĐỘNG (KHÔNG phải "Turn thật") mà 1 bên
(1 team, hoặc 1 người PvP) được phép thực hiện TRONG 1 Turn thật, tăng dần theo cấp số
cộng qua từng Turn, tối đa MAX_ACTION_SLOTS.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/coinflip.py,
core/gacha.py. CHƯA wiring vào core/battle.py hay core/dungeon_battle.py — module này
tồn tại độc lập, test được riêng (chạy thẳng `python core/action_slots.py` để xem demo).
Việc nối vào 2 engine (gọi resolve_turn() nhiều lần/Turn thật với is_first_slot_round/
is_final_slot_round đúng theo từng Ô) là bước KẾ TIẾP, CHƯA làm ở đây.

===================================================================
CÔNG THỨC (đã chốt với người dùng):
===================================================================
    Turn 1: MỖI thành viên (kể cả Solo = team 1 người) nhận ĐÚNG 1 Ô.
        -> Solo: 1 Ô. Team N người: đúng N Ô (1 Ô/người, không ai dư ngay từ đầu).

    Từ Turn 2 trở đi: +1 Ô MỚI mỗi Turn, RANDOM THẬT (KHÔNG round-robin ép công bằng —
        có thể trúng lại đúng người đã có nhiều Ô) gán cho 1 thành viên CÒN SỐNG bất kỳ
        trong team — CỘNG DỒN VĨNH VIỄN (Ô không mất đi giữa các Turn) tới khi TỔNG Ô
        của CẢ team chạm trần MAX_ACTION_SLOTS.

    VD Solo:  Turn1=1, Turn2=2, Turn3=3, ... Turn12+=12 (trần, dừng tăng).
    VD Team2: Turn1=2 (mỗi người 1), Turn2=3 (1 người random +1 -> người đó có 2, người
              kia vẫn 1), Turn3=4 (+1 nữa, random — CÓ THỂ trúng người còn lại, CÓ THỂ
              trúng lại người cũ, không ép công bằng).

    PvP: 2 bên (bạn/đối thủ) đều là "team 1 người" -> áp CÙNG công thức Solo, ĐỘC LẬP
         nhau (mỗi bên tự đếm Turn/tự roll random riêng), dù chỉ có 1 mục tiêu duy nhất
         (không phải nhiều quái như Dungeon — nhưng vẫn tăng Ô/turn = nhiều lượt hành
         động hơn/turn cho CHÍNH người đó, theo đúng yêu cầu "PvP tuy 1 người vẫn phải
         tăng tới max 12").

    Trần MAX_ACTION_SLOTS = 12 là trần TỔNG của CẢ team (sum các Ô mọi thành viên cộng
    lại), KHÔNG PHẢI trần riêng từng người — 1 người trên lý thuyết vẫn có thể tích luỹ
    hết cả 12 Ô nếu random liên tục trúng đúng họ nhiều Turn liền (Solo LUÔN như vậy).

    Người/Quái đã CHẾT giữa trận: state Ô của họ (nếu có) GIỮ NGUYÊN trong dict trả về
    (không tự xoá — nơi gọi có thể cần biết "họ từng có bao nhiêu Ô" để hiển thị log),
    nhưng KHÔNG được chọn làm ứng viên random cho Ô MỚI nữa (grow_slots() chỉ chọn
    trong `living_member_ids` do nơi gọi tự lọc mỗi Turn — module này không tự biết
    "còn sống" hay không, đúng tinh thần pure-logic không phụ thuộc cấu trúc player
    dict cụ thể của battle.py/dungeon_battle.py).
"""
import random

MAX_ACTION_SLOTS = 12  # Trần TỔNG số Ô của 1 bên (1 team hoặc 1 người PvP) — xem docstring.


def init_slots(member_ids) -> dict:
    """State Ô cho ĐÚNG Turn 1 — mỗi id trong `member_ids` nhận đúng 1 Ô. `member_ids`
    có thể là list rỗng (team đã toàn diệt ngay từ đầu, không nên xảy ra thực tế) ->
    trả về dict rỗng, an toàn không lỗi."""
    return {mid: 1 for mid in member_ids}


def total_slots(state: dict) -> int:
    """Tổng số Ô hiện có của CẢ team, cộng dồn TỪ MỌI thành viên trong `state` (kể cả
    người đã chết, vì Ô của họ vẫn tính vào trần chung — xem docstring đầu file)."""
    return sum(state.values())


def slots_for_member(state: dict, member_id) -> int:
    """Số Ô hiện có của ĐÚNG 1 thành viên, 0 nếu chưa từng xuất hiện trong `state`."""
    return state.get(member_id, 0)


def grow_slots(state: dict, living_member_ids, rng: random.Random | None = None) -> dict:
    """Gọi ở ĐẦU mỗi Turn thật TỪ TURN 2 TRỞ ĐI — +1 Ô MỚI, random gán cho 1 thành
    viên CÒN SỐNG bất kỳ trong `living_member_ids` (random THẬT, có thể trúng lại
    người đã có nhiều Ô — xem docstring đầu file). KHÔNG sửa `state` gốc (trả về dict
    MỚI, an toàn nếu nơi gọi còn giữ tham chiếu cũ để so sánh/log).

    No-op (trả về BẢN SAO nguyên trạng của `state`, KHÔNG cộng gì thêm) nếu:
        - `living_member_ids` rỗng (cả team đã toàn diệt — không còn ai để nhận Ô mới).
        - `total_slots(state)` đã CHẠM HOẶC VƯỢT MAX_ACTION_SLOTS (trần chung, xem
          docstring đầu file) — dù vẫn còn người sống, KHÔNG cộng thêm Ô nữa.

    `rng` — truyền 1 `random.Random` cụ thể (VD có seed) để test tất định; mặc định
    None -> dùng module-level `random` (RNG thật, không seed)."""
    new_state = dict(state)
    if not living_member_ids or total_slots(new_state) >= MAX_ACTION_SLOTS:
        return new_state
    chooser = rng.choice if rng is not None else random.choice
    lucky_id = chooser(list(living_member_ids))
    new_state[lucky_id] = new_state.get(lucky_id, 0) + 1
    return new_state


def grow_slots_with_winner(state: dict, living_member_ids, rng: random.Random | None = None) -> tuple[dict, object | None]:
    """Giống grow_slots() hệt về hành vi cộng Ô — CHỈ khác ở chỗ trả kèm luôn ĐÚNG id
    vừa được chọn nhận Ô mới, để nơi gọi (combat.py) biết ai vừa "trúng số" mà thông
    báo, KHÔNG phải tự đoán lại bằng cách so sánh state cũ/mới (dễ sai khi 2 người có
    cùng số Ô trước đó). Trả về (state_mới, None) cho MỌI trường hợp no-op y hệt
    grow_slots() (team toàn diệt, hoặc đã chạm trần MAX_ACTION_SLOTS)."""
    new_state = dict(state)
    if not living_member_ids or total_slots(new_state) >= MAX_ACTION_SLOTS:
        return new_state, None
    chooser = rng.choice if rng is not None else random.choice
    lucky_id = chooser(list(living_member_ids))
    new_state[lucky_id] = new_state.get(lucky_id, 0) + 1
    return new_state, lucky_id


def advance_slots_with_winner(state: dict | None, turn: int, living_member_ids,
                               rng: random.Random | None = None) -> tuple[dict, object | None]:
    """Bản "verbose" của advance_slots() — dùng KHI nơi gọi cần biết AI vừa được
    thưởng Ô mới để thông báo (VD combat.py báo công khai "X vừa được +1 Ô Hành
    Động"). Turn 1 (state is None) LUÔN trả winner=None — init_slots() cấp đều 1 Ô
    cho mọi người, không có khái niệm "1 người trúng số" ở Turn 1, khớp đúng cách
    combat.py hiện chỉ báo tin Ô khi slots_total > 1 (Turn 1 im lặng)."""
    if state is None:
        return init_slots(living_member_ids), None
    return grow_slots_with_winner(state, living_member_ids, rng)


def advance_slots(state: dict | None, turn: int, living_member_ids, rng: random.Random | None = None) -> dict:
    """Điểm gọi DUY NHẤT nơi khác (combat.py, ở bước wiring KẾ TIẾP) cần dùng — tự
    quyết định Turn 1 (khởi tạo) hay Turn > 1 (tăng dần), KHÔNG cần nơi gọi tự phân
    nhánh if/else `state is None`:

        - `state is None` (chưa từng có state — ĐÚNG lúc bắt đầu 1 Encounter/trận mới,
          hoặc reset khi bước sang Tầng mới nếu nơi gọi chủ động truyền None lại) ->
          `init_slots(living_member_ids)`, BỎ QUA `turn` (Turn 1 luôn khởi tạo, không
          quan tâm số Turn thật truyền vào là bao nhiêu).
        - `state` đã có sẵn (từ Turn trước) -> `grow_slots(state, living_member_ids, rng)`.

    Gọi hàm này ĐÚNG 1 LẦN mỗi khi 1 Turn thật MỚI bắt đầu (tương ứng thời điểm
    `is_first_slot_round=True` ở resolve_turn(), core/battle.py + core/dungeon_battle.py
    sau Checkpoint 3) — KHÔNG gọi lại giữa các Ô trong CÙNG 1 Turn (Ô không đổi/không
    tăng thêm giữa chừng 1 Turn, chỉ tăng khi SANG Turn mới).

    Người MỚI xuất hiện giữa trận (VD Fixer khác nhảy vào Dungeon thay AFK) mà chưa hề
    có trong `state` cũ: hàm này KHÔNG tự đoán họ nên có bao nhiêu Ô — nơi gọi cần tự
    thêm entry (VD `state[new_id] = 1`) TRƯỚC khi gọi advance_slots() cho Turn kế tiếp,
    nếu muốn người mới có ít nhất 1 Ô ngay."""
    if state is None:
        return init_slots(living_member_ids)
    return grow_slots(state, living_member_ids, rng)


if __name__ == "__main__":
    print("--- Demo Solo (1 người, id 'a') ---")
    s = None
    for turn in range(1, 15):
        s = advance_slots(s, turn, living_member_ids=["a"])
        print(f"Turn {turn}: {s} (tổng={total_slots(s)})")

    print()
    print("--- Demo Team 2 người ('a','b') — 1 lần chạy random cụ thể (seed=42) ---")
    rng = random.Random(42)
    s = None
    for turn in range(1, 15):
        s = advance_slots(s, turn, living_member_ids=["a", "b"], rng=rng)
        print(f"Turn {turn}: {s} (tổng={total_slots(s)})")

    print()
    print("--- Demo 1 người 'b' chết giữa Turn 5 — Ô của 'b' giữ nguyên, không random trúng 'b' nữa ---")
    rng = random.Random(7)
    s = None
    for turn in range(1, 10):
        living = ["a"] if turn >= 5 else ["a", "b"]
        s = advance_slots(s, turn, living_member_ids=living, rng=rng)
        print(f"Turn {turn} (sống: {living}): {s} (tổng={total_slots(s)})")