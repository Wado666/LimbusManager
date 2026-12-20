"""core/soul_book.py

Hồn Thư (魂書 Soul Book) — hồ sơ cá nhân theo TỪNG USER, lấy cảm hứng từ light novel
"Shinja Zero no Megami-sama to Hajimeru Isekai Kouryaku": Tuổi Thọ (đếm theo THỜI
GIAN THẬT — core/user_level.py), Status (STR/END/Mana, SUY RA từ Level RIÊNG của user
— core/user_level.py::status_for_level()), và Kỹ Năng Cố Hữu (Unique Skill) — LẤY
THẲNG skill_list của Identity đang /equip TẠI THỜI ĐIỂM xem Hồn Thư (KHÔNG lưu cứng —
đổi ID là danh sách Skill hiển thị cũng đổi theo NGAY, đúng tinh thần "Level là CỦA
USER, Skill là CỦA ID đang cầm"). Mỗi Skill được "ký tên" hài hước bởi Nữ Thần Định
Mệnh Ira — CHỈ LÀ FLAVOR TEXT trang trí, KHÔNG PHẢI mô tả cơ chế thật (mô tả cơ chế
thật đã có sẵn ở `/help`, xem cogs/help.py).

===================================================================
MỞ RỘNG (bản cập nhật này) — thêm Chủng Tộc / Chức Nghiệp / HP / Mana / Trạng Thái /
Chúc Phúc / Đánh Giá Tiềm Năng, theo đúng 3 điểm thiết kế đã chốt:
    1. Chủng Tộc/Chức Nghiệp — mặc định Nhân Tộc/Thường Dân, trừ các trường hợp đặc
       biệt (Ngạ Quỷ: cờ Admin gán tay; Vật Thể Ăn Mòn: role CORRUPTED_ROLE_ID; Dị
       Thể: đang là nguồn 1 Abnormality L Corp thật). Chức Nghiệp = Fixer + Nhân
       Viên L Corp (gộp bằng "/" nếu có cả 2).
    2. HP hiển thị = ĐÚNG Sinh Mệnh Tuần thật (core/economy.py) — Level tăng thì trần
       HP LẪN Mana đều tăng (xem core/economy.py::hardcore_hp_cap(),
       core/user_level.py::mana_cap_for_level()). Mana chỉ hồi khi Đói VÀ Khát cùng
       đầy 100% ("cơ thể khoẻ mạnh nhất") — xem core/user_level.py::get_mana().
    3. Chúc Phúc = flavor text theo Sinner sở hữu Id đang trang bị (data/sinners.py),
       CỘNG THÊM (MỚI) Chúc Phúc Nữ Thần/Giáo Hội theo TỪNG Hệ Nguyên Tố Ma Pháp đã
       thẩm định (xem ELEMENT_BLESSING_DB bên dưới — data-driven, sẵn chỗ gắn "effect"
       thật cho tương lai, KHÔNG áp dụng gì ngay).
       Đánh Giá Tiềm Năng = ĐIỂM TỔNG HỢP từ MỌI trục số liệu hiện có của user (Level,
       Cấp Id đang /equip, Grade Fixer/Color Fixer, Cấp Bậc L Corp, Cấp Ăn Mòn nếu đang
       Ăn Mòn, VÀ MỚI: Rarity Ma Pháp cao nhất + Tier Skill Cá Nhân cao nhất) — xem
       compute_potential_rank() bên dưới, KHÔNG còn CHỈ tra riêng Cấp Id đang cầm như
       bản đầu tiên.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/user_level.py,
core/hunger.py. 3 việc cần dữ liệu Discord thật (soi role Vật Thể Ăn Mòn, tra Cấp Bậc
Nhân Viên L Corp, và raw rank key L Corp dùng cho compute_potential_rank()) được TÍNH
SẴN bởi cogs/soul_book.py rồi truyền vào dưới dạng chuỗi/bool/None đã xử lý — module
này không tự đọc discord.Member.roles. NGOẠI LỆ DUY NHẤT: set_nga_quy()/is_nga_quy()
lưu 1 cờ THUẦN trên bot (KHÔNG phải role Discord). core.fixer/core.corrosion_tiers
ĐƯỢC import ở đây (2 module đó cũng thuần Python, không cần Discord) để tự tra Grade
Fixer/Cấp Ăn Mòn qua (bot, user_id) — KHÁC lcorp_ranks (cần .roles thật của Member).
"""
import random

from core import user_level
from core import economy
from core import fixer as fixer_core
from core import corrosion_tiers
from data.identities import IDENTITY_DB
from data.sinners import get_sinner_for_identity
from data.identity_tiers import get_identity_tier

# ---------------------------------------------------------------
# 🖋️ FLAVOR — Ira "ký tên" mô tả hài hước cho MỖI Skill, roll ngẫu nhiên 1 trong vài
# mẫu câu (đỡ nhàm khi xem lại nhiều lần) — THUẦN trang trí, KHÔNG có ý nghĩa cơ chế.
# ---------------------------------------------------------------
IRA_FLAVOR_TEMPLATES = [
    "『{name}』……{hint}. Cái này mà có thì đỡ vất vả lắm đó, tin ta đi!",
    "『{name}』……{hint}. Ta tự hào về món này lắm nha, đừng để phí!",
    "『{name}』……{hint}. Dùng cho đúng lúc là auto cân kèo liền!",
    "『{name}』……{hint}. Nghe hơi xàm nhưng lúc nguy cấp là cứu mạng đó!",
]

_HINT_BY_DAMAGE = {
    "slash": "chém một phát là biết liền độ sắc bén",
    "pierce": "xuyên thẳng qua giáp đối phương như không có gì",
    "blunt": "nện một cú là đối phương ù tai luôn",
}


def _skill_hint(sk) -> str:
    dt = getattr(sk, "damage_type", None)
    return _HINT_BY_DAMAGE.get(dt, "kỹ năng này dùng được là biết ngay hàng xịn")


def _sign_skill(sk, rng: random.Random | None = None) -> str:
    template = (rng or random).choice(IRA_FLAVOR_TEMPLATES)
    line = template.format(name=sk.name, hint=_skill_hint(sk))
    return f"{line}\n— *by 運命の女神 (Nữ Thần Định Mệnh Ira)*"


# ---------------------------------------------------------------
# 🧬 CHỦNG TỘC — mặc định Nhân Tộc, trừ 3 trường hợp đặc biệt đã chốt. Thứ tự ưu tiên
# khi 1 người thoả nhiều điều kiện cùng lúc: Ngạ Quỷ (cờ thủ công Admin) > Vật Thể Ăn
# Mòn (role CORRUPTED_ROLE_ID) > Dị Thể (đang là nguồn 1 Abnormality L Corp thật) >
# Nhân Tộc.
# ---------------------------------------------------------------
RACE_DISPLAY: dict[str, str] = {
    "nhan_toc": "🧑 Nhân Tộc",
    "vat_the_an_mon": "☣️ Vật Thể Ăn Mòn",
    "di_the": "👁️ Dị Thể",
    "nga_quy": "👻 Ngạ Quỷ",
}


def _race_override_dict(bot) -> dict:
    if not hasattr(bot, "player_race_override"):
        bot.player_race_override = {}
    return bot.player_race_override


def set_nga_quy(bot, user_id: int, value: bool) -> None:
    """[ADMIN, lệnh thủ công] Gán/gỡ chủng tộc Ngạ Quỷ — KHÔNG tự động, cờ ĐỘC LẬP với
    mọi role Discord/trạng thái khác. Cần core/storage.py lưu/nạp `bot.player_race_override`."""
    store = _race_override_dict(bot)
    if value:
        store[user_id] = "nga_quy"
    else:
        store.pop(user_id, None)


def is_nga_quy(bot, user_id: int) -> bool:
    return _race_override_dict(bot).get(user_id) == "nga_quy"


def determine_race(bot, user_id: int, *, is_corrupted: bool, is_abnormality_source: bool) -> str:
    """Trả về 1 key trong RACE_DISPLAY — `is_corrupted`/`is_abnormality_source` do Cog
    tự tính (cần discord.Member.roles / core.lcorp.list_abnormalities), module này chỉ
    xếp thứ tự ưu tiên thuần logic."""
    if is_nga_quy(bot, user_id):
        return "nga_quy"
    if is_corrupted:
        return "vat_the_an_mon"
    if is_abnormality_source:
        return "di_the"
    return "nhan_toc"


def race_display(race_key: str) -> str:
    return RACE_DISPLAY.get(race_key, "🧑 Nhân Tộc")


def build_class_display(fixer_part: str | None, lcorp_part: str | None,
                         corrosion_part: str | None = None) -> str:
    """Gộp Chức Nghiệp Fixer + Nhân Viên L Corp + (MỚI) Cấp Ăn Mòn/Nhãn Quản Thúc bằng
    '/' — hiện ĐỦ mọi phần có giá trị, không ưu tiên bên nào. '_(Thường Dân)_' nếu
    không có phần nào. `corrosion_part` mặc định None để KHÔNG phá bất kỳ chỗ nào khác
    lỡ còn gọi build_class_display() kiểu cũ chỉ 2 tham số."""
    parts = [p for p in (fixer_part, lcorp_part, corrosion_part) if p]
    return " / ".join(parts) if parts else "_(Thường Dân)_"


# ---------------------------------------------------------------
# 🙏 CHÚC PHÚC — flavor text theo Sinner sở hữu Id đang trang bị (data/sinners.py).
# THUẦN trang trí, không có ý nghĩa cơ chế — id KHÔNG thuộc 12 Sinner (Boss/Library of
# Ruina) sẽ không có Chúc Phúc (get_sinner_for_identity() trả None).
# ---------------------------------------------------------------
SINNER_BLESSING: dict[str, str] = {
    "yi sang": "Chúc Phúc của Yi Sang — Ngòi Bút Không Bao Giờ Cạn Mực",
    "faust": "Chúc Phúc của Faust — Ngọn Lửa Tri Thức Không Bao Giờ Tắt",
    "don quixote": "Chúc Phúc của Don Quixote — Ý Chí Không Bao Giờ Gục Ngã",
    "ryoshu": "Chúc Phúc của Ryōshū — Lưỡi Kiếm Không Bao Giờ Do Dự",
    "meursault": "Chúc Phúc của Meursault — Cơn Giận Không Bao Giờ Nguôi",
    "hong lu": "Chúc Phúc của Hong Lu — Nụ Cười Che Giấu Vực Sâu",
    "heathcliff": "Chúc Phúc của Heathcliff — Trái Tim Sắt Đá Vẫn Còn Đập",
    "ishmael": "Chúc Phúc của Ishmael — Cơn Sóng Không Bao Giờ Ngừng Vỗ",
    "rodion": "Chúc Phúc của Rodion — Niềm Tin Đứng Vững Giữa Bão Tố",
    "sinclair": "Chúc Phúc của Sinclair — Mạng Nhện Dệt Từ Bóng Tối",
    "outis": "Chúc Phúc của Outis — Lòng Trung Thành Không Tên Tuổi",
    "gregor": "Chúc Phúc của Gregor — Hy Sinh Thầm Lặng Vì Gia Đình",
}

# ---------------------------------------------------------------
# 🕊️ CHÚC PHÚC NỮ THẦN / GIÁO HỘI — theo TỪNG Hệ Nguyên Tố Ma Pháp đã thẩm định
# (bot.player_awakened_elements, xem cogs/personal_skills.py) — HOÀN TOÀN TÁCH RIÊNG
# với SINNER_BLESSING ở trên (1 người có thể có CẢ 2 loại Chúc Phúc cùng lúc: 1 dòng
# Sinner theo Id đang /equip + N dòng Nữ Thần theo N Hệ đã thẩm định).
#
# ⚠️ THIẾT KẾ DATA-DRIVEN CÓ CHỦ ĐÍCH (giống core/house_of_spiders.py::HOS_DEATH_EFFECTS,
# data/artifacts.py::DUNGEON_ARTIFACTS) — để SẴN CHỖ gắn "effect" cơ chế thật cho tương
# lai mà KHÔNG cần đổi cấu trúc UI Hồn Thư:
#     - "effect": None (MỌI entry hiện tại) — CHỈ là Chúc Phúc FLAVOR thuần, KHÔNG có
#       tác dụng cơ chế gì. Hiển thị ở Hồn Thư giống hệt nhau dù effect là None hay đã
#       gắn số liệu thật — build_magic_blessing_lines() KHÔNG rẽ nhánh hiển thị theo
#       effect, chỉ build_soul_book_data()/cogs/soul_book.py mới cần biết tới nó khi
#       thật sự bắt đầu ÁP DỤNG effect vào combat/status ở 1 bản cập nhật sau này.
#     - MỘT KHI 1 entry được gắn "effect" THẬT (khác None) ở 1 bản cập nhật tương lai,
#       entry đó TỰ ĐỘNG trở thành "Chúc Phúc Riêng" (is_special_blessing() trả True) —
#       theo đúng chốt thiết kế: có effect = phải MỞ KHOÁ bằng 1 cách RIÊNG (roll đặc
#       biệt, nhiệm vụ, sự kiện...) ở bản cập nhật đó, KHÔNG còn tự nhiên có được chỉ
#       bằng cách thẩm định Hệ Nguyên Tố như hiện tại. Cơ chế mở khoá đó (dùng field gì,
#       lưu ở đâu trong bot.*) SẼ được quyết định KHI thật sự thêm effect — module này
#       CHƯA có state "đã mở khoá Chúc Phúc Riêng" nào, is_special_blessing() hiện tại
#       chỉ dùng để BÁO TRƯỚC (VD gắn dấu ✨ ở UI) rằng entry đó khác biệt.
#     - VỀ MẶT HIỂN THỊ: build_magic_blessing_lines() LUÔN hiện đúng 1 dòng cho MỖI Hệ
#       đã thẩm định, bất kể effect None hay đã gắn — người chơi thẩm định Hệ nào vẫn
#       THẤY được đúng Chúc Phúc của Hệ đó ở Hồn Thư ngay từ bây giờ, chỉ là tác dụng cơ
#       chế thật (nếu có sau này) sẽ cần thêm 1 bước mở khoá riêng, KHÔNG ảnh hưởng gì
#       tới những gì đang hiển thị hôm nay.
#
# Nhiều Hệ có thể CÙNG 1 Nữ Thần (VD wind/lightning/light/sun/holy đều thuộc Althena)
# nhưng CHỈ MỘT SỐ Hệ trong đó có thêm Giáo Hội riêng (VD sun/holy có Giáo Hội Highland,
# wind/lightning/light thì không) — "church" để None cho Hệ không có Giáo Hội riêng.
# ---------------------------------------------------------------
ELEMENT_BLESSING_DB: dict[str, dict] = {
    "water": {"goddess": "Eir", "church": "Giáo Hội Rozes", "effect": None},
    "fire": {"goddess": "Sol", "church": "Giáo Hội Great Keith", "effect": None},
    "wood": {"goddess": "Freya", "church": "Giáo Hội Spring Log", "effect": None},
    "earth": {"goddess": "Ceres", "church": "Giáo Hội Labyrinthos", "effect": None},
    "sun": {"goddess": "Althena", "church": "Giáo Hội Highland", "effect": None},
    "wind": {"goddess": "Althena", "church": None, "effect": None},
    "lightning": {"goddess": "Althena", "church": None, "effect": None},
    "light": {"goddess": "Althena", "church": None, "effect": None},
    "holy": {"goddess": "Althena", "church": "Giáo Hội Highland", "effect": None},
    "moon": {"goddess": "Naia", "church": "Giáo Hội Laphroaig (tàn dư)", "effect": None},
    "dark": {"goddess": "Naia", "church": "Xà Giáo Đoàn", "effect": None},
    "fate": {"goddess": "Ira", "church": "Giáo Hội Camelon", "effect": None},
    "space": {"goddess": "Ira", "church": None, "effect": None},
    "sacrifice": {"goddess": "Ira", "church": None, "effect": None},
    "transformation": {"goddess": "Ira", "church": None, "effect": None},
    "spirit": {"goddess": "Noah", "church": None, "effect": None},
}

# Tên hiển thị đẹp (kèm dấu) cho từng element_key — dùng để build dòng Chúc Phúc, tách
# riêng khỏi mọi bảng tên hiển thị Hệ Nguyên Tố khác (cogs/personal_skills.py) để module
# này KHÔNG phụ thuộc ngược vào đó, giữ đúng quy ước "core/soul_book.py PURE PYTHON,
# không phụ thuộc cogs".
ELEMENT_DISPLAY_NAMES: dict[str, str] = {
    "water": "Thuỷ", "fire": "Hoả", "wood": "Mộc", "earth": "Thổ",
    "sun": "Mặt Trời", "wind": "Phong", "lightning": "Lôi", "light": "Ánh Sáng",
    "holy": "Thánh", "moon": "Mặt Trăng", "dark": "Bóng Tối", "fate": "Định Mệnh",
    "space": "Không Gian", "sacrifice": "Hy Sinh", "transformation": "Biến Hoá",
    "spirit": "Sắc Đẹp",
}


# Danh xưng CHÍNH THỨC đi kèm mỗi Nữ Thần — lấy ĐÚNG theo bot Dyno gốc ("Hãy chọn Nữ
# Thần bạn muốn làm tín đồ": 🎨 Nữ Thần Sắc Đẹp Noah-sama, 🔮 Vận Mệnh Nữ Thần Ira-sama,
# 🌙 Nguyệt Nữ Thần Naia-sama, 🔥 Hoả Nữ Thần Sol-sama, 🍀 Mộc Nữ Thần Freya-sama,
# ☀️ Thái Dương Nữ Thần Althena-sama, 💧 Thuỷ Nữ Thần Eir-sama, ⛰️ Thổ Nữ Thần
# Ceres-sama) — dùng để build dòng "Chúc phúc của {title} Nữ Thần {tên}" thay vì hiện
# trần trụi mỗi tên Nữ Thần như bản trước. Key viết thường (so khớp goddess.lower()).
ELEMENT_GODDESS_TITLES: dict[str, str] = {
    "eir": "Thuỷ",
    "sol": "Hoả",
    "freya": "Mộc",
    "ceres": "Thổ",
    "althena": "Thái Dương",
    "naia": "Nguyệt",
    "ira": "Vận Mệnh",
    "noah": "Sắc Đẹp",
}


# Nữ Thần nào giữ thứ tự "Nữ Thần {title} {tên}" (KHÔNG đảo như số còn lại) — CHỈ Ira,
# theo đúng yêu cầu người dùng ("trừ nữ thần vận mệnh"): "Chúc phúc của Nữ Thần Vận
# Mệnh Ira". Mọi Nữ Thần khác dùng thứ tự gốc của bot Dyno "{title} Nữ Thần {tên}"
# (VD "Thái Dương Nữ Thần Althena", "Nguyệt Nữ Thần Naia") cho thuận miệng hơn.
GODDESS_KEEP_NU_THAN_FIRST = {"ira"}


def _goddess_display(goddess: str) -> str:
    """Tên đầy đủ kèm danh xưng — '{title} Nữ Thần {tên}' cho đa số Nữ Thần (VD 'Thái
    Dương Nữ Thần Althena'), riêng Ira giữ 'Nữ Thần {title} {tên}' ('Nữ Thần Vận Mệnh
    Ira') theo yêu cầu. Fallback 'Nữ Thần {tên}' (không danh xưng) nếu lỡ gặp goddess
    lạ chưa có trong ELEMENT_GODDESS_TITLES."""
    key = goddess.lower()
    title = ELEMENT_GODDESS_TITLES.get(key)
    if not title:
        return f"Nữ Thần {goddess}"
    if key in GODDESS_KEEP_NU_THAN_FIRST:
        return f"Nữ Thần {title} {goddess}"
    return f"{title} Nữ Thần {goddess}"


def get_element_blessing(element_key: str) -> dict | None:
    """Data Chúc Phúc Nữ Thần/Giáo Hội của 1 Hệ Nguyên Tố, None nếu element_key lạ/chưa
    khai báo (Hệ mới thêm sau này mà quên cập nhật ELEMENT_BLESSING_DB) — nơi gọi tự bỏ
    qua Hệ đó, KHÔNG đoán bừa Nữ Thần nào."""
    return ELEMENT_BLESSING_DB.get(element_key)


def is_special_blessing(element_key: str) -> bool:
    """True nếu Chúc Phúc của `element_key` đã được gắn "effect" cơ chế thật (khác
    None) — nghĩa là đây là 1 "Chúc Phúc Riêng" theo đúng chốt thiết kế (xem docstring
    khối ELEMENT_BLESSING_DB ở trên). HIỆN TẠI luôn trả False cho MỌI Hệ (chưa entry nào
    có effect thật) — hàm này chỉ có tác dụng NGAY LẬP TỨC khi 1 bản cập nhật tương lai
    gắn effect thật vào 1 entry, KHÔNG cần sửa gì thêm ở đây."""
    entry = get_element_blessing(element_key)
    return entry is not None and entry.get("effect") is not None


def build_magic_blessing_lines(awakened_elements) -> list[str]:
    """Danh sách dòng Chúc Phúc Nữ Thần — GỘP theo Nữ Thần (KHÔNG còn tách riêng theo
    từng Hệ như bản trước): mỗi Nữ Thần chỉ hiện ĐÚNG 1 dòng "Chúc phúc của Nữ Thần
    {title} {tên}", dù người chơi đã thẩm định nhiều Hệ cùng thuộc Nữ Thần đó (VD
    space/sacrifice/transformation đều thuộc Ira). Ngay dưới dòng Nữ Thần là 1 dòng
    RIÊNG cho MỖI Giáo Hội khác nhau (nếu có) liên quan tới các Hệ đã thẩm định của
    đúng Nữ Thần đó — VD thẩm định cả "dark" lẫn "moon" (cùng Naia) sẽ ra 2 dòng Giáo
    Hội khác nhau (Xà Giáo Đoàn + Giáo Hội Laphroaig), KHÔNG trùng lặp nếu nhiều Hệ
    cùng chia sẻ 1 Giáo Hội. Hệ lạ/chưa khai báo trong ELEMENT_BLESSING_DB bị bỏ qua an
    toàn (không raise lỗi). Sắp theo tên Nữ Thần (bảng chữ cái).

    Đánh dấu ✨ ở ĐẦU dòng Nữ Thần nếu ÍT NHẤT 1 Hệ của Nữ Thần đó đã là "Chúc Phúc
    Riêng" (is_special_blessing() == True) — CHƯA có tác dụng gì ngay bây giờ (chưa
    entry nào True), chỉ để UI TỰ ĐỘNG làm nổi bật ngay khi 1 bản cập nhật tương lai
    gắn effect, không cần sửa lại hàm này."""
    goddess_buckets: dict[str, dict] = {}
    for element_key in awakened_elements or ():
        entry = get_element_blessing(element_key)
        if entry is None:
            continue
        bucket = goddess_buckets.setdefault(entry["goddess"], {"special": False, "churches": []})
        if is_special_blessing(element_key):
            bucket["special"] = True
        church = entry.get("church")
        if church and church not in bucket["churches"]:
            bucket["churches"].append(church)

    lines: list[str] = []
    for goddess in sorted(goddess_buckets):
        bucket = goddess_buckets[goddess]
        prefix = "✨ " if bucket["special"] else ""
        lines.append(f"{prefix}Chúc phúc của {_goddess_display(goddess)}")
        for church in bucket["churches"]:
            lines.append(f"Chúc phúc của {church}")
    return lines


# ---------------------------------------------------------------
# 📈 ĐÁNH GIÁ TIỀM NĂNG — ĐIỂM TỔNG HỢP từ 7 trục số liệu hiện có của user, KHÔNG còn
# CHỈ tra riêng Cấp Id đang trang bị như bản đầu tiên. Mỗi trục góp 0-5 điểm, tổng tối
# đa 40 điểm (35 + trục Kiếm Thuật), quy đổi ra 1 trong 7 hạng F (thấp nhất) -> S (cao nhất) qua
# _POTENTIAL_SCORE_THRESHOLDS. Mọi trục AN TOÀN với dữ liệu thiếu/None (0 điểm, không
# raise lỗi) — user chưa /equip/chưa Fixer/chưa L Corp/chưa Ăn Mòn/chưa thẩm định Ma
# Pháp/chưa có Skill Cá Nhân vẫn ra đúng Hạng F thay vì lỗi hay text placeholder.
#
# ⚠️ 2 trục MỚI (Rarity Ma Pháp, Tier Skill Cá Nhân) nhận vào dạng (rank_index,
# total_count) THAY VÌ 1 key cố định — module này KHÔNG biết/KHÔNG cần biết tên các mốc
# rarity/tier thật (RARITY_GROUPS ở cogs/personal_skills.py, TIER_CONFIG ở
# core/personal_skill_duel.py có thể đổi tên/thêm mốc sau này mà KHÔNG cần sửa gì ở
# đây) — nơi gọi (cogs/soul_book.py) tự tra vị trí Rarity/Tier CAO NHẤT user đang có
# trong danh sách thứ tự thật, rồi truyền (rank_index, total_count) vào, module này chỉ
# quy đổi tỉ lệ rank_index/total_count sang thang 0-5 điểm — xem _rank_to_points().
#
# ⚠️ TOÀN BỘ số điểm/ngưỡng dưới đây là ƯỚC LƯỢNG BAN ĐẦU (ASSUMPTION, cùng tinh thần
# core/corrosion_tiers.py/core/fixer.py) — chỉnh trực tiếp các dict/list bên dưới để
# cân bằng lại, không cần sửa logic compute_potential_rank().
# ---------------------------------------------------------------
POTENTIAL_LETTERS = ["F", "E", "D", "C", "B", "A", "S"]  # thấp -> cao, 7 hạng.

# Cấp Zayin~Aleph (dùng CHUNG cho CẢ trục "Cấp Id đang /equip" LẪN trục "Cấp Ăn Mòn" —
# 2 trục khác NGUỒN dữ liệu nhưng cùng thang Zayin~Aleph nên tái dùng chung bảng điểm).
_TIER_POINTS: dict[str | None, int] = {
    None: 0, "zayin": 1, "teth": 2, "he": 3, "waw": 4, "aleph": 5,
}

# Grade Fixer (số) -> điểm. Color Fixer ăn thẳng điểm tối đa của trục này, BẤT KỂ Grade
# số đang giữ (xem _fixer_axis_points() bên dưới).
_FIXER_GRADE_POINTS: dict[int, int] = {
    9: 1, 8: 1, 7: 2, 6: 2, 5: 3, 4: 3, 3: 4, 2: 4, 1: 4,
}
_FIXER_COLOR_POINTS = 5

# Cấp Bậc L Corp (raw key từ core/lcorp_ranks.py::member_rank(), KHÔNG phải display
# name) -> điểm. Owner ngang Director (5đ) — Owner là quyền QUẢN LÝ nhân sự, không phải
# 1 nấc "mạnh hơn" Director về tiềm năng cá nhân.
_LCORP_RANK_POINTS: dict[str | None, int] = {
    None: 0, "trainee": 1, "agent": 2, "senior_agent": 3,
    "manager": 4, "director": 5, "owner": 5,
}

# Level user (core/user_level.py) -> điểm, +1 mỗi khi ĐẠT mốc trong danh sách (tối đa 5
# nếu đạt hết cả 5 mốc).
_LEVEL_BREAKPOINTS: list[int] = [10, 25, 50, 100, 200]

# Ngưỡng TỔNG điểm (0-35, sau khi thêm 2 trục Ma Pháp/Skill Cá Nhân) -> hạng — 6 mốc
# chia thành 7 khoảng, giữ ĐÚNG TỈ LỆ % so với bản 5-trục cũ (4/25, 8/25, 12/25, 16/25,
# 20/25, 23/25) quy đổi sang thang 35 rồi làm tròn: <6 =F, <11 =E, <17 =D, <22 =C,
# <28 =B, <32 =A, còn lại =S.
_POTENTIAL_SCORE_THRESHOLDS: list[int] = [7, 13, 19, 25, 32, 37]   # thang 40 (thêm trục Kiếm Thuật): giữ đúng tỉ lệ % của bản 35 điểm [6,11,17,22,28,32]

# Cấp Kiếm Đạo CAO NHẤT (đạt được ở bất kỳ trường phái nào) -> điểm. Cấp 1 = mới nhập môn (0đ),
# Cấp 4 = Kiếm Siêu (3đ), Cấp 5 = Kiếm Vương (4đ), Cấp 6+ = trần 5đ. ASSUMPTION — chỉnh dict này để cân bằng.
_SWORD_STAGE_POINTS: dict[int, int] = {1: 0, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 5}


def _level_axis_points(level: int) -> int:
    return sum(1 for bp in _LEVEL_BREAKPOINTS if level >= bp)


def _identity_axis_points(equipped_id_key: str | None) -> int:
    return _TIER_POINTS.get(get_identity_tier(equipped_id_key), 0)


def _fixer_axis_points(bot, user_id: int) -> int:
    if fixer_core.is_color_fixer(bot, user_id):
        return _FIXER_COLOR_POINTS
    grades = getattr(bot, "fixer_grades_achieved", {}).get(user_id, set())
    grade = fixer_core.best_grade(grades)
    if grade is None:
        return 0
    return _FIXER_GRADE_POINTS.get(grade, 0)


def _lcorp_axis_points(lcorp_rank: str | None) -> int:
    return _LCORP_RANK_POINTS.get(lcorp_rank, 0)


def _corrosion_axis_points(bot, user_id: int) -> int:
    state = getattr(bot, "corrosion_states", {}).get(user_id)
    if state is None or not state.is_corrupted:
        return 0
    tier = corrosion_tiers.entity_tier(bot, user_id)
    return _TIER_POINTS.get(tier, 0)


def _sword_axis_points(bot, user_id: int) -> int:
    """Trục Kiếm Thuật: Cấp Kiếm Đạo cao nhất ở BẤT KỲ trường phái nào (record["classes"][ck]["stage"]).
    Chỉ ĐỌC (create=False). Chưa luyện kiếm / lỗi / core.sword_path chưa nạp -> 0 điểm, không raise."""
    try:
        from core import sword_path as swp   # import trễ: tránh vòng import với core.sword_path
        rec = swp.get_record(bot, user_id, create=False)
        stages = [int((cs or {}).get("stage") or 1) for cs in ((rec or {}).get("classes") or {}).values()]
        if not stages:
            return 0
        top = max(stages)
        return _SWORD_STAGE_POINTS.get(top, 5 if top > max(_SWORD_STAGE_POINTS) else 0)
    except Exception:
        return 0


def _rank_to_points(rank: tuple[int, int] | None) -> int:
    """Quy đổi (rank_index, total_count) -> 0-5 điểm, TUYẾN TÍNH theo vị trí trong danh
    sách thứ tự thật (rank_index=0 là THẤP NHẤT, total_count-1 là CAO NHẤT) — dùng
    chung cho cả trục Rarity Ma Pháp lẫn Tier Skill Cá Nhân (2 trục MỚI, xem docstring
    khối ĐÁNH GIÁ TIỀM NĂNG ở trên). None (user chưa thẩm định Hệ nào / chưa có Skill
    Cá Nhân nào) -> 0 điểm. `total_count` <= 1 (chỉ có đúng 1 mốc) -> rank_index >= 0
    coi như đã đạt mốc DUY NHẤT đó, cho thẳng 5 điểm (trần), tránh chia cho 0."""
    if rank is None:
        return 0
    rank_index, total_count = rank
    if total_count <= 1:
        return 5 if rank_index >= 0 else 0
    ratio = max(0.0, min(1.0, rank_index / (total_count - 1)))
    return round(ratio * 5)


def _score_to_letter(total_points: int) -> str:
    for i, threshold in enumerate(_POTENTIAL_SCORE_THRESHOLDS):
        if total_points < threshold:
            return POTENTIAL_LETTERS[i]
    return POTENTIAL_LETTERS[-1]


def compute_potential_rank(bot, user_id: int, equipped_id_key: str | None,
                            level: int, lcorp_rank: str | None, *,
                            magic_rarity_rank: tuple[int, int] | None = None,
                            skill_tier_rank: tuple[int, int] | None = None) -> str:
    """Đánh Giá Tiềm Năng — TỔNG 8 trục điểm (xem docstring khối ở trên; trục 8 = Kiếm Thuật):
        1. Level user (user_level.py)                        — 0-5đ
        2. Cấp Id đang /equip (data/identity_tiers.py)        — 0-5đ
        3. Grade Fixer / Color Fixer (core/fixer.py)          — 0-5đ
        4. Cấp Bậc L Corp — `lcorp_rank` do Cog tự tra qua
           lcorp_ranks.member_rank(member) (cần .roles thật) rồi truyền RAW KEY vào,
           module này KHÔNG tự đọc Discord                    — 0-5đ
        5. Cấp Ăn Mòn (core/corrosion_tiers.py), CHỈ tính nếu
           bot.corrosion_states[user_id].is_corrupted == True — 0-5đ
        6. (MỚI) Rarity Ma Pháp CAO NHẤT đã thẩm định — `magic_rarity_rank` do Cog tự
           tra vị trí trong RARITY_GROUPS (cogs/personal_skills.py) rồi truyền
           (rank_index, total_count) vào, None nếu chưa thẩm định Hệ nào — 0-5đ
        7. (MỚI) Tier Skill Cá Nhân CAO NHẤT đang sở hữu — `skill_tier_rank` do Cog tự
           tra vị trí trong TIER_CONFIG (core/personal_skill_duel.py) rồi truyền
           (rank_index, total_count) vào, None nếu chưa có Skill Cá Nhân nào — 0-5đ

        8. (MỚI) Cấp Kiếm Đạo CAO NHẤT ở bất kỳ trường phái nào (core/sword_path.py,
           tự tra bên trong _sword_axis_points) — 0-5đ

    Tổng tối đa 40 điểm -> quy đổi 1 trong 7 hạng F(thấp nhất)->S(cao nhất) qua
    _score_to_letter(). Trả về LUÔN 1 chữ cái hợp lệ, không có nhánh lỗi/None — user
    chưa /equip/chưa Fixer/chưa L Corp/chưa Ăn Mòn/chưa thẩm định Ma Pháp/chưa có Skill
    Cá Nhân vẫn ra đúng "F", không phải lỗi.

    `magic_rarity_rank`/`skill_tier_rank` mặc định None (keyword-only, KHÔNG phá bất kỳ
    lời gọi cũ nào đang chỉ truyền 5 tham số đầu — hành vi y hệt bản 5-trục cũ nếu Cog
    chưa kịp cập nhật truyền 2 trục mới)."""
    total = (
        _level_axis_points(level)
        + _identity_axis_points(equipped_id_key)
        + _fixer_axis_points(bot, user_id)
        + _lcorp_axis_points(lcorp_rank)
        + _corrosion_axis_points(bot, user_id)
        + _rank_to_points(magic_rarity_rank)
        + _rank_to_points(skill_tier_rank)
        + _sword_axis_points(bot, user_id)
    )
    return _score_to_letter(total)


def _status_label(bot, user_id: int, hp_current: int, hp_max: int) -> str:
    """Trạng Thái — flavor suy từ %HP (Sinh Mệnh Tuần) + Đói/Khát hiện tại, THUẦN hiển
    thị, không ảnh hưởng số liệu thật."""
    if hp_current <= 0:
        return "💀 Nguy Kịch"
    from core import hunger  # import trễ, tránh phụ thuộc vòng không cần thiết.
    hp_percent = hp_current / hp_max if hp_max else 0
    hunger_v, thirst_v = hunger.get_state(bot, user_id)
    if hp_percent <= 0.15:
        return "🩸 Suy Yếu Trầm Trọng"
    if hunger_v <= hunger.CRITICAL_THRESHOLD or thirst_v <= hunger.CRITICAL_THRESHOLD:
        return "😣 Kiệt Sức (Đói/Khát)"
    if hp_percent <= 0.4:
        return "🩹 Bị Thương"
    if hunger_v <= hunger.WARN_THRESHOLD or thirst_v <= hunger.WARN_THRESHOLD:
        return "😐 Hơi Mệt"
    return "🟢 Ổn Định"


# ---------------------------------------------------------------
# 📖 TẠO / TRA HỒN THƯ
# ---------------------------------------------------------------
def create_soul_book(bot, user_id: int) -> bool:
    """Lập Hồn Thư lần đầu cho `user_id` — bấm giờ Tuổi Thọ (xem
    core/user_level.py::create_soul_book_clock()). Trả về True nếu VỪA tạo mới, False
    nếu đã có từ trước (idempotent, KHÔNG reset Tuổi Thọ nếu gọi lặp)."""
    already_had = user_level.has_soul_book(bot, user_id)
    user_level.create_soul_book_clock(bot, user_id)
    return not already_had


def build_soul_book_data(bot, user_id: int, equipped_id_key: str | None, *,
                          race_display: str, class_display: str,
                          lcorp_rank: str | None = None,
                          stat_class: str | None = None,
                          magic_rarity_rank: tuple[int, int] | None = None,
                          skill_tier_rank: tuple[int, int] | None = None,
                          awakened_elements=None) -> dict:
    """Gom toàn bộ dữ liệu hiển thị Hồn Thư — cogs/soul_book.py tự build embed từ dict
    này. `equipped_id_key` truyền từ bot.player_equips.get(user_id) (Cog tự tra, module
    này không phụ thuộc cấu trúc dict đó). `race_display`/`class_display` do Cog tự
    tính sẵn (cần dữ liệu Discord thật) rồi truyền vào — xem determine_race()/
    build_class_display() ở trên. `lcorp_rank` — RAW rank key (VD "director", "owner",
    KHÔNG phải display name) từ lcorp_ranks.member_rank(member), dùng làm 1 trong 7 trục
    của compute_potential_rank() — để None (mặc định) nếu Cog không truyền/user không
    phải nhân viên L Corp, trục đó tự tính 0 điểm.

    `stat_class` — key lớp Chức Nghiệp dùng để buff tốc độ tăng Status theo Level (VD
    "abnormality"/"lcorp"/"knight", xem core/user_level.py::CLASS_STAT_MULTIPLIERS và
    cogs/soul_book.py::_resolve_stat_class()) — None (mặc định) nếu Cog không truyền,
    status_for_level() tự áp hệ số trung tính (1.0, hành vi y hệt bản cũ).

    `magic_rarity_rank`/`skill_tier_rank` — (rank_index, total_count) do Cog tự tra
    (xem docstring compute_potential_rank()), None nếu Cog chưa truyền/user chưa có gì
    ở trục đó — 2 trục MỚI của Đánh Giá Tiềm Năng (7 trục, tối đa 35đ).

    `awakened_elements` — set/list các element_key (VD "water", "holy") user ĐÃ thẩm
    định (bot.player_awakened_elements, Cog tự tra), None/rỗng nếu chưa thẩm định Hệ
    nào — dùng để build "magic_blessing_lines" bên dưới (xem
    build_magic_blessing_lines()).

    Trả về:
        {
            "has_soul_book": bool,
            "level": int, "xp": int, "xp_next": int,
            "status": {"str": int, "end": int, "mana": int},
            "age_display": str,
            "lifespan_display": str,
            "race_display": str, "class_display": str,
            "hp_current": int, "hp_max": int,
            "mana_current": int, "mana_max": int,
            "status_label": str,
            "blessing": str,                      # Chúc Phúc Sinner (Id đang /equip)
            "magic_blessing_lines": list[str],     # (MỚI) Chúc Phúc Nữ Thần, gộp theo
                                                     # Nữ Thần + 1 dòng riêng/Giáo Hội
            "potential_rank": str,
            "identity_name": str | None,   # None nếu chưa /equip gì
            "skills": list[str],           # mỗi phần tử = 1 đoạn flavor đã ký tên Ira
        }
    """
    has_book = user_level.has_soul_book(bot, user_id)
    level = user_level.get_level(bot, user_id)
    xp, xp_next = user_level.get_xp(bot, user_id)
    status = user_level.status_for_level(level, class_key=stat_class)
    age_display = user_level.soul_age_display(bot, user_id)
    lifespan_display = user_level.lifespan_display(bot, user_id)

    hp_current = economy.get_hardcore_hp(bot, user_id)
    hp_max = economy.hardcore_hp_cap(bot, user_id)
    mana_current, mana_max = user_level.get_mana(bot, user_id)

    # 📈 Đánh Giá Tiềm Năng — ĐIỂM TỔNG HỢP từ 7 trục (Level, Cấp Id đang /equip, Grade
    # Fixer/Color Fixer, Cấp Bậc L Corp, Cấp Ăn Mòn nếu đang Ăn Mòn, Rarity Ma Pháp cao
    # nhất, Tier Skill Cá Nhân cao nhất), KHÔNG còn CHỈ tra riêng Cấp Id — xem
    # compute_potential_rank() ở trên. Tính ĐỘC LẬP với việc có /equip/thẩm định Ma
    # Pháp/sở hữu Skill Cá Nhân hay không (thiếu trục nào vẫn ra điểm từ các trục còn lại).
    potential_rank = f"Hạng {compute_potential_rank(bot, user_id, equipped_id_key, level, lcorp_rank, magic_rarity_rank=magic_rarity_rank, skill_tier_rank=skill_tier_rank)}"

    identity_name = None
    skills: list[str] = []
    blessing = "_(Chưa trang bị Id thuộc Sinner nào — chưa có Chúc Phúc)_"
    identity = IDENTITY_DB.get(equipped_id_key) if equipped_id_key else None
    if identity is not None:
        identity_name = identity.name
        skills = [_sign_skill(sk) for sk in (identity.skill_list or [])]

        sinner_key = get_sinner_for_identity(equipped_id_key)
        if sinner_key is not None:
            blessing = SINNER_BLESSING.get(
                sinner_key, f"Chúc phúc vô danh của {sinner_key.title()}"
            )

    magic_blessing_lines = build_magic_blessing_lines(awakened_elements)

    return {
        "has_soul_book": has_book,
        "level": level,
        "xp": xp,
        "xp_next": xp_next,
        "status": status,
        "age_display": age_display,
        "lifespan_display": lifespan_display,
        "race_display": race_display,
        "class_display": class_display,
        "hp_current": hp_current,
        "hp_max": hp_max,
        "mana_current": mana_current,
        "mana_max": mana_max,
        "status_label": _status_label(bot, user_id, hp_current, hp_max),
        "blessing": blessing,
        "magic_blessing_lines": magic_blessing_lines,
        "potential_rank": potential_rank,
        "identity_name": identity_name,
        "skills": skills,
    }