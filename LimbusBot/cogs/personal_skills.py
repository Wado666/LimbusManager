"""cogs/personal_skills.py

Cog GỘP — thay thế HOÀN TOÀN cả bản `/kynang` roleplay cũ LẪN 8 lệnh `/duel_*` của
`cogs/personal_skill_duel.py` (file đó đã bị gỡ khỏi main.py, có thể xoá hẳn khỏi repo).

===================================================================
TẠI SAO GỘP — và vì sao ĐỔI TÊN 4 lệnh combat:
===================================================================
`cogs/combat.py` (PvP Identity `/fight`) đã được chuyển 14 lệnh hybrid -> prefix `!`
thuần (bot chạm trần 100 Slash Command) — trong đó CÓ SẴN `!attack`, `!block`,
`!evade`, `!focus`, `!surrender` cho hệ Limbus. Nếu hệ Đấu Ma Pháp này dùng lại ĐÚNG
những tên đó, discord.py sẽ crash lúc nạp Cog (`CommandRegistrationError` — 2 Cog cùng
đăng ký 1 tên lệnh prefix). Vì vậy 5 hành động combat ở ĐÂY dùng tên NGẮN, KHÔNG trùng:

    !atk    — Đánh Thường tay không (KHÔNG tốn Mana), cần @mention mục tiêu.
    !thu    — Thế Thủ / Block (giảm 50% sát thương đòn tới).
    !ne     — Né Tránh / Evade (50% né sạch đòn tới).
    !tap    — Tụ Lực / Focus (+50% dmg đòn tấn công KẾ TIẾP của chính mình).
    !thua   — Đầu hàng — CHỈ dùng được khi Sinh Mệnh Tuần < 5% trần.

`/kynang` (hybrid, giữ `/` — ngân sách Slash đã dư ra 14 slot sau khi chuyển
combat.py) là lệnh DUY NHẤT để thi triển Kỹ Năng Cá Nhân — không còn `/duel_skill`
riêng. Logic tự rẽ nhánh theo ĐÚNG dữ liệu Kỹ Năng:

    - element == "water"  -> LUÔN gây hiệu ứng THẬT (tốn Mana, trừ/hồi Sinh Mệnh Tuần
      thật qua core/personal_skill_duel.py) — KỂ CẢ ngoài 1 "trận" nào đã khai báo
      trước, đúng yêu cầu "gây sát thương thật kể cả khi ở ngoài trận". Nhắm vào ai đó
      tự động đưa CẢ 2 vào trạng thái "đang combat" (bot.personal_combat_active) — họ
      có quyền đánh trả NGAY bằng !atk/`/kynang` khác, KHÔNG cần bước "chấp nhận" nào.
    - element khác "water" -> CHƯA có bảng cân bằng thật (đúng giới hạn đã ghi trong
      core/personal_skill_duel.py) -> chỉ DIỄN (roleplay): 2 embed Kích Hoạt/Hiệu Ứng,
      KHÔNG tốn Mana, KHÔNG gây sát thương thật — giữ NGUYÊN hành vi bản `/kynang` cũ
      cho các hệ này.

===================================================================
MÔ HÌNH COMBAT N-NGƯỜI (KHÔNG còn khái niệm "cặp đấu"):
===================================================================
`bot.personal_combat_active: set[user_id]` — CHỈ để biết "ai đang/đã từng dính combat
gần đây" (phục vụ điều kiện `!thua` + dọn dẹp lúc KO), KHÔNG dùng để CHẶN hành động —
BẤT KỲ ai cũng `!atk`/`/kynang` nhắm bất kỳ ai khác, bất kỳ lúc nào, không cần "đối
thủ cố định" hay bước thách đấu/chấp nhận nào — teammate hay không hoàn toàn do người
chơi tự quyết định qua việc CÓ nhắm đánh nhau hay không, module không áp đặt.

KO (Sinh Mệnh Tuần cạn) -> CHỈ rút ĐÚNG người đó khỏi personal_combat_active + dọn
sạch Thế Thủ/Tụ Lực/Ướt Sũng/Đóng Băng của riêng họ (core/personal_skill_duel.py::
clear_duel_transient_state()) + đồng bộ role Đã Chết — KHÔNG có khái niệm "người
thắng" theo cặp vì 1 người có thể đang bị nhiều người đánh cùng lúc.

✅ Vị Trí/Khoảng Cách 3D (phương án "b") — ĐÃ wiring: core/field_position.py vốn đã
thuần N-người sẵn (distance_3d()/resolve_move() nhận thẳng 1 field_state, KHÔNG hề giả
định "đối thủ" cố định nào — không cần sửa gì ở file đó). Lớp quản lý vị trí MỚI ở
ĐÂY (bot.personal_field_positions: dict[user_id, field_state], resolve_channel_map(),
get_field_state(), _check_range()) chỉ áp dụng cho kênh Discord có tên KHỚP 1
channel_key trong data/channel_maps.py — kênh khác (không khớp) coi như không có bản
đồ, combat ở đó LUÔN "trong tầm" như trước (KHÔNG bắt buộc mọi kênh phải có map).
`!move` (mới) di chuyển; `!vitri` (mới) xem vị trí không tốn lượt; !atk/`/kynang`
(subtype gây sát thương) tự kiểm tra khoảng cách ≤ tầm THẬT (FIELD_ATTACK_RANGE cận chiến / FIELD_RANGED_RANGE tầm xa,
CẢ 2 lấy từ core/babel_tower.py — đồng bộ với Tháp Zenith) trước khi đánh.
Kỹ Năng di chuyển (water_walking, dash...) tự áp buff qua fp.apply_move_buff() ngay khi
cast qua `/kynang`, BẤT KỂ element — CỘNG THÊM lên hiệu ứng gốc, không thay thế.
Ánh xạ kênh Discord -> channel_key dùng ĐÚNG config.FIELD_CHANNEL_IDS (đã có sẵn trong
config.py, Admin điền FIELD_CHANNEL_<KEY>_ID vào .env) — tra theo channel.id THẬT,
xem resolve_channel_map().

✅ QUYỀN SỞ HỮU Kỹ Năng — `bot.player_personal_skills: dict[user_id, set[skill_key]]`
— ĐÃ thêm vào core/storage.py (_serialize()/load_state()), sống sót qua restart giống
player_collection. Owner (config.CREATOR_ID) và Admin server bỏ qua kiểm tra sở hữu,
giống ĐÚNG quy ước cogs/id_give.py.

🔮 KHỐI CẦU PHA LÊ THẨM ĐỊNH (`!cham_qua_cau`) — nghi lễ 1 LẦN/người, chỉ dùng được ở
4 kênh Sảnh Thẩm Định (Rừng Phù Thủy/Lâu Đài Hoàng Gia/Tháp Đôi/Thánh Đường, tái dùng
config.FIELD_CHANNEL_IDS có sẵn) — random 1..16 nguyên tố theo 4 nhóm rarity
(Common/Legendary/Mythical/Thần Cấp không tên), tự cấp TOÀN BỘ Skill Sơ Cấp của mỗi
nguyên tố trúng được. `bot.player_awakened_elements` (persist) dùng luôn làm cờ "đã
thẩm định chưa". Xem khối docstring "KHỐI CẦU PHA LÊ" trước class Cog để biết đầy đủ
mô hình xác suất + danh sách nguyên tố từng nhóm.

⚠️ (Đã sửa) personal_field_positions (Vị Trí 3D) TỪ BẢN NÀY ĐÃ persist qua
core/storage.py (_serialize()/load_state()) — vị trí/bản đồ đang đứng sống sót qua
restart, KHÔNG còn tự spawn lại từ góc bản đồ mỗi lần bot khởi động lại. `_field_positions()`
bên dưới CHỦ Ý dùng `hasattr()` để CHỈ khởi tạo rỗng nếu chưa tồn tại — an toàn với dữ
liệu đã nạp sẵn từ load_state() (KHÔNG ghi đè mất), y hệt pattern player_collection/
player_currency. personal_combat_active VẪN CỐ Ý KHÔNG persist — trạng thái tạm thời
trong lúc đấu, cùng nhóm với duel_defense_state/duel_soaked_stacks (mất khi bot
restart là chấp nhận được, xem ghi chú ở core/storage.py).
"""
import asyncio
import logging
import os
import random
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations

# 📝 Logger RIÊNG cho module này — dùng để GHI LẠI (không phải hiện lên Discord) mọi
# lỗi/ngoại lệ BẤT NGỜ xảy ra trong lúc !cham_qua_cau_a chạy NỀN nhiều giờ (VD lỗi lạ
# từ 1 luồng numpy, lỗi thread pool) — QUAN TRỌNG vì Admin CÓ THỂ đang ngủ/vắng mặt lúc
# lỗi xảy ra (đúng tình huống đã gặp thật), nên KHÔNG thể chỉ dựa vào tin nhắn Discord
# để biết chuyện gì đã xảy ra — dòng log này giúp tra lại SAU KHI thức dậy (xem log
# file/console của bot) mà không cần lỗi phải hiện NGAY lúc đó mới biết được.
_log = logging.getLogger(__name__)

# 🚀 numpy — OPTIONAL, dùng để QUÉT HÀNG LOẠT (vectorized) cho !cham_qua_cau_a khi tổ
# hợp Admin ép quá hiếm (cần hàng triệu/trăm triệu lượt roll mới trúng) — xem
# _draw_fated_elements_matching_exact() bên dưới để biết cách dùng. KHÔNG bắt buộc:
# nếu môi trường chạy bot CHƯA cài numpy (`pip install numpy`), toàn bộ tính năng vẫn
# hoạt động y hệt bằng đường vòng lặp thuần Python cũ (chậm hơn nhiều, nhưng không
# crash) — HAS_NUMPY bên dưới là cờ để 2 nhánh code tự chọn đường phù hợp.
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    np = None
    HAS_NUMPY = False

# 🛡️ psutil — OPTIONAL, dùng để GIÁM SÁT AN TOÀN hệ thống (RAM khả dụng) trong lúc
# !cham_qua_cau_a chạy đa luồng kéo dài (có thể hàng giờ liên tục) — xem
# _system_safety_reason() bên dưới. KHÔNG bắt buộc: nếu môi trường chạy bot CHƯA cài
# psutil (`pip install psutil`), tính năng giám sát này ĐƠN GIẢN KHÔNG hoạt động (luôn
# coi là an toàn), KHÔNG crash/KHÔNG chặn tính năng chính — giống cách HAS_NUMPY hoạt
# động ở trên (optional, có thì dùng, không có thì bỏ qua nhánh đó).
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    psutil = None
    HAS_PSUTIL = False

# 🧵 ĐA LUỒNG cho đường numpy — CHỈ có ích ở ĐÂY vì lý do đặc biệt: Python có GIL
# (Global Interpreter Lock) khiến code Python THUẦN chạy đa luồng KHÔNG tăng tốc
# CPU-bound thật (luồng B luôn phải đợi luồng A nhả GIL) — nhưng numpy, khi tính toán
# trên mảng lớn (np.random.binomial()/np.random.choice() trong _numpy_batch_scan()),
# TỰ NHẢ GIL trong lúc chạy phần lõi C, để các luồng khác được CPU thật sự chạy song
# song trên nhiều core. Vì vậy ThreadPoolExecutor (thread thật, KHÔNG phải
# multiprocessing) là lựa chọn ĐÚNG ở đây: nhẹ hơn multiprocessing (không tốn chi phí
# serialize dữ liệu qua ranh giới process), tận dụng đúng phần "nhả GIL" của numpy.
#
# Số luồng = os.cpu_count() (tự động theo máy chủ thật, KHÔNG hard-code) — nếu
# CHƯA cài numpy (HAS_NUMPY=False), executor này ĐƠN GIẢN KHÔNG được tạo/dùng tới
# (đường thuần Python cũ vẫn chạy 1 luồng như trước — GIL không nhả nên đa luồng
# không giúp gì cho nó, thêm executor chỉ tốn tài nguyên vô ích).
# 🖥️ CHỪA LẠI LÕI CHO HỆ ĐIỀU HÀNH — os.cpu_count() đếm CẢ luồng dành cho hệ thống,
# nếu dùng HẾT 100% cho việc quét (chạy KHÔNG NGHỈ, có thể liên tục hàng giờ nếu Admin
# ép tổ hợp hiếm/quên bấm Huỷ) sẽ khiến máy chủ KHÔNG CÒN tài nguyên xử lý việc khác
# (hệ điều hành, driver, các tác vụ nền khác) -> rủi ro treo máy/màn hình đăng nhập khi
# máy cố Sleep/Wake giữa lúc CPU đang bị chiếm dụng hoàn toàn (đã xảy ra thật, xem thảo
# luận đã chốt với người dùng). RESERVED_CORES_FOR_SYSTEM lõi LUÔN được chừa lại,
# KHÔNG đưa vào NUMPY_SCAN_WORKERS — tối thiểu vẫn giữ 1 luồng để tính năng còn hoạt
# động được trên máy ít lõi.
RESERVED_CORES_FOR_SYSTEM = 2
NUMPY_SCAN_WORKERS = max(1, (os.cpu_count() or 1) - RESERVED_CORES_FOR_SYSTEM)
_numpy_scan_executor: ThreadPoolExecutor | None = (
    ThreadPoolExecutor(max_workers=NUMPY_SCAN_WORKERS, thread_name_prefix="cham_qua_cau_scan")
    if HAS_NUMPY else None
)

# ⚠️ BUG ĐÃ SỬA — RNG ĐỘC LẬP CHO MỖI LUỒNG:
# np.random.binomial()/np.random.choice() (hàm module-level) dùng CHUNG 1 RandomState
# TOÀN CỤC của numpy — RandomState này có 1 KHOÁ (lock) nội bộ để bảo vệ state dùng
# chung mỗi khi có lệnh gọi làm thay đổi state (MỌI lệnh random đều làm vậy). Khi 20
# luồng cùng gọi np.random.* đồng thời, cả 20 luồng phải XẾP HÀNG chờ đúng 1 khoá đó —
# tranh chấp khoá (lock contention) này ĐỦ NẶNG để làm chậm hơn cả chạy 1 luồng, đúng
# như benchmark thực tế đo được (~13 triệu lượt/giây với 20 luồng, THẤP HƠN mức ước
# tính ~20 triệu/giây của 1 luồng) — đa luồng phản tác dụng vì lý do NÀY, không phải
# vì numpy không nhả GIL (numpy vẫn nhả GIL đúng như dự tính, nhưng nhả GIL không có
# nghĩa gì nếu vẫn phải chờ 1 khoá RIÊNG khác ở tầng numpy).
#
# FIX: mỗi luồng dùng 1 `np.random.Generator` ĐỘC LẬP (numpy Generator API mới, KHÔNG
# chia sẻ state/khoá với nhau lẫn với RandomState toàn cục) — sinh qua
# `np.random.SeedSequence().spawn(N)` để đảm bảo N luồng chuỗi ngẫu nhiên KHÔNG trùng/
# tương quan nhau (đây là cách numpy CHÍNH THỐNG khuyến nghị cho random đa luồng, xem
# "Parallel Random Number Generation" trong docs numpy). Không còn khoá chung nào để
# tranh chấp -> throughput tăng tuyến tính thật theo số luồng.
_numpy_scan_rngs: list = (
    [np.random.default_rng(seed) for seed in np.random.SeedSequence().spawn(NUMPY_SCAN_WORKERS)]
    if HAS_NUMPY else []
)

import discord
from discord.ext import commands
from discord import app_commands

import config
from config import COLOR_EQUIP, CREATOR_ID
from data.personal_skills import (
    PERSONAL_SKILLS, CATEGORY_ORDER, CATEGORY_DISPLAY_NAMES, ELEMENT_DISPLAY_NAMES,
    get_skill_by_name, skills_by_category, is_combat_skill, get_circle_image,
    get_circle_images, elements_display, has_element,
)
from core import personal_skill_duel as duel
from core import user_level
from core import economy
from core import field_position as fp
from core import map_gates
from core.field_map_render import render_field_map
from data.channel_maps import CHANNEL_MAPS, GUILD_HALL_AREA_KEYS, DUMMY_MAP_KEY, DUMMY_ZONE_LABEL
from core.hardcore_roles import sync_dead_role_for_member, announce_hardcore_death
from core.storage import save_state
from core.ui_helpers import add_field_chunked
from core import babel_tower
from core import babel_realtime_boss
from core import guild_hall as gh
from core import duel_dummy as dummy
from core import weapon_skills as wskill
from core import stamina as core_stamina
from core import injury_status  # 🩸 Thương Tổn DOT (dòng cảnh báo trong embed kết quả đòn)
from data.injury_status import injury_display_name, SEVERITY_DISPLAY

COLOR_KYNANG = COLOR_EQUIP
FROZEN_ATTACK_ACTIONS = {"atk", "kynang"}  # chỉ để hiển thị log — consume_frozen() tự
                                             # chặn cả 2 nơi gọi độc lập, không dùng set
                                             # này để rẽ nhánh logic gì.

# 3 category coi là "Ma Pháp" theo đúng 8 nhóm phân loại của data/personal_skills.py
# (title/physical/swordsmanship KHÔNG tính) — dùng cho !kynang_give_all.
MAGIC_RELATED_CATEGORIES = frozenset({"magic", "hybrid", "divine"})

# =================================================================
# 🗺️ VỊ TRÍ/KHOẢNG CÁCH 3D (phương án "b") — N vị trí ĐỘC LẬP, KHÔNG theo cặp cố
# định. core/field_position.py đã sẵn N-người (distance_3d()/resolve_move() nhận
# thẳng 1 field_state, không giả định "đối thủ" nào) — phần MỚI ở đây chỉ là lớp quản
# lý "user_id -> field_state hiện tại" + wiring vào !atk/`/kynang`/!move.
#
# ⚠️ CHỈ áp dụng cho kênh CÓ bản đồ ĐÃ ĐƯỢC ADMIN CẤU HÌNH (resolve_channel_map() tra
# đúng config.FIELD_CHANNEL_IDS — ĐÃ có sẵn trong config.py, Admin điền
# FIELD_CHANNEL_<KEY>_ID vào .env cho từng channel_key, xem docstring ở đó) — kênh
# chưa cấu hình coi như KHÔNG có Vị Trí gì cả, combat ở đó LUÔN "trong tầm" (giữ
# NGUYÊN hành vi trước khi có hệ này, đúng quyết định đã chốt).
# =================================================================
# 🔗 ĐỒNG BỘ TUYỆT ĐỐI VỚI THÁP ZENITH — 2 hằng số này LẤY THẲNG từ core/babel_tower.py
# (KHÔNG còn số riêng 2/6 như trước), nên sửa MELEE_RANGE/RANGED_RANGE ở đó là Đấu Ma
# Pháp TỰ động theo, 2 chế độ không bao giờ lệch tầm nhau nữa.
FIELD_ATTACK_RANGE = babel_tower.MELEE_RANGE     # bước — tầm CẬN CHIẾN (Kề Sát): Đánh Thường
                                                  # tay không/vũ khí cận chiến, và Skill KHÔNG
                                                  # khai "range" hoặc khai "melee".
FIELD_RANGED_RANGE = babel_tower.RANGED_RANGE    # bước — tầm XA: Skill có "range": "ranged",
                                                  # Skill AOE, Đánh Thường của vũ khí tầm xa.
                                                  # ⚠️ distance_3d() là khoảng cách Euclid, nên
                                                  # tầm cận chiến 1.0 KHÔNG với tới ô chéo
                                                  # (√2 ≈ 1.41) — y hệt Tháp Zenith.


def skill_ignores_range(skill_data: dict | None) -> bool:
    """True nếu Skill khai cờ `"ignore_range": True` (ULTIMATE bất chấp khoảng cách —
    hiện chỉ Katana Skill 10 "Nhục Trảm Cốt Đoạn"). Nơi thi triển Skill Vũ Khí (PvP +
    Tháp Zenith) gọi hàm này với skill GỐC (data/weapon_skills.py) TRƯỚC khi kiểm tầm và
    bỏ qua cửa tầm nếu True. ⚠️ Truyền skill gốc, KHÔNG truyền kết quả
    wskill.skill_data_for_babel() — hàm đó có thể không giữ lại cờ tuỳ biến này."""
    return bool(skill_data and skill_data.get("ignore_range"))


def field_range_for_skill(skill_data: dict | None) -> float:
    """Tầm đánh PvP THẬT của 1 Kỹ Năng — "ranged" dùng FIELD_RANGED_RANGE, MỌI trường
    hợp khác (field thiếu, giá trị lạ, hoặc skill_data None) mặc định về
    FIELD_ATTACK_RANGE. Cùng 1 field "range" với core/babel_tower.py::
    skill_effective_range(), và giờ CÙNG số bước với nó (xem 2 hằng số ở trên).

    🌀 SKILL AOE (`target_mode == "aoe"`) luôn tính là tầm XA: cả 19 Skill AOE hiện có
    KHÔNG khai field "range" (vì ở Tháp Zenith AOE quét cả tầng, không cần tầm) — nếu để
    rơi về mặc định cận chiến, bán kính AOE trong PvP sẽ teo còn 1 bước (gần như vô
    dụng). Dùng FIELD_RANGED_RANGE làm bán kính gom mục tiêu cho AOE.

    Skill Vũ Khí: nơi gọi truyền `wskill.skill_data_for_babel(skill)` (đã điền sẵn
    "range" theo lớp vũ khí) — KHÔNG truyền skill gốc."""
    if skill_data is not None:
        if skill_data.get("range") == "ranged" or skill_data.get("target_mode") == "aoe":
            return FIELD_RANGED_RANGE
    return FIELD_ATTACK_RANGE


def field_range_for_basic_attack(bot, user_id: int) -> float:
    """Tầm ĐÁNH THƯỜNG (`!atk`) của `user_id` theo vũ khí ĐANG cầm — Cung/Nỏ/Phi Luân/
    Quạt Chiến (và Phép) -> FIELD_RANGED_RANGE, còn lại (kể cả tay không) ->
    FIELD_ATTACK_RANGE. Luật "lớp nào là tầm xa" nằm ở core/weapon_skills.py::
    weapon_class_is_ranged() (nguồn duy nhất, dùng chung với Skill Vũ Khí)."""
    if wskill.equipped_basic_attack_range(bot, user_id) == "ranged":
        return FIELD_RANGED_RANGE
    return FIELD_ATTACK_RANGE


def quang_toc_active(bot, user_id: int) -> bool:
    """☀️ QUANG TỐC TRẢM (Kiếm Thuật Siêu Cấp — data/sword_path_stage4.py): True nếu `user_id` đã Siêu Cấp VÀ
    thức tỉnh QTT ở trường phái kiếm đang cầm. Khi True: Đánh Thường (kể cả tụ lực) và Skill Vũ Khí kiếm
    BẤT CHẤP KHOẢNG CÁCH ở PvP / Tháp Zenith / Ma Nộm (gate tầm ở các nơi gọi dưới đây tự bỏ qua).
    ⚠️ Lớp vũ khí đang cầm lấy qua wskill.equipped_weapon_class() NẾU core/weapon_skills.py có hàm này;
    không có -> coi như 'không rõ' và chỉ cần BẤT KỲ trường phái kiếm đủ điều kiện (xem quang_toc_active
    trong data/sword_path_stage4.py). Mọi lỗi -> False (an toàn, giữ nguyên luật tầm cũ)."""
    try:
        from core import sword_path as _swp
        from data import sword_path_stage4 as _s4
        rec = _swp.get_record(bot, user_id, create=False)
        if not rec:
            return False
        getter = getattr(wskill, "equipped_weapon_class", None)
        equipped = getter(bot, user_id) if callable(getter) else None
        if not _s4.quang_toc_active(rec, equipped):
            return False
        # Dưới QTT_MIN_MANA_PCT trần mana thì không kích hoạt (khớp core/sword_path.py::qtt_state) — áp cho CẢ
        # xoá tầm đánh và nhân bước chân, không chỉ sát thương/xuyên phòng thủ.
        mana_now, mana_cap = user_level.get_mana(bot, user_id)
        return _s4.quang_toc_mana_ok(mana_now, mana_cap)
    except Exception:
        return False


def qtt_charged_mult(bot, user_id: int) -> float:
    """⚡ Hệ số Đánh Thường TỤ LỰC (Focus) của Quang Tốc Trảm (QTT_BASIC_ATTACK_CHARGED_MULT); 1.0 nếu không dùng được QTT.
    Nhánh PvP đã tự áp trong core/personal_skill_duel.py::_resolve_incoming; hàm này cho nhánh Tháp Zenith."""
    try:
        from data import sword_path_stage4 as _s4
        return _s4.QTT_BASIC_ATTACK_CHARGED_MULT if quang_toc_active(bot, user_id) else 1.0
    except Exception:
        return 1.0


def _sync_quang_toc_move(bot, user_id: int, state: dict) -> None:
    """Gắn field_state["quang_toc_move_mult"] (core/field_position.py::move_budget_this_turn đọc) TRƯỚC mỗi
    lần di chuyển: QTT_MOVE_SPEED_MULT nếu đang dùng được Quang Tốc Trảm, ngược lại 1.0."""
    try:
        from data import sword_path_stage4 as _s4
        state["quang_toc_move_mult"] = _s4.QTT_MOVE_SPEED_MULT if quang_toc_active(bot, user_id) else 1.0
    except Exception:
        state["quang_toc_move_mult"] = 1.0


def basic_attack_range_skill_data(bot, user_id: int) -> dict | None:
    """`skill_data` GIẢ chỉ để tra TẦM ở core/babel_tower.py::player_can_hit_mob() cho
    Đánh Thường (`!atk`) trong Tháp Zenith: {"range": "ranged"} nếu đang cầm vũ khí tầm
    xa, None (= cận chiến) nếu không. ⚠️ CHỈ truyền vào player_can_hit_mob() — KHÔNG
    truyền vào resolve_player_hit_on_mob(skill_data=...): ở đó `skill_data is None` mới
    nghĩa là "Đánh Thường" (mọi vũ khí cộng dmg cố định, xem core/equipment.py)."""
    if wskill.equipped_basic_attack_range(bot, user_id) == "ranged":
        return {"range": "ranged"}
    return None


# 📡 ĐỊNH VỊ TẦM (MỚI) — mỗi lần `!move`/`!vitri` (PvP) liệt kê TỪNG người khác cùng bản đồ:
# khoảng cách + dấu "trong tầm" nếu người đó nằm trong tầm với của bạn. CỐ Ý chỉ nói chung
# "trong tầm", KHÔNG nêu là Đánh Thường hay Skill tầm xa — tầm với = 11 nếu bạn có BẤT KỲ
# cách đánh tầm xa nào (wskill.has_ranged_option()), ngược lại 1. Người chơi hiện dấu này
# rồi tự biết đòn nào dùng được.
RANGE_LIST_MAX_ROWS = 10  # tối đa số dòng hiện ra (gần nhất trước) — map đông không tràn embed.


def _range_status_text(guild, bot, chan_map, me, my_state: dict) -> str | None:
    """Chuỗi cho 1 embed field: mỗi dòng = 1 người KHÁC đang đứng cùng `chan_map`, sắp gần ->
    xa. None nếu không còn ai khác trên bản đồ (không cần hiện field). Bỏ qua ai không còn
    trong guild (giống _players_on_map())."""
    if guild is None:
        return None
    reach = wskill.user_attack_reach(bot, me)
    rows = []
    for uid, state in _field_positions(bot).items():
        if uid == me.id or state.get("channel_key") != chan_map.map_key:
            continue
        member = guild.get_member(uid)
        if member is None:
            continue
        rows.append((fp.distance_3d(my_state, state), member, state))
    if not rows:
        return None
    rows.sort(key=lambda r: r[0])

    lines = []
    for d, member, state in rows[:RANGE_LIST_MAX_ROWS]:
        dist_text = fp.describe_distance(my_state, state)
        if d <= reach:
            lines.append(f"🟢 **{member.display_name}** — cách {dist_text} · **trong tầm**")
        else:
            lines.append(f"⚪ **{member.display_name}** — cách {dist_text}")
    if len(rows) > RANGE_LIST_MAX_ROWS:
        lines.append(f"_… và {len(rows) - RANGE_LIST_MAX_ROWS} người khác ở xa hơn._")
    return "\n".join(lines)[:1024]


def resolve_channel_map(channel, bot=None):
    """Bản đồ Vị Trí của kênh Discord hiện tại, None nếu channel_id KHÔNG khớp bất kỳ
    map nào — TRA THEO channel.id THẬT, KHÔNG so tên kênh (tên dễ đổi/gõ sai dấu, ID
    cố định vĩnh viễn). Nơi gọi coi None là "kênh không có Vị Trí", bỏ qua toàn bộ
    kiểm tra khoảng cách.

    `bot` — TÙY CHỌN (mới thêm, xem core/guild_config.py): truyền vào (kèm channel có
    `.guild`) để tra ĐÚNG pool kênh RIÊNG của server đó trước (đăng ký qua
    `/duel_add_channel`, xem cogs/server_setup.py — MỖI server tự add kênh của mình,
    KHÔNG cần sửa `.env`), fallback `config.FIELD_CHANNEL_IDS` (`.env` toàn cục, 1 kênh
    cố định/map) nếu chưa đăng ký gì qua lệnh. Không truyền `bot` (mặc định None) ->
    hành vi CŨ, chỉ tra thẳng `.env` — an toàn cho bất kỳ chỗ gọi cũ nào chưa kịp sửa."""
    channel_id = getattr(channel, "id", None)
    if channel_id is None:
        return None

    if bot is not None:
        guild_id = getattr(getattr(channel, "guild", None), "id", None)
        if guild_id is not None:
            from core import guild_config as gcfg
            map_key = gcfg.resolve_map_key_for_channel(bot, guild_id, channel_id)
            if map_key is not None:
                return CHANNEL_MAPS.get(map_key)
            return None

    for channel_key, configured_id in config.FIELD_CHANNEL_IDS.items():
        if configured_id and configured_id == channel_id:
            return CHANNEL_MAPS.get(channel_key)
    return None


def _primary_channel_id_for_map(bot, guild, map_key: str) -> int:
    """1 channel_id "đại diện" cho `map_key` dùng để mention/auto-post khi ai đó vừa
    băng Cổng sang map này — ưu tiên kênh ĐẦU TIÊN trong pool RIÊNG của `guild` đã đăng
    ký qua `/duel_add_channel` (nếu Admin add nhiều kênh cho cùng 1 map, chỉ lấy 1 kênh
    để tránh spam auto-post ra nhiều nơi cùng lúc), fallback `config.FIELD_CHANNEL_IDS`
    (`.env` toàn cục) nếu server chưa đăng ký gì. Trả về 0 (chưa cấu hình) nếu cả 2
    nguồn đều không có — y hệt hành vi cũ của `config.FIELD_CHANNEL_IDS.get(..., 0)`."""
    if guild is not None:
        from core import guild_config as gcfg
        pool = gcfg.get_duel_channel_pool(bot, guild.id, map_key)
        if pool:
            return pool[0]
    return config.FIELD_CHANNEL_IDS.get(map_key, 0)


def _field_positions(bot) -> dict:
    """⚠️ Dùng `hasattr()` (KHÔNG gán thẳng `bot.personal_field_positions = {}` vô điều
    kiện) — core/storage.py::load_state() đã nạp sẵn dữ liệu THẬT (persist, xem ghi chú
    đầu file) vào attribute này TRƯỚC khi Cog này được nạp trong setup_hook(). Gán vô
    điều kiện ở đây sẽ ĐÈ MẤT toàn bộ vị trí vừa khôi phục — pattern giống hệt cách
    player_collection/player_currency được các Cog khác truy cập an toàn."""
    if not hasattr(bot, "personal_field_positions"):
        bot.personal_field_positions = {}
    return bot.personal_field_positions


def _spawn_point_for(chan_map, positions: dict) -> tuple:
    """Điểm xuất phát cho 1 người MỚI xuất hiện trên `chan_map` — luân phiên spawn_a/
    spawn_b theo SỐ NGƯỜI đã có mặt sẵn trên ĐÚNG map này (chẵn -> spawn_a, lẻ ->
    spawn_b), CHỈ để tránh mọi người chồng đúng 1 điểm — map giờ dùng chung cho N
    người tự do đánh nhau, KHÔNG còn khái niệm "2 phe" như bản field_duel cũ."""
    count_on_map = sum(1 for s in positions.values() if s.get("channel_key") == chan_map.map_key)
    return chan_map.spawn_a if count_on_map % 2 == 0 else chan_map.spawn_b


class WrongMapError(Exception):
    """Raise bởi get_field_state() khi `user_id` ĐÃ có field_state trên 1 map KHÁC
    `chan_map` hiện tại — vị trí của người chơi CỐ ĐỊNH theo đúng map họ thật sự đang
    đứng, get_field_state() KHÔNG còn được phép âm thầm ghi đè/spawn lại ở map khác
    (hành vi CŨ đã sửa — trước đây gõ nhầm lệnh ở kênh map cũ sẽ bị "bốc" sang map mới
    như người mới, mất luôn vị trí thật). Mọi nơi gọi get_field_state() PHẢI tự
    `_elsewhere_map_name()` (hoặc gọi `_require_here()`) TRƯỚC để báo lỗi thân thiện
    cho người chơi, KHÔNG để exception này rơi thẳng xuống on_command_error mặc định."""
    def __init__(self, other_map_key: str | None):
        self.other_map_key = other_map_key
        super().__init__(f"field_state đang ở map khác: {other_map_key!r}")


def _elsewhere_map_name(bot, chan_map, user_id: int) -> str | None:
    """PEEK THUẦN (KHÔNG đọc/ghi gì thêm vào personal_field_positions ngoài đọc) — trả
    về tên hiển thị của map `user_id` THẬT SỰ đang đứng nếu nó KHÁC `chan_map` hiện
    tại, None nếu họ chưa từng có vị trí nào (sẽ tự spawn Ở ĐÂY khi cần) hoặc đã khớp
    đúng map này. Dùng để guard TRƯỚC khi gọi get_field_state()/_tick_and_announce()
    ở mọi lệnh, và để lọc riêng trường hợp "mục tiêu đang ở map khác" (_check_range)."""
    positions = _field_positions(bot)
    state = positions.get(user_id)
    if state is None:
        return None
    other_key = state.get("channel_key")
    if other_key == chan_map.map_key:
        return None
    other_map = CHANNEL_MAPS.get(other_key)
    return other_map.display_name if other_map is not None else (other_key or "một bản đồ khác")


async def _require_here(ctx: commands.Context, bot, chan_map) -> bool:
    """Guard DÙNG CHUNG ở ĐẦU mọi lệnh vị trí/combat (!atk, !thu, !ne, !tap, /kynang,
    !move, !vitri, !cham_qua_cau) — True nếu `ctx.author` đang đứng ĐÚNG `chan_map`
    này (hoặc chưa từng có vị trí nào — get_field_state() sẽ tự spawn họ Ở ĐÂY). False
    nếu họ THẬT SỰ đang đứng ở 1 map KHÁC — đã tự gửi lỗi rõ ràng, KHÔNG đụng/ghi đè gì
    vào vị trí bên map kia (nơi gọi chỉ cần `if not await _require_here(...): return`)."""
    other = _elsewhere_map_name(bot, chan_map, ctx.author.id)
    if other is None:
        return True
    await ctx.send(
        f"❌ Vị trí của bạn hiện đang CỐ ĐỊNH ở **{other}** — không tự chuyển sang đây "
        f"chỉ vì bạn gõ lệnh ở kênh khác. Quay lại đúng kênh của **{other}** để tiếp "
        "tục di chuyển/hành động, hoặc băng qua Cổng thật (`!move`) nếu muốn đổi map."
    )
    return False


def get_field_state(bot, chan_map, user_id: int) -> dict:
    """Vị trí HIỆN TẠI của `user_id` trên `chan_map` — tự SPAWN MỚI (điểm luân phiên,
    xem _spawn_point_for()) CHỈ khi đây là lần đầu tiên họ có field_state (chưa từng
    xuất hiện ở BẤT KỲ map nào trước đó).

    ⚠️ Nếu họ ĐÃ có field_state nhưng đang đứng trên 1 map KHÁC `chan_map` -> RAISE
    WrongMapError — KHÔNG còn tự spawn lại/ghi đè như bản cũ (xem docstring
    WrongMapError). Gọi `_elsewhere_map_name()`/`_require_here()` TRƯỚC để tự lọc case
    này, tránh để exception rơi xuống người chơi dưới dạng lỗi khó hiểu."""
    positions = _field_positions(bot)
    state = positions.get(user_id)
    if state is None:
        state = fp.new_field_state(_spawn_point_for(chan_map, positions))
        state["channel_key"] = chan_map.map_key
        positions[user_id] = state
        return state
    if state.get("channel_key") != chan_map.map_key:
        raise WrongMapError(state.get("channel_key"))
    return state


async def _tick_and_announce(ctx: commands.Context, bot, chan_map) -> dict:
    """Lấy field_state của `ctx.author` (tự spawn nếu cần) VÀ giảm 1 lượt mọi buff di
    chuyển đang có của CHÍNH họ — gọi ĐÚNG 1 LẦN đầu mỗi hành động thật (move/atk/
    kynang/thu/ne/tap). Hệ combat n-người KHÔNG có "lượt chung" của cả bàn, nên mỗi
    người tự đếm lượt theo SỐ HÀNH ĐỘNG CỦA CHÍNH MÌNH, không đồng bộ với người khác.
    Tự thông báo (gửi 1 dòng chat) nếu có buff VỪA hết hạn lượt này."""
    state = get_field_state(bot, chan_map, ctx.author.id)
    _sync_quang_toc_move(bot, ctx.author.id, state)   # ☀️ Quang Tốc Trảm: nhân ngân sách bước/lượt
    expired = fp.tick_move_buffs(state)
    for skill_key in expired:
        skill_data = PERSONAL_SKILLS.get(skill_key)
        name = skill_data["name"] if skill_data else skill_key
        await ctx.send(f"⌛ {ctx.author.mention} vừa hết hiệu lực **{name}**.")
    return state


def _check_range(bot, chan_map, attacker_id: int, target_id: int,
                  max_range: float = FIELD_ATTACK_RANGE) -> tuple[bool, str]:
    """(đủ_tầm: bool, chuỗi_khoảng_cách_hiển_thị) — LUÔN (True, "") nếu `chan_map` là
    None (kênh không có Vị Trí, giữ nguyên hành vi cũ).

    `max_range` — TÙY CHỌN (mới thêm), mặc định FIELD_ATTACK_RANGE — giữ NGUYÊN hành
    vi cũ cho mọi chỗ gọi chưa sửa (VD !atk tay không, luôn cận chiến). Nơi gọi cho 1
    Skill THẬT nên tự truyền `field_range_for_skill(skill_data)` để tầm đánh khớp đúng
    "range" khai trong data/personal_skills.py, thay vì luôn ép về 2 bước bất kể Skill
    tầm xa hay cận chiến — xem docstring FIELD_RANGED_RANGE ở trên.

    ⚠️ Giả định `attacker_id` ĐÃ được guard qua `_require_here()` ở nơi gọi (chắc chắn
    đang đứng đúng `chan_map`) — get_field_state(attacker_id) an toàn không raise.
    `target_id` CHƯA CHẮC — nếu mục tiêu thật sự đang đứng ở 1 map KHÁC (WrongMapError),
    coi như "không đủ tầm" luôn (họ không có mặt ở đây để mà đánh trúng), KHÔNG còn ép
    họ vào state của `chan_map` như bản cũ. Nơi gọi NÊN tự kiểm `_elsewhere_map_name()`
    cho `target_id` TRƯỚC để báo lỗi rõ ràng hơn (VD 'mục tiêu đang ở map khác') thay vì
    chỉ thấy dòng khoảng cách chung chung này — đây chỉ là lớp an toàn dự phòng cuối."""
    if chan_map is None:
        return True, ""
    a_state = get_field_state(bot, chan_map, attacker_id)
    try:
        b_state = get_field_state(bot, chan_map, target_id)
    except WrongMapError:
        return False, "một bản đồ khác — mục tiêu không có mặt tại đây"
    if fp.distance_3d(a_state, b_state) <= max_range:
        return True, ""
    return False, fp.describe_distance(a_state, b_state)


# =================================================================
# 🗼 BABEL TOWER — cầu nối để !atk/!kynang (khi element="water"/damage) TỰ NHẬN RA
# đang đứng trong 1 BabelRun (core/babel_tower.py, cogs/babel_party.py) và đánh QUÁI
# thay vì bắt buộc @mention người, TÁI DÙNG ĐÚNG core/personal_skill_duel.py cho toàn
# bộ Focus/Block/Evade/Khiên/Golem/Ướt Sũng/Đóng Băng — xem TODO cuối
# cogs/babel_party.py. KHÔNG đụng, KHÔNG đổi hành vi PvP hiện có (mọi nhánh Babel bên
# dưới chỉ kích hoạt khi có 1 BabelRun THẬT đang sống ở đúng channel đang gõ lệnh).
# =================================================================
def _active_babel_run(bot, channel_id: int) -> "babel_tower.BabelRun | None":
    """BabelRun đang sống ở ĐÚNG kênh này, None nếu không có (kênh PvP thường)."""
    return getattr(bot, "active_babel_runs", {}).get(channel_id)


# =================================================================
# 🗡️ PROC TRƯỜNG PHÁI CHO ĐÁNH THƯỜNG (!atk) — MỚI. Xem đầy đủ cơ chế ở
# data/weapons.py::ATK_PROC_EFFECTS + core/equipment.py::roll_atk_proc(). 3 nơi trả
# về field "atk_proc" (do_attack()/resolve_attack_on_dummy()/
# resolve_player_hit_on_mob()) đều dùng CHUNG helper này để hiện 1 dòng flavor,
# tránh viết lặp 3 lần.
# =================================================================
ATK_PROC_FLAVOR_LINES: dict[str, str] = {
    "pierce_block": "🗡️ Đòn xuyên thẳng Thế Thủ — Block không cản được lần này!",
    "stun_action": "💫 Một cú giáng mạnh khiến mục tiêu **CHOÁNG** — mất lượt hành động kế tiếp!",
    "blind_debuff": "✨ Đòn gây loá mắt — hiệu quả Né Tránh kế tiếp của mục tiêu bị giảm!",
    "dot": "🩸 Vết thương rỉ máu — mục tiêu tiếp tục mất máu thêm vài lượt tới!",
    "chip_damage": "⚔️ Đòn liên hoàn — gây thêm 1 khoản sát thương phụ ngay sau đòn chính!",
    "execute_low_hp": "☠️ Mục tiêu đã yếu — tận dụng thời cơ ra đòn kết liễu mạnh hơn!",
}


def _atk_proc_line(atk_proc: str | None, weapon_name: str | None) -> str | None:
    """1 dòng flavor MỚI khi Đánh Thường (!atk) kích hoạt proc trường phái — None nếu
    không proc gì (`atk_proc` rỗng/None) hoặc loại lạ chưa khai flavor (an toàn, không
    lỗi). `weapon_name` (nếu có) được chèn vào đầu dòng cho rõ NGUỒN của hiệu ứng."""
    if not atk_proc:
        return None
    text = ATK_PROC_FLAVOR_LINES.get(atk_proc)
    if text is None:
        return None
    prefix = f"**{weapon_name}** — " if weapon_name else ""
    return prefix + text


def _babel_hit_embed(actor: discord.Member, mob_name: str, action_label: str,
                      hit: dict, hp_before: int, mob_max_hp: int,
                      focus_used: bool = False) -> discord.Embed:
    """Embed 1 đòn người chơi đánh TRÚNG quái Babel — ĐỒNG BỘ cấu trúc với
    _combat_result_embed() (PvP): `title` riêng + 2 field (💥 Sát Thương / ❤️ HP mục
    tiêu) thay vì gộp hết số liệu vào 1 khối `description` như bản cũ. `hit` là dict
    trả về từ babel_tower.resolve_player_hit_on_mob()
    ({"damage","oneshot","mob_hp_after"}) — `hp_before`/`mob_max_hp` do nơi gọi tự
    chụp lại TRƯỚC khi gọi hàm đó (module babel_tower không trả sẵn 2 giá trị này)."""
    lines: list[str] = []
    if focus_used:
        lines.append("🎯 Tụ Lực đang gài được kích hoạt — +50% sát thương đòn này!")
    # 🎭 Né tự nhiên (VD Trait 2 "Time Phase" của Alice, xem core/babel_boss_alice.py +
    # core/babel_tower.py::resolve_player_hit_on_mob()) — "damage": 0 do né KHÔNG có gì
    # đặc biệt để nhìn nếu chỉ nhìn field 💥 Sát Thương, nên thêm dòng riêng cho rõ.
    if hit.get("evaded"):
        lines.append(f"💨 **{mob_name}** vừa NÉ ĐƯỢC đòn này!")
    proc_line = _atk_proc_line(hit.get("atk_proc"), hit.get("weapon_name"))
    if proc_line:
        lines.append(proc_line)
    if hit["oneshot"]:
        lines.append(f"💥 **CHÊNH LỆCH QUÁ LỚN** — hạ gục **{mob_name}** chỉ trong 1 đòn!")
    if hit["mob_hp_after"] <= 0:
        lines.append(f"☠️ **{mob_name}** đã gục!")

    embed = discord.Embed(
        title=f"{action_label} — {actor.display_name} ➜ {mob_name}",
        description="\n".join(lines) if lines else "_(Không có hiệu ứng phụ nào kích hoạt.)_",
        color=COLOR_KYNANG,
    )
    embed.add_field(name="💥 Sát Thương", value=f"`{hit['damage']}`", inline=True)
    embed.add_field(
        name="❤️ HP mục tiêu",
        value=f"`{hp_before}` ➜ `{hit['mob_hp_after']}`/`{mob_max_hp}`",
        inline=True,
    )
    return embed


# =================================================================
# 🎯 MA NỘM LUYỆN TẬP (Sân Tập, Hội Mạo Hiểm Giả) — core/duel_dummy.py chỉ lo state/
# công thức, phần Discord (kiểm tra vị trí, build embed, lên lịch thông báo hồi máu)
# nằm hết ở đây, mirror ĐÚNG cấu trúc khối 🗼 BABEL TOWER phía trên/dưới trong
# !atk/!kynang.
# =================================================================
def _in_training_dummy_zone(bot, ctx: commands.Context) -> bool:
    """True nếu `ctx.author` đang đứng ĐÚNG ô "🎯 Bia Tập" ở Sân Tập Hội Mạo Hiểm Giả
    — điều kiện DUY NHẤT để !atk/!kynang không @mention ai vẫn tự nhắm Ma Nộm Luyện
    Tập (core/duel_dummy.py) thay vì báo lỗi thiếu mục tiêu như trước."""
    if ctx.guild is None:
        return False
    gh_map_key = gh.map_key_for_thread(bot, ctx.guild.id, ctx.channel.id)
    if gh_map_key != DUMMY_MAP_KEY:
        return False
    state = gh.get_position(bot, ctx.author.id)
    if state["map_key"] != gh_map_key:
        return False
    chan_map = CHANNEL_MAPS.get(gh_map_key)
    return chan_map is not None and chan_map.is_in_labeled_zone(state["x"], state["y"], state["z"], DUMMY_ZONE_LABEL)


def _in_training_dummy_thread_wrong_tile(bot, ctx: commands.Context) -> bool:
    """True nếu actor đang ở ĐÚNG Thread Sân Tập nhưng CHƯA đứng đúng ô Bia Tập — dùng
    để gợi ý `!move` cụ thể thay vì im lặng rơi xuống lỗi "cần chỉ định mục tiêu" khó
    hiểu (chỉ gọi SAU KHI _in_training_dummy_zone() đã trả False).

    ⚠️ ĐÃ SỬA BUG — bản trước chỉ kiểm tra "có đang ở đúng Thread Sân Tập không", KHÔNG
    hề kiểm tra lại toạ độ x/y/z như đúng ý docstring hàm này mô tả -> trả về True kể
    cả khi actor đang đứng ĐÚNG ô Bia Tập (chỉ là lý do dummy_damage_mode=False lúc đó
    là do SKILL không hợp lệ — VD thiếu dmg_base — chứ không phải do vị trí), khiến
    thông báo lỗi sai lệch "hãy !move tới đúng ô" dù người chơi đã đứng đúng ô sẵn.
    Giờ tự gọi lại _in_training_dummy_zone() để phân biệt đúng 2 trường hợp."""
    if ctx.guild is None:
        return False
    if gh.map_key_for_thread(bot, ctx.guild.id, ctx.channel.id) != DUMMY_MAP_KEY:
        return False
    return not _in_training_dummy_zone(bot, ctx)


def _dummy_hit_embed(actor: discord.Member, action_label: str, hit: dict) -> discord.Embed:
    """Embed 1 đòn actor đánh Ma Nộm Luyện Tập — ĐỒNG BỘ cấu trúc với
    _babel_hit_embed()/_combat_result_embed() (2 field 💥 Sát Thương / ❤️ HP mục
    tiêu). `hit` là dict trả về từ duel_dummy.resolve_attack_on_dummy()/
    resolve_skill_on_dummy() (đã "ok": True nếu tới được đây)."""
    lines: list[str] = []
    if hit.get("focus_used"):
        lines.append("🎯 Tụ Lực đang gài được kích hoạt — +50% sát thương đòn này!")
    proc_line = _atk_proc_line(hit.get("atk_proc"), hit.get("weapon_name"))
    if proc_line:
        lines.append(proc_line)
    if hit.get("hit_count", 1) > 1:
        per_hit = hit.get("hits")
        if per_hit:
            breakdown = " + ".join(f"`{d}`" for d in per_hit)
            lines.append(f"🌊 Đòn chia làm **{hit['hit_count']}** hit nhỏ: {breakdown} = `{sum(per_hit)}`.")
        else:
            lines.append(f"🌊 Đòn chia làm **{hit['hit_count']}** hit nhỏ, cộng dồn sát thương.")
    if hit["destroyed"]:
        lines.append(
            f"☠️ **Ma Nộm Luyện Tập** đã gục — tự hồi ĐẦY sau "
            f"**{round(dummy.DUMMY_REGEN_DELAY_SECONDS)}s** nếu không ai đánh tiếp."
        )

    embed = discord.Embed(
        title=f"{action_label} — {actor.display_name} ➜ 🎯 Ma Nộm Luyện Tập",
        description="\n".join(lines) if lines else "_(Không có hiệu ứng phụ nào kích hoạt.)_",
        color=COLOR_KYNANG,
    )
    embed.add_field(name="💥 Sát Thương", value=f"`{hit['damage']}`", inline=True)
    embed.add_field(
        name="❤️ HP Ma Nộm",
        value=f"`{hit['hp_before']}` ➜ `{hit['hp_after']}`/`{hit['max_hp']}`",
        inline=True,
    )
    if "mana_cost" in hit:
        embed.add_field(name="🔮 Mana", value=f"`-{hit['mana_cost']}` (còn `{hit['mana_left']}`)", inline=True)
        prof = hit["proficiency"]
        prof_note = f"Lv.{prof['level']}" + (" 🆙" if prof["leveled_up"] else "")
        embed.add_field(name="📈 Thông Thạo", value=prof_note, inline=True)
    embed.set_footer(text="Đứng ĐÚNG ô 🎯 Bia Tập ở Sân Tập, không @mention ai — luyện tự do, không giới hạn lượt.")
    return embed


def _schedule_dummy_regen_notice(bot, channel: discord.abc.Messageable, user_id: int) -> None:
    """Sau 1 đòn TRÚNG Ma Nộm — huỷ task đếm-hồi-máu CŨ (nếu có) của ĐÚNG người này rồi
    tạo task MỚI: sleep đúng DUMMY_REGEN_DELAY_SECONDS (+ chút đệm), sau đó kiểm tra
    lại qua duel_dummy.get_dummy_status() — nếu KHÔNG ai đánh tiếp trong lúc chờ (Ma
    Nộm đã tự hồi ĐẦY), gửi 1 embed RIÊNG báo hồi phục (đúng yêu cầu "sau 5 giây thì
    một embed khác hiện ra"). Nếu có đòn MỚI xen vào (entry trong `_dummy_regen_tasks`
    đã bị task khác ghi đè), task CŨ tự lặng lẽ bỏ cuộc khi thức dậy — chỉ task MỚI
    NHẤT mới có quyền báo hồi phục, tránh spam nhiều embed trùng lặp."""
    if not hasattr(bot, "_dummy_regen_tasks"):
        bot._dummy_regen_tasks = {}
    tasks = bot._dummy_regen_tasks

    old_task = tasks.get(user_id)
    if old_task is not None and not old_task.done():
        old_task.cancel()

    async def _waiter():
        try:
            await asyncio.sleep(dummy.DUMMY_REGEN_DELAY_SECONDS + 0.3)
        except asyncio.CancelledError:
            return
        if tasks.get(user_id) is not asyncio.current_task():
            return
        status = dummy.get_dummy_status(bot, user_id)
        if status["hp"] >= status["max_hp"]:
            try:
                await channel.send(embed=discord.Embed(
                    description="🎯 **Ma Nộm Luyện Tập** đã hồi phục ĐẦY máu — sẵn sàng cho lượt luyện kế tiếp!",
                    color=COLOR_KYNANG,
                ))
            except discord.HTTPException:
                pass

    tasks[user_id] = asyncio.create_task(_waiter())


async def _apply_babel_mob_counters(ctx: commands.Context, bot, run: "babel_tower.BabelRun",
                                     actor: discord.Member) -> None:
    """Gọi NGAY SAU 1 đòn tấn công/kỹ năng THẬT của `actor` vào 1 quái Babel — cho
    MỌI quái đủ tầm phản công NGAY vào `actor` (babel_tower.mobs_counter_attack()),
    gửi 1 embed/quái, tự xử lý KO (cạn Sinh Mệnh Tuần) giống hệt nhánh PvP thường."""
    player_level = user_level.get_level(bot, actor.id)
    events = babel_tower.mobs_counter_attack(bot, run, actor.id, player_level)
    for ev in events:
        # ❄️ Quái ĐANG bị Đóng Băng (dính đủ trần Ướt Sũng, hoặc bị ép Đóng Băng bởi
        # 1 Skill Thuỷ) — mất lượt phản công này, KHÔNG có "result" thật để đọc (xem
        # babel_tower.mobs_counter_attack()). Tách nhánh NGAY ĐẦU vòng lặp, trước khi
        # đụng vào bất kỳ field nào của `result`.
        if ev.get("frozen"):
            await ctx.send(embed=discord.Embed(
                description=f"❄️ **{ev['mob_name']}** đang bị **Đóng Băng** — mất lượt phản công!",
                color=0xC0392B,
            ))
            continue

        result = ev["result"]
        lines = [f"👹 **{ev['mob_name']}** phản công {actor.mention}!"]
        if result["evaded"]:
            lines.append(f"💨 {actor.mention} đã **NÉ SẠCH** đòn này!")
        elif result["oneshot"]:
            lines.append(f"💀 **CHÊNH LỆCH QUÁ LỚN** — {actor.mention} bị hạ gục ngay lập tức!")
        else:
            blocked_text = " (đã **CHẶN**, giảm 50%)" if result["blocked"] else ""
            lines.append(f"🎯 Gây **{result['damage']}** sát thương{blocked_text}.")
            if result["shield_absorbed"] > 0:
                lines.append(f"🛡️ Khiên hấp thụ **{result['shield_absorbed']}** sát thương.")
        # 🔁 PHẢN ĐÒN (Thủy Thần Lưu / Skill Thuỷ counter_attack) — babel_tower.resolve_monster_hit_on_player()
        # đã trừ sẵn vào mob["hp"]. Ở đây chỉ hiển thị; quái chết vì phản đòn sẽ được tính khi
        # babel_status() kiểm run.is_cleared() (dựa trên hp, không cần gọi thêm luồng hạ gục).
        counter_dmg = result.get("counter_damage", 0)
        if counter_dmg > 0:
            _cmob = run.mobs.get(ev["mob_id"])
            lines.append(f"🔁 **PHẢN ĐÒN!** {actor.mention} phản lại **{counter_dmg}** sát thương vào **{ev['mob_name']}**.")
            if _cmob is not None:
                if babel_tower.is_mob_alive(_cmob):
                    lines.append(f"❤️ HP **{ev['mob_name']}**: `{_cmob['hp']}`/`{_cmob['max_hp']}`")
                else:
                    lines.append(f"☠️ **{ev['mob_name']}** đã gục vì phản đòn!")
        await ctx.send(embed=discord.Embed(description="\n".join(lines), color=0xC0392B))

        ko_reason = f"Bị **{ev['mob_name']}** (Babel Tower) hạ gục."
        if await _handle_ko_if_needed(bot, ctx.guild, actor.id, ko_reason, result["hp_before"]):
            await ctx.send(f"☠️ {actor.mention} vừa cạn hẳn Sinh Mệnh Tuần — bị đưa ra khỏi tầng!")
            # 🗼 Thật sự rút khỏi BabelRun (trước đây chỉ có dòng chat này, người gục vẫn nằm trong
            # run.players). Tổ đội còn người -> tiếp tục; hết người -> toàn diệt, xoá run + Post
            # (xem core/babel_realtime_boss.py::remove_downed_player()). `announce_down=False` vì
            # dòng thông báo ở trên đã đăng rồi.
            await babel_realtime_boss.remove_downed_player(bot, ctx.channel.id, actor.id, announce_down=False)
            return


def _collect_charm_aoe_targets(bot, chan_map, actor_id: int, fallback_target_id: int) -> list[int]:
    """Danh sách target_ids cho 1 lần cast Quyến Rũ ĐANG được Nguyệt Vu Nữ khuếch đại
    thành Diện Rộng (AOE) — nếu kênh hiện tại CÓ bản đồ (`chan_map`), lấy TOÀN BỘ người
    khác `actor_id` đang đứng CÙNG map (map_key khớp), KHÔNG giới hạn khoảng cách —
    ĐÚNG với mô tả "tác động lên TOÀN BỘ mục tiêu trong khu vực" ở embed
    _build_nguyet_vu_nu_embed(). ⚠️ SỬA BUG: bản trước còn lọc thêm
    `fp.distance_3d(...) <= FIELD_ATTACK_RANGE` (tầm đánh THƯỜNG, 2 bước) — khiến AOE
    thực chất chỉ trúng người trong 2 bước quanh actor thay vì "cả khu vực" như UI ghi,
    bỏ hẳn điều kiện khoảng cách này. Nếu KHÔNG có bản đồ (kênh thường), AOE theo vị trí
    không có ý nghĩa gì -> fallback về đúng [fallback_target_id] (người đã mention),
    KHÔNG tự ý mở rộng phạm vi ngoài dự kiến. `fallback_target_id` LUÔN được thêm vào
    kết quả (kể cả khi họ không có field_state ở map này — VD kênh vừa có bản đồ vừa
    cho phép nhắm người không đứng trên map), tránh trường hợp AOE "quên" đúng người
    actor vừa mention."""
    if chan_map is None:
        return [fallback_target_id]
    positions = _field_positions(bot)
    actor_state = positions.get(actor_id)
    if actor_state is None or actor_state.get("channel_key") != chan_map.map_key:
        return [fallback_target_id]
    ids = [
        uid for uid, state in positions.items()
        if uid != actor_id
        and state.get("channel_key") == chan_map.map_key
    ]
    if fallback_target_id not in ids:
        ids.append(fallback_target_id)
    return ids


def _collect_water_aoe_targets(bot, chan_map, actor_id: int, fallback_target_id: int,
                                max_range: float = FIELD_ATTACK_RANGE) -> list[int]:
    """Danh sách target_ids cho 1 Skill Thuỷ target_mode="aoe" — KHÁC HẲN
    _collect_charm_aoe_targets() ở trên (AOE Mê Hoặc lấy CẢ map, không giới hạn
    khoảng cách): AOE Thuỷ CHỈ gồm người trong ĐÚNG `max_range` quanh actor (đúng
    thiết kế đã chốt — "Đánh toàn bộ người trong tầm", KHÔNG phải cả bản đồ).

    `max_range` — TÙY CHỌN (mới thêm), mặc định FIELD_ATTACK_RANGE — nơi gọi (kynang())
    nên tự truyền `field_range_for_skill(skill_data)` để 1 Skill AOE tầm xa gom đúng
    bán kính xa hơn, thay vì luôn ép 2 bước bất kể Skill.

    Không có bản đồ (`chan_map` None) hoặc actor chưa có Vị Trí ở đúng map này ->
    fallback về đúng [fallback_target_id] (người đã mention) — giống mọi nhánh AOE
    khác khi thiếu dữ liệu Vị Trí, KHÔNG tự ý mở rộng phạm vi ngoài dự kiến.
    `fallback_target_id` LUÔN có mặt trong kết quả, kể cả khi (hiếm) họ đứng ngoài
    `max_range` thật — nơi gọi (kynang()) đã tự kiểm `_check_range()` cho đúng người
    này (với ĐÚNG `max_range` này) TRƯỚC khi gọi hàm đây rồi, nên trong thực tế luôn
    nằm sẵn trong `ids`; giữ dòng cộng thêm này chỉ để an toàn tuyệt đối, không phụ
    thuộc thứ tự gọi ở nơi khác."""
    if chan_map is None:
        return [fallback_target_id]
    positions = _field_positions(bot)
    actor_state = positions.get(actor_id)
    if actor_state is None or actor_state.get("channel_key") != chan_map.map_key:
        return [fallback_target_id]
    ids = [
        uid for uid, state in positions.items()
        if uid != actor_id
        and state.get("channel_key") == chan_map.map_key
        and fp.distance_3d(actor_state, state) <= max_range
    ]
    if fallback_target_id not in ids:
        ids.append(fallback_target_id)
    return ids


class _MentionOnly:
    """Fallback nhẹ khi 1 uid không còn `discord.Member` tra được (đã rời server) —
    chỉ đủ `.id`/`.mention`/`.display_name` để `_combat_result_embed()` không crash."""

    def __init__(self, user_id: int):
        self.id = user_id
        self.mention = f"<@{user_id}>"
        self.display_name = f"<@{user_id}>"


# =================================================================
# 🖼️ ẢNH BẢN ĐỒ — core/field_map_render.py::render_field_map() đã tồn tại sẵn trong
# repo (viết cho cogs/field_duel.py cũ, ĐÃ XOÁ) nhưng CHƯA từng được gọi thật ở đây —
# !vitri/!move trước bản này CHỈ gửi embed text, KHÔNG kèm ảnh. Nối dây ở đây.
# =================================================================
def _players_on_map(guild: "discord.Guild | None", bot, chan_map) -> list[dict]:
    """Toàn bộ người chơi ĐANG có field_state khớp ĐÚNG map_key này (không chỉ người
    gọi lệnh) — để 1 bức ảnh hiện được hết mọi người cùng đứng trên map, không riêng
    người vừa gõ lệnh. Bỏ qua ai không còn trong guild (đã rời server, không tra được
    display_name) — an toàn, không lỗi. `guild=None` (không nên xảy ra vì hệ Vị Trí chỉ
    kích hoạt ở kênh server thật, nhưng vẫn phòng hờ) -> trả về danh sách rỗng."""
    if guild is None:
        return []
    positions = _field_positions(bot)
    result = []
    for uid, state in positions.items():
        if state.get("channel_key") != chan_map.map_key:
            continue
        member = guild.get_member(uid)
        if member is None:
            continue
        result.append({"x": state["x"], "y": state["y"], "label": member.display_name})
    return result


def _map_file_and_url(guild, bot, chan_map) -> tuple[discord.File, str]:
    """Render ảnh PNG bản đồ (kèm chấm mọi người đang có mặt) -> trả về
    (discord.File sẵn sàng gửi kèm, url "attachment://..." để gán embed.set_image()).
    Tên file cố ý random-free (luôn "field_map.png") vì chỉ tồn tại đúng 1 lần gửi,
    không cần tên duy nhất."""
    players = _players_on_map(guild, bot, chan_map)
    buf = render_field_map(chan_map, players)
    file = discord.File(buf, filename="field_map.png")
    return file, "attachment://field_map.png"


def _players_on_guildhall_map(guild: "discord.Guild | None", bot, chan_map) -> list[dict]:
    """Bản sao Y HỆT _players_on_map() ở trên, nhưng đọc từ bot.guildhall_positions
    (core/guild_hall.py::positions_on_map()) thay vì bot.personal_field_positions — 2
    hệ Vị Trí (Đấu Ma Pháp/Babel Tower vs Hội Mạo Hiểm Giả) lưu state ở 2 dict TÁCH
    BIỆT HOÀN TOÀN, nên KHÔNG thể tái dùng thẳng _players_on_map() cho map_key của Hội
    Mạo Hiểm Giả (map_key 2 bên có thể trùng string nhưng trỏ 2 nhóm người chơi khác
    nhau về mặt state)."""
    if guild is None:
        return []
    result = []
    for uid, state in gh.positions_on_map(bot, chan_map.map_key).items():
        member = guild.get_member(uid)
        if member is None:
            continue
        result.append({"x": state["x"], "y": state["y"], "label": member.display_name})
    return result


def _guildhall_map_file_and_url(guild, bot, chan_map) -> tuple[discord.File, str]:
    """Y HỆT _map_file_and_url() ở trên nhưng lấy danh sách người chơi qua
    _players_on_guildhall_map() — dùng cho nhánh Hội Mạo Hiểm Giả của !move/!vitri."""
    players = _players_on_guildhall_map(guild, bot, chan_map)
    buf = render_field_map(chan_map, players)
    file = discord.File(buf, filename="field_map.png")
    return file, "attachment://field_map.png"


def _gate_footer_note(chan_map) -> str | None:
    """Dòng chú thích giải thích ký hiệu 'G' (viền tím) trên ảnh — chỉ trả về khi map
    này CÓ ÍT NHẤT 1 Cổng (chan_map.gates không rỗng), None nếu không có gì để chú
    thích (đa số map hiện tại chưa nối Cổng nào). Liệt kê kèm tên Cổng (nếu có đặt
    label) để người chơi biết ô 'G' đó dẫn đi đâu mà không cần đoán."""
    gates = getattr(chan_map, "gates", None)
    if not gates:
        return None
    names = ", ".join(g.label or "🚪 Cổng" for g in gates)
    return f"🚪 Ô viền tím + chữ G = Cổng — bước vào sẽ TỰ ĐỘNG chuyển bản đồ ({names})."


def _hall_footer_note(chan_map) -> str | None:
    """Dòng chú thích giải thích khối tím đậm + chữ 'S' trên ảnh (core/field_map_render.py
    vừa thêm) — chỉ trả về khi map này THẬT SỰ có zone 🔮 Sảnh Thẩm Định (không phải mọi
    map đều có, xem data/channel_maps.py::_initiation_hall_zone() — chỉ 4 map:
    rung_phu_thuy/thanh_duong/lau_dai_hoang_gia/thap_doi). None nếu không có, để footer
    không ghi chú thừa cho map không liên quan gì tới !cham_qua_cau."""
    if not chan_map.zones_with_label(fp.INITIATION_HALL_ZONE_LABEL):
        return None
    return (
        f"🔮 Khối tím đậm + chữ S = {fp.INITIATION_HALL_ZONE_LABEL} — đứng TRONG khối "
        "này mới dùng được `!cham_qua_cau`."
    )


def _combined_footer_note(chan_map) -> str | None:
    """Gộp _gate_footer_note() + _hall_footer_note() thành 1 chuỗi (cách nhau 1 dòng) —
    dùng ở MỌI nơi từng chỉ gọi _gate_footer_note() riêng lẻ (move_cmd, vitri_cmd,
    _announce_gate_arrival) để chú thích 'S' luôn xuất hiện cùng lúc với 'G' thay vì
    phải sửa từng điểm gọi tay. Trả None nếu CẢ HAI đều không có gì để chú thích."""
    notes = [n for n in (_gate_footer_note(chan_map), _hall_footer_note(chan_map)) if n]
    return "\n".join(notes) if notes else None


async def _announce_gate_arrival(bot, guild, author, target_channel_id: int, target_map,
                                  state: dict, gate) -> None:
    """Gửi 1 embed + mention THẬT sang ĐÚNG kênh Discord đích ngay khi `author` vừa
    băng Cổng tới đó — để người đang ở kênh đích biết NGAY ai vừa xuất hiện, thay vì
    phải tự đoán qua dòng text ở kênh cũ (nơi duy nhất trước bản này có thông báo gì).

    No-op AN TOÀN (không raise, không gửi gì), cố ý ÂM THẦM bỏ qua — lệnh `!move` của
    người chơi ĐÃ hoàn tất bình thường ở kênh cũ dù nhánh này thất bại, xem move_cmd():
        - `target_channel_id` chưa cấu hình (0) — Admin chưa điền FIELD_CHANNEL_<KEY>_ID.
        - Kênh không tồn tại/bot không thấy được (đã rời server, kênh bị xoá, cache miss...).
        - Bot thiếu quyền Send Messages/Attach Files ở kênh đó (discord.Forbidden là 1
          dạng con của discord.HTTPException, bắt chung luôn không cần tách riêng)."""
    if not target_channel_id:
        return
    channel = bot.get_channel(target_channel_id)
    if channel is None:
        return

    gate_label = f"{gate.label} — " if gate.label else ""
    embed = discord.Embed(
        title=f"🚪 {author.display_name} vừa băng Cổng đến — {target_map.display_name}",
        description=f"{gate_label}📍 Vị trí: {fp.describe_position(state, target_map)}",
        color=COLOR_KYNANG,
    )
    map_file, map_url = _map_file_and_url(guild, bot, target_map)
    embed.set_image(url=map_url)
    footer_note = _combined_footer_note(target_map)
    if footer_note:
        embed.set_footer(text=footer_note)

    try:
        # `content=author.mention` — mention THẬT (khác title chỉ có display_name dạng
        # text) — để bất kỳ ai đang theo dõi kênh đích nhận được ping thật, không chỉ
        # đọc tên suông trong embed.
        await channel.send(content=author.mention, embed=embed, file=map_file)
    except discord.HTTPException:
        pass


# =================================================================
# STATE PHỤ TRỢ — sở hữu Kỹ Năng + set combat n-người.
# =================================================================
def _owned_skills(bot, user_id: int) -> set:
    if not hasattr(bot, "player_personal_skills"):
        bot.player_personal_skills = {}
    return bot.player_personal_skills.setdefault(user_id, set())


def _is_owner_or_admin(user: discord.abc.User) -> bool:
    if user.id == CREATOR_ID:
        return True
    guild_perms = getattr(user, "guild_permissions", None)
    return guild_perms is not None and guild_perms.administrator


def _has_skill(bot, user: discord.abc.User, skill_key: str) -> bool:
    """Owner/Admin LUÔN được coi là sở hữu MỌI Kỹ Năng (test/roleplay tự do), giống
    hệt tinh thần cogs/id_give.py — người chơi thường cần có mặt trong
    bot.player_personal_skills[user.id]."""
    if _is_owner_or_admin(user):
        return True
    return skill_key in _owned_skills(bot, user.id)


# =================================================================
# 🔮 KHỐI CẦU PHA LÊ THẨM ĐỊNH (Crystal Ball of Judgment) — nghi lễ "tỉnh ngộ" Ma
# Pháp, 1 LẦN DUY NHẤT/người, chỉ dùng được ở ĐÚNG 4 kênh Sảnh Thẩm Định (🌲 Rừng Phù
# Thủy / 🏰 Lâu Đài Hoàng Gia / 🗼 Tháp Đôi / ⛪ Thánh Đường). TÁI DÙNG THẲNG
# config.FIELD_CHANNEL_IDS đã có sẵn cho hệ Vị Trí (resolve_channel_map() ở trên) —
# KHÔNG bắt Admin cấu hình thêm biến .env riêng, vì đúng 4 channel_key này đã có
# channel_id thật cấu hình sẵn cho `!move`/`!vitri`.
#
# 4 NHÓM RARITY (dựa ĐÚNG 16 element thật trong data/personal_skills.py::
# ELEMENT_DISPLAY_NAMES — soát kỹ để không đoán bừa key nào không tồn tại):
#   Common (cao nhất)      — 5 nguyên tố THUẦN: water/fire/wood/earth/wind (Thuỷ Hoả
#                            Mộc Thổ Phong — Ngũ Hành + Phong) + 3 nguyên tố "kỹ
#                            năng-loại": spirit/sacrifice/transformation (Tinh Linh/
#                            Hiến Tế/Biến Hình).
#   Legendary (rất thấp)   — lightning/light/dark (Lôi/Quang/Ám).
#   Mythical (thấp nhất trong nhóm có tên) — holy/moon/sun/fate (Thánh/Nguyệt/Thái
#                            Dương/Vận Mệnh).
#   (không tên, "Thần Cấp")— space (Không Gian Thuật) — nguyên tố DUY NHẤT không nằm
#                            trong 3 nhóm trên, đúng "mấy ma pháp còn lại, gần như
#                            không thể đạt được" theo yêu cầu.
#
# ⚠️ "wind" (Phong) HIỆN KHÔNG CÓ SKILL NÀO (kể cả Sơ Cấp) trong data/personal_skills.py
# — vẫn nằm trong vòng quay (KHÔNG tự ý loại bỏ, vì đây là 1 trong 5 nguyên tố Ngũ Hành
# gốc), nhưng nếu trúng sẽ báo "chưa có Ma Pháp Sơ Cấp nào được ghi nhận", KHÔNG cấp
# Skill nào (0 skill) cho tới khi data được bổ sung — đúng tinh thần "không đoán bừa,
# để trống nếu chưa có nguồn" của data/sin_affinity.py/data/identity_tiers.py.
#
# MÔ HÌNH XÁC SUẤT (gộp CẢ 2 mô hình theo yêu cầu người dùng):
#   Bước 1 — 5 nguyên tố THUẦN Common: roll SỐ LƯỢNG trước (COMMON_PURE_COUNT_WEIGHTS,
#            1 phổ biến nhất -> 5 hiếm nhất), rồi chọn NGẪU NHIÊN đúng số đó trong 5 —
#            LUÔN có ít nhất 1 (khớp "xác suất cao nhất luôn được 1 nguyên tố bất kỳ").
#   Bước 2 — MỌI nguyên tố còn lại (3 kỹ năng-loại Common + 3 Legendary + 4 Mythical +
#            1 "Thần Cấp") ĐỘC LẬP tự roll % riêng theo rarity nhóm nó
#            (ELEMENT_ROLL_CHANCE) — CỘNG THÊM lên trên kết quả Bước 1, không thay
#            thế, nên 1 người CÓ THỂ nhận từ 1 tới TẤT CẢ 16 nguyên tố (tất cả là kết
#            quả HIẾM NHẤT, khớp "xác suất thấp nhất là được tất cả").
# =================================================================
COMMON_PURE_ELEMENTS = ["water", "fire", "wood", "earth", "wind"]
COMMON_SKILL_ELEMENTS = ["spirit", "sacrifice", "transformation"]
LEGENDARY_ELEMENTS = ["lightning", "light", "dark"]
MYTHICAL_ELEMENTS = ["holy", "moon", "sun", "fate"]
GODTIER_ELEMENTS = ["space"]

INITIATION_HALL_KEYS = {"rung_phu_thuy", "lau_dai_hoang_gia", "thap_doi", "thanh_duong"}

# (rarity_key, tên hiển thị, danh sách element, màu embed lúc "Quả Cầu sáng lên") —
# thứ tự TỪ PHỔ BIẾN -> HIẾM NHẤT, dùng cả cho tra cứu lẫn _highest_rarity() bên dưới.
RARITY_GROUPS: list[tuple[str, str, list[str], int]] = [
    ("common", "⚪ Thường (Common)", COMMON_PURE_ELEMENTS + COMMON_SKILL_ELEMENTS, 0xBEBEBE),
    ("legendary", "🟠 Truyền Thuyết (Legendary)", LEGENDARY_ELEMENTS, 0xE67E22),
    ("mythical", "🟣 Thần Thoại (Mythical)", MYTHICAL_ELEMENTS, 0x9B59B6),
    ("godtier", "⚫ ??? (Thần Cấp)", GODTIER_ELEMENTS, 0x1B1B1B),
]

# 16 element key THẬT (union của 5 nhóm ở trên) — dùng để validate input của
# !khoidau_add (Owner/Admin cộng thẳng Nguyên Tố, KHÔNG qua RNG) bên dưới, tránh gõ
# nhầm 1 key không tồn tại rồi âm thầm cấp "chưa có Skill nào" (element lạ vẫn PASS
# qua _so_cap_keys_for_element() vì hàm đó chỉ tra dict, không tự validate).
ALL_ELEMENT_KEYS: list[str] = (
    COMMON_PURE_ELEMENTS + COMMON_SKILL_ELEMENTS + LEGENDARY_ELEMENTS
    + MYTHICAL_ELEMENTS + GODTIER_ELEMENTS
)
_ALL_ELEMENT_KEYS_SET = frozenset(ALL_ELEMENT_KEYS)

_ELEMENT_RARITY: dict[str, tuple[str, str, int]] = {
    element: (rarity_key, rarity_display, color)
    for rarity_key, rarity_display, elements, color in RARITY_GROUPS
    for element in elements
}

# 🎨 Mã màu CHỮ THẬT theo TỪNG NGUYÊN TỐ CỤ THỂ (không phải theo nhóm rarity) — Discord
# hỗ trợ tô màu text qua code block ```ansi``` (chỉ hoạt động trên desktop/web, mobile
# fallback về xám/trắng, đây là giới hạn của app Discord). Chỉ có đúng 8 màu cố định
# (30 Xám / 31 Đỏ / 32 Lục / 33 Vàng / 34 Lam / 35 Hồng / 36 Lục Lam / 37 Trắng), KHÔNG
# custom hex được, nên mỗi nguyên tố chọn màu GẦN ĐÚNG BẢN CHẤT của nó nhất — 1 vài màu
# bị TRÙNG NHAU giữa các nguyên tố khác rarity (VD "fire" và "sacrifice" cùng Đỏ) vì chỉ
# có 8 màu cho 16 nguyên tố, đây là giới hạn cứng của Discord chứ không phải nhầm lẫn.
# Format là chuỗi mã ANSI ĐẦY ĐỦ (đã gồm cả modifier 1;=bold, 4;=underline nếu có) — xem
# _ansi_line() bên dưới để biết cách ráp vào 1 dòng.
_ANSI_CODE_BY_ELEMENT: dict[str, str] = {
    # --- Common ---
    "water": "1;34",           # Thuỷ — Lam.
    "fire": "1;31",            # Hoả — Đỏ.
    "wood": "1;32",            # Mộc — Lục.
    "earth": "1;33",           # Thổ — Vàng (gần nâu đất nhất trong 8 màu có).
    "wind": "1;36",            # Phong — Lục Lam (gió/trời).
    "spirit": "1;35",          # Tinh Linh — Hồng (huyền ảo).
    "sacrifice": "1;31",       # Hiến Tế — Đỏ (máu, trùng Hoả nhưng đúng bản chất).
    "transformation": "1;35",  # Biến Hình — Hồng (biến ảo, trùng Tinh Linh).
    # --- Legendary ---
    "lightning": "1;33",       # Lôi — Vàng (sét, trùng Thổ).
    "light": "1;37",           # Quang — Trắng.
    "dark": "1;30",            # Ám — Xám đậm (màu tối nhất Discord có).
    # --- Mythical ---
    "holy": "1;37",            # Thánh — Trắng (trùng Quang, cùng bản chất thánh khiết).
    "moon": "1;36",            # Nguyệt — Lục Lam (ánh trăng bạc/xanh nhạt, trùng Phong).
    "sun": "1;33",             # Thái Dương — Vàng (trùng Lôi/Thổ).
    "fate": "1;35",            # Vận Mệnh — Hồng (huyền bí, trùng Tinh Linh/Biến Hình).
    # --- Thần Cấp (chỉ 1 nguyên tố) ---
    "space": "1;4;37",         # Không Gian — Trắng + GẠCH CHÂN, tách biệt hẳn khỏi mọi
                                # nguyên tố Trắng khác (Quang/Thánh) để rõ đây là Thần Cấp.
}

# Mã màu cho RARITY (dùng riêng cho dòng "quả cầu bừng sáng" + dòng tổng kết — 2 dòng
# này mô tả THÀNH TỰU CHUNG của cả lượt roll, không gắn với 1 nguyên tố cụ thể nào).
_ANSI_CODE_BY_RARITY: dict[str, str] = {
    "common": "1;37",
    "legendary": "1;33",
    "mythical": "1;35",
    "godtier": "1;4;37",
}

# Mô tả TEXT rõ ràng quả cầu bừng sáng màu gì — ghi rõ ràng bằng lời (không chỉ dựa vào
# màu viền embed, vốn rất mảnh và dễ bị bỏ qua trên mobile/dark theme).
_RARITY_GLOW_TEXT: dict[str, str] = {
    "common": "một quầng sáng ⚪ trắng bạc dịu nhẹ",
    "legendary": "một quầng lửa 🟠 cam rực rỡ",
    "mythical": "một vầng sáng 🟣 tím thẫm huyền bí",
    "godtier": "một khoảng ⚫ tối tuyệt đối, nuốt trọn mọi ánh sáng xung quanh",
}

# Tra ngược rarity_key -> tên hiển thị đẹp (VD "🟠 Truyền Thuyết (Legendary)") — dùng ở
# dòng "quả cầu bừng sáng" để ghi rõ TÊN rarity cao nhất vừa đạt được.
_RARITY_DISPLAY_BY_KEY: dict[str, str] = {g[0]: g[1] for g in RARITY_GROUPS}


def _ansi_line(text: str, ansi_code: str) -> str:
    """1 dòng bọc mã ANSI `ansi_code` (VD '1;34' = bold + lam) quanh `text`."""
    return f"\u001b[{ansi_code}m{text}\u001b[0m"


def _highest_rarity_key(elements: list[str]) -> str:
    """Rarity_key CAO NHẤT (hiếm nhất) trong danh sách nguyên tố — dùng cho dòng mô tả
    quả cầu bừng sáng + dòng tổng kết. Cùng logic thứ tự với _highest_rarity_color()."""
    order = [g[0] for g in RARITY_GROUPS]
    best_rank, best_key = -1, RARITY_GROUPS[0][0]
    for el in elements:
        rarity_key, _, _ = element_rarity(el)
        rank = order.index(rarity_key)
        if rank > best_rank:
            best_rank, best_key = rank, rarity_key
    return best_key


def _glow_description(elements: list[str], total_skills: int) -> str:
    """Câu mô tả ĐẦY ĐỦ quả cầu bừng sáng — màu dựa vào rarity CAO NHẤT vừa đạt được,
    kèm 1 câu "phụ đề" tăng dần độ hoành tráng theo SỐ LƯỢNG nguyên tố/skill (nhận càng
    nhiều hệ + skill cùng lúc, ánh sáng càng dữ dội — không chỉ đơn thuần đổi màu)."""
    rarity_key = _highest_rarity_key(elements)
    base = _RARITY_GLOW_TEXT.get(rarity_key, _RARITY_GLOW_TEXT["common"])
    element_count = len(elements)

    if element_count >= 5 or total_skills >= 8:
        extra = (" — ánh sáng chói loà bao trùm cả Sảnh Thẩm Định, chưa từng có Vận "
                 "Mệnh nào rực rỡ đến vậy!")
    elif element_count >= 3 or total_skills >= 5:
        extra = " — nhiều luồng sáng xoắn vào nhau, báo hiệu một Vận Mệnh phức tạp."
    else:
        extra = "."

    rarity_name = _RARITY_DISPLAY_BY_KEY.get(rarity_key, "")
    return f"🔮 Khối Cầu bừng lên {base}{extra} (**{rarity_name}**)"

# Roll SỐ LƯỢNG nguyên tố THUẦN Common (Bước 1) — key=số lượng, value=trọng số tương
# đối (KHÔNG cần cộng đúng 100, random.choices() tự chuẩn hoá) — 1 áp đảo, càng nhiều
# càng hiếm, "được cả 5" là hiếm nhất trong bước này.
COMMON_PURE_COUNT_WEIGHTS: dict[int, int] = {1: 60, 2: 25, 3: 10, 4: 4, 5: 1}

# Roll ĐỘC LẬP (Bước 2) cho MỌI nguyên tố KHÔNG thuộc 5 nguyên tố thuần Common —
# chỉnh trực tiếp ở đây nếu thấy quá dễ/khó, không cần sửa gì ở hàm roll bên dưới.
ELEMENT_ROLL_CHANCE: dict[str, float] = {
    # Common "kỹ năng-loại" — thấp hơn hẳn nguyên tố thuần (vốn LUÔN có ít nhất 1),
    # nhưng vẫn "phổ biến" hơn Legendary/Mythical rất nhiều.
    "spirit": 0.20, "sacrifice": 0.20, "transformation": 0.20,
    # Legendary — rất thấp.
    "lightning": 0.03, "light": 0.03, "dark": 0.03,
    # Mythical — thấp nhất trong nhóm CÓ TÊN.
    "holy": 0.01, "moon": 0.01, "sun": 0.01, "fate": 0.01,
    # Thần Cấp — gần như không thể đạt được.
    "space": 0.002,
}


def element_rarity(element: str) -> tuple[str, str, int]:
    """(rarity_key, tên hiển thị, màu) của 1 element — fallback về Common nếu lỡ gặp
    element lạ chưa khai (không nên xảy ra với 16 key thật trong ELEMENT_DISPLAY_NAMES)."""
    return _ELEMENT_RARITY.get(element, RARITY_GROUPS[0][1:])


def _highest_rarity_color(elements: list[str]) -> int:
    """Màu embed ứng với rarity CAO NHẤT (hiếm nhất) trong danh sách nguyên tố vừa
    nhận — khi 1 người nhận NHIỀU nguyên tố thuộc nhiều nhóm khác nhau cùng lúc, Quả
    Cầu "sáng lên" đúng màu của thành tựu ấn tượng nhất, không phải màu đầu tiên/cuối
    cùng trong danh sách."""
    order = [g[0] for g in RARITY_GROUPS]
    best_rank, best_color = -1, RARITY_GROUPS[0][3]
    for el in elements:
        rarity_key, _, color = element_rarity(el)
        rank = order.index(rarity_key)
        if rank > best_rank:
            best_rank, best_color = rank, color
    return best_color


def _draw_fated_elements() -> list[str]:
    """1 lần "thẩm định" — trả về danh sách element (sorted, không trùng) mà 1 người
    vừa được Vận Mệnh chọn, xem docstring khối KHỐI CẦU PHA LÊ ở trên để biết đầy đủ mô
    hình xác suất 2 bước. LUÔN có ÍT NHẤT 1 phần tử (Bước 1 đảm bảo)."""
    count = random.choices(
        list(COMMON_PURE_COUNT_WEIGHTS.keys()),
        weights=list(COMMON_PURE_COUNT_WEIGHTS.values()),
        k=1,
    )[0]
    drawn = set(random.sample(COMMON_PURE_ELEMENTS, count))
    for element, chance in ELEMENT_ROLL_CHANCE.items():
        if random.random() < chance:
            drawn.add(element)
    return sorted(drawn)


# =================================================================
# 🎛️ !cham_qua_cau_a — [Owner/Admin] "ép" kết quả Thẩm Định theo Ý ĐỊNH Admin
# (số lượng nguyên tố TỔNG + ĐÚNG số lượng nguyên tố CHO TỪNG rarity riêng biệt), thay
# vì thuần random như !cham_qua_cau gốc — bằng cách LẶP LẠI _draw_fated_elements() (vẫn
# dùng ĐÚNG mô hình xác suất 2 bước thật, KHÔNG tự chế 1 hàm random khác) cho tới khi
# trúng đúng tổ hợp Admin muốn, rồi build/cấp/lưu y hệt lượt Thẩm Định thật — 2 helper
# _grant_awakened_elements()/_build_awakening_embed() bên dưới TÁCH RIÊNG khỏi phần
# random/lặp, dùng CHUNG cho cả !cham_qua_cau thật lẫn !cham_qua_cau_a để 2 lệnh ra
# kết quả/hình thức giống hệt nhau (không lệch logic cấp Skill/build embed giữa 2 nơi).
#
# ⚠️ ĐÚNG SỐ LƯỢNG THEO TỪNG RARITY (bản cập nhật này) — `rarity` giờ nhận 1 CHUỖI các
# cặp "rarity:n" cách nhau bằng dấu phẩy (VD "legendary:2,mythical:1"), ý nghĩa: PHẢI
# có ĐÚNG (không hơn không kém) `n` nguyên tố của rarity đó trong kết quả — KHÁC bản cũ
# (chỉ ép "CÓ MẶT ít nhất 1", không khống chế số lượng cụ thể). Rarity nào KHÔNG được
# liệt kê (trừ "common") sẽ KHÔNG được phép xuất hiện GÌ CẢ trong kết quả (đóng góp 0).
# "common" LÀ NGOẠI LỆ DUY NHẤT: nếu Admin KHÔNG liệt kê "common:n" tường minh, số
# lượng Common được coi là KHÔNG GIỚI HẠN CỤ THỂ (chỉ cần >=1, đúng Bước 1 gốc của
# _draw_fated_elements() — không có tổ hợp nào loại trừ được Common hoàn toàn); muốn ép
# ĐÚNG số Common cụ thể thì gõ tay "common:n" như mọi rarity khác.
#
# ⚠️ Chỉ ép được ĐÚNG "số lượng nguyên tố mỗi rarity" — KHÔNG ép được nguyên tố CỤ THỂ
# nào trúng trong 1 rarity (VD ép legendary:2 thì CHẮC CHẮN có đúng 2 trong 3 nguyên tố
# Legendary, nhưng KHÔNG chọn được là 2 nguyên tố nào) — đúng lựa chọn thiết kế đã
# chốt. Vì vẫn roll qua ĐÚNG _draw_fated_elements() gốc (chỉ lặp lại tới khi khớp điều
# kiện), tổ hợp cuối cùng luôn là 1 kết quả HOÀN TOÀN HỢP LỆ mà random thật SỰ có thể ra
# được — không phải bịa/ghép tay 1 danh sách nguyên tố.
#
# ⚠️ TỔ HỢP GẦN-TRỌN-1-NHÓM CỰC HIẾM (VD legendary:3 = bắt buộc CẢ 3 nguyên tố Legendary
# cùng trúng 1 lượt, mỗi cái chỉ 3%/lượt ĐỘC LẬP) — xác suất khớp trong 1 lượt roll thật
# có thể rơi xuống mức 1 phần vài trăm triệu, khiến vòng lặp cần THẬT SỰ chạy rất lâu mới
# có cơ hội trúng. ⚠️ ĐÃ BỎ HẲN giới hạn thời gian theo yêu cầu — vòng lặp giờ KHÔNG có
# bất kỳ mốc tự-dừng nào theo giờ/lượt nữa. Chỉ dừng khi (1) trúng, (2) Admin chủ động
# bấm 🛑 Huỷ hẳn ở 1 vạch checkpoint, hoặc (3) lớp an toàn RAM (_system_safety_reason())
# phát hiện máy chủ sắp cạn bộ nhớ. Nếu Admin không bấm gì ở bất kỳ vạch nào (ngủ quên,
# mất mạng...), tiến trình MẶC ĐỊNH "tiếp tục" và có thể chạy thật sự vô thời hạn — có
# thể là nhiều ngày/tuần với tổ hợp đủ hiếm, chiếm liên tục CPU/RAM (thread pool
# NUMPY_SCAN_WORKERS) suốt khoảng thời gian đó cho tới khi 1 trong 3 điều kiện trên xảy ra.
#
# ⚠️ LỊCH SỬ (để tránh nhầm lẫn khi đọc code cũ/log cũ):
#   - Bản đầu tiên: ADMIN_DRAW_MAX_ATTEMPTS = 200 triệu lượt — với tốc độ ước tính
#     ESTIMATED_DRAWS_PER_SECOND, chỉ mất ~22 PHÚT là chạm trần, ÂM THẦM bỏ cuộc dù mới
#     đi qua vài vạch checkpoint — đã bị coi là lỗi và sửa.
#   - Bản kế tiếp: ADMIN_DRAW_MAX_SECONDS = 6 tiếng (hằng số vẫn còn định nghĩa bên dưới
#     để tiện bật lại sau này nếu cần, nhưng KHÔNG còn được đọc ở đâu trong vòng lặp) —
#     đóng vai trò "van an toàn cuối", không phải giới hạn Admin thực tế sẽ chạm tới.
#   - Bản HIỆN TẠI: bỏ hẳn, không còn van thời gian nào nữa.
# =================================================================
ADMIN_DRAW_MAX_SECONDS = 6 * 3600  # ⚠️ KHÔNG CÒN ĐƯỢC DÙNG trong vòng lặp quét (xem
                                     # _draw_fated_elements_matching_exact()) — giữ lại
                                     # định nghĩa để dễ khôi phục sau này nếu cần, không
                                     # tự ý xoá biến để tránh vỡ code chỗ khác lỡ import.

# Ước lượng THÔ số lượt roll/giây của _draw_fated_elements() trên 1 máy chủ trung bình
# (benchmark thực tế đo được ~370.000/giây trên máy dev — cố ý đặt THẤP hơn hẳn để KHÔNG
# hứa hẹn ETA lạc quan quá tay nếu máy chủ thật chậm hơn) — CHỈ dùng để hiển thị ETA ước
# tính cho Admin xem TRƯỚC khi chạy, KHÔNG ảnh hưởng gì tới logic thật của vòng lặp.
ESTIMATED_DRAWS_PER_SECOND = 150_000

# Khoảng cách TỐI THIỂU (giây thật) giữa 2 lần edit tin nhắn tiến độ — tránh bị Discord
# rate-limit khi vòng lặp có thể kéo dài vài phút (edit quá dày sẽ bị Discord chặn).
PROGRESS_EDIT_MIN_INTERVAL = 4.0

# ⏱️ "VẠCH" (checkpoint) — cứ mỗi CHECKPOINT_INTERVAL_SECONDS giây THẬT trôi qua mà
# vòng lặp _draw_fated_elements_matching_exact() vẫn CHƯA trúng, bot tạm dừng, gợi ý
# Admin 1 tổ hợp DỄ ĐẠT HƠN (bớt 1 nguyên tố ở đúng rarity đang "kén" nhất — xem
# _suggest_relaxed_combo()), rồi CHỜ Admin bấm 1 trong 3 lựa chọn:
#     ✅ Đổi sang tổ hợp gợi ý -> vòng lặp CHUYỂN NGAY sang require_exact mới, tiếp
#        tục roll (KHÔNG mất lượt đã thử, chỉ đổi điều kiện khớp từ vạch này trở đi).
#     ❌ Không, tiếp tục thử tổ hợp cũ (hoặc Admin KHÔNG bấm gì, hết hạn chờ) -> vòng
#        lặp giữ NGUYÊN tổ hợp ban đầu, chạy tiếp tới vạch KẾ TIẾP.
#     🛑 Huỷ hẳn -> dừng THẬT SỰ ngay lập tức — đây là cách "tắt" DUY NHẤT của vòng lặp
#        ngoài lớp an toàn RAM (không còn van thời gian nào để "chờ chạm" nữa).
# Lặp lại đúng chu trình này ở mọi vạch cho tới khi trúng hoặc Admin huỷ — về lý thuyết
# có thể lặp vô hạn nếu Admin luôn bấm "Không"/không bấm gì và RAM vẫn còn dư.
CHECKPOINT_INTERVAL_SECONDS = 180.0  # 3 phút

# Thời gian chờ Admin bấm nút ở MỖI vạch trước khi tự coi là "Không, tiếp tục thử tổ
# hợp cũ" (giữ NGUYÊN, không phải huỷ).
CHECKPOINT_DECISION_TIMEOUT = 120.0


def _rarity_group_size(rarity_key: str) -> int:
    """Tổng số nguyên tố THẬT có trong 1 nhóm rarity (VD legendary = 3, mythical = 4)
    — dùng để biết trần TỐI ĐA có thể ép "đúng n" cho rarity đó. 0 nếu rarity_key lạ
    (không nên xảy ra, RARITY_ALIASES đã lọc trước)."""
    for rarity_key_iter, _, elements, _ in RARITY_GROUPS:
        if rarity_key_iter == rarity_key:
            return len(elements)
    return 0


def _group_exact_probability(elements: list[str], target_n: int) -> float:
    """Xác suất CHÍNH XÁC (không mô phỏng, tính toán học trực tiếp) rằng ĐÚNG
    `target_n` phần tử trong `elements` cùng trúng ĐỘC LẬP theo ELEMENT_ROLL_CHANCE của
    từng phần tử trong 1 lượt Bước 2 — nhóm luôn rất nhỏ (tối đa 4 phần tử ở Mythical)
    nên duyệt combinatorics trực tiếp (itertools.combinations) là đủ nhanh, không cần
    công thức nhị thức tổng quát (vốn chỉ đúng khi mọi xác suất bằng nhau).

    Trả về 0.0 nếu `target_n` âm hoặc lớn hơn số phần tử thật có (không thể đạt được)."""
    if target_n < 0 or target_n > len(elements):
        return 0.0
    total = 0.0
    for success_subset in combinations(elements, target_n):
        success_set = set(success_subset)
        prob = 1.0
        for el in elements:
            chance = ELEMENT_ROLL_CHANCE.get(el, 0.0)
            prob *= chance if el in success_set else (1 - chance)
        total += prob
    return total


def _common_count_distribution() -> dict[int, float]:
    """Phân phối xác suất CHÍNH XÁC của TỔNG số nguyên tố Common (cả 5 Thuần lẫn 3
    Kỹ Năng-loại) xuất hiện trong 1 lượt roll — là convolution giữa:
        - Phân phối Bước 1 (COMMON_PURE_COUNT_WEIGHTS, luôn cho ra 1-5 nguyên tố Thuần).
        - Phân phối số nguyên tố Kỹ Năng-loại (spirit/sacrifice/transformation, mỗi cái
          20% ĐỘC LẬP, 0-3), tính qua _group_exact_probability() cho từng giá trị 0..3.
    Dùng cho _estimate_combo_probability() khi Admin ép ĐÚNG số lượng Common cụ thể."""
    total_weight = sum(COMMON_PURE_COUNT_WEIGHTS.values())
    pure_dist = {c: w / total_weight for c, w in COMMON_PURE_COUNT_WEIGHTS.items()}
    skill_dist = {
        s: _group_exact_probability(COMMON_SKILL_ELEMENTS, s)
        for s in range(len(COMMON_SKILL_ELEMENTS) + 1)
    }
    combined: dict[int, float] = {}
    for c, pc in pure_dist.items():
        for s, ps in skill_dist.items():
            combined[c + s] = combined.get(c + s, 0.0) + pc * ps
    return combined


def _estimate_combo_probability(require_exact: dict[str, int]) -> float:
    """Xác suất ƯỚC TÍNH — thật ra là TÍNH CHÍNH XÁC bằng toán học (không phải mô
    phỏng/sample thử) — rằng 1 lượt _draw_fated_elements() ĐƠN LẺ sẽ khớp NGAY ĐÚNG
    điều kiện `require_exact`, bao gồm CẢ điều kiện ngầm định "rarity nào KHÔNG được
    liệt kê (trừ common) phải có ĐÚNG 0 phần tử" (loại hẳn khỏi kết quả).

    Dùng ở !cham_qua_cau_a để báo TRƯỚC cho Admin biết tổ hợp họ chọn hiếm cỡ nào (ước
    tính ETA) TRƯỚC KHI bắt đầu vòng lặp thử thật (có thể kéo dài vài phút) — KHÔNG ảnh
    hưởng gì tới kết quả roll thật, chỉ là con số hiển thị tham khảo."""
    prob = 1.0
    for rarity_key, _, elements, _ in RARITY_GROUPS:
        if rarity_key == "common":
            continue
        prob *= _group_exact_probability(elements, require_exact.get(rarity_key, 0))
    if "common" in require_exact:
        prob *= _common_count_distribution().get(require_exact["common"], 0.0)
    return prob


def _achievable_count_range_exact(require_exact: dict[str, int]) -> tuple[int, int] | None:
    """(min_total, max_total) — khoảng TỔNG số lượng nguyên tố CÓ THỂ đạt được khi MỖI
    rarity trong `require_exact` phải xuất hiện ĐÚNG số lượng đã cho, VÀ mọi rarity
    KHÔNG có mặt trong `require_exact` (trừ "common") KHÔNG được xuất hiện gì cả.

    Trả về None nếu CÓ ÍT NHẤT 1 rarity yêu cầu số lượng VƯỢT QUÁ số nguyên tố THẬT có
    trong nhóm đó (VD legendary:5 — nhóm chỉ có 3 phần tử — không thể nào đạt được dù
    thử bao nhiêu lần cũng vậy) — nơi gọi tự báo lỗi rõ ràng, KHÔNG lãng phí lượt thử.

    "common" là NGOẠI LỆ (xem docstring khối !cham_qua_cau_a phía trên):
        - NẾU "common" có mặt trong `require_exact` -> số Common cũng bị ép ĐÚNG, nên
          min_total == max_total == tổng tất cả `n` (mọi thứ đều cố định).
        - NẾU "common" KHÔNG có mặt -> phần Common dao động tự do trong khoảng
          [1, _rarity_group_size("common")] (Bước 1 đảm bảo tối thiểu 1, tối đa là hết
          sạch nhóm Common) -> cộng khoảng này vào tổng các `n` cố định còn lại."""
    for rarity_key, n in require_exact.items():
        if n < 1 or n > _rarity_group_size(rarity_key):
            return None

    fixed_sum = sum(n for k, n in require_exact.items() if k != "common")
    if "common" in require_exact:
        total = fixed_sum + require_exact["common"]
        return total, total
    common_max = _rarity_group_size("common")
    return fixed_sum + 1, fixed_sum + common_max


def _suggest_relaxed_combo(require_exact: dict[str, int]) -> tuple[dict[str, int], int, float] | None:
    """Gợi ý 1 tổ hợp DỄ ĐẠT HƠN, dùng ở MỖI "vạch" checkpoint khi Admin đang chờ quá
    lâu — thử BỚT ĐÚNG 1 nguyên tố ở TỪNG rarity đang bị ép (n -> n-1, hoặc XOÁ hẳn
    khỏi require_exact nếu n-1 == 0 — "không liệt kê" cũng có nghĩa ĐÚNG 0, xem docstring
    khối !cham_qua_cau_a), rồi chọn phương án cho xác suất CAO NHẤT trong số đó — tức
    "bớt đúng 1 ở rarity đang kén nhất" (rarity có ELEMENT_ROLL_CHANCE thấp/nhóm nhỏ sẽ
    thường là ứng viên được bớt, vì bớt nó cải thiện xác suất nhiều nhất).

    KHÔNG đụng gì tới ràng buộc "common" nếu Admin không hề ép Common cụ thể (giữ đúng
    tinh thần "common không liệt kê = không giới hạn" của lệnh gốc).

    Trả về (require_exact_mới, target_count_mới, xác_suất_mới) — target_count_mới lấy
    ĐÚNG min_total của khoảng khả thi mới (_achievable_count_range_exact()), vì đây chỉ
    là 1 GỢI Ý mặc định, Admin có thể tự gõ lại lệnh với số khác nếu muốn tinh chỉnh
    thêm sau khi chấp nhận nới lỏng.

    Trả về None nếu require_exact rỗng (không có gì để bớt — không nên xảy ra vì lệnh
    gốc luôn có ít nhất 1 rarity được liệt kê) hoặc mọi phương án bớt đều KHÔNG cải
    thiện được xác suất so với hiện tại (tổ hợp đã ở dạng đơn giản nhất có thể)."""
    if not require_exact:
        return None

    current_prob = _estimate_combo_probability(require_exact)
    best: tuple[dict[str, int], int, float] | None = None

    for key, n in require_exact.items():
        candidate = dict(require_exact)
        new_n = n - 1
        if new_n <= 0:
            del candidate[key]
        else:
            candidate[key] = new_n

        achievable = _achievable_count_range_exact(candidate)
        if achievable is None:
            continue
        candidate_prob = _estimate_combo_probability(candidate)
        if candidate_prob <= current_prob:
            continue
        if best is None or candidate_prob > best[2]:
            best = (candidate, achievable[0], candidate_prob)

    return best


# =================================================================
# 🚀 QUÉT HÀNG LOẠT (numpy) — CHỈ dùng nội bộ bởi
# _draw_fated_elements_matching_exact() khi HAS_NUMPY=True. Toán học HOÀN TOÀN TƯƠNG
# ĐƯƠNG _draw_fated_elements() gốc, KHÔNG PHẢI 1 mô hình xác suất khác:
#   - Bước 1 (số nguyên tố Common THUẦN, weighted 1..5) -> random.choices() gốc chỉ
#     roll ĐÚNG 1 lần/lượt -> np.random.choice() vectorized N lượt cùng lúc, cùng
#     phân phối rời rạc (COMMON_PURE_COUNT_WEIGHTS chuẩn hoá thành xác suất).
#   - Bước 2, mỗi nhóm rarity (common-skill/legendary/mythical/godtier): MỌI nguyên tố
#     trong CÙNG 1 nhóm ở ELEMENT_ROLL_CHANCE có ĐÚNG CÙNG 1 % (VD 3 nguyên tố
#     Legendary đều 3%) -> tổng số nguyên tố TRÚNG trong nhóm đó = tổng N phép thử
#     Bernoulli(p) ĐỘC LẬP = ĐÚNG ĐỊNH NGHĨA phân phối Binomial(n, p) -> dùng thẳng
#     np.random.binomial(n, p, size=N), tương đương TOÁN HỌC 100% với vòng lặp
#     "for element, chance in ...: if random.random() < chance" gốc, chỉ nhanh hơn
#     nhiều lần vì numpy tính hàng loạt bằng C thay vì bytecode Python từng lượt.
#   - Vì các nguyên tố CÙNG NHÓM có % bằng nhau, "trong N lượt trúng bao nhiêu nguyên
#     tố cụ thể nào" phân bố ĐỀU giữa mọi tổ hợp con có cùng kích thước (đối xứng do %
#     bằng nhau) -> _reconstruct_drawn_from_counts() bên dưới dùng random.sample() để
#     chọn NGƯỢC LẠI đúng nguyên tố cụ thể 1 cách công bằng, khớp lại chính xác phân
#     phối gốc — KHÔNG bịa/ép tổ hợp giả.
# Việc so khớp require_exact chỉ cần ĐẾM theo rarity (không cần biết nguyên tố cụ thể
# nào) nên toàn bộ quá trình TÌM tổ hợp khớp có thể làm hoàn toàn bằng số đếm, chỉ khi
# đã TÌM THẤY 1 lượt khớp mới cần suy ngược ra đúng nguyên tố cụ thể (1 lần duy nhất).
# =================================================================
_COMMON_PURE_COUNT_VALUES = list(COMMON_PURE_COUNT_WEIGHTS.keys())
_COMMON_PURE_COUNT_PROBS = (
    [w / sum(COMMON_PURE_COUNT_WEIGHTS.values()) for w in COMMON_PURE_COUNT_WEIGHTS.values()]
    if HAS_NUMPY else None
)
# % chung của MỖI nhóm (đã xác nhận đồng nhất trong ELEMENT_ROLL_CHANCE — xem docstring
# trên) — lấy trực tiếp từ dict gốc, KHÔNG hard-code lại số, để nếu sau này ai đó lỡ
# sửa ELEMENT_ROLL_CHANCE thành 2 nguyên tố cùng nhóm nhưng KHÁC % nhau, phép Binomial
# này sẽ ÂM THẦM SAI (xem assert khởi động module bên dưới để bắt lỗi đó sớm).
_COMMON_SKILL_P = ELEMENT_ROLL_CHANCE[COMMON_SKILL_ELEMENTS[0]]
_LEGENDARY_P = ELEMENT_ROLL_CHANCE[LEGENDARY_ELEMENTS[0]]
_MYTHICAL_P = ELEMENT_ROLL_CHANCE[MYTHICAL_ELEMENTS[0]]
_GODTIER_P = ELEMENT_ROLL_CHANCE[GODTIER_ELEMENTS[0]]
assert all(ELEMENT_ROLL_CHANCE[e] == _COMMON_SKILL_P for e in COMMON_SKILL_ELEMENTS), \
    "COMMON_SKILL_ELEMENTS phải cùng % — nếu không, đường quét numpy (Binomial) sẽ sai"
assert all(ELEMENT_ROLL_CHANCE[e] == _LEGENDARY_P for e in LEGENDARY_ELEMENTS), \
    "LEGENDARY_ELEMENTS phải cùng % — nếu không, đường quét numpy (Binomial) sẽ sai"
assert all(ELEMENT_ROLL_CHANCE[e] == _MYTHICAL_P for e in MYTHICAL_ELEMENTS), \
    "MYTHICAL_ELEMENTS phải cùng % — nếu không, đường quét numpy (Binomial) sẽ sai"

# Số lượt roll giả lập/1 batch numpy, TÍNH TRÊN MỖI LUỒNG (tổng thật/vòng =
# NUMPY_BATCH_SIZE * NUMPY_SCAN_WORKERS, xem _numpy_batch_scan_parallel()).
#
# ⚠️ ĐÃ TĂNG từ 500k lên 2 triệu (bản đa luồng) — LÝ DO: mỗi "vòng" tốn 1 khoản CHI PHÍ
# ĐIỀU PHỐI CỐ ĐỊNH (tạo N future qua ThreadPoolExecutor + asyncio.gather() chờ đủ N
# luồng xong) KHÔNG PHỤ THUỘC batch_n lớn hay nhỏ — batch càng NHỎ, tỉ trọng chi phí
# này càng CHIẾM NHIỀU % thời gian mỗi vòng (đo thực tế: batch 500k/luồng chỉ đạt ~50
# triệu lượt/giây với 20 luồng, THAY VÌ gần ~400 triệu/giây lý thuyết — phần lớn chênh
# lệch này là do tỉ trọng điều phối, KHÔNG PHẢI do lock contention nữa vì đã sửa dùng
# Generator độc lập/luồng). Batch lớn hơn -> mỗi luồng "gánh" nhiều việc hơn mỗi lần
# điều phối -> tỉ trọng overhead giảm -> throughput/giây tăng.
#
# ĐÁNH ĐỔI: batch CÀNG LỚN thì RAM TẠM (transient) dùng mỗi vòng CÀNG NHIỀU — mỗi
# luồng cấp 5 mảng int64 kích thước batch_n (common_pure/common_skill/legendary/
# mythical/godtier) rồi giải phóng ngay sau khi tính mask, nên đây là RAM THOÁNG QUA
# (không tích luỹ qua nhiều vòng), nhưng vẫn cần đủ RAM TRỐNG tại 1 THỜI ĐIỂM để chứa
# hết. Ước lượng: batch_n * 5 mảng * 8 byte/phần tử * NUMPY_SCAN_WORKERS luồng. Với
# 2 triệu/luồng * 20 luồng (máy 20 luồng CPU) ≈ 1.6 GB RAM tạm mỗi vòng — chấp nhận
# được trên hầu hết máy chủ hiện đại (RAM >= 4-8GB). Nếu server RAM thấp/gặp lỗi hết
# bộ nhớ (MemoryError), HẠ số này xuống (VD 500_000 như bản gốc, hoặc 1_000_000) —
# KHÔNG ảnh hưởng gì tới tính đúng đắn, chỉ đổi lại tỉ trọng overhead/RAM.
NUMPY_BATCH_SIZE = 2_000_000

# 🛡️ VAN AN TOÀN HỆ THỐNG — kiểm tra SAU MỖI VÒNG quét (không phải mỗi checkpoint 3
# phút, để phản ứng NGAY LẬP TỨC nếu có dấu hiệu bất thường, không đợi tới vạch kế) —
# nếu RAM khả dụng của máy chủ tụt xuống dưới 1 trong 2 ngưỡng dưới đây, TOÀN BỘ vòng
# lặp quét (kể cả đang thử tổ hợp gì) DỪNG NGAY, KHÔNG hỏi Admin, KHÔNG chờ checkpoint
# — vì lúc RAM cạn kiệt thật, hỏi qua Discord (cần thêm bộ nhớ dựng embed/HTTP request)
# có thể chính là giọt nước tràn ly khiến máy càng thêm nặng/treo.
SAFETY_MAX_RAM_PERCENT = 90.0      # % RAM ĐÃ DÙNG của CẢ máy — chạm/vượt là dừng.
SAFETY_MIN_FREE_RAM_MB = 512.0     # RAM khả dụng (available) tối thiểu — dưới mức này
                                     # dù % chưa chạm 90 cũng dừng (an toàn kép cho máy
                                     # có ít RAM tổng, % 90 vẫn có thể còn hàng GB trống
                                     # trên máy RAM lớn nhưng chỉ còn vài trăm MB trên
                                     # máy RAM nhỏ).


def _system_safety_reason() -> str | None:
    """Trả về 1 chuỗi lý do NGẮN nếu hệ thống đang ở trạng thái KHÔNG AN TOÀN để tiếp
    tục quét (RAM khả dụng quá thấp — xem 2 ngưỡng ở trên), None nếu an toàn (hoặc
    KHÔNG cài psutil — không giám sát được thì coi như an toàn, KHÔNG tự ý chặn tính
    năng chính chỉ vì thiếu 1 thư viện optional, giống triết lý HAS_NUMPY).

    Gọi hàm này CỰC RẺ (vài micro-giây, đọc thẳng số liệu OS đã có sẵn, KHÔNG tự quét/
    tính toán gì nặng) nên an toàn để gọi SAU MỖI VÒNG quét mà không ảnh hưởng throughput
    thật."""
    if not HAS_PSUTIL:
        return None
    try:
        mem = psutil.virtual_memory()
    except Exception:
        return None  # lỗi đọc RAM (hiếm, phụ thuộc OS) -> không chặn, coi như an toàn.

    if mem.percent >= SAFETY_MAX_RAM_PERCENT:
        return f"RAM hệ thống đã dùng **{mem.percent:.0f}%** (vượt ngưỡng an toàn {SAFETY_MAX_RAM_PERCENT:.0f}%)"
    free_mb = mem.available / (1024 * 1024)
    if free_mb < SAFETY_MIN_FREE_RAM_MB:
        return f"RAM khả dụng chỉ còn **{free_mb:.0f}MB** (dưới ngưỡng an toàn {SAFETY_MIN_FREE_RAM_MB:.0f}MB)"
    return None

# Benchmark THÔ số lượt/giây khi CÓ numpy, TRÊN ĐÚNG 1 LUỒNG (đo thực tế ~batch 500k
# mất <10ms/lần trên máy dev) — CHỈ dùng hiển thị ETA cho Admin xem trước, KHÔNG ảnh
# hưởng logic quét thật. Thấp hơn hẳn số đo thật để không hứa hẹn ETA lạc quan quá tay.
ESTIMATED_DRAWS_PER_SECOND_NUMPY_SINGLE_THREAD = 20_000_000

# Tốc độ ƯỚC TÍNH khi chạy ĐA LUỒNG thật (xem _numpy_batch_scan_parallel()) — nhân
# thẳng theo NUMPY_SCAN_WORKERS (số core CPU máy chủ, tự động qua os.cpu_count()).
# Đây là ước tính LẠC QUAN (giả định tăng tốc tuyến tính hoàn hảo theo số core) — thực
# tế có thể thấp hơn đôi chút do chi phí điều phối luồng (ThreadPoolExecutor overhead),
# nhưng đủ gần để Admin có cái nhìn ETA hợp lý, không cần đo benchmark riêng cho từng
# số core khác nhau.
ESTIMATED_DRAWS_PER_SECOND_NUMPY = ESTIMATED_DRAWS_PER_SECOND_NUMPY_SINGLE_THREAD * NUMPY_SCAN_WORKERS


def _reconstruct_drawn_from_counts(common_pure_n: int, common_skill_n: int,
                                     legendary_n: int, mythical_n: int, godtier_n: int) -> list[str]:
    """Suy NGƯỢC ra danh sách nguyên tố CỤ THỂ từ đúng số đếm mỗi nhóm — xem docstring
    khối QUÉT HÀNG LOẠT ở trên để biết vì sao random.sample() ở đây cho ra phân phối
    CÔNG BẰNG/khớp chính xác _draw_fated_elements() gốc (mọi nguyên tố cùng nhóm có %
    bằng nhau). Gọi ĐÚNG 1 LẦN khi đã tìm thấy 1 lượt khớp (không phải mỗi lượt thử)."""
    drawn: set[str] = set()
    drawn |= set(random.sample(COMMON_PURE_ELEMENTS, common_pure_n))
    drawn |= set(random.sample(COMMON_SKILL_ELEMENTS, common_skill_n))
    drawn |= set(random.sample(LEGENDARY_ELEMENTS, legendary_n))
    drawn |= set(random.sample(MYTHICAL_ELEMENTS, mythical_n))
    drawn |= set(random.sample(GODTIER_ELEMENTS, godtier_n))
    return sorted(drawn)


def _numpy_batch_scan(batch_n: int, current_require: dict[str, int], current_target: int,
                       rng=None):
    """1 batch `batch_n` lượt "thẩm định" giả lập cùng lúc (vectorized) — trả về
    index (int) của lượt ĐẦU TIÊN khớp đúng current_require/current_target trong batch
    này, hoặc None nếu không lượt nào khớp. Nếu có khớp, trả kèm luôn 5 số đếm thật của
    đúng lượt đó (để _reconstruct_drawn_from_counts() dùng), tránh phải chạy lại.

    `rng` — 1 `np.random.Generator` ĐỘC LẬP (xem _numpy_scan_rngs ở trên) để gọi từ
    NHIỀU LUỒNG cùng lúc an toàn/nhanh, KHÔNG tranh chấp khoá với nhau. None (mặc định)
    -> rơi về `np.random` module-level (RandomState toàn cục) như cũ, CHỈ an toàn khi
    gọi từ ĐÚNG 1 luồng (đường thuần Python/gọi lẻ, KHÔNG dùng None trong
    _numpy_batch_scan_parallel())."""
    sampler = rng if rng is not None else np.random
    common_pure = sampler.choice(_COMMON_PURE_COUNT_VALUES, size=batch_n, p=_COMMON_PURE_COUNT_PROBS)
    common_skill = sampler.binomial(len(COMMON_SKILL_ELEMENTS), _COMMON_SKILL_P, size=batch_n)
    legendary = sampler.binomial(len(LEGENDARY_ELEMENTS), _LEGENDARY_P, size=batch_n)
    mythical = sampler.binomial(len(MYTHICAL_ELEMENTS), _MYTHICAL_P, size=batch_n)
    godtier = sampler.binomial(len(GODTIER_ELEMENTS), _GODTIER_P, size=batch_n)

    common_total = common_pure + common_skill
    total = common_total + legendary + mythical + godtier

    mask = (total == current_target)
    if "legendary" in current_require:
        mask &= (legendary == current_require["legendary"])
    else:
        mask &= (legendary == 0)
    if "mythical" in current_require:
        mask &= (mythical == current_require["mythical"])
    else:
        mask &= (mythical == 0)
    if "godtier" in current_require:
        mask &= (godtier == current_require["godtier"])
    else:
        mask &= (godtier == 0)
    if "common" in current_require:
        mask &= (common_total == current_require["common"])

    hit_indices = np.flatnonzero(mask)
    if hit_indices.size == 0:
        return None
    idx = int(hit_indices[0])
    return (
        int(common_pure[idx]), int(common_skill[idx]),
        int(legendary[idx]), int(mythical[idx]), int(godtier[idx]),
    )


async def _numpy_batch_scan_parallel(batch_n: int, current_require: dict[str, int],
                                       current_target: int) -> tuple:
    """Chạy `NUMPY_SCAN_WORKERS` lần `_numpy_batch_scan(batch_n, ...)` SONG SONG THẬT
    trên nhiều luồng CPU (qua `_numpy_scan_executor`, xem docstring "🧵 ĐA LUỒNG" đầu
    file để biết vì sao threading tăng tốc được ở đây dù có GIL) — mỗi luồng chạy 1
    batch ĐỘC LẬP (không chia sẻ mảng với nhau, mỗi lần gọi np.random.* tự sinh RNG
    riêng của luồng đó, không cần khoá gì thêm vì không có state dùng chung).

    Trả về (hit, total_scanned):
        - `hit`: kết quả 5-tuple từ ĐÚNG 1 batch trúng đầu tiên tìm thấy (thứ tự luồng
          nào trả về "hit" trước — KHÔNG nhất thiết là luồng có index thấp nhất, vì các
          luồng chạy song song thật, không có nghĩa "lượt roll" nào có trước/sau —
          _draw_fated_elements_matching_exact() gốc cũng không quan tâm thứ tự, chỉ
          cần 1 kết quả THẬT SỰ khớp là đủ, không có khái niệm "làm giả tuần tự").
        - `total_scanned`: tổng số lượt ĐÃ quét qua ở TOÀN BỘ N luồng trong đợt này
          (= batch_n * NUMPY_SCAN_WORKERS, không phụ thuộc có trúng hay không) — dùng
          để cộng dồn đúng `attempt` cho ETA/hiển thị tiến độ.

    Nếu KHÔNG luồng nào trúng, trả về (None, batch_n * NUMPY_SCAN_WORKERS).

    ⚠️ MỖI luồng ĐƯỢC GIAO ĐÚNG 1 `np.random.Generator` riêng từ `_numpy_scan_rngs`
    (khớp theo index, KHÔNG dùng `np.random.*` toàn cục) — xem ghi chú "BUG ĐÃ SỬA"
    ngay phía trên `_numpy_scan_rngs` để biết vì sao dùng RandomState toàn cục ở đây sẽ
    khiến 20 luồng tranh chấp 1 khoá chung, làm CHẬM HƠN cả chạy 1 luồng."""
    loop = asyncio.get_running_loop()
    futures = [
        loop.run_in_executor(
            _numpy_scan_executor, _numpy_batch_scan, batch_n, current_require, current_target,
            _numpy_scan_rngs[worker_idx],
        )
        for worker_idx in range(NUMPY_SCAN_WORKERS)
    ]
    results = await asyncio.gather(*futures)
    total_scanned = batch_n * NUMPY_SCAN_WORKERS
    for result in results:
        if result is not None:
            return result, total_scanned
    return None, total_scanned


async def _cancel_pending_task(task: "asyncio.Task | None") -> None:
    """Huỷ AN TOÀN 1 task nền (VD checkpoint UI đang chờ Admin bấm) — dùng ở MỌI điểm
    return sớm của _draw_fated_elements_matching_exact() (trúng/hết giờ/an toàn) để
    dọn sạch task checkpoint có thể vẫn đang treo (Admin chưa kịp bấm) trước khi hàm
    thoát hẳn, tránh 1 task "mồ côi" (orphaned) tiếp tục chạy nền vô ích sau khi kết
    quả đã được trả về, hoặc gây cảnh báo "Task exception was never retrieved" nếu nó
    lỡ raise lỗi mà không ai await .result()/.exception() nữa."""
    if task is None or task.done():
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass  # Đúng dự tính — task tự huỷ sạch sẽ, không có gì bất thường để ghi log.
    except Exception:
        # Lỗi KHÁC CancelledError khi đang dọn dẹp (hiếm) -> vẫn ghi log để tra cứu
        # sau, KHÔNG để lan ra làm gián đoạn việc trả kết quả chính của hàm gọi.
        _log.exception("!cham_qua_cau_a: lỗi bất ngờ khi huỷ task checkpoint đang treo")


async def _draw_fated_elements_matching_exact(target_count: int,
                                                require_exact: dict[str, int],
                                                progress_callback=None,
                                                checkpoint_callback=None) -> dict:
    """Lặp _draw_fated_elements() (RNG THẬT, không tự chế) cho tới khi ra ĐÚNG
    `target_count` nguyên tố VÀ khớp ĐÚNG số lượng từng rarity trong `require_exact` —
    dùng RIÊNG cho !cham_qua_cau_a. ⚠️ KHÔNG còn giới hạn thời gian nào — vòng lặp chạy
    KHÔNG GIỚI HẠN SỐ LƯỢT LẪN KHÔNG GIỚI HẠN THỜI GIAN, chỉ dừng khi (1) trúng đúng tổ
    hợp, (2) Admin chủ động bấm 🛑 Huỷ hẳn ở checkpoint_callback, hoặc (3) lớp an toàn
    RAM (_system_safety_reason()) phát hiện máy chủ sắp cạn bộ nhớ. Nếu Admin không bấm
    gì ở BẤT KỲ checkpoint nào (ngủ quên, mất mạng, tắt Discord...), tiến trình sẽ tiếp
    tục quét thật sự VÔ THỜI HẠN — có thể kéo dài nhiều ngày/tuần với tổ hợp đủ hiếm,
    chiếm liên tục CPU/RAM (thread pool NUMPY_SCAN_WORKERS) suốt thời gian đó.
    `await asyncio.sleep(0)` định kỳ (mỗi 5000 lượt ở đường thuần Python, hoặc mỗi
    NUMPY_BATCH_SIZE lượt ở đường numpy — xem bên dưới) để NHƯỜNG event loop, tránh
    treo bot (mất heartbeat Discord) khi tổ hợp Admin chọn hiếm, cần thử rất nhiều vòng.

    🚀 TỐC ĐỘ: nếu môi trường chạy bot CÓ cài `numpy`, hàm này tự động quét theo LÔ
    (NUMPY_BATCH_SIZE lượt/lần, vectorized) thay vì từng lượt một — nhanh hơn đường
    thuần Python cũ NHIỀU BẬC (xem _numpy_batch_scan()/khối "QUÉT HÀNG LOẠT" ngay
    trước hàm này để biết vì sao đây là phép tính TƯƠNG ĐƯƠNG toán học, không phải 1
    mô hình xác suất khác/gần đúng). KHÔNG cài numpy -> tự rơi về đường vòng lặp thuần
    Python cũ, hành vi/kết quả giống hệt bản trước, chỉ chậm hơn.

    `progress_callback(attempt, elapsed_seconds)` (optional, await nếu coroutine) — edit
    1 tin nhắn tiến độ mỗi PROGRESS_EDIT_MIN_INTERVAL giây, KHÔNG ảnh hưởng logic roll.

    `checkpoint_callback(attempt, elapsed_seconds, require_exact_hiện_tại,
    target_count_hiện_tại)` (optional, await) — LÊN LỊCH mỗi CHECKPOINT_INTERVAL_SECONDS
    giây THẬT trôi qua (xem hằng số đầu file) để HỎI nơi gọi (VD !cham_qua_cau_a hiện
    UI nút bấm cho Admin) muốn làm gì tiếp.

    ⚠️ CHẠY NỀN, KHÔNG CHẶN QUÉT: callback này được bọc trong 1 `asyncio.Task` chạy
    SONG SONG với vòng lặp quét — KHÔNG `await` trực tiếp (khác bản cũ, từng khiến quét
    ĐỨNG HẲN LẠI tới khi Admin bấm nút hoặc hết CHECKPOINT_DECISION_TIMEOUT giây; nếu
    Admin vắng mặt/ngủ quên bấm suốt cả phiên chạy nhiều giờ, tới 2/3 thời gian THẬT SỰ
    chỉ dùng để "đứng im chờ", không hề quét gì — đã xảy ra thật, xem thảo luận đã chốt
    với người dùng). Từ bản này, việc quét TIẾP TỤC full tốc độ trong lúc UI đang hiện
    chờ quyết định; quyết định (nếu có) chỉ được ÁP DỤNG NGAY tại vòng lặp kế tiếp sau
    khi task hoàn tất, KHÔNG làm mất bất kỳ lượt nào đã quét trong lúc chờ.

    PHẢI trả về 1 dict:
        {"action": "continue"}                                   — giữ nguyên, thử tiếp.
        {"action": "switch", "require_exact": {...}, "target_count": n} — ĐỔI NGAY điều
            kiện khớp từ đây trở đi (KHÔNG mất lượt đã thử, chỉ đổi mục tiêu).
        {"action": "cancel"}                                      — dừng THẬT SỰ ngay —
            đây là cách "tắt" CHÍNH của vòng lặp (KHÔNG phải chờ chạm giới hạn thời gian).
    Bỏ qua (coi như "continue") nếu callback trả về thiếu/sai định dạng, để 1 lỗi nhỏ ở
    tầng UI không làm crash toàn bộ vòng lặp roll đang chạy dở.

    ⚠️ `progress_callback` KHÔNG được gọi trong lúc 1 checkpoint đang hiện UI chờ Admin
    (từ lúc lên lịch tới lúc task hoàn tất) — cả 2 cùng edit chung 1 tin nhắn Discord,
    progress edit chen vào giữa sẽ XOÁ MẤT nút bấm đang hiện. Checkpoint UI đã tự hiện
    đủ attempt/elapsed cần thiết, không mất thông tin gì khi tạm ẩn progress trong lúc này.

    Điều kiện khớp (áp dụng theo require_exact/target_count HIỆN HÀNH, có thể đã bị
    checkpoint_callback đổi giữa chừng):
        1. MỌI rarity thật sự có mặt trong kết quả (đếm > 0) đều phải nằm trong
           require_exact hiện hành (hoặc là "common" nếu "common" không bị ép cụ thể).
        2. MỖI rarity trong require_exact hiện hành phải có ĐÚNG BẰNG số lượng đã cho.

    Trả về dict:
        {"drawn": list[str] | None, "attempts": int,
         "reason": "found"|"exhausted"|"cancelled"|"aborted_safety",
         "require_exact": dict, "target_count": int}
        — ⚠️ "exhausted" giờ KHÔNG BAO GIỜ được trả về nữa (van thời gian đã bị bỏ hẳn) —
        giữ lại trong type hint/nơi gọi CHỈ để không phá code cũ lỡ còn kiểm tra nhánh
        này, KHÔNG PHẢI vì nó còn xảy ra được. Muốn khôi phục van thời gian thì thêm lại
        đúng đoạn `if elapsed >= ADMIN_DRAW_MAX_SECONDS: ...` đã bị xoá khỏi vòng lặp.
        "cancelled" — Admin chủ động dừng qua nút 🛑 Huỷ hẳn.
        "aborted_safety" — TỰ ĐỘNG dừng NGAY (KHÔNG hỏi Admin, KHÔNG đợi checkpoint) vì
        phát hiện hệ thống KHÔNG AN TOÀN để tiếp tục (RAM cạn kiệt — xem
        _system_safety_reason(), hoặc numpy cấp phát mảng thất bại giữa chừng —
        MemoryError thật) — nơi gọi nên hiện rõ lý do (`safety_reason`) cho Admin biết
        VÌ SAO bị dừng đột ngột, tránh tưởng nhầm là bug.
        "require_exact"/"target_count" trả kèm là bản CUỐI CÙNG đang áp dụng lúc kết
        thúc (có thể khác bản Admin gõ ban đầu nếu đã đổi qua checkpoint) — nơi gọi
        dùng để hiển thị đúng tổ hợp thật sự đã áp dụng, tránh báo nhầm tổ hợp cũ."""
    current_target = target_count
    current_require = dict(require_exact)
    allowed_keys = set(current_require.keys()) | {"common"}

    start_time = time.monotonic()
    last_progress_at = start_time
    last_checkpoint_at = start_time
    attempt = 0

    # 🚩 CHECKPOINT DẠNG TASK NỀN (KHÔNG BLOCKING) — xem docstring "KHÔNG ĐỨNG IM CHỜ
    # ADMIN" ở trên. `pending_checkpoint_task` khác None nghĩa là ĐANG có 1 checkpoint
    # hiện UI chờ Admin bấm (tối đa CHECKPOINT_DECISION_TIMEOUT giây) — trong lúc đó,
    # vòng lặp quét bên dưới VẪN chạy hết tốc lực, KHÔNG await task này.
    pending_checkpoint_task: "asyncio.Task | None" = None

    while True:
        # 🚀 Đường NHANH (numpy có sẵn) — quét NUMPY_BATCH_SIZE lượt cùng lúc thay vì
        # từng lượt một, xem docstring _numpy_batch_scan()/khối "QUÉT HÀNG LOẠT" phía
        # trên. Toán học tương đương 100% đường thuần Python bên dưới, chỉ nhanh hơn
        # nhiều bậc vì tính hàng loạt bằng numpy (C) thay vì bytecode Python từng lượt.
        if HAS_NUMPY:
            # 🧵 N luồng CPU chạy song song thật (xem docstring _numpy_batch_scan_parallel())
            # thay vì 1 batch đơn luồng — tăng thông lượng gần theo số core máy chủ thật,
            # KHÔNG thay đổi gì về toán học/độ chính xác so với bản đơn luồng trước đó.
            #
            # ⚠️ MemoryError THẬT (numpy không cấp phát đủ RAM cho 1 trong các mảng
            # batch_n) -> KHÔNG để crash toàn bộ bot process — bắt lại NGAY, coi như tín
            # hiệu "hệ thống không an toàn", dừng vòng lặp NGAY LẬP TỨC (giống hệt nhánh
            # _system_safety_reason() bên dưới, nhưng đây là bằng chứng CỨNG — đã THẬT
            # SỰ hết RAM, không chỉ là dự đoán qua % còn dư).
            try:
                hit, scanned = await _numpy_batch_scan_parallel(NUMPY_BATCH_SIZE, current_require, current_target)
            except MemoryError:
                await _cancel_pending_task(pending_checkpoint_task)
                return {
                    "drawn": None, "attempts": attempt, "reason": "aborted_safety",
                    "require_exact": current_require, "target_count": current_target,
                    "safety_reason": "Hết bộ nhớ (MemoryError) khi đang cấp phát mảng quét — đã dừng NGAY để bảo vệ máy chủ.",
                }
            except Exception as e:
                # ⚠️ VAN AN TOÀN CUỐI CÙNG cho CHẠY DÀI HẠN — bất kỳ lỗi lạ nào khác
                # (không phải MemoryError) xảy ra ở 1 trong N luồng (VD lỗi hiếm từ
                # ThreadPoolExecutor, lỗi numpy nội bộ) PHẢI được bắt lại ở đây, KHÔNG
                # để crash cả command đang chạy — đặc biệt quan trọng vì Admin CÓ THỂ
                # đang ngủ/vắng mặt lúc lỗi xảy ra (đã xảy ra thật), không có ai để
                # thấy traceback ngay lúc đó. Ghi lại đầy đủ qua _log.exception() để
                # tra cứu SAU, đồng thời dừng vòng lặp AN TOÀN (không tiếp tục quét mù
                # quáng khi có lỗi lạ chưa rõ nguyên nhân) thay vì lặp lại lỗi này liên
                # tục hàng triệu lần/giây tới khi chạm van 6 tiếng.
                _log.exception(
                    "!cham_qua_cau_a: lỗi bất ngờ trong _numpy_batch_scan_parallel() sau %s lượt thử", attempt
                )
                await _cancel_pending_task(pending_checkpoint_task)
                return {
                    "drawn": None, "attempts": attempt, "reason": "aborted_safety",
                    "require_exact": current_require, "target_count": current_target,
                    "safety_reason": (
                        f"Lỗi không mong muốn ({type(e).__name__}: {e}) — đã dừng NGAY. "
                        "Xem log console/file của bot để biết chi tiết đầy đủ (traceback)."
                    ),
                }
            attempt += scanned
            if hit is not None:
                await _cancel_pending_task(pending_checkpoint_task)
                drawn = _reconstruct_drawn_from_counts(*hit)
                return {
                    "drawn": drawn, "attempts": attempt, "reason": "found",
                    "require_exact": current_require, "target_count": current_target,
                }
        else:
            # 🐢 Đường CHẬM (KHÔNG có numpy) — vòng lặp thuần Python gốc, giữ NGUYÊN
            # hành vi cũ (chỉ dùng khi môi trường chạy bot chưa cài numpy).
            attempt += 1
            try:
                drawn = _draw_fated_elements()
            except Exception as e:
                # Cùng lý do với nhánh numpy ở trên — bắt MỌI lỗi lạ, ghi log, dừng AN
                # TOÀN thay vì crash/lặp lại lỗi vô hạn khi Admin có thể không có mặt.
                _log.exception(
                    "!cham_qua_cau_a: lỗi bất ngờ trong _draw_fated_elements() (đường thuần Python) sau %s lượt thử",
                    attempt,
                )
                await _cancel_pending_task(pending_checkpoint_task)
                return {
                    "drawn": None, "attempts": attempt, "reason": "aborted_safety",
                    "require_exact": current_require, "target_count": current_target,
                    "safety_reason": (
                        f"Lỗi không mong muốn ({type(e).__name__}: {e}) — đã dừng NGAY. "
                        "Xem log console/file của bot để biết chi tiết đầy đủ (traceback)."
                    ),
                }
            if len(drawn) == current_target:
                counts = Counter(element_rarity(el)[0] for el in drawn)
                if (
                    set(counts.keys()) <= allowed_keys
                    and all(counts.get(k, 0) == n for k, n in current_require.items())
                ):
                    await _cancel_pending_task(pending_checkpoint_task)
                    return {
                        "drawn": drawn, "attempts": attempt, "reason": "found",
                        "require_exact": current_require, "target_count": current_target,
                    }
            if attempt % 5000 != 0:
                continue  # đường chậm chỉ ghé qua khối thời gian/checkpoint mỗi 5000 lượt.

        # ⏱️ Khối THỜI GIAN/CHECKPOINT dùng CHUNG cho cả 2 đường — đường numpy ghé qua
        # đây SAU MỖI BATCH (batch đã đủ "dày" để không cần gộp thêm điều kiện gì
        # khác), đường thuần Python ghé qua mỗi 5000 lượt như cũ.
        await asyncio.sleep(0)
        now = time.monotonic()
        elapsed = now - start_time

        # 🛡️ Kiểm tra AN TOÀN NGAY SAU MỖI VÒNG — ưu tiên CAO NHẤT, đứng TRƯỚC cả van
        # thời gian ADMIN_DRAW_MAX_SECONDS bên dưới, vì đây là phản ứng với NGUY CƠ
        # THẬT (RAM cạn) đang xảy ra NGAY LÚC NÀY, không thể đợi tới van 6 tiếng hay
        # vạch checkpoint 3 phút — "tắt ngay lập tức" đúng nghĩa đen, KHÔNG hỏi Admin
        # (hỏi qua Discord tốn thêm tài nguyên đúng lúc máy đang thiếu).
        safety_reason = _system_safety_reason()
        if safety_reason is not None:
            await _cancel_pending_task(pending_checkpoint_task)
            return {
                "drawn": None, "attempts": attempt, "reason": "aborted_safety",
                "require_exact": current_require, "target_count": current_target,
                "safety_reason": safety_reason,
            }

        # ⚠️ ĐÃ BỎ van thời gian ADMIN_DRAW_MAX_SECONDS theo yêu cầu — vòng lặp giờ
        # KHÔNG còn tự dừng theo bất kỳ mốc giờ nào nữa. Chỉ còn đúng 2 cách dừng:
        #   1. _system_safety_reason() ở trên (RAM cạn) — vẫn giữ nguyên, không đổi.
        #   2. Admin chủ động bấm 🛑 Huỷ ở 1 trong các checkpoint (mỗi
        #      CHECKPOINT_INTERVAL_SECONDS giây) — nếu Admin không bấm (kể cả ngủ quên/
        #      mất kết nối), vòng lặp mặc định "continue" và chạy TIẾP VÔ THỜI HẠN.
        # Hằng số ADMIN_DRAW_MAX_SECONDS vẫn giữ nguyên trong file (không xoá định nghĩa,
        # phòng khi cần bật lại) nhưng KHÔNG còn được đọc ở đâu trong hàm này nữa.

        # ⚠️ KHÔNG gọi progress_callback trong lúc ĐANG có 1 checkpoint hiện UI chờ
        # Admin (pending_checkpoint_task khác None) — cả 2 đều edit CHUNG 1 tin nhắn
        # Discord (status_msg ở tầng Cog), nếu progress edit chen vào giữa lúc UI nút
        # bấm đang hiện sẽ XOÁ MẤT nút bấm đó (edit sau ghi đè edit trước, KHÔNG cộng
        # dồn) — bỏ qua progress trong khoảng này, checkpoint UI đã tự hiện đủ số liệu
        # attempt/elapsed cần thiết rồi, không mất thông tin gì.
        if progress_callback is not None and pending_checkpoint_task is None \
                and now - last_progress_at >= PROGRESS_EDIT_MIN_INTERVAL:
            last_progress_at = now
            await progress_callback(attempt, elapsed)

        if checkpoint_callback is not None:
            if pending_checkpoint_task is not None and pending_checkpoint_task.done():
                # Admin ĐÃ bấm nút (hoặc đã hết CHECKPOINT_DECISION_TIMEOUT giây) —
                # task nền đã xong, lấy quyết định ra và ÁP DỤNG NGAY, KHÔNG hề làm
                # gián đoạn quét (quét đã chạy liên tục suốt từ lúc hiện UI tới giờ).
                try:
                    decision = pending_checkpoint_task.result()
                except Exception:
                    # Lỗi ở tầng UI checkpoint (VD Discord API, bug ở CheckpointDecisionView)
                    # -> KHÔNG để crash vòng lặp quét đang chạy dở, coi như "continue" —
                    # nhưng vẫn GHI LOG lại để tra cứu sau (khác im lặng nuốt lỗi hoàn
                    # toàn như trước, đúng yêu cầu "chạy lâu + exception" cần thấy được).
                    _log.exception(
                        "!cham_qua_cau_a: lỗi bất ngờ trong checkpoint_callback() (UI hỏi Admin), coi như 'continue'"
                    )
                    decision = None
                pending_checkpoint_task = None
                last_checkpoint_at = now  # đếm lại chu kỳ TỪ LÚC quyết định vừa xong.
                action = (decision or {}).get("action") if isinstance(decision, dict) else None

                if action == "cancel":
                    return {
                        "drawn": None, "attempts": attempt, "reason": "cancelled",
                        "require_exact": current_require, "target_count": current_target,
                    }
                if action == "switch" and isinstance(decision.get("require_exact"), dict) \
                        and isinstance(decision.get("target_count"), int):
                    current_require = decision["require_exact"]
                    current_target = decision["target_count"]
                    allowed_keys = set(current_require.keys()) | {"common"}
                # "continue" (hoặc bất kỳ giá trị lạ/thiếu nào khác) -> giữ nguyên,
                # thử tiếp tới vạch kế — KHÔNG raise lỗi, an toàn cho vòng lặp đang chạy.

            elif pending_checkpoint_task is None and now - last_checkpoint_at >= CHECKPOINT_INTERVAL_SECONDS:
                # Tới vạch mới -> LÊN LỊCH checkpoint dưới dạng task NỀN, KHÔNG await
                # ở đây — vòng lặp lặp lại NGAY LẬP TỨC, tiếp tục quét full tốc trong
                # lúc UI đang hiện chờ Admin quyết định (khác hẳn bản cũ: await thẳng
                # checkpoint_callback() khiến quét ĐỨNG HẲN LẠI tới khi Admin bấm/hết
                # 120s timeout — đây chính là nguyên nhân 1 lần chạy 6 tiếng thật ra
                # chỉ quét hiệu quả ~1/3 thời gian nếu Admin vắng mặt/ngủ quên bấm).
                pending_checkpoint_task = asyncio.create_task(
                    checkpoint_callback(attempt, elapsed, current_require, current_target)
                )


def _combo_label(require_exact: dict[str, int], target_count: int) -> str:
    """Chuỗi hiển thị ngắn gọn 1 tổ hợp, VD 'legendary:2,mythical:1 (tổng 5)' — dùng
    chung ở tin nhắn checkpoint/kết quả để không lặp lại format ở nhiều nơi."""
    names = ", ".join(f"{k}:{n}" for k, n in require_exact.items())
    return f"`{names}` (tổng `{target_count}`)"


class CheckpointDecisionView(discord.ui.View):
    """UI 2 nút hiện ra ở MỖI "vạch" (CHECKPOINT_INTERVAL_SECONDS giây) trong lúc
    !cham_qua_cau_a vẫn đang thử — CHỈ đúng Admin đã gõ lệnh mới bấm được (đúng tinh
    thần interaction_check của các View khác trong dự án, VD cogs/start.py::GuideView).

    Hết hạn (CHECKPOINT_DECISION_TIMEOUT giây KHÔNG ai bấm) HOẶC bấm "Không" -> coi là
    "continue" (giữ nguyên tổ hợp cũ, thử tiếp tới vạch kế) — KHÔNG có gì khác biệt giữa
    2 trường hợp này về mặt hành vi, chỉ khác cách Admin chủ động hay bị động bỏ qua."""

    def __init__(self, author: discord.abc.User, suggestion: tuple[dict[str, int], int, float] | None):
        super().__init__(timeout=CHECKPOINT_DECISION_TIMEOUT)
        self.author = author
        self.suggestion = suggestion
        self.decision: dict = {"action": "continue"}  # mặc định nếu timeout/bấm Không.
        self.responded = asyncio.Event()

        if suggestion is None:
            # Không tìm được phương án nới lỏng nào tốt hơn -> vô hiệu nút Đổi, chỉ để
            # lại nút Không/Tiếp tục (Admin vẫn có thể chủ động bấm để khỏi chờ timeout).
            self.accept_button.disabled = True
            self.accept_button.label = "✅ (Không có gợi ý nào tốt hơn)"

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author.id:
            await interaction.response.send_message(
                "❌ Chỉ Admin đã gõ lệnh `!cham_qua_cau_a` mới bấm được nút này.", ephemeral=True
            )
            return False
        return True

    @discord.ui.button(label="✅ Đổi sang tổ hợp gợi ý", style=discord.ButtonStyle.success)
    async def accept_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.suggestion is not None:
            new_require, new_target, _ = self.suggestion
            self.decision = {"action": "switch", "require_exact": new_require, "target_count": new_target}
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(
            content=f"✅ Đã đổi sang tổ hợp {_combo_label(self.decision.get('require_exact', {}), self.decision.get('target_count', 0))} — tiếp tục thử...",
            view=self,
        )
        self.responded.set()
        self.stop()

    @discord.ui.button(label="❌ Không, tiếp tục thử tổ hợp cũ", style=discord.ButtonStyle.secondary)
    async def decline_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.decision = {"action": "continue"}
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="⏳ Giữ nguyên tổ hợp cũ — tiếp tục thử...", view=self)
        self.responded.set()
        self.stop()

    @discord.ui.button(label="🛑 Huỷ hẳn", style=discord.ButtonStyle.danger)
    async def cancel_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # ĐÂY là cách "tắt" THẬT SỰ của cả tiến trình — KHÔNG phải chờ chạm van an toàn
        # ADMIN_DRAW_MAX_SECONDS (6 tiếng, gần như không bao giờ Admin để chạy tới đó).
        self.decision = {"action": "cancel"}
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="🛑 Đã huỷ theo yêu cầu — đang dừng...", view=self)
        self.responded.set()
        self.stop()

    async def on_timeout(self):
        # Không ai bấm gì -> coi như "Không" (giữ nguyên) — self.decision đã mặc định
        # sẵn {"action": "continue"} từ __init__, chỉ cần báo hiệu cho nơi đang await.
        self.responded.set()


def _grant_awakened_elements(bot, user_id: int, drawn: list[str]) -> int:
    """Ghi `drawn` vào bot.player_awakened_elements[user_id] + cấp TOÀN BỘ Skill Sơ Cấp
    tương ứng vào bot.player_personal_skills[user_id] — TÁCH RA từ thân lệnh
    !cham_qua_cau gốc, dùng CHUNG cho cả lệnh đó LẪN !cham_qua_cau_a để không lệch
    logic cấp Skill giữa 2 nơi. Trả về tổng số Skill Sơ Cấp vừa cấp (dùng để build dòng
    tổng kết ở _build_awakening_embed()). KHÔNG tự gọi save_state() — nơi gọi tự gọi 1
    lần sau khi xong."""
    awakened = _awakened_elements(bot)
    awakened[user_id] = set(drawn)
    owned = _owned_skills(bot, user_id)
    total_skills_granted = 0
    for element in drawn:
        so_cap_keys = _so_cap_keys_for_element(element)
        owned.update(so_cap_keys)
        total_skills_granted += len(so_cap_keys)
    return total_skills_granted


def _add_awakened_elements(bot, user_id: int, elements: list[str]) -> tuple[list[str], int]:
    """[ADMIN] CỘNG THÊM `elements` vào bot.player_awakened_elements[user_id] — KHÁC
    _grant_awakened_elements() ở trên (dùng cho !cham_qua_cau/!cham_qua_cau_a, GHI ĐÈ
    TOÀN BỘ set) — hàm này CHỈ THÊM những element CHƯA có, GIỮ NGUYÊN mọi element đã sở
    hữu từ trước, đúng ngữ nghĩa "cộng thêm" của !khoidau_add bên dưới (KHÔNG phải
    "reset lại từ đầu" như !kynang_reset + !cham_qua_cau).

    Trả về (danh_sách_element_MỚI_thật_sự_được_thêm, tổng_Skill_Sơ_Cấp_mới_cấp) —
    element nào đã có sẵn từ trước bị bỏ qua hoàn toàn (KHÔNG tính vào cả 2 giá trị trả
    về, KHÔNG cấp trùng Skill Sơ Cấp của element đó lần 2). Trả về ([], 0) nếu mọi
    element trong `elements` đều đã có sẵn — nơi gọi coi đây là no-op an toàn.

    KHÔNG tự gọi save_state() — nơi gọi tự gọi 1 lần sau khi xong."""
    awakened = _awakened_elements(bot)
    existing = awakened.setdefault(user_id, set())
    new_elements = [e for e in elements if e not in existing]
    if not new_elements:
        return [], 0

    existing.update(new_elements)
    owned = _owned_skills(bot, user_id)
    total_skills_granted = 0
    for element in new_elements:
        so_cap_keys = _so_cap_keys_for_element(element)
        owned.update(so_cap_keys)
        total_skills_granted += len(so_cap_keys)
    return new_elements, total_skills_granted


def _remove_awakened_elements(bot, user_id: int, elements: list[str]) -> tuple[list[str], list[str]]:
    """[ADMIN] GỠ `elements` khỏi bot.player_awakened_elements[user_id] — ngược lại
    _add_awakened_elements() ở trên, dùng cho !khoidau_remove bên dưới.

    ⚠️ CHỈ gỡ đúng Skill Sơ Cấp của element bị gỡ NẾU skill_key đó KHÔNG còn được
    element nào khác user vẫn đang giữ "cần tới" (_so_cap_keys_for_element() của element
    còn lại) — hiện tại mỗi element có bộ Skill Sơ Cấp RIÊNG (không trùng nhau giữa 2
    element khác nhau, xem data/personal_skills.py), nên trong thực tế check này gần
    như luôn cho phép gỡ hết, nhưng vẫn kiểm tra tường minh để an toàn nếu sau này 1
    Skill được gắn 2 element cùng lúc (has_element() cho phép nhiều element/skill).
    Cũng tự dọn SẠCH bot.player_skill_proficiency của đúng những skill_key vừa gỡ (nếu
    có) — Thông Thạo của 1 Skill không còn sở hữu thì không còn ý nghĩa gì để giữ lại,
    cùng tinh thần !kynang_reset (core/personal_skill_duel.py::
    dict[user_id, dict[skill_key, {"level","exp"}]]).

    Trả về (danh_sách_element_THẬT_SỰ_đã_gỡ, danh_sách_skill_key_THẬT_SỰ_đã_gỡ) —
    element nào user KHÔNG hề sở hữu bị bỏ qua (không tính vào giá trị trả về đầu).
    Nếu gỡ HẾT SẠCH mọi element user đang có -> tự xoá LUÔN entry user_id khỏi
    bot.player_awakened_elements (KHÔNG để lại set() rỗng) — đưa họ về đúng trạng thái
    "chưa từng !cham_qua_cau" (khớp cách `if target.id in awakened:` được dùng ở
    !cham_qua_cau_a để kiểm tra "đã thẩm định chưa"), cho phép !cham_qua_cau lại từ
    đầu nếu muốn, KHÔNG cần Admin gọi thêm !kynang_reset riêng.

    KHÔNG tự gọi save_state() — nơi gọi tự gọi 1 lần sau khi xong."""
    awakened = _awakened_elements(bot)
    existing = awakened.get(user_id, set())
    to_remove = [e for e in elements if e in existing]
    if not to_remove:
        return [], []

    existing.difference_update(to_remove)
    if existing:
        awakened[user_id] = existing
    else:
        awakened.pop(user_id, None)

    still_needed_skill_keys: set[str] = set()
    for element in existing:
        still_needed_skill_keys.update(_so_cap_keys_for_element(element))

    owned = _owned_skills(bot, user_id)
    proficiency = getattr(bot, "player_skill_proficiency", {}).get(user_id, {})
    removed_skill_keys: list[str] = []
    for element in to_remove:
        for skill_key in _so_cap_keys_for_element(element):
            if skill_key in still_needed_skill_keys:
                continue  # vẫn cần cho 1 element khác user còn giữ — KHÔNG gỡ.
            if skill_key in owned:
                owned.discard(skill_key)
                removed_skill_keys.append(skill_key)
            proficiency.pop(skill_key, None)

    return to_remove, removed_skill_keys


def _build_awakening_embed(member: discord.abc.User, drawn: list[str], total_skills_granted: int) -> discord.Embed:
    """Build embed KẾT QUẢ Thẩm Định — TÁCH RA từ thân lệnh !cham_qua_cau gốc, dùng
    CHUNG cho cả lệnh đó LẪN !cham_qua_cau_a, để 2 lệnh cho ra HÌNH THỨC giống hệt
    nhau (người xem không phân biệt được đâu là random thật/đâu là Admin ép kết quả)."""
    granted_lines = []
    for element in drawn:
        so_cap_keys = _so_cap_keys_for_element(element)
        rarity_key, rarity_display, _ = element_rarity(element)
        el_name = ELEMENT_DISPLAY_NAMES.get(element, element)
        if so_cap_keys:
            skill_names = ", ".join(PERSONAL_SKILLS[k]["name"] for k in so_cap_keys)
            line = f"{el_name} ({rarity_display}) — nhận: {skill_names}"
        else:
            line = (
                f"{el_name} ({rarity_display}) — ⚠️ chưa có Ma Pháp Sơ Cấp nào được "
                "ghi nhận, sẽ tự cập nhật khi dữ liệu bổ sung."
            )
        granted_lines.append(_ansi_line(line, _ANSI_CODE_BY_ELEMENT.get(element, "1;37")))

    glow_line = _glow_description(drawn, total_skills_granted)
    highest_key = _highest_rarity_key(drawn)
    summary_line = _ansi_line(
        f"📊 Tổng: {len(drawn)} Nguyên Tố · {total_skills_granted} Skill khởi đầu",
        _ANSI_CODE_BY_RARITY.get(highest_key, "1;37"),
    )
    ansi_block = "```ansi\n" + "\n".join(granted_lines + ["", summary_line]) + "\n```"

    embed = discord.Embed(
        title="🔮 Khối Cầu Pha Lê Thẩm Định",
        description=(
            f"{member.mention} đặt tay lên Khối Cầu — nó rung lên rồi bừng sáng...\n"
            f"{glow_line}\n\n"
            + ansi_block
        ),
        color=_highest_rarity_color(drawn),
    )
    embed.set_footer(
        text="Độ Thông Thạo của mọi Ma Pháp Sơ Cấp vừa nhận bắt đầu từ 0 — dùng /kynang để bắt đầu tu luyện. "
             "(Màu chữ ANSI chỉ hiện đúng trên desktop/web Discord, mobile sẽ thấy chữ trắng/xám.)"
    )
    return embed


# Alias tiếng Việt (gõ tay dễ hơn key nội bộ tiếng Anh) -> rarity_key thật trong
# RARITY_GROUPS — !cham_qua_cau_a chấp nhận CẢ 2 dạng (key tiếng Anh gốc lẫn alias
# dưới đây), không phân biệt hoa/thường.
RARITY_ALIASES: dict[str, str] = {
    "thuong": "common", "common": "common", "c": "common",
    "truyen_thuyet": "legendary", "legendary": "legendary", "l": "legendary",
    "than_thoai": "mythical", "mythical": "mythical", "m": "mythical",
    "than_cap": "godtier", "godtier": "godtier", "g": "godtier",
}


def _awakened_elements(bot) -> dict:
    """dict[user_id, set[element]] — MỖI người CHỈ có mặt ở đây SAU KHI đã chạm Quả
    Cầu đúng 1 lần (dùng luôn để làm cờ "đã thẩm định chưa", không cần field riêng) —
    persist qua core/storage.py, xem ghi chú ở đó."""
    if not hasattr(bot, "player_awakened_elements"):
        bot.player_awakened_elements = {}
    return bot.player_awakened_elements


def _so_cap_keys_for_element(element: str) -> list[str]:
    """Toàn bộ skill_key Sơ Cấp THUỘC ĐÚNG `element`, tra ĐỘNG từ PERSONAL_SKILLS TẠI
    THỜI ĐIỂM GỌI (không cache) — dùng chung cho CẢ !cham_qua_cau (lúc thẩm định lần
    đầu) LẪN _sync_element_so_cap_skills() (backfill sau này), để 2 nơi LUÔN tra ra
    cùng 1 kết quả nếu gọi cùng lúc, không lệch nhau."""
    # 🔮 Skill của MỌI phép Ma Thuật Sơ Cấp (kể cả Hoả Cầu = entry "fireball" có sẵn, không mang cờ path_locked)
    # đều KHÔNG tự cấp theo Nguyên Tố — tra thẳng từ data/magic_path.py::S1_SPELLS.
    from data import magic_path as _mp_lock
    _magic_path_keys = {s["skill_key"] for s in _mp_lock.S1_SPELLS.values()}
    return [
        key for key, sd in PERSONAL_SKILLS.items()
        if has_element(sd, element) and duel.get_skill_tier(sd) == "so_cap"
        # 🔮 Skill "path_locked" (Thủy Đạn/Phong Đao/Thạch Đạn/Trị Liệu/Giải Độc) + Hoả Cầu KHÔNG tự cấp theo
        # Nguyên Tố — chỉ mở khi người chơi luyện tới mốc niệm được (core/magic_path.py::grant_skill).
        and not sd.get("path_locked")
        and key not in _magic_path_keys
    ]


# Skill tier so_cap tự cấp theo Nguyên Tố mà ĐÃ CÓ LOGIC THẬT trong cog -> Hồn Thư được phép đếm/liệt kê.
# Thêm key vào đây khi một skill so_cap khác (VD Tinh Linh Sứ) được viết logic xong.
_LOGIC_SO_CAP_KEYS: set[str] = {duel.CHARM_SKILL_KEY}   # Nguyệt Ma Pháp: Quyến Rũ


def _magic_path_skill_keys_for_element(element: str) -> list[str]:
    """Skill của các phép Ma Thuật Sơ Cấp (data/magic_path.py::S1_SPELLS) thuộc `element` — KHÔNG tự cấp theo Nguyên Tố
    (xem _so_cap_keys_for_element), nhưng vẫn là Skill Sơ Cấp của hệ đó nên Hồn Thư phải đếm và liệt kê chúng."""
    from data import magic_path as _mp_show
    return [s["skill_key"] for s in _mp_show.S1_SPELLS.values()
            if s["element"] == element and s["skill_key"] in PERSONAL_SKILLS]


def _magic_path_s2_skill_keys_for_element(element: str) -> list[str]:
    """Skill của các phép Ma Thuật Trung Cấp TẤN CÔNG (data/magic_path.py::S2_SPELLS, Cấp 2) thuộc `element` — song song
    _magic_path_skill_keys_for_element() của Cấp 1. KHÔNG tự cấp theo Nguyên Tố / Thông Thạo, chỉ mở khi luyện Cấp 2 tới
    mốc niệm được (core/magic_path.py::grant_skill). Phép hỗ trợ Cấp 2 (Trị Liệu/Giải Độc) tái dùng skill Sơ Cấp nên không liệt kê lại."""
    from data import magic_path as _mp_s2
    return [s["skill_key"] for s in _mp_s2.S2_SPELLS.values()
            if s["branch"] == "attack" and s["element"] == element and s["skill_key"] in PERSONAL_SKILLS]


def _sync_element_so_cap_skills(bot, user_id: int) -> set:
    """🔄 BACKFILL — đảm bảo `user_id` sở hữu ĐỦ mọi Skill Sơ Cấp của TỪNG Nguyên Tố họ
    đã thẩm định (`_awakened_elements()`), tính lại NGAY TẠI THỜI ĐIỂM GỌI thay vì chỉ
    tin vào ảnh chụp nhanh lúc !cham_qua_cau.

    LÝ DO CẦN HÀM NÀY: !cham_qua_cau chỉ gọi owned.update(so_cap_keys) ĐÚNG 1 LẦN lúc
    thẩm định — nếu SAU ĐÓ bạn thêm 1 Skill Sơ Cấp MỚI cho 1 Nguyên Tố mà người này ĐÃ
    thẩm định từ trước, họ sẽ KHÔNG tự có Skill mới đó (owned set không tự "nghe" được
    thay đổi ở PERSONAL_SKILLS). Gọi hàm này ở bất kỳ điểm vào nào cần đọc danh sách
    Skill sở hữu mới nhất (`/kynang`, `/kynang_list`, `/hon_thu`) để tự bổ sung ngay,
    KHÔNG cần người chơi tự làm gì hay Admin phải chạy lệnh resync riêng.

    AN TOÀN VỚI `!kynang_take`: chỉ backfill NHỮNG Skill Sơ Cấp hiện có trong data mà
    user CHƯA sở hữu — nếu Admin đã chủ động thu hồi 1 Skill Sơ Cấp qua `!kynang_take`,
    lần gọi kế tiếp SẼ cấp lại nó (vì Nguyên Tố tương ứng vẫn đang "đã thẩm định") —
    đây là ĐÁNH ĐỔI có chủ đích: hàm này ưu tiên đảm bảo "đã thẩm định 1 hệ = luôn có
    ĐỦ Skill Sơ Cấp của hệ đó", còn muốn thu hồi VĨNH VIỄN 1 Skill Sơ Cấp cụ thể thì
    dùng `!kynang_reset` (xoá luôn cả Nguyên Tố, bắt thẩm định lại từ đầu) thay vì
    `!kynang_take` riêng lẻ.

    Trả về set các skill_key VỪA được bổ sung (rỗng nếu không có gì mới/chưa từng
    thẩm định) — nơi gọi có thể dùng để log/thông báo "vừa nhận thêm Skill mới" nếu
    muốn, nhưng KHÔNG bắt buộc phải làm gì với giá trị trả về."""
    awakened = _awakened_elements(bot).get(user_id)
    if not awakened:
        return set()
    owned = _owned_skills(bot, user_id)
    missing = {
        key
        for element in awakened
        for key in _so_cap_keys_for_element(element)
        if key not in owned
    }
    if missing:
        owned.update(missing)
    return missing


def magic_summary_lines(bot, user_id: int) -> list[str] | None:
    """Danh sách dòng hiển thị Ma Pháp cho Hồn Thư (cogs/soul_book.py) — MỖI dòng 1
    Nguyên Tố đã thẩm định, ĐÃ tô màu ANSI theo đúng nguyên tố (dùng chung
    _ANSI_CODE_BY_ELEMENT với !cham_qua_cau, KHÔNG lệch màu giữa 2 nơi), kèm số Skill
    Sơ Cấp hiện đang sở hữu / tổng số Skill Sơ Cấp CÓ THẬT của hệ đó (tự backfill
    TRƯỚC khi đếm qua _sync_element_so_cap_skills(), nên số liệu luôn mới nhất, kể cả
    nếu vừa có Skill Sơ Cấp mới được thêm vào data).

    Trả về None nếu user CHƯA từng !cham_qua_cau (cogs/soul_book.py tự hiển thị dòng
    placeholder gợi ý đi thẩm định thay vì danh sách rỗng gây hiểu nhầm là lỗi)."""
    _sync_element_so_cap_skills(bot, user_id)
    sync_all_element_tier_unlocks(bot, user_id)
    awakened = _awakened_elements(bot).get(user_id)
    if not awakened:
        return None

    owned = _owned_skills(bot, user_id)
    lines = []
    for element in sorted(awakened):
        rarity_key, rarity_display, _ = element_rarity(element)
        el_name = ELEMENT_DISPLAY_NAMES.get(element, element)
        magic_keys = _magic_path_skill_keys_for_element(element)
        # CHỈ đếm + liệt kê Skill Sơ Cấp CÓ LOGIC THẬT: (1) phép Ma Thuật Sơ Cấp (S1_SPELLS, mở khi luyện) và
        # (2) skill so_cap tự cấp theo Nguyên Tố nhưng đã có logic (_LOGIC_SO_CAP_KEYS, VD Quyến Rũ). Skill so_cap
        # chưa có logic (VD elementalist) KHÔNG hiện, để số đếm và danh sách tên luôn khớp nhau.
        auto_keys = [k for k in _so_cap_keys_for_element(element) if k in _LOGIC_SO_CAP_KEYS]
        shown_keys = auto_keys + [k for k in magic_keys if k not in auto_keys]
        owned_count = sum(1 for k in shown_keys if k in owned)
        ansi_code = _ANSI_CODE_BY_ELEMENT.get(element, "1;37")
        if shown_keys:
            text = f"{el_name} ({rarity_display}) — {owned_count}/{len(shown_keys)} Skill Sơ Cấp"
        else:
            text = f"{el_name} ({rarity_display}) — chưa có Skill Sơ Cấp"
        lines.append(_ansi_line(text, ansi_code))
        for k in shown_keys:   # ✅ đã sở hữu / 🔒 chưa luyện tới mốc niệm được
            mark = "✅" if k in owned else "🔒"
            lines.append(_ansi_line(f"　{mark} {PERSONAL_SKILLS[k]['name']}", ansi_code))
        # 🔮 Cấp 2 (Ma Thuật Trung Cấp): phép tấn công trung cấp của hệ này — mở khi luyện Cấp 2 tới mốc niệm được.
        s2_keys = _magic_path_s2_skill_keys_for_element(element)
        if s2_keys:
            owned2 = sum(1 for k in s2_keys if k in owned)
            lines.append(_ansi_line(f"　↳ Trung Cấp (Ma Thuật Cấp 2) — {owned2}/{len(s2_keys)} Skill", ansi_code))
            for k in s2_keys:
                mark = "✅" if k in owned else "🔒"
                lines.append(_ansi_line(f"　　{mark} {PERSONAL_SKILLS[k]['name']}", ansi_code))
    return lines


# =================================================================
# 📈 2 TRỤC cho core/soul_book.py::compute_potential_rank() — "Rarity Ma Pháp cao
# nhất" (trục 6) và "Tier Skill Cá Nhân cao nhất" (trục 7). core/soul_book.py CHỈ nhận
# (rank_index, total_count), KHÔNG tự biết RARITY_GROUPS/TIER_CONFIG là gì — 2 hàm dưới
# đây là nơi DUY NHẤT tra ra cặp số đó, để cogs/soul_book.py chỉ cần gọi thẳng rồi
# truyền nguyên vào build_soul_book_data(magic_rarity_rank=..., skill_tier_rank=...).
#
# ⚠️ ĐÂY LÀ PHẦN "Cog tự tra" mà docstring core/soul_book.py nhắc tới nhưng trước bản
# sửa này CHƯA từng được viết — thiếu 2 hàm này là lý do trục 6/7 luôn ra 0đ dù người
# chơi đã thẩm định Hệ Nguyệt/Ám hay sở hữu Skill Cá Nhân tier cao, y hệt lỗi wiring đã
# gặp với Chúc Phúc Nữ Thần (awakened_elements) trước đó.
# =================================================================
def magic_rarity_rank(bot, user_id: int) -> tuple[int, int] | None:
    """(rank_index, total_count) của Rarity Ma Pháp CAO NHẤT user ĐÃ THẨM ĐỊNH (không
    quan tâm Skill Sơ Cấp của Hệ đó đã dùng được hay chưa — chỉ cần Hệ có mặt trong
    _awakened_elements() là tính) — dùng cho
    core/soul_book.py::compute_potential_rank(magic_rarity_rank=...).

    rank_index tra theo ĐÚNG thứ tự thật trong RARITY_GROUPS (common=0 thấp nhất ->
    godtier=3 cao nhất, xem khai báo RARITY_GROUPS ở trên — Mythical đứng TRÊN
    Legendary), total_count = len(RARITY_GROUPS). Trả về None nếu user CHƯA từng
    !cham_qua_cau (chưa thẩm định Hệ nào) — core/soul_book.py tự coi None là 0 điểm."""
    awakened = _awakened_elements(bot).get(user_id)
    if not awakened:
        return None
    order = [g[0] for g in RARITY_GROUPS]
    highest_key = _highest_rarity_key(list(awakened))
    return order.index(highest_key), len(order)


def skill_tier_rank(bot, user_id: int) -> tuple[int, int] | None:
    """(rank_index, total_count) của Tier Skill Cá Nhân CAO NHẤT user đang SỞ HỮU
    (chỉ cần SỞ HỮU, KHÔNG đòi hỏi đã luyện đủ Độ Thông Thạo/dùng được — 1 Skill Sơ
    Cấp vẫn được tính, chỉ là Sơ Cấp đứng bậc thấp nhất nên góp 0đ) — dùng cho
    core/soul_book.py::compute_potential_rank(skill_tier_rank=...).

    Tự backfill Skill Sơ Cấp của mọi Hệ đã thẩm định qua _sync_element_so_cap_skills()
    TRƯỚC khi tra, để không bỏ sót Skill Sơ Cấp mới thêm sau này chưa kịp cấp qua
    !cham_qua_cau cũ. rank_index tra theo ĐÚNG thứ tự thật trong
    core/personal_skill_duel.py::TIER_CONFIG (so_cap=0 thấp nhất -> than_cap=7 cao
    nhất), total_count = len(TIER_CONFIG). Trả về None nếu user CHƯA sở hữu Skill Cá
    Nhân nào — core/soul_book.py tự coi None là 0 điểm."""
    _sync_element_so_cap_skills(bot, user_id)
    sync_all_element_tier_unlocks(bot, user_id)
    owned = _owned_skills(bot, user_id)
    if not owned:
        return None

    order = list(duel.TIER_CONFIG.keys())
    best_rank = -1
    for skill_key in owned:
        skill_data = PERSONAL_SKILLS.get(skill_key)
        if skill_data is None:
            continue  # Skill cũ đã bị xoá khỏi data, an toàn bỏ qua thay vì lỗi.
        tier = duel.get_skill_tier(skill_data)
        rank = order.index(tier) if tier in order else 0
        if rank > best_rank:
            best_rank = rank

    if best_rank < 0:
        return None  # Mọi skill_key sở hữu đều đã bị xoá khỏi data — coi như chưa có gì.
    return best_rank, len(order)


# =================================================================
# 🪜 MỞ KHOÁ TIER THEO THÔNG THẠO (Mastery Unlock) — MỚI, theo yêu cầu người dùng:
# càng luyện Thông Thạo (EXP tích luỹ mỗi lần `/kynang` — core/personal_skill_duel.py::
# add_proficiency_exp(), TÁCH BIỆT HOÀN TOÀN với Level người chơi) các Skill hiện có
# của 1 Hệ, càng dễ mở khoá THÊM Skill CẤP CAO HƠN của ĐÚNG Hệ đó, đi từ Sơ Cấp lên
# Trung Cấp -> Siêu Cấp -> Cao Cấp -> Vương Cấp -> Thánh Cấp theo thứ tự, KHÔNG nhảy
# cóc (phải đủ ngưỡng bậc liền trước mới xét bậc kế).
#
# ⚠️ TRẦN THEO HỆ (chốt theo yêu cầu người dùng):
#   - Mọi Hệ THƯỜNG (mặc định, kể cả "fate") -> dừng ở "thanh_cap" (Thánh Cấp), KHÔNG
#     tự mở "ban_than_cap"/"than_cap" dù mastery cao tới đâu.
#   - "spirit" (Tinh Linh)                    -> dừng ở "ban_than_cap" (Bán Thần Cấp),
#     cao hơn mặc định 1 bậc — hợp lý vì đây là Hệ "mượn Thần Tính" (Noah/Hải Thần,
#     xem docstring data/personal_skills.py).
#   - "than_cap" (Thần Cấp)                    -> KHOÁ CỨNG cho TUYỆT ĐỐI MỌI Hệ, kể
#     cả "fate"/"space" (vốn CÓ SẴN Skill than_cap trong data qua Ira) — KHÔNG mở qua
#     Thông Thạo trong bất kỳ trường hợp nào, cần 1 điều kiện "Thần Tính" CHƯA THIẾT
#     KẾ (dự trù update sau). Trong lúc chờ, Skill than_cap CHỈ cấp được thủ công qua
#     Owner/Admin (`!kynang_give`).
#
# "Mastery" của 1 Hệ = TỔNG Level Thông Thạo của MỌI Skill thuộc Hệ đó mà user ĐANG SỞ
# HỮU (owned) — càng dùng nhiều Skill của Hệ, càng luyện lên Level cao (mỗi Skill có
# Level Thông Thạo RIÊNG, core/personal_skill_duel.py::get_proficiency()), càng nhanh
# mở khoá bậc kế tiếp của CHÍNH Hệ đó.
#
# ⚠️ NGƯỠNG (MASTERY_UNLOCK_THRESHOLDS) LÀ GIẢ ĐỊNH BAN ĐẦU (ASSUMPTION, chưa test cân
# bằng thật — cùng tinh thần core/personal_skill_duel.py::TIER_CONFIG) — chỉnh trực
# tiếp dict bên dưới nếu thấy quá dễ/khó, KHÔNG cần sửa logic sync_element_tier_unlocks().
# =================================================================
SPIRIT_ELEMENT_KEY = "spirit"

DEFAULT_MASTERY_TIER_CAP = "thanh_cap"
ELEMENT_MASTERY_TIER_CAP: dict[str, str] = {
    SPIRIT_ELEMENT_KEY: "ban_than_cap",
}

# Tổng Level Thông Thạo (cộng dồn TOÀN BỘ Skill CÙNG Hệ đang sở hữu) cần đạt để MỞ
# bậc tương ứng (key). "so_cap" không cần ngưỡng (luôn mở sẵn ngay lúc !cham_qua_cau).
# "than_cap" CỐ Ý không có ngưỡng — khoá cứng, xem docstring khối trên.
MASTERY_UNLOCK_THRESHOLDS: dict[str, int] = {
    "trung_cap": 20,
    "sieu_cap": 50,
    "cao_cap": 90,
    "vuong_cap": 140,
    "thanh_cap": 200,
    "ban_than_cap": 260,
}


# 🔮 Mở bậc skill của nguyên tố CÒN đòi đúng cấp Ma Thuật tương ứng (ngoài ngưỡng Thông Thạo): bậc thứ n trong
# duel.TIER_CONFIG (so_cap=1, trung_cap=2, sieu_cap=3...) cần Cấp Ma Thuật >= n (core/magic_path.py::magic_stage).
# Hiện Ma Thuật mới có Cấp 1 -> bật True sẽ ĐÓNG BĂNG mọi bậc từ Trung Cấp trở lên cho tới khi có Cấp 2+. Vì vậy mặc định False.
REQUIRE_MAGIC_STAGE_FOR_TIER = False


def _magic_stage_allows(bot, user_id: int, tier: str, order: list[str]) -> bool:
    if not REQUIRE_MAGIC_STAGE_FOR_TIER:
        return True
    try:
        from core import magic_path as _mpc   # import trễ chống vòng
        return _mpc.magic_stage(bot, user_id) >= order.index(tier) + 1
    except Exception:
        return True


def _skill_keys_for_element_tier(element: str, tier: str) -> list[str]:
    """Toàn bộ skill_key thuộc ĐÚNG (element, tier) — tổng quát hoá
    _so_cap_keys_for_element() (vốn chỉ lọc cứng tier="so_cap") để dùng chung cho MỌI
    bậc, tra ĐỘNG từ PERSONAL_SKILLS tại thời điểm gọi (không cache)."""
    # 🔮 Skill của phép luyện (S1_SPELLS, VD Thủy Cầu = ice_block là Trung Cấp) và skill path_locked CHỈ mở khi luyện tới
    # mốc niệm được (core/magic_path.py::grant_skill) — KHÔNG được tự cấp qua ngưỡng Thông Thạo.
    from data import magic_path as _mp_t
    _s1_keys = {s_["skill_key"] for s_ in _mp_t.S1_SPELLS.values()}
    # 🔮 Cấp 2: skill của phép Trung Cấp (S2_SPELLS — gồm cả skill gắn cờ "ready" mà quên path_locked) cũng chỉ mở khi luyện.
    _s1_keys |= {s_["skill_key"] for s_ in _mp_t.S2_SPELLS.values()}
    return [
        key for key, sd in PERSONAL_SKILLS.items()
        if has_element(sd, element) and duel.get_skill_tier(sd) == tier
        and key not in _s1_keys and not sd.get("path_locked")
    ]


def _tiers_up_to_thanh_cap() -> list[str]:
    """6 bậc THẤP -> CAO từ Sơ Cấp tới Thánh Cấp (bao gồm), tra ĐỘNG theo thứ tự thật
    của duel.TIER_CONFIG (KHÔNG hard-code list — nếu sau này ai đó chèn/xoá bậc trong
    TIER_CONFIG, hàm này tự khớp lại) — dùng cho !kynang_give_element bên dưới, CỐ Ý
    KHÔNG gồm "ban_than_cap"/"than_cap" (2 bậc cao nhất, vẫn khoá cứng/chưa thiết kế cơ
    chế mở qua Thông Thạo, xem docstring khối MASTERY_UNLOCK_THRESHOLDS ở trên)."""
    order = list(duel.TIER_CONFIG.keys())
    return order[:order.index("thanh_cap") + 1]


def _skill_keys_for_element_up_to_thanh_cap(element: str) -> list[str]:
    """Toàn bộ skill_key thuộc ĐÚNG `element`, ở BẤT KỲ bậc nào từ Sơ Cấp tới Thánh Cấp
    (xem _tiers_up_to_thanh_cap()) — dùng cho !kynang_give_element, tra ĐỘNG từ
    PERSONAL_SKILLS tại thời điểm gọi (không cache)."""
    tiers = set(_tiers_up_to_thanh_cap())
    return [
        key for key, sd in PERSONAL_SKILLS.items()
        if has_element(sd, element) and duel.get_skill_tier(sd) in tiers
    ]


def element_mastery_level(bot, user_id: int, element: str | None) -> int:
    """TỔNG Level Thông Thạo (core/personal_skill_duel.py::get_proficiency()) của MỌI
    Skill thuộc `element` mà user ĐANG SỞ HỮU — 0 nếu `element` là None (Skill nhóm
    physical/swordsmanship/innate/support/title KHÔNG có Hệ, không áp dụng cơ chế
    này) hoặc chưa sở hữu Skill nào của Hệ này.

    ⚠️ MULTI-HỆ: 1 Skill thuộc NHIỀU Hệ (VD "elements": ["holy", "light"]) được TÍNH
    VÀO CẢ HAI tổng Thông Thạo — dùng has_element() thay vì so sánh == 1 giá trị đơn,
    nên luyện 1 Skill Thánh Quang đồng thời đẩy mastery của CẢ Hệ Thánh LẪN Hệ Quang,
    đúng tinh thần "skill thật sự thuộc về nhiều hệ thì tính cho cả các hệ đó"."""
    if element is None:
        return 0
    owned = _owned_skills(bot, user_id)
    total = 0
    for skill_key in owned:
        sd = PERSONAL_SKILLS.get(skill_key)
        if sd is None or not has_element(sd, element):
            continue
        total += duel.get_proficiency(bot, user_id, skill_key)["level"]
    return total


def _mastery_tier_cap_for_element(element: str) -> str:
    return ELEMENT_MASTERY_TIER_CAP.get(element, DEFAULT_MASTERY_TIER_CAP)


def sync_element_tier_unlocks(bot, user_id: int, element: str | None) -> list[str]:
    """Kiểm tra mastery HIỆN TẠI của `element` -> tự CẤP (thêm vào owned) TOÀN BỘ
    Skill của MỌI bậc user ĐÃ đủ ngưỡng mở, XÉT TUẦN TỰ TĂNG DẦN (Trung Cấp trước, rồi
    mới tới Siêu Cấp... — KHÔNG nhảy cóc: dừng NGAY khi gặp 1 bậc chưa đủ ngưỡng, dù
    lý thuyết mastery vẫn đủ cho bậc xa hơn phía sau nó nếu tính riêng lẻ).

    No-op (trả `[]`) nếu `element` là None, hoặc mastery hiện tại chưa đủ mở bậc kế
    tiếp nào. Bậc vượt TRẦN của Hệ đó (_mastery_tier_cap_for_element()) — kể cả
    "than_cap" LUÔN khoá cứng cho MỌI Hệ (xem docstring khối trên) — CỐ Ý KHÔNG BAO
    GIỜ được cấp qua hàm này, dù mastery cao cỡ nào.

    Trả về list skill_key VỪA được cấp thêm (rỗng nếu chưa đủ ngưỡng bậc kế/đã ở
    trần) — nơi gọi (`/kynang`, `/kynang_list`, `/hon_thu`) dùng để thông báo "vừa mở
    khoá Skill mới" nếu muốn, không bắt buộc phải xử lý gì với giá trị trả về."""
    if element is None:
        return []

    order = list(duel.TIER_CONFIG.keys())
    tier_cap = _mastery_tier_cap_for_element(element)
    cap_index = order.index(tier_cap) if tier_cap in order else 0

    owned = _owned_skills(bot, user_id)
    newly_granted: list[str] = []

    for tier in order[1:cap_index + 1]:  # bỏ qua so_cap (index 0, luôn mở sẵn).
        threshold = MASTERY_UNLOCK_THRESHOLDS.get(tier)
        if threshold is None:
            break  # Bậc này CỐ Ý không có ngưỡng (khoá cứng, VD than_cap) -> dừng hẳn.
        if element_mastery_level(bot, user_id, element) < threshold:
            break  # Chưa đủ ngưỡng bậc này -> KHÔNG xét tiếp bậc cao hơn (không nhảy cóc).
        if not _magic_stage_allows(bot, user_id, tier, order):
            break  # Chưa đạt Cấp Ma Thuật tương ứng bậc này (xem REQUIRE_MAGIC_STAGE_FOR_TIER).
        new_keys = [k for k in _skill_keys_for_element_tier(element, tier) if k not in owned]
        if new_keys:
            owned.update(new_keys)
            newly_granted.extend(new_keys)

    return newly_granted


def sync_all_element_tier_unlocks(bot, user_id: int) -> list[str]:
    """Gọi sync_element_tier_unlocks() cho MỌI Hệ user ĐÃ thẩm định
    (_awakened_elements()) — dùng ở các điểm vào cần đọc danh sách Skill mới nhất
    (`/kynang_list`, `/hon_thu`), tương tự tinh thần _sync_element_so_cap_skills()
    nhưng mở rộng cho MỌI bậc thay vì chỉ Sơ Cấp. Trả về TOÀN BỘ skill_key vừa được
    cấp thêm ở MỌI Hệ (rỗng nếu chưa ai thẩm định gì/chưa đủ ngưỡng nào)."""
    awakened = _awakened_elements(bot).get(user_id)
    if not awakened:
        return []
    granted: list[str] = []
    for element in awakened:
        granted.extend(sync_element_tier_unlocks(bot, user_id, element))
    return granted


def _mastery_tier_states(bot, user_id: int, element: str) -> tuple[int, list[tuple[str, int, bool]], str]:
    """(total, states, tier_cap_key) cho ĐÚNG `element`:
        - `total`   — TỔNG Level Thông Thạo hiện tại (element_mastery_level()).
        - `states`  — list [(tier_key, threshold, unlocked: bool)] cho MỌI bậc CÓ
          NGƯỠNG tính TỚI TRẦN của Hệ này (KHÔNG gồm "so_cap" — luôn mở sẵn, hiển thị
          riêng ở magic_summary_lines() — và KHÔNG gồm "than_cap" — khoá cứng, không
          có ngưỡng). `unlocked` xét TUẦN TỰ giống HỆT sync_element_tier_unlocks()
          (KHÔNG nhảy cóc): ngay khi 1 bậc chưa đủ ngưỡng, MỌI bậc sau đó — dù về mặt
          số học `total` đã đủ ngưỡng riêng của chúng — vẫn bị đánh dấu `unlocked=False`.
        - `tier_cap_key` — trần Tier của Hệ này (_mastery_tier_cap_for_element()),
          KHÔNG liên quan gì tới "than_cap" (trần THẬT của TOÀN BỘ hệ thống, khoá cứng
          riêng — xem docstring khối Mastery Unlock ở trên)."""
    order = list(duel.TIER_CONFIG.keys())
    tier_cap = _mastery_tier_cap_for_element(element)
    cap_index = order.index(tier_cap) if tier_cap in order else 0
    total = element_mastery_level(bot, user_id, element)

    states: list[tuple[str, int, bool]] = []
    still_sequential = True
    for tier in order[1:cap_index + 1]:
        threshold = MASTERY_UNLOCK_THRESHOLDS.get(tier)
        if threshold is None:
            break  # Bậc khoá cứng (không có ngưỡng) — dừng hẳn, không liệt kê thêm.
        unlocked = still_sequential and total >= threshold
        states.append((tier, threshold, unlocked))
        if not unlocked:
            still_sequential = False  # 1 bậc chưa đủ -> MỌI bậc sau tự động "chưa mở".
    return total, states, tier_cap


def mastery_summary_lines(bot, user_id: int) -> list[str] | None:
    """Danh sách dòng hiển thị Thông Thạo cho Hồn Thư (cogs/soul_book.py) — CỐ Ý dùng
    markdown thường (KHÔNG bọc code-block ANSI như magic_summary_lines()), vì danh
    sách bậc/Skill bên dưới có thể dài tới mức cần add_field_chunked() cắt thành nhiều
    field — cắt giữa 1 code-block ANSI sẽ vỡ định dạng (chunk sau thiếu \"```ansi\" mở
    đầu). MỖI Nguyên Tố đã thẩm định gồm:
        1. 1 dòng đầu (in đậm tên Hệ) — TỔNG Level Thông Thạo hiện tại + tiến độ tới
           bậc mở khoá kế tiếp (hoặc "đã đạt trần" nếu đã mở hết phần mở được qua
           Thông Thạo của đúng Hệ đó).
        2. TỪNG bậc từ Trung Cấp lên tới trần của Hệ (mastery_tier_states()) — 1 dòng
           thụt lề/bậc, kèm ✅/🔒 VÀ TÊN THẬT của mọi Skill thuộc đúng (element, bậc)
           đó (tra qua PERSONAL_SKILLS[k]["name"]) — để người xem biết CHÍNH XÁC mở
           bậc nào ra Skill gì, không chỉ 1 con số trừu tượng. Bậc nào KHÔNG có Skill
           nào trong data (VD chưa kịp soạn) thì bỏ qua, không hiện dòng trống.
        3. Nếu Hệ này CÓ Skill Thần Cấp trong data (dù trần thường/spirit đều KHÔNG
           bao giờ mở được qua Thông Thạo) — thêm 1 dòng ghi rõ tên Skill đó đang bị
           khoá cứng, chờ cơ chế "Thần Tính" (chưa thiết kế), tránh để người chơi
           tưởng nhầm là data thiếu/bug khi thấy Thông Thạo cao ngất mà vẫn không có
           gì xảy ra ở bậc này.

    Tự sync_all_element_tier_unlocks() TRƯỚC khi đọc (giống magic_summary_lines()), để
    số liệu hiển thị luôn khớp ĐÚNG những Skill vừa được tự cấp, không bị lệch 1 nhịp
    nếu người xem Hồn Thư ngay sau khi vừa /kynang chạm ngưỡng mới.

    Trả về None nếu user CHƯA từng !cham_qua_cau (cogs/soul_book.py tự hiển thị dòng
    placeholder, giống hệt cách _build_magic_field() xử lý magic_summary_lines() None)."""
    sync_all_element_tier_unlocks(bot, user_id)
    awakened = _awakened_elements(bot).get(user_id)
    if not awakened:
        return None

    lines = []
    for element in sorted(awakened):
        el_name = ELEMENT_DISPLAY_NAMES.get(element, element)
        total, states, tier_cap = _mastery_tier_states(bot, user_id, element)
        cap_display = duel.TIER_CONFIG.get(tier_cap, {}).get("display", tier_cap)

        next_state = next((s for s in states if not s[2]), None)
        if next_state is None:
            header = f"**{el_name}** — Thông Thạo: {total} (đã mở hết tới trần {cap_display})"
        else:
            next_tier, threshold, _ = next_state
            next_display = duel.TIER_CONFIG.get(next_tier, {}).get("display", next_tier)
            header = f"**{el_name}** — Thông Thạo: {total}/{threshold} → mở {next_display}"
        lines.append(header)

        for tier, threshold, unlocked in states:
            skill_keys = _skill_keys_for_element_tier(element, tier)
            if not skill_keys:
                continue  # Bậc chưa có Skill nào soạn trong data — không hiện dòng trống.
            tier_display = duel.TIER_CONFIG.get(tier, {}).get("display", tier)
            names = ", ".join(PERSONAL_SKILLS[k]["name"] for k in skill_keys)
            if unlocked:
                lines.append(f"　✅ {tier_display} ({threshold}) — {names}")
            else:
                lines.append(f"　🔒 {tier_display} ({threshold}, còn {max(0, threshold - total)}) — {names}")

        than_cap_keys = _skill_keys_for_element_tier(element, "than_cap")
        if than_cap_keys:
            names = ", ".join(PERSONAL_SKILLS[k]["name"] for k in than_cap_keys)
            lines.append(f"　🔒 Thần Cấp (khoá cứng — cần Thần Tính, chưa thiết kế) — {names}")

    return lines


async def _announce_new_unlocks(ctx: commands.Context, bot, user_id: int, elements: list[str] | None) -> None:
    """Gọi NGAY SAU khi Thông Thạo 1 Skill vừa tăng (dù qua nhánh Thuỷ thật hay nhánh
    roleplay của `/kynang`) — tự kiểm tra sync_element_tier_unlocks() cho MỌI Hệ trong
    `elements` (list — 1 Skill giờ có thể multi-hệ, VD Skill Thánh Quang thuộc CẢ
    "holy" LẪN "light" cùng lúc), và nếu có Skill MỚI vừa được mở khoá ở BẤT KỲ Hệ nào
    thì gửi 1 dòng thông báo riêng CHO ĐÚNG Hệ đó (không gộp chung nhiều Hệ vào 1 dòng,
    để giữ rõ ngữ cảnh "Hệ nào mở khoá cái gì"). No-op an toàn nếu `elements` rỗng/None
    — KHÔNG làm crash luồng `/kynang` chính nếu gửi tin nhắn lỗi (bọc try/except
    HTTPException cho từng Hệ riêng, 1 Hệ gửi lỗi không chặn các Hệ còn lại)."""
    for element in (elements or []):
        newly = sync_element_tier_unlocks(bot, user_id, element)
        if not newly:
            continue
        names = ", ".join(f"**{PERSONAL_SKILLS[k]['name']}**" for k in newly if k in PERSONAL_SKILLS)
        el_name = ELEMENT_DISPLAY_NAMES.get(element, element)
        try:
            await ctx.send(f"🌟 Thông Thạo Hệ {el_name} vừa đủ cao — mở khoá thêm: {names}!")
        except discord.HTTPException:
            pass


def _active_set(bot) -> set:
    if not hasattr(bot, "personal_combat_active"):
        bot.personal_combat_active = set()
    return bot.personal_combat_active


def _enter_combat(bot, *user_ids: int) -> None:
    active = _active_set(bot)
    for uid in user_ids:
        active.add(uid)


async def _handle_ko_if_needed(bot, guild: discord.Guild | None, user_id: int,
                                 reason: str, hp_before: int) -> bool:
    """Gọi NGAY SAU mỗi đòn có thể gây sát thương thật — nếu Sinh Mệnh Tuần của
    `user_id` VỪA cạn (<=0): rút khỏi personal_combat_active, dọn sạch trạng thái tạm
    thời riêng họ, đồng bộ role Đã Chết, VÀ đăng thông báo lý do tử vong ở kênh Nơi
    Tưởng Niệm (announce_hardcore_death(), core/hardcore_roles.py) — giống HỆT cách
    cogs/combat.py đã làm cho World Corrosion Battle/Dungeon/Đợt Tràn, tránh tình
    trạng chết trong Đấu Ma Pháp chỉ có 1 dòng chat ngắn ở đúng kênh đang đấu mà
    KHÔNG hề có hồ sơ ở Nơi Tưởng Niệm như 3 chế độ combat còn lại (bug đã phát hiện
    qua ảnh chụp người dùng gửi — trước bản sửa này hàm chỉ gọi sync_dead_role, thiếu
    hẳn announce_hardcore_death).

    `reason` — 1 dòng mô tả NGUYÊN NHÂN tử vong do nơi gọi tự soạn (VD "Bị **X** hạ
    gục trong Đấu Ma Pháp (Đánh Thường).") — hàm này không tự đoán.
    `hp_before` — Sinh Mệnh Tuần CỦA `user_id` NGAY TRƯỚC đòn vừa rồi (nơi gọi tự lấy
    từ `result["hp_before"]` do duel._resolve_incoming()/execute_charm_command() đã
    tính sẵn) — announce_hardcore_death() tự no-op nếu <= 0 (đã cạn từ trước, tránh
    spam lặp lại nếu lỡ có nhiều đòn liên tiếp đánh vào người đã chết sẵn).

    Trả True nếu VỪA xử lý KO (nơi gọi tự thêm dòng thông báo NGẮN tại kênh đang đấu,
    giống bản cũ), False nếu vẫn còn sống."""
    hp_after = economy.get_hardcore_hp(bot, user_id)
    if hp_after > 0:
        return False
    _active_set(bot).discard(user_id)
    duel.clear_duel_transient_state(bot, user_id)
    member = guild.get_member(user_id) if guild is not None else None
    if member is not None:
        try:
            await sync_dead_role_for_member(bot, member)
        except discord.HTTPException:
            pass
        try:
            await announce_hardcore_death(bot, member, reason, hp_before, hp_after)
        except discord.HTTPException:
            pass
    return True


async def _record_pvp_win(ctx, bot, winner_id: int, loser_id: int) -> None:
    """🗡️ Gọi NGAY SAU khi `loser_id` VỪA cạn Sinh Mệnh Tuần (KO thật) trong Đấu Ma Pháp giữa 2 NGƯỜI CHƠI THẬT.
    Ghi kết quả cho Con Đường Kiếm Sĩ (Siêu đặc cách / Tranh Danh Vương / Thử Thánh / Tranh Danh Thần) qua
    core/personal_skill_duel.py::record_duel_outcome(ko=True), lưu state rồi báo công khai. KHÔNG gọi cho Ma Nộm/quái
    Tháp. Mọi lỗi chỉ ghi log — không được làm hỏng luồng đấu."""
    if winner_id == loser_id or winner_id <= 0 or loser_id <= 0:
        return
    try:
        res = duel.record_duel_outcome(bot, winner_id, loser_id, ko=True)
        if not res:
            return
        save_state(bot)
        from cogs import sword_path_god as god_ui   # import trễ: giống các import Kiếm Đạo khác ở file này
        await god_ui.announce_duel_result(ctx.channel, bot, winner_id, res)
    except Exception:
        _log.exception("[personal_skills] không ghi được kết quả đấu vào Kiếm Đạo winner=%s loser=%s", winner_id, loser_id)


def _frozen_check_embed(actor: discord.abc.User) -> discord.Embed:
    return discord.Embed(
        title="❄️ Đang Bị Đóng Băng",
        description=f"{actor.mention} đang bị Đóng Băng — mất lượt tấn công này!",
        color=0x5DADE2,
    )


def _stunned_check_embed(actor: discord.abc.User) -> discord.Embed:
    """Embed huỷ hành động khi `actor` đang bị Choáng (stun_action) — khác Đóng Băng
    ở chỗ Choáng chặn TOÀN BỘ 5 hành động (attack/kynang/thu/ne/tap), không riêng gì
    đòn tấn công, xem docstring core/personal_skill_duel.py::consume_stun()."""
    return discord.Embed(
        title="💫 Đang Bị Choáng",
        description=f"{actor.mention} đang bị Choáng — mất TOÀN BỘ hành động lượt này!",
        color=0x5DADE2,
    )


async def _apply_dot_ticks(ctx: commands.Context, bot, user_id: int) -> None:
    """Gọi ĐẦU MỌI lệnh hành động thật (attack/kynang/thu/ne/tap) của CHÍNH
    `user_id`, SAU consume_stun()/consume_frozen() (không huỷ hành động, chỉ trừ máu
    DoT rồi cho hành động chạy tiếp) — xem docstring
    core/personal_skill_duel.py::consume_dot_ticks(). Gửi 1 embed riêng NẾU có ít
    nhất 1 tick áp dụng (rỗng thì im lặng, không spam kênh)."""
    ticks = duel.consume_dot_ticks(bot, user_id)
    if not ticks:
        return
    lines = [f"🌊 **{t['source']}** rút thêm `{t['amount']}` Sinh Mệnh Tuần (còn `{t['hp_after']}`)." for t in ticks]
    embed = discord.Embed(
        title="🩸 Hiệu Ứng Kéo Dài (DoT)",
        description="\n".join(lines),
        color=0x5DADE2,
    )
    await ctx.send(embed=embed)


# =================================================================
# 🧊 CHUNK 4 — NGƯỜI BĂNG KHỔNG LỒ (Golem): wiring "cast_delay" (bật lên đầu hành
# động THẬT kế tiếp của chủ) + tự đánh kèm sau mỗi đòn tấn công thật trúng 1 mục
# tiêu cụ thể. Xem docstring core/personal_skill_duel.py::activate_golem_if_pending()
# / golem_auto_attack() — 2 hàm core đã có sẵn từ Bước 1/2, CHƯA từng được gọi ở Cog
# cho tới chunk này.
# =================================================================
class _GolemDisplayActor:
    """Proxy nhẹ để tái dùng _combat_result_embed() (vốn chỉ cần `.mention`/
    `.display_name`) cho đòn Golem tự đánh kèm — Golem KHÔNG phải 1 discord.Member
    thật (không có role/id Discord riêng), chỉ là 1 thực thể state thuần trong
    bot.player_golem_state, nên không thể truyền thẳng vào embed builder vốn gõ
    kiểu discord.Member."""

    def __init__(self, owner: discord.abc.User):
        self.mention = f"🧊 Người Băng Khổng Lồ (của {owner.mention})"
        self.display_name = f"Người Băng Khổng Lồ ({owner.display_name})"


async def _maybe_activate_golem(ctx: commands.Context, bot, actor: discord.abc.User) -> None:
    """Gọi ĐẦU mỗi lệnh hành động THẬT (`!atk`, `/kynang` nhánh Thuỷ) của `actor` —
    xem docstring core/personal_skill_duel.py::activate_golem_if_pending() ("Cog gọi
    ĐẦU mỗi lệnh hành động THẬT của owner_id (attack/kynang)"). No-op im lặng nếu
    không có Golem đang chờ kích hoạt; gửi 1 embed thông báo riêng nếu VỪA bật."""
    if not duel.activate_golem_if_pending(bot, actor.id):
        return
    embed = discord.Embed(
        title="🧊 Người Băng Khổng Lồ Thức Tỉnh",
        description=(
            f"Người Băng Khổng Lồ của {actor.mention} bắt đầu hoạt động — từ giờ sẽ "
            "hứng thay sát thương nhắm vào bạn và tự tấn công kèm mỗi khi bạn ra đòn."
        ),
        color=0x5DADE2,
    )
    await ctx.send(embed=embed)


async def _maybe_golem_auto_attack(ctx: commands.Context, bot, actor: discord.Member,
                                    target: discord.Member) -> None:
    """Gọi NGAY SAU MỖI đòn tấn công THẬT của `actor` nhắm vào ĐÚNG 1 `target` cụ
    thể (`!atk`, hoặc `/kynang` Thuỷ target_mode == "single") — xem docstring
    core/personal_skill_duel.py::golem_auto_attack() ("CHỈ khi đối tượng bị chủ nhắm
    là 1 kẻ địch cụ thể target_id"), CỐ Ý KHÔNG gọi cho nhánh AOE (golem_auto_attack()
    chỉ nhận đúng 1 target_id, không có khái niệm "đánh kèm cả loạt"). No-op im lặng
    nếu `actor` không có Golem active."""
    result = duel.golem_auto_attack(bot, actor.id, target.id)
    if result is None:
        return

    embed = _combat_result_embed(bot, _GolemDisplayActor(actor), target, "🧊 Golem Đánh Kèm", result)
    if result.get("controlled") == "frozen":
        embed.description = (embed.description or "") + f"\n❄️ Golem khiến {target.mention} **ĐÓNG BĂNG** thêm!"
    elif result.get("controlled") == "stunned":
        embed.description = (embed.description or "") + f"\n💫 Golem khiến {target.mention} **CHOÁNG** thêm!"
    await ctx.send(embed=embed)

    _enter_combat(bot, actor.id, target.id)
    ko_reason = f"Bị **Người Băng Khổng Lồ của {actor.display_name}** hạ gục trong Đấu Ma Pháp."
    if await _handle_ko_if_needed(bot, ctx.guild, target.id, ko_reason, result.get("hp_before")):
        await ctx.send(f"☠️ {target.mention} vừa cạn hẳn Sinh Mệnh Tuần — bị đưa ra khỏi Đấu Ma Pháp (Golem)!")
        await _record_pvp_win(ctx, bot, actor.id, target.id)


# =================================================================
# 🌊 EMBED KẾT QUẢ — 1 đòn combat thật (Đánh Thường / Kỹ Năng Thuỷ gây sát thương).
# =================================================================
def _combat_result_embed(bot, actor: discord.Member, target: discord.Member,
                          action_title: str, result: dict) -> discord.Embed:
    """Xây embed kết quả 1 đòn (hoặc 1 LOẠT đòn multi_hit) nhắm ĐÚNG 1 `target`.

    ⚠️ BƯỚC 3/N — CHUNK 1: `result` giờ có thể ở 1 trong 2 DẠNG do
    core/personal_skill_duel.py trả về, hàm này tự nhận diện qua khoá "hits":
        - DẠNG PHẲNG (cũ) — `!atk` (do_attack()), hoặc nhánh lưới an toàn của
          cast_skill() khi 1 skill "water" lỡ THIẾU field "dmg_base" — chính
          `result` LÀ 1 hit thật (_resolve_incoming()) + vài field cộng thêm
          ("target_frozen", "soaked_stacks_after"...).
        - DẠNG TỔNG HỢP (V2, single-target, dmg_base) — `result["hits"]` là
          DANH SÁCH từng đòn con (multi_hit có thể >1 đòn), các field tổng
          (damage/hp_before/hp_after/target_frozen/target_stunned/
          target_prisoned/soaked_stacks_after) nằm Ở CẤP NGOÀI `result`, không
          nằm trong từng hit — xem core/personal_skill_duel.py::
          _apply_damage_special_effects().
    Coi DẠNG PHẲNG như 1 "hits" list có đúng 1 phần tử (chính nó) để dùng
    CHUNG 1 luồng xử lý bên dưới, không phải viết 2 nhánh riêng."""
    hits: list[dict] = result["hits"] if "hits" in result else [result]
    hit_count = len(hits)
    first = hits[0] if hits else {}
    landed_hits = [h for h in hits if not h.get("evaded")]

    lines: list[str] = []
    if first.get("focus_used"):
        lines.append("🎯 Tụ Lực đang gài được kích hoạt — +50% sát thương đòn này!")
    proc_line = _atk_proc_line(result.get("atk_proc"), first.get("weapon_name") or result.get("weapon_name"))
    if proc_line:
        lines.append(proc_line)

    if result.get("true_damage") and landed_hits:
        lines.append(
            f"💥 **SÁT THƯƠNG CHUẨN** — đòn xuyên qua mọi lớp phòng thủ của {target.mention} "
            "(Block, Khiên, Golem, Giáp)!"
        )

    if hit_count <= 1:
        # 1 đòn duy nhất — hành vi hiển thị y hệt bản cũ.
        if first.get("evaded"):
            lines.append(f"💨 {target.mention} đã **NÉ SẠCH** đòn này!")
        elif first.get("block_pierced"):
            lines.append(f"🛡️ {target.mention} gài Thế Thủ nhưng đòn này XUYÊN Block — không giảm sát thương.")
        elif first.get("blocked"):
            lines.append(f"🛡️ {target.mention} đã **CHẶN** — giảm 50% sát thương.")
    else:
        # Multi-hit — CHỈ đòn ĐẦU tôn trọng Thế Thủ, (hit_count-1) đòn SAU xuyên
        # thẳng (ignore_defense=True), xem docstring _apply_damage_special_effects().
        if first.get("evaded"):
            lines.append(f"💨 {target.mention} **NÉ ĐƯỢC** đòn đầu tiên trong loạt!")
        elif first.get("block_pierced"):
            lines.append(f"🛡️ {target.mention} gài Thế Thủ nhưng đòn ĐẦU của loạt vẫn XUYÊN Block.")
        elif first.get("blocked"):
            lines.append(
                f"🛡️ {target.mention} **CHẶN** được đòn đầu tiên (giảm 50%) — "
                f"{hit_count - 1} đòn sau XUYÊN THẲNG, không thủ được nữa!"
            )
        lines.append(f"🎯 Trúng **{len(landed_hits)}/{hit_count}** đòn trong loạt.")
        per_hit_damages = [h.get("damage", 0) for h in landed_hits]
        if per_hit_damages:
            breakdown = " + ".join(f"`{d}`" for d in per_hit_damages)
            lines.append(f"🌊 Chi tiết từng đòn: {breakdown} = `{sum(per_hit_damages)}`.")

    if first.get("soaked_stacks_before", 0) > 0:
        lines.append(f"💧 Ướt Sũng ({first['soaked_stacks_before']} stack) khiến đòn này mạnh hơn.")
    soaked_after = result.get("soaked_stacks_after")
    if soaked_after is not None and landed_hits:
        lines.append(f"💧 Ướt Sũng của {target.mention} hiện: **{soaked_after}/{duel.SOAKED_MAX_STACKS}**")

    if result.get("target_frozen"):
        lines.append(f"❄️ {target.mention} vừa bị **ĐÓNG BĂNG** — mất lượt tấn công kế tiếp!")
    if result.get("target_stunned"):
        lines.append(f"💫 {target.mention} vừa bị **CHOÁNG** — mất TOÀN BỘ hành động ở lượt kế tiếp!")
    if result.get("target_prisoned"):
        lines.append(f"⛓️ {target.mention} vừa bị **GIAM CẦM** — tạm thời không thể `!move`!")

    shield_absorbed_total = sum(h.get("shield_absorbed", 0) for h in hits)
    if shield_absorbed_total > 0:
        lines.append(f"🛡️ Khiên của {target.mention} hấp thụ **{shield_absorbed_total}** sát thương.")

    golem_events = [h["golem_event"] for h in hits if h.get("golem_event")]
    if golem_events:
        absorbed_total = sum(e.get("absorbed", 0) for e in golem_events)
        lines.append(f"🧊 Người Băng Khổng Lồ của {target.mention} đã hứng **{absorbed_total}** sát thương và **VỠ TAN**!")

    counter_total = sum(h.get("counter_damage", 0) for h in hits)
    if counter_total > 0:
        lines.append(f"🔁 {target.mention} **PHẢN ĐÒN** — {actor.mention} nhận thêm `{counter_total}` sát thương!")
    # 🌊 Thủy Thần Lưu: sau khi ra đòn, người đánh tự vào thế phản (counter_stance) — báo cho họ biết.
    if result.get("counter_armed"):
        lines.append(
            f"🌊 {actor.mention} vào **Thế Phản** — đòn gây sát thương kế tiếp nhắm vào bạn sẽ bị phản lại "
            f"`{round(result['counter_armed'] * 100)}%` sát thương thật."
        )

    # 🩸 Thương Tổn DOT (core/injury_status.py) — mỗi hit trúng có thể để lại 1 thương tổn
    # MỚI/nặng thêm (`injury_event`, None nếu không có gì mới). Loạt multi_hit có thể nâng
    # cấp nhiều lần -> hiện đủ từng dòng, bỏ dòng trùng y hệt.
    # + `skill_injury_events`: thương tổn do CHIÊU (data/injury_status.py::SKILL_INJURIES,
    # VD Đoản Kiếm tẩm độc), roll 1 lần/lượt thi triển ở cấp `result`, không nằm trong hit.
    injury_events = [h.get("injury_event") for h in hits] + list(result.get("skill_injury_events") or [])
    for injury_line in dict.fromkeys(
        injury_status.injury_event_line(ev, target.mention) for ev in injury_events
    ):
        if injury_line:
            lines.append(f"⚠️ {injury_line}")

    damage_total = result.get("damage", sum(h.get("damage", 0) for h in hits))
    hp_before = result.get("hp_before", first.get("hp_before"))
    hp_after = result.get("hp_after", hits[-1].get("hp_after") if hits else None)
    target_cap = result.get("target_cap", first.get("target_cap"))

    embed = discord.Embed(
        title=f"{action_title} — {actor.display_name} ➜ {target.display_name}",
        description="\n".join(lines) if lines else "_(Không có hiệu ứng phụ nào kích hoạt.)_",
        color=COLOR_KYNANG,
    )
    embed.add_field(name="💥 Sát Thương", value=f"`{damage_total}`", inline=True)
    embed.add_field(
        name="❤️ Sinh Mệnh Tuần mục tiêu",
        value=f"`{hp_before}` ➜ `{hp_after}`/`{target_cap}`",
        inline=True,
    )
    return embed


def _combat_result_embed_aoe(actor: discord.Member, targets_map: dict, result: dict) -> discord.Embed:
    """Embed cho Skill target_mode="aoe" — gộp `result["per_target"]` (mỗi mục tiêu 1
    dict aggregated CÙNG SHAPE mà _combat_result_embed() đọc cho single-target, xem
    core/personal_skill_duel.py::_cast_skill_v2()/_apply_damage_special_effects()).
    `targets_map` — {user_id: discord.Member} cho mục tiêu vẫn resolve được trong
    guild hiện tại; id lạ/rời server -> hiện thẳng mention thô "<@id>"."""
    per_target: dict = result.get("per_target", {})
    lines: list[str] = []
    for tid, hit in per_target.items():
        member = targets_map.get(tid)
        mention = member.mention if member is not None else f"<@{tid}>"
        if not hit.get("any_landed"):
            lines.append(f"💨 {mention} — **NÉ SẠCH**")
            continue
        tail = []
        if hit.get("target_frozen"):
            tail.append("❄️ Đóng Băng")
        if hit.get("target_stunned"):
            tail.append("💫 Choáng")
        if hit.get("target_prisoned"):
            tail.append("⛓️ Giam Cầm")
        events = [sub.get("injury_event") for sub in hit.get("hits", [])] + list(hit.get("skill_injury_events") or [])
        for event in events:
            if event:
                label = (
                    f"{injury_display_name(event['injury_key'])} "
                    f"({SEVERITY_DISPLAY.get(event['severity'], event['severity'])})"
                )
                if label not in tail:
                    tail.append(label)
        tail_text = f" ({', '.join(tail)})" if tail else ""
        sub_hits = [h.get("damage", 0) for h in hit.get("hits", []) if not h.get("evaded")]
        breakdown_note = ""
        if len(sub_hits) > 1:
            breakdown_note = " (" + " + ".join(str(d) for d in sub_hits) + ")"
        lines.append(
            f"🌊 {mention} — `{hit.get('total_damage', 0)}`{breakdown_note} dmg, còn "
            f"`{hit.get('hp_after')}`/`{hit.get('target_cap')}`{tail_text}"
        )

    landed_count = sum(1 for h in per_target.values() if h.get("any_landed"))
    embed = discord.Embed(
        title=f"🌊 Diện Rộng — {actor.display_name}",
        description="\n".join(lines) if lines else "_(Không có mục tiêu nào trong tầm.)_",
        color=COLOR_KYNANG,
    )
    embed.add_field(name="💥 Tổng Sát Thương", value=f"`{result.get('damage', 0)}`", inline=True)
    embed.add_field(name="🎯 Trúng", value=f"`{landed_count}/{len(per_target)}` mục tiêu", inline=True)
    return embed


def _self_effect_embed(actor: discord.Member, result: dict) -> discord.Embed:
    """Embed cho Skill target_mode="self" — đọc field trả về từ
    core/personal_skill_duel.py::_apply_self_effects() (khiên, Né Tránh, Né Tuyệt
    Đối, buff đòn kế tiếp, Phản Đòn, thanh tẩy, hoặc triệu hồi Golem)."""
    lines: list[str] = []
    if result.get("shield_granted"):
        lines.append(f"🛡️ Nhận **Khiên** hấp thụ tới `{result['shield_granted']}` sát thương.")
    if result.get("self_evade_armed"):
        lines.append("💨 Tự gài **Né Tránh** cho đòn tới kế tiếp.")
    if result.get("guaranteed_evade_armed"):
        lines.append("🌫️ Tự gài **Né Tuyệt Đối** — chắc chắn né sạch đòn tới kế tiếp.")
    if result.get("bonus_next_attack_armed"):
        lines.append(f"⚔️ Đòn tấn công KẾ TIẾP của bạn +**{round(result['bonus_next_attack_armed'] * 100)}%** sát thương.")
    if result.get("counter_armed"):
        lines.append(f"🔁 Tự gài **Phản Đòn** — phản `{round(result['counter_armed'] * 100)}%` sát thương vừa nhận.")
    if result.get("cleansed"):
        cleared = result["cleansed"]
        cleared_text = ", ".join(f"{v} {k}" for k, v in cleared.items()) if cleared else "không có gì để thanh tẩy"
        lines.append(f"✨ Thanh tẩy: {cleared_text}.")
    golem = result.get("golem")
    if golem:
        lines.append(
            f"🧊 Triệu hồi **Người Băng Khổng Lồ** (`{golem['max_hp']}` HP riêng) — sẽ bắt đầu "
            f"tank/tấn công kèm từ hành động KẾ TIẾP của bạn."
        )
    embed = discord.Embed(
        title="🛡️ Tự Cường",
        description="\n".join(lines) if lines else f"{actor.mention} thi triển kỹ năng — không có hiệu ứng đặc biệt nào kích hoạt.",
        color=0x58D68D,
    )
    return embed


def _ally_effect_embed(actor: discord.Member, ally: "discord.abc.User", result: dict) -> discord.Embed:
    """Embed cho Skill target_mode="ally" — hồi máu/khiên lên 1 đồng minh (có thể
    CHÍNH actor nếu không chỉ định target, xem cách kynang() truyền effective_target_id
    làm fallback cho `ally_id` trong core/personal_skill_duel.py::_cast_skill_v2())."""
    lines: list[str] = []
    if "heal_amount" in result:
        lines.append(f"💙 {ally.mention} hồi lại **{result['heal_amount']}** Sinh Mệnh Tuần.")
    if result.get("shield_granted"):
        lines.append(f"🛡️ {ally.mention} nhận **Khiên** hấp thụ tới `{result['shield_granted']}` sát thương.")
    if result.get("injuries_cured"):
        names = ", ".join(f"**{injury_display_name(k)}**" for k in result["injuries_cured"])
        lines.append(f"🩹 Khỏi hẳn thương tổn: {names}.")
    if "poison_cleansed" in result:
        n = result["poison_cleansed"]
        lines.append(f"🧪 Giải Độc: gỡ **{n}** loại độc khỏi {ally.mention}." if n
                     else f"🧪 {ally.mention} không có độc thường nào để giải (độc mạnh vượt tầm sơ cấp).")
    embed = discord.Embed(
        title="💙 Hỗ Trợ Đồng Minh",
        description="\n".join(lines) if lines else "_(Không có hiệu ứng nào kích hoạt.)_",
        color=0x58D68D,
    )
    if "hp_after" in result:
        embed.add_field(
            name="❤️ Sinh Mệnh Tuần",
            value=f"`{result['hp_before']}` ➜ `{result['hp_after']}`/`{result['target_cap']}`",
        )
    embed.set_footer(text=f"Thi triển bởi {actor.display_name}")
    return embed


def _team_effect_embed(actor: discord.Member, result: dict) -> discord.Embed:
    """Embed cho Skill target_mode="team" — hiện tại kynang() KHÔNG resolve danh
    sách đồng đội thật (Đấu Ma Pháp chỉ có 2 người, chưa có khái niệm "team" bền
    vững) nên core tự fallback về đúng [caster_id] — CHÍNH actor tự khiên mình."""
    lines: list[str] = []
    shield_granted = result.get("shield_granted") or {}
    for uid, amount in shield_granted.items():
        if amount:
            lines.append(f"🛡️ <@{uid}> nhận **Khiên** hấp thụ tới `{amount}` sát thương.")
    embed = discord.Embed(
        title="🛡️ Khiên Đội",
        description="\n".join(lines) if lines else "_(Không có hiệu ứng nào kích hoạt.)_",
        color=0x58D68D,
    )
    embed.set_footer(text=f"Thi triển bởi {actor.display_name}")
    return embed


# =================================================================
# 🌙 NGUYỆT VU NỮ — "trợ thủ" đặc biệt của Skill "Quyến Rũ" (Hệ Nguyệt), MỚI theo yêu
# cầu người dùng: mỗi khi actor thi triển ĐÚNG Skill "Quyến Rũ", có thể xuất hiện 1
# EMBED RIÊNG (KHÔNG gộp vào embed1/embed2 gốc) mô tả Nguyệt Vu Nữ đứng ra hỗ trợ,
# khuếch đại Quyến Rũ thành DIỆN RỘNG (AOE) + tăng thêm % sức mê hoặc.
#
# ⚠️ QUY LUẬT KÍCH HOẠT (chốt theo yêu cầu người dùng):
#   1. Có danh hiệu 🌙 Nguyệt Vu Nữ (cờ Admin gán tay, xem !nguyet_vu_nu_set bên dưới)
#      -> LUÔN LUÔN kích hoạt, MỌI lần dùng Quyến Rũ, bỏ qua hẳn luật luân phiên #2.
#   2. KHÔNG có danh hiệu -> LUÂN PHIÊN theo ĐÚNG số lần user đã dùng Quyến Rũ TỪ
#      TRƯỚC TỚI NAY (đếm RIÊNG cho đúng Skill này, KHÔNG gộp chung Skill Nguyệt
#      khác): lần dùng thứ 1 KHÔNG có hỗ trợ, lần thứ 2 CÓ, lần thứ 3 KHÔNG, lần thứ 4
#      CÓ... xen kẽ MÃI MÃI (không phải chỉ đúng 1 lần rồi tắt hẳn) — tóm lại: lần
#      dùng CHẴN thì có, lần dùng LẺ thì không.
#
# ⚠️ Skill "Quyến Rũ" hiện thuộc nhánh roleplay (element khác "water") nên VỐN KHÔNG
# có công thức % thật nào tác động HP/Mana — % AOE tăng thêm dưới đây
# (NGUYET_VU_NU_AOE_BONUS_PERCENT) vẫn là GIẢ ĐỊNH BAN ĐẦU về CON SỐ (ASSUMPTION, cùng
# tinh thần core/personal_skill_duel.py::TIER_CONFIG lúc mới soạn — chỉnh trực tiếp số
# dưới đây nếu cần đổi cân bằng), nhưng ⚠️ ĐÃ SỬA BUG: trước đây con số này CHỈ nằm
# trong text embed (_build_nguyet_vu_nu_embed()), không hề ảnh hưởng gì cơ chế thật —
# GIỜ được truyền thẳng vào duel.cast_charm(power_bonus_percent=...) làm bonus sức mê
# hoặc THẬT, khuếch đại ngưỡng Thông Thạo nạn nhân cần vượt qua để tự thoát Mê Hoặc
# (xem core/personal_skill_duel.py::check_and_maybe_break_charm()) — không còn là dòng
# text thuần trang trí.
#
# ⚠️ ĐÃ SỬA BUG: bản trước so khớp theo "name" hiển thị ("Quyến Rũ") — nhưng tên hiển
# thị THẬT trong data/personal_skills.py là "[Nguyệt Ma Pháp: Quyến Rũ]", nên phép so
# `== "Quyến Rũ"` KHÔNG BAO GIỜ khớp -> toàn bộ khối Nguyệt Vu Nữ (và sau này là Mê
# Hoặc thật) là dead code. Giờ so theo `skill_key` cố định (duel.CHARM_SKILL_KEY =
# "moon_magic_charm", core/personal_skill_duel.py) — key này KHÔNG đổi dù tên hiển thị
# có sửa chữ/dấu câu sau này (đúng khuyến cáo "KHÔNG đổi key sau khi phát hành" ở
# data/personal_skills.py).
# =================================================================
NGUYET_VU_NU_ASSIST_IMAGE = (
    "https://media.discordapp.net/attachments/1517544848918450191/1544751174559858698/"
    "content.png?ex=6a9c4824&is=6a9af6a4&hm=3a0f8a0b327ebf185332d6d99c728e0a37e9455f518dd6447bc8aef876d386a3&=&format=webp&quality=lossless&width=640&height=534"
)
NGUYET_VU_NU_AOE_BONUS_PERCENT = 25  # ⚠️ GIẢ ĐỊNH BAN ĐẦU — xem ghi chú ở trên.


def _is_charm_skill(skill_key: str) -> bool:
    """True nếu `skill_key` chính là Skill "Quyến Rũ" thật (duel.CHARM_SKILL_KEY =
    "moon_magic_charm") — so theo KEY cố định, xem ghi chú sửa bug ở khối trên."""
    return skill_key == duel.CHARM_SKILL_KEY


def _nguyet_vu_nu_holders(bot) -> set:
    """set[user_id] đang mang danh hiệu 🌙 Nguyệt Vu Nữ — cờ Admin gán tay (giống hệt
    pattern 👻 Ngạ Quỷ ở cogs/soul_book.py::nga_quy_set), persist qua core/storage.py
    (dict/set gắn thẳng lên `bot`, nạp/lưu tự động theo đúng pattern player_collection)."""
    if not hasattr(bot, "player_nguyet_vu_nu"):
        bot.player_nguyet_vu_nu = set()
    return bot.player_nguyet_vu_nu


def is_nguyet_vu_nu(bot, user_id: int) -> bool:
    """True nếu `user_id` đang mang danh hiệu 🌙 Nguyệt Vu Nữ."""
    return user_id in _nguyet_vu_nu_holders(bot)


def _charm_use_counts(bot) -> dict:
    """dict[user_id, int] — TỔNG số lần user đã thi triển ĐÚNG Skill "Quyến Rũ" từ
    trước tới nay (đếm RIÊNG cho đúng Skill này, KHÔNG gộp chung Skill Nguyệt khác) —
    dùng để tính luân phiên chẵn/lẻ ở _register_charm_use()."""
    if not hasattr(bot, "player_charm_use_count"):
        bot.player_charm_use_count = {}
    return bot.player_charm_use_count


def _register_charm_use(bot, user_id: int) -> tuple[int, bool]:
    """Gọi ĐÚNG 1 LẦN mỗi khi actor VỪA thi triển Skill "Quyến Rũ" — tăng bộ đếm lên
    1, rồi trả về (lần_thứ_mấy, có_kích_hoạt_Nguyệt_Vu_Nữ_không) theo ĐÚNG quy luật ở
    docstring khối trên (có danh hiệu -> luôn True; không danh hiệu -> chẵn=True/
    lẻ=False)."""
    counts = _charm_use_counts(bot)
    counts[user_id] = counts.get(user_id, 0) + 1
    use_count = counts[user_id]
    triggered = is_nguyet_vu_nu(bot, user_id) or (use_count % 2 == 0)
    return use_count, triggered


def _build_nguyet_vu_nu_embed(actor: discord.abc.User, use_count: int, by_title: bool) -> discord.Embed:
    """Embed RIÊNG (KHÔNG gộp vào embed1/embed2 của Skill gốc) — hiện ra khi Nguyệt Vu
    Nữ đứng ra hỗ trợ, khuếch đại Quyến Rũ thành Diện Rộng (AOE) + tăng thêm % sức mê
    hoặc (NGUYET_VU_NU_AOE_BONUS_PERCENT)."""
    embed = discord.Embed(
        title="🌙 Nguyệt Vu Nữ Hiện Thân Hỗ Trợ!",
        description=(
            f"Từ trong màn đêm, **Nguyệt Vu Nữ** hiện thân đứng sau lưng {actor.mention} — "
            "ánh trăng bạc lan toả, khuếch đại sức mê hoặc của **Quyến Rũ** ra khắp khu vực!"
        ),
        color=0x6A5ACD,
    )
    embed.add_field(
        name="🌀 Hiệu Ứng",
        value=(
            f"Quyến Rũ chuyển thành **Diện Rộng (AOE)** — tác động lên TOÀN BỘ mục tiêu "
            f"trong khu vực, sức mê hoặc tăng thêm **+{NGUYET_VU_NU_AOE_BONUS_PERCENT}%**."
        ),
        inline=False,
    )
    if by_title:
        reason = (
            "✨ Kích hoạt vì bạn mang danh hiệu **🌙 Nguyệt Vu Nữ** — luôn chắc chắn "
            "được hỗ trợ mỗi lần dùng Quyến Rũ."
        )
    else:
        reason = (
            f"🔁 Kích hoạt theo quy luật luân phiên — đây là lần dùng Quyến Rũ thứ "
            f"**{use_count}** (chẵn). Lần kế tiếp (lẻ) sẽ KHÔNG có Nguyệt Vu Nữ hỗ trợ."
        )
    embed.add_field(name="📋 Lý Do", value=reason, inline=False)
    embed.set_image(url=NGUYET_VU_NU_ASSIST_IMAGE)
    return embed


async def _send_moon_activation_embeds(ctx: commands.Context, actor: discord.abc.User, skill_data: dict,
                                         emoji: str = "🌙") -> bool:
    """Gửi 2 embed KÍCH HOẠT tách riêng (vòng tròn Ma Pháp -> Ảnh Skill) — TÁCH HẲN
    khỏi embed kết quả (Mê Hoặc/Hiệu Ứng/Trúng Đích, do nơi gọi tự gửi SAU khi hàm này
    return), theo ĐÚNG yêu cầu người dùng: pattern 3-embed (Kích Hoạt vòng tròn -> Ảnh
    Skill -> Kết Quả), thay vì gộp chung vòng tròn + ảnh skill vào 1 embed như trước.

    ⚠️ TÊN HÀM giữ nguyên "_moon_..." vì lý do lịch sử (ban đầu chỉ viết cho Nguyệt Ma
    Pháp) — GIỜ dùng CHUNG cho MỌI Hệ (16/16 Nguyên Tố, cả Skill bị ép thi triển qua Mê
    Hoặc), tham số `emoji` (mặc định "🌙") cho phép nơi gọi đổi đúng biểu tượng Hệ của
    mình (VD "🌊" cho Thuỷ, "✨" cho các Hệ roleplay khác) thay vì luôn luôn hiện nhầm
    🌙 cho Skill không phải Nguyệt Ma Pháp.

    Embed 1 — 🔮 Vòng Tròn Ma Pháp: hiện tên Skill + mô tả Kích Hoạt + hình vòng
    tròn/lục giác Ma Pháp (get_circle_images(), set_image() cho hiện FULL SIZE — không
    còn set_thumbnail() thu nhỏ như bản gộp cũ) — no-op (KHÔNG gửi gì) nếu Nguyên Tố
    này chưa có ảnh vòng tròn cấu hình. ⚠️ MULTI-HỆ: nếu skill thuộc >1 Hệ (VD Thánh
    Quang "elements": ["holy", "light"]) và cả 2 Hệ đều có ảnh, gửi RIÊNG 1 embed
    vòng tròn cho MỖI Hệ (không cố nhồi nhiều ảnh vào 1 embed — Discord chỉ set_image()
    được đúng 1 ảnh/embed) — người xem thấy đủ cả 2 vòng tròn, không mất Hệ nào.

    Embed 2 — Ảnh Skill: CHỈ hiện `skill_data["image_url"]` (nếu có) làm ảnh chính,
    kèm dòng tên Skill làm title cho có ngữ cảnh — no-op nếu `image_url` rỗng (data
    chưa gắn ảnh minh hoạ riêng, xem docstring data/personal_skills.py).

    Trả về True nếu đã gửi ÍT NHẤT 1 trong 2 embed trên (có vòng tròn HOẶC ảnh Skill),
    False nếu Hệ/Skill này CHƯA cấu hình ảnh nào cả — nơi gọi (nhánh roleplay chung 14
    Nguyên Tố còn lại) dùng giá trị này để tự fallback sang 1 embed TEXT tối thiểu,
    tránh mất hẳn dòng mô tả Kích Hoạt khi data chưa kịp gắn asset.

    Dùng CHUNG cho: nhánh Quyến Rũ (charm, gọi ngay TRƯỚC embed "🌙 Mê Hoặc"), nhánh
    Thuỷ thật (gọi ngay TRƯỚC embed thống kê "🌊 ... thi triển ..."), nhánh roleplay
    của MỌI Nguyên Tố khác chưa có công thức thật (gọi ngay TRƯỚC embed "💫 Hiệu Ứng"),
    VÀ nhánh Skill bị ép thi triển qua Mê Hoặc — mọi nơi gọi TỰ quyết định embed kế
    tiếp của riêng mình, hàm này không biết gì về bước sau đó."""
    sent_any = False
    for circle in get_circle_images(skill_data.get("elements")):
        embed_circle = discord.Embed(
            title=f"{emoji} {actor.display_name} thi triển {skill_data['name']}",
            description=f"*{skill_data.get('activation', '')}*",
            color=COLOR_KYNANG,
        )
        embed_circle.set_image(url=circle)
        await ctx.send(embed=embed_circle)
        sent_any = True

    if skill_data.get("image_url"):
        embed_image = discord.Embed(title=skill_data["name"], color=COLOR_KYNANG)
        embed_image.set_image(url=skill_data["image_url"])
        await ctx.send(embed=embed_image)
        sent_any = True

    return sent_any


# =================================================================
# ⚔️ SKILL VŨ KHÍ (data/weapon_skills.py) qua CHUNG lệnh /kynang — nhánh fallback,
# CHỈ chạy khi get_skill_by_name() (49 Skill Cá Nhân) KHÔNG khớp nhưng
# core/weapon_skills.py::resolve_weapon_skill() khớp được (xem điểm gọi trong
# PersonalSkillsCog.kynang()). Tự phân nhánh mục tiêu THEO ĐÚNG pattern !atk/Skill Thuỷ
# đã dùng (babel_damage_mode/dummy_damage_mode) — KHÔNG dựa vào biến cục bộ của
# kynang() (những biến đó tính TRƯỚC khi biết đây là Skill Vũ Khí), tự dò lại từ đầu,
# giống cách !atk() (1 lệnh riêng) tự dò lại `run`/`_in_training_dummy_zone()` độc lập:
#     1. Đang đứng trong 1 BabelRun ở kênh này -> đánh QUÁI đã /babel_target
#        (core/babel_tower.py, qua core/weapon_skills.py::use_weapon_skill_on_mob()).
#     2. KHÔNG @mention ai VÀ đang đứng đúng ô 🎯 Bia Tập -> Ma Nộm Luyện Tập
#        (core/duel_dummy.py::resolve_weapon_skill_on_dummy()).
#     3. Còn lại -> PvP thật, BẮT BUỘC @mention (core/weapon_skills.py::use_weapon_skill()).
# CẢ 3 NHÁNH tốn Thể Lực (core/stamina.py) THAY VÌ Mana, cùng đủ điều kiện lớp vũ khí +
# Thông Thạo (core/weapon_skills.py::prepare_weapon_skill() — gate DÙNG CHUNG, không ai
# tự chép lại luật riêng).
# =================================================================
def _weapon_skill_failure_text(result: dict, fallback_name: str) -> str:
    """Chuỗi lỗi DÙNG CHUNG cho cả 3 nhánh mục tiêu — `result` là dict "ok": False từ
    core/weapon_skills.py::prepare_weapon_skill() (hoặc use_weapon_skill()/
    use_weapon_skill_on_mob()/duel_dummy.resolve_weapon_skill_on_dummy(), cả 3 đều gọi
    prepare_weapon_skill() nên CÙNG bộ reason)."""
    reason = result["reason"]
    name = result.get("skill_name") or fallback_name
    if reason == "no_weapon":
        return f"❌ Bạn chưa trang bị vũ khí nào để dùng **{name}**."
    if reason == "wrong_weapon_class":
        return (
            f"❌ **{name}** cần lớp vũ khí `{result['need_class']}` — bạn đang cầm "
            f"`{result.get('have_class') or '(trống)'}`."
        )
    if reason == "mastery_too_low":
        return (
            f"❌ Thông Thạo lớp vũ khí của bạn (Lv.`{result['mastery_level']}`) chưa đủ — "
            f"cần Lv.`{result['required']}` trở lên cho **{name}**."
        )
    if reason == "stage_too_low":
        # core/weapon_skills.py::prepare_weapon_skill() — khoá theo CẤP Kiếm Thuật của trường phái
        # (Con Đường Kiếm Sĩ), trả kèm stage / required_stage / class_key / skill_name.
        try:
            from data import sword_path as _sp
            need_name = (_sp.get_stage(result["required_stage"]) or {}).get("name") or f"Cấp {result['required_stage']}"
        except Exception:
            need_name = f"Cấp {result.get('required_stage', '?')}"
        return (
            f"❌ **{name}** cần đạt **{need_name}** ở trường phái này (bạn mới ở Cấp "
            f"`{result.get('stage', '?')}`). Vào 📖 Hồn Thư → 🗡️ Kiếm Đạo để luyện lên cấp."
        )
    if reason == "art_locked":
        # core/weapon_skills.py::prepare_weapon_skill() — Tuyệt Kỹ Thánh Cấp cần lĩnh ngộ Bí Kỹ (ẨN, không nói rõ bí kỹ nào).
        return f"❌ Bạn chưa lĩnh ngộ đủ để thi triển **{name}** — tuyệt kỹ này chỉ mở ra khi bạn tự tìm ra được bí kỹ của nó."
    if reason == "wrong_sword_school":
        from data.sword_path import SWORD_SCHOOLS
        required_school = SWORD_SCHOOLS.get(result.get("need_school"), {}).get("name", result.get("need_school"))
        known = [k for k in (result.get("known_schools") or ()) if k in SWORD_SCHOOLS]
        if known:
            current_school = ", ".join(SWORD_SCHOOLS[k]["name"] for k in known)
            return f"❌ **{name}** thuộc **{required_school}**; các lưu phái bạn đã học: **{current_school}**."
        current_school = SWORD_SCHOOLS.get(result.get("have_school"), {}).get("name", "chưa chọn")
        return f"❌ **{name}** thuộc **{required_school}**; lưu phái hiện tại của bạn là **{current_school}**."
    if reason == "not_enough_stamina":
        return (
            f"❌ Không đủ Thể Lực cho **{name}** (cần `{result['cost']}`, hiện có "
            f"`{result['stamina_now']}`) — Thể Lực hồi rất nhanh, đợi chút rồi thử lại."
        )
    return f"❌ Không thể thi triển **{name}** ({reason})."


async def _cast_weapon_skill(ctx: commands.Context, bot, actor: discord.Member,
                              target: discord.Member | None, weapon_found: tuple) -> None:
    skill_key, skill_data = weapon_found

    # 🗼 BABEL TOWER — mirror ĐÚNG pattern babel_damage_mode của Skill Thuỷ/!atk():
    # đang đứng trong 1 BabelRun ở kênh này -> LUÔN đánh quái đã /babel_target, BẤT KỂ
    # actor có lỡ @mention ai đó hay không (target bị bỏ qua hoàn toàn trong nhánh này).
    run = _active_babel_run(bot, ctx.channel.id)
    if run is not None and actor.id in run.players:
        return await _cast_weapon_skill_on_mob(ctx, bot, actor, run, skill_key, skill_data)

    # 🎯 SÂN TẬP — không @mention ai VÀ đang đứng đúng ô Bia Tập -> Ma Nộm Luyện Tập.
    # `target is not None` (lỡ @mention ai đó dù đang ở Sân Tập) vẫn ưu tiên PvP thật.
    if target is None and _in_training_dummy_zone(bot, ctx):
        return await _cast_weapon_skill_on_dummy(ctx, bot, actor, skill_key, skill_data)

    if target is None:
        if _in_training_dummy_thread_wrong_tile(bot, ctx):
            return await ctx.send(
                f"❌ **{skill_data['name']}** thuộc nhóm Skill Vũ Khí — cần chỉ định mục tiêu, "
                "hoặc `!move` tới đúng ô **🎯 Bia Tập** ở khu này để luyện lên Ma Nộm."
            )
        return await ctx.send(
            f"❌ **{skill_data['name']}** thuộc nhóm Skill Vũ Khí — cần chỉ định mục tiêu "
            f"(VD `/kynang {skill_data['name']} @mục_tiêu`)."
        )
    if target.id == actor.id:
        return await ctx.send("❌ Không thể tự nhắm Skill Vũ Khí vào chính mình.")
    if duel.consume_frozen(bot, actor.id):
        return await ctx.send(embed=_frozen_check_embed(actor))

    # 🏹 KIỂM TẦM (MỚI) — trước đây Skill Vũ Khí PvP KHÔNG kiểm tầm gì cả (đánh trúng từ
    # bất kỳ đâu). Giờ mirror ĐÚNG nhánh Tháp Zenith: tầm suy từ lớp vũ khí của Skill qua
    # wskill.skill_data_for_babel() (Cung/Nỏ/Phi Luân/Quạt = tầm xa, Katana có 4 chiêu
    # override "ranged"), rồi tra bằng CÙNG _check_range()/hằng số như !atk và Skill Thuỷ.
    # Kênh KHÔNG có bản đồ Vị Trí -> luôn "trong tầm" (giữ nguyên hành vi cũ).
    chan_map = resolve_channel_map(ctx.channel, bot=bot)
    if chan_map is not None:
        if not await _require_here(ctx, bot, chan_map):
            return
        await _tick_and_announce(ctx, bot, chan_map)
        target_elsewhere = _elsewhere_map_name(bot, chan_map, target.id)
        if target_elsewhere is not None:
            return await ctx.send(
                f"❌ {target.mention} hiện không có mặt ở **{chan_map.display_name}** "
                f"(đang ở **{target_elsewhere}**) — không thể nhắm tới."
            )
        skill_range = field_range_for_skill(wskill.skill_data_for_babel(skill_data))
        if skill_ignores_range(skill_data) or quang_toc_active(bot, actor.id):
            in_range, distance_text = True, ""   # 🌌 Ultimate / ☀️ Quang Tốc Trảm bất chấp khoảng cách
        else:
            in_range, distance_text = _check_range(bot, chan_map, actor.id, target.id, skill_range)
        if not in_range:
            return await ctx.send(
                f"❌ Còn cách **{distance_text}** — chưa đủ gần để thi triển "
                f"**{skill_data['name']}** (cần ≤{skill_range:g} bước). "
                "Dùng `!move` để tiến lại gần."
            )

    result = wskill.use_weapon_skill(bot, actor.id, target.id, skill_key, in_duel=True)
    if not result["ok"]:
        return await ctx.send(_weapon_skill_failure_text(result, skill_data["name"]))

    await _send_moon_activation_embeds(ctx, actor, skill_data, emoji="⚔️")

    header = discord.Embed(
        title=f"⚔️ {actor.display_name} thi triển {result['skill_name']}",
        description=f"*Vũ khí: {result['weapon_name']}*",
        color=COLOR_KYNANG,
    )
    header.add_field(
        name="⚡ Thể Lực",
        value=f"-{result['stamina_cost']} (còn `{result['stamina_left']}/{result['stamina_cap']}`)",
        inline=True,
    )
    header.add_field(name="🗡️ Thông Thạo Lớp", value=f"Cấp `{result['mastery_level']}`", inline=True)
    await ctx.send(embed=header)

    embed = _combat_result_embed(bot, actor, target, "⚔️ Trúng Đích", result)
    await ctx.send(embed=embed)
    _enter_combat(bot, actor.id, target.id)
    ko_reason = f"Bị **{actor.display_name}** hạ gục trong Đấu Ma Pháp (dùng {result['skill_name']})."
    if await _handle_ko_if_needed(bot, ctx.guild, target.id, ko_reason, result["hp_before"]):
        await ctx.send(f"☠️ {target.mention} vừa cạn hẳn Sinh Mệnh Tuần — bị đưa ra khỏi Đấu Ma Pháp!")
        await _record_pvp_win(ctx, bot, actor.id, target.id)
        return
    await _maybe_golem_auto_attack(ctx, bot, actor, target)


async def _cast_weapon_skill_on_mob(ctx: commands.Context, bot, actor: discord.Member,
                                     run: "babel_tower.BabelRun", skill_key: str, skill_data: dict) -> None:
    """Nhánh Tháp Zenith của _cast_weapon_skill() — mirror ĐÚNG pattern `babel_damage_mode`
    của Skill Thuỷ (kynang()): mục tiêu LUÔN là quái đã /babel_target, tầm đánh suy từ
    lớp vũ khí (core/weapon_skills.py::skill_data_for_babel()), sát thương/vũ khí/Ướt
    Sũng đi qua NGUYÊN core/babel_tower.py::resolve_player_hit_on_mob() (qua
    use_weapon_skill_on_mob()) nên không có công thức riêng nào bị viết lại."""
    if duel.consume_frozen(bot, actor.id):
        return await ctx.send(embed=_frozen_check_embed(actor))

    target_entry = babel_tower.get_player_target_mob(run, actor.id)
    if target_entry is None:
        return await ctx.send("❌ Bạn chưa chọn mục tiêu — dùng `/babel_target` trước.")
    mob_id, mob = target_entry
    if not babel_tower.is_mob_alive(mob):
        return await ctx.send(f"❌ **{mob['name']}** đã gục — chọn mục tiêu khác qua `/babel_target`.")

    skill_for_range = wskill.skill_data_for_babel(skill_data)
    player_state = run.players_field.get(actor.id)
    if player_state is None:
        return await ctx.send("❌ Bạn chưa có vị trí trong tầng — dùng `!move` (xem `/babel_status`).")
    # 🌌 Ultimate bất chấp khoảng cách (cờ "ignore_range") — bỏ qua cửa tầm hoàn toàn.
    if not (skill_ignores_range(skill_data) or quang_toc_active(bot, actor.id)) \
            and not babel_tower.player_can_hit_mob(skill_for_range, mob, player_state):
        range_label = "xa" if skill_for_range["range"] == "ranged" else "gần"
        return await ctx.send(
            f"❌ Chưa đủ gần **{mob['name']}** để thi triển **{skill_data['name']}** (tầm **{range_label}**) "
            "— dùng `!move` để tiến lại gần (xem `/babel_status`)."
        )

    player_level = user_level.get_level(bot, actor.id)
    hp_before = mob["hp"]  # chụp TRƯỚC — use_weapon_skill_on_mob() trừ thẳng vào mob["hp"] mỗi đòn.
    result = wskill.use_weapon_skill_on_mob(bot, actor.id, mob, player_level, skill_key)
    if not result["ok"]:
        return await ctx.send(_weapon_skill_failure_text(result, skill_data["name"]))

    babel_tower.register_player_action(mob, actor.id)
    # 🗡️ Boss real-time (VD Alice) — cộng dồn đếm CD Vorpal Blade cho ĐÚNG 1 hành động
    # Skill Vũ Khí này. Skill Vũ Khí KHÔNG áp Ướt Sũng/Đóng Băng lên quái (chỉ Skill
    # Cá Nhân hệ Thuỷ mới có, xem nhánh kynang()) nên KHÔNG cần gọi apply_stun() ở đây.
    babel_realtime_boss.register_player_action(bot, ctx.channel.id)
    await _send_moon_activation_embeds(ctx, actor, skill_data, emoji="⚔️")

    lines: list[str] = []
    if result["focus_used"]:
        lines.append("🎯 Tụ Lực đang gài được kích hoạt — +50% sát thương đòn này!")
    # 🎭 Né tự nhiên (VD Trait 2 "Time Phase" của Alice) — dùng CHUNG resolve_player_hit_on_mob()
    # nên field "evaded" cũng có mặt ở đây y hệt !atk/kynang (xem _babel_hit_embed()).
    if result.get("evaded"):
        lines.append(f"💨 **{mob['name']}** vừa NÉ ĐƯỢC đòn này!")
    if result.get("true_damage") and not result.get("evaded"):
        lines.append("💥 **SÁT THƯƠNG CHUẨN** — Starforged Katana xé toạc mọi lớp phòng thủ!")
    if result.get("oneshot"):
        lines.append(f"💥 **CHÊNH LỆCH QUÁ LỚN** — hạ gục **{mob['name']}** chỉ trong 1 đòn!")
    elif result["hit_count"] > 1:
        lines.append(f"🎯 Trúng qua **{result['hit_count']}** đòn liên tiếp.")
        per_hit_damages = result.get("hits")
        if per_hit_damages:
            breakdown = " + ".join(f"`{d}`" for d in per_hit_damages)
            lines.append(f"🌊 Chi tiết từng đòn: {breakdown} = `{sum(per_hit_damages)}`.")
    if result["mob_killed"]:
        lines.append(f"☠️ **{mob['name']}** đã gục!")

    embed = discord.Embed(
        title=f"⚔️ {skill_data['name']} — {actor.display_name} ➜ {mob['name']}",
        description="\n".join(lines) if lines else "_(Không có hiệu ứng phụ nào kích hoạt.)_",
        color=COLOR_KYNANG,
    )
    embed.add_field(name="💥 Sát Thương", value=f"`{result['damage']}`", inline=True)
    embed.add_field(
        name="❤️ HP mục tiêu",
        value=f"`{hp_before}` ➜ `{mob['hp']}`/`{mob['max_hp']}`",
        inline=True,
    )
    embed.add_field(
        name="⚡ Thể Lực",
        value=f"-{result['stamina_cost']} (còn `{result['stamina_left']}/{result['stamina_cap']}`)",
        inline=True,
    )
    embed.add_field(name="🗡️ Thông Thạo Lớp", value=f"Cấp `{result['mastery_level']}`", inline=True)
    await ctx.send(embed=embed)

    if babel_tower.is_mob_alive(mob):
        await _apply_babel_mob_counters(ctx, bot, run, actor)


async def _cast_weapon_skill_on_dummy(ctx: commands.Context, bot, actor: discord.Member,
                                       skill_key: str, skill_data: dict) -> None:
    """Nhánh Ma Nộm Luyện Tập của _cast_weapon_skill() — mirror ĐÚNG pattern
    `dummy_damage_mode` của Skill Thuỷ: 100 HP riêng/người, không Block/Evade, tự hồi
    sau 5s không ai đánh tiếp (core/duel_dummy.py::_schedule_dummy_regen_notice()).
    Dùng LẠI `_dummy_hit_embed()` (Skill Thuỷ đang dùng) rồi tự thêm 2 field Thể
    Lực/Thông Thạo Lớp — `_dummy_hit_embed()` chỉ thêm field 🔮 Mana khi `hit` có key
    "mana_cost" (result ở đây KHÔNG có key đó), nên 2 field Mana/Thông Thạo riêng skill
    tự động không hiện, không bị trùng/lệch."""
    if duel.consume_frozen(bot, actor.id):
        return await ctx.send(embed=_frozen_check_embed(actor))

    result = dummy.resolve_weapon_skill_on_dummy(bot, actor.id, skill_key)
    if not result["ok"]:
        return await ctx.send(_weapon_skill_failure_text(result, skill_data["name"]))

    await _send_moon_activation_embeds(ctx, actor, skill_data, emoji="⚔️")

    embed = _dummy_hit_embed(actor, f"⚔️ {skill_data['name']}", result)
    embed.add_field(
        name="⚡ Thể Lực",
        value=f"-{result['stamina_cost']} (còn `{result['stamina_left']}/{result['stamina_cap']}`)",
        inline=True,
    )
    embed.add_field(name="🗡️ Thông Thạo Lớp", value=f"Cấp `{result['mastery_level']}`", inline=True)
    await ctx.send(embed=embed)
    _schedule_dummy_regen_notice(bot, ctx.channel, actor.id)


async def _send_weapon_skill_list(ctx: commands.Context, bot) -> None:
    """`!kynang_list vu_khi` — liệt kê Skill Vũ Khí (data/weapon_skills.py) theo ĐÚNG
    vũ khí người gọi đang trang bị (10 skill/lớp, mở khoá theo Thông Thạo lớp đó —
    xem core/weapon_skills.py::available_skills_for_equipped()). KHÁC 8 nhóm Skill Cá
    Nhân (CATEGORY_ORDER, cố định cho mọi người) — nhóm này ĐỘNG theo trang bị, nên
    tách hẳn khỏi luồng `category in CATEGORY_ORDER` phía trên."""
    info = wskill.available_skills_for_equipped(bot, ctx.author.id)
    if not info["ok"]:
        return await ctx.send(
            "❌ Bạn chưa trang bị vũ khí nào — không có Skill Vũ Khí nào để xem. "
            "Trang bị 1 vũ khí rồi gõ lại `!kynang_list vu_khi`."
        )

    lines = []
    for sk in info["unlocked"]:
        lines.append(f"⚔️ **{sk['name']}** — mở khoá Lv.`{sk['mastery_level_req']}` (Thể Lực: `{sk['stamina_cost']}`)")
    if not lines:
        lines.append("_(Chưa mở khoá Skill Vũ Khí nào — Thông Thạo còn quá thấp.)_")
    locked = info.get("locked")
    if locked is None:
        # Phòng thủ: core cũ chưa trả `locked` -> giữ hành vi cũ.
        if info["next_locked"] is not None:
            nl = info["next_locked"]
            lines.append(f"🔒 **{nl['name']}** — mở khoá ở Thông Thạo Lv.`{nl['mastery_level_req']}`")
    else:
        # 🔒 Skill thường: hiện skill khoá KẾ TIẾP, ghi ĐÚNG điều còn thiếu (Thông Thạo / Cấp Kiếm Thuật).
        # 🌟 Tuyệt Kỹ Thánh Cấp (có art_req): MỖI skill 1 dòng, kèm Bí Kỹ gắn với nó + TIẾN ĐỘ lĩnh ngộ (x/100)
        # để người chơi biết còn bao xa tới lúc mở khoá từng skill.
        normal = [x for x in locked if not x["skill"].get("art_req")]
        saint = [x for x in locked if x["skill"].get("art_req")]
        if normal:
            nl, why = normal[0]["skill"], normal[0]["reasons"]
            need = []
            if "mastery" in why:
                need.append(f"Thông Thạo Lv.`{nl['mastery_level_req']}`")
            if "stage" in why:
                need.append(f"Kiếm Thuật Cấp `{nl.get('stage_req', 1)}`")
            lines.append(f"🔒 **{nl['name']}** — cần {' + '.join(need) if need else 'điều kiện khác'}")
        for x in saint:
            sk, why, art = x["skill"], x["reasons"], x.get("art") or {}
            prog = int(art.get("progress", 0.0))            # làm tròn XUỐNG: 99.6 không hiện thành 100
            bar_txt = "✅ đã làm chủ" if "art" not in why else f"`{prog}/100`"
            extra = []
            if art.get("waiting_for"):
                extra.append("chờ làm chủ " + ", ".join(art["waiting_for"]))
            if "stage" in why:
                extra.append(f"cần Kiếm Thuật Cấp `{sk.get('stage_req', 6)}`")
            if "mastery" in why:
                extra.append(f"Thông Thạo Lv.`{sk['mastery_level_req']}`")
            tail = f" · {' · '.join(extra)}" if extra else ""
            lines.append(f"🔒 **{sk['name']}** — 🌟 bí kỹ **{art.get('name', '?')}**: {bar_txt}{tail}")

    current, cap = core_stamina.get_stamina(bot, ctx.author.id)
    embed = discord.Embed(
        title=f"⚔️ Skill Vũ Khí — {info['weapon_name']}",
        description="\n".join(lines),
        color=COLOR_KYNANG,
    )
    embed.add_field(name="🗡️ Thông Thạo Lớp", value=f"Cấp `{info['mastery_level']}`", inline=True)
    embed.add_field(name="⚡ Thể Lực", value=core_stamina.render_bar(current, cap), inline=True)
    embed.set_footer(text="Đổi vũ khí lớp khác để xem bộ Skill tương ứng · /kynang <tên skill> @mục_tiêu để thi triển.")
    await ctx.send(embed=embed)


class PersonalSkillsCog(commands.Cog):
    """Cog chứa `/kynang` (roleplay + Đấu Ma Pháp thật) và 5 lệnh combat prefix ngắn."""

    def __init__(self, bot):
        self.bot = bot

    # =================================================================
    # 🔮 /kynang — LỆNH DUY NHẤT để thi triển Kỹ Năng Cá Nhân.
    # =================================================================
    @commands.hybrid_command(
        name="kynang",
        description="Thi triển 1 Kỹ Năng Cá Nhân — hệ Thuỷ gây hiệu ứng THẬT, hệ khác chỉ diễn (roleplay).",
    )
    @app_commands.describe(
        ten_ky_nang="Tên Kỹ Năng, gõ đúng tên hiển thị (VD 'Thuỷ Diện Bộ Hành')",
        target="Mục tiêu — bỏ trống để tự áp lên chính mình (bắt buộc nếu Kỹ Năng thuộc nhóm Chiến Đấu)",
    )
    async def kynang(self, ctx: commands.Context, ten_ky_nang: str, target: discord.Member = None):
        actor = ctx.author
        if duel.consume_stun(self.bot, actor.id):
            return await ctx.send(embed=_stunned_check_embed(actor))

        # 🌙 CHẶN MÊ HOẶC — nạn nhân ĐANG bị 1 người khác điều khiển (player_charm_state)
        # KHÔNG được tự ý gõ !kynang cho bản thân; hành động của họ CHỈ được thực thi
        # qua execute_charm_command() (on_message, khi người điều khiển ra lệnh bằng
        # chat thường). Đặt chặn này NGAY SAU consume_stun, TRƯỚC mọi bước khác (kể cả
        # backfill Skill Sơ Cấp) — giống đúng thứ tự ưu tiên với Choáng/Đóng Băng.
        charm_controller_id = duel.get_charm_controller(self.bot, actor.id)
        if charm_controller_id is not None:
            return await ctx.send(
                f"🌙 Bạn đang bị <@{charm_controller_id}> **Mê Hoặc điều khiển** — "
                "không thể tự ý dùng Kỹ Năng, chỉ có thể hành động khi bị ra lệnh."
            )

        await _apply_dot_ticks(ctx, self.bot, actor.id)

        # 🔄 Backfill Skill Sơ Cấp MỚI (nếu có) cho các Nguyên Tố actor đã thẩm định —
        # đảm bảo họ dùng được NGAY Skill Sơ Cấp vừa thêm sau, không cần !cham_qua_cau
        # lại (xem docstring _sync_element_so_cap_skills()).
        _sync_element_so_cap_skills(self.bot, actor.id)

        found = get_skill_by_name(ten_ky_nang)
        if found is None:
            # ⚔️ Không khớp Skill Cá Nhân nào -> thử tra Skill Vũ Khí (data/weapon_skills.py)
            # trước khi báo lỗi hẳn — resolve_weapon_skill() tra được cả skill_key
            # ("longsword_01") lẫn tên hiển thị ("🗡️ Trường Kiếm - Khởi Chiêu").
            weapon_found = wskill.resolve_weapon_skill(ten_ky_nang)
            if weapon_found is not None:
                return await _cast_weapon_skill(ctx, self.bot, actor, target, weapon_found)
            return await ctx.send(f"❌ Không tìm thấy Kỹ Năng nào tên **{ten_ky_nang}** — gõ đúng tên hiển thị (xem `!kynang_list`).")
        skill_key, skill_data = found

        if not _has_skill(self.bot, actor, skill_key):
            return await ctx.send(f"❌ Bạn chưa sở hữu **{skill_data['name']}** — nhờ Owner/Admin cấp qua `!kynang_give`.")

        # 🛠️ ĐÃ SỬA BUG (Điệu Nhảy của Muôn Thú — AoE Thuỷ tự đánh CHÍNH MÌNH ở Tháp Zenith):
        # `is_combat_skill()` chỉ xét category trong data — Skill AoE/single có `dmg_base`
        # thật nhưng KHÔNG thuộc category chiến đấu (VD nhóm triệu hồi) bị coi là "không
        # phải Chiến Đấu" -> lọt qua CẢ 3 cửa: (1) babel_aoe_damage_mode/babel_damage_mode
        # (đều đòi combat_skill) nên KHÔNG quét quái, (2) cửa "cần chỉ định mục tiêu",
        # (3) cửa "không tự nhắm chính mình" -> rơi xuống nhánh PvP Thuỷ với
        # `effective_target_id = actor.id` và bắn thẳng vào actor. Skill có dmg_base thật với
        # target_mode single/aoe LUÔN gây sát thương lên kẻ khác -> coi như Chiến Đấu.
        combat_skill = is_combat_skill(skill_data) or (
            skill_data.get("dmg_base") is not None
            and skill_data.get("target_mode", "single") in ("single", "aoe")
        )

        # 🗼 BABEL TOWER — xác định SỚM (trước khi bắt buộc @mention) để bỏ qua yêu
        # cầu `target` cho đúng Skill Chiến Đấu đơn mục tiêu (BẤT KỂ hệ nào) khi đang
        # đứng trong 1 BabelRun — xem nhánh xử lý đầy đủ ngay bên dưới.
        babel_run = _active_babel_run(self.bot, ctx.channel.id)
        in_babel = babel_run is not None and actor.id in babel_run.players
        # 🗼 BABEL TOWER — MỌI Skill Chiến Đấu có `dmg_base` THẬT (KHÔNG còn giới hạn
        # riêng hệ "water" như trước) đều gây sát thương thật lên quái trong tháp, BẤT
        # KỂ hệ nào (kể cả hệ MỚI thêm sau này) — vì công thức tính dmg lên quái dùng
        # `duel.base_percent_for_skill()`/`resolve_player_hit_on_mob()` vốn hoàn toàn
        # không phụ thuộc `elements`, chỉ cần skill có `dmg_base` số thật. Quyến Rũ
        # (Nguyệt Ma Pháp) đã có nhánh THẬT RIÊNG của chính nó (`_is_charm_skill()`,
        # xử lý điều khiển nạn nhân chứ không phải sát thương HP) nên bị loại khỏi 2
        # nhánh damage này, KHÔNG liên quan gì tới việc giới hạn theo hệ.
        babel_damage_mode = (
            in_babel and combat_skill and skill_data.get("dmg_base") is not None
            and not _is_charm_skill(skill_key)
            and skill_data.get("target_mode", "single") == "single"
        )
        # 🗼 BABEL TOWER — bản AOE của nhánh trên, xem nhánh xử lý đầy đủ bên dưới
        # nhánh single (babel_damage_mode). Cùng điều kiện "MỌI hệ, chỉ cần dmg_base",
        # không riêng gì hệ Thuỷ.
        babel_aoe_damage_mode = (
            in_babel and combat_skill and skill_data.get("dmg_base") is not None
            and not _is_charm_skill(skill_key)
            and skill_data.get("target_mode", "single") == "aoe"
        )
        # 🌙 BABEL TOWER — Quyến Rũ (Charm) nhắm QUÁI thay vì người, CHỈ khi actor KHÔNG
        # @mention ai (target is None) — nếu họ vẫn @mention 1 Member thật trong lúc
        # đứng ở Babel Tower, ưu tiên nhánh Charm-vs-người PvP như cũ (VD charm đồng
        # đội), KHÔNG bị nhánh này giành mất. Xem nhánh xử lý đầy đủ bên dưới.
        babel_charm_mob_mode = in_babel and _is_charm_skill(skill_key) and target is None

        # 🎯 SÂN TẬP (Hội Mạo Hiểm Giả) — mirror ĐÚNG điều kiện babel_damage_mode ở
        # trên, chỉ khác chỗ đứng ĐÚNG ô "🎯 Bia Tập" thay vì đang trong 1 BabelRun.
        # KHÔNG áp dụng cho Mê Hoặc (Ma Nộm không có gì để "điều khiển tự đánh chính
        # nó" có ý nghĩa như quái Babel) — nhắm Ma Nộm CHỈ có ý nghĩa với Skill Chiến
        # Đấu gây dame thật, đơn mục tiêu. `target is None` bắt buộc — @mention ai đó
        # dù đang đứng ở Sân Tập vẫn ưu tiên PvP thật như cũ.
        dummy_damage_mode = (
            not in_babel and target is None and combat_skill
            and dummy.can_target_dummy_with_skill(skill_data)
            and not _is_charm_skill(skill_key)
            and _in_training_dummy_zone(self.bot, ctx)
        )

        # 🚧 BABEL TOWER — CHẶN HẲN Skill Chiến Đấu CHƯA có `dmg_base` thật (và không
        # phải Charm) ngay khi đang đứng trong 1 BabelRun — VÔ ĐIỀU KIỆN, bất kể actor
        # có lỡ @mention 1 người chơi khác (VD đồng đội) hay không. Không có nhánh này,
        # actor mention 1 Member thật sẽ khiến `target is not None` -> bỏ qua hẳn câu
        # check "cần chỉ định mục tiêu" bên dưới -> rơi thẳng xuống nhánh PvP roleplay
        # cũ ("???", không dmg thật) NGAY TRONG Babel — không phải hành vi mong muốn:
        # những Skill này CHƯA được thiết kế hiệu ứng thật cho PvE Babel (không phải
        # chỉ thiếu cơ chế "đổi mục tiêu sang quái" như babel_damage_mode/aoe xử lý),
        # nên phải chặn HOÀN TOÀN việc dùng trong Babel, không riêng gì trường hợp
        # thiếu mention. KHÔNG trừ Ô/CD gì (return NGAY trước mọi bước tốn tài nguyên).
        babel_unconfigured_combat = (
            in_babel and combat_skill and skill_data.get("dmg_base") is None
            and not _is_charm_skill(skill_key)
        )
        if babel_unconfigured_combat:
            return await ctx.send(
                f"⚠️ **{skill_data['name']}** chưa được cấu hình hiệu ứng thật trong "
                "Babel Tower — không thể dùng ở đây cho tới khi được thiết kế xong."
            )

        if (
            combat_skill and target is None
            and not babel_damage_mode and not babel_aoe_damage_mode and not babel_charm_mob_mode
            and not dummy_damage_mode
        ):
            # 🎯 Đứng ĐÚNG ô Bia Tập rồi mà dummy_damage_mode VẪN False -> lý do CHẮC
            # CHẮN là bản thân Skill không đủ điều kiện nhắm Ma Nộm (thiếu dmg_base —
            # Charm đã bị loại riêng ở trên rồi), KHÔNG PHẢI do vị trí -> báo đúng lý
            # do, không gợi ý !move (đứng đó rồi, di chuyển không giải quyết được gì).
            if not in_babel and _in_training_dummy_zone(self.bot, ctx):
                return await ctx.send(
                    f"❌ **{skill_data['name']}** không có sát thương trực tiếp lên 1 mục tiêu "
                    "(Kỹ Năng buff/hỗ trợ thuần, không phải Chiến Đấu sát thương) — không luyện "
                    "lên Ma Nộm được, cần @mention 1 người chơi thật để dùng kiểu PvP roleplay."
                )
            if not in_babel and _in_training_dummy_thread_wrong_tile(self.bot, ctx):
                return await ctx.send(
                    f"❌ **{skill_data['name']}** thuộc nhóm Chiến Đấu — cần chỉ định mục tiêu, "
                    "hoặc `!move` tới đúng ô **🎯 Bia Tập** ở khu này để luyện lên Ma Nộm."
                )
            return await ctx.send(f"❌ **{skill_data['name']}** thuộc nhóm Chiến Đấu — cần chỉ định mục tiêu.")
        if target is not None and target.id == actor.id and combat_skill:
            return await ctx.send("❌ Không thể tự nhắm Kỹ Năng Chiến Đấu vào chính mình.")

        # -------------------------------------------------------------
        # 🗼 BABEL TOWER — đang đứng trong 1 BabelRun ở kênh này VÀ đây là Skill Chiến
        # Đấu (BẤT KỂ hệ nào, chỉ cần có `dmg_base` thật) gây sát thương trực tiếp 1
        # mục tiêu (target_mode "single", KHÔNG phải Mê Hoặc/self/ally/team/aoe —
        # những mode đó không nhắm "1 kẻ địch" theo nghĩa cần đổi sang quái) -> đánh
        # QUÁI đang /babel_target thay vì bắt buộc @mention người, theo ĐÚNG pattern
        # đã dùng cho !atk. `target` (nếu người chơi lỡ vẫn @mention ai đó) bị BỎ QUA
        # hoàn toàn trong nhánh này.
        # -------------------------------------------------------------
        if babel_damage_mode:
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))

            target_entry = babel_tower.get_player_target_mob(babel_run, actor.id)
            if target_entry is None:
                return await ctx.send("❌ Bạn chưa chọn mục tiêu — dùng `/babel_target` trước.")
            mob_id, mob = target_entry
            if not babel_tower.is_mob_alive(mob):
                return await ctx.send(f"❌ **{mob['name']}** đã gục — chọn mục tiêu khác qua `/babel_target`.")

            player_state = babel_run.players_field.get(actor.id)
            if player_state is None or not babel_tower.player_can_hit_mob(skill_data, mob, player_state):
                return await ctx.send(
                    f"❌ Chưa đủ gần **{mob['name']}** để thi triển **{skill_data['name']}** "
                    "— dùng `!move` để tiến lại gần (xem `/babel_status`)."
                )

            can_cast, cost, mana_now = duel.can_cast_skill(self.bot, actor.id, skill_key, skill_data)
            if not can_cast:
                return await ctx.send(
                    f"❌ Không đủ Mana cho **{skill_data['name']}** (cần `{cost}`, hiện có `{mana_now}`)."
                )
            _spent_ok, mana_left = user_level.spend_mana(self.bot, actor.id, cost)

            # 🔮 ĐỒNG BỘ với nhánh PvP Hệ Thuỷ (xem ghi chú "ĐÃ SỬA BUG" ở nhánh đó,
            # phía dưới file) và nhánh Mê Hoặc-vs-quái — mọi lần /kynang gây sát thương
            # thật ĐỀU nên hiện đủ vòng tròn Ma Pháp + ảnh Skill trước khi ra kết quả,
            # không riêng Hệ Thuỷ (Skill Chiến Đấu trong Babel có thể thuộc BẤT KỲ hệ
            # nào — xem điều kiện babel_damage_mode ở trên, chỉ cần có dmg_base, không
            # lọc theo "elements"). Trước bản sửa này Babel hoàn toàn KHÔNG hiện ảnh gì.
            # Emoji ĐỒNG BỘ đúng 3 mức như nhánh roleplay PvP (dòng ~3443): 🌊 Thuỷ /
            # 🌙 Nguyệt / ✨ mọi Hệ khác — KHÔNG gộp Nguyệt vào "✨" (2 Hệ ĐANG có data
            # thật hiện tại, theo yêu cầu người dùng phải xét đủ cả 2, không riêng Thuỷ).
            is_water_skill = has_element(skill_data, "water")
            if is_water_skill:
                activation_emoji = "🌊"
            elif has_element(skill_data, "moon"):
                activation_emoji = "🌙"
            else:
                activation_emoji = "✨"
            await _send_moon_activation_embeds(ctx, actor, skill_data, emoji=activation_emoji)

            prof_before = duel.get_proficiency(self.bot, actor.id, skill_key)
            base_percent = duel.base_percent_for_skill(skill_data, prof_before["level"])

            focus_used = duel.consume_focus(self.bot, actor.id)
            if focus_used:
                base_percent *= (1 + duel.FOCUS_DAMAGE_BONUS)
            # 🔮 Thưởng linh hoạt của Ma Thuật Sơ Cấp (đổi phép xen kẽ) — 0 nếu skill không thuộc Ma Thuật Sơ Cấp.
            base_percent, magic_flex_bonus = duel.apply_magic_flex(self.bot, actor.id, skill_key, base_percent)

            # ⚠️ GIẢN LƯỢC — chỉ áp 2 special_effects còn Ý NGHĨA khi mục tiêu là 1
            # quái ephemeral (execute_low_hp đọc %HP mob, multi_hit chia đòn nhỏ).
            # Các effect còn lại (dot/stun/prison_lock/blind/freeze/pierce_block/
            # ignore_evade) gắn vào state phòng thủ CỦA 1 discord.Member thật (xem
            # core/personal_skill_duel.py::_apply_damage_special_effects()) — quái
            # Babel KHÔNG có state đó nên bị bỏ qua, giống đúng mức giản lược !atk đã
            # chấp nhận cho Đánh Thường (BABEL_TOWER_DESIGN.md).
            effects = skill_data.get("special_effects") or []
            execute_eff = next((e for e in effects if e["type"] == "execute_low_hp"), None)
            if execute_eff is not None and mob["max_hp"] > 0 and (mob["hp"] / mob["max_hp"]) <= execute_eff.get("threshold", 0.3):
                base_percent *= (1 + execute_eff.get("bonus", 0.0))
            multi_eff = next((e for e in effects if e["type"] == "multi_hit"), None)
            hit_count = multi_eff.get("hit_count", 1) if multi_eff else 1
            per_hit_percent = base_percent / max(1, hit_count)

            # 🌊 Skill hệ Thuỷ MỚI được áp Ướt Sũng/Đóng Băng THẬT lên quái (giống hệt
            # cách nó áp lên người chơi ở nhánh PvP bên dưới) — đọc ĐÚNG special_effects
            # của skill, MỖI đòn landed cộng 1 lần, khớp semantics
            # duel._apply_damage_special_effects(). Bỏ qua hoàn toàn cho skill KHÔNG
            # phải hệ Thuỷ (không có gì để cộng). `is_water_skill` đã khai báo sớm hơn
            # (ngay trước khi gọi _send_moon_activation_embeds() ở trên) — tái dùng.
            just_frozen_mob = False

            player_level = user_level.get_level(self.bot, actor.id)
            hp_before = mob["hp"]  # chụp TRƯỚC vòng lặp — resolve_player_hit_on_mob() trừ thẳng vào mob["hp"] mỗi đòn.
            total_damage = 0
            last_hit = None
            per_hit_damages: list[int] = []  # breakdown TỪNG đòn (multi_hit), xem dòng hiển thị bên dưới.
            for _ in range(hit_count):
                if not babel_tower.is_mob_alive(mob):
                    break
                last_hit = babel_tower.resolve_player_hit_on_mob(
                    mob, per_hit_percent, player_level,
                    bot=self.bot, attacker_id=actor.id, skill_data=skill_data,
                )
                total_damage += last_hit["damage"]
                per_hit_damages.append(last_hit["damage"])
                if is_water_skill and babel_tower.is_mob_alive(mob):
                    water_result = babel_tower.apply_water_hit_effects_to_mob(mob, effects)
                    just_frozen_mob = just_frozen_mob or water_result["just_frozen"]
            babel_tower.register_player_action(mob, actor.id)
            # 🗡️ Boss real-time (VD Alice) — cộng dồn đếm CD Vorpal Blade cho ĐÚNG 1
            # hành động Skill này (không nhân theo hit_count/multi_hit). Nếu đòn Đóng
            # Băng THẬT vừa kết đông chính con boss real-time -> huỷ NGAY telegraph
            # đang bay dở của nó (apply_stun() tự no-op an toàn nếu kênh này không có
            # encounter real-time nào, hoặc mob vừa đông không phải boss real-time).
            babel_realtime_boss.register_player_action(self.bot, ctx.channel.id)
            if just_frozen_mob and babel_realtime_boss.is_realtime_mob(mob):
                babel_realtime_boss.apply_stun(self.bot, ctx.channel.id)

            cfg = duel.tier_config(duel.get_skill_tier(skill_data))
            prof_result = duel.add_proficiency_exp(self.bot, actor.id, skill_key, cfg["exp"])
            user_level.add_personal_skill_xp(self.bot, actor.id, "duel_cast")
            await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))

            # ĐỒNG BỘ với _babel_hit_embed()/_combat_result_embed() (PvP): số liệu
            # (sát thương/HP) giờ nằm ở 2 field riêng bên dưới, KHÔNG còn gộp vào
            # description — description chỉ giữ các dòng hiệu ứng đặc biệt.
            lines: list[str] = []
            if focus_used:
                lines.append("🎯 Tụ Lực đang gài được kích hoạt — +50% sát thương đòn này!")
            if last_hit is not None and last_hit["oneshot"]:
                lines.append(f"💥 **CHÊNH LỆCH QUÁ LỚN** — hạ gục **{mob['name']}** chỉ trong 1 đòn!")
            elif hit_count > 1:
                lines.append(f"🎯 Trúng qua **{hit_count}** đòn liên tiếp.")
                if per_hit_damages:
                    breakdown = " + ".join(f"`{d}`" for d in per_hit_damages)
                    lines.append(f"🌊 Chi tiết từng đòn: {breakdown} = `{sum(per_hit_damages)}`.")
            if not babel_tower.is_mob_alive(mob):
                lines.append(f"☠️ **{mob['name']}** đã gục!")

            embed = discord.Embed(
                title=f"✨ {skill_data['name']} — {actor.display_name} ➜ {mob['name']}",
                description="\n".join(lines) if lines else "_(Không có hiệu ứng phụ nào kích hoạt.)_",
                color=COLOR_KYNANG,
            )
            embed.add_field(name="💥 Sát Thương", value=f"`{total_damage}`", inline=True)
            embed.add_field(
                name="❤️ HP mục tiêu",
                value=f"`{hp_before}` ➜ `{mob['hp']}`/`{mob['max_hp']}`",
                inline=True,
            )
            embed.add_field(name="🔮 Mana", value=f"-{cost} (còn `{mana_left}`)", inline=True)
            prof_note = f" (+{prof_result['levels_gained']} Cấp!)" if prof_result["leveled_up"] else ""
            embed.add_field(name="📈 Thông Thạo", value=f"Cấp `{prof_result['level']}`{prof_note}", inline=True)
            if is_water_skill and babel_tower.is_mob_alive(mob):
                soaked_now = babel_tower.mob_soaked_stacks(mob)
                if just_frozen_mob:
                    embed.add_field(name="❄️ Đóng Băng", value=f"**{mob['name']}** bị Đóng Băng — mất lượt phản công kế tiếp!", inline=False)
                elif soaked_now > 0:
                    embed.add_field(name="💧 Ướt Sũng", value=f"**{mob['name']}** hiện có `{soaked_now}/{duel.SOAKED_MAX_STACKS}` stack.", inline=True)
            await ctx.send(embed=embed)

            if babel_tower.is_mob_alive(mob):
                await _apply_babel_mob_counters(ctx, self.bot, babel_run, actor)
            return

        # -------------------------------------------------------------
        # 🗼 BABEL TOWER — Skill Chiến Đấu AOE ("target_mode": "aoe", BẤT KỂ hệ nào,
        # VD "Trăm Mũi Tên Băng") -> quét TOÀN BỘ quái CÒN SỐNG trong tầng hiện tại
        # (KHÔNG chỉ đúng 1 con đã `/babel_target`, và KHÔNG đòi hỏi mob_can_attack()
        # trong tầm như nhánh single ở trên — đúng tinh thần "quét sạch kẻ địch diện
        # rộng" của AOE). `target` (nếu người chơi lỡ vẫn @mention ai đó) bị BỎ QUA
        # hoàn toàn, giống nhánh single. Tốn Mana/tính Thông Thạo ĐÚNG 1 LẦN cho cả
        # loạt, KHÔNG nhân theo số quái trúng đòn.
        # -------------------------------------------------------------
        if babel_aoe_damage_mode:
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))

            alive_mob_ids = babel_run.alive_mob_ids()
            if not alive_mob_ids:
                return await ctx.send("❌ Không còn quái nào để nhắm — tầng đã dọn sạch.")

            can_cast, cost, mana_now = duel.can_cast_skill(self.bot, actor.id, skill_key, skill_data)
            if not can_cast:
                return await ctx.send(
                    f"❌ Không đủ Mana cho **{skill_data['name']}** (cần `{cost}`, hiện có `{mana_now}`)."
                )
            _spent_ok, mana_left = user_level.spend_mana(self.bot, actor.id, cost)

            # 🔮 ĐỒNG BỘ với nhánh single-target ở trên — xem ghi chú tại đó (3 mức
            # emoji Thuỷ/Nguyệt/khác, KHÔNG gộp Nguyệt vào "✨").
            is_water_skill = has_element(skill_data, "water")
            if is_water_skill:
                activation_emoji = "🌊"
            elif has_element(skill_data, "moon"):
                activation_emoji = "🌙"
            else:
                activation_emoji = "✨"
            await _send_moon_activation_embeds(ctx, actor, skill_data, emoji=activation_emoji)

            prof_before = duel.get_proficiency(self.bot, actor.id, skill_key)
            base_percent = duel.base_percent_for_skill(skill_data, prof_before["level"])

            focus_used = duel.consume_focus(self.bot, actor.id)
            if focus_used:
                base_percent *= (1 + duel.FOCUS_DAMAGE_BONUS)
            # 🔮 Thưởng linh hoạt của Ma Thuật Sơ Cấp (đổi phép xen kẽ) — 0 nếu skill không thuộc Ma Thuật Sơ Cấp.
            base_percent, magic_flex_bonus = duel.apply_magic_flex(self.bot, actor.id, skill_key, base_percent)

            # ⚠️ GIẢN LƯỢC giống hệt nhánh single (xem ghi chú ở đó) — execute_low_hp
            # tính RIÊNG theo %HP của TỪNG quái, multi_hit chia đòn nhỏ áp dụng CHUNG
            # cho mọi quái trúng AOE (không nhân đôi số đòn theo số quái).
            effects = skill_data.get("special_effects") or []
            execute_eff = next((e for e in effects if e["type"] == "execute_low_hp"), None)
            multi_eff = next((e for e in effects if e["type"] == "multi_hit"), None)
            hit_count = multi_eff.get("hit_count", 1) if multi_eff else 1

            # 🌊 Y HỆT nhánh single (xem ghi chú ở đó) — áp Ướt Sũng/Đóng Băng THẬT lên
            # TỪNG quái trúng AOE, độc lập nhau (mỗi quái tự tích stack/tự Đóng Băng
            # riêng, không cộng dồn chéo). `is_water_skill` đã khai báo sớm hơn (ngay
            # trước khi gọi _send_moon_activation_embeds() ở trên) — tái dùng.
            frozen_names = []
            # 🗡️ Boss real-time (VD Alice) — cờ CHUNG cho cả lượt AOE này, xem chỗ set
            # bên dưới trong vòng lặp + chỗ đọc SAU vòng lặp (apply_stun() gọi ĐÚNG 1
            # lần cho cả AOE, không lặp lại theo từng quái trúng đòn).
            realtime_mob_frozen = False

            player_level = user_level.get_level(self.bot, actor.id)
            hit_lines = []
            killed_names = []
            total_damage_all = 0
            for mob_id in alive_mob_ids:
                mob = babel_run.mobs[mob_id]
                mob_percent = base_percent
                if execute_eff is not None and mob["max_hp"] > 0 and (mob["hp"] / mob["max_hp"]) <= execute_eff.get("threshold", 0.3):
                    mob_percent *= (1 + execute_eff.get("bonus", 0.0))
                per_hit_percent = mob_percent / max(1, hit_count)

                mob_damage = 0
                last_hit = None
                mob_just_frozen = False
                mob_per_hit_damages: list[int] = []  # breakdown TỪNG đòn (multi_hit) CỦA RIÊNG quái này.
                for _ in range(hit_count):
                    if not babel_tower.is_mob_alive(mob):
                        break
                    last_hit = babel_tower.resolve_player_hit_on_mob(
                        mob, per_hit_percent, player_level,
                        bot=self.bot, attacker_id=actor.id, skill_data=skill_data,
                    )
                    mob_damage += last_hit["damage"]
                    mob_per_hit_damages.append(last_hit["damage"])
                    if is_water_skill and babel_tower.is_mob_alive(mob):
                        water_result = babel_tower.apply_water_hit_effects_to_mob(mob, effects)
                        mob_just_frozen = mob_just_frozen or water_result["just_frozen"]
                babel_tower.register_player_action(mob, actor.id)
                total_damage_all += mob_damage
                if mob_just_frozen:
                    frozen_names.append(mob["name"])
                    if babel_realtime_boss.is_realtime_mob(mob):
                        realtime_mob_frozen = True

                if last_hit is not None and last_hit["oneshot"]:
                    hit_lines.append(f"💥 **{mob['name']}** — CHÊNH LỆCH QUÁ LỚN, hạ gục chỉ trong 1 đòn!")
                else:
                    soaked_note = ""
                    if is_water_skill and babel_tower.is_mob_alive(mob):
                        soaked_now = babel_tower.mob_soaked_stacks(mob)
                        if mob_just_frozen:
                            soaked_note = " — ❄️ Đóng Băng"
                        elif soaked_now > 0:
                            soaked_note = f" — 💧 `{soaked_now}/{duel.SOAKED_MAX_STACKS}` Ướt Sũng"
                    breakdown_note = ""
                    if len(mob_per_hit_damages) > 1:
                        breakdown_note = " (" + " + ".join(str(d) for d in mob_per_hit_damages) + ")"
                    hit_lines.append(f"🎯 **{mob['name']}** — {mob_damage}{breakdown_note} sát thương (còn **{mob['hp']}** HP){soaked_note}.")
                if not babel_tower.is_mob_alive(mob):
                    killed_names.append(mob["name"])

            # 🗡️ Boss real-time — ĐÚNG 1 lần cho cả lượt AOE (không phải mỗi quái
            # trúng đòn là 1 hành động), xem docstring biến `realtime_mob_frozen` ở
            # trên. apply_stun() tự no-op an toàn nếu kênh này không có encounter
            # real-time nào.
            babel_realtime_boss.register_player_action(self.bot, ctx.channel.id)
            if realtime_mob_frozen:
                babel_realtime_boss.apply_stun(self.bot, ctx.channel.id)

            cfg = duel.tier_config(duel.get_skill_tier(skill_data))
            prof_result = duel.add_proficiency_exp(self.bot, actor.id, skill_key, cfg["exp"])
            user_level.add_personal_skill_xp(self.bot, actor.id, "duel_cast")
            await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))

            embed = discord.Embed(
                title=f"✨ {actor.display_name} thi triển {skill_data['name']} (diện rộng)",
                description="\n".join(hit_lines),
                color=COLOR_KYNANG,
            )
            embed.add_field(name="💥 Tổng Sát Thương", value=str(total_damage_all), inline=True)
            embed.add_field(name="🔮 Mana", value=f"-{cost} (còn `{mana_left}`)", inline=True)
            prof_note = f" (+{prof_result['levels_gained']} Cấp!)" if prof_result["leveled_up"] else ""
            embed.add_field(name="📈 Thông Thạo", value=f"Cấp `{prof_result['level']}`{prof_note}", inline=True)
            if focus_used:
                embed.add_field(name="🎯 Tụ Lực", value="+50% sát thương đòn này", inline=True)
            if frozen_names:
                embed.add_field(name="❄️ Đóng Băng", value=", ".join(f"**{n}**" for n in frozen_names) + " — mất lượt phản công kế tiếp!", inline=False)
            if killed_names:
                embed.add_field(name="☠️", value=", ".join(f"**{n}**" for n in killed_names) + " đã gục!", inline=False)
            await ctx.send(embed=embed)

            if not babel_run.is_cleared():
                await _apply_babel_mob_counters(ctx, self.bot, babel_run, actor)
            return

        # -------------------------------------------------------------
        # 🎯 SÂN TẬP — Skill Chiến Đấu đơn mục tiêu (dmg_base thật, target_mode
        # "single") nhắm Ma Nộm Luyện Tập khi actor không @mention ai, đang đứng ĐÚNG
        # ô "🎯 Bia Tập" (core/duel_dummy.py lo hết phần Mana/Thông Thạo/dame, xem
        # resolve_skill_on_dummy() — mirror gần như 1:1 nhánh babel_damage_mode ở
        # trên, chỉ khác chỗ không có Ướt Sũng/Đóng Băng/oneshot vì Ma Nộm không phải
        # 1 quái Babel thật).
        # -------------------------------------------------------------
        if dummy_damage_mode:
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))

            is_water_skill = has_element(skill_data, "water")
            activation_emoji = "🌊" if is_water_skill else ("🌙" if has_element(skill_data, "moon") else "✨")
            await _send_moon_activation_embeds(ctx, actor, skill_data, emoji=activation_emoji)

            hit = dummy.resolve_skill_on_dummy(self.bot, actor.id, skill_key)
            if not hit["ok"]:
                if hit["reason"] == "not_enough_mana":
                    return await ctx.send(
                        f"❌ Không đủ Mana cho **{hit['skill_name']}** (cần `{hit['cost']}`, hiện có `{hit['mana_now']}`)."
                    )
                return await ctx.send(f"❌ Không thể thi triển **{skill_data['name']}** lên Ma Nộm Luyện Tập.")

            await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))
            await ctx.send(embed=_dummy_hit_embed(actor, f"✨ {skill_data['name']}", hit))
            _schedule_dummy_regen_notice(self.bot, ctx.channel, actor.id)
            return

        # -------------------------------------------------------------
        # 🌙 BABEL TOWER — Quyến Rũ (Charm) nhắm QUÁI đang /babel_target. Quái không
        # sở hữu Ma Pháp/Kỹ Năng thật (bot HIỆN CHƯA phân biệt loại quái "biết phép"
        # như Yêu Tinh Pháp Sư khỏi quái thường) nên bị Mê Hoặc ép quay ĐÚNG đòn Đánh
        # Thường/ATK gốc của CHÍNH nó (babel_tower.mob_self_attack()) vào bản thân —
        # KHÔNG dùng cast_charm()/apply_charm() (2 hàm đó gắn player_charm_state cho 1
        # discord user_id thật, không áp dụng cho quái ephemeral), KHÔNG có bước "điều
        # khiển tiếp qua chat thường" như Charm-vs-người (quái không đọc on_message).
        # Sát thương ra ĐÚNG chỉ số quái tự có, KHÔNG phụ thuộc Tier/Thông Thạo của
        # actor — khớp đúng bản chất "Quyến Rũ không tự gây sát thương", chỉ điều
        # khiển nạn nhân dùng vũ khí của CHÍNH nó.
        # -------------------------------------------------------------
        if babel_charm_mob_mode:
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))

            target_entry = babel_tower.get_player_target_mob(babel_run, actor.id)
            if target_entry is None:
                return await ctx.send("❌ Bạn chưa chọn mục tiêu — dùng `/babel_target` trước.")
            mob_id, mob = target_entry
            if not babel_tower.is_mob_alive(mob):
                return await ctx.send(f"❌ **{mob['name']}** đã gục — chọn mục tiêu khác qua `/babel_target`.")

            if babel_tower.mob_resists_charm(mob):
                return await ctx.send(f"❌ **{mob['name']}** là Boss — ý chí quá mạnh, Mê Hoặc không có tác dụng.")
            if babel_tower.get_mob_charm_controller(mob) == actor.id:
                return await ctx.send(f"🌙 **{mob['name']}** đã đang nghe lệnh bạn rồi.")

            player_state = babel_run.players_field.get(actor.id)
            if player_state is None or not babel_tower.player_can_hit_mob(skill_data, mob, player_state):
                return await ctx.send(
                    f"❌ Chưa đủ gần **{mob['name']}** để thi triển **{skill_data['name']}** "
                    "— dùng `!move` để tiến lại gần (xem `/babel_status`)."
                )

            can_cast, cost, mana_now = duel.can_cast_skill(self.bot, actor.id, skill_key, skill_data)
            if not can_cast:
                return await ctx.send(
                    f"❌ Không đủ Mana cho **{skill_data['name']}** (cần `{cost}`, hiện có `{mana_now}`)."
                )
            _spent_ok, mana_left = user_level.spend_mana(self.bot, actor.id, cost)

            # 🌙 Gắn trạng thái Mê Hoặc lên quái (persist theo BabelRun) — KHÔNG gây sát
            # thương lúc cast, mirror duel.apply_charm() của người chơi. Quái bị mê không
            # phản công; người điều khiển ra lệnh qua chat (xem on_message/_run_mob_charm_command).
            babel_tower.apply_mob_charm(mob, actor.id)
            # 🌙 Nguyệt Vu Nữ — dùng ĐÚNG luật luân phiên/danh hiệu như Charm-vs-người
            # (_register_charm_use()): kích hoạt -> AOE, mê MỌI quái sống còn lại (trừ boss kháng).
            use_count, aoe_triggered = _register_charm_use(self.bot, actor.id)
            aoe_mobs, aoe_resisted = ([], [])
            if aoe_triggered:
                aoe_mobs, aoe_resisted = babel_tower.charm_all_mobs(
                    babel_run, actor.id, exclude_mob_id=mob_id,
                )
            # 🗡️ Boss real-time — chỉ cộng dồn đếm CD Vorpal Blade cho hành động này.
            babel_realtime_boss.register_player_action(self.bot, ctx.channel.id)

            cfg = duel.tier_config(duel.get_skill_tier(skill_data))
            prof_result = duel.add_proficiency_exp(self.bot, actor.id, skill_key, cfg["exp"])
            user_level.add_personal_skill_xp(self.bot, actor.id, "duel_cast")
            await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))

            await _send_moon_activation_embeds(ctx, actor, skill_data)

            desc = (
                f"🌙 **{mob['name']}** đã bị Mê Hoặc — từ giờ nó nghe lệnh {actor.mention}, "
                f"không còn phản công hay tiến sát ai.\n"
                f"Ra lệnh bằng chat thường: `{self.CHARM_SELFDESTRUCT_KEYWORDS[0]}` (ép nó tự đánh chính mình), "
                f"`tấn công` / `giết` (ép nó đánh quái đang `/babel_target`, hoặc quái khác), "
                f"`{self.CHARM_RELEASE_KEYWORDS[0]}` (thả nó ra)."
            )
            if aoe_triggered:
                others = ", ".join(f"**{m['name']}**" for _mid, m in aoe_mobs)
                if others:
                    desc += f"\n🌀 Diện Rộng: cũng mê hoặc {others}."
                else:
                    desc += "\n🌀 Diện Rộng: không còn quái nào khác để mê hoặc."
                if aoe_resisted:
                    desc += (
                        "\n🛡️ Kháng Mê Hoặc: "
                        + ", ".join(f"**{m['name']}**" for _mid, m in aoe_resisted) + "."
                    )
            embed2 = discord.Embed(title="🌙 Mê Hoặc (Quái Bị Điều Khiển)", description=desc, color=0x6A5ACD)
            embed2.add_field(name="🔮 Mana", value=f"-{cost} (còn `{mana_left}`)", inline=True)
            prof_note = f" (+{prof_result['levels_gained']} Cấp!)" if prof_result["leveled_up"] else ""
            embed2.add_field(name="📈 Thông Thạo", value=f"Cấp `{prof_result['level']}`{prof_note}", inline=True)
            await ctx.send(embed=embed2)
            if aoe_triggered:
                await ctx.send(embed=_build_nguyet_vu_nu_embed(
                    actor, use_count, by_title=is_nguyet_vu_nu(self.bot, actor.id),
                ))

            save_state(self.bot)  # mob["charmed_by"] VỪA đổi — PHẢI persist (BabelRun.to_dict()).

            # Quái bị mê tự bỏ qua trong mobs_counter_attack(); các quái khác vẫn phản công.
            if not babel_run.is_cleared():
                await _apply_babel_mob_counters(ctx, self.bot, babel_run, actor)
            return

        # -------------------------------------------------------------
        # 🗺️ BUFF DI CHUYỂN (Vị Trí/Khoảng Cách, phương án "b") — áp dụng BẤT KỂ
        # element (nước hay không), luôn CỘNG THÊM lên trên hiệu ứng gốc của Skill bên
        # dưới (KHÔNG thay thế) — CHỈ có tác dụng nếu kênh hiện tại có bản đồ (xem
        # resolve_channel_map()), skill KHÔNG có tác dụng gì thêm ở kênh thường ngoài
        # 2 nhánh water/roleplay vốn có.
        # -------------------------------------------------------------
        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is not None:
            if not await _require_here(ctx, self.bot, chan_map):
                return
            await _tick_and_announce(ctx, self.bot, chan_map)
            if fp.is_movement_skill(skill_key):
                state = get_field_state(self.bot, chan_map, actor.id)
                effect = fp.apply_move_buff(state, skill_key)
                await ctx.send(
                    f"🧭 {actor.mention} kích hoạt hiệu ứng di chuyển từ **{skill_data['name']}** "
                    f"— {effect['duration_turns']} lượt."
                )

        # -------------------------------------------------------------
        # 🌙 QUYẾN RŨ (Mê Hoặc/Charm) THẬT — riêng skill_key duel.CHARM_SKILL_KEY, tách
        # HẲN khỏi 2 nhánh Thuỷ/roleplay bên dưới (xem core/personal_skill_duel.py khối
        # "🌙 MÊ HOẶC (CHARM/CONTROL)"). KHÔNG gây sát thương ngay lúc cast — chỉ gắn
        # quyền điều khiển nạn nhân; điều khiển thật diễn ra sau đó qua chat thường
        # (xem on_message bên dưới class này).
        # -------------------------------------------------------------
        if _is_charm_skill(skill_key):
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))

            # Quyết định AOE TRƯỚC khi cast — dùng chính luật luân phiên/danh hiệu cũ
            # (_register_charm_use()), giờ không còn thuần hiển thị nữa mà quyết định
            # THẬT danh sách nạn nhân bị mê hoặc.
            use_count, aoe_triggered = _register_charm_use(self.bot, actor.id)
            target_ids = (
                _collect_charm_aoe_targets(self.bot, chan_map, actor.id, target.id)
                if aoe_triggered else [target.id]
            )
            # ⚠️ SỬA BUG: NGUYET_VU_NU_AOE_BONUS_PERCENT trước đây CHỈ nằm trong text
            # embed (_build_nguyet_vu_nu_embed()), KHÔNG hề ảnh hưởng gì tới cơ chế thật
            # — giờ truyền thẳng vào cast_charm() làm bonus sức mê hoặc THẬT (khuếch đại
            # ngưỡng Thông Thạo nạn nhân cần vượt qua để tự thoát Mê Hoặc, xem
            # core/personal_skill_duel.py::check_and_maybe_break_charm()). Không AOE ->
            # bonus = 0.0 (trung tính, giữ nguyên hành vi cũ cho lần cast đơn mục tiêu).
            power_bonus = (NGUYET_VU_NU_AOE_BONUS_PERCENT / 100) if aoe_triggered else 0.0

            result = duel.cast_charm(self.bot, actor.id, target_ids, power_bonus_percent=power_bonus)
            if not result["ok"]:
                if result["reason"] == "not_enough_mana":
                    return await ctx.send(
                        f"❌ Không đủ Mana cho **{result.get('skill_name') or skill_data['name']}** "
                        f"(cần `{result['cost']}`, hiện có `{result['mana_now']}`)."
                    )
                return await ctx.send(f"❌ Không thể thi triển **{skill_data['name']}** ({result['reason']}).")

            save_state(self.bot)  # player_charm_state VỪA đổi (apply_charm) — PHẢI persist,
            # khác các trạng thái tạm thời trong 1 trận (Block/Evade/Focus), Mê Hoặc sống
            # xuyên phiên chơi (xem docstring core/personal_skill_duel.py).

            # 🔮 2 embed Kích Hoạt tách riêng (vòng tròn Ma Pháp -> ảnh Skill) — xem
            # docstring _send_moon_activation_embeds(). Embed "🌙 Mê Hoặc" bên dưới là
            # embed thứ 3, KHÔNG còn gộp chung vòng tròn/ảnh skill vào 1 embed như bản cũ.
            await _send_moon_activation_embeds(ctx, actor, skill_data)

            victims_text = ", ".join(f"<@{vid}>" for vid in result["charmed_ids"])
            prof = result["proficiency"]
            prof_note = f" (+{prof['levels_gained']} Cấp!)" if prof["leveled_up"] else ""
            embed2 = discord.Embed(
                title="🌙 Mê Hoặc",
                description=f"{victims_text} đã rơi vào vòng khống chế của {actor.mention}.",
                color=0x6A5ACD,
            )
            embed2.add_field(name="🎚️ Cấp", value=result["tier_display"], inline=True)
            embed2.add_field(name="🔮 Mana", value=f"-{result['mana_cost']} (còn `{result['mana_left']}`)", inline=True)
            embed2.add_field(name="📈 Thông Thạo", value=f"Cấp `{prof['level']}`{prof_note}", inline=True)
            await ctx.send(embed=embed2)

            if aoe_triggered:
                await ctx.send(embed=_build_nguyet_vu_nu_embed(
                    actor, use_count, by_title=is_nguyet_vu_nu(self.bot, actor.id),
                ))

            user_level.add_personal_skill_xp(self.bot, actor.id, "duel_cast")
            await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))
            return

        # -------------------------------------------------------------
        # HỆ THUỶ — hiệu ứng THẬT (tốn Mana, trừ/hồi Sinh Mệnh Tuần thật).
        # -------------------------------------------------------------
        if has_element(skill_data, "water"):
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))
            await _maybe_activate_golem(ctx, self.bot, actor)

            effective_target_id = target.id if target is not None else actor.id
            target_mode = skill_data.get("target_mode", "single")

            # 🎯 Kiểm tra tầm đánh TRƯỚC khi tốn Mana — chỉ áp dụng cho mode THẬT SỰ
            # gây sát thương lên `target` khác mình ("single"/"aoe"), KHÔNG áp cho
            # "self"/"ally"/"team" (không cần đụng tới ai trong tầm đánh cả). Với
            # skill "aoe", sau khi qua được cửa tầm đánh của đúng người đã mention,
            # Cog TỰ gom thêm toàn bộ người khác trong tầm THẬT của Skill (xem
            # field_range_for_skill() bên dưới) quanh actor qua _collect_water_aoe_targets()
            # rồi truyền `target_ids` xuống
            # cast_skill() — module core hoàn toàn không biết gì về bản đồ/tầm đánh
            # (xem docstring core/personal_skill_duel.py::cast_skill()).
            aoe_target_ids: list[int] | None = None
            if combat_skill and target is not None and target_mode in ("single", "aoe") and chan_map is not None:
                target_elsewhere = _elsewhere_map_name(self.bot, chan_map, target.id)
                if target_elsewhere is not None:
                    return await ctx.send(
                        f"❌ {target.mention} hiện không có mặt ở **{chan_map.display_name}** "
                        f"(đang ở **{target_elsewhere}**) — không thể nhắm tới."
                    )
                # 🎯 ĐÃ SỬA BUG (y hệt bug đã sửa ở core/babel_tower.py::player_can_hit_mob()):
                # trước đây LUÔN ép FIELD_ATTACK_RANGE (2 bước) cho MỌI Skill Thuỷ, kể cả
                # Skill tầm xa như "Thủy Ma Pháp, Vương Cấp: Phượng Hoàng Băng" — khiến nó bị
                # bắt đứng sát y hệt !atk tay không. Giờ tra ĐÚNG tầm thật của Skill qua
                # field_range_for_skill() (field "range" trong data/personal_skills.py).
                skill_range = field_range_for_skill(skill_data)
                in_range, distance_text = _check_range(self.bot, chan_map, actor.id, target.id, skill_range)
                if not in_range:
                    return await ctx.send(
                        f"❌ Còn cách **{distance_text}** — chưa đủ gần để thi triển "
                        f"**{skill_data['name']}** (cần ≤{skill_range:g} bước). "
                        f"Dùng `!move` để tiến lại gần."
                    )
                if target_mode == "aoe":
                    aoe_target_ids = _collect_water_aoe_targets(
                        self.bot, chan_map, actor.id, target.id, skill_range,
                    )

            result = duel.cast_skill(
                self.bot, actor.id, effective_target_id, skill_key, in_duel=True,
                target_ids=aoe_target_ids,
            )

            if not result["ok"]:
                reason = result["reason"]
                if reason == "not_enough_mana":
                    return await ctx.send(
                        f"❌ Không đủ Mana cho **{result.get('skill_name') or skill_data['name']}** "
                        f"(cần `{result['cost']}`, hiện có `{result['mana_now']}`)."
                    )
                return await ctx.send(f"❌ Không thể thi triển **{skill_data['name']}** ({reason}).")

            # 🔮 ĐÃ SỬA BUG: nhánh Thuỷ trước đây KHÔNG hề gọi _send_moon_activation_embeds()
            # — chỉ gửi thẳng embed thống kê "header" bên dưới, THIẾU hẳn 2 embed Kích
            # Hoạt (vòng tròn Ma Pháp + ảnh Skill) mà docstring hàm đó (và pattern của
            # Nguyệt Ma Pháp/roleplay khác) đều mô tả là ĐÃ có sẵn cho Hệ Thuỷ — khiến
            # mọi lần /kynang Thuỷ thật chỉ hiện 2 embed (thống kê + kết quả) thay vì đủ
            # 3-4 embed (vòng tròn -> ảnh Skill -> thống kê -> kết quả) như thiết kế.
            await _send_moon_activation_embeds(ctx, actor, skill_data, emoji="🌊")

            header = discord.Embed(
                title=f"🌊 {actor.display_name} thi triển {skill_data['name']}",
                description=f"*{skill_data.get('activation', '')}*",
                color=COLOR_KYNANG,
            )
            header.add_field(name="🎚️ Cấp", value=result["tier_display"], inline=True)
            header.add_field(name="🔮 Mana", value=f"-{result['mana_cost']} (còn `{result['mana_left']}`)", inline=True)
            prof = result["proficiency"]
            prof_note = f" (+{prof['levels_gained']} Cấp!)" if prof["leveled_up"] else ""
            header.add_field(name="📈 Thông Thạo", value=f"Cấp `{prof['level']}`{prof_note}", inline=True)
            await ctx.send(embed=header)
            # 🪜 Thông Thạo Hệ Thuỷ vừa tăng (add_proficiency_exp() đã chạy bên trong
            # cast_skill() ở trên) -> kiểm tra xem có vừa đủ mastery mở khoá bậc kế
            # tiếp của Hệ "water" không (xem khối MỞ KHOÁ TIER THEO THÔNG THẠO).
            await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))

            # ⚠️ ĐÃ SỬA BUG: skill "water" nào có field "dmg_base" (49/49 skill hiện
            # có) đi qua nhánh V2 (_cast_skill_v2()) — result đó KHÔNG hề có khoá
            # "water_subtype" (chỉ nhánh LƯỚI AN TOÀN cũ mới có) — bản trước đọc
            # `result["water_subtype"]` ở đây, tức là MỌI lần /kynang Hệ Thuỷ thật đều
            # crash với KeyError. Giờ đọc "target_mode" (V2) trước, chỉ fallback về
            # "water_subtype" (heal/support -> coi như "self", còn lại -> "single")
            # cho đúng 1 nhánh lưới an toàn cũ.
            resolved_mode = result.get("target_mode")
            if resolved_mode is None:
                legacy_subtype = result.get("water_subtype")
                resolved_mode = "self" if legacy_subtype in ("heal", "support") else "single"
                if legacy_subtype == "heal":
                    embed = discord.Embed(
                        title="💙 Hồi Phục",
                        description=f"{actor.mention} hồi lại **{result['heal_amount']}** Sinh Mệnh Tuần.",
                        color=0x58D68D,
                    )
                    embed.add_field(name="❤️ Sinh Mệnh Tuần", value=f"`{result['hp_before']}` ➜ `{result['hp_after']}`/`{result['target_cap']}`")
                    return await ctx.send(embed=embed)
                if legacy_subtype == "support":
                    embed = discord.Embed(
                        title="🛡️ Hỗ Trợ",
                        description=f"{actor.mention} tự gài **Né Tránh** cho đòn tới kế tiếp.",
                        color=0x58D68D,
                    )
                    return await ctx.send(embed=embed)

            if resolved_mode == "self":
                return await ctx.send(embed=_self_effect_embed(actor, result))

            if resolved_mode == "ally":
                ally_id = result.get("ally_id", effective_target_id)
                ally_member = ctx.guild.get_member(ally_id) if ctx.guild is not None else None
                ally_display = ally_member or target or actor
                return await ctx.send(embed=_ally_effect_embed(actor, ally_display, result))

            if resolved_mode == "team":
                return await ctx.send(embed=_team_effect_embed(actor, result))

            if resolved_mode == "aoe":
                targets_map: dict[int, discord.Member] = {}
                if ctx.guild is not None:
                    for tid in result.get("target_ids", []):
                        member = ctx.guild.get_member(tid)
                        if member is not None:
                            targets_map[tid] = member
                embed = _combat_result_embed_aoe(actor, targets_map, result)
                await ctx.send(embed=embed)
                per_target = result.get("per_target", {})
                for tid, hit in per_target.items():
                    if not hit.get("any_landed"):
                        continue
                    _enter_combat(self.bot, actor.id, tid)
                    member = targets_map.get(tid)
                    ko_reason = f"Bị **{actor.display_name}** hạ gục trong Đấu Ma Pháp (dùng {skill_data['name']})."
                    if await _handle_ko_if_needed(self.bot, ctx.guild, tid, ko_reason, hit.get("hp_before")):
                        mention = member.mention if member is not None else f"<@{tid}>"
                        await ctx.send(f"☠️ {mention} vừa cạn hẳn Sinh Mệnh Tuần — bị đưa ra khỏi Đấu Ma Pháp!")
                        await _record_pvp_win(ctx, self.bot, actor.id, tid)
                return

            # "single" (mặc định) — có target thật, gây sát thương thật; cũng là
            # nhánh LƯỚI AN TOÀN CŨ khi legacy_subtype không phải heal/support.
            embed = _combat_result_embed(self.bot, actor, target, "🌊 Trúng Đích", result)
            await ctx.send(embed=embed)
            _enter_combat(self.bot, actor.id, target.id)
            ko_reason = f"Bị **{actor.display_name}** hạ gục trong Đấu Ma Pháp (dùng {skill_data['name']})."
            if await _handle_ko_if_needed(self.bot, ctx.guild, target.id, ko_reason, result["hp_before"]):
                await ctx.send(f"☠️ {target.mention} vừa cạn hẳn Sinh Mệnh Tuần — bị đưa ra khỏi Đấu Ma Pháp!")
                await _record_pvp_win(ctx, self.bot, actor.id, target.id)
                return
            await _maybe_golem_auto_attack(ctx, self.bot, actor, target)
            return

        # -------------------------------------------------------------
        # HỆ KHÁC water — CHỈ DIỄN (roleplay), KHÔNG tốn Mana/không gây sát thương thật.
        # -------------------------------------------------------------
        # 🔮 ĐỒNG BỘ: MỌI Nguyên Tố (Nguyệt LẪN 14 Nguyên Tố roleplay còn lại — fire,
        # wood, earth, wind, spirit, sacrifice, transformation, lightning, light, dark,
        # holy, sun, fate, space) giờ dùng CHUNG pattern tách embed vòng tròn FULL SIZE
        # -> ảnh Skill FULL SIZE (_send_moon_activation_embeds()), thay vì nhồi vòng
        # tròn dạng thumbnail nhỏ + ảnh Skill chung 1 embed như bản cũ (chỉ riêng
        # Nguyệt/Thuỷ trước đây được hưởng pattern đẹp này). Nguyệt giữ emoji "🌙",
        # 14 Nguyên Tố còn lại dùng "✨" (giữ đúng emoji cũ của nhánh gộp trước đây).
        activation_emoji = "🌙" if has_element(skill_data, "moon") else "✨"
        sent_activation = await _send_moon_activation_embeds(ctx, actor, skill_data, emoji=activation_emoji)
        if not sent_activation:
            # Hệ/Skill này CHƯA cấu hình vòng tròn LẪN ảnh Skill nào (data chưa kịp
            # gắn asset) — vẫn gửi 1 embed TEXT tối thiểu để không mất dòng mô tả Kích
            # Hoạt, khớp đúng hành vi cũ (embed1 luôn được gửi dù thiếu ảnh).
            await ctx.send(embed=discord.Embed(
                title=f"{activation_emoji} {actor.display_name} thi triển {skill_data['name']}",
                description=f"**🔑 Kích Hoạt**\n{skill_data.get('activation', '_(chưa có mô tả)_')}",
                color=COLOR_KYNANG,
            ))

        embed2 = discord.Embed(
            title="💫 Hiệu Ứng",
            description=skill_data.get("effect", "_(chưa có mô tả)_"),
            color=COLOR_KYNANG,
        )
        if combat_skill and target is not None:
            embed2.add_field(
                name="🎯 Trúng Đích",
                value=f"{target.mention} — sát thương **???** *(hệ này chưa có công thức thật, chỉ mô phỏng roleplay)*",
                inline=False,
            )
        await ctx.send(embed=embed2)

        # ⚠️ Skill "Quyến Rũ" (duel.CHARM_SKILL_KEY) KHÔNG còn rơi tới được đây nữa —
        # đã có nhánh THẬT riêng (return sớm) ở phía trên, xử lý đúng Mê Hoặc + Nguyệt
        # Vu Nữ ở đó. Nhánh roleplay này giờ chỉ còn phục vụ 5 Skill "moon" khác (Quả
        # Báo Nguyền, Chiêu Hồn Thuật, Quyến Rũ Cấm Thuật, Hoá Đá Nhãn, Bài Hát Siren)
        # và mọi Nguyên Tố chưa có công thức thật khác — KHÔNG có khối Nguyệt Vu Nữ ở
        # đây nữa (tránh trùng lặp/không bao giờ chạm tới).

        user_level.add_personal_skill_xp(self.bot, actor.id, "roleplay")

        # 🪜 Hệ KHÁC Thuỷ TRƯỚC ĐÂY không hề tăng Thông Thạo (cast_skill() — nơi DUY
        # NHẤT gọi add_proficiency_exp() — chỉ chạy ở nhánh Thuỷ phía trên) -> mở khoá
        # tier theo Thông Thạo (yêu cầu MỚI, áp dụng "mọi nguyên tố") sẽ KHÔNG BAO GIỜ
        # tự nhích lên cho bất kỳ Hệ nào khác nếu không tự cộng EXP ở đây. Dùng ĐÚNG
        # "exp" đã có sẵn (nhưng trước giờ CHƯA từng dùng tới) trong
        # core/personal_skill_duel.py::TIER_CONFIG theo tier CỦA CHÍNH Skill vừa diễn.
        skill_tier = duel.get_skill_tier(skill_data)
        exp_gain = duel.tier_config(skill_tier)["exp"]
        duel.add_proficiency_exp(self.bot, actor.id, skill_key, exp_gain)
        await _announce_new_unlocks(ctx, self.bot, actor.id, skill_data.get("elements"))

    # =================================================================
    # ⚔️ !atk — Đánh Thường tay không, KHÔNG tốn Mana, sát thương thấp (2% trần).
    # =================================================================
    @commands.command(name="atk", help="Đánh Thường tay không (Đấu Ma Pháp) — KHÔNG tốn Mana. Cú pháp: !atk @mục_tiêu (hoặc !atk không kèm gì nếu đang trong Babel Tower, tự đánh mục tiêu đã /babel_target).")
    async def atk(self, ctx: commands.Context, target: discord.Member = None):
        actor = ctx.author

        # 🗼 BABEL TOWER — đang đứng trong 1 BabelRun ở kênh này -> đánh QUÁI thay vì
        # bắt buộc @mention người, dùng mục tiêu đã chọn qua /babel_target. Nhánh này
        # tự return sớm hoàn toàn tách biệt khỏi luồng PvP người-vs-người bên dưới.
        run = _active_babel_run(self.bot, ctx.channel.id)
        if run is not None and actor.id in run.players:
            if duel.consume_stun(self.bot, actor.id):
                return await ctx.send(embed=_stunned_check_embed(actor))
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))
            # 🌵 GAI THƯỜNG (TerrainZone.blocks_attack) — đứng trong vùng gai của Briar
            # Rose thì KHÔNG thể ra đòn (xem mô tả gốc "giảm tốc độ di chuyển lẫn
            # không thể ra đòn"). `player_state` có thể None nếu lỗi dữ liệu vị trí —
            # coi như không bị chặn thay vì crash (an toàn hơn từ chối oan).
            player_state_for_hazard = run.players_field.get(actor.id)
            if player_state_for_hazard is not None and run.chan_map.hazard_blocks_attack_at(
                player_state_for_hazard["x"], player_state_for_hazard["y"], player_state_for_hazard["z"],
            ):
                return await ctx.send(f"❌ {actor.mention} đang vướng gai — không thể ra đòn lúc này, `!move` ra khỏi vùng gai trước.")
            await _apply_dot_ticks(ctx, self.bot, actor.id)

            target_entry = babel_tower.get_player_target_mob(run, actor.id)
            if target_entry is None:
                return await ctx.send("❌ Bạn chưa chọn mục tiêu — dùng `/babel_target` trước.")
            mob_id, mob = target_entry
            if not babel_tower.is_mob_alive(mob):
                return await ctx.send(f"❌ **{mob['name']}** đã gục — chọn mục tiêu khác qua `/babel_target`.")

            # 🏹 Tầm Đánh Thường theo VŨ KHÍ đang cầm — TRƯỚC ĐÂY dùng nhầm mob_can_attack()
            # (tầm của QUÁI, đọc kiểu di chuyển của quái) nên vũ khí người chơi không hề
            # được tính. Giờ dùng player_can_hit_mob() y hệt nhánh /kynang.
            player_state = run.players_field.get(actor.id)
            range_skill = basic_attack_range_skill_data(self.bot, actor.id)
            if player_state is None or (not quang_toc_active(self.bot, actor.id)
                                        and not babel_tower.player_can_hit_mob(range_skill, mob, player_state)):
                range_label = "xa" if range_skill is not None else "gần"
                return await ctx.send(
                    f"❌ Chưa đủ gần **{mob['name']}** để tấn công (tầm **{range_label}**) — dùng "
                    "`!move` để tiến lại gần (xem `/babel_status` để biết khoảng cách)."
                )

            focus_used = duel.consume_focus(self.bot, actor.id)
            base_percent = duel.ATTACK_BASE_PERCENT * (1 + duel.FOCUS_DAMAGE_BONUS if focus_used else 1)
            if focus_used:
                base_percent *= qtt_charged_mult(self.bot, actor.id)   # ⚡ QTT: Đánh Thường tụ lực
            player_level = user_level.get_level(self.bot, actor.id)
            hp_before = mob["hp"]  # chụp TRƯỚC khi đánh — resolve_player_hit_on_mob() trừ thẳng vào mob["hp"].
            hit = babel_tower.resolve_player_hit_on_mob(
                mob, base_percent, player_level,
                bot=self.bot, attacker_id=actor.id, skill_data=None,
            )
            babel_tower.register_player_action(mob, actor.id)
            # 🗡️ Boss real-time — Đánh Thường tay không KHÔNG áp Đóng Băng, chỉ cộng
            # dồn đếm CD Vorpal Blade cho hành động này.
            babel_realtime_boss.register_player_action(self.bot, ctx.channel.id)
            user_level.add_personal_skill_xp(self.bot, actor.id, "babel_attack")  # 🆕 !atk trong Tháp trước đây = 0 XP
            await ctx.send(embed=_babel_hit_embed(
                actor, mob["name"], "⚔️ Đánh Thường", hit, hp_before, mob["max_hp"], focus_used,
            ))

            if not babel_tower.is_mob_alive(mob):
                return  # quái vừa gục -> không phản công nữa, /babel_status sẽ báo dọn sạch tầng nếu hết quái.
            await _apply_babel_mob_counters(ctx, self.bot, run, actor)
            return

        # 🎯 SÂN TẬP (Hội Mạo Hiểm Giả) — không @mention ai, đang đứng ĐÚNG ô "🎯 Bia
        # Tập" -> tự động đánh Ma Nộm Luyện Tập (core/duel_dummy.py) thay vì bắt buộc
        # phải có đối thủ PvP thật. Chỉ kích hoạt khi `target is None`; @mention ai đó
        # dù đang đứng ở Sân Tập vẫn ưu tiên đánh PvP thật như cũ (KHÔNG đổi hành vi
        # nhánh PvP bên dưới).
        if target is None and _in_training_dummy_zone(self.bot, ctx):
            if duel.consume_stun(self.bot, actor.id):
                return await ctx.send(embed=_stunned_check_embed(actor))
            if duel.consume_frozen(self.bot, actor.id):
                return await ctx.send(embed=_frozen_check_embed(actor))
            await _apply_dot_ticks(ctx, self.bot, actor.id)
            hit = dummy.resolve_attack_on_dummy(self.bot, actor.id)
            await ctx.send(embed=_dummy_hit_embed(actor, "⚔️ Đánh Thường", hit))
            _schedule_dummy_regen_notice(self.bot, ctx.channel, actor.id)
            return

        if target is None:
            if _in_training_dummy_thread_wrong_tile(self.bot, ctx):
                return await ctx.send(
                    "❌ Cần chỉ định mục tiêu — hoặc `!move` tới đúng ô **🎯 Bia Tập** ở "
                    "khu này để luyện lên Ma Nộm không cần đối thủ."
                )
            return await ctx.send("❌ Cần chỉ định mục tiêu. Cú pháp: `!atk @mục_tiêu`")
        if target.id == actor.id:
            return await ctx.send("❌ Không thể tự đánh chính mình.")
        if duel.consume_stun(self.bot, actor.id):
            return await ctx.send(embed=_stunned_check_embed(actor))
        if duel.consume_frozen(self.bot, actor.id):
            return await ctx.send(embed=_frozen_check_embed(actor))
        await _apply_dot_ticks(ctx, self.bot, actor.id)
        await _maybe_activate_golem(ctx, self.bot, actor)

        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is not None:
            if not await _require_here(ctx, self.bot, chan_map):
                return
            await _tick_and_announce(ctx, self.bot, chan_map)
            target_elsewhere = _elsewhere_map_name(self.bot, chan_map, target.id)
            if target_elsewhere is not None:
                return await ctx.send(
                    f"❌ {target.mention} hiện không có mặt ở **{chan_map.display_name}** "
                    f"(đang ở **{target_elsewhere}**) — không thể tấn công."
                )
            # 🏹 Tầm Đánh Thường theo VŨ KHÍ đang cầm (Cung/Nỏ/Phi Luân/Quạt Chiến = tầm xa).
            atk_range = field_range_for_basic_attack(self.bot, actor.id)
            if quang_toc_active(self.bot, actor.id):
                in_range, distance_text = True, ""   # ☀️ Quang Tốc Trảm: Đánh Thường tụ lực xoá khoảng cách
            else:
                in_range, distance_text = _check_range(self.bot, chan_map, actor.id, target.id, atk_range)
            if not in_range:
                return await ctx.send(
                    f"❌ Còn cách **{distance_text}** — chưa đủ gần để tấn công "
                    f"(cần ≤{atk_range:g} bước). Dùng `!move` để tiến lại gần."
                )

        result = duel.do_attack(self.bot, actor.id, target.id)
        embed = _combat_result_embed(self.bot, actor, target, "⚔️ Đánh Thường", result)
        await ctx.send(embed=embed)

        _enter_combat(self.bot, actor.id, target.id)
        ko_reason = f"Bị **{actor.display_name}** hạ gục trong Đấu Ma Pháp (Đánh Thường)."
        if await _handle_ko_if_needed(self.bot, ctx.guild, target.id, ko_reason, result["hp_before"]):
            await ctx.send(f"☠️ {target.mention} vừa cạn hẳn Sinh Mệnh Tuần — bị đưa ra khỏi Đấu Ma Pháp!")
            await _record_pvp_win(ctx, self.bot, actor.id, target.id)
            return
        await _maybe_golem_auto_attack(ctx, self.bot, actor, target)

    # =================================================================
    # 🛡️ !thu / 💨 !ne / 🎯 !tap — 3 lệnh phòng thủ/chuẩn bị, tự gài cho đòn tới.
    # =================================================================
    @commands.command(name="thu", help="Thế Thủ (Block) — giảm 50% sát thương đòn tới kế tiếp.")
    async def thu(self, ctx: commands.Context):
        actor = ctx.author
        if duel.consume_stun(self.bot, actor.id):
            return await ctx.send(embed=_stunned_check_embed(actor))
        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is not None:
            if not await _require_here(ctx, self.bot, chan_map):
                return
            await _tick_and_announce(ctx, self.bot, chan_map)
        await _apply_dot_ticks(ctx, self.bot, actor.id)
        duel.do_block(self.bot, actor.id)
        await ctx.send(f"🛡️ {actor.mention} vào thế thủ — đòn tới sẽ giảm 50% sát thương.")

    @commands.command(name="ne", help="Né Tránh (Evade) — 50% cơ hội né sạch đòn tới kế tiếp.")
    async def ne(self, ctx: commands.Context):
        actor = ctx.author
        if duel.consume_stun(self.bot, actor.id):
            return await ctx.send(embed=_stunned_check_embed(actor))
        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is not None:
            if not await _require_here(ctx, self.bot, chan_map):
                return
            await _tick_and_announce(ctx, self.bot, chan_map)
        await _apply_dot_ticks(ctx, self.bot, actor.id)
        duel.do_evade(self.bot, actor.id)
        await ctx.send(f"💨 {actor.mention} chuẩn bị né tránh — 50% cơ hội né sạch đòn tới.")

    @commands.command(name="tap", help="Tụ Lực (Focus) — +50% sát thương cho đòn tấn công kế tiếp của chính bạn.")
    async def tap(self, ctx: commands.Context):
        actor = ctx.author
        if duel.consume_stun(self.bot, actor.id):
            return await ctx.send(embed=_stunned_check_embed(actor))
        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is not None:
            if not await _require_here(ctx, self.bot, chan_map):
                return
            await _tick_and_announce(ctx, self.bot, chan_map)
        await _apply_dot_ticks(ctx, self.bot, actor.id)
        duel.do_focus(self.bot, actor.id)
        await ctx.send(f"🎯 {actor.mention} đang tụ lực — đòn tấn công kế tiếp +50% sát thương.")

    # =================================================================
    # 🗺️ !move — di chuyển trên bản đồ Vị Trí (nếu kênh có map). !vitri — xem vị trí
    # hiện tại, KHÔNG tốn lượt/KHÔNG tick buff (thuần đọc, dùng bất cứ lúc nào).
    # =================================================================
    @commands.command(
        name="move",
        help="Di chuyển trên bản đồ Vị Trí của kênh (nếu có). Cú pháp: !move <bắc/nam/đông/tây> <số_bước>",
    )
    async def move_cmd(self, ctx: commands.Context, huong: str, so_buoc: int):
        actor = ctx.author
        key = huong.strip().lower()
        deltas = {
            "bac": (0, 1), "bắc": (0, 1),
            "nam": (0, -1),
            "dong": (1, 0), "đông": (1, 0),
            "tay": (-1, 0), "tây": (-1, 0),
        }

        # 🗼 BABEL TOWER — đang đứng trong 1 BabelRun ở kênh này -> di chuyển trên
        # `run.chan_map`/`run.players_field` (bản đồ RIÊNG của lượt leo, KHÔNG phải
        # ChannelMap open-world) THAY VÌ nhánh PvP thường bên dưới — bản đồ Babel
        # không có Cổng/Giấy Thông Hành nên bỏ qua hẳn khối gate_at()/map_gates.
        run = _active_babel_run(self.bot, ctx.channel.id)
        # ⚔️ ĐẤU MA PHÁP — đang trong trận Đấu có Vị Trí Chiến Trường (state riêng ở
        # cogs/personal_skill_duel.py) -> giao cho cog đó xử lý. Babel được ưu tiên trước:
        # người đang ở trong BabelRun thì KHÔNG rẽ sang nhánh này.
        if not (run is not None and actor.id in run.players):
            duel_cog = self.bot.get_cog("PersonalSkillDuelCog")
            if duel_cog is not None and duel_cog.in_duel_field(actor.id):
                return await duel_cog.duel_move(ctx, huong, so_buoc)
        if run is not None and actor.id in run.players:
            if key not in deltas:
                return await ctx.send("❌ Hướng không hợp lệ — dùng `bắc`/`nam`/`đông`/`tây`.")
            if so_buoc <= 0:
                return await ctx.send("❌ Số bước phải lớn hơn 0.")
            state = run.players_field.get(actor.id)
            if state is None:
                return await ctx.send("❌ Bạn hiện không có vị trí trong lượt leo này (lỗi dữ liệu — thử `/babel_leave` rồi vào lại).")

            _sync_quang_toc_move(self.bot, actor.id, state)   # ☀️ Quang Tốc Trảm (Tháp Zenith)
            expired = fp.tick_move_buffs(state)
            for skill_key in expired:
                skill_data = PERSONAL_SKILLS.get(skill_key)
                name = skill_data["name"] if skill_data else skill_key
                await ctx.send(f"⌛ {actor.mention} vừa hết hiệu lực **{name}**.")

            # 🥀 Debuff MOV (Entangle — Briar Rose và mọi boss real-time tương lai khai
            # "player_debuffs" tương tự): giảm THẲNG số bước THẬT sự đi được trước khi
            # gọi fp.resolve_move() — không đụng gì tới fp/field_position.py, chỉ nhân
            # hệ số ở lớp Cog này. mov_mult=1.0 (không debuff) -> hành vi CŨ y nguyên.
            mov_mult, _atkspd_mult = babel_realtime_boss.get_player_speed_multipliers(
                self.bot, ctx.channel.id, actor.id,
            )
            so_buoc_thuc = max(1, round(so_buoc * mov_mult)) if mov_mult < 1.0 else so_buoc

            dx, dy = deltas[key]
            result = fp.resolve_move(run.chan_map, state, state["x"] + dx * so_buoc_thuc, state["y"] + dy * so_buoc_thuc)

            # 🌹 GAI RẬM RẠP (TerrainZone.instant_death) — resolve_move() đã tự dừng
            # NGAY tại ô chết (không "nhảy cóc" xuyên qua), field_position.py CHỈ trả
            # flag chứ không đụng HP (xem docstring TerrainZone) — tự xử lý tử vong
            # THẬT ở đây qua babel_tower.apply_terrain_instant_death() rồi
            # babel_realtime_boss.handle_terrain_death() (mirror _handle_target_down()
            # nhưng không có "mob" tấn công). Return NGAY, bỏ qua hẳn phần còn lại của
            # !move (tick_run()/target lookup...) vì actor vừa bị rút khỏi run.
            if result["hit_instant_death"]:
                death_hit = babel_tower.apply_terrain_instant_death(self.bot, actor.id)
                embed = discord.Embed(
                    title="💀 Cành gai đâm xuyên người!",
                    description=(
                        f"{actor.mention} lao thẳng vào **bụi gai rậm rạp** tại "
                        f"{fp.describe_position(state, run.chan_map)} — hàng trăm mũi gai "
                        f"xuyên người cùng lúc, tử vong tại chỗ "
                        f"(`{death_hit['hp_before']}` ➜ `{death_hit['hp_after']}` / `{death_hit['target_cap']}`)."
                    ),
                    color=0x8E1B1B,
                )
                await ctx.send(embed=embed)
                await babel_realtime_boss.handle_terrain_death(
                    self.bot, ctx.channel.id, actor.id, death_hit["hp_before"],
                    cause_label="bụi gai rậm rạp",
                )
                return

            lines = [f"📍 Vị trí mới: {fp.describe_position(state, run.chan_map)}"]
            if mov_mult < 1.0:
                lines.append(f"🥀 Đang dính **Entangle** (-{round((1 - mov_mult) * 100)}% tốc độ) — chỉ đi được {so_buoc_thuc}/{so_buoc} bước yêu cầu.")
            if result["steps_taken"] < so_buoc_thuc:
                if result["blocked_by_deep_water"]:
                    lines.append(f"🌊 Bị chặn lại bởi **Nước Sâu** sau {result['steps_taken']} bước.")
                elif result.get("blocked_by_vine"):
                    lines.append(f"🌿 Bị **dây leo** chặn kín lối sau {result['steps_taken']} bước — tìm đường vòng.")
                else:
                    lines.append(f"🧱 Chỉ đi được {result['steps_taken']}/{so_buoc_thuc} bước (chạm biên bản đồ).")

            # 🌵 GAI THƯỜNG (TerrainZone.damage_percent_per_turn/poison) — dừng ở đâu
            # cuối lượt `!move` thì ăn 1 tick sát thương địa hình ở ĐÚNG ô đó (tức thì,
            # KHÔNG qua Block/Evade/Khiên/Giáp — xem docstring apply_terrain_hazard_damage()).
            # `poison=True` GIỜ nối tiếp qua hệ Thương Tổn DOT thật (core/injury_status.py)
            # thay vì tick rời tạm trước đây: gắn/nâng "poison" (☠️ Ngộ Độc, cùng 1 injury_key
            # dùng chung với Đoản Kiếm tẩm độc — apply_injury() tự nâng severity nếu đã có,
            # KHÔNG cộng dồn 2 tầng độc riêng), bào máu dai dẳng theo GIỜ THẬT kể cả sau khi
            # đã rời khỏi zone, tự tắt khi được chữa ĐÚNG thủ thuật "giai_doc" (đã có sẵn,
            # requires_doctor=False). Severity "moderate" ướm khớp THORN_DAMAGE_PERCENT_PER_TURN
            # cũ (4%) — xem SEVERITY_PROFILE ở data/injury_status.py, đổi ở đây nếu muốn khác.
            hz_percent = run.chan_map.hazard_damage_percent_at(state["x"], state["y"], state["z"])
            hz_poison = run.chan_map.hazard_poison_at(state["x"], state["y"], state["z"])
            if hz_percent > 0:
                hz_hit = babel_tower.apply_terrain_hazard_damage(self.bot, actor.id, hz_percent)
                if hz_poison:
                    injury_status.apply_injury(self.bot, actor.id, "poison", "moderate")
                    injury_line = injury_status.injury_event_line(
                        {"injury_key": "poison", "severity": "moderate"}, actor.mention,
                    )
                    lines.append(
                        f"☠️ Trúng gai — nhận **{hz_hit['damage']}** sát thương tức thì "
                        f"(`{hz_hit['hp_before']}` ➜ `{hz_hit['hp_after']}` / `{hz_hit['target_cap']}`)."
                    )
                    if injury_line:
                        lines.append(f"⚠️ {injury_line}")
                else:
                    lines.append(
                        f"🩸 Đứng trong vùng gai — nhận **{hz_hit['damage']}** sát thương "
                        f"(`{hz_hit['hp_before']}` ➜ `{hz_hit['hp_after']}` / `{hz_hit['target_cap']}`)."
                    )
                if hz_hit["hp_after"] <= 0:
                    embed = discord.Embed(
                        title="🩸 Gục vì gai",
                        description="\n".join(lines),
                        color=0x8E1B1B,
                    )
                    await ctx.send(embed=embed)
                    await babel_realtime_boss.handle_terrain_death(
                        self.bot, ctx.channel.id, actor.id, hz_hit["hp_before"],
                        cause_label="gai độc",
                    )
                    return

            events = babel_tower.tick_run(run)
            # 🗡️ Boss real-time — 1 lần gọi `!move` (bất kể đi được bao nhiêu bước
            # thật, kể cả bị chặn giữa chừng) = ĐÚNG 1 hành động cho đếm CD Vorpal
            # Blade, no-op an toàn nếu kênh này không có encounter real-time nào.
            babel_realtime_boss.register_player_action(self.bot, ctx.channel.id)
            for e in events.get("aggro_events", []):
                if actor.id in e["target_ids"]:
                    lines.append(f"⚠️ **{e['mob_name']}** vừa để ý tới bạn!")
            for e in events.get("advance_events", []):
                if e["target_id"] == actor.id:
                    lines.append(
                        f"🚶 **{e['mob_name']}** tiến {e['steps']} bước về phía bạn "
                        f"(còn cách {e['new_distance']} bước)!"
                    )

            target_entry = babel_tower.get_player_target_mob(run, actor.id)
            if target_entry is not None:
                mob_id, mob = target_entry
                if babel_tower.is_mob_alive(mob):
                    d = fp.distance_3d({"x": mob["x"], "y": mob["y"], "z": mob["z"]}, state)
                    # Tầm với THẬT của người chơi (vũ khí/Skill) — trước đây luôn dùng max(1, 11)
                    # nên báo "trong tầm" cả với người chỉ đánh được ở 1 bước.
                    in_range = "🟢 TRONG TẦM" if d <= wskill.user_attack_reach(self.bot, actor) else ""
                    lines.append(f"🎯 Cách **{mob['name']}** (`{mob_id}`): {round(d, 1)} bước {in_range}".rstrip())

            embed = discord.Embed(
                title=f"🏃 {actor.display_name} di chuyển — {run.chan_map.display_name}",
                description="\n".join(lines),
                color=COLOR_KYNANG,
            )
            await ctx.send(embed=embed)
            return

        # 🏛️ HỘI MẠO HIỂM GIẢ — đang đứng trong 1 Thread khu vực (core/guild_hall.py)
        # -> di chuyển trên bản đồ RIÊNG của hệ đó (bot.guildhall_positions), THAY VÌ
        # nhánh PvP open-world bên dưới (bot.personal_field_positions) — 2 hệ Vị Trí
        # tách biệt hoàn toàn, KHÔNG dùng chung state/gốc spawn. Trước đây đây là 2
        # lệnh riêng !hmh_move/!hmh_vitri (cogs/guild_hall.py) — ĐÃ GỘP vào !move/
        # !vitri chung để không sinh thêm lệnh trùng chức năng.
        #
        # ⚠️ ĐỒNG BỘ — đây là NƠI DUY NHẤT xử lý di chuyển/vị trí trong Hội Mạo Hiểm
        # Giả (cùng nhánh tương ứng trong vitri() bên dưới). cogs/guild_hall.py KHÔNG
        # còn (và KHÔNG được thêm lại) !hmh_move/!hmh_vitri riêng — nếu cogs/guild_hall.py
        # xuất hiện lại 2 lệnh đó nghĩa là ai đó đã lỡ merge nhầm bản cũ, cần gỡ ngay để
        # tránh tái diễn bug "vị trí đúng nhưng !move vẫn từ chối" (2 nguồn xử lý lệch
        # nhau). Sửa hành vi nhánh này thì đây là chỗ SỬA DUY NHẤT — không có bản sao
        # nào khác cần sửa theo.
        gh_map_key = gh.map_key_for_thread(self.bot, ctx.guild.id, ctx.channel.id) if ctx.guild else None
        if gh_map_key is not None:
            if key not in deltas:
                return await ctx.send("❌ Hướng không hợp lệ — dùng `bắc`/`nam`/`đông`/`tây`.")
            if so_buoc <= 0:
                return await ctx.send("❌ Số bước phải lớn hơn 0.")

            gh_state = gh.get_position(self.bot, actor.id)
            if gh_state["map_key"] != gh_map_key:
                return await ctx.send(
                    f"❌ Bạn hiện KHÔNG ở khu vực này (đang ở **{gh.current_map(self.bot, actor.id).display_name}**) — "
                    "dùng `/guildhall_enter` hoặc băng đúng Cổng để tới đây."
                )

            gh_chan_map = CHANNEL_MAPS.get(gh_map_key)
            dx, dy = deltas[key]
            result = fp.resolve_move(
                gh_chan_map, gh_state, gh_state["x"] + dx * so_buoc, gh_state["y"] + dy * so_buoc,
            )

            lines = [f"📍 Vị trí mới: {fp.describe_position(gh_state, gh_chan_map)}"]
            if result["steps_taken"] < so_buoc:
                if result["blocked_by_deep_water"]:
                    lines.append(f"🌊 Bị chặn lại bởi **Nước Sâu** sau {result['steps_taken']} bước.")
                else:
                    lines.append(f"🧱 Chỉ đi được {result['steps_taken']}/{so_buoc} bước (chạm biên bản đồ).")

            final_map = gh_chan_map
            gate = gh_chan_map.gate_at(result["new_x"], result["new_y"], result["new_z"])
            if gate is not None:
                target_map = CHANNEL_MAPS.get(gate.target_map_key)
                final_map = target_map or gh_chan_map

                if gate.target_map_key in GUILD_HALL_AREA_KEYS:
                    # 🏛️ Cổng dẫn SANG 1 khu vực KHÁC VẪN TRONG Hội Mạo Hiểm Giả — giữ
                    # NGUYÊN hành vi cũ: hệ Vị Trí guild_hall.py + Thread tự tạo.
                    gh.apply_gate(self.bot, actor.id, gate)
                    new_thread = await gh.ensure_area_thread(self.bot, ctx.guild, gate.target_map_key)
                    target_name = target_map.display_name if target_map is not None else gate.target_map_key
                    if new_thread is not None:
                        lines.append(f"{gate.label} — bạn vừa băng sang **{target_name}**, tiếp tục ở {new_thread.mention}.")
                    else:
                        lines.append(f"{gate.label} — bạn vừa băng sang **{target_name}** (không tạo được Thread mới, báo Admin).")
                elif target_map is None:
                    lines.append(
                        f"⚠️ Cổng ở đây trỏ tới bản đồ `{gate.target_map_key}` nhưng bản đồ đó "
                        "không tồn tại — báo Admin kiểm tra lại `data/channel_maps.py`."
                    )
                elif not map_gates.has_map_passport(actor, gate.target_map_key, bot=self.bot):
                    gate_label = f"{gate.label} — " if gate.label else ""
                    lines.append(
                        f"🔒 {gate_label}Cổng dẫn tới **{target_map.display_name}** yêu cầu "
                        f"giấy thông hành: **{map_gates.passport_display_line(gate.target_map_key)}** "
                        "— bạn hiện không có, không thể đi qua."
                    )
                    final_map = gh_chan_map
                else:
                    # 🐛 SỬA BUG — Cổng dẫn RA NGOÀI Hội Mạo Hiểm Giả, sang 1 map THẬT đã
                    # ứng với 1 KÊNH DISCORD CÓ SẴN (đăng ký qua /duel_add_channel hoặc
                    # .env FIELD_CHANNEL_*_ID) — KHÔNG phải 1 khu vực Hội Mạo Hiểm Giả.
                    # TRƯỚC ĐÂY nhánh này gọi thẳng gh.ensure_area_thread() cho MỌI Cổng
                    # không phân biệt, khiến bot TỰ TẠO 1 Thread MỚI trùng tên map dù map
                    # đó vốn dĩ ĐÃ LÀ 1 kênh thật (VD "🏘️ Ngôi Làng Ven Vách Đá" — báo cáo
                    # bug gốc). Route đúng qua hệ Vị Trí open-world
                    # (bot.personal_field_positions), mirror Y HỆT cách nhánh field-map
                    # thường xử lý Cổng ở khối `else` phía dưới (fp.apply_gate_teleport()
                    # + _primary_channel_id_for_map()), KHÔNG tái tạo logic khác.
                    positions = _field_positions(self.bot)
                    out_state = positions.get(actor.id)
                    if out_state is None:
                        out_state = fp.new_field_state(target_map.spawn_a)
                        positions[actor.id] = out_state
                    fp.apply_gate_teleport(out_state, gate)

                    target_channel_id = _primary_channel_id_for_map(self.bot, ctx.guild, gate.target_map_key)
                    channel_ref = (
                        f"<#{target_channel_id}>" if target_channel_id
                        else f"kênh của **{target_map.display_name}** (Admin CHƯA cấu hình FIELD_CHANNEL_ID)"
                    )
                    gate_label = f"{gate.label} — " if gate.label else ""
                    lines.append(
                        f"{gate_label}Bạn vừa rời Hội Mạo Hiểm Giả, băng sang **{target_map.display_name}**!\n"
                        f"📍 Vị trí bên đó: {fp.describe_position(out_state, target_map)}\n"
                        f"➡️ Tiếp tục di chuyển/hành động tại {channel_ref} — vị trí của bạn đã "
                        "được lưu sẵn ở đó."
                    )
                    if target_channel_id and target_channel_id != ctx.channel.id:
                        await _announce_gate_arrival(
                            self.bot, ctx.guild, actor, target_channel_id, target_map, out_state, gate,
                        )

            embed = discord.Embed(
                title=f"🏃 {actor.display_name} di chuyển — {gh_chan_map.display_name}",
                description="\n".join(lines),
                color=COLOR_KYNANG,
            )
            map_file, map_url = _guildhall_map_file_and_url(ctx.guild, self.bot, final_map)
            embed.set_image(url=map_url)
            await ctx.send(embed=embed, file=map_file)
            return

        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is None:
            return await ctx.send("❌ Kênh này chưa có bản đồ Vị Trí — không cần `!move` ở đây.")

        if duel.consume_prison_turn(self.bot, ctx.author.id):
            return await ctx.send(
                f"⛓️ {ctx.author.mention} đang bị **Giam Cầm** — chưa thể `!move` lượt này!"
            )

        if key not in deltas:
            return await ctx.send("❌ Hướng không hợp lệ — dùng `bắc`/`nam`/`đông`/`tây`.")
        if so_buoc <= 0:
            return await ctx.send("❌ Số bước phải lớn hơn 0.")
        if not await _require_here(ctx, self.bot, chan_map):
            return

        state = await _tick_and_announce(ctx, self.bot, chan_map)
        dx, dy = deltas[key]
        result = fp.resolve_move(chan_map, state, state["x"] + dx * so_buoc, state["y"] + dy * so_buoc)

        # 📍 Dòng vị trí + cảnh báo bị chặn LUÔN tính theo map HIỆN TẠI (chan_map) TRƯỚC
        # khi kiểm tra cổng — nếu bước cuối cùng rơi đúng ô Cổng, state sẽ bị
        # apply_gate_teleport() đổi sang map khác ngay bên dưới, nên phải build xong 2
        # dòng này trước để không lỡ mô tả nhầm map.
        lines = [f"📍 Vị trí mới: {fp.describe_position(state, chan_map)}"]
        if result["steps_taken"] < so_buoc:
            if result["blocked_by_deep_water"]:
                lines.append(
                    f"🌊 Bị chặn lại bởi **Nước Sâu** sau {result['steps_taken']} bước "
                    "— cần Kỹ Năng di chuyển phù hợp để băng qua."
                )
            else:
                lines.append(f"🧱 Chỉ đi được {result['steps_taken']}/{so_buoc} bước (chạm biên bản đồ).")

        # 🚪 CỔNG — bước dừng cuối cùng (sau khi đã kiểm tra chặn Nước Sâu/biên bản đồ ở
        # trên) rơi đúng ô Cổng -> dịch chuyển thẳng sang map khác. Đặt SAU 2 dòng trên
        # để không mô tả nhầm map cũ/mới lẫn lộn (xem comment trên).
        final_map = chan_map  # map dùng để vẽ ẢNH cuối embed — đổi thành target_map bên
                                # dưới nếu có qua Cổng (ảnh phải khớp map người chơi THẬT
                                # SỰ đang đứng sau khi lệnh xử lý xong).
        gate = chan_map.gate_at(result["new_x"], result["new_y"], result["new_z"])
        if gate is not None:
            target_map = CHANNEL_MAPS.get(gate.target_map_key)
            if target_map is None:
                # Dữ liệu cấu hình sai (target_map_key gõ nhầm/map đã xoá) — KHÔNG dịch
                # chuyển, chỉ báo lỗi rõ ràng thay vì crash lệnh của người chơi.
                lines.append(
                    f"⚠️ Cổng ở đây trỏ tới bản đồ `{gate.target_map_key}` nhưng bản đồ đó "
                    "không tồn tại — báo Admin kiểm tra lại `data/channel_maps.py`."
                )
            elif not map_gates.has_map_passport(ctx.author, gate.target_map_key, bot=self.bot):
                # 🔒 "Giấy Thông Hành" (core/map_gates.py) — thiếu ĐỦ role passport cho
                # map đích -> CHẶN LẠI ngay tại cổng, KHÔNG dịch chuyển. `state`/
                # `final_map` GIỮ NGUYÊN map hiện tại (đã đứng đúng ô ngay trước cổng,
                # không mất bước đi vừa gõ, không "kẹt" gì cả — chỉ riêng cổng này không
                # mở với họ; mọi Cổng khác nối 2 map KHÔNG bị giới hạn hoàn toàn không bị
                # ảnh hưởng, xem docstring data/channel_maps.py::MAP_GATE_REQUIRED_ROLES).
                gate_label = f"{gate.label} — " if gate.label else ""
                lines.append(
                    f"🔒 {gate_label}Cổng dẫn tới **{target_map.display_name}** yêu cầu "
                    f"giấy thông hành: **{map_gates.passport_display_line(gate.target_map_key)}** "
                    "— bạn hiện không có, không thể đi qua."
                )
            elif gate.target_map_key in GUILD_HALL_AREA_KEYS:
                # 🏛️ Cổng dẫn TỪ hệ Vị Trí CŨ (bot.personal_field_positions, nhánh
                # `else` bên dưới) SANG 1 khu vực Hội Mạo Hiểm Giả (Thread tự động,
                # core/guild_hall.py) — 2 hệ Vị Trí TÁCH BIỆT hoàn toàn (state khác
                # nhau, xem docstring guild_hall.py), nên KHÔNG được dùng
                # fp.apply_gate_teleport(state, gate) (ghi nhầm vào state hệ cũ, vị trí
                # Hội Mạo Hiểm Giả sẽ KHÔNG được lưu đúng) lẫn _primary_channel_id_for_map()
                # (chỉ biết tra pool !duel_add_channel + .env FIELD_CHANNEL_IDS, KHÔNG
                # biết gì về Thread tự tạo của guild_hall.py — đây là NGUYÊN NHÂN THẬT
                # của lỗi "(Admin CHƯA cấu hình FIELD_CHANNEL_ID)" khi băng cổng từ
                # ngoài vào Hội Mạo Hiểm Giả). Thay vào đó gọi ĐÚNG gh.apply_gate() +
                # gh.ensure_area_thread() — GIỐNG HỆT nhánh gh_map_key ở trên, chỉ khác
                # điểm xuất phát là từ NGOÀI hệ Hội Mạo Hiểm Giả thay vì từ 1 Thread khác.
                gh.apply_gate(self.bot, ctx.author.id, gate)
                final_map = target_map
                new_thread = await gh.ensure_area_thread(self.bot, ctx.guild, gate.target_map_key)
                gh_state = gh.get_position(self.bot, ctx.author.id)
                gate_label = f"{gate.label} — " if gate.label else ""
                if new_thread is not None:
                    lines.append(
                        f"{gate_label}Bạn vừa băng sang **{target_map.display_name}**!\n"
                        f"📍 Vị trí bên đó: {fp.describe_position(gh_state, target_map)}\n"
                        f"➡️ Tiếp tục di chuyển/hành động tại {new_thread.mention} — vị trí của bạn "
                        "đã được lưu sẵn ở đó."
                    )
                else:
                    lines.append(
                        f"{gate_label}Bạn vừa băng sang **{target_map.display_name}** "
                        "(không tạo được Thread mới — kiểm tra `/guildhall_setup` đã chạy "
                        "chưa, hoặc bot có đủ quyền tạo Thread ở kênh cha không)."
                    )
            else:
                fp.apply_gate_teleport(state, gate)
                final_map = target_map
                target_channel_id = _primary_channel_id_for_map(self.bot, ctx.guild, gate.target_map_key)
                channel_ref = (
                    f"<#{target_channel_id}>" if target_channel_id
                    else f"kênh của **{target_map.display_name}** (Admin CHƯA cấu hình FIELD_CHANNEL_ID)"
                )
                gate_label = f"{gate.label} — " if gate.label else ""
                lines.append(
                    f"{gate_label}Bạn vừa băng sang **{target_map.display_name}**!\n"
                    f"📍 Vị trí bên đó: {fp.describe_position(state, target_map)}\n"
                    f"➡️ Tiếp tục di chuyển/hành động tại {channel_ref} — vị trí của bạn đã "
                    "được lưu sẵn ở đó."
                )
                # 📣 (MỚI) Tự động gửi 1 embed + mention THẬT SANG ĐÚNG kênh đích — trước
                # bản này, kênh mới KHÔNG hề hiện gì tự động, người chơi phải tự bấm qua
                # đọc dòng text ở trên rồi tự gõ !vitri mới thấy. Bỏ qua nếu Cổng trỏ
                # VỀ CHÍNH kênh hiện tại (target_channel_id == ctx.channel.id — hiếm,
                # nhưng tránh gửi trùng lặp ngay sau embed sắp gửi bên dưới ở kênh này).
                if target_channel_id and target_channel_id != ctx.channel.id:
                    await _announce_gate_arrival(
                        self.bot, ctx.guild, ctx.author, target_channel_id, target_map, state, gate,
                    )

        embed = discord.Embed(
            title=f"🏃 {ctx.author.display_name} di chuyển — {chan_map.display_name}",
            description="\n".join(lines),
            color=COLOR_KYNANG,
        )
        # 📡 Định vị từng người trên bản đồ + dấu "trong tầm" — bỏ qua nếu vừa băng Cổng
        # sang map khác (state đã đổi map, danh sách người ở map cũ không còn liên quan).
        if final_map is chan_map:
            range_text = _range_status_text(ctx.guild, self.bot, chan_map, ctx.author, state)
            if range_text:
                embed.add_field(name="📡 Định vị", value=range_text, inline=False)
        map_file, map_url = _map_file_and_url(ctx.guild, self.bot, final_map)
        embed.set_image(url=map_url)
        footer_note = _combined_footer_note(final_map)
        if footer_note:
            embed.set_footer(text=footer_note)
        await ctx.send(embed=embed, file=map_file)

    @commands.command(name="vitri", help="Xem vị trí hiện tại của bạn trên bản đồ kênh (nếu có) — không tốn lượt.")
    async def vitri(self, ctx: commands.Context):
        # 🏛️ HỘI MẠO HIỂM GIẢ — xem docstring nhánh tương ứng ở move_cmd() phía trên,
        # cùng lý do gộp (trước đây là !hmh_vitri riêng ở cogs/guild_hall.py) — CÙNG
        # ghi chú ĐỒNG BỘ: đây là nơi DUY NHẤT, KHÔNG tái tạo !hmh_vitri ở guild_hall.py.
        gh_map_key = gh.map_key_for_thread(self.bot, ctx.guild.id, ctx.channel.id) if ctx.guild else None
        if gh_map_key is not None:
            gh_state = gh.get_position(self.bot, ctx.author.id)
            if gh_state["map_key"] != gh_map_key:
                return await ctx.send(
                    f"❌ Bạn hiện KHÔNG ở khu vực này (đang ở **{gh.current_map(self.bot, ctx.author.id).display_name}**) — "
                    "dùng `/guildhall_enter` hoặc băng đúng Cổng để tới đây."
                )
            gh_chan_map = CHANNEL_MAPS.get(gh_map_key)
            embed = discord.Embed(
                title=f"📍 {ctx.author.display_name} — {gh_chan_map.display_name}",
                description=fp.describe_position(gh_state, gh_chan_map),
                color=COLOR_KYNANG,
            )
            map_file, map_url = _guildhall_map_file_and_url(ctx.guild, self.bot, gh_chan_map)
            embed.set_image(url=map_url)
            await ctx.send(embed=embed, file=map_file)
            return

        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is None:
            return await ctx.send("❌ Kênh này chưa có bản đồ Vị Trí.")
        if not await _require_here(ctx, self.bot, chan_map):
            return
        state = get_field_state(self.bot, chan_map, ctx.author.id)
        buffs = state.get("move_buffs", {})
        embed = discord.Embed(
            title=f"📍 {ctx.author.display_name} — {chan_map.display_name}",
            description=fp.describe_position(state, chan_map),
            color=COLOR_KYNANG,
        )
        if buffs:
            lines = []
            for skill_key, turns_left in buffs.items():
                skill_data = PERSONAL_SKILLS.get(skill_key)
                name = skill_data["name"] if skill_data else skill_key
                lines.append(f"🧭 **{name}** — còn {turns_left} lượt")
            embed.add_field(name="Buff Di Chuyển", value="\n".join(lines), inline=False)
        range_text = _range_status_text(ctx.guild, self.bot, chan_map, ctx.author, state)
        if range_text:
            embed.add_field(name="📡 Định vị", value=range_text, inline=False)
        map_file, map_url = _map_file_and_url(ctx.guild, self.bot, chan_map)
        embed.set_image(url=map_url)
        footer_note = _combined_footer_note(chan_map)
        if footer_note:
            embed.set_footer(text=footer_note)
        await ctx.send(embed=embed, file=map_file)

    # =================================================================
    # 🎯 !bia_tap — xem trạng thái Ma Nộm Luyện Tập CỦA CHÍNH MÌNH, dùng được BẤT CỨ
    # đâu (không cần đứng đúng ô — chỉ !atk/!kynang không @mention ai mới cần vị trí,
    # xem lệnh nào cần đứng đúng ô ở _in_training_dummy_zone()). Lệnh prefix thuần
    # (không hybrid) — chỉ là tiện ích xem nhanh, không đáng 1 slash slot.
    # =================================================================
    @commands.command(
        name="bia_tap",
        help="Xem trạng thái Ma Nộm Luyện Tập (HP hiện tại) — luyện qua !atk/!kynang khi đứng đúng ô 🎯 Bia Tập ở Sân Tập.",
    )
    async def bia_tap(self, ctx: commands.Context):
        status = dummy.get_dummy_status(self.bot, ctx.author.id)
        bar_len = 10
        filled = round((status["hp"] / status["max_hp"]) * bar_len) if status["max_hp"] else 0
        bar = "🟩" * filled + "⬛" * (bar_len - filled)
        lines = [f"{bar} `{status['hp']}/{status['max_hp']}`"]
        if status["seconds_left"] is not None:
            lines.append(f"⏳ Tự hồi ĐẦY sau **{round(status['seconds_left'], 1)}s** nếu không ăn thêm đòn nào.")
        elif status["hp"] >= status["max_hp"]:
            lines.append("✅ Đang ĐẦY máu, sẵn sàng để luyện.")
        embed = discord.Embed(
            title="🎯 Ma Nộm Luyện Tập",
            description="\n".join(lines),
            color=COLOR_KYNANG,
        )
        embed.set_footer(text="Đứng đúng ô 🎯 Bia Tập (Sân Tập, Hội Mạo Hiểm Giả) rồi !atk/!kynang không @mention ai để luyện.")
        await ctx.send(embed=embed)

    # =================================================================
    # 🛠️ !field_reset — [Admin] Gỡ field_state (bot.personal_field_positions) của 1
    # người bị "CỐ ĐỊNH" sai map — dùng để giải cứu người chơi dính bug cũ (trước bản
    # vá !move băng cổng từ ngoài vào Hội Mạo Hiểm Giả bị ghi NHẦM channel_key vào
    # personal_field_positions thay vì bot.guildhall_positions, khiến _require_here()
    # khoá cứng họ ở 1 map KHÔNG có kênh/Thread thật để quay về — xem WrongMapError).
    # Gỡ xong, get_field_state() sẽ TỰ SPAWN MỚI họ ở map đúng ngay lần !move/!vitri kế
    # tiếp tại 1 kênh hệ Vị Trí cũ hợp lệ — KHÔNG đụng gì tới bot.guildhall_positions
    # (2 hệ TÁCH BIỆT hoàn toàn, xem docstring core/guild_hall.py).
    # =================================================================
    @commands.command(
        name="field_reset",
        help="[Admin] Gỡ vị trí (Vị Trí 3D hệ cũ) đang CỐ ĐỊNH sai của 1 người — họ sẽ tự spawn lại map mới ở lần !move/!vitri kế tiếp.",
    )
    @commands.has_permissions(administrator=True)
    async def field_reset(self, ctx: commands.Context, member: discord.Member):
        positions = _field_positions(self.bot)
        old_state = positions.pop(member.id, None)
        if old_state is None:
            await ctx.send(f"ℹ️ {member.mention} hiện KHÔNG có Vị Trí 3D (hệ cũ) nào được lưu — không có gì để gỡ.")
            return

        save_state(self.bot)
        old_map_key = old_state.get("channel_key")
        old_map = CHANNEL_MAPS.get(old_map_key)
        old_map_name = old_map.display_name if old_map is not None else (old_map_key or "?")
        await ctx.send(
            f"✅ Đã gỡ Vị Trí 3D (hệ cũ) của {member.mention} — trước đó đang CỐ ĐỊNH ở **{old_map_name}**.\n"
            "Họ sẽ tự được spawn lại (điểm xuất phát mặc định) ngay lần `!move`/`!vitri` kế tiếp, "
            "TẠI ĐÚNG kênh họ gõ lệnh."
        )

    @field_reset.error
    async def _field_reset_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** (quyền Discord Administrator) mới dùng được lệnh này.")
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.")
            return
        raise error

    # =================================================================
    # 🔮 !cham_qua_cau — Khối Cầu Pha Lê Thẩm Định, 1 LẦN DUY NHẤT/người, chỉ dùng
    # được ở 4 kênh Sảnh Thẩm Định (xem INITIATION_HALL_KEYS ở trên).
    # =================================================================
    @commands.command(
        name="cham_qua_cau",
        help="[Sảnh Thẩm Định] Chạm vào Khối Cầu Pha Lê để Vận Mệnh chọn Nguyên Tố Ma Pháp khởi đầu — CHỈ dùng được 1 LẦN.",
    )
    async def cham_qua_cau(self, ctx: commands.Context):
        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is None or chan_map.map_key not in INITIATION_HALL_KEYS:
            return await ctx.send(
                "❌ Khối Cầu Pha Lê Thẩm Định chỉ đặt ở 🌲 Rừng Phù Thủy, 🏰 Lâu Đài "
                "Hoàng Gia, 🗼 Tháp Đôi, hoặc ⛪ Thánh Đường — kênh này không có."
            )

        # 📍 Đúng kênh vẫn CHƯA đủ — phải đứng THẬT trong vùng 🔮 Sảnh Thẩm Định (zone
        # data/channel_maps.py đặt sẵn cho đúng 4 kênh này), KHÔNG phải cứ vào kênh là
        # chạm được từ bất kỳ góc bản đồ nào. Dùng !vitri để xem có đang trong vùng
        # chưa, !move để di chuyển tới.
        if not await _require_here(ctx, self.bot, chan_map):
            return
        state = get_field_state(self.bot, chan_map, ctx.author.id)
        if not chan_map.is_in_labeled_zone(state["x"], state["y"], state.get("z", 0), fp.INITIATION_HALL_ZONE_LABEL):
            return await ctx.send(
                f"❌ Khối Cầu Pha Lê đặt trong khu vực **{fp.INITIATION_HALL_ZONE_LABEL}** của "
                f"**{chan_map.display_name}** — bạn chưa đứng trong đó. Dùng `!vitri` để xem vị "
                "trí hiện tại, `!move` để di chuyển tới."
            )

        awakened = _awakened_elements(self.bot)
        if ctx.author.id in awakened:
            existing = sorted(awakened[ctx.author.id])
            names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in existing)
            return await ctx.send(
                f"🔮 Vận Mệnh Ma Pháp của {ctx.author.mention} đã được định đoạt từ "
                f"trước, KHÔNG thể chạm lần 2: {names}."
            )

        drawn = _draw_fated_elements()
        # 🔧 Từ bản này: cấp Skill + build embed dùng CHUNG 2 helper với
        # !cham_qua_cau_a (_grant_awakened_elements()/_build_awakening_embed(),
        # xem docstring 2 hàm đó) — hành vi/hình thức GIỮ NGUYÊN Y HỆT bản trước,
        # chỉ gom logic về 1 chỗ để không lệch với bản Admin ép kết quả.
        total_skills_granted = _grant_awakened_elements(self.bot, ctx.author.id, drawn)
        save_state(self.bot)
        embed = _build_awakening_embed(ctx.author, drawn, total_skills_granted)
        await ctx.send(embed=embed)

    # =================================================================
    # 🎛️ !cham_qua_cau_a — [Owner/Admin] ép kết quả Thẩm Định theo Ý ĐỊNH (ĐÚNG số
    # lượng nguyên tố CHO TỪNG rarity), thay vì thuần random như !cham_qua_cau gốc. Xem
    # khối docstring "🎛️ !cham_qua_cau_a" phía trên _draw_fated_elements_matching_exact()
    # để biết đầy đủ cơ chế lặp + giới hạn (KHÔNG ép được danh sách nguyên tố cụ thể).
    # =================================================================
    @commands.command(
        name="cham_qua_cau_a",
        help=(
            "[Owner/Admin] Ép kết quả Khối Cầu Pha Lê Thẩm Định theo ý muốn — ép ĐÚNG số "
            "lượng nguyên tố CHO TỪNG Rarity (common/legendary/mythical/godtier), cú pháp "
            "`rarity:n` cách nhau bằng dấu phẩy KHÔNG khoảng trắng, VD `legendary:2,mythical:1` "
            "= ĐÚNG 2 Legendary + ĐÚNG 1 Mythical, KHÔNG rarity nào khác được xuất hiện. "
            "Common KHÔNG liệt kê = không ép số lượng cụ thể (vẫn LUÔN có ít nhất 1 theo "
            "đúng Bước 1 gốc của Khối Cầu) — muốn ép ĐÚNG số Common thì thêm `common:n` vào "
            "chuỗi như mọi rarity khác. KHÔNG ép được nguyên tố cụ thể nào trong 1 rarity. "
            "Chỉ dùng được cho người CHƯA từng thẩm định. "
            "Cú pháp: !cham_qua_cau_a <tổng_số_lượng> <rarity:n[,rarity:n...]> [@người] "
            "(<tổng_số_lượng> PHẢI khớp đúng tổng, dùng để double-check — bỏ trống @người "
            "= ép cho chính Admin)."
        ),
    )
    async def cham_qua_cau_a(self, ctx: commands.Context, so_luong: int, rarity: str,
                                   user: discord.Member = None):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        target = user or ctx.author

        raw_parts = [p.strip().lower() for p in rarity.split(",") if p.strip()]
        if not raw_parts:
            valid = ", ".join(f"`{k}`" for k in ("common", "legendary", "mythical", "godtier"))
            return await ctx.send(
                f"❌ Thiếu rarity — cú pháp `rarity:n`, chọn 1 hoặc nhiều trong: {valid} "
                "(cách nhau bằng dấu phẩy KHÔNG khoảng trắng, VD `legendary:2,mythical:1`)."
            )

        require_exact: dict[str, int] = {}
        invalid_parts: list[str] = []
        conflict_parts: list[str] = []
        for part in raw_parts:
            key_part, sep, count_part = part.partition(":")
            key = RARITY_ALIASES.get(key_part.strip())
            count_part = count_part.strip()
            if not sep or key is None or not count_part.isdigit() or int(count_part) <= 0:
                invalid_parts.append(part)
                continue
            n = int(count_part)
            if key in require_exact and require_exact[key] != n:
                conflict_parts.append(key)
                continue
            require_exact[key] = n

        if invalid_parts:
            valid = ", ".join(f"`{k}`" for k in ("common", "legendary", "mythical", "godtier"))
            bad = ", ".join(f"`{p}`" for p in invalid_parts)
            return await ctx.send(
                f"❌ Phần {bad} không hợp lệ — mỗi rarity PHẢI kèm số lượng nguyên dương "
                f"theo dạng `rarity:n` (VD `legendary:2`), rarity là 1 trong: {valid} "
                "(gõ tắt 1 chữ cũng được: `c`/`l`/`m`/`g`)."
            )
        if conflict_parts:
            bad = ", ".join(f"`{k}`" for k in conflict_parts)
            return await ctx.send(
                f"❌ Rarity {bad} bị gõ lặp lại với 2 số lượng khác nhau trong chuỗi — "
                "mỗi rarity chỉ gõ ĐÚNG 1 LẦN."
            )

        achievable = _achievable_count_range_exact(require_exact)
        if achievable is None:
            lines = [
                f"`{k}:{n}` (nhóm chỉ có tối đa **{_rarity_group_size(k)}** nguyên tố thật)"
                for k, n in require_exact.items() if n > _rarity_group_size(k)
            ]
            return await ctx.send(
                "❌ Không thể ép được — vượt quá số nguyên tố THẬT có trong nhóm: "
                + "; ".join(lines)
            )

        min_count, max_count = achievable
        if not (min_count <= so_luong <= max_count):
            names = ", ".join(f"{k}:{n}" for k, n in require_exact.items())
            range_text = f"đúng `{min_count}`" if min_count == max_count else f"trong khoảng `{min_count}`-`{max_count}`"
            return await ctx.send(
                f"❌ Với rarity đã ép ĐÚNG số lượng ({names}), tổng nguyên tố CHỈ CÓ THỂ "
                f"{range_text} (theo đúng mô hình xác suất 2 bước của Khối Cầu) — "
                f"`{so_luong}` là tổ hợp không thể đạt được."
            )

        # 📍 Đúng kênh + đúng vùng 🔮 Sảnh Thẩm Định — kiểm tra vị trí của CHÍNH Admin
        # (người đang gõ lệnh), KHÔNG phải vị trí của `target` — Admin đứng tại quả cầu
        # để "thực hiện nghi lễ hộ", target (nếu là người khác) không cần đứng đó.
        chan_map = resolve_channel_map(ctx.channel, bot=self.bot)
        if chan_map is None or chan_map.map_key not in INITIATION_HALL_KEYS:
            return await ctx.send(
                "❌ Khối Cầu Pha Lê Thẩm Định chỉ đặt ở 🌲 Rừng Phù Thủy, 🏰 Lâu Đài "
                "Hoàng Gia, 🗼 Tháp Đôi, hoặc ⛪ Thánh Đường — kênh này không có."
            )
        if not await _require_here(ctx, self.bot, chan_map):
            return
        state = get_field_state(self.bot, chan_map, ctx.author.id)
        if not chan_map.is_in_labeled_zone(state["x"], state["y"], state.get("z", 0), fp.INITIATION_HALL_ZONE_LABEL):
            return await ctx.send(
                f"❌ Khối Cầu Pha Lê đặt trong khu vực **{fp.INITIATION_HALL_ZONE_LABEL}** của "
                f"**{chan_map.display_name}** — bạn (Admin) chưa đứng trong đó. Dùng `!vitri` để "
                "xem vị trí hiện tại, `!move` để di chuyển tới."
            )

        awakened = _awakened_elements(self.bot)
        if target.id in awakened:
            existing = sorted(awakened[target.id])
            names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in existing)
            return await ctx.send(
                f"🔮 Vận Mệnh Ma Pháp của {target.mention} đã được định đoạt từ trước, "
                f"lệnh này KHÔNG ghi đè: {names}. Dùng `!kynang_reset {target.mention}` "
                "trước nếu thật sự muốn thẩm định lại."
            )

        # 🔢 Ước tính TRƯỚC xác suất/ETA (tính toán học chính xác, không phải đoán) —
        # báo cho Admin biết tổ hợp họ chọn hiếm cỡ nào TRƯỚC khi vòng lặp có thể chạy
        # thật sự lâu (vòng lặp KHÔNG còn bất kỳ giới hạn thời gian/số lượt nào, chỉ
        # dừng khi trúng, Admin chủ động huỷ, hoặc lớp an toàn RAM kích hoạt) — tránh
        # cảm giác bot bị treo khi không thấy phản hồi gì trong lúc chờ.
        def _eta_text_for(prob: float) -> str:
            if prob <= 0:
                return "cực kỳ hiếm (gần như không thể xảy ra theo mô hình xác suất thật)"
            eta_attempts = round(1 / prob)
            draws_per_second = ESTIMATED_DRAWS_PER_SECOND_NUMPY if HAS_NUMPY else ESTIMATED_DRAWS_PER_SECOND
            eta_seconds = eta_attempts / draws_per_second
            speed_note = f" (đang quét NHANH qua numpy, {NUMPY_SCAN_WORKERS} luồng song song)" if HAS_NUMPY else ""
            return (
                f"~1 phần {eta_attempts:,} mỗi lượt roll thật — ước tính có thể mất tới "
                f"**~{eta_seconds / 60:.1f} phút** thực tế nếu may mắn đúng lúc trung bình{speed_note}"
            )

        combo_prob = _estimate_combo_probability(require_exact)
        eta_text = _eta_text_for(combo_prob)
        checkpoint_min = round(CHECKPOINT_INTERVAL_SECONDS / 60, 1)
        status_msg = await ctx.send(
            f"🔮 Đang thử vận may cho tổ hợp {_combo_label(require_exact, so_luong)} — xác "
            f"suất {eta_text}. ⚠️ Vòng lặp KHÔNG giới hạn số lượt LẪN KHÔNG giới hạn thời "
            f"gian — nếu bạn không chủ động bấm 🛑 Huỷ, nó có thể chạy thật sự nhiều ngày. "
            f"Cứ mỗi **{checkpoint_min} phút** chưa trúng, bot sẽ dừng lại hỏi bạn muốn đổi "
            "sang tổ hợp dễ hơn, tiếp tục thử, hay huỷ hẳn."
        )

        async def _report_progress(attempt: int, elapsed_seconds: float) -> None:
            try:
                await status_msg.edit(
                    content=(
                        f"🔮 Đang thử vận may cho tổ hợp {_combo_label(require_exact, so_luong)} "
                        f"— đã thử **{attempt:,}** lần (**{round(elapsed_seconds)}s** trôi qua), "
                        "vẫn đang tiếp tục..."
                    )
                )
            except discord.HTTPException:
                pass

        # 🚩 "VẠCH" — gọi mỗi CHECKPOINT_INTERVAL_SECONDS giây thật vẫn chưa trúng, hiện
        # UI 2 nút cho Admin, CHỜ tới khi bấm hoặc hết CHECKPOINT_DECISION_TIMEOUT giây.
        async def _ask_checkpoint(attempt: int, elapsed: float, cur_require: dict, cur_target: int) -> dict:
            suggestion = _suggest_relaxed_combo(cur_require)
            suggestion_line = (
                f"👉 Gợi ý dễ đạt hơn: {_combo_label(suggestion[0], suggestion[1])} "
                f"(xác suất mới {_eta_text_for(suggestion[2])})"
                if suggestion is not None
                else "👉 Không tìm được phương án nới lỏng nào tốt hơn tổ hợp hiện tại."
            )
            view = CheckpointDecisionView(ctx.author, suggestion)
            try:
                await status_msg.edit(
                    content=(
                        f"⏸️ Đã **{round(elapsed)}s** ({attempt:,} lượt thử) vẫn chưa ra tổ hợp "
                        f"{_combo_label(cur_require, cur_target)}.\n{suggestion_line}\n"
                        f"Bấm 1 trong 3 nút bên dưới (tự động **giữ nguyên tổ hợp cũ** nếu không "
                        f"bấm gì trong {round(CHECKPOINT_DECISION_TIMEOUT)}s)."
                    ),
                    view=view,
                )
            except discord.HTTPException:
                return {"action": "continue"}

            await view.responded.wait()
            decision = view.decision

            # Dọn view khỏi tin nhắn + quay lại đúng dòng tiến độ bình thường, để lần
            # progress_callback kế tiếp không bị đè lên nội dung checkpoint vừa hiện.
            try:
                label_now = _combo_label(
                    decision.get("require_exact", cur_require) if decision.get("action") == "switch" else cur_require,
                    decision.get("target_count", cur_target) if decision.get("action") == "switch" else cur_target,
                )
                await status_msg.edit(
                    content=f"🔮 Tiếp tục thử vận may cho tổ hợp {label_now}...", view=None
                )
            except discord.HTTPException:
                pass
            return decision

        # 🛡️ LỚP BẢO VỆ CUỐI CÙNG — về nguyên tắc mọi lỗi bên trong
        # _draw_fated_elements_matching_exact() ĐÃ được bắt lại ở tầng đó rồi (MemoryError,
        # Exception chung ở cả 2 đường quét, lỗi checkpoint_callback...) và trả về gọn
        # gàng dạng "aborted_safety" thay vì raise ra ngoài — nhưng vẫn bọc thêm 1 lớp
        # try/except ở ĐÂY, phòng trường hợp cực hiếm có lỗi lọt ra ngoài phạm vi đã bắt
        # (VD lỗi ngay khi TẠO task, trước khi vào được try/except bên trong) — để Admin
        # LUÔN nhận được 1 tin nhắn rõ ràng thay vì Discord tự hiện lỗi "application did
        # not respond"/lỗi xấu xí mặc định, đặc biệt quan trọng vì phiên chạy này có thể
        # kéo dài NHIỀU GIỜ không giám sát (Admin có thể đang ngủ khi lỗi xảy ra).
        try:
            result = await _draw_fated_elements_matching_exact(
                so_luong, require_exact,
                progress_callback=_report_progress,
                checkpoint_callback=_ask_checkpoint,
            )
        except Exception as e:
            _log.exception("!cham_qua_cau_a: lỗi KHÔNG bắt được ở tầng trong, lọt ra tới tầng command")
            try:
                await status_msg.edit(
                    content=(
                        f"⚠️ **LỖI KHÔNG MONG MUỐN** ({type(e).__name__}: {e}) — đã dừng lệnh. "
                        "KHÔNG có gì bị thay đổi/lưu lại. Xem log console/file của bot để biết "
                        "chi tiết đầy đủ (traceback)."
                    ),
                    view=None,
                )
            except discord.HTTPException:
                pass
            return

        drawn = result["drawn"]
        attempts = result["attempts"]
        final_require = result["require_exact"]
        final_target = result["target_count"]

        if result["reason"] == "cancelled":
            try:
                await status_msg.edit(
                    content=(
                        f"🛑 Đã huỷ theo yêu cầu — đã thử **{attempts:,}** lần cho tổ hợp "
                        f"{_combo_label(final_require, final_target)}. KHÔNG có gì bị thay đổi/lưu lại."
                    ),
                    view=None,
                )
            except discord.HTTPException:
                pass
            return

        if result["reason"] == "aborted_safety":
            safety_reason = result.get("safety_reason", "Phát hiện hệ thống không an toàn.")
            try:
                await status_msg.edit(
                    content=(
                        f"⚠️ **TỰ ĐỘNG DỪNG NGAY** để bảo vệ máy chủ — đã thử **{attempts:,}** lần "
                        f"cho tổ hợp {_combo_label(final_require, final_target)}.\n"
                        f"Lý do: {safety_reason}\n"
                        "KHÔNG có gì bị thay đổi/lưu lại — an toàn để chạy lại lệnh này bất cứ lúc "
                        "nào sau khi máy chủ đã rảnh tài nguyên hơn."
                    ),
                    view=None,
                )
            except discord.HTTPException:
                pass
            return

        if drawn is None:
            # ⚠️ Nhánh dự phòng — với van thời gian đã bị bỏ hẳn, "reason" ở đây về lý
            # thuyết không còn là "exhausted" nữa (chỉ còn found/cancelled/aborted_safety,
            # cả 2 nhánh sau đã xử lý riêng ở trên). Giữ nhánh này lại phòng khi có giá
            # trị "reason" lạ/tương lai lỡ lọt xuống đây, để không im lặng trả về rỗng.
            try:
                await status_msg.edit(
                    content=(
                        f"❌ Đã thử **{attempts:,}** lần nhưng KHÔNG ra được đúng tổ hợp "
                        f"{_combo_label(final_require, final_target)} (lý do dừng: "
                        f"`{result.get('reason', '???')}`, không xác định được rõ). KHÔNG có "
                        "gì bị thay đổi/lưu lại — an toàn để chạy lại lệnh này."
                    ),
                    view=None,
                )
            except discord.HTTPException:
                pass
            return

        try:
            await status_msg.delete()
        except discord.HTTPException:
            pass

        total_skills_granted = _grant_awakened_elements(self.bot, target.id, drawn)
        save_state(self.bot)
        embed = _build_awakening_embed(target, drawn, total_skills_granted)
        if final_require != require_exact or final_target != so_luong:
            embed.set_footer(
                text=f"⚠️ Đã đổi tổ hợp giữa chừng theo lựa chọn của Admin — kết quả khớp "
                     f"{_combo_label(final_require, final_target)}, KHÔNG phải tổ hợp gõ ban đầu."
            )
        await ctx.send(embed=embed)

    @commands.command(name="thua", help="Đầu hàng khỏi Đấu Ma Pháp — CHỈ dùng được khi Sinh Mệnh Tuần < 5% trần.")
    async def thua(self, ctx: commands.Context):
        actor = ctx.author
        if actor.id not in _active_set(self.bot):
            return await ctx.send("❌ Bạn hiện không trong trạng thái Đấu Ma Pháp nào.")

        hp = economy.get_hardcore_hp(self.bot, actor.id)
        cap = economy.hardcore_hp_cap(self.bot, actor.id)
        if cap <= 0 or hp / cap >= 0.05:
            percent = round(hp / cap * 100) if cap > 0 else 0
            return await ctx.send(
                f"❌ Sinh Mệnh Tuần của bạn còn `{percent}%` — chỉ đầu hàng được khi dưới `5%` trần."
            )

        _active_set(self.bot).discard(actor.id)
        duel.clear_duel_transient_state(self.bot, actor.id)
        await ctx.send(f"🏳️ {actor.mention} đã đầu hàng, rút khỏi Đấu Ma Pháp.")

    # =================================================================
    # 📖 !kynang_list — duyệt Kỹ Năng theo nhóm.
    # =================================================================
    @commands.command(name="kynang_list", help="Xem danh sách Kỹ Năng Cá Nhân theo nhóm. Cú pháp: !kynang_list [nhóm]")
    async def kynang_list(self, ctx: commands.Context, category: str = None):
        if category is None:
            lines = [f"`{key}` — {CATEGORY_DISPLAY_NAMES.get(key, key)}" for key in CATEGORY_ORDER]
            lines.append("`vu_khi` — ⚔️ Skill Vũ Khí (theo vũ khí đang trang bị, xem `/trang_bi`)")
            embed = discord.Embed(
                title="📖 Nhóm Kỹ Năng Cá Nhân",
                description="Gõ `!kynang_list <nhóm>` để xem chi tiết:\n" + "\n".join(lines),
                color=COLOR_KYNANG,
            )
            return await ctx.send(embed=embed)

        category = category.strip().lower()
        # ⚔️ Skill Vũ Khí ĐỘNG theo trang bị (không nằm trong CATEGORY_ORDER cố định
        # của 8 nhóm Skill Cá Nhân) — tách nhánh riêng TRƯỚC khi kiểm CATEGORY_ORDER.
        if category in ("vu_khi", "weapon"):
            return await _send_weapon_skill_list(ctx, self.bot)
        if category not in CATEGORY_ORDER:
            return await ctx.send(f"❌ Nhóm `{category}` không hợp lệ — dùng `!kynang_list` để xem danh sách nhóm.")

        entries = skills_by_category(category)
        if not entries:
            return await ctx.send(f"📖 Nhóm **{CATEGORY_DISPLAY_NAMES[category]}** hiện chưa có Kỹ Năng nào.")

        lines = []
        for key, data in entries:
            tag = "⚔️" if is_combat_skill(data) else "🧰"
            element_tag = f" · {elements_display(data.get('elements'))}" if data.get("elements") else ""
            lines.append(f"{tag} **{data['name']}**{element_tag}")

        embed = discord.Embed(
            title=f"📖 {CATEGORY_DISPLAY_NAMES[category]}",
            description="\n".join(lines),
            color=COLOR_KYNANG,
        )
        embed.set_footer(text="⚔️ = Chiến Đấu (cần target) · 🧰 = Hỗ trợ/phi chiến đấu")
        await ctx.send(embed=embed)

    # =================================================================
    # 🎁 !kynang_give / !kynang_take / !kynang_reset — [Owner/Admin] cấp/thu hồi/reset
    # Kỹ Năng.
    # =================================================================
    @commands.command(name="kynang_give", help="[Owner/Admin] Cấp 1 Kỹ Năng cho người chơi. Cú pháp: !kynang_give <tên_kỹ_năng> @người")
    async def kynang_give(self, ctx: commands.Context, ten_ky_nang: str, user: discord.Member):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")
        found = get_skill_by_name(ten_ky_nang)
        if found is None:
            return await ctx.send(f"❌ Không tìm thấy Kỹ Năng nào tên **{ten_ky_nang}**.")
        skill_key, skill_data = found
        owned = _owned_skills(self.bot, user.id)
        if skill_key in owned:
            return await ctx.send(f"⚠️ {user.mention} đã sở hữu **{skill_data['name']}** từ trước rồi.")
        owned.add(skill_key)
        save_state(self.bot)
        await ctx.send(f"🎁 Đã cấp **{skill_data['name']}** cho {user.mention}.")

    @commands.command(name="kynang_take", help="[Owner/Admin] Thu hồi 1 Kỹ Năng khỏi người chơi. Cú pháp: !kynang_take <tên_kỹ_năng> @người")
    async def kynang_take(self, ctx: commands.Context, ten_ky_nang: str, user: discord.Member):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")
        found = get_skill_by_name(ten_ky_nang)
        if found is None:
            return await ctx.send(f"❌ Không tìm thấy Kỹ Năng nào tên **{ten_ky_nang}**.")
        skill_key, skill_data = found
        owned = _owned_skills(self.bot, user.id)
        if skill_key not in owned:
            return await ctx.send(f"⚠️ {user.mention} hiện không sở hữu **{skill_data['name']}**.")
        owned.discard(skill_key)
        save_state(self.bot)
        await ctx.send(f"🚫 Đã thu hồi **{skill_data['name']}** khỏi {user.mention}.")

    # =================================================================
    # 🔄 !kynang_reset — [Owner/Admin] Xoá SẠCH toàn bộ Ma Pháp của 1 người (Nguyên Tố
    # đã thẩm định + mọi Kỹ Năng đang sở hữu + mọi Thông Thạo), để họ `!cham_qua_cau`
    # lại từ đầu — đúng nghĩa "reset và phải chạm lại".
    # =================================================================
    @commands.command(
        name="kynang_reset",
        help="[Owner/Admin] Xoá sạch Nguyên Tố/Kỹ Năng/Thông Thạo Ma Pháp của 1 người — họ phải !cham_qua_cau lại từ đầu. Cú pháp: !kynang_reset @người",
    )
    async def kynang_reset(self, ctx: commands.Context, user: discord.Member):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        awakened = _awakened_elements(self.bot)
        had_elements = awakened.pop(user.id, None)
        if had_elements is None:
            return await ctx.send(
                f"⚠️ {user.mention} chưa từng chạm Khối Cầu Pha Lê Thẩm Định — không có gì để reset."
            )
        old_element_names = ", ".join(
            ELEMENT_DISPLAY_NAMES.get(e, e) for e in sorted(had_elements)
        ) or "_(không có)_"

        # ⚠️ XOÁ TOÀN BỘ owned skills — KHÔNG CHỈ đúng phần Skill Sơ Cấp do nghi lễ cấp
        # — vì player_personal_skills (_owned_skills()) là 1 SET PHẲNG duy nhất, không
        # hề lưu "skill này tới từ !cham_qua_cau hay từ !kynang_give tay" (xem
        # docstring _owned_skills() ở trên, không tách nguồn gốc). Vì vậy KHÔNG THỂ chỉ
        # gỡ đúng phần do nghi lễ cấp mà giữ nguyên phần Admin từng cấp tay riêng —
        # lệnh này CỐ Ý xoá SẠCH toàn bộ, đúng tinh thần "chạm lại từ đầu". Nếu trước
        # đó Admin có cấp tay thêm Skill nào khác ngoài Sơ Cấp cho người này, Skill đó
        # cũng bị gỡ theo — phải `!kynang_give` cấp lại tay sau khi họ thẩm định lại.
        owned = _owned_skills(self.bot, user.id)
        removed_skill_count = len(owned)
        owned.clear()

        # 📈 Thông Thạo (bot.player_skill_proficiency, core/personal_skill_duel.py) —
        # xoá SẠCH toàn bộ (không riêng skill vừa gỡ), cùng lý do "chạm lại từ đầu":
        # giữ Thông Thạo của Skill đã bị gỡ chẳng còn ý nghĩa gì (không sở hữu Skill đó
        # nữa để dùng Thông Thạo vào việc gì), và Skill Sơ Cấp mới nhận sau khi thẩm
        # định lại LUÔN bắt đầu Thông Thạo Cấp 0 — đúng thông báo gốc của !cham_qua_cau
        # ("Độ Thông Thạo của mọi Ma Pháp Sơ Cấp vừa nhận bắt đầu từ 0").
        if not hasattr(self.bot, "player_skill_proficiency"):
            self.bot.player_skill_proficiency = {}
        removed_prof_count = len(self.bot.player_skill_proficiency.pop(user.id, {}))

        save_state(self.bot)

        await ctx.send(
            f"🔄 Đã reset **Ma Pháp** của {user.mention}:\n"
            f"　🔮 Nguyên Tố cũ (đã gỡ): {old_element_names}\n"
            f"　🗑️ Đã gỡ **{removed_skill_count}** Kỹ Năng đang sở hữu.\n"
            f"　📉 Đã xoá Thông Thạo của **{removed_prof_count}** Kỹ Năng.\n"
            "Họ có thể `!cham_qua_cau` lại từ đầu (cần đứng đúng vùng 🔮 Sảnh Thẩm Định)."
        )

    # =================================================================
    # 🔮➕ !khoidau_add — [Owner/Admin] Cộng thẳng Nguyên Tố Ma Pháp khởi đầu cho 1
    # người chơi, KHÔNG cần họ tự !cham_qua_cau (bỏ qua HẲN yêu cầu đứng đúng vùng 🔮
    # Sảnh Thẩm Định VÀ yêu cầu "chưa từng thẩm định" của !cham_qua_cau_a) — dùng khi
    # Admin muốn cấp Ma Pháp khởi đầu NGAY cho 1 người (VD người mới không tiện tự đi
    # tới 1 trong 4 kênh Sảnh Thẩm Định, hoặc muốn bù/thưởng thêm Nguyên Tố ngoài
    # luồng). KHÁC HẲN !cham_qua_cau_a (ép RNG lặp lại theo đúng tổ hợp rarity, có thể
    # chạy rất lâu) — lệnh này CHỈ CỘNG THẲNG element admin gõ tay, KHÔNG random gì cả.
    #
    # ⚠️ CỘNG THÊM, KHÔNG GHI ĐÈ: element đã có sẵn bị bỏ qua (không cấp trùng Skill Sơ
    # Cấp lần 2) — dùng !kynang_reset trước nếu thật sự muốn xoá sạch để cấp lại từ đầu.
    # =================================================================
    @commands.command(
        name="khoidau_add",
        help=(
            "[Owner/Admin] Cộng thẳng Nguyên Tố Ma Pháp khởi đầu cho 1 người chơi, KHÔNG "
            "cần họ tự !cham_qua_cau — CHỈ CỘNG THÊM element CHƯA có, không ghi đè element "
            "đã sở hữu. Cú pháp: !khoidau_add @người <nguyên_tố_1,nguyên_tố_2,...> "
            "(VD: !khoidau_add @A water,fire,lightning). "
            f"16 nguyên tố hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
        ),
    )
    async def khoidau_add(self, ctx: commands.Context, user: discord.Member, *, elements: str):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        raw_parts = [p.strip().lower() for p in elements.split(",") if p.strip()]
        if not raw_parts:
            return await ctx.send(
                "❌ Thiếu nguyên tố — liệt kê ít nhất 1, cách nhau bằng dấu phẩy KHÔNG "
                f"khoảng trắng (VD `water,fire,lightning`). 16 nguyên tố hợp lệ: "
                f"{', '.join(ALL_ELEMENT_KEYS)}"
            )

        invalid = sorted({p for p in raw_parts if p not in _ALL_ELEMENT_KEYS_SET})
        if invalid:
            bad = ", ".join(f"`{p}`" for p in invalid)
            return await ctx.send(
                f"❌ Nguyên tố lạ: {bad} — 16 nguyên tố hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
            )

        # Bỏ trùng nhưng giữ đúng thứ tự Admin gõ đầu tiên (dict.fromkeys giữ thứ tự,
        # nhanh gọn hơn tự viết vòng lặp seen/append).
        requested = list(dict.fromkeys(raw_parts))

        newly_added, skills_granted = _add_awakened_elements(self.bot, user.id, requested)
        if not newly_added:
            existing_now = sorted(_awakened_elements(self.bot).get(user.id, set()))
            names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in existing_now) or "_(chưa có gì)_"
            return await ctx.send(
                f"⚠️ {user.mention} đã sở hữu SẴN toàn bộ nguyên tố vừa liệt kê — không có "
                f"gì để thêm. Hiện có: {names}."
            )

        save_state(self.bot)

        added_names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in newly_added)
        skipped = [p for p in requested if p not in newly_added]
        skip_note = ""
        if skipped:
            skip_names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in skipped)
            skip_note = f"\n_(Đã có sẵn từ trước, bỏ qua: {skip_names})_"

        all_now = sorted(_awakened_elements(self.bot).get(user.id, set()))
        all_names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in all_now)

        embed = discord.Embed(
            title="🔮 [ADMIN] Cộng Nguyên Tố Ma Pháp Khởi Đầu",
            description=(
                f"Đã cộng thêm cho {user.mention}: **{added_names}** "
                f"(+{skills_granted} Skill Sơ Cấp mới).{skip_note}\n\n"
                f"📖 Toàn bộ Vận Mệnh Ma Pháp hiện tại: {all_names}"
            ),
            color=COLOR_KYNANG,
        )
        embed.set_footer(
            text=f"Cấp bởi {ctx.author.display_name} · Độ Thông Thạo mọi Skill mới nhận bắt đầu từ 0."
        )
        await ctx.send(embed=embed)

    # =================================================================
    # 🔮➖ !khoidau_remove — [Owner/Admin] Gỡ BỚT Nguyên Tố Ma Pháp khỏi 1 người chơi —
    # ngược lại !khoidau_add ở trên. Gỡ kèm Skill Sơ Cấp + Thông Thạo tương ứng của
    # ĐÚNG element bị gỡ (xem _remove_awakened_elements() để biết cách tránh gỡ nhầm
    # Skill vẫn đang cần cho 1 element khác user còn giữ). KHÔNG đụng tới Skill KHÁC
    # Sơ Cấp (VD Admin từng !kynang_give tay riêng) — chỉ gỡ đúng phần Sơ Cấp gắn với
    # element bị gỡ, KHÁC !kynang_reset (xoá SẠCH toàn bộ, không phân biệt nguồn gốc).
    #
    # Gỡ HẾT toàn bộ element user đang có -> tự đưa họ về trạng thái "chưa từng
    # !cham_qua_cau" (xem docstring _remove_awakened_elements()), cho phép thẩm định
    # lại từ đầu mà KHÔNG cần gọi thêm !kynang_reset.
    # =================================================================
    @commands.command(
        name="khoidau_remove",
        help=(
            "[Owner/Admin] Gỡ bớt Nguyên Tố Ma Pháp khỏi 1 người chơi (kèm Skill Sơ Cấp/"
            "Thông Thạo tương ứng) — ngược lại !khoidau_add. Cú pháp: "
            "!khoidau_remove @người <nguyên_tố_1,nguyên_tố_2,...> "
            "(VD: !khoidau_remove @A water,fire). "
            f"16 nguyên tố hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
        ),
    )
    async def khoidau_remove(self, ctx: commands.Context, user: discord.Member, *, elements: str):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        raw_parts = [p.strip().lower() for p in elements.split(",") if p.strip()]
        if not raw_parts:
            return await ctx.send(
                "❌ Thiếu nguyên tố — liệt kê ít nhất 1, cách nhau bằng dấu phẩy KHÔNG "
                f"khoảng trắng (VD `water,fire`). 16 nguyên tố hợp lệ: "
                f"{', '.join(ALL_ELEMENT_KEYS)}"
            )

        invalid = sorted({p for p in raw_parts if p not in _ALL_ELEMENT_KEYS_SET})
        if invalid:
            bad = ", ".join(f"`{p}`" for p in invalid)
            return await ctx.send(
                f"❌ Nguyên tố lạ: {bad} — 16 nguyên tố hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
            )

        requested = list(dict.fromkeys(raw_parts))

        removed_elements, removed_skills = _remove_awakened_elements(self.bot, user.id, requested)
        if not removed_elements:
            return await ctx.send(
                f"⚠️ {user.mention} hiện KHÔNG sở hữu bất kỳ nguyên tố nào vừa liệt kê — "
                "không có gì để gỡ."
            )

        save_state(self.bot)

        removed_names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in removed_elements)
        not_owned = [p for p in requested if p not in removed_elements]
        skip_note = ""
        if not_owned:
            skip_names = ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in not_owned)
            skip_note = f"\n_(Vốn không sở hữu, bỏ qua: {skip_names})_"

        remaining = sorted(_awakened_elements(self.bot).get(user.id, set()))
        remaining_line = (
            ", ".join(ELEMENT_DISPLAY_NAMES.get(e, e) for e in remaining)
            if remaining else
            "_(không còn nguyên tố nào — coi như CHƯA từng !cham_qua_cau, có thể thẩm định lại từ đầu)_"
        )

        embed = discord.Embed(
            title="🔮 [ADMIN] Gỡ Nguyên Tố Ma Pháp",
            description=(
                f"Đã gỡ khỏi {user.mention}: **{removed_names}** "
                f"(-{len(removed_skills)} Skill Sơ Cấp).{skip_note}\n\n"
                f"📖 Còn lại: {remaining_line}"
            ),
            color=COLOR_KYNANG,
        )
        embed.set_footer(text=f"Gỡ bởi {ctx.author.display_name}.")
        await ctx.send(embed=embed)

    # =================================================================
    # 🎁🌐 !kynang_give_all — [Owner/Admin] Cấp TOÀN BỘ Skill nhóm Ma Pháp (category
    # magic/hybrid/divine — MỌI Nguyên Tố, MỌI bậc kể cả Bán Thần Cấp/Thần Cấp) cho 1
    # người chơi trong 1 lệnh, thay vì gọi !kynang_give lặp lại từng cái. KHÔNG đụng
    # Skill nhóm khác (title/physical/swordsmanship/innate/support — dùng !kynang_give
    # riêng nếu cần) và KHÔNG đụng bot.player_awakened_elements (không tự đánh dấu
    # "đã thẩm định" Nguyên Tố nào) — CHỈ cộng thẳng quyền sở hữu Skill, y hệt
    # !kynang_give tay nhưng cho MỌI Skill Ma Pháp cùng lúc.
    # =================================================================
    @commands.command(
        name="kynang_give_all",
        help=(
            "[Owner/Admin] Cấp TOÀN BỘ Kỹ Năng nhóm Ma Pháp (magic/hybrid/divine — mọi "
            "Nguyên Tố, mọi bậc) cho 1 người chơi. Cú pháp: !kynang_give_all @người"
        ),
    )
    async def kynang_give_all(self, ctx: commands.Context, user: discord.Member):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        magic_keys = [
            key for key, sd in PERSONAL_SKILLS.items()
            if sd.get("category") in MAGIC_RELATED_CATEGORIES
        ]
        owned = _owned_skills(self.bot, user.id)
        new_keys = [k for k in magic_keys if k not in owned]
        if not new_keys:
            return await ctx.send(
                f"⚠️ {user.mention} đã sở hữu đủ toàn bộ **{len(magic_keys)}** Kỹ Năng "
                "nhóm Ma Pháp (magic/hybrid/divine) từ trước rồi."
            )

        owned.update(new_keys)

        # 📈 Đẩy Thông Thạo (bot.player_skill_proficiency, core/personal_skill_duel.py)
        # của ĐÚNG các Skill VỪA cấp (new_keys — KHÔNG đụng Skill user đã sở hữu/đã tự
        # luyện từ trước, tránh ghi đè tiến trình thật của họ) lên thẳng Level tối đa
        # (duel.PROF_LEVEL_CAP) — khớp ĐÚNG hình dạng dict {"level","exp"} và quy ước
        # "exp=0 khi đã chạm trần" mà add_proficiency_exp() tự áp dụng, để /hon_thu +
        # mastery_summary_lines() hiện Skill này Thông Thạo ĐẦY ngay lập tức thay vì
        # 🔒 khoá do Level 1 mặc định.
        if not hasattr(self.bot, "player_skill_proficiency"):
            self.bot.player_skill_proficiency = {}
        per_user_prof = self.bot.player_skill_proficiency.setdefault(user.id, {})
        for k in new_keys:
            per_user_prof[k] = {"level": duel.PROF_LEVEL_CAP, "exp": 0}

        save_state(self.bot)

        await ctx.send(
            f"🎁 Đã cấp thêm **{len(new_keys)}** Kỹ Năng nhóm Ma Pháp còn thiếu cho "
            f"{user.mention} — giờ sở hữu đủ **{len(magic_keys)}/{len(magic_keys)}** "
            f"Skill magic/hybrid/divine, Thông Thạo của **{len(new_keys)}** Skill vừa "
            f"cấp đã đẩy thẳng lên **Level {duel.PROF_LEVEL_CAP} (Tối Đa)**."
        )

    # =================================================================
    # 🎁🔮 !kynang_give_element — [Owner/Admin] Cấp TOÀN BỘ Skill của 1 HOẶC NHIỀU
    # Nguyên Tố (cách nhau bằng dấu phẩy — KHỚP ĐÚNG cú pháp !khoidau_add, để admin gõ
    # quen tay 1 kiểu duy nhất cho MỌI lệnh nhận nhiều nguyên tố cùng lúc), đủ MỌI bậc
    # từ Sơ Cấp tới Thánh Cấp (xem _skill_keys_for_element_up_to_thanh_cap()), BỎ QUA
    # HẲN ngưỡng Thông Thạo/sync_element_tier_unlocks() — admin ép thẳng, không cần
    # luyện tuần tự qua từng bậc. CỐ Ý KHÔNG gồm Bán Thần Cấp/Thần Cấp (2 bậc cao nhất
    # vẫn khoá cứng, chưa thiết kế cơ chế mở, xem docstring khối
    # MASTERY_UNLOCK_THRESHOLDS ở trên) — dùng !kynang_give tay riêng nếu thật sự muốn
    # cấp đúng 1 Skill Bán Thần/Thần Cấp cụ thể.
    #
    # ⚠️ BẢN SỬA NÀY: trước đây `element: str` là 1 tham số THƯỜNG (positional) — gõ
    # nhiều nguyên tố cách nhau bằng dấu phẩy+khoảng trắng kiểu !khoidau_add (VD "water,
    # fire, wood...") khiến discord.py chỉ nuốt ĐÚNG từ đầu tiên "water," (KÈM dấu phẩy
    # dính liền, vì converter cắt theo khoảng trắng) -> luôn báo lỗi "Nguyên tố `water,`
    # không hợp lệ" dù "water" tự nó hợp lệ. Đổi `element` thành `*, elements: str` (nuốt
    # PHẦN CÒN LẠI của tin nhắn, tách bằng dấu phẩy y hệt !khoidau_add) để xử lý ĐÚNG cả
    # 1 lẫn NHIỀU nguyên tố trong 1 lần gọi.
    #
    # 🔁 SKILL ĐA-HỆ (multi-element, VD "elements": ["holy","light"]): nếu gõ nhiều
    # nguyên tố cùng lúc mà 1 Skill khớp NHIỀU nguyên tố trong danh sách đó, Skill chỉ
    # được cấp/tính Thông Thạo tối đa ĐÚNG 1 LẦN (owned cập nhật tuần tự qua từng
    # nguyên tố, nguyên tố sau tự thấy Skill đã có, không cấp/đếm trùng).
    #
    # KHÔNG đụng bot.player_awakened_elements — CHỈ cấp thẳng quyền sở hữu Skill, KHÔNG
    # tự đánh dấu "đã thẩm định" Nguyên Tố này (không tự hiện trong Hồn Thư/
    # magic_summary_lines() nếu user chưa từng !cham_qua_cau/chưa được !khoidau_add
    # đúng element đó) — dùng !khoidau_add riêng nếu muốn cả 2.
    # =================================================================
    @commands.command(
        name="kynang_give_element",
        help=(
            "[Owner/Admin] Cấp TOÀN BỘ Skill của 1 HOẶC NHIỀU Nguyên Tố (cách nhau bằng "
            "dấu phẩy), từ Sơ Cấp tới Thánh Cấp (bỏ qua ngưỡng Thông Thạo, KHÔNG gồm "
            "Bán Thần Cấp/Thần Cấp), Thông Thạo Skill vừa cấp tự đẩy lên Tối Đa. Cú "
            "pháp: !kynang_give_element @người <nguyên_tố_1,nguyên_tố_2,...> "
            f"(VD: !kynang_give_element @A water,fire,wind). 16 nguyên tố hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
        ),
    )
    async def kynang_give_element(self, ctx: commands.Context, user: discord.Member, *, elements: str):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        raw_parts = [p.strip().lower() for p in elements.split(",") if p.strip()]
        if not raw_parts:
            return await ctx.send(
                "❌ Thiếu nguyên tố — liệt kê ít nhất 1, cách nhau bằng dấu phẩy. "
                f"16 nguyên tố hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
            )

        # Khử trùng lặp, GIỮ thứ tự gõ (VD gõ "water, water" chỉ xử lý 1 lần).
        seen_order: list[str] = []
        for p in raw_parts:
            if p not in seen_order:
                seen_order.append(p)

        invalid = [p for p in seen_order if p not in _ALL_ELEMENT_KEYS_SET]
        valid = [p for p in seen_order if p in _ALL_ELEMENT_KEYS_SET]
        if not valid:
            return await ctx.send(
                f"❌ Không có nguyên tố hợp lệ nào trong `{elements}` — 16 nguyên tố "
                f"hợp lệ: {', '.join(ALL_ELEMENT_KEYS)}"
            )

        owned = _owned_skills(self.bot, user.id)
        all_new_keys: set[str] = set()
        summary_lines: list[str] = []
        already_full: list[str] = []
        empty_data: list[str] = []

        for element in valid:
            el_name = ELEMENT_DISPLAY_NAMES.get(element, element)
            skill_keys = _skill_keys_for_element_up_to_thanh_cap(element)
            if not skill_keys:
                empty_data.append(el_name)
                continue
            new_keys_this = [k for k in skill_keys if k not in owned]
            if not new_keys_this:
                already_full.append(el_name)
                continue
            owned.update(new_keys_this)
            all_new_keys.update(new_keys_this)
            summary_lines.append(
                f"**{el_name}**: +{len(new_keys_this)} Skill mới (tổng {len(skill_keys)} Sơ Cấp→Thánh Cấp)"
            )

        if not all_new_keys:
            parts = []
            if already_full:
                parts.append(f"đã sở hữu đủ **{', '.join(already_full)}**")
            if empty_data:
                parts.append(f"chưa có Skill nào trong data cho **{', '.join(empty_data)}**")
            detail = "; ".join(parts) if parts else "không có gì để cấp."
            note = f" _(bỏ qua nguyên tố không hợp lệ: {', '.join(invalid)})_" if invalid else ""
            return await ctx.send(f"⚠️ {user.mention} — {detail}.{note}")

        # 📈 Đẩy Thông Thạo của ĐÚNG các Skill VỪA cấp (all_new_keys, gộp mọi nguyên tố
        # đã gõ, KHÔNG đụng Skill user sở hữu từ trước) lên Level tối đa — cùng lý
        # do/cùng cách làm với !kynang_give_all ở trên, xem chú thích tại đó.
        if not hasattr(self.bot, "player_skill_proficiency"):
            self.bot.player_skill_proficiency = {}
        per_user_prof = self.bot.player_skill_proficiency.setdefault(user.id, {})
        for k in all_new_keys:
            per_user_prof[k] = {"level": duel.PROF_LEVEL_CAP, "exp": 0}

        save_state(self.bot)

        embed = discord.Embed(
            title=f"🎁🔮 [ADMIN] Cấp Trọn Bộ {len(summary_lines)} Nguyên Tố",
            description=(
                f"Đã cấp thêm **{len(all_new_keys)}** Skill (Sơ Cấp→Thánh Cấp — 1 Skill "
                "đa-hệ chỉ tính 1 lần dù khớp nhiều nguyên tố vừa gõ) cho "
                f"{user.mention}, Thông Thạo toàn bộ đã đẩy thẳng lên "
                f"**Level {duel.PROF_LEVEL_CAP} (Tối Đa)**."
            ),
            color=COLOR_KYNANG,
        )
        add_field_chunked(embed, "📜 Theo Nguyên Tố", "\n".join(summary_lines))
        if already_full:
            add_field_chunked(embed, "✅ Đã đủ từ trước", ", ".join(already_full))
        if empty_data:
            add_field_chunked(embed, "⚠️ Chưa có Skill trong data", ", ".join(empty_data))
        if invalid:
            add_field_chunked(embed, "❌ Bỏ qua (không hợp lệ)", ", ".join(invalid))
        embed.set_footer(
            text=(
                f"Cấp bởi {ctx.author.display_name} · KHÔNG tự đánh dấu đã thẩm định "
                "Nguyên Tố này — dùng !khoidau_add nếu muốn hiện trong Hồn Thư."
            )
        )
        await ctx.send(embed=embed)

    # =================================================================
    # 🌙 !nguyet_vu_nu_set — [Owner/Admin] Gán/gỡ danh hiệu Nguyệt Vu Nữ — cờ thủ công,
    # KHÔNG gắn theo role Discord nào, giống hệt pattern /nga_quy_set (cogs/soul_book.py).
    # Mang danh hiệu này thì MỌI lần dùng Quyến Rũ đều CHẮC CHẮN được Nguyệt Vu Nữ hỗ
    # trợ, bỏ qua hẳn luật luân phiên chẵn/lẻ (xem khối docstring NGUYỆT VU NỮ ở trên).
    # =================================================================
    @commands.command(
        name="nguyet_vu_nu_set",
        help=(
            "[Owner/Admin] Gán/gỡ danh hiệu 🌙 Nguyệt Vu Nữ cho 1 người chơi — mang danh "
            "hiệu này thì MỌI lần dùng Quyến Rũ đều chắc chắn được Nguyệt Vu Nữ hỗ trợ. "
            "Cú pháp: !nguyet_vu_nu_set @người true/false"
        ),
    )
    async def nguyet_vu_nu_set(self, ctx: commands.Context, user: discord.Member, value: bool):
        if not _is_owner_or_admin(ctx.author):
            return await ctx.send("❌ Chỉ Owner/Admin mới dùng được lệnh này!")

        holders = _nguyet_vu_nu_holders(self.bot)
        if value:
            holders.add(user.id)
        else:
            holders.discard(user.id)
        save_state(self.bot)

        verb = "gán" if value else "gỡ"
        await ctx.send(f"✅ Đã {verb} danh hiệu 🌙 **Nguyệt Vu Nữ** cho {user.mention}.")

    @atk.error
    @kynang.error
    @kynang_give.error
    @kynang_take.error
    @kynang_reset.error
    @khoidau_add.error
    @khoidau_remove.error
    @kynang_give_all.error
    @kynang_give_element.error
    @nguyet_vu_nu_set.error
    @move_cmd.error
    @cham_qua_cau_a.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.BadArgument) and ctx.command.name == "cham_qua_cau_a":
            return await ctx.send(
                "❌ Cú pháp: `!cham_qua_cau_a <tổng_số_lượng> <rarity:n[,rarity:n...]> [@người]` — "
                "`<tổng_số_lượng>` phải là số nguyên (VD `6`), mỗi `rarity:n` là 1 trong "
                "`common`/`legendary`/`mythical`/`godtier` kèm số lượng nguyên dương ĐÚNG "
                "bằng `:`, cách nhau bằng dấu phẩy KHÔNG khoảng trắng (VD `legendary:2,mythical:1`)."
            )
        # 🛠️ ĐÃ SỬA: gõ thiếu/sai dấu `"` (VD !kynang "Tên Skill) làm discord.py ném
        # ExpectedClosingQuoteError ngay lúc parse — trước đây rơi xuống `raise error` cuối
        # hàm nên chỉ in traceback ra console, người chơi không nhận được phản hồi nào.
        if isinstance(error, commands.ExpectedClosingQuoteError):
            await ctx.send(
                "❌ Thiếu dấu `\"` đóng — đóng ngoặc kép cho đủ (VD `!kynang \"Tên Skill\" @mục_tiêu`), "
                "hoặc bỏ hẳn dấu `\"` nếu tên không có khoảng trắng.",
                delete_after=20,
            )
            return
        if isinstance(error, (commands.InvalidEndOfQuotedStringError, commands.UnexpectedQuoteError)):
            await ctx.send(
                "❌ Dấu `\"` đặt sai chỗ — sau dấu đóng phải là khoảng trắng, và đừng để `\"` lẻ bên trong tên.",
                delete_after=20,
            )
            return
        if isinstance(error, commands.MemberNotFound):
            await ctx.send("❌ Không tìm thấy người này trong server.")
            return
        if isinstance(error, commands.BadArgument):
            await ctx.send("❌ Tham số không hợp lệ — kiểm tra lại cú pháp lệnh (VD `!move bắc 3`).")
            return
        raise error

    # =================================================================
    # 🌙 ĐIỀU KHIỂN NẠN NHÂN MÊ HOẶC — người điều khiển ra lệnh qua CHAT THƯỜNG (không
    # phải lệnh bot), khớp core/personal_skill_duel.py::execute_charm_command().
    #
    # ⚠️ CỤM TỪ TRIGGER — CỐ Ý KHÔNG dùng bất kỳ từ nào mang nghĩa tự sát/tự hại thật
    # ("tự tử"/"tự sát"/"tự vẫn"...) cho nhánh ép nạn nhân tự đánh chính mình, DÙ đây
    # chỉ là 1 cơ chế trong game — 1 bot quét chat thật của người thật tìm đúng những
    # từ đó và phản ứng lại như 1 lệnh hợp lệ là rủi ro không đáng đánh đổi (không có
    # cách nào để máy quét phân biệt được đâu là roleplay, đâu là ai đó đang thật sự
    # gặp khủng hoảng). Dùng "tự huỷ"/"tự hủy" (self-destruct, thuần fiction) thay thế
    # — GIỮ NGUYÊN toàn bộ cơ chế/ý nghĩa gameplay ("ép tự đánh chính mình"), chỉ đổi
    # đúng cụm chữ kích hoạt. Đổi ở CHARM_SELFDESTRUCT_KEYWORDS bên dưới nếu muốn dùng
    # cụm khác — miễn KHÔNG thuộc nhóm nghĩa tự sát/tự hại thật.
    #
    # Cú pháp:
    #   - "giết @X" / "tấn công @X" (kèm mention @X KHÔNG phải nạn nhân) -> ép TOÀN BỘ
    #     nạn nhân đang bị CHÍNH người gõ điều khiển (duel.get_victims_of()) tấn công X.
    #   - "tự huỷ" / "tự hủy" (KHÔNG cần mention) -> ép TOÀN BỘ nạn nhân đó tự đánh
    #     CHÍNH MÌNH (attack_target_id=None ở execute_charm_command()).
    # =================================================================
    CHARM_ATTACK_KEYWORDS = ("giết", "tấn công", "dính lấy mê hoặc của ta đi", "hãy nghe lời ta đi")
    CHARM_SELFDESTRUCT_KEYWORDS = ("hãy chết đi", "để trăng nuốt lấy ngươi", "ngươi đáng ra không nên tồn tại")
    # 🔓 Giải Mê Hoặc CHỦ ĐỘNG — người điều khiển tự nguyện buông quyền (khác hẳn
    # check_and_maybe_break_charm() vốn chỉ tự vỡ khi Thông Thạo nạn nhân vượt qua).
    # Có mention -> chỉ giải ĐÚNG (những) nạn nhân được mention (bỏ qua mention không
    # phải nạn nhân của chính người gõ); KHÔNG mention -> giải TOÀN BỘ nạn nhân đang
    # điều khiển cùng lúc.
    CHARM_RELEASE_KEYWORDS = ("giải lời nguyền", "giải phóng ý chí của ngươi", "hóa giải")

    @staticmethod
    def _phrase_matches(keyword: str, content: str) -> bool:
        """True nếu toàn bộ TỪ của `keyword` xuất hiện trong `content` ĐÚNG THỨ TỰ,
        cho phép chen thêm từ đệm bất kỳ ở giữa (VD gõ "nuốt TRỌN lấy ngươi" vẫn khớp
        keyword "nuốt lấy ngươi") — thay cho so khớp substring TUYỆT ĐỐI (`kw in
        content`) cũ, vốn trượt ngay khi người chơi chèn thêm 1 từ bất kỳ vào giữa
        cụm trigger (bug thật đã xảy ra: "để trăng nuốt lấy ngươi" không khớp "hãy để
        trăng nuốt TRỌN lấy ngươi").

        Vẫn đòi hỏi ĐÚNG THỨ TỰ + ĐỦ TỪ (không phải khớp mù rời rạc) nên không dễ
        false-positive — chỉ nới lỏng đúng phần "cho phép chen từ đệm liên tiếp",
        không đổi ý nghĩa cụm trigger."""
        content_words = iter(content.split())
        return all(any(w == cw for cw in content_words) for w in keyword.split())

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return

        controller_id = message.author.id
        victim_ids = duel.get_victims_of(self.bot, controller_id)
        # 🌙 Quái Babel đang bị Mê Hoặc bởi người gõ, trong BabelRun CỦA KÊNH NÀY.
        mob_run = _active_babel_run(self.bot, message.channel.id)
        charmed_mobs = babel_tower.charmed_mobs_of(mob_run, controller_id) if mob_run is not None else []
        if not victim_ids and not charmed_mobs:
            return  # Người gõ hiện KHÔNG đang điều khiển ai/quái nào -> bỏ qua, không quét gì thêm.

        content = message.content.strip().casefold()

        if any(self._phrase_matches(kw, content) for kw in self.CHARM_RELEASE_KEYWORDS):
            await self._run_charm_release(message, controller_id, victim_ids, charmed_mobs)
            return

        if any(self._phrase_matches(kw, content) for kw in self.CHARM_SELFDESTRUCT_KEYWORDS):
            if victim_ids:
                await self._run_charm_command(message, controller_id, victim_ids, attack_target_id=None)
            if charmed_mobs:
                await self._run_mob_charm_command(message, mob_run, controller_id, charmed_mobs, attack_other=False)
            return

        if any(self._phrase_matches(kw, content) for kw in self.CHARM_ATTACK_KEYWORDS):
            if message.mentions:
                if not victim_ids:
                    return  # @mention chỉ có nghĩa với nạn nhân là người — quái bị mê không nhắm người.
                attack_target = next((m for m in message.mentions if m.id not in victim_ids), None)
                if attack_target is None:
                    return  # Chỉ mention đúng nạn nhân/không có mục tiêu hợp lệ -> bỏ qua.
                await self._run_charm_command(message, controller_id, victim_ids, attack_target_id=attack_target.id)
            elif charmed_mobs:
                # Không @mention -> ép quái bị mê đánh quái khác (xem babel_tower.pick_charm_attack_target()).
                await self._run_mob_charm_command(message, mob_run, controller_id, charmed_mobs, attack_other=True)

    async def _run_mob_charm_command(self, message: discord.Message, run: "babel_tower.BabelRun",
                                      controller_id: int, charmed_mobs: list, attack_other: bool) -> None:
        """Thực thi lệnh Mê Hoặc cho TỪNG quái Babel đang bị `controller_id` điều khiển:
        1 đòn Đánh Thường/ATK gốc của quái, nhân duel.CHARM_CONTROL_DAMAGE_BONUS_MULT (giống
        người chơi bị mê). `attack_other` False -> tự đánh chính nó; True -> đánh quái khác
        (ưu tiên quái /babel_target của người điều khiển). Không tốn lượt/Mana (như PvP)."""
        changed = False
        for mob_id, mob in charmed_mobs:
            if not babel_tower.is_mob_alive(mob):
                continue
            if babel_tower.consume_mob_frozen(mob):
                await message.channel.send(embed=discord.Embed(
                    description=f"❄️ **{mob['name']}** đang bị **Đóng Băng** — không làm theo lệnh được lượt này!",
                    color=0x6A5ACD,
                ))
                changed = True
                continue

            if attack_other:
                picked = babel_tower.pick_charm_attack_target(run, controller_id, mob_id)
                if picked is None:
                    await message.channel.send(
                        f"❌ Không còn quái nào khác để **{mob['name']}** tấn công — dùng `/babel_target` chọn mục tiêu."
                    )
                    continue
                target_mob = picked[1]
            else:
                target_mob = mob

            hit = babel_tower.mob_charm_strike(
                mob, target_mob, damage_mult=duel.CHARM_CONTROL_DAMAGE_BONUS_MULT,
            )
            changed = True
            if hit["is_self"]:
                lines = [
                    f"🌙 Bị khống chế, **{mob['name']}** quay đòn Đánh Thường lại tự đánh chính mình, "
                    f"gây **{hit['damage']}** sát thương (còn **{mob['hp']}** HP)."
                ]
                if hit["target_hp_after"] <= 0:
                    lines.append(f"☠️ **{mob['name']}** đã tự kết liễu chính mình!")
            else:
                lines = [
                    f"🌙 Bị khống chế, **{mob['name']}** buộc phải tấn công **{target_mob['name']}**, "
                    f"gây **{hit['damage']}** sát thương (còn **{target_mob['hp']}** HP)."
                ]
                if hit["target_hp_after"] <= 0:
                    lines.append(f"☠️ **{target_mob['name']}** đã gục!")
            await message.channel.send(embed=discord.Embed(
                title="🌙 Mê Hoặc Điều Khiển", description="\n".join(lines), color=0x6A5ACD,
            ))

        if changed:
            save_state(self.bot)  # hp quái/đóng băng đổi trong BabelRun — persist.
        if run.is_cleared():
            await message.channel.send("🏁 Tầng đã hết quái — dùng `/babel_status` để xác nhận dọn tầng.")

    async def _run_charm_release(self, message: discord.Message, controller_id: int,
                                   victim_ids: list[int], charmed_mobs: "list | None" = None) -> None:
        """Giải Mê Hoặc CHỦ ĐỘNG cho 1/nhiều/toàn bộ nạn nhân đang bị `controller_id`
        điều khiển — xem CHARM_RELEASE_KEYWORDS ở trên để biết cách chọn phạm vi qua
        mention. An toàn no-op (gửi thông báo, KHÔNG lỗi) nếu mention toàn người không
        phải nạn nhân của chính người gõ."""
        guild = message.guild
        mentioned_ids = {m.id for m in message.mentions}
        targets = [vid for vid in victim_ids if vid in mentioned_ids] if mentioned_ids else list(victim_ids)
        # 🌙 Quái không @mention được -> CHỈ thả khi không mention ai (giải toàn bộ).
        mob_targets = [] if mentioned_ids else list(charmed_mobs or [])
        if not targets and not mob_targets:
            await message.channel.send("❌ Bạn không đang điều khiển ai trong số người vừa mention.")
            return

        mentions = []
        for victim_id in targets:
            duel.clear_charm(self.bot, victim_id)
            member = guild.get_member(victim_id) or _MentionOnly(victim_id)
            mentions.append(member.mention)
        for _mob_id, mob in mob_targets:
            babel_tower.clear_mob_charm(mob)
            mentions.append(f"**{mob['name']}**")

        save_state(self.bot)  # player_charm_state/mob["charmed_by"] VỪA đổi — PHẢI persist.
        await message.channel.send(f"🌙 Bạn đã tự nguyện giải Mê Hoặc cho {', '.join(mentions)}.")

    async def _run_charm_command(self, message: discord.Message, controller_id: int,
                                   victim_ids: list[int], attack_target_id: int | None) -> None:
        """Thực thi lệnh Mê Hoặc vừa bắt được cho TỪNG nạn nhân của `controller_id` —
        gọi duel.execute_charm_command() (tự kiểm tra lại quyền điều khiển + Thông
        Thạo/tự phá charm cho ĐÚNG người đó, xem docstring hàm đó), rồi báo kết quả
        bằng embed (tái dùng _combat_result_embed() sẵn có)."""
        guild = message.guild
        charm_state_changed = False
        for victim_id in list(victim_ids):
            # 🔮 Danh sách Skill nạn nhân ĐANG SỞ HỮU — truyền cho duel.execute_charm_command()
            # tự random chọn 1 Skill hợp lệ để ép "thi triển" thay vì luôn luôn tay
            # không/chung chung (xem docstring hàm đó, khối "🌙 MÊ HOẶC" điểm 4-5).
            victim_skill_keys = list(_owned_skills(self.bot, victim_id))
            result = duel.execute_charm_command(
                self.bot, controller_id, victim_id, attack_target_id, victim_skill_keys,
            )

            if not result["ok"]:
                if result["reason"] == "charm_broken":
                    charm_state_changed = True  # check_and_maybe_break_charm() đã tự clear_charm().
                    victim_member = guild.get_member(victim_id) or _MentionOnly(victim_id)
                    await message.channel.send(
                        f"💔 Mê Hoặc lên {victim_member.mention} vừa **TAN VỠ** — Thông Thạo "
                        "Quyến Rũ của họ đã vượt qua bạn, không thể ra lệnh nữa!"
                    )
                continue  # "not_charmed" — im lặng, người này vốn không (còn) bị điều khiển.

            victim_member = guild.get_member(victim_id) or _MentionOnly(victim_id)
            target_member = guild.get_member(result["attack_target_id"]) or _MentionOnly(result["attack_target_id"])

            title = "🌙 Mê Hoặc Điều Khiển"
            # 🔮 CÓ Skill thật bị ép thi triển (result["forced_skill_name"], xem
            # duel.execute_charm_command()) -> đổi hẳn tiêu đề + dòng mô tả sang dạng
            # "ép thi triển <tên Skill>" giống UI cast Skill thật, thay vì luôn luôn
            # "quay vũ khí tự đánh" chung chung như bản cũ.
            forced_name = result.get("forced_skill_name")
            if forced_name:
                title = f"🌙 Mê Hoặc Điều Khiển — Ép Thi Triển {forced_name} ({result['forced_skill_tier_display']})"
                verb = f"bị ép thi triển **{forced_name}**"

                # ⚠️ SỬA BUG: bản trước KHÔNG hề gọi _send_moon_activation_embeds() ở
                # nhánh ép nạn nhân này — chỉ gửi 1 embed kết quả, THIẾU hẳn 2 embed
                # Kích Hoạt (vòng tròn Ma Pháp + ảnh Skill) mà /kynang thật SỰ vẫn gửi
                # (xem nhánh Quyến Rũ chủ động ở trên, dòng có `await
                # _send_moon_activation_embeds(ctx, ...)`) — khiến 1 lần bị ép thi
                # triển chỉ hiện ĐÚNG 1 embed thay vì đủ 3 embed như cast thật. Hàm đó
                # chỉ cần 1 object có `.send()` (gọi qua tham số tên `ctx` nhưng bên
                # trong chỉ dùng `ctx.send()`) nên truyền thẳng `message.channel` vào
                # là đủ, KHÔNG cần dựng lại 1 `commands.Context` giả.
                forced_skill_data = PERSONAL_SKILLS.get(result["forced_skill_key"])
                if forced_skill_data is not None:
                    # Emoji đúng Hệ của Skill bị ép — Thuỷ dùng 🌊, mọi Hệ khác giữ 🌙
                    # mặc định (khớp đúng hành vi cũ, không đổi gì cho non-water).
                    forced_emoji = "🌊" if has_element(forced_skill_data, "water") else "🌙"
                    await _send_moon_activation_embeds(
                        message.channel, victim_member, forced_skill_data, emoji=forced_emoji,
                    )
            else:
                verb = "quay vũ khí lại tự đánh chính mình" if result["is_suicide"] else None

            embed = _combat_result_embed(self.bot, victim_member, target_member, title, result)
            if result["is_suicide"]:
                lead = f"🌙 Bị khống chế, {victim_member.mention} {verb or 'quay vũ khí lại tự đánh chính mình'}!"
            else:
                lead = (
                    f"🌙 Bị khống chế, {victim_member.mention} {verb} nhắm vào {target_member.mention}!"
                    if forced_name else
                    f"🌙 Bị khống chế, {victim_member.mention} buộc phải tấn công {target_member.mention}!"
                )
            embed.description = f"{lead}\n" + embed.description
            await message.channel.send(embed=embed)

            _enter_combat(self.bot, victim_id, result["attack_target_id"])
            controller_member = guild.get_member(controller_id) or _MentionOnly(controller_id)
            # ⚠️ forced_skill_name (nếu có) là Skill THẬT bất kỳ trong số Skill nạn nhân
            # sở hữu — KHÔNG giới hạn hệ Thuỷ (xem duel._pick_forced_skill(): chỉ lọc
            # theo field "combat", không lọc theo "element"). execute_charm_command()
            # vẫn gây sát thương thật cho MỌI hệ khi bị ép qua đường này (chỉ nhánh
            # Thuỷ được cộng thêm dmg_mult/bonus_percent riêng, còn lại dùng thẳng
            # cfg["power"]) — nên "Lý Do" ở đây PHẢI nêu đúng tên Skill/hệ thật đã bị
            # ép dùng, không được ngầm giả định là Thuỷ.
            forced_name = result.get("forced_skill_name")
            skill_note = f" (bị ép thi triển **{forced_name}**)" if forced_name else " (bị ép tự đánh tay không)"
            if result["is_suicide"]:
                ko_reason = (
                    f"Bị **{controller_member.display_name}** Mê Hoặc ép tự đánh chính mình đến chết"
                    f"{skill_note} trong Đấu Ma Pháp."
                )
            else:
                ko_reason = (
                    f"Bị **{victim_member.display_name}** hạ gục{skill_note} trong Đấu Ma Pháp — "
                    f"lúc đó đang bị **{controller_member.display_name}** Mê Hoặc điều khiển."
                )
            if await _handle_ko_if_needed(self.bot, guild, result["attack_target_id"], ko_reason, result["hp_before"]):
                await message.channel.send(
                    f"☠️ {target_member.mention} vừa cạn hẳn Sinh Mệnh Tuần và bị đưa ra khỏi Đấu Ma Pháp!"
                )

        if charm_state_changed:
            save_state(self.bot)  # ÍT NHẤT 1 charm vừa tự vỡ (player_charm_state đổi) — persist.


async def setup(bot):
    await bot.add_cog(PersonalSkillsCog(bot))