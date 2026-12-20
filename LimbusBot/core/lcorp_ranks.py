"""core/lcorp_ranks.py

Cấp Bậc Nhân Viên L Corp (Lobotomy Corp Employee Clearance) — quyết định AI được dùng
lệnh /lcorp_* (cogs/lcorp.py) và xem/thao tác được Dị Thường tới Nhãn Quản Thúc nào.
Tách riêng khỏi core/lcorp.py (logic Dị Thường thuần) để dùng lại được ở nơi khác sau
này mà không phải import cả module Dị Thường, giống tinh thần tách core/corrosion_tiers.py
ra khỏi core/lcorp.py.

5 Cấp, THẤP -> CAO — ứng đúng tinh thần "thăng chức nội bộ" của Lobotomy Corporation
gốc (Level nhân viên 1~5, ở đây đặt tên chữ cho dễ hình dung thay vì số):
    1. Trainee (G)         — Thực tập sinh, mới vào, chỉ xem/làm được Dị Thường Nhãn Safe.
    2. Agent (F~D)          — Nhân viên chính thức, được giao Euclid trở xuống.
    3. Senior Agent (C~B)   — Nhân viên kỳ cựu, được giao Keter trở xuống.
    4. Manager (A)          — Quản lý phòng ban, được giao Thaumiel trở xuống.
    5. Director              — Giám Đốc chi nhánh, cấp cao nhất bot mô phỏng, được giao
                                cả Apollyon.

⚠️ Bot KHÔNG tự động thăng/giáng cấp — Admin tự gán role Discord thật cho đúng người,
giống hệt quy ước FIXER_GRADE_ROLE_IDS/CORROSION_TIER_ROLE_IDS (config.py): các role
này CHỦ ĐỘNG do Admin quản lý, không phải role bot tự gán qua thử thách.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/gacha.py,
core/corrosion_tiers.py, core/lcorp.py. `member` chỉ cần là 1 object có thuộc tính
`.roles` (list các object có `.id`) — Cog truyền vào discord.Member thật khi gọi.
"""
import config

RANK_ORDER = ["trainee", "agent", "senior_agent", "manager", "director", "owner"]

RANK_DISPLAY_NAMES: dict[str, str] = {
    "trainee": "🔰 Trainee (Thực Tập Sinh)",
    "agent": "🪪 Agent (Nhân Viên)",
    "senior_agent": "📎 Senior Agent (Nhân Viên Kỳ Cựu)",
    "manager": "🗂️ Manager (Quản Lý)",
    "director": "🏢 Director (Giám Đốc)",
    # 👑 Owner — CAO HƠN Director, đứng đầu toàn bộ L Corp. Tự động qua được MỌI
    # kiểm tra has_clearance()/meets_rank() (kể cả Apollyon) vì rank_level() của
    # nó luôn là số lớn nhất trong RANK_ORDER — không cần sửa CONTAINMENT_MIN_RANK.
    # Đây là Cấp DUY NHẤT có quyền tuyển (/lcorp_promote) và đuổi (/lcorp_fire)
    # nhân viên ở các Cấp khác — xem can_manage_ranks() bên dưới và cogs/lcorp_hr.py.
    "owner": "👑 Owner (Chủ Sở Hữu L Corp)",
}

RANK_LEVEL: dict[str, int] = {rank: i + 1 for i, rank in enumerate(RANK_ORDER)}

# Cấp TỐI THIỂU cần có để XEM ĐẦY ĐỦ thông tin / THAO TÁC (assign, collect, suppress,
# recapture) 1 Dị Thường theo Nhãn Quản Thúc của nó (core/corrosion_tiers.py: safe/
# euclid/keter/thaumiel/apollyon) — mirror ĐÚNG độ nguy hiểm tăng dần, càng nguy hiểm
# càng cần Cấp cao, giống hệt tinh thần thật của Lobotomy Corporation (Agent Cấp thấp
# không được giao việc với dị thể Keter/Aleph trở lên). Dị thường "vô danh" (containment
# None, nạn nhân chưa từng đạt Grade Fixer trước khi sa ngã) xếp ngang Safe — thấp
# nhất, ai cũng xem/thao tác được miễn có ít nhất Cấp Trainee.
CONTAINMENT_MIN_RANK: dict[str | None, str] = {
    None: "trainee",
    "safe": "trainee",
    "euclid": "agent",
    "keter": "senior_agent",
    "thaumiel": "manager",
    "apollyon": "director",
}


def member_rank(member, bot=None) -> str | None:
    """Cấp CAO NHẤT `member` đang có (dựa trên role Discord thật), None nếu không có
    role Cấp nào — nghĩa là CHƯA phải nhân viên L Corp. Cố ý KHÔNG coi None là Trainee
    mặc định, để tránh vô tình mở khoá lệnh cho người ngoài chưa được tuyển.

    `bot` — TÙY CHỌN (mới thêm, xem core/guild_config.py): truyền vào để tra ĐÚNG role
    RIÊNG của server `member.guild` (nếu Admin đã `/server_setup_roles`/`/server_role_set`),
    fallback về `.env` toàn cục nếu server đó chưa có override. KHÔNG truyền (giữ None,
    hành vi CŨ) -> chỉ tra `.env` toàn cục như trước giờ, để mọi lệnh gọi cũ
    (`member_rank(member)`) trong cogs/lcorp*.py không cần sửa gì vẫn chạy đúng."""
    role_ids = {r.id for r in member.roles}
    best: str | None = None
    for rank in RANK_ORDER:  # tăng dần -> cứ ghi đè, cuối vòng lặp là Cấp cao nhất có
        if bot is not None and getattr(member, "guild", None) is not None:
            from core import guild_config as gcfg
            rid = gcfg.get_role_id(bot, member.guild.id, "lcorp_rank", rank)
        else:
            rid = config.LCORP_RANK_ROLE_IDS.get(rank, 0)
        if rid and rid in role_ids:
            best = rank
    return best


def rank_level(rank: str | None) -> int:
    """0 nếu None/không hợp lệ — LUÔN thấp hơn mọi Cấp thật (1-5), an toàn khi so sánh."""
    return RANK_LEVEL.get(rank, 0)


def meets_rank(member, required_rank: str, bot=None) -> bool:
    """True nếu Cấp hiện có của `member` >= `required_rank`. `bot` tuỳ chọn — xem
    docstring member_rank()."""
    return rank_level(member_rank(member, bot=bot)) >= rank_level(required_rank)


def min_rank_for_containment(containment: str | None) -> str:
    """Nhãn lạ/chưa khai báo (không nên xảy ra với data hợp lệ) -> rơi về Director, an
    toàn nhất thay vì lỡ mở khoá nhầm cho Cấp thấp."""
    return CONTAINMENT_MIN_RANK.get(containment, "director")


def has_clearance(member, containment: str | None, bot=None) -> bool:
    """True nếu `member` đủ Cấp để xem chi tiết/thao tác 1 Dị Thường có Nhãn Quản Thúc
    `containment`. `bot` tuỳ chọn — xem docstring member_rank()."""
    return meets_rank(member, min_rank_for_containment(containment), bot=bot)


def is_lcorp_employee(member, bot=None) -> bool:
    """True nếu `member` có ÍT NHẤT 1 role Cấp Bậc L Corp (kể cả Trainee) — dùng để
    chặn hoàn toàn người ngoài khỏi mọi lệnh /lcorp_*, kể cả /lcorp_list. `bot` tuỳ
    chọn — xem docstring member_rank()."""
    return member_rank(member, bot=bot) is not None



def rank_configured(bot=None, guild_id: int | None = None) -> bool:
    """True nếu ÍT NHẤT 1 trong 6 Cấp đã có role (RIÊNG của `guild_id` nếu truyền `bot`
    + `guild_id`, hoặc `.env` toàn cục nếu không truyền — xem docstring member_rank()).
    Nếu False, Cog nên báo lỗi cấu hình rõ ràng (gợi ý `/server_setup_roles`) thay vì
    âm thầm khoá hết mọi người."""
    if bot is not None and guild_id is not None:
        from core import guild_config as gcfg
        return any(gcfg.get_role_id(bot, guild_id, "lcorp_rank", rank) for rank in RANK_ORDER)
    return any(config.LCORP_RANK_ROLE_IDS.values())


def display_name(rank: str | None) -> str:
    if rank is None:
        return "_(Chưa phải nhân viên L Corp)_"
    return RANK_DISPLAY_NAMES.get(rank, rank.title())


def can_manage_ranks(member, bot=None) -> bool:
    """True nếu `member` có quyền tuyển (/lcorp_promote) và đuổi (/lcorp_fire) nhân
    viên ở Cấp khác — CHỈ đúng Cấp `owner` mới đủ quyền này, kể cả Director cũng
    KHÔNG được (Owner đứng riêng 1 mình ở đỉnh, không san sẻ quyền nhân sự cho Cấp
    ngay dưới). Việc kiểm tra bot Owner thật (commands.is_owner()) là TRÁCH NHIỆM
    của nơi gọi (Cog) — hàm này CHỈ xét đúng Cấp L Corp trong game, không biết gì về
    quyền Discord Bot Owner thật. `bot` tuỳ chọn — xem docstring member_rank()."""
    return member_rank(member, bot=bot) == "owner"


def redacted_line(min_rank: str) -> str:
    """Dòng hiển thị THAY THẾ cho 1 Dị Thường mà người xem KHÔNG đủ Cấp — dùng ở
    `/lcorp_list` (xem core/lcorp.py::abnormality_summary_line())."""
    return f"`#???` **[ HỒ SƠ MẬT ]** — cần Cấp **{RANK_DISPLAY_NAMES.get(min_rank, min_rank)}** trở lên để xem."