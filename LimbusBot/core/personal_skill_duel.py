"""core/personal_skill_duel.py

Logic "Đấu Ma Pháp" (Personal Skill Duel) — 1 kiểu PvP MỚI, TÁCH HẲN khỏi PvP Identity
thường (`/fight`, core/battle.py): ở đây người chơi đánh nhau BẰNG CHÍNH BẢN THÂN
(KHÔNG `/equip` Id nào cả), dùng Kỹ Năng Cá Nhân (`/kynang`, data/personal_skills.py)
CỘNG 4 lệnh nền tảng attack/focus/block/evade — nhưng có 3 khác biệt CỐT LÕI so với
`/fight`:

    1. KHÔNG CÓ CLASH — không có khái niệm "2 bên cùng nhắm nhau, ai roll cao hơn ăn
       trọn". Đòn tấn công (attack/kynang) LUÔN thực thi thẳng vào mục tiêu, chỉ bị
       giảm/né bởi ĐÚNG 1 lượt Thế Thủ (block/evade) mục tiêu đã "gài" từ trước — xem
       _resolve_incoming() bên dưới.
    2. KHÔNG CÓ "HP trận đấu" riêng — đòn trúng trừ THẲNG vào Sinh Mệnh Tuần
       (Hardcore HP, core/economy.py) THẬT của mục tiêu, tính theo % TRẦN của đúng
       người đó (giống cách core/clinic.py đã làm, để người Level cao/trần lớn không
       bị đánh giá thấp hơn thực tế).
    3. `/kynang` (cast Kỹ Năng Cá Nhân) TỐN MANA THẬT — dùng lại NGUYÊN VẸN
       user_level.spend_mana()/get_mana() (module đó đã viết sẵn từ trước, ghi chú
       "Dành cho Ma Pháp sau này — CHƯA có nơi gọi" — ĐÂY chính là nơi gọi đầu tiên).
       Mỗi lần CAST (bất kể trúng/né, chỉ cần đủ Mana để thi triển) đều cộng EXP
       "Thông Thạo" (Skill Proficiency) RIÊNG cho ĐÚNG skill đó — thông thạo càng cao,
       Mana tốn ít hơn/sát thương cao hơn (xem PROF_* bên dưới).
    4. Cả 5 hành động public bên dưới (attack/focus/block/evade/kynang) ĐỀU tự cộng
       LUÔN XP Level CHUNG (core/user_level.py::add_personal_skill_xp(), field
       "level_xp" trong dict trả về) — CỘNG THÊM, KHÔNG thay thế EXP Thông Thạo riêng
       skill ở mục 3. `/kynang` roleplay THƯỜNG (cogs/personal_skills.py, NGOÀI 1 trận
       Đấu Ma Pháp) cũng cộng XP Level này qua category "roleplay" — Cog đó tự gọi
       `user_level.add_personal_skill_xp(bot, user_id, "roleplay")` sau khi build
       xong 2 embed flavor, module NÀY không có nơi gọi cho nhánh roleplay (module
       này chỉ lo Đấu Ma Pháp thật).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/action_slots.py,
core/hunger.py, core/clinic.py. Đây CHỈ LÀ LOGIC NỀN, giống hệt tinh thần
core/action_slots.py ("CHƯA wiring vào engine thật... Việc nối vào Cog là bước KẾ
TIẾP, CHƯA làm ở đây") — cogs/*.py (lệnh `/duel_challenge`, `/attack`, `/kynang`
riêng cho chế độ này...) sẽ gọi các hàm public bên dưới, module này không tự biết gì
về Discord/embed.

⚠️ CHỈ áp dụng cho Kỹ Năng có "water" trong elements (đúng yêu cầu ban đầu — "mấy skill hệ
thủy") — cast_skill() tự chặn skill khác hệ, xem lý do ở đó. Muốn mở rộng hệ khác:
chỉ cần sửa đúng điều kiện đó, KHÔNG cần đổi gì ở phần còn lại của module (toàn bộ
logic mana/proficiency/damage là TRUNG TÍNH, không gắn cứng theo "water").

===================================================================
🌊 PHÂN LOẠI SKILL THUỶ (classify_water_subtype) — MỚI:
===================================================================
data/personal_skills.py CHƯA có field riêng phân biệt "lối chơi" của từng Skill Thuỷ
(hồi phục/hỗ trợ/khống chế/vật lý/đóng băng) — suy trực tiếp từ 2 field có sẵn
"activation" + "effect" qua khớp từ khoá tiếng Việt, THỨ TỰ ƯU TIÊN CỐ ĐỊNH (kiểm tra
lần lượt, dừng ở nhánh khớp ĐẦU TIÊN):

    1. 💙 heal      — Hồi Sinh Mệnh Tuần cho CHÍNH người cast, KHÔNG đụng target.
    2. 🛡️ support   — KHÔNG gây sát thương, tự gài Né Tránh (Evade) cho chính mình.
    3. 🌊 flood     — Dame + bonus % CỐ ĐỊNH, XUYÊN Block (chỉ né được, không thủ được).
    4. 💥 physical  — Dame x1.15 + bonus xuyên Block (mạnh nhất trong nhóm gây sát thương).
    5. ❄️ freeze    — Dame x0.85 (yếu hơn) nhưng có FREEZE_DIRECT_CHANCE cơ hội Đóng
                       Băng mục tiêu NGAY, độc lập với cơ chế Ướt Sũng bên dưới.
    6. generic      — Fallback, dame thuần theo Tier, KHÔNG multiplier/bonus gì thêm,
                       tôn trọng Block/Evade bình thường (không xuyên).

⚠️ Heuristic khớp từ khoá — ĐÃ kiểm chứng thủ công với TOÀN BỘ 49 Skill "water" thật
đang có trong data/personal_skills.py (không suy đoán mù), nhưng vẫn có thể lệch với
1 số Skill có lối hành văn lạ/mới thêm sau này — KHÔNG BAO GIỜ crash (luôn rơi về
"generic" nếu không khớp gì), chỉ có thể lệch "cảm giác" lối chơi.

Đã cố tình sửa các lỗi từng phát hiện ở các bản trước (đã soát tay lại TOÀN BỘ 49 Skill
"water" thật mỗi lần sửa, không đoán mù — xem lịch sử conversation):
    - `_strip_false_positive_phrases()` loại cụm "chắc chắn" (tính từ, nghĩa "rất
      vững") ra khỏi text TRƯỚC khi so khớp — tránh khớp nhầm từ khoá "chắn" (nghĩa
      "lá chắn/phòng thủ") nằm lọt bên trong cụm đó (bug thật: khiến "[Thủy Ma Pháp,
      Vương cấp: Thuỷ Ngục]" — 1 skill giam cầm/dìm mục tiêu — bị xếp NHẦM vào
      "support" thay vì đúng ra phải là "flood").
    - Thêm "bắn"/"mũi tên" vào WATER_PHYSICAL_KEYWORDS — sửa case "[Thủy Ma Pháp:
      Băng Tiễn]" (Ice Arrow, "bắn về phía mục tiêu để gây sát thương cơ bản") từng
      rơi nhầm về "generic" (mất hẳn multiplier x1.15 + bonus xuyên Block đáng ra nó
      xứng đáng có).
    - 4 CỤM MỚI trong WATER_SUPPORT_KEYWORDS ("đi xuyên qua mà không gây sát thương",
      "phòng thủ tuyệt đối", "phản công", "giải trí"/"xao nhãng") — sửa 4 case rơi
      xuống "generic" dù lore phi chiến đấu rõ ràng ([Hóa Sương Mù], [Ngôi Nhà Băng
      Giá], [Hành Vân Lưu Thủy], [Điệu Nhảy của Muôn Thú]) — trước đó "generic" KHÔNG
      phải fallback trung tính, nó VẪN gây sát thương thật qua _resolve_incoming(),
      nên 4 Skill này từng tự dưng tấn công đối thủ dù văn bản mô tả không hề đánh.
    - "che tầm nhìn" (KHÔNG có "khuất") thêm riêng vào WATER_SUPPORT_KEYWORDS — sửa
      case [Bão Tuyết] ("che tầm nhìn", thiếu chữ "khuất" so với [Sương Mù]) từng
      trượt vì cụm cũ "che khuất tầm nhìn" đòi khớp NGUYÊN VĂN.
    - WATER_SUBTYPE_ORDER đổi thứ tự CHẠY THẬT: kiểm "freeze" TRƯỚC "physical" (xem
      ghi chú tại khai báo WATER_SUBTYPE_ORDER bên dưới) — sửa 2 Skill rồng băng
      ([Nhảy nào, Băng Song long đối], [Băng Long Quần]) từng mất FREEZE_DIRECT_CHANCE
      vì cùng lúc khớp cả từ khoá physical ("nghiền nát"/"va chạm") lẫn freeze
      ("đóng băng") trong cùng 1 câu, mà physical được check trước.

===================================================================
💧 ƯỚT SŨNG (Soaked) & ❄️ ĐÓNG BĂNG (Frozen) — MỚI:
===================================================================
Mỗi lần 1 đòn Thuỷ THUỘC NHÓM GÂY SÁT THƯƠNG (flood/physical/freeze/generic — KHÔNG
tính heal/support) TRÚNG ĐÍCH (không bị né sạch — Block vẫn tính là "trúng", chỉ giảm
sát thương chứ không huỷ đòn), mục tiêu CỘNG DỒN 1 stack Ướt Sũng (trần
SOAKED_MAX_STACKS). Mỗi stack ĐANG CÓ SẴN (tính TRƯỚC khi cộng thêm của đòn này) cộng
thêm SOAKED_DAMAGE_PER_STACK sát thương NHẬN VÀO cho đòn TỚI (áp dụng ở _resolve_incoming()
cho MỌI đòn tấn công trong trận, kể cả `/atk` tay không — không riêng gì Skill Thuỷ,
vì bản chất là "đang ướt sũng nên dễ bị tổn thương hơn nói chung"). Đạt ĐỦ trần
SOAKED_MAX_STACKS -> TỰ "vỡ" thành Đóng Băng NGAY (reset stack về 0, gắn cờ Đóng Băng).

❄️ Đóng Băng khoá ĐÚNG 1 lượt hành động TẤN CÔNG kế tiếp (attack/kynang, KHÔNG áp cho
block/evade/focus thuần phòng thủ) của mục tiêu — Cog PHẢI tự gọi consume_frozen()
NGAY ĐẦU mỗi lệnh tấn công, TRƯỚC khi cho hành động chạy (xem docstring hàm đó).

Có ĐÚNG 2 đường dẫn tới Đóng Băng, ĐỘC LẬP nhau (có thể trúng cả 2 cùng lúc, không
sao — is_frozen() chỉ là 1 cờ boolean, không cộng dồn "số lượt bị đóng băng"):
    1. Ướt Sũng đầy trần (mọi subtype gây sát thương đều góp phần được).
    2. Riêng subtype "freeze" CÒN CÓ THÊM FREEZE_DIRECT_CHANCE cơ hội Đóng Băng NGAY
       LẬP TỨC mỗi lần trúng đòn, KHÔNG cần đợi Ướt Sũng đầy trần.

clear_duel_transient_state() — Cog BẮT BUỘC gọi cho CẢ 2 bên ngay khi 1 trận Đấu Ma
Pháp kết thúc (KO/đầu hàng/hết giờ...) để dọn sạch MỌI trạng thái tạm thời (Block/Evade
đang gài, Tụ Lực đang gài, stack Ướt Sũng, cờ Đóng Băng) — tránh trạng thái của trận
VỪA XONG rò rỉ sang trận KẾ TIẾP với 1 đối thủ khác (VD A đang Ướt Sũng 3/5 lúc trận
với B kết thúc, KHÔNG được mang 3 stack đó sang trận tiếp theo với C).

===================================================================
STATE MỚI (persist qua core/storage.py — CẦN thêm các attribute dưới vào danh sách tự
nạp/lưu của storage.py khi wiring thật, giống TODO của core/user_level.py):
    - bot.player_skill_proficiency : dict[user_id, dict[skill_key, {"level","exp"}]]
    - bot.duel_defense_state       : dict[user_id, {"kind": "block"|"evade"}]
      (CHỈ tồn tại trong lúc đang đấu — KHÔNG cần persist qua restart, nhưng để dict
      rỗng vẫn an toàn nếu storage.py lỡ nạp/lưu nó).
    - bot.duel_focus_state         : dict[user_id, True]
      (cùng lý do với duel_defense_state — trạng thái tạm thời trong trận).
    - bot.duel_soaked_stacks       : dict[user_id, int]
      (MỚI — trạng thái tạm thời trong trận, xem khối "ƯỚT SŨNG" ở trên).
    - bot.duel_frozen_state        : dict[user_id, True]
      (MỚI — trạng thái tạm thời trong trận, xem khối "ĐÓNG BĂNG" ở trên).
    - bot.player_charm_state       : dict[victim_id, controller_id]
      (MỚI — xem khối "🌙 MÊ HOẶC (CHARM/CONTROL)" bên dưới. KHÔNG phải trạng thái tạm
      thời trong 1 trận — PHẢI persist qua core/storage.py, vì charm KHÔNG tự hết theo
      lượt/theo trận, có thể kéo dài xuyên nhiều phiên chơi cho tới khi bị phá.)
    - bot.player_charm_power_bonus : dict[victim_id, float]
      (MỚI — bonus "sức mê hoặc" đi kèm 1 lần Mê Hoặc, VD 0.25 từ Nguyệt Vu Nữ, xem
      apply_charm()/check_and_maybe_break_charm(). CHỈ có entry khi > 0. Sống/chết
      CÙNG lúc với player_charm_state (clear_charm() xoá cả 2) — PHẢI persist chung,
      không phải trạng thái tạm thời trong 1 trận.)

===================================================================
🌙 MÊ HOẶC (CHARM/CONTROL) — riêng cho Skill "Quyến Rũ" (CHARM_SKILL_KEY =
"moon_magic_charm", data/personal_skills.py). Đây là element "moon" ĐẦU TIÊN có hiệu
ứng THẬT (Mana/Thông Thạo) — nhưng CỐ Ý KHÔNG đi qua cast_skill()/classify_water_subtype()
ở trên (cơ chế hoàn toàn khác nước: không gây sát thương ngay lúc cast, mà gắn 1 trạng
thái điều khiển kéo dài) — dùng riêng cast_charm() + execute_charm_command() ở CUỐI file
này. 5 Skill "moon" khác (Quả Báo Nguyền, Chiêu Hồn Thuật, Quyến Rũ Cấm Thuật, Hoá Đá
Nhãn, Bài Hát Siren) VẪN CHƯA có hiệu ứng thật — CHỈ ĐÚNG "moon_magic_charm" (khớp
skill_key, KHÔNG khớp qua "element == moon" chung chung) được xử lý ở đây, tránh vô
tình mở hiệu ứng thật cho 5 Skill kia trước khi có bảng cân bằng riêng.

CHỐT CƠ CHẾ (theo yêu cầu người dùng, xem lịch sử conversation):
    1. Cast thành công (tốn Mana + cộng Thông Thạo giống hệt logic Tier chung) -> gắn
       `bot.player_charm_state[victim_id] = caster_id` cho 1 người (KHÔNG có danh hiệu
       🌙 Nguyệt Vu Nữ, cogs/personal_skills.py::is_nguyet_vu_nu()) hoặc NHIỀU người
       cùng lúc (CÓ danh hiệu — Cog tự xác định danh sách target hợp lệ truyền vào).
       KHÔNG gây sát thương gì ngay lúc này.
    2. Trạng thái Mê Hoặc KHÔNG tự hết theo lượt/theo trận — chỉ mất khi
       check_and_maybe_break_charm() phát hiện Thông Thạo CHARM_SKILL_KEY hiện tại của
       nạn nhân CAO HƠN của người điều khiển (so lại MỖI LẦN có người định ra lệnh,
       KHÔNG check định kỳ) — CHƯA có lệnh "giải" thủ công nào khác (theo yêu cầu,
       để dành làm sau).
    3. Người điều khiển ra lệnh KHÔNG qua slash/prefix command mà qua CHAT THƯỜNG (Cog
       tự bắt qua `on_message`, quét từ khoá) — module NÀY chỉ cung cấp
       execute_charm_command(bot, controller_id, victim_id, attack_target_id, rng) làm
       điểm gọi DUY NHẤT, KHÔNG tự biết gì về cú pháp câu chat/mention (đúng quy ước
       "PURE PYTHON, không import discord" — phần đọc discord.Message.mentions/quét từ
       khoá tiếng Việt là việc của Cog).
    4. ⚠️ BẢN CẬP NHẬT NÀY — đòn bị ép GIỜ ưu tiên "thi triển" ĐÚNG 1 Skill THẬT nạn
       nhân đang sở hữu, thay vì luôn luôn "quay vũ khí tự đánh" chay: Cog truyền vào
       `victim_skill_keys` (danh sách skill_key nạn nhân ĐANG SỞ HỮU — module này
       KHÔNG tự biết ai sở hữu skill gì, giữ đúng phạm vi thuần, giống hệt cách
       cast_skill() bắt Cog tự kiểm sở hữu TRƯỚC khi gọi). execute_charm_command() tự
       random chọn 1 skill HỢP LỆ trong đó (loại bỏ subtype "heal"/"support" nếu là
       Skill Thuỷ — ép nạn nhân "tự hồi máu/tự thủ" không có ý nghĩa tấn công), rồi
       tính sát thương THEO ĐÚNG Tier thật của Skill đó + (nếu là Skill Thuỷ) đúng
       subtype dame/bonus/pierce/Ướt Sũng/Đóng Băng — y hệt 1 lần cast_skill() thật,
       CHỈ khác là KHÔNG trừ Mana/không cộng Thông Thạo của nạn nhân (họ bị ép, không
       chủ động thi triển). Trả kèm "forced_skill_key"/"forced_skill_name"/
       "forced_skill_tier_display" để Cog build embed dạng "🌙 X ép Y thi triển
       <tên Skill>" giống UI cast_skill() thật, thay vì chỉ 1 dòng "tự đánh" chung
       chung.
    5. KHÔNG có `victim_skill_keys` hợp lệ nào (chưa sở hữu Skill nào, hoặc Cog không
       truyền) -> rơi về mức SÀN CỐ ĐỊNH TIER_CONFIG["so_cap"]["power"] (5%, KHÔNG còn
       random với 2% tay không như bản cũ — nạn nhân không có Ma Pháp thì mới thật sự
       "đánh tay không").
    6. CẢ 2 nhánh trên đều NHÂN THÊM CHARM_CONTROL_DAMAGE_BONUS_MULT ("mạnh hơn ban
       đầu" theo yêu cầu — GIẢ ĐỊNH, chỉnh trực tiếp hằng số này nếu cần đổi). KHÔNG
       giới hạn tần suất (không cooldown, có thể gọi liên tục qua nhiều tin nhắn chat
       khác nhau).
    7. "Tự sát" (attack_target_id=None) -> nạn nhân tự đánh CHÍNH MÌNH (tái dùng
       _resolve_incoming() với attacker_id == target_id == victim_id) — kể cả khi bị
       ép thi triển 1 Skill thật, mục tiêu vẫn có thể là chính nạn nhân.
===================================================================

🆕 BẢN CẬP NHẬT NÀY — wiring core/injury_status.py::injury_damage_multiplier()/
injury_evade_penalty() vào _resolve_incoming() (xem 2 điểm gọi mới trong hàm đó, có
đánh dấu 🩸 MỚI) — Chấn Động Não (chan_dong_nao, data/injury_status.py) giờ có tác
dụng THẬT trong Đấu Ma Pháp: làm người mang nó đánh yếu hơn (áp cho attacker_id) VÀ
né kém hơn (áp cho target_id, cộng dồn với debuff Sinh Mệnh Tuần thấp của
core/vitals_warning.py). Mọi phần còn lại của file GIỮ NGUYÊN 100% không đổi.
"""
import math
import random
import time

from core import economy
from core import vitals_warning  # 🩸 debuff thể trạng (Sinh Mệnh Tuần thấp -> khó né hơn)
from core import user_level
from core import injury_status  # 🩸 Tình Trạng Thương Tổn DOT — CHỈ áp cho Đấu Ma Pháp
from data.injury_status import get_skill_injury
# 🎒 Trang Bị — AN TOÀN import ở top-level (KHÔNG gây vòng lặp): core/equipment.py chỉ
# import core.inventory + core.goll + data/*, KHÔNG import ngược module này (nó đọc
# thẳng `bot.player_skill_proficiency` cho Thông Thạo Ma Pháp thay vì gọi hàm ở đây).
from core import equipment as eq
from data.personal_skills import PERSONAL_SKILLS, has_element
from core import world_chronicle as _chronicle  # 📜 Biên Niên Sử — ghi vụ "hạ gục" trong Đấu Ma Pháp


def _note_duel_kill(bot, killer_id: int, victim_id: int, hp_before: int, hp_after: int) -> None:
    """📜 Ghi Biên Niên Sử khi `killer_id` VỪA đưa `victim_id` từ còn máu -> 0 (chỉ đúng lần chuyển
    sang 0, người đã chết sẵn bị đánh thêm thì không ghi lại). Bỏ qua tự sát/tự hại (killer == victim).
    Không bao giờ làm hỏng trận đấu: mọi lỗi đều nuốt."""
    if killer_id == victim_id or hp_before <= 0 or hp_after > 0:
        return
    def _name(uid: int) -> str:
        getter = getattr(bot, "get_user", None)
        u = getter(uid) if callable(getter) else None
        return str(getattr(u, "display_name", None) or getattr(u, "name", None) or uid)
    try:
        _chronicle.record_duel_kill(bot, killer_id, victim_id, name_of=_name)
    except Exception:
        pass

# =================================================================
# 🎚️ TIER CỦA SKILL — data/personal_skills.py TỪ BẢN NÀY đã ghi field "tier" TƯỜNG
# MINH cho ĐỦ 127/127 entry (soát thủ công theo quy mô/uy lực thật của activation+
# effect, KHÔNG chỉ dò từ khoá — xem docstring đầu data/personal_skills.py để biết lý
# do đổi + vài quyết định đáng chú ý không suy được thuần từ chữ trong "name").
#
# ⚠️ LỊCH SỬ — TRƯỚC bản này, get_skill_tier() (khi đó tên là infer_skill_tier()) tự
# ĐOÁN bậc bằng cách quét cụm từ ("vương cấp", "cấp vương"...) trong "name"/
# "activation"/"effect" — cách này đã sai NHIỀU LẦN: (1) bản đầu chỉ khớp 1 thứ tự từ
# "<bậc> cấp", bỏ sót thứ tự ngược "cấp <bậc>" khiến 4 skill lọt nhầm về Sơ Cấp; (2)
# sau đó phát hiện thêm case khớp NHẦM cụm không liên quan tới tier của chính nó (VD
# "spirit_magic_seal" chứa chữ "Tinh Linh thượng cấp" mô tả THỨ NÓ CHẶN, không phải sức
# mạnh bản thân nó) — quét từ khoá máy móc không phân biệt được ngữ cảnh này, phải đọc
# thủ công. Giữ lại TIER_KEYWORDS/DEFAULT_TIER bên dưới CHỈ để làm lưới an toàn cho 1
# skill MỚI lỡ quên gắn "tier" (xem get_skill_tier()), KHÔNG còn là đường suy tier
# chính cho 127 skill hiện có nữa.
#
# THỨ TỰ 8 BẬC: Sơ Cấp -> Trung Cấp -> Siêu Cấp -> Thượng/Cao Cấp -> Vương Cấp ->
# Thánh Cấp -> Bán Thần Cấp -> Thần Cấp.
# =================================================================
TIER_KEYWORDS: list[tuple[str, str]] = [
    ("bán thần cấp", "ban_than_cap"),
    ("cấp bán thần", "ban_than_cap"),
    ("thần cấp", "than_cap"),
    ("cấp thần", "than_cap"),
    ("thánh cấp", "thanh_cap"),
    ("cấp thánh", "thanh_cap"),
    ("vương cấp", "vuong_cap"),
    ("cấp vương", "vuong_cap"),
    ("thượng cấp", "cao_cap"),
    ("cao cấp", "cao_cap"),
    ("cấp cao", "cao_cap"),
    ("siêu cấp", "sieu_cap"),
    ("cấp siêu", "sieu_cap"),
    ("trung cấp", "trung_cap"),
    ("cấp trung", "trung_cap"),
    ("sơ cấp", "so_cap"),
    ("cấp sơ", "so_cap"),
]
DEFAULT_TIER = "so_cap"

# mana_cost/power/exp GIẢ ĐỊNH cân bằng (chưa test thật) — chỉnh trực tiếp ở đây nếu
# thấy quá mạnh/yếu, KHÔNG cần sửa gì ở cast_skill()/_resolve_incoming() bên dưới.
# "power" = % TRẦN Sinh Mệnh Tuần của MỤC TIÊU bị trừ nếu trúng ĐỦ 100% (chưa roll
# biến thiên/chưa bị Block/Evade) — mirror đúng cách core/clinic.py tính theo % trần
# thay vì số HP tuyệt đối, để người Level cao (trần lớn hơn) không bị đánh giá lệch.
# ⚠️ THỨ TỰ HIỂN THỊ đúng theo bậc mới: so_cap(1) -> trung_cap(2) -> sieu_cap(3) ->
# cao_cap/"Thượng Cấp"(4) -> vuong_cap(5) -> thanh_cap(6) -> ban_than_cap(7) ->
# than_cap(8) — dict Python giữ thứ tự insertion nên liệt kê ĐÚNG thứ tự này.
TIER_CONFIG: dict[str, dict] = {
    "so_cap":       {"display": "Sơ Cấp",        "mana_cost": 8,   "power": 0.05, "exp": 6},
    "trung_cap":    {"display": "Trung Cấp",     "mana_cost": 15,  "power": 0.08, "exp": 10},
    "sieu_cap":     {"display": "Siêu Cấp",      "mana_cost": 22,  "power": 0.11, "exp": 14},
    "cao_cap":      {"display": "Thượng/Cao Cấp","mana_cost": 32,  "power": 0.15, "exp": 20},
    "vuong_cap":    {"display": "Vương Cấp",     "mana_cost": 45,  "power": 0.20, "exp": 28},
    "thanh_cap":    {"display": "Thánh Cấp",     "mana_cost": 60,  "power": 0.26, "exp": 38},
    "ban_than_cap": {"display": "Bán Thần Cấp",  "mana_cost": 80,  "power": 0.33, "exp": 50},
    "than_cap":     {"display": "Thần Cấp",      "mana_cost": 110, "power": 0.42, "exp": 70},
}


def _infer_skill_tier_fallback(skill_data: dict) -> str:
    """LƯỚI AN TOÀN CŨ — quét từ khoá trong "name"/"activation"/"effect", CHỈ còn dùng
    khi `skill_data` lỡ THIẾU hẳn field "tier" (không nên xảy ra với data hợp lệ từ
    bản này trở đi). KHÔNG dùng hàm này làm nguồn tier chính — xem get_skill_tier()."""
    text = f"{skill_data.get('name', '')} {skill_data.get('activation', '')} {skill_data.get('effect', '')}".lower()
    for phrase, tier in TIER_KEYWORDS:
        if phrase in text:
            return tier
    return DEFAULT_TIER


def get_skill_tier(skill_data: dict) -> str:
    """NGUỒN DUY NHẤT để lấy tier của 1 Skill — đọc THẲNG field "tier" đã ghi tường
    minh trong data/personal_skills.py (xem docstring đầu file đó). Chỉ rơi về
    _infer_skill_tier_fallback() (đoán qua từ khoá, KÉM CHÍNH XÁC HƠN — xem lịch sử ở
    khối TIER_KEYWORDS phía trên) nếu `skill_data` lỡ thiếu field "tier" hẳn, để không
    crash 1 skill mới ai đó quên gắn field, nhưng đây LUÔN là dấu hiệu thiếu sót data
    cần bổ sung, không phải hành vi mong muốn lâu dài."""
    tier = skill_data.get("tier")
    if tier in TIER_CONFIG:
        return tier
    return _infer_skill_tier_fallback(skill_data)


def tier_config(tier_key: str) -> dict:
    return TIER_CONFIG.get(tier_key, TIER_CONFIG[DEFAULT_TIER])


# =================================================================
# 🌊 PHÂN LOẠI SKILL THUỶ (classify_water_subtype) — xem khối docstring đầu file để
# biết đầy đủ 6 subtype + thứ tự ưu tiên. Toàn bộ danh sách từ khoá dưới đây đã được
# kiểm chứng thủ công (không suy đoán mù) với ĐỦ 49 Skill "water" thật hiện có trong
# data/personal_skills.py — xem lịch sử conversation để biết case cụ thể đã soát.
# =================================================================
WATER_SUBTYPE_ORDER = ["heal", "support", "flood", "freeze", "physical"]
# ⚠️ "freeze" CỐ Ý được kiểm TRƯỚC "physical" (khác thứ tự liệt kê ở docstring đầu
# file — docstring liệt kê theo độ ưu tiên GAMEPLAY để đọc cho dễ hiểu, KHÔNG phải thứ
# tự chạy thật). 2 Skill rồng băng ([Nhảy nào, Băng Song long đối], [Băng Long Quần])
# đều mang CẢ từ khoá "nghiền nát"/"va chạm" (physical) LẪN "đóng băng" (freeze) trong
# cùng 1 câu effect — nếu check physical trước, chúng mất hẳn FREEZE_DIRECT_CHANCE dù
# tên/nội dung Skill nhấn mạnh đóng băng rõ ràng hơn. Check freeze trước đảm bảo 2 case
# này giữ đúng mechanic, đã verify KHÔNG làm lệch bất kỳ Skill physical/freeze thật nào
# khác trong 49 Skill nước hiện có (soát tay toàn bộ, xem lịch sử conversation).

# Cụm từ CỐ Ý loại bỏ khỏi text TRƯỚC khi so khớp bất kỳ từ khoá nào — hiện chỉ có
# "chắc chắn" (tính từ, nghĩa "rất vững/kiên cố") hay bị khớp NHẦM vào từ khoá "chắn"
# (nghĩa "lá chắn/phòng thủ") vì là 1 chuỗi con nằm lọt bên trong. Thêm cụm mới vào
# đây nếu phát hiện case khớp nhầm tương tự trong tương lai — KHÔNG cần sửa gì thêm ở
# classify_water_subtype().
FALSE_POSITIVE_PHRASES: list[str] = ["chắc chắn"]

WATER_HEAL_KEYWORDS: list[str] = ["chữa", "hồi phục", "phục hồi"]

WATER_SUPPORT_KEYWORDS: list[str] = [
    "che khuất tầm nhìn",   # VD [Sương Mù] — che mắt để ẩn nấp/tẩu thoát, KHÔNG gây sát thương.
    "che tầm nhìn",          # ⚠️ MỚI — VD [Bão Tuyết] ("che tầm nhìn", THIẾU chữ "khuất"
                              # so với [Sương Mù]) từng trượt do cụm cũ đòi khớp NGUYÊN
                              # VĂN "che khuất tầm nhìn" — bản chất 2 Skill giống nhau
                              # (che tầm nhìn để gây rối/ẩn nấp), nên gộp chung support.
    "ẩn nấp",
    "tẩu thoát",
    "hô hấp",                # VD [Thuỷ Tức] — hỗ trợ thở dưới nước, thuần tiện ích.
    "tốc độ di chuyển",      # VD [Thuỷ Lưu Tiễn] — buff tốc độ né/chạy, không đánh.
    "di chuyển tự do",       # VD [Thủy Diện Bộ Hành] — đi trên mặt nước, tiện ích.
    "trên mặt nước",
    "chắn",                  # "màng chắn"/"lá chắn" — VD [Tường Băng], [Băng Kết Giới].
                              # ⚠️ Cụm "chắc chắn" đã bị loại bỏ khỏi text từ bước
                              # FALSE_POSITIVE_PHRASES ở trên TRƯỚC khi chạy tới đây,
                              # nên KHÔNG còn khớp nhầm case [Thuỷ Ngục] (giam
                              # cầm/dìm mục tiêu, không hề mang ý phòng thủ) nữa.
    # ⚠️ 4 CỤM MỚI — sửa 4 case từng lọt xuống "generic" (vẫn gây sát thương thật) dù
    # lore rõ ràng phi chiến đấu/thuần phòng thủ né tránh — xem lịch sử conversation:
    "đi xuyên qua mà không gây sát thương",  # [Hóa Sương Mù] — bất tử tạm thời/né hoàn toàn.
    "phòng thủ tuyệt đối",                    # [Ngôi Nhà Băng Giá] — khiên chắn cho đồng đội.
    "phản công",                              # [Hành Vân Lưu Thủy] — bộ pháp né/phản đòn.
    "giải trí",                               # [Điệu Nhảy của Muôn Thú] — "dùng để giải
    "xao nhãng",                              # trí, làm xao nhãng..." — ghi rõ phi chiến đấu.
]

WATER_FLOOD_KEYWORDS: list[str] = [
    "giam cầm", "giam giữ", "nhấn chìm", "dìm", "cuốn", "bong bóng nước",
    "áp suất nước", "áp lực nước",
]

WATER_PHYSICAL_KEYWORDS: list[str] = [
    "chém", "đâm", "lưỡi kiếm", "lưỡi dao", "móng vuốt", "chặt", "giáo", "kiếm",
    "bắn", "mũi tên",   # ⚠️ MỚI — sửa case [Băng Tiễn] (Ice Arrow) từng rơi nhầm
                         # về "generic" vì thiếu 2 từ khoá này, xem docstring đầu file.
    "nghiền nát", "ép nát", "va chạm",
]

WATER_FREEZE_KEYWORDS: list[str] = [
    "đóng băng", "tê cóng", "phong toả", "phong tỏa", "đông cứng",
]

WATER_SUBTYPE_KEYWORDS: dict[str, list[str]] = {
    "heal": WATER_HEAL_KEYWORDS,
    "support": WATER_SUPPORT_KEYWORDS,
    "flood": WATER_FLOOD_KEYWORDS,
    "physical": WATER_PHYSICAL_KEYWORDS,
    "freeze": WATER_FREEZE_KEYWORDS,
}

# Tham số riêng cho từng subtype GÂY SÁT THƯƠNG (heal/support không có mặt ở đây, xử
# lý qua 2 hàm riêng _resolve_heal()/_resolve_support() — xem bên dưới):
#   - "dmg_mult"      : hệ số nhân vào base_percent (đã tính theo Tier + Thông Thạo).
#   - "bonus_percent" : % TRẦN CỐ ĐỊNH cộng thẳng thêm (không nhân, không phụ thuộc
#                       Tier/Thông Thạo) — mô phỏng "sức mạnh nguyên tố Thuỷ thuần".
#   - "pierce_block"  : True = Block của mục tiêu KHÔNG có tác dụng (chỉ Evade mới né
#                       được) — đúng tinh thần "flood/physical dồn thẳng, khó đỡ".
#   - "freeze_direct_chance" : cơ hội Đóng Băng NGAY khi trúng đòn, ĐỘC LẬP với cơ chế
#                       Ướt Sũng — CHỈ subtype "freeze" có giá trị > 0.
WATER_SUBTYPE_DAMAGE_PARAMS: dict[str, dict] = {
    "flood":    {"dmg_mult": 1.0,  "bonus_percent": 0.05, "pierce_block": True,  "freeze_direct_chance": 0.0},
    "physical": {"dmg_mult": 1.15, "bonus_percent": 0.05, "pierce_block": True,  "freeze_direct_chance": 0.0},
    "freeze":   {"dmg_mult": 0.85, "bonus_percent": 0.0,  "pierce_block": False, "freeze_direct_chance": 0.35},
    "generic":  {"dmg_mult": 1.0,  "bonus_percent": 0.0,  "pierce_block": False, "freeze_direct_chance": 0.0},
}


def _strip_false_positive_phrases(text: str) -> str:
    for phrase in FALSE_POSITIVE_PHRASES:
        text = text.replace(phrase, "")
    return text


def classify_water_subtype(skill_data: dict) -> str:
    """Suy 1 trong 6 subtype ("heal"|"support"|"flood"|"physical"|"freeze"|"generic")
    từ "activation" + "effect" của `skill_data` — xem khối docstring đầu file để biết
    đầy đủ ý nghĩa từng subtype + thứ tự ưu tiên. KHÔNG phân biệt hoa/thường, KHÔNG
    cần `has_element(skill_data, "water")` (nơi gọi — cast_skill() — tự kiểm tra điều
    kiện đó TRƯỚC khi gọi hàm này, hàm này chỉ lo phân loại thuần, không tự chặn gì)."""
    text = f"{skill_data.get('activation', '')} {skill_data.get('effect', '')}".lower()
    text = _strip_false_positive_phrases(text)
    for subtype in WATER_SUBTYPE_ORDER:
        if any(kw in text for kw in WATER_SUBTYPE_KEYWORDS[subtype]):
            return subtype
    return "generic"


# =================================================================
# 📈 THÔNG THẠO (Skill Proficiency) — RIÊNG cho từng (user_id, skill_key), TÁCH HẲN
# core/user_level.py (Level đó là của USER nói chung, cái này là "tay nghề" với ĐÚNG 1
# skill cụ thể). Công thức XP tuyến tính đơn giản, GIẢ ĐỊNH cân bằng — mirror tinh
# thần xp_to_next() của user_level.py nhưng hằng số nhỏ hơn nhiều (lên cấp nhanh hơn
# Level user, vì đây chỉ là 1 kỹ năng chứ không phải sức mạnh tổng).
# =================================================================
PROF_XP_BASE = 20
PROF_XP_STEP = 8
PROF_LEVEL_CAP = 50

PROF_DAMAGE_BONUS_PER_LEVEL = 0.02    # +2% sát thương/Level Thông Thạo, KHÔNG trần
                                        # riêng (trần TỰ NHIÊN ở mức Level 50 = +98%).
PROF_MANA_DISCOUNT_PER_LEVEL = 0.01   # -1% Mana tốn/Level Thông Thạo.
PROF_MANA_DISCOUNT_CAP = 0.4          # kẹp tối đa giảm 40% Mana dù Thông Thạo cao tới đâu
                                        # (Level 50 lẽ ra -49%, kẹp lại còn -40%).


def _prof_xp_to_next(level: int) -> int:
    return PROF_XP_BASE + max(0, level - 1) * PROF_XP_STEP


def _get_prof_raw(bot, user_id: int, skill_key: str) -> dict:
    if not hasattr(bot, "player_skill_proficiency"):
        bot.player_skill_proficiency = {}
    per_user = bot.player_skill_proficiency.setdefault(user_id, {})
    if skill_key not in per_user:
        per_user[skill_key] = {"level": 1, "exp": 0}
    return per_user[skill_key]


def get_proficiency(bot, user_id: int, skill_key: str) -> dict:
    """{"level": int, "exp": int} — KHỞI TẠO Level 1/0 EXP nếu đây là lần đầu user
    dùng đúng skill_key này (chưa từng cast qua cast_skill())."""
    return dict(_get_prof_raw(bot, user_id, skill_key))


def add_proficiency_exp(bot, user_id: int, skill_key: str, amount: int) -> dict:
    """Cộng EXP Thông Thạo cho ĐÚNG 1 skill, tự lên Level (có thể lên NHIỀU Level 1
    lần nếu dư EXP), kẹp trần PROF_LEVEL_CAP. Trả về {"level","leveled_up",
    "levels_gained","exp"} — cùng hình dạng user_level.add_xp() để nơi gọi (Cog) dùng
    quen tay."""
    state = _get_prof_raw(bot, user_id, skill_key)
    if amount <= 0:
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "exp": state["exp"]}

    state["exp"] += amount
    levels_gained = 0
    while state["level"] < PROF_LEVEL_CAP and state["exp"] >= _prof_xp_to_next(state["level"]):
        state["exp"] -= _prof_xp_to_next(state["level"])
        state["level"] += 1
        levels_gained += 1
    if state["level"] >= PROF_LEVEL_CAP:
        state["exp"] = 0

    return {
        "level": state["level"],
        "leveled_up": levels_gained > 0,
        "levels_gained": levels_gained,
        "exp": state["exp"],
    }


def proficiency_damage_multiplier(level: int) -> float:
    """Hệ số nhân sát thương theo Thông Thạo — 1.0 ở Level 1 (trung tính)."""
    return 1.0 + max(0, level - 1) * PROF_DAMAGE_BONUS_PER_LEVEL


def proficiency_mana_discount(level: int) -> float:
    """% giảm Mana tốn theo Thông Thạo — 0.0 ở Level 1, kẹp PROF_MANA_DISCOUNT_CAP."""
    return min(PROF_MANA_DISCOUNT_CAP, max(0, level - 1) * PROF_MANA_DISCOUNT_PER_LEVEL)


# =================================================================
# 🛡️ THẾ THỦ (Block/Evade) + 🎯 TỤ LỰC (Focus) — trạng thái TẠM THỜI (không cần
# persist qua restart, nhưng để nạp/lưu vẫn an toàn vì chỉ là dict rỗng lúc khởi
# động). "Gài" 1 lần thủ/tụ lực sẽ GHI ĐÈ (không cộng dồn) nếu gọi lại nhiều lần liên
# tiếp trước khi bị tiêu thụ bởi 1 đòn tấn công thật.
# =================================================================
BLOCK_DAMAGE_REDUCTION = 0.5   # Block: giảm 50% sát thương của ĐÚNG 1 đòn tới kế tiếp.
EVADE_DODGE_CHANCE = 0.5       # Evade: 50% cơ hội né HOÀN TOÀN đòn tới kế tiếp (né hụt
                                # thì vẫn ăn nguyên, KHÔNG có giảm nhẹ như Block).
FOCUS_DAMAGE_BONUS = 0.5       # Focus: +50% sát thương cho ĐÒN TẤN CÔNG (attack HOẶC
                                # kynang) KẾ TIẾP của chính mình.


def arm_block(bot, user_id: int) -> None:
    if not hasattr(bot, "duel_defense_state"):
        bot.duel_defense_state = {}
    bot.duel_defense_state[user_id] = {"kind": "block"}


def arm_evade(bot, user_id: int) -> None:
    if not hasattr(bot, "duel_defense_state"):
        bot.duel_defense_state = {}
    bot.duel_defense_state[user_id] = {"kind": "evade"}


def peek_defense(bot, user_id: int) -> dict | None:
    """CHỈ ĐỌC (không tiêu thụ) — dùng để hiển thị "bạn đang gài Block/Evade" ở
    /kynang hoặc lệnh xem trạng thái, KHÔNG dùng trong luồng resolve sát thương thật
    (dùng consume_defense() cho luồng đó)."""
    return getattr(bot, "duel_defense_state", {}).get(user_id)


def consume_defense(bot, user_id: int) -> dict | None:
    """Lấy VÀ XOÁ thế thủ đang gài của `user_id` — None nếu không có gì gài sẵn. Gọi
    ĐÚNG 1 LẦN mỗi khi có 1 đòn tấn công thật nhắm vào `user_id` (xem
    _resolve_incoming()) — 1 lượt thủ chỉ chặn/né ĐÚNG 1 đòn, dù đòn đó có thật sự
    trúng hay bị né hụt cũng KHÔNG "giữ lại" cho đòn kế tiếp."""
    return getattr(bot, "duel_defense_state", {}).pop(user_id, None)


def arm_focus(bot, user_id: int) -> None:
    if not hasattr(bot, "duel_focus_state"):
        bot.duel_focus_state = {}
    bot.duel_focus_state[user_id] = True


def consume_focus(bot, user_id: int) -> bool:
    """Lấy VÀ XOÁ cờ Tụ Lực đang gài — True nếu vừa tiêu thụ (đòn kế tiếp được +50%
    dmg), False nếu không có gì gài sẵn."""
    return getattr(bot, "duel_focus_state", {}).pop(user_id, False)


# =================================================================
# 💧 ƯỚT SŨNG (Soaked) & ❄️ ĐÓNG BĂNG (Frozen) — xem khối docstring đầu file để biết
# đầy đủ cơ chế. Cả 2 đều là trạng thái TẠM THỜI (không cần persist qua restart, dict
# rỗng lúc khởi động vẫn an toàn nếu storage.py lỡ nạp/lưu).
# =================================================================
SOAKED_MAX_STACKS = 5           # đầy trần -> tự "vỡ" thành Đóng Băng, reset stack về 0.
SOAKED_DAMAGE_PER_STACK = 0.06  # +6% sát thương NHẬN VÀO cho đòn tới, mỗi stack ĐANG CÓ.
FREEZE_DIRECT_CHANCE = WATER_SUBTYPE_DAMAGE_PARAMS["freeze"]["freeze_direct_chance"]


def _get_soaked_raw(bot) -> dict:
    if not hasattr(bot, "duel_soaked_stacks"):
        bot.duel_soaked_stacks = {}
    return bot.duel_soaked_stacks


def get_soaked_stacks(bot, user_id: int) -> int:
    """CHỈ ĐỌC — số stack Ướt Sũng hiện có của `user_id`, 0 nếu chưa từng bị dính."""
    return _get_soaked_raw(bot).get(user_id, 0)


def _add_soaked_stack(bot, target_id: int, count: int = 1) -> tuple[int, bool]:
    """Cộng thêm `count` stack Ướt Sũng cho `target_id` (mặc định 1, special_effect
    "bonus_soaked_stack" truyền count = 1 + value để cộng THÊM stack ngoài mức chuẩn)
    — gọi ĐÚNG 1 LẦN mỗi khi 1 đòn Thuỷ gây sát thương TRÚNG (không bị né sạch) mục
    tiêu, xem _resolve_incoming()/cast_skill(). Đạt ĐỦ SOAKED_MAX_STACKS -> TỰ "vỡ":
    reset stack về 0 VÀ gắn cờ Đóng Băng ngay (set_frozen()), BẤT KỂ `count` truyền
    vào dư bao nhiêu (không cộng dư qua vòng kế).

    Trả về (stack_hiện_có_SAU_khi_cộng — LUÔN 0 nếu vừa vỡ, "vừa_vỡ_thành_Đóng_Băng": bool)."""
    raw = _get_soaked_raw(bot)
    new_stacks = min(SOAKED_MAX_STACKS, raw.get(target_id, 0) + max(1, count))
    if new_stacks >= SOAKED_MAX_STACKS:
        raw.pop(target_id, None)
        set_frozen(bot, target_id)
        return 0, True
    raw[target_id] = new_stacks
    return new_stacks, False


def add_soaked_stack(bot, target_id: int, count: int = 1) -> tuple[int, bool]:
    """Wrapper CÔNG KHAI của `_add_soaked_stack()` — public hoá cho core/babel_tower.py
    (đòn Thuỷ của quái/người trong Babel Tower cũng cần áp được Ướt Sũng đúng công thức
    thật, không tự chế lại logic riêng). Hành vi Y HỆT bản private, xem docstring đó."""
    return _add_soaked_stack(bot, target_id, count)


def _get_frozen_raw(bot) -> dict:
    if not hasattr(bot, "duel_frozen_state"):
        bot.duel_frozen_state = {}
    return bot.duel_frozen_state


def set_frozen(bot, user_id: int) -> None:
    """Gắn cờ Đóng Băng cho `user_id` — khoá ĐÚNG 1 lượt hành động TẤN CÔNG kế tiếp
    của họ (Cog tự enforce qua consume_frozen(), module này chỉ lưu cờ)."""
    _get_frozen_raw(bot)[user_id] = True


def is_frozen(bot, user_id: int) -> bool:
    """CHỈ ĐỌC (không tiêu thụ) — dùng để hiển thị trạng thái (VD `/status`), KHÔNG
    dùng trong luồng chặn hành động thật (dùng consume_frozen() cho luồng đó)."""
    return _get_frozen_raw(bot).get(user_id, False)


def consume_frozen(bot, user_id: int) -> bool:
    """Lấy VÀ XOÁ cờ Đóng Băng của `user_id` — Cog BẮT BUỘC gọi hàm này NGAY ĐẦU mỗi
    lệnh tấn công (`/atk`, `/kynangdau`), TRƯỚC KHI cho hành động chạy thật:

        if duel.consume_frozen(bot, ctx.author.id):
            await ctx.send("❄️ Bạn đang bị Đóng Băng, mất lượt này!")
            return  # KHÔNG trừ Mana nếu là kynangdau, KHÔNG resolve đòn gì cả.

    Trả về True nếu VỪA tiêu thụ (nghĩa là lượt này bị mất, cờ đã xoá — lượt SAU sẽ
    hành động bình thường), False nếu không có gì để tiêu thụ (không bị đóng băng)."""
    return _get_frozen_raw(bot).pop(user_id, False)


def clear_duel_transient_state(bot, user_id: int) -> None:
    """[Cog gọi khi kết thúc 1 trận Đấu Ma Pháp] Xoá SẠCH mọi trạng thái tạm thời của
    `user_id`: Thế Thủ (Block/Evade) đang gài, Tụ Lực đang gài, stack Ướt Sũng, cờ
    Đóng Băng, cùng TOÀN BỘ trạng thái MỚI ở khối "⚙️ CƠ CHẾ MỚI" bên dưới (DoT/Choáng/
    Mù/Giam Cầm/Khiên/Né Tuyệt Đối/Phản Đòn/Buff Đòn Kế/Golem) — BẮT BUỘC gọi cho CẢ 2
    bên ngay khi end_duel() (KO/đầu hàng/hết giờ), tránh trạng thái của trận VỪA XONG
    rò rỉ sang trận KẾ TIẾP với đối thủ khác."""
    getattr(bot, "duel_defense_state", {}).pop(user_id, None)
    getattr(bot, "duel_focus_state", {}).pop(user_id, None)
    getattr(bot, "duel_soaked_stacks", {}).pop(user_id, None)
    getattr(bot, "duel_frozen_state", {}).pop(user_id, None)
    getattr(bot, "duel_dot_state", {}).pop(user_id, None)
    getattr(bot, "duel_stun_state", {}).pop(user_id, None)
    getattr(bot, "duel_prison_state", {}).pop(user_id, None)
    getattr(bot, "duel_blind_state", {}).pop(user_id, None)
    getattr(bot, "duel_shield_state", {}).pop(user_id, None)
    getattr(bot, "duel_guaranteed_evade_state", {}).pop(user_id, None)
    getattr(bot, "duel_counter_state", {}).pop(user_id, None)
    getattr(bot, "duel_counter_freeze_state", {}).pop(user_id, None)
    getattr(bot, "duel_bonus_next_attack", {}).pop(user_id, None)
    getattr(bot, "player_golem_state", {}).pop(user_id, None)


def _equipped_sword_class(bot, user_id: int) -> str | None:
    item = eq.get_weapon(eq._equipped_raw(bot, user_id).get("weapon") or "")
    return item["class_key"] if item else None


def _arm_school_counter(bot, user_id: int, action: str) -> float:
    """🌊 Thế phản NỀN của Thủy Thần Lưu — chạy trên mọi loại kiếm đã học Thủy Thần khi Đánh Thường/Thủ Thế/Né Tránh
    (action: 'attack'|'block'|'evade'). Trả về giá trị đã gài (0.0 nếu không áp). Không ghi đè thế phản mạnh hơn."""
    class_key = _equipped_sword_class(bot, user_id)
    if not class_key:
        return 0.0
    try:
        from core import sword_path as _sp
        value = _sp.school_basic_counter(bot, user_id, class_key, action)
    except Exception:
        return 0.0
    if value <= 0:
        return 0.0
    if value > getattr(bot, "duel_counter_state", {}).get(user_id, 0.0):
        arm_counter(bot, user_id, value)
    return value


def record_duel_outcome(bot, winner_id: int, loser_id: int, ko: bool = False) -> dict:
    """[Cog gọi khi 1 trận Đấu Ma Pháp PvP THẬT kết thúc bằng KO/đầu hàng có kẻ thắng — TRƯỚC
    clear_duel_transient_state()]. KHÔNG gọi cho hoà/hết giờ không phân thắng bại, Ma Nộm hay quái Tháp.
    ko=True CHỈ khi thắng bằng KO thật (đầu hàng không tính). Ghi 1 trận thắng người Siêu Cấp + Quang Tốc Trảm cho đường đặc cách kiểu Eris (core/sword_path.py::
    record_duel_win — chống farm: chỉ tính đối thủ KHÁC NHAU, đối thủ phải thật sự có QTT).
    Trả {"recorded","promoted","class_key","promotion_path"}; nếu promoted -> Cog lưu state và gửi khung phong
    (data/sword_train_story.py, promoted_now=True, promotion_path="duel_champion")."""
    from core import sword_path as swp   # import trễ chống vòng
    if winner_id == loser_id:
        return {"recorded": False, "promoted": False, "class_key": None, "promotion_path": None}
    return swp.record_duel_win(bot, winner_id, loser_id,
                               _equipped_sword_class(bot, winner_id), _equipped_sword_class(bot, loser_id), ko=ko)


# =================================================================
# ⚙️ CƠ CHẾ MỚI (Bước 2/3 — engine cho field target_mode/dmg_base/special_effects mà
# data/personal_skills.py giờ đã gắn cho ĐỦ 49 Skill Thuỷ, xem docstring đầu file).
# TOÀN BỘ trạng thái dưới đây là TẠM THỜI trong 1 trận (giống duel_defense_state) —
# clear_duel_transient_state() ở trên đã dọn sạch, KHÔNG cần persist qua restart.
#
# Mỗi khối bên dưới theo ĐÚNG 1 pattern "arm_x() / consume_x() / peek_x()" đã có sẵn ở
# Thế Thủ/Tụ Lực/Đóng Băng phía trên — Cog gọi consume_x() ĐÚNG 1 LẦN đúng thời điểm
# ghi trong docstring từng hàm, KHÔNG tự ý gọi lặp lại nhiều lần cho 1 sự kiện.
# =================================================================

# --- 🥶 CHOÁNG (Stun) — khoá TOÀN BỘ hành động (attack/kynang/block/evade/focus),
# MẠNH HƠN Đóng Băng (vốn chỉ khoá đòn tấn công) — dùng cho stun_action. ---
def arm_stun(bot, user_id: int, turns: int = 1) -> None:
    if not hasattr(bot, "duel_stun_state"):
        bot.duel_stun_state = {}
    bot.duel_stun_state[user_id] = max(turns, bot.duel_stun_state.get(user_id, 0))


def is_stunned(bot, user_id: int) -> bool:
    return getattr(bot, "duel_stun_state", {}).get(user_id, 0) > 0


def consume_stun(bot, user_id: int) -> bool:
    """Cog gọi ĐẦU MỌI lệnh hành động (attack/kynang/block/evade/focus) — TRƯỚC CẢ
    consume_frozen() — nếu trả True thì huỷ hành động NGAY (mất lượt, KHÔNG trừ Mana),
    tự trừ 1 lượt Choáng còn lại."""
    state = getattr(bot, "duel_stun_state", {})
    left = state.get(user_id, 0)
    if left <= 0:
        return False
    left -= 1
    if left <= 0:
        state.pop(user_id, None)
    else:
        state[user_id] = left
    return True


# --- ⛓️ GIAM CẦM (Prison Lock) — khoá `!move` N lượt, thuần lưu trạng thái, Cog tự
# quyết định cách chặn di chuyển (module này không biết gì về field_position). ---
def arm_prison(bot, user_id: int, turns: int = 1) -> None:
    if not hasattr(bot, "duel_prison_state"):
        bot.duel_prison_state = {}
    bot.duel_prison_state[user_id] = max(turns, bot.duel_prison_state.get(user_id, 0))


def is_prisoned(bot, user_id: int) -> bool:
    return getattr(bot, "duel_prison_state", {}).get(user_id, 0) > 0


def consume_prison_turn(bot, user_id: int) -> bool:
    """Cog gọi mỗi khi `user_id` ĐANG bị Giam Cầm cố thử `!move` — trả True (và tự trừ
    1 lượt) nếu vẫn còn bị khoá, False nếu không (hoặc vừa hết)."""
    state = getattr(bot, "duel_prison_state", {})
    left = state.get(user_id, 0)
    if left <= 0:
        return False
    left -= 1
    if left <= 0:
        state.pop(user_id, None)
    else:
        state[user_id] = left
    return True


# --- 🌫️ MÙ (Blind Debuff) — giảm % cơ hội Né Tránh của mục tiêu cho ĐÚNG 1 lần
# defense Evade TIẾP THEO của họ (tiêu thụ 1 LẦN, giống Thế Thủ). ---
def arm_blind(bot, user_id: int, value: float) -> None:
    if not hasattr(bot, "duel_blind_state"):
        bot.duel_blind_state = {}
    bot.duel_blind_state[user_id] = value


def consume_blind(bot, user_id: int) -> float:
    return getattr(bot, "duel_blind_state", {}).pop(user_id, 0.0)


# --- 🛡️ KHIÊN (Shield) — hấp thụ 1 lượng Sinh Mệnh Tuần TUYỆT ĐỐI (tính SẴN từ %
# trần lúc gắn, KHÔNG đổi theo trần sau đó) TRƯỚC khi trừ vào HP thật, cộng dồn nếu
# gắn nhiều lần liên tiếp (self_shield/ally_shield/team_shield đều dùng chung). ---
def grant_shield(bot, user_id: int, percent_of_cap: float) -> float:
    """Cộng thêm 1 lượng Khiên = `percent_of_cap` * trần HIỆN TẠI của `user_id` — trả
    về TỔNG lượng Khiên đang có SAU khi cộng."""
    if not hasattr(bot, "duel_shield_state"):
        bot.duel_shield_state = {}
    cap = economy.hardcore_hp_cap(bot, user_id)
    amount = percent_of_cap * cap
    new_total = getattr(bot, "duel_shield_state", {}).get(user_id, 0.0) + amount
    bot.duel_shield_state[user_id] = new_total
    return new_total


def get_shield(bot, user_id: int) -> int:
    return round(getattr(bot, "duel_shield_state", {}).get(user_id, 0.0))


def _consume_shield_amount(bot, user_id: int, incoming: float) -> tuple[float, int]:
    """Trừ Khiên của `user_id` TRƯỚC khi đòn `incoming` (HP thật) lọt xuống. Trả về
    (dame_còn_lại_sau_khi_Khiên_hấp_thụ, lượng_Khiên_đã_hấp_thụ) — KHÔNG tự động xoá
    key khỏi dict khi về 0 (an toàn, get_shield() vẫn đọc đúng 0)."""
    state = getattr(bot, "duel_shield_state", {})
    have = state.get(user_id, 0.0)
    if have <= 0 or incoming <= 0:
        return incoming, 0
    absorbed = min(have, incoming)
    state[user_id] = have - absorbed
    return incoming - absorbed, round(absorbed)


def consume_shield_amount(bot, user_id: int, incoming: float) -> tuple[float, int]:
    """Wrapper CÔNG KHAI của `_consume_shield_amount()` — public hoá cho
    core/babel_tower.py (xem docstring đầu file đó, mục 'Việc CẦN LÀM TIẾP' #1), để
    Khiên của người chơi hấp thụ đòn quái Babel qua ĐÚNG 1 nguồn logic thật, thay vì
    core/babel_tower.py tự đọc/ghi thẳng `bot.duel_shield_state` (đã làm tạm trước bản
    này). Hành vi Y HỆT bản private, xem docstring đó."""
    return _consume_shield_amount(bot, user_id, incoming)


# --- 🌀 NÉ TUYỆT ĐỐI (Guaranteed Evade) — né SẠCH 100% đòn tới kế tiếp, bất kể
# `ignore_evade`/`pierce_block` của đòn đó (mist_form_undine — "đi xuyên qua mà
# không gây sát thương", tuyệt đối hơn cả Evade thường). ---
def arm_guaranteed_evade(bot, user_id: int) -> None:
    if not hasattr(bot, "duel_guaranteed_evade_state"):
        bot.duel_guaranteed_evade_state = {}
    bot.duel_guaranteed_evade_state[user_id] = True


def consume_guaranteed_evade(bot, user_id: int) -> bool:
    return getattr(bot, "duel_guaranteed_evade_state", {}).pop(user_id, False)


# --- 🔁 PHẢN ĐÒN (Counter Attack) — lần TỚI bị trúng đòn thật (damage > 0 sau mọi
# giảm trừ), phản lại `value` * dame_vừa_nhận thẳng vào kẻ tấn công (KHÔNG cho attacker
# cơ hội thủ/né — phản đòn xuyên thẳng, tiêu thụ 1 LẦN). ---
def arm_counter(bot, user_id: int, value: float) -> None:
    if not hasattr(bot, "duel_counter_state"):
        bot.duel_counter_state = {}
    bot.duel_counter_state[user_id] = value


def consume_counter(bot, user_id: int) -> float:
    return getattr(bot, "duel_counter_state", {}).pop(user_id, 0.0)


def clear_counter(bot, user_id: int) -> None:
    """Xoá thế phản đang gài của `user_id` (không trả giá trị). Dùng khi rời/dọn xong 1 lượt leo Tháp để thế phản
    gài ở Tháp không bị mang sang trận Đấu Ma Pháp kế tiếp."""
    getattr(bot, "duel_counter_state", {}).pop(user_id, None)


def arm_counter_stance(bot, caster_id: int, value: float) -> float:
    """🌊 Gài thế phản kiểu counter_stance (Thủy Thần Lưu): nhân hệ số lưu phái (core/sword_path.py::
    school_counter_multiplier), kẹp s3.COUNTER_VALUE_MAX, KHÔNG ghi đè thế phản đang gài mạnh hơn.
    Dùng chung cho PvP (_apply_damage_special_effects) và Tháp (core/weapon_skills.py). Trả về giá trị đã gài."""
    if value <= 0:
        return 0.0
    try:
        from core import sword_path as _sword_path
        from data import sword_path_stage3 as _s3
        _mult = _sword_path.school_counter_multiplier(bot, caster_id)
        if _mult > 1.0:
            value = min(_s3.COUNTER_VALUE_MAX, value * _mult)
    except Exception:
        pass   # lỗi gì cũng giữ nguyên giá trị gốc.
    current = getattr(bot, "duel_counter_state", {}).get(caster_id, 0.0)
    arm_counter(bot, caster_id, max(current, value))
    return value


# --- ❄️🔁 PHẢN ĐÓNG BĂNG (Counter Freeze) — đi kèm Khiên Đội (team_shield) — mỗi lần
# Khiên hấp thụ được ÍT NHẤT 1 điểm dame cho `user_id`, có `chance` Đóng Băng NGAY kẻ
# vừa tấn công. ---
def arm_counter_freeze(bot, user_id: int, chance: float) -> None:
    if not hasattr(bot, "duel_counter_freeze_state"):
        bot.duel_counter_freeze_state = {}
    bot.duel_counter_freeze_state[user_id] = chance


def get_counter_freeze_chance(bot, user_id: int) -> float:
    return getattr(bot, "duel_counter_freeze_state", {}).get(user_id, 0.0)


# --- ⚡ BUFF ĐÒN KẾ TIẾP (self_buff_next_attack) — giống Tụ Lực nhưng % TUỲ SKILL
# (VD Băng Kiếm +40%), tiêu thụ 1 LẦN, CỘNG DỒN riêng với Focus (2 nguồn buff độc lập,
# đều bị tiêu ở lần đánh kế tiếp, xem _resolve_incoming()). ---
def arm_bonus_next_attack(bot, user_id: int, value: float) -> None:
    if not hasattr(bot, "duel_bonus_next_attack"):
        bot.duel_bonus_next_attack = {}
    bot.duel_bonus_next_attack[user_id] = value


def consume_bonus_next_attack(bot, user_id: int) -> float:
    return getattr(bot, "duel_bonus_next_attack", {}).pop(user_id, 0.0)


# --- ☠️ DOT (Bão Tuyết/Ice Age...) — tick ĐẦU áp NGAY lúc cast (qua _resolve_incoming
# bình thường, nơi gọi cast_skill() tự lo), N-1 tick CÒN LẠI dồn vào đây, tự trừ vào
# lượt hành động KẾ TIẾP của CHÍNH nạn nhân (Cog gọi consume_dot_ticks() y hệt cách
# consume_frozen() đang hoạt động — KHÔNG né/thủ được, không cần task loop nền). Nhiều
# nguồn DOT khác nhau CỘNG DỒN thành nhiều entry độc lập trong list (không gộp). ---
def add_dot(bot, target_id: int, ticks_left: int, tick_amount: int, source_name: str) -> None:
    if ticks_left <= 0 or tick_amount <= 0:
        return
    if not hasattr(bot, "duel_dot_state"):
        bot.duel_dot_state = {}
    bot.duel_dot_state.setdefault(target_id, []).append(
        {"ticks_left": ticks_left, "tick_amount": tick_amount, "source": source_name}
    )


def has_pending_dot(bot, user_id: int) -> bool:
    return bool(getattr(bot, "duel_dot_state", {}).get(user_id))


def consume_dot_ticks(bot, user_id: int) -> list[dict]:
    """Cog gọi NGAY ĐẦU mỗi lệnh hành động của CHÍNH `user_id` (cùng chỗ gọi
    consume_frozen()/consume_stun(), TRƯỚC khi cho hành động chạy — nhưng KHÔNG huỷ
    hành động, chỉ trừ máu xong rồi cho chạy tiếp bình thường) — áp ĐÚNG 1 tick của
    MỌI entry DOT đang treo trên `user_id` cùng lúc, trừ thẳng Sinh Mệnh Tuần (không
    qua Block/Evade/Khiên/Golem — DOT xuyên thẳng), tự dọn entry nào vừa hết
    `ticks_left`. Trả về list [{"amount", "source", "hp_after"}] (rỗng nếu không có
    DOT nào đang treo) để Cog build 1 dòng log riêng trước khi hiển thị kết quả hành
    động chính."""
    state = getattr(bot, "duel_dot_state", {})
    entries = state.get(user_id)
    if not entries:
        return []
    applied = []
    remaining = []
    for entry in entries:
        amount = entry["tick_amount"]
        if amount > 0:
            economy.admin_remove_hardcore_hp(bot, user_id, amount)
        hp_after = economy.get_hardcore_hp(bot, user_id)
        applied.append({"amount": amount, "source": entry["source"], "hp_after": hp_after})
        entry["ticks_left"] -= 1
        if entry["ticks_left"] > 0:
            remaining.append(entry)
    if remaining:
        state[user_id] = remaining
    else:
        state.pop(user_id, None)
    return applied


# --- 🧊 THANH TẨY (cleanse_debuff) — tự gỡ TOÀN BỘ debuff tạm thời CHÍNH MÌNH đang
# dính (Đóng Băng/Choáng/Giam Cầm/Mù/DOT), KHÔNG đụng gì tới Ướt Sũng (đó là "đang
# ướt", không phải 1 debuff áp đặt) hay trạng thái của người khác. ---
def cleanse_self_debuffs(bot, user_id: int) -> dict:
    cleared = {
        "frozen": getattr(bot, "duel_frozen_state", {}).pop(user_id, False),
        "stun": getattr(bot, "duel_stun_state", {}).pop(user_id, 0),
        "prison": getattr(bot, "duel_prison_state", {}).pop(user_id, 0),
        "blind": getattr(bot, "duel_blind_state", {}).pop(user_id, 0.0),
        "dot_entries": len(getattr(bot, "duel_dot_state", {}).pop(user_id, []) or []),
    }
    return cleared



# =================================================================
# 🔮 CON ĐƯỜNG MA THUẬT — Ma Thuật Sơ Cấp (core/magic_path.py, data/magic_path.py)
# 1) Thưởng LINH HOẠT (L3): tung xen kẽ nhiều phép sơ cấp KHÁC NHAU trong thời gian ngắn -> +% sát thương
#    (đứng im lặp một phép: không thưởng). Lịch sử chỉ lưu trong RAM (bot.magic_recent_spells), không cần persist.
# 2) Giải Độc Sơ Cấp (L4) chỉ gỡ độc THƯỜNG trở xuống; Trị Liệu Sơ Cấp hồi % tăng theo lĩnh ngộ.
# =================================================================
MAGIC_FLEX_WINDOW_SECONDS = 90.0   # chỉ tính các phép tung trong ngần này giây gần nhất
MAGIC_FLEX_HISTORY_MAX = 8


def _s1_spell_key(skill_key: "str | None") -> "str | None":
    """skill_key -> khoá phép sơ cấp Ma Thuật (None nếu skill này không thuộc Ma Thuật Sơ Cấp)."""
    if not skill_key:
        return None
    try:
        from data import magic_path as _mp
    except Exception:
        return None
    for k, s in _mp.S1_SPELLS.items():
        if s.get("skill_key") == skill_key:
            return k
    return None


def apply_magic_overcharge(bot, caster_id: int, skill_key: "str | None", base_percent: float) -> "tuple[float, float]":
    """🔮 CẤP 2 — phép Trung Cấp TẤN CÔNG: nhân `base_percent` (= dmg_base x Thông Thạo) theo tỉ lệ overcharge
    (core/magic_path.py::skill_dmg_base: vô niệm + mana tối đa + hiểu nguyên lý, trần overcharge_ceiling của phép).
    Skill không phải phép Trung Cấp tấn công / lĩnh ngộ chưa tới mốc niệm được -> (base_percent, 0.0). Trả (base_percent_mới, tỉ_lệ_tăng)."""
    if not skill_key or not base_percent:
        return base_percent, 0.0
    try:
        from core import magic_path as _mpc
        if _mpc.spell2_for_skill(skill_key) is None:
            return base_percent, 0.0
        dmg_base = float((PERSONAL_SKILLS.get(skill_key) or {}).get("dmg_base") or 0.0)
        if dmg_base <= 0:
            return base_percent, 0.0
        ratio = _mpc.skill_dmg_base(bot, caster_id, skill_key, dmg_base) / dmg_base
        return base_percent * ratio, ratio - 1.0
    except Exception:
        return base_percent, 0.0


def apply_magic_flex(bot, caster_id: int, skill_key: "str | None", base_percent: float) -> "tuple[float, float]":
    """Ghi nhận phép sơ cấp VỪA tung rồi nhân thưởng linh hoạt vào `base_percent`.
    Trả (base_percent_mới, bonus). Skill KHÔNG thuộc Ma Thuật Sơ Cấp -> (base_percent, 0.0), không ghi gì.
    🆕 Phép Trung Cấp tấn công được nhân overcharge Cấp 2 TRƯỚC (apply_magic_overcharge) — mọi nơi đã gọi hàm này
    (cast_skill, nhánh Babel đơn/AoE trong cogs/personal_skills.py) tự nhận mà không phải sửa."""
    base_percent, _oc = apply_magic_overcharge(bot, caster_id, skill_key, base_percent)
    spell = _s1_spell_key(skill_key)
    if spell is None:
        return base_percent, 0.0
    try:
        from core import magic_path as _mpc
        now = time.time()
        hist_all = getattr(bot, "magic_recent_spells", None)
        if hist_all is None:
            hist_all = bot.magic_recent_spells = {}
        recent = [(k, t) for k, t in hist_all.get(caster_id, []) if now - t <= MAGIC_FLEX_WINDOW_SECONDS]
        recent.append((spell, now))
        hist_all[caster_id] = recent[-MAGIC_FLEX_HISTORY_MAX:]
        bonus = _mpc.flexibility_bonus([k for k, _ in recent], _mpc.ung_bien_share(bot, caster_id))
    except Exception:
        return base_percent, 0.0
    return base_percent * (1.0 + bonus), bonus


def cure_magic_injuries(bot, user_id: int, kind: str) -> list[str]:
    """Trị Liệu ("heal") / Giải Độc ("detox") Sơ Cấp xoá THƯƠNG TỔN (core/injury_status.py) thuộc danh sách cho phép
    (data/magic_path.py::HEAL_/DETOX_CURES_INJURIES) ở mức nặng tối đa cho phép. Danh sách rỗng -> không xoá gì.
    Trả list injury_key đã xoá. Không bao giờ chữa thương tổn nặng hơn tầm sơ cấp."""
    try:
        from data import magic_path as _mp
        keys = _mp.HEAL_CURES_INJURIES if kind == "heal" else _mp.DETOX_CURES_INJURIES
        max_sev = _mp.HEAL_MAX_INJURY_SEVERITY if kind == "heal" else _mp.DETOX_MAX_INJURY_SEVERITY
        if not keys:
            return []
        order = list(injury_status.SEVERITY_ORDER)
        if max_sev not in order:
            return []
        active = injury_status.get_active_injuries(bot, user_id)   # xử lý nốt tick còn nợ trước khi xét
        store = injury_status._entries(bot, user_id)
        cured: list[str] = []
        for key, entry in active.items():
            sev = entry.get("severity", "mild")
            if key in keys and sev in order and order.index(sev) <= order.index(max_sev):
                store.pop(key, None)
                cured.append(key)
        return cured
    except Exception:
        return []


def cure_injuries_for_cast(bot, caster_id: "int | None", target_id: int, kind: str) -> list[str]:
    """Trị Liệu ("heal") / Giải Độc ("detox") xoá thương tổn của `target_id` theo CẤP của người niệm
    (core/magic_path.py::heal_injuries / detox_injuries: Cấp 2 chữa được thương nặng, không cần Bác Sĩ).
    Không có caster / core lỗi -> rơi về cure_magic_injuries (luật Sơ Cấp cũ). Trả list injury_key đã xoá."""
    if caster_id is not None:
        try:
            from core import magic_path as _mpc
            res = (_mpc.heal_injuries if kind == "heal" else _mpc.detox_injuries)(bot, caster_id, target_id)
            if not res.get("ok"):
                return []
            return [c[0] for c in (res.get("cured") or [])]
        except Exception:
            pass
    return cure_magic_injuries(bot, target_id, kind)


def cleanse_poison_dots(bot, user_id: int, max_tier: "int | None" = None) -> int:
    """Giải Độc Sơ Cấp: gỡ các entry DOT (độc) có `poison_tier` <= max_tier. Entry KHÔNG gắn poison_tier coi là độc
    THƯỜNG (tier 1). KHÔNG đụng Đóng Băng/Choáng/Giam Cầm/Mù (đó không phải độc). Trả số entry đã gỡ."""
    if max_tier is None:
        try:
            from data import magic_path as _mp
            max_tier = _mp.DETOX_MAX_POISON_TIER
        except Exception:
            max_tier = 1
    state = getattr(bot, "duel_dot_state", {})
    entries = state.get(user_id)
    if not entries:
        return 0
    keep = [e for e in entries if int(e.get("poison_tier", 1)) > max_tier]
    removed = len(entries) - len(keep)
    if keep:
        state[user_id] = keep
    else:
        state.pop(user_id, None)
    return removed

# --- 🧊 NGƯỜI BĂNG KHỔNG LỒ (Golem) — thực thể HP RIÊNG (1000% trần chủ), tank toàn
# bộ dame nhắm vào chủ (redirect), tự đánh kèm mỗi khi chủ ra đòn thật. "active=False"
# lúc mới triệu hồi (activate_golem_if_pending() Cog tự gọi ở đầu hành động KẾ TIẾP
# của chủ để bật lên — đúng tinh thần "cast_delay" đã chốt). ---
def summon_golem(bot, owner_id: int, hp_percent_of_cap: float, atk_dmg_base: float,
                  control_chance: float) -> dict:
    if not hasattr(bot, "player_golem_state"):
        bot.player_golem_state = {}
    cap = economy.hardcore_hp_cap(bot, owner_id)
    max_hp = max(1, round(hp_percent_of_cap * cap))
    state = {
        "hp": max_hp, "max_hp": max_hp,
        "atk_dmg_base": atk_dmg_base, "control_chance": control_chance,
        "active": False,
    }
    bot.player_golem_state[owner_id] = state
    return dict(state)


def has_golem(bot, owner_id: int) -> bool:
    state = getattr(bot, "player_golem_state", {}).get(owner_id)
    return state is not None and state.get("hp", 0) > 0


def get_golem_state(bot, owner_id: int) -> dict | None:
    state = getattr(bot, "player_golem_state", {}).get(owner_id)
    return dict(state) if state is not None else None


def activate_golem_if_pending(bot, owner_id: int) -> bool:
    """Cog gọi ĐẦU mỗi lệnh hành động THẬT của `owner_id` (attack/kynang) — nếu đang
    có Golem nhưng còn "active": False (vừa triệu hồi, chưa qua lượt đầu), bật lên
    NGAY TRƯỚC KHI xử lý hành động đó (để Golem tank/đánh kèm được luôn từ hành động
    này trở đi, đúng "bắt đầu hoạt động từ hành động kế tiếp của chủ"). Trả True nếu
    VỪA bật (để Cog báo 1 dòng thông báo riêng), False nếu không có gì để bật."""
    state = getattr(bot, "player_golem_state", {}).get(owner_id)
    if state is None or state.get("active"):
        return False
    state["active"] = True
    return True


def _golem_redirect(bot, owner_id: int, incoming: float, rng: "random.Random | None" = None) -> tuple[float, dict | None]:
    """Gọi TRONG _resolve_incoming() TRƯỚC khi trừ HP thật của `owner_id` — nếu đang
    có Golem ACTIVE, dame `incoming` (HP thật, đã qua mọi giảm trừ khác) hứng vào
    Golem trước; dame VƯỢT QUÁ HP Golem còn lại mới "tràn" qua chủ. Trả về
    (dame_còn_lại_cho_chủ, event: dict|None — có mặt nếu Golem VỪA vỡ, để Cog build
    embed riêng)."""
    state = getattr(bot, "player_golem_state", {}).get(owner_id)
    if state is None or not state.get("active") or state.get("hp", 0) <= 0 or incoming <= 0:
        return incoming, None
    absorbed = min(state["hp"], incoming)
    state["hp"] -= absorbed
    overflow = incoming - absorbed
    event = None
    if state["hp"] <= 0:
        event = {"shattered": True, "absorbed": round(absorbed)}
        getattr(bot, "player_golem_state", {}).pop(owner_id, None)
    return overflow, event


def golem_redirect(bot, owner_id: int, incoming: float, rng: "random.Random | None" = None) -> tuple[float, dict | None]:
    """Wrapper CÔNG KHAI của `_golem_redirect()` — public hoá cho core/babel_tower.py
    (xem docstring đầu file đó, mục 'Việc CẦN LÀM TIẾP' #1). Hành vi Y HỆT bản private,
    xem docstring đó. core/babel_tower.py CHƯA gọi hàm này (đòn quái Babel hiện KHÔNG
    đi qua Golem — xem lý do ở docstring resolve_monster_hit_on_player()); wrapper này
    chỉ dọn đường sẵn cho lúc quyết định bật Golem lên cho ngữ cảnh nhiều-quái."""
    return _golem_redirect(bot, owner_id, incoming, rng)


def golem_auto_attack(bot, owner_id: int, target_id: int, rng: "random.Random | None" = None) -> dict | None:
    """Cog gọi NGAY SAU MỖI đòn tấn công THẬT (attack/kynang trúng đích, kể cả né hụt
    — Golem vẫn ra đòn kèm dù chủ đánh trượt) của `owner_id`, CHỈ khi đối tượng bị chủ
    nhắm là 1 kẻ địch cụ thể `target_id` — Golem tự đánh KÈM vào ĐÚNG mục tiêu đó,
    dùng `_resolve_incoming()` y hệt 1 đòn thật (vẫn tôn trọng Khiên/Golem CỦA
    `target_id` nếu có, nhưng KHÔNG tốn Ô Hành Động/Mana gì). Sau đòn trúng, roll
    `control_chance` 50/50 Đóng Băng hoặc Choáng 1 lượt lên `target_id`. Trả None nếu
    `owner_id` không có Golem active (no-op an toàn)."""
    state = getattr(bot, "player_golem_state", {}).get(owner_id)
    if state is None or not state.get("active") or state.get("hp", 0) <= 0:
        return None
    r = rng or random
    result = _resolve_incoming(bot, owner_id, target_id, state["atk_dmg_base"], rng,
                               apply_sword_path=False)   # Golem đánh kèm: không tốn mana/MPKK của chủ
    result["golem_owner_id"] = owner_id
    result["controlled"] = None
    if not result["evaded"] and r.random() < state.get("control_chance", 0.0):
        if r.random() < 0.5:
            set_frozen(bot, target_id)
            result["controlled"] = "frozen"
        else:
            arm_stun(bot, target_id, 1)
            result["controlled"] = "stunned"
    return result


# =================================================================
# ⚔️ RESOLVE 1 ĐÒN TẤN CÔNG THẬT — dùng CHUNG cho cả Đánh Thường (attack) LẪN Kỹ
# Năng (kynang), KHÔNG CÓ CLASH (xem docstring đầu file) — chỉ CÓ/KHÔNG bị chặn bởi
# ĐÚNG 1 lượt Thế Thủ mục tiêu đã gài từ trước.
# =================================================================
DAMAGE_VARIANCE = 0.15   # +/-15% ngẫu nhiên quanh sát thương cơ bản, cho đòn nào cũng
                          # có chút khác biệt, không phải số cố định tuyệt đối.
# 🎒 QUY ĐỔI SÁT THƯƠNG VŨ KHÍ -> % TRẦN SINH MỆNH TUẦN (PvP).
# data/weapons.py dùng thang wiki thật (Khởi Sinh ~20, Tinh Luyện ~180, Tinh Anh ~900,
# Huyền Thoại ~2800, tối đa ~4830) — CÙNG thang với đòn người chơi ở Babel Tower
# (base_percent x PLAYER_BASE_DAMAGE_UNIT + vũ khí). Ở Babel quái có HP cùng thang nên khớp;
# còn PvP trừ thẳng vào Sinh Mệnh Tuần (vài trăm) nên cộng nguyên số đó = 1 đòn Huyền
# Thoại giết luôn mục tiêu. Vì vậy phần vũ khí CỘNG THÊM được đổi sang % TRẦN của mục tiêu:
#     dame_vũ_khí_PvP = dame_vũ_khí_gốc x PVP_WEAPON_DAMAGE_TO_CAP_PERCENT x trần_mục_tiêu
# Với 0.15/2800: Huyền Thoại TB (2800) ~ +15% trần/đòn, Tinh Anh (900) ~ +4.8%, Tinh Luyện
# (180) ~ +1%, Khởi Sinh (20) ~ +0.1%. Cộng 2% Đánh Thường -> Huyền Thoại ~ 6 đòn/mạng.
# Chỉnh số 0.15 này để cân lại độ mạnh vũ khí trong PvP (KHÔNG ảnh hưởng Babel Tower).
PVP_WEAPON_REFERENCE_DAMAGE = 2800        # dmg TB một món Huyền Thoại (data/weapons.py)
PVP_WEAPON_CAP_PERCENT_AT_REFERENCE = 0.15
PVP_WEAPON_DAMAGE_TO_CAP_PERCENT = PVP_WEAPON_CAP_PERCENT_AT_REFERENCE / PVP_WEAPON_REFERENCE_DAMAGE

# ⚔️ DMG GỐC VŨ KHÍ TRONG PvP: True = CỘNG THẲNG item["damage"] x hệ số Thông Thạo (đúng "dmg gốc"
# trên thẻ vũ khí, cùng thang Babel Tower) — KHÔNG đổi sang % trần mục tiêu nữa.
# False = giữ cách cũ (flat x PVP_WEAPON_DAMAGE_TO_CAP_PERCENT x trần mục tiêu).
# ⚠️ Bật True mà HP vẫn ở thang Sinh Mệnh Tuần (100 + 25/Level) thì vũ khí Tinh Anh (~900)
# trở lên 1-chạm mọi người dưới ~Level 35; Huyền Thoại (~2800 x hệ số) 1-chạm gần như tất cả.
PVP_WEAPON_ABSOLUTE_DAMAGE = True


ATTACK_BASE_PERCENT = 0.02   # Đánh Thường (KHÔNG tốn Mana) = 2% trần Sinh Mệnh Tuần
                              # của mục tiêu — thấp hơn hẳn Kỹ Năng Sơ Cấp (5%), đúng
                              # tinh thần "tay không yếu hơn dùng Ma Pháp".


def _resolve_incoming(bot, attacker_id: int, target_id: int, base_percent: float,
                       rng: "random.Random | None" = None,
                       pierce_block: bool = False,
                       ignore_evade: bool = False,
                       ignore_defense: bool = False,
                       skill_data: dict | None = None,
                       true_damage: bool = False,
                       apply_sword_path: bool = True,
                       sword_cache: dict | None = None) -> dict:
    """Tính + ÁP DỤNG THẲNG sát thương thật (trừ Sinh Mệnh Tuần qua
    economy.admin_remove_hardcore_hp()) của 1 đòn từ `attacker_id` nhắm `target_id`.
    `base_percent` = % TRẦN Sinh Mệnh Tuần của `target_id` bị trừ nếu trúng ĐỦ 100%
    (trước khi roll biến thiên/Focus/Ướt Sũng/Block/Evade).

    `pierce_block` — True cho special_effect "pierce_block" — Block của `target_id`
    KHÔNG có tác dụng giảm sát thương (chỉ Evade mới né được), nhưng lượt Block đang
    gài VẪN BỊ TIÊU THỤ (mất phí do gài sai thế) — "block_pierced": True, "blocked"
    LUÔN False trong trường hợp này.

    `ignore_evade` — True cho special_effect "ignore_evade" — Evade của `target_id`
    KHÔNG có tác dụng né (lượt Evade đang gài VẪN BỊ TIÊU THỤ, giống pierce_block) —
    trả về "evade_ignored": True.

    `ignore_defense` — True cho các đòn PHỤ của multi_hit (N-1 đòn sau đòn ĐẦU, xem
    special_effect "multi_hit") — đòn LUÔN trúng, KHÔNG đụng/tiêu thụ Thế Thủ của
    `target_id` gì cả (đòn đầu đã tiêu thụ nó rồi).

    `true_damage` — 💥 SÁT THƯƠNG CHUẨN (MỚI, hiện CHỈ Katana Skill 10 khi cầm Starforged
    Katana — xem data/weapon_skills.py::skill_deals_true_damage()). Đòn BỎ QUA toàn bộ lớp
    GIẢM sát thương của `target_id`: Block (coi như bị xuyên, giống pierce_block), Khiên phép
    (bước 6 — KHÔNG hấp thụ, KHÔNG bị tiêu hao), Golem (bước 7 — không đỡ hộ), Áo Giáp +
    Khiên đồ đang đeo (lớp cuối). ⚠️ KHÔNG đụng phần NÉ: Né Tuyệt Đối vẫn né sạch, Evade
    thường vẫn theo `ignore_evade` như cũ — sát thương chuẩn là chuyện GIẢM dame, không phải
    chuyện trúng hay không. Phản Đòn (counter) vẫn hoạt động. Mặc định False -> hành vi CŨ.

    `skill_data` — None nếu đây là Đánh Thường (!atk/!tap) — MỌI vũ khí đều cộng dmg
    cố định. Truyền ĐÚNG dict Skill (PERSONAL_SKILLS[skill_key]) nếu đây là 1 Kỹ Năng
    (!kynang) — core/equipment.py::apply_weapon_bonus() tự áp luật chặn Phép/Kiếm Kỹ
    theo field "elements" của nó (xem docstring compute_weapon_attack_bonus()).

    `apply_sword_path` / `sword_cache` — 🗡️ Con Đường Kiếm Sĩ: nhân sát thương của NGƯỜI ĐÁNH với
    MPKK (Cấp 2+, trừ mana THẬT + ghi cờ mpkk_combat_used) và hệ số Thượng Cấp (Cấp 3), qua
    core/equipment.py::sword_path_attack_modifiers() — cùng công thức với Tháp Zenith/Ma Nộm. Chỉ tính
    1 LẦN cho mỗi HÀNH ĐỘNG: multi_hit truyền CÙNG 1 dict `sword_cache` cho mọi đòn để mana chỉ bị trừ
    ở đòn đầu. Golem auto-attack và đòn tự gây (attacker == target) KHÔNG áp (apply_sword_path=False).

    Thứ tự áp dụng ĐẦY ĐỦ (CHỐT — có thêm vài lớp MỚI so với bản trước, xem khối "⚙️ CƠ
    CHẾ MỚI" phía trên để biết chi tiết từng lớp):
        1. Focus của `attacker_id` + Buff Đòn Kế Tiếp riêng (self_buff_next_attack,
           CỘNG DỒN với Focus, KHÔNG thay thế) -> TIÊU THỤ ngay bất kể trúng/né.
        2. Roll biến thiên ngẫu nhiên +/-15%.
        2b. 🩸 Chấn Động Não (core/injury_status.py) của `attacker_id` -> nhân
           damage_mult (mặc định 1.0, chỉ < 1.0 nếu đang mang Chấn Động Não).
        3. 💧 Ướt Sũng ĐANG CÓ SẴN của `target_id`.
        4. 🌀 Né Tuyệt Đối (guaranteed_evade) của `target_id` -> né SẠCH ngay, bỏ qua
           MỌI thứ bên dưới (kể cả pierce_block/ignore_evade).
        5. Thế Thủ thường (Block/Evade) — Evade tự động THUA nếu `ignore_evade=True`
           (không roll gì cả); 🌫️ Mù (blind, nếu có, tiêu thụ 1 lần) VÀ 🩸 Chấn Động
           Não của `target_id` TRỪ THẲNG vào EVADE_DODGE_CHANCE trước khi roll.
        6. 🛡️ Khiên của `target_id` hấp thụ trước — hết Khiên mới trừ HP thật; Khiên
           đội (team_shield) có kèm 🔁 Phản Đóng Băng thì roll ngay khi Khiên hấp thụ
           được ít nhất 1 điểm dame.
        7. 🧊 Golem của `target_id` (nếu có, active) tank tiếp phần dame VƯỢT Khiên,
           trước khi lọt vào HP thật.
        8. 🔁 Phản Đòn (counter) của `target_id`, nếu có và dame thật > 0 -> phản
           `value` * dame vừa nhận thẳng vào `attacker_id` (không qua thủ/né).

    Trả về {"damage": int (đã trừ THẬT vào HP `target_id`), "evaded": bool,
    "blocked": bool, "block_pierced": bool, "evade_ignored": bool, "focus_used": bool,
    "soaked_stacks_before": int, "hp_before": int, "hp_after": int, "target_cap": int,
    "shield_absorbed": int, "golem_event": dict|None, "counter_damage": int}."""
    r = rng or random
    cap = economy.hardcore_hp_cap(bot, target_id)
    hp_before = economy.get_hardcore_hp(bot, target_id)

    base_damage = base_percent * cap

    focus_used = consume_focus(bot, attacker_id)
    if focus_used:
        base_damage *= (1 + FOCUS_DAMAGE_BONUS)
    bonus_next = consume_bonus_next_attack(bot, attacker_id)
    if bonus_next:
        base_damage *= (1 + bonus_next)

    rolled = base_damage * (1 + r.uniform(-DAMAGE_VARIANCE, DAMAGE_VARIANCE))
    rolled = max(0.0, rolled)

    # 🩸 Thương Tổn của NGƯỜI ĐÁNH (core/injury_status.py) — hiện CHỈ "chan_dong_nao"
    # (Chấn Động Não) có tác dụng thật ở đây (mọi thương tổn khác trung tính, xem
    # injury_damage_multiplier()). Đặt TRƯỚC vũ khí/Ướt Sũng/Thế Thủ — Chấn Động Não
    # làm CHÍNH `attacker_id` đánh yếu hơn, không liên quan gì `target_id`.
    rolled *= injury_status.injury_damage_multiplier(bot, attacker_id)

    # 🎒 VŨ KHÍ của NGƯỜI ĐÁNH — nhân hệ số (core/equipment.py::apply_weapon_bonus(),
    # mô hình NHÂN chứ không cộng thẳng, xem lý do ở docstring module đó). Đặt Ở ĐÂY
    # (sau biến thiên, TRƯỚC Ướt Sũng/Thế Thủ/Khiên) để vũ khí khuếch đại đúng phần
    # sát thương gốc, rồi mới bị Block/Khiên/Giáp cắt xuống như mọi nguồn dame khác.
    # ⚠️ Đòn PHỤ multi_hit (ignore_defense=True) gọi lại hàm này NHIỀU LẦN -> mỗi đòn
    # tự roll crit vũ khí RIÊNG (cố ý: nhiều đòn nhỏ = nhiều cơ hội crit nhỏ, không
    # dồn 1 cú crit khổng lồ). EXP Thông Thạo vũ khí KHÔNG cộng ở đây mà cộng 1 lần
    # duy nhất ở do_attack()/cast_skill(), tránh multi_hit cày XP gấp N lần.
    # ⚠️ KHÔNG dùng eq.apply_weapon_bonus() ở đây: nó cộng flat wiki-scale VÀ nhân
    # vitals_mult lên TỔNG (kể cả sát thương gốc) rồi làm tròn — lấy hiệu (sau - trước) sẽ
    # nhầm phần giảm do Sinh Mệnh Tuần thấp thành "vũ khí âm" và xoá sạch sát thương gốc.
    # Gọi thẳng compute_weapon_attack_bonus() (luật chặn Phép/Kiếm Kỹ, crit, song kiếm, phụ
    # kiện vẫn nằm trong đó), tự quy đổi flat sang % trần, rồi tự nhân vitals_mult.
    weapon_info = eq.compute_weapon_attack_bonus(bot, attacker_id, r, skill_data=skill_data)
    # 🗡️ MPKK + Thượng Cấp nhân vào PHẦN SÁT THƯƠNG GỐC (trước khi cộng dmg cố định của vũ khí).
    sword_mods = None
    if apply_sword_path and attacker_id != target_id and weapon_info.get("class_key"):
        _cache = sword_cache if sword_cache is not None else {}
        if "mods" not in _cache:
            _cache["mods"] = eq.sword_path_attack_modifiers(
                bot, attacker_id, weapon_info["class_key"], skill_data)
        sword_mods = _cache["mods"]
        rolled *= sword_mods["multiplier"]
    # MPKK bọc ma lực quanh người cầm -> khuếch đại cả dmg cố định của vũ khí (kể cả tay phụ Song Kiếm).
    # Dùng CHUNG hệ số với phần sát thương gốc (MPKK x QTT x damage_mult Cấp 3 x combo_mult) —
    # khớp core/equipment.py::apply_weapon_bonus() để PvP, Tháp và Ma Nộm không lệch nhau.
    _flat_mpkk = sword_mods["multiplier"] if sword_mods else 1.0
    # ⚡ Quang Tốc Trảm (Cấp 4): đọc riêng để lấy block_pierce / Đánh Thường tụ lực bên dưới.
    _qtt = (sword_mods["mpkk"].get("qtt") if sword_mods else None) or {}
    _qtt_pierce = float(_qtt.get("block_pierce", 0.0)) if _qtt.get("active") else 0.0
    # ⚡ Quang Tốc Trảm: Đánh Thường TỤ LỰC (đang Focus, không phải skill) nhân thêm
    # QTT_BASIC_ATTACK_CHARGED_MULT vào sát thương gốc (trước khi cộng dmg cố định của vũ khí).
    if focus_used and skill_data is None and _qtt.get("active"):
        from data import sword_path_stage4 as _s4q   # import trễ giống các import trễ khác ở module này
        rolled *= _s4q.QTT_BASIC_ATTACK_CHARGED_MULT
    if PVP_WEAPON_ABSOLUTE_DAMAGE:
        weapon_flat_pvp = weapon_info["flat_bonus"] * _flat_mpkk   # dmg gốc vũ khí, cộng thẳng
    else:
        weapon_flat_pvp = weapon_info["flat_bonus"] * PVP_WEAPON_DAMAGE_TO_CAP_PERCENT * cap * _flat_mpkk
    weapon_flat_pvp *= eq.multi_hit_flat_share(skill_data)   # multi_hit: mỗi đòn nhỏ chỉ mang 1/N flat vũ khí
    rolled = max(0.0, rolled + weapon_flat_pvp)
    vitals_mult = vitals_warning.damage_multiplier(bot, attacker_id)
    if vitals_mult < 1.0:
        rolled *= vitals_mult
    weapon_info["vitals_damage_mult"] = vitals_mult
    weapon_info["flat_bonus_pvp"] = round(weapon_flat_pvp)

    soaked_stacks_before = get_soaked_stacks(bot, target_id)
    if soaked_stacks_before > 0:
        rolled *= (1 + soaked_stacks_before * SOAKED_DAMAGE_PER_STACK)

    evaded = False
    blocked = False
    block_pierced = False
    evade_ignored = False

    if consume_guaranteed_evade(bot, target_id):
        evaded = True
        rolled = 0.0
        if not ignore_defense:
            consume_defense(bot, target_id)  # dọn luôn Thế Thủ thường đang gài (nếu có), tránh rò rỉ.
    elif ignore_defense:
        pass  # Đòn PHỤ multi_hit — không đụng Thế Thủ, luôn trúng.
    else:
        defense = consume_defense(bot, target_id)
        if defense is not None:
            if defense["kind"] == "evade":
                if ignore_evade:
                    evade_ignored = True
                else:
                    blind = consume_blind(bot, target_id)
                    effective_chance = max(
                        0.0, EVADE_DODGE_CHANCE - blind
                        - vitals_warning.evade_penalty(bot, target_id)
                        # 🩸 Chấn Động Não (core/injury_status.py) — TRỪ THÊM vào cơ hội
                        # né, CỘNG DỒN với debuff Sinh Mệnh Tuần thấp ở trên (2 nguồn độc
                        # lập, cùng đơn vị điểm %). Trung tính (0.0) cho mọi thương tổn
                        # khác/không có thương tổn nào.
                        - injury_status.injury_evade_penalty(bot, target_id)
                    )
                    # 🌀 MPKK (Kiếm Thuật Trung Cấp): nhân tốc độ sau khi đã trừ mọi debuff; chỉ
                    # ĐỌC (không trừ mana — mana trừ ở đòn đánh). Kẹp trần 100%. Cùng công thức
                    # core/babel_tower.py::resolve_monster_hit_on_player().
                    try:
                        effective_chance = min(1.0, effective_chance * eq.mpkk_speed_multiplier(bot, target_id))
                    except Exception:
                        pass
                    # ⚡ Quang Tốc Trảm: bỏ qua QTT_BLOCK_PIERCE (60%) hiệu quả Evade thường.
                    effective_chance *= (1.0 - _qtt_pierce)
                    if r.random() < effective_chance:
                        evaded = True
                        rolled = 0.0
            elif defense["kind"] == "block":
                if pierce_block or true_damage:   # 💥 chuẩn: Block cũng bị xuyên.
                    block_pierced = True
                else:
                    blocked = True
                    # ⚡ Quang Tốc Trảm: bỏ qua QTT_BLOCK_PIERCE (60%) hiệu quả Block thường.
                    rolled *= (1 - BLOCK_DAMAGE_REDUCTION * (1.0 - _qtt_pierce))

    shield_absorbed = 0
    golem_event = None
    if rolled > 0 and not true_damage:   # 💥 chuẩn: bỏ qua Khiên phép + Golem (không tiêu hao).
        rolled, shield_absorbed = _consume_shield_amount(bot, target_id, rolled)
        if shield_absorbed > 0:
            freeze_chance = get_counter_freeze_chance(bot, target_id)
            if freeze_chance > 0 and r.random() < freeze_chance:
                set_frozen(bot, attacker_id)
        rolled, golem_event = _golem_redirect(bot, target_id, rolled, r)

    # 🎒 ÁO GIÁP + KHIÊN (vật lý, data/accessories.py::SHIELDS) của NGƯỜI BỊ ĐÁNH —
    # lớp giảm dame CUỐI CÙNG, ngay trước khi trừ HP thật.
    # ⚠️ KHÁC HOÀN TOÀN với "Khiên" phép ở bước 6 phía trên (`_consume_shield_amount`,
    # bot.duel_shield_state — do Skill Cá Nhân cấp, có số điểm hấp thụ, TIÊU HAO dần):
    # Khiên ở đây là 1 MÓN ĐỒ đang đeo, hoạt động theo %cơ-hội-chặn, KHÔNG tiêu hao.
    # Hai thứ cộng dồn nhau là CỐ Ý (mặc giáp tốt + được bạn buff Khiên = thủ dày).
    if true_damage:   # 💥 chuẩn: bỏ qua Áo Giáp + Khiên đồ — giữ nguyên shape dict cho Cog.
        gear_mit = {"final_damage": max(0, round(rolled)), "blocked": False,
                    "armor_reduced": 0, "shield_reduced": 0}
    else:
        gear_mit = eq.mitigate_incoming_damage(bot, target_id, max(0, round(rolled)), r)
    rolled = gear_mit["final_damage"]

    damage = max(0, round(rolled))
    if damage > 0:
        economy.admin_remove_hardcore_hp(bot, target_id, damage)
    hp_after = economy.get_hardcore_hp(bot, target_id)
    _note_duel_kill(bot, attacker_id, target_id, hp_before, hp_after)

    # 🩸 Tình Trạng Thương Tổn (core/injury_status.py) — CHỈ Đấu Ma Pháp, KHÔNG đụng
    # gì hệ Identity (core/battle.py/core/dungeon_battle.py). Tự suy loại (Chảy Máu/
    # Nhiễm Trùng/Đa Chấn Thương) theo LỚP VŨ KHÍ vừa gây đòn (weapon_info["class_key"]
    # — None/tay không/vũ khí Phép thì roll_injury_from_damage() tự bỏ qua, không gắn
    # gì) VÀ mức độ theo % Sinh Mệnh Tuần vừa mất so với TRẦN `cap` của target_id.
    # KHÔNG áp cho đòn né (rolled đã về 0 -> damage = 0 -> không roll).
    injury_event = None
    if damage > 0:
        injury_event = injury_status.roll_injury_from_damage(
            bot, target_id, damage, cap,
            damage_type=injury_status.damage_type_for_weapon_class(weapon_info.get("class_key")),
        )

    counter_damage = 0
    if damage > 0:
        counter_value = consume_counter(bot, target_id)
        if counter_value > 0:
            counter_damage = max(0, round(damage * counter_value))
            if counter_damage > 0:
                _atk_hp_before = economy.get_hardcore_hp(bot, attacker_id)
                economy.admin_remove_hardcore_hp(bot, attacker_id, counter_damage)
                _note_duel_kill(bot, target_id, attacker_id, _atk_hp_before,
                                economy.get_hardcore_hp(bot, attacker_id))

    return {
        "damage": damage,
        "evaded": evaded,
        "blocked": blocked,
        "block_pierced": block_pierced,
        "evade_ignored": evade_ignored,
        "focus_used": focus_used,
        "soaked_stacks_before": soaked_stacks_before,
        "hp_before": hp_before,
        "hp_after": hp_after,
        "target_cap": cap,
        "shield_absorbed": shield_absorbed,
        "golem_event": golem_event,
        "counter_damage": counter_damage,
        "true_damage": bool(true_damage),
        # 🎒 Trang Bị — Cog TỰ quyết định hiện hay không (đều an toàn kiểu dữ liệu kể
        # cả khi 2 bên không trang bị gì: weapon_* = None/1.0/False, gear_* = 0/False).
        "weapon_name": weapon_info["weapon_name"],
        "weapon_multiplier": weapon_info["multiplier"],  # giữ chỗ tương thích ngược, LUÔN 1.0 (xem core/equipment.py).
        "weapon_flat_bonus": weapon_info["flat_bonus"],
        "weapon_crit": weapon_info["crit"],
        "weapon_class_key": weapon_info["class_key"],
        "mpkk_active": bool(sword_mods and sword_mods["mpkk"]["active"]),
        "mpkk_mana_spent": int(sword_mods["mpkk"].get("mana_spent", 0)) if sword_mods else 0,
        "qtt_active": bool(_qtt.get("active")),
        "qtt_mana_spent": int(_qtt.get("mana_spent", 0)),
        "sword_school_modifiers": sword_mods["school_mods"] if sword_mods else None,
        "gear_armor_reduced": gear_mit["armor_reduced"],
        "gear_shield_reduced": gear_mit["shield_reduced"],
        "gear_blocked": gear_mit["blocked"],
        # 🩸 {"injury_key": str, "severity": "mild"|"moderate"|"severe"} nếu đòn này
        # VỪA để lại 1 thương tổn mới/nặng thêm, None nếu không có gì mới (đã có sẵn
        # thương tổn CÙNG LOẠI ngang/nặng hơn thì cũng trả None — apply_injury() chỉ
        # nâng cấp, không báo lại severity cũ). Cog dùng field này để build 1 dòng
        # cảnh báo trong embed kết quả đòn (VD "🩸 X bắt đầu Chảy Máu (Nhẹ)!").
        "injury_event": injury_event,
    }


# =================================================================
# 🎮 5 HÀNH ĐỘNG PUBLIC — 1 cho mỗi lệnh Cog sẽ gọi (attack/focus/block/evade/kynang).
# =================================================================
WEAPON_MASTERY_EXP_PER_ACTION = 3


def grant_weapon_mastery(bot, user_id: int) -> dict | None:
    """Cộng WEAPON_MASTERY_EXP_PER_ACTION EXP Thông Thạo cho ĐÚNG lớp vũ khí đang cầm
    — gọi ĐÚNG 1 LẦN cho mỗi HÀNH ĐỘNG tấn công (không phải mỗi đòn: multi_hit bắn N
    đòn vẫn chỉ tính 1 lần, xem ghi chú ở _resolve_incoming()).

    Trả None (no-op) nếu: không trang bị vũ khí, item_key lỗi, HOẶC lớp đó là "magic"
    (staff/wand/grimoire — 3 lớp này KHÔNG có track XP riêng, độ thông thạo lấy theo
    Thông Thạo Skill Cá Nhân của chủ nhân, xem core/equipment.py::magic_mastery_level()).
    Ngược lại trả dict kết quả của gain_weapon_mastery_exp() để Cog báo "lên Level"."""
    from data.weapons import WEAPON_CLASSES, get_weapon

    weapon_raw = eq.get_equipped(bot, user_id).get("weapon")
    if not weapon_raw:
        return None
    item = get_weapon(weapon_raw)
    if item is None:
        return None
    cls = WEAPON_CLASSES.get(item["class_key"])
    if cls is None or cls.get("magic"):
        return None
    return eq.gain_weapon_mastery_exp(bot, user_id, item["class_key"], WEAPON_MASTERY_EXP_PER_ACTION)


def do_attack(bot, attacker_id: int, target_id: int, rng: "random.Random | None" = None) -> dict:
    """Đánh Thường bằng tay không — KHÔNG tốn Mana, sát thương thấp (2% trần), luôn
    dùng được kể cả hết sạch Mana. Dùng chung _resolve_incoming(), y hệt luồng
    kynang() bên dưới trừ khoản Mana/Thông Thạo.

    🗡️ PROC TRƯỜNG PHÁI (MỚI) — xem docstring data/weapons.py::ATK_PROC_EFFECTS.
    Roll TRƯỚC khi resolve (eq.roll_atk_proc()): "execute_low_hp"/"pierce_block" cần
    quyết định NGAY để ảnh hưởng đúng cách _resolve_incoming() xử lý đòn; phần còn
    lại ("stun_action"/"blind_debuff"/"dot") chỉ áp SAU khi biết đòn có landed
    (không né được) — 1 đòn né được thì KHÔNG proc gì cả, dù roll trúng % cũng vậy.

    ⚠️ Cộng LUÔN XP Level chung cho `attacker_id` qua add_personal_skill_xp()
    ("duel_attack") — bất kể đòn có trúng/né hay không, giống tinh thần "acted" của
    core/hunger.py::apply_combat_drain()/core/user_level.py::add_combat_xp() (tính là
    ĐÃ hành động ngay khi lệnh được thi triển, không đợi kết quả)."""
    r = rng or random
    proc = eq.roll_atk_proc(bot, attacker_id, r)

    base_percent = ATTACK_BASE_PERCENT
    pierce_block = False
    if proc is not None:
        if proc["type"] == "execute_low_hp":
            cap_now = economy.hardcore_hp_cap(bot, target_id)
            hp_now = economy.get_hardcore_hp(bot, target_id)
            if cap_now > 0 and (hp_now / cap_now) <= proc.get("threshold", 0.3):
                base_percent *= (1 + proc.get("bonus", 0.0))
            else:
                proc = None  # điều kiện HP chưa đủ thấp -> coi như không proc gì.
        elif proc["type"] == "pierce_block":
            pierce_block = True

    result = _resolve_incoming(bot, attacker_id, target_id, base_percent, r, pierce_block=pierce_block)
    result["atk_proc"] = None
    result["counter_armed"] = _arm_school_counter(bot, attacker_id, "attack")   # 🌊 Thủy Thần: thế phản nền.

    if proc is not None and not result["evaded"] and result["damage"] > 0:
        ptype = proc["type"]
        if ptype == "stun_action":
            arm_stun(bot, target_id, proc.get("turns", 1))
            result["atk_proc"] = "stun_action"
        elif ptype == "blind_debuff":
            arm_blind(bot, target_id, proc.get("value", 0.0))
            result["atk_proc"] = "blind_debuff"
        elif ptype == "dot":
            ticks = max(1, proc.get("ticks", 1))
            tick_amount = max(1, round(result["damage"] * 0.5))  # NHẸ hơn hẳn dot Skill.
            add_dot(bot, target_id, ticks, tick_amount, "⚔️ Đánh Thường")
            result["atk_proc"] = "dot"
        elif ptype == "chip_damage":
            cap = result["target_cap"]
            chip = max(1, round(cap * proc.get("percent", 0.01)))
            _chip_hp_before = economy.get_hardcore_hp(bot, target_id)
            economy.admin_remove_hardcore_hp(bot, target_id, chip)
            result["hp_after"] = economy.get_hardcore_hp(bot, target_id)
            _note_duel_kill(bot, attacker_id, target_id, _chip_hp_before, result["hp_after"])
            result["damage"] += chip
            result["atk_proc"] = "chip_damage"
        elif ptype == "pierce_block" and result.get("block_pierced"):
            result["atk_proc"] = "pierce_block"
        elif ptype == "execute_low_hp":
            result["atk_proc"] = "execute_low_hp"

    result["action"] = "attack"
    result["level_xp"] = user_level.add_personal_skill_xp(bot, attacker_id, "duel_attack")
    result["weapon_mastery"] = grant_weapon_mastery(bot, attacker_id)
    return result


def do_focus(bot, user_id: int) -> dict:
    """Tụ Lực — KHÔNG tấn công/KHÔNG thủ ở lượt này, chỉ gài +50% dmg cho đòn tấn
    công (attack HOẶC kynang) KẾ TIẾP của chính mình."""
    arm_focus(bot, user_id)
    return {"action": "focus", "level_xp": user_level.add_personal_skill_xp(bot, user_id, "duel_defense")}


def do_block(bot, user_id: int) -> dict:
    """Thủ Thế — gài Block, giảm 50% sát thương của ĐÚNG 1 đòn tới kế tiếp (không
    roll, LUÔN có tác dụng nếu bị đánh trước khi hết lượt gài)."""
    arm_block(bot, user_id)
    return {"action": "block", "counter_armed": _arm_school_counter(bot, user_id, "block"),
            "level_xp": user_level.add_personal_skill_xp(bot, user_id, "duel_defense")}


def do_evade(bot, user_id: int) -> dict:
    """Né Tránh — gài Evade, 50% cơ hội né SẠCH đòn tới kế tiếp (né hụt thì ăn
    nguyên, không giảm nhẹ như Block)."""
    arm_evade(bot, user_id)
    return {"action": "evade", "counter_armed": _arm_school_counter(bot, user_id, "evade"),
            "level_xp": user_level.add_personal_skill_xp(bot, user_id, "duel_defense")}


def _resolve_heal(bot, caster_id: int, cfg: dict) -> dict:
    """Subtype "heal" — hồi Sinh Mệnh Tuần cho CHÍNH `caster_id`, KHÔNG đụng gì tới
    target (Cog vẫn truyền target_id vào cast_skill() như bình thường vì chữ ký hàm
    không đổi, nhưng nhánh này cố ý bỏ qua nó). `cfg["power"]` dùng LẠI đúng % TRẦN
    của Tier (giống mọi subtype khác), chỉ khác là áp lên TRẦN của caster thay vì
    target — mirror cách core/clinic.py tính % trần thay vì số HP tuyệt đối."""
    cap = economy.hardcore_hp_cap(bot, caster_id)
    hp_before = economy.get_hardcore_hp(bot, caster_id)
    heal_amount = max(1, round(cfg["power"] * cap))
    hp_after = economy.admin_add_hardcore_hp(bot, caster_id, heal_amount)
    return {
        "water_subtype": "heal",
        "heal_amount": hp_after - hp_before,
        "hp_before": hp_before,
        "hp_after": hp_after,
        "target_cap": cap,
    }


def _resolve_support(bot, caster_id: int) -> dict:
    """Subtype "support" — KHÔNG gây sát thương/KHÔNG đụng target, chỉ tự gài Né
    Tránh (Evade) cho CHÍNH `caster_id` (ghi đè Thế Thủ đang gài nếu có, giống hành vi
    arm_evade() bình thường)."""
    arm_evade(bot, caster_id)
    return {
        "water_subtype": "support",
        "self_evade_armed": True,
    }


def can_cast_skill(bot, caster_id: int, skill_key: str, skill_data: dict) -> tuple[bool, int, int]:
    """(đủ_Mana: bool, Mana_cần_sau_giảm_giá_Thông_Thạo: int, Mana_hiện_có: int) —
    KHÔNG trừ gì cả, chỉ để CHECK TRƯỚC (Cog gọi để báo lỗi rõ ràng trước khi thật sự
    cast_skill()). Mana_cost VẪN lấy từ TIER_CONFIG (Tier chỉ quyết định mana_cost/exp,
    KHÔNG còn quyết định dame — xem docstring khối "⚙️ CƠ CHẾ MỚI V2" bên dưới)."""
    tier = get_skill_tier(skill_data)
    cfg = tier_config(tier)
    prof = get_proficiency(bot, caster_id, skill_key)
    # 💠 CỘNG DỒN (không nhân) 2 nguồn giảm Mana: Thông Thạo Skill + Vòng Ma Lực đang
    # đeo (core/equipment.py::equipment_mana_discount()), rồi KẸP TRẦN 60% tổng để 2
    # nguồn cộng lại không bao giờ khiến Skill gần như miễn phí.
    discount = min(0.6, proficiency_mana_discount(prof["level"]) + eq.equipment_mana_discount(bot, caster_id))
    cost = max(1, round(cfg["mana_cost"] * (1 - discount)))
    mana_now, _mana_cap = user_level.get_mana(bot, caster_id)
    return mana_now >= cost, cost, mana_now


# =================================================================
# ⚙️ CƠ CHẾ MỚI V2 — engine đọc TRỰC TIẾP field "target_mode"/"dmg_base"/
# "special_effects" mà data/personal_skills.py giờ đã gắn tường minh cho ĐỦ 49 Skill
# Thuỷ (mỗi skill 1 dmg_base ĐỘC LẬP, Tier chỉ còn set mana_cost/exp — xem lịch sử
# conversation). Đây là NGUỒN DUY NHẤT tính dame/hiệu ứng cho 49 Skill này — hệ
# classify_water_subtype()/WATER_SUBTYPE_DAMAGE_PARAMS phía trên CHỈ còn là LƯỚI AN
# TOÀN cho 1 Skill "water" lỡ THIẾU field "dmg_base" (không nên xảy ra, xem
# cast_skill() bên dưới) VÀ cho nhánh "ép thi triển" của Mê Hoặc khi nạn nhân sở hữu
# 1 Skill CHƯA kịp gắn field mới (execute_charm_command() tự phát hiện qua "dmg_base"
# in skill_data, xem đó).
# =================================================================
def _compute_base_percent_v2(skill_data: dict, prof_level: int) -> float:
    """% TRẦN Sinh Mệnh Tuần mục tiêu bị trừ nếu trúng ĐỦ 100% — LẤY THẲNG
    skill_data["dmg_base"] (độc lập từng skill, KHÔNG qua TIER_CONFIG["power"] nữa),
    chỉ còn nhân thêm hệ số Thông Thạo (giữ nguyên ý nghĩa "luyện càng nhiều càng
    mạnh"). Trả 0.0 nếu skill không gây dame trực tiếp (dmg_base=None, VD self/
    ally/team buff thuần)."""
    dmg_base = skill_data.get("dmg_base")
    if dmg_base is None:
        return 0.0
    return dmg_base * proficiency_damage_multiplier(prof_level)


def base_percent_for_skill(skill_data: dict, prof_level: int) -> float:
    """Wrapper PUBLIC của _compute_base_percent_v2() — dùng cho
    cogs/personal_skills.py::kynang() khi thi triển 1 Skill Thuỷ nhắm quái Babel
    Tower (core/babel_tower.py::resolve_player_hit_on_mob() cần base_percent tính
    y hệt công thức PvP, nhưng KHÔNG thể gọi _apply_damage_special_effects()/
    _resolve_incoming() vốn giả định `target_id` là 1 discord.Member thật có state
    Block/Evade/Shield/economy — quái Babel là dict ephemeral riêng)."""
    return _compute_base_percent_v2(skill_data, prof_level)


def _apply_damage_special_effects(bot, caster_id: int, target_id: int, base_percent: float,
                                   effects: list[dict], rng: "random.Random | None" = None,
                                   dot_source: str = "", skill_data: dict | None = None,
                                   skill_key: str | None = None,
                                   true_damage: bool = False) -> dict:
    """1 đòn (hoặc 1 LOẠT đòn multi_hit) Skill Thuỷ MỚI nhắm ĐÚNG 1 `target_id` — đọc
    `effects` (skill_data["special_effects"]) để quyết định (💥 `true_damage=True` được
    truyền NGUYÊN xuống MỌI đòn của loạt -> _resolve_incoming(true_damage=...), xem docstring đó):
        - pierce_block / ignore_evade -> truyền thẳng xuống _resolve_incoming().
        - execute_low_hp -> cộng bonus dame NẾU %HP HIỆN TẠI (trước đòn) của target
          <= threshold.
        - multi_hit (hit_count=N) -> chia `base_percent` thành N đòn NHỎ bằng nhau;
          đòn ĐẦU tôn trọng Thế Thủ target đang gài, N-1 đòn SAU xuyên thẳng (không
          né/thủ được nữa — `ignore_defense=True`). MỌI đòn LANDED đều cộng stack Ướt
          Sũng + roll freeze riêng (không multi_hit thì N=1, hành vi y hệt 1 đòn đơn).
        - bonus_soaked_stack (value=X) -> mỗi đòn landed cộng THÊM X stack (tổng
          1+X/đòn) thay vì chuẩn 1.
        - guaranteed_freeze -> Đóng Băng NGAY khi có ÍT NHẤT 1 đòn landed (100%,
          không roll).
        - bonus_freeze_chance (chance=X) -> roll X% ĐỘC LẬP cho MỖI đòn landed (chỉ
          cần 1 đòn trúng roll là Đóng Băng, không cộng dồn xác suất thêm).
        - blind_debuff / stun_action / prison_lock -> áp lên `target_id` MỘT LẦN sau
          khi CÓ đòn landed (không lặp lại theo từng đòn multi_hit).
        - counter_stance (value=X) -> 🌊 PHẢN ĐÒN THẬT (Thủy Thần Lưu): sau khi tung đòn, người ra
          đòn vào thế phản — đòn gây dame ĐẦU TIÊN nhắm vào họ sẽ bị phản lại X x dame thật cho
          kẻ tấn công (cùng cơ chế arm_counter()/consume_counter() của Skill Thuỷ "counter_attack").
          Áp dù đòn của mình có trúng hay không (thế phản là tư thế, không phụ thuộc trúng).
          Không ghi đè thế phản đang gài mạnh hơn. Kết quả nằm ở "counter_armed".
        - dot (ticks=N) -> tick ĐẦU đã gộp thẳng vào `total_damage` của lần gọi này
          (không tách riêng); N-1 tick CÒN LẠI dồn qua add_dot() (quy đổi từ
          total_damage/N ra 1 lượng HP tuyệt đối cố định/tick).

    🩸 Thương Tổn theo CHIÊU: nếu có ít nhất 1 đòn landed, tra data/injury_status.py::
    SKILL_INJURIES theo `skill_key` (Skill Thuỷ — do cast_skill() truyền vào) HOẶC
    skill_data["key"] (Skill Vũ Khí) rồi roll ĐÚNG 1 LẦN cho cả loạt đòn — kết quả nằm ở
    "skill_injury_events" (list, rỗng nếu không có gì mới), TÁCH RIÊNG với "injury_event"
    theo lớp vũ khí nằm trong từng hit.

    Trả về {"hits": [...từng _resolve_incoming()...], "hit_count", "total_damage",
    "any_landed", "evaded" (= not any_landed), "target_frozen", "target_stunned",
    "target_prisoned", "soaked_stacks_after", "hp_before", "hp_after", "target_cap",
    "skill_injury_events"}."""
    r = rng or random
    pierce_block = any(e["type"] == "pierce_block" for e in effects)
    ignore_evade = any(e["type"] == "ignore_evade" for e in effects)
    multi_eff = next((e for e in effects if e["type"] == "multi_hit"), None)
    dot_eff = next((e for e in effects if e["type"] == "dot"), None)
    bonus_soaked_eff = next((e for e in effects if e["type"] == "bonus_soaked_stack"), None)
    extra_stacks = int(bonus_soaked_eff.get("value", 0)) if bonus_soaked_eff else 0
    freeze_guaranteed = any(e["type"] == "guaranteed_freeze" for e in effects)
    freeze_chance_eff = next((e for e in effects if e["type"] == "bonus_freeze_chance"), None)
    execute_eff = next((e for e in effects if e["type"] == "execute_low_hp"), None)

    if execute_eff is not None:
        cap_now = economy.hardcore_hp_cap(bot, target_id)
        hp_now = economy.get_hardcore_hp(bot, target_id)
        if cap_now > 0 and (hp_now / cap_now) <= execute_eff.get("threshold", 0.3):
            base_percent *= (1 + execute_eff.get("bonus", 0.0))

    hit_count = multi_eff.get("hit_count", 1) if multi_eff else 1
    per_hit_percent = base_percent / max(1, hit_count)

    hits: list[dict] = []
    total_damage = 0
    any_landed = False
    target_frozen = False
    soaked_stacks_after = None

    sword_cache: dict = {}   # MPKK chỉ trừ mana 1 lần/hành động, các đòn phụ dùng lại kết quả
    for i in range(hit_count):
        result = _resolve_incoming(
            bot, caster_id, target_id, per_hit_percent, r,
            pierce_block=pierce_block, ignore_evade=ignore_evade, ignore_defense=(i > 0),
            skill_data=skill_data, true_damage=true_damage, sword_cache=sword_cache,
        )
        hits.append(result)
        if not result["evaded"]:
            any_landed = True
            total_damage += result["damage"]
            stacks_after, shattered = _add_soaked_stack(bot, target_id, count=1 + extra_stacks)
            soaked_stacks_after = stacks_after
            if shattered:
                target_frozen = True
            elif freeze_guaranteed:
                set_frozen(bot, target_id)
                target_frozen = True
            elif freeze_chance_eff and r.random() < freeze_chance_eff.get("chance", 0.0):
                set_frozen(bot, target_id)
                target_frozen = True

    counter_armed = 0.0
    counter_eff = next((e for e in effects if e["type"] == "counter_stance"), None)
    if counter_eff is not None:
        # 🌊 Nhân hệ số Thủy Thần + kẹp trần + không ghi đè thế phản mạnh hơn: xem arm_counter_stance().
        counter_armed = arm_counter_stance(bot, caster_id, float(counter_eff.get("value", 0.0)))

    target_stunned = False
    target_prisoned = False
    if any_landed:
        blind_eff = next((e for e in effects if e["type"] == "blind_debuff"), None)
        if blind_eff:
            arm_blind(bot, target_id, blind_eff.get("value", 0.0))
        stun_eff = next((e for e in effects if e["type"] == "stun_action"), None)
        if stun_eff:
            arm_stun(bot, target_id, stun_eff.get("turns", 1))
            target_stunned = True
        prison_eff = next((e for e in effects if e["type"] == "prison_lock"), None)
        if prison_eff:
            arm_prison(bot, target_id, prison_eff.get("turns", 1))
            target_prisoned = True
        if dot_eff is not None and total_damage > 0:
            ticks = max(1, dot_eff.get("ticks", 1))
            if ticks > 1:
                tick_amount = max(1, round(total_damage / ticks))
                add_dot(bot, target_id, ticks - 1, tick_amount, dot_source)

    # 🩸 Thương Tổn DOT theo CHIÊU (core/injury_status.py) — CHỈ Đấu Ma Pháp. Roll 1 lần
    # cho cả loạt đòn, chỉ khi có đòn landed.
    skill_injury_events: list[dict] = []
    if any_landed:
        injury_spec = get_skill_injury(skill_key or (skill_data or {}).get("key"))
        if injury_spec is not None and hits:
            injury_event = injury_status.roll_skill_injury(
                bot, target_id, injury_spec, total_damage, hits[-1]["target_cap"], r,
            )
            if injury_event is not None:
                skill_injury_events.append(injury_event)

    return {
        "hits": hits,
        "hit_count": hit_count,
        "total_damage": total_damage,
        "any_landed": any_landed,
        "evaded": not any_landed,
        "target_frozen": target_frozen,
        "target_stunned": target_stunned,
        "target_prisoned": target_prisoned,
        "soaked_stacks_after": soaked_stacks_after,
        "hp_before": hits[0]["hp_before"] if hits else None,
        "hp_after": hits[-1]["hp_after"] if hits else None,
        "target_cap": hits[-1]["target_cap"] if hits else None,
        "skill_injury_events": skill_injury_events,
        "true_damage": bool(true_damage),
        "counter_armed": counter_armed,
    }


def _apply_self_effects(bot, caster_id: int, effects: list[dict]) -> dict:
    """special_effects của 1 Skill target_mode="self" — mọi thứ CHỈ tác động lên CHÍNH
    `caster_id`, KHÔNG đụng gì tới đối thủ. "movement_buff"/"utility_none" cố ý KHÔNG
    xử lý gì ở đây (phi cơ học combat — movement_buff đã có hệ riêng ở
    core/field_position.py::is_movement_skill()/movement_skill_effect(), Cog tự hỏi
    2 hàm đó khi cần)."""
    info: dict = {}
    for e in effects:
        t = e["type"]
        if t == "self_shield":
            info["shield_granted"] = round(grant_shield(bot, caster_id, e.get("value", 0.0)))
        elif t == "evade_buff_self":
            arm_evade(bot, caster_id)
            info["self_evade_armed"] = True
        elif t == "guaranteed_evade":
            arm_guaranteed_evade(bot, caster_id)
            info["guaranteed_evade_armed"] = True
        elif t == "self_buff_next_attack":
            arm_bonus_next_attack(bot, caster_id, e.get("value", 0.0))
            info["bonus_next_attack_armed"] = e.get("value", 0.0)
        elif t == "counter_attack":
            arm_counter(bot, caster_id, e.get("value", 0.0))
            info["counter_armed"] = e.get("value", 0.0)
        elif t == "cleanse_debuff":
            info["cleansed"] = cleanse_self_debuffs(bot, caster_id)
        elif t == "summon_golem":
            info["golem"] = summon_golem(
                bot, caster_id, e.get("hp_percent_of_cap", 0.0),
                e.get("atk_dmg_base", 0.0), e.get("control_chance", 0.0),
            )
    return info


def _apply_ally_effects(bot, ally_id: int, effects: list[dict], caster_id: "int | None" = None) -> dict:
    """special_effects của 1 Skill target_mode="ally" — tác động lên `ally_id` (Cog tự
    xác định đúng đồng minh, module này không biết gì về đội hình)."""
    info: dict = {}
    for e in effects:
        t = e["type"]
        if t == "heal":
            cap = economy.hardcore_hp_cap(bot, ally_id)
            hp_before = economy.get_hardcore_hp(bot, ally_id)
            heal_value = e.get("value", 0.0)
            if e.get("scale") == "magic_heal" and caster_id is not None:
                # 💚 Trị Liệu Sơ Cấp: % hồi tăng theo độ lĩnh ngộ phép (core/magic_path.py::heal_pct).
                try:
                    from core import magic_path as _mpc
                    heal_value = _mpc.heal_pct(_mpc.get_record(bot, caster_id, create=False))
                except Exception:
                    pass
            heal_amount = max(1, round(heal_value * cap))
            hp_after = economy.admin_add_hardcore_hp(bot, ally_id, heal_amount)
            info.update({
                "heal_amount": hp_after - hp_before, "hp_before": hp_before,
                "hp_after": hp_after, "target_cap": cap,
            })
            if e.get("scale") == "magic_heal":
                cured_inj = cure_injuries_for_cast(bot, caster_id, ally_id, "heal")   # 💚 vết thương ngoài da mức nhẹ
                if cured_inj:
                    info["injuries_cured"] = cured_inj
        elif t == "ally_shield":
            info["shield_granted"] = round(grant_shield(bot, ally_id, e.get("value", 0.0)))
        elif t == "cleanse_poison":
            # 🧪 Giải Độc Sơ Cấp: chỉ gỡ độc THƯỜNG trở xuống, KHÔNG thanh tẩy Choáng/Đóng Băng/Giam Cầm/Mù.
            info["poison_cleansed"] = cleanse_poison_dots(bot, ally_id, e.get("max_tier"))
            cured_inj = cure_injuries_for_cast(bot, caster_id, ally_id, "detox")      # 🧪 thương tổn do độc mức thường
            if cured_inj:
                info["injuries_cured"] = cured_inj
    return info


def _apply_team_effects(bot, team_ids: list[int], effects: list[dict]) -> dict:
    """special_effects của 1 Skill target_mode="team" — áp ĐỀU cho MỌI id trong
    `team_ids` (Cog tự xác định đúng danh sách đồng đội, kể cả CHÍNH caster nếu muốn tự
    khiên luôn mình)."""
    shield_eff = next((e for e in effects if e["type"] == "team_shield"), None)
    counter_freeze_eff = next((e for e in effects if e["type"] == "counter_freeze"), None)
    shield_granted: dict[int, int] = {}
    for uid in team_ids:
        if shield_eff:
            shield_granted[uid] = round(grant_shield(bot, uid, shield_eff.get("value", 0.0)))
        if counter_freeze_eff:
            arm_counter_freeze(bot, uid, counter_freeze_eff.get("chance", 0.0))
    return {"shield_granted": shield_granted}


def _cast_skill_v2(bot, caster_id: int, target_id: int, skill_data: dict, prof_before: dict,
                    target_ids: "list[int] | None", ally_id: "int | None",
                    rng: "random.Random | None", skill_key: "str | None" = None) -> dict:
    """Rẽ nhánh theo `skill_data["target_mode"]` — xem cast_skill() để biết luồng gọi
    đầy đủ (trừ Mana/Thông Thạo/XP Level đều nằm ở cast_skill(), hàm này CHỈ lo phần
    hiệu ứng thật của skill)."""
    mode = skill_data.get("target_mode", "single")
    effects = skill_data.get("special_effects") or []
    result: dict = {"target_mode": mode}

    if mode == "self":
        result.update(_apply_self_effects(bot, caster_id, effects))
        return result

    if mode == "ally":
        real_ally = ally_id if ally_id is not None else target_id
        result["ally_id"] = real_ally
        result.update(_apply_ally_effects(bot, real_ally, effects, caster_id=caster_id))
        return result

    if mode == "team":
        real_team = list(target_ids) if target_ids else [caster_id]
        result["team_target_ids"] = real_team
        result.update(_apply_team_effects(bot, real_team, effects))
        return result

    base_percent = _compute_base_percent_v2(skill_data, prof_before["level"])
    base_percent, _flex = apply_magic_flex(bot, caster_id, skill_key, base_percent)   # 🔮 thưởng linh hoạt (nếu là phép sơ cấp Ma Thuật)
    if _flex:
        result["magic_flex_bonus"] = _flex

    if mode == "aoe":
        real_targets = list(target_ids) if target_ids else [target_id]
        per_target: dict[int, dict] = {}
        total_damage = 0
        any_landed = False
        for tid in real_targets:
            hit = _apply_damage_special_effects(bot, caster_id, tid, base_percent, effects,
                                                 rng, dot_source=skill_data["name"], skill_data=skill_data,
                                                 skill_key=skill_key)
            per_target[tid] = hit
            total_damage += hit["total_damage"]
            any_landed = any_landed or hit["any_landed"]
        result.update({
            "per_target": per_target,
            "target_ids": real_targets,
            "damage": total_damage,
            "any_landed": any_landed,
            "evaded": not any_landed,
        })
        return result

    # "single" (mặc định) — 1 mục tiêu duy nhất.
    hit = _apply_damage_special_effects(bot, caster_id, target_id, base_percent, effects,
                                         rng, dot_source=skill_data["name"], skill_data=skill_data,
                                         skill_key=skill_key)
    result.update(hit)
    result["damage"] = hit["total_damage"]
    return result


def cast_skill(bot, caster_id: int, target_id: int, skill_key: str, in_duel: bool,
                rng: "random.Random | None" = None,
                target_ids: "list[int] | None" = None,
                ally_id: "int | None" = None) -> dict:
    """Dùng `/duel_skill` TRONG Đấu Ma Pháp — hàm DUY NHẤT Cog cần gọi cho hành động này.

    ⚠️ THAM SỐ `in_duel` (BẮT BUỘC, KHÔNG có default) — LỚP CHẶN THỨ 2, ngay tại tầng
    logic thuần này, phòng trường hợp Cog lỡ quên/bị sửa sai ở đâu đó và vô tình gọi
    hàm này khi `caster_id` KHÔNG thật sự đang trong 1 trận Đấu Ma Pháp đã đăng ký —
    Cog vẫn PHẢI tự tra rồi mới truyền `in_duel=True` vào đây. `in_duel=False` -> trả
    ngay {"ok": False, "reason": "not_in_duel", "skill_name": ...}, KHÔNG đụng
    Mana/HP/Thông Thạo của bất kỳ ai — đứng TRƯỚC CẢ "unknown_skill"/"not_water_element".

    ⚠️ THAM SỐ MỚI `target_ids`/`ally_id` (optional, mặc định None) — CHỈ cần truyền
    khi skill có target_mode tương ứng:
        - target_mode "aoe"  -> `target_ids` = TOÀN BỘ id trong tầm (Cog tự resolve
          qua field_position.py, KHÔNG truyền -> fallback về đúng 1 mình `target_id`).
        - target_mode "team" -> `target_ids` = danh sách đồng đội (KHÔNG truyền ->
          fallback về [`caster_id`] — tự khiên chính mình).
        - target_mode "ally" -> `ally_id` = đúng 1 đồng minh (KHÔNG truyền -> fallback
          dùng `target_id`).
        - target_mode "self"/"single" -> bỏ qua 2 tham số này hoàn toàn.

    Điều kiện chặn khác (trả "ok": False, KHÔNG trừ Mana/không cast gì cả):
        - `skill_key` không tồn tại trong PERSONAL_SKILLS -> reason="unknown_skill".
        - Element khác "water" -> reason="not_water_element".
        - Không đủ Mana (đã trừ giảm giá Thông Thạo) -> reason="not_enough_mana",
          kèm "cost"/"mana_now".
        - Người dùng CHƯA sở hữu skill -> Cog TỰ kiểm tra TRƯỚC khi gọi hàm này (module
          không biết gì về quyền sở hữu).

    Nếu hợp lệ: trừ Mana THẬT, rồi RẼ NHÁNH theo skill_data:
        - CÓ field "dmg_base" (ĐỦ 49 Skill Thuỷ hiện có) -> _cast_skill_v2() (đọc
          target_mode/dmg_base/special_effects, xem khối "⚙️ CƠ CHẾ MỚI V2" phía trên).
        - THIẾU field đó (lưới an toàn, không nên xảy ra) -> hệ subtype CŨ
          (classify_water_subtype()/WATER_SUBTYPE_DAMAGE_PARAMS).
    CUỐI CÙNG (mọi nhánh) CỘNG EXP Thông Thạo cho ĐÚNG skill_key + XP Level chung
    "duel_cast" (cộng DÙ TRÚNG HAY NÉ/KHÔNG GÂY SÁT THƯƠNG GÌ — "mỗi lần cast" tính).

    Trả về dict gộp cả kết quả nhánh trên LẪN thông tin cast chung: {"ok": True,
    "action": "kynang", "skill_key", "skill_name", "tier", "tier_display", "mana_cost",
    "mana_left", "proficiency", "level_xp", "target_mode", + tuỳ target_mode (xem
    _cast_skill_v2()/_apply_*_effects() để biết field cụ thể từng nhánh)}."""
    if not in_duel:
        skill_data = PERSONAL_SKILLS.get(skill_key)
        return {
            "ok": False,
            "reason": "not_in_duel",
            "skill_name": skill_data["name"] if skill_data is not None else None,
        }

    skill_data = PERSONAL_SKILLS.get(skill_key)
    if skill_data is None:
        return {"ok": False, "reason": "unknown_skill"}
    if not has_element(skill_data, "water"):
        return {"ok": False, "reason": "not_water_element", "skill_name": skill_data["name"]}

    can_cast, cost, mana_now = can_cast_skill(bot, caster_id, skill_key, skill_data)
    if not can_cast:
        return {"ok": False, "reason": "not_enough_mana", "cost": cost, "mana_now": mana_now,
                "skill_name": skill_data["name"]}

    _spent_ok, mana_left = user_level.spend_mana(bot, caster_id, cost)
    # _spent_ok LUÔN True ở đây (đã can_cast_skill() check trước) — giữ biến lại chỉ
    # để rõ ràng, không dùng tới nếu False (không thể xảy ra với luồng gọi đúng thứ tự).

    tier = get_skill_tier(skill_data)
    cfg = tier_config(tier)
    prof_before = get_proficiency(bot, caster_id, skill_key)

    if "dmg_base" in skill_data:
        result = _cast_skill_v2(bot, caster_id, target_id, skill_data, prof_before,
                                 target_ids, ally_id, rng, skill_key=skill_key)
    else:
        # LƯỚI AN TOÀN CŨ — skill "water" nào đó lỡ CHƯA gắn field "dmg_base" (không
        # nên xảy ra với 49 skill hiện có, xem docstring đầu file) -> rơi về hệ subtype
        # cũ, KHÔNG crash.
        subtype = classify_water_subtype(skill_data)
        if subtype == "heal":
            result = _resolve_heal(bot, caster_id, cfg)
        elif subtype == "support":
            result = _resolve_support(bot, caster_id)
        else:
            params = WATER_SUBTYPE_DAMAGE_PARAMS[subtype]
            base_percent = (
                cfg["power"] * proficiency_damage_multiplier(prof_before["level"]) * params["dmg_mult"]
                + params["bonus_percent"]
            )
            result = _resolve_incoming(
                bot, caster_id, target_id, base_percent, rng, pierce_block=params["pierce_block"],
                skill_data=skill_data,
            )
            result["water_subtype"] = subtype
            r = rng or random
            landed = not result["evaded"]
            result["target_frozen"] = False
            if landed:
                stacks_after, shattered = _add_soaked_stack(bot, target_id)
                result["soaked_stacks_after"] = stacks_after
                if shattered:
                    result["target_frozen"] = True
                elif params["freeze_direct_chance"] > 0 and r.random() < params["freeze_direct_chance"]:
                    set_frozen(bot, target_id)
                    result["target_frozen"] = True

    prof_result = add_proficiency_exp(bot, caster_id, skill_key, cfg["exp"])
    # ⚠️ XP Level CHUNG ("duel_cast") — CỘNG THÊM, KHÔNG thay thế EXP Thông Thạo riêng
    # skill ở trên. Cùng điều kiện "đã cast thành công" (đã qua hết mọi cửa chặn
    # in_duel/unknown_skill/not_water_element/not_enough_mana phía trên).
    level_xp_result = user_level.add_personal_skill_xp(bot, caster_id, "duel_cast")

    result.update({
        "ok": True,
        "action": "kynang",
        "skill_key": skill_key,
        "skill_name": skill_data["name"],
        "tier": tier,
        "tier_display": cfg["display"],
        "mana_cost": cost,
        "mana_left": mana_left,
        "proficiency": prof_result,
        "level_xp": level_xp_result,
        # 🎒 EXP Thông Thạo VŨ KHÍ — cộng 1 lần/lần cast (kể cả Skill multi_hit/aoe bắn
        # nhiều đòn). None nếu không cầm vũ khí, hoặc đang cầm Gậy/Đũa/Ma Thư (3 lớp
        # "magic" KHÔNG cày track riêng — xem grant_weapon_mastery()).
        "weapon_mastery": grant_weapon_mastery(bot, caster_id),
    })
    return result


# =================================================================
# 🌙 MÊ HOẶC (CHARM/CONTROL) — riêng cho "moon_magic_charm" (Quyến Rũ). Xem khối
# docstring đầu file để biết đầy đủ cơ chế đã chốt. Tách HẲN khỏi cast_skill()/
# classify_water_subtype() ở trên — KHÔNG đụng gì tới pipeline Thuỷ đang chạy.
# =================================================================
CHARM_SKILL_KEY = "moon_magic_charm"

# "mạnh hơn ban đầu" (yêu cầu người dùng) — nhân thêm vào base_percent (giờ lấy từ
# ĐÚNG Tier của Skill thật bị ép dùng, hoặc sàn so_cap 5% nếu nạn nhân không có Skill
# nào — xem execute_charm_command()). TĂNG từ 1.5 -> 2.0 theo yêu cầu ("mạnh hơn nữa"),
# GIẢ ĐỊNH, cùng tinh thần mọi hằng số GIẢ ĐỊNH khác trong file này (TIER_CONFIG,
# SOAKED_DAMAGE_PER_STACK...), chỉnh trực tiếp ở đây nếu thấy quá mạnh/yếu, KHÔNG cần
# sửa gì ở execute_charm_command().
CHARM_CONTROL_DAMAGE_BONUS_MULT = 2.0

# Subtype Skill Thuỷ KHÔNG hợp lệ để ép "tấn công" — hồi máu/tự thủ không có ý nghĩa
# gì khi mục đích của lệnh điều khiển LUÔN là ép ra đòn nhắm vào ai đó (kể cả tự sát).
_CHARM_INVALID_SUBTYPES = frozenset({"heal", "support"})


def _pick_forced_skill(victim_skill_keys: "list[str] | None") -> tuple[str, dict] | None:
    """Lọc `victim_skill_keys` (Cog truyền vào — danh sách skill_key nạn nhân ĐANG SỞ
    HỮU) còn lại đúng những Skill DÙNG ĐƯỢC để ép tấn công (tồn tại trong
    PERSONAL_SKILLS, VÀ:
        - field `"combat"` KHÔNG được là False — data/personal_skills.py đánh dấu rõ
          Kỹ Năng Hỗ Trợ/Phi Chiến Đấu (Ẩn Mật, Né Tránh, Mana Thị, di chuyển...) bằng
          field này, ÁP DỤNG CHO MỌI NHÓM (magic/innate/physical/hybrid/divine/support/
          title...), KHÔNG riêng gì Skill Thuỷ — ép nạn nhân "tấn công" bằng 1 Skill
          vốn không hề gây sát thương (VD Ẩn Mật) là vô nghĩa. `.get("combat", True)`
          mặc định True (an toàn) cho data cũ lỡ thiếu field, khớp is_combat_skill()
          (cogs/personal_skills.py) — 2 nơi PHẢI cùng 1 tiêu chí, không được lệch nhau.
        - NẾU là Skill Thuỷ, subtype riêng của nó (classify_water_subtype()) cũng
          KHÔNG được thuộc _CHARM_INVALID_SUBTYPES — lớp lọc THỨ 2, phòng trường hợp 1
          Skill Thuỷ heal/support lỡ bị gắn nhầm `combat: True` trong data.
    ), rồi random chọn 1. Trả về None nếu `victim_skill_keys` rỗng/None hoặc KHÔNG còn
    skill nào hợp lệ sau khi lọc — nơi gọi tự rơi về sàn so_cap cố định (xem docstring
    execute_charm_command())."""
    if not victim_skill_keys:
        return None
    candidates: list[tuple[str, dict]] = []
    for key in victim_skill_keys:
        skill_data = PERSONAL_SKILLS.get(key)
        if skill_data is None:
            continue
        if not skill_data.get("combat", True):
            continue
        if has_element(skill_data, "water") and classify_water_subtype(skill_data) in _CHARM_INVALID_SUBTYPES:
            continue
        candidates.append((key, skill_data))
    if not candidates:
        return None
    return random.choice(candidates)


def _get_charm_raw(bot) -> dict:
    if not hasattr(bot, "player_charm_state"):
        bot.player_charm_state = {}
    return bot.player_charm_state


# ⚠️ MỚI — bonus "sức mê hoặc" (VD +25% từ Nguyệt Vu Nữ, xem
# cogs/personal_skills.py::NGUYET_VU_NU_AOE_BONUS_PERCENT) TÁCH RIÊNG khỏi
# player_charm_state (vẫn giữ NGUYÊN dạng dict[victim_id, controller_id] cũ, không phá
# bất kỳ chỗ nào khác đang đọc nó như 1 int đơn thuần) — dict[victim_id, float] (VD
# 0.25 = +25%), CHỈ tồn tại entry khi > 0 (không lưu 0.0 tràn lan). Ý NGHĨA CƠ CHẾ THẬT:
# khuếch đại ngưỡng Thông Thạo `controller_id` cần vượt qua ở check_and_maybe_break_charm()
# — bonus càng cao, nạn nhân càng khó thoát Mê Hoặc, đúng tinh thần "sức mê hoặc tăng
# thêm X%" thay vì chỉ là 1 dòng text trang trí như bản trước.
def _get_charm_power_raw(bot) -> dict:
    if not hasattr(bot, "player_charm_power_bonus"):
        bot.player_charm_power_bonus = {}
    return bot.player_charm_power_bonus


def get_charm_power_bonus(bot, victim_id: int) -> float:
    """% bonus sức mê hoặc (VD 0.25) đang áp cho ĐÚNG lần Mê Hoặc hiện tại của
    `victim_id` — 0.0 (trung tính) nếu không có bonus nào hoặc không bị mê hoặc."""
    return _get_charm_power_raw(bot).get(victim_id, 0.0)


def get_charm_controller(bot, victim_id: int) -> int | None:
    """ID người ĐANG điều khiển `victim_id`, None nếu `victim_id` không bị mê hoặc."""
    return _get_charm_raw(bot).get(victim_id)


def is_charmed_by(bot, victim_id: int, controller_id: int) -> bool:
    """True nếu `victim_id` ĐANG bị ĐÚNG `controller_id` (không phải ai khác) mê hoặc."""
    return _get_charm_raw(bot).get(victim_id) == controller_id


def get_victims_of(bot, controller_id: int) -> list[int]:
    """Danh sách TOÀN BỘ victim_id đang bị `controller_id` mê hoặc (rỗng nếu không ai)
    — dùng khi Cog cần biết "đang điều khiển những ai" để xác định phạm vi 1 câu lệnh
    chat KHÔNG kèm mention nạn nhân nào (áp dụng cho CẢ danh sách này)."""
    return [vid for vid, cid in _get_charm_raw(bot).items() if cid == controller_id]


def apply_charm(bot, controller_id: int, victim_id: int, power_bonus_percent: float = 0.0) -> None:
    """Gắn `victim_id` vào quyền điều khiển của `controller_id` — GHI ĐÈ nếu
    `victim_id` trước đó đang bị 1 người khác mê hoặc (người mê hoặc SAU giành quyền,
    KHÔNG cộng dồn 2 người cùng điều khiển 1 nạn nhân).

    `power_bonus_percent` — MỚI, mặc định 0.0 (tương thích ngược 100% cho mọi chỗ gọi
    cũ chưa truyền tham số này) — VD 0.25 nếu lần mê hoặc này được Nguyệt Vu Nữ khuếch
    đại, xem check_and_maybe_break_charm() để biết cách áp dụng thật. GHI ĐÈ (không
    cộng dồn) y hệt controller_id — mỗi lần apply_charm() lại là 1 lần mê hoặc MỚI,
    bonus cũ (nếu có) của lần trước bị thay hẳn bằng bonus lần này (0.0 nếu lần này
    không có Nguyệt Vu Nữ hỗ trợ)."""
    _get_charm_raw(bot)[victim_id] = controller_id
    power = _get_charm_power_raw(bot)
    if power_bonus_percent > 0:
        power[victim_id] = power_bonus_percent
    else:
        power.pop(victim_id, None)


def clear_charm(bot, victim_id: int) -> None:
    """Xoá sạch trạng thái Mê Hoặc của `victim_id` (kể cả bonus sức mê hoặc đi kèm,
    nếu có), an toàn nếu vốn không bị mê hoặc."""
    _get_charm_raw(bot).pop(victim_id, None)
    _get_charm_power_raw(bot).pop(victim_id, None)


def check_and_maybe_break_charm(bot, victim_id: int) -> bool:
    """Gọi TRƯỚC MỖI LẦN có người định ra lệnh cho `victim_id` (execute_charm_command()
    tự gọi hàm này, Cog KHÔNG cần gọi tay) — so Thông Thạo CHARM_SKILL_KEY HIỆN TẠI của
    nạn nhân với người đang điều khiển. Nạn nhân CAO HƠN ngưỡng (không phải bằng — bằng
    vẫn tính là chưa vượt qua được) -> tự phá charm NGAY (xoá khỏi player_charm_state),
    trả về True. False nếu `victim_id` không bị mê hoặc HOẶC vẫn còn bị mê hoặc bình
    thường.

    ⚠️ Ngưỡng so sánh KHÔNG còn thuần là `controller_level` — nếu lần mê hoặc này có
    bonus sức mê hoặc (get_charm_power_bonus(), VD +25% từ Nguyệt Vu Nữ), ngưỡng được
    khuếch đại lên `controller_level * (1 + bonus)` (làm tròn LÊN — có lợi cho người
    điều khiển, tránh 1 khuếch đại lẻ % bị bo tròn xuống mất tác dụng) TRƯỚC khi so với
    Thông Thạo nạn nhân, khiến nạn nhân CẦN Thông Thạo CAO HƠN mới thoát được — đúng
    đúng tinh thần "sức mê hoặc tăng thêm X%" thay vì chỉ là text hiển thị."""
    controller_id = get_charm_controller(bot, victim_id)
    if controller_id is None:
        return False
    victim_level = get_proficiency(bot, victim_id, CHARM_SKILL_KEY)["level"]
    controller_level = get_proficiency(bot, controller_id, CHARM_SKILL_KEY)["level"]
    bonus = get_charm_power_bonus(bot, victim_id)
    effective_threshold = math.ceil(controller_level * (1 + bonus)) if bonus > 0 else controller_level
    if victim_level > effective_threshold:
        clear_charm(bot, victim_id)
        return True
    return False


def cast_charm(bot, caster_id: int, target_ids: list[int], power_bonus_percent: float = 0.0) -> dict:
    """Dùng RIÊNG cho Skill "Quyến Rũ" (CHARM_SKILL_KEY) — Cog gọi hàm này THAY VÌ
    cast_skill() khi phát hiện `skill_key == CHARM_SKILL_KEY` ở `/kynang` (bất kể đang
    trong 1 trận Đấu Ma Pháp đã đăng ký hay không — GIỐNG hệt cách Skill Thuỷ "gây sát
    thương thật kể cả ngoài trận", xem docstring cogs/personal_skills.py — KHÔNG có
    tham số `in_duel` vì Mê Hoặc không cần "đang đấu" mới dùng được).

    `target_ids` — Cog TỰ quyết định độ dài: [1 người] nếu `caster_id` KHÔNG mang danh
    hiệu 🌙 Nguyệt Vu Nữ, [N người] nếu CÓ (danh sách mục tiêu hợp lệ do Cog tự lọc,
    module này không biết gì về "hợp lệ" nghĩa là gì — VD trong tầm đánh hay không).

    `power_bonus_percent` — MỚI, mặc định 0.0 (tương thích ngược) — bonus "sức mê hoặc"
    (VD 0.25 = +25%, xem cogs/personal_skills.py::NGUYET_VU_NU_AOE_BONUS_PERCENT) áp
    ĐỀU cho MỌI người trong `target_ids` của lần cast này (xem apply_charm()/
    check_and_maybe_break_charm() để biết cơ chế thật đứng sau con số này).

    Mana/Thông Thạo chỉ tốn/cộng ĐÚNG 1 LẦN cho dù `target_ids` có bao nhiêu người (1
    lần cast, không phải cast riêng từng người) — KHÁC cast_skill() (vốn chỉ nhận 1
    target_id) nên viết hàm riêng thay vì gọi lặp cast_skill() cho từng người (sẽ trừ
    Mana N lần sai).

    Trả về {"ok": False, "reason": "unknown_skill"|"not_enough_mana", ...} nếu chặn,
    hoặc {"ok": True, "action": "kynang", "skill_key", "skill_name", "mana_cost",
    "mana_left", "proficiency", "level_xp", "charmed_ids": list[int]} nếu thành công."""
    skill_data = PERSONAL_SKILLS.get(CHARM_SKILL_KEY)
    if skill_data is None:
        return {"ok": False, "reason": "unknown_skill"}

    can_cast, cost, mana_now = can_cast_skill(bot, caster_id, CHARM_SKILL_KEY, skill_data)
    if not can_cast:
        return {"ok": False, "reason": "not_enough_mana", "cost": cost, "mana_now": mana_now,
                "skill_name": skill_data["name"]}

    _spent_ok, mana_left = user_level.spend_mana(bot, caster_id, cost)

    for victim_id in target_ids:
        apply_charm(bot, caster_id, victim_id, power_bonus_percent=power_bonus_percent)

    tier = get_skill_tier(skill_data)
    cfg = tier_config(tier)
    prof_result = add_proficiency_exp(bot, caster_id, CHARM_SKILL_KEY, cfg["exp"])
    level_xp_result = user_level.add_personal_skill_xp(bot, caster_id, "duel_cast")

    return {
        "ok": True,
        "action": "kynang",
        "skill_key": CHARM_SKILL_KEY,
        "skill_name": skill_data["name"],
        "tier": tier,
        "tier_display": cfg["display"],
        "mana_cost": cost,
        "mana_left": mana_left,
        "proficiency": prof_result,
        "level_xp": level_xp_result,
        "charmed_ids": list(target_ids),
    }


def execute_charm_command(bot, controller_id: int, victim_id: int,
                           attack_target_id: int | None,
                           victim_skill_keys: "list[str] | None" = None,
                           rng: "random.Random | None" = None) -> dict:
    """Thực thi ĐÚNG 1 hành động bị ép cho `victim_id` — ĐIỂM GỌI DUY NHẤT Cog cần
    dùng khi `on_message` bắt được 1 câu chat khớp từ khoá điều khiển của người đang
    mang quyền điều khiển `victim_id`. KHÔNG giới hạn tần suất (Cog KHÔNG cần tự gài
    cooldown/Ô Hành Động cho hành động này — theo đúng yêu cầu "không giới hạn gì cả").

    `attack_target_id` — None nghĩa là "tự sát" (`victim_id` tự đánh CHÍNH MÌNH, dùng
    lại `_resolve_incoming()` với attacker_id == target_id == victim_id); khác None
    nghĩa là ép `victim_id` tấn công đúng người đó.

    `victim_skill_keys` — danh sách skill_key `victim_id` ĐANG SỞ HỮU (Cog tự tra qua
    core/soul_book.py hay bảng sở hữu tương ứng — module này KHÔNG biết gì về "sở hữu",
    giữ đúng phạm vi thuần, xem ghi chú tại cast_skill()). Bỏ trống/None vẫn chạy được
    bình thường, chỉ là rơi thẳng về nhánh "không có Ma Pháp" bên dưới.

    LUÔN tự kiểm tra lại quyền điều khiển + Thông Thạo TRƯỚC khi thực thi:
        - `controller_id` KHÔNG thật sự đang điều khiển `victim_id` (đã hết hạn/chưa
          từng mê hoặc/bị người khác giành mất) -> {"ok": False, "reason": "not_charmed"}.
        - Thông Thạo `victim_id` VỪA vượt qua `controller_id`
          (check_and_maybe_break_charm()) -> charm tự vỡ NGAY, KHÔNG thực thi hành
          động, trả về {"ok": False, "reason": "charm_broken"}.

    TÍNH SÁT THƯƠNG (xem điểm 4-6 ở khối docstring đầu file để biết đầy đủ lý do):
        - CÓ Skill hợp lệ trong `victim_skill_keys` (_pick_forced_skill()) -> random
          chọn 1, base_percent = TIER_CONFIG[tier]["power"] của ĐÚNG Skill đó, và NẾU
          là Skill Thuỷ thì còn áp thêm dmg_mult/bonus_percent/pierce_block của đúng
          subtype (giống hệt cast_skill() thật) + cộng stack Ướt Sũng/roll Đóng Băng
          cho mục tiêu nếu đòn trúng — CHỈ khác cast_skill() ở chỗ KHÔNG trừ Mana/không
          cộng Thông Thạo (nạn nhân bị ép, không chủ động thi triển).
        - KHÔNG có Skill hợp lệ nào -> base_percent = TIER_CONFIG["so_cap"]["power"]
          (5%, CỐ ĐỊNH — không còn random với 2% tay không như bản cũ).
      Cả 2 nhánh đều NHÂN THÊM CHARM_CONTROL_DAMAGE_BONUS_MULT. Dùng LẠI
    _resolve_incoming() nên vẫn tôn trọng Block/Evade/Focus ĐANG GÀI SẴN của 2 bên như
    1 đòn tấn công thật bình thường.

    Trả về (thành công): dict y hệt _resolve_incoming() + {"ok": True,
    "action": "charm_control", "victim_id", "controller_id", "attack_target_id"
    (LUÔN điền đúng người bị đánh, kể cả tự sát), "is_suicide": bool,
    "forced_skill_key": str | None, "forced_skill_name": str | None,
    "forced_skill_tier": str | None, "forced_skill_tier_display": str | None,
    "water_subtype": str | None, "target_frozen": bool,
    "soaked_stacks_after": int | None} — 6 field cuối là None/False nếu rơi vào nhánh
    "không có Skill" (Cog tự hiển thị UI phù hợp: có forced_skill_name -> build embed
    dạng "thi triển <tên Skill>", None -> build embed "tự đánh" như bản cũ)."""
    if get_charm_controller(bot, victim_id) != controller_id:
        return {"ok": False, "reason": "not_charmed"}

    if check_and_maybe_break_charm(bot, victim_id):
        return {"ok": False, "reason": "charm_broken"}

    r = rng or random
    real_target_id = victim_id if attack_target_id is None else attack_target_id

    picked = _pick_forced_skill(victim_skill_keys)
    forced_skill_key = forced_skill_name = forced_skill_tier = forced_skill_tier_display = None
    water_subtype = None
    target_frozen = False
    soaked_stacks_after = None

    if picked is not None:
        forced_skill_key, skill_data = picked
        forced_skill_name = skill_data["name"]
        forced_skill_tier = get_skill_tier(skill_data)
        cfg = tier_config(forced_skill_tier)
        forced_skill_tier_display = cfg["display"]

        pierce_block = False
        ignore_evade = False
        forced_freeze_guaranteed = False
        forced_freeze_chance = 0.0
        is_water = has_element(skill_data, "water")
        if "dmg_base" in skill_data:
            # ✅ ĐƯỜNG CHÍNH — skill có field dmg_base thật (ĐỦ 49 Skill Thuỷ hiện có)
            # -> dùng ĐÚNG số dmg_base của nó thay vì % chung theo Tier, giữ nguyên tinh
            # thần "mỗi skill 1 sức mạnh riêng" kể cả khi bị ép thi triển qua Mê Hoặc.
            base_percent = skill_data["dmg_base"]
            effects = skill_data.get("special_effects") or []
            pierce_block = any(e["type"] == "pierce_block" for e in effects)
            ignore_evade = any(e["type"] == "ignore_evade" for e in effects)
            forced_freeze_guaranteed = any(e["type"] == "guaranteed_freeze" for e in effects)
            freeze_eff = next((e for e in effects if e["type"] == "bonus_freeze_chance"), None)
            forced_freeze_chance = freeze_eff.get("chance", 0.0) if freeze_eff else 0.0
            if is_water:
                water_subtype = classify_water_subtype(skill_data)  # chỉ để hiển thị, KHÔNG dùng tính dame.
        elif is_water:
            # Lưới an toàn CŨ — Skill Thuỷ lỡ thiếu dmg_base (không nên xảy ra).
            water_subtype = classify_water_subtype(skill_data)
            params = WATER_SUBTYPE_DAMAGE_PARAMS[water_subtype]
            base_percent = cfg["power"] * params["dmg_mult"] + params["bonus_percent"]
            pierce_block = params["pierce_block"]
            forced_freeze_chance = params["freeze_direct_chance"]
        else:
            base_percent = cfg["power"]
        base_percent *= CHARM_CONTROL_DAMAGE_BONUS_MULT

        result = _resolve_incoming(bot, victim_id, real_target_id, base_percent, rng,
                                    pierce_block=pierce_block, ignore_evade=ignore_evade,
                                    skill_data=skill_data,
                                    apply_sword_path=False)   # bị ép đánh: không tốn mana/MPKK

        if is_water and not result["evaded"]:
            stacks_after, shattered = _add_soaked_stack(bot, real_target_id)
            soaked_stacks_after = stacks_after
            if shattered:
                target_frozen = True
            elif forced_freeze_guaranteed:
                set_frozen(bot, real_target_id)
                target_frozen = True
            elif forced_freeze_chance > 0 and r.random() < forced_freeze_chance:
                set_frozen(bot, real_target_id)
                target_frozen = True
    else:
        base_percent = TIER_CONFIG["so_cap"]["power"] * CHARM_CONTROL_DAMAGE_BONUS_MULT
        result = _resolve_incoming(bot, victim_id, real_target_id, base_percent, rng,
                                    apply_sword_path=False)   # bị ép đánh: không tốn mana/MPKK

    result.update({
        "ok": True,
        "action": "charm_control",
        "victim_id": victim_id,
        "controller_id": controller_id,
        "attack_target_id": real_target_id,
        "is_suicide": attack_target_id is None,
        "forced_skill_key": forced_skill_key,
        "forced_skill_name": forced_skill_name,
        "forced_skill_tier": forced_skill_tier,
        "forced_skill_tier_display": forced_skill_tier_display,
        "water_subtype": water_subtype,
        "target_frozen": target_frozen,
        "soaked_stacks_after": soaked_stacks_after,
    })
    return result