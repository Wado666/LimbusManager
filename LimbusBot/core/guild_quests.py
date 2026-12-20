"""core/guild_quests.py

Logic THUẦN (KHÔNG import discord) cho Bảng Nhiệm Vụ — nhận/nộp/huỷ 1 nhiệm vụ
(data/guild_quests.py). MỖI người TỐI ĐA 1 nhiệm vụ đang hoạt động, persist qua
core/storage.py.

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/hunger.py,
core/goll.py, core/clinic.py. cogs/guild_hall.py tự lo build embed/lệnh + kiểm tra
đứng đúng zone "📜 Bảng Nhiệm Vụ" trước khi gọi accept_quest()/complete_quest().

State: bot.guild_quest_state — dict[user_id, {"quest_key": str, "accepted_at": epoch,
"progress": int (CHỈ có mặt với quest type "kill_count", xem bên dưới)}].

===================================================================
🆕 3 LOẠI NHIỆM VỤ ("type" trong data/guild_quests.py) — mỗi loại "ready" (đủ điều
kiện nộp) theo 1 tiêu chí KHÁC NHAU hoàn toàn:
===================================================================
    1. "wait" (MẶC ĐỊNH nếu quest KHÔNG ghi field "type" — 8 nhiệm vụ Đồng/Bạc/Vàng/
       Bạch Kim cũ giữ NGUYÊN 100% hành vi, không cần sửa data cũ) — theo THỜI GIAN
       THẬT trôi qua kể từ accepted_at, đúng tinh thần "tự tính lại mỗi lần đọc" của
       core/hunger.py (KHÔNG cần task loop riêng).

    2. "fetch_material" (MỚI) — "Săn Chiến Lợi Phẩm": ready khi Kho Đồ hiện tại
       (core/monster_materials.py, CHUNG 1 nguồn với Nguyên Liệu rơi từ Tháp Zenith/
       Nhiệm Vụ Vàng-Bạch Kim) của user_id có ĐỦ `quest["required_count"]` nguyên liệu
       `quest["material_key"]` — KHÔNG liên quan thời gian, có thể đứng chờ 0 giây nếu
       vốn đã có sẵn đủ trong kho. Nộp thành công -> TRỪ THẲNG đúng số nguyên liệu vừa
       dùng để nộp (KHÔNG hoàn lại nếu sau đó thất bại gì khác — do type này LUÔN
       success=True, xem complete_quest()).

    3. "kill_count" (MỚI) — "Nhiệm Vụ Diệt Trừ/Ủy Thác": ready khi tiến độ CỘNG DỒN
       (field "progress" trong state, KHÔNG có ở quest type khác) đạt
       `quest["required_kills"]`. Tiến độ CHỈ tăng qua register_kill_progress() —
       cogs/babel_party.py gọi hàm đó MỖI LẦN 1 THÀNH VIÊN dọn sạch xong 1 tầng Tháp
       Zenith, cộng dồn ĐÚNG số quái vừa hạ ở tầng đó (KHÔNG phải cộng 1 mỗi lần gọi).
       2 field lọc TÙY CHỌN trên quest:
           - "region_key": None (mặc định, tính MỌI Vùng) hoặc 1 key cụ thể
             (data/babel_floors.py::BABEL_REGIONS) — CHỈ tính quái ở đúng Vùng đó.
           - "boss_only": False (mặc định, tính CẢ tầng thường lẫn tầng Boss) hoặc True
             (CHỈ tính tầng Boss — mid-boss/Boss Giữ Tầng/Boss Vùng/Boss Cuối, dùng cho
             kiểu "bounty diệt 1 con Boss cụ thể", thường đi kèm required_kills=1).
       Người chơi KHÔNG cần tự báo tiến độ — cứ leo tháp bình thường trong lúc đang
       giữ quest này, tiến độ tự cộng ngầm, quay lại Bảng Nhiệm Vụ nộp khi đã đủ.

Cả 3 loại đều dùng CHUNG accept_quest()/abandon_quest()/complete_quest() — Cog gọi y
hệt cách cũ, KHÔNG cần tự rẽ nhánh theo type (trừ lúc HIỂN THỊ tiến độ đẹp hơn, xem
gợi ý ở active_quest_info() bên dưới).

===================================================================
🆕 GIỚI HẠN LƯỢT/NGÀY ("daily_limit" TUỲ CHỌN trong data/guild_quests.py):
===================================================================
1 quest có thể khai thêm field "daily_limit": int (VD 3) — số lần TỐI ĐA được phép
NỘP (complete_quest(), dù thành công hay thất bại — xem lý do ở complete_quest())
đúng quest_key đó trong 1 NGÀY THEO GIỜ VIỆT NAM (UTC+7, reset lúc 0h00 — bot phục vụ
cộng đồng nói tiếng Việt là chính, KHÔNG dùng mốc UTC nửa đêm). Quest KHÔNG ghi field
này (VD 4 nhiệm vụ Đồng/Bạc gốc) = KHÔNG giới hạn, hành vi CŨ giữ nguyên 100%.

⚠️ Giới hạn tính theo (user_id, quest_key) — 2 quest_key KHÁC NHAU cùng tier vẫn có
lượt/ngày ĐỘC LẬP nhau (VD hết lượt "tham_do_khu_vuc_moi" hôm nay không ảnh hưởng gì
tới lượt còn lại của "ho_tro_don_trai", dù cả 2 cùng hạng Vàng).

Tính lại NGAY MỖI LẦN ĐỌC (get_daily_count()/daily_remaining()), giống đúng tinh thần
core/hunger.py::_apply_decay() — KHÔNG cần task loop riêng canh đúng 0h00, kể cả bot
tắt/restart qua nhiều ngày vẫn tự nhận ra "đã sang ngày mới" ở lần đọc/ghi đầu tiên
sau khi bật lại.

State: bot.guild_quest_daily_state — dict[user_id, dict[quest_key, {"day": "YYYY-MM-DD"
(giờ VN), "count": int}]].
"""
import random
import time
from datetime import datetime, timedelta, timezone

from data.guild_quests import get_quest
from core import monster_materials

CONSOLATION_RATIO = 0.25  # % reward_min nhận được khi THẤT BẠI (CHỈ áp dụng type "wait").

VN_TZ = timezone(timedelta(hours=7))  # Giờ Việt Nam (UTC+7) — mốc reset lượt/ngày.


def _state(bot) -> dict:
    if not hasattr(bot, "guild_quest_state"):
        bot.guild_quest_state = {}
    return bot.guild_quest_state


def _quest_type(quest: dict) -> str:
    """"type" của 1 quest data — "wait" nếu quest KHÔNG ghi field này (toàn bộ 8
    nhiệm vụ Đồng/Bạc/Vàng/Bạch Kim cũ), an toàn 100% ngược với data cũ."""
    return quest.get("type", "wait")


# =================================================================
# 🔁 GIỚI HẠN LƯỢT/NGÀY — xem docstring đầu file.
# =================================================================
def _today_key() -> str:
    """Chuỗi 'YYYY-MM-DD' theo giờ Việt Nam (UTC+7) — mốc reset là 00:00 giờ VN."""
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _daily_state(bot) -> dict:
    if not hasattr(bot, "guild_quest_daily_state"):
        bot.guild_quest_daily_state = {}
    return bot.guild_quest_daily_state


def daily_limit_for(quest: dict) -> int | None:
    """None nếu quest KHÔNG giới hạn ngày (KHÔNG có field "daily_limit")."""
    return quest.get("daily_limit")


def get_daily_count(bot, user_id: int, quest_key: str) -> int:
    """Số lần ĐÃ NỘP (complete_quest(), thành công lẫn thất bại) đúng `quest_key` này
    trong ĐÚNG ngày hôm nay (giờ VN) — tự trả về 0 nếu entry lưu từ 1 ngày KHÁC (không
    cần task loop canh 0h00, tự nhận ra ngày mới ngay lần đọc đầu tiên)."""
    entry = _daily_state(bot).get(user_id, {}).get(quest_key)
    if entry is None or entry.get("day") != _today_key():
        return 0
    return entry.get("count", 0)


def _bump_daily_count(bot, user_id: int, quest_key: str) -> int:
    """Gọi 1 LẦN mỗi khi complete_quest() vừa xử lý xong 1 quest CÓ daily_limit (dù
    thành công hay thất bại — 1 lượt "wait" thất bại vẫn tốn nguyên thời gian chờ +
    1 lượt trong ngày, không nên miễn phí thử lại vô hạn). Trả về count MỚI (sau khi
    cộng), tự reset về 1 nếu entry cũ thuộc ngày khác."""
    state = _daily_state(bot).setdefault(user_id, {})
    today = _today_key()
    entry = state.get(quest_key)
    if entry is None or entry.get("day") != today:
        entry = {"day": today, "count": 0}
    entry["count"] = entry.get("count", 0) + 1
    state[quest_key] = entry
    return entry["count"]


def daily_remaining(bot, user_id: int, quest_key: str, quest: dict) -> int | None:
    """None nếu quest KHÔNG giới hạn ngày — số lượt CÒN LẠI hôm nay (kẹp sàn 0) nếu
    CÓ giới hạn."""
    limit = daily_limit_for(quest)
    if limit is None:
        return None
    return max(0, limit - get_daily_count(bot, user_id, quest_key))


def seconds_until_reset() -> float:
    """Số giây THẬT còn lại tới mốc reset kế tiếp (0h00 giờ VN của ngày hôm sau) —
    dùng để báo "còn X nữa mới có lượt mới" khi người chơi đã dùng hết daily_limit."""
    now_vn = datetime.now(VN_TZ)
    next_reset = (now_vn + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(0.0, (next_reset - now_vn).total_seconds())


def get_active_entry(bot, user_id: int) -> dict | None:
    """Entry THÔ đang lưu ("quest_key", "accepted_at", + "progress" nếu type
    "kill_count"), None nếu không có nhiệm vụ nào đang hoạt động."""
    return _state(bot).get(user_id)


def active_quest_info(bot, user_id: int) -> dict | None:
    """Thông tin ĐẦY ĐỦ về nhiệm vụ đang hoạt động của `user_id` — None nếu không có
    gì đang làm, HOẶC nếu entry lưu trỏ tới 1 quest_key đã bị xoá khỏi GUILD_QUESTS
    (dữ liệu cũ — tự dọn sạch entry rác đó luôn, coi như huỷ).

    Trả về (LUÔN có, mọi type): {"quest_key", "quest", "accepted_at", "type", "ready"}
    Kèm thêm theo ĐÚNG type (Cog dùng để hiển thị tiến độ đẹp hơn nếu muốn, KHÔNG bắt
    buộc phải đọc — "ready" đã đủ để biết nộp được chưa):
        "wait"           -> + "elapsed_seconds", "remaining_seconds" (0 nếu đã đủ giờ).
        "fetch_material" -> + "material_key", "have", "required".
        "kill_count"     -> + "progress", "required_kills", "region_key", "boss_only".
    """
    entry = get_active_entry(bot, user_id)
    if entry is None:
        return None
    quest = get_quest(entry["quest_key"])
    if quest is None:
        del _state(bot)[user_id]
        return None

    qtype = _quest_type(quest)
    base = {
        "quest_key": entry["quest_key"],
        "quest": quest,
        "accepted_at": entry["accepted_at"],
        "type": qtype,
    }

    if qtype == "fetch_material":
        have = monster_materials.get_material_count(bot, user_id, quest["material_key"])
        required = quest["required_count"]
        base.update({
            "material_key": quest["material_key"],
            "have": have,
            "required": required,
            "ready": have >= required,
        })
        return base

    if qtype == "kill_count":
        progress = entry.get("progress", 0)
        required = quest["required_kills"]
        base.update({
            "progress": progress,
            "required_kills": required,
            "region_key": quest.get("region_key"),
            "boss_only": bool(quest.get("boss_only")),
            "ready": progress >= required,
        })
        return base

    # "wait" — hành vi GỐC, giữ NGUYÊN không đổi 1 chữ so với bản cũ.
    elapsed = max(0.0, time.time() - entry["accepted_at"])
    remaining = max(0.0, quest["duration_seconds"] - elapsed)
    base.update({
        "elapsed_seconds": elapsed,
        "remaining_seconds": remaining,
        "ready": remaining <= 0,
    })
    return base


def accept_quest(bot, user_id: int, quest_key: str) -> dict:
    """Nhận 1 nhiệm vụ MỚI — trả về:
        {"ok": False, "reason": "invalid_quest"} — quest_key không tồn tại.
        {"ok": False, "reason": "already_active", "info": dict} — đang ôm 1 nhiệm vụ
            khác rồi (dùng abandon_quest() trước).
        {"ok": False, "reason": "daily_limit_reached", "limit": int,
         "daily_count_today": int, "reset_in_seconds": float} — quest_key này CÓ
            daily_limit và đã dùng hết lượt hôm nay (giờ VN) — KHÔNG áp dụng cho quest
            không khai "daily_limit".
        {"ok": True, "quest_key": str, "quest": dict} — nhận thành công.
    """
    quest = get_quest(quest_key)
    if quest is None:
        return {"ok": False, "reason": "invalid_quest"}

    existing = active_quest_info(bot, user_id)
    if existing is not None:
        return {"ok": False, "reason": "already_active", "info": existing}

    limit = daily_limit_for(quest)
    if limit is not None:
        done_today = get_daily_count(bot, user_id, quest_key)
        if done_today >= limit:
            return {
                "ok": False,
                "reason": "daily_limit_reached",
                "limit": limit,
                "daily_count_today": done_today,
                "reset_in_seconds": seconds_until_reset(),
            }

    entry = {"quest_key": quest_key, "accepted_at": time.time()}
    if _quest_type(quest) == "kill_count":
        entry["progress"] = 0  # CHỈ type này cần đếm dồn — 2 type còn lại đọc trực
                                 # tiếp từ đồng hồ (wait) hoặc Kho Đồ (fetch_material).
    _state(bot)[user_id] = entry
    return {"ok": True, "quest_key": quest_key, "quest": quest}


def abandon_quest(bot, user_id: int) -> bool:
    """Huỷ ngang nhiệm vụ đang giữ (nếu có) — KHÔNG phạt gì, áp dụng CẢ 3 type y hệt
    nhau (kể cả "kill_count" đang có tiến độ dở dang — tiến độ MẤT LUÔN theo entry bị
    xoá, không giữ lại để cộng tiếp cho lần nhận SAU của CÙNG quest_key đó, tránh lách
    luật "huỷ giữ tiến độ rồi nhận lại" nếu sau này có nhiều quest kill_count khác
    nhau). Trả về True nếu VỪA huỷ 1 nhiệm vụ thật, False nếu vốn dĩ không giữ gì.

    ⚠️ Huỷ ngang KHÔNG tốn 1 lượt daily_limit (chỉ complete_quest() mới tính, dù thành
    hay bại) — huỷ giữa chừng không phải "đã nộp", không nên bị trừ lượt oan."""
    state = _state(bot)
    if user_id not in state:
        return False
    del state[user_id]
    return True


def register_kill_progress(bot, user_id: int, region_key: str, is_boss_floor: bool,
                            kill_count: int) -> dict | None:
    """Gọi từ cogs/babel_party.py MỖI LẦN 1 THÀNH VIÊN tổ đội dọn sạch xong 1 tầng
    Tháp Zenith (gọi RIÊNG cho từng người, giống hệt tinh thần
    core/monster_materials.py::roll_babel_material_drop() — KHÔNG phải 1 lần chung
    cho cả team) — CỘNG DỒN `kill_count` (số quái THẬT vừa hạ ở tầng đó, VD
    `len(run.mobs)`) vào tiến độ nhiệm vụ "kill_count" đang giữ của `user_id`, NẾU CÓ
    và NẾU khớp bộ lọc region_key/boss_only của quest đó.

    No-op AN TOÀN (trả về None, KHÔNG cộng gì) nếu:
        - user_id hiện KHÔNG giữ nhiệm vụ nào, hoặc đang giữ nhiệm vụ type khác
          "kill_count" (wait/fetch_material không có khái niệm tiến độ diệt quái).
        - quest["region_key"] có set (không None) mà KHÁC `region_key` vừa dọn.
        - quest["boss_only"] == True mà `is_boss_floor` == False (tầng vừa dọn là
          tầng thường, không tính cho quest chỉ nhận diệt Boss).

    Trả về dict {"quest_key", "progress" (SAU khi cộng), "required_kills",
    "just_ready": bool (True nếu tiến độ VỪA chạm/vượt required_kills ở LẦN GỌI NÀY —
    Cog dùng để chủ động báo "đủ điều kiện nộp rồi!" ngay trong embed kết quả tầng,
    không cần người chơi tự gõ /guildhall_nhiemvu để biết)} nếu VỪA cộng thành công."""
    entry = get_active_entry(bot, user_id)
    if entry is None:
        return None
    quest = get_quest(entry["quest_key"])
    if quest is None or _quest_type(quest) != "kill_count":
        return None

    required_region = quest.get("region_key")
    if required_region is not None and required_region != region_key:
        return None
    if quest.get("boss_only") and not is_boss_floor:
        return None

    before = entry.get("progress", 0)
    after = before + max(0, kill_count)
    entry["progress"] = after
    required = quest["required_kills"]
    return {
        "quest_key": entry["quest_key"],
        "progress": after,
        "required_kills": required,
        "just_ready": before < required <= after,
    }


def complete_quest(bot, user_id: int) -> dict:
    """Nộp nhiệm vụ đang giữ — trả về:
        {"ok": False, "reason": "no_active"} — không có gì để nộp.
        {"ok": False, "reason": "not_ready", "info": dict} — chưa đủ điều kiện (chưa
            đủ giờ / chưa đủ nguyên liệu / chưa đủ số quái, tuỳ type — xem info["type"]).
        {"ok": True, "success": bool, "reward": int, "quest_key": str, "quest": dict,
         "type": str, "material_drop": tuple[str, int] | None,
         "daily_limit": int | None, "daily_count_today": int | None}
            — đã roll/xử lý xong, nhiệm vụ được XOÁ khỏi state (dù thành công hay thất
            bại). "reward" là số Đồng THẬT sẽ cộng. "material_drop" là (material_key,
            count) NẾU vừa rơi THÊM nguyên liệu quái vật (ngoài phần "fetch_material"
            đã tự trừ/không tính là "rơi thêm") — CHỈ khác None khi success=True VÀ
            tier là Vàng/Bạch Kim (xem core/monster_materials.py::roll_material_drop()).
            "daily_limit"/"daily_count_today" là None NẾU quest này KHÔNG khai
            "daily_limit" — nếu CÓ, "daily_count_today" là số lượt ĐÃ DÙNG (bao gồm
            LẦN NÀY) trong ngày hôm nay (giờ VN), Cog dùng để hiển thị "x/y hôm nay".
            Nơi gọi (Cog) tự lo gọi core/goll.py::add_goll() VÀ
            core/monster_materials.py::add_material() cho "material_drop" — module này
            KHÔNG tự đụng ví, giống đúng cách core/clinic.py không tự gọi economy.

    ⚠️ "fetch_material": hàm này TỰ TRỪ nguyên liệu khỏi Kho Đồ ngay tại đây (không
    phải nơi gọi) — vì đây là "chi phí nộp" gắn liền với chính hành động nộp, khác hẳn
    "material_drop" (phần THƯỞNG THÊM, nơi gọi tự cộng). Trường hợp cực hiếm nguyên
    liệu bị tiêu ở nơi khác đúng giữa lúc gọi hàm này (race condition, 2 lệnh nộp gần
    như đồng thời) khiến trừ thất bại -> trả về "not_ready" thay vì crash, KHÔNG xoá
    quest khỏi state (an toàn, người chơi thử nộp lại được).

    ⚠️ daily_limit CHỈ bị trừ 1 lượt Ở ĐÂY (khi thật sự NỘP xong, dù thành hay bại) —
    KHÔNG trừ lúc nhận (accept_quest() chỉ CHẶN nếu đã hết lượt, không tự trừ trước).
    """
    info = active_quest_info(bot, user_id)
    if info is None:
        return {"ok": False, "reason": "no_active"}
    if not info["ready"]:
        return {"ok": False, "reason": "not_ready", "info": info}

    quest = info["quest"]
    qtype = info["type"]

    if qtype == "fetch_material":
        removed = monster_materials.remove_material(
            bot, user_id, quest["material_key"], quest["required_count"],
        )
        if not removed:
            return {"ok": False, "reason": "not_ready", "info": info}
        success = True
        reward = random.randint(quest["reward_min"], quest["reward_max"])
        material_drop = None  # đã "tiêu" nguyên liệu để nộp, KHÔNG roll rơi thêm.

    elif qtype == "kill_count":
        success = True  # đã CHỨNG MINH bằng combat thật (tiến độ), không roll rủi ro nữa.
        reward = random.randint(quest["reward_min"], quest["reward_max"])
        material_drop = monster_materials.roll_material_drop(quest["tier"])

    else:  # "wait" — hành vi GỐC, giữ NGUYÊN không đổi 1 chữ so với bản cũ.
        success = random.random() < quest["success_chance"]
        if success:
            reward = random.randint(quest["reward_min"], quest["reward_max"])
            material_drop = monster_materials.roll_material_drop(quest["tier"])
        else:
            reward = max(1, round(quest["reward_min"] * CONSOLATION_RATIO))
            material_drop = None

    del _state(bot)[user_id]

    # 🆕 XP Level khi nộp quest (trước đây chỉ có Đồng/nguyên liệu). Import trễ tránh vòng import.
    from core import user_level
    xp_result = user_level.add_quest_xp(bot, user_id, quest.get("tier"), success)

    daily_limit = daily_limit_for(quest)
    daily_count_today = _bump_daily_count(bot, user_id, info["quest_key"]) if daily_limit is not None else None

    return {
        "ok": True,
        "success": success,
        "reward": reward,
        "quest_key": info["quest_key"],
        "quest": quest,
        "type": qtype,
        "material_drop": material_drop,
        "daily_limit": daily_limit,
        "daily_count_today": daily_count_today,
        "xp_gain": xp_result["xp_gain"],
        "leveled_up": xp_result["leveled_up"],
        "new_level": xp_result["level"],
    }