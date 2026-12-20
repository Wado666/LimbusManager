"""core/corrosion_tiers.py

Hệ thống phân loại "Cấp Độ Ăn Mòn" cho các thực thể (người chơi) đã hoàn toàn bị Ăn Mòn
(bot.corrosion_states[uid].is_corrupted = True) — lấy cảm hứng 5 Cấp Rủi Ro của
Lobotomy Corporation / Library of Ruina / Limbus Company:

    Zayin (yếu nhất) -> Teth -> He -> Waw -> Aleph (mạnh nhất)

...và song song 1 Nhãn Quản Thúc kiểu SCP đi kèm từng Cấp:

    Safe -> Euclid -> Keter -> Thaumiel -> Apollyon

⚠️ CHỦ Ý TÁCH RIÊNG khỏi core/corrosion_cult.py (đã khá dài) và core/fixer.py — module
này CHỈ làm 1 việc: ÁNH XẠ (Grade Fixer đã đạt) <-> (Cấp Ăn Mòn / Nhãn Quản Thúc / Số
Dice Block tối đa). Module này KHÔNG tự roll/lưu trạng thái gì mới, KHÔNG có class hay
state riêng. Toàn bộ trạng thái "ai đang Ăn Mòn" vẫn do core/corrosion_cult.py quản lý,
"ai đạt Grade mấy" vẫn do core/fixer.py quản lý (bot.fixer_certificates /
bot.fixer_grades_achieved / bot.fixer_color_fixers) — module này chỉ ĐỌC lại 2 nguồn đó
qua best_grade()/is_color_fixer() rồi suy ra Cấp/Nhãn/Dice tương ứng.

📐 QUY TẮC:
    1. THỰC THỂ ĂN MÒN được xếp Cấp dựa theo CHÍNH Grade Fixer TỐT NHẤT (số thấp nhất)
       họ từng đạt — Grade thấp/dễ (9, 8) xếp Cấp thấp nhất (Zayin), Grade cao/khó (1)
       xếp Cấp cao nhất trừ Aleph (Waw). Color Fixer (danh hiệu thủ công Admin phong,
       đứng trên cả Grade 1 — xem core/fixer.py) xếp THẲNG Cấp Aleph, bất kể Grade số
       đang giữ là bao nhiêu. Chưa từng đạt Grade nào VÀ không phải Color Fixer -> KHÔNG
       có Cấp (None), coi như "vô danh", chưa được xếp vào thang Zayin-Aleph.
    2. KHÔNG có 1 hệ thống "Final Selection" RIÊNG cho thực thể Ăn Mòn — muốn đổi/nâng
       Cấp, họ (dù đang Ăn Mòn) vẫn tự đi `/fixer_trial_start` ... `/fixer_trial_claim`
       y hệt 1 Fixer bình thường (Final Selection GỐC, xem core/fixer.py). Grade mới đạt
       được sẽ tự động nâng Cấp Ăn Mòn của họ ngay lập tức nếu đang is_corrupted — Cog
       (cogs/apocalypse.py) gọi sync_corrosion_tier_roles() ngay sau khi
       fixer_trial_claim()/fixer_color_grant() chốt xong, để gán 2 role Discord tương
       ứng (Cấp + Nhãn Quản Thúc).
    3. SỐ DICE BLOCK TỐI ĐA khi giao chiến trong World Corrosion Battle (xem
       core/battle.py::roll_block()) áp dụng ĐỘC LẬP cho TỪNG BÊN, dựa ĐÚNG theo Cấp/
       Grade CỦA CHÍNH BÊN ĐÓ — KHÔNG còn phụ thuộc Grade của đối phương như bản cũ (2
       bên KHÔNG còn ảnh hưởng dice lẫn nhau nữa, mỗi người tự roll theo sức của chính
       mình):
           Chưa có Grade nào      -> 1  (mặc định, không có bonus)
           Cấp Zayin (Grade 9-8)  -> 5
           Cấp Teth  (Grade 7-6)  -> 10
           Cấp He    (Grade 5-4)  -> 15
           Cấp Waw   (Grade 3-1)  -> 20
           Cấp Aleph (Color Fixer)-> 25
       Áp dụng CHO CẢ 2 phía tại lúc World Corrosion Battle bắt đầu (xem cogs/combat.py::
       _try_start_world_pvp()) — kể cả bên KHÔNG Ăn Mòn (Fixer tấn công) CŨNG tự roll
       Block theo ĐÚNG Grade/Color Fixer của chính họ, và bên ĐANG Ăn Mòn tự roll theo
       ĐÚNG Cấp Ăn Mòn (suy ra từ Grade tốt nhất từng đạt trước khi sa ngã) của chính
       nó — dùng CHUNG 1 hàm entity_tier()/block_dice_cap_for_entity() vì phép ánh xạ
       Grade -> Dice giống hệt nhau ở cả 2 trường hợp (xem entity_tier()). CHỈ dùng
       trong hệ Fixer/Ăn Mòn (world_corrosion_mode=True), KHÔNG đụng gì tới Block của
       Dungeon (core/dungeon_battle.py) hay PvP thường (`/fight`, world_corrosion_mode=
       False) — 2 chỗ đó vẫn roll_block() 1 viên như cũ, không đọc module này.
    4. MAX HP của thực thể ĐANG Ăn Mòn (is_corrupted=True) được NHÂN THÊM theo ĐÚNG Cấp
       của chính nó (Zayin->Aleph), MIRROR y hệt cấu trúc bảng Dice ở quy tắc 3 nhưng là
       hệ số nhân thay vì Dice — xem HP_MULTIPLIER_BY_TIER/hp_multiplier_for_entity()
       bên dưới:
           Zayin -> 1.5x   Teth -> 2.0x   He -> 2.5x   Waw -> 3.0x   Aleph -> 3.5x
       KHÁC quy tắc 3 ở 1 điểm: HP buff này CHỈ áp dụng cho bên ĐANG is_corrupted=True —
       Fixer tấn công (dù Grade cao tới đâu) KHÔNG được cộng HP gì, vì Grade của họ lúc
       còn là Fixer bình thường chỉ quyết định Cấp SẼ xếp NẾU sau này họ sa ngã, không
       tự cho buff ngay khi chưa Ăn Mòn. Cog (cogs/combat.py::_try_start_world_pvp())
       tính hp_multiplier_for_entity() cho CẢ 2 phía rồi truyền vào
       core/battle.py::Battle(hp_multipliers={...}) — bên nào không is_corrupted tự
       nhận 1.0 (max_hp giữ nguyên), không cần Cog tự check is_corrupted trước khi gọi.

⚠️ Toàn bộ số liệu (ngưỡng Grade chia Cấp, dice từng mốc) là ƯỚC LƯỢNG BAN ĐẦU
(ASSUMPTION) — chỉnh trực tiếp _GRADE_TO_TIER / DICE_CAP_BY_TIER bên dưới khi cần cân
bằng lại, không cần sửa logic.
"""
# ⚠️ KHÔNG import core.fixer ở top-level tại đây — core.fixer (hoặc 1 module nào đó mà
# nó import, VD cogs/apocalypse.py -> sync_corrosion_tier_roles()) rất có thể quay lại
# import từ CHÍNH core.corrosion_tiers (block_dice_cap_for_entity/TIER_ORDER/
# grade_to_tier/...), tạo ra IMPORT VÒNG (circular import) giữa 2 module. Nếu import
# core.fixer ở top-level tại đây: lúc core.fixer được nạp giữa chừng quá trình nạp
# module này, core.corrosion_tiers vẫn còn dở dang (chưa chạy tới các def phía dưới)
# -> ImportError: cannot import name 'block_dice_cap_for_entity' from
# 'core.corrosion_tiers' (đúng lỗi gặp phải khi load cogs.combat). Fix: import TRỄ
# (bên trong entity_tier(), lúc thực sự cần gọi best_grade/is_color_fixer) thay vì ở
# đầu file — lúc đó cả 2 module chắc chắn đã nạp xong hoàn toàn nên không còn vòng lặp.

# Cấp Ăn Mòn, xếp từ YẾU -> MẠNH.
TIER_ORDER = ["zayin", "teth", "he", "waw", "aleph"]

TIER_DISPLAY_NAMES: dict[str, str] = {
    "zayin": "Zayin",
    "teth": "Teth",
    "he": "He",
    "waw": "Waw",
    "aleph": "Aleph",
}

# Nhãn Quản Thúc song song (gán CÙNG LÚC với role Cấp — xem quy tắc 2 ở docstring đầu
# file), xếp CÙNG thứ tự với TIER_ORDER (Safe <-> Zayin ... Apollyon <-> Aleph).
CONTAINMENT_ORDER = ["safe", "euclid", "keter", "thaumiel", "apollyon"]

CONTAINMENT_DISPLAY_NAMES: dict[str, str] = {
    "safe": "Safe",
    "euclid": "Euclid",
    "keter": "Keter",
    "thaumiel": "Thaumiel",
    "apollyon": "Apollyon",
}

TIER_TO_CONTAINMENT: dict[str, str] = dict(zip(TIER_ORDER, CONTAINMENT_ORDER))

# Grade Fixer (1 = khó/cao nhất, 9 = dễ/thấp nhất) -> Cấp Ăn Mòn. Grade CÀNG THẤP (khó)
# -> Cấp CÀNG CAO. Color Fixer KHÔNG nằm trong bảng này — xử lý riêng ở grade_to_tier()
# (luôn -> "aleph", không phụ thuộc Grade số).
_GRADE_TO_TIER: dict[int, str] = {
    9: "zayin", 8: "zayin",
    7: "teth", 6: "teth",
    5: "he", 4: "he",
    3: "waw", 2: "waw", 1: "waw",
}

# Cấp Ăn Mòn -> Số Dice Block tối đa khi bị 1 Fixer đúng Cấp/Grade tương ứng tấn công
# (xem quy tắc 3 ở docstring đầu file). Chưa có Grade nào -> DICE_CAP_NO_GRADE.
DICE_CAP_NO_GRADE = 1
DICE_CAP_BY_TIER: dict[str, int] = {
    "zayin": 5,
    "teth": 10,
    "he": 15,
    "waw": 20,
    "aleph": 25,
}


def grade_to_tier(grade: int | None, is_color: bool = False) -> str | None:
    """Suy ra Cấp Ăn Mòn từ Grade Fixer (số) + cờ Color Fixer. Color Fixer LUÔN xếp
    "aleph" bất kể `grade` là gì (kể cả None — Color Fixer không bắt buộc phải đi hết
    thang Grade trước, xem core/fixer.py::grant_color_fixer())."""
    if is_color:
        return "aleph"
    if grade is None:
        return None
    return _GRADE_TO_TIER.get(grade)


def entity_tier(bot, user_id: int) -> str | None:
    """Cấp Ăn Mòn/Fixer hiện tại của 1 người — suy ra từ Grade Fixer TỐT NHẤT họ từng
    đạt (bot.fixer_grades_achieved) + trạng thái Color Fixer (bot.fixer_color_fixers).
    Dùng được cho CẢ 2 chiều: xếp Cấp cho thực thể ĐANG Ăn Mòn, LẪN tính Grade/Cấp của
    1 Fixer đang tấn công (không cần is_corrupted) — bản thân phép ánh xạ Grade -> Cấp
    giống hệt nhau ở cả 2 trường hợp. Trả None nếu chưa từng đạt Grade nào VÀ không
    phải Color Fixer."""
    from core.fixer import best_grade, is_color_fixer  # import trễ, xem ghi chú đầu file

    achieved = getattr(bot, "fixer_grades_achieved", {}).get(user_id, set())
    grade = best_grade(achieved)
    return grade_to_tier(grade, is_color_fixer(bot, user_id))


def containment_class_for_tier(tier: str | None) -> str | None:
    """Nhãn Quản Thúc song song ứng với 1 Cấp Ăn Mòn (xem TIER_TO_CONTAINMENT)."""
    if tier is None:
        return None
    return TIER_TO_CONTAINMENT.get(tier)


def block_dice_cap_for_entity(bot, user_id: int) -> int:
    """Số Dice Block tối đa mà CHÍNH `user_id` được roll khi giao chiến trong World
    Corrosion Battle — phụ thuộc ĐÚNG Cấp/Grade Fixer/Color Fixer CỦA CHÍNH `user_id`
    đó (xem quy tắc 3, docstring đầu file), KHÔNG phụ thuộc gì tới Grade/Cấp của đối
    phương. Dùng được cho CẢ 2 phía trong 1 trận (thực thể Ăn Mòn LẪN Fixer đang tấn
    công) — bản thân phép ánh xạ Grade -> Dice giống hệt nhau ở cả 2 trường hợp, xem
    entity_tier(). Chưa có Grade nào -> DICE_CAP_NO_GRADE (1, không có bonus)."""
    tier = entity_tier(bot, user_id)
    if tier is None:
        return DICE_CAP_NO_GRADE
    return DICE_CAP_BY_TIER.get(tier, DICE_CAP_NO_GRADE)


# ---------------------------------------------------------------
# ❤️‍🔥 HỆ SỐ NHÂN HP THEO CẤP ĂN MÒN — mirror ĐÚNG cấu trúc DICE_CAP_BY_TIER phía trên
# (Zayin yếu nhất -> Aleph mạnh nhất, tăng dần đều theo từng Cấp), nhưng áp dụng cho MAX
# HP của THỰC THỂ ĐANG ĂN MÒN thay vì Dice Block. KHÁC block_dice_cap_for_entity() ở 1
# điểm quan trọng: hàm hp_multiplier_for_entity() bên dưới CHỈ trả về hệ số > 1.0 khi
# `user_id` THẬT SỰ đang is_corrupted=True (bot.corrosion_states) — 1 Fixer bình thường
# (chưa sa ngã) dù đã đạt Grade 1/Color Fixer cũng KHÔNG được cộng HP gì cả, vì Grade
# cao lúc đó chỉ quyết định họ SẼ được xếp Cấp nào NẾU sau này bị Ăn Mòn, không tự cho
# buff khi còn là Fixer bình thường (khác Dice Block — áp dụng cho CẢ Fixer tấn công LẪN
# thực thể Ăn Mòn, xem quy tắc 3 ở docstring đầu file).
# ASSUMPTION: 1.5x/2.0x/2.5x/3.0x/3.5x (tăng đều +0.5x mỗi Cấp, cùng nhịp tăng tuyến
# tính +5 Dice/Cấp của DICE_CAP_BY_TIER) — chỉnh trực tiếp HP_MULTIPLIER_BY_TIER bên
# dưới để cân bằng lại, không cần sửa hp_multiplier_for_entity().
# ---------------------------------------------------------------
HP_MULTIPLIER_NO_TIER = 1.0  # Chưa Ăn Mòn HOẶC Ăn Mòn nhưng chưa từng đạt Grade nào -> không buff HP
HP_MULTIPLIER_BY_TIER: dict[str, float] = {
    "zayin": 1.5,
    "teth": 2.0,
    "he": 2.5,
    "waw": 3.0,
    "aleph": 3.5,
}


def hp_multiplier_for_entity(bot, user_id: int) -> float:
    """Hệ số nhân MAX HP cho `user_id` khi tham chiến (World Corrosion Battle, xem
    cogs/combat.py::_try_start_world_pvp() -> core/battle.py::Battle(hp_multipliers=...))
    — CHỈ > 1.0 khi `user_id` ĐANG is_corrupted=True (bot.corrosion_states), suy theo
    ĐÚNG Cấp Ăn Mòn của chính họ (entity_tier() — Grade Fixer TỐT NHẤT từng đạt trước
    khi sa ngã, hoặc Color Fixer -> thẳng Aleph, y hệt cách Cấp được xếp ở
    block_dice_cap_for_entity()). Trả về HP_MULTIPLIER_NO_TIER (1.0, không buff) nếu:
    chưa từng có CorrosionState, KHÔNG đang Ăn Mòn, hoặc đang Ăn Mòn nhưng chưa từng đạt
    Grade nào (tier=None, "vô danh", chưa được xếp vào thang Zayin-Aleph)."""
    state = getattr(bot, "corrosion_states", {}).get(user_id)
    if state is None or not state.is_corrupted:
        return HP_MULTIPLIER_NO_TIER
    tier = entity_tier(bot, user_id)
    if tier is None:
        return HP_MULTIPLIER_NO_TIER
    return HP_MULTIPLIER_BY_TIER.get(tier, HP_MULTIPLIER_NO_TIER)


# Tên hàm CŨ — giữ lại làm alias để KHÔNG phá bất kỳ chỗ nào khác lỡ còn import trực
# tiếp `block_dice_cap_for_fixer` (tên cũ, từ trước khi đổi sang cơ chế 2 bên độc lập).
# Hành vi giống hệt block_dice_cap_for_entity(), chỉ khác tên.
block_dice_cap_for_fixer = block_dice_cap_for_entity


# ---------------------------------------------------------------
# 🦾 SỐ PHẦN THÂN THEO CẤP ĂN MÒN — mirror ĐÚNG cấu trúc DICE_CAP_BY_TIER/
# HP_MULTIPLIER_BY_TIER phía trên (Zayin yếu nhất -> Aleph mạnh nhất, tăng dần đều theo
# từng Cấp), dùng cho hệ Phần Thân MỚI của THỰC THỂ ĂN MÒN trong World Corrosion Battle
# (xem core/corrosion_body_parts.py — CHỦ Ý tách riêng module đó khỏi file này, giống
# cách core/boss_parts.py tách riêng khỏi core/dungeon_battle.py). CHỈ có ý nghĩa cho
# bên ĐANG is_corrupted=True — Fixer tấn công (dù Grade/Cấp cao) không có Phần Thân của
# riêng họ, xem part_count_for_entity() bên dưới (mirror gate is_corrupted của
# hp_multiplier_for_entity(), KHÁC block_dice_cap_for_entity() vốn áp dụng cho CẢ 2 phía).
# ASSUMPTION: 2/3/4/5/6 phần (tăng đều +1/Cấp) — chỉnh trực tiếp PART_COUNT_BY_TIER bên
# dưới để cân bằng lại, không cần sửa part_count_for_entity().
# ---------------------------------------------------------------
PART_COUNT_NO_TIER = 0  # Chưa Ăn Mòn HOẶC chưa từng đạt Grade nào -> không có Phần Thân
PART_COUNT_BY_TIER: dict[str, int] = {
    "zayin": 2,
    "teth": 3,
    "he": 4,
    "waw": 5,
    "aleph": 6,
}


def part_count_for_entity(bot, user_id: int) -> int:
    """Số Phần Thân mà `user_id` sẽ có khi tham chiến World Corrosion Battle (xem
    cogs/combat.py::_try_start_world_pvp() -> core/battle.py::Battle(body_part_counts=
    {...}) -> core/corrosion_body_parts.py::build_body_parts()) — CHỈ > 0 khi `user_id`
    ĐANG is_corrupted=True (bot.corrosion_states), suy theo ĐÚNG Cấp Ăn Mòn của chính họ
    (entity_tier(), y hệt cách hp_multiplier_for_entity() gate ở trên). Trả về
    PART_COUNT_NO_TIER (0, không có Phần Thân) nếu: chưa từng có CorrosionState, KHÔNG
    đang Ăn Mòn, hoặc đang Ăn Mòn nhưng chưa từng đạt Grade nào (tier=None)."""
    state = getattr(bot, "corrosion_states", {}).get(user_id)
    if state is None or not state.is_corrupted:
        return PART_COUNT_NO_TIER
    tier = entity_tier(bot, user_id)
    if tier is None:
        return PART_COUNT_NO_TIER
    return PART_COUNT_BY_TIER.get(tier, PART_COUNT_NO_TIER)


def tier_display(tier: str | None) -> str:
    if tier is None:
        return "Chưa Xếp Cấp"
    return TIER_DISPLAY_NAMES.get(tier, tier.title())


def containment_display(containment: str | None) -> str:
    if containment is None:
        return "Chưa Phân Loại"
    return CONTAINMENT_DISPLAY_NAMES.get(containment, containment.title())


def corrosion_rank_display(bot, user_id: int) -> str:
    """Chuỗi hiển thị đầy đủ Cấp + Nhãn Quản Thúc cho 1 người, VD dùng ở
    `/corrosion_status`/`/fixer_grade` khi target đang hoặc từng bị Ăn Mòn. VD:
    'Cấp Waw · Nhãn Quản Thúc: Thaumiel'."""
    tier = entity_tier(bot, user_id)
    if tier is None:
        return "Chưa Xếp Cấp Ăn Mòn."
    containment = containment_class_for_tier(tier)
    return f"Cấp **{tier_display(tier)}** · Nhãn Quản Thúc: **{containment_display(containment)}**"