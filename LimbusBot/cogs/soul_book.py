"""cogs/soul_book.py

Lệnh `/hon_thu` — Hồn Thư (魂書 Soul Book) cá nhân cho từng người chơi, xem
core/soul_book.py + core/user_level.py để biết chi tiết cơ chế.

Bản cập nhật này thêm: Chủng Tộc, Chức Nghiệp, HP (Sinh Mệnh Tuần thật), Mana, Trạng
Thái, Chúc Phúc, Đánh Giá Tiềm Năng — và lệnh Admin `/nga_quy_set` để gán/gỡ chủng tộc
Ngạ Quỷ (cờ thủ công, không gắn theo role Discord nào).

⚠️ BẢN SỬA NÀY: Chức Nghiệp giờ có thêm phần ☣️ Cấp Ăn Mòn + Nhãn Quản Thúc (Zayin~Aleph
/ Safe~Apollyon, core/corrosion_tiers.py) — CHỈ hiện khi target ĐANG is_corrupted=True,
suy từ Grade Fixer/Color Fixer TỐT NHẤT từng đạt (entity_tier()), y hệt cách
hp_multiplier_for_entity()/part_count_for_entity() gate trong core/corrosion_tiers.py.
Đánh Giá Tiềm Năng (dựa theo Id đang trang bị, KHÔNG phải Cấp Ăn Mòn của người chơi) đã
được mở rộng sang thang đầy đủ F~S ở core/soul_book.py, không sửa gì thêm ở đây.

⚠️ BẢN SỬA MỚI (buff stat theo Chức Nghiệp): thêm _resolve_stat_class() — suy ra ĐÚNG 1
lớp Chức Nghiệp ưu tiên (Dị Thể > L Corp > Hiệp Sĩ > Pháp Sư [TODO] > None) để truyền
xuống core/user_level.py::status_for_level() qua build_soul_book_data(..., stat_class=...),
buff TỐC ĐỘ TĂNG Status (STR/END/Mana) theo Level tuỳ Chức Nghiệp — xem
core/user_level.py::CLASS_STAT_MULTIPLIERS để biết bảng hệ số.

⚠️ BẢN SỬA MỚI NHẤT (nối Ma Pháp thật vào Hồn Thư): field "🪄 Ma Pháp" TRƯỚC ĐÂY là
placeholder cứng ("Đang phát triển...") — giờ đọc THẬT từ cogs/personal_skills.py
(Nguyên Tố đã !cham_qua_cau + Skill Sơ Cấp đang sở hữu, TỰ BACKFILL Skill Sơ Cấp mới
nếu có qua magic_summary_lines()) — xem _build_magic_field() bên dưới. Import
cogs.personal_skills TRỄ (bên trong hàm) để tránh 2 Cog phụ thuộc vòng lẫn nhau lúc
main.py nạp Cog theo thứ tự bất kỳ — giống cách cogs/id_give.py import trễ
cogs.identity::RESTRICTED_IDENTITY_KEYS.

⚠️ BẢN SỬA MỚI NHẤT NHẤT (nối Chúc Phúc Nữ Thần theo Nguyên Tố — BUG FIX): core/soul_book.py
đã có sẵn build_magic_blessing_lines()/ELEMENT_BLESSING_DB từ trước NHƯNG
build_soul_book_data() ở đây CHƯA BAO GIỜ được gọi kèm `awakened_elements=...` — tham
số đó rơi về mặc định None nên magic_blessing_lines LUÔN rỗng dù người chơi đã
!cham_qua_cau bao nhiêu Hệ đi nữa (bot.player_awakened_elements có data thật, chỉ là
không ai đọc nó ở đây). Sửa 2 chỗ:
    1. Tự tra `bot.player_awakened_elements.get(target.id)` (CHUNG state với
       cogs/personal_skills.py — key user_id, value set/list element_key, xem
       _get_awakened_elements() bên dưới) rồi truyền vào
       build_soul_book_data(..., awakened_elements=...).
    2. Field "🙏 Chúc Phúc" giờ gộp CẢ Chúc Phúc Sinner (data["blessing"]) LẪN từng dòng
       Chúc Phúc Nữ Thần (data["magic_blessing_lines"], 1 dòng/Hệ đã thẩm định) — đổi
       inline=True -> inline=False vì nội dung giờ có thể nhiều dòng (giống lý do field
       "🪄 Ma Pháp" đã đổi inline trước đó).

⚠️ BẢN SỬA MỚI NHẤT NHẤT NHẤT (wiring nốt trục 6/7 Đánh Giá Tiềm Năng — BUG FIX): giống
hệt lý do bug Chúc Phúc ở trên — core/soul_book.py::compute_potential_rank() đã hỗ trợ
`magic_rarity_rank`/`skill_tier_rank` (Rarity Ma Pháp cao nhất / Tier Skill Cá Nhân cao
nhất) từ trước, nhưng KHÔNG nơi nào ở đây từng tính và truyền 2 tham số đó vào — luôn
rơi về None mặc định nên 2 trục này (6/7 trong tổng 7 trục) LUÔN ra 0đ bất kể người chơi
mạnh cỡ nào ở mảng Ma Pháp/Skill Cá Nhân. Sửa bằng cách gọi
cogs.personal_skills.magic_rarity_rank(bot, target.id) / .skill_tier_rank(bot, target.id)
(2 hàm MỚI viết ở cogs/personal_skills.py — tự tra vị trí trong RARITY_GROUPS/
TIER_CONFIG rồi trả (rank_index, total_count), đúng hợp đồng compute_potential_rank()
đã ghi sẵn trong docstring) NGAY TRƯỚC khi gọi build_soul_book_data(), import trễ dùng
CHUNG 1 lần import cogs.personal_skills với _build_magic_field() (xem
_get_potential_rank_axes() bên dưới) để không phải import 2 lần trong cùng 1 lệnh.

⚠️ BẢN SỬA MỚI (TỰ GHI BIÊN NIÊN SỬ): cog tự chạy vòng `_chronicle_autoscan` mỗi
CHRONICLE_SCAN_SECONDS giây (mặc định 60s, cùng nhịp autosave) gọi chronicle.sync() rồi
save_state() nếu có mục mới — không cần ai mở /hon_thu mới ghi. Ngày ghi trong Biên Niên
Sử nhờ vậy sát lúc sự kiện thật xảy ra (sai lệch tối đa 1 vòng quét). Vòng quét nằm trong
cog này nên KHÔNG cần sửa main.py.

Trang Biên Niên Sử giờ hiện TOÀN BỘ mục đang lưu (tối đa chronicle.MAX_ENTRIES = 3000), không còn
cắt 40 mục mới nhất. Kho đầy thì core/world_chronicle.py::_add() tự xóa mục CŨ NHẤT nhường mục mới.

Load qua main.py::setup_hook() (thêm "cogs.soul_book" vào danh sách cog nạp).
"""
import discord
from discord.ext import commands, tasks

import config
from config import COLOR_EQUIP
from core import soul_book
from core import world_chronicle as chronicle
from core import fixer as fixer_core
from core import lcorp_ranks
from core import lcorp as lcorp_core
from core import corrosion_tiers
from core.storage import save_state


_MAGIC_FIELD_MAX = 1024
_ANSI_WRAP_OVERHEAD = len("```ansi\n") + len("\n```")


def _build_magic_field_chunks(bot, user_id: int) -> list[str]:
    """Nội dung field "🪄 Ma Pháp" — đọc THẬT từ cogs/personal_skills.py (import trễ,
    xem docstring đầu file). Trả về list 1 PHẦN TỬ (placeholder gợi ý đi thẩm định) nếu
    user CHƯA từng !cham_qua_cau (magic_summary_lines() trả None cho case đó).

    ⚠️ BUG FIX: trước đây hàm này (`_build_magic_field`, số ít) trả THẲNG 1 chuỗi
    ```ansi...``` rồi hon_thu() add_field() TRỰC TIẾP, không qua add_field_chunked()
    — user thẩm định càng nhiều Hệ, danh sách càng dài, có thể vượt trần cứng 1024
    ký tự/field của Discord (HTTPException 50035) và làm CẢ LỆNH gãy hoàn toàn.

    Giờ TỰ chia theo DÒNG (giống add_field_chunked() ở core/ui_helpers.py) nhưng mỗi
    đoạn TỰ bọc riêng 1 code-block ```ansi...``` hoàn chỉnh (mở + đóng), thay vì bọc 1
    lần cho toàn bộ rồi cắt ngang — cắt ngang giữa 1 code-block ANSI sẽ vỡ định dạng ở
    field tràn tiếp theo (đúng lý do _build_mastery_field() không bọc ANSI, xem
    docstring hàm đó) — cách này giữ được ANSI ở MỌI field mà vẫn an toàn khi chia."""
    from cogs.personal_skills import magic_summary_lines

    lines = magic_summary_lines(bot, user_id)
    if lines is None:
        return ["_(Chưa thẩm định Vận Mệnh — dùng `!cham_qua_cau` tại 🔮 Sảnh Thẩm Định.)_"]

    limit = _MAGIC_FIELD_MAX - _ANSI_WRAP_OVERHEAD
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in lines:
        added_len = len(line) + (1 if current else 0)  # +1 cho "\n" nối dòng
        if current and current_len + added_len > limit:
            chunks.append("\n".join(current))
            current, current_len = [], 0
            added_len = len(line)
        if len(line) > limit:
            # 1 dòng đơn lẻ đã dài hơn cả giới hạn (cực hiếm) — cắt cứng theo ký tự,
            # KHÔNG để nó tự vỡ ở lượt append phía trên.
            for i in range(0, len(line), limit):
                chunks.append(line[i:i + limit])
            continue
        current.append(line)
        current_len += added_len
    if current:
        chunks.append("\n".join(current))

    return [f"```ansi\n{chunk}\n```" for chunk in chunks]


# =================================================================
# 📜 BIÊN NIÊN SỬ — hiển thị kiểu khối ```ansi``` có màu, GIỐNG mục 🪄 Ma Pháp / 📊 Thông Thạo.
# Nội dung từng dòng vẫn do core/world_chronicle.py::entry_line() soạn (1 nguồn duy nhất cho câu chữ);
# ở đây chỉ ĐỔI định dạng markdown (*nghiêng*, **đậm**) sang màu ANSI rồi chia trang theo dòng.
# =================================================================
import re as _re

_ANSI_RESET = "\u001b[0m"
_ANSI_DATE = "\u001b[0;33m"      # vàng — mốc ngày (xám 30 quá tối trên nền tối của Discord)
_ANSI_NOTE = "\u001b[0;37m"      # trắng — chú thích "(thời điểm ước tính)" / "(ghi nhận bổ sung…)"
_ANSI_HILITE = "\u001b[1;36m"    # cyan đậm — tên người / danh hiệu / số liệu nổi bật


def _chronicle_md_to_ansi(line: str) -> str:
    """'• *Ngày 1…* — **Ren** đạt **…**. *(ước tính)*' -> dòng ANSI (đậm = cyan, ngày = vàng, chú thích = trắng)."""
    line = line.removeprefix("• ")
    line = _re.sub(r"\*\*(.+?)\*\*", lambda m: f"\x00{m.group(1)}\x01", line)       # đậm -> dấu tạm
    line = _re.sub(                                                                     # nghiêng -> ngày / chú thích
        r"\*(.+?)\*",
        lambda m: f"{_ANSI_NOTE if m.group(1).startswith('(') else _ANSI_DATE}{m.group(1)}{_ANSI_RESET}", line)
    line = line.replace("\x00", _ANSI_HILITE).replace("\x01", _ANSI_RESET)
    return "• " + line


def _build_chronicle_chunks(bot, name_of=None, limit_entries: int = chronicle.MAX_ENTRIES) -> list[str]:
    """Các TRANG nội dung Biên Niên Sử — mỗi trang là 1 khối ```ansi``` hoàn chỉnh <= _PAGE_MAX ký tự
    (tính cả mã màu), chia theo DÒNG như _build_magic_field_chunks()."""
    entries = chronicle.recent(bot, limit_entries)
    if not entries:
        return ["_(Chưa có sự kiện nào. Lịch sử sẽ được ghi tại đây.)_"]
    lines = [_chronicle_md_to_ansi(chronicle.entry_line(e, bot, name_of)) for e in entries]

    limit = _PAGE_MAX - _ANSI_WRAP_OVERHEAD
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in lines:
        if len(line) > limit:                      # 1 dòng đơn lẻ quá dài (cực hiếm): cắt cứng, bỏ màu
            line = _re.sub(r"\u001b\[[0-9;]*m", "", line)[:limit]
        added = len(line) + (1 if current else 0)
        if current and current_len + added > limit:
            chunks.append("\n".join(current))
            current, current_len, added = [], 0, len(line)
        current.append(line)
        current_len += added
    if current:
        chunks.append("\n".join(current))
    return [f"```ansi\n{c}\n```" for c in chunks]


def _build_mastery_field(bot, user_id: int) -> str | None:
    """Nội dung field "📊 Thông Thạo" — đọc THẬT từ cogs/personal_skills.py (import
    trễ, CHUNG lý do với _build_magic_field()). Trả về None nếu user CHƯA từng
    !cham_qua_cau (mastery_summary_lines() trả None cho case đó) — nơi gọi (hon_thu())
    tự bỏ qua HẲN field này thay vì hiện placeholder trùng lặp với field "🪄 Ma Pháp"
    (field đó ĐÃ có placeholder gợi ý đi thẩm định, không cần lặp lại 2 lần).

    KHÔNG bọc code-block ANSI (khác _build_magic_field()) — danh sách bậc/tên Skill có
    thể vượt 1024 ký tự/field nếu user đã thẩm định nhiều Hệ, nên hon_thu() dùng
    add_field_chunked() để cắt an toàn; cắt giữa 1 code-block ANSI sẽ vỡ định dạng ở
    field tràn tiếp theo (xem docstring mastery_summary_lines())."""
    from cogs.personal_skills import mastery_summary_lines

    lines = mastery_summary_lines(bot, user_id)
    if lines is None:
        return None
    return "\n".join(lines)


def _get_awakened_elements(bot, user_id: int):
    """Set/list element_key user ĐÃ thẩm định — CHUNG state với cogs/personal_skills.py
    qua bot.player_awakened_elements (dict[user_id, set/list[element_key]], xem
    core/storage.py — key này ĐÃ tồn tại/được lưu từ trước, chỉ là cogs/soul_book.py
    trước bản sửa này chưa bao giờ đọc nó). Trả về None an toàn nếu bot chưa từng có
    attribute này hoặc user chưa thẩm định gì — build_magic_blessing_lines()
    (core/soul_book.py) tự coi None là rỗng, không raise lỗi."""
    store = getattr(bot, "player_awakened_elements", None)
    if store is None:
        return None
    return store.get(user_id)


def _get_potential_rank_axes(bot, user_id: int) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
    """(magic_rarity_rank, skill_tier_rank) — 2 trục MỚI cho
    core/soul_book.py::compute_potential_rank(), tra qua cogs/personal_skills.py (import
    trễ, CHUNG lý do với _build_magic_field() — tránh 2 Cog phụ thuộc vòng lẫn nhau lúc
    main.py nạp Cog theo thứ tự bất kỳ). Cả 2 hàm nguồn (magic_rarity_rank()/
    skill_tier_rank()) đã tự trả None an toàn nếu user chưa thẩm định Hệ nào/chưa sở
    hữu Skill Cá Nhân nào — hàm này chỉ gộp lại thành 1 cặp để gọi 1 lần duy nhất ở
    hon_thu()."""
    from cogs.personal_skills import magic_rarity_rank, skill_tier_rank

    return magic_rarity_rank(bot, user_id), skill_tier_rank(bot, user_id)


# ---------------------------------------------------------------
# 📐 CHIA TRANG (thay cho _FieldCollector/_paginate_embeds cũ — bản trước dồn TOÀN BỘ
# field vào 1-2 embed dài, gửi liên tiếp NHIỀU tin nhắn, đọc rất mệt — xem ảnh mẫu
# người dùng gửi). Giờ Hồn Thư hiển thị qua ĐÚNG 1 tin nhắn, điều hướng bằng
# SoulBookView bên dưới: dropdown nhảy giữa 5 MỤC LỚN (Tổng Quan/Kỹ Năng/Thông Thạo/
# Ma Pháp/Chúc Phúc), nút Trước/Tiếp lật qua các TRANG CON bên trong 1 mục nếu nội
# dung mục đó dài hơn 1 field (mirror ĐÚNG thuật toán cắt theo DÒNG của
# core/ui_helpers.py::add_field_chunked() — chỉ khác là trả về list[str] để làm TRANG
# thay vì tự add_field() thẳng vào 1 embed).
# ---------------------------------------------------------------
_PAGE_MAX = 1000  # dưới trần cứng 1024 ký tự/field của Discord, chừa margin an toàn.


def _build_sword_potential_text(bot, user_id: int) -> str:
    """Phần Kiếm Thuật gắn vào ô "📈 Đánh Giá Tiềm Năng": Thiên Phú kiếm + mỗi trường phái đã luyện
    (Cấp, lưu phái). Chỉ ĐỌC (get_record create=False -> không tạo hồ sơ). Chưa luyện kiếm / lỗi -> "" (ô giữ nguyên như cũ).
    Import trễ cogs.sword_path / data.sword_path giống các hàm tra cogs khác ở file này (tránh vòng import)."""
    try:
        from core import sword_path as swp
        from cogs import sword_path as sw_cog
        from data import sword_path as sp
        rec = swp.get_record(bot, user_id, create=False)
        classes = (rec or {}).get("classes") or {}
        rows = []
        for ck, cs in classes.items():
            stage = int((cs or {}).get("stage") or 1)
            if not (cs or {}).get("xp") and stage <= 1 and not (cs or {}).get("log"):
                continue                                   # mới mở, chưa luyện buổi nào: không liệt kê
            # Tên cấp lấy từ SWORD_PATH_STAGES ("Kiếm Thuật Vương Cấp" -> "Vương Cấp"); cấp chưa có tên -> "Cấp N".
            stage_info = (next((s for s in sp.SWORD_PATH_STAGES if s.get("stage") == stage), None)
                          or sw_cog._stage_info(stage) or {})   # Cấp 6 (Thánh Cấp): dự phòng nếu data chưa có mục
            stage_label = (stage_info.get("name") or "").replace("Kiếm Thuật ", "").strip() or f"Cấp {stage}"
            line = f"• {sw_cog._short_name(ck)}"
            school = None
            if stage >= 3:
                school = sp.SWORD_SCHOOLS.get((cs or {}).get("school") or sp.DEFAULT_SWORD_SCHOOL, {}).get("name")
            # Có lưu phái: "Thủy Thần Lưu: Vương Cấp"; chưa có (Sơ/Trung Cấp): chỉ "Trung Cấp".
            line += f" · {school}: {stage_label}" if school else f" · {stage_label}"
            rows.append((stage, line))
        if not rows:
            return ""
        rows.sort(key=lambda r: -r[0])
        head = "🗡️ **Kiếm Thuật**"
        talent = sp.TALENTS.get((rec or {}).get("talent") or "")
        if talent:
            head += f" · Thiên Phú **{talent['name']}**"
        return "\n".join([head] + [r[1] for r in rows[:5]])
    except Exception:
        return ""


def _chunk_lines(text: str, limit: int = _PAGE_MAX) -> list[str]:
    """Cắt `text` thành list các đoạn <= `limit` ký tự, ưu tiên cắt tại ranh giới DÒNG
    (\\n) — chỉ cắt cứng theo ký tự nếu lỡ có 1 dòng ĐƠN LẺ dài hơn cả `limit` (rất
    hiếm). LUÔN trả về ít nhất 1 phần tử (kể cả text rỗng -> ["—"])."""
    text = text or "—"
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            if current:
                chunks.append(current)
            if len(line) > limit:
                for i in range(0, len(line), limit):
                    chunks.append(line[i:i + limit])
                current = ""
            else:
                current = line
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


class SoulBookSection:
    """1 MỤC LỚN trong dropdown — `pages` là list[list[dict]] (mỗi trang = list field
    {name,value,inline}, thường chỉ 1 field/trang vì mỗi mục đã tự chunk theo
    _PAGE_MAX). `label`/`emoji` dùng cho SelectOption, `key` dùng làm value nội bộ."""

    def __init__(self, key: str, label: str, emoji: str, pages: list[list[dict]],
                 description: str | None = None):
        self.key = key
        self.label = label
        self.emoji = emoji
        self.pages = pages
        self.description = description


def _single_field_pages(field_label: str, chunks: list[str]) -> list[list[dict]]:
    """Đóng gói list chunk (đã cắt qua _chunk_lines()/_build_magic_field_chunks())
    thành `pages` — MỖI chunk = 1 TRANG riêng, tên field giữ nguyên `field_label` cho
    trang đầu, thêm '(tiếp N)' cho các trang sau (khớp quy ước hiển thị cũ)."""
    pages = []
    for i, chunk in enumerate(chunks):
        name = field_label if i == 0 else f"{field_label} (tiếp {i + 1})"
        pages.append([{"name": name, "value": chunk, "inline": False}])
    return pages


SOUL_BOOK_FOOTER = "Level tăng qua combat (PvP/Dungeon/Apoc) — dùng CHUNG cho mọi Id bạn /equip."


EQUIPMENT_SECTION_KEY = "_equipment_"
SWORD_PATH_SECTION_KEY = "_swordpath_"  # 🗡️ Kiếm Đạo (cogs/sword_path.py) — cùng cơ chế với Trang Bị.
MAGIC_PATH_SECTION_KEY = "_magicpath_"  # 🔮 Ma Thuật (cogs/magic_path.py) — song song Kiếm Đạo, cùng cơ chế.


_TITLE_LINE_RE = _re.compile(r"🏷️ \*\*Danh Hiệu:\*\* [^\n]*\n")


class SwordTitleModal(discord.ui.Modal, title="🏷️ Đặt Danh Hiệu"):
    """Ô nhập danh hiệu NGAY TRONG Hồn Thư: tên (bắt buộc) + từ khoá (tuỳ chọn). Phần 'Thủy Thánh'... do hệ thống ghép."""

    def __init__(self, parent: "SoulBookView", current: dict | None = None):
        super().__init__(timeout=300)
        self.parent_view = parent
        cur = current or {}
        self.name_input = discord.ui.TextInput(
            label="Tên (do bạn tự đặt)", placeholder="Ví dụ: Ren", default=cur.get("name") or None,
            min_length=1, max_length=16, required=True,
        )
        self.keyword_input = discord.ui.TextInput(
            label="Từ khoá (không bắt buộc)", placeholder="Ví dụ: Cuồng — để trống nếu không dùng",
            default=cur.get("keyword") or None, max_length=12, required=False,
        )
        self.add_item(self.name_input)
        self.add_item(self.keyword_input)

    async def on_submit(self, interaction: discord.Interaction):
        from core import sword_path as swp   # import trễ
        res = swp.set_custom_title(
            self.parent_view.bot, interaction.user.id,
            keyword_text=self.keyword_input.value, name=self.name_input.value,
        )
        if not res.get("ok"):
            reasons = {"stage_too_low": "Cần đạt **Cấp 5 (Kiếm Vương)** trở lên mới đặt được danh hiệu.",
                       "keyword_locked": "Từ khoá này bạn chưa mở khoá."}
            msg = res.get("message") or reasons.get(res.get("reason"), "Không đặt được danh hiệu.")
            await interaction.response.send_message(f"❌ {msg}", ephemeral=True)
            return
        save_state(self.parent_view.bot)
        await self.parent_view.refresh_title(interaction)


class SoulBookView(discord.ui.View):
    """View chính của `/hon_thu` — dropdown chọn 1 trong 5 mục lớn (SoulBookSection),
    nút Trước/Tiếp lật trang con NẾU mục đó có nhiều hơn 1 trang. Chỉ chủ nhân Hồn Thư
    ĐANG XEM (không nhất thiết là người gõ lệnh — có thể xem Hồn Thư người khác) mới
    bấm được, giống interaction_check() của cogs/start.py::GuideView.

    `bot`/`equipment_owner` (TÙY CHỌN) — chỉ truyền khi đang xem ĐÚNG Hồn Thư của
    chính người gõ lệnh (xem hon_thu() bên dưới: target.id == ctx.author.id, KHÔNG
    cho xem/sửa Trang Bị của người khác qua Hồn Thư của họ). Khi có giá trị, dropdown
    có thêm 1 lựa chọn "🎒 Trang Bị" — chọn vào sẽ THAY HẲN sang EquipmentHomeView
    (cogs/soul_book_equipment.py) thay vì build_embed() thường, kèm 1 nút "📖 Quay Lại
    Hồn Thư" để trở về đúng chỗ đang xem dở."""

    def __init__(self, viewer: discord.abc.User, sections: list[SoulBookSection],
                 thumbnail_url: str, title: str,
                 bot=None, equipment_owner: discord.abc.User | None = None):
        super().__init__(timeout=300)
        self.viewer = viewer
        self.sections = {s.key: s for s in sections}
        self.thumbnail_url = thumbnail_url
        self.title = title
        self.current_key = sections[0].key
        self.current_page = 0
        self.message: discord.Message | None = None
        self.bot = bot
        self.equipment_owner = equipment_owner

        options = [
            discord.SelectOption(label=s.label, value=s.key, emoji=s.emoji)
            for s in sections
        ]
        if equipment_owner is not None:
            options.append(discord.SelectOption(label="Trang Bị", value=EQUIPMENT_SECTION_KEY, emoji="🎒"))
            # 🗡️ Kiếm Đạo (Con Đường Kiếm Sĩ) — cũng chỉ mở qua CHÍNH Hồn Thư của người gõ lệnh
            # (cần sửa state cá nhân: chọn thầy, luyện tập...). KHÔNG thêm lệnh nào mới.
            options.append(discord.SelectOption(label="Kiếm Đạo", value=SWORD_PATH_SECTION_KEY, emoji="🗡️"))
            # 🔮 Ma Thuật (Con Đường Ma Thuật) — cũng chỉ mở qua CHÍNH Hồn Thư của người gõ lệnh.
            options.append(discord.SelectOption(label="Ma Thuật", value=MAGIC_PATH_SECTION_KEY, emoji="🔮"))

        self.select = discord.ui.Select(
            placeholder="📖 Chọn 1 mục để xem chi tiết...",
            options=options,
        )
        self.select.callback = self.on_select
        self.add_item(self.select)

        self.prev_button = discord.ui.Button(label="← Trước", style=discord.ButtonStyle.secondary, row=1)
        self.prev_button.callback = self.on_prev
        self.next_button = discord.ui.Button(label="Tiếp →", style=discord.ButtonStyle.secondary, row=1)
        self.next_button.callback = self.on_next
        self.add_item(self.prev_button)
        self.add_item(self.next_button)

        # 🏷️ Danh Hiệu Kiếm Đạo — chỉ trên CHÍNH Hồn Thư của người gõ lệnh (cùng điều kiện với Trang Bị/Kiếm Đạo).
        if bot is not None and equipment_owner is not None:
            self.title_button = discord.ui.Button(label="🏷️ Đặt Danh Hiệu", style=discord.ButtonStyle.primary, row=2)
            self.title_button.callback = self.on_title_set
            self.title_clear_button = discord.ui.Button(label="Gỡ Danh Hiệu", style=discord.ButtonStyle.secondary, row=2)
            self.title_clear_button.callback = self.on_title_clear
            self.add_item(self.title_button)
            self.add_item(self.title_clear_button)

        self._refresh_buttons()

    def _refresh_buttons(self):
        total = len(self.sections[self.current_key].pages)
        self.prev_button.disabled = total <= 1 or self.current_page == 0
        self.next_button.disabled = total <= 1 or self.current_page >= total - 1

    def build_embed(self) -> discord.Embed:
        section = self.sections[self.current_key]
        pages = section.pages
        page_fields = pages[self.current_page]

        embed = discord.Embed(title=self.title, description=section.description, color=COLOR_EQUIP)
        embed.set_thumbnail(url=self.thumbnail_url)
        for f in page_fields:
            embed.add_field(name=f["name"], value=f["value"], inline=f["inline"])

        total = len(pages)
        footer = section.label
        if total > 1:
            footer += f" · Trang {self.current_page + 1}/{total}"
        footer += f" · {SOUL_BOOK_FOOTER}"
        embed.set_footer(text=footer)
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.viewer.id:
            await interaction.response.send_message(
                "❌ Đây không phải Hồn Thư bạn đang xem — tự gõ `/hon_thu` để mở Hồn Thư của bạn.",
                ephemeral=True,
            )
            return False
        return True

    async def on_select(self, interaction: discord.Interaction):
        if self.select.values[0] == EQUIPMENT_SECTION_KEY:
            # 🎒 Trang Bị — swap HẲN sang EquipmentHomeView (cogs/soul_book_equipment.py),
            # KHÔNG dùng cơ chế pages/embed thường của SoulBookView (Trang Bị cần nút
            # bấm/dropdown TƯƠNG TÁC THẬT — mua/bán/equip/unequip đổi state — không thể
            # diễn đạt bằng field tĩnh như 5 mục còn lại). Import TRỄ để tránh 2 Cog phụ
            # thuộc vòng lẫn nhau lúc main.py nạp theo thứ tự bất kỳ, giống cách
            # cogs/id_give.py import trễ cogs.identity.
            from cogs.soul_book_equipment import EquipmentHomeView, build_equipment_embed

            eq_view = EquipmentHomeView(
                self.bot, self.equipment_owner,
                return_view=self, return_embed=self.build_embed(),
            )
            eq_embed = build_equipment_embed(self.bot, self.equipment_owner)
            await interaction.response.edit_message(embed=eq_embed, view=eq_view)
            return

        if self.select.values[0] == SWORD_PATH_SECTION_KEY:
            # 🗡️ Kiếm Đạo — swap HẲN sang SwordPathHomeView (cogs/sword_path.py), y hệt Trang
            # Bị: cần nút bấm/dropdown tương tác thật (luyện tập, chọn thầy, đúc kết giáo án).
            # Import TRỄ cùng lý do với cogs.soul_book_equipment ở trên.
            from cogs.sword_path import open_sword_path

            await open_sword_path(
                interaction, self.bot, self.equipment_owner,
                return_view=self, return_embed=self.build_embed(),
            )
            return

        if self.select.values[0] == MAGIC_PATH_SECTION_KEY:
            # 🔮 Ma Thuật — swap HẲN sang MagicPathHomeView (cogs/magic_path.py), y hệt Kiếm Đạo. Import TRỄ cùng lý do.
            from cogs.magic_path import open_magic_path

            await open_magic_path(
                interaction, self.bot, self.equipment_owner,
                return_view=self, return_embed=self.build_embed(),
            )
            return

        self.current_key = self.select.values[0]
        self.current_page = 0
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_prev(self, interaction: discord.Interaction):
        self.current_page = max(0, self.current_page - 1)
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_next(self, interaction: discord.Interaction):
        total = len(self.sections[self.current_key].pages)
        self.current_page = min(total - 1, self.current_page + 1)
        self._refresh_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    def sync_title(self) -> None:
        """Tính lại dòng '🏷️ Danh Hiệu' của mục Tổng Quan từ dữ liệu hiện tại (đồng bộ với trang Kiếm Đạo)."""
        from core import sword_path as swp   # import trễ
        overview = self.sections.get("overview")
        if overview is None or not overview.description:
            return
        desc = _TITLE_LINE_RE.sub("", overview.description)
        title = swp.custom_title(self.bot, self.viewer.id)
        marker = "💼 **Chức Nghiệp:**"
        if title and marker in desc:
            desc = desc.replace(marker, f"🏷️ **Danh Hiệu:** {title}\n" + marker, 1)
        overview.description = desc

    async def refresh_title(self, interaction: discord.Interaction):
        """Dựng lại dòng Danh Hiệu rồi vẽ lại Hồn Thư."""
        self.sync_title()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_title_set(self, interaction: discord.Interaction):
        from core import sword_path as swp   # import trễ
        rec = swp.get_record(self.bot, interaction.user.id, create=False)
        await interaction.response.send_modal(SwordTitleModal(self, (rec or {}).get("sword_title")))

    async def on_title_clear(self, interaction: discord.Interaction):
        from core import sword_path as swp   # import trễ
        if not swp.clear_custom_title(self.bot, interaction.user.id):
            await interaction.response.send_message("Bạn chưa đặt danh hiệu nào.", ephemeral=True)
            return
        save_state(self.bot)
        await self.refresh_title(interaction)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


CHRONICLE_SCAN_SECONDS = 60   # chu kỳ tự quét Biên Niên Sử (đổi số này nếu muốn nhanh/chậm hơn)

# 🏷️ Biệt danh bot trong MỌI server (tên gốc/username bị Discord khóa đổi đến 3/4/2027 nên đổi bằng biệt danh).
# Để None (hoặc "") nếu không muốn bot tự đặt biệt danh. Bot cần quyền "Change Nickname" ở server.
BOT_NICKNAME: str | None = "Zesshi Zetsumei"


class SoulBookCog(commands.Cog):
    """Cog chứa lệnh /hon_thu — Hồn Thư cá nhân — và /nga_quy_set (Admin)."""

    def __init__(self, bot):
        self.bot = bot

    # ---------------------------------------------------------------
    # 📜 Tự quét Biên Niên Sử định kỳ (không cần ai mở /hon_thu)
    # ---------------------------------------------------------------
    def _guild_name_of(self, uid: int) -> str:
        """Tên hiển thị của uid, tra qua mọi server bot đang ở. Không thấy thì trả chính ID."""
        for g in self.bot.guilds:
            m = g.get_member(uid)
            if m is not None:
                return m.display_name
        u = self.bot.get_user(uid)
        if u is not None:
            return getattr(u, "display_name", None) or u.name
        return str(uid)

    async def cog_load(self):
        if not self._chronicle_autoscan.is_running():
            self._chronicle_autoscan.start()

    async def cog_unload(self):
        self._chronicle_autoscan.cancel()

    @tasks.loop(seconds=CHRONICLE_SCAN_SECONDS)
    async def _chronicle_autoscan(self):
        # Mọi lỗi đều được bắt TRONG thân vòng lặp: tasks.loop không có handler sẽ tự dừng
        # hẳn khi gặp exception, lúc đó Biên Niên Sử im lặng ngừng ghi mà không ai biết.
        try:
            if chronicle.sync(self.bot, name_of=self._guild_name_of) > 0:
                save_state(self.bot)
        except Exception:
            import logging
            logging.getLogger(__name__).exception("world_chronicle autoscan lỗi")

    @_chronicle_autoscan.before_loop
    async def _before_chronicle_autoscan(self):
        await self.bot.wait_until_ready()   # đợi bot nạp xong state + thấy server rồi mới quét

    # ---------------------------------------------------------------
    # 🏷️ Tự đặt biệt danh bot (idempotent: đúng tên rồi thì bỏ qua, lỗi quyền thì bỏ qua server đó)
    # ---------------------------------------------------------------
    async def _apply_bot_nick(self, guild: discord.Guild) -> None:
        if not BOT_NICKNAME:
            return
        me = guild.me
        if me is None or me.nick == BOT_NICKNAME:
            return
        try:
            await me.edit(nick=BOT_NICKNAME, reason="Đặt biệt danh bot")
        except (discord.Forbidden, discord.HTTPException):
            import logging
            logging.getLogger(__name__).warning("Không đổi được biệt danh bot ở server %s (thiếu quyền Change Nickname?)", guild.id)

    @commands.Cog.listener()
    async def on_ready(self):
        for g in self.bot.guilds:
            await self._apply_bot_nick(g)

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        await self._apply_bot_nick(guild)

    # ---------------------------------------------------------------
    def _compute_race_display(self, target: discord.Member) -> str:
        is_corrupted = bool(config.CORRUPTED_ROLE_ID) and any(
            r.id == config.CORRUPTED_ROLE_ID for r in target.roles
        )
        is_abnormality_source = any(
            getattr(ab, "source_user_id", None) == target.id
            for ab in lcorp_core.list_abnormalities(self.bot)
        )
        race_key = soul_book.determine_race(
            self.bot, target.id,
            is_corrupted=is_corrupted, is_abnormality_source=is_abnormality_source,
        )
        return soul_book.race_display(race_key)

    def _compute_class_display(self, target: discord.Member, lcorp_rank: str | None) -> str:
        grades = getattr(self.bot, "fixer_grades_achieved", {}).get(target.id, set())
        best = fixer_core.best_grade(grades)
        fixer_part = None
        if best is not None or fixer_core.is_color_fixer(self.bot, target.id):
            fixer_part = f"🛡️ {fixer_core.fixer_rank_display(self.bot, target.id, best)}"

        lcorp_part = f"🎫 {lcorp_ranks.RANK_DISPLAY_NAMES.get(lcorp_rank, lcorp_rank)}" if lcorp_rank else None

        # ☣️ Cấp Ăn Mòn + Nhãn Quản Thúc — CHỈ hiện khi target ĐANG is_corrupted=True.
        corrosion_part = None
        state = getattr(self.bot, "corrosion_states", {}).get(target.id)
        if state is not None and state.is_corrupted:
            tier = corrosion_tiers.entity_tier(self.bot, target.id)
            if tier is not None:
                containment = corrosion_tiers.containment_class_for_tier(tier)
                corrosion_part = (
                    f"☣️ Cấp {corrosion_tiers.tier_display(tier)} "
                    f"(Nhãn {corrosion_tiers.containment_display(containment)})"
                )

        return soul_book.build_class_display(fixer_part, lcorp_part, corrosion_part)

    # ---------------------------------------------------------------
    # 🗡️ Danh hiệu Kiếm Đạo (Cấp 4+) trội hơn mọi danh hiệu Chức Nghiệp khác trong Hồn Thư (Fixer, L Corp, Ăn Mòn...).
    # Danh hiệu CHỈ bị vượt khi có danh hiệu CẤP CAO HƠN, gồm 2 nguồn:
    #   1. Kiếm Đạo Cấp 5/6/7 (Cấp 6 = 'Kiếm Thánh' đã có tên): tự xử lý — hon_thu_title() luôn lấy cấp cao nhất, chỉ cần thêm tên vào
    #      data/sword_path_stage4.py::HON_THU_STAGE_TITLES khi Cấp đó có dữ liệu.
    #   2. Danh hiệu PHÁP SƯ chia theo cấp (giống Kiếm Thuật) — ⚠️ TODO: CHƯA CÓ hệ thống này. Khi có, viết
    #      _mage_title_tier() trả cấp danh hiệu pháp sư cao nhất của người chơi (cùng thang số với Cấp Kiếm Đạo:
    #      4 = ngang Kiếm Siêu). Cấp pháp sư > cấp kiếm thì dòng Chức Nghiệp cũ (có danh hiệu pháp sư) hiện lại,
    #      kèm danh hiệu kiếm.
    def _mage_title_tier(self, target: discord.Member) -> int:
        """TODO (chưa có danh hiệu pháp sư): trả 0 = không có, nên không bao giờ vượt danh hiệu kiếm."""
        return 0

    def _other_title_outranks(self, target: discord.Member, sword_stage: int) -> bool:
        return self._mage_title_tier(target) > sword_stage

    def _custom_title_line(self, target: discord.Member) -> str:
        """Dòng '🏷️ Danh Hiệu' (người chơi tự đặt: từ khoá + cấp + tên, vd 'Cuồng Thủy Vương Ren') — hiện TRÊN dòng Chức Nghiệp.
        Chưa đặt / chưa đủ Cấp 5 / lỗi -> chuỗi rỗng."""
        try:
            from core import sword_path as swp   # import trễ, giống _apply_sword_title
            title = swp.custom_title(self.bot, target.id)
        except Exception:
            return ""
        return f"🏷️ **Danh Hiệu:** {title}\n" if title else ""

    def _apply_sword_title(self, target: discord.Member, class_display: str) -> str:
        """Từ Cấp 4 (Kiếm Siêu): dòng Chức Nghiệp = '<Môn phái> Kiếm Siêu', ẩn các danh hiệu khác
        (trừ khi có danh hiệu lớn hơn). Lỗi/chưa đủ cấp -> giữ nguyên class_display."""
        try:
            from core import sword_path as swp   # import trễ, giống cách import cogs khác ở file này
            t = swp.hon_thu_title(self.bot, target.id)
        except Exception:
            return class_display
        if not t:
            return class_display
        sword = f"🗡️ **{t['title']}**"
        return f"{class_display} · {sword}" if self._other_title_outranks(target, t["stage"]) else sword

    def _resolve_stat_class(self, target: discord.Member, lcorp_rank: str | None) -> str | None:
        """Suy ra ĐÚNG 1 lớp Chức Nghiệp để áp hệ số buff stat theo Level — thứ tự ưu
        tiên CHỐT: Dị Thể > L Corp > Hiệp Sĩ > Pháp Sư (TODO) > None."""
        state = getattr(self.bot, "corrosion_states", {}).get(target.id)
        if state is not None and state.is_corrupted:
            return "abnormality"

        if lcorp_rank is not None:
            return "lcorp"

        grades = getattr(self.bot, "fixer_grades_achieved", {}).get(target.id, set())
        has_fixer_grade = fixer_core.best_grade(grades) is not None
        knight_role_ids = {rid for rid in config.KNIGHT_ROLE_IDS.values() if rid}
        has_knight_role = any(r.id in knight_role_ids for r in target.roles)
        if has_fixer_grade or has_knight_role:
            return "knight"

        return None

    # ---------------------------------------------------------------
    @commands.hybrid_command(
        name="hon_thu",
        description="Xem Hồn Thư (魂書) — Chủng Tộc, Chức Nghiệp, HP, Mana, Level, Kỹ Năng Cố Hữu.",
    )
    async def hon_thu(self, ctx: commands.Context, member: discord.Member | None = None):
        target = member or ctx.author

        # 📜 Quét Biên Niên Sử (Lịch Cứu Thế) trước khi dựng Hồn Thư: ghi nhận người
        # mới lên Siêu Cấp+, người qua đời / hồi sinh (hồi sinh = sinh lại, set lại tuổi).
        def _name_of(uid: int) -> str:
            m = ctx.guild.get_member(uid) if ctx.guild else None
            return m.display_name if m else str(uid)
        def _member_name(uid: int):
            """Tên thành viên trong server này, None nếu không có (để Biên Niên Sử thử cách tra khác)."""
            m = ctx.guild.get_member(uid) if ctx.guild else None
            return m.display_name if m else None
        try:
            if chronicle.sync(self.bot, name_of=_name_of) > 0:
                save_state(self.bot)
        except Exception:
            import logging
            logging.getLogger(__name__).exception("world_chronicle.sync lỗi")

        just_created = False
        if target.id == ctx.author.id:
            just_created = soul_book.create_soul_book(self.bot, target.id)
            if just_created:
                save_state(self.bot)

        equipped_key = getattr(self.bot, "player_equips", {}).get(target.id)
        lcorp_rank_key = lcorp_ranks.member_rank(target)
        race_display = self._compute_race_display(target)
        class_display = self._compute_class_display(target, lcorp_rank_key)
        class_display = self._apply_sword_title(target, class_display)
        stat_class = self._resolve_stat_class(target, lcorp_rank_key)
        # 🪄 Hệ Nguyên Tố đã thẩm định — xem docstring đầu file (BUG FIX): trước đây
        # KHÔNG được tra/truyền, khiến Chúc Phúc Nữ Thần không bao giờ hiện dù đã có
        # data thật trong bot.player_awakened_elements.
        awakened_elements = _get_awakened_elements(self.bot, target.id)
        # 📈 2 trục MỚI (Rarity Ma Pháp cao nhất / Tier Skill Cá Nhân cao nhất) cho
        # Đánh Giá Tiềm Năng — xem docstring đầu file (BUG FIX thứ 2 cùng loại).
        magic_rarity_rank, skill_tier_rank = _get_potential_rank_axes(self.bot, target.id)
        data = soul_book.build_soul_book_data(
            self.bot, target.id, equipped_key,
            race_display=race_display, class_display=class_display,
            lcorp_rank=lcorp_rank_key, stat_class=stat_class,
            awakened_elements=awakened_elements,
            magic_rarity_rank=magic_rarity_rank, skill_tier_rank=skill_tier_rank,
        )

        if not data["has_soul_book"] and target.id != ctx.author.id:
            await ctx.send(f"📖 {target.mention} chưa lập Hồn Thư — họ cần tự gõ `/hon_thu` lần đầu.")
            return

        header_note = (
            "✨ *Hồn Thư vừa được lập — đồng hồ Tuổi Thọ bắt đầu chạy từ giờ!*\n\n"
            if just_created else ""
        )
        header_description = (
            f"{header_note}"
            f"🧬 **Chủng Tộc:** {data['race_display']}\n"
            f"{self._custom_title_line(target)}"
            f"💼 **Chức Nghiệp:** {data['class_display']}\n"
            f"⭐ **Level {data['level']}** ({data['xp']}/{data['xp_next']} XP)\n"
            f"🎂 **Tuổi:** {data['age_display']}\n"
            f"🕰️ **Tuổi Thọ:** {data['lifespan_display']}"
        )

        # ---------------------------------------------------------------
        # 1️⃣ 📖 Tổng Quan — Sinh Mệnh & Ma Lực + Status + Đánh Giá Tiềm Năng, GỘP
        # chung 1 trang duy nhất (đủ ngắn, không cần Trước/Tiếp).
        # ---------------------------------------------------------------
        status = data["status"]
        sword_potential = _build_sword_potential_text(self.bot, target.id)
        overview_page = [
            {
                "name": "❤️‍🩹 Sinh Mệnh & Ma Lực",
                "value": (
                    f"❤️ HP (Sinh Mệnh Tuần): **{data['hp_current']}/{data['hp_max']}**\n"
                    f"🔮 Mana: **{data['mana_current']}/{data['mana_max']}**\n"
                    f"🩺 Trạng Thái: **{data['status_label']}**"
                ),
                "inline": False,
            },
            {
                "name": "ステータス — Status",
                "value": (
                    f"💪 Sức Mạnh (STR): **{status['str']}**\n"
                    f"❤️ Máu (HP): **{status['end']}**\n"
                    f"🔮 Ma Lực (Mana Base): **{status['mana']}**"
                ),
                "inline": False,
            },
            {"name": "📈 Đánh Giá Tiềm Năng",
             "value": (f"{data['potential_rank']}\n\n{sword_potential}" if sword_potential else data["potential_rank"])[:1024],
             "inline": False},
        ]
        overview_section = SoulBookSection(
            key="overview", label="📖 Tổng Quan", emoji="📖",
            pages=[overview_page], description=header_description,
        )

        # ---------------------------------------------------------------
        # 2️⃣ ⚔️ Kỹ Năng Cố Hữu — 1 trang/chunk nếu danh sách Skill dài (identity nhiều
        # Skill), giữ nguyên field name "(đang mặc X)" ở trang đầu.
        # ---------------------------------------------------------------
        if data["identity_name"] is None:
            skill_pages = [[{
                "name": "固有スキル — Kỹ Năng Cố Hữu",
                "value": "_(Chưa trang bị Id nào — dùng `/equip` rồi xem lại Hồn Thư.)_",
                "inline": False,
            }]]
        else:
            skill_text = "\n\n".join(data["skills"]) if data["skills"] else "_(Id này chưa có Skill nào.)_"
            skill_chunks = _chunk_lines(skill_text)
            skill_pages = _single_field_pages(
                f"固有スキル — Kỹ Năng Cố Hữu (đang mặc {data['identity_name']})", skill_chunks,
            )
        skills_section = SoulBookSection(
            key="skills", label="⚔️ Kỹ Năng Cố Hữu", emoji="⚔️",
            pages=skill_pages, description=None,
        )

        # ---------------------------------------------------------------
        # 3️⃣ 📊 Thông Thạo — mirror ĐÚNG cách chia trang cũ (mỗi chunk = 1 trang).
        # ---------------------------------------------------------------
        mastery_field = _build_mastery_field(self.bot, target.id)
        if mastery_field is None:
            mastery_pages = [[{
                "name": "📊 Thông Thạo",
                "value": "_(Chưa thẩm định Vận Mệnh — dùng `!cham_qua_cau` tại 🔮 Sảnh Thẩm Định.)_",
                "inline": False,
            }]]
        else:
            mastery_pages = _single_field_pages("📊 Thông Thạo", _chunk_lines(mastery_field))
        mastery_section = SoulBookSection(
            key="mastery", label="📊 Thông Thạo", emoji="📊",
            pages=mastery_pages, description=None,
        )

        # ---------------------------------------------------------------
        # 4️⃣ 🪄 Ma Pháp — chunk ANSI đã có sẵn từ _build_magic_field_chunks(), mỗi
        # chunk = 1 trang.
        # ---------------------------------------------------------------
        magic_chunks = _build_magic_field_chunks(self.bot, target.id)
        magic_pages = _single_field_pages("🪄 Ma Pháp", magic_chunks)
        magic_section = SoulBookSection(
            key="magic", label="🪄 Ma Pháp", emoji="🪄",
            pages=magic_pages, description=None,
        )

        # ---------------------------------------------------------------
        # 5️⃣ 🙏 Chúc Phúc — GỘP Chúc Phúc Sinner + Chúc Phúc Nữ Thần, chunk theo dòng.
        # ---------------------------------------------------------------
        blessing_lines = [data["blessing"]]
        if data["magic_blessing_lines"]:
            blessing_lines.extend(data["magic_blessing_lines"])
        blessing_pages = _single_field_pages("🙏 Chúc Phúc", _chunk_lines("\n".join(blessing_lines)))
        blessing_section = SoulBookSection(
            key="blessing", label="🙏 Chúc Phúc", emoji="🙏",
            pages=blessing_pages, description=None,
        )

        chronicle_section = SoulBookSection(
            key="chronicle", label="📜 Biên Niên Sử", emoji="📜",
            pages=_single_field_pages(
                "📜 Biên Niên Sử", _build_chronicle_chunks(self.bot, name_of=_member_name),
            ),
            description=f"🕰️ Hôm nay: **{chronicle.today_text(self.bot)}**",
        )

        # 🎒 Trang Bị chỉ mở được qua CHÍNH Hồn Thư của người gõ lệnh — xem Hồn Thư
        # người khác (member=...) KHÔNG được kèm quyền sửa Trang Bị của họ.
        equipment_owner = target if target.id == ctx.author.id else None
        view = SoulBookView(
            viewer=ctx.author,
            sections=[overview_section, skills_section, mastery_section, magic_section, blessing_section, chronicle_section],
            thumbnail_url=target.display_avatar.url,
            title=f"📖 Hồn Thư — {target.display_name}",
            bot=self.bot, equipment_owner=equipment_owner,
        )
        msg = await ctx.send(embed=view.build_embed(), view=view)
        view.message = msg

    # ---------------------------------------------------------------
    @commands.command(
        name="nga_quy_set",
        help="[Admin] Gán/gỡ chủng tộc 👻 Ngạ Quỷ cho 1 người chơi trong Hồn Thư. Cú pháp: !nga_quy_set @người true/false",
    )
    @commands.has_permissions(administrator=True)
    async def nga_quy_set(self, ctx: commands.Context, user: discord.Member, value: bool):
        soul_book.set_nga_quy(self.bot, user.id, value)
        save_state(self.bot)
        verb = "gán" if value else "gỡ"
        await ctx.send(f"✅ Đã {verb} chủng tộc 👻 **Ngạ Quỷ** cho {user.mention}.")

    @nga_quy_set.error
    async def _on_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("❌ Chỉ **Admin** mới dùng được lệnh này.", ephemeral=True)
            return
        raise error


async def setup(bot):
    await bot.add_cog(SoulBookCog(bot))