"""data/black_silence_flashback.py

Kịch bản "Hồi Ức" (flashback) của The Black Silence (Roland) khi Angelica TỬ VONG
(HP <= 0) — xem core/battle.py::_check_angelica_death_flashback() (PvP) và
core/dungeon_battle.py (Dungeon) để biết nơi cờ này được set, và
cogs/combat.py::_play_angelica_death_flashback() (async, có discord) để biết
nơi kịch bản này THỰC SỰ được gửi ra kênh Discord theo đúng nhịp thời gian.

Cấu trúc:
    ANGELICA_DEATH_FLASHBACK: list[dict], mỗi phần tử là 1 "Hồi Ức" gồm:
        {
            "title": "Hồi Ức 1",
            "beats": [
                {"type": "text", "content": "..."},   # 1 tin nhắn thường
                {"type": "image", "url": "https://..."},  # 1 embed CHỈ có ảnh
                ...
            ],
        }

Định dạng nội dung (beat "text"):
    - Beat đầu tiên của MỖI Hồi Ức là tiêu đề in đậm dạng "**Hồi Ức N:**" —
      gửi như 1 tin nhắn thường riêng biệt (KHÔNG gộp chung dòng với beat kế).
    - Lời DẪN CHUYỆN (narration) -> in nghiêng bằng cặp dấu `*` của Discord.
    - Lời THOẠI (câu nói trực tiếp, có ngoặc kép) -> bọc trong dấu `` ` `` (code
      inline) của Discord thay vì in nghiêng, để tách biệt rõ với lời dẫn.

Nhịp độ hiển thị (xử lý ở tầng Cog, module này KHÔNG tự gửi gì cả):
    - Mỗi "beat" trong CÙNG 1 Hồi Ức cách nhau 10 giây (BEAT_DELAY_SECONDS).
    - Giữa 2 Hồi Ức liên tiếp cũng cách nhau 10 giây (MEMORY_DELAY_SECONDS).
    - "type": "text" -> gửi 1 tin nhắn thường (KHÔNG bọc embed).
    - "type": "image" -> gửi 1 embed CHỈ set_image(url=...), không title/description,
      y hệt 1 "tin nhắn" riêng biệt như các beat text khác.
"""

BEAT_DELAY_SECONDS = 10     # Khoảng cách giữa 2 "beat" (tin nhắn/embed ảnh) trong CÙNG 1 Hồi Ức
MEMORY_DELAY_SECONDS = 10   # Khoảng cách giữa Hồi Ức này và Hồi Ức kế tiếp

# Màu embed dùng riêng cho các beat "image" trong flashback — đen tuyền, đồng bộ
# với tông "The Black Silence" (0x1B1B1B, xem cogs/combat.py chỗ build embed vũ khí).
FLASHBACK_IMAGE_COLOR = 0x1B1B1B


def _text(content: str) -> dict:
    return {"type": "text", "content": content}


def _image(url: str) -> dict:
    return {"type": "image", "url": url}


def _title(number: int) -> dict:
    """Beat tiêu đề in đậm mở đầu mỗi Hồi Ức, VD '**Hồi Ức 1:**'."""
    return _text(f"**Hồi Ức {number}:**")


def _narr(content: str) -> dict:
    """Beat lời DẪN CHUYỆN — in nghiêng bằng `*...*`."""
    return _text(f"*{content}*")


def _line(content: str) -> dict:
    """Beat lời THOẠI trực tiếp — bọc trong dấu `` ` `` (code inline) thay vì in nghiêng."""
    return _text(f"`{content}`")


ANGELICA_DEATH_FLASHBACK: list[dict] = [
    {
        "title": "Hồi Ức 1",
        "beats": [
            _title(1),
            _narr(
                "Ngay sau khi vào văn phòng Charles, tôi được giao nhiệm vụ trấn áp Bloody Night, "
                "và đó là lần đầu tôi gặp Angelica."
            ),
            _narr(
                "Cô ấy đọc thơ ngay trước mặt tôi bằng một đoạn trong bài \"Lời cầu nguyện cho nỗi "
                "đau tình yêu\" của Francis Jammes. Tôi cười khẩy, cợt nhả và coi đó là trò trẻ con."
            ),
            _narr("Rồi một cú đấm bằng hạt dẻ ngọt bay thẳng vào mặt tôi."),
            _narr("Tôi làu bàu, dọa rằng sẽ trả lại một cú đau hơn."),
            _narr(
                "Cô ấy đáp lại: không phải một, mà ba cú. Và ra tay ngay để chứng minh đó không "
                "phải chuyện đùa."
            ),
            _image(
                "https://media.discordapp.net/attachments/1517544848918450191/1531296978091380736/"
                "image.png?ex=6a68b2f1&is=6a676171&hm=f2fbddbc27d8cc9bb0f60dd3bfda7d2890ecb33c2312c0"
                "bf8ffa3dfa8df1294e&=&format=webp&quality=lossless&width=1556&height=876"
            ),
            _narr("Cô ấy hỏi tôi:"),
            _line(
                "\"Cũng hân hạnh được gặp anh. Tôi nghe nói lúc nào anh cũng đeo mặt nạ. Nghe đâu "
                "tài nghệ của anh cũng khá có tiếng. Có lý do gì đặc biệt khiến anh không tháo nó ra "
                "không?\""
            ),
            _narr("Tôi không trả lời... Lúc đó tôi chưa từng trả lời ai chuyện đó cả."),
        ],
    },
    {
        "title": "Hồi Ức 2",
        "beats": [
            _title(2),
            _narr(
                "Sau nhiệm vụ khiến tôi mất đi nhiều đồng đội, tôi rệu rã đến mức bắt đầu nói những "
                "điều tôi chưa từng hé môi. Angelica hỏi lại câu cũ về chiếc mặt nạ. Tôi né tránh và "
                "bảo cô ấy tập trung vào công việc đi."
            ),
            _narr(
                "Để rồi vào một đêm, cô ấy ngủ quên trong lúc làm nhiệm vụ và gặp ác mộng. Khi tỉnh "
                "dậy, cô ấy than phiền vì bị tôi đấm cho một cú đau điếng. Và khi đã bình tĩnh lại, "
                "cô ấy vẫn kiên trì hỏi tôi một lần nữa."
            ),
            _narr(
                "Lần đó tôi đã nói... Tôi kể cho cô ấy nghe về những điều khủng khiếp mà tôi đã "
                "chứng kiến trong cuộc Chiến tranh Khói. Kể từ đó tôi luôn đeo mặt nạ để không phải "
                "đối diện với cái thành phố ghê tởm này, cũng như với chính bản thân mình."
            ),
            _narr("..."),
        ],
    },
    {
        "title": "Hồi Ức 3",
        "beats": [
            _title(3),
            _image(
                "https://cdn.discordapp.com/attachments/1517544848918450191/1531297251396161636/"
                "image.png?ex=6a68b332&is=6a6761b2&hm=52a1853f22843d3c4387e65372daba4081bb23da9fed6"
                "e1840bc15d618bae2f9&"
            ),
            _narr(
                "Hai năm truy đuổi. Cuối cùng chúng tôi cũng tìm ra chỗ ở của Elena, kẻ đã được tôn "
                "xưng là ngôi sao của thành phố."
            ),
            _narr(
                "Tôi lo lắng vì gần bắt được ả để rồi suýt bị tấn công. Angelica đã lao vào đỡ đòn "
                "thay tôi và rồi ngã xuống."
            ),
            _narr(
                "Sau khi tôi hạ gục Elena, tôi chạy đến, lay mạnh người cô ấy, hét lên bảo tỉnh lại. "
                "Tôi chửi rủa cô ấy một cách lạnh lùng, nói còn chưa chết đâu."
            ),
            _narr(
                "Cô ấy tỉnh dậy, than đau đến mức tưởng mình sắp chết, rồi hỏi tôi có cho cô ấy nhìn "
                "mặt mình không... vì cô ấy không chắc liệu tôi có thật sự lo lắng hay không, khi "
                "không thể thấy biểu cảm của tôi đằng sau chiếc mặt nạ."
            ),
            _narr(
                "Tôi chần chừ không muốn tháo mặt nạ. Tôi nói tôi không tự hào về những điều xấu xa "
                "mình đã thấy trong thành phố này, và không muốn ai nhìn thấy gương mặt méo mó của tôi."
            ),
            _narr("Nhưng Angelica đã đập vỡ chiếc mặt nạ đó."),
            _line(
                "\"... Đúng là một gương mặt có vấn đề thật. Nhưng chắc là tại anh lo lắng cho tôi "
                "đúng không? Cũng đáng để ngắm đấy chứ. Tôi không hiểu sao anh cứ muốn gánh hết mọi "
                "chuyện của cái thành phố này lên vai mình. Nhưng mà việc nào ra việc đấy. Anh biết "
                "mà?\""
            ),
            _image(
                "https://media.discordapp.net/attachments/1517544848918450191/1531297553428250654/"
                "image.png?ex=6a68b37a&is=6a6761fa&hm=425197bcf6242ce64f965e1437eeafe34b6988cf6f951"
                "359382f44d2eeaa4064&=&format=webp&quality=lossless&width=1560&height=869"
            ),
            _image(
                "https://media.discordapp.net/attachments/1517544848918450191/1531298189766824007/"
                "image.png?ex=6a68b412&is=6a676292&hm=73fdc93dc1dc42148a38ae44f24cc7e616da6b8a9aa8e"
                "441b8997c14e741c6d4&=&format=webp&quality=lossless&width=1184&height=653"
            ),
        ],
    },
    {
        "title": "Hồi Ức 4",
        "beats": [
            _title(4),
            _narr(
                "Chuyến công tác đến quận 25. Tôi dẫn Angelica đến quán ăn cũ, chỗ tôi từng ăn trưa "
                "ngon lành hồi trước."
            ),
            _image(
                "https://media.discordapp.net/attachments/1517544848918450191/1531298380238684210/"
                "image.png?ex=6a68b43f&is=6a6762bf&hm=2a2fe7dc647d862a2742e7adf5ab3560573c8166b1e1e0"
                "582d366ba6e2f43165&=&format=webp&quality=lossless&width=781&height=434"
            ),
            _narr(
                "Cô ấy chê đó là quán xập xệ, sau khi phải đi bộ hơn một tiếng qua con hẻm lạnh cóng "
                "cho buổi hẹn đầu tiên của chúng tôi. Cô ấy bảo mình ghen vì tôi thân với Olivier "
                "quá, khiến tôi bối rối."
            ),
            _image(
                "https://cdn.discordapp.com/attachments/1517544848918450191/1531298565362683944/"
                "image.png?ex=6a68b46c&is=6a6762ec&hm=69c0b4a62d0c84702d4bd25dec230c53274c082d2dd400"
                "1f9cd80b71f88a29&"
            ),
            _narr(
                "Cô ấy nhận ra tôi có chuyện muốn nói. Tôi định hỏi liệu cô ấy đã biết chưa... thì "
                "một cuộc gọi khẩn cấp cắt ngang."
            ),
            _narr("Cuối cùng, không chịu nổi nữa, chính cô ấy là người chủ động tỏ tình, và tôi đã đồng ý."),
            _image(
                "https://cdn.discordapp.com/attachments/1517544848918450191/1531299262124523720/"
                "image.png?ex=6a68b512&is=6a676392&hm=ea944f0521cb21d2fd4689e3486c0b9d75c3218e4e006"
                "c53d5eab116a55d0c08&"
            ),
            _narr(
                "(Điều tôi định nói lúc đó thật ra chỉ là... cô ấy làm vỡ một món đồ xịn từ xưởng "
                "mực mà tôi mới mua mấy hôm trước trong lúc đang thử nó...)"
            ),
        ],
    },
    {
        "title": "Hồi Ức 5",
        "beats": [
            _title(5),
            _narr(
                "Sau bao chuyện, chúng tôi cưới nhau. Angelica nghỉ việc để lo cho gia đình. Chúng "
                "tôi mua một căn nhà trong con hẻm nhỏ ở quận 9 ở chỗ mà người ta gọi là \"hẻm âm "
                "nhạc\". Lúc đó, vợ tôi đang mang thai."
            ),
            _narr(
                "Tôi, giờ đây sắp lên chức bố đã liên hệ người phụ trách để đòi bồi thường cho cuộc "
                "Chiến tranh Khói trước kia, mong giành được suất chuyển vào Tổ cho gia đình mình."
            ),
            _narr("Câu trả lời duy nhất nhận được: Ai từng tham gia Chiến tranh Khói đều không được vào Tổ."),
            _narr("Tôi suy sụp. Vợ tôi an ủi và cô ấy nói không thích Tổ đâu, vì ở đó lắm luật lệ và bẩn thỉu."),
            _narr(
                "Cô ấy nói đây là hẻm phố nơi mà sức mạnh mới là tiêu chuẩn, nên chẳng ai dễ dàng "
                "động đến chúng tôi được."
            ),
            _narr(
                "Và cô ấy cũng sẽ hứa rằng không bao giờ tỏ ra u ám như trước nữa, và dặn tôi đừng "
                "tự trách bản thân nếu có chuyện gì xảy ra vì kiểu gì tôi cũng sẽ dính rắc rối thôi."
            ),
            _image(
                "https://media.discordapp.net/attachments/1517544848918450191/1531299704858480652/"
                "image.png?ex=6a68b57b&is=6a6763fb&hm=b23a65b5122ed110116713f95f310a01522f25d79442e"
                "bfe0fe7b9d8b8d3b188&=&format=webp&quality=lossless&width=1559&height=878"
            ),
        ],
    },
    {
        "title": "Hồi Ức 6",
        "beats": [
            _title(6),
            _narr(
                "Vì vẫn còn tiếc nuối vì không được vào Tổ, tôi nhận lời giúp Olivier, là bạn học cũ "
                "cho một chuyến công tác ở quận 25. Angelica nhìn phản ứng của tôi là biết ngay đây "
                "là nhiệm vụ nguy hiểm."
            ),
            _narr(
                "Lúc tôi cố giấu chuyện đó nhưng cô ấy nhẹ nhàng để tôi đi và chỉ dặn về nhớ mua "
                "bánh xèo hành lá, cũng như khuyên tôi nên cẩn thận vì trời lạnh."
            ),
            _narr(
                "Tôi làm xong nhiệm vụ thật nhanh, định bụng mang về cho cô ấy phần bánh xèo hành lá "
                "còn nóng, đã cho vào hộp giữ trạng thái bằng năng lực singularity của Công ty U."
            ),
            _narr(
                "Không lâu sau khi hiện tượng Đêm Trắng và Đêm Đen xảy ra, nghệ sĩ dương cầm méo mó "
                "lần đầu xuất hiện ở quận 9."
            ),
            _narr("..."),
        ],
    },
    {
        "title": "Hồi Ức 7",
        "beats": [
            _title(7),
            _line(
                "\"Ngày hôm đó, thế giới của tôi lại vỡ vụn thêm lần nữa. Đó là khởi đầu của một "
                "ngày mà tôi chỉ biết ngoái nhìn lại phía sau. Không còn gì để tôi có thể nhìn thấy "
                "nữa. Tôi chém xuống bất cứ thứ gì tôi có thể chạm tới, bất cứ thứ gì tôi nghi ngờ.\""
            ),
            _narr(
                "Nghệ sĩ dương cầm đã giết 300.000 người, khoảng 80% cư dân hẻm quận 9 và trong đó "
                "có Angelica."
            ),
            _narr(
                "Vợ tôi, dù đang mang thai nhưng cô ấy vẫn chiến đấu đến hơi thở cuối cùng vì là một "
                "Fixer độc nhất."
            ),
            _narr(
                "Nhưng cuối cùng, cô ấy bị giết ngay trước mắt tôi, cùng đứa con chưa kịp chào đời, "
                "giữa những nốt nhạc đỏ thẫm bắn tung tóe khắp nơi."
            ),
            _narr("Ánh mắt tôi dừng lại nơi xác vợ mình. Tôi tự tay giết chết nghệ sĩ dương cầm đó."),
            _narr(
                "Rồi tôi tự trách bản thân, bắt đầu oán trách cả cái thành phố này. Tại sao thứ hạnh "
                "phúc mà tôi phải vất vả lắm mới có được lại biến mất dễ dàng đến thế."
            ),
            _narr(
                "Nhân danh việc truy tìm nguyên nhân của sự méo mó, tôi phát điên, tấn công bất kỳ "
                "ai, tội phạm, tổ chức, hay Fixer nào, chỉ cần bị tình nghi dù chỉ chút ít. Cuối cùng "
                "tôi bị giáng cấp từ hạng 1 xuống hạng 9."
            ),
            _narr(
                "Tôi sống những ngày đó trong tuyệt vọng đến mức nằm xuống với bộ đồ và toàn thân "
                "dính đầy máu. Rồi có ai đó gợi ý, và tôi tìm đến thư viện."
            ),
            _image(
                "https://media.discordapp.net/attachments/1517544848918450191/1531299836752560269/"
                "image.png?ex=6a68b59b&is=6a67641b&hm=311d46987fdb6bab5840b8428066d6407d4106b35f6bf7"
                "2e44e91f19bc8a6e2&=&format=webp&quality=lossless&width=633&height=479"
            ),
        ],
    },
]