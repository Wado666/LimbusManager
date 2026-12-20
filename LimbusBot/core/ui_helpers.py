"""core/ui_helpers.py

Tiện ích thuần Python (KHÔNG import discord) dùng chung cho mọi embed trong bot để
"nhập vai hóa" trải nghiệm — cả PvP lẫn Dungeon:

    1. hp_bar()          -> thanh máu trực quan dạng emoji-block + %.
    2. hp_state_color()  -> màu embed đổi động theo % máu còn lại (khỏe -> nguy kịch -> gục ngã).
    3. narrate_hp_state()-> 1 dòng tường thuật kịch tính, u ám kiểu Limbus Company, chỉ trồi
                            lên khi nhân vật/quái bước qua các mốc nguy hiểm (tránh spam mỗi lượt).
    4. sanity_tag()       -> nhãn ngắn mô tả trạng thái Tinh Thần hiện tại.
    4b. format_status_effects() -> gộp hiển thị 12 hiệu ứng trong status dict (Burn/Bleed/
                            Power/Shin...).
    4c. poise_badge()     -> hiển thị Stack Poise (core/models.py) — TÁCH RIÊNG khỏi
                            format_status_effects() vì Poise nằm ở player["poise"], KHÔNG
                            nằm trong status dict.
    4d. entanglement_badge()/string_severance_badge()/entangled_life_badge() -> hiển thị
                            3 cơ chế 羅生 của Ryōshū Blade (House of Spiders), cùng lý do
                            tách riêng như Poise (nằm ở player[...], không phải status dict).
    4e. dsb_badge()        -> hiển thị tiến độ DSB (Dihui Star's Blade, player[...]) của
                            Ryōshū Blade trước khi Thức Tỉnh — MỚI, trước đây không có.
    5. add_field_chunked()-> thêm field vào embed, TỰ ĐỘNG chia nhỏ nếu value vượt quá giới hạn
                            cứng 1024 ký tự/field của Discord (xem docstring hàm bên dưới).

Toàn bộ hàm là tiện ích hiển thị thuần, không có state — gọi trực tiếp từ cogs/combat.py,
cogs/dungeon.py, cogs/identity.py khi build embed, không cần sửa engine (core/battle.py,
core/dungeon_battle.py). Hàm add_field_chunked() nhận `embed` qua duck-typing (chỉ cần có
.add_field(name=, value=, inline=)) nên KHÔNG cần import discord ở đây, giữ đúng nguyên tắc
"pure Python" của module này.
"""
import random
import re

from core.coin_types import normalize_coin_type, coin_badge, COIN_NORMAL
from core.damage_types import normalize_damage_type, damage_badge, DAMAGE_SLASH, DAMAGE_EMOJI
from core.models import (
    has_poise, get_poise_max_stack,
    has_entanglement, get_entanglement_config,
    has_entangled_life, get_entangled_life_config,
    # 🗡️ DSB (Dihui Star's Blade, Ryōshū Blade of the House of Spiders) — 2 hằng số
    # NGUỒN DUY NHẤT đã khai báo sẵn ở core/models.py, import lại ở đây thay vì hardcode
    # để sửa số 1 chỗ là engine + UI luôn khớp nhau (đúng quy ước RYOSHU_DIHUI_TRIGGER_
    # THRESHOLD đã ghi trong docstring gốc của core/models.py). Badge chỉ hiện tiến độ
    # tới ngưỡng KÍCH HOẠT (50), không phải trần cộng dồn tuyệt đối RYOSHU_DSB_MAX (70)
    # — xem dsb_badge() bên dưới để biết lý do dùng đúng 1 trong 2 số này.
    RYOSHU_BLADE_KEY, RYOSHU_DIHUI_TRIGGER_THRESHOLD,
)

# ---------------------------------------------------------------
# 1. HP BAR
# ---------------------------------------------------------------
BAR_LENGTH = 10


def hp_bar(hp: int, max_hp: int, length: int = BAR_LENGTH) -> str:
    """Thanh máu dạng emoji-block, đổi màu theo ngưỡng %.
    VD: 🟩🟩🟩🟩🟩🟩🟩⬛⬛⬛ 68%"""
    if max_hp <= 0:
        return "⬛" * length + " 0%"

    ratio = max(0.0, min(1.0, hp / max_hp))
    filled_count = round(ratio * length)

    if hp <= 0:
        block = "⬛"
        filled_count = 0
    elif ratio > 0.5:
        block = "🟩"
    elif ratio > 0.2:
        block = "🟨"
    else:
        block = "🟥"

    bar = block * filled_count + "⬛" * (length - filled_count)
    percent = round(ratio * 100)
    return f"{bar} `{percent}%`"


# ---------------------------------------------------------------
# 2. MÀU EMBED ĐỘNG THEO TRẠNG THÁI
# ---------------------------------------------------------------
COLOR_HEALTHY = 0xC0392B   # Đỏ thẫm — tông máu đặc trưng Limbus, vẫn còn sung sức (>50%)
COLOR_WOUNDED = 0xE67E22   # Cam cảnh báo — bắt đầu nguy hiểm (20-50%)
COLOR_CRITICAL = 0x992D22  # Đỏ sẫm gần đen — hấp hối (<=20%)
COLOR_DOWN = 0x2C2F33      # Xám đen — đã gục ngã


def hp_state_color(hp: int, max_hp: int) -> int:
    """Chọn màu embed theo % HP còn lại của bên "đáng chú ý nhất" trong lượt đó
    (thường truyền vào người/quái có tỉ lệ máu thấp nhất)."""
    if max_hp <= 0 or hp <= 0:
        return COLOR_DOWN
    ratio = hp / max_hp
    if ratio > 0.5:
        return COLOR_HEALTHY
    if ratio > 0.2:
        return COLOR_WOUNDED
    return COLOR_CRITICAL


def worst_ratio_color(*hp_pairs: tuple[int, int]) -> int:
    """Nhận nhiều cặp (hp, max_hp), trả về màu embed dựa theo cặp có tỉ lệ máu THẤP NHẤT
    (dùng khi 1 embed hiển thị nhiều nhân vật/quái cùng lúc, VD /result)."""
    worst_hp, worst_max = 1, 1
    worst_ratio = 1.0
    for hp, max_hp in hp_pairs:
        if max_hp <= 0:
            continue
        ratio = hp / max_hp if hp > 0 else 0
        if ratio < worst_ratio:
            worst_ratio = ratio
            worst_hp, worst_max = hp, max_hp
    return hp_state_color(worst_hp, worst_max)


# ---------------------------------------------------------------
# 3. TƯỜNG THUẬT KỊCH TÍNH (chỉ nổi lên đúng mốc, tránh spam)
# ---------------------------------------------------------------
_LOW_HP_LINES = [
    "Hơi thở đứt quãng, **{name}** chỉ còn bấu víu vào bản năng sinh tồn...",
    "Máu nhỏ xuống nền đất lạnh — **{name}** đang đứng trên lằn ranh giữa sống và chết.",
    "Thị giác **{name}** nhòe đi, tiếng tim đập trở thành âm thanh duy nhất còn sót lại.",
    "**{name}** gồng mình đứng vững, dù cơ thể gần như không còn nghe lời nữa.",
    "Từng giọt Ether trong huyết quản **{name}** đang cạn dần theo từng nhịp thở.",
]

_MID_HP_LINES = [
    "**{name}** bắt đầu thấm mệt, từng nhịp thở nặng nề hơn trước.",
    "Vết thương chồng vết thương — **{name}** vẫn chưa có ý định lùi bước.",
    "**{name}** siết chặt vũ khí, ánh mắt không giấu nổi sự cảnh giác.",
    "Lớp giáp của **{name}** đã rạn — một đòn quyết định có thể xoay chuyển tất cả.",
]

_DEATH_LINES = [
    "**{name}** gục xuống, tiếng vọng cuối cùng tan vào bóng tối hành lang.",
    "Ánh sáng trong mắt **{name}** tắt lịm — một Hạt Giống Tội Lỗi nữa vụt tắt giữa Limbus.",
    "**{name}** không còn đứng dậy được nữa. Cuộc chiến, với họ, đã kết thúc.",
    "Cơ thể **{name}** đổ sụp — chỉ còn lại tiếng gió rít qua hành lang trống rỗng.",
]

_PANIC_LINES = [
    "Tinh thần **{name}** đã sụp đổ hoàn toàn — họ chỉ còn hành động theo bản năng thú tính.",
    "**{name}** chìm sâu vào Hoảng Loạn, lý trí gần như đã buông xuôi.",
]


def narrate_hp_state(name: str, hp: int, max_hp: int) -> str | None:
    """Trả 1 dòng tường thuật ngẫu nhiên khi HP rơi vào mốc nguy hiểm/hấp hối/tử vong.
    Trả None nếu HP vẫn ổn (>50%) — để không lạm dụng, chỉ chèn câu khi thực sự kịch tính."""
    if max_hp <= 0:
        return None
    if hp <= 0:
        return random.choice(_DEATH_LINES).format(name=name)
    ratio = hp / max_hp
    if ratio <= 0.2:
        return random.choice(_LOW_HP_LINES).format(name=name)
    if ratio <= 0.5:
        return random.choice(_MID_HP_LINES).format(name=name)
    return None


def narrate_panic(name: str, sanity: int, threshold: int = -20) -> str | None:
    """Dòng tường thuật khi Tinh Thần rơi vào mức Hoảng Loạn sâu (mặc định Sanity <= -20)."""
    if sanity <= threshold:
        return random.choice(_PANIC_LINES).format(name=name)
    return None


# ---------------------------------------------------------------
# 4. NHÃN TINH THẦN NGẮN GỌN — dùng trong field thay vì chỉ hiện số khô khan
# ---------------------------------------------------------------
def sanity_tag(sanity: int) -> str:
    """Nhãn ngắn mô tả trạng thái Tinh Thần hiện tại, đặt cạnh con số Sanity."""
    if sanity <= -20:
        return "☠️ Hoảng Loạn Sâu"
    if sanity < 0:
        return "😨 Bất An"
    if sanity >= 30:
        return "🔥 Cuồng Nộ"
    if sanity >= 15:
        return "😤 Hưng Phấn"
    return "😐 Bình Tĩnh"


# ---------------------------------------------------------------
# 4b. HIỂN THỊ TRẠNG THÁI (Status Effects) — 13 key của core/status_effects.py
# ---------------------------------------------------------------
# Khớp ĐÚNG emoji đã dùng trong log của core/battle.py::_apply_status_kit_effect()/
# core/dungeon_battle.py cùng tên, để 1 người đọc dòng log "🩸 X bị nhiễm thêm 1 Chảy
# Máu!" rồi nhìn qua field trạng thái vẫn thấy CÙNG 1 emoji 🩸 — không lệch ký hiệu.
# Value hiển thị luôn là SỐ HIỆN TẠI đang lưu trong status dict (stack cho DoT/Power/
# Heal/Mang, số lượt còn lại cho Fragile/Freeze/Shin) — KHÔNG có khái niệm "trần tối
# đa" hiển thị kèm (VD Power tối đa 10 nhưng chỉ hiện đúng số đang có, không phải "3/10")
# để giữ field ngắn gọn, tự khớp với các field khác (VD Hardblood/Poise/Bloodied Hand
# cũng chỉ hiện số hiện tại).
STATUS_EFFECT_DISPLAY: dict[str, tuple[str, str]] = {
    "burn": ("🔥", "Bỏng"),
    "bleed": ("🩸", "Chảy Máu"),
    "poison": ("☠️", "Độc"),
    "rupture": ("💢", "Rách Da"),
    "tremor": ("🌋", "Chấn Động"),
    "sink": ("🌊", "Chìm Đắm"),
    "fragile_turns": ("💔", "Dễ Vỡ"),
    "freeze_turns": ("❄️", "Đóng Băng"),
    "power": ("⚡", "Sức Mạnh"),
    "heal_stack": ("💚", "Hồi Phục"),
    "mang": ("👹", "Mang"),
    # ⚠️ "shin_turns" CỐ Ý KHÔNG nằm trong dict này nữa (đã bị BUG trước bản sửa này) —
    # xem xử lý riêng cho Shin ngay trong format_status_effects() bên dưới, cùng khối
    # với follow_up/phantom_trace (2 cờ khác cũng cần xử lý đặc biệt ngoài dict chung).
    # 🌫️ Bladetrail [Afterimage] (core/models.py::inflict_bladetrail()) — debuff GẮN
    # LÊN MỤC TIÊU (không phải buff tự thân), lưu ở status["bladetrail"] của NGƯỜI
    # ĐANG MANG NÓ giống hệt mọi DoT khác (Burn/Bleed...) — TRƯỚC bản sửa này, dù
    # inflict_bladetrail()/get_bladetrail_dmg_multiplier() đã wire đủ vào dmg thật
    # (battle.py/dungeon_battle.py), field lại KHÔNG có mặt trong dict này nên
    # format_status_effects() (vốn đã được gọi sẵn ở mọi field liệt kê trạng thái)
    # âm thầm bỏ qua nó — chỉ cần thêm đúng 1 dòng này là tự động hiện, không cần sửa
    # gì thêm ở format_status_effects() hay bất kỳ Cog nào.
    "bladetrail": ("🌫️", "Bladetrail"),
    # ⛓️ Bind (Trói) — MỚI, xem case "bind" ở core/battle.py::_apply_status_kit_effect()/
    # core/dungeon_battle.py cùng tên (hiện chỉ RYOSHU_BLADE_KIT::on_ego dùng, data/status_kit.py).
    "bind": ("⛓️", "Trói"),
}


def format_status_effects(status: dict | None, id_key: str | None = None) -> str:
    """Chuỗi hiển thị NGẮN GỌN toàn bộ hiệu ứng trạng thái (core/status_effects.py)
    ĐANG > 0/True trên 1 entity (player hoặc quái), VD "🩸3 🌊1 💔2" — dùng ở mọi field
    liệt kê trạng thái trong embed (Tổ Đội/Kẻ Địch của Dungeon, field riêng từng người
    trong PvP). Trước đây mỗi nơi tự viết 1 lambda/nhánh if-else RIÊNG (thường chỉ phân
    biệt được 🔥 Burn/🩸 Bleed, mọi hiệu ứng MỚI khác — Sink/Rupture/Fragile/Power...— bị
    gộp chung vào 1 emoji 💥 vô nghĩa, hoặc bị bỏ sót hoàn toàn không hiện gì) — hàm này
    thay thế TẤT CẢ, đọc ĐỦ STATUS_EFFECT_DISPLAY nên tự động đúng khi core/status_effects.py
    thêm hiệu ứng mới (chỉ cần thêm 1 dòng vào dict trên, không cần sửa hàm này).

    `follow_up` (bool, không phải số) hiện riêng dạng nhãn "🔓" không kèm số, vì bản
    chất là cờ bật/tắt (đã dùng hết trong 1 lần) chứ không phải stack tích luỹ.

    `phantom_trace` (core/models.py::apply_phantom_trace(), bool, KHÔNG phải số) —
    cùng bản chất "cờ bật/tắt" như `follow_up` (Skill "Inevitable Termination" gắn
    cờ lên mục tiêu, tiêu thụ ở đòn Đánh Thường kế tiếp của Ryōshū) nên xử lý CHUNG
    kiểu với follow_up thay vì nhét vào STATUS_EFFECT_DISPLAY (dict đó chỉ dành cho
    stack SỐ, hiện `status[key]` trực tiếp — nhét 1 bool vào sẽ in ra "True"/"False"
    thay vì 1 icon, sai định dạng). Hiện nhãn "👻" (không kèm số) ĐẶT CẠNH "🔓" — nếu
    mục tiêu đang mang CẢ 2 cờ cùng lúc vẫn hiện đủ cả hai, không loại trừ nhau.

    ⚠️ `id_key` (MỚI) — badge "👻" CHỈ hiện khi `id_key == RYOSHU_BLADE_KEY`, dù cờ
    `phantom_trace` trong status vẫn có thể True cho MỌI entity (đây vốn là debuff
    GẮN LÊN MỤC TIÊU, không phải buff tự thân — xem docstring apply_phantom_trace()).
    Theo yêu cầu, badge "bóng ma" chỉ nên xuất hiện gắn liền với chính Ryōshū [HoS],
    tránh gây hiểu lầm khi 1 id khác (VD "the black silence") đang mang cờ debuff
    tạm thời lại hiện badge trông như đang sở hữu cơ chế của Ryōshū. Cờ +5% dmg vẫn
    tiêu thụ đúng như cũ (consume_phantom_trace() đọc thẳng status, không qua hàm
    này) — đây CHỈ là thay đổi hiển thị, không đổi số liệu sát thương thật.
    `id_key=None` (mặc định, giữ tương thích ngược cho lời gọi cũ chưa cập nhật) ->
    ẨN "👻" hoàn toàn (an toàn hơn là lỡ hiện sai), nơi gọi MUỐN thấy badge PHẢI
    chủ động truyền đúng identity_key/equip_key của entity đang hiển thị.

    ⚠️ BUG ĐÃ SỬA — `shin_turns`: TRƯỚC bản sửa này, "shin_turns" nằm CHUNG trong
    STATUS_EFFECT_DISPLAY nên badge 👁️ CHỈ hiện khi `status["shin_turns"] > 0`. Nhưng
    core/status_effects.py::apply_shin(permanent=True) (dùng lúc Ryōshū "Thức Tỉnh"
    Dihui Star's Blade, xem battle.py/dungeon_battle.py::_maybe_ryoshu_dihui_auto_
    trigger()) set CẢ `shin_permanent=True` LẪN `shin_turns=3` (SHIN_DEFAULT_TURNS) —
    tick_shin() vẫn trừ dần `shin_turns` mỗi lượt (KHÔNG đụng `shin_permanent`), nên
    sau 3 lượt badge biến mất khỏi /result dù is_shin_active() (đọc `shin_permanent OR
    shin_turns>0`) vẫn trả True — Shin THẬT RA vẫn đang hoạt động ngầm (roll MAX, +10%
    crit dmg...), chỉ là UI ngưng báo. Xử lý riêng dưới đây (giống follow_up/
    phantom_trace) để badge LUÔN khớp đúng is_shin_active(): permanent -> "👁️∞"
    (không đếm ngược), tạm thời (permanent=False) -> "👁️{turns}" như cũ.

    Trả về "" (rỗng, không phải None) nếu status rỗng/None hoặc mọi hiệu ứng đều đang
    ở 0/False — nơi gọi ghép thẳng vào 1 dòng (VD f"...{format_status_effects(p['status'])}")
    mà không cần tự kiểm tra rỗng trước."""
    if not status:
        return ""
    parts = [
        f"{emoji}{status[key]}"
        for key, (emoji, _label) in STATUS_EFFECT_DISPLAY.items()
        if status.get(key)
    ]
    if status.get("follow_up"):
        parts.append("🔓")
    if status.get("phantom_trace") and id_key == RYOSHU_BLADE_KEY:
        parts.append("👻")
    if status.get("shin_permanent"):
        parts.append("👁️∞")
    elif status.get("shin_turns"):
        parts.append(f"👁️{status['shin_turns']}")
    return " ".join(parts)


# ---------------------------------------------------------------
# 4c. HIỂN THỊ POISE — TÁCH RIÊNG khỏi format_status_effects() ở trên vì Poise KHÔNG
# nằm trong status dict (core/status_effects.py) như 12 key ở STATUS_EFFECT_DISPLAY,
# mà lưu TRỰC TIẾP ở player["poise"] (xem core/models.py::gain_poise() và các hàm
# poise khác — "player" ở đây là dict combat state, KHÔNG phải status dict con của nó).
#
# Trước bản sửa này, format_status_effects() chỉ đọc từ `status` nên dù Poise có tăng/
# giảm đúng ở engine (battle.py/dungeon_battle.py đã wire đủ gain_poise/roll_poise_crit/
# decay_poise_turn_end), KHÔNG có field nào trong dòng trạng thái /result hiển thị nó ra
# — chỉ lộ diện gián tiếp qua sự kiện "Nổ" (coin_trigger_events kind="poise", ảnh lớn
# riêng, xem battle.py::_record_coin_trigger()), KHÔNG hiện Stack đang tích được.
#
# 🏹 dùng ĐÚNG emoji đã ghi trong comment "🏹 Poise: % Nổ theo Stack HIỆN CÓ." rải khắp
# battle.py/dungeon_battle.py (roll_attack/roll_skill/roll_focus) — khớp emoji người
# đọc code đã quen, không bịa thêm 1 emoji khác cho cùng khái niệm.
POISE_EMOJI = "🏹"


def poise_badge(player: dict | None, key: str | None) -> str:
    """Chuỗi hiển thị Stack Poise hiện tại, VD '🏹6/30' — dùng ghép thẳng vào dòng
    trạng thái /result CẠNH format_status_effects(), VD:
        f"{format_status_effects(status)} {poise_badge(player, player['identity_key'])}".strip()

    Trả về "" (rỗng) nếu:
        - `player`/`key` rỗng,
        - Identity gắn với `key` KHÔNG sở hữu Poise (has_poise() == False — id thường
          không nên hiện field này, tránh spam "🏹0/10" lên mọi người chơi không liên quan),
        - HOẶC Stack hiện tại đang = 0 (id CÓ Poise nhưng chưa tích được gì lượt này —
          nhất quán với format_status_effects() chỉ hiện hiệu ứng > 0, không hiện field
          rỗng cho gọn dòng).

    Luôn hiện kèm trần Stack (get_poise_max_stack(key)) dạng "x/N" — KHÁC các hiệu ứng
    ở STATUS_EFFECT_DISPLAY (chỉ hiện số hiện tại, không kèm trần) vì Poise có trần
    RIÊNG theo từng Identity (max_stack trong data/egos.py, VD Shi Faust=10, Ryōshū
    Blade=30) — hiện kèm trần giúp người chơi biết còn cách bao xa tới lúc chắc chắn
    dễ "Nổ" (chance = stack × crit_chance_per_stack, kẹp cap), không phải chỉ đoán mù
    1 con số trơn."""
    if not player or not key or not has_poise(key):
        return ""
    stack = player.get("poise", 0)
    if stack <= 0:
        return ""
    max_stack = get_poise_max_stack(key)
    return f"{POISE_EMOJI}{stack}/{max_stack}"


# ---------------------------------------------------------------
# 4d. HIỂN THỊ ENTANGLEMENT / STRING SEVERANCE / ENTANGLED LIFE (羅生, Ryōshū Blade of
# the House of Spiders) — CÙNG lý do tách riêng khỏi format_status_effects() như Poise:
# cả 3 lưu TRỰC TIẾP ở player["entanglement"]/["entanglement_cap"]/["string_severance"]/
# ["entangled_life"] (core/models.py::gain_entanglement()/raise_entanglement_cap()/
# gain_entangled_life()), KHÔNG nằm trong status dict.
#
# Trước bản sửa này, CẢ 3 đều tính đúng vào dmg thật (entanglement_dmg_bonus()/
# consume_entangled_life_multiplier() đã wire ở battle.py/dungeon_battle.py) nhưng
# hoàn toàn KHÔNG hiện ở đâu trong /result — Entanglement/String Severance CHỈ có 1
# dòng log MỘT LẦN DUY NHẤT lúc thay đổi (core/dungeon_battle.py, khối "🕸️ RYŌSHŪ...
# đồng đội chết"), KHÔNG có ở stat_line liên tục như Poise; Entangled Life thì hoàn
# toàn trắng, không 1 dòng log nào. 3 hàm dưới đây bổ sung đúng phần "hiện liên tục"
# đang thiếu, dùng CHUNG emoji 🕸️ (khớp đúng emoji dòng log "cảm nhận sợi tơ vừa đứt"
# đã có sẵn ở dungeon_battle.py, không bịa icon mới cho cùng 1 cụm cơ chế).
#
# ⚠️ Entanglement/String Severance CHỈ có ý nghĩa ở Dungeon (PvP 1vs1 không có khái
# niệm "đồng đội chết" để kích hoạt — xem ghi chú ở core/battle.py, đầu khối import
# RYŌSHŪ) nên trong PvP 2 hàm entanglement_badge()/severance_badge() LUÔN trả "" (vì
# stack LUÔN = 0), tự động ẩn mà không cần nơi gọi tự kiểm tra PvP/Dungeon riêng.
# Entangled Life thì hoạt động ĐẦY ĐỦ ở CẢ HAI chế độ (gắn liền với /ego, không liên
# quan gì "đồng đội") nên entangled_life_badge() dùng được ở cả 2 nơi.
ENTANGLEMENT_EMOJI = "🕸️"


def entanglement_badge(player: dict | None, key: str | None) -> str:
    """VD '🕸️3/9' — trần hiện theo player["entanglement_cap"] (đã được
    raise_entanglement_cap() nới, mặc định 4, trần tối đa 9). Trả về "" nếu không sở
    hữu Entanglement hoặc stack hiện = 0 (LUÔN đúng trong PvP, xem ghi chú ở trên)."""
    if not player or not key or not has_entanglement(key):
        return ""
    stack = player.get("entanglement", 0)
    if stack <= 0:
        return ""
    cfg = get_entanglement_config(key)
    cap = player.get("entanglement_cap", cfg.get("base_cap", 4))
    return f"{ENTANGLEMENT_EMOJI}{stack}/{cap}"


def string_severance_badge(player: dict | None, key: str | None) -> str:
    """VD '🕸️2/4 (-15.0%)' — kèm luôn % giảm sát thương NHẬN VÀO quy đổi từ stack
    (7.5%/stack, khớp đúng công thức đang dùng ở core/dungeon_battle.py::resolve_turn()
    khối "player_frag"), để người chơi không phải tự nhân nhẩm. Trả về "" nếu không sở
    hữu Entanglement (String Severance đi kèm cùng cfg) hoặc stack hiện = 0."""
    if not player or not key or not has_entanglement(key):
        return ""
    stack = player.get("string_severance", 0)
    if stack <= 0:
        return ""
    cap = get_entanglement_config(key).get("severance_cap", 4)
    return f"{ENTANGLEMENT_EMOJI}{stack}/{cap} (-{stack * 7.5:.1f}%)"


def entangled_life_badge(player: dict | None, key: str | None) -> str:
    """VD '🕸️66 (+13% dmg EGO kế)' — số thô KHÔNG kèm trần (stack tích luỹ không có
    trần lúc TÍCH, chỉ trần % dmg bonus lúc TIÊU — xem consume_entangled_life_multiplier()),
    kèm luôn PREVIEW % dmg bonus sẽ áp dụng NẾU dùng /ego ngay bây giờ (tính y hệt công
    thức consume_entangled_life_multiplier() nhưng KHÔNG tiêu thật, chỉ đọc để hiển
    thị) — giúp người chơi cân nhắc "dùng EGO ngay hay chờ tích thêm" thay vì phải tự
    nhẩm stack // 5 × per_5. Dùng được ở CẢ PvP lẫn Dungeon (không liên quan "đồng đội
    chết"). Trả về "" nếu không sở hữu cơ chế này hoặc stack hiện = 0 (vừa tiêu sạch ở
    lần dùng EGO gần nhất, hoặc chưa từng dùng EGO nào trong trận)."""
    if not player or not key or not has_entangled_life(key):
        return ""
    stack = player.get("entangled_life", 0)
    if stack <= 0:
        return ""
    cfg = get_entangled_life_config(key)
    per_5 = cfg.get("dmg_percent_per_5_stack", 0.01)
    cap = cfg.get("dmg_bonus_cap", 0.30)
    preview_bonus = min(cap, (stack // 5) * per_5)
    return f"{ENTANGLEMENT_EMOJI}{stack} (+{preview_bonus * 100:.0f}% dmg EGO kế)"


# ---------------------------------------------------------------
# 4e. HIỂN THỊ DSB (Dihui Star's Blade, 🗡️ Ryōshū Blade of the House of Spiders) — TRƯỚC
# bản sửa này KHÔNG có badge nào cả (grep toàn bộ ui_helpers.py/combat.py/identity.py
# không ra 1 kết quả nào chứa "dsb") — người chơi CHỈ biết mình đang tích bao nhiêu/50
# qua đúng 1 dòng log DUY NHẤT lúc auto-trigger bắn ra ("đã tích đủ X Dihui Star's
# Blade"), không có cách nào theo dõi tiến độ TRƯỚC khi đủ 50 (core/models.py::gain_dsb(),
# lưu ở player["ryoshu_dsb_stacks"] — TÁCH RIÊNG khỏi status dict giống Poise/
# Entanglement, nên cùng lý do phải viết badge riêng thay vì nhét vào
# STATUS_EFFECT_DISPLAY/format_status_effects()).
#
# 🗡️{stacks}/{RYOSHU_DIHUI_TRIGGER_THRESHOLD} CHỈ hiện TRƯỚC khi "Thức Tỉnh"
# (player["ryoshu_dihui_awakened"] chưa True) — sau khi đã Thức Tỉnh, DSB không còn ý
# nghĩa "đang đếm tới ngưỡng" nữa (cờ awakened vĩnh viễn, is_shin_active() cũng vĩnh
# viễn True từ đó — xem badge Shin "👁️∞" ở format_status_effects() phía trên), nên ẩn
# đi để không tốn chỗ hiển thị 1 con số không còn tác dụng gì thêm.
# ---------------------------------------------------------------
DSB_EMOJI = "🗡️"


def dsb_badge(player: dict | None, key: str | None) -> str:
    """VD '🗡️23/50' — chỉ áp dụng cho ĐÚNG Ryōshū Blade (key == RYOSHU_BLADE_KEY, id
    duy nhất sở hữu cơ chế DSB). Trả về "" nếu:
        - `player`/`key` rỗng, hoặc `key` không phải Ryōshū Blade,
        - Identity ĐÃ Thức Tỉnh (player["ryoshu_dihui_awakened"] == True — xem docstring
          trên để biết lý do ẩn),
        - HOẶC DSB hiện tại đang = 0 (chưa từng gây Bladetrail lần nào, nhất quán với
          các badge khác chỉ hiện khi > 0)."""
    if not player or key != RYOSHU_BLADE_KEY:
        return ""
    if player.get("ryoshu_dihui_awakened"):
        return ""
    stack = player.get("ryoshu_dsb_stacks", 0)
    if stack <= 0:
        return ""
    return f"{DSB_EMOJI}{stack}/{RYOSHU_DIHUI_TRIGGER_THRESHOLD}"


# ---------------------------------------------------------------
# 5. FIELD EMBED AN TOÀN — tự chia nhỏ khi vượt giới hạn cứng 1024 ký tự/field
# ---------------------------------------------------------------
EMBED_FIELD_MAX = 1024


def add_field_chunked(embed, name: str, value: str, inline: bool = False) -> None:
    """Thêm 1 field vào `embed` (bất kỳ object nào có .add_field(name=, value=,
    inline=), thường là discord.Embed — nhận qua duck-typing để module này KHÔNG
    phải import discord), TỰ ĐỘNG chia nhỏ thành nhiều field nối tiếp nếu `value`
    vượt quá 1024 ký tự — giới hạn CỨNG của Discord (embeds[i].fields[j].value).
    Vượt giới hạn này khiến Discord từ chối gửi TOÀN BỘ tin nhắn (HTTPException
    50035 "Must be 1024 or fewer in length"), không phải chỉ cắt bớt nội dung.

    Field "Kỹ Năng"/"Skill..." là nơi dễ dính lỗi này nhất vì thường gộp nhiều
    dòng Skill + text biến thể (Hardblood Bậc 3, Bloodied Hand, Ăn Mòn, Combo Page
    lúc Đeo Mặt Nạ...) tuỳ Id/trạng thái, nên độ dài không cố định. Dùng hàm này
    thay cho MỌI embed.add_field() có value là text động/ghép chuỗi (danh sách
    Skill, mô tả Phase...) ở bất kỳ Cog nào build embed (cogs/identity.py,
    cogs/combat.py, cogs/dungeon.py...) thay vì add_field() thẳng.

    Ưu tiên cắt tại ranh giới DÒNG (\n) để không cắt ngang giữa 1 dòng mô tả
    Skill; chỉ cắt cứng theo ký tự nếu lỡ có 1 dòng ĐƠN LẺ đã dài hơn 1024 (rất
    hiếm). Field đầu tiên giữ nguyên `name`, các field tràn tiếp theo được đặt
    tên "{name} (tiếp 2)", "{name} (tiếp 3)"..."""
    value = value or "—"
    if len(value) <= EMBED_FIELD_MAX:
        embed.add_field(name=name, value=value, inline=inline)
        return

    chunks: list[str] = []
    current = ""
    for line in value.split("\n"):
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > EMBED_FIELD_MAX:
            if current:
                chunks.append(current)
            if len(line) > EMBED_FIELD_MAX:
                for i in range(0, len(line), EMBED_FIELD_MAX):
                    chunks.append(line[i:i + EMBED_FIELD_MAX])
                current = ""
            else:
                current = line
        else:
            current = candidate
    if current:
        chunks.append(current)

    for i, chunk in enumerate(chunks):
        field_name = name if i == 0 else f"{name} (tiếp {i + 1})"
        embed.add_field(name=field_name, value=chunk, inline=inline)


# ---------------------------------------------------------------
# 6. BADGE COIN TYPE TRÊN TEXT SKILL TĨNH (/id, /equip)
# ---------------------------------------------------------------
# ⚠️ TRƯỚC bản này, coin_badge() (core/coin_types.py) CHỈ hiện ở /help (build ĐỘNG từ
# identity.skill_list, xem cogs/help.py::_skill_line()) — /equip và mọi nhánh /id (bình
# thường, Ăn Mòn, Bloodied Hand, Manifest, Đeo Mặt Nạ, Phase 2 Rien, Ranged Form Shi
# Faust) đều hiển thị THẲNG 1 chuỗi TEXT TĨNH viết tay trong data/identities.py
# (char.skills/char.ranged_skills_text/char.phase2_skills_text...), KHÔNG hề gắn badge
# gì -> người chơi phải mở riêng /help mới biết Skill mình đang dùng có Coin gì, ngay
# giữa lúc đang xem hồ sơ Id của chính mình. Hàm dưới đây vá đúng khoảng trống UX đó mà
# KHÔNG cần đổi cấu trúc text tĩnh hiện có ở identities.py.
_SKILL_LINE_NAME_RE = re.compile(r"\*\*(.+?):\*\*")
_DICE_DMG_RE = re.compile(r"(\d+) Dice, (\d+)-(\d+) DMG")


def _rien_power_line(skill_name: str, line: str) -> str:
    """Đổi "N Dice, a-b DMG" thành "N Dice, Power a-b" cho mọi skill đã có số thẻ thật (data/skill_power.py::SKILL_POWER,
    thang x1): Power = Base .. Base + Coin x số xu. a-b là khoảng POWER của thẻ, KHÔNG phải sát thương cuối (còn nhân
    kháng, chênh Level, Crit, Stagger...). Skill của Rien có xu dùng lại (Furioso) tính theo rien_kit và ghi thêm tổng số
    lần tung. Skill CHƯA có số thẻ thật (số quy đổi thang cũ) giữ nguyên "DMG". Chuỗi gốc ở identities.py không đổi
    (models.py parse theo "DMG"). Lỗi/không khớp -> giữ nguyên dòng."""
    m = _DICE_DMG_RE.search(line)
    if not m:
        return line
    n, extra = int(m.group(1)), ""
    try:
        from data import rien_kit
        lo, hi = rien_kit.damage_dmg_range(skill_name)
        tosses = rien_kit.total_tosses(skill_name)
        extra = f" (→ {tosses} lần tung)" if tosses > n else ""
    except Exception:
        try:
            from data.skill_power import SKILL_POWER
            real = SKILL_POWER.get(skill_name)
            if not real:
                return line
            lo, hi = int(real[0]), int(real[0]) + int(real[1]) * n
        except Exception:
            return line
    return _DICE_DMG_RE.sub(lambda mo: f"{mo.group(1)} Dice{extra}, Power {lo}-{hi}", line, count=1)


def annotate_skills_with_coin_badges(skills_text: str, skill_list) -> str:
    """Chèn thêm ` · <badge>` vào CUỐI mỗi dòng `**Tên Skill:** ...` trong `skills_text`
    (chuỗi tĩnh của identities.py), tra theo ĐÚNG `skill_list` (list[Skill] tương ứng
    của Identity đó — truyền `identity.skill_list`/`identity.ranged_skill_list`/
    `identity.phase2_skill_list`/`identity.phase2_sub2_skill_list` tuỳ nhánh /id đang
    hiển thị, xem data/coin_kit.py::apply_coin_kit() + data/damage_kit.py::
    apply_damage_kit() — 2 hàm đó đã gán coin_type/damage_type thật lên object Skill
    trong CẢ 4 list này lúc bot khởi động). Tên hàm giữ nguyên "..._coin_badges" (lịch
    sử, ban đầu chỉ làm Coin Type) dù từ bản này ĐÃ gộp thêm Damage Type — KHÔNG đổi tên
    để tránh phải sửa lại toàn bộ ~8 điểm gọi ở cogs/identity.py.

    Khớp tên theo ĐÚNG chuỗi trong `**Tên:**` — Skill nào không tìm thấy trong
    `skill_list` (VD dòng Skill Distortion/Bloodied Hand đã đổi tên khác bản gốc, hoặc
    Skill phụ lúc Đeo Mặt Nạ/Manifest nằm ngoài `skills_text`) sẽ ĐƯỢC BỎ QUA ÊM (không
    thêm badge gì) — KHÔNG raise lỗi, an toàn để gọi với bất kỳ biến thể text nào kể cả
    khi tên không khớp 100%.

    ⚔️ Damage Type (Slash/Pierce/Blunt) LUÔN được thêm cho Skill khớp tên tìm thấy —
    khác Coin Type (chỉ thêm khi KHÁC Normal), vì mọi Skill thật trong game gốc đều
    mang đúng 1 loại sát thương, không có khái niệm "Normal" để ẩn đi.
    🪙 Coin Type giữ nguyên hành vi cũ: chỉ thêm hậu tố khi khác Normal, tránh rối mắt
    cho id không có Coin đặc biệt nào (VD Talisman/Butler/Priest/Sancho/Black Silence/
    Shi Faust — xem data/coin_kit.py)."""
    coin_by_name = {
        sk.name: normalize_coin_type(getattr(sk, "coin_type", COIN_NORMAL))
        for sk in (skill_list or [])
    }
    damage_by_name = {
        sk.name: normalize_damage_type(getattr(sk, "damage_type", DAMAGE_SLASH))
        for sk in (skill_list or [])
    }
    if not coin_by_name and not damage_by_name:
        return skills_text  # skill_list rỗng -> không có gì để tra, khỏi xử lý thừa.

    out_lines = []
    for line in (skills_text or "").split("\n"):
        m = _SKILL_LINE_NAME_RE.match(line.strip())
        if m:
            skill_name = m.group(1)
            line = _rien_power_line(skill_name, line)
            badges = []
            if skill_name in damage_by_name:
                badges.append(damage_badge(damage_by_name[skill_name]))
            coin_type = coin_by_name.get(skill_name, COIN_NORMAL)
            if coin_type != COIN_NORMAL:
                badges.append(coin_badge(coin_type))
            if badges:
                line = f"{line} · {' · '.join(badges)}"
        out_lines.append(line)
    return "\n".join(out_lines)

# ---------------------------------------------------------------
# 7. BADGE DAMAGE TYPE TRÊN FIELD "KHÁNG TÍNH" (/id)
# ---------------------------------------------------------------
# ⚠️ Field "Tấn Công" đã có damage_badge(char.atk_damage_type) và field "Kỹ Năng" đã có
# damage_badge gắn cuối mỗi dòng Skill (qua annotate_skills_with_coin_badges) — nhưng
# field "Kháng Tính" (char.resists, VD "Slash: 1.1x\nPierce: 0.8x\nBlunt: 1.3x") vẫn là
# text TRẦN không icon, dù đây CHÍNH LÀ bảng người chơi cần đối chiếu với 2 field kia để
# biết 1 đòn Slash/Pierce/Blunt cụ thể sẽ ăn/né bao nhiêu. Hàm dưới đây vá nốt khoảng
# trống UX này — dùng chung 1 nguồn DAMAGE_EMOJI với damage_badge()/damage_badge_for_action()
# (core/damage_types.py) nên icon LUÔN khớp nhau ở cả 3 field, không thể lệch.
_RESIST_LINE_PREFIX_RE = re.compile(r"^(Slash|Pierce|Blunt)\s*:", re.IGNORECASE)


def annotate_resists_with_damage_badges(resists_text: str) -> str:
    """Chèn custom emoji Slash/Pierce/Blunt (core/damage_types.py::DAMAGE_EMOJI) vào ĐẦU
    mỗi dòng kháng cự tương ứng trong `identity.resists`, VD:
        "Slash: 1.1x"  ->  "<:slash:...> Slash: 1.1x"
    CHỈ thêm emoji, KHÔNG lặp lại tên loại sát thương (dòng gốc đã có sẵn "Slash"/
    "Pierce"/"Blunt") — khác annotate_skills_with_coin_badges() (dòng Skill gốc KHÔNG có
    tên loại sát thương nên phải thêm cả emoji lẫn tên qua damage_badge() đầy đủ).

    Dòng nào không khớp định dạng "Slash/Pierce/Blunt: ..." ngay đầu dòng (tiêu đề phụ,
    dòng trống, ghi chú thêm, format lạ...) được giữ NGUYÊN — an toàn cho `identity.resists`
    của bất kỳ Id nào, kể cả những Id có ghi chú thêm ngoài 3 dòng resist chuẩn."""
    out_lines = []
    for line in (resists_text or "").split("\n"):
        m = _RESIST_LINE_PREFIX_RE.match(line.strip())
        if m:
            dt = normalize_damage_type(m.group(1).lower())
            emoji = DAMAGE_EMOJI.get(dt, "")
            out_lines.append(f"{emoji} {line.strip()}".strip())
        else:
            out_lines.append(line)
    return "\n".join(out_lines)