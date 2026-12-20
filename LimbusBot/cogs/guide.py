"""cogs/guide.py

Lệnh `/guide` — CẨM NANG TỔNG HỢP cho server MỚI/người chơi MỚI: liệt kê TOÀN BỘ cụm
tính năng bot đang có (cấu trúc lệnh, cách gõ, prefix `!` hay Slash `/`) VÀ 1 mục riêng
dành cho Admin (cấu hình role/kênh, quản trị chung) — để cả người chơi lẫn Admin từ
1 server KHÁC mang bot qua vẫn biết đường dùng ngay, không phải dò từng Cog.

THAY THẾ HOÀN TOÀN `cogs/help.py` cũ (liệt kê thô từng Skill theo từng Id — vẫn hữu ích
nhưng KHÔNG giúp người mới hiểu "bot có những gì / gõ lệnh kiểu gì") — main.py không
còn nạp "cogs.help" nữa kể từ bản này. Muốn xem CHI TIẾT Skill/Id như `/help` cũ, dùng
`/guide` mục "🪪 Id & Kỹ Năng" (dẫn thẳng người chơi qua đúng lệnh `/help_skills`, TÊN
MỚI của lệnh cũ — xem cogs/help.py, CHỈ đổi tên lệnh, KHÔNG đổi logic).

CẤU TRÚC — 1 Select Menu chọn TRANG (category), mỗi trang build 1 embed riêng, giống
tinh thần GuideView của cogs/start.py nhưng dùng dropdown thay vì Next/Prev vì số trang
nhiều hơn hẳn (14 trang, Prev/Next sẽ quá dài để bấm tới đúng trang cần).

Ai cũng gõ được `/guide` (không giới hạn quyền) — trang "🛠️ Admin — Cấu Hình Server" và
"🛠️ Admin — Quản Trị Chung" VẪN hiện được cho MỌI người xem (để biết bot CÓ những lệnh
Admin nào mà hỏi đúng người có quyền), nhưng bản thân các lệnh đó vẫn tự chặn quyền
(has_permissions/is_owner) như từ trước giờ — trang guide chỉ là danh mục tra cứu, không
cấp quyền gì thêm.
"""
import discord
from discord.ext import commands

COLOR_GUIDE = 0x2ECC71


# =================================================================
# NỘI DUNG TỪNG TRANG — sửa/thêm ở đây khi có lệnh mới, KHÔNG cần đụng phần View bên dưới.
# Mỗi trang: (emoji_key, tiêu_đề, [ (tên_field, nội_dung), ... ])
# =================================================================
def _page_bat_dau() -> list[tuple[str, str]]:
    return [
        (
            "1️⃣ Trang Bị Danh Tính (Id)",
            "`/equip <tên id>` — bắt buộc trước khi vào BẤT KỲ trận nào (PvP/Dungeon/Đấu Ma Pháp).\n"
            "`/id` — xem trạng thái Id đang trang bị (HP/Sanity/biến đổi nội tại nếu có).\n"
            "`/id_info <tên id>` — tra stat/Skill của BẤT KỲ Id nào, KHÔNG cần trang bị trước "
            "(xem trước trước khi quyết định `/equip`). Với **Boss Id** (Rien, Don, QoH Don, Sword Rodion, Shi Faust, "
            "Ryōshū, Mortenax, Rodion) còn hiện thêm **📘 Hướng dẫn đánh** theo bộ kit trong Dungeon — xem mục **Boss Id** ở `/guide`.\n"
            "`/collection [@người]` — xem lại Bộ Sưu Tập Id đã roll trúng Gacha/được cấp (để trống "
            "= xem của chính bạn).\n"
            "`/help_skills` — xem chi tiết TOÀN BỘ Skill của mọi Id (đây là lệnh `/help` cũ, đổi tên)."
        ),
        (
            "2️⃣ Hồ Sơ Nhập Môn Tương Tác",
            "`/start` — hồ sơ hướng dẫn từng bước bằng nút bấm (Trang Bị → Khai Chiến → Xúc Xắc → "
            "E.G.O → Kết Quả), phù hợp cho người CHƯA từng chơi bao giờ."
        ),
        (
            "3️⃣ Tiền Tệ & Cấp Độ",
            "`/balance` — xem Lunacy / Vé Quay / EnkE.\n"
            "`/hon_thu` — Hồn Thư: xem Level RIÊNG THEO USER, buff stat theo Chức Nghiệp.\n"
            "Lunacy nạp tay qua Admin (`/give_lunacy`), quy đổi từ ₡ UnbelievaBoat — xem `/gacha_rates`."
        ),
    ]


def _page_pvp_dungeon() -> list[tuple[str, str]]:
    return [
        (
            "⚔️ PvP 1vs1",
            "`/fight @đối_thủ` — thách đấu, họ bấm Chấp Nhận là vào trận ngay.\n"
            "`/attack` `/block` `/evade` `/skill <tên/số>` `/focus` `/awaken` `/ego <mục tiêu>` — "
            "hành động trong trận.\n"
            "`/result` — xem kết quả lượt vừa rồi. `/surrender` — đầu hàng, xử thua."
        ),
        (
            "🗝️ Hầm Ngục (Dungeon)",
            "`/dungeon teammates:@A @B` — tag KHÔNG giới hạn đồng đội, cả team dồn sát thương "
            "chung vào từng Quái, xuyên tầng vô tận. `/quit` để thoát ngang.\n"
            "Trong Dungeon, `/attack` `/skill` `/clash` `/focus` cần thêm SỐ THỨ TỰ QUÁI ở cuối "
            "(VD `/skill 1 2` = Skill số 1, nhắm Quái số 2).\n"
            "`/dungeon_gifts` — xem E.G.O Gift cả tổ đội đang sở hữu trong lượt hiện tại.\n"
            "`!dungeon_resend_room` — gửi lại sảnh chờ Room nếu nút bấm cũ bị 'chết' sau khi bot restart.\n"
            "`/guide_dungeon` — cẩm nang CHI TIẾT (Ô Hành Động, Stagger, Sanity, E.G.O, Hardcore...)."
        ),
        (
            "🔎 Trinh Sát & Xem Trước",
            "`/clash` — chủ động lao vào Đụng Độ.\n"
            "`/check <hành_động> [target]` — trinh sát khoảng ATK/DEF của Quái/đối thủ (KHÔNG lộ số "
            "thật), chỉ mình bạn thấy.\n"
            "`/nham <hành_động> [target] [skill]` — xem trước khoảng Power Clash dự kiến của BẠN so "
            "với mục tiêu, trước khi quyết định ra đòn."
        ),
        (
            "🎲 Cơ Chế Chung PvP & Dungeon",
            "Ô Hành Động tăng dần theo Turn (trần 12), Clash ăn trọn sát thương, Stagger nhân đôi "
            "dmg khi phá Block bằng Skill — xem đầy đủ ở `/guide_dungeon`."
        ),
    ]


def _page_boss_id() -> list[tuple[str, str]]:
    """Trang "Boss Id": tóm tắt 8 Boss Id ở Dungeon. Chi tiết từng boss: `/id_info <tên id>` (data/boss_guide.py)."""
    try:
        from data.boss_guide import overview_lines, GLOSSARY
    except Exception:   # pragma: no cover — thiếu module thì trang vẫn mở được
        return [("👑 Boss Id", "Không tải được dữ liệu Boss Id. Dùng `/id_info <tên id>` để tra từng id.")]
    out = [
        (
            "👑 Boss Id là gì?",
            "Các Id này **chỉ xuất hiện làm Boss ở Tầng chia hết cho 5** (5, 10, 15...). ⭐ = có **banner Gacha riêng**. "
            "Boss có HP = thẻ ×8, nhiều Ô mỗi lượt (Turn 1: 1 Ô, mỗi Turn +1) và **mạnh dần theo mốc 5 Tầng** — "
            "nhớ ưu tiên phòng **E.G.O** để theo kịp. Gõ `/id_info <tên id>` để xem **thuộc tính, bộ kit, cách đánh** từng boss."
        ),
    ]
    out += overview_lines()
    out.append(("📖 Đọc số liệu", GLOSSARY))
    return out


def _page_duel() -> list[tuple[str, str]]:
    return [
        (
            "🗺️ Đấu Ma Pháp — Bản Đồ Open-World",
            "Chỉ hoạt động ở kênh ĐÃ được đăng ký cho 1 bản đồ (xem `!duel_list_channels`) — Admin "
            "đăng ký bằng `/duel_add_channel`.\n"
            "`!move <hướng/toạ độ>` — di chuyển trên bản đồ, tự kích hoạt né Nước Sâu/hazard.\n"
            "`!vitri` — xem vị trí hiện tại trên bản đồ."
        ),
        (
            "⚔️ Combat Đấu Ma Pháp (prefix `!`)",
            "`!atk` `!duel_block` `!duel_evade` `!duel_focus` `!duel_surrender` — y hệt tinh thần "
            "PvP thường nhưng gắn với vị trí trên bản đồ (khoảng cách ảnh hưởng đòn đánh).\n"
            "`/kynang` `/kynang_list` — Kỹ Năng Cá Nhân (roleplay + combat hệ Thuỷ) đi kèm.\n"
            "`!kynang_list vu_khi` — Skill Vũ Khí (data/weapon_skills.py, tốn Thể Lực THAY Mana, "
            "mở khoá theo Thông Thạo lớp vũ khí đang trang bị, xem `/trang_bi`).\n"
            "🌊 Kiếm sĩ **Thủy Thần Lưu** tự vào Thế Phản khi đánh/thủ — xem trang 🗡️ Kiếm Đạo."
        ),
        (
            "🩸 Thương Tổn (bào Sinh Mệnh Tuần theo thời gian)",
            "Đòn nặng trong Đấu Ma Pháp có thể để lại thương tổn tuỳ VŨ KHÍ đối thủ dùng: chém "
            "(kiếm/đao/rìu...) → 🩸 Chảy Máu · đâm (thương/cung/nỏ...) → 🦠 Nhiễm Trùng · đập "
            "(búa/quyền...) → 🦴 Gãy Xương hoặc 🌀 Chấn Động Não. Vũ khí Phép/tay không không gây. Đòn càng nặng "
            "so với Sinh Mệnh Tuần tối đa thì thương tổn càng nặng (🟡 Nhẹ / 🟠 Vừa / 🔴 Nặng).\n"
            "**Một số chiêu gây thương tổn riêng:** Katana/Rìu/Phi Luân \"rỉ máu\" → Chảy Máu · "
            "Đoản Kiếm tẩm độc → ☠️ Ngộ Độc · chiêu Băng/bão tuyết → 🥶 Hạ Thân Nhiệt · giam nước/"
            "vực sâu → 🌊 Ngạt Nước.\n"
            "Thương tổn **tự bào Sinh Mệnh Tuần theo thời gian thật** (kể cả khi bạn không gõ lệnh "
            "nào), có nguy cơ **tử vong tức thì** ở mức Vừa/Nặng, và **bỏ mặc sẽ biến chứng**: "
            "Chảy Máu → 🩸 Sốc Mất Máu · Nhiễm Trùng → 🧫 Nhiễm Trùng Huyết · Gãy Xương → 🩻 Đa "
            "Chấn Thương · các loại này cuối cùng → 💔 Suy Đa Tạng (bào cực nhanh)."
        ),
        (
            "🌀 Chấn Động Não — Debuff Chiến Đấu",
            "Khác các thương tổn trên: **không biến chứng**, nhưng làm bạn **né kém đi** "
            "(Nhẹ −8 / Vừa −15 / Nặng −25 điểm %) và từ mức Vừa còn **đánh yếu đi** "
            "(sát thương gây ra −8% / −20%). Cộng dồn với debuff Sinh Mệnh Tuần thấp. "
            "Mức Nhẹ có thể tự thuyên giảm nếu nghỉ ngơi; chữa dứt điểm bằng `nghi_ngoi_theo_doi`."
        ),
        (
            "💎 Bệnh Ma Thạch — Nhiễm Từ Đồ Ăn",
            "Không đến từ đòn đánh mà từ **ma lực nhiễm bẩn trong đồ ăn**, tích dần vào 1 thanh tích tụ ẩn trong người:\n"
            "• 🍲 **Nấu ăn** (xem mục 🍲 Nấu Ăn ở trang Kinh Tế & Sinh Tồn): nguyên liệu càng đậm ma lực, món càng hồi nhiều "
            "Mana nhưng càng dễ **nhiễm** (nhìn không phân biệt được, ăn phải mới thấy vị ma lực nồng, tê đầu lưỡi).\n"
            "• 🐀 Giữ nguyên liệu trong Kho lâu ngày → chuột kéo tới làm nhiễm món ăn đang cất.\n"
            "• 🍷 Đồ ăn ở quán cũng có tỉ lệ nhiễm cố định.\n"
            "• 🤰 Người **mang thai** nhiễm nặng nhất, rồi người đang bệnh/yếu, rồi người khoẻ.\n"
            "Thanh tích tụ **tự tan dần theo thời gian** — chỉ ăn đồ nhiễm quá nhiều trong thời gian ngắn mới đầy. "
            "`!nhiem_ma_thach` để tự cảm nhận."
        ),
        (
            "⏳ Ủ Bệnh — Nhiễm Rồi Mới Phát",
            "Thanh đầy nghĩa là **đã nhiễm**, nhưng bệnh chưa phát ngay: ủ ngầm **14 ngày server (≈ 3 ngày thật)** "
            "rồi mới phát Bệnh Ma Thạch. Bot **không báo** bạn đã nhiễm — chỉ có 1 thoáng rùng mình lúc ăn; sang nửa "
            "sau thời gian ủ mới có dấu hiệu mơ hồ (mệt mỏi, ù tai...), rõ dần khi sắp phát.\n"
            "Mức bệnh được **chốt sẵn từ lúc nhiễm**: người khoẻ luôn khởi đầu 🟡 Nhẹ; người đang bệnh/yếu có ~40% "
            "khởi đầu 🟠 Vừa; người mang thai luôn từ Vừa trở lên (~35% là 🔴 Nặng).\n"
            "Đang ủ hoặc đã bệnh mà ăn nhiễm tiếp tới đầy thanh → bệnh **nặng thêm 1 bậc**."
        ),
        (
            "🪨 Hậu Quả & Chữa Ma Thạch",
            "**Hậu quả:** hồi Mana chậm/khoá, trần Mana tụt. Bỏ mặc ~24h sẽ 🪨 **Hoá Đá Ma Thạch** (bào máu nhanh).\n"
            "**Chữa:** liệu trình `hut_ma_luc` của **Bác Sĩ** (nhiều buổi cách nhau ≥30 phút; bỏ bê lâu tiến độ tụt) "
            "**chỉ có tác dụng khi bệnh còn ở mức 🟡 Nhẹ**.\n"
            "Từ 🟠 **Vừa** (bắt đầu kết tinh) trở đi — kể cả Hoá Đá — là **bệnh nan y**, Bác Sĩ bó tay. Cách cứu duy nhất "
            "là **giải độc Thần cấp** (hiện chỉ Admin ban được: `!giai_doc_than_cap`). Vì thế đừng ăn đồ lạ, "
            "và nghi nhiễm thì tìm Bác Sĩ sớm."
        ),
        (
            "🩺 Xem & Chữa Thương Tổn",
            "`!injuries [@người]` — xem thương tổn, lần bào kế tiếp và **thủ thuật cần dùng**. "
            "Tìm Bác Sĩ/Y Tá ở Phòng Khám để chữa — `!treat` hồi máu KHÔNG dừng được thương tổn. "
            "Chết thì Bác Sĩ không cứu được; hồi sinh sẽ xoá sạch thương tổn."
        ),
        (
            "🛂 Giấy Thông Hành",
            "1 số bản đồ (VD 🕳️ Vực Thẳm) yêu cầu role riêng mới bước qua Cổng được — thiếu role "
            "sẽ bị chặn ngay tại cổng, báo rõ cần giấy thông hành nào."
        ),
    ]


def _page_babel() -> list[tuple[str, str]]:
    return [
        (
            "🗼 Đại Mê Cung Babel — Tháp Zenith",
            "`/babel_enter` — vào Tháp (cần đã đi bộ `!move` tới đúng kênh Chân Tháp Zenith trước, "
            "gõ TỪ đúng Post Sảnh Chính). Mỗi tổ đội/tầng được bot tự mở 1 Post riêng.\n"
            "`/babel_leave` — rời Tháp. `/babel_status` — xem tiến độ Tầng hiện tại.\n"
            "`/babel_target <số_thứ_tự>` — chọn quái làm mục tiêu ngắm cho `!atk`/`/kynang`."
        ),
        (
            "⚔️ Combat Trong Tháp",
            "Dùng LẠI đúng bộ lệnh Đấu Ma Pháp (`!atk` `!move` `!thu` `!ne` `!tap` `/kynang`) — "
            "không có lệnh combat riêng cho Babel, tự động nhận diện đang ở trong Tháp. Skill "
            "Vũ Khí (`/kynang <tên skill vũ khí>`) cũng đánh được quái đã `/babel_target`, tầm "
            "đánh (gần/xa) suy theo lớp vũ khí đang cầm.\n"
            "🌊 Kiếm sĩ **Thủy Thần Lưu**: quái phản công trúng bạn sẽ bị phản lại (tối đa 15% máu quái/lần)."
        ),
        (
            "🪨 Nguyên Liệu Quái Vật",
            "Dọn sạch 1 tầng bất kỳ (kể cả tầng thường) có cơ hội rơi Nguyên Liệu cho TỪNG "
            "thành viên tổ đội — Vùng càng sâu (Tháp có 3 Vùng, 1-1000) và tầng càng có Boss "
            "(mid-boss/Boss Giữ Tầng/Boss Vùng/Boss Cuối) thì tỉ lệ/độ hiếm càng cao. Xem "
            "`!nguyen_lieu`, bán lấy Goll bằng `!nguyen_lieu_ban` (mục 🏛️ Hội Mạo Hiểm Giả)."
        ),
        (
            "📦 Danh Sách Nguyên Liệu",
            "🐾 **Móng Vuốt Sắc Bén** (`mong_vuot_sac_ben`) — bán 40 Goll · ma lực 5%\n"
            "💠 **Lõi Ma Thạch Vỡ** (`loi_ma_thach_vo`) — bán 90 Goll · ma lực 35%\n"
            "🐉 **Vảy Quái Không Rõ Nguồn Gốc** (`vay_quai_khong_ro_nguon_goc`) — bán 220 Goll · ma lực 60%\n"
            "🔮 **Tinh Thể Hư Vô** (`tinh_the_hu_vo`) — bán 600 Goll · ma lực 90%\n"
            "*Ma lực càng cao thì món nấu hồi Mana càng nhiều nhưng càng dễ nhiễm. "
            "Nhiệm vụ Vàng rơi 🐾/💠, Bạch Kim rơi 🐉/🔮; Tháp Zenith rơi theo Vùng và tầng Boss.*"
        ),
    ]


def _page_gacha() -> list[tuple[str, str]]:
    return [
        (
            "🎰 Faust System (Gacha)",
            "`/gacha` — mở bảng điều khiển: chọn Banner, Roll x1/x10, Spark.\n"
            "`/gacha_rates [banner]` — xem tỉ lệ cơ bản.\n"
            "`/gacha_spark <banner>` — đổi thẳng id Rate-Up khi đủ 200 lượt Spark, MIỄN PHÍ."
        ),
        (
            "🧩 Mảnh Vỡ & Đổi Thưởng",
            "`/shards` — xem Mảnh Vỡ theo từng Sinner.\n"
            "`/shard_exchange <sinner> <số_lượng>` — đổi Mảnh Vỡ lấy Lunacy (1 Mảnh Vỡ = 10 Lunacy)."
        ),
    ]


def _page_economy() -> list[tuple[str, str]]:
    return [
        (
            "🍗💧 Đói & Khát",
            "Tự trừ theo THỜI GIAN THẬT (Khát cạn nhanh gấp đôi Đói) — xem trạng thái qua lệnh của "
            "Quán (`!give` Chủ Quán tặng đồ ăn/uống)."
        ),
        (
            "🍺 Quán Xá",
            "`!give <quán> <món> @người` — CHỈ Chủ Quán (role riêng/quán) hoặc Admin dùng được, "
            "tặng đồ ăn/uống hồi Đói/Khát cho khách."
        ),
        (
            "🍲 Nấu Ăn (Nguyên Liệu Quái Vật)",
            "`!cong_thuc` — xem công thức kèm số nguyên liệu bạn đang có (✅ đủ / ❌ thiếu).\n"
            "`!che_bien <món> [số_lần]` — nấu (tối đa 10 lần/lệnh, VD `!che_bien tra_vay_quai 3`): trừ Nguyên Liệu "
            "Quái Vật trong Kho (`!nguyen_lieu`; rơi từ Tháp Zenith và nhiệm vụ Hội Mạo Hiểm Giả), món cất vào "
            "**Túi Đồ**. Thiếu nguyên liệu bot báo còn thiếu gì.\n"
            "Dùng món: `/dung che_bien <món>` để ăn · `/dut` để đút người khác · `/tui_do_an` để xem Túi. "
            "Món hồi Đói/Khát, phần lớn còn **hồi % Mana**.\n"
            "⚠️ Nguyên liệu càng đậm ma lực, món càng hồi nhiều Mana nhưng càng dễ **nhiễm ngầm**. Nồi nấu toả ánh "
            "tím/xanh là dấu hiệu nguyên liệu đậm ma lực. Giữ nguyên liệu lâu thì 🐀 chuột phá làm nhiễm món đang cất. "
            "Chi tiết hậu quả: mục 💎 Bệnh Ma Thạch ở trang 🗺️ Đấu Ma Pháp."
        ),
        (
            "📜 Công Thức Hiện Có",
            "🍖 `thit_nuong_mong_vuot` — 2× 🐾 Móng Vuốt Sắc Bén → 1 phần · 🍗+30 · gần như không ma lực\n"
            "🍲 `canh_ham_loi_ma_thach` — 1× 💠 Lõi Ma Thạch Vỡ + 1× 🐾 Móng Vuốt Sắc Bén → 2 phần · 🍗+30 💧+25 · 🔷+10% Mana\n"
            "🍵 `tra_vay_quai` — 1× 🐉 Vảy Quái Không Rõ Nguồn Gốc → 2 phần · 🍗+10 💧+40 · 🔷+15% Mana\n"
            "🍛 `com_chien_vay_quai` — 1× 🐉 Vảy Quái Không Rõ Nguồn Gốc + 1× 🐾 Móng Vuốt Sắc Bén → 2 phần · 🍗+50 💧+10 · 🔷+12% Mana\n"
            "✨ `com_tinh_the_hu_vo` — 1× 🔮 Tinh Thể Hư Vô + 1× 💠 Lõi Ma Thạch Vỡ → 2 phần · 🍗+60 💧+40 · 🔷+35% Mana "
            "(hồi cực mạnh, cũng cực dễ nhiễm)\n"
            "*Danh sách đầy đủ: xem `!cong_thuc`.*"
        ),
        (
            "⚕️ Phòng Khám — Hồi Máu",
            "`!treat <phòng_khám> @bệnh_nhân` — Bác Sĩ/Y Tá (role riêng/phòng khám) điều trị Sinh "
            "Mệnh Tuần — mức độ chấn thương bot TỰ suy ra theo % HP hiện tại, không tự chọn được. "
            "Chỉ HỒI máu, không dừng được thương tổn đang bào (xem mục bên dưới)."
        ),
        (
            "🩺 Phòng Khám — Chữa Thương Tổn (Bác Sĩ/Y Tá)",
            "`!injuries @bệnh_nhân` — chẩn đoán: xem thương tổn, mức độ và mã thủ thuật cần dùng.\n"
            "`!treat_injury <phòng_khám> <thủ_thuật> @bệnh_nhân` — chữa dứt điểm ĐÚNG 1 loại, "
            "dùng sai thủ thuật bot sẽ gợi ý lại. Càng nặng càng dễ thất bại (thất bại = vẫn "
            "tiếp tục bào máu, thử lại được).\n"
            "Không tự chữa cho chính mình, không cứu được người đã chết. Chữa sớm — biến chứng "
            "(Sốc Mất Máu, Nhiễm Trùng Huyết, Suy Đa Tạng) nguy hiểm và khó chữa hơn nhiều."
        ),
        (
            "🩹 Thủ thuật — Y Tá + Bác Sĩ đều làm được",
            "`cam_mau` — 🩸 Chảy Máu\n"
            "`khang_sinh` — 🦠 Nhiễm Trùng\n"
            "`nan_xuong` — 🦴 Gãy Xương\n"
            "`nghi_ngoi_theo_doi` — 🌀 Chấn Động Não\n"
            "`giai_doc` — ☠️ Ngộ Độc\n"
            "`u_am_hoi_nhiet` — 🥶 Hạ Thân Nhiệt\n"
            "`dieu_tri_bong` — 🔥 Bỏng"
        ),
        (
            "⚕️ Thủ thuật — CHỈ Bác Sĩ (cấp cứu)",
            "`co_dinh_chan_thuong` — 🩻 Đa Chấn Thương\n"
            "`dieu_tri_benh` — 🤒 Bệnh (Sốt/Viêm Phổi)\n"
            "`hut_ma_luc` — 💎 Bệnh Ma Thạch (liệu trình dài, CHỈ mức Nhẹ)\n"
            "`giai_ma_thach_cap_cuu` — 🪨 Hoá Đá Ma Thạch (nan y — xem mục Bệnh Ma Thạch)\n"
            "`hoi_suc_ho_hap` — 🌊 Ngạt Nước\n"
            "`chong_soc_dien` — ⚡ Điện Giật\n"
            "`truyen_dich_mau` — 🩸 Sốc Mất Máu\n"
            "`khang_sinh_tinh_mach` — 🧫 Nhiễm Trùng Huyết\n"
            "`hoi_suc_tich_cuc` — 💔 Suy Đa Tạng (khó nhất)\n"
            "*Hiện chưa có chiêu nào gây 🔥 Bỏng / ⚡ Điện Giật — chờ Skill Lửa/Sét vào Đấu Ma Pháp.*"
        ),
        (
            "🍺 Xem Quán/Món (Ai cũng dùng được)",
            "`/shops` — xem danh sách toàn bộ quán hiện có.\n"
            "`/menu <quán>` — xem menu chi tiết 1 quán.\n"
            "`/hunger_thirst` — xem thanh Đói/Khát hiện tại (dùng được kể cả đang bị khoá).\n"
            "`/tui_do_an` — xem Túi Đồ ăn/uống đang có (dùng được kể cả đang bị khoá).\n"
            "`/dut <quán> <món> @người [số_lượng]` — đút món từ Túi Đồ CỦA BẠN cho người khác."
        ),
        (
            "🎒 Kho Đồ & Cổ Vật",
            "`/inventory` — xem Cổ Vật nhặt được từ Room Sự Kiện Dungeon.\n"
            "`/use_item <item>` — dùng 1 Cổ Vật (hồi HP/Sanity/Power tuỳ loại)."
        ),
        (
            "💀 Hardcore Mode — Sinh Mệnh Tuần",
            "100 điểm/tuần, mất 25 mỗi lần tử trận Dungeon (KHÔNG tính chết PvP thường). Cạn hẳn "
            "= khoá gần như mọi lệnh tới tuần sau. `/hardcore_hp` — xem còn lại bao nhiêu. "
            "Thương tổn từ Đấu Ma Pháp (`!injuries`) cũng bào Sinh Mệnh Tuần và có thể giết bạn."
        ),
    ]


def _page_lcorp() -> list[tuple[str, str]]:
    return [
        (
            "🏢 L Corp — Bắt Giữ & Quản Thúc Dị Thường",
            "`/lcorp_list` — xem hồ sơ Dị Thường đang quản thúc (theo đúng Cấp Bậc bạn có).\n"
            "`/lcorp_assign` — nhận việc vào 1 trong 4 nhóm: Instinct/Insight/Attachment/Repression."
        ),
        (
            "🛠️ Hành Động Chủ Động",
            "`/lcorp_feed` (Instinct) · `/lcorp_survey` (Insight) · `/lcorp_bond` (Attachment) · "
            "`/lcorp_suppress` (Repression) — mỗi lệnh cần ĐANG đứng đúng nhóm việc đó."
        ),
        (
            "📋 Nhân Viên & Đức Hạnh",
            "`/lcorp_employee [@ai_đó]` — xem 4 chỉ số Đức Hạnh (Fortitude/Prudence/Temperance/"
            "Justice). `!lcorp_employee_list` — danh sách toàn bộ nhân viên theo Cấp Bậc."
        ),
        (
            "🔓 Nạn Nhân Bị Giam (Captive)",
            "`/lcorp_break_free` — CHỈ dùng được TRONG Thread giam của chính mình, cố vùng vẫy "
            "thoát ngục sớm hơn tốc độ hồi phục nền."
        ),
        (
            "🎁 E.G.O Gift",
            "`/lcorp_ego_gift_buy` — mua 1 E.G.O Gift bằng EnkE.\n"
            "`/lcorp_ego_gift_inventory` — xem Gift đã mua nhưng chưa dùng.\n"
            "`/lcorp_ego_gift_use` — dùng 1 Gift vào tổ đội Dungeon đang diễn ra.\n"
            "`/lcorp_ego_gift_give @người` — tặng lại 1 Gift chưa dùng cho người khác."
        ),
    ]


def _page_apoc() -> list[tuple[str, str]]:
    return [
        (
            "🌋 Đợt Tràn Ô Nhiễm",
            "Quái tự lan vào kênh thông báo chính + pool kênh Admin đăng ký "
            "(`/apoc_add_channel`) mỗi khi có Đợt Spawn — combat dùng chung bộ lệnh PvE Dungeon.\n"
            "`/apoc_status` — xem Đợt Spawn đang diễn ra (nếu có) ở kênh này.\n"
            "`/apoc_engage` — tham chiến ngay ở kênh đang có quái lan vào.\n"
            "`/apoc_flee` — rút lui khỏi trận đang tham chiến."
        ),
        (
            "☣️ Chế Độ Ăn Mòn (Corrosion)",
            "`/corrosion_status` — xem tiến độ KPI lây nhiễm hôm nay + giáp hiện có (dùng được kể "
            "cả đang bị khoá).\n"
            "`/corrosion_mode` — đổi/xem Chế Độ AI-Roleplay khi đang Ăn Mòn.\n"
            "`!corrosion_leaderboard` — bảng xếp hạng lây nhiễm.\n"
            "`/corrosion_squad @thực_thể_Ăn_Mòn teammates:@A @B` — rủ thêm đồng đội cùng đấu 1 "
            "thực thể Ăn Mòn ngoài Dungeon (Hội Đồng Fixer)."
        ),
        (
            "🛠️ Fixer",
            "`/fixer_trial_claim` — hoàn thành thử thách để nhận Chứng Chỉ + role Fixer Grade.\n"
            "`/fixer_quest` — xem Quest cá nhân. `/pray` — Cầu Nguyện (cần role Tín Đồ)."
        ),
    ]


def _page_guildhall() -> list[tuple[str, str]]:
    return [
        (
            "🏛️ Vào & Di Chuyển",
            "`/guildhall_enter` — bước qua Cổng, vào thẳng Đại Sảnh (cần Admin đã "
            "`/guildhall_setup` trước cho server này).\n"
            "`!move <hướng> <số_bước>` — di chuyển trong khu vực đang đứng (dùng CHUNG lệnh với "
            "Đấu Ma Pháp, tự nhận diện đang ở Thread Hội Mạo Hiểm Giả).\n"
            "`!vitri` — xem vị trí/khu vực hiện tại (cũng dùng chung lệnh)."
        ),
        (
            "🪪 Thẻ Mạo Hiểm Giả (Cấp Bậc)",
            "`!hmh_dangky` — [Tại 🗂️ Quầy Tiếp Tân] đăng ký làm Mạo Hiểm Giả, bắt đầu từ Hạng Đá.\n"
            "`!hmh_the [@người]` — xem Thẻ (hạng hiện tại + điều kiện lên hạng kế), để trống = xem của bạn. "
            "Thẻ này cũng có trong `/hon_thu` (Hồn Thư).\n"
            "`!hmh_thang_hang` — [Tại 🗂️ Quầy Tiếp Tân] xin xét duyệt thăng hạng nếu đã đủ điều kiện.\n"
            "9 hạng: Đá → Đồng → Sắt/Thép → Bạc → Vàng (tích luỹ nhiệm vụ thành công + Đột Phá) → "
            "Bạch Kim → Mithril → Orichalcum (dọn sạch từng Vùng Tháp Zenith, `/babel_enter`) → "
            "Cứu Thế (KHÔNG lên tự động, chỉ Admin đặc cách)."
        ),
        (
            "🪙 Tiền Goll (RIÊNG, KHÔNG chung Lunacy/Vé Quay)",
            "`/goll_vi [@người]` — xem số dư Goll (4 mệnh giá: Đồng/Bạc/Vàng/Bạch Kim).\n"
            "`!hmh_giao_dich` — xem tỉ giá quy đổi Goll ↔ cost (UnbelievaBoat) — CHỈ tham "
            "khảo, đổi tay qua Admin, bot không tự cộng/trừ cost thật."
        ),
        (
            "📜 Bảng Nhiệm Vụ",
            "`/guildhall_nhiemvu` — xem toàn bộ nhiệm vụ theo hạng Đồng/Bạc/Vàng/Bạch Kim, "
            "và nhiệm vụ bạn đang làm (nếu có).\n"
            "`/guildhall_nhan_nhiemvu <quest_key>` — nhận 1 nhiệm vụ (chỉ giữ được 1 lúc).\n"
            "`/guildhall_nop_nhiemvu` — nộp khi đã đủ giờ, roll thành/bại theo hạng (nộp thành công "
            "cũng tự tính vào tiến độ thăng hạng ở Thẻ Mạo Hiểm Giả).\n"
            "`/guildhall_huy_nhiemvu` — huỷ ngang, KHÔNG phạt gì."
        ),
        (
            "🔑 Kho Vật Tư & Nguyên Liệu Quái Vật",
            "`/guildhall_kho` — xem Kho Vật Tư (đồ ăn/uống đổi Goll, hồi Đói/Khát).\n"
            "`/guildhall_mua <item>` — mua 1 món (phải đứng đúng khu Kho Vật Tư).\n"
            "`!nguyen_lieu` — xem Kho Nguyên Liệu Quái Vật (rơi từ nhiệm vụ Vàng/Bạch Kim và Tháp Zenith).\n"
            "`!nguyen_lieu_ban <key> [số_lượng]` — bán nguyên liệu lấy Goll (VD `!nguyen_lieu_ban loi_ma_thach_vo 3`; key xem mục 📦 Danh Sách Nguyên Liệu ở trang Tháp Zenith)."
        ),
        (
            "💬 Chat Trong Hội",
            "Trong các khu có NPC, chat thường là nói chuyện nhập vai với NPC (nhận/nộp nhiệm vụ cũng "
            "qua NPC). Gõ chính xác `vị trí`, `xem thương tổn`... thì bot chạy lệnh xem luôn; việc khác "
            "(ăn uống, chữa bệnh...) dùng `!lenh <câu>` — xem trang **Ra Lệnh Bằng Chat**."
        ),
    ]


def _page_lenh() -> list[tuple[str, str]]:
    return [
        (
            "💬 Điều Khiển Bằng Câu Chữ (AI)",
            "`/lenh <câu>` hoặc `!lenh <câu>` — gõ câu tự nhiên, AI dịch thành tối đa **4 bước** "
            "rồi bot chạy đúng các lệnh thật cho bạn (câu tối đa 300 ký tự).\n"
            "VD: `!lenh chạy tới con gần nhất rồi dùng Thuỷ Cầu` · `!lenh tụ lực rồi đánh @Nam` · "
            "`!lenh ăn 3 set đại gia` · `!lenh xem thương tổn`\n"
            "AI chỉ ĐỀ XUẤT — Mana, tầm đánh, Choáng/Đóng Băng, quyền hạn... vẫn do lệnh gốc kiểm tra "
            "như khi gõ tay."
        ),
        (
            "🧭 Làm Được Việc Gì",
            "⚔️ **Chiến đấu / di chuyển** (🗼 Tháp Zenith, 🎯 Sân Tập, ⚔️ Đấu Ma Pháp): dùng skill "
            "(chỉ skill BẠN đang có), đánh thường, Thế Thủ, Né Tránh, Tụ Lực, đi theo hướng, đi tới gần "
            "mục tiêu, chọn mục tiêu ngắm (chỉ trong Tháp). Mục tiêu nói kiểu \"con gần nhất\", "
            "\"con yếu nhất\" cũng hiểu; trong PvP hãy @tag người bị đánh.\n"
            "🍗 **Đời sống** (kênh nào cũng được): ăn/uống, đút, nấu ăn, mặc/cởi trang bị, mua Kho Vật Tư, "
            "và XEM thông tin (vị trí, Đói/Khát, Túi Đồ, thương tổn, nhiễm ma lực, Hồn Thư...).\n"
            "👑 **Ngai Vàng** (Cấp 7): xem bảng ghế thần, chỉ định kế vị, nhường danh hiệu Bắc Thần, mở thêm ghế, thoái vị "
            "(`!ngai_vang`, `!than_ke_vi`, `!than_nhuong`, `!than_mo_ghe`, `!than_thoai_vi`).\n"
            "⚕️ **Bác Sĩ/Y Tá**: `!lenh chữa cho @Kim` — AI đọc hồ sơ thương tổn THẬT của bệnh nhân để "
            "chọn đúng thủ thuật. Bệnh nan y (Ma Thạch từ mức Vừa, Hoá Đá) thì báo bó tay."
        ),
        (
            "🤖 Chế Độ Tự Động (chat thường, khỏi gõ lệnh)",
            "`!lenh_auto on` / `!lenh_auto off` — bật/tắt riêng cho từng người, MẶC ĐỊNH TẮT "
            "(`!lenh_auto` không tham số = xem trạng thái).\n"
            "Khi BẬT, câu chat giống mệnh lệnh (từ hành động, tên skill của bạn, ăn/uống, mặc đồ, hoặc cụm "
            "lệnh như \"xem thương tổn\", \"chế biến\"...) sẽ tự được dịch và chạy. Câu không giống mệnh "
            "lệnh thì bot im lặng.\n"
            "Đấu Ma Pháp chiến đấu chỉ tự chạy ở kênh có bản đồ Vị Trí."
        ),
        (
            "🏛️ Trong Kênh Có NPC (Hội Mạo Hiểm Giả)",
            "Kênh gắn NPC thì chat thường là NÓI CHUYỆN nhập vai với NPC. Riêng câu **chính xác** là 1 lệnh "
            "XEM — VD `vị trí`, `xem thương tổn`, `xem nhiễm ma lực`, `xem thanh đói khát` — bot chạy thẳng "
            "lệnh đó (cần đang BẬT `!lenh_auto`), NPC không đáp.\n"
            "Muốn ăn uống, mặc đồ, chữa bệnh... trong kênh NPC thì gõ `!lenh <câu>`. Nhận/nộp nhiệm vụ, "
            "xem bảng nhiệm vụ, kho, tỉ giá: cứ nói chuyện với NPC như bình thường."
        ),
        (
            "⛔ Giới Hạn",
            "• Lệnh làm thay đổi trạng thái (ăn/dùng đồ, mua, bán, nhận việc...) được hỏi lại bằng nút "
            "**Xác nhận / Huỷ** — 30 giây không bấm là huỷ. Lệnh chỉ XEM thì chạy luôn.\n"
            "• Câu chat thường không phải mệnh lệnh → bot không làm gì.\n"
            "• Nhắc skill bạn không có → bỏ qua bước đó.\n"
            "• 1 bước bị từ chối (hết Mana, Choáng, bị chặn đường...) → **dừng cả chuỗi**.\n"
            "• Mỗi người cách nhau 2 giây giữa 2 câu; đang chạy dở chuỗi thì câu mới bị bỏ qua.\n"
            "• AI hết quota/lỗi → bot báo, dùng lệnh thường `!kynang` `!atk` `!thu` `!ne` `!tap` `!move`."
        ),
    ]


def _page_kiem_dao() -> list[tuple[str, str]]:
    return [
        (
            "🗡️ Kiếm Đạo Là Gì",
            "**Con Đường Kiếm Sĩ** — luyện kiếm thuật qua **7 Cấp**. Hiện đã mở **Cấp 1 → Cấp 7**. "
            "Cấp 1–3 ở trang này, **Cấp 4–5: trang Siêu & Vương**, **Cấp 6: trang Thánh Cấp**, **Cấp 7: trang Thần Cấp**.\n"
            "Mở bằng `/hon_thu` → chọn **🗡️ Kiếm Đạo**. Áp dụng cho 5 trường phái: Trường Kiếm, Đại Kiếm, "
            "Katana, Rapier, Đoản Kiếm.\n"
            "• **Cấp tính RIÊNG từng trường phái**: Trung Cấp ở Katana vẫn có thể còn Sơ Cấp ở Rapier.\n"
            "• Lần đầu mở, bạn được roll **Thiên Phú** (tốc độ tiến bộ) và **Kiểu Học** — cố định mãi về sau."
        ),
        (
            "🏋️ Luyện Tập & Nguồn Học",
            "Bấm **⚔️ Luyện Tập**: mỗi buổi tốn Đói/Khát và **💪 Thể Lực (25% Thể Lực tối đa, ít nhất 1)**, có thời gian "
            "nghỉ giữa 2 buổi. Không đủ Thể Lực thì **không luyện được** — chờ Thể Lực hồi (tự luyện sẽ tự nghỉ rồi luyện "
            "tiếp). Buổi luyện cộng "
            "**Điểm** (để lên cấp) và **EXP Thông Thạo** vũ khí. Công sức của bạn được rải lên các **trụ cột** "
            "của cấp đó; mỗi trường phái có hướng đi đúng riêng (ẨN — hãy tự mò).\n"
            "📜 **Nguồn học** (nút *Đổi Nguồn Học*): **Tự luyện** (chọn 1 trụ cột để dồn), **Thầy NPC** "
            "(đóng học phí Goll, cần đủ Level), hoặc 🤝 **Học Từ Người Đi Trước** (giáo án của người chơi khác, "
            "họ phải đồng ý). Đổi nguồn phải chờ cooldown + luyện đủ số buổi, và chịu thời gian thích nghi.\n"
            "🧾 **Đúc Kết Giáo Án**: biến công sức của bạn thành giáo án để truyền lại (giáo án phải đủ độ chín, "
            "mỗi người dạy số học trò có hạn)."
        ),
        (
            "🥋 Cấp 2 — Trung Cấp (Hình Thái Thành Thục)",
            "Cần **6000 điểm**. 4 trụ cột: Kỹ Thuật Liên Hoàn · Đọc Thế Địch · Giao Đấu Thực Địa · Vô Niệm.\n"
            "Đạt Trung Cấp = đủ tư cách xin vào đội Kỵ Sĩ / làm mạo hiểm giả tự do.\n"
            "🌀 **Ma Pháp Kiếm Kỹ (MPKK)** — bọc ma lực quanh thân, tăng sức mạnh và tốc độ. Không có nút bấm: "
            "nó **thức tỉnh bằng bản năng** sau thời gian luyện dài, có khi bừng tỉnh bất ngờ giữa buổi tập "
            "(luyện theo bản năng / thực chiến thì nhanh hơn). **Lượng Mana KHÔNG giúp thức tỉnh**, mana chỉ "
            "quyết định bạn duy trì MPKK được bao lâu.\n"
            "🪨 Hiếm có người mang **thể chất bài xích**: ma lực không bao bọc được thân thể → kiếm thuật vẫn "
            "tiến bộ nhưng **dừng mãi ở Trung Cấp**."
        ),
        (
            "🌀 MPKK Trong Chiến Đấu",
            "• Khi bật: **×1.3 sát thương** và **×1.3 tốc độ** (tính cho cả sát thương vũ khí, kể cả hai thanh "
            "của Song Kiếm).\n"
            "• Mỗi đòn trừ **2% trần Mana**; cần mana còn **≥ 10% trần** mới bật được. Không đủ → đòn vẫn đánh "
            "thường, không có MPKK.\n"
            "• Áp dụng cho Đánh Thường và skill **kiếm kỹ** (Ma Nộm, Tháp, đấu). **Skill phép** (có nguyên tố) "
            "không dùng MPKK khi cầm kiếm.\n"
            "• Mỗi đòn dùng được MPKK cũng là lúc bạn \"chứng minh đã vận dụng được\" (điều kiện thăng cấp)."
        ),
        (
            "🎓 Thăng Lên Cấp 3 — Điều Kiện",
            "Cần đủ **cả ba**:\n"
            "1️⃣ Luyện chín Trung Cấp (đủ điểm)\n"
            "2️⃣ Đã thức tỉnh MPKK\n"
            "3️⃣ **Dùng MPKK trong ít nhất một đòn thực chiến** (đánh bất kỳ đòn nào bằng vũ khí thuộc trường "
            "phái đó khi mana ≥ 10% trần)\n"
            "Đủ rồi thì nút **🌀 Thăng Thượng Cấp** trong Kiếm Đạo sáng lên — bấm để chọn **lưu phái**. "
            "Trang Kiếm Đạo cũng hiện danh sách điều kiện ✅/❌ để bạn biết còn thiếu gì.\n"
            "Chưa đủ điều kiện mà dùng Item Timeskip: bot sẽ dừng lại nhắc bạn chọn lưu phái trước."
        ),
        (
            "⚜️ Cấp 3 — Thượng Cấp (Lưu Phái)",
            "Cần **3300 điểm** để luyện chín một lưu phái. 5 trụ cột: Thể Lực Ma Kiếm · Bước Tiến · Chuỗi Liên "
            "Hoàn · Vô Niệm · Tuyệt Kỹ Lưu Phái. Mỗi lưu phái cộng một đặc trưng chiến đấu:\n"
            "⚔️ **Kiếm Thần** — \"tấn công là phòng thủ\": thêm sát thương và tốc độ.\n"
            "🌊 **Thủy Thần** — né tốt hơn, tự vào **Thế Phản** khi ra đòn/thủ (xem mục bên dưới).\n"
            "🌌 **Bắc Thần** — thực dụng, **tiết kiệm Thể Lực**, nối chiêu liền mạch hơn.\n"
            "Luyện chín lưu phái hiện tại rồi mới được **Học Lưu Phái Mới** (tối đa 3, kiểu Paul). Lưu phái mới "
            "bắt đầu lại từ 0 điểm; lưu phái cũ vẫn giữ, skill của nó vẫn dùng được và còn cho một phần thưởng "
            "chiến đấu nhỏ.\n"
            "Thầy NPC Cấp 3 dạy theo lưu phái, đòi Level cao (40–50) và học phí lớn."
        ),
        (
            "🌊 Thủy Thần — Thế Phản",
            "Cầm loại kiếm đã học Thủy Thần thì bạn **tự vào Thế Phản** mỗi khi: Đánh Thường (`!atk`) · Thế Thủ (`!thu`) · "
            "Né Tránh (`!ne`) · dùng bất kỳ skill vũ khí kiếm (`/kynang`). Không tốn thêm lượt hay Thể Lực.\n"
            "• Thế Thủ/Né Tránh phản mạnh hơn Đánh Thường; skill **Tuyệt Kỹ** (Lv.24) và **Bí Truyền** (Lv.30) phản mạnh nhất, "
            "kèm hiệu ứng mù/choáng.\n"
            "**Cách hoạt động:** sau khi bạn ra đòn (trúng hay không đều được), đòn **gây sát thương đầu tiên** nhắm vào bạn "
            "— từ người chơi hay quái Tháp — bị **phản lại một phần sát thương bạn nhận**. Chỉ phản **một lần**; đòn bị "
            "né/chặn hết hoặc khiên nuốt hết thì thế phản vẫn còn.\n"
            "• PvP: trừ thẳng HP kẻ tấn công, không qua giáp/khiên. Tháp: bỏ qua DEF quái, tối đa **15% máu quái** mỗi lần; "
            "đòn hạ bạn về 0 thì không phản được.\n"
            "• Luyện/thành thục Thủy Thần càng cao, thế phản càng mạnh (trần 80% sát thương nhận).\n"
            "• Tính theo **từng loại kiếm** đã học Thủy Thần. Skill có nguyên tố (skill phép) không tính; Ma Nộm không đánh trả "
            "nên không kích phản."
        ),
        (
            "⚔️ Kiếm Kỹ & Điều Kiện Mở Khóa",
            "Skill vũ khí dùng qua `/kynang`. Mỗi skill cần **Thông Thạo** vũ khí (mốc Lv.3, 6, 9… 30) "
            "**và** cấp Kiếm Thuật của trường phái đó:\n"
            "• Skill 1 tay: **1–2** Sơ Cấp · **3–7** Trung Cấp · **8–10** Thượng Cấp\n"
            "• Skill Song Kiếm (cầm 2 vũ khí cùng lớp): **1–5** Trung Cấp · **6–10** Thượng Cấp\n"
            "• **Tuyệt Kỹ Lưu Phái** (Lv.24 và Lv.30): cần Thượng Cấp **và** đúng lưu phái đã chọn.\n"
            "Trang Kiếm Đạo có mục **⚔️ Kiếm Kỹ** liệt kê skill nào đã mở (✅), skill nào còn khóa (🔒) và vì sao."
        ),
        (
            "💬 Mẹo & Lệnh Liên Quan",
            "• `/lenh luyện kiếm …` — tả buổi tập bằng câu chữ, AI ánh xạ thành trụ cột luyện (cùng cooldown "
            "với nút Luyện Tập).\n"
            "• Đánh Ma Nộm ở 🎯 Sân Tập là cách an toàn nhất để dùng MPKK lần đầu. Bật `!lenh_auto on` thì "
            "chat thẳng tên skill / động từ hành động ở Sân Tập cũng chạy.\n"
            "• Admin có `!timeskip` mô phỏng luyện kiếm theo số ngày thế giới bỏ qua.\n"
            "➡️ Tiếp theo: **Siêu & Vương** (Cấp 4–5), **Thánh Cấp** (Cấp 6), rồi **Thần Cấp** (Cấp 7)."
        ),
    ]


def _page_kiem_dao_2() -> list[tuple[str, str]]:
    return [
        (
            "🌟 Cấp 4 — Siêu Cấp (Hình Thái Siêu Việt)",
            "Cần **6600 điểm** để luyện chín. 5 trụ cột: Tốc Độ Giới Hạn · Tụ Lực Một Nhát · Khát Vọng Đỉnh Cao · "
            "Vô Niệm · Tuyệt Kỹ Lưu Phái. Lưu phái đã chọn từ Cấp 3 giữ nguyên.\n"
            "Siêu Cấp **không chỉ là dùng được MPKK**: bạn phải **lĩnh ngộ tuyệt kỹ tối thượng** của lưu phái.\n"
            "☀️ **Quang Tốc Trảm (QTT)** — dồn toàn bộ ma lực vào một nhát chém nhanh như ánh sáng. Cũng như MPKK, "
            "nó **không có nút bấm**: sự lĩnh ngộ tích dần từ lúc luyện Cấp 3 và có thể bừng tỉnh bất ngờ giữa buổi "
            "tập (thực chiến / bản năng nhanh hơn, **Khát Vọng Đỉnh Cao** kích mạnh nhất; thầy đã thành thục QTT cũng giúp ích).\n"
            "🏷️ Danh hiệu theo lưu phái: **Kiếm Siêu** (Kiếm Thần) · **Thủy Siêu** (Thủy Thần) · **Bắc Siêu** (Bắc Thần) — "
            "hiện trong Hồn Thư dạng \"<Lưu Phái> Kiếm Siêu\"."
        ),
        (
            "🎓 Thăng Lên Cấp 4 — Hai Con Đường",
            "**① Lĩnh ngộ:** luyện chín lưu phái Cấp 3 + thức tỉnh **Quang Tốc Trảm**. "
            "🌊 **Thủy Thần** còn phải đạt mức **hoàn hảo** ở cả **Lưu** (đọc dòng chảy ma lực địch để bẻ hướng đòn) "
            "lẫn **Phản Đòn** — hai thứ này tăng dần song song khi luyện lưu phái.\n"
            "**② Đặc cách:** đã thức tỉnh MPKK, rồi **đánh bại (KO thật) 2 người KHÁC NHAU** đã là Siêu Cấp + thành thục QTT "
            "trong đấu tay đôi PvP thật. Đầu hàng không tính; đủ trận vẫn phải chờ **người đang ở cấp kiếm thuật cao nhất "
            "hiện có duyệt** mới được phong.\n"
            "⚠️ Lên bằng đặc cách thì **có danh hiệu nhưng CHƯA dùng được QTT** — vẫn phải luyện tiếp để tự lĩnh ngộ.\n"
            "Đủ XP mà chưa đủ điều kiện = kẹt ở **\"đỉnh Thượng Cấp\"**; vẫn luyện tiếp để tích lĩnh ngộ."
        ),
        (
            "☀️ Quang Tốc Trảm Trong Chiến Đấu",
            "• **Xoá gần hết khoảng cách**: Đánh Thường (kể cả tụ lực) và skill vũ khí kiếm đều bỏ qua tầm đánh "
            "ở PvP (Đấu Ma Pháp), Tháp Zenith và Ma Nộm.\n"
            "• **Di chuyển ×6** ngân sách bước mỗi lượt (không áp dụng khi qua Nước Sâu).\n"
            "• Nhát chém mạnh hơn MPKK và **khó bị phòng thủ thường chặn**.\n"
            "• Tốn **5% trần Mana** mỗi nhát; cần mana **≥ 15% trần** mới kích hoạt được.\n"
            "• Chỉ dùng được với **vũ khí thuộc trường phái bạn đã Siêu Cấp + QTT** (cấp tính riêng từng trường phái)."
        ),
        (
            "🗡️ Kiếm Kỹ Mở Theo Cấp",
            "Các bậc skill nguy hiểm mở theo cấp Kiếm Thuật của trường phái:\n"
            "• **Tam Liên Tàn** — Cấp 3 (Thượng Cấp)\n"
            "• **Tất Sát** — Cấp 4 (Siêu Cấp)\n"
            "• **Không Gian Trảm Tàn** — Cấp 5 (Vương Cấp)\n"
            "• **Nhục Trảm Cốt Đoạn** — cấp cuối cùng (Cấp 7)\n"
            "Mục **⚔️ Kiếm Kỹ** trong Kiếm Đạo cho biết skill nào đã mở (✅) / còn khóa (🔒) và vì sao."
        ),
        (
            "👑 Cấp 5 — Vương Cấp (Hình Thái Vương Giả)",
            "Điểm dừng chân cuối cùng của người phàm xuất chúng. **Lên Vương KHÔNG bằng luyện đủ điểm** mà bằng một trận "
            "**Tranh Danh**.\n"
            "🏁 **Tư cách ứng viên:** Siêu Cấp + luyện chín + **đã tự thức tỉnh QTT** (đặc cách chưa đủ) + **phá được lối mòn** "
            "(🔓 *Phá Khuôn*, thanh ẩn tích dần từ Cấp 4 — luyện y hệt giáo án chuẩn thì tích chậm nhất, "
            "đi lệch khỏi lối quen mới nhanh). Thiếu gì bot chỉ gợi ý mơ hồ, không hiện số.\n"
            "⚔️ **Tranh Danh:** đấu tay đôi PvP thật với **ứng viên khác** hoặc **Kiếm Vương đương nhiệm**; thắng KO "
            "là được phong ngay, **không cần ai duyệt** — *kẻ thắng có tất cả*. Không có ai đồng cấp để đấu? Xem mục **👤 Bóng** bên dưới. Thua thì không được gì và phải **chờ cooldown "
            "(30 ngày thế giới)** mới thách đấu lại (Vương đương nhiệm thua không mất danh hiệu).\n"
            "🏷️ Danh hiệu: **Kiếm Vương** / **Thủy Vương** / **Bắc Vương**; Hồn Thư hiện \"<Lưu Phái> Kiếm Vương\", "
            "trội hơn mọi danh hiệu thấp hơn."
        ),
        (
            "👤 Bóng — Đấu Với Chính Mình",
            "Gõ `!bong` để gọi **Bóng** — bản sao y hệt của bạn (cùng Level, HP, vũ khí, Thông Thạo, MPKK/QTT, Kỹ Năng...). "
            "Bóng tự ra đòn: đánh, thủ, né, tụ lực hoặc dùng kỹ năng (hồi máu chỉ khi HP dưới 50%). Mỗi người chỉ 1 Bóng cùng lúc, "
            "cần đã lập **Hồn Thư**. Có 3 chế độ (Thử Thánh: xem trang Thánh Cấp):\n"
            "🎯 **Luyện Tập** — dùng được ở **mọi cấp (1-6)**, kể cả Vương và Thánh. Không phong Vương, không ghi thắng/thua Tranh Danh, "
            "không cooldown, không bị chặn bởi người thật.\n"
            "⚔️ **Tranh Danh** — chỉ **ứng viên Cấp 4** chưa là Vương, khi **server chưa có ai đồng cấp** (không ứng viên Cấp 4 khác, "
            "không Kiếm Vương có QTT). Người thật luôn được ưu tiên: có 1 người đồng cấp thì Bóng KHÔNG xuất hiện, bạn phải đấu người đó.\n"
            "👑 **Đã lên Vương:** Bóng chỉ dựng theo lớp kiếm **Cấp 5 (Vương Cấp)** của bạn."
        ),
        (
            "👤 Bóng — Kết Quả & An Toàn",
            "🏆 **Thắng (KO Bóng) khi Tranh Danh:** tính như thắng Tranh Danh, được phong Vương ngay.\n"
            "💀 **Thua khi Tranh Danh:** không được gì, chịu **cooldown 30 ngày thế giới** như thua người thật.\n"
            "🎯 **Luyện Tập:** thắng hay thua đều không đổi gì (không phong Vương, không cooldown).\n"
            "🛡️ **Không mất gì khi đấu Bóng:** HP Sinh Mệnh Tuần và Mana thật được **hoàn lại đúng mức trước trận** "
            "(kể cả thua về 0 HP). Mỗi Bóng có ảnh riêng (ảnh tuỳ chỉnh > avatar của bạn > ảnh mặc định); "
            "Bóng chỉ tồn tại trong trận, xong là biến mất."
        ),
        (
            "🐺 Sống Ở Vương Cấp",
            "• **Hết bài để dạy:** Cấp 5 **không có thầy NPC, không có sư đồ** — luôn **tự luyện**.\n"
            "• 5 trụ cột: Ứng Biến Vô Khuôn · Hợp Lưu · Sinh Tử Chiến · Dã Tính · Tuyệt Kỹ Vương Giả.\n"
            "• 🐺 **Dã Tính** (ẩn): kẻ quá ngoan ngoãn sẽ **mất nanh vuốt**. Sinh tử chiến / khát vọng và những trận đấu thật "
            "giữ lửa; luyện hiền hoà thì nó **tụt dần** (bot sẽ nhắc bằng cảm giác, không hiện số). Dã Tính cạn = kẹt ở Vương, "
            "mất cơ hội lên cấp cao hơn.\n"
            "• 🌐 **Hợp Lưu** (ẩn): nhập tinh hoa các lưu phái **chưa học** — càng cao, bạn càng mượn được một phần "
            "đặc trưng chiến đấu của chúng.\n"
            "• Vương Cấp có thêm thưởng chiến đấu nhỏ (sát thương, tốc độ) và đặc quyền xã hội riêng.\n"
            "• 🔮 Từ Cấp 5 bạn đã tích **bí kỹ** — trụ nào nuôi bí kỹ nào: xem trang **Thánh Cấp**.\n"
            "➡️ Lên Thánh (Cấp 6): xem trang **Thánh Cấp**; lên Thần (Cấp 7): xem trang **Thần Cấp**."
        ),
    ]


def _page_kiem_dao_3() -> list[tuple[str, str]]:
    return [
        (
            "✨ Cấp 6 — Thánh Cấp (Hình Thái Thánh Giả)",
            "Hàng quái vật chạm ngưỡng thần: thể chất lẫn kỹ thuật đạt độ hoàn hảo, phát huy **toàn bộ tinh hoa** của lưu phái. "
            "**Siêu hiếm — mỗi lưu phái tối đa 4 Thánh** trên server.\n"
            "• **Không còn giáo trình:** không thầy, không sư đồ, không giáo án nào đưa bạn lên Thánh — chỉ **tự luyện**, "
            "nhưng mỗi buổi tự luyện của một Kiếm Vương/Thánh cho điểm **rất cao**.\n"
            "• Cấp 6 cần **19800 điểm** để luyện chín (Thánh Đạo) **và** đủ bí kỹ.\n"
            "🏷️ Danh hiệu: **Kiếm Thánh** / **Thủy Thánh** / **Bắc Thánh** — Hồn Thư hiện \"<Lưu Phái> Kiếm Thánh\", trội hơn Siêu và Vương."
        ),
        (
            "⚔️ Thử Thánh — Đường Lên Thánh Duy Nhất",
            "Giống Tranh Danh nhưng khắt khe hơn. **Tư cách:** đã là Vương + luyện chín Vương Đạo + 🐺 **Dã Tính** đủ cao + "
            "🌐 **Hợp Lưu** trọn vẹn + **Thiên Phú Thiên Tài trở lên** + đủ **bí kỹ** theo luật riêng của lưu phái + "
            "lưu phái còn ghế trống. Thiếu gì bot chỉ gợi ý mơ hồ, không hiện số.\n"
            "🥊 **Trận đấu:** KO thật, tay đôi PvP với một **Thánh** hoặc một **Vương đã học đủ 3 lưu phái**. Đầu hàng không tính. "
            "Thắng là được phong ngay.\n"
            "💀 Thua phải **chờ 60 ngày thế giới** mới thử lại (nặng gấp đôi Tranh Danh).\n"
            "💡 Tự luyện Cấp 5 sẽ **dừng khi bạn đủ tư cách Thử Thánh**; đủ điểm mà chưa đủ tư cách thì cứ luyện tiếp, bí kỹ vẫn tích."
        ),
        (
            "⚔️ Kiếm Thần — Đường Lên Thánh",
            "*Không học thêm chiêu*: mài sâu một nhát chém. Gợi ý trụ nào nuôi bí kỹ nào (từ **Cấp 5**):\n"
            "• **Tuyệt Kỹ Vương Giả** → Vô Âm Thái Đao, rồi Quang Tử Kiếm\n"
            "• **Dã Tính** → tiếp sức cho cả hai (Tối Ưu MPKK)\n"
            "• **Sinh Tử Chiến** → Quang Tử Phản\n"
            "• **Ứng Biến** → tiếp sức Quang Tử Phản (Nhãn Lực)\n"
            "• **Hợp Lưu** → không nuôi bí kỹ nào\n"
            "✅ **Thử Thánh:** bắt buộc có Vô Âm Thái Đao + Quang Tử Kiếm. Quang Tử Phản chưa bắt buộc."
        ),
        (
            "🌊 Thủy Thần — Ngũ Bí Kỹ",
            "Lưu · Khiêu Khích · Cảm Nhận Ma Lực/Sát Khí · Nhận Diện Vật Thể Di Động · Tự Động Phản Kích:\n"
            "• **Tuyệt Kỹ Vương Giả** → Lưu (có sẵn nếu Thủy Siêu đã hoàn hảo)\n"
            "• **Ứng Biến** → Khiêu Khích\n"
            "• **Hợp Lưu** → Cảm Nhận Ma Lực/Sát Khí\n"
            "• **Dã Tính** → Nhận Diện Vật Thể Di Động *(khó hơn)*\n"
            "• **Sinh Tử Chiến** → Tự Động Phản Kích *(khó hơn)*\n"
            "✅ **Thử Thánh:** Lưu + ít nhất **3/5** Ngũ Bí Kỹ. Đường dễ: Lưu + Khiêu Khích + Cảm Nhận.\n"
            "Bác Đoạt Kiếm Giới (bí kỹ thứ 6) đòi cả hai bí kỹ khó và **không tính** để vào Thử Thánh."
        ),
        (
            "🧭 Bắc Thần — Thủ Đoạn Tổng Lực",
            "Thực dụng: không có bí kỹ bắt buộc, chỉ cần làm chủ **3/5** thủ đoạn.\n"
            "• **Tuyệt Kỹ Vương Giả** → Phản Trọng Lực Kiếm *(hơi khó hơn)*\n"
            "• **Hợp Lưu** → Kiếm Phổ Quang **và** Ẩn Mình Trong Bóng Tối (một trụ nuôi cả hai)\n"
            "• **Dã Tính** → Tứ Chi Độc Lập\n"
            "• **Sinh Tử Chiến** → Nối Cơ & Mượn Lực\n"
            "• **Ứng Biến** → tiếp sức Phản Trọng Lực và Ẩn Mình\n"
            "💡 Hợp Lưu và Dã Tính cũng là hai thanh Thử Thánh đòi, nên nuôi bí kỹ theo hai trụ này là một công đôi việc."
        ),
        (
            "🌟 Làm Chủ Bí Kỹ Tối Thượng",
            "Bí kỹ **chỉ lĩnh ngộ bằng tự luyện** (từ **Cấp 5**, lúc còn là Vương thì tích chậm hơn). **Thông Thạo vũ khí KHÔNG giúp bí kỹ lên nhanh hơn.**\n"
            "• Dồn công sức vào **trụ cột hợp với bí kỹ** thì nhanh hơn rải đều; **Thiên Phú** càng cao càng nhanh.\n"
            "• Bí kỹ nào cũng có độ khó riêng — vài bí kỹ khó hơn hẳn.\n"
            "• Một số bí kỹ đòi **làm chủ bí kỹ khác trước** mới bắt đầu tích được.\n"
            "• Thủy Thần: nếu bạn đã luyện **Lưu** hoàn hảo từ Thủy Siêu thì bí kỹ **Lưu** có sẵn.\n"
            "🙈 Bí kỹ hầu như ẩn: chỉ để lộ dấu hiệu mơ hồ khi tiến bộ. Riêng bí kỹ có skill đi kèm thì xem tiến độ x/100 ở "
            "`!kynang_list vu_khi`. 📊 Số buổi từng bí kỹ: xem trang **Bảng Bí Kỹ**."
        ),
        (
            "🎯 Trụ Nào Có Bí Kỹ? Gợi Ý Nhanh",
            "• **Không phải trụ nào cũng có bí kỹ riêng** — xem 3 mục lưu phái phía trên: trụ nào ghi \"→ tên bí kỹ\" là trụ chính, "
            "trụ ghi \"tiếp sức\" chỉ góp phần, trụ ghi \"không nuôi bí kỹ nào\" thì chỉ phục vụ thanh khác (XP, Dã Tính, Hợp Lưu...).\n"
            "• Các bí kỹ đủ điều kiện tích **song song**, mỗi cái ăn theo phần công sức của trụ nuôi nó — nên dồn càng lệch thì bí kỹ ở trụ đó càng nhanh, bí kỹ ở trụ khác càng chậm.\n"
            "• 🤖 Lười tính? Ở **Cấp 5**, nút **Bật Tự Luyện** trong Hồn Thư (hoặc `!tuluyen_auto on bu_thanh`) tự bù Dã Tính/Hợp Lưu trước, "
            "rồi nghiêng về bí kỹ còn thiếu cho Thử Thánh. Lên Cấp 6 thì tự dừng — **bật lại**, nó sẽ nghiêng về bí kỹ còn thiếu cho đỉnh Thánh.\n"
        ),
        (
            "🗡️ Tuyệt Kỹ Thánh Cấp",
            "Mỗi lưu phái có **2 tuyệt kỹ Thánh Cấp cho từng loại vũ khí kiếm**. Muốn dùng phải đủ **cả ba**: "
            "Cấp 6 đúng lưu phái, **đã làm chủ trọn bí kỹ tương ứng**, và Thông Thạo vũ khí đạt **Lv.30**. "
            "Bí kỹ là điều kiện **mở khóa** skill; Thông Thạo chỉ là ngưỡng cần đạt, không thay được bí kỹ.\n"
            "Xem mục **⚔️ Kiếm Kỹ** trong Kiếm Đạo để biết skill nào đã mở (✅) / còn khóa (🔒) và vì sao.\n"
            "Cấp 6 còn cộng thưởng chiến đấu theo lưu phái và theo mức lĩnh ngộ từng bí kỹ."
        ),
        (
            "👤 Bóng Thánh — Cho Người Đầu Tiên",
            "Chưa có ai đủ tầm để Thử Thánh? Khi **lưu phái của bạn CHƯA có Thánh nào** trên server và bạn đã đủ tư cách Thử Thánh, "
            "`!bong` sẽ gọi **Bóng Thánh**: bản sao của bạn nhưng đã mang sức mạnh Thánh Cấp. Chỉ mở lối cho **người đầu tiên** "
            "của mỗi lưu phái — đã có Thánh rồi thì bạn phải đấu người thật (Bóng chỉ còn chế độ Luyện Tập).\n"
            "🏆 **Thắng:** được phong Thánh ngay. (Nếu trong lúc đấu có người khác lên Thánh cùng lưu phái trước, bạn không được phong.)\n"
            "💀 **Thua KO:** chờ 60 ngày thế giới. 🏳️ `!bong thua` (bỏ cuộc): chỉ chờ **7 ngày thế giới**.\n"
            "🛡️ HP Sinh Mệnh Tuần và Mana thật vẫn được hoàn lại như mọi trận Bóng."
        ),
        (
            "🏷️ Danh Hiệu Riêng & Từ Chối Danh Hiệu",
            "Từ **Cấp 5**, bạn tự đặt danh hiệu hiện **trên dòng Chức Nghiệp**: **<từ khóa> + <Thủy / Thủy Vương / Thủy Thánh…> + <tên>**, "
            "VD *Cuồng Thủy Vương Ren*. Từ khóa chọn trong danh sách đã mở khóa (một số có sẵn, số khác mở theo chiến tích hoặc phải "
            "**lục được**) hoặc tự gõ (từ khóa tối đa 12 ký tự, tên tối đa 16). Phần cấp (Vương/Thánh) lấy theo cấp thật, không sửa được.\n"
            "🙈 **Danh vị không phải sức mạnh:** đủ sức Thánh vẫn có thể **từ chối danh hiệu** — sức mạnh vẫn là Thánh, "
            "chỉ là Hồn Thư không hiện hư danh.\n"
            "👑 Cấp 7 (Thần Cấp) đã mở — xem trang **👑 Kiếm Đạo — Thần Cấp**."
        ),
    ]


_SCHOOL_EMOJI = {"kiem_than": "⚔️", "thuy_than": "🌊", "bac_than": "🧭"}
_FIELD_SOFT_MAX = 1000          # giới hạn Discord 1024 ký tự/field — chừa lề, dài hơn thì tách field.


def _round10(x: float) -> int:
    return int(x / 10 + 0.5) * 10


def _split_field(name: str, lines: list[str]) -> list[tuple[str, str]]:
    """Gộp các dòng vào field, quá ~1000 ký tự thì tách sang field kế (tên thêm '(tiếp)')."""
    out: list[tuple[str, str]] = []
    cur: list[str] = []
    size = 0
    for line in lines:
        if cur and size + len(line) + 1 > _FIELD_SOFT_MAX:
            out.append((name if not out else f"{name} (tiếp)", "\n".join(cur)))
            cur, size = [], 0
        cur.append(line)
        size += len(line) + 1
    if cur:
        out.append((name if not out else f"{name} (tiếp)", "\n".join(cur)))
    return out


def _page_kiem_dao_biky() -> list[tuple[str, str]]:
    """📊 Bảng chi tiết bí kỹ Tối Thượng (Cấp 5-6) — TỰ TÍNH từ data mỗi lần mở trang, KHÔNG gõ cứng số.

    Nguồn: data/sword_path_stage6.py (SAINT_ARTS: trụ nuôi/tiếp sức/tiên quyết/độ khó, ART_BASE_PER_SESSION,
    ART_TALENT_EXPONENT, ART_STAGE5_MULT, MEAN_PILLAR_SHARE, SAINT_ENTRY_RULES, SAINT_SKILLS, S5_TO_S6_PILLARS),
    data/sword_path_stage5.py (SAINT_MIN_TALENT_MULT, PILLARS_S5) và data/sword_path.py (TALENTS, SWORD_SCHOOLS).
    Công thức đúng như s6.art_gain khi dồn 100% công sức vào trụ nuôi bí kỹ:
        buổi = ART_MASTERY_MAX / (ART_BASE_PER_SESSION x Thiên Phú^ART_TALENT_EXPONENT / MEAN_PILLAR_SHARE x độ khó x hệ số cấp)
    (hệ số cấp: Vương = ART_STAGE5_MULT, Thánh = 1). Mốc Thiên Phú = Thiên Tài (mức tối thiểu để Thử Thánh).
    "Đường nhanh Thử Thánh": thử mọi tổ hợp đủ luật SAINT_ENTRY_RULES, mỗi trụ chỉ tốn đúng thời gian chuỗi bí kỹ
    (tiên quyết) dài nhất của nó; BỎ QUA phần tiếp sức nên là cận trên nhẹ. Mỗi field tự tách nếu >1000 ký tự."""
    try:
        from itertools import combinations
        from data import sword_path as sp
        from data import sword_path_stage5 as s5
        from data import sword_path_stage6 as s6
    except Exception:
        return [("📊 Bảng Bí Kỹ", "Không tải được dữ liệu bí kỹ lúc này — thử lại sau hoặc báo Admin.")]

    base_key = min((k for k, v in sp.TALENTS.items() if v["mult"] >= s5.SAINT_MIN_TALENT_MULT),
                   key=lambda k: sp.TALENTS[k]["mult"], default=sp.DEFAULT_TALENT)
    base_mult = sp.TALENTS[base_key]["mult"]
    stage_mult = {5: s6.ART_STAGE5_MULT, 6: 1.0}

    def sessions(art: dict, stage: int, mult: float | None = None) -> float:
        m = base_mult if mult is None else mult
        rate = (s6.ART_BASE_PER_SESSION * m ** s6.ART_TALENT_EXPONENT / s6.MEAN_PILLAR_SHARE
                * float(art.get("gain_mult", 1.0)) * stage_mult[stage])
        return s6.ART_MASTERY_MAX / rate if rate > 0 else float("inf")

    entry: dict[str, tuple[float | None, float | None]] = {}   # {lưu phái: (đường nhanh Thử Thánh, nếu có sẵn bí kỹ seed)}

    talent_lines = " · ".join(
        f"{v['name']} ×{(base_mult / v['mult']) ** s6.ART_TALENT_EXPONENT:.2f}" for v in sp.TALENTS.values())
    fields: list[tuple[str, str]] = [(
        "📊 Cách Đọc Bảng",
        "• **×** = độ khó của bí kỹ (càng nhỏ càng khó). 🗡️ = bí kỹ **mở khóa Tuyệt Kỹ Thánh Cấp**.\n"
        f"• **Số buổi** = buổi **tự luyện** ước tính, dạng **~Cấp 5 / ~Cấp 6**, ở Thiên Phú **{sp.TALENTS[base_key]['name']}** "
        "(mức thấp nhất được Thử Thánh) khi **dồn trọn** công sức vào trụ nuôi bí kỹ — tức mức nhanh nhất có thể.\n"
        f"• Thiên Phú khác: **nhân** số buổi với — {talent_lines}.\n"
        "• Rải công sức nhiều trụ thì số buổi **cao hơn nhiều**. Số liệu tự tính theo cân bằng hiện hành."
    )]

    for school, arts in s6.SAINT_ARTS.items():
        sname = sp.SWORD_SCHOOLS.get(school, {}).get("name", school)
        s6_to_s5 = {v: k for k, v in s6.S5_TO_S6_PILLARS.get(school, {}).items()}

        def pname(pk: str) -> str:
            return s5.PILLARS_S5.get(s6_to_s5.get(pk, ""), {}).get("name", pk)

        skill_arts = {sp_["art"] for sp_ in s6.SAINT_SKILLS.get(school, [])}
        lines: list[str] = []
        for key, art in arts.items():
            sup = ", ".join(pname(p) for p in (art.get("support") or {}))
            row = (f"• **{art['name']}**{' 🗡️' if key in skill_arts else ''} · {pname(art['pillar'])}"
                   f"{f' (+{sup})' if sup else ''} · ×{float(art.get('gain_mult', 1.0)):g} · "
                   f"**~{_round10(sessions(art, 5))} / ~{_round10(sessions(art, 6))}**")
            if art.get("requires"):
                row += " · *cần xong " + ", ".join(arts[r]["name"] for r in art["requires"] if r in arts) + " trước*"
            if art.get("seed"):
                row += " · *có thể có sẵn nếu đã luyện hoàn hảo ở cấp trước*"
            lines.append(row)

        rule = s6.SAINT_ENTRY_RULES.get(school, {"min_count": 1, "must_have": (), "count_from": None})
        pool = list(rule.get("count_from") or arts)
        must = set(rule.get("must_have") or ())

        def cost(chosen: set[str], free: frozenset) -> float:
            need: set[str] = set()
            stack = list(chosen)
            while stack:
                k = stack.pop()
                if k in need or k in free:
                    continue
                need.add(k)
                stack.extend(r for r in arts[k].get("requires", ()) if r in arts)
            memo: dict[str, float] = {}

            def chain(k: str) -> float:
                if k not in memo:
                    memo[k] = sessions(arts[k], 5) + max(
                        (chain(r) for r in arts[k].get("requires", ())
                         if r in need and arts[r]["pillar"] == arts[k]["pillar"]), default=0.0)
                return memo[k]

            per_pillar: dict[str, float] = {}
            for k in need:
                per_pillar[arts[k]["pillar"]] = max(per_pillar.get(arts[k]["pillar"], 0.0), chain(k))
            return sum(per_pillar.values())

        def fastest(free: frozenset) -> float | None:
            best = None
            for n in range(int(rule["min_count"]), len(pool) + 1):
                for combo in combinations(pool, n):
                    if not must <= set(combo) | free:
                        continue
                    if len(set(combo) | (free & set(pool))) < rule["min_count"]:
                        continue
                    c = cost(set(combo), free)
                    best = c if best is None else min(best, c)
            return best

        names_must = ", ".join(arts[k]["name"] for k in rule.get("must_have", ()) if k in arts)
        tail = f"✅ Thử Thánh: đủ **{rule['min_count']}/{len(pool)}** bí kỹ" + (f", bắt buộc có {names_must}" if names_must else "") + "."
        plain = fastest(frozenset())
        seeded = frozenset(k for k, a in arts.items() if a.get("seed"))
        with_seed = fastest(seeded) if seeded else None
        if plain is not None:
            tail += f" Đường nhanh ≈ **~{_round10(plain)}** buổi ở Cấp 5"
            if with_seed is not None and with_seed < plain:
                tail += f" (nếu có sẵn {', '.join(arts[k]['name'] for k in seeded)}: **~{_round10(with_seed)}**)"
            tail += "."
        entry[school] = (plain, with_seed)
        lines.append(tail)
        fields.extend(_split_field(f"{_SCHOOL_EMOJI.get(school, '🗡️')} {sname} — {len(arts)} Bí Kỹ", lines))
    # 🎓 Số buổi THEO TỪNG THIÊN PHÚ: buổi tỉ lệ nghịch Thiên Phú^ART_TALENT_EXPONENT nên các mốc ở Thiên Phú mốc chỉ cần nhân hệ số.
    #    Thiên Phú dưới SAINT_MIN_TALENT_MULT không Thử Thánh được -> không có Cấp 6, không có đường nhanh.
    ordinary = {"gain_mult": 1.0}
    short = lambda n: sp.SWORD_SCHOOLS.get(n, {}).get("name", n).replace(" Lưu", "")
    t_lines: list[str] = []
    for tk, tv in sp.TALENTS.items():
        f = (base_mult / tv["mult"]) ** s6.ART_TALENT_EXPONENT
        can = tv["mult"] >= s5.SAINT_MIN_TALENT_MULT
        a5 = _round10(sessions(ordinary, 5, tv["mult"]))
        a6 = f"~{_round10(sessions(ordinary, 6, tv['mult']))}" if can else "—"
        row = f"• **{tv['name']}** — bí kỹ ×1: **~{a5} / {a6}**"
        if can:
            parts = []
            for sch, (plain_v, seed_v) in entry.items():
                if plain_v is None:
                    continue
                txt = f"{short(sch)} ~{_round10(plain_v * f)}"
                if seed_v is not None and seed_v < plain_v:
                    txt += f" (~{_round10(seed_v * f)} nếu có sẵn bí kỹ)"
                parts.append(txt)
            row += " · Thử Thánh nhanh nhất: " + " · ".join(parts)
        else:
            row += " · chưa đủ Thiên Phú để Thử Thánh (Cấp 6 không có)"
        t_lines.append(row)
    fields[1:1] = _split_field("🎓 Số Buổi Theo Thiên Phú (bí kỹ ×1 · Cấp 5 / Cấp 6)", t_lines)
    return fields


def _page_kiem_dao_4() -> list[tuple[str, str]]:
    return [
        (
            "👑 Cấp 7 — Thần Cấp (Hình Thái Thần Giả)",
            "Không có thanh điểm để luyện: Cấp 7 là một **Ngai Vàng**. Lên thần là **chiếm một ghế** của lưu phái, "
            "và người ngồi lên luôn là một **Kiếm Thánh** đúng lưu phái đó. Mỗi người chỉ giữ tối đa **1 ghế**.\n"
            "• Thần **vẫn tự luyện như Thánh**, không thầy, điểm Cấp 6 giữ nguyên; ngồi ghế là có đủ sức mạnh thần, không cần luyện thêm cho đầy.\n"
            "• Mất ghế (bị truất / thoái vị / qua đời) thì tụt về **Kiếm Thánh** — sức mạnh Thánh Cấp không mất.\n"
            "• Xem ai đang giữ ghế: `!ngai_vang`, hoặc nút **👑 Ngai Vàng** trong trang Kiếm Đạo."
        ),
        (
            "⚔️ Kiếm Thần Lưu — Cá Lớn Nuốt Cá Bé",
            "Không có chuyện nhường ngôi. **Ghế trống:** Kiếm Thánh lên Thánh **sớm nhất** được đưa thẳng lên ngai. "
            "**Ghế đã có thần:** chỉ còn một đường — **Tranh Danh Thần**, tự tay hạ (KO) vị Kiếm Thần đương nhiệm. "
            "Thắng là lên ngôi ngay, thần thua bị truất."
        ),
        (
            "🌊 Thủy Thần Lưu — Bài Bản, Không Cướp Ngôi",
            "Không tranh danh: thần còn tại vị thì **không ai cướp được ghế**. Ngai chỉ mở ra khi thần **qua đời** hoặc **thoái vị**, "
            "rồi **lễ kế vị** chọn người. Ứng viên phải lĩnh ngộ phần lớn **Ngũ Bí Kỹ** và đã luyện chín Thánh Đạo.\n"
            "📜 Thần đương nhiệm có thể **chỉ định người kế vị** trước (`!than_ke_vi`) — người được chỉ định được ưu tiên, "
            "nhưng vẫn phải đủ điều kiện. Thoái vị: `!than_thoai_vi`."
        ),
        (
            "🧭 Bắc Thần Lưu — Nhiều Thần Cùng Lúc",
            "Mặc định **3 ghế** (Đệ Nhất / Đệ Nhị / Đệ Tam), không đòi bí kỹ nào. Hai đường vào ghế:\n"
            "🎁 **Nhường danh hiệu** — một Bắc Thần trao danh hiệu cho một Bắc Thánh, người trao **vẫn giữ ghế** (`!than_nhuong`).\n"
            "⚔️ **Tranh Danh Thần** — hạ (KO) một Bắc Thần: còn ghế thì vào thêm một ghế, hết ghế thì thay người thua và kế thừa số thứ tự.\n"
            "➕ Muốn thêm ghế phải được **tất cả** Bắc Thần đương nhiệm đồng ý (`!than_mo_ghe`, 10 phút để bỏ phiếu)."
        ),
        (
            "🥊 Tranh Danh Thần",
            "Dùng cho **Kiếm Thần** và **Bắc Thần**. Đấu tay đôi PvP thật, phải **KO** — đầu hàng không tính. "
            "Thần đương nhiệm **không được từ chối** trận hợp lệ.\n"
            "💀 Thua thì chờ **90 ngày thế giới** mới thách đấu lại (nặng hơn Thử Thánh). "
            "Nút **⚔️ Thách Đấu Thần** trong bảng Ngai Vàng liệt kê những vị thần bạn thách đấu được; trận đấu chạy bằng Đấu Ma Pháp như thường."
        ),
        (
            "🏷️ Danh Hiệu Thần",
            "Hồn Thư hiện \"<Lưu Phái> Kiếm Thần\" (VD *Thủy Thần Lưu Kiếm Thần*), trội hơn Thánh / Vương / Siêu. "
            "Danh hiệu tự đặt: **<từ khóa> + <Thủy Thần / Kiếm Thần / Bắc Thần> + <tên>**; Bắc Thần có thêm **Đệ Nhất / Nhị / Tam…** "
            "VD *Cuồng Bắc Thần Đệ Tam Ren*.\n"
            "Phần \"Thần\" và số thứ tự do **hệ thống gán theo ghế thật**, không sửa được — không ai giả được thần hay giả thứ hạng."
        ),
    ]


def _page_ma_thuat() -> list[tuple[str, str]]:
    return [
        (
            "🔮 Ma Thuật Là Gì",
            "**Con Đường Pháp Sư** — luyện ma thuật bằng vũ khí phép (**Trượng, Đũa, Sách Phép**). Hiện mở **Cấp 1 (Sơ Cấp)**.\n"
            "Mở bằng `/hon_thu` → chọn **🔮 Ma Thuật**. Lần đầu mở bạn được roll **Thiên Phú** và **Kiểu Học**, cố định về sau.\n"
            "Cách luyện giống Kiếm Đạo: chọn lớp vũ khí phép, chọn **trụ cột** dồn công sức, rồi bấm **🔮 Luyện Tập**; "
            "có thể đổi **Nguồn Học** (tự luyện / thầy / giáo án người chơi), **Đúc Kết Giáo Án** và bật **🤖 Tự Luyện**."
        ),
        (
            "💧 Tiêu Hao Khi Luyện",
            "Mỗi buổi luyện tốn **Đói/Khát** và **🔷 Mana (10% Mana tối đa, ít nhất 1)**.\n"
            "• Không đủ Mana thì **không luyện được** — chờ Mana hồi (ăn món hồi Mana cũng được).\n"
            "• 🤖 Tự Luyện gặp thiếu Mana sẽ **tạm nghỉ rồi tự luyện tiếp** khi Mana hồi, không bị tắt.\n"
            "• Kiếm Đạo thì tốn **Thể Lực** chứ không tốn Mana (xem trang Kiếm Đạo)."
        ),
    ]


def _page_admin_server() -> list[tuple[str, str]]:
    return [
        (
            "🆕 Setup Server Mới — CHẠY LỆNH NÀY ĐẦU TIÊN",
            "`/server_setup_roles` — [Admin] TỰ ĐỘNG TẠO toàn bộ role bot cần (Fixer Grade, Cấp/"
            "Nhãn Ăn Mòn, Cấp Bậc L Corp, Giấy Thông Hành, Hiệp Sĩ, Chủ Quán, Bác Sĩ/Y Tá...) NGAY "
            "trong server này — KHÔNG cần tạo tay + sửa `.env` + restart bot.\n"
            "`!server_role_status` — xem đã cấu hình được bao nhiêu role.\n"
            "`/server_role_set <category> <role> [subkey]` — gán THỦ CÔNG 1 role có sẵn vào 1 vị "
            "trí cụ thể, nếu không muốn dùng role bot tự tạo."
        ),
        (
            "💀 Role Đã Chết & Khoá Lệnh (RIÊNG TỪNG SERVER)",
            "`!dead_role on|off` — [Admin] bật/tắt việc bot TỰ gán/tước role Đã Chết ở server này. "
            "Dùng được TRƯỚC hoặc SAU `/server_setup_roles`: tắt trước thì setup bỏ qua role này, tắt sau thì "
            "bot trả lại role cũ cho người đang chết rồi mới tắt. Bỏ trống = xem trạng thái.\n"
            "`!dead_lock on|off` — [Admin] bật/tắt việc KHOÁ lệnh người cạn Sinh Mệnh Tuần ở server này "
            "(khoá Ăn Mòn không bị ảnh hưởng). Sinh Mệnh Tuần vẫn tính chung mọi server nên người chết vẫn "
            "bị khoá ở server khác còn bật.\n"
            "Cả hai chỉ có tác dụng ở server đang gõ lệnh; `/server_role_set dead @role` sẽ bật lại role."
        ),
        (
            "🗺️ Kênh Đấu Ma Pháp",
            "`/duel_add_channel <map_key> [#kênh...]` — đăng ký 1 HOẶC NHIỀU kênh cho 1 bản đồ, "
            "RIÊNG cho server này (không cần sửa `.env`).\n"
            "`/duel_remove_channel <map_key> [#kênh...]` — gỡ kênh khỏi pool.\n"
            "`!duel_list_channels` — xem toàn bộ pool đã đăng ký."
        ),
        (
            "🏛️ Kênh Hội Mạo Hiểm Giả",
            "`/guildhall_setup` — chọn 1 kênh làm 'kênh cha', 5 Thread khu vực (Đại Sảnh, "
            "Kho Vật Tư...) sẽ tự tạo NGAY DƯỚI kênh đó, RIÊNG cho server này."
        ),
        (
            "🌋 Kênh Đợt Tràn Ô Nhiễm",
            "`/apoc_set_channel [#kênh]` — kênh nhận thông báo Đợt Spawn chính.\n"
            "`/apoc_add_channel` / `/apoc_remove_channel` / `!apoc_list_channels` — pool kênh phụ "
            "bị quái lan vào ngẫu nhiên."
        ),
        (
            "🏢 L Corp — Nhân Sự & Cảnh Báo",
            "`/lcorp_promote @người <rank>` / `/lcorp_fire @người` — [Owner L Corp] tuyển/đuổi.\n"
            "L Corp Breach Alert (role + 2 kênh) hiện vẫn cấu hình qua `/server_role_set` "
            "(category `lcorp_breach_alert`) — dùng lệnh đó để gán riêng cho server này."
        ),
    ]


def _page_admin_general() -> list[tuple[str, str]]:
    return [
        (
            "🩹 Hồi Phục Hàng Loạt",
            "`!heal_all` — [Admin] hồi ĐẦY Đói/Khát + Sinh Mệnh Tuần cho TOÀN BỘ thành viên "
            "server (dùng sau khi bot tắt bảo trì lâu)."
        ),
        (
            "💎 Ma Thạch & Mang Thai",
            "`!mang_thai on|off @người` — [Admin] bật/tắt cờ mang thai (nhiễm ma lực nặng nhất).\n"
            "`!nhiem_ma_thach @người` — Admin xem được của người khác, kèm mức tích tụ chính xác và "
            "**giai đoạn ủ bệnh** (người chơi không thấy phần này).\n"
            "`!giai_doc_than_cap @người` — [Admin] giải độc Thần cấp: gỡ sạch ủ bệnh + Bệnh Ma Thạch mọi mức "
            "(kể cả Hoá Đá) + thanh tích tụ. Không hồi Sinh Mệnh Tuần, không cứu được người đã chết."
        ),
        (
            "🎁 Cấp/Thu Hồi Id & Mana",
            "`/id_give <id> @người` / `/id_take <id> @người` — [Owner/Admin] cấp thẳng 1 Id vào Bộ "
            "Sưu Tập, như roll Gacha trúng thật.\n"
            "`/mana_add @người <số>` — [Admin] cộng thẳng Mana, kẹp trần theo Level.\n"
            "`/goll_cap @người <số>` — [Admin] cấp (hoặc thu, số âm) Goll cho 1 người chơi.\n"
            "`/goll_ty_gia <rate>` — [Admin] đặt tỉ giá tham khảo 1 Vàng (Goll) = bao nhiêu cost.\n"
            "`!guildhall_bu_nhiemvu @người <count> [tier]` — [Admin] bù thẳng N nhiệm vụ đã "
            "hoàn thành cho 1 người (do bug mất dữ liệu), KHÔNG cần họ nộp lại thật.\n"
            "`!hmh_dat_hang @người <rank_key>` — [Admin] Đặc Cách gán thẳng 1 Hạng Mạo Hiểm Giả "
            "bất kỳ (kể cả Cứu Thế, hạng KHÔNG có đường lên tự động)."
        ),
        (
            "💀 Sinh Mệnh Tuần (Thủ Công)",
            "`/hardcore_hp_add` / `/hardcore_hp_remove` / `/hardcore_hp_bandage` / `/hardcore_hp_shoot` "
            "— [Admin] cộng/trừ/băng bó/bắn roleplay trực tiếp Sinh Mệnh Tuần 1 người.\n"
            "`/hardcore_hp_revive` — [Admin] hồi sinh, đưa Sinh Mệnh Tuần về ĐẦY ngay lập tức."
        ),
        (
            "🎓 Beta Access & Kỹ Năng",
            "`/grant_beta` / `/revoke_beta` — [Owner/Admin] mở/khoá quyền `/equip` id giới hạn "
            "TẠM THỜI (khác `/id_give`, không vào Bộ Sưu Tập thật).\n"
            "`/kynang_give` / `/kynang_take` — [Admin] cấp/thu hồi Kỹ Năng Cá Nhân."
        ),
        (
            "⚔️ Combat & Debug Trận Đấu",
            "`/kill` — [Admin] tiêu diệt mục tiêu (Quái/đối thủ).\n"
            "`/sethp <hp> [@người/enemy]` — [Admin] đặt HP mục tiêu về 1 số cụ thể.\n"
            "`/summon` — [Admin] triệu hồi quái vật/boss (trong hoặc ngoài Dungeon).\n"
            "`/battle_shoot` — [Admin] bắn roleplay, trừ thẳng HP trận đấu (khác Sinh Mệnh Tuần).\n"
            "`/dungeon_force_end` — [Admin] ép kết thúc Hầm Ngục đang treo, không cần cả đội biểu quyết.\n"
            "`/setfloor` — [Admin] dịch chuyển Hầm Ngục sang Tầng khác.\n"
            "`/skip_flashback` / `/skill_flashback` — [Admin/Owner] điều khiển cutscene Hồi Ức "
            "Angelica/The Black Silence."
        ),
        (
            "🗺️ Vị Trí 3D (Sửa Lỗi)",
            "`!field_reset @người` — [Admin] gỡ Vị Trí 3D (hệ cũ, bản đồ kênh Đấu Ma Pháp/thế giới "
            "mở) đang bị CỐ ĐỊNH sai của 1 người — dùng khi ai đó bị khoá \"đứng cố định ở map khác\" "
            "mà không có kênh/Thread thật để quay về (VD lỡ dính bug cũ). Gỡ xong họ tự spawn lại "
            "bình thường ở lần `!move`/`!vitri` kế tiếp."
        ),
        (
            "🍗💧 Đói/Khát & Ăn Mòn (Thủ Công)",
            "`/hunger_add` `/hunger_remove` `/hunger_set` `/thirst_add` `/thirst_remove` `/thirst_set` "
            "— [Admin] sửa trực tiếp Đói/Khát 1 người.\n"
            "`/hunger_thirst_fill` — [Admin] đưa cả 2 thanh về ĐẦY ngay lập tức.\n"
            "`/corrosion_admin_corrupt` / `/corrosion_admin_purify` — [Admin] ép Ăn Mòn/gỡ Ăn Mòn 1 "
            "người thủ công."
        ),
        (
            "🌋 Quản Lý Đợt Tràn Ô Nhiễm",
            "`/apoc_start` / `/apoc_stop` / `/apoc_reset` — [Admin] bật/tắt/reset toàn bộ hệ Đợt Tràn.\n"
            "`/apoc_spawn_now` — [Admin] ép spawn 1 Đợt ngay, không cần chờ hẹn giờ.\n"
            "`/apoc_quest_reduce` — [Admin] giảm tiến độ Quest cho 1 người."
        ),
        (
            "🛠️ Quản Lý Fixer",
            "`/fixer_color_grant` / `/fixer_color_revoke` / `!fixer_color_customize` — [Admin] cấp/"
            "thu hồi/tuỳ chỉnh Color Fixer.\n"
            "`!fixer_quest_assign` — [Admin] gán Quest cho 1 người.\n"
            "`!fixer_weekly_stats` — [Admin/xem chung] thống kê KPI Fixer theo tuần."
        ),
        (
            "🧹 Dọn Kênh",
            "`/purge [count]` — [Owner Bot] xoá N tin nhắn gần nhất do CHÍNH bot gửi, dùng được ở "
            "BẤT KỲ server nào (không cần quyền Manage Messages)."
        ),
        (
            "🔄 Bảo Trì Bot",
            "`!reload <cog>` / `!reload_all` — [Owner Bot] tải lại module mà không cần restart hẳn."
        ),
    ]


PAGES: dict[str, dict] = {
    "start": {"emoji": "🩸", "label": "Bắt Đầu", "title": "🩸 Bắt Đầu", "build": _page_bat_dau},
    "pvp": {"emoji": "⚔️", "label": "PvP & Hầm Ngục", "title": "⚔️ PvP & Hầm Ngục", "build": _page_pvp_dungeon},
    "boss": {"emoji": "👑", "label": "Boss Id (Cách Đánh)", "title": "👑 Boss Id — Tra Cứu & Cách Đánh Trong Dungeon", "build": _page_boss_id},
    "duel": {"emoji": "🗺️", "label": "Đấu Ma Pháp", "title": "🗺️ Đấu Ma Pháp", "build": _page_duel},
    "babel": {"emoji": "🗼", "label": "Đại Mê Cung Babel", "title": "🗼 Đại Mê Cung Babel", "build": _page_babel},
    "kiemdao": {"emoji": "🗡️", "label": "Kiếm Đạo", "title": "🗡️ Kiếm Đạo — Con Đường Kiếm Sĩ", "build": _page_kiem_dao},
    "kiemdao2": {"emoji": "👑", "label": "Kiếm Đạo — Siêu & Vương", "title": "👑 Kiếm Đạo — Cấp 4 & 5 (Siêu Cấp · Vương Cấp)", "build": _page_kiem_dao_2},
    "kiemdao3": {"emoji": "✨", "label": "Kiếm Đạo — Thánh Cấp", "title": "✨ Kiếm Đạo — Cấp 6 (Thánh Cấp)", "build": _page_kiem_dao_3},
    "kiemdao_biky": {"emoji": "📊", "label": "Kiếm Đạo — Bảng Bí Kỹ", "title": "📊 Kiếm Đạo — Bảng Bí Kỹ Tối Thượng", "build": _page_kiem_dao_biky},
    "kiemdao4": {"emoji": "🏯", "label": "Kiếm Đạo — Thần Cấp", "title": "🏯 Kiếm Đạo — Cấp 7 (Thần Cấp · Ngai Vàng)", "build": _page_kiem_dao_4},
    "mathuat": {"emoji": "🔮", "label": "Ma Thuật", "title": "🔮 Ma Thuật — Con Đường Pháp Sư", "build": _page_ma_thuat},
    "lenh": {"emoji": "💬", "label": "Ra Lệnh Bằng Chat (AI)", "title": "💬 Điều Khiển Bằng Câu Chữ", "build": _page_lenh},
    "gacha": {"emoji": "🎰", "label": "Gacha", "title": "🎰 Faust System (Gacha)", "build": _page_gacha},
    "economy": {"emoji": "🍗", "label": "Kinh Tế & Sinh Tồn", "title": "🍗 Kinh Tế & Sinh Tồn", "build": _page_economy},
    "guildhall": {"emoji": "🏛️", "label": "Hội Mạo Hiểm Giả", "title": "🏛️ Hội Mạo Hiểm Giả", "build": _page_guildhall},
    "lcorp": {"emoji": "🏢", "label": "L Corp", "title": "🏢 L Corp", "build": _page_lcorp},
    "apoc": {"emoji": "🌋", "label": "Đợt Tràn Ô Nhiễm", "title": "🌋 Đợt Tràn Ô Nhiễm & Fixer", "build": _page_apoc},
    "admin_server": {"emoji": "🛠️", "label": "Admin — Setup Server", "title": "🛠️ Admin — Cấu Hình Server", "build": _page_admin_server},
    "admin_general": {"emoji": "🔧", "label": "Admin — Quản Trị Chung", "title": "🔧 Admin — Quản Trị Chung", "build": _page_admin_general},
}

PAGE_ORDER = ["start", "pvp", "boss", "duel", "babel", "kiemdao", "kiemdao2", "kiemdao3", "kiemdao_biky", "kiemdao4", "mathuat", "lenh", "gacha", "economy", "guildhall", "lcorp", "apoc", "admin_server", "admin_general"]


def build_page_embed(page_key: str) -> discord.Embed:
    page = PAGES[page_key]
    embed = discord.Embed(title=page["title"], color=COLOR_GUIDE)
    for name, value in page["build"]():
        embed.add_field(name=name, value=value, inline=False)
    embed.set_footer(text="LIMBUS SYSTEM · /guide · Dùng menu bên dưới để xem trang khác")
    return embed


class GuideSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=PAGES[k]["label"], value=k, emoji=PAGES[k]["emoji"])
            for k in PAGE_ORDER
        ]
        super().__init__(placeholder="📖 Chọn 1 mục để xem chi tiết...", options=options, min_values=1, max_values=1)

    async def callback(self, interaction: discord.Interaction):
        page_key = self.values[0]
        embed = build_page_embed(page_key)
        await interaction.response.edit_message(embed=embed, view=self.view)


class GuideView(discord.ui.View):
    """View gắn Select Menu chọn trang — KHÔNG giới hạn theo tác giả (ai cũng bấm được,
    khác `/start` — đây là tra cứu chung, không phải hồ sơ cá nhân)."""

    def __init__(self):
        super().__init__(timeout=600)
        self.message: discord.Message | None = None
        self.add_item(GuideSelect())

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class GuideCog(commands.Cog):
    """Cog chứa lệnh /guide — cẩm nang tổng hợp toàn bộ lệnh (thường + Admin)."""

    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(
        name="guide",
        description="📖 Cẩm nang tổng hợp TOÀN BỘ tính năng bot — cho cả người chơi lẫn Admin.",
    )
    async def guide(self, ctx: commands.Context):
        embed = discord.Embed(
            title="📖 LIMBUS SYSTEM — Cẩm Nang Tổng Hợp",
            description=(
                "Chọn 1 mục bên dưới để xem chi tiết lệnh (cấu trúc, cách gõ `!` hay `/`, ai dùng "
                "được). Mới mang bot qua server khác? Admin nên bắt đầu bằng mục "
                "**🛠️ Admin — Setup Server** để tạo role/kênh cần thiết trước."
            ),
            color=COLOR_GUIDE,
        )
        for key in PAGE_ORDER:
            embed.add_field(name=f"{PAGES[key]['emoji']} {PAGES[key]['label']}", value="\u200b", inline=True)
        embed.set_footer(text="LIMBUS SYSTEM · /guide")
        view = GuideView()
        msg = await ctx.send(embed=embed, view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(GuideCog(bot))