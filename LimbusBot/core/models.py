"""Định nghĩa các model thuần dữ liệu (không import discord)."""
import re
import random

from data.egos import EGO_DB
from core.coin_types import normalize_coin_types
from core.status_effects import (
    ensure_status, is_shin_active, SHIN_CRIT_DMG_BONUS, SHIN_POISE_GAIN_BONUS,
    SHIN_DAMAGE_TAKEN_REDUCTION, consume_crit_dmg_up,
)

# ---------------------------------------------------------------
# EGO dùng chung cho cả Battle (PvP) và DungeonRun (PvE)
# ---------------------------------------------------------------
DEFAULT_EGO = {
    "name": "Tàn Dư E.G.O", "cost": 20, "min": 30, "max": 60, "dice": 1,
    "type": "sử dụng", "desc": "Sức mạnh vô danh từ tàn dư tâm trí.", "image_url": None
}

# Các "type" EGO dùng cơ chế TRẠNG THÁI (Manifest/Awaken: tốn HP, không tốn Sanity,
# kích hoạt trạng thái kéo dài nhiều lượt tự động COUNTER đòn tấn công).
# Mọi type KHÔNG nằm trong đây (Effloresce, Distort, "sử dụng"...) sẽ dùng cơ chế
# TUYỆT KỸ (Burst: tốn Sanity, ra đòn 1 lần ngay lập tức, có nguy cơ Ăn Mòn).
STATE_EGO_TYPES = {"manifest"}


def get_ego_skill(key: str) -> dict:
    """Lấy thông tin E.G.O gắn với 1 Identity (key trùng với IDENTITY_DB / EGO_DB)."""
    return EGO_DB.get(key, DEFAULT_EGO)


def is_state_ego(ego_type: str) -> bool:
    """True nếu type này dùng cơ chế Trạng Thái (Manifest/Awaken) thay vì Tuyệt Kỹ (Burst)."""
    return (ego_type or "").strip().lower() in STATE_EGO_TYPES


def get_manifest_skill(key: str):
    """Trả về đối tượng Skill ẨN — chỉ dùng được khi Identity đang ở trạng thái Manifest E.G.O
    (VD: 'Dọn Dẹp Rác Rưởi' của Butler). Trả về None nếu ID này không sở hữu Skill Manifest riêng."""
    ego = get_ego_skill(key)
    m = ego.get("manifest_skill")
    if not m:
        return None
    return Skill(name=m["name"], dice=m["dice"], dmg_min=m["dmg_min"], dmg_max=m["dmg_max"], cooldown=m["cooldown"])


def get_manifest_skill_effect(key: str) -> str:
    """Trả về hiệu ứng phụ đặc biệt (nếu có) gắn với Skill Manifest riêng của ID này.
    VD: 'block_crush' cho Contempt AWE (giảm hiệu quả Block kế tiếp của mục tiêu)."""
    ego = get_ego_skill(key)
    m = ego.get("manifest_skill") or {}
    return m.get("effect", "")


def get_corrosion_sprites(key: str):
    """Trả về dict sprite riêng {'idle_anim','idle_sprite','attack','evade','block'} cho trạng thái
    ĂN MÒN (Corrosion) của EGO Tuyệt Kỹ gắn với Identity này. Trả về None nếu ID chưa có sprite riêng."""
    ego = get_ego_skill(key)
    return ego.get("corrosion_sprites")


def get_corrosion_name(key: str) -> str:
    """Tên hiển thị của trạng thái Ăn Mòn (VD: 'Ardor Blossom Star'). Rỗng nếu chưa có."""
    ego = get_ego_skill(key)
    return ego.get("corrosion_name", "")


def get_corrosion_max_hp(key: str, current_max_hp: int) -> int:
    """Max HP mới khi Identity kích hoạt Ăn Mòn (dùng /ego lúc Sanity âm).
    CHỈ những Identity có khai báo riêng 'corrosion_max_hp' trong egos.py (VD: Ardor Blossom -> 500)
    mới đổi Max HP. Các Identity khác GIỮ NGUYÊN Max HP gốc của chính mình (trả về current_max_hp)."""
    ego = get_ego_skill(key)
    return ego.get("corrosion_max_hp", current_max_hp)


def get_mask_max_hp(key: str, current_max_hp: int) -> int:
    """Max HP mới khi Identity kích hoạt trạng thái 'đeo Mặt Nạ' riêng (HIỆN CHỈ
    Angelica — xem data/egos.py -> 'mask_max_hp'). KHÁC với get_corrosion_max_hp():
    đây KHÔNG đi qua cơ chế Ăn Mòn (has_corrosion_status()/player['corroded']),
    dùng field riêng 'mask_max_hp' để tránh đụng vào bất kỳ Identity nào khác đang
    dùng 'corrosion_max_hp'. Trả về current_max_hp nếu Identity không sở hữu field này."""
    ego = get_ego_skill(key)
    return ego.get("mask_max_hp", current_max_hp)


def apply_angelica_unmask(player: dict, base_max_hp: int) -> None:
    """Xử lý Gỡ Mặt Nạ (Angelica): trần Max HP giảm từ 999 (Đeo) về base_max_hp
    (thường 350). Model 'lớp đệm' (overshield) — phần HP VƯỢT base_max_hp lúc
    đang đeo Mặt Nạ được coi như 1 lớp đệm tạm thời (KHÔNG phải máu thật), tự
    hứng đòn TRƯỚC, rồi mới tới máu thật:
        - Nếu HP hiện tại (lúc đang đeo) > base_max_hp -> lớp đệm vẫn còn dư,
          nghĩa là máu THẬT bên dưới chưa hề bị đụng tới -> vẫn ĐẦY (base_max_hp)
          ngay sau khi gỡ.
        - Nếu HP hiện tại <= base_max_hp -> lớp đệm đã bị xuyên thủng từ trước,
          đòn đã ăn thẳng vào máu thật -> giữ NGUYÊN đúng con số đó, không hồi
          cũng không mất thêm khi gỡ.
    Phần đệm CÒN DƯ (nếu có) được LƯU vào player['angelica_mask_bonus_hp'] để
    cộng ngược lại ở lần Đeo Mặt Nạ TIẾP THEO (xem apply_angelica_remask())
    thay vì mất trắng vĩnh viễn ngay lúc gỡ."""
    total = player["hp"]
    player["angelica_mask_bonus_hp"] = max(0, total - base_max_hp)
    player["hp"] = min(base_max_hp, total)
    player["max_hp"] = base_max_hp


def apply_angelica_remask(player: dict, new_max_hp: int) -> None:
    """Xử lý Đeo Mặt Nạ LẦN THỨ 2 TRỞ ĐI (đã từng Gỡ ra rồi Đeo lại): khôi phục lại
    ĐÚNG lớp đệm (nếu có) đã lưu ở lần Gỡ Mặt Nạ gần nhất qua apply_angelica_unmask()
    — cộng thẳng vào máu thật hiện tại, kẹp trần ở new_max_hp (999). Nếu lần Gỡ
    trước KHÔNG dư đệm (angelica_mask_bonus_hp = 0, VD máu thật lúc gỡ vốn đã thấp
    hơn base_max_hp), Đeo lại chỉ đơn thuần nới trần, KHÔNG cộng thêm máu gì cả —
    không có cách nào lợi máu qua việc bật/tắt Mặt Nạ liên tục nếu không hứng thêm
    đòn nào ở giữa 2 lần đó."""
    bonus = player.pop("angelica_mask_bonus_hp", 0)
    player["max_hp"] = new_max_hp
    player["hp"] = min(new_max_hp, player["hp"] + bonus)


def get_masked_extra_skills(key: str) -> list:
    """Trả về DANH SÁCH Skill PHỤ chỉ dùng được khi Identity đang ở trạng thái 'đeo Mặt Nạ'
    riêng (HIỆN CHỈ Angelica — xem data/egos.py -> 'masked_extra_skills', VD 3 skill
    'Combo: X' giống Roland). KHÁC với get_manifest_skill() (đơn, chỉ 1 skill ẩn DUY NHẤT,
    VD 'Durandal'): hàm này hỗ trợ NHIỀU skill cùng lúc, cùng phong cách với
    get_corrosion_skills() (số nhiều) của The Black Silence bên dưới.
    Trả về [] nếu Identity không khai báo field này."""
    ego = get_ego_skill(key)
    extra = ego.get("masked_extra_skills")
    if not extra:
        return []
    return [
        Skill(name=s["name"], dice=s["dice"], dmg_min=s["dmg_min"], dmg_max=s["dmg_max"], cooldown=s.get("cooldown", 0))
        for s in extra
    ]


def get_masked_skill_image(key: str, skill_name: str) -> str:
    """Ảnh riêng cho 1 Skill hiển thị lúc Identity đang ở trạng thái 'đeo Mặt Nạ'
    (HIỆN CHỈ Angelica, VD ảnh riêng cho Skill ẩn 'Durandal') — đọc từ field
    'skill_images_masked' trong egos.py. Trả về chuỗi rỗng nếu không có, nơi gọi nên
    fallback về get_skill_image()/ảnh Attack chung."""
    ego = get_ego_skill(key)
    val = (ego.get("skill_images_masked") or {}).get(skill_name, "")
    if isinstance(val, list):
        return random.choice(val) if val else ""
    return val


def get_angelica_tank_lockdown_hp_percent(key: str) -> float:
    """Ngưỡng % HP (VD 0.25 = 25%) để kích hoạt trạng thái 'Phòng Thủ Tuyệt Đối' của
    Angelica (xem data/egos.py -> 'tank_lockdown_hp_percent'). Trả về 0 (falsy) nếu
    Identity này không khai báo field — nơi gọi coi như KHÔNG có cơ chế này."""
    ego = get_ego_skill(key)
    return ego.get("tank_lockdown_hp_percent", 0)


def get_angelica_tank_lockdown_weapons(key: str) -> list:
    """Danh sách vũ khí Angelica có thể rút ra từ găng tay đen tuyền lúc đang Phòng Thủ
    Tuyệt Đối (xem data/egos.py -> 'tank_lockdown_weapons'), mỗi phần tử là 1 dict
    {\"weapon\", \"weapon_image\", \"skill_name\", \"dice\", \"dmg_min\", \"dmg_max\", \"skill_image\"}.
    Trả về [] nếu Identity không khai báo field này."""
    ego = get_ego_skill(key)
    return ego.get("tank_lockdown_weapons") or []


def roll_angelica_weapon_pull(key: str) -> dict | None:
    """Rút NGẪU NHIÊN 1 vũ khí trong get_angelica_tank_lockdown_weapons(key), rồi NẾU
    vũ khí đó ứng với NHIỀU Skill (field 'skills' có >1 phần tử — VD Gauntlets and
    Revolver), random tiếp NGẪU NHIÊN 1 TRONG SỐ các Skill đó. Trả về dict phẳng
    {\"weapon\", \"weapon_image\", \"skill_name\", \"dice\", \"dmg_min\", \"dmg_max\", \"skill_image\"}
    sẵn sàng dùng để tính damage + build embed, hoặc None nếu Identity không sở hữu
    cơ chế Tank Lockdown (không có vũ khí nào)."""
    weapons = get_angelica_tank_lockdown_weapons(key)
    if not weapons:
        return None
    weapon = random.choice(weapons)
    skill = random.choice(weapon["skills"])

    # ⚠️ FIX (2026-07-27): "skill_image" trong data/egos.py::tank_lockdown_weapons
    # đôi khi trỏ thẳng tới hằng số assets.py dạng list[str] (nhiều ảnh biến thể,
    # VD ID_BLACKSILENCE_SKILL_CRYSTAL_ATELIER/ALLAS_WORKSHOP/ATELIER_LOGIC/
    # WHEELS_INDUSTRY/DURANDAL) thay vì 1 chuỗi URL đơn — khác với get_skill_image()
    # ở trên vốn LUÔN tự random.choice() nếu gặp list. Thiếu bước resolve này khiến
    # cogs/combat.py::_build_angelica_weapon_pull_embeds() gọi set_image(url=<list>)
    # -> Discord trả lỗi "Invalid Form Body: Not a well formed URL" và crash /result
    # bất cứ khi nào rút trúng vũ khí map với 1 trong các skill này. Áp dụng cùng
    # kiểu xử lý random.choice() như get_skill_image()/get_masked_skill_image() cho
    # cả weapon_image lẫn skill_image để phòng trường hợp weapon_image sau này cũng
    # đổi thành list.
    weapon_image = weapon.get("weapon_image")
    if isinstance(weapon_image, list):
        weapon_image = random.choice(weapon_image) if weapon_image else None

    skill_image = skill.get("skill_image")
    if isinstance(skill_image, list):
        skill_image = random.choice(skill_image) if skill_image else None

    return {
        "weapon": weapon["weapon"],
        "weapon_image": weapon_image,
        "skill_name": skill["skill_name"],
        "dice": skill["dice"],
        "dmg_min": skill["dmg_min"],
        "dmg_max": skill["dmg_max"],
        "skill_image": skill_image,
    }


def get_combo_partner(key: str, skill_name: str) -> dict:
    """Combo Page (BETA, xem data/egos.py -> EGO_DB[key]['combo_pairs']) — khi Identity
    `key` (hiện CHỈ 'the black silence') dùng đúng 1 Skill Ăn Mòn tên `skill_name` (VD
    'Combo: Zelkova Workshop'), trả về dict mô tả cặp Combo tương ứng:
        {"partner_skill": str, "effect": str, "effect_desc": str}
    - "partner_skill": tên Skill 'gốc' bên phía Angelica cần dùng CÙNG LƯỢT + CÙNG MỤC
      TIÊU để kích hoạt Combo (xem core/dungeon_battle.py::_apply_angelica_blacksilence_combo).
    - "effect": mã hiệu ứng phụ sẽ cộng thêm ("feeble" | "bind_paralysis" | "stagger_resist").
    - "effect_desc": mô tả hiển thị trong log trận đấu.

    Trả về {} (falsy) nếu Identity không khai báo 'combo_pairs', hoặc `skill_name` không
    khớp entry Combo nào — nơi gọi chỉ cần `if not combo: return` để bỏ qua an toàn."""
    ego = get_ego_skill(key)
    return (ego.get("combo_pairs") or {}).get(skill_name, {})


def get_corrosion_skill_text(key: str) -> str:
    """Chuỗi mô tả Skill dùng khi đang ở trạng thái Ăn Mòn — thay thế Skill cũ trong các embed liên quan."""
    ego = get_ego_skill(key)
    return ego.get("corrosion_skill_text", "")


def get_corrosion_full_skill_text(key: str, base_skills_text: str) -> str:
    """Chuỗi mô tả Skill hiển thị khi đang Ăn Mòn, có tính đến việc Identity có được dùng lại
    Skill GỐC (trước Distort) hay không:
    - Identity có NHIỀU Skill Ăn Mòn (VD boss 'The Black Silence') -> vẫn dùng được CẢ Skill gốc
      lẫn Skill Distort (xem battle.py/dungeon_battle.py find_skill) -> hiển thị GỘP cả 2, Skill
      gốc trước rồi tới Skill Ăn Mòn, khớp với đúng thứ tự đánh số 1..N rồi N+1..N+M.
    - Identity chỉ có ĐÚNG 1 Skill Ăn Mòn (VD Ardor Blossom) -> Skill đó THAY THẾ hoàn toàn Skill
      gốc như cũ -> chỉ hiển thị mỗi corrosion_skill_text, không gộp base_skills_text.
    """
    corrosion_skills = get_corrosion_skills(key)
    corr_text = get_corrosion_skill_text(key)
    if len(corrosion_skills) > 1 and base_skills_text:
        return f"{base_skills_text}\n{corr_text}"
    return corr_text


# Vị trí đang luân chuyển tới của mỗi cặp (identity_key, skill_name) khai báo dưới
# dạng TUPLE trong `skill_images` (xem get_skill_image() bên dưới) — CHỈ ở bộ nhớ
# (KHÔNG lưu qua core/storage.py), reset về đầu danh sách mỗi khi bot restart,
# không ảnh hưởng gì tới state trận đấu/ví/gacha.
_skill_image_cycle_index: dict[tuple[str, str], int] = {}


def get_corrosion_skill_image(key: str) -> str:
    """Ảnh riêng hiển thị khi dùng Skill Ăn Mòn thật qua /skill (VD: 'Ardor Blossom Star').
    Trả về chuỗi rỗng nếu Identity chưa có ảnh riêng cho Skill Ăn Mòn."""
    ego = get_ego_skill(key)
    return (ego.get("corrosion_skill") or {}).get("image_url", "")


def get_skill_image(key: str, skill_name: str) -> str:
    """Ảnh riêng hiển thị khi dùng 1 Skill THƯỜNG (chưa Ăn Mòn) cụ thể theo tên — VD: 'E.G.O -
    A.B.S. Activation' của Ardor Blossom. Trả về chuỗi rỗng nếu skill này chưa có ảnh riêng
    (lúc đó nơi gọi nên fallback về ảnh Attack chung của Identity).

    Giá trị trong `skill_images` có thể là:
    - 1 chuỗi URL (như trước giờ).
    - 1 TUPLE nhiều URL -> LUÂN CHUYỂN TUẦN TỰ từng ảnh một mỗi lần gọi, hết ảnh
      cuối quay lại ảnh đầu (VD Skill "Furioso" của The Black Silence — xem
      data/egos.py, đã bọc `tuple(...)` thay vì để nguyên list).
    - 1 LIST thường -> RANDOM chọn 1 ảnh mỗi lần gọi (dùng cho Skill có nhiều biến
      thể ảnh mà không cần thứ tự cố định, hành vi CŨ giữ nguyên)."""
    ego = get_ego_skill(key)
    val = (ego.get("skill_images") or {}).get(skill_name, "")
    if isinstance(val, tuple):
        if not val:
            return ""
        cycle_key = (key, skill_name)
        idx = _skill_image_cycle_index.get(cycle_key, 0) % len(val)
        _skill_image_cycle_index[cycle_key] = idx + 1
        return val[idx]
    if isinstance(val, list):
        return random.choice(val) if val else ""
    return val


# ---------------------------------------------------------------
# HARDBLOOD — Nội tại tích lũy của Sancho (0 -> 10 -> 20 -> 30).
# KHÁC với EGO Trạng Thái (Manifest/Awaken): không tốn HP để kích hoạt, không có lệnh
# riêng, không giới hạn số lượt tồn tại. Stack tự tăng theo hành động trong trận và tự
# tụt lại nếu ngừng hành động, mở khóa dần bản NÂNG CẤP của các Skill sẵn có (Skill 1-1,
# 2-1...) thay vì thay thế toàn bộ skill_list bằng 1 skill ẩn duy nhất.
# ---------------------------------------------------------------
HARDBLOOD_MAX = 30
HARDBLOOD_TIER2 = 10
HARDBLOOD_TIER3 = 20
HARDBLOOD_GAIN_PER_ACTION = 5
HARDBLOOD_DECAY_PER_TURN = 3


def get_hardblood_config(key: str) -> dict:
    """Trả về dict cấu hình Hardblood (nếu Identity này sở hữu cơ chế Hardblood), rỗng nếu không."""
    return get_ego_skill(key).get("hardblood") or {}


def has_hardblood(key: str) -> bool:
    """True nếu Identity gắn với key này sở hữu cơ chế Hardblood (VD: Sancho)."""
    return bool(get_hardblood_config(key))


def get_hardblood_stage(stack: int) -> int:
    """Trả về bậc Hardblood hiện tại: 1 (0-9), 2 (10-19), 3 (20-30)."""
    if stack >= HARDBLOOD_TIER3: return 3
    if stack >= HARDBLOOD_TIER2: return 2
    return 1


def gain_hardblood(player: dict, key: str) -> int:
    """Cộng Hardblood cho player mỗi khi ra đòn (attack/clash/skill/focus/ego). Đánh dấu
    'đã hành động lượt này' để tránh bị trừ (decay) ở cuối lượt. Trả về lượng Hardblood
    hiện có sau khi cộng (0 nếu Identity không sở hữu cơ chế này)."""
    hb = get_hardblood_config(key)
    if not hb:
        return 0
    gain = hb.get("gain_per_action", HARDBLOOD_GAIN_PER_ACTION)
    max_stack = hb.get("max_stack", HARDBLOOD_MAX)
    player["hardblood"] = min(max_stack, player.get("hardblood", 0) + gain)
    player["_hardblood_acted"] = True
    return player["hardblood"]


def decay_hardblood(player: dict, key: str) -> None:
    """Gọi ở cuối mỗi lượt: nếu Sancho KHÔNG ra đòn tấn công nào trong lượt vừa rồi, Hardblood
    tự tụt xuống (không tụt dưới 0). Nếu có ra đòn, chỉ xoá cờ đánh dấu để lượt sau tính lại."""
    hb = get_hardblood_config(key)
    if not hb:
        return
    if player.pop("_hardblood_acted", False):
        return
    decay = hb.get("decay_per_turn", HARDBLOOD_DECAY_PER_TURN)
    if player.get("hardblood", 0) > 0:
        player["hardblood"] = max(0, player["hardblood"] - decay)


def get_hardblood_variant(key: str, base_skill_name: str, stack: int) -> dict:
    """Trả về biến thể Hardblood (tên hiển thị/ dmg bonus / ảnh riêng) của 1 Skill gốc nếu
    Stack hiện tại đã đủ ngưỡng Hardblood II trở lên. Trả về {} nếu chưa đủ ngưỡng hoặc
    Identity/Skill này không sở hữu biến thể Hardblood."""
    hb = get_hardblood_config(key)
    variant = (hb.get("variants") or {}).get(base_skill_name) if hb else None
    if not variant:
        return {}
    stage = get_hardblood_stage(stack)
    if stage < 2:
        return {}
    dmg_bonus = variant.get("dmg_bonus_tier3", 0) if stage == 3 else variant.get("dmg_bonus_tier2", 0)
    return {
        "name": variant.get("name", base_skill_name),
        "dmg_bonus": dmg_bonus,
        "image_url": variant.get("image_url", ""),
        "stage": stage,
    }


def get_hardblood_skills_text(key: str, stack: int, base_skills_text: str) -> str:
    """Chuỗi mô tả Skill hiện tại theo Stack Hardblood — dùng cho embed /id. Nếu Stack đã đủ
    ngưỡng Bậc 2/3, thay tên Skill gốc bằng tên biến thể + cộng thêm dmg tương ứng. Fallback về
    text gốc nếu Identity không sở hữu Hardblood hoặc Stack chưa đủ Bậc 2."""
    hb = get_hardblood_config(key)
    if not hb:
        return base_skills_text
    stage = get_hardblood_stage(stack)
    if stage < 2:
        return base_skills_text

    lines = []
    for match in SKILL_PATTERN.finditer(base_skills_text):
        name, dice, dmg_min, dmg_max, cooldown = match.groups()
        variant = get_hardblood_variant(key, name.strip(), stack)
        if variant:
            new_min = int(dmg_min) + variant["dmg_bonus"]
            new_max = int(dmg_max) + variant["dmg_bonus"]
            lines.append(
                f"**{variant['name']}:** {dice} Dice, {new_min}-{new_max} DMG, {cooldown} CD "
                f"(+{variant['dmg_bonus']} nhờ Hardblood Bậc {stage})"
            )
        else:
            lines.append(f"**{name.strip()}:** {dice} Dice, {dmg_min}-{dmg_max} DMG, {cooldown} CD")
    return "\n".join(lines) if lines else base_skills_text


# ---------------------------------------------------------------
# POISE — buff NỘI TẠI tích lũy dùng CHUNG cho BẤT KỲ Identity nào khai báo 1 dict
# "poise" trong data/egos.py::EGO_DB[key] (xem get_poise_config() bên dưới) — KHÔNG
# hard-code riêng cho 1 id nào trong code, Shi Faust hiện là id DUY NHẤT sở hữu nhưng
# thêm 1 id Poise mới CHỈ cần khai báo thêm 1 dict "poise" ở egos.py, không cần sửa gì
# ở module này hay core/battle.py/core/dungeon_battle.py.
#
# ⚙️ THIẾT KẾ MỚI — "Tích Stack Nổ Crit" (thay bản cũ "mỗi Stack cộng dmg phẳng"):
# mô phỏng tinh thần Poise Count gốc Limbus Company (ép roll về giá trị cao, giống hệt
# cách Shin (心) ép roll MAX — xem core/status_effects.py::roll_with_shin()), nhưng
# random thay vì chắc chắn 100%, để vẫn còn yếu tố "ăn may/xui" người chơi trông đợi:
#   1. Mỗi đòn Attack/Skill/Focus -> tích thêm Stack Poise (trần max_stack), TRỪ khi
#      cfg["requires_ranged_form"]=True (VD Shi Faust — chỉ tích khi đang Dạng Tầm Xa)
#      mà player hiện không ở Tầm Xa. Stack đã tích được KHÔNG mất khi đổi form, chỉ
#      decay_poise_turn_end() mới làm giảm.
#   2. TRƯỚC khi roll dmg 1 đòn Attack/Skill/Focư, gọi roll_poise_crit(): % cơ hội "Nổ"
#      (crit) = Stack HIỆN CÓ (trước đòn này) × crit_chance_per_stack, kẹp trần
#      crit_chance_cap (mặc định 80% — KHÔNG BAO GIỜ chắc chắn 100%, luôn còn đất cho
#      unluck). Nổ thành công -> nhân dmg đòn đó lên crit_dmg_multiplier (mặc định
#      x1.8) VÀ reset Stack về 0 ngay lập tức ("tích lại từ đầu"). Nổ thất bại -> dmg
#      giữ nguyên, Stack GIỮ NGUYÊN (không mất), tiếp tục tích ở đòn kế tiếp.
#   3. `/ego` (Tuyệt Kỹ) GIỮ NGUYÊN cơ chế cũ, KHÔNG đụng tới: XẢ HẾT Stack Poise đang
#      có thành 1 khoản dmg LỚN, CHẮC CHẮN cộng thêm cho Tuyệt Kỹ (không phải roll may
#      rủi như đòn thường) — khớp đúng mô tả "xuyên thấu đối phương bằng toàn bộ Poise
#      tích lũy" (xem data/egos.py), rồi reset Stack về 0.
# ---------------------------------------------------------------
POISE_MAX = 10
POISE_GAIN_PER_ACTION = 1
POISE_EGO_DMG_BONUS_PER_STACK = 10
POISE_DECAY_PER_TURN = 1
POISE_CRIT_CHANCE_PER_STACK = 0.08   # +8%/Stack
POISE_CRIT_CHANCE_CAP = 0.8          # trần 80% — không bao giờ chắc nổ 100%.
POISE_CRIT_DMG_MULTIPLIER = 1.8


def get_poise_config(key: str) -> dict:
    """Trả về dict cấu hình Poise của Identity `key` (rỗng nếu Identity KHÔNG khai báo
    "poise" trong data/egos.py::EGO_DB — nghĩa là không sở hữu buff này). Đây là NGUỒN
    DUY NHẤT quyết định 1 id có phải "id sở hữu đặc tính Poise" hay không — mọi hàm
    khác trong file này đều tra qua đây trước khi làm gì, nên Poise LUÔN chỉ có tác
    dụng đúng những Identity đã khai báo, không rò rỉ sang id khác."""
    return get_ego_skill(key).get("poise") or {}


def has_poise(key: str) -> bool:
    """True nếu Identity gắn với key này sở hữu buff Poise (khai báo "poise" ở
    data/egos.py::EGO_DB[key]) — hiện chỉ Shi Faust, nhưng hàm này KHÔNG biết/không
    quan tâm đó là id nào, chỉ tra data."""
    return bool(get_poise_config(key))


def get_poise_max_stack(key: str) -> int:
    """Trần Stack Poise CỦA ĐÚNG Identity `key` (theo cfg["max_stack"], mặc định
    POISE_MAX) — dùng để hiển thị đúng "x/N" ở /result thay vì hard-code "10", vì mỗi
    id Poise sau này có thể khai báo max_stack khác nhau. Trả về POISE_MAX nếu Identity
    không sở hữu Poise (không nên gọi trong trường hợp đó, nhưng an toàn không lỗi)."""
    cfg = get_poise_config(key)
    return cfg.get("max_stack", POISE_MAX)


def _poise_gate_ranged(cfg: dict, player: dict) -> bool:
    """True nếu Poise của `cfg` được phép hoạt động với `player` NGAY LÚC NÀY — chỉ
    False khi cfg yêu cầu Dạng Tầm Xa (requires_ranged_form=True, VD Shi Faust) mà
    player hiện không ở Tầm Xa. Id Poise KHÔNG gắn điều kiện Tầm Xa (không đặt cờ này)
    thì luôn qua được, hoạt động y hệt mọi hành động Attack/Skill/Focus bình thường."""
    if not cfg.get("requires_ranged_form"):
        return True
    return bool(player.get("ranged_form"))


def gain_poise(player: dict, key: str, skill_name: str | None = None,
                hits: list[bool] | None = None) -> int:
    """Cộng Poise cho player mỗi khi ra đòn Attack/Skill/Focus — KHÔNG cộng nếu
    Identity không sở hữu Poise, hoặc cfg yêu cầu Dạng Tầm Xa mà player hiện không ở
    Tầm Xa (xem _poise_gate_ranged()). Stack đã tích được KHÔNG bị xoá khi đổi
    form/điều kiện không còn thoả — chỉ decay_poise_turn_end() mới làm giảm. Trả về
    lượng Poise hiện có sau khi cộng.

    🎯 THEO COIN THẬT SỰ TRÚNG (mới) — nếu cfg có "gain_per_coin_by_skill" khai báo
    ĐÚNG `skill_name` (VD Ryōshū Blade -> "Tripleslash": [1, 2, 2], số thật từng Coin
    game gốc: Coin 1 [On Hit] +1 Poise, Coin 2 [On Hit] +2 Poise, Coin 3 [On Hit] +2
    Poise — verified limbusdeck.com) VÀ `hits` (list[bool] từ
    core/coin_types.py::roll_coin_hits(), đúng danh sách Coin nào Trúng/Trượt của LẦN
    ROLL DMG VỪA RỒI — nơi gọi PHẢI giữ lại đúng list này, không tự roll lại) được
    truyền vào, gain = TỔNG per-coin value của MỌI Coin THẬT SỰ TRÚNG (Coin Trượt
    không cộng gì) — KHÔNG còn cộng phẳng 1 khoản mỗi lần dùng bất kể trúng/trượt bao
    nhiêu Coin như trước. `hits` dài hơn per-coin list (số Dice thực tế roll nhiều hơn
    bảng đã khai — VD Skill "Learn" của id khác copy dice địch) -> phần dư KHÔNG cộng
    thêm (an toàn, không index lỗi).

    Skill/hành động KHÔNG có mặt trong "gain_per_coin_by_skill" (VD Attack/Focus/EGO,
    hoặc Skill khác của CHÍNH id đó chưa có số liệu Coin thật xác nhận) -> fallback về
    hành vi CŨ: cộng phẳng "gain_per_action" (mặc định POISE_GAIN_PER_ACTION) 1 lần bất
    kể trúng/trượt bao nhiêu Coin — giữ nguyên tương thích ngược cho MỌI id Poise khác
    (Shi Faust) và MỌI hành động chưa có data per-coin.

    👁️ Shin (心) - Poise Potency: nếu `player` đang Shin active, cộng thêm
    +SHIN_POISE_GAIN_BONUS (mặc định 1, khớp thật "tăng Poise Potency" của Ryōshū —
    gain_per_action mặc định 1 -> 2 khi Shin) vào lượng Stack nhận được lần này —
    ÁP DỤNG CHO CẢ 2 nhánh (per-coin lẫn fallback phẳng), cộng thêm 1 LẦN DUY NHẤT cho
    cả đòn (không nhân theo số Coin trúng). KHÔNG đổi `max_stack` (trần Stack) để
    get_poise_max_stack() (dùng hiển thị "x/N" ở /result) vẫn đúng, tránh hiện số Stack
    vượt quá trần hiển thị."""
    cfg = get_poise_config(key)
    if not cfg or not _poise_gate_ranged(cfg, player):
        return player.get("poise", 0)

    per_coin = (cfg.get("gain_per_coin_by_skill") or {}).get(skill_name) if skill_name else None
    if per_coin and hits is not None:
        gain = sum(per_coin[i] for i, hit in enumerate(hits) if hit and i < len(per_coin))
    else:
        gain = cfg.get("gain_per_action", POISE_GAIN_PER_ACTION)

    if is_shin_active(ensure_status(player)):
        gain += SHIN_POISE_GAIN_BONUS
    max_stack = cfg.get("max_stack", POISE_MAX)
    player["poise"] = min(max_stack, player.get("poise", 0) + gain)
    return player["poise"]


def roll_poise_crit(player: dict, key: str, dmg: int) -> tuple[int, bool]:
    """Roll "Nổ" (crit) cho 1 đòn Attack/Skill/Focus dựa trên Stack Poise HIỆN CÓ
    (TRƯỚC khi cộng Stack của chính đòn này — gọi hàm này TRƯỚC gain_poise()) — xem
    thiết kế đầy đủ ở docstring khối POISE phía trên. Trả về (dmg_mới, đã_nổ:bool):
        - Identity không sở hữu Poise, cfg yêu cầu Tầm Xa mà không ở Tầm Xa, hoặc Stack
          hiện đang = 0 -> (dmg, False), không đổi gì.
        - Roll KHÔNG trúng (unluck) -> (dmg, False), Stack GIỮ NGUYÊN (không mất, xem
          gain_poise() gọi ngay sau ở nơi gọi).
        - Roll TRÚNG (luck) -> (dmg × crit_dmg_multiplier, True), Stack reset về 0
          ngay lập tức ("nổ xong tích lại từ đầu").

    👁️ Shin (心): nếu `player` đang Shin active (core/status_effects.py::is_shin_active),
    cộng thêm +SHIN_CRIT_DMG_BONUS (10%, khớp thật "Shin - Dihui Star" của Ryōshū) vào
    multiplier crit TRƯỚC khi nhân — chỉ có tác dụng ở NHÁNH ROLL TRÚNG (Shin không tự
    tạo crit, chỉ tăng dmg của crit đã roll trúng, đúng tinh thần "+10% dmg Crit" chứ
    không phải "+10% tỉ lệ Crit").

    🕸️ Crit DMG Up (core/status_effects.py, mục 16 — House of Spiders, VD Sinclair):
    nếu `player` đang có stack "crit_dmg_up" (gain_crit_dmg_up(), cấp qua
    house_of_spiders.py::apply_hos_ally_death() type="poise_dmg_up"), cộng thêm ĐÚNG lúc
    Nổ (multiplier crit ĐÃ roll trúng) qua consume_crit_dmg_up() — CÙNG NHÁNH với Shin ở
    trên, KHÔNG tự trừ stack (buff thường trực, xem docstring consume_crit_dmg_up()).
    An toàn 100% cho MỌI Identity Poise khác (Shi Faust) không có stack này — mặc định 0,
    consume_crit_dmg_up() trả nguyên multiplier không đổi."""
    cfg = get_poise_config(key)
    if not cfg or not _poise_gate_ranged(cfg, player):
        return dmg, False
    stack = player.get("poise", 0)
    if stack <= 0:
        return dmg, False
    chance_per_stack = cfg.get("crit_chance_per_stack", POISE_CRIT_CHANCE_PER_STACK)
    cap = cfg.get("crit_chance_cap", POISE_CRIT_CHANCE_CAP)
    chance = min(cap, stack * chance_per_stack)
    if random.random() >= chance:
        return dmg, False
    multiplier = cfg.get("crit_dmg_multiplier", POISE_CRIT_DMG_MULTIPLIER)
    if is_shin_active(ensure_status(player)):
        multiplier += SHIN_CRIT_DMG_BONUS
    multiplier = consume_crit_dmg_up(ensure_status(player), multiplier)
    player["poise"] = 0
    return int(round(dmg * multiplier)), True


def consume_poise_for_ego(player: dict, key: str) -> int:
    """XẢ HẾT toàn bộ Poise đang có thành 1 khoản dmg LỚN, CHẮC CHẮN (không phải roll
    may rủi như roll_poise_crit()) cho Tuyệt Kỹ (`/ego`), rồi reset Poise về 0 — KHÔNG
    đụng tới thiết kế crit-stack ở trên, giữ NGUYÊN hành vi cũ, dùng được bất kể lúc
    dùng EGO player đang ở Tầm Xa hay đã đổi về Cận Chiến (Poise đã tích được vẫn xả
    trọn dù cfg có requires_ranged_form). Trả về khoản dmg bonus đó (0 nếu Identity
    không sở hữu Poise hoặc Poise hiện đang = 0)."""
    cfg = get_poise_config(key)
    if not cfg:
        return 0
    stack = player.get("poise", 0)
    if stack <= 0:
        return 0
    per_stack = cfg.get("ego_dmg_bonus_per_stack", POISE_EGO_DMG_BONUS_PER_STACK)
    player["poise"] = 0
    return stack * per_stack


def decay_poise_turn_end(player: dict, key: str) -> None:
    """Gọi ở CUỐI MỖI LƯỢT: Poise tự giảm (mặc định 1, hoặc theo decay_per_turn cấu
    hình) DÙ CÓ hành động ở lượt đó hay không — khớp đúng cơ chế "Poise Count giảm mỗi
    Turn End bất kể" của Limbus Company gốc, KHÁC Hardblood (chỉ giảm khi KHÔNG hành
    động). Không giảm dưới 0, không làm gì nếu Identity không sở hữu Poise."""
    cfg = get_poise_config(key)
    if not cfg or player.get("poise", 0) <= 0:
        return
    decay = cfg.get("decay_per_turn", POISE_DECAY_PER_TURN)
    player["poise"] = max(0, player["poise"] - decay)


# ---------------------------------------------------------------
# ENTANGLEMENT (羅生, giản lược) — buff NỘI TẠI thứ 2 dùng CHUNG cho BẤT KỲ Identity
# nào khai báo 1 dict "entanglement" trong data/egos.py::EGO_DB[key] (hiện chỉ "ryoshu
# blade") — cùng tinh thần "cờ cấu hình đọc thẳng từ EGO_DB[key]" như POISE ở trên,
# KHÔNG hard-code riêng theo id trong module này.
#
# Giản lược so với game gốc (Blade of the House of Spiders Ryōshū thật): BỎ phần "cap
# tăng theo số đồng đội House of Spiders trên sân" (bot không có hệ Trait/multi-Identity
# per user) — chỉ còn 2 nguồn tăng, đơn giản hoá còn:
#   1. gain_entanglement()      — cộng thủ công (VD: mỗi lần ra đòn trúng đích, gọi
#      giống gain_poise() ở battle.py/dungeon_battle.py — XEM GHI CHÚ Ở CUỐI KHỐI NÀY,
#      CHƯA được wire vào 2 file đó, cần thêm lời gọi tương tự các dòng gain_poise()).
#   2. raise_entanglement_cap() — nới TRẦN (không phải cộng thẳng stack) khi thi triển
#      đúng Skill cuối "Rend Space - String Connection" — nơi gọi (battle.py/
#      dungeon_battle.py, nhánh xử lý theo skill_name) tự quyết định khi nào gọi.
# entanglement_dmg_bonus() trả hệ số NHÂN dmg — nơi gọi tự nhân vào dmg cuối cùng,
# giống cách entangled_life_dmg_multiplier() bên dưới được dùng.
# ---------------------------------------------------------------
def get_entanglement_config(key: str) -> dict:
    return get_ego_skill(key).get("entanglement") or {}


def has_entanglement(key: str) -> bool:
    return bool(get_entanglement_config(key))


def gain_entanglement(player: dict, key: str, amount: int = 1) -> int:
    """Cộng Entanglement (trần theo player["entanglement_cap"], mặc định
    cfg["base_cap"]) — KHÔNG làm gì nếu Identity không sở hữu Entanglement. Trả về
    stack mới."""
    cfg = get_entanglement_config(key)
    if not cfg:
        return player.get("entanglement", 0)
    cap = player.get("entanglement_cap", cfg.get("base_cap", 4))
    player["entanglement"] = min(cap, player.get("entanglement", 0) + amount)
    return player["entanglement"]


def raise_entanglement_cap(player: dict, key: str, amount: int = 1) -> int:
    """Nâng TRẦN Entanglement (dùng khi thi triển Skill cuối "Rend Space - String
    Connection") — trần của TRẦN là cfg["max_cap"] (mặc định 9). Trả về trần mới."""
    cfg = get_entanglement_config(key)
    if not cfg:
        return player.get("entanglement_cap", 4)
    max_cap = cfg.get("max_cap", 9)
    base_cap = cfg.get("base_cap", 4)
    player["entanglement_cap"] = min(max_cap, player.get("entanglement_cap", base_cap) + amount)
    return player["entanglement_cap"]


def entanglement_dmg_bonus(player: dict, key: str) -> float:
    """Hệ số nhân dmg thêm theo Entanglement hiện có — mặc định +5%/stack
    (cfg["dmg_percent_per_stack"]). Trả về 1.0 (trung tính) nếu Identity không sở hữu
    Entanglement."""
    cfg = get_entanglement_config(key)
    if not cfg:
        return 1.0
    per_stack = cfg.get("dmg_percent_per_stack", 0.05)
    return 1.0 + player.get("entanglement", 0) * per_stack


# ---------------------------------------------------------------
# BLADETRAIL [AFTERIMAGE] — debuff GẮN LÊN MỤC TIÊU (không phải buff cho bản thân
# người dùng) — +1% dmg Slash mục tiêu NHẬN VÀO cho mỗi 10 stack, trần 100 stack
# (=+10% dmg Slash). Lưu trong status[[status]]["bladetrail"] của mục tiêu (dict trả
# về từ core/status_effects.py::ensure_status()) — dùng chung được cho bất kỳ Identity
# nào áp được debuff này lên đối thủ, không giới hạn riêng 1 id.
#
# ✅ ĐÃ WIRE — 2 NGUỒN cộng dồn (không loại trừ nhau), cả 2 đều ở battle.py/
# dungeon_battle.py, khối "🕸️ RYŌSHŪ":
#   1. Skill "Tripleslash" trúng đích -> +10 stack thẳng (roll_skill()) — cơ chế Skill
#      gốc của id này.
#   2. Poise Crit "Nổ" khi dùng Đánh Thường (roll_attack(), poise_crit=True) -> +1
#      stack (vế 2 của Afterimage Reverberation, khớp wiki "On Crit using Base Attack
#      Skills, inflict 1 Bladetrail [Afterimage]" — xem get_afterimage_reverberation_
#      multiplier() bên dưới để biết vế 1 của cùng passive này).
# get_bladetrail_dmg_multiplier() nhân thẳng vào dmg mục tiêu nhận (battle.py, nhánh
# Block/nhận dmg; dungeon_battle.py, nhánh tính dmg lên Quái) — cơ chế hoạt động đầy đủ,
# không cần sửa gì thêm.
# ---------------------------------------------------------------
BLADETRAIL_MAX_STACK = 100
BLADETRAIL_DMG_PERCENT_PER_10_STACK = 0.01


def inflict_bladetrail(target_status: dict, amount: int) -> int:
    stack = min(BLADETRAIL_MAX_STACK, target_status.get("bladetrail", 0) + amount)
    target_status["bladetrail"] = stack
    return stack


def get_bladetrail_dmg_multiplier(target_status: dict) -> float:
    stack = target_status.get("bladetrail", 0)
    return 1.0 + (stack // 10) * BLADETRAIL_DMG_PERCENT_PER_10_STACK


# ---------------------------------------------------------------
# 🗡️ DIHUI STAR'S BLADE (Thanh Kiếm Sao Dihui, DSB) — ⚠️ KHÁC Bladetrail [Afterimage]
# ở trên: Bladetrail là debuff GẮN LÊN MỤC TIÊU (đối thủ/Quái); DSB là tài nguyên tích
# luỹ TRÊN CHÍNH Ryōshū (caster) — theo wiki là TỔNG CỘNG DỒN số lượng Bladetrail
# [Afterimage] mà đơn vị này đã GÂY RA (bất kể gây lên ai, target chết/đổi Tầng không
# làm mất), trần 70 (BLADETRAIL trần 100 — 2 con số ĐỘC LẬP, không liên quan nhau), mỗi
# LƯỢT cộng dồn tối đa 25 (không phải cộng cứng +25/lượt — CHỈ cộng đúng số Bladetrail
# THẬT SỰ vừa gây ra trong lượt đó, kẹp trần 25 nếu 1 lượt gây được nhiều hơn 25 — giống
# tinh thần trần Poise "tăng theo hành động thật, có trần/lượt" chứ không phải auto-tick).
#
# Lưu ở player["ryoshu_dsb_stacks"] (KHÔNG phải target_status["bladetrail"] — 2 nguồn
# TỪNG bị code cũ nhầm gộp làm 1, xem lịch sử sửa ở battle.py/dungeon_battle.py). Nguồn
# cộng (2 nơi, ĐỘC LẬP, cộng dồn không loại trừ nhau, mirror ĐÚNG 2 nguồn Bladetrail):
#   1. Skill "Tripleslash" trúng đích -> +10 (đồng thời +10 Bladetrail lên mục tiêu).
#   2. Poise Crit "Nổ" ở Đánh Thường -> +1 (đồng thời +1 Bladetrail lên mục tiêu).
#
# player["ryoshu_dsb_turn_gain"] theo dõi đã cộng bao nhiêu TRONG LƯỢT HIỆN TẠI — PHẢI
# reset_dsb_turn_gain() ở cuối mỗi lượt (battle.py/dungeon_battle.py::reset_actions(),
# cùng chỗ gọi decay_poise_turn_end()) để lượt kế tiếp lại được cộng tới trần 25 mới,
# KHÔNG đụng tới player["ryoshu_dsb_stacks"] (chỉ reset bộ đếm "trong lượt", KHÔNG bao
# giờ trừ/reset tổng Stack — DSB vĩnh viễn không mất tới hết trận).
#
# Ngưỡng kích hoạt (xem RYOSHU_DIHUI_TRIGGER_THRESHOLD bên dưới) CHỈ xảy ra 1 LẦN: đạt
# đủ 50 -> set player["ryoshu_dihui_awakened"] = True (cờ vĩnh viễn), TỪ ĐÓ VỀ SAU auto-
# trigger cuối mỗi lượt chỉ cần tra cờ này, KHÔNG cần đủ 50 nữa (trần 70/lượt tối đa 25
# khiến DSB gần như không tụt xuống dưới 50 sau khi đã đạt, nhưng cờ awakened mới là
# điều kiện thật, không phụ thuộc mức Stack còn lại) — xem
# battle.py/dungeon_battle.py::_maybe_ryoshu_dihui_auto_trigger().
# ---------------------------------------------------------------
RYOSHU_DSB_MAX = 70
RYOSHU_DSB_PER_TURN_CAP = 25


def gain_dsb(player: dict, amount: int) -> int:
    """Cộng DSB cho CHÍNH `player` (Ryōshū), kẹp trần RYOSHU_DSB_MAX (70) VÀ trần cộng
    dồn trong lượt hiện tại RYOSHU_DSB_PER_TURN_CAP (25, theo dõi qua
    player["ryoshu_dsb_turn_gain"]) — gọi kèm NGAY sau mỗi lần inflict_bladetrail() do
    CHÍNH Ryōshū gây ra (Tripleslash amount=10, Poise Crit amount=1), TRUYỀN `player`
    (caster), KHÔNG PHẢI target_status của đối thủ. Trả về DSB hiện có sau khi cộng."""
    if amount <= 0:
        return player.get("ryoshu_dsb_stacks", 0)
    turn_gain = player.get("ryoshu_dsb_turn_gain", 0)
    room_left_this_turn = max(0, RYOSHU_DSB_PER_TURN_CAP - turn_gain)
    actual = min(amount, room_left_this_turn)
    if actual <= 0:
        return player.get("ryoshu_dsb_stacks", 0)
    player["ryoshu_dsb_turn_gain"] = turn_gain + actual
    player["ryoshu_dsb_stacks"] = min(RYOSHU_DSB_MAX, player.get("ryoshu_dsb_stacks", 0) + actual)
    return player["ryoshu_dsb_stacks"]


def reset_dsb_turn_gain(player: dict) -> None:
    """Gọi ở CUỐI MỖI LƯỢT (cùng chỗ decay_poise_turn_end()) — reset ĐÚNG bộ đếm
    "đã cộng bao nhiêu DSB trong lượt vừa rồi" về 0, để lượt kế tiếp lại được cộng tới
    trần 25 mới. KHÔNG đụng tới player["ryoshu_dsb_stacks"] (tổng Stack thật, vĩnh viễn
    không mất tới hết trận) — an toàn gọi cho MỌI player kể cả không phải Ryōshū (chỉ
    set 1 key dict rẻ tiền, không có tác dụng phụ)."""
    player["ryoshu_dsb_turn_gain"] = 0


# ---------------------------------------------------------------
# PHANTOM TRACE (giản lược) — cờ đơn giản trên mục tiêu, +5% dmg nhận từ Base Attack
# Skill của người dùng. Giản lược so với thật: BỎ phần "auto dùng Inevitable
# Termination trước Skill chính" (cần hook auto-chèn-skill không có sẵn trong engine)
# — chỉ giữ phần buff dmg, người chơi tự bấm Skill tương ứng theo ý muốn.
#
# ✅ ĐÃ WIRE — apply_phantom_trace() gọi khi Skill "Inevitable Termination" trúng đích;
# consume_phantom_trace() + nhân PHANTOM_TRACE_DMG_BONUS vào dmg gọi ở nhánh Attack
# thường (battle.py/dungeon_battle.py, khối "🕸️ RYŌSHŪ") — cơ chế hoạt động đầy đủ.
# ---------------------------------------------------------------
PHANTOM_TRACE_DMG_BONUS = 0.05


def apply_phantom_trace(target_status: dict) -> None:
    target_status["phantom_trace"] = True


def consume_phantom_trace(target_status: dict) -> bool:
    """Gọi lúc trúng đòn Base Attack — trả về True nếu mục tiêu ĐANG có Phantom Trace
    (để cộng dmg TRƯỚC khi gọi hàm này), rồi xoá cờ."""
    had = target_status.get("phantom_trace", False)
    target_status["phantom_trace"] = False
    return had


# ---------------------------------------------------------------
# AFTERIMAGE REVERBERATION — passive thật có 2 VẾ theo wiki:
#   VẾ 1 (hàm dưới đây): +1% dmg Crit cho mỗi điểm Poise DƯ quá "reverberation_threshold"
#   (mặc định 20), trần "reverberation_bonus_cap" (mặc định 10%). Đọc field từ CHÍNH
#   get_poise_config() (không thêm dict con mới trong egos.py) — chỉ có tác dụng khi
#   roll_poise_crit() ĐÃ nổ Crit (dmg thật tăng thêm).
#   VẾ 2: "On Crit using Base Attack Skills, inflict 1 Bladetrail [Afterimage]" — xem
#   inflict_bladetrail() ở khối BLADETRAIL phía trên, wire riêng trong roll_attack()
#   (không phải ở hàm này) vì cần biết mục tiêu để gắn debuff lên, khác với hàm dưới
#   đây chỉ trả về 1 hệ số nhân thuần.
#
# ✅ ĐÃ WIRE ĐỦ CẢ 2 VẾ — VẾ 1: mọi nơi gọi roll_poise_crit() ở battle.py/
# dungeon_battle.py (Attack, Focus, Skill) đều nhân thêm hệ số này vào dmg ngay khi
# poise_crit=True. VẾ 2: roll_attack() ở cả 2 file gọi inflict_bladetrail(..., amount=1)
# khi poise_crit=True (xem khối "🕸️ RYŌSHŪ" trong roll_attack() của cả 2 file).
# ---------------------------------------------------------------
def get_afterimage_reverberation_multiplier(player: dict, key: str) -> float:
    cfg = get_poise_config(key)
    if not cfg or "reverberation_threshold" not in cfg:
        return 1.0
    threshold = cfg.get("reverberation_threshold", 20)
    surplus = max(0, player.get("poise", 0) - threshold)
    per_point = cfg.get("reverberation_bonus_per_point", 0.01)
    cap = cfg.get("reverberation_bonus_cap", 0.10)
    return 1.0 + min(cap, surplus * per_point)


# ---------------------------------------------------------------
# POISE OVERFLOW (dùng cho Skill Ăn Mòn "Great Trichiliocosm") — tiêu tối đa N Poise
# dư quá threshold, mỗi điểm hồi HP% + cộng dmg%. Đọc field "corrosion_poise_overflow"
# từ get_corrosion_skill(key) (dict trả về của hàm CÓ SẴN core/models.py — không tạo
# hàm tra cứu mới, chỉ đọc thêm 1 key). Trả về (consumed, heal_amount, dmg_multiplier).
#
# ✅ ĐÃ WIRE — gọi ở nhánh Skill Ăn Mòn "Great Trichiliocosm (Ăn Mòn)" của "ryoshu
# blade" (battle.py/dungeon_battle.py, khối "🕸️ RYŌSHŪ"), cộng heal_amount vào HP và
# nhân dmg_multiplier vào dmg Skill Ăn Mòn.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# ENTANGLED LIFE [羅生] — XÁC NHẬN QUA WIKI THẬT (limbusdeck.com/eldritchtools.com/
# egos/20409, EGO "Great Trichiliocosm"): "[Attack End] Gain 33 Entangled Life" mỗi
# lần dùng EGO (CẢ Thức Tỉnh lẫn Ăn Mòn), rồi lần dùng EGO KẾ TIẾP "[Coin Start]
# Consume ALL Entangled Life, +1% dmg / 5 stack tiêu (thật: max 198% Thức Tỉnh / 248%
# Ăn Mòn, nhân đôi nếu đánh đúng 1 mục tiêu)".
#
# ⚠️ Đây là mục "Entangled Life" mà ryoshu_hos_full_patch_v6.py từng đánh dấu ✅ "Làm
# được" — nhưng thực tế CHƯA TỪNG được viết vào core/models.py (đã kiểm tra lại, hàm
# không tồn tại) lẫn CHƯA từng được gọi ở battle.py/dungeon_battle.py. Bản này viết
# lại từ đầu bằng SỐ THẬT lấy từ wiki (33 stack/lần, không phải con số "33 stack=1%,
# trần 10%" suy đoán ở v6 — số đó không khớp bất kỳ nguồn nào).
#
# GIẢN LƯỢC so với thật: bot không có khái niệm per-Coin/số-mục-tiêu-thật của 1 EGO
# (EGO trong bot là 1 cục dmg phẳng), nên BỎ nhân đôi khi đánh 1 mục tiêu. Trần
# "dmg_bonus_cap" (mặc định 0.30 = 30%, xem EGO_DB["ryoshu blade"]["entangled_life"])
# CỐ Ý thấp hơn NHIỀU so với trần thật 198%/248% — trần thật chỉ đạt được sau HÀNG
# CHỤC lần dùng EGO trong 1 trận dài của game gốc; /ego trong bot hồi chiêu 2 lượt và
# hiếm khi dùng quá 4-5 lần/trận PvP/Dungeon, nên giữ nguyên trần thật sẽ VĨNH VIỄN
# không đạt tới — vô nghĩa. 30% là mức có ý nghĩa thực tế trong độ dài trận của bot.
# ---------------------------------------------------------------
def get_entangled_life_config(key: str) -> dict:
    return get_ego_skill(key).get("entangled_life") or {}


def has_entangled_life(key: str) -> bool:
    return bool(get_entangled_life_config(key))


def gain_entangled_life(player: dict, key: str) -> int:
    """Gọi SAU MỖI lần dùng /ego (Thức Tỉnh LẪN Ăn Mòn) — cộng "gain_per_use" (mặc
    định 33, khớp thật "[Attack End] Gain 33 Entangled Life") vào stack, KHÔNG kẹp
    trần lúc TÍCH (trần thật chỉ áp dụng lúc TIÊU, xem consume_entangled_life_multiplier).
    No-op (trả nguyên stack cũ) nếu Identity không sở hữu cơ chế này."""
    cfg = get_entangled_life_config(key)
    if not cfg:
        return player.get("entangled_life", 0)
    player["entangled_life"] = player.get("entangled_life", 0) + cfg.get("gain_per_use", 33)
    return player["entangled_life"]


def consume_entangled_life_multiplier(player: dict, key: str) -> float:
    """Gọi NGAY LÚC roll dmg EGO — TRƯỚC KHI cộng Poise bonus phẳng (Poise cộng SAU,
    không bị nhân — xem roll_ego() ở battle.py/dungeon_battle.py) — TIÊU SẠCH stack
    đang có (khớp thật "Consume all Entangled Life"), trả hệ số nhân dmg tương ứng
    (kẹp "dmg_bonus_cap"). Trả 1.0 (không đổi gì) nếu chưa có stack nào (lần đầu dùng
    EGO trong trận) hoặc Identity không sở hữu cơ chế này."""
    cfg = get_entangled_life_config(key)
    if not cfg:
        return 1.0
    stack = player.get("entangled_life", 0)
    if stack <= 0:
        return 1.0
    per_5 = cfg.get("dmg_percent_per_5_stack", 0.01)
    cap = cfg.get("dmg_bonus_cap", 0.30)
    bonus = min(cap, (stack // 5) * per_5)
    player["entangled_life"] = 0
    return 1.0 + bonus


def apply_corrosion_poise_overflow(player: dict, key: str) -> tuple[int, int, float]:
    # ⚠️ FIX: get_corrosion_skill(key) trả về 1 object Skill (dataclass, dựng từ dict
    # thô nhưng CHỈ copy name/dice/dmg_min/dmg_max/cooldown) — KHÔNG mang theo key
    # "corrosion_poise_overflow" gốc, nên gọi corrosion.get(...) trên nó luôn crash
    # (AttributeError: 'Skill' object has no attribute 'get'). Đọc THẲNG dict thô qua
    # get_ego_skill(key)["corrosion_skill"] (đúng nơi khai báo "corrosion_poise_overflow"
    # trong data/egos.py, xem EGO_DB["ryoshu blade"]["corrosion_skill"]) thay vì đi qua
    # get_corrosion_skill() đã bị "lọc mất" field này.
    corrosion = get_ego_skill(key).get("corrosion_skill") or {}
    cfg = corrosion.get("corrosion_poise_overflow")
    if not cfg:
        return 0, 0, 1.0
    threshold = cfg.get("threshold", 20)
    surplus = max(0, player.get("poise", 0) - threshold)
    consumed = min(cfg.get("max_consume", 20), surplus)
    if consumed <= 0:
        return 0, 0, 1.0
    player["poise"] -= consumed
    heal = max(1, int(player["max_hp"] * cfg.get("heal_percent_per_point", 0.01) * consumed))
    player["hp"] = min(player["max_hp"], player["hp"] + heal)
    dmg_multiplier = 1.0 + cfg.get("dmg_percent_per_point", 0.01) * consumed
    return consumed, heal, dmg_multiplier


# ---------------------------------------------------------------
# 🕸️ RYŌSHŪ — TEXT GIẢI THÍCH NỘI TẠI (cho /id + /help)
#
# Toàn bộ 6-7 cơ chế nội tại của Ryōshū (Poise/Afterimage Reverberation/
# Entanglement/String Severance/Entangled Life/Bladetrail/Phantom Trace/Shin vĩnh
# viễn) TỪ TRƯỚC ĐẾN NAY chỉ tồn tại dưới dạng CODE + badge hiện lên KHI stack > 0
# trong combat log — KHÔNG có bất kỳ đoạn text nào ở /id hay /help giải thích những
# cơ chế này LÀ GÌ trước khi người chơi tự mò ra qua vài trận (khác hẳn Hardblood/
# Bloodied Hand, luôn có sẵn 1 đoạn "Nội Tại" ở cả 2 lệnh đó — xem has_hardblood()/
# has_bloodied_hand() và cách cogs/identity.py + cogs/help.py dùng chúng). Cụm hàm
# dưới đây bù đúng chỗ thiếu này, DÙNG CHUNG cho cả /id lẫn /help để không lặp 2
# bản text dễ lệch nhau khi sau này chỉnh số.
# ---------------------------------------------------------------
RYOSHU_BLADE_KEY = "ryoshu blade"

# 🗡️ Ngưỡng DSB (Dihui Star's Blade — player["ryoshu_dsb_stacks"], xem khối "DIHUI
# STAR'S BLADE" phía trên, KHÔNG PHẢI Bladetrail trên đối thủ — 2 thứ khác nhau) để tự
# động kích hoạt Shin, CHỈ 1 LẦN (set player["ryoshu_dihui_awakened"]=True, không reset
# về sau — xem battle.py/dungeon_battle.py::_maybe_ryoshu_dihui_auto_trigger()). ĐỊNH
# NGHĨA DUY NHẤT ở đây, battle.py/dungeon_battle.py import lại hằng số này thay vì
# hardcode riêng, để sửa số 1 chỗ là text /id + /help + logic engine tự khớp nhau.
#
# ⚠️ NÂNG 50 -> 60 (thống nhất kênh dev khi thêm Araya, xem core/araya.py): Araya cấp
# buff "tích DSB nhanh hơn x1.5" NGAY TỪ ĐẦU trận (core/araya.py::ARAYA_DSB_GAIN_MULT)
# — giữ nguyên ngưỡng 50 sẽ khiến Dihui Star's Blade kích hoạt QUÁ dễ/quá sớm so với
# trước khi có Araya, nâng lên 60 để bù lại đúng phần lợi thế mới cấp thêm.
RYOSHU_DIHUI_TRIGGER_THRESHOLD = 60

# ☯️ Saikai [再会] — CHỈ dùng để hiển thị text ở get_ryoshu_passive_text() (đúng %
# RYOSHU_TIANSHA_ALLY_CHANCE=0.5 đã hardcode riêng ở core/battle.py/core/dungeon_battle.py
# cho logic lệch mục tiêu thật — KHÔNG import chéo 2 module đó vào đây để tránh vòng lặp
# import, nên lặp lại đúng con số dưới dạng % thuần hiển thị). Sửa % thật thì sửa
# RYOSHU_TIANSHA_ALLY_CHANCE ở 2 file kia VÀ đổi số này cho khớp.
SAIKAI_TIANSHA_ALLY_CHANCE_DISPLAY = 50


def has_ryoshu_kit(key: str) -> bool:
    """True nếu Identity `key` là Ryōshū (Blade of the House of Spiders) — id DUY
    NHẤT sở hữu trọn bộ cơ chế nội tại mô tả ở get_ryoshu_passive_text(). Bladetrail/
    Phantom Trace/Shin-vĩnh-viễn KHÔNG khai báo qua data/egos.py (hardcode thẳng
    theo id_key ở battle.py/dungeon_battle.py, xem các khối "🕸️ RYŌSHŪ" ở 2 file
    đó), nên hàm này CỐ Ý so trực tiếp `key` thay vì tra config như has_poise()/
    has_entanglement()/has_entangled_life() — chỉ dùng để gate 1 khối TEXT giải
    thích, KHÔNG đụng gì tới logic combat thật (các hàm gain_*/consume_* vẫn tự tra
    config y hệt như cũ)."""
    return key == RYOSHU_BLADE_KEY


def get_ryoshu_passive_text(key: str) -> str:
    """Text giải thích ĐẦY ĐỦ các cơ chế nội tại của Ryōshū — dùng chung cho /id
    (cogs/identity.py) và /help (cogs/help.py). Số liệu Poise/Entanglement/Entangled
    Life lấy ĐỘNG từ get_poise_config()/get_entanglement_config()/
    get_entangled_life_config() (data/egos.py::EGO_DB["ryoshu blade"]) — sửa số ở đó
    thì text này TỰ CẬP NHẬT theo, không cần sửa tay 2 nơi. Bladetrail/Phantom
    Trace/String Severance/Shin dùng đúng hằng số đã hardcode ở core/models.py
    (BLADETRAIL_DMG_PERCENT_PER_10_STACK, PHANTOM_TRACE_DMG_BONUS) và
    core/status_effects.py (SHIN_*) / battle.py, dungeon_battle.py (0.075/stack
    String Severance) — không có config dict riêng để tra động.

    Trả về "" nếu `key` không phải Ryōshū (has_ryoshu_kit() == False) — nơi gọi tự
    bỏ qua, không thêm field/đoạn text rỗng."""
    if not has_ryoshu_kit(key):
        return ""

    poise = get_poise_config(key)
    ent = get_entanglement_config(key)
    elife = get_entangled_life_config(key)

    poise_pct = round(poise.get("crit_chance_per_stack", 0.05) * 100)
    poise_cap_pct = round(poise.get("crit_chance_cap", 0.8) * 100)
    poise_mult = poise.get("crit_dmg_multiplier", 1.8)
    reverb_pct = round(poise.get("reverberation_bonus_per_point", 0.01) * 100)
    reverb_threshold = poise.get("reverberation_threshold", 20)
    reverb_cap_pct = round(poise.get("reverberation_bonus_cap", 0.10) * 100)

    ent_pct = round(ent.get("dmg_percent_per_stack", 0.05) * 100)
    ent_base_cap = ent.get("base_cap", 4)
    ent_max_cap = ent.get("max_cap", 9)
    severance_cap = ent.get("severance_cap", 4)
    severance_pct_per_stack = 7.5  # 0.075/stack — hardcode ở battle.py/dungeon_battle.py,
                                    # không có config riêng để tra động (xem docstring).
    severance_max_pct = round(severance_cap * severance_pct_per_stack)

    elife_gain = elife.get("gain_per_use", 33)
    elife_cap_pct = round(elife.get("dmg_bonus_cap", 0.30) * 100)

    bladetrail_pct = round(BLADETRAIL_DMG_PERCENT_PER_10_STACK * 100)
    phantom_pct = round(PHANTOM_TRACE_DMG_BONUS * 100)
    shin_crit_pct = round(SHIN_CRIT_DMG_BONUS * 100)
    shin_reduction_pct = round(SHIN_DAMAGE_TAKEN_REDUCTION * 100)

    return (
        f"🏹 **Poise** — tích **{poise.get('gain_per_action', 2)}** Stack/hành động "
        f"(trần {poise.get('max_stack', 30)}, tự tụt {poise.get('decay_per_turn', 1)}/"
        f"lượt nếu không ra đòn). Mỗi đòn có **{poise_pct}%×Stack hiện có** cơ hội "
        f"\"Nổ\" (trần {poise_cap_pct}%) — Nổ thành công nhân sát thương đòn đó lên "
        f"**x{poise_mult}**.\n"
        f"🌫️ **Afterimage Reverberation** — Poise dư quá **{reverb_threshold}** cộng "
        f"thêm **{reverb_pct}%** dmg Crit / điểm dư (trần +{reverb_cap_pct}%); Đánh "
        f"Thường Nổ Crit còn tự gắn thêm 1 Bladetrail lên mục tiêu.\n"
        f"🕸️ **Entanglement** — trần khởi điểm **{ent_base_cap}** stack (nới tới "
        f"**{ent_max_cap}** khi trúng Skill *Rend Space - String Connection*), mỗi "
        f"stack +**{ent_pct}%** dmg riêng cho Skill *Rend Space*.\n"
        f"⛓️ **String Severance** — mỗi lần 1 đồng đội tử trận trong trận đấu, cộng 1 "
        f"stack (trần {severance_cap}) — mỗi stack giảm **{severance_pct_per_stack:g}%** "
        f"sát thương BẠN NHẬN VÀO (trần -{severance_max_pct}%).\n"
        f"🩸 **Entangled Life [羅生]** — mỗi lần dùng `/ego` (Thức Tỉnh lẫn Ăn Mòn) "
        f"tích **{elife_gain}** stack; lần `/ego` KẾ TIẾP tự tiêu sạch, cộng thêm dmg "
        f"theo stack đã tiêu (trần +{elife_cap_pct}%).\n"
        f"🌫️ **Bladetrail [Afterimage]** — debuff gắn lên mục tiêu qua Poise Crit "
        f"hoặc Skill *Tripleslash* trúng đích, mỗi 10 stack tăng thêm **{bladetrail_pct}%** "
        f"dmg mục tiêu đó NHẬN vào từ bạn.\n"
        f"👻 **Phantom Trace** — Skill *Inevitable Termination* trúng đích gắn cờ lên "
        f"mục tiêu; đòn Đánh Thường TIẾP THEO nhắm đúng mục tiêu đó cộng thêm "
        f"**{phantom_pct}%** dmg.\n"
        f"🗡️ **Dihui Star's Blade (Thanh Kiếm Sao Dihui)** — tài nguyên RIÊNG tích luỹ "
        f"TRÊN CHÍNH bạn (KHÁC Bladetrail ở trên — không nằm trên đối thủ), cộng dồn "
        f"vĩnh viễn mỗi lần bạn gây Bladetrail (Tripleslash +10, Poise Crit +1), trần "
        f"**{RYOSHU_DSB_MAX}**, tối đa **{RYOSHU_DSB_PER_TURN_CAP}**/lượt, KHÔNG mất khi "
        f"đổi mục tiêu/Tầng. Đủ **{RYOSHU_DIHUI_TRIGGER_THRESHOLD}** lần đầu tiên, CUỐI "
        f"LƯỢT bạn tự động tung MIỄN PHÍ *Rend Space - String Connection* (Unclashable, "
        f"không kích hoạt Block/Counter đối thủ) — Skill này **KHÔNG** tự dùng tay được, "
        f"chỉ kích hoạt theo cách này, và MỘT KHI đã kích hoạt lần đầu sẽ tự bắn LẶP LẠI "
        f"mỗi cuối lượt cho tới hết trận (không cần đủ lại {RYOSHU_DIHUI_TRIGGER_THRESHOLD}, "
        f"không trừ/reset Stack sau mỗi lần bắn).\n"
        f"👁️ **Shin (心)** — nhận VĨNH VIỄN (tới hết trận) NGAY khi Dihui Star's Blade "
        f"tự kích hoạt LẦN ĐẦU ở trên (không phải tự gõ lệnh): luôn roll dmg TỐI ĐA cho "
        f"Attack/Block/Skill, -{shin_reduction_pct}% dmg nhận, +{shin_crit_pct}% dmg Crit, "
        f"+1 Stack Poise/hành động. Đòn kích hoạt còn mở khoá Skill *Rend Space* dùng tay "
        f"được **đúng 1 lượt kế tiếp**, và LẦN ĐẦU TIÊN trong trận sẽ cho bạn **miễn "
        f"nhiễm Stagger vĩnh viễn** (đỡ trượt Skill vẫn nhận dmg gốc, không bị x2/choáng).\n"
        f"☯️ **Saikai [再会]** — mỗi lần bạn chọn `/evade` làm hành động của lượt (DÙ NÉ "
        f"THÀNH CÔNG HAY THẤT BẠI đều tính), Saikai tự động tung MIỄN PHÍ *Slay the Heavens "
        f"- Tiansha* (Unclashable, không kích hoạt Block/Counter đối thủ) vào đối thủ (Dungeon: "
        f"có {SAIKAI_TIANSHA_ALLY_CHANCE_DISPLAY}% cơ hội lệch sang 1 đồng đội The House of "
        f"Spiders SỐNG ngẫu nhiên thay vì mục tiêu). ⚠️ Từ khi "
        f"có Saikai, *Slay the Heavens - Tiansha* KHÔNG CÒN dùng tay được qua `/skill` nữa — "
        f"chỉ kích hoạt được duy nhất qua con đường này."
    )


BLOODIED_HAND_RUPTURE_BLEED_GAIN = 2  # Quy đổi "1 Rupture + 1 Bleed" gốc thành +2 Chảy Máu (Bleed)


# ---------------------------------------------------------------
# BLOODIED HAND (Ngưỡng Máu / "Bloodied Hand") — cơ chế biến đổi giai đoạn của Priest.
# KHÁC với Hardblood của Sancho: Hardblood tích lũy theo HÀNH ĐỘNG trong trận, còn Bloodied
# Hand chuyển giai đoạn dựa vào % MÁU (HP) HIỆN TẠI còn lại — càng mất máu, "bàn tay nhuốm máu"
# càng thức thức tỉnh mạnh hơn. Tự động ĐẢO NGƯỢC giai đoạn nếu hồi máu lên lại ngưỡng cao hơn
# (không khoá vĩnh viễn như cơ chế Ăn Mòn của EGO Tuyệt Kỹ).
#   - Giai đoạn 1 (Bloodied Hand)     : mặc định, HP > tier2_hp_percent.
#   - Giai đoạn 2 (Bloodied Hand II)  : HP <= tier2_hp_percent (mặc định 50%).
#   - Giai đoạn 3 (Bloodied Hand III) : HP <= tier3_hp_percent (mặc định 20%) — đòn Skill thường
#     trúng đích còn gây thêm hiệu ứng Rách Da (Rupture) + Chảy Máu (Bleed) lên mục tiêu.
# ---------------------------------------------------------------
BLOODIED_HAND_TIER2_PERCENT = 50
BLOODIED_HAND_TIER3_PERCENT = 20


def get_bloodied_hand_config(key: str) -> dict:
    """Trả về dict cấu hình Bloodied Hand (nếu Identity này sở hữu cơ chế), rỗng nếu không."""
    return get_ego_skill(key).get("bloodied_hand") or {}


def has_bloodied_hand(key: str) -> bool:
    """True nếu Identity gắn với key này sở hữu cơ chế Bloodied Hand (VD: Priest)."""
    return bool(get_bloodied_hand_config(key))


def get_bloodied_hand_stage(key: str, hp: int, max_hp: int) -> int:
    """Trả về giai đoạn Bloodied Hand hiện tại (1/2/3) dựa theo % HP còn lại. Luôn trả về 1
    nếu Identity không sở hữu cơ chế này hoặc max_hp không hợp lệ."""
    cfg = get_bloodied_hand_config(key)
    if not cfg or max_hp <= 0:
        return 1
    percent = (max(0, hp) / max_hp) * 100
    if percent <= cfg.get("tier3_hp_percent", BLOODIED_HAND_TIER3_PERCENT):
        return 3
    if percent <= cfg.get("tier2_hp_percent", BLOODIED_HAND_TIER2_PERCENT):
        return 2
    return 1


def get_bloodied_hand_stage_name(key: str, stage: int) -> str:
    """Tên hiển thị của giai đoạn hiện tại (VD: 'Bloodied Hand III'). Rỗng nếu stage 1 hoặc
    Identity không có tên riêng cho giai đoạn đó."""
    cfg = get_bloodied_hand_config(key)
    if stage == 3: return cfg.get("tier3_name", "")
    if stage == 2: return cfg.get("tier2_name", "")
    return ""


def get_bloodied_hand_idle_image(key: str, stage: int, base_image: str) -> str:
    """Ảnh đại diện (idle) theo giai đoạn — dùng cho /equip, /id. Fallback về ảnh gốc nếu
    giai đoạn 1 hoặc chưa khai báo ảnh riêng."""
    cfg = get_bloodied_hand_config(key)
    if stage == 3: return cfg.get("tier3_idle_image") or base_image
    if stage == 2: return cfg.get("tier2_idle_image") or base_image
    return base_image


def get_bloodied_hand_skills_text(key: str, stage: int, base_skills_text: str) -> str:
    """Chuỗi mô tả Skill hiển thị trong embed /equip, /id theo giai đoạn hiện tại (nếu Identity
    khai báo riêng, VD: thêm dòng '(+dmg nhờ Bloodied Hand)'). Fallback về text gốc."""
    cfg = get_bloodied_hand_config(key)
    if stage == 3 and cfg.get("tier3_skills_text"): return cfg["tier3_skills_text"]
    if stage == 2 and cfg.get("tier2_skills_text"): return cfg["tier2_skills_text"]
    return base_skills_text


def get_bloodied_hand_skill_image(key: str, stage: int, skill_name: str) -> str:
    """Ảnh riêng dùng khi hiển thị 1 Skill THƯỜNG cụ thể theo giai đoạn Bloodied Hand hiện tại.
    Trả về chuỗi rỗng nếu giai đoạn này chưa có ảnh riêng cho skill đó (nơi gọi nên fallback
    về get_skill_image() bản gốc, hoặc ảnh Attack chung)."""
    cfg = get_bloodied_hand_config(key)
    if stage == 3:
        img = (cfg.get("tier3_skill_images") or {}).get(skill_name)
        if img: return img
    if stage == 2:
        img = (cfg.get("tier2_skill_images") or {}).get(skill_name)
        if img: return img
    return ""


def get_bloodied_hand_dmg_bonus(key: str, stage: int) -> int:
    """Lượng DMG cộng thêm cho Skill THƯỜNG khi đang ở giai đoạn Bloodied Hand II/III."""
    cfg = get_bloodied_hand_config(key)
    if stage == 3: return cfg.get("tier3_dmg_bonus", 0)
    if stage == 2: return cfg.get("tier2_dmg_bonus", 0)
    return 0


def bloodied_hand_inflicts_rupture_bleed(key: str, stage: int) -> bool:
    """True nếu giai đoạn hiện tại (chỉ Bloodied Hand III) áp thêm Rách Da (Rupture) + Chảy Máu
    lên mục tiêu mỗi khi Skill thường TRÚNG ĐÍCH."""
    cfg = get_bloodied_hand_config(key)
    return stage == 3 and bool(cfg.get("tier3_rupture_bleed_on_hit"))


def apply_bloodied_hand_rupture_bleed(target_status: dict) -> int:
    """Áp hiệu ứng Rách Da (Rupture) + Chảy Máu của Bloodied Hand III lên mục tiêu — quy đổi gần
    đúng thành +2 Chảy Máu (Bleed) dồn vào status có sẵn (KHÔNG có hệ Coin/Rupture thật trong
    engine hiện tại). Trả về lượng Bleed vừa cộng thêm."""
    if target_status is None:
        return 0
    gain = BLOODIED_HAND_RUPTURE_BLEED_GAIN
    target_status["bleed"] = target_status.get("bleed", 0) + gain
    return gain


def get_evade_chance(sanity: int) -> float:
    """Tỷ lệ né đòn dựa theo Sanity — dùng chung cho PvP lẫn Dungeon."""
    return 0.5 + (sanity / 150.0)


# ---------------------------------------------------------------
# BỎNG (THIÊU ĐỐT) TỪ ĐÒN ĐÁNH THƯỜNG — Attack / Focus / EGO (Tuyệt Kỹ)
# lúc Sanity BÌNH THƯỜNG (chưa Ăn Mòn) — dùng chung cho PvP lẫn Dungeon.
# ---------------------------------------------------------------
# Không liên quan tới cơ chế Bỏng/Wrath Resonance nặng đô của "Ardor Blossom Star"
# (skill riêng lúc ĐÃ Ăn Mòn — xem resolve_ardor_blossom_star ở trên). Đây chỉ là
# 1 lượng Bỏng CỐ ĐỊNH, nhỏ, áp lên mục tiêu mỗi khi 1 Identity có khả năng gây
# Thiêu Đốt (theo cốt truyện/wiki gốc — VD: Ardor Blossom) đánh trúng bằng Attack,
# Focus hoặc EGO Tuyệt Kỹ bình thường (KHÔNG tính Skill, Clash, hay EGO lúc Ăn Mòn
# vì lúc đó đã có cơ chế Ardor Blossom Star riêng thay thế).
FLAT_BURN_ON_HIT = 1


def can_cause_burn(identity) -> bool:
    """True nếu Identity này có khả năng gây Thiêu Đốt (theo cốt truyện/wiki gốc).
    Đặt cờ `can_burn=True` khi khai báo Identity trong data/identities.py để bật cơ chế này
    cho cả id hiện tại lẫn id thêm trong tương lai."""
    return bool(getattr(identity, "can_burn", False))


def should_apply_flat_burn(identity, action_type: str, is_corrosion: bool = False) -> bool:
    """True nếu đòn vừa TRÚNG ĐÍCH này nên áp 1 Bỏng cố định lên mục tiêu.

    Chỉ áp dụng cho:
    - Attack (bao gồm cả Focus, vì Focus cũng có type == 'attack')
    - EGO Tuyệt Kỹ lúc Sanity bình thường (is_corrosion == False)

    KHÔNG áp dụng cho Skill, Clash, hay EGO lúc đang Ăn Mòn (is_corrosion == True) —
    những trường hợp đó đã có cơ chế Bỏng/Wrath Resonance riêng (Ardor Blossom Star)."""
    if not can_cause_burn(identity):
        return False
    if action_type == "attack":
        return True
    if action_type == "ego" and not is_corrosion:
        return True
    return False


def apply_flat_burn(target_status: dict) -> int:
    """Cộng 1 Bỏng cố định vào status của mục tiêu. Trả về lượng Bỏng vừa cộng thêm."""
    if target_status is None:
        return 0
    target_status["burn"] = target_status.get("burn", 0) + FLAT_BURN_ON_HIT
    return FLAT_BURN_ON_HIT



class Skill:
    """1 Skill được parse tự động từ chuỗi text trong Identity.skills.
    Định dạng gốc: '**Tên Skill:** X Dice, min-max DMG, Y CD'"""

    def __init__(self, name: str, dice: int, dmg_min: int, dmg_max: int, cooldown: int, is_corrosion: bool = False,
                 coin_types: list[str] | None = None, damage_type: str = "slash"):
        self.name = name
        self.dice = dice
        self.dmg_min = dmg_min
        self.dmg_max = dmg_max
        self.cooldown = cooldown
        # True nếu đây là Skill ĂN MÒN thật (VD: Ardor Blossom Star) — THAY THẾ toàn bộ
        # skill_list gốc của Identity khi đang Ăn Mòn, kích hoạt cơ chế Bỏng/Wrath riêng.
        self.is_corrosion = is_corrosion
        # 🪙 Phân Loại Kỹ Năng (Coin Type) — xem core/coin_types.py cho định nghĩa đầy đủ
        # 6 loại (Normal/Unbreakable/Counter/Follow-Up/Lucky/AOE) + logic áp dụng.
        # ĐÃ CHUYỂN sang MULTI-COIN: mỗi Skill nhiều Dice có thể mang NHIỀU Coin Type
        # khác nhau CÙNG LÚC, mỗi Dice 1 Coin Type riêng — self.coin_types là 1 LIST
        # độ dài ĐÚNG BẰNG self.dice (xem normalize_coin_types() ở core/coin_types.py:
        # đệm/cắt tự động nếu data truyền vào lệch độ dài, KHÔNG raise lỗi). Mặc định
        # None -> [COIN_NORMAL] * dice (toàn bộ Skill dựng qua Skill(...) không truyền
        # coin_types, tức MỌI chỗ parse Skill từ text, coi như Normal Coin cả — data/
        # coin_kit.py::apply_coin_kit() là nơi DUY NHẤT gán coin_types thật, gọi 1 lần
        # cuối data/identities.py, SAU khi mọi Skill đã dựng xong).
        self.coin_types = normalize_coin_types(coin_types, dice=dice)
        # ⚔️ Loại Sát Thương (Damage Type — Slash/Pierce/Blunt, xem core/damage_types.py)
        # — KHÁC Coin Type, đây là thuật ngữ CHÍNH THỨC của game gốc, dùng để tra ĐÚNG
        # dòng kháng cự tương ứng trong Identity.resists thay vì lấy trung bình 3 dòng
        # (xem get_resist_multiplier() cũ vs get_resist_multiplier_for_type() mới). Mặc
        # định "slash" -> MỌI Skill dựng qua Skill(...) không truyền damage_type (code
        # cũ) vẫn tương thích ngược. data/damage_kit.py là nơi ánh xạ id_key + skill_name
        # -> damage_type thật; gọi qua apply_damage_kit() cuối data/identities.py, CÙNG
        # chỗ apply_coin_kit() đã gọi.
        self.damage_type = damage_type


def get_corrosion_skill(key: str):
    """Trả về Skill ĂN MÒN thật (VD: 'Ardor Blossom Star' của Ardor Blossom) — dùng được qua lệnh
    `/skill` một khi Identity đã Ăn Mòn (corroded=True). Khác với get_manifest_skill (Skill ẩn CHỈ
    MỞ KHÓA THÊM lúc Manifest E.G.O), skill này THAY THẾ hoàn toàn skill_list gốc.
    Trả về None nếu Identity không sở hữu Skill Ăn Mòn riêng (dùng cơ chế Ăn Mòn mặc định qua /ego).

    LƯU Ý: đây là bản CŨ, chỉ hỗ trợ ĐÚNG 1 Skill Ăn Mòn (khai báo qua field đơn 'corrosion_skill'
    trong egos.py, VD Ardor Blossom). Với Identity có NHIỀU Skill Ăn Mòn (VD boss 'The Black
    Silence'), dùng get_corrosion_skills() (số nhiều) bên dưới thay thế."""
    ego = get_ego_skill(key)
    c = ego.get("corrosion_skill")
    if not c:
        return None
    return Skill(
        name=c["name"], dice=c["dice"], dmg_min=c["dmg_min"], dmg_max=c["dmg_max"],
        cooldown=c.get("cooldown", 0), is_corrosion=True,
    )


def has_corrosion_status(key: str) -> bool:
    """True nếu Identity này CÓ khai báo Skill Ăn Mòn riêng trong egos.py ('corrosion_skill' đơn
    HOẶC 'corrosion_skills' số nhiều — VD Ardor Blossom, The Black Silence). Dùng để quyết định
    liệu dùng /ego lúc Sanity âm có nên khoá VĨNH VIỄN /ego (corroded=True) hay không:
    - CÓ status Ăn Mòn -> khoá vĩnh viễn như cũ, người chơi chuyển hẳn sang dùng Skill Ăn Mòn
      riêng qua /skill (đổi 1 skill lấy sức mạnh lớn hơn, không có đường lùi).
    - KHÔNG có status Ăn Mòn (VD Solemn Lament, Talisman, Priest, Sancho, Rien) -> KHÔNG khoá,
      vẫn nhận bonus sát thương x1.5 (EGO_CORROSION_MULTIPLIER) mỗi lần Sanity âm lúc dùng /ego,
      nhưng được dùng lại /ego bình thường ở các lượt sau (không có Skill Ăn Mòn nào để thay thế,
      nên khoá vĩnh viễn sẽ chỉ làm mất khả năng dùng EGO mà không đổi lại được gì)."""
    ego = get_ego_skill(key)
    return bool(ego.get("corrosion_skill") or ego.get("corrosion_skills"))





def get_corrosion_skills(key: str) -> list:
    """Trả về DANH SÁCH Skill Ăn Mòn (có thể NHIỀU Skill) — dùng khi Identity đã Ăn Mòn qua /skill.
    Hỗ trợ 2 dạng khai báo trong egos.py:
      - 'corrosion_skills' (list[dict]) — NHIỀU Skill (VD: boss 'The Black Silence' có 14 Skill
        Distortion sau khi biến hình). Đây là dạng MỚI, ưu tiên dùng nếu có khai báo.
      - 'corrosion_skill' (dict đơn, dạng CŨ, VD: Ardor Blossom) — tự bọc thành list 1 phần tử
        để tương thích ngược, không cần sửa lại egos.py của các Identity cũ.
    Trả về [] nếu Identity không sở hữu Skill Ăn Mòn nào."""
    ego = get_ego_skill(key)
    plural = ego.get("corrosion_skills")
    if plural:
        return [
            Skill(
                name=c["name"], dice=c["dice"], dmg_min=c["dmg_min"], dmg_max=c["dmg_max"],
                cooldown=c.get("cooldown", 0), is_corrosion=True,
            )
            for c in plural
        ]
    single = get_corrosion_skill(key)
    return [single] if single is not None else []


def get_corrosion_skill_image_for(key: str, skill_name: str) -> str:
    """Ảnh riêng theo TÊN của 1 Skill Ăn Mòn cụ thể (dùng khi Identity có NHIỀU Skill Ăn Mòn,
    VD boss 'The Black Silence' — mỗi Skill Distortion có ảnh riêng). Đọc từ field
    'corrosion_skill_images' (dict tên_skill -> URL hoặc list URL, random nếu là list).
    Trả về chuỗi rỗng nếu không tìm thấy — nơi gọi nên fallback về get_corrosion_skill_image()
    (bản CŨ, dùng ảnh chung duy nhất, VD Ardor Blossom) rồi mới tới ảnh Attack."""
    ego = get_ego_skill(key)
    val = (ego.get("corrosion_skill_images") or {}).get(skill_name, "")
    if isinstance(val, list):
        return random.choice(val) if val else ""
    return val


# ---------------------------------------------------------------
# CƠ CHẾ "ARDOR BLOSSOM STAR" — Skill Ăn Mòn của Ardor Blossom
# ---------------------------------------------------------------
# LƯU Ý QUAN TRỌNG: Đây là bản QUY ĐỔI gần đúng theo tinh thần cơ chế gốc trong Limbus Company
# (Bỏng + Wrath Resonance + Ember), KHÔNG PHẢI copy 100% công thức gốc — vì engine hiện tại của
# bot chạy trên random dice đơn giản, không có hệ thống Power/Coin/Sin Affinity thật của game gốc.
# Mọi hệ số dưới đây (dmg bonus quy đổi từ "Uy lực", "Wrath DMG Up"...) là số liệu tự cân bằng
# riêng cho bot, được ghi rõ ý nghĩa qua tên hằng số + comment.
ARDOR_POTENCY_BURN_STEP = 10        # [Trước Khi Đánh] Uy lực +1 mỗi 10 (Bỏng bản thân + Bỏng mục tiêu)
ARDOR_POTENCY_MAX_STACKS = 2        # ...tối đa 2 lần Uy lực
ARDOR_POTENCY_DMG_PER_STACK = 8     # Quy đổi: mỗi mốc Uy lực = +8 DMG (không có hệ Power/Coin thật)
ARDOR_SELF_BURN_GAIN = 10           # [Kết Thúc Đòn] Nhận 10 Bỏng cho bản thân
ARDOR_WRATH_THRESHOLD = 15          # Ngưỡng "Nếu Bỏng bản thân >= 15"
ARDOR_WRATH_DMG_UP_BONUS = 15       # Quy đổi "Wrath DMG Up": +15 DMG cho lần dùng Skill kế tiếp
ARDOR_EMBER_BURN_BONUS = 1          # Quy đổi "Ember": +1 Bỏng phụ lên mục tiêu khi đạt ngưỡng Wrath
ARDOR_HIT_BURN_DIVISOR = 2          # [Khi Trúng Đòn] Gây Bỏng = Wrath Reson. / 2
ARDOR_HIT_BURN_CAP = 3              # ...tối đa 3
ARDOR_HIT_COUNT_DIVISOR = 3         # [Khi Trúng Đòn] Gây Số Đếm Bỏng = Wrath Reson. / 3
ARDOR_HIT_COUNT_CAP = 2             # ...tối đa 2


def resolve_ardor_blossom_star(caster: dict, target_status) -> dict:
    """Mô phỏng đầy đủ cơ chế 'Ardor Blossom Star' khi caster (đang Ăn Mòn) dùng /skill.

    caster: dict player/enemy đang Ăn Mòn — BẮT BUỘC có (hoặc sẽ được tự tạo) key 'status'
            dạng {'burn': int, 'bleed': int, 'tremor': int} và có thể lưu thêm
            'ardor_wrath_dmg_up' (bool, cờ nội bộ cho hiệu ứng "Wrath DMG Up" của lượt kế tiếp).
    target_status: dict status {'burn':...} của mục tiêu đang bị đánh trúng, hoặc None nếu
                   không áp dụng Bỏng lên mục tiêu được (vẫn tính damage/self-burn bình thường).

    Trả về dict mô tả toàn bộ hiệu ứng vừa xảy ra để hiển thị log:
        {"potency_stacks", "wrath_reson", "dmg_bonus", "burn_applied_to_target",
         "self_burn_gain", "wrath_up_triggered", "wrath_up_consumed"}
    """
    caster_status = caster.setdefault("status", {"burn": 0, "bleed": 0, "tremor": 0})
    caster_burn_before = caster_status.get("burn", 0)
    target_burn_before = target_status.get("burn", 0) if target_status is not None else 0

    # [Trước Khi Đánh] Uy lực +1 mỗi 10 (Bỏng toàn bộ mục tiêu + Bỏng bản thân), tối đa 2
    potency_stacks = min(ARDOR_POTENCY_MAX_STACKS, (caster_burn_before + target_burn_before) // ARDOR_POTENCY_BURN_STEP)
    dmg_bonus = potency_stacks * ARDOR_POTENCY_DMG_PER_STACK

    # "Wrath DMG Up" tồn dư từ lần dùng Skill trước đó (nếu Bỏng bản thân từng >= 15)
    wrath_up_consumed = bool(caster.pop("ardor_wrath_dmg_up", False))
    if wrath_up_consumed:
        dmg_bonus += ARDOR_WRATH_DMG_UP_BONUS

    # Wrath Resonance = lượng Bỏng đang có trên BẢN THÂN, TRƯỚC khi cộng thêm của lượt này
    wrath_reson = caster_burn_before

    # Ⓘ [Khi Trúng Đòn] Gây Bỏng = Wrath Reson./2 (tối đa 3)
    # Ⓘ Ⓘ [Khi Trúng Đòn] Gây Số Đếm Bỏng = Wrath Reson./3 (tối đa 2) — cộng dồn thành 1 lượng Bỏng duy nhất
    burn_from_hit = min(ARDOR_HIT_BURN_CAP, wrath_reson // ARDOR_HIT_BURN_DIVISOR)
    burn_from_count = min(ARDOR_HIT_COUNT_CAP, wrath_reson // ARDOR_HIT_COUNT_DIVISOR)
    total_burn_to_target = burn_from_hit + burn_from_count
    if target_status is not None and total_burn_to_target > 0:
        target_status["burn"] = target_status.get("burn", 0) + total_burn_to_target

    # [Kết Thúc Đòn] Nhận 10 Bỏng cho bản thân + kiểm tra ngưỡng Wrath
    caster_status["burn"] = caster_status.get("burn", 0) + ARDOR_SELF_BURN_GAIN
    wrath_up_triggered = False
    if caster_status["burn"] >= ARDOR_WRATH_THRESHOLD:
        caster["ardor_wrath_dmg_up"] = True  # sẽ được tiêu thụ ở lần dùng Skill kế tiếp
        wrath_up_triggered = True
        # [Kết Thúc Đòn Coin Hiện Tại] Ember lên mục tiêu — quy đổi thành +1 Bỏng phụ
        if target_status is not None:
            target_status["burn"] = target_status.get("burn", 0) + ARDOR_EMBER_BURN_BONUS
            total_burn_to_target += ARDOR_EMBER_BURN_BONUS

    return {
        "potency_stacks": potency_stacks,
        "wrath_reson": wrath_reson,
        "dmg_bonus": dmg_bonus,
        "burn_applied_to_target": total_burn_to_target,
        "self_burn_gain": ARDOR_SELF_BURN_GAIN,
        "wrath_up_triggered": wrath_up_triggered,
        "wrath_up_consumed": wrath_up_consumed,
    }


SKILL_PATTERN = re.compile(
    r"\*\*([^*]+?):\*\*\s*(\d+)\s*Dice,\s*(\d+)\s*-\s*(\d+)\s*DMG,\s*(\d+)\s*CD"
)


def parse_skills(skills_text: str) -> list[Skill]:
    """Parse toàn bộ chuỗi skills (nhiều dòng) thành danh sách đối tượng Skill.
    Nếu format không khớp, dòng đó sẽ bị bỏ qua (không crash)."""
    result = []
    for match in SKILL_PATTERN.finditer(skills_text):
        name, dice, dmg_min, dmg_max, cooldown = match.groups()
        result.append(Skill(
            name=name.strip(),
            dice=int(dice),
            dmg_min=int(dmg_min),
            dmg_max=int(dmg_max),
            cooldown=int(cooldown)
        ))
    return result


def _pick_image(val):
    """Chọn ngẫu nhiên 1 ảnh nếu `val` là list[str] (nhiều biến thể ảnh cho CÙNG 1 hành
    động, VD nhiều gif Attack khác nhau) — mỗi lần đọc thuộc tính sẽ random lại, KHÔNG
    chỉ chọn 1 lần duy nhất lúc khởi tạo. Nếu `val` là 1 chuỗi str (hành vi CŨ, đa số
    Identity hiện tại) thì trả thẳng ra, luôn cố định như trước — KHÔNG đổi hành vi cũ.
    Trả về None nếu val là None hoặc list rỗng, để nơi gọi tự fallback."""
    if isinstance(val, list):
        return random.choice(val) if val else None
    return val


class Identity:
    def __init__(self, name, hp, atk, df, speed, resists, skills, image_url,
                 attack_image_url=None, evade_image_url=None,
                 secondary_attack_image_url=None, block_image_url=None,
                 clash_image_url=None, shin_image_url=None, shin_status_image_url=None,
                 can_burn=False, phase2_skills=None, phase2_image_urls=None,
                 phase2_sub2_skills=None,
                 ranged_atk=None, ranged_skills=None, ranged_image_urls=None):
        self.name = name
        # True nếu Identity này có khả năng gây Thiêu Đốt (theo cốt truyện/wiki gốc, VD: Ardor
        # Blossom). Khi bật, Attack/Focus/EGO Tuyệt Kỹ (lúc Sanity bình thường) đánh trúng sẽ áp
        # 1 Bỏng cố định lên mục tiêu — xem should_apply_flat_burn()/apply_flat_burn() ở trên.
        self.can_burn = can_burn
        self.hp = hp
        self.atk = atk
        self.df = df
        self.speed = speed
        self.resists = resists
        self.skills = skills

        # ⚔️ Loại Sát Thương của đòn ĐÁNH THƯỜNG (Slash/Pierce/Blunt, xem
        # core/damage_types.py) — mặc định "slash" (chưa phân loại), gán thật qua
        # data/damage_kit.py::apply_damage_kit() ngay sau khi IDENTITY_DB build xong,
        # CÙNG chỗ apply_coin_kit() đã gọi (cuối data/identities.py). ranged_atk_damage_type
        # CHỈ có ý nghĩa với Identity có ranged_atk riêng (hiện tại Shi Faust).
        self.atk_damage_type = "slash"
        self.ranged_atk_damage_type = "slash"

        # --- Ảnh (idle/attack/evade/focus/block) — LƯU THÔ, expose qua @property bên dưới.
        # Mỗi field CHO PHÉP truyền 1 chuỗi str (hành vi CŨ, luôn 1 ảnh cố định) HOẶC 1
        # list[str] (NHIỀU biến thể ảnh) -> _pick_image() sẽ random lại MỖI LẦN đọc thuộc
        # tính, nên VD Attack có thể hiện ảnh khác nhau qua từng lượt thay vì luôn 1 ảnh.
        self._image_url_raw = image_url                              # Ảnh dùng khi /equip
        self._attack_image_url_raw = attack_image_url                # GIF dùng khi tấn công ở /result
        self._evade_image_url_raw = evade_image_url                  # Ảnh dùng khi NÉ THÀNH CÔNG ở /result
        # Ảnh dùng khi dùng đòn "Tụ Lực" (focus strike) — nếu không có thì fallback về attack_image_url
        self._secondary_attack_image_url_raw = secondary_attack_image_url
        # Ảnh dùng khi COUNTER đòn tấn công lúc đang Manifest E.G.O — nếu không có thì fallback về image_url
        self._block_image_url_raw = block_image_url
        # Ảnh RIÊNG dùng khi thắng/thua 1 pha Clash (`/clash`) — TÁCH khỏi attack_image_url
        # vì Clash là 1 loại tương tác khác Attack đơn phương (xem guide.py mục 5). Nếu
        # không khai báo (None hoặc "") thì fallback về attack_image_url — engine hiển thị
        # (battle.py/dungeon_battle.py) HIỆN CHƯA đọc field này ở đâu (chưa special-case
        # ảnh riêng cho Clash cho BẤT KỲ Identity nào), field này chỉ MỞ SẴN chỗ chứa để
        # điền ảnh + wire dần sau, không tự ý đổi hành vi hiển thị hiện có.
        self._clash_image_url_raw = clash_image_url
        # ⚠️ MỚI — Ảnh RIÊNG hiện lúc Shin (心) đang active trên player (trạng thái từ
        # core/status_effects.py::apply_shin()/is_shin_active(), hiện chỉ "ryoshu blade"
        # dùng tới qua data/egos.py -> "ignore_sanity_skill_lock"/Skill 3-3 "Rend Space -
        # String Connection"). Dùng làm ảnh cho event "kind": "shin" trong
        # self.coin_trigger_events (xem battle.py/dungeon_battle.py::_record_coin_trigger())
        # — "kiểu status luôn hiện" giống Mang/Poise Crit đã có, chỉ khác là Shin của
        # riêng Ryōshū có ảnh RIÊNG thay vì dùng chung ảnh EGO/idle như Mang/Poise. Nếu
        # không khai báo (None/"") thì @property bên dưới tự fallback về self.image_url,
        # KHÔNG đổi hành vi hiện có của bất kỳ Identity nào khác.
        self._shin_image_url_raw = shin_image_url

        # ⚠️ MỚI — Ảnh RIÊNG dùng khi `/id` tra trạng thái LÚC Shin (心) đang active —
        # KHÁC HẲN self._shin_image_url_raw ở trên (chỉ dùng cho embed lúc VỪA trigger
        # trong combat log, "kind": "shin", xem _record_coin_trigger()). Field này dùng
        # cho lệnh /id (cogs/identity.py::build_id_embed()) khi trạng thái Shin đang
        # active NHƯNG chưa Ăn Mòn/chưa Thức Tỉnh (2 trạng thái đó đã có ảnh idle riêng
        # của chính nó, ưu tiên cao hơn). Không khai báo (None/"") thì @property bên
        # dưới tự fallback về self.image_url, KHÔNG đổi hành vi hiện có của Identity nào.
        self._shin_status_image_url_raw = shin_status_image_url

        # Danh sách Skill được parse tự động từ chuỗi self.skills — dùng cho lệnh /skill
        self.skill_list: list[Skill] = parse_skills(skills)
        
        # --- Khai báo thêm dữ liệu cho Phase 2 (Cụ thể là The Index Nursefather - Rien) ---
        self.phase2_skills_text = phase2_skills
        self.phase2_skill_list = parse_skills(phase2_skills) if phase2_skills else []
        self.phase2_image_urls = phase2_image_urls or {}

        # Sub-phase 2 (mốc HP <=25% trong Phase 2, VD Rien "Indulgence in Prescripts")
        # — hiện KHÔNG có bộ Skill riêng nào được cung cấp (chỉ đổi ảnh idle_sub2),
        # nên mặc định fallback dùng LẠI phase2_skill_list. Khi nào có bộ Skill thật
        # riêng cho sub-phase 2 (VD Rien lột mask), chỉ cần truyền phase2_sub2_skills
        # là tự động tách ra đúng list riêng, không cần sửa gì ở battle.py/dungeon_battle.py.
        self.phase2_sub2_skills_text = phase2_sub2_skills
        self.phase2_sub2_skill_list = (
            parse_skills(phase2_sub2_skills) if phase2_sub2_skills else self.phase2_skill_list
        )

        # --- DẠNG TẦM XA (Ready to Loose) — HIỆN CHỈ Shi Faust dùng, chuyển đổi được qua
        # nút bấm ở !id / /id (xem cogs/identity.py -> ShiFaustFormView + player["ranged_form"]
        # trong core/battle.py / core/dungeon_battle.py). Identity nào KHÔNG truyền
        # ranged_atk/ranged_skills/ranged_image_urls thì has_ranged_form=False, mọi hàm
        # get_..._range()/get_..._image() phía dưới tự fallback về đúng bản Cận Chiến gốc.
        self.has_ranged_form = bool(ranged_atk or ranged_skills or ranged_image_urls)
        self.ranged_atk = ranged_atk  # VD "30-40" — chỉ ATK đổi, HP/DF/Speed/Resists giữ nguyên.
        self.ranged_skills_text = ranged_skills
        self.ranged_skill_list: list[Skill] = parse_skills(ranged_skills) if ranged_skills else self.skill_list
        # Giữ THÔ cả dict ranged_image_urls (mỗi value có thể là str HOẶC list[str]) —
        # expose qua @property riêng bên dưới để cũng random lại được mỗi lần đọc.
        self._ranged_image_urls = ranged_image_urls or {}

    # ---------------------------------------------------------------
    # Ảnh Cận Chiến (mặc định) — @property để random lại mỗi lần đọc nếu field tương ứng
    # được khai báo dạng list[str] trong data/identities.py (xem _pick_image()).
    # ---------------------------------------------------------------
    @property
    def image_url(self) -> str:
        return _pick_image(self._image_url_raw)

    @property
    def attack_image_url(self) -> str:
        return _pick_image(self._attack_image_url_raw) or self.image_url

    @property
    def evade_image_url(self) -> str:
        return _pick_image(self._evade_image_url_raw) or self.image_url

    @property
    def secondary_attack_image_url(self) -> str:
        return _pick_image(self._secondary_attack_image_url_raw) or self.attack_image_url

    @property
    def block_image_url(self) -> str:
        return _pick_image(self._block_image_url_raw) or self.image_url

    @property
    def clash_image_url(self) -> str:
        return _pick_image(self._clash_image_url_raw) or self.attack_image_url

    @property
    def shin_image_url(self) -> str:
        """Ảnh RIÊNG cho lúc Shin (心) active — fallback về image_url (ảnh EGO/idle
        chính) nếu Identity chưa khai báo, y hệt cách mọi field ảnh optional khác của
        class này hoạt động (block_image_url, secondary_attack_image_url...)."""
        return _pick_image(self._shin_image_url_raw) or self.image_url

    @property
    def shin_status_image_url(self) -> str:
        """Ảnh RIÊNG dùng cho `/id` lúc Shin (心) đang active (KHÁC shin_image_url ở
        trên — cái đó chỉ dùng cho embed lúc VỪA trigger trong combat log) — fallback
        về image_url nếu Identity chưa khai báo, cùng cơ chế mọi field ảnh optional
        khác của class này."""
        return _pick_image(self._shin_status_image_url_raw) or self.image_url

    # ---------------------------------------------------------------
    # Ảnh Dạng Tầm Xa — cùng cơ chế random, fallback về đúng bản Cận Chiến tương ứng
    # ở trên nếu ranged_image_urls không khai báo field đó.
    # ---------------------------------------------------------------
    @property
    def ranged_image_url(self) -> str:
        return _pick_image(self._ranged_image_urls.get("idle")) or self.image_url

    @property
    def ranged_attack_image_url(self) -> str:
        return _pick_image(self._ranged_image_urls.get("attack")) or self.attack_image_url

    @property
    def ranged_secondary_attack_image_url(self) -> str:
        return _pick_image(self._ranged_image_urls.get("focus")) or self.ranged_attack_image_url

    @property
    def ranged_evade_image_url(self) -> str:
        return _pick_image(self._ranged_image_urls.get("evade")) or self.evade_image_url

    @property
    def ranged_block_image_url(self) -> str:
        return _pick_image(self._ranged_image_urls.get("block")) or self.block_image_url


def parse_range(value: str):
    """Chuyển chuỗi dạng '1-8' hoặc '135' thành tuple số nguyên (min, max)."""
    value = value.strip()
    if "-" in value:
        low, high = value.split("-")
        return int(low), int(high)
    num = int(value)
    return num, num


def get_max_hp(identity: Identity) -> int:
    return int(identity.hp)


def get_atk_range(identity: Identity, ranged: bool = False):
    """ranged=True CHỈ có tác dụng với Identity có ranged_atk riêng (hiện tại là Shi Faust,
    30-40 khi ở Dạng Tầm Xa) — mọi Identity khác bỏ qua tham số này, luôn trả về đúng
    identity.atk gốc như trước giờ (an toàn ngược, KHÔNG cần sửa lại các lời gọi cũ)."""
    if ranged and getattr(identity, "ranged_atk", None):
        return parse_range(identity.ranged_atk)
    return parse_range(identity.atk)


def get_gacha_reveal_image(key: str) -> str:
    """Ảnh Teaser dùng khi id `key` rớt trúng ở nhánh 'Lệch' (off-rate Gold) của Gacha —
    cogs/gacha.py (khi có) gọi hàm này để lấy ảnh riêng nếu Identity có khai báo, fallback
    rỗng nếu chưa có (giữ nguyên hành vi hiện tại, không ép buộc mọi id phải có ảnh riêng)."""
    return get_ego_skill(key).get("gacha_offrate_teaser_image", "")


def get_def_range(identity: Identity):
    return parse_range(identity.df)


def identity_atk_level(identity: Identity, ranged: bool = False) -> int:
    """ATK Level (đỉnh khoảng roll Power Coin tấn công, theo đúng cơ chế Clash gốc
    Limbus Company — khoảng roll Power của 1 Coin là [0, Level], Level lấy từ icon
    kiếm/ATK trong game) — TÁI DÙNG trực tiếp cận TRÊN (max) của khoảng ATK sát thương
    đã có sẵn (identity.atk, VD "20-30" -> Level 30) qua get_atk_range(), KHÔNG cần
    thêm field "Level" riêng cho 60+ Identity đã có trong data/identities.py. `ranged`
    giữ nguyên ý nghĩa như get_atk_range() (chỉ có tác dụng với Identity có ranged_atk
    riêng, hiện tại là Shi Faust)."""
    _, atk_max = get_atk_range(identity, ranged=ranged)
    return atk_max


def identity_def_level(identity: Identity) -> int:
    """DEF Level (đỉnh khoảng roll Power Coin phòng thủ/Block) — tương tự
    identity_atk_level() nhưng lấy đỉnh khoảng DEF (identity.df) qua get_def_range()."""
    _, def_max = get_def_range(identity)
    return def_max


def get_speed_percent(identity: Identity) -> int:
    """Trích số phần trăm tốc độ từ chuỗi speed, vd '30% extra turn' -> 30.
    Trả về 0 nếu không parse được (để không crash nếu format speed khác).

    Theo tiêu chí Speed đã thống nhất (mỗi 1 điểm Speed = 5% tỉ lệ nhận thêm 1 Lượt
    EXTRA/turn): số % lưu SẴN trong identity.speed (VD "15% extra turn", "30% extra
    turn") ĐÃ LÀ tỉ lệ % cuối cùng (tương đương Speed 3 -> 15%, Speed 6 -> 30%...),
    KHÔNG cần nhân thêm 5 lần nữa ở đây — xem battle.py::_roll_speed_bonus_turns()
    dùng trực tiếp con số này làm % cơ hội mỗi Turn, không phải bonus 1 lần duy nhất
    lúc bắt đầu trận như bản cũ."""
    match = re.search(r"(\d+)\s*%", identity.speed)
    return int(match.group(1)) if match else 0


_RESIST_MULTIPLIER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*x", re.IGNORECASE)


def get_resist_multiplier(identity: Identity) -> float:
    """Hệ số Kháng Sát Thương TRUNG BÌNH của `identity`, suy ra từ chuỗi
    identity.resists (VD "Slash: 1.1x\\nPierce: 0.8x\\nBlunt: 1.3x") — theo ĐÚNG tiêu
    chí đã thống nhất: mỗi 0.1 hệ số = +/-10% sát thương NHẬN VÀO (1.0 = trung tính,
    1.2 = nhận thêm 20%, 0.8 = nhận ít hơn 20%).

    ⚠️ ASSUMPTION: Skill/Attack/EGO trong bot HIỆN KHÔNG gắn nhãn loại sát thương
    (Slash/Pierce/Blunt) riêng cho từng đòn (chỉ Identity.resists có 3 dòng loại này
    để HIỂN THỊ) — vì vậy hàm này lấy TRUNG BÌNH CỘNG cả 3 dòng làm 1 hệ số DUY NHẤT,
    áp dụng chung cho MỌI đòn tấn công (Attack/Skill/EGO/Clash/Stagger) nhắm vào
    identity đó, thay vì tách riêng theo loại sát thương của từng đòn. Nếu sau này
    Skill có thêm field damage_type riêng, sửa lại hàm này (hoặc thêm
    get_resist_multiplier_for_type()) để tra đúng dòng tương ứng thay vì lấy trung
    bình. Trả về 1.0 (trung tính, không cộng/trừ gì) nếu không parse được số nào."""
    values = [float(v) for v in _RESIST_MULTIPLIER_RE.findall(identity.resists or "")]
    if not values:
        return 1.0
    return sum(values) / len(values)