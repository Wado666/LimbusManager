"""core/guild_rank.py

Logic THUẦN (KHÔNG import discord) cho "Thẻ Mạo Hiểm Giả" — đăng ký + leo 9 Cấp Bậc
(data/guild_ranks.py: Đá -> Đồng -> Sắt/Thép -> Bạc -> Vàng -> Bạch Kim -> Mithril ->
Orichalcum/Anh Hùng -> Cứu Thế), ĐÚNG 4 cơ chế thăng hạng mô tả trong ảnh gốc
(xem docstring data/guild_ranks.py để biết đầy đủ lore).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/guild_quests.py,
core/goll.py, core/clinic.py. cogs/guild_hall.py tự lo build embed/lệnh + gate zone
(phải đứng đúng 🗂️ Quầy Tiếp Tân để /guildhall_dangky và /guildhall_thang_hang).

===================================================================
STATE — bot.guild_rank_state : dict[user_id, dict]
===================================================================
    {
        "rank": str,                       # 1 key trong data.guild_ranks.RANK_ORDER
        "total_quest_success": int,        # tổng số nhiệm vụ ĐÃ NỘP THÀNH CÔNG (mọi hạng)
        "tier_quest_success": dict[str,int] # {"dong":.., "bac":.., "vang":.., "bach_kim":..}
    }
Chưa có entry trong dict này = CHƯA đăng ký làm Mạo Hiểm Giả (is_registered() False,
get_rank() trả None) — KHÔNG được nhận/nộp nhiệm vụ (cogs/guild_hall.py tự chặn ở
guildhall_nhan_nhiemvu()).

⚠️ (SỬA BUG) Field này TRƯỚC ĐÂY CHƯA TỪNG được persist ở core/storage.py — mỗi lần
bot restart, toàn bộ tiến trình thăng hạng bị xoá sạch. Đã bổ sung "guild_rank_state"
vào core/storage.py::_serialize()/load_state(). admin_add_quest_progress() bên dưới
(MỚI) dùng để Admin BÙ LẠI thủ công số nhiệm vụ đã mất do bug này, KHÔNG cần người
chơi nộp lại từng nhiệm vụ thật.

===================================================================
NGƯỠNG THĂNG HẠNG (TOÀN BỘ là ƯỚC LƯỢNG BAN ĐẦU/ASSUMPTION, cùng tinh thần
data/identity_tiers.py — chỉnh trực tiếp các hằng số bên dưới để cân bằng lại, KHÔNG
cần sửa logic attempt_rank_up()):
===================================================================
    Đá -> Đồng          : total_quest_success >= QUEST_COUNT_FOR_DONG (3)
    Đồng -> Sắt/Thép     : total_quest_success >= QUEST_COUNT_FOR_SAT_THEP (8)
    Sắt/Thép -> Bạc      : total_quest_success >= QUEST_COUNT_FOR_BAC (15) VÀ
                            tier_quest_success["vang"] >= 1 (đã qua ÍT NHẤT 1 nhiệm vụ
                            ĐỘT PHÁ hạng Vàng — xem BREAKTHROUGH_TIER_FOR_BAC).
    Bạc -> Vàng          : total_quest_success >= QUEST_COUNT_FOR_VANG (25) VÀ
                            tier_quest_success["bach_kim"] >= 1 (đột phá hạng Bạch Kim
                            — xem BREAKTHROUGH_TIER_FOR_VANG). Vàng = TRẦN tự xét duyệt
                            của 1 chi nhánh địa phương.
    Vàng -> Bạch Kim     : core.babel_tower.get_highest_floor_cleared() >= 200 (dọn
                            sạch trọn Vùng I — Ngoại Vi, "Kỳ Thi Sát Hạch Tổng Hội").
    Bạch Kim -> Mithril  : highest_floor_cleared >= 600 (dọn sạch Vùng II — Trung Tầng).
    Mithril -> Orichalcum: highest_floor_cleared >= 1000 (dọn sạch Vùng III — Tầng Sâu,
                            VÙNG SÂU NHẤT hiện có của Tháp Zenith).
    Orichalcum -> Cứu Thế : KHÔNG có đường tự động — attempt_rank_up() LUÔN trả về
                            reason="legendary_admin_only" ở bước này, CHỈ admin_set_rank()
                            (Owner/Admin gọi tay) mới gán được, đúng tinh thần "Đặc Cách
                            Thăng Hạng Cấp Tốc"/thành tích đặc biệt trong lore, KHÔNG
                            phải cày số liệu mà lên được.
"""
from data.guild_ranks import RANK_ORDER, rank_index, next_rank

QUEST_COUNT_FOR_DONG = 3
QUEST_COUNT_FOR_SAT_THEP = 8
QUEST_COUNT_FOR_BAC = 15
QUEST_COUNT_FOR_VANG = 25

BREAKTHROUGH_TIER_FOR_BAC = "vang"        # data/guild_quests.py::TIER_ORDER key thật.
BREAKTHROUGH_TIER_FOR_VANG = "bach_kim"

BABEL_FLOOR_FOR_BACH_KIM = 200
BABEL_FLOOR_FOR_MITHRIL = 600
BABEL_FLOOR_FOR_ORICHALCUM = 1000


# ---------------------------------------------------------------
# STATE THÔ
# ---------------------------------------------------------------
def _state(bot) -> dict:
    if not hasattr(bot, "guild_rank_state"):
        bot.guild_rank_state = {}
    return bot.guild_rank_state


def _new_entry() -> dict:
    return {
        "rank": RANK_ORDER[0],
        "total_quest_success": 0,
        "tier_quest_success": {},
    }


def is_registered(bot, user_id: int) -> bool:
    return user_id in _state(bot)


def get_rank(bot, user_id: int) -> str | None:
    """None nếu CHƯA đăng ký — KHÁC hẳn 'đang ở Hạng Đá' (Hạng Đá VẪN là 1 rank string
    thật, "da", chỉ trả None khi hoàn toàn chưa có entry)."""
    entry = _state(bot).get(user_id)
    return entry["rank"] if entry is not None else None


def register(bot, user_id: int) -> bool:
    """Đăng ký làm Mạo Hiểm Giả lần đầu — bắt đầu ĐÚNG ở Hạng Đá (xem lore). Trả về
    True nếu VỪA đăng ký, False nếu đã đăng ký từ trước (idempotent, KHÔNG reset tiến
    độ nếu gọi lặp)."""
    state = _state(bot)
    if user_id in state:
        return False
    state[user_id] = _new_entry()
    return True


def get_progress(bot, user_id: int) -> dict | None:
    """Bản sao progress thô {"rank","total_quest_success","tier_quest_success"} — None
    nếu chưa đăng ký."""
    entry = _state(bot).get(user_id)
    if entry is None:
        return None
    return {
        "rank": entry["rank"],
        "total_quest_success": entry["total_quest_success"],
        "tier_quest_success": dict(entry["tier_quest_success"]),
    }


def record_quest_result(bot, user_id: int, quest_tier: str, success: bool) -> None:
    """Gọi 1 LẦN mỗi khi cogs/guild_hall.py::guildhall_nop_nhiemvu() vừa nộp xong 1
    nhiệm vụ (SAU khi core.guild_quests.complete_quest() trả kết quả) — CHỈ cộng dồn
    nếu `success` True (thất bại KHÔNG tính vào tiến độ thăng hạng, đúng lore "chỉ
    nhiệm vụ HOÀN THÀNH mới tính"). No-op AN TOÀN nếu `user_id` CHƯA đăng ký (không nên
    xảy ra — cogs/guild_hall.py đã chặn nhận nhiệm vụ nếu chưa đăng ký — nhưng không
    raise lỗi nếu lỡ xảy ra, tránh crash `/guildhall_nop_nhiemvu`)."""
    if not success:
        return
    entry = _state(bot).get(user_id)
    if entry is None:
        return
    entry["total_quest_success"] = entry.get("total_quest_success", 0) + 1
    tiers = entry.setdefault("tier_quest_success", {})
    tiers[quest_tier] = tiers.get(quest_tier, 0) + 1


# ---------------------------------------------------------------
# ĐIỀU KIỆN THĂNG HẠNG — tách riêng hàm CHECK (không sửa state) khỏi hàm ÁP DỤNG
# (attempt_rank_up() bên dưới), để cogs/guild_hall.py dùng CÙNG 1 nguồn khi vừa HIỂN
# THỊ tiến độ (/guildhall_the) vừa THỰC SỰ thăng hạng (/guildhall_thang_hang).
# ---------------------------------------------------------------
def _requirement_for(bot, user_id: int, current_rank: str, entry: dict) -> dict:
    """Trả về {"met": bool, "lines": list[str]} — mỗi phần tử `lines` là 1 dòng mô tả
    ĐÚNG 1 điều kiện con (kèm tiến độ hiện tại/mốc cần đạt), "met" True CHỈ KHI toàn bộ
    điều kiện con đều đạt. Hạng "cuu_the_chu" (đã ở trần) hoặc "orichalcum" (bước lên
    Cứu Thế — KHÔNG có đường tự động) trả "met": False kèm 1 dòng giải thích riêng,
    KHÔNG liệt kê điều kiện số liệu nào (vì không có)."""
    total = entry.get("total_quest_success", 0)
    tiers = entry.get("tier_quest_success", {})

    if current_rank == "da":
        need = QUEST_COUNT_FOR_DONG
        return {
            "met": total >= need,
            "lines": [f"📜 Nhiệm vụ hoàn thành: **{total}/{need}**"],
        }
    if current_rank == "dong":
        need = QUEST_COUNT_FOR_SAT_THEP
        return {
            "met": total >= need,
            "lines": [f"📜 Nhiệm vụ hoàn thành: **{total}/{need}**"],
        }
    if current_rank == "sat_thep":
        need_total = QUEST_COUNT_FOR_BAC
        need_tier = 1
        have_tier = tiers.get(BREAKTHROUGH_TIER_FOR_BAC, 0)
        return {
            "met": total >= need_total and have_tier >= need_tier,
            "lines": [
                f"📜 Nhiệm vụ hoàn thành: **{total}/{need_total}**",
                f"⚔️ Nhiệm vụ Đột Phá (hạng 🟡 Vàng) đã qua: **{have_tier}/{need_tier}**",
            ],
        }
    if current_rank == "bac":
        need_total = QUEST_COUNT_FOR_VANG
        need_tier = 1
        have_tier = tiers.get(BREAKTHROUGH_TIER_FOR_VANG, 0)
        return {
            "met": total >= need_total and have_tier >= need_tier,
            "lines": [
                f"📜 Nhiệm vụ hoàn thành: **{total}/{need_total}**",
                f"⚔️ Nhiệm vụ Đột Phá (hạng ⚪✨ Bạch Kim) đã qua: **{have_tier}/{need_tier}**",
            ],
        }

    # Từ Vàng trở lên — "Kỳ Thi Sát Hạch Tổng Hội", mô phỏng bằng Tháp Zenith.
    from core import babel_tower
    highest_floor = babel_tower.get_highest_floor_cleared(bot, user_id)

    if current_rank == "vang":
        need = BABEL_FLOOR_FOR_BACH_KIM
        return {
            "met": highest_floor >= need,
            "lines": [f"🗼 Tầng Tháp Zenith đã dọn sạch: **{highest_floor}/{need}** (Vùng I — Ngoại Vi)"],
        }
    if current_rank == "bach_kim":
        need = BABEL_FLOOR_FOR_MITHRIL
        return {
            "met": highest_floor >= need,
            "lines": [f"🗼 Tầng Tháp Zenith đã dọn sạch: **{highest_floor}/{need}** (Vùng II — Trung Tầng)"],
        }
    if current_rank == "mithril":
        need = BABEL_FLOOR_FOR_ORICHALCUM
        return {
            "met": highest_floor >= need,
            "lines": [f"🗼 Tầng Tháp Zenith đã dọn sạch: **{highest_floor}/{need}** (Vùng III — Tầng Sâu)"],
        }

    # "orichalcum" (bước lên Cứu Thế) hoặc "cuu_the_chu" (đã ở trần).
    return {
        "met": False,
        "lines": ["👑 Không có điều kiện số liệu nào — chỉ được phong qua Đặc Cách của Tổng Hội (Admin)."],
    }


def requirement_lines(bot, user_id: int) -> list[str] | None:
    """Danh sách dòng mô tả điều kiện thăng hạng KẾ TIẾP — None nếu CHƯA đăng ký hoặc
    ĐÃ ở hạng cao nhất (Cứu Thế, không còn hạng nào để lên nữa)."""
    entry = _state(bot).get(user_id)
    if entry is None:
        return None
    current_rank = entry["rank"]
    if next_rank(current_rank) is None:
        return None
    return _requirement_for(bot, user_id, current_rank, entry)["lines"]


def attempt_rank_up(bot, user_id: int) -> dict:
    """Thử THĂNG HẠNG NGAY 1 bậc (chỉ 1 bậc/lần gọi, KHÔNG tự "leo liên hoàn" dù thừa
    điều kiện nhiều bậc cùng lúc — người chơi gọi lại lệnh 1 lần nữa nếu vẫn đủ điều
    kiện của hạng kế tiếp, để mỗi lần thăng hạng đều có 1 thông báo riêng, đúng cảm
    giác "được xét duyệt từng đợt"). Trả về:
        {"ok": False, "reason": "not_registered"}
        {"ok": False, "reason": "max_rank"} — đã ở Cứu Thế, không còn gì để lên.
        {"ok": False, "reason": "legendary_admin_only", "current_rank": str}
            — đang ở Orichalcum, bước lên Cứu Thế KHÔNG có đường tự động.
        {"ok": False, "reason": "requirements_not_met", "current_rank": str,
         "next_rank": str, "lines": list[str]} — chưa đủ điều kiện, `lines` mô tả tiến
            độ hiện tại (dùng để báo lỗi chi tiết cho người chơi).
        {"ok": True, "old_rank": str, "new_rank": str} — VỪA thăng hạng thành công.
    """
    entry = _state(bot).get(user_id)
    if entry is None:
        return {"ok": False, "reason": "not_registered"}

    current_rank = entry["rank"]
    target_rank = next_rank(current_rank)
    if target_rank is None:
        return {"ok": False, "reason": "max_rank"}

    if current_rank == "orichalcum":
        return {"ok": False, "reason": "legendary_admin_only", "current_rank": current_rank}

    result = _requirement_for(bot, user_id, current_rank, entry)
    if not result["met"]:
        return {
            "ok": False,
            "reason": "requirements_not_met",
            "current_rank": current_rank,
            "next_rank": target_rank,
            "lines": result["lines"],
        }

    entry["rank"] = target_rank
    return {"ok": True, "old_rank": current_rank, "new_rank": target_rank}


def admin_set_rank(bot, user_id: int, rank_key: str) -> bool:
    """[ADMIN] Gán THẲNG 1 hạng bất kỳ (kể cả Cứu Thế — Đặc Cách Thăng Hạng Cấp
    Tốc, xem docstring đầu file) — tự đăng ký luôn nếu `user_id` CHƯA có Thẻ Mạo Hiểm
    Giả. Trả về False (KHÔNG làm gì) nếu `rank_key` không hợp lệ, True nếu đã gán
    thành công. KHÔNG động tới total_quest_success/tier_quest_success — Admin ép hạng
    không xoá sạch lịch sử nhiệm vụ đã tích luỹ."""
    if rank_index(rank_key) < 0:
        return False
    state = _state(bot)
    entry = state.setdefault(user_id, _new_entry())
    entry["rank"] = rank_key
    return True


def admin_add_quest_progress(bot, user_id: int, count: int, tier: str | None = None) -> dict:
    """[ADMIN, MỚI] Cộng THẲNG `count` vào total_quest_success (VÀ vào
    tier_quest_success[tier] nếu `tier` được truyền) — dùng để BÙ LẠI thủ công số
    nhiệm vụ đã hoàn thành bị MẤT do bug (VD guild_rank_state trước đây chưa được
    core/storage.py persist đúng, xem ghi chú đầu file), KHÔNG bắt người chơi phải
    nộp lại từng nhiệm vụ thật ngoài đời để lấy lại đúng con số đã có trước đó.

    Tự `register()` (đăng ký Hạng Đá) nếu `user_id` CHƯA có Thẻ Mạo Hiểm Giả — Admin
    không cần bắt người chơi tự đăng ký trước khi bù.

    `count` CÓ THỂ ÂM (trừ bớt nếu Admin lỡ bù dư tay) — cả 2 field đều kẹp SÀN 0,
    KHÔNG cho âm.

    `tier` — TUỲ CHỌN, 1 trong data/guild_quests.py::TIER_ORDER ("dong"/"bac"/"vang"/
    "bach_kim"). Truyền vào nếu muốn bù ĐÚNG cả điều kiện "Nhiệm vụ Đột Phá" (VD
    tier_quest_success["vang"] >= 1 để đủ điều kiện Sắt/Thép -> Bạc, xem
    BREAKTHROUGH_TIER_FOR_BAC/BREAKTHROUGH_TIER_FOR_VANG) — bỏ trống (None) nếu CHỈ
    cần cộng vào tổng chung, không quan tâm tier cụ thể.

    Trả về progress MỚI (dict giống hệt get_progress(), không bao giờ None vì đã tự
    đăng ký ở trên nếu cần)."""
    register(bot, user_id)
    state = _state(bot)
    entry = state[user_id]
    entry["total_quest_success"] = max(0, entry.get("total_quest_success", 0) + count)
    if tier is not None:
        tiers = entry.setdefault("tier_quest_success", {})
        tiers[tier] = max(0, tiers.get(tier, 0) + count)
    return get_progress(bot, user_id)