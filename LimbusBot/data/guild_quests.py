"""data/guild_quests.py

Database "Nhiệm Vụ" (Quest) cho Bảng Nhiệm Vụ (📜 Bảng Nhiệm Vụ, khu Đại Sảnh Hội Mạo
Hiểm Giả) — 4 tier CỐ Ý đặt tên TRÙNG 4 mệnh giá Goll (core/goll.py: Đồng/Bạc/Vàng/Bạch
Kim), đúng ý tưởng gốc "phân loại rõ ràng theo cấp bậc/hạng thấp (Đồng, Bạc) tới hạng
cao (Vàng, Bạch Kim), để tránh việc mạo hiểm giả nhận quá sức mình".

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/clinics.py, data/sinners.py. core/guild_quests.py (pure logic)
+ cogs/guild_hall.py (lệnh + embed) tự lo phần còn lại.

===================================================================
CƠ CHẾ — 3 "type" ("type" thiếu = mặc định "wait", xem core/guild_quests.py):
===================================================================
    1. "wait" (8 nhiệm vụ GỐC bên dưới, KHÔNG ghi field "type") — "cử đi làm nhiệm vụ
       theo THỜI GIAN THẬT", KHÔNG mô phỏng combat thật:
           a. Nhận nhiệm vụ (accept) tại ĐÚNG Bảng Nhiệm Vụ -> chỉ được giữ ĐÚNG 1
              nhiệm vụ hoạt động cùng lúc (không ôm đồm nhiều việc).
           b. Chờ đủ `duration_seconds` (thời gian THẬT trôi qua, tính kiểu
              core/hunger.py — không cần bot online liên tục, đọc lại là biết đã đủ
              giờ hay chưa).
           c. Quay lại ĐÚNG Bảng Nhiệm Vụ để "nộp" (complete) — roll `success_chance`:
              - Thành công: nhận trọn `reward_min`~`reward_max` Đồng (random).
              - Thất bại (CHỈ xảy ra ở Vàng/Bạch Kim — tier khó, "quá sức" là có
                thật): chỉ nhận 25% `reward_min`, coi như "về tay không nhưng vẫn
                được bồi dưỡng ít".
       Có thể `abandon` (huỷ ngang) bất kỳ lúc nào, KHÔNG phạt gì.

    2. "fetch_material" (MỚI) — "Săn Chiến Lợi Phẩm": ready khi Kho Đồ hiện tại có ĐỦ
       `required_count` nguyên liệu `material_key` (data/monster_materials.py — CHUNG
       nguồn với Nguyên Liệu rơi từ Tháp Zenith/nhiệm vụ Vàng-Bạch Kim "wait"). Nộp
       -> TỰ TRỪ đúng số nguyên liệu đó, LUÔN thành công (không roll rủi ro — rủi ro
       nằm ở việc TỰ ĐI KIẾM ĐỦ nguyên liệu ngoài Tháp, không phải ở lúc nộp).
       KHÔNG cần `duration_seconds`/`success_chance` (không dùng tới).

    3. "kill_count" (MỚI) — "Nhiệm Vụ Diệt Trừ/Ủy Thác": ready khi ĐÃ HẠ đủ
       `required_kills` quái ở Tháp Zenith TRONG LÚC đang giữ nhiệm vụ (tiến độ tự
       cộng ngầm mỗi lần dọn sạch 1 tầng, xem core/guild_quests.py::
       register_kill_progress(), gọi từ cogs/babel_party.py). 2 field lọc TUỲ CHỌN:
           - "region_key": None (mọi Vùng) hoặc 1 key Vùng cụ thể (data/babel_floors.py).
           - "boss_only": False (tính cả tầng thường) hoặc True (CHỈ tính tầng Boss —
             dùng cho kiểu "bounty diệt 1 Boss cụ thể", thường đi kèm required_kills=1).
       Nộp LUÔN thành công (đã chứng minh bằng combat thật), còn được roll THÊM
       Nguyên Liệu Quái Vật theo đúng tier (giống nhánh thành công của "wait").
       KHÔNG cần `duration_seconds`/`success_chance`.

===================================================================
🔁 GIỚI HẠN LƯỢT/NGÀY ("daily_limit", TUỲ CHỌN — xem core/guild_quests.py):
===================================================================
Quest CÓ field "daily_limit": int -> chỉ NỘP (complete, dù thành hay bại) được đúng
số lần đó/ngày (reset 0h00 giờ Việt Nam), tính RIÊNG cho từng quest_key. Quest KHÔNG
ghi field này (4 nhiệm vụ Đồng/Bạc gốc) = KHÔNG giới hạn, farm thoải mái như cũ.

Đang áp dụng: TOÀN BỘ nhiệm vụ hạng 🟡 Vàng (daily_limit=3) và ⚪✨ Bạch Kim
(daily_limit=1) — kể cả 3 nhiệm vụ MỚI gắn Tháp Zenith bên dưới — để tránh cày thưởng
cao vô hạn trong 1 ngày, đúng tinh thần "hạng cao = quý/hiếm hơn", KHÔNG áp cho Đồng/
Bạc (thưởng thấp, farm bao nhiêu cũng không lệch cán cân kinh tế).
"""

TIER_ORDER: list[str] = ["dong", "bac", "vang", "bach_kim"]

TIER_DISPLAY_NAMES: dict[str, str] = {
    "dong": "🟤 Đồng",
    "bac": "⚪ Bạc",
    "vang": "🟡 Vàng",
    "bach_kim": "⚪✨ Bạch Kim",
}

GUILD_QUESTS: dict[str, dict] = {
    # =================================================================
    # 🟤 ĐỒNG — việc vặt, ai cũng nhận được, KHÔNG rủi ro (100% thành công), KHÔNG
    # giới hạn lượt/ngày (không có field "daily_limit").
    # =================================================================
    "quet_don_san_tap": {
        "tier": "dong",
        "title": "🧹 Quét Dọn Sân Tập",
        "description": "Dọn vũ khí gãy và rác luyện tập ở Sân Tập — việc vặt nhẹ nhàng, không cần kinh nghiệm.",
        "duration_seconds": 300,       # 5 phút
        "reward_min": 40, "reward_max": 90,
        "success_chance": 1.0,
    },
    "chuyen_thu_noi_bo": {
        "tier": "dong",
        "title": "📨 Chuyển Thư Nội Bộ",
        "description": "Chuyển thư/công văn giữa các phòng trong Hội — chỉ cần chân chạy nhanh.",
        "duration_seconds": 300,
        "reward_min": 40, "reward_max": 90,
        "success_chance": 1.0,
    },

    # =================================================================
    # ⚪ BẠC — cần chút thời gian hơn, vẫn an toàn (100% thành công), KHÔNG giới hạn
    # lượt/ngày.
    # =================================================================
    "ho_tong_hang_hoa": {
        "tier": "bac",
        "title": "📦 Hộ Tống Hàng Hoá Nhẹ",
        "description": "Đi cùng đoàn xe hàng ra chợ gần Làng Ven Vách Đá, đề phòng trộm vặt.",
        "duration_seconds": 1200,      # 20 phút
        "reward_min": 150, "reward_max": 400,
        "success_chance": 1.0,
    },
    "san_lung_do_vat": {
        "tier": "bac",
        "title": "🔎 Săn Lùng Đồ Vật Thất Lạc",
        "description": "Tìm lại tư trang một Hội viên vô ý đánh rơi đâu đó quanh Làng.",
        "duration_seconds": 1200,
        "reward_min": 150, "reward_max": 400,
        "success_chance": 1.0,
    },

    # =================================================================
    # 🟡 VÀNG — bắt đầu có rủi ro thật (85% thành công) — "quá sức" bắt đầu có ý nghĩa.
    # 🔁 daily_limit=3 — tối đa 3 lượt NỘP/ngày (giờ VN), riêng từng quest_key.
    # =================================================================
    "tham_do_khu_vuc_moi": {
        "tier": "vang",
        "title": "🗺️ Thám Dò Khu Vực Mới",
        "description": "Trinh sát một vùng đất chưa được vẽ bản đồ — có thể gặp nguy hiểm bất ngờ.",
        "duration_seconds": 5400,      # 1.5 giờ
        "reward_min": 500, "reward_max": 1200,
        "success_chance": 0.85,
        "daily_limit": 3,
    },
    "ho_tro_don_trai": {
        "tier": "vang",
        "title": "⚔️ Hỗ Trợ Dọn Trại Quái Nhỏ",
        "description": "Phối hợp dẹp một tổ quái đang quấy nhiễu gần Làng — cần vài Hội viên kinh nghiệm.",
        "duration_seconds": 5400,
        "reward_min": 500, "reward_max": 1200,
        "success_chance": 0.85,
        "daily_limit": 3,
    },

    # =================================================================
    # ⚪✨ BẠCH KIM — hạng cao nhất, rủi ro thật sự (65% thành công) — đúng ý "tránh
    # nhận quá sức mình", thưởng lớn nhưng có thể về tay gần như trắng.
    # 🔁 daily_limit=1 — tối đa 1 lượt NỘP/ngày (giờ VN), riêng từng quest_key.
    # =================================================================
    "ap_giai_tu_pham_nguy_hiem": {
        "tier": "bach_kim",
        "title": "⛓️ Áp Giải Tù Phạm Nguy Hiểm",
        "description": "Hộ tống một tù nhân cực kỳ nguy hiểm về đúng nơi giam giữ — nhiệm vụ hạng cao nhất Hội giao.",
        "duration_seconds": 14400,     # 4 giờ
        "reward_min": 1500, "reward_max": 4000,
        "success_chance": 0.65,
        "daily_limit": 1,
    },
    "truy_tim_co_vat_that_lac": {
        "tier": "bach_kim",
        "title": "🏺 Truy Tìm Cổ Vật Thất Lạc",
        "description": "Lần theo dấu vết một Cổ Vật quý đã thất lạc nhiều năm — nhiều đoàn trước đã bỏ cuộc.",
        "duration_seconds": 14400,
        "reward_min": 1500, "reward_max": 4000,
        "success_chance": 0.65,
        "daily_limit": 1,
    },

    # =================================================================
    # 🗼 GẮN VỚI THÁP ZENITH (Babel Tower, cogs/babel_party.py) — cũng áp daily_limit
    # theo ĐÚNG tier của chúng, giống mọi quest Vàng/Bạch Kim khác ở trên.
    # =================================================================
    "san_vay_quai_ngoai_vi": {
        "tier": "vang",
        "type": "fetch_material",
        "title": "🐉 Săn Vảy Quái Không Rõ Nguồn Gốc",
        "description": (
            "Thương hội đang thu mua gấp Vảy Quái lạ — mang về đủ số lượng để nhận "
            "thưởng, không giới hạn kiếm ở đâu (rơi từ Tháp Zenith Vùng II/III)."
        ),
        "material_key": "vay_quai_khong_ro_nguon_goc",
        "required_count": 3,
        "reward_min": 600, "reward_max": 1000,
        "daily_limit": 3,
    },
    "tru_hoa_ngoai_vi": {
        "tier": "bach_kim",
        "type": "kill_count",
        "title": "🛡️ Trừ Hoạ Cho Dân Làng — Vùng Ngoại Vi",
        "description": (
            "Dân làng ven Tháp Zenith báo có bầy quái quấy nhiễu ngày một đông ở Vùng "
            "Ngoại Vi — dọn bớt số lượng để họ an tâm sinh sống."
        ),
        "region_key": "outer_rim",
        "boss_only": False,
        "required_kills": 15,
        "reward_min": 2000, "reward_max": 4000,
        "daily_limit": 1,
    },
    "san_boss_vung_ngoai_vi": {
        "tier": "bach_kim",
        "type": "kill_count",
        "title": "👹 Truy Sát Kẻ Cầm Đầu — Vùng Ngoại Vi",
        "description": (
            "1 con Boss ở Vùng Ngoại Vi đang cầm đầu bầy quái gây hại — hạ đúng 1 con "
            "Boss bất kỳ (mid-boss/Boss Giữ Tầng/Boss Vùng) trong Vùng này để nhận thưởng."
        ),
        "region_key": "outer_rim",
        "boss_only": True,
        "required_kills": 1,
        "reward_min": 2500, "reward_max": 5000,
        "daily_limit": 1,
    },
}

QUEST_KEYS: list[str] = list(GUILD_QUESTS.keys())


def get_quest(quest_key: str) -> dict | None:
    return GUILD_QUESTS.get(quest_key)


def quest_display_title(quest_key: str) -> str:
    quest = get_quest(quest_key)
    return quest["title"] if quest is not None else f"❓ {quest_key} (nhiệm vụ đã ngừng hỗ trợ)"


def quests_by_tier(tier: str) -> list[str]:
    return [k for k, v in GUILD_QUESTS.items() if v["tier"] == tier]