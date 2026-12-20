"""core/corrosion_cult.py

Cơ chế Cầu Nguyện & Ăn Mòn cho 2 role tôn giáo (gán bằng role Discord, Admin tự thêm
sau — xem TIN_DO_ROLE_ID / BACH_TU_TE_ROLE_ID trong config.py):

    🙏 Tín Đồ (Believer) — cần TỐI THIỂU 3 người CÙNG LÚC bấm cầu nguyện chung 1 lượt
       (xem TIN_DO_MIN_PRAYERS). Mỗi lượt, MỌI người tham gia đều nhận thêm Ăn Mòn.
       Cầu nguyện ĐỀU ĐẶN mỗi ngày -> giảm dần lượng Ăn Mòn nhận thêm (kỷ luật hành lễ
       "tiêu hoá" Ăn Mòn tốt hơn, xem _streak_multiplier()); bỏ lỡ ngày nào -> PHẠT
       ngược lại (dồn nợ, lượt cầu nguyện kế tiếp nhận NHIỀU Ăn Mòn hơn).

    ⛪ Bạch Tư Tế (White Priest) — cầu nguyện MỘT MÌNH (không cần/được ghép nhóm).
       Thanh Ăn Mòn của họ RỘNG và LỚN hơn Tín Đồ (BACH_TU_TE_MAX_CORROSION), nhưng họ
       CHỈ TÍCH LUỸ — không có cơ chế streak/giảm nào cả, KHÔNG THỂ tránh khỏi Ăn Mòn,
       chỉ trì hoãn được nhờ thanh chứa lớn hơn. (Lấy cảm hứng Lily — Ender Lilies:
       thanh tẩy rất nhiều lần xuyên suốt "sự nghiệp" mới ngả đen hoàn toàn — xem
       khối hằng số TIN_DO_*/BACH_TU_TE_* bên dưới, đã tăng cap + giảm gain/lượt so
       với bản đầu để khớp nhịp độ đó, KHÔNG còn đầy chỉ sau 10-13 lượt như trước.)

Khi thanh Ăn Mòn của 1 người ĐẦY -> họ TỰ ĐỘNG bị đưa vào "Chế Độ Ăn Mòn": Id của họ bị
điều khiển tấn công NGẪU NHIÊN người khác để LÂY Ăn Mòn (như 1 dạng lây nhiễm, nhưng khó
lây hơn hẳn so với DoT thường trong game — xem INFECTION_CHANCE). Bị hạ trong lúc Ăn Mòn
-> cần đúng RESPAWN_DAYS_AFTER_CORRUPTED_DEATH (7) ngày mới "hồi sinh" trở lại.

🕊️ CẦU NGUYỆN = THANH TẨY THẬT (không chỉ tự rước Ăn Mòn vào mình):
    - Mỗi lượt cầu nguyện HỢP LỆ (dù có target hay không) đều tự trừ ngược 1 lượng vào
      escaped_count của world_event ("Thanh Tẩy" ambient corruption của server) — xem
      "world_purify_amount" trong dict trả về của pray(). CHỦ Ý pray() KHÔNG tự đụng
      vào core/world_event.py (tránh phụ thuộc vòng, giống lý do overflowed_priest ở
      trên) — Cog tự đọc world_purify_amount rồi gọi world_event.record_quest_kill().
    - Người tham gia cầu nguyện có thể chỉ định THÊM 1 `target` (Tín Đồ hoặc Bạch Tư
      Tế khác, không nhất thiết cùng role với nhóm đang cầu nguyện) để "thanh tẩy"
      riêng người đó — NHƯNG target BẮT BUỘC phải ĐÃ BỊ FIXER HẠ GỤC trong lúc Ăn Mòn
      (tức đang có respawn_at, chờ hồi sinh 7 ngày — xem mark_corrupted_death()).
      Người ĐANG Ăn Mòn nhưng vẫn còn tự do đi lại/tấn công ngoài kia (chưa từng bị hạ
      gục) KHÔNG thể là target — đúng vòng lặp "Fixer săn hạ trước, Cult mới cứu được
      sau". Xem PURIFY_DELAY_SECONDS: không giải thoát NGAY LẬP TỨC, mà bắt đầu 1
      khoảng "ủ" 5 phút trước khi target thật sự thoát Ăn Mòn (complete_purify(), do
      Cog tự poll qua is_purify_ready() trong cùng task loop đang check
      is_respawn_ready()) — tránh spam 1 lượt cầu nguyện là cứu ngay lập tức, đồng
      thời tạo khoảng hở để họ vẫn có thể bị hạ gục giữa lúc đang chờ (rồi lại chờ
      hồi sinh 7 ngày mới — mark_corrupted_death() sẽ HUỶ luôn quá trình thanh tẩy dở
      dang đó vì respawn_at bị set lại từ đầu).

🌧️ RIÊNG Bạch Tư Tế: nếu HỌ bị Ăn Mòn hoàn toàn (đầy thanh) -> lượng Ô Nhiễm họ tích luỹ
BAY HƠI và NGƯNG TỤ thành "Cơn Mưa Ăn Mòn" — kích hoạt world_phase "post_apocalypse"
NGAY LẬP TỨC, độc lập với thanh Tận Thế toàn server (xem core/world_event.py). Module
này CHỦ Ý KHÔNG import core/world_event.py trực tiếp (tránh phụ thuộc vòng/coupling
không cần thiết) — hàm pray() chỉ TRẢ VỀ cờ `overflowed_priest`, Cog (đứng giữa 2
module) PHẢI tự gọi world_event.trigger_corrosion_rain(guild_state) ngay khi thấy cờ
này bật.

⚠️ Toàn bộ số liệu dưới đây là ƯỚC LƯỢNG BAN ĐẦU (ASSUMPTION) — chỉnh trực tiếp các
hằng số khi cần cân bằng lại, không cần sửa logic.
"""
import datetime
import random

ROLE_TIN_DO = "tin_do"
ROLE_BACH_TU_TE = "bach_tu_te"

TIN_DO_MAX_CORROSION = 320      # (ĐÃ TĂNG từ 100) — ASSUMPTION, tránh đầy chỉ sau ~7 lượt
TIN_DO_PRAYER_GAIN = 6          # (ĐÃ GIẢM từ 15) mỗi lượt cầu nguyện nhóm (>=3 Tín Đồ) +6
TIN_DO_MIN_PRAYERS = 3

BACH_TU_TE_MAX_CORROSION = 650  # (ĐÃ TĂNG từ 250) "rộng và lớn hơn" Tín Đồ — vẫn ~2x,
                                 # nhưng đủ dài hơi để thanh tẩy hàng chục lượt mới ngả
                                 # đen hoàn toàn (kiểu Lily — Ender Lilies), ASSUMPTION
BACH_TU_TE_PRAYER_GAIN = 8      # (ĐÃ GIẢM từ 20) ASSUMPTION

# ---------------------------------------------------------------
# 🕊️ THANH TẨY THẬT — mỗi lượt cầu nguyện hợp lệ trừ ngược escaped_count của
# world_event (xem pray() / docstring đầu file). ASSUMPTION, chỉnh trực tiếp khi cần
# cân bằng lại so với tốc độ tràn quái của core/world_event.py.
# ---------------------------------------------------------------
TIN_DO_WORLD_PURIFY = 4         # nhân theo SỐ NGƯỜI tham gia (nhóm đông thanh tẩy mạnh hơn)
BACH_TU_TE_WORLD_PURIFY = 10    # cố định, vì luôn cầu nguyện một mình

# ⏳ Thời gian "ủ" trước khi 1 người ĐƯỢC thanh tẩy (target của pray()) thật sự thoát
# Ăn Mòn — KHÔNG giải thoát ngay lập tức, xem complete_purify()/is_purify_ready().
PURIFY_DELAY_SECONDS = 300      # 5 phút

# Kỷ luật hành lễ (CHỈ áp dụng cho Tín Đồ — Bạch Tư Tế không có cơ chế giảm nào):
STREAK_DISCOUNT_PER_DAY = 0.05  # mỗi ngày liên tiếp cầu nguyện -> giảm thêm 5% lượng nhận
STREAK_DISCOUNT_MAX = 0.5       # trần giảm tối đa 50% dù streak dài cỡ nào
MISSED_DAY_PENALTY = 0.10       # bỏ lỡ mỗi ngày -> phạt thêm 10% lượng nhận ở lượt kế tiếp
MISSED_DAY_PENALTY_MAX = 1.0    # trần phạt tối đa +100% (x2)

INFECTION_CHANCE = 0.15   # ASSUMPTION: 15% mỗi đòn tấn công trong Chế Độ Ăn Mòn lây được
                           # Ăn Mòn cho nạn nhân — CỐ Ý thấp hơn hẳn tỉ lệ DoT thường
                           # (VD Ardor Blossom luôn 100% áp Bỏng) để đúng tinh thần "khó
                           # lây hơn" đã yêu cầu.
INFECTION_GAIN = 10        # Lượng Ăn Mòn nạn nhân nhận nếu bị lây trúng.

RESPAWN_DAYS_AFTER_CORRUPTED_DEATH = 7

# ---------------------------------------------------------------
# 🎭 CHẾ ĐỘ ĐIỀU KHIỂN khi ĐANG Ăn Mòn (is_corrupted=True) trong World Corrosion Battle
# (core/battle.py::Battle(world_corrosion_mode=True)) — người chơi tự chọn/đổi qua
# `/corrosion_mode` (cogs/apocalypse.py), đổi được BẤT CỨ LÚC NÀO kể cả giữa trận (áp
# dụng từ lượt hành động KẾ TIẾP, không hồi tố lượt đã roll):
#
#   🎭 ROLEPLAY (mặc định — giữ ĐÚNG hành vi từ trước tới giờ, KHÔNG đổi gì) — "hoá
#      thân" vào thực thể Ăn Mòn: về mặt TÂM LÝ đã mất ý chí, nhưng người chơi vẫn tự
#      gõ lệnh `/attack`, `/block`, `/skill`... điều khiển cơ thể đang Distortion y hệt
#      PvP thường.
#   🤖 AI — mất kiểm soát HOÀN TOÀN, bot tự roll hành động thay (không cần/không thể tự
#      gõ lệnh nữa) — cogs/combat.py hiện thực bằng cách TÁI DÙNG NGUYÊN VẸN engine "AFK
#      AI" đã có sẵn của core/battle.py (Battle.apply_afk_ai() — vốn thiết kế cho người
#      treo máy quá 5 phút): CHỈ cần ép player["is_afk"]=True NGAY LÚC BẮT ĐẦU TRẬN thay
#      vì chờ 300 giây phát hiện AFK thật, mọi logic random Attack/Block/Evade/Clash còn
#      lại dùng lại y nguyên, KHÔNG cần thêm state/logic AI riêng nào trong battle.py.
#      is_afk=True cũng tự động chặn LUÔN các lệnh `/attack`, `/skill`... (đã có sẵn check
#      is_afk ở đầu mỗi lệnh trong cogs/combat.py) -> đúng nghĩa "không tự gõ lệnh được
#      nữa", KHÔNG cần thêm điều kiện chặn nào mới.
# ---------------------------------------------------------------
CONTROL_MODE_ROLEPLAY = "roleplay"
CONTROL_MODE_AI = "ai"
VALID_CONTROL_MODES = (CONTROL_MODE_ROLEPLAY, CONTROL_MODE_AI)

# ---------------------------------------------------------------
# ☣️ WORLD CORROSION BATTLE — KPI lây nhiễm MỖI NGÀY để tự mở khoá lệnh bot 7 ngày.
# CHỈ áp dụng cho Tín Đồ đang Ăn Mòn (is_corrupted=True, role=ROLE_TIN_DO) — Bạch Tư Tế
# Ăn Mòn KHÔNG có KPI nào để tự mở khoá (xem is_locked_by_corrosion() bên dưới), chỉ
# thoát được qua respawn RESPAWN_DAYS_AFTER_CORRUPTED_DEATH (7) ngày sau khi bị hạ trong
# Chế Độ Ăn Mòn, HOẶC qua lượt "thoát ngẫu nhiên" khi cả server đã 100% Ăn Mòn (xem
# check_mass_escape() bên dưới).
#
# "Lây nhiễm" ở đây KHÁC roll_infection()/apply_infection_gain() phía trên (vốn dùng cho
# xác suất lây khi ĐANG đấu, INFECTION_CHANCE 15%/đòn) — KPI tính theo record_infection_kill():
# mỗi khi 1 Tín Đồ Ăn Mòn HẠ GỤC (không chỉ đánh trúng) 1 người CHƯA Ăn Mòn trong World
# Corrosion Battle (xem core/battle.py, world_corrosion_mode=True) thì +1 KPI ngày hôm đó.
# ⚠️ ASSUMPTION: số liệu dưới đây chỉnh trực tiếp khi cần cân bằng lại.
# ---------------------------------------------------------------
DAILY_INFECTION_KPI_MIN = 1     # KPI thấp nhất roll được cho 1 ngày (random mỗi ngày)
DAILY_INFECTION_KPI_MAX = 2     # KPI cao nhất roll được cho 1 ngày
KPI_UNLOCK_DURATION_DAYS = 7    # Đạt đủ KPI hôm đó -> mở khoá lệnh bot đúng 7 ngày

# ---------------------------------------------------------------
# 🎯 MỤC TIÊU CHỈ ĐỊNH SẴN — kết hợp THÊM vào KPI mở ở trên (KHÔNG thay thế): mỗi ngày,
# 1 Tín Đồ Ăn Mòn được roll sẵn 1-2 người CỤ THỂ (chưa Ăn Mòn) làm "mục tiêu ưu tiên"
# hiển thị thẳng tên trong quest — xem ensure_daily_targets()/daily_targets_display()
# bên dưới. Hạ ĐÚNG mục tiêu chỉ định -> tính TARGET_BONUS_KPI (gấp đôi) vào KPI ngày
# thay vì +1 thường. Hạ người KHÁC (không phải mục tiêu, nhưng vẫn chưa Ăn Mòn) VẪN
# tính KPI mở +1 như record_infection_kill() cũ — 2 cơ chế cộng dồn, không loại trừ
# nhau. Danh sách mục tiêu do CHÍNH Cog roll (module này không biết member server nào
# tồn tại) — xem `candidate_ids` ở ensure_daily_targets().
# ---------------------------------------------------------------
DAILY_TARGET_COUNT_MIN = 1
DAILY_TARGET_COUNT_MAX = 2
TARGET_BONUS_KPI = 2            # Hạ ĐÚNG mục tiêu chỉ định -> cộng bằng này vào KPI
                                 # (thay vì +1 của 1 mạng KPI mở thường) — ASSUMPTION.

# ---------------------------------------------------------------
# 🌀 MASS ESCAPE — khi TOÀN BỘ người đang có CorrosionState (Tín Đồ + Bạch Tư Tế) đều
# is_corrupted=True CÙNG LÚC (không còn ai "bình thường" nữa) -> ngẫu nhiên 1-5 người
# trong số đó ĐƯỢC THOÁT Ăn Mòn NGAY (reset corrosion về 0). Cơ chế LẶP LẠI (loop) —
# mỗi lần server lại đầy 100% Ăn Mòn lần nữa (sau khi vài người vừa thoát lại bị lây/
# cầu nguyện đầy lại), lại roll thoát tiếp, không giới hạn số lần diễn ra.
# ---------------------------------------------------------------
MASS_ESCAPE_MIN = 1
MASS_ESCAPE_MAX = 5


class CorrosionState:
    """State Ăn Mòn của 1 người chơi có role Tín Đồ HOẶC Bạch Tư Tế
    (bot.corrosion_states[user_id])."""

    def __init__(self, role: str):
        self.role = role  # ROLE_TIN_DO | ROLE_BACH_TU_TE
        self.corrosion = 0
        self.streak_days = 0
        self.last_prayer_date: str | None = None   # ISO date (YYYY-MM-DD)
        self.is_corrupted = False
        self.respawn_at: str | None = None          # ISO datetime UTC, chỉ có giá trị
                                                      # sau khi bị hạ trong Chế Độ Ăn Mòn

        # 🕊️ Đang được người khác cầu nguyện THANH TẨY cho mình dở dang hay không — ISO
        # datetime UTC = thời điểm sẽ hoàn tất (xem PURIFY_DELAY_SECONDS/complete_purify()).
        # None nghĩa là không có ai đang thanh tẩy cho họ. Bị hạ gục giữa lúc đang chờ sẽ
        # HUỶ field này (xem mark_corrupted_death()) — chết thì thanh tẩy dở dang mất tác dụng.
        self.purify_ready_at: str | None = None

        # ☣️ KPI lây nhiễm MỖI NGÀY (chỉ có ý nghĩa với Tín Đồ đang Ăn Mòn — xem khối
        # hằng số DAILY_INFECTION_KPI_* phía trên) — TỰ roll lại (_ensure_daily_kpi())
        # mỗi khi phát hiện sang ngày mới trong lúc đang Ăn Mòn, KHÔNG cần task riêng.
        self.daily_kpi_date: str | None = None       # ISO date (YYYY-MM-DD) của lần roll gần nhất
        self.daily_kpi_target: int | None = None     # Số mạng cần hạ hôm đó (1-2, random)
        self.daily_kpi_progress: int = 0              # Số mạng ĐÃ hạ được hôm đó
        self.unlocked_until: str | None = None        # ISO datetime UTC — còn hạn thì
                                                        # is_locked_by_corrosion() trả False
                                                        # dù is_corrupted vẫn True.

        # 🎯 Mục tiêu chỉ định sẵn hôm nay (xem khối hằng số DAILY_TARGET_* phía trên) —
        # roll RIÊNG với daily_kpi_target (số LƯỢNG mạng cần hạ), đây là danh sách user_id
        # CỤ THỂ được ưu tiên. daily_targets_date TÁCH RIÊNG khỏi daily_kpi_date dù luôn
        # roll cùng lúc — để tương thích ngược an toàn nếu sau này 2 mốc ngày cần lệch nhau.
        self.daily_target_ids: list[int] = []
        self.daily_targets_date: str | None = None

        # 🎭 Chế độ điều khiển khi Ăn Mòn — xem khối docstring CONTROL_MODE_* phía trên.
        # Mặc định ROLEPLAY (giữ đúng hành vi cũ) — chỉ CHÍNH người chơi (qua
        # `/corrosion_mode`) mới đổi được sang AI, KHÔNG tự động đổi chỉ vì is_corrupted.
        self.control_mode: str = CONTROL_MODE_ROLEPLAY

        # 🕊️ CƠ HỘI THANH TẨY — lần ĐẦU TIÊN 1 Fixer đủ tư cách hạ gục (HP về 0) người
        # này trong lúc ĐANG Ăn Mòn (is_corrupted=True) LUÔN được tha CHẮC CHẮN (KHÔNG
        # roll %) — chưa tính chết thật, chỉ đổi cờ này sang True để đánh dấu đã dùng cơ
        # hội. Lần hạ gục THỨ HAI trở đi (cờ đã True từ trước) — qua BẤT KỲ lệnh nào
        # (attack/focus/skill...), kể cả ở 1 trận World Corrosion Battle KHÁC hẳn, diễn
        # ra SAU đó — mới tính CHẾT THẬT (xem register_fixer_kill()). Tự reset về False
        # mỗi khi thoát Ăn Mòn (respawn/thanh tẩy — xem _reset_corruption()), để lần Ăn
        # Mòn KẾ TIẾP lại có 1 cơ hội thanh tẩy mới, không bị "dùng 1 lần duy nhất mãi
        # mãi" cho cả vòng đời nhân vật.
        self.purify_grace_used: bool = False

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "corrosion": self.corrosion,
            "streak_days": self.streak_days,
            "last_prayer_date": self.last_prayer_date,
            "is_corrupted": self.is_corrupted,
            "respawn_at": self.respawn_at,
            "purify_ready_at": getattr(self, "purify_ready_at", None),
            "daily_kpi_date": self.daily_kpi_date,
            "daily_kpi_target": self.daily_kpi_target,
            "daily_kpi_progress": self.daily_kpi_progress,
            "unlocked_until": self.unlocked_until,
            "control_mode": self.control_mode,
            "daily_target_ids": list(self.daily_target_ids),
            "daily_targets_date": self.daily_targets_date,
            "purify_grace_used": self.purify_grace_used,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "CorrosionState":
        obj = cls(d.get("role", ROLE_TIN_DO))
        obj.corrosion = d.get("corrosion", 0)
        obj.streak_days = d.get("streak_days", 0)
        obj.last_prayer_date = d.get("last_prayer_date")
        obj.is_corrupted = d.get("is_corrupted", False)
        obj.respawn_at = d.get("respawn_at")
        # Field MỚI — save CŨ (trước bản Thanh Tẩy Thật) chưa có key này, .get() để
        # tương thích ngược, mặc định None (không ai đang thanh tẩy dở dang cho họ).
        obj.purify_ready_at = d.get("purify_ready_at")
        obj.daily_kpi_date = d.get("daily_kpi_date")
        obj.daily_kpi_target = d.get("daily_kpi_target")
        obj.daily_kpi_progress = d.get("daily_kpi_progress", 0)
        obj.unlocked_until = d.get("unlocked_until")
        # Field MỚI — save CŨ (trước bản AI/Roleplay) chưa có key này, .get() để tương
        # thích ngược, mặc định ROLEPLAY (giữ đúng hành vi cũ, KHÔNG tự ép sang AI).
        obj.control_mode = d.get("control_mode", CONTROL_MODE_ROLEPLAY)
        # Field MỚI — save CŨ (trước bản Mục Tiêu Chỉ Định) chưa có 2 key này, .get() để
        # tương thích ngược, mặc định rỗng (sẽ tự roll lại ở lần ensure_daily_targets() kế tiếp).
        obj.daily_target_ids = list(d.get("daily_target_ids", []))
        obj.daily_targets_date = d.get("daily_targets_date")
        # Field MỚI — save CŨ (trước bản Cơ Hội Thanh Tẩy) chưa có key này, .get() để
        # tương thích ngược, mặc định False (coi như CHƯA dùng cơ hội thanh tẩy nào).
        obj.purify_grace_used = d.get("purify_grace_used", False)
        return obj


def _max_corrosion(role: str) -> int:
    return BACH_TU_TE_MAX_CORROSION if role == ROLE_BACH_TU_TE else TIN_DO_MAX_CORROSION


def _base_gain(role: str) -> int:
    return BACH_TU_TE_PRAYER_GAIN if role == ROLE_BACH_TU_TE else TIN_DO_PRAYER_GAIN


def _streak_multiplier(state: CorrosionState) -> float:
    """Bạch Tư Tế -> luôn x1.0 (không có kỷ luật hành lễ). Tín Đồ -> giảm dần nếu cầu
    nguyện liên tục mỗi ngày, phạt dần nếu bỏ lỡ ngày nào."""
    if state.role == ROLE_BACH_TU_TE:
        return 1.0
    if state.last_prayer_date is None:
        return 1.0

    today = datetime.date.today()
    last = datetime.date.fromisoformat(state.last_prayer_date)
    gap_days = (today - last).days

    if gap_days <= 1:
        discount = min(STREAK_DISCOUNT_MAX, state.streak_days * STREAK_DISCOUNT_PER_DAY)
        return max(1.0 - discount, 1.0 - STREAK_DISCOUNT_MAX)
    penalty = min(MISSED_DAY_PENALTY_MAX, (gap_days - 1) * MISSED_DAY_PENALTY)
    return 1.0 + penalty


def pray(states: list[CorrosionState], target: CorrosionState | None = None) -> dict:
    """Thực hiện 1 lượt cầu nguyện. `states` = danh sách CorrosionState của người tham
    gia — ĐÚNG 1 Bạch Tư Tế (solo), HOẶC >=3 Tín Đồ (nhóm, cùng role). Raise ValueError
    nếu sai điều kiện số người/role (Cog tự bắt lỗi này để báo người dùng).

    `target` (optional): 1 CorrosionState KHÁC (Tín Đồ hoặc Bạch Tư Tế, KHÔNG cần cùng
    role với nhóm đang cầu nguyện) ĐÃ BỊ FIXER HẠ GỤC trong lúc Ăn Mòn (tức đang chờ
    respawn_at — xem mark_corrupted_death()) — nhóm cầu nguyện chỉ định thanh tẩy RIÊNG
    cho người này, thay cho việc phải chờ đủ RESPAWN_DAYS_AFTER_CORRUPTED_DEATH (7)
    ngày mới tự hồi sinh. Raise ValueError nếu target không hợp lệ (chưa Ăn Mòn, ĐANG
    Ăn Mòn nhưng CHƯA bị Fixer hạ gục lần nào — vẫn còn tự do đi lại/tấn công ngoài kia,
    hoặc đã có người khác đang thanh tẩy dở dang cho họ rồi).

    Trả về dict:
        {"overflowed_priest": bool, "newly_corrupted": list[CorrosionState],
         "world_purify_amount": int, "target_purify_started": bool}
    - `overflowed_priest`=True nghĩa là Cog PHẢI tự gọi
      core.world_event.trigger_corrosion_rain(guild_state) ngay sau đó.
    - `world_purify_amount`: Cog PHẢI tự gọi
      core.world_event.record_quest_kill(guild_state, world_purify_amount) ngay sau đó
      để trừ ngược escaped_count — pray() KHÔNG tự đụng world_event (tránh phụ thuộc vòng).
    - `target_purify_started`=True nghĩa là target sẽ TỰ ĐỘNG thoát Ăn Mòn sau
      PURIFY_DELAY_SECONDS (5 phút) — Cog tự poll qua is_purify_ready()/complete_purify()
      trong cùng task loop đang check is_respawn_ready() (KHÔNG thoát ngay lập tức)."""
    if not states:
        raise ValueError("Cần ít nhất 1 người tham gia cầu nguyện.")

    role = states[0].role
    if any(s.role != role for s in states):
        raise ValueError("Tất cả người tham gia phải CÙNG 1 role (Tín Đồ hoặc Bạch Tư Tế).")
    if role == ROLE_TIN_DO and len(states) < TIN_DO_MIN_PRAYERS:
        raise ValueError(f"Cầu nguyện nhóm Tín Đồ cần tối thiểu {TIN_DO_MIN_PRAYERS} người.")
    if role == ROLE_BACH_TU_TE and len(states) != 1:
        raise ValueError("Bạch Tư Tế cầu nguyện một mình, không ghép nhóm được.")

    if target is not None:
        if target in states:
            raise ValueError("Không thể vừa cầu nguyện vừa tự chọn chính mình làm mục tiêu thanh tẩy.")
        if not target.is_corrupted:
            raise ValueError("Mục tiêu thanh tẩy phải đang ở Chế Độ Ăn Mòn.")
        if target.respawn_at is None:
            raise ValueError(
                "Mục tiêu phải ĐÃ BỊ FIXER HẠ GỤC trong lúc Ăn Mòn (đang chờ hồi sinh) "
                "mới thanh tẩy được — người đang Ăn Mòn nhưng còn tự do đi lại/tấn công "
                "ngoài kia thì chưa thể cứu qua `/pray`."
            )
        if getattr(target, "purify_ready_at", None) is not None:
            raise ValueError("Đã có người khác đang thanh tẩy dở dang cho mục tiêu này rồi — chờ họ hoàn tất trước.")

    today_iso = datetime.date.today().isoformat()
    overflowed_priest = False
    newly_corrupted: list[CorrosionState] = []

    for state in states:
        if state.is_corrupted:
            continue  # đang Ăn Mòn rồi (chờ respawn) -> không cầu nguyện thêm được nữa

        multiplier = _streak_multiplier(state)
        gain = round(_base_gain(state.role) * multiplier)
        cap = _max_corrosion(state.role)
        state.corrosion = min(cap, state.corrosion + gain)

        if state.role == ROLE_TIN_DO:
            if state.last_prayer_date == today_iso:
                pass  # đã cầu nguyện hôm nay rồi -> không cộng thêm streak lần 2 cùng ngày
            elif state.last_prayer_date is not None and (
                datetime.date.today() - datetime.date.fromisoformat(state.last_prayer_date)
            ).days <= 1:
                state.streak_days += 1
            else:
                state.streak_days = 1
        state.last_prayer_date = today_iso

        if state.corrosion >= cap and not state.is_corrupted:
            state.is_corrupted = True
            newly_corrupted.append(state)
            if state.role == ROLE_BACH_TU_TE:
                overflowed_priest = True

    # 🕊️ Thanh tẩy THẬT — trừ ngược escaped_count của world_event, độc lập với việc có
    # target hay không (đây là hiệu ứng "làm sạch không khí" chung của lượt cầu nguyện).
    if role == ROLE_BACH_TU_TE:
        world_purify_amount = BACH_TU_TE_WORLD_PURIFY
    else:
        world_purify_amount = TIN_DO_WORLD_PURIFY * len(states)

    target_purify_started = False
    if target is not None:
        target.purify_ready_at = (
            datetime.datetime.utcnow() + datetime.timedelta(seconds=PURIFY_DELAY_SECONDS)
        ).isoformat()
        target_purify_started = True

    return {
        "overflowed_priest": overflowed_priest,
        "newly_corrupted": newly_corrupted,
        "world_purify_amount": world_purify_amount,
        "target_purify_started": target_purify_started,
    }


def roll_infection(attacker_corrupted: bool) -> bool:
    """Roll 1 đòn tấn công trong Chế Độ Ăn Mòn có LÂY được cho nạn nhân hay không —
    chỉ có ý nghĩa nếu attacker_corrupted=True (đang bị điều khiển Ăn Mòn)."""
    if not attacker_corrupted:
        return False
    import random
    return random.random() < INFECTION_CHANCE


def apply_infection_gain(victim_state: CorrosionState) -> int:
    """Cộng Ăn Mòn cho nạn nhân BỊ LÂY (roll_infection() đã True) — nạn nhân KHÔNG cần
    có role Tín Đồ/Bạch Tư Tế từ trước, Cog tự tạo CorrosionState mới (role tạm coi là
    "tin_do", vì đây là lây nhiễm ngoài ý muốn chứ không phải tự nguyện tu hành) nếu họ
    chưa từng có state. Trả về corrosion HIỆN TẠI sau khi cộng."""
    cap = _max_corrosion(victim_state.role)
    victim_state.corrosion = min(cap, victim_state.corrosion + INFECTION_GAIN)
    if victim_state.corrosion >= cap:
        victim_state.is_corrupted = True
    return victim_state.corrosion


def hair_color_stage(state: CorrosionState) -> str:
    """Flavor text RIÊNG cho Bạch Tư Tế — tóc ngả đen dần theo % Ăn Mòn tích luỹ (tham
    chiếu Fretia khi Ăn Mòn hoàn toàn). Trả về chuỗi rỗng nếu không phải Bạch Tư Tế."""
    if state.role != ROLE_BACH_TU_TE:
        return ""
    cap = _max_corrosion(state.role)
    ratio = state.corrosion / cap if cap else 0
    if ratio >= 1.0:
        return "⬛ Tóc đã chuyển đen tuyền hoàn toàn — Ăn Mòn đã nuốt chửng, giống Fretia."
    if ratio >= 0.75:
        return "🖤 Từng mảng tóc bạc đã chuyển đen loang lổ."
    if ratio >= 0.5:
        return "🩶 Vài lọn tóc bắt đầu sẫm màu bất thường."
    if ratio >= 0.25:
        return "🤍 Vẫn còn trắng, nhưng có cảm giác nặng nề khó tả."
    return "🤍 Vẫn hoàn toàn trắng tinh khiết."


def mark_corrupted_death(state: CorrosionState) -> None:
    """Người ĐANG Ăn Mòn (is_corrupted=True) bị hạ gục -> cần đúng
    RESPAWN_DAYS_AFTER_CORRUPTED_DEATH (7) ngày mới "hồi sinh" trở lại. Cog tự kiểm tra
    is_respawn_ready() định kỳ (VD trong cùng task loop với world_event.is_spawn_due())
    rồi gọi complete_respawn() để chốt.

    🕊️ Nếu đang có người khác cầu nguyện thanh tẩy dở dang cho họ (purify_ready_at đã
    set qua pray(target=...)) -> HUỶ LUÔN quá trình đó (chết thì thanh tẩy dở dang mất
    tác dụng, phải bắt đầu lại từ đầu sau khi respawn nếu vẫn muốn cứu)."""
    state.respawn_at = (
        datetime.datetime.utcnow() + datetime.timedelta(days=RESPAWN_DAYS_AFTER_CORRUPTED_DEATH)
    ).isoformat()
    state.purify_ready_at = None


def register_fixer_kill(state: CorrosionState) -> bool:
    """Cog gọi hàm này khi 1 Fixer ĐỦ TƯ CÁCH (_is_fixer_qualified()) vừa hạ gục (HP về
    0) người này trong lúc ĐANG Ăn Mòn (is_corrupted=True), qua BẤT KỲ lệnh nào
    (attack/focus/skill...) — dù kết quả được chốt lúc `/result` (trận đã "kết thúc")
    hay ngay giữa trận, không quan trọng: điều kiện DUY NHẤT là HP đã về 0.

    🕊️ Lần hạ gục ĐẦU TIÊN trong đợt Ăn Mòn hiện tại (purify_grace_used=False) LUÔN
    được THA CHẮC CHẮN — KHÔNG roll %, KHÔNG tính chết thật: KHÔNG gọi
    mark_corrupted_death(), KHÔNG bắt đầu đếm 7 ngày, KHÔNG trừ Sinh Mệnh Tuần. Hàm chỉ
    bật cờ purify_grace_used=True để đánh dấu "đã dùng cơ hội", rồi trả về False (báo
    Cog đây CHƯA phải chết thật).

    ☠️ Lần hạ gục THỨ HAI trở đi (purify_grace_used đã True từ trước) — CÓ THỂ ở một
    trận World Corrosion Battle HOÀN TOÀN KHÁC, diễn ra sau đó bao lâu cũng được, vì cờ
    này sống trên CorrosionState chứ không phải trên 1 trận cụ thể — mới tính CHẾT
    THẬT: gọi mark_corrupted_death() (bắt đầu đếm 7 ngày / mở khoá `/pray target:`),
    trả về True để Cog tự trừ Sinh Mệnh Tuần (core/economy.py::apply_hardcore_death_penalty(),
    giống hệt tử trận trong Dungeon).

    Trả về: True nếu đây là CHẾT THẬT (Cog cần trừ Sinh Mệnh Tuần), False nếu chỉ là
    lần tha đầu (Cog báo "còn 1 cơ hội thanh tẩy")."""
    if not state.purify_grace_used:
        state.purify_grace_used = True
        return False
    mark_corrupted_death(state)
    return True


def is_respawn_ready(state: CorrosionState) -> bool:
    if not state.is_corrupted or state.respawn_at is None:
        return False
    return datetime.datetime.utcnow() >= datetime.datetime.fromisoformat(state.respawn_at)


def _reset_corruption(state: CorrosionState) -> None:
    """Logic reset DÙNG CHUNG cho cả 2 con đường thoát Ăn Mòn (respawn 7 ngày sau khi
    chết, HOẶC được thanh tẩy qua pray(target=...)) — is_corrupted về False, corrosion
    về 0 (streak Tín Đồ GIỮ NGUYÊN, không bị xoá vì đây không phải hình phạt kỷ luật
    hành lễ). KPI ngày/unlocked_until/respawn_at/purify_ready_at đều dọn sạch — hết Ăn
    Mòn thì các field đó không còn ý nghĩa gì, tránh tồn đọng dữ liệu cũ gây hiểu lầm
    nếu người này Ăn Mòn trở lại sau này."""
    state.is_corrupted = False
    state.corrosion = 0
    state.respawn_at = None
    state.purify_ready_at = None
    state.daily_kpi_date = None
    state.daily_kpi_target = None
    state.daily_kpi_progress = 0
    state.unlocked_until = None
    state.daily_target_ids = []
    state.daily_targets_date = None
    # Thoát Ăn Mòn (dù qua respawn hay thanh tẩy) -> trả lại 1 cơ hội thanh tẩy MỚI cho
    # lần Ăn Mòn kế tiếp (nếu có) — xem docstring purify_grace_used ở CorrosionState.
    state.purify_grace_used = False


def complete_respawn(state: CorrosionState) -> None:
    """Hồi sinh tự nhiên sau RESPAWN_DAYS_AFTER_CORRUPTED_DEATH (7) ngày kể từ lúc bị
    hạ gục trong Chế Độ Ăn Mòn (xem mark_corrupted_death())."""
    _reset_corruption(state)


def is_purify_ready(state: CorrosionState) -> bool:
    """True nếu 1 người ĐANG được thanh tẩy (purify_ready_at đã set qua
    pray(target=state)) đã tới thời điểm hoàn tất (PURIFY_DELAY_SECONDS đã trôi qua).
    Cog nên gọi hàm này trong CÙNG task loop đang check is_respawn_ready() (VD
    spawn_watch_loop ở cogs/apocalypse.py) rồi gọi complete_purify() để chốt.

    Dùng getattr(..., None) thay vì state.purify_ready_at trực tiếp — object
    CorrosionState nào đang SỐNG trong bộ nhớ TỪ TRƯỚC lúc field này được thêm vào
    __init__ (VD bot chỉ mới `!reloadcore`/`!reload` thay vì restart hẳn) sẽ KHÔNG tự
    có attribute này, gây AttributeError nếu truy cập thẳng."""
    purify_ready_at = getattr(state, "purify_ready_at", None)
    if not state.is_corrupted or purify_ready_at is None:
        return False
    return datetime.datetime.utcnow() >= datetime.datetime.fromisoformat(purify_ready_at)


def complete_purify(state: CorrosionState) -> None:
    """Hoàn tất thanh tẩy — người này ĐƯỢC người khác cầu nguyện cứu, thoát Ăn Mòn sớm
    hơn hẳn 7 ngày respawn tự nhiên (xem PURIFY_DELAY_SECONDS ở pray()). Cùng hiệu ứng
    reset như complete_respawn(), tách hàm riêng để Cog phân biệt được RÕ trong log/
    thông báo (VD 'được thanh tẩy' khác 'tự hồi sinh sau 7 ngày')."""
    _reset_corruption(state)


def purify_seconds_remaining(state: CorrosionState) -> int | None:
    """Số giây còn lại tới khi thanh tẩy hoàn tất — dùng cho hiển thị (VD
    `/corrosion_status`). Trả None nếu không có ai đang thanh tẩy dở dang cho họ (kể cả
    trường hợp object cũ chưa có attribute này — xem ghi chú getattr() ở is_purify_ready())."""
    purify_ready_at = getattr(state, "purify_ready_at", None)
    if purify_ready_at is None:
        return None
    remaining = (
        datetime.datetime.fromisoformat(purify_ready_at) - datetime.datetime.utcnow()
    ).total_seconds()
    return max(0, round(remaining))


# ---------------------------------------------------------------
# ☣️ WORLD CORROSION BATTLE — KPI lây nhiễm mỗi ngày (mở khoá lệnh bot 7 ngày), chọn
# mục tiêu ngẫu nhiên cho AI/roleplay, và cơ chế "Thoát Ăn Mòn Hàng Loạt" khi cả server
# đã 100% Ăn Mòn. Dùng cùng core/battle.py::Battle(world_corrosion_mode=True) — xem
# docstring ở đó để biết phần combat thật (bỏ tốc độ, Block cố định 15 dice).
# ---------------------------------------------------------------
def _ensure_daily_kpi(state: CorrosionState) -> None:
    """TỰ roll lại KPI lây nhiễm (1-2, ngẫu nhiên) mỗi khi phát hiện sang NGÀY MỚI —
    gọi ở ĐẦU mọi hàm đọc/ghi KPI bên dưới, không cần task định kỳ riêng (giống cách
    _get_weekly_dungeon_state() tự phát hiện sang tuần mới ở core/economy.py). CHỈ có
    ý nghĩa với Tín Đồ đang Ăn Mòn — gọi cho Bạch Tư Tế/người chưa Ăn Mòn vẫn chạy được
    (không lỗi) nhưng dữ liệu roll ra không được dùng ở đâu cả."""
    today = datetime.date.today().isoformat()
    if state.daily_kpi_date != today:
        state.daily_kpi_date = today
        state.daily_kpi_target = random.randint(DAILY_INFECTION_KPI_MIN, DAILY_INFECTION_KPI_MAX)
        state.daily_kpi_progress = 0


def daily_kpi_progress(state: CorrosionState) -> tuple[int, int]:
    """Trả về (số mạng đã hạ, KPI cần đạt) của HÔM NAY — dùng cho `/corrosion_status`.
    Luôn tự roll KPI mới nếu chưa có cho hôm nay (xem _ensure_daily_kpi())."""
    _ensure_daily_kpi(state)
    return state.daily_kpi_progress, state.daily_kpi_target


def is_unlocked_by_kpi(state: CorrosionState) -> bool:
    """True nếu đang trong giai đoạn unlock 7 ngày (đã đạt đủ KPI 1 ngày nào đó gần
    đây) — CÒN HIỆU LỰC dù is_corrupted vẫn True suốt thời gian đó (đạt KPI KHÔNG làm
    hết Ăn Mòn, chỉ tạm mở khoá lệnh bot — người này vẫn là 1 thực thể Ăn Mòn trong
    World Corrosion Battle bình thường)."""
    if state.unlocked_until is None:
        return False
    return datetime.datetime.utcnow() < datetime.datetime.fromisoformat(state.unlocked_until)


def is_locked_by_corrosion(state: CorrosionState) -> bool:
    """Gọi từ core/economy.py::is_corrosion_locked(). Không Ăn Mòn -> luôn False.
    Bạch Tư Tế Ăn Mòn -> LUÔN khoá (True) — KHÔNG có KPI nào để tự mở khoá, chỉ thoát
    được qua respawn 7 ngày (mark_corrupted_death/complete_respawn) hoặc trúng lượt
    Thoát Ăn Mòn Hàng Loạt (check_mass_escape()). Tín Đồ Ăn Mòn -> khoá TRỪ KHI đang
    trong giai đoạn unlock 7 ngày do đạt đủ KPI (is_unlocked_by_kpi())."""
    if not state.is_corrupted:
        return False
    if state.role == ROLE_BACH_TU_TE:
        return True
    return not is_unlocked_by_kpi(state)


def record_infection_kill(state: CorrosionState, victim_id: int | None = None) -> dict:
    """Cog gọi hàm này mỗi khi 1 Tín Đồ ĐANG Ăn Mòn HẠ GỤC (HP về 0, KHÔNG chỉ đánh
    trúng) 1 người CHƯA Ăn Mòn trong World Corrosion Battle — mỗi lần hạ gục như vậy
    +1 vào KPI ngày hôm đó (khớp yêu cầu "lây nhiễm tính theo việc tiêu diệt người
    chưa ăn mòn"). Bạch Tư Tế Ăn Mòn hoặc người CHƯA Ăn Mòn gọi hàm này -> không có
    tác dụng gì (trả progress/target = 0), vì họ không có KPI để tích.

    🎯 `victim_id` (optional, giữ tương thích ngược — gọi KHÔNG kèm victim_id vẫn chạy
    như bản cũ, luôn tính +1 "KPI mở"): nếu victim_id CÓ mặt trong
    state.daily_target_ids (mục tiêu chỉ định sẵn hôm nay — xem ensure_daily_targets()),
    lần hạ gục này tính TARGET_BONUS_KPI (gấp đôi) thay vì +1, VÀ tự gỡ victim_id khỏi
    danh sách mục tiêu (đã hoàn thành, không cần hạ lại). Hạ người KHÁC (không phải mục
    tiêu) vẫn tính +1 như cũ — 2 cơ chế cộng dồn, không loại trừ nhau.

    Đạt đủ target ngay tại lần hạ gục này -> TỰ ĐỘNG mở khoá 7 ngày ngay lập tức,
    KHÔNG cần lệnh riêng để "claim" — Cog chỉ cần đọc `newly_unlocked` để báo tin
    mừng cho người chơi trong embed kết quả trận.

    Trả về {"progress": int, "target": int, "newly_unlocked": bool, "was_assigned_target": bool}."""
    if state.role != ROLE_TIN_DO or not state.is_corrupted:
        return {"progress": 0, "target": 0, "newly_unlocked": False, "was_assigned_target": False}

    _ensure_daily_kpi(state)
    was_assigned_target = victim_id is not None and victim_id in state.daily_target_ids
    gain = TARGET_BONUS_KPI if was_assigned_target else 1

    newly_unlocked = False
    if state.daily_kpi_progress < state.daily_kpi_target:
        state.daily_kpi_progress = min(state.daily_kpi_target, state.daily_kpi_progress + gain)
        if state.daily_kpi_progress >= state.daily_kpi_target and not is_unlocked_by_kpi(state):
            state.unlocked_until = (
                datetime.datetime.utcnow() + datetime.timedelta(days=KPI_UNLOCK_DURATION_DAYS)
            ).isoformat()
            newly_unlocked = True

    if was_assigned_target:
        state.daily_target_ids.remove(victim_id)

    return {
        "progress": state.daily_kpi_progress,
        "target": state.daily_kpi_target,
        "newly_unlocked": newly_unlocked,
        "was_assigned_target": was_assigned_target,
    }


def daily_kpi_display(state: CorrosionState) -> str:
    """Chuỗi hiển thị KPI ngày, VD '1/2 mạng hôm nay' + trạng thái unlock — dùng cho
    `/corrosion_status` (đã nằm trong HARDCORE_EXEMPT_COMMANDS ở main.py)."""
    if state.role == ROLE_BACH_TU_TE:
        return "⛪ Bạch Tư Tế không có KPI lây nhiễm — chỉ thoát được qua respawn 7 ngày."
    progress, target = daily_kpi_progress(state)
    if is_unlocked_by_kpi(state):
        until = datetime.datetime.fromisoformat(state.unlocked_until)
        return (
            f"🔓 Đang MỞ KHOÁ lệnh bot tới **{until.strftime('%d/%m/%Y %H:%M UTC')}**.\n"
            f"KPI hôm nay: **{progress}/{target}** mạng."
        )
    return f"🔒 Cần hạ **{progress}/{target}** mạng người CHƯA Ăn Mòn hôm nay để mở khoá 7 ngày."


def ensure_daily_targets(state: CorrosionState, candidate_ids: list[int]) -> None:
    """Roll 1-2 'mục tiêu chỉ định sẵn' MỚI cho hôm nay nếu CHƯA roll — dùng chung mốc
    ngày với daily_kpi_target (gọi _ensure_daily_kpi() trước để đảm bảo daily_kpi_date
    đã là hôm nay, rồi so sánh daily_targets_date với đúng mốc đó). CHỈ áp dụng Tín Đồ
    đang Ăn Mòn — gọi cho Bạch Tư Tế/người chưa Ăn Mòn không có tác dụng gì (không lỗi).

    `candidate_ids` do Cog tự truyền vào (thường là toàn bộ member CHƯA Ăn Mòn của
    server, KHÔNG gồm chính người này — xem cogs/apocalypse.py::corrosion_status và
    cogs/combat.py::_resolve_world_corrosion_battle). Nếu server không đủ ứng viên,
    roll ít hơn DAILY_TARGET_COUNT_MAX (tối thiểu 0, KHÔNG lỗi) — quest lúc đó chỉ còn
    tính KPI mở như record_infection_kill() cũ."""
    if state.role != ROLE_TIN_DO or not state.is_corrupted:
        return
    _ensure_daily_kpi(state)
    if state.daily_targets_date == state.daily_kpi_date:
        return  # đã roll mục tiêu cho hôm nay rồi
    count = min(len(candidate_ids), random.randint(DAILY_TARGET_COUNT_MIN, DAILY_TARGET_COUNT_MAX))
    state.daily_target_ids = random.sample(candidate_ids, count) if count > 0 else []
    state.daily_targets_date = state.daily_kpi_date


def daily_targets_display(state: CorrosionState) -> str:
    """Chuỗi hiển thị mục tiêu chỉ định sẵn hôm nay — mention trực tiếp qua ID
    (f"<@{uid}>", KHÔNG cần fetch Member object) nên dùng an toàn dù người đó offline.
    Cog PHẢI gọi ensure_daily_targets() TRƯỚC hàm này trong cùng lượt, nếu không danh
    sách có thể vẫn trống dù đáng lẽ đã tới lượt roll mới."""
    if state.role != ROLE_TIN_DO or not state.is_corrupted:
        return ""
    if not state.daily_target_ids:
        return "🎯 Không còn mục tiêu chỉ định nào hôm nay (đã hạ hết, hoặc server chưa đủ ứng viên)."
    mentions = ", ".join(f"<@{uid}>" for uid in state.daily_target_ids)
    return f"🎯 Mục tiêu chỉ định hôm nay (hạ đúng người này +{TARGET_BONUS_KPI} KPI thay vì +1): {mentions}"


def set_control_mode(state: CorrosionState, mode: str) -> bool:
    """Người chơi (qua `/corrosion_mode`) tự đổi Chế Độ Điều Khiển (xem CONTROL_MODE_*
    ở đầu file) — đổi được BẤT CỨ LÚC NÀO, kể cả đang giữa 1 World Corrosion Battle dở
    dang (trận ĐANG DIỄN RA vẫn dùng đúng is_afk đã set lúc battle bắt đầu — xem ghi chú
    ở cogs/combat.py::_try_start_world_pvp() — đổi mode ở đây CHỈ ảnh hưởng trận MỚI bắt
    đầu SAU đó, giống hệt tinh thần `!reloadcore` không vá được trận đang dở của
    main.py). Trả về False nếu `mode` không hợp lệ (không nằm trong VALID_CONTROL_MODES)
    — Cog tự báo lỗi, KHÔNG đổi gì cả."""
    if mode not in VALID_CONTROL_MODES:
        return False
    state.control_mode = mode
    return True


def is_ai_mode(state: CorrosionState) -> bool:
    """True nếu người này ĐANG Ăn Mòn VÀ đang chọn Chế Độ AI (mất kiểm soát hoàn toàn).
    False cho cả 2 trường hợp: chưa/không còn Ăn Mòn (control_mode lúc đó vô nghĩa), HOẶC
    đang Ăn Mòn nhưng chọn Roleplay — Cog (cogs/combat.py) dùng hàm này để quyết định có
    ép player["is_afk"]=True lúc khởi tạo World Corrosion Battle hay không."""
    return state.is_corrupted and state.control_mode == CONTROL_MODE_AI


def control_mode_display(state: CorrosionState) -> str:
    """Chuỗi hiển thị Chế Độ Điều Khiển hiện tại — CHỈ có ý nghĩa khi đang Ăn Mòn, dùng
    cho `/corrosion_status`/`/corrosion_mode` (Cog tự quyết định có hiện dòng này hay
    không dựa vào state.is_corrupted, hàm này không tự kiểm tra lại)."""
    if state.control_mode == CONTROL_MODE_AI:
        return "🤖 **AI** — mất kiểm soát hoàn toàn, bot tự hành động thay (không tự gõ lệnh được nữa)."
    return "🎭 **Roleplay** — vẫn tự gõ lệnh (`/attack`, `/skill`...) điều khiển cơ thể Ăn Mòn của mình."


def pick_random_target(attacker_id: int, candidate_ids: list[int]) -> int | None:
    """Chọn ngẫu nhiên 1 mục tiêu cho 1 thực thể Ăn Mòn (dùng khi chọn chế độ AI tự
    hành động, HOẶC gợi ý mục tiêu mặc định cho người chơi roleplay không tự @mention).
    `candidate_ids` do Cog tự truyền vào — thường là toàn bộ member đang online/có
    equip trong kênh Đợt Tràn (xem cogs/apocalypse.py), CÓ THỂ gồm cả người BÌNH
    THƯỜNG lẫn người ĐANG Ăn Mòn khác (người bình thường vẫn bị tấn công bình thường).
    Tự loại chính attacker khỏi pool. Trả về None nếu không còn ai để chọn."""
    pool = [uid for uid in candidate_ids if uid != attacker_id]
    return random.choice(pool) if pool else None


def check_mass_escape(states: dict[int, CorrosionState]) -> list[int]:
    """Kiểm tra: nếu TOÀN BỘ người đang có CorrosionState (Tín Đồ + Bạch Tư Tế gộp
    chung, `states` = bot.corrosion_states nguyên vẹn) đều is_corrupted=True CÙNG LÚC
    (không còn ai "bình thường" nữa) -> ngẫu nhiên chọn 1-5 người trong số đó THOÁT
    Ăn Mòn NGAY (corrosion reset về 0, is_corrupted=False, dọn sạch KPI/unlock —
    giống hệt complete_respawn()). Cơ chế LẶP LẠI (loop) — mỗi lần server lại đầy
    100% Ăn Mòn lần nữa (do vài người vừa thoát lại bị lây/cầu nguyện đầy lại), lại
    roll thoát tiếp, KHÔNG giới hạn số lần diễn ra.

    Cog nên gọi hàm này NGAY SAU mỗi lần 1 người vừa chuyển is_corrupted=True (trong
    pray(), apply_infection_gain(), hoặc sau mỗi lượt World Corrosion Battle) để bắt
    đúng thời điểm "vừa đầy hết" thay vì chờ tick định kỳ.

    Trả về list user_id VỪA được thoát (rỗng nếu chưa đủ điều kiện, hoặc `states`
    rỗng/chưa ai có CorrosionState)."""
    if not states or not all(s.is_corrupted for s in states.values()):
        return []

    all_ids = list(states.keys())
    escape_count = min(len(all_ids), random.randint(MASS_ESCAPE_MIN, MASS_ESCAPE_MAX))
    escaped_ids = random.sample(all_ids, escape_count)
    for uid in escaped_ids:
        complete_respawn(states[uid])
    return escaped_ids


# ---------------------------------------------------------------
# 🧪 ADMIN / TEST — ép thanh Ăn Mòn của 1 người để xem cơ chế "Đầy thanh -> Chế Độ Ăn
# Mòn" hoạt động ra sao, rồi khôi phục CHÍNH XÁC trạng thái gốc sau khi test xong. CHỦ
# Ý tách hẳn khỏi pray() — các hàm dưới đây KHÔNG BAO GIỜ trả về overflowed_priest hay
# gọi bất kỳ thứ gì liên quan world_event, nên ép đầy 1 Bạch Tư Tế để test KHÔNG kích
# hoạt Cơn Mưa Ăn Mòn toàn server (xem cogs/apocalypse.py::corrosion_admin_test/_restore
# để biết luồng đầy đủ, kèm gán/gỡ role và lưu/nạp backup qua core/storage.py).
# ---------------------------------------------------------------
def max_corrosion(role: str) -> int:
    """Public wrapper của _max_corrosion() — Cog dùng để hiển thị/tính cap mà không
    phải đụng vào hàm private của module này."""
    return _max_corrosion(role)


def admin_set_corrosion(state: CorrosionState, amount: int) -> int:
    """[ADMIN/TEST] Set THẲNG lượng Ăn Mòn hiện tại (tự kẹp 0..cap theo đúng role của
    state) — để Admin test nhanh ngưỡng tràn/Chế Độ Ăn Mòn mà KHÔNG cần ép cả nhóm >=3
    Tín Đồ cầu nguyện nhiều lượt thật, và KHÔNG đụng gì tới world_event (server). Tự
    đồng bộ is_corrupted nếu set chạm cap. Trả về corrosion sau khi set."""
    cap = _max_corrosion(state.role)
    state.corrosion = max(0, min(cap, amount))
    state.is_corrupted = state.corrosion >= cap
    return state.corrosion


def snapshot_state(state: CorrosionState) -> dict:
    """[ADMIN/TEST] Chụp lại NGUYÊN VẸN trạng thái hiện tại TRƯỚC khi Admin ép đầy thanh
    để test — Cog lưu dict này lại (bot.corrosion_test_backups, có persist qua
    core/storage.py để sống sót qua restart bot), dùng cho restore_state() ngay sau khi
    test xong. Chủ ý KHÔNG chỉ reset về 0, vì người được chọn để test có thể đã có
    corrosion/streak THẬT từ trước — reset cứng sẽ xoá oan tiến độ hành lễ thật của họ."""
    return state.to_dict()


def restore_state(state: CorrosionState, snapshot: dict) -> None:
    """[ADMIN/TEST] Khôi phục state về ĐÚNG như snapshot_state() đã lưu trước đó."""
    state.role = snapshot["role"]
    state.corrosion = snapshot["corrosion"]
    state.streak_days = snapshot["streak_days"]
    state.last_prayer_date = snapshot["last_prayer_date"]
    state.is_corrupted = snapshot["is_corrupted"]
    state.respawn_at = snapshot["respawn_at"]
    # purify_ready_at — field MỚI (bản Thanh Tẩy Thật), .get() để tương thích ngược với
    # snapshot CŨ chưa có key này.
    state.purify_ready_at = snapshot.get("purify_ready_at")
    # KPI ngày/unlock 7 ngày — field MỚI, dùng .get() để tương thích ngược với snapshot
    # CŨ được lưu TRƯỚC khi có hệ KPI này (chưa có 4 key này trong dict).
    state.daily_kpi_date = snapshot.get("daily_kpi_date")
    state.daily_kpi_target = snapshot.get("daily_kpi_target")
    state.daily_kpi_progress = snapshot.get("daily_kpi_progress", 0)
    state.unlocked_until = snapshot.get("unlocked_until")
    # control_mode — field MỚI, dùng .get() để tương thích ngược với snapshot CŨ được
    # lưu TRƯỚC khi có hệ AI/Roleplay này (chưa có key này trong dict).
    state.control_mode = snapshot.get("control_mode", CONTROL_MODE_ROLEPLAY)
    # daily_target_ids/daily_targets_date — field MỚI, dùng .get() để tương thích ngược
    # với snapshot CŨ được lưu TRƯỚC khi có hệ Mục Tiêu Chỉ Định này.
    state.daily_target_ids = list(snapshot.get("daily_target_ids", []))
    state.daily_targets_date = snapshot.get("daily_targets_date")


def corrosion_display(state: CorrosionState) -> str:
    cap = _max_corrosion(state.role)
    role_name = "Bạch Tư Tế" if state.role == ROLE_BACH_TU_TE else "Tín Đồ"
    status = "☣️ ĐANG ĂN MÒN" if state.is_corrupted else "✅ Bình thường"
    text = f"**{role_name}** — {state.corrosion}/{cap} Ăn Mòn — {status}"
    if state.is_corrupted:
        text += f"\n{control_mode_display(state)}"
    flavor = hair_color_stage(state)
    if flavor:
        text += f"\n{flavor}"
    remaining = purify_seconds_remaining(state)
    if remaining is not None:
        minutes, seconds = divmod(remaining, 60)
        text += f"\n🕊️ Đang được thanh tẩy — hoàn tất sau **{minutes}:{seconds:02d}**."
    return text