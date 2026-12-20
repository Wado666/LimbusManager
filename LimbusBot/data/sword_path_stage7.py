"""data/sword_path_stage7.py — CẤP 7 "KIẾM THUẬT THẦN CẤP" (Hình Thái Thần Giả / "Kiếm Thần", "Thủy Thần", "Bắc Thần")

PURE PYTHON (không import discord/config). Cấp 7 KHÔNG có thanh XP: đây là một NGAI VÀNG, không phải một mốc luyện.
File này chứa: luật ghế thần theo từng lưu phái, 3 đường lên thần (nhận ngôi / lễ kế vị / tranh danh / nhường ngôi),
hiệu ứng chiến đấu của thần, danh hiệu Hồn Thư + danh hiệu tự đặt (Bắc Thần có Đệ Nhất/Nhị/Tam), và các hàm thuần để core gọi.

===================================================================
QUY LUẬT CỦA CẤP 7 (rút ra từ nguyên mẫu — nhân vật chỉ minh hoạ quy luật, KHÔNG thêm nhân vật)
===================================================================
1. Thần Cấp = danh hiệu GẮN VỚI LƯU PHÁI. Lên thần không phải chuyện đủ XP: là chuyện CHIẾM MỘT GHẾ của lưu phái.
   Ứng viên luôn là một Kiếm Thánh (Cấp 6) của đúng lưu phái đó. Mỗi lưu phái một luật ngồi ghế khác nhau:

   KIẾM THẦN LƯU — luật nguyên thủy, "cá lớn nuốt cá bé", KHÔNG nhường ngôi:
     * Ghế trống (chưa có thần): Kiếm Thánh lên Thánh SỚM NHẤT (saint_since nhỏ nhất) được đưa thẳng lên làm Kiếm Thần,
       không cần điều kiện nào thêm.
     * Ghế đã có thần: chuyển sang TRANH DANH — ứng viên phải tự tay hạ (KO, PvP thật) vị Kiếm Thần đương nhiệm.
       Thắng = lên ngôi ngay; thần thua bị truất, tụt về Kiếm Thánh.

   THỦY THẦN LƯU — bài bản, KHÔNG tranh danh:
     * Điều kiện: Thủy Thánh đã LĨNH NGỘ >= 3/5 Ngũ Bí Kỹ của lưu phái (s6.SAINT_ENTRY_RULES) và Thánh Đạo chín (XP Cấp 6 đầy).
     * Chỉ ngồi ghế qua LỄ KẾ VỊ, khi thần đương nhiệm QUA ĐỜI hoặc TRUYỀN LẠI NGÔI VỊ (có thể chỉ định người kế vị trước).
       Thần đương nhiệm còn tại vị thì không ai cướp được ghế.
     * Ghế chưa từng có thần: Thủy Thánh đủ điều kiện, lên Thánh sớm nhất, được đưa thẳng lên (cùng tinh thần Kiếm Thần).
     * Nhiều người đủ điều kiện cùng lúc: người được chỉ định > nhiều Ngũ Bí Kỹ khó hơn > lên Thánh sớm hơn.

   BẮC THẦN LƯU — dị biệt, NHIỀU thần cùng lúc (mặc định tối đa 3: Đệ Nhất / Đệ Nhị / Đệ Tam):
     * Không đòi thông thạo bí kỹ nào. Hai đường vào ghế (đủ một là lên):
         (a) NHƯỜNG DANH HIỆU: một Bắc Thần đương nhiệm trao danh hiệu cho một Bắc Thánh — người trao VẪN GIỮ ghế
             (đúng nguyên mẫu: hai Bắc Thần tồn tại cùng lúc);
         (b) TRANH DANH: hạ (KO, PvP thật) một Bắc Thần đương nhiệm. Còn ghế -> vào thêm một ghế, không ai bị truất;
             hết ghế -> THAY THẾ người thua, kế thừa số thứ tự của họ.
     * Ghế trống hoàn toàn: Bắc Thánh lên Thánh sớm nhất được đưa thẳng lên (như Kiếm Thần).
     * Muốn có hơn số ghế hiện tại: phải được TẤT CẢ Bắc Thần đương nhiệm đồng ý (north_cap +1 mỗi lần, trần NORTH_HARD_CAP).

2. Mỗi người chơi chỉ giữ TỐI ĐA 1 ghế thần (GOD_SEATS_PER_PLAYER). Ghế gắn với (user_id, class_key) của trường phái kiếm đang
   mang danh Thánh — vì cấp độ tính theo từng trường phái.
3. Thần mất ghế (bị truất / qua đời / thoái vị) -> tụt về Cấp 6 (Thánh) nếu còn sống. Sức mạnh Thánh Cấp KHÔNG mất.
4. Thần vẫn là Thánh về mặt cơ chế: s6.saint_combat_modifiers / s6.active_flags vẫn áp dụng. XP KHÔNG reset khi lên thần
   (khác các cấp trước) — vì s6 nhân đặc trưng lưu phái theo xp/STAGE6_XP_REQUIRED, reset sẽ làm thần yếu hơn lúc còn là Thánh.
5. DANH HIỆU:
     * Hồn Thư — dòng Chức Nghiệp: "<Môn phái> Kiếm Thần" (vd "Thủy Thần Lưu Kiếm Thần"), TRỘI HƠN Kiếm Thánh/Vương/Siêu.
       Các danh hiệu thấp hơn không hiện nữa (cơ chế s4.hon_thu_title tự xử lý khi register_titles() đã đăng ký Cấp 7).
     * Hồn Thư — dòng Danh Hiệu (người chơi tự đặt, hiện TRÊN dòng Chức Nghiệp):
         cơ chế 1:  <Lưu phái Thần> + <tên>                      -> "Thủy Thần Ren"
         cơ chế 2:  Bắc Thần thêm số thứ tự                      -> "Bắc Thần Đệ Nhất Ren"
         cơ chế 3:  <từ khoá> + <Lưu phái Thần> (+ Đệ…) + <tên>  -> "Cuồng Thủy Thần Ren", "Cuồng Bắc Thần Đệ Tam Ren"
       Phần "Thần" và "Đệ + số" do HỆ THỐNG gán theo ghế thật, người chơi không sửa được -> không thể giả thần/giả thứ hạng.
       ⚙️ Giả định: số thứ tự đặt SAU chữ "Thần", TRƯỚC tên.

===================================================================
DỮ LIỆU LƯU THÊM
===================================================================
WORLD STATE (1 bản toàn server — pure dict, core tự lưu; dựng bằng new_state()):
    {"seats": {school_key: [{"user_id", "class_key", "ordinal", "since", "designated"}]},
     "north_cap": int,
     "vacancies": {school_key: {"since", "reason", "former", "designated"}}}
record["classes"][class_key] thêm:
    "saint_since"        : float | None   — mốc lên Thánh (core gọi mark_saint_since ngay sau s6.apply_saint_promotion)
    "god_path"           : "first_saint" | "succession_ceremony" | "title_match" | "north_grant" | None
    "god_ordinal"        : int | None     — chỉ Bắc Thần (1 = Đệ Nhất)
    "god_since"          : float | None
    "god_granted_by"     : int | None     — user_id Bắc Thần đã nhường danh hiệu
    "god_trial_wins"     : list[int]      — user_id thần đã hạ (Tranh Danh Thần)
    "god_trial_lost_at"  : float | None
    "god_lost_at"        : float | None;  "god_lost_reason": "deposed" | "death" | "abdicate" | "inactive" | None
Khi lên Cấp 7: stage=7, xp GIỮ NGUYÊN, log..log6 / arts6 giữ nguyên.

===================================================================
CÁCH core/sword_path.py DÙNG
===================================================================
  Ngay sau s6.apply_saint_promotion(cs):    s7.mark_saint_since(cs, now)
  Mỗi khi có người lên Thánh / ghế vừa trống (cron nhẹ cũng được):
      cands = [(uid, class_key, cs), ...]   # mọi Thánh cùng lưu phái
      res = s7.try_fill_seat(state, school_key, cands, now)    # ghế trống hoàn toàn -> {"user_id","class_key","path","seat"} | None
  Tranh Danh Thần (Kiếm Thần Lưu / Bắc Thần Lưu), đấu tay đôi PvP thật, KO:
      if s7.can_challenge_god(challenger_cs, now): ...cho phép thách đấu một thần đương nhiệm cùng lưu phái...
      s7.record_god_duel_win(state, winner_id, winner_cs, loser_id, loser_cs, ko=True)
      s7.record_god_duel_loss(loser_cs, now)                    # chỉ có tác dụng nếu người thua chưa là thần
      if s7.can_god_promote_by_match(state, winner_id, winner_cs):
          seat = s7.apply_title_match_promotion(state, winner_id, class_key, winner_cs, loser_id, loser_cs, now)
  Thủy Thần Lưu:
      s7.designate_successor(state, "thuy_than", incumbent_id, successor_id)     # tuỳ chọn
      s7.vacate_seat(state, "thuy_than", incumbent_id, "death" | "abdicate", now, cs=incumbent_cs)
      s7.try_fill_seat(state, "thuy_than", cands, now)                           # = lễ kế vị
  Bắc Thần Lưu:
      s7.grant_north_title(state, giver_id, grantee_id, grantee_class, grantee_cs, now) -> (seat|None, reason|None)
      s7.expand_north_seats(state, approver_ids)
  Chiến đấu: s7.god_combat_modifiers(cs) CỘNG THÊM vào stage3 + s5.king_combat_modifiers + s6.saint_combat_modifiers
             (core nhớ kẹp s3.COUNTER_MULT_MAX / COUNTER_VALUE_MAX cho counter_mult).
  Hồn Thư: dòng Chức Nghiệp = s4.hon_thu_title(school, s7.shown_stage(cs));
           dòng Danh Hiệu     = s7.compose_for(cs, rec.get("sword_title")).
           Nhập từ khoá/tên dùng s7.sanitize_title_keyword / s7.sanitize_title_name (chặn giả Đệ Nhất, giả Thánh…).
  Số Thánh theo ghế Thánh (s6.SAINT_SEATS_PER_SCHOOL): core đếm cả thần (stage >= 6), vì thần vẫn giữ ghế Thánh.
  Skill: s4.SKILL_TIER_REQUIRED_STAGE["nhuc_tram_cot_doan"] = SWORD_PATH_STAGE_COUNT = 7 -> bậc cuối tự mở ở Cấp 7.
"""
from __future__ import annotations

from data import sword_path as sp
from data import sword_path_stage4 as s4
from data import sword_path_stage6 as s6

STAGE = 7

# ===================================================================
# ⚙️ KHÔNG CÓ XP / THẦY Ở CẤP 7
# ===================================================================
STAGE7_XP_REQUIRED: float | None = None            # ngai vàng, không phải thanh luyện
STAGE7_MASTERY_EXP_PER_SESSION = int(getattr(sp, "STAGE7_MASTERY_EXP_PER_SESSION", 48))   # Cấp 6 = 42
STAGE7_TEACHERS: dict[str, dict] = {}
STAGE7_TEACHER_KEYS: list[str] = []
STAGE7_FORCE_SELF_TRAINING = True

# ===================================================================
# 🏷️ DANH HIỆU
# ===================================================================
GOD_TITLE = "Kiếm Thần"
SCHOOL_TITLES_S7: dict[str, str] = {"kiem_than": "Kiếm Thần", "thuy_than": "Thủy Thần", "bac_than": "Bắc Thần"}
ORDINAL_NAMES: dict[int, str] = {
    1: "Đệ Nhất", 2: "Đệ Nhị", 3: "Đệ Tam", 4: "Đệ Tứ", 5: "Đệ Ngũ",
    6: "Đệ Lục", 7: "Đệ Thất", 8: "Đệ Bát", 9: "Đệ Cửu",
}
ORDINAL_SCHOOLS: frozenset[str] = frozenset({"bac_than"})      # lưu phái có số thứ tự


def register_titles() -> None:
    """Đăng ký tên Cấp 7 vào Hồn Thư (idempotent). s4.hon_thu_title tự lấy cấp cao nhất; s6.school_level_title tự lấy
    bảng gần nhất <= stage."""
    s4.HON_THU_STAGE_TITLES[STAGE] = GOD_TITLE
    level_titles = getattr(s6, "_LEVEL_TITLES", None)
    if isinstance(level_titles, dict):
        level_titles[STAGE] = SCHOOL_TITLES_S7


register_titles()

# ===================================================================
# 🪑 GHẾ THẦN
# ===================================================================
GOD_SEATS_BASE: dict[str, int] = {"kiem_than": 1, "thuy_than": 1, "bac_than": 3}
NORTH_SCHOOL = "bac_than"
NORTH_HARD_CAP = 9
GOD_SEATS_PER_PLAYER = 1

# Luật ghế từng lưu phái.
GOD_SCHOOL_RULES: dict[str, dict] = {
    # fill_requires_entry: nhận ngôi khi ghế trống có đòi điều kiện lĩnh ngộ không (Kiếm/Bắc: không; Thủy: có)
    "kiem_than": {"title_match": True,  "succession": False, "grant": False, "fill_requires_entry": False, "entry": "peak"},
    "thuy_than": {"title_match": False, "succession": True,  "grant": False, "fill_requires_entry": True,  "entry": "five_secrets"},
    "bac_than":  {"title_match": True,  "succession": False, "grant": True,  "fill_requires_entry": False, "entry": "peak"},
}
TITLE_MATCH_SCHOOLS: frozenset[str] = frozenset(k for k, r in GOD_SCHOOL_RULES.items() if r["title_match"])

# Thủy Thần: 3/5 Ngũ Bí Kỹ (Bác Đoạt Kiếm Giới là bí kỹ thứ 6, không tính để đủ điều kiện nhưng được ưu tiên khi xếp hạng).
THUY_FIVE_SECRETS: tuple[str, ...] = ("luu", "khieu_khich", "cam_nhan", "quet_vat_the", "tu_dong_phan_kich")
THUY_MIN_SECRETS = 3
THUY_ART_WEIGHT: dict[str, float] = {"quet_vat_the": 1.5, "tu_dong_phan_kich": 1.5, "bac_doat_kiem_gioi": 2.0}   # hai bí kỹ khó + bí kỹ hợp nhất
SUCCESSION_DESIGNATION_SCHOOLS: frozenset[str] = frozenset({"thuy_than"})
VACANCY_REASONS: tuple[str, ...] = ("death", "abdicate", "inactive")
# 💀 Chết thật (cạn Sinh Mệnh Tuần) -> mất ghế, hồi sinh về Thánh và phải lên thần lại.
#   Thủy / Bắc: GIỮ tiến độ Thánh -> Thần (xp, bí kỹ, trận thắng Tranh Danh, thứ tự lên Thánh).
#   Kiếm: cá lớn nuốt cá bé -> RESET toàn bộ tiến độ đó, thứ tự "lên Thánh sớm nhất" tính lại từ lúc chết.
DEATH_RESETS_PROGRESS: frozenset[str] = frozenset({"kiem_than"})
# 🔁 Thần cũ (chết / thoái vị) được QUAY LẠI ghế khi KHÔNG còn ứng viên nào khác, nhưng phải chờ hết cooldown này
#   (tính từ lúc ghế trống). Có người khác đủ điều kiện thì người đó lên trước. `now` truyền vào phải CÙNG ĐƠN VỊ với cooldown.
FORMER_GOD_RETURN_COOLDOWN_WORLD_DAYS = 30.0   # ⚙️ giả định, chỉnh theo ý bạn

# Tranh Danh Thần
GOD_DUEL_WINS_REQUIRED = 1
GOD_DUEL_KO_ONLY = True                       # đầu hàng KHÔNG tính
GOD_DUEL_LOSS_COOLDOWN_WORLD_DAYS = 90.0      # nặng hơn Thử Thánh (60). `now` truyền vào phải CÙNG ĐƠN VỊ với cooldown.
GOD_MUST_ACCEPT_CHALLENGE = True              # core: thần đương nhiệm không được từ chối trận Tranh Danh hợp lệ
# ⚠️ Chống thông đồng / tài khoản phụ: chỉ tính đối thủ KHÁC NHAU (user_id); core chỉ gọi khi đấu tay đôi PvP thật.

PATH_FIRST_SAINT = "first_saint"
PATH_CEREMONY = "succession_ceremony"
PATH_TITLE_MATCH = "title_match"
PATH_NORTH_GRANT = "north_grant"

# ===================================================================
# ⚡ HIỆU ỨNG THẦN CẤP (CỘNG THÊM lên stage3 + king + saint; khoá khớp core)
# ===================================================================
GOD_BASE_TRAITS: dict[str, float] = {"damage_mult": 0.08, "speed_mult": 0.08}
GOD_SCHOOL_TRAITS: dict[str, dict[str, float]] = {      # ngồi ghế là đầy đủ, không nhân tiến độ
    "kiem_than": {"damage_mult": 0.10, "speed_mult": 0.08},
    "thuy_than": {"speed_mult": 0.08, "counter_mult": 0.35},     # core kẹp s3.COUNTER_MULT_MAX / COUNTER_VALUE_MAX
    "bac_than":  {"stamina_cost_mult": -0.12, "combo_mult": 0.10},
}

STAGE_QUALIFICATIONS: dict[int, tuple[str, ...]] = {
    7: ("sword_god_title", "god_seat_holder"),
}
NORTH_EXTRA_QUALIFICATIONS: tuple[str, ...] = ("north_grant_right", "north_expansion_vote")


# ===================================================================
# 🧮 TRẠNG THÁI TOÀN SERVER
# ===================================================================
def new_state() -> dict:
    return {"seats": {k: [] for k in sp.SWORD_SCHOOL_KEYS}, "north_cap": GOD_SEATS_BASE[NORTH_SCHOOL], "vacancies": {}}


def _seats(state: dict, school: str) -> list[dict]:
    return state.setdefault("seats", {}).setdefault(school, [])


def _school(cs: dict | None) -> str:
    return (cs or {}).get("school") or sp.DEFAULT_SWORD_SCHOOL


def seat_capacity(state: dict, school: str) -> int:
    if school == NORTH_SCHOOL:
        return int(state.get("north_cap", GOD_SEATS_BASE[NORTH_SCHOOL]))
    return GOD_SEATS_BASE.get(school, 1)


def seat_available(state: dict, school: str) -> bool:
    return len(_seats(state, school)) < seat_capacity(state, school)


def gods_of(state: dict, school: str) -> list[dict]:
    return sorted(_seats(state, school), key=lambda s: (s.get("ordinal") or 0, s.get("since") or 0.0))


def seat_of(state: dict, user_id: int) -> tuple[str, dict] | None:
    for school, seats in (state.get("seats") or {}).items():
        for seat in seats:
            if seat["user_id"] == user_id:
                return school, seat
    return None


def _find_seat(state: dict, school: str, user_id: int) -> dict | None:
    return next((s for s in _seats(state, school) if s["user_id"] == user_id), None)


def _lowest_free_ordinal(state: dict, school: str) -> int | None:
    if school not in ORDINAL_SCHOOLS:
        return None
    used = {s.get("ordinal") for s in _seats(state, school)}
    return next((n for n in range(1, NORTH_HARD_CAP + 1) if n not in used), None)


# ===================================================================
# 🪪 TƯ CÁCH ỨNG VIÊN
# ===================================================================
def is_god(cs: dict | None) -> bool:
    return bool(cs) and int(cs.get("stage", 0)) >= STAGE


def mark_saint_since(cs: dict, now: float) -> None:
    """Gọi NGAY SAU s6.apply_saint_promotion(cs). Không ghi đè nếu đã có (không đổi thứ tự 'lên Thánh sớm nhất')."""
    if cs.get("saint_since") is None:
        cs["saint_since"] = float(now)


def entry_arts_met(cs: dict) -> bool:
    """Đủ bí kỹ để NGỒI GHẾ theo luật riêng lưu phái (khác điều kiện nhận ngôi khi ghế trống của Kiếm/Bắc)."""
    school = _school(cs)
    if GOD_SCHOOL_RULES.get(school, {}).get("entry") == "five_secrets":
        return len(s6.mastered_arts(cs) & set(THUY_FIVE_SECRETS)) >= THUY_MIN_SECRETS
    return s6.peak_rule_met(cs)


def god_candidate_blockers(cs: dict | None) -> list[str]:
    """Điều kiện CÒN THIẾU để là ứng viên thần: 'stage' | 'declined' | 'xp' | 'arts'. Rỗng = đủ.
    (Chỉ để core dựng gợi ý mơ hồ — KHÔNG hiện số.)"""
    if not cs or int(cs.get("stage", 0)) != s6.STAGE:
        return ["stage"]
    out: list[str] = []
    if cs.get("saint_title_declined"):
        out.append("declined")
    if not s6.stage6_xp_full(cs):
        out.append("xp")
    if not entry_arts_met(cs):
        out.append("arts")
    return out


def is_god_candidate(cs: dict | None) -> bool:
    return not god_candidate_blockers(cs)


def _eligible_for_fill(cs: dict | None, school: str) -> bool:
    """Ứng viên nhận ngai khi ghế trống: Kiếm/Bắc chỉ cần là Thánh (không từ chối danh hiệu); Thủy cần đủ điều kiện."""
    if not cs or int(cs.get("stage", 0)) != s6.STAGE or _school(cs) != school or cs.get("saint_title_declined"):
        return False
    if GOD_SCHOOL_RULES[school]["fill_requires_entry"]:
        return is_god_candidate(cs)
    return True


# ===================================================================
# 👑 LÊN / XUỐNG NGAI
# ===================================================================
def apply_god_promotion(cs: dict, path: str, *, ordinal: int | None = None, now: float | None = None,
                        granted_by: int | None = None) -> None:
    """stage=7. KHÔNG reset xp / log / arts6 (xem luật #4)."""
    cs["stage"] = STAGE
    cs["god_path"] = path
    cs["god_ordinal"] = ordinal
    cs["god_since"] = float(now) if now is not None else cs.get("god_since")
    cs["god_granted_by"] = granted_by
    cs["god_trial_lost_at"] = None
    cs["god_lost_at"] = None
    cs["god_lost_reason"] = None
    cs.setdefault("god_trial_wins", [])


def demote_to_saint(cs: dict, reason: str, now: float) -> None:
    """Mất ghế -> về Cấp 6. Bị truất thì chịu cooldown Tranh Danh như người thua."""
    if not is_god(cs):
        return
    cs["stage"] = s6.STAGE
    cs["god_path"] = None
    cs["god_ordinal"] = None
    cs["god_granted_by"] = None
    cs["god_lost_at"] = float(now)
    cs["god_lost_reason"] = reason
    if reason == "deposed":
        cs["god_trial_lost_at"] = float(now)
    if reason == "death" and _school(cs) in DEATH_RESETS_PROGRESS:
        reset_progress_after_death(cs, now)


def reset_progress_after_death(cs: dict, now: float) -> None:
    """Kiếm Thần chết: xoá tiến độ Thánh -> Thần (XP Thánh Cấp, bí kỹ, trận thắng Tranh Danh, thứ tự lên Thánh).
    Bí kỹ được seed lại từ cấp trước (giống lúc mới lên Thánh). Log công sức (log6) giữ nguyên."""
    cs["xp"] = 0.0
    cs["arts6"] = {}
    cs["arts6_signs_seen"] = []
    s6.seed_arts(cs)
    cs["god_trial_wins"] = []
    cs["saint_since"] = float(now)


def install_god(state: dict, school: str, user_id: int, class_key: str, cs: dict, path: str, now: float, *,
                ordinal: int | None = None, granted_by: int | None = None) -> dict | None:
    """Đặt người vào ghế + nâng cs lên Cấp 7. None nếu hết ghế / người này đã giữ ghế."""
    if seat_of(state, user_id) is not None or not seat_available(state, school):
        return None
    if ordinal is None:
        ordinal = _lowest_free_ordinal(state, school)
    seat = {"user_id": user_id, "class_key": class_key, "ordinal": ordinal, "since": float(now), "designated": None}
    _seats(state, school).append(seat)
    apply_god_promotion(cs, path, ordinal=ordinal, now=now, granted_by=granted_by)
    return seat


def vacate_seat(state: dict, school: str, user_id: int, reason: str, now: float, cs: dict | None = None) -> dict | None:
    """Thần qua đời / thoái vị / bỏ ngai. Ghi 'vacancies' (kèm người kế vị đã chỉ định) để lễ kế vị dùng."""
    if reason not in VACANCY_REASONS:
        return None
    seat = _find_seat(state, school, user_id)
    if seat is None:
        return None
    _seats(state, school).remove(seat)
    state.setdefault("vacancies", {})[school] = {
        "since": float(now), "reason": reason, "former": user_id, "designated": seat.get("designated"),
    }
    if cs is not None:
        demote_to_saint(cs, reason, now)
    return seat


def designate_successor(state: dict, school: str, incumbent_id: int, successor_id: int) -> bool:
    """Thần đương nhiệm chỉ định người kế vị (chỉ Thủy Thần Lưu). Chỉ là NGUYỆN VỌNG: lễ kế vị vẫn đòi người đó đủ điều kiện."""
    if school not in SUCCESSION_DESIGNATION_SCHOOLS or successor_id == incumbent_id:
        return False
    seat = _find_seat(state, school, incumbent_id)
    if seat is None:
        return False
    seat["designated"] = successor_id
    return True


# ===================================================================
# 🏁 NHẬN NGÔI KHI GHẾ TRỐNG / LỄ KẾ VỊ  (Kiếm · Thủy · Bắc đều dùng try_fill_seat)
# ===================================================================
def _arts_score(cs: dict) -> float:
    done = s6.mastered_arts(cs) & set(s6.arts_for(_school(cs)))
    return sum(THUY_ART_WEIGHT.get(k, 1.0) for k in done)


def pick_new_god(state: dict, school: str, candidates, now: float | None = None,
                 former_cooldown: float = 0.0) -> tuple[int, str, dict] | None:
    """candidates: iterable[(user_id, class_key, cs)]. Chọn người nhận ngai:
         Kiếm / Bắc : Thánh lên Thánh SỚM NHẤT (saint_since, rồi user_id);
         Thủy       : người được chỉ định > điểm bí kỹ cao hơn > lên Thánh sớm hơn.
    Người vừa rời ngai (`former`) KHÔNG tranh với người khác; nhưng nếu không còn ai khác đủ điều kiện thì được
    quay lại SAU `former_cooldown` kể từ lúc ghế trống (cần truyền `now`; không truyền -> hành vi cũ: loại hẳn)."""
    vac = (state.get("vacancies") or {}).get(school, {})
    former = vac.get("former")
    eligible = [(uid, ck, cs) for uid, ck, cs in candidates
                if _eligible_for_fill(cs, school) and seat_of(state, uid) is None]
    pool = [t for t in eligible if t[0] != former]
    if (not pool and former is not None and now is not None
            and float(now) - float(vac.get("since", now)) >= former_cooldown):
        pool = [t for t in eligible if t[0] == former]
    if not pool:
        return None
    since = lambda cs: float(cs["saint_since"]) if cs.get("saint_since") is not None else float("inf")  # noqa: E731
    if school == "thuy_than":
        designated = vac.get("designated")
        return min(pool, key=lambda t: (t[0] != designated, -_arts_score(t[2]), since(t[2]), t[0]))
    return min(pool, key=lambda t: (since(t[2]), t[0]))


def try_fill_seat(state: dict, school: str, candidates, now: float,
                  former_cooldown: float = 0.0) -> dict | None:
    """Chỉ chạy khi lưu phái CHƯA CÓ thần nào (ghế trống hoàn toàn). Trả {'user_id','class_key','path','seat'} hoặc None.
    Thủy Thần có vacancy ghi sẵn = lễ kế vị; còn lại = đưa thẳng Thánh sớm nhất lên ngôi."""
    if _seats(state, school):
        return None
    pick = pick_new_god(state, school, candidates, now, former_cooldown)
    if pick is None:
        return None
    uid, class_key, cs = pick
    vacancy = (state.get("vacancies") or {}).get(school)
    path = PATH_CEREMONY if (school == "thuy_than" and vacancy) else PATH_FIRST_SAINT
    seat = install_god(state, school, uid, class_key, cs, path, now)
    if seat is None:
        return None
    (state.get("vacancies") or {}).pop(school, None)
    return {"user_id": uid, "class_key": class_key, "path": path, "seat": seat}


# ===================================================================
# ⚔️ TRANH DANH THẦN (Kiếm Thần Lưu, Bắc Thần Lưu)
# ===================================================================
def can_challenge_god(cs: dict | None, now: float, cooldown: float = GOD_DUEL_LOSS_COOLDOWN_WORLD_DAYS) -> bool:
    if not cs or _school(cs) not in TITLE_MATCH_SCHOOLS or not is_god_candidate(cs):
        return False
    lost = cs.get("god_trial_lost_at")
    return lost is None or (now - float(lost)) >= cooldown


def record_god_duel_win(state: dict, winner_id: int, winner_cs: dict | None, loser_id: int, loser_cs: dict | None = None,
                        *, ko: bool = True) -> bool:
    """Ghi 1 trận thắng. Winner là ứng viên hợp lệ; loser PHẢI đang ngồi ghế thần CÙNG lưu phái; mỗi loser tính 1 lần."""
    if GOD_DUEL_KO_ONLY and not ko:
        return False
    if winner_id == loser_id or not can_challenge_god(winner_cs, float("inf")):
        return False
    school = _school(winner_cs)
    if _find_seat(state, school, loser_id) is None or (loser_cs is not None and not is_god(loser_cs)):
        return False
    wins = winner_cs.setdefault("god_trial_wins", [])
    if loser_id in wins:
        return False
    wins.append(loser_id)
    return True


def record_god_duel_loss(cs: dict, now: float) -> None:
    """Người thua (ứng viên) bị cooldown. Thần đương nhiệm thua bị truất ở apply_title_match_promotion, không phải ở đây."""
    if not is_god(cs):
        cs["god_trial_lost_at"] = float(now)


def can_god_promote_by_match(state: dict, winner_id: int, winner_cs: dict | None) -> bool:
    if not winner_cs or _school(winner_cs) not in TITLE_MATCH_SCHOOLS or not is_god_candidate(winner_cs):
        return False
    school = _school(winner_cs)
    wins = [w for w in set(winner_cs.get("god_trial_wins") or ()) if _find_seat(state, school, w) is not None]
    return len(wins) >= GOD_DUEL_WINS_REQUIRED and seat_of(state, winner_id) is None


def apply_title_match_promotion(state: dict, winner_id: int, winner_class: str, winner_cs: dict,
                                loser_id: int, loser_cs: dict | None, now: float) -> dict | None:
    """Kiếm Thần: thay thế duy nhất. Bắc Thần: còn ghế -> vào thêm (không ai bị truất); hết ghế -> thay người thua,
    kế thừa số thứ tự. Trả seat mới hoặc None (không đổi gì)."""
    school = _school(winner_cs)
    if not can_god_promote_by_match(state, winner_id, winner_cs):
        return None
    loser_seat = _find_seat(state, school, loser_id)
    if loser_seat is None:
        return None
    if school == NORTH_SCHOOL and seat_available(state, school):
        return install_god(state, school, winner_id, winner_class, winner_cs, PATH_TITLE_MATCH, now)
    _seats(state, school).remove(loser_seat)
    if loser_cs is not None:
        demote_to_saint(loser_cs, "deposed", now)
    return install_god(state, school, winner_id, winner_class, winner_cs, PATH_TITLE_MATCH, now,
                       ordinal=loser_seat.get("ordinal"))


# ===================================================================
# 🤝 BẮC THẦN: NHƯỜNG DANH HIỆU & MỞ RỘNG GHẾ
# ===================================================================
def grant_north_title(state: dict, giver_id: int, grantee_id: int, grantee_class: str, grantee_cs: dict,
                      now: float) -> tuple[dict | None, str | None]:
    """Bắc Thần đương nhiệm trao danh hiệu cho một Bắc Thánh; người trao VẪN GIỮ ghế.
    Trả (seat, None) hoặc (None, lý do): 'not_incumbent' | 'wrong_school' | 'self' | 'not_candidate' | 'already_god' | 'no_seat'."""
    if _find_seat(state, NORTH_SCHOOL, giver_id) is None:
        return None, "not_incumbent"
    if giver_id == grantee_id:
        return None, "self"
    if _school(grantee_cs) != NORTH_SCHOOL:
        return None, "wrong_school"
    if seat_of(state, grantee_id) is not None:
        return None, "already_god"
    if not is_god_candidate(grantee_cs):
        return None, "not_candidate"
    if not seat_available(state, NORTH_SCHOOL):
        return None, "no_seat"
    seat = install_god(state, NORTH_SCHOOL, grantee_id, grantee_class, grantee_cs, PATH_NORTH_GRANT, now, granted_by=giver_id)
    return (seat, None) if seat else (None, "no_seat")


def north_expansion_approved(state: dict, approver_ids) -> bool:
    """Cần sự đồng ý của TẤT CẢ Bắc Thần đương nhiệm."""
    incumbents = {s["user_id"] for s in _seats(state, NORTH_SCHOOL)}
    return bool(incumbents) and incumbents <= set(approver_ids)


def expand_north_seats(state: dict, approver_ids) -> bool:
    cap = seat_capacity(state, NORTH_SCHOOL)
    if cap >= NORTH_HARD_CAP or not north_expansion_approved(state, approver_ids):
        return False
    state["north_cap"] = cap + 1
    return True


# ===================================================================
# ⚡ CHIẾN ĐẤU
# ===================================================================
def god_combat_modifiers(cs: dict | None) -> dict[str, float]:
    """Chưa Cấp 7 -> {}. CỘNG THÊM lên s6.saint_combat_modifiers (thần vẫn là Thánh)."""
    if not is_god(cs):
        return {}
    mods = dict(GOD_BASE_TRAITS)
    for stat, v in GOD_SCHOOL_TRAITS.get(_school(cs), {}).items():
        mods[stat] = mods.get(stat, 0.0) + v
    return mods


def god_qualifications(cs: dict | None) -> tuple[str, ...]:
    if not is_god(cs):
        return ()
    extra = NORTH_EXTRA_QUALIFICATIONS if _school(cs) == NORTH_SCHOOL else ()
    return STAGE_QUALIFICATIONS[STAGE] + extra


# ===================================================================
# 🏷️ DANH HIỆU TỰ ĐẶT
# ===================================================================
_ORDINAL_WORDS = frozenset({"đệ", "nhất", "nhị", "tam", "tứ", "ngũ", "lục", "thất", "bát", "cửu", "thập"})
_RANK_WORDS = frozenset({"thần", "thánh", "vương", "siêu", "đế"})


def shown_stage(cs: dict | None) -> int:
    """Cấp dùng để HIỂN THỊ: thần -> 7; còn lại theo s6.shown_stage (Thánh từ chối danh hiệu hiện như Cấp 5)."""
    return STAGE if is_god(cs) else s6.shown_stage(cs)


def ordinal_name(ordinal: int | None) -> str | None:
    return ORDINAL_NAMES.get(int(ordinal)) if ordinal else None


def sanitize_title_keyword(text: str | None, allow_empty: bool = False) -> tuple[str | None, str | None]:
    kw, err = s6.sanitize_title_keyword(text, allow_empty=allow_empty)
    if kw and any(w.lower() in _ORDINAL_WORDS for w in kw.split()):
        return None, "Từ khoá không được chứa số thứ tự (Đệ Nhất, Đệ Nhị...)."
    return kw, err


def sanitize_title_name(text: str | None) -> tuple[str | None, str | None]:
    name, err = s6.sanitize_title_name(text)
    if name and any(w.lower() in (_ORDINAL_WORDS | _RANK_WORDS) for w in name.split()):
        return None, "Tên không được chứa từ cấp bậc hoặc số thứ tự (Thần, Thánh, Vương, Đệ Nhất...)."
    return name, err


def build_custom_title(school_key: str | None, stage: int, keyword: str, name: str, ordinal: int | None = None) -> str | None:
    """Dưới Cấp 7 -> giao s6 ('Cuồng Thủy Thánh Ren'). Cấp 7:
         'Thủy Thần Ren' | 'Cuồng Thủy Thần Ren' | 'Bắc Thần Đệ Nhất Ren' | 'Cuồng Bắc Thần Đệ Tam Ren'."""
    if stage < STAGE:
        return s6.build_custom_title(school_key, stage, keyword, name)
    level = SCHOOL_TITLES_S7.get(school_key or "", GOD_TITLE)
    rank = ordinal_name(ordinal) if (school_key in ORDINAL_SCHOOLS) else None
    return " ".join(p for p in (keyword, level, rank, name) if p) if name else None


def compose_custom_title(saved: dict | None, school_key: str | None, stage: int, ordinal: int | None = None) -> str | None:
    """Dòng 'Danh Hiệu' từ rec['sword_title'] ({'keyword','name'}); keyword có thể rỗng (cơ chế 1/2)."""
    if not saved:
        return None
    if stage < STAGE:
        return s6.compose_custom_title(saved, school_key, stage)
    return build_custom_title(school_key, stage, saved.get("keyword", ""), saved.get("name", ""), ordinal)


def compose_for(cs: dict | None, saved: dict | None) -> str | None:
    """Tiện lợi cho Hồn Thư: tự lấy cấp hiển thị + số thứ tự thật từ cs."""
    return compose_custom_title(saved, _school(cs), shown_stage(cs), (cs or {}).get("god_ordinal"))


def default_title(cs: dict | None) -> str | None:
    """Danh hiệu GỐC theo cấp đang hiển thị: 'Thủy Vương' / 'Thủy Thánh' / 'Thủy Thần'... (tính lại từ dữ liệu)."""
    stage = shown_stage(cs)
    if stage < STAGE:
        return s6.default_title(_school(cs), stage)
    return SCHOOL_TITLES_S7.get(_school(cs) or "", GOD_TITLE)


def set_sword_title(rec: dict, cs: dict | None, keyword: str | None, name: str | None) -> tuple[bool, str | None]:
    """Như s6.set_sword_title nhưng dùng sanitize cấp 7 (chặn Đệ Nhất, Thần giả...). Từ khoá được phép trống."""
    if not s6.can_set_custom_title(cs):
        return False, f"Cần đạt Cấp {s6.CUSTOM_TITLE_MIN_STAGE} (Kiếm Vương) trở lên."
    kw, err = sanitize_title_keyword(keyword, allow_empty=True)
    if err:
        return False, err
    nm, err = sanitize_title_name(name)
    if err:
        return False, err
    rec["sword_title"] = {"keyword": kw or "", "name": nm}
    return True, None


clear_title_keyword = s6.clear_title_keyword     # gỡ từ khoá, giữ tên
clear_custom_title = s6.clear_custom_title       # gỡ hẳn -> về danh hiệu gốc
