"""core/prompt_command_registry.py

DANH MỤC LỆNH cho bước `{"type":"command"}` của `/lenh` `!lenh` (cogs/prompt_control.py,
core/prompt_control_ai.py) — nguồn sự thật DUY NHẤT về "AI được phép gõ hộ lệnh nào".

Module THUẦN: không import discord, không đụng state. Việc THỰC THI (dựng Context, gọi lệnh
thật, hỏi xác nhận) nằm ở cogs/prompt_control.py; mọi luật gốc (quyền, Mana, tiền, role...) vẫn do
chính lệnh thật kiểm tra như khi người chơi gõ tay.

===================================================================
3 NHÓM (`kind`):
===================================================================
  "read"    — chỉ xem: chạy thẳng.
  "act"     — hành động thường, hoàn tác được / không tốn tài nguyên đáng kể: chạy thẳng.
  "confirm" — tốn tài nguyên, không hoàn tác, rời khỏi trận/Tháp, tác động lên người khác:
              bot hiện nút [Xác nhận]/[Huỷ] cho ĐÚNG người ra lệnh trước khi chạy.

LỆNH ADMIN/OWNER: KHÔNG có trong danh mục này => AI không bao giờ đề xuất được (validate_plan vứt
bước lạ). Đây là whitelist: lệnh nào không liệt kê thì không chạy được. Thêm lệnh mới cho người chơi
= thêm 1 dòng `_c(...)` bên dưới (nhớ sửa cả trang trong cogs/guide.py). Cog có kiểm tra "lệch" giữa
guide và danh mục lúc load (xem PromptControlCog._audit_registry).

Lệnh có bước riêng trong prompt_control_ai (kynang/atk/thu/ne/tap/move/babel_target, và các lệnh duel_attack/skill/block/evade/focus cũ) cùng lệnh meta (lenh, lenh_auto) nằm trong
AI_BLOCKED — không cho gọi qua bước "command".

ĐẤU MA PHÁP (mô hình N-người của cogs/personal_skills.py, KHÔNG còn thách đấu/chấp nhận, cog
personal_skill_duel đã bị gỡ khỏi main.py): đánh người khác = bước cast/attack/block/evade/focus/move
nhắm `player:<id>`; đầu hàng (chỉ khi Sinh Mệnh Tuần < 5%) = `thua`.
THÁP ZENITH: vào = babel_enter [tầng] [@đồng_đội...], trong Post = bước attack/cast/target..., xem =
babel_status, rời = babel_leave, xem item khôi phục = babel_restore. Trong Post, bước cast nhắm được cả
ĐỒNG ĐỘI (`player:<id>`) cho skill hồi/khiên/buff; attack/target/move_to chỉ nhắm quái.
LỆNH "MỞ" (mở Post Tháp): xem TERMINAL_COMMANDS — sau lệnh này chuỗi bước dừng.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

MAX_COMMANDS_IN_PROMPT = 24     # trần số lệnh nhồi vào 1 prompt (tiết kiệm token).
MIN_COMMANDS_IN_PROMPT = 8      # thiếu thì bù theo thứ tự danh mục (để AI luôn thấy vài lệnh xem).
TERMINAL_COMMANDS = frozenset({"babel_enter"})   # chạy xong thì bối cảnh đổi (Post Tháp mới) -> cog dừng chuỗi.
MAX_VARIADIC_ARGS = 10          # lệnh có "..." trong cú pháp (VD tag nhiều đồng đội).

# Bước riêng đã có / lệnh meta — cấm đi đường "command".
AI_BLOCKED = frozenset({
    "kynang", "atk", "thu", "ne", "tap", "move", "babel_target",
    # 5 lệnh hành động của Đấu Ma Pháp đã có bước riêng (attack/block/evade/focus/cast) -> cấm trùng.
    "duel_attack", "duel_skill", "duel_block", "duel_evade", "duel_focus",
    "lenh", "lenh_auto", "reload", "reload_all", "purge",
})


def _norm(text: str) -> str:
    text = str(text or "").replace("đ", "d").replace("Đ", "d")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^0-9a-zA-Z]+", " ", text.casefold())
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class Cmd:
    name: str                       # tên lệnh thật, không kèm ! hay /
    usage: str                      # cú pháp: <bắt buộc> [tuỳ chọn] [@người...] ...
    desc: str                       # 1 câu ngắn cho AI đọc
    kind: str = "act"               # read | act | confirm
    kw: tuple[str, ...] = field(default_factory=tuple)   # cụm từ khoá (KHÔNG dấu, chữ thường)


def _c(name: str, usage: str, desc: str, kind: str, kw: str) -> Cmd:
    return Cmd(name=name, usage=usage, desc=desc, kind=kind,
               kw=tuple(_norm(p) for p in kw.split("|") if p.strip()))


# ---------------------------------------------------------------------------
# DANH MỤC — thứ tự = độ ưu tiên khi cần "bù" cho đủ MIN_COMMANDS_IN_PROMPT.
# ---------------------------------------------------------------------------
COMMANDS: tuple[Cmd, ...] = (
    # --- Xem nhanh ---------------------------------------------------------
    _c("vitri", "vitri", "Xem vị trí hiện tại trên bản đồ.", "read",
       "vi tri|toa do|dang o dau|o dau|xem vi tri"),
    _c("balance", "balance", "Xem số dư Lunacy / Vé Quay / EnkE.", "read",
       "so du|balance|lunacy|ve quay|enke|bao nhieu tien"),
    _c("hon_thu", "hon_thu [@người]", "Mở/xem Hồn Thư: Chủng Tộc, Chức Nghiệp, HP, Mana, Level, Kỹ Năng Cố Hữu (lần đầu mở sẽ tự tạo).", "read",
       "mo hon thu|hon thu|xem hon thu|level|cap do|chuc nghiep|xem level|ho so nhan vat"),
    _c("kynang_list", "kynang_list [nhóm]", "Xem danh sách Kỹ Năng Cá Nhân (nhóm 'vu_khi' = Skill Vũ Khí).", "read",
       "danh sach ky nang|ky nang cua toi|list skill|xem ky nang|skill vu khi"),
    _c("cham_qua_cau", "cham_qua_cau", "Chạm Khối Cầu Pha Lê ở Sảnh Thẩm Định để Vận Mệnh chọn Nguyên Tố Ma Pháp khởi đầu (nhận Kỹ Năng đầu tiên). CHỈ dùng được 1 LẦN, phải đứng đúng Sảnh Thẩm Định.", "confirm",
       "cham qua cau|khoi dau|nhan ky nang khoi dau|nguyen to khoi dau|tham dinh|qua cau pha le|nhan nguyen to"),
    _c("bia_tap", "bia_tap", "Xem HP Ma Nộm Luyện Tập ở Sân Tập (đánh Ma Nộm dùng bước attack/cast khi đứng đúng ô Bia Tập).", "read",
       "bia tap|ma nom|xem ma nom|hp ma nom|san tap"),
    _c("trang_bi", "trang_bi", "Mở bảng Trang Bị để XEM món đang mặc. Muốn mặc/cởi đồ thì dùng bước gear_equip/gear_unequip, KHÔNG dùng lệnh này.", "read",
       "xem trang bi|mo trang bi|dang mac gi|dang deo gi|do dang mac|trang bi cua toi|vu khi dang cam|thong thao"),
    _c("injuries", "injuries [@người]", "Xem thương tổn, lần bào kế tiếp và thủ thuật cần dùng.", "read",
       "thuong ton|injuries|chay mau|gay xuong|nhiem trung|bi thuong|"
       "chan thuong|chan dong nao|ngo doc|bi doc|ha than nhiet|bi bong|bi sot|viem phoi|bi benh|"
       "da chan thuong|ngat nuoc|dien giat|soc mat mau|nhiem trung huyet|suy da tang|hoa da|"
       "check thuong|xem thuong|tinh trang thuong|co bi gi khong|xem sot|check sot|sot cao|bong lua|bong nuoc|xem bi bong"),
    _c("hunger_thirst", "hunger_thirst", "Xem thanh Đói/Khát.", "read",
       "doi khat|doi bung|con doi|khat nuoc|thanh doi|thanh doi khat"),
    _c("tui_do_an", "tui_do_an", "Xem Túi Đồ ăn/uống đang có.", "read",
       "tui do an|do an trong tui|tui do|do an cua toi"),
    _c("inventory", "inventory", "Xem Cổ Vật nhặt từ Room Sự Kiện Dungeon.", "read",
       "co vat|inventory|kho do|xem kho do"),
    _c("nhiem_ma_thach", "nhiem_ma_thach [@người]", "Xem cảm giác ma lực tích tụ trong người.", "read",
       "nhiem ma thach|nhiem ma luc|nhiem ma|ma luc nhiem|ma luc tich tu|benh ma thach|check ma luc|xem ma luc|hoa da ma thach|ma thach|xem ma thach"),

    # --- Nấu ăn / nguyên liệu ---------------------------------------------
    _c("cong_thuc", "cong_thuc", "Xem công thức nấu ăn + nguyên liệu đang có.", "read",
       "cong thuc|mon nao nau duoc|nau duoc gi|xem cong thuc"),
    _c("che_bien", "che_bien <món> [số_lần]", "Nấu ăn từ Nguyên Liệu Quái Vật (trừ nguyên liệu, món vào Túi Đồ).", "act",
       "che bien|nau an|nau mon|nau|che bien mon"),
    _c("nguyen_lieu", "nguyen_lieu", "Xem Túi Đồ Hội Mạo Hiểm Giả: Nguyên Liệu Quái Vật + Vật Tư Kho (Bình Hồi Phục/Ma Lực).", "read",
       "nguyen lieu|kho nguyen lieu|xem nguyen lieu"),
    _c("nguyen_lieu_ban", "nguyen_lieu_ban <key> [số_lượng]", "Bán nguyên liệu lấy Goll (phải đứng Kho Lưu Trữ Vũ Khí/Vật Tư, không hoàn tác).", "confirm",
       "ban nguyen lieu|ban nguyen|nguyen lieu ban"),
    _c("dung", "dung <shop_key> <món> [số_lượng]",
       "Ăn/uống món trong Túi Đồ (shop_key = key quán, món tự nấu: che_bien). Cũng dùng cho vật tư Kho Vật Tư (Bình Hồi Phục/Bình Ma Lực/item Khôi Phục Tầng): shop_key = kho_vat_tu.", "confirm",
       "an|an mon|uong|dung mon|an do an|an thu|an mon nay|uong nuoc|an cai|an phan|an di|uong di|"
       "binh mana|binh ma luc|binh hoi phuc|binh hp|binh mp|dung binh|uong binh|thuoc mana|thuoc hoi phuc"),
    _c("dut", "dut <quán> <món> <@người> [số_lượng]", "Đút món từ Túi Đồ của bạn cho người khác.", "confirm",
       "dut|dut cho|cho an|cho uong"),
    _c("shops", "shops", "Xem danh sách quán hiện có.", "read",
       "danh sach quan|quan nao|xem quan|shops"),
    _c("menu", "menu <quán>", "Xem menu 1 quán.", "read",
       "menu|thuc don|xem menu|mon trong quan"),
    _c("give", "give <quán> <món> <@người> [số_lượng]", "Chủ Quán tặng đồ ăn/uống cho khách, cất vào Túi Đồ (chỉ Chủ Quán/Admin, lệnh thật tự kiểm).", "act",
       "tang do an|tang mon|give mon|chu quan tang"),
    _c("use_item", "use_item <item>", "Dùng 1 Cổ Vật (hồi HP/Sanity/Power).", "confirm",
       "dung co vat|use item|dung vat pham|xai co vat"),

    # --- Hội Mạo Hiểm Giả ---------------------------------------------------
    _c("guildhall_enter", "guildhall_enter", "Vào Đại Sảnh Hội Mạo Hiểm Giả.", "act",
       "vao hoi mao hiem|vao dai sanh|guildhall|hoi mao hiem gia|vao guild"),
    _c("hmh_dangky", "hmh_dangky", "Đăng ký làm Mạo Hiểm Giả (ở Quầy Tiếp Tân).", "confirm",
       "dang ky mao hiem|dang ky the|lam mao hiem gia|hmh dangky"),
    _c("hmh_the", "hmh_the [@người]", "Xem Thẻ Mạo Hiểm Giả (hạng, điều kiện lên hạng).", "read",
       "the mao hiem|hang mao hiem|hmh the|xem the|hang cua toi"),
    _c("hmh_thang_hang", "hmh_thang_hang", "Xin xét duyệt thăng hạng (ở Quầy Tiếp Tân).", "act",
       "thang hang|len hang|xet duyet hang|hmh thang hang"),
    _c("goll_vi", "goll_vi [@người]", "Xem số dư Goll.", "read",
       "goll|vi goll|so du goll|bao nhieu goll"),
    _c("hmh_giao_dich", "hmh_giao_dich", "Xem tỉ giá quy đổi Goll (chỉ tham khảo).", "read",
       "ty gia|ti gia|quy doi goll|giao dich goll"),
    _c("guildhall_nhiemvu", "guildhall_nhiemvu", "Xem bảng nhiệm vụ + nhiệm vụ đang làm.", "read",
       "bang nhiem vu|xem nhiem vu|danh sach nhiem vu|nhiem vu"),
    _c("guildhall_nhan_nhiemvu", "guildhall_nhan_nhiemvu <quest_key>", "Nhận 1 nhiệm vụ (chỉ giữ 1 lúc).", "confirm",
       "nhan nhiem vu|nhan quest|lam nhiem vu"),
    _c("guildhall_nop_nhiemvu", "guildhall_nop_nhiemvu", "Nộp nhiệm vụ khi đủ giờ (roll thành/bại).", "confirm",
       "nop nhiem vu|nop quest|hoan thanh nhiem vu"),
    _c("guildhall_huy_nhiemvu", "guildhall_huy_nhiemvu", "Huỷ nhiệm vụ đang làm.", "confirm",
       "huy nhiem vu|bo nhiem vu|huy quest"),
    _c("guildhall_kho", "guildhall_kho", "Xem Kho Vật Tư (đồ ăn/uống đổi Goll).", "read",
       "kho vat tu|xem kho|kho hoi"),
    _c("guildhall_mua", "guildhall_mua <item> [số_lượng]", "Mua món ở Kho Vật Tư bằng Goll (phải đứng đúng Kho Lưu Trữ Vũ Khí/Vật Tư).", "confirm",
       "mua do|mua vat tu|mua item|mua mon|mua"),

    # --- Tháp Zenith --------------------------------------------------------
    _c("babel_status", "babel_status", "Xem tầng/quái/vị trí của lượt leo Tháp đang diễn ra (chỉ dùng TRONG Post của lượt leo).", "read",
       "tien do thap|trang thai thap|tang may|babel status|tien do tang|quai trong thap|xem thap|"
       "ket thuc tang|hoan thanh tang|don sach tang|xong tang|het quai|nhan thuong tang"),
    _c("babel_enter", "babel_enter [tầng] [@đồng_đội...]",
       "Vào Tháp Zenith, mở Post riêng cho tổ đội. Bỏ trống tầng = tầng tiếp theo chưa dọn (hoặc tầng đang Khôi Phục). "
       "Phải đứng đúng kênh Chân Tháp. Sau lệnh này người chơi phải sang Post mới, KHÔNG xếp thêm bước đánh sau nó.", "act",
       "vao thap|vao thap zenith|babel enter|leo thap|len thap|mo thap|vao tang|len tang|leo tang|chan thap|dua doi vao thap|vao tower"),
    _c("babel_leave", "babel_leave", "Rời khỏi lượt leo Tháp (chỉ dùng TRONG Post của lượt leo).", "confirm",
       "roi thap|thoat thap|babel leave|ra khoi thap|bo thap|xuong thap|"
       "roi tang|thoat tang|bo tang|ra khoi tang|thoat khoi thap|thoat khoi tang|roi khoi thap"),
    _c("babel_restore", "babel_restore", "Xem item Khôi Phục Tiến Trình Tầng (đánh lại tầng đã vượt mà không mất tiến trình), giá và trạng thái.", "read",
       "khoi phuc tang|khoi phuc tien trinh|babel restore|danh lai tang|item khoi phuc"),

    # --- Y tế ---------------------------------------------------------------
    _c("treat", "treat <phòng_khám> <@bệnh_nhân>",
       "Bác Sĩ/Y Tá hồi Sinh Mệnh Tuần cho bệnh nhân; mức ca tự suy theo % máu, ca phẫu thuật có thể thất bại (lệnh thật tự kiểm role).", "confirm",
       "chua tri|chua cho|hoi mau|hoi mau cho|treat|dieu tri|phau thuat|cuu chua|cuu nguoi|cap cuu"),
    _c("treat_injury", "treat_injury <phòng_khám> <thủ_thuật> <@bệnh_nhân>", "Chữa dứt điểm 1 loại thương tổn bằng thủ thuật (Bác Sĩ/Y Tá).", "act",
       "chua thuong ton|thu thuat|treat injury|cam mau|khang sinh|nan xuong|bang bo|nan xuong cho|"
       "nghi ngoi theo doi|giai doc|chua ngo doc|u am hoi nhiet|chua ha than nhiet|dieu tri bong|chua bong|"
       "co dinh chan thuong|dieu tri benh|chua sot|chua viem phoi|hut ma luc|giai ma thach cap cuu|"
       "hoi suc ho hap|cuu ngat nuoc|chong soc dien|chua dien giat|truyen dich mau|truyen mau|"
       "khang sinh tinh mach|hoi suc tich cuc|chua chan dong nao|chua nhiem trung|chua gay xuong|chua chay mau"),
    _c("med_status", "med_status [@người]", "Xem Sinh Mệnh Tuần + mức độ chấn thương hiện tại của mình hoặc người khác.", "read",
       "sinh menh tuan cua|sinh menh tuan|mau tuan|con bao nhieu mau|muc do chan thuong|med status|tinh trang benh nhan|kham benh"),
    _c("clinics", "clinics", "Xem danh sách phòng khám (key phòng khám dùng cho treat/treat_injury).", "read",
       "danh sach phong kham|phong kham nao|clinics"),

    # --- Gacha --------------------------------------------------------------
    _c("gacha", "gacha", "Mở bảng Gacha (chọn Banner, roll, Spark) — chưa tốn gì tới khi bấm nút.", "act",
       "gacha|quay gacha|roll|quay id|mo gacha|banner"),
    _c("gacha_rates", "gacha_rates [banner]", "Xem tỉ lệ Gacha.", "read",
       "ti le gacha|gacha rates|xem ti le|ty le"),
    _c("gacha_spark", "gacha_spark <banner>", "Đổi thẳng id Rate-Up khi đủ 200 Spark.", "confirm",
       "spark|doi spark|doi rate up"),
    _c("shards", "shards", "Xem Mảnh Vỡ theo Sinner.", "read",
       "manh vo|shards|xem manh vo"),
    _c("shard_exchange", "shard_exchange <sinner> <số_lượng>", "Đổi Mảnh Vỡ lấy Lunacy (1 = 10).", "confirm",
       "doi manh vo|shard exchange|manh vo doi lunacy"),

    # --- Id / hồ sơ ---------------------------------------------------------
    _c("id", "id", "Xem trạng thái Id đang trang bị.", "read",
       "xem id|trang thai id|id dang trang bi|id cua toi"),
    _c("id_info", "id_info <tên_id>", "Tra stat/Skill của 1 Id bất kỳ.", "read",
       "id info|thong tin id|chi tiet id|chi so id|xem truoc id"),
    _c("equip", "equip <tên_id>", "Trang bị 1 Id (bắt buộc trước khi vào trận).", "act",
       "equip|trang bi id|mac id|doi id|dung id"),
    _c("collection", "collection [@người]", "Xem Bộ Sưu Tập Id.", "read",
       "bo suu tap|collection|id da co|id so huu"),
    _c("help_skills", "help_skills", "Xem chi tiết Skill của mọi Id.", "read",
       "help skills|skill cua id|tat ca skill|danh sach skill id"),
    _c("start", "start", "Mở hồ sơ hướng dẫn nhập môn.", "read",
       "huong dan|bat dau choi|nhap mon|ho so nhap mon"),

    # --- PvP 1vs1 & Hầm Ngục (KHÔNG dùng cho Đấu Ma Pháp / Tháp) ------------
    _c("fight", "fight <@đối_thủ>", "Thách đấu PvP 1vs1 bằng Id đã /equip (KHÁC Đấu Ma Pháp: chỉ dùng khi người chơi nói rõ PvP/Id/1vs1).", "act",
       "thach dau pvp|fight|pvp|dau 1vs1|dau tay doi|thach dau bang id|dau bang id"),
    _c("dungeon", "dungeon [@đồng_đội...]", "Mở Hầm Ngục cùng đồng đội.", "confirm",
       "vao ham nguc|mo ham nguc|dungeon|ham nguc"),
    _c("quit", "quit", "Thoát ngang Hầm Ngục.", "confirm",
       "thoat ham nguc|quit|bo ham nguc"),
    _c("attack", "attack [số_quái]", "[PvP 1vs1/Hầm Ngục — KHÔNG dùng ở Đấu Ma Pháp/Tháp] Đánh thường.", "act",
       "danh ham nguc|dungeon danh|pvp danh"),
    _c("block", "block", "[PvP 1vs1/Hầm Ngục] Đỡ đòn.", "act", "do don ham nguc|dungeon do"),
    _c("evade", "evade", "[PvP 1vs1/Hầm Ngục] Né.", "act", "ne ham nguc|dungeon ne"),
    _c("focus", "focus [số_quái]", "[PvP 1vs1/Hầm Ngục] Tụ lực.", "act", "tu luc ham nguc|dungeon focus"),
    _c("skill", "skill <tên/số> [số_quái]", "[PvP 1vs1/Hầm Ngục] Dùng Skill của Id đang trang bị.", "act",
       "skill ham nguc|dung skill id|skill dungeon"),
    _c("clash", "clash [số_quái]", "[PvP 1vs1/Hầm Ngục] Chủ động lao vào Đụng Độ.", "act",
       "dung do|clash|lao vao dung do"),
    _c("awaken", "awaken", "[PvP 1vs1/Hầm Ngục] Thức tỉnh.", "act", "thuc tinh|awaken"),
    _c("ego", "ego <mục_tiêu>", "[PvP 1vs1/Hầm Ngục] Dùng E.G.O.", "act", "ego|dung ego"),
    _c("check", "check <hành_động> [target]", "Trinh sát khoảng ATK/DEF của quái/đối thủ (chỉ mình bạn thấy).", "read",
       "trinh sat|check|xem atk def"),
    _c("nham", "nham <hành_động> [target] [skill]", "Xem trước khoảng Power Clash dự kiến.", "read",
       "nham|xem truoc power clash|power clash"),
    _c("result", "result", "Xem kết quả lượt vừa rồi.", "read",
       "ket qua luot|result|luot vua roi"),
    _c("surrender", "surrender", "Đầu hàng PvP 1vs1 bằng Id (xử thua). KHÔNG dùng cho Đấu Ma Pháp.", "confirm",
       "surrender|dau hang pvp|xin thua pvp"),
    _c("dungeon_gifts", "dungeon_gifts", "Xem E.G.O Gift cả tổ đội đang có.", "read",
       "ego gift cua doi|gift to doi|dungeon gifts"),
    _c("dungeon_resend_room", "dungeon_resend_room", "Gửi lại sảnh chờ Room nếu nút cũ bị chết.", "act",
       "gui lai sanh|sanh cho room|nut chet"),
    _c("guide", "guide", "Mở cẩm nang hướng dẫn (có mục Hầm Ngục, Tháp, Đấu Ma Pháp...).", "read",
       "cam nang|guide|huong dan ham nguc|huong dan|xem huong dan"),
    _c("thua", "thua", "Đầu hàng khỏi Đấu Ma Pháp (rút khỏi giao tranh) — CHỈ chạy khi đang dính combat VÀ Sinh Mệnh Tuần < 5% trần. "
       "Đang ở trận với Bóng thì `thua` = bỏ cuộc trận Bóng (không cần máu thấp, HP/Mana thật được hoàn).", "confirm",
       "thua|xin thua|dau hang|dau hang dau ma phap|bo cuoc"),
    # Trận với Bóng (cogs/shadow_duel.py::bong). KHÔNG dùng kw "bong" đơn: trùng "bỏng" (bệnh) sau khi bỏ dấu.
    _c("bong", "bong", "Gọi Bóng (bản sao của chính người chơi) ra đánh nhau, hoặc xem tình hình trận Bóng đang diễn ra. "
       "Dùng cho cả Tranh Danh (lên Vương), Thử Thánh (lên Thánh, chỉ người đầu tiên của lưu phái) và luyện tập — hệ thống tự chọn chế độ. "
       "Bóng xuất hiện ngay sau lệnh này; các bước đánh (attack/cast/block/evade/focus) có thể xếp tiếp phía sau, target để null.", "act",
       "goi bong|trieu hoi bong|danh voi bong|dau voi bong|thach dau bong|tranh danh voi bong|luyen tap voi bong|"
       "tap voi bong|xem tran bong|bong xuat hien|ra bong|cho bong ra|thu thanh voi bong|thu thanh bong|len thanh voi bong"),
    _c("duel_list_channels", "duel_list_channels", "Xem pool kênh Đấu Ma Pháp của server.", "read",
       "kenh dau ma phap|danh sach kenh dau"),

    # --- L Corp -------------------------------------------------------------
    _c("lcorp_list", "lcorp_list", "Xem hồ sơ Dị Thường đang quản thúc.", "read",
       "di thuong|lcorp list|ho so di thuong|danh sach di thuong"),
    _c("lcorp_assign", "lcorp_assign", "Nhận việc vào 1 nhóm (Instinct/Insight/Attachment/Repression).", "act",
       "nhan viec l corp|lcorp assign|nhan viec di thuong"),
    _c("lcorp_feed", "lcorp_feed", "Hành động Instinct (cho ăn).", "act", "cho di thuong an|lcorp feed"),
    _c("lcorp_survey", "lcorp_survey", "Hành động Insight (khảo sát).", "act", "khao sat di thuong|lcorp survey"),
    _c("lcorp_bond", "lcorp_bond", "Hành động Attachment (gắn kết).", "act", "gan ket di thuong|lcorp bond"),
    _c("lcorp_suppress", "lcorp_suppress", "Hành động Repression (trấn áp).", "act", "tran ap di thuong|lcorp suppress"),
    _c("lcorp_employee", "lcorp_employee [@người]", "Xem 4 chỉ số Đức Hạnh nhân viên.", "read",
       "nhan vien l corp|duc hanh|lcorp employee|chi so duc hanh"),
    _c("lcorp_employee_list", "lcorp_employee_list", "Danh sách nhân viên L Corp theo Cấp Bậc.", "read",
       "danh sach nhan vien|lcorp employee list"),
    _c("lcorp_break_free", "lcorp_break_free", "Vùng vẫy thoát giam (chỉ trong Thread giam của mình).", "act",
       "thoat giam|vung vay|break free|tron thoat"),
    _c("lcorp_ego_gift_buy", "lcorp_ego_gift_buy", "Mua 1 E.G.O Gift bằng EnkE.", "confirm",
       "mua ego gift|ego gift buy|mua gift"),
    _c("lcorp_ego_gift_inventory", "lcorp_ego_gift_inventory", "Xem Gift đã mua chưa dùng.", "read",
       "gift da mua|ego gift inventory|xem gift"),
    _c("lcorp_ego_gift_use", "lcorp_ego_gift_use", "Dùng 1 Gift vào tổ đội Dungeon.", "confirm",
       "dung ego gift|ego gift use|dung gift"),
    _c("lcorp_ego_gift_give", "lcorp_ego_gift_give <@người>", "Tặng 1 Gift chưa dùng cho người khác.", "confirm",
       "tang ego gift|ego gift give|tang gift"),

    # --- Ô nhiễm / Ăn mòn / Fixer --------------------------------------------
    _c("apoc_status", "apoc_status", "Xem Đợt Tràn Ô Nhiễm ở kênh này.", "read",
       "dot tran|o nhiem|apoc status|dot spawn"),
    _c("apoc_engage", "apoc_engage [@đồng_đội...]", "Tham chiến ngay ở kênh có quái lan vào.", "act",
       "tham chien|apoc engage|danh dot tran"),
    _c("apoc_flee", "apoc_flee", "Rút lui khỏi trận đang tham chiến.", "confirm",
       "rut lui|apoc flee|bo chay"),
    _c("corrosion_mode", "corrosion_mode [chế_độ]", "Đổi/xem Chế Độ AI-Roleplay khi Ăn Mòn.", "act",
       "che do an mon|corrosion mode|doi che do"),
    _c("corrosion_leaderboard", "corrosion_leaderboard", "Bảng xếp hạng lây nhiễm.", "read",
       "bang xep hang an mon|corrosion leaderboard|xep hang lay nhiem"),
    _c("corrosion_squad", "corrosion_squad <@thực_thể> [@đồng_đội...]", "Rủ đồng đội đấu 1 thực thể Ăn Mòn.", "confirm",
       "corrosion squad|dau thuc the an mon|ru dong doi an mon"),
    _c("fixer_trial_claim", "fixer_trial_claim", "Hoàn thành thử thách nhận Chứng Chỉ Fixer.", "act",
       "chung chi fixer|fixer trial|thu thach fixer"),
    _c("fixer_quest", "fixer_quest", "Xem Quest cá nhân của Fixer.", "read",
       "quest fixer|fixer quest|nhiem vu fixer"),
    _c("apoc_mobs", "apoc_mobs", "Xem quái/Boss thoát ra đang chờ (chưa engage) trong kênh này.", "read",
       "quai thoat ra|apoc mobs|quai dang cho|xem quai thoat"),
    _c("apoc_takeover", "apoc_takeover [@fixer]", "Thay 1 Fixer đang AFK trong Đợt Tràn Ô Nhiễm ở kênh này bằng chính bạn.", "confirm",
       "thay fixer|tiep quan fixer|apoc takeover|thay the fixer"),
    _c("apoc_list_channels", "apoc_list_channels", "Xem kênh nào đang trong pool bị quái lan vào.", "read",
       "kenh bi quai lan|apoc list channels|kenh bi tran"),
    _c("fixer_trial_start", "fixer_trial_start", "Bắt đầu thử thách Fixer Selection.", "confirm",
       "bat dau thu thach fixer|fixer trial start|thi fixer"),
    _c("fixer_trial_status", "fixer_trial_status", "Xem tiến độ thử thách Fixer.", "read",
       "tien do thu thach fixer|fixer trial status"),
    _c("fixer_trial_abandon", "fixer_trial_abandon", "Huỷ thử thách Fixer đang dở để làm lại từ đầu.", "confirm",
       "huy thu thach fixer|fixer trial abandon|bo thu thach fixer"),
    _c("fixer_grade", "fixer_grade [@người]", "Xem hạng Fixer (Grade + Color Fixer).", "read",
       "hang fixer|grade fixer|fixer grade|xem grade"),
    _c("fixer_leaderboard", "fixer_leaderboard", "Bảng xếp hạng Fixer.", "read",
       "bang xep hang fixer|fixer leaderboard|xep hang fixer"),
    _c("fixer_weekly_stats", "fixer_weekly_stats", "Thống kê quái/Boss các Fixer hạ trong tuần.", "read",
       "thong ke fixer|fixer weekly|quai ha trong tuan"),
    _c("corrosion_status", "corrosion_status [@người]", "Xem thanh Ăn Mòn hiện tại (Tín Đồ/Bạch Tư Tế).", "read",
       "an mon|corrosion status|kpi lay nhiem|tien do an mon|thanh an mon"),
    # --- NPC Chương Dạo Đầu Tháp Zenith (chỉ xem) ---
    _c("npc_progress", "npc_progress [@người]", "Xem tiến trình Chương Dạo Đầu Tháp Zenith (mục tiêu hiện tại + thiện cảm NPC).", "read",
       "chuong dao dau|tien trinh npc|npc progress|thien cam npc|muc tieu chuong"),
    _c("npc_list_bindings", "npc_list_bindings", "Xem NPC nào đang gắn ở kênh nào.", "read",
       "npc o dau|npc list bindings|npc gan kenh|danh sach npc"),
    _c("npc_permissions", "npc_permissions <npc>", "Xem quyền hành động thật của 1 NPC.", "read",
       "quyen han npc|npc permissions"),
    _c("fixer_color_customize", "fixer_color_customize", "Tuỳ chỉnh danh xưng/role Color Fixer của bạn (đối số dạng tên tuỳ chọn, hỏi lại nếu thiếu).", "act",
       "tuy chinh color fixer|doi mau color fixer|color fixer customize"),
    _c("pray", "pray", "Cầu Nguyện (cần role Tín Đồ).", "act",
       "cau nguyen|pray"),
    # --- Ngai Vàng — Cấp 7 Thần Cấp (cogs/sword_path_god.py). Lệnh chưa có trong bot thì tự bị ẩn (xem audit). ---
    _c("ngai_vang", "ngai_vang",
       "Mở bảng Ngai Vàng: ghế Kiếm Thần / Thủy Thần / Bắc Thần của từng lưu phái, ai đang giữ, ghế trống, chờ kế tục. Bảng có nút Thách Đấu Thần (trận đấu thật chạy bằng Đấu Ma Pháp, KHÔNG phải lệnh này).", "read",
       "ngai vang|bang ngai vang|ghe than|ai la kiem than|ai la thuy than|ai la bac than|thach dau than|xem than cap|danh sach than"),
    _c("than_ke_vi", "than_ke_vi <@người>",
       "[Chỉ Thủy Thần đương nhiệm] Chỉ định người kế vị ghế Thủy Thần (lệnh thật tự kiểm quyền).", "confirm",
       "chi dinh ke vi|chi dinh nguoi ke vi|nguoi ke vi|ke vi thuy than|chon nguoi ke nhiem"),
    _c("than_nhuong", "than_nhuong <@người>",
       "[Chỉ Bắc Thần đương nhiệm] Nhường danh hiệu Bắc Thần cho một Bắc Thánh; người nhường vẫn giữ ghế (lệnh thật tự kiểm quyền).", "confirm",
       "nhuong danh hieu|nhuong bac than|trao danh hieu bac than|trao danh hieu than"),
    _c("than_mo_ghe", "than_mo_ghe",
       "[Chỉ Bắc Thần đương nhiệm] Đề nghị mở thêm ghế Bắc Thần — cần TẤT CẢ Bắc Thần đương nhiệm đồng ý.", "confirm",
       "mo them ghe|them ghe bac than|mo rong ghe than|tang ghe bac than"),
    _c("than_thoai_vi", "than_thoai_vi",
       "[Chỉ thần đương nhiệm] Thoái vị, rời ghế thần và tụt về Kiếm Thánh (không hoàn tác).", "confirm",
       "thoai vi|tu bo ngai|roi ghe than|bo ghe than|truyen lai ngoi vi"),
    _c("tuluyen_auto", "tuluyen_auto <on|off> [lap|chuan|phakhuon] [trường_phái]",
       "BẬT/TẮT tự luyện kiếm LIÊN TỤC mỗi buổi (khác sword_train = 1 buổi ngay). lap = lặp công thức tự luyện lần trước (mặc định); chuan = giáo án chuẩn MỌI Cấp (Cấp 3 theo ⭐ Gợi ý, Cấp khác luyện đúng hướng chuẩn của trường phái); phakhuon = chỉ Cấp 4 (Siêu Cấp), lệch chuẩn nhẹ để Phá Khuôn lên nhanh.", "act",
       "bat tu luyen tu dong|tat tu luyen tu dong|tu luyen tu dong|treo luyen kiem|auto luyen kiem"),
)

BY_NAME: dict[str, Cmd] = {c.name: c for c in COMMANDS}
_VALID_KINDS = ("read", "act", "confirm")
assert all(c.kind in _VALID_KINDS for c in COMMANDS), "kind sai trong prompt_command_registry"
assert len(BY_NAME) == len(COMMANDS), "trùng tên lệnh trong prompt_command_registry"
assert not (set(BY_NAME) & AI_BLOCKED), "lệnh bị cấm lọt vào danh mục"


# ---------------------------------------------------------------------------
# Hàm thuần
# ---------------------------------------------------------------------------
def arity(cmd: Cmd) -> tuple[int, int]:
    """(tối thiểu, tối đa) số tham số, suy từ cú pháp: <x> bắt buộc, [x] tuỳ chọn, '...' = nhiều."""
    required = len(re.findall(r"<[^>]+>", cmd.usage))
    optional = len(re.findall(r"\[[^\]]+\]", cmd.usage))
    if "..." in cmd.usage:
        return required, max(required + optional, MAX_VARIADIC_ARGS)
    return required, required + optional


def prompt_line(cmd: Cmd) -> str:
    tag = " [cần xác nhận]" if cmd.kind == "confirm" else ""
    return f"{cmd.name} | {cmd.usage} | {cmd.desc}{tag}"


def _phrase_in(norm_text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {norm_text} "


def score(cmd: Cmd, norm_text: str) -> int:
    total = 0
    for phrase in (*cmd.kw, cmd.name.replace("_", " ")):
        if phrase and _phrase_in(norm_text, phrase):
            total += 2 if " " in phrase else 1
    return total


def select(prompt: str, available: dict[str, Cmd],
           limit: int = MAX_COMMANDS_IN_PROMPT,
           min_fill: int = MIN_COMMANDS_IN_PROMPT) -> dict[str, Cmd]:
    """Chọn các lệnh ĐƯA VÀO PROMPT (cùng ý tưởng select_skill_candidates): lệnh có từ khoá
    trùng câu người chơi lên đầu; nếu ít hơn `min_fill` thì bù theo thứ tự danh mục."""
    norm_text = _norm(prompt)
    scored = [(-score(c, norm_text), idx, c) for idx, c in enumerate(COMMANDS) if c.name in available]
    scored.sort(key=lambda r: (r[0], r[1]))
    chosen = [c for s, _, c in scored if s < 0][:limit]
    if len(chosen) < min_fill:
        for _, _, c in scored:
            if c not in chosen:
                chosen.append(c)
            if len(chosen) >= min_fill:
                break
    return {c.name: c for c in chosen}


def auto_hit(norm_text: str) -> bool:
    """Bộ lọc RẺ cho chế độ tự động (chat thường): chỉ coi là "giống lệnh game" khi có CỤM
    ≥ 2 từ trong từ khoá (VD 'che bien', 'nguyen lieu', 'nhan nhiem vu'). Từ đơn như 'xem',
    'mua' quá hay xuất hiện khi chat -> không kích hoạt AI (gõ `!lenh ...` thì không bị lọc)."""
    for c in COMMANDS:
        for phrase in c.kw:
            if " " in phrase and _phrase_in(norm_text, phrase):
                return True
    return False


# Kênh gắn NPC (Hội Mạo Hiểm): NPC trả lời MỌI tin thường -> câu điều khiển không tới được AI. Lối đi
# hẹp: câu CHÍNH XÁC là 1 lệnh XEM (kind=read) thì chạy thẳng lệnh đó, không qua AI, không tốn quota.
FAST_FILLER = frozenset({"xem", "check", "kiem", "tra", "coi", "mo", "cho", "toi", "minh"})
# Lệnh NPC tự xử lý bằng nhập vai/hành động (npc_actions: nhận-nộp nhiệm vụ, đổi Goll, kho) -> để NPC lo.
NPC_OWNED = frozenset({"guildhall_nhiemvu", "guildhall_kho", "hmh_giao_dich"})
FAST_MAX_TOKENS = 6
# Câu hỏi có thể là nói với chính NPC ("ở đâu?") -> không chạy nhanh, để NPC trả lời.
FAST_SKIP_PHRASES = frozenset({"o dau", "dang o dau"})


def fast_read_command(text: str, has_command) -> str | None:
    """Tên lệnh `read` nếu câu khớp NGUYÊN CỤM từ khoá (hoặc tên lệnh), cho phép đứng sau vài từ đệm
    (xem/check/cho tôi...). Không khớp nguyên cụm -> None (để NPC nhập vai trả lời như thường)."""
    toks = _norm(text).split()
    if not toks or len(toks) > FAST_MAX_TOKENS:
        return None
    stripped = list(toks)
    while stripped and stripped[0] in FAST_FILLER:
        stripped.pop(0)
    phrases = {" ".join(toks)}
    if stripped:
        phrases.add(" ".join(stripped))
    phrases -= FAST_SKIP_PHRASES
    if not phrases:
        return None
    for c in COMMANDS:
        if c.kind != "read" or c.name in NPC_OWNED or c.name in AI_BLOCKED or not has_command(c.name):
            continue
        if c.name.replace("_", " ") in phrases or phrases & set(c.kw):
            return c.name
    return None


def audit(bot_has_command, guide_command_names: set[str]) -> dict[str, list[str]]:
    """So danh mục với bot thật + với các lệnh nhắc trong guide (trang KHÔNG phải Admin).
        missing_in_bot — có trong danh mục nhưng bot không có lệnh prefix/hybrid này (VD lệnh
                         Slash thuần: không gọi hộ được) -> tự bị ẩn khỏi prompt.
        not_in_registry — guide nhắc nhưng danh mục chưa có (có thể là lệnh Admin nhắc kèm — chỉ
                          để rà soát bằng mắt)."""
    missing = sorted(n for n in BY_NAME if not bot_has_command(n))
    unknown = sorted(n for n in guide_command_names if n not in BY_NAME and n not in AI_BLOCKED)
    return {"missing_in_bot": missing, "not_in_registry": unknown}