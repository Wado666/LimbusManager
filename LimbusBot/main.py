import discord
from discord.ext import commands, tasks
from typing import TYPE_CHECKING
import importlib

import config
from core.storage import load_state, save_state, flush_state
from core.economy import is_hardcore_locked, is_hardcore_hp_locked, is_corrosion_locked, tick_starvation_penalty, get_hardcore_hp
from core.hardcore_roles import (
    sync_dead_role_for_member, announce_hardcore_death, backfill_hardcore_death_announcements,
)
from core.apoc_idle import tick_apoc_idle_encounters, tick_apoc_waiting_pools
from core.dungeon_voice import resume_all_music_sessions
from core import hunger as hunger_core
from core import world_chronicle as chronicle_core
from core import synced_compiler

if TYPE_CHECKING:
    from core.battle import Battle

class LimbusBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=config.COMMAND_PREFIX, intents=discord.Intents.all(), help_command=None)

        # ---------------------------------------------------------
        # State dùng chung giữa các Cog
        # ---------------------------------------------------------
        # Nạp dữ liệu đã lưu (equip, ví, pity gacha, mảnh vỡ, bộ sưu tập) TRƯỚC
        # khi bất kỳ Cog nào chạy — xem core/storage.py. Nếu chưa có file save
        # (lần đầu chạy bot), các dict này sẽ được khởi tạo rỗng như trước.
        from cogs.backup import restore_before_load
        restore_before_load(self, config.BOT_TOKEN)   # lấy bản mới nhất trong DM trước khi nạp
        load_state(self)

        # 🧹 Mỗi lần khởi động: bỏ trận/Apoc đang dở, hồi đói khát, xoá bệnh (giữ ID đang equip).
        from core import restart_reset
        restart_reset.reset_on_startup(self)

        # 🌑 Dọn Bóng (core/shadow_duel.py) còn sót trong file lưu nếu bot sập giữa trận Bóng:
        # mọi user_id ÂM trong dict player_*/duel_* đều là rác. PHẢI chạy ngay sau load_state().
        from core import shadow_duel
        shadow_duel.purge_orphan_shadows(self)

        # Trận PvP (`/fight`) đang diễn ra là state TẠM THỜI, KHÔNG lưu ra đĩa — mất khi
        # bot restart là CHỦ Ý (PvP 1vs1 ngắn, không đáng để khôi phục).
        # ⚠️ (Đã sửa) self.active_dungeons KHÔNG còn bị gán rỗng ở đây nữa — load_state()
        # ở dòng trên giờ đã tự khởi tạo VÀ khôi phục lại đúng trận Dungeon/Đợt Tràn
        # đang dở dang (nếu có) từ save_state.json, xem core/storage.py::load_state()
        # + core/dungeon_battle.py::DungeonRun.from_dict(). Gán đè `= {}` ở đây như
        # code CŨ sẽ xoá mất dữ liệu vừa khôi phục đó ngay lập tức.
        self.active_battles: dict[tuple, "Battle"] = {}

    async def setup_hook(self):
        try:
            _compile_res = synced_compiler.compile_and_apply_all()
            if _compile_res.get("applied"):
                print(
                    f"⚙️ [Compiler] Đã biên dịch & nạp dữ liệu đồng bộ: "
                    f"IDs={_compile_res.get('identities', 0)}, EGO={_compile_res.get('egos', 0)}, "
                    f"TrangBị={_compile_res.get('equipment', 0)}, Banner={_compile_res.get('banners', 0)}, "
                    f"Quest={_compile_res.get('quests', 0)}, Shop={_compile_res.get('shops', 0)}"
                )
        except Exception as _sync_err:
            print(f"⚠️ [Compiler] Lỗi nạp data/synced lúc khởi động: {_sync_err}")

        # Đã thêm "cogs.dungeon" và "cogs.guide" vào danh sách nạp.
        # 🆕 "cogs.server_setup" (/server_setup_roles — tự tạo role RIÊNG cho server mới,
        # xem core/guild_config.py) và "cogs.duel_channels" (/duel_add_channel — pool
        # kênh Đấu Ma Pháp RIÊNG theo server, mirror /apoc_add_channel) — cả 2 MỚI thêm
        # cùng đợt với cogs/guide.py, đặt NGAY SAU "cogs.guide" cho dễ đọc theo cụm tính
        # năng "cấu hình server mới". "cogs.help" VẪN được nạp — lệnh `/help` cũ đã ĐỔI
        # TÊN thành `/help_skills` (xem docstring cogs/help.py), KHÔNG còn chiếm quyền
        # `/help` mặc định nữa, `/guide` mới là cẩm nang tổng hợp chính.
        for extension in (
            "cogs.identity",
            "cogs.combat",
            "cogs.economy",
            # 🛠️ !banneradmin — [Owner Bot] bảng giao diện khoá/mở banner gacha + đặt thời hạn; sau mỗi thao tác bắn sự kiện
            # `banner_changed` để cogs.economy tự cập nhật mọi bảng /gacha đang mở. Lưu ở data/banner_overrides.json.
            "cogs.banner_admin",
            "cogs.help",
            "cogs.dungeon",
            "cogs.dungeon_multi",  # 👥 Dungeon nhiều ID (!dkenh, !chon, !doihinh)
            "cogs.guide",
            "cogs.guide_dungeon",  # !guide_dungeon — cẩm nang Hầm Ngục (prefix thuần)
            "cogs.server_setup",
            "cogs.duel_channels",
            "cogs.start",
            "cogs.maid_in_the_dark",
            "cogs.music",
            "cogs.apocalypse",
            "cogs.weather",  # 🌦️ Hệ thời tiết (prefix thuần: !weather on/off/status...)
            "cogs.lcorp",
            "cogs.lcorp_hr",
            "cogs.lcorp_captive",
            "cogs.lcorp_employee",
            "cogs.lcorp_work_actions",
            "cogs.tavern",
            "cogs.clinic",
            # 🩺 Thương Tổn DOT (core/injury_status.py, CHỈ Đấu Ma Pháp) — `!treat_injury`
            # (Bác Sĩ/Y Tá chữa dứt điểm), `!injuries` (xem hồ sơ) + vòng nền 60s bào Sinh
            # Mệnh Tuần cho người đang chảy máu/nhiễm trùng... kể cả khi họ không gõ lệnh.
            # CHẠY SONG SONG với "cogs.clinic" (`!treat` hồi %HP) — không thay thế.
            # Xem cogs/injury_clinic.py.
            "cogs.injury_clinic",
            # 🍲 Nấu ăn từ Nguyên Liệu Quái Vật + nhiễm ma lực (Bệnh Ma Thạch) — `!cong_thuc`,
            # `!che_bien`, `!nhiem_ma_thach`, `!mang_thai` (Admin). Xem cogs/cooking.py.
            "cogs.cooking",
            "cogs.heal_all",
            "cogs.id_give",
            "cogs.backup",  # !saoluu + tự gửi bản sao lưu cho Owner
            "cogs.id_restore",  # !capid — cấp lại ID banner
            "cogs.card_art",  # !anhthe — ảnh thẻ Uptie III/IV cho màn chọn đội
            "cogs.lcorp_ego_gift",
            # 📖 Hồn Thư (core/soul_book.py + core/user_level.py, Level RIÊNG THEO
            # USER) — cog MỚI, trước đây được tạo nhưng CHƯA thêm vào danh sách nạp ở
            # đây, nên lệnh /hon_thu chưa từng hoạt động dù file cog đã tồn tại.
            "cogs.soul_book",
            # 🎒 Trang Bị (core/equipment.py, data/weapons.py + armor.py + accessories.py)
            # — cog MỚI, gắn 1 lựa chọn "🎒 Trang Bị" thẳng vào dropdown `/hon_thu`
            # (xem cogs/soul_book.py::SoulBookView) + entry riêng `/trang_bi` dùng độc
            # lập. Đặt NGAY SAU "cogs.soul_book" cho dễ đọc — thứ tự nạp KHÔNG bắt buộc
            # phải đúng (soul_book.py import cogs.soul_book_equipment TRỄ, bên trong
            # on_select(), không phải ở top-level).
            "cogs.soul_book_equipment",
            # 🗡️ Kiếm Đạo / Con Đường Kiếm Sĩ (core/sword_path.py, data/sword_path.py) — gắn vào
            # dropdown `/hon_thu` như Trang Bị. ⚠️ CỐ Ý KHÔNG nạp gì ở đây: cogs/sword_path.py
            # chỉ chứa Embed + View, KHÔNG có Cog/setup()/lệnh (đã gần chạm trần 100 lệnh) —
            # soul_book.py import trễ khi người chơi chọn "Kiếm Đạo". Hot-reload qua
            # `!reloadcore` (xem CORE_MODULES bên dưới).
            # 📜 Kỹ Năng Cá Nhân (data/personal_skills.py) — /kynang, /kynang_list,
            # /kynang_give, /kynang_take — cùng lý do với "cogs.soul_book" ở trên: file
            # cog đã tồn tại nhưng CHƯA có trong danh sách nạp, nên 4 lệnh này chưa
            # từng hoạt động cho tới bản sửa này.
            # ⚔️ BẢN GỘP MỚI: cogs/personal_skills.py giờ chứa CẢ /kynang (roleplay +
            # combat hệ Thuỷ thật) LẪN Đấu Ma Pháp (attack/block/evade/focus/surrender/
            # move) — tất cả phần Đấu Ma Pháp đều PREFIX (`!atk`, `!duel_block`,
            # `!duel_evade`, `!duel_focus`, `!duel_surrender`, `!move`), KHÔNG tốn thêm
            # slash slot. File cũ "cogs/personal_skill_duel.py" (8 lệnh /duel_* dạng
            # hybrid/slash, mô hình cặp đấu challenge/accept CŨ) đã bị THAY THẾ hoàn
            # toàn — CỐ Ý KHÔNG nạp nữa (nạp cả 2 sẽ crash vì trùng tên lệnh
            # duel_block/duel_evade/duel_focus/duel_surrender, và tốn thêm 8 slash slot
            # không cần thiết). File cũ có thể xoá khỏi repo.
            "cogs.personal_skills",
            # 🌑 Tranh Danh với BÓNG — PREFIX THUẦN (`!bong`, `!bong atk/thu/ne/tap/skill/thua`),
            # KHÔNG tốn slash slot. Thay cho /duel_challenge (bản gộp cũ trong
            # cogs/personal_skill_duel.py, đã bị bỏ). Import helper từ cogs.personal_skills
            # ở top-level nên PHẢI đặt SAU "cogs.personal_skills".
            "cogs.shadow_duel",
            # ⌛ [Admin] !timeskip — mô phỏng luyện kiếm theo số ngày thế giới đã bỏ qua.
            "cogs.sword_path_timeskip",
            # 🔮 /mana_add — [Admin] cộng thẳng Mana cho 1 người chơi (kẹp trần theo
            # Level, core/user_level.py::admin_add_mana() MỚI thêm).
            "cogs.mana_admin",
            # 🗼 Đại Mê Cung Babel — Tháp Thiên Đường Zenith (core/babel_tower.py) — cog
            # MỚI, CHỈ chứa /babel_enter, /babel_leave, /babel_status, /babel_target
            # (tổ đội + vào/ra tầng). 4 lệnh combat thật (!atk, !move, !thu, !ne, !tap,
            # /kynang) KHÔNG nằm ở đây — chúng đã có sẵn ở "cogs.personal_skills" (Đấu
            # Ma Pháp) và được TÁI SỬ DỤNG cho PvE Babel qua nhánh nhận diện
            # bot.active_babel_runs bên trong chính personal_skills.py, xem docstring
            # đầu cogs/babel_party.py. Load SAU "cogs.personal_skills" vì babel_party.py
            # không phụ thuộc gì tới nó (chỉ core/babel_tower.py), nhưng đặt cạnh nhau
            # cho dễ đọc theo đúng cụm tính năng Đấu Ma Pháp.
            "cogs.babel_party",
            "cogs.day_gieng",  # 🕯️ Đáy Giếng (Đợt 1: khung state, sảnh chờ Forum, cổng Vergilius)
    "cogs.rp_prisoner",  # ⛓️ !rp_tunhan on|off|status (Owner/Admin)
            # 🕰️ Khôi Phục Tiến Trình Tầng (đánh lại 1 tầng ĐÃ vượt, VD Tầng 50 — Alice,
            # mà không mất tiến trình hiện tại) — item mua/dùng qua Kho Vật Tư có sẵn
            # ("cogs.guild_hall" + "cogs.tavern", xem data/guild_supplies.py +
            # core/guild_supplies.py + core/babel_tower.py mục "🕰️ KHÔI PHỤC TIẾN
            # TRÌNH TẦNG"). Cog này CHỈ còn lệnh xem trạng thái (!babel_restore) — đặt
            # cạnh "cogs.babel_party" vì cùng thuộc cụm tính năng Tháp Zenith.
            "cogs.babel_restore",
            # 🧠 /lenh · !lenh — điều khiển nhân vật bằng câu chữ tự nhiên (AI dịch ra tối đa
            # 4 bước kynang/atk/thu/ne/tap/move rồi GỌI LẠI đúng lệnh thật). Dùng BỘ KEY AI
            # RIÊNG (PROMPT_CONTROL_AI_* trong .env, core/prompt_control_api.py), không ăn
            # quota NPC. Import `cogs.personal_skills` ở top-level nên đặt SAU nó (và sau
            # babel_party/guild_hall về mặt đọc hiểu). Thiếu key -> /lenh tự báo "AI không
            # khả dụng", KHÔNG chặn bot khởi động.
            "cogs.prompt_control",
            # 🤖 !tuluyen_auto — TỰ LUYỆN KIẾM mỗi buổi (lặp công thức của người chơi hoặc theo ⭐ gợi ý Cấp 3).
            # Import `cogs.personal_skills` + `cogs.sword_path` + `core.sword_path` ở top-level/trong hàm
            # nên đặt SAU chúng. Thiếu core/sword_plan.py -> chỉ tắt chế độ `chuan`, cog vẫn nạp.
            "cogs.sword_autotrain",
            # 🔮 !mathuat_auto — TỰ LUYỆN MA THUẬT mỗi buổi (song song cogs.sword_autotrain). Import `cogs.personal_skills`
            # + `cogs.magic_path` + `core.magic_path` ở top-level/trong hàm nên đặt SAU chúng. Thiếu dòng này thì nút
            # "Tự Luyện (Auto)" chỉ ghi trạng thái bật mà KHÔNG có vòng nền nào luyện thật.
            "cogs.magic_autotrain",
            # 👑 !ngai_vang · !than_ke_vi · !than_nhuong · !than_mo_ghe · !than_thoai_vi — lệnh Cấp 7 (Thần Cấp / Ngai Vàng).
            # PREFIX THUẦN (không tốn slash slot). Import `cogs.sword_path_god` + `core.sword_path` ở top-level nên đặt SAU
            # chúng; để `/lenh` (core/prompt_command_registry.py) gọi hộ được thì tên lệnh phải khớp registry.
            "cogs.sword_path_god_cmds",
            # 🧹 /purge · !purge — [Owner Bot] xoá N tin nhắn gần nhất do chính bot gửi
            # trong kênh hiện tại, dùng được ở BẤT KỲ server nào (không cần Manage
            # Messages, không cần Admin server — chỉ Owner Bot thật). Xem docstring
            # đầy đủ ở cogs/purge.py.
            "cogs.purge",
            "cogs.moderation",  # 🛡️ Prefix thuần: !warn/!unwarn/!kick/!ban/!unban/!timeout + !lwarn/!lban/!lunban
            # 🪪 /id_info · /collection — tra cứu THUẦN (không sửa state): xem stat bất kỳ
            # Id nào KHÔNG cần trang bị trước (/id_info), và xem lại Bộ Sưu Tập Id đã roll
            # trúng/được cấp (/collection) — trước bản này CHƯA có lệnh nào cho 2 việc này.
            "cogs.id_lookup",
            # 🏘️ Hội Mạo Hiểm Giả (Fake Adventurer's Guild) — /guildhall_setup,
            # /guildhall_enter, !move/!vitri (dùng CHUNG lệnh với Đấu Ma Pháp, xem
            # cogs/personal_skills.py — tự nhận diện Thread khu vực), /hmh_giao_dich,
            # /goll_vi, /goll_cap, /goll_ty_gia. Core (core/guild_hall.py, core/goll.py) + 5 map
            # khu vực (data/channel_maps.py::GUILD_HALL_AREA_KEYS) + persist
            # (core/storage.py) ĐÃ có sẵn từ trước — cog này là mảnh còn thiếu DUY NHẤT
            # khiến toàn bộ tính năng chưa hoạt động (file cog đã tồn tại nhưng chưa
            # từng được nạp).
            "cogs.guild_hall",
            # 🗣️ NPC nhập vai (AI thật, Claude API) cho 5 khu vực Hội Mạo Hiểm Giả +
            # Chương Dạo Đầu tuyến tính "Kẻ Đứng Dưới Chân Tháp" trước khi vào Tháp
            # Zenith thật (data/guild_npcs.py, core/npc_engine.py, core/npc_ai.py) —
            # /npc_bind, /npc_unbind, /npc_set_image, /npc_progress, /npc_reset,
            # /npc_image_status. Đặt NGAY SAU "cogs.guild_hall" vì NPC gắn thẳng vào
            # đúng 5 Thread khu vực Hội đã có sẵn ở cog đó. Cần NPC_AI_API_KEY trong
            # .env để nhập vai linh hoạt thật — thiếu key thì tự rơi về fallback_lines
            # có sẵn, KHÔNG chặn bot khởi động.
            "cogs.guild_npcs",
            # 🩸 Cảnh báo/debuff thể trạng (Sinh Mệnh Tuần / Đói / Khát) — embed nhắc yếu sau
            # mỗi lệnh + debuff THẬT trong Đấu Ma Pháp (sát thương, né tránh, di chuyển).
            # Xem cogs/vitals_warning.py + core/vitals_warning.py + data/vitals_warnings.py.
            "cogs.vitals_warning",
            # 🌐 !showcase · !servers · !guilds — [Owner Bot] xem danh sách server bot đang ở
            # (PREFIX THUẦN, không tốn slash slot). Xem cogs/showcase.py.
            "cogs.showcase",
        ):
            await self.load_extension(extension)
        print("✅ Đã nạp toàn bộ module Game. Hệ thống sẵn sàng!")

        # 🔄 TỰ ĐỘNG ĐỒNG BỘ SLASH COMMAND — chạy mỗi lần bot khởi động (kể cả restart
        # bình thường), KHÔNG cần Owner tự gõ `!sync` tay nữa như trước. Đặt Ở ĐÂY (sau
        # khi TOÀN BỘ Cog đã load_extension() xong ở trên) để bot.tree đã có đủ mọi lệnh
        # hybrid/slash mới thêm — sync SỚM hơn (trước load_extension) sẽ đồng bộ THIẾU
        # lệnh của các Cog nạp sau.
        #
        # ⚠️ Đây là sync GLOBAL (bot.tree.sync() không truyền guild) — Discord có thể mất
        # tới khoảng 1 tiếng để lệnh MỚI/ĐỔI hiện ra ở TẤT CẢ server, đây là giới hạn của
        # chính Discord API, không phải lỗi bot. Lệnh CŨ không đổi gì vẫn dùng được ngay
        # lập tức trong lúc chờ, không bị "biến mất" giữa chừng.
        #
        # Nếu bot chỉ chạy trong 1 server DUY NHẤT và muốn lệnh cập nhật GẦN NHƯ TỨC THÌ
        # mỗi lần restart, thêm GUILD_ID vào config.py rồi đổi dòng dưới thành:
        #     guild = discord.Object(id=config.GUILD_ID)
        #     self.tree.copy_global_to(guild=guild)
        #     synced = await self.tree.sync(guild=guild)
        # (sync theo guild cụ thể luôn gần như tức thời, không có độ trễ ~1 tiếng của
        # sync global).
        try:
            synced = await self.tree.sync()
            print(f"🔄 Đã tự động đồng bộ {len(synced)} lệnh Slash (global).")
        except Exception as e:
            print(f"⚠️ Tự động đồng bộ lệnh Slash thất bại: {e}")

        # Autosave định kỳ (mỗi 60s) — hạn chế mất dữ liệu nếu bot bị kill
        # đột ngột thay vì tắt "sạch" qua Ctrl+C / lệnh dừng bình thường.
        autosave_loop.start(self)
        synced_compiler._sync_restricted_cog_set(synced_compiler.SYNCED_RESTRICTED_KEYS)
        if not hot_reload_synced_data_loop.is_running():
            hot_reload_synced_data_loop.start(self)

        # 💀 Đồng bộ role "Đã Chết" (config.DEAD_ROLE_ID) theo Sinh Mệnh Tuần — xem
        # docstring hardcore_dead_role_sync_loop() bên dưới. Tự bỏ qua nếu chưa cấu hình
        # DEAD_ROLE_ID trong .env, KHÔNG cần if/else riêng ở đây.
        hardcore_dead_role_sync_loop.start(self)

        # 🍗💧 Đói/Khát chạm đáy -> tự trừ dần Sinh Mệnh Tuần — xem docstring
        # starvation_hardcore_loop() bên dưới. Tính theo giờ THẬT trôi qua (giống
        # core/hunger.py), nên khoảng nghỉ 5 phút/lần ở đây chỉ là tần suất KIỂM TRA,
        # không phải tần suất trừ thật — trễ bao lâu cũng tự bù đúng khi tick lại.
        starvation_hardcore_loop.start(self)

        # ⏱️ "Đồng Hồ Im Lặng" Đợt Tràn Ô Nhiễm — quét mỗi 15s, ping/ép AI ra đòn hộ khi
        # cả đội im lặng quá 60/120s trong 1 phiên `/apoc_engage` — xem docstring đầy đủ
        # ở core/apoc_idle.py.
        apoc_idle_watch_loop.start(self)

        # 📢 QUÉT BÙ — báo những lượt "cạn Sinh Mệnh Tuần" đã XẢY RA THẬT TRƯỚC KHI
        # announce_hardcore_death() tồn tại (hoặc trước khi 1 đường gây chết cụ thể
        # được vá để gọi tới nó), nên CHƯA từng có thông báo nào được gửi — xem
        # docstring core/hardcore_roles.py::backfill_hardcore_death_announcements().
        # Chạy đúng 1 LẦN lúc khởi động, KHÔNG phải task loop lặp lại — self.wait_
        # until_ready() bên trong đảm bảo cache guild/channel đã sẵn sàng trước khi
        # gọi bot.get_channel()/fetch_user(), tránh chạy hụt ngay lúc setup_hook()
        # còn đang trong quá trình đăng nhập.
        self.loop.create_task(self._run_hardcore_death_backfill())

    async def _run_hardcore_death_backfill(self):
        await self.wait_until_ready()
        try:
            announced = await backfill_hardcore_death_announcements(self)
        except Exception as e:
            print(f"⚠️ Quét bù thông báo Cạn Sinh Mệnh Tuần thất bại: {e}")
            return
        if announced:
            print(f"📢 Đã báo bù {announced} người đang Cạn Sinh Mệnh Tuần (chưa từng được thông báo trước đó).")

    async def close(self):
        # Lưu lần cuối trước khi bot tắt hẳn (Ctrl+C, restart có kiểm soát...).
        save_state(self)
        flush_state(self)   # nếu lần lưu đang bị throttle hẹn giờ thì ghi ngay, không chờ
        backup_cog = self.get_cog("BackupCog")
        if backup_cog is not None:
            await backup_cog.final_copy()
        await super().close()


@tasks.loop(seconds=60)
async def autosave_loop(bot: "LimbusBot"):
    save_state(bot)


@tasks.loop(seconds=3)
async def hot_reload_synced_data_loop(bot: "LimbusBot"):
    """Tự động hot-compile và nạp lại data/synced/* vào RAM khi LimbusManager vừa cập nhật."""
    try:
        changed = synced_compiler.reload_if_changed()
        if changed and changed.get("applied"):
            print(
                f"🔄 [Hot-Sync] Đã tự động cập nhật & biên dịch dữ liệu mới vào Bot "
                f"(IDs={changed.get('identities', 0)}, Equip={changed.get('equipment', 0)}, "
                f"Banners={changed.get('banners', 0)}, Quests={changed.get('quests', 0)})"
            )
    except Exception as e:
        print(f"⚠️ [Hot-Sync] Lỗi tự nạp dữ liệu mới: {e}")


@tasks.loop(seconds=90)
async def hardcore_dead_role_sync_loop(bot: "LimbusBot"):
    """Đồng bộ role "Đã Chết" (config.DEAD_ROLE_ID, Admin tự tạo & điền ID vào .env —
    xem ghi chú ở config.py) theo ĐÚNG trạng thái is_hardcore_hp_locked() (Sinh Mệnh
    Tuần = 0) HIỆN TẠI của từng người ĐÃ có state Hardcore (bot.player_weekly_dungeon)
    — KHÔNG quét toàn bộ member server, để không tự tạo state Hardcore rỗng oan cho
    người chưa từng đụng tới Dungeon/Hardcore Mode. Logic gán/tước/trả role thật sự nằm
    ở core/hardcore_roles.py::sync_dead_role_for_member() — dùng CHUNG với các lệnh Admin
    sửa HP trực tiếp trong cogs/dungeon.py (chúng gọi hàm đó NGAY LẬP TỨC sau khi sửa
    xong, không cần đợi loop này).

    Vòng lặp NÀY tồn tại như LƯỚI AN TOÀN cho những trường hợp KHÔNG tiện gọi
    sync_dead_role_for_member() ngay tại chỗ (chết trong Dungeon/World Corrosion Battle,
    hoặc reset HP đầy khi sang tuần ISO mới — không có 1 "sự kiện" cụ thể nào để hook
    vào) — quét lại toàn bộ định kỳ mỗi 90s để bắt hết các trường hợp đó, và cũng tự
    "backfill" cho người ĐÃ cạn từ TRƯỚC khi tính năng này ra mắt ngay ở chu kỳ đầu
    tiên sau khi bot khởi động lại.

    ⚠️ KHÔNG còn early-return theo `config.DEAD_ROLE_ID` toàn cục nữa (bản cập nhật
    "Cấu Hình Riêng Theo Server", xem core/guild_config.py) — mỗi server giờ có thể có
    role Đã Chết RIÊNG (qua `/server_setup_roles`) dù `.env` chưa cấu hình gì; việc
    kiểm tra "server này có role chưa" đã chuyển hẳn vào bên trong
    sync_dead_role_for_member() (tự no-op an toàn nếu server đó vẫn chưa có role nào)."""
    for guild in bot.guilds:
        for uid in list(bot.player_weekly_dungeon.keys()):
            member = guild.get_member(uid)
            if member is None:
                continue  # Không còn (hoặc chưa từng) ở server này -> bỏ qua.
            await sync_dead_role_for_member(bot, member)


@tasks.loop(seconds=300)
async def starvation_hardcore_loop(bot: "LimbusBot"):
    """Quét mỗi 5 phút toàn bộ người CHƠI ĐÃ TỪNG có state Đói/Khát
    (bot.player_hunger_thirst, xem core/hunger.py) — với MỖI người, đọc lại
    (hunger, thirst) MỚI NHẤT qua hunger.get_state() (hàm đó tự trừ hao theo giờ thật
    trước khi trả về, xem core/hunger.py::_apply_decay()) rồi truyền thẳng vào
    core.economy.tick_starvation_penalty() để tự tính + trừ Sinh Mệnh Tuần NẾU đang
    chạm đáy đủ lâu (xem docstring khối hằng số STARVATION_* ở core/economy.py).

    ⚠️ Loop này CHỈ lo phần TRỪ Sinh Mệnh Tuần — việc gán/tước role "Đã Chết"
    (config.DEAD_ROLE_ID) khi Sinh Mệnh Tuần chạm 0 vì lý do này vẫn do
    hardcore_dead_role_sync_loop() (đã có sẵn, quét mỗi 90s) tự bắt được ở chu kỳ kế
    tiếp — KHÔNG cần gọi sync_dead_role_for_member() lặp lại ở đây, tránh trùng lặp
    logic tìm `guild.get_member()` cho từng người.

    📢 TỪ BẢN CẬP NHẬT NÀY: có gọi thêm announce_hardcore_death() (core/hardcore_roles.py)
    NGAY tại đây khi phát hiện 1 người VỪA cạn 0 vì lý do này — KHÁC với role Đã Chết ở
    trên (chờ loop 90s), vì thông báo "chết vì lý do gì" cần bắn NGAY lúc xảy ra, không
    nên đợi. Dùng `bot.get_user(uid)` (KHÔNG cần `guild.get_member()`) vì hàm thông báo
    chỉ cần mention + tên hiển thị, không cần biết `uid` thuộc guild nào."""
    for uid in list(getattr(bot, "player_hunger_thirst", {}).keys()):
        hunger_value, thirst_value = hunger_core.get_state(bot, uid)
        hp_before = get_hardcore_hp(bot, uid)
        tick_starvation_penalty(bot, uid, hunger_value, thirst_value)
        hp_after = get_hardcore_hp(bot, uid)
        if hp_after <= 0 < hp_before:
            chronicle_core.record_death_cause(bot, uid, "starvation")   # 📜 ghi cả khi không tra được user
            user = bot.get_user(uid)
            if user is not None:
                await announce_hardcore_death(
                    bot, user,
                    "Cạn Sinh Mệnh Tuần vì Đói/Khát chạm đáy quá lâu (Starvation).",
                    hp_before, hp_after, cause="starvation",
                )


@tasks.loop(seconds=15)
async def apoc_idle_watch_loop(bot: "LimbusBot"):
    """Vòng lặp nền cho core/apoc_idle.py — quét mỗi 15s (đủ nhanh để các mốc 60s/120s
    không bị trễ đáng kể, đủ thưa để không tốn tài nguyên/spam gọi Discord API). Toàn bộ
    logic thật nằm ở core/apoc_idle.py, tự bắt lỗi nội bộ cho từng kênh nên loop này
    không cần try/except riêng. 2 hàm dưới đây xử lý 2 giai đoạn ĐỘC LẬP (xem docstring
    đầu core/apoc_idle.py):
        - tick_apoc_waiting_pools()   -> quái ĐANG CHỜ (bot.apoc_active_mobs), CHƯA ai
          `/apoc_engage` — hết giờ chờ thì tự chọn 1 nạn nhân ngẫu nhiên, tự engage hộ.
        - tick_apoc_idle_encounters() -> quái ĐÃ engage (bot.active_dungeons) — cả đội
          im lặng quá lâu thì ping rồi ép AI ra đòn hộ."""
    await tick_apoc_waiting_pools(bot)
    await tick_apoc_idle_encounters(bot)


bot = LimbusBot()


# ==========================================
# HARDCORE MODE — KHOÁ LỆNH TOÀN CỤC KHI CẠN SINH MỆNH TUẦN
# ==========================================
# Xem core/economy.py (khối hằng số HARDCORE_*) để biết bối cảnh đầy đủ: mỗi
# người chơi có 1 lượng "Sinh Mệnh Tuần" cố định, bị trừ mỗi khi Id của họ tử
# trận trong Dungeon (xem cogs/combat.py). Cạn về 0 -> global check này chặn
# HẦU HẾT lệnh của bot cho người chơi đó, cả lệnh `!` lẫn Slash (bot.check() áp
# dụng cho toàn bộ pipeline commands.Command, kể cả hybrid command gọi qua
# app_commands) — chỉ còn dùng được vài lệnh xem trạng thái/thoát trận nằm
# trong HARDCORE_EXEMPT_COMMANDS bên dưới, cho tới khi sang tuần ISO mới.
HARDCORE_EXEMPT_COMMANDS = {
    "med_status",      # xem Sinh Mệnh Tuần còn lại (thay cho /hardcore_hp đã bị xoá)
    "quit",             # vẫn phải thoát được trận đang dở nếu lỡ chết giữa chừng
    "surrender",       # tương tự, thoát trận PvP đang dở
    "help",
    "guide_dungeon",
    "start",
    "balance",         # xem ví, KHÔNG cho roll/tiêu (roll gacha vẫn bị chặn vì khác tên lệnh)
    # 🍗💧 (ĐÃ THÊM) 2 lệnh XEM (không phải hành động) của cogs/tavern.py — giống lý do
    # "balance" ở trên: người chơi LUÔN cần tự xem được thanh Đói/Khát hiện tại của
    # chính mình và Túi Đồ đang có món gì để biết còn dùng được `/dung` hay không, kể cả
    # đang bị khoá (Ăn Mòn/cạn Sinh Mệnh Tuần) — càng lúc bị khoá càng CẦN xem để biết
    # cách tự cứu mình, không lý gì lại giấu thông tin sinh tồn cơ bản này.
    "hunger_thirst",
    "tui_do_an",
    "corrosion_status",  # xem tiến độ KPI lây nhiễm hôm nay + giáp (cogs/apocalypse.py)
    "corrosion_mode",    # đổi/xem Chế Độ AI-Roleplay — luôn dùng được kể cả đang khoá
                          # (cogs/apocalypse.py), giống lý do corrosion_status ở trên.
    # 🏢 (BỔ SUNG) cogs/lcorp.py — lệnh CHỈ XEM (không thao tác gì), giống corrosion_status/
    # balance ở trên: người đang bị khoá càng cần xem được Cấp Bậc/hồ sơ của chính mình
    # hoặc đang quản thúc để biết đường xử lý, không lý gì giấu luôn thông tin xem.
    "lcorp_rank", "lcorp_list", "lcorp_info",
    # 🩺 (BỔ SUNG) cogs/injury_clinic.py — `!injuries` CHỈ XEM (không sửa state), cùng lý do
    # hunger_thirst/med_status ở trên: người bị khoá (Ăn Mòn/khoá khác) mà đang chảy máu
    # càng CẦN xem được thương tổn + thủ thuật cần dùng để tự cứu mình.
    "injuries",
}

# ☣️ Miễn trừ RIÊNG cho lý do khoá "Chế Độ Ăn Mòn" (is_corrosion_locked) — KHÔNG áp
# dụng nếu người chơi ĐỒNG THỜI cũng đang is_hardcore_hp_locked (cạn Sinh Mệnh Tuần vẫn
# khoá TUYỆT ĐỐI, xem core/economy.py). Cho phép Tín Đồ/Bạch Tư Tế đang Ăn Mòn tự dùng
# lệnh combat để tấn công/phòng thủ trong trận World PvP (cogs/apocalypse.py), tự đi
# Final Selection/Dungeon để cày tiến độ, VÀ (từ bản sửa mới nhất) tự ăn/uống đồ có sẵn
# trong Túi Đồ qua "dung" — thay vì đứng im hoàn toàn chờ AI/Admin làm hộ.
# ⚠️ Tên biến giữ "COMBAT" vì lý do lịch sử dù giờ bao gồm cả lệnh phi-combat
# (fixer/dungeon/dung) — không đổi tên để tránh phải sửa lại chỗ tham chiếu bên dưới.
CORROSION_COMBAT_EXEMPT_COMMANDS = {
    "attack", "block", "evade", "skill", "ego", "awaken", "focus", "clash", "result",
    # ☣️ (ĐÃ THÊM) "fixer_trial_start"/"fixer_trial_claim"/"dungeon" — KHÔNG có 1 hệ
    # "Final Selection" riêng cho thực thể Ăn Mòn (xem cogs/apocalypse.py::
    # _sync_corrosion_tier_roles() docstring): họ vẫn phải tự đi Final Selection Fixer
    # GỐC như bình thường để nâng Cấp/Nhãn Quản Thúc. Nhưng TRƯỚC bản sửa này, cả 3 lệnh
    # trên KHÔNG nằm trong danh sách miễn trừ nào -> 1 Tín Đồ đang bị khoá Ăn Mòn (chưa
    # đủ KPI ngày) không tự bắt đầu/chốt Trial hay vào Dungeon để cày tiến độ được, chỉ
    # làm được trong đúng cửa sổ mở khoá 7 ngày (is_unlocked_by_kpi) — mâu thuẫn với chủ
    # ý "không có Final Selection riêng, vẫn đi qua Final Selection gốc" ở trên. Thêm 3
    # lệnh này vào đây để họ LUÔN tự đi Trial/Dungeon được dù đang bị khoá Ăn Mòn (cùng
    # điều kiện với các lệnh combat khác: chỉ áp dụng khi is_corrosion_locked VÀ KHÔNG
    # đồng thời is_hardcore_hp_locked — cạn Sinh Mệnh Tuần vẫn khoá TUYỆT ĐỐI như cũ).
    "fixer_trial_start", "fixer_trial_claim", "dungeon",
    # 🍗💧 (ĐÃ THÊM) "dung" (cogs/tavern.py) — TỰ dùng món ăn/uống ĐÃ CÓ SẴN trong Túi
    # Đồ (do Chủ Quán `!give` từ trước) để hồi Đói/Khát. Đang bị khoá Ăn Mòn mà KHÔNG
    # cho tự `!dung` thì người chơi kẹt hoàn toàn — dù đã có sẵn đồ ăn trong túi vẫn
    # không tự ăn được, chỉ còn cách nhờ Admin `!hunger_add` thủ công.
    "dung",
}

# 🧑‍💼 (SỬA LỖI) Lệnh NHÂN SỰ/PHỤC VỤ — người GỌI lệnh làm việc THAY MẶT hệ thống CHO
# MỘT NGƯỜI KHÁC (Chủ Quán tặng đồ, Bác Sĩ điều trị, Owner L Corp quản lý nhân sự...),
# KHÔNG PHẢI hành động tự phục vụ bản thân. Comment cũ ở CORROSION_COMBAT_EXEMPT_COMMANDS
# từng giả định "người gọi !give/!treat luôn không bị khoá" — SAI: chính Chủ Quán/Bác Sĩ/
# Owner L Corp cũng có thể đang bị khoá Ăn Mòn hoặc cạn Sinh Mệnh Tuần như bất kỳ ai khác,
# lúc đó global_hardcore_lock chặn NGAY ctx.author của họ trước khi lệnh kịp chạy — không
# chỉ họ bị kẹt, mà TOÀN BỘ khách/bệnh nhân/nhân viên phụ thuộc lệnh đó cũng bị vạ lây.
# An toàn để miễn trừ ở ĐÂY vì mỗi lệnh này đã tự kiểm tra role/quyền bên trong thân hàm
# (VD give() kiểm tra _can_manage_shop, lcorp_promote/lcorp_fire kiểm tra _check_permission)
# — người KHÔNG đủ quyền gọi vẫn bị chặn bởi check nội bộ đó, chỉ đổi từ thông báo "đang bị
# khoá" sang thông báo "không đủ quyền", không mở khoá thật cho ai không nên được dùng.
STAFF_ACTION_EXEMPT_COMMANDS = {
    "give",              # [Chủ Quán] cogs/tavern.py — tặng đồ ăn/uống cho khách.
    "treat",             # [Bác Sĩ] cogs/clinic.py — điều trị Sinh Mệnh Tuần cho bệnh nhân.
    "treat_injury",      # [Bác Sĩ/Y Tá] cogs/injury_clinic.py — chữa dứt điểm thương tổn DOT (đã tự
                         # kiểm tra role Bác Sĩ/Y Tá bên trong thân hàm, cùng lý do "treat").
    "lcorp_promote",     # [Owner L Corp] cogs/lcorp_hr.py — tuyển/thăng Cấp nhân viên.
    "lcorp_fire",        # [Owner L Corp] cogs/lcorp_hr.py — đuổi nhân viên.
    "lcorp_resync_tiers",  # [Owner L Corp] cogs/lcorp_hr.py — đồng bộ lại Cấp hồ sơ.
    # 🏢 (BỔ SUNG) cogs/lcorp.py — công việc quản thúc NGÀY THƯỜNG của Nhân Viên L Corp,
    # thao tác lên 1 hồ sơ Dị Thường (ảnh hưởng cả hệ thống Enke/Breach chung, không chỉ
    # riêng người gọi) — y hệt lý do give/treat: 1 Nhân Viên đang bị khoá Ăn Mòn/Hardcore
    # KHÔNG NÊN kéo theo cả hồ sơ họ đang quản thúc bị bỏ bê (Enke ngưng thu, Breach
    # không ai đàn áp/tái quản thúc...), vạ lây tới người khác qua hệ thống chung.
    "lcorp_assign",      # Nhận việc quản thúc 1 Dị Thường vào 1 trong 4 nhóm Công Việc.
    "lcorp_unassign",    # Rút khỏi công việc quản thúc.
    "lcorp_collect",     # Thu hoạch Enkephalin đang chờ.
    "lcorp_suppress",    # Chủ động roll đàn áp để hồi Ổn Định sớm.
    "lcorp_recapture",   # Tái quản thúc 1 Dị Thường đang Breach.
    "lcorp_engage",      # Phản công tại kênh đang bị Dị Thường tràn vào.
}

# 🛠️ Miễn trừ RIÊNG cho lệnh Admin dùng để TEST/KHÔI PHỤC Ăn Mòn hoặc Tận Thế. Không có
# danh sách này thì Admin tự ép CHÍNH MÌNH vào Chế Độ Ăn Mòn để test (VD
# `/corrosion_admin_test` trên Bạch Tư Tế, không có KPI nào để tự mở khoá) sẽ bị
# global_hardcore_lock khoá luôn CHÍNH lệnh `/corrosion_admin_restore` cần dùng để thoát
# ra -> kẹt cứng, không lệnh nào gỡ được trừ sửa tay save_state.json + restart bot. Chỉ
# bỏ qua khoá khi ctx.author THỰC SỰ có quyền Administrator (khớp đúng
# @commands.has_permissions(administrator=True) đã gắn sẵn trên từng lệnh này ở
# cogs/apocalypse.py) — người chơi thường gọi các lệnh này vẫn bị Discord chặn ngay từ
# decorator has_permissions, không liên quan gì tới check này.
ADMIN_TEST_EXEMPT_COMMANDS = {
    "corrosion_admin_test", "corrosion_admin_restore", "corrosion_admin_simulate_kill",
    "corrosion_admin_mass_escape", "corrosion_kill",
    "apoc_admin_test", "apoc_admin_restore", "apoc_start", "apoc_stop", "apoc_reset",
    "apoc_spawn_now", "apoc_set_channel", "apoc_quest_reduce", "test_sessions_status",
    # 💀 (ĐÃ THÊM) Lệnh Admin quản lý Sinh Mệnh Tuần (Hardcore HP) — TRƯỚC bản sửa này
    # KHÔNG nằm trong bất kỳ danh sách miễn trừ nào, nên nếu CHÍNH tài khoản Admin lỡ
    # cạn Sinh Mệnh Tuần (VD tự test bằng /hardcore_hp_shoot lên chính mình), global
    # check khoá CẢ /hardcore_hp_revive — tức KHÔNG CÒN LỆNH NÀO tự gỡ khoá được cho
    # chính họ nữa (phải sửa tay save_state.json + restart bot). Thêm vào đây để Admin
    # luôn tự cứu được chính mình (hoặc người khác) bất kể đang bị khoá gì.
    "hardcore_hp_add", "hardcore_hp_remove", "hardcore_hp_bandage",
    "hardcore_hp_revive", "hardcore_hp_shoot",
    # 🏢 (BỔ SUNG) cogs/lcorp.py — 3 lệnh đánh dấu [ADMIN] trong description, tự gác bằng
    # quyền Discord Administrator y hệt các lệnh corrosion_admin_*/apoc_admin_* ở trên,
    # nên cùng lý do: Admin lỡ tự khoá chính mình vẫn phải luôn gỡ/cấu hình được.
    "lcorp_add_spread_channel", "lcorp_remove_spread_channel", "lcorp_admin_breach",
}


@bot.check
async def global_hardcore_lock(ctx: commands.Context) -> bool:
    if ctx.command is None:
        return True

    # ⛔ Chặn người chơi đang bị !lban khỏi toàn bộ lệnh Limbus Bot (Owner luôn miễn trừ).
    if not await ctx.bot.is_owner(ctx.author):
        try:
            from cogs.moderation import is_limbus_banned, get_limbus_ban, EXEMPT_COMMANDS
            if ctx.command.qualified_name not in EXEMPT_COMMANDS and is_limbus_banned(ctx.author.id):
                ban_info = get_limbus_ban(ctx.author.id) or {}
                reason = ban_info.get("reason") or "Vi phạm quy định hệ thống Limbus"
                msg = f"⛔ Bạn đang bị cấm sử dụng hệ thống **Limbus Bot**. Lý do: {reason}"
                if ctx.interaction is not None:
                    await ctx.send(msg, ephemeral=True)
                else:
                    await ctx.send(msg, delete_after=15)
                return False
        except Exception:
            pass

    if ctx.command.qualified_name in HARDCORE_EXEMPT_COMMANDS:
        return True

    # 🧑‍💼 Lệnh nhân sự/phục vụ (give/treat/lcorp_promote...) — miễn trừ TUYỆT ĐỐI
    # (giống HARDCORE_EXEMPT_COMMANDS ở trên) khỏi CẢ khoá Ăn Mòn LẪN khoá Sinh Mệnh
    # Tuần của chính người GỌI, vì đây là hành động họ làm CHO người khác — xem giải
    # thích đầy đủ ở docstring STAFF_ACTION_EXEMPT_COMMANDS.
    if ctx.command.qualified_name in STAFF_ACTION_EXEMPT_COMMANDS:
        return True

    # 👑 Bot Owner LUÔN được miễn trừ TUYỆT ĐỐI khỏi mọi khoá (Hardcore HP lẫn Ăn Mòn).
    # Owner-only dev command (`!sync`, `!reloadcore`, `!reload`, `!save`...) đã tự gác
    # bằng @commands.is_owner() riêng rồi -> không cần liệt kê tên từng lệnh ở đây, chỉ
    # cần bypass thẳng 1 lần cho is_owner(). KHÔNG có dòng này, Owner tự cạn Sinh Mệnh
    # Tuần (hoặc bị Ăn Mòn) sẽ tự khoá CHÍNH MÌNH khỏi mọi công cụ gỡ lỗi/khôi phục của
    # chính bot (`!reloadcore`, `!sync`...) — kẹt cứng, không lệnh nào gỡ được trừ sửa
    # tay save_state.json + restart bot.
    if await ctx.bot.is_owner(ctx.author):
        return True

    if (
        ctx.command.qualified_name in ADMIN_TEST_EXEMPT_COMMANDS
        and isinstance(ctx.author, discord.Member)
        and ctx.author.guild_permissions.administrator
    ):
        return True

    # Đang khoá vì Ăn Mòn (KHÔNG đồng thời cạn Sinh Mệnh Tuần) -> lệnh combat vẫn dùng
    # được để tự vệ/tấn công trong trận World PvP đang diễn ra.
    if (
        ctx.command.qualified_name in CORROSION_COMBAT_EXEMPT_COMMANDS
        and is_corrosion_locked(bot, ctx.author.id)
        and not is_hardcore_hp_locked(bot, ctx.author.id)
    ):
        return True

    if is_hardcore_locked(bot, ctx.author.id):
        hp_locked = is_hardcore_hp_locked(bot, ctx.author.id)
        if hp_locked and ctx.guild is not None:
            # 🔌 Server đã tắt khoá lệnh khi cạn Sinh Mệnh Tuần (`!dead_lock off`, xem
            # cogs/server_setup.py) -> bỏ qua riêng khoá này ở server đó. Nếu người này ĐỒNG
            # THỜI bị khoá Ăn Mòn thì vẫn rơi xuống nhánh Ăn Mòn bên dưới như bình thường.
            from core import guild_config as gcfg
            if gcfg.is_death_lock_disabled(bot, ctx.guild.id):
                hp_locked = False
                if not is_corrosion_locked(bot, ctx.author.id):
                    return True
        if hp_locked:
            # 💀 EMBED TỬ VONG (cogs/vitals_warning.py::build_death_embed) — lời + ảnh xoay
            # vòng riêng ("hp_dead" trong data/vitals_warnings.py). Slash: ephemeral chỉ mình
            # họ thấy; prefix không có ephemeral nên tự xoá sau 30s cho gọn kênh. Lỗi bất
            # kỳ (cog chưa nạp, thiếu quyền gửi embed...) -> rơi về tin nhắn chữ cũ bên dưới.
            try:
                from cogs.vitals_warning import build_death_embed
                death_embed = build_death_embed(ctx.author, bot=bot)
                if ctx.interaction is not None:
                    await ctx.send(embed=death_embed, ephemeral=True)
                else:
                    await ctx.send(embed=death_embed, delete_after=30)
                return False
            except Exception:
                pass
            message = (
                "☠️ Bạn đã cạn **Sinh Mệnh Tuần** (Hardcore HP) vì tử trận quá nhiều lần trong Dungeon "
                "tuần này! Hầu hết lệnh của bot bị khoá cho tới khi sang tuần ISO mới (Thứ 2). Dùng "
                "`/hardcore_hp` để xem chi tiết."
            )
        else:
            message = (
                "☣️ Bạn đang trong **Chế Độ Ăn Mòn** và chưa lây nhiễm đủ KPI hôm nay! Hầu hết lệnh của "
                "bot bị khoá cho tới khi lây nhiễm đủ để mở khoá **7 ngày** (lệnh combat như `/attack`, "
                "`/skill`, `/block`... vẫn dùng được để tự vệ trong trận World PvP). Dùng "
                "`/corrosion_status` để xem tiến độ."
            )
        await ctx.send(message, ephemeral=True)
        return False
    return True


# ==========================================
# XỬ LÝ LỖI TOÀN CỤC — tránh spam traceback cho những lỗi KHÔNG do code gây ra
# ==========================================
def _unwrap_error(error: Exception) -> Exception:
    """Bóc lớp vỏ CommandInvokeError/HybridCommandError để lấy lỗi GỐC thật sự —
    discord.py bọc mọi exception ném ra trong lúc thực thi lệnh vào 1 trong 2 lớp này,
    nên phải bóc ra mới so sánh isinstance() đúng loại (VD discord.NotFound) được."""
    while hasattr(error, "original") and error.original is not None:
        error = error.original
    return error


@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
    real_error = _unwrap_error(error)

    # 🕒 "Unknown interaction" (404, code 10062) — KHÔNG phải lỗi trong code lệnh, mà là
    # token của interaction đã HẾT HẠN (quá 3 giây) TRƯỚC khi bot kịp gửi phản hồi đầu
    # tiên, thường do: (1) có 2 tiến trình bot cùng chạy 1 lúc (VD chưa kill process cũ
    # trước khi chạy lại `python main.py`) và cả 2 cùng nhận 1 interaction, hoặc (2)
    # nghẽn mạng/độ trễ tới Discord ngay lúc đó. KHÔNG có cách nào gửi lại phản hồi qua
    # đúng interaction đó nữa (token đã chết) -> chỉ log gọn 1 dòng thay vì in cả
    # traceback dài, để không làm loãng log thật sự cần chú ý.
    if isinstance(real_error, discord.NotFound) and real_error.code == 10062:
        print(
            f"⚠️ [Unknown interaction] Lệnh '{ctx.command}' bị Discord huỷ token trước khi "
            f"kịp phản hồi (khả năng cao: đang chạy 2 tiến trình bot cùng lúc, hoặc mạng "
            f"chập chờn lúc đó) — người dùng {ctx.author} sẽ không nhận được phản hồi."
        )
        return

    # 🔒 CheckFailure (VD global_hardcore_lock, hoặc global check của
    # cogs/lcorp_captive.py::LCorpCaptiveCog._global_lock_check) — các check này ĐÃ TỰ
    # gửi thông báo rõ ràng cho người chơi ngay trong lúc check chạy (trả về False sau
    # khi ctx.send()/tạo task gửi tin nhắn), nên KHÔNG phải lỗi code cần chú ý — chỉ log
    # gọn 1 dòng thay vì in cả traceback dài, tránh làm loãng log thật sự cần quan tâm.
    if isinstance(real_error, commands.CheckFailure):
        print(f"🔒 [CheckFailure] Lệnh '{ctx.command}' bị chặn bởi 1 check cho {ctx.author} (đã tự thông báo).")
        return

    # ⌨️ UserInputError (MemberNotFound, ChannelNotFound, RoleNotFound, BadArgument,
    # MissingRequiredArgument...) — KHÔNG phải bug code, chỉ là người dùng gõ sai/thiếu
    # tham số (VD gõ tên không khớp ai trong server, tag nhầm kênh, thiếu số nguyên...).
    # ⚠️ Đây LÀ nhánh "lưới an toàn CHUNG" — nếu 1 Cog đã tự có `@lệnh.error` riêng bắt
    # đúng loại lỗi này (VD cogs/id_give.py, cogs/lcorp_hr.py, cogs/mana_admin.py,
    # cogs/id_lookup.py, cogs/duel_channels.py, cogs/server_setup.py...) thì handler
    # riêng đó chạy TRƯỚC và đã tự gửi thông báo + return, on_command_error toàn cục
    # này KHÔNG được gọi tới nữa (discord.py chỉ gọi global handler nếu Cog không tự xử
    # lý xong). Nhánh này chỉ bắt phần CÒN SÓT — Cog nào lỡ QUÊN viết `.error` riêng (VD
    # cogs/lcorp_employee.py, cogs/lcorp_captive.py...) — tránh lặp traceback rác + người
    # chơi không nhận được phản hồi gì, giống ca lỗi MemberNotFound đã gặp.
    if isinstance(real_error, commands.UserInputError):
        print(f"⌨️ [UserInputError] Lệnh '{ctx.command}' — {ctx.author} nhập sai/thiếu tham số: {real_error}")
        try:
            await ctx.send(f"❌ Sai cú pháp hoặc không tìm thấy đối tượng: `{real_error}`", ephemeral=True)
        except discord.HTTPException:
            pass
        return

    # Lỗi khác -> để discord.py in traceback đầy đủ như hành vi mặc định, không nuốt mất.
    raise error


# Danh sách toàn bộ cog hiện có — dùng cho !reload all.
# ⚠️ "guild_hall" ở đây là tên COG (cogs/guild_hall.py, dùng cho !reload/!reloadcore
# qua f"cogs.{ext}") — KHÁC với "core.guild_hall" trong CORE_MODULES bên dưới (module
# logic thuần core/guild_hall.py). 2 file trùng tên nhưng khác package, không xung đột
# vì luôn được gọi qua đúng tiền tố "cogs." hoặc "core." tương ứng.
ALL_EXTENSIONS = ("identity", "combat", "economy", "help", "dungeon", "guide", "guide_dungeon", "start", "maid_in_the_dark", "music", "apocalypse", "lcorp", "lcorp_hr", "lcorp_captive", "lcorp_employee", "lcorp_work_actions", "tavern", "clinic", "heal_all", "id_give", "lcorp_ego_gift", "soul_book", "personal_skills", "shadow_duel", "id_lookup", "guild_hall", "guild_npcs", "vitals_warning", "prompt_control", "sword_autotrain", "magic_autotrain", "sword_path_god_cmds", "weather", "showcase")

# Toàn bộ module core/data KHÔNG PHẢI Cog (không nằm trong ALL_EXTENSIONS ở trên) mà
# các Cog có import trực tiếp -> dùng cho `!reloadcore all`. Thêm module mới vào đây
# khi bạn tạo thêm file trong core/ hoặc data/ mà muốn hot-reload được.
# THỨ TỰ CÓ Ý NGHĨA: module nào bị import bởi module khác (VD core.models bị
# core.battle/data.identities import) phải đứng TRƯỚC trong danh sách, để lúc nó được
# reload xong thì module phụ thuộc phía sau reload lại cũng lấy đúng bản mới nhất.
# ⚠️ (Đã sửa 2026-07-18) Thứ tự CŨ đặt "core.models" TRƯỚC "data.egos" — nhưng
# core/models.py lại làm `from data.egos import EGO_DB`, tức data.egos là DEPENDENCY
# của core.models, phải đứng TRƯỚC nó chứ không phải sau. Reload theo thứ tự cũ khiến
# core.models re-bind EGO_DB vào bản data.egos CŨ (chưa kịp reload), nên mọi sửa đổi
# trong data/egos.py (VD thêm skill_images mới) im lặng KHÔNG có tác dụng cho tới lần
# `!reloadcore all` KẾ TIẾP (luôn trễ đúng 1 nhịp) — restart bot hẳn thì không dính lỗi
# này vì Python tự import theo đúng thứ tự phụ thuộc lúc khởi động. Cùng lỗi y hệt xảy
# ra với "core.economy" (import core.gacha) từng bị đặt TRƯỚC "core.gacha". Đã sắp lại
# đúng thứ tự phụ thuộc bên dưới — khi thêm module mới, luôn đặt module bị import
# (dependency) TRƯỚC module import nó (dependent).
CORE_MODULES = (
    "data.assets",
    "data.maid_assets",
    # data.shops (Thanh Đói/Khát + Hệ Quán, cogs/tavern.py) là pure data, KHÔNG phụ
    # thuộc module core/data nào khác -> đặt sớm, tương tự data.assets/data.maid_assets.
    "data.shops",
    # data.vitals_warnings (cảnh báo/debuff thể trạng) là pure data, không phụ thuộc gì.
    "data.vitals_warnings",
    "data.egos",
    "core.models",
    "data.identities",
    "data.sinners",
    "data.gacha_banners",
    "core.gacha",
    # core.corrosion_cult PHẢI đứng TRƯỚC core.economy — từ bản cập nhật KPI Lây
    # Nhiễm/Giáp Ăn Mòn, core/economy.py::is_corrosion_locked() làm
    # "from core.corrosion_cult import is_locked_by_corrosion", tức core.corrosion_cult
    # là DEPENDENCY của core.economy (giống lỗi thứ tự core.models/data.egos đã sửa
    # trước đây — xem comment gốc phía trên CORE_MODULES).
    "core.corrosion_cult",
    "core.economy",
    # core.hunger (Thanh Đói/Khát, cogs/tavern.py) là pure Python, chỉ import "time" ->
    # không phụ thuộc gì, đặt gần core.economy cho dễ tìm (cùng nhóm "state kinh tế/nhu
    # cầu sinh tồn của người chơi").
    "core.hunger",
    # core.vitals_warning import core.economy + core.hunger + data.vitals_warnings (đều đã
    # đứng TRƯỚC ở trên) -> đặt NGAY SAU core.hunger. Các module gọi nó (core.equipment,
    # core.personal_skill_duel, core.babel_tower) import LẠI nó lúc Cog reload.
    "core.vitals_warning",
    "core.gacha_reveal",
    "core.world_event",
    "core.fixer",
    # core.corrosion_tiers CHỈ import core.fixer TRỄ (bên trong hàm, xem docstring đầu
    # file đó) để né circular import, nhưng vẫn nên đứng SAU core.fixer trong danh sách
    # này cho đúng thứ tự phụ thuộc LOGIC (dùng best_grade()/is_color_fixer() của nó).
    "core.corrosion_tiers",
    # core.lcorp_ranks chỉ phụ thuộc config (pure Python) -> đứng trước core.lcorp.
    # core.lcorp phụ thuộc core.corrosion_tiers (đã có ở trên) nên đặt sau nó.
    "core.lcorp_ranks",
    "core.lcorp",
    # core.dungeon_voice CHỈ phụ thuộc discord + data.assets (pure, không phụ thuộc
    # core nào khác) nhưng core.storage lại import NGƯỢC nó (TrackedActiveDungeons) ->
    # phải đứng TRƯỚC core.storage trong danh sách này, đúng quy ước thứ tự phụ thuộc
    # đã ghi ở đầu CORE_MODULES.
    "core.dungeon_voice",
    "core.storage",
    "core.ui_helpers",
    # 🖼️ Ảnh nối dây các Ô (Pillow, tuỳ chọn) — pure Python, không phụ thuộc module nào ở trên;
    # cogs/combat.py import nó ở top-level nên phải đứng TRƯỚC khi Cog reload.
    "core.aim_diagram",
    "core.battle",
    "core.dungeon_battle",
    "core.maid_engine",
    "core.hardcore_roles",
    # core.apoc_mobs import core.models (get_max_hp) + data.identities (IDENTITY_DB) ở
    # TOP-LEVEL -> PHẢI đứng sau cả 2 (đã có ở trên). core.apoc_idle chỉ import
    # core.apoc_mobs/core.dungeon_battle/core.storage TRỄ (bên trong hàm, tránh circular
    # import với cogs.dungeon) nên đặt SAU core.apoc_mobs cho đúng thứ tự phụ thuộc
    # logic. ⚠️ Trước bản sửa này, CẢ HAI module bị THIẾU khỏi CORE_MODULES — khiến
    # `!reloadcore all` KHÔNG BAO GIỜ reload chúng: Python vẫn giữ bản module CŨ trong
    # sys.modules dù file trên đĩa đã đổi, nên các Cog "from core.apoc_mobs import ..."
    # một hàm/biến MỚI thêm vào sẽ báo ImportError dù file đã cập nhật đúng — CHỈ restart
    # hẳn tiến trình bot (không phải `!reloadcore`/`!reload`) mới nạp lại đúng bản mới,
    # cho tới khi được thêm vào danh sách này.
    "core.apoc_mobs",
    "core.apoc_idle",
    # core.field_position (di chuyển toạ độ x/y/z, Gate) là DEPENDENCY của
    # core.guild_hall (nó "from core import field_position as fp") -> đứng TRƯỚC.
    "core.field_position",
    # ⚠️ "core.guild_hall" = module LOGIC THUẦN core/guild_hall.py (thread khu vực,
    # vị trí người chơi Hội Mạo Hiểm Giả) — KHÁC HẲN Cog "guild_hall" đã thêm ở
    # ALL_EXTENSIONS phía trên (cogs/guild_hall.py, chứa lệnh /guildhall_*). Reload
    # qua đây dùng ĐÚNG tên đầy đủ "core.guild_hall" (không lẫn với "cogs.guild_hall"),
    # và vòng lặp reload Cog ngay sau đó (dùng ALL_EXTENSIONS) sẽ tự nạp lại Cog để nó
    # "from core import guild_hall" trỏ đúng bản module core vừa reload.
    "core.guild_hall",
    # 🗡️ Con Đường Kiếm Sĩ: data.sword_path là pure data (không phụ thuộc gì) -> đứng trước
    # core.sword_path (import nó). cogs.sword_path (Embed/View của trang Kiếm Đạo trong Hồn
    # Thư) import core.sword_path + core.storage + core.equipment ở top-level nên đứng SAU
    # cả hai; nó KHÔNG phải extension nên chỉ reload được qua đây, không qua `!reload`.
    "data.sword_path",
    # Các Cấp 2~7 (pure data) import data.sword_path và import lẫn nhau theo thứ tự: s3, s4 -> s5 -> s6 -> s7.
    # core.sword_path import tất cả nên đứng SAU. Không có các dòng này thì sửa data/sword_path_stage*.py sẽ không ăn
    # khi `!reloadcore all`.
    "data.sword_path_stage2",
    "data.sword_path_stage3",
    "data.sword_path_stage4",
    "data.sword_path_stage5",
    "data.sword_path_stage6",
    "data.sword_path_stage7",
    "core.sword_path",
    # 👑 Cấp 7 (Thần Cấp): cogs.sword_path_god (Embed/View Ngai Vàng) KHÔNG phải extension, và
    # cogs.sword_path import nó ở top-level -> đứng TRƯỚC cogs.sword_path.
    "cogs.sword_path_god",
    "cogs.sword_path",
    # 🔮 Con Đường Ma Thuật: data.magic_path (pure data, import data.sword_path) -> core.magic_path (import data.magic_path
    # + data.sword_path) -> data.magic_train_story (import data.magic_path) -> cogs.magic_path (import core.magic_path,
    # KHÔNG phải extension cần lệnh, soul_book import trễ). Cần để `!reloadcore all` nạp lại khi sửa Ma Thuật.
    "data.magic_path",
    "core.magic_path",
    "data.magic_train_story",
    "cogs.magic_path",
    # 🧠 /lenh: prompt_control_ai import prompt_control_api -> api đứng TRƯỚC ai. Cả 2 chỉ
    # phụ thuộc config (đã nạp) nên không cần đứng sau module core nào khác ở trên.
    "core.prompt_control_api",
    "core.prompt_control_ai",
    # 🌦️ Hệ thời tiết: data.weather (pure data) -> core.weather (logic) -> core.weather_image (vẽ ảnh).
    "data.weather",
    "core.weather",
    "core.weather_image",
)


@bot.command(name="reload")
@commands.is_owner()
async def reload(ctx, extension: str = None):
    if extension is None:
        await ctx.send("❌ Bạn phải nhập tên module cần reload. Ví dụ: `!reload combat` hoặc `!reload all`")
        return

    if extension.lower() == "all":
        results = []
        for ext in ALL_EXTENSIONS:
            try:
                await bot.reload_extension(f"cogs.{ext}")
                results.append(f"✅ `cogs.{ext}`")
            except Exception as e:
                results.append(f"❌ `cogs.{ext}`: {e}")
        await ctx.send("🔄 Kết quả reload toàn bộ module:\n" + "\n".join(results))
        return

    try:
        await bot.reload_extension(f"cogs.{extension}")
        await ctx.send(f"🔄 Đã tải lại module: `cogs.{extension}` thành công!")
    except Exception as e:
        await ctx.send(f"❌ Không thể tải lại: {e}")


@bot.command(name="sync")
@commands.is_owner()
async def sync(ctx):
    synced = await bot.tree.sync()
    await ctx.send(f"✅ Đồng bộ {len(synced)} lệnh Slash!")


@bot.command(name="reloadcore")
@commands.is_owner()
async def reload_core(ctx, module_path: str = None):
    """Hot-reload 1 module KHÔNG PHẢI Cog (VD `core.battle`, `core.dungeon_battle`,
    `core.models`, `data.identities`...) bằng importlib.reload(), rồi TỰ ĐỘNG reload lại
    toàn bộ Cog ngay sau đó để chúng "from core.xxx import Yyy" lại đúng bản MỚI —
    dùng lệnh này thay vì tắt hẳn bot mỗi khi chỉ sửa core/*.py hoặc data/*.py.

    Cách dùng:
        `!reloadcore core.battle`        — chỉ reload đúng 1 module
        `!reloadcore all`                — reload TOÀN BỘ module trong CORE_MODULES
                                            (theo đúng thứ tự phụ thuộc đã khai báo)

    ⚠️ GIỚI HẠN QUAN TRỌNG (không có cách nào né được ngoài việc thoát/tạo lại trận):
    Trận đấu (Battle/DungeonRun) nào ĐANG DIỄN RA từ TRƯỚC lúc gọi lệnh này vẫn dùng
    class CŨ — Python không tự "vá" method mới vào 1 instance đã tạo sẵn từ class cũ.
    Chỉ trận nào bắt đầu SAU khi reload (`/fight` hoặc `/dungeon` mới) mới có code mới.
    Nếu người chơi đang dở trận và muốn thấy code mới ngay, họ phải `/surrender` hoặc
    `/quit` rồi vào trận mới."""
    if module_path is None:
        await ctx.send("❌ Nhập tên module hoặc `all`, VD: `!reloadcore core.battle` hoặc `!reloadcore all`")
        return

    targets = list(CORE_MODULES) if module_path.lower() == "all" else [module_path]

    module_results = []
    for path in targets:
        try:
            module = importlib.import_module(path)
            importlib.reload(module)
            module_results.append(f"✅ `{path}`")
        except Exception as e:
            module_results.append(f"❌ `{path}`: {e}")

    # Reload lại TOÀN BỘ Cog ngay sau đó để mọi "from core.xxx import Yyy" ở tầng Cog
    # trỏ lại đúng class/hàm vừa reload — nếu không, Cog vẫn giữ tham chiếu class CŨ
    # dù bản thân module core đã được cập nhật.
    cog_results = []
    for ext in ALL_EXTENSIONS:
        try:
            await bot.reload_extension(f"cogs.{ext}")
            cog_results.append(f"✅ `cogs.{ext}`")
        except Exception as e:
            cog_results.append(f"❌ `cogs.{ext}`: {e}")

    await ctx.send(
        "🔄 Module core/data:\n" + "\n".join(module_results) +
        "\n\n🔄 Cog:\n" + "\n".join(cog_results) +
        "\n\n⚠️ Trận đấu ĐANG DIỄN RA (nếu có) vẫn dùng code cũ — chỉ trận MỚI (`/fight`, "
        "`/dungeon`) tạo SAU lệnh này mới có hiệu lực."
    )


@bot.command(name="save")
@commands.is_owner()
async def save_now(ctx):
    """Lưu thủ công ngay lập tức (phòng khi cần chắc chắn trước khi restart/deploy)."""
    save_state(bot)
    await ctx.send("💾 Đã lưu toàn bộ dữ liệu người chơi.")


# ==========================================
# 🎵 RESUME NHẠC NỀN VOICE SAU RESTART
# ==========================================
@bot.event
async def on_ready():
    # ⚠️ (Đã gộp) Trước đây có 2 định nghĩa on_ready() riêng biệt (1 chỉ print đăng
    # nhập, 1 chỉ resume nhạc) — @bot.event chỉ gán thẳng bot.on_ready = func, nên định
    # nghĩa thứ 2 ĐÈ MẤT định nghĩa thứ 1, dòng print đăng nhập không bao giờ chạy. Gộp
    # lại thành 1 hàm duy nhất chứa cả 2 việc.
    print(f"🤖 Đăng nhập với tên {bot.user}")

    # 🎵 Bắt kịp nhạc nền Voice Channel cho các trận Dungeon/Đợt Tràn ĐÃ ĐANG DỞ DANG
    # từ TRƯỚC lúc bot restart (khôi phục qua core/storage.py::load_state() ngay trong
    # LimbusBot.__init__(), lúc đó event loop CHƯA chạy nên core/dungeon_voice.py::
    # TrackedActiveDungeons không kịp tự bắt) — xem docstring resume_all_music_sessions().
    # Chỉ chạy ĐÚNG 1 LẦN (bot._voice_music_resumed) vì on_ready() có thể bắn lại nhiều
    # lần nếu bot bị mất kết nối rồi tự reconnect, không cần resume lặp lại mỗi lần đó.
    if not getattr(bot, "_voice_music_resumed", False):
        bot._voice_music_resumed = True
        await resume_all_music_sessions(bot)
        from core import restart_reset
        await restart_reset.restore_roles(bot)
        print("🎵 Đã bắt kịp nhạc nền Voice cho các trận Dungeon/Đợt Tràn còn dở dang (nếu có).")


# ==========================================
# 👋 CHÀO SERVER MỚI — Admin server mới KHÔNG có cách nào biết `/server_setup_roles`/
# `/guide` tồn tại trừ khi tự mò Slash Command (trước bản vá này KHÔNG có on_guild_join
# nào cả — bot vào server mới là im lặng hoàn toàn). Gửi 1 embed hướng dẫn NGAY lúc bot
# vừa được add, ưu tiên `guild.system_channel` (kênh mặc định Discord tạo sẵn, thường
# dạng "#general", nếu Admin chưa xoá/đổi quyền) — fallback qua kênh ĐẦU TIÊN bot có đủ
# quyền gửi tin (send_messages + embed_links) nếu system_channel không tồn tại hoặc bot
# không có quyền gửi ở đó.
# ==========================================
@bot.event
async def on_guild_join(guild: discord.Guild):
    def _can_send(channel: discord.TextChannel) -> bool:
        perms = channel.permissions_for(guild.me)
        return perms.send_messages and perms.embed_links

    target = None
    if guild.system_channel is not None and _can_send(guild.system_channel):
        target = guild.system_channel
    else:
        for channel in guild.text_channels:
            if _can_send(channel):
                target = channel
                break

    if target is None:
        # Không tìm được kênh nào để gửi (bot thiếu quyền gửi tin/embed ở MỌI kênh) —
        # log ra console cho Owner Bot biết, KHÔNG crash gì cả. Admin server đó vẫn tự
        # gõ được `/server_setup_roles`/`/guide` nếu tự tìm ra, chỉ là không được nhắc.
        print(f"⚠️ Vừa vào server '{guild.name}' (id {guild.id}) nhưng KHÔNG tìm được "
              f"kênh nào để gửi hướng dẫn onboarding (thiếu quyền gửi tin/embed ở mọi kênh).")
        return

    embed = discord.Embed(
        title="🩸 LIMBUS SYSTEM vừa gia nhập server này!",
        description=(
            "Chào Admin! Để bot hoạt động đầy đủ (role Fixer Grade, Cấp Ăn Mòn, L Corp "
            "Rank, Giấy Thông Hành, kênh Đấu Ma Pháp...), làm theo 3 bước sau:"
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(
        name="1️⃣ Cấp quyền cho bot",
        value=(
            "Vào **Server Settings → Roles**, đảm bảo role của bot có quyền "
            "**Manage Roles**, và kéo role bot lên CAO HƠN mọi role nó sẽ tự tạo ở "
            "bước 2 (nếu không, Discord sẽ chặn bot gán/gỡ role dù đã có quyền)."
        ),
        inline=False,
    )
    embed.add_field(
        name="2️⃣ Chạy `/server_setup_roles`",
        value=(
            "Bot sẽ TỰ ĐỘNG tạo toàn bộ role cần thiết riêng cho server này — không "
            "cần biết trước danh sách role nào, không cần sửa gì thủ công."
        ),
        inline=False,
    )
    embed.add_field(
        name="3️⃣ Xem `/guide`",
        value=(
            "Cẩm nang tổng hợp toàn bộ lệnh — có mục **🛠️ Admin — Setup Server** đi "
            "sâu hơn (đăng ký kênh Đấu Ma Pháp qua `/duel_add_channel`, gán role thủ "
            "công qua `/server_role_set`...) và mục dành cho người chơi thường."
        ),
        inline=False,
    )
    embed.set_footer(text="Gõ /help_skills để tra chi tiết Skill/Coin Type từng Id.")

    try:
        await target.send(embed=embed)
    except discord.HTTPException:
        pass


# ==========================================
# SỰ KIỆN LẮNG NGHE TIN NHẮN (TỰ ĐỘNG PHẢN HỒI)
# ==========================================
@bot.event
async def on_message(message: discord.Message):
    # Bỏ qua tin nhắn từ chính bot để tránh spam loop
    if message.author.bot:
        return

    content_lower = message.content.lower()
    keywords = ["gift"]

    # Kiểm tra từ khóa
    if any(keyword in content_lower for keyword in keywords):
        await message.reply("ping <@766320077833502773> để biết thêm chi tiết...")

    # Bắt buộc phải có dòng này để bot tiếp tục xử lý các lệnh (!equip, /fight...)
    await bot.process_commands(message)


if __name__ == "__main__":
    bot.run(config.BOT_TOKEN)