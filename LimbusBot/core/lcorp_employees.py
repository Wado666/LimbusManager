"""core/lcorp_employees.py

Sổ Nhân Viên L Corp — 4 chỉ số Đức Hạnh (Virtues) RIÊNG cho TỪNG người chơi từng làm
việc ở L Corp (Instinct/Insight/Attachment/Repression, core/lcorp.py), mô phỏng ĐÚNG hệ
Virtues gốc Lobotomy Corporation (verified qua lobotomycorp.fandom.com / wiki.gg):

    Fortitude   (🟥) — lên qua Instinct   — gốc: Max HP nhân viên.
    Prudence    (🟦) — lên qua Insight    — gốc: Max SP nhân viên.
    Temperance  (🟩) — lên qua Attachment — gốc: Work Success Rate + Work Speed.
    Justice     (🟨) — lên qua Repression — gốc: Attack Speed + Movement Speed.

Bot KHÔNG mô phỏng combat theo lượt/PE-Box hình thù cảm xúc/Tier V/Trait của game gốc
— thay vào đó, 4 chỉ số ở đây quy đổi thành các hệ số/bonus THẬT tác động lên chính
những con số đã có sẵn trong core/lcorp.py, giữ ĐÚNG nguyên tắc cốt lõi của game gốc:
"làm nhiều 1 loại việc → chỉ số tương ứng lên → càng làm loại việc đó (và những gì gắn
với nó) ngày càng hiệu quả hơn":

    Fortitude   -> giảm tốc độ HAO stability khi ca đang thiếu người (fortitude_stability_resist()).
    Prudence    -> nới TRẦN buffer Enke chờ thu hoạch (prudence_buffer_bonus_hours()).
    Temperance  -> tăng tốc độ SINH Enke (temperance_work_speed_mult()) VÀ roll
                   thành/bại mỗi lần /lcorp_collect (temperance_success_roll()).
    Justice     -> cộng thêm tỉ lệ thành công /lcorp_suppress (justice_suppress_bonus()).

Mỗi chỉ số: XP thô STAT_MIN (10, sàn) → STAT_MAX (100, trần) — mirror ĐÚNG game gốc
("Stat XP cannot go below 10 under normal circumstances, and cannot exceed 100"). Lên
XP THEO GIỜ THẬT đã làm ĐÚNG loại việc tương ứng (gọi từ core/lcorp.py::_tick(), TỈ LỆ
VỚI elapsed_hours mỗi lần tick) — 1 nhân viên càng ở lâu trong 1 nhóm việc, càng lên
chỉ số đó nhanh, y hệt tinh thần "chuyên môn hoá" của game gốc. KHÔNG có task loop
riêng — tick lazy y hệt mọi hệ số khác của core/lcorp.py.

===================================================================
⚙️ CÔNG THỨC QUY ĐỔI — BÁM SÁT ĐÚNG TỈ LỆ THẬT CỦA GAME GỐC (verified qua
lobotomycorporation.wiki.gg + lobotomycorp.fandom.com + phân tích code thật ở LP Archive
"Mechanics Talk" #126/#144, KHÔNG dùng số liệu tooltip sai lệch mà chính game hiển thị):
===================================================================
    • Fortitude = Max HP THEO TỈ LỆ 1:1 ("1 Fortitude = 1 HP", xác nhận nhiều nguồn).
      Bot KHÔNG có HP thật cho nhân viên (chỉ có "stability" của cả ca) nên áp dụng
      ĐÚNG NGUYÊN LÝ đằng sau con số đó: game gốc tính % sát thương THỰC NHẬN = (sát
      thương thô) / (Max HP) — Max HP càng cao thì CÙNG 1 đòn thô càng chiếm % nhỏ hơn
      (xem "Growth Rate" wiki: damage modifier = (Remaining HP)/(Max HP tại lúc bắt
      đầu) × 100). fortitude_stability_resist() áp NGUYÊN mối quan hệ TỈ LỆ NGHỊCH 1:1
      này: hao stability khi thiếu người TỈ LỆ NGHỊCH với Fortitude so với mốc sàn
      STAT_MIN — Fortitude gấp đôi mốc sàn thì hao CHỈ CÒN 1/2, chạm trần STAT_MAX
      (gấp 10 lần sàn) thì hao CHỈ CÒN 1/10.
    • Prudence = Max SP THEO TỈ LỆ 1:1 ("1 Prudence = 1 SP"). prudence_buffer_bonus_hours()
      giữ nguyên bản chất TUYẾN TÍNH 1:1 đó, chỉ đổi đơn vị hiển thị từ "điểm SP" sang
      "giờ buffer Enke" của bot (2 đơn vị khác nhau nên không thể ép y hệt con số, chỉ
      có thể ép ĐÚNG HÌNH DẠNG quan hệ — tuyến tính, không log/không mũ).
    • Temperance → Work SUCCESS: CHÍNH XÁC +1% mỗi 5 điểm ("Every 5 points of Work
      Success adds exactly 1% to the odds... Work Success is completely accurate" —
      LP Archive #126, số liệu ĐÃ xác minh qua code thật, không phải tooltip sai lệch),
      và bị CHẶN TRẦN ở 95% tổng tỉ lệ thành công (game gốc: "checking that they don't
      go over 95%"). temperance_success_roll() áp ĐÚNG 2 con số này.
    • Temperance → Work SPEED: công thức thật KHÔNG PHẢI "+1%/5 điểm" như tooltip
      trong game hiển thị (LP Archive #126 gọi tooltip đó là "a dirty lie") — code thật
      dùng THẲNG giá trị Temperance làm số hạng %: work_speed = base_work_speed ×
      (1 + (observation_bonus + temperance_stat) / 100). Bot không có "observation
      bonus" riêng theo từng Abnormality nên bỏ số hạng đó (=0), rút gọn còn ĐÚNG:
      multiplier = 1 + temperance/100. temperance_work_speed_mult() áp ĐÚNG công thức
      rút gọn này — mỗi ĐIỂM Temperance = +1% tốc độ, không phải +1%/5 điểm.
    • Justice → Attack/Movement Speed: tooltip xác nhận mỗi ĐIỂM đáng 0.2% tốc độ đánh/
      di chuyển. Bot không có "attack speed" thật nên justice_suppress_bonus() (đàn áp
      nhanh & chính xác hơn ~ tương đương "đánh nhanh hơn") áp thẳng tỉ lệ 0.2%/điểm.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/lcorp.py,
core/gacha.py, core/lcorp_ranks.py. State lưu ở bot.lcorp_employee_stats (dict[user_id,
dict[virtue, float]]), nạp/lưu qua core/storage.py giống mọi state khác của bot — nhớ
thêm key này vào core/storage.py nếu module đó liệt kê tường minh từng key (xem
docstring core/storage.py để biết cách nạp/lưu hiện tại của dự án).

===================================================================
🎖️ CẤP ĐỘ (Stat Level I~V / EX) + AGENT LEVEL — mirror ĐÚNG hệ Level gốc (verified qua
lobotomycorp.fandom.com::Stats + LP Archive "Mechanics Talk 2 - Agent Growth" #125):
===================================================================
    "Each stat has a total of five levels, from I-V... There is a sixth stat level, EX,
    which is for stats of 100 or higher. It does not count towards an Agent's
    promotions and is more of a 'you can stop now' sign." — nghĩa là EX KHÔNG cộng
    thêm gì so với Cấp V khi tính tổng, chỉ là 1 nhãn hiển thị riêng báo "đã tối đa".

    5 mốc breakpoint THẬT của game gốc (mỗi Cấp rộng đúng 20 XP, khớp NGUYÊN VĂN ví dụ
    "Talow đang dưới 30 ở mọi chỉ số trừ Attachment... = Agent 1/1/2/1" ở LP Archive —
    dưới 30 = Cấp I, đủ 30 = Cấp II):
        Cấp I    : XP 10-29   (STAT_MIN=10 luôn khởi đầu ở đây)
        Cấp II   : XP 30-49
        Cấp III  : XP 50-69
        Cấp IV   : XP 70-89
        Cấp V    : XP 90-99
        Cấp EX   : XP >= 100  (chỉ chạm được đúng lúc XP = STAT_MAX, bot không có
                     research "Record Department"/"Hokma Core Suppression" để nới trần
                     100 -> 120/130 như game gốc, nên EX ở bot chỉ là 1 mốc, KHÔNG phải
                     1 dải rộng như game gốc).

    "Agent Level" = TỔNG cộng dồn 4 Cấp La Mã (agent_level_total() bên dưới) — mirror
    ĐÚNG "Agent Level is the overall level of an employee, which is determined by the
    sum of their Stat Levels" (Fandom::Stats). Cấp EX tính NGANG Cấp V (5 điểm) khi cộng
    tổng, đúng nguyên văn "does not count towards an Agent's promotions" ở trên — không
    có nghĩa EX cộng thêm 6. Đây THUẦN LÀ HIỂN THỊ (cosmetic, giống game gốc dùng để
    "xếp hạng" Agent) — KHÔNG gate/mở khoá thêm quyền hạn gì cả (quyền hạn dùng lệnh
    /lcorp_* đã có sẵn ở hệ "Cấp Bậc" RIÊNG, core/lcorp_ranks.py, KHÔNG liên quan gì tới
    hệ Level XP này — 2 khái niệm "Level" trùng tên nhưng hoàn toàn khác nhau trong
    chính game gốc lẫn ở bot).
"""

STAT_MIN = 10.0
STAT_MAX = 100.0

VIRTUE_BY_WORK_TYPE: dict[str, str] = {
    "instinct": "fortitude",
    "insight": "prudence",
    "attachment": "temperance",
    "repression": "justice",
}

VIRTUE_ORDER: list[str] = ["fortitude", "prudence", "temperance", "justice"]

VIRTUE_DISPLAY_NAMES: dict[str, str] = {
    "fortitude": "🟥 Fortitude (Cang Trực)",
    "prudence": "🟦 Prudence (Thận Trọng)",
    "temperance": "🟩 Temperance (Điều Độ)",
    "justice": "🟨 Justice (Công Lý)",
}

VIRTUE_EFFECT_TEXT: dict[str, str] = {
    "fortitude": "Ca thiếu người hao stability CHẬM hơn khi bạn có mặt (tỉ lệ nghịch 1:1 với Fortitude).",
    "prudence": "Nới trần buffer Enke chờ thu hoạch của dị thường bạn đang gán (tuyến tính 1:1).",
    "temperance": "Sinh Enke nhanh hơn (+1%/điểm) + roll thành/bại tốt hơn (+1% mỗi 5 điểm, trần 95%) mỗi lần /lcorp_collect.",
    "justice": "Tăng tỉ lệ thành công khi bạn tự /lcorp_suppress (+0.2%/điểm).",
}

# XP tăng mỗi GIỜ THẬT làm đúng loại việc — từ sàn 10 lên trần 100 mất khoảng ~45h làm
# liên tục cùng 1 nhóm việc (không quá nhanh, không quá chậm để cảm nhận được tiến triển).
XP_GAIN_PER_HOUR = 2.0


# ---------------------------------------------------------------
# STATE THÔ — dict[user_id, {"fortitude", "prudence", "temperance", "justice"}]
# ---------------------------------------------------------------
def _all_stats(bot) -> dict:
    if not hasattr(bot, "lcorp_employee_stats"):
        bot.lcorp_employee_stats = {}
    return bot.lcorp_employee_stats


def get_employee_stats(bot, user_id: int) -> dict:
    """Trả về dict 4 chỉ số của 1 nhân viên — TỰ khởi tạo ở mức sàn (STAT_MIN) nếu đây
    là lần đầu, KHÔNG cần "tuyển" qua lệnh riêng nào cả (bất kỳ ai từng /lcorp_assign
    đều tự động có hồ sơ nhân viên ngay khi được tra tới)."""
    stats = _all_stats(bot)
    if user_id not in stats:
        stats[user_id] = {virtue: STAT_MIN for virtue in VIRTUE_ORDER}
    else:
        # An toàn cho hồ sơ cũ lỡ thiếu key (VD save_state.json từ bản trước khi thêm
        # 1 virtue mới) — tự bù về STAT_MIN, không KeyError.
        for virtue in VIRTUE_ORDER:
            stats[user_id].setdefault(virtue, STAT_MIN)
    return stats[user_id]


def is_employee(bot, user_id: int) -> bool:
    """True nếu user_id đã từng có hồ sơ (đã ÍT NHẤT 1 lần được gán việc) — KHÔNG tự
    tạo hồ sơ mới như get_employee_stats(), dùng để phân biệt 'chưa từng làm gì' với
    'đã làm nhưng vẫn ở mức sàn' khi hiển thị /lcorp_employee cho người khác."""
    return user_id in _all_stats(bot)


def gain_virtue_xp(bot, user_id: int, work_type: str, hours: float) -> None:
    """Cộng XP cho ĐÚNG 1 chỉ số ứng với `work_type` — gọi từ core/lcorp.py::_tick()
    cho MỖI nhân viên đang gán ở mỗi nhóm, `hours` = elapsed_hours của lần tick đó
    (khớp đúng khoảng thời gian họ THỰC SỰ vừa đứng trong nhóm đó). No-op an toàn nếu
    work_type lạ (không nên xảy ra, WORK_TYPES đã validate ở tầng gọi) hoặc hours <= 0."""
    virtue = VIRTUE_BY_WORK_TYPE.get(work_type)
    if virtue is None or hours <= 0:
        return
    stats = get_employee_stats(bot, user_id)
    stats[virtue] = min(STAT_MAX, stats[virtue] + XP_GAIN_PER_HOUR * hours)


def virtue_level(bot, user_id: int, virtue: str) -> float:
    return get_employee_stats(bot, user_id).get(virtue, STAT_MIN)


# ---------------------------------------------------------------
# 🎖️ CẤP ĐỘ (Stat Level I~V / EX) — xem khối docstring "CẤP ĐỘ + AGENT LEVEL" ở đầu
# file để biết nguồn gốc breakpoint. THUẦN HIỂN THỊ — không hàm nào trong file này (hay
# core/lcorp.py) đọc lại stat_level_number()/stat_level_roman() để tính hiệu ứng, các
# công thức temperance_work_speed_mult()/fortitude_stability_resist()/... ở dưới vẫn
# đọc THẲNG giá trị XP thô như trước, KHÔNG đổi hành vi gameplay hiện có.
# ---------------------------------------------------------------
STAT_LEVEL_ROMAN: list[str] = ["I", "II", "III", "IV", "V"]
STAT_LEVEL_BREAKPOINTS: list[float] = [10.0, 30.0, 50.0, 70.0, 90.0]  # mốc XP tối thiểu mỗi Cấp I-V


def stat_level_number(value: float) -> int:
    """1-5 — số Cấp La Mã ứng với XP thô `value` hiện tại. Dùng CẢ cho hiển thị Cấp
    (qua stat_level_roman()) LẪN cộng vào Agent Level tổng (agent_level_total()) — Cấp
    EX (value >= STAT_MAX) vẫn trả về 5 ở đây, đúng tinh thần 'EX không cộng thêm gì cho
    promotion' của game gốc (xem docstring đầu file)."""
    level = 1
    for i, threshold in enumerate(STAT_LEVEL_BREAKPOINTS):
        if value >= threshold:
            level = i + 1
    return level


def stat_level_roman(value: float) -> str:
    """Nhãn hiển thị: 'I'..'V' bình thường, 'EX' riêng khi `value` đã chạm STAT_MAX
    (100) — xem docstring đầu file để biết vì sao EX ở bot chỉ là 1 mốc thay vì 1 dải
    rộng như game gốc (không có research nới trần)."""
    if value >= STAT_MAX:
        return "EX"
    return STAT_LEVEL_ROMAN[stat_level_number(value) - 1]


def agent_level_total(bot, user_id: int) -> int:
    """'Agent Level' — TỔNG cộng dồn cả 4 Cấp La Mã (mỗi Cấp 1-5, EX tính NGANG 5) —
    mirror ĐÚNG 'Agent Level is determined by the sum of their Stat Levels' (game gốc).
    Khoảng giá trị: 4 (mọi Virtue đều Cấp I) tới 20 (mọi Virtue đều Cấp V/EX). THUẦN
    HIỂN THỊ, xem ghi chú ở khối comment phía trên."""
    stats = get_employee_stats(bot, user_id)
    return sum(stat_level_number(stats[v]) for v in VIRTUE_ORDER)


def agent_level_display(bot, user_id: int) -> str:
    """Chuỗi hiển thị gọn cho embed, VD '🎖️ Agent Level 14/20'."""
    return f"🎖️ Agent Level **{agent_level_total(bot, user_id)}/20**"


def average_virtue_score(bot, user_id: int) -> float:
    """Trung bình CẢ 4 chỉ số Đức Hạnh của 1 nhân viên — dùng để đánh giá 'đủ chỉ số'
    khi đúc EGO (core/lcorp.py::_forge_reward_multiplier()), mirror ĐÚNG tinh thần
    thật của game gốc: Agent Level (tổng theo cả 4 Stat Level của 1 Agent) quyết định
    họ đủ tư cách/an toàn làm việc với Abnormality Cấp nào — không phải chỉ 1 chỉ số
    lẻ, mà cần TOÀN DIỆN cả 4."""
    stats = get_employee_stats(bot, user_id)
    return sum(stats[v] for v in VIRTUE_ORDER) / len(VIRTUE_ORDER)


# ---------------------------------------------------------------
# HIỆU ỨNG — quy đổi 4 chỉ số thành hệ số/bonus thật, dùng ở core/lcorp.py
# ---------------------------------------------------------------
def temperance_work_speed_mult(temperance_values: list[float]) -> float:
    """Tốc độ SINH Enke của cả ca — trung bình Temperance của TOÀN BỘ nhân viên đang
    gán (mọi nhóm, không riêng Attachment — 'tốc độ làm việc' của team nói chung).

    CÔNG THỨC THẬT (rút gọn từ work_speed = base × (1 + (observation_bonus +
    temperance_stat)/100), observation_bonus = 0 vì bot không có khái niệm này):
    MỖI ĐIỂM Temperance = +1% tốc độ trực tiếp, KHÔNG kẹp trần nhân tạo — ở Temperance
    sàn (10) multiplier = 1.10x, ở trần (100) multiplier = 2.00x, y hệt tỉ lệ thật."""
    if not temperance_values:
        return 1.0
    avg = sum(temperance_values) / len(temperance_values)
    return 1.0 + avg / 100.0


def temperance_success_roll(temperance: float) -> tuple[bool, float]:
    """Roll THÀNH/BẠI mỗi lần /lcorp_collect (theo ĐÚNG Temperance của người thu hoạch
    — 'work success rate' gốc gắn với người trực tiếp thực hiện công việc).

    CÔNG THỨC THẬT (LP Archive #126, đã verify qua code thật, KHÔNG phải tooltip):
    mỗi 5 điểm Work Success cộng ĐÚNG 1% tỉ lệ thành công, số lẻ dưới 5 không có tác
    dụng gì, và tổng tỉ lệ bị CHẶN TRẦN ở 95% (game gốc luôn giữ tối thiểu 5% khả năng
    thất bại). Baseline 50% là mốc trung tính bot tự chọn (game gốc không công bố % nền
    tuyệt đối, chỉ công bố mức TĂNG THÊM theo điểm) — ở Temperance sàn (10) chance =
    50% + 2% = 52%, ở trần (100) chance = 50% + 20% = 70%.
    Trả về (thành_công, hệ_số_nhân):
        - Thành công (PE-Box tốt): nhân ngẫu nhiên 1.1x-1.3x lượng Enke vừa thu.
        - Thất bại (NE-Box): nhân ngẫu nhiên 0.7x-0.9x — hao hụt nhẹ, KHÔNG BAO GIỜ về
          0 (tránh 1 lần xui mất trắng công sức của cả ca)."""
    import random
    work_success_points = (temperance // 5) * 5  # số lẻ dưới 5 điểm không tính, đúng game gốc.
    success_bonus = (work_success_points / 5) * 0.01  # ĐÚNG +1% mỗi 5 điểm.
    chance = min(0.95, 0.5 + success_bonus)  # chặn trần 95%, y hệt game gốc.
    success = random.random() < chance
    mult = random.uniform(1.1, 1.3) if success else random.uniform(0.7, 0.9)
    return success, mult


def fortitude_stability_resist(fortitude_values: list[float]) -> float:
    """Hệ số NHÂN vào tốc độ hao stability khi ca đang THIẾU người — trung bình
    Fortitude của các nhân viên ĐANG có mặt (mọi nhóm — 'sức bền' áp dụng bất kể đang
    làm việc gì, không riêng Instinct).

    CÔNG THỨC THẬT: Fortitude = Max HP tỉ lệ 1:1. Game gốc tính % sát thương THỰC NHẬN
    = (sát thương thô) / (Max HP) — Max HP càng cao, CÙNG 1 đòn thô càng chiếm % nhỏ
    hơn. Áp NGUYÊN quan hệ TỈ LỆ NGHỊCH 1:1 đó: hệ số hao = STAT_MIN / Fortitude — ở
    Fortitude sàn (10) hệ số = 1.0 (hao đầy đủ, không giảm gì), ở Fortitude trần (100,
    gấp 10 lần sàn) hệ số = 0.1 (hao chỉ còn 1/10) — ĐÚNG tỉ lệ 1:1 thật, không kẹp
    trần nhân tạo như bản cũ (0.7)."""
    if not fortitude_values:
        return 1.0
    avg = sum(fortitude_values) / len(fortitude_values)
    if avg <= 0:
        return 1.0
    return STAT_MIN / avg


def prudence_buffer_bonus_hours(prudence_values: list[float]) -> float:
    """Số GIỜ buffer THÊM (cộng thẳng vào ENKE_MAX_BUFFER_HOURS gốc của core/lcorp.py
    khi tick 1 dị thường cụ thể) — trung bình Prudence của toàn bộ nhân viên đang gán.

    CÔNG THỨC THẬT: Prudence = Max SP tỉ lệ 1:1 — quan hệ TUYẾN TÍNH thuần, không log/
    không mũ/không kẹp cong. Vì đơn vị của bot ('giờ buffer') khác đơn vị gốc ('điểm
    SP'), không thể ép y hệt CON SỐ, chỉ có thể ép ĐÚNG HÌNH DẠNG quan hệ — tuyến tính
    0 tới `max_bonus_hours` trải đều từ STAT_MIN tới STAT_MAX, giữ nguyên +6h ở trần
    (100) như bản cũ (hằng số quy đổi đơn vị, không phải phần công thức 'y hệt')."""
    if not prudence_values:
        return 0.0
    avg = sum(prudence_values) / len(prudence_values)
    max_bonus_hours = 6.0
    return (avg - STAT_MIN) * (max_bonus_hours / (STAT_MAX - STAT_MIN))


def justice_suppress_bonus(justice: float) -> float:
    """Cộng THÊM vào xác suất thành công /lcorp_suppress của ĐÚNG người vừa roll.

    CÔNG THỨC THẬT: Attack Speed/Movement Speed = 0.2% MỖI ĐIỂM Justice (tooltip gốc,
    không có phân tích code thật nào chỉ ra đây là 'dirty lie' như Work Speed, nên áp
    dụng trực tiếp). 'Đàn áp nhanh & chính xác hơn' ~ tương đương 'đánh nhanh hơn' —
    justice_suppress_bonus() áp thẳng 0.2%/điểm, KHÔNG kẹp trần nhân tạo (ở Justice sàn
    10 -> +2%, ở trần 100 -> +20%, đúng đúng tỉ lệ thật, thấp hơn bản cũ hằng số 0.3%/
    điểm + trần 27% tự chế trước đây)."""
    return justice * 0.002


# ---------------------------------------------------------------
# 😱 HOẢNG LOẠN (Panic) — mirror ĐÚNG cơ chế Panic gốc (Fandom::Stats): "Murderous panics
# cause Agents to gain a x1.X increase to their Attack Speed... where X is the Agent's
# Level" — CÀNG NHIỀU KINH NGHIỆM (Cấp Virtue càng cao) hoảng loạn CÀNG DỮ DỘI, KHÔNG
# PHẢI càng "miễn nhiễm". Game gốc: Panic xảy ra khi 1 Agent bị dồn tới hạn (HP/SP về 0)
# ngay lúc đang thao tác 1 Abnormality — bot KHÔNG có HP/SP thật cho nhân viên, nên tái
# hiện ĐÚNG THỜI ĐIỂM tương đương: lúc 1 nhân viên đang thao tác `/lcorp_feed`/
# `/lcorp_survey`/`/lcorp_bond`/`/lcorp_suppress` mà Dị Thường họ phụ trách VỪA Breach
# ngay trước mắt (just_breached=True, core/lcorp.py) — bất kể do chính hành động của họ
# gây ra (VD suppress roll thất bại) hay do _tick() phát hiện đúng lúc họ vào tay.
#
# 4 kiểu Panic ứng ĐÚNG 1-1 với 4 Virtue/work_type gốc (Fortitude→Instinct, Prudence→
# Insight, Temperance→Attachment, Justice→Repression) — hiệu ứng THẬT quy đổi cho bot:
# game gốc panic khiến Agent gây hại lan sang những Agent KHÁC đứng gần; bot không có
# "đứng gần" theo nghĩa đó, nên đổi thành gây hại lan sang CHÍNH tiến trình Breach —
# kéo NGƯỢC đồng hồ leo Tầng (ab.stage_changed_at, core/lcorp.py::escalate_breach())
# đúng `shock_hours` bên dưới, tức RÚT NGẮN thời gian còn lại trước khi Dị Thường leo
# Tầng kế tiếp. Xem core/lcorp.py::apply_panic_shock() — hàm ở ĐÂY chỉ tính flavor + số
# giờ kéo lùi, KHÔNG tự đụng vào Abnormality (giữ đúng vai trò thuần dữ liệu nhân viên).
# ---------------------------------------------------------------
PANIC_BY_VIRTUE: dict[str, dict[str, str]] = {
    "fortitude": {
        "name": "🔪 Hoảng Loạn Giết Chóc (Murder)",
        "flavor": "Bản năng sinh tồn lấn át lý trí — họ lao thẳng vào dị thể, không còn phân biệt được đâu là nguy hiểm.",
    },
    "prudence": {
        "name": "💊 Hoảng Loạn Tự Sát (Suicide)",
        "flavor": "Tinh thần sụp đổ hoàn toàn — họ đứng chết lặng giữa buồng quản thúc, không còn phản ứng được gì.",
    },
    "temperance": {
        "name": "🚶 Hoảng Loạn Lang Thang (Wander)",
        "flavor": "Họ rời hẳn vị trí, lang thang vô định quanh khu vực quản thúc, bỏ mặc mọi quy trình an toàn.",
    },
    "justice": {
        "name": "💣 Hoảng Loạn Phá Hoại (Sabotage)",
        "flavor": "Cơn hoảng loạn khiến họ thao tác sai quy trình, vô tình phá luôn chính hàng rào vừa dựng lên.",
    },
}

# Mỗi Cấp Virtue (1-5, EX tính ngang 5 — xem stat_level_number()) kéo lùi ĐÚNG 0.1h (6
# phút) đồng hồ leo Tầng Breach. Cấp V/EX hoảng loạn dữ nhất, kéo lùi tới 0.5h (30 phút)
# — so với ngưỡng leo Tầng NGẮN NHẤT hiện có (SPREAD_NEW_CHANNEL_EVERY_HOURS=1.0h ở
# core/lcorp.py) vẫn chỉ chiếm nửa mốc, KHÔNG đủ 1 mình đẩy leo Tầng ngay lập tức, chỉ
# rút ngắn thời gian CÒN LẠI — mirror ĐÚNG "panic của Agent giỏi gây hậu quả lớn hơn hẳn
# Agent non", nhưng vẫn kẹp mức độ để 1 lần Panic đơn lẻ không lập tức đánh sập cả ca.
PANIC_SHOCK_HOURS_PER_LEVEL = 0.1


def trigger_panic_event(bot, user_id: int, work_type: str) -> dict | None:
    """Gọi ngay khi 1 nhân viên VỪA chứng kiến Dị Thường họ đang thao tác Breach (xem
    khối comment ở trên để biết thời điểm chính xác) — trả về dict flavor + số giờ cần
    kéo lùi cho core/lcorp.py::apply_panic_shock(), hoặc None nếu `work_type` lạ (không
    nên xảy ra, work_type đã validate ở tầng gọi trước khi tới đây).

    Trả về:
        {"virtue": str, "level": int (1-5), "name": str, "flavor": str,
         "shock_hours": float}
    """
    virtue = VIRTUE_BY_WORK_TYPE.get(work_type)
    if virtue is None:
        return None
    level = stat_level_number(virtue_level(bot, user_id, virtue))
    info = PANIC_BY_VIRTUE[virtue]
    return {
        "virtue": virtue,
        "level": level,
        "name": info["name"],
        "flavor": info["flavor"],
        "shock_hours": level * PANIC_SHOCK_HOURS_PER_LEVEL,
    }


# ---------------------------------------------------------------
# HIỂN THỊ
# ---------------------------------------------------------------
def virtue_bar(value: float, length: int = 10) -> str:
    ratio = max(0.0, min(1.0, (value - STAT_MIN) / (STAT_MAX - STAT_MIN)))
    filled = round(ratio * length)
    return "🟩" * filled + "⬛" * (length - filled) + f" `{round(value)}/100`"


def employee_stats_lines(bot, user_id: int) -> list[str]:
    """4 dòng hiển thị (1 dòng/chỉ số, kèm thanh bar + tác dụng ngắn gọn) — Cog tự ghép
    vào embed (VD /lcorp_employee, hoặc chèn thêm ở /lcorp_info)."""
    stats = get_employee_stats(bot, user_id)
    return [
        f"{VIRTUE_DISPLAY_NAMES[v]} — Cấp **{stat_level_roman(stats[v])}**: {virtue_bar(stats[v])}\n　_{VIRTUE_EFFECT_TEXT[v]}_"
        for v in VIRTUE_ORDER
    ]