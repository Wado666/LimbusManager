"""core/araya.py

Bù Nhìn Araya — "id ảo" (KHÔNG có trong IDENTITY_DB, KHÔNG /equip được, KHÔNG chiếm 1
slot player thật) TỰ ĐỘNG đi kèm Ryōshū [HoS] (core/models.py::RYOSHU_BLADE_KEY) ngay
khi cô bước vào BẤT KỲ trận đấu nào — PvP (`/fight`), World Corrosion Battle (cả 2 qua
core/battle.py::Battle), Dungeon, Đợt Tràn Ô Nhiễm, L Corp Real Engage (cả 3 qua
core/dungeon_battle.py::DungeonRun). Fixer Trial (core/fixer.py) KHÔNG có engine combat
riêng — nó chỉ là 1 lớp thống kê CHẠY TRÊN các trận Dungeon thường, nên tự động ăn theo
mà không cần hook gì thêm ở đây.

===================================================================
THIẾT KẾ (chốt theo thảo luận kênh dev — Araya KHÔNG phải 1 đơn vị chiến đấu có lượt/AI
hay HP thật bị địch nhắm bắn — cả 2 engine hiện tại không có chỗ nào an toàn để chèn
thêm 1 "người thứ 3" làm mục tiêu bị tấn công mà không phải sửa hàng chục điểm AI/
target-picking rải rác khắp battle.py/dungeon_battle.py — làm vậy rủi ro cao hơn nhiều
so với giá trị mang lại, nên Araya được giản lược thành 1 buff tự động 2 giai đoạn):

    1. XUẤT HIỆN (spawn_araya(), gọi 1 lần lúc dựng player) — cấp NGAY 1 buff VĨNH VIỄN
       cho Ryōshū, giữ nguyên tới hết trận dù Araya "vỡ" sau đó:
           a. Tích DSB (Dihui Star's Blade) nhanh hơn ARAYA_DSB_GAIN_MULT lần — xem
              gain_dsb_with_araya() (dùng THAY gain_dsb() gốc ở battle.py/
              dungeon_battle.py).
           b. Cấp thẳng suất Miễn Nhiễm Stagger (Once per Encounter) NGAY TỪ ĐẦU trận —
              tái dùng field có sẵn "ryoshu_stagger_immune"/"...granted" (core/models.py,
              khối RYŌSHŪ) thay vì tự chế 1 hệ số giảm dmg mới cần hook thêm khắp nơi.
    2. VỠ ("máu giấy" — cực kỳ mong manh, giản lược thành tự động vỡ NGAY SAU KHI sống
       sót đúng ARAYA_SURVIVE_TURNS lượt, xem maybe_shatter_araya() gọi ở CUỐI
       resolve_turn()) — cấp thêm ARAYA_DEATH_DSB_BONUS DSB một lần duy nhất, KHÔNG qua
       trần RYOSHU_DSB_PER_TURN_CAP (đây là sự kiện đặc biệt, không phải tích DSB
       thường trong lượt).

⚠️ Module PURE PYTHON (KHÔNG import discord) — theo đúng quy ước core/models.py,
core/gacha.py. cogs/combat.py tự lo build embed (ảnh ARAYA_IMAGE_URL) từ event trả về.
"""
from core.models import RYOSHU_BLADE_KEY, RYOSHU_DSB_MAX, gain_dsb

ARAYA_NAME = "🕊️ Araya (Bù Nhìn)"
ARAYA_IMAGE_URL = "https://limbuscompany.wiki.gg/images/Araya_StandingSprite.png?11ce88"

ARAYA_DSB_GAIN_MULT = 1.5   # "tích tầng nhanh hơn" — nhân thẳng vào amount trước gain_dsb().
ARAYA_DEATH_DSB_BONUS = 20  # DSB thưởng 1 LẦN lúc Araya vỡ, KHÔNG qua trần/lượt.
ARAYA_SURVIVE_TURNS = 1     # Số lượt Araya "sống sót" trước khi tự vỡ (máu giấy).


def is_ryoshu(player: dict, key_field: str = "identity_key") -> bool:
    """True nếu `player` đang mặc ĐÚNG Ryōshū [HoS]. `key_field` khác nhau giữa 2
    engine: battle.py dùng "identity_key", dungeon_battle.py dùng "equip_key"."""
    return player.get(key_field) == RYOSHU_BLADE_KEY


def spawn_araya(player: dict, key_field: str = "identity_key") -> None:
    """Gọi 1 LẦN lúc dựng xong `player` dict (Battle._new_player() /
    DungeonRun._build_player_entry()) — no-op nếu KHÔNG phải Ryōshū, hoặc nếu Araya đã
    spawn rồi (idempotent, an toàn gọi lặp lại — VD dungeon_battle.py::replace_player()
    tái dùng _build_player_entry() khi 1 Fixer khác nhảy vào thay AFK)."""
    if not is_ryoshu(player, key_field) or player.get("araya_spawned"):
        return
    player["araya_spawned"] = True
    player["araya_alive"] = True
    player["araya_turns_survived"] = 0
    player["araya_dsb_gain_mult"] = ARAYA_DSB_GAIN_MULT  # buff VĨNH VIỄN, không xoá lúc vỡ.
    player["ryoshu_stagger_immune_granted"] = True
    player["ryoshu_stagger_immune"] = True


def gain_dsb_with_araya(player: dict, amount: int) -> int:
    """Thay THẲNG cho core/models.py::gain_dsb() ở MỌI điểm gọi trong battle.py/
    dungeon_battle.py (Tripleslash +10, Poise Crit +1) — tự nhân ARAYA_DSB_GAIN_MULT
    nếu `player` đang mang buff Araya (araya_dsb_gain_mult, gắn bởi spawn_araya()), an
    toàn 100% cho player KHÔNG có Araya (mult mặc định 1.0 -> hành vi y hệt gain_dsb() gốc)."""
    mult = player.get("araya_dsb_gain_mult", 1.0)
    return gain_dsb(player, round(amount * mult))


def maybe_shatter_araya(player: dict, key_field: str = "identity_key") -> dict | None:
    """Gọi 1 LẦN Ở CUỐI resolve_turn(), cho MỌI player (no-op an toàn nếu không có
    Araya/Araya đã vỡ) — nếu Araya vừa đủ ARAYA_SURVIVE_TURNS lượt sống sót, tự vỡ:
    cấp ARAYA_DEATH_DSB_BONUS DSB một lần (KHÔNG qua gain_dsb()/trần theo lượt, vì đây
    là sự kiện đặc biệt 1 LẦN/trận), rồi trả về 1 dict event để cogs/combat.py build
    embed kèm ảnh ARAYA_IMAGE_URL. Trả None nếu chưa tới lúc vỡ hoặc không có Araya.

    ⚠️ AN TOÀN KÉP: ngoài field `araya_alive`, hàm này còn tự soát lại ĐÚNG id_key
    HIỆN TẠI của player qua is_ryoshu(player, key_field) — nếu KHÔNG còn là Ryōshū
    (VD identity vừa bị đổi sang id khác giữa trận, hoặc dict bị lỡ mang theo field
    araya_* cũ từ 1 lần dựng trước đó — dù bình thường spawn_araya() không cho phép
    việc này xảy ra), TỰ DỌN SẠCH toàn bộ field araya_*/ryoshu_stagger_immune* thay vì
    tin mù vào araya_alive, đảm bảo Araya KHÔNG BAO GIỜ "vỡ"/hiện embed/cấp buff cho
    bất kỳ ai không thực sự đang mặc Ryōshū [HoS] tại đúng thời điểm gọi hàm này."""
    if not player.get("araya_alive"):
        return None
    if not is_ryoshu(player, key_field):
        player["araya_alive"] = False
        player.pop("araya_dsb_gain_mult", None)
        player.pop("ryoshu_stagger_immune_granted", None)
        player.pop("ryoshu_stagger_immune", None)
        return None
    player["araya_turns_survived"] = player.get("araya_turns_survived", 0) + 1
    if player["araya_turns_survived"] < ARAYA_SURVIVE_TURNS:
        return None

    player["araya_alive"] = False
    before = player.get("ryoshu_dsb_stacks", 0)
    player["ryoshu_dsb_stacks"] = min(RYOSHU_DSB_MAX, before + ARAYA_DEATH_DSB_BONUS)
    gained = player["ryoshu_dsb_stacks"] - before

    return {
        "actor_name": player.get("name", "???"),
        "gained": gained,
        "dsb_now": player["ryoshu_dsb_stacks"],
        "image_url": ARAYA_IMAGE_URL,
    }