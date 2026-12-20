"""core/psyche_war.py

Cơ chế ĐẶC BIỆT, CHỈ dành riêng cho 1 Identity duy nhất (nhân vật bị giằng co giữa
Dịch Bệnh Ăn Mòn và 1 Thực Thể Ký Sinh dùng ý chí điều khiển cơ thể) — KHÁC với
Hardblood/Bloodied Hand/Poise (những cơ chế đó chỉ có 1 "phe" nội tại, sống trong
ĐÚNG 1 trận, lưu trên `player` dict của core/battle.py).

⚠️ BẢN CẬP NHẬT NÀY ĐỔI HẲN PHẠM VI SO VỚI BẢN GỐC: đây KHÔNG còn là cơ chế "gắn theo
Identity" (ai equip id đó thì có, đổi id là mất) — mà là **HỒ SƠ RIÊNG CỦA 1 NGƯỜI CHƠI**
(bot.psyche_war_states[user_id], persist qua core/storage.py, y hệt cách
core/corrosion_cult.py lưu bot.corrosion_states[user_id]):

    1. Người chơi được "cấp hồ sơ" ĐÚNG 1 LẦN — tự động, ngay lần ĐẦU TIÊN họ
       `/equip` 1 Identity nằm trong PSYCHE_WAR_IDENTITIES (xem ensure_profile_on_equip()).
       Sau đó dù họ đổi sang bất kỳ id nào khác, hồ sơ vẫn CÒN NGUYÊN và tiếp tục vận
       hành — 3 phe Dịch Bệnh/Ký Sinh/Tâm Trí giằng co trên CHÍNH NGƯỜI CHƠI đó, không
       phải trên "cơ thể của 1 Identity cụ thể" nữa.
    2. 🦠 Dịch Bệnh — lây lan THỤ ĐỘNG theo **2 nguồn cộng dồn**:
           a) Trong trận: mỗi đòn RA/NHẬN (gain_disease_from_combat()), y hệt bản gốc.
           b) NGOÀI trận, theo THỜI GIAN THỰC: cứ mỗi DISEASE_TICK_INTERVAL_HOURS (24h)
              trôi qua kể từ lần tick gần nhất, TỰ cộng thêm dù không đánh nhau gì cả
              (tick_disease_over_time()) — giống nhịp "mỗi ngày" của streak cầu nguyện
              Ăn Mòn (core/corrosion_cult.py::_streak_multiplier()), nhưng ở đây KHÔNG
              có cơ chế giảm/kỷ luật nào, chỉ có tăng đều — đúng tinh thần "hồ sơ dán
              nhãn cả người, không phải trận đấu".
    3. 🗡️ Ký Sinh — vẫn CHỦ ĐỘNG, chỉ tăng khi dùng Mimicry Dagger trong trận (gắn vào 1
       Skill/EGO của Identity ĐANG equip lúc đó — Ký Sinh không quan tâm id nào, chỉ cần
       người chơi có hồ sơ và đang chiến đấu). `dagger_cd` (hồi chiêu, tính theo LƯỢT) là
       phần DUY NHẤT còn mang tính "trong trận" — reset về 0 mỗi khi bắt đầu trận mới
       (xem reset_dagger_cd_for_battle()), vì hồi chiêu theo lượt không có ý nghĩa gì
       giữa 2 trận cách nhau vài ngày.
    4. 🧠 Tâm Trí — sức kháng cự tổng (Dịch Bệnh + Ký Sinh), y hệt bản gốc.

⚠️ SỤP ĐỔ = TRỞ THÀNH THỰC THỂ ĂN MÒN THẬT (điểm khác biệt LỚN NHẤT so với bản gốc):
Khi roll_collapse_winner() chốt xong (mindless HOẶC possessed), người chơi này gần
như hoà hẳn vào phe Ăn Mòn — Cog PHẢI tự:
    a) Tạo/lấy bot.corrosion_states[user_id] (core/corrosion_cult.py::CorrosionState)
       nếu chưa có, dùng ĐÚNG role trả về ở result["corrosion_role"] (khớp
       core.corrosion_cult.ROLE_TIN_DO / ROLE_BACH_TU_TE).
    b) admin_set_corrosion(corrosion_state, max_corrosion(role)) để đẩy thẳng lên
       is_corrupted=True (không cần cầu nguyện tuần tự qua pray()).
    c) set_control_mode(corrosion_state, CONTROL_MODE_AI) — CẢ 2 kết cục (mindless lẫn
       possessed) đều chặn người chơi tự gõ lệnh (is_mind_lost()), nên ép luôn AI, tái
       dùng Battle.apply_afk_ai() có sẵn, KHÔNG cần viết AI riêng.
Module NÀY CHỦ Ý KHÔNG import core/corrosion_cult.py trực tiếp (tránh phụ thuộc vòng
+ giữ đúng nguyên tắc "Cog làm cầu nối giữa 2 module core", giống hệt cách
core/world_event.py và core/corrosion_cult.py giao tiếp qua flag `overflowed_priest`)
— roll_collapse_winner() chỉ TRẢ VỀ dict mô tả việc cần làm, không tự đụng gì tới
corrosion_states.

🩹 "CHỮA KHỎI" — người chơi thoát khỏi phe Ăn Mòn qua ĐÚNG con đường sẵn có của
corrosion_cult.py (respawn 7 ngày sau khi bị Fixer hạ gục, HOẶC được Cult thanh tẩy
qua `/pray target:`) — module này KHÔNG tự biết lúc nào việc đó xảy ra. Cog PHẢI tự
gọi cure_mind_state() ngay sau khi complete_respawn()/complete_purify() chốt xong cho
đúng user_id này, để đồng bộ lại mind_state="normal" + reset 2 thanh Dịch Bệnh/Ký
Sinh về 0. ⚠️ control_slippage KHÔNG được reset ngay cả khi đã "chữa khỏi" — đây là
"vết nứt" VĨNH VIỄN trong hồ sơ của người chơi (không phải trong 1 trận nữa), mỗi lần
sụp đổ sau này (nếu lại rơi vào Ăn Mòn rồi lại được cứu, rồi lại sụp đổ...) sẽ càng dễ
nghiêng về phía Ký Sinh hơn lần trước.

⚠️ Toàn bộ số liệu dưới đây là ƯỚC LƯỢNG BAN ĐẦU (ASSUMPTION) — chỉnh trực tiếp các
hằng số khi cần cân bằng lại, không cần sửa logic.
"""
import datetime

# ---------------------------------------------------------------
# Cấu hình theo từng Identity KÍCH HOẠT hồ sơ — CHỈ Identity nào có key nằm trong dict
# này mới CÓ THỂ cấp hồ sơ Psyche War cho người equip nó lần đầu (giống hệt cách
# has_hardblood()/has_poise() lọc theo EGO_DB[key] ở core/models.py). Thay
# "the_special_one" bằng đúng id_key thật trong data/identities.py của hồ sơ này.
#
# "corrosion_role_on_collapse": PHẢI khớp CHÍNH XÁC giá trị chuỗi của
# core.corrosion_cult.ROLE_TIN_DO ("tin_do") / ROLE_BACH_TU_TE ("bach_tu_te") — module
# này cố ý không import corrosion_cult để tránh phụ thuộc vòng (xem docstring đầu
# file), nên chỉ lưu chuỗi thô, Cog tự đối chiếu đúng hằng số khi dùng.
# ---------------------------------------------------------------
PSYCHE_WAR_IDENTITIES: dict[str, dict] = {
    "the index nursefather - rien": {
        "disease_max": 100,
        "parasite_max": 100,
        "collapse_threshold": 120,          # Dịch Bệnh + Ký Sinh cộng lại chạm mốc này -> Sụp Đổ
        "disease_gain_per_action": 4,       # +Dịch Bệnh mỗi đòn RA/NHẬN trong trận (bị động)
        "disease_passive_gain_per_tick": 3, # +Dịch Bệnh mỗi DISEASE_TICK_INTERVAL_HOURS trôi
                                             # qua NGOÀI trận (bị động theo thời gian thực)
        "dagger_parasite_gain": 15,         # +Ký Sinh mỗi lần rút Mimicry Dagger (chủ động)
        "dagger_disease_suppress": 10,      # đồng thời -Dịch Bệnh — CHỦ Ý luôn < gain phía
                                             # trên, để "triệt tiêu 1 phần" chứ không xoá sạch free.
        "dagger_cooldown_turns": 2,
        "control_slippage_per_use": 0.06,   # mỗi lần Ký Sinh tạm chiếm quyền dùng Dagger,
                                             # cộng thêm NGẦN NÀY vào tỉ lệ thắng của Ký Sinh
                                             # lúc roll_collapse_winner() — KHÔNG tự giảm, tích
                                             # luỹ VĨNH VIỄN trong hồ sơ người chơi (xem
                                             # player["control_slippage"] cũ nay là
                                             # state.control_slippage, sống lâu hơn 1 trận).
        "corrosion_role_on_collapse": "bach_tu_te",  # ASSUMPTION: xử lý như 1 "trường hợp
                                             # solo đặc biệt" giống Bạch Tư Tế (thanh Ăn Mòn
                                             # rộng, không streak) hơn là Tín Đồ (cần nhóm
                                             # >=3 người) — đổi lại "tin_do" nếu muốn khác.
    },
}

# Chu kỳ tick Dịch Bệnh THỤ ĐỘNG ngoài trận (giờ). Không phải config riêng theo từng
# Identity vì đây là NHỊP HỆ THỐNG chung (giống cách corrosion_cult tick theo "mỗi
# ngày" cố định cho mọi role) — chỉ số LƯỢNG cộng mỗi tick mới khác theo từng Identity
# (xem "disease_passive_gain_per_tick" trong config ở trên).
DISEASE_TICK_INTERVAL_HOURS = 24


# ⚠️ BẢN CẬP NHẬT "FULL ID": Psyche War KHÔNG còn giới hạn chỉ 1 Identity cụ thể mới
# kích hoạt được hồ sơ nữa — equip BẤT KỲ id nào (miễn ctx.author.id khớp
# config.PSYCHE_WAR_USER_ID, xem cogs/identity.py) đều cấp hồ sơ được. Vì cơ chế đã là
# "hồ sơ CỦA NGƯỜI CHƠI" (không còn gắn theo Identity, xem docstring đầu file) nên
# balance number dùng CHUNG 1 bộ config duy nhất (_DEFAULT_CONFIG, lấy đúng số cũ của
# "the index nursefather - rien") bất kể id nào đã kích hoạt hồ sơ — KHÔNG còn tra cứu
# theo id_key nữa. PSYCHE_WAR_IDENTITIES giữ lại (không xoá) chỉ để không phá code cũ
# lỡ còn import trực tiếp, nhưng get_psyche_war_config()/is_trigger_identity() bên dưới
# KHÔNG còn đọc từ nó nữa.
_DEFAULT_CONFIG: dict = next(iter(PSYCHE_WAR_IDENTITIES.values()))


def get_psyche_war_config(id_key: str | None = None) -> dict:
    """Trả về dict cấu hình Psyche War — LUÔN là bộ số DUY NHẤT (_DEFAULT_CONFIG),
    KHÔNG còn phụ thuộc `id_key` (giữ tham số này để tương thích chữ ký cũ, các lệnh
    gọi `get_psyche_war_config(state.id_key)` ở dưới vẫn chạy đúng, chỉ là giờ luôn trả
    về cùng 1 kết quả bất kể id_key là gì)."""
    return _DEFAULT_CONFIG


def is_trigger_identity(id_key: str | None) -> bool:
    """True nếu equip Identity này (lần đầu tiên) sẽ cấp hồ sơ Psyche War — bản "full
    id": BẤT KỲ Identity nào (miễn có equip, id_key không None/rỗng) đều kích hoạt
    được, không còn giới hạn riêng 1 id cụ thể nữa."""
    return bool(id_key)


# =================================================================
# HỒ SƠ NGƯỜI CHƠI — bot.psyche_war_states[user_id], persist qua core/storage.py,
# CÙNG MÔ HÌNH với bot.corrosion_states[user_id] (core/corrosion_cult.py::CorrosionState).
# =================================================================
class PsycheWarState:
    """Hồ sơ Psyche War CỦA 1 NGƯỜI CHƠI — sống XUYÊN SUỐT nhiều trận/nhiều ngày, KHÔNG
    còn gắn với 1 Identity cụ thể nào (dù `id_key` vẫn được lưu lại để biết hồ sơ này
    được kích hoạt từ Identity nào, dùng tra cứu config qua get_psyche_war_config())."""

    def __init__(self, id_key: str):
        self.id_key = id_key              # Identity đã KÍCH HOẠT hồ sơ này lần đầu
        self.disease = 0
        self.parasite = 0
        self.mind_state = "normal"        # "normal" | "mindless" | "possessed"
        self.control_slippage = 0.0       # vết nứt VĨNH VIỄN — không reset kể cả khi "chữa khỏi"
        self.dagger_cd = 0                # hồi chiêu Dagger — reset mỗi trận mới (KHÔNG persist ý nghĩa)
        # ISO datetime UTC — lần cuối tick_disease_over_time() đã cộng dồn tới. Khởi tạo
        # NGAY LÚC TẠO HỒ SƠ để không bị "nợ" hàng loạt tick dồn từ epoch 0.
        self.last_tick_at: str = datetime.datetime.utcnow().isoformat()

    def to_dict(self) -> dict:
        return {
            "id_key": self.id_key,
            "disease": self.disease,
            "parasite": self.parasite,
            "mind_state": self.mind_state,
            "control_slippage": self.control_slippage,
            "dagger_cd": self.dagger_cd,
            "last_tick_at": self.last_tick_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PsycheWarState":
        obj = cls(d.get("id_key", ""))
        obj.disease = d.get("disease", 0)
        obj.parasite = d.get("parasite", 0)
        obj.mind_state = d.get("mind_state", "normal")
        obj.control_slippage = d.get("control_slippage", 0.0)
        obj.dagger_cd = d.get("dagger_cd", 0)
        obj.last_tick_at = d.get("last_tick_at") or datetime.datetime.utcnow().isoformat()
        return obj


def _state_dict(bot) -> dict:
    if not hasattr(bot, "psyche_war_states"):
        bot.psyche_war_states = {}
    return bot.psyche_war_states


def has_profile(bot, user_id: int) -> bool:
    return user_id in _state_dict(bot)


def get_profile(bot, user_id: int) -> "PsycheWarState | None":
    """Trả về hồ sơ hiện có, None nếu người này chưa từng kích hoạt hồ sơ."""
    return _state_dict(bot).get(user_id)


def ensure_profile_on_equip(bot, user_id: int, id_key: str) -> "PsycheWarState | None":
    """Cog gọi hàm này ở NGAY TRONG lệnh `/equip`, MỖI LẦN equip (không chỉ lần đầu) —
    hàm tự quyết định có cần tạo hồ sơ hay không:
        - id_key KHÔNG phải Identity kích hoạt (is_trigger_identity=False) -> KHÔNG làm
          gì, trả về hồ sơ ĐANG CÓ SẴN của người này nếu có (họ có thể đã có hồ sơ từ
          trước đó qua 1 Identity kích hoạt khác, rồi giờ equip sang id thường — hồ sơ
          KHÔNG bị xoá, chỉ đơn giản không active thêm gì mới).
        - id_key LÀ Identity kích hoạt VÀ người này CHƯA có hồ sơ -> tạo mới NGAY, trả
          về hồ sơ vừa tạo.
        - id_key LÀ Identity kích hoạt NHƯNG người này ĐÃ có hồ sơ rồi (dù kích hoạt từ
          Identity nào trước đó) -> KHÔNG tạo hồ sơ thứ 2, giữ nguyên hồ sơ cũ (1 người
          chỉ có ĐÚNG 1 hồ sơ Psyche War duy nhất suốt đời, giống 1 người chỉ có ĐÚNG 1
          CorrosionState dù đổi role Tín Đồ/Bạch Tư Tế)."""
    states = _state_dict(bot)
    if user_id in states:
        return states[user_id]
    if not is_trigger_identity(id_key):
        return None
    state = PsycheWarState(id_key)
    states[user_id] = state
    return state


# ---------------------------------------------------------------
# 🗡️ HỒI CHIÊU DAGGER — phần DUY NHẤT còn tính "theo trận/theo lượt".
# ---------------------------------------------------------------
def reset_dagger_cd_for_battle(state: PsycheWarState) -> None:
    """Cog gọi ở Battle._new_player() (hoặc tương đương) mỗi khi người có hồ sơ này bắt
    đầu 1 trận MỚI — hồi chiêu theo LƯỢT không có ý nghĩa gì giữa 2 trận cách nhau vài
    ngày, nên luôn về 0 (sẵn sàng dùng ngay) khi vào trận, bất kể lúc trước dở dang CD
    bao nhiêu."""
    state.dagger_cd = 0


def tick_dagger_cooldown(state: PsycheWarState) -> None:
    """Gọi ở cuối mỗi lượt trong trận (giống decay_hardblood()) để hồi dần Dagger."""
    if state.dagger_cd > 0:
        state.dagger_cd -= 1


# ---------------------------------------------------------------
# 🦠 DỊCH BỆNH — 2 nguồn cộng dồn: trong trận (chủ động gọi mỗi đòn) + ngoài trận
# (thụ động theo thời gian, tick lười — Cog gọi bất cứ lúc nào tiện, VD mỗi khi người
# này chạy 1 lệnh bất kỳ của bot, hoặc trong task loop định kỳ giống
# world_event.is_spawn_due()).
# ---------------------------------------------------------------
def gain_disease_from_combat(state: PsycheWarState, amount: int | None = None) -> int:
    """Cộng Dịch Bệnh trong trận — Cog gọi ở CẢ 2 chiều: ngay sau khi người có hồ sơ
    này RA đòn (attack/skill/clash/focus/ego) LẪN khi NHẬN đòn (bị đánh trúng), bất kể
    lúc đó họ đang equip Identity nào. Không tự kiểm tra is_collapsed() — Cog tự gọi
    riêng sau khi cộng xong. Trả về Dịch Bệnh hiện có sau khi cộng."""
    cfg = get_psyche_war_config(state.id_key)
    if not cfg:
        return state.disease
    if state.mind_state != "normal":
        return state.disease  # đã sụp đổ rồi -> không tích thêm vô nghĩa
    gain = amount if amount is not None else cfg.get("disease_gain_per_action", 4)
    cap = cfg.get("disease_max", 100)
    state.disease = min(cap, state.disease + gain)
    return state.disease


def tick_disease_over_time(state: PsycheWarState) -> int:
    """Cộng Dịch Bệnh THỤ ĐỘNG theo thời gian thực đã trôi qua kể từ lần tick gần nhất
    (không cần đang trong trận) — mỗi DISEASE_TICK_INTERVAL_HOURS (24h) trôi qua sẽ tự
    +disease_passive_gain_per_tick. Có thể cộng NHIỀU tick cùng lúc nếu Cog lâu không
    gọi hàm này (VD bot vừa restart sau vài ngày) — tính theo SỐ TICK NGUYÊN đã trôi
    qua, phần lẻ giữa 2 tick được GIỮ LẠI (advance last_tick_at đúng số giờ của các
    tick đã tính, không nhảy thẳng tới "now") để không mất tick dở dang.

    Không làm gì nếu đã sụp đổ (mind_state != "normal") — tích thêm lúc đó vô nghĩa,
    và KHÔNG advance last_tick_at trong trường hợp này, để nếu sau này "chữa khỏi"
    (cure_mind_state()) thì đồng hồ tick tiếp tục đúng từ thời điểm sụp đổ, không bị
    tính dồn cả quãng thời gian đang Ăn Mòn thành 1 cục tick khổng lồ.

    Trả về số tick ĐÃ áp dụng (0 nếu chưa đủ 1 chu kỳ, hoặc Identity không sở hữu cơ
    chế này, hoặc đã sụp đổ)."""
    cfg = get_psyche_war_config(state.id_key)
    if not cfg or state.mind_state != "normal":
        return 0

    last = datetime.datetime.fromisoformat(state.last_tick_at)
    now = datetime.datetime.utcnow()
    elapsed_hours = (now - last).total_seconds() / 3600
    ticks = int(elapsed_hours // DISEASE_TICK_INTERVAL_HOURS)
    if ticks <= 0:
        return 0

    gain_per_tick = cfg.get("disease_passive_gain_per_tick", 3)
    cap = cfg.get("disease_max", 100)
    state.disease = min(cap, state.disease + gain_per_tick * ticks)
    state.last_tick_at = (
        last + datetime.timedelta(hours=DISEASE_TICK_INTERVAL_HOURS * ticks)
    ).isoformat()
    return ticks


# ---------------------------------------------------------------
# 🗡️ KÝ SINH — chủ động, chỉ tăng khi dùng Mimicry Dagger trong trận (gắn vào 1
# Skill/EGO của Identity ĐANG equip lúc đó — không quan tâm id nào).
# ---------------------------------------------------------------
def can_use_mimicry_dagger(state: PsycheWarState) -> bool:
    """True nếu hồ sơ chưa sụp đổ và Dagger không đang hồi chiêu."""
    if state.mind_state != "normal":
        return False
    return state.dagger_cd <= 0


def use_mimicry_dagger(state: PsycheWarState) -> dict:
    """Kích hoạt Mimicry Dagger — cộng Ký Sinh, đồng thời TRỪ một phần Dịch Bệnh (triệt
    tiêu 1 phần, không phải toàn phần), đặt Dagger vào hồi chiêu, và cộng thêm 1 "vết
    nứt" VĨNH VIỄN vào control_slippage (không tự lành, kể cả sau khi "chữa khỏi" Ăn
    Mòn về sau — xem docstring đầu file).

    Cog PHẢI tự gọi can_use_mimicry_dagger() TRƯỚC rồi mới gọi hàm này — hàm này KHÔNG
    tự chặn, chỉ raise ValueError nếu gọi sai điều kiện.

    Trả về {"parasite": int, "disease": int, "control_slippage": float} — trạng thái
    SAU khi áp dụng."""
    if not can_use_mimicry_dagger(state):
        raise ValueError("Không thể dùng Mimicry Dagger lúc này (đang hồi chiêu hoặc đã sụp đổ Tâm Trí).")

    cfg = get_psyche_war_config(state.id_key)
    parasite_cap = cfg.get("parasite_max", 100)
    state.parasite = min(parasite_cap, state.parasite + cfg.get("dagger_parasite_gain", 15))
    state.disease = max(0, state.disease - cfg.get("dagger_disease_suppress", 10))
    state.dagger_cd = cfg.get("dagger_cooldown_turns", 2)
    state.control_slippage = min(1.0, state.control_slippage + cfg.get("control_slippage_per_use", 0.06))

    return {
        "parasite": state.parasite,
        "disease": state.disease,
        "control_slippage": state.control_slippage,
    }


# ---------------------------------------------------------------
# 🧠 TÂM TRÍ — ngưỡng chịu đựng tổng, không tự thắng/thua, chỉ là cánh cửa.
# ---------------------------------------------------------------
def total_corrosion(state: PsycheWarState) -> int:
    return state.disease + state.parasite


def is_collapsed(state: PsycheWarState) -> bool:
    """True nếu Tâm Trí ĐÃ sụp đổ (tổng Dịch Bệnh+Ký Sinh chạm ngưỡng) NHƯNG CHƯA được
    roll_collapse_winner() xử lý (mind_state vẫn "normal"). Cog gọi hàm này sau mỗi
    lần gain_disease_from_combat()/tick_disease_over_time()/use_mimicry_dagger() để
    biết có cần roll ngay không."""
    cfg = get_psyche_war_config(state.id_key)
    if not cfg:
        return False
    if state.mind_state != "normal":
        return False
    return total_corrosion(state) >= cfg.get("collapse_threshold", 120)


def roll_collapse_winner(state: PsycheWarState) -> dict:
    """Tâm Lý ĐÃ sụp đổ -> roll CÓ TRỌNG SỐ để quyết định phe nào giành quyền kiểm soát
    VĨNH VIỄN. Trọng số = tỉ lệ thuần (parasite / (disease+parasite)) + control_slippage
    đã tích luỹ (kẹp về [0.0, 1.0] trước khi roll). Cả 2 thanh = 0 (hiếm, VD Cog tự ép
    sụp đổ để test) -> phần thuần coi như 50/50, vẫn cộng control_slippage nếu có.

    Set thẳng state.mind_state ("mindless" | "possessed") rồi trả về:
        {
          "winner": "mindless" | "possessed",
          "corrosion_role": str,   # khớp core.corrosion_cult.ROLE_TIN_DO/ROLE_BACH_TU_TE
          "should_become_corrosion_entity": True,
        }
    Cog PHẢI dùng dict này để tự đẩy user_id tương ứng thành 1 CorrosionState THẬT
    is_corrupted=True + control_mode=AI trong core/corrosion_cult.py — xem hướng dẫn
    đầy đủ ở docstring đầu file (module này KHÔNG tự làm, tránh phụ thuộc vòng)."""
    import random

    cfg = get_psyche_war_config(state.id_key)
    total = state.disease + state.parasite
    base_chance = 0.5 if total <= 0 else state.parasite / total
    parasite_chance = max(0.0, min(1.0, base_chance + state.control_slippage))

    winner = "possessed" if random.random() < parasite_chance else "mindless"
    state.mind_state = winner

    return {
        "winner": winner,
        "corrosion_role": cfg.get("corrosion_role_on_collapse", "bach_tu_te"),
        "should_become_corrosion_entity": True,
    }


def is_mind_lost(state: PsycheWarState) -> bool:
    """True nếu Tâm Trí đã sụp đổ VÀ đã roll xong (mind_state != "normal"). Cog dùng
    hàm này (SONG SONG với việc kiểm tra corrosion_states[user_id].is_corrupted, vì sau
    khi sụp đổ 2 nguồn này PHẢI đồng bộ) để chặn `/attack`/`/skill`... tự gõ lệnh."""
    return state.mind_state != "normal"


def cure_mind_state(state: PsycheWarState) -> None:
    """Cog gọi hàm này NGAY SAU KHI core/corrosion_cult.py xác nhận user_id tương ứng
    đã thoát Ăn Mòn (complete_respawn() hoặc complete_purify() vừa chốt xong) — đồng bộ
    lại hồ sơ Psyche War: mind_state về "normal", 2 thanh Dịch Bệnh/Ký Sinh reset 0,
    Dagger hết hồi chiêu, đồng hồ tick thời gian reset về hiện tại (để không bị dồn 1
    cục tick khổng lồ tính luôn cả quãng thời gian đang Ăn Mòn — xem
    tick_disease_over_time()).

    ⚠️ CHỦ Ý KHÔNG reset control_slippage — đây là "vết nứt" VĨNH VIỄN trong hồ sơ,
    tồn tại XUYÊN SUỐT mọi lần sụp đổ/được cứu của người chơi này, không riêng gì 1
    lần. Lần sụp đổ SAU sẽ dễ nghiêng về Ký Sinh hơn lần trước, kể cả khi đã "chữa
    khỏi" xong lần này."""
    state.mind_state = "normal"
    state.disease = 0
    state.parasite = 0
    state.dagger_cd = 0
    state.last_tick_at = datetime.datetime.utcnow().isoformat()


# ---------------------------------------------------------------
# HIỂN THỊ — dùng cho embed /id, /result, hoặc 1 lệnh riêng VD /psyche_status.
# ---------------------------------------------------------------
def psyche_war_display(state: "PsycheWarState | None") -> str:
    if state is None:
        return ""

    cfg = get_psyche_war_config(state.id_key)
    threshold = cfg.get("collapse_threshold", 120)
    disease_max = cfg.get("disease_max", 100)
    parasite_max = cfg.get("parasite_max", 100)
    total = total_corrosion(state)

    lines = [
        f"🦠 Dịch Bệnh: **{state.disease}/{disease_max}**",
        f"🗡️ Ký Sinh: **{state.parasite}/{parasite_max}**",
        f"🧠 Tâm Trí: **{total}/{threshold}** chịu đựng",
    ]

    lines.append(
        "🗡️ Mimicry Dagger: sẵn sàng" if state.dagger_cd <= 0
        else f"🗡️ Mimicry Dagger: hồi chiêu **{state.dagger_cd}** lượt nữa"
    )

    if state.control_slippage > 0:
        lines.append(
            f"🕳️ Vết Nứt Kiểm Soát: **+{state.control_slippage * 100:.0f}%** tỉ lệ nghiêng "
            f"về Ký Sinh lúc Tâm Lý sụp đổ (vĩnh viễn, tích luỹ suốt hồ sơ — không mất "
            f"kể cả sau khi được chữa khỏi)."
        )

    if state.mind_state == "mindless":
        lines.append("☠️ **TÂM LÝ ĐÃ SỤP ĐỔ — DỊCH BỆNH THẮNG THẾ.** Hoá điên, chiến đấu trong vô thức.")
    elif state.mind_state == "possessed":
        lines.append("🗡️ **TÂM LÝ ĐÃ SỤP ĐỔ — KÝ SINH THẮNG THẾ.** Cơ thể đang bị nuốt chửng, ý chí ngoại lai chiếm quyền.")

    return "\n".join(lines)