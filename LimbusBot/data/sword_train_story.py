"""data/sword_train_story.py  (Cấp 1 / 2 / 3 / 4 / 5)

Dựng "diễn biến buổi luyện" thành nhiều khung (frame) để cog phát lần lượt, thay vì chỉ 1 bảng số.
PURE PYTHON (không import discord). Cog tự lo gửi/sửa embed — xem PLAY_SNIPPET cuối file.

Mỗi frame = {"title": str, "description": str, "footer": str | None}.
Chỉ số hiển thị: ▲ tăng, ▼ giảm. Hàm CHỈ hiển thị số bạn truyền vào — không tự bịa số.
"""
import random

from data import sword_path as sp
from data import sword_path_stage2 as s2
from data import sword_path_stage3 as s3
from data import sword_path_stage4 as s4
from data import sword_path_stage5 as s5
from data import sword_path_stage6 as s6

FRAME_DELAY_SECONDS = 2.0   # khoảng nghỉ giữa các khung khi cog phát

INTRO = {
    "self": [
        "Không ai chỉ bảo. Bạn tự chọn chỗ đất trống, siết tay quanh chuôi kiếm và bắt đầu theo cảm giác của mình.",
        "Một mình trên sân tập vắng, bạn nhớ lại những gì mình đã thử từ các buổi trước và mò tiếp.",
    ],
    "ban_nang": [
        "Thầy chỉ nói đúng một câu: 'Đừng nghĩ, cứ chém.' Bạn thở ra một hơi và lao vào tập.",
        "Không sách vở, không giải thích. Thầy vung kiếm trước, bạn bắt chước theo nhịp cơ thể.",
    ],
    "he_thong": [
        "Thầy vạch từng bước trên nền đất: tư thế, nhịp thở, đường kiếm. Bạn làm theo đúng thứ tự.",
        "Bài tập được chia thành từng phần rõ ràng. Bạn nhẩm lại từng bước trước khi vào tập.",
    ],
    "thuc_chien": [
        "Thầy nhấc kiếm gỗ lên: 'Đỡ được thì mới học tiếp.' Bạn vào thế, mắt không rời lưỡi kiếm đối diện.",
        "Buổi này không có khởi động dài: bạn bước thẳng vào giao đấu ngắn với thầy.",
    ],
}

PILLAR_LINES = {
    "the_luc": [
        "Bạn khiêng kiếm chạy vòng quanh sân, cánh tay bắt đầu nặng dần.",
        "Bạn giữ kiếm ngang ngực thật lâu, đến khi tay run mới chịu hạ xuống.",
        "Hít đất, vung kiếm nặng, hơi thở dồn dập — cơ vai nóng ran.",
    ],
    "cam_kiem": [
        "Bạn xoay chuôi kiếm trong lòng bàn tay, chỉnh lại cách nắm cho đến khi thấy vừa tay.",
        "Bạn vuốt dọc thân kiếm, cảm nhận điểm cân bằng của nó.",
        "Từng cú vung nhẹ để làm quen trọng lượng, tay bớt gồng dần.",
    ],
    "bai_quyen": [
        "Bạn lặp lại một đường chém cơ bản hết lần này đến lần khác, mỗi lần sửa một chút.",
        "Bài quyền chạy đi chạy lại, đến lần thứ mười thì đường kiếm mới thôi lệch.",
        "Chém xuống, thu về, xoay cổ tay — cứ thế cho tới khi quen nhịp.",
    ],
    "buoc_chan": [
        "Bạn tập lùi, tiến, xoay gót trên vạch kẻ, giữ trọng tâm thấp.",
        "Bước chân trượt trên nền đất; bạn tập giữ khoảng cách mà không nhìn xuống.",
        "Bạn nhảy qua lại giữa hai vạch, đến khi đổi hướng không còn loạng choạng.",
    ],
}

MID = {
    "tot": [
        "Đến giữa buổi, mọi thứ bắt đầu khớp: đường kiếm ra gọn hơn, hơi thở cũng đều lại.",
        "Bạn cảm thấy cách luyện này hợp với mình — những chỗ vướng lúc đầu tự nhiên trơn tru.",
    ],
    "vua": [
        "Buổi tập trôi đều, có lúc trôi chảy, có lúc vấp — bạn vẫn giữ nhịp.",
        "Vài động tác vẫn còn cứng, nhưng bạn thấy mình nhích lên từng chút.",
    ],
    "kem": [
        "Bạn cố mãi mà động tác vẫn lệch, có cảm giác đang mài nhầm chỗ.",
        "Mồ hôi đổ nhiều mà tiến bộ chẳng bao nhiêu — cách luyện này chưa hợp bạn.",
    ],
}

TALENT_NOTE = {
    "high": "Có gì đó bén nhạy: bạn bắt được nhịp nhanh hơn người khác.",
    "low": "Cơ thể phản ứng chậm hơn bạn muốn, nhưng bạn không bỏ cuộc.",
}


# ------------------------------------------------------------------
# CẤP 2 — KIẾM THUẬT TRUNG CẤP (trụ cột: data/sword_path_stage2.py::PILLARS_S2)
# ------------------------------------------------------------------
INTRO_S2 = {
    "self": [
        "Không còn ai cầm tay chỉ việc. Bạn tự dựng một chuỗi đòn trong đầu rồi mang ra sân thử cho tới khi nó ra hình ra dạng.",
        "Một mình ngoài bãi đất, bạn tự đặt ra đối thủ tưởng tượng và chém trả từng nhịp.",
    ],
    "ban_nang": [
        "Thầy không giảng gì, chỉ búng ngón tay: 'Vào.' Bạn lao lên, để cơ thể tự tìm lời giải.",
        "Thầy đứng im nhìn bạn chém, chỉ thở dài mỗi lần bạn cố nghĩ.",
    ],
    "he_thong": [
        "Thầy bày từng chuỗi đòn lên bảng, phân tích điểm gãy của từng nhịp. Bạn chép lại rồi mới ra sân.",
        "Giáo án hôm nay chia rõ: nối đòn, đọc thế, rồi mới giao đấu. Bạn làm đúng thứ tự.",
    ],
    "thuc_chien": [
        "Thầy rút kiếm thật, chỉ tháo lưỡi sắc: 'Đừng để ta chạm được vào người.'",
        "Không có khởi động. Bạn bước thẳng vào một trận đấu tập mà mỗi sai lầm đều đau thật.",
    ],
}

PILLAR_LINES_S2 = {
    "lien_hoan": [
        "Bạn nối ba đòn, bốn đòn, rồi đổi hướng giữa chừng — đến lần thứ mười thì nhịp mới thôi khựng.",
        "Chém, xoay, chém tiếp: bạn luyện cho đường kiếm không còn điểm dừng.",
    ],
    "doc_the": [
        "Bạn dán mắt vào vai và hông đối thủ, đoán đòn trước khi nó ra.",
        "Bạn thua liên tục ở một thế, rồi chợt nhận ra đối thủ luôn hạ vai trước khi chém.",
    ],
    "chien_dau": [
        "Bạn ăn một đòn vào sườn, nghiến răng đánh trả — đây là bài học không sách vở nào dạy được.",
        "Giao đấu hết trận này sang trận khác, người đầy vết bầm nhưng mắt sáng dần.",
    ],
    "vo_niem": [
        "Bạn nhắm mắt chém vào khoảng không, bắt đầu thôi không đếm nhịp nữa.",
        "Có khoảnh khắc đường kiếm ra mà bạn không nhớ mình đã quyết định chém.",
    ],
}

MID_S2 = {
    "tot": [
        "Giữa buổi, chuỗi đòn chạy trơn tru như thể tự nó biết đường.",
        "Bạn thấy cách luyện này đúng với mình — đối thủ bắt đầu hụt nhịp trước bạn.",
    ],
    "vua": [
        "Có chuỗi đòn gọn, có chuỗi còn vụng. Bạn vẫn giữ được nhịp.",
        "Bạn thắng vài hiệp, thua vài hiệp, và biết rõ mình thua vì đâu.",
    ],
    "kem": [
        "Bạn cố gắng nhiều mà chuỗi đòn cứ đứt giữa chừng — cách luyện này chưa khớp với bạn.",
        "Đối thủ đọc bạn dễ như đọc sách; bạn biết mình đang mài sai chỗ.",
    ],
}

# ------------------------------------------------------------------
# CẤP 3 — KIẾM THUẬT THƯỢNG CẤP (trụ cột: data/sword_path_stage3.py::PILLARS_S3)
#   Ma lực ĐÃ bao bọc thân thể (MPKK) -> mọi buổi luyện đều có cảm giác "thân thể được cường hoá".
# ------------------------------------------------------------------
INTRO_S3 = {
    "self": [
        "Không còn thầy nào đủ sức chỉ bạn nữa. Bạn phủ ma lực lên thân, ra bãi đá vắng và tự đẩy giới hạn của mình từng chút một.",
        "Một mình giữa sân tập, ma lực chảy quanh tay chân như lớp áo thứ hai. Bạn chém cho tới khi chính mình cũng không đoán được nhát kế tiếp.",
    ],
    "ban_nang": [
        "Thầy chỉ búng tay, cả người tỏa ra ma lực rồi biến mất khỏi chỗ đứng: 'Đuổi theo đi.' Bạn lao lên, không kịp nghĩ.",
        "Thầy không giảng. Một nhát kiếm của thầy lướt qua sát tai, chỉ để bạn tự hiểu thế nào là nhanh.",
    ],
    "he_thong": [
        "Thầy vạch rõ từng tầng: ma lực dồn ở đâu, nhịp thở ra sao, đường kiếm nào tiêu hao ít nhất. Bạn ghi nhớ rồi mới bước vào sân.",
        "Giáo án thượng cấp chia rất tỉ mỉ: thể lực, bước tiến, rồi mới tới kỹ pháp lưu phái. Bạn làm đúng từng bước.",
    ],
    "thuc_chien": [
        "Thầy cầm kiếm gỗ bọc ma lực, mỗi nhát chạm đất là nứt một mảng đá: 'Đỡ được một nhát thì mới có tư cách học tiếp.'",
        "Không khởi động, không nghỉ. Bạn bước thẳng vào trận đấu tập mà mỗi sơ suất đều có thể gãy xương.",
    ],
}

PILLAR_LINES_S3 = {
    "the_luc": [
        "Ma lực bọc lấy cơ bắp, bạn vác cả tảng đá lên vai mà bước chân vẫn vững — rồi lại cố vác thêm.",
        "Bạn vung thanh kiếm nặng gấp đôi bình thường suốt buổi; tay run nhưng ma lực giữ cho đường chém không lệch.",
    ],
    "buoc_tien": [
        "Bạn áp sát rồi đổi hướng ngay trong một hơi thở; bụi đất bắn lên sau gót chân, nhịp bước không hề rối.",
        "Bạn luyện tiến ba bước, lùi một bước, xoay hông — mỗi lần khoảng cách giữa bạn và thầy lại khó đoán hơn.",
    ],
    "lien_hoan": [
        "Bạn nối chín nhịp kiếm liền nhau, mỗi nhịp gối lên nhịp trước như một dòng chảy không đứt.",
        "Chém, xoay, hất, đâm: chuỗi đòn chạy một mạch cho tới khi chính bạn cũng không nhớ đâu là điểm bắt đầu.",
    ],
    "vo_niem": [
        "Bạn nhắm mắt, để ma lực tự dẫn đường kiếm — đến khi mở mắt ra thì mục tiêu đã bị chém trúng.",
        "Có một nhát chém bạn không hề quyết định, vậy mà nó đến đúng chỗ, đúng lúc.",
    ],
    "luu_phai": [
        "Bạn miệt mài luyện kỹ pháp riêng của lưu phái mình chọn, từng chi tiết nhỏ được mài đến mức không còn thừa.",
    ],
}

LUU_PHAI_LINES = {
    "kiem_than": [
        "Bạn dồn toàn bộ ma lực vào một nhát chém xuống; tiếng gió rít lên trước khi lưỡi kiếm kịp chạm tới.",
        "Tốc độ rồi lực: bạn chém liên tiếp cho tới khi thanh gỗ trước mặt vỡ đôi mà bạn vẫn chưa thấy đủ.",
    ],
    "thuy_than": [
        "Bạn đứng yên, để đòn của thầy trượt qua thân kiếm rồi xoay cổ tay hoá giải — nhẹ như nước chảy qua kẽ đá.",
        "Bạn tập đỡ rồi phản trong cùng một nhịp, mượn chính lực đánh của đối thủ để kéo họ chệch hướng.",
    ],
    "bac_than": [
        "Bạn hất nắm cát, xoay người đâm từ góc mà thầy không ngờ tới. Thầy bật cười: 'Thế mới là Bắc Thần.'",
        "Bạn tận dụng mọi thứ quanh mình: hòn đá, cành cây, bóng nắng — không có khuôn mẫu nào ràng buộc.",
    ],
}

MID_S3 = {
    "tot": [
        "Giữa buổi, ma lực và kiếm thuật hòa làm một: thân thể nhẹ đi, đường kiếm nặng lên, mà không tốn thêm chút sức nào.",
        "Bạn cảm nhận rõ cách luyện này đúng với mình — lưu phái như đang dần thấm vào từng khớp xương.",
    ],
    "vua": [
        "Buổi tập trôi đều: có nhịp ma lực chảy mượt, có nhịp vẫn gãy. Bạn giữ vững và tiếp tục.",
        "Bạn thắng vài hiệp, thua vài hiệp, và biết rõ chỗ nào ma lực còn rò rỉ.",
    ],
    "kem": [
        "Ma lực cứ chảy lệch khỏi đường kiếm — cách luyện này chưa khớp với lưu phái của bạn.",
        "Mồ hôi đổ nhiều mà thân thể vẫn chưa theo kịp ma lực; bạn biết mình đang mài sai chỗ.",
    ],
}

SCHOOL_MASTERED_FRAME = {
    "title": "🌊 Lưu Phái Viên Mãn",
    "description": (
        "*Một nhát chém xuống, và bạn hiểu rằng không còn gì để học thêm ở **{school}** nữa. "
        "Kỹ pháp đã thấm vào xương tủy, ma lực chảy theo đường kiếm như thể nó vốn sinh ra để làm vậy.*\n\n"
        "✨ **Bạn đã luyện chín {school}.**"
    ),
    "footer": None,
}

LEARN_NEXT_NOTE = "*Bạn thấy trước mắt mở ra một con đường khác: đã đủ tư cách học thêm một lưu phái nữa.*"


AWAKEN_FRAME = {
    "title": "🌀 Khoảnh Khắc Bừng Tỉnh",
    "description": (
        "*Giữa một nhát chém, bạn không còn nghĩ gì nữa. Thứ gì đó ấm và nhanh từ sâu trong người tuôn ra, "
        "bọc lấy tay chân. Bước chân nhẹ đi, lưỡi kiếm nặng đi — mà không hề tốn sức. Khi bạn định thần lại, "
        "đối thủ đã đứng chết trân, còn ma lực vẫn phủ quanh thân như một lớp áo vô hình.*\n\n"
        "✨ **Bạn đã thức tỉnh Ma Pháp Kiếm Kỹ.**"
    ),
    "footer": None,
}

BLOCK_REVEAL_FRAME = {
    "title": "🪨 Bức Tường Vô Hình",
    "description": (
        "*Đã quá nhiều buổi luyện, vậy mà thứ ma lực kia chưa từng chịu bao bọc lấy thân bạn — "
        "dù nó dồi dào đến đâu. Bạn hiểu ra đây không phải thiếu cố gắng: cơ thể này, từ lúc sinh ra, "
        "không cho ma lực chạm vào da thịt.*\n\n"
        "Kiếm thuật của bạn vẫn sẽ tiến bộ — nhưng sẽ mãi dừng lại ở Trung Cấp."
    ),
    "footer": None,
}

PEAK_NOTE = "*Kiếm thuật đã chín, nhưng có thứ gì đó vẫn chưa mở ra. Bạn cảm thấy mình đang đứng trước một cánh cửa.*"

# ------------------------------------------------------------------
# CẤP 4 — KIẾM THUẬT SIÊU CẤP (trụ cột: data/sword_path_stage4.py::PILLARS_S4)
#   Không còn gì để "học" theo nghĩa thường: chỉ còn mài một nhát chém cho tới giới hạn.
# ------------------------------------------------------------------
INTRO_S4 = {
    "self": [
        "Không ai còn đứng ngang tầm để chỉ bạn nữa. Bạn ra vách đá hoang, buông thanh kiếm xuống rồi nhấc lên — chỉ để chém đúng một nhát.",
        "Một mình giữa bình nguyên trống, bạn tự hỏi nhát chém nhanh nhất của mình còn bao xa mới tới giới hạn, rồi đi tìm câu trả lời.",
    ],
    "ban_nang": [
        "Thầy không nói gì. Một vệt sáng lướt qua và tảng đá sau lưng bạn đổ làm đôi. 'Đó,' thầy bảo. 'Giờ tới lượt ngươi.'",
        "Không giảng giải. Thầy chém một nhát vào khoảng không, rồi nhìn bạn, chờ bạn tự hiểu thế nào là không thể cản.",
    ],
    "he_thong": [
        "Thầy ghi lên nền đất khoảng cách từ đầu kiếm tới mục tiêu và nhịp ma lực cần dồn: 'Chém nhanh không phải là cố hết sức, mà là biết lúc nào buông.'",
        "Giáo án Siêu Cấp chỉ còn vài dòng: tụ, nén, buông. Bạn đọc kỹ từng chữ rồi mới bước vào sân.",
    ],
    "thuc_chien": [
        "Thầy cầm kiếm thật, ma lực bao kín thân: 'Ta không nương tay. Né được thì sống, đỡ được thì ngươi đã không cần học.'",
        "Không khởi động, không giải thích. Một nhát chém lướt sát vai bạn, đủ để bạn hiểu bài học đã bắt đầu.",
    ],
}

PILLAR_LINES_S4 = {
    "toc_do": [
        "Bạn chém rồi thu kiếm; tiếng gió chỉ kịp đến sau khi lưỡi kiếm đã về vỏ. Bạn nhìn lại cú vung và thấy vẫn còn có thể nhanh hơn.",
        "Từng nhát chém được ép nhanh thêm một chút, rồi một chút nữa, cho tới khi cánh tay không còn thấy chính mình đang vung.",
    ],
    "tu_luc": [
        "Bạn nén toàn bộ ma lực vào lưỡi kiếm, giữ nó ở đó đến khi không khí quanh đường chém rung lên — rồi mới buông.",
        "Không còn chuỗi đòn nào cả. Chỉ có một nhát duy nhất, và cả thân thể bạn là cái cán của nó.",
    ],
    "khat_vong": [
        "Bạn nhớ lại những kẻ đã chém bạn bại, rồi để cái muốn thắng đó bùng lên cho tới khi tay run vì khát khao.",
        "Bạn muốn mạnh hơn, muốn đứng trên tất cả. Thứ dục vọng ấy đáng sợ, nhưng bạn không còn cố dập nó nữa.",
    ],
    "vo_niem": [
        "Bạn không còn nhìn mục tiêu. Mắt khép lại, ma lực tự chảy ra theo đường kiếm và khi mở mắt thì mọi thứ đã xong.",
        "Có một nhát bạn không hề chọn — nó tự tới đúng chỗ, nhanh hơn cả ý nghĩ muốn chém.",
    ],
    "luu_phai": [
        "Bạn miệt mài mài tuyệt kỹ tối thượng của lưu phái, bỏ đi từng chi tiết thừa cho tới khi chỉ còn lại cốt lõi.",
    ],
}

LUU_PHAI_LINES_S4 = {
    "kiem_than": [
        "Bạn dồn tất cả vào một nhát chém thẳng, nhanh tới mức thanh gỗ trước mặt vỡ đôi mà bạn không còn nhớ mình đã vung kiếm.",
        "Ánh kiếm vạch một đường sáng giữa không trung; khoảng cách trước mặt như bị bẻ gập lại.",
    ],
    "thuy_than": [
        "Bạn đứng yên đọc dòng ma lực của thầy chảy ra, rồi để đòn đánh tuột đi và kéo ngược nó lại như nước hồi về nguồn.",
        "Lưu, rồi phản, rồi chém: ba nhịp nối thành một. Thầy gật đầu rất khẽ — với ông thế là lời khen.",
    ],
    "bac_than": [
        "Bạn hất nắm bụi, đạp lên cành khô và chém từ nơi thầy không ngờ nhất. Thầy cười: 'Thế mới là Bắc Thần.'",
        "Không khuôn mẫu, không nghi thức. Bạn dùng mọi thứ trong tầm tay để mở đường cho một nhát chém không thể đoán.",
    ],
}

MID_S4 = {
    "tot": [
        "Giữa buổi, ma lực và nhát chém hòa thành một. Bạn không còn cảm giác đang cầm kiếm — chỉ có ý định và kết quả.",
        "Cách luyện này đúng với bạn: thời gian như chậm lại, còn đường kiếm thì ngày càng gọn.",
    ],
    "vua": [
        "Có nhát chém trơn tru như nước, có nhát vẫn còn nặng nề. Bạn giữ vững nhịp và tiếp tục mài.",
        "Buổi tập trôi đều; bạn biết giới hạn vẫn còn đó, chỉ là chưa tìm ra cách chạm vào.",
    ],
    "kem": [
        "Ma lực cứ tản ra trước khi kịp tụ vào nhát chém — cách luyện này chưa khớp với lưu phái của bạn.",
        "Bạn cố ép nhanh hơn mà đường kiếm chỉ thêm gượng; bạn biết mình đang mài sai chỗ.",
    ],
}

# Giữa buổi Cấp 3: bổ sung cảm giác "đang chạm tới một thứ lớn hơn" khi Lĩnh Ngộ đã khá cao (qua `signs`).
PEAK_NOTE_S3 = ("*Lưu phái đã thấm vào xương tủy, nhưng nhát chém cuối cùng — thứ tuyệt kỹ mà bậc Siêu Cấp "
                "mới chạm tới — vẫn chưa chịu hiện hình. Bạn thấy mình đang đứng trước một ngưỡng cửa khác.*")

QTT_AWAKEN_FRAME = {
    "title": "☀️ Một Nhát Chém Ánh Sáng",
    "description": (
        "*Giữa một nhát chém, bạn thôi nghĩ về khoảng cách. Toàn bộ ma lực trong người dồn về một điểm, "
        "rồi buông ra cùng lúc. Không có tiếng động nào cả — chỉ một vệt sáng, và mục tiêu đã bị chém trước "
        "khi bạn kịp thấy mình vung kiếm. Khoảng cách giữa bạn và nó... đã không còn.*\n\n"
        "✨ **Bạn đã thức tỉnh Quang Tốc Trảm.**"
    ),
    "footer": None,
}

PROMOTION_FRAMES = {
    "awakening": {
        "title": "🌟 Bước Vào Siêu Cấp",
        "description": (
            "*Nhát chém cuối cùng tan đi, và tất cả những ai chứng kiến đều hiểu: bạn không còn đứng cùng hàng "
            "với kiếm sĩ thượng cấp nữa. Tuyệt kỹ tối thượng của lưu phái đã hoàn toàn thuộc về bạn.*\n\n"
            "🏅 **Bạn được công nhận là {title}.**"
        ),
        "footer": None,
    },
    "duel_champion": {
        "title": "🏅 Đặc Cách Siêu Cấp",
        "description": (
            "*Bạn chưa biết xài Quang Tốc Trảm — nhưng bạn đã hạ những kẻ đã thành thục nó. Với bậc thầy "
            "kia, thế là đủ: chiến thắng ấy chính là minh chứng đanh thép nhất.*\n\n"
            "🏅 **Bạn được đặc cách phong {title}.**\n"
            "*Danh hiệu đã có, nhưng nhát chém ánh sáng thì còn phải tự mình lĩnh ngộ.*"
        ),
        "footer": None,
    },
}

# ------------------------------------------------------------------
# CẤP 5 — KIẾM THUẬT VƯƠNG CẤP (trụ cột: data/sword_path_stage5.py::PILLARS_S5)
#   Hết bài để dạy: luôn tự luyện, không khuôn mẫu. Nhịp truyện: cô độc, phá khuôn, nanh vuốt.
# ------------------------------------------------------------------
_INTRO_S5_SELF = [
    "Không còn ai đứng trên bạn để chỉ dạy. Thầy cũ chỉ lặng lẽ nhìn bạn rồi quay đi — ông đã hết bài để truyền. Bạn ra sân một mình và hiểu rằng từ nay chỉ còn mình đối đáp với thanh kiếm.",
    "Giáo án ngày xưa thuộc đến mức nhắm mắt cũng múa được. Bạn đặt nó xuống và tự hỏi: nếu không còn khuôn nào, nhát kiếm kế tiếp sẽ ra sao?",
    "Ngoài sân chỉ còn gió và cái bóng của chính mình. Bạn rút kiếm, không theo bài, không theo thế — chỉ theo một thứ gì đó chưa có tên.",
]
INTRO_S5 = {"self": _INTRO_S5_SELF, "ban_nang": _INTRO_S5_SELF, "he_thong": _INTRO_S5_SELF,
            "thuc_chien": _INTRO_S5_SELF}   # Cấp 5 luôn tự luyện; alias để tra theo mode không KeyError

PILLAR_LINES_S5 = {
    "ung_bien": [
        "Bạn đổi cách đánh giữa chừng ba lần, mỗi lần đều ngay lúc đối thủ trong đầu vừa tưởng đã hiểu được bạn.",
        "Nhát đang chém dở bỗng quay thành một bước lùi, rồi thành một cú hất vai. Không ai dạy bạn chuyển như vậy — nó tự đến.",
    ],
    "hop_luu": [
        "Bạn mượn nhịp bước của một lưu phái khác, đặt vào đường kiếm của mình, và thấy chúng ăn khớp lạ kỳ.",
        "Thế thủ chảy vào thế công, thế công nhường chỗ cho một mánh lạc hướng. Ranh giới giữa các lưu phái mỏng đi trong tay bạn.",
    ],
    "sinh_tu": [
        "Bạn tự dồn mình vào thế không còn đường lui: một bên là lưỡi kiếm giả tưởng, một bên là vách đá. Thoát thân hoặc chết.",
        "Bạn đánh như thể đây là trận cuối cùng, và kẻ trong đầu bạn không hề nương tay.",
    ],
    "da_tinh": [
        "Bạn gợi lại cái đói muốn vượt lên trên tất cả, để nó cào xé cho tới khi cánh tay run lên vì khát khao.",
        "Bạn nhớ vị chiến thắng, rồi nhớ vị thua. Cả hai đều khiến nanh vuốt trong người bạn nhọn thêm.",
    ],
    "tuyet_ky": [
        "Bạn mài một đòn mà ngoài bạn không ai có: nó không thuộc lưu phái nào, chỉ mang dấu bàn tay bạn.",
        "Đường kiếm này bạn đã sửa hàng trăm lần. Bỏ bớt một chi tiết, thêm một chi tiết — cho tới khi nó thành của riêng mình.",
    ],
}

MID_S5 = {
    "tot": [
        "Giữa buổi, kiếm và người không còn tách rời. Bạn không đoán nổi nhát kế tiếp của chính mình, vậy mà thân thể luôn biết phải làm gì.",
        "Không còn khuôn nào gò bạn lại. Mỗi đường kiếm tự tìm chỗ của nó, và chỗ nào nó chọn cũng đúng.",
    ],
    "vua": [
        "Có nhát ứng biến sáng rực, có nhát chỉ là thói quen cũ khoác áo mới. Bạn biết đường còn dài và vẫn tiếp tục.",
        "Buổi tập trôi đều. Bạn chưa tìm ra thứ thật sự mới, nhưng cũng chưa chịu quay về lối cũ.",
    ],
    "kem": [
        "Bạn cố phá một khuôn rồi nhận ra mình chỉ đang lắp vào một khuôn khác. Phá khuôn bằng khuôn thì vẫn là khuôn.",
        "Đường kiếm gượng gạo như đang bắt chước chính mình. Bạn biết mình đang mài sai chỗ.",
    ],
}

# Siêu Cấp đã luyện chín nhưng chưa đủ tư cách Tranh Danh (thiếu QTT hoặc chưa phá được khuôn) — KHÔNG nói rõ thiếu gì.
PEAK_NOTE_S4 = ("*Siêu Cấp đã chín, nhưng có thứ gì đó vẫn chặn bạn trước ngưỡng cửa của bậc Vương. Có lẽ không nằm ở sức mạnh "
                "— mà ở chỗ bạn vẫn đánh theo một khuôn đã quá quen.*")
TITLE_MATCH_READY_NOTE = ("*Bạn cảm thấy mình đã đủ tư cách đứng trước một đối thủ ngang tầm để giành lấy danh hiệu Vương. "
                          "Chỉ còn một con đường: một trận đấu định danh — kẻ thắng có tất cả.*")

KING_PREMATCH_FRAME = {
    "title": "⚔️ Trận Định Danh",
    "description": (
        "*Võ đài lặng như tờ. Hai người đứng đối diện, và cả hai đều hiểu: sau trận này chỉ có một người được gọi là Vương. "
        "Không có điểm số, không có trọng tài — chỉ có kiếm.*"
    ),
    "footer": None,
}
KING_PROMOTION_FRAMES = {
    "title_match": {
        "title": "👑 Phong Kiếm Vương",
        "description": (
            "*Nhát kiếm cuối cùng dừng lại cách đối thủ một tấc. Tiếng ồn quanh võ đài tắt hẳn. Không ai cần tuyên bố — "
            "kẻ còn đứng vững đã là người duy nhất mang danh hiệu ấy.*\n\n"
            "👑 **Bạn được phong {title}.**\n"
            "*Từ nay không còn thầy nào dạy được bạn. Mọi bước đi tiếp theo phải tự mình mở ra — và đừng để nanh vuốt cùn đi.*"
        ),
        "footer": None,
    },
}
TITLE_MATCH_LOSS_FRAME = {
    "title": "🌑 Thua Trận Định Danh",
    "description": (
        "*Kẻ chiến thắng có tất cả; kẻ thua chỉ còn lại vết chém và một bài học. Bạn cần thời gian trước khi dám bước lên "
        "võ đài lần nữa — và lần sau, bạn phải đánh khác đi.*"
    ),
    "footer": None,
}


def build_king_promotion_story(*, school_key=None, class_name=None):
    """Khung phong Kiếm Vương cho cog gửi khi core.sword_path.record_duel_win() trả king_promoted=True
    (lên Vương xảy ra trong trận đấu, KHÔNG phải trong buổi luyện nên tách khỏi build_train_story)."""
    title = s4.hon_thu_title(school_key, 5) or s5.KING_TITLE
    promo = dict(KING_PROMOTION_FRAMES["title_match"])
    promo["description"] = promo["description"].format(title=title)
    if class_name:
        promo["title"] = f"{promo['title']} — {class_name}"
    return [dict(KING_PREMATCH_FRAME), promo]


SAINT_PREMATCH_FRAME = {
    "title": "⚔️ Thử Thánh",
    "description": (
        "*Không khán đài, không trọng tài. Đối diện bạn là kẻ đã chạm ngưỡng thần — và bạn đến không phải để học, "
        "mà để chứng minh mình đã không còn gì để học.*"
    ),
    "footer": None,
}
SAINT_PROMOTION_FRAMES = {
    "saint_trial": {
        "title": "🌟 Phong Kiếm Thánh",
        "description": (
            "*Nhát kiếm cuối cùng dừng lại. Đối thủ gục xuống, và tiếng thở của chính bạn là âm thanh duy nhất còn lại.*\n\n"
            "🌟 **Bạn được phong {title}.**\n"
            "*Từ nay không còn giáo trình nào dạy được bạn. Danh vị chỉ là danh vị — sức mạnh mới là thứ bạn mang theo, "
            "dù bạn nhận hay chối từ nó.*"
        ),
        "footer": None,
    },
}
SAINT_TRIAL_LOSS_FRAME = {
    "title": "🌑 Thua Thử Thánh",
    "description": (
        "*Ngưỡng thần không mở cho kẻ chỉ gần đủ. Bạn cần thời gian — và lần sau, phải là một nhát kiếm khác.*"
    ),
    "footer": None,
}


def build_saint_promotion_story(*, school_key=None, class_name=None):
    """Khung phong Kiếm Thánh cho cog gửi khi core.sword_path.record_duel_win() trả saint_promoted=True
    (lên Thánh xảy ra trong trận Thử Thánh, KHÔNG phải trong buổi luyện)."""
    title = s4.hon_thu_title(school_key, 6) or s6.SAINT_TITLE
    promo = dict(SAINT_PROMOTION_FRAMES["saint_trial"])
    promo["description"] = promo["description"].format(title=title)
    if class_name:
        promo["title"] = f"{promo['title']} — {class_name}"
    return [dict(SAINT_PREMATCH_FRAME), promo]


def build_saint_trial_loss_story():
    """Khung cho ứng viên THUA Thử Thánh (cooldown: core.sword_path.saint_trial_status()['cooldown'])."""
    return [dict(SAINT_TRIAL_LOSS_FRAME)]


def build_title_match_loss_story():
    """Khung cho ứng viên THUA trận định danh (cooldown: core.sword_path.title_match_cooldown_remaining)."""
    return [dict(TITLE_MATCH_LOSS_FRAME)]



def _talent_band(talent_key):
    mult = sp.TALENTS.get(talent_key, {}).get("mult", 1.0)
    if mult >= sp.TALENT_HIGH_MULT:
        return "high"
    if mult <= sp.TALENT_LOW_MULT:
        return "low"
    return None


def _fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def build_train_story(*, class_name, kind, mode, effort, xp_gain, fit_band="vua",
                      talent_key=None, mastery_exp=None, costs=None, verdict=None,
                      hint=None, teacher_name=None, rng=random,
                      stage=1, signs=None, awakened_now=False, block_revealed_now=False,
                      stuck_at_peak=False, school_key=None, school_mastered_now=False,
                      can_learn_next_school=False,
                      qtt_awakened_now=False, qtt_stuck=False, promoted_now=False,
                      promotion_path=None, luu_phan_don_signs=None,
                      extra_signs=None, title_match_ready=False, stuck_at_peak_s4=False):
    """Trả list frame.
    effort     : {pillar_key: công sức vừa cộng vào log buổi này} (chính là phần bạn ghi vào log).
    xp_gain    : điểm nhập môn vừa cộng.
    mastery_exp: EXP Thông Thạo vừa cộng (None = không hiện).
    costs      : {"Tên chỉ số": số ÂM đã bị trừ} nếu buổi luyện có tiêu hao (vd Đói/Khát) — None = không hiện.
    fit_band   : "tot" | "vua" | "kem" (kết quả band từ compute_fit / verdict).
    stage      : 1 (mặc định, hành vi cũ), 2 (Trung Cấp) hoặc 3 (Thượng Cấp: trụ cột/lời dẫn Cấp 3).
    Chỉ Cấp 2:
    signs            : list[(mốc, câu)] từ sword_path_stage2.new_signs() — dấu hiệu mơ hồ, KHÔNG hiện số.
    awakened_now     : True nếu buổi này vừa thức tỉnh MPKK -> thêm khung "Khoảnh Khắc Bừng Tỉnh".
    block_revealed_now: True nếu buổi này tiết lộ thể chất bài xích.
    stuck_at_peak    : True nếu đủ XP Cấp 2 mà chưa thức tỉnh -> ghi chú "cánh cửa".
    Cấp 3 + Cấp 4 (Quang Tốc Trảm, data/sword_path_stage4.py):
    signs                : (dùng cho cả Cấp 3/4) list[(mốc, câu)] từ sword_path_stage4.new_qtt_signs().
    qtt_awakened_now     : True nếu buổi này vừa thức tỉnh Quang Tốc Trảm -> khung "Một Nhát Chém Ánh Sáng".
    qtt_stuck            : True nếu Cấp 3 đã đủ XP lưu phái mà chưa đủ điều kiện Siêu -> ghi chú "ngưỡng cửa".
    promoted_now         : True nếu buổi này vừa lên Siêu Cấp (promotion_path = "awakening" | "duel_champion").
    luu_phan_don_signs   : list[câu] dấu hiệu Lưu/Phản Đòn (Thủy Thần) từ new_luu_phan_don_signs().
    stage 4              : trụ cột/lời dẫn Cấp 4 (PILLARS_S4); school_key vẫn dùng cho lời dẫn lưu phái.
    Cấp 4 + Cấp 5 (Vương Cấp, data/sword_path_stage5.py):
    extra_signs          : list[câu] dấu hiệu chữ của Phá Khuôn / Hợp Lưu / Dã Tính suy giảm (core.sword_path.extra_signs(res)).
    title_match_ready    : True (Cấp 4) nếu đã đủ tư cách Tranh Danh -> ghi chú "đấu định danh".
    stuck_at_peak_s4     : True (Cấp 4) nếu luyện chín Siêu Cấp mà chưa đủ tư cách -> ghi chú "khuôn quen".
    stage >= 5           : trụ cột/lời dẫn Cấp 5 (PILLARS_S5), luôn tự luyện. Phong Vương: build_king_promotion_story().
    Chỉ Cấp 3:
    school_key           : khoá lưu phái đang luyện (kiem_than/thuy_than/bac_than) -> lời dẫn trụ "luu_phai" theo lưu phái.
    school_mastered_now  : True nếu buổi này vừa luyện chín lưu phái -> thêm khung "Lưu Phái Viên Mãn".
    can_learn_next_school: True nếu đã đủ điều kiện học lưu phái kế (chưa tới MAX_SCHOOLS) -> ghi chú cuối kết quả.
    """
    pkey = "self" if kind in (None, "self") else (mode or "he_thong")
    who = f"cùng {teacher_name}" if teacher_name else ("một mình" if pkey == "self" else "theo giáo án")
    s2_on = stage == 2
    s3_on = stage == 3
    s5_on = stage >= 5
    s4_on = stage == 4
    if s5_on:
        # Cấp 6 (Thánh Cấp) dùng lời dẫn Cấp 5 nhưng tên trụ cột RIÊNG theo lưu phái (s6.pillars_for)
        intro_tbl, pillar_tbl, mid_tbl = INTRO_S5, PILLAR_LINES_S5, MID_S5
        pillar_defs = s6.pillars_for(school_key) if stage >= 6 else s5.PILLARS_S5
    elif s4_on:
        intro_tbl, pillar_tbl, mid_tbl, pillar_defs = INTRO_S4, PILLAR_LINES_S4, MID_S4, s4.PILLARS_S4
    elif s3_on:
        intro_tbl, pillar_tbl, mid_tbl, pillar_defs = INTRO_S3, PILLAR_LINES_S3, MID_S3, s3.PILLARS_S3
    elif s2_on:
        intro_tbl, pillar_tbl, mid_tbl, pillar_defs = INTRO_S2, PILLAR_LINES_S2, MID_S2, s2.PILLARS_S2
    else:
        intro_tbl, pillar_tbl, mid_tbl, pillar_defs = INTRO, PILLAR_LINES, MID, sp.PILLARS
    school_name = sp.SWORD_SCHOOLS.get(school_key, {}).get("name") if ((s3_on or s4_on or s5_on) and school_key) else None
    title_suffix = f" · {school_name}" if school_name else ""
    frames = [{"title": f"🗡️ Luyện tập — {class_name}{title_suffix}",
               "description": f"*{rng.choice(intro_tbl.get(pkey, intro_tbl['he_thong']))}*\n\n*(Buổi luyện {who}.)*",
               "footer": None}]

    top = sorted(((k, v) for k, v in (effort or {}).items() if v and v > 0), key=lambda kv: -kv[1])[:3]
    if top:
        lines = []
        for k, v in top:
            name = pillar_defs.get(k, {}).get("name", k)
            choices = pillar_tbl.get(k, ['Bạn miệt mài luyện tập.'])
            if s3_on and k == "luu_phai" and school_key in LUU_PHAI_LINES:
                choices = LUU_PHAI_LINES[school_key]
            elif s4_on and k == "luu_phai" and school_key in LUU_PHAI_LINES_S4:
                choices = LUU_PHAI_LINES_S4[school_key]
            lines.append(f"*{rng.choice(choices)}*\n▲ **{name}**: +{_fmt(v)}")
        frames.append({"title": "💪 Quá trình luyện", "description": "\n\n".join(lines), "footer": None})

    mid = rng.choice(mid_tbl.get(fit_band, mid_tbl["vua"]))
    tb = _talent_band(talent_key)
    if tb:
        mid += "\n" + TALENT_NOTE[tb]
    if s2_on or s3_on or s4_on or s5_on:
        for _mark, text in (signs or ()):   # dấu hiệu bản năng / lĩnh ngộ: chỉ chữ, không số
            mid += "\n\n" + text
    for text in (luu_phan_don_signs or ()):  # Thủy Thần: Lưu / Phản Đòn tiến bộ
        mid += "\n\n" + text
    for text in (extra_signs or ()):         # Cấp 4/5: Phá Khuôn, Hợp Lưu, Dã Tính suy giảm (chỉ chữ)
        mid += "\n\n" + text
    frames.append({"title": "🌀 Giữa buổi", "description": f"*{mid}*", "footer": None})
    if s2_on and awakened_now:
        frames.append(dict(AWAKEN_FRAME))
    if s2_on and block_revealed_now:
        frames.append(dict(BLOCK_REVEAL_FRAME))
    if (s3_on or s4_on) and qtt_awakened_now:
        frames.append(dict(QTT_AWAKEN_FRAME))
    if promoted_now:
        pf = dict(PROMOTION_FRAMES.get(promotion_path or "awakening", PROMOTION_FRAMES["awakening"]))
        pf["description"] = pf["description"].format(title=s4.school_title(school_key))
        frames.append(pf)
    if s3_on and school_mastered_now:
        mastered = dict(SCHOOL_MASTERED_FRAME)
        mastered["description"] = mastered["description"].format(school=school_name or "lưu phái này")
        frames.append(mastered)

    xp_label = "Điểm vương cấp" if s5_on else "Điểm siêu cấp" if s4_on else "Điểm thượng cấp" if s3_on else ("Điểm thành thục" if s2_on else "Điểm nhập môn")
    res = [f"▲ **{xp_label}**: +{_fmt(xp_gain)}"]
    if mastery_exp:
        res.append(f"▲ **EXP Thông Thạo**: +{_fmt(mastery_exp)}")
    for name, delta in (costs or {}).items():
        if delta:
            res.append(f"▼ **{name}**: {_fmt(delta)}")
    if verdict:
        res.append(f"\n{verdict}")
    if hint:
        res.append(f"*{hint}*")
    if s2_on and stuck_at_peak and not awakened_now:
        res.append(PEAK_NOTE)
    if s3_on and qtt_stuck and not qtt_awakened_now and not promoted_now:
        res.append(PEAK_NOTE_S3)
    if s3_on and can_learn_next_school:
        res.append(LEARN_NEXT_NOTE)
    if s4_on and title_match_ready:
        res.append(TITLE_MATCH_READY_NOTE)
    elif s4_on and stuck_at_peak_s4:
        res.append(PEAK_NOTE_S4)
    frames.append({"title": "📋 Kết quả buổi luyện", "description": "\n".join(res), "footer": None})
    return frames


# ------------------------------------------------------------------
# Cách cog phát (dán vào chỗ hiện đang gửi embed kết quả luyện tập).
# ------------------------------------------------------------------
PLAY_SNIPPET = '''
import asyncio, discord
from data import sword_train_story as story

async def play_train_story(interaction, frames, color=0x2E6F95):
    def emb(f):
        e = discord.Embed(title=f["title"], description=f["description"], color=color)
        if f.get("footer"): e.set_footer(text=f["footer"])
        return e
    msg = await interaction.followup.send(embed=emb(frames[0]), wait=True)
    for f in frames[1:]:
        await asyncio.sleep(story.FRAME_DELAY_SECONDS)
        await msg.edit(embed=emb(f))
    return msg
'''
