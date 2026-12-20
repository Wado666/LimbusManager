"""core/world_event.py

Hệ thống "Đợt Tràn Ô Nhiễm" (Apocalypse Wave) — do ADMIN CHỦ ĐỘNG kích hoạt qua
`/apoc_start` (xem cogs/apocalypse.py), KHÔNG tự chạy nền nếu chưa bật. Mô phỏng
quái/id từ Dungeon THOÁT RA các kênh ngoài Dungeon:

    1. Mỗi ĐỢT (wave) roll 1 NGƯỠNG "Tận Thế" ngẫu nhiên 20-100 id thoát ra CÙNG LÚC
       (roll lại mỗi lần Admin bắt đầu 1 đợt mới qua start_wave() — KHÁC nhau mỗi đợt).
    2. Thay vì random 1-2 tiếng/lần như trước, hệ thống tự sinh 1 "Đợt Spawn" ĐÚNG vào
       3 MỐC GIỜ CỐ ĐỊNH mỗi ngày (xem SPAWN_SCHEDULE_HOURS_UTC — mặc định 5h/9h/13h
       UTC, tức 12h/16h/20h giờ Việt Nam), để Fixer biết trước lịch mà chủ động "đi
       làm", thay vì phải chờ ngẫu nhiên. Mốc 13h UTC (20h giờ VN) là mốc ĐẶC BIỆT (xem SPECIAL_HOUR) — tỉ lệ ra Boss ở mốc này cao hẳn hơn 2
       mốc còn lại (xem SPECIAL_HOUR_BOSS_CHANCE), tạo cảm giác "càng về cuối ngày càng
       căng thẳng". HOẶC 5-10 quái thường thoát ra (đa số), HOẶC 1-2 Boss (xem
       BOSS_SPAWN_CHANCE cho 2 mốc thường — ASSUMPTION 25%, canh chỉnh lại sau). Số quái/
       Boss "thoát ra" hiển thị trong thông báo (event["amount"]) và số quái được rải
       vào kênh CHỈ để hiển thị/rải quái — KHÔNG còn liên quan gì tới % cộng vào
       escaped_count nữa (xem điểm 3 dưới đây, SPAWN_CONTRIBUTION_PERCENT).
    3. escaped_count cộng dồn theo TỪNG ĐỢT Spawn — cộng theo amount (số quái/id thật đã
       thoát ra) đã QUY ĐỔI về tỉ lệ so với mức TRUNG BÌNH của đúng loại spawn đó (mob
       hay Boss), rồi nhân với SPAWN_CONTRIBUTION_PERCENT (mặc định 50%) của `threshold`
       hiện tại (làm tròn, sàn 1 — xem roll_spawn_batch()) -> 1 đợt roll ra ĐÚNG mức
       trung bình sẽ cộng khoảng 50% ngưỡng, roll nhiều/ít hơn trung bình thì cộng
       nhiều/ít hơn 50% tương ứng. Fixer (có role "office", xem cogs/apocalypse.py) hạ
       quái tương ứng trong Dungeon qua Quest -> trừ ngược escaped_count
       (record_quest_kill()) để NGĂN đợt tràn chạm ngưỡng.
    4. escaped_count chạm ĐÚNG 100% ngưỡng -> "Tận Thế" coi như KÍCH HOẠT (world_phase
       chuyển "apocalypse" — CẢNH BÁO, chưa phải hết đường). escaped_count tiếp tục leo
       thêm 50% NỮA (150% ngưỡng gốc, xem CORROSION_RAIN_MULTIPLIER) -> "Cơn Mưa Ăn
       Mòn" xảy ra, world_phase chuyển "post_apocalypse" VĨNH VIỄN (không tự lùi lại,
       phải Admin chủ động reset qua force_reset_world() nếu muốn chơi lại từ đầu).
    5. "Cơn Mưa Ăn Mòn" CŨNG có thể bị kích hoạt TRỰC TIẾP, độc lập với escaped_count,
       nếu 1 Bạch Tư Tế bị Ăn Mòn hoàn toàn (xem core/corrosion_cult.py — Cog PHẢI tự
       gọi trigger_corrosion_rain() ở đây khi corrosion_cult.pray() trả về
       overflowed_priest=True, vì corrosion_cult.py KHÔNG import module này để tránh
       phụ thuộc vòng — Cog đứng giữa 2 module đó).

⚠️ Toàn bộ số liệu ngưỡng/tỉ lệ dưới đây là ƯỚC LƯỢNG BAN ĐẦU (ASSUMPTION) do brainstorm
gốc chưa chốt số cụ thể — chỉnh trực tiếp các hằng số bên dưới khi cần cân bằng lại,
không cần sửa logic. Riêng SPAWN_SCHEDULE_HOURS_UTC/SPECIAL_HOUR ĐÃ CHỐT theo yêu cầu
(12h/16h/20h, 20h đặc biệt) — chỉ cần quy đổi múi giờ nếu muốn tính theo giờ địa phương
(xem ghi chú ngay tại hằng số đó).
"""
import datetime
import random

WAVE_THRESHOLD_MIN = 20     # Ngưỡng Tận Thế thấp nhất có thể roll ra cho 1 đợt
WAVE_THRESHOLD_MAX = 100    # Ngưỡng Tận Thế cao nhất có thể roll ra cho 1 đợt
CORROSION_RAIN_MULTIPLIER = 1.5  # 100% ngưỡng gốc + 50% thêm = 150% -> Cơn Mưa Ăn Mòn

# ⏰ LỊCH SPAWN CỐ ĐỊNH — thay cho random 1-2h/lần trước đây, để Fixer biết trước lịch
# mà chủ động "đi làm" thay vì phải ngồi chờ ngẫu nhiên (theo yêu cầu: "kiếm công ăn
# việc làm cho Fixer" + "theo chu kỳ, kiểu 12h, 16h và đặc biệt là 20h").
#
# ⚠️ GIỜ UTC: server Discord/máy chủ bot chạy giờ UTC — ĐÃ QUY ĐỔI SẴN sang đúng
# 12h/16h/20h giờ VIỆT NAM (UTC+7), nên bạn không cần tự tính nữa: 12h/16h/20h VN =
# 5h/9h/13h UTC. Nếu server bot của bạn KHÔNG chạy giờ VN (hiếm, chỉ nếu deploy ở múi
# giờ khác), tự quy đổi lại theo múi giờ THẬT của server. Danh sách PHẢI tăng dần trong
# ngày (0-23) để _schedule_next_spawn() tìm mốc kế tiếp đúng thứ tự — không tự sort lại.
SPAWN_SCHEDULE_HOURS_UTC = [5, 9, 13]  # = 12h / 16h / 20h giờ Việt Nam (UTC+7)

# Mốc ĐẶC BIỆT trong SPAWN_SCHEDULE_HOURS_UTC — tỉ lệ ra Boss ở mốc này cao hẳn hơn
# (SPECIAL_HOUR_BOSS_CHANCE) so với BOSS_SPAWN_CHANCE của 2 mốc thường, đúng tinh thần
# "càng về cuối ngày càng căng thẳng" đã thống nhất. 13h UTC = 20h giờ Việt Nam.
SPECIAL_HOUR = 13  # = 20h giờ Việt Nam (UTC+7)
SPECIAL_HOUR_BOSS_CHANCE = 0.75  # ASSUMPTION — canh chỉnh lại nếu thấy quá nặng/nhẹ

MOB_SPAWN_MIN = 5
MOB_SPAWN_MAX = 10
BOSS_SPAWN_MIN = 1
BOSS_SPAWN_MAX = 2
BOSS_SPAWN_CHANCE = 0.25  # ASSUMPTION: 25% mỗi đợt spawn là Boss thay vì quái thường

# 📈 % TRUNG BÌNH mỗi đợt Spawn cộng vào thanh Tận Thế — amount (số quái/Boss thoát ra
# thật) VẪN quyết định trực tiếp cộng nhiều hay ít (amount cao hơn -> % cộng cao hơn,
# amount thấp hơn -> % cộng thấp hơn), CHỈ là được QUY ĐỔI theo tỉ lệ so với mức
# TRUNG BÌNH của đúng loại spawn đó (mob hay boss, xem MOB_SPAWN_AVG/BOSS_SPAWN_AVG bên
# dưới), rồi nhân với SPAWN_CONTRIBUTION_PERCENT — để 1 đợt roll ra đúng mức TRUNG BÌNH
# (VD mob=7-8 con, boss=1-2 con) sẽ cộng ĐÚNG khoảng 50% ngưỡng, đợt roll cao hơn trung
# bình cộng hơn 50%, thấp hơn thì cộng dưới 50%.
# ASSUMPTION: 0.5 (trung bình 50%/đợt) — chỉnh trực tiếp hằng số này nếu muốn nhanh/chậm
# hơn (VD 0.34 -> trung bình cần 3 đợt mới đầy, 1.0 -> trung bình đầy ngay sau 1 đợt).
SPAWN_CONTRIBUTION_PERCENT = 0.5
MOB_SPAWN_AVG = (MOB_SPAWN_MIN + MOB_SPAWN_MAX) / 2   # 7.5 — mốc "trung bình" cho quái thường
BOSS_SPAWN_AVG = (BOSS_SPAWN_MIN + BOSS_SPAWN_MAX) / 2  # 1.5 — mốc "trung bình" cho Boss

PHASE_NORMAL = "normal"
PHASE_APOCALYPSE = "apocalypse"            # Cảnh báo — escaped_count đã chạm 100% ngưỡng
PHASE_POST_APOCALYPSE = "post_apocalypse"  # Cơn Mưa Ăn Mòn đã xảy ra — VĨNH VIỄN tới khi Admin reset


class WorldEventState:
    """State CHUNG cho 1 server (guild) — dùng bot.world_event_state[guild_id]."""

    def __init__(self):
        self.wave_active = False
        self.threshold = 0
        self.escaped_count = 0
        self.world_phase = PHASE_NORMAL
        self.next_spawn_at: str | None = None   # ISO datetime UTC, None nếu chưa lên lịch
        self.wave_started_at: str | None = None
        self.spawn_history: list[dict] = []      # tối đa 20 log gần nhất, mới nhất ở cuối

    def to_dict(self) -> dict:
        return {
            "wave_active": self.wave_active,
            "threshold": self.threshold,
            "escaped_count": self.escaped_count,
            "world_phase": self.world_phase,
            "next_spawn_at": self.next_spawn_at,
            "wave_started_at": self.wave_started_at,
            "spawn_history": self.spawn_history,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "WorldEventState":
        obj = cls()
        obj.wave_active = d.get("wave_active", False)
        obj.threshold = d.get("threshold", 0)
        obj.escaped_count = d.get("escaped_count", 0)
        obj.world_phase = d.get("world_phase", PHASE_NORMAL)
        obj.next_spawn_at = d.get("next_spawn_at")
        obj.wave_started_at = d.get("wave_started_at")
        obj.spawn_history = d.get("spawn_history", [])
        return obj


def start_wave(state: WorldEventState) -> int:
    """Admin kích hoạt 1 đợt Tràn Ô Nhiễm MỚI. Roll ngẫu nhiên ngưỡng Tận Thế (20-100),
    reset escaped_count về 0, lên lịch đợt spawn đầu tiên. KHÔNG cho phép "hạ nhiệt"
    world_phase đang là post_apocalypse (phải force_reset_world() riêng, có chủ đích,
    tránh Admin vô tình xoá trạng thái Hậu Tận Thế chỉ bằng cách bật lại wave).
    Trả về ngưỡng vừa roll được."""
    state.wave_active = True
    state.threshold = random.randint(WAVE_THRESHOLD_MIN, WAVE_THRESHOLD_MAX)
    state.escaped_count = 0
    state.wave_started_at = datetime.datetime.utcnow().isoformat()
    _schedule_next_spawn(state)
    return state.threshold


def stop_wave(state: WorldEventState) -> None:
    """Admin TẠM DỪNG đợt hiện tại — KHÔNG đụng tới world_phase (nếu đã apocalypse/
    post_apocalypse thì vẫn giữ nguyên, chỉ ngừng spawn thêm)."""
    state.wave_active = False
    state.next_spawn_at = None


def force_reset_world(state: WorldEventState) -> None:
    """Admin RESET HOÀN TOÀN về trạng thái ban đầu — kể cả world_phase (dùng khi muốn
    "world reset" sau 1 chu kỳ Hậu Tận Thế, hoặc sửa lỗi test). CHỦ Ý tách riêng khỏi
    stop_wave()/start_wave() để không ai vô tình xoá post_apocalypse."""
    state.wave_active = False
    state.threshold = 0
    state.escaped_count = 0
    state.world_phase = PHASE_NORMAL
    state.next_spawn_at = None
    state.wave_started_at = None
    state.spawn_history = []


def _schedule_next_spawn(state: WorldEventState) -> None:
    """Tìm mốc giờ CỐ ĐỊNH kế tiếp trong SPAWN_SCHEDULE_HOURS_UTC (mặc định 5h/9h/13h
    UTC = 12h/16h/20h giờ Việt Nam)
    tính từ hiện tại — nếu hôm nay đã qua hết cả 3 mốc, tự động lấy mốc ĐẦU TIÊN của
    NGÀY MAI. Thay hẳn cơ chế random 60-120 phút cũ (SPAWN_INTERVAL_MIN/MAX_MINUTES đã
    bị xoá) — giờ lịch spawn LUÔN cố định, không còn ngẫu nhiên nữa."""
    now = datetime.datetime.utcnow()
    for hour in SPAWN_SCHEDULE_HOURS_UTC:
        candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if candidate > now:
            state.next_spawn_at = candidate.isoformat()
            return
    # Đã qua hết mốc hôm nay -> lấy mốc đầu tiên của ngày mai.
    first_hour = SPAWN_SCHEDULE_HOURS_UTC[0]
    tomorrow = (now + datetime.timedelta(days=1)).replace(
        hour=first_hour, minute=0, second=0, microsecond=0
    )
    state.next_spawn_at = tomorrow.isoformat()


def is_spawn_due(state: WorldEventState) -> bool:
    """True nếu đã tới giờ sinh 1 đợt Spawn mới — Cog nên gọi hàm này trong 1
    `tasks.loop` chạy mỗi phút (giống autosave_loop trong main.py), TƯƠNG TỰ cách
    Hardcore Mode dùng _current_week_key() để tự phát hiện sang tuần mới."""
    if not state.wave_active or state.next_spawn_at is None:
        return False
    return datetime.datetime.utcnow() >= datetime.datetime.fromisoformat(state.next_spawn_at)


def roll_spawn_batch(state: WorldEventState) -> dict:
    """Roll 1 đợt Spawn (quái thường HOẶC Boss), cộng vào escaped_count, lên lịch đợt
    kế tiếp theo ĐÚNG lịch cố định (xem SPAWN_SCHEDULE_HOURS_UTC). Trả về dict mô tả đợt
    vừa spawn (Cog dùng để build embed thông báo):
        {"kind": "mob"|"boss", "amount": int, "contribution": int,
         "apocalypse_triggered": bool, "corrosion_rain_triggered": bool}

    `amount` = số quái/Boss THẬT đã spawn (dùng để thông báo + rải vào kênh, xem
    cogs/apocalypse.py) — VẪN quyết định trực tiếp `contribution` cộng nhiều hay ít.
    `contribution` = threshold * SPAWN_CONTRIBUTION_PERCENT * (amount / mức TRUNG BÌNH
    của đúng loại spawn đó — MOB_SPAWN_AVG hoặc BOSS_SPAWN_AVG), làm tròn, sàn 1 — nghĩa
    là 1 đợt roll ra ĐÚNG mức trung bình sẽ cộng ĐÚNG khoảng 50% ngưỡng, roll cao hơn
    trung bình cộng hơn 50%, roll thấp hơn cộng dưới 50% (KHÔNG còn cố định tuyệt đối
    như trước, nhưng canh chỉnh sao cho đợt trung bình luôn rơi vào khoảng 50%).

    ⚠️ Nếu đợt Spawn này rơi ĐÚNG vào SPECIAL_HOUR (mặc định 13h UTC = 20h giờ VN — xem lịch ở
    SPAWN_SCHEDULE_HOURS_UTC), dùng SPECIAL_HOUR_BOSS_CHANCE (cao hơn hẳn) thay cho
    BOSS_SPAWN_CHANCE thường, đúng tinh thần "càng về cuối ngày càng căng thẳng"."""
    is_special_hour = datetime.datetime.utcnow().hour == SPECIAL_HOUR
    boss_chance = SPECIAL_HOUR_BOSS_CHANCE if is_special_hour else BOSS_SPAWN_CHANCE
    is_boss = random.random() < boss_chance
    if is_boss:
        amount = random.randint(BOSS_SPAWN_MIN, BOSS_SPAWN_MAX)
        kind = "boss"
    else:
        amount = random.randint(MOB_SPAWN_MIN, MOB_SPAWN_MAX)
        kind = "mob"

    # Quy đổi amount vừa roll về tỉ lệ so với mức "trung bình" của ĐÚNG loại spawn đó
    # (mob dùng MOB_SPAWN_AVG, boss dùng BOSS_SPAWN_AVG) rồi nhân với ngưỡng hiện tại *
    # SPAWN_CONTRIBUTION_PERCENT -> roll ra càng nhiều quái/Boss thì % cộng vào càng
    # cao, roll ít thì cộng ít, nhưng đợt "trung bình" luôn rơi đúng khoảng 50% ngưỡng.
    # Sàn 1 -> dù ra kết quả làm tròn về 0 vẫn cộng tối thiểu 1, không để 1 đợt spawn
    # thật sự "không tính gì" vào escaped_count.
    avg_amount = BOSS_SPAWN_AVG if is_boss else MOB_SPAWN_AVG
    contribution = max(1, round(state.threshold * SPAWN_CONTRIBUTION_PERCENT * (amount / avg_amount)))

    threshold_result = record_escape(state, contribution)
    event = {
        "kind": kind, "amount": amount, "contribution": contribution,
        "at": datetime.datetime.utcnow().isoformat(),
    }
    event.update(threshold_result)

    state.spawn_history.append(event)
    state.spawn_history = state.spawn_history[-20:]

    if state.wave_active:
        _schedule_next_spawn(state)
    return event


def record_escape(state: WorldEventState, amount: int) -> dict:
    """Cộng thẳng `amount` quái/id thoát ra vào escaped_count (dùng khi Cog tự phát
    hiện quái thoát ra qua nguồn khác ngoài roll_spawn_batch(), VD lệnh Admin thủ công)
    rồi kiểm tra 2 tầng ngưỡng."""
    state.escaped_count += amount
    return _check_thresholds(state)


def record_quest_kill(state: WorldEventState, amount: int) -> int:
    """Fixer (role office) hoặc Admin hạ quái TƯƠNG ỨNG trong Dungeon qua Quest -> trừ
    ngược escaped_count (kẹp sàn 0) để ngăn đợt tràn chạm ngưỡng. Trả về escaped_count
    còn lại sau khi trừ."""
    state.escaped_count = max(0, state.escaped_count - amount)
    return state.escaped_count


def _check_thresholds(state: WorldEventState) -> dict:
    """Kiểm tra escaped_count đã chạm 100% (Tận Thế) hay 150% (Cơn Mưa Ăn Mòn) ngưỡng
    hiện tại chưa. world_phase CHỈ ĐI TỚI, không tự lùi lại (kể cả khi escaped_count
    sau đó bị trừ bớt qua record_quest_kill() — Tận Thế coi như "đã xảy ra rồi")."""
    result = {"apocalypse_triggered": False, "corrosion_rain_triggered": False}
    if state.threshold <= 0:
        return result

    ratio = state.escaped_count / state.threshold
    if ratio >= 1.0 and state.world_phase == PHASE_NORMAL:
        state.world_phase = PHASE_APOCALYPSE
        result["apocalypse_triggered"] = True
    if ratio >= CORROSION_RAIN_MULTIPLIER and state.world_phase != PHASE_POST_APOCALYPSE:
        trigger_corrosion_rain(state)
        result["corrosion_rain_triggered"] = True
    return result


def trigger_corrosion_rain(state: WorldEventState) -> None:
    """Kích hoạt Cơn Mưa Ăn Mòn — world_phase chuyển VĨNH VIỄN sang post_apocalypse,
    dừng luôn đợt Spawn đang chạy (không còn ý nghĩa tiếp tục tràn quái sau khi thế
    giới đã chính thức bước vào Hậu Tận Thế).

    Có 2 nguồn gọi hàm này:
        1. Nội bộ, từ _check_thresholds() khi escaped_count vượt 150% ngưỡng gốc.
        2. TỪ BÊN NGOÀI (cogs/apocalypse.py), khi core/corrosion_cult.py::pray() trả
           về overflowed_priest=True (1 Bạch Tư Tế vừa bị Ăn Mòn hoàn toàn) — Cog tự
           gọi world_event.trigger_corrosion_rain(guild_state) ngay sau đó."""
    state.world_phase = PHASE_POST_APOCALYPSE
    state.wave_active = False
    state.next_spawn_at = None


def progress_percent(state: WorldEventState) -> float:
    """% escaped_count so với ngưỡng hiện tại (có thể vượt quá 100%, thậm chí 150%+)."""
    if state.threshold <= 0:
        return 0.0
    return round(state.escaped_count / state.threshold * 100, 1)


# ---------------------------------------------------------------
# 🧪 ADMIN / TEST — ép world_phase (Tận Thế/Cơn Mưa Ăn Mòn) để Admin test hiệu ứng liên
# quan (VD gán role Tận Thế cho toàn server) mà KHÔNG cần chờ escaped_count leo thật tới
# ngưỡng, rồi khôi phục CHÍNH XÁC trạng thái server gốc sau khi test xong — xem
# cogs/apocalypse.py::apoc_admin_test/_restore để biết luồng đầy đủ kèm gán/gỡ role hàng
# loạt và lưu/nạp backup qua core/storage.py.
# ---------------------------------------------------------------
def snapshot_state(state: WorldEventState) -> dict:
    """[ADMIN/TEST] Chụp lại NGUYÊN VẸN trạng thái thế giới hiện tại TRƯỚC khi Admin ép
    kích hoạt Tận Thế/Cơn Mưa Ăn Mòn để test — Cog lưu dict này (bot.apoc_test_backups,
    có persist qua core/storage.py để sống sót qua restart bot), dùng cho restore_state()
    ngay sau khi test xong. Chủ ý KHÔNG chỉ force_reset_world(), vì server có thể đang có
    1 Đợt Tràn THẬT dang dở (escaped_count, threshold, lịch sử spawn...) — reset cứng sẽ
    xoá oan tiến độ thật đó."""
    return state.to_dict()


def restore_state(state: WorldEventState, snapshot: dict) -> None:
    """[ADMIN/TEST] Khôi phục state về ĐÚNG như snapshot_state() đã lưu trước đó."""
    state.wave_active = snapshot["wave_active"]
    state.threshold = snapshot["threshold"]
    state.escaped_count = snapshot["escaped_count"]
    state.world_phase = snapshot["world_phase"]
    state.next_spawn_at = snapshot["next_spawn_at"]
    state.wave_started_at = snapshot["wave_started_at"]
    state.spawn_history = list(snapshot["spawn_history"])


def admin_force_phase(state: WorldEventState, phase: str) -> None:
    """[ADMIN/TEST] Ép THẲNG world_phase sang `phase` để Admin test hiệu ứng liên quan
    (VD gán role Tận Thế toàn server) mà KHÔNG cần chờ escaped_count leo thật tới ngưỡng.
    Chủ ý KHÔNG đụng escaped_count/threshold/wave_active — chỉ đổi mỗi phase, để
    snapshot_state()/restore_state() phía trên khôi phục lại chính xác 100% sau khi test."""
    if phase not in (PHASE_NORMAL, PHASE_APOCALYPSE, PHASE_POST_APOCALYPSE):
        raise ValueError(f"Phase không hợp lệ: {phase}")
    state.world_phase = phase


def phase_display(phase: str) -> str:
    return {
        PHASE_NORMAL: "🟢 Bình Thường",
        PHASE_APOCALYPSE: "🟠 Tận Thế (Cảnh Báo)",
        PHASE_POST_APOCALYPSE: "⚫ Hậu Tận Thế (Cơn Mưa Ăn Mòn đã xảy ra)",
    }.get(phase, phase)