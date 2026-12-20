"""core/npc_knowledge.py

Distiller 3 TẦNG cho NPC AI (core/npc_ai.py) — biến TOÀN BỘ data/*.py (dict Python
THẬT, KHÔNG phải văn bản tay) thành kiến thức gọn NPC có thể "biết", để NPC không chỉ
đọc lại cogs/guide.py (mô tả CÁCH CHƠI) mà còn nắm được SỐ LIỆU/CƠ CHẾ thật, từ đó suy
luận (so sánh, tính toán, giải thích tại sao) thay vì chỉ lặp lại y nguyên 1 đoạn text.

===================================================================
KIẾN TRÚC:
===================================================================
Tầng 0 — DISTILL (chạy ĐÚNG 1 LẦN lúc import module này — bot khởi động — cache RAM
    trong 2 biến toàn cục bên dưới, KHÔNG tốn gì thêm mỗi lượt chat):
        TOPIC_FACTS[topic_key]  -> str   Tóm tắt SỐ LIỆU gọn của 1 nhóm hệ thống (VD
                                          "trang_bi_vu_khi"/"_giap"/"_phu_kien"/"_khien":
                                          liệt kê archetype/Cấp Bậc từng loại trang bị
                                          riêng, mỗi dòng 1 dòng — SỬA BUG 413: tách
                                          từ 1 khối "trang_bi" chung, xem ghi chú
                                          "SỬA BUG 413" ở _TOPIC_BUILDERS bên dưới).
        ENTITY_INDEX[tên_thường]-> str   Chi tiết ĐÚNG 1 item/skill/id CỤ THỂ, tra theo
                                          tên riêng (không dấu, viết thường) — dùng cho
                                          module quá to để tóm hết trong TOPIC_FACTS
                                          (weapon_skills, personal_skills, identities,
                                          egos, shops, guild_quests, guild_supplies,
                                          monster_materials, recipes, artifacts,
                                          dungeon_gifts_db, injury_status, accessories...).

Tầng 1 — INDEX (biến TOPIC_INDEX_TEXT, LUÔN nhét vào MỌI system prompt — chỉ
    ~len(TOPIC_LABELS) dòng, siêu rẻ token) — danh sách tên các nhóm hệ thống NPC biết,
    để AI tự biết "có thể hỏi thêm gì" dù lượt đó không khớp từ khoá nào.

Tầng 2 — build_context(player_message) (gọi MỖI lượt chat, từ core/npc_ai.py ngay
    trước khi build system prompt):
        1. Luôn có TOPIC_INDEX_TEXT.
        2. Match từ khoá trong câu hỏi người chơi -> kéo đúng TOPIC_FACTS liên quan
           (KHÔNG kéo hết mọi nhóm — VD hỏi "sao vào dungeon" chỉ kéo đúng nhóm
           "dungeon", không kéo cả "gacha"/"thap_zenith").
        3. Quét thêm TÊN RIÊNG khớp ENTITY_INDEX (so khớp chuỗi con, không phân biệt
           hoa/thường/dấu) -> nhét thêm chi tiết ĐÚNG item/skill/id đó — đây là chỗ xử
           lý các module khổng lồ (weapon_skills 3198 dòng, personal_skills 2092
           dòng...) mà TOPIC_FACTS không tóm hết được.
        Giới hạn MAX_TOPIC_HITS/MAX_ENTITY_HITS để không phình prompt vô hạn dù người
        chơi gõ 1 câu trúng nhiều từ khoá.

===================================================================
AN TOÀN — KHÔNG BAO GIỜ LÀM SẬP NPC AI:
===================================================================
Module CHỈ ĐỌC data/*.py (+ vài core/*.py thuần logic — xem nhóm 15-23 bên dưới),
KHÔNG sửa/ghi gì ngược lại. MỌI import + MỌI hàm "_build_*" bên dưới bọc try/except
RIÊNG LẺ — 1 module data/core lỗi (thiếu file, đổi tên hàm/field...) CHỈ làm rỗng đúng
phần TOPIC_FACTS/ENTITY_INDEX của module đó (in cảnh báo 1 dòng ra console cho dev biết
mà sửa), TUYỆT ĐỐI KHÔNG làm sập import module này -> giữ đúng tinh thần "KHÔNG BAO GIỜ
crash vì lỗi ngoài dự kiến" của core/npc_ai.py.

===================================================================
🔗 ĐÃ NỐI cogs/guide.py:
===================================================================
Mỗi topic khớp câu hỏi giờ kéo THÊM đúng (các) trang "cách chơi" thật từ
cogs/guide.py::PAGES (qua GUIDE_TOPIC_TO_PAGE ở cuối file) TRƯỚC KHI kéo TOPIC_FACTS
(số liệu) — NPC vừa biết "gõ lệnh gì" vừa biết "vì sao/số liệu bao nhiêu". guide.py
được import LAZY (chỉ lúc thật sự cần trong build_context(), KHÔNG lúc module này
load) để tránh ép môi trường chạy npc_knowledge.py phải có sẵn `discord` cài sẵn.
Thêm lệnh mới vào ĐÚNG trang cũ trong guide.py -> NPC tự biết theo, KHÔNG cần sửa gì
ở đây; chỉ cần sửa GUIDE_TOPIC_TO_PAGE khi bạn thêm HẲN 1 trang mới hoặc dời nội dung
sang trang khác trong PAGES.

===================================================================
🆕 BẢN CẬP NHẬT NÀY — thêm 9 nhóm kiến thức MỚI (đọc thẳng core/*.py thuần logic,
KHÔNG phải data/*.py — cùng tinh thần nhóm 14 "Cơ Chế Hệ Thống" đã có từ trước):
    15. kinh_te            — core/economy.py       (Sinh Mệnh Tuần, thưởng Dungeon, Mảnh Vỡ)
    16. level_user          — core/user_level.py    (Level/XP, STR/END/Mana, Tuổi Thọ, Chức Nghiệp)
    17. trang_thai_hieu_ung — core/status_effects.py (13 Status Effect: Freeze, Power, Shin...)
    18. fixer_grade         — core/fixer.py          (Grade 1-9, Color Fixer, Final Selection)
    19. an_mon_cult         — core/corrosion_cult.py  (Tín Đồ/Bạch Tư Tế, KPI lây nhiễm, Mass Escape)
    20. phan_than_an_mon    — core/corrosion_body_parts.py (Phần Thân World Corrosion Battle)
    21. dot_tran_o_nhiem    — core/world_event.py     (Tận Thế, Cơn Mưa Ăn Mòn, lịch spawn)
    22. hon_thu             — core/soul_book.py       (Hồn Thư, Chủng Tộc, Chúc Phúc, Tiềm Năng)
    23. l_corp              — core/lcorp.py + core/lcorp_ranks.py (Dị Thường, Enke, Breach, Cấp Bậc)
Mỗi nhóm theo ĐÚNG khuôn nhóm 14: chỉ rút vài hằng số/field then chốt thành mô tả ngắn,
KHÔNG cần vòng lặp build ENTITY_INDEX hàng loạt (trừ vài chỗ có danh sách rời rạc đáng
tra riêng, VD 9 Grade Fixer, 13 Status Effect — các chỗ đó CÓ gọi _add_entity()).
"""
from __future__ import annotations

import importlib
import pkgutil
import re
import unicodedata

# ---------------------------------------------------------------
# ⚙️ CẤU HÌNH GIỚI HẠN — chỉnh trực tiếp nếu thấy prompt quá dài/quá cụt.
# ---------------------------------------------------------------
MAX_TOPIC_HITS = 2      # tối đa bao nhiêu TOPIC_FACTS nhét vào 1 lượt chat.
MAX_ENTITY_HITS = 2     # 🔧 SỬA BUG 413 (2/4): hạ từ 4 -> 2 — mỗi entity ~200-788 ký tự,
                         # 4 entity cộng dồn với 2 TOPIC_FACTS đã đủ vượt vài nghìn ký tự
                         # trong 1 lượt chat (VD test "araya/tripleslash/zayin/teth/aleph"
                         # ra 13.136 ký tự CHỈ riêng build_context(), chưa cộng
                         # player_data_dump/lore NPC/quyền hạn). 2 vẫn đủ cho câu hỏi
                         # thường gặp (hỏi 1-2 thứ cùng lúc), giảm ~nửa rủi ro phình prompt
                         # so với 4 mà không cắt hẳn khả năng tra cứu chi tiết.
_MIN_ENTITY_KEY_LEN = 4  # bỏ qua entity key ngắn hơn mức này khi quét match (giảm false-positive).

# 🔧 SỬA BUG 413 (1/4): TRẦN CỨNG cho build_context() — giống tinh thần
# MAX_CONTEXT_CHARS của core/npc_player_context.py. Trước bản vá này build_context()
# KHÔNG hề có trần ký tự nào: MAX_TOPIC_HITS/MAX_ENTITY_HITS chỉ giới hạn SỐ LƯỢNG
# mục được nhét, không giới hạn ĐỘ DÀI mỗi mục — 1 topic dài (VD "trang_bi" cũ, hay
# bất kỳ topic nào tương lai bị phình vì data/*.py thêm nhiều entry) vẫn có thể kéo
# build_context() lên hàng chục nghìn ký tự (đo thực tế: 13.136 ký tự cho 1 câu hỏi
# hoàn toàn bình thường, dồn 2 topic + 4 entity nặng). Trần này chặn đứng MỌI biến
# thể tương lai của vấn đề — bất kể nguyên nhân là keyword quá chung chung, entity
# nặng ký, hay data/*.py sau này có thêm hàng trăm item mới — mà không cần sửa lại
# constant này mỗi lần phát sinh case mới. 6000 ký tự (~1700 token) đủ chỗ cho
# TOPIC_INDEX_TEXT + 2 topic + guide page + 2 entity trong đa số trường hợp thực tế,
# cắt phần THỪA đúng theo thứ tự add() vào `parts` (giống nguyên tắc "cắt theo thứ tự
# ưu tiên" ở core/npc_player_context.py).
MAX_BUILD_CONTEXT_CHARS = 6000

# 🆕 2 package sẽ được TỰ ĐỘNG QUÉT lúc bot khởi động để phát hiện module MỚI chưa có
# builder tay riêng (xem khối "TỰ ĐỘNG PHÁT HIỆN MODULE MỚI" cuối file). Thêm package
# khác vào đây nếu sau này bạn tạo thêm (VD "cogs" — dù cogs thường có import discord
# nên rủi ro lỗi cao hơn, cân nhắc trước khi thêm).
_AUTO_SCAN_PACKAGES: tuple[str, ...] = ("data", "core")

# Module KHÔNG nên tự dump (chính npc_knowledge.py/npc_ai.py/npc_engine.py — dump
# chính mình vô nghĩa; hoặc module thuần hạ tầng không có hằng số nào đáng cho NPC
# biết, VD core/game_time.py, core/guild_config.py — thêm tay vào đây nếu thấy topic
# tự động nào bị nhiễu/thừa).
_AUTO_SCAN_EXCLUDE: set[str] = {
    "core.npc_ai", "core.npc_engine", "core.npc_knowledge",
    "core.game_time", "core.guild_config",
    # 🆕 data/assets.py — KHO CDN URL THUẦN (~640 dòng, gần như toàn bộ là link ảnh/gif
    # Discord/Wiki cho hiệu ứng chiến đấu) — không có hằng số SỐ LIỆU/CƠ CHẾ nào đáng
    # cho NPC "biết" (dump thô ra chỉ toàn URL, tốn token vô ích, không giúp NPC suy
    # luận được gì); loại khỏi auto-scan thay vì viết builder tay.
    "data.assets",
    # 🆕 core/npc_player_context.py — KHÁC HẲN BẢN CHẤT với 23 nhóm "_build_*_facts()"
    # ở trên: 23 nhóm đó chưng cất HẰNG SỐ HỆ THỐNG (dùng chung mọi người chơi, chạy 1
    # lần lúc import, cache vào TOPIC_FACTS). npc_player_context.py thì NGƯỢC LẠI —
    # build_player_data_dump(bot, user_id) là dữ liệu RIÊNG của 1 user_id CỤ THỂ, chỉ
    # tính được lúc có sẵn `bot` + `user_id` (mỗi lượt chat), KHÔNG THỂ chưng cất tĩnh
    # 1 lần lúc import như TOPIC_FACTS — viết "_build_npc_player_context_facts()" theo
    # đúng khuôn 23 nhóm kia là SAI bản chất (sẽ ra 1 chuỗi tĩnh vô nghĩa, không gắn
    # với user_id nào). Module này đã được core/npc_ai.py gọi TRỰC TIẾP mỗi lượt chat
    # (xem comment "🆕 TOÀN BỘ data cá nhân lâu dài" ở đó), tách HẲN khỏi pipeline
    # TOPIC_FACTS/build_context() của npc_knowledge.py — nên loại khỏi auto-scan thay vì
    # để nó tự dump lẻ loi đúng 1 hằng số MAX_CONTEXT_CHARS (vô dụng, chỉ gây cảnh báo
    # ồn ào mỗi lần bot khởi động).
    "core.npc_player_context",
    # 🆕 core/prompt_control_api.py — HẠ TẦNG gọi Groq/Gemini cho `/lenh` (URL endpoint,
    # timeout, nhiệt độ, backoff, circuit breaker...). Toàn hằng số kỹ thuật, KHÔNG có số
    # liệu/cơ chế game nào đáng cho NPC biết (còn có thể lộ cấu trúc URL API vô ích vào
    # prompt) -> loại khỏi auto-scan. Phần NGƯỜI CHƠI cần biết về `/lenh` nằm ở
    # core/prompt_control_ai.py, đã có builder riêng (_build_prompt_control_facts).
    "core.prompt_control_api",
}


# =================================================================
# 🧰 TIỆN ÍCH DÙNG CHUNG
# =================================================================
def _norm(text: str) -> str:
    """Chuẩn hoá: viết thường, bỏ dấu tiếng Việt, bỏ emoji/ký hiệu (🗡️, ⚔️...) và mọi
    dấu câu ngoài "-"/"'", gộp khoảng trắng — dùng CHUNG cho cả lúc build
    ENTITY_INDEX/TOPIC_KEYWORDS lẫn lúc quét câu hỏi người chơi. Bỏ emoji là BẮT BUỘC:
    rất nhiều tên item/skill trong data/*.py có tiền tố emoji (VD "🗡️ Trường Kiếm -
    Cuồng Phong") — nếu giữ nguyên, entity key sẽ KHÔNG BAO GIỜ khớp được với câu hỏi
    người chơi gõ tay (không kèm emoji)."""
    if not text:
        return ""
    text = text.strip().lower()
    nfkd = unicodedata.normalize("NFD", text)
    no_diacritics = "".join(c for c in nfkd if unicodedata.category(c) != "Mn")
    no_diacritics = no_diacritics.replace("đ", "d")
    # Chỉ giữ chữ cái/số/khoảng trắng/"-"/"'" — loại bỏ emoji (category "So"/"Sk"...),
    # dấu câu khác (:, !, ?, *...) để so khớp bền hơn.
    kept = "".join(c for c in no_diacritics if c.isalnum() or c in " -'")
    return re.sub(r"\s+", " ", kept).strip()


#  🆕 Mọi lần _safe_import() được gọi (từ bất kỳ hàm _build_*_facts() nào bên dưới)
# đều tự ghi module_path vào đây — dùng ở khối "TỰ ĐỘNG PHÁT HIỆN MODULE MỚI" cuối
# file để biết module nào ĐÃ có người viết builder tay, module nào CHƯA (xem
# _build_generic_fallback_facts() + vòng quét cuối file).
_COVERED_MODULES: set[str] = set()


def _safe_import(module_path: str):
    """Import an toàn 1 module data/*.py hoặc core/*.py — trả None nếu lỗi (KHÔNG
    raise), in cảnh báo 1 dòng để dev biết. Dùng ĐẦU mỗi hàm "_build_*" bên dưới."""
    _COVERED_MODULES.add(module_path)
    try:
        return importlib.import_module(module_path)
    except Exception as exc:  # noqa: BLE001 - cố ý bắt mọi lỗi, module data không được phép làm sập NPC AI.
        print(f"[npc_knowledge] Không import được '{module_path}': {exc}")
        return None


def _getattrs(mod, *names):
    """Lấy nhiều attribute 1 lượt từ 1 module — attribute nào thiếu trả None cho đúng
    vị trí đó thay vì raise AttributeError giữa chừng (module data đổi tên field)."""
    return tuple(getattr(mod, n, None) for n in names)


# ENTITY_INDEX build TOÀN CỤC — mọi _build_* bên dưới cùng ghi vào đây qua _add_entity().
ENTITY_INDEX: dict[str, str] = {}


_PAREN_RE = re.compile(r"\(([^)]*)\)")


def _name_variants(raw: str) -> list[str]:
    """Nhiều tên hiển thị có dạng "Tên Việt (English Name)" (VD "Bình Hồi Phục
    (Health Potion)") — nếu chỉ đăng ký NGUYÊN CỤM, câu hỏi chỉ gõ 1 nửa ("Bình Hồi
    Phục dùng sao?") sẽ KHÔNG substring-match được vào key (key dài hơn message). Nên
    tách thêm: (1) phần TRƯỚC dấu ngoặc, (2) phần TRONG ngoặc — đăng ký cả 2 làm alias
    riêng, cùng trỏ về 1 `detail` như bản gốc."""
    variants = [raw]
    before_paren = _PAREN_RE.sub("", raw).strip()
    if before_paren and before_paren != raw:
        variants.append(before_paren)
    for inner in _PAREN_RE.findall(raw):
        inner = inner.strip()
        if inner:
            variants.append(inner)
    return variants


def _add_entity(names, detail: str) -> None:
    """Đăng ký 1 entity (item/skill/id) vào ENTITY_INDEX dưới NHIỀU tên gọi (key gốc +
    tên hiển thị + các biến thể tách ngoặc, xem _name_variants) — `names` là 1 chuỗi
    hoặc list chuỗi, chuỗi rỗng/None/quá ngắn bị bỏ qua an toàn."""
    if not detail:
        return
    if isinstance(names, str):
        names = [names]
    for raw in names:
        if not raw:
            continue
        for variant in _name_variants(str(raw)):
            key = _norm(variant)
            if len(key) < _MIN_ENTITY_KEY_LEN:
                continue
            # Không ghi đè nếu đã có (item xuất hiện qua nhiều alias khác nhau vẫn giữ
            # bản detail đầy đủ nhất được đăng ký ĐẦU TIÊN).
            ENTITY_INDEX.setdefault(key, detail)


def _pct_fields(item: dict, *field_names, labels=None) -> str:
    """Gom các field dạng '..._percent' của 1 dict thành chuỗi 'nhãn: X%' — chỉ lấy
    field THẬT SỰ có mặt (mỗi archetype Phụ Kiện chỉ có ĐÚNG 1 trong 3 field khác
    nhau, xem data/accessories.py)."""
    labels = labels or {}
    parts = []
    for f in field_names:
        if f in item and item[f] is not None:
            label = labels.get(f, f.replace("_percent", "").replace("_", " "))
            parts.append(f"{label} {item[f]}%")
    return ", ".join(parts)


# =================================================================
# 1) 🛡️ TRANG BỊ — Vũ Khí (lớp + Cấp Bậc) + Giáp + Phụ Kiện + Khiên
# =================================================================
# 🔧 SỬA BUG 413 (3/4): TÁCH _build_equipment_facts() (1 khối 7.762 ký tự — nặng gấp
# ~2.7 lần nhóm nặng nhì) thành 4 builder RIÊNG (vũ khí / giáp / phụ kiện / khiên).
# Trước đây khớp keyword "trang_bi" (VD chỉ hỏi về khiên) vẫn kéo NGUYÊN CẢ 4 mục —
# giờ mỗi mục là 1 topic_key độc lập, hỏi đúng thứ nào chỉ tốn đúng phần đó. Xem thêm
# TOPIC_KEYWORDS bên dưới (đã bỏ luôn "huyen thoai"/"giap"/"khien" đứng 1 mình khỏi
# danh sách từ khoá — 3 từ này CỰC kỳ thông dụng trong tiếng Việt bình thường, không
# liên quan gì tới trang bị, dễ bị kích hoạt oan — VD "ông NPC này huyền thoại quá").
def _build_weapon_equipment_facts() -> str:
    lines = ["=== TRANG BỊ — VŨ KHÍ ==="]

    weapons = _safe_import("data.weapons")
    if weapons:
        classes, class_keys, tiers, tier_keys = _getattrs(
            weapons, "WEAPON_CLASSES", "WEAPON_CLASS_KEYS", "WEAPON_TIERS", "WEAPON_TIER_KEYS"
        )
        if classes and class_keys:
            names = [classes[k]["display_name"] for k in class_keys if k in classes]
            lines.append(f"- {len(class_keys)} lớp Vũ Khí: " + ", ".join(names))
        if tiers and tier_keys:
            tier_bits = []
            for t in tier_keys:
                info = tiers.get(t, {})
                price = info.get("shop_price")
                price_txt = f"{price} Goll" if price is not None else "KHÔNG bán (chỉ rơi/nhiệm vụ)"
                tier_bits.append(
                    f"{info.get('display_name', t)} (dmg gốc {info.get('base_damage', '?')}, {price_txt}, "
                    f"tỉ lệ rơi {info.get('drop_weight', '?')})"
                )
            lines.append("- 4 Cấp Bậc Vũ Khí: " + " -> ".join(tier_bits))

    return "\n".join(lines) if len(lines) > 1 else ""


def _build_armor_facts() -> str:
    lines = ["=== TRANG BỊ — GIÁP ==="]

    armor = _safe_import("data.armor")
    if armor:
        (armor_tiers,) = _getattrs(armor, "ARMOR_TIERS")
        if armor_tiers:
            bits = []
            for t, info in armor_tiers.items():
                price_txt = f"{info['shop_price']} Goll" if info.get("shop_price") is not None else "KHÔNG bán"
                bits.append(f"{info['display_name']} (giảm dmg {info['base_reduction_percent']}%, {price_txt})")
            lines.append("- 1 slot Thân Giáp, 4 Cấp Bậc: " + " -> ".join(bits))

    return "\n".join(lines) if len(lines) > 1 else ""


def _build_accessory_facts() -> str:
    lines = ["=== TRANG BỊ — PHỤ KIỆN ==="]

    accessories = _safe_import("data.accessories")
    if accessories:
        acc_db, archetypes = _getattrs(accessories, "ACCESSORIES", "ACCESSORY_ARCHETYPES")
        if acc_db:
            lines.append(
                "- Phụ Kiện: 2 slot đeo cùng lúc (accessory_1/accessory_2), "
                f"{len(archetypes or [])} dòng archetype x 4 Cấp Bậc:"
            )
            for key, item in acc_db.items():
                pct = _pct_fields(
                    item, "bonus_damage_percent", "crit_bonus_percent", "mana_cost_reduction_percent",
                    labels={
                        "bonus_damage_percent": "Sát thương",
                        "crit_bonus_percent": "Chí mạng",
                        "mana_cost_reduction_percent": "Giảm Mana",
                    },
                )
                detail = f"{item['name']} — Lv{item['level_req']}+, {pct}, giá {item.get('shop_price') or 'không bán'}"
                lines.append(f"  • {detail}")
                _add_entity([key, item["name"]], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


def _build_shield_facts() -> str:
    lines = ["=== TRANG BỊ — KHIÊN ==="]

    accessories = _safe_import("data.accessories")
    if accessories:
        (shield_db,) = _getattrs(accessories, "SHIELDS")
        if shield_db:
            lines.append("- Khiên: slot RIÊNG, chỉ trang bị được khi cầm vũ khí 1 tay (one_handed):")
            for key, item in shield_db.items():
                detail = (
                    f"{item['name']} — Lv{item['level_req']}+, {item['block_chance_percent']}% cơ hội chặn "
                    f"(giảm {item['block_reduction_percent']}% dmg đòn bị chặn), giá {item.get('shop_price') or 'không bán'}"
                )
                lines.append(f"  • {detail}")
                _add_entity([key, item["name"]], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 2) ⚔️ KỸ NĂNG VŨ KHÍ — Thông Thạo theo lớp Vũ Khí
# =================================================================
def _build_weapon_skills_facts() -> str:
    mod = _safe_import("data.weapon_skills")
    if not mod:
        return ""
    skills_db, mastery_reqs, dual_db = _getattrs(
        mod, "WEAPON_SKILLS", "MASTERY_LEVEL_REQS", "DUAL_WEAPON_SKILLS"
    )
    if not skills_db:
        return ""

    lines = [
        "=== KỸ NĂNG VŨ KHÍ (Chiêu Thức theo Thông Thạo) ===",
        f"- Mỗi lớp Vũ Khí có tối đa 10 Chiêu Thức, mở dần theo Thông Thạo Lv: "
        + ", ".join(str(x) for x in (mastery_reqs or [])),
        "- Cầm 2 Vũ Khí cùng lớp (Song Kiếm...) có bộ Chiêu Thức Song Vũ Khí riêng, "
        "mốc Thông Thạo cao hơn (tra tên chiêu cụ thể nếu người chơi hỏi đúng tên).",
    ]

    for class_key, skills in skills_db.items():
        for skill in skills:
            desc = skill.get("description", "")
            detail = (
                f"{skill.get('name')} (lớp {class_key}, cần Thông Thạo Lv.{skill.get('mastery_level_req')}, "
                f"tốn {skill.get('stamina_cost')} Thể Lực, dmg_base {skill.get('dmg_base')}) — {desc}"
            )
            _add_entity([skill.get("key"), skill.get("name")], detail)

    if dual_db:
        for class_key, skills in dual_db.items():
            for skill in skills:
                detail = (
                    f"{skill.get('name')} (Song Vũ Khí lớp {class_key}, cần Thông Thạo Lv."
                    f"{skill.get('mastery_level_req')}) — {skill.get('description', '')}"
                )
                _add_entity([skill.get("key"), skill.get("name")], detail)

    return "\n".join(lines)


# =================================================================
# 3) ✨ KỸ NĂNG CÁ NHÂN — Ma Pháp/Thể Chất/Chức Nghiệp riêng từng nhân vật
# =================================================================
def _build_personal_skills_facts() -> str:
    mod = _safe_import("data.personal_skills")
    if not mod:
        return ""
    skills_db, cat_order, cat_names, elem_names = _getattrs(
        mod, "PERSONAL_SKILLS", "CATEGORY_ORDER", "CATEGORY_DISPLAY_NAMES", "ELEMENT_DISPLAY_NAMES"
    )
    if not skills_db:
        return ""

    counts: dict[str, int] = {}
    for data in skills_db.values():
        cat = data.get("category", "?")
        counts[cat] = counts.get(cat, 0) + 1
        name = data.get("name", "")
        elems = ", ".join((elem_names or {}).get(e, e) for e in data.get("elements", []) or [])
        detail = (
            f"{name} [{(cat_names or {}).get(cat, cat)}"
            + (f", {elems}" if elems else "")
            + f", bậc {data.get('tier', '?')}] — Kích hoạt: {data.get('activation', '')} | "
            f"Hiệu ứng: {data.get('effect', '')}"
        )
        _add_entity([name], detail)

    lines = ["=== KỸ NĂNG CÁ NHÂN (Ma Pháp / Thể Chất / Chức Nghiệp riêng từng nhân vật) ==="]
    cat_bits = [f"{(cat_names or {}).get(c, c)}: {counts[c]}" for c in (cat_order or counts) if c in counts]
    lines.append(f"- {len(skills_db)} Kỹ Năng, theo nhóm: " + ", ".join(cat_bits))
    lines.append("- Hỏi đúng TÊN 1 Kỹ Năng cụ thể để biết chi tiết kích hoạt/hiệu ứng.")
    return "\n".join(lines)


# =================================================================
# 4) 🎭 DANH TÍNH (Identity) + E.G.O — hệ Gacha "Faust System"
# =================================================================
def _build_identity_ego_facts() -> str:
    identities_mod = _safe_import("data.identities")
    tiers_mod = _safe_import("data.identity_tiers")
    sinners_mod = _safe_import("data.sinners")
    egos_mod = _safe_import("data.egos")

    lines = ["=== DANH TÍNH (Identity) & E.G.O ==="]

    if identities_mod:
        (id_db,) = _getattrs(identities_mod, "IDENTITY_DB")
        if id_db:
            get_tier = getattr(tiers_mod, "get_identity_tier", None) if tiers_mod else None
            get_sinner = getattr(sinners_mod, "get_sinner_for_identity", None) if sinners_mod else None
            sinner_names = getattr(sinners_mod, "SINNER_DISPLAY_NAMES", {}) if sinners_mod else {}
            bits = []
            for id_key, ident in id_db.items():
                name = getattr(ident, "name", id_key)
                tier = get_tier(id_key) if get_tier else None
                sinner_key = get_sinner(id_key) if get_sinner else None
                sinner_disp = sinner_names.get(sinner_key, "Ngoài 12 Sinner") if sinner_key else "Ngoài 12 Sinner"
                bits.append(f"{name} ({(tier or '?').upper()}, {sinner_disp})")

                detail = (
                    f"Danh Tính {name} — HP {getattr(ident, 'hp', '?')}, ATK {getattr(ident, 'atk', '?')}, "
                    f"DF {getattr(ident, 'df', '?')}, Tốc Độ {getattr(ident, 'speed', '?')}. "
                    f"Kháng: {getattr(ident, 'resists', '?')}. Skill: {getattr(ident, 'skills', '?')}. "
                    f"Cấp: {(tier or 'chưa xếp').upper()}, thuộc {sinner_disp}."
                )
                _add_entity([id_key, name], detail)
            lines.append(f"- {len(id_db)} Danh Tính hiện có: " + "; ".join(bits))

    if egos_mod:
        (ego_db,) = _getattrs(egos_mod, "EGO_DB")
        if ego_db:
            ego_bits = []
            for id_key, ego in ego_db.items():
                ego_bits.append(f"{ego.get('name')} (của {id_key})")
                detail = (
                    f"E.G.O {ego.get('name')} (Tuyệt Kỹ của Danh Tính '{id_key}') — tốn {ego.get('cost')} Mana, "
                    f"dmg {ego.get('min')}-{ego.get('max')}, {ego.get('dice')} Dice, hệ {ego.get('type')}. "
                    f"{ego.get('desc', '')}"
                )
                _add_entity([ego.get("name")], detail)
            lines.append(f"- {len(ego_db)} E.G.O Tuyệt Kỹ: " + "; ".join(ego_bits))

    lines.append("- Roll Danh Tính qua Gacha 'Faust System' (hỏi riêng nhóm 'gacha' để biết banner hiện tại).")
    return "\n".join(lines)


# =================================================================
# 5) 🎰 GACHA — Banner "Faust System"
# =================================================================
def _build_gacha_facts() -> str:
    mod = _safe_import("data.gacha_banners")
    if not mod:
        return ""
    banners, get_keys = _getattrs(mod, "BANNERS", "get_banner_keys")
    if not banners:
        return ""
    keys = get_keys() if get_keys else list(banners.keys())
    lines = ["=== GACHA (Faust System) ==="]

    # Số liệu Pity/Spark/50-50 THẬT từ core/gacha.py (khác data.gacha_banners chỉ có
    # danh sách banner) — nhét chung vào topic này để NPC vừa biết banner nào đang mở
    # vừa biết cơ chế roll thật hoạt động ra sao.
    gacha_core = _safe_import("core.gacha")
    if gacha_core:
        base_rate, purple_rate, soft_pity, hard_pity, spark_threshold = _getattrs(
            gacha_core, "BASE_GOLD_RATE", "PURPLE_RATE", "SOFT_PITY_START", "HARD_PITY", "SPARK_THRESHOLD"
        )
        if base_rate is not None:
            detail = (
                f"Tỉ lệ Gold (3-sao) cơ bản {int(base_rate*100)}%/lượt, Purple (2-sao) "
                f"{int(purple_rate*100)}%/lượt. Soft Pity từ lượt {soft_pity} tăng dần, Hard "
                f"Pity CHẮC CHẮN trúng Gold ở lượt {hard_pity}. Mỗi lần trúng Gold: 50/50 Rate-Up, "
                f"nhưng có 'bù đảm bảo' (lệch 1 lần thì lần Gold kế CHẮC CHẮN Rate-Up) khiến tỉ lệ "
                f"Rate-Up thật hội tụ về ~66.7%. Spark: tích đủ {spark_threshold} lượt roll (bất kỳ "
                f"rarity) trên CÙNG 1 banner -> đổi thẳng lấy Rate-Up, MIỄN PHÍ không cần chờ trúng Gold."
            )
            lines.append(f"- {detail}")
            _add_entity(["pity", "hard pity", "soft pity", "spark", "50 50", "rate up"], detail)

    for key in keys:
        b = banners[key]
        rate_up = ", ".join(b.get("rate_up") or []) or "KHÔNG có (Standard)"
        lines.append(
            f"- [{b.get('index')}] {b.get('title')} ({b.get('source')}) — {b.get('cost_per_pull')} "
            f"{b.get('currency')}/lượt, Rate-Up: {rate_up}."
        )
        _add_entity([key, b.get("title")], f"Banner {b.get('title')} — {b.get('description', '')}")
    return "\n".join(lines)


# =================================================================
# 6) 🏚️ DUNGEON — Cổ Vật (Artifacts) + E.G.O Gift (đội buff)
# =================================================================
def _build_dungeon_facts() -> str:
    lines = ["=== DUNGEON (Room Sự Kiện) ==="]

    artifacts_mod = _safe_import("data.artifacts")
    if artifacts_mod:
        (db,) = _getattrs(artifacts_mod, "DUNGEON_ARTIFACTS")
        if db:
            by_tier: dict[str, list[str]] = {}
            for key, item in db.items():
                by_tier.setdefault(item["tier"], []).append(item["name"])
                usable = "dùng được ngoài Dungeon" if item.get("usable_outside_dungeon") else "CHỈ dùng trong trận"
                _add_entity([key, item["name"]], f"Cổ Vật {item['name']} ({item['tier']}, {usable}) — {item['description']}")
            for tier in ("common", "rare", "legendary"):
                if tier in by_tier:
                    lines.append(f"- Cổ Vật ({tier}): " + ", ".join(by_tier[tier]))

    gifts_mod = _safe_import("data.dungeon_gifts_db")
    if gifts_mod:
        gifts, rarity_order = _getattrs(gifts_mod, "DUNGEON_GIFTS", "RARITY_ORDER")
        if gifts:
            counts: dict[str, int] = {}
            for key, g in gifts.items():
                counts[g["rarity"]] = counts.get(g["rarity"], 0) + 1
                _add_entity([key, g["name"]], f"E.G.O Gift {g['name']} ({g['rarity']}, cost {g['cost']}) — {g['desc']}")
            order = rarity_order or list(counts)
            lines.append(
                "- E.G.O Gift (buff CẢ ĐỘI, chỉ rơi 2 Sự Kiện phần thưởng lớn): "
                + ", ".join(f"{r}: {counts[r]}" for r in order if r in counts)
                + " — hỏi đúng tên 1 Gift để biết hiệu ứng."
            )

    return "\n".join(lines)


# =================================================================
# 7) 🏥 PHÒNG KHÁM
# =================================================================
def _build_clinic_facts() -> str:
    mod = _safe_import("data.clinics")
    if not mod:
        return ""
    (db,) = _getattrs(mod, "CLINICS")
    if not db:
        return ""
    lines = ["=== PHÒNG KHÁM (điều trị Sinh Mệnh Tuần, lệnh !treat) ==="]
    for key, c in db.items():
        lines.append(f"- {c['display_name']}: {c['description']}")
        _add_entity([key, c["display_name"]], f"{c['display_name']} — {c['description']}")
    lines.append("- Mức độ chấn thương cần thủ thuật gì là TỰ SUY từ %Sinh Mệnh Tuần hiện tại, Bác Sĩ không tự chọn món.")

    clinic_core = _safe_import("core.clinic")
    if clinic_core:
        (tiers,) = _getattrs(clinic_core, "SEVERITY_TIERS")
        if tiers:
            bits = [
                f"{t['label']} ({t['min_hp']}-{t['max_hp']}%trần, {t['procedure_name']}, "
                f"{int(t['success_chance']*100)}% thành công, hồi {t['heal_amount']}%trần)"
                for t in tiers if t.get("min_hp") is not None
            ]
            lines.append(
                "- 5 mức chấn thương tính THEO % TRẦN Sinh Mệnh Tuần (không phải số HP "
                "tuyệt đối, trần tăng theo Level), thấp -> cao: " + "; ".join(bits) +
                ". Nguy Kịch (1-15%) là ca RỦI RO — thất bại rớt thẳng về 0 ('chết trên bàn "
                "mổ'). Sinh Mệnh Tuần <= 0 -> đã 'chết lâm sàng', Bác Sĩ KHÔNG cứu được nữa."
            )

    return "\n".join(lines)


# =================================================================
# 8) 🏰 HỘI MẠO HIỂM GIẢ — Nhiệm Vụ / Cấp Bậc / Kho Vật Tư
# =================================================================
def _build_guild_facts() -> str:
    lines = ["=== HỘI MẠO HIỂM GIẢ (Nhiệm Vụ / Cấp Bậc / Kho Vật Tư) ==="]

    quests_mod = _safe_import("data.guild_quests")
    if quests_mod:
        db, tier_order, tier_names = _getattrs(quests_mod, "GUILD_QUESTS", "TIER_ORDER", "TIER_DISPLAY_NAMES")
        if db:
            by_tier: dict[str, list[str]] = {}
            for key, q in db.items():
                by_tier.setdefault(q["tier"], []).append(f'{q["title"]} [quest_key: {key}]')
                limit = q.get("daily_limit")
                limit_txt = f", tối đa {limit} lượt nộp/ngày" if limit else ""
                reward = f"{q.get('reward_min')}-{q.get('reward_max')} Goll"
                chance = q.get("success_chance")
                chance_txt = f", {int(chance*100)}% thành công" if chance is not None else ""
                detail = f"Nhiệm vụ {q['title']} ({(tier_names or {}).get(q['tier'], q['tier'])}) — {q['description']} Thưởng {reward}{chance_txt}{limit_txt}."
                _add_entity([key, q["title"]], detail)
            for t in (tier_order or by_tier):
                if t in by_tier:
                    lines.append(f"- Nhiệm vụ {(tier_names or {}).get(t, t)}: " + ", ".join(by_tier[t]))

    ranks_mod = _safe_import("data.guild_ranks")
    if ranks_mod:
        order, names = _getattrs(ranks_mod, "RANK_ORDER", "RANK_DISPLAY_NAMES")
        if order and names:
            lines.append("- Cấp Bậc Mạo Hiểm Giả (thấp -> cao): " + " -> ".join(names.get(r, r) for r in order))

    supplies_mod = _safe_import("data.guild_supplies")
    if supplies_mod:
        (db,) = _getattrs(supplies_mod, "GUILD_SUPPLIES")
        if db:
            bits = []
            for key, s in db.items():
                # 🆕 Kèm item_key THẬT ngay trong dòng tóm tắt (KHÔNG chỉ tên hiển thị)
                # — core/npc_permissions.py::"buy_supply" bắt AI trả đúng params
                # {"item_key": str, ...}, nếu AI chỉ thấy tên hiển thị (VD "🧪 Bình Hồi
                # Phục") sẽ không biết key thật (VD "health_potion") để điền, khiến
                # core/guild_supplies.py::buy_supply() trả "invalid_item" dù ý định
                # đúng. Áp dụng CHUNG cho mọi loại vật tư (kể cả babel_restore_floor_*)
                # vì buy_supply() không phân biệt loại khi validate item_key.
                bits.append(f"{s['name']} [item_key: {key}] ({s['price']} Goll)")
                _add_entity(
                    [key, s["name"]],
                    f"Kho Vật Tư — {s['name']} [item_key: {key}]: {s['description']} Giá {s['price']} Goll.",
                )
            lines.append("- Kho Vật Tư bán: " + ", ".join(bits))

    goll_core = _safe_import("core.goll")
    if goll_core:
        (denoms,) = _getattrs(goll_core, "DENOMINATIONS")
        if denoms:
            bits = [f"{emoji}{name} = {value} Đồng" for name, value, emoji in denoms]
            detail = (
                "💰 Tiền tệ Goll — TÁCH BIỆT với Lunacy/Vé Quay của hệ Gacha/Dungeon. "
                "4 mệnh giá (chỉ để hiển thị/roleplay, lưu trữ thật là 1 số nguyên đơn vị "
                "Đồng): " + ", ".join(bits) + ". Quy đổi Goll <-> 'cost' (tiền UnbelievaBoat) "
                "chỉ là tỉ giá THAM KHẢO Admin đặt, bot KHÔNG tự cộng/trừ cost thật."
            )
            lines.append(f"- {detail}")
            _add_entity(["goll", "tien te goll", "bach kim", "dong bac"], detail)

    return "\n".join(lines)


# =================================================================
# 9) 🍲 NGUYÊN LIỆU QUÁI VẬT & NẤU ĂN (kèm cơ chế Nhiễm Ma Lực)
# =================================================================
def _build_cooking_facts() -> str:
    lines = ["=== NGUYÊN LIỆU QUÁI VẬT & NẤU ĂN ==="]

    mats_mod = _safe_import("data.monster_materials")
    if mats_mod:
        (db,) = _getattrs(mats_mod, "MONSTER_MATERIALS")
        if db:
            bits = []
            for key, m in db.items():
                # 🆕 Kèm material_key THẬT — core/npc_permissions.py::"sell_material" bắt AI
                # trả params {"material_key": str, ...}; thiếu key này AI dễ điền sai/bịa.
                bits.append(f"{m['name']} [material_key: {key}] ({m['sell_price']} Goll)")
                _add_entity(
                    [key, m["name"]],
                    f"{m['name']} [material_key: {key}] — {m['description']} Bán {m['sell_price']} Goll.",
                )
            lines.append("- Nguyên liệu (rơi từ nhiệm vụ Vàng/Bạch Kim + Tháp Zenith): " + ", ".join(bits))

    recipes_mod = _safe_import("data.recipes")
    if recipes_mod:
        (db,) = _getattrs(recipes_mod, "RECIPES")
        if db:
            bits = []
            for key, r in db.items():
                ing = ", ".join(f"{n} x{q}" for n, q in r["ingredients"].items())
                bits.append(r["name"])
                detail = (
                    f"Công thức {r['name']} — nguyên liệu: {ing}, ra {r['yield']} phần, hồi Đói +{r['hunger']}/"
                    f"Khát +{r['thirst']}, hồi Mana {int(r.get('mana_restore_percent', 0)*100)}%."
                )
                _add_entity([key, r["name"]], detail)
            lines.append(
                "- Công thức tự nấu: " + ", ".join(bits)
                + " — nguyên liệu càng đậm ma lực càng dễ NHIỄM (Bệnh Ma Thạch, ủ bệnh ~14 ngày server rồi mới phát)."
            )

    return "\n".join(lines)


# =================================================================
# 10) 🍷 QUÁN XÁ — chỉ tên quán + hạng mục (KHÔNG liệt kê hết món, quá dài)
# =================================================================
def _build_shop_facts() -> str:
    mod = _safe_import("data.shops")
    if not mod:
        return ""
    (db,) = _getattrs(mod, "SHOPS")
    if not db:
        return ""
    lines = ["=== QUÁN XÁ ==="]
    for shop_key, shop in db.items():
        cats = ", ".join(shop.get("categories", []))
        lines.append(f"- {shop['display_name']} — hạng mục: {cats}")
        for item_key, item in shop.get("items", {}).items():
            detail = (
                f"{item['name']} tại {shop['display_name']} ({item.get('category', '')}) — "
                f"hunger +{item.get('hunger', 0)}, thirst +{item.get('thirst', 0)}"
                + (", có cồn" if item.get("alcohol") else "")
            )
            _add_entity([item_key, item["name"]], detail)
    lines.append("- Hỏi đúng tên 1 món để biết giá/công dụng cụ thể.")
    return "\n".join(lines)


# =================================================================
# 11) 🩸 THƯƠNG TÍCH & CẢNH BÁO SINH TỒN
# =================================================================
def _build_health_facts() -> str:
    lines = ["=== THƯƠNG TÍCH & SINH TỒN ==="]

    injury_mod = _safe_import("data.injury_status")
    if injury_mod:
        injuries, treatments, sev_order = _getattrs(
            injury_mod, "INJURY_TYPES", "TREATMENTS", "SEVERITY_ORDER"
        )
        if injuries:
            names = [v.get("display_name", k) for k, v in injuries.items()]
            lines.append(f"- Thương Tổn (DOT riêng, KHÔNG thay !treat): {', '.join(names)} — mức độ: {', '.join(sev_order or [])}.")
            for key, inj in injuries.items():
                _add_entity([key, inj.get("display_name")], f"Thương Tổn {inj.get('display_name')} — cần đúng thủ thuật mới hết, để lâu tự nặng thêm.")
        if treatments:
            for key, t in treatments.items():
                doctor_txt = "CẦN Bác Sĩ" if t.get("requires_doctor") else "không cần Bác Sĩ"
                cures = ", ".join(t.get("cures", []))
                _add_entity([key, t.get("display_name")], f"Thủ thuật {t.get('display_name')} — chữa {cures}, {doctor_txt}.")

    vitals_mod = _safe_import("data.vitals_warnings")
    if vitals_mod:
        (thresholds,) = _getattrs(vitals_mod, "HP_TIER_THRESHOLDS")
        if thresholds:
            bits = ", ".join(f"≤{int(p*100)}% -> {label}" for label, p in thresholds)
            lines.append(f"- Ngưỡng cảnh báo HP: {bits}.")

    stamina_mod = _safe_import("core.stamina")
    if stamina_mod:
        fill_minutes = getattr(stamina_mod, "STAMINA_FILL_MINUTES", None)
        if fill_minutes is not None:
            lines.append(
                f"- ⚡ Thể Lực (Stamina) — dùng để thi triển Skill Vũ Khí, hồi ĐẦY từ 0 chỉ "
                f"mất đúng {fill_minutes:g} phút thật (rất nhanh so với Mana), trần tăng theo "
                f"chỉ số STR (càng cao STR càng lời thêm nhiều Thể Lực); mỗi lần tiêu Thể Lực "
                f"tự hao thêm 1 chút vào Thanh Đói (KHÔNG đụng Khát)."
            )

    hunger_mod = _safe_import("core.hunger")
    if hunger_mod:
        h_rate, t_rate = _getattrs(hunger_mod, "HUNGER_DECAY_PER_HOUR", "THIRST_DECAY_PER_HOUR")
        if h_rate and t_rate:
            lines.append(
                f"- 🍗💧 Đói/Khát tự trừ theo GIỜ THẬT trôi qua (không cần online): Đói cạn "
                f"~{100/h_rate:.0f} giờ, Khát cạn nhanh gấp đôi (~{100/t_rate:.0f} giờ) — đúng "
                f"tinh thần đời thực 'nhịn ăn được lâu hơn nhịn uống'. Chiến đấu (PvP/Dungeon/"
                f"Ăn Mòn/Đợt Tràn) hao thêm Đói/Khát mỗi đòn ra tay."
            )

    return "\n".join(lines)


# =================================================================
# 12) 🗼 THÁP ZENITH (Babel Tower) — PvE 3 Vùng
# =================================================================
def _build_babel_facts() -> str:
    mod = _safe_import("data.babel_floors")
    if not mod:
        return ""
    (regions,) = _getattrs(mod, "BABEL_REGIONS")
    if not regions:
        return ""
    lines = ["=== THÁP ZENITH (Babel Tower, PvE theo tầng) ==="]
    for r in regions:
        lo, hi = r["floor_range"]
        lines.append(f"- {r['display_name']}: Tầng {lo}-{hi}.")
        final = r.get("final_boss")
        if final:
            lines.append(f"  Boss Cuối tầng {r.get('final_boss_floor')}: {final.get('name')}.")
        _add_entity([r["key"], r["display_name"]], f"{r['display_name']} — Tầng {lo}-{hi} của Tháp Zenith.")
    lines.append(
        "- Dọn sạch trọn Vùng I/II/III lần lượt là điều kiện thăng Cấp Bậc Mạo Hiểm Giả "
        "lên Bạch Kim/Mithril/Orichalcum (Kỳ Thi Sát Hạch Tổng Hội)."
    )
    return "\n".join(lines)


# =================================================================
# 13) ⚖️ SINNER & SIN AFFINITY
# =================================================================
def _build_sinner_facts() -> str:
    mod = _safe_import("data.sinners")
    if not mod:
        return ""
    all_sinners, display_names, mapping = _getattrs(
        mod, "ALL_SINNERS", "SINNER_DISPLAY_NAMES", "IDENTITY_TO_SINNER"
    )
    if not all_sinners:
        return ""
    lines = ["=== SINNER (12 tội nhân gốc Limbus Company) ==="]
    lines.append("- 12 Sinner: " + ", ".join((display_names or {}).get(s, s) for s in all_sinners))
    if mapping:
        by_sinner: dict[str, list[str]] = {}
        for id_key, sinner_key in mapping.items():
            by_sinner.setdefault(sinner_key, []).append(id_key)
        bits = [f"{(display_names or {}).get(s, s)}: {', '.join(ids)}" for s, ids in by_sinner.items()]
        lines.append("- Danh Tính hiện có thuộc Sinner nào: " + "; ".join(bits))
    return "\n".join(lines)


# =================================================================
# 14) ⚙️ CƠ CHẾ HỆ THỐNG THUẦN LOGIC — đọc TRỰC TIẾP core/*.py (KHÁC 13 topic trên,
# vốn đều đọc data/*.py) — Ô Hành Động, Loại Sát Thương, Bù Nhìn Araya, House of
# Spiders... Đây là các module core/ pure-logic KHÔNG có "bảng dữ liệu" lớn kiểu dict
# nhiều entry như data/*.py, nên chỉ cần rút vài hằng số/field then chốt ra thành
# 1-2 dòng mô tả cơ chế, KHÔNG cần vòng lặp build ENTITY_INDEX hàng loạt như trên.
# =================================================================
def _build_system_mechanics_facts() -> str:
    lines = ["=== CƠ CHẾ HỆ THỐNG (Chiến Đấu — logic nền, áp dụng ngầm mọi trận) ==="]

    slots_mod = _safe_import("core.action_slots")
    if slots_mod:
        (max_slots,) = _getattrs(slots_mod, "MAX_ACTION_SLOTS")
        if max_slots:
            detail = (
                f"Ô Hành Động (số lượt ra đòn/Turn thật) — Turn 1 mỗi thành viên (kể cả "
                f"Solo/PvP) nhận đúng 1 Ô; từ Turn 2, mỗi Turn +1 Ô MỚI random cho 1 người "
                f"còn sống trong đội (cộng dồn vĩnh viễn, không ép công bằng), tới khi TỔNG "
                f"Ô của cả đội chạm trần {max_slots}."
            )
            lines.append(f"- {detail}")
            _add_entity(["o hanh dong", "action slot", "luot hanh dong"], detail)

    dmg_mod = _safe_import("core.damage_types")
    if dmg_mod:
        (names,) = _getattrs(dmg_mod, "DAMAGE_DISPLAY_NAMES")
        if names:
            detail = (
                "Loại Sát Thương gồm " + "/".join(names.values()) + " — mỗi đòn Đánh "
                "Thường/Skill/E.G.O mang ĐÚNG 1 loại cố định (riêng 1 Danh Tính đặc biệt "
                "roll ngẫu nhiên mỗi lần dùng), tra kháng cự theo ĐÚNG dòng tương ứng của "
                "Danh Tính bị đánh, không lấy trung bình cả 3 dòng."
            )
            lines.append(f"- {detail}")
            _add_entity(["loai sat thuong", "slash", "pierce", "blunt"], detail)

    araya_mod = _safe_import("core.araya")
    if araya_mod:
        mult, bonus, turns = _getattrs(
            araya_mod, "ARAYA_DSB_GAIN_MULT", "ARAYA_DEATH_DSB_BONUS", "ARAYA_SURVIVE_TURNS"
        )
        if mult is not None:
            detail = (
                f"🕊️ Bù Nhìn Araya — tự động đi kèm bất kỳ ai mặc Ryōshū [HoS] vào trận: "
                f"tích DSB nhanh gấp {mult} lần, được Miễn Nhiễm Stagger 1 lần/trận ngay "
                f"từ đầu, rồi tự 'vỡ' sau khi sống sót {turns} lượt, cấp thêm {bonus} DSB "
                f"một lần lúc vỡ (không qua trần DSB/lượt thường)."
            )
            lines.append(f"- {detail}")
            _add_entity(["araya", "bu nhin araya"], detail)

    hos_mod = _safe_import("core.house_of_spiders")
    if hos_mod:
        bonus = getattr(hos_mod, "RIEN_DEATH_DMG_BONUS", None)
        if bonus is not None:
            detail = (
                "🕸️ House of Spiders — khi Ryōshū và Rien cùng chung 1 đội Dungeon: sát "
                "thương thật nhắm vào Ryōshū tự chuyển sang thành viên House of Spiders "
                f"đang ít máu nhất (có thể chính cô); nếu Rien tử trận, Ryōshū nhận vĩnh "
                f"viễn +{int(bonus * 100)}% sát thương Đánh Thường/Skill cho phần trận còn lại."
            )
            lines.append(f"- {detail}")
            _add_entity(["house of spiders", "hos"], detail)

    coin_mod = _safe_import("core.coin_types")
    if coin_mod:
        (descs,) = _getattrs(coin_mod, "COIN_DESCRIPTIONS")
        if descs:
            lines.append(
                "- Phân Loại Kỹ Năng (Coin Type) — mỗi Skill gồm nhiều Coin, mỗi Coin có "
                "thể mang 1 trong 6 loại: Normal (thường), Unbreakable (thua Clash vẫn "
                "đánh nhưng Power ép về 1, xuyên cả Counter), Counter (huỷ đòn đối thủ + "
                "phản sát thương), Follow-Up (chỉ dùng được khi có hiệu ứng Follow-Up), "
                "Lucky (5% x5 sát thương), AOE (không thể Clash, nhắm toàn bộ mục tiêu). "
                "Mỗi Coin còn có 10% khả năng TRƯỢT hẳn (0 dmg) trước khi cộng tổng — 'Coin Hit'."
            )
            for ct_key, desc in descs.items():
                _add_entity([ct_key], f"{ct_key} Coin — {desc}")

    corrosion_mod = _safe_import("core.corrosion_tiers")
    if corrosion_mod:
        tier_names, dice_cap, hp_mult, part_count = _getattrs(
            corrosion_mod, "TIER_DISPLAY_NAMES", "DICE_CAP_BY_TIER", "HP_MULTIPLIER_BY_TIER", "PART_COUNT_BY_TIER"
        )
        if tier_names and dice_cap:
            bits = [
                f"{tier_names[t]} (Dice Block tối đa {dice_cap.get(t, '?')}"
                + (f", HP x{hp_mult.get(t)}" if hp_mult and t in hp_mult else "")
                + (f", {part_count.get(t)} Phần Thân" if part_count and t in part_count else "")
                + ")"
                for t in tier_names
            ]
            detail = (
                "Cấp Độ Ăn Mòn (Zayin -> Aleph, suy từ Grade Fixer tốt nhất từng đạt "
                "trước khi sa ngã, Color Fixer LUÔN xếp thẳng Aleph): " + " -> ".join(bits) + ". "
                "Người đang Ăn Mòn được nhân HP + có thêm Phần Thân theo Cấp, còn Dice Block "
                "áp dụng cho CẢ 2 bên (Fixer tấn công lẫn thực thể Ăn Mòn) theo ĐÚNG Grade/Cấp "
                "của chính họ, KHÔNG phụ thuộc đối phương. Nhãn Quản Thúc song song (Safe -> "
                "Apollyon) đi kèm từng Cấp — dùng chung thang này với hệ L Corp."
            )
            lines.append(f"- {detail}")
            _add_entity(["cap an mon", "zayin", "teth", "waw", "aleph", "nhan quan thuc"], detail)

    return "\n".join(lines)


# =================================================================
# 15) 💰 KINH TẾ — Sinh Mệnh Tuần (Hardcore HP), thưởng Dungeon, Mảnh Vỡ
# =================================================================
def _build_economy_facts() -> str:
    mod = _safe_import("core.economy")
    if not mod:
        return ""
    lines = ["=== KINH TẾ (Sinh Mệnh Tuần / Thưởng Dungeon / Mảnh Vỡ) ==="]

    base_hp, per_level, loss = _getattrs(mod, "HARDCORE_MAX_HP", "HARDCORE_HP_PER_LEVEL", "HARDCORE_LOSS_PER_DEATH")
    starve_grace, starve_rate, starve_rate_both = _getattrs(
        mod, "STARVATION_GRACE_SECONDS", "STARVATION_LOSS_PER_HOUR", "STARVATION_LOSS_PER_HOUR_BOTH"
    )
    if base_hp is not None:
        detail = (
            f"🩸 Sinh Mệnh Tuần (Hardcore HP) — HOÀN TOÀN TÁCH BIỆT với HP trong 1 trận đấu "
            f"và với Đói/Khát. Trần khởi điểm {base_hp} (Level 1), +{per_level} mỗi Level user "
            f"(core/user_level.py). Tử trận trong Dungeon -> trừ {loss} điểm/lần. Cạn về 0 -> "
            f"gần như khoá TOÀN BỘ lệnh bot (trừ vài lệnh xem trạng thái) cho tới khi sang tuần "
            f"ISO mới (Admin có thể bật/tắt hồi sinh tự động qua `!week_revive`). Đói/Khát chạm "
            f"đáy LIÊN TỤC quá {int((starve_grace or 0)/60)} phút cũng tự bào thêm Sinh Mệnh Tuần "
            f"({starve_rate}/giờ nếu thiếu 1 thứ, {starve_rate_both}/giờ nếu thiếu cả 2). "
            f"Phòng Khám (`!treat`) chữa theo % trần này."
        )
        lines.append(f"- {detail}")
        _add_entity(["sinh menh tuan", "hardcore hp", "hardcore mode"], detail)

    floor_reward, floor_max, boss_min, boss_max = _getattrs(
        mod, "WEEKLY_FLOOR_CLEAR_REWARD", "WEEKLY_FLOOR_CLEAR_MAX", "BOSS_TICKET_MIN", "BOSS_TICKET_MAX"
    )
    if floor_reward is not None:
        detail = (
            f"🏚️ Thưởng Dungeon — vượt qua 1 Tầng bất kỳ: +{floor_reward} Lunacy/người, tối "
            f"đa {floor_max} lượt được thưởng/tuần/người (vẫn được vượt Tầng bình thường sau "
            f"đó, chỉ là không nhận thêm Lunacy). Hạ gục Boss Dungeon (Tầng chia hết cho 5): "
            f"CẢ tổ đội cùng nhận {boss_min}-{boss_max} Vé Quay ngẫu nhiên (roll chung 1 lần "
            f"cho cả team, không roll riêng từng người)."
        )
        lines.append(f"- {detail}")
        _add_entity(["thuong dungeon", "ve quay", "lunacy"], detail)

    shard_value, lunacy_per_shard = _getattrs(mod, "SHARD_VALUE", "LUNACY_PER_SHARD")
    if shard_value:
        detail = (
            "🧩 Mảnh Vỡ — dồn THEO SINNER (không theo từng id/costume riêng), khớp bảng quy "
            f"đổi gốc Limbus Company: Gold (3-sao, trúng trùng id đã sở hữu) +{shard_value.get('gold')}, "
            f"Purple (2-sao) +{shard_value.get('purple')}, Common (1-sao) +{shard_value.get('common')}. "
            f"1 Mảnh Vỡ (bất kỳ Sinner nào) đổi thẳng được {lunacy_per_shard} Lunacy qua `/shard_exchange`."
        )
        lines.append(f"- {detail}")
        _add_entity(["manh vo", "manh ban nga", "shard"], detail)

    return "\n".join(lines)


# =================================================================
# 16) 📈 LEVEL NGƯỜI CHƠI — XP, Status (STR/END/Mana), Tuổi Thọ, Chức Nghiệp
# =================================================================
def _build_user_level_facts() -> str:
    mod = _safe_import("core.user_level")
    if not mod:
        return ""
    lines = ["=== LEVEL NGƯỜI CHƠI (RIÊNG theo user, KHÁC ATK/DEF Level của Identity) ==="]

    xp_base, xp_step, combat_xp, personal_xp = _getattrs(
        mod, "XP_BASE", "XP_STEP", "COMBAT_XP_GAIN", "PERSONAL_SKILL_XP_GAIN"
    )
    if xp_base is not None:
        detail = (
            f"📈 Level user — TĂNG qua combat, ÁP DỤNG CHUNG cho bất kỳ Identity nào đang "
            f"/equip (KHÁC ATK/DEF Level gắn cứng theo Identity). Lên Level {xp_base} XP "
            f"(Lv1->2), +{xp_step} XP mỗi Level kế tiếp. XP combat: PvP +{combat_xp.get('pvp')}, "
            f"Dungeon +{combat_xp.get('dungeon')}, World Corrosion +{combat_xp.get('world_corrosion')}, "
            f"Đợt Tràn (apoc) +{combat_xp.get('apoc')}. Đấu Ma Pháp (`/kynang`) cũng cho XP riêng: "
            f"roleplay +{personal_xp.get('roleplay')}, tấn công +{personal_xp.get('duel_attack')}, "
            f"phòng thủ +{personal_xp.get('duel_defense')}, cast Skill +{personal_xp.get('duel_cast')}. "
            f"Lên Level tự động hồi ĐẦY Mana LẪN Sinh Mệnh Tuần về đúng trần mới."
        )
        lines.append(f"- {detail}")
        _add_entity(["level user", "len level", "xp"], detail)

    mana_base, mana_per_level, mana_regen = _getattrs(mod, "MANA_CAP_BASE", "MANA_CAP_PER_LEVEL", "MANA_REGEN_PER_HOUR")
    if mana_base is not None:
        detail = (
            f"🔮 Mana (Ma Lực) — trần {mana_base} + {mana_per_level}/Level. CHỈ hồi khi Đói VÀ "
            f"Khát cùng gần đầy 100% ('cơ thể khoẻ mạnh nhất'), tốc độ {mana_regen:g}/giờ theo "
            f"tỉ lệ % sức khoẻ đó — đói/khát càng thấp hồi càng chậm/không hồi gì."
        )
        lines.append(f"- {detail}")
        _add_entity(["mana", "ma luc"], detail)

    lifespan_days = getattr(mod, "LIFESPAN_INITIAL_DAYS", None)
    if lifespan_days is not None:
        lifespan_years = lifespan_days // 365
        detail = (
            f"🕰️ Tuổi Thọ Hồn Thư — bắt đầu {lifespan_days} ngày SERVER (~{lifespan_years} năm), đếm theo "
            f"THỜI GIAN SERVER (core/game_time.py, chạy nhanh hơn thời gian thật) kể từ lúc lập "
            f"Hồn Thư. Tuổi nhân vật hiển thị riêng và tăng theo thời gian server/timeskip. "
            f"Mỗi XP combat cũng 'cống hiến' thêm chút Tuổi Thọ (LIFESPAN_DAYS_PER_XP). "
            f"Cạn về 0 -> 'ĐÃ CẠN TUỔI THỌ' (flavor, chưa có hình phạt cơ chế cứng)."
        )
        lines.append(f"- {detail}")
        _add_entity(["tuoi tho", "hon thu tuoi tho"], detail)

    str_base, str_per, end_base, end_per, mana_stat_base, mana_stat_per, classes = _getattrs(
        mod, "STR_BASE", "STR_PER_LEVEL", "END_BASE", "END_PER_LEVEL", "MANA_BASE", "MANA_PER_LEVEL",
        "CLASS_STAT_MULTIPLIERS"
    )
    if str_base is not None:
        detail = (
            f"💪 Status Hồn Thư (STR/END/Mana hiển thị) — suy TUYẾN TÍNH từ Level: STR "
            f"{str_base}+{str_per}/Lv, END {end_base}+{end_per}/Lv, Mana {mana_stat_base}+"
            f"{mana_stat_per}/Lv. 3 Chức Nghiệp (Dị Thể/Nhân Viên L Corp/Hiệp Sĩ) NHÂN THÊM "
            f"hệ số riêng vào NHỊP TĂNG mỗi Level (không đổi số gốc ở Level 1) — VD Dị Thể ưu "
            f"tiên END/STR, Nhân Viên L Corp ưu tiên Mana, Hiệp Sĩ ưu tiên STR/END. Đây là số "
            f"THUẦN hiển thị Hồn Thư, KHÔNG dùng tính combat thật (combat vẫn theo ATK/DEF "
            f"Level của Identity)."
        )
        lines.append(f"- {detail}")
        _add_entity(["str", "end", "chuc nghiep", "stat class"], detail)

    return "\n".join(lines)


# =================================================================
# 17) 🌀 TRẠNG THÁI HIỆU ỨNG — 13 Status Effect (Freeze, Power, Shin, Bleed...)
# =================================================================
def _build_status_effects_facts() -> str:
    mod = _safe_import("core.status_effects")
    if not mod:
        return ""
    lines = ["=== TRẠNG THÁI HIỆU ỨNG (13 Status Effect trong combat) ==="]

    freeze_turns = getattr(mod, "FREEZE_STUN_TURNS", None)
    if freeze_turns is not None:
        d = f"❄️ Freeze (Đóng Băng) — dính vào là bị Stun đúng {freeze_turns} lượt, không cộng dồn thời lượng."
        lines.append(f"- {d}"); _add_entity(["freeze", "dong bang"], d)

    fragile_bonus = getattr(mod, "FRAGILE_DAMAGE_TAKEN_BONUS", None)
    if fragile_bonus is not None:
        d = f"🔻 Fragile (Dễ Vỡ) — nhận thêm +{int(fragile_bonus*100)}% sát thương từ Attack và Skill, không stack."
        lines.append(f"- {d}"); _add_entity(["fragile", "de vo"], d)

    power_bonus, power_max = _getattrs(mod, "POWER_DMG_BONUS_PER_STACK", "POWER_MAX_STACKS")
    if power_bonus is not None:
        d = f"💪 Power (Sức Mạnh) — Skill KẾ TIẾP gây thêm {int(power_bonus*100)}%dmg mỗi stack (tối đa {power_max}), tiêu hết stack ngay sau khi dùng 1 Skill."
        lines.append(f"- {d}"); _add_entity(["power", "suc manh"], d)

    heal_pct, heal_max = _getattrs(mod, "HEAL_PERCENT_PER_STACK", "HEAL_MAX_STACKS")
    if heal_pct is not None:
        d = f"💚 Heal (Hồi Phục) — khi kích hoạt, hồi {int(heal_pct*100)}%Max HP mỗi stack (tối đa {heal_max} stack), tiêu hết stack ngay lúc kích hoạt."
        lines.append(f"- {d}"); _add_entity(["heal effect", "hoi phuc"], d)

    d = "➡️ Follow-Up — mở khoá 1 Skill 'Follow-Up' riêng của Identity sau khi thi triển đúng Skill kích hoạt nó, dùng được ĐÚNG 1 lần rồi mất."
    lines.append(f"- {d}"); _add_entity(["follow up", "follow-up"], d)

    mang_mult = getattr(mod, "MANG_CRIT_MULTIPLIER", None)
    if mang_mult is not None:
        d = f"👁️ Mang (望) — tiêu 1 stack để nhân {mang_mult:g}x sát thương Chí Mạng ở đòn kế tiếp."
        lines.append(f"- {d}"); _add_entity(["mang"], d)

    shin_crit, shin_reduce, shin_haste, shin_poise = _getattrs(
        mod, "SHIN_CRIT_DMG_BONUS", "SHIN_DAMAGE_TAKEN_REDUCTION", "SHIN_HASTE_EXTRA_TURN_PERCENT", "SHIN_POISE_GAIN_BONUS"
    )
    if shin_crit is not None:
        d = (
            f"✨ Shin (心) — khi có: LUÔN roll ra giá trị MAX cho block/attack/skill, +"
            f"{int(shin_crit*100)}% dmg Chí Mạng, -{int(shin_reduce*100)}% sát thương nhận vào, "
            f"+{shin_haste} điểm % Lượt Tốc Độ (chỉ PvP), +{shin_poise} Stack Poise/hành động. "
            f"Ryōshū có Shin VĨNH VIỄN cả trận, Rien chỉ có tạm thời vài lượt."
        )
        lines.append(f"- {d}"); _add_entity(["shin"], d)

    d = "🩸 Bleed (Chảy Máu) / 🔥 Burn (Bỏng) — 1 stack = 1 dmg/lượt, tự giảm 1 stack sau mỗi lần tick."
    lines.append(f"- {d}"); _add_entity(["bleed", "chay mau", "burn", "bong"], d)

    poison_decay = getattr(mod, "POISON_DECAY_PER_TURN", None)
    if poison_decay is not None:
        d = f"☠️ Poison (Độc) — 1 stack = 1 dmg/lượt, {'tự giảm dần' if poison_decay else 'KHÔNG tự giảm (bám dai hơn Bleed/Burn)'}."
        lines.append(f"- {d}"); _add_entity(["poison", "doc"], d)

    rupture_pct, rupture_cap = _getattrs(mod, "RUPTURE_PERCENT_PER_STACK", "RUPTURE_CAP_STACKS")
    if rupture_pct is not None:
        d = f"💢 Rupture (Rách Da) — mỗi stack gây {int(rupture_pct*100)}%Max HP/lượt, tính tối đa {rupture_cap} stack hiệu dụng."
        lines.append(f"- {d}"); _add_entity(["rupture", "rach da"], d)

    tremor_threshold, tremor_dmg = _getattrs(mod, "TREMOR_BURST_THRESHOLD", "TREMOR_BURST_DMG_PER_STACK")
    sink_threshold, sink_dmg = _getattrs(mod, "SINK_BURST_THRESHOLD", "SINK_BURST_DMG_PER_STACK")
    if tremor_threshold is not None:
        d = (
            f"🌋 Tremor (Chấn Động) / 🌊 Sink (Chìm Đắm) — KHÔNG tick đều, tích lũy âm thầm rồi "
            f"'nổ' 1 phát dmg lớn khi đạt ngưỡng (Tremor: {tremor_threshold} stack x{tremor_dmg} dmg; "
            f"Sink: {sink_threshold} stack x{sink_dmg} dmg), rồi reset về 0."
        )
        lines.append(f"- {d}"); _add_entity(["tremor", "chan dong", "sink", "chim dam"], d)

    def_bonus = getattr(mod, "DEFENSE_LEVEL_BLOCK_BONUS_PER_LEVEL", None)
    if def_bonus is not None:
        d = f"🛡️ Defense Level — chỉ số CỘNG DỒN VĨNH VIỄN, +{int(def_bonus*100)}% hiệu quả Block mỗi Level."
        lines.append(f"- {d}"); _add_entity(["defense level"], d)

    d = "🟦 Shield — kho hấp thụ dmg, trừ TRỰC TIẾP vào dmg trước khi chạm HP, cộng dồn không ghi đè."
    lines.append(f"- {d}"); _add_entity(["shield", "khien"], d)

    crit_bonus, crit_max = _getattrs(mod, "CRIT_DMG_UP_BONUS_PER_STACK", "CRIT_DMG_UP_MAX_STACKS")
    if crit_bonus is not None:
        d = f"💥 Crit DMG Up — +{int(crit_bonus*100)}%dmg Chí Mạng mỗi stack (tối đa {crit_max}), độc lập với Poise."
        lines.append(f"- {d}"); _add_entity(["crit dmg up"], d)

    return "\n".join(lines)


# =================================================================
# 18) 🎖️ FIXER — Grade 1-9, Color Fixer, Final Selection
# =================================================================
def _build_fixer_facts() -> str:
    mod = _safe_import("core.fixer")
    if not mod:
        return ""
    lines = ["=== CHỨNG CHỈ FIXER (Final Selection — sống sót + đủ KPI) ==="]

    templates, starting = _getattrs(mod, "FIXER_GRADE_TEMPLATES", "STARTING_GRADE")
    if templates:
        detail = (
            f"🎖️ 9 Grade Fixer (1 = khó/cao nhất, 9 = dễ/thấp nhất) — MỌI người đều bắt đầu "
            f"từ Grade {starting}, phải ĐI TUẦN TỰ từng bậc (đạt Grade 9 mới được thử Grade 8, "
            f"không nhảy cóc). Mỗi Grade có KPI riêng (số quái/Boss cần hạ + Tầng Dungeon tối "
            f"thiểu phải vượt qua) trong 1 lượt thử thách — CHẾT DÙ 1 LẦN giữa thử thách là "
            f"THẤT BẠI NGAY LẬP TỨC ('Final Selection' thật)."
        )
        lines.append(f"- {detail}")
        _add_entity(["fixer", "grade fixer", "final selection", "chung chi fixer"], detail)
        for grade, tpl in templates.items():
            d = (
                f"Fixer Grade {grade} — cần hạ {tpl['kill_quota']} quái, {tpl['boss_quota']} Boss, "
                f"vượt tối thiểu Tầng {tpl['min_floor']}, sống sót xuyên suốt thử thách "
                f"({'sống sót NGHIÊM NGẶT' if tpl.get('last_survivor') else 'yêu cầu cơ bản'})."
            )
            _add_entity([f"grade {grade}", f"fixer grade {grade}"], d)

    color_title = getattr(mod, "COLOR_FIXER_TITLE", None)
    if color_title is not None:
        detail = (
            f"🎨 {color_title} — danh xưng CAO NHẤT, ĐỨNG TRÊN Grade 1 nhưng KHÔNG roll qua "
            f"KPI/thử thách nào — Admin tuyển chọn THỦ CÔNG cho Fixer mạnh nhất. Có thể vừa giữ "
            f"Chứng Chỉ Grade 1 vừa được phong Color Fixer (2 thứ độc lập, không tự động có "
            f"nhau). Color Fixer được đặt biệt danh riêng + 1 role Discord tự đổi tên/màu."
        )
        lines.append(f"- {detail}")
        _add_entity(["color fixer"], detail)

    return "\n".join(lines)


# =================================================================
# 19) ☣️ TÍN ĐỒ / BẠCH TƯ TẾ — Cầu Nguyện, Ăn Mòn, KPI lây nhiễm, Mass Escape
# =================================================================
def _build_corrosion_cult_facts() -> str:
    mod = _safe_import("core.corrosion_cult")
    if not mod:
        return ""
    lines = ["=== TÍN ĐỒ / BẠCH TƯ TẾ (Cầu Nguyện & Ăn Mòn) ==="]

    tindo_cap, tindo_gain, tindo_min = _getattrs(mod, "TIN_DO_MAX_CORROSION", "TIN_DO_PRAYER_GAIN", "TIN_DO_MIN_PRAYERS")
    bttc_cap, bttc_gain = _getattrs(mod, "BACH_TU_TE_MAX_CORROSION", "BACH_TU_TE_PRAYER_GAIN")
    if tindo_cap is not None:
        detail = (
            f"🙏 Tín Đồ — cầu nguyện THEO NHÓM, cần ÍT NHẤT {tindo_min} người cùng lúc, mỗi "
            f"lượt +{tindo_gain} Ăn Mòn/người (thanh đầy ở {tindo_cap}). Cầu nguyện đều đặn "
            f"mỗi ngày -> giảm dần lượng nhận (kỷ luật hành lễ); bỏ lỡ ngày -> phạt ngược, lượt "
            f"kế tiếp nhận NHIỀU hơn.\n"
            f"⛪ Bạch Tư Tế — cầu nguyện MỘT MÌNH, +{bttc_gain} Ăn Mòn/lượt, thanh RỘNG hơn hẳn "
            f"({bttc_cap}, KHÔNG có kỷ luật hành lễ nào — chỉ tích luỹ, không tránh được). Nếu "
            f"Bạch Tư Tế bị Ăn Mòn HOÀN TOÀN -> kích hoạt NGAY 'Cơn Mưa Ăn Mòn' toàn server."
        )
        lines.append(f"- {detail}")
        _add_entity(["tin do", "bach tu te", "cau nguyen", "an mon cult"], detail)

    infect_chance, infect_gain, respawn_days = _getattrs(mod, "INFECTION_CHANCE", "INFECTION_GAIN", "RESPAWN_DAYS_AFTER_CORRUPTED_DEATH")
    if infect_chance is not None:
        detail = (
            f"☣️ Chế Độ Ăn Mòn — thanh Ăn Mòn đầy thì TỰ ĐỘNG bị điều khiển tấn công người khác "
            f"để LÂY (mỗi đòn {int(infect_chance*100)}% lây được, nạn nhân nhận +{infect_gain} Ăn "
            f"Mòn). Bị Fixer hạ gục khi ĐANG Ăn Mòn -> cần {respawn_days} ngày mới 'hồi sinh' "
            f"(hoặc được nhóm cầu nguyện 'thanh tẩy' cứu sớm hơn, sau khi đã bị hạ ít nhất 1 "
            f"lần). LẦN hạ gục ĐẦU TIÊN trong 1 đợt Ăn Mòn LUÔN được tha chắc chắn (cơ hội "
            f"thanh tẩy), lần thứ 2 trở đi mới tính chết thật."
        )
        lines.append(f"- {detail}")
        _add_entity(["dang an mon", "lay nhiem", "hoi sinh 7 ngay"], detail)

    kpi_min, kpi_max, unlock_days = _getattrs(mod, "DAILY_INFECTION_KPI_MIN", "DAILY_INFECTION_KPI_MAX", "KPI_UNLOCK_DURATION_DAYS")
    if kpi_min is not None:
        detail = (
            f"🎯 KPI Lây Nhiễm (Tín Đồ đang Ăn Mòn) — mỗi ngày cần hạ {kpi_min}-{kpi_max} mạng "
            f"người CHƯA Ăn Mòn trong World Corrosion Battle -> đạt đủ thì MỞ KHOÁ lệnh bot "
            f"{unlock_days} ngày (dù vẫn đang Ăn Mòn). Bạch Tư Tế KHÔNG có KPI này, chỉ thoát "
            f"được qua respawn 7 ngày."
        )
        lines.append(f"- {detail}")
        _add_entity(["kpi lay nhiem", "mo khoa an mon"], detail)

    mass_min, mass_max = _getattrs(mod, "MASS_ESCAPE_MIN", "MASS_ESCAPE_MAX")
    if mass_min is not None:
        detail = (
            f"🌀 Thoát Ăn Mòn Hàng Loạt — nếu TOÀN BỘ Tín Đồ/Bạch Tư Tế của server cùng lúc "
            f"đang Ăn Mòn (không còn ai 'bình thường') -> ngẫu nhiên {mass_min}-{mass_max} người "
            f"trong số đó ĐƯỢC THOÁT NGAY, lặp lại vô hạn lần mỗi khi server lại đầy 100%."
        )
        lines.append(f"- {detail}")
        _add_entity(["mass escape", "thoat an mon hang loat"], detail)

    return "\n".join(lines)


# =================================================================
# 20) 🦾 PHẦN THÂN — World Corrosion Battle (Boss-style body parts cho người chơi)
# =================================================================
def _build_corrosion_body_parts_facts() -> str:
    mod = _safe_import("core.corrosion_body_parts")
    if not mod:
        return ""
    carve_pct, skill_cd = _getattrs(mod, "MAX_TOTAL_CARVE_PERCENT", "PART_SKILL_CD")
    if carve_pct is None:
        return ""
    lines = ["=== PHẦN THÂN (World Corrosion Battle) ==="]
    detail = (
        f"🦾 Chỉ THỰC THỂ ĐANG ĂN MÒN mới có Phần Thân — số lượng theo Cấp Ăn Mòn (xem nhóm "
        f"cơ chế hệ thống, PART_COUNT_BY_TIER: Zayin 2 -> Aleph 6 phần). HP Phần Thân CẮT "
        f"THẲNG từ Max HP thân chính (tối đa {int(carve_pct*100)}% bị cắt, thân chính luôn còn "
        f"tối thiểu {int((1-carve_pct)*100)}% làm lõi). 'HP thân chính' hiển thị = lõi + tổng "
        f"HP mọi Phần Thân còn sống — trận chỉ kết thúc khi CẢ lõi lẫn mọi Phần Thân đều cạn. "
        f"Phần Thân KHÔNG tự ra đòn AI riêng — người chơi vẫn tự điều khiển lượt của mình; "
        f"Phần Thân chỉ là 1 LỚP HP PHỤ đối thủ có thể chọn nhắm vào, mang nhãn Skill thật "
        f"của Identity (random, có thể lặp), Chiêu Thức Phần Thân có hồi chiêu {skill_cd} lượt."
    )
    lines.append(f"- {detail}")
    _add_entity(["phan than", "body parts", "phan than an mon"], detail)
    return "\n".join(lines)


# =================================================================
# 21) 🌊 ĐỢT TRÀN Ô NHIỄM — Tận Thế, Cơn Mưa Ăn Mòn, lịch spawn cố định
# =================================================================
def _build_world_event_facts() -> str:
    mod = _safe_import("core.world_event")
    if not mod:
        return ""
    lines = ["=== ĐỢT TRÀN Ô NHIỄM (Apocalypse Wave) ==="]

    wave_min, wave_max, rain_mult = _getattrs(mod, "WAVE_THRESHOLD_MIN", "WAVE_THRESHOLD_MAX", "CORROSION_RAIN_MULTIPLIER")
    if wave_min is not None:
        detail = (
            f"🌊 Do ADMIN chủ động kích hoạt (`/apoc_start`) — mỗi đợt roll ngẫu nhiên 1 ngưỡng "
            f"'Tận Thế' {wave_min}-{wave_max} id thoát ra. Escaped_count chạm 100% ngưỡng -> "
            f"world_phase 'apocalypse' (cảnh báo); chạm {int(rain_mult*100)}% -> 'Cơn Mưa Ăn "
            f"Mòn' xảy ra, world_phase 'post_apocalypse' VĨNH VIỄN (chỉ Admin reset được). Fixer "
            f"hạ quái tương ứng trong Dungeon qua Quest để trừ ngược escaped_count."
        )
        lines.append(f"- {detail}")
        _add_entity(["dot tran o nhiem", "tan the", "con mua an mon"], detail)

    boss_chance, special_hour_chance = _getattrs(mod, "BOSS_SPAWN_CHANCE", "SPECIAL_HOUR_BOSS_CHANCE")
    mob_min, mob_max, boss_min, boss_max = _getattrs(mod, "MOB_SPAWN_MIN", "MOB_SPAWN_MAX", "BOSS_SPAWN_MIN", "BOSS_SPAWN_MAX")
    if boss_chance is not None:
        detail = (
            f"⏰ Lịch Spawn CỐ ĐỊNH mỗi ngày lúc 12h/16h/20h giờ Việt Nam (KHÔNG còn ngẫu nhiên "
            f"1-2h/lần) — mỗi mốc ra {mob_min}-{mob_max} quái thường (thường gặp) HOẶC "
            f"{boss_min}-{boss_max} Boss ({int(boss_chance*100)}% mốc thường, riêng mốc 20h VN "
            f"tăng hẳn lên {int(special_hour_chance*100)}% ra Boss — 'càng về cuối ngày càng "
            f"căng thẳng')."
        )
        lines.append(f"- {detail}")
        _add_entity(["lich spawn dot tran", "gio spawn apoc"], detail)

    return "\n".join(lines)


# =================================================================
# 22) 📖 HỒN THƯ — Chủng Tộc, Chức Nghiệp, Chúc Phúc, Đánh Giá Tiềm Năng
# =================================================================
def _build_soul_book_facts() -> str:
    mod = _safe_import("core.soul_book")
    if not mod:
        return ""
    lines = ["=== HỒN THƯ (魂書 Soul Book) ==="]

    race_display = getattr(mod, "RACE_DISPLAY", None)
    if race_display:
        detail = (
            "📖 Hồn Thư — hồ sơ cá nhân: Tuổi Thọ (core/user_level.py), Status (STR/END/Mana "
            "suy từ Level user), Kỹ Năng Cố Hữu (lấy thẳng theo Identity đang /equip, đổi Id là "
            "danh sách đổi theo ngay). Chủng Tộc mặc định " + race_display.get("nhan_toc", "Nhân Tộc")
            + ", trừ 3 ngoại lệ: " + ", ".join(v for k, v in race_display.items() if k != "nhan_toc")
            + " (Ngạ Quỷ do Admin gán tay, Vật Thể Ăn Mòn/Dị Thể tự suy từ trạng thái thật)."
        )
        lines.append(f"- {detail}")
        _add_entity(["hon thu", "soul book", "chung toc"], detail)

    letters = getattr(mod, "POTENTIAL_LETTERS", None)
    if letters:
        detail = (
            f"📈 Đánh Giá Tiềm Năng — điểm tổng hợp 7 trục số liệu (Level, Cấp Id đang /equip, "
            f"Grade Fixer/Color Fixer, Cấp Bậc L Corp, Cấp Ăn Mòn nếu đang Ăn Mòn, Rarity Ma "
            f"Pháp cao nhất đã thẩm định, Tier Skill Cá Nhân cao nhất) quy đổi ra 1 trong 7 "
            f"hạng: {' -> '.join(letters)} (F thấp nhất, S cao nhất)."
        )
        lines.append(f"- {detail}")
        _add_entity(["danh gia tiem nang", "hang tiem nang"], detail)

    blessing_db = getattr(mod, "ELEMENT_BLESSING_DB", None)
    if blessing_db:
        goddesses = sorted({v["goddess"] for v in blessing_db.values()})
        detail = (
            "🕊️ Chúc Phúc — 1 dòng theo Sinner sở hữu Id đang /equip (flavor), CỘNG THÊM 1 "
            "dòng/Nữ Thần cho mỗi Hệ Nguyên Tố Ma Pháp đã thẩm định. 8 Nữ Thần: " + ", ".join(goddesses)
            + " (VD Eir=Thuỷ, Sol=Hoả, Freya=Mộc, Ceres=Thổ, Althena=Thái Dương/Phong/Lôi/"
            "Ánh Sáng/Thánh, Naia=Nguyệt/Bóng Tối, Ira=Vận Mệnh/Không Gian/Hy Sinh/Biến Hoá, "
            "Noah=Sắc Đẹp). Thuần flavor — chưa gắn hiệu ứng cơ chế thật."
        )
        lines.append(f"- {detail}")
        _add_entity(["chuc phuc", "nu than", "giao hoi"], detail)

    return "\n".join(lines)


# =================================================================
# 23) 🏢 L CORP — Bắt Giữ Dị Thường, Enkephalin, Breach, Cấp Bậc Nhân Viên
# =================================================================
def _build_lcorp_facts() -> str:
    mod = _safe_import("core.lcorp")
    ranks_mod = _safe_import("core.lcorp_ranks")
    if not mod and not ranks_mod:
        return ""
    lines = ["=== L CORP (Bắt Giữ & Quản Thúc Dị Thường) ==="]

    if mod:
        work_types, enke_per_worker, buffer_hours = _getattrs(
            mod, "WORK_TYPES", "ENKE_PER_WORKER_PER_HOUR", "ENKE_MAX_BUFFER_HOURS"
        )
        if work_types:
            detail = (
                f"🏢 Fixer hạ gục THẬT 1 người đang Ăn Mòn -> bắt giữ thành 'Abnormality', đóng "
                f"dấu Cấp Zayin-Aleph theo Grade Fixer tốt nhất nạn nhân từng đạt (dùng chung "
                f"thang với Cấp Ăn Mòn). Nhân viên được gán vào 1 trong 4 Nhóm Công Việc: "
                f"{', '.join(work_types)} (mỗi Dị Thường có 1 nhóm 'ưa thích' + 1 nhóm 'bị ghét' "
                f"riêng, cố định lúc bắt). Sinh Enkephalin (⚗️ EnkE) theo thời gian thật, "
                f"{enke_per_worker}/người/giờ (Cấp Zayin), tích luỹ tối đa {buffer_hours} giờ "
                f"nếu không ai thu hoạch."
            )
            lines.append(f"- {detail}")
            _add_entity(["l corp", "lobotomy corp", "di thuong", "enkephalin", "abnormality"], detail)

        stability_max, min_workers = _getattrs(mod, "STABILITY_MAX", "MIN_WORKERS_STABLE_BY_TIER")
        if stability_max is not None:
            detail = (
                f"🚨 Vượt Ngục (Breach) — thanh `stability` (0-{int(stability_max)}, đầy lúc "
                f"mới bắt) tự hao nếu THIẾU người quản thúc theo Cấp (Cấp càng cao càng cần "
                f"nhiều người). Cạn về 0 -> Dị Thường thoát quản thúc, khoá assign/collect tới "
                f"khi `/lcorp_recapture`. Breach leo 3 Tầng nếu không dập kịp: giam trong "
                f"Thread riêng -> tràn kênh chính tổ chức -> lan sang các kênh khác."
            )
            lines.append(f"- {detail}")
            _add_entity(["breach", "vuot nguc", "stability l corp"], detail)

        captive_max = getattr(mod, "CAPTIVE_RESOLVE_MAX", None)
        if captive_max is not None:
            detail = (
                f"🔒 Captive Lockup — người chơi thật đứng sau Dị Thường (nguồn Ăn Mòn, KHÔNG "
                f"áp dụng cho Quái/Boss Đợt Tràn) bị giới hạn chỉ chat/lệnh trong Thread Phòng "
                f"Quản Thúc của mình, tới khi thanh `captive_resolve` (0-{int(captive_max)}) "
                f"đầy — tự tăng theo thời gian NỀN, hoặc chủ động đẩy nhanh qua `/lcorp_break_free`."
            )
            lines.append(f"- {detail}")
            _add_entity(["captive lockup", "bi nhot l corp"], detail)

    if ranks_mod:
        order, names = _getattrs(ranks_mod, "RANK_ORDER", "RANK_DISPLAY_NAMES")
        if order and names:
            detail = (
                "🎖️ Cấp Bậc Nhân Viên L Corp (thấp -> cao): "
                + " -> ".join(names.get(r, r) for r in order)
                + " — quyết định được xem/thao tác Dị Thường tới Nhãn Quản Thúc nào (Trainee chỉ "
                "đụng Safe, Director mới đụng Apollyon). Owner là Cấp DUY NHẤT có quyền tuyển/"
                "đuổi nhân viên khác."
            )
            lines.append(f"- {detail}")
            _add_entity(["cap bac l corp", "nhan vien l corp", "owner l corp"], detail)

    return "\n".join(lines)


# =================================================================
# 24) 🥊 CƠ CHẾ ĐẤU MA PHÁP (Personal Skill Duel) — core/personal_skill_duel.py +
# core/weapon_skills.py (thi triển Kỹ Năng Vũ Khí, KHÁC data/weapon_skills.py đã tóm ở
# nhóm 2) + core/duel_dummy.py (Ma Nộm Luyện Tập) + core/injury_status.py (Tình Trạng
# Thương Tổn RIÊNG cho Đấu Ma Pháp, chạy song song core/clinic.py).
# =================================================================
def _build_duel_mechanics_facts() -> str:
    lines = ["=== CƠ CHẾ ĐẤU MA PHÁP (PvP bằng bản thân, tách khỏi PvP Identity /fight) ==="]

    duel_mod = _safe_import("core.personal_skill_duel")
    if duel_mod:
        prof_cap, prof_dmg, prof_mana, prof_mana_cap, variance, block_red, evade, focus = _getattrs(
            duel_mod, "PROF_LEVEL_CAP", "PROF_DAMAGE_BONUS_PER_LEVEL", "PROF_MANA_DISCOUNT_PER_LEVEL",
            "PROF_MANA_DISCOUNT_CAP", "DAMAGE_VARIANCE", "BLOCK_DAMAGE_REDUCTION",
            "EVADE_DODGE_CHANCE", "FOCUS_DAMAGE_BONUS",
        )
        if prof_cap is not None:
            detail = (
                f"⚔️ Thông Thạo Kỹ Năng Cá Nhân leo tới Lv{int(prof_cap)}, mỗi Level +"
                f"{prof_dmg * 100:.0f}% sát thương và -{prof_mana * 100:.0f}% Mana tốn "
                f"(trần giảm {prof_mana_cap * 100:.0f}% dù Level cao tới đâu). Sát thương mọi đòn "
                f"dao động ngẫu nhiên +/-{variance * 100:.0f}%. Block giảm {block_red * 100:.0f}% "
                f"dmg đòn kế tiếp, Evade {evade * 100:.0f}% cơ hội né hoàn toàn, Focus +"
                f"{focus * 100:.0f}% sát thương đòn tấn công."
            )
            lines.append(f"- {detail}")
            _add_entity(["dau ma phap", "thong thao ky nang ca nhan", "block", "evade", "focus"], detail)
        soaked_max, soaked_pct = _getattrs(duel_mod, "SOAKED_MAX_STACKS", "SOAKED_DAMAGE_PER_STACK")
        if soaked_max is not None:
            detail = (
                f"💧 Hệ Nước (Thấm Nước): tối đa {soaked_max} tầng, mỗi tầng +{soaked_pct * 100:.0f}% "
                "sát thương NHẬN VÀO cho đòn tới, đầy trần tự 'vỡ' thành Đóng Băng rồi reset về 0. "
                "5 nhánh Kỹ Năng Nước: hồi phục/hỗ trợ/ngập lụt/đóng băng/vật lý, phân loại theo từ khoá."
            )
            lines.append(f"- {detail}")
            _add_entity(["tham nuoc", "soaked", "he nuoc dau ma phap"], detail)

    weapon_mod = _safe_import("core.weapon_skills")
    if weapon_mod:
        detail = (
            "🗡️ Thi triển Kỹ Năng Vũ Khí qua ĐÚNG lệnh `/kynang` — Cog tra `skill_key` ở "
            "Kỹ Năng Cá Nhân trước, không khớp mới rơi xuống Kỹ Năng Vũ Khí; đòn tầm xa dùng "
            "riêng bộ giá trị tầm bắn (RANGED_WEAPON_RANGE_VALUES: 'xa'/'ca_hai')."
        )
        lines.append(f"- {detail}")
        _add_entity(["ky nang vu khi thi trien"], detail)

    dummy_mod = _safe_import("core.duel_dummy")
    if dummy_mod:
        (max_hp, regen) = _getattrs(dummy_mod, "DUMMY_MAX_HP", "DUMMY_REGEN_DELAY_SECONDS")
        if max_hp is not None:
            detail = (
                f"🎯 Ma Nộm Luyện Tập (Sân Tập, Hội Mạo Hiểm Giả) — kho HP RIÊNG cố định "
                f"{int(max_hp)}, tách biệt Sinh Mệnh Tuần thật, mỗi người luyện riêng không đụng "
                f"máu nhau. Không Block/Evade/Khiên/Phản Đòn — chịu đòn thuần. Sau "
                f"{regen:.0f}s không ăn đòn thì tự hồi đầy. `!kynang` lên Ma Nộm vẫn tốn Mana + "
                "cộng Thông Thạo/XP thật."
            )
            lines.append(f"- {detail}")
            _add_entity(["ma nom luyen tap", "bia tap", "dummy"], detail)

    injury_mod = _safe_import("core.injury_status")
    # 🆕 core/core_injury_status.py — file THẬT RIÊNG BIỆT trong repo (KHÔNG phải
    # trùng lặp core/injury_status.py, dù docstring đầu file ghi giống hệt "core/
    # injury_status.py" do lịch sử đổi tên) — vẫn phải _safe_import() ĐÚNG path này để
    # _COVERED_MODULES ghi nhận, không thì fallback vẫn tự dump thô nó riêng.
    core_injury_mod = _safe_import("core.core_injury_status")
    if injury_mod is None:
        injury_mod = core_injury_mod
    if injury_mod:
        thresholds, chances = _getattrs(injury_mod, "SEVERITY_BY_PERCENT", "INFLICT_CHANCE")
        if thresholds:
            bits = [f"{k} (>= {p * 100:.0f}% Max HP/đòn, {chances.get(k, 0) * 100:.0f}% để lại di chứng)"
                    for k, p in thresholds]
            detail = (
                "🩸 Tình Trạng Thương Tổn (RIÊNG cho Đấu Ma Pháp, chạy song song `!treat` phòng "
                "khám chứ không thay thế) — mức độ suy theo %Max HP mất trong 1 đòn: " + "; ".join(bits) +
                ". Mỗi thương tổn tự bào Sinh Mệnh Tuần theo giờ/phút thật trôi qua (tính lại lúc "
                "đọc, không cần task loop), có thể tự cầm máu hoặc leo nặng thêm nếu bỏ mặc quá lâu, "
                "và chỉ khỏi khi chữa ĐÚNG thủ thuật tương ứng."
            )
            lines.append(f"- {detail}")
            _add_entity(["tinh trang thuong ton", "thuong ton dau ma phap", "di chung"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 25) 🗡️ CƠ CHẾ CHIẾN ĐẤU NÂNG CAO (Identity PvP/Dungeon) — core/battle.py (1v1),
# core/dungeon_battle.py (PvE/Co-op, cùng bộ cơ chế EGO/Corrosion/Manifest), core/
# models.py (Hardblood/Poise/Bladetrail/DSB — hiệu ứng RIÊNG theo Identity), core/
# map_gates.py (Giấy Thông Hành chặn Cổng bản đồ), core/coinflip.py (roll Power Coin).
# =================================================================
def _build_advanced_combat_facts() -> str:
    lines = ["=== CƠ CHẾ CHIẾN ĐẤU NÂNG CAO (PvP Identity /fight & Dungeon) ==="]

    battle_mod = _safe_import("core.battle")
    dungeon_mod = _safe_import("core.dungeon_battle")
    src = battle_mod or dungeon_mod
    if src:
        stagger_mult, ego_dur, ego_cost, ego_corr, dice_max = _getattrs(
            src, "STAGGER_MULTIPLIER", "EGO_AWAKEN_DURATION", "EGO_AWAKEN_HP_COST_PERCENT",
            "EGO_CORROSION_MULTIPLIER", "SKILL_DICE_MAX",
        )
        if stagger_mult is not None:
            detail = (
                f"💫 Stagger (Chao Đảo): thua Clash nhận x{stagger_mult} sát thương + "
                "choáng. Thức Tỉnh E.G.O (Awaken) kéo dài "
                f"{ego_dur} lượt, tốn {ego_cost * 100:.0f}% Max HP để kích hoạt, nếu đang "
                f"Ăn Mòn thì sát thương E.G.O nhân thêm x{ego_corr}. Ô Xúc Xắc Kỹ Năng (Skill "
                f"Dice) trần {dice_max}, hồi 1-2 ô/lượt."
            )
            lines.append(f"- {detail}")
            _add_entity(["stagger", "thuc tinh ego", "ego awaken", "xuc xac ky nang"], detail)
        misfire, ego_proc = _getattrs(src, "CORROSION_ACTION_MISFIRE_CHANCE", "CORROSION_ACTION_EGO_PROC_CHANCE")
        if misfire is not None:
            detail = (
                f"☣️ Đang Ăn Mòn: mỗi hành động {misfire * 100:.0f}% khả năng 'bắn lạc' (misfire), "
                f"{ego_proc * 100:.0f}% khả năng tự proc hiệu ứng E.G.O phụ ngoài ý muốn — mô phỏng "
                "sự mất kiểm soát của cơ thể đang bị Ăn Mòn."
            )
            lines.append(f"- {detail}")
            _add_entity(["an mon chien dau", "corrosion misfire"], detail)
        angelica_cd, waltz_cd, waltz_mult = _getattrs(
            src, "ANGELICA_MASK_COOLDOWN", "ANGELICA_WALTZ_COOLDOWN", "ANGELICA_WALTZ_MULTIPLIER"
        )
        if angelica_cd is not None:
            detail = (
                f"🎭 Cơ chế riêng theo Identity (Manifest): Angelica — Gỡ Mặt Nạ không cooldown, "
                f"Đeo lại tốn {angelica_cd} lượt hồi; Waltz in White (chỉ dùng được khi Sanity < 0 "
                f"và chưa đeo mặt nạ) hồi {waltz_cd} lượt, nhân x{waltz_mult} sát thương. Butler/"
                "Heishou/Contempt Manifest, Ryōshū Blade... mỗi id có bộ hiệu ứng riêng khi 'hoá thân'."
            )
            lines.append(f"- {detail}")
            _add_entity(["angelica", "manifest", "waltz in white"], detail)

    models_mod = _safe_import("core.models")
    if models_mod:
        hb_max, hb_t2, hb_t3, poise_max, poise_crit_cap = _getattrs(
            models_mod, "HARDBLOOD_MAX", "HARDBLOOD_TIER2", "HARDBLOOD_TIER3",
            "POISE_MAX", "POISE_CRIT_CHANCE_CAP",
        )
        if hb_max is not None:
            detail = (
                f"🩸 Huyết Hỏa (Hardblood, RIÊNG theo id có kit): tối đa {hb_max} tầng, mốc "
                f"{hb_t2}/{hb_t3} tầng mở hiệu ứng bậc cao hơn, tự hao mỗi lượt. Thế Vững (Poise, "
                f"id khác): tối đa {poise_max} tầng, mỗi tầng cộng dồn % chí mạng (trần "
                f"{poise_crit_cap * 100:.0f}%) và sát thương E.G.O, cũng tự hao mỗi lượt."
            )
            lines.append(f"- {detail}")
            _add_entity(["huyet hoa", "hardblood", "the vung", "poise"], detail)
        dsb_max = getattr(models_mod, "RYOSHU_DSB_MAX", None)
        if dsb_max is not None:
            detail = (
                f"🗡️ Ryōshū — thanh DSB (Dục Sát Bổn) tối đa {dsb_max}, tích đủ mở khoá chiêu "
                "thức mạnh hơn (Rend Space/Tiansha/Echoshear tuỳ trạng thái Kiếm)."
            )
            lines.append(f"- {detail}")
            _add_entity(["dsb", "ryoshu dsb"], detail)

    gates_mod = _safe_import("core.map_gates")
    if gates_mod:
        detail = (
            "🔒 Giấy Thông Hành bản đồ (core/map_gates.py) — 1 số Cổng dẫn map yêu cầu giữ ÍT "
            "NHẤT 1 role passport hợp lệ (quan hệ HOẶC); Quốc Vương LUÔN qua được MỌI cổng bất "
            "kể map yêu cầu gì. Không đủ điều kiện thì đứng nguyên tại ô trước cổng, không mất lượt."
        )
        lines.append(f"- {detail}")
        _add_entity(["giay thong hanh", "map passport", "cong bi khoa"], detail)

    coinflip_mod = _safe_import("core.coinflip")
    if coinflip_mod:
        sp_min, sp_max, diff_th, diff_bonus = _getattrs(
            coinflip_mod, "SANITY_MULT_MIN", "SANITY_MULT_MAX",
            "OFFENSE_LEVEL_DIFF_THRESHOLD", "OFFENSE_LEVEL_DIFF_BONUS",
        )
        if sp_min is not None:
            detail = (
                f"🪙 Roll Power Coin theo Sanity (SP): SP=-45 -> khoảng roll co còn "
                f"x{sp_min}, SP=+45 -> giãn x{sp_max} so với Level Coin gốc. Chênh Level tấn công "
                f"đủ {diff_th} trở lên được cộng thêm +{diff_bonus} Power/Coin."
            )
            lines.append(f"- {detail}")
            _add_entity(["coin power", "sanity coin", "clash"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 26) 🃏 BOSS REAL-TIME THÁP ZENITH — core/babel_tower.py (engine PvE theo tầng) +
# core/babel_boss_alice.py (profile mid-boss Alice, Tầng 50) + core/babel_realtime_boss.py
# (hạ tầng chung cho boss chạy real-time, hiện chỉ Alice dùng).
# =================================================================
def _build_babel_realtime_facts() -> str:
    lines = ["=== BOSS REAL-TIME THÁP ZENITH (khác quái thường theo lượt) ==="]

    tower_mod = _safe_import("core.babel_tower")
    if tower_mod:
        melee_r, ranged_r, aggro_r, oneshot_mob, oneshot_player = _getattrs(
            tower_mod, "MELEE_RANGE", "RANGED_RANGE", "AGGRO_SIGHT_RANGE",
            "ONESHOT_GAP_MOB", "ONESHOT_GAP_PLAYER",
        )
        if melee_r is not None:
            detail = (
                f"🗺️ Quái Babel Tower đứng thật trên bản đồ 3D (core/field_position.py) — tầm "
                f"cận chiến {melee_r} bước, tầm xa {ranged_r} bước, aggro tự động khi người chơi "
                f"vào phạm vi {aggro_r} bước. Chênh sức mạnh đủ {oneshot_mob} (quái mạnh hơn) "
                f"hoặc {oneshot_player} (người mạnh hơn, không áp dụng boss) là one-shot đối "
                "phương ngay lập tức."
            )
            lines.append(f"- {detail}")
            _add_entity(["babel tower quai", "aggro babel", "one shot babel"], detail)

    alice_mod = _safe_import("core.babel_boss_alice")
    if alice_mod:
        floor, hp, atk, vorpal_mult, vorpal_hits, execute_th = _getattrs(
            alice_mod, "ALICE_FLOOR", "ALICE_HP_ABSOLUTE", "ALICE_ATK_ABSOLUTE",
            "VORPAL_BLADE_MULT", "VORPAL_BLADE_HITS", "VORPAL_BLADE_EXECUTE_THRESHOLD",
        )
        if floor is not None:
            detail = (
                f"🃏 Alice (Wonderland) — mid-boss real-time DUY NHẤT hiện có, Tầng {floor} Vùng I "
                f"Ngoại Vi, HP tuyệt đối {hp}, ATK gốc {atk}. Chiêu Vorpal Blade: {vorpal_hits} đòn "
                f"x{vorpal_mult}, tự Execute (hạ gục thẳng) nếu mục tiêu dưới "
                f"{execute_th * 100:.0f}% HP hiện tại. Có đòn tầm xa Air Slash (telegraph báo "
                "trước theo giây thật) và cảnh báo an toàn khoảng cách cho đòn cận chiến."
            )
            lines.append(f"- {detail}")
            _add_entity(["alice", "alice wonderland", "vorpal blade"], detail)

    briar_mod = _safe_import("core.babel_boss_briar_rose")
    if briar_mod:
        floor, hp, atk, defense = _getattrs(
            briar_mod, "BOSS_FLOOR", "BOSS_HP_ABSOLUTE", "BOSS_ATK_ABSOLUTE",
            "BOSS_DEF_ABSOLUTE",
        )
        if floor is not None:
            detail = (
                f"🌹 Briar Rose — mid-boss real-time THỨ HAI (sau Alice), Tầng {floor} Vùng I "
                f"Ngoại Vi, HP tuyệt đối {hp}, ATK gốc {atk}, DEF tuyệt đối {defense}. ĐỨNG YÊN "
                f"tuyệt đối trong suốt trận (không tiến lại gần, không đánh thường tầm gần), "
                f"tỉnh dậy NGAY khi có người hành động lần đầu trên tầng (bất kể khoảng cách)."
            )
            lines.append(f"- {detail}")
            _add_entity(["briar rose", "boss tang 100", "boss vung i"], detail)

        cd_actions, def_mult, mov_debuff, atkspd_debuff, debuff_dur = _getattrs(
            briar_mod, "ENTANGLE_CD_ACTIONS", "ENTANGLE_DEF_MULT",
            "ENTANGLE_MOV_DEBUFF_PERCENT", "ENTANGLE_ATKSPD_DEBUFF_PERCENT",
            "ENTANGLE_DEBUFF_DURATION_SECONDS",
        )
        if cd_actions is not None:
            detail = (
                f"🗡️ Entangle (Briar Rose) — hồi chiêu sau mỗi {cd_actions} hành động liên tiếp "
                f"của người chơi, sát thương RIÊNG của chiêu = {def_mult * 100:.1f}% DEF TUYỆT "
                "ĐỐI của chính Briar Rose (KHÔNG dùng ATK như Vorpal Blade của Alice), cộng thêm "
                "vào sát thương đánh thường gốc của bà. Tung theo 2 kiểu: 1 đường gai xuyên đất "
                "(phải rời khỏi cả đường trước khi hết giờ) hoặc nhiều khối vuông đỏ random trên "
                f"bản đồ. Trúng đòn bị giảm {mov_debuff * 100:.0f}% tốc độ di chuyển và "
                f"{atkspd_debuff * 100:.0f}% tốc độ đánh trong {debuff_dur:.0f} giây."
            )
            lines.append(f"- {detail}")
            _add_entity(["entangle"], detail)

        vine_trigger, vine_bonus, vine_stacks, thorns_pct, reju_pct, reju_interval = _getattrs(
            briar_mod, "VINE_BARRIER_HIT_TRIGGER", "VINE_BARRIER_DEF_BONUS_PERCENT",
            "VINE_BARRIER_MAX_STACKS", "THORNS_REFLECT_PERCENT",
            "REJUVENATION_HEAL_PERCENT_OF_MAX_HP", "REJUVENATION_INTERVAL_SECONDS",
        )
        if vine_trigger is not None:
            detail = (
                f"🩹 Vine Barrier (passive Briar Rose) — cứ mỗi {vine_trigger} đòn Briar Rose "
                f"ĐÁNH TRÚNG người chơi thì tự cộng thêm {vine_bonus * 100:.2f}% DEF gốc cho "
                f"CHÍNH bà trong 20 giây, cộng dồn tối đa {vine_stacks} lần cùng lúc. Trait "
                f"\"Thorns\" tự động phản {thorns_pct * 100:.0f}% sát thương NHẬN VÀO cho người "
                f"vừa đánh trúng bà. Trait \"Rejuvenation\" tự hồi {reju_pct * 100:.0f}% Sinh Mệnh "
                f"Tối Đa của CHÍNH bà mỗi {reju_interval:.0f} giây thật."
            )
            lines.append(f"- {detail}")
            _add_entity(["vine barrier", "thorns briar rose", "rejuvenation briar rose"], detail)

        hit_pct, poison_pct, poison_tick, poison_dur, instakill = _getattrs(
            briar_mod, "HAZARD_THORN_HIT_DAMAGE_PERCENT_OF_MAX_HP",
            "HAZARD_THORN_POISON_PERCENT_OF_MAX_HP_PER_TICK", "HAZARD_THORN_POISON_TICK_SECONDS",
            "HAZARD_THORN_POISON_DURATION_SECONDS", "HAZARD_DENSE_THORN_INSTAKILL",
        )
        if hit_pct is not None:
            detail = (
                f"🌵 Địa hình gai Tầng 100 (khác kỹ năng boss) — bước vào ô gai THƯỜNG mất ngay "
                f"{hit_pct * 100:.0f}% Sinh Mệnh Tối Đa, cộng thêm nhiễm độc {poison_pct * 100:.0f}% "
                f"mỗi {poison_tick:.0f} giây trong {poison_dur:.0f} giây (không thể ra đòn khi còn "
                f"đứng trong ô gai). Ô gai \"cực kỳ rậm rạp\" thì {'CHẮC CHẮN chết ngay tại chỗ' if instakill else 'không gây chết ngay'}, bất kể trạng thái."
            )
            lines.append(f"- {detail}")
            _add_entity(["gai briar rose", "dia hinh gai tang 100", "gai ram rap"], detail)

    rt_mod = _safe_import("core.babel_realtime_boss")
    if rt_mod:
        tick, wipe_delay = _getattrs(rt_mod, "TICK_INTERVAL_SECONDS", "BABEL_WIPE_DELETE_DELAY_SECONDS")
        if tick is not None:
            detail = (
                f"⏱️ Hạ tầng boss real-time — chạy vòng lặp tick mỗi {tick}s thật, luân chuyển "
                "qua các Phase (idle -> approaching -> talking/thinking -> telegraph ranged/melee "
                f"-> stunned/dead). Toàn đội bị toàn diệt thì thông báo tự xoá sau {wipe_delay:.0f}s "
                "cho người chơi kịp đọc."
            )
            lines.append(f"- {detail}")
            _add_entity(["boss real time", "phase boss babel"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 27) 🌊 ĐỒNG HỒ ĐỢT TRÀN Ô NHIỄM — core/apoc_idle.py (đồng hồ im lặng chờ engage/idle)
# + core/apoc_mobs.py (quái/id thật thoát ra đứng chờ trong kênh, thay embed suông).
# =================================================================
def _build_apoc_mechanics_facts() -> str:
    lines = ["=== CƠ CHẾ ĐỢT TRÀN Ô NHIỄM (quái/boss thoát ra đứng chờ thật) ==="]

    idle_mod = _safe_import("core.apoc_idle")
    if idle_mod:
        wait_engage, ping, force_after = _getattrs(
            idle_mod, "WAIT_ENGAGE_SECONDS", "IDLE_PING_SECONDS", "IDLE_FORCE_AFTER_PING_SECONDS"
        )
        if wait_engage is not None:
            detail = (
                f"⏱️ Đồng Hồ Im Lặng: quái/boss thoát ra chờ {wait_engage:.0f}s thật để có người "
                f"tương tác; nếu im lặng tiếp {ping:.0f}s thì ping nhắc, im lặng thêm "
                f"{force_after:.0f}s nữa sau ping thì tự động ép xử lý (không treo vô thời hạn)."
            )
            lines.append(f"- {detail}")
            _add_entity(["dong ho im lang", "quai apoc cho"], detail)

    mobs_mod = _safe_import("core.apoc_mobs")
    if mobs_mod:
        boss_hp_mult = getattr(mobs_mod, "BOSS_HP_MULT", None)
        if boss_hp_mult is not None:
            detail = (
                f"👹 Quái thoát ra ĐỨNG THẬT trong kênh (thay vì chỉ embed thông báo suông), có "
                f"thể đánh trực tiếp; nếu là Boss thì HP nhân x{boss_hp_mult} so với quái thường. "
                "1 số id đặc biệt (Rien, The Black Silence, Angelica, Ryōshū Blade...) bị loại "
                "khỏi pool ngẫu nhiên, chỉ xuất hiện qua cơ chế riêng."
            )
            lines.append(f"- {detail}")
            _add_entity(["quai thoat ra", "boss dot tran"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 28) 🏚️ DUNGEON MỞ RỘNG — core/dungeon_rooms.py (hệ Phòng random Combat/Event/Trống
# mỗi Tầng) + core/dungeon_rooms_ui.py (embed/View) + core/dungeon_gift_engine.py (áp
# cơ chế E.G.O Gift lên 1 phiên DungeonRun) + core/boss_parts.py (Phần Thân Boss random
# anatomy) + core/mortenax.py (cơ chế riêng id Mortenax Blade).
# =================================================================
def _build_dungeon_extra_facts() -> str:
    lines = ["=== DUNGEON MỞ RỘNG (Hệ Phòng / E.G.O Gift / Phần Thân Boss / id đặc biệt) ==="]

    rooms_mod = _safe_import("core.dungeon_rooms")
    if rooms_mod:
        default_rooms, gift_common = _getattrs(rooms_mod, "DEFAULT_ROOMS_PER_FLOOR", "GIFT_CHANCE_COMMON")
        if default_rooms is not None:
            detail = (
                f"🚪 Mỗi Tầng chia thành {default_rooms} Phòng nhánh, mỗi Phòng random 1 trong 3 "
                "loại: Combat (dùng chung engine DungeonRun thật), Event (mô tả + ảnh + đúng 2 lựa "
                "chọn, kết quả CHỈ roll đúng lúc bấm nút, không lộ trước), Trống (hiệu ứng cố định, "
                f"đổi nhịp). Phòng Sự Kiện có ~{gift_common * 100:.0f}% cơ hội cấp Gift bậc thường."
            )
            lines.append(f"- {detail}")
            _add_entity(["he phong dungeon", "phong su kien", "faust system"], detail)

    rooms_ui_mod = _safe_import("core.dungeon_rooms_ui")
    if rooms_ui_mod:
        labels = getattr(rooms_ui_mod, "ROOM_LABELS", None)
        if labels:
            detail = (
                "🖼️ UI Discord (Embed/View) cho Hệ Phòng — tái dùng nguyên logic thuần của "
                "core/dungeon_rooms.py (roll_floor_layout/pick_event/resolve_choice), chỉ lo phần "
                "hiển thị: " + ", ".join(labels) + ", mỗi loại Phòng (Combat/Event/Trống) có emoji "
                "và màu embed riêng để phân biệt nhanh (VD embed Sự Kiện tím, embed kết quả xanh lá)."
            )
            lines.append(f"- {detail}")
            _add_entity(["ui hen phong dungeon", "room labels", "embed phong dungeon"], detail)

    gift_mod = _safe_import("core.dungeon_gift_engine")
    if gift_mod:
        weights, sanity_max = _getattrs(gift_mod, "RARITY_WEIGHTS", "SANITY_MAX")
        if weights:
            detail = (
                "🎁 E.G.O Gift áp dụng lên 1 phiên Dungeon — bot KHÔNG có Affinity/Coin Power/Poise "
                "tốc độ gốc Limbus nên mọi Gift đều QUY ĐỔI (không port 1:1): 'tăng sát thương' -> "
                "gain_power(), 'giảm giáp' -> block_debuff_stacks, '+dmg nhận vào' -> fragile, "
                "'+tốc/đánh trước' quy đổi thành gain_power(). Độ hiếm: " +
                ", ".join(f"{k} {v}%" for k, v in weights.items()) + f". Trần Sanity {sanity_max}."
            )
            lines.append(f"- {detail}")
            _add_entity(["ego gift dungeon", "do hiem gift"], detail)

    parts_mod = _safe_import("core.boss_parts")
    if parts_mod:
        min_parts, max_carve, use_chance = _getattrs(
            parts_mod, "MIN_BODY_PARTS_PER_SPAWN", "MAX_TOTAL_CARVE_PERCENT", "PART_SKILL_USE_CHANCE"
        )
        if min_parts is not None:
            detail = (
                f"🦾 Phần Thân Boss (Left/Right Arm/Leg, Thân, Đầu) — mỗi lần Boss spawn (Dungeon "
                f"lẫn Đợt Tràn) RANDOM chọn 1 tập con trong pool giải phẫu, tối thiểu "
                f"{min_parts} phần; target trực tiếp qua số quái (VD `/skill 1 2`). Tổng %HP các "
                f"Phần Thân bị 'khoét' tối đa {max_carve * 100:.0f}% Boss chính; mỗi Phần Thân "
                f"{use_chance * 100:.0f}% cơ hội tự dùng Skill riêng mỗi lượt."
            )
            lines.append(f"- {detail}")
            _add_entity(["phan than boss", "body parts", "left arm right arm"], detail)

    mortenax_mod = _safe_import("core.mortenax")
    if mortenax_mod:
        transform_hp, karma_trigger, ego2_dmg = _getattrs(
            mortenax_mod, "TRANSFORM_MAX_HP", "KARMA_FREE_SKILL_TRIGGER", "EGO2_TOTAL_DAMAGE"
        )
        if transform_hp is not None:
            detail = (
                f"🔥 Mortenax Blade (id limited) — Sanity chạm -45 VÀ HP dưới 250 thì biến hình "
                f"'Blazing Flames', HP đổi thành {transform_hp}, chết lúc biến hình thì hồi về mức "
                f"HP cố định thấp thay vì tử trận thật. Tích đủ {karma_trigger} tầng Karma -> 1 "
                f"lượt Skill miễn phí. E.G.O 2 gây tổng {ego2_dmg} sát thương chia nhiều mục tiêu."
            )
            lines.append(f"- {detail}")
            _add_entity(["mortenax blade", "blazing flames", "karma mortenax"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 29) 🏰 HẠ TẦNG HỘI MẠO HIỂM GIẢ — core/guild_hall.py (5 khu vực = 5 Thread Discord
# tự sinh mỗi server) + core/guild_quests.py (Bảng Nhiệm Vụ) + core/guild_rank.py (9 Cấp
# Bậc) + core/hardcore_roles.py (đồng bộ role Đã Chết) + core/vitals_warning.py (cảnh
# báo thể trạng tổng hợp).
# =================================================================
def _build_guild_infra_facts() -> str:
    lines = ["=== HẠ TẦNG HỘI MẠO HIỂM GIẢ & SINH TỒN ==="]

    hall_mod = _safe_import("core.guild_hall")
    if hall_mod:
        detail = (
            "🏰 Hội Mạo Hiểm Giả gồm 5 khu vực, MỖI khu vực = 1 map riêng + 1 Thread Discord "
            "public RIÊNG cho TỪNG server, do CHÍNH BOT tự tạo (Admin chỉ chọn 1 kênh cha DUY "
            "NHẤT qua `/guildhall_setup`) — khác hẳn hệ kênh Đấu Ma Pháp chính do Admin tự tag "
            "tay. Thread con tự sinh khi có người bước vào khu vực đó lần đầu trong server."
        )
        lines.append(f"- {detail}")
        _add_entity(["hoi mao hiem gia thread", "guildhall setup"], detail)

    quests_mod = _safe_import("core.guild_quests")
    if quests_mod:
        consolation = getattr(quests_mod, "CONSOLATION_RATIO", None)
        if consolation is not None:
            detail = (
                "📜 Bảng Nhiệm Vụ — mỗi người tối đa 1 nhiệm vụ đang nhận cùng lúc, 3 loại "
                "'ready': theo thời gian thật trôi qua (wait), theo số lần giết đủ mốc (kill_count), "
                f"hoặc theo điều kiện khác. Huỷ nhiệm vụ loại 'wait' vẫn nhận "
                f"{consolation * 100:.0f}% phần thưởng tối thiểu làm an ủi thay vì mất trắng."
            )
            lines.append(f"- {detail}")
            _add_entity(["bang nhiem vu", "nhiem vu wait", "kill count"], detail)

    rank_mod = _safe_import("core.guild_rank")
    if rank_mod:
        q_dong, q_vang, floor_bk, floor_mi, floor_or = _getattrs(
            rank_mod, "QUEST_COUNT_FOR_DONG", "QUEST_COUNT_FOR_VANG",
            "BABEL_FLOOR_FOR_BACH_KIM", "BABEL_FLOOR_FOR_MITHRIL", "BABEL_FLOOR_FOR_ORICHALCUM",
        )
        if q_dong is not None:
            detail = (
                f"🎖️ Thẻ Mạo Hiểm Giả leo 9 Cấp — nộp đủ {q_dong} nhiệm vụ lên Đồng, "
                f"{q_vang} nhiệm vụ lên Vàng; từ Bạch Kim trở lên chuyển sang điều kiện dọn sạch "
                f"Tháp Zenith: Tầng {floor_bk} (Bạch Kim), {floor_mi} (Mithril), {floor_or} "
                "(Orichalcum, Cấp trần)."
            )
            lines.append(f"- {detail}")
            _add_entity(["the mao hiem gia", "cap bac mao hiem gia leo"], detail)

    hardcore_mod = _safe_import("core.hardcore_roles")
    if hardcore_mod:
        detail = (
            "💀 Role 'Đã Chết' tự đồng bộ theo Sinh Mệnh Tuần — vừa qua vòng lặp định kỳ 90s "
            "(bắt các trường hợp chết trong Dungeon/World Corrosion Battle không có sẵn "
            "member Discord tại chỗ) vừa được gọi NGAY khi Admin sửa HP trực tiếp, không phải "
            "đợi tới lượt loop kế tiếp."
        )
        lines.append(f"- {detail}")
        _add_entity(["role da chet", "dong bo hardcore role"], detail)

    vitals_mod = _safe_import("core.vitals_warning")
    if vitals_mod:
        detail = (
            "🚨 Cảnh Báo Thể Trạng tổng hợp — gộp Sinh Mệnh Tuần/Đói/Khát/Thương Tổn Đấu Ma "
            "Pháp/Bệnh Ma Thạch (mang thai) thành 1 trạng thái ưu tiên cao nhất, roll tần suất "
            "hiển thị và chọn ảnh cảnh báo xoay vòng riêng cho từng trạng thái — module CHỈ ĐỌC, "
            "không tự sửa bất kỳ chỉ số nào."
        )
        lines.append(f"- {detail}")
        _add_entity(["canh bao the trang", "vitals warning"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 30) 🧰 HỆ THỐNG PHỤ TRỢ — Bệnh Ma Thạch (core/cooking.py), Sở Hữu Trang Bị (core/
# equipment.py), Kho Đồ (core/inventory.py), Sổ Nhân Viên L Corp (core/lcorp_employees.py),
# Mini-game Dinh Thự Ma Nữ (core/maid_engine.py), Vị Trí Chiến Trường (core/
# field_position.py) + vẽ bản đồ (core/field_map_render.py), lưu/nạp state (core/
# storage.py), tiện ích embed (core/ui_helpers.py), diễn ảnh Gacha (core/gacha_reveal.py),
# hồ sơ Psyche War (core/psyche_war.py).
# =================================================================
def _build_misc_systems_facts() -> str:
    lines = ["=== HỆ THỐNG PHỤ TRỢ (Trang Bị/Kho Đồ/L Corp/Dinh Thự/Bản Đồ/Lưu Trữ) ==="]

    cooking_mod = _safe_import("core.cooking")
    if cooking_mod:
        detail = (
            "🍲 Bệnh Ma Thạch (mana_petrification/mana_calcification) — Nhiễm Ma Lực từ Nấu Ăn "
            "leo severity mild/moderate/severe, có thể dẫn tới mang thai; adapter nối với Cảnh "
            "Báo Thể Trạng (core/vitals_warning.py) để hiện cảnh báo sớm 'ủ bệnh'/'nguy kịch'."
        )
        lines.append(f"- {detail}")
        _add_entity(["benh ma thach", "nhiem ma luc", "u benh"], detail)

    equip_mod = _safe_import("core.equipment")
    if equip_mod:
        sell_ratio, mastery_cap, mastery_bonus = _getattrs(
            equip_mod, "SELL_BACK_RATIO", "MASTERY_LEVEL_CAP", "MASTERY_DAMAGE_BONUS_PER_LEVEL"
        )
        if sell_ratio is not None:
            detail = (
                f"🎒 Sở hữu Trang Bị thật (đã nhặt/mua) — bán lại chỉ được "
                f"{sell_ratio * 100:.0f}% giá mua (chặn vòng lặp mua-bán ăn chênh lệch). 6 slot: "
                "weapon/weapon_2/armor/accessory_1/accessory_2/shield. Thông Thạo Vũ Khí leo tới "
                f"Lv{mastery_cap}, mỗi Level +{mastery_bonus * 100:.0f}% sát thương."
            )
            lines.append(f"- {detail}")
            _add_entity(["so huu trang bi", "ban lai trang bi", "thong thao vu khi"], detail)

    inv_mod = _safe_import("core.inventory")
    if inv_mod:
        detail = (
            "🎒 Kho Đồ Cổ Vật lưu trực tiếp trên bot (dict user_id -> item_key -> số lượng), "
            "cùng pattern với ví Goll/Mảnh Vỡ; các prefix key riêng cho Thức Ăn/E.G.O Gift/"
            "Nguyên Liệu/Bình Thuốc để tránh trùng tên giữa các hệ thống."
        )
        lines.append(f"- {detail}")
        _add_entity(["kho do", "inventory co vat"], detail)

    lcorp_emp_mod = _safe_import("core.lcorp_employees")
    if lcorp_emp_mod:
        stat_min, stat_max, xp_hr = _getattrs(lcorp_emp_mod, "STAT_MIN", "STAT_MAX", "XP_GAIN_PER_HOUR")
        virtue_names = getattr(lcorp_emp_mod, "VIRTUE_DISPLAY_NAMES", None)
        if stat_min is not None:
            detail = (
                f"📔 Sổ Nhân Viên L Corp — 4 chỉ số Đức Hạnh RIÊNG mỗi người chơi từng làm việc "
                f"({stat_min:.0f}-{stat_max:.0f} mỗi chỉ số): " +
                ", ".join((virtue_names or {}).values()) +
                f". Tăng ~{xp_hr}/giờ làm ĐÚNG nhóm việc tương ứng, mỗi Đức Hạnh cho buff riêng "
                "(hao stability chậm hơn, nới trần Enke, sinh Enke nhanh hơn, tăng tỉ lệ "
                "/lcorp_suppress)."
            )
            lines.append(f"- {detail}")
            _add_entity(["so nhan vien l corp", "duc hanh l corp", "virtue"], detail)

    maid_mod = _safe_import("core.maid_engine")
    if maid_mod:
        room_types = getattr(maid_mod, "ROOM_TYPES", None)
        if room_types:
            detail = (
                "🏚️ Mini-game Dinh Thự Ma Nữ — sinh phòng ngẫu nhiên sau mỗi cửa từ ĐÚNG 9 loại "
                "phòng gốc game (đối chiếu MapInfos.json thật): " + ", ".join(room_types) +
                ". Hỗ trợ multiplayer (nhiều người cùng 1 `party`, giống cách DungeonRun quản lý "
                "nhóm)."
            )
            lines.append(f"- {detail}")
            _add_entity(["dinh thu ma nu", "maid engine", "phong dinh thu"], detail)

    field_mod = _safe_import("core.field_position")
    if field_mod:
        base_move, shallow_mult, dash_mult = _getattrs(
            field_mod, "BASE_MOVE_PER_TURN", "SHALLOW_SPEED_MULT", "DASH_SPEED_MULT"
        )
        if base_move is not None:
            detail = (
                f"🗺️ Vị Trí Chiến Trường — toạ độ 3D thật, {base_move} bước/lượt trên Đất Liền "
                f"không buff; Nước Nông chậm còn x{shallow_mult}, kỹ năng 'Phi Thân'/'Thuỷ Lưu "
                f"Tiễn' tăng tốc x{dash_mult}. Dùng chung cho cả Hội Mạo Hiểm Giả lẫn Babel Tower, "
                "vẽ ra ảnh PNG thật qua core/field_map_render.py."
            )
            lines.append(f"- {detail}")
            _add_entity(["vi tri chien truong", "field position", "phi than"], detail)

    render_mod = _safe_import("core.field_map_render")
    if render_mod:
        cell_size = getattr(render_mod, "CELL_SIZE", None)
        if cell_size is not None:
            detail = (
                f"🖼️ Vẽ Vị Trí Chiến Trường thành ẢNH PNG thật bằng Pillow (mỗi ô {cell_size}px), "
                "gắn kèm embed qua discord.File — tô màu riêng cho Đất Liền/Nước Nông/Nước Sâu, "
                "viền tím đánh dấu ô Cổng, viền tím đậm hơn cho vùng Hội Mạo Hiểm Giả, vòng tròn "
                "tầm đánh, và chấm màu riêng cho từng người chơi/quái/quái Boss trên bản đồ."
            )
            lines.append(f"- {detail}")
            _add_entity(["ve ban do", "field map render", "anh png ban do"], detail)

    storage_mod = _safe_import("core.storage")
    if storage_mod:
        detail = (
            "💾 Lưu & nạp TOÀN BỘ state người chơi đang giữ trong bộ nhớ bot (trang bị, ví Idea/"
            "Vé Quay, pity gacha, Mảnh Vỡ, bộ sưu tập, thưởng Dungeon theo tuần...) ra file JSON, "
            "ghi qua thread pool riêng để không chặn event loop Discord."
        )
        lines.append(f"- {detail}")
        _add_entity(["luu state", "save state json", "storage bot"], detail)

    ui_mod = _safe_import("core.ui_helpers")
    if ui_mod:
        detail = (
            "🎨 Tiện ích embed dùng chung mọi trận (PvP lẫn Dungeon) — thanh HP đổi màu theo %máu "
            "(khoẻ/bị thương/nguy kịch/gục ngã), dòng thoại nhập vai theo mức HP, badge emoji cho "
            "13 Trạng Thái Hiệu Ứng và các stack Poise/DSB/Entanglement riêng."
        )
        lines.append(f"- {detail}")
        _add_entity(["ui helpers", "thanh mau embed"], detail)

    gacha_reveal_mod = _safe_import("core.gacha_reveal")
    if gacha_reveal_mod:
        detail = (
            "🎰 Diễn kết quả Gacha thành ảnh FX — KHÔNG tự roll/đổi phần thưởng thật. Roll x10 "
            "bấm lần 1 luôn ra ảnh placeholder chung, bấm lần 2 mới hiện ảnh thật (10% chèn thêm "
            "khung hình 'biến đổi' gây hồi hộp). Trúng Gold luôn ưu tiên ảnh reveal riêng hoặc "
            "ảnh idle của đúng Identity đó, không dùng ảnh Gold chung trừ khi thiếu dữ liệu."
        )
        lines.append(f"- {detail}")
        _add_entity(["dien gacha", "gacha reveal", "anh fx gacha"], detail)

    psyche_mod = _safe_import("core.psyche_war")
    if psyche_mod:
        tick_hr = getattr(psyche_mod, "DISEASE_TICK_INTERVAL_HOURS", None)
        identities = getattr(psyche_mod, "PSYCHE_WAR_IDENTITIES", None)
        if identities:
            cfg = next(iter(identities.values()))
            detail = (
                f"🧠 Psyche War — hồ sơ 'giằng co' giữa Dịch Bệnh Ăn Mòn và Ký Sinh, kích hoạt "
                "khi equip id đủ điều kiện. Dịch Bệnh + Ký Sinh cộng dồn chạm "
                f"{cfg.get('collapse_threshold')} là Sụp Đổ; rút dao Mimicry tăng Ký Sinh nhưng "
                "đồng thời giảm bớt Dịch Bệnh (chủ ý không xoá sạch free); tick Dịch Bệnh thụ "
                f"động mỗi {tick_hr} giờ thật ngoài trận."
            )
            lines.append(f"- {detail}")
            _add_entity(["psyche war", "dich benh ky sinh", "sup do psyche war"], detail)

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 31) 🌑 THE BLACK SILENCE (ROLAND) — HỒI ỨC & 4 PHASE BOSS SAU TỬ VONG ANGELICA —
# data/black_silence_flashback.py (kịch bản Hồi Ức khi Angelica chết) + data/
# black_silence_bygone_phases.py (Roland tái-Ăn Mòn thành 4 Phase Boss "Image of the
# Bygone(s)" nối tiếp Hồi Ức).
# =================================================================
def _build_roland_black_silence_facts() -> str:
    lines = ["=== THE BLACK SILENCE (ROLAND) — Hồi Ức & Boss 4 Phase khi Angelica tử vong ==="]

    flashback_mod = _safe_import("data.black_silence_flashback")
    if flashback_mod:
        beat_delay, memory_delay = _getattrs(flashback_mod, "BEAT_DELAY_SECONDS", "MEMORY_DELAY_SECONDS")
        beats = getattr(flashback_mod, "ANGELICA_DEATH_FLASHBACK", None)
        if beat_delay is not None:
            detail = (
                f"🕯️ Khi Angelica tử vong thật (HP<=0) trong 1 trận có mặt \"the black silence\" "
                f"(Roland), bot tự gửi chuỗi Hồi Ức (flashback) theo nhịp thời gian thật: mỗi "
                f"'beat' (tin nhắn/embed ảnh) cách nhau {beat_delay}s, mỗi Hồi Ức cách Hồi Ức kế "
                f"tiếp {memory_delay}s" + (f", tổng {len(beats)} beat" if beats else "") +
                " — KHÔNG phải embed đơn lẻ, mà là 1 kịch bản kể chuyện nhiều nhịp."
            )
            lines.append(f"- {detail}")
            _add_entity(["hoi uc angelica", "black silence flashback", "roland hoi uc"], detail)

    phases_mod = _safe_import("data.black_silence_bygone_phases")
    if phases_mod:
        order, phases, execute_chance, execute_pct = _getattrs(
            phases_mod, "PHASE_ORDER", "PHASES", "EXECUTE_CHANCE", "EXECUTE_BOSS_MAXHP_PERCENT"
        )
        if order and phases:
            bits = []
            for key in order:
                info = phases.get(key, {})
                bits.append(f"{info.get('display_name', key)} ({info.get('max_hp', '?')} HP)")
            detail = (
                "⚔️ Ngay sau chuỗi Hồi Ức, Roland KHÔNG trở lại bình thường mà lập tức tái-Ăn Mòn "
                "thành 1 biến thể riêng rồi rơi qua 4 Phase Boss nối tiếp, mỗi Phase là 1 màn HP "
                "riêng, Skill CỘNG DỒN từ Phase trước (không mất): " + " -> ".join(bits) + f". Skill "
                f"'execute' có {execute_chance * 100:.0f}% cơ hội Chí Tử mỗi lần dùng — với Boss, "
                f"Chí Tử được quy đổi thành {execute_pct * 100:.0f}% Max HP thay vì đột tử thật."
            )
            lines.append(f"- {detail}")
            _add_entity(
                ["image of the bygones", "roland 4 phase", "pulsation", "aspiration",
                 "fervent beats", "chi tu execute"],
                detail,
            )

    return "\n".join(lines) if len(lines) > 1 else ""


# =================================================================
# 32) 🗺️ BẢN ĐỒ 10 KÊNH (Field Position) — data/channel_maps.py, build sẵn 10 instance
# ChannelMap (core/field_position.py) cho `!field_start`/`!move`, gồm 5 khu Hội Mạo
# Hiểm Giả (core/guild_hall.py) + danh sách Cổng bị chặn Giấy Thông Hành (core/
# map_gates.py) — bổ sung SỐ LIỆU CỤ THỂ cho 2 topic đã có ở nhóm 25/29.
# =================================================================
def _build_channel_maps_facts() -> str:
    mod = _safe_import("data.channel_maps")
    if not mod:
        return ""
    maps, area_keys, entry_key, gate_roles = _getattrs(
        mod, "CHANNEL_MAPS", "GUILD_HALL_AREA_KEYS", "GUILD_HALL_ENTRY_MAP_KEY", "MAP_GATE_REQUIRED_ROLES"
    )
    if not maps:
        return ""
    lines = ["=== BẢN ĐỒ 10 KÊNH (Field Position — !move/!field_start) ==="]

    names = []
    for key, cmap in maps.items():
        display = getattr(cmap, "display_name", key)
        names.append(display)
        _add_entity([key, display], f"{display} — 1 trong 10 bản đồ Field Position (khớp map_key '{key}').")
    detail = f"🗺️ 10 bản đồ hiện có: " + ", ".join(names) + "."
    lines.append(f"- {detail}")

    if area_keys:
        detail = (
            f"🏰 {len(area_keys)} khu vực trong đó thuộc riêng Hội Mạo Hiểm Giả (mỗi khu = 1 Thread "
            f"Discord tự sinh), điểm vào mặc định là '{entry_key}' (Đại Sảnh) khi ai đó bước vào lần "
            "đầu tiên."
        )
        lines.append(f"- {detail}")
        _add_entity(["5 khu vuc hoi mao hiem", "dai sanh hoi mao hiem"], detail)

    if gate_roles:
        bits = [f"{k} (cần: {', '.join(v)})" for k, v in gate_roles.items()]
        detail = (
            "🔒 Cổng bị chặn Giấy Thông Hành (chỉ áp dụng đúng tại Cổng dẫn THẲNG vào map đó, "
            "không ảnh hưởng đường đi giữa các map khác): " + "; ".join(bits) + ". Map không có "
            "mặt trong danh sách này thì ai cũng qua được tự do."
        )
        lines.append(f"- {detail}")
        _add_entity(["cong bi chan giay thong hanh", "vuc tham map", "lau dai hoang gia map"], detail)

    return "\n".join(lines)


# =================================================================
# 33) 🗡️ LOẠI SÁT THƯƠNG THEO TỪNG ID (Damage Kit) — data/damage_kit.py, ánh xạ id_key
# -> {skill_name: Slash/Pierce/Blunt} tra theo ĐÚNG dữ liệu game gốc (prydwen.gg) — bổ
# sung SỐ LIỆU CỤ THỂ cho nhóm 14 (co_che_chien_dau) đã tóm tắt khái niệm chung.
# =================================================================
def _build_damage_kit_facts() -> str:
    mod = _safe_import("data.damage_kit")
    if not mod:
        return ""
    (kit,) = _getattrs(mod, "DAMAGE_KIT")
    if not kit:
        return ""
    lines = ["=== LOẠI SÁT THƯƠNG THEO TỪNG ID (Damage Kit, đối chiếu prydwen.gg) ==="]
    verified = sum(1 for v in kit.values() if str(v.get("confidence", "")).startswith("verified"))
    detail = (
        f"🗡️ {len(kit)} id đã khai báo Loại Sát Thương riêng cho từng Skill ({verified} id "
        f"'verified' đối chiếu trực tiếp trang Skill thật) — id/Skill nào KHÔNG có mặt trong bảng "
        "này thì mặc định Slash (giá trị an toàn, KHÔNG có nghĩa chắc chắn là Slash). Đánh Thường "
        "của mỗi id dùng ĐÚNG Loại Sát Thương của Skill 1/Skill nhẹ nhất trong kit id đó (không đổi "
        "vũ khí giữa Đánh Thường và Skill)."
    )
    lines.append(f"- {detail}")
    for id_key, info in kit.items():
        atk_type = info.get("atk_damage_type")
        skills = info.get("skills") or {}
        if atk_type or skills:
            skill_bits = ", ".join(f"{name}: {dt}" for name, dt in skills.items())
            entity_detail = f"{id_key} — Đánh Thường: {atk_type or '?'}" + (f"; Skill: {skill_bits}" if skill_bits else "")
            _add_entity([id_key], entity_detail)
    return "\n".join(lines)


# =================================================================
# 34) 🏘️ NGÔI LÀNG VEN VÁCH ĐÁ (Ngoại Truyện Hội Mạo Hiểm Giả) — data/guild_npcs.py,
# database NPC + chuỗi Beat Chương Dạo Đầu Tháp Zenith, dùng bởi core/npc_ai.py/
# core/npc_engine.py để NPC "nhập vai" thật (tính cách, kiến thức, bí mật riêng).
# =================================================================
def _build_guild_npcs_facts() -> str:
    mod = _safe_import("data.guild_npcs")
    if not mod:
        return ""
    npcs, beats, final_flag = _getattrs(mod, "NPCS", "BEATS", "FINAL_FLAG")
    if not npcs:
        return ""
    lines = ["=== NGÔI LÀNG VEN VÁCH ĐÁ (NPC & Chương Dạo Đầu Tháp Zenith) ==="]

    npc_bits = []
    for key, info in npcs.items():
        label = f"{info.get('name', key)} ({info.get('title', '?')}, {info.get('place', '?')})"
        npc_bits.append(label)
        _add_entity(
            [key, info.get("name", key)],
            f"{label} — NPC nhập vai tại Ngôi Làng Ven Vách Đá, Hội Mạo Hiểm Giả.",
        )
    detail = f"🏘️ {len(npcs)} NPC nhập vai (chat AI thật, có tính cách/kiến thức/bí mật riêng theo thiện cảm): " + "; ".join(npc_bits) + "."
    lines.append(f"- {detail}")

    if beats:
        detail = (
            f"📖 Chương Dạo Đầu Tháp Zenith gồm {len(beats)} Beat cốt truyện nối tiếp (mỗi Beat yêu "
            "cầu hoàn thành Beat trước + đủ thiện cảm/số lượt trò chuyện tối thiểu với đúng NPC liên "
            f"quan), hoàn tất toàn bộ thì cắm cờ '{final_flag}'."
        )
        lines.append(f"- {detail}")
        _add_entity(["chuong dao dau thap zenith", "beat cot truyen"], detail)

    return "\n".join(lines)


# =================================================================
# 35) 🌿 MAID IN THE DARK — DỮ LIỆU CHI TIẾT (data/maid_assets.py) — bổ sung số liệu cơ
# chế Dây Leo/Bùa Cừu/Độ Khó cho core/maid_engine.py đã tóm ở nhóm 30.
# =================================================================
def _build_maid_assets_facts() -> str:
    mod = _safe_import("data.maid_assets")
    if not mod:
        return ""
    vine_max, charm_max, diff_labels, diff_mult, stray_chance = _getattrs(
        mod, "VINE_DURABILITY_MAX", "CHARM_DURABILITY_MAX", "DIFFICULTY_LABELS",
        "DIFFICULTY_FEAR_MULT", "STRAY_CHANCE",
    )
    if vine_max is None:
        return ""
    lines = ["=== MAID IN THE DARK — CHI TIẾT CƠ CHẾ (Dây Leo/Bùa Cừu/Độ Khó) ==="]
    diff_bits = [f"{diff_labels.get(k, k)} (x{v} Nỗi Sợ)" for k, v in (diff_mult or {}).items()]
    detail = (
        f"🌿 Dây Leo chặn lối cần đốt hết Diêm, độ bền tối đa {vine_max:.0f}. Bùa Cừu (vật phẩm nhặt "
        f"được) gánh thay Nỗi Sợ cho cả nhóm tới khi 'rách' ở độ bền {charm_max:.0f}. Độ Khó: " +
        ", ".join(diff_bits) + f". Đồng hành có {stray_chance * 100:.0f}% cơ hội mỗi lượt di chuyển "
        "bị 'lạc' tạm thời (rỉ Nỗi Sợ + tăng rủi ro bị quái phát hiện)."
    )
    lines.append(f"- {detail}")
    _add_entity(["day leo maid", "bua cuu", "do kho maid in the dark", "dong hanh lac"], detail)
    return "\n".join(lines)


# =================================================================
# 36) 🎁 QUYỀN HẠN HÀNH ĐỘNG NPC — core/npc_permissions.py (bảng phân quyền: NPC nào
# được tặng/bán/chữa/nhận-nộp nhiệm vụ THẬT qua chat, giới hạn bao nhiêu/lần, cooldown
# bao lâu) + core/npc_actions.py (engine THẬT SỰ kiểm tra lại + áp dụng, KHÔNG bao giờ
# tin thẳng AI). 2 module này KHÔNG có hằng số "số liệu game" kiểu 23 nhóm phía trên —
# đây là bảng CƠ CHẾ/QUYỀN HẠN, nên builder chỉ tóm tắt lại đúng ĐIỀU đó (dùng thẳng
# core/npc_permissions.py::describe_permissions_for_prompt() đã có sẵn, KHÔNG lặp lại
# logic định dạng riêng), thay vì để nhóm auto-scan cuối file dump thô ACTION_TYPES/
# DEFAULT_PERMISSIONS vô nghĩa (không có label/giải thích gì kèm theo).
# =================================================================
def _build_npc_action_permissions_facts() -> str:
    perm_mod = _safe_import("core.npc_permissions")
    # core/npc_actions.py CHỈ chứa handler/cooldown logic thuần (không có hằng số data
    # nào đáng trích) — vẫn gọi _safe_import ở đây để module này được ghi vào
    # _COVERED_MODULES, tránh nhóm auto-scan cuối file coi nó là "module mới chưa có
    # builder" (xem docstring core/npc_actions.py — đúng tinh thần "AI CHỈ đề xuất, nơi
    # này mới quyết định cuối cùng").
    _safe_import("core.npc_actions")
    if not perm_mod:
        return ""
    overrides, describe_fn = _getattrs(
        perm_mod, "NPC_PERMISSION_OVERRIDES", "describe_permissions_for_prompt"
    )
    if not overrides or not callable(describe_fn):
        return ""

    npc_mod = _safe_import("data.guild_npcs")
    npc_info = getattr(npc_mod, "NPCS", {}) if npc_mod else {}

    lines = ["=== QUYỀN HẠN HÀNH ĐỘNG NPC (tặng/bán/chữa/nhiệm vụ THẬT qua chat) ==="]
    any_npc = False
    for npc_key in overrides:
        text = describe_fn(npc_key)
        if not text:
            continue
        any_npc = True
        info = npc_info.get(npc_key, {})
        label = f"{info.get('name', npc_key)} ({info.get('title', npc_key)})"
        summary = " ".join(l.lstrip("- ").rstrip(".") + "." for l in text.split("\n") if l.strip())
        detail = f"👤 {label} có thể: {summary}"
        lines.append(f"- {detail}")
        _add_entity([npc_key, info.get("name", npc_key)], detail)

    if not any_npc:
        return ""

    detail = (
        "🔒 MỌI hành động NPC \"đề xuất\" qua chat (tặng Ví tiền/Goll/Mảnh Vỡ/vật phẩm, "
        "chữa Thương Tổn, nhận/nộp nhiệm vụ Hội, bán Nguyên Liệu/đồ...) đều bị hệ thống "
        "kiểm tra lại quyền hạn + cooldown + giới hạn tham số TRƯỚC KHI thật sự áp dụng — "
        "NPC không thể tự ý vượt quyền dù người chơi năn nỉ hay cố lừa qua câu chat "
        "(prompt injection). NPC nào không được liệt kê ở trên không có "
        "quyền hành động THẬT nào ngoài dẫn chuyện qua beat cốt truyện."
    )
    lines.append(f"- {detail}")
    _add_entity(
        ["quyen han npc", "npc tang qua", "npc ban do", "npc cho tien", "gioi han npc",
         "npc chua thuong ton", "npc nhan nhiem vu", "npc nop nhiem vu"],
        detail,
    )

    return "\n".join(lines)


# =================================================================
# 37) 🗣️ ĐIỀU KHIỂN NHÂN VẬT BẰNG CÂU CHỮ — core/prompt_control_ai.py (dịch câu người chơi
# thành tối đa MAX_STEPS bước đã validate) + cogs/prompt_control.py (Cog `/lenh`, `!lenh`,
# thực thi bằng cách GỌI LẠI lệnh gốc). Cog KHÔNG import ở đây (kéo theo `import discord`),
# nên số liệu chỉ lấy từ core/prompt_control_ai.py. core/prompt_control_api.py (hạ tầng
# Groq/Gemini) cố ý KHÔNG có builder — xem _AUTO_SCAN_EXCLUDE.
# =================================================================
def _build_prompt_control_facts() -> str:
    # Cả 2 module đều _safe_import NGAY ĐẦU hàm để _COVERED_MODULES ghi nhận (khỏi bị auto-scan
    # dump thô). core/prompt_control_api.py (hạ tầng Groq/Gemini) cố tình nằm ở _AUTO_SCAN_EXCLUDE.
    mod = _safe_import("core.prompt_control_ai")
    reg = _safe_import("core.prompt_command_registry")
    if not mod:
        return ""
    max_chars, max_steps, max_move, cooldown, step_types = _getattrs(
        mod, "MAX_PROMPT_CHARS", "MAX_STEPS", "MAX_MOVE_STEPS", "USER_COOLDOWN_SECONDS", "STEP_TYPES"
    )
    if max_steps is None:
        return ""
    lines = ["=== ĐIỀU KHIỂN NHÂN VẬT BẰNG CÂU CHỮ (`/lenh`, `!lenh`, `!lenh_auto`) ==="]

    types_txt = ", ".join(str(t) for t in (step_types or ())) or "?"
    cooldown_txt = f"{cooldown:g}s" if isinstance(cooldown, (int, float)) else "vài giây"
    detail = (
        f"🗣️ Gõ `/lenh <câu>` hoặc `!lenh <câu>` bằng tiếng Việt tự nhiên (VD 'chạy tới con gần "
        f"nhất rồi dùng Thuỷ Cầu', 'ăn 3 set đại gia', 'xem thương tổn') thay vì gõ từng lệnh. AI chỉ "
        f"DỊCH câu thành tối đa {max_steps} bước, mỗi bước thuộc 1 loại: {types_txt}. Câu bị cắt ở "
        f"{max_chars or '?'} ký tự; mỗi người phải chờ {cooldown_txt} giữa 2 câu lệnh; 1 bước "
        f"'move' đi tối đa {max_move or '?'} bước. Chiến đấu/di chuyển dùng được ở Tháp Zenith (đang "
        f"trong 1 trận Babel), Sân Tập (Ma Nộm/Bia Tập) và Đấu Ma Pháp PvP (mục tiêu = người được "
        f"@mention hoặc người cùng bản đồ Vị Trí). Việc đời sống (ăn uống, nấu, mặc đồ, xem thông "
        f"tin, chữa bệnh) dùng được ở kênh nào cũng được."
    )
    lines.append(f"- {detail}")
    _add_entity(["lenh", "lenh bang cau chu", "prompt control", "dieu khien bang prompt"], detail)

    detail2 = (
        "🔒 AI CHỈ ĐỀ XUẤT — mỗi bước được kiểm tra lại (skill phải là skill người chơi THẬT SỰ "
        "có, mục tiêu phải nằm trong danh sách quanh đó, hướng/số bước bị kẹp trần); bước bịa "
        "bị bỏ âm thầm. Việc thực thi GỌI LẠI đúng lệnh thật nên Mana, tầm đánh, Choáng/Đóng "
        "Băng, Mê Hoặc, Thể Lực, quyền hạn role... vẫn do lệnh gốc chặn như khi gõ tay — không có "
        "đường tắt vòng luật game. 1 bước bị lệnh gốc từ chối thì DỪNG, bỏ các bước còn lại. Nếu AI "
        "không khả dụng (chưa cấu hình key/hết quota/lỗi mạng) bot báo người chơi dùng lệnh thường."
    )
    lines.append(f"- {detail2}")
    _add_entity(["lenh bi tu choi", "ai khong kha dung lenh", "lenh dung lai"], detail2)

    # --- Danh mục lệnh (core/prompt_command_registry.py) ---
    cmds = getattr(reg, "COMMANDS", None) if reg else None
    if cmds:
        max_in, min_in, terminal, max_var, blocked, fast_max, fast_owned = _getattrs(
            reg, "MAX_COMMANDS_IN_PROMPT", "MIN_COMMANDS_IN_PROMPT", "TERMINAL_COMMANDS",
            "MAX_VARIADIC_ARGS", "AI_BLOCKED", "FAST_MAX_TOKENS", "NPC_OWNED",
        )
        by_kind: dict[str, int] = {}
        for c in cmds:
            by_kind[c.kind] = by_kind.get(c.kind, 0) + 1
        names = {c.name for c in cmds}
        examples = [n for n in ("vitri", "hunger_thirst", "injuries", "nhiem_ma_thach", "dung",
                                "che_bien", "treat_injury", "babel_enter") if n in names]
        ex_txt = ", ".join(f"`!{n}`" for n in examples)
        pick_txt = (f"mỗi câu AI chỉ được xem {min_in}-{max_in} lệnh khớp từ khoá nhất "
                    if max_in and min_in else "mỗi câu AI chỉ được xem các lệnh khớp từ khoá nhất ")
        detail3 = (
            f"📚 Bước 'command' cho AI gọi hộ {len(cmds)} lệnh có sẵn trong danh mục (VD {ex_txt}): "
            f"{by_kind.get('read', 0)} lệnh XEM (chạy ngay), {by_kind.get('act', 0)} lệnh hành động "
            f"(chạy ngay), {by_kind.get('confirm', 0)} lệnh cần XÁC NHẬN (bot hỏi lại bằng nút "
            f"Xác nhận/Huỷ trước khi chạy, không bấm là huỷ). Danh mục chọn theo từ khoá tiếng Việt "
            f"không dấu trong câu ({pick_txt}để tiết kiệm token); lệnh không có trong bot sẽ tự bị ẩn. "
            f"Lệnh có nhiều đối số (VD tag đồng đội) nhận tối đa {max_var or '?'} đối số."
        )
        lines.append(f"- {detail3}")
        _add_entity(["danh muc lenh", "lenh goi ho", "lenh xac nhan", "nut xac nhan"], detail3)

        blocked_txt = ", ".join(f"`!{n}`" for n in sorted(blocked or ())[:12])
        term_txt = ", ".join(f"`!{n}`" for n in sorted(terminal or ()))
        detail4 = (
            f"⛔ Lệnh KHÔNG gọi hộ qua bước 'command' (đã có bước riêng hoặc là lệnh meta/quản trị): "
            f"{blocked_txt or '?'}... Lệnh 'mở' như {term_txt or '?'} (vào Post Tháp) chạy xong thì "
            f"DỪNG chuỗi vì bối cảnh đổi — các bước sau phải gõ lại trong Post mới."
        )
        lines.append(f"- {detail4}")
        _add_entity(["lenh bi chan", "lenh khong goi ho duoc", "lenh mo thap"], detail4)

        owned_txt = "nhận/nộp nhiệm vụ, xem bảng nhiệm vụ, kho vật tư, tỉ giá Goll"
        detail5 = (
            f"🤖 `!lenh_auto on`/`off` — chế độ TỰ ĐỘNG cho từng người (mặc định TẮT): bật thì cứ chat "
            f"thường, câu nào giống mệnh lệnh (từ hành động, tên skill, ăn uống, mặc đồ, cụm lệnh như "
            f"'xem thương tổn'...) sẽ tự được dịch và chạy, câu chat bình thường bot im lặng. "
            f"🏛️ Ở kênh có NPC (Hội Mạo Hiểm Giả) chat thường là NÓI CHUYỆN với NPC; chỉ câu CHÍNH XÁC là "
            f"1 lệnh XEM (tối đa {fast_max or '?'} từ, VD 'vị trí', 'xem nhiễm ma lực') mới chạy thẳng lệnh "
            f"mà NPC không đáp. Việc khác trong kênh NPC (ăn uống, chữa bệnh...) gõ `!lenh <câu>`; "
            f"{owned_txt} thì cứ nói với NPC."
        )
        lines.append(f"- {detail5}")
        _add_entity(["lenh auto", "lenhauto", "che do tu dong", "chat thuong ra lenh",
                     "lenh trong kenh npc", "lenh trong hoi mao hiem"], detail5)

        detail6 = (
            "⚕️ Bác Sĩ/Y Tá ra lệnh 'chữa cho @bệnh_nhân' thì AI được đưa hồ sơ thương tổn THẬT của "
            "bệnh nhân (đang bị gì, mã thủ thuật đúng, ca nào CHỈ Bác Sĩ làm được, tiến độ liệu trình) để "
            "chọn đúng thủ thuật `treat_injury`; bệnh nhân phải được @mention. Bệnh nan y (Ma Thạch từ "
            "mức Vừa, Hoá Đá Ma Thạch) phòng khám bó tay — bot báo chứ không chữa. Không tự chữa cho "
            "chính mình."
        )
        lines.append(f"- {detail6}")
        _add_entity(["chua benh bang lenh", "bac si dung lenh", "lenh chua cho"], detail6)

    return "\n".join(lines)


# =================================================================
# 24) 🗡️ CON ĐƯỜNG KIẾM SĨ — Kiếm Đạo (luyện kiếm, thầy, giáo án, Thiên Phú, Kiểu Học)
# =================================================================
# Viết tay để thay bản dump thô của data.sword_path + data.sword_train_story. CỐ Ý KHÔNG đưa
# SCHOOL_IDEAL (hướng luyện lý tưởng — ẨN với người chơi, xem docstring data/sword_path.py) và
# KHÔNG đưa bias/hệ số chi tiết của thầy, để NPC không lỡ miệng tiết lộ đáp án.
def _implemented_stage_text(mod, stage_cnt) -> str:
    """'Cấp 1 → Cấp N đã mở, Cấp N+1–M chưa có dữ liệu' đọc từ SWORD_PATH_STAGES[*]['implemented']."""
    try:
        done = sorted(int(x["stage"]) for x in (getattr(mod, "SWORD_PATH_STAGES", None) or []) if x.get("implemented"))
    except Exception:  # noqa: BLE001
        done = []
    if not done:
        return "đang mở dần theo từng Cấp."
    top = max(done)
    tail = f" Cấp {top + 1}–{stage_cnt} chưa mở." if stage_cnt and top < stage_cnt else ""
    return f"Cấp 1 → Cấp {top} đã mở.{tail}"


def _build_sword_path_facts() -> str:
    mod = _safe_import("data.sword_path")
    if not mod:
        return ""
    story = _safe_import("data.sword_train_story")   # chỉ để đánh dấu đã có builder (khỏi dump thô).
    hunger = _safe_import("core.hunger")
    (classes, stage_cnt, xp_req, xp_base, mastery_per, cooldown_days, pillars, talents, styles,
     teachers, mode_fit, modes) = _getattrs(
        mod, "SWORD_PATH_CLASSES", "SWORD_PATH_STAGE_COUNT", "STAGE1_XP_REQUIRED",
        "STAGE1_BASE_XP_PER_SESSION", "STAGE1_MASTERY_EXP_PER_SESSION", "TRAIN_COOLDOWN_SERVER_DAYS",
        "PILLARS", "TALENTS", "LEARNER_STYLES", "TEACHERS", "MODE_FIT", "TEACHING_MODES")
    lines = ["=== CON ĐƯỜNG KIẾM SĨ (🗡️ Kiếm Đạo) ==="]

    stage1 = mod.get_stage(1) if hasattr(mod, "get_stage") else None
    if stage1 and stage1.get("name"):
        class_txt = ", ".join(sorted(classes)) if classes else "?"
        detail = (
            f"🗡️ Con Đường Kiếm Sĩ gồm {stage_cnt} Cấp; {_implemented_stage_text(mod, stage_cnt)} "
            f"Thượng Cấp cần hoàn tất Trung Cấp và thức tỉnh Ma Pháp Kiếm Kỹ, sau đó chọn Kiếm Thần Lưu, "
            f"Thủy Thần Lưu hoặc Bắc Thần Lưu; Siêu Cấp, Vương Cấp, Thánh Cấp, Thần Cấp và Bóng Tranh Danh có nhóm kiến thức riêng. "
            f"Áp dụng cho các trường phái vũ khí: {class_txt}. "
            f"Tốt nghiệp Cấp 1 cần {xp_req:g} điểm nhập môn (1 buổi luyện cơ bản ~{xp_base:g} điểm, còn nhân "
            f"tốc độ theo Thiên Phú và độ hợp giáo án). Mở trang từ /hon_thu -> 🗡️ Kiếm Đạo, hoặc dùng "
            f"/lenh kể lại buổi tập bằng câu chữ."
        )
        lines.append(f"- {detail}")
        _add_entity(["kiem dao", "con duong kiem si", "kiem thuat so cap", "hinh thai nhap mon"], detail)

    if pillars:
        pil = "; ".join(f"{v['name']} ({v['hint']})" for v in pillars.values())
        detail = (
            f"💪 4 trụ cột nhập môn: {pil}. Mỗi buổi luyện dồn công sức vào các trụ cột; tự luyện thì tự chọn 1 "
            f"trụ cột, có thầy/giáo án thì công sức rải theo trọng tâm giáo án. Mỗi trường phái có một HƯỚNG "
            f"LUYỆN ĐÚNG riêng nhưng nó ẨN — người chơi chỉ tự cảm nhận qua nhận xét/gợi ý mơ hồ sau buổi luyện, "
            f"NPC không được tiết lộ con số hay đáp án."
        )
        lines.append(f"- {detail}")
        _add_entity(["tru cot nhap mon", "huong luyen dung"], detail)

    if talents:
        parts = []
        for v in talents.values():
            w = v.get("weight")
            parts.append(f"{v['name']}" + (f" (~{w:g}%)" if w else ""))
        detail = (
            "🌟 Thiên Phú kiếm thuật được quay ngẫu nhiên MỘT LẦN rồi cố định: " + ", ".join(parts)
            + ". Thiên Phú càng cao thì luyện càng nhanh, nhưng chỉ phát huy hết khi lối luyện HỢP — "
            "tài năng đặt nhầm chỗ thì gần như vô dụng; Thiên Phú thấp vẫn lên đều nếu đi đúng đường."
        )
        lines.append(f"- {detail}")
        _add_entity(["thien phu kiem", "thien phu kiem thuat"], detail)

    if styles:
        style_txt = "; ".join(f"{v['name']} — {v['description']}" for v in styles.values())
        detail = f"🧠 Kiểu Học (cũng cố định từ đầu): {style_txt}"
        if mode_fit and modes:
            fit_bits = []
            for mkey, mlabel in modes.items():
                row = mode_fit.get(mkey) or {}
                if not row:
                    continue
                best = max(row, key=row.get)
                worst = min(row, key=row.get)
                bit = f"{mkey.replace('_', ' ')} ({mlabel}) hợp nhất với {styles.get(best, {}).get('name', best)}"
                if row[worst] < 0.3:
                    bit += f", còn với {styles.get(worst, {}).get('name', worst)} thì gần như mù tịt"
                fit_bits.append(bit)
            if fit_bits:
                detail += ". Cách truyền đạt: " + "; ".join(fit_bits) + "."
        lines.append(f"- {detail}")
        _add_entity(["kieu hoc", "kieu hoc ly tri", "kieu hoc truc giac", "cach truyen dat"], detail)

    detail = (
        "📈 Tốc độ luyện = Thiên Phú x độ hợp của giáo án. Độ hợp phụ thuộc: (1) lối luyện có đúng hướng "
        "trường phái không, (2) độ chín giáo án (một nửa từ số buổi đã luyện, một nửa từ trình độ Thông Thạo "
        "của người viết), (3) cách truyền đạt có hợp Kiểu Học của học trò không. Tự luyện thì độ chín ban đầu "
        "gần 0 nên rất chậm, càng cày càng khá."
    )
    lines.append(f"- {detail}")
    _add_entity(["do hop giao an", "do chin giao an", "toc do luyen kiem"], detail)

    if cooldown_days is not None:
        extra = ""
        if hunger is not None:
            hd = getattr(hunger, "TRAIN_HUNGER_DRAIN", None)
            td = getattr(hunger, "TRAIN_THIRST_DRAIN", None)
            if hd and td:
                extra = (f" Mỗi buổi luyện còn tốn Đói (~{min(hd.values()):g}-{max(hd.values()):g}) và Khát "
                         f"(~{min(td.values()):g}-{max(td.values()):g}); thực chiến tốn nhất, tự luyện/bài bản nhẹ hơn.")
        frame_txt = ""
        if story is not None and getattr(story, "FRAME_DELAY_SECONDS", None):
            frame_txt = (f" Mỗi buổi phát thành vài khung diễn biến (mở đầu, quá trình, giữa buổi, kết quả), "
                         f"cách nhau ~{story.FRAME_DELAY_SECONDS:g} giây.")
        detail = (
            f"⏱️ Luyện thường tối đa 1 buổi mỗi ngày thế giới. Admin có thể dùng !timeskip để mô phỏng nhiều ngày; "
            f"item Đồng Hồ Cát Tu Luyện (1 năm) có giá 100000 Đồng. Mỗi buổi cộng kèm ~{mastery_per} EXP Thông Thạo "
            f"vũ khí (cũng nhân theo tốc độ).{extra}{frame_txt}"
        )
        lines.append(f"- {detail}")
        _add_entity(["nghi giua buoi luyen", "buoi luyen kiem"], detail)

    src_cd = getattr(mod, "SOURCE_SWITCH_COOLDOWN_SECONDS", None)
    src_min = getattr(mod, "SOURCE_MIN_SESSIONS_BEFORE_SWITCH", None)
    adapt_n = getattr(mod, "ADAPT_SESSIONS", None)
    adapt_m = getattr(mod, "ADAPT_MULT", None)
    if src_cd and src_min:
        detail = (
            f"🤝 Ba nguồn học: tự luyện, thầy NPC, hoặc giáo án của người chơi đi trước. Lần chọn đầu tự do; "
            f"từ lần đổi thứ 2 phải cách lần chọn trước >= {src_cd / 3600:g} giờ VÀ đã luyện >= {src_min} buổi "
            f"dưới nguồn hiện tại. Đổi nguồn không mất điểm/log đã tích, nhưng {adapt_n} buổi đầu sau khi đổi "
            f"chỉ nhận {adapt_m:g} lần tốc độ (thời gian thích nghi)."
        )
        lines.append(f"- {detail}")
        _add_entity(["doi nguon hoc", "bai su kiem", "thoi gian thich nghi"], detail)

    if teachers:
        for tkey, t in teachers.items():
            cls = ", ".join(sorted(t.get("classes") or [])) or "?"
            tuition = t.get("tuition") or 0
            fee = "miễn phí" if not tuition else f"{tuition} Đồng (= {tuition / 100:g} Vàng) mỗi lần theo học"
            cond = f"Level >= {t.get('min_level', 1)}"
            if t.get("npc_key"):
                cond += f", thiện cảm với NPC {t['npc_key']} >= {t.get('min_affinity', 0)}"
            mode_label = (modes or {}).get(t.get("mode"), t.get("mode"))
            adaptive = "có uốn nắn theo học trò" if t.get("adaptive") else "không uốn nắn theo học trò"
            detail = (
                f"🧑‍🏫 {t['name']} — {t.get('description', '')} Dạy: {cls}. Giọng dạy: {mode_label}, {adaptive}. "
                f"Học phí: {fee}. Điều kiện nhận: {cond}. Học phí là tiền bị huỷ khỏi nền kinh tế."
            )
            lines.append(f"- {detail}")
            _add_entity([t["name"], tkey.replace("_", " ")], detail)

    compile_min = getattr(mod, "COMPILE_MIN_SESSIONS", None)
    max_students = getattr(mod, "MENTOR_MAX_STUDENTS", None)
    min_depth = getattr(mod, "MENTOR_MIN_DEPTH", None)
    tuition_base = getattr(mod, "MENTOR_TUITION_BASE", None)
    bonus = getattr(mod, "MENTOR_GRADUATION_BONUS_DONG", 0)
    adaptive_mastery = getattr(mod, "PLAYER_ADAPTIVE_MASTERY", None)
    if compile_min and max_students and min_depth is not None and tuition_base:
        detail = (
            f"📜 Người chơi đi trước có thể ĐÚC KẾT giáo án từ lịch sử luyện thật của mình (cần >= {compile_min} "
            f"buổi ở trường phái đó) rồi truyền lại; học trò phải được họ bấm Đồng ý. Giáo án phải chín >= "
            f"{min_depth * 100:g}% mới đủ tư cách dạy; mỗi người dạy tối đa {max_students} học trò đang học Cấp 1 "
            f"cùng trường phái. Học phí trả thẳng vào ví thầy = {tuition_base} Đồng x (0.5 + độ chín giáo án). "
            f"Thầy đạt Thông Thạo {adaptive_mastery} mới biết uốn theo học trò. Giáo án tốt hay dở đúng bằng "
            f"công sức và hướng đi thật của người viết."
            + (f" Học trò tốt nghiệp thì thầy nhận thưởng {bonus} Đồng." if bonus else "")
        )
        lines.append(f"- {detail}")
        _add_entity(["duc ket giao an", "giao an nguoi choi", "hoc tu nguoi di truoc"], detail)

    return "\n".join(lines)


# =================================================================
# 25-29) 🗡️ KIẾM ĐẠO CẤP 2-5 + CÔNG CỤ (giáo án gợi ý / bộ đếm tiến độ)
# =================================================================
# Viết tay để thay bản dump thô của data.sword_path_stage2/3/4/5 + core.sword_path/plan/tracker.
# QUY ƯỚC ẨN (giống _build_sword_path_facts): KHÔNG đưa SCHOOL_IDEAL*, bias/depth của thầy, mốc số của
# thanh bản năng MPKK, và KHÔNG tiết lộ ai có Thể Chất Bài Xích. Thanh Lĩnh Ngộ QTT / Lưu / Phản Đòn thì
# người chơi THẤY được qua bộ đếm tiến độ (core/sword_tracker.py) nên NPC được nói.
def _fmt_teachers(teachers: dict | None, modes: dict | None, extra_schools: bool = False,
                  school_names: dict | None = None) -> tuple[list[str], list[tuple[list[str], str]]]:
    """Trả (các dòng, [(tên entity, detail)]) cho 1 bảng thầy. Không lộ bias/depth."""
    lines, ents = [], []
    for tkey, t in (teachers or {}).items():
        cls = ", ".join(sorted(t.get("classes") or [])) or "?"
        tuition = t.get("tuition") or 0
        fee = "miễn phí" if not tuition else f"{tuition} Đồng (= {tuition / 100:g} Vàng)/lần"
        mode_label = (modes or {}).get(t.get("mode"), t.get("mode"))
        adaptive = "có uốn nắn theo học trò" if t.get("adaptive") else "không uốn nắn theo học trò"
        sch = ""
        if extra_schools and t.get("schools"):
            sch = " Lưu phái dạy: " + ", ".join((school_names or {}).get(s, s) for s in sorted(t["schools"])) + "."
        flags = []
        if t.get("awakened"):
            flags.append("đã thức tỉnh Ma Pháp Kiếm Kỹ")
        if t.get("qtt"):
            flags.append("đã thành thục Quang Tốc Trảm")
        flag_txt = f" ({'; '.join(flags)})" if flags else ""
        detail = (f"🧑‍🏫 {t['name']}{flag_txt} — {t.get('description', '')} Dạy: {cls}.{sch} "
                  f"Giọng dạy: {mode_label}, {adaptive}. Học phí: {fee}. Điều kiện: Level >= {t.get('min_level', 1)}.")
        lines.append(f"- {detail}")
        ents.append(([t["name"], tkey.replace("_", " ")], detail))
    return lines, ents


def _pillar_text(pillars: dict | None) -> str:
    return "; ".join(f"{v['name']} ({v['hint']})" for v in (pillars or {}).values())


def _build_sword_stage2_facts() -> str:
    mod = _safe_import("data.sword_path_stage2")
    sp = _safe_import("data.sword_path")
    if not mod:
        return ""
    modes = getattr(sp, "TEACHING_MODES", None) if sp else None
    xp_req = getattr(sp, "STAGE2_XP_REQUIRED", None) if sp else None
    xp_base = getattr(sp, "STAGE2_BASE_XP_PER_SESSION", None) if sp else None
    lines = ["=== KIẾM ĐẠO CẤP 2 — KIẾM THUẬT TRUNG CẤP (Hình Thái Thành Thục) ==="]

    xp_txt = (f" Cần {xp_req:g} điểm Cấp 2 (1 buổi cơ bản ~{xp_base:g} điểm, nhân Thiên Phú và độ hợp giáo án)."
              if xp_req and xp_base else "")
    quals = ", ".join(getattr(mod, "STAGE_QUALIFICATIONS", {}).get(2, ()))
    detail = (
        "🗡️ Trung Cấp là mốc 'xuất sư': đủ tư cách xin vào đội Kỵ Sĩ Hoàng Gia hoặc đi làm mạo hiểm giả tự do"
        f"{f' (cờ: {quals})' if quals else ''}.{xp_txt} Cấp độ tính RIÊNG từng trường phái vũ khí: có thể Trung Cấp "
        "Trường Kiếm nhưng vẫn Sơ Cấp Rapier. Lên Cấp 3 cần ĐỦ điểm VÀ đã thức tỉnh Ma Pháp Kiếm Kỹ — luyện đủ điểm "
        "mà chưa thức tỉnh thì kẹt ở 'đỉnh Trung Cấp' (vẫn luyện tiếp để tích Bản Năng và Thông Thạo)."
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem thuat trung cap", "trung cap kiem", "hinh thai thanh thuc", "dinh trung cap"], detail)

    pillars = getattr(mod, "PILLARS_S2", None)
    if pillars:
        detail = (f"💪 4 trụ cột Cấp 2: {_pillar_text(pillars)}. Mỗi trường phái có hướng luyện đúng riêng nhưng ẨN — "
                  "NPC không tiết lộ đáp án, chỉ gợi ý mơ hồ qua nhận xét sau buổi luyện.")
        lines.append(f"- {detail}")
        _add_entity(["tru cot trung cap", "tru cot cap 2", "lien hoan doc the"], detail)

    drain = getattr(mod, "MPKK_MANA_DRAIN_PCT", None)
    minpct = getattr(mod, "MPKK_MIN_MANA_TO_ACTIVATE_PCT", None)
    dmg = getattr(mod, "MPKK_DAMAGE_MULT", None)
    spd = getattr(mod, "MPKK_SPEED_MULT", None)
    if drain and minpct and dmg and spd:
        detail = (
            "🌀 Ma Pháp Kiếm Kỹ (MPKK) = bọc ma lực quanh cơ thể để cường hoá tốc độ và sức mạnh. Thức tỉnh là BẢN NĂNG "
            "VÔ THỨC, không có nút bấm: một thanh ẩn 'Bản Năng Ma Lực' tích dần qua các buổi luyện lâu dài, tới độ chín "
            "thì mỗi buổi có xác suất bừng tỉnh. Nghĩ nhiều thì cản, va chạm sống chết và trực giác thì kích; thiên tài "
            "tích nhanh hơn; thầy đã thức tỉnh giúp học trò tích nhanh hơn. LƯỢNG MANA KHÔNG GIÚP THỨC TỈNH — mana chỉ "
            f"quyết định duy trì MPKK được bao lâu. Sau thức tỉnh: sát thương gốc đòn kiếm x{dmg:g}, tốc độ x{spd:g}; "
            f"cần mana >= {minpct * 100:g}% trần mới kích hoạt, mỗi lượt duy trì tốn {drain * 100:g}% trần mana "
            "(mana lớn duy trì lâu hơn)."
        )
        lines.append(f"- {detail}")
        _add_entity(["ma phap kiem ky", "mpkk", "thuc tinh mpkk", "ban nang ma luc", "bao boc ma luc"], detail)

        detail = (
            "🎓 Thăng Cấp 3 cần đủ BA điều kiện (theo cẩm nang /guide): (1) luyện chín Trung Cấp, (2) đã thức tỉnh MPKK, "
            "(3) đã dùng MPKK trong ít nhất MỘT đòn thực chiến — đánh bất kỳ đòn nào bằng vũ khí thuộc trường phái đó "
            "khi mana >= 10% trần. Đủ rồi thì nút 🌀 Thăng Thượng Cấp trong 🗡️ Kiếm Đạo (/hon_thu) sáng lên để chọn lưu "
            "phái; trang Kiếm Đạo hiện danh sách điều kiện ✅/❌. MPKK áp dụng cho Đánh Thường và skill KIẾM KỸ (Ma Nộm, "
            "Tháp, đấu); skill PHÉP (có nguyên tố) không dùng MPKK khi cầm kiếm; mỗi đòn trừ mana đúng như trên, không đủ "
            "mana thì đòn vẫn đánh thường. Đánh Ma Nộm ở Sân Tập là cách an toàn nhất để dùng MPKK lần đầu. Dùng Item "
            "Timeskip khi chưa chọn lưu phái: bot dừng lại nhắc chọn lưu phái trước."
        )
        lines.append(f"- {detail}")
        _add_entity(["thang cap 3", "len thuong cap", "dieu kien len cap 3", "nut thang thuong cap", "dung mpkk thuc chien"], detail)

    traits = getattr(mod, "MANA_TRAITS", None)
    if traits:
        detail = ("🧬 Có một thể chất ma lực bẩm sinh HIẾM khiến cơ thể không cho ma lực bao bọc thân mình, khoá vĩnh viễn "
                  "việc thức tỉnh MPKK dù mana khổng lồ (người đó dừng ở Trung Cấp mãi mãi). Thể chất này ẨN, chỉ lộ ra "
                  "sau nhiều buổi luyện mà không có dấu hiệu nào. NPC TUYỆT ĐỐI không khẳng định một người chơi cụ thể "
                  "có hay không có thể chất này; chỉ nói chung là có tồn tại trường hợp hiếm như vậy.")
        lines.append(f"- {detail}")
        _add_entity(["the chat bai xich", "bai xich kiem ky", "khong the thuc tinh"], detail)

    t_lines, t_ents = _fmt_teachers(getattr(mod, "STAGE2_TEACHERS", None), modes)
    lines.extend(t_lines)
    for names, d in t_ents:
        _add_entity(names, d)
    return "\n".join(lines)


_SWORD_STAGE_NAMES = {1: "Sơ Cấp", 2: "Trung Cấp", 3: "Thượng Cấp", 4: "Siêu Cấp", 5: "Vương Cấp"}
_SWORD_EFFECT_TEXT = {
    "multi_hit": "nhiều nhát liên tiếp", "pierce_block": "xuyên thế thủ", "ignore_evade": "bỏ qua né",
    "blind_debuff": "gây mù", "stun_action": "làm choáng", "counter_stance": "vào Thế Phản",
    "execute_low_hp": "kết liễu mục tiêu máu thấp", "dot": "gây chảy máu/sát thương theo lượt",
}


def _skill_stage_groups(req_table: dict, mastery: list | None, top_done: int | None) -> str:
    """{1:1,2:1,3:2,...} -> 'skill 1–2 (Lv.3–6): Sơ Cấp · skill 3–6 (Lv.9–18): Trung Cấp · ...'."""
    groups: list[list] = []
    for idx in sorted(req_table):
        st = req_table[idx]
        if groups and groups[-1][2] == st and groups[-1][1] == idx - 1:
            groups[-1][1] = idx
        else:
            groups.append([idx, idx, st])
    out = []
    for a, b, st in groups:
        name = _SWORD_STAGE_NAMES.get(st, f"Cấp {st}")
        if top_done is not None and st > top_done:
            name += " (chưa mở — khoá với mọi người chơi)"
        rng = f"skill {a}" if a == b else f"skill {a}–{b}"
        if mastery and len(mastery) >= b:
            lv = f"Lv.{mastery[a - 1]}" if a == b else f"Lv.{mastery[a - 1]}–{mastery[b - 1]}"
            rng += f" ({lv})"
        out.append(f"{rng}: {name}")
    return " · ".join(out)


def _school_skill_text(cfg: dict, tier: int, labels, counter_note: bool = True) -> str:
    effs = []
    for e in cfg["effects"][tier]:
        t = _SWORD_EFFECT_TEXT.get(e.get("type"), e.get("type"))
        if e.get("type") == "multi_hit":
            t = f"{e.get('hit_count')} nhát liên tiếp"
        elif e.get("type") == "counter_stance" and counter_note:
            t = f"vào Thế Phản (phản {e.get('value', 0) * 100:g}% sát thương nhận)"
        elif e.get("type") == "execute_low_hp":
            t = f"kết liễu mục tiêu dưới {e.get('threshold', 0) * 100:g}% máu (+{e.get('bonus', 0) * 100:g}% sát thương)"
        elif e.get("type") == "dot":
            t = f"chảy máu {e.get('ticks')} lượt"
        elif e.get("type") == "blind_debuff":
            t = f"gây mù ({e.get('value', 0) * 100:g}%)"
        elif e.get("type") == "stun_action":
            t = f"choáng {e.get('turns')} lượt"
        effs.append(t)
    return f"{labels[tier]} '{cfg['names'][tier]}' (tốn {cfg['stamina'][tier]} Thể Lực; {', '.join(effs)})"


def _build_sword_stage3_facts(section: str = "main") -> str:
    mod = _safe_import("data.sword_path_stage3")
    sp = _safe_import("data.sword_path")
    if not mod:
        return ""
    modes = getattr(sp, "TEACHING_MODES", None) if sp else None
    xp_req = getattr(sp, "STAGE3_XP_REQUIRED", None) if sp else None
    xp_base = getattr(sp, "STAGE3_BASE_XP_PER_SESSION", None) if sp else None
    schools_meta = getattr(sp, "SWORD_SCHOOLS", None) or {}
    snames = {k: v.get("name", k) for k, v in schools_meta.items()}
    snames.setdefault("kiem_than", "Kiếm Thần Lưu")
    snames.setdefault("thuy_than", "Thủy Thần Lưu")
    snames.setdefault("bac_than", "Bắc Thần Lưu")
    lines = ["=== KIẾM ĐẠO CẤP 3 — KIẾM THUẬT THƯỢNG CẤP (Cường Hoá Thân Thể Nâng Cao, 3 Lưu Phái) ==="]
    skill_lines = ["=== KIẾM ĐẠO — KIẾM KỸ THEO CẤP (Thế Phản Thủy Thần, mở skill theo cấp, Tuyệt Kỹ Lưu Phái) ==="]

    xp_txt = f" Cần {xp_req:g} điểm Cấp 3 (1 buổi ~{xp_base:g} điểm gốc)." if xp_req and xp_base else ""
    detail = (
        "⚔️ Thượng Cấp: người đã thức tỉnh MPKK chọn một trong 3 lưu phái: Kiếm Thần Lưu, Thủy Thần Lưu, Bắc Thần Lưu."
        f"{xp_txt} Điểm lưu phái chỉ tính cho lưu phái đang theo. Cấp độ tính riêng từng trường phái vũ khí."
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem thuat thuong cap", "thuong cap kiem", "chon luu phai", "ba luu phai"], detail)

    pillars = getattr(mod, "PILLARS_S3", None)
    if pillars:
        detail = (f"💪 5 trụ cột Cấp 3: {_pillar_text(pillars)}. Hướng luyện đúng của mỗi lưu phái ẨN. "
                  "Trong lúc luyện Cấp 3, thanh Lĩnh Ngộ Quang Tốc Trảm cũng tích song song (xem nhóm Cấp 4).")
        lines.append(f"- {detail}")
        _add_entity(["tru cot thuong cap", "tru cot cap 3", "the luc ma kiem", "buoc tien"], detail)

    traits = getattr(mod, "SCHOOL_TRAITS", None) or {}
    desc = {
        "kiem_than": "'tấn công là phòng thủ tốt nhất' — nhanh và dồn uy lực một nhát",
        "thuy_than": "phòng thủ, chệch hướng, mượn lực — né tốt hơn và PHẢN ĐÒN mạnh hơn",
        "bac_than": "thực dụng, ứng biến, sống sót bằng mọi giá — tiết kiệm thể lực, đổi chiêu liền mạch",
    }
    label = {"damage_mult": "sát thương", "speed_mult": "tốc độ", "counter_mult": "phản đòn",
             "stamina_cost_mult": "tiêu hao thể lực", "combo_mult": "liên hoàn"}
    for sk, tr in traits.items():
        bits = ", ".join(f"{label.get(k, k)} {'+' if v > 0 else ''}{v * 100:g}%" for k, v in tr.items())
        detail = (f"🌟 {snames.get(sk, sk)} — {desc.get(sk, '')}. Cộng chiến đấu tối đa khi luyện đầy: {bits}. "
                  f"Lưu phái đã thành thục vẫn giữ một nửa thưởng.")
        if sk == "thuy_than":
            basic = getattr(mod, "SCHOOL_BASIC_COUNTER", None)
            if basic:
                detail += (" Thủy Thần còn tự gài thế phản nền khi dùng đòn/thế cơ bản bằng kiếm (không tốn thêm lượt "
                           f"hay thể lực); trần nhân phản đòn x{getattr(mod, 'COUNTER_MULT_MAX', '?')}, phản tối đa "
                           f"{getattr(mod, 'COUNTER_VALUE_MAX', 0) * 100:g}% sát thương nhận.")
        lines.append(f"- {detail}")
        _add_entity([snames.get(sk, sk), sk.replace("_", " ")], detail)

    max_sch = getattr(mod, "MAX_SCHOOLS", 3)
    detail = (f"📚 Học thêm lưu phái (kiểu Paul: Kiếm Thần + Thủy Thần + Bắc Thần): tối đa {max_sch} lưu phái, chỉ được học "
              "lưu phái mới khi đã luyện CHÍN lưu phái hiện tại. Bắt đầu lưu phái mới thì điểm và log về 0 (công sức cũ "
              "không mang sang), nhưng lưu phái cũ được giữ nên skill của nó vẫn dùng được.")
    lines.append(f"- {detail}")
    _add_entity(["hoc them luu phai", "luu phai thu hai", "luu phai da thanh thuc"], detail)

    detail = (
        "🌊 Thế Phản của Thủy Thần (theo cẩm nang /guide): cầm loại kiếm đã học Thủy Thần thì TỰ vào Thế Phản mỗi khi "
        "Đánh Thường (!atk), Thế Thủ (!thu), Né Tránh (!ne) hoặc dùng bất kỳ skill vũ khí kiếm (/kynang) — không tốn thêm "
        "lượt hay Thể Lực. Thế Thủ/Né Tránh phản mạnh hơn Đánh Thường; skill Tuyệt Kỹ (Lv.24) và Bí Truyền (Lv.30) phản "
        "mạnh nhất, kèm hiệu ứng mù/choáng. Sau khi bạn ra đòn, đòn GÂY SÁT THƯƠNG ĐẦU TIÊN nhắm vào bạn (từ người chơi "
        "hay quái Tháp) bị phản lại một phần sát thương bạn nhận; chỉ phản MỘT lần, đòn bị né/chặn hết hoặc khiên nuốt hết "
        "thì thế phản vẫn còn. PvP: trừ thẳng HP kẻ tấn công, không qua giáp/khiên. Tháp: bỏ qua DEF quái, tối đa 15% máu "
        "quái mỗi lần; đòn hạ bạn về 0 thì không phản được. Tính theo TỪNG LOẠI KIẾM đã học Thủy Thần; skill phép có "
        "nguyên tố không tính; Ma Nộm không đánh trả nên không kích phản."
    )
    skill_lines.append(f"- {detail}")
    _add_entity(["the phan", "the phan thuy than", "phan don tu dong"], detail)

    ws = _safe_import("data.weapon_skills")
    if ws is not None and getattr(ws, "SINGLE_SKILL_STAGE_REQ", None):
        mastery = list(getattr(ws, "MASTERY_LEVEL_REQS", None) or [])
        top_done = None
        try:
            top_done = max(int(x["stage"]) for x in (getattr(sp, "SWORD_PATH_STAGES", None) or []) if x.get("implemented"))
        except Exception:  # noqa: BLE001
            top_done = None
        names = {"tam_lien_tan": "Tam Liên Tàn", "tat_sat": "Tất Sát",
                 "khong_gian_tram_tan": "Không Gian Trảm Tàn", "nhuc_tram_cot_doan": "Nhục Trảm Cốt Đoạn"}
        tiers = getattr(ws, "SKILL_TIER_BY_INDEX", None) or {}
        tier_txt = ", ".join(f"skill {i} = {names.get(t, t)}" for i, t in sorted(tiers.items()))
        detail = (
            "⚔️ Điều kiện mở skill kiếm (đọc từ data/weapon_skills.py): mỗi skill cần Thông Thạo vũ khí đủ mốc VÀ Cấp "
            "Kiếm Thuật của đúng trường phái đó (chỉ áp cho 5 trường phái kiếm; lớp vũ khí khác không bị chặn). "
            f"Skill 1 tay — {_skill_stage_groups(ws.SINGLE_SKILL_STAGE_REQ, mastery, top_done)}. "
            f"Skill Song Kiếm (cầm 2 vũ khí cùng lớp, mốc Thông Thạo riêng) — {_skill_stage_groups(getattr(ws, 'DUAL_SKILL_STAGE_REQ', {}), list(getattr(ws, 'DUAL_MASTERY_LEVEL_REQS', None) or []), top_done)}. "
            f"Bậc nguy hiểm: {tier_txt}. Người đang ở cấp thấp hơn yêu cầu sẽ bị báo 'cấp kiếm thuật quá thấp'. "
            "Mục ⚔️ Kiếm Kỹ trong Kiếm Đạo liệt kê skill đã mở (✅) / còn khóa (🔒) và lý do. "
            "(Lưu ý: bảng này lấy theo data thật; trang /guide 'Kiếm Đạo' ghi dải skill 1 tay 8–10 = Thượng Cấp là bản cũ.)"
        )
        skill_lines.append(f"- {detail}")
        _add_entity(["dieu kien mo skill kiem", "mo khoa kiem ky", "skill song kiem", "cap kiem thuat qua thap"], detail)

    school_cfg = getattr(ws, "STAGE3_SKILL_SCHOOLS", None) if ws is not None else None
    if school_cfg:
        req = getattr(ws, "STAGE3_SKILL_MASTERY_REQS", (24, 30))
        labels = getattr(ws, "STAGE3_TIER_LABELS", ("Tuyệt Kỹ", "Bí Truyền"))
        rows = []
        for sk, cfg in school_cfg.items():
            rows.append(f"{snames.get(sk, sk)}: {_school_skill_text(cfg, 0, labels)}; {_school_skill_text(cfg, 1, labels)}")
        detail = (
            f"🏫 Tuyệt Kỹ Lưu Phái (mỗi trường phái kiếm x mỗi lưu phái có 2 skill, tổng 30): tầng 1 '{labels[0]}' cần "
            f"Thông Thạo Lv.{req[0]}, tầng 2 '{labels[1]}' cần Lv.{req[1]}; cả hai cần Kiếm Thuật Thượng Cấp VÀ ĐÚNG lưu "
            "phái đã chọn (sai lưu phái bị báo 'wrong_sword_school'). " + " | ".join(rows) + "."
        )
        skill_lines.append(f"- {detail}")
        _add_entity(["tuyet ky luu phai", "bi truyen luu phai", "skill luu phai"], detail)
        for sk, cfg in school_cfg.items():
            for tier in (0, 1):
                _add_entity([cfg["names"][tier]], f"🏫 {snames.get(sk, sk)} — {_school_skill_text(cfg, tier, labels)}. "
                            f"Cần Thượng Cấp + đúng lưu phái, Thông Thạo Lv.{req[tier]}. {cfg['flavor'][tier]}")


    t_lines, t_ents = _fmt_teachers(getattr(mod, "STAGE3_TEACHERS", None), modes, True, snames)
    lines.extend(t_lines)
    for names, d in t_ents:
        _add_entity(names, d)
    return "\n".join(skill_lines if section == "skills" else lines)


def _build_sword_skills_facts() -> str:
    """Topic riêng cho Kiếm Kỹ theo cấp (tách khỏi Cấp 3 để mỗi topic không vượt MAX_BUILD_CONTEXT_CHARS)."""
    return _build_sword_stage3_facts("skills")


def _build_sword_stage4_facts() -> str:
    mod = _safe_import("data.sword_path_stage4")
    sp = _safe_import("data.sword_path")
    if not mod:
        return ""
    modes = getattr(sp, "TEACHING_MODES", None) if sp else None
    xp_req = getattr(sp, "STAGE4_XP_REQUIRED", None) if sp else None
    titles = getattr(mod, "SCHOOL_TITLES", {}) or {}
    snames = getattr(mod, "SCHOOL_FULL_NAMES", {}) or {}
    lines = ["=== KIẾM ĐẠO CẤP 4 — KIẾM THUẬT SIÊU CẤP (Kiếm Siêu / Quang Tốc Trảm) ==="]

    title_txt = ", ".join(f"{snames.get(k, k)} -> {v}" for k, v in titles.items())
    quals = ", ".join(getattr(mod, "STAGE_QUALIFICATIONS", {}).get(4, ()))
    detail = (
        "⚡ Siêu Cấp KHÔNG chỉ là dùng được MPKK: phải LĨNH NGỘ và thi triển thành thục tuyệt kỹ tối thượng của lưu phái. "
        f"Danh hiệu: {title_txt}. Hồn Thư hiện '<Lưu phái> Kiếm Siêu' (vd Thủy Thần Lưu Kiếm Siêu), trội hơn danh hiệu "
        f"Chức Nghiệp khác. Đặc quyền: {quals or 'danh hiệu Kiếm Siêu'}."
        + (f" Cần {xp_req:g} điểm Cấp 4 để luyện chín." if xp_req else "")
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem thuat sieu cap", "sieu cap kiem", "kiem sieu", "thuy sieu", "bac sieu"], detail)

    req = getattr(mod, "SCHOOL_REQUIREMENTS", {}) or {}
    luu_req = getattr(mod, "LUU_PHAN_DON_REQUIRED", 100)
    zone = getattr(mod, "QTT_AWAKEN_ZONE_START", None)
    detail = (
        "🌟 Quang Tốc Trảm (QTT, 'Quang Chi Thái Đao') = dồn TOÀN BỘ MPKK vào một nhát chém thẳng với tốc độ ánh sáng, "
        "gần như không cản được bằng phòng thủ thông thường, có thể chém đôi cả đối thủ lẫn vũ khí. QTT thức tỉnh y như "
        "MPKK: không có nút bấm, thanh 'Lĩnh Ngộ Quang Tốc' tích dần từ lúc luyện Cấp 3"
        + (f", vào vùng chín muồi (từ ~{zone:g}%) mỗi buổi có xác suất bừng tỉnh, đầy 100% thì chắc chắn" if zone else "")
        + ". Người chơi xem được thanh này và số buổi còn lại ước tính qua bộ đếm tiến độ Kiếm Đạo. Trụ cột Khát Vọng "
        "Đỉnh Cao (điên cuồng, dục vọng muốn vượt lên) kích Lĩnh Ngộ mạnh nhất, tiếp theo là Vô Niệm; thầy đã thành thục "
        "QTT và kiểu thực chiến/bản năng giúp tích nhanh, giáo án bài bản thì cản. Thiên tài đi nhanh hơn."
    )
    lines.append(f"- {detail}")
    _add_entity(["quang toc tram", "qtt", "quang chi thai dao", "linh ngo quang toc", "linh ngo qtt"], detail)

    need_bits = []
    for sk, r in req.items():
        extra = []
        if r.get("qtt"):
            extra.append("QTT thức tỉnh")
        if r.get("luu_phan_don"):
            extra.append(f"'Lưu' và 'Phản Đòn' đều đạt {luu_req:g}/100")
        need_bits.append(f"{snames.get(sk, sk)}: " + " + ".join(extra))
    detail = (
        "🎓 Điều kiện lên Siêu Cấp (đường Lĩnh Ngộ): đang Cấp 3 + luyện CHÍN lưu phái hiện tại + đủ điều kiện riêng — "
        + "; ".join(need_bits) + ". Thủy Thần: 'Lưu' = đọc dòng chảy ma lực/đấu khí địch để bẻ hướng đòn, 'Phản Đòn' = "
        "mượn lực địch bẻ ngược; hai thanh tích song song khi luyện lưu phái, chiều theo trụ cột Tuyệt Kỹ Lưu Phái. "
        "Đủ điểm mà thiếu điều kiện riêng = kẹt ở 'đỉnh Thượng Cấp'."
    )
    lines.append(f"- {detail}")
    _add_entity(["dieu kien len sieu cap", "luu va phan don", "phan don thuy than", "dinh thuong cap"], detail)

    wins = getattr(mod, "SUPER_DUEL_WINS_REQUIRED", 2)
    detail = (
        f"⚔️ Đường ĐẶC CÁCH (kiểu Eris): người Thượng Cấp đã thức tỉnh MPKK đánh thắng KO {wins} người KHÁC NHAU đã là "
        "Siêu Cấp + thành thục QTT trong đấu tay đôi PvP thật (đầu hàng, dummy, quái không tính; tài khoản phụ bị chống "
        "farm) thì đủ điều kiện, nhưng phải có người đang ở cấp kiếm thuật cao nhất hiện có DUYỆT mới được phong. Kẻ "
        "được phong kiểu này có danh hiệu nhưng CHƯA dùng được QTT — vẫn luyện tiếp để thức tỉnh sau."
    )
    lines.append(f"- {detail}")
    _add_entity(["dac cach sieu cap", "duong dac cach", "eris dac cach", "thang nguoi qtt"], detail)

    mv = getattr(mod, "QTT_MOVE_SPEED_MULT", None)
    dm = getattr(mod, "QTT_DAMAGE_MULT", None)
    pierce = getattr(mod, "QTT_BLOCK_PIERCE", None)
    drain = getattr(mod, "QTT_MANA_DRAIN_PCT", None)
    minp = getattr(mod, "QTT_MIN_MANA_PCT", None)
    if None not in (mv, dm, pierce, drain, minp):
        detail = (
            f"💥 Hiệu ứng QTT sau thức tỉnh (chỉ khi Siêu Cấp + đã thức tỉnh, áp theo trường phái đang cầm): bỏ qua "
            f"khoảng cách (Đánh Thường kể cả tụ lực, Skill Vũ Khí kiếm; ở PvP, Tháp Zenith, Ma Nộm); sát thương gốc "
            f"x{dm:g} chồng lên MPKK; Đánh Thường tụ lực x{getattr(mod, 'QTT_BASIC_ATTACK_CHARGED_MULT', 1):g}; bỏ qua "
            f"{pierce * 100:g}% hiệu quả Block/Evade thường; ngân sách bước di chuyển x{mv:g} (không nhân khi qua Nước "
            f"Sâu). Cần mana >= {minp * 100:g}% trần, mỗi nhát tốn {drain * 100:g}% trần mana (nặng hơn MPKK)."
        )
        lines.append(f"- {detail}")
        _add_entity(["hieu ung quang toc tram", "qtt bo qua khoang cach", "qtt tieu hao mana"], detail)

    pillars = getattr(mod, "PILLARS_S4", None)
    if pillars:
        detail = f"💪 5 trụ cột Cấp 4: {_pillar_text(pillars)}. Hướng luyện đúng của từng lưu phái ẨN."
        lines.append(f"- {detail}")
        _add_entity(["tru cot sieu cap", "tru cot cap 4", "toc do gioi han", "khat vong dinh cao", "tu luc mot nhat"], detail)

    tiers = getattr(mod, "SKILL_TIER_REQUIRED_STAGE", None)
    if tiers:
        names = {"tam_lien_tan": "Tam Liên Tàn", "tat_sat": "Tất Sát",
                 "khong_gian_tram_tan": "Không Gian Trảm Tàn", "nhuc_tram_cot_doan": "Nhục Trảm Cốt Đoạn"}
        detail = ("🗡️ Bậc skill kiếm mở theo cấp kiếm thuật: "
                  + " -> ".join(f"{names.get(k, k)} (Cấp {v})" for k, v in tiers.items())
                  + ". Mọi trường phái kiếm đều có skill cùng bậc; chưa đủ cấp thì bị báo 'cấp kiếm thuật quá thấp'.")
        lines.append(f"- {detail}")
        _add_entity(["bac skill kiem", "tam lien tan", "tat sat kiem", "khong gian tram tan", "nhuc tram cot doan"], detail)

    t_lines, t_ents = _fmt_teachers(getattr(mod, "STAGE4_TEACHERS", None), modes, True, snames)
    lines.extend(t_lines)
    for names, d in t_ents:
        _add_entity(names, d)
    return "\n".join(lines)


def _build_sword_stage5_facts() -> str:
    mod = _safe_import("data.sword_path_stage5")
    sp = _safe_import("data.sword_path")
    if not mod:
        return ""
    xp_req = getattr(sp, "STAGE5_XP_REQUIRED", None) if sp else None
    titles = getattr(mod, "SCHOOL_TITLES_S5", {}) or {}
    lines = ["=== KIẾM ĐẠO CẤP 5 — KIẾM THUẬT VƯƠNG CẤP (Kiếm Vương / Tranh Danh) ==="]

    detail = (
        "👑 Vương Cấp là điểm dừng chân cuối cùng của người phàm xuất chúng, áp dụng mọi trường phái kiếm, tính riêng "
        f"từng trường phái. Danh hiệu: {', '.join(titles.values()) or 'Kiếm Vương'} (Hồn Thư hiện '<Lưu phái> Kiếm "
        "Vương', trội hơn Kiếm Siêu)."
        + (f" Cần {xp_req:g} điểm Cấp 5 để luyện chín." if xp_req else "")
        + " HẾT BÀI ĐỂ DẠY: không có thầy NPC, không có sư đồ người chơi, ở Cấp 5 luôn là tự luyện. Lên Thánh không còn "
          "là chuyện luyện đủ điểm."
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem thuat vuong cap", "vuong cap kiem", "kiem vuong", "thuy vuong", "bac vuong"], detail)

    req = getattr(mod, "PHA_KHUON_REQUIRED", None)
    mx = getattr(mod, "PHA_KHUON_MAX", 100)
    if req:
        detail = (
            f"🔓 Phá Khuôn (thanh ẩn, tích từ Cấp 4, cần >= {req:g}/{mx:g} mới đủ tư cách Tranh Danh): Vương Cấp đòi hỏi "
            "phá lối mòn, ứng biến, không đánh dập khuôn. NGƯỢC với các cấp trước, luyện đúng giáo án chuẩn thì tích "
            "CHẬM NHẤT, lệch khỏi lối chuẩn mới tích nhanh; giáo án bài bản của thầy cũng bị coi là 'khuôn', tự luyện "
            "và bản năng thì nhanh hơn. Ứng Biến Vô Khuôn là trụ cột gần nhất với Phá Khuôn. (NPC không tiết lộ hướng "
            "luyện chuẩn cụ thể.)"
        )
        lines.append(f"- {detail}")
        _add_entity(["pha khuon", "pha vo khuon", "luyen dung giao an cham nhat"], detail)

    wins = getattr(mod, "TITLE_MATCH_WINS_REQUIRED", 1)
    cd = getattr(mod, "TITLE_MATCH_LOSS_COOLDOWN_WORLD_DAYS", None)
    detail = (
        "⚔️ Tranh Danh: lên Vương KHÔNG bằng điểm mà bằng ĐẤU TAY ĐÔI định danh. Ứng viên = Siêu Cấp đã luyện chín, đã "
        "thức tỉnh QTT và đủ Phá Khuôn. Ứng viên đấu ứng viên khác HOẶC đấu một Kiếm Vương đương nhiệm; chỉ tính KO thật "
        f"(đầu hàng không tính). 'Kẻ chiến thắng có tất cả': thắng {wins} trận là được phong NGAY, không cần ai duyệt; "
        "thua thì không được gì"
        + (f" và phải chờ {cd:g} ngày thế giới mới thách đấu lại" if cd else "")
        + ". Vương đương nhiệm thua thì KHÔNG mất danh hiệu."
    )
    lines.append(f"- {detail}")
    _add_entity(["tranh danh", "tranh danh kiem vuong", "tran dau dinh danh", "thach dau kiem vuong"], detail)

    dstart = getattr(mod, "DA_TINH_START_DEFAULT", None)
    detail = (
        "🐺 Dã Tính (thanh ẩn, đặt lúc lên Vương"
        + (f", mặc định ~{dstart:g}/100, cao hơn nếu Cấp 4 luyện nhiều Khát Vọng" if dstart else "")
        + "): kẻ quá ngoan ngoãn mất nanh vuốt, hoang dại và dục vọng nên kẹt mãi ở Vương. Tích bằng Dã Tính/Sinh Tử "
          "Chiến, đánh thực chiến, và thắng đấu tay đôi (thắng người ngang cấp được nhiều nhất, thua cũng cộng một ít); "
          "luyện thuần hiền hoà thì TỤT dần và có dấu hiệu suy giảm."
    )
    lines.append(f"- {detail}")
    _add_entity(["da tinh", "da tinh kiem vuong", "sinh tu chien", "nanh vuot"], detail)

    borrow = getattr(mod, "HOP_LUU_BORROW_MAX_SHARE", None)
    detail = (
        "🌀 Hợp Lưu (thanh, 0-100): đo mức nhập tinh hoa các lưu phái KHÁC vào kiếm của mình. Ngay ở Cấp 5 nó cho mượn "
        "một phần đặc trưng chiến đấu của các lưu phái CHƯA học"
        + (f" (tối đa {borrow * 100:g}% theo mức Hợp Lưu)" if borrow else "")
        + f", cộng nền Vương Cấp sát thương +{getattr(mod, 'KING_BASE_TRAITS', {}).get('damage_mult', 0) * 100:g}% và "
          f"tốc độ +{getattr(mod, 'KING_BASE_TRAITS', {}).get('speed_mult', 0) * 100:g}%. Thánh Cấp cần áp dụng mọi "
          "loại chiến đấu, mọi lưu phái (giống Bắc Thần Lưu)."
    )
    lines.append(f"- {detail}")
    _add_entity(["hop luu", "hop luu kiem vuong", "muon dac trung luu phai"], detail)

    smin_d = getattr(mod, "SAINT_MIN_DA_TINH", None)
    smin_h = getattr(mod, "SAINT_MIN_HOP_LUU", None)
    smin_t = getattr(mod, "SAINT_MIN_TALENT_MULT", None)
    if smin_d and smin_h:
        detail = (
            f"✨ Hướng tới Thánh Cấp (Cấp 6, đã mở — xem nhóm Kiếm Đạo Cấp 6): yêu cầu Thử Thánh — Dã Tính >= {smin_d:g}, "
            f"Hợp Lưu >= {smin_h:g}"
            + (f", Thiên Phú từ Thiên Tài trở lên (hệ số >= {smin_t:g})" if smin_t else "")
            + ", và thắng trong đấu tay đôi một Vương Cấp đã biết đủ mọi lưu phái. Sau Thánh còn Cấp 7 (Thần) là ngai vàng, không phải mốc luyện."
        )
        lines.append(f"- {detail}")
        _add_entity(["thanh cap kiem", "kiem thanh", "len thanh cap"], detail)

    pillars = getattr(mod, "PILLARS_S5", None)
    if pillars:
        detail = f"💪 5 trụ cột Cấp 5: {_pillar_text(pillars)}. Hướng luyện đúng của từng lưu phái ẨN."
        lines.append(f"- {detail}")
        _add_entity(["tru cot vuong cap", "tru cot cap 5", "ung bien vo khuon", "tuyet ky vuong gia"], detail)
    return "\n".join(lines)


def _build_sword_tools_facts() -> str:
    plan = _safe_import("core.sword_plan")
    tracker = _safe_import("core.sword_tracker")
    core = _safe_import("core.sword_path")
    s4 = _safe_import("data.sword_path_stage4")
    if not (plan or tracker or core):
        return ""
    lines = ["=== CÔNG CỤ KIẾM ĐẠO (bộ đếm tiến độ, giáo án gợi ý, luồng một buổi luyện) ==="]

    if tracker:
        detail = (
            "📊 Bộ đếm tiến độ lên Siêu Cấp (Kiếm Đạo): với trường phái Cấp 3 hiện ra % và số buổi còn lại ước tính của "
            "từng điều kiện — Điểm Cấp 3, Lĩnh Ngộ QTT (kèm số buổi sớm nhất có thể bừng tỉnh), và với Thủy Thần thêm "
            "Lưu + Phản Đòn — rồi chỉ ra thanh CHẬM NHẤT (các thanh tích song song nên thanh chậm nhất quyết định). Ước "
            "tính theo tốc độ HIỆN TẠI (Thiên Phú, kiểu học, phân bổ công sức, thầy), nên đổi cách luyện thì số buổi đổi. "
            "Thanh QTT đã thức tỉnh thì không còn bị tính là nút thắt."
        )
        lines.append(f"- {detail}")
        _add_entity(["bo dem tien do", "tien do len sieu cap", "con bao nhieu buoi", "thanh cham nhat"], detail)

    if plan:
        detail = (
            "🧭 Giáo án tự luyện gợi ý: với một lưu phái Cấp 3 và Thiên Phú, hệ thống tìm cách chia công sức giữa các "
            "trụ cột sao cho điều kiện chậm nhất xong sớm nhất, rồi so với cách chia đều. UI tự luyện chỉ cho chọn 1 trụ "
            "cột mỗi buổi nên giáo án được thực hiện bằng cách xoay vòng, mỗi buổi dồn vào trụ cột đang thiếu nhất so với "
            "tỉ lệ mục tiêu trên tổng công sức đã tích. Đây chỉ là gợi ý ước tính, không đảm bảo con số; NPC không tự "
            "bịa tỉ lệ phần trăm cụ thể mà hướng người chơi dùng chức năng gợi ý giáo án trong Kiếm Đạo."
        )
        lines.append(f"- {detail}")
        _add_entity(["giao an goi y", "giao an tu luyen nhanh nhat", "xoay vong tru cot", "chia deu cong suc"], detail)

    if core:
        detail = (
            "🔁 Luồng một buổi luyện: cộng điểm theo Thiên Phú x độ hợp giáo án; cộng công sức vào log của đúng cấp; tích "
            "thanh ẩn của cấp đó (Cấp 2: Bản Năng MPKK; Cấp 3: Lĩnh Ngộ QTT và với Thủy Thần là Lưu/Phản Đòn; Cấp 4: Phá "
            "Khuôn; Cấp 5: Hợp Lưu, Phá Khuôn và Dã Tính biến động); phát dấu hiệu mơ hồ khi vượt mốc (mỗi mốc một lần, "
            "không hiện số); roll thức tỉnh nếu đủ độ chín; rồi kiểm tra điều kiện lên cấp. Lên cấp thì điểm về 0, log cũ "
            "được giữ. Mỗi cấp có log và trụ cột riêng nên công sức cấp trước không lẫn sang cấp sau."
        )
        lines.append(f"- {detail}")
        _add_entity(["luong buoi luyen", "len cap kiem thuat", "dau hieu mo ho"], detail)
    return "\n".join(lines)


# =================================================================
# 30-33) 🗡️ KIẾM ĐẠO CẤP 6-7 (Thánh Cấp / Bí Kỹ / Thần Cấp) + 🪞 BÓNG (core.shadow_duel)
# =================================================================
# Viết tay để thay bản dump thô của data.sword_path_stage6/7 + core.shadow_duel.
# QUY ƯỚC ẨN (giống Cấp 2-5): KHÔNG đưa SCHOOL_IDEALS_S6 (hướng luyện đúng của từng trụ cột), KHÔNG đưa mốc số của
# dấu hiệu lĩnh ngộ bí kỹ (ART_SIGNS), KHÔNG đưa hệ số XP / tốc độ lĩnh ngộ gốc, và KHÔNG liệt kê các từ khoá danh hiệu
# loại "found" (người chơi phải tự lục). Điều kiện lên Thánh / ngồi ghế thì NPC được nói (người chơi thấy qua gợi ý).
_TRAIT_LABELS = {"damage_mult": "sát thương", "speed_mult": "tốc độ", "counter_mult": "phản đòn",
                 "stamina_cost_mult": "tiêu hao Thể Lực", "combo_mult": "liên hoàn"}


def _traits_text(traits: dict | None) -> str:
    """{'damage_mult': 0.06, 'stamina_cost_mult': -0.1} -> 'sát thương +6%, tiêu hao Thể Lực -10%'."""
    parts = []
    for k, v in (traits or {}).items():
        parts.append(f"{_TRAIT_LABELS.get(k, k)} {'+' if v >= 0 else '-'}{abs(v) * 100:g}%")
    return ", ".join(parts)


_STAT_NAMES = {"da_tinh": "Dã Tính", "hop_luu": "Hợp Lưu"}


def _school_label(sp, key: str) -> str:
    try:
        return sp.SWORD_SCHOOLS[key]["name"]
    except Exception:  # noqa: BLE001
        return key


def _build_sword_stage6_facts() -> str:
    s6 = _safe_import("data.sword_path_stage6")
    sp = _safe_import("data.sword_path")
    s5 = _safe_import("data.sword_path_stage5")
    if not s6:
        return ""
    titles = getattr(s6, "SCHOOL_TITLES_S6", {}) or {}
    seats = getattr(s6, "SAINT_SEATS_PER_SCHOOL", None)
    xp_req = getattr(s6, "STAGE6_XP_REQUIRED", None)
    lines = ["=== KIẾM ĐẠO CẤP 6 — KIẾM THUẬT THÁNH CẤP (Kiếm Thánh / Thử Thánh / Danh Hiệu) ==="]

    detail = (
        "🌟 Thánh Cấp là hàng quái vật chạm ngưỡng thần, SIÊU HIẾM"
        + (f": mỗi lưu phái chỉ có tối đa {seats} Thánh trên server" if seats else "")
        + f". Danh hiệu Hồn Thư: '<Lưu phái> Kiếm Thánh' ({', '.join(titles.values()) or 'Kiếm Thánh'}), trội hơn Siêu/Vương. "
        "KHÔNG còn giáo trình: không thầy NPC, không sư đồ, không giáo án nào đưa nổi bạn lên Thánh — Cấp 5 và Cấp 6 luôn là "
        "TỰ LUYỆN, nhưng mỗi buổi tự luyện của một Kiếm Vương cho rất nhiều điểm."
        + (f" Cần {xp_req:g} điểm Cấp 6 để luyện chín." if xp_req else "")
        + " Mỗi lưu phái lên Thánh một kiểu khác nhau (trụ cột + Bí Kỹ Tối Thượng riêng)."
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem thuat thanh cap", "thanh cap kiem", "kiem thanh", "thuy thanh", "bac thanh", "kiem thanh luu"], detail)

    if s5:
        smin_d = getattr(s5, "SAINT_MIN_DA_TINH", None)
        smin_h = getattr(s5, "SAINT_MIN_HOP_LUU", None)
        smin_t = getattr(s5, "SAINT_MIN_TALENT_MULT", None)
        all_schools = getattr(s5, "SAINT_OPPONENT_MUST_KNOW_ALL_SCHOOLS", True)
    else:
        smin_d = smin_h = smin_t = None
        all_schools = True
    wins = getattr(s6, "SAINT_TRIAL_WINS_REQUIRED", 1)
    cd = getattr(s6, "SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS", None)
    need = ["XP Cấp 5 đầy"]
    if smin_d:
        need.append(f"Dã Tính >= {smin_d:g}")
    if smin_h:
        need.append(f"Hợp Lưu >= {smin_h:g}")
    if smin_t:
        need.append(f"Thiên Phú Thiên Tài trở lên (hệ số >= {smin_t:g})")
    need.append("đủ Bí Kỹ theo luật riêng của lưu phái (Bí Kỹ tích từ Cấp 5 bằng tự luyện)")
    need.append("lưu phái còn ghế Thánh")
    opp = ("một Vương ĐÃ HỌC ĐỦ 3 lưu phái ('giống y hệt mình ở mọi lưu phái') hoặc một Thánh" if all_schools
           else "một Vương hoặc một Thánh")
    detail = (
        "⚔️ Thử Thánh — đường lên Thánh DUY NHẤT (kẻ thắng có tất cả, khắt khe hơn Tranh Danh). Phải đủ: "
        + "; ".join(need) + f". Sau đó phải tự tay hạ KO (đấu tay đôi PvP thật, đầu hàng không tính) {opp}. "
        f"Mỗi đối thủ chỉ tính một lần (chống thông đồng / tài khoản phụ). Thắng {wins} trận là được phong Thánh NGAY"
        + (f"; thua thì phải chờ {cd:g} ngày thế giới mới thử lại" if cd else "")
        + ". Thánh đương nhiệm thua thì KHÔNG mất gì. Thiếu Thiên Phú thì luyện thêm cũng không bù được; hết ghế Thánh thì phải chờ có chỗ trống. "
          "Chưa có Thánh nào cùng lưu phái thì người đầu tiên đủ tư cách có thể thử với 'Bóng' (xem nhóm Bóng Tranh Danh)."
    )
    lines.append(f"- {detail}")
    _add_entity(["thu thanh", "thu thach thanh", "thu thanh cap", "len thanh cap", "ghe thanh"], detail)

    detail = (
        "🙈 Danh vị KHÔNG phải sức mạnh: Thánh có thể TỪ CHỐI danh hiệu (hiển thị lại như Cấp 5) mà sức mạnh Thánh vẫn nguyên. "
        "Lưu ý Thánh đã từ chối danh hiệu thì không đủ tư cách ứng viên Thần (Cấp 7)."
    )
    lines.append(f"- {detail}")
    _add_entity(["tu choi danh hieu", "tu choi danh hieu thanh", "tu choi thanh"], detail)

    base = getattr(s6, "SAINT_BASE_TRAITS", {}) or {}
    school_traits = getattr(s6, "SCHOOL_TRAITS_S6", {}) or {}
    st_lines = [f"{_school_label(sp, k)}: {_traits_text(v)}" for k, v in school_traits.items()]
    detail = (
        f"⚡ Sức mạnh chiến đấu Thánh Cấp (cộng thêm lên Vương): nền {_traits_text(base)}; đặc trưng riêng lưu phái tăng dần theo "
        "tiến độ XP Cấp 6 và đạt tối đa khi đầy — " + " | ".join(st_lines) + ". Mỗi Bí Kỹ Tối Thượng lĩnh ngộ được còn cộng "
        "thêm hiệu ứng riêng, tỉ lệ theo độ lĩnh ngộ."
    )
    lines.append(f"- {detail}")
    _add_entity(["suc manh thanh cap", "chien dau thanh cap"], detail)

    kws = getattr(s6, "TITLE_KEYWORDS", {}) or {}
    default_kw = [v["text"] for v in kws.values() if v.get("unlock") == "default"]
    stat_kw = [(v["text"], v["unlock"]) for v in kws.values() if isinstance(v.get("unlock"), tuple)]
    n_found = sum(1 for v in kws.values() if v.get("unlock") == "found")
    min_stage = getattr(s6, "CUSTOM_TITLE_MIN_STAGE", 5)
    detail = (
        f"🏷️ Danh Hiệu tự đặt (từ Cấp {min_stage}): hiện TRÊN dòng Chức Nghiệp trong Hồn Thư, dạng '<từ khoá> <Thủy/Thủy Vương/Thủy Thánh> <tên>' "
        "(vd 'Cuồng Thủy Vương Ren'). Phần cấp (Vương/Thánh) do hệ thống gán theo cấp đang hiển thị, người chơi không sửa được nên không thể giả cấp. "
        f"Từ khoá: chọn trong danh sách đã mở khoá ({', '.join(default_kw)} ai cũng có"
        + "".join(f"; {t} cần {_STAT_NAMES.get(stat, stat)} >= {need_v:g}" for t, (stat, need_v) in stat_kw)
        + (f"; còn {n_found} từ khoá ẩn phải tự lục được" if n_found else "")
        + f") hoặc tự gõ (tối đa {getattr(s6, 'TITLE_KEYWORD_MAX_LEN', '?')} ký tự, 1-2 từ chỉ chữ cái, không chứa từ cấp bậc/lưu phái như Thần, Thánh, Vương, Kiếm, Thủy, Bắc...). "
        f"Tên tối đa {getattr(s6, 'TITLE_NAME_MAX_LEN', '?')} ký tự."
    )
    lines.append(f"- {detail}")
    _add_entity(["danh hieu tu dat", "danh hieu rieng", "tu dat danh hieu", "tu khoa danh hieu"], detail)
    return "\n".join(lines)


def _build_sword_stage6_arts_facts() -> str:
    s6 = _safe_import("data.sword_path_stage6")
    sp = _safe_import("data.sword_path")
    if not s6:
        return ""
    arts_all = getattr(s6, "SAINT_ARTS", {}) or {}
    rules = getattr(s6, "SAINT_ENTRY_RULES", {}) or {}
    lines = ["=== KIẾM ĐẠO CẤP 6 — BÍ KỸ TỐI THƯỢNG (từng lưu phái) ==="]

    detail = (
        "🌟 Bí Kỹ Tối Thượng: mỗi lưu phái một bộ riêng, lĩnh ngộ từ 0 đến 100 bằng TỰ LUYỆN (rải công sức vào trụ cột nuôi bí kỹ đó thì nhanh hơn; "
        "bí kỹ khó thì chậm hơn; Thiên Phú cao thì nhanh hơn). Có bí kỹ đòi bí kỹ tiên quyết phải đạt 100 trước. Bí kỹ bắt đầu tích từ CẤP 5 nhưng chậm hơn một nửa "
        "(Vương chưa phải Thánh); lên Thánh không mất tiến độ đã tích. Chỉ bí kỹ đạt 100 mới mở cờ chiến đấu và mở Tuyệt Kỹ Thánh Cấp. Giữa chừng có dấu hiệu mơ hồ "
        "(không hiện số) báo bạn sắp lĩnh ngộ."
    )
    lines.append(f"- {detail}")
    _add_entity(["bi ky toi thuong", "bi ky thanh cap", "linh ngo bi ky"], detail)

    for school, arts in arts_all.items():
        sname = _school_label(sp, school)
        rule = rules.get(school) or {}
        names = {k: a.get("name", k) for k, a in arts.items()}
        must_list = [names.get(k, k) for k in (rule.get("must_have", ()) or ())]
        must_txt = f"; bắt buộc có {', '.join(must_list)}" if must_list else "; không bắt buộc bí kỹ cụ thể nào"
        pool = rule.get("count_from")
        pool_txt = (f" trong nhóm {len(pool)} bí kỹ (" + ", ".join(names.get(k, k) for k in pool) + ")") if pool else ""
        entry = f"nắm ít nhất {rule.get('min_count', 1)} bí kỹ{pool_txt}{must_txt}."
        lines.append(f"- 🧩 Luật vào Thử Thánh của {sname}: {entry}")
        _add_entity([f"luat thu thanh {sname}", f"bi ky {sname}"], f"Luật vào Thử Thánh của {sname}: {entry} Bí kỹ: " + ", ".join(names.values()) + ".")
        for key, art in arts.items():
            req = ", ".join(names.get(r, r) for r in art.get("requires", ()) or ())
            seed = " Thủy Siêu đã hoàn hảo Lưu thì có sẵn." if art.get("seed") else ""
            d = (f"🌟 {art['name']} ({art.get('en', '')}) — bí kỹ {sname}: {art.get('description', '')}"
                 + (f" Tiên quyết: phải lĩnh ngộ trọn {req} trước." if req else "") + seed)
            lines.append(f"  · {d}")
            _add_entity([art["name"], art.get("en", ""), key.replace("_", " ")], d)

    return "\n".join(lines)


def _build_sword_stage6_extra_facts() -> str:
    s6 = _safe_import("data.sword_path_stage6")
    sp = _safe_import("data.sword_path")
    if not s6:
        return ""
    pillars_all = getattr(s6, "PILLARS_S6", {}) or {}
    lines = ["=== KIẾM ĐẠO CẤP 6 — TRỤ CỘT, TUYỆT KỸ THÁNH CẤP & ĐỈNH THÁNH ==="]
    p_lines = []
    for school, pillars in pillars_all.items():
        p_lines.append(f"{_school_label(sp, school)}: " + "; ".join(f"{v['name']} ({v['hint']})" for v in pillars.values()))
    detail = ("💪 Trụ cột Cấp 6 (5 trụ MỖI lưu phái, hướng luyện đúng ẨN): " + " || ".join(p_lines))
    lines.append(f"- {detail}")
    _add_entity(["tru cot thanh cap", "tru cot cap 6"], detail)

    saint_skills = getattr(s6, "SAINT_SKILLS", {}) or {}
    mreq = getattr(s6, "SAINT_SKILL_MASTERY_REQ", None)
    label = getattr(s6, "SAINT_TIER_LABEL", "Tuyệt Kỹ Thánh Cấp")
    sk_txt = " | ".join(f"{_school_label(sp, k)}: " + ", ".join(s["name"] for s in v) for k, v in saint_skills.items())
    detail = (
        f"🗡️ {label}: mỗi lưu phái có 2 skill vũ khí Thánh Cấp cho từng trường phái kiếm. Mở khi: đang là Thánh Cấp theo đúng lưu phái, "
        "đã lĩnh ngộ ĐẠT 100 bí kỹ tương ứng"
        + (f" và Thông Thạo vũ khí >= Lv.{mreq}" if mreq else "")
        + f". Gồm: {sk_txt}."
    )
    lines.append(f"- {detail}")
    _add_entity(["tuyet ky thanh cap", "skill thanh cap", "tuyet ky kiem thanh"], detail)

    peak = getattr(s6, "PEAK_RULES", {}) or {}
    if peak:
        detail = ("⛰️ Đỉnh Thánh Cấp: đủ XP Cấp 6 mà chưa đủ bí kỹ thì kẹt ở 'đỉnh Thánh Cấp' (luyện tiếp để tích bí kỹ). Đủ cả hai mới thành ứng viên Thần (Cấp 7). "
                  "Theo luật hiện hành: Kiếm Thần cần thêm Quang Tử Phản; Thủy Thần dùng luật Ngũ Bí Kỹ riêng của Cấp 7; Bắc Thần cần nắm đủ cả 5 thủ đoạn.")
        lines.append(f"- {detail}")
        _add_entity(["dinh thanh cap", "ung vien than", "dinh thanh"], detail)
    return "\n".join(lines)


def _build_sword_stage7_facts() -> str:
    s7 = _safe_import("data.sword_path_stage7")
    sp = _safe_import("data.sword_path")
    if not s7:
        return ""
    titles = getattr(s7, "SCHOOL_TITLES_S7", {}) or {}
    base_seats = getattr(s7, "GOD_SEATS_BASE", {}) or {}
    hard_cap = getattr(s7, "NORTH_HARD_CAP", None)
    ordn = getattr(s7, "ORDINAL_NAMES", {}) or {}
    cd = getattr(s7, "GOD_DUEL_LOSS_COOLDOWN_WORLD_DAYS", None)
    lines = ["=== KIẾM ĐẠO CẤP 7 — KIẾM THUẬT THẦN CẤP (Ngai Vàng / Kiếm Thần / Thủy Thần / Bắc Thần) ==="]

    seat_txt = ", ".join(f"{_school_label(sp, k)} {v} ghế" for k, v in base_seats.items())
    detail = (
        "👑 Thần Cấp KHÔNG có thanh XP: đó là một NGAI VÀNG gắn với lưu phái, không phải mốc luyện. Lên Thần là CHIẾM MỘT GHẾ của lưu phái; ứng viên luôn là một "
        f"Kiếm Thánh (Cấp 6) của đúng lưu phái đó. Số ghế mặc định: {seat_txt}. Mỗi người chơi giữ tối đa {getattr(s7, 'GOD_SEATS_PER_PLAYER', 1)} ghế. "
        f"Danh hiệu Hồn Thư: {', '.join(titles.values()) or 'Kiếm Thần'}, trội hơn mọi danh hiệu thấp. XP KHÔNG reset khi lên Thần; Thần vẫn là Thánh về cơ chế "
        "(mọi sức mạnh và bí kỹ Thánh vẫn áp dụng). Không có thầy, luôn tự luyện. Mỗi lưu phái một luật ngồi ghế khác nhau (xem các dòng dưới)."
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem thuat than cap", "than cap kiem", "ngai vang kiem", "ghe than", "cap 7 kiem", "kiem than cap 7"], detail)

    detail = (
        "🗡️ Kiếm Thần Lưu — 'cá lớn nuốt cá bé', KHÔNG nhường ngôi: ghế trống (chưa có thần) thì Kiếm Thánh lên Thánh SỚM NHẤT được đưa thẳng lên làm Kiếm Thần, "
        "không cần điều kiện thêm. Ghế đã có thần thì phải TRANH DANH: ứng viên (đủ XP Cấp 6 + đủ bí kỹ ở đỉnh Thánh, không từ chối danh hiệu) phải tự tay hạ KO "
        "(PvP tay đôi thật, đầu hàng không tính) vị Kiếm Thần đương nhiệm; thắng là lên ngôi ngay, thần thua bị truất về Kiếm Thánh. "
        + (f"Ứng viên thua phải chờ {cd:g} ngày thế giới mới thách đấu lại. " if cd else "")
        + ("Thần đương nhiệm KHÔNG được từ chối trận Tranh Danh hợp lệ. " if getattr(s7, "GOD_MUST_ACCEPT_CHALLENGE", False) else "")
        + "Kiếm Thần chết thật (cạn Sinh Mệnh Tuần) thì mất ghế và RESET tiến độ Thánh → Thần (XP Thánh Cấp, bí kỹ, trận thắng Tranh Danh, thứ tự lên Thánh)."
    )
    lines.append(f"- {detail}")
    _add_entity(["kiem than luu cap 7", "tranh danh kiem than", "tranh danh than", "tranh danh than cap", "nuot ca be"], detail)

    min_s = getattr(s7, "THUY_MIN_SECRETS", 3)
    detail = (
        "🌊 Thủy Thần Lưu — bài bản, KHÔNG Tranh Danh: ứng viên là Thủy Thánh đã lĩnh ngộ >= "
        f"{min_s}/5 Ngũ Bí Kỹ và Thánh Đạo chín (XP Cấp 6 đầy). Chỉ ngồi ghế qua LỄ KẾ VỊ khi thần đương nhiệm QUA ĐỜI hoặc TRUYỀN LẠI NGÔI VỊ; "
        "thần còn tại vị thì không ai cướp được ghế. Thần có thể CHỈ ĐỊNH người kế vị trước (chỉ là nguyện vọng — người đó vẫn phải đủ điều kiện). "
        "Ghế chưa từng có thần: Thủy Thánh đủ điều kiện, lên Thánh sớm nhất, được đưa thẳng lên. Nhiều người đủ điều kiện cùng lúc: người được chỉ định "
        "> người nắm nhiều Ngũ Bí Kỹ khó hơn (Bác Đoạt Kiếm Giới được ưu tiên nhất) > lên Thánh sớm hơn. Thủy Thần chết hoặc thoái vị: mất ghế nhưng GIỮ tiến độ Thánh → Thần."
    )
    lines.append(f"- {detail}")
    _add_entity(["thuy than luu cap 7", "le ke vi", "chi dinh nguoi ke vi", "thoai vi than", "truyen lai ngoi vi"], detail)

    ord_txt = ", ".join(v for _k, v in sorted(ordn.items())[:3]) or "Đệ Nhất, Đệ Nhị, Đệ Tam"
    base_n = base_seats.get("bac_than", 3)
    detail = (
        f"🐺 Bắc Thần Lưu — dị biệt, NHIỀU thần cùng lúc (mặc định tối đa {base_n}: {ord_txt}). Không đòi thông thạo bí kỹ riêng, chỉ cần là ứng viên đỉnh Thánh. "
        "Hai đường vào ghế (đủ một là lên): (a) NHƯỜNG DANH HIỆU — một Bắc Thần đương nhiệm trao danh hiệu cho một Bắc Thánh, người trao VẪN GIỮ ghế; "
        "(b) TRANH DANH — hạ KO một Bắc Thần đương nhiệm: còn ghế thì vào thêm một ghế, không ai bị truất; hết ghế thì THAY THẾ người thua và kế thừa số thứ tự của họ. "
        "Ghế trống hoàn toàn: Bắc Thánh lên Thánh sớm nhất được đưa thẳng lên. Muốn thêm ghế phải được TẤT CẢ Bắc Thần đương nhiệm đồng ý (mỗi lần +1 ghế"
        + (f", trần {hard_cap} ghế" if hard_cap else "") + "). Bắc Thần chết hoặc bị truất thì tụt về Thánh nhưng giữ tiến độ."
    )
    lines.append(f"- {detail}")
    _add_entity(["bac than luu cap 7", "bac than de nhat", "de nhat bac than", "nhuong danh hieu bac than", "nhuong danh hieu"], detail)

    base = getattr(s7, "GOD_BASE_TRAITS", {}) or {}
    gst = getattr(s7, "GOD_SCHOOL_TRAITS", {}) or {}
    detail = (
        f"⚡ Sức mạnh Thần Cấp (cộng thêm lên Thánh, đầy đủ ngay khi ngồi ghế, không nhân tiến độ): nền {_traits_text(base)}; "
        + " | ".join(f"{_school_label(sp, k)}: {_traits_text(v)}" for k, v in gst.items())
        + ". Mất ghế thì chỉ tụt về Thánh, sức mạnh Thánh Cấp KHÔNG mất (bị truất thì chịu cooldown Tranh Danh như người thua)."
    )
    lines.append(f"- {detail}")
    _add_entity(["suc manh than cap", "mat ghe than", "bi truat ghe"], detail)

    detail = (
        "🏷️ Danh hiệu Thần: Hồn Thư dòng Chức Nghiệp hiện '<Lưu phái> Kiếm Thần' (vd 'Thủy Thần Lưu Kiếm Thần'). Dòng Danh Hiệu tự đặt (hiện TRÊN Chức Nghiệp): "
        "'<Lưu phái Thần> <tên>' (vd 'Thủy Thần Ren'); Bắc Thần có thêm số thứ tự 'Bắc Thần Đệ Nhất Ren'; thêm từ khoá 'Cuồng Thủy Thần Ren' / 'Cuồng Bắc Thần Đệ Tam Ren'. "
        "Chữ 'Thần' và 'Đệ + số' do HỆ THỐNG gán theo ghế thật, người chơi không sửa được và không được gõ từ cấp bậc hay số thứ tự vào từ khoá/tên — không thể giả thần hay giả thứ hạng."
    )
    lines.append(f"- {detail}")
    _add_entity(["danh hieu than", "danh hieu than cap", "de nhat", "de nhi", "de tam"], detail)
    return "\n".join(lines)


def _build_shadow_duel_facts() -> str:
    mod = _safe_import("core.shadow_duel")
    s6 = _safe_import("data.sword_path_stage6")
    if not mod:
        return ""
    sc = getattr(mod, "SAINT_SURRENDER_COOLDOWN_WORLD_DAYS", None)
    sxp = getattr(mod, "SHADOW_SAINT_XP_PROGRESS", None)
    cd_full = getattr(s6, "SAINT_TRIAL_LOSS_COOLDOWN_WORLD_DAYS", None) if s6 else None
    lines = ["=== BÓNG (🪞 đối thủ là bản sao của CHÍNH BẠN trong Kiếm Đạo — Tranh Danh / Thử Thánh / Luyện Tập) ==="]

    detail = (
        "🪞 Bóng: đối thủ là bản sao của chính người chơi, DÙNG Y HỆT bạn — sao chép toàn bộ Level, Mana, trang bị, Thông Thạo, kỹ năng, kho đồ, record Kiếm Đạo "
        "(nên HP trần, vũ khí, MPKK/QTT, kỹ năng đều giống bạn). Bóng bắt đầu trận đầy máu, đầy Mana, đầy Thể Lực. Chỉ người đã lập Hồn Thư mới có Bóng; mỗi người chỉ có một "
        "Bóng cùng lúc; Bóng chỉ tồn tại trong trận, xong là biến mất. Có 3 chế độ: Tranh Danh, Thử Thánh, Luyện Tập. Ở MỌI chế độ, đánh Bóng không tốn Mana / Thể Lực / mạng tuần thật: hết trận, Mana + Thể Lực thật được hoàn lại, "
        "HP thật được trả về mức trước trận (kể cả khi bạn thua về 0 HP, miễn vẫn trong cùng tuần; trận kéo sang tuần mới thì HP không kéo về mức tuần cũ). "
        "(Tính năng còn mới, có thể được chỉnh thêm.)"
    )
    lines.append(f"- {detail}")
    _add_entity(["bong tranh danh", "danh voi bong", "ban sao cua minh", "lenh bong", "bong cua minh", "doi thu la chinh minh"], detail)

    detail = (
        "⚔️ Bóng chế độ TRANH DANH: chỉ dành cho ứng viên Cấp 4 chưa là Vương, đúng luật Tranh Danh cũ (có cooldown khi thua). Ưu tiên NGƯỜI THẬT: chỉ khi server không có "
        "người đồng cấp (ứng viên Cấp 4 / Kiếm Vương có QTT) để đấu thì mới được gọi Bóng; có người thật thì phải đấu người thật. Thua Bóng chỉ ghi cooldown Tranh Danh cho bạn, "
        "Bóng không bao giờ được phong Vương."
    )
    lines.append(f"- {detail}")
    _add_entity(["bong che do tranh danh", "tranh danh voi bong"], detail)

    detail = (
        "🌟 Bóng chế độ THỬ THÁNH: CHỈ mở lối cho NGƯỜI ĐẦU TIÊN — lớp kiếm Cấp 5 đủ tư cách Thử Thánh VÀ server CHƯA có Thánh thật nào cùng lưu phái. Bóng được dựng thành Thánh "
        "(mạnh hơn bản gốc"
        + (f", coi như đã luyện {sxp * 100:g}% XP Cấp 6" if sxp else "")
        + "). Thắng = được phong Thánh (nếu trong lúc đấu chưa có ai khác lên Thánh cùng lưu phái); thua"
        + (f" = cooldown Thử Thánh {cd_full:g} ngày thế giới" if cd_full else " = cooldown Thử Thánh")
        + (f"; bỏ cuộc giữa trận chỉ chờ {sc:g} ngày thế giới (nhẹ hơn thua KO nhưng không bằng 0 để khỏi lách cooldown)" if sc else "")
        + ". Đã có Thánh cùng lưu phái thì không còn Bóng Thánh: phải đấu Thánh hoặc Vương thật."
    )
    lines.append(f"- {detail}")
    _add_entity(["bong thanh", "bong thu thanh", "thu thanh voi bong"], detail)

    detail = (
        "🥋 Bóng chế độ LUYỆN TẬP: mọi cấp 1-5, kể cả Kiếm Vương — KHÔNG phong Vương, KHÔNG ghi thắng/thua Tranh Danh, KHÔNG cooldown, không bị chặn bởi người thật đồng cấp. "
        "Bóng luôn dựng theo đúng lớp kiếm được chọn: có lớp đã lên Vương thì chỉ lớp Cấp 5 được tính; chưa có Vương thì lớp ứng viên Tranh Danh; còn lại lớp có Cấp kiếm thuật cao nhất."
    )
    lines.append(f"- {detail}")
    _add_entity(["luyen tap voi bong", "bong luyen tap", "danh bong luyen tap"], detail)

    detail = (
        "🧠 Bóng đánh thế nào: mỗi lượt có xác suất dùng kỹ năng — cả Skill Cá Nhân (tốn Mana) lẫn Skill Vũ Khí (tốn Thể Lực) như người chơi; ngoài tầm Đánh Thường thì ưu tiên "
        "bắn skill từ xa hoặc áp sát; khi bị kề sát mà còn skill dùng được từ xa thì có thể lùi ra để 'kite'; còn lại thì Đánh Thường / Chặn / Né / Tập Trung. "
        "Chỉ dùng hồi máu khi HP dưới một nửa. Bóng bị choáng / đóng băng thì mất lượt như người thường."
    )
    lines.append(f"- {detail}")
    _add_entity(["bong danh the nao", "ai cua bong", "bong lui ra"], detail)
    return "\n".join(lines)


# =================================================================
# 🗂️ ĐĂNG KÝ TOÀN BỘ TOPIC — thêm 1 nhóm mới CHỈ CẦN thêm 1 dòng ở đây.
# =================================================================
_TOPIC_BUILDERS: dict[str, "callable"] = {
    # 🔧 SỬA BUG 413 (3/4): "trang_bi" (1 khối, 7.762 ký tự) tách thành 4 topic riêng.
    "trang_bi_vu_khi": _build_weapon_equipment_facts,
    "trang_bi_giap": _build_armor_facts,
    "trang_bi_phu_kien": _build_accessory_facts,
    "trang_bi_khien": _build_shield_facts,
    "ky_nang_vu_khi": _build_weapon_skills_facts,
    "ky_nang_ca_nhan": _build_personal_skills_facts,
    "danh_tinh_ego": _build_identity_ego_facts,
    "gacha": _build_gacha_facts,
    "dungeon": _build_dungeon_facts,
    "phong_kham": _build_clinic_facts,
    "hoi_mao_hiem": _build_guild_facts,
    "nau_an": _build_cooking_facts,
    "quan_xa": _build_shop_facts,
    "suc_khoe": _build_health_facts,
    "thap_zenith": _build_babel_facts,
    "sinner": _build_sinner_facts,
    "co_che_chien_dau": _build_system_mechanics_facts,
    "kinh_te": _build_economy_facts,
    "level_user": _build_user_level_facts,
    "trang_thai_hieu_ung": _build_status_effects_facts,
    "fixer_grade": _build_fixer_facts,
    "an_mon_cult": _build_corrosion_cult_facts,
    "phan_than_an_mon": _build_corrosion_body_parts_facts,
    "dot_tran_o_nhiem": _build_world_event_facts,
    "hon_thu": _build_soul_book_facts,
    "l_corp": _build_lcorp_facts,
    "dau_ma_phap_co_che": _build_duel_mechanics_facts,
    "chien_dau_nang_cao": _build_advanced_combat_facts,
    "babel_boss_thuc": _build_babel_realtime_facts,
    "apoc_co_che": _build_apoc_mechanics_facts,
    "dungeon_mo_rong": _build_dungeon_extra_facts,
    "guild_ha_tang": _build_guild_infra_facts,
    "he_thong_phu_tro": _build_misc_systems_facts,
    "roland_black_silence": _build_roland_black_silence_facts,
    "ban_do_kenh": _build_channel_maps_facts,
    "damage_kit_chi_tiet": _build_damage_kit_facts,
    "lang_ven_vach_da": _build_guild_npcs_facts,
    "maid_data": _build_maid_assets_facts,
    "npc_quyen_han": _build_npc_action_permissions_facts,
    "lenh_prompt": _build_prompt_control_facts,
    "kiem_dao": _build_sword_path_facts,
    "kiem_dao_trung_cap": _build_sword_stage2_facts,
    "kiem_dao_thuong_cap": _build_sword_stage3_facts,
    "kiem_dao_sieu_cap": _build_sword_stage4_facts,
    "kiem_dao_vuong_cap": _build_sword_stage5_facts,
    "kiem_dao_cong_cu": _build_sword_tools_facts,
    "kiem_dao_kiem_ky": _build_sword_skills_facts,
    "kiem_dao_thanh_cap": _build_sword_stage6_facts,
    "kiem_dao_bi_ky_thanh": _build_sword_stage6_arts_facts,
    "kiem_dao_thanh_cap_phu": _build_sword_stage6_extra_facts,
    "kiem_dao_than_cap": _build_sword_stage7_facts,
    "bong_tranh_danh": _build_shadow_duel_facts,
}

TOPIC_LABELS: dict[str, str] = {
    "trang_bi_vu_khi": "🗡️ Trang Bị — Vũ Khí (Lớp/Cấp Bậc)",
    "trang_bi_giap": "🛡️ Trang Bị — Giáp (Cấp Bậc/Giảm Dmg)",
    "trang_bi_phu_kien": "💍 Trang Bị — Phụ Kiện (Archetype/Cấp Bậc)",
    "trang_bi_khien": "🔰 Trang Bị — Khiên (Chặn Đòn)",
    "ky_nang_vu_khi": "⚔️ Kỹ Năng Vũ Khí (Chiêu Thức theo Thông Thạo)",
    "ky_nang_ca_nhan": "✨ Kỹ Năng Cá Nhân (Ma Pháp/Thể Chất/Chức Nghiệp)",
    "danh_tinh_ego": "🎭 Danh Tính & E.G.O",
    "gacha": "🎰 Gacha (Faust System)",
    "dungeon": "🏚️ Dungeon (Cổ Vật, E.G.O Gift)",
    "phong_kham": "🏥 Phòng Khám",
    "hoi_mao_hiem": "🏰 Hội Mạo Hiểm Giả (Nhiệm Vụ/Cấp Bậc/Kho Vật Tư/Goll)",
    "nau_an": "🍲 Nguyên Liệu Quái Vật & Nấu Ăn",
    "quan_xa": "🍷 Quán Xá",
    "suc_khoe": "🩸 Thương Tích & Sinh Tồn",
    "thap_zenith": "🗼 Tháp Zenith (Babel Tower)",
    "sinner": "⚖️ Sinner & Sin Affinity",
    "co_che_chien_dau": "⚙️ Cơ Chế Hệ Thống (Ô Hành Động/Loại Sát Thương/Araya/HoS/Cấp Ăn Mòn)",
    "kinh_te": "💰 Kinh Tế (Sinh Mệnh Tuần/Thưởng Dungeon/Mảnh Vỡ)",
    "level_user": "📈 Level Người Chơi (XP/Mana/Tuổi Thọ/Chức Nghiệp)",
    "trang_thai_hieu_ung": "🌀 Trạng Thái Hiệu Ứng (Freeze/Power/Shin/Bleed...)",
    "fixer_grade": "🎖️ Chứng Chỉ Fixer (Grade 1-9/Color Fixer)",
    "an_mon_cult": "☣️ Tín Đồ / Bạch Tư Tế (Cầu Nguyện & Ăn Mòn)",
    "phan_than_an_mon": "🦾 Phần Thân (World Corrosion Battle)",
    "dot_tran_o_nhiem": "🌊 Đợt Tràn Ô Nhiễm (Tận Thế/Cơn Mưa Ăn Mòn)",
    "hon_thu": "📖 Hồn Thư (Chủng Tộc/Chúc Phúc/Tiềm Năng)",
    "l_corp": "🏢 L Corp (Dị Thường/Enkephalin/Breach/Cấp Bậc)",
    "dau_ma_phap_co_che": "🥊 Cơ Chế Đấu Ma Pháp (Thông Thạo/Block/Evade/Ma Nộm/Thương Tổn)",
    "chien_dau_nang_cao": "🗡️ Cơ Chế Chiến Đấu Nâng Cao (Stagger/E.G.O/Manifest/Giấy Thông Hành)",
    "babel_boss_thuc": "🃏 Boss Real-Time Tháp Zenith (Alice/Telegraph)",
    "apoc_co_che": "🌊 Đồng Hồ Đợt Tràn Ô Nhiễm (Quái/Boss Thoát Ra)",
    "dungeon_mo_rong": "🏚️ Dungeon Mở Rộng (Hệ Phòng/E.G.O Gift/Phần Thân Boss/Mortenax)",
    "guild_ha_tang": "🏰 Hạ Tầng Hội Mạo Hiểm Giả (Thread/Nhiệm Vụ/Cấp Bậc/Role Chết)",
    "he_thong_phu_tro": "🧰 Hệ Thống Phụ Trợ (Trang Bị/Kho Đồ/L Corp/Dinh Thự/Bản Đồ/Lưu Trữ)",
    "roland_black_silence": "🌑 The Black Silence — Hồi Ức & Boss 4 Phase (Angelica tử vong)",
    "ban_do_kenh": "🗺️ Bản Đồ 10 Kênh (Field Position/Guild Hall/Cổng Bị Chặn)",
    "damage_kit_chi_tiet": "🗡️ Loại Sát Thương Theo Từng ID (Damage Kit)",
    "lang_ven_vach_da": "🏘️ Ngôi Làng Ven Vách Đá (NPC & Chương Dạo Đầu)",
    "maid_data": "🌿 Maid in the Dark — Chi Tiết Cơ Chế (Dây Leo/Bùa Cừu/Độ Khó)",
    "npc_quyen_han": "🎁 Quyền Hạn Hành Động NPC (Tặng/Bán/Chữa/Nhiệm Vụ Qua Chat)",
    "lenh_prompt": "🗣️ Điều Khiển Nhân Vật Bằng Câu Chữ (/lenh, !lenh, !lenh_auto)",
    "kiem_dao": "🗡️ Con Đường Kiếm Sĩ (Kiếm Đạo: luyện kiếm, thầy, giáo án, Thiên Phú)",
    "kiem_dao_trung_cap": "🗡️ Kiếm Đạo Cấp 2 — Trung Cấp (Ma Pháp Kiếm Kỹ/Thức Tỉnh/Thầy)",
    "kiem_dao_thuong_cap": "⚔️ Kiếm Đạo Cấp 3 — Thượng Cấp (Kiếm Thần/Thủy Thần/Bắc Thần Lưu)",
    "kiem_dao_sieu_cap": "⚡ Kiếm Đạo Cấp 4 — Siêu Cấp (Quang Tốc Trảm/Lưu & Phản Đòn/Đặc Cách)",
    "kiem_dao_vuong_cap": "👑 Kiếm Đạo Cấp 5 — Vương Cấp (Phá Khuôn/Tranh Danh/Dã Tính/Hợp Lưu)",
    "kiem_dao_cong_cu": "📊 Công Cụ Kiếm Đạo (Bộ Đếm Tiến Độ/Giáo Án Gợi Ý)",
    "kiem_dao_kiem_ky": "⚔️ Kiếm Kỹ Theo Cấp Kiếm Thuật (Thế Phản/Mở Skill/Tuyệt Kỹ Lưu Phái)",
    "kiem_dao_thanh_cap": "🌟 Kiếm Đạo Cấp 6 — Thánh Cấp (Thử Thánh/Ghế Thánh/Từ Chối Danh Hiệu/Danh Hiệu Tự Đặt)",
    "kiem_dao_bi_ky_thanh": "🌠 Kiếm Đạo Cấp 6 — Bí Kỹ Tối Thượng (Kiếm Thần/Thủy Thần/Bắc Thần)",
    "kiem_dao_thanh_cap_phu": "💪 Kiếm Đạo Cấp 6 — Trụ Cột, Tuyệt Kỹ Thánh Cấp & Đỉnh Thánh",
    "kiem_dao_than_cap": "👑 Kiếm Đạo Cấp 7 — Thần Cấp (Ngai Vàng/Lễ Kế Vị/Tranh Danh Thần/Bắc Thần Đệ Nhất)",
    "bong_tranh_danh": "🪞 Bóng — Đối Thủ Là Bản Sao Của Bạn (Tranh Danh/Thử Thánh/Luyện Tập)",
}

# Từ khoá (đã _norm()) map câu hỏi người chơi -> topic_key. 1 topic có thể khớp NHIỀU
# từ khoá; thêm từ khoá mới cho topic sẵn có thì sửa Ở ĐÂY, KHÔNG cần sửa builder.
TOPIC_KEYWORDS: dict[str, list[str]] = {
    # 🔧 SỬA BUG 413 (2/4)+(3/4): tách "trang_bi" thành 4 nhóm + BỎ "huyen thoai",
    # "giap" đứng 1 mình, "khien" đứng 1 mình khỏi mọi danh sách bên dưới — 3 từ này
    # là từ tiếng Việt CỰC kỳ thông dụng ngoài ngữ cảnh game (VD "huyền thoại" trong
    # câu khen bình thường, "giáp"/"khiên" trong tên riêng/thành ngữ khác), dễ kích
    # hoạt oan dù câu chat chẳng liên quan gì tới trang bị. Chỉ giữ cụm ĐỦ CỤ THỂ
    # (2+ từ, hoặc rõ nghĩa trang bị) làm từ khoá.
    "trang_bi_vu_khi": ["vu khi", "lop vu khi", "cap bac vu khi", "song kiem", "song vu khi",
                        "tinh luyen vu khi", "tinh anh vu khi", "khoi sinh vu khi"],
    "trang_bi_giap": ["ao giap", "cap bac giap", "giam dam giap", "tinh luyen giap",
                      "tinh anh giap", "khoi sinh giap"],
    "trang_bi_phu_kien": ["phu kien", "nhan sat thuong", "bua chi mang", "vong ma luc",
                          "archetype phu kien", "accessory"],
    "trang_bi_khien": ["khien chan", "trang bi khien", "block chance", "co hoi chan"],
    "ky_nang_vu_khi": ["ky nang vu khi", "chieu thuc", "thong thao", "mastery"],
    "ky_nang_ca_nhan": ["ky nang ca nhan", "kynang", "ma phap", "nguyen to", "chuc nghiep"],
    "danh_tinh_ego": ["danh tinh", "identity", "e.g.o", "ego", "tuyet ky"],
    "gacha": ["gacha", "quay", "banner", "faust system", "rate up", "trich xuat", "roll", "pity", "spark"],
    "dungeon": ["dungeon", "ham ngu", "co vat", "phong su kien", "e.g.o gift", "ego gift"],
    "phong_kham": ["phong kham", "bac si", "dieu tri", "!treat", "sinh menh tuan"],
    "hoi_mao_hiem": ["nhiem vu", "bang nhiem vu", "cap bac mao hiem", "rank", "kho vat tu",
                      "mao hiem gia", "hoi mao hiem", "goll"],
    "nau_an": ["nau an", "cong thuc", "nguyen lieu quai vat", "ma thach", "nhiem ma luc", "benh ma thach"],
    "quan_xa": ["quan xa", "quan ruou", "mua do an", "do uong", "gia mon"],
    "suc_khoe": ["thuong tich", "chan thuong", "hp", "sinh menh", "canh bao", "mau",
                 "the luc", "stamina", "doi", "khat", "hunger", "thirst"],
    "thap_zenith": ["thap zenith", "babel", "tang", "vung ngoai vi", "trung tang", "tang sau"],
    "sinner": ["sinner", "toi loi", "sin affinity", "wrath", "lust", "sloth", "gluttony", "gloom", "pride", "envy"],
    "co_che_chien_dau": ["o hanh dong", "action slot", "luot hanh dong", "loai sat thuong",
                          "slash", "pierce", "blunt", "khang cu", "araya", "bu nhin",
                          "house of spiders", "ryoshu", "rien", "coin", "unbreakable",
                          "counter coin", "lucky coin", "an mon", "corrosion", "zayin",
                          "teth", "aleph", "cap an mon", "nhan quan thuc"],
    "kinh_te": ["kinh te", "hardcore hp", "hardcore mode", "manh vo", "shard", "ve quay", "lunacy",
                "tien te", "thuong dungeon"],
    "level_user": ["level user", "len level", "xp", "kinh nghiem", "mana", "ma luc", "tuoi tho",
                   "str", "end", "stat", "chuc nghiep", "hon thu tuoi tho"],
    "trang_thai_hieu_ung": ["freeze", "dong bang", "fragile", "de vo", "power stack", "heal effect",
                            "follow up", "mang", "shin", "bleed", "chay mau", "burn", "bong", "poison",
                            "doc", "rupture", "rach da", "tremor", "chan dong", "sink", "chim dam",
                            "defense level", "shield", "khien", "crit dmg up", "status effect",
                            "trang thai hieu ung"],
    "fixer_grade": ["fixer", "grade fixer", "final selection", "chung chi fixer", "color fixer"],
    "an_mon_cult": ["tin do", "bach tu te", "cau nguyen", "lay nhiem", "kpi lay nhiem",
                     "mass escape", "thoat an mon hang loat", "hoi sinh 7 ngay"],
    "phan_than_an_mon": ["phan than", "body parts", "phan than an mon"],
    "dot_tran_o_nhiem": ["dot tran o nhiem", "tan the", "con mua an mon", "apocalypse", "apoc",
                          "lich spawn", "gio spawn"],
    "hon_thu": ["hon thu", "soul book", "chung toc", "chuc phuc", "nu than", "giao hoi",
                "danh gia tiem nang", "hang tiem nang", "nga quy", "vat the an mon", "di the"],
    "l_corp": ["l corp", "lobotomy corp", "di thuong", "enkephalin", "enke", "abnormality",
               "breach", "vuot nguc", "captive lockup", "cap bac l corp", "nhan vien l corp",
               "instinct", "insight", "attachment", "repression"],
    "dau_ma_phap_co_che": ["dau ma phap", "thong thao ky nang ca nhan", "block", "evade",
                            "focus damage", "tham nuoc", "soaked", "ma nom luyen tap", "bia tap",
                            "tinh trang thuong ton", "di chung", "!atk", "!kynang"],
    "chien_dau_nang_cao": ["stagger", "choang", "thuc tinh ego", "ego awaken", "xuc xac ky nang",
                            "skill dice", "an mon chien dau", "misfire", "manifest", "angelica",
                            "waltz in white", "huyet hoa", "hardblood", "the vung", "poise stack",
                            "dsb", "giay thong hanh", "map passport", "cong bi khoa", "coin power",
                            "sanity coin", "one hand roll"],
    "babel_boss_thuc": ["boss real time", "alice", "alice wonderland", "vorpal blade",
                         "air slash", "telegraph", "phase boss", "mid boss babel"],
    "apoc_co_che": ["dong ho im lang", "quai thoat ra", "boss dot tran", "wait engage",
                     "idle ping", "quai dung cho"],
    "dungeon_mo_rong": ["he phong dungeon", "phong su kien", "faust system", "room combat",
                         "room event", "ego gift dungeon", "do hiem gift", "phan than boss",
                         "body parts", "left arm right arm", "mortenax blade", "blazing flames",
                         "karma mortenax"],
    "guild_ha_tang": ["hoi mao hiem gia thread", "guildhall setup", "bang nhiem vu",
                       "nhiem vu wait", "kill count", "the mao hiem gia", "cap bac mao hiem gia leo",
                       "role da chet", "dong bo hardcore role", "canh bao the trang",
                       "vitals warning"],
    "he_thong_phu_tro": ["benh ma thach", "nhiem ma luc", "u benh", "so huu trang bi",
                          "ban lai trang bi", "thong thao vu khi", "kho do", "inventory",
                          "so nhan vien l corp", "duc hanh l corp", "virtue", "dinh thu ma nu",
                          "maid engine", "phong dinh thu", "vi tri chien truong", "field position",
                          "phi than", "luu state", "save state", "ui helpers", "thanh mau embed",
                          "dien gacha", "gacha reveal", "psyche war", "dich benh ky sinh",
                          "sup do psyche war"],
    "roland_black_silence": ["hoi uc angelica", "black silence flashback", "roland hoi uc",
                              "image of the bygones", "roland 4 phase", "pulsation", "aspiration",
                              "fervent beats", "chi tu execute", "the black silence"],
    "ban_do_kenh": ["ban do field position", "10 kenh", "field start", "rung phu thuy",
                     "ham mo", "vung dat cam", "vuc tham map", "lau dai hoang gia map",
                     "5 khu vuc hoi mao hiem", "dai sanh hoi mao hiem", "cong bi chan giay thong hanh"],
    "damage_kit_chi_tiet": ["damage kit", "loai sat thuong id", "attack type", "verified damage",
                             "solemn lament", "ardor blossom", "prydwen"],
    "lang_ven_vach_da": ["ngoi lang ven vach da", "npc hoi mao hiem", "selene", "torren",
                          "chuong dao dau", "beat cot truyen", "chan thap"],
    "maid_data": ["day leo maid", "bua cuu", "do kho maid in the dark", "dong hanh lac",
                  "vine", "charm", "maid in the dark chi tiet"],
    "npc_quyen_han": ["quyen han npc", "npc tang qua", "npc ban do", "npc cho tien",
                       "npc chua thuong ton", "npc nhan nhiem vu ho", "npc nop nhiem vu",
                       "npc ban nguyen lieu", "npc co the tang gi"],
    # Cố ý KHÔNG dùng từ "lenh" đứng 1 mình (quá phổ biến trong tiếng Việt: "lệnh", "ra lệnh").
    "lenh_prompt": ["dieu khien bang prompt", "dieu khien nhan vat bang", "lenh bang cau chu",
                    "lenh tu nhien", "prompt control", "ra lenh bang cau", "go cau lenh",
                    "dieu khien bang cau", "lenh auto", "lenhauto", "che do tu dong",
                    "chat thuong ra lenh"],
    # Từ khoá 2+ từ (tránh "kiem"/"thay" đứng 1 mình — quá phổ biến).
    "kiem_dao": ["kiem dao", "con duong kiem si", "kiem thuat so cap", "hinh thai nhap mon",
                 "luyen kiem", "hoc kiem", "giao an", "duc ket giao an", "kieu hoc", "thien phu kiem",
                 "bai su kiem", "thay day kiem", "tru cot nhap mon", "diem nhap mon"],
    "kiem_dao_trung_cap": ["kiem thuat trung cap", "trung cap kiem", "ma phap kiem ky", "mpkk",
                           "thuc tinh kiem ky", "ban nang ma luc", "bai xich kiem ky", "kiem su chien truong",
                           "ky si giao quan", "tho san lao luyen", "kiem khach da thuc tinh", "thang cap 3",
                           "len thuong cap", "nut thang thuong cap", "dung mpkk thuc chien"],
    "kiem_dao_thuong_cap": ["kiem thuat thuong cap", "thuong cap kiem", "kiem than luu", "thuy than luu",
                            "bac than luu", "luu phai kiem", "hoc them luu phai", "kiem khach da luu"],
    "kiem_dao_kiem_ky": ["the phan thuy than", "dieu kien mo skill kiem", "skill song kiem", "tuyet ky luu phai",
                         "bi truyen luu phai", "mo khoa kiem ky", "kiem ky theo cap", "cap kiem thuat qua thap",
                         "tam lien tan", "tat sat kiem", "khong gian tram tan", "nhuc tram cot doan"],
    "kiem_dao_sieu_cap": ["kiem thuat sieu cap", "sieu cap kiem", "kiem sieu", "thuy sieu", "quang toc tram",
                          "linh ngo quang toc", "dac cach sieu cap", "luu va phan don", "kiem sieu lao luyen",
                          "thuy sieu an si"],
    "kiem_dao_vuong_cap": ["kiem thuat vuong cap", "vuong cap kiem", "kiem vuong", "tranh danh", "pha khuon",
                           "da tinh kiem", "hop luu", "thanh cap kiem"],
    "kiem_dao_cong_cu": ["bo dem tien do kiem", "tien do len sieu cap", "giao an goi y", "giao an tu luyen",
                         "xoay vong tru cot", "thanh cham nhat"],
    "kiem_dao_thanh_cap": ["kiem thuat thanh cap", "thanh cap kiem", "kiem thanh", "thuy thanh", "bac thanh",
                           "thu thanh", "thu thach thanh", "len thanh cap", "ghe thanh", "tu choi danh hieu",
                           "danh hieu tu dat", "danh hieu rieng", "tu khoa danh hieu"],
    "kiem_dao_bi_ky_thanh": ["bi ky toi thuong", "bi ky thanh cap", "ngu bi ky", "vo am thai dao", "quang tu kiem",
                             "quang tu phan", "bac doat kiem gioi", "phan trong luc kiem", "kiem pho quang",
                             "an minh bong toi", "tu chi doc lap", "noi co muon luc"],
    "kiem_dao_thanh_cap_phu": ["tuyet ky thanh cap", "skill thanh cap", "tru cot thanh cap", "tru cot cap 6",
                               "dinh thanh cap", "ung vien than"],
    "kiem_dao_than_cap": ["kiem thuat than cap", "than cap kiem", "ngai vang kiem", "ghe than", "le ke vi",
                          "tranh danh than", "bac than de nhat", "de nhat bac than", "nhuong danh hieu",
                          "chi dinh nguoi ke vi", "thoai vi than", "cap 7 kiem", "danh hieu than"],
    "bong_tranh_danh": ["bong tranh danh", "tranh danh voi bong", "danh voi bong", "thu thanh voi bong",
                        "luyen tap voi bong", "ban sao cua minh", "lenh bong", "bong cua minh", "bong thanh"],
}

# ---------------------------------------------------------------
# 🏗️ CHẠY DISTILL LÚC IMPORT — TOPIC_FACTS + ENTITY_INDEX sẵn sàng trong RAM ngay khi
# bot import module này lần đầu (core/npc_ai.py::build_context() chỉ ĐỌC, không build
# lại mỗi lượt chat).
# ---------------------------------------------------------------
TOPIC_FACTS: dict[str, str] = {}
for _topic_key, _builder in _TOPIC_BUILDERS.items():
    try:
        _text = _builder()
    except Exception as _exc:  # noqa: BLE001 - 1 topic lỗi không được phép sập cả module.
        print(f"[npc_knowledge] Lỗi build topic '{_topic_key}': {_exc}")
        _text = ""
    TOPIC_FACTS[_topic_key] = _text

# =================================================================
# 🆕 TỰ ĐỘNG PHÁT HIỆN MODULE MỚI (data/*.py, core/*.py CHƯA có builder tay riêng)
# =================================================================
# Chạy SAU vòng build 23 topic thủ công ở trên (nên _COVERED_MODULES lúc này đã ghi
# đủ mọi module_path mà 23 hàm _build_*_facts() đã _safe_import() qua). KHÔNG thay
# thế việc viết builder tay — chỉ là lưới an toàn để module MỚI thêm vào KHÔNG bị NPC
# hoàn toàn "mù" trong lúc chờ ai đó rảnh viết builder tử tế (câu văn tự nhiên, chọn
# đúng hằng số đáng nói) cho nó.
def _iter_package_modules(package_name: str) -> list[str]:
    """Liệt kê mọi module con (KHÔNG đệ quy sub-package) của 1 package top-level (VD
    "data", "core") — trả rỗng AN TOÀN nếu package không tồn tại/lỗi import/không
    phải package thật (không có __path__), KHÔNG bao giờ raise."""
    try:
        pkg = importlib.import_module(package_name)
    except Exception as exc:  # noqa: BLE001 - quét thất bại không được phép làm sập NPC AI.
        print(f"[npc_knowledge] Không quét được package '{package_name}': {exc}")
        return []
    pkg_path = getattr(pkg, "__path__", None)
    if not pkg_path:
        return []
    try:
        return [
            name
            for _finder, name, is_pkg in pkgutil.iter_modules(pkg_path, prefix=f"{package_name}.")
            if not is_pkg
        ]
    except Exception as exc:  # noqa: BLE001
        print(f"[npc_knowledge] Lỗi liệt kê module trong '{package_name}': {exc}")
        return []


def _is_simple_value(value) -> bool:
    """True nếu `value` đủ 'đơn giản' để dump thô an toàn (số/chuỗi/bool, hoặc dict
    phẳng gồm toàn giá trị loại đó) — KHÔNG dump object phức tạp (class, hàm, module
    lồng nhau...) vì in ra sẽ vô nghĩa/lộn xộn với NPC."""
    if isinstance(value, (int, float, bool, str)):
        return True
    if isinstance(value, dict):
        return len(value) <= 20 and all(
            isinstance(k, (str, int, float, bool)) and isinstance(v, (int, float, bool, str))
            for k, v in value.items()
        )
    if isinstance(value, (list, tuple)):
        return len(value) <= 20 and all(isinstance(v, (int, float, bool, str)) for v in value)
    return False


def _build_generic_fallback_facts(module_path: str) -> str:
    """Builder DỰ PHÒNG hoàn toàn tự động cho 1 module CHƯA có ai viết builder tay —
    liệt kê THÔ mọi hằng số cấp module đặt tên UPPER_CASE có giá trị đơn giản
    (_is_simple_value). KHÔNG diễn giải ý nghĩa (không có ngữ cảnh game thật) — chỉ
    đủ để NPC biết module này TỒN TẠI và có vài con số cụ thể, thay vì im lặng hoàn
    toàn cho tới khi có người viết builder tử tế thay thế nhóm tự động này."""
    mod = _safe_import(module_path)
    if not mod:
        return ""
    lines = []
    for name in dir(mod):
        if not name.isupper() or name.startswith("_"):
            continue
        value = getattr(mod, name, None)
        if not _is_simple_value(value):
            continue
        lines.append(f"{name} = {value!r}")
    if not lines:
        return ""
    short_name = module_path.rsplit(".", 1)[-1]
    header = f"=== [TỰ ĐỘNG — CHƯA CÓ BUILDER RIÊNG] {short_name} ==="
    return header + "\n" + "\n".join(f"- {l}" for l in lines)


# Bật True nếu muốn in cảnh báo mỗi module chưa có builder riêng (mặc định TẮT cho đỡ ồn log lúc khởi động).
# Việc tự dump thô vào TOPIC_FACTS vẫn chạy bình thường — cờ này chỉ điều khiển dòng in.
_WARN_UNCOVERED_MODULES = False

for _pkg_name in _AUTO_SCAN_PACKAGES:
    for _mod_path in _iter_package_modules(_pkg_name):
        if _mod_path in _COVERED_MODULES or _mod_path in _AUTO_SCAN_EXCLUDE:
            continue  # Đã có builder tay riêng xử lý -> khỏi dump thô đè lên.
        try:
            _fallback_text = _build_generic_fallback_facts(_mod_path)
        except Exception as _exc:  # noqa: BLE001 - 1 module lỗi không được phép sập cả module.
            print(f"[npc_knowledge] Lỗi build fallback tự động '{_mod_path}': {_exc}")
            _fallback_text = ""
        if not _fallback_text:
            continue
        _short_name = _mod_path.rsplit(".", 1)[-1]
        _auto_topic_key = f"auto_{_mod_path.replace('.', '_')}"
        TOPIC_FACTS[_auto_topic_key] = _fallback_text
        TOPIC_LABELS[_auto_topic_key] = f"🆕 {_short_name} (tự động — CHƯA review)"
        TOPIC_KEYWORDS[_auto_topic_key] = [_norm(_short_name.replace("_", " "))]
        if _WARN_UNCOVERED_MODULES:
            print(
                f"[npc_knowledge] ⚠️ Module '{_mod_path}' CHƯA có builder riêng — đã tự "
                f"dump thô {_fallback_text.count(chr(10))} dòng hằng số. Nên viết "
                f"_build_..._facts() tay cho module này khi rảnh (xem mẫu 23 nhóm ở trên)."
            )


TOPIC_INDEX_TEXT: str = "Các nhóm kiến thức bạn nắm được (hỏi đúng chủ đề để biết chi tiết):\n" + "\n".join(
    f"- {label}" for key, label in TOPIC_LABELS.items() if TOPIC_FACTS.get(key)
)


# =================================================================
# 🔗 CHỖ NỐI cogs/guide.py — cẩm nang /guide người chơi THẬT (cách chơi/lệnh gõ),
# ghép CHUNG với TOPIC_FACTS (số liệu) mỗi khi 1 topic khớp câu hỏi.
# =================================================================
# topic_key (TOPIC_LABELS) -> list các page_key trong cogs/guide.py::PAGES (11 trang:
# start/pvp/duel/babel/gacha/economy/guildhall/lcorp/apoc/admin_server/admin_general).
# 1 topic có thể trỏ NHIỀU trang (VD "dungeon" vừa nằm ở trang "pvp" — lệnh
# /dungeon_gifts — vừa ở trang "economy" — lệnh /inventory, /use_item Cổ Vật). Thêm
# lệnh mới vào ĐÚNG trang cũ trong guide.py -> NPC tự biết theo, KHÔNG cần sửa gì ở
# đây; chỉ sửa map này khi bạn THÊM 1 TRANG MỚI hẳn trong guide.py hoặc dời nội dung
# sang trang khác.
GUIDE_TOPIC_TO_PAGE: dict[str, list[str]] = {
    # 🔧 SỬA BUG 413 (3/4): "trang_bi" cũ trỏ trang "duel" -> giữ nguyên cho cả 4 nhóm
    # con (cùng trỏ 1 trang, dedupe qua `included_guide_pages` trong build_context()
    # nên không bị nhét lặp dù 2-3 nhóm con cùng khớp 1 câu hỏi).
    "trang_bi_vu_khi": ["duel"],
    "trang_bi_giap": ["duel"],
    "trang_bi_phu_kien": ["duel"],
    "trang_bi_khien": ["duel"],        # trang "duel" có nhắc lệnh `/trang_bi`.
    "ky_nang_vu_khi": ["duel"],        # `!kynang_list vu_khi`.
    "ky_nang_ca_nhan": ["duel"],       # `/kynang`, `/kynang_list`.
    "danh_tinh_ego": ["start", "gacha"],
    "gacha": ["gacha"],
    "dungeon": ["pvp", "economy"],     # `/dungeon_gifts` (pvp) + `/inventory`/`/use_item` Cổ Vật (economy).
    "phong_kham": ["economy"],         # `!treat`, `!injuries`, `!treat_injury`.
    "hoi_mao_hiem": ["guildhall"],
    "nau_an": ["duel"],                # mục "Bệnh Ma Thạch" trong trang duel có `!cong_thuc`/`!che_bien`.
    "quan_xa": ["economy"],            # `/shops`, `/menu`, `!give`.
    "suc_khoe": ["duel"],              # mục Thương Tổn/Chấn Động Não giải thích cơ chế đầy đủ nhất.
    "thap_zenith": ["babel"],
    "sinner": ["gacha"],               # mục "Mảnh Vỡ & Đổi Thưởng" gộp theo Sinner.
    "kinh_te": ["economy"],
    "fixer_grade": ["apoc"],
    "an_mon_cult": ["apoc"],
    "dot_tran_o_nhiem": ["apoc"],
    "l_corp": ["lcorp"],
}


def _guide_page_text(page_key: str) -> str | None:
    """Text 'CÁCH CHƠI' (lệnh gõ thật) của ĐÚNG 1 trang cogs/guide.py::PAGES — None
    nếu guide.py chưa có/lỗi import/page_key lạ (KHÔNG raise). Import cogs.guide LAZY
    (chỉ lúc thật sự cần, KHÔNG lúc module này load) — tránh kéo theo `import discord`
    nếu core/npc_knowledge.py chạy ở môi trường không có discord (VD test ngoài bot)."""
    guide_mod = _safe_import("cogs.guide")
    if guide_mod is None:
        return None
    pages = getattr(guide_mod, "PAGES", None)
    if not pages:
        return None
    page = pages.get(page_key)
    if not page:
        return None
    build_fn = page.get("build")
    if not callable(build_fn):
        return None
    try:
        fields = build_fn()
        return "\n".join(f"{name}: {content}" for name, content in fields)
    except Exception as exc:  # noqa: BLE001 - 1 trang lỗi không được phép làm sập NPC AI.
        print(f"[npc_knowledge] Lỗi build trang guide '{page_key}': {exc}")
        return None


# =================================================================
# 🎯 TẦNG 2 — GHÉP CONTEXT MỖI LƯỢT CHAT
# =================================================================
def _matched_topics(normalized_message: str) -> list[str]:
    hits: list[str] = []
    for topic_key, keywords in TOPIC_KEYWORDS.items():
        if not TOPIC_FACTS.get(topic_key):
            continue  # Topic build lỗi/rỗng -> đừng match, tránh nhét chuỗi rỗng.
        if any(kw in normalized_message for kw in keywords):
            hits.append(topic_key)
        if len(hits) >= MAX_TOPIC_HITS:
            break
    return hits


def _matched_entities(normalized_message: str) -> list[str]:
    # Ưu tiên khoá DÀI trước (cụ thể hơn) để "Solemn Lament for the Living" không bị
    # 1 khoá ngắn hơn (VD "solemn lament") nuốt mất phần chi tiết đặc thù hơn.
    candidates = [k for k in ENTITY_INDEX if k in normalized_message]
    candidates.sort(key=len, reverse=True)

    picked: list[str] = []
    covered_spans: list[str] = []
    for key in candidates:
        if any(key in longer for longer in covered_spans):
            continue  # Đã bị 1 khoá dài hơn "nuốt" rồi -> bỏ qua, tránh trùng lặp.
        picked.append(key)
        covered_spans.append(key)
        if len(picked) >= MAX_ENTITY_HITS:
            break
    return picked


def build_context(player_message: str) -> str:
    """Ghép TOÀN BỘ kiến thức nền cho 1 lượt chat — gọi từ core/npc_ai.py::
    _build_system_prompt() ngay trước khi build phần 'Kiến thức nền' hiện có (nhét
    tiếp vào `lines`, không thay thế `npc['knowledge']` — đó vẫn là kiến thức RIÊNG
    của từng NPC theo lore, còn đây là kiến thức HỆ THỐNG dùng chung cho mọi NPC).

    Mỗi topic khớp câu hỏi được ghép THEO ĐÚNG THỨ TỰ: (1) trang 'cách chơi' thật từ
    cogs/guide.py (nếu topic có map ở GUIDE_TOPIC_TO_PAGE và guide.py có sẵn), rồi
    (2) số liệu/cơ chế từ TOPIC_FACTS — để AI đọc ĐƯỢC lệnh gõ thật trước khi đọc số
    liệu, tự nhiên hơn khi trả lời "gõ gì" + "vì sao". 1 trang guide chỉ nhét ĐÚNG 1
    LẦN dù 2 topic cùng khớp trỏ chung 1 trang (VD "trang_bi_vu_khi" và "ky_nang_vu_khi"
    cùng trỏ trang "duel").

    LUÔN trả về ít nhất TOPIC_INDEX_TEXT (không bao giờ rỗng nếu có ít nhất 1 topic
    build thành công) — an toàn để nhét thẳng vào prompt mà không cần kiểm tra None."""
    normalized = _norm(player_message or "")
    parts = [TOPIC_INDEX_TEXT]
    included_guide_pages: set[str] = set()

    for topic_key in _matched_topics(normalized):
        for page_key in GUIDE_TOPIC_TO_PAGE.get(topic_key, []):
            if page_key in included_guide_pages:
                continue
            included_guide_pages.add(page_key)
            guide_text = _guide_page_text(page_key)
            if guide_text:
                parts.append(f"[Cách chơi thật — trang '{page_key}' của /guide]\n{guide_text}")
        parts.append(TOPIC_FACTS[topic_key])

    entity_keys = _matched_entities(normalized)
    if entity_keys:
        parts.append("=== CHI TIẾT ĐÚNG ITEM/SKILL/ID BẠN VỪA HỎI ===")
        for key in entity_keys:
            parts.append(f"- {ENTITY_INDEX[key]}")

    text = "\n\n".join(p for p in parts if p)

    # 🔧 SỬA BUG 413 (1/4): TRẦN CỨNG — MAX_TOPIC_HITS/MAX_ENTITY_HITS chỉ giới hạn SỐ
    # LƯỢNG mục, không giới hạn ĐỘ DÀI mỗi mục, nên vẫn có thể phình to (đo thực tế:
    # 13.136 ký tự chỉ với 1 câu hỏi dồn nhiều chủ đề bình thường). Cắt CUỐI CÙNG ở đây
    # đảm bảo build_context() KHÔNG BAO GIỜ vượt MAX_BUILD_CONTEXT_CHARS dù nguyên
    # nhân phình là gì (keyword chung chung, entity nặng ký, hay data/*.py phình to
    # thêm trong tương lai) — cắt theo ĐÚNG thứ tự đã add() vào `parts` ở trên
    # (TOPIC_INDEX_TEXT -> guide page -> TOPIC_FACTS -> entity chi tiết), nên phần mất
    # trước tiên luôn là phần ít ưu tiên nhất (chi tiết entity cụ thể), giữ lại phần
    # cốt lõi (chỉ mục + số liệu chính).
    if len(text) > MAX_BUILD_CONTEXT_CHARS:
        text = text[:MAX_BUILD_CONTEXT_CHARS] + "\n… (còn nữa, đã cắt bớt để đỡ nặng prompt — chỉnh MAX_BUILD_CONTEXT_CHARS nếu cần)"
    return text


# =================================================================
# 🆕 DANH MỤC GIAO DỊCH GỌN cho NPC có quyền buy_supply/sell_material (VD Torren, Mira)
# =================================================================
# Vì sao có hàm này: danh mục Kho Vật Tư/Nguyên Liệu trước đây CHỈ vào prompt khi câu chat
# khớp từ khoá topic (VD "kho vat tu", "goll") hoặc gõ đúng tên entity. Câu hỏi tự nhiên
# như "thế ông bán những gì" hay "babel_restore_floor 100 thì sao" KHÔNG khớp -> NPC
# không có danh sách thật trong tay, trả lời mơ hồ hoặc đẩy người chơi sang lệnh khác.
# Hàm này build 1 khối GỌN (tên + key + giá + mô tả rút gọn) để core/npc_ai.py nhét vào
# phần prompt CỐ ĐỊNH của NPC có quyền giao dịch (được tính vào ngân sách như mọi phần
# cố định khác). Data tĩnh -> cache lại. KHÔNG BAO GIỜ raise.
_TRADE_CATALOG_CACHE: dict[tuple[bool, bool], str] = {}
_TRADE_DESC_MAX = 80


def _short_desc(text) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= _TRADE_DESC_MAX:
        return text
    return text[: _TRADE_DESC_MAX - 1].rstrip() + "…"


def build_trade_catalog(supplies: bool = True, materials: bool = True) -> str:
    cache_key = (bool(supplies), bool(materials))
    if cache_key in _TRADE_CATALOG_CACHE:
        return _TRADE_CATALOG_CACHE[cache_key]

    blocks: list[str] = []

    # 🔧 Mỗi phần có try RIÊNG: lỗi ở nguyên liệu không được làm mất danh mục vật tư
    # (bản cũ bọc chung 1 try -> 1 lỗi là blocks=[] và Torren mất hết danh mục).
    if supplies:
        try:
            mod = _safe_import("data.guild_supplies")
            (db,) = _getattrs(mod, "GUILD_SUPPLIES") if mod else (None,)
            if db:
                rows = []
                for key, item in db.items():
                    desc = _short_desc(item.get("description"))
                    rows.append(
                        f"- {item.get('name', key)} [item_key: {key}] — {item.get('price', '?')} Goll"
                        + (f" — {desc}" if desc else "")
                    )
                blocks.append(
                    "=== DANH MỤC KHO VẬT TƯ (bạn BÁN được — CHỈ đúng các món này) ===\n"
                    + "\n".join(rows)
                )
        except Exception as exc:  # noqa: BLE001 - lỗi data không được làm sập NPC AI.
            print(f"[npc_knowledge] Lỗi build danh mục Kho Vật Tư: {exc!r}")

    if materials:
        try:
            mod = _safe_import("data.monster_materials")
            (db,) = _getattrs(mod, "MONSTER_MATERIALS") if mod else (None,)
            if db:
                rows = [
                    f"- {m.get('name', key)} [material_key: {key}] — thu mua {m.get('sell_price', '?')} Goll/cái"
                    for key, m in db.items()
                ]
                blocks.append(
                    "=== DANH MỤC THU MUA NGUYÊN LIỆU QUÁI VẬT (giá thật hệ thống trả) ===\n"
                    + "\n".join(rows)
                )
        except Exception as exc:  # noqa: BLE001
            print(f"[npc_knowledge] Lỗi build danh mục nguyên liệu: {exc!r}")

    text = "\n\n".join(blocks)
    if text:  # 🔧 KHÔNG cache kết quả rỗng — lỗi tạm thời sẽ tự hết ở lượt sau.
        _TRADE_CATALOG_CACHE[cache_key] = text
    return text


# =================================================================
# 🆕 DANH MỤC NHIỆM VỤ ĐẦY ĐỦ cho NPC có quyền accept_quest (VD Mary Gold)
# =================================================================
# Vì sao có hàm này: danh sách nhiệm vụ trước đây CHỈ vào prompt khi câu chat khớp topic
# "hoi_mao_hiem" (và còn phải sống sót qua trần MAX_BUILD_CONTEXT_CHARS — bị cắt sau
# trang guide + TOPIC_INDEX), nên NPC tiếp tân nhiều lượt "không biết" nhiệm vụ có thật
# trên Bảng (VD "Áp Giải Tù Phạm Nguy Hiểm"). Giống build_trade_catalog(): khối GỌN, đủ
# TẤT CẢ nhiệm vụ trong data/guild_quests.py (tự cập nhật khi thêm quest mới), nằm ở
# phần CỐ ĐỊNH của prompt, KHÔNG phụ thuộc từ khoá. KHÔNG BAO GIỜ raise.
_QUEST_CATALOG_CACHE: dict[str, str] = {}


def _fmt_quest_duration(seconds) -> str:
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        return "?"
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h and m:
        return f"{h} giờ {m} phút"
    if h:
        return f"{h} giờ"
    return f"{m} phút"


def build_quest_catalog() -> str:
    if "text" in _QUEST_CATALOG_CACHE:
        return _QUEST_CATALOG_CACHE["text"]
    try:
        mod = _safe_import("data.guild_quests")
        db, tier_order, tier_names = _getattrs(mod, "GUILD_QUESTS", "TIER_ORDER", "TIER_DISPLAY_NAMES") if mod else (None, None, None)
        if not db:
            return ""
        mats_mod = _safe_import("data.monster_materials")
        (mats,) = _getattrs(mats_mod, "MONSTER_MATERIALS") if mats_mod else (None,)
        mats = mats or {}
        tier_names = tier_names or {}
        by_tier: dict[str, list[str]] = {}
        for key, q in db.items():
            qtype = q.get("type", "wait")
            if qtype == "fetch_material":
                mk = q.get("material_key")
                mname = (mats.get(mk) or {}).get("name", mk)
                cond = f"nộp {q.get('required_count')}x {mname} (lấy từ Kho Đồ, luôn thành công)"
            elif qtype == "kill_count":
                region = q.get("region_key") or "mọi Vùng"
                scope = "chỉ tính Boss" if q.get("boss_only") else "tính mọi quái"
                cond = f"hạ {q.get('required_kills')} quái ở Tháp Zenith (Vùng: {region}, {scope}) trong lúc đang giữ nhiệm vụ"
            else:
                cond = f"chờ {_fmt_quest_duration(q.get('duration_seconds'))} thật"
                chance = q.get("success_chance")
                if chance is not None:
                    cond += f", {int(chance * 100)}% thành công"
            limit = q.get("daily_limit")
            limit_txt = f", tối đa {limit} lượt nộp/ngày" if limit else ", không giới hạn lượt"
            by_tier.setdefault(q.get("tier", "?"), []).append(
                f"- {q.get('title', key)} [quest_key: {key}] — {cond}; thưởng "
                f"{q.get('reward_min')}-{q.get('reward_max')} Đồng{limit_txt}."
            )
        blocks = []
        for t in (tier_order or list(by_tier)):
            if t in by_tier:
                blocks.append(f"[{tier_names.get(t, t)}]\n" + "\n".join(by_tier[t]))
        text = (
            "=== DANH MỤC NHIỆM VỤ TRÊN BẢNG (ĐẦY ĐỦ — đây là TOÀN BỘ nhiệm vụ có thật) ===\n"
            + "\n".join(blocks)
        )
        _QUEST_CATALOG_CACHE["text"] = text
        return text
    except Exception as exc:  # noqa: BLE001 - lỗi data không được làm sập NPC AI.
        print(f"[npc_knowledge] Lỗi build danh mục nhiệm vụ: {exc!r}")
        return ""
