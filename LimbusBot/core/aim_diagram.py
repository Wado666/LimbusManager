"""core/aim_diagram.py — vẽ ẢNH sơ đồ "nối dây" các Ô (bên trái: Ô của bạn, bên phải: Ô của Quái). Thuần Python + Pillow.

Pillow là TUỲ CHỌN: không cài thì render_png() trả None và bot chỉ hiện chữ như cũ (không crash).
Chữ trong ảnh cố ý dùng ASCII (không dấu) để không phụ thuộc font của máy chạy bot.

  build_edges(ov, plan=None) -> [(Ô_bạn, eid, Ô_quái|None, kind)]
      kind: clash | intercept | enemy_intercept | free | aim | incoming
      plan = {slot: {"eid", "eslot", "skill"}} (bản nháp của nút Win Rate/Damage) -> vẽ theo bản nháp.
  render_png(ov, plan=None, title="") -> bytes | None
"""
from __future__ import annotations

import io

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # pragma: no cover
    Image = ImageDraw = ImageFont = None

STYLE = {  # kind -> (màu, nhãn, nét đứt, mũi tên 2 đầu)
    "clash": ((237, 66, 69), "CLASH", False, True),
    "intercept": ((88, 101, 242), "CHAN HO", False, False),
    "enemy_intercept": ((250, 166, 26), "BI CHAN", False, False),
    "free": ((150, 155, 165), "1 CHIEU", True, False),
    "aim": ((150, 155, 165), "NHAM", True, False),
    "incoming": ((200, 90, 90), "DANH BAN", True, False),
    # --- hanh dong dac biet cua ban nhap: E.G.O / Block / Evade ---
    "ego_clash": ((241, 196, 15), "EGO CLASH", False, True),
    "ego": ((241, 196, 15), "EGO 1 CHIEU", True, False),
    "ego_extra": ((241, 196, 15), "EGO +", True, False),     # muc tieu phu cua E.G.O (Atk Weight)
    "block": ((88, 101, 242), "BLOCK", False, True),
    "evade": ((87, 242, 135), "EVADE", False, True),
}
ACTION = {"ego": ((241, 196, 15), "EGO"), "block": ((88, 101, 242), "BLOCK"), "evade": ((87, 242, 135), "EVADE")}  # loai hanh dong -> (mau vien o, nhan)
PRESCRIPT_COL = (80, 170, 255)   # vien/nhan xanh cho Quai la Prescript's Target cua Rien/Don
_FONTS = ("DejaVuSans.ttf", "NotoSans-Regular.ttf", "LiberationSans-Regular.ttf", "arial.ttf", "Arial.ttf")
_BOLD = ("DejaVuSans-Bold.ttf", "NotoSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf")


def _font(size, bold=False):
    for name in (_BOLD if bold else _FONTS):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


def build_edges(ov: dict, plan: dict | None = None) -> list[tuple]:
    edges, seen = [], set()
    enemies = {q["id"]: q for q in ov.get("enemies", [])}
    if plan is None:
        for s in ov.get("mine", []):
            pr, pk = s.get("pair"), s.get("plan_kind")
            if pr and pr.get("kind") in STYLE:
                kind = pr["kind"]
                if kind == "clash" and pk in ACTION:      # o da xep E.G.O/Block/Evade -> ve dung loai
                    kind = "ego_clash" if pk == "ego" else pk
                elif kind == "free" and pk == "ego":
                    kind = "ego"
                edges.append((s["slot"], pr["eid"], pr["slot"], kind))
                seen.add((pr["eid"], pr["slot"]))
            elif s.get("aim_enemy") is not None:
                edges.append((s["slot"], s["aim_enemy"], s.get("aim_slot"), "ego" if pk == "ego" else "aim"))
    else:
        for k, ent in sorted(plan.items()):
            eid, es = ent["eid"], ent.get("eslot")
            q = enemies.get(eid, {})
            if es is None:
                es = next((x["slot"] for x in q.get("slots", []) if x.get("target_is_me") and x.get("target_slot") == k), None)
            x = next((x for x in q.get("slots", []) if x["slot"] == es), None)
            is_clash = bool(x and x.get("target_is_me") and x.get("target_slot") == k)
            ak = ent.get("kind")
            if ak == "ego":
                kind = "ego_clash" if is_clash else "ego"
            elif ak in ("block", "evade"):
                kind = ak if is_clash else "aim"          # thu khong co don nham o nay -> chi nen net dut
            else:
                kind = "clash" if is_clash else "aim"
            edges.append((k, eid, es, kind))
            for eid2 in (ent.get("extra") or []):         # E.G.O nhieu muc tieu (Atk Weight): ve them day phu
                edges.append((k, eid2, None, "ego_extra"))
            if es is not None:
                seen.add((eid, es))
    for q in ov.get("enemies", []):
        for x in q["slots"]:
            if x.get("target_is_me") and x.get("target_slot") is not None and (q["id"], x["slot"]) not in seen:
                edges.append((x["target_slot"], q["id"], x["slot"], "incoming"))
    return edges


def render_png(ov: dict, plan: dict | None = None, title: str = "") -> bytes | None:
    if Image is None:
        return None
    mine, enemies = ov.get("mine", []), ov.get("enemies", [])
    if not mine and not enemies:
        return None
    S = 2                                   # siêu lấy mẫu cho nét mượt
    W, BH, GAP, HH = 940, 50, 12, 26
    LX, LW, RX, RW = 30, 270, 640, 270
    top = 74 if title else 40
    pos_l, pos_r, boxes_r = {}, {}, []
    y = top
    for s in mine:
        pos_l[s["slot"]] = (LX + LW, y + BH // 2)
        y += BH + GAP
    left_end = y
    y = top
    for q in enemies:
        pos_r[(q["id"], None)] = (RX, y + HH // 2)
        boxes_r.append(("head", q, y))
        y += HH + 6
        for x in q["slots"]:
            pos_r[(q["id"], x["slot"])] = (RX, y + BH // 2)
            boxes_r.append(("slot", (q, x), y))
            y += BH + GAP
        y += 8
    H = max(left_end, y) + 80
    im = Image.new("RGB", (W * S, H * S), (30, 31, 34))
    d = ImageDraw.Draw(im)
    f_s, f_b, f_t = _font(13 * S), _font(15 * S, True), _font(20 * S, True)
    sc = lambda *v: tuple(int(i * S) for i in v)

    def text(xy, t, f, fill=(235, 236, 240)):
        d.text(sc(*xy), t, font=f, fill=fill)

    def fit(t, f, maxw):
        t = str(t)
        while len(t) > 1 and d.textlength(t, font=f) > maxw * S:
            t = t[:-2] + "…" if not t.endswith("…") else t[:-2] + "…"
        return t

    if title:
        text((LX, 14), title, f_t)
    text((LX, top - 24), "Thu tu ra don: tren -> duoi (spd cao truoc)", f_s, (170, 174, 184))
    # hộp bên trái
    for s in mine:
        cx, cy = pos_l[s["slot"]]
        y0 = cy - BH // 2
        ak = ((plan or {}).get(s["slot"], {}).get("kind") if plan is not None else s.get("plan_kind"))
        acol, alab = ACTION.get(ak, ((88, 101, 242), ""))
        d.rounded_rectangle(sc(LX, y0, LX + LW, y0 + BH), radius=8 * S, fill=(47, 49, 54), outline=acol, width=2 * S)
        text((LX + 10, y0 + 6), f"#{mine.index(s) + 1}  Slot {s['slot'] + 1}   spd {s.get('speed', '?')}", f_b)
        if alab:   # nhan loai hanh dong o goc phai hop
            tw = d.textlength(alab, font=f_s) / S
            text((LX + LW - tw - 10, y0 + 8), alab, f_s, acol)
        sk = (plan or {}).get(s["slot"], {}).get("skill") if plan is not None else s.get("plan")
        if plan is not None and ak in ACTION:
            sk = {"ego": "E.G.O", "block": "Block (Guard)", "evade": "Evade"}[ak]
        text((LX + 10, y0 + 27), fit(sk or "(chua xep)", f_s, LW - 20), f_s, (170, 174, 184))
    # hộp bên phải
    for kind, obj, y0 in boxes_r:
        if kind == "head":
            q = obj
            tag = "  [TARGET]" if q.get("prescript_target") else ""
            pb = q.get("prescript_by") or []
            plab = ("PRESCRIPT " + "+".join(pb).upper()) if pb else ""   # Rien/Don nao dang lay Quai nay lam Prescript's Target
            ptw = (d.textlength(plab, font=f_s) / S + 8) if plab else 0
            text((RX, y0 + 3), fit(f"Q{q['id']} {q.get('name', '')}{tag}", f_b, RW - ptw), f_b, (255, 215, 120))
            if plab:
                text((RX + RW - ptw + 8, y0 + 5), plab, f_s, PRESCRIPT_COL)
        else:
            q, x = obj
            d.rounded_rectangle(sc(RX, y0, RX + RW, y0 + BH), radius=8 * S, fill=(47, 49, 54),
                                outline=(PRESCRIPT_COL if q.get("prescript_by") else (237, 66, 69)), width=2 * S)
            text((RX + 10, y0 + 6), f"Q{q['id']}.Slot {x['slot'] + 1}   spd {x.get('speed', '?')}", f_b)
            tg = ""
            if x.get("target_name"):
                tg = f" -> {'YOU' if x.get('target_is_me') else x['target_name']}" + (f" S{x['target_slot'] + 1}" if x.get("target_slot") is not None else "")
            text((RX + 10, y0 + 27), fit(f"{x.get('type') or '?'}{tg}", f_s, RW - 20), f_s, (170, 174, 184))

    def arrow(p, q, col, w):   # đầu mũi tên tại q
        import math
        a = math.atan2(q[1] - p[1], q[0] - p[0])
        L = 11
        pts = [q, (q[0] - L * math.cos(a - 0.45), q[1] - L * math.sin(a - 0.45)),
               (q[0] - L * math.cos(a + 0.45), q[1] - L * math.sin(a + 0.45))]
        d.polygon([(x * S, y * S) for x, y in pts], fill=col)

    def line(p, q, col, dashed):
        import math
        n = max(1, int(math.dist(p, q) // 12)) if dashed else 1
        for i in range(n):
            if dashed and i % 2:
                continue
            a = (p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n)
            b = (p[0] + (q[0] - p[0]) * (i + 1) / n, p[1] + (q[1] - p[1]) * (i + 1) / n)
            d.line([a[0] * S, a[1] * S, b[0] * S, b[1] * S], fill=col, width=4 * S)

    edges = build_edges(ov, plan)
    labels = []
    for k, eid, es, kind in edges:
        if k not in pos_l:
            continue
        p = pos_l[k]
        q = pos_r.get((eid, es)) or pos_r.get((eid, None))
        if q is None:
            continue
        col, lab, dashed, both = STYLE[kind]
        p2, q2 = (p[0] + 2, p[1]), (q[0] - 2, q[1])
        line(p2, q2, col, dashed)
        if kind in ("incoming", "enemy_intercept"):
            arrow(q2, p2, col, 4)
        else:
            arrow(p2, q2, col, 4)
            if both:
                arrow(q2, p2, col, 4)
        t = (0.3, 0.5, 0.7)[len(labels) % 3]   # so le nhãn cho đỡ chồng nhau
        labels.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, lab, col))
    for mx, my, lab, col in labels:
        tw = d.textlength(lab, font=f_s) / S
        d.rounded_rectangle(sc(mx - tw / 2 - 6, my - 10, mx + tw / 2 + 6, my + 10), radius=6 * S, fill=(30, 31, 34), outline=col, width=S)
        text((mx - tw / 2, my - 8), lab, f_s, col)
    # chú giải
    for row, kinds in ((H - 52, ("clash", "intercept", "enemy_intercept", "free", "incoming")),
                       (H - 26, ("ego_clash", "ego", "block", "evade"))):
        lx = LX
        for kind in kinds:
            col, lab, dashed, _ = STYLE[kind]
            d.line(sc(lx, row, lx + 26, row), fill=col, width=4 * S)
            text((lx + 32, row - 8), lab, f_s, (190, 194, 204))
            lx += 32 + int(d.textlength(lab, font=f_s) / S) + 28
    out = io.BytesIO()
    im.resize((W, H), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()