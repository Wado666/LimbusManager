"""core/storage.py

Lưu & nạp toàn bộ state người chơi đang giữ TRONG BỘ NHỚ của bot (equip, ví
Idea/Vé Quay, pity gacha, Mảnh Vỡ, bộ sưu tập, thưởng Dungeon theo tuần, Dạng
Cận Chiến/Tầm Xa của Shi Faust, quyền Beta Test id giới hạn...) xuống 1 file
JSON trên đĩa, để dữ liệu KHÔNG bị mất mỗi khi bot restart / deploy lại / crash.

⚠️ (Đã sửa) TỪ BẢN CẬP NHẬT NÀY, `bot.active_dungeons` (trận `/dungeon` VÀ
`/apoc_engage` đang đánh dở) CŨNG được lưu/nạp — xem
core/dungeon_battle.py::DungeonRun.to_dict()/from_dict(). TRƯỚC ĐÂY dict này bị bỏ
qua CÓ CHỦ Ý (comment cũ ở main.py::LimbusBot.__init__() ghi rõ "mất khi bot restart
là chủ ý") — người chơi đánh tới đâu mất trắng tới đó mỗi khi bot restart, nay đã sửa.

⚠️ (Đã sửa lần 2) `bot.personal_field_positions` (Vị Trí Chiến Trường cá nhân —
core/field_position.py, dùng ở Đấu Ma Pháp `!move`/`!vitri`) TỪ BẢN NÀY CŨNG được
lưu/nạp — TRƯỚC ĐÂY cố ý không lưu (coi là trạng thái tạm thời, mất khi restart là
chấp nhận được), nay đổi ý theo yêu cầu: vị trí/bản đồ đang đứng (kể cả vừa băng qua
1 Cổng) sống sót qua restart, không tự spawn lại từ góc bản đồ nữa.

`bot.active_battles` (trận PvP `/fight`) VẪN CHỦ Ý KHÔNG được lưu — giữ nguyên hành vi
cũ (mất khi restart), chỉ Dungeon/Đợt Tràn mới cần khôi phục vì thường kéo dài nhiều
Tầng/nhiều lượt hơn PvP 1vs1. Muốn mở rộng persist luôn PvP thì làm tương tự: thêm
to_dict()/from_dict() cho class Battle (core/battle.py) rồi lưu/nạp y hệt cách
active_dungeons đang làm bên dưới.

Cách hoạt động (đã gắn sẵn trong main.py):
    - `load_state(bot)` được gọi ở ĐẦU `setup_hook()`, TRƯỚC khi nạp bất kỳ Cog
      nào -> khi từng Cog tự `if not hasattr(bot, "player_currency"): ...` thì
      dữ liệu cũ đã có sẵn trên bot rồi, Cog sẽ không ghi đè thành rỗng nữa.
    - `save_state(bot)` được gọi định kỳ (task loop mỗi 60s) VÀ khi bot tắt
      (`close()`), để hạn chế tối đa mất dữ liệu của những hành động gần nhất.

⚠️ GIỚI HẠN:
- Đây là lưu trữ FILE JSON đơn giản, KHÔNG hỗ trợ nhiều tiến trình bot chạy
  song song ghi cùng lúc vào 1 file (dễ hỏng dữ liệu). Nếu bot chỉ chạy 1
  instance như hiện tại thì an toàn.
- Nếu bot crash đột ngột giữa 2 lần autosave (mặc định mỗi 60s), tối đa mất
  dữ liệu của khoảng thời gian đó. Muốn an toàn tuyệt đối 100% (lưu ngay sau
  MỖI hành động roll/equip/cộng tiền), gọi thêm `save_state(bot)` ngay tại
  cuối các hàm đó trong từng Cog — hiện chưa làm vì sẽ phải sửa nhiều nơi.
- Quy mô lớn hơn thì nên chuyển sang SQLite/PostgreSQL thật sự thay vì JSON.
- `last_active`/mốc "Đồng Hồ Im Lặng" của mỗi DungeonRun được lưu/nạp NGUYÊN GIÁ TRỊ
  timestamp cũ — nếu bot tắt lâu (VD 10 phút) rồi bật lại, ngay sau khi nạp lại, hệ
  thống AFK 300s/người (core/dungeon_battle.py::apply_afk_ai()) VÀ "Đồng Hồ Im Lặng"
  Đợt Tràn (core/apoc_idle.py) sẽ thấy khoảng lặng đó là THẬT (đúng bản chất — bot tắt
  nghĩa là không ai ra lệnh được gì cả) -> có thể lập tức coi là AFK/ép AI đánh hộ ngay
  ở lượt quét đầu tiên sau khi bot lên lại, thay vì chờ đủ 300s/60s mới tính từ đầu.
  Đây là hệ quả tất yếu của việc khôi phục ĐÚNG thời gian đã trôi qua, không phải bug.

⚠️ LƯU Ý REPO: có 1 file "storage.py" KHÁC (bản stub rỗng, docstring ghi "Hiện
tại chưa triển khai") đã bị đặt TRÙNG TÊN và từng ghi đè lên đúng file này khi
upload — nếu bạn thấy 2 file storage.py trong repo, XOÁ bản stub đó đi, bản
core/storage.py (file này) mới là bản đang được main.py import và dùng thật.
"""
import asyncio
import atexit
import json
import os
import time
import logging
from concurrent.futures import ThreadPoolExecutor

from core import backup

SAVE_PATH = os.path.join("data", "save_state.json")


def _serialize(bot) -> dict:
    return {
        # 🛂 Cấu hình role/channel RIÊNG THEO SERVER (core/guild_config.py, MỚI) — 3 dict
        # persist NGUYÊN CẤU TRÚC (guild_id -> category -> subkey -> id), khác hẳn mọi
        # dict khác ở đây (không có "user_id" làm key ngoài cùng) nên serialize/deserialize
        # RIÊNG, không tái dùng pattern player_currency phía dưới.
        "guild_role_overrides": {
            str(gid): {cat: dict(subkeys) for cat, subkeys in cats.items()}
            for gid, cats in getattr(bot, "guild_role_overrides", {}).items()
        },
        "guild_channel_overrides": {
            str(gid): dict(slots) for gid, slots in getattr(bot, "guild_channel_overrides", {}).items()
        },
        "duel_map_channels": {
            str(gid): {mk: list(pool) for mk, pool in maps.items()}
            for gid, maps in getattr(bot, "duel_map_channels", {}).items()
        },
        # 🏛️ Hội Mạo Hiểm Giả (core/guild_hall.py, MỚI) — kênh cha + Thread từng khu
        # vực, RIÊNG theo server. Thiếu 2 field này thì mỗi lần bot restart, Admin phải
        # /guildhall_setup lại VÀ bot tạo THREAD MỚI (trùng lặp) cho mọi khu vực đã
        # từng có người ghé qua trước đó.
        "guildhall_parent_channel": {
            str(gid): cid for gid, cid in getattr(bot, "guildhall_parent_channel", {}).items()
        },
        "guildhall_threads": {
            str(gid): dict(maps) for gid, maps in getattr(bot, "guildhall_threads", {}).items()
        },
        # 📍 Vị trí/bản đồ đang đứng của mỗi người trong Hội Mạo Hiểm Giả — mirror
        # ĐÚNG cách "personal_field_positions" (Đấu Ma Pháp) đã lưu, TÁCH RIÊNG dict
        # (2 hệ toạ độ độc lập nhau, không dùng chung 1 field_state).
        "guildhall_positions": {
            str(uid): dict(state) for uid, state in getattr(bot, "guildhall_positions", {}).items()
        },
        # 📜 Nhiệm vụ đang giữ (core/guild_quests.py, MỚI) — thiếu field này thì mỗi
        # lần bot restart, ai đang làm nhiệm vụ dở dang (đặc biệt tier Bạch Kim, chờ
        # tới 4 tiếng) sẽ mất trắng tiến trình, phải nhận lại từ đầu.
        "guild_quest_state": {
            str(uid): dict(entry) for uid, entry in getattr(bot, "guild_quest_state", {}).items()
        },
        # 🔁 Bộ đếm lượt NỘP/ngày cho quest có "daily_limit" (core/guild_quests.py,
        # MỚI) — thiếu field này thì mỗi lần bot restart, ai đã dùng hết lượt Vàng/
        # Bạch Kim hôm nay sẽ được reset về đầy lượt ngay lập tức (mất tác dụng giới
        # hạn/ngày, có thể farm lại full lượt bằng cách nhờ Admin khởi động lại bot).
        "guild_quest_daily_state": {
            str(uid): {qk: dict(entry) for qk, entry in quests.items()}
            for uid, quests in getattr(bot, "guild_quest_daily_state", {}).items()
        },
        # 📦 Kho Nguyên Liệu Quái Vật (core/monster_materials.py, MỚI) — thiếu field
        # này thì mỗi lần bot restart, nguyên liệu nhặt được từ nhiệm vụ Vàng/Bạch Kim
        # (chưa kịp bán) sẽ mất trắng.
        "guild_materials": {
            str(uid): dict(wallet) for uid, wallet in getattr(bot, "guild_materials", {}).items()
        },
        # 💰 Ví Goll (core/goll.py, MỚI) + tỉ giá hiển thị Goll<->cost — thiếu 2 field
        # này thì mỗi lần bot restart, toàn bộ Goll người chơi đang giữ mất trắng và
        # tỉ giá Admin đã đặt bị reset về mặc định 1:1.
        "player_goll": {
            str(uid): amount for uid, amount in getattr(bot, "player_goll", {}).items()
        },
        "goll_cost_rate": getattr(bot, "goll_cost_rate", None),
        # 🔁 Công tắc hồi sinh tự động theo tuần ISO (core/economy.py::weekly_revive_enabled()).
        "hardcore_weekly_revive": bool(getattr(bot, "hardcore_weekly_revive", True)),
        "player_equips": {str(k): v for k, v in getattr(bot, "player_equips", {}).items()},
        "player_currency": {str(k): v for k, v in getattr(bot, "player_currency", {}).items()},
        "player_gacha_state": {
            f"{uid}:{banner_key}": state.to_dict()
            for (uid, banner_key), state in getattr(bot, "player_gacha_state", {}).items()
        },
        "player_shards": {str(k): v for k, v in getattr(bot, "player_shards", {}).items()},
        # 🎒 Kho Đồ Cổ Vật (core/inventory.py) — dict[user_id, dict[item_key, count]],
        # nhặt được từ Room Sự Kiện Dungeon (core/dungeon_rooms.py). Thiếu field này thì
        # mỗi lần bot restart, toàn bộ Cổ Vật người chơi đang giữ (chưa dùng `/use_item`)
        # sẽ mất trắng — mirror ĐÚNG pattern player_currency/player_shards phía trên.
        "player_inventory": {
            str(k): v for k, v in getattr(bot, "player_inventory", {}).items()
        },
        # 🎒 Trang Bị ĐANG MẶC (core/equipment.py, MỚI — Vũ Khí/Giáp/Phụ Kiện x2/Khiên,
        # dict[user_id, dict[slot, item_key|None]]) — KHÁC HẲN "player_inventory" ở
        # trên (đó là SỐ LƯỢNG đang SỞ HỮU, namespace "gear:<item_key>"; đây là ĐANG
        # ĐEO Ở ĐÂU). Thiếu field này thì mỗi lần bot restart, TOÀN BỘ 5 slot trang bị
        # của mọi người tự về (Trống) — người chơi vẫn còn đồ trong Kho Đồ (không mất
        # Goll/vật phẩm) nhưng phải tự vào /trang_bi trang bị lại từ đầu, rất khó chịu
        # nếu không nhận ra ngay sau restart.
        "player_equipment": {
            str(uid): dict(slots) for uid, slots in getattr(bot, "player_equipment", {}).items()
        },
        # 🗡️ Thông Thạo Vũ Khí (core/equipment.py::_mastery_raw(), MỚI) — dict[user_id,
        # dict[class_key, {"level","exp"}]] cho 15 LỚP KHÔNG-MAGIC (Katana, Đại Kiếm,
        # Cung...). ⚠️ 3 lớp "magic" (staff/wand/grimoire) KHÔNG lưu ở đây — chúng tra
        # thẳng bot.player_skill_proficiency (Thông Thạo Skill Cá Nhân, đã lưu riêng ở
        # dưới) qua magic_mastery_level(), không có XP riêng của chính nó. Thiếu field
        # này thì mỗi lần bot restart, Thông Thạo 15 lớp vũ khí thường tự về Lv.1 dù
        # người chơi đã cày rất nhiều XP — vũ khí/trang bị vẫn còn nguyên (đã lưu ở
        # player_equipment/Kho Đồ), chỉ riêng con số Thông Thạo bị mất.
        "player_weapon_mastery": {
            str(uid): dict(per_user) for uid, per_user in getattr(bot, "player_weapon_mastery", {}).items()
        },
        # 🗡️ Con Đường Kiếm Sĩ (core/sword_path.py) — dict[user_id, {"talent","learner_style",
        # "classes": {class_key: {"stage","xp","sessions","log","source","written"}}}]. PHẢI
        # persist: Thiên Phú/Kiểu Học roll 1 lần rồi cố định, còn "log"/"sessions" là CÔNG SỨC
        # thật của người chơi (giáo án được đúc kết từ đó) — mất là mất trắng. Toàn bộ chỉ chứa
        # str/số/dict/list nên đi qua json.dumps/loads để tách khỏi state đang chạy.
        "player_sword_path": {
            str(uid): json.loads(json.dumps(rec))
            for uid, rec in getattr(bot, "player_sword_path", {}).items()
        },
        # 🔮 Con Đường Ma Thuật (core/magic_path.py) — dict[user_id, {"talent","learner_style","self_taught","spells",
        # "first_cast","staff_gift","mana_bonus","teacher_sessions","last_class_key","classes":{class_key:{...}}}].
        # PHẢI persist: Thiên Phú/Kiểu Học/"tự biết ma thuật" roll 1 lần rồi cố định, "spells"/"log" là CÔNG SỨC thật,
        # "staff_gift" chống tặng gậy lặp, "autotrain" giữ trạng thái tự luyện qua restart. Chỉ str/số/dict/list/bool/None.
        "player_magic_path": {
            str(uid): json.loads(json.dumps(rec))
            for uid, rec in getattr(bot, "player_magic_path", {}).items()
        },
        # 👑 Ghế Thần Cấp toàn server (core/sword_path.py::_god_state) — {"seats", "north_cap", "vacancies"}; chỉ str/số/dict/list.
        "sword_god_state": json.loads(json.dumps(getattr(bot, "sword_god_state", None) or {})),
        # 🍗💧 Thanh Đói/Khát (core/hunger.py) — dict[user_id, {"hunger", "thirst",
        # "updated_at"}]. LƯU NGUYÊN "updated_at" (epoch giây) để lần đọc ĐẦU TIÊN sau
        # khi bot restart tự trừ hao ĐÚNG số giờ thật đã trôi qua trong lúc bot tắt,
        # KHÔNG "đóng băng" Đói/Khát trong lúc bot offline (khác các field reset-theo-
        # tuần phía trên — hunger/thirst tự trừ liên tục theo thời gian thật, không
        # theo mốc cố định nào).
        "player_hunger_thirst": {
            str(k): v for k, v in getattr(bot, "player_hunger_thirst", {}).items()
        },
        # 🩸 Tình Trạng Thương Tổn DOT (core/injury_status.py, CHỈ Đấu Ma Pháp) —
        # dict[user_id, dict[injury_key, {"severity", "last_tick", "ticks_survived",
        # "escalated"}]]. LƯU NGUYÊN "last_tick" (epoch giây) để DOT không bị "đóng băng"
        # khi bot restart (tick nợ được tính lại ở lần đọc đầu tiên, có trần
        # MAX_OFFLINE_TICKS_PER_READ) — thiếu khối này thì restart bot = mọi người hết
        # chảy máu/bỏng/nhiễm trùng.
        "player_injuries": {
            str(k): {ik: dict(iv) for ik, iv in v.items()}
            for k, v in getattr(bot, "player_injuries", {}).items() if v
        },
        # 💎 Nhiễm ma lực / nấu ăn (core/cooking.py) — thiếu khối này thì restart bot = mất thanh
        # tích tụ, món nhiễm ẩn, cờ mang thai và mốc chuột phá kho.
        "player_mana_taint": {
            str(k): {"level": float(v.get("level", 0.0)), "updated_at": float(v.get("updated_at", 0.0))}
            for k, v in getattr(bot, "player_mana_taint", {}).items() if v and v.get("level", 0) > 0
        },
        "player_tainted_dishes": {
            str(k): {rk: int(n) for rk, n in v.items() if n > 0}
            for k, v in getattr(bot, "player_tainted_dishes", {}).items() if v
        },
        "player_pregnant": [int(u) for u in getattr(bot, "player_pregnant", set())],
        # 🦠 Đang ủ bệnh Ma Thạch (core/cooking.py::start_incubation()) — thiếu khối này thì
        # restart bot = mất đồng hồ ủ bệnh, người đã nhiễm coi như khỏi.
        "player_mana_incubation": {
            str(k): {"infected_at": float(v.get("infected_at", 0.0)), "severity": str(v.get("severity", "mild"))}
            for k, v in getattr(bot, "player_mana_incubation", {}).items() if v
        },
        "material_rat_checked": {
            str(k): float(v) for k, v in getattr(bot, "material_rat_checked", {}).items()
        },
        "player_collection": {
            str(k): sorted(v) for k, v in getattr(bot, "player_collection", {}).items()
        },
        # Thưởng vượt Tầng Dungeon theo tuần (250 Lunacy/lượt, trần 3 lượt/tuần/người)
        # — xem core/economy.py::grant_weekly_floor_clear_reward(). Lưu để trần thưởng
        # KHÔNG bị reset oan mỗi khi bot restart giữa tuần.
        "player_weekly_dungeon": {
            str(k): v for k, v in getattr(bot, "player_weekly_dungeon", {}).items()
        },
        # 🌑 Bóng Tranh Danh (core/shadow_duel.py): meta trận đang dở (HP/Mana THẬT trước trận) để
        # purge_orphan_shadows() hoàn lại nếu bot sập giữa trận, + ảnh Bóng do admin đặt riêng từng người.
        "shadow_clones": {
            str(k): json.loads(json.dumps(v)) for k, v in getattr(bot, "_shadow_clones", {}).items()
        },
        "player_shadow_image": {
            str(k): str(v) for k, v in getattr(bot, "player_shadow_image", {}).items()
        },
        # Dạng Cận Chiến (mặc định, False)/Tầm Xa (True) người chơi chọn gần nhất cho Shi
        # Faust — xem cogs/identity.py::ShiFaustFormView. Lưu để KHÔNG bị reset về Cận
        # Chiến oan mỗi khi bot restart giữa lúc người chơi đang dùng Dạng Tầm Xa.
        "player_ranged_form": {
            str(k): v for k, v in getattr(bot, "player_ranged_form", {}).items()
        },
        # Quyền Beta Test id giới hạn do Owner/Admin cấp thủ công qua /grant_beta —
        # xem cogs/identity.py::IdentityCog.beta_access. Lưu để quyền KHÔNG bị mất khi
        # bot restart giữa đợt beta, và Owner/Admin thu hồi bằng /revoke_beta khi test xong.
        "player_beta_access": {
            id_name: sorted(uids) for id_name, uids in getattr(bot, "player_beta_access", {}).items()
        },
        # 💀 Role bị TẠM GỠ khi 1 người cạn Sinh Mệnh Tuần (main.py::
        # hardcore_dead_role_sync_loop() gán role Đã Chết + tước hết role cũ) — LƯU LẠI
        # để trả đúng role khi họ hồi lại, kể cả nếu bot bị restart GIỮA lúc người đó vẫn
        # đang "chết" (không lưu thì restart giữa chừng sẽ làm mất trắng danh sách role
        # cần trả lại). key = user_id, value = list role_id ĐÃ bị gỡ lúc "chết".
        "hardcore_dead_saved_roles": {
            str(k): v for k, v in getattr(bot, "hardcore_dead_saved_roles", {}).items()
        },
        # 📢 Đánh dấu ĐÃ báo "Cạn Sinh Mệnh Tuần" cho ĐÚNG tuần ISO nào — dict[user_id,
        # week_key] — xem core/hardcore_roles.py::backfill_hardcore_death_announcements().
        # BẮT BUỘC persist: không lưu thì mỗi lần bot restart sẽ quét thấy hp<=0 của
        # cùng 1 người đang "chết" ở CÙNG 1 tuần và báo LẶP LẠI vô hạn, dù thực ra đã
        # báo rồi ở lần khởi động trước đó.
        "hardcore_death_announced": {
            str(k): v for k, v in getattr(bot, "hardcore_death_announced", {}).items()
        },
        # ---------------------------------------------------------------
        # Hệ thống Đợt Tràn Ô Nhiễm / Fixer / Cầu Nguyện (cogs/apocalypse.py) — thêm
        # cùng đợt với core/world_event.py, core/fixer.py, core/corrosion_cult.py.
        # ---------------------------------------------------------------
        "world_event_state": {
            str(guild_id): state.to_dict()
            for guild_id, state in getattr(bot, "world_event_state", {}).items()
        },
        "apoc_channels": {
            str(k): v for k, v in getattr(bot, "apoc_channels", {}).items()
        },
        # 🐛 FIX: pool NHIỀU kênh của /apoc_add_channel (bot.apoc_spawn_channels) — HOÀN
        # TOÀN KHÁC "apoc_channels" ở trên (đó là 1 kênh thông báo chính/guild, set qua
        # /apoc_set_channel). Thiếu field này (bug cũ) khiến save_state() gọi ở
        # apoc_add_channel/apoc_remove_channel LẶNG LẼ không ghi được gì xuống JSON —
        # mỗi lần bot restart, cogs/apocalypse.py thấy chưa có attribute nên tự reset
        # bot.apoc_spawn_channels về {} -> Admin phải add lại TOÀN BỘ kênh trong pool
        # sau MỌI lần restart, dù đã add từ trước và đã gọi save_state() thành công.
        "apoc_spawn_channels": {
            str(guild_id): channel_ids
            for guild_id, channel_ids in getattr(bot, "apoc_spawn_channels", {}).items()
        },
        "fixer_trials": {
            str(k): v.to_dict() for k, v in getattr(bot, "fixer_trials", {}).items()
        },
        "fixer_certificates": {
            str(k): v for k, v in getattr(bot, "fixer_certificates", {}).items()
        },
        # Toàn bộ lịch sử Grade từng đạt của mỗi người (bot.fixer_grades_achieved,
        # cogs/apocalypse.py) — KHÁC với fixer_certificates ở trên (chỉ lưu Grade TỐT
        # NHẤT). Thiếu field này thì mỗi lần bot restart, lịch sử "từng đạt Grade nào"
        # bị xoá về rỗng dù fixer_certificates vẫn còn, khiến /fixer_grade hiển thị sai
        # (chỉ còn đúng 1 Grade thay vì toàn bộ) ngay sau lần restart đầu tiên.
        "fixer_grades_achieved": {
            str(k): sorted(v) for k, v in getattr(bot, "fixer_grades_achieved", {}).items()
        },
        "fixer_quests": {
            str(k): v for k, v in getattr(bot, "fixer_quests", {}).items()
        },
        # 📊 Thống kê kill Quái/Boss THEO TUẦN của MỌI người chơi (bot.fixer_weekly_kills,
        # xem core/fixer.py::record_weekly_kill()) — dùng cho `/fixer_weekly_stats`. TÁCH
        # BIỆT khỏi "fixer_trials" ở trên (chỉ đếm trong 1 lượt thử thách cụ thể). Lưu
        # nguyên "week" (VD '2026-W28') kèm số liệu — bên load sẽ tự KHÔNG cần validate gì
        # thêm, entry tuần cũ tự "vô hình" ở all_weekly_kill_stats() nếu không khớp tuần
        # ISO hiện tại lúc đọc, không cần dọn dẹp thủ công lúc save/load.
        "fixer_weekly_kills": {
            str(k): v for k, v in getattr(bot, "fixer_weekly_kills", {}).items()
        },
        "corrosion_states": {
            str(k): v.to_dict() for k, v in getattr(bot, "corrosion_states", {}).items()
        },
        # 🎨 Color Fixer — danh xưng thủ công Admin tuyển riêng, TÁCH BIỆT khỏi Grade
        # 1-9 (xem core/fixer.py). Từ bản cập nhật này lưu dict {user_id: {"nickname",
        # "role_id"}} thay vì chỉ list[user_id] như trước (biệt danh BXH + role Discord
        # RIÊNG của từng Color Fixer, tự đổi qua /fixer_color_customize).
        # ☣️ "corrosion_role_id" (mới thêm) — role CÁ NHÂN riêng chỉ hiện lúc Color Fixer
        # đó ĐANG Ăn Mòn, ẩn/hiện đối xứng với "role_id" (🎨, hiện lúc KHÔNG Ăn Mòn) —
        # xem cogs/apocalypse.py::_sync_color_fixer_corrosion_role(). Dùng .get() (không
        # dict[...]) để KHÔNG lỗi nếu lỡ đọc từ 1 entry cũ (trước bản cập nhật này) chưa
        # có key này trong bộ nhớ (đã tự vá ở phần load bên dưới, nhưng phòng thêm 1 lớp).
        "fixer_color_fixers": {
            str(uid): {
                "nickname": v.get("nickname"),
                "role_id": v.get("role_id"),
                "corrosion_role_id": v.get("corrosion_role_id"),
            }
            for uid, v in getattr(bot, "fixer_color_fixers", {}).items()
        },
        # 🧪 Backup snapshot cho lệnh Admin test Ăn Mòn/Tận Thế (cogs/apocalypse.py::
        # corrosion_admin_test / apoc_admin_test) — LƯU XUỐNG ĐĨA để nếu bot bị restart
        # GIỮA lúc đang có phiên test dở dang, Admin vẫn khôi phục được đúng trạng thái
        # gốc sau khi bot lên lại, thay vì mất trắng backup và để dữ liệu test "đầy
        # thanh"/"Tận Thế giả" bị autosave (60s) chốt cứng thành dữ liệu thật. Cả 2 dict
        # đều là dict JSON-serializable thuần (từ snapshot_state() ở core/corrosion_cult.py
        # / core/world_event.py) nên không cần to_dict()/from_dict() riêng.
        "corrosion_test_backups": {
            str(k): v for k, v in getattr(bot, "corrosion_test_backups", {}).items()
        },
        "apoc_test_backups": {
            str(k): v for k, v in getattr(bot, "apoc_test_backups", {}).items()
        },
        # ---------------------------------------------------------------
        # 🗡️ Trận Dungeon/Đợt Tràn (`/dungeon`, `/apoc_engage`) ĐANG DIỄN RA —
        # bot.active_dungeons: {channel_id: DungeonRun}. TRƯỚC bản cập nhật này, dict
        # này KHÔNG được lưu (xem comment cũ ở main.py::LimbusBot.__init__(), đã sửa) —
        # người chơi đánh tới đâu mất trắng tới đó mỗi khi bot restart. Từ bản này, LƯU
        # LẠI để phục hồi đúng tầng/HP/Tinh Thần/cooldown/quái đang đánh dở sau restart
        # (xem DungeonRun.to_dict()/from_dict() ở core/dungeon_battle.py).
        #
        # ⚠️ bọc try/except RIÊNG cho TỪNG kênh: DungeonRun.to_dict() là state khá lớn/
        # phức tạp (nhiều cơ chế đặc thù: Ăn Mòn, Black Silence bygone phase, Angelica
        # Tank Lockdown...) — nếu 1 phiên nào đó lỡ dính giá trị không serialize được
        # (bug tương lai, id lạ...), CHỈ bỏ qua đúng phiên đó (mất tiến trình phiên này
        # thôi) thay vì để cả save_state() ném lỗi, khiến TOÀN BỘ dữ liệu khác (tiền,
        # equip, gacha...) trong CÙNG lượt autosave (mỗi 60s, xem main.py::
        # autosave_loop()) cũng KHÔNG được ghi luôn — hoặc tệ hơn, task loop tự dừng
        # hẳn (không có @autosave_loop.error handler) vì gặp exception không bắt được.
        # ---------------------------------------------------------------
        "active_dungeons": _serialize_active_dungeons(bot),
        # 🗼 Lượt leo Tháp Zenith ĐANG DỞ DANG (bot.active_babel_runs, cogs/babel_party.py
        # — MỚI, xem core/babel_tower.py::BabelRun.to_dict()/from_dict()). TRƯỚC ĐÂY
        # KHÔNG được lưu (khác babel_progress/mốc tầng cao nhất — CÁI ĐÓ đã lưu riêng ở
        # dưới từ trước) — bot restart giữa lúc đang đánh dở 1 tầng là mất trắng tầng
        # đó, phải /babel_start lại từ mốc đã dọn sạch gần nhất. Nay mirror ĐÚNG cách
        # active_dungeons ở trên đã làm.
        "active_babel_runs": _serialize_active_babel_runs(bot),
        # 🏢 L Corp — sổ Dị Thường đã bắt giữ (bot.lcorp_abnormalities: dict[int,
        # Abnormality], xem core/lcorp.py) + bộ đếm ID kế tiếp (bot.lcorp_next_id) —
        # PHẢI lưu cả 2 cùng nhau, thiếu lcorp_next_id thì sau restart bot sẽ cấp lại ID
        # trùng với Abnormality đã có sẵn trong sổ.
        "lcorp_abnormalities": {
            str(k): v.to_dict() for k, v in getattr(bot, "lcorp_abnormalities", {}).items()
        },
        "lcorp_next_id": getattr(bot, "lcorp_next_id", 1),
        # 🌫️ Pool kênh PHỤ (Tầng 3 — "lan ra kênh khác") do Admin đăng ký qua
        # `/lcorp_add_spread_channel`, mirror ĐÚNG cấu trúc/lý do tồn tại của
        # "apoc_spawn_channels" phía trên — thiếu field này thì sau restart Admin phải
        # đăng ký lại toàn bộ pool dù đã lưu thành công trước đó.
        "lcorp_spread_channels": {
            str(guild_id): channel_ids
            for guild_id, channel_ids in getattr(bot, "lcorp_spread_channels", {}).items()
        },
        # 📋 4 Đức Hạnh nhân viên L Corp (core/lcorp_employees.py, MỚI) —
        # bot.lcorp_employee_stats: dict[user_id, {"fortitude", "prudence",
        # "temperance", "justice"}], mỗi giá trị 10.0-100.0 (float, tăng dần theo GIỜ
        # THẬT làm đúng loại việc — xem gain_virtue_xp()). Thiếu field này thì mỗi lần
        # bot restart, toàn bộ tiến trình lên chỉ số của MỌI nhân viên bị xoá về sàn 10,
        # dù dị thường họ đang gán vẫn còn nguyên (mirror ĐÚNG pattern player_shards/
        # player_hunger_thirst phía trên).
        "lcorp_employee_stats": {
            str(k): v for k, v in getattr(bot, "lcorp_employee_stats", {}).items()
        },
        # ⭐ Level RIÊNG THEO USER (core/user_level.py, MỚI) — dict[user_id, {"level",
        # "xp", "soul_created_at", "lifespan_bonus_days"}]. Lưu NGUYÊN "soul_created_at"
        # (epoch giây, có thể None nếu chưa lập Hồn Thư) để đồng hồ Tuổi Thọ tiếp tục
        # chạy ĐÚNG theo thời gian thật đã trôi qua kể cả khi bot restart/tắt dài ngày —
        # mirror ĐÚNG lý do "updated_at" của player_hunger_thirst phía trên. Thiếu field
        # này thì mỗi lần bot restart, Level/XP/Tuổi Thọ của MỌI người bị xoá về mặc định.
        "player_level": {
            str(k): v for k, v in getattr(bot, "player_level", {}).items()
        },
        # 📜 Biên Niên Sử thế giới (core/world_chronicle.py) — Lịch Cứu Thế.
        "world_chronicle": json.loads(json.dumps(getattr(bot, "world_chronicle", None) or {})),
        # 👻 Cờ chủng tộc Ngạ Quỷ do Admin gán thủ công (core/soul_book.py::
        # set_nga_quy()) — dict[user_id, "nga_quy"]. Dạng dict (không phải list/set
        # user_id) để dễ mở rộng thêm race override khác sau này mà không cần đổi
        # cấu trúc lưu trữ.
        "player_race_override": {
            str(k): v for k, v in getattr(bot, "player_race_override", {}).items()
        },
        # 💧 Thông Thạo Kỹ Năng Cá Nhân (core/personal_skill_duel.py, Đấu Ma Pháp) —
        # dict[user_id, dict[skill_key, {"level","exp"}]] — RIÊNG từng skill, TÁCH HẲN
        # player_level (Level đó là sức mạnh tổng của user, cái này là "tay nghề" với
        # ĐÚNG 1 Kỹ Năng cụ thể). Thiếu key này thì mỗi lần bot restart, toàn bộ Thông
        # Thạo bị xoá về Level 1 — mirror ĐÚNG lý do persist của player_level ở trên.
        # ⚠️ CỐ Ý KHÔNG lưu bot.duel_defense_state/bot.duel_focus_state/
        # bot.active_skill_duels (cogs/personal_skill_duel.py) — đó là trạng thái TẠM
        # THỜI trong lúc đang đấu (1 lượt Thế Thủ/Tụ Lực đang gài, đối thủ hiện tại),
        # mất khi bot restart là CHẤP NHẬN ĐƯỢC (giống game HP tạm thời của /fight
        # KHÔNG persist qua active_battles), không nên tồn tại lâu hơn phiên đang chạy.
        "player_skill_proficiency": {
            str(uid): {sk: dict(v) for sk, v in per_user.items()}
            for uid, per_user in getattr(bot, "player_skill_proficiency", {}).items()
        },
        # 🎁 QUYỀN SỞ HỮU Kỹ Năng Cá Nhân (cogs/personal_skills.py::_owned_skills(),
        # dict[user_id, set[skill_key]] cấp qua !kynang_give) — MỚI, mirror ĐÚNG
        # player_collection (Bộ Sưu Tập id Gacha) ở trên: KHÔNG phải trạng thái tạm
        # thời trong lúc đấu (khác duel_defense_state/duel_focus_state/personal_combat_
        # active/personal_field_positions — CỐ Ý KHÔNG lưu, xem ghi chú ngay dưới), mà
        # là TÀI SẢN lâu dài của người chơi — thiếu key này thì mỗi lần bot restart,
        # toàn bộ Kỹ Năng đã được Owner/Admin cấp sẽ mất trắng, phải cấp lại từ đầu.
        "player_personal_skills": {
            str(uid): sorted(skills)
            for uid, skills in getattr(bot, "player_personal_skills", {}).items()
        },
        # 🔮 KHỐI CẦU PHA LÊ THẨM ĐỊNH (cogs/personal_skills.py::_awakened_elements(),
        # dict[user_id, set[element]]) — Vận Mệnh Ma Pháp đã định đoạt qua !cham_qua_cau,
        # dùng LUÔN làm cờ "đã thẩm định chưa" (1 LẦN DUY NHẤT/người) — mirror ĐÚNG
        # player_personal_skills ở trên: TÀI SẢN/số phận lâu dài, KHÔNG phải trạng
        # thái tạm thời trong trận — thiếu key này thì mỗi lần bot restart, người chơi
        # có thể chạm lại Quả Cầu và bị đổi Nguyên Tố khác (phá vỡ tính "1 lần duy
        # nhất, không đổi được" của nghi lễ).
        "player_awakened_elements": {
            str(uid): sorted(elements)
            for uid, elements in getattr(bot, "player_awakened_elements", {}).items()
        },
        # 🌙 MÊ HOẶC (core/personal_skill_duel.py, Skill "Quyến Rũ") — dict[victim_id,
        # controller_id]. KHÁC HẲN duel_defense_state/duel_focus_state/duel_soaked_stacks/
        # duel_frozen_state (những cái đó CỐ Ý không lưu vì là trạng thái tạm thời TRONG
        # 1 trận) — Mê Hoặc KHÔNG tự hết theo lượt/theo trận, có thể kéo dài xuyên nhiều
        # phiên chơi cho tới khi Thông Thạo nạn nhân vượt qua người điều khiển, nên PHẢI
        # persist giống player_personal_skills, không phải state tạm thời.
        "player_charm_state": {
            str(victim_id): controller_id
            for victim_id, controller_id in getattr(bot, "player_charm_state", {}).items()
        },
        # 🌙 MỚI — bonus "sức mê hoặc" (VD +25% từ Nguyệt Vu Nữ) đi kèm 1 lần Mê Hoặc
        # (core/personal_skill_duel.py::apply_charm()/check_and_maybe_break_charm()) —
        # dict[victim_id, float], CHỈ có entry khi > 0. Sống/chết CÙNG lúc với
        # player_charm_state (clear_charm() xoá cả 2 entry) nên PHẢI persist chung, y
        # hệt lý do player_charm_state ở trên — KHÔNG phải trạng thái tạm thời trong 1
        # trận như duel_defense_state/duel_soaked_stacks/duel_frozen_state.
        "player_charm_power_bonus": {
            str(victim_id): bonus
            for victim_id, bonus in getattr(bot, "player_charm_power_bonus", {}).items()
        },
        # 🌙 Danh hiệu Nguyệt Vu Nữ + bộ đếm luân phiên Quyến Rũ (cogs/personal_skills.py
        # ::_nguyet_vu_nu_holders()/_charm_use_counts()) — ⚠️ SỬA BUG: 2 dict này ĐÃ
        # được code với chú thích "persist qua core/storage.py... giống pattern
        # player_collection" nhưng TRƯỚC BẢN NÀY chưa từng thật sự được thêm vào
        # _serialize()/load_state() — danh hiệu Admin gán qua !nguyet_vu_nu_set và bộ
        # đếm chẵn/lẻ đều bị XOÁ SẠCH mỗi lần bot restart. Thêm đúng 2 key này để khớp
        # với chú thích đã ghi trong code từ đầu.
        "player_nguyet_vu_nu": sorted(getattr(bot, "player_nguyet_vu_nu", set())),
        "player_charm_use_count": {
            str(uid): count
            for uid, count in getattr(bot, "player_charm_use_count", {}).items()
        },
        # 📍 (Đã sửa — TRƯỚC ĐÂY cố ý không lưu) bot.personal_field_positions
        # (dict[user_id, field_state] — Vị Trí/Khoảng Cách 3D, core/field_position.py::
        # new_field_state()) — GIỜ ĐƯỢC LƯU theo yêu cầu, để vị trí/bản đồ đang đứng
        # (kể cả VỪA băng qua 1 Cổng, xem core/field_position.py::apply_gate_teleport())
        # sống sót qua restart, KHÔNG bị spawn lại từ góc bản đồ mỗi lần bot khởi động
        # lại. `field_state` vốn đã là 1 dict CHỈ TOÀN kiểu JSON-an toàn (x/y/z int,
        # spawn_x/spawn_y int, channel_key str, move_buffs dict[str,int]) — không cần
        # to_dict()/from_dict() riêng như DungeonRun/PlayerGachaState, chỉ cần copy
        # thẳng qua dict(...) giống hệt player_hunger_thirst ở trên.
        "personal_field_positions": {
            str(uid): dict(state)
            for uid, state in getattr(bot, "personal_field_positions", {}).items()
        },
        # ⚠️ VẪN CỐ Ý KHÔNG lưu bot.personal_combat_active (set[user_id] "đang/vừa dính
        # combat") — trạng thái TẠM THỜI trong lúc đang đấu, CÙNG NHÓM với
        # duel_defense_state/duel_focus_state/duel_soaked_stacks/duel_frozen_state đã
        # ghi chú ở trên (mất khi bot restart là CHẤP NHẬN ĐƯỢC, giống active_battles
        # của `/fight`) — KHÁC với vị trí bản đồ ở trên (giờ đã persist), vì "đang/vừa
        # dính combat" chỉ có ý nghĩa trong đúng phiên đang chạy, không phải 1 toạ độ
        # cần nhớ lâu dài.
        #
        # 🗼 (SỬA BUG — MỚI) Tiến trình leo Tháp Zenith (core/babel_tower.py::
        # get_highest_floor_cleared()) — dict[user_id, {"highest_floor_cleared": int}].
        # TRƯỚC BẢN NÀY field này CHƯA TỪNG có mặt ở _serialize()/load_state(), nên MỖI
        # LẦN bot restart, tầng cao nhất đã dọn của MỌI người bị XOÁ SẠCH về 0 — không
        # chỉ mất "thành tích", còn kéo theo core/guild_rank.py (điều kiện thăng hạng
        # Vàng->Bạch Kim->Mithril->Orichalcum đều tra thẳng get_highest_floor_cleared())
        # bị reset oan theo, ai đã đủ điều kiện thăng hạng trước đó coi như phải leo lại
        # từ đầu. Thêm đúng field này để khớp với MỌI state lâu dài khác (player_level,
        # player_currency...) đã persist từ trước.
        "babel_progress": {
            str(uid): dict(progress)
            for uid, progress in getattr(bot, "babel_progress", {}).items()
        },
        # 🎫 (SỬA BUG — MỚI) Thẻ Mạo Hiểm Giả (core/guild_rank.py: đăng ký + hạng hiện
        # tại + tổng nhiệm vụ hoàn thành + nhiệm vụ đột phá từng tier) — dict[user_id,
        # {"rank": str, "total_quest_success": int, "tier_quest_success": dict[str,int]}].
        # CÙNG NHÓM LỖI với babel_progress ở trên — field này CHƯA TỪNG có mặt ở
        # _serialize()/load_state(), nên MỖI LẦN bot restart, toàn bộ tiến trình thăng
        # hạng (Đá->Đồng->Sắt/Thép->Bạc->Vàng->...) VÀ trạng thái "đã đăng ký làm Mạo
        # Hiểm Giả hay chưa" bị XOÁ SẠCH. Thêm đúng field này để khớp với mọi state lâu
        # dài khác đã persist.
        "guild_rank_state": {
            str(uid): {
                "rank": entry.get("rank"),
                "total_quest_success": entry.get("total_quest_success", 0),
                "tier_quest_success": dict(entry.get("tier_quest_success", {})),
            }
            for uid, entry in getattr(bot, "guild_rank_state", {}).items()
        },
        # 🗣️ Hệ NPC Hội Mạo Hiểm Giả + Chương Dạo Đầu Tháp Zenith (data/guild_npcs.py,
        # core/npc_engine.py, cogs/guild_npcs.py — MỚI). 3 field RIÊNG, KHÔNG tái dùng
        # pattern nào ở trên vì bản chất khác nhau:
        #   - npc_channel_bindings: RIÊNG THEO SERVER (kênh/Thread THẬT admin đã
        #     /npc_bind cho từng NPC) — mirror đúng cấu trúc guildhall_threads.
        #   - npc_image_overrides: KHÔNG theo server (nhân vật/lore dùng chung mọi
        #     server) — url ảnh admin ghi đè qua /npc_set_image.
        #   - npc_player_state: GLOBAL theo user_id (không theo server, giống
        #     guildhall_positions) — cờ BEATS đã hoàn thành + thiện cảm từng NPC + số
        #     lượt đã nói trong beat hiện tại + lịch sử hội thoại ngắn hạn (ngữ cảnh
        #     gần nhất truyền vào prompt AI) + 🆕 trí nhớ DÀI HẠN từng NPC (các câu
        #     AI tự chọn "đáng nhớ" qua "new_memory", core/npc_ai.py — KHÁC "history":
        #     không bị cắt theo HISTORY_MAX_TURNS, chỉ cắt khi vượt MEMORY_MAX_ENTRIES,
        #     xem core/npc_engine.py::add_memory()). Thiếu 3 field này thì mỗi lần bot
        #     restart: mọi Thread NPC phải /npc_bind lại từ đầu, mọi ảnh override mất
        #     sạch, và MỌI người chơi bị xoá trắng tiến trình Chương Dạo Đầu (thiện
        #     cảm về 0, phải nói lại từ đầu với NPC dù đã gần xong cốt truyện) — thiếu
        #     riêng "memories" thì NPC "quên" mọi thứ người chơi từng kể (rơi về y hệt
        #     hành vi trước khi có tính năng này, không crash).
        "npc_channel_bindings": {
            str(gid): dict(npc_map)
            for gid, npc_map in getattr(bot, "npc_channel_bindings", {}).items()
        },
        "npc_image_overrides": {
            npc_key: {
                "avatar": entry.get("avatar"),
                "portraits": dict(entry.get("portraits", {})),
            }
            for npc_key, entry in getattr(bot, "npc_image_overrides", {}).items()
        },
        # 🆕 Beat ĐỘNG do Admin tự định nghĩa lúc bot đang chạy (core/npc_engine.py::
        # add_dynamic_beat(), /npc_dynamic_beat_add ở cogs/guild_npcs.py) — GLOBAL theo
        # npc_key, KHÔNG theo server, mirror ĐÚNG cách npc_image_overrides đang lưu (đây
        # là LORE/nội dung dùng chung, không phải state riêng của 1 người chơi). Thiếu
        # field này thì mỗi lần bot restart, MỌI beat động Admin đã thêm bị mất trắng
        # (phải gõ lại /npc_dynamic_beat_add từ đầu cho từng cái).
        "npc_dynamic_beats": {
            npc_key: [dict(d) for d in defs]
            for npc_key, defs in getattr(bot, "npc_dynamic_beats", {}).items()
        },
        "npc_player_state": {
            str(uid): {
                "flags": list(entry.get("flags", [])),
                "affinity": dict(entry.get("affinity", {})),
                "beat_turns": dict(entry.get("beat_turns", {})),
                "history": {
                    npc_key: list(turns)
                    for npc_key, turns in entry.get("history", {}).items()
                },
                # 🆕 Trí nhớ DÀI HẠN từng NPC (xem ghi chú ở comment phía trên) —
                # .get() rỗng an toàn cho entry cũ tạo TRƯỚC bản có tính năng này.
                "memories": {
                    npc_key: list(mems)
                    for npc_key, mems in entry.get("memories", {}).items()
                },
            }
            for uid, entry in getattr(bot, "npc_player_state", {}).items()
        },
    }


def _serialize_active_dungeons(bot) -> dict:
    result = {}
    for channel_id, run in getattr(bot, "active_dungeons", {}).items():
        try:
            result[str(channel_id)] = run.to_dict()
        except Exception as e:
            print(f"[storage] Bỏ qua lưu active_dungeons[{channel_id}] — lỗi serialize: {e}")
    return result


def _serialize_active_babel_runs(bot) -> dict:
    result = {}
    for channel_id, run in getattr(bot, "active_babel_runs", {}).items():
        try:
            result[str(channel_id)] = run.to_dict()
        except Exception as e:
            print(f"[storage] Bỏ qua lưu active_babel_runs[{channel_id}] — lỗi serialize: {e}")
    return result


_LOG = logging.getLogger("limbus.storage")

# ⚠️ SỬA LỖI NGHIÊM TRỌNG (phát hiện qua log lỗi thật của người dùng: nút bấm hoàn
# toàn không liên quan tới save_state() bị Discord báo "404 Unknown interaction" —
# nghĩa là bot bị ĐƠ, không kịp trả lời BẤT KỲ interaction nào trong 3 giây):
#
# `save_state(bot)` TRƯỚC ĐÂY là hàm ĐỒNG BỘ (không async) nhưng bị gọi trực tiếp từ
# hàng trăm chỗ TRONG code async khắp project (mọi lệnh mua/bán/trang bị/cấp phát...,
# + `autosave_loop` mỗi 60 GIÂY ở main.py) — vì Discord bot chạy 1 event loop DUY
# NHẤT, bất kỳ code đồng bộ nào chặn (blocking) trong đó sẽ ĐƠ CẢ BOT, không riêng gì
# lệnh vừa gọi save_state(). Cụ thể 2 điểm chặn:
#   1. `json.dump()` ghi thẳng đĩa — chậm nếu save_state.json lớn.
#   2. Retry `os.replace()` khi Windows khoá file tạm thời (OneDrive/Defender/trình
#      soạn thảo đang mở — xem cảnh báo cũ trong docstring save_state()) dùng
#      `time.sleep()` ĐỒNG BỘ, backoff tới ~6.2 GIÂY — ĐỦ để timeout HÀNG CHỤC
#      interaction khác đang chờ xử lý trong lúc đó, dù chúng không hề gọi save_state.
#
# CÁCH SỬA: tách save_state() thành 2 phần —
#   (a) `_serialize(bot)` — PHẢI chạy NGAY, ĐỒNG BỘ, trên đúng thread gọi hàm (event
#       loop chính) — vì nó ĐỌC TRỰC TIẾP các dict/list trên `bot`, nếu trì hoãn sang
#       thread khác thì có nguy cơ đọc phải state đã bị coroutine khác sửa giữa
#       chừng (race condition/"dictionary changed size during iteration"). Bước này
#       THUẦN in-memory (không I/O đĩa), luôn nhanh dù state lớn cỡ nào.
#   (b) Ghi `data` (bản snapshot bất biến, không đụng `bot` nữa) xuống đĩa — CHUYỂN
#       sang 1 WORKER THREAD NỀN riêng (`_SAVE_EXECUTOR`, đúng 1 thread, tự xếp hàng
#       tuần tự các lần ghi — KHÔNG BAO GIỜ 2 lần ghi chồng nhau phá `.tmp`) — mọi
#       chậm trễ (json.dump lớn, retry os.replace() 6.2s) giờ xảy ra NGOÀI event
#       loop, KHÔNG còn làm đơ bot/timeout interaction nào nữa.
#
# `save_state(bot)` giờ trả về GẦN NHƯ NGAY LẬP TỨC (chỉ tốn thời gian bước a) — chữ
# ký hàm GIỮ NGUYÊN 100% (vẫn gọi được y hệt `save_state(bot)`, KHÔNG `await`), nên
# KHÔNG cần sửa bất kỳ chỗ gọi nào trong toàn bộ project (heal_all.py, id_give.py,
# soul_book_equipment.py, main.py::autosave_loop...).
_SAVE_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="save_state_io")


def _write_to_disk(data: dict) -> None:
    """Chạy TRÊN WORKER THREAD NỀN — toàn bộ phần I/O đĩa (trước đây là nửa sau của
    save_state()), KHÔNG đụng gì tới `bot` (chỉ nhận `data` — dict/list/str/số thuần,
    đã snapshot xong ở save_state())."""
    os.makedirs(os.path.dirname(SAVE_PATH), exist_ok=True)
    tmp_path = SAVE_PATH + ".tmp"
    # json.dumps (bộ mã hoá C, không indent) nhanh hơn json.dump(indent=2) nhiều lần
    # -> giữ GIL ngắn hơn, không làm khựng event loop của bot.
    data["saved_at"] = time.time()   # để core/backup.py biết file nào mới hơn
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(payload)
    backup.write(SAVE_PATH, payload)

    # 🔁 Retry os.replace() TỐI ĐA 5 lần (0.2s/0.4s/0.8s/1.6s/3.2s — backoff nhân đôi,
    # tổng ~6s chờ) — CHỈ bắt PermissionError (đúng kiểu khoá file tạm thời của
    # Windows), mọi lỗi khác (OSError khác, đĩa đầy...) vẫn ném ra NGAY LẬP TỨC như cũ,
    # không nuốt lỗi thật. `time.sleep()` ở đây AN TOÀN — đang chạy trên thread nền,
    # KHÔNG còn đụng tới event loop chính của bot nữa (xem khối chú thích trên).
    last_err: PermissionError | None = None
    for attempt in range(5):
        try:
            os.replace(tmp_path, SAVE_PATH)
            return
        except PermissionError as e:
            last_err = e
            time.sleep(0.2 * (2 ** attempt))
    # Hết lượt retry mà vẫn bị khoá -> `.tmp` vẫn còn nguyên trên đĩa (không mất dữ
    # liệu lượt này) — lần save kế tiếp sẽ ghi đè `.tmp` rồi thử lại từ đầu. KHÔNG
    # `raise` ở đây nữa (khác bản cũ) vì đang chạy trên thread nền — raise ở đây sẽ
    # KHÔNG bao giờ tới được code gọi save_state() (đã return từ lâu), CHỈ log lại để
    # còn biết mà kiểm tra thủ công.
    _LOG.error(
        "save_state: ghi save_state.json thất bại sau 5 lần retry (Windows đang khoá "
        "file — xem docstring save_state() để biết cách khắc phục: tắt OneDrive sync/"
        "loại trừ thư mục dự án khỏi Windows Defender). File .tmp vẫn còn nguyên, lần "
        "save kế tiếp sẽ tự thử lại.",
        exc_info=last_err,
    )


# ⏱️ THROTTLE: `_serialize(bot)` buộc phải chạy trên event loop và `json.dumps` giữ GIL suốt
# lúc dump (bộ mã hoá C không nhả GIL) — với save lớn, MỖI lần gọi save_state() là vài trăm
# ms bot đứng im. Vì save_state() được gọi ở hàng trăm chỗ (mỗi nút bấm/lệnh), bấm liên tiếp
# dồn lại thành >3s -> "404 Unknown interaction (10062)". Giờ: tối đa 1 lần lưu thật /
# _MIN_SAVE_INTERVAL giây; các lần gọi dồn trong khoảng đó được GỘP thành 1 lần lưu ở cuối
# khoảng (chụp state MỚI NHẤT) — KHÔNG mất thay đổi nào. Chữ ký hàm giữ nguyên, không cần sửa
# nơi gọi. Lúc thoát chương trình, atexit tự flush phần còn chờ.
_MIN_SAVE_INTERVAL = 3.0
_last_save_at = 0.0
_pending_handle = None
_dirty = False
_last_bot = None


def _do_save(bot) -> None:
    global _last_save_at, _pending_handle, _dirty
    if _pending_handle is not None:
        _pending_handle.cancel()
        _pending_handle = None
    _dirty = False
    _last_save_at = time.monotonic()
    data = _serialize(bot)  # ĐỒNG BỘ trên thread gọi — xem lý do ở khối chú thích trên.
    try:
        _SAVE_EXECUTOR.submit(_write_to_disk, data)
    except RuntimeError:
        _write_to_disk(data)  # executor đã shutdown (đang thoát) -> ghi thẳng.


def save_state(bot) -> None:
    """Lưu state xuống JSON — gọi bình thường, KHÔNG cần `await`. Có throttle (xem trên):
    lần gọi đầu sau khoảng nghỉ lưu NGAY, các lần dồn liền sau được gộp thành 1 lần lưu."""
    global _dirty, _pending_handle, _last_bot
    _last_bot = bot
    wait = _MIN_SAVE_INTERVAL - (time.monotonic() - _last_save_at)
    if wait <= 0:
        _do_save(bot)
        return
    _dirty = True
    if _pending_handle is not None:
        return  # đã có 1 lần lưu hẹn giờ, nó sẽ chụp state mới nhất khi tới giờ.
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        _do_save(bot)  # không có event loop (sync/shutdown) -> lưu luôn.
        return
    _pending_handle = loop.call_later(wait, _do_save, bot)


def flush_state(bot=None) -> None:
    """Lưu NGAY nếu còn thay đổi đang chờ hẹn giờ. Tự chạy lúc thoát chương trình (atexit)."""
    global _dirty
    bot = bot or _last_bot
    if bot is not None and _dirty:
        _dirty = False
        _write_to_disk(_serialize(bot))  # ghi đồng bộ — lúc thoát không cần lo chặn loop.


atexit.register(flush_state)


def load_state(bot) -> None:
    """Nạp state từ file JSON (nếu có) vào bot. LUÔN gọi hàm này TRƯỚC khi
    nạp các Cog trong setup_hook(), kể cả khi chưa có file save (lần đầu chạy)
    -> đảm bảo các attribute luôn tồn tại đúng kiểu dữ liệu ngay từ đầu."""
    from core.gacha import PlayerGachaState  # import trễ để tránh vòng lặp import
    import core.hunger as hunger_module  # import trễ, chỉ dùng để lấy HUNGER_MAX/THIRST_MAX mặc định

    # 🛂 Cấu hình role/channel RIÊNG THEO SERVER (core/guild_config.py, MỚI) — khởi tạo
    # rỗng TRƯỚC, nạp lại bên dưới nếu save file có data thật. int() 3 tầng key
    # (guild_id/subkey) vì JSON luôn lưu key dạng chuỗi.
    bot.guild_role_overrides = {}
    bot.guild_channel_overrides = {}
    bot.duel_map_channels = {}
    # 🏛️ Hội Mạo Hiểm Giả — khởi tạo rỗng TRƯỚC, nạp lại bên dưới nếu save file có
    # data thật (xem ghi chú ở _serialize()).
    bot.guildhall_parent_channel = {}
    bot.guildhall_threads = {}
    bot.guildhall_positions = {}
    bot.guild_quest_state = {}
    bot.guild_quest_daily_state = {}
    bot.guild_materials = {}
    bot.player_goll = {}
    bot.goll_cost_rate = None  # None -> core/goll.py::get_cost_rate() tự rơi về mặc định 1:1.
    bot.hardcore_weekly_revive = True  # mặc định BẬT (hành vi cũ), ghi đè bên dưới nếu save có.

    bot.player_equips = {}
    bot.player_currency = {}
    bot.player_gacha_state = {}
    bot.player_shards = {}
    bot.player_inventory = {}
    bot.player_equipment = {}  # 🎒 Trang Bị đang mặc (core/equipment.py, MỚI) — xem ghi chú ở _serialize().
    bot.sword_god_state = None  # 👑 Ghế Thần Cấp toàn server (core/sword_path.py) — dựng lại bên dưới từ save file.
    bot.player_sword_path = {}  # 🗡️ Con Đường Kiếm Sĩ (core/sword_path.py) — ghi đè lại bên dưới nếu save file có data.
    bot.player_magic_path = {}  # 🔮 Con Đường Ma Thuật (core/magic_path.py) — ghi đè lại bên dưới nếu save file có data.
    bot.player_weapon_mastery = {}  # 🗡️ Thông Thạo Vũ Khí (core/equipment.py, MỚI) — ghi đè lại bên dưới nếu save file có data thật.
    bot.player_hunger_thirst = {}
    bot.player_mana_taint = {}
    bot.player_tainted_dishes = {}
    bot.player_pregnant = set()
    bot.player_mana_incubation = {}  # 🦠 Ủ bệnh Ma Thạch (core/cooking.py) — ghi đè lại bên dưới nếu save file có data.
    bot.material_rat_checked = {}
    bot.player_injuries = {}  # 🩸 Thương Tổn DOT (core/injury_status.py) — ghi đè lại bên dưới nếu save file có data.
    bot.player_collection = {}
    bot.player_weekly_dungeon = {}
    bot._shadow_clones = {}        # 🌑 xem _serialize(): meta Bóng đang tồn tại (id âm)
    bot.player_shadow_image = {}   # 🌑 ảnh Bóng riêng từng người
    bot.player_ranged_form = {}
    bot.player_beta_access = {}
    bot.hardcore_dead_saved_roles = {}
    bot.hardcore_death_announced = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.world_event_state = {}
    bot.apoc_channels = {}
    bot.apoc_spawn_channels = {}
    bot.fixer_trials = {}
    bot.fixer_certificates = {}
    bot.fixer_grades_achieved = {}
    bot.fixer_quests = {}
    bot.fixer_weekly_kills = {}
    bot.corrosion_states = {}
    bot.fixer_color_fixers = {}
    bot.corrosion_test_backups = {}
    bot.lcorp_abnormalities = {}
    bot.lcorp_spread_channels = {}
    bot.lcorp_next_id = 1
    bot.lcorp_employee_stats = {}
    bot.apoc_test_backups = {}
    bot.player_level = {}
    bot.player_race_override = {}
    bot.player_skill_proficiency = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.player_personal_skills = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.player_awakened_elements = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.player_charm_state = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.player_charm_power_bonus = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.player_nguyet_vu_nu = set()  # ghi đè lại bên dưới nếu save file có data thật.
    bot.player_charm_use_count = {}  # ghi đè lại bên dưới nếu save file có data thật.
    bot.personal_field_positions = {}  # ghi đè lại bên dưới nếu save file có data thật.
    # 🗡️ Trận Dungeon/Đợt Tràn đang dở dang — mặc định rỗng, được nạp lại (nếu có) ở
    # CUỐI hàm load_state() này (xem đoạn "for channel_id_str, run_data in
    # data.get(\"active_dungeons\"...)" phía dưới). Khởi tạo SẴN ở đây (thay vì để
    # main.py::LimbusBot.__init__() tự gán `self.active_dungeons = {}` NGAY SAU khi gọi
    # load_state()) — nếu không, dòng gán đó ở main.py sẽ ĐÈ MẤT dữ liệu vừa nạp lại.
    # 🎵 (MỚI) Dùng TrackedActiveDungeons thay vì dict thường — override __setitem__/
    # __delitem__ để TỰ ĐỘNG bắt đầu/dừng nhạc nền Voice Channel mỗi khi 1 trận
    # Dungeon/Đợt Tràn được tạo/kết thúc, xem core/dungeon_voice.py. Hành vi dict bình
    # thường (đọc, .get(), in, lặp .items()...) giữ NGUYÊN 100%, không ảnh hưởng gì tới
    # phần còn lại của load_state()/_serialize_active_dungeons() bên dưới.
    from core.dungeon_voice import TrackedActiveDungeons
    bot.active_dungeons = TrackedActiveDungeons(bot)
    # 🗼 bot.active_babel_runs (cogs/babel_party.py) — KHÔNG cần wrapper đặc biệt như
    # TrackedActiveDungeons ở trên (đó là hook riêng cho nhạc nền/L Corp Real Engage,
    # không áp dụng cho Tháp Zenith) — dict thường, ghi đè lại bên dưới nếu save file
    # có data thật.
    bot.active_babel_runs = {}

    backup.restore_if_stale(SAVE_PATH)
    if not os.path.exists(SAVE_PATH):
        return

    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        # File save bị lỗi/hỏng -> coi như chưa có save, KHÔNG làm bot crash.
        return

    # 🛂 Cấu hình role/channel RIÊNG THEO SERVER (core/guild_config.py, MỚI) — .get() để
    # tương thích ngược với save CŨ (trước bản cập nhật này) chưa có 3 key này, mặc định
    # rỗng thay vì crash (mọi guild coi như chưa có override nào, tự rơi về `.env` như
    # hành vi cũ 100%).
    bot.guild_role_overrides = {
        int(gid): {cat: dict(subkeys) for cat, subkeys in cats.items()}
        for gid, cats in data.get("guild_role_overrides", {}).items()
    }
    bot.guild_channel_overrides = {
        int(gid): dict(slots) for gid, slots in data.get("guild_channel_overrides", {}).items()
    }
    bot.duel_map_channels = {
        int(gid): {mk: list(pool) for mk, pool in maps.items()}
        for gid, maps in data.get("duel_map_channels", {}).items()
    }

    # 🏛️ Hội Mạo Hiểm Giả (core/guild_hall.py, MỚI) — .get() để tương thích ngược với
    # save CŨ (trước bản cập nhật này) chưa có 3 key này, mặc định rỗng thay vì crash
    # (server nào chưa từng /guildhall_setup coi như chưa cấu hình gì, đúng hành vi cũ).
    bot.guildhall_parent_channel = {
        int(gid): int(cid) for gid, cid in data.get("guildhall_parent_channel", {}).items()
    }
    bot.guildhall_threads = {
        int(gid): {mk: int(cid) for mk, cid in maps.items()}
        for gid, maps in data.get("guildhall_threads", {}).items()
    }
    bot.guildhall_positions = {
        int(uid): {
            "x": int(state.get("x", 0)),
            "y": int(state.get("y", 0)),
            "z": int(state.get("z", 0)),
            "spawn_x": state.get("spawn_x"),
            "spawn_y": state.get("spawn_y"),
            "move_buffs": dict(state.get("move_buffs", {})),
            "channel_key": state.get("channel_key"),
            "map_key": state.get("map_key"),
        }
        for uid, state in data.get("guildhall_positions", {}).items()
    }
    # 📜 Nhiệm vụ đang giữ — .get() để tương thích ngược với save CŨ chưa có key này.
    # ⚠️ (SỬA BUG) "progress" (CHỈ có ở quest type "kill_count", xem
    # core/guild_quests.py::accept_quest()) TRƯỚC ĐÂY bị bỏ sót ở đây — chỉ khôi phục
    # "quest_key"/"accepted_at" khiến tiến độ diệt quái mất trắng mỗi lần bot restart
    # giữa chừng 1 quest kill_count. Giờ khôi phục "progress" NẾU save file có (entry
    # cũ trước bản vá này sẽ không có key "progress" -> bỏ qua, không thêm field thừa,
    # đúng hành vi accept_quest() chỉ gắn "progress" cho quest type "kill_count").
    bot.guild_quest_state = {}
    for uid, entry in data.get("guild_quest_state", {}).items():
        restored = {"quest_key": entry.get("quest_key"), "accepted_at": float(entry.get("accepted_at", 0))}
        if "progress" in entry:
            restored["progress"] = int(entry["progress"])
        bot.guild_quest_state[int(uid)] = restored
    # 🔁 Bộ đếm lượt NỘP/ngày — .get() để tương thích ngược với save CŨ chưa có key này.
    bot.guild_quest_daily_state = {
        int(uid): {
            qk: {"day": entry.get("day"), "count": int(entry.get("count", 0))}
            for qk, entry in quests.items()
        }
        for uid, quests in data.get("guild_quest_daily_state", {}).items()
    }
    # 📦 Kho Nguyên Liệu Quái Vật — .get() để tương thích ngược với save CŨ chưa có key này.
    bot.guild_materials = {
        int(uid): {mk: int(count) for mk, count in wallet.items()}
        for uid, wallet in data.get("guild_materials", {}).items()
    }
    # 💰 Ví Goll + tỉ giá hiển thị — .get() để tương thích ngược với save CŨ chưa có 2
    # key này, mặc định rỗng/None (get_cost_rate() tự rơi về mặc định 1:1).
    bot.player_goll = {
        int(uid): int(amount) for uid, amount in data.get("player_goll", {}).items()
    }
    bot.goll_cost_rate = data.get("goll_cost_rate")
    bot.hardcore_weekly_revive = bool(data.get("hardcore_weekly_revive", True))

    bot.player_equips = {int(k): v for k, v in data.get("player_equips", {}).items()}
    bot.player_currency = {int(k): v for k, v in data.get("player_currency", {}).items()}
    bot.player_shards = {int(k): v for k, v in data.get("player_shards", {}).items()}
    # 🗼 (SỬA BUG — MỚI) Tiến trình leo Tháp Zenith (xem ghi chú ở _serialize() phía
    # trên) — .get() để tương thích ngược với save CŨ (trước bản sửa này) chưa có key
    # "babel_progress", mặc định rỗng (mọi người tự khởi tạo highest_floor_cleared=0
    # ở lần đọc đầu tiên, xem core/babel_tower.py::_get_progress_raw()) thay vì crash.
    # .get("highest_floor_cleared", 0) thêm 1 lớp an toàn nữa cho entry lỡ thiếu field
    # con (không nên xảy ra với data hợp lệ).
    # 🕰️ GIỮ THÊM `restore_floor` (Khôi Phục Tiến Trình Tầng đang dở, core/babel_tower.py) —
    # _serialize() đã lưu nguyên dict nhưng bản cũ chỉ nạp lại highest_floor_cleared nên
    # restart bot là mất trạng thái khôi phục (Post đang mở dọn xong không trừ item, nút quay
    # về tiến trình sai). `restore_tokens` (hệ đếm cũ) giữ luôn cho khỏi mất dữ liệu.
    def _load_babel_progress(progress: dict) -> dict:
        loaded = {"highest_floor_cleared": int(progress.get("highest_floor_cleared", 0))}
        restore_floor = progress.get("restore_floor")
        if restore_floor is not None:
            try:
                loaded["restore_floor"] = int(restore_floor)
            except (TypeError, ValueError):
                pass
        tokens = progress.get("restore_tokens")
        if isinstance(tokens, dict):
            loaded["restore_tokens"] = {str(k): int(v) for k, v in tokens.items() if isinstance(v, (int, float))}
        return loaded

    bot.babel_progress = {
        int(uid): _load_babel_progress(progress)
        for uid, progress in data.get("babel_progress", {}).items()
    }
    # 🎫 (SỬA BUG — MỚI) Thẻ Mạo Hiểm Giả (xem ghi chú ở _serialize() phía trên) —
    # .get() để tương thích ngược với save CŨ (trước bản sửa này) chưa có key
    # "guild_rank_state", mặc định rỗng (chưa ai đăng ký làm Mạo Hiểm Giả, xem
    # core/guild_rank.py::is_registered()) thay vì crash. .get() thêm ở TỪNG field con
    # để chịu được entry cũ/hỏng thiếu field (không nên xảy ra với data hợp lệ).
    bot.guild_rank_state = {
        int(uid): {
            "rank": entry.get("rank"),
            "total_quest_success": int(entry.get("total_quest_success", 0)),
            "tier_quest_success": {
                str(tier): int(count) for tier, count in entry.get("tier_quest_success", {}).items()
            },
        }
        for uid, entry in data.get("guild_rank_state", {}).items()
    }
    # 🗣️ Hệ NPC Hội Mạo Hiểm Giả + Chương Dạo Đầu Tháp Zenith (xem ghi chú ở
    # _serialize() phía trên) — .get() để tương thích ngược với save CŨ (trước bản
    # thêm tính năng này) chưa có 3 key dưới đây, mặc định rỗng (chưa Thread nào được
    # /npc_bind, chưa ảnh nào bị ghi đè, chưa ai nói chuyện với NPC nào) thay vì crash.
    bot.npc_channel_bindings = {
        int(gid): {npc_key: int(cid) for npc_key, cid in npc_map.items()}
        for gid, npc_map in data.get("npc_channel_bindings", {}).items()
    }
    bot.npc_image_overrides = {
        npc_key: {
            "avatar": entry.get("avatar"),
            "portraits": dict(entry.get("portraits", {})),
        }
        for npc_key, entry in data.get("npc_image_overrides", {}).items()
    }
    # 🆕 Beat ĐỘNG (xem ghi chú ở _serialize() phía trên) — field MỚI, .get() để tương
    # thích ngược với save CŨ (trước bản có tính năng này) chưa có key này -> mặc định
    # rỗng (chưa Admin nào từng thêm beat động nào) thay vì crash. .get() thêm ở TỪNG
    # field con để chịu được entry cũ/hỏng thiếu field mà không crash toàn bộ load_state().
    bot.npc_dynamic_beats = {
        npc_key: [
            {
                "key": d.get("key"),
                "keyword": d.get("keyword", ""),
                "min_affinity": int(d.get("min_affinity", 0)),
                "min_memories": int(d.get("min_memories", 0)),
                "announce": d.get("announce"),
            }
            for d in defs
        ]
        for npc_key, defs in data.get("npc_dynamic_beats", {}).items()
    }
    bot.npc_player_state = {
        int(uid): {
            "flags": list(entry.get("flags", [])),
            "affinity": {npc_key: int(v) for npc_key, v in entry.get("affinity", {}).items()},
            "beat_turns": {beat_key: int(v) for beat_key, v in entry.get("beat_turns", {}).items()},
            "history": {
                npc_key: list(turns) for npc_key, turns in entry.get("history", {}).items()
            },
            # 🆕 Trí nhớ DÀI HẠN từng NPC — field MỚI, .get() để tương thích ngược với
            # save CŨ (trước bản có tính năng này) chưa có key này -> mặc định rỗng
            # (NPC coi như chưa từng ghi nhớ gì thêm ngoài history/affinity/flags cũ,
            # KHÔNG crash) thay vì đòi hỏi phải có sẵn.
            "memories": {
                npc_key: list(mems) for npc_key, mems in entry.get("memories", {}).items()
            },
        }
        for uid, entry in data.get("npc_player_state", {}).items()
    }
    # 🎒 Kho Đồ Cổ Vật — .get() để tương thích ngược với save CŨ (trước bản cập nhật
    # này) chưa có key "player_inventory", mặc định rỗng thay vì crash.
    bot.player_inventory = {
        int(k): v for k, v in data.get("player_inventory", {}).items()
    }
    # 🎒 Trang Bị ĐANG MẶC (core/equipment.py, MỚI) — .get() để tương thích ngược với
    # save CŨ (trước bản cập nhật này) chưa có key "player_equipment", mặc định rỗng
    # thay vì crash — người chưa có entry sẽ tự được cấp đủ 5 slot None ở lần đọc đầu
    # tiên (xem core/equipment.py::get_equipped()::EQUIPMENT_SLOTS backfill), KHÔNG
    # phải sửa gì thêm ở đây. Giữ NGUYÊN dict con {slot: item_key|None} — JSON-safe sẵn.
    bot.player_equipment = {
        int(uid): dict(slots) for uid, slots in data.get("player_equipment", {}).items()
    }
    # 🗡️ Thông Thạo Vũ Khí (core/equipment.py, MỚI) — .get() để tương thích ngược với
    # save CŨ chưa có key "player_weapon_mastery", mặc định rỗng thay vì crash. Lớp nào
    # chưa từng có entry sẽ tự được khởi tạo {"level": 1, "exp": 0} ở lần đọc đầu tiên
    # (xem core/equipment.py::_mastery_raw()), KHÔNG phải sửa gì thêm ở đây. `class_key`
    # (chuỗi, VD "katana") giữ nguyên làm key con — JSON-safe sẵn, không cần ép kiểu như
    # user_id.
    bot.player_weapon_mastery = {
        int(uid): dict(per_user) for uid, per_user in data.get("player_weapon_mastery", {}).items()
    }
    # 🗡️ Con Đường Kiếm Sĩ — .get() tương thích ngược save CŨ; field lạ/hỏng được lọc, KHÔNG crash.
    def _load_sword_class(st: dict) -> dict:
        src, written = st.get("source"), st.get("written")
        return {
            "stage": int(st.get("stage", 1)), "xp": float(st.get("xp", 0.0)),
            "sessions": int(st.get("sessions", 0)),
            "log": {str(k): float(v) for k, v in (st.get("log") or {}).items()},
            "source": src if isinstance(src, dict) and src.get("kind") else None,
            "written": written if isinstance(written, dict) else None,
            "written2": st.get("written2") if isinstance(st.get("written2"), dict) else None,  # giáo án Cấp 2
            # ⚔️ Cấp 2 (Kiếm Thuật Trung Cấp) — .get() tương thích save CŨ chưa có các field này.
            "log2": {str(k): float(v) for k, v in (st.get("log2") or {}).items()},
            "instinct": float(st.get("instinct", 0.0)),
            "signs_seen": [int(m) for m in (st.get("signs_seen") or [])],
            "awakened": bool(st.get("awakened", False)),
            "block_revealed": bool(st.get("block_revealed", False)),
            # 🗡️ Cấp 3 (Kiếm Thuật Thượng Cấp) + MPKK chiến đấu — PHẢI nạp lại đủ, nếu không restart bot
            # là mất lưu phái đang theo (về mặc định), công sức log3, lưu phái đã luyện chín, giáo án
            # Cấp 3, cooldown luyện và cờ MPKK. .get() tương thích save CŨ chưa có các field này.
            "log3": {str(k): float(v) for k, v in (st.get("log3") or {}).items()},
            "written3": st.get("written3") if isinstance(st.get("written3"), dict) else None,
            "school": st.get("school") if isinstance(st.get("school"), str) and st.get("school") else "kiem_than",
            "schools_mastered": [k for k in (st.get("schools_mastered") or []) if isinstance(k, str)],
            "last_effort": (
                {str(k): float(v) for k, v in st["last_effort"].items()}
                if isinstance(st.get("last_effort"), dict) else None
            ),
            "last_trained_at": float(st["last_trained_at"]) if isinstance(st.get("last_trained_at"), (int, float)) else None,
            "mpkk_combat_used": bool(st.get("mpkk_combat_used", False)),
            # 🌟 Cấp 4 (Kiếm Thuật Siêu Cấp) + Quang Tốc Trảm — PHẢI nạp lại đủ: qtt_instinct là thanh ẨN
            # tích từ Cấp 3 (mất là mất cả ngàn buổi), qtt_awakened/promotion_path quyết định có dùng được QTT.
            "log4": {str(k): float(v) for k, v in (st.get("log4") or {}).items()},
            "written4": st.get("written4") if isinstance(st.get("written4"), dict) else None,
            "qtt_instinct": float(st.get("qtt_instinct", 0.0)),
            "qtt_signs_seen": [int(m) for m in (st.get("qtt_signs_seen") or [])],
            "qtt_awakened": bool(st.get("qtt_awakened", False)),
            "luu_mastery": float(st.get("luu_mastery", 0.0)),
            "phan_don_mastery": float(st.get("phan_don_mastery", 0.0)),
            "luu_signs_seen": [str(x) for x in (st.get("luu_signs_seen") or [])],
            "promotion_path": st.get("promotion_path") if st.get("promotion_path") in ("awakening", "duel_champion") else None,
            "super_duel_wins": [int(u) for u in (st.get("super_duel_wins") or [])],
            "special_pending": bool(st.get("special_pending", False)),
            # 👑 Cấp 5 (Kiếm Thuật Vương Cấp, data/sword_path_stage5.py) — pha_khuon tích từ Cấp 4, da_tinh/hop_luu là
            # thanh ẨN dài hạn: mất là mất trắng. .get() tương thích save CŨ.
            "log5": {str(k): float(v) for k, v in (st.get("log5") or {}).items()},
            "written5": st.get("written5") if isinstance(st.get("written5"), dict) else None,
            "written6": st.get("written6") if isinstance(st.get("written6"), dict) else None,  # giáo án Cấp 6
            "last_self_effort": (  # công sức buổi tự luyện gần nhất ("lặp lại")
                {str(k): float(v) for k, v in st["last_self_effort"].items()}
                if isinstance(st.get("last_self_effort"), dict) else None
            ),
            "pha_khuon": float(st.get("pha_khuon", 0.0)),
            "pha_khuon_signs_seen": [int(m) for m in (st.get("pha_khuon_signs_seen") or [])],
            "da_tinh": float(st.get("da_tinh", 0.0)),
            "da_tinh_signs_seen": [int(m) for m in (st.get("da_tinh_signs_seen") or [])],
            "hop_luu": float(st.get("hop_luu", 0.0)),
            "hop_luu_signs_seen": [int(m) for m in (st.get("hop_luu_signs_seen") or [])],
            "king_path": "title_match" if st.get("king_path") == "title_match" else None,
            "title_match_wins": [int(u) for u in (st.get("title_match_wins") or [])],
            "title_match_lost_at": float(st["title_match_lost_at"]) if isinstance(st.get("title_match_lost_at"), (int, float)) else None,
            # 🌟 Cấp 6 (Kiếm Thuật Thánh Cấp, data/sword_path_stage6.py) — arts6 là độ lĩnh ngộ Bí Kỹ Tối Thượng (ẨN,
            # tích hàng ngàn buổi): mất là mất trắng. .get() tương thích save CŨ.
            "log6": {str(k): float(v) for k, v in (st.get("log6") or {}).items()},
            "arts6": {str(k): float(v) for k, v in (st.get("arts6") or {}).items()},
            "arts6_signs_seen": [str(x) for x in (st.get("arts6_signs_seen") or [])],
            "saint_path": "saint_trial" if st.get("saint_path") == "saint_trial" else None,
            "saint_trial_wins": [int(u) for u in (st.get("saint_trial_wins") or [])],
            "saint_trial_lost_at": float(st["saint_trial_lost_at"]) if isinstance(st.get("saint_trial_lost_at"), (int, float)) else None,
            "saint_title_declined": bool(st.get("saint_title_declined", False)),
            # 👑 Cấp 7 (Kiếm Thuật Thần Cấp, data/sword_path_stage7.py) — saint_since quyết định "Thánh sớm nhất" khi ghế trống:
            # mất là mất thứ tự. god_* chỉ có nghĩa với thần. .get() tương thích save CŨ.
            "saint_since": float(st["saint_since"]) if isinstance(st.get("saint_since"), (int, float)) else None,
            "god_path": st.get("god_path") if st.get("god_path") in ("first_saint", "succession_ceremony", "title_match", "north_grant") else None,
            "god_ordinal": int(st["god_ordinal"]) if isinstance(st.get("god_ordinal"), int) and not isinstance(st.get("god_ordinal"), bool) else None,
            "god_since": float(st["god_since"]) if isinstance(st.get("god_since"), (int, float)) else None,
            "god_granted_by": int(st["god_granted_by"]) if isinstance(st.get("god_granted_by"), int) and not isinstance(st.get("god_granted_by"), bool) else None,
            "god_trial_wins": [int(u) for u in (st.get("god_trial_wins") or [])],
            "god_trial_lost_at": float(st["god_trial_lost_at"]) if isinstance(st.get("god_trial_lost_at"), (int, float)) else None,
            "god_lost_at": float(st["god_lost_at"]) if isinstance(st.get("god_lost_at"), (int, float)) else None,
            "god_lost_reason": st.get("god_lost_reason") if st.get("god_lost_reason") in ("deposed", "death", "abdicate", "inactive") else None,
        }

    bot.player_sword_path = {
        int(uid): {
            "talent": rec.get("talent", "binh_thuong"),
            "learner_style": rec.get("learner_style", "ly_tri"),
            "mana_trait": rec.get("mana_trait", "thong_thuong"),  # Thể chất ma lực (Cấp 2), roll 1 lần
            # 🏷️ Danh hiệu tự đặt (Cấp 5+, data/sword_path_stage6.py) — chỉ ghi khi có, tương thích save cũ.
            **({"sword_title": {"keyword": str(rec["sword_title"].get("keyword", "")), "name": str(rec["sword_title"].get("name", ""))}}
               if isinstance(rec.get("sword_title"), dict) else {}),
            "title_keywords_found": [str(k) for k in (rec.get("title_keywords_found") or [])],
            # Lớp kiếm vừa luyện gần nhất (timeskip mặc định dùng lớp này) — chỉ ghi khi có.
            **({"last_class_key": rec["last_class_key"]} if isinstance(rec.get("last_class_key"), str) else {}),
            "classes": {ck: _load_sword_class(st) for ck, st in (rec.get("classes") or {}).items()},
        }
        for uid, rec in data.get("player_sword_path", {}).items()
    }

    # 🔮 Con Đường Ma Thuật (core/magic_path.py) — .get() tương thích save CŨ (chưa có key này); field hỏng bị lọc,
    # hồ sơ hỏng cả bản thì BỎ QUA riêng người đó (không làm sập cả lần nạp).
    def _opt_float(v):
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    def _opt_int(v):
        return int(v) if isinstance(v, int) and not isinstance(v, bool) else None

    def _fnum_dict(d) -> dict:
        return {str(k): float(v) for k, v in (d or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}

    def _load_magic_auto(a):
        if not isinstance(a, dict):
            return None
        out = {
            "channel": _opt_int(a.get("channel")) or 0,
            "style": a.get("style") if a.get("style") in ("lap", "chuan", "phep") else "lap",
            "runs": int(a.get("runs") or 0), "gained": float(a.get("gained") or 0.0),
            "msg": _opt_int(a.get("msg")),
        }
        if a.get("resting"):
            out["resting"] = True
        if a.get("resting_mana"):
            out["resting_mana"] = True
        if isinstance(a.get("focus"), str):   # phép tập trung đã chọn (Cấp 1: key S1_SPELLS · Cấp 2: key S2_SPELLS)
            out["focus"] = a["focus"]
        return out

    def _load_magic_class(st: dict) -> dict:
        src, written = st.get("source"), st.get("written")
        eff = st.get("last_self_effort")
        return {
            "stage": int(st.get("stage", 1)), "xp": float(st.get("xp", 0.0)),
            "sessions": int(st.get("sessions", 0)),
            "log": _fnum_dict(st.get("log")),
            "source": json.loads(json.dumps(src)) if isinstance(src, dict) and src.get("kind") else None,
            "written": json.loads(json.dumps(written)) if isinstance(written, dict) else None,
            "last_self_effort": _fnum_dict(eff) if isinstance(eff, dict) else None,
            "last_focus": st.get("last_focus") if isinstance(st.get("last_focus"), str) else None,
            "last_trained_at": _opt_float(st.get("last_trained_at")),
            "autotrain": _load_magic_auto(st.get("autotrain")),
            "s1_complete": bool(st.get("s1_complete", False)),
            # Cấp 2 (Trung Cấp) — trước đây KHÔNG được nạp lại -> restart bot là mất sạch tiến độ Cấp 2.
            "s2_xp": float(st.get("s2_xp", 0.0) or 0.0), "s2_sessions": int(st.get("s2_sessions", 0) or 0),
            "s2_log": _fnum_dict(st.get("s2_log")),
            "s2_complete": bool(st.get("s2_complete", False)),
            "s2_last_focus": st.get("s2_last_focus") if isinstance(st.get("s2_last_focus"), str) else None,
            "written2": json.loads(json.dumps(st.get("written2"))) if isinstance(st.get("written2"), dict) else None,
        }

    def _load_magic_rec(rec: dict) -> dict:
        fc, sg = rec.get("first_cast"), rec.get("staff_gift")
        out = {
            "talent": rec.get("talent") if isinstance(rec.get("talent"), str) else "binh_thuong",
            "learner_style": rec.get("learner_style") if isinstance(rec.get("learner_style"), str) else "ly_tri",
            "self_taught": bool(rec.get("self_taught", False)),
            "spells": _fnum_dict(rec.get("spells")),
            "spells2": _fnum_dict(rec.get("spells2")),   # lĩnh ngộ phép trung cấp (Cấp 2) — trước đây bị rơi khi nạp lại
            "first_cast": json.loads(json.dumps(fc)) if isinstance(fc, dict) else None,
            "staff_gift": json.loads(json.dumps(sg)) if isinstance(sg, dict) else None,
            "mana_bonus": float(rec.get("mana_bonus", 0.0) or 0.0),
            "teacher_sessions": int(rec.get("teacher_sessions", 0) or 0),
            "classes": {str(ck): _load_magic_class(st) for ck, st in (rec.get("classes") or {}).items()
                        if isinstance(st, dict)},
        }
        if isinstance(rec.get("last_class_key"), str):
            out["last_class_key"] = rec["last_class_key"]
        # Cột mốc Cấp 2: phép trung cấp đầu tiên / Thần Đồng / Vô Niệm — chống phát lại sự kiện sau khi restart.
        for _k in ("first_cast2", "prodigy"):
            if isinstance(rec.get(_k), dict):
                out[_k] = json.loads(json.dumps(rec[_k]))
        if _opt_float(rec.get("munen_at")) is not None:
            out["munen_at"] = _opt_float(rec.get("munen_at"))
        return out

    bot.player_magic_path = {}
    for _uid, _rec in (data.get("player_magic_path") or {}).items():
        try:
            bot.player_magic_path[int(_uid)] = _load_magic_rec(_rec)
        except Exception:
            import logging as _lg
            _lg.getLogger(__name__).warning("[storage] bỏ qua hồ sơ ma thuật hỏng của uid=%s", _uid, exc_info=True)

    # 👑 Ghế Thần Cấp của TOÀN SERVER (core/sword_path.py::_god_state) — ai đang ngồi ghế Kiếm/Thủy/Bắc Thần, số thứ tự
    # Bắc Thần, trần ghế Bắc Thần, ghế đang chờ lễ kế vị. Mất là mất cả ngai vàng -> PHẢI nạp lại, lọc field hỏng.
    def _load_god_state(raw) -> dict:
        from data import sword_path_stage7 as _s7   # import trễ: storage không phụ thuộc data ở mức module
        st = _s7.new_state()
        if not isinstance(raw, dict):
            return st
        def _opt_int(v):
            return int(v) if isinstance(v, int) and not isinstance(v, bool) else None
        for school, seats in (raw.get("seats") or {}).items():
            if school not in st["seats"] or not isinstance(seats, list):
                continue
            for s in seats:
                try:
                    st["seats"][school].append({
                        "user_id": int(s["user_id"]), "class_key": str(s["class_key"]),
                        "ordinal": _opt_int(s.get("ordinal")), "since": float(s.get("since", 0.0)),
                        "designated": _opt_int(s.get("designated")),
                    })
                except (KeyError, TypeError, ValueError, AttributeError):
                    continue
        if isinstance(raw.get("north_cap"), int) and not isinstance(raw.get("north_cap"), bool):
            st["north_cap"] = max(_s7.GOD_SEATS_BASE[_s7.NORTH_SCHOOL], min(_s7.NORTH_HARD_CAP, raw["north_cap"]))
        for school, v in (raw.get("vacancies") or {}).items():
            if school in st["seats"] and isinstance(v, dict):
                st["vacancies"][school] = {
                    "since": float(v.get("since", 0.0)) if isinstance(v.get("since"), (int, float)) else 0.0,
                    "reason": v.get("reason") if v.get("reason") in _s7.VACANCY_REASONS else "death",
                    "former": _opt_int(v.get("former")), "designated": _opt_int(v.get("designated")),
                }
        return st

    bot.sword_god_state = _load_god_state(data.get("sword_god_state"))
    # 🍗💧 Thanh Đói/Khát — .get() để tương thích ngược với save CŨ (trước khi có tính
    # năng này) chưa có key "player_hunger_thirst", mặc định rỗng thay vì crash. Người
    # chơi nào chưa từng có state sẽ tự được khởi tạo ĐẦY cả 2 thanh ở lần đọc đầu tiên
    # (xem core/hunger.py::_get_raw()), không phải bắt đầu ở 0 oan.
    bot.player_hunger_thirst = {
        int(k): {
            "hunger": float(v.get("hunger", hunger_module.HUNGER_MAX)),
            "thirst": float(v.get("thirst", hunger_module.THIRST_MAX)),
            "updated_at": float(v.get("updated_at", time.time())),
        }
        for k, v in data.get("player_hunger_thirst", {}).items()
    }
    # 🩸 Thương Tổn DOT — .get() tương thích ngược với save CŨ chưa có key này.
    bot.player_injuries = {
        int(k): {
            ik: {
                "severity": iv.get("severity", "mild"),
                "last_tick": float(iv.get("last_tick", time.time())),
                "ticks_survived": int(iv.get("ticks_survived", 0)),
                "escalated": bool(iv.get("escalated", False)),
                # 🧪 Liệu trình dài hạn (Bệnh Ma Thạch) — chỉ ghi khi có, tương thích save cũ.
                **({"cure_progress": float(iv["cure_progress"])} if iv.get("cure_progress") else {}),
                **({"last_treated_at": float(iv["last_treated_at"])} if iv.get("last_treated_at") else {}),
                **({"decay_at": float(iv["decay_at"])} if iv.get("decay_at") else {}),
            }
            for ik, iv in per_user.items()
        }
        for k, per_user in data.get("player_injuries", {}).items() if per_user
    }
    bot.player_mana_taint = {
        int(k): {"level": float(v.get("level", 0.0)), "updated_at": float(v.get("updated_at", time.time()))}
        for k, v in data.get("player_mana_taint", {}).items() if v
    }
    bot.player_tainted_dishes = {
        int(k): {rk: int(n) for rk, n in v.items() if n > 0}
        for k, v in data.get("player_tainted_dishes", {}).items() if v
    }
    bot.player_pregnant = {int(u) for u in data.get("player_pregnant", [])}
    bot.player_mana_incubation = {
        int(k): {"infected_at": float(v.get("infected_at", time.time())), "severity": str(v.get("severity", "mild"))}
        for k, v in data.get("player_mana_incubation", {}).items() if v
    }
    bot.material_rat_checked = {
        int(k): float(v) for k, v in data.get("material_rat_checked", {}).items()
    }
    bot.player_collection = {
        int(k): set(v) for k, v in data.get("player_collection", {}).items()
    }
    bot.player_weekly_dungeon = {
        int(k): v for k, v in data.get("player_weekly_dungeon", {}).items()
    }
    bot._shadow_clones = {int(k): v for k, v in data.get("shadow_clones", {}).items()}
    bot.player_shadow_image = {int(k): str(v) for k, v in data.get("player_shadow_image", {}).items()}
    bot.player_ranged_form = {
        int(k): bool(v) for k, v in data.get("player_ranged_form", {}).items()
    }
    bot.player_beta_access = {
        id_name: set(int(uid) for uid in uids)
        for id_name, uids in data.get("player_beta_access", {}).items()
    }
    # 💀 Role bị tạm gỡ lúc "chết" (xem ghi chú ở _serialize() phía trên) — .get() để
    # tương thích ngược với save CŨ (trước khi có tính năng này) chưa có key này.
    bot.hardcore_dead_saved_roles = {
        int(uid): [int(rid) for rid in role_ids]
        for uid, role_ids in data.get("hardcore_dead_saved_roles", {}).items()
    }
    # 📢 .get() để tương thích ngược với save CŨ (trước khi có tính năng quét bù này)
    # chưa có key này — mặc định rỗng, KHÔNG crash.
    bot.hardcore_death_announced = {
        int(uid): week_key
        for uid, week_key in data.get("hardcore_death_announced", {}).items()
    }

    # --- Hệ thống Đợt Tràn Ô Nhiễm / Fixer / Cầu Nguyện (import trễ để tránh vòng lặp
    # import, giống cách PlayerGachaState được import trễ ở đầu hàm này) ---
    from core.world_event import WorldEventState
    from core.fixer import FixerTrialState
    from core.corrosion_cult import CorrosionState

    bot.world_event_state = {
        int(k): WorldEventState.from_dict(v) for k, v in data.get("world_event_state", {}).items()
    }
    bot.apoc_channels = {
        int(k): v for k, v in data.get("apoc_channels", {}).items()
    }
    # 🐛 FIX: xem ghi chú ở _serialize() phía trên — .get() để tương thích ngược với
    # save CŨ (trước bản fix này) chưa có key "apoc_spawn_channels", mặc định rỗng
    # thay vì crash khi nạp save cũ.
    bot.apoc_spawn_channels = {
        int(guild_id): [int(cid) for cid in channel_ids]
        for guild_id, channel_ids in data.get("apoc_spawn_channels", {}).items()
    }
    bot.fixer_trials = {
        int(k): FixerTrialState.from_dict(v) for k, v in data.get("fixer_trials", {}).items()
    }
    bot.fixer_certificates = {
        int(k): v for k, v in data.get("fixer_certificates", {}).items()
    }
    bot.fixer_grades_achieved = {
        int(k): set(v) for k, v in data.get("fixer_grades_achieved", {}).items()
    }
    bot.fixer_quests = {
        int(k): v for k, v in data.get("fixer_quests", {}).items()
    }
    # 📊 Thống kê kill theo tuần — .get() để tương thích ngược với save CŨ (trước bản
    # cập nhật này) chưa có key "fixer_weekly_kills", mặc định rỗng thay vì crash.
    bot.fixer_weekly_kills = {
        int(k): v for k, v in data.get("fixer_weekly_kills", {}).items()
    }
    bot.corrosion_states = {
        int(k): CorrosionState.from_dict(v) for k, v in data.get("corrosion_states", {}).items()
    }
    # 🎨 Color Fixer — tương thích ngược: save cũ (trước bản Biệt Danh/Role Riêng) lưu
    # PHẲNG dạng list[user_id]; save mới lưu dict {user_id: {"nickname", "role_id"}}.
    # Gặp list cũ -> tự nâng cấp thành entry rỗng (chưa có biệt danh/role riêng) cho
    # từng người, KHÔNG làm mất trạng thái "đang là Color Fixer" của họ.
    # ☣️ "corrosion_role_id" (mới thêm) — dùng .get() nên save CŨ HƠN (trước khi có key
    # này) vẫn nạp được bình thường, tự coi như None (chưa từng Ăn Mòn lần nào -> role ☣️
    # sẽ được tự tạo ở lần Ăn Mòn kế tiếp, xem core/fixer.py::grant_color_fixer()).
    raw_color_fixers = data.get("fixer_color_fixers", {})
    if isinstance(raw_color_fixers, list):
        bot.fixer_color_fixers = {
            int(uid): {"nickname": None, "role_id": None, "corrosion_role_id": None}
            for uid in raw_color_fixers
        }
    else:
        bot.fixer_color_fixers = {
            int(uid): {
                "nickname": v.get("nickname"),
                "role_id": v.get("role_id"),
                "corrosion_role_id": v.get("corrosion_role_id"),
            }
            for uid, v in raw_color_fixers.items()
        }

    # 🏢 L Corp — sổ Dị Thường (core/lcorp.py). Field MỚI — .get() để tương thích ngược
    # với save CŨ (trước bản cập nhật này) chưa có 2 key này, mặc định rỗng/1 thay vì
    # crash. lcorp_next_id LUÔN nạp SAU lcorp_abnormalities và tự nâng lên đúng
    # (max ID đã có + 1) nếu số lưu trong save lỡ nhỏ hơn — phòng trường hợp save bị
    # sửa tay/hỏng giữa chừng, không bao giờ cấp trùng ID với Abnormality đã có sẵn.
    from core.lcorp import Abnormality  # import trễ để tránh vòng, giống PlayerGachaState ở trên
    bot.lcorp_abnormalities = {
        int(k): Abnormality.from_dict(v) for k, v in data.get("lcorp_abnormalities", {}).items()
    }
    saved_next_id = data.get("lcorp_next_id", 1)
    max_existing_id = max(bot.lcorp_abnormalities.keys(), default=0)
    bot.lcorp_next_id = max(saved_next_id, max_existing_id + 1)
    # 🌫️ Pool kênh PHỤ Tầng 3 (mirror apoc_spawn_channels — xem ghi chú ở save_state()).
    bot.lcorp_spread_channels = {
        int(k): list(v) for k, v in data.get("lcorp_spread_channels", {}).items()
    }
    # 📋 4 Đức Hạnh nhân viên L Corp — .get() để tương thích ngược với save CŨ (trước
    # bản cập nhật này) chưa có key "lcorp_employee_stats", mặc định rỗng thay vì
    # crash (mọi nhân viên tự bắt đầu lại từ sàn 10, đúng hành vi get_employee_stats()
    # khi gặp user_id mới — xem core/lcorp_employees.py). float() từng giá trị đề
    # phòng JSON lỡ nạp lại thành int nếu chỉ số vừa hay chạm mốc tròn số.
    bot.lcorp_employee_stats = {
        int(uid): {virtue: float(value) for virtue, value in stats.items()}
        for uid, stats in data.get("lcorp_employee_stats", {}).items()
    }

    # 🧪 Backup snapshot test Ăn Mòn/Tận Thế (xem ghi chú ở _serialize() phía trên).
    bot.corrosion_test_backups = {
        int(k): v for k, v in data.get("corrosion_test_backups", {}).items()
    }
    bot.apoc_test_backups = {
        int(k): v for k, v in data.get("apoc_test_backups", {}).items()
    }

    # ⭐ Level RIÊNG THEO USER (core/user_level.py, MỚI) — .get() để tương thích ngược
    # với save CŨ (trước bản cập nhật này) chưa có key "player_level", mặc định rỗng
    # thay vì crash (người chơi nào chưa từng có state sẽ tự được khởi tạo Level 1 ở
    # lần đọc đầu tiên, xem core/user_level.py::_get_raw()). "soul_created_at" giữ
    # nguyên None nếu chưa lập Hồn Thư (KHÔNG ép về giá trị mặc định nào khác, khác
    # "updated_at" của player_hunger_thirst luôn có giá trị).
    bot.player_level = {
        int(k): {
            "level": int(v.get("level", 1)),
            "xp": int(v.get("xp", 0)),
            "soul_created_at": v.get("soul_created_at"),
            "lifespan_bonus_days": float(v.get("lifespan_bonus_days", 0.0)),
            "lifespan_skipped_days": float(v.get("lifespan_skipped_days", 0.0)),
            # 🔮 Mana (core/user_level.py, MỚI) — .get() để tương thích ngược với save
            # CŨ (trước khi có Mana) chưa có 2 key này -> None, tự khởi tạo ĐẦY ở lần
            # đọc đầu tiên (xem user_level.py::_apply_mana_regen()), không bắt đầu ở 0 oan.
            "mana": v.get("mana"),
            "mana_updated_at": v.get("mana_updated_at"),
        }
        for k, v in data.get("player_level", {}).items()
    }

    # 📜 Biên Niên Sử thế giới — save cũ chưa có key -> None (get_state() tự tạo mới).
    _wc = data.get("world_chronicle")
    bot.world_chronicle = None
    if isinstance(_wc, dict) and _wc.get("epoch") is not None:
        try:
            bot.world_chronicle = {
                "epoch": float(_wc["epoch"]),
                "next_id": int(_wc.get("next_id", 1)),
                "entries": [e for e in _wc.get("entries", []) if isinstance(e, dict)],
                "seen": dict(_wc.get("seen", {})),
                "dead": [int(x) for x in _wc.get("dead", [])],
                # Mở rộng (Tháp Zenith / hạng Hội / ma pháp / trang bị Huyền Thoại / nguyên nhân chết).
                "firsts": dict(_wc.get("firsts", {})),
                "prog": _wc.get("prog") if isinstance(_wc.get("prog"), dict) else None,
                "causes": dict(_wc.get("causes", {})),
                "undated_before": float(_wc.get("undated_before", 0.0) or 0.0),
            }
        except (TypeError, ValueError):
            bot.world_chronicle = None

    # 👻 Chủng Tộc Ngạ Quỷ do Admin gán thủ công (core/soul_book.py::set_nga_quy()) —
    # field MỚI, .get() để tương thích ngược với save CŨ chưa có key này -> mặc định
    # rỗng (không ai là Ngạ Quỷ cho tới khi Admin chủ động gán lại).
    bot.player_race_override = {
        int(k): v for k, v in data.get("player_race_override", {}).items()
    }

    # 💧 Thông Thạo Kỹ Năng Cá Nhân (core/personal_skill_duel.py, Đấu Ma Pháp) — field
    # MỚI, .get() để tương thích ngược với save CŨ chưa có key này -> mặc định rỗng
    # (mỗi skill tự khởi tạo Level 1/0 EXP ở lần cast đầu tiên, xem
    # core/personal_skill_duel.py::_get_prof_raw()).
    bot.player_skill_proficiency = {
        int(uid): {
            skill_key: {"level": int(v.get("level", 1)), "exp": int(v.get("exp", 0))}
            for skill_key, v in per_user.items()
        }
        for uid, per_user in data.get("player_skill_proficiency", {}).items()
    }

    # 🎁 Quyền sở hữu Kỹ Năng Cá Nhân (xem ghi chú ở _serialize() phía trên) — field
    # MỚI, .get() để tương thích ngược với save CŨ chưa có key này -> mặc định rỗng
    # (không ai sở hữu Kỹ Năng nào cho tới khi Owner/Admin cấp lại qua !kynang_give).
    bot.player_personal_skills = {
        int(uid): set(skills)
        for uid, skills in data.get("player_personal_skills", {}).items()
    }

    # 🔮 Khối Cầu Pha Lê Thẩm Định (xem ghi chú ở _serialize() phía trên) — field MỚI,
    # .get() để tương thích ngược với save CŨ chưa có key này -> mặc định rỗng (chưa ai
    # từng thẩm định, mọi người vẫn dùng `!cham_qua_cau` được lần đầu bình thường).
    bot.player_awakened_elements = {
        int(uid): set(elements)
        for uid, elements in data.get("player_awakened_elements", {}).items()
    }

    # 🌙 Mê Hoặc (xem ghi chú ở _serialize() phía trên) — field MỚI, .get() để tương
    # thích ngược với save CŨ chưa có key này -> mặc định rỗng (không ai đang bị mê
    # hoặc gì cả).
    bot.player_charm_state = {
        int(victim_id): int(controller_id)
        for victim_id, controller_id in data.get("player_charm_state", {}).items()
    }

    # 🌙 MỚI — bonus sức mê hoặc đi kèm Mê Hoặc (xem ghi chú ở _serialize() phía trên),
    # .get() để tương thích ngược với save CŨ chưa có key này -> mặc định rỗng (không
    # ai đang mang bonus nào).
    bot.player_charm_power_bonus = {
        int(victim_id): float(bonus)
        for victim_id, bonus in data.get("player_charm_power_bonus", {}).items()
    }

    # 🌙 Danh hiệu Nguyệt Vu Nữ + bộ đếm luân phiên Quyến Rũ — ⚠️ SỬA BUG (xem ghi chú
    # ở _serialize() phía trên), field MỚI thêm vào load, .get() để tương thích ngược
    # với save CŨ chưa có 2 key này -> mặc định rỗng (chưa ai có danh hiệu, bộ đếm về 0).
    bot.player_nguyet_vu_nu = set(int(uid) for uid in data.get("player_nguyet_vu_nu", []))
    bot.player_charm_use_count = {
        int(uid): int(count)
        for uid, count in data.get("player_charm_use_count", {}).items()
    }

    # 📍 Vị Trí Chiến Trường cá nhân (xem ghi chú ở _serialize() phía trên) — field
    # MỚI (trước đây cố ý không lưu), .get() để tương thích ngược với save CŨ chưa có
    # key này -> mặc định rỗng (mọi người tự spawn lại bình thường ở lần đọc vị trí
    # đầu tiên, xem core/field_position.py::new_field_state()). .get() thêm ở TỪNG
    # field con để chịu được state cũ/hỏng thiếu field (VD lưu từ 1 bản field_state
    # tương lai có thêm key mới) mà KHÔNG crash toàn bộ load_state() — move_buffs rỗng
    # nếu thiếu, channel_key None nếu thiếu (get_field_state() ở Cog sẽ tự coi là lệch
    # kênh hiện tại và spawn lại, an toàn).
    bot.personal_field_positions = {
        int(uid): {
            "x": int(state.get("x", 0)),
            "y": int(state.get("y", 0)),
            "z": int(state.get("z", 0)),
            "spawn_x": int(state["spawn_x"]) if state.get("spawn_x") is not None else None,
            "spawn_y": int(state["spawn_y"]) if state.get("spawn_y") is not None else None,
            "move_buffs": dict(state.get("move_buffs", {})),
            "channel_key": state.get("channel_key"),
        }
        for uid, state in data.get("personal_field_positions", {}).items()
    }

    bot.player_gacha_state = {}
    for combo_key, state_dict in data.get("player_gacha_state", {}).items():
        uid_str, banner_key = combo_key.split(":", 1)
        bot.player_gacha_state[(int(uid_str), banner_key)] = PlayerGachaState.from_dict(state_dict)

    # 🗡️ Trận Dungeon/Đợt Tràn đang dở dang (xem ghi chú ở _serialize() phía trên) —
    # import trễ để tránh vòng lặp import (core.dungeon_battle import từ data.identities/
    # core.models, không nên import core.dungeon_battle ở top-level của module này).
    from core.dungeon_battle import DungeonRun

    from core import user_level  # import trễ, chỉ dùng để tra lại offense_levels bên dưới

    for channel_id_str, run_data in data.get("active_dungeons", {}).items():
        try:
            run = DungeonRun.from_dict(run_data)
            # ⭐ Level RIÊNG THEO USER — from_dict() không tự khôi phục run.offense_levels
            # (giá trị chỉ là 1 snapshot tra tại lúc dựng trận, KHÔNG phải state cần lưu
            # xuống JSON, xem core/dungeon_battle.py::DungeonRun.__init__()) -> tra lại
            # NGAY tại đây (bot đã có sẵn trong scope) để Clash sau khi bot restart vẫn
            # tính đúng bonus theo Level MỚI NHẤT của từng người, thay vì rơi về mặc định
            # Level 1 cho tới khi có trận Dungeon mới.
            run.offense_levels = {uid: user_level.get_level(bot, uid) for uid in run.players}
            bot.active_dungeons[int(channel_id_str)] = run
        except Exception as e:
            # VD "equip_key" đã lưu không còn tồn tại trong IDENTITY_DB (id bị xoá khỏi
            # game giữa 2 lần chạy bot), hoặc dữ liệu save cũ/hỏng không đúng cấu trúc
            # DungeonRun hiện tại -> BỎ QUA đúng phiên này (channel đó coi như hết
            # trận, không tự khôi phục được), KHÔNG để 1 phiên hỏng làm crash toàn bộ
            # load_state() (mất luôn dữ liệu equip/tiền/gacha... của MỌI người).
            print(f"[storage] Bỏ qua nạp active_dungeons[{channel_id_str}] — lỗi: {e}")

    # 🗼 Lượt leo Tháp Zenith ĐANG DỞ DANG (xem ghi chú ở _serialize() phía trên) —
    # import trễ, cùng lý do với DungeonRun ở trên (core.babel_tower import từ
    # data.babel_floors/core.equipment, không nên import ở top-level module này).
    from core.babel_tower import BabelRun

    for channel_id_str, run_data in data.get("active_babel_runs", {}).items():
        try:
            bot.active_babel_runs[int(channel_id_str)] = BabelRun.from_dict(run_data)
        except Exception as e:
            # VD data lưu thiếu "floor", hoặc hỏng/không đúng cấu trúc BabelRun hiện
            # tại -> BỎ QUA đúng phiên này (kênh đó coi như hết lượt leo, người chơi
            # cần /babel_start lại — mốc tầng cao nhất đã dọn KHÔNG mất, xem
            # bot.babel_progress ở trên), KHÔNG để 1 phiên hỏng làm crash toàn bộ
            # load_state() (mất luôn dữ liệu equip/tiền/gacha... của MỌI người).
            print(f"[storage] Bỏ qua nạp active_babel_runs[{channel_id_str}] — lỗi: {e}")