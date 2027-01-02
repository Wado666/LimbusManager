"""data/skill_power.py

Base Power / Coin Power THẬT cho từng Skill (theo thẻ skill Limbus Company, wiki.gg), thay cho
số quy đổi tạm từ "N Dice, min-max DMG" (core/clash_engine.py::profile_from_range()).

Cách dùng: bỏ dấu # ở dòng của skill rồi sửa số cho đúng thẻ. Skill KHÔNG có mặt ở đây tự
rơi về số quy đổi cũ. Khoá = TÊN SKILL (khớp `skill.name`). Số xu lấy từ data/identities.py
(không khai ở đây); chỉ ghi Base/Coin Power và (tuỳ chọn) loại từng xu:

    "Tên Skill": (base_power, coin_power),
    "Tên Skill": (base_power, coin_power, ["normal", "normal", "unbreakable"]),

Ví dụ thẻ trong ảnh bạn gửi: "4 ... +2" nghĩa là Base 4, Coin +2.
Dòng KHÔNG comment = đã nhập theo thẻ thật. Giá trị đang comment bên dưới = số quy đổi hiện tại (Base = min, Coin = (max-min)/số xu)
để bạn đối chiếu; KHÔNG phải số thật.

⚠️ Khoá theo TÊN nên skill TRÙNG TÊN giữa 2 Identity/2 Phase (VD Rien Phase 1 và 2 cùng tên "With Tempered
Secret, Cut the Form" nhưng khác số) sẽ dùng chung 1 dòng — các skill đó cố ý để comment.

Thang số: x1 = ĐÚNG số trên thẻ ("4 … +4" -> (4, 4)). Skill chưa nhập ở đây vẫn ở thang cũ (số quy đổi từ min-max, có skill lên tới hàng nghìn) nên\nClash giữa skill đã nhập và chưa nhập sẽ lệch Power cho tới khi nhập hết.
"""
from __future__ import annotations

from data import rien_kit, don_kit, qoh_don_kit, sword_rodion_kit

SKILL_POWER: dict[str, tuple] = {
    # --- solemn lament ---
    "Solemn Lament for the Living": (4, 6),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Goodbye Now, A Sorrow In You": (4, 3),  # 4 xu, thẻ thật Prydwen (thang x1)
    # --- ardor blossom ---
    "E.G.O - A.B.S. Activation": (4, 4),  # 3 xu, thẻ thật wiki.gg/Prydwen (thang x1)
    "Ignition": (3, 4),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Drawn by Flame": (5, 4),  # 3 xu, thẻ thật Prydwen (thang x1)
    # --- heishou pack adept ---
    "Clearing the Path, My Lord.": (4, 6),
    "Blinkstep": (3, 4),  # 2 xu, thẻ thật Prydwen (thang x1)
    "It Shall be Done.": (5, 4),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Traceless to Sight and Sound Alike.": (5, 4),  # 3 xu, thẻ thật Prydwen (thang x1)
    # --- talisman ---
    "Magnify Wound": (5, 5),  # 1 xu, thẻ thật Prydwen (thang x1)
    "Rupturing Talisman": (5, 6),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Proliferating Talismans": (4, 3),  # 3 xu, thẻ thật Prydwen (thang x1)
    # --- butler ---
    "Knocking": (3, 4),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Dusting": (4, 4),  # 3 xu, thẻ thật Prydwen (thang x1)
    "As Mistress Commands": (4, 3),  # 4 xu, thẻ thật Prydwen (thang x1)
    # --- contempt awe ---
    "Be Awed": (4, 6),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Cascading Gaze of Awe Underneath Contempt": (14, 14),  # 1 xu, thẻ thật Prydwen (thang x1)
    # --- ryoshu blade --- (thẻ thật: wiki.gg / Prydwen / limbusdeck, thang x1)
    "Tripleslash": (3, 3),  # 3 xu
    "Slay the Heavens - Tiansha": (16, 2),  # 1 xu
    "Inevitable Termination": (10, 4),  # 1 xu
    "Tripleslash - Echoshear": (4, 4),  # 3 xu (bot cũ ghi 2 xu, đã sửa)
    "Rend Space": (10, 12),  # 1 xu
    "Rend Space - Echoshear": (16, 1),  # 2 xu
    "Rend Space - String Connection": (14, 3),  # 2 xu
    # --- the thumb nursefather - rodion --- (thẻ thật: Prydwen / limbusdeck / wiki.gg, thang x1)
    "Colpi di Taglio": (3, 4),  # 2 xu
    "Sezionatura di Coniglio": (4, 4),  # 2 xu
    "I'll Gladly Blast a Hole Through Ya": (4, 4),  # 3 xu
    "Sezionatura di Cervo": (4, 4),  # 3 xu
    "Sezionatura di Elefante": (4, 3),  # 4 xu
    "Disposal": (5, 3),  # 5 xu
    # --- priest ---
    # ✅ Tra Prydwen (The Priest of La Manchaland Gregor): thẻ thật = Skill Power 3, 2 xu, Coin Power 4.
    # Số xu trong identities.py đã sửa 1 -> 2.
    "Sacrifice for the Family": (3, 4),  # thẻ thật, 2 xu (đã sửa số xu trong identities.py)
    # "Sacrifice for the Family": (7, 11),  # 1 xu, hiện 7-18
    # "Suffocating Guilt": (10, 5),  # 2 xu, hiện 10-20
    # ✅ Tra Prydwen: thẻ thật = Skill Power 5, 3 xu, Coin Power 4. Số xu trong identities.py đã sửa 4 -> 3.
    "The Unforgivable Sin": (5, 4),  # thẻ thật, 3 xu (đã sửa số xu trong identities.py)
    # "The Unforgivable Sin": (28, 0),  # 4 xu, hiện 28-30
    # --- sancho ---
    "Let All Blossom Free": (4, 6),  # 2 xu, wiki.gg (Line 5 Station 9), thang x1; 2 skill còn lại của Sancho chưa tra được
    # "Laughters Will Subside": (3, 13),  # 1 xu, hiện 3-16 -- KHÔNG tìm thấy tên này trên bất kỳ nguồn thẻ nào (xem ghi chú Sancho)
    "Enough is Enough": (3, 4),  # 2 xu, thẻ thật Prydwen/wiki.gg (thang x1)
    "I Shall Impale": (5, 4),  # 3 xu, thẻ thật Prydwen/soshage (thang x1; base roll 17 = 5 + 3x4)
    # --- the black silence ---
    # --- the index nursefather - rien ---
    # "With Tempered Secret, Cut the Form": (12, 3),  # 4 xu, hiện 12-24
    # "Stab the Silence's Heart": (12, 3),  # 4 xu, hiện 12-24
    # "Destroy the Sound": (12, 3),  # 4 xu, hiện 12-24
    "Furioso-Replica": (5, 1, ["unbreakable"] * 9),  # 9 lượt tung Unbreakable, số boss 5/+1 (rien_kit ghi đè dòng này khi nạp)
    # "Destroy the Sound, Crush Flat the Thought": (15, 4),  # 4 xu, hiện 15-30
    # "Stab the Heart of Silence, Penetrate the Memory": (15, 4),  # 4 xu, hiện 15-30
    # (trùng tên, bỏ qua) "With Tempered Secret, Cut the Form"
    # "Furioso [Crescendo]": (25, 5),  # 5 xu, hiện 25-50
    # "Furioso [Lacrimosa-Crescendo]": (30, 6),  # 5 xu, hiện 30-60
    # --- shi faust ---
    "Cleave": (4, 4),  # 2 xu, thẻ thật Prydwen (thang x1)
    "Positioning Maneuver": (4, 4),  # 3 xu, thẻ thật Prydwen (thang x1)
    "Glimmering Bow": (4, 3),  # 4 xu, thẻ thật Prydwen (thang x1)
    # (trùng tên, bỏ qua) "Positioning Maneuver"
    "Bow's Glimmer [閃弓]": (4, 4),  # 1 xu, thẻ thật Prydwen (thang x1)
    # --- angelica ---
    # (trùng tên, bỏ qua) "Allas Workshop"
    # (trùng tên, bỏ qua) "Atelier Logic"
    # (trùng tên, bỏ qua) "Wheels Industry"
    # --- mortenax blade ---
    # --- Black Silence / Angelica / Mortenax / Distortion / Combo / Bygone (số tự đặt, thang Limbus) ---
    "Combo: Zelkova Workshop": (5, 5),
    "Combo: Allas Workshop": (6, 6),
    "Combo: Atelier Logic": (13, 13),
    "Frenzy": (5, 4),
    "Fury": (5, 4),
    "Waltz In Black": (5, 5),
    "Dark Bond": (4, 4),
    "Ashen Bond": (6, 5),
    "Unstable Bond": (10, 10),
    "Vigilant Stand": (4, 4),
    "Rage": (4, 3),
    "Sorrow": (5, 4),
    "Void": (5, 4),
    "Scream": (6, 6),
    "Conflict": (4, 3),
    "Agony": (5, 5),
    "Durandal": (4, 4),
    "Crystal Atelier": (10, 10),
    "Furioso": (16, 14, ["unbreakable"]),
    "Old Boys Workshop": (8, 8),
    "Zelkova Workshop": (5, 3),
    "Ranga Workshop": (5, 4),
    "Atelier Logic": (12, 12),
    "Allas Workshop": (10, 10),
    "Wheels Industry": (14, 14, ["unbreakable"]),
    "Memory - Dawn Office": (10, 10),
    "Memory - Liu Association": (6, 5),
    "Memory - The Blue Reverberation": (6, 6),
    "Memory - Yun's Office": (8, 8),
    "Memory - Zwei Association": (5, 5),
    "Memory - The Purple Tear": (7, 7),
    "Memory - Love Town": (4, 4),
    "Memory - Shi Association": (6, 6),
    "Memory - Hana Association": (6, 5),
    "Learn": (14, 2),
    "Mook Workshop": (8, 8),
    "Flame Charge": (8, 8),
    "Sword Dance": (4, 4),
    "Blood Feast": (6, 6),
    "A Rain of Blades Seals Fate": (5, 5),
    "FACE ME": (0, 0),
}

# Rien: 13 skill theo thẻ wiki (Base/Coin/loại xu) — nguồn data/rien_kit.py. Furioso-Replica giữ dòng riêng ở trên.
SKILL_POWER.update(rien_kit.skill_power_entries())

# Don Quixote [Index Proxy]: 6 skill + 2 Defense theo thẻ wiki (data/don_kit.py). 3-1 đổi Unbreakable lúc chạy (profile_override).
SKILL_POWER.update(don_kit.skill_power_entries())

# Lobotomy E.G.O::In the Name of Love and Hate Don Quixote: 6 skill + Rapid Chant theo thẻ wiki (data/qoh_don_kit.py). Coin Power có thể ÂM.
SKILL_POWER.update(qoh_don_kit.skill_power_entries())

# Lobotomy E.G.O::The Sword Sharpened with Tears Rodion: 6 skill + 2 Defense theo thẻ wiki (data/sword_rodion_kit.py). Coin Power ÂM ở dạng Despair.
SKILL_POWER.update(sword_rodion_kit.skill_power_entries())

# Garion: số tự thiết kế, xem data/garion_kit.py
from data import garion_kit
SKILL_POWER.update(garion_kit.skill_power_entries())
from data import vergilius_kit
SKILL_POWER.update(vergilius_kit.skill_power_entries())

# Kali
from data import kali_kit
SKILL_POWER.update(kali_kit.skill_power_entries())
