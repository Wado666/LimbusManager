"""core/fixer.py

Hệ thống Chứng Chỉ Fixer — lấy cảm hứng "Final Selection" (Kimetsu no Yaiba): người
chơi phải SỐNG SÓT tới cuối thử thách (chết dù 1 lần là THẤT BẠI ngay), hạ đủ KPI số
quái thường + Boss, và vượt đủ số Tầng Dungeon TƯƠNG ỨNG Grade đang thử thách.

Kết quả chia thành 9 GRADE (bậc): Grade 1 = cao nhất/khó nhất, Grade 9 = thấp nhất/dễ
nhất. TỪ BẢN CẬP NHẬT NÀY: mọi người chơi BÌNH ĐẲNG, LUÔN bắt đầu từ Grade 9 (KHÔNG
còn roll độ khó theo sức mạnh Id đang trang bị như trước) — muốn thử Grade khó hơn
(8, 7, ... tới 1) BẮT BUỘC phải ĐÃ ĐẠT đúng Grade liền kề số cao hơn trước đó, đi tuần
tự từng bậc một, không nhảy cóc được (xem next_trial_grade()). Id đang trang bị lúc
bắt đầu vẫn được ghi nhận (FixerTrialState.id_key) nhưng CHỈ mang tính lưu lại/thống
kê, KHÔNG còn ảnh hưởng gì tới độ khó thử thách nữa.

🎨 COLOR FIXER — danh xưng CAO NHẤT, ĐỨNG TRÊN Grade 1, nhưng KHÔNG roll qua KPI/thử
thách như Grade thường (không có "Grade 0" hay ngưỡng kill/boss/floor nào cho nó cả).
Đây là tuyển chọn THỦ CÔNG của Admin (`/fixer_color_grant`, xem cogs/apocalypse.py)
dành cho những Fixer mạnh nhất theo đánh giá riêng — HOÀN TOÀN TÁCH BIỆT khỏi hệ
Grade 1-9: 1 người có thể vừa giữ Chứng Chỉ Grade 1 (từ thử thách bình thường) VỪA
được phong thêm danh hiệu Color Fixer, danh hiệu này KHÔNG tự động có chỉ vì đạt hết
thang Grade — Admin vẫn phải chủ động phong riêng.

⚠️ Toàn bộ KPI/ngưỡng dưới đây (FIXER_GRADE_TEMPLATES) là ƯỚC LƯỢNG BAN ĐẦU
(ASSUMPTION) — chỉnh trực tiếp dict bên dưới để cân bằng lại khi cần, không cần sửa
logic roll/kiểm tra.

📊 THỐNG KÊ KILL THEO TUẦN (bot.fixer_weekly_kills) — TÁCH BIỆT hoàn toàn khỏi
FixerTrialState.kills/boss_kills ở trên. FixerTrialState chỉ đếm số quái/Boss hạ được
TRONG 1 LƯỢT THỬ THÁCH cụ thể (reset về 0 mỗi lần `/fixer_trial_start` mới) — không phản
ánh được "tuần này ai đang cày nhiều/ít" vì phần lớn thời gian người chơi KHÔNG có thử
thách active. Khối hàm _current_week_key()/record_weekly_kill()/weekly_kill_stats()/
all_weekly_kill_stats() bên dưới cộng dồn MỌI lượt hạ quái/Boss trong Dungeon (kể cả Đợt
Tràn Ô Nhiễm) của TỪNG người, không phụ thuộc trial active hay không, tự reset theo tuần
ISO — dùng cho `/fixer_weekly_stats` (xem cogs/apocalypse.py).
"""
import datetime

# KPI theo từng Grade — Grade 1 (khó nhất) -> Grade 9 (dễ nhất). "last_survivor": True
# nghĩa là quy tắc "chỉ cần chết 1 lần là loại" áp dụng NGHIÊM NGẶT hơn (dành cho Grade
# cao, khớp tinh thần "Final Selection" thật sự khắc nghiệt); Grade thấp hơn có thể du di
# — cụ thể do Cog tự quyết định khi implement flow chi tiết (VD cho phục sinh 1 lần).
FIXER_GRADE_TEMPLATES: dict[int, dict] = {
    1: {"kill_quota": 60, "boss_quota": 3, "min_floor": 25, "last_survivor": True},
    2: {"kill_quota": 50, "boss_quota": 3, "min_floor": 20, "last_survivor": True},
    3: {"kill_quota": 45, "boss_quota": 2, "min_floor": 18, "last_survivor": True},
    4: {"kill_quota": 38, "boss_quota": 2, "min_floor": 15, "last_survivor": False},
    5: {"kill_quota": 30, "boss_quota": 2, "min_floor": 12, "last_survivor": False},
    6: {"kill_quota": 24, "boss_quota": 1, "min_floor": 10, "last_survivor": False},
    7: {"kill_quota": 18, "boss_quota": 1, "min_floor": 8, "last_survivor": False},
    8: {"kill_quota": 12, "boss_quota": 1, "min_floor": 5, "last_survivor": False},
    9: {"kill_quota": 8, "boss_quota": 0, "min_floor": 3, "last_survivor": False},
}

# Grade thấp nhất/dễ nhất — MỌI người chơi đều bắt đầu từ đây (không phân biệt Id đang
# trang bị mạnh/yếu — đã bỏ hẳn hệ roll theo Id trước đây, xem docstring đầu file).
STARTING_GRADE = 9


def next_trial_grade(achieved_grades: set[int]) -> int | None:
    """Grade KẾ TIẾP mà 1 người có quyền bắt đầu thử thách, theo đúng tiến độ TUẦN TỰ
    9 -> 1 — `achieved_grades` là toàn bộ Grade người đó ĐÃ đạt từ trước (thường lấy từ
    bot.fixer_grades_achieved[user_id], xem cogs/apocalypse.py).

    Trả về:
        STARTING_GRADE (9)  nếu CHƯA từng đạt Grade nào — điểm khởi đầu chung cho tất cả.
        min(achieved) - 1   nếu đã đạt ít nhất 1 Grade và CHƯA đạt tới Grade 1 — LUÔN
                             đi lên đúng 1 bậc so với Grade TỐT NHẤT (số thấp nhất) từng
                             đạt, không cho phép nhảy cóc bỏ qua Grade nào ở giữa.
        None                 nếu ĐÃ đạt Grade 1 (hạng cao nhất) — không còn Grade nào để
                             thăng tiến tiếp, Cog tự báo đã hoàn tất toàn bộ thang Grade."""
    if not achieved_grades:
        return STARTING_GRADE
    best = min(achieved_grades)
    if best <= 1:
        return None
    return best - 1


class FixerTrialState:
    """Tiến độ 1 lượt thử thách Fixer Selection ĐANG DIỄN RA của 1 người chơi. Người
    chơi chỉ có ĐÚNG 1 thử thách active tại 1 thời điểm (bot.fixer_trials[user_id])."""

    def __init__(self, grade: int, id_key: str | None):
        self.grade = grade
        self.id_key = id_key
        self.kills = 0
        self.boss_kills = 0
        self.max_floor = 0
        self.alive = True   # chết 1 lần trong lúc thử thách -> False, THẤT BẠI ngay
        self.passed = False  # đã được Cog chốt PASS qua grant_fixer_certificate() chưa

    def to_dict(self) -> dict:
        return {
            "grade": self.grade,
            "id_key": self.id_key,
            "kills": self.kills,
            "boss_kills": self.boss_kills,
            "max_floor": self.max_floor,
            "alive": self.alive,
            "passed": self.passed,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "FixerTrialState":
        obj = cls(d.get("grade", STARTING_GRADE), d.get("id_key"))
        obj.kills = d.get("kills", 0)
        obj.boss_kills = d.get("boss_kills", 0)
        obj.max_floor = d.get("max_floor", 0)
        obj.alive = d.get("alive", True)
        obj.passed = d.get("passed", False)
        return obj


def start_trial(id_key: str | None, achieved_grades: set[int]) -> "FixerTrialState | None":
    """Bắt đầu 1 thử thách MỚI — Grade LUÔN đi theo tiến độ TUẦN TỰ 9 -> 1 của người
    chơi (xem next_trial_grade()), KHÔNG còn roll theo Id đang trang bị nữa. `id_key`
    chỉ còn được LƯU LẠI để ghi nhận/hiển thị Id lúc bắt đầu, không ảnh hưởng độ khó.
    `achieved_grades` = toàn bộ Grade người chơi ĐÃ đạt từ trước (Cog lấy từ
    bot.fixer_grades_achieved.get(user_id, set())).

    Trả về None nếu người chơi ĐÃ đạt Grade 1 — không còn Grade nào để thử tiếp, Cog tự
    báo đã hoàn tất toàn bộ thang Grade thay vì tạo 1 FixerTrialState vô nghĩa."""
    grade = next_trial_grade(achieved_grades)
    if grade is None:
        return None
    return FixerTrialState(grade, id_key)


def record_kill(state: FixerTrialState, is_boss: bool = False) -> None:
    """Cog gọi hàm này mỗi khi người đang thử thách hạ gục 1 quái/Boss trong Dungeon —
    lọc qua "newly_dead enemy" tương tự cách apply_hardcore_death_penalty() lọc
    "newly_dead_players" ở core/dungeon_battle.py, để không đếm trùng."""
    if is_boss:
        state.boss_kills += 1
    else:
        state.kills += 1


def record_floor(state: FixerTrialState, floor: int) -> None:
    """Cập nhật Tầng cao nhất đã vượt qua trong lúc thử thách (chỉ tăng, không giảm)."""
    state.max_floor = max(state.max_floor, floor)


def record_death(state: FixerTrialState) -> None:
    """Chết giữa thử thách -> THẤT BẠI NGAY LẬP TỨC (đúng tinh thần Final Selection —
    'sống sót tới cuối' là điều kiện CỨNG, không có ngoại lệ dù chỉ 1 lần chết)."""
    state.alive = False


def check_trial_result(state: FixerTrialState) -> bool:
    """True nếu ĐÃ ĐỦ điều kiện Grade hiện tại (còn sống + đủ KPI kill/boss/floor).
    KHÔNG tự set state.passed — Cog chủ động gọi grant khi muốn CHỐT kết quả, tránh
    commit sớm giữa chừng thử thách khi người chơi vẫn còn đang thi."""
    if not state.alive:
        return False
    tpl = FIXER_GRADE_TEMPLATES[state.grade]
    return (
        state.kills >= tpl["kill_quota"]
        and state.boss_kills >= tpl["boss_quota"]
        and state.max_floor >= tpl["min_floor"]
    )


def best_grade(achieved_grades: set[int]) -> int | None:
    """Grade TỐT NHẤT (số THẤP NHẤT, vì Grade 1 là khó/cao nhất) trong toàn bộ lịch sử
    Grade một người từng đạt qua nhiều Trial khác nhau (bot.fixer_grades_achieved[user_id]
    — mỗi Trial re-roll Grade theo Id đang trang bị lúc bắt đầu, nên 1 người có thể lần
    lượt đạt nhiều Grade khác nhau theo thời gian, KHÔNG mất Grade cũ khi đạt Grade mới).
    Trả về None nếu chưa từng đạt Grade nào (set rỗng) — Cog tự quyết định hiển thị gì
    trong trường hợp đó (VD 'Chưa có Chứng Chỉ Fixer nào')."""
    if not achieved_grades:
        return None
    return min(achieved_grades)


def trial_progress_display(state: FixerTrialState) -> str:
    """Chuỗi hiển thị tiến độ thử thách, VD 'Quái: 24/30 · Boss: 1/2 · Tầng: 9/12'."""
    tpl = FIXER_GRADE_TEMPLATES[state.grade]
    status = "💀 Đã Thất Bại (tử trận giữa thử thách)" if not state.alive else (
        "✅ Đã Đạt Đủ Điều Kiện!" if check_trial_result(state) else "⏳ Đang Thử Thách"
    )
    return (
        f"**Grade {state.grade}** — {status}\n"
        f"Quái: {state.kills}/{tpl['kill_quota']} · "
        f"Boss: {state.boss_kills}/{tpl['boss_quota']} · "
        f"Tầng: {state.max_floor}/{tpl['min_floor']}"
    )


# ---------------------------------------------------------------
# 🎨 COLOR FIXER — danh xưng thủ công, TÁCH BIỆT hoàn toàn khỏi Grade 1-9 (xem docstring
# đầu file). Từ bản cập nhật này, mỗi Color Fixer có THÊM:
#   - 1 "biệt danh" riêng, tự đặt, hiện trong /fixer_leaderboard và /fixer_grade THAY
#     display_name gốc (không đặt thì vẫn dùng display_name Discord như cũ).
#   - 1 role Discord RIÊNG do bot TỰ TẠO lúc /fixer_color_grant (KHÁC config.COLOR_FIXER_ROLE_ID
#     dùng CHUNG cho mọi Color Fixer) — họ tự đổi tên/màu role đó qua /fixer_color_customize,
#     không ảnh hưởng tới Color Fixer khác.
# Lưu trên bot.fixer_color_fixers — dict[user_id, {"nickname": str|None, "role_id": int|None}],
# giống cách các state đơn giản khác được core/*.py thao tác trực tiếp trên đối tượng bot,
# core/storage.py lo phần lưu/nạp xuống save_state.json. Module này CHỦ Ý chỉ lưu role_id
# (int) chứ không tự tạo/sửa role Discord thật — việc đó thuộc về Cog (cogs/apocalypse.py,
# nơi có quyền truy cập discord.Guild), giữ đúng nguyên tắc "pure Python" của file này.
# ---------------------------------------------------------------
COLOR_FIXER_TITLE = "🎨 Color Fixer"
NICKNAME_MAX_LENGTH = 32


def _color_fixer_dict(bot) -> dict:
    if not hasattr(bot, "fixer_color_fixers"):
        bot.fixer_color_fixers = {}
    return bot.fixer_color_fixers


def is_color_fixer(bot, user_id: int) -> bool:
    return user_id in _color_fixer_dict(bot)


def grant_color_fixer(bot, user_id: int) -> bool:
    """Admin tuyển 1 người thành Color Fixer. Trả về True nếu đây là lần phong MỚI
    (False nếu người đó đã là Color Fixer từ trước — Cog tự quyết định báo gì). Lần
    phong MỚI khởi tạo entry rỗng (chưa có biệt danh/role riêng) — Cog tự điền role_id
    ngay sau khi tạo role Discord thật qua set_color_fixer_role().

    "corrosion_role_id": role CÁ NHÂN riêng (☣️ tên) chỉ hiện khi người này ĐANG Ăn Mòn
    — hoạt động song song, ẩn/hiện đối xứng với "role_id" (🎨, hiện lúc KHÔNG Ăn Mòn),
    giống hệt cơ chế COLOR_FIXER_ROLE_ID <-> role Cấp Aleph/Nhãn Apollyon chung, nhưng
    ở cấp độ role CÁ NHÂN. Tạo TRỄ (lần đầu người này THẬT SỰ rơi vào Ăn Mòn, xem
    cogs/apocalypse.py::_sync_color_fixer_corrosion_role()), không tạo sẵn ở đây để đỡ
    tốn role nếu họ không bao giờ Ăn Mòn."""
    fixers = _color_fixer_dict(bot)
    already = user_id in fixers
    if not already:
        fixers[user_id] = {"nickname": None, "role_id": None, "corrosion_role_id": None}
    return not already


def revoke_color_fixer(bot, user_id: int) -> dict | None:
    """Admin thu hồi danh hiệu. Trả về data CŨ (dict {"nickname", "role_id"}) nếu người
    đó THỰC SỰ đang giữ danh hiệu, None nếu vốn dĩ không có gì để thu hồi — Cog dùng
    role_id trong data trả về để tự xoá luôn role Discord riêng (không còn ai dùng)."""
    fixers = _color_fixer_dict(bot)
    return fixers.pop(user_id, None)


def set_color_fixer_nickname(bot, user_id: int, nickname: str | None) -> bool:
    """Đặt/xoá biệt danh riêng của 1 Color Fixer (nickname=None -> xoá, quay lại dùng
    display_name Discord gốc). Trả về False nếu user_id KHÔNG phải Color Fixer."""
    fixers = _color_fixer_dict(bot)
    if user_id not in fixers:
        return False
    fixers[user_id]["nickname"] = nickname
    return True


def get_color_fixer_nickname(bot, user_id: int) -> str | None:
    return _color_fixer_dict(bot).get(user_id, {}).get("nickname")


def set_color_fixer_role(bot, user_id: int, role_id: int | None) -> bool:
    """Cog gọi hàm này ngay sau khi tự tạo (hoặc xoá, truyền None) role Discord riêng
    cho 1 Color Fixer. Trả về False nếu user_id KHÔNG phải Color Fixer."""
    fixers = _color_fixer_dict(bot)
    if user_id not in fixers:
        return False
    fixers[user_id]["role_id"] = role_id
    return True


def get_color_fixer_role_id(bot, user_id: int) -> int | None:
    return _color_fixer_dict(bot).get(user_id, {}).get("role_id")


def set_color_fixer_corrosion_role_id(bot, user_id: int, role_id: int | None) -> bool:
    """Cog gọi hàm này ngay sau khi tự tạo (hoặc xoá, truyền None) role ☣️ CÁ NHÂN riêng
    dành cho lúc Color Fixer này ĐANG Ăn Mòn — xem docstring corrosion_role_id ở
    grant_color_fixer(). Trả về False nếu user_id KHÔNG phải Color Fixer."""
    fixers = _color_fixer_dict(bot)
    if user_id not in fixers:
        return False
    fixers[user_id]["corrosion_role_id"] = role_id
    return True


def get_color_fixer_corrosion_role_id(bot, user_id: int) -> int | None:
    return _color_fixer_dict(bot).get(user_id, {}).get("corrosion_role_id")


def color_fixer_display_name(bot, user_id: int, fallback_name: str) -> str:
    """Tên hiển thị cho BXH/`/fixer_grade` — biệt danh riêng nếu đã đặt, ngược lại dùng
    `fallback_name` (thường là member.display_name Discord) như trước đây."""
    nickname = get_color_fixer_nickname(bot, user_id)
    return nickname if nickname else fallback_name



# ---------------------------------------------------------------
# 📊 THỐNG KÊ KILL THEO TUẦN — xem docstring đầu file. Dùng CHUNG kiểu week_key
# 'YYYY-Www' với core/economy.py::_current_week_key() nhưng CHỦ Ý viết lại 3 dòng thay
# vì import chéo core.economy — giữ đúng nguyên tắc mỗi module core/*.py độc lập,
# tránh rủi ro import vòng nếu sau này core.economy lỡ import ngược lại core.fixer.
# ---------------------------------------------------------------
def _current_week_key() -> str:
    """VD '2026-W28' — dùng ISO calendar week để xác định mốc reset MỖI TUẦN."""
    year, week, _ = datetime.date.today().isocalendar()
    return f"{year}-W{week:02d}"


def _weekly_kill_dict(bot) -> dict:
    if not hasattr(bot, "fixer_weekly_kills"):
        bot.fixer_weekly_kills = {}
    return bot.fixer_weekly_kills


def _get_weekly_kill_state(bot, user_id: int) -> dict:
    """Trạng thái kill Quái/Boss theo tuần ISO của 1 người — TỰ ĐỘNG reset về 0 ngay
    khi phát hiện sang tuần mới (không cần task định kỳ riêng), giống hệt cơ chế
    core/economy.py::_get_weekly_dungeon_state()."""
    store = _weekly_kill_dict(bot)
    week_key = _current_week_key()
    state = store.get(user_id)
    if state is None or state.get("week") != week_key:
        state = {"week": week_key, "kills": 0, "boss_kills": 0}
        store[user_id] = state
    return state


def record_weekly_kill(bot, user_id: int, is_boss: bool, amount: int = 1) -> None:
    """Cộng dồn `amount` quái (is_boss=False) hoặc Boss (is_boss=True) vừa hạ vào
    thống kê TUẦN của user_id — gọi tại CHÍNH nơi cogs/combat.py đang ghi nhận
    fixer_record_kill() cho trial, nhưng KHÔNG phụ thuộc trial active hay không: mọi
    lượt hạ quái trong Dungeon (kể cả `/apoc_engage`) của MỌI người chơi đều được tính,
    không riêng ai đang thử thách Fixer."""
    state = _get_weekly_kill_state(bot, user_id)
    if is_boss:
        state["boss_kills"] += amount
    else:
        state["kills"] += amount


def weekly_kill_stats(bot, user_id: int) -> tuple[int, int]:
    """Trả về (số quái, số Boss) người này đã hạ trong tuần ISO hiện tại — tự trả
    (0, 0) nếu chưa hạ con nào tuần này (kể cả chưa từng có entry)."""
    state = _get_weekly_kill_state(bot, user_id)
    return state["kills"], state["boss_kills"]


def all_weekly_kill_stats(bot) -> dict[int, tuple[int, int]]:
    """Toàn bộ thống kê (quái, Boss) của MỌI người từng hạ ít nhất 1 con trong tuần ISO
    HIỆN TẠI — CHỦ Ý lọc bỏ entry thuộc tuần cũ còn sót lại trong bot.fixer_weekly_kills
    (không cần quét/xoá thủ công khi sang tuần mới, entry cũ tự "vô hình" ở đây vì
    không khớp week_key, dict vẫn giữ nguyên trong bộ nhớ tới khi chính user_id đó có
    hoạt động mới thì _get_weekly_kill_state() mới ghi đè). Dùng cho lệnh
    `/fixer_weekly_stats` (xem cogs/apocalypse.py) — Cog tự lọc theo `ctx.guild.members`
    để chỉ hiện người còn ở server đó."""
    week_key = _current_week_key()
    store = _weekly_kill_dict(bot)
    return {
        uid: (s["kills"], s["boss_kills"])
        for uid, s in store.items()
        if s.get("week") == week_key and (s["kills"] or s["boss_kills"])
    }


def fixer_rank_display(bot, user_id: int, grade: int | None) -> str:
    """Chuỗi hiển thị hạng Fixer đầy đủ cho `/fixer_grade` — Color Fixer (nếu có) LUÔN
    hiện TRÊN Grade, vì đây là danh hiệu cao hơn, không thay thế Grade bên dưới nó."""
    lines = []
    if is_color_fixer(bot, user_id):
        lines.append(f"**{COLOR_FIXER_TITLE}**")
    if grade is not None:
        lines.append(f"Fixer Grade {grade}")
    if not lines:
        return "Chưa có Chứng Chỉ Fixer nào."
    return " · ".join(lines)