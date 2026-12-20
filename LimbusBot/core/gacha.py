"""core/gacha.py

Logic gacha thuần Python (KHÔNG import discord) cho Faust System — dùng chung cho
mọi banner (Arknights, Limbus Company...). Áp dụng tỷ lệ 3-sao (Gold) đúng theo
bản gốc Limbus Company:

    • Base rate 3-sao (Gold): 2% mỗi lượt roll.
    • Soft Pity: từ lượt thứ 50 trở đi (không trúng liên tục), tỷ lệ Gold tăng
      dần mỗi lượt, đảm bảo Hard Pity trúng chắc chắn ở lượt thứ 100.
    • Hệ thống Rate-Up kiểu "50/50 có bảo hiểm": mỗi khi trúng Gold, có 50% rơi
      vào Rate-Up (id trong `rate_up` của banner), 50% còn lại rơi vào pool
      "Lệch" (off_rate). Nếu lượt Gold gần nhất KHÔNG phải Rate-Up -> lượt
      Gold kế tiếp CHẮC CHẮN là Rate-Up (khớp với dòng "Next Gold is
      Guaranteed Rate-Up!" trong ảnh mẫu).
      ⚠️ LƯU Ý: vì có cơ chế "bù đảm bảo" này, tỉ lệ Rate-Up THẬT SỰ trong dài
      hạn KHÔNG PHẢI 50%, mà hội tụ về ~66.7% (2/3) — đã kiểm chứng bằng cả
      Markov chain (πA=1/3, πB=2/3 -> P(rate-up)=πA*1+πB*0.5=2/3) lẫn mô
      phỏng Monte Carlo 200,000 lượt (đo được 67.12%). Đây là hệ quả toán
      học tất yếu của mọi hệ "50/50 có bảo hiểm", không phải lỗi.
    • Spark (đổi thẳng, KHÁC với Pity): mỗi lượt roll (Common/Purple/Gold đều
      tính) tích luỹ vào `spark_progress` CỦA RIÊNG banner đó. Đạt đủ
      SPARK_THRESHOLD (200) lượt -> người chơi có quyền đổi thẳng lấy id
      Rate-Up của banner, MIỄN PHÍ, không cần chờ trúng Gold (xem
      can_spark()/consume_spark() bên dưới, dùng ở lệnh /gacha_spark).
"""
import random

BASE_GOLD_RATE = 0.02      # 2% — tỷ lệ Gold (3-sao / Rate-Up hoặc id lệch)
PURPLE_RATE = 0.08          # 8% — tỷ lệ Purple (2-sao / Mảnh Vỡ Sinner), KHÔNG có pity riêng
SOFT_PITY_START = 50        # lượt bắt đầu được cộng thêm tỷ lệ Gold
HARD_PITY = 100              # lượt đảm bảo trúng Gold 100%
SOFT_PITY_STEP = 0.0192      # +1.92%/lượt Gold sau mốc soft pity (chạm ~98% ở lượt 99, HARD_PITY chốt 100% đúng lượt 100)
MAX_SHARD_PER_SINNER = 400   # Trần Mảnh Vỡ tích luỹ được cho 1 Sinner

# Spark: đổi thẳng lấy id Rate-Up sau khi tích đủ số lượt roll trên CÙNG 1
# banner (không phân biệt trúng gì) — cơ chế "bảo hiểm" độc lập với Pity Gold.
SPARK_THRESHOLD = 200


class PlayerGachaState:
    """Trạng thái roll của 1 người chơi trên 1 banner cụ thể."""

    def __init__(self):
        self.pity = 0                    # số lượt roll kể từ lần trúng Gold gần nhất
        self.guaranteed_rate_up = False  # lượt Gold kế tiếp có chắc chắn Rate-Up không
        self.spark_count = 0             # tổng số lần dính Spark Re-roll (10%) — chỉ để HIỂN THỊ, không ảnh hưởng RNG
        self.spark_progress = 0          # số lượt đã tích luỹ hướng tới Spark đổi thẳng (SPARK_THRESHOLD)

    def to_dict(self) -> dict:
        return {
            "pity": self.pity,
            "guaranteed_rate_up": self.guaranteed_rate_up,
            "spark_count": self.spark_count,
            "spark_progress": self.spark_progress,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "PlayerGachaState":
        obj = cls()
        obj.pity = d.get("pity", 0)
        obj.guaranteed_rate_up = d.get("guaranteed_rate_up", False)
        obj.spark_count = d.get("spark_count", 0)
        obj.spark_progress = d.get("spark_progress", 0)
        return obj


def _gold_chance(pity_before_this_roll: int) -> float:
    """Tỷ lệ trúng Gold (3-sao) ở lượt roll SẮP TỚI, dựa trên pity đã tích lũy."""
    upcoming_pity = pity_before_this_roll + 1
    if upcoming_pity >= HARD_PITY:
        return 1.0
    if upcoming_pity >= SOFT_PITY_START:
        bonus_steps = upcoming_pity - SOFT_PITY_START + 1
        return min(1.0, BASE_GOLD_RATE + bonus_steps * SOFT_PITY_STEP)
    return BASE_GOLD_RATE


def _offrate_pool(banner: dict) -> list[str]:
    """Pool 'Lệch' THỰC SỰ dùng cho Purple (Mảnh Vỡ) và Gold-lệch: luôn loại bỏ id
    đang là Rate-Up của banner, kể cả khi `off_rate` trong config banner lỡ để
    nguyên danh sách đầy đủ (bao gồm cả id rate-up) — id Rate-Up chỉ nên nhận
    được qua đúng nhánh 50/50 Gold, không bao giờ qua Purple hay Gold-lệch."""
    rate_up_pool = set(banner.get("rate_up") or [])
    off_rate_pool = banner.get("off_rate") or []
    return [k for k in off_rate_pool if k not in rate_up_pool]


def roll_once(state: PlayerGachaState, banner: dict) -> dict:
    """Roll 1 lượt trên 1 banner. Trả về:
        {"rarity": "common" | "purple" | "gold", "id_key": str | None, "is_rate_up": bool}
    - "common": không trúng id nào (1-sao, mốc ⚪) -> id_key VẪN là 1 Sinner NGẪU NHIÊN
      trong pool `off_rate` (giống hệt cách chọn của nhánh "purple" bên dưới) để cộng
      +3 Mảnh Vỡ (xử lý ở tầng Cog qua add_shard_for_identity) — khớp bảng quy đổi gốc
      Limbus Company nơi cả 1-sao/2-sao/3-sao đều cho Mảnh Bản Ngã.
    - "purple": trúng 2-sao (🟣) -> id_key là 1 Sinner NGẪU NHIÊN trong pool `off_rate` của
      banner (mỗi ID trong IDENTITY_DB = 1 Sinner riêng, KHÔNG tính id Rate-Up) -> cộng
      Mảnh Vỡ cho Sinner đó (xử lý ở tầng Cog).
    - "gold": trúng 3-sao (⭐) -> id_key là key thật trong IDENTITY_DB (rate_up hoặc off_rate),
      is_rate_up cho biết đây là Danh Tính Rate-Up hay id lệch (tầng Cog tự quyết định
      thưởng: mở khoá lần đầu hay quy đổi Mảnh Vỡ).

    Mọi lượt roll (bất kể rarity) đều tự tăng `state.spark_progress` — dùng cho
    cơ chế Spark đổi thẳng (xem can_spark()/consume_spark() bên dưới).
    """
    state.spark_progress += 1

    gold_chance = _gold_chance(state.pity)
    roll = random.random()

    if roll < gold_chance:
        # Trúng Gold -> reset pity, xử lý 50/50 Rate-Up
        state.pity = 0
        rate_up_pool = banner.get("rate_up") or []
        off_rate_pool = _offrate_pool(banner)

        if state.guaranteed_rate_up or not off_rate_pool:
            is_rate_up = bool(rate_up_pool)
            state.guaranteed_rate_up = False
        else:
            # 50/50 CHỈ đúng ở TỪNG LƯỢT NÀY — nhưng vì lượt lệch luôn kéo theo
            # 1 lượt Rate-Up chắc chắn ngay sau, tỉ lệ Rate-Up TRUNG BÌNH DÀI
            # HẠN thực chất hội tụ về ~66.7% (2/3), không phải 50%.
            is_rate_up = bool(rate_up_pool) and random.random() < 0.5
            # Nếu lần này KHÔNG trúng Rate-Up -> lần Gold kế tiếp chắc chắn trúng.
            state.guaranteed_rate_up = not is_rate_up

        if is_rate_up and rate_up_pool:
            id_key = random.choice(rate_up_pool)
        elif off_rate_pool:
            id_key = random.choice(off_rate_pool)
            is_rate_up = False
        elif rate_up_pool:
            # Không có pool lệch (VD banner Arknights hiện tại) -> luôn rơi vào rate_up.
            id_key = random.choice(rate_up_pool)
            is_rate_up = True
        else:
            id_key = None
            is_rate_up = False

        return {"rarity": "gold", "id_key": id_key, "is_rate_up": is_rate_up}

    if roll < gold_chance + PURPLE_RATE:
        # Trúng Purple -> KHÔNG reset pity Gold, chỉ tính là 1 lượt không trúng Gold.
        state.pity += 1
        sinner_pool = _offrate_pool(banner)
        sinner_key = random.choice(sinner_pool) if sinner_pool else None
        return {"rarity": "purple", "id_key": sinner_key, "is_rate_up": False}

    # Common -> không trúng id nào (1-sao), chỉ tăng pity Gold, nhưng vẫn quy đổi
    # được Mảnh Vỡ (+3) cho 1 Sinner NGẪU NHIÊN trong pool off_rate, y hệt cách
    # chọn Sinner của nhánh Purple bên trên -> tầng Cog gọi add_shard_for_identity
    # bình thường, không cần biết đây là Common hay Purple.
    state.pity += 1
    sinner_pool = _offrate_pool(banner)
    sinner_key = random.choice(sinner_pool) if sinner_pool else None
    return {"rarity": "common", "id_key": sinner_key, "is_rate_up": False}


def roll_multi(state: PlayerGachaState, banner: dict, count: int = 10) -> list[dict]:
    return [roll_once(state, banner) for _ in range(count)]


def pity_display(state: PlayerGachaState) -> str:
    """Chuỗi hiển thị Pity Counter giống ảnh mẫu:
    '6/100 (Next Gold is Guaranteed Rate-Up!)'"""
    text = f"{state.pity}/{HARD_PITY}"
    if state.guaranteed_rate_up:
        text += " (Next Gold is Guaranteed Rate-Up!)"
    return text


def can_spark(state: PlayerGachaState, banner: dict) -> bool:
    """True nếu banner CÓ Rate-Up (Standard không có Spark) VÀ người chơi đã
    tích đủ SPARK_THRESHOLD lượt roll trên ĐÚNG banner đó."""
    return bool(banner.get("rate_up")) and state.spark_progress >= SPARK_THRESHOLD


def consume_spark(state: PlayerGachaState) -> None:
    """Tiêu thụ đúng SPARK_THRESHOLD lượt tích luỹ (giữ lại phần dư nếu người
    chơi lỡ tích quá ngưỡng trước khi đổi, KHÔNG reset thẳng về 0 để không mất
    lượt roll thừa của họ)."""
    state.spark_progress = max(0, state.spark_progress - SPARK_THRESHOLD)


def spark_display(state: PlayerGachaState) -> str:
    """Chuỗi hiển thị tiến độ Spark, VD '134/200'."""
    return f"{state.spark_progress}/{SPARK_THRESHOLD}"


def rate_breakdown(banner: dict) -> list[dict]:
    """Tính tỉ lệ CƠ BẢN (base rate, KHÔNG tính Soft Pity — đúng chuẩn cách các
    game gacha công bố bảng tỉ lệ: luôn hiện base rate tĩnh, không hiện tỉ lệ
    đã cộng dồn theo pity) của TỪNG item cụ thể có thể roll ra trong 1 banner.

    Công thức áp dụng (rút ra từ bảng tỉ lệ gốc game):
        tỉ lệ riêng biệt = tổng tỉ lệ của TẦNG ÷ SỐ LƯỢNG item đang có trong tầng đó

    Số lượng item của mỗi tầng được lấy ĐỘNG qua len(pool) ngay tại thời điểm
    gọi hàm — KHÔNG hard-code — nên khi bạn thêm/bớt id trong data/identities.py
    hoặc rate_up/off_rate của banner, bảng tỉ lệ này TỰ ĐỘNG cập nhật đúng,
    không cần sửa số ở đâu cả.

    Trả về list[dict], mỗi dict:
        {"id_key": str, "rarity": "gold"|"purple", "is_rate_up": bool, "rate_percent": float}
    """
    rate_up_pool = banner.get("rate_up") or []
    off_rate_pool = _offrate_pool(banner)
    rows: list[dict] = []

    # --- Tầng Gold (3-sao): rate_up ăn 50% BASE_GOLD_RATE (chia đều cho các id
    # rate_up hiện có), phần còn lại (hoặc 100% nếu banner không có rate_up)
    # chia đều cho off_rate_pool. Khớp đúng nhánh 50/50 trong roll_once(). ---
    if rate_up_pool:
        rate_up_share = (BASE_GOLD_RATE * 0.5) / len(rate_up_pool)
        for key in rate_up_pool:
            rows.append({"id_key": key, "rarity": "gold", "is_rate_up": True,
                         "rate_percent": rate_up_share * 100})

    if off_rate_pool:
        gold_off_total = BASE_GOLD_RATE * (0.5 if rate_up_pool else 1.0)
        gold_off_share = gold_off_total / len(off_rate_pool)
        for key in off_rate_pool:
            rows.append({"id_key": key, "rarity": "gold", "is_rate_up": False,
                         "rate_percent": gold_off_share * 100})

        # --- Tầng Purple (2-sao / Mảnh Vỡ): chia đều PURPLE_RATE cho cùng
        # off_rate_pool (đúng như _offrate_pool() dùng trong nhánh purple của
        # roll_once()). ---
        purple_share = PURPLE_RATE / len(off_rate_pool)
        for key in off_rate_pool:
            rows.append({"id_key": key, "rarity": "purple", "is_rate_up": False,
                         "rate_percent": purple_share * 100})

    return rows