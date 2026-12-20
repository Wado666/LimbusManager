"""core/user_level.py

Hệ "Level" RIÊNG THEO USER (KHÔNG gắn theo Identity) — lấy cảm hứng từ cách light
novel "Shinja Zero no Megami-sama to Hajimeru Isekai Kouryaku" mô tả Level: user tăng
Level qua combat, và Level đó ÁP DỤNG CHUNG cho BẤT KỲ Identity nào user đang /equip
tại thời điểm đó — KHÁC HẲN "ATK Level"/"DEF Level" ở core/models.py::
identity_atk_level()/identity_def_level() (đó là Level GẮN CỨNG theo icon kiếm/khiên
của TỪNG Identity, dùng để tính khoảng roll Power của 1 Coin — core/coinflip.py).
Module NÀY là 1 trục ĐỘC LẬP KHÁC, đại diện cho "user chơi lâu/mạnh cỡ nào", KHÔNG
thay thế ATK/DEF Level.

===================================================================
WIRING VÀO CLASH THẬT (ĐÃ LÀM ở core/battle.py):
===================================================================
core/coinflip.py có sẵn 1 hook CHỜ SẴN nhưng trước đây chưa có data thật:
    offense_level_power_bonus(own_offense_level, opponent_offense_level)
    -> +1 Power/Coin nếu chênh lệch Offense Level >= 3, ngược lại 0.

get_level() ở module này CHÍNH LÀ nguồn dữ liệu thật cho tham số đó. Battle KHÔNG giữ
tham chiếu `bot` nên Cog (cogs/combat.py) phải tự tra Level TRƯỚC khi dựng Battle():

    from core import user_level
    offense_levels = {
        p1_id: user_level.get_level(bot, p1_id),
        p2_id: user_level.get_level(bot, p2_id),
    }
    battle = Battle(..., offense_levels=offense_levels)

core/dungeon_battle.py (Dungeon/Apoc) CHƯA được wire ở bước này (file đó chưa có
trong tay lúc viết module này) — áp dụng ĐÚNG pattern y hệt (`offense_levels={...}`
truyền vào DungeonRun, đọc lại đúng chỗ resolve_clash() của engine đó) khi có file.

===================================================================
📈 XP CHIẾN ĐẤU:
===================================================================
add_combat_xp(bot, user_id, category) gọi ở ĐÚNG CÙNG 1 CHỖ core/hunger.py::
apply_combat_drain() đang được gọi (cogs/combat.py, ngay sau mỗi lần
game.resolve_turn() thành công, cho MỖI uid trong outcome["acted_player_ids"]) — nối
thêm 1 dòng cạnh dòng gọi hunger.apply_combat_drain() sẵn có là đủ, KHÔNG cần sửa gì ở
battle.py/dungeon_battle.py cho phần XP.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py,
core/gacha.py. Dùng chung state `bot.player_level` (dict[user_id, {...}]) — core/
storage.py CẦN được bổ sung "player_level" vào danh sách attribute tự nạp/lưu (xem
TODO cuối file, chưa sửa ở đây vì không có sẵn nội dung file storage.py).
"""
import math
import time

from core import game_time

LEVEL_START = 1
LEVEL_CAP = 999  # trần an toàn, không nên chạm tới trong thực tế.

# XP cần để lên TỪ level -> level+1 (tuyến tính, tăng dần theo Level hiện tại) — GIẢ
# ĐỊNH cân bằng, chỉnh 2 hằng số này nếu thấy lên Level quá nhanh/chậm.
XP_BASE = 100   # XP cần ở Level 1 -> 2.
XP_STEP = 50    # +50 XP cần thêm mỗi Level kế (Level 2->3 cần 150, 3->4 cần 200...).


def xp_to_next(level: int) -> int:
    """XP cần để lên từ `level` -> `level + 1`."""
    return XP_BASE + max(0, level - 1) * XP_STEP


# ---------------------------------------------------------------
# ⚔️ XP CHIẾN ĐẤU — mirror ĐÚNG core/hunger.py::COMBAT_HUNGER_DRAIN (4 mức
# pvp/dungeon/world_corrosion/apoc). GIẢ ĐỊNH cân bằng, chỉnh theo ý bạn.
# ---------------------------------------------------------------
COMBAT_XP_GAIN = {
    "pvp": 3,
    "dungeon": 5,
    "world_corrosion": 5,
    "apoc": 10,
}

# 🕰️ Mỗi XP hành động thật cũng "cống hiến" thêm 1 chút Tuổi Thọ THẬT (ngày) — mirror
# tinh thần "cống hiến kéo dài tuổi thọ" (Contribution Points) của nguyên tác. GIẢ
# ĐỊNH: mỗi 1 XP combat = +0.01 ngày Tuổi Thọ (~100 XP combat = +1 ngày). Chỉnh
# LIFESPAN_DAYS_PER_XP nếu muốn nhanh/chậm hơn.
LIFESPAN_DAYS_PER_XP = 0.01

# ---------------------------------------------------------------
# 🌊 XP "KỸ NĂNG CÁ NHÂN" — RIÊNG với COMBAT_XP_GAIN ở trên (đó là XP cho PvP Identity
# thường/Dungeon/Apoc, tính theo "category" của core/hunger.py::apply_combat_drain()).
# Bảng này áp dụng cho toàn bộ hệ /kynang — CẢ 2 nhánh:
#   - "roleplay" : dùng `/kynang` flavor thường (cogs/personal_skills.py), KHÔNG ở
#                  trong 1 trận Đấu Ma Pháp nào cả ("ngoài PvP").
#   - "duel_attack" / "duel_defense" / "duel_cast" : dùng trong 1 trận Đấu Ma Pháp
#                  thật (core/personal_skill_duel.py, "trong PvP") — "duel_defense"
#                  dùng chung cho CẢ 3 lệnh thuần phòng thủ/chuẩn bị (focus/block/
#                  evade), vì cả 3 đều KHÔNG tự gây sát thương, xứng đáng ít XP hơn
#                  "duel_attack" (Đánh Thường) và "duel_cast" (`/duel_skill`, tốn Mana
#                  thật — xem cast_skill(), ĐÃ cộng riêng EXP Thông Thạo cho skill đó,
#                  đây là XP Level CHUNG, cộng THÊM, không thay thế).
# GIẢ ĐỊNH cân bằng, chỉnh theo ý bạn — mọi nhánh đều gọi qua add_personal_skill_xp()
# bên dưới, dùng CHUNG cơ chế lên Level + cống hiến Tuổi Thọ với add_combat_xp().
# ---------------------------------------------------------------
PERSONAL_SKILL_XP_GAIN = {
    "roleplay": 2,        # `/kynang` flavor, ngoài PvP — XP nhỏ, không cần đang đấu.
    "duel_attack": 3,     # Đánh Thường tay không trong Đấu Ma Pháp — ngang "pvp" thường.
    "duel_defense": 2,    # focus/block/evade trong Đấu Ma Pháp — không gây sát thương.
    "duel_cast": 4,       # `/duel_skill` (cast_skill()) — tốn Mana thật, XP cao nhất.
    "babel_attack": 3,    # `!atk` đánh quái trong Tháp Zenith — ngang !atk PvP (trước đây = 0 XP).
}

# ---------------------------------------------------------------
# 🆕 XP LEVEL TỪ TIẾN TRÌNH (Tháp Zenith / Nhiệm Vụ Hội / Luyện Kiếm) — trước đây các nguồn
# này KHÔNG cộng XP Level. GIẢ ĐỊNH cân bằng, chỉnh theo ý bạn.
# ---------------------------------------------------------------
# Dọn sạch 1 tầng Tháp (cộng cho từng thành viên): BASE + PER_FLOOR x tầng, tầng Boss nhân BOSS_MULT.
BABEL_FLOOR_CLEAR_XP_BASE = 20
BABEL_FLOOR_CLEAR_XP_PER_FLOOR = 0.5
BABEL_BOSS_FLOOR_XP_MULT = 5

# Nộp Nhiệm Vụ Hội theo tier (key khớp data/guild_quests.py::tier). Thất bại (type "wait") nhận
# QUEST_FAIL_XP_RATIO (25%) như phần Đồng.
QUEST_XP_GAIN = {"da": 25, "dong": 40, "sat_thep": 80, "bac": 120, "vang": 300, "bach_kim": 700}
QUEST_XP_DEFAULT = 40
QUEST_FAIL_XP_RATIO = 0.25

# 1 buổi luyện kiếm thành công (Con Đường Kiếm Sĩ) — key khớp hunger.TRAIN_HUNGER_DRAIN.
SWORD_TRAIN_XP_GAIN = {"self": 15, "he_thong": 20, "ban_nang": 20, "thuc_chien": 30}

# 1 buổi luyện ma thuật thành công (Con Đường Ma Thuật, Cấp 1 + Cấp 2) — GIẢ ĐỊNH ngang luyện kiếm, chỉnh theo ý bạn.
# Key = plan["mode"] của core/magic_path.py (tự luyện = None -> "self"); key lạ -> fallback mức "self".
MAGIC_TRAIN_XP_GAIN = {"self": 15, "he_thong": 20, "ban_nang": 20, "thuc_chien": 30}


def add_personal_skill_xp(bot, user_id: int, category: str) -> dict:
    """Cộng XP Level CHUNG (không phải EXP Thông Thạo riêng skill —
    core/personal_skill_duel.py::add_proficiency_exp()) cho 1 hành động VỪA thực hiện
    trong hệ Kỹ Năng Cá Nhân — DÙNG CHUNG cho CẢ `/kynang` roleplay (ngoài PvP) LẪN 4
    hành động trong Đấu Ma Pháp thật (`attack`/`focus`/`block`/`evade`/`/duel_skill`,
    trong PvP). `category` — 1 trong 4 key PERSONAL_SKILL_XP_GAIN ở trên; key lạ ->
    fallback 0 XP (không raise lỗi, giống add_combat_xp()/hunger.py). Cũng tự "cống
    hiến" thêm Tuổi Thọ qua LIFESPAN_DAYS_PER_XP, y hệt add_combat_xp()."""
    gain = PERSONAL_SKILL_XP_GAIN.get(category, 0)
    if gain <= 0:
        state = _get_raw(bot, user_id)
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "xp": state["xp"]}
    contribute_lifespan(bot, user_id, gain * LIFESPAN_DAYS_PER_XP)
    return add_xp(bot, user_id, gain)


def _grant(bot, user_id: int, gain: int) -> dict:
    """Cộng `gain` XP Level + cống hiến Tuổi Thọ, trả kết quả add_xp() kèm "xp_gain"."""
    gain = max(0, int(gain))
    if gain <= 0:
        state = _get_raw(bot, user_id)
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "xp": state["xp"], "xp_gain": 0}
    contribute_lifespan(bot, user_id, gain * LIFESPAN_DAYS_PER_XP)
    result = add_xp(bot, user_id, gain)
    result["xp_gain"] = gain
    return result


def babel_floor_clear_xp(floor: int, is_boss_floor: bool) -> int:
    xp = BABEL_FLOOR_CLEAR_XP_BASE + BABEL_FLOOR_CLEAR_XP_PER_FLOOR * max(1, floor)
    return round(xp * (BABEL_BOSS_FLOOR_XP_MULT if is_boss_floor else 1))


def add_babel_floor_xp(bot, user_id: int, floor: int, is_boss_floor: bool) -> dict:
    """Thưởng XP Level khi dọn sạch 1 tầng Tháp Zenith (gọi cho từng thành viên tổ đội)."""
    return _grant(bot, user_id, babel_floor_clear_xp(floor, is_boss_floor))


def add_quest_xp(bot, user_id: int, tier: str | None, success: bool = True) -> dict:
    """Thưởng XP Level khi nộp Nhiệm Vụ Hội (thất bại nhận QUEST_FAIL_XP_RATIO)."""
    base = QUEST_XP_GAIN.get(tier, QUEST_XP_DEFAULT)
    return _grant(bot, user_id, base if success else round(base * QUEST_FAIL_XP_RATIO))


def add_sword_train_xp(bot, user_id: int, mode: str | None = None) -> dict:
    """Thưởng XP Level cho 1 buổi luyện kiếm thành công (core/sword_path.py gọi cạnh
    hunger.apply_training_drain)."""
    return _grant(bot, user_id, SWORD_TRAIN_XP_GAIN.get(mode or "self", SWORD_TRAIN_XP_GAIN["self"]))


def add_magic_train_xp(bot, user_id: int, mode: str | None = None) -> dict:
    """Thưởng XP Level cho 1 buổi luyện ma thuật thành công (core/magic_path.py gọi cạnh _drain_hunger).
    Giống add_sword_train_xp(): cũng tự cống hiến Tuổi Thọ qua _grant()."""
    return _grant(bot, user_id, MAGIC_TRAIN_XP_GAIN.get(mode or "self", MAGIC_TRAIN_XP_GAIN["self"]))


def _get_raw(bot, user_id: int) -> dict:
    if not hasattr(bot, "player_level"):
        bot.player_level = {}
    if user_id not in bot.player_level:
        bot.player_level[user_id] = {
            "level": LEVEL_START,
            "xp": 0,
            "soul_created_at": None,       # None = chưa lập Hồn Thư, xem core/soul_book.py
            "lifespan_bonus_days": 0.0,    # ngày Tuổi Thọ cộng thêm qua "cống hiến"
            "lifespan_skipped_days": 0.0,  # thời gian thế giới trôi qua do timeskip.
            "mana": None,                  # MỚI — None = chưa từng khởi tạo, lazy-fill ở
                                            # lần đọc đầu tiên (xem _apply_mana_regen()).
            "mana_updated_at": None,
        }
    return bot.player_level[user_id]


# ---------------------------------------------------------------
# 🔮 MANA (Ma Lực) — CHỈ hồi khi Đói VÀ Khát (core/hunger.py) cùng ĐẦY 100% ("cơ thể
# khoẻ mạnh nhất") — đúng yêu cầu đã chốt. Trần tăng theo Level (mirror tinh thần
# hardcore_hp_cap() ở core/economy.py). KHÔNG tự trừ theo thời gian (khác Hunger/
# Thirst) — chỉ trừ khi có nơi khác chủ động gọi spend_mana() (Ma Pháp — CHƯA wiring,
# "tạm để đó thêm sau" theo yêu cầu).
# ---------------------------------------------------------------
MANA_CAP_BASE = 100
MANA_CAP_PER_LEVEL = 15               # GIẢ ĐỊNH cân bằng, chỉnh nếu cần. (trước là 10; giữ NHỎ HƠN mức tăng Thể Lực/Level)
MANA_REGEN_PER_HOUR = 400.0            # Mana/giờ khi ĐANG khoẻ mạnh 100% (Đói=Khát=100%)
                                        # -> trần 100 (Level 1) hồi ĐẦY trong 15 phút.
MANA_REGEN_MAX_OFFLINE_HOURS = 24.0   # mirror core/hunger.py::MAX_OFFLINE_DECAY_HOURS.


def mana_cap_for_level(level: int) -> int:
    return MANA_CAP_BASE + max(0, level - 1) * MANA_CAP_PER_LEVEL


def _injury_mana_mods(bot, user_id: int) -> tuple[float, float]:
    """(regen_mult, cap_mult) từ thương tổn (Bệnh Ma Thạch...) — import trễ để tránh vòng
    (core/injury_status.py -> core/economy.py -> module này), lỗi bất kỳ -> trung tính."""
    try:
        from core import injury_status
        mods = injury_status.mana_modifiers(bot, user_id)
        return mods["regen_mult"], mods["cap_mult"]
    except Exception:
        return 1.0, 1.0


def _magic_mana_bonus(bot, user_id: int) -> int:
    """🔮 Mana tối đa cộng thêm nhờ luyện Cảm Nhận Ma Lực (core/magic_path.py::mana_bonus, trần MANA_BONUS_MAX).
    Import trễ + nuốt lỗi -> 0 (không để Con Đường Ma Thuật làm hỏng tính Mana của cả bot)."""
    try:
        from core import magic_path as _mpc
        return max(0, int(_mpc.mana_bonus(bot, user_id)))
    except Exception:
        return 0


def effective_mana_cap(bot, user_id: int, level: int) -> int:
    """Trần Mana THỰC TẾ = (trần theo Level + Mana cộng thêm từ Ma Thuật) x hệ số thương tổn (Bệnh Ma Thạch hạ trần)."""
    cap = mana_cap_for_level(level) + _magic_mana_bonus(bot, user_id)
    _regen, cap_mult = _injury_mana_mods(bot, user_id)
    return max(1, round(cap * cap_mult)) if cap_mult < 1.0 else cap


def _apply_mana_regen(bot, user_id: int, state: dict) -> None:
    """Hồi Mana theo giờ thật, tốc độ tỉ lệ thuận với `health_ratio` (trung bình %Đói
    và %Khát HIỆN TẠI, xem core/hunger.py) — CẢ 2 đầy 100% thì hồi TRỌN
    MANA_REGEN_PER_HOUR, CẢ 2 cạn 0% thì KHÔNG hồi gì, ở giữa thì hồi theo tỉ lệ.

    ⚠️ TỪ BẢN CẬP NHẬT NÀY: bỏ điều kiện nhị phân "healthy = cả 2 làm tròn ĐÚNG 100%"
    của bản trước — điều kiện đó gần như KHÔNG BAO GIỜ giữ được quá 7-8 phút (Khát tự
    trừ -4/giờ, rớt khỏi mốc làm tròn 100 chỉ sau ~7.5 phút kể từ lúc no đầy), khiến
    Mana trên thực tế gần như không hồi được gì đáng kể trừ khi ăn/uống lại liên tục
    mỗi vài phút — không thực tế. Hồi theo tỉ lệ % vẫn giữ đúng tinh thần "no đủ hồi
    Mana nhanh hơn, đói khát hồi chậm hơn/không hồi", nhưng không còn bị "gãy" chỉ vì
    lệch 1% so với Full.

    Dùng `health_ratio` đo TẠI THỜI ĐIỂM GỌI áp cho TOÀN BỘ khoảng thời gian đã trôi
    qua kể từ lần đọc trước (xấp xỉ, không truy vết lịch sử Đói/Khát biến thiên ra
    sao trong khoảng đó) — cùng tinh thần xấp xỉ mà core/hunger.py::_apply_decay()
    đang dùng cho chính 2 thanh đó."""
    cap = effective_mana_cap(bot, user_id, state["level"])
    regen_mult, _cap_mult = _injury_mana_mods(bot, user_id)
    now = time.time()
    if state.get("mana") is None:
        state["mana"] = float(cap)
        state["mana_updated_at"] = now
        return

    state["mana"] = min(state["mana"], cap)  # kẹp nếu data cũ lỡ vượt trần mới.

    from core import hunger  # import trễ — tránh phụ thuộc vòng (hunger.py không cần
                              # biết gì về user_level.py, chỉ chiều ngược lại cần).
    hunger_v, thirst_v = hunger.get_state(bot, user_id)
    health_ratio = ((hunger_v / hunger.HUNGER_MAX) + (thirst_v / hunger.THIRST_MAX)) / 2
    health_ratio = max(0.0, min(1.0, health_ratio)) * regen_mult  # 🩸 Bệnh Ma Thạch làm chậm/khoá hồi Mana.

    elapsed_hours = max(0.0, (now - state.get("mana_updated_at", now)) / 3600.0)
    elapsed_hours = min(elapsed_hours, MANA_REGEN_MAX_OFFLINE_HOURS)
    if elapsed_hours > 0 and health_ratio > 0:
        state["mana"] = min(cap, state["mana"] + elapsed_hours * MANA_REGEN_PER_HOUR * health_ratio)
    state["mana_updated_at"] = now


def get_mana(bot, user_id: int) -> tuple[int, int]:
    """(mana_hiện_tại, mana_trần) — đã tự hồi theo giờ thật nếu đủ điều kiện (Đói VÀ
    Khát cùng đầy 100%)."""
    state = _get_raw(bot, user_id)
    _apply_mana_regen(bot, user_id, state)
    return round(state["mana"]), effective_mana_cap(bot, user_id, state["level"])


def spend_mana(bot, user_id: int, amount: float) -> tuple[bool, int]:
    """[Dành cho Ma Pháp sau này — CHƯA có nơi gọi] Trừ Mana NẾU đủ. Trả về
    (thành_công, mana_còn_lại)."""
    state = _get_raw(bot, user_id)
    _apply_mana_regen(bot, user_id, state)
    if state["mana"] < amount:
        return False, round(state["mana"])
    state["mana"] -= amount
    return True, round(state["mana"])


def admin_add_mana(bot, user_id: int, amount: float) -> tuple[int, int]:
    """[ADMIN] Cộng thẳng `amount` Mana cho 1 người chơi — dùng khi Admin muốn bù/thưởng
    Mana ngoài luồng hồi tự nhiên (_apply_mana_regen() ở trên, CHỈ hồi khi Đói VÀ Khát
    cùng đầy 100%, xem core/hunger.py) — VD sự kiện đặc biệt, hoặc bù lại Mana đã tốn
    oan do bug. Mirror ĐÚNG tinh thần core/economy.py::admin_add_hardcore_hp() (cộng
    thẳng, kẹp trần, không validate dấu — Cog tự chặn `amount <= 0` trước khi gọi).

    Tự gọi `_apply_mana_regen()` TRƯỚC khi cộng — đảm bảo Mana đã hồi đúng theo giờ
    thật (nếu đủ điều kiện) TRƯỚC khi cộng thêm phần Admin, tránh cộng đè lên số liệu
    cũ chưa kịp tick lần đọc gần nhất.

    Trả về (mana_còn_lại, mana_trần) — kẹp trần ở mana_cap_for_level(), KHÔNG cho vượt
    quá dù cộng bao nhiêu. Kẹp sàn ở 0 (an toàn nếu lỡ truyền `amount` âm)."""
    state = _get_raw(bot, user_id)
    _apply_mana_regen(bot, user_id, state)
    cap = effective_mana_cap(bot, user_id, state["level"])
    state["mana"] = max(0.0, min(cap, state["mana"] + amount))
    return round(state["mana"]), cap


def get_level(bot, user_id: int) -> int:
    return _get_raw(bot, user_id)["level"]


def get_xp(bot, user_id: int) -> tuple[int, int]:
    """Trả (xp_hiện_tại, xp_cần_để_lên_level_kế) — dùng để hiển thị thanh tiến độ."""
    state = _get_raw(bot, user_id)
    return state["xp"], xp_to_next(state["level"])


def add_xp(bot, user_id: int, amount: int) -> dict:
    """Cộng thẳng `amount` XP, tự động lên Level (có thể lên NHIỀU Level cùng lúc nếu
    dư XP), kẹp trần LEVEL_CAP (dư XP ở trần bị bỏ, không tích luỹ vô hạn). Trả về:
        {"level": int (MỚI), "leveled_up": bool, "levels_gained": int, "xp": int}

    ⚠️ MỖI KHI LÊN ÍT NHẤT 1 LEVEL: tự động hồi ĐẦY cả Mana LẪN Sinh Mệnh Tuần
    (Hardcore HP, core/economy.py) về ĐÚNG trần MỚI — vì cả 2 trần đều tăng theo Level
    (mana_cap_for_level()/hardcore_hp_cap()), tăng trần mà không hồi theo thì người
    chơi vẫn kẹt nguyên ở mức cũ, trần cao hơn trở nên vô nghĩa cho tới khi tự hồi từ
    từ (rất chậm, xem _apply_mana_regen()/core/hunger.py). "Lên Level" ở đây tính
    NGAY CẢ KHI lên nhiều Level cùng lúc trong 1 lần cộng XP (chỉ hồi đầy 1 LẦN ở
    trần CUỐI CÙNG sau khi đã cộng hết, không hồi từng bước theo từng Level trung
    gian — không có ý nghĩa gì khác biệt vì đằng nào cũng hồi ĐẦY ở bước cuối)."""
    state = _get_raw(bot, user_id)
    if amount <= 0:
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "xp": state["xp"]}

    state["xp"] += amount
    levels_gained = 0
    while state["level"] < LEVEL_CAP and state["xp"] >= xp_to_next(state["level"]):
        state["xp"] -= xp_to_next(state["level"])
        state["level"] += 1
        levels_gained += 1
    if state["level"] >= LEVEL_CAP:
        state["xp"] = 0  # đã trần, không tích luỹ XP dư vô nghĩa.

    if levels_gained > 0:
        state["mana"] = float(mana_cap_for_level(state["level"]) + _magic_mana_bonus(bot, user_id))
        state["mana_updated_at"] = time.time()
        # Import trễ — core/economy.py IMPORT NGƯỢC module này (`from core import
        # user_level`) ở top-level để tính hardcore_hp_cap() theo Level, nên PHẢI
        # import trễ ở đây (bên trong hàm) để tránh vòng lặp import, giống hệt cách
        # _apply_mana_regen() ở trên import trễ core/hunger.py.
        from core import economy
        economy.refill_hardcore_hp_to_cap(bot, user_id)

    return {
        "level": state["level"],
        "leveled_up": levels_gained > 0,
        "levels_gained": levels_gained,
        "xp": state["xp"],
    }


def add_combat_xp(bot, user_id: int, category: str) -> dict:
    """Cộng XP cho 1 hành động tấn công VỪA thực hiện xong trong 1 lượt combat thật —
    gọi ĐÚNG CÙNG 1 CHỖ core/hunger.py::apply_combat_drain() đang được gọi. `category`
    — 1 trong 4 key COMBAT_XP_GAIN, key lạ -> fallback 0 XP (không raise lỗi, giống
    hunger.py). Cũng tự "cống hiến" thêm Tuổi Thọ qua LIFESPAN_DAYS_PER_XP."""
    gain = COMBAT_XP_GAIN.get(category, 0)
    if gain <= 0:
        state = _get_raw(bot, user_id)
        return {"level": state["level"], "leveled_up": False, "levels_gained": 0, "xp": state["xp"]}
    contribute_lifespan(bot, user_id, gain * LIFESPAN_DAYS_PER_XP)
    return add_xp(bot, user_id, gain)


# ---------------------------------------------------------------
# 🆕 [ADMIN] SET THẲNG LEVEL — khác add_xp() (cộng DẦN, tự lên Level nếu đủ XP), hàm
# này GHI ĐÈ Level ngay lập tức, dùng cho lệnh `!guildhall_set_level` (cogs/guild_hall.py).
# ---------------------------------------------------------------
def admin_set_level(bot, user_id: int, level: int, reset_xp: bool = True) -> dict:
    """[ADMIN] Set THẲNG Level của 1 người chơi — KHÔNG đi qua add_xp() cộng dần, dùng
    khi Admin cần chỉnh nhanh Level (test/bù đền/sự kiện). Tự KẸP trong khoảng
    [LEVEL_START, LEVEL_CAP] (truyền ra ngoài khoảng này không raise lỗi, tự kẹp lại —
    Cog tự validate trước nếu muốn báo lỗi rõ hơn cho người dùng).

    `reset_xp=True` (mặc định) — XP hiện tại đang tính theo ngưỡng xp_to_next() của
    Level CŨ, giữ nguyên sau khi set sang Level MỚI chỉ gây lệch/vô nghĩa -> reset về
    0. Truyền `reset_xp=False` nếu vì lý do nào đó muốn GIỮ NGUYÊN XP thô đang có
    (hiếm khi cần).

    Set xong -> mirror ĐÚNG hành vi "lên Level" của add_xp(): hồi ĐẦY Mana + Sinh Mệnh
    Tuần (Hardcore HP) về đúng trần MỚI theo Level vừa set (dùng mana_cap_for_level()
    THÔ, KHÔNG áp hệ số thương tổn — giống hệt add_xp(), hệ số Bệnh Ma Thạch vẫn tự áp
    ở lần đọc kế qua get_mana()/effective_mana_cap()) — kể cả khi Admin HẠ Level (trần
    thấp xuống thì hồi đầy về đúng trần thấp đó luôn, không để treo số cũ vượt trần
    mới, tự bị kẹp lại nếu chưa kịp qua 1 lượt _apply_mana_regen()).

    Trả về {"level": int (MỚI), "xp": int}."""
    state = _get_raw(bot, user_id)
    level = max(LEVEL_START, min(LEVEL_CAP, level))
    state["level"] = level
    if reset_xp:
        state["xp"] = 0

    state["mana"] = float(mana_cap_for_level(level) + _magic_mana_bonus(bot, user_id))
    state["mana_updated_at"] = time.time()
    # Import trễ — lý do y hệt add_xp() ở trên (core/economy.py import ngược module
    # này ở top-level -> phải import trễ trong hàm để tránh vòng import).
    from core import economy
    economy.refill_hardcore_hp_to_cap(bot, user_id)

    return {"level": state["level"], "xp": state["xp"]}


# ---------------------------------------------------------------
# 💪 STATUS SUY RA TỪ LEVEL (STR/END/Mana) — dùng cho Hồn Thư (core/soul_book.py).
# CÔNG THỨC TUYẾN TÍNH ĐƠN GIẢN, GIẢ ĐỊNH cân bằng — chỉnh 3 bộ hằng số dưới nếu cần.
# KHÔNG dùng để tính combat thật (combat thật vẫn theo ATK/DEF Level của Identity,
# core/models.py) — đây THUẦN là số hiển thị trong Hồn Thư, khác nguyên tác ở chỗ CHO
# hiện số thật thay vì chỉ mô tả bằng tính từ.
# ---------------------------------------------------------------
STR_BASE, STR_PER_LEVEL = 8, 3
END_BASE, END_PER_LEVEL = 10, 4
MANA_BASE, MANA_PER_LEVEL = 5, 3


# ---------------------------------------------------------------
# 🎭 HỆ SỐ NHÂN THEO CHỨC NGHIỆP (Stat Class) — mỗi lớp ưu tiên buff khác nhau vào
# TỐC ĐỘ TĂNG mỗi Level (KHÔNG đụng số BASE ở Level 1 — mọi người xuất phát ngang
# nhau, chỉ khác NHỊP LỚN LÊN theo Level). class_key được suy ra ở
# cogs/soul_book.py::_resolve_stat_class() theo thứ tự ưu tiên CHỐT: Dị Thể > L Corp
# > Hiệp Sĩ > Pháp Sư (TODO) > None (mặc định, không buff/trừ gì).
#
# TODO(pháp sư): CHƯA CÓ TÍN HIỆU NHẬN DIỆN "mage" — hệ Ma Pháp (core/soul_book.py
# ghi "Đang phát triển") chưa xác định ai là Pháp Sư (role riêng? Identity cụ thể?
# ngưỡng Mana?). Khi có, thêm entry "mage" vào đây + thêm nhánh tương ứng trong
# cogs/soul_book.py::_resolve_stat_class() (giữa "knight" và "return None") — KHÔNG
# cần sửa gì thêm ở status_for_level() bên dưới, nó tự đọc bảng này.
# ---------------------------------------------------------------
CLASS_STAT_MULTIPLIERS: dict[str | None, dict[str, float]] = {
    "abnormality": {"end_mult": 1.5, "str_mult": 1.2, "mana_mult": 0.8},
    "lcorp":       {"mana_mult": 1.4, "str_mult": 1.1},
    "knight":      {"str_mult": 1.5, "end_mult": 1.3, "mana_mult": 0.6},
    # "mage": {...}  # TODO — xem ghi chú TODO(pháp sư) ở trên.
    None: {},  # không thuộc lớp nào -> hệ số mặc định 1.0 cho cả 3 chỉ số.
}


def _class_mult(class_key: str | None, stat: str) -> float:
    """Hệ số nhân của ĐÚNG 1 chỉ số (`stat` là "str"/"end"/"mana") theo `class_key` —
    1.0 (trung tính, không buff/trừ) nếu class_key lạ/None hoặc chỉ số đó không được
    khai riêng trong CLASS_STAT_MULTIPLIERS[class_key]."""
    return CLASS_STAT_MULTIPLIERS.get(class_key, {}).get(f"{stat}_mult", 1.0)


def status_for_level(level: int, class_key: str | None = None) -> dict:
    """{"str": int, "end": int, "mana": int} — suy tuyến tính từ Level, phần TĂNG
    THEO LEVEL được nhân thêm hệ số theo `class_key` (xem CLASS_STAT_MULTIPLIERS) —
    số BASE ở Level 1 KHÔNG bị nhân, chỉ nhịp lớn lên mỗi Level là khác nhau giữa các
    lớp Chức Nghiệp. `class_key=None` (mặc định) -> hành vi y hệt bản cũ (hệ số 1.0)."""
    return {
        "str": round(STR_BASE + level * STR_PER_LEVEL * _class_mult(class_key, "str")),
        "end": round(END_BASE + level * END_PER_LEVEL * _class_mult(class_key, "end")),
        "mana": round(MANA_BASE + level * MANA_PER_LEVEL * _class_mult(class_key, "mana")),
    }


# ---------------------------------------------------------------
# 🕰️ TUỔI THỌ (寿命) — đếm theo GIỜ SERVER (core/game_time.py): thời gian trong thế giới
# trôi NHANH HƠN thời gian thật TIME_SCALE lần (1 ngày thật = 4.5 ngày server) — giống hệt
# cách nguyên tác mô tả "còn 10 năm 0 ngày", và ĐÚNG tinh thần core/hunger.py (tự tính lại
# theo epoch time mỗi lần đọc). KHÁC hunger.py: KHÔNG kẹp MAX_OFFLINE_DECAY_HOURS — Tuổi
# Thọ phải trôi thật dù bot tắt bao lâu, vì đây chính là điểm mấu chốt của cơ chế, không
# phải 1 thanh số liệu gameplay có thể "tha" khi bot offline.
# ---------------------------------------------------------------
LIFESPAN_INITIAL_DAYS = 70 * 365  # 70 năm SERVER; mọi Hồn Thư dùng chung mốc tuổi thọ này.


def has_soul_book(bot, user_id: int) -> bool:
    return _get_raw(bot, user_id).get("soul_created_at") is not None


def create_soul_book_clock(bot, user_id: int) -> None:
    """Bấm giờ Tuổi Thọ BẮT ĐẦU chạy — gọi 1 LẦN lúc user lần đầu lập Hồn Thư
    (core/soul_book.py::create_soul_book()). No-op nếu đã có clock từ trước (idempotent,
    KHÔNG reset lại Tuổi Thọ nếu lỡ gọi lặp)."""
    state = _get_raw(bot, user_id)
    if state["soul_created_at"] is None:
        state["soul_created_at"] = time.time()


def contribute_lifespan(bot, user_id: int, bonus_days: float) -> None:
    """[Cống Hiến] Cộng thêm `bonus_days` ngày Tuổi Thọ — gọi tự động qua
    add_combat_xp() ở trên, có thể gọi thêm thủ công (VD lệnh Admin thưởng riêng)."""
    if bonus_days <= 0:
        return
    state = _get_raw(bot, user_id)
    state["lifespan_bonus_days"] = state.get("lifespan_bonus_days", 0.0) + bonus_days


def add_timeskipped_days(bot, user_id: int, days: int) -> float:
    """[Timeskip] Cộng số ngày thế giới đã chủ động bỏ qua vào đồng hồ tuổi thọ."""
    if days <= 0:
        return lifespan_remaining_days(bot, user_id) or 0.0
    state = _get_raw(bot, user_id)
    state["lifespan_skipped_days"] = state.get("lifespan_skipped_days", 0.0) + days
    return lifespan_remaining_days(bot, user_id) or 0.0


def lifespan_remaining_days(bot, user_id: int) -> float | None:
    """Số ngày SERVER Tuổi Thọ CÒN LẠI (float, có thể âm nếu đã cạn từ lâu — nơi gọi tự kẹp 0
    khi hiển thị) — None nếu user CHƯA lập Hồn Thư (chưa bấm giờ, xem
    create_soul_book_clock())."""
    state = _get_raw(bot, user_id)
    created_at = state.get("soul_created_at")
    if created_at is None:
        return None
    elapsed_days = game_time.server_days_between(created_at)  # ngày SERVER, không phải ngày thật.
    return (
        LIFESPAN_INITIAL_DAYS - elapsed_days
        - state.get("lifespan_skipped_days", 0.0)
        + state.get("lifespan_bonus_days", 0.0)
    )


def soul_age_display(bot, user_id: int) -> str:
    """Tuổi CHÍNH THỨC: game_time.SOUL_START_AGE_YEARS + thời gian kể từ lúc lập Hồn Thư (ngày server
    + các lần timeskip). Dạng '16 tuổi 147 ngày'."""
    state = _get_raw(bot, user_id)
    created_at = state.get("soul_created_at")
    if created_at is None:
        return "_(Chưa lập Hồn Thư)_"
    elapsed = game_time.server_days_between(created_at) + state.get("lifespan_skipped_days", 0.0)
    years, days = divmod(max(0, int(elapsed)), game_time.DAYS_PER_YEAR)
    years += getattr(game_time, "SOUL_START_AGE_YEARS", 0)     # 🎂 tuổi chính thức = tuổi khởi đầu + thời gian đã sống
    return f"{years} tuổi {days} ngày"


def lifespan_display(bot, user_id: int) -> str:
    """Chuỗi hiển thị kiểu nguyên tác: 'còn 9 năm 342 ngày' — '💀 ĐÃ CẠN TUỔI THỌ' nếu
    <= 0. 'Chưa lập Hồn Thư' nếu user chưa từng tạo (soul_created_at is None)."""
    remaining = lifespan_remaining_days(bot, user_id)
    if remaining is None:
        return "_(Chưa lập Hồn Thư)_"
    if remaining <= 0:
        return "💀 **ĐÃ CẠN TUỔI THỌ**"
    remaining_int = math.ceil(remaining)
    years, days = divmod(remaining_int, 365)
    return f"còn **{years} năm {days} ngày**"


# TODO(storage): thêm "player_level" vào danh sách attribute được core/storage.py tự
# nạp/lưu (giống bot.player_hunger_thirst, bot.player_currency...) — chưa sửa module
# đó ở đây vì không có sẵn nội dung file, tự thêm 1 dòng theo đúng pattern đang có.