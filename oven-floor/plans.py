"""Oven floor platform - construction plan set (floor only).
Generates to-scale SVG sheets, an A3 print HTML, a cutting-list CSV and JSON for the web page.
All dimensions in mm. x = along the oven from the door line (outside face of the front wall panel),
y = across from the oven centreline, z = up from the slab (top of shims).
"""
import json, math, os, sys, csv

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- geometry: shared with the parts database and the 3D model
from geom import *
import parts as _parts
FR = []
RAILS = VR
_DB = _parts.build()
_SCHED = _parts.schedules(_DB)

STYLE = """
.o{stroke:var(--ink);fill:none}.steel{fill:var(--steel);stroke:var(--ink)}.pur{fill:var(--steel2);stroke:var(--ink)}
.galv{fill:var(--galv);stroke:var(--ink)}.wool{fill:var(--wool);stroke:var(--ink)}.blk{fill:var(--board);stroke:var(--ink)}
.rail{fill:var(--accent);stroke:var(--ink)}.slab{fill:var(--slab);stroke:var(--ink)}.bg{fill:var(--card);stroke:var(--ink)}
.gh{fill:none;stroke:var(--ink);stroke-dasharray:6 4;opacity:.65}.hid{fill:none;stroke:var(--ink);stroke-dasharray:2 2;opacity:.7}
.cl{fill:none;stroke:var(--dim);stroke-dasharray:14 3 2 3;opacity:.8}
.dim{stroke:var(--dim);fill:none}.dt{fill:var(--dim);font-family:var(--mono)}.t{fill:var(--ink);font-family:var(--mono)}
.tb{fill:var(--ink);font-family:var(--mono);font-weight:700}.ta{fill:var(--accent);font-family:var(--mono);font-weight:700}
.bal{fill:var(--card);stroke:var(--ink)}
rect,line,path,polygon,polyline,circle{vector-effect:non-scaling-stroke;stroke-width:.7}
.k{stroke-width:1.4}.n{stroke-width:.4}
"""
PRINT_VARS = ":root{--ink:#111;--steel:#9aa3aa;--steel2:#cfd5d9;--galv:#e9edf0;--wool:#f3df9a;--board:#f6f1e4;--accent:#d2452a;--slab:#e2e2dc;--card:#fff;--dim:#1f5f86;--mono:'DejaVu Sans Mono','Liberation Mono',monospace}"


class D:
    """One drawing. sc = scale denominator; text sizes are given in paper mm."""
    def __init__(s, sc):
        s.sc, s.e = sc, []
    def f(s, mm):
        return mm * s.sc
    def rect(s, x0, y0, x1, y1, c):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1))
        s.e.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1-x0:.1f}" height="{y1-y0:.1f}" class="{c}"/>')
    def poly(s, pts, c, closed=True):
        s.e.append(f'<{"polygon" if closed else "polyline"} points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" class="{c}"/>')
    def line(s, x0, y0, x1, y1, c="o"):
        s.e.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" class="{c}"/>')
    def circ(s, x, y, r, c="o"):
        s.e.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" class="{c}"/>')
    def text(s, x, y, txt, mm=2.5, c="t", a="start", rot=None):
        r = f' transform="rotate({rot} {x:.1f} {y:.1f})"' if rot is not None else ""
        s.e.append(f'<text x="{x:.1f}" y="{y:.1f}" class="{c}" font-size="{s.f(mm):.1f}" text-anchor="{a}" stroke="var(--card)" stroke-width="{s.f(0.3):.1f}" stroke-linejoin="round" paint-order="stroke"{r}>{txt}</text>')
    def hdim(s, x0, x1, y, txt=None, mm=2.3, ext=None):
        t = s.f(0.9)
        s.line(x0, y, x1, y, "dim n")
        for x in (x0, x1):
            s.line(x - t, y + t, x + t, y - t, "dim")
            if ext is not None:
                s.line(x, ext, x, y, "dim n")
        s.text((x0 + x1) / 2, y - s.f(0.8), txt if txt is not None else f"{abs(x1-x0):.0f}", mm, "dt", "middle")
    def vdim(s, x, y0, y1, txt=None, mm=2.3, ext=None):
        t = s.f(0.9)
        s.line(x, y0, x, y1, "dim n")
        for y in (y0, y1):
            s.line(x - t, y + t, x + t, y - t, "dim")
            if ext is not None:
                s.line(ext, y, x, y, "dim n")
        s.text(x - s.f(0.8), (y0 + y1) / 2, txt if txt is not None else f"{abs(y1-y0):.0f}", mm, "dt", "middle", rot=-90)
    def lead(s, px, py, tx, ty, txt, mm=2.5, a="start", c="t"):
        s.line(px, py, tx, ty, "o n"); s.circ(px, py, s.f(0.35), "steel")
        lines = txt.split("|")
        for i, l in enumerate(lines):
            s.text(tx + (s.f(0.8) if a == "start" else -s.f(0.8)), ty + s.f(0.9) + i * s.f(mm * 1.25), l, mm, c, a)
    def svg(s, vb, title):
        x0, y0, w, h = vb
        return {"vb": vb, "sc": s.sc, "title": title, "wmm": w / s.sc, "hmm": h / s.sc,
                "body": "\n".join(s.e)}


def render(d, cls="", style_attr=""):
    x0, y0, w, h = d["vb"]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" class="pl {cls}" '
            f'{style_attr} role="img" aria-label="{d["title"]}"><title>{d["title"]}</title>{d["body"]}</svg>')


# ---------------------------------------------------------------- plans (x right, y up -> svg y = -y)
def cpts(b, h, t, lip, d=1):
    return [(0, 0), (b * d, 0), (b * d, lip), ((b - t) * d, lip), ((b - t) * d, t), (t * d, t), (t * d, h - t), ((b - t) * d, h - t),
            ((b - t) * d, h - lip), (b * d, h - lip), (b * d, h), (0, h)]


def plan_base(d, outline=True):
    if outline:
        d.rect(0, -1950, 11100, 1950, "gh")
        d.rect(XT, -2150, X1, 2150, "gh")
    d.line(X0 - 300, 0, X1 + 300, 0, "cl n")


def _anchor_tabs():
    out = []
    for c in (-BEAM_C, BEAM_C):
        s = 1 if c > 0 else -1
        tip = c - s * HB["b"] / 2
        for i in ANCHOR_BAYS:
            xm = PFCX[i] + PFC["b"] + (PFCX[i + 1] - PFCX[i] - PFC["b"]) / 2
            out.append((xm, tip, s))
    return out


def plan_frame():
    d = D(40)
    plan_base(d)
    for c in (-BEAM_C, BEAM_C):
        d.rect(X0, -(c - 62.5), X1, -(c + 62.5), "steel"); d.line(X0, -c, X1, -c, "o n")
    web_in = BEAM_C - HB["tw"] / 2
    for i, (x, dd) in enumerate(zip(PFCX, PFC_DIR)):
        a, b = sorted((x, x + dd * PFC["b"]))
        d.rect(a, -PFC_HALF, b, PFC_HALF, "pur")
        xi = x + dd * PFC["tw"]
        for sg in (-1, 1):
            wi = sg * web_in
            d.rect(xi, -(wi - sg * CLEAT["a"]), xi + dd * CLEAT["t"], -wi, "rail n")
            d.rect(xi, -(wi - sg * CLEAT["t"]), xi + dd * CLEAT["b"], -wi, "rail n")
        d.text((a + b) / 2, EDGE + d.f(3.2 if i % 2 else 5.6), f"C{i+1}", 1.9, "tb", "middle")
    for xm, tip, s in _anchor_tabs():
        d.rect(xm - ANCHOR_TAB["x"] / 2, -tip, xm + ANCHOR_TAB["x"] / 2, -(tip - s * ANCHOR_TAB["y"]), "rail")
        d.circ(xm, -(tip - s * ANCHOR_TAB["hole_in"]), 9, "o k")
    top = -EDGE - d.f(6)
    d.hdim(X0, PFCX[1], top, "600", ext=-EDGE); d.hdim(PFCX[1], X1, top, "19 MORE SPACES AT 600 = 11400")
    d.hdim(X0, X1, top - d.f(6), "12000 I-BEAMS")
    r = X1 + d.f(7)
    d.vdim(r, -PFC_HALF, PFC_HALF, f"{2*PFC_HALF:.0f} PFC CUT LENGTH", ext=X1)
    d.vdim(r + d.f(6), -EDGE, EDGE, "4350 OUT TO OUT OF BEAMS", ext=X1)
    d.vdim(X0 - d.f(5), -BEAM_C, BEAM_C, "4225 BEAM CENTRES", ext=X0)
    d.text(X0 - d.f(11), 0, "DOOR END", 2.6, "tb", "middle", rot=-90)
    d.lead(PFCX[7] + 32, 900, PFCX[7] + 300, 1300, "125 PFC cross member, toes to the rear, 21 off (C1-C21).|C21 turned round so its back is flush with the beam ends", 2.2)
    d.lead(PFCX[4] + 40, -(web_in - 60), PFCX[4] + 300, -1500, f"End cleat inside the channel: 150 x 90 x 8 angle, {CLEAT['L']} long. 2 x M12 to the PFC web, 2 x M12 to the beam web", 2.2)
    xm, tip, s = _anchor_tabs()[3]
    d.lead(xm, -(tip - s * 40), 6300, -EDGE - d.f(3), "Anchor tab 100 x 80 x 10 welded to the beam's inner flange tip: 7 per beam, M12 chemical anchor", 2.2)
    d.lead(9000, BEAM_C, 8200, 1700, "125 x 125 I-beam (existing)", 2.2, "end")
    return d.svg((X0 - d.f(16), -EDGE - d.f(16), (X1 - X0) + d.f(34), 2 * EDGE + d.f(26)), "Base frame plan")


def plan_sheet():
    d = D(40)
    plan_base(d, False)
    for j, (ya, yb) in enumerate(SHEET_ROWS):
        for (xa, xe) in SHEET_COLS:
            d.rect(xa, -ya, xe, -yb, "galv")
    for x, dd in zip(PFCX, PFC_DIR):
        d.line(x + dd * 32.5, -EDGE, x + dd * 32.5, EDGE, "hid n")
    for w, dr, xa, xb, nm, g in LONG:
        a, b = sorted((w, w + dr * PB))
        d.rect(xa, -a, xb, -b, "hid")
    top = -EDGE - d.f(6)
    d.hdim(X0, SHEET_COLS[0][0], top, f"{SHEET_COLS[0][0]-X0:g}", ext=-EDGE)
    for (xa, xe) in SHEET_COLS:
        d.hdim(xa, xe, top, f"{xe - xa:g}", ext=-EDGE)
    r = X1 + d.f(6)
    for (ya, yb) in SHEET_ROWS:
        w = yb - ya
        d.vdim(r, -ya, -yb, f"{w:g}" + ("" if w == 1250 else " CUT"), 2.0, ext=X1)
    d.lead(SHEET_COLS[1][0], 600, SHEET_COLS[1][0] + 400, 880, "End joints on the middle of the C6, C11, C16 flanges. A screw row each side", 2.2)
    d.lead(5000, -(SHEET_ROWS[0][1] - 20), 5400, -560, "Side laps 40, all clear of the purlin strips (dashed). Stitch at 300", 2.2)
    d.lead(8000, -1800, 8300, -1560, f"1.2 galv sheet 1250 x 3000: {_SCHED['ORDER'][10][1]} sheets, 6 full, the rest cut", 2.2)
    d.lead(X0 + 10, 0, X0 + 600, 420, "First sheet starts on the C1 flange centre", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(10), (X1 - X0) + d.f(26), 2 * EDGE + d.f(16)), "Sheet layout plan")


def plan_purlins():
    d = D(40)
    plan_base(d, True)
    d.rect(X0, -EDGE, X1, EDGE, "galv n")
    for x, dd in zip(PFCX, PFC_DIR):
        d.line(x + dd * 32.5, -EDGE, x + dd * 32.5, EDGE, "hid n")
    for w, dr, xa, xb, nm, g in LONG:
        d.rect(xa, -w, xb, -(w + dr * PB), "pur"); d.line(xa, -w, xb, -w, "o k")
    for x, dr, i0, i1, nm in NOG:
        for a, b in zip(WEBS[i0:i1], WEBS[i0 + 1:i1 + 1]):
            d.rect(x, -(a + 3), x + dr * PB, -(b - 3), "steel"); d.line(x, -(a + 3), x, -(b - 3), "o k")
    top = -EDGE - d.f(6)
    d.hdim(X0, XT, top, "500", ext=-EDGE); d.hdim(XT, 0, top, "200"); d.hdim(0, 11100, top, "11100 WALL NOGGIN TO WALL NOGGIN (WEB TO WEB)"); d.hdim(11100, X1, top, "200", ext=-EDGE)
    d.hdim(X0, X1, top - d.f(6), "12000 RAIL PURLINS")
    r = X1 + d.f(7)
    for a, b in zip(WEBS[:-1], WEBS[1:]):
        d.vdim(r, -a, -b, None, 2.0, ext=X1)
    d.text(r + d.f(4), 0, "WEB TO WEB. RAIL LINES ARE A HOLD POINT (NOTE 2)", 2.1, "ta", "middle", rot=-90)
    d.lead(3000, 1200, 3300, 1560, "Rail purlin C20024, web on the rail line, 12 000 long (4 off)", 2.2)
    d.lead(6000, 1950, 6300, 2330, "Wall purlin C20019, web under the outside face of the wall (2 off)", 2.2)
    d.lead(8500, -EDGE, 8200, -2330, "Edge purlin C20019, web flush with the platform edge, M10 to the beam flange in each bay (2 off)", 2.2, "end")
    d.lead(40, -700, 500, -640, "Noggins C20019 between webs, coped where they meet an open C, cleated each end", 2.2)
    d.lead(PFCX[1] + 32, -1200, 900, -1560, "Rail and wall purlins: tight M12 at C2 only.|14 x 40 slots at every other PFC", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(16), (X1 - X0) + d.f(30), 2 * EDGE + d.f(28)), "Purlin frame plan")


def plan_pans():
    d = D(40)
    plan_base(d)
    d.rect(XT, -EDGE, X1, EDGE, "wool n")
    for w, dr, xa, xb, nm, g in LONG:
        d.rect(xa, -w, xb, -(w + dr * PB), "pur n")
    joints = [PANX0, PANX0 + 3000, PANX0 + 5950, PANX0 + 8900, PANX1]
    for y0, y1 in PANS:
        d.rect(PANX0, -y0, PANX1, -y1, "galv")
        for j in joints[1:-1]:
            d.line(j, -y0, j, -y1, "o"); d.line(j - 50, -y0, j - 50, -y1, "hid n")
    for ya, yb in CHQ:
        d.rect(CHQ_X[0], -ya, CHQ_X[1], -yb, "pur")
    d.lead(-450, 700, -200, 1560, "6 mm chequer plate infill on the apron (S9)", 2.2)
    for c in RAILS:
        h = BASE_W / 2
        d.rect(HOT0, -(c - h), HOT1, -(c + h), "steel"); d.rect(COLD0, -(c - h), COLD1, -(c + h), "steel")
        d.rect(HOT0, -(c - 12), HOT_RAIL1, -(c + 12), "rail"); d.rect(COLD0, -(c - 12), COLD1, -(c + 12), "rail")
        d.rect(STOP["x"], -(c - STOP["L"] / 2), STOP["x"] + STOP["leg"], -(c + STOP["L"] / 2), "o k")
    top = -EDGE - d.f(6)
    for a, b_ in zip(joints[:-1], joints[1:]):
        d.hdim(a, b_, top, f"{b_ - a + (0 if a == PANX0 else 50):.0f} SHEET", ext=-EDGE)
    d.hdim(HOT0, HOT1, top - d.f(6), f"{HOT1 - HOT0:.0f} HOT BASE PLATE (RAIL {HOT_RAIL1 - HOT0:.0f})"); d.hdim(COLD0, COLD1, top - d.f(6), f"{COLD1 - COLD0:.0f}")
    r = X1 + d.f(6)
    for (y0, y1) in PANS:
        w = y1 - y0
        nm = f"OUTER {w:.0f} + {PAN_UP} UP" if abs(y0) > 1800 or abs(y1) > 1800 else f"{w:.0f}"
        d.vdim(r, -y0, -y1, nm, 1.9, ext=PANX1)
    d.lead(600, -200, 1500, -640, f"V rail (50 x 50 x 6 angle, apex up) on {BASE_W} x {BASE_T} base plate, all four rail lines: y = +/-200 and +/-1200", 2.2)
    d.lead(4, 200, 420, 700, "15 gap at the door line. Rails and base plates cut 45 deg in plan, set cold", 2.2)
    d.lead(STOP["x"] + 50, 1200, HOT1 - 600, 1620, "End stop welded across the base plate", 2.2, "end")
    d.lead(PANX0 + 2975, 700, PANX0 + 3300, 430, "End laps 50, door-end sheet on top, not fixed together", 2.2)
    return d.svg((X0 - d.f(8), -EDGE - d.f(16), (X1 - X0) + d.f(30), 2 * EDGE + d.f(22)), "Floor pans and rails plan")


# ---------------------------------------------------------------- section across (y right, z up)
def Zs(z):
    return -z


def sect(d, ghost=True, fix=False):
    d.rect(-2450, Zs(0), 2450, Zs(-160), "slab")
    d.rect(-PFC_HALF, Zs(0), PFC_HALF, Zs(Z_B), "pur")
    d.line(-PFC_HALF, Zs(PFC["tf"]), PFC_HALF, Zs(PFC["tf"]), "o n"); d.line(-PFC_HALF, Zs(Z_B - PFC["tf"]), PFC_HALF, Zs(Z_B - PFC["tf"]), "o n")
    for c in (-BEAM_C, BEAM_C):
        a, tw, tf = HB["b"] / 2, HB["tw"] / 2, HB["tf"]
        d.poly([(c - a, Zs(0)), (c + a, Zs(0)), (c + a, Zs(tf)), (c + tw, Zs(tf)), (c + tw, Zs(Z_B - tf)), (c + a, Zs(Z_B - tf)),
                (c + a, Zs(Z_B)), (c - a, Zs(Z_B)), (c - a, Zs(Z_B - tf)), (c - tw, Zs(Z_B - tf)), (c - tw, Zs(tf)), (c - a, Zs(tf))], "steel")
        s_ = 1 if c > 0 else -1
        wi = c - s_ * tw
        d.rect(wi, Zs(CLEAT["z0"]), wi - s_ * CLEAT["a"], Zs(CLEAT["z0"] + CLEAT["L"]), "hid")
    d.rect(-EDGE, Zs(Z_B), EDGE, Zs(Z_S), "galv k")
    d.rect(-EDGE + 3, Zs(Z_S), EDGE - 3, Zs(Z_S + 200), "wool")
    for w, dr, xa, xb, nm, t in LONG:
        d.poly([(w + py, Zs(Z_S + pz)) for py, pz in cpts(PB, PD, max(t, 2), PL, dr)], "steel")
        if fix and nm in ("rail", "wall"):
            a = w + dr * PB_BOLT_Y
            d.rect(a - 6, Zs(Z_B - 30), a + 6, Zs(Z_S + t + 10), "steel n")
            d.rect(a - 15, Zs(Z_S + t), a + 15, Zs(Z_S + t + 3), "steel n")
            d.rect(a - 10, Zs(Z_B - PFC["tf"] - 15), a + 10, Zs(Z_B - PFC["tf"]), "steel n")
        if fix and nm == "edge":
            a = w + dr * EDGE_BOLT_Y
            d.rect(a - 5, Zs(Z_B - HB["tf"] - 14), a + 5, Zs(Z_S + t + 8), "steel n")
    for y0, y1 in PANS:
        d.rect(y0, Zs(Z_P), y1, Zs(Z_PAN), "galv k")
    for sg in (-1, 1):
        a, b = sorted((sg * 1894, sg * 1897)); d.rect(a, Zs(Z_PAN), b, Zs(Z_P + PAN_UP), "galv")
    for c in RAILS:
        h = BASE_W / 2
        d.rect(c - h, Zs(Z_PLB), c + h, Zs(Z_PLT), "steel")
        d.poly([(c - 35.4, Zs(Z_PLT)), (c, Zs(Z_V)), (c + 35.4, Zs(Z_PLT)), (c + 27, Zs(Z_PLT)), (c, Zs(Z_V - 8.5)), (c - 27, Zs(Z_PLT))], "rail")
        if fix:
            dr = [l[1] for l in LONG if l[0] == c][0]
            a = c + dr * BASE_BOLT_Y
            d.rect(a - 5, Zs(Z_P - 16), a + 5, Zs(Z_PLT + 6.4), "steel n"); d.rect(a - 12, Zs(Z_P + RIVNUT_HEAD), a + 12, Zs(Z_PLB), "steel n")
            d.rect(a - 9.5, Zs(Z_P), a + 9.5, Zs(Z_P + RIVNUT_HEAD), "steel n")
    if ghost:
        for sg in (-1, 1):
            a, b = sorted((sg * 1900, sg * 1950)); d.rect(a, Zs(Z_P), b, Zs(820), "gh")
            a, b = sorted((sg * 1950, sg * 2150)); d.rect(a, Zs(Z_P), b, Zs(820), "gh")


def section_aa():
    d = D(20)
    sect(d)
    b = Zs(-160) + d.f(7)
    d.hdim(-EDGE, EDGE, b + d.f(6), "4350 PLATFORM", ext=Zs(0))
    for a, c in zip(WEBS[:-1], WEBS[1:]):
        d.hdim(a, c, b, None, ext=Zs(-160))
    d.text(0, b + d.f(3.2), "PURLIN WEBS", 2.0, "dt", "middle")
    d.hdim(-1897, 1897, Zs(700), "3794 BETWEEN PAN UPSTANDS (3800 INTERNAL)", ext=Zs(Z_P + 90))
    lv = [(0, "0 SLAB / SHIMS"), (Z_B, f"{Z_B:.0f} TOP OF BEAMS AND PFC"), (Z_P, f"{Z_P:.0f} TOP OF PURLINS"), (Z_PAN, f"{Z_PAN:.0f} FLOOR (TOP OF PANS)"),
          (Z_V, f"{Z_V:.0f} TOP OF V RAILS")]
    x = 2450 + d.f(4)
    for i, (z, t) in enumerate(lv):
        ty = Zs(-60 + i * 120)
        d.line(2200 if z <= Z_B else (2180 if z < Z_PAN + 5 and z > Z_B else 1260), Zs(z), x, Zs(z), "dim n"); d.line(x, Zs(z), x + d.f(3), ty, "dim n")
        d.text(x + d.f(4), ty + d.f(0.8), t, 2.2, "dt")
    d.lead(-1200, Zs(Z_V), -1500, Zs(560), "V rail|y = -1200", 2.3, "end"); d.lead(-200, Zs(Z_V), -520, Zs(560), "V rail|y = -200", 2.3, "end")
    d.lead(200, Zs(Z_V), 330, Zs(560), "V rail|y = +200", 2.3); d.lead(1200, Zs(Z_V), 1330, Zs(560), "V rail|y = +1200", 2.3)
    d.lead(700, Zs(230), 620, Zs(-520), "Rockwool 2 x 100 between purlins", 2.3, "end"); d.lead(-700, Zs(Z_PAN), -760, Zs(480), "Loose floor pan 3.0 galv", 2.3, "end")
    d.lead(-1500, Zs(60), -1560, Zs(-520), "125 PFC cross member (section on a PFC)", 2.3)
    d.lead(1975, Zs(600), 2120, Zs(790), "Oven wall and outer insulation|(later, shown dashed)", 2.3)
    return d.svg((-2450 - d.f(8), Zs(820) - d.f(4), 4900 + d.f(62), 820 + 160 + d.f(26)), "Section A-A across the floor")


def detail_wall():
    d = D(5)
    sect(d, True, True)
    # anchor tab (between PFCs, behind the section plane)
    tip = BEAM_C - HB["b"] / 2
    d.rect(tip - ANCHOR_TAB["y"], Zs(0), tip, Zs(ANCHOR_TAB["t"]), "hid")
    d.rect(tip - ANCHOR_TAB["hole_in"] - 6, Zs(-110), tip - ANCHOR_TAB["hole_in"] + 6, Zs(ANCHOR_TAB["t"] + 14), "hid")
    d.vdim(1700, Zs(Z_S), Zs(Z_P), "203 PURLIN", ext=1780); d.vdim(1700, Zs(0), Zs(Z_B), "125", ext=1780)
    d.hdim(1950, EDGE, Zs(430), "225"); d.hdim(1874, 1950, Zs(470), "76")
    R = 2230
    d.lead(1948, Zs(250), R, Zs(290), "Wall purlin C20019, web under the|outside face of the wall panel", 2.4)
    d.lead(EDGE - 2, Zs(220), R, Zs(225), "Edge purlin C20019 closes the box", 2.4)
    d.lead(2060, Zs(250), R, Zs(170), "Rockwool under the outer insulation", 2.4)
    d.lead(1950 - 40, Zs(200), 1700, Zs(300), "Soft wool roll inside each C", 2.4, "end")
    d.lead(EDGE - EDGE_BOLT_Y, Zs(Z_S + 4), R, Zs(115), "M10 x 40, edge purlin to beam flange,|one per bay, nut from outside", 2.4)
    d.lead(tip - ANCHOR_TAB["hole_in"], Zs(-60), 1700, Zs(-80), "Anchor tab and M12 anchor (between|PFCs, dashed): drill before sheeting", 2.4, "end")
    d.lead(1950 + PB_BOLT_Y * -1, Zs(Z_S + 4), 1700, Zs(60), "M12 x 40 into PFC flange,|30 OD washer, 14 x 40 slot", 2.4, "end")
    d.lead(BEAM_C - 70, Zs(50), 1700, Zs(10), "End cleat inside the PFC (dashed)", 2.4, "end")
    d.lead(1895, Zs(Z_P + 60), 1700, Zs(520), "Pan upstand 80", 2.4, "end")
    d.lead(1600, Zs(Z_PAN), 1700, Zs(420), "Loose pan", 2.4, "end")
    d.lead(1500, Zs(Z_S), 1700, Zs(180), "1.2 sheet", 2.4, "end")
    return d.svg((1330, Zs(560), 1390, 560 + 170), "Detail 1 - wall base and platform edge")


def detail_rail(c, name):
    d = D(3)
    sect(d, False, True)
    dr = [l[1] for l in LONG if l[0] == c][0]
    h = BASE_W / 2
    d.hdim(c - h, c + h, Zs(430), f"{BASE_W} BASE PLATE")
    d.hdim(c, c + dr * BASE_BOLT_Y, Zs(395), f"{BASE_BOLT_Y}")
    d.vdim(c - 190, Zs(Z_S), Zs(Z_P), "203", ext=c - 10)
    R = c + 215
    d.lead(c + 5, Zs(Z_V - 6), R, Zs(440), "50 x 50 x 6 angle, apex up,|stitch welded to base plate", 2.4)
    d.lead(c - 60, Zs(Z_PLT - 5), R, Zs(380), f"{BASE_W} x {BASE_T} base plate, centred on the purlin web", 2.4)
    d.lead(c + dr * BASE_BOLT_Y, Zs(Z_PLB - 2), R, Zs(310), f"M10 x 35 into a rivnut in the purlin flange,|{BASE_BOLT_Y} off the rail line, flange side only,|50 from each plate end, then 500 max.|4 mm spacer: the pan edge slides under", 2.4)
    d.lead(c + 1, Zs(230), R, Zs(240), "Rail purlin C20024. Wheel load goes|straight down the web", 2.4)
    d.lead(c + dr * PB_BOLT_Y, Zs(Z_S + 6), R, Zs(185), "M12 to PFC flange through the sheet.|14 x 40 slot in the purlin (tight at C2 only)", 2.4)
    d.lead(c + 100, Zs(60), R, Zs(75), "125 PFC cross member every 600", 2.4)
    d.lead(c - 120, Zs(Z_PAN), c - 150, Zs(460), "Loose pan", 2.4, "end")
    d.lead(c + dr * 40, Zs(180), R, Zs(20), "Soft wool roll packed inside the C", 2.4)
    d.lead(c + 150, Zs(150), R, Zs(-35), "Rigid rockwool slab 2 x 100, cut square to the lips", 2.4)
    return d.svg((c - 330, Zs(520), 920, 520 + 110), name)


def detail_door():
    d = D(6)
    xa, xb = -800, 800
    d.rect(xa, Zs(0), xb, Zs(-140), "slab")
    for x in PFCX:
        if xa <= x < xb:
            d.poly([(x + px, Zs(pz)) for px, pz in [(0, 0), (65, 0), (65, 7.5), (4.7, 7.5), (4.7, 117.5), (65, 117.5), (65, 125), (0, 125)]], "steel")
    d.rect(xa, Zs(Z_B), xb, Zs(Z_S), "galv k")
    d.rect(XT, Zs(Z_S), xb, Zs(Z_S + 200), "wool")
    d.rect(xa, Zs(Z_S), xb, Zs(Z_P), "pur"); d.line(xa, Zs(Z_S + 3), xb, Zs(Z_S + 3), "o n"); d.line(xa, Zs(Z_P - 3), xb, Zs(Z_P - 3), "o n")
    for x, dr in ((XT, 1), (0, 1), (-450, 1)):
        d.poly([(x + px, Zs(Z_S + pz)) for px, pz in cpts(PB, PD, 2, PL, dr)], "hid")
    d.rect(HOT0, Zs(Z_PLB), xb, Zs(Z_PLT), "steel"); d.rect(HOT0, Zs(Z_PLT), xb, Zs(Z_V), "rail")
    d.rect(COLD0, Zs(Z_PLB), COLD1, Zs(Z_PLT), "steel"); d.rect(COLD0, Zs(Z_PLT), COLD1, Zs(Z_V), "rail")
    d.rect(CHQ_X[0], Zs(Z_P), CHQ_X[1], Zs(Z_P + 6), "hid")
    d.rect(PANX0, Zs(Z_P), xb, Zs(Z_PAN), "hid")
    for x in (PFCX[1] + 32.5, PFCX[2] + 32.5):
        d.rect(x - 6, Zs(Z_B - 30), x + 6, Zs(Z_S + 12), "steel n")
    d.rect(-200, Zs(Z_V + 15), 50, Zs(800), "gh"); d.line(0, Zs(Z_V + 15), 0, Zs(800), "gh")
    d.text(-190, Zs(730), "DOOR (CLOSED), 50 PANEL + 200 ADDED", 2.3)
    d.text(-700, Zs(620), "OUTSIDE (COLD)", 3, "tb"); d.text(300, Zs(620), "INSIDE OVEN (HOT)", 3, "tb")
    d.hdim(COLD1, HOT0, Zs(Z_V + 50), "15", ext=Zs(Z_V))
    b = Zs(-140) + d.f(6)
    d.hdim(-700, -100, b, "600", ext=Zs(0)); d.hdim(-100, 500, b, "600", ext=Zs(0)); d.hdim(-100, 0, b + d.f(5), "100 TO DOOR LINE", ext=Zs(0))
    d.lead(-560, Zs(230), -760, Zs(520), "Rail purlin runs straight through the door line,|12 000 in one length", 2.3)
    d.lead(PFCX[1] + 32.5, Zs(Z_S + 8), -330, Zs(-250), "Tight M12 at C2: the fixed point.|Purlin grows toward the rear from here", 2.3, "end")
    d.lead(PFCX[2] + 32.5, Zs(Z_S + 8), 380, Zs(-250), "14 x 40 slot, nut snug, at every PFC except C2", 2.3)
    d.lead(-170, Zs(250), -330, Zs(450), "Front closer noggin (dashed, behind)", 2.3, "end")
    d.lead(40, Zs(280), 250, Zs(520), "Noggin under the front wall and doorway", 2.3)
    d.lead(300, Zs(Z_PLT + 10), 420, Zs(450), "Hot rail starts 12 inside the door line", 2.3)
    d.lead(-400, Zs(Z_P + 3), -770, Zs(395), "Chequer plate on the apron (dashed)", 2.3)
    return d.svg((xa - d.f(4), Zs(800) - d.f(3), xb - xa + d.f(10), 800 + 140 + d.f(32)), "Detail 3 - door threshold, long section on a rail purlin")


def fab():
    d = D(6)
    # PFC end cleat (plan view)
    x = 0
    L = CLEAT["L"]
    d.rect(x, 0, x + 6.5, 260, "steel")
    d.poly([(x + 6.5, 100), (x + 156.5, 100), (x + 156.5, 108), (x + 14.5, 108), (x + 14.5, 190), (x + 6.5, 190)], "rail")
    d.rect(x + 70.5, 108, x + 330, 113, "pur")
    for bx_ in (x + 6.5 + CLEAT_PFC_BOLTS[0], x + 6.5 + CLEAT_PFC_BOLTS[1]):
        d.circ(bx_, 104, 6, "o k")
    d.circ(x + 10.5, 108 + CLEAT_BEAM_GAUGE, 6, "o k")
    d.text(x + 180, 150, "PFC", 2.2, "tb"); d.text(x - 10, 40, "BEAM WEB", 2.0, "t")
    d.hdim(x + 6.5, x + 70.5, 230, "64")
    d.text(x - 20, 330, f"PFC END CLEAT - 42 off, {L} long", 2.6, "tb")
    d.text(x - 20, 370, f"150 x 90 x 8 angle, {L} long, inside the", 2.2); d.text(x - 20, 400, f"channel. 2 x M12 in the 150 leg at {CLEAT_PFC_BOLTS[0]} and {CLEAT_PFC_BOLTS[1]}", 2.2)
    d.text(x - 20, 430, f"from the beam web; 2 x M12 in the 90 leg at gauge {CLEAT_BEAM_GAUGE},", 2.2)
    d.text(x - 20, 460, f"40 apart vertically. {L} long clears the root fillets.", 2.2)
    # slotted hole
    x = 560
    d.rect(x, 80, x + 300, 156, "pur")
    d.e.append(f'<rect x="{x+130:.1f}" y="111" width="40" height="14" rx="7" class="o k"/>')
    d.hdim(x + 130, x + 170, 60, "40"); d.vdim(x - 30, 111, 125, "14")
    d.text(x, 330, "SLOT IN PURLIN BOTTOM FLANGE", 2.6, "tb")
    d.text(x, 370, "14 x 40 slots, long way along the purlin,", 2.2); d.text(x, 400, f"{PB_BOLT_Y} in from the web, at every PFC except C2.", 2.2); d.text(x, 430, "Round 14 hole at C2. 30 OD washer, nut snug.", 2.2)
    # noggin end cope
    x = 1080
    d.rect(x, 0, x + 3, 203, "steel")
    d.rect(x + 3, 0, x + 79, 2.4, "steel"); d.rect(x + 3, 200.6, x + 79, 203, "steel")
    d.rect(x + 76.6, 2.4, x + 79, 20, "steel"); d.rect(x + 76.6, 183, x + 79, 200.6, "steel")
    d.poly([(x + 5, 24), (x + 85, 24), (x + 85, 0), (x + 330, 0), (x + 330, 203), (x + 85, 203), (x + 85, 179), (x + 5, 179)], "pur")
    d.line(x + 85, 0, x + 85, 203, "hid")
    d.hdim(x + 5, x + 85, -30, f"{COPE['back']} COPE"); d.vdim(x + 360, 24, 179, f"{COPE['web']}")
    d.text(x + 140, 110, "NOGGIN", 2.2, "tb")
    d.text(x - 20, 330, "NOGGIN END COPE", 2.6, "tb")
    d.text(x - 20, 370, "Where a noggin meets the open side of a", 2.2); d.text(x - 20, 400, f"purlin, cut its flanges off {COPE['back']} back and trim", 2.2); d.text(x - 20, 430, f"the web to {COPE['web']} high so it slides past the lips.", 2.2)
    d.text(x - 20, 460, "50x50x3 cleat, 150 long, 4 screws each leg.", 2.2)
    # second row
    d.e.append('<g transform="translate(-1600,640)">')
    # end stop (side view)
    x = 1600
    d.rect(x, 120, x + 330, 130, "steel")
    d.poly([(x, 120), (x + 200, 120), (x + 200, 85), (x, 85)], "rail")
    d.rect(x + 210, 20, x + 220, 120, "pur"); d.rect(x + 220, 110, x + 310, 120, "pur")
    d.circ(x + 140, 60, 62, "gh"); d.circ(x + 140, 60, 6, "gh")
    d.vdim(x + 350, 20, 120, f"{STOP['leg']}"); d.hdim(x + 200, x + 210, 160, "10")
    d.text(x, 330, "REAR END STOP - 4 off", 2.6, "tb")
    d.text(x, 370, f"{STOP['leg']} x {STOP['leg']} x {STOP['t']} angle, {STOP['L']} long, welded", 2.2); d.text(x, 400, f"across the base plate, face at x = {STOP['x']:g}. The rail", 2.2); d.text(x, 430, f"stops {STOP['x'] - HOT_RAIL1:g} short of it. Top {Z_PLT + STOP['leg']:.0f}, above the wheel axle.", 2.2)
    # anchor tab (plan)
    x = 2130
    d.rect(x, 0, x + 300, 125, "steel"); d.rect(x + 100, 125, x + 200, 205, "rail"); d.circ(x + 150, 165, 7, "o k")
    d.hdim(x + 100, x + 200, 240, "100"); d.vdim(x + 230, 125, 205, "80")
    d.text(x + 20, 60, "BEAM BOTTOM FLANGE", 1.9, "t")
    d.text(x, 330, "ANCHOR TAB - 14 off", 2.6, "tb")
    d.text(x, 370, "100 x 80 x 10 plate welded to the inner", 2.2); d.text(x, 400, "flange tip, between PFCs. Hole 14, 40 in.", 2.2); d.text(x, 430, "Drill the slab straight down through it.", 2.2)
    # rail joint plan
    x = 2650
    d.poly([(x, 0), (x + 150, 0), (x + 250, 100), (x, 100)], "steel"); d.poly([(x + 171, 0), (x + 420, 0), (x + 420, 100), (x + 271, 100)], "steel")
    d.poly([(x, 38), (x + 188, 38), (x + 212, 62), (x, 62)], "rail"); d.poly([(x + 209, 38), (x + 420, 38), (x + 420, 62), (x + 233, 62)], "rail")
    d.text(x + 20, -20, "COLD", 2.2, "tb"); d.text(x + 330, -20, "HOT", 2.2, "tb")
    d.hdim(x + 150, x + 171, 130, "15 SQUARE")
    d.text(x, 330, "RAIL JOINT AT THE DOOR - plan", 2.6, "tb")
    d.text(x, 370, "Cut both rails and base plates at 45 deg.", 2.2); d.text(x, 400, "Set the 15 gap. It hardly moves when hot:", 2.2); d.text(x, 430, "the purlins are fixed at C2, 80 in front of it.", 2.2)
    d.e.append('</g>')
    # base plate drilling (plan of one end)
    x = 1620
    d.rect(x, 0, x + 430, BASE_W, "steel")
    d.line(x - 20, BASE_W / 2, x + 470, BASE_W / 2, "cl")
    d.rect(x, BASE_W / 2 - 35.4, x + 430, BASE_W / 2 + 35.4, "rail")
    for bxx in (x + 50,):
        d.circ(bxx, BASE_W / 2 + BASE_BOLT_Y, 5.5, "bg k")
    d.line(x + 400, -10, x + 420, BASE_W + 10, "o"); d.line(x + 412, -10, x + 432, BASE_W + 10, "o")
    d.hdim(x, x + 50, -25, "50"); d.vdim(x + 470, BASE_W / 2, BASE_W / 2 + BASE_BOLT_Y, f"{BASE_BOLT_Y}"); d.vdim(x - 40, 0, BASE_W, f"{BASE_W}")
    d.text(x + 70, BASE_W / 2 + BASE_BOLT_Y + 4, "11 hole, next at 500 max", 1.9, "t")
    d.text(x + 150, BASE_W / 2 + 6, "V RAIL ON TOP", 1.9, "tb")
    d.text(x - 20, 330, f"RAIL BASE PLATE A8 - {len(PFCX) and 8} off, A8c 4 off", 2.6, "tb")
    d.text(x - 20, 370, f"{BASE_W} x {BASE_T} flat. 11 holes for M10, {BASE_BOLT_Y} off the", 2.2); d.text(x - 20, 400, "rail line on the purlin-flange side only, 50 from", 2.2)
    d.text(x - 20, 430, "each end, the rest evenly at no more than 500.", 2.2); d.text(x - 20, 460, "Drill the plate first; use it to mark the rivnuts.", 2.2)
    # rail welds (section)
    y0 = 640
    cx, pt = x + 200, y0 + 120
    d.rect(cx - BASE_W / 2, pt, cx + BASE_W / 2, pt + BASE_T, "steel")
    d.poly([(cx - 35.4, pt), (cx, pt - 35.4), (cx + 35.4, pt), (cx + 27, pt), (cx, pt - 26.9), (cx - 27, pt)], "rail")
    for s_ in (-1, 1):
        d.poly([(cx + s_ * 35.4, pt), (cx + s_ * 40.4, pt), (cx + s_ * 35.4, pt - 5)], "steel k")
    d.hdim(cx - BASE_W / 2, cx + BASE_W / 2, pt + 45, f"{BASE_W}"); d.vdim(cx + BASE_W / 2 + 30, pt - 35.4, pt, "35")
    d.lead(cx + 38, pt - 2, cx + 140, pt - 70, "5 fillet, 50 long|at 200, both sides,|staggered", 2.0)
    d.text(x - 20, y0 + 330, "V RAIL TO BASE PLATE - shop weld", 2.6, "tb")
    d.text(x - 20, y0 + 370, "50 x 50 x 6 angle, apex up, centred on the", 2.2); d.text(x - 20, y0 + 400, "plate. 5 fillet stitch welds, 50 long at 200", 2.2)
    d.text(x - 20, y0 + 430, "centres, both sides, staggered. Weld the end", 2.2); d.text(x - 20, y0 + 460, "stop at the same time. Zinc-rich paint after.", 2.2)
    return d.svg((-120, -90, 2260, 1230), "Fabricated parts and fixing details")


# ---------------------------------------------------------------- schedules (counted from the 3D parts database)
def setting_table():
    rows = []
    for i, (w, dr, xa, xb, nm, t) in enumerate(LONG):
        rows.append((f"L{i+1}", f"{w:g}", "toward +y" if dr > 0 else "toward -y", f"C200{int(round(t*10)):02d}", f"{xb - xa:g}", f"{xa:g} to {xb:g}",
                     {"edge": "edge of platform", "wall": "under side wall", "rail": "under V rail"}[nm]))
    return rows


CUT = _SCHED["CUT"]
SHEET = _SCHED["SHEET"]
INSUL = _SCHED["INSUL"]
FIX = _SCHED["FIX"]
ORDER = _SCHED["ORDER"]
LEVELS = [("Top of I-beams and PFC cross members", f"{Z_B:.0f}"), ("Top of 1.2 sheet", f"{Z_S:.1f}"), ("Top of purlins", f"{Z_P:.0f}"), ("Floor (top of pans)", f"{Z_PAN:.0f}"),
          ("Top of rail base plates", f"{Z_PLT:.0f}"), ("Top of V rails", f"{Z_V:.0f}")]

NOTES = [
    "Concept design, not checked by a structural engineer. Have it checked against your real rack loads before loading it. Rough checks allow about 1 t per wheel on the C20024 rail purlins.",
    "HOLD POINT - rail lines. The four rail purlins have their webs on y = +/-200 and +/-1200, all four with V rails. Confirm your rack wheel spacing before drilling the PFC flanges for them. The base frame and sheet do not depend on it.",
    "HOLD POINT - door posts. RDM's door posts land on the front wall noggin (x = 0). Confirm their positions and the door weight with RDM, then add a short C200 stiffener under each post.",
    "Datum for levels is the underside of the I-beams and PFCs after shimming. Shim the whole frame level to +/-2 mm (F7) before the sheet goes on, then grout.",
    "x is measured from the door line: the outside face of the oven's front wall panel. The beams start 700 in front of it. y is measured from the oven centreline.",
    "Anchors: each beam is held down through 7 welded tabs (A11) on the inner tip of its bottom flange. A drill cannot reach the bottom flange itself because the top flange is directly above it. Drill and set the anchors before the sheet goes on.",
    "PFC end cleats are cut 80 long, not 100: the flat web between the beam's root fillets is only about 87 high. The cleat sits inside the channel, bolted 2 x M12 to the PFC web and 2 x M12 to the beam web.",
    "Sheet: lay the first sheet from the middle of the C1 flange (x = -667.5) so every end joint lands on the middle of a PFC flange (C6, C11, C16), with a row of wafer screws each side of the joint. Side laps are 40 and none falls under a purlin.",
    "Sheet screws are low-profile wafer heads (F3a, F3b), not hex heads, so the purlins and rockwool sit flat on the sheet. Keep sheet screws out of the 80 mm strip under each purlin: the purlin bolts clamp the sheet there.",
    "Expansion: each rail and wall purlin has one tight bolt, at C2 near the door line. Every other purlin-to-PFC bolt goes through a 14 x 40 slot with a 30 OD washer, the lock nut snugged then backed off a quarter turn, so the purlins can grow toward the rear. These bolts also hold the purlins flat against the upward bow. Use bolts on the purlins, never screws.",
    "Edge purlins (L1, L8) are bolted to the beam top flange with one M10 per bay, through the outer half of the flange. The nut goes on from outside the platform.",
    "Rails: all four are V rails, two per rack. Weld each rail to its base plate in the shop: 50 mm stitch welds at 200 centres, both sides, staggered, and weld the rear end stop (A10) across the plate at the same time. A hot rack grows about 2 mm across a 1 m wheel spacing while the rails stay put, so give the V wheels on one side of each rack 3 mm of side float.",
    "Base plates: M10 x 35 bolts into steel rivnuts in the purlin top flange, 58 off the rail line on the flange side, 50 from each plate end and evenly spaced at no more than 500 between. Drill the plates first and use them as templates for the rivnut holes.",
    "Insulation: the rigid slab will not go past the purlin lips. Fill the inside of each C with soft unfaced stone-wool roll first (N2), then cut the rigid slab square to fit against the lips.",
    "Noggins: where a noggin meets the open side of a C purlin, its flanges and full-height web will not pass the lips. Cope that end (sheet 08) and cleat it to the purlin web. Measure and cut the noggins on site after the long purlins are bolted down.",
    "Heat: the purlin webs cross the insulation, so this floor loses a few kW more than one on insulating blocks (roughly 4 to 6 kW at 180 C). The bottom of each purlin runs warm and so will the slab under the frame. That is fine for concrete.",
    "The floor pans are loose. Do not screw them down. Their long edges sit in the 4 mm slot under the rail base plates. Do not walk on the 1.2 sheet between PFCs: walk on the PFC lines or lay boards.",
    "Apron: two rows of noggins and 6 mm chequer plate between the rail purlins in front of the doors. Outside the outer rail purlins the apron drops 200 to the sheet: your runway or a guard goes there. Touch up cut and welded galvanising with zinc-rich paint.",
]


def conn_rows():
    rows = []
    for c in _parts.CONNS:
        qty = " + ".join(f'{_DB.types[_DB.tix[k]]["count"]} {_DB.types[_DB.tix[k]]["mk"] or ""}'.strip() for k in c["keys"] if k in _DB.tix)
        plies = " + ".join(f"{n} {t:g}" for n, t in c["plies"])
        if "L" in c:
            fit = f'grip {c["grip"]:g}, needs {c["used"]:g} of {c["L"]}, {c["past"]:g} past the nut'
        else:
            fit = f'total {c["grip"]:g}'
        rows.append((c["name"], c["fastener"], plies, fit, qty, c["check"] + ("" if c["access"] in ("", "—") else " Access: " + c["access"])))
    return rows


def csv_out(path):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Mark", "Item", "Cut length / size (mm)", "Qty", "Where / notes", "Stock to order"])
        for m, s_, l, q, wh, st in CUT:
            w.writerow([m, s_, l, q, wh, st])
        for m, s_, sz, q, wh in SHEET:
            w.writerow([m, s_, sz, q, wh, ""])
        for m, s_, q, wh in INSUL:
            w.writerow([m, s_, "", q, wh, ""])
        for m, s_, q, wh in FIX:
            w.writerow([m, s_, "", q, wh, ""])
        w.writerow([])
        w.writerow(["Purlin", "Web at y", "Flange points", "Section", "Length", "x range", "Role"])
        for r in setting_table():
            w.writerow(r)


if __name__ == "__main__":
    drawings = {
        "frame": plan_frame(), "sheet": plan_sheet(), "purlins": plan_purlins(), "pans": plan_pans(), "section": section_aa(),
        "wall": detail_wall(), "vrail": detail_rail(200, "Detail 2 - V rail (all four rails)"),
        "door": detail_door(), "fab": fab(),
    }
    json.dump({"style": STYLE, "print_vars": PRINT_VARS, "drawings": drawings, "setting": setting_table(), "cut": CUT, "sheet": SHEET,
               "insul": INSUL, "fix": FIX, "notes": NOTES, "order": ORDER, "levels": LEVELS, "conns": conn_rows()}, open(os.path.join(OUT, "plans.json"), "w"))
    csv_out(os.path.join(OUT, "oven-floor-cutting-list.csv"))
    print("parts.js", _parts.export(_DB, os.path.join(OUT, "parts.js"), _SCHED["LISTQ"]), "bytes,", len(_DB.parts), "parts,", len(_parts.clashes(_DB)), "clash groups")
    for k, v in drawings.items():
        print(k, f'1:{v["sc"]}', f'{v["wmm"]:.0f} x {v["hmm"]:.0f} mm')
