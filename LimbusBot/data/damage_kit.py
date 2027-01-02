"""data/damage_kit.py

Ánh xạ (id_key -> {skill_name: damage_type}) cho hệ "Loại Sát Thương" (Damage Type —
Slash/Pierce/Blunt, xem core/damage_types.py) — CHÍNH THỨC của Limbus Company/Library of
Ruina (khác Coin Type ở data/coin_kit.py, vốn là hệ TỰ CHẾ). Cùng quy ước "confidence"
như data/coin_kit.py và data/status_kit.py.

⚠️ ĐÍNH CHÍNH so với bản nháp trước: TOÀN BỘ 9 id trong IDENTITY_DB (trừ "the black
silence" và "angelica") là Sinner THẬT của LIMBUS COMPANY, KHÔNG PHẢI Library of Ruina —
"Ardor Blossom Star"/"Heishou Pack Adept"/"Shi Faust" là costume/E.G.O của Sinner Faust,
"Talisman" là E.G.O của Sinclair, "Butler" của Outis, "Contempt AWE" của Ryōshū,
"Priest" của Gregor, "Sancho" của Don Quixote, "Solemn Lament" của Yi Sang, "the index
nursefather - rien" cũng của Yi Sang (Identity "The House of Spiders: The Index
Nursefather") — TRA THEO WIKI LIMBUS COMPANY (limbuscompany.wiki.gg + prydwen.gg), không
phải Library of Ruina. Chỉ "the black silence" (Roland) và "angelica" mới thật sự là
nhân vật Library of Ruina, dùng hệ Page/Dice khác — xem phần riêng cuối file.

✅ NGUỒN: prydwen.gg — mỗi trang Identity liệt kê rõ "Attack Type: Slash/Pierce/Blunt"
cho TỪNG Skill riêng biệt (đối chiếu qua limbuscompany.wiki.gg khi cần thêm chi tiết cơ
chế). Khác với Coin Type (nhiều id "không khớp Coin Type nào" vì đó là hệ tự chế),
Damage Type là thuộc tính GỐC của MỌI Skill trong game thật — nên ĐA SỐ khai báo dưới
đây là "verified" (đối chiếu trực tiếp trang Skill thật), không phải suy đoán.

⚠️ Bot hiện KHÔNG có field/data riêng cho damage_type của đòn ĐÁNH THƯỜNG (Attack cơ
bản — chỉ Skill mới parse được tên để tra bảng này). Với các id THẬT, đòn Đánh Thường
trong game gốc dùng ĐÚNG vũ khí/Attack Type như Skill 1 của chính id đó (không đổi vũ khí
giữa Đánh Thường và Skill) — nên atk_damage_type gán trong data/identities.py (xem
apply_damage_kit() cuối file) LẤY THEO type của Skill 1/Skill nhẹ nhất trong kit, ghi rõ
tại từng entry bên dưới.

Skill nào KHÔNG xuất hiện trong dict của 1 id -> mặc định Slash (Skill.__init__
damage_type="slash", xem core/models.py) — coi như chưa phân loại, KHÔNG có nghĩa "chắc
chắn là Slash", chỉ là giá trị an toàn không raise lỗi.
"""

from core.damage_types import DAMAGE_SLASH, DAMAGE_PIERCE, DAMAGE_BLUNT, DAMAGE_RANDOM

DAMAGE_KIT: dict[str, dict] = {

    # -----------------------------------------------------------
    # ✅ Solemn Lament Yi Sang (Lobotomy E.G.O::Solemn Lament Yi Sang) — prydwen.gg xác
    # nhận CẢ 3 Skill thật (Celebration for the Departed/Solemn Lament for the
    # Living/Goodbye Now, A Sorrow In You) đều Attack Type: Pierce — khớp vũ khí "rotary
    # cannon" (nòng xoay bắn liên thanh) của E.G.O này.
    # -----------------------------------------------------------
    "solemn lament": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_PIERCE,  # Đánh Thường lấy theo Skill 1 thật "Celebration for the Departed" = Pierce
        "skills": {
            "Solemn Lament for the Living": DAMAGE_PIERCE,
            "Goodbye Now, A Sorrow In You": DAMAGE_PIERCE,
        },
    },

    # -----------------------------------------------------------
    # ✅ LCE E.G.O::Ardor Blossom Star Faust — prydwen.gg xác nhận CẢ 4 Skill thật
    # (Ignition/E.G.O-A.B.S. Activation/Drawn by Flame/A.B.S. Max Attunement) đều
    # Attack Type: Blunt — khớp cơ chế thật "gain 2 Blunt DMG Up" khi chết ở Skill 3-2.
    # -----------------------------------------------------------
    "ardor blossom": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_BLUNT,  # Skill 1 thật "Ignition" = Blunt
        "skills": {
            "E.G.O - A.B.S. Activation": DAMAGE_BLUNT,
            "Drawn by Flame": DAMAGE_BLUNT,
        },
    },

    # -----------------------------------------------------------
    # ✅ Heishou Pack - Mao Branch Adept Faust — prydwen.gg xác nhận CẢ 5 Skill/Defense
    # thật (Blinkstep/Clearing the Path/Traceless to Sight and Sound Alike/Ascendant.../
    # It Shall be Done.) đều Attack Type: Slash — dùng kiếm ("Mao Branch" style).
    # ⚠️ Lưu ý: "It Shall be Done." trong game gốc là Skill PHÒNG THỦ (Counter), không
    # phải Skill 2 tấn công thật ("Clearing the Path, My Lord.") — bot dùng tên này làm
    # Skill 2 tấn công, nhưng type Slash vẫn khớp vì Counter Skill đó CŨNG Attack Type
    # Slash trong game gốc.
    # -----------------------------------------------------------
    "heishou pack mao branch adept - faust": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_SLASH,  # Skill 1 thật "Blinkstep" = Slash
        "skills": {
            "Clearing the Path, My Lord.": DAMAGE_SLASH,
            "It Shall be Done.": DAMAGE_SLASH,
            "Traceless to Sight and Sound Alike.": DAMAGE_SLASH,
        },
    },

    # -----------------------------------------------------------
    # ✅ Lobotomy E.G.O::Red Sheet Sinclair (Talisman) — prydwen.gg xác nhận: "Magnify
    # Wound" (Skill 1) = Blunt, "Proliferating Talismans" (Skill 2, bot không có) =
    # Blunt, "Rupturing Talisman" (Skill 3) = Pierce — khớp cơ chế "talisman xuyên/đâm".
    # -----------------------------------------------------------
    "talisman": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_BLUNT,  # Skill 1 "Magnify Wound" = Blunt
        "skills": {
            "Magnify Wound": DAMAGE_BLUNT,
            "Rupturing Talisman": DAMAGE_PIERCE,
        },
    },

    # -----------------------------------------------------------
    # ✅ Wuthering Heights Chief Butler Outis — prydwen.gg xác nhận CẢ 3 Skill thật
    # (Knocking/Dusting/As Mistress Commands) đều Attack Type: Blunt.
    # -----------------------------------------------------------
    "butler": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_BLUNT,
        "skills": {
            "Knocking": DAMAGE_BLUNT,
            "As Mistress Commands": DAMAGE_BLUNT,
        },
    },

    # -----------------------------------------------------------
    # ✅ N Corp. E.G.O::Contempt, Awe Ryōshū — prydwen.gg xác nhận CẢ 5 Skill thật
    # (Contemptuous Thing/Be Awed/Awe, Contempt/Cascading Gaze of Awe Underneath
    # Contempt/I Shall Fire) đều Attack Type: Pierce — dùng nỏ/thương của Ryōshū.
    # -----------------------------------------------------------
    "contempt awe": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_PIERCE,
        "skills": {
            "Be Awed": DAMAGE_PIERCE,
            "Cascading Gaze of Awe Underneath Contempt": DAMAGE_PIERCE,
        },
    },

    # -----------------------------------------------------------
    # ✅ The Priest of La Manchaland Gregor — prydwen.gg xác nhận CẢ 3 Skill thật
    # (Sacrifice for the Family/Suffocating Guilt/The Unforgivable Sin) đều Attack
    # Type: Blunt.
    # -----------------------------------------------------------
    "ryoshu blade": {
        "confidence": "verified (mọi Skill đều icon Slash trên limbuscompany.wiki.gg + prydwen.gg)",
        "atk_damage_type": DAMAGE_SLASH,
        "skills": {
            "Tripleslash": DAMAGE_SLASH,
            "Slay the Heavens - Tiansha": DAMAGE_SLASH,  # MỚI (bản vá "7 Skill đầy đủ")
            "Inevitable Termination": DAMAGE_SLASH,
            "Tripleslash - Echoshear": DAMAGE_SLASH,  # MỚI (bản vá "7 Skill đầy đủ")
            "Rend Space": DAMAGE_SLASH,
            "Rend Space - Echoshear": DAMAGE_SLASH,  # MỚI (bản vá "7 Skill đầy đủ")
            "Rend Space - String Connection": DAMAGE_SLASH,
        },
    },
    # ✅ Rodion (HoS Thumb Nursefather) — mọi Skill đều icon Slash trên limbuscompany.wiki.gg.
    "the thumb nursefather - rodion": {
        "confidence": "verified (icon Slash trên mọi Skill, limbuscompany.wiki.gg)",
        "atk_damage_type": DAMAGE_SLASH,
        "skills": {
            "Colpi di Taglio": DAMAGE_SLASH,
            "Sezionatura di Coniglio": DAMAGE_SLASH,
            "I'll Gladly Blast a Hole Through Ya": DAMAGE_SLASH,
            "Sezionatura di Cervo": DAMAGE_SLASH,
            "Sezionatura di Elefante": DAMAGE_SLASH,
            "Disposal": DAMAGE_SLASH,
        },
    },
    "priest": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_BLUNT,
        "skills": {
            "Sacrifice for the Family": DAMAGE_BLUNT,
            "Suffocating Guilt": DAMAGE_BLUNT,
            "The Unforgivable Sin": DAMAGE_BLUNT,
        },
    },

    # -----------------------------------------------------------
    # ✅ The Manager of La Manchaland Don Quixote (Sancho) — prydwen.gg xác nhận TOÀN
    # BỘ 8 Skill/Defense thật (kể cả 2 Skill Hardblood nâng cấp và Defense Counter) đều
    # Attack Type: Pierce — Sancho dùng thương/kiếm đâm xuyên nhất quán toàn bộ kit.
    # -----------------------------------------------------------
    "sancho": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_PIERCE,
        "skills": {
            "Let All Blossom Free": DAMAGE_PIERCE,
            "Laughters Will Subside": DAMAGE_PIERCE,
            "I Shall Impale": DAMAGE_PIERCE,
        },
    },

    # -----------------------------------------------------------
    # ⚠️ The House of Spiders: The Index Nursefather Yi Sang (Rien) — TRƯỜNG HỢP ĐẶC
    # BIỆT DUY NHẤT: limbuscompany.wiki.gg xác nhận "This Identity is the first to have
    # all three damage types in their Base Attack Skills" — MỖI Coin của MỖI Skill được
    # gán NGẪU NHIÊN 1 trong 5 vũ khí (hatchet=Blunt, stiletto=Pierce, bastard
    # sword=Slash, rapier=Pierce, hammer=Blunt...), không cố định theo Skill. KHÔNG có
    # 1 "damage_type đúng" duy nhất để gán tĩnh — dùng DAMAGE_RANDOM (core/damage_types.py
    # tự roll ngẫu nhiên Slash/Pierce/Blunt mỗi lần dùng Skill) thay vì bịa số cố định.
    # "Furioso [Crescendo]"/"Furioso [Lacrimosa-Crescendo]" (Phase 2, bot tự đặt tên,
    # không có tên thật trên wiki) suy theo cùng cơ chế ngẫu nhiên vì cùng dòng Furioso.
    # -----------------------------------------------------------
    "the index nursefather - rien": {
        "confidence": "verified cơ chế ngẫu nhiên (limbuscompany.wiki.gg) — KHÔNG gán cố định 1 type",
        "atk_damage_type": DAMAGE_RANDOM,
        "skills": {
            "With Tempered Secret, Cut the Form": DAMAGE_RANDOM,
            "Stab the Silence's Heart": DAMAGE_RANDOM,
            "Destroy the Sound": DAMAGE_RANDOM,
            "Furioso-Replica": DAMAGE_RANDOM,
            "Destroy the Sound, Crush Flat the Thought": DAMAGE_RANDOM,
            "Stab the Heart of Silence, Penetrate the Memory": DAMAGE_RANDOM,
            "Furioso [Crescendo]": DAMAGE_RANDOM,
            "Furioso [Lacrimosa-Crescendo]": DAMAGE_RANDOM,
        },
    },

    # -----------------------------------------------------------
    # ✅ Shi Assoc. East Section 3 Faust — prydwen.gg xác nhận: Cleave/Positioning
    # Maneuver/Glimmering Bow [弓閃] (Skill 3 cận chiến) đều Attack Type: Slash — dùng
    # lưỡi cung ("Bowblade"). Bow's Glimmer [閃弓] (Skill 3-2, CHỈ dùng khi Ready to
    # Loose — khớp đúng bản "Dạng Tầm Xa" của bot) = Attack Type: Pierce — bắn tên thật.
    # -----------------------------------------------------------
    "shi faust": {
        "confidence": "verified (prydwen.gg Attack Type)",
        "atk_damage_type": DAMAGE_SLASH,
        "skills": {
            "Cleave": DAMAGE_SLASH,
            "Positioning Maneuver": DAMAGE_SLASH,
            "Glimmering Bow": DAMAGE_SLASH,
        },
        # Bộ Skill riêng lúc Dạng Tầm Xa (ranged_skill_list) — xem apply_damage_kit()
        # bên dưới, đọc riêng "ranged_skills" thay vì "skills" cho list này.
        "ranged_skills": {
            "Cleave": DAMAGE_SLASH,
            "Positioning Maneuver": DAMAGE_SLASH,
            "Bow's Glimmer [閃弓]": DAMAGE_PIERCE,
        },
    },

    # =================================================================
    # LIBRARY OF RUINA THẬT (Roland/Angelica) — KHÔNG có "Attack Type" tường minh như
    # Limbus Company; LoR gắn damage_type theo TỪNG DICE của 1 Page (1 Page có thể trộn
    # nhiều loại Dice khác nhau), suy theo ĐÚNG vũ khí xuất hiện trong tên đòn (xác nhận
    # qua library-of-ruina.fandom.com/wiki/Roland — liệt kê rõ vũ khí gắn với từng Page
    # trong chuỗi Furioso của Roland). Page nào dùng ĐÚNG 1 loại vũ khí xuyên suốt (VD
    # Crystal Atelier = 2 đoản kiếm) -> gán 1 type duy nhất, "verified (suy theo vũ khí)".
    # Page nào TRỘN vũ khí khác loại trong CÙNG 1 Page (VD Ranga Workshop = Găng tay +
    # Dao găm, Zelkova Workshop = Rìu + Chùy) -> đây là ASSUMPTION rõ ràng, chốt theo vũ
    # khí RA ĐÒN SAU CÙNG/mang tính biểu tượng hơn của Page đó.
    # =================================================================
    "the black silence": {
        "confidence": "verified (suy theo vũ khí từng Page — library-of-ruina.fandom.com/wiki/Roland) — Ranga/Zelkova là ASSUMPTION do trộn vũ khí",
        "atk_damage_type": DAMAGE_SLASH,  # Đánh thường mặc định theo đôi đoản kiếm mang người (Crystal Atelier)
        "skills": {
            "Crystal Atelier": DAMAGE_SLASH,      # 2 đoản kiếm (Short Sword x2)
            "Ranga Workshop": DAMAGE_PIERCE,       # Găng tay (Blunt) + Dao găm kết đòn (Pierce) — chốt Pierce (đòn kết + gây Bleed đặc trưng đâm)
            "Allas Workshop": DAMAGE_PIERCE,       # Thương (Lance)
            "Atelier Logic": DAMAGE_PIERCE,        # Súng lục x2 + Shotgun
            "Wheels Industry": DAMAGE_SLASH,       # Đại kiếm (Greatsword)
            "Durandal": DAMAGE_SLASH,              # Trường kiếm (Longsword)
            "Old Boys Workshop": DAMAGE_BLUNT,     # Búa (Hammer)
            "Mook Workshop": DAMAGE_SLASH,         # Katana
        },
    },

    # -----------------------------------------------------------
    # ✅/⚠️ Angelica — Black Silence ĐẦU TIÊN, dùng CHUNG bộ vũ khí "Workshop" với
    # Roland (xem data/egos.py::tank_lockdown_weapons — người dùng đã tự chốt ánh xạ Vũ
    # Khí -> Skill trực tiếp từ card thật) -> Zelkova/Allas/Atelier Logic/Wheels
    # Industry SUY THEO ĐÚNG type đã chốt ở "the black silence" phía trên (cùng vũ khí,
    # cùng type). "Ashen Bond" (page CHỈ TOÀN Counter dice, không có Dice tấn công
    # thường — xem data/coin_kit.py) không có type tấn công thật để gán -> ASSUMPTION
    # Pierce theo dao găm chung bộ Workshop. "Unstable Bond"/"Vigilant Stand" KHÔNG có
    # nguồn vũ khí xác định -> ASSUMPTION rõ ràng, để Blunt/Pierce tạm theo mặt bằng
    # chung cụm Workshop, CẦN kiểm tra lại nếu có ảnh card thật sau này.
    # -----------------------------------------------------------
    "angelica": {
        "confidence": "mixed — Zelkova/Allas/Atelier Logic/Wheels Industry verified (suy theo vũ khí chung Roland), Ashen Bond/Unstable Bond/Vigilant Stand là ASSUMPTION do thiếu nguồn vũ khí trực tiếp",
        "atk_damage_type": DAMAGE_PIERCE,  # Ashen Bond (đòn mở màn mỗi Scene) — ASSUMPTION
        "skills": {
            "Ashen Bond": DAMAGE_PIERCE,        # ASSUMPTION — page toàn Counter dice, suy theo dao găm chung bộ
            "Unstable Bond": DAMAGE_BLUNT,       # ASSUMPTION — chưa có nguồn vũ khí xác định
            "Zelkova Workshop": DAMAGE_BLUNT,    # Rìu (Slash) + Chùy (Blunt) — chốt Blunt, khớp "Combo: Zelkova Workshop" dùng chung vũ khí "Mace and Axe" ở egos.py
            "Allas Workshop": DAMAGE_PIERCE,     # Thương (Lance) — khớp weapon mapping ở egos.py
            "Atelier Logic": DAMAGE_PIERCE,      # Súng lục/Shotgun — khớp weapon mapping ở egos.py
            "Wheels Industry": DAMAGE_SLASH,     # Đại kiếm (Greatsword) — khớp weapon mapping ở egos.py
            "Vigilant Stand": DAMAGE_BLUNT,      # ASSUMPTION — chưa có nguồn vũ khí xác định
        },
    },

    # -----------------------------------------------------------
    # ✅ Mortenax Blade — OC re-skin theo nhân vật Honkai: Star Rail (Path Nihility, hệ
    # Fire, dùng kiếm/lưỡi kiếm). Xác nhận trực tiếp với người dùng: mọi đòn (Đánh
    # Thường + toàn bộ Skill, kể cả 2 Skill mở khoá lúc biến hình Blazing Flames) đều
    # dùng vũ khí kiếm = Slash, không có Skill nào khác loại.
    # -----------------------------------------------------------
    "mortenax blade": {
        "confidence": "theo xác nhận trực tiếp của người dùng — nhân vật dùng kiếm, mọi đòn Slash",
        "atk_damage_type": DAMAGE_SLASH,
        "skills": {
            "Flame Charge": DAMAGE_SLASH,
            "Sword Dance": DAMAGE_SLASH,
            "Blood Feast": DAMAGE_SLASH,
            "A Rain of Blades Seals Fate": DAMAGE_SLASH,  # Phase 2 (biến hình)
            "FACE ME": DAMAGE_SLASH,                      # Phase 2 (biến hình)
        },
    },
}


def get_damage_kit(id_key: str) -> dict:
    """Trả về dict kit Damage Type của 1 id_key, hoặc {} nếu chưa khai báo (mọi Skill
    của id đó coi như chưa phân loại — Skill.__init__ mặc định damage_type="slash")."""
    return DAMAGE_KIT.get(id_key, {})


def get_damage_type(id_key: str, skill_name: str, ranged: bool = False) -> str:
    """damage_type của ĐÚNG 1 Skill (theo tên) thuộc 1 id_key — 'slash' nếu id/Skill đó
    chưa được khai báo (mặc định an toàn, khớp Skill.__init__). `ranged=True` tra riêng
    dict "ranged_skills" nếu id có (hiện chỉ "shi faust" — Dạng Tầm Xa), fallback về
    "skills" nếu id đó không có bộ ranged riêng."""
    kit = get_damage_kit(id_key)
    if ranged and "ranged_skills" in kit:
        return kit["ranged_skills"].get(skill_name, DAMAGE_SLASH)
    return kit.get("skills", {}).get(skill_name, DAMAGE_SLASH)


def get_atk_damage_type(id_key: str) -> str:
    """damage_type của đòn ĐÁNH THƯỜNG (Attack cơ bản) của 1 id_key — 'slash' nếu chưa
    khai báo. Xem docstring đầu file: bot không parse được tên riêng cho đòn Đánh
    Thường, nên field "atk_damage_type" trong mỗi entry DAMAGE_KIT ghi rõ type suy theo
    Skill 1 thật/vũ khí chính của Identity đó."""
    return get_damage_kit(id_key).get("atk_damage_type", DAMAGE_SLASH)


from data import kali_kit   # Color Fixer: Kali
DAMAGE_KIT[kali_kit.KEY] = {"atk_damage_type": "slash", "skills": kali_kit.damage_types()}


def apply_damage_kit(identity_db: dict) -> None:
    """Gán damage_type thật lên TỪNG Skill trong IDENTITY_DB (skill_list và
    ranged_skill_list — tra riêng "ranged_skills" cho list này nếu id có khai báo,
    fallback "skills" nếu không) theo đúng DAMAGE_KIT, và gán atk_damage_type/
    ranged_atk_damage_type lên chính Identity — gọi 1 LẦN DUY NHẤT ngay sau khi
    IDENTITY_DB được build xong (cuối data/identities.py, CÙNG chỗ gọi apply_coin_kit()).
    Đây là bước GÁN DỮ LIỆU thuần, KHÔNG tự đổi hành vi chiến đấu — core/battle.py &
    core/dungeon_battle.py phải tự đọc skill.damage_type/identity.atk_damage_type ở
    đúng chỗ roll_attack()/roll_skill()/roll_focus_strike() rồi truyền vào
    get_resist_multiplier_for_type() (core/damage_types.py) thì Damage Type mới thực sự
    có tác dụng trong trận. An toàn khi gọi lặp lại nhiều lần (idempotent), bỏ qua êm
    những id_key/skill_name không khớp."""
    for id_key, identity in identity_db.items():
        kit = get_damage_kit(id_key)
        if not kit:
            continue

        identity.atk_damage_type = kit.get("atk_damage_type", DAMAGE_SLASH)
        identity.ranged_atk_damage_type = kit.get(
            "ranged_atk_damage_type", identity.atk_damage_type
        )

        skill_map = kit.get("skills", {})
        for skill in getattr(identity, "skill_list", None) or []:
            if skill.name in skill_map:
                skill.damage_type = skill_map[skill.name]

        ranged_map = kit.get("ranged_skills", skill_map)
        for skill in getattr(identity, "ranged_skill_list", None) or []:
            if skill.name in ranged_map:
                skill.damage_type = ranged_map[skill.name]

        # phase2_skill_list/phase2_sub2_skill_list (VD Rien Phase 2) — dùng chung
        # "skills" map vì Phase 2 chỉ đổi số liệu, KHÔNG đổi cơ chế vũ khí/random.
        for list_name in ("phase2_skill_list", "phase2_sub2_skill_list"):
            for skill in getattr(identity, list_name, None) or []:
                if skill.name in skill_map:
                    skill.damage_type = skill_map[skill.name]