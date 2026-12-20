"""data/magic_train_story.py — dựng "diễn biến buổi luyện ma thuật" thành nhiều khung (Cấp 1 + Cấp 2 Trung Cấp).

PURE PYTHON (không import discord). Cùng giao diện với data/sword_train_story.py:
mỗi frame = {"title": str, "description": str, "footer": str | None}; cog phát lần lượt (SỬA 1 tin nhắn).
Hàm CHỈ hiển thị số bạn truyền vào — không tự bịa số.
Cấp 2: build_train_story(stage=2) hoặc res["stage"] == 2 (cùng hệ thống luyện, khác lời văn + phép trung cấp).
"""
import random

from data import magic_path as mp

FRAME_DELAY_SECONDS = 2.0

INTRO = {
    "self": [
        "Không ai chỉ bảo. Bạn tìm một góc yên tĩnh, nhắm mắt và dò dòng ma lực trong người bằng cảm giác của riêng mình.",
        "Một mình trong căn phòng vắng, bạn nhớ lại câu chú đã thử hôm trước rồi niệm lại từ đầu.",
    ],
    "ban_nang": [
        "Thầy chỉ nói: 'Đừng đọc, hãy thấy nó.' Rồi thầy búng tay — một đốm lửa nhỏ bật ra, không một câu chú.",
        "Không sách vở, không giải thích. Thầy phóng phép trước, bạn nhìn theo nhịp ma lực của thầy.",
    ],
    "he_thong": [
        "Thầy viết từng câu chú lên bảng, gạch chân từng âm tiết. Bạn chép lại rồi mới dám niệm.",
        "Bài hôm nay chia rõ: cảm nhận ma lực, ngâm xướng, hình dung, rồi mới phóng. Bạn làm đúng thứ tự.",
    ],
    "thuc_chien": [
        "Thầy thả một con bù nhìn gỗ chạy vòng quanh sân: 'Đứng im niệm dài thì chết. Đổi phép, di chuyển!'",
        "Buổi này không có khởi động. Bạn bị ném thẳng vào một màn tập bắn phép với mục tiêu luôn chuyển động.",
    ],
}

PILLAR_LINES = {
    "cam_nhan": [
        "Bạn ngồi xếp bằng, dồn ma lực ra đầu ngón tay rồi thả cho nó chảy, cho tới khi người nhẹ bẫng vì cạn kiệt.",
        "Bạn cảm thấy một dòng ấm chạy từ ngực xuống tay; bạn tập dẫn nó đi chậm, rồi nhanh, rồi dừng đột ngột.",
        "Ma lực cạn dần, đầu hơi choáng — rồi nó hồi lại, rộng hơn một chút so với lần trước.",
    ],
    "xuong_chu": [
        "Bạn lẩm nhẩm câu chú hết lần này đến lần khác, đến lần thứ mười thì âm cuối mới thôi lệch.",
        "Từng âm tiết rơi đúng nhịp thở; chỉ một âm sai là cả câu chú xẹp xuống như bong bóng.",
    ],
    "hinh_dung": [
        "Bạn nhắm mắt dựng trong đầu ngọn lửa, nó cháy có hình có dạng cho tới khi gần như sờ được.",
        "Bạn nhìn dòng nước chảy hồi lâu, rồi tập tưởng tượng chính dòng nước ấy bay khỏi lòng bàn tay.",
        "Bạn thử hình dung cơn gió cứa ngang như lưỡi dao mỏng — lần này nó cứa thật, chỉ chưa đủ sắc.",
    ],
    "ung_bien": [
        "Bạn vừa chạy vòng vừa niệm câu ngắn, đổi từ lửa sang nước giữa chừng mà không khựng.",
        "Mục tiêu đổi hướng liên tục; bạn bỏ ý định niệm một câu thật dài và chọn phép nhỏ, nhanh, đúng lúc.",
    ],
}

MID = {
    "tot": [
        "Đến giữa buổi, ma lực bắt đầu nghe lời: câu chú ra gọn, hình ảnh trong đầu rõ nét hơn hẳn.",
        "Bạn cảm thấy cách luyện này hợp với mình — những chỗ vướng lúc đầu tự nhiên trơn tru.",
    ],
    "vua": [
        "Buổi tập trôi đều, có lúc trôi chảy, có lúc vấp — bạn vẫn giữ nhịp.",
        "Vài phép vẫn còn lúng túng, nhưng bạn thấy mình nhích lên từng chút.",
    ],
    "kem": [
        "Bạn cố mãi mà phép vẫn tắt ngúm giữa chừng, có cảm giác đang mài nhầm chỗ.",
        "Ma lực cạn nhiều mà phép chẳng thành hình bao nhiêu — cách luyện này chưa hợp bạn.",
    ],
}

TALENT_NOTE = {
    "cao": "Có gì đó rất nhạy: ma lực dường như tự biết đường đi, bạn nắm nhịp nhanh hơn người khác.",
    "thap": "Ma lực chảy chậm và vụng hơn bạn muốn, nhưng bạn không bỏ cuộc.",
}

# Phép vừa NIỆM ĐƯỢC lần đầu (mỗi phép một câu)
SPELL_CAST_LINES = {
    "hoa_cau": "Một quả cầu lửa nhỏ bật ra khỏi lòng bàn tay, bay thẳng vào bia rồi tan thành tàn lửa.",
    "thuy_dan": "Nước từ không khí tụ lại thành viên đạn tròn, bắn đi và vỡ tung trên mặt bia.",
    "phong_dao": "Hai lưỡi gió mỏng vút qua, để lại hai vết cứa gọn ghẽ trên bia gỗ.",
    "tho_dan": "Đất dưới chân gom lại thành viên đá xám, bạn hất tay — nó găm vào bia kêu một tiếng chắc nịch.",
    "tri_lieu": "Hơi ấm dịu lan từ lòng bàn tay; vết xước trên tay bạn khép lại, chỉ còn một đường hồng nhạt.",
    "giai_doc": "Bạn niệm chú lên chén nước pha độc thảo; màu đục tan dần, chỉ còn nước trong.",
}

FIRST_CAST_FRAME = {
    "title": "✨ Phép Đầu Tiên",
    "description": ("*Lần đầu tiên bạn tự mình thi triển thành công một phép sơ cấp. Tim đập thình thịch; "
                    "bạn biết mình vừa bước qua một cột mốc mà mọi pháp sư đều phải đi qua.*"),
    "footer": None,
}
STAFF_RITUAL_FRAME = {
    "title": "🪄 Lễ Tặng Gậy Phép",
    "description": ("*Thầy nhìn bạn thật lâu, rồi lặng lẽ rút từ trong áo ra một cây gậy nhỏ đính một viên đá: "
                    "'Phép sơ cấp đầu tiên — đây là dấu mốc.' Thầy tự tay làm nó cho bạn.*\n\n"
                    "🎁 Nhận được **Trượng Phép Nhỏ Đính Đá**."),
    "footer": None,
}
STAFF_FORGOTTEN_FRAME = {
    "title": "🫥 Thầy Quên Mất Một Chuyện",
    "description": ("*Bạn đã biết dùng ma thuật từ trước khi thầy đến, nên khi thấy bạn phóng phép, thầy chỉ gật đầu "
                    "như chuyện đương nhiên — và hoàn toàn quên mất tục lệ tặng gậy phép cho học trò.*"),
    "footer": None,
}
STAFF_MAKEUP_FRAME = {
    "title": "🎂 Món Quà Muộn",
    "description": ("*Một hôm thầy gọi bạn lại, hơi ngượng: 'Ta nhớ ra mình còn nợ ngươi một thứ.' Thầy tự tay làm tặng "
                    "bạn một cây gậy nhỏ đính đá — bù cho cột mốc đã bị bỏ quên từ lâu.*\n\n"
                    "🎁 Nhận được **Trượng Phép Nhỏ Đính Đá**."),
    "footer": None,
}
WAIT_TEACHER_NOTE = "*Bạn thấy cột mốc đầu tiên đã qua, nhưng chưa có thầy nào chứng kiến để đánh dấu nó.*"
STAGE1_COMPLETE_FRAME = {
    "title": "🌟 Ma Thuật Sơ Cấp Viên Mãn",
    "description": ("*Bạn đã nắm vững bước đi cơ bản của một pháp sư: cảm nhận, niệm, hình dung và phóng. "
                    "Những hình thái cao hơn của ma thuật còn ở phía trước — nhưng đó là chuyện của sau này.*"),
    "footer": None,
}
NEED_SPELLS_NOTE = "*Ma lực đã đủ chín, nhưng bạn vẫn chưa niệm được đủ số phép nền tảng.*"

# ===================================================================
# ✨ CẤP 2 — MA THUẬT TRUNG CẤP (lời văn; hệ thống luyện y hệt Cấp 1, cùng 4 trụ cột)
# ===================================================================
INTRO_S2 = {
    "self": [
        "Một mình ngoài bãi trống, bạn dồn ma lực nhiều hơn mọi lần trước và thử niệm chậm từng chữ — lần này phép sẽ không còn nhỏ nữa.",
        "Bạn tự ra giới hạn cho mình: câu chú ngắn hơn, ma lực dày hơn. Không ai canh chừng, nên bạn đứng thật xa mọi thứ dễ vỡ.",
    ],
    "ban_nang": [
        "Thầy chỉ vung nhẹ một tay, không niệm một chữ — một khối đá đặc bay vút qua sân và găm vào gốc cây. 'Cảm lấy nó.'",
        "Thầy không giải thích gì cả. Ông phóng phép, ma lực cuộn lên như triều nước, rồi nhìn bạn chờ bạn bắt chước.",
    ],
    "he_thong": [
        "Thầy vẽ lên bảng cách ma lực nén lại rồi bung ra, kèm từng bước rút gọn câu chú. Bạn chép kỹ, rồi mới dám thử.",
        "Bài hôm nay: tăng lượng ma lực, rút gọn chú, dựng hiện tượng bằng nguyên lý rồi mới phóng. Thầy bắt làm đúng thứ tự.",
    ],
    "thuc_chien": [
        "Thầy dựng mấy tấm bia gỗ dày chạy dọc bãi: 'Phép trung cấp đủ phá vỡ chúng — nếu ngươi biết chọn đúng phép, đúng lúc.'",
        "Không khởi động. Thầy thả bạn vào bãi tập có bia chuyển động và hỗn hợp mục tiêu, bắt đổi phép liên tục dưới áp lực.",
    ],
}

PILLAR_LINES_S2 = {
    "cam_nhan": [
        "Bạn dẫn một dòng ma lực lớn hơn hẳn mọi lần trước; nó run lên ở đầu ngón tay, và bạn học cách giữ cho nó đừng vỡ.",
        "Bạn xả cạn bể ma lực rồi chờ nó hồi — lần này bể đã rộng hơn, cạn lâu hơn, và hồi cũng đầy hơn.",
    ],
    "xuong_chu": [
        "Bạn bỏ bớt từng chữ trong câu chú; có những chữ bỏ đi mà phép vẫn thành, có chữ bỏ đi là phép xẹp ngay. Bạn ghi nhớ từng cái.",
        "Câu chú ngắn dần. Đến lúc môi gần như không động, ma lực vẫn tự ra theo ý nghĩ — chỉ còn thiếu một chút nữa.",
    ],
    "hinh_dung": [
        "Bạn không chỉ tưởng tượng ngọn lửa nữa mà nghĩ cách nó nén lại, cháy ở nhiệt nào, bung ra ở đâu, rồi mới phóng.",
        "Bạn ngồi nhìn viên đá rất lâu: đặc cỡ nào, đầu đạn nhọn hay tròn thì xuyên sâu hơn. Phép của bạn nhờ thế mà chắc hơn.",
        "Bạn nhớ lại cách xương nối vào nhau, mạch máu chạy ra sao, rồi hình dung vết thương khép lại đúng từng lớp.",
    ],
    "ung_bien": [
        "Bạn thử phối hai phép liên tiếp trong lúc chạy — một đòn nén nặng để phá thế, một đòn nhanh để dứt điểm.",
        "Mục tiêu né liên tục, bạn bỏ cú niệm cầu kỳ, chọn phép vừa đủ mạnh mà kịp tung trước khi nó đổi chỗ.",
    ],
}

MID_S2 = {
    "tot": [
        "Giữa buổi, ma lực đã nghe lời hơn nhiều: phép nén chặt, ra gọn, và uy lực hiện rõ trên bia gỗ.",
        "Cách luyện này hợp với bạn — những chỗ ma lực từng rối loạn giờ chảy thẳng một đường.",
    ],
    "vua": [
        "Buổi tập lúc mạnh lúc yếu, nhưng bạn đã giữ được nhịp và nhích lên từng chút.",
        "Vài phép vẫn lệch hướng, vài phép đã ra uy lực thật sự. Bạn biết mình đang ở đúng đường.",
    ],
    "kem": [
        "Phép nén mãi không chặt, ma lực tản ra giữa chừng — cách luyện này chưa hợp bạn.",
        "Tốn bao nhiêu ma lực mà uy lực chẳng tăng bao nhiêu, bạn có cảm giác đang mài nhầm chỗ.",
    ],
}

SPELL2_CAST_LINES = {
    "hoa_phao": "Khối lửa nén chặt rời tay, đập vào bia rồi nổ tung, lửa liếm quanh thêm vài nhịp trước khi tắt.",
    "thuy_phao": "Nước gom lại thành một khối nặng trĩu, bắn ra với tiếng nổ đục; tấm bia gỗ dày vỡ toác và nước bắn ướt cả bãi.",
    "phong_nhan": "Ba lưỡi gió vút qua sát nhau, cắt ngọt ba đường song song trên thân bia.",
    "nham_dan_phao": "Đất đá nén lại thành viên đạn xám đặc, bạn đẩy tay — nó xuyên thủng bia gỗ, găm sâu vào bức tường đất phía sau.",
    "tri_lieu_tc": "Hơi ấm lan ra mạnh hơn hẳn trước; bạn cảm thấy xương trở về đúng chỗ, cơn đau dịu đi — không cần ai khác ra tay.",
    "giai_doc_tc": "Bạn niệm lên chén nước pha độc cực mạnh; màu đen đặc nhạt dần, rồi chỉ còn nước trong như chưa từng có gì.",
}

OVERSHOOT_LINES = {
    "thuy_phao": "Khối nước bắn ra mạnh hơn bạn tưởng gấp mấy lần — nó xô đổ nguyên một mảng tường rào phía sau bia. Bạn đứng sững, tay vẫn còn run.",
    "hoa_phao": "Quả cầu lửa nở to hơn dự định, hơi nóng táp cả vào mặt bạn, thiêu sạch đám cỏ khô quanh bia thành một vòng đen.",
    "phong_nhan": "Lưỡi gió quét đi xa quá tầm — nó chặt đứt luôn một cành cây to sau lưng tấm bia.",
    "nham_dan_phao": "Viên đá bay xuyên qua bia, xuyên luôn bức tường đất sau lưng, và biến mất ở phía bên kia với một tiếng nổ chấn động.",
}
OVERSHOOT_DEFAULT_LINE = "Phép bung ra mạnh hơn bạn dự tính rất nhiều; bạn đứng thở dốc, nhìn dấu tàn phá quanh bia mà chưa tin nổi."

FIRST_CAST_S2_FRAME = {
    "title": "✨ Phép Trung Cấp Đầu Tiên",
    "description": ("*Lần đầu tiên bạn tự mình thi triển thành công một phép trung cấp. Uy lực lần này khác hẳn phép sơ cấp: "
                    "bạn thấy rõ mình đã đủ độ chín để đứng vững trong một trận chiến thông thường.*"),
    "footer": None,
}
PRODIGY_FRAME = {
    "title": "🌠 Thần Đồng",
    "description": ("*Một đứa trẻ như bạn mà đã niệm được phép trung cấp — chuyện mà người lớn luyện cả chục năm mới làm nổi. "
                    "Người thân đứng nhìn, rồi bật khóc vì sung sướng: họ tin chắc bạn là một thần đồng hiếm có.*\n\n"
                    "🏅 Danh hiệu: **Thần Đồng Ma Thuật**."),
    "footer": None,
}
MUNEN_FRAME = {
    "title": "🤫 Vô Niệm",
    "description": ("*Bạn buột ra một ý nghĩ, và ma lực tự thành phép — không một chữ chú nào được nói ra. Đến lúc này, "
                    "câu chú chỉ còn là chiếc nạng bạn đã không cần nữa.*"),
    "footer": None,
}
STAGE2_COMPLETE_FRAME = {
    "title": "🌟 Ma Thuật Trung Cấp Viên Mãn",
    "description": ("*Bạn đã nắm vững hình thái thứ hai của ma thuật: uy lực bộc lộ rõ nét, đủ sức tự tin đứng vững trong "
                    "những trận chiến thông thường. Còn những hình thái cao hơn phía trước — nhưng đó là chuyện của sau này.*"),
    "footer": None,
}
NEED_SPELLS2_NOTE = "*Ma lực đã đủ chín, nhưng bạn vẫn chưa niệm được đủ số phép trung cấp.*"
S2_LABELS = {"title": "🔥 Luyện ma thuật trung cấp — {c}", "gain": "Điểm tinh tiến"}


def _fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def build_train_story(*, class_name, res, costs=None, verdict=None, hint=None,
                      rng=random, mastery_exp=None, stage=None):
    """Dựng khung từ kết quả core.magic_path.try_train() (res). costs: {"Tên": số âm} (Đói/Khát).
    stage: 1 | 2; None -> lấy res["stage"] (mặc định 1).
    Cấp 2 đọc thêm từ res: prodigy_now (bool), overshoot_spell (key phép quá tay lần đầu), munen_now (bool),
    s2_complete_now / s2_complete / xp_full / blockers."""
    stage = int(stage or res.get("stage") or 1)
    s2 = stage >= 2
    spells = mp.S2_SPELLS if s2 else mp.S1_SPELLS
    kind = res.get("kind") or "self"
    pkey = "self" if kind == "self" else (res.get("mode") or "he_thong")
    teacher_name = res.get("teacher_name")
    who = f"cùng {teacher_name}" if teacher_name else ("một mình" if pkey == "self" else "theo giáo án")
    intro = INTRO_S2 if s2 else INTRO
    frames = [{"title": S2_LABELS["title"].format(c=class_name) if s2 else f"🔮 Luyện ma thuật — {class_name}",
               "description": f"*{rng.choice(intro.get(pkey, intro['he_thong']))}*\n\n*(Buổi luyện {who}.)*",
               "footer": None}]

    top = sorted(((k, v) for k, v in (res.get("effort") or {}).items() if v and v > 0), key=lambda kv: -kv[1])[:3]
    if top:
        plines = PILLAR_LINES_S2 if s2 else PILLAR_LINES
        lines = [f"*{rng.choice(plines.get(k, ['Bạn miệt mài luyện tập.']))}*\n▲ **{mp.PILLARS[k]['name']}**: +{_fmt(v)}"
                 for k, v in top]
        frames.append({"title": "💪 Quá trình luyện", "description": "\n\n".join(lines), "footer": None})

    mids = MID_S2 if s2 else MID
    mid = rng.choice(mids.get(res.get("fit_band", "vua"), mids["vua"]))
    if res.get("talent_band") == "cao":
        mid += "\n" + TALENT_NOTE["cao"]
    elif res.get("talent_band") == "thap":
        mid += "\n" + TALENT_NOTE["thap"]
    frames.append({"title": "🌀 Giữa buổi", "description": f"*{mid}*", "footer": None})

    cast_lines = SPELL2_CAST_LINES if s2 else SPELL_CAST_LINES
    for k in res.get("spells_cast_now") or ():
        s = spells[k]
        frames.append({"title": f"{s['emoji']} Niệm Được: {s['name']}",
                       "description": f"*{cast_lines.get(k, 'Phép thành hình trong tay bạn.')}*", "footer": None})
    if s2:
        ok = res.get("overshoot_spell")
        if ok:
            frames.append({"title": "💥 Quá Tay",
                           "description": f"*{OVERSHOOT_LINES.get(ok, OVERSHOOT_DEFAULT_LINE)}*", "footer": None})
        if res.get("first_cast_now"):
            frames.append(dict(PRODIGY_FRAME if res.get("prodigy_now") else FIRST_CAST_S2_FRAME))
        if res.get("munen_now"):
            frames.append(dict(MUNEN_FRAME))
        if res.get("s2_complete_now"):
            frames.append(dict(STAGE2_COMPLETE_FRAME))
    else:
        if res.get("first_cast_now"):
            frames.append(dict(FIRST_CAST_FRAME))
        staff = res.get("staff") or {}
        ev = staff.get("event")
        if ev == "ritual":
            frames.append(dict(STAFF_RITUAL_FRAME))
        elif ev == "makeup":
            frames.append(dict(STAFF_MAKEUP_FRAME))
        elif ev == "forgotten":
            frames.append(dict(STAFF_FORGOTTEN_FRAME))
        if res.get("s1_complete_now"):
            frames.append(dict(STAGE1_COMPLETE_FRAME))

    gain_label = S2_LABELS["gain"] if s2 else "Điểm nhập môn"
    out = [f"▲ **{gain_label}**: +{_fmt(res.get('gained', 0.0))}"]
    focus = res.get("focus")
    if focus in spells and (res.get("spell_deltas") or {}).get(focus):
        out.append(f"▲ **Lĩnh ngộ {spells[focus]['name']}**: +{_fmt(res['spell_deltas'][focus])}")
    if res.get("mana_gain"):
        out.append(f"▲ **Ma lực tối đa**: +{_fmt(res['mana_gain'])}")
    if mastery_exp or res.get("proficiency_exp"):
        out.append(f"▲ **EXP Thông Thạo phép**: +{_fmt(mastery_exp or res['proficiency_exp'])}")
    if res.get("level_xp"):
        out.append(f"▲ **EXP Level**: +{_fmt(res['level_xp'])}")
    if res.get("leveled_up"):
        out.append(f"🎉 **Lên Level {res.get('level')}!**")
    for name, delta in (costs if costs is not None else res.get("costs") or {}).items():
        if delta:
            out.append(f"▼ **{name}**: {_fmt(delta)}")
    if verdict:
        out.append(f"\n{verdict}")
    if hint:
        out.append(f"*{hint}*")
    if s2:
        if res.get("xp_full") and not res.get("s2_complete") and "spells" in (res.get("blockers") or ()):
            out.append(NEED_SPELLS2_NOTE)
    else:
        if res.get("xp_full") and not res.get("s1_complete") and "spells" in (res.get("blockers") or ()):
            out.append(NEED_SPELLS_NOTE)
        if res.get("first_cast_now") and res.get("kind") == "self" and res.get("awaiting_teacher"):
            out.append(WAIT_TEACHER_NOTE)
    frames.append({"title": "📋 Kết quả buổi luyện", "description": "\n".join(out), "footer": None})
    return frames
