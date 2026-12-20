"""core/lcorp.py

Hệ "L Corp" — Bắt Giữ & Quản Thúc Dị Thường (Abnormality Containment), lấy cảm hứng
Lobotomy Corporation. Đây là BƯỚC 1 theo đúng yêu cầu ("đưa vào L Corp đầu tiên cái
đã"):

    1. BẮT GIỮ 1 dị thường: khi 1 Fixer đủ tư cách hạ gục THẬT (register_fixer_kill()
       trả True — xem core/corrosion_cult.py) một người ĐANG Ăn Mòn ("id tràn"), gọi
       capture_abnormality() ngay tại đó (xem cogs/combat.py::
       _resolve_world_corrosion_battle()) để tạo 1 Abnormality mới, SONG SONG với
       mark_corrupted_death()/đếm 7 ngày hồi sinh đã có sẵn — 2 cơ chế KHÔNG loại trừ
       nhau: người chơi vẫn đang chờ hồi sinh bình thường, còn "bản sao dị thường" của
       Id họ lúc sa ngã thì bị L Corp giữ lại làm tài sản quản thúc.
    2. ĐÁNH GIÁ CẤP: dùng LẠI đúng thang Cấp/Nhãn Quản Thúc đã có sẵn ở
       core/corrosion_tiers.py (Zayin..Aleph / Safe..Apollyon), suy theo Grade Fixer
       TỐT NHẤT nạn nhân từng đạt TRƯỚC khi sa ngã (entity_tier()) — KHÔNG tạo thang
       xếp hạng mới, dùng chung 1 nguồn duy nhất với World Corrosion Battle (Dice Block
       cap / HP multiplier). Cấp được "đóng dấu" NGAY LÚC BẮT, giữ nguyên suốt vòng đời
       Abnormality dù sau đó nạn nhân có tự nâng Grade tiếp (không hồi tố).
    3. ĐƯA VÀO L CORP: đăng ký vào sổ quản thúc (bot.lcorp_abnormalities), sẵn sàng để
       gán "nhân viên" (bất kỳ ai, không bắt buộc là Fixer) vào 1 trong 4 nhóm Công
       Việc — Instinct / Insight / Attachment / Repression (đúng 4 nhóm theo bảng thiết
       kế gốc) — tự động sinh Enkephalin (⚗️ EnkE) theo thời gian trong lúc đang được
       quản thúc, và tích luỹ PE-Box để "đúc" phần thưởng khi đủ ngưỡng.

    4. QUẢN THÚC KÉM -> VƯỢT NGỤC (Breach): mỗi Dị Thường có 1 thanh `stability` (0-100,
       bắt đầu đầy). Không đủ nhân viên quản thúc theo Cấp (xem MIN_WORKERS_STABLE_BY_TIER)
       sẽ tự HAO dần theo thời gian thật (tính lazy trong _tick(), giống hệt cơ chế sinh
       Enke — KHÔNG cần task loop nền riêng). Cấp CÀNG CAO càng hao NHANH hơn khi thiếu
       người VÀ hồi CHẬM hơn khi đủ người (STABILITY_DECAY_TIER_MULTIPLIER/
       STABILITY_RECOVER_TIER_MULTIPLIER) — dị thường nguy hiểm hơn thật sự dễ mất kiểm
       soát hơn, không chỉ đơn thuần cần nhiều người hơn để đứng yên. Cạn về 0 -> Breach: Dị Thường thoát khỏi
       quản thúc, KHOÁ hẳn assign/collect cho tới khi được /lcorp_recapture (chỉ Fixer
       hoặc nhân viên đủ Cấp mới làm được, xem cogs/lcorp.py). Nhân viên ĐANG được gán
       có thể chủ động /lcorp_suppress để roll đàn áp, hồi lại stability sớm thay vì
       ngồi chờ tuyển thêm người.
    5. CẤP BẬC NHÂN VIÊN (Employee Clearance, xem core/lcorp_ranks.py): mọi thao tác
       (xem chi tiết, assign, collect, suppress, recapture) đều yêu cầu người gọi lệnh
       đủ Cấp tương ứng Nhãn Quản Thúc của Dị Thường đó — Trainee chỉ đụng được Safe,
       Director mới đụng được Apollyon. Việc GATE theo Cấp nằm ở tầng Cog
       (cogs/lcorp.py), module này chỉ cung cấp field `containment` sẵn có để Cog tự
       tra qua core/lcorp_ranks.py::has_clearance().

⚠️ CHỦ Ý CHƯA LÀM (để bản sau, đúng tinh thần "L Corp đầu tiên cái đã"):
    - Bán Enke ra thị trường cho H Corp / quy đổi theo giá do Admin ấn định — hiện Enke
      chỉ nằm trong ví riêng "enkephalin" của người chơi (core/economy.py), Admin tự
      quy đổi tay giống ₡ <-> Lunacy hiện có (xem config.py::COST_PER_LUNACY).
    - Sổ nhân sự "chỉ số nhân viên" (Instinct/Insight/Attachment/Repression riêng từng
      người, như game gốc) — hiện tại 1 người CHỈ cần được GÁN vào đúng nhóm là tính
      sản lượng, không có chỉ số phụ nào khác.
    - "Đúc EGO" hiện quy đổi THẲNG ra Lunacy (placeholder) thay vì trao 1 E.G.O Gift
      thật — bot chưa có kho đồ cá nhân cho Gift (data/dungeon_gifts_db.py hiện chỉ
      dùng cho gift NGẪU NHIÊN trong 1 lượt Dungeon, không phải vật phẩm sở hữu vĩnh
      viễn) — nối vào PE_BOX_THRESHOLD_BY_TIER/FORGE_LUNACY_REWARD_BY_TIER bên dưới khi
      có hệ kho đồ thật. ĐÃ THÊM: yêu cầu chỉ số nhân viên khi đúc (mirror Agent Level
      thật quyết định đủ tư cách làm Abnormality Cấp nào) — xem khối "YÊU CẦU CHỈ SỐ
      ĐỂ ĐÚC EGO" + _forge_reward_multiplier() bên dưới.
    - Dị Thường Breach hiện KHÔNG tự lan hiệu ứng ra Dungeon/PvP (VD tự thêm quái vào
      hầm ngục như core/world_event.py) — chỉ lan ra KÊNH THẬT theo 3 Tầng (xem khối
      "LAN BREACH RA KÊNH THẬT" bên dưới), chưa nối vào engine chiến đấu thật của
      Dungeon/Apocalypse. `/lcorp_engage` hiện là 1 roll đơn giản riêng của L Corp,
      KHÔNG dùng chung engine PvE với core/apoc_mobs.py.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/gacha.py,
core/corrosion_tiers.py — dùng lại được ở cả Cog lẫn (sau này) task loop nền, không
gây import vòng.
"""
import datetime
import random

from core.corrosion_tiers import (
    entity_tier,
    containment_class_for_tier,
    tier_display,
    containment_display,
)
from data.identity_tiers import get_identity_tier
from core import lcorp_employees

# ---------------------------------------------------------------
# 4 Nhóm Công Việc quản thúc — đúng 4 nhóm từ bảng thiết kế gốc (Lobotomy Corp):
#   Instinct    — đáp ứng nhu cầu sinh học cơ bản của dị thể.
#   Insight     — cải thiện môi trường sống / buồng quản thúc.
#   Attachment  — giao tiếp với dị thể.
#   Repression  — đàn áp, kiềm chế dị thể bất thường.
# 1 dị thường có thể được nhiều nhân viên cùng làm CHUNG 1 nhóm, hoặc rải ra nhiều
# nhóm khác nhau. ĐÃ XÁC MINH lại theo wiki Lobotomy Corporation thật: CẢ 4 nhóm đều là
# việc sinh PE-Box/Enke BÌNH THƯỜNG NHƯ NHAU — KHÔNG có nhóm nào "chỉ dành cho khẩn
# cấp" (Repression sinh Enke y hệt 3 nhóm còn lại; Qliphoth Meltdown — sự kiện khẩn cấp
# thật của game gốc — ĐỘC LẬP với 4 nhóm này, gần đúng với hệ thanh `stability`/Breach
# bot đã có sẵn hơn). Khác biệt THẬT giữa 4 nhóm nằm ở chỗ MỖI dị thường phản ứng khác
# nhau với TỪNG nhóm việc (VD game gốc: "Melting Love" cho kết quả rất tốt ở Instinct/
# Insight/Attachment nhưng gây hậu quả nếu KHÔNG làm Repression) — xem khối
# WORK_AFFINITY_* + _derive_affinity() bên dưới, nơi bot mô phỏng lại "khẩu vị" riêng
# của từng dị thường thành 1 nhóm ƯA THÍCH (bonus Enke) + 1 nhóm BỊ GHÉT (Enke kém, có
# rủi ro hao thêm Stability).
WORK_TYPES = ["instinct", "insight", "attachment", "repression"]

WORK_DISPLAY_NAMES: dict[str, str] = {
    "instinct": "Instinct",
    "insight": "Insight",
    "attachment": "Attachment",
    "repression": "Repression",
}

WORK_DESCRIPTIONS: dict[str, str] = {
    "instinct": "Đáp ứng nhu cầu sinh học của dị thể.",
    "insight": "Cải thiện môi trường sống của dị thể / buồng quản thúc.",
    "attachment": "Giao tiếp với dị thể.",
    "repression": "Đàn áp, kiềm chế dị thể bất thường.",
}

# ---------------------------------------------------------------
# ⚗️ SINH ENKEPHALIN — tích luỹ THEO THỜI GIAN THỰC (kiểu idle), không cần task loop
# riêng: mọi hàm đọc/ghi pending_enke đều tự tính lại dựa trên last_tick_at, dùng được
# CẢ khi bot vừa mới khởi động lại (không mất tiến trình, không cần "bù" thủ công).
# ⚠️ ASSUMPTION toàn bộ số liệu bên dưới — chỉnh trực tiếp hằng số khi cần cân bằng
# lại, không cần sửa logic.
# ---------------------------------------------------------------
ENKE_PER_WORKER_PER_HOUR = 12     # 1 nhân viên/giờ quản thúc sinh ~12 EnkE ở Cấp Zayin.
ENKE_MAX_BUFFER_HOURS = 12        # Trần tích luỹ TỐI ĐA (giờ) nếu không ai /lcorp_collect
                                   # — giống "offline cap" của game idle, tránh treo máy
                                   # nhiều ngày rồi hốt trọn 1 phát mất cân bằng.

# Hệ số nhân Enke theo Cấp — mirror ĐÚNG cấu trúc HP_MULTIPLIER_BY_TIER
# (core/corrosion_tiers.py): dị thường Cấp càng cao (Zayin->Aleph) càng "quý", sinh
# Enke càng nhanh khi được quản thúc đúng cách.
ENKE_TIER_MULTIPLIER: dict[str, float] = {
    "zayin": 1.0, "teth": 1.5, "he": 2.0, "waw": 2.75, "aleph": 3.5,
}
# Dị thường "vô danh" (nạn nhân chưa từng đạt Grade Fixer nào trước khi sa ngã) vẫn
# quản thúc được, chỉ kém hiệu quả hơn hẳn Cấp thấp nhất.
ENKE_TIER_MULTIPLIER_NO_TIER = 0.5

# ---------------------------------------------------------------
# ❤️💢 "KHẨU VỊ" DỊ THƯỜNG (Work Affinity) — xem giải thích đầy đủ ở ghi chú WORK_TYPES
# phía trên. Mỗi dị thường có ĐÚNG 1 nhóm ƯA THÍCH và 1 nhóm BỊ GHÉT (2 nhóm PHÂN BIỆT
# trong WORK_TYPES, chọn ngẫu nhiên nhưng CỐ ĐỊNH — xem _derive_affinity()); 2 nhóm còn
# lại trung tính (hệ số 1.0, hành vi y hệt trước bản cập nhật này).
# ---------------------------------------------------------------
WORK_AFFINITY_PREFERRED_MULT = 1.5   # nhân viên đứng ĐÚNG nhóm ưa thích -> tính như 1.5 người khi sinh Enke.
WORK_AFFINITY_DISLIKED_MULT = 0.6    # nhân viên đứng nhóm bị ghét -> chỉ tính như 0.6 người khi sinh Enke.
# Hao thêm Stability (điểm/giờ/1 nhân viên đứng nhóm bị ghét) — CỘNG THÊM lên trên phần
# hao "thiếu người" bình thường (STABILITY_DECAY_PER_HOUR_PER_MISSING_WORKER), áp dụng
# NGAY CẢ KHI đã đủ/thừa người trực (dị thường vẫn "nổi giận" dù đủ người, nếu người đó
# đứng sai nhóm nó ghét) — nhân theo Cấp giống hệt STABILITY_DECAY_TIER_MULTIPLIER, mirror
# tinh thần "hậu quả nếu ép sai việc" của game gốc (VD Melting Love/slime contamination).
WORK_AFFINITY_DISLIKED_STABILITY_DECAY_PER_HOUR = 2.5


def _derive_affinity(id_key: str | None, abnormality_id: int) -> tuple[str, str]:
    """Suy ra (preferred_work, disliked_work) — 2 nhóm PHÂN BIỆT trong WORK_TYPES — 1
    LẦN DUY NHẤT lúc tạo hồ sơ mới (Abnormality.__init__) hoặc lúc nạp lại 1 hồ sơ CŨ
    còn thiếu/hỏng field này (from_dict(), tương thích ngược cho save_state.json trước
    bản cập nhật này).

    Seed theo `id_key` nếu có -> CÙNG 1 Identity LUÔN có CÙNG 1 "khẩu vị" ở MỌI lần bị
    bắt khác nhau (mirror đúng tinh thần "bản chất của Identity đó" — người chơi học 1
    lần là nhớ mãi cho cả Identity, không phải học lại từng hồ sơ riêng lẻ). Fallback
    theo `abnormality_id` nếu id_key rỗng (hồ sơ dữ liệu cũ/lạ, không có Identity thật
    đứng sau). Dùng random.Random RIÊNG theo seed (KHÔNG đụng tới trạng thái `random`
    toàn cục) nên LUÔN xác định lại ra ĐÚNG 1 kết quả cho cùng 1 seed — an toàn gọi lặp
    lại nhiều lần (from_dict() mỗi lần bot khởi động lại) mà không đổi khẩu vị giữa
    chừng dù chưa từng lưu field này xuống save_state.json."""
    seed = f"id:{id_key}" if id_key else f"anon:{abnormality_id}"
    rng = random.Random(seed)
    preferred, disliked = rng.sample(WORK_TYPES, 2)
    return preferred, disliked


# ---------------------------------------------------------------
# 📦 PE-BOX — 1 phần Enke vừa thu hoạch cũng góp vào PE-Box CHUNG của dị thường (tách
# riêng khỏi ví Enke cá nhân của người thu hoạch). Đủ ngưỡng theo Cấp -> tự "đúc" ngay
# (có thể đúc NHIỀU LẦN liên tiếp nếu 1 lượt thu hoạch dư hẳn nhiều ngưỡng), quy đổi
# thẳng ra Lunacy cho ĐÚNG người vừa thu hoạch — xem ghi chú "CHỦ Ý CHƯA LÀM" đầu file.
# ---------------------------------------------------------------
PE_BOX_RATIO = 0.2   # 20% lượng Enke vừa thu được cũng cộng vào PE-Box.
PE_BOX_THRESHOLD_BY_TIER: dict[str, int] = {
    "zayin": 100, "teth": 150, "he": 220, "waw": 320, "aleph": 450,
}
PE_BOX_THRESHOLD_NO_TIER = 60
FORGE_LUNACY_REWARD_BY_TIER: dict[str, int] = {
    "zayin": 300, "teth": 500, "he": 800, "waw": 1300, "aleph": 2000,
}
FORGE_LUNACY_REWARD_NO_TIER = 150

# ---------------------------------------------------------------
# 🧬 YÊU CẦU CHỈ SỐ ĐỂ ĐÚC EGO — mirror tinh thần thật của game gốc: Agent Level (tổng
# 4 Stat Level: Fortitude/Prudence/Temperance/Justice) quyết định 1 nhân viên có ĐỦ TƯ
# CÁCH làm việc an toàn với Abnormality Cấp nào (Zayin cần thấp, Aleph cần rất cao).
# Bot mô phỏng lại bằng "điểm bình quân 4 Đức Hạnh" (core/lcorp_employees.py::
# average_virtue_score()) — cần ÍT NHẤT 1 nhân viên ĐANG GÁN (ở BẤT KỲ nhóm nào) đạt
# đủ ngưỡng thì lượt đúc mới nhận ĐỦ phần thưởng; nếu KHÔNG ai đủ, phần thưởng vẫn được
# nhận (không chặn hẳn — công sức thu hoạch không mất trắng) nhưng BỊ GIẢM MẠNH theo
# đúng tỉ lệ hụt của người GẦN ĐẠT NHẤT, kẹp sàn EGO_FORGE_MIN_REWARD_RATIO. Xem
# _forge_reward_multiplier() bên dưới.
# ---------------------------------------------------------------
EGO_FORGE_MIN_STAT_BY_TIER: dict[str | None, float] = {
    None: 15.0, "zayin": 25.0, "teth": 40.0, "he": 55.0, "waw": 70.0, "aleph": 85.0,
}
EGO_FORGE_MIN_REWARD_RATIO = 0.3  # sàn thấp nhất còn lại nếu thiếu chỉ số quá xa —
                                   # KHÔNG BAO GIỜ về 0 tuyệt đối, tránh phí công thu
                                   # hoạch hoàn toàn dù chưa ai đủ tư cách thật sự.

# ---------------------------------------------------------------
# 🚨 VƯỢT NGỤC (Breach) — thanh `stability` (0-100, đầy = 100 lúc mới bắt) hao dần nếu
# KHÔNG đủ nhân viên quản thúc theo Cấp. Tính LAZY trong _tick() y hệt cơ chế Enke ở
# trên (không cần task loop nền), dùng chung last_tick_at làm mốc thời gian — 1 lần
# _tick() xử lý CẢ Enke lẫn Stability cùng lúc, luôn đồng bộ mốc thời gian.
# ---------------------------------------------------------------
# Dị Thường Cấp càng cao càng "khó ở", cần CÀNG NHIỀU nhân viên cùng lúc mới giữ được
# stability đứng yên (không tăng không giảm) — thiếu 1 người trở lên là bắt đầu hao.
MIN_WORKERS_STABLE_BY_TIER: dict[str | None, int] = {
    None: 1, "zayin": 1, "teth": 2, "he": 2, "waw": 3, "aleph": 4,
}
# Tốc độ hao stability (điểm/giờ) khi ĐANG thiếu người — càng thiếu nhiều người càng hao
# nhanh (nhân thêm theo số người còn thiếu, xem _tick()). Đây là mức GỐC ở Zayin — CẤP
# CÀNG CAO CÀNG NHÂN THÊM qua STABILITY_DECAY_TIER_MULTIPLIER bên dưới, mirror đúng
# tinh thần ENKE_TIER_MULTIPLIER (Cấp cao "quý" hơn NHƯNG cũng khó kiểm soát hơn — không
# chỉ tự động hao nhanh hơn nhờ công thức "thiếu nhiều người hơn" như trước bản cập
# nhật này, mà MỖI GIỜ thiếu người ở Cấp cao cũng nguy hiểm hơn hẳn).
STABILITY_DECAY_PER_HOUR_PER_MISSING_WORKER = 4.0
# Tốc độ HỒI PHỤC stability (điểm/giờ) khi ĐỦ hoặc THỪA nhân viên so với yêu cầu — chậm
# hơn hẳn tốc độ hao, để việc quản thúc đúng/đủ người thật sự có ý nghĩa phòng ngừa,
# không chỉ để mặc kệ rồi chờ tự hồi. Đây là mức GỐC ở Zayin — CẤP CÀNG CAO CÀNG HỒI
# CHẬM HƠN qua STABILITY_RECOVER_TIER_MULTIPLIER bên dưới (dị thường càng nguy hiểm,
# càng khó "trấn an" lại sau khi đã lung lay, dù đã đủ người trực).
STABILITY_RECOVER_PER_HOUR_IF_STAFFED = 1.5
STABILITY_MAX = 100.0

# Hệ số nhân tốc độ HAO theo Cấp — Cấp càng cao càng hao NHANH hơn khi thiếu người
# (KHÔNG chỉ nhờ công thức "thiếu nhiều người hơn" ở trên, mà mỗi giờ thiếu người cũng
# nguy hiểm hơn hẳn). "Vô danh" (None) coi như thấp nhất, ngang Zayin — chưa từng đạt
# Grade Fixer nào trước khi sa ngã thì cũng không có gì đặc biệt đáng lo hơn Zayin.
STABILITY_DECAY_TIER_MULTIPLIER: dict[str | None, float] = {
    None: 1.0, "zayin": 1.0, "teth": 1.3, "he": 1.6, "waw": 2.1, "aleph": 2.75,
}
# Hệ số nhân tốc độ HỒI theo Cấp — Cấp càng cao càng hồi CHẬM hơn (< 1.0 = chậm hơn mức
# gốc) dù đã đủ/thừa người trực, mirror ngược lại STABILITY_DECAY_TIER_MULTIPLIER.
STABILITY_RECOVER_TIER_MULTIPLIER: dict[str | None, float] = {
    None: 1.0, "zayin": 1.0, "teth": 0.85, "he": 0.7, "waw": 0.55, "aleph": 0.4,
}

# ---------------------------------------------------------------
# 🪄 "CHỈ LÀ ID" — Dị Thường có NGUỒN GỐC từ 1 id_key mượn trong IDENTITY_DB (Quái/Boss
# Thoát Ra từ Đợt Tràn Ô Nhiễm, capture_apoc_abnormality() -> source_user_id=None) LUÔN
# dễ quản thúc hơn dị thường NGUỒN GỐC 1 NGƯỜI CHƠI THẬT (capture_abnormality() ->
# source_user_id khác None) — Ở MỌI CẤP, không phân biệt Zayin hay Aleph, vì bản chất
# chỉ là 1 "nhân cách vay mượn", không có ý chí/sự phức tạp thật của 1 CON NGƯỜI đứng
# sau như dị thường thật -> tổng thời gian nó thực sự "xổng chuồng" (Breach) trước khi
# được ổn định/tái quản thúc phải ngắn hơn rõ rệt.
#
# is_identity_sourced() bên dưới là NGUỒN DUY NHẤT xác định điều này (dựa thẳng trên
# `source_user_id` đã có sẵn, KHÔNG cần field mới) — nghĩa là 1 dị thường MỚI thêm sau
# này qua capture_abnormality() (nguồn người chơi thật, dù tương lai có thêm bao nhiêu
# loại/nhánh mới) TỰ ĐỘNG KHÔNG hưởng bộ hệ số nới lỏng ở đây, giữ NGUYÊN cấu hình gốc
# (STABILITY_DECAY_TIER_MULTIPLIER/STABILITY_RECOVER_TIER_MULTIPLIER/SUPPRESS_BASE_
# SUCCESS_CHANCE/STAGE*_HOURS ở trên, CHƯA giảm thiểu) — không cần sửa gì thêm ở khối
# này khi thêm dị thường mới, chỉ cần KHÔNG set source_user_id=None cho nó.
# ---------------------------------------------------------------
IDENTITY_SOURCED_STABILITY_DECAY_MULT = 0.6      # hao stability CHẬM HƠN 40% khi thiếu người trực.
IDENTITY_SOURCED_STABILITY_RECOVER_MULT = 1.6    # hồi stability NHANH HƠN 60% khi đủ người trực.
IDENTITY_SOURCED_ESCALATION_MULT = 1.5           # mọi mốc leo Tầng Breach (STAGE1_TO_STAGE2_HOURS...)
                                                  # dài hơn 50% -> nhiều thời gian dập hơn TRƯỚC khi
                                                  # nó kịp lan xa, giảm thời gian thực tế "ở ngoài".
IDENTITY_SOURCED_SUPPRESS_BONUS = 0.15           # +15 điểm % tỉ lệ thành công /lcorp_suppress.
IDENTITY_SOURCED_ENGAGE_BONUS = 0.15             # +15 điểm % tỉ lệ thành công nhánh roll %
                                                  # của /lcorp_engage (KHÔNG áp dụng khi
                                                  # engage_uses_real_battle() — kết quả đó do
                                                  # 1 trận Dungeon thật quyết định, không phải roll).
IDENTITY_SOURCED_RECAPTURE_RESTORE_BONUS = 20.0  # /lcorp_recapture hồi thêm stability, "vết nứt"
                                                  # cạn hơn hẳn so với dị thường thật.


def is_identity_sourced(ab: "Abnormality") -> bool:
    """True nếu `ab` là Quái/Boss "Thoát Ra" từ Đợt Tràn Ô Nhiễm (id_key mượn từ
    IDENTITY_DB, KHÔNG có người chơi thật đứng sau) — NGUỒN DUY NHẤT quyết định có được
    hưởng bộ hệ số "dễ quản thúc hơn" ở khối hằng số IDENTITY_SOURCED_* phía trên hay
    không. Dị thường nguồn người chơi thật (`source_user_id` khác None, capture_
    abnormality()) LUÔN trả về False, kể cả dị thường mới thêm trong tương lai."""
    return ab.source_user_id is None

# /lcorp_suppress — xác suất THÀNH CÔNG cơ bản khi 1 nhân viên chủ động đàn áp, CỘNG
# THÊM theo mỗi bậc Cấp CAO HƠN mức tối thiểu của Nhãn Quản Thúc đó (nhân viên càng dư
# Cấp so với yêu cầu, càng dễ thành công — khớp tinh thần "kinh nghiệm nhiều hơn việc
# đang làm"). Xem cogs/lcorp.py::lcorp_suppress() — hàm roll thật nằm ở suppress_containment()
# bên dưới để logic RNG không lộ ra tầng Cog.
SUPPRESS_BASE_SUCCESS_CHANCE = 0.55
SUPPRESS_BONUS_PER_EXTRA_RANK = 0.12
SUPPRESS_SUCCESS_STABILITY_GAIN = (12, 22)   # random.randint range lúc thành công
SUPPRESS_FAIL_STABILITY_LOSS = (5, 15)        # random.randint range lúc THẤT BẠI (phản tác dụng)

# /lcorp_recapture — tái quản thúc 1 Dị Thường ĐANG Breach, hồi stability về đúng mức
# này (KHÔNG đầy lại 100%, mô phỏng "vết nứt cũ dễ tái phát" — phải chăm tiếp bằng
# assign/suppress bình thường sau đó mới lên lại 100% được).
RECAPTURE_RESTORE_STABILITY = 40.0

# ---------------------------------------------------------------
# 🎯 HÀNH ĐỘNG CHỦ ĐỘNG THEO TỪNG NHÓM CÔNG VIỆC — mỗi nhóm trong WORK_TYPES giờ có 1
# hành động CHỦ ĐỘNG riêng (khác việc chỉ đứng yên hưởng Enke passive từ _tick()), mục
# đích của TỪNG hành động khớp ĐÚNG chức năng của nhóm đó, và có tác động lên chính Dị
# Thường (nếu có tác động):
#   Instinct   -> /lcorp_feed    ("đáp ứng nhu cầu sinh học") -> cho ăn/uống NGAY, đổi
#                 lại 1 khoản Enke thưởng tức thời — dị thể no đủ sinh nhiều Enke hơn.
#                 KHÔNG đụng gì tới stability (đói/no không phải chuyện "vượt ngục").
#   Insight    -> /lcorp_survey  ("cải thiện môi trường sống") -> khảo sát + tu sửa
#                 buồng quản thúc NGAY, hồi thẳng stability — LUÔN thành công (thuần
#                 bảo trì, không có rủi ro phản tác dụng như đàn áp).
#   Attachment -> /lcorp_bond    ("giao tiếp với dị thể") -> gắn kết trực tiếp, hồi nhẹ
#                 stability + (CHỈ khi hồ sơ có nạn nhân thật đang Captive Lockup) cũng
#                 đẩy nhanh captive_resolve của họ — 1 hành động tác động lên CẢ 2 phía
#                 cùng lúc, đúng tinh thần "gắn kết" là con đường 2 chiều.
#   Repression -> /lcorp_suppress (ĐÃ CÓ TỪ TRƯỚC — xem suppress_containment() bên dưới)
#                 — "đàn áp, kiềm chế" -> roll thành/bại, thất bại phản tác dụng NGAY.
#
# Cả 3 hành động MỚI đều: (1) CHỈ dùng được bởi nhân viên đang đứng ĐÚNG nhóm tương ứng
# (khác /lcorp_suppress — cho phép BẤT KỲ nhóm nào), (2) dùng CHUNG 1 cơ chế hồi chiêu
# per-Dị-Thường-per-nhóm (KHÔNG track riêng từng người — đơn giản, và tránh cả nhóm
# đông người thay phiên spam liên tục để cày vô hạn).
# ---------------------------------------------------------------
WORK_ACTION_COOLDOWN_MINUTES = 20

# 🍗 Instinct — khoản Enke thưởng tức thời, quy mô theo Cấp giống ENKE_TIER_MULTIPLIER.
INSTINCT_FEED_ENKE_BONUS_BY_TIER: dict[str, tuple[int, int]] = {
    "zayin": (15, 25), "teth": (22, 35), "he": (30, 48), "waw": (42, 65), "aleph": (58, 90),
}
INSTINCT_FEED_ENKE_BONUS_NO_TIER = (8, 15)

# 🛠️ Insight — hồi stability LUÔN thành công (không có nhánh thất bại).
INSIGHT_SURVEY_STABILITY_GAIN = (8, 15)

# 🤝 Attachment — hồi stability nhẹ hơn Insight/Repression thành công, CỘNG THÊM
# captive_resolve nếu hồ sơ đang khoá nạn nhân thật.
ATTACHMENT_BOND_STABILITY_GAIN = (4, 9)
ATTACHMENT_BOND_CAPTIVE_RESOLVE_GAIN = (6, 12)

# ---------------------------------------------------------------
# 🌫️ LAN BREACH RA KÊNH THẬT — 3 Tầng leo thang, ĐÚNG yêu cầu "chỉ lan ra kênh thật khi
# và chỉ khi L Corp không khống chế được nó ra khỏi khu quản thúc":
#
#   Tầng 1 — BREACH_STAGE_ROOM: Dị Thường đã Vượt Ngục nhưng còn bị GIAM trong chính
#     Thread Phòng Quản Thúc của nó (mỗi hồ sơ = 1 Thread riêng, xem
#     cogs/lcorp.py::ensure_containment_thread()) — chỉ ai đang xem/ở trong Thread đó
#     mới thấy ảnh hưởng, ngoài kia server vẫn yên ổn.
#   Tầng 2 — BREACH_STAGE_MAIN_CHANNEL: KHÔNG ai /lcorp_recapture kịp trong
#     STAGE1_TO_STAGE2_HOURS -> Dị Thường phá luôn cửa Thread, TRÀN vào kênh CHÍNH của
#     tổ chức (config.LCORP_BREACH_ALERT_CHANNEL_ID) — giờ AI CŨNG THẤY, không chỉ
#     riêng ai mở Thread.
#   Tầng 3 — BREACH_STAGE_SPREAD: KHÔNG ai dập được ở kênh chính trong
#     STAGE2_TO_STAGE3_HOURS tiếp theo -> vỡ trận hoàn toàn, LAN RA các kênh KHÁC của
#     server (bot.lcorp_spread_channels[guild_id], pool Admin tự đăng ký qua
#     `/lcorp_add_spread_channel`, mirror ĐÚNG cơ chế bot.apoc_spawn_channels ở
#     cogs/apocalypse.py) — cứ mỗi SPREAD_NEW_CHANNEL_EVERY_HOURS mà vẫn chưa dập hết,
#     lại lan thêm 1 kênh mới (tới trần SPREAD_MAX_CHANNELS).
#
# Việc ĐẨY LÙI lại (dập từng kênh, tụt Tầng) do `/lcorp_engage` (attempt_engage() bên
# dưới) hoặc `/lcorp_recapture` (đóng hồ sơ hẳn, về Tầng 0) xử lý — xem 2 hàm đó.
#
# Thời gian escalate tính LAZY (elapsed hours kể từ stage_changed_at, giống hệt _tick())
# NHƯNG việc "tới hạn thì đổi Tầng + gửi tin nhắn Discord thật" là việc của
# cogs/lcorp.py::breach_escalation_loop() (task nền `tasks.loop`, mirror
# apocalypse.py::spawn_watch_loop()) gọi escalate_breach() định kỳ — module thuần này
# CHỈ tính toán, KHÔNG tự gửi gì.
# ---------------------------------------------------------------
BREACH_STAGE_ROOM = 1          # còn giam trong Thread Phòng Quản Thúc riêng
BREACH_STAGE_MAIN_CHANNEL = 2  # đã tràn ra kênh CHÍNH của tổ chức
BREACH_STAGE_SPREAD = 3        # đã lan tiếp sang các kênh KHÁC

STAGE1_TO_STAGE2_HOURS = 2.0          # không recapture kịp trong Thread -> tràn kênh chính
STAGE2_TO_STAGE3_HOURS = 1.5          # không dập được ở kênh chính -> lan kênh khác
SPREAD_NEW_CHANNEL_EVERY_HOURS = 1.0  # ở Tầng 3, mỗi khoảng này lại lan thêm 1 kênh nếu vẫn chưa dập hết
SPREAD_MAX_CHANNELS = 4               # trần số kênh phụ bị lan cùng lúc cho 1 dị thường

# /lcorp_engage — BẤT KỲ nhân viên đủ Cấp nào có mặt tại kênh đang bị lan (không cần
# đang được /lcorp_assign, khác /lcorp_suppress chỉ dành cho nhân viên đã nhận việc)
# đều roll phản công được ngay tại chỗ để dập ĐÚNG kênh đó.
ENGAGE_BASE_SUCCESS_CHANCE = 0.45
ENGAGE_BONUS_PER_EXTRA_RANK = 0.15

# ---------------------------------------------------------------
# 🔒 NHỐT NẠN NHÂN THẬT (Captive Lockup) — ĐỘC LẬP HOÀN TOÀN với `stability`/Breach ở
# trên (vốn chỉ nói về bản sao "ID tràn" do AI điều khiển). Đây là cơ chế riêng cho
# CHÍNH người chơi thật đứng sau Abnormality (source_user_id): từ lúc bị bắt
# (capture_abnormality()), họ bị giới hạn chỉ chat/dùng lệnh được TRONG Thread Phòng
# Quản Thúc của hồ sơ mình (enforcement thật nằm ở cogs/lcorp_captive.py) cho tới khi
# thanh `captive_resolve` (0-100, tách biệt hoàn toàn với `stability`) đầy.
#
# LUÔN có 2 cách đầy thanh, không bao giờ chỉ phụ thuộc 1 cách duy nhất:
#   🕰️ NỀN — tự tăng theo thời gian thật (tick lazy giống _tick(), xem tick_captive()),
#      Cấp càng cao (từng đạt Grade Fixer càng tốt trước khi sa ngã) hồi càng nhanh —
#      không cần làm gì, không có cách nào bị kẹt vĩnh viễn dù không chủ động.
#   ⚡ CHỦ ĐỘNG — `/lcorp_break_free` (chỉ dùng được TRONG chính Thread giam của mình),
#      roll thêm ngay lập tức, có hồi chiêu để tránh spam nhưng KHÔNG có giới hạn số
#      lần dùng/ngày.
# ---------------------------------------------------------------
CAPTIVE_RESOLVE_MAX = 100.0
CAPTIVE_PASSIVE_GAIN_PER_HOUR_BY_TIER: dict[str, float] = {
    "zayin": 15.0, "teth": 18.0, "he": 22.0, "waw": 27.0, "aleph": 33.0,
}
CAPTIVE_PASSIVE_GAIN_PER_HOUR_NO_TIER = 12.0  # "vô danh" — chưa từng đạt Grade nào

BREAK_FREE_COOLDOWN_MINUTES = 20
BREAK_FREE_SUCCESS_CHANCE = 0.55
BREAK_FREE_SUCCESS_RESOLVE_GAIN = (10, 18)  # random.randint range lúc thành công
BREAK_FREE_FAIL_RESOLVE_GAIN = (2, 5)        # THẤT BẠI vẫn cộng chút ít — không phản
                                              # tác dụng như /lcorp_suppress, vì đây là
                                              # nạn nhân đang cố tự cứu mình, không phải
                                              # nhân viên đàn áp có thể "làm hỏng việc".


class Abnormality:
    """1 dị thường ĐÃ bị bắt giữ, đang được L Corp quản thúc (bot.lcorp_abnormalities[id])."""

    def __init__(self, abnormality_id: int, id_key: str | None, display_name: str,
                 source_user_id: int | None, captured_by: int | None, tier: str | None):
        self.abnormality_id = abnormality_id
        self.id_key = id_key                       # id_key trong IDENTITY_DB lúc bị bắt (có thể None nếu dữ liệu cũ/lạ)
        self.display_name = display_name            # tên hiển thị đầy đủ, VD "Ardor Blossom (Ăn Mòn) — của Cinn"
        self.source_user_id = source_user_id         # người chơi đã "tràn" thành dị thường này
        self.captured_by = captured_by               # Fixer đã hạ gục thật, đưa về L Corp
        self.tier = tier                              # Zayin..Aleph, hoặc None ("vô danh") — "đóng dấu" lúc bắt, không đổi sau
        self.containment = containment_class_for_tier(tier)  # Safe..Apollyon song song
        self.captured_at = datetime.datetime.utcnow().isoformat()
        self.workers: dict[str, list[int]] = {wt: [] for wt in WORK_TYPES}
        # 🎯 Hồi chiêu CHUNG per-nhóm cho 3 hành động chủ động MỚI (feed/survey/bond) —
        # xem khối hằng số WORK_ACTION_* phía trên. "repression" cũng có key ở đây cho
        # ĐỦ BỘ 4 nhóm (đồng bộ vòng lặp WORK_TYPES) dù /lcorp_suppress KHÔNG dùng tới
        # field này (suppress không có cooldown, xem suppress_containment()).
        self.work_action_cooldowns: dict[str, str | None] = {wt: None for wt in WORK_TYPES}
        # ❤️💢 "Khẩu vị" — xem khối hằng số WORK_AFFINITY_* + _derive_affinity() phía
        # trên. Đóng dấu NGAY LÚC BẮT (giống `tier`), giữ nguyên suốt vòng đời hồ sơ.
        self.preferred_work, self.disliked_work = _derive_affinity(id_key, abnormality_id)
        self.pending_enke: float = 0.0
        self.pe_box: int = 0
        self.total_enke_generated: int = 0   # thống kê trọn đời, chỉ để hiển thị
        self.last_tick_at: str = self.captured_at
        # 🚨 Breach — xem khối hằng số MIN_WORKERS_STABLE_BY_TIER... phía trên.
        self.stability: float = STABILITY_MAX
        self.breached: bool = False
        self.breach_started_at: str | None = None
        self.breach_count: int = 0  # thống kê trọn đời — số lần TỪNG Breach, kể cả đã recapture
        # 🧵 Thread Phòng Quản Thúc riêng của hồ sơ này — do
        # cogs/lcorp.py::ensure_containment_thread() tạo/gán, module này chỉ lưu ID.
        self.containment_thread_id: int | None = None
        # 🌫️ Tầng lan Breach hiện tại (0 = chưa/không Breach, 1-3 = xem
        # BREACH_STAGE_ROOM/MAIN_CHANNEL/SPREAD phía trên) + mốc thời gian đổi Tầng gần
        # nhất (dùng escalate_breach() tính elapsed) + danh sách kênh PHỤ đang bị lan
        # (Tầng 3 — KHÔNG gồm kênh chính, kênh chính suy ra trực tiếp từ breach_stage).
        self.breach_stage: int = 0
        self.stage_changed_at: str | None = None
        self.spread_channel_ids: list[int] = []
        # 🔒 Captive Lockup — xem khối hằng số CAPTIVE_* phía trên. Mặc định KHOÁ ngay
        # lúc __init__ (đúng cho capture_abnormality() gọi trực tiếp = hồ sơ MỚI bắt) —
        # from_dict() bên dưới tự ghi đè default an toàn (False) cho hồ sơ CŨ đã lưu
        # trước khi có cơ chế này, tránh khoá hồi tố bất ngờ không báo trước.
        self.captive_locked: bool = source_user_id is not None
        self.captive_resolve: float = 0.0
        self.last_captive_tick_at: str = self.captured_at
        self.captive_break_free_used_at: str | None = None
        # 🌊 CỜ is_boss TƯỜNG MINH cho hồ sơ nguồn Đợt Tràn (capture_apoc_abnormality())
        # — CHỈ được set (True/False) TẠI ĐÓ ngay lúc bắt; hồ sơ nguồn "id tràn" người
        # chơi thật (capture_abnormality()) LUÔN giữ None (không có khái niệm boss/mob
        # AI ở nguồn đó). Cần field RIÊNG này vì từ khi APOC_MOB_TIER_RANGE/
        # APOC_BOSS_TIER_RANGE (xem 2 hằng số đó) random CHỒNG LẤN nhau ở Teth/He, suy
        # is_boss NGƯỢC từ tier (tier == "teth") không còn đáng tin nữa — giống hệt lý
        # do core/apoc_mobs.py từng thêm "apoc_is_boss" tường minh vào entry enemies
        # thay vì suy qua ngưỡng escape_weight cố định (xem docstring build_dungeon_
        # enemies() ở đó). abnormality_is_boss() bên dưới đọc field này làm nguồn THẬT,
        # chỉ fallback về heuristic tier cũ cho hồ sơ ĐÃ LƯU từ TRƯỚC bản cập nhật này.
        self.apoc_is_boss: bool | None = None

    def to_dict(self) -> dict:
        return {
            "abnormality_id": self.abnormality_id,
            "id_key": self.id_key,
            "display_name": self.display_name,
            "source_user_id": self.source_user_id,
            "captured_by": self.captured_by,
            "tier": self.tier,
            "containment": self.containment,
            "captured_at": self.captured_at,
            "workers": {wt: list(members) for wt, members in self.workers.items()},
            "work_action_cooldowns": dict(self.work_action_cooldowns),
            "preferred_work": self.preferred_work,
            "disliked_work": self.disliked_work,
            "pending_enke": self.pending_enke,
            "pe_box": self.pe_box,
            "total_enke_generated": self.total_enke_generated,
            "last_tick_at": self.last_tick_at,
            "stability": self.stability,
            "breached": self.breached,
            "breach_started_at": self.breach_started_at,
            "breach_count": self.breach_count,
            "containment_thread_id": self.containment_thread_id,
            "breach_stage": self.breach_stage,
            "stage_changed_at": self.stage_changed_at,
            "spread_channel_ids": list(self.spread_channel_ids),
            "captive_locked": self.captive_locked,
            "captive_resolve": self.captive_resolve,
            "last_captive_tick_at": self.last_captive_tick_at,
            "captive_break_free_used_at": self.captive_break_free_used_at,
            "apoc_is_boss": self.apoc_is_boss,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Abnormality":
        obj = cls(
            d["abnormality_id"], d.get("id_key"), d.get("display_name", "??? (Dị Thường)"),
            d.get("source_user_id"), d.get("captured_by"), d.get("tier"),
        )
        obj.containment = d.get("containment") or containment_class_for_tier(obj.tier)
        obj.captured_at = d.get("captured_at", obj.captured_at)
        saved_workers = d.get("workers", {})
        obj.workers = {wt: list(saved_workers.get(wt, [])) for wt in WORK_TYPES}
        # Field MỚI (hành động chủ động theo nhóm) — .get() an toàn cho save_state.json
        # cũ (trước bản cập nhật này, chưa có 3 hành động feed/survey/bond) -> mặc định
        # chưa từng dùng lần nào (None), sẵn sàng dùng ngay, không hồi tố cooldown giả.
        saved_cooldowns = d.get("work_action_cooldowns", {})
        obj.work_action_cooldowns = {wt: saved_cooldowns.get(wt) for wt in WORK_TYPES}
        # ❤️💢 Field MỚI — .get() an toàn cho save_state.json cũ (trước bản cập nhật
        # này, chưa có "khẩu vị"). Giá trị thiếu/hỏng (None, hoặc lỡ trùng nhau) ->
        # tự suy lại qua _derive_affinity() y hệt lúc __init__(), KHÔNG đoán bừa —
        # deterministic theo id_key/abnormality_id nên ổn định qua nhiều lần restart
        # dù chưa từng được lưu xuống save_state.json trước đó.
        obj.preferred_work = d.get("preferred_work")
        obj.disliked_work = d.get("disliked_work")
        if (
            obj.preferred_work not in WORK_TYPES
            or obj.disliked_work not in WORK_TYPES
            or obj.preferred_work == obj.disliked_work
        ):
            obj.preferred_work, obj.disliked_work = _derive_affinity(obj.id_key, obj.abnormality_id)
        obj.pending_enke = d.get("pending_enke", 0.0)
        obj.pe_box = d.get("pe_box", 0)
        obj.total_enke_generated = d.get("total_enke_generated", 0)
        obj.last_tick_at = d.get("last_tick_at", obj.captured_at)
        # Field MỚI — .get() với default an toàn để tương thích ngược với save_state.json
        # cũ (trước khi có cơ chế Breach), giống đúng quy ước "tương thích ngược" đã ghi
        # ở core/storage.py cho chính bot.lcorp_abnormalities.
        obj.stability = d.get("stability", STABILITY_MAX)
        obj.breached = d.get("breached", False)
        obj.breach_started_at = d.get("breach_started_at")
        obj.breach_count = d.get("breach_count", 0)
        # Field MỚI (lan Breach ra kênh thật) — .get() an toàn cho save_state.json cũ
        # từ trước khi có cơ chế này.
        obj.containment_thread_id = d.get("containment_thread_id")
        obj.breach_stage = d.get("breach_stage", BREACH_STAGE_ROOM if obj.breached else 0)
        obj.stage_changed_at = d.get("stage_changed_at")
        obj.spread_channel_ids = list(d.get("spread_channel_ids", []))
        # Field MỚI (Captive Lockup) — default False (KHÔNG khoá) cho hồ sơ CŨ đã lưu
        # trước bản cập nhật này, dù __init__() vừa gọi ở trên có thể đã set True —
        # .get() ở đây LUÔN là tiếng nói cuối cùng, ghi đè lại đúng ý "không hồi tố".
        obj.captive_locked = d.get("captive_locked", False)
        obj.captive_resolve = d.get("captive_resolve", 0.0)
        obj.last_captive_tick_at = d.get("last_captive_tick_at", obj.captured_at)
        obj.captive_break_free_used_at = d.get("captive_break_free_used_at")
        # Field MỚI — default None (không rõ, coi như hồ sơ CŨ) cho save_state.json từ
        # trước khi có cờ này; abnormality_is_boss() bên dưới tự fallback về heuristic
        # tier cũ khi gặp None, an toàn cho dữ liệu tồn tại từ trước bản cập nhật.
        obj.apoc_is_boss = d.get("apoc_is_boss")
        return obj


# ---------------------------------------------------------------
# Sổ đăng ký (bot.lcorp_abnormalities: dict[int, Abnormality], bot.lcorp_next_id: int)
# ---------------------------------------------------------------
def _registry(bot) -> dict:
    if not hasattr(bot, "lcorp_abnormalities"):
        bot.lcorp_abnormalities = {}
    return bot.lcorp_abnormalities


def _next_id(bot) -> int:
    if not hasattr(bot, "lcorp_next_id"):
        bot.lcorp_next_id = 1
    val = bot.lcorp_next_id
    bot.lcorp_next_id += 1
    return val


def evaluate_abnormality_grade(bot, user_id: int) -> tuple[str | None, str | None]:
    """'Đánh giá Cấp' cho 1 người ĐANG Ăn Mòn — dùng LẠI
    core/corrosion_tiers.py::entity_tier() (Grade Fixer TỐT NHẤT user_id từng đạt
    TRƯỚC khi sa ngã). Trả (tier, containment) — cả hai None nếu user_id chưa từng đạt
    Grade nào ("vô danh", vẫn bắt giữ/quản thúc được bình thường, chỉ kém hiệu quả)."""
    tier = entity_tier(bot, user_id)
    return tier, containment_class_for_tier(tier)


def capture_abnormality(bot, fixer_id: int | None, victim_id: int, id_key: str | None,
                         display_name: str) -> Abnormality:
    """Bắt giữ 1 người VỪA bị 1 Fixer hạ gục THẬT trong lúc Ăn Mòn (gọi ngay sau
    register_fixer_kill() trả True — xem cogs/combat.py::
    _resolve_world_corrosion_battle()) thành 1 Abnormality mới, đăng ký vào sổ L Corp.
    Cấp/Nhãn được đánh giá NGAY TẠI THỜI ĐIỂM bắt và GIỮ NGUYÊN suốt vòng đời
    Abnormality (không hồi tố nếu victim_id sau này tự nâng Grade tiếp — đúng tinh
    thần "đã đóng hồ sơ lúc bắt giữ")."""
    tier, _containment = evaluate_abnormality_grade(bot, victim_id)
    ab = Abnormality(_next_id(bot), id_key, display_name, victim_id, fixer_id, tier)
    _registry(bot)[ab.abnormality_id] = ab
    return ab


# ---------------------------------------------------------------
# 🌊 BẮT GIỮ QUÁI/BOSS "THOÁT RA" TỪ ĐỢT TRÀN Ô NHIỄM (core/world_event.py +
# core/apoc_mobs.py) — MỞ RỘNG capture_abnormality() ở trên cho trường hợp KHÔNG có
# nạn nhân người chơi thật đứng sau (đây là quái AI, mỗi con chỉ random 1 Identity có
# sẵn trong IDENTITY_DB, xem core/apoc_mobs.py::spawn_mobs()). Vì KHÔNG có user_id thật
# để tra Grade Fixer, Cấp/Nhãn KHÔNG dùng evaluate_abnormality_grade() mà suy TRỰC TIẾP
# theo is_boss — Boss "thoát ra" xếp Cấp cao hơn quái thường, mirror ĐÚNG tinh thần
# "Boss nặng hơn quái thường" đã áp dụng ở core/apoc_mobs.py::BOSS_ESCAPE_WEIGHT_KILL
# (Boss ăn gian bằng 5 quái thường lúc trừ escaped_count).
# ĐÃ CẬP NHẬT (bản 2): KHÔNG còn random theo khoảng nữa — Cấp giờ TRA CỐ ĐỊNH theo
# ĐÚNG id_key qua data/identity_tiers.py::get_identity_tier() (xếp hạng thủ công theo
# Cấp E.G.O thật trên limbuscompany.wiki.gg khi id_key LÀ 1 E.G.O thật, hoặc theo sức
# mạnh trong chính bot khi id_key không mang Cấp Zayin-Aleph thật nào — xem docstring
# đầu file đó). Vì spawn_mobs() (core/apoc_mobs.py) random `id_key` ĐỘC LẬP với việc
# đợt đó là "quái thường" hay "Boss" (is_boss chỉ quyết định HP/escape_weight, KHÔNG
# quyết định pool id_key nào được chọn), 1 id_key CỐ ĐỊNH tra ra ĐÚNG 1 Cấp duy nhất dù
# nó thoát ra với vai trò quái thường hay Boss ở lần bắt đó — is_boss (apoc_is_boss)
# vẫn được lưu riêng để hiển thị/tính escape_weight, KHÔNG còn ảnh hưởng gì tới Cấp.
#
# APOC_MOB_TIER_RANGE/APOC_BOSS_TIER_RANGE dưới đây GIỮ LẠI làm FALLBACK cho đúng 1
# trường hợp: id_key là None (dữ liệu lạ, không nên xảy ra) hoặc id_key CHƯA có mặt
# trong data/identity_tiers.py::IDENTITY_TIER (id mới thêm vào IDENTITY_DB, chưa kịp
# xếp hạng thủ công) — lúc đó vẫn random Zayin~He (quái)/Teth~Waw (Boss) như bản cũ,
# thay vì crash hay mặc định 1 Cấp cứng.
# ---------------------------------------------------------------
APOC_MOB_TIER_RANGE = ["zayin", "teth", "he"]   # fallback Quái Thoát Ra — random Zayin~He
APOC_BOSS_TIER_RANGE = ["teth", "he", "waw"]    # fallback Boss Thoát Ra — random Teth~Waw


def _resolve_apoc_tier(id_key: str | None, is_boss: bool) -> str:
    """Cấp dùng cho 1 lần bắt giữ Quái/Boss Thoát Ra — ƯU TIÊN tra CỐ ĐỊNH theo id_key
    qua get_identity_tier() (xem khối giải thích ngay phía trên); chỉ rơi về random
    APOC_MOB_TIER_RANGE/APOC_BOSS_TIER_RANGE khi id_key rỗng hoặc chưa được xếp hạng."""
    fixed_tier = get_identity_tier(id_key)
    if fixed_tier is not None:
        return fixed_tier
    return random.choice(APOC_BOSS_TIER_RANGE if is_boss else APOC_MOB_TIER_RANGE)

# ---------------------------------------------------------------
# 🗄️ SỨC CHỨA 1/1 THEO ID_KEY — mỗi Identity (VD "sancho", "priest"...) CHỈ được phép
# có ĐÚNG 1 hồ sơ Abnormality "sống" trong sổ L Corp tại 1 thời điểm, nguồn từ Đợt Tràn
# (source_user_id=None) — KHÔNG tính hồ sơ bắt từ "id tràn" thật của người chơi
# (capture_abnormality(), source_user_id khác None) dù lỡ trùng id_key, vì đó là 2
# nguồn bắt giữ ĐỘC LẬP, không cạnh tranh slot của nhau.
#
# Vì module này KHÔNG có hàm "giải thể"/xoá 1 Abnormality sau khi đã bắt (mọi hồ sơ
# sống VĨNH VIỄN trong sổ, kể cả sau Breach/recapture) — 1 KHI slot của 1 id_key đã bị
# chiếm, id_key đó KHÔNG BAO GIỜ tự động bắt được thêm lần nào nữa: con quái/Boss cùng
# id_key chết SAU đó chỉ còn tính là "chết bình thường" (vẫn trừ escaped_count như cũ
# ở core/world_event.py, KHÔNG liên quan gì tới hàm này), không sinh thêm hồ sơ L Corp
# nào — ĐÚNG theo yêu cầu thiết kế "full capacity thì thôi khỏi tự động bắt nữa, coi
# như chết luôn".
# ---------------------------------------------------------------
def apoc_identity_slot_taken(bot, id_key: str) -> bool:
    """True nếu ĐÃ có 1 Abnormality nguồn Đợt Tràn (source_user_id=None) mang ĐÚNG
    `id_key` này trong sổ L Corp — xem khối giải thích SỨC CHỨA 1/1 ở trên."""
    return any(
        ab.id_key == id_key and ab.source_user_id is None
        for ab in _registry(bot).values()
    )


def capture_apoc_abnormality(bot, fixer_id: int | None, id_key: str | None,
                              display_name: str, is_boss: bool) -> Abnormality | None:
    """Bắt giữ 1 quái/Boss "Thoát Ra" từ Đợt Tràn Ô Nhiễm VỪA bị hạ THẬT trong 1 phiên
    `/apoc_engage` (game.is_apoc_encounter=True — xem cogs/combat.py, đoạn xử lý
    `newly_dead_enemies` nhánh apoc) thành 1 Abnormality MỚI, đăng ký vào sổ L Corp y hệt
    capture_abnormality() — CHỈ khác ở 3 điểm:
        1. `source_user_id=None` (không có người chơi thật đứng sau con này) ->
           `Abnormality.__init__()` TỰ ĐỘNG không bật Captive Lockup (captive_locked =
           source_user_id is not None = False) — không có "nạn nhân thật" nào cần giới
           hạn chat/lệnh trong Thread, chỉ có bản thân "xác" quái/id được L Corp thu hồi
           làm tài sản quản thúc bình thường (Enke/PE-Box/Breach vẫn hoạt động y hệt mọi
           Abnormality khác).
        2. Cấp/Nhãn TRA CỐ ĐỊNH theo id_key qua _resolve_apoc_tier() ở trên (ưu tiên
           data/identity_tiers.py, fallback random Zayin~He/Teth~Waw nếu id_key chưa
           được xếp hạng), thay vì evaluate_abnormality_grade() (hàm đó cần user_id
           thật để tra Grade Fixer, không áp dụng được cho quái AI).
        3. 🗄️ SỨC CHỨA 1/1 THEO ID_KEY (xem khối giải thích ở trên,
           apoc_identity_slot_taken()) — nếu `id_key` này ĐÃ có 1 hồ sơ Đợt Tràn khác
           đang chiếm slot trong sổ, hàm này trả về **None** thay vì tạo hồ sơ mới
           (KHÔNG raise lỗi) — nơi gọi (cogs/combat.py) tự hiểu None nghĩa là "bỏ qua,
           coi như con này chết bình thường, không thu hồi thêm". `id_key=None` (hiếm,
           dữ liệu lạ) bỏ qua luôn kiểm tra sức chứa, LUÔN cho bắt (không có định danh
           nào để tra trùng slot)."""
    if id_key is not None and apoc_identity_slot_taken(bot, id_key):
        return None
    tier = _resolve_apoc_tier(id_key, is_boss)
    ab = Abnormality(_next_id(bot), id_key, display_name, None, fixer_id, tier)
    ab.apoc_is_boss = is_boss  # cờ tường minh — xem giải thích ở Abnormality.__init__()
    _registry(bot)[ab.abnormality_id] = ab
    return ab


# ---------------------------------------------------------------
# 🔁 CẬP NHẬT NGƯỢC (retroactive) — đổi Cấp của các hồ sơ Quái/Boss Thoát Ra ĐÃ bắt
# TRƯỚC KHI có data/identity_tiers.py sang ĐÚNG Cấp cố định mới theo id_key, thay vì để
# chúng mãi mãi giữ Cấp ROLL NGẪU NHIÊN từ bản cũ. CHỈ đụng tới hồ sơ nguồn Đợt Tràn
# (source_user_id is None) — hồ sơ "id tràn" người chơi thật (capture_abnormality())
# KHÔNG bị đụng tới, vì Cấp của nhóm đó đến từ Grade Fixer thật của nạn nhân
# (evaluate_abnormality_grade()), một nguồn hoàn toàn khác, không liên quan gì tới sức
# mạnh của Identity họ đang mặc lúc sa ngã.
# ---------------------------------------------------------------
def resync_apoc_identity_tiers(bot) -> list[tuple[int, str | None, str]]:
    """Quét toàn bộ sổ L Corp, với MỖI hồ sơ nguồn Đợt Tràn (source_user_id is None) có
    id_key ĐÃ được xếp hạng trong data/identity_tiers.py VÀ đang mang Cấp KHÁC Cấp cố
    định đó -> cập nhật thẳng `tier` + `containment` (containment_class_for_tier()) cho
    KHỚP bảng mới, giữ nguyên mọi thứ khác (Enke đã tích, PE-Box, stability, workers...
    — chỉ đổi đúng 2 field Cấp/Nhãn).

    Hồ sơ có id_key=None hoặc id_key CHƯA có trong bảng (data mới/lạ) bị BỎ QUA hoàn
    toàn (không có Cấp cố định nào để đối chiếu) — vẫn giữ nguyên Cấp cũ.

    Trả về list[(abnormality_id, tier_cũ, tier_mới)] cho MỌI hồ sơ vừa bị đổi — rỗng
    nếu không có gì cần cập nhật. Nơi gọi (Cog) tự lo save_state(bot) sau khi gọi hàm
    này (module này không tự lưu, giống mọi hàm ghi khác trong file)."""
    changed: list[tuple[int, str | None, str]] = []
    for ab in _registry(bot).values():
        if ab.source_user_id is not None:
            continue  # chỉ đụng hồ sơ nguồn Đợt Tràn — xem giải thích ở docstring trên.
        new_tier = get_identity_tier(ab.id_key)
        if new_tier is None or new_tier == ab.tier:
            continue
        old_tier = ab.tier
        ab.tier = new_tier
        ab.containment = containment_class_for_tier(new_tier)
        changed.append((ab.abnormality_id, old_tier, new_tier))
    return changed


def get_abnormality(bot, abnormality_id: int) -> Abnormality | None:
    return _registry(bot).get(abnormality_id)


def list_abnormalities(bot) -> list[Abnormality]:
    return sorted(_registry(bot).values(), key=lambda a: a.abnormality_id)


def _total_workers(ab: Abnormality) -> int:
    return sum(len(members) for members in ab.workers.values())


def _work_affinity_mult(ab: Abnormality, work_type: str) -> float:
    """Hệ số quy đổi 1 nhân viên đứng nhóm `work_type` của `ab` theo "khẩu vị" của nó —
    xem khối hằng số WORK_AFFINITY_* phía trên. 1.0 (trung tính) nếu KHÔNG khớp nhóm ưa
    thích/bị ghét."""
    if ab.preferred_work is not None and work_type == ab.preferred_work:
        return WORK_AFFINITY_PREFERRED_MULT
    if ab.disliked_work is not None and work_type == ab.disliked_work:
        return WORK_AFFINITY_DISLIKED_MULT
    return 1.0


def _weighted_enke_workers(ab: Abnormality) -> float:
    """Tổng nhân viên đã QUY ĐỔI qua hệ số "khẩu vị" (_work_affinity_mult()) — dùng
    CHỈ cho sản lượng Enke (_tick()/preview_pending_enke()). Số NGUYÊN chưa quy đổi
    (_total_workers()) vẫn dùng RIÊNG cho yêu cầu đủ người giữ Stability
    (MIN_WORKERS_STABLE_BY_TIER) — đó là việc "có mặt đủ đông để trông coi", không
    phải "làm đúng sở thích"."""
    return sum(len(members) * _work_affinity_mult(ab, wt) for wt, members in ab.workers.items())


def _tier_multiplier(tier: str | None) -> float:
    if tier is None:
        return ENKE_TIER_MULTIPLIER_NO_TIER
    return ENKE_TIER_MULTIPLIER.get(tier, ENKE_TIER_MULTIPLIER_NO_TIER)


def pe_box_threshold(tier: str | None) -> int:
    """Ngưỡng PE-Box cần đạt để "đúc" 1 lần, theo Cấp — public wrapper (Cog dùng để
    hiển thị `hiện_có/ngưỡng` ở `/lcorp_info`/`/lcorp_collect`, xem
    FORGE_LUNACY_REWARD_BY_TIER/PE_BOX_THRESHOLD_BY_TIER ở đầu file)."""
    if tier is None:
        return PE_BOX_THRESHOLD_NO_TIER
    return PE_BOX_THRESHOLD_BY_TIER.get(tier, PE_BOX_THRESHOLD_NO_TIER)


# Alias nội bộ — giữ tên cũ để phần còn lại của module này khỏi phải sửa lại lời gọi.
_pe_box_threshold = pe_box_threshold


def _forge_reward(tier: str | None) -> int:
    if tier is None:
        return FORGE_LUNACY_REWARD_NO_TIER
    return FORGE_LUNACY_REWARD_BY_TIER.get(tier, FORGE_LUNACY_REWARD_NO_TIER)


def _forge_reward_multiplier(bot, ab: Abnormality) -> float:
    """Hệ số NHÂN vào phần thưởng đúc EGO — 1.0 nếu ÍT NHẤT 1 nhân viên đang gán (ở
    BẤT KỲ nhóm nào) đạt đủ điểm bình quân 4 Đức Hạnh (average_virtue_score()) so với
    ngưỡng EGO_FORGE_MIN_STAT_BY_TIER theo Cấp dị thường. KHÔNG ai đủ -> lấy người GẦN
    ĐẠT NHẤT, quy đổi tỉ lệ (điểm của họ / ngưỡng yêu cầu) làm hệ số, kẹp sàn
    EGO_FORGE_MIN_REWARD_RATIO (không về 0 tuyệt đối). Không có ai đang gán (không nên
    xảy ra — đã đủ PE-Box nghĩa là từng có người quản thúc) -> trả thẳng về sàn."""
    required = EGO_FORGE_MIN_STAT_BY_TIER.get(ab.tier, EGO_FORGE_MIN_STAT_BY_TIER[None])
    all_uids = [uid for members in ab.workers.values() for uid in members]
    if not all_uids:
        return EGO_FORGE_MIN_REWARD_RATIO
    best_score = max(lcorp_employees.average_virtue_score(bot, uid) for uid in all_uids)
    if best_score >= required:
        return 1.0
    ratio = best_score / required if required > 0 else 1.0
    return max(EGO_FORGE_MIN_REWARD_RATIO, ratio)


def _elapsed_hours_since(iso_ts: str, cap_hours: float = ENKE_MAX_BUFFER_HOURS) -> float:
    """`cap_hours` mặc định ENKE_MAX_BUFFER_HOURS, nhưng CÓ THỂ nới thêm theo Prudence
    trung bình của ca đang gán (xem lcorp_employees.prudence_buffer_bonus_hours()) —
    nơi gọi (_tick(), preview_pending_enke()) tự tính cap thật rồi truyền vào, hàm này
    KHÔNG tự tra virtue để giữ đúng vai trò thuần 'tính giờ trôi qua + kẹp trần'."""
    now = datetime.datetime.utcnow()
    last = datetime.datetime.fromisoformat(iso_ts)
    elapsed = max(0.0, (now - last).total_seconds() / 3600.0)
    return min(elapsed, cap_hours)


def _min_workers_for_stable(tier: str | None) -> int:
    return MIN_WORKERS_STABLE_BY_TIER.get(tier, MIN_WORKERS_STABLE_BY_TIER[None])


def _stability_decay_multiplier(tier: str | None, identity_sourced: bool = False) -> float:
    """`identity_sourced=True` (xem is_identity_sourced()) nhân THÊM
    IDENTITY_SOURCED_STABILITY_DECAY_MULT vào hệ số theo Cấp — id "vay mượn" hao chậm
    hơn dị thường thật ở MỌI Cấp, không chỉ riêng 1 Cấp cụ thể."""
    mult = STABILITY_DECAY_TIER_MULTIPLIER.get(tier, STABILITY_DECAY_TIER_MULTIPLIER[None])
    if identity_sourced:
        mult *= IDENTITY_SOURCED_STABILITY_DECAY_MULT
    return mult


def _stability_recover_multiplier(tier: str | None, identity_sourced: bool = False) -> float:
    """Mirror _stability_decay_multiplier() ở trên nhưng cho tốc độ HỒI — id "vay mượn"
    hồi nhanh hơn dị thường thật ở MỌI Cấp."""
    mult = STABILITY_RECOVER_TIER_MULTIPLIER.get(tier, STABILITY_RECOVER_TIER_MULTIPLIER[None])
    if identity_sourced:
        mult *= IDENTITY_SOURCED_STABILITY_RECOVER_MULT
    return mult


def _worker_virtue_values(bot, ab: Abnormality, virtue: str) -> list[float]:
    """Danh sách giá trị `virtue` (fortitude/prudence/temperance/justice) của TOÀN BỘ
    nhân viên ĐANG gán ở BẤT KỲ nhóm nào của `ab` — dùng để tính trung bình ca cho các
    hiệu ứng 'cả team' (temperance_work_speed_mult, fortitude_stability_resist,
    prudence_buffer_bonus_hours). Rỗng nếu ab không có ai đang gán."""
    all_uids = [uid for members in ab.workers.values() for uid in members]
    return [lcorp_employees.virtue_level(bot, uid, virtue) for uid in all_uids]


def _tick(bot, ab: Abnormality) -> bool:
    """Cộng dồn pending_enke VÀ cập nhật stability theo thời gian ĐÃ TRÔI QUA kể từ
    last_tick_at, theo ĐÚNG tổng số nhân viên đang gán TẠI THỜI ĐIỂM GỌI — không nội
    suy nếu nhân sự đổi giữa chừng, đây là lý do assign_worker()/unassign_worker()
    LUÔN tự gọi _tick() TRƯỚC khi đổi nhân sự (chốt sản lượng/stability theo tỉ lệ CŨ
    trước, tránh tính lẫn lộn cũ/mới).

    ⚗️ TÍCH HỢP 4 ĐỨC HẠNH (core/lcorp_employees.py):
        - Temperance trung bình cả ca -> nhân thêm vào tốc độ sinh Enke.
        - Prudence trung bình cả ca -> nới trần buffer (ENKE_MAX_BUFFER_HOURS + bonus)
          CHO ĐÚNG lần tick này (buffer cao hơn => elapsed_hours được tính nhiều hơn
          nếu bot đã "treo" lâu không ai tick).
        - Fortitude trung bình cả ca -> giảm tốc độ hao stability lúc thiếu người.
        - Sau khi tính xong sản lượng/stability, CỘNG XP virtue tương ứng cho TỪNG
          nhân viên theo ĐÚNG nhóm việc họ đang đứng, tỉ lệ elapsed_hours vừa tick.

    Nếu Dị Thường ĐÃ Breach từ trước, KHÔNG tính thêm Enke/stability/XP virtue nữa
    (đứng yên cho tới khi được /lcorp_recapture) — chỉ cập nhật last_tick_at để lần
    _tick() kế tiếp (sau khi recapture) tính đúng từ mốc đó.

    Trả về True nếu lần _tick() NÀY vừa làm stability chạm 0 (Breach MỚI xảy ra) — nơi
    gọi (assign_worker/unassign_worker/collect_enkephalin/suppress_containment/
    preview helpers) dùng giá trị này để báo cho Cog biết cần đăng cảnh báo, KHÔNG tự
    ý gửi Discord message từ module thuần này."""
    if ab.breached:
        ab.last_tick_at = datetime.datetime.utcnow().isoformat()
        return False

    buffer_cap = ENKE_MAX_BUFFER_HOURS + lcorp_employees.prudence_buffer_bonus_hours(
        _worker_virtue_values(bot, ab, "prudence")
    )
    elapsed_hours = _elapsed_hours_since(ab.last_tick_at, cap_hours=buffer_cap)
    workers = _total_workers(ab)

    if workers > 0:
        speed_mult = lcorp_employees.temperance_work_speed_mult(
            _worker_virtue_values(bot, ab, "temperance")
        )
        # ❤️💢 Dùng số ĐÃ quy đổi theo "khẩu vị" (ưa thích tính nặng hơn, bị ghét tính
        # nhẹ hơn) THAY vì đếm đầu người thô — xem _weighted_enke_workers().
        weighted_workers = _weighted_enke_workers(ab)
        rate = ENKE_PER_WORKER_PER_HOUR * weighted_workers * _tier_multiplier(ab.tier) * speed_mult
        ab.pending_enke += rate * elapsed_hours

    # required/missing vẫn dùng số NGUYÊN (_total_workers()) — "đủ người trực" và "làm
    # đúng sở thích" là 2 việc khác nhau, xem docstring _weighted_enke_workers().
    # 🪄 identity_sourced: xem is_identity_sourced()/khối hằng số IDENTITY_SOURCED_* —
    # id "vay mượn" hao chậm hơn/hồi nhanh hơn dị thường thật ở MỌI Cấp.
    identity_sourced = is_identity_sourced(ab)
    required = _min_workers_for_stable(ab.tier)
    if workers < required:
        missing = required - workers
        resist_mult = lcorp_employees.fortitude_stability_resist(
            _worker_virtue_values(bot, ab, "fortitude")
        )
        decay_rate = (
            STABILITY_DECAY_PER_HOUR_PER_MISSING_WORKER
            * missing
            * _stability_decay_multiplier(ab.tier, identity_sourced)
            * resist_mult
        )
        ab.stability -= decay_rate * elapsed_hours
    else:
        recover_rate = (
            STABILITY_RECOVER_PER_HOUR_IF_STAFFED
            * _stability_recover_multiplier(ab.tier, identity_sourced)
        )
        ab.stability = min(STABILITY_MAX, ab.stability + recover_rate * elapsed_hours)

    # 💢 Rủi ro "khẩu vị" — CỘNG THÊM hao Stability nếu đang có người đứng ĐÚNG nhóm bị
    # dị thường này GHÉT, bất kể nhánh if/else "đủ người" ở trên vừa hao hay vừa hồi (dị
    # thường vẫn "nổi giận" dù đủ người trực, nếu người đó làm sai việc nó thích) — tính
    # SAU để không ảnh hưởng điều kiện "đủ người" ở trên, rồi mới kiểm tra Breach 1 LẦN
    # DUY NHẤT cho TOÀN BỘ thay đổi Stability trong lần _tick() này.
    disliked_count = len(ab.workers.get(ab.disliked_work, [])) if ab.disliked_work else 0
    if disliked_count > 0:
        disliked_decay = (
            WORK_AFFINITY_DISLIKED_STABILITY_DECAY_PER_HOUR
            * disliked_count
            * _stability_decay_multiplier(ab.tier, identity_sourced)
        )
        ab.stability -= disliked_decay * elapsed_hours

    just_breached = False
    if ab.stability <= 0:
        ab.stability = 0.0
        _mark_breached(ab)
        just_breached = True

    if elapsed_hours > 0:
        for work_type, members in ab.workers.items():
            for uid in members:
                lcorp_employees.gain_virtue_xp(bot, uid, work_type, elapsed_hours)

    ab.last_tick_at = datetime.datetime.utcnow().isoformat()
    return just_breached


def _mark_breached(ab: Abnormality) -> None:
    ab.breached = True
    ab.breach_started_at = datetime.datetime.utcnow().isoformat()
    ab.breach_count += 1
    # Mọi Breach MỚI luôn bắt đầu ở Tầng 1 (giam trong Thread) — leo thang tiếp lên Tầng
    # 2/3 hoàn toàn do escalate_breach() quyết định sau đó, KHÔNG có cách nào nhảy cóc
    # thẳng lên Tầng 2/3 ngay lúc vừa Breach.
    ab.breach_stage = BREACH_STAGE_ROOM
    ab.stage_changed_at = ab.breach_started_at
    ab.spread_channel_ids = []


def _elapsed_hours_since_uncapped(iso_ts: str) -> float:
    """Giống _elapsed_hours_since() nhưng KHÔNG kẹp trần ENKE_MAX_BUFFER_HOURS — dùng
    riêng cho escalate_breach() vì các mốc STAGE*_HOURS ở đây đều ngắn hơn hẳn 12h nên
    trần đó không có ý nghĩa, và việc kẹp trần sai chỗ có thể khiến 1 Dị Thường bị bỏ
    quên lâu ngày (bot restart, Admin tắt task...) không leo thang đúng như đáng lẽ."""
    now = datetime.datetime.utcnow()
    last = datetime.datetime.fromisoformat(iso_ts)
    return max(0.0, (now - last).total_seconds() / 3600.0)


def escalate_breach(ab: Abnormality) -> str | None:
    """Gọi ĐỊNH KỲ (cogs/lcorp.py::breach_escalation_loop(), mỗi vài phút) cho 1 Dị
    Thường ĐANG Breach — tự tính thời gian đã trôi qua kể từ lần đổi Tầng gần nhất
    (ab.stage_changed_at) và đẩy Tầng lên nếu đã quá hạn timeout tương ứng.

    KHÔNG làm gì, trả về None, nếu: ab không Breach, hoặc chưa tới hạn Tầng kế tiếp.

    Trả về 1 trong các chuỗi sau khi CÓ đổi trạng thái (Cog dựa vào đây để biết cần gửi
    thông báo gì, KHÔNG tự gửi Discord message từ module thuần này):
        "main_channel" — vừa phá Thread, tràn Tầng 1 -> 2 (kênh chính tổ chức).
        "spread_start" — vừa vỡ trận Tầng 2 -> 3, LẦN ĐẦU lan ra kênh phụ (Cog cần tự
            chọn 1 kênh từ bot.lcorp_spread_channels rồi gọi add_spread_channel()).
        "spread_new" — đang ở Tầng 3, vẫn chưa dập hết -> lan thêm 1 kênh phụ nữa
            (Cog xử lý y hệt "spread_start", chỉ khác là Tầng không đổi nữa)."""
    if not ab.breached:
        return None
    if ab.stage_changed_at is None:
        ab.stage_changed_at = ab.breach_started_at or datetime.datetime.utcnow().isoformat()

    elapsed = _elapsed_hours_since_uncapped(ab.stage_changed_at)

    # 🪄 identity_sourced: xem is_identity_sourced()/IDENTITY_SOURCED_ESCALATION_MULT —
    # id "vay mượn" được CHO THÊM thời gian trước khi leo Tầng, ở MỌI Cấp -> nhiều cơ
    # hội dập nó lại trước khi kịp lan xa hơn so với 1 dị thường thật ở cùng hoàn cảnh.
    escalation_mult = IDENTITY_SOURCED_ESCALATION_MULT if is_identity_sourced(ab) else 1.0
    stage1_to_2 = STAGE1_TO_STAGE2_HOURS * escalation_mult
    stage2_to_3 = STAGE2_TO_STAGE3_HOURS * escalation_mult
    spread_every = SPREAD_NEW_CHANNEL_EVERY_HOURS * escalation_mult

    if ab.breach_stage <= BREACH_STAGE_ROOM and elapsed >= stage1_to_2:
        ab.breach_stage = BREACH_STAGE_MAIN_CHANNEL
        ab.stage_changed_at = datetime.datetime.utcnow().isoformat()
        return "main_channel"

    if ab.breach_stage == BREACH_STAGE_MAIN_CHANNEL and elapsed >= stage2_to_3:
        ab.breach_stage = BREACH_STAGE_SPREAD
        ab.stage_changed_at = datetime.datetime.utcnow().isoformat()
        return "spread_start"

    if ab.breach_stage == BREACH_STAGE_SPREAD and elapsed >= spread_every:
        ab.stage_changed_at = datetime.datetime.utcnow().isoformat()  # luôn dời mốc, tránh loop check dồn dập
        if len(ab.spread_channel_ids) < SPREAD_MAX_CHANNELS:
            return "spread_new"

    return None


def apply_panic_shock(ab: Abnormality, hours: float) -> None:
    """😱 Áp hậu quả Panic (core/lcorp_employees.py::trigger_panic_event()) lên tiến
    trình leo Tầng Breach — kéo NGƯỢC `ab.stage_changed_at` về quá khứ đúng `hours` giờ,
    khiến escalate_breach() tính `elapsed` LỚN HƠN thực tế đúng bằng khoảng đó ở lần
    check kế tiếp (breach_escalation_loop() bên Cog), tức RÚT NGẮN thời gian CÒN LẠI
    trước khi Dị Thường leo Tầng kế tiếp — KHÔNG đẩy Tầng ngay lập tức tại đây.

    Kẹp SÀN ở đúng `ab.breach_started_at` — không kéo lùi vượt quá thời điểm Breach THẬT
    SỰ bắt đầu, tránh 'nợ âm' vô lý nếu nhiều Panic dồn liên tiếp trong thời gian ngắn
    (VD nhiều nhân viên cùng chứng kiến 1 lần Breach). No-op an toàn nếu `ab` chưa
    Breach, `hours` <= 0, hoặc `stage_changed_at` chưa từng được set."""
    if not ab.breached or hours <= 0 or ab.stage_changed_at is None:
        return
    floor_iso = ab.breach_started_at or ab.stage_changed_at
    floor_dt = datetime.datetime.fromisoformat(floor_iso)
    shocked_dt = datetime.datetime.fromisoformat(ab.stage_changed_at) - datetime.timedelta(hours=hours)
    ab.stage_changed_at = max(floor_dt, shocked_dt).isoformat()


def add_spread_channel(ab: Abnormality, channel_id: int) -> None:
    """Cog gọi ngay sau khi escalate_breach() trả "spread_start"/"spread_new" và đã tự
    chọn xong 1 kênh (từ bot.lcorp_spread_channels, loại trừ kênh đã có trong
    ab.spread_channel_ids) — ghi nhận kênh đó vào danh sách đang bị lan."""
    if channel_id not in ab.spread_channel_ids:
        ab.spread_channel_ids.append(channel_id)


def attempt_engage(bot, abnormality_id: int, rank_level_gap: int, channel_id: int,
                    is_main_channel: bool) -> dict | None:
    """`/lcorp_engage` — BẤT KỲ nhân viên nào đủ Cấp (KHÔNG cần đang được /lcorp_assign
    — khác /lcorp_suppress chỉ dành cho nhân viên đã nhận việc) có mặt NGAY TẠI 1 kênh
    đang bị Dị Thường tràn vào (kênh chính lúc Tầng 2+, hoặc 1 trong các kênh phụ lúc
    Tầng 3) có thể roll phản công tại chỗ để dập ĐÚNG kênh đó.

    Quy tắc dập theo lớp NGOÀI VÀO TRONG — phải dọn sạch HẾT kênh phụ (Tầng 3) trước,
    mới dập được kênh chính để tụt hẳn về Tầng 1 (giam lại trong Thread); dập 1 kênh phụ
    chỉ gỡ đúng kênh đó, KHÔNG tự tụt Tầng cho tới khi kênh phụ CUỐI CÙNG được dọn sạch.
    Dập xong hẳn về Tầng 1 KHÔNG tự động recapture — vẫn cần `/lcorp_recapture` (đủ điều
    kiện Cấp) để chính thức đóng hồ sơ Breach.

    Trả None nếu: abnormality không tồn tại/không Breach, đang ở Tầng 1 (còn giam trong
    Thread — chưa có gì ngoài kênh để "engage", dùng `/lcorp_suppress` trong Thread
    thay), hoặc `channel_id` không nằm trong phạm vi đang bị lan (không phải kênh chính
    lúc Tầng 2+, không nằm trong spread_channel_ids).

    Trả về dict {"success": bool, "new_stage": int, "back_to_room": bool} nếu hợp lệ —
    `back_to_room` True nghĩa là lượt này vừa đẩy lùi hẳn về Tầng 1."""
    import random

    ab = get_abnormality(bot, abnormality_id)
    if ab is None or not ab.breached or ab.breach_stage < BREACH_STAGE_MAIN_CHANNEL:
        return None
    valid_target = is_main_channel or (channel_id in ab.spread_channel_ids)
    if not valid_target:
        return None

    # 🪄 identity_sourced: id "vay mượn" dễ phản công hơn dị thường thật — CHỈ có ý
    # nghĩa ở nhánh roll % này (id_key rỗng/dữ liệu cũ); trường hợp bình thường
    # engage_uses_real_battle()=True nên kết quả do 1 trận Dungeon thật quyết định,
    # không đi qua đây.
    identity_bonus = IDENTITY_SOURCED_ENGAGE_BONUS if is_identity_sourced(ab) else 0.0
    chance = min(
        0.95,
        ENGAGE_BASE_SUCCESS_CHANCE + max(0, rank_level_gap) * ENGAGE_BONUS_PER_EXTRA_RANK + identity_bonus,
    )
    success = random.random() < chance
    back_to_room = False

    if success:
        if channel_id in ab.spread_channel_ids:
            ab.spread_channel_ids.remove(channel_id)
            if not ab.spread_channel_ids:
                ab.breach_stage = BREACH_STAGE_MAIN_CHANNEL
        elif is_main_channel and not ab.spread_channel_ids:
            # Chỉ dập được kênh chính khi KHÔNG còn kênh phụ nào — lớp ngoài phải sạch
            # trước (xem docstring).
            ab.breach_stage = BREACH_STAGE_ROOM
            back_to_room = True
        ab.stage_changed_at = datetime.datetime.utcnow().isoformat()

    return {"success": success, "new_stage": ab.breach_stage, "back_to_room": back_to_room}


# =================================================================
# ⚔️ ENGAGE BẰNG TRẬN DUNGEON THẬT — CHỈ áp dụng cho Dị Thường nguồn Đợt Tràn Ô Nhiễm
# (source_user_id=None, có id_key thật) — nối attempt_engage() với
# core/apoc_mobs.py::build_dungeon_enemies() + core/dungeon_battle.py::DungeonRun,
# ĐÚNG pattern core/apoc_idle.py::_auto_engage_random_victim() đã dùng cho /apoc_engage.
#
# Dị Thường nguồn "id tràn" của người chơi thật (source_user_id khác None) CỐ Ý KHÔNG
# áp dụng ở đây — World Corrosion Battle (engine bắt được nó lúc đầu) là 1 hệ PvP khác
# hẳn (cần HP/Sanity/party THẬT của nạn nhân), ghép vào Breach cần thiết kế riêng, chưa
# làm ở bản này — attempt_engage() (roll % tĩnh, phía trên) vẫn là đường xử lý DUY NHẤT
# cho case đó.
# =================================================================
def engage_uses_real_battle(ab: Abnormality) -> bool:
    """True nếu `/lcorp_engage` với Dị Thường này NÊN dựng 1 DungeonRun thật (đánh bằng
    /attack, /block, /skill... như 1 trận Dungeon/Apoc bình thường) thay vì roll %
    tĩnh của attempt_engage(). Xem khối giải thích ngay phía trên hàm này."""
    return ab.source_user_id is None and ab.id_key is not None


def abnormality_is_boss(ab: Abnormality) -> bool:
    """Suy `is_boss` (dùng để build ChannelMob/build_dungeon_enemies()) từ cờ
    `ab.apoc_is_boss` đã ĐÓNG DẤU tường minh lúc bắt qua capture_apoc_abnormality() —
    KHÔNG còn suy qua so sánh `tier` như trước, vì từ khi APOC_MOB_TIER_RANGE/
    APOC_BOSS_TIER_RANGE random CHỒNG LẤN nhau ở Teth/He, 1 quái thường có thể mang
    tier "teth" y hệt 1 Boss — so sánh tier không còn phân biệt được nữa (xem giải
    thích đầy đủ ở Abnormality.__init__()).

    Fallback CHỈ áp dụng cho hồ sơ CŨ đã lưu TRƯỚC bản cập nhật này (apoc_is_boss is
    None) — lúc đó tier vẫn còn CỐ ĐỊNH tuyệt đối ("zayin" = mob, "teth" = boss, không
    hề chồng lấn), nên heuristic cũ vẫn cho kết quả đúng 100% cho riêng dữ liệu cũ đó.

    CHỈ gọi hàm này khi engage_uses_real_battle(ab) đã trả True — với Dị Thường nguồn
    người chơi thật, `tier` mang ý nghĩa KHÁC (Zayin..Aleph theo Grade Fixer) và
    `apoc_is_boss` luôn None, gọi nhầm ở đó sẽ cho kết quả vô nghĩa."""
    if ab.apoc_is_boss is not None:
        return ab.apoc_is_boss
    return ab.tier == "teth"  # heuristic CŨ — chỉ còn đúng cho hồ sơ lưu trước bản cập nhật


def resolve_engage_battle_outcome(bot, abnormality_id: int, channel_id: int,
                                   is_main_channel: bool, success: bool) -> dict | None:
    """Áp state Breach y hệt NHÁNH THÀNH CÔNG/THẤT BẠI của attempt_engage() — nhưng
    KHÔNG tự roll %, `success` đã được QUYẾT ĐỊNH THẬT bởi kết quả 1 DungeonRun thật do
    Cog dựng lên (thắng trận = success=True, thua/surrender/bị AI ép xử thua =
    success=False). Gọi hàm này SAU KHI trận đã kết thúc hẳn (channel_id đã bị xoá khỏi
    bot.active_dungeons) — module này KHÔNG tự theo dõi vòng đời DungeonRun, đó là
    trách nhiệm của Cog (xem docstring engage_uses_real_battle() để biết vì sao tách
    riêng, và core/apoc_idle.py::_auto_engage_random_victim() để biết cách dựng trận).

    Cố tình LẶP LẠI logic áp state (thay vì gọi chéo attempt_engage()) để KHÔNG đụng
    vào hàm roll % đang chạy ổn định — 2 hàm phải LUÔN áp state giống hệt nhau cho cùng
    1 `success`, nếu sửa 1 bên (VD đổi quy tắc lớp ngoài-vào-trong) nhớ sửa luôn bên kia.

    Trả None nếu: abnormality không tồn tại/không Breach, đang ở Tầng 1, hoặc
    `channel_id` không nằm trong phạm vi đang bị lan — y hệt điều kiện của
    attempt_engage(). Trả về dict {"success", "new_stage", "back_to_room"} nếu hợp lệ."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None or not ab.breached or ab.breach_stage < BREACH_STAGE_MAIN_CHANNEL:
        return None
    valid_target = is_main_channel or (channel_id in ab.spread_channel_ids)
    if not valid_target:
        return None

    back_to_room = False

    if success:
        if channel_id in ab.spread_channel_ids:
            ab.spread_channel_ids.remove(channel_id)
            if not ab.spread_channel_ids:
                ab.breach_stage = BREACH_STAGE_MAIN_CHANNEL
        elif is_main_channel and not ab.spread_channel_ids:
            ab.breach_stage = BREACH_STAGE_ROOM
            back_to_room = True
        ab.stage_changed_at = datetime.datetime.utcnow().isoformat()

    return {"success": success, "new_stage": ab.breach_stage, "back_to_room": back_to_room}


def preview_pending_enke(ab: Abnormality, bot=None) -> int:
    """Xem trước lượng Enke SẼ thu được NẾU /lcorp_collect ngay bây giờ — KHÔNG mutate
    state (dùng cho /lcorp_list, /lcorp_info hiển thị), tính y hệt _tick() nhưng không
    ghi lại last_tick_at.

    `bot` optional (mặc định None, giữ tương thích ngược cho Cog cũ gọi
    `preview_pending_enke(ab)` không kèm bot) — truyền vào để con số xem trước tính
    ĐÚNG luôn cả bonus tốc độ Temperance + trần buffer Prudence (xem core/lcorp_employees.py),
    khớp chính xác với con số thật /lcorp_collect sẽ trả về. Thiếu `bot` -> vẫn tính
    được (fallback hệ số Temperance/Prudence trung tính = không nhân viên nào), chỉ là
    ước lượng hơi thấp hơn thực tế nếu ca có Temperance/Prudence cao. Preview này KHÔNG
    áp roll thành/bại Temperance của người thu hoạch — con số thật lúc /lcorp_collect
    vẫn có thể lệch đôi chút do yếu tố may rủi đó, không mô phỏng lại RNG trong preview."""
    prudence_bonus = 0.0
    temperance_mult = 1.0
    if bot is not None:
        prudence_bonus = lcorp_employees.prudence_buffer_bonus_hours(
            _worker_virtue_values(bot, ab, "prudence")
        )
        temperance_mult = lcorp_employees.temperance_work_speed_mult(
            _worker_virtue_values(bot, ab, "temperance")
        )
    elapsed_hours = _elapsed_hours_since(ab.last_tick_at, cap_hours=ENKE_MAX_BUFFER_HOURS + prudence_bonus)
    workers = _total_workers(ab)
    extra = 0.0
    if workers > 0:
        weighted_workers = _weighted_enke_workers(ab)
        rate = ENKE_PER_WORKER_PER_HOUR * weighted_workers * _tier_multiplier(ab.tier) * temperance_mult
        extra = rate * elapsed_hours
    return int(ab.pending_enke + extra)


def is_currently_assigned_anywhere(bot, user_id: int) -> bool:
    """True nếu `user_id` ĐANG đứng tên nhân viên (bất kỳ nhóm nào) của BẤT KỲ Dị
    Thường nào trong sổ L Corp — dùng để "backfill" hồ sơ 4 Đức Hạnh
    (core/lcorp_employees.py) cho những người đã `/lcorp_assign` TỪ TRƯỚC khi tính
    năng 4 Đức Hạnh tồn tại (hồ sơ của họ chưa từng được tạo, vì assign_worker() cũ
    không gọi get_employee_stats(), và _tick() chỉ lazy-tạo hồ sơ khi CÓ elapsed_hours
    > 0 xảy ra SAU thời điểm cập nhật — dị thường nào chưa có ai collect/suppress/
    assign lại kể từ đó thì tick mới đó chưa từng chạy). Xem cogs/lcorp_employee.py."""
    return any(
        user_id in members
        for ab in list_abnormalities(bot)
        for members in ab.workers.values()
    )


def assign_worker(bot, abnormality_id: int, work_type: str, user_id: int) -> tuple[bool, str, bool]:
    """Gán `user_id` làm nhân viên quản thúc cho 1 dị thường, ở ĐÚNG 1 nhóm Công Việc
    (`work_type` — 1 trong WORK_TYPES). Tự gỡ `user_id` khỏi nhóm KHÁC (nếu có) của
    CÙNG dị thường trước khi gán vào nhóm mới — 1 người chỉ đứng tên ĐÚNG 1 nhóm/1 dị
    thường tại 1 thời điểm (ASSUMPTION đơn giản hoá — game gốc cho phép đa nhiệm, bot
    giới hạn để tránh 1 người "ăn gian" đứng tên cả 4 nhóm cùng lúc).

    ⚠️ KHÔNG nhận việc được nếu Dị Thường ĐANG Breach — phải /lcorp_recapture trước.

    Trả về (ok: bool, reason: str, just_breached: bool) — `just_breached` LUÔN False ở
    đây (assign chỉ tăng nhân sự, không thể tự gây Breach) nhưng giữ cùng chữ ký 3 giá
    trị với unassign_worker() để tầng Cog xử lý đồng nhất, không cần if riêng theo hàm."""
    if work_type not in WORK_TYPES:
        return False, "Nhóm Công Việc không hợp lệ (chỉ nhận: " + ", ".join(WORK_TYPES) + ").", False
    ab = get_abnormality(bot, abnormality_id)
    if ab is None:
        return False, "Không tìm thấy dị thường này trong sổ L Corp.", False
    if ab.breached:
        return False, "🚨 Dị thường này ĐANG Vượt Ngục (Breach) — cần `/lcorp_recapture` trước khi giao việc.", False
    _tick(bot, ab)  # chốt sản lượng/stability theo tỉ lệ nhân viên CŨ trước khi đổi
    for members in ab.workers.values():
        if user_id in members:
            members.remove(user_id)
    ab.workers[work_type].append(user_id)
    # 📋 Tạo hồ sơ 4 Đức Hạnh NGAY LÚC NÀY (ở sàn STAT_MIN nếu là nhân viên hoàn toàn
    # mới) — KHÔNG đợi tới lần _tick() kế tiếp mới lazy-tạo (lúc đó cần elapsed_hours >
    # 0, tức phải có THỜI GIAN THẬT trôi qua sau khi gán). Thiếu dòng này, người vừa
    # /lcorp_assign xong gọi /lcorp_employee ngay sẽ bị báo nhầm "chưa từng được gán"
    # (is_employee() trả False) cho tới khi có 1 lần tick với elapsed_hours > 0 xảy ra.
    lcorp_employees.get_employee_stats(bot, user_id)
    return True, "", False


def unassign_worker(bot, abnormality_id: int, user_id: int) -> tuple[bool, bool]:
    """Gỡ `user_id` khỏi TOÀN BỘ nhóm Công Việc của 1 dị thường (nếu đang gán ở đâu đó)
    — CHO PHÉP cả lúc đang Breach (rút người khỏi 1 ca đang vượt ngục là hợp lý, không
    nên khoá).

    Trả về (removed: bool, just_breached: bool) — removed=True nếu thực sự có gỡ được;
    just_breached=True nếu chính việc RÚT NGƯỜI này làm _tick() phát hiện stability vừa
    chạm 0 (rút người cuối cùng đúng lúc thanh đang cạn) — Cog dùng để đăng cảnh báo."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None:
        return False, False
    just_breached = _tick(bot, ab)
    removed = False
    for members in ab.workers.values():
        if user_id in members:
            members.remove(user_id)
            removed = True
    return removed, just_breached


def collect_enkephalin(bot, abnormality_id: int, collector_id: int) -> dict | None:
    """Thu hoạch Enke đang chờ của 1 dị thường — CHỈ nhân viên ĐANG được gán (ở BẤT KỲ
    nhóm nào) của ĐÚNG dị thường đó mới thu hoạch được (không ai "hớt tay trên" công
    sức người khác). Cộng thẳng vào ví riêng "enkephalin" (core/economy.py) của
    `collector_id`, trích PE_BOX_RATIO vào PE-Box CHUNG của dị thường — đủ ngưỡng
    (_pe_box_threshold(), theo Cấp) thì tự "đúc" ngay (có thể đúc NHIỀU LẦN liên tiếp
    nếu 1 lượt thu hoạch dư hẳn nhiều ngưỡng), quy đổi thẳng ra Lunacy ("idea") cho
    ĐÚNG `collector_id`.

    Trả về None nếu dị thường không tồn tại hoặc `collector_id` KHÔNG phải nhân viên
    đang gán của nó. Trả về dict {"gained": int, "pe_box": int, "pe_box_threshold": int,
    "forge_count": int, "forge_reward": int} nếu hợp lệ (forge_count/forge_reward = 0
    nếu chưa đủ đúc lần nào)."""
    from core.economy import add_currency  # import trễ — theo quy ước tránh import vòng của module này

    ab = get_abnormality(bot, abnormality_id)
    if ab is None:
        return None
    if not any(collector_id in members for members in ab.workers.values()):
        return None
    if ab.breached:
        return {
            "gained": 0, "pe_box": ab.pe_box, "pe_box_threshold": _pe_box_threshold(ab.tier),
            "forge_count": 0, "forge_reward": 0, "breached": True, "forge_reward_multiplier": 1.0,
        }

    _tick(bot, ab)
    raw_gained = int(ab.pending_enke)
    ab.pending_enke -= raw_gained
    threshold = _pe_box_threshold(ab.tier)

    if raw_gained <= 0:
        return {
            "gained": 0, "pe_box": ab.pe_box, "pe_box_threshold": threshold,
            "forge_count": 0, "forge_reward": 0, "breached": False, "forge_reward_multiplier": 1.0,
        }

    # 🟩 Temperance CỦA ĐÚNG người thu hoạch (KHÔNG phải trung bình cả ca — "work
    # success rate" gốc gắn với người trực tiếp thực hiện) -> roll thành/bại, nhân
    # thêm vào lượng Enke thô vừa tick được. Xem lcorp_employees.temperance_success_roll().
    collector_temperance = lcorp_employees.virtue_level(bot, collector_id, "temperance")
    work_success, work_mult = lcorp_employees.temperance_success_roll(collector_temperance)
    gained = max(1, round(raw_gained * work_mult))

    ab.total_enke_generated += gained
    add_currency(bot, collector_id, "enkephalin", gained)
    ab.pe_box += int(gained * PE_BOX_RATIO)

    reward_per = _forge_reward(ab.tier)
    forge_count = 0
    while ab.pe_box >= threshold:
        ab.pe_box -= threshold
        forge_count += 1

    forge_reward = 0
    forge_reward_multiplier = 1.0
    if forge_count > 0:
        # 🧬 YÊU CẦU CHỈ SỐ — tính 1 LẦN cho CẢ LOẠT đúc trong lượt collect này (nhân
        # sự không đổi giữa chừng 1 lần gọi hàm), xem _forge_reward_multiplier().
        forge_reward_multiplier = _forge_reward_multiplier(bot, ab)
        forge_reward = int(forge_count * reward_per * forge_reward_multiplier)
    if forge_reward > 0:
        add_currency(bot, collector_id, "idea", forge_reward)

    return {
        "gained": gained, "pe_box": ab.pe_box, "pe_box_threshold": threshold,
        "forge_count": forge_count, "forge_reward": forge_reward, "breached": False,
        "forge_reward_multiplier": forge_reward_multiplier,  # 🧬 Cog dùng để hiện dòng
        # cảnh báo "⚠️ Chưa ai đủ chỉ số — phần thưởng đúc chỉ còn X%" khi < 1.0.
        "work_success": work_success,  # 🟩 True/False — Cog dùng để hiện dòng
        # "✅ Thao tác thành công (Temperance cao)" / "⚠️ Kết quả không như mong đợi"
        # ở embed /lcorp_collect, KHÔNG bắt buộc phải dùng nếu Cog chưa muốn hiển thị.
    }


def suppress_containment(bot, abnormality_id: int, user_id: int, rank_level_gap: int) -> dict | None:
    """`/lcorp_suppress` — 1 nhân viên ĐANG được gán (bất kỳ nhóm nào) của 1 Dị Thường
    CHƯA Breach chủ động roll đàn áp để hồi stability sớm, thay vì ngồi chờ tuyển thêm
    người. `rank_level_gap` = (Cấp hiện có của người gọi) - (Cấp tối thiểu yêu cầu cho
    Nhãn Quản Thúc của Dị Thường này) — Cog tự tính qua core/lcorp_ranks.py rồi truyền
    vào, module này KHÔNG tự tra Cấp (giữ đúng quy ước "pure Python, không phụ thuộc
    permission layer" của core/lcorp.py).

    Trả về None nếu Dị Thường không tồn tại, KHÔNG phải nhân viên đang gán của nó, hoặc
    ĐÃ đang Breach (dùng /lcorp_recapture thay). Ngược lại trả về dict:
        {"success": bool, "stability": float, "delta": float, "just_breached": bool}
    `just_breached` True nghĩa là ROLL THẤT BẠI mạnh tới mức tự đẩy stability chạm 0
    luôn (đàn áp sai cách phản tác dụng) — Cog dùng để đăng cảnh báo Breach ngay."""
    import random

    ab = get_abnormality(bot, abnormality_id)
    if ab is None or ab.breached:
        return None
    if not any(user_id in members for members in ab.workers.values()):
        return None

    _tick(bot, ab)  # chốt stability theo tình hình nhân sự HIỆN TẠI trước khi roll thêm
    if ab.breached:
        # _tick() vừa TỰ phát hiện Breach (VD do thiếu người dây dưa lâu ngày, đúng lúc
        # người này bấm suppress) — không roll gì thêm, để nguyên trạng thái vừa breach.
        # 😱 Panic — "repression" -> Justice -> Sabotage.
        panic = lcorp_employees.trigger_panic_event(bot, user_id, "repression")
        if panic:
            apply_panic_shock(ab, panic["shock_hours"])
        return {"success": False, "stability": ab.stability, "delta": 0.0,
                "just_breached": True, "panic": panic}

    # 🟨 Justice CỦA ĐÚNG người vừa /lcorp_suppress — mirror Attack/Movement Speed gốc
    # ("phản ứng nhanh" đàn áp hiệu quả hơn), CỘNG THÊM (không thay thế) bonus theo Cấp
    # đã có sẵn — 1 nhân viên Justice cao vẫn hưởng lợi dù chưa dư nhiều Cấp.
    justice_bonus = lcorp_employees.justice_suppress_bonus(
        lcorp_employees.virtue_level(bot, user_id, "justice")
    )
    # 🪄 identity_sourced: xem is_identity_sourced()/IDENTITY_SOURCED_SUPPRESS_BONUS —
    # id "vay mượn" dễ đàn áp hơn dị thường thật ở MỌI Cấp.
    identity_bonus = IDENTITY_SOURCED_SUPPRESS_BONUS if is_identity_sourced(ab) else 0.0
    chance = min(
        0.95,
        SUPPRESS_BASE_SUCCESS_CHANCE + max(0, rank_level_gap) * SUPPRESS_BONUS_PER_EXTRA_RANK
        + justice_bonus + identity_bonus,
    )
    success = random.random() < chance
    before = ab.stability
    if success:
        gain = random.randint(*SUPPRESS_SUCCESS_STABILITY_GAIN)
        ab.stability = min(STABILITY_MAX, ab.stability + gain)
    else:
        loss = random.randint(*SUPPRESS_FAIL_STABILITY_LOSS)
        ab.stability = max(0.0, ab.stability - loss)

    just_breached = False
    panic = None
    if ab.stability <= 0:
        ab.stability = 0.0
        _mark_breached(ab)
        just_breached = True
        # 😱 Panic — roll suppress vừa THẤT BẠI tới mức tự đẩy Breach — "repression" ->
        # Justice -> Sabotage, đây là case DUY NHẤT trong 4 work action mà chính hành
        # động của người gọi (không phải _tick() tình cờ) trực tiếp gây ra Breach.
        panic = lcorp_employees.trigger_panic_event(bot, user_id, "repression")
        if panic:
            apply_panic_shock(ab, panic["shock_hours"])

    return {
        "success": success, "stability": ab.stability, "delta": ab.stability - before,
        "just_breached": just_breached, "panic": panic,
    }


def _work_action_cooldown_remaining_seconds(ab: Abnormality, work_type: str) -> int:
    """Số giây còn lại trước khi hành động chủ động của `work_type` (feed/survey/bond)
    dùng lại được, 0 nếu đã sẵn sàng hoặc chưa từng dùng lần nào — mirror ĐÚNG
    captive_cooldown_remaining_seconds() nhưng tra theo dict per-nhóm."""
    ts = ab.work_action_cooldowns.get(work_type)
    if ts is None:
        return 0
    elapsed_seconds = _elapsed_hours_since_uncapped(ts) * 3600.0
    remaining = WORK_ACTION_COOLDOWN_MINUTES * 60 - elapsed_seconds
    return max(0, round(remaining))


def attempt_instinct_feed(bot, abnormality_id: int, user_id: int) -> dict | None:
    """`/lcorp_feed` — Instinct: "đáp ứng nhu cầu sinh học". CHỈ dùng được bởi nhân
    viên ĐANG đứng ĐÚNG nhóm Instinct của `ab` (khác /lcorp_suppress cho phép mọi
    nhóm). Cho ăn/uống NGAY, đổi lại 1 khoản Enke thưởng tức thời cộng THẲNG vào
    `pending_enke` (không qua PE-Box, giống hệt nguồn tích luỹ passive của _tick()) —
    KHÔNG đụng gì tới stability, vì đói/no không liên quan tới chuyện "vượt ngục".

    Trả về None nếu: Dị Thường không tồn tại, ĐÃ Breach, hoặc `user_id` không đứng
    nhóm Instinct. Ngược lại trả về dict:
        {"ready": bool, "just_breached": bool, "cooldown_seconds": int,
         "enke_bonus": int, "pending_enke": float}
    `ready=False` nghĩa là vẫn còn hồi chiêu (hoặc vừa Breach do _tick() phát hiện lúc
    gọi) — `enke_bonus`/`pending_enke` khi đó là 0/giá trị hiện tại, KHÔNG có gì cộng
    thêm."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None or ab.breached:
        return None
    if user_id not in ab.workers.get("instinct", []):
        return None

    _tick(bot, ab)  # chốt Enke/stability theo tình hình hiện tại trước khi thưởng thêm
    if ab.breached:
        # 😱 Panic — xem core/lcorp_employees.py::trigger_panic_event(). "instinct" ->
        # Fortitude -> Murder.
        panic = lcorp_employees.trigger_panic_event(bot, user_id, "instinct")
        if panic:
            apply_panic_shock(ab, panic["shock_hours"])
        return {"ready": False, "just_breached": True, "cooldown_seconds": 0,
                "enke_bonus": 0, "pending_enke": ab.pending_enke, "panic": panic}

    remaining = _work_action_cooldown_remaining_seconds(ab, "instinct")
    if remaining > 0:
        return {"ready": False, "just_breached": False, "cooldown_seconds": remaining,
                "enke_bonus": 0, "pending_enke": ab.pending_enke, "panic": None}

    lo, hi = INSTINCT_FEED_ENKE_BONUS_BY_TIER.get(ab.tier, INSTINCT_FEED_ENKE_BONUS_NO_TIER)
    bonus = random.randint(lo, hi)
    ab.pending_enke += bonus
    ab.work_action_cooldowns["instinct"] = datetime.datetime.utcnow().isoformat()
    return {"ready": True, "just_breached": False, "cooldown_seconds": 0,
            "enke_bonus": bonus, "pending_enke": ab.pending_enke, "panic": None}


def attempt_insight_survey(bot, abnormality_id: int, user_id: int) -> dict | None:
    """`/lcorp_survey` — Insight: "cải thiện môi trường sống của dị thể/buồng quản
    thúc". CHỈ dùng được bởi nhân viên ĐANG đứng ĐÚNG nhóm Insight. Khảo sát + tu sửa
    NGAY, hồi thẳng `stability` — LUÔN thành công (KHÔNG có nhánh thất bại/phản tác
    dụng như /lcorp_suppress, vì đây thuần là việc bảo trì môi trường, không phải đối
    đầu trực tiếp với dị thể).

    Trả về None nếu: Dị Thường không tồn tại, ĐÃ Breach, hoặc `user_id` không đứng
    nhóm Insight. Ngược lại trả về dict:
        {"ready": bool, "just_breached": bool, "cooldown_seconds": int,
         "stability": float, "delta": float}"""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None or ab.breached:
        return None
    if user_id not in ab.workers.get("insight", []):
        return None

    _tick(bot, ab)
    if ab.breached:
        # 😱 Panic — "insight" -> Prudence -> Suicide.
        panic = lcorp_employees.trigger_panic_event(bot, user_id, "insight")
        if panic:
            apply_panic_shock(ab, panic["shock_hours"])
        return {"ready": False, "just_breached": True, "cooldown_seconds": 0,
                "stability": ab.stability, "delta": 0.0, "panic": panic}

    remaining = _work_action_cooldown_remaining_seconds(ab, "insight")
    if remaining > 0:
        return {"ready": False, "just_breached": False, "cooldown_seconds": remaining,
                "stability": ab.stability, "delta": 0.0, "panic": None}

    gain = random.randint(*INSIGHT_SURVEY_STABILITY_GAIN)
    before = ab.stability
    ab.stability = min(STABILITY_MAX, ab.stability + gain)
    ab.work_action_cooldowns["insight"] = datetime.datetime.utcnow().isoformat()
    return {"ready": True, "just_breached": False, "cooldown_seconds": 0,
            "stability": ab.stability, "delta": ab.stability - before, "panic": None}


def attempt_attachment_bond(bot, abnormality_id: int, user_id: int) -> dict | None:
    """`/lcorp_bond` — Attachment: "giao tiếp với dị thể". CHỈ dùng được bởi nhân viên
    ĐANG đứng ĐÚNG nhóm Attachment. Gắn kết trực tiếp NGAY, hồi NHẸ `stability` (thấp
    hơn Insight/Repression thành công — đây là hiệu ứng PHỤ, không phải mục đích chính
    của gắn kết) + NẾU hồ sơ đang có nạn nhân thật bị Captive Lockup
    (`ab.captive_locked`), CŨNG đẩy nhanh `captive_resolve` của chính họ — 1 hành động
    tác động lên CẢ 2 phía cùng lúc (mirror ĐÚNG tinh thần "gắn kết là con đường 2
    chiều": vừa xoa dịu bản sao dị thường, vừa giúp nạn nhân thật gần thoát ngục hơn).
    Hồ sơ KHÔNG có nạn nhân thật (VD Quái/Boss Thoát Ra từ Đợt Tràn, source_user_id là
    None) hoặc nạn nhân ĐÃ thoát ngục từ trước -> chỉ có phần hồi stability, KHÔNG lỗi.

    Nếu chính lúc _tick()/tick_captive() phát hiện thanh captive_resolve VỪA đầy (nạn
    nhân thoát ngục đúng lúc này, kể cả không do hành động này) -> vẫn cộng phần
    stability bình thường, chỉ bỏ qua cộng thêm captive_resolve (đã đầy, không cộng
    dư) — báo `captive_escaped=True` để Cog tự thông báo thoát ngục.

    Trả về None nếu: Dị Thường không tồn tại, ĐÃ Breach, hoặc `user_id` không đứng
    nhóm Attachment. Ngược lại trả về dict:
        {"ready": bool, "just_breached": bool, "cooldown_seconds": int,
         "stability": float, "stability_delta": float,
         "captive_gain": int, "captive_resolve": float | None, "captive_escaped": bool}
    `captive_resolve`/`captive_gain` chỉ có ý nghĩa khi hồ sơ CÓ nạn nhân thật đang bị
    khoá lúc gọi hàm — None/0 nếu không áp dụng."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None or ab.breached:
        return None
    if user_id not in ab.workers.get("attachment", []):
        return None

    _tick(bot, ab)
    if ab.breached:
        # 😱 Panic — "attachment" -> Temperance -> Wander.
        panic = lcorp_employees.trigger_panic_event(bot, user_id, "attachment")
        if panic:
            apply_panic_shock(ab, panic["shock_hours"])
        return {"ready": False, "just_breached": True, "cooldown_seconds": 0,
                "stability": ab.stability, "stability_delta": 0.0,
                "captive_gain": 0, "captive_resolve": None, "captive_escaped": False,
                "panic": panic}

    remaining = _work_action_cooldown_remaining_seconds(ab, "attachment")
    if remaining > 0:
        return {"ready": False, "just_breached": False, "cooldown_seconds": remaining,
                "stability": ab.stability, "stability_delta": 0.0,
                "captive_gain": 0, "captive_resolve": None, "captive_escaped": False,
                "panic": None}

    # Chốt phần NỀN captive_resolve đã tích luỹ tới giờ TRƯỚC khi cộng thêm — tránh
    # cộng dư nếu thanh thật ra đã đầy từ trước (chưa ai tick), mirror attempt_break_free().
    captive_escaped = tick_captive(ab)

    stab_gain = random.randint(*ATTACHMENT_BOND_STABILITY_GAIN)
    before = ab.stability
    ab.stability = min(STABILITY_MAX, ab.stability + stab_gain)

    captive_gain = 0
    captive_resolve_now = None
    if ab.captive_locked and not captive_escaped:
        captive_gain = random.randint(*ATTACHMENT_BOND_CAPTIVE_RESOLVE_GAIN)
        ab.captive_resolve = min(CAPTIVE_RESOLVE_MAX, ab.captive_resolve + captive_gain)
        captive_resolve_now = ab.captive_resolve
        if ab.captive_resolve >= CAPTIVE_RESOLVE_MAX:
            ab.captive_locked = False
            captive_escaped = True

    ab.work_action_cooldowns["attachment"] = datetime.datetime.utcnow().isoformat()
    return {
        "ready": True, "just_breached": False, "cooldown_seconds": 0,
        "stability": ab.stability, "stability_delta": ab.stability - before,
        "captive_gain": captive_gain, "captive_resolve": captive_resolve_now,
        "captive_escaped": captive_escaped, "panic": None,
    }


def attempt_recapture(bot, abnormality_id: int, fixer_id: int | None) -> dict | None:
    """`/lcorp_recapture` — tái quản thúc 1 Dị Thường ĐANG Breach. KHÔNG có tỉ lệ thất
    bại (khác /lcorp_suppress) — việc gọi được hàm này coi như đã qua đủ điều kiện Cấp
    Bậc/Fixer ở tầng Cog rồi, ở đây chỉ còn là thao tác hành chính "đóng hồ sơ lại".
    Hồi stability về RECAPTURE_RESTORE_STABILITY (KHÔNG đầy 100%, mô phỏng "vết nứt cũ
    dễ tái phát" — phải assign/suppress tiếp bình thường sau đó mới lên lại 100%).

    Trả về None nếu Dị Thường không tồn tại hoặc KHÔNG đang Breach (không có gì để tái
    quản thúc). Ngược lại trả về dict {"stability": float}."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None or not ab.breached:
        return None
    ab.breached = False
    ab.breach_started_at = None
    # Đóng hồ sơ Breach hẳn -> dọn sạch toàn bộ dấu vết lan ra kênh (Cog tự lo phần dọn
    # dẹp Discord thật: đăng tin "đã khống chế" ở các kênh vừa gỡ khỏi danh sách này
    # TRƯỚC khi gọi hàm, vì gọi xong là mất thông tin đã lan tới đâu).
    ab.breach_stage = 0
    ab.stage_changed_at = None
    ab.spread_channel_ids = []
    # 🪄 identity_sourced: id "vay mượn" hồi cao hơn hẳn dị thường thật lúc tái quản
    # thúc — "vết nứt" cạn hơn, xem IDENTITY_SOURCED_RECAPTURE_RESTORE_BONUS.
    restore = RECAPTURE_RESTORE_STABILITY
    if is_identity_sourced(ab):
        restore += IDENTITY_SOURCED_RECAPTURE_RESTORE_BONUS
    ab.stability = min(STABILITY_MAX, restore)
    ab.last_tick_at = datetime.datetime.utcnow().isoformat()  # mốc mới, không tính dồn thời gian lúc Breach
    return {"stability": ab.stability}


def set_containment_thread(bot, abnormality_id: int, thread_id: int) -> None:
    """Ghi lại ID Thread Phòng Quản Thúc riêng của 1 hồ sơ — gọi từ
    cogs/lcorp.py::ensure_containment_thread() ngay sau khi tạo Thread thành công (hoặc
    tìm lại được Thread cũ còn sống). Không làm gì nếu abnormality_id không tồn tại."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is not None:
        ab.containment_thread_id = thread_id


# ---------------------------------------------------------------
# 🔒 Captive Lockup — logic thuần cho việc NHỐT/THOÁT của chính người chơi thật
# (source_user_id), tách biệt hoàn toàn khỏi stability/Breach của "ID tràn" phía trên.
# Enforcement Discord thật (chặn on_message/lệnh ngoài Thread) nằm ở
# cogs/lcorp_captive.py — module này chỉ tính toán trạng thái.
# ---------------------------------------------------------------
def is_user_locked(bot, user_id: int) -> Abnormality | None:
    """Trả về Abnormality mà `user_id` đang bị Captive Lockup (nếu có, đã tự
    tick_captive() để đảm bảo trạng thái mới nhất trước khi trả về — tránh trường hợp
    thanh đã đầy từ lâu nhưng chưa có ai gọi tick khiến enforcement vẫn chặn nhầm),
    hoặc None nếu KHÔNG bị nhốt (chưa từng bị bắt, đã thoát ngục, hoặc bị bắt bởi bản
    ghi cũ trước bản cập nhật này — an toàn mặc định, không hồi tố)."""
    for ab in list_abnormalities(bot):
        if ab.source_user_id == user_id and ab.captive_locked:
            tick_captive(ab)
            if ab.captive_locked:
                return ab
    return None


def _captive_passive_rate(tier: str | None) -> float:
    if tier is None:
        return CAPTIVE_PASSIVE_GAIN_PER_HOUR_NO_TIER
    return CAPTIVE_PASSIVE_GAIN_PER_HOUR_BY_TIER.get(tier, CAPTIVE_PASSIVE_GAIN_PER_HOUR_NO_TIER)


def tick_captive(ab: Abnormality) -> bool:
    """Cộng dồn `captive_resolve` theo thời gian ĐÃ TRÔI QUA kể từ last_captive_tick_at
    (lazy, y hệt cơ chế _tick() của stability/Enke — không cần task loop riêng để TÍNH,
    chỉ cần task loop nền ở cogs/lcorp_captive.py để PHÁT HIỆN + thông báo lúc đầy).
    Không làm gì nếu `ab` hiện KHÔNG bị khoá (đã thoát hoặc chưa từng bị nhốt).

    Trả về True nếu lần tick NÀY vừa làm thanh đầy (100%) -> tự mở khoá NGAY tại đây
    (captive_locked = False) — nơi gọi (is_user_locked(), captive_watch_loop() ở
    cogs/lcorp_captive.py, attempt_break_free() bên dưới) dùng giá trị True để biết cần
    thông báo "đã thoát ngục", KHÔNG tự ý gửi Discord message từ module thuần này."""
    if not ab.captive_locked:
        return False
    elapsed_hours = _elapsed_hours_since(ab.last_captive_tick_at)
    ab.captive_resolve = min(
        CAPTIVE_RESOLVE_MAX, ab.captive_resolve + _captive_passive_rate(ab.tier) * elapsed_hours
    )
    ab.last_captive_tick_at = datetime.datetime.utcnow().isoformat()
    if ab.captive_resolve >= CAPTIVE_RESOLVE_MAX:
        ab.captive_locked = False
        return True
    return False


def captive_cooldown_remaining_seconds(ab: Abnormality) -> int:
    """Số giây còn lại trước khi `/lcorp_break_free` dùng lại được, 0 nếu đã sẵn sàng
    hoặc chưa từng dùng lần nào."""
    if ab.captive_break_free_used_at is None:
        return 0
    used_at = datetime.datetime.fromisoformat(ab.captive_break_free_used_at)
    elapsed = (datetime.datetime.utcnow() - used_at).total_seconds()
    remaining = BREAK_FREE_COOLDOWN_MINUTES * 60 - elapsed
    return max(0, int(remaining))


def attempt_break_free(bot, abnormality_id: int, user_id: int) -> dict | None:
    """`/lcorp_break_free` — CHÍNH nạn nhân thật (`user_id` == `ab.source_user_id`)
    chủ động roll để tăng nhanh `captive_resolve`, thay vì chỉ ngồi chờ thanh NỀN tự
    tăng. LUÔN cộng ít nhất một chút dù roll thất bại (xem BREAK_FREE_FAIL_RESOLVE_GAIN)
    — đây là nạn nhân tự cứu mình, không phải nhân viên đàn áp có thể phản tác dụng như
    /lcorp_suppress.

    Trả về None nếu: Dị Thường không tồn tại, `user_id` không phải nạn nhân thật của hồ
    sơ này, hồ sơ hiện KHÔNG bị khoá (đã thoát/chưa từng nhốt), hoặc đang trong hồi
    chiêu (Cog tự gọi captive_cooldown_remaining_seconds() để báo còn bao lâu).
    Ngược lại trả về dict {"success": bool, "escaped": bool}."""
    ab = get_abnormality(bot, abnormality_id)
    if ab is None or ab.source_user_id != user_id or not ab.captive_locked:
        return None
    if captive_cooldown_remaining_seconds(ab) > 0:
        return None

    import random

    # Chốt phần NỀN đã tích luỹ tới giờ trước khi roll thêm — tránh trường hợp thanh
    # thật ra đã đầy từ trước (chưa ai tick) mà vẫn cho roll thêm 1 lần thừa.
    if tick_captive(ab):
        return {"success": True, "escaped": True}

    ab.captive_break_free_used_at = datetime.datetime.utcnow().isoformat()
    success = random.random() < BREAK_FREE_SUCCESS_CHANCE
    gain = random.randint(*(BREAK_FREE_SUCCESS_RESOLVE_GAIN if success else BREAK_FREE_FAIL_RESOLVE_GAIN))
    ab.captive_resolve = min(CAPTIVE_RESOLVE_MAX, ab.captive_resolve + gain)

    escaped = False
    if ab.captive_resolve >= CAPTIVE_RESOLVE_MAX:
        ab.captive_locked = False
        escaped = True

    return {"success": success, "escaped": escaped}


def captive_resolve_bar(ab: Abnormality, length: int = 10) -> str:
    """Thanh tiến trình Ý Chí Phản Kháng, VD '🟪🟪🟪🟪⬜⬜⬜⬜⬜⬜ 40%' — dùng ở
    `/lcorp_info`, `/lcorp_break_free`. Tự tick_captive() TRƯỚC khi vẽ để luôn hiện
    đúng % mới nhất, kể cả khi lâu rồi chưa ai chủ động gọi lệnh nào."""
    tick_captive(ab)
    pct = ab.captive_resolve / CAPTIVE_RESOLVE_MAX
    filled = round(pct * length)
    bar = "🟪" * filled + "⬜" * (length - filled)
    return f"{bar} {int(round(pct * 100))}%"


# ---------------------------------------------------------------
# Hiển thị
# ---------------------------------------------------------------
def stability_bar(ab: Abnormality, length: int = 10) -> str:
    """Thanh tiến trình dạng khối cho stability, VD '🟩🟩🟩🟩🟩🟩🟨⬜⬜⬜ 62%' — dùng ở
    `/lcorp_info`. Breach hiện riêng dòng cảnh báo cố định, không hiện thanh (đã về 0)."""
    if ab.breached:
        return f"{breach_stage_label(ab)} — cần `/lcorp_recapture` để tái quản thúc."
    pct = ab.stability / STABILITY_MAX
    filled = round(pct * length)
    if pct >= 0.6:
        block = "🟩"
    elif pct >= 0.3:
        block = "🟨"
    else:
        block = "🟥"
    bar = block * filled + "⬜" * (length - filled)
    return f"{bar} {int(round(pct * 100))}%"


def breach_stage_label(ab: Abnormality) -> str:
    """Dòng nhãn ngắn cho Tầng Breach hiện tại — dùng ở stability_bar()/
    abnormality_summary_line() và trực tiếp trong tin nhắn cảnh báo của Cog."""
    if not ab.breached:
        return ""
    if ab.breach_stage >= BREACH_STAGE_SPREAD:
        return f"☠️ **LAN RỘNG** — đã tràn sang {len(ab.spread_channel_ids)} kênh khác"
    if ab.breach_stage == BREACH_STAGE_MAIN_CHANNEL:
        return "🔴 **TRÀN KÊNH CHÍNH** — đã phá khỏi Phòng Quản Thúc"
    return "🚨 **VƯỢT NGỤC** — còn giam trong Phòng Quản Thúc"


def abnormality_summary_line(ab: Abnormality, viewer_has_clearance: bool = True) -> str:
    """1 dòng tóm tắt cho `/lcorp_list`. Nếu `viewer_has_clearance` là False (Cog tự
    tra qua core/lcorp_ranks.py::has_clearance() theo Cấp người gọi lệnh), trả về dòng
    HỒ SƠ MẬT thay vì lộ tên/chi tiết — KHÔNG lộ cả số ID thật (dùng `#???`) để tránh
    người xem đoán được `/lcorp_info <id>` của hồ sơ mật."""
    if not viewer_has_clearance:
        from core.lcorp_ranks import redacted_line, min_rank_for_containment
        return redacted_line(min_rank_for_containment(ab.containment))

    tier_str = tier_display(ab.tier)
    containment_str = containment_display(ab.containment)
    workers = _total_workers(ab)
    affinity_hint = (
        f" · ❤️ Thích {WORK_DISPLAY_NAMES.get(ab.preferred_work, '???')}" if ab.preferred_work else ""
    )
    status = breach_stage_label(ab) if ab.breached else f"⏳ {preview_pending_enke(ab)} EnkE chờ thu"
    return (
        f"`#{ab.abnormality_id}` **{ab.display_name}** — Cấp {tier_str} "
        f"(Nhãn {containment_str}) · 👷 {workers} nhân viên{affinity_hint} · {status}"
    )


def work_affinity_label(ab: Abnormality, work_type: str) -> str:
    """Nhãn ngắn kèm emoji cho 1 nhóm Công Việc, THEO ĐÚNG "khẩu vị" của `ab` — dùng ở
    worker_roster_text() bên dưới (hoặc trực tiếp trong Cog khi cần). Trả về "" (rỗng)
    nếu nhóm đó trung tính với dị thường này."""
    if ab.preferred_work is not None and work_type == ab.preferred_work:
        return f" ❤️ Ưa Thích (Enke x{WORK_AFFINITY_PREFERRED_MULT:g})"
    if ab.disliked_work is not None and work_type == ab.disliked_work:
        return f" 💢 Bị Ghét (Enke x{WORK_AFFINITY_DISLIKED_MULT:g}, hao thêm Stability)"
    return ""


def worker_roster_text(ab: Abnormality) -> str:
    """Danh sách nhân viên theo từng nhóm Công Việc, dùng cho `/lcorp_info` — mỗi dòng
    1 nhóm, liệt kê user_id (Cog tự resolve ra tên hiển thị Discord thật khi build
    embed, module này không import discord nên chỉ trả về id thô), kèm nhãn "khẩu vị"
    (work_affinity_label()) NGAY SAU tên nhóm nếu dị thường ưa thích/ghét đúng nhóm đó."""
    lines = []
    for wt in WORK_TYPES:
        members = ab.workers.get(wt, [])
        member_str = ", ".join(f"<@{uid}>" for uid in members) if members else "_(chưa có ai)_"
        affinity = work_affinity_label(ab, wt)
        lines.append(f"**{WORK_DISPLAY_NAMES[wt]}**{affinity} — {WORK_DESCRIPTIONS[wt]}\n　{member_str}")
    return "\n".join(lines)