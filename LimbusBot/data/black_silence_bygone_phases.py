"""data/black_silence_bygone_phases.py

Kịch bản ĐUỔI THEO "Hồi Ức Angelica Tử Vong" (xem data/black_silence_flashback.py):
sau khi chuỗi Hồi Ức kết thúc, "the black silence" (Roland) KHÔNG quay lại trạng
thái bình thường mà lập tức tái-Ăn Mòn ("Distortion") theo một biến thể RIÊNG,
rồi lần lượt rơi qua 4 Phase Boss mới "Image of the Bygone(s)" — mỗi Phase là 1
màn hình HP riêng, có bộ Skill riêng (cộng dồn từ Phase trước, KHÔNG mất Skill
cũ), cho tới khi bị hạ hoàn toàn ở Phase cuối "Learn".

=====================================================================
TỔNG QUAN LUỒNG (đọc trước khi đụng vào core/dungeon_battle.py):
=====================================================================
    0) Angelica (cùng team Dungeon) chết (HP<=0)
       -> trigger data/black_silence_flashback.py::ANGELICA_DEATH_FLASHBACK
       -> NGAY SAU flashback: "the black silence" ép về trạng thái
          FLASHBACK_DISTORTED_EGO (xem bên dưới) — KHÔNG dùng nguyên trạng thái
          "corrosion" gốc (999 HP/16 skill) mà dùng bản rút gọn 399 HP/6 skill,
          và luôn tấn công NGẪU NHIÊN (kể cả đồng đội), không cần Sanity âm.
    1) FLASHBACK_DISTORTED_EGO về 0 HP
       -> chuyển "pulsation" (Image of the Bygone(s) - Pulsation), 100 HP,
          XOÁ SẠCH toàn bộ skill cũ, chỉ còn 3 Skill "chí tử" mới (Skill 1-3).
    2) "pulsation" về 0 HP
       -> chuyển "aspiration", 120 HP, GIỮ 3 Skill cũ + thêm 3 Skill mới
          (Skill 4-6) -> tổng 6 Skill chí tử, chuỗi đột tử tính trên cả 6.
    3) "aspiration" về 0 HP
       -> chuyển "fervent_beats", 180 HP, GIỮ 6 Skill cũ + thêm 3 Skill mới
          (Skill 7-9) -> tổng 9 Skill chí tử, chuỗi đột tử tính trên cả 9.
    4) "fervent_beats" về 0 HP
       -> chuyển "learn", 100 HP, GIỮ NGUYÊN 9 Skill cũ (vẫn đủ execute/chain)
          + thêm 1 Skill DUY NHẤT không-chí-tử "Learn" (Skill 10, xem
          LEARN_SKILL bên dưới — cơ chế copy Dice để đọ Clash).
    5) "learn" về 0 HP -> The Black Silence gục hẳn, kết thúc trận.

Toàn bộ 4 Phase (pulsation/aspiration/fervent_beats/learn) dùng CHUNG 1 ảnh
sprite (BYGONE_SHARED_SPRITE) cho cả lệnh id lẫn embed Phase — CHỈ riêng
FLASHBACK_DISTORTED_EGO (bước 0, ngay sau flashback) là có ảnh khác.

=====================================================================
CÔNG THỨC DAMAGE (theo đúng yêu cầu — bỏ complex formula gốc Library of Ruina):
=====================================================================
    dmg_min/dmg_max của mỗi Skill = (tổng các xúc xắc TẤN CÔNG thật sự trong ảnh
    thẻ bài gốc — bỏ qua Block/Evade, chỉ cộng Blunt/Slash/Pierce) × 100.
    Xem SOURCE_DICE_NOTE trong docstring từng skill để biết đã cộng dòng nào.

=====================================================================
CƠ CHẾ "CHÍ TỬ" (EXECUTE) + CHUỖI ĐỘT TỬ — áp dụng cho MỌI Skill có
"execute": True (tức toàn bộ Skill 1-9, KHÔNG áp dụng Skill 10 "Learn"):
=====================================================================
    - Mỗi lần dùng 1 Skill chí tử: roll EXECUTE_CHANCE (40%).
    - TRƯỢT (60%): đòn đó chỉ gây dmg thường (dmg_min-dmg_max × 100 ở trên),
      và TOÀN BỘ Skill chí tử ĐÃ MỞ KHOÁ được đảm bảo 0 CD (không bị khoá gì
      cả) — xem resolve_execute_skill_use().
    - TRÚNG (40%):
        * Mục tiêu là QUÁI THƯỜNG -> đột tử ngay lập tức (chết bất kể HP còn
          lại bao nhiêu).
        * Mục tiêu là BOSS -> KHÔNG đột tử thật, thay vào đó nhận sát thương
          CỐ ĐỊNH = 50% Max HP của boss đó.
        * Trúng đòn chí tử sẽ kéo theo CHUỖI ĐỘT TỬ: toàn bộ Skill chí tử
          CÒN LẠI đã mở khoá (không tính Skill vừa dùng) LẬP TỨC thi triển
          luôn trong cùng lượt đó:
            - Nếu mục tiêu là quái thường: cả chuỗi ăn 100% chí tử (toàn bộ
              đột tử theo, tối đa bằng đúng số Skill chí tử đã mở khoá ở
              Phase hiện tại — 3 ở Pulsation, 6 ở Aspiration, 9 ở Fervent
              Beats/Learn).
            - Nếu mục tiêu là BOSS: CHỈ 1 đòn chí tử (đòn gốc, 50% Max HP)
              -> toàn bộ Skill còn lại trong chuỗi CHẮC CHẮN TRƯỢT chí tử
              (coi như tự động rơi vào nhánh 60% trượt của riêng chúng, chỉ
              gây dmg thường), dù đây là "chuỗi" chứ không phải roll độc lập.
        * Sau khi CẢ CHUỖI kết thúc (dù đấu với quái thường hay boss): TOÀN
          BỘ Skill chí tử đã mở khoá bị khoá EXECUTE_CHAIN_COOLDOWN (2) CD.

    Dùng resolve_execute_skill_use() bên dưới để lấy toàn bộ kết quả 1 lượt
    dùng Skill chí tử — hàm chỉ roll RNG + trả kết quả, core/dungeon_battle.py
    tự áp dmg/instakill/CD vào state trận đấu thật.

=====================================================================
SKILL 10 "LEARN" (Phase cuối, KHÔNG execute):
=====================================================================
    Nội tại: "Start of Clash" — copy Y HỆT xúc xắc của đòn Attack/Skill/Focus
    GẦN NHẤT mà quái/boss địch thủ vừa dùng, để đọ Clash 1-chọi-1 với chính
    đòn đó (giống 2 Skill giống hệt nhau đọ Clash). Nếu Learn THẮNG Clash VÀ
    gây trúng đòn -> áp debuff: đổi Cooldown hiện tại của Skill địch thủ vừa
    dùng thành 1 số NGẪU NHIÊN trong khoảng 0-9 (có thể tăng HOẶC giảm CD).
    Damage cơ bản hiển thị trên thẻ bài gốc (16~16 Blunt) × 100 = 1600 (dùng
    làm dmg khi KHÔNG có gì để copy, VD lượt đầu tiên chưa ai ra đòn).
"""
import random

# ---------------------------------------------------------------
# Ảnh dùng chung
# ---------------------------------------------------------------
# Ảnh RIÊNG cho bước 0 (Distortion ngay sau flashback) — KHÁC toàn bộ 4 Phase sau.
FLASHBACK_DISTORTED_EGO_IMAGE = (
    "https://static.wikia.nocookie.net/library-of-ruina/images/c/cf/"
    "BossBlackSilenceP5EnemySprite.png/revision/latest?cb=20210415123249"
)
# Ảnh DÙNG CHUNG cho id + cả 4 Phase "Image of the Bygone(s)" (Pulsation ->
# Aspiration -> Fervent Beats -> Learn).
BYGONE_SHARED_SPRITE = (
    "https://static.wikia.nocookie.net/library-of-ruina/images/1/16/"
    "BossBlackSilenceP3EnemySprite.png/revision/latest?cb=20210415123231"
)

# ---------------------------------------------------------------
# BƯỚC 0 — Distortion rút gọn ngay sau flashback (399 HP, 6 skill, đánh loạn xạ)
# ---------------------------------------------------------------
FLASHBACK_DISTORTED_EGO = {
    "name": "The Black Silence: Distortion (Hồi Ức)",
    "max_hp": 399,  # KHÁC 999 HP của Distortion gốc (EGO_DB["the black silence"]["corrosion_max_hp"])
    "image_url": FLASHBACK_DISTORTED_EGO_IMAGE,
    # Đánh NGẪU NHIÊN vào bất kỳ ai trên sân, kể cả đồng đội — GIỐNG hiệu ứng
    # "Ăn Mòn" (Sanity âm) nhưng ÁP DỤNG LUÔN cho MỌI đòn (không chỉ /ego), và
    # KHÔNG coi là "corroded" thật (không khoá /ego bình thường nếu lỡ thoát
    # khỏi trạng thái này bằng cách nào đó).
    "force_random_target_all_actions": True,
    "is_true_corrosion": False,
    # Chỉ 6 trong số 16 Skill Distortion gốc được phép dùng ở trạng thái này —
    # tên PHẢI khớp EGO_DB["the black silence"]["corrosion_skills"][i]["name"].
    "allowed_skill_names": ["Rage", "Sorrow", "Void", "Scream", "Conflict", "Agony"],
    "note": (
        "☠️ **The Black Silence — Hồi Ức Ăn Mòn**\n"
        "Ngay sau chuỗi Hồi Ức, Roland lập tức tái Ăn Mòn ở dạng rút gọn: "
        "**399 HP** (không phải 999 như Distortion thường), chỉ còn dùng được "
        "**6 Skill**: `Rage`, `Sorrow`, `Void`, `Scream`, `Conflict`, `Agony`. "
        "Dạng này KHÔNG bị tính là Ăn Mòn thật — nhưng MỌI đòn đánh (kể cả "
        "Attack thường) đều nhắm **ngẫu nhiên vào bất kỳ ai trên sân, kể cả "
        "đồng đội của chính nó**. Hạ 399 HP này để buộc nó lộ diện hình dạng "
        "thật: *Image of the Bygone(s)*."
    ),
}


def get_flashback_skill_list() -> list[dict]:
    """Lấy đúng 6 Skill (dict {name, dice, dmg_min, dmg_max, cooldown}) được phép
    dùng ở FLASHBACK_DISTORTED_EGO, lọc trực tiếp từ EGO_DB["the black silence"]
    ["corrosion_skills"] (import trễ để tránh vòng lặp import)."""
    from data.egos import EGO_DB
    allowed = set(FLASHBACK_DISTORTED_EGO["allowed_skill_names"])
    all_skills = EGO_DB["the black silence"]["corrosion_skills"]
    return [dict(s) for s in all_skills if s["name"] in allowed]


# ---------------------------------------------------------------
# 10 Skill mới — dmg = tổng xúc xắc TẤN CÔNG (bỏ Block/Evade) trong ảnh thẻ bài
# gốc × 100. "dice" = số xúc xắc tấn công đã cộng vào dmg_min/dmg_max.
# ---------------------------------------------------------------

# --- Phase 1: Image of the Bygone(s) — Pulsation (100 HP) ---
# Cooldown khai báo = 0 (KHÔNG khoá gì khi TRƯỢT Chí Tử, y hệt Aspiration/Fervent
# Beats) — riêng khi TRÚNG Chí Tử (dù lên quái hay Boss), core/dungeon_battle.py::
# roll_skill() sẽ override cooldown_all = PULSATION_CHAIN_COOLDOWN (5, xem bên dưới)
# thay vì EXECUTE_CHAIN_COOLDOWN (2) mặc định, áp dụng cho CẢ 3 Skill.
SKILL_1_DAWN_OFFICE = {
    "name": "Memory - Dawn Office",
    "dice": 1, "dmg_min": 700, "dmg_max": 1800, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/7/70/Memory_-_Dawn_Office.png/revision/latest?cb=20210510151408",
    # SOURCE_DICE_NOTE: thẻ có 3 dice (4-8 Block / 7-18 Blunt / 4-8 Block) —
    # chỉ cộng đúng dòng Blunt (dòng ATK duy nhất) -> 7-18 × 100 = 700-1800.
}
SKILL_2_LIU_ASSOCIATION = {
    "name": "Memory - Liu Association",
    "dice": 2, "dmg_min": 1200, "dmg_max": 1800, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/e/eb/Memory_-_Liu_Association.png/revision/latest?cb=20210510151738",
    # SOURCE_DICE_NOTE: 2 dòng Pierce (6-9 và 6-9), bỏ 2 dòng Block ->
    # (6+6)-(9+9) = 12-18 × 100 = 1200-1800.
}
SKILL_3_BLUE_REVERBERATION = {
    "name": "Memory - The Blue Reverberation",
    "dice": 2, "dmg_min": 1400, "dmg_max": 2000, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/7/71/Memory_-_The_Blue_Reverberation.png/revision/latest?cb=20210510151852",
    # SOURCE_DICE_NOTE: 2 dòng Blunt (7-10 và 7-10), bỏ dòng Block ->
    # (7+7)-(10+10) = 14-20 × 100 = 1400-2000.
}
PULSATION_NEW_SKILLS = [SKILL_1_DAWN_OFFICE, SKILL_2_LIU_ASSOCIATION, SKILL_3_BLUE_REVERBERATION]

# CD áp lên CẢ 3 Skill khi Chí Tử TRÚNG (chuỗi) — dùng riêng cho Pulsation thay vì
# EXECUTE_CHAIN_COOLDOWN (2) mặc định dùng chung cho Aspiration/Fervent Beats bên dưới.
# TRƯỢT Chí Tử (60%) KHÔNG dùng hằng số này — giữ nguyên 0 CD như khai báo gốc.
PULSATION_CHAIN_COOLDOWN = 5

# --- Phase 2: Image of the Bygone(s) — Aspiration (120 HP) ---
SKILL_4_YUNS_OFFICE = {
    "name": "Memory - Yun's Office",
    "dice": 1, "dmg_min": 500, "dmg_max": 800, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/5/54/Memory_-_Yun%E2%80%99s_Office.png/revision/latest?cb=20210510151945",
    # SOURCE_DICE_NOTE: 2 dòng Block (5-9, 4-8) bỏ qua, chỉ cộng dòng Blunt
    # duy nhất 5-8 × 100 = 500-800.
}
SKILL_5_ZWEI_ASSOCIATION = {
    "name": "Memory - Zwei Association",
    "dice": 2, "dmg_min": 600, "dmg_max": 1400, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/e/ee/Memory_-_Zwei_Association.png/revision/latest?cb=20210510152011",
    # SOURCE_DICE_NOTE: bỏ dòng Evade (7-10) và Block (4-8), cộng 2 dòng Pierce
    # (3-7 và 3-7) -> (3+3)-(7+7) = 6-14 × 100 = 600-1400.
}
SKILL_6_PURPLE_TEAR = {
    "name": "Memory - The Purple Tear",
    "dice": 2, "dmg_min": 1700, "dmg_max": 2600, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/c/c7/Memory_-_The_Purple_Tear.png/revision/latest?cb=20210510151915",
    # SOURCE_DICE_NOTE: bỏ 2 dòng Block (5-9, 4-8), cộng dòng Blunt 13-17 và
    # dòng Blunt 4-9 -> (13+4)-(17+9) = 17-26 × 100 = 1700-2600.
}
ASPIRATION_NEW_SKILLS = [SKILL_4_YUNS_OFFICE, SKILL_5_ZWEI_ASSOCIATION, SKILL_6_PURPLE_TEAR]

# --- Phase 3: Image of the Bygone(s) — Fervent Beats (180 HP) ---
SKILL_7_LOVE_TOWN = {
    "name": "Memory - Love Town",
    "dice": 4, "dmg_min": 1200, "dmg_max": 3200, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/1/18/Memory_-_Love_Town.png/revision/latest?cb=20210510151801",
    # SOURCE_DICE_NOTE: cộng cả 4 dòng ATK (3-8 Slash, 3-7 Slash, 3-9 Pierce,
    # 3-8 Slash) -> (3+3+3+3)-(8+7+9+8) = 12-32 × 100 = 1200-3200. (Bỏ qua
    # "On Use tự gây 7 dmg lên chính mình" theo yêu cầu bỏ công thức phức tạp.)
}
SKILL_8_SHI_ASSOCIATION = {
    "name": "Memory - Shi Association",
    "dice": 2, "dmg_min": 1100, "dmg_max": 2100, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/b/be/Memory_-_Shi_Association.png/revision/latest?cb=20210510151826",
    # SOURCE_DICE_NOTE: bỏ 2 dòng Block (4-8, 4-8), cộng 8-14 Slash và 3-7
    # Slash -> (8+3)-(14+7) = 11-21 × 100 = 1100-2100.
}
SKILL_9_HANA_ASSOCIATION = {
    "name": "Memory - Hana Association",
    "dice": 3, "dmg_min": 1900, "dmg_max": 2900, "cooldown": 0, "execute": True,
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/0/01/Memory_-_Hana_Association.png/revision/latest?cb=20210512053913",
    # SOURCE_DICE_NOTE: bỏ dòng Block (6-10) và Evade (5-9), cộng 7-10 Blunt +
    # 6-10 Slash + 6-9 Slash -> (7+6+6)-(10+10+9) = 19-29 × 100 = 1900-2900.
}
FERVENT_BEATS_NEW_SKILLS = [SKILL_7_LOVE_TOWN, SKILL_8_SHI_ASSOCIATION, SKILL_9_HANA_ASSOCIATION]

# --- Phase 4: Image of the Bygone(s) — Learn (100 HP) ---
LEARN_SKILL = {
    "name": "Learn",
    "dice": 1, "dmg_min": 1600, "dmg_max": 1600, "cooldown": 0,
    "execute": False,          # Skill DUY NHẤT không tham gia cơ chế chí tử/chuỗi
    "copy_clash": True,        # cờ đặc biệt — xem docstring "SKILL 10" ở trên
    "image_url": "https://static.wikia.nocookie.net/library-of-ruina/images/8/86/Abnopage_Learning.png/revision/latest?cb=20200517014204",
    # SOURCE_DICE_NOTE: dice nền 16-16 Blunt × 100 = 1600 (flat) — CHỈ dùng khi
    # không có đòn nào của địch để copy; bình thường dice/dmg thật = bản sao Y
    # HỆT đòn Attack/Skill/Focus gần nhất của địch thủ.
}

# ---------------------------------------------------------------
# CẤU HÌNH 4 PHASE — "new_skills" = skill MỞ KHOÁ THÊM ở phase đó (KHÔNG mất
# skill phase trước). Dùng get_unlocked_skills()/get_unlocked_execute_skill_names()
# để lấy danh sách CỘNG DỒN thật sự dùng được ở 1 phase.
# ---------------------------------------------------------------
PHASE_ORDER = ["pulsation", "aspiration", "fervent_beats", "learn"]

PHASES: dict[str, dict] = {
    "pulsation": {
        "display_name": "Image of the Bygone(s) (Pulsation)",
        "max_hp": 100,
        "image_url": BYGONE_SHARED_SPRITE,
        "new_skills": PULSATION_NEW_SKILLS,
        "clears_previous_skills": True,  # xoá sạch skill của FLASHBACK_DISTORTED_EGO
        "note": (
            "🌌 **Image of the Bygone(s) — Pulsation** *(100 HP)*\n"
            "Toàn bộ Skill Ăn Mòn cũ bị xoá sạch. Chỉ còn **3 Skill mới, 0 CD**: "
            "`Memory - Dawn Office`, `Memory - Liu Association`, "
            "`Memory - The Blue Reverberation`.\n"
            "☠️ **Chí Tử (Execute):** mỗi lần dùng 1 trong 3 Skill này có "
            "**40%** cơ hội gây Chí Tử — trúng đích thường -> **đột tử ngay "
            "lập tức**; trúng Boss -> gây **50% Max HP** cố định. Chí Tử "
            "thành công sẽ KÉO THEO cả 2 Skill còn lại thi triển chuỗi Chí Tử "
            "luôn trong lượt đó (tối đa 3 lần đột tử) — riêng lên Boss, chỉ "
            "đòn gốc trúng, 2 đòn kéo theo chắc chắn TRƯỢT Chí Tử.\n"
            "⏳ Trượt Chí Tử (60%) -> cả 3 Skill giữ nguyên **0 CD**. Trúng "
            "Chí Tử (dù lên quái hay Boss, kể cả 2 đòn kéo theo chuỗi bị "
            "TRƯỢT trên Boss) -> sau khi chuỗi kết thúc, cả 3 Skill bị khoá "
            "**5 CD**."
        ),
    },
    "aspiration": {
        "display_name": "Image of the Bygone(s) (Aspiration)",
        "max_hp": 120,
        "image_url": BYGONE_SHARED_SPRITE,
        "new_skills": ASPIRATION_NEW_SKILLS,
        "clears_previous_skills": False,  # giữ nguyên 3 skill Pulsation
        "note": (
            "🌌 **Image of the Bygone(s) — Aspiration** *(120 HP)*\n"
            "Giữ nguyên 3 Skill cũ, mở khoá thêm **3 Skill mới, 0 CD**: "
            "`Memory - Yun's Office`, `Memory - Zwei Association`, "
            "`Memory - The Purple Tear` -> tổng **6 Skill Chí Tử**.\n"
            "☠️ Cơ chế Chí Tử/Chuỗi Đột Tử giống hệt Phase trước, nhưng chuỗi "
            "giờ tính trên **cả 6 Skill** (tối đa 6 lần đột tử lên quái "
            "thường; lên Boss vẫn chỉ 1 đòn trúng + 5 đòn còn lại chắc chắn "
            "trượt). Trượt (60%) -> cả 6 Skill giữ 0 CD. Trúng -> hết chuỗi cả "
            "6 Skill khoá 2 CD."
        ),
    },
    "fervent_beats": {
        "display_name": "Image of the Bygone(s) (Fervent Beats)",
        "max_hp": 180,
        "image_url": BYGONE_SHARED_SPRITE,
        "new_skills": FERVENT_BEATS_NEW_SKILLS,
        "clears_previous_skills": False,  # giữ nguyên 6 skill trước
        "note": (
            "🌌 **Image of the Bygone(s) — Fervent Beats** *(180 HP)*\n"
            "Giữ nguyên 6 Skill cũ, mở khoá thêm **3 Skill mới, 0 CD**: "
            "`Memory - Love Town`, `Memory - Shi Association`, "
            "`Memory - Hana Association` -> tổng **9 Skill Chí Tử**.\n"
            "☠️ Chuỗi Đột Tử giờ tính trên **cả 9 Skill** (tối đa 9 lần đột tử "
            "lên quái thường; lên Boss vẫn chỉ 1 đòn trúng + 8 đòn còn lại "
            "chắc chắn trượt). Trượt (60%) -> cả 9 Skill giữ 0 CD. Trúng -> "
            "hết chuỗi cả 9 Skill khoá 2 CD."
        ),
    },
    "learn": {
        "display_name": "Image of the Bygone(s) (Learn)",
        "max_hp": 100,
        "image_url": BYGONE_SHARED_SPRITE,
        "new_skills": [LEARN_SKILL],
        "clears_previous_skills": False,  # giữ nguyên 9 skill trước, vẫn Chí Tử bình thường
        "note": (
            "🌌 **Image of the Bygone(s) — Learn** *(100 HP, Phase cuối)*\n"
            "Giữ nguyên toàn bộ 9 Skill Chí Tử trước đó (chuỗi Đột Tử vẫn hoạt "
            "động y hệt Phase trước), cộng thêm **1 Skill duy nhất KHÔNG Chí "
            "Tử**: `Learn`.\n"
            "🎓 **Learn** sao chép Y HỆT xúc xắc của đòn Attack/Skill/Focus "
            "GẦN NHẤT mà đối thủ vừa dùng để đọ Clash trực diện với chính đòn "
            "đó. Thắng Clash + trúng đòn -> đổi Cooldown hiện tại của Skill "
            "đối thủ vừa dùng thành số NGẪU NHIÊN 0-9 (có thể tăng hoặc giảm)."
        ),
    },
}


def get_unlocked_skills(phase_key: str) -> list[dict]:
    """Trả về TOÀN BỘ Skill (dict) đã mở khoá TÍNH ĐẾN VÀ BAO GỒM phase_key,
    theo đúng thứ tự PHASE_ORDER (skill phase trước luôn đứng trước skill mới)."""
    if phase_key not in PHASE_ORDER:
        raise ValueError(f"Phase không hợp lệ: {phase_key}")
    skills: list[dict] = []
    for key in PHASE_ORDER:
        skills.extend(PHASES[key]["new_skills"])
        if key == phase_key:
            break
    return skills


def get_unlocked_execute_skill_names(phase_key: str) -> list[str]:
    """Tên các Skill CÓ cơ chế Chí Tử (execute=True) đã mở khoá tính đến
    phase_key. Giữ lại hàm này cho tương thích ngược (hiển thị/log chỉ cần
    tên) — logic gameplay thật giờ dùng get_unlocked_execute_skills() bên
    dưới (trả full dict, cần để TÍNH SÁT THƯƠNG thật của Chuỗi Đột Tử)."""
    return [s["name"] for s in get_unlocked_skills(phase_key) if s.get("execute")]


def get_unlocked_execute_skills(phase_key: str) -> list[dict]:
    """Như get_unlocked_execute_skill_names(), nhưng trả về FULL skill dict
    (name/dice/dmg_min/dmg_max/...) thay vì chỉ tên — dùng làm
    `unlocked_execute_skills` cho resolve_execute_skill_use() bên dưới, để
    core/dungeon_battle.py có đủ dữ liệu TỰ TÍNH sát thương thật cho từng
    đòn trong Chuỗi Đột Tử (đột tử quái khác / dmg thường lên Boss), thay vì
    chỉ có mỗi cái tên để tường thuật suông."""
    return [s for s in get_unlocked_skills(phase_key) if s.get("execute")]


def next_phase(phase_key: str | None) -> str | None:
    """Phase kế tiếp sau phase_key. Truyền None -> trả về Phase đầu tiên
    (dùng khi FLASHBACK_DISTORTED_EGO vừa về 0 HP, chuyển sang "pulsation").
    Trả về None nếu phase_key đã là Phase cuối ("learn") -> boss gục hẳn."""
    if phase_key is None:
        return PHASE_ORDER[0]
    idx = PHASE_ORDER.index(phase_key)
    if idx + 1 >= len(PHASE_ORDER):
        return None
    return PHASE_ORDER[idx + 1]


# ---------------------------------------------------------------
# CƠ CHẾ CHÍ TỬ (EXECUTE) + CHUỖI ĐỘT TỬ
# ---------------------------------------------------------------
EXECUTE_CHANCE = 0.40                 # 40% cơ hội Chí Tử mỗi lần dùng Skill execute=True
EXECUTE_BOSS_MAXHP_PERCENT = 0.50     # Lên Boss: Chí Tử = 50% Max HP thay vì đột tử thật
EXECUTE_CHAIN_COOLDOWN = 2            # CD áp lên TOÀN BỘ skill execute sau khi chuỗi có trúng


def roll_execute() -> bool:
    """1 lần roll độc lập cho đòn Chí Tử gốc (40%)."""
    return random.random() < EXECUTE_CHANCE


def resolve_execute_skill_use(skill_name_used: str, unlocked_execute_skills: list[dict],
                                target_is_boss: bool) -> dict:
    """Gọi khi dùng 1 Skill có "execute": True (Skill 1-9). KHÔNG tự áp dụng gì
    lên state trận đấu — chỉ roll RNG và trả kết quả để core/dungeon_battle.py
    tự xử lý (trừ HP / đột tử / set cooldown).

    `unlocked_execute_skills`: FULL skill dict (name/dice/dmg_min/dmg_max/...),
    lấy từ get_unlocked_execute_skills(phase_key) — KHÔNG chỉ tên, vì mỗi Skill
    trong Chuỗi Đột Tử giờ cần tự roll sát thương THẬT của chính nó (đột tử
    quái khác / dmg thường lên Boss), không còn là dữ liệu tường thuật suông.

    Trả về:
        {
            "executed": bool,        # đòn GỐC (skill_name_used) có trúng Chí Tử không
            "chain_triggered": bool, # có kích hoạt Chuỗi Đột Tử hay không (== executed)
            "chain_hits": [          # kết quả của TỪNG Skill CÒN LẠI bị kéo theo chuỗi
                {"name": str, "skill": dict, "executed": bool}, ...
                # "executed" ở đây nghĩa là "có tự đột tử được 1 quái khác không"
                # (quái thường) — với Boss LUÔN là False (không đột tử), nhưng
                # core/dungeon_battle.py vẫn dùng "skill" để roll dmg THƯỜNG dồn
                # thêm lên Boss (xem execute_damage_against() bên dưới).
            ],
            "cooldown_all": int,     # CD cần áp lên TOÀN BỘ skill execute đã mở khoá
                                      # (0 nếu trượt -> giữ nguyên 0 CD, EXECUTE_CHAIN_COOLDOWN
                                      # nếu trúng, bất kể lên quái hay boss)
        }

    Lưu ý: khi target_is_boss=True và trúng Chí Tử, đòn GỐC vẫn trúng (dùng
    EXECUTE_BOSS_MAXHP_PERCENT), nhưng TOÀN BỘ chain_hits còn lại đều
    "executed": False (KHÔNG đột tử) — chúng vẫn gây sát thương THƯỜNG (theo
    đúng dải Dice riêng của từng Skill) dồn thêm lên Boss, chỉ là không có
    khái niệm đột tử/50% Max HP lần 2 trong cùng 1 lượt."""
    executed = roll_execute()

    if not executed:
        return {"executed": False, "chain_triggered": False, "chain_hits": [], "cooldown_all": 0}

    remaining = [s for s in unlocked_execute_skills if s["name"] != skill_name_used]
    if target_is_boss:
        chain_hits = [{"name": s["name"], "skill": s, "executed": False} for s in remaining]
    else:
        chain_hits = [{"name": s["name"], "skill": s, "executed": True} for s in remaining]

    return {
        "executed": True,
        "chain_triggered": True,
        "chain_hits": chain_hits,
        "cooldown_all": EXECUTE_CHAIN_COOLDOWN,
    }


def execute_damage_against(target_is_boss: bool, target_max_hp: int) -> int | None:
    """Sát thương THẬT của 1 đòn Chí Tử đã trúng.
    Trả về None nghĩa là ĐỘT TỬ THẬT (set HP quái = 0 trực tiếp, không cộng
    trừ số) — chỉ xảy ra khi target_is_boss=False.
    Trả về int nghĩa là dmg CỐ ĐỊNH cần trừ (dùng cho Boss = 50% Max HP)."""
    if not target_is_boss:
        return None
    return round(target_max_hp * EXECUTE_BOSS_MAXHP_PERCENT)


def resolve_learn_clash_copy(last_enemy_dice: dict | None) -> dict:
    """Cơ chế Skill 10 "Learn" — copy dice của đòn Attack/Skill/Focus GẦN NHẤT
    đối thủ vừa dùng để đọ Clash. `last_enemy_dice` là dict {dmg_min, dmg_max,
    dice, name} của đòn đó (do core/dungeon_battle.py tự lưu lại & truyền vào)
    hoặc None nếu chưa có đòn nào để copy (VD lượt đầu trận).

    Trả về dict Skill tạm dùng để roll Clash NGAY LƯỢT NÀY — fallback về
    LEARN_SKILL (16~16 Blunt × 100 = 1600 flat) nếu không có gì để copy."""
    if last_enemy_dice is None:
        return dict(LEARN_SKILL)
    copied = dict(LEARN_SKILL)
    copied["dmg_min"] = last_enemy_dice.get("dmg_min", copied["dmg_min"])
    copied["dmg_max"] = last_enemy_dice.get("dmg_max", copied["dmg_max"])
    copied["dice"] = last_enemy_dice.get("dice", copied["dice"])
    copied["copied_from"] = last_enemy_dice.get("name")
    return copied


def learn_clash_win_effect() -> int:
    """Debuff áp lên Skill đối thủ vừa dùng nếu Learn THẮNG Clash + trúng đòn —
    trả về Cooldown MỚI ngẫu nhiên (0-9) để core/dungeon_battle.py gán thẳng
    vào skill_cooldowns[ten_skill_doi_thu] (có thể tăng HOẶC giảm CD hiện tại)."""
    return random.randint(0, 9)