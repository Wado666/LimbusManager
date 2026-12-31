"""core/day_gieng_garion.py

Tự động hoá chi tiết Tầng 20 — Nhánh B (Huyết Vụ Kali vs Garion):
- Pha 1: Phá Lock & Chain, tự cắt ở mốc 35% HP của Garion (kể cả khi người cầm Garion).
- Pha 2: 10 cột trụ — mỗi Elite (kể cả hậu phương) chặn 1 cột với câu thoại riêng;
         số cột thiếu do đội người chơi chịu thay.
- Đối thoại Kali: mỗi Thẻ Tên đọc lên cộng +1 lớp Manifest cho Mimicry;
                  "Không. Nhưng có người còn nhớ." cộng Power cho đòn cuối.
- Pha 3: Đòn Mimicry cuối theo cốt truyện -> HUYẾT VỤ ĐÃ TỬ VONG (mở Lựa chọn cuối).
Không import discord.
"""
from __future__ import annotations

from typing import Any

PHASE2_HP_RATIO = 0.35
TOTAL_PILLARS = 10

ELITE_PILLAR_QUOTES: dict[str, tuple[str, str]] = {
    "lantern_don": ("Don Đèn", "Don Đèn để lại chiếc đèn còn sáng."),
    "red_sheet_sinclair": ("Sinclair", "Sinclair tự xé bùa: “Lần này tôi nhìn rõ. Là người phải che cho.”"),
    "sloshing_ishmael": ("Ishmael", "Ishmael đá người đang gục dậy: “Dậy. Chưa ai cho nghỉ.”"),
    "regret_faust": ("Faust Hối Tiếc", "Faust Hối Tiếc: “Lần này phép tính đúng.” Rồi cô bước vào chỗ mà phép tính cần một người."),
    "love_hate_don": ("Don Tình Yêu", "Don Tình Yêu che trước người ít máu nhất: “Ta không hứa. Ta chỉ đứng đây.”"),
    "sword_rodion": ("Rodion", "Rodion đặt kiếm cạnh chân Kali: “Em hết giữ ghế rồi.”"),
    "magic_bullet_outis": ("Outis", "Outis bắn viên thứ bảy, và lần đầu trả giá thay vì chọn người khác."),
    "solemn_lament_yi_sang": ("Yi Sang", "Yi Sang khẽ: “Khúc này tôi chẳng tấu trước. Xin để lại cho các vị.”"),
    "ardor_blossom_faust": ("Faust Sao", "Faust Sao cháy lên soi đường cho Kali."),
}


def compute_pillar_resolution(recruited_elites: set[str] | list[str], player_count: int) -> dict[str, Any]:
    """Tính 10 cột trụ ở Pha 2:
    - Mỗi Elite đã đi cùng (ra sân lẫn hậu phương) chặn 1 cột.
    - Số cột thiếu do đội người chơi chịu thay (mỗi cột gây sát thương tượng trưng)."""
    ordered = [k for k in ELITE_PILLAR_QUOTES if k in set(recruited_elites)]
    quotes = [ELITE_PILLAR_QUOTES[k][1] for k in ordered]
    elite_blocks = min(TOTAL_PILLARS, len(ordered))
    remaining = max(0, TOTAL_PILLARS - elite_blocks)
    return {
        "total": TOTAL_PILLARS,
        "elite_blocked": elite_blocks,
        "player_absorbed": remaining,
        "player_count": max(1, int(player_count)),
        "quotes": quotes,
    }


def compute_mimicry_strike(
    cards_count: int,
    *,
    answered_remembered: bool = False,
    bond: int = 0,
    pillar_absorbed: int = 0,
) -> dict[str, Any]:
    """Tính thông số đòn Mimicry cuối theo số Thẻ Tên và lựa chọn đối thoại."""
    manifest_layers = max(0, min(10, int(cards_count)))
    power_bonus = (6 if answered_remembered else 0) + (3 if bond >= 4 else 0)
    dmg = 220 + manifest_layers * 45 + power_bonus * 12
    lines = [
        f"• **Lớp Manifest (từ Thẻ Tên):** `{manifest_layers}` *(+{manifest_layers * 45} sát thương)*",
        f"• **Cộng hưởng đối thoại / Gắn Kết:** `+{power_bonus}` Power",
    ]
    if pillar_absorbed > 0:
        lines.append(f"• **Áp lực cột trụ chưa có Elite chặn:** `{pillar_absorbed}` cột (đội đã gánh thay)")
    lines.append(f"• **Sát thương Mimicry cuối:** **`{dmg}`**")
    return {
        "manifest_layers": manifest_layers,
        "power_bonus": power_bonus,
        "damage": dmg,
        "lines": lines,
        "narration": (
            "Toàn bộ âm thanh tắt. Đại kiếm xuyên qua Trọng Tài, ghim cô vào tường.\n"
            "Fairy xé qua Huyết Vụ cùng lúc.\n\n"
            "**Garion:** “Ra là… thế này.”\n"
            "Kali không ngã. Cô đứng chắn cửa cho đến khi chắc không còn gì phải chặn, rồi vẫn đứng như vậy.\n\n"
            "**HUYẾT VỤ ĐÃ TỬ VONG.**"
        ),
    }


def check_battle_phase2_trigger(drun) -> list[str]:
    """Hook gọi trong DungeonRun khi event_tag == 'day_gieng':
    Tự cắt và kích hoạt cảnh Pha 2 ở mốc <= 35% HP của Garion."""
    if not getattr(drun, "is_event_encounter", False) or getattr(drun, "event_tag", None) != "day_gieng":
        return []
    logs: list[str] = []
    for e in (getattr(drun, "enemies", None) or {}).values():
        key = str(e.get("equip_key") or e.get("identity_key") or "").lower()
        if key not in ("garion", "arbiter - garion"):
            continue
        max_hp = int(e.get("max_hp", 0) or 0)
        hp = int(e.get("hp", 0) or 0)
        if max_hp <= 0 or e.get("dg_phase2_triggered"):
            continue
        threshold = max(1, int(max_hp * PHASE2_HP_RATIO))
        if hp <= threshold:
            e["hp"] = threshold
            e["dg_phase2_triggered"] = True
            logs.append(
                "👁️ **TẦNG 20 — PHA 2 (MỐC 35% HP KÍCH HOẠT TỰ ĐỘNG)!**\n"
                "Garion bật cười, lần đầu đứng hẳn dậy. **Mười cột trụ** xuyên qua cả mười ban! "
                "Vergilius bị ghim xuống. Từng đồng đội bước ra trước một cột để gánh thay đội!"
            )
    return logs
