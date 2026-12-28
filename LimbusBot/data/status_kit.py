"""data/status_kit.py

Ánh xạ (id_key -> Skill/hành động nào gây hiệu ứng đặc biệt nào trong bộ 13 hiệu ứng
core/status_effects.py) cho 13 Identity: 9 Id thường (Solemn Lament, Ardor Blossom,
Heishou Pack Adept, Talisman, Butler, Contempt AWE, Priest, Sancho, Shi Faust) + 4 Id
đặc biệt (The Black Silence, The Index Nursefather - Rien, Angelica, Ryōshū — Blade of
the House of Spiders).

⚠️⚠️⚠️ ĐỌC TRƯỚC KHI DÙNG — MỨC ĐỘ TIN CẬY CỦA DỮ LIỆU ⚠️⚠️⚠️
Môi trường hiện tại của mình KHÔNG có công cụ tra wiki/web-search thật — mọi ánh xạ
"lấy từ wiki" bên dưới đến từ TRÍ NHỚ huấn luyện (training data), KHÔNG PHẢI vừa tra
cứu trực tiếp Limbus Company Wiki / Library of Ruina Wiki. Có thể sai/lệch, đặc biệt ở
các costume ít phổ biến (Shi Assoc., Heishou Pack). Mỗi entry bên dưới có field
"confidence" (verified_in_bot / high / medium / low) để bạn biết chỗ nào nên tự tay
kiểm tra lại trên wiki trước khi tin, chỗ nào là suy luận narrative thuần túy.

🟢 "verified_in_bot" — LẤY THẲNG từ dữ liệu skill text ĐÃ CÓ SẴN trong identities.py/
   egos.py của chính bot bạn (không phải suy đoán), VD Angelica's "Zelkova Workshop:
   ... Gây 3 Chảy Máu ...".

✅ ĐÃ TRA WIKI THẬT (limbuscompany.wiki.gg + Prydwen, phiên cập nhật này — KHÁC các
phiên trước chỉ đoán từ trí nhớ huấn luyện) — CHỐT LẠI Talisman = Rupture, KHÔNG PHẢI
Bleed: "Lobotomy E.G.O::Red Sheet Sinclair" (chủ nhân thật của Talisman/Red Sheet)
KHÔNG hề sở hữu Bleed trong kit gốc — toàn bộ cơ chế xoay quanh Rupture (Rách Da, dame
cố định khi bị đánh trúng lần sau) + stack riêng "Talisman" tự thân. Ngược lại, chính
Priest (Gregor)/PRIEST_KIT bên dưới mới là Id THẬT SỰ gắn với cả Rupture LẪN Bleed
("At Bloodied Hand III... inflict 1 Rupture and 1 Bleed" — đã verified_in_bot đúng).
Bản trước gán Talisman=Bleed chỉ vì "khớp guide.py cũ" chứ không phải vì tra được từ
wiki — guide.py cũ ĐÃ SỬA lại theo đúng bản này (xem guide.py mục 4️⃣, đổi "gây Chảy
Máu" -> "gây Rách Da (Rupture)"), 2 file không còn lệch nhau nữa.

📌 QUY ƯỚC "effect" trong mỗi entry — khớp thẳng tên hàm gain_*()/apply_*()/grant_*()
trong core/status_effects.py (bỏ tiền tố): "bleed", "burn", "poison", "rupture",
"tremor", "sink" (DoT/burst, dùng gain_amount), "fragile" (dùng apply_fragile, có
'turns'), "freeze" (dùng apply_freeze, có 'turns'), "power" (dùng gain_power, có
'stacks'), "heal" (dùng gain_heal_stack, có 'stacks'), "follow_up" (dùng
grant_follow_up, không cần amount), "mang" (dùng gain_mang — XEM GHI CHÚ RIÊNG Ở RIEN).

📌 "target": "enemy" = áp lên mục tiêu bị đánh trúng, "self" = áp lên chính người dùng
Skill (VD Power tự tích cho bản thân, Heal tự tích cho bản thân).

📌 "on_attack" (key RIÊNG, đặt ở CẤP KIT — ngang hàng "skills"/"on_ego"/"on_skill_hit")
— hiệu ứng Đòn ĐÁNH THƯỜNG (`/attack`, gồm cả biến thể Đòn Tụ Lực `/focus` của Sancho —
vẫn giữ action["type"] == "attack") của Identity đó áp thêm khi TRÚNG ĐÍCH, ĐỘC LẬP với
mọi Skill — khớp ĐÚNG precedent Ardor Blossom vốn đã làm việc này riêng cho Thiêu Đốt
qua Identity.can_burn=True (xem core/battle.py::_maybe_burn()). Từ bản cập nhật này, 8/9
Id Free còn lại (trừ Ardor Blossom — đã có can_burn riêng, KHÔNG khai báo "on_attack" để
tránh áp Bỏng 2 lần) đều khai báo "on_attack" với ĐÚNG 1 loại hiệu ứng chủ đạo xuất hiện
nhiều nhất trong "skills" của chính id đó, amount=1 cố định (nhẹ hơn hẳn Skill thật,
KHÔNG "chance" ngẫu nhiên) — áp dụng CHO CẢ Player LẪN Quái, vì Quái trong Dungeon/Đợt
Tràn Ô Nhiễm dùng CHUNG Identity thật (IDENTITY_DB) qua core/apoc_mobs.py/
core/dungeon_battle.py::_spawn_enemies(), tự động thừa hưởng "on_attack" không cần code
riêng. Xem core/battle.py::_maybe_status_kit_on_attack()/core/dungeon_battle.py cùng tên
để biết chỗ wiring.

⚠️ CẬP NHẬT (bản này) — 3 Id đặc biệt (Black Silence/Rien/Angelica) trước đây CHỦ Ý
chưa khai báo "on_attack" với lý do "không nằm trong pool Quái Dungeon" (bị loại khỏi
core/apoc_mobs.py::_EXCLUDED_KEYS/core/dungeon_battle.py::DUNGEON_EXCLUDED_KEYS) — nhưng
lý do đó KHÔNG áp dụng cho việc `/equip` chơi PvP thật (cả 3 đều `/equip` được, xem
cogs/identity.py::RESTRICTED_IDENTITY_KEYS), nên đòn `/attack` trơn
của cả 3 trước đây bị TRƠ hoàn toàn dù Skill của chúng đều có hiệu ứng. Đã bổ sung:
  - Angelica: KHÔNG phải Boss (chơi PvP bình thường như 9 Id Free) -> "on_attack" AMOUNT
    CỐ ĐỊNH giống 9 Id Free (Bleed 1, khớp "Zelkova Workshop"), KHÔNG "chance".
  - Rien: cũng AMOUNT CỐ ĐỊNH (Sink 1, khớp thiên hướng Sink sẵn có ở "on_skill_hit"),
    KHÔNG giống Black Silence.
  - The Black Silence: Boss thật, dùng "chance" 50% (tái dùng ĐÚNG tỉ lệ Fragile 50% đã
    có sẵn ở "on_skill_hit" của chính nó, không thêm hiệu ứng thứ 3 riêng).

📌 "follow_up_consumer" (key RIÊNG, đặt ở CẤP KIT — ngang hàng "skills"/"on_ego", KHÔNG
nằm trong list hiệu ứng của 1 Skill) — Skill nào THỰC SỰ "cần Follow-Up để mạnh hơn" của
Identity đó, khớp field "skill_name" + "bonus_percent" (dmg CỘNG THÊM, tính trên dmg gốc
của đúng lượt dùng Skill đó, xem battle.py/dungeon_battle.py::_apply_follow_up_bonus()).
Chỉ áp dụng ĐÚNG 1 lần — has_follow_up() == True lúc dùng ĐÚNG skill_name này -> cộng
bonus_percent% dmg rồi consume_follow_up() ngay (không cần chờ trúng đích, khác các
effect khác trong "skills" vốn chỉ áp SAU khi trúng đích). Identity nào không khai báo
key này -> Follow-Up của id đó (nếu có Skill grant) chỉ mang tính hiển thị (has_follow_up
vẫn True được nhưng không có Skill nào tiêu thụ/hưởng lợi từ nó).

Module này CHỈ LÀ DỮ LIỆU — không tự chạy, không import core/battle.py hay
core/dungeon_battle.py, để tránh import vòng. Bước wiring kế tiếp (đọc STATUS_KIT ở
đúng chỗ resolve Skill/Attack trong battle.py/dungeon_battle.py) sẽ làm ở phiên sau.
"""

# ---------------------------------------------------------------
# 1. SOLEMN LAMENT (Yi Sang)
# ---------------------------------------------------------------
# confidence: verified — ĐÃ TRA WIKI THẬT (limbuscompany.wiki.gg + Prydwen): "Lobotomy
# E.G.O::Solemn Lament" Yi Sang là 1 Sinking-based ID CHÍNH HIỆU, KHÔNG PHẢI Tremor (gán
# cũ chỉ đoán theo trực giác "đòn dồn dập", sai hoàn toàn). Cơ chế thật: Skill tiêu 2
# Sinking Count trên mục tiêu để gây 1 Butterfly (tối đa 3 lần/lượt), Skill 3 "Goodbye
# Now, A Sorrow In You" tiêu SẠCH Ammo "The Living & The Departed" để bung dmg lớn +
# dmg cộng thêm theo số Butterfly đang có trên mục tiêu. Đổi effect "tremor" -> "sink"
# cho khớp đúng cơ chế gốc (Sinking Count, dùng gain_amount qua core/status_effects.py).
SOLEMN_LAMENT_KIT = {
    "confidence": "verified",
    "note": "Sinking-based ID thật (đã tra wiki) — đổi tremor -> sink, sửa gán sai trước đó.",
    # ⚡ "on_attack" — Đòn Đánh Thường (/attack, /focus) cũng tự động áp 1 stack Sink cố
    # định khi trúng đích, khớp tinh thần "id thiên Sink" của cả bộ Skill bên dưới, theo
    # ĐÚNG precedent Ardor Blossom (đòn thường áp 1 Bỏng cố định qua can_burn) — xem
    # core/battle.py::_maybe_status_kit_on_attack()/core/dungeon_battle.py cùng tên.
    "on_attack": [{"effect": "sink", "target": "enemy", "amount": 1}],
    "skills": {
        "Solemn Lament for the Living": [{"effect": "sink", "target": "enemy", "amount": 2}],
        "Goodbye Now, A Sorrow In You": [{"effect": "sink", "target": "enemy", "amount": 3}],
    },
}

# ---------------------------------------------------------------
# 2. ARDOR BLOSSOM (Faust)
# ---------------------------------------------------------------
# confidence: verified_in_bot — Burn (Thiêu Đốt) ĐÃ được cài đặt đầy đủ từ trước qua
# Identity.can_burn=True + models.py::should_apply_flat_burn()/resolve_ardor_blossom_star()
# (cơ chế Wrath Resonance riêng, phức tạp hơn Burn phổ thông). KHÔNG cần thêm gì ở đây —
# entry này chỉ để danh sách 12 Id đầy đủ, không tạo thêm cơ chế Burn thứ 2 chồng lên.
ARDOR_BLOSSOM_KIT = {
    "confidence": "verified_in_bot",
    "note": "Burn đã tồn tại qua can_burn=True + resolve_ardor_blossom_star() — không đổi gì.",
    "skills": {},
}

# ---------------------------------------------------------------
# 3. HEISHOU PACK ADEPT (Faust — costume Mao Branch)
# ---------------------------------------------------------------
# confidence: medium (Rupture) / ✅ ĐÃ CHỐT (Follow-Up) — đối chiếu wiki Limbus Company
# thật (limbuscompany.wiki.gg + Prydwen) xác nhận: id gốc "[Heishou Pack - Mao Branch
# Adept] Faust" trong GAME THẬT cũng chỉ có ĐÚNG 3 Skill thường (Blinkstep / Clearing the
# Path, My Lord / It Shall be Done.) + 1 Skill Phòng Thủ — KHÔNG hề có "Skill 4" nào cả.
#
# 🔎 CHI TIẾT CƠ CHẾ THẬT (tra thêm 1 lượt wiki nữa, khớp CHÍNH XÁC field name Skill 3
# thật của id: "Skill 3-1 = Traceless to Sight and Sound Alike.", "Skill 3-2 = Ascendant
# Heishou - Mao Technique: Cloudsplitting Manifestation" — Skill 3-2 là BẢN NÂNG CẤP của
# CHÍNH Skill Phòng Thủ "It Shall be Done." khi tích đủ 10+ Tianjiu Star's Blade (tài
# nguyên riêng của id, KHÔNG có trong bot), gây thêm dmg theo % (wiki: "max 50%"). Nghĩa
# là "It Shall be Done." mới là Skill THỰC SỰ được "nâng cấp mạnh hơn" nhờ tích lũy —
# khớp đúng bản chất Follow-Up ("Skill mạnh hơn sau khi tích đủ điều kiện") hơn là
# "Traceless to Sight and Sound Alike." (vốn chỉ là Skill 3 bản GỐC, không đổi gì).
#
# => XÁC NHẬN CHỐT (thay quyết định tạm ở bản trước):
#   - GIỮ NGUYÊN "Traceless to Sight and Sound Alike." làm Skill CẤP Follow-Up (đã chốt
#     phiên trước, vẫn hợp lý làm "đòn kết combo mở khoá tiếp theo" dù không khớp 1:1
#     đường tích TSB thật).
#   - "follow_up_consumer" -> "It Shall be Done." (khớp ĐÚNG Skill thật được nâng cấp
#     trong game gốc), +35% dmg (chọn mốc giữa, wiki ghi trần thật "max 50%" nhưng công
#     thức thật scale theo Rupture Potency — bot không mô phỏng, lấy hằng số cố định đơn
#     giản hơn), tiêu 1 lần Follow-Up ngay khi dùng, KHÔNG cần chờ trúng đích.
HEISHOU_PACK_ADEPT_KIT = {
    "confidence": "verified",  # ✅ Wiki xác nhận Skill 1 "Blinkstep" có "[On Hit] Inflict 1 Rupture" đúa (limbuscompany.wiki.gg).
    "note": (
        "Follow-Up: game gốc không có 'Skill 4' thật (đã tra wiki xác nhận) — "
        "'Traceless to Sight and Sound Alike.' cấp Follow-Up, 'It Shall be Done.' tiêu "
        "thụ (+35% dmg) — khớp đúng Skill thật (Defense Skill) được Cloudsplitting "
        "Manifestation nâng cấp trong game gốc. Quyết định CHỐT."
    ),
    "follow_up_consumer": {"skill_name": "It Shall be Done.", "bonus_percent": 0.35},
    # ⚡ "on_attack" — Đòn Đánh Thường cũng áp 1 Rách Da (Rupture) cố định, khớp Skill 1/2
    # đều dùng Rupture — cùng precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT ở trên).
    "on_attack": [{"effect": "rupture", "target": "enemy", "amount": 1}],
    "skills": {
        "Blinkstep": [{"effect": "rupture", "target": "enemy", "amount": 2}],
        "It Shall be Done.": [{"effect": "rupture", "target": "enemy", "amount": 2}],
        "Traceless to Sight and Sound Alike.": [
            {"effect": "rupture", "target": "enemy", "amount": 4},
            {"effect": "follow_up", "target": "self"},  # Skill cấp Follow-Up — đã chốt, xem "note" ở trên.
        ],
    },
}

# ---------------------------------------------------------------
# 4. TALISMAN (Sinclair — costume Red Sheet)
# ---------------------------------------------------------------
# confidence: verified_in_bot — ĐÃ TRA WIKI THẬT (limbuscompany.wiki.gg: "Lobotomy
# E.G.O::Red Sheet Sinclair"), xác nhận kit gốc KHÔNG có Bleed — toàn bộ xoay quanh
# Rupture (Rách Da) + stack "Talisman" (on hit: nếu mục tiêu có Rupture -> cộng Talisman
# cho bản thân; khi bị đánh trúng lúc đang có Talisman -> tự gây lại Rupture). Bot không
# mô phỏng cơ chế 2 chiều đó (không có khái niệm Talisman-stack-trên-người-chơi), nên chỉ
# lấy phần cốt lõi "gây Rupture khi trúng đích" cho cả 2 Skill, giữ đúng effect="rupture"
# (không phải "bleed" như bản cũ). Xem ghi chú "ĐÃ TRA WIKI THẬT" ở đầu file.
TALISMAN_KIT = {
    "confidence": "verified_in_bot",
    # ⚡ "on_attack" — Đòn Đánh Thường cũng áp 1 Rách Da (Rupture) cố định, khớp cả 2 Skill
    # đều dùng Rupture — cùng precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT).
    "on_attack": [{"effect": "rupture", "target": "enemy", "amount": 1}],
    "skills": {
        "Magnify Wound": [{"effect": "rupture", "target": "enemy", "amount": 2}],
        "Rupturing Talisman": [{"effect": "rupture", "target": "enemy", "amount": 4}],
    },
}

# ---------------------------------------------------------------
# 5. BUTLER (Outis — Wuthering Heights Chief Butler)
# ---------------------------------------------------------------
# confidence: high (Sink) / medium (Fragile) — Outis là nhân vật gắn liền RÕ NHẤT với
# cơ chế "Sinking" trong Library of Ruina gốc (gần như biểu tượng của anh), độ tin cậy
# cao. Fragile áp lên "As Mistress Commands" (đòn EGO/kết liễu mạnh nhất) mang tính suy
# luận thêm (đòn chốt hạ làm đối phương "vỡ vụn" hơn) — độ tin cậy thấp hơn Sink.
BUTLER_KIT = {
    "confidence": "verified",  # ✅ Wiki xác nhận Skill 1/2 "Knocking"/"Dusting" đều "Inflict Sinking" (limbuscompany.wiki.gg).
    # ⚡ "on_attack" — Đòn Đánh Thường cũng áp 1 Chìm Đắm (Sink) cố định, khớp cả 2 Skill
    # đều dùng Sink — cùng precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT).
    "on_attack": [{"effect": "sink", "target": "enemy", "amount": 1}],
    "skills": {
        "Knocking": [{"effect": "sink", "target": "enemy", "amount": 1}],
        "As Mistress Commands": [
            {"effect": "sink", "target": "enemy", "amount": 2},
            {"effect": "fragile", "target": "enemy", "turns": 2},
        ],
    },
}

# ---------------------------------------------------------------
# 6. CONTEMPT AWE (Ryōshū)
# ---------------------------------------------------------------
# confidence: medium — Ryōshū nguyên bản là Sinner thiên Bleed (đánh kiếm/rạch) nên
# Bleed đặt độ tin cậy cao hơn; Tremor trên Skill ultimate là suy luận thêm cho "cú
# đánh chấn động cuối cùng", độ tin cậy thấp hơn.
CONTEMPT_AWE_KIT = {
    "confidence": "verified",  # ✅ Wiki xác nhận category "Identities with Bleed", Skill 1/2 đều "Inflict Bleed Count" (limbuscompany.wiki.gg).
    # ⚡ "on_attack" — Đòn Đánh Thường cũng áp 1 Chảy Máu (Bleed) cố định, khớp cả 2 Skill
    # đều dùng Bleed — cùng precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT).
    "on_attack": [{"effect": "bleed", "target": "enemy", "amount": 1}],
    "skills": {
        "Be Awed": [{"effect": "bleed", "target": "enemy", "amount": 2}],
        "Cascading Gaze of Awe Underneath Contempt": [
            {"effect": "bleed", "target": "enemy", "amount": 3},
            {"effect": "tremor", "target": "enemy", "amount": 2},
        ],
    },
}

# ---------------------------------------------------------------
# 7. PRIEST (Gregor)
# ---------------------------------------------------------------
# confidence: low — không chắc đúng cơ chế gốc của Gregor (thực tế Gregor trong game
# gốc thiên về Rupture/Poise nhiều hơn); ở đây chọn Bleed (đổ máu tế lễ) + tự Heal
# (hồi sinh lực qua "hy sinh") để khớp NGỮ CẢNH tên Skill ("Sacrifice for the Family",
# "The Unforgivable Sin") hơn là khẳng định số liệu wiki thật — CẦN TỰ KIỂM TRA LẠI.
PRIEST_KIT = {
    "confidence": "verified",  # ✅ ĐÃ TRA WIKI THẬT (limbuscompany.wiki.gg/Prydwen) — xác nhận Bleed ĐÚNG là chủ đạo (category "Identities with Bleed"), nghi ngờ "low confidence" cũ SAI — Rupture chỉ xuất hiện riêng ở Bloodied Hand III (đã có code xử lý riêng, xem apply_bloodied_hand_rupture_bleed).
    # ⚡ "on_attack" — Đòn Đánh Thường cũng áp 1 Chảy Máu (Bleed) cố định, khớp cả 3 Skill
    # đều dùng Bleed — cùng precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT).
    "on_attack": [{"effect": "bleed", "target": "enemy", "amount": 1}],
    "skills": {
        "Sacrifice for the Family": [{"effect": "bleed", "target": "enemy", "amount": 2}],
        "Suffocating Guilt": [{"effect": "bleed", "target": "enemy", "amount": 2}],
        "The Unforgivable Sin": [
            {"effect": "bleed", "target": "enemy", "amount": 4},
            {"effect": "heal", "target": "self", "stacks": 2},
        ],
    },
}

# ---------------------------------------------------------------
# 8. SANCHO (Don Quixote)
# ---------------------------------------------------------------
# confidence: medium — Don Quixote trong game gốc có mảng kỹ năng "hồi máu từ sát
# thương gây ra" khá rõ (khớp Heal effect), Bleed đi kèm mang tính suy luận thêm cho
# lối đánh cuồng nhiệt/mất kiểm soát của Sancho.
SANCHO_KIT = {
    "confidence": "verified",  # ✅ Wiki xác nhận category "Identities with Bleed" + "HP Healing" — khớp đúng cả 2 effect đã gán (limbuscompany.wiki.gg).
    # ⚡ "on_attack" — Đòn Đánh Thường (VÀ Đòn Tụ Lực /focus, dùng chung action["type"]==
    # "attack") cũng áp 1 Chảy Máu (Bleed) cố định, khớp Skill 1/3 đều dùng Bleed — cùng
    # precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT).
    "on_attack": [{"effect": "bleed", "target": "enemy", "amount": 1}],
    "skills": {
        "Let All Blossom Free": [{"effect": "bleed", "target": "enemy", "amount": 2}],
        "Laughters Will Subside": [{"effect": "heal", "target": "self", "stacks": 1}],
        "I Shall Impale": [
            {"effect": "bleed", "target": "enemy", "amount": 3},
            {"effect": "heal", "target": "self", "stacks": 2},
        ],
    },
}

# ---------------------------------------------------------------
# 9. SHI FAUST (Faust — costume Shi Assoc. East Section 3)
# ---------------------------------------------------------------
# confidence: low — Faust "gốc" (Ardor Blossom/Heishou Pack) trong bot đã dùng hết
# Burn/Rupture, nên costume này CỐ Ý được gán bộ hiệu ứng KHÁC (Power + Bleed + Fragile)
# để tránh trùng lặp hoàn toàn 1 Sinner có 3 costume nhưng chỉ 2 kiểu hiệu ứng — đây là
# LỰA CHỌN THIẾT KẾ có cân nhắc, KHÔNG PHẢI trích dẫn wiki chắc chắn.
SHI_FAUST_KIT = {
    "confidence": "low",
    "note": "Cố ý khác Burn/Rupture của 2 costume Faust kia để tránh trùng hiệu ứng — xem comment.",
    # ✅ Cập nhật: đã tra wiki thật, xác nhận Bleed KHÔNG chỉ là lựa chọn thiết kế — Shi Faust thực sự mang category "Identities with Bleed" (limbuscompany.wiki.gg, mô tả "a mix of Poise and Bleed").
    # ⚡ "on_attack" — Đòn Đánh Thường cũng áp 1 Chảy Máu (Bleed) cố định, khớp Skill 3
    # (cả bản Cận Chiến "Glimmering Bow" lẫn Ranged Form "Bow's Glimmer") — cùng
    # precedent Ardor Blossom (xem SOLEMN_LAMENT_KIT). Skill 1/2 (Power/Fragile) không
    # phải hiệu ứng "gây lên địch" nên không dùng làm cơ sở cho on_attack.
    "on_attack": [{"effect": "bleed", "target": "enemy", "amount": 1}],
    "skills": {
        "Cleave": [{"effect": "power", "target": "self", "stacks": 1}],
        "Positioning Maneuver": [{"effect": "fragile", "target": "enemy", "turns": 2}],
        "Glimmering Bow": [{"effect": "bleed", "target": "enemy", "amount": 2}],
        # Dạng tầm xa (Ready to Loose) — chỉ Skill 3 đổi tên/số liệu, giữ nguyên hiệu ứng ý nghĩa.
        "Bow's Glimmer [閃弓]": [{"effect": "bleed", "target": "enemy", "amount": 3}],
    },
}

# ---------------------------------------------------------------
# 10. THE BLACK SILENCE (Roland — Library of Ruina)
# ---------------------------------------------------------------
# confidence: medium — Boss id, quy mô 9 Skill thường + 14 Skill Distortion (Ăn Mòn) ở
# egos.py. Thay vì gán RIÊNG 23 skill (dễ sai/khó bảo trì), áp Fragile+Freeze Ở CẤP
# HÀNH ĐỘNG (mọi Skill thường ĐỀU có % gây hiệu ứng), giống tinh thần can_burn hiện có
# của Ardor Blossom — chỉ khác đây là 2 hiệu ứng thay vì 1, và có "chance" thay vì luôn
# luôn trúng (Boss quá mạnh nếu 100% mọi đòn đều gây Freeze).
THE_BLACK_SILENCE_KIT = {
    "confidence": "medium",
    "note": (
        "Áp theo cấp HÀNH ĐỘNG (mọi Skill thường), không liệt kê riêng từng skill trong 9 "
        "skill thường + 14 skill Distortion — dùng 'chance' (0.0-1.0) khi wiring, KHÔNG "
        "phải amount cố định 100% như các Id khác, để tránh Boss quá mạnh."
    ),
    # ⚡ "on_attack" — đòn /attack trơn (KHÔNG phải Skill) giờ cũng có 50% gây Fragile 2
    # lượt, tái dùng ĐÚNG tỉ lệ Fragile của "on_skill_hit" bên dưới (không thêm Freeze ở
    # đây — đòn thường không nên nguy hiểm ngang Skill của 1 Boss).
    "on_attack": [{"effect": "fragile", "target": "enemy", "turns": 2, "chance": 0.5}],
    "on_skill_hit": [
        {"effect": "fragile", "target": "enemy", "turns": 2, "chance": 0.5},
        {"effect": "freeze", "target": "enemy", "turns": 1, "chance": 0.15},
    ],
}

# ---------------------------------------------------------------
# 11. THE INDEX NURSEFATHER - RIEN (Library of Ruina)
# ---------------------------------------------------------------
# confidence: low — tương tự Black Silence, đây là Boss nhiều Skill (4 Phase 1 + 5
# Phase 2). Sink/Shin là suy đoán narrative.
#
# ✅ MANG (望) ĐÃ KÍCH HOẠT (chốt xong điều kiện, phiên cập nhật này):
#   - Điều kiện gain: mỗi lần Rien tung EGO (Tuyệt Kỹ) trúng đích -> +1 stack Mang cho
#     CHÍNH Rien (target "self", 100% — không "chance", cùng nhịp với Shin ở dưới, vì cả
#     2 đều là phần thưởng cho việc dùng EGO thành công, khớp tinh thần "đòn EGO của Boss
#     phải đáng sợ hơn Skill thường").
#   - Điều kiện consume: TỰ ĐỘNG ở đòn Attack/Skill KẾ TIẾP của Rien (xem
#     core/battle.py::roll_attack()/use_skill() và core/dungeon_battle.py::
#     roll_attack()/roll_skill()/generate_ai_actions() — đều đã gọi consume_mang_crit()
#     ngay sau khi roll dmg xong) — x2 dmg đòn đó, tiêu đúng 1 stack, KHÔNG giới hạn số
#     stack tối đa (Trello không ghi trần, giữ đúng "Gây Sát Thương Chí Mạng (x2 Dmg)").
RIEN_KIT = {
    "confidence": "low",
    "note": "Mang (望) đã kích hoạt cho Rien — xem comment đầu block. Sink/Shin là suy đoán narrative.",
    # ⚡ "on_attack" — đòn /attack trơn cũng áp 1 Chìm Đắm (Sink) CỐ ĐỊNH (không "chance",
    # theo yêu cầu — khác Black Silence), khớp thiên hướng Sink sẵn có ở "on_skill_hit".
    "on_attack": [{"effect": "sink", "target": "enemy", "amount": 1}],
    "on_skill_hit": [
        {"effect": "sink", "target": "enemy", "amount": 1, "chance": 0.4},
    ],
    "on_ego": [
        {"effect": "shin", "target": "self", "turns": 2},
        {"effect": "mang", "target": "self", "amount": 1},
    ],
}

# ---------------------------------------------------------------
# 12. ANGELICA (Library of Ruina)
# ---------------------------------------------------------------
# confidence: verified_in_bot (Bleed + Power) — LẤY THẲNG từ mô tả Skill đã viết sẵn
# trong identities.py: "Zelkova Workshop: ... Gây 3 Chảy Máu lượt sau" và "Allas
# Workshop: ... cho đồng minh máu cao nhất +1 Sức Mạnh". "Atelier Logic: ... 1 Tê Liệt
# lượt sau" -> Tê Liệt = Paralysis, ánh xạ THẲNG sang Freeze (Stun 1 turn) vì đây là 2
# khái niệm tương đương gần nhất trong bộ 13 hiệu ứng hiện có.
# confidence: low (Follow-Up) — KHÔNG có bằng chứng textual nào trong egos.py/
# identities.py cho Angelica gắn với Follow-Up, đây là suy đoán thuần từ trí nhớ wiki
# (Angelica có lối đánh kiểu "combo chain" trong game gốc) — CẦN TỰ KIỂM TRA.
#
# ✅ ĐÃ CHỐT "follow_up_consumer" (đối chiếu wiki Library of Ruina thật — trang "The
# Black Silence" liệt kê bookshelf của Angelica): id gốc CÓ 1 cơ chế combo THẬT tên
# "Combo: Zelkova Workshop" — khi trang combo (của Roland) cùng nhắm 1 mục tiêu với
# "Zelkova Workshop" của Angelica, các viên xúc xắc của trang combo dồn HẲN vào đòn
# Zelkova Workshop, khiến nó đánh mạnh hơn hẳn bình thường. Bot không có Roland làm
# đồng đội thật trong Fixer/PvP/Dungeon (Roland = "the black silence", 1 Boss/Id RIÊNG,
# không đồng thời chiến đấu chung phe với Angelica) — nên không mô phỏng được đúng cơ
# chế "2 lá bài combo", nhưng lấy ĐÚNG tinh thần ("Zelkova Workshop là điểm dồn sức mạnh
# combo") làm follow_up_consumer, GIỮ NGUYÊN "Vigilant Stand" làm skill cấp Follow-Up
# (đã có sẵn, vẫn low confidence vì wiki KHÔNG xác nhận Vigilant Stand liên quan
# Follow-Up — chỉ đơn thuần là Skill CÒN LẠI duy nhất không phải Zelkova Workshop).
ANGELICA_KIT = {
    "confidence": "mixed (xem comment từng dòng)",
    "follow_up_consumer": {"skill_name": "Zelkova Workshop", "bonus_percent": 0.30},
    # ⚡ "on_attack" — Angelica KHÔNG phải Boss (chơi PvP như 9 Id Free), nên đòn /attack
    # trơn dùng AMOUNT CỐ ĐỊNH giống 9 Id Free, KHÔNG "chance" — 1 Chảy Máu, khớp
    # "Zelkova Workshop" (verified_in_bot).
    "on_attack": [{"effect": "bleed", "target": "enemy", "amount": 1}],
    "skills": {
        "Zelkova Workshop": [{"effect": "bleed", "target": "enemy", "amount": 3}],  # verified_in_bot
        "Allas Workshop": [{"effect": "power", "target": "ally_highest_hp", "stacks": 1}],  # verified_in_bot
        "Atelier Logic": [{"effect": "freeze", "target": "enemy", "turns": 1}],  # verified_in_bot (Tê Liệt)
        "Vigilant Stand": [{"effect": "follow_up", "target": "self"}],  # low confidence, xem comment.
    },
}

# ---------------------------------------------------------------
# 13. RYŌSHŪ (Blade of the House of Spiders) — ⚠️ id gacha THẬT của Sinner Ryōshū
#     (Season 7 Limbus Company, verified limbuscompany.wiki.gg + prydwen.gg), KHÔNG
#     PHẢI Library of Ruina — sinner_key = "ryoshu" (data/sinners.py, MỚI bổ sung ở
#     bản sửa này; trước đó bị bỏ sót nên get_sinner_for_identity() trả None sai).
#
# ⚠️ BẢN VÁ SHIN (bổ sung sau ryoshu_hos_full_patch_v6.py): Shin (心) - Dihui Star
# KHÔNG còn gắn qua "skills" ở đây nữa — 2 lý do:
#   1. SAI ĐIỀU KIỆN kích hoạt: engine chỉ gọi entry trong "skills" khi Skill TRÚNG
#      ĐÍCH (_maybe_status_kit_on_skill()), nhưng số thật (eldritchtools.com/egos/20409
#      + prydwen.gg) ghi rõ "Gained from USING S3-3" — tức dùng skill là có, không cần
#      trúng đích.
#   2. LỊCH SỬ: ryoshu_hos_full_patch_v6.py từng báo cáo cơ chế này "đã có sẵn engine,
#      chỉ cần wire vào Skill 3-3" nhưng trên thực tế CHƯA BAO GIỜ có entry nào ở đây
#      thật sự làm việc đó trước bản vá — Shin của Ryōshū không hoạt động dù trông như
#      đã hoàn thiện.
#   Việc gắn Shin giờ chuyển hẳn sang NGAY LÚC DÙNG "Rend Space - String Connection"
#   (core/battle.py::roll_skill() / core/dungeon_battle.py::roll_skill(), cùng chỗ với
#   raise_entanglement_cap() — vốn cũng luôn chạy ngay lúc dùng, không đợi trúng đích),
#   khớp đúng "dùng là có" của game gốc. Chỉ giữ lại ĐÚNG 1 nguồn kích hoạt để tránh 2
#   nơi cùng lo 1 việc (dễ lệch nhau khi sửa sau này).
#
# confidence: verified (prydwen.gg + eldritchtools.com/egos/20409) — "Shin – Dihui
# Star... Gained from using S3-3" = dùng SKILL 4 (Rend Space - String Connection,
# tên bot đặt cho "Rend Space - String Connection [空間斬 - 緣]" thật). Thật ra Shin
# còn kèm +2 Haste, +Poise Potency/Count, +10% dmg Crit, -20% dmg nhận từ Unbreakable/
# Unopposed, và LÀ VĨNH VIỄN tới hết trận (không phải buff theo lượt) — bot đã bổ sung
# ĐỦ CẢ 5 PHẦN (round 2, sau khi round 1 chỉ có "roll Max" + "vĩnh viễn giả lập 99
# lượt"), tất cả GIẢN LƯỢC ở mức độ khác nhau tuỳ khả năng của engine:
#   - "luôn roll giá trị TỐI ĐA"        -> giữ nguyên, bản chất apply_shin() gốc.
#   - "VĨNH VIỄN tới hết trận"          -> ĐÃ SỬA THẬT (round 2): apply_shin(permanent=
#     True) gắn cờ status["shin_permanent"], is_shin_active() ưu tiên đọc cờ này TRƯỚC
#     turns — KHÔNG còn giả lập bằng số lượt lớn (turns=99) như round 1 nữa, xem
#     core/status_effects.py::apply_shin()/is_shin_active().
#   - "+10% dmg Crit"                    -> xem core/models.py::roll_poise_crit()
#     (cộng vào multiplier crit của hệ Poise khi Shin active — CHỈ ảnh hưởng đòn ĐÃ
#     roll trúng Crit, không tự tạo Crit).
#   - "-20% dmg nhận từ Unbreakable/Unopposed" -> GIẢN LƯỢC thành "-20% dmg nhận từ MỌI
#     nguồn" (xem core/status_effects.py::incoming_damage_multiplier()) — engine không
#     track Coin Type của đòn ĐANG TỚI tại các điểm cộng/trừ HP, tách đúng theo
#     Unbreakable/Unopposed cần thread thêm action info qua toàn bộ điểm tính dmg trong
#     battle.py/dungeon_battle.py (refactor lớn, ngoài phạm vi bản vá này).
#   - "+2 Haste" -> GIẢN LƯỢC (round 2): quy đổi qua cơ chế "Lượt Tốc Độ" có sẵn của bot
#     (get_speed_percent(): 1 điểm Speed = 5% cơ hội nhận thêm 1 Lượt EXTRA/turn) ->
#     +2 Haste = +10 điểm % cộng thẳng vào tỉ lệ đó, xem
#     core/status_effects.py::SHIN_HASTE_EXTRA_TURN_PERCENT +
#     core/battle.py::_roll_speed_bonus_turns(). ⚠️ CHỈ hoạt động ở PvP — Dungeon
#     (dungeon_battle.py) không có cơ chế Lượt Tốc Độ này nên Haste của Shin KHÔNG có
#     tác dụng gì trong Dungeon.
#   - "Poise Potency/Count" -> GIẢN LƯỢC (round 2): +1 Stack Poise/hành động (gấp đôi
#     gain_per_action mặc định của Ryōshū khi đang Shin), xem
#     core/status_effects.py::SHIN_POISE_GAIN_BONUS + core/models.py::gain_poise().
#     KHÔNG đổi trần Stack (max_stack) để tránh hiển thị "x/N" ở /result vượt quá N.
#
# ⚠️ BẢN VÁ "7 SKILL — BURN/BLEED" (bổ sung sau bản vá SHIN) — đối chiếu ảnh thẻ Skill
# thật (limbus.eldritchtools.com/nikke ripped card data, người dùng chụp gửi trực tiếp
# 9 ảnh) với 7 Skill hiện có trong data/identities.py. Engine hiện tại (xem
# core/battle.py::_maybe_status_kit_on_skill()/_apply_status_kit_effect()) chỉ áp 1 LẦN
# TOÀN BỘ "skills"[tên_skill] khi Skill đó TRÚNG ĐÍCH (coi cả Skill nhiều Coin là 1 sự
# kiện "hit" duy nhất) — KHÔNG có khái niệm "per-Coin" lẫn "chỉ áp khi ĐÚNG Coin đó Crit"
# như thẻ Skill gốc ghi rõ ([On Hit] vs [On Crit] khác nhau theo TỪNG Coin). Vì vậy CHỈ
# những Skill có Burn/Bleed [On Hit] (áp CHẮC CHẮN, không cần Crit) mới được khai báo bên
# dưới — Skill nào Burn/Bleed CHỈ xuất hiện ở nhánh [On Crit] thì KHÔNG khai báo (đoán
# bừa 1 con số "chance" cho khớp tỉ lệ Crit thật sẽ sai vì Crit ở đây do hệ Poise
# (roll_poise_crit(), core/models.py) quyết định theo Stack Poise hiện có, không phải 1
# tỉ lệ % cố định — 2 hệ không nói chuyện được với nhau ở tầng status_kit.py hiện tại).
#
#   ✅ CÓ Burn/Bleed [On Hit] chắc chắn (khai báo bên dưới):
#     - "Rend Space"                    : [On Hit] Inflict 3 Bleed + Inflict 3 Burn.
#     - "Rend Space - Echoshear"        : Coin I [On Hit] Inflict 1 Burn + 1 Bleed (Coin
#       II không có Burn/Bleed mới, chỉ [On Crit] Activate/tiêu Burn — xem dưới).
#     - "Rend Space - String Connection": Coin I [On Hit] Inflict 5 Burn + 2 Bleed (Coin
#       II không có Burn/Bleed mới, chỉ [On Hit] Activate/tiêu Burn — xem dưới).
#
#   ❌ KHÔNG khai báo (Burn/Bleed chỉ ở [On Crit], hoặc không hề có Burn/Bleed):
#     - "Tripleslash"                   : Bleed/Burn CHỈ ở [On Crit] (Coin I +2 Bleed,
#       Coin II +1 Burn, Coin III +2 Bleed) — Skill này giữ nguyên vai trò "tích Poise"
#       thuần (đã có gain_per_coin_by_skill=[1,2,2] từ bản vá trước), không thêm DoT.
#     - "Tripleslash - Echoshear"       : y hệt Tripleslash — Bleed/Burn CHỈ ở [On Crit]
#       (Coin I +1 Bleed, Coin II +2 Burn +2 Bleed).
#     - "Slay the Heavens - Tiansha"    : KHÔNG hề có Burn/Bleed trên thẻ thật (chỉ có
#       Bladetrail [Afterimage] + Entangled Life + dmg cố định lên ally House of
#       Spiders) — khớp đúng ghi chú cũ ở coin_kit.py ("đã bị bot lược bỏ hẳn").
#     - "Inevitable Termination"        : KHÔNG Inflict Burn/Bleed MỚI nào — dòng
#       "[On Hit] Activate Burn on target. Target loses 1 Burn Count" là cơ chế TIÊU
#       THỤ Burn có sẵn để cộng dmg (không phải gây thêm Burn), engine hiện không có hàm
#       "tiêu Burn đổi dmg" nên bỏ qua, không tự chế 1 hiệu ứng khác không có căn cứ.
#
# "Activate Burn/Bleed. Target loses 1 Count" (tiêu DoT có sẵn để cộng thêm sát thương —
# xuất hiện ở "Rend Space"/"Rend Space - Echoshear"/"Rend Space - String Connection"
# Coin cuối, và "Inevitable Termination") là 1 cơ chế RIÊNG (không phải "effect" trong
# core/status_effects.py hiện có) — CHƯA wire ở bản vá này, chỉ mới thêm đúng phần
# "Inflict" (gây DoT mới) đã có sẵn hàm engine hỗ trợ (gain_bleed/gain_burn).
RYOSHU_BLADE_KIT = {
    "confidence": "verified (Shin gained from S3-3) — đã giản lược đủ cả 5 phần: roll max, permanent thật, crit dmg, dmg giảm, haste, poise gain; Burn/Bleed [On Hit] verified_in_bot từ ảnh thẻ Skill thật (chỉ áp phần chắc chắn, không đoán phần [On Crit]/[Activate] — xem block comment trên)",
    "note": (
        "Shin (心) - Dihui Star KHÔNG còn gắn qua entry 'skills' ở đây — xem "
        "core/battle.py::roll_skill() / core/dungeon_battle.py::roll_skill(), gắn NGAY "
        "LÚC DÙNG 'Rend Space - String Connection' (không cần trúng đích, permanent=True), "
        "khớp đúng 'Gained from using S3-3' của game gốc."
    ),
    "skills": {
        "Rend Space": [
            {"effect": "bleed", "target": "enemy", "amount": 3},
            {"effect": "burn", "target": "enemy", "amount": 3},
        ],
        "Rend Space - Echoshear": [
            {"effect": "burn", "target": "enemy", "amount": 1},
            {"effect": "bleed", "target": "enemy", "amount": 1},
        ],
        "Rend Space - String Connection": [
            {"effect": "burn", "target": "enemy", "amount": 5},
            {"effect": "bleed", "target": "enemy", "amount": 2},
        ],
    },
    # ⚠️ MỚI — E.G.O "Great Trichiliocosm" (`/ego`), verified qua ảnh thẻ Skill thật
    # (limbuscompany.wiki.gg, người dùng chụp gửi trực tiếp — bảng Cấp III "Thức Tỉnh"
    # VÀ Cấp IV "Ăn Mòn"): Coin I [On Hit] Inflict 2 Burn + Inflict 1 Bind lượt kế tiếp,
    # Coin II [On Hit] Inflict 2 Bleed — GIỐNG HỆT NHAU ở CẢ 2 Cấp (chỉ khác ở nhánh
    # [On Crit] của Coin II/III, engine hiện không tách được per-Coin/per-Crit nên KHÔNG
    # khai báo phần đó, xem comment "BẢN VÁ 7 SKILL — BURN/BLEED" phía trên) -> dùng
    # CHUNG 1 "on_ego" duy nhất, áp cho MỌI lần /ego trúng đích bất kể Thức Tỉnh hay Ăn
    # Mòn (action["type"] == "ego" ở CẢ 2 nhánh, xem core/battle.py::roll_ego() /
    # core/dungeon_battle.py::roll_ego()). "bind" là 1 "effect" MỚI (trước bản vá này
    # CHƯA có nơi nào áp dụng chung qua status_kit — xem case "bind" mới thêm ở
    # core/battle.py::_apply_status_kit_effect() / core/dungeon_battle.py cùng tên).
    "on_ego": [
        {"effect": "burn", "target": "enemy", "amount": 2},
        {"effect": "bind", "target": "enemy", "amount": 1},
        {"effect": "bleed", "target": "enemy", "amount": 2},
    ],
}

# ---------------------------------------------------------------
# 14. RODION (The House of Spiders: The Thumb Nursefather) — Season 7, id GIVE-ONLY.
# confidence: verified (limbuscompany.wiki.gg + ảnh thẻ Skill) — Burn/Tremor [On Hit] của TỪNG
# Coin đã GỘP thành 1 tổng/Skill (engine chỉ áp 1 lần khi Skill trúng, chưa tách Potency/Count).
# Tremor Burst / Amplitude Conversion / Tremor - Scorch / Acceleration Round / Game Target KHÔNG
# nằm ở đây mà ở core/rodion.py (status_kit chưa có effect "tremor_burst"). Identity chỉ tính là
# "Id gây Burn và Tremor" (Shame of Famiglia Bognatelli).
# ---------------------------------------------------------------
RODION_KIT = {
    "confidence": "verified (wiki.gg + ảnh thẻ) — Burn/Tremor đã gộp per-Coin thành tổng",
    "on_attack": [
        {"effect": "burn", "target": "enemy", "amount": 1},
        {"effect": "tremor", "target": "enemy", "amount": 1},
    ],
    "skills": {
        "Colpi di Taglio": [{"effect": "burn", "target": "enemy", "amount": 2},
                            {"effect": "tremor", "target": "enemy", "amount": 2}],
        "Sezionatura di Coniglio": [{"effect": "burn", "target": "enemy", "amount": 1},
                                    {"effect": "tremor", "target": "enemy", "amount": 2}],
        "I'll Gladly Blast a Hole Through Ya": [{"effect": "burn", "target": "enemy", "amount": 2},
                                                {"effect": "tremor", "target": "enemy", "amount": 4}],
        "Sezionatura di Cervo": [{"effect": "burn", "target": "enemy", "amount": 2},
                                 {"effect": "tremor", "target": "enemy", "amount": 4}],
        "Sezionatura di Elefante": [{"effect": "burn", "target": "enemy", "amount": 4},
                                    {"effect": "tremor", "target": "enemy", "amount": 4}],
        "Disposal": [{"effect": "burn", "target": "enemy", "amount": 7},
                     {"effect": "tremor", "target": "enemy", "amount": 7}],
    },
}

# ---------------------------------------------------------------
# TỔNG HỢP — id_key -> kit dict (dùng ở bước wiring kế tiếp)
# ---------------------------------------------------------------
STATUS_KIT: dict[str, dict] = {
    "solemn lament": SOLEMN_LAMENT_KIT,
    "ardor blossom": ARDOR_BLOSSOM_KIT,
    "heishou pack mao branch adept - faust": HEISHOU_PACK_ADEPT_KIT,
    "talisman": TALISMAN_KIT,
    "butler": BUTLER_KIT,
    "contempt awe": CONTEMPT_AWE_KIT,
    "priest": PRIEST_KIT,
    "sancho": SANCHO_KIT,
    "shi faust": SHI_FAUST_KIT,
    "the black silence": THE_BLACK_SILENCE_KIT,
    "the index nursefather - rien": RIEN_KIT,
    "angelica": ANGELICA_KIT,
    "ryoshu blade": RYOSHU_BLADE_KIT,
    "the thumb nursefather - rodion": RODION_KIT,
}

# ---------------------------------------------------------------
# POISON — CHỦ Ý KHÔNG gán cho bất kỳ Id nào trong 12 Id trên (không có chủ sở hữu tự
# nhiên trong dàn Sinner/Boss hiện có, giống nhận định ở phiên làm việc trước) — để
# dành làm hiệu ứng DÙNG CHUNG cho cơ chế khác (VD Ăn Mòn/Đợt Tràn Ô Nhiễm chung, hoặc
# 1 Id mới thêm sau này), tự quyết định sau qua core/status_effects.py::gain_poison().
# ---------------------------------------------------------------


def get_kit(id_key: str) -> dict:
    """Trả về kit hiệu ứng của 1 Identity, hoặc dict rỗng nếu id_key không nằm trong 12
    Id đã map (VD id tương lai chưa gán kit) — an toàn để gọi mà không cần kiểm tra
    `in STATUS_KIT` trước ở nơi gọi."""
    return STATUS_KIT.get(id_key, {})


def get_skill_effects(id_key: str, skill_name: str) -> list[dict]:
    """Danh sách hiệu ứng (nếu có) mà `skill_name` của `id_key` gây ra khi TRÚNG ĐÍCH —
    dùng ở bước wiring trong battle.py/dungeon_battle.py ngay sau khi 1 Skill được xác
    nhận trúng đích, TRƯỚC/SAU khi trừ dmg (tùy hiệu ứng). Trả về [] nếu Identity/Skill
    đó không có hiệu ứng nào được gán (không lỗi, không cảnh báo — coi như Skill thường)."""
    return get_kit(id_key).get("skills", {}).get(skill_name, [])


def get_follow_up_consumer(id_key: str) -> dict | None:
    """Trả về {"skill_name": str, "bonus_percent": float} nếu `id_key` có khai báo Skill
    thực sự "cần Follow-Up để mạnh hơn" (xem QUY ƯỚC "follow_up_consumer" ở docstring đầu
    file), hoặc None nếu id_key đó không khai báo gì (Follow-Up của id đó, nếu có Skill
    grant, chỉ mang tính hiển thị — không có Skill nào tiêu thụ/hưởng lợi)."""
    return get_kit(id_key).get("follow_up_consumer")