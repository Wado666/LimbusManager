"""data/identity_tiers.py

Bảng Cấp CỐ ĐỊNH (Zayin~Waw) cho TỪNG id_key trong data/identities.py -> IDENTITY_DB —
THAY THẾ cơ chế random theo khoảng (APOC_MOB_TIER_RANGE/APOC_BOSS_TIER_RANGE cũ ở
core/lcorp.py) cho hệ Quái/Boss "Thoát Ra" từ Đợt Tràn (capture_apoc_abnormality()).

⚠️ Module PURE DATA (KHÔNG import discord, KHÔNG import config) — theo đúng quy ước
data/artifacts.py, data/sinners.py.

===================================================================
NGUỒN XẾP CẤP — 2 NHÓM:
===================================================================
1. Id LÀ chính 1 E.G.O THẬT được trích xuất từ 1 Abnormality (tra được Cấp thật trên
   limbuscompany.wiki.gg, thang Zayin/Teth/He/Waw/Aleph CHÍNH THỨC của game gốc):
       - "solemn lament"  -> E.G.O "Solemn Lament" (Yi Sang)    = HE   (confirmed wiki.gg)
       - "ardor blossom"  -> E.G.O "Ardor Blossom Star" (Faust) = HE   (confirmed wiki.gg)
       - "talisman"       -> E.G.O "Red Sheet" (Sinclair), nguồn từ Abnormality
         "So That No One Will Cry" = TETH-class -> xếp TETH (wiki không ghi thẳng Cấp
         E.G.O của riêng "Red Sheet", dùng Cấp Abnormality nguồn làm căn cứ gần nhất).

   ⚠️ "contempt awe" KHÔNG thuộc nhóm này dù trùng tên với 1 E.G.O WAW thật (E.G.O
   "Contempt, Awe" của Ryōshū) — id trong bot khớp đúng skill "Cascading Gaze of Awe
   Underneath Contempt" của Identity gacha "N Corp. E.G.O::Contempt, Awe Ryōshū" (3-Star,
   Season 6), CHỈ lấy cảm hứng theo món E.G.O đó, KHÔNG PHẢI chính món E.G.O -> không
   mang Cấp Zayin-Aleph thật nào, xếp ở NHÓM 2 bên dưới (bản đầu từng nhầm gộp chung 2
   thứ này, xếp sai thành WAW — đã sửa lại).

2. Id KHÔNG mang Cấp Zayin-Aleph thật nào (Identity gacha thường 3-Star, hoặc nhân vật/
   boss của Library of Ruina — Black Silence, Rien, Angelica — hoàn toàn ngoài thang
   Cấp của Limbus Company) -> ước lượng theo SỨC MẠNH THẬT NGOÀI GAME GỐC (danh tiếng/
   vai trò meta trên wiki, tra qua data/sinners.py để biết Identity đó thuộc Sinner
   nào) kết hợp SỨC MẠNH TRONG CHÍNH BOT (HP/ATK/DEF từ data/identities.py) — sức mạnh
   thật NGOÀI GAME được ưu tiên hơn khi 2 nguồn lệch nhau, vì đó mới là "sức mạnh của
   id đó" theo đúng yêu cầu, không phải riêng con số nội bộ bot tự bịa:
       - "butler"                                  -> ZAYIN (thấp nhất trong bot)
       - "heishou pack mao branch adept - faust", "sancho", "contempt awe" -> HE (ngang Solemn Lament/
         Ardor Blossom) — "sancho" map tới "The Manager of La Manchaland" Don Quixote,
         NGOÀI GAME là 1 DPS top-tier meta ("Manager Don", Prydwen Institute); "contempt
         awe" map tới Identity "N Corp. E.G.O::Contempt, Awe Ryōshū", NGOÀI GAME xếp
         dạng "Status Specialist" tầm trung, khá tanky (7 Protection) — không hề yếu
         nhưng cũng không đỉnh cao, He hợp lý hơn cả Teth (bản trước) lẫn Waw (bản sau,
         nhầm với món E.G.O thật — xem cảnh báo ở NHÓM 1 phía trên).
       - "priest"                                  -> HE (không phải WAW như bản đầu)
         — "priest" map tới "The Priest of La Manchaland" Gregor, NGOÀI GAME hiện chỉ
         xếp B-tier (tầm trung, KHÔNG top meta) trên Prydwen; điểm mạnh thật của nó là
         "HP cao nhất game" (tank) chứ không phải sát thương/độ nguy hiểm cỡ boss thật
         — xếp ngang Black Silence/Rien/Angelica (WAW) là quá tay, hạ xuống HE cho khớp
         cả 2 nguồn (ATK 4-6 trong bot cũng thấp nhất nhóm "Identity thường").
       - "shi faust", "angelica",
         "the index nursefather - rien",
         "the black silence"                        -> WAW (mạnh nhất bot hiện có) —
         3 id sau CHÍNH LÀ nhân vật/boss Library of Ruina (ngoài 12 Sinner).
       - "ryoshu blade"                              -> WAW — ⚠️ SỬA LẠI: "ryoshu blade"
         = "Blade of the House of Spiders Ryōshū" là 1 Identity gacha 3-Star THẬT của
         Limbus Company (Season 7, phát hành 14/5/2026), thuộc CHÍNH Sinner Ryōshū —
         verified qua limbuscompany.wiki.gg + prydwen.gg. KHÔNG PHẢI nhân vật/boss
         Library of Ruina (bản trước ghi nhầm y hệt lỗi từng mắc với "contempt awe" ở
         NHÓM 1, xem cảnh báo trên) — nó đứng ở NHÓM 2 THẬT, đánh giá qua sức mạnh
         NGOÀI GAME (Prydwen xếp SSS/"Endgame", mô tả "Strongest ID in the game at the
         moment of her release") kết hợp sinner_key = "ryoshu" (xem data/sinners.py,
         MỚI bổ sung ở bản sửa này). Việc bot GIỮ nó ở mức WAW + hạn chế /equip
         (RESTRICTED_IDENTITY_KEYS) là quyết định CÂN BẰNG GAMEPLAY riêng của bot (do
         độ mạnh thật ngoài game), KHÔNG PHẢI vì nó thuộc Library of Ruina.

⚠️ TRẦN CẤP HIỆN TẠI = WAW (theo yêu cầu) — dù về sau wiki xác nhận 1 E.G.O nào đó thật
sự là ALEPH, get_identity_tier() dưới đây vẫn KẸP TRẦN ở "waw", KHÔNG tự ý vượt lên
Aleph. Muốn mở Aleph thật thì đổi trực tiếp tier tương ứng trong IDENTITY_TIER bên dưới
thành "aleph" (core/corrosion_tiers.py::TIER_ORDER đã có sẵn "aleph", không cần sửa gì
thêm ở đó).

Id mới thêm vào IDENTITY_DB sau này mà CHƯA có mặt ở đây -> get_identity_tier() trả về
None (không đoán bừa) — nơi gọi (core/lcorp.py) tự fallback về khoảng random cũ
(APOC_MOB_TIER_RANGE/APOC_BOSS_TIER_RANGE) cho tới khi bạn bổ sung entry thật vào đây.
"""

IDENTITY_TIER: dict[str, str] = {
    # --- Zayin (yếu nhất hiện có trong bot) ---
    "butler": "zayin",

    # --- Teth ---
    "talisman": "teth",       # Red Sheet <- "So That No One Will Cry" (TETH-class, wiki)

    # --- He ---
    "solemn lament": "he",    # Solemn Lament (Yi Sang) = HE E.G.O, confirmed wiki.gg
    "ardor blossom": "he",    # Ardor Blossom Star (Faust) = HE E.G.O, confirmed wiki.gg
    "heishou pack mao branch adept - faust": "waw",
    "sancho": "he",           # = "The Manager of La Manchaland" Don Quixote — DPS
                               # top-tier meta ngoài game thật (Prydwen), không phải
                               # id yếu dù stat thô trong bot khiêm tốn.
    "contempt awe": "he",     # = Identity "N Corp. E.G.O::Contempt, Awe Ryōshū" (KHÔNG
                               # phải chính món E.G.O WAW cùng tên — xem cảnh báo NHÓM 1
                               # ở docstring) — Status Specialist tầm trung/tanky ngoài
                               # game, không xứng Waw.
    "priest": "he",           # = "The Priest of La Manchaland" Gregor — B-tier ngoài
                               # game (tầm trung, tank HP cao nhất game chứ không phải
                               # sát thương/nguy hiểm cỡ boss thật), KHÔNG xứng Waw.

    # --- Waw (mạnh nhất hiện có trong bot, kẹp trần theo docstring ở trên) ---
    "shi faust": "waw",
    "angelica": "waw",
    "the index nursefather - rien": "waw",
    "the black silence": "waw",
    "ryoshu blade": "waw",  # Identity gacha THẬT của Sinner Ryōshū (Season 7, KHÔNG
                              # phải Library of Ruina) — WAW là quyết định cân bằng do
                              # độ mạnh thật ngoài game, xem docstring ở trên.
    "the thumb nursefather - rodion": "waw",  # Identity gacha 3-Star THẬT của Sinner Rodion
                              # (Season 7, KHÔNG phải Library of Ruina) — WAW là quyết định cân bằng
                              # boss-id của bot (give-only, không xuất hiện trong Dungeon).
    "mortenax blade": "waw",  # ⚠️ OC re-skin THUẦN của bot (theo nhân vật Honkai: Star
                                # Rail, KHÔNG PHẢI Identity/E.G.O thật nào của Limbus
                                # Company) — KHÔNG có nguồn wiki.gg/prydwen.gg nào để
                                # tra Cấp thật như 2 nhóm ở trên. Xếp WAW THUẦN theo
                                # quyết định cân bằng riêng của bot: vừa được nâng
                                # thành Id Boss giới hạn (cogs/identity.py::
                                # RESTRICTED_IDENTITY_KEYS), vừa sở hữu bộ kit riêng
                                # nặng đô nhất hiện có (Nhục Thân Bất Hoại giảm tới 90%
                                # sát thương nhận vào, Blazing Flames biến hình, Karma
                                # tự trigger đòn phụ miễn phí — xem core/mortenax.py) —
                                # ngang hàng các id Boss/Library of Ruina khác đang giữ
                                # trần WAW của bot.
}


def get_identity_tier(id_key: str | None) -> str | None:
    """Tra Cấp CỐ ĐỊNH của 1 id_key — None nếu id_key rỗng hoặc CHƯA có mặt trong
    IDENTITY_TIER (id mới thêm, chưa kịp xếp hạng thủ công) — nơi gọi tự quyết định
    fallback (KHÔNG đoán bừa ở đây)."""
    if id_key is None:
        return None
    return IDENTITY_TIER.get(id_key)