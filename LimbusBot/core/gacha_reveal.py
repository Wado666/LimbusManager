"""core/gacha_reveal.py

Logic "diễn" kết quả Gacha (core/gacha.py đã roll ra RNG thật) thành đúng ảnh FX
(data/gacha_fx/*.png) để hiện trong embed. Module này KHÔNG tự roll, KHÔNG tự ý
thay đổi phần thưởng thật — chỉ quyết định ảnh nào hiện ra và có chèn hiệu ứng
"biến đổi" thoáng qua lúc bấm lần 2 hay không (thuần hình ảnh, gây hồi hộp).

Quy ước:
- Roll x10: bấm lần 1 -> luôn hiện ảnh placeholder chung (08). Bấm lần 2 ->
  90% hiện thẳng kết quả thật, 10% chèn 1 khung hình "biến đổi" (tím thăng
  vàng thật HOẶC vàng giả/lừa) rồi mới chốt về đúng kết quả thật đã roll.
- Roll x1: không có 2-click, hiện thẳng ảnh theo rarity roll được.

🖼️ ẢNH THEO ID (chỉ áp dụng khi rarity = GOLD, xem _gold_reveal_image()):
  Purple/Common LUÔN dùng ảnh chung theo rarity (X1_IMAGE_BY_RARITY) — KHÔNG có
  khái niệm ảnh riêng cho Purple/Common, vì id trúng ở 2 mốc này chỉ để quy đổi Mảnh
  Vỡ, không "mở khoá" gì cả (xem core/gacha.py::roll_once()).
  Gold thì ưu tiên theo thứ tự:
    1. Ảnh reveal RIÊNG đã khai báo thủ công trong X1_IMAGE_BY_ID_KEY (VD Angelica —
       ảnh banner đặc chế cho Gacha, đẹp/kịch tính hơn ảnh idle thường).
    2. Ảnh EGO/idle chính (`identity.image_url`) của ĐÚNG Identity đó trong
       IDENTITY_DB — tái dùng ảnh /equip có sẵn, KHÔNG cần thêm asset riêng cho từng
       id mới. Áp dụng cho MỌI id Gold, kể cả id lệch (off-rate), không chỉ Rate-Up.
    3. Ảnh Gold chung (X1_IMAGE_BY_RARITY["gold"]) — chỉ dùng khi id_key rỗng hoặc
       không tìm thấy trong IDENTITY_DB (không nên xảy ra với data hợp lệ).
"""
import random

import data.assets as assets
from data.identities import IDENTITY_DB

# ---------------------------------------------------------------
# Ảnh FX x10 — map (số Vàng, số Tím) trong 10 lượt -> danh sách ảnh khớp (có thể
# nhiều biến thể nền khác nhau cho cùng 1 tổ hợp, random chọn 1 khi hiện).
# Kho ảnh hiện KHÔNG phủ hết mọi tổ hợp có thể roll ra (VD 0 vàng 0 tím, 2 vàng
# 3 tím...) -> dùng _closest_combo_key() để luôn tìm được ảnh gần đúng nhất,
# không bao giờ thiếu ảnh hiển thị.
# ---------------------------------------------------------------
X10_COMBO_IMAGES: dict[tuple[int, int], list[str]] = {
    (0, 2): [assets.GACHA_FX_03_2TIM],
    (0, 3): [assets.GACHA_FX_01_3TIM],
    (0, 4): [assets.GACHA_FX_05_4TIM],
    (1, 2): [
        assets.GACHA_FX_02_2TIM_1VANG,
        assets.GACHA_FX_04_1VANG_2TIM,
        assets.GACHA_FX_06_1VANG_2TIM_B,
    ],
    (3, 1): [assets.GACHA_FX_13_3VANG_1TIM],
}

X10_CLICK1_PLACEHOLDER = assets.GACHA_FX_08_CLICK1
X10_UPGRADE_REAL = assets.GACHA_FX_09_1TIM_THANH_1VANG   # 1 tím -> 1 vàng thật
X10_UPGRADE_FAKE = assets.GACHA_FX_07_1VANG_1VANGLUA     # trông như 2 vàng nhưng 1 là lừa

X1_IMAGE_BY_RARITY = {
    "common": assets.GACHA_FX_10_X1_KHONG_RA_GI,
    "purple": assets.GACHA_FX_12_X1_NO_TIM,
    "gold": assets.GACHA_FX_11_X1_NO_VANG,
}

# Override ảnh reveal theo ĐÚNG id_key trúng được (thay vì chỉ theo rarity/combo chung)
# — hiện chỉ có Angelica. Thêm id_key mới vào đây khi cần ảnh reveal riêng cho id khác,
# KHÔNG cần sửa gì thêm ở pick_x1_result_image()/pick_x10_result_image() bên dưới.
# ⚠️ Dùng CHUNG cho CẢ x1 (pick_x1_result_image) LẪN x10 (pick_x10_result_image) — tên
# biến giữ "X1_..." vì lịch sử (ban đầu chỉ áp dụng cho x1), nhưng từ bản cập nhật này áp
# dụng luôn cho x10 để 1 id Rate-Up giới hạn (VD Angelica) LUÔN có ảnh riêng dù trúng qua
# đường roll nào, không chỉ x1. KHÔNG đổi tên biến để tránh phá bất kỳ chỗ nào khác lỡ
# còn import trực tiếp theo tên cũ.
X1_IMAGE_BY_ID_KEY: dict[str, str] = {
    "angelica": assets.GACHA_REVEAL_ANGELICA,
}


def _gold_reveal_image(id_key: str | None) -> str | None:
    """Ảnh dùng khi trúng GOLD, ưu tiên theo thứ tự mô tả ở docstring đầu file. Trả về
    None nếu id_key rỗng hoặc không tìm thấy trong IDENTITY_DB — lúc đó hàm gọi (
    pick_x1_result_image()/pick_x10_result_image()) tự rơi về X1_IMAGE_BY_RARITY["gold"]."""
    if id_key is None:
        return None
    if id_key in X1_IMAGE_BY_ID_KEY:
        return X1_IMAGE_BY_ID_KEY[id_key]
    identity = IDENTITY_DB.get(id_key)
    return identity.image_url if identity is not None else None


def _closest_combo_key(gold: int, purple: int) -> tuple[int, int]:
    """Tìm key (gold, purple) có sẵn ảnh, gần nhất với kết quả thật. Ưu tiên
    khớp đúng số Vàng trước (quan trọng hơn về mặt cảm xúc người chơi), rồi
    mới tới số Tím."""
    if (gold, purple) in X10_COMBO_IMAGES:
        return (gold, purple)
    return min(
        X10_COMBO_IMAGES.keys(),
        key=lambda k: (abs(k[0] - gold) * 3 + abs(k[1] - purple)),
    )


def pick_x10_result_image(roll_results: list[dict]) -> str:
    """Từ list kết quả roll_multi() (core/gacha.py) -> chọn ảnh reveal cho kết quả x10.

    ƯU TIÊN 1: lượt Gold ĐẦU TIÊN gặp (giữ nguyên thứ tự roll_multi()) có ảnh xác định
    được qua _gold_reveal_image() (ảnh riêng đã khai báo, hoặc ảnh ego/idle của ĐÚNG
    Identity đó) -> dùng THẲNG ảnh đó, KHÔNG dùng ảnh FX combo chung nữa — mọi id Gold
    (Rate-Up lẫn id lệch) đều xứng đáng "nổ" đúng ảnh của mình, không chỉ số ít id có
    ảnh riêng khai báo thủ công. Nếu 1 lượt x10 trúng NHIỀU Gold khác id (hiếm nhưng có
    thể xảy ra) -> chỉ lấy con ĐẦU TIÊN, không cố gộp nhiều ảnh vào 1 embed.

    ƯU TIÊN 2 (fallback): KHÔNG có Gold nào trong 10 lượt (hoặc lượt Gold hiếm gặp có
    id_key rỗng/không tồn tại trong IDENTITY_DB) -> chọn 1 ảnh FX khớp nhất với số
    Vàng/Tím thật đã roll ra, như hành vi cũ (chỉ còn xảy ra với Purple/Common thuần,
    vì Gold luôn có Identity thật đứng sau trừ trường hợp dữ liệu banner bị lỗi)."""
    for r in roll_results:
        if r["rarity"] != "gold":
            continue
        gold_image = _gold_reveal_image(r.get("id_key"))
        if gold_image is not None:
            return gold_image

    gold = sum(1 for r in roll_results if r["rarity"] == "gold")
    purple = sum(1 for r in roll_results if r["rarity"] == "purple")
    key = _closest_combo_key(gold, purple)
    return random.choice(X10_COMBO_IMAGES[key])


def roll_x10_click2_reveal() -> tuple[str | None, bool]:
    """Hiệu ứng bấm LẦN 2 trên kết quả x10: 90% không có gì thay đổi (trả về
    None), 10% chèn 1 khung hình "biến đổi" thoáng qua (50/50 giữa upgrade
    thật và lừa) TRƯỚC KHI quay lại đúng ảnh kết quả thật.

    CHỈ LÀ HIỆU ỨNG HÌNH ẢNH — phần thưởng thật đã được chốt cứng ngay từ lúc
    roll_multi(), hàm này không được phép và không có khả năng đổi lại RNG.

    Trả về: (ảnh_transition | None, có_xảy_ra_hiệu_ứng: bool)
    """
    if random.random() >= 0.1:
        return None, False
    transition_image = X10_UPGRADE_REAL if random.random() < 0.5 else X10_UPGRADE_FAKE
    return transition_image, True


def pick_x1_result_image(rarity: str, id_key: str | None = None) -> str:
    """rarity: 'common' | 'purple' | 'gold' -> ảnh reveal x1 tương ứng (không có 2-click).

    Purple/Common: LUÔN dùng ảnh chung X1_IMAGE_BY_RARITY (xem docstring đầu file) —
    `id_key` bị bỏ qua hoàn toàn ở 2 mốc này, kể cả khi nó khớp X1_IMAGE_BY_ID_KEY.

    Gold: ưu tiên _gold_reveal_image(id_key) (ảnh riêng đã khai báo, hoặc ảnh ego/idle
    của ĐÚNG Identity trong IDENTITY_DB) — chỉ rơi về ảnh Gold chung nếu id_key rỗng
    hoặc không tồn tại trong IDENTITY_DB.

    `id_key` optional để giữ tương thích ngược — Cog cũ gọi pick_x1_result_image(rarity)
    KHÔNG kèm id_key vẫn chạy bình thường (rơi thẳng về ảnh chung)."""
    if rarity == "gold":
        gold_image = _gold_reveal_image(id_key)
        if gold_image is not None:
            return gold_image
    return X1_IMAGE_BY_RARITY[rarity]