"""core/apoc_mobs.py

Quái/id THẬT SỰ "thoát ra" từ Đợt Tràn Ô Nhiễm (core/world_event.py) và đứng chờ trong
1 kênh — thay cho embed thông báo SUÔNG như trước đây. Từ bản cập nhật này, đây KHÔNG
còn là 1 hệ đánh nhau tự chế riêng (roll ATK đơn giản, không phản đòn) nữa — mọi người
dùng `/apoc_engage` (xem cogs/apocalypse.py) để "vào trận" với ĐÚNG BỘ LỆNH và ENGINE
Dungeon THẬT (core/dungeon_battle.py::DungeonRun, custom_enemies=...): `/attack`,
`/skill`, `/block`, `/evade`, `/clash`, `/focus`, `/ego`, `/result`... y hệt 1 phiên
Dungeon bình thường — quái ở đây CÓ HP nhân hệt Dungeon thật (x5-6 quái thường, x20
Boss), CÓ Skill/EGO/phản đòn, và chết trong lúc đánh chịu hình phạt Hardcore y hệt chết
trong Dungeon (xem cogs/combat.py — dùng CHUNG code xử lý lượt Dungeon, không viết
riêng). Có thể lập team (tag đồng đội như `/dungeon`) hoặc đi solo.

Module này CHỈ còn giữ vai trò "bể chờ" (waiting pool, bot.apoc_active_mobs[channel_id])
— danh sách quái/Boss đã thoát ra nhưng CHƯA có ai `/apoc_engage`, cộng 1 hàm chuyển đổi
(build_dungeon_enemies) từ bể chờ đó sang đúng cấu trúc `DungeonRun.enemies` mà
core/dungeon_battle.py hiểu được. Một khi đã `/apoc_engage`, danh sách quái được RÚT
KHỎI bể chờ và "sống" hẳn bên trong 1 DungeonRun thật (bot.active_dungeons[channel_id],
is_apoc_encounter=True) — module này không còn theo dõi HP của chúng nữa (DungeonRun tự
quản lý, xem core/dungeon_battle.py).

Escaped_count vẫn được trừ THẲNG theo trọng số riêng (Boss nặng hơn quái thường — xem
MOB_ESCAPE_WEIGHT/BOSS_ESCAPE_WEIGHT_KILL) mỗi khi 1 con chết THẬT trong trận — xử lý ở
cogs/combat.py (nhánh `is_apoc_encounter`, dùng CHUNG "newly_dead_enemies" mà
resolve_turn() đã tính cho mọi Dungeon, không có code trùng lặp). Fixer Trial/Quest
Office cũng tự động ăn theo CHÍNH cơ chế Dungeon có sẵn — không cần code riêng.

⚠️ KHÔNG persist bể chờ (bot.apoc_active_mobs) xuống save_state.json, giống
bot.active_battles/active_dungeons ở main.py — quái đang chờ (chưa engage) hoặc đang
đánh dở (đã engage, sống trong active_dungeons) đều mất khi bot restart. Không cần tự
trừ bù escaped_count khi mất trắng, vì escaped_count vốn đã được cộng ĐỦ ngay lúc
roll_spawn_batch() sinh ra chúng — restart chỉ mất đường "dọn dẹp thủ công" của số quái
đó, KHÔNG ảnh hưởng gì tới độ chính xác của escaped_count đang lưu.
"""
import random

from data.identities import IDENTITY_DB
from core.models import get_max_hp

# Trọng số trừ escaped_count khi hạ gục ĐÚNG con quái/Boss đó — khớp tinh thần
# BOSS_ESCAPE_WEIGHT ở cogs/apocalypse.py (1 Boss ăn gian bằng 5 quái thường).
MOB_ESCAPE_WEIGHT = 1
BOSS_ESCAPE_WEIGHT_KILL = 5

# Cùng bội số HP mà core/dungeon_battle.py::_spawn_enemies() dùng cho quái/Boss THẬT
# trong Dungeon (base_hp * random(2.5,3) quái thường / base_hp * 8 Boss) — giữ CHÍNH
# XÁC 2 con số này để quái thoát ra "mạnh y hệt Dungeon thật" như đã thống nhất, KHÔNG
# tự bịa hệ số riêng cho module này nữa.
#
# ⚠️ ĐÃ GIẢM LẦN 2 (trước đây x3-4 quái thường / x18 Boss, TRƯỚC NỮA x5-6/x20): giảm
# thêm theo yêu cầu. Quái thường dùng random.uniform() (không phải randint()) vì
# 2.5-3 có số lẻ — chỉnh trực tiếp 2 hằng số này nếu vẫn thấy chưa vừa — nhớ SỬA ĐỒNG
# BỘ với dòng `base_hp * random.uniform(...)`/`base_hp * ...` tương ứng ở
# core/dungeon_battle.py::_spawn_enemies() (xem cảnh báo ở docstring đầu file).
MOB_HP_MULT_MIN, MOB_HP_MULT_MAX = 2.5, 3
BOSS_HP_MULT = 8

# Id KHÔNG được phép làm quái/Boss thoát ra — dưới BẤT KỲ hình thức nào (không cả quái
# thường lẫn Boss):
#     - "the index nursefather - rien": cơ chế 2 Phase (Sizzling Wound / Indulgence in
#       Prescripts, xem core/dungeon_battle.py::_check_phase_transition()) tự kích hoạt
#       THUẦN theo HP về 0, ÁP DỤNG CHO CẢ enemy (AI) lẫn player — nếu Rien thoát ra làm
#       quái AI, nó vẫn sẽ tự "hồi sinh" qua 2 Phase y hệt lúc làm Boss Dungeon thường,
#       không hợp ngữ cảnh 1 con quái "Thoát Ra" đơn lẻ ngoài Dungeon.
#     - "the black silence", "angelica", "ryoshu blade" — ⚠️ ĐÃ LOẠI LẠI (trước đây từng
#       "mở lại" cho Đợt Tràn, giờ theo yêu cầu MỚI: loại HẲN khỏi CẢ Dungeon LẪN Đợt Tràn
#       Ô Nhiễm, cả quái thường lẫn Boss). Cả 3 vẫn là id GIỚI HẠN (Limited) — chỉ /equip
#       được nếu đã roll trúng đúng banner Rate-Up của nó, hoặc Owner/Admin/`/grant_beta`
#       (xem cogs/identity.py::RESTRICTED_IDENTITY_KEYS) — quyết định này KHÔNG liên quan
#       gì tới việc chúng có được AI tự roll ra làm quái/Boss hay không, 2 việc tách biệt.
_EXCLUDED_KEYS = {"the index nursefather - rien", "the black silence", "angelica", "ryoshu blade", "the thumb nursefather - rodion"}

# 👹➜💀 Id CHỈ được phép làm BOSS Thoát Ra (is_boss=True), KHÔNG BAO GIỜ được roll vào
# đợt Quái Thoát Ra THƯỜNG (is_boss=False) — mirror ĐÚNG quy ước BOSS_ONLY_KEYS ở
# core/dungeon_battle.py::_spawn_enemies() (Tầng chia hết 5), theo yêu cầu "đợt quái
# thường không được có boss id, còn boss id vẫn là boss id".
#
# "the index nursefather - rien" KHÔNG có mặt ở đây dù bên Dungeon nó CŨNG là
# boss-only — vì ở module này Rien đã bị loại HẲN khỏi CẢ HAI pool từ trước (xem
# _EXCLUDED_KEYS + docstring phía trên: lý do cơ chế 2 Phase không hợp ngữ cảnh 1 con
# "Thoát Ra" đơn lẻ ngoài Dungeon), không liên quan gì tới việc phân biệt mob/boss.
#
# "the black silence", "angelica", "ryoshu blade" KHÔNG còn ở đây nữa (trước đây "the
# black silence"/"ryoshu blade" nằm trong BOSS_ONLY_KEYS) — cả 3 giờ nằm hẳn trong
# _EXCLUDED_KEYS ở trên, loại khỏi CẢ HAI pool luôn, không riêng gì Boss.
BOSS_ONLY_KEYS = {k for k in ("shi faust",) if k in IDENTITY_DB}


def _escaped_mob_pool(is_boss: bool) -> list[str]:
    """Pool random id_key cho 1 đợt Thoát Ra — TÁCH RIÊNG theo `is_boss`:
        - is_boss=True  -> CHỈ random trong BOSS_ONLY_KEYS (đúng "boss id vẫn là boss id").
        - is_boss=False -> random trong toàn bộ IDENTITY_DB, TRỪ _EXCLUDED_KEYS (Rien)
          VÀ TRỪ LUÔN BOSS_ONLY_KEYS (đúng "đợt quái thường không được có boss id").
    Có thể trả về [] nếu pool tương ứng rỗng (VD BOSS_ONLY_KEYS rỗng vì lỡ xoá cả 2 id
    khỏi IDENTITY_DB) — spawn_mobs() bên dưới đã tự xử lý case pool rỗng (trả về [],
    KHÔNG âm thầm rơi về id sai loại)."""
    if is_boss:
        return [k for k in IDENTITY_DB.keys() if k in BOSS_ONLY_KEYS]
    return [k for k in IDENTITY_DB.keys() if k not in _EXCLUDED_KEYS and k not in BOSS_ONLY_KEYS]


def _distribute_weight(amount: int, total_weight: int) -> list[int]:
    """Chia `total_weight` (nguyên) thành đúng `amount` phần nguyên KHÔNG ÂM, chia ĐỀU
    (chênh nhau tối đa 1 điểm) — phần dư (total_weight % amount) dồn cho vài con ĐẦU
    tiên. Tổng luôn CHÍNH XÁC bằng total_weight, KHÔNG làm tròn mất/dư điểm nào (khác
    kiểu chia % từng con rồi round() riêng lẻ, dễ lệch tổng do làm tròn nhiều lần).

    VD amount=7, total_weight=30 -> [5,5,4,4,4,4,4] (tổng vẫn đúng 30). amount=7,
    total_weight=3 (ít hơn cả số quái) -> [1,1,1,0,0,0,0] — vài con mang trọng số 0
    (hạ con đó không trừ gì thêm), nhưng tổng cả đợt vẫn đúng 3, không sai lệch."""
    if amount <= 0:
        return []
    base, remainder = divmod(max(0, total_weight), amount)
    return [base + (1 if i < remainder else 0) for i in range(amount)]


class ChannelMob:
    """1 con quái/Boss ĐANG CHỜ (chưa ai `/apoc_engage`) trong bể chờ của 1 kênh cụ thể
    (bot.apoc_active_mobs[channel_id]) — chỉ là 1 "phiếu mô tả" (tên + id_key + is_boss),
    KHÔNG tự giữ HP/state chiến đấu nữa (xem docstring đầu file).

    `escape_weight_override`: trọng số THẬT của con này khi bị hạ (xem
    spawn_mobs(total_weight=...)) — chia ra từ ĐÚNG `contribution` (số điểm đã cộng vào
    escaped_count) của đợt Spawn sinh ra nó, để dọn sạch cả đợt luôn trừ ĐÚNG BẰNG số đã
    cộng lúc spawn (không dùng trọng số cố định 1/5 nữa, xem docstring MOB_ESCAPE_WEIGHT/
    BOSS_ESCAPE_WEIGHT_KILL ở trên — 2 hằng số đó giờ CHỈ còn là fallback khi không có
    total_weight, VD gọi spawn_mobs() thủ công/test không truyền total_weight)."""

    def __init__(self, name: str, is_boss: bool, identity_key: str, escape_weight_override: int | None = None):
        self.name = name
        self.is_boss = is_boss
        self.identity_key = identity_key
        self._escape_weight_override = escape_weight_override

    @property
    def escape_weight(self) -> int:
        if self._escape_weight_override is not None:
            return self._escape_weight_override
        return BOSS_ESCAPE_WEIGHT_KILL if self.is_boss else MOB_ESCAPE_WEIGHT


def spawn_mobs(amount: int, is_boss: bool, total_weight: int | None = None) -> list["ChannelMob"]:
    """Tạo `amount` con quái/Boss THẬT (mỗi con random 1 Identity thật trong
    IDENTITY_DB, trừ các id bị loại ở _EXCLUDED_KEYS) — Cog gọi hàm này ngay khi 1 đợt
    Spawn cần sinh quái (xem cogs/apocalypse.py::_spread_spawn_to_channels()).

    `total_weight` (MỚI): tổng trọng số escaped_count của CẢ đợt (= `contribution` mà
    core/world_event.py::roll_spawn_batch() vừa cộng vào escaped_count lúc spawn) — được
    chia ĐỀU cho `amount` con qua _distribute_weight() rồi gắn vào TỪNG con
    (escape_weight_override), thay vì mỗi con tự tính trọng số cố định 1 (mob)/5 (boss)
    như trước. Nhờ vậy dọn sạch TOÀN BỘ quái/Boss của 1 đợt Spawn sẽ trừ escaped_count
    ĐÚNG CHÍNH XÁC bằng số điểm đợt đó đã cộng vào — không còn tình trạng dọn sạch xong
    thanh Tận Thế vẫn còn dư (trọng số cố định cũ luôn nhỏ hơn nhiều so với contribution
    thật, vốn được tính theo % threshold chứ không phải theo đầu con).

    `total_weight=None` (mặc định, giữ tương thích ngược): rơi về trọng số cố định cũ
    qua ChannelMob.escape_weight fallback — dùng cho test/gọi thủ công không cần khớp
    với 1 đợt Spawn cụ thể nào."""
    pool = _escaped_mob_pool(is_boss)
    if not pool:
        return []
    label = "Boss Thoát Ra" if is_boss else "Quái Thoát Ra"
    weights = _distribute_weight(amount, total_weight) if total_weight is not None else None
    mobs = []
    for i in range(max(0, amount)):
        id_key = random.choice(pool)
        weight = weights[i] if weights is not None else None
        mobs.append(ChannelMob(
            f"{label} #{i + 1} ({IDENTITY_DB[id_key].name})", is_boss, id_key,
            escape_weight_override=weight,
        ))
    return mobs


def build_dungeon_enemies(mobs: list["ChannelMob"]) -> dict:
    """Chuyển `mobs` (bể chờ của 1 kênh) thành đúng cấu trúc `DungeonRun.enemies` mà
    core/dungeon_battle.py hiểu — dùng làm `custom_enemies=` khi khởi tạo DungeonRun
    (xem cogs/apocalypse.py::apoc_engage()). HP nhân theo ĐÚNG công thức Dungeon thật
    (xem MOB_HP_MULT_MIN/MAX, BOSS_HP_MULT ở trên). Mỗi entry có thêm key
    "apoc_escape_weight" (KHÔNG có ở quái Dungeon thường) để cogs/combat.py biết trừ
    bao nhiêu escaped_count khi con đó chết."""
    from core.boss_parts import build_part_entries, has_body_parts

    enemies = {}
    next_id = 1  # đánh số LIÊN TỤC qua mọi mob (KHÔNG dùng lại `i` của enumerate, vì
    # 1 Boss có Phần Thân sẽ "ăn" thêm vài eid kế tiếp trước khi tới mob tiếp theo).
    for mob in mobs:
        identity = IDENTITY_DB[mob.identity_key]
        base_hp = get_max_hp(identity)
        hp = base_hp * BOSS_HP_MULT if mob.is_boss else int(base_hp * random.uniform(MOB_HP_MULT_MIN, MOB_HP_MULT_MAX))
        main_id = next_id
        next_id += 1
        enemies[main_id] = {
            "name": mob.name,
            "identity": identity,
            "equip_key": mob.identity_key,
            "hp": hp,
            "max_hp": hp,
            "sanity": 0,
            "phase": 1,
            "sub_phase": 1,
            "dice": 2 if mob.is_boss else 1,
            "status": {"burn": 0, "bleed": 0, "tremor": 0},
            "action": None,
            "target_id": None,
            "clash_cooldown": 0,
            "block_debuff_stacks": 0,
            "ranged_form": False,
            "apoc_escape_weight": mob.escape_weight,
            # ⚠️ THÊM MỚI: lưu is_boss TƯỜNG MINH thay vì để mobs_from_dungeon_enemies()
            # suy ngược từ apoc_escape_weight — từ khi spawn_mobs(total_weight=...) chia
            # trọng số ĐỀU theo contribution thật, 1 Boss có thể mang escape_weight NHỎ
            # HƠN BOSS_ESCAPE_WEIGHT_KILL (VD đợt spawn contribution thấp) hoặc 1 quái
            # thường mang escape_weight CAO HƠN nó (VD contribution cao mà amount ít) —
            # suy is_boss qua ngưỡng cố định cũ sẽ SAI trong 2 case này. Cờ này là NGUỒN
            # THẬT duy nhất, không suy đoán.
            "apoc_is_boss": mob.is_boss,
        }

        # 🦾 Boss thoát ra từ Đợt Tràn CŨNG có Phần Thân y hệt Boss Dungeon thường (Tầng
        # chia hết 5) — áp dụng cho TẤT CẢ Boss có khai báo trong
        # core/boss_parts.py::BOSS_BODY_PARTS, không riêng gì đường vào Dungeon thường.
        if mob.is_boss and has_body_parts(mob.identity_key):
            part_entries = build_part_entries(mob.identity_key, enemies[main_id], main_id=main_id, start_id=next_id)
            enemies.update(part_entries)
            next_id += len(part_entries)

    return enemies


def mobs_from_dungeon_enemies(enemies: dict) -> list["ChannelMob"]:
    """Dựng lại 1 bể chờ (list[ChannelMob]) từ `enemies` (dict CÒN SỐNG SÓT — HP>0 — của
    1 DungeonRun.enemies, is_apoc_encounter=True) — dùng khi người chơi `/apoc_flee`
    (chạy trốn) khỏi 1 Đợt Tràn đang đánh dở: quái/Boss CHƯA bị hạ KHÔNG biến mất, mà
    quay lại đúng trạng thái "đứng chờ" ban đầu (bot.apoc_active_mobs[channel_id]) —
    thôi tấn công ai (bể chờ không có AI/lượt đánh, xem docstring đầu file), tiếp tục
    chờ `/apoc_engage` mới hoặc bị tick_apoc_waiting_pools() tự chọn nạn nhân ngẫu nhiên
    sau WAIT_ENGAGE_SECONDS giây (y hệt 1 đợt Spawn bình thường chưa ai đụng tới).

    Suy `is_boss` theo TỪNG con, đọc THẲNG cờ "apoc_is_boss" đã lưu sẵn trên entry (xem
    build_dungeon_enemies()) — KHÔNG còn suy qua ngưỡng "apoc_escape_weight >=
    BOSS_ESCAPE_WEIGHT_KILL" như trước (từ khi spawn_mobs(total_weight=...) chia trọng
    số ĐỀU theo contribution thật, ngưỡng cố định đó không còn đáng tin — 1 Boss có thể
    mang weight thấp hơn 5, 1 mob thường có thể mang weight cao hơn 5). Entry CŨ (hiếm,
    trước bản cập nhật này) thiếu "apoc_is_boss" -> fallback về đúng heuristic cũ để
    không crash, an toàn cho dữ liệu tồn tại từ trước khi field này ra đời. Đọc theo
    TỪNG con (không phải 1 cờ apoc_is_boss_wave DUY NHẤT cho cả trận), để đúng CẢ trường
    hợp hiếm bể chờ gốc từng pha trộn quái thường lẫn Boss trước khi engage — KHÔNG tự
    "hồi máu" hay đổi Identity,
    chỉ giữ lại đúng tên + is_boss + identity_key của những con CÒN SỐNG lúc chạy trốn.

    Chỉ nhận entry HP > 0 — quái ĐÃ bị hạ trong lúc đánh dở dĩ nhiên không quay lại bể
    chờ. Trả về [] nếu không còn con nào sống (Cog tự quyết định không tạo bể chờ rỗng)."""
    mobs = []
    for entry in enemies.values():
        if entry.get("hp", 0) <= 0:
            continue
        # 🦾 Phần Thân (Cánh Tay Trái/Phải...) KHÔNG phải 1 mob độc lập — chỉ là 1 vùng
        # thân của thân chính (parent_id) — bỏ qua khi dựng lại bể chờ, nếu không sẽ
        # nhân đôi/ba số "con" đang chờ dù thực chất vẫn là ĐÚNG 1 Boss (xem
        # core/boss_parts.py). Thân chính còn sống thì lúc `/apoc_engage` lại,
        # build_dungeon_enemies() sẽ TỰ tạo lại Phần Thân mới (đầy HP) cho nó.
        if entry.get("is_boss_part"):
            continue
        identity_key = entry.get("equip_key")
        if identity_key is None:
            continue
        if "apoc_is_boss" in entry:
            is_boss = entry["apoc_is_boss"]
        else:
            # Fallback cho entry CŨ (trước khi có field "apoc_is_boss") — giữ nguyên
            # heuristic cũ, chỉ còn dùng cho dữ liệu tồn tại từ trước bản cập nhật này.
            is_boss = entry.get("apoc_escape_weight", MOB_ESCAPE_WEIGHT) >= BOSS_ESCAPE_WEIGHT_KILL
        mobs.append(ChannelMob(entry.get("name", identity_key), is_boss, identity_key))
    return mobs


def total_escape_weight(mobs: list["ChannelMob"]) -> int:
    """Tổng trọng số escaped_count của TOÀN BỘ mobs trong 1 bể chờ — dùng để hiển thị
    trước khi engage (VD '/apoc_status' báo "kênh này đang có X con, tổng trừ Y nếu dọn
    sạch"), KHÔNG dùng để trừ trực tiếp (việc trừ thật chỉ xảy ra khi con đó CHẾT THẬT
    trong trận, xem cogs/combat.py)."""
    return sum(m.escape_weight for m in mobs)

_EXCLUDED_KEYS = set(_EXCLUDED_KEYS) | {"garion", "vergilius", "color fixer - kali"}   # storyteller: không bao giờ làm quái