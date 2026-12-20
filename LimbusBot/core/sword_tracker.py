"""sword_tracker.py — bộ đếm tiến độ lên Siêu Cấp (PURE PYTHON, không import discord).

Đọc cs = record["classes"][class_key] của từng người, trả % từng điều kiện + số buổi còn lại
(ước tính theo tốc độ HIỆN TẠI: thiên phú, kiểu học, phân bổ công sức, thầy).
Hệ số lấy trực tiếp từ data/sword_path_stage4.py nên đổi data là bộ đếm tự đổi theo.
"""
from __future__ import annotations
import math
from data import sword_path as sp, sword_path_stage4 as s4


def _sessions(remaining: float, per_session: float):
    if remaining <= 0:
        return 0
    return None if per_session <= 0 else math.ceil(remaining / per_session)


def progress(cs: dict, *, talent_key=None, mode="self", effort_shares=None,
             teacher=None, self_train=True, school_key=None, xp_rate=None) -> dict:
    """Tiến độ 1 người ở 1 trường phái Cấp 3. school_key mặc định lấy cs['school']."""
    school = school_key or cs.get("school")
    need = s4.SCHOOL_REQUIREMENTS.get(school or sp.DEFAULT_SWORD_SCHOOL, {"qtt": True})
    out = {"school": school, "bars": {}}

    # 1) XP lưu phái (xấp xỉ: base x thiên phú; core có thể nhân thêm hệ số khác)
    xp = float(cs.get("xp", 0.0))
    if xp_rate is None:   # core nên truyền base_xp x swp.training_multiplier(); đây chỉ là dự phòng
        xp_rate = sp.STAGE3_BASE_XP_PER_SESSION * sp.TALENTS.get(talent_key or sp.DEFAULT_TALENT)["mult"]
    out["bars"]["xp"] = {"pct": min(100, xp / sp.STAGE3_XP_REQUIRED * 100),
                         "sessions": _sessions(sp.STAGE3_XP_REQUIRED - xp, xp_rate), "approx": False}

    # 2) Lĩnh ngộ QTT
    if need.get("qtt"):
        q = float(cs.get("qtt_instinct", 0.0))
        g = s4.qtt_instinct_gain(talent_key=talent_key, mode=mode, effort_shares=effort_shares,
                                 teacher=teacher, self_train=self_train)
        out["bars"]["qtt"] = {
            "pct": q, "awakened": bool(cs.get("qtt_awakened")),
            "sessions_to_zone": _sessions(s4.QTT_AWAKEN_ZONE_START - q, g),   # sớm nhất có thể bừng tỉnh
            "sessions": _sessions(s4.QTT_INSTINCT_MAX - q, g),                # chắc chắn bừng tỉnh
            "gain": g}

    # 3) Lưu + Phản Đòn (chỉ Thủy Thần)
    if need.get("luu_phan_don"):
        for key, fn in (("luu", s4.luu_gain), ("phan_don", s4.phan_don_gain)):
            v = float(cs.get(f"{key}_mastery", 0.0))
            g = fn(talent_key, effort_shares)
            out["bars"][key] = {"pct": v, "sessions": _sessions(s4.LUU_PHAN_DON_REQUIRED - v, g), "gain": g}

    waits = [(k, b["sessions"]) for k, b in out["bars"].items() if b.get("sessions") is not None
             and not (k == "qtt" and b.get("awakened"))]
    # các thanh tích song song -> thanh chậm nhất quyết định (QTT đã thức tỉnh thì bỏ qua)
    out["bottleneck"] = max(waits, key=lambda x: x[1]) if waits else None
    out["ready"] = s4.can_advance_to_stage4(cs)
    return out


def _bar(p, n=12):
    f = round(min(100, p) / 100 * n)
    return "█" * f + "░" * (n - f)


LABEL = {"xp": "Điểm Cấp 3", "qtt": "Lĩnh Ngộ QTT", "luu": "Lưu", "phan_don": "Phản Đòn"}


def format_lines(prog: dict) -> str:
    """Thân báo cáo (không tiêu đề) — dùng cho embed Kiếm Đạo."""
    lines = []
    for k, b in prog["bars"].items():
        eta = "∞" if b["sessions"] is None else f"{b['sessions']} buổi"
        extra = " ✅ đã thức tỉnh" if b.get("awakened") else ""
        if k == "qtt" and not b.get("awakened") and b.get("sessions_to_zone"):
            extra = f" (có thể bừng tỉnh sau ~{b['sessions_to_zone']} buổi)"
        lines.append(f"{LABEL[k]:<14} {_bar(b['pct'])} {b['pct']:5.1f}% · còn {eta}{extra}")
    if prog["bottleneck"]:
        lines.append(f"→ Chậm nhất: {LABEL[prog['bottleneck'][0]]}")
    return "\n".join(lines)


def format_report(name: str, prog: dict) -> str:
    return f"**{name}** — {prog['school']}\n" + format_lines(prog)


def party_report(records: dict, class_key: str, talents: dict | None = None, **kw) -> str:
    """records: {user_id/tên: record}; talents: {user_id/tên: talent_key}."""
    parts = []
    for uid, rec in records.items():
        cs = rec.get("classes", {}).get(class_key)
        if cs and cs.get("stage") == 3:
            parts.append(format_report(str(uid), progress(cs, talent_key=(talents or {}).get(uid), **kw)))
    return "\n\n".join(parts) or "Chưa có ai ở Cấp 3."


if __name__ == "__main__":
    demo = {"An": {"classes": {"longsword": {"stage": 3, "school": "thuy_than", "xp": 1200,
                                              "qtt_instinct": 35, "luu_mastery": 40, "phan_don_mastery": 25}}},
            "Binh": {"classes": {"longsword": {"stage": 3, "school": "kiem_than", "xp": 3300,
                                                "qtt_instinct": 72}}}}
    print(party_report(demo, "longsword", {"An": "kha", "Binh": "binh_thuong"}))
